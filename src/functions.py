import geopandas as gpd
from shapely.geometry import LineString
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from pulp import *
from cartiflette import carti_download
import numpy as np


def graphique(trajet, dpt, debut, fin) :

    ligne = gpd.GeoDataFrame(
        geometry=[LineString(trajet)],
        crs=dpt.crs,
    )
    
        
    # Fond du département vec les communes
    ax = dpt.plot(figsize=(16, 10), color="#F0F0EC", edgecolor="#D5D5D0", linewidth=0.25, alpha=0.9)
    ligne.plot(ax=ax, color="#D65A4A", linewidth=0.8, alpha = 0.75)
    
    villes = dpt[(dpt["POPULATION"] > 9000) | dpt.index.isin([debut, fin, 168,219,251])].copy()

    villes.plot(ax=ax, color="#F0F0EC")
    
    villes["geometry"] = villes["points"]
    
    # Afficher les marqueurs
    villes.plot(
        ax=ax,
        color="#555555",
        markersize=65,
        marker="o",
        edgecolor="white",
        linewidth=0.8,
        zorder=10
    )
    
    # ajout des noms des villes
    for _, ville in villes.iterrows():
        ax.annotate(
            ville["NOM"],                         
            xy=(ville.points.x, ville.points.y),   # position du point
            xytext=(5,5), textcoords="offset points",  # léger décalage
            fontsize=10,
            path_effects=[pe.withStroke(linewidth=3, foreground="white")],
        )
    
    
    # Marqueur de Cronat
    cronat_point = villes[villes.index == fin]
    cronat_point.plot(
        ax=ax,
        color="#D6A64F",
        markersize=200,
        marker="*",
        edgecolor="white",
        linewidth=0.8,
        zorder=12
    )
    
    # Marqueur de Mâcon
    macon_point = villes[villes.index == debut]
    macon_point.plot(
        ax=ax,
        color="#D6A64F",
        markersize=200,
        marker="*",
        edgecolor="white",
        linewidth=0.8,
        zorder=12
    )
    
    fig = ax.figure
    fig.patch.set_facecolor( "#FAF9F6") # couleur de fond

    plt.axis("off")
    
    plt.show()


def departement(numero) :
    
    # Récupération des données des communes du département
    dpt = carti_download(
        values=numero,
        borders="COMMUNE",
        filter_by="DEPARTEMENT",
        year=2026,
    )
    dpt = dpt.to_crs(2154)
    dpt = dpt.sort_values(by="INSEE_COM").reset_index(drop=True)
    
    # Pour chaque commune on récupère le point représentatif et on l'ajoute au dataframe
    dpt["points"] = dpt.representative_point()

    if numero == 71 : # On déplace le point de Mâcon
        macon = dpt[dpt['NOM']=="Mâcon"].index[0]
        geom_macon = dpt.loc[macon, "geometry"]
        plus_grand = max(geom_macon.geoms, key=lambda p: p.area)
        dpt.loc[macon, "points"] = plus_grand.representative_point()
        
    # Calcul des distances
    nb_communes = dpt.shape[0] 
    distances = np.zeros((nb_communes,nb_communes))
    for i in range(nb_communes) :
        for j in range(i+1,nb_communes) :
            distances[i,j] = dpt['points'].iloc[i].distance(dpt['points'].iloc[j])
            
    D_sym = (distances + distances.T)
    return dpt, D_sym




def solution_basique(indices, D_sym, fin, debut) :
    solver = getSolver("HiGHS")
    
    prob = LpProblem("v1", LpMinimize)
    
    x = prob.add_variable_dicts("x", (indices, indices), cat=LpBinary)
    u = prob.add_variable_dicts("u", indices, lowBound=0, cat=LpInteger)
    
    # Objectif
    prob += lpSum((x[i][j]*D_sym[i,j]) for i in indices  for j in indices)
    
    # Contraintes 
    # sorties
    sorties = [ prob.addConstraint( (lpSum(x[i][j] for j in indices) == 1) ) for i in indices if i != fin]
    prob += (lpSum(x[fin][j] for j in indices) == 0)
    
    # entrees
    entrees = [ prob.addConstraint( (lpSum(x[i][j] for i in indices) == 1) ) for j in indices if j != debut]
    prob += (lpSum(x[i][debut] for i in indices) == 0)
    
    for i in indices :
        prob += x[i][i] == 0 

    return prob.solve(solver), prob, x

#Définition d'un dictionnaire avec les successeurs de chaque commune
def def_succ(x, indices) :
    succ = {}
    for i in indices :
        for j in indices :
            if x[i][j].value() > 0.5 : #0.5 si le solveur ne renvoie pas exactement 1 mais 0.999999999
                succ[i] = j
    return succ

# Fonction qui retourne les boucles trouvées dans le dictionnaire des successeurs
def trouve_boucles(succ, fin, debut) :
    boucles = {} # dictionnaire des boucles 
    k = 0
    for clé in [debut] + list(succ) :   # on commence toujours par debut

        if not any(clé in s for s in boucles.values()) : #si la clé n'est pas dans une des boucles, on l'ajoute
            passage=set()
            
            def suivant(clé) :
                if clé not in passage and clé != fin :
                    j = succ[clé]
                    passage.add(clé)
                    suivant(j)
                else :
                    passage.add(clé)
            suivant(clé)
            boucles[k] = passage
            k += 1 
    return boucles

#Fonction qui ajoute des contraintes sur les sous-boucles inutiles
def ajout_contraintes(dict_boucles, x, prob, debut):
    debut_in = True # debut est dans une boucle
    for cle, valeur in dict_boucles.items() : 
        if debut not in valeur : #on ajoute les contraintes si ça n'est pas la boucle principale qui part de début
            prob.addConstraint( lpSum(x[s][k] for s in valeur for k in valeur) <= len(valeur) - 1)
            debut_in = False # il existe une boucle où il n'y a pas debut
    return debut_in


# fonction qui résout avec l'ajout de contraintes
def on_solutionne(prob, x, solveur, indices, fin, debut, max_iter=500):
    for it in range(1, max_iter + 1):
        res = prob.solve(solveur)

        if res.status != LpSolveStatus.Optimal:
            print(f"Itération {it} : statut {res.status}, arrêt")
            return res

        boucles = trouve_boucles(def_succ(x, indices), fin, debut)
        nb = len(boucles) - 1     # on ne compte pas le chemin principal
        print(f"Itération {it} : {nb} sous-tour(s), "
              f"objectif {res.objective:.0f} m, {res.time:.2f} s")

        if nb == 0:
            return res

        ajout_contraintes(boucles, x, prob, debut)

    print("Nombre maximal d'itérations atteint")
    return res

