# Đối chiếu cách pandas và SQL ghép các hàng có khóa rỗng

Trong **DATA_ANALYTICS**, một câu hỏi như “Doanh số theo nhóm sản phẩm là bao nhiêu?” thường cần nối dòng đơn hàng với danh mục sản phẩm. Người phân tích có thể dùng SQL để trích xuất, rồi dùng **NumPy và pandas** để khám phá, phân khúc, kiểm định giả thuyết hoặc xây dựng dữ liệu đầu vào cho dự báo. Tuy nhiên, **cùng một phép nối theo mã sản phẩm có thể cho kết quả khác nhau giữa pandas và SQL khi mã bị thiếu**. Nếu không nhận diện khác biệt này, số dòng ghép được, tổng tiền theo nhóm và cả các kết luận kinh doanh có thể sai dù chương trình không báo lỗi.

Bài thuộc chương **NumPy và pandas nâng cao** này so sánh chính xác hành vi của **`pandas.DataFrame.merge()`** và **`SQL LEFT JOIN ... ON a.key = b.key`** với khóa rỗng, giải thích nguồn gốc khác biệt, hướng dẫn cách khôi phục ngữ nghĩa mong muốn và thiết kế các phép đối soát.

Ví dụ xuyên suốt sử dụng các dòng đơn hàng và danh mục dịch vụ trên **một nền tảng cho thuê giả định**. Mọi mã, tiền và tên dịch vụ trong bài đều là **dữ liệu minh họa**, không phản ánh hệ thống thực.

## 1. Kết quả học tập

Sau bài học, người đọc có thể:

1. Phân biệt giá trị khóa **thực sự bị thiếu** (`None`, `np.nan`, `pd.NA`, SQL `NULL`) với mã có giá trị như `"P001"`, chuỗi rỗng `""`, chuỗi toàn dấu cách và chuỗi ký tự `"NULL"`.
2. Giải thích vì sao **pandas có thể ghép các khóa null ở hai phía** còn **SQL `ON left.key = right.key` thông thường không ghép `NULL = NULL`**.
3. Dùng `merge()`, `indicator=True`, `validate="many_to_one"`, `isna()` và `notna()` để phát hiện và quản lý các hàng thiếu khóa.
4. Viết phép nối pandas **không cho các dòng thiếu khóa ở bảng trái ghép vào dòng thiếu khóa của danh mục**, tương đương mục tiêu của SQL `ON =` trong ví dụ.
5. Đối soát số dòng, tổng tiền và danh sách ngoại lệ; nhận biết trường hợp **có một khóa null ở bảng danh mục vẫn vượt qua kiểm tra `many_to_one`**.
6. Xử lý các ca nâng cao: nhiều khóa rỗng, khóa ghép nhiều cột, chuẩn hóa tạo thêm giá trị thiếu, danh mục theo thời gian và dữ liệu nguồn chưa đủ.

## 2. Vì sao cần xác định ý nghĩa của khóa trước khi nối?

Xét hai nguồn:

| Nguồn | Grain — một hàng đại diện cho | Khóa cần ghép | Quan hệ kỳ vọng |
| --- | --- | --- | --- |
| `order_lines` | Một **dòng sản phẩm** trong một đơn | `sku` của dòng đơn | Nhiều dòng đơn có thể dùng cùng một SKU |
| `product_catalog` | Một sản phẩm tại snapshot danh mục | `sku` của sản phẩm | **Tối đa một dòng danh mục cho mỗi SKU hợp lệ** |

Mục tiêu là bổ sung `product_name` và `category` từ danh mục vào từng dòng đơn mà **không làm mất hoặc nhân bản dòng đơn**.

Nhưng `sku` trống cần được hiểu là **“chưa biết mã sản phẩm”**, không phải một mã sản phẩm chung có tên “chưa biết”. Hai đơn cùng thiếu mã **không có nghĩa** chúng mua cùng một sản phẩm. Một dòng danh mục thiếu `sku` cũng không thể xác nhận đó là sản phẩm tương ứng với bất kỳ đơn thiếu mã nào.

Khi xử lý bài toán này, ba câu hỏi phải được trả lời trước khi `JOIN`:

- **Khóa nào nhận diện thực thể?** Ví dụ `sku`, hay cần thêm `supplier_id` hoặc `market_id`?
- **Giá trị rỗng có ý nghĩa gì?** “Không thu thập được”, “không áp dụng”, “đang chờ đồng bộ” hay một mã đặc biệt thật sự?
- **Ghép được một hàng nghĩa là gì?** Khóa hợp lệ trùng nhau, hay chỉ vì hai ô cùng thiếu giá trị?

**Nguyên tắc của ví dụ:** thiếu `sku` **không đủ căn cứ để ghép sản phẩm**, kể cả khi bảng danh mục cũng có dòng thiếu `sku`.

## 3. SQL và pandas có ngữ nghĩa khác nhau với khóa null

### 3.1. SQL: `NULL = NULL` không phải `TRUE`

Trong SQL chuẩn, `NULL` biểu thị giá trị không biết/không có. Phép so sánh bằng thông thường vận hành theo **logic ba giá trị**: `TRUE`, `FALSE` và `UNKNOWN`.

~~~sql
-- Cách kiểm tra minh họa (PostgreSQL).
SELECT
    NULL::text = NULL::text AS equals_null, -- NULL (UNKNOWN)
    NULL IS NULL AS is_null,             -- TRUE
    NULL IS NOT DISTINCT FROM NULL
        AS null_safe_equal;              -- TRUE trong PostgreSQL
~~~

Với phép nối quen thuộc:

~~~sql
SELECT o.line_id, o.sku, p.product_name
FROM order_lines AS o
LEFT JOIN product_catalog AS p
    ON o.sku = p.sku;
~~~

Hàng `o.sku IS NULL` **không tìm được bản ghi khớp theo điều kiện `=`**, kể cả khi `p.sku IS NULL`. Do là `LEFT JOIN`, dòng đơn vẫn xuất hiện, nhưng các cột từ danh mục nhận `NULL`.

**Quan trọng:** không nên phát biểu “SQL tuyệt đối không thể ghép hai null”. Một số cú pháp **cố ý cho phép ghép null với null**, như `IS NOT DISTINCT FROM` ở PostgreSQL và các hệ hỗ trợ, hoặc `<=>` trong MySQL. Bài so sánh với **phép bằng `=` thông thường**.

### 3.2. pandas: `merge` có thể ghép hai khóa thiếu nhau

Theo ngữ nghĩa ghép khóa của pandas, nếu **cả hai cột khóa** chứa giá trị thiếu, các dòng có khóa thiếu **có thể được ghép với nhau**.

~~~python
import pandas as pd

left = pd.DataFrame({"id": ["L1"], "sku": [pd.NA]})
right = pd.DataFrame({"sku": [pd.NA], "category": ["Chưa phân loại"]})

result = left.merge(
    right, on="sku", how="left",
    validate="many_to_one", indicator=True
)
print(result[["id", "sku", "category", "_merge"]])
# L1 | <NA> | Chưa phân loại | both
~~~

`_merge == "both"` ở đây chỉ có nghĩa **pandas đã tìm được khóa để nối theo quy tắc của pandas**; **không phải** bằng chứng dòng đơn có mã sản phẩm hợp lệ. Nếu đưa `category = "Chưa phân loại"` này thành thuộc tính thật của đơn, bạn đang gán danh mục dựa trên **sự trùng nhau của hai giá trị chưa biết**.

### 3.3. Bảng đối chiếu ngắn

| Trường hợp | SQL `ON l.sku = r.sku` | pandas `merge(on="sku")` |
| --- | --- | --- |
| `"P001"` ở cả hai phía | Ghép | Ghép |
| `"P001"` với `"P002"` | Không ghép | Không ghép |
| Khóa thiếu ở trái, khóa `"P001"` ở phải | Không ghép | Không ghép |
| **Khóa thiếu ở cả hai phía** | **Không ghép** | **Có thể ghép** |
| Cả hai phía có **nhiều dòng khóa thiếu** | Không tạo ghép từ `=`; `LEFT JOIN` giữ các dòng trái | Có thể tạo **tích Descartes trong nhóm khóa thiếu** |

Nếu câu hỏi chỉ là “có khóa nào thiếu?” thì dùng `IS NULL` trong SQL, `.isna()` trong pandas. **Không dùng phép `==` để quyết định hai giá trị thiếu là cùng một thực thể**.

## 4. Ví dụ số liệu: cùng bảy dòng đơn, hai kết quả ghép

Giả sử đơn hàng có **7 dòng thuộc 6 đơn**:

| line_id | order_id | sku_raw | line_amount_vnd |
| --- | --- | --- | ---: |
| L01 | O101 | P001 | 200.000 |
| L02 | O101 | `NULL` / thiếu mã | 120.000 |
| L03 | O102 | P002 | 150.000 |
| L04 | O103 | `NULL` / thiếu mã | 50.000 |
| L05 | O104 | P999 | 80.000 |
| L06 | O105 | P001 | 100.000 |
| L07 | O106 | `"  "` / chỉ khoảng trắng | 30.000 |

Các giá trị tiền này là **giá trị dòng đơn** đã được xác nhận theo giả định minh họa, không phải giá danh mục. Tổng:

\[
200.000+120.000+150.000+50.000+80.000+100.000+30.000
=730.000\ \text{VND}.
\]

Danh mục có bốn dòng:

| sku_raw | product_name | category |
| --- | --- | --- |
| P001 | Gói tin nổi bật | Quảng bá |
| P002 | Gói hỗ trợ | Dịch vụ |
| `NULL` / thiếu mã | DÒNG THIẾU MÃ - KHÔNG ĐƯỢC GÁN | Chưa xác định |
| P003 | Báo cáo thị trường | Phân tích |

**Dòng danh mục không có SKU là bản ghi chất lượng dữ liệu kém**, được cố tình thêm vào để mô phỏng nguy cơ của pandas. Không có quy tắc nào nói nó đại diện cho tất cả các đơn bị thiếu SKU. `P003` có trong danh mục nhưng không xuất hiện trong đơn; `P999` có trên đơn nhưng không có trong danh mục.

Trước khi ghép, chuẩn hóa `sku_raw` về `sku_norm` bằng cách loại khoảng trắng hai đầu, đổi chữ hoa **khi quy tắc nghiệp vụ cho phép**, và biến chuỗi rỗng sau chuẩn hóa thành khóa thiếu. Khi đó:

- `L02`, `L04` và `L07` đều có `sku_norm = <NA>`.
- `L01` và `L06` có `sku_norm = P001`.
- `L03` có `sku_norm = P002`.
- `L05` có `sku_norm = P999`, không có ở danh mục.

### 4.1. Kết quả ghép “ngây thơ” theo pandas

Khi dùng `merge` trực tiếp với danh mục **còn một dòng khóa null**, ta có thể thu được:

| line_id | sku_norm | _merge | category từ danh mục | Có thực sự khớp SKU hợp lệ? |
| --- | --- | --- | --- | --- |
| L01 | P001 | both | Quảng bá | Có |
| L02 | `<NA>` | both | Chưa xác định | **Không** |
| L03 | P002 | both | Dịch vụ | Có |
| L04 | `<NA>` | both | Chưa xác định | **Không** |
| L05 | P999 | left_only | `NULL` | Không, mã có nhưng chưa tìm thấy |
| L06 | P001 | both | Quảng bá | Có |
| L07 | `<NA>` | both | Chưa xác định | **Không** |

Vì chỉ có **một dòng null bên phải**, số dòng sau `merge` vẫn bằng **7**. `validate="many_to_one"` cũng **có thể PASS**, vì phía danh mục không có khóa nào xuất hiện hơn một lần, kể cả khóa null. Đây là lỗi ngữ nghĩa dễ bỏ qua: **hàng không tăng nhưng ba dòng thiếu SKU lại được gắn tên/nhóm từ bản ghi thiếu SKU ở danh mục**.

Nếu chỉ đếm `_merge == "both"`, ta nhận **6/7 dòng**, với giá trị **650.000 VND**; nhưng đã tính nhầm **200.000 VND của ba dòng thiếu mã** vào “khớp danh mục”. Số khớp có căn cứ thực sự chỉ là **3/7 dòng, 450.000 VND**.

### 4.2. Kết quả từ SQL `LEFT JOIN ... ON =`

Với cùng khóa đã chuẩn hóa và quan hệ nhiều-một hợp lệ, SQL `ON o.sku_norm = p.sku_norm` sẽ giữ cả 7 dòng đơn, nhưng:

- **3 dòng** SKU hợp lệ được ghép: `L01, L03, L06`.
- **3 dòng** thiếu SKU không được ghép: `L02, L04, L07`.
- **1 dòng** có SKU lạ không được ghép: `L05`.

Tổng giá trị dòng của ba nhóm tương ứng là **450.000 + 200.000 + 80.000 = 730.000 VND**.

Kết luận từ ví dụ: **hai phép nối có thể cùng trả 7 dòng nhưng khác hoàn toàn về số dòng được coi là khớp danh mục**. Kiểm tra số hàng trước–sau là cần thiết, **nhưng không đủ**.

## 5. pandas: mã tự chứa để thấy sự khác biệt

Đoạn mã Python dưới đây dùng dữ liệu giả định ở mục 4; không đọc hoặc tạo tệp từ môi trường bên ngoài. Cần có pandas trong môi trường học.

~~~python
import pandas as pd

# Một hàng mỗi dòng đơn hàng; line_amount_vnd là số nguyên VND.
order_lines = pd.DataFrame(
    [
        ("L01", "O101", "P001", 200_000),
        ("L02", "O101", None,   120_000),
        ("L03", "O102", "P002", 150_000),
        ("L04", "O103", pd.NA,   50_000),
        ("L05", "O104", "P999",  80_000),
        ("L06", "O105", "P001", 100_000),
        ("L07", "O106", "  ",    30_000),
    ],
    columns=["line_id", "order_id", "sku_raw", "line_amount_vnd"],
)

product_catalog = pd.DataFrame(
    [
        ("P001", "Gói tin nổi bật", "Quảng bá"),
        ("P002", "Gói hỗ trợ", "Dịch vụ"),
        (None, "DÒNG THIẾU MÃ - KHÔNG ĐƯỢC GÁN", "Chưa xác định"),
        ("P003", "Báo cáo thị trường", "Phân tích"),
    ],
    columns=["sku_raw", "product_name", "category"],
)

# Khóa gốc được giữ nguyên để có thể tra soát.
# Chỉ upper() khi hệ thống xác nhận SKU không phân biệt hoa/thường.
def normalize_sku(series):
    return (
        series.astype("string")
              .str.strip()
              .str.upper()
              .replace("", pd.NA)
    )

order_lines["sku_norm"] = normalize_sku(order_lines["sku_raw"])
product_catalog["sku_norm"] = normalize_sku(product_catalog["sku_raw"])

assert len(order_lines) == 7
assert order_lines["line_id"].is_unique
assert order_lines["order_id"].nunique() == 6
assert int(order_lines["line_amount_vnd"].sum()) == 730_000
assert int(order_lines["sku_norm"].isna().sum()) == 3
assert int(product_catalog["sku_norm"].isna().sum()) == 1

# Ví dụ CỐ Ý KHÔNG AN TOÀN: pandas ghép cả các khóa thiếu.
naive = order_lines.merge(
    product_catalog[["sku_norm", "product_name", "category"]],
    on="sku_norm",
    how="left",
    indicator=True,
    validate="many_to_one",
)

assert len(naive) == 7                # Không phình dòng!
assert int(naive["_merge"].eq("both").sum()) == 6
assert int(naive.loc[
    naive["_merge"].eq("both"), "line_amount_vnd"
].sum()) == 650_000                 # Nhưng gồm cả 200.000 VND thiếu mã.

print(naive[[
    "line_id", "sku_raw", "sku_norm", "category", "_merge"
]].to_string(index=False))
~~~

**Không nên dùng kết quả `naive` cho báo cáo phân khúc.** Nó được tạo để chỉ ra rằng một kiểm tra `validate="many_to_one"` và kiểm tra `len()` đều có thể PASS trong khi việc **gán category cho khóa thiếu** vẫn sai.

### 5.1. Vì sao `None`, `pd.NA` và chuỗi khoảng trắng cùng khớp?

Trong đoạn mã, `normalize_sku()` chuyển cột về **pandas nullable string dtype**:

- `None` và `pd.NA` trở thành giá trị thiếu mà `isna()` nhận diện được.
- `"  "` sau `str.strip()` trở thành `""`, rồi được đổi thành `pd.NA`.
- `"P001"` và `"P002"` vẫn là khóa có giá trị.

Phép `merge()` xét các giá trị thiếu trong khóa và có thể khớp chúng với nhau. **Không nên kết luận hai SKU giống nhau** chỉ từ việc cả hai cùng được biểu diễn bằng `<NA>`. Đây là **quy tắc ghép của thư viện**, không phải quy tắc nhận diện sản phẩm.

Đối với dữ liệu `np.nan` và `None` ở các kiểu cột khác, phải làm rõ cách pandas nhận biết thiếu sau khi chuẩn hóa kiểu dữ liệu; dùng `isna()` để kiểm tra, thay vì tự dựa vào `x == x` hoặc `x == pd.NA`.

## 6. Cách ghép pandas an toàn theo mục tiêu SQL `ON =`

Với mã sản phẩm, giải pháp nên là **loại khóa null khỏi phía danh mục được phép dùng làm lookup**, nhưng **giữ nguyên các dòng đơn null ở bảng trái** để báo ngoại lệ.

Đồng thời phải lưu lại dòng danh mục thiếu mã như **một ngoại lệ riêng**. “Không cho tham gia lookup” **không** đồng nghĩa xóa chứng cứ chất lượng dữ liệu.

~~~python
# Chạy tiếp sau mã ở mục 5.

# A. Ghi nhận lỗi khóa của bảng danh mục trước khi chọn tập lookup.
invalid_catalog_keys = product_catalog.loc[
    product_catalog["sku_norm"].isna(),
    ["sku_raw", "product_name", "category"],
].copy()
assert len(invalid_catalog_keys) == 1

# B. Chỉ các SKU thật sự có giá trị mới được tham gia lookup.
catalog_lookup = product_catalog.loc[
    product_catalog["sku_norm"].notna(),
    ["sku_norm", "product_name", "category"],
].copy()

if not catalog_lookup["sku_norm"].is_unique:
    raise ValueError("Danh mục có SKU trùng sau chuẩn hóa")

# C. LEFT MERGE: bảng trái vẫn có tất cả dòng đơn, kể cả thiếu SKU.
# Không có khóa null ở phải => null ở trái không thể khớp với null ở phải.
safe = order_lines.merge(
    catalog_lookup,
    on="sku_norm",
    how="left",
    validate="many_to_one",
    indicator=True,
)

# D. Xếp trạng thái theo ý nghĩa nghiệp vụ, không chỉ theo _merge.
safe["match_status"] = "MATCHED"
safe.loc[
    safe["sku_norm"].isna(), "match_status"
] = "MISSING_SKU"
safe.loc[
    safe["sku_norm"].notna() & safe["_merge"].eq("left_only"),
    "match_status"
] = "UNKNOWN_SKU"

# E. Đối soát độc lập.
assert len(safe) == 7
assert safe["line_id"].is_unique
assert int(safe["line_amount_vnd"].sum()) == 730_000
assert int(safe["match_status"].eq("MATCHED").sum()) == 3
assert int(safe["match_status"].eq("MISSING_SKU").sum()) == 3
assert int(safe["match_status"].eq("UNKNOWN_SKU").sum()) == 1
assert int(safe.loc[
    safe["match_status"].eq("MATCHED"), "line_amount_vnd"
].sum()) == 450_000
assert int(safe.loc[
    safe["match_status"].eq("MISSING_SKU"), "line_amount_vnd"
].sum()) == 200_000
assert int(safe.loc[
    safe["match_status"].eq("UNKNOWN_SKU"), "line_amount_vnd"
].sum()) == 80_000

# F. Hai danh sách để điều tra có mục tiêu.
missing_sku_lines = safe.loc[
    safe["match_status"].eq("MISSING_SKU"),
    ["line_id", "order_id", "sku_raw", "line_amount_vnd"],
]

unknown_sku_codes = (
    safe.loc[safe["match_status"].eq("UNKNOWN_SKU")]
        .groupby("sku_norm", as_index=False)
        .agg(
            line_count=("line_id", "size"),
            amount_vnd=("line_amount_vnd", "sum"),
        )
        .sort_values("sku_norm")
)

print(safe[[
    "line_id", "sku_norm", "category", "_merge", "match_status"
]].to_string(index=False))
print("\nDòng đơn thiếu SKU:\n", missing_sku_lines.to_string(index=False))
print("\nMã SKU chưa có trong danh mục:\n",
      unknown_sku_codes.to_string(index=False))
print("\nDòng danh mục thiếu khóa:\n",
      invalid_catalog_keys.to_string(index=False))
~~~

**Lý do cách làm an toàn:** bên phải **không có khóa thiếu**; dù pandas có quy tắc ghép null, không tồn tại null bên phải để nó ghép. Các dòng đơn thiếu mã vẫn nằm nguyên ở bảng trái. `_merge == "left_only"` sẽ bao gồm cả `MISSING_SKU` và `UNKNOWN_SKU`, nên dùng `sku_norm.isna()` để phân biệt hai nguyên nhân.

Nếu quy định kiểm soát dữ liệu yêu cầu **chặn toàn bộ pipeline** khi danh mục chứa khóa thiếu, có thể dùng `raise ValueError` thay vì tiếp tục tạo `catalog_lookup`. Bài minh họa phương án **cách ly lỗi danh mục có kiểm toán**, còn quyết định chặn hay cho báo cáo hạn chế cần phụ thuộc mức rủi ro của KPI.

### 6.1. Bảng kết quả của cách ghép an toàn

| line_id | sku_norm | category | _merge | match_status | Giá trị (VND) |
| --- | --- | --- | --- | --- | ---: |
| L01 | P001 | Quảng bá | both | MATCHED | 200.000 |
| L02 | `<NA>` | `NULL` | left_only | MISSING_SKU | 120.000 |
| L03 | P002 | Dịch vụ | both | MATCHED | 150.000 |
| L04 | `<NA>` | `NULL` | left_only | MISSING_SKU | 50.000 |
| L05 | P999 | `NULL` | left_only | UNKNOWN_SKU | 80.000 |
| L06 | P001 | Quảng bá | both | MATCHED | 100.000 |
| L07 | `<NA>` | `NULL` | left_only | MISSING_SKU | 30.000 |

Kết quả này có **cùng số dòng và cùng tổng tiền với `naive`**, nhưng khác về **ngữ nghĩa của ba dòng thiếu SKU**. Đây là cách bảo toàn cả **dữ liệu quan sát** và **mức độ chưa chắc chắn**.

## 7. SQL tương đương: có thể chạy độc lập trên cùng dữ liệu

Đoạn sau sử dụng **PostgreSQL**. Phép `BTRIM` xóa khoảng trắng hai đầu và `NULLIF(..., '')` chuyển chuỗi rỗng sau chuẩn hóa về SQL `NULL`. Trong môi trường có cách lưu SKU phân biệt hoa/thường, **không dùng `UPPER`**; bài dùng nó theo giả định mã không phân biệt chữ hoa/thường.

~~~sql
WITH order_lines (line_id, order_id, sku_raw, line_amount_vnd) AS (
    VALUES
        ('L01', 'O101', 'P001'::text, 200000::bigint),
        ('L02', 'O101', NULL::text,  120000),
        ('L03', 'O102', 'P002',      150000),
        ('L04', 'O103', NULL::text,   50000),
        ('L05', 'O104', 'P999',       80000),
        ('L06', 'O105', 'P001',      100000),
        ('L07', 'O106', '  ',         30000)
),
product_catalog (sku_raw, product_name, category) AS (
    VALUES
        ('P001'::text, 'Gói tin nổi bật', 'Quảng bá'),
        ('P002',       'Gói hỗ trợ', 'Dịch vụ'),
        (NULL::text,   'DÒNG THIẾU MÃ - KHÔNG ĐƯỢC GÁN',
                       'Chưa xác định'),
        ('P003',       'Báo cáo thị trường', 'Phân tích')
),
normalized_orders AS (
    SELECT
        line_id,
        order_id,
        sku_raw,
        NULLIF(UPPER(BTRIM(sku_raw)), '') AS sku_norm,
        line_amount_vnd
    FROM order_lines
),
normalized_catalog AS (
    SELECT
        sku_raw,
        NULLIF(UPPER(BTRIM(sku_raw)), '') AS sku_norm,
        product_name,
        category
    FROM product_catalog
)
SELECT
    o.line_id,
    o.order_id,
    o.sku_norm,
    o.line_amount_vnd,
    p.category,
    CASE
        WHEN o.sku_norm IS NULL THEN 'MISSING_SKU'
        WHEN p.sku_norm IS NULL THEN 'UNKNOWN_SKU'
        ELSE 'MATCHED'
    END AS match_status
FROM normalized_orders AS o
LEFT JOIN normalized_catalog AS p
    ON o.sku_norm = p.sku_norm
ORDER BY o.line_id;
~~~

**Kỳ vọng:** SQL giữ **7 dòng** và trả các trạng thái **3 MATCHED, 3 MISSING_SKU, 1 UNKNOWN_SKU** như cách pandas an toàn ở mục 6. Dòng null trong `normalized_catalog` **không ghép** với các dòng null phía đơn vì điều kiện `ON =` không nhận `UNKNOWN` là `TRUE`.

**Cảnh báo:** trong SQL, phép ghép thông thường chỉ có hành vi đã mô tả khi người viết thực sự dùng **`ON o.sku_norm = p.sku_norm`**. Nếu chuyển sang:

~~~sql
-- PostgreSQL: so sánh null-safe, KHÁC ngữ nghĩa ON = thông thường.
ON o.sku_norm IS NOT DISTINCT FROM p.sku_norm
~~~

thì `NULL` ở cả hai phía **sẽ ghép**, giống tình huống pandas ngây thơ. Kỹ thuật này **không sai tự thân**; nó chỉ sai khi điều kiện nghiệp vụ là “thiếu mã không chứng minh cùng một sản phẩm”. Không nên cố thay `NULL` bằng một sentinel chung như `"__MISSING__"` ở hai phía rồi ghép bằng `=`, vì đó cũng là một cách **ép các bản ghi chưa biết thành cùng khóa**, và sentinel có thể xung đột với mã thật.

## 8. Trường hợp nhiều dòng thiếu khóa: vì sao tổng tiền có thể tăng?

Trong ví dụ gốc, bảng đơn có **3 dòng thiếu SKU** và danh mục có **1 dòng thiếu SKU**. Điều đó tạo **3 × 1 = 3 lần ghép null** trong pandas; không làm tăng số dòng, nhưng vẫn gán sai danh mục.

Giả sử danh mục có **hai dòng khóa thiếu** thay vì một:

| Phía trái | Số dòng khóa thiếu | Phía phải | Số dòng khóa thiếu |
| --- | ---: | --- | ---: |
| Dòng đơn | 3 | Danh mục | 2 |

Pandas có thể tạo **3 × 2 = 6 hàng kết quả** chỉ từ nhóm khóa thiếu. So với 3 hàng thiếu SKU ở bảng đơn ban đầu, **thừa 3 hàng**. Nếu các SKU hợp lệ vẫn duy nhất như trước:

- Số hàng kết quả có thể tăng từ **7 lên 10**.
- Tổng giá trị dòng có thể tăng từ **730.000 VND lên 930.000 VND**, vì ba dòng thiếu SKU trị giá 200.000 VND bị đếm hai lần.
- Nếu dùng `validate="many_to_one"`, pandas **phải từ chối** trường hợp có hai khóa thiếu bên phải vì khóa bên phải không duy nhất. Nhưng nếu bỏ `validate`, lỗi dễ bị âm thầm lan sang tổng tiền.

**Phân biệt hai kiểu lỗi:**

1. **Một khóa null bên phải:** `validate="many_to_one"` có thể vẫn PASS; **tổng tiền không phình** nhưng gắn thuộc tính sai.
2. **Nhiều khóa null bên phải:** cả **cardinality** và ý nghĩa sản phẩm đều có nguy cơ sai; `validate` giúp phát hiện trùng khóa nhưng không thay thế việc kiểm soát null.

Với SQL `ON =`, không phát sinh ghép null–null nên **số dòng đơn thiếu SKU vẫn là 3**, dù bảng phải có hai dòng null. Tuy nhiên nếu bảng phải có **hai dòng trùng `P001`**, SQL vẫn nhân bản các dòng `P001`. Kiểm tra trùng khóa thật và cardinality luôn cần làm ở **cả hai hệ**.

## 9. Vì sao chỉ dựa vào cột `_merge` là chưa đủ?

`indicator=True` tạo cột `_merge` trong pandas, thông thường có các giá trị:

| `_merge` | Ý nghĩa kỹ thuật | Giới hạn về mặt kinh doanh |
| --- | --- | --- |
| `both` | Pandas tìm thấy bản ghi phù hợp theo quy tắc merge | **Có thể bao gồm khóa null–null**, chưa chứng minh khóa sản phẩm hợp lệ |
| `left_only` | Dòng trái không có bản ghi ghép ở phải | Có thể là **SKU lạ**, **SKU thiếu**, hoặc thiếu dữ liệu danh mục |
| `right_only` | Dòng phải không ghép được với dòng trái | Không xuất hiện từ `how="left"`; chỉ thấy khi `right`/`outer` phù hợp |

Vì thế cần tối thiểu hai tín hiệu để định nghĩa trạng thái:

~~~python
has_valid_key = safe["sku_norm"].notna()
matched_lookup = safe["_merge"].eq("both")

assert int((has_valid_key & matched_lookup).sum()) == 3
assert int((~has_valid_key).sum()) == 3
assert int((has_valid_key & ~matched_lookup).sum()) == 1
~~~

Nếu tập danh mục có khóa hợp lệ nhưng `category` bị thiếu, hàng đó có thể có `_merge == "both"` mà vẫn **chưa đủ thông tin để phân nhóm**. Khi đó thêm trạng thái **`MISSING_CATEGORY`** riêng; đừng đánh đồng “ghép khóa thành công” với “có đủ thuộc tính báo cáo”.

## 10. Cẩn trọng với kiểu dữ liệu và cách chuẩn hóa khóa

### 10.1. `None`, `np.nan`, `pd.NA` và chuỗi ký tự

Trong Python/pandas, các đại diện thiếu dữ liệu phổ biến gồm:

- `None`: giá trị vắng mặt ở Python.
- `np.nan`: ký hiệu giá trị thiếu trong nhiều mảng số thực NumPy; phép `np.nan == np.nan` không phải kiểm tra khớp khóa hợp lệ.
- `pd.NA`: đại diện thiếu của các nullable dtypes trong pandas.
- `NaT`: giá trị thiếu trong dữ liệu thời gian.

Để kiểm tra chung, dùng `pd.isna(x)` hoặc `Series.isna()`; để chọn giá trị có mã, dùng `notna()`. Tránh `Series == pd.NA` vì phép so sánh có thể tạo **giá trị logic chưa xác định**; kết quả không phải mặt nạ True/False thuần túy để phân loại.

Ngược lại, các giá trị sau **không mặc nhiên là missing**:

- `""`: chuỗi rỗng.
- `"   "`: chuỗi khoảng trắng.
- `"NULL"`, `"N/A"`, `"nan"`: **chuỗi văn bản**, chỉ biến thành thiếu dữ liệu nếu quy tắc nhập liệu có quy định.
- `0`, `"0"`, `"0000"`: có thể là mã hợp lệ; không được đổi thành missing chỉ vì giá trị nhìn đặc biệt.

Ví dụ NumPy/pandas ngắn:

~~~python
import numpy as np
import pandas as pd

values = pd.Series([None, np.nan, pd.NA, "", "   ", "NULL", "P001"],
                   dtype="string")

print(values.isna().tolist())
# [True, True, True, False, False, False, False]

after_normalization = normalize_sku(values)
print(after_normalization.isna().tolist())
# [True, True, True, True, True, False, False]
~~~

**Lưu ý:** hàm `normalize_sku` được định nghĩa ở mục 5. `"NULL"` vẫn là **một chuỗi có giá trị** sau bước chuẩn hóa minh họa; nếu dữ liệu nguồn thực dùng nó làm placeholder, phải có quy tắc riêng để chuyển. Tuyệt đối tránh thay `astype("string")` bằng `astype(str)` một cách máy móc: tùy loại giá trị, nó có thể biến dấu hiệu thiếu thành chuỗi ký tự `"None"` hoặc `"nan"` và làm mất ý nghĩa thiếu.

### 10.2. Chuẩn hóa quá mạnh cũng có thể ghép sai

Nếu SKU thực sự **phân biệt chữ hoa/thường** hoặc khoảng trắng có ý nghĩa, `.str.upper()`/`.str.strip()` có thể gộp hai mã khác nhau thành một. Cần:

1. Giữ **mã gốc** và cột khóa chuẩn hóa riêng.
2. Nhận diện **va chạm khóa** sau chuẩn hóa, nhất là ở bảng danh mục.
3. Chỉ áp dụng quy tắc xóa khoảng trắng/chuyển chữ hoa theo từ điển mã hoặc chủ sở hữu nguồn.
4. Không tự đổi `"0012"` thành số `12`, vì số 0 đầu mã có thể mang ý nghĩa.
5. Kiểm tra cách dữ liệu được đọc từ CSV/Excel/SQL; nhiều hệ thống tự suy kiểu làm mất số 0 đầu.

Nếu tạo khóa chuẩn hóa làm nhiều SKU khác nhau bị gộp, `merge` có thể sai **ngay cả khi không có khóa null nào**.

## 11. Khóa ghép nhiều cột: chỉ một phần rỗng cũng cần điều tra

Có trường hợp `sku` không duy nhất toàn hệ thống; khóa đầy đủ là **`(supplier_id, sku)`**. Khi đó một dòng thiếu `supplier_id` nhưng có `sku = P001` **không chứng minh được** nó thuộc nhà cung cấp nào.

Pandas có thể ghép những hàng có **một hay nhiều thành phần khóa thiếu ở cùng vị trí** nếu các thành phần khác phù hợp. Để tránh ghép thiếu căn cứ, phải kiểm tra **mọi thành phần** khóa ở bảng trái và bảng lookup.

~~~python
# MẪU TỔNG QUÁT — không chạy với DataFrame ví dụ một khóa ở mục 5,
# vì hai bảng đó chưa có supplier_id.

keys = ["supplier_id", "sku_norm"]

# Giữ mọi dòng đơn; chỉ giữ bản ghi lookup có ĐỦ khóa.
valid_catalog = product_catalog.loc[
    product_catalog[keys].notna().all(axis=1)
].copy()

if valid_catalog.duplicated(keys).any():
    raise ValueError("Danh mục có khóa ghép hai cột bị trùng")

details = order_lines.merge(
    valid_catalog[keys + ["product_name", "category"]],
    on=keys,
    how="left",
    validate="many_to_one",
    indicator=True,
)

# Dòng đơn có thiếu bất kỳ phần khóa nào phải được ghi nhận riêng.
missing_any_key = details[keys].isna().any(axis=1)
~~~

Quy tắc trong bài là **không dùng hàng thiếu một phần khóa để khẳng định đã biết sản phẩm**. Nếu nghiệp vụ cho phép suy ra nhà cung cấp từ nguồn khác, việc suy ra phải có **dữ liệu bổ sung và logic được duyệt**, không phải ghép hai chỗ trống với nhau.

## 12. Trường hợp danh mục có nhiều phiên bản theo thời gian

Trong thực tế, một SKU có thể thay đổi nhóm, tên hoặc trạng thái theo ngày. Bảng danh mục kiểu **lịch sử hiệu lực** sẽ có nhiều dòng cho cùng SKU nhưng các khoảng thời gian khác nhau. Không thể chỉ `drop_duplicates("sku_norm")` để “sửa” trùng khóa.

Ví dụ một danh mục theo thời gian có:

| sku_norm | valid_from | valid_to | category |
| --- | --- | --- | --- |
| P001 | 2026-01-01 | 2026-09-01 | Quảng bá |
| P001 | 2026-09-01 | `NULL` (còn hiệu lực) | Dịch vụ |

Nếu cần phân loại theo **thời điểm bán**, khóa ghép gồm **SKU và điều kiện thời gian**:

`order_time >= valid_from AND (order_time < valid_to OR valid_to IS NULL)`.

Ở đây `valid_to IS NULL` có nghĩa **khoảng hiệu lực không có ngày kết thúc**, **không có nghĩa hai SKU null cần được ghép**. Hai loại “null” này mang **ý nghĩa nghiệp vụ khác nhau**.

Trước khi ghép theo thời gian, cần kiểm tra:

- Mỗi dòng đơn có SKU và thời điểm bán tin cậy.
- Các khoảng hiệu lực cho cùng SKU **không chồng lấn**.
- Một thời điểm bán khớp **tối đa một phiên bản danh mục**.
- SKU null ở bên đơn vẫn được gắn nhãn **MISSING_SKU**, không được ghép vào danh mục null chỉ vì thời gian trùng.
- Nếu báo cáo theo phân loại hiện tại thay vì lịch sử, dùng snapshot phù hợp và **ghi rõ quy ước**.

Đây là vấn đề **temporal join**; `merge` theo một khóa và `validate="many_to_one"` không giải quyết đầy đủ quan hệ SKU–thời điểm.

## 13. Đối soát sau ghép: cả số dòng lẫn ý nghĩa của từng dòng

Với dữ liệu minh họa, báo cáo kiểm soát nên có:

| Kiểm tra | Ghép pandas ngây thơ | pandas an toàn / SQL `ON =` | Kỳ vọng nghiệp vụ |
| --- | ---: | ---: | --- |
| Dòng đơn trước ghép | 7 | 7 | 7 |
| Dòng kết quả | 7 | 7 | Không được mất/nhân dòng |
| Tổng tiền toàn nguồn | 730.000 | 730.000 | Bảo toàn VND |
| Dòng được báo “khớp” | **6** | **3** | Chỉ SKU hợp lệ được ghép |
| Giá trị được báo “khớp” | **650.000** | **450.000** | Không gán thiếu mã vào nhóm |
| Dòng thiếu SKU | 3 nhưng dễ bị ẩn dưới `both` | **3**, tách riêng | Không suy ra sản phẩm |
| Dòng có SKU lạ | 1 | **1** | Đối chiếu mã P999 |

**Bộ kiểm tra kỹ thuật:** hàng trước/sau, khóa dòng đơn duy nhất, tổng tiền, trùng khóa danh mục, giá trị thiếu và ràng buộc cardinality.

**Bộ kiểm tra ngữ nghĩa:** bao nhiêu dòng `both` có SKU null? Có dòng null ở phía danh mục không? Có bản ghi khớp SKU nhưng `category` null? Có mã định dạng lạ? Các nhóm có phản ánh đúng quy tắc sản phẩm không?

Với cách ghép an toàn, có thể tổng hợp bằng pandas:

~~~python
reconciliation = (
    safe.groupby("match_status", as_index=False)
        .agg(
            line_count=("line_id", "size"),
            amount_vnd=("line_amount_vnd", "sum"),
        )
        .sort_values("match_status")
)
print(reconciliation.to_string(index=False))

assert int(reconciliation["line_count"].sum()) == len(order_lines)
assert int(reconciliation["amount_vnd"].sum()) == 730_000

# Bảng tổng hợp theo sản phẩm chỉ áp dụng với dòng khớp hợp lệ.
matched_categories = (
    safe.loc[safe["match_status"].eq("MATCHED")]
        .groupby("category", as_index=False)
        .agg(amount_vnd=("line_amount_vnd", "sum"))
)
assert int(matched_categories["amount_vnd"].sum()) == 450_000
~~~

Kết quả `reconciliation`:

| match_status | line_count | amount_vnd |
| --- | ---: | ---: |
| MATCHED | 3 | 450.000 |
| MISSING_SKU | 3 | 200.000 |
| UNKNOWN_SKU | 1 | 80.000 |
| **Tổng** | **7** | **730.000** |

**Độ phủ thật theo dòng** là `3/7 ≈ 42,86%`; **độ phủ thật theo giá trị dòng** là `450.000/730.000 ≈ 61,64%`. Phần **chưa phân loại có căn cứ** là `280.000/730.000 ≈ 38,36%`. Nếu dùng `naive`, báo cáo có thể đưa ra một tỷ lệ ghép “đẹp hơn” **6/7 ≈ 85,71%** nhưng đó không phải số đo đúng về chất lượng mã.

Không nên gọi toàn bộ `730.000 VND` là **doanh thu kế toán** nếu ví dụ chỉ mô tả giá trị dòng đơn. Muốn phân tích doanh thu phải có thêm trạng thái thanh toán, hoàn tiền, chiết khấu và quy tắc ghi nhận.

## 14. Quy trình xử lý lỗi thay vì sửa tay để có tỷ lệ khớp cao

Khi phát hiện hàng khóa null bị ghép trong pandas, hãy xử lý theo trình tự:

1. **Xác nhận phạm vi:** chỉ những dòng đơn đủ điều kiện, đúng kỳ, đúng snapshot danh mục.
2. **Ghi nhận hàng thiếu khóa:** đếm và lưu danh sách `line_id`, `sku_raw`, giá trị dòng; kiểm tra danh mục thiếu khóa riêng.
3. **Xác minh quy tắc mã:** chuẩn hóa theo định nghĩa đã được duyệt, giữ mã gốc và kiểm tra va chạm.
4. **Chốt điều kiện ghép:** trong ví dụ, không cho null trái ghép null phải; dùng danh mục lookup **không có null key**, hoặc tách tập hàng thiếu khóa khỏi tập cần ghép.
5. **Kiểm tra quan hệ:** uniqueness phía lookup và `validate="many_to_one"`; nếu có nhiều phiên bản theo thời gian, phải chuyển sang logic đúng với lịch sử.
6. **Đối soát số liệu:** số dòng, tiền, mã lạ, mã thiếu, nhóm sản phẩm và độ phủ có được công bố.
7. **Truy nguyên ngoại lệ:** mã đơn sai, pipeline mất SKU, danh mục chưa đồng bộ, SKU đã ngừng dùng hay khóa cần thêm thành phần?
8. **Báo cáo hạn chế:** giữ phần `MISSING_SKU` và `UNKNOWN_SKU` trong tổng giá trị nguồn; không tự gán category chỉ để khép kín báo cáo.

Mã null ở bên phải có thể là lỗi cần **chặn luồng nhập danh mục**, nhưng có những bối cảnh cho phép lưu bản ghi chưa hoàn thiện trong staging. Quyết định xử lý cần có **người sở hữu dữ liệu và quy tắc nghiệm thu**, không tự động xóa dòng nguồn.

## 15. Tình huống kinh doanh: báo cáo theo nhóm dịch vụ

Người quản lý hỏi: **“Bao nhiêu giá trị đơn hàng thuộc Quảng bá, Dịch vụ và Phân tích trong kỳ?”**

Một bản tóm tắt phù hợp với ví dụ:

> “Nguồn có **7 dòng đơn** với tổng giá trị **730.000 VND**. Sau khi ghép SKU theo quy tắc không khớp khóa thiếu, **3 dòng trị giá 450.000 VND** có thể gán nhóm danh mục: **300.000 VND Quảng bá** và **150.000 VND Dịch vụ**; chưa có dòng đơn thuộc **Phân tích** trong tập này. **Ba dòng thiếu SKU trị giá 200.000 VND** và **một dòng SKU P999 không có trong danh mục trị giá 80.000 VND** cần được giữ ở phần **chưa phân loại**. Không dùng dòng danh mục thiếu SKU để gán nhóm cho đơn hàng thiếu mã.”

Mẫu báo cáo này giúp người đọc hiểu:

- Giá trị **toàn nguồn** khác với giá trị **đã phân loại đáng tin**.
- Không có đơn cho `P003` trong tập minh họa **không** có nghĩa sản phẩm chưa từng được bán trong lịch sử.
- Ba dòng đơn thiếu khóa **không phải ba đơn riêng**: `L02` và `L01` cùng thuộc `O101`.
- Nếu muốn thống kê số **đơn có vấn đề**, phải chuyển từ grain dòng đơn sang grain đơn và dùng `nunique()` hoặc `groupby("order_id")` phù hợp.

Đối soát null khi ghép không tự trả lời câu hỏi tăng trưởng, hiệu quả chiến dịch hay nguyên nhân bán hàng. Nó giúp xây nền dữ liệu **đáng tin** trước khi thực hiện các phân tích và kiểm định sâu hơn.

## 16. Bài tập vận dụng

Sử dụng **đúng bộ dữ liệu minh họa** ở mục 4 và các quy tắc chuẩn hóa/khớp khóa đã nêu. Hãy làm bài trước khi xem gợi ý tự đối chiếu.

### Bài 1 — Dự đoán hành vi của hai hệ

Với ba dòng đơn có SKU thiếu (`L02, L04, L07`) và một dòng danh mục có SKU thiếu, hãy cho biết:

1. Số dòng đơn null được `pandas merge` ngây thơ báo `_merge == "both"`.
2. Số dòng null được `SQL LEFT JOIN ON o.sku_norm = p.sku_norm` coi là khớp.
3. Vì sao `validate="many_to_one"` có thể vẫn thành công trong trường hợp này?

### Bài 2 — Tính tác động lên số liệu

Với `line_amount_vnd` đã cho, tính **tổng tiền toàn nguồn**, **giá trị dòng SKU hợp lệ đã khớp**, **giá trị thiếu SKU**, **giá trị SKU không có trong danh mục**. Tỷ lệ ghép thật theo số dòng là bao nhiêu? Nếu tin vào `_merge == "both"` từ pandas ngây thơ, báo cáo đã ghi nhận thừa bao nhiêu tiền vào phần “khớp danh mục”?

### Bài 3 — Thêm một dòng khóa null ở danh mục

Giả sử bảng danh mục có **hai dòng thiếu SKU** nhưng các SKU hợp lệ vẫn duy nhất. Dự đoán số hàng của pandas `merge` nếu bỏ `validate`, tổng `line_amount_vnd` sau ghép, và điều gì xảy ra khi bật `validate="many_to_one"`. SQL `ON =` có nhân bản các dòng đơn null trong tình huống này không?

### Bài 4 — Phân biệt missing với chuỗi

Trong pandas, `pd.Series(["NULL", None, "   ", "P001"])` có bao nhiêu giá trị thiếu **trước** khi chuẩn hóa theo hàm của mục 5? Có bao nhiêu giá trị thiếu **sau** khi chuẩn hóa? Vì sao chuỗi `"NULL"` không tự trở thành thiếu?

### Bài 5 — Chọn khóa ghép và chính sách dữ liệu

Danh mục có SKU `"P001"` ở **hai nhà cung cấp**, đồng thời có một bản ghi SKU thiếu. Đề xuất:

1. Khóa ghép nào nên được cân nhắc?
2. Cần kiểm tra thiếu dữ liệu ở **những cột nào**?
3. Nên báo ngoại lệ nào tách biệt?
4. Vì sao không nên tự dùng `drop_duplicates("sku_norm")` để ép quan hệ nhiều-một?

### Bài 6 — Đánh giá một kết luận

Một báo cáo viết: “`pandas merge` đã ghép được **6/7 dòng**, vì vậy **85,71% dòng đơn có danh mục hợp lệ**”. Hãy chỉ ra thiếu sót của câu này và viết lại một đoạn 2–3 câu có tử số, mẫu số, giá trị ảnh hưởng và các giới hạn.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** (1) Ba dòng null phía đơn được pandas nối vào một dòng null của danh mục, nên cả `L02, L04, L07` có `_merge == "both"`. (2) SQL `ON =` **không ghép dòng null nào**. (3) Chỉ có **một** null key phía danh mục nên khóa bên phải vẫn duy nhất và `many_to_one` có thể PASS; đó không phải kiểm tra hợp lệ về ý nghĩa của khóa.

**Bài 2:** Tổng nguồn **730.000**, SKU khớp hợp lệ **450.000** (`L01 + L03 + L06`), thiếu SKU **200.000**, SKU lạ **80.000 VND**. Tỷ lệ ghép thật theo dòng **3/7 ≈ 42,86%**. `_merge == "both"` ngây thơ tính **650.000 VND**, tức ghi thừa **200.000 VND** vào phần khớp.

**Bài 3:** Ba null trái × hai null phải = **6 hàng** tại nhóm null thay vì 3; tổng kết quả **7 + 3 = 10 hàng**. Tổng tiền **730.000 + 200.000 = 930.000 VND** vì mỗi dòng thiếu SKU bị nhân đôi. `validate="many_to_one"` phát hiện khóa phải không duy nhất và gây lỗi. SQL `ON =` không ghép null–null nên vẫn giữ ba hàng đơn null một lần, nếu các khóa hợp lệ khác không trùng ở phía danh mục.

**Bài 4:** Trước chuẩn hóa, chỉ `None` là thiếu theo `isna()`: **1**. Sau chuẩn hóa, `None` và `"   "` thành missing: **2**. `"NULL"` vẫn là chuỗi thật vì hàm không có quy tắc đổi từ khóa đó thành `pd.NA`.

**Bài 5:** Nên cân nhắc khóa ghép **`(supplier_id, sku_norm)`** nếu mã chỉ duy nhất theo nhà cung cấp. Kiểm tra thiếu **cả `supplier_id` lẫn `sku_norm`** ở hai bảng; tách các loại lỗi **thiếu thành phần khóa**, **SKU có nhưng không tìm thấy cặp khóa**, **bản ghi danh mục thiếu mã**, **trùng khóa đầy đủ** và **thuộc tính danh mục thiếu**. `drop_duplicates` có thể chọn sai nhà cung cấp hoặc sai phiên bản lịch sử, làm hỏng nghĩa dữ liệu.

**Bài 6:** Câu báo cáo đã coi **ba lần ghép null–null** là ba lần tìm được SKU hợp lệ. Có thể viết: “Trong 7 dòng đơn trị giá 730.000 VND, **3 dòng trị giá 450.000 VND có SKU hợp lệ khớp danh mục** (42,86% dòng). **Ba dòng thiếu SKU trị giá 200.000 VND** và **một dòng SKU P999 chưa có trong danh mục trị giá 80.000 VND** được giữ ngoài phần phân loại; dòng danh mục thiếu SKU không được dùng để gán nhóm.”

</details>

## 17. Checklist dùng khi so sánh pandas và SQL

- [ ] Xác định đúng **grain** của từng bảng và mục tiêu ghép; không lấy việc cùng rỗng làm bằng chứng cùng thực thể.
- [ ] Kiểm tra `None`, `np.nan`, `pd.NA`, `NaT` và chuỗi rỗng theo **kiểu dữ liệu và quy tắc nguồn**.
- [ ] Giữ khóa gốc, chuẩn hóa khóa trong cột riêng, kiểm tra va chạm và phân biệt chữ hoa/thường theo nghiệp vụ.
- [ ] Ghi rõ SQL dùng **`ON =`** hay điều kiện **null-safe equality**; không mặc định mọi SQL JOIN đều xử lý null giống nhau.
- [ ] Biết rằng **pandas `merge` có thể ghép null–null**; không dùng `_merge == "both"` làm kết luận đủ điều kiện khi khóa thiếu.
- [ ] Kiểm tra **khóa null ở bảng danh mục** trước khi lookup; nếu mục tiêu là không ghép null, chỉ dùng các khóa danh mục **không null**.
- [ ] Vẫn giữ các dòng trái có khóa thiếu và phân loại **MISSING_SKU** riêng với **UNKNOWN_SKU**.
- [ ] Dùng `validate="many_to_one"` kiểm tra uniqueness, nhưng nhớ rằng **một** null bên phải vẫn có thể PASS.
- [ ] Đối soát **số dòng, số khóa duy nhất, tổng tiền và số hàng null bị ghép**; không chỉ so sánh tổng sau JOIN.
- [ ] Với khóa nhiều cột, kiểm tra **bất kỳ thành phần khóa nào bị thiếu**; không tự gán nhà cung cấp hay SKU.
- [ ] Với danh mục có lịch sử, xét **hiệu lực theo thời gian** thay vì xóa các dòng trùng SKU.
- [ ] Công bố **giá trị toàn nguồn, phần đã phân loại và phần ngoại lệ**; không âm thầm loại hoặc gán nhãn giả cho dữ liệu chưa biết.

## 18. Ghi nhớ

**Khác biệt cốt lõi** của bài là:

- **SQL `LEFT JOIN ... ON a.key = b.key`:** hai khóa `NULL` **không được coi là khớp** theo phép bằng thông thường.
- **pandas `DataFrame.merge()`:** các hàng có khóa thiếu ở cả hai phía **có thể được ghép**, thậm chí tạo nhân bản hàng nếu có nhiều khóa thiếu.
- **`validate="many_to_one"`:** kiểm tra cardinality, **không tự xác nhận ý nghĩa của null key**.
- **Cách ghép đáng tin theo mục tiêu bài:** **ghi nhận và loại khóa null khỏi danh mục lookup**, giữ dòng đơn bên trái, `LEFT MERGE` với `indicator` và `validate`, phân loại ngoại lệ, rồi đối soát cả số dòng và giá trị.

Với bộ dữ liệu minh họa, **7 dòng / 730.000 VND** phải được bảo toàn; chỉ **3 dòng / 450.000 VND** được xem là ghép danh mục có căn cứ. Ba dòng thiếu SKU và một dòng SKU lạ phải được giữ lại để điều tra. Sự cẩn trọng này giúp các bảng phân khúc, kiểm định và dự báo về sau trong **DATA_ANALYTICS** phản ánh thực tế kinh doanh, thay vì phản ánh một khác biệt kỹ thuật chưa được kiểm soát giữa pandas và SQL.
