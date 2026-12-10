# La tournée du Père Noël en Saône-et-Loire
 
Quel est le plus court chemin pour passer une fois par chacune des 563 communes de Saône-et-Loire ?
 
Ce projet traite une variante du **problème du voyageur de commerce** : on ne cherche pas un circuit fermé, mais un **chemin** dont le départ et l'arrivée sont imposés. Il compare trois méthodes : une heuristique simple, un solveur de tournées et une résolution exacte en programmation linéaire en nombres entiers.
 
Le même problème se pose, avec une autre matrice de distances, pour les tournées de livraison ou de collecte.
 
## Hypothèses
 
- **Départ : Mâcon.** Le Père Noël arrive de l'Ain par Feillens, où l'on cultive des carottes (les rennes adorent cela).
- **Arrivée : Cronat**, la commune la plus à l'ouest du département.
- **Distances à vol d'oiseau** : le Père Noël voyage dans les airs. On utilise la distance euclidienne entre les communes, en coordonnées Lambert-93 (EPSG:2154), donc en mètres.
- **Un point par commune** : le point représentatif de son territoire, qui est toujours à l'intérieur de la commune. Pour une commune en plusieurs morceaux, comme Mâcon, il peut tomber dans n'importe lequel des morceaux.
 
## Données
 
Les contours des communes (millésime 2026) sont téléchargés avec la bibliothèque `cartiflette`. Ils proviennent de la base ADMIN EXPRESS COG CARTO de l'IGN.
 
## Méthodes
 
1. **Plus proche voisin** : depuis Mâcon, on va chaque fois à la commune non visitée la plus proche, et on finit à Cronat. Cette solution sert de référence.
2. **OR-Tools** : la bibliothèque de tournées de Google OR-Tools, avec une recherche locale guidée limitée à 120 secondes. Elle donne une très bonne solution, sans preuve d'optimalité.
3. **Programmation linéaire en nombres entiers**, avec PuLP et le solveur HiGHS. Des variables binaires indiquent si le chemin va directement d'une commune à une autre. Deux formulations contre les sous-tours (les petites boucles séparées) sont comparées :
   - **Miller-Tucker-Zemlin**, testée sur de petits échantillons : elle devient trop lente dès 30 communes ;
   - **Dantzig-Fulkerson-Johnson, par ajout progressif** : on résout sans contrainte contre les sous-tours, on repère les boucles de la solution, on les interdit, et on recommence jusqu'à ce qu'il n'en reste aucune.
 
Le modèle complet est détaillé dans le notebook `main.ipynb`.
 
## Résultats
 
| Méthode | Longueur | Écart à la programmation linéaire |
|---|---|---|
| Plus proche voisin | 2 478,5 km | + 27,9 % |
| OR-Tools (120 s de recherche) | 1 985,1 km | + 2,4 % |
| Programmation linéaire (ajout progressif) | **1 938,2 km** | — |
 
Par rapport au plus proche voisin, la tournée optimale est plus courte de 540 km, soit 21,8 %.
 
**Optimalité.** HiGHS s'arrête quand l'écart entre sa meilleure solution et sa borne inférieure descend sous 0,01 %. Le vrai optimum est donc compris entre **1 938,049 km** (borne inférieure) et **1 938,243 km** (longueur trouvée) : la tournée obtenue est optimale à 193 m près.
 
**Temps de calcul de la programmation linéaire.** 17 itérations ont été nécessaires. Hors itération 15, dont la durée a été faussée par une mise en veille de l'ordinateur, les résolutions ont pris environ 56 minutes, sans compter la construction du modèle. La formulation Miller-Tucker-Zemlin, elle, a demandé environ 13 minutes pour seulement 30 communes.
 
## Organisation du projet
 
```
parcours-pere-noel/
├── notebooks/
│   ├── main.ipynb            # données, méthodes et résolution
│   └── visualisation.ipynb   # cartes des tournées
├── src/
│   └── functions.py          # fonctions réutilisées par les notebooks
│   └── parcours_pere_noel/         # fonctions réutilisées par les notebooks
├── data/                     # tournées exportées en CSV par les notebooks
├── pyproject.toml
└── uv.lock
```
 
## Installation et utilisation
 
Le projet utilise [uv](https://docs.astral.sh/uv/) et demande Python 3.14 ou plus récent.
 
```bash
uv sync                # crée l'environnement à partir de uv.lock
uv run jupyter lab     # ouvre Jupyter dans cet environnement
```
 
Lancer ensuite `notebooks/main.ipynb`, puis `notebooks/visualisation.ipynb`, qui relit les CSV de `data/`.
 
**Attention au temps de calcul** : la résolution exacte sur les 563 communes prend environ une heure, et la cellule Miller-Tucker-Zemlin environ 13 minutes. Ces temps dépendent de la machine. Empêchez la mise en veille de l'ordinateur pendant le calcul.
 
Principales bibliothèques : `cartiflette`, `geopandas`, `pandas`, `numpy`, `matplotlib`, `ortools`, `pulp` (avec `highspy`). Les versions exactes sont figées dans `uv.lock`.
 
## Limites
 
- Les distances sont à vol d'oiseau. Pour une vraie tournée en camion, il faudrait une matrice de temps de trajet par la route, mais le modèle d'optimisation resterait le même.
- Le résultat dépend du point choisi pour chaque commune (ici le point représentatif, et non la mairie).
- La solution de la programmation linéaire est optimale à 0,01 % près, et non exactement.
 