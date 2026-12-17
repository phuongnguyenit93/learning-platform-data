# Lọc bằng biểu thức boolean và cập nhật an toàn với loc

## Mục tiêu học tập

Trong **NumPy và pandas nâng cao**, lọc bản ghi theo nhiều điều kiện và cập nhật một số dòng thường chỉ cần vài dòng mã. Tuy nhiên, kết quả có thể sai âm thầm nếu dùng toán tử logic không đúng, quên dấu ngoặc, coi giá trị thiếu là `False`, hoặc cập nhật qua một DataFrame trung gian thay vì tập dữ liệu gốc.

Sau bài học, bạn có thể:

1. Tạo **boolean mask** từ phép so sánh trên các cột pandas; kết hợp các điều kiện bằng `&`, `|` và `~` đúng cú pháp.
2. Lọc theo nhiều giá trị với `isin`, theo khoảng với `between`, theo dữ liệu chuỗi với `str.contains` và kiểm tra thiếu dữ liệu với `isna`.
3. Phân biệt kiểu `bool` với kiểu boolean có thể thiếu (`BooleanDtype`, `pd.NA`), chọn rõ chính sách đối với giá trị chưa biết.
4. Dùng `DataFrame.loc[điều_kiện, cột]` để **cập nhật đúng các dòng cần sửa**, tránh thao tác gán chuỗi (`chained assignment`).
5. Nhận diện rủi ro **căn chỉnh theo nhãn chỉ mục**, phân biệt `loc` và `iloc`, xác minh số dòng bị sửa và giá trị trước/sau.
6. Áp dụng quy trình lọc và cập nhật có kiểm chứng vào bài toán phân tích dữ liệu kinh doanh.

Đây là kỹ năng thực hành quan trọng của **DATA_ANALYTICS**: dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo trên một tập dữ liệu được định nghĩa đúng. **Một bộ lọc sai sẽ làm thay đổi mẫu số, nhóm đối tượng hoặc dữ liệu đầu vào**, khiến khuyến nghị kinh doanh không còn đáng tin.

## 1. Boolean mask là gì?

**Boolean mask** là một chuỗi giá trị logic, thường có một giá trị cho mỗi dòng dữ liệu:

- `True`: dòng thỏa điều kiện.
- `False`: dòng không thỏa điều kiện.
- `pd.NA`: kết quả **chưa biết**, nếu dùng kiểu dữ liệu có hỗ trợ giá trị thiếu.

Ví dụ, với bảng đơn thuê, điều kiện `df["status"] == "completed"` tạo một Series cho biết từng dòng có trạng thái hoàn tất hay không. Ta có thể dùng Series đó để **chọn dòng** hoặc **cập nhật cột cho đúng dòng**.

Trước hết cần nhớ hai nguyên tắc:

1. **Mask phải đúng đối tượng và đúng chỉ mục** của bảng được lọc. Một Series boolean không chỉ là danh sách `True/False`; nó còn mang **index**.
2. **Định nghĩa điều kiện phải gắn với câu hỏi kinh doanh**. Lọc đơn hoàn tất có giá trị cao khác với lọc mọi đơn có giá trị cao; không thể thay nhau khi tính KPI.

## 2. Bộ dữ liệu thực hành xuyên suốt

Giả sử một nền tảng cho thuê cần chọn các đơn đủ điều kiện để **ưu tiên kiểm tra thủ công**. Quy tắc minh họa:

> Chọn những đơn có `status = "completed"`, giá trị **từ 900.000 VND trở lên**, thời gian hoàn tất **không quá 7 ngày** và cờ rủi ro đã được xác nhận là **`False`**. Nếu cờ rủi ro chưa có giá trị, **không tự coi là an toàn**.

Đây là **quy tắc giả định phục vụ học tập**, không phải quy định rủi ro hoặc vận hành thực tế.

| booking_id | city | status | amount_vnd | days_to_complete | fraud_flag | channel |
|---|---|---|---:|---:|---|---|
| B01 | Hà Nội | completed | 1.200.000 | 3 | False | organic |
| B02 | TP.HCM | cancelled | 500.000 | thiếu | False | paid |
| B03 | Hà Nội | completed | 800.000 | 1 | False | paid |
| B04 | Đà Nẵng | pending | 250.000 | thiếu | True | organic |
| B05 | TP.HCM | completed | 2.000.000 | 8 | False | organic |
| B06 | Hà Nội | refunded | 350.000 | 4 | False | paid |
| B07 | TP.HCM | completed | 950.000 | 6 | False | paid |
| B08 | Đà Nẵng | completed | 700.000 | 7 | **thiếu** | organic |

Ở đây, mỗi dòng đại diện cho **một đơn `booking_id` duy nhất**. `days_to_complete` là thời gian từ lúc bắt đầu đến khi hoàn tất theo định nghĩa giả định của dữ liệu; với đơn chưa hoàn tất, trường này có thể thiếu. Cờ `fraud_flag` có ba tình trạng được phép trong mô hình: `True`, `False` và **chưa biết**.

### 2.1. Khởi tạo dữ liệu bằng pandas

Đoạn mã sau tự chứa và có thể dùng làm nền cho mọi ví dụ ở các mục tiếp theo:

```python
import pandas as pd

df = pd.DataFrame({
    "booking_id": [
        "B01", "B02", "B03", "B04",
        "B05", "B06", "B07", "B08"
    ],
    "city": [
        "Hà Nội", "TP.HCM", "Hà Nội", "Đà Nẵng",
        "TP.HCM", "Hà Nội", "TP.HCM", "Đà Nẵng"
    ],
    "status": [
        "completed", "cancelled", "completed", "pending",
        "completed", "refunded", "completed", "completed"
    ],
    "amount_vnd": [
        1_200_000, 500_000, 800_000, 250_000,
        2_000_000, 350_000, 950_000, 700_000
    ],
    "days_to_complete": [3, None, 1, None, 8, 4, 6, 7],
    "fraud_flag": [
        False, False, False, True,
        False, False, False, pd.NA
    ],
    "channel": [
        "organic", "paid", "paid", "organic",
        "organic", "paid", "paid", "organic"
    ],
    "coupon_code": [
        None, "NEW10", None, "WELCOME",
        "NEW10", None, "VIP", None
    ],
})

# Chọn dtype rõ ràng để kiểm soát giá trị thiếu.
df["status"] = df["status"].astype("string")
df["days_to_complete"] = df["days_to_complete"].astype("Int64")
df["fraud_flag"] = df["fraud_flag"].astype("boolean")
df["coupon_code"] = df["coupon_code"].astype("string")

assert df["booking_id"].is_unique
assert len(df) == 8
print(df.dtypes)
```

**Điểm kỹ thuật:** `Int64` (chữ `I` viết hoa) là kiểu số nguyên nullable của pandas, cho phép `pd.NA`. Kiểu `boolean` cũng là kiểu có thể thiếu. Không nên ép cờ rủi ro có `pd.NA` thành `bool` thường rồi tự suy diễn rằng mọi bản ghi đều có cờ hợp lệ.

Các ví dụ bên dưới giả định biến `df` và các kiểu dữ liệu trên đã được tạo **nguyên vẹn**. Để chạy độc lập một ví dụ, hãy chạy lại khối khởi tạo này trước.

## 3. Tạo mask từ phép so sánh

### 3.1. So sánh cột với một giá trị

```python
completed = df["status"] == "completed"
high_value = df["amount_vnd"] >= 900_000

print(completed)
print(df.loc[completed, ["booking_id", "status", "amount_vnd"]])
```

Kết quả lọc `completed` gồm **B01, B03, B05, B07, B08**. Trong khi đó, `high_value` gồm **B01, B05, B07**. Hai tập khác nhau vì một điều kiện đo **trạng thái**, điều kiện kia đo **giá trị**.

Các phép so sánh thường gặp:

| Toán tử / phương thức | Ý nghĩa | Ví dụ |
|---|---|---|
| `==` / `eq` | Bằng | `df["status"].eq("completed")` |
| `!=` / `ne` | Khác | `df["city"].ne("Hà Nội")` |
| `>` / `gt` | Lớn hơn | `df["amount_vnd"].gt(900_000)` |
| `>=` / `ge` | Lớn hơn hoặc bằng | `df["amount_vnd"].ge(900_000)` |
| `<` / `lt` | Nhỏ hơn | `df["days_to_complete"].lt(7)` |
| `<=` / `le` | Nhỏ hơn hoặc bằng | `df["days_to_complete"].le(7)` |

Trong bài toán này **900.000 được tính là đủ điều kiện** (dùng `>=`, không dùng `>`), và **7 ngày vẫn nằm trong phạm vi** (dùng `<=`). Những dấu bằng nhỏ như vậy có thể làm thay đổi thành viên của phân khúc, vì thế phải theo đúng định nghĩa nghiệp vụ.

### 3.2. Các toán tử kết hợp: `&`, `|` và `~`

Pandas dùng phép toán **trên từng phần tử** của Series:

- `a & b`: cả hai điều kiện cùng đúng (**AND**).
- `a | b`: ít nhất một điều kiện đúng (**OR**).
- `~a`: phủ định một điều kiện boolean (**NOT**).

**Đặt từng phép so sánh trong dấu ngoặc** trước khi kết hợp:

```python
mask = (
    (df["status"] == "completed")
    & (df["amount_vnd"] >= 900_000)
)

print(df.loc[mask, ["booking_id", "amount_vnd"]])
```

Kết quả là **B01, B05, B07**. Đây chưa phải tập được ưu tiên kiểm tra vì chưa xét số ngày và cờ rủi ro.

Với OR:

```python
in_two_cities = (
    (df["city"] == "Hà Nội")
    | (df["city"] == "TP.HCM")
)
city_completed = (
    (df["status"] == "completed")
    & in_two_cities
)

print(df.loc[city_completed, "booking_id"].tolist())
# ['B01', 'B03', 'B05', 'B07']
```

Với NOT:

```python
not_completed = ~(df["status"] == "completed")
print(df.loc[not_completed, "booking_id"].tolist())
# ['B02', 'B04', 'B06']
```

**Không dùng** `and`, `or`, `not` trực tiếp để kết hợp Series:

```python
# Sai: Python muốn ép cả Series thành một giá trị True/False.
# df["status"].eq("completed") and df["amount_vnd"].ge(900_000)

# Đúng: thực hiện phép AND theo từng dòng.
mask = (
    df["status"].eq("completed")
    & df["amount_vnd"].ge(900_000)
)
```

Phép `and` yêu cầu một **giá trị chân lý duy nhất**, trong khi Series có nhiều giá trị, dẫn tới lỗi về tính mơ hồ của Series. `&`, `|` và `~` là các toán tử được nạp chồng phù hợp cho **mask boolean**.

### 3.3. Vì sao dấu ngoặc bắt buộc?

Ưu tiên phép toán trong Python không giống cách đọc một câu tiếng Việt. Viết như sau dễ gây lỗi hoặc đánh giá khác ý định:

```python
# Không viết:
# df["status"] == "completed" & df["amount_vnd"] >= 900_000

# Nên viết:
mask = (
    (df["status"] == "completed")
    & (df["amount_vnd"] >= 900_000)
)
```

Không dùng kiểu so sánh nối chuỗi dành cho giá trị đơn lẻ như `900_000 <= df["amount_vnd"] <= 2_000_000`. Muốn so sánh theo từng dòng, hãy viết hai điều kiện với `&` hoặc dùng `between`.

## 4. Bộ lọc nâng cao: danh sách, khoảng, chuỗi và thiếu dữ liệu

### 4.1. `isin` — thuộc một tập giá trị

```python
in_hanoi_or_hcm = df["city"].isin(["Hà Nội", "TP.HCM"])
print(df.loc[in_hanoi_or_hcm, "booking_id"].tolist())
# ['B01', 'B02', 'B03', 'B05', 'B06', 'B07']

eligible_cities_and_completed = (
    in_hanoi_or_hcm
    & df["status"].eq("completed")
)
print(df.loc[eligible_cities_and_completed, "booking_id"].tolist())
# ['B01', 'B03', 'B05', 'B07']
```

`isin` thường dễ đọc và bảo trì hơn một chuỗi dài các điều kiện `(city == x) | (city == y) | ...`. Khi danh sách thành phố/kênh thay đổi, nên đặt nó ở một biến cấu hình được kiểm soát.

### 4.2. `between` — kiểm tra một khoảng

```python
within_seven_days = df["days_to_complete"].between(
    0, 7, inclusive="both"
)
print(df.loc[within_seven_days.fillna(False), "booking_id"].tolist())
# ['B01', 'B03', 'B06', 'B07', 'B08']
```

`inclusive="both"` nghĩa là **bao gồm cả 0 và 7**. Nếu mục tiêu là “ít hơn 7 ngày” thì phải đổi điều kiện. Với cột nullable, cần có chính sách rõ cho các dòng thiếu `days_to_complete`.

### 4.3. `str.contains` — lọc theo chuỗi

```python
uses_new_coupon = df["coupon_code"].str.contains(
    "NEW",
    case=False,
    regex=False,
    na=False
)
print(df.loc[uses_new_coupon, "booking_id"].tolist())
# ['B02', 'B05']
```

`regex=False` yêu cầu tìm chuỗi ký tự **nguyên văn**, tránh việc một ký tự như dấu chấm được hiểu thành biểu thức chính quy. `na=False` xác định **không chọn** những dòng có mã coupon thiếu; nó **không làm dữ liệu gốc hết thiếu**. Nếu muốn nhận diện các mã không có thông tin, dùng `isna`.

### 4.4. `isna` và `notna` — xử lý thiếu dữ liệu

```python
unknown_risk = df["fraud_flag"].isna()
missing_duration = df["days_to_complete"].isna()

print(df.loc[unknown_risk, "booking_id"].tolist())
# ['B08']
print(df.loc[missing_duration, "booking_id"].tolist())
# ['B02', 'B04']
```

**`pd.NA` không có nghĩa là `False`.** Ở B08, hệ thống chưa biết cờ rủi ro, không thể kết luận đơn “không có rủi ro” chỉ vì cột không phải `True`.

## 5. Boolean nullable: `True`, `False` và “chưa biết”

Pandas có kiểu `BooleanDtype` biểu diễn cả ba trạng thái. Trong nhiều phép toán, nó dùng logic ba giá trị (Kleene). Ví dụ:

| Biểu thức | Kết quả |
|---|---|
| `True & pd.NA` | `pd.NA` |
| `False & pd.NA` | `False` |
| `True | pd.NA` | `True` |
| `False | pd.NA` | `pd.NA` |
| `~pd.NA` | `pd.NA` |

Có thể xem trực tiếp:

```python
s = pd.Series([True, False, pd.NA], dtype="boolean")
print(s & True)   # True, False, <NA>
print(s | True)   # True, True, True
print(~s)         # False, True, <NA>
```

Khi dùng một **boolean mask có `pd.NA` để lập chỉ mục**, pandas thường coi vị trí `NA` là **không được chọn**. Tuy nhiên, không nên dựa vào hành vi đó như một **quy tắc kinh doanh ngầm định**. Hãy làm rõ cách xử lý giá trị chưa biết **trước khi lọc hoặc cập nhật**.

Ba chính sách khác nhau tùy bài toán:

1. **Loại khỏi nhóm được xác nhận an toàn:** `mask.fillna(False)`, đồng thời báo số bản ghi bị loại do thiếu dữ liệu.
2. **Tách thành luồng kiểm tra dữ liệu:** dùng `df["fraud_flag"].isna()` để gán nhãn `missing_risk_signal`.
3. **Tạm dừng phân tích/chờ bổ sung dữ liệu:** phù hợp nếu thiếu cờ rủi ro làm thay đổi quyết định quan trọng.

Không viết `df["fraud_flag"] != True` rồi ngầm coi đó là “đã xác nhận False”: với kiểu boolean nullable, kết quả ở `pd.NA` vẫn chưa biết.

## 6. Tạo mask đầy đủ cho quy tắc kinh doanh

Ta cần cả **bốn** điều kiện từ mục 2. Nên đặt tên từng mask để dễ kiểm tra và giải thích:

```python
m_completed = df["status"].eq("completed")
m_high_value = df["amount_vnd"].ge(900_000)

# Chưa có thời gian hoàn tất thì không đủ điều kiện.
m_timely = df["days_to_complete"].le(7).fillna(False)

# Chỉ chọn khi fraud_flag được xác nhận bằng False.
# Giá trị NA bị loại khỏi nhóm ưu tiên, không bị biến thành
# "không có rủi ro" trong dữ liệu gốc.
m_confirmed_not_flagged = (
    df["fraud_flag"].eq(False).fillna(False)
)

m_priority = (
    m_completed
    & m_high_value
    & m_timely
    & m_confirmed_not_flagged
)

cols = [
    "booking_id", "status", "amount_vnd",
    "days_to_complete", "fraud_flag"
]
selected = df.loc[m_priority, cols]
print(selected)

assert df.loc[m_priority, "booking_id"].tolist() == ["B01", "B07"]
assert int(m_priority.sum()) == 2
assert int(df.loc[m_priority, "amount_vnd"].sum()) == 2_150_000
```

Kết quả đúng:

| booking_id | amount_vnd | days_to_complete | fraud_flag |
|---|---:|---:|---|
| **B01** | 1.200.000 | 3 | False |
| **B07** | 950.000 | 6 | False |

Các dòng đáng chú ý:

- **B05** hoàn tất và giá trị lớn nhưng `days_to_complete = 8`, vượt ngưỡng 7.
- **B03** hoàn tất nhanh nhưng giá trị 800.000, dưới ngưỡng 900.000.
- **B08** hoàn tất, nhưng giá trị 700.000 **và** cờ rủi ro thiếu; không được âm thầm đánh dấu an toàn.
- **B02** có mã coupon `NEW10` nhưng trạng thái `cancelled`; mã coupon không liên quan đến điều kiện ưu tiên này.

**Kiểm tra mẫu số:** Có 8 đơn trong bảng, 5 đơn `completed`, nhưng chỉ 2 đơn thỏa cả bốn điều kiện. Tỷ lệ `2/8 = 25%` chỉ diễn tả **tỷ trọng đơn được ưu tiên trong bộ dữ liệu giả định**, không phải tỷ lệ chuyển đổi, tỷ lệ gian lận hoặc một KPI chung của doanh nghiệp.

### 6.1. Kiểm tra từng bước để tìm điều kiện làm giảm số dòng

```python
checks = pd.Series({
    "Tổng dòng": len(df),
    "Đã hoàn tất": int(m_completed.sum()),
    "Hoàn tất và giá trị cao": int(
        (m_completed & m_high_value).sum()
    ),
    "Cộng điều kiện không quá 7 ngày": int(
        (m_completed & m_high_value & m_timely).sum()
    ),
    "Cộng cờ rủi ro được xác nhận False": int(
        m_priority.sum()
    ),
    "Thiếu cờ rủi ro (toàn bảng)": int(
        df["fraud_flag"].isna().sum()
    )
})
print(checks)
```

Kỳ vọng lần lượt là **8, 5, 3, 2, 2, 1**. Ghi số dòng bị loại theo từng điều kiện giúp người đánh giá xem bộ lọc có quá chặt hoặc thiếu dữ liệu quan trọng không.

## 7. `loc`: chọn dòng và cập nhật đúng cột

`DataFrame.loc` là bộ chọn dựa trên **nhãn (label)**:

```python
df.loc[row_selector, column_selector]
```

`row_selector` có thể là một nhãn, danh sách nhãn, lát cắt nhãn hoặc boolean mask; `column_selector` là tên cột hoặc danh sách cột.

### 7.1. Chọn dòng bằng mask và chọn cột bằng tên

```python
view = df.loc[
    m_priority,
    ["booking_id", "city", "amount_vnd"]
]
print(view)
```

Đây là **lựa chọn để đọc**. Nếu muốn có một bảng độc lập để sửa cho mục đích khác, tạo bản sao rõ ràng:

```python
priority_subset = df.loc[m_priority, :].copy()
priority_subset["note"] = "Bảng làm việc riêng"

# Việc cập nhật priority_subset không được dùng để
# giả định rằng df gốc đã thay đổi.
```

Nếu muốn thay đổi `df` gốc, hãy dùng **một lệnh `.loc` trực tiếp trên `df`**, không sửa bảng trung gian rồi mong kết quả tự quay về bảng nguồn.

### 7.2. Cập nhật một cột cho những dòng thỏa điều kiện

Giả sử cần thêm nhãn xử lý. Không sửa `status` hay `amount_vnd` nguồn; chỉ thêm **cột kết quả phân tích**:

```python
# Trạng thái xử lý mới, mặc định cho mọi dòng.
df["review_status"] = "standard"

# Chỉ những dòng thỏa m_priority nhận nhãn ưu tiên.
df.loc[m_priority, "review_status"] = "manual_review"

print(df[["booking_id", "review_status"]])
```

Kết quả: **B01 và B07** có `review_status = "manual_review"`, sáu đơn còn lại giữ `"standard"`.

```python
assert df.loc[m_priority, "review_status"].eq("manual_review").all()
assert df.loc[~m_priority, "review_status"].eq("standard").all()
assert df["review_status"].eq("manual_review").sum() == 2
```

**Ý nghĩa cú pháp:** `df.loc[m_priority, "review_status"] = ...` gửi một thao tác gán vào **bảng đích** với hàng và cột được xác định cùng lúc. Đây là lựa chọn chuẩn khi muốn cập nhật một phần DataFrame.

### 7.3. Gán từ một cột khác ở đúng những dòng được chọn

`.loc` cũng có thể nhận một Series ở vế phải, ví dụ tính điểm ưu tiên:

```python
df["priority_points"] = 0

df.loc[m_priority, "priority_points"] = (
    df.loc[m_priority, "priority_points"] + 10
)

assert df.loc[m_priority, "priority_points"].tolist() == [10, 10]
assert df.loc[~m_priority, "priority_points"].eq(0).all()
```

Ở phép gán bằng Series, pandas có thể **căn chỉnh theo index**. Đây là lợi thế khi index khớp nhưng cũng là rủi ro nếu Series bên phải được tạo từ bảng khác, bị thay index hoặc có nhãn trùng. Cần hiểu index trước khi coi hai Series cùng số dòng là cùng đối tượng.

Đặc biệt, không nên chạy lại nguyên một bước cộng điểm nhiều lần mà không có chủ ý: `priority_points += 10` có thể tích lũy điểm sau mỗi lượt chạy. Nếu quy tắc yêu cầu đầu ra xác định, hãy **khởi tạo lại từ dữ liệu gốc** hoặc gán kết quả theo một công thức idempotent đã thống nhất.

### 7.4. Gán nhãn có ưu tiên khi nhiều điều kiện chồng lấn

Ta có thể thêm một cột định tuyến độc lập:

```python
df["routing"] = "standard"

# Trường thiếu dữ liệu phải được theo dõi riêng.
df.loc[df["fraud_flag"].isna(), "routing"] = "check_missing_flag"

# Cờ được xác nhận True ưu tiên xử lý rủi ro.
df.loc[
    df["fraud_flag"].eq(True).fillna(False),
    "routing"
] = "risk_review"

# Quy tắc ưu tiên cho đơn đủ điều kiện.
df.loc[m_priority, "routing"] = "priority_review"

print(df.loc[
    df["routing"] != "standard",
    ["booking_id", "routing"]
])
```

Kỳ vọng: **B01 và B07** `priority_review`, **B04** `risk_review`, **B08** `check_missing_flag`. Ở bộ dữ liệu này các nhóm không chồng lên nhau; nhưng nếu điều kiện chồng lấn, **lệnh gán chạy sau sẽ ghi đè lệnh trước**. Trong dự án thật phải chốt thứ tự ưu tiên theo nghiệp vụ, hoặc thiết kế nhóm loại trừ nhau và kiểm thử giao nhau.

### 7.5. Chọn theo nhãn không phải theo vị trí

Với `RangeIndex` mặc định 0–7:

```python
# .loc: cận cuối của lát cắt NHÃN là inclusive.
print(df.loc[0:2, ["booking_id"]])
# B01, B02, B03 (3 dòng có nhãn 0, 1, 2)

# .iloc: dùng vị trí; cận cuối là exclusive.
print(df.iloc[0:2, [0]])
# B01, B02 (2 dòng ở vị trí 0 và 1)
```

Sau khi đặt ID đơn làm index, `.loc` sử dụng **nhãn ID**:

```python
by_id = df.set_index("booking_id", verify_integrity=True).copy()
print(by_id.loc["B01", ["status", "amount_vnd"]])

# Tác động đúng một đơn, trên DataFrame by_id.
by_id.loc["B07", "review_status"] = "manual_review"
```

Lệnh trên thay đổi `by_id`, **không phải `df`**, vì đã dùng `.copy()`. `.iloc` vẫn chọn theo vị trí số nguyên, ngay cả khi index của `by_id` là chuỗi ID.

## 8. Vì sao không được gán qua hai bước chọn liên tiếp?

Một lỗi điển hình:

```python
# Không dùng để cập nhật DataFrame gốc:
# df[df["amount_vnd"] >= 900_000]["review_status"] = "manual_review"

# Cũng không dùng:
# df.loc[m_priority]["review_status"] = "manual_review"
```

Đây là **chained assignment**: biểu thức đầu tiên lấy ra một đối tượng trung gian, biểu thức thứ hai gán vào đối tượng đó. Tùy cách sao chép và cơ chế **Copy-on-Write** của phiên bản pandas, thay đổi có thể không đến DataFrame gốc hoặc phát cảnh báo/lỗi. Không dựa vào việc “một lần chạy thấy có thay đổi” để coi cú pháp này an toàn.

Thay bằng:

```python
df.loc[m_priority, "review_status"] = "manual_review"
```

### 8.1. Hai nhu cầu khác nhau cần hai cách làm khác nhau

| Bạn muốn làm gì? | Cách thực hiện | Điều cần nhớ |
|---|---|---|
| **Sửa một phần `df` gốc** | `df.loc[mask, "col"] = value` | Chọn dòng và cột **trong cùng một phép gán**. |
| **Tạo bảng con độc lập để biến đổi** | `subset = df.loc[mask].copy()` rồi sửa `subset` | Thay đổi bảng con **không tự cập nhật** bảng gốc. |
| **Chỉ đọc/hiển thị một số dòng** | `df.loc[mask, ["col1", "col2"]]` | Không suy luận rằng kết quả đọc là view có thể dùng để sửa bảng gốc. |
| **Sửa một bản ghi theo khóa** | `df.loc[df["booking_id"].eq("B01"), "col"] = value` | Xác minh khóa là duy nhất hoặc việc sửa nhiều dòng là có chủ ý. |

Khi sử dụng pandas phiên bản mới có Copy-on-Write, gán chuỗi càng không phải cách hợp lệ để sửa bảng gốc. Tuy nhiên, **`.loc` trực tiếp vẫn là cách rõ ràng và bền vững** ở nhiều phiên bản.

### 8.2. Không sửa giá trị nghiệp vụ gốc nếu mục tiêu chỉ là gán nhãn

Giả sử chỉ muốn ưu tiên xem lại một đơn giá trị cao, việc sửa trực tiếp `amount_vnd` hoặc `status` để đáp ứng điều kiện lọc sẽ làm hỏng dữ liệu nguồn và KPI. Nên giữ:

- Cột gốc: `status`, `amount_vnd`, `fraud_flag`.
- Cột suy ra: `review_status`, `routing`, `priority_points`.
- Thông tin truy vết: quy tắc chọn, phiên bản mã, ngày xử lý, số dòng trước/sau.

Nếu nhiệm vụ thật sự là **sửa dữ liệu nguồn sai**, cần bằng chứng, định nghĩa giá trị đúng, nhật ký thay đổi và đối soát; không dùng thao tác `loc` như một lý do để xóa dấu vết dữ liệu.

## 9. Index alignment: mặt thuận tiện và mặt nguy hiểm

Một Series pandas mang cả **giá trị** và **nhãn index**. Khi dùng Series boolean trong `.loc`, pandas có thể **căn chỉnh theo nhãn** của DataFrame đích. Một mảng NumPy boolean thông thường chỉ mang **vị trí**, không có nhãn để căn chỉnh.

### 9.1. Vì sao mask từ bảng xáo trộn vẫn có thể đúng?

```python
shuffled = df.sample(frac=1, random_state=11)
mask_from_shuffled = shuffled["status"].eq("completed")

# Hai bảng giữ cùng nhãn index (chỉ khác thứ tự).
assert set(shuffled.index) == set(df.index)
assert df.index.is_unique

expected_ids = set(
    df.loc[df["status"].eq("completed"), "booking_id"]
)
actual_ids = set(
    df.loc[mask_from_shuffled, "booking_id"]
)
assert actual_ids == expected_ids
```

Với **index duy nhất và đủ nhãn**, Series mask được căn chỉnh theo nhãn, không nhất thiết phải cùng thứ tự dòng. Nhưng điều này **không có nghĩa một mask từ bất kỳ bảng nào cũng dùng được**:

- Nếu mask thiếu nhãn của các dòng đích, pandas có thể báo lỗi không căn chỉnh được.
- Nếu index bị trùng, kết quả có thể mơ hồ hoặc gây lỗi.
- Nếu index đã bị đặt lại (`reset_index`) hay tái sử dụng cho tập dữ liệu khác, nhãn giống nhau **không bảo đảm cùng thực thể nghiệp vụ**.
- Nếu chuyển mask thành mảng NumPy bằng `to_numpy()` rồi dùng với bảng khác thứ tự, boolean sẽ được áp theo **vị trí** và có thể chọn sai dòng.

### 9.2. Quy tắc kiểm tra trước phép gán quan trọng

```python
assert df.index.is_unique
assert m_priority.index.equals(df.index)
assert len(m_priority) == len(df)

target_ids = df.loc[m_priority, "booking_id"].tolist()
assert target_ids == ["B01", "B07"]
```

Nếu mask được tạo sau một bước lọc, JOIN, sắp xếp lại hoặc `reset_index`, tốt nhất **tạo lại mask trên chính DataFrame đích**, hoặc ánh xạ theo **khóa nghiệp vụ ổn định**:

```python
selected_ids = ["B01", "B07"]
mask_by_id = df["booking_id"].isin(selected_ids)

assert df.loc[mask_by_id, "booking_id"].tolist() == selected_ids
```

**Lưu ý:** Việc một tập khóa có thể xuất hiện nhiều lần sau JOIN là vấn đề grain. Nếu `booking_id` không duy nhất, một phép gán theo ID có thể sửa **nhiều dòng**. Phải xác định điều đó có đúng ý định hay không trước khi cập nhật.

## 10. Lọc theo ngày bằng mask: thống nhất múi giờ và khoảng thời gian

Khi lọc dữ liệu giao dịch theo một kỳ, ngoài điều kiện boolean còn cần xác định **cột thời gian nào** và **múi giờ nghiệp vụ**. Ví dụ độc lập sau có ba sự kiện, `occurred_at` được parse thành timestamp có múi giờ UTC:

```python
events = pd.DataFrame({
    "event_id": ["E1", "E2", "E3"],
    "occurred_at": pd.to_datetime([
        "2026-11-30T16:59:00Z",
        "2026-11-30T17:02:00Z",
        "2026-12-01T05:00:00Z",
    ], utc=True)
})

# Biên tháng theo múi giờ nghiệp vụ, chuyển thành UTC để so instant.
start = pd.Timestamp(
    "2026-11-01", tz="Asia/Ho_Chi_Minh"
).tz_convert("UTC")
end = pd.Timestamp(
    "2026-12-01", tz="Asia/Ho_Chi_Minh"
).tz_convert("UTC")

november_events = (
    events["occurred_at"].ge(start)
    & events["occurred_at"].lt(end)
)
print(events.loc[november_events, "event_id"].tolist())
# ['E1']
```

E1 xảy ra lúc **23:59 ngày 30/11** theo giờ Việt Nam, còn E2 xảy ra lúc **00:02 ngày 01/12**. Nếu lấy ngày UTC trực tiếp, cả hai đều trông như ngày 30/11. Lọc theo khoảng **nửa mở `[start, end)`** giúp tránh đếm lặp ở biên kỳ và không bỏ sót phần thập phân giây.

Nếu câu hỏi yêu cầu **sự kiện xảy ra trong tháng**, hãy dùng event time như `occurred_at`. Nếu chỉ cần biết **kho nhận bao nhiêu dòng trong tháng**, đó là câu hỏi khác và có thể dùng `ingested_at`.

## 11. Kiểm chứng thay đổi: đếm, so sánh và kiểm tra nhóm không bị ảnh hưởng

Một phép gán đúng cú pháp vẫn có thể chọn sai tập đối tượng. Nên kiểm tra trước và sau:

### 11.1. Ghi nhận đối tượng sẽ bị sửa

```python
ids_before_update = df.loc[m_priority, "booking_id"].tolist()
count_before_update = int(m_priority.sum())
assert ids_before_update == ["B01", "B07"]
assert count_before_update == 2
```

### 11.2. Ghi trạng thái theo mask rồi kiểm thử

Ví dụ sau **khởi tạo lại** một cột phân tích để có kết quả xác định:

```python
df["audit_decision"] = "not_selected"
df.loc[m_priority, "audit_decision"] = "selected"

assert int(df["audit_decision"].eq("selected").sum()) == 2
assert df.loc[m_priority, "audit_decision"].eq("selected").all()
assert df.loc[~m_priority, "audit_decision"].eq("not_selected").all()

# Các cột nguồn không bị thay đổi bởi bước gán nhãn:
assert int(df.loc[df["booking_id"].eq("B01"), "amount_vnd"].iloc[0]) \
    == 1_200_000
assert int(df.loc[df["booking_id"].eq("B07"), "amount_vnd"].iloc[0]) \
    == 950_000
```

Trong công việc thực, nếu dữ liệu được biến đổi qua nhiều bước, có thể lưu **bản gốc bất biến hoặc các chỉ số kiểm tra trước/sau** để phát hiện thay đổi ngoài ý định. Không cần sao chép một bảng cực lớn sau mọi dòng mã, nhưng cần đủ kiểm chứng cho các thao tác quan trọng.

### 11.3. Kiểm tra độ đầy đủ và kiểu dữ liệu

```python
print(df[[
    "amount_vnd", "days_to_complete", "fraud_flag"
]].isna().sum())

assert not df["booking_id"].isna().any()
assert df["booking_id"].is_unique
assert (df["amount_vnd"] >= 0).all()
```

Kỳ vọng số thiếu ở ba cột lần lượt là **0, 2, 1**. Một biểu thức lọc có thể bỏ qua dữ liệu thiếu theo chính sách, nhưng **không nên che mất tỷ lệ thiếu** trong báo cáo phân tích. Nếu việc thiếu không ngẫu nhiên (ví dụ chỉ một phiên bản app không gửi cờ rủi ro), phân khúc sau lọc có thể không đại diện cho toàn bộ người dùng.

## 12. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng `and`/`or` với Series | Lỗi “truth value is ambiguous”. | Dùng `&`/`|` theo từng phần tử, đặt ngoặc. |
| Quên ngoặc khi kết hợp so sánh | Sai thứ tự ưu tiên toán tử hoặc lỗi cú pháp/kiểu. | `(điều_kiện_1) & (điều_kiện_2)`. |
| Dùng `not` thay cho `~` | Không phủ định từng dòng Series. | `~(df["status"].eq("completed"))`. |
| Gộp nhiều điều kiện bằng phép `==` nối chuỗi | Không hoạt động như so sánh số đơn lẻ. | Dùng `between` hoặc `&` với hai phép so sánh. |
| Coi `pd.NA` là `False` | Đánh đồng chưa biết với đã được xác nhận an toàn. | `isna`, quy tắc `fillna` có chủ đích và báo thiếu. |
| `df[mask]["col"] = value` | Chained assignment có thể không sửa bảng gốc. | `df.loc[mask, "col"] = value`. |
| Sửa bảng con nhưng nghĩ `df` đã thay đổi | Phân tích sau đó dùng dữ liệu cũ. | Dùng `.copy()` khi cần bản độc lập; `.loc` trên đích nếu muốn cập nhật gốc. |
| Dùng mask mảng NumPy từ bảng đã đảo thứ tự | Chọn nhầm dòng do không còn nhãn index. | Tạo mask trên bảng đích hoặc căn chỉnh theo khóa. |
| `.loc[0:2]` được hiểu giống `.iloc[0:2]` | Sai số dòng được chọn khi dùng nhãn. | Nhớ `loc` theo nhãn, lát cắt nhãn bao gồm cận cuối. |
| Dùng `df["column"].astype(bool)` khi chứa `pd.NA` | Có thể lỗi hoặc làm mất ngữ nghĩa ba trạng thái. | Dùng dtype `boolean` và xử lý giá trị thiếu tường minh. |
| Gán nhiều lần vào cùng cột không có quy tắc ưu tiên | Lệnh sau ghi đè nhãn của lệnh trước. | Xác định thứ tự hoặc tách các nhóm loại trừ nhau. |
| Lọc theo ngày UTC cho KPI địa phương | Sự kiện gần nửa đêm bị gán sai kỳ. | Chốt timezone và lọc bằng các biên thời gian có offset. |
| Chỉ xem `head()` để xác nhận | Không thấy lỗi ở những dòng cuối hoặc phân khúc hiếm. | Đếm dòng, kiểm tra thiếu, kiểm tra khóa và các ca biên. |

## 13. Bài tập tự luyện

### Bài 1 — Kết hợp ba điều kiện

Từ bộ dữ liệu ở mục 2, hãy viết mask chọn **đơn hoàn tất** có `amount_vnd >= 900_000` và `days_to_complete <= 7`, **chưa xét** cờ rủi ro. Có những `booking_id` nào? Sau khi thêm điều kiện cờ rủi ro phải là `False` được xác nhận, kết quả thay đổi như thế nào?

### Bài 2 — OR và `isin`

Viết hai cách tương đương để lấy những đơn `completed` ở **Hà Nội hoặc TP.HCM**: một cách dùng `|`, cách khác dùng `isin`. Cho biết danh sách ID kết quả.

### Bài 3 — Giá trị thiếu

Vì sao việc lọc `fraud_flag != True` không đủ để chứng minh đơn có cờ rủi ro `False`? Hãy viết biểu thức chọn **cờ đúng bằng False**, loại trường hợp chưa biết theo chính sách, đồng thời tìm danh sách đơn có `fraud_flag` thiếu.

### Bài 4 — Sửa một cột trên đúng DataFrame

Đoạn mã sau có thể không cập nhật `df` như người viết mong đợi:

```python
df[df["amount_vnd"] >= 900_000]["review_status"] = "manual_review"
```

Hãy viết lại thành **một phép gán bằng `.loc`**. Giải thích khi nào nên tạo `.copy()` và khi nào phải sửa bảng gốc.

### Bài 5 — Nhãn và vị trí

Với `RangeIndex` 0–7 của `df`, `df.loc[2:4]` lấy bao nhiêu dòng? `df.iloc[2:4]` lấy bao nhiêu dòng? Vì sao không nên lấy mask mảng NumPy từ bảng đã đảo thứ tự rồi áp thẳng vào `df`?

### Bài 6 — Biên thời gian

Hai event lần lượt xảy ra tại `2026-11-30T16:59:00Z` và `2026-11-30T17:02:00Z`. Nếu KPI nhóm theo tháng ở `Asia/Ho_Chi_Minh`, mỗi event thuộc tháng nào? Vì sao bộ lọc từ đầu tháng đến **trước** đầu tháng tiếp theo chính xác hơn cách so với `23:59:59`?

### Bài 7 — Kiểm thử số liệu sau cập nhật

Sau khi gán `audit_decision = "selected"` cho `m_priority`, hãy viết hai câu `assert`: một câu xác nhận **chỉ có 2 đơn** được chọn, một câu xác nhận **mọi dòng không được chọn** giữ nhãn `not_selected`.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Mask `(df["status"].eq("completed")) & (df["amount_vnd"].ge(900_000)) & (df["days_to_complete"].le(7).fillna(False))` trả **B01, B07**; thêm `df["fraud_flag"].eq(False).fillna(False)` vẫn là **B01, B07**. B05 có giá trị cao nhưng hoàn tất trong 8 ngày nên đã bị loại. Đây là ví dụ điều kiện bổ sung **không phải lúc nào cũng giảm số lượng**, nhưng vẫn cần thể hiện vì đó là yêu cầu nghiệp vụ.

**Bài 2:** Dùng `(df["city"].eq("Hà Nội") | df["city"].eq("TP.HCM")) & df["status"].eq("completed")` hoặc `df["city"].isin(["Hà Nội", "TP.HCM"]) & df["status"].eq("completed")`. Kết quả **B01, B03, B05, B07**.

**Bài 3:** `pd.NA` nghĩa là không biết, không được đồng nhất với False. Dùng `df["fraud_flag"].eq(False).fillna(False)` để tạo mask chỉ những giá trị đã xác nhận False; tìm dòng thiếu bằng `df.loc[df["fraud_flag"].isna(), "booking_id"]`, ra **B08**.

**Bài 4:** Đúng với điều kiện đề bài là `df.loc[df["amount_vnd"].ge(900_000), "review_status"] = "manual_review"`. Câu này chọn B01, B05, B07. Khi muốn thử nghiệm biến đổi riêng, dùng `subset = df.loc[mask].copy()` rồi sửa `subset`; khi muốn cập nhật `df` gốc, gán trực tiếp qua `df.loc[...]`. Lưu ý bài 4 có **điều kiện khác mask ưu tiên đầy đủ** ở mục 6.

**Bài 5:** `df.loc[2:4]` lấy **3** nhãn (2, 3, 4). `df.iloc[2:4]` lấy **2** vị trí (2, 3). Mảng NumPy chỉ mang vị trí, nên khi đảo thứ tự dòng có thể chọn sai đối tượng; hãy tạo lại mask trên bảng đích hoặc dùng khóa/index đã đối soát.

**Bài 6:** `16:59Z` tương ứng **23:59 ngày 30/11** tại Việt Nam, thuộc **tháng 11**; `17:02Z` tương ứng **00:02 ngày 01/12**, thuộc **tháng 12**. Khoảng nửa mở giữ đúng mọi độ chính xác thời gian, không phải đoán phần thập phân giây cuối ngày.

**Bài 7:** Ví dụ `assert df["audit_decision"].eq("selected").sum() == 2` và `assert df.loc[~m_priority, "audit_decision"].eq("not_selected").all()`. Cần khởi tạo `df["audit_decision"] = "not_selected"` rồi cập nhật đúng `df.loc[m_priority, "audit_decision"] = "selected"` trước khi kiểm thử.

</details>

## Ghi nhớ

Lọc dữ liệu pandas đáng tin bắt đầu từ **định nghĩa điều kiện rõ ràng**, không chỉ từ cú pháp. Hãy dùng `&`, `|`, `~` với **ngoặc đúng**, tận dụng `isin`, `between`, `isna` và `str.contains` khi phù hợp, rồi xử lý `pd.NA` theo chính sách đã chốt. Để cập nhật một phần DataFrame, dùng **`df.loc[mask, "column"] = value`** thay vì gán chuỗi qua bảng trung gian. Cuối cùng, kiểm tra **index, số dòng, đối tượng được chọn và các dòng không bị ảnh hưởng**. Đây là cơ sở để tạo phân khúc, KPI và tập dữ liệu đầu vào cho phân tích thống kê hoặc dự báo có căn cứ.
