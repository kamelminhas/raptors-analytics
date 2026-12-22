from pathlib import Path
import pandas as pd
base=Path(__file__).parent
g=pd.read_csv(base/'games.csv',parse_dates=['date'])
assert g.date.is_unique and g.date.is_monotonic_increasing and (g.tor!=g.opp).all()
g['home']=g.matchup.str.startswith('vs ')
g['margin']=g.tor-g.opp
g['rolling5']=g.margin.rolling(5).mean()
g['mean_if_removed']=(g.margin.sum()-g.margin)/(len(g)-1)
g.to_csv(base/'sensitivity.csv',index=False)
for label,s in [('Overall',g),('Home',g[g.home]),('Away',g[~g.home]),('Within five',g[g.margin.abs()<=5]),('New',g.iloc[21:]),('Without opener',g.iloc[1:])]:
    print(label,len(s),sum(s.margin>0),s.margin.sum(),s.margin.median())
