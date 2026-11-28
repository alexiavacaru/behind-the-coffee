"""Interactive dashboard for simulated café data."""
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

st.set_page_config(page_title='Behind the Coffee', page_icon='☕', layout='wide')
BROWN, GOLD, TEAL, CORAL = '#68432E', '#D69A54', '#3B8C83', '#D76B59'
COLORS = [BROWN, GOLD, TEAL, CORAL, '#9B7D6B', '#A5A1B8']
st.markdown('''<style>
.stApp {background:#FBF8F4;color:#302B28}
.block-container {padding-top:2rem;max-width:1280px}
h1,h2,h3 {color:#553826}
[data-testid="stMetric"] {background:white;border:1px solid #EEE4D9;border-radius:15px;padding:16px}
[data-testid="stSidebar"] {background:#F4EADF}
</style>''', unsafe_allow_html=True)

FILES = ['daily_sales.csv','clean_sales.csv','hourly_sales.csv','products.csv',
         'monthly_profit.csv','product_profitability.csv','operating_costs.csv',
         'inventory.csv','model_dataset.csv']

def locate_file(name):
    root = Path(__file__).resolve().parent.parent
    for base in [root/'data'/'processed', root/'data'/'raw', root/'data'/'simulated',
                 root, Path.cwd(), Path('/content'), Path(__file__).resolve().parent]:
        if (base/name).exists():
            return base/name
    return None

st.sidebar.title('☕ Behind the Coffee')
st.sidebar.caption('An independent, simulated café case study · Jan–Mar 2026')
st.sidebar.markdown('**Data**')
missing = [name for name in FILES if locate_file(name) is None]
uploaded = {}
if missing:
    st.sidebar.info('Upload the missing CSV files.')
    uploads = st.sidebar.file_uploader('CSV files',type='csv',accept_multiple_files=True)
    uploaded = {f.name:f for f in uploads or []}
    missing = [name for name in missing if name not in uploaded]
if missing:
    st.warning('Missing CSV files: '+', '.join(missing))
    st.stop()

# Read input files and check required columns.
def load(name, parse_dates=None):
    source = uploaded.get(name) or locate_file(name)
    try:
        frame = pd.read_csv(source, parse_dates=parse_dates)
    except (OSError, ValueError, pd.errors.ParserError) as error:
        st.error(f'Could not read {name}: {error}')
        st.stop()
    return frame


daily = load('daily_sales.csv',['date'])
sales = load('clean_sales.csv',['date'])
hourly = load('hourly_sales.csv',['date'])
products = load('products.csv')
monthly = load('monthly_profit.csv')
prod_profit = load('product_profitability.csv')
operating = load('operating_costs.csv')
inventory = load('inventory.csv',['date'])
model = load('model_dataset.csv',['date'])

# Check the columns used by each chart.
required_columns = {
    'daily_sales.csv': (daily, ['date', 'revenue', 'quantity']),
    'clean_sales.csv': (sales, ['date', 'product_id', 'revenue', 'quantity']),
    'hourly_sales.csv': (hourly, ['date', 'hour', 'quantity']),
    'products.csv': (products, ['product_id', 'product_name']),
    'monthly_profit.csv': (monthly, ['month', 'revenue', 'operating_profit',
        'variable_cost', 'rent', 'salaries', 'utilities', 'other_costs',
        'royalty', 'marketing_fee']),
    'product_profitability.csv': (prod_profit, ['product_name', 'contribution_margin']),
    'operating_costs.csv': (operating, ['month', 'rent', 'salaries', 'utilities', 'other_costs']),
    'inventory.csv': (inventory, ['date', 'item', 'consumed', 'waste']),
    'model_dataset.csv': (model, ['date', 'hour', 'weekday', 'is_weekend', 'revenue']),
}
for filename, (frame, columns) in required_columns.items():
    absent = sorted(set(columns) - set(frame.columns))
    if absent:
        st.error(f'{filename} is missing columns: {", ".join(absent)}')
        st.stop()

if daily.empty or monthly.empty or model.empty:
    st.error('The daily, monthly and model datasets must contain data.')
    st.stop()


page = st.sidebar.radio('Explore', ['Overview','Sales analysis','Financials','Sales forecasting','What-if scenarios','Inventory & waste'])
st.sidebar.divider()
st.sidebar.caption('All figures are based on simulated data. This is not an official company dashboard.')

start, end = daily.date.min().date(), daily.date.max().date()
if page in ['Overview','Sales analysis']:
    dates = st.sidebar.date_input('Date range',value=(start,end),min_value=start,max_value=end)
    if not isinstance(dates,(tuple,list)) or len(dates)!=2:
        st.info('Select both a start and end date.')
        st.stop()
    date_start,date_end = pd.Timestamp(dates[0]),pd.Timestamp(dates[1])
    daily_view = daily[daily.date.between(date_start,date_end)]
    sales_view = sales[sales.date.between(date_start,date_end)]
    hourly_view = hourly[hourly.date.between(date_start,date_end)]
else:
    daily_view,sales_view,hourly_view = daily,sales,hourly

# Apply the same chart style throughout.
def polish(fig):
    fig.update_layout(template='plotly_white',font=dict(family='Arial',color='#302B28'),
                      paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',
                      margin=dict(l=20,r=20,t=65,b=20),legend_title_text='')
    return fig

def money(n):
    return f'{n:,.0f} RON'


def percent(part, whole):
    return 100 * part / whole if whole else 0.0


st.title('☕ Behind the Coffee')
st.caption('A small coffee shop, seen through its numbers · Simulated data · January–March 2026')

if page == 'Overview':
    st.header('The big picture')
    total_revenue = daily_view.revenue.sum()
    # Show monthly profit for the full period.
    c1,c2,c3,c4 = st.columns(4)
    c1.metric('Revenue',money(total_revenue))
    c2.metric('Cups sold',f'{daily_view.quantity.sum():,.0f}')
    c3.metric('Avg. daily revenue',money(daily_view.revenue.mean()))
    c4.metric('Days selected',len(daily_view))
    trend = daily_view[['date','revenue']].copy()
    trend['7-day average']=trend.revenue.rolling(7,min_periods=1).mean()
    fig = go.Figure()
    fig.add_scatter(x=trend.date,y=trend.revenue,name='Daily revenue',line=dict(color=BROWN,width=2))
    fig.add_scatter(x=trend.date,y=trend['7-day average'],name='7-day average',line=dict(color=GOLD,width=4))
    fig.update_layout(title='Daily revenue',yaxis_title='RON')
    st.plotly_chart(polish(fig),use_container_width=True)
    st.subheader('Full-period financial result')
    a,b,c=st.columns(3)
    a.metric('Total operating profit',money(monthly.operating_profit.sum()))
    b.metric('Operating margin',f'{percent(monthly.operating_profit.sum(), monthly.revenue.sum()):.1f}%')
    c.metric('Total 3-month revenue',money(monthly.revenue.sum()))
    st.caption('Financial metrics above cover the full three months, regardless of the daily date filter.')
    melted = monthly.melt(id_vars='month',value_vars=['revenue','operating_profit'],var_name='Metric',value_name='RON')
    st.plotly_chart(polish(px.bar(melted,x='month',y='RON',color='Metric',barmode='group',
                                 color_discrete_map={'revenue':BROWN,'operating_profit':TEAL},
                                 title='Monthly revenue vs operating profit')),use_container_width=True)

elif page == 'Sales analysis':
    st.header('What people buy and when')
    product_sales = sales_view.groupby('product_id',as_index=False)[['quantity','revenue']].sum().merge(products,on='product_id')
    c1,c2=st.columns(2)
    with c1:
        st.plotly_chart(polish(px.bar(product_sales.sort_values('revenue'),x='revenue',y='product_name',
                                     orientation='h',color='product_name',color_discrete_sequence=COLORS,
                                     title='Revenue by product',labels={'revenue':'RON','product_name':''})),use_container_width=True)
    with c2:
        st.plotly_chart(polish(px.pie(product_sales,names='product_name',values='quantity',
                                     hole=.55,color_discrete_sequence=COLORS,title='Share of cups sold')),use_container_width=True)
    by_hour=hourly_view.groupby('hour',as_index=False).quantity.mean()
    st.plotly_chart(polish(px.bar(by_hour,x='hour',y='quantity',color_discrete_sequence=[TEAL],
                                 title='Average cups sold by hour',labels={'quantity':'Average cups','hour':'Hour'})),use_container_width=True)
    day_order=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
    wd=daily_view.assign(weekday_name=daily_view.date.dt.day_name()).groupby('weekday_name',as_index=False).revenue.mean()
    wd['weekday_name']=pd.Categorical(wd.weekday_name,categories=day_order,ordered=True)
    st.plotly_chart(polish(px.bar(wd.sort_values('weekday_name'),x='weekday_name',y='revenue',
                                 color_discrete_sequence=[GOLD],title='Average revenue by weekday',
                                 labels={'weekday_name':'','revenue':'RON'})),use_container_width=True)
    st.caption('Quantity counts items/cups, not necessarily individual customer orders.')

elif page == 'Financials':
    st.header('Where the money goes')
    total_rev=monthly.revenue.sum()
    total_profit=monthly.operating_profit.sum()
    a,b,c=st.columns(3)
    a.metric('Revenue',money(total_rev))
    b.metric('Operating profit',money(total_profit))
    c.metric('Operating margin',f'{percent(total_profit, total_rev):.1f}%')
    categories={'Ingredients':monthly.variable_cost.sum(),'Rent':monthly.rent.sum(),
                'Salaries':monthly.salaries.sum(),'Utilities':monthly.utilities.sum(),
                'Other':monthly.other_costs.sum(),'Royalty':monthly.royalty.sum(),
                'Marketing':monthly.marketing_fee.sum()}
    costs=pd.DataFrame({'Category':list(categories),'RON':list(categories.values())})
    st.plotly_chart(polish(px.bar(costs.sort_values('RON'),x='RON',y='Category',orientation='h',
                                 color='Category',color_discrete_sequence=COLORS,
                                 title='Operating costs by category')),use_container_width=True)
    st.plotly_chart(polish(px.bar(prod_profit.sort_values('contribution_margin'),
                                 x='contribution_margin',y='product_name',orientation='h',
                                 color_discrete_sequence=[TEAL],title='Contribution margin by product',
                                 labels={'contribution_margin':'RON','product_name':''})),use_container_width=True)
    fixed=monthly[['rent','salaries','utilities','other_costs']].sum().sum()
    contribution_rate=1-(monthly.variable_cost.sum()+monthly.royalty.sum()+monthly.marketing_fee.sum())/total_rev
    break_even=fixed/contribution_rate if contribution_rate > 0 else float('nan')
    st.metric('Estimated 3-month break-even revenue',money(break_even))
    st.caption('Break-even assumes constant observed ingredient-cost and revenue-based fee rates. Operating profit is before tax.')

elif page == 'Sales forecasting':
    st.header('Can we estimate hourly sales?')
    st.write('A simple chronological holdout test compares a weekday/hour average with a Random Forest model.')
    model=model.sort_values(['date','hour']).reset_index(drop=True)
    days=np.sort(model.date.unique())
    if len(days) < 5:
        st.warning('At least five dates are needed to compare forecasting models.')
        st.stop()
    cutoff=days[min(int(len(days)*.8), len(days)-1)]
    train=model[model.date<cutoff].copy()
    test=model[model.date>=cutoff].copy()
    avg=train.groupby(['weekday','hour']).revenue.mean()
    fallback=train.revenue.mean()
    test['Baseline']=[avg.get((r.weekday,r.hour),fallback) for r in test.itertuples()]
    rf=RandomForestRegressor(n_estimators=120,min_samples_leaf=3,random_state=42,n_jobs=-1)
    rf.fit(train[['hour','weekday','is_weekend']],train.revenue)
    test['Random Forest']=rf.predict(test[['hour','weekday','is_weekend']])
    metrics=[]
    for name in ['Baseline','Random Forest']:
        actual,pred=test.revenue,test[name]
        metrics.append({'Model':name,'MAE':mean_absolute_error(actual,pred),
                        'RMSE':np.sqrt(mean_squared_error(actual,pred)),
                        'WAPE %':percent(np.abs(actual-pred).sum(), np.abs(actual).sum())})
    st.dataframe(pd.DataFrame(metrics).round(2),hide_index=True,use_container_width=True)
    daily_pred=test.groupby('date',as_index=False)[['revenue','Baseline','Random Forest']].sum()
    long=daily_pred.melt(id_vars='date',var_name='Series',value_name='RON')
    st.plotly_chart(polish(px.line(long,x='date',y='RON',color='Series',
                                  color_discrete_map={'revenue':BROWN,'Baseline':GOLD,'Random Forest':TEAL},
                                  title='Held-out dates | Actual vs predicted daily revenue')),use_container_width=True)
    st.download_button('Download test predictions',daily_pred.to_csv(index=False),'dashboard_test_predictions.csv','text/csv')
    st.caption('Only hour and weekday features are used. The test period is later in time than the training period; this is not a real-world future forecast.')

elif page == 'What-if scenarios':
    st.header('What if the business changes?')
    st.write('Move the sliders to explore a hypothetical scenario. These are assumptions, not forecasts.')
    a,b,c=st.columns(3)
    price=a.slider('Price change (%)',-10,20,0,1)/100
    demand=b.slider('Demand change (%)',-30,30,0,1)/100
    ingredients=c.slider('Ingredient cost change (%)',-20,30,0,1)/100
    rev=monthly.revenue.sum()
    ingredient_base=monthly.variable_cost.sum()
    fee_rate=(monthly.royalty.sum()+monthly.marketing_fee.sum())/rev
    fixed=monthly[['rent','salaries','utilities','other_costs']].sum().sum()
    new_rev=rev*(1+price)*(1+demand)
    new_ingredients=ingredient_base*(1+demand)*(1+ingredients)
    new_profit=new_rev-new_ingredients-new_rev*fee_rate-fixed
    baseline_profit=monthly.operating_profit.sum()
    d,e,f=st.columns(3)
    d.metric('Scenario revenue',money(new_rev),delta=f'{new_rev-rev:+,.0f} RON')
    e.metric('Scenario operating profit',money(new_profit),delta=f'{new_profit-baseline_profit:+,.0f} RON')
    f.metric('Scenario margin',f'{percent(new_profit, new_rev):.1f}%')
    p_grid=np.arange(-.10,.201,.05)
    d_grid=np.arange(-.30,.301,.10)
    z=[[rev*(1+p)*(1+d)-ingredient_base*(1+d)*(1+ingredients)-rev*(1+p)*(1+d)*fee_rate-fixed
        for p in p_grid] for d in d_grid]
    fig=go.Figure(go.Heatmap(z=z,x=[f'{p:+.0%}' for p in p_grid],y=[f'{d:+.0%}' for d in d_grid],
                             colorscale='BrBG',colorbar=dict(title='Profit RON'),
                             hovertemplate='Price %{x}<br>Demand %{y}<br>Profit %{z:,.0f} RON<extra></extra>'))
    fig.update_layout(title='Profit sensitivity | Price vs demand',xaxis_title='Price change',yaxis_title='Demand change')
    st.plotly_chart(polish(fig),use_container_width=True)
    st.caption('Assumes ingredient costs scale with quantity, fees scale with revenue and fixed costs stay unchanged. No automatic demand response to price.')

else:
    st.header('Inventory and waste')
    summary=inventory.groupby(['item','unit'],as_index=False)[['consumed','waste']].sum() if 'unit' in inventory.columns else inventory.groupby('item',as_index=False)[['consumed','waste']].sum()
    summary['waste_rate_pct']=100*summary.waste/(summary.consumed+summary.waste).replace(0,np.nan)
    st.plotly_chart(polish(px.bar(summary,x='item',y='waste_rate_pct',color='item',
                                 color_discrete_sequence=COLORS,title='Waste rate by inventory item',
                                 labels={'waste_rate_pct':'Waste rate (%)','item':''})),use_container_width=True)
    st.dataframe(summary.round(3),hide_index=True,use_container_width=True)
    st.caption('Waste rates are calculated separately for each inventory item. Quantities with different units are not combined.')

st.divider()
st.caption('Behind the Coffee · Student portfolio project · Simulated operating data · Not affiliated with 5 to go')
