# app.py
import streamlit as st
import pandas as pd
import plotly.express as px
from scipy.optimize import linprog

st.set_page_config(page_title="총괄생산계획 웹앱", layout="wide")

st.title("원예장비 제조업체 총괄생산계획 웹앱")
st.write("수요와 비용 파라미터를 변경하면 새로운 총괄생산계획을 자동으로 수립합니다.")

# -----------------------------
# 기본 입력값
# -----------------------------
st.sidebar.header("입력 파라미터")

months = ["1월", "2월", "3월", "4월", "5월", "6월"]

default_demand = [1600, 3000, 3200, 3800, 2200, 2200]

demand = []
st.sidebar.subheader("월별 수요")
for i, m in enumerate(months):
    demand.append(st.sidebar.number_input(f"{m} 수요", min_value=0, value=default_demand[i], step=100))

initial_inventory = st.sidebar.number_input("초기 재고", min_value=0, value=1000, step=100)
final_inventory_min = st.sidebar.number_input("최소 최종 재고", min_value=0, value=500, step=100)

regular_capacity = st.sidebar.number_input("월 정규 생산 가능량", min_value=0, value=2560, step=100)
overtime_capacity = st.sidebar.number_input("월 잔업 생산 가능량", min_value=0, value=1000, step=100)

regular_cost = st.sidebar.number_input("정규생산 단가", min_value=0, value=10, step=1)
overtime_cost = st.sidebar.number_input("잔업생산 단가", min_value=0, value=15, step=1)
inventory_cost = st.sidebar.number_input("재고보관비", min_value=0, value=2, step=1)
shortage_cost = st.sidebar.number_input("부족비용", min_value=0, value=5, step=1)

# -----------------------------
# 최적화 모델
# -----------------------------
n = len(months)

# 변수 순서:
# regular[0:6], overtime[6:12], inventory[12:18], shortage[18:24]
num_vars = 4 * n

c = []
c += [regular_cost] * n
c += [overtime_cost] * n
c += [inventory_cost] * n
c += [shortage_cost] * n

bounds = []

# 정규생산
for _ in range(n):
    bounds.append((0, regular_capacity))

# 잔업생산
for _ in range(n):
    bounds.append((0, overtime_capacity))

# 재고
for _ in range(n):
    bounds.append((0, None))

# 부족
for _ in range(n):
    bounds.append((0, None))

A_eq = []
b_eq = []

# 재고 균형식
# I_t - S_t - I_{t-1} + S_{t-1} - R_t - O_t = -D_t
for t in range(n):
    row = [0] * num_vars

    # regular production
    row[t] = -1

    # overtime production
    row[n + t] = -1

    # current inventory
    row[2 * n + t] = 1

    # current shortage
    row[3 * n + t] = -1

    if t == 0:
        b_value = initial_inventory - demand[t]
    else:
        # previous inventory
        row[2 * n + t - 1] = -1

        # previous shortage
        row[3 * n + t - 1] = 1

        b_value = -demand[t]

    A_eq.append(row)
    b_eq.append(b_value)

A_ub = []
b_ub = []

# 최종 재고 최소 조건: I_6 >= final_inventory_min
# -I_6 <= -final_inventory_min
row = [0] * num_vars
row[2 * n + n - 1] = -1
A_ub.append(row)
b_ub.append(-final_inventory_min)

# 최종 부족재고 0 조건: S_6 <= 0
row = [0] * num_vars
row[3 * n + n - 1] = 1
A_ub.append(row)
b_ub.append(0)

result = linprog(
    c=c,
    A_ub=A_ub,
    b_ub=b_ub,
    A_eq=A_eq,
    b_eq=b_eq,
    bounds=bounds,
    method="highs"
)

# -----------------------------
# 결과 출력
# -----------------------------
if result.success:
    x = result.x

    regular = x[0:n]
    overtime = x[n:2*n]
    inventory = x[2*n:3*n]
    shortage = x[3*n:4*n]

    total_production = regular + overtime

    df = pd.DataFrame({
        "월": months,
        "수요": demand,
        "정규생산": regular.round(1),
        "잔업생산": overtime.round(1),
        "총생산량": total_production.round(1),
        "재고": inventory.round(1),
        "부족분": shortage.round(1),
    })

    df["정규생산비"] = df["정규생산"] * regular_cost
    df["잔업생산비"] = df["잔업생산"] * overtime_cost
    df["재고보관비"] = df["재고"] * inventory_cost
    df["부족비용"] = df["부족분"] * shortage_cost
    df["월별 총비용"] = (
        df["정규생산비"]
        + df["잔업생산비"]
        + df["재고보관비"]
        + df["부족비용"]
    )

    total_cost = df["월별 총비용"].sum()

    st.subheader("최적화 결과 요약")

    col1, col2, col3 = st.columns(3)
    col1.metric("총비용", f"{total_cost:,.0f}")
    col2.metric("최종 재고", f"{inventory[-1]:,.0f}")
    col3.metric("최종 부족분", f"{shortage[-1]:,.0f}")

    st.subheader("월별 총괄생산계획")
    st.dataframe(df, use_container_width=True)

    # -----------------------------
    # 시각화
    # -----------------------------
    st.subheader("시각화 대시보드")

    col1, col2 = st.columns(2)

    with col1:
        fig1 = px.line(
            df,
            x="월",
            y=["수요", "총생산량"],
            markers=True,
            title="월별 수요와 총생산량 비교"
        )
        st.plotly_chart(fig1, use_container_width=True)

    with col2:
        fig2 = px.bar(
            df,
            x="월",
            y="재고",
            title="월별 재고 변화"
        )
        st.plotly_chart(fig2, use_container_width=True)

    col3, col4 = st.columns(2)

    with col3:
        fig3 = px.bar(
            df,
            x="월",
            y=["정규생산", "잔업생산"],
            title="월별 생산 방식 비교"
        )
        st.plotly_chart(fig3, use_container_width=True)

    with col4:
        cost_data = pd.DataFrame({
            "비용항목": ["정규생산비", "잔업생산비", "재고보관비", "부족비용"],
            "비용": [
                df["정규생산비"].sum(),
                df["잔업생산비"].sum(),
                df["재고보관비"].sum(),
                df["부족비용"].sum()
            ]
        })

        fig4 = px.pie(
            cost_data,
            names="비용항목",
            values="비용",
            title="총비용 구성"
        )
        st.plotly_chart(fig4, use_container_width=True)

    st.subheader("계획 해석")
    st.write(
        """
        이 웹앱은 월별 수요를 만족시키기 위해 정규생산과 잔업생산을 얼마나 활용할지 결정한다.
        재고가 과도하게 증가하면 보관비가 증가하고, 부족분이 발생하면 부족비용이 증가한다.
        따라서 사용자는 수요, 생산능력, 비용 파라미터를 조정하면서 총비용과 재고 수준을 비교하여
        현재 계획이 적절한지 판단할 수 있다.
        """
    )

else:
    st.error("최적해를 찾을 수 없습니다. 입력한 생산능력이나 최종 재고 조건을 완화해보세요.")