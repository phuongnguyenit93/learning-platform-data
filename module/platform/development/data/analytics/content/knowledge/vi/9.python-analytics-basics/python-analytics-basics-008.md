# Tính doanh thu theo nhóm bằng groupby và dựng bảng tổng hợp bằng pivot_table

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định đơn vị quan sát (grain), thời điểm ghi nhận và điều kiện chọn đơn trước khi tổng hợp doanh thu.
2. Dùng **pandas groupby** và **agg** để tính giá trị đơn, số đơn và giá trị đơn trung bình (AOV) theo ngày, khu vực, kênh bán.
3. Dùng **pivot_table** để dựng bảng chéo, thêm tổng hàng/cột, hiểu các tham số index, columns, values, aggfunc, fill_value và margins.
4. Phân biệt groupby, pivot_table, pivot và unstack; tránh nhầm tổng doanh thu với trung bình, cộng trùng do JOIN hoặc tính AOV sai cấp.
5. Đối soát tổng trên bảng nguồn với tổng theo các nhóm, xử lý giá trị thiếu và tạo báo cáo ngắn gọn có giới hạn diễn giải rõ ràng.

Trong module **DATA_ANALYTICS**, người phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Ở phần **Python cho phân tích cơ bản**, thao tác **groupby** giúp tính chỉ số trên từng nhóm, còn **pivot_table** giúp trình bày các nhóm đó thành bảng dễ so sánh. Cả hai đều mạnh, nhưng không tự bảo đảm rằng một KPI được tính đúng định nghĩa.

## 1. Đặt câu hỏi và hợp đồng doanh thu trước khi viết code

Giả sử quản lý hỏi: **“Giá trị các đơn đã thanh toán thay đổi như thế nào theo ngày, khu vực và kênh bán?”**

Để làm rõ câu hỏi:

| Thành phần | Quy ước trong bài |
| --- | --- |
| **Bảng nguồn** | Một dòng trên **một đơn hàng**, khóa duy nhất là order_id. |
| **Kỳ báo cáo** | Hai ngày 01/11 và 02/11/2026, theo ngày nghiệp vụ đã được chuẩn hóa từ nguồn. |
| **Chỉ số tiền** | Tổng giá trị đơn có status = paid tại thời điểm trích xuất. Gọi là **paid_order_value_vnd**. |
| **Trạng thái không tính** | cancelled và refunded. |
| **Tiền tệ** | VND, không phải hỗn hợp các loại tiền tệ. |
| **Các chiều nhóm** | order_date, region, channel; mỗi đơn chỉ thuộc một giá trị ở từng chiều. |
| **Số đơn** | Số order_id phân biệt trong tập paid. |
| **AOV** | paid_order_value_vnd chia số đơn paid. |

**Lưu ý:** Tổng giá trị đơn còn ở trạng thái paid **không đồng nghĩa** doanh thu thuần kế toán, tiền thực thu hay GMV chuẩn cho mọi tổ chức. Đơn từng thanh toán nhưng đã refunded có thể cần bút toán hoàn tiền riêng; giảm giá, thuế, phí vận chuyển và thời điểm ghi sổ cũng phải được định nghĩa nếu làm báo cáo tài chính. Trong bài này, ta chỉ minh họa một KPI đã chốt phạm vi.

### 1.1. Grain quyết định có được cộng tiền hay không

**Grain** trả lời câu hỏi “Mỗi dòng đại diện cho đúng một đơn vị gì?”.

| Dữ liệu | Một dòng là gì? | Rủi ro khi SUM |
| --- | --- | --- |
| orders | Một đơn hàng | Có thể SUM giá trị đơn nếu không trùng order_id và cùng phạm vi nghiệp vụ. |
| order_items | Một dòng hàng của đơn | Nếu JOIN giá trị toàn đơn lên từng dòng hàng rồi SUM sẽ nhân bản tiền. |
| payments | Một khoản thanh toán | Một đơn có thể có nhiều lần thanh toán; không được dùng số khoản thu làm số đơn. |
| daily_snapshots | Một đơn tại một ngày snapshot | Cùng đơn tồn tại ở nhiều ngày; cộng các ảnh chụp sẽ đếm trùng. |

**pandas không tự loại bản ghi trùng khi groupby hoặc pivot_table.** Việc kiểm tra khóa và đúng grain là bước trước phép tính, không phải một cách trang trí báo cáo.

## 2. Bộ dữ liệu minh họa: 11 đơn, trong đó 9 đơn paid

Mọi dòng bên dưới là **dữ liệu giả định phục vụ học tập**. Mỗi order_id xuất hiện một lần; mỗi đơn có đúng một khu vực và một kênh; giá trị đơn tính bằng VND.

| order_id | order_date | region | channel | status | order_total_vnd |
| --- | --- | --- | --- | --- | ---: |
| O101 | 2026-11-01 | North | web | paid | 120.000 |
| O102 | 2026-11-01 | North | app | paid | 80.000 |
| O103 | 2026-11-01 | South | web | paid | 150.000 |
| O104 | 2026-11-01 | South | app | paid | 100.000 |
| O105 | 2026-11-01 | North | web | cancelled | 90.000 |
| O106 | 2026-11-02 | North | web | paid | 100.000 |
| O107 | 2026-11-02 | South | app | paid | 200.000 |
| O108 | 2026-11-02 | South | web | paid | 70.000 |
| O109 | 2026-11-02 | North | app | paid | 130.000 |
| O110 | 2026-11-02 | South | app | paid | 50.000 |
| O111 | 2026-11-02 | South | web | refunded | 40.000 |

**Câu hỏi kiểm tra nhanh:** Nếu SUM toàn bộ 11 dòng, kết quả không phải KPI đã định vì bao gồm cả đơn cancelled và refunded. Ta phải lọc status trước.

### 2.1. Tạo DataFrame và chuẩn hóa loại dữ liệu

Mã dưới đây có thể chạy độc lập với Python và pandas. Các đoạn mã tiếp theo sử dụng lại biến **orders** và **paid** từ bước này.

~~~python
import pandas as pd

orders = pd.DataFrame([
    ("O101", "2026-11-01", "North", "web", "paid", 120_000),
    ("O102", "2026-11-01", "North", "app", "paid", 80_000),
    ("O103", "2026-11-01", "South", "web", "paid", 150_000),
    ("O104", "2026-11-01", "South", "app", "paid", 100_000),
    ("O105", "2026-11-01", "North", "web", "cancelled", 90_000),
    ("O106", "2026-11-02", "North", "web", "paid", 100_000),
    ("O107", "2026-11-02", "South", "app", "paid", 200_000),
    ("O108", "2026-11-02", "South", "web", "paid", 70_000),
    ("O109", "2026-11-02", "North", "app", "paid", 130_000),
    ("O110", "2026-11-02", "South", "app", "paid", 50_000),
    ("O111", "2026-11-02", "South", "web", "refunded", 40_000),
], columns=[
    "order_id", "order_date", "region",
    "channel", "status", "order_total_vnd"
])

# Ngày và tiền phải có kiểu dữ liệu đúng.
orders["order_date"] = pd.to_datetime(
    orders["order_date"], errors="raise"
)
orders["order_total_vnd"] = pd.to_numeric(
    orders["order_total_vnd"], errors="raise"
)

# Xác minh các giả định về grain và dữ liệu đầu vào.
assert len(orders) == 11
assert orders["order_id"].notna().all()
assert orders["order_id"].is_unique
assert orders[["order_date", "region", "channel", "status"]].notna().all().all()
assert orders["order_total_vnd"].ge(0).all()
assert set(orders["status"]) <= {"paid", "cancelled", "refunded"}

# Chỉ chọn phạm vi KPI trong bài.
paid = orders.loc[orders["status"].eq("paid")].copy()
assert len(paid) == 9
assert paid["order_id"].is_unique

base_revenue = paid["order_total_vnd"].sum()
print("Paid orders:", len(paid))          # 9
print("Paid order value:", base_revenue)  # 1000000 VND
~~~

Tổng tiền được kiểm tra bằng tay:

\[
120.000+80.000+150.000+100.000
+100.000+200.000+70.000+130.000+50.000
=1.000.000\ \text{VND}.
\]

Vì thế, trong tập **9 đơn paid** có **1.000.000 VND**. Nếu chia các đơn thành những nhóm **không chồng lắp và phủ đầy đủ** tập này, tổng của các nhóm phải bằng 1.000.000 VND.

## 3. groupby theo một chiều: tính doanh thu từng khu vực

**groupby** chia DataFrame thành các nhóm theo giá trị một hoặc nhiều cột, rồi tổng hợp các dòng trong mỗi nhóm. Với một chiều **region**:

~~~python
revenue_by_region = (
    paid.groupby("region", as_index=False, dropna=False)
        .agg(revenue_vnd=("order_total_vnd", "sum"))
        .sort_values("region")
)
print(revenue_by_region)
~~~

| region | revenue_vnd |
| --- | ---: |
| North | 430.000 |
| South | 570.000 |

North có O101 120.000, O102 80.000, O106 100.000, O109 130.000: tổng **430.000 VND**. South có O103 150.000, O104 100.000, O107 200.000, O108 70.000, O110 50.000: tổng **570.000 VND**. Cả hai cộng thành **1.000.000 VND**.

Giải thích cú pháp:

- **groupby("region")**: mọi đơn cùng region được đưa vào cùng một nhóm.
- **as_index=False**: trả region thành cột thông thường thay vì index, dễ dùng cho biểu đồ và xuất CSV.
- **dropna=False**: giữ nhóm có region thiếu, nếu có, để tránh bỏ tiền khỏi tổng; dữ liệu mẫu không có thiếu region.
- **agg(revenue_vnd=("order_total_vnd", "sum"))**: cộng tiền và đặt tên cột đầu ra.
- **sort_values("region")**: sắp xếp kết quả cho dễ đọc, không làm thay đổi số tiền.

### 3.1. Tính cùng lúc doanh thu, số đơn và AOV

Hình thức **named aggregation** của pandas cho phép tính nhiều chỉ số và đặt tên rõ ràng:

~~~python
summary_region = (
    paid.groupby("region", as_index=False, dropna=False)
        .agg(
            order_count=("order_id", "nunique"),
            revenue_vnd=("order_total_vnd", "sum"),
        )
        .sort_values("region")
)
summary_region["aov_vnd"] = (
    summary_region["revenue_vnd"]
    / summary_region["order_count"].replace(0, float("nan"))
)
print(summary_region)
~~~

| region | order_count | revenue_vnd | aov_vnd |
| --- | ---: | ---: | ---: |
| North | 4 | 430.000 | 107.500 |
| South | 5 | 570.000 | 114.000 |

Các giá trị AOV là **giá trị đơn trung bình**, không phải tổng tiền. Muốn AOV toàn bộ phải cộng **tổng tiền và số đơn**, rồi tính lại tỷ lệ, thay vì lấy trung bình các AOV theo khu vực.

### 3.2. Phân biệt size, count và nunique

~~~python
count_check = (
    paid.groupby("region", dropna=False)
        .agg(
            rows=("order_id", "size"),
            non_null_order_ids=("order_id", "count"),
            unique_order_ids=("order_id", "nunique"),
        )
)
print(count_check)
~~~

| Hàm | Kết quả đo | Điểm cần chú ý |
| --- | --- | --- |
| **size** | Số dòng, kể cả dòng có giá trị thiếu trong cột dùng làm chỉ số. | Chỉ bằng số đơn khi một dòng thực sự là một đơn. |
| **count** | Số giá trị **không null** trong cột chỉ định. | Có thể nhỏ hơn size khi khóa thiếu. |
| **nunique** | Số giá trị phân biệt không null theo mặc định. | Đếm khóa duy nhất nhưng **không sửa** SUM tiền khi bảng bị lặp đơn. |

Vì mỗi order_id trong bộ mẫu là duy nhất và có mặt, cả ba cho **North = 4**, **South = 5**. Trong bảng dòng hàng hoặc sự kiện, chúng thường khác nhau.

## 4. groupby nhiều chiều: ngày, khu vực và kênh

Khi truyền danh sách cột cho groupby, mỗi dòng đầu ra đại diện cho **một tổ hợp** các giá trị nhóm. Ví dụ ngày × khu vực:

~~~python
revenue_by_date_region = (
    paid.groupby(
        ["order_date", "region"],
        as_index=False, dropna=False
    )
    .agg(
        order_count=("order_id", "nunique"),
        revenue_vnd=("order_total_vnd", "sum"),
    )
    .sort_values(["order_date", "region"])
)
print(revenue_by_date_region)
~~~

| order_date | region | order_count | revenue_vnd |
| --- | --- | ---: | ---: |
| 2026-11-01 | North | 2 | 200.000 |
| 2026-11-01 | South | 2 | 250.000 |
| 2026-11-02 | North | 2 | 230.000 |
| 2026-11-02 | South | 3 | 320.000 |

Một dòng ở bảng này không còn là một đơn, mà là **một ngày × một khu vực**. Vì các nhóm không chồng lắp, cộng bốn dòng doanh thu vẫn được 1.000.000 VND.

### 4.1. Doanh thu theo ngày và kênh

~~~python
revenue_by_date_channel = (
    paid.groupby(
        ["order_date", "channel"],
        as_index=False, dropna=False
    )
    .agg(
        order_count=("order_id", "nunique"),
        revenue_vnd=("order_total_vnd", "sum"),
    )
    .sort_values(["order_date", "channel"])
)
print(revenue_by_date_channel)
~~~

| order_date | channel | order_count | revenue_vnd |
| --- | --- | ---: | ---: |
| 2026-11-01 | app | 2 | 180.000 |
| 2026-11-01 | web | 2 | 270.000 |
| 2026-11-02 | app | 3 | 380.000 |
| 2026-11-02 | web | 2 | 170.000 |

Ngày 01 có tổng **450.000 VND**; ngày 02 có **550.000 VND**. App tăng từ 180.000 lên 380.000 VND; web giảm từ 270.000 xuống 170.000 VND. Đó mới là **quan sát trong hai ngày giả định**, không chứng minh nguyên nhân từ sản phẩm hay chiến dịch.

### 4.2. Tổng hợp theo cả ba chiều

~~~python
daily_segments = (
    paid.groupby(
        ["order_date", "region", "channel"],
        as_index=False, dropna=False
    )
    .agg(
        order_count=("order_id", "nunique"),
        revenue_vnd=("order_total_vnd", "sum"),
    )
)
print(daily_segments.sort_values(
    ["order_date", "region", "channel"]
))
~~~

Grain của kết quả là **ngày × khu vực × kênh**, giúp đối chiếu sâu hơn nhưng cũng tạo nhiều nhóm nhỏ. Không được cộng **số khách hàng duy nhất** của các ô để thành số khách duy nhất toàn kỳ nếu khách có thể xuất hiện ở nhiều ngày hoặc kênh.

### 4.3. Tổng hợp theo tháng

Vì order_date đã có kiểu datetime, ta có thể tạo **tháng báo cáo**:

~~~python
paid["order_month"] = paid["order_date"].dt.to_period("M")
monthly = (
    paid.groupby("order_month", as_index=False)
        .agg(
            order_count=("order_id", "nunique"),
            revenue_vnd=("order_total_vnd", "sum")
        )
)
print(monthly)
# Mẫu này chỉ thuộc tháng 2026-11: 9 đơn, 1000000 VND.
~~~

Với dữ liệu sự kiện có timestamp UTC, cần **chuyển về múi giờ nghiệp vụ trước khi lấy ngày hoặc tháng**. Nếu không, giao dịch sát nửa đêm có thể bị gán vào sai ngày báo cáo.

## 5. pivot_table: từ bảng dài sang bảng chéo

**groupby** thường cho kết quả dạng **dài** (*long format*), trong đó mỗi dòng chứa khóa nhóm và chỉ số. **pivot_table** biến dữ liệu thành dạng **rộng** (*wide format*), với một chiều ở hàng, một chiều ở cột và mỗi ô chứa kết quả tổng hợp.

### 5.1. Ý nghĩa các tham số

~~~python
pd.pivot_table(
    paid,                        # DataFrame đầu vào
    index="order_date",          # Chiều ở hàng
    columns="channel",           # Chiều ở cột
    values="order_total_vnd",    # Cột giá trị
    aggfunc="sum",               # Tổng tiền trong ô
    fill_value=0,                # Điền 0 khi tổ hợp vắng mặt (nếu phù hợp)
    observed=True,               # Nhóm categorical đã xuất hiện trong dữ liệu
)
~~~

**aggfunc="sum"** là điều phải chú ý: nếu không truyền aggfunc, pivot_table mặc định thường dùng **mean**, tức là giá trị trung bình của các dòng trong ô thay vì doanh thu tổng.

### 5.2. Pivot theo ngày × kênh

~~~python
revenue_pivot = pd.pivot_table(
    paid,
    index="order_date",
    columns="channel",
    values="order_total_vnd",
    aggfunc="sum",
    fill_value=0,
    observed=True,
).sort_index()
print(revenue_pivot)
~~~

| order_date | app | web |
| --- | ---: | ---: |
| 2026-11-01 | 180.000 | 270.000 |
| 2026-11-02 | 380.000 | 170.000 |

Các con số trong ô là **tổng giá trị đơn paid**, không phải giá trị một đơn riêng lẻ. Chúng bằng chính bốn nhóm ở mục 4.1 nhưng được trình bày để so sánh theo chiều ngang.

Thêm tổng tiền từng ngày:

~~~python
revenue_pivot["total_per_day_vnd"] = (
    revenue_pivot[["app", "web"]].sum(axis=1)
)
print(revenue_pivot)
# Ngày 01: 450000; ngày 02: 550000.
~~~

Với pandas, **axis=1** ở đây nghĩa là cộng **ngang qua các cột** trên từng hàng. Sau khi đã có cột tổng, không cộng toàn bộ bảng nữa vì sẽ cộng **cả tiền theo kênh và cột tổng**, dẫn đến đếm đôi.

### 5.3. Pivot theo khu vực × kênh có tổng biên

**margins=True** bổ sung dòng và cột tổng. Dùng hai chiều dạng chuỗi cho ví dụ dễ theo dõi:

~~~python
region_channel_pivot = pd.pivot_table(
    paid,
    index="region",
    columns="channel",
    values="order_total_vnd",
    aggfunc="sum",
    fill_value=0,
    observed=True,
    margins=True,
    margins_name="Tổng",
)
print(region_channel_pivot)
assert region_channel_pivot.loc["Tổng", "Tổng"] == 1_000_000
~~~

| region | app | web | Tổng |
| --- | ---: | ---: | ---: |
| North | 210.000 | 220.000 | 430.000 |
| South | 350.000 | 220.000 | 570.000 |
| **Tổng** | **560.000** | **440.000** | **1.000.000** |

Tổng doanh thu phải đọc ở **ô giao của dòng Tổng và cột Tổng**. Không dùng tổng của **tất cả ô**, bởi bảng đã chứa cả các giá trị gốc và tổng biên. Nếu gọi sum trên toàn ma trận, những giá trị thuộc dòng/cột Tổng sẽ bị tính lặp.

### 5.4. Pivot nhiều chỉ số và cột phân cấp

Nếu muốn bảng chéo vừa có số đơn vừa có tổng tiền, cần cung cấp **nhiều values** và **aggfunc tương ứng**. Trong tập này mỗi dòng đã là một đơn:

~~~python
paid_metrics = paid.assign(order_counter=1)

metrics_pivot = pd.pivot_table(
    paid_metrics,
    index="region",
    columns="channel",
    values=["order_counter", "order_total_vnd"],
    aggfunc={
        "order_counter": "sum",
        "order_total_vnd": "sum",
    },
    fill_value=0,
    observed=True,
)
print(metrics_pivot)
~~~

Các cột kết quả có cấu trúc **MultiIndex**: một cấp tên chỉ số, cấp còn lại là kênh. Ví dụ:

~~~python
print(metrics_pivot.loc["North", ("order_total_vnd", "web")])
# 220000
print(metrics_pivot.loc["South", ("order_counter", "app")])
# 3
~~~

Chỉ dùng **order_counter=1** để đếm số đơn vì đã kiểm tra một dòng trên mỗi order_id. Nếu DataFrame đầu vào có một dòng trên mỗi **dòng hàng**, SUM(order_counter) sẽ đếm dòng hàng thay vì đơn.

Có thể làm phẳng cột nếu cần xuất thành tệp CSV:

~~~python
flat_metrics = metrics_pivot.copy()
flat_metrics.columns = [
    f"{measure}_{channel}"
    for measure, channel in flat_metrics.columns
]
flat_metrics = flat_metrics.reset_index()
print(flat_metrics.head())
~~~

## 6. So sánh groupby, pivot_table, pivot và unstack

| Phương pháp | Khi nên dùng | Điểm khác biệt |
| --- | --- | --- |
| **groupby + agg** | Tính nhiều chỉ số theo nhóm, thường ở định dạng dài. | Tường minh tên phép tính và grain của kết quả. |
| **pivot_table** | Dựng bảng chéo khi **nhiều bản ghi cùng thuộc một ô**. | Có aggfunc, fill_value, margins. |
| **pivot** | Mỗi cặp khóa hàng × cột đã có **một giá trị duy nhất**, không cần tổng hợp. | Gặp cặp khóa trùng thường báo lỗi vì không biết chọn giá trị nào. |
| **groupby + unstack** | Đã tổng hợp theo nhiều chiều rồi muốn trải một chiều thành cột. | Có thể cho kết quả tương tự pivot_table. |

Ví dụ dựng bảng chéo tương đương từ groupby:

~~~python
from_groupby = (
    paid.groupby(["order_date", "channel"])["order_total_vnd"]
        .sum()
        .unstack("channel", fill_value=0)
        .sort_index()
)
print(from_groupby)

expected_pivot = pd.pivot_table(
    paid,
    index="order_date",
    columns="channel",
    values="order_total_vnd",
    aggfunc="sum",
    fill_value=0,
    observed=True,
).sort_index()
assert from_groupby.equals(expected_pivot)
~~~

Với dữ liệu mẫu, kết quả giống nhau. Trên nguồn thực tế, cần kiểm tra các **giá trị nhóm null**, categorical chưa từng xuất hiện và tùy chọn của phiên bản pandas, vì các thao tác có thể giữ/bỏ tổ hợp khác nhau.

Không viết trực tiếp:

~~~python
# Không phù hợp với dữ liệu đơn hàng có nhiều dòng mỗi ô:
# paid.pivot(index="region",
#            columns="channel",
#            values="order_total_vnd")
~~~

Trong tập dữ liệu có nhiều đơn thuộc **North–web**, pivot đơn thuần không biết nên lấy tiền của đơn nào. Ta cần **cộng** các đơn trong ô, nghĩa là dùng pivot_table với aggfunc="sum" hoặc groupby rồi pivot sau khi đã tổng hợp.

## 7. Đừng lấy trung bình của các trung bình sai cấp

**AOV** là tỷ số của hai thành phần:

\[
\mathrm{AOV}=
\frac{\text{Tổng giá trị đơn paid}}{\text{Số đơn paid}}.
\]

Toàn bộ chín đơn có:

\[
\mathrm{AOV}_{\text{all}}=
\frac{1.000.000}{9}
\approx111.111{,}11\text{ VND/đơn}.
\]

AOV North bằng 430.000/4 = **107.500 VND/đơn**, South bằng 570.000/5 = **114.000 VND/đơn**. Nếu tính trung bình giản đơn của hai AOV:

\[
\frac{107.500+114.000}{2}
=110.750\text{ VND/đơn},
\]

kết quả khác giá trị chung. Nguyên nhân là North có **4 đơn**, South có **5 đơn**, nên hai AOV nhóm không có cùng trọng số.

Trung bình **có trọng số theo số đơn** mới là kết quả đúng:

\[
\frac{4\times107.500+5\times114.000}{4+5}
=\frac{1.000.000}{9}
\approx111.111{,}11.
\]

### 7.1. Tính AOV đúng cấp từ groupby

~~~python
overall_aov = (
    summary_region["revenue_vnd"].sum()
    / summary_region["order_count"].sum()
)
wrong_aov = summary_region["aov_vnd"].mean()
print("AOV chung:", round(overall_aov, 2))   # 111111.11
print("AOV trung bình nhóm:", wrong_aov)    # 110750.0 (khác)
~~~

Trên dữ liệu lớn, sự khác biệt có thể rất đáng kể. Ví dụ **riêng biệt**, không cộng với bảng 11 đơn: một ngày có 10 đơn AOV 100.000 VND và ngày khác có 90 đơn AOV 200.000 VND. Trung bình hai ngày không trọng số là **150.000 VND**, nhưng AOV của 100 đơn là:

\[
\frac{10\times100.000+90\times200.000}{100}
=190.000\text{ VND/đơn}.
\]

Khi dùng pivot_table với **aggfunc="mean"**, mỗi ô có thể là **AOV đúng của ô** nếu một dòng nguồn là một đơn; nhưng **AVG các ô AOV** để lấy AOV chung sẽ sai khi các ô có số đơn khác nhau. Vì vậy nên lưu đồng thời **revenue_vnd** và **order_count**, sau đó chia ở cấp báo cáo mong muốn.

### 7.2. AOV theo từng ô ngày hoặc khu vực × kênh

~~~python
region_channel = (
    paid.groupby(["region", "channel"], as_index=False)
        .agg(
            order_count=("order_id", "nunique"),
            revenue_vnd=("order_total_vnd", "sum"),
        )
)
region_channel["aov_vnd"] = (
    region_channel["revenue_vnd"] / region_channel["order_count"]
)
print(region_channel)
~~~

| region | channel | order_count | revenue_vnd | aov_vnd |
| --- | --- | ---: | ---: | ---: |
| North | app | 2 | 210.000 | 105.000 |
| North | web | 2 | 220.000 | 110.000 |
| South | app | 3 | 350.000 | khoảng 116.667 |
| South | web | 2 | 220.000 | 110.000 |

Để tổng hợp AOV của South, ta lấy (350.000 + 220.000)/(3 + 2) = **114.000**, không lấy trung bình đơn giản giữa 116.667 và 110.000.

## 8. Dữ liệu thiếu, trạng thái, trùng khóa và ô trống

### 8.1. Nhóm thiếu giá trị có thể làm mất doanh thu

Khi region null, groupby theo mặc định thường **bỏ** nhóm thiếu; tổng các nhóm có thể thấp hơn tổng nguồn. Một lựa chọn để kiểm tra:

~~~python
revenue_including_null_groups = (
    paid.groupby("region", dropna=False)["order_total_vnd"]
        .sum()
)

# Có thể gắn nhãn thiếu cho mục đích hiển thị.
reportable = paid.copy()
reportable["region_report"] = (
    reportable["region"].fillna("Chưa xác định")
)
~~~

Không tự mặc định khách thiếu region thuộc North hoặc South. Nếu chiều phân tích cần một nhóm “chưa xác định”, hãy dùng tên rõ ràng và bảo đảm không trùng với tên hợp lệ có sẵn.

### 8.2. fill_value=0 không thay thế kiểm tra đầy đủ nguồn

Với một ô ngày × kênh không xuất hiện trong pivot_table, điền **0** hợp lý nếu mọi đơn đã được nạp đầy đủ và thực sự không có đơn paid ở tổ hợp đó. Nhưng nếu pipeline web lỗi tracking hoặc bản ghi chưa đến, **giá trị chưa biết** không phải doanh thu 0.

Nên đi kèm dữ liệu chất lượng nguồn, thời điểm chốt kỳ, tỷ lệ phủ sự kiện và trạng thái hoàn tất. Đặc biệt với báo cáo theo giờ/ngày hiện tại, không nên cho các ô chưa đủ dữ liệu trông giống những ô kinh doanh thật sự bằng 0.

### 8.3. Bản ghi trùng và JOIN một–nhiều

Nếu O101 có hai dòng hàng và một thao tác JOIN đưa **order_total_vnd = 120.000** lên cả hai dòng, SUM trong groupby sẽ cộng O101 hai lần. Lỗi không tự biến mất khi chuyển sang pivot_table.

~~~python
# Trên bảng một dòng/đơn:
assert paid["order_id"].notna().all()
assert paid["order_id"].is_unique
~~~

Nếu làm việc với bảng ở grain dòng hàng, cần dùng giá trị tiền dòng hàng theo định nghĩa, hoặc tổng hợp về một dòng trên **mỗi order_id** trước khi SUM giá trị cấp đơn. Không dùng tập các **giá trị tiền phân biệt** để khử trùng, bởi hai đơn hoàn toàn có thể có cùng giá trị; trong mẫu, O104 và O106 đều là **100.000 VND** nhưng là hai đơn khác nhau.

### 8.4. Trạng thái và thời gian chốt kỳ

Chỉ số trong bài dùng trạng thái **paid ở thời điểm trích xuất**. Nếu sau đó một đơn được hoàn tiền, báo cáo chạy lại trên snapshot mới có thể cho kết quả khác. Báo cáo kế toán hoặc dòng tiền phải xác định ngày đặt đơn, ngày thanh toán, ngày hoàn tiền và cách ghi nhận từng khoản.

Tương tự, một ngày ở múi giờ Việt Nam có thể khác ngày UTC. Trước khi dùng groupby theo ngày, cần thống nhất time zone. Ví dụ với cột timestamp đã có timezone UTC:

~~~python
# Ví dụ cú pháp; không phải cột có trong orders mẫu.
# report_date = (
#     df["event_ts_utc"]
#       .dt.tz_convert("Asia/Ho_Chi_Minh")
#       .dt.date
# )
~~~

Không được gọi tz_convert trên một cột datetime chưa gắn timezone mà không biết thời gian gốc; cần xác định timezone và chuẩn hóa theo hợp đồng nguồn.

### 8.5. Không phải chỉ số nào cũng cộng theo nhóm được

Doanh thu của các đơn được gán **duy nhất** vào ngày × khu vực × kênh là số đo có thể cộng qua những nhóm không chồng lắp. Nhưng **số khách hàng duy nhất** của hai ngày không tự cộng được nếu một người mua cả hai ngày; **tỷ lệ chuyển đổi** không được SUM; **tồn kho cuối ngày** không được cộng qua thời gian như doanh số.

Khi đổi từ báo cáo chi tiết sang báo cáo tổng, luôn hỏi: có thể SUM chỉ số này, hay cần cộng **tử số và mẫu số** để tính lại?

## 9. Đối soát các bảng tổng hợp với dữ liệu gốc

Một bước kiểm chứng nên có **ít nhất**: số đơn, tổng tiền, kết quả theo các chiều và kiểm tra nhóm. Chạy các đoạn mã dưới sau khi đã tạo những DataFrame ở trên:

~~~python
base_count = paid["order_id"].nunique()
base_revenue = paid["order_total_vnd"].sum()
assert base_count == 9
assert base_revenue == 1_000_000

# Mỗi đơn được gán đúng một region.
assert summary_region["order_count"].sum() == base_count
assert summary_region["revenue_vnd"].sum() == base_revenue

# Mỗi đơn được gán đúng một ngày và region, hoặc ngày và channel.
assert revenue_by_date_region["order_count"].sum() == base_count
assert revenue_by_date_region["revenue_vnd"].sum() == base_revenue
assert revenue_by_date_channel["order_count"].sum() == base_count
assert revenue_by_date_channel["revenue_vnd"].sum() == base_revenue

# Pivot có cột tổng: chỉ lấy một loại tổng để tránh đếm hai lần.
assert revenue_pivot["total_per_day_vnd"].sum() == base_revenue
assert revenue_pivot[["app", "web"]].to_numpy().sum() == base_revenue

# Pivot có margins: ô tổng cuối đã là toàn bộ giá trị.
assert region_channel_pivot.loc["Tổng", "Tổng"] == base_revenue

overall_aov = base_revenue / base_count
assert abs(overall_aov - 1_000_000 / 9) < 1e-9
print("Revenue check passed:", base_revenue)
~~~

Tổng toàn bảng bằng nhau vẫn có thể **che lỗi bù trừ giữa các nhóm**. Khi yêu cầu đối soát sâu, hãy so sánh theo đúng bộ khóa ngày × kênh.

~~~python
# Đưa pivot chưa gồm cột tổng về dạng dài để đối chiếu từng ô.
long_pivot = (
    revenue_pivot[["app", "web"]]
        .stack()
        .rename("from_pivot")
        .reset_index()
)
long_pivot.columns = ["order_date", "channel", "from_pivot"]

compare = revenue_by_date_channel.merge(
    long_pivot,
    on=["order_date", "channel"],
    how="outer",
    validate="one_to_one",
    indicator=True,
)
assert compare["_merge"].eq("both").all()
assert compare["revenue_vnd"].eq(compare["from_pivot"]).all()
print("Đối soát các ô ngày × kênh: PASS")
~~~

Ví dụ có đủ cả bốn tổ hợp ngày × kênh. Trong bộ dữ liệu khác, một tổ hợp có thể không xuất hiện ở bảng dài nhưng lại được tạo bởi pivot với fill_value=0; khi đó phải so sánh sau khi thống nhất **cách xử lý các ô trống**.

Các phép kiểm tra này xác minh sự nhất quán của các phép tổng hợp, **không chứng minh mọi bản ghi nguồn đã đúng**. Nếu đơn bị trùng ngay từ nguồn hoặc kênh được gán sai, hai bảng vẫn có thể cùng sai. Cần thêm kiểm tra chất lượng nguồn và đối soát nghiệp vụ.

## 10. Diễn giải bảng tổng hợp cho quyết định kinh doanh

Nhận định mô tả từ bộ dữ liệu mẫu:

| Chỉ số | Quan sát | Giới hạn kết luận |
| --- | --- | --- |
| Tổng giá trị đơn paid | **1.000.000 VND**, 9 đơn | Không phải doanh thu thuần kế toán. |
| Theo khu vực | North **430.000**, South **570.000 VND** | Tổng tiền không điều chỉnh theo quy mô khách hoặc lượng truy cập. |
| Theo kênh | app **560.000**, web **440.000 VND** | App có tổng lớn hơn, không chứng minh kênh này có hiệu quả chuyển đổi tốt hơn. |
| Theo ngày | Ngày 01 **450.000**, ngày 02 **550.000 VND** | Chỉ hai ngày, chưa đủ để suy ra xu hướng bền vững. |
| AOV toàn bộ | Khoảng **111.111 VND/đơn** | Chỉ tính trên 9 đơn paid, không phải mức lợi nhuận. |

Hướng phân tích tiếp có thể là:

- **Tách số đơn và AOV:** app có nhiều đơn hơn hay giá trị đơn cao hơn?
- **Thêm mẫu số chuyển đổi:** cần số phiên/người dùng đủ điều kiện ở cùng kỳ để so sánh tỷ lệ chuyển đổi theo kênh.
- **Theo dõi chuỗi thời gian dài hơn:** tránh kết luận tác động chương trình chỉ từ chênh lệch hai ngày.
- **Xem chất lượng nguồn và cơ cấu nhóm:** tracking có đủ, kênh có nhiều khách quay lại hơn, có chi phí marketing khác nhau không?
- **Kiểm định khi cần kết luận nguyên nhân:** thiết kế thử nghiệm hoặc phân tích quan sát có giả định rõ ràng; groupby và pivot_table chỉ cung cấp bằng chứng mô tả.

Mục tiêu của bảng tổng hợp không chỉ là báo con số, mà còn đặt được câu hỏi tiếp theo có thể kiểm tra bằng dữ liệu.

## 11. Bài tập thực hành

### Bài A — groupby theo một và nhiều nhóm

Dùng đúng **11 đơn giả định** ở mục 2, trong đó **9 đơn paid** thuộc KPI:

1. Viết code tính **order_count, revenue_vnd, aov_vnd** theo channel.
2. Tính tổng paid theo region và đối soát với tổng 9 đơn.
3. Tính doanh thu theo ngày × channel. Ngày 01 kênh nào có doanh thu lớn hơn? Ngày 02 thì sao?
4. Vì sao không thể dùng trực tiếp cả 11 đơn để tính chỉ số paid đã được định nghĩa?

### Bài B — pivot_table, tổng biên và ô trống

1. Dựng bảng chéo **region × channel**, mỗi ô là tổng tiền đơn paid.
2. Thêm tổng hàng/cột bằng margins, chỉ ra tổng toàn bộ và giải thích vì sao không SUM cả bảng đã chứa margins.
3. Dùng groupby rồi unstack để dựng bảng tương đương.
4. Nếu không có đơn nào ở một ô, khi nào điền 0 là đúng, khi nào phải giữ trạng thái **chưa biết**?

### Bài C — AOV sai cấp

Một đồng nghiệp tính:

~~~python
wrong_overall_aov = summary_region["aov_vnd"].mean()
~~~

1. Kết quả sai là bao nhiêu? AOV chung đúng là bao nhiêu?
2. Vì sao hai con số khác nhau?
3. Viết công thức tính AOV chung từ hai cột **revenue_vnd** và **order_count** của summary_region.

### Bài D — JOIN làm nhân bản doanh thu

Giả sử bảng orders đã JOIN với chi tiết dòng hàng, khiến đơn **O101** trị giá **120.000 VND** xuất hiện **hai lần** trong tập paid, còn mọi đơn khác xuất hiện một lần.

1. SUM(order_total_vnd) trong tập đã JOIN là bao nhiêu?
2. Vì sao COUNT DISTINCT order_id vẫn có thể bằng 9?
3. Đề xuất hai phép kiểm tra hoặc cách sửa để không cộng trùng giá trị cấp đơn.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài A:** App có **5 đơn, 560.000 VND**, AOV **112.000 VND**; web có **4 đơn, 440.000 VND**, AOV **110.000 VND**. North **430.000 VND**, South **570.000 VND**; tổng **1.000.000 VND**. Ngày 01 web **270.000** > app **180.000**; ngày 02 app **380.000** > web **170.000 VND**. Đơn cancelled và refunded nằm ngoài KPI status = paid. Muốn doanh thu thuần cần định nghĩa nghiệp vụ và dữ liệu hoàn tiền riêng.

~~~python
by_channel = (
    paid.groupby("channel", as_index=False)
        .agg(
            order_count=("order_id", "nunique"),
            revenue_vnd=("order_total_vnd", "sum"),
        )
)
by_channel["aov_vnd"] = (
    by_channel["revenue_vnd"] / by_channel["order_count"]
)
~~~

**Bài B:** North–app **210.000**, North–web **220.000**, South–app **350.000**, South–web **220.000 VND**. Các tổng biên là North **430.000**, South **570.000**, app **560.000**, web **440.000**, Tổng/Tổng **1.000.000 VND**. Không cộng lại tổng biên với ô gốc. Nếu nguồn đầy đủ và thực tế không có đơn ở tổ hợp đó, 0 là phù hợp; nếu pipeline thiếu dữ liệu thì chưa biết không đồng nghĩa 0.

**Bài C:** Trung bình không trọng số hai AOV khu vực là **110.750 VND**, trong khi AOV chung = **1.000.000/9 ≈ 111.111,11 VND**. Khác nhau vì North có 4 đơn, South có 5 đơn:

~~~python
overall_aov = (
    summary_region["revenue_vnd"].sum()
    / summary_region["order_count"].sum()
)
~~~

**Bài D:** Đơn O101 bị cộng thêm **120.000 VND**, nên SUM sai tăng từ **1.000.000** lên **1.120.000 VND**. COUNT DISTINCT order_id vẫn bằng 9 vì không có mã đơn mới. Kiểm tra mỗi order_id chỉ có một dòng ở grain đơn; dùng bảng orders hoặc tổng hợp đúng một dòng/đơn theo quy tắc nghiệp vụ trước khi SUM. Không SUM DISTINCT **giá trị tiền** vì nhiều đơn khác nhau có thể bằng tiền.

</details>

## Ghi nhớ

- **groupby** tổng hợp dữ liệu theo các nhóm; **pivot_table** chuyển các tổng hợp thành bảng chéo để đối chiếu nhiều chiều.
- **Grain, trạng thái đơn và thời điểm ghi nhận** phải được xác định trước khi SUM. groupby và pivot_table không tự sửa đơn hàng trùng hoặc tiền bị nhân bản do JOIN.
- Với pivot_table, dùng **aggfunc="sum"** khi cần tổng tiền; hiểu ý nghĩa **fill_value=0**, **observed** và **margins=True**.
- **AOV chung = tổng tiền / tổng số đơn**, không phải trung bình giản đơn của AOV nhóm có số đơn khác nhau.
- Luôn **đối soát với KPI nền** và kiểm tra chất lượng dữ liệu, nhất là khi chuyển từ bảng dài sang bảng chéo hoặc đổi cấp tổng hợp.

Trước khi dùng một bảng doanh thu trong báo cáo, hãy hỏi: **“Mỗi dòng nguồn là gì, tiền đã được cộng đúng cấp chưa, và tổng các nhóm có khớp với phạm vi KPI đã định không?”**
