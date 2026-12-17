# Kiểm tra khóa trùng khi đổi dạng bằng pivot, pivot_table và melt

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **khóa bản ghi nguồn** với **khóa của ô trong bảng chéo**, nhận biết khi nào khóa trùng là lỗi và khi nào là nhiều quan sát hợp lệ.
2. Giải thích hành vi khác nhau của **DataFrame.pivot**, **pivot_table** và **melt**, đặc biệt khi nhiều dòng cùng ánh xạ tới một ô.
3. Kiểm tra tính duy nhất, số lượng bản ghi và độ đầy đủ của các khóa **trước và sau khi đổi dạng** bằng pandas.
4. Chọn đúng hàm tổng hợp (sum, mean, count, nunique), không để **pivot_table âm thầm che bản ghi nguồn trùng** hoặc làm KPI sai.
5. Đổi dạng rộng ↔ dài theo cách có thể kiểm chứng, giữ định danh gốc khi cần khôi phục dữ liệu, và đánh giá giới hạn của phép đổi dạng đã tổng hợp.

Trong module **DATA_ANALYTICS**, nhà phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và đề xuất quyết định có căn cứ. Trong phần **NumPy và pandas nâng cao**, đổi dạng bảng giúp chuẩn bị dữ liệu cho kiểm tra và trực quan hóa. Tuy nhiên, nếu hiểu nhầm **mỗi dòng đại diện cho điều gì**, phép đổi dạng có thể trả lỗi, làm mất chi tiết hoặc tạo ra bảng tổng hợp trông hợp lý nhưng chứa doanh thu sai.

## 1. Ba phép đổi dạng, ba cách xử lý dữ liệu

**Dạng dài** (*long/tidy format*) thường có một dòng cho mỗi quan sát, cùng các cột định danh, tên biến và giá trị. **Dạng rộng** (*wide format*) đặt các giá trị của một chiều vào nhiều cột.

| Thao tác pandas | Điều cần có | Khi có hai dòng cùng khóa ô |
| --- | --- | --- |
| **pivot** | Một giá trị duy nhất cho mỗi tổ hợp **index × columns**. | **Báo lỗi** vì không biết chọn dòng nào cho ô. |
| **pivot_table** | Có thể có nhiều quan sát trong một ô; dùng **aggfunc** để gộp. | **Tổng hợp** các dòng bằng sum, mean, count...; có thể che dữ liệu nguồn trùng nếu không kiểm tra trước. |
| **melt** | Chọn **id_vars** giữ nguyên và **value_vars** đưa thành các cặp tên biến–giá trị. | **Không tổng hợp hoặc loại trùng**; mỗi dòng nguồn thường sinh một dòng cho mỗi biến được melt. |

Hai loại “trùng khóa” rất dễ bị nhầm:

- **Trùng khóa bản ghi nguồn:** Ví dụ cùng order_id xuất hiện hai lần trong bảng quy định một dòng trên mỗi đơn. Đây là dấu hiệu cần xác minh nạp lặp, phiên bản hoặc grain.
- **Trùng khóa ô sau khi chọn chiều pivot:** Ví dụ hai đơn khác nhau thuộc **cùng ngày, khu vực và kênh bán**. Hai đơn là hợp lệ, nhưng cùng ô báo cáo; chúng phải được **tổng hợp** nếu KPI là doanh thu theo ngày × khu vực × kênh.

**Thông điệp chính:** Trước khi xử lý “duplicate”, phải nói rõ **trùng theo khóa nào và ở grain nào**. Không xóa đơn hợp lệ chỉ vì chúng cùng một nhóm.

## 2. Dữ liệu thực hành: đơn hàng có khóa ô trùng hợp lệ

Giả sử mỗi dòng của bảng **orders** là một đơn đã thanh toán; **order_id** là khóa duy nhất. Giá trị tiền là VND, ngày đã được chuẩn hóa theo múi giờ nghiệp vụ. Đây là dữ liệu **giả định để học**, không phải doanh thu của doanh nghiệp thực.

| order_id | order_date | region | channel | amount_vnd |
| --- | --- | --- | --- | ---: |
| O101 | 2026-11-01 | North | web | 120.000 |
| O102 | 2026-11-01 | North | app | 80.000 |
| O103 | 2026-11-01 | South | web | 150.000 |
| O104 | 2026-11-01 | South | app | 100.000 |
| O105 | 2026-11-02 | North | web | 100.000 |
| O106 | 2026-11-02 | South | app | 200.000 |
| O107 | 2026-11-02 | South | app | 50.000 |

Tổng giá trị đúng trên **7 đơn**:

\[
120.000+80.000+150.000+100.000
+100.000+200.000+50.000
=800.000\text{ VND}.
\]

Đề bài kinh doanh: “Tạo bảng chéo với **hàng là (order_date, region)** và **cột là channel**, ô chứa **tổng giá trị các đơn**.”

Tại ô **(2026-11-02, South, app)** có **hai đơn khác nhau**:

\[
O106: 200.000,\quad O107:50.000
\quad\Longrightarrow\quad
\text{Doanh thu ô}=250.000\text{ VND}.
\]

Điều này tạo **trùng khóa ô**, nhưng **không trùng order_id**. Nếu xóa một dòng để ép pivot chạy thì sẽ mất một đơn hợp lệ.

### 2.1. Tạo bảng mẫu bằng pandas

Mã trong bài tương thích với cách dùng thông dụng của pandas. Chạy các đoạn theo thứ tự trong cùng Python notebook/phiên làm việc; chúng chỉ thao tác trên DataFrame ở bộ nhớ.

~~~python
import numpy as np
import pandas as pd

orders = pd.DataFrame([
    ("O101", "2026-11-01", "North", "web", 120_000),
    ("O102", "2026-11-01", "North", "app", 80_000),
    ("O103", "2026-11-01", "South", "web", 150_000),
    ("O104", "2026-11-01", "South", "app", 100_000),
    ("O105", "2026-11-02", "North", "web", 100_000),
    ("O106", "2026-11-02", "South", "app", 200_000),
    ("O107", "2026-11-02", "South", "app", 50_000),
], columns=[
    "order_id", "order_date", "region", "channel", "amount_vnd"
])

# Chọn kiểu dữ liệu rõ ràng; giữ ngày dưới dạng chuỗi ISO
# để dễ đọc khóa trong ví dụ này.
orders["amount_vnd"] = pd.to_numeric(
    orders["amount_vnd"], errors="raise"
)

assert len(orders) == 7
assert orders.columns.is_unique
assert orders["order_id"].notna().all()
assert orders["order_id"].is_unique
assert orders[["order_date", "region", "channel"]].notna().all().all()
assert orders["amount_vnd"].sum() == 800_000
~~~

**Vì sao kiểm tra cả tên cột?** Pandas cho phép một số bảng mang **nhãn cột trùng nhau**. Nếu có hai cột cùng tên channel hoặc amount_vnd, lựa chọn cột khi reshape có thể gây lỗi, lấy nhiều cột ngoài dự kiến hoặc tạo kết quả khó diễn giải. Nên yêu cầu **orders.columns.is_unique** trước khi xây dựng KPI.

## 3. Kiểm tra trùng khóa trước khi pivot

### 3.1. Khóa nguồn khác khóa ô báo cáo

~~~python
source_key = ["order_id"]
cell_key = ["order_date", "region", "channel"]

# Nguồn quy định một dòng cho mỗi order_id.
source_duplicates = orders.loc[
    orders.duplicated(source_key, keep=False)
]
assert source_duplicates.empty

# Một ô bảng chéo có thể nhận nhiều đơn hợp lệ.
cell_duplicates = orders.loc[
    orders.duplicated(cell_key, keep=False),
    cell_key + ["order_id", "amount_vnd"]
].sort_values(cell_key + ["order_id"])

print(cell_duplicates)
~~~

Kết quả cell_duplicates:

| order_date | region | channel | order_id | amount_vnd |
| --- | --- | --- | --- | ---: |
| 2026-11-02 | South | app | O106 | 200.000 |
| 2026-11-02 | South | app | O107 | 50.000 |

**duplicated(..., keep=False)** đánh dấu **mọi dòng trong nhóm khóa trùng**. Nếu dùng keep="first", pandas chỉ đánh dấu các dòng từ lần xuất hiện thứ hai trở đi; điều đó hữu ích để kiểm tra số dòng dư nhưng không hiện đầy đủ cả nhóm cần điều tra.

### 3.2. Đếm số dòng và số đơn trong mỗi ô

~~~python
cell_profile = (
    orders.groupby(cell_key, dropna=False, as_index=False)
          .agg(
              source_rows=("order_id", "size"),
              unique_orders=("order_id", "nunique"),
              revenue_vnd=("amount_vnd", "sum"),
          )
          .sort_values(cell_key)
)

print(cell_profile)
assert len(cell_profile) == 6       # Sáu ô có giao dịch thật.
assert cell_profile["source_rows"].sum() == 7
assert cell_profile["unique_orders"].sum() == 7
assert cell_profile["revenue_vnd"].sum() == 800_000
~~~

Đặc biệt, ô (2026-11-02, South, app) có:

- **source_rows = 2**;
- **unique_orders = 2**;
- **revenue_vnd = 250.000**.

Nếu nguồn **được yêu cầu một dòng/đơn**, source_rows lớn hơn unique_orders trong **một ô** là tín hiệu có order_id lặp tại ô đó; nhưng để bắt tất cả lỗi nguồn vẫn phải kiểm tra **order_id trên toàn bảng**. Một đơn sai gán sang hai ô khác nhau có thể không tạo chênh lệch trong từng ô mà vẫn làm tổng doanh thu bị đếm hai lần.

## 4. pivot yêu cầu mỗi ô chỉ có một giá trị

Khi gọi pivot trực tiếp trên bảy đơn:

~~~python
try:
    direct_pivot = orders.pivot(
        index=["order_date", "region"],
        columns="channel",
        values="amount_vnd",
    )
except ValueError as exc:
    print("pivot không thực hiện được:", exc)
~~~

Với dữ liệu mẫu, pandas báo lỗi dạng **“Index contains duplicate entries, cannot reshape”** (chi tiết thông báo có thể thay đổi theo phiên bản). Lý do: một ô (ngày 02, South, app) cần chứa cả 200.000 và 50.000, trong khi **pivot không có tham số aggfunc** để quyết định cộng hay chọn giá trị nào.

**Đây là lỗi đúng và hữu ích:** nó buộc người phân tích nhận ra cấu trúc khóa không phù hợp với phép pivot trực tiếp.

Không nên “sửa lỗi” theo cách:

~~~python
# SAI cho bài toán tổng doanh thu: loại bỏ O107 hợp lệ.
bad = orders.drop_duplicates(
    ["order_date", "region", "channel"],
    keep="first",
)
print(bad["amount_vnd"].sum())  # 750000, thiếu 50000 VND.
~~~

Kết quả giảm từ **800.000** còn **750.000 VND** vì O107 bị xóa, mặc dù đây là một đơn độc lập.

**Quy tắc:** Chỉ dùng pivot khi mỗi tổ hợp hàng × cột đã thực sự có **một giá trị duy nhất theo grain mong đợi**, hoặc sau khi đã tổng hợp về một dòng/ô.

## 5. pivot_table: gộp các bản ghi cùng ô bằng aggfunc

Để tính tổng giá trị đơn cho mỗi ô, dùng **pivot_table(..., aggfunc="sum")**:

~~~python
revenue_wide = orders.pivot_table(
    index=["order_date", "region"],
    columns="channel",
    values="amount_vnd",
    aggfunc="sum",
    observed=True,
)

print(revenue_wide)
assert revenue_wide.loc[("2026-11-02", "South"), "app"] == 250_000
assert np.nansum(revenue_wide.to_numpy()) == 800_000
~~~

| order_date | region | app | web |
| --- | --- | ---: | ---: |
| 2026-11-01 | North | 80.000 | 120.000 |
| 2026-11-01 | South | 100.000 | 150.000 |
| 2026-11-02 | North | NaN | 100.000 |
| 2026-11-02 | South | 250.000 | NaN |

Có **4 tổ hợp ngày × khu vực** ở hàng và **2 kênh** ở cột, tức **8 vị trí ô tiềm năng**. Trong đó **6 ô có đơn**, **2 ô không có quan sát**. Ô bị thiếu không đại diện cho một đơn có giá trị null: nó là một tổ hợp không hiện diện trong bảng nguồn mẫu.

Ở bộ dữ liệu này, nguồn được giả định đã nạp đủ; nếu muốn trình bày báo cáo, có thể dùng fill_value=0:

~~~python
revenue_wide_zero = orders.pivot_table(
    index=["order_date", "region"],
    columns="channel",
    values="amount_vnd",
    aggfunc="sum",
    fill_value=0,
    observed=True,
)
print(revenue_wide_zero)
~~~

Tuy nhiên, trong dữ liệu thật, **ô thiếu vì nguồn chưa đến không đồng nghĩa doanh thu 0**. Nên chỉ điền 0 khi đã xác nhận kỳ đầy đủ, cột nhóm hợp lệ và việc không có dòng mang ý nghĩa không phát sinh giao dịch.

### 5.1. Mặc định mean là bẫy khi đo tổng tiền

Nếu không chỉ định aggfunc, pivot_table mặc định thường dùng **mean** (trung bình), không phải sum. Có thể minh họa minh bạch:

~~~python
mean_wide = orders.pivot_table(
    index=["order_date", "region"],
    columns="channel",
    values="amount_vnd",
    aggfunc="mean",
    observed=True,
)

print(mean_wide.loc[("2026-11-02", "South"), "app"])
# 125000, vì (200000 + 50000) / 2.

print(np.nansum(mean_wide.to_numpy()))
# 675000, KHÔNG phải tổng doanh thu 800000.
~~~

**125.000 VND** là trung bình giá trị đơn trong ô South–app ngày 02, có thể đúng nếu chỉ số được yêu cầu là AOV ô đó. Nhưng nếu tiêu đề bảng là **doanh thu**, con số đó **sai chỉ số**. Cộng các giá trị trung bình theo ô để tính tổng doanh thu lại càng sai.

Trong ví dụ, tổng các ô từ bảng dùng mean chỉ là **675.000 VND**, thấp hơn tổng doanh thu đúng **800.000 VND**. Chênh lệch không phải do mất đơn lúc đọc nguồn mà do đã chọn **hàm tổng hợp không đúng với KPI**.

### 5.2. Tổng hợp các chỉ số khác ngoài doanh thu

Nên làm rõ đơn vị đo:

~~~python
order_counts_wide = orders.pivot_table(
    index=["order_date", "region"],
    columns="channel",
    values="order_id",
    aggfunc="nunique",
    fill_value=0,
    observed=True,
)

assert order_counts_wide.loc[("2026-11-02", "South"), "app"] == 2
assert order_counts_wide.to_numpy().sum() == 7
~~~

Trong nguồn đã xác thực một dòng/đơn, **size**, **count** và **nunique** có thể cho số đơn giống nhau. Nhưng nếu một order_id bị gửi lặp, **nunique** có thể vẫn cho đúng số định danh duy nhất trong khi **sum(amount_vnd)** tiếp tục cộng thêm tiền của dòng lặp. Kiểm tra số đơn đúng **không tự xác thực tổng tiền**.

### 5.3. Tổng biên không được cộng lần nữa

Trong bảng tổng hợp ở grain **khu vực × kênh**, muốn có dòng và cột tổng:

~~~python
by_region_channel = orders.pivot_table(
    index="region",
    columns="channel",
    values="amount_vnd",
    aggfunc="sum",
    fill_value=0,
    margins=True,
    margins_name="Tổng",
    observed=True,
)

print(by_region_channel)
assert by_region_channel.loc["Tổng", "Tổng"] == 800_000
~~~

| region | app | web | Tổng |
| --- | ---: | ---: | ---: |
| North | 80.000 | 220.000 | 300.000 |
| South | 350.000 | 150.000 | 500.000 |
| **Tổng** | **430.000** | **370.000** | **800.000** |

Khi **margins=True**, dòng Tổng và cột Tổng **đã là các phép cộng** của ô chi tiết. Đọc giao điểm Tổng/Tổng để biết tổng chung; không cộng toàn bộ ma trận gồm cả chi tiết lẫn tổng biên vì sẽ đếm trùng.

## 6. Cách an toàn khác: groupby trước, rồi pivot

Nếu muốn kiểm tra rõ ràng từng bước, trước tiên có thể tổng hợp về **một dòng cho mỗi ô báo cáo**, rồi dùng pivot:

~~~python
keys = ["order_date", "region", "channel"]

grouped = (
    orders.groupby(keys, as_index=False, dropna=False)
          .agg(revenue_vnd=("amount_vnd", "sum"))
)

assert len(grouped) == 6
assert not grouped.duplicated(keys).any()

wide_after_aggregate = grouped.pivot(
    index=["order_date", "region"],
    columns="channel",
    values="revenue_vnd",
)

assert wide_after_aggregate.loc[
    ("2026-11-02", "South"), "app"
] == 250_000
assert np.nansum(wide_after_aggregate.to_numpy()) == 800_000
~~~

**Lợi ích:** DataFrame grouped có grain công khai **một dòng/ngày × khu vực × kênh**. Ta có thể xem sáu nhóm, đối chiếu khóa duy nhất và tổng tiền **trước** khi đưa vào dạng rộng. Khi đưa đúng một giá trị vào mỗi ô, pivot không còn lỗi.

Hai con đường có thể tương đương về số học:

~~~text
7 dòng orders
    |
    +--> pivot_table(aggfunc="sum") ----------> 4 hàng x 2 cột
    |
    +--> groupby(keys).sum() --> 6 dòng --> pivot --> 4 hàng x 2 cột
~~~

**Cả hai đều làm mất chi tiết cấp đơn** trong sản phẩm tổng hợp. Sau khi chỉ còn số 250.000 ở ô ngày 02 South–app, bạn không thể suy ra chắc chắn có O106 200.000 và O107 50.000 nếu không lưu **bảng đơn gốc** hoặc một bảng khác ghi nhận thành phần.

## 7. melt: đưa nhiều cột trở về dạng dài

Trong pandas, **melt** hoạt động theo chiều ngược với nhiều cách trình bày dạng rộng: các cột được chọn trong **value_vars** trở thành giá trị của một cột tên biến, và giá trị từng ô được đưa vào cột giá trị.

Khác pivot_table, **melt không cộng các bản ghi**, **không khử trùng** và **không tự khôi phục các dòng chi tiết** đã bị tổng hợp trước đó.

### 7.1. Melt bảng tổng hợp từ mục 5

Trong revenue_wide, index là tổ hợp (order_date, region), cột là channel. Đầu tiên đưa index về cột rồi melt:

~~~python
long_with_missing = (
    revenue_wide.reset_index()
    .melt(
        id_vars=["order_date", "region"],
        value_vars=["app", "web"],
        var_name="channel",
        value_name="revenue_vnd",
    )
)

print(long_with_missing.sort_values(
    ["order_date", "region", "channel"]
))
assert len(long_with_missing) == 8
assert long_with_missing["revenue_vnd"].isna().sum() == 2
~~~

**Vì sao ra 8 dòng?** Có **4 hàng** ở bảng rộng và **2 cột giá trị** được melt nên tạo \(4\times2=8\) dòng. Hai dòng có revenue_vnd = NaN là **ô không có giao dịch trong bảng rộng**, không phải hai đơn hàng bị thiếu.

Nếu muốn trở về **dạng dài đã tổng hợp và chỉ chứa sáu ô có giao dịch**, loại các ô trống có chủ đích:

~~~python
long_aggregated = (
    long_with_missing.dropna(subset=["revenue_vnd"])
                     .sort_values(
                         ["order_date", "region", "channel"]
                     )
                     .reset_index(drop=True)
)

assert len(long_aggregated) == 6
assert not long_aggregated.duplicated(
    ["order_date", "region", "channel"]
).any()
assert long_aggregated["revenue_vnd"].sum() == 800_000
~~~

Ở đây **melt không khôi phục lại 7 đơn**, mà chỉ khôi phục **6 nhóm doanh thu**. Muốn trở lại 7 đơn phải lấy lại **orders gốc**; bảng tổng hợp không đủ thông tin để biết order_id và số tiền từng đơn.

### 7.2. Đối soát round-trip: groupby → pivot_table → melt

So sánh hai bảng **ở cùng grain** (ngày × khu vực × kênh), không so sánh sáu nhóm với bảy đơn:

~~~python
expected = grouped.rename(
    columns={"revenue_vnd": "from_groupby"}
)

actual = long_aggregated.rename(
    columns={"revenue_vnd": "from_melt"}
)

compare = expected.merge(
    actual,
    on=["order_date", "region", "channel"],
    how="outer",
    validate="one_to_one",
    indicator=True,
)

assert len(compare) == 6
assert compare["_merge"].eq("both").all()
np.testing.assert_allclose(
    compare["from_groupby"].to_numpy(),
    compare["from_melt"].to_numpy(),
)
print("Đối soát sáu nhóm: PASS")
~~~

Việc **validate="one_to_one"** giúp phát hiện nếu một phía vô tình có nhiều dòng trên cùng khóa nhóm. **indicator=True** chỉ ra những khóa chỉ có ở trái, chỉ có ở phải hoặc khớp cả hai. Không chỉ kiểm tra tổng chung: hai nhóm bị hoán đổi giá trị vẫn có thể cho cùng 800.000 VND.

### 7.3. Nếu đã fill_value=0 thì melt sẽ tạo ô 0

Khi melt bảng revenue_wide_zero ở mục 5, cả hai vị trí không có giao dịch cũng có **0** thay vì NaN. Kết quả vẫn có **8 dòng**, nhưng bây giờ không thể chỉ dùng dropna để phân biệt **ô không phát sinh** với **ô doanh thu thực sự bằng 0**.

Điều này đặc biệt quan trọng khi một chiến dịch có đơn giá 0 VND hợp lệ. Nên giữ **cờ observed / số đơn** hoặc nguồn dữ liệu nhóm để phân biệt “không có bản ghi” với “có bản ghi giá trị bằng 0”.

## 8. Bẫy thứ hai: melt làm trùng khóa khi thiếu id_vars

Xét một bảng rộng khác, lưu **mỗi lần ghi nhận KPI** của khách theo mã record_id. Đây là **tình huống độc lập** với các đơn hàng ở mục 2:

| record_id | customer_id | views | purchases |
| --- | --- | ---: | ---: |
| R01 | C01 | 3 | 1 |
| R02 | C01 | 2 | 0 |
| R03 | C02 | 4 | 2 |

Grain của bảng là **một bản ghi KPI theo record_id**. Khách **C01 có hai bản ghi hợp lệ**, vì chúng thuộc hai lần ghi nhận khác nhau.

~~~python
wide_metrics = pd.DataFrame([
    ("R01", "C01", 3, 1),
    ("R02", "C01", 2, 0),
    ("R03", "C02", 4, 2),
], columns=["record_id", "customer_id", "views", "purchases"])

assert wide_metrics["record_id"].is_unique

long_metrics = wide_metrics.melt(
    id_vars=["record_id", "customer_id"],
    value_vars=["views", "purchases"],
    var_name="metric",
    value_name="value",
)

assert len(long_metrics) == 6  # 3 bản ghi x 2 cột metric.
assert not long_metrics.duplicated(["record_id", "metric"]).any()
assert long_metrics.duplicated(["customer_id", "metric"]).any()
print(long_metrics.sort_values(["record_id", "metric"]))
~~~

Mỗi dòng sau melt đại diện cho **(record_id, metric)**. Cặp **(customer_id, metric)** không duy nhất vì C01 có hai bản ghi R01 và R02. Đó không phải lỗi: ta đã chọn grain nguồn theo **record_id**.

### 8.1. Đổi lại dạng rộng khi giữ đủ khóa

~~~python
restored = (
    long_metrics.pivot(
        index=["record_id", "customer_id"],
        columns="metric",
        values="value",
    )
    .reset_index()
)

assert len(restored) == 3
assert restored["record_id"].is_unique
print(restored)
~~~

Vì mỗi tổ hợp **(record_id, customer_id, metric)** chỉ có một giá trị, pivot có thể khôi phục ba bản ghi. Nếu quên record_id lúc melt, thì việc cố pivot theo customer_id và metric sẽ bị trùng khóa; không thể biết phải đưa hai giá trị views của C01 vào một ô như thế nào **nếu chưa định nghĩa tổng hợp**.

**Nguyên tắc giữ khóa:** Muốn round-trip về cùng grain, **id_vars phải đủ để nhận diện một dòng nguồn**. Nếu dữ liệu không có định danh dòng, có thể tạo một row_id ổn định cho mục đích kỹ thuật, nhưng cần lưu lại quan hệ với nguồn và không tự coi row_id mới là khóa nghiệp vụ.

### 8.2. Có cần giữ mọi cột khi melt?

Không nhất thiết. Nếu bảng rộng có các cột mô tả như region, cohort, device, và các cột đo như clicks, views, purchases, ta phải chọn id_vars theo câu hỏi. Cột nào được giữ làm định danh sẽ lặp theo số value_vars; cột nào thuộc value_vars sẽ chuyển thành metric/value.

Nếu giữ thiếu một cột quan trọng làm khóa, các hàng sau melt có thể **trông như trùng nhau**, và phép pivot khôi phục không còn đơn trị. Nếu giữ quá nhiều cột, hai bản ghi vốn được kỳ vọng cùng nhóm có thể bị tách thành những nhóm khác nhau. Cần quyết định grain đích trước khi chọn id_vars.

## 9. Các quy tắc kiểm tra để không che dữ liệu trùng

### 9.1. Phân biệt trùng hợp lệ do grain với trùng không hợp lệ

Hãy hình dung nguồn có một bản sao nạp lặp của **O106**:

~~~python
# Tình huống lỗi riêng: thêm một bản sao của O106.
with_retry = pd.concat([
    orders,
    orders.loc[orders["order_id"].eq("O106")],
], ignore_index=True)

assert len(with_retry) == 8
assert with_retry["order_id"].nunique() == 7
assert with_retry.duplicated("order_id", keep=False).sum() == 2
assert with_retry["amount_vnd"].sum() == 1_000_000

retry_wide = with_retry.pivot_table(
    index=["order_date", "region"],
    columns="channel",
    values="amount_vnd",
    aggfunc="sum",
    observed=True,
)
assert retry_wide.loc[("2026-11-02", "South"), "app"] == 450_000
~~~

**Điều gì xảy ra?** Trước lỗi, ô South–app ngày 02 là **250.000 VND**. Sau khi O106 200.000 bị lặp, pivot_table vẫn **chạy bình thường** nhưng ô tăng thành **450.000 VND**, tổng thành **1.000.000 VND**, sai so với 800.000 VND đúng. **pivot_table tổng hợp, không xác thực tính duy nhất của nguồn.**

COUNT DISTINCT order_id vẫn có thể là 7, nhưng SUM đã cộng cùng đơn thêm một lần. Không chữa bằng **SUM DISTINCT(amount_vnd)**: O104 và O105 đều có 100.000 VND, là **hai đơn hợp lệ**.

**Cách xử lý:** Điều tra bản sao có phải sự kiện retry thật sự không. Nếu nguồn được xác minh một dòng/đơn, có thể khử trùng theo **order_id và quy tắc chọn phiên bản** có căn cứ; không tự drop_duplicates trên khóa ô (ngày, khu vực, kênh). Nếu đó là bảng lịch sử nhiều phiên bản, hãy đổi grain và giữ đúng phiên bản cần phân tích.

### 9.2. Những quy tắc nên chạy trước reshape

| Kiểm tra | Mục đích | Ví dụ |
| --- | --- | --- |
| **Tên cột duy nhất** | Không nhầm hai trường cùng tên trong pivot/melt. | columns.is_unique |
| **Khóa nguồn không null** | Bảo đảm mỗi bản ghi có định danh theo hợp đồng. | order_id.notna().all() |
| **Khóa nguồn duy nhất** | Phát hiện nạp trùng, trùng phiên bản hoặc sai grain. | not duplicated(["order_id"]) |
| **Khóa ô và số dòng/ô** | Biết pivot có thể chạy trực tiếp hay cần tổng hợp. | groupby(cell_key).size() |
| **Giá trị hợp lệ** | Tránh SUM chuỗi, sai tiền tệ, trạng thái hoặc ngày. | to_numeric(..., errors="raise") |
| **Cột nhóm thiếu** | Tránh đánh rơi nhóm khi groupby/pivot_table. | df[keys].isna().sum() |
| **Tổng và số bản ghi nền** | Có cơ sở đối soát trước/sau chuyển dạng. | len(df), amount.sum(), nunique(id) |

Mẫu kiểm tra ngắn:

~~~python
def check_source_for_reshaping(df, source_key, group_key, amount_col):
    if not df.columns.is_unique:
        raise ValueError("Tên cột bị trùng")
    if df[source_key].isna().any().any():
        raise ValueError("Khóa bản ghi nguồn có null")
    if df.duplicated(source_key).any():
        raise ValueError("Khóa bản ghi nguồn không duy nhất")
    if df[group_key].isna().any().any():
        raise ValueError("Có giá trị thiếu trong khóa ô báo cáo")
    if not pd.api.types.is_numeric_dtype(df[amount_col]):
        raise TypeError("Cột tiền không có kiểu numeric")

    return {
        "source_rows": len(df),
        "source_keys": len(df[source_key].drop_duplicates()),
        "cell_groups": len(df[group_key].drop_duplicates()),
        "source_amount": df[amount_col].sum(),
    }

profile = check_source_for_reshaping(
    orders,
    source_key=["order_id"],
    group_key=["order_date", "region", "channel"],
    amount_col="amount_vnd",
)
assert profile == {
    "source_rows": 7,
    "source_keys": 7,
    "cell_groups": 6,
    "source_amount": 800_000,
}
~~~

**Điều kiện ở đây là chính sách nghiêm ngặt của dữ liệu mẫu**: mọi cột nhóm đều bắt buộc. Với nguồn thực tế được phép có region null, thay vì tự loại dòng, có thể giữ nhóm thiếu bằng **dropna=False** trong groupby hoặc gán nhãn “Chưa xác định” sau khi thống nhất quy tắc. Không dùng hàm kiểm tra mẫu làm chuẩn chung cho mọi dataset.

### 9.3. Đối soát sau reshape

| Điều cần đối soát | Cách kiểm tra |
| --- | --- |
| Mỗi ô tổng hợp có một dòng ở dạng dài | Không trùng (order_date, region, channel). |
| Tổng tiền được bảo toàn | SUM của các ô **chi tiết** bằng 800.000 VND nguồn đã lọc. |
| Không mất khóa báo cáo | So sánh tập tổ hợp khóa và chỉ số giữa groupby với long sau melt. |
| Các ô vắng mặt được xử lý có chủ đích | Kiểm tra NaN, fill_value và trạng thái đầy đủ nguồn. |
| Dữ liệu chi tiết không bị “khôi phục giả” | Ghi rõ bảng nào là dữ liệu đơn, bảng nào chỉ là tổng hợp 6 nhóm. |

**Quan trọng:** Tổng tiền bằng nhau **chưa đủ** chứng minh các ô đúng. Hai ô bị gán nhầm số tiền có thể vẫn giữ tổng 800.000 VND. Phải đối soát theo **khóa của từng ô** và kiểm tra chất lượng nguồn.

## 10. Những trường hợp biên khi dùng pandas nâng cao

### 10.1. NaN và khóa nhóm có thiếu

Các hàm groupby/pivot_table có các tham số **dropna** và **observed** ảnh hưởng đến cách giữ nhóm hoặc tổ hợp categorical chưa xuất hiện. Tùy phiên bản pandas, hành vi mặc định có thể thay đổi. Khi cần tái lập kết quả, nên **ghi rõ chính sách với null**, kiểm tra kích thước bảng trước/sau và nêu lựa chọn observed thay vì chỉ trông đợi mặc định.

Một ô **NaN** có thể mang nghĩa **không có nhóm quan sát**, **giá trị đầu vào thiếu**, hoặc **nguồn chưa đầy đủ**. Ba tình huống không giống nhau. Không tự đổi mọi NaN thành 0 nếu sự thiếu này ảnh hưởng tới KPI.

### 10.2. MultiIndex và tên cột sau pivot

pivot_table với nhiều cột trong **index** tạo **MultiIndex hàng**; với nhiều values hoặc nhiều hàm aggfunc có thể tạo **MultiIndex cột**. Trước khi melt bảng như vậy, có thể cần **reset_index**, chọn rõ mức cột, hoặc đặt tên cột phẳng có quy ước. Không làm phẳng cột bằng cách chỉ giữ một phần của tuple nếu có thể tạo **tên cột trùng**.

Ví dụ cùng một nhãn "sum" dưới hai chỉ số khác nhau sẽ dễ nhầm nếu bỏ tên chỉ số. Hãy kiểm tra **columns.is_unique** sau khi làm phẳng.

### 10.3. Dữ liệu đo lường khác tiền

Không phải giá trị nào cũng cộng được qua các nhóm:

- **Doanh thu** của các đơn được gán độc quyền vào ô báo cáo thường cộng được, nếu đúng loại tiền và điều kiện.
- **Số khách duy nhất** không thể cộng tùy ý qua ngày hoặc kênh nếu một khách thuộc nhiều ô.
- **Tỷ lệ chuyển đổi** cần giữ **số chuyển đổi và mẫu số**, không SUM hoặc AVG đơn giản các tỷ lệ ô có mẫu số khác nhau.
- **Tồn kho cuối ngày** không được cộng qua các ngày như doanh thu giao dịch.

Với một bảng pivot gồm nhiều chỉ số, nên chọn **aggfunc riêng cho từng chỉ số** hoặc tổng hợp các **thành phần có thể cộng** trước rồi tính tỷ lệ sau. Việc biến dữ liệu từ dài sang rộng **không thay đổi tính cộng được** của KPI.

### 10.4. Dữ liệu lớn và hiệu năng

Nếu có hàng triệu bản ghi, một pivot_table nhiều chiều có thể tạo rất nhiều tổ hợp và cột. Hãy chọn chiều cần thiết, lọc phạm vi, ưu tiên **groupby ở grain cần thiết** trước khi trải cột, và kiểm tra số lượng giá trị phân biệt của mỗi chiều. Bảng rộng thường thuận tiện cho trình bày nhưng bảng dài dễ bảo trì và tích hợp hơn.

Đặc biệt, đừng tạo bảng rộng với hàng triệu customer_id ở cột nếu mục đích chỉ là tính một vài KPI tổng hợp. Các phép kiểm tra khóa và tổng nên được thực hiện ở dữ liệu đầu vào hoặc tại bước tổng hợp có thể kiểm soát.

## 11. Bài tập thực hành

### Bài A — Vì sao pivot lỗi?

Dùng đúng **7 đơn giả định** ở mục 2:

1. order_id có trùng không? Khóa ô (order_date, region, channel) có trùng không?
2. Chỉ ra các dòng làm phép pivot theo ngày × khu vực / kênh bị lỗi.
3. Nếu gọi drop_duplicates trên khóa ô với keep="first", tổng doanh thu còn bao nhiêu? Vì sao sai?
4. Viết pivot_table với aggfunc đúng để tạo doanh thu theo ngày × khu vực × kênh.

### Bài B — Chọn hàm tổng hợp và đối soát

1. Tính tổng tiền của ô **ngày 02, South, app** bằng sum và bằng mean. Giá trị nào là doanh thu, giá trị nào là trung bình tiền đơn?
2. Dựng pivot_table theo region × channel có margins. Đọc tổng North, South, app, web và Tổng/Tổng.
3. Kiểm tra tổng các **ô chi tiết** bằng tổng giá trị nguồn. Vì sao cộng toàn bộ bảng có margins lại sai?
4. Nếu có bản sao O106 trong nguồn, tổng pivot_table với aggfunc=sum là bao nhiêu? Có thể tin kết quả chỉ vì code không báo lỗi không?

### Bài C — melt và khả năng khôi phục dữ liệu

1. Vì sao revenue_wide có 4 hàng, 2 cột nhưng melt thành 8 dòng?
2. Vì sao sau dropna chỉ còn 6 dòng, dù ban đầu có 7 đơn hàng?
3. Có thể suy ra hai order_id O106 và O107 chỉ từ ô doanh thu 250.000 VND không? Vì sao?
4. Với bảng KPI R01, R02, R03 ở mục 8, hãy melt với đầy đủ id_vars rồi pivot lại. Khóa nào cần giữ để không trùng?

### Bài D — Phản biện một pipeline

Một đồng nghiệp nhận được ValueError từ pivot và đề xuất: “Cứ drop_duplicates ngày–vùng–kênh trước, sau đó pivot; nếu ra bảng thì dữ liệu đã sạch”. Hãy:

1. Chỉ ra việc họ đang nhầm **hai loại khóa** nào.
2. Đề xuất ít nhất ba bước kiểm tra trước khi chọn cách sửa.
3. Nêu cách nhận biết **hai đơn hợp lệ cùng ô** và **một order_id bị nạp lại**, đồng thời giải thích vì sao phải giữ dữ liệu nguồn để đối soát.

### Tự đối chiếu

<details>
<summary>Đáp án và gợi ý</summary>

**Bài A:** Có **7 order_id phân biệt**, không có trùng khóa nguồn. Khóa ô bị lặp ở **O106 và O107**, cùng (2026-11-02, South, app). pivot không tổng hợp nên báo lỗi. drop_duplicates theo khóa ô bỏ O107 50.000 VND, làm tổng chỉ còn **750.000 VND**, sai. Dùng pivot_table với **aggfunc="sum"** hoặc groupby theo ba chiều trước rồi pivot.

**Bài B:** Sum của ô ngày 02 South–app là **250.000 VND**, mean là **125.000 VND/đơn**. Bảng region × channel có North–app 80.000, North–web 220.000, South–app 350.000, South–web 150.000. Tổng North **300.000**, South **500.000**, app **430.000**, web **370.000**, toàn bộ **800.000 VND**. Dòng/cột margins là tổng đã tính, không cộng lần nữa. Khi O106 bị nhân đôi, tổng sai thành **1.000.000 VND**, chứng minh pivot_table không kiểm tra tính đúng của khóa nguồn.

**Bài C:** Có 4 tổ hợp (ngày, vùng) × 2 kênh nên melt tạo **8 dòng**, trong đó hai ô không có quan sát mang NaN; loại chúng còn **6 ô có tiền**. Sáu dòng đó là **dữ liệu đã tổng hợp**, không phải bảy đơn; không thể khôi phục O106 và O107 chỉ từ tổng 250.000 VND. Với bảng KPI, phải giữ **record_id** (và customer_id nếu là thuộc tính cần bảo toàn) để mỗi cặp (record_id, metric) được xác định.

**Bài D:** Đồng nghiệp nhầm khóa **đơn hàng (order_id)** với khóa **ô báo cáo (ngày × vùng × kênh)**. Cần kiểm tra grain, tính duy nhất order_id, số dòng và khóa khác nhau trong từng ô, quy tắc tổng hợp và tổng tiền nguồn. Hai order_id khác nhau cùng ô là tình huống hợp lệ cần SUM; cùng order_id nạp hai lần trong bảng một dòng/đơn là tín hiệu lỗi cần xác minh và xử lý theo quy tắc nguồn. Giữ bảng gốc để đối soát và không xóa mất thông tin.

</details>

## Ghi nhớ

- **pivot** chỉ đổi dạng khi mỗi ô có đúng một giá trị; trùng khóa ô sẽ gây lỗi.
- **pivot_table** có thể gộp nhiều dòng/ô qua **aggfunc**, nhưng không tự phân biệt **hai đơn hợp lệ** với **một đơn bị nạp trùng**.
- **melt không tổng hợp hay khử trùng**: nó nhân số dòng theo số cột được melt, và cần giữ đủ **id_vars** để nhận diện dòng nguồn khi muốn round-trip.
- **Khóa nguồn, khóa ô và khóa sau melt là ba khái niệm có thể khác nhau**. Mọi phép kiểm tra duplicate phải ghi rõ đang áp dụng khóa nào.
- Hãy đối soát **số bản ghi, tập khóa, tổng tiền và các nhóm chi tiết** sau reshape, đồng thời giữ nguồn gốc để xác minh khi tổng hợp không thể đảo ngược.

Trước khi xử lý một lỗi pivot hoặc một bảng chéo bất thường, hãy tự hỏi: **“Đây là hai bản ghi thực sự trùng đối tượng, hay là hai quan sát hợp lệ cùng rơi vào một ô tổng hợp?”**
