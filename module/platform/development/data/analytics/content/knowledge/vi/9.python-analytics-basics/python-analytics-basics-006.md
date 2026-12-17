# Ghép đơn hàng với danh mục và liệt kê mã sản phẩm chưa khớp

Trong **DATA_ANALYTICS**, khi nhận câu hỏi kinh doanh như “Doanh số theo nhóm sản phẩm là bao nhiêu?” hoặc “Những mã sản phẩm nào trong đơn hàng không có trong danh mục?”, người phân tích cần kết hợp các nguồn dữ liệu một cách có kiểm soát. Python và thư viện **pandas** giúp thực hiện phép nối, đối soát và xuất danh sách ngoại lệ; sau đó kết quả mới đủ tin cậy để phục vụ phân khúc, kiểm định giả thuyết, phân tích thử nghiệm, dự báo và khuyến nghị có căn cứ.

Bài thuộc chương **Python cho phân tích cơ bản** này tập trung vào việc ghép **dòng chi tiết đơn hàng** với **danh mục sản phẩm** theo mã, nhận diện **mã chưa khớp**, phân biệt **mã thực sự không tồn tại** với **mã còn thiếu**, và đánh giá tác động của các dòng chưa khớp lên báo cáo. Ví dụ xuyên suốt là các dịch vụ trên **một nền tảng cho thuê giả định**; mọi mã, giá trị và tên sản phẩm là **dữ liệu học tập**, không phải thông tin của một hệ thống thật.

## 1. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **grain** (đơn vị mỗi hàng) của dòng đơn hàng, đơn hàng và danh mục sản phẩm.
2. Chọn khóa nối đúng và chuẩn hóa mã bằng pandas mà không làm mất ý nghĩa mã.
3. Dùng `DataFrame.merge()` với `how="left"`, `validate="many_to_one"` và `indicator=True`.
4. Lọc, tổng hợp và xuất **danh sách mã sản phẩm không tìm thấy trong danh mục**, tách khỏi các dòng **không có mã**.
5. Kiểm tra trùng khóa danh mục, mã rỗng, khác kiểu dữ liệu, bản ghi bị nhân lên và dòng bị mất sau phép nối.
6. Đối soát **số dòng, số đơn, giá trị tiền** trước và sau ghép; trình bày mức ảnh hưởng của ngoại lệ lên KPI.
7. Phân biệt vấn đề mã sai với sản phẩm ngừng kinh doanh, phiên bản danh mục, khóa ghép thiếu thành phần hoặc dữ liệu cập nhật muộn.

## 2. Chốt đơn vị quan sát trước khi ghép

Một “đơn hàng” có thể chứa nhiều sản phẩm. Trong bài, dữ liệu cần ghép có cấu trúc:

| Bảng | Một hàng đại diện cho | Khóa kỳ vọng | Quan hệ |
| --- | --- | --- | --- |
| `order_lines` | Một **dòng sản phẩm** thuộc một đơn | `line_id` | Một `order_id` có thể có nhiều `line_id`. |
| `product_catalog` | Một **mã sản phẩm** hiệu lực trong snapshot danh mục | `sku` sau khi chuẩn hóa | Một `sku` có thể xuất hiện trong nhiều dòng đơn. |
| Kết quả ghép | Một dòng đơn, được bổ sung tên và nhóm sản phẩm | `line_id` | Số hàng **phải giữ nguyên** nếu nối nhiều-một đúng điều kiện. |

**Grain** của nguồn `order_lines` là **dòng đơn hàng**, không phải đơn hàng và không phải khách hàng. Vì vậy:

- `len(order_lines)` đếm **số dòng sản phẩm**, không phải số đơn.
- `order_lines["order_id"].nunique()` đếm **số đơn duy nhất**.
- `order_lines["sku"].nunique()` đếm mã sản phẩm xuất hiện, nhưng cần xác định có tính giá trị thiếu không.
- `qty × unit_price_vnd` tính giá trị dòng đơn theo quy tắc ví dụ; giá trong danh mục chỉ có thể là **giá tham chiếu**, không được ghi đè giá giao dịch lịch sử.

Giả định nghiệp vụ cho ví dụ: mỗi dòng thuộc **một đơn đủ điều kiện thống kê**, số lượng là số nguyên dương, đơn giá lưu bằng **VND nguyên đồng**, không xét chiết khấu, hoàn tiền, thuế hay phí ngoài dòng. Nếu nguồn thật có đơn hủy hoặc hoàn, phải lọc và định nghĩa thước đo tiền trước khi ghép.

### 2.1. Quan hệ nhiều-một là quy tắc cần bảo vệ

Một sản phẩm như `P002` có thể nằm trong nhiều đơn. Điều đó **không phải trùng dữ liệu danh mục**. Nhưng danh mục đang dùng để làm lookup phải có **tối đa một dòng cho mỗi khóa ghép hiệu lực**. Nếu danh mục có hai dòng cùng `P002`, nối trực tiếp sẽ nhân một dòng đơn `P002` thành hai dòng; số lượng và tiền có thể tăng sai.

Khi chọn `validate="many_to_one"`, pandas kiểm tra **khóa phía danh mục là duy nhất**; nếu không, phép ghép thất bại thay vì âm thầm tạo kết quả bị nhân bản. Đây là cơ chế kiểm tra rất có giá trị, không chỉ là một tùy chọn phụ.

## 3. Bộ dữ liệu minh họa

Giả sử bộ phận phân tích có **9 dòng đơn hàng thuộc 8 đơn duy nhất**:

| line_id | order_id | sku_raw | qty | unit_price_vnd | Giá trị dòng (VND) |
| --- | --- | --- | ---: | ---: | ---: |
| L001 | O101 | P001 | 2 | 100.000 | 200.000 |
| L002 | O101 | P002 | 1 | 150.000 | 150.000 |
| L003 | O102 | P003 | 3 | 80.000 | 240.000 |
| L004 | O103 | P999 | 1 | 200.000 | 200.000 |
| L005 | O104 | `" p002 "` | 2 | 150.000 | 300.000 |
| L006 | O105 | P004 | 1 | 120.000 | 120.000 |
| L007 | O106 | P888 | 4 | 50.000 | 200.000 |
| L008 | O107 | `NULL` / thiếu mã | 1 | 75.000 | 75.000 |
| L009 | O108 | `"p005"` | 2 | 60.000 | 120.000 |

**Chú ý:** `sku_raw` là mã nhận từ nguồn. `" p002 "` có khoảng trắng và chữ thường; `"p005"` có chữ thường; `P999` và `P888` không có trong danh mục minh họa; `L008` hoàn toàn **chưa có mã**.

Danh mục sản phẩm ở cùng thời điểm chốt:

| sku_raw | product_name | category |
| --- | --- | --- |
| P001 | Gói tin nổi bật | Quảng bá |
| P002 | Gói chụp ảnh | Dịch vụ |
| P003 | Báo cáo nhu cầu | Phân tích |
| P004 | Xác minh tin | Dịch vụ |
| P005 | Đẩy tin | Quảng bá |
| P006 | Hỗ trợ ưu tiên | Dịch vụ |

**P006 nằm trong danh mục nhưng không xuất hiện ở dòng đơn nào.** Đó là trường hợp **sản phẩm chưa có đơn** trong tập đang phân tích, không phải mã đơn hàng chưa khớp. Hai câu hỏi cần tách biệt:

1. **Từ đơn hàng nhìn sang danh mục:** dòng đơn nào không tìm thấy mã? → `LEFT JOIN` theo hướng đơn → danh mục.
2. **Từ danh mục nhìn sang đơn hàng:** sản phẩm nào không được đặt trong phạm vi này? → `LEFT JOIN` ngược chiều hoặc kiểm tra membership/anti-join.

### 3.1. Các kết quả kỳ vọng để tự kiểm tra

- **9** dòng sản phẩm thuộc **8** đơn.
- **6** dòng có thể ghép được sau chuẩn hóa, gồm cả `L005` và `L009`.
- **2** dòng có mã nhưng **không tìm thấy** trong danh mục: `P999` và `P888`.
- **1** dòng **thiếu mã hoàn toàn**: `L008`.
- Tổng giá trị cả 9 dòng: **1.605.000 VND**.
- Giá trị của 6 dòng ghép được: **1.130.000 VND**.
- Giá trị của 2 dòng có mã chưa khớp: **400.000 VND**.
- Giá trị dòng thiếu mã: **75.000 VND**.

Phương trình kiểm tra:

\[
\begin{aligned}
9 &= 6 + 2 + 1\quad\text{(dòng đơn)},\\
1.605.000 &= 1.130.000 + 400.000 + 75.000\quad\text{(VND)}.
\end{aligned}
\]

Phân loại ở đây nói về **độ phủ danh mục**, chưa nói một giao dịch hợp lệ hay không. Mã chưa có trong snapshot danh mục có thể là lỗi nhập liệu, sản phẩm lịch sử đã ngừng kinh doanh, hoặc thiếu dữ liệu đồng bộ. **Không tự xóa các dòng này** khỏi doanh số mà chưa xác minh chính sách nghiệp vụ.

## 4. Quy trình chuẩn để ghép và kiểm tra

~~~mermaid
flowchart TD
    A["Dòng đơn hàng: line_id, order_id, sku_raw"] --> C["Xác minh kiểu dữ liệu và chuẩn hóa sku"]
    B["Danh mục: sku_raw, tên, nhóm"] --> C
    C --> D{"Danh mục có khóa trùng / null sau chuẩn hóa?"}
    D -->|Có| E["Dừng và xử lý chất lượng khóa"]
    D -->|Không| F["LEFT MERGE + validate=many_to_one + indicator"]
    F --> G{"Kết quả đối soát"}
    G --> H["MATCHED: đủ tên và nhóm"]
    G --> I["UNKNOWN_SKU: có mã, không thấy trong danh mục"]
    G --> J["MISSING_SKU: thiếu mã ở dòng đơn"]
    H --> K["Tổng hợp KPI với độ phủ được công bố"]
    I --> L["Danh sách ngoại lệ để kiểm tra nguồn"]
    J --> L
~~~

**Thứ tự thao tác rất quan trọng:** nếu `inner merge` ngay từ đầu, các dòng chưa khớp bị loại khỏi kết quả và nhiều báo cáo sẽ tưởng dữ liệu “sạch 100%”. Vì mục tiêu là **liệt kê mã chưa khớp**, phải **giữ lại mọi dòng bên trái** bằng `how="left"`.

## 5. Python/pandas: ví dụ tự chứa, có thể sao chép

Đoạn mã sau dùng pandas; cần môi trường có cài thư viện `pandas`. Toàn bộ dữ liệu được khai báo ngay trong mã nên không phụ thuộc file CSV hay cơ sở dữ liệu ngoài. Mục tiêu là tái hiện kết quả ở mục 3, **không** phải truy cập dữ liệu sản phẩm thực.

~~~python
import pandas as pd

# 1) Dữ liệu ví dụ. Mỗi hàng là một dòng đơn, KHÔNG phải một đơn.
order_lines = pd.DataFrame(
    [
        ("L001", "O101", "P001",    2, 100_000),
        ("L002", "O101", "P002",    1, 150_000),
        ("L003", "O102", "P003",    3,  80_000),
        ("L004", "O103", "P999",    1, 200_000),
        ("L005", "O104", " p002 ",  2, 150_000),
        ("L006", "O105", "P004",    1, 120_000),
        ("L007", "O106", "P888",    4,  50_000),
        ("L008", "O107", None,      1,  75_000),
        ("L009", "O108", "p005",    2,  60_000),
    ],
    columns=["line_id", "order_id", "sku_raw", "qty", "unit_price_vnd"],
)

product_catalog = pd.DataFrame(
    [
        ("P001", "Gói tin nổi bật", "Quảng bá"),
        ("P002", "Gói chụp ảnh", "Dịch vụ"),
        ("P003", "Báo cáo nhu cầu", "Phân tích"),
        ("P004", "Xác minh tin", "Dịch vụ"),
        ("P005", "Đẩy tin", "Quảng bá"),
        ("P006", "Hỗ trợ ưu tiên", "Dịch vụ"),
    ],
    columns=["sku_raw", "product_name", "category"],
)

# 2) Khóa gốc được lưu lại; tạo khóa chuẩn hóa riêng.
# Chỉ dùng .upper() nếu nghiệp vụ xác nhận mã không phân biệt chữ hoa/thường.
def normalize_sku(series):
    return (
        series.astype("string")
              .str.strip()
              .str.upper()
              .replace("", pd.NA)
    )

order_lines["sku_norm"] = normalize_sku(order_lines["sku_raw"])
product_catalog["sku_norm"] = normalize_sku(product_catalog["sku_raw"])

# 3) Kiểm tra hợp đồng dữ liệu trước khi merge.
assert order_lines["line_id"].notna().all()
assert order_lines["line_id"].is_unique
assert order_lines["order_id"].notna().all()
assert order_lines["qty"].gt(0).all()
assert order_lines["unit_price_vnd"].ge(0).all()

if product_catalog["sku_norm"].isna().any():
    raise ValueError("Danh mục có khóa sản phẩm rỗng sau chuẩn hóa")
if product_catalog["sku_norm"].duplicated().any():
    raise ValueError("Danh mục có khóa trùng sau chuẩn hóa")

order_lines["line_amount_vnd"] = (
    order_lines["qty"] * order_lines["unit_price_vnd"]
)
before_rows = len(order_lines)
before_amount = int(order_lines["line_amount_vnd"].sum())

# 4) Giữ tất cả dòng đơn hàng; mỗi khóa danh mục chỉ được xuất hiện một lần.
details = order_lines.merge(
    product_catalog[["sku_norm", "product_name", "category"]],
    on="sku_norm",
    how="left",
    validate="many_to_one",
    indicator=True,
)

assert len(details) == before_rows
assert details["line_id"].is_unique
assert int(details["line_amount_vnd"].sum()) == before_amount

# 5) Phân biệt: khớp, có mã nhưng không tìm thấy, hoặc thiếu mã.
details["match_status"] = "MATCHED"
details.loc[
    details["sku_norm"].isna(),
    "match_status"
] = "MISSING_SKU"
details.loc[
    details["sku_norm"].notna() & details["_merge"].eq("left_only"),
    "match_status"
] = "UNKNOWN_SKU"

# 6) Liệt kê những dòng không khớp, giữ mã gốc để hỗ trợ điều tra.
exceptions = (
    details.loc[
        details["match_status"].ne("MATCHED"),
        ["line_id", "order_id", "sku_raw", "sku_norm",
         "qty", "line_amount_vnd", "match_status"],
    ]
    .sort_values("line_id")
)
print("CÁC DÒNG NGOẠI LỆ")
print(exceptions.to_string(index=False))

# 7) Danh sách mã không có trong danh mục; loại thiếu mã riêng.
unknown_codes = (
    details.loc[details["match_status"].eq("UNKNOWN_SKU")]
    .groupby("sku_norm", as_index=False)
    .agg(
        line_count=("line_id", "size"),
        order_count=("order_id", "nunique"),
        amount_vnd=("line_amount_vnd", "sum"),
    )
    .sort_values("sku_norm")
)
print("\nMÃ SẢN PHẨM CHƯA KHỚP")
print(unknown_codes.to_string(index=False))

# 8) Đối soát chất lượng nối và giá trị trước khi phân tích.
summary = (
    details.groupby("match_status", as_index=False)
    .agg(
        line_count=("line_id", "size"),
        order_count=("order_id", "nunique"),
        amount_vnd=("line_amount_vnd", "sum"),
    )
)
print("\nĐỘ PHỦ DANH MỤC")
print(summary.to_string(index=False))

assert before_rows == 9
assert before_amount == 1_605_000
assert int(details["match_status"].eq("MATCHED").sum()) == 6
assert int(details["match_status"].eq("UNKNOWN_SKU").sum()) == 2
assert int(details["match_status"].eq("MISSING_SKU").sum()) == 1
assert set(unknown_codes["sku_norm"]) == {"P888", "P999"}
assert int(
    details.loc[details["match_status"].eq("MATCHED"),
                "line_amount_vnd"].sum()
) == 1_130_000
assert int(summary["line_count"].sum()) == 9
assert int(summary["amount_vnd"].sum()) == 1_605_000
~~~

### 5.1. Giải thích các dòng quan trọng

**`normalize_sku()`** tạo cột `sku_norm` và **giữ lại `sku_raw`**. Trong ví dụ, `" p002 "` → `"P002"` và `"p005"` → `"P005"`. Các quy tắc chuẩn hóa phải được **chủ sở hữu danh mục cho phép**: không tự xóa số 0 đầu mã, dấu gạch nối hay ký tự phân biệt phiên bản; không tự chuyển mọi ID sang số nguyên.

**`validate="many_to_one"`** xác nhận có nhiều dòng đơn dùng một mã, nhưng danh mục có **một dòng mỗi mã đã chuẩn hóa**. Nếu không đúng, pandas ném lỗi thay vì âm thầm làm tăng tổng tiền.

**`indicator=True`** thêm cột `_merge`, với các giá trị `both` (có khóa ở hai phía) và `left_only` (chỉ ở đơn). Với phép `LEFT JOIN`, không có dòng `right_only` vì danh mục là bảng bên phải và các mã danh mục không có đơn **không tạo dòng mới**.

**`match_status`** tách hai dạng ngoại lệ:

- `UNKNOWN_SKU`: mã đơn **không rỗng**, nhưng không tìm thấy sau chuẩn hóa.
- `MISSING_SKU`: dòng đơn **không có mã hợp lệ để tra cứu**.

Không thể gộp hai nhóm này thành một lỗi “mã không tồn tại”, vì hướng xử lý khác nhau: mã thiếu có thể cần sửa nguồn thu thập; mã không có trong danh mục có thể cần đối soát phiên bản, đổi mã hoặc dữ liệu tham chiếu.

### 5.2. Kết quả bảng ngoại lệ mong đợi

| line_id | order_id | sku_raw | sku_norm | line_amount_vnd | match_status |
| --- | --- | --- | --- | ---: | --- |
| L004 | O103 | P999 | P999 | 200.000 | UNKNOWN_SKU |
| L007 | O106 | P888 | P888 | 200.000 | UNKNOWN_SKU |
| L008 | O107 | `NULL` | `NULL` | 75.000 | MISSING_SKU |

Danh sách **mã sản phẩm chưa khớp có giá trị** — kết quả `unknown_codes`:

| sku_norm | line_count | order_count | amount_vnd |
| --- | ---: | ---: | ---: |
| P888 | 1 | 1 | 200.000 |
| P999 | 1 | 1 | 200.000 |

**Danh sách mã** ở bảng thứ hai **không chứa một hàng “NULL” giả làm mã sản phẩm**. Dòng `L008` vẫn hiện diện trong bảng **ngoại lệ theo dòng**, cần điều tra riêng.

### 5.3. Kết quả đối soát mong đợi

| match_status | line_count | order_count | amount_vnd |
| --- | ---: | ---: | ---: |
| MATCHED | 6 | 5 | 1.130.000 |
| MISSING_SKU | 1 | 1 | 75.000 |
| UNKNOWN_SKU | 2 | 2 | 400.000 |
| **Cộng theo dòng/tiền** | **9** | *Không cộng bừa số đơn ở từng nhóm* | **1.605.000** |

Trong ví dụ này, các đơn bị ảnh hưởng và các đơn khớp hoàn toàn là những đơn khác nhau, nên `5 + 1 + 2 = 8` một cách tình cờ. Với dữ liệu thực tế, **một đơn có thể vừa có dòng khớp vừa có dòng chưa khớp**, khiến cùng một `order_id` xuất hiện ở hai trạng thái. Do đó **không được cộng `order_count` giữa các nhóm để suy ra số đơn duy nhất**; hãy dùng `details["order_id"].nunique()` cho mẫu số toàn bộ đơn.

## 6. Làm việc với bảng kết quả mà không đánh mất ngoại lệ

### 6.1. Giá trị theo nhóm sản phẩm

Sau khi chạy đoạn mã chính, có thể tổng hợp những dòng ghép được:

~~~python
matched_by_category = (
    details.loc[details["match_status"].eq("MATCHED")]
    .groupby("category", as_index=False)
    .agg(
        line_count=("line_id", "size"),
        amount_vnd=("line_amount_vnd", "sum"),
    )
    .sort_values("category")
)
print(matched_by_category.to_string(index=False))
~~~

| category | line_count | amount_vnd |
| --- | ---: | ---: |
| Dịch vụ | 3 | 570.000 |
| Phân tích | 1 | 240.000 |
| Quảng bá | 2 | 320.000 |
| **Cộng nhóm đã khớp** | **6** | **1.130.000** |

**Không ghi 1.130.000 VND là “tổng doanh số sản phẩm”** nếu chưa báo rằng nó **chỉ bao gồm các mã ghép được**. Tổng tiền nguồn là **1.605.000 VND**, trong đó **475.000 VND (khoảng 29,6%)** không thể phân bổ nhóm một cách chắc chắn với danh mục hiện có. Nếu chỉ vẽ biểu đồ theo ba nhóm đã khớp, hãy ghi rõ **“độ phủ 6/9 dòng”** và hiển thị phần **chưa phân loại**.

Một cách tạo nhóm báo cáo mà vẫn giữ mọi dòng:

~~~python
details["report_category"] = details["category"].astype("string")
details.loc[
    details["match_status"].eq("UNKNOWN_SKU"),
    "report_category"
] = "Chưa khớp mã"
details.loc[
    details["match_status"].eq("MISSING_SKU"),
    "report_category"
] = "Thiếu mã"

value_report = (
    details.groupby("report_category", dropna=False, as_index=False)
    .agg(amount_vnd=("line_amount_vnd", "sum"))
)
assert int(value_report["amount_vnd"].sum()) == 1_605_000
~~~

Đây là nhóm **báo cáo tạm thời**, không phải sửa dữ liệu nguồn hay khẳng định các mã `P888`/`P999` là sản phẩm thuộc một nhóm nghiệp vụ cụ thể.

### 6.2. Những mã có trong danh mục nhưng chưa có đơn

Nếu câu hỏi là **“Sản phẩm nào trong danh mục chưa từng xuất hiện ở tập dòng đơn hiện tại?”**, cần đi theo chiều ngược:

~~~python
catalog_without_orders = product_catalog.loc[
    ~product_catalog["sku_norm"].isin(order_lines["sku_norm"]),
    ["sku_norm", "product_name", "category"],
].sort_values("sku_norm")
print(catalog_without_orders.to_string(index=False))
# P006 | Hỗ trợ ưu tiên | Dịch vụ
~~~

`P006` không xuất hiện trong đơn tháng đang xét, nhưng điều đó **không chứng minh** sản phẩm chưa từng được đặt trong suốt lịch sử. Chỉ có thể kết luận theo **phạm vi tập đơn** đang sử dụng.

## 7. Những vấn đề chất lượng khóa cần nhận diện

### 7.1. Chuỗi ký tự so với số nguyên

Nếu SKU là `"00125"`, việc ép sang số `125` có thể làm mất hai số 0 đầu. Mã `"00125"` có thể là sản phẩm khác hoàn toàn `"125"`. Nên đọc SKU dưới dạng chuỗi, đặc biệt khi nạp CSV:

~~~python
# Ví dụ nạp CSV khi dữ liệu nguồn tồn tại; không chạy trong ví dụ tự chứa.
orders = pd.read_csv("order_lines.csv", dtype={"sku_raw": "string"})
catalog = pd.read_csv("product_catalog.csv", dtype={"sku_raw": "string"})
~~~

Nếu một phía dùng số và phía còn lại dùng chuỗi, pandas có thể báo lỗi hoặc kết quả không khớp. Hãy chuyển hai phía về **cùng kiểu chuỗi có quy tắc đã kiểm chứng**; không tự đổi mọi số định danh thành kiểu số học.

### 7.2. Khóa rỗng không giống mã không có trong danh mục

Một ô có thể là `None`, `pd.NA`, chuỗi rỗng `""` hoặc chuỗi toàn dấu cách `"   "`. Hàm chuẩn hóa trong ví dụ xử lý chuỗi rỗng sau khi tước khoảng trắng thành **`pd.NA`**. Sau đó:

~~~python
missing_sku_rows = order_lines.loc[
    order_lines["sku_norm"].isna(),
    ["line_id", "order_id", "sku_raw"],
]
assert len(missing_sku_rows) == 1
~~~

**Lưu ý riêng của pandas:** trong `merge`, các khóa **null ở cả hai phía có thể được ghép với nhau** — khác với hành vi so bằng `NULL` thông thường trong SQL. Vì vậy cần **chặn hoặc cách ly khóa null ở danh mục trước khi merge**. Đoạn ví dụ kiểm tra `product_catalog["sku_norm"].isna().any()` và không cho danh mục chứa khóa rỗng.

### 7.3. Danh mục bị trùng khóa sau chuẩn hóa

Giả sử danh mục có hai dòng `"P002"` và `" p002 "`. Nếu chuẩn hóa về chữ hoa và xóa khoảng trắng, cả hai đều trở thành `P002`. Đây là **va chạm khóa**, không thể tùy tiện chọn một bản ghi:

~~~python
duplicate_catalog_keys = product_catalog.loc[
    product_catalog["sku_norm"].duplicated(keep=False),
    ["sku_raw", "sku_norm", "product_name", "category"],
]
if not duplicate_catalog_keys.empty:
    print(duplicate_catalog_keys.to_string(index=False))
    raise ValueError("Cần giải quyết khóa danh mục trùng trước khi nối")
~~~

Trong dữ liệu thật, trùng khóa có thể do **bản ghi lặp không mong muốn**, **nhiều phiên bản lịch sử hợp lệ**, **cùng mã ở hai nhà cung cấp**, hoặc **hai mã phân biệt hoa/thường nhưng chuẩn hóa quá mạnh**. Không nên gọi `drop_duplicates("sku_norm")` mà không kiểm tra vì có thể chọn nhầm tên, nhóm hoặc giá phiên bản.

### 7.4. Khóa ghép ghép thiếu thành phần

Nếu mã `P001` chỉ duy nhất **trong phạm vi nhà cung cấp** chứ không duy nhất toàn hệ thống, khóa đúng có thể là **`(supplier_id, sku)`**, không phải riêng `sku`:

~~~python
# Chỉ là mẫu minh họa khi CẢ HAI bảng đều có supplier_id.
details = order_lines.merge(
    product_catalog,
    on=["supplier_id", "sku_norm"],
    how="left",
    validate="many_to_one",
    indicator=True,
)
~~~

Mẫu này **không chạy trực tiếp với dữ liệu đơn khóa ở mục 5**, vì các bảng ở đó không có cột `supplier_id`. Nó chỉ làm rõ cách đặt khóa ghép nhiều cột khi nghiệp vụ yêu cầu.

### 7.5. Danh mục thay đổi theo thời gian

Nếu `P004` được đổi tên hoặc chuyển nhóm từ tháng trước, danh mục hiện tại có thể không phải danh mục đúng **tại ngày mua**. Có hai câu hỏi khác nhau:

- **Phân tích theo phân loại hiện tại:** ghép với snapshot danh mục hiện thời, ghi rõ quy ước báo cáo lại lịch sử.
- **Phân tích theo phân loại ở ngày bán:** ghép với bản ghi có khoảng hiệu lực bao phủ `order_time` (ví dụ `valid_from <= order_time < valid_to`).

Trường hợp thứ hai cần **as-of / temporal join** theo cả khóa và khoảng thời gian, đồng thời đảm bảo các khoảng hiệu lực **không chồng lấn**. `many_to_one` trên riêng SKU sẽ không mô tả đúng một danh mục dạng lịch sử nhiều phiên bản. Không được xóa bớt phiên bản chỉ để phép merge chạy thành công.

## 8. Đối soát trước và sau khi ghép

**Ghép thành công về kỹ thuật chưa đủ để công bố kết quả.** Một danh sách mã chưa khớp chỉ có ích khi số dòng và tổng tiền được bảo toàn, phần chưa khớp được định lượng và các vấn đề dữ liệu có người chịu trách nhiệm xử lý.

### 8.1. Những bất biến cơ bản

| Kiểm tra | Kỳ vọng với ví dụ | Cách kiểm tra |
| --- | ---: | --- |
| Số dòng trước và sau `LEFT JOIN` | 9 → 9 | `len(details) == len(order_lines)` |
| `line_id` duy nhất | 9 mã duy nhất | `details["line_id"].is_unique` |
| Tổng tiền dòng trước và sau | 1.605.000 → 1.605.000 VND | So hai phép `sum()` độc lập |
| Tổng dòng theo trạng thái | 6 + 2 + 1 = 9 | `summary["line_count"].sum()` |
| Tổng tiền theo trạng thái | 1.130.000 + 400.000 + 75.000 = 1.605.000 VND | `summary["amount_vnd"].sum()` |
| Mã không có trong danh mục | P888, P999 | Lấy các dòng `UNKNOWN_SKU`, `drop_duplicates`/`groupby` |
| Mã bị thiếu trong đơn | 1 dòng (L008) | `sku_norm.isna()` |
| Danh mục có mã không được đặt | P006 | Kiểm tra từ danh mục nhìn sang tập đơn |

**Một lỗi phổ biến:** dùng `inner merge` để chỉ giữ hàng đã khớp, sau đó không kiểm tra tổng số dòng. Báo cáo theo nhóm sản phẩm trở nên “đẹp” nhưng **đánh mất 3/9 dòng và 475.000 VND** của ví dụ.

### 8.2. Cách tính độ phủ

Độ phủ theo dòng:

\[
\text{Match rate theo dòng}
=\frac{\text{Số dòng MATCHED}}{\text{Tổng số dòng}}
=\frac{6}{9}\approx66{,}67\%.
\]

Độ phủ theo **giá trị dòng**:

\[
\text{Matched value share}
=\frac{1.130.000}{1.605.000}\times100\%
\approx70{,}4\%.
\]

Phần giá trị **chưa thể phân nhóm** là `475.000/1.605.000 ≈ 29,6%`. Hai thước đo độ phủ trả lời hai câu hỏi khác nhau: **bao nhiêu dòng có thể tra được** và **bao nhiêu tiền có thể gán vào nhóm danh mục**.

Nếu báo cáo theo **đơn hàng**, cần xác định “đơn hàng được ghép đầy đủ” là **mọi dòng của đơn đều MATCHED**, không chỉ “đơn có ít nhất một dòng MATCHED”:

~~~python
order_coverage = (
    details.groupby("order_id", as_index=False)
    .agg(
        all_lines_matched=("match_status",
                           lambda s: s.eq("MATCHED").all()),
        total_lines=("line_id", "size"),
        order_amount_vnd=("line_amount_vnd", "sum"),
    )
)
affected_orders = order_coverage.loc[
    ~order_coverage["all_lines_matched"]
]
assert order_coverage["order_id"].nunique() == 8
assert len(affected_orders) == 3  # O103, O106, O107
~~~

Ở ví dụ này có **3/8 đơn** chứa ít nhất một dòng chưa ghép được. Với dữ liệu thực tế, một đơn có thể vừa có dòng MATCHED vừa có dòng UNKNOWN_SKU; mã trạng thái **cần được đánh giá trên từng dòng trước** khi tổng hợp lên đơn.

## 9. Xuất danh sách mã chưa khớp để xử lý

Để đưa danh sách ngoại lệ cho nhóm quản lý danh mục, nên xuất ít nhất hai bảng:

1. **Chi tiết theo dòng:** `line_id`, `order_id`, mã nguồn, mã đã chuẩn hóa, số lượng, số tiền, loại ngoại lệ. Dùng để lần về chứng từ và xử lý dòng thiếu mã.
2. **Tổng hợp theo mã chưa khớp:** mã `sku_norm`, số dòng bị ảnh hưởng, số đơn bị ảnh hưởng, tổng giá trị dòng liên quan. Dùng để ưu tiên kiểm tra mã có tác động lớn nhất.

Với pandas và sau khi đã tạo `exceptions`, `unknown_codes`:

~~~python
# Chỉ chạy khi người dùng có quyền ghi file tại thư mục đích.
# Ví dụ minh họa thao tác xuất kết quả trong một dự án thực tế:
exceptions.to_csv("unmatched_order_lines.csv", index=False, encoding="utf-8-sig")
unknown_codes.to_csv("unknown_product_codes.csv", index=False, encoding="utf-8-sig")
~~~

Hai lệnh trên **chỉ là hướng dẫn học**; các tệp CSV **không được tạo trong quá trình soạn bài**. Khi làm việc với dữ liệu thật, xem xét quyền truy cập và tránh đưa định danh đơn hàng/khách hàng vào vị trí chia sẻ không được phép.

### 9.1. Những thông tin hữu ích cho phiếu xử lý

| Trường | Mục đích |
| --- | --- |
| `first_seen_at`, `last_seen_at` nếu nguồn có thời gian | Biết mã bất thường bắt đầu từ khi nào, còn tái diễn không |
| `source_system`, `app_version` hoặc `supplier_id` nếu có | Khoanh vùng hệ thống hoặc phân vùng có vấn đề |
| `line_count`, `order_count`, `amount_vnd` | Xác định quy mô ảnh hưởng, sắp thứ tự ưu tiên |
| `issue_type` | Phân biệt thiếu mã, không thấy mã, va chạm khóa, thiếu phiên bản |
| `owner`, `investigation_status` | Người phụ trách và trạng thái kiểm tra |
| `resolution`, `verified_at` | Giải thích kết quả sửa hoặc xác nhận mã đã ngừng kinh doanh |

**Không tự ghép mã gần giống** (`P888` thành `P008` chẳng hạn) nếu không có bảng ánh xạ được chủ danh mục duyệt. Khớp mờ (*fuzzy matching*) có thể hỗ trợ **gợi ý để con người xét duyệt**, nhưng không phải bằng chứng hai mã đại diện cùng sản phẩm.

## 10. Phân tích nguyên nhân mã chưa khớp

| Biểu hiện | Nguyên nhân khả dĩ | Kiểm tra cần làm | Hướng xử lý phù hợp |
| --- | --- | --- | --- |
| Khác chữ hoa/thường hoặc khoảng trắng | Đầu vào chưa chuẩn hóa | Xem `sku_raw` và `sku_norm`; kiểm tra quy tắc mã | Chuẩn hóa có kiểm soát và lưu mã gốc |
| Mã đơn không có trong danh mục | Danh mục thiếu, SKU cũ, gõ sai, đồng bộ trễ | Đối chiếu hệ thống nguồn và lịch sử danh mục | Bổ sung bản ghi hợp lệ hoặc bảng ánh xạ được duyệt |
| Mã rỗng/null | Quá trình nhập đơn/ETL thiếu trường | Truy vết `line_id`, nguồn và schema | Sửa nguồn, bổ sung quy tắc validation |
| Nhiều bản ghi danh mục cùng mã | Trùng dữ liệu, nhiều phiên bản hoặc khóa ghép thiếu | Đếm theo `sku_norm` và các cột hiệu lực/nhà cung cấp | Xác định khóa đúng, snapshot hoặc join theo thời gian |
| Mã có dấu cách/ký tự đặc biệt | Quy tắc mã khác nhau giữa hệ thống | Đối chiếu từ điển mã thực tế | Chuẩn hóa đúng quy ước; không xóa ký tự có ý nghĩa |
| Nhiều dòng đơn bị mất sau merge | Dùng `inner` hoặc lọc `product_name.notna()` | So sánh `line_id` trước/sau, kiểm tra `_merge` | Dùng `left`, giữ trạng thái chưa khớp |
| Tổng tiền tăng sau merge | Fan-out do danh mục không duy nhất | `validate="many_to_one"`, đếm số dòng theo `line_id` | Giải quyết cardinality trước khi tổng hợp |
| Có khóa ở danh mục nhưng thiếu tên/nhóm | Thuộc tính danh mục thiếu | `_merge == "both"` nhưng `category.isna()` | Tách lỗi **khớp khóa** khỏi lỗi **thiếu thuộc tính** |

**Lưu ý cuối bảng:** một dòng có `_merge == "both"` nhưng `category` rỗng **vẫn khớp SKU**. Nó là một dạng **thiếu thông tin phân loại**, không phải mã chưa tìm thấy. Khi công bố doanh số theo nhóm, nên thêm kiểm tra:

~~~python
matched_missing_category = details.loc[
    details["match_status"].eq("MATCHED") & details["category"].isna(),
    ["line_id", "order_id", "sku_norm", "product_name"],
]
assert matched_missing_category.empty  # Đúng với bộ dữ liệu ví dụ.
~~~

## 11. Mẫu báo cáo kết quả và khuyến nghị

Một bản tóm tắt có ích cho người quyết định không chỉ báo “đã ghép được 66,67% dòng”, mà còn chỉ rõ tác động và hướng xử lý.

> **Phạm vi:** 9 dòng chi tiết thuộc 8 đơn, tất cả đều là dữ liệu minh họa, đơn vị tiền VND.  
> **Độ phủ:** 6 dòng ghép được với danh mục (66,67%), tương ứng 1.130.000/1.605.000 VND (70,4% giá trị dòng).  
> **Ngoại lệ:** P888 và P999 không có trong danh mục (2 dòng, 400.000 VND); L008 thiếu mã (1 dòng, 75.000 VND); tổng 3 đơn có dòng chưa khớp.  
> **Khuyến nghị:** Giữ các dòng ngoại lệ trong tổng giá trị nguồn, kiểm tra mã với chủ danh mục và hệ thống đơn hàng, công bố phần “chưa phân loại” cho đến khi được giải quyết. Không suy luận nhóm sản phẩm của các dòng chưa khớp.

Kết quả ghép danh mục là điều kiện cần để **phân tích theo loại sản phẩm**, nhưng chưa đủ để kết luận sản phẩm nào tạo ra doanh thu kế toán hoặc một chiến dịch làm tăng doanh số. Khi nghiên cứu tác động, cần thêm dữ liệu về trạng thái giao dịch, thời gian, chi phí, phân nhóm, bất định và thiết kế phân tích phù hợp.

## 12. Bài tập thực hành

Hãy tự giải bằng bảng ở mục 3 hoặc thử sửa đoạn pandas trong mục 5. Các con số đều là **giả định**, không cộng thêm các dữ liệu tự tưởng tượng.

### Bài 1 — Đọc đúng grain

Trong bảng dòng đơn có **9 hàng** nhưng chỉ **8 đơn**. Vì sao hai số khác nhau? Dùng biểu thức pandas nào để lấy số đơn duy nhất? Nếu ghép một danh mục khóa SKU duy nhất bằng `LEFT JOIN`, số hàng kết quả kỳ vọng là bao nhiêu?

### Bài 2 — Mã chưa khớp và thiếu mã

Liệt kê riêng (a) **các mã SKU đã có giá trị nhưng không khớp danh mục**, (b) **dòng thiếu SKU**, (c) **mã có trong danh mục nhưng không xuất hiện trong đơn**. Cho biết số dòng và số tiền bị ảnh hưởng ở mỗi nhóm phù hợp.

### Bài 3 — Đối soát tiền

Tính tổng tiền nguồn, tiền các dòng MATCHED, tiền UNKNOWN_SKU và tiền MISSING_SKU. Tính tỷ lệ ghép theo dòng và tỷ trọng giá trị chưa thể phân nhóm. Nếu dùng `inner merge` và báo giá trị theo danh mục như thể là toàn bộ doanh số, báo cáo đã bị thiếu bao nhiêu?

### Bài 4 — Danh mục trùng sau chuẩn hóa

Giả sử thêm vào danh mục một dòng khác có `sku_raw = " p002 "` nhưng `product_name` khác. Khi `normalize_sku()` chạy, điều gì xảy ra với khóa danh mục? Vì sao không nên dùng `drop_duplicates("sku_norm")` một cách tùy tiện? Kiểm tra nào trong mã sẽ chặn lỗi?

### Bài 5 — Một đơn có nhiều trạng thái khớp

Giả sử đơn `O101` có hai dòng: một dòng `P001` MATCHED và một dòng `P777` UNKNOWN_SKU. Đơn `O101` có nên được coi là **khớp hoàn toàn** không? Tại sao tổng số đơn theo từng trạng thái có thể lớn hơn số đơn duy nhất?

### Bài 6 — Lịch sử danh mục

Giả sử `P004` thuộc nhóm “Dịch vụ” hôm nay nhưng được ghi trong nhóm “Quảng bá” tại thời điểm bán tháng trước. Nếu cần báo cáo **theo nhóm tại ngày bán**, tại sao chỉ nối danh mục snapshot hôm nay là không đủ? Nêu những cột hoặc quy tắc cần bổ sung.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** `O101` có hai dòng `L001` và `L002` nên 9 dòng nhưng 8 mã đơn. Dùng `order_lines["order_id"].nunique()`. `LEFT JOIN` nhiều-một với danh mục đã xác nhận duy nhất phải giữ **9 dòng**.

**Bài 2:** (a) `P888` ở `L007` (200.000 VND), `P999` ở `L004` (200.000 VND); tổng **2 dòng, 400.000 VND**. (b) `L008` thiếu SKU, **1 dòng, 75.000 VND**. (c) `P006` có trong danh mục nhưng không nằm trong các dòng đơn hiện tại. Đây không phải một dòng đơn lỗi và không có tiền đơn để cộng trong tập ví dụ.

**Bài 3:** Tổng nguồn **1.605.000**, MATCHED **1.130.000**, UNKNOWN_SKU **400.000**, MISSING_SKU **75.000 VND**. Tỷ lệ ghép theo dòng `6/9 ≈ 66,67%`; tỷ lệ tiền chưa phân nhóm `475.000/1.605.000 ≈ 29,6%`. `inner merge` sẽ làm báo cáo hụt **475.000 VND và 3 dòng** nếu trình bày số ghép được là toàn bộ giá trị.

**Bài 4:** `"P002"` và `" p002 "` cùng chuẩn hóa thành `P002`, gây **khóa danh mục trùng**; nếu merge trực tiếp, dòng đơn `P002` có thể bị nhân bản. `drop_duplicates` không biết bản ghi nào đúng. Kiểm tra `product_catalog["sku_norm"].duplicated().any()` và `validate="many_to_one"` giúp phát hiện/chặn thay vì âm thầm chọn.

**Bài 5:** `O101` **không khớp hoàn toàn** vì còn dòng P777. Nếu nhóm các dòng theo trạng thái rồi đếm số đơn duy nhất trong từng nhóm, `O101` sẽ nằm cả nhóm MATCHED lẫn UNKNOWN_SKU; cộng các số đơn theo nhóm **đếm trùng**. Kiểm tra cấp đơn bằng `groupby("order_id")` và `all()` trên cờ MATCHED.

**Bài 6:** Snapshot hiện tại có thể gán lại lịch sử sai nhóm. Cần thời điểm bán ở dòng đơn, bảng lịch sử danh mục với `valid_from`/`valid_to` (hoặc tương đương), khóa SKU và quy tắc chọn bản ghi **có hiệu lực tại thời điểm bán**; phải kiểm tra các khoảng hiệu lực có chồng lấn không.

</details>

## 13. Checklist trước khi bàn giao kết quả ghép

- [ ] Xác định grain: **dòng đơn** khác **đơn**; kiểm tra `line_id` duy nhất và `order_id` phù hợp.
- [ ] Xác nhận định nghĩa mã sản phẩm, quy tắc viết hoa/khoảng trắng và **kiểu chuỗi** để không mất số 0 đầu mã.
- [ ] Giữ **mã gốc** và tạo **mã chuẩn hóa** riêng; không làm thay đổi source không được phê duyệt.
- [ ] Kiểm tra **khóa danh mục rỗng hoặc trùng sau chuẩn hóa** trước khi nối.
- [ ] Sử dụng `how="left"` và `validate="many_to_one"` để bảo toàn dòng đơn; dùng `indicator=True` để nhận diện khóa không tìm thấy.
- [ ] Phân biệt rõ **UNKNOWN_SKU** (mã có nhưng không thấy), **MISSING_SKU** (thiếu mã) và **thiếu thuộc tính danh mục** (mã có nhưng tên/nhóm rỗng).
- [ ] Đối soát **số dòng, tổng tiền và số khóa duy nhất** trước/sau nối; không chỉ kiểm tra một tỷ lệ ghép.
- [ ] Xuất danh sách **mã chưa khớp** và **ngoại lệ theo dòng**, có số lượng/tổng giá trị để ưu tiên điều tra.
- [ ] Không loại bỏ dòng chưa khớp khi tính giá trị toàn nguồn; báo rõ **độ phủ và phần chưa phân loại**.
- [ ] Kiểm tra khóa ghép có cần **nhà cung cấp, thị trường, phiên bản** hoặc thời điểm hiệu lực không.
- [ ] Chỉ kết luận “mã sai” sau khi đối chiếu lịch sử danh mục, nguồn đơn, pipeline và quy tắc nghiệp vụ.
- [ ] Giới hạn chia sẻ các danh sách ngoại lệ chứa mã đơn, khách hàng hoặc thông tin nhạy cảm theo chính sách dữ liệu.

## 14. Ghi nhớ

Để **ghép đơn hàng với danh mục và liệt kê mã sản phẩm chưa khớp** bằng Python, hãy đi theo thứ tự **kiểm tra grain → chuẩn hóa khóa → xác nhận danh mục duy nhất → `LEFT MERGE` có `validate` và `indicator` → tách ngoại lệ → đối soát số dòng và tiền**.

Với bộ dữ liệu minh họa, **6/9 dòng khớp**, **P888/P999 không có trong danh mục**, **L008 thiếu mã**, và tổng tiền **1.605.000 VND** phải được bảo toàn dù có **475.000 VND chưa thể gán nhóm sản phẩm**. Kết quả cuối không chỉ là bảng tên sản phẩm được bổ sung: nó còn là **danh sách các khoảng trống dữ liệu có định lượng ảnh hưởng**, giúp nhóm phân tích kiểm soát độ tin cậy trước khi đưa ra khuyến nghị kinh doanh.
