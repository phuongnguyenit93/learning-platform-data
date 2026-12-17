# Làm sạch, tổng hợp và biến đổi dữ liệu bảng bằng pandas

Trong nhiều bài toán AI, dữ liệu ban đầu không thể đưa thẳng vào thuật toán. Một bảng đơn hàng có thể có dòng trùng lặp, số lượng bị bỏ trống, tên khu vực viết không thống nhất và thời điểm được lưu dưới dạng văn bản. Nếu tính tổng hoặc huấn luyện mô hình từ những giá trị đó mà không kiểm tra, kết quả có thể sai dù chương trình không báo lỗi.

**pandas** là thư viện Python để đọc, kiểm tra và thao tác với dữ liệu dạng bảng. Hai cấu trúc thường dùng là **Series** (một cột có chỉ mục) và **DataFrame** (bảng gồm nhiều cột). Trong chương **Công cụ thực hành** của mô-đun **AI_MACHINE_LEARNING**, pandas giúp chuẩn bị dữ liệu trước khi xây dựng đặc trưng, huấn luyện, so sánh mô hình học máy cổ điển, phân tích sai số và đánh giá khả năng khái quát hóa. Kỹ năng xử lý bảng cũng hữu ích khi chuẩn bị chi phí cho thuật toán tìm kiếm hoặc các sự kiện làm đầu vào của hệ suy luận.

Bài học sử dụng một tình huống giả định xuyên suốt và một đoạn mã có thể thực hành trong Python với pandas. Mọi đơn giá, ngày tháng và kết quả là **dữ liệu minh họa**, không đại diện cho dữ liệu kinh doanh thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc dữ liệu bảng, kiểm tra cấu trúc, kiểu dữ liệu, giá trị thiếu và trùng lặp.
2. Đặt quy tắc làm sạch gắn với ý nghĩa nghiệp vụ, bảo toàn bản ghi cần rà soát thay vì xóa không kiểm soát.
3. Chuẩn hóa văn bản, chuyển kiểu số/ngày giờ, tạo cột tính toán và đặc trưng theo thời gian.
4. Dùng `groupby`, `agg`, `transform`, `pivot_table` và `merge` để tổng hợp và kết hợp dữ liệu.
5. Kiểm tra số lượng dòng, tổng tiền, tính duy nhất của khóa và phát hiện những phép biến đổi có thể gây **rò rỉ dữ liệu** trong học máy.

## 1. Hiểu bảng dữ liệu trước khi sửa

Để xử lý đúng, trước tiên phải biết **một dòng đại diện cho điều gì**. Trong ví dụ, mỗi dòng đại diện cho **một đơn chỉ có một mặt hàng**, có mã `order_id` duy nhất. Giá trị đặt hàng tạm tính bằng số lượng nhân đơn giá, chưa tính giảm giá, phí giao hàng hoặc hoàn tiền.

| Trường | Ý nghĩa | Kiểu dữ liệu mong muốn |
| --- | --- | --- |
| `order_id` | Mã đơn hàng; khóa duy nhất theo giả định bài tập | Chuỗi |
| `ordered_at` | Thời điểm nhận đơn | Ngày giờ |
| `region` | Khu vực giao hàng | Chuỗi/danh mục |
| `product` | Mặt hàng | Chuỗi/danh mục |
| `quantity` | Số lượng sản phẩm nguyên và lớn hơn 0 | Số nguyên |
| `unit_price` | Đơn giá, tính bằng VND, không âm | Số |
| `delivered_at` | Thời điểm giao xong, có thể chưa có | Ngày giờ hoặc giá trị thiếu |

Tất cả thời điểm trong ví dụ đều được ghi theo **giờ địa phương Việt Nam (UTC+07:00)** và không chứa thông tin múi giờ trong chuỗi nguồn. Khi làm việc với nguồn thực có nhiều múi giờ, phải chuẩn hóa và lưu múi giờ một cách tường minh trước khi tính khoảng thời gian.

### Bộ dữ liệu thực hành tự chứa

Mã dưới đây tạo dữ liệu từ một chuỗi CSV, không cần tải tệp bên ngoài. Chạy các khối mã trong bài **theo thứ tự**, trong cùng một phiên Python. Yêu cầu cài đặt: Python và pandas, ví dụ `pip install pandas`.

~~~python
from io import StringIO
import pandas as pd

csv_text = """order_id,ordered_at,region,product,quantity,unit_price,delivered_at
D001,2026-10-01 09:15,Hà Nội,Sách,2,120000,2026-10-03 10:00
D002,2026-10-01 10:00,TP.HCM,Bút,3,15000,2026-10-02 11:30
D003,2026-10-02 08:40,Hà Nội,Sách,1,120000,
D004,2026-10-02 14:00,Đà Nẵng,Vở,4,30000,2026-10-04 16:00
D005,2026-10-03 11:00,TP.HCM,Sách,2,120000,2026-10-05 11:00
D006,2026-10-03 12:00,Hà Nội,Bút,,15000,2026-10-05 16:00
D007,2026-10-04 13:00,Đà Nẵng,Vở,-1,30000,2026-10-05 18:00
D008,2026-10-04 14:00, TP. HCM ,Sách,1,120000,2026-10-06 10:00
D008,2026-10-04 14:00, TP. HCM ,Sách,1,120000,2026-10-06 10:00
D009,2026-10-05 15:00,TP.HCM,Bút,2,15000,
"""

raw = pd.read_csv(
    StringIO(csv_text),
    dtype={
        "order_id": "string",
        "region": "string",
        "product": "string",
        "quantity": "string",
        "unit_price": "string",
    },
)

print("Số dòng, số cột:", raw.shape)
print(raw.head())
~~~

Kết quả ban đầu là **10 dòng, 7 cột**. Hai dòng `D008` giống hệt nhau; `D006` thiếu số lượng; `D007` có số lượng âm; `D008` ghi khu vực dưới dạng `" TP. HCM "`. Hai đơn `D003` và `D009` chưa có `delivered_at`.

> **Phân biệt dữ liệu thiếu với dữ liệu sai:** một đơn chưa có giờ giao hoàn tất có thể là trạng thái bình thường. Ngược lại, đơn bán hàng có số lượng `-1` mâu thuẫn với quy ước của ví dụ; nếu hệ thống có bản ghi hoàn hàng hoặc điều chỉnh tồn kho, các giá trị âm cần được mô hình hóa theo nghiệp vụ riêng.

## 2. Khám phá và lập hồ sơ chất lượng dữ liệu

Hãy quan sát bảng **trước khi chỉnh sửa**; nếu không, rất khó biết thao tác nào đã làm mất hoặc biến đổi thông tin.

~~~python
print("Kích thước:", raw.shape)
print("Tên cột:", raw.columns.tolist())
print("Kiểu dữ liệu:")
print(raw.dtypes)
print("Số giá trị thiếu theo cột:")
print(raw.isna().sum())
print("Tỷ lệ thiếu theo cột:")
print(raw.isna().mean().round(3))
print("Số dòng trùng khít:", raw.duplicated().sum())
print("Số mã đơn phân biệt:", raw["order_id"].nunique(dropna=True))
print("Giá trị region xuất hiện:")
print(raw["region"].value_counts(dropna=False))
~~~

Cần hiểu đúng những phép kiểm tra cơ bản:

| Lệnh | Mục đích | Lưu ý |
| --- | --- | --- |
| `df.shape`, `df.columns` | Kiểm tra kích thước và tên cột | Một tên cột sai có thể làm hỏng pipeline |
| `df.dtypes`, `df.info()` | Xem cách pandas đang lưu dữ liệu | Số đọc thành `object` hoặc `string` chưa dùng được để tính |
| `df.isna().sum()` | Đếm giá trị thiếu | Chuỗi chỉ chứa dấu cách chưa chắc được nhận là thiếu |
| `df.duplicated()` | Phát hiện dòng giống nhau hoàn toàn | Khác với trùng khóa nghiệp vụ |
| `df["col"].value_counts(dropna=False)` | Kiểm tra phân bố danh mục | Dễ thấy các cách viết khác nhau |
| `df.describe()` | Thống kê các cột số | Chỉ có ý nghĩa sau khi kiểm tra kiểu và đơn vị |

Với dữ liệu thực, nên kiểm tra thêm khoảng thời gian, tỷ lệ đơn được ghi nhãn, nguồn phát sinh, khóa ngoại và tỷ lệ thiếu **theo từng khu vực hoặc giai đoạn**. Thiếu dữ liệu có hệ thống (ví dụ một vùng không thu thập đủ thông tin) có thể gây lệch kết quả học máy.

### Dòng trùng hoàn toàn khác với trùng mã đơn

`duplicated()` so sánh toàn bộ cột. `duplicated(subset=["order_id"])` chỉ so mã đơn. Trong bộ dữ liệu này, `D008` xuất hiện hai lần giống hệt nên có thể bỏ một dòng sau khi xác minh. Nhưng nếu hai dòng `D008` có thông tin khác nhau, việc giữ tùy ý dòng đầu tiên có thể làm mất bản cập nhật hoặc che giấu xung đột.

**Cần có quy tắc xác định bản ghi chuẩn**: thời điểm cập nhật mới nhất, trạng thái có hiệu lực, nguồn ưu tiên hoặc chuyển kiểm tra thủ công. Với bảng chi tiết đơn hàng nhiều mặt hàng, `order_id` **không còn là khóa duy nhất**; khóa có thể là `(order_id, line_id)`.

## 3. Làm sạch theo quy tắc nghiệp vụ

Quy trình dưới đây gồm bốn bước: chuẩn hóa chuỗi, loại dòng trùng khít, chuyển kiểu, rồi **tách các dòng không hợp lệ** để có thể rà soát.

### 3.1. Chuẩn hóa chuỗi và xử lý dòng trùng

~~~python
df = raw.copy()

for col in ("order_id", "region", "product"):
    df[col] = df[col].str.strip()
    df[col] = df[col].replace("", pd.NA)

# Ánh xạ những biến thể đã xác minh về một tên thống nhất.
df["region"] = df["region"].replace({"TP. HCM": "TP.HCM"})

duplicate_count = int(df.duplicated().sum())
df = df.drop_duplicates().copy()

print("Số dòng trùng khít được bỏ:", duplicate_count)
print("Số dòng sau bỏ trùng khít:", len(df))

# Từ đây bài tập giả định mỗi order_id chỉ ứng với một dòng.
if df["order_id"].isna().any() or df["order_id"].duplicated().any():
    raise ValueError("Mã đơn thiếu hoặc trùng nhưng các dòng không giống nhau")
~~~

Kết quả: **1 dòng trùng khít được bỏ**, còn **9 dòng** với 9 mã đơn phân biệt. Việc chuẩn hóa danh mục phải có bảng ánh xạ được xác nhận; không tự gộp hai địa danh chỉ vì trông gần giống nhau.

### 3.2. Chuyển kiểu dữ liệu

CSV chỉ chứa văn bản. Để tính toán đúng, cần chuyển cột số và cột thời gian sang kiểu thích hợp. `errors="coerce"` giúp chuyển giá trị số không hợp lệ thành giá trị thiếu để phát hiện, thay vì tự tạo một con số.

~~~python
for col in ("quantity", "unit_price"):
    df[col] = pd.to_numeric(df[col], errors="coerce")

for col in ("ordered_at", "delivered_at"):
    before = df[col]
    parsed = pd.to_datetime(
        before,
        format="%Y-%m-%d %H:%M",
        errors="coerce",
    )
    # Không lặng lẽ đổi chuỗi ngày sai định dạng thành giá trị thiếu.
    malformed = before.notna() & parsed.isna()
    if malformed.any():
        raise ValueError(f"Ngày giờ sai định dạng trong cột {col}")
    df[col] = parsed

print(df.dtypes)
~~~

Ở đây:

- `NaN` hoặc `pd.NA` biểu diễn dữ liệu thiếu; `NaT` biểu diễn thời gian thiếu.
- `ordered_at` là bắt buộc; `delivered_at` có thể trống vì chưa ghi nhận giao xong.
- Nếu nguồn lưu số theo định dạng `"1.250,50"` hoặc chứa ký hiệu tiền tệ, phải biết **quy ước phân tách hàng nghìn/thập phân** rồi mới chuẩn hóa. Không thay dấu tùy tiện.
- Với dữ liệu lớn và nhạy cảm tài chính, cân nhắc kiểu tiền tệ thích hợp (ví dụ số nguyên VND hoặc `Decimal`) để tránh sai số số thực.

### 3.3. Tách dòng không hợp lệ thay vì xóa âm thầm

Theo **giả định bài tập**: `quantity` phải là số nguyên dương, `unit_price` không âm, `ordered_at`, `order_id`, `region` và `product` phải có giá trị; nếu đã giao xong thì `delivered_at` không thể trước `ordered_at`.

~~~python
invalid = (
    df["order_id"].isna()
    | df["ordered_at"].isna()
    | df["region"].isna()
    | df["product"].isna()
    | df["quantity"].isna()
    | df["unit_price"].isna()
    | (df["quantity"] <= 0)
    | (df["quantity"] % 1 != 0)
    | (df["unit_price"] < 0)
    | (
        df["delivered_at"].notna()
        & (df["delivered_at"] < df["ordered_at"])
    )
)

invalid = invalid.fillna(True)
rejected = df.loc[invalid].copy()
orders = df.loc[~invalid].copy()

orders["quantity"] = orders["quantity"].astype("int64")
orders["unit_price"] = orders["unit_price"].astype("int64")

print("Mã đơn cần rà soát:", rejected["order_id"].tolist())
print("Số đơn hợp lệ:", len(orders))
~~~

Đối với dữ liệu mẫu, kết quả:

~~~text
Mã đơn cần rà soát: ['D006', 'D007']
Số đơn hợp lệ: 7
~~~

Đây là cách **cách ly dữ liệu cần xử lý**, không phải khẳng định hai đơn ngoài thực tế vô giá trị. Có thể lưu `rejected` ở khu vực kiểm tra riêng theo quy trình được phép, giữ mã lý do loại và gửi người phụ trách xác minh. Trong dữ liệu thật, không nên loại quá nhiều dòng trước khi đo mức độ lệch mà thao tác này tạo ra.

### 3.4. Có nên điền giá trị thiếu?

Tùy vai trò của cột:

| Trường hợp | Cách xử lý cần cân nhắc |
| --- | --- |
| Đơn chưa có `delivered_at` | Để thiếu; không gán bằng `ordered_at` hoặc mặc định giao đúng giờ |
| Số lượng `quantity` của một đơn thiếu | Xác minh từ nguồn giao dịch; không tự dùng trung bình số lượng của các đơn khác |
| Đặc trưng số phụ trợ trong học máy bị thiếu | Có thể điền trung vị hoặc thêm cờ thiếu, **ước lượng trên tập huấn luyện** rồi áp dụng cho tập kiểm tra |
| Danh mục vùng thiếu | Tùy bài toán, tạo nhóm `"Không rõ"` nếu nghiệp vụ cho phép hoặc tách kiểm tra |
| Giá trị cực đoan | Kiểm tra ý nghĩa, đơn vị và khả năng lỗi trước khi cắt ngưỡng |

Ví dụ minh họa thao tác điền trung vị, **không áp dụng cho số lượng giao dịch của bài tập**:

~~~python
# Ví dụ độc lập: cột "estimated_distance_km" là đặc trưng phụ trợ.
train_df = pd.DataFrame({"estimated_distance_km": [4.0, None, 8.0]})
test_df = pd.DataFrame({"estimated_distance_km": [None, 10.0]})

# Chỉ ước lượng trung vị từ dữ liệu huấn luyện.
train_median = train_df["estimated_distance_km"].median()
train_df["distance_filled"] = train_df["estimated_distance_km"].fillna(
    train_median
)
test_df["distance_filled"] = test_df["estimated_distance_km"].fillna(
    train_median
)
~~~

Trong khối ví dụ độc lập này, `train_df` và `test_df` là hai DataFrame **đã được tách từ trước**. Nếu tính trung vị từ toàn bộ dữ liệu trước khi tách, thống kê của tập kiểm tra có thể bị đưa vào bước huấn luyện và làm đánh giá lạc quan.

## 4. Biến đổi dữ liệu: tạo cột có ý nghĩa

Sau khi kiểm tra điều kiện đầu vào, có thể tạo cột mới bằng phép toán **vector hóa** trên toàn cột. Với mỗi dòng là một đơn một mặt hàng, giá trị đặt hàng tạm tính là:

\[
\text{order\_value\_vnd}
= \text{quantity} \times \text{unit\_price}
\]

~~~python
orders["order_value_vnd"] = (
    orders["quantity"] * orders["unit_price"]
)
orders["order_date"] = orders["ordered_at"].dt.normalize()
orders["order_hour"] = orders["ordered_at"].dt.hour
orders["day_of_week"] = orders["ordered_at"].dt.dayofweek
orders["is_weekend"] = orders["day_of_week"].isin([5, 6])

# Chỉ xác định khi delivered_at có giá trị.
orders["delivery_hours"] = (
    orders["delivered_at"] - orders["ordered_at"]
).dt.total_seconds() / 3600

print(
    orders[
        ["order_id", "order_value_vnd", "order_hour",
         "is_weekend", "delivery_hours"]
    ]
)
~~~

**Diễn giải các cột:**

- `order_value_vnd`: giá trị hàng trong đơn theo giá niêm yết giả định; **không đồng nghĩa doanh thu thực thu** vì chưa có thông tin giảm giá, hoàn tiền và giao thành công.
- `order_date`: ngày nhận đơn, giữ dạng ngày giờ ở đầu ngày để tiện nhóm.
- `day_of_week`: pandas quy ước **thứ Hai = 0**, **Chủ nhật = 6**.
- `is_weekend`: `True` nếu thứ Bảy hoặc Chủ nhật.
- `delivery_hours`: thời gian giao theo giờ; đơn chưa có `delivered_at` giữ `NaN`, **không phải 0 giờ**.

Ví dụ, `D001` có giá trị `2 × 120.000 = 240.000 VND` và `delivery_hours = 48,75` giờ (từ 09:15 ngày 01/10 đến 10:00 ngày 03/10). Trong khi đó, `D003` vẫn có giá trị đặt hàng 120.000 VND nhưng thời gian giao chưa biết.

### Dữ liệu tại thời điểm dự đoán

Nếu mục đích là **dự đoán nguy cơ giao trễ ngay khi nhận đơn**, chỉ dùng đặc trưng biết được tại thời điểm đó, ví dụ `order_hour`, `is_weekend`, `quantity`, `region`, và `order_value_vnd` nếu giá thực sự đã chốt. **Không dùng `delivery_hours` làm đặc trưng**, vì thông tin này chỉ xuất hiện sau khi giao hàng; nó có thể tham gia tạo nhãn cho những đơn hoàn tất, nhưng không thể là đầu vào của dự đoán tại thời điểm nhận đơn.

Một bảng pandas đủ sạch chưa đồng nghĩa tập dữ liệu học máy đủ tốt: cần tách tập huấn luyện/kiểm tra, mã hóa danh mục, chuẩn hóa số và đánh giá sai số bằng quy trình phù hợp. Những phép biến đổi có học tham số từ dữ liệu (như trung vị, độ lệch chuẩn hoặc bảng tần suất) phải được **fit trên tập huấn luyện** để tránh rò rỉ.

## 5. Tổng hợp dữ liệu với groupby và agg

Sau khi làm sạch, các phép tổng hợp giúp trả lời: mỗi khu vực có bao nhiêu đơn hợp lệ, tổng giá trị đặt hàng và giá trị trung bình bao nhiêu?

~~~python
by_region = (
    orders.groupby("region", as_index=False)
    .agg(
        num_orders=("order_id", "nunique"),
        total_value_vnd=("order_value_vnd", "sum"),
        avg_value_vnd=("order_value_vnd", "mean"),
    )
    .sort_values("region")
)

print(by_region.to_string(index=False))
~~~

Kết quả trên bộ dữ liệu minh họa (thứ tự dòng có thể khác tùy cách sắp xếp):

| Khu vực | Số đơn hợp lệ | Tổng giá trị đặt hàng (VND) | Giá trị trung bình (VND/đơn) |
| --- | ---: | ---: | ---: |
| Hà Nội | 2 | 360.000 | 180.000 |
| TP.HCM | 4 | 435.000 | 108.750 |
| Đà Nẵng | 1 | 120.000 | 120.000 |
| **Tổng** | **7** | **915.000** | **130.714,29** |

Giá trị trung bình ở dòng **Tổng** là `915.000 / 7 ≈ 130.714,29 VND/đơn`, **không phải trung bình cộng của ba số trung bình khu vực** vì số đơn từng khu vực khác nhau.

Có thể kiểm tra tổng số đơn và tổng giá trị bằng mã:

~~~python
assert orders["order_id"].is_unique
assert len(orders) == 7
assert int(orders["order_value_vnd"].sum()) == 915_000
assert int(by_region["num_orders"].sum()) == len(orders)
assert int(by_region["total_value_vnd"].sum()) == 915_000
~~~

### Tổng hợp theo nhiều chiều

`groupby` nhận một hoặc nhiều cột khóa. Ví dụ, xem số đơn và tổng giá trị theo ngày và khu vực:

~~~python
by_day_region = (
    orders.groupby(["order_date", "region"], as_index=False)
    .agg(
        num_orders=("order_id", "nunique"),
        total_value_vnd=("order_value_vnd", "sum"),
    )
    .sort_values(["order_date", "region"])
)
print(by_day_region)
~~~

**Hãy quyết định cách xử lý giá trị thiếu trong khóa nhóm.** Theo mặc định, `groupby` có thể loại nhóm có khóa `NaN`; khi cần đếm riêng nhóm không rõ, cân nhắc `dropna=False` và đặt tên nhóm theo quy tắc nghiệp vụ. Bộ dữ liệu hợp lệ ở đây không có `region` thiếu.

### Phân biệt agg và transform

- `agg` trả **một hoặc vài dòng cho mỗi nhóm**; dùng để tạo báo cáo nhóm.
- `transform` trả **một giá trị cho mỗi dòng gốc**; dùng để thêm thống kê nhóm vào bảng hiện có.

~~~python
orders["region_mean_value_vnd"] = (
    orders.groupby("region")["order_value_vnd"].transform("mean")
)
print(
    orders[
        ["order_id", "region", "order_value_vnd",
         "region_mean_value_vnd"]
    ]
)
~~~

**Cảnh báo với đặc trưng học máy:** trung bình khu vực tính từ **toàn bộ** dữ liệu như trên chỉ phù hợp phân tích mô tả. Nếu dùng để dự đoán tại thời điểm nhận đơn, việc tính trung bình gồm các đơn tương lai có thể gây **rò rỉ thông tin theo thời gian**. Khi tạo đặc trưng lịch sử, chỉ tổng hợp từ các đơn có dữ liệu sẵn **trước thời điểm dự đoán**, đồng thời tuân thủ tách tập huấn luyện/kiểm tra.

## 6. Chuyển dạng bảng bằng pivot_table và melt

Một báo cáo có thể yêu cầu **hàng là khu vực, cột là mặt hàng**, ô là tổng giá trị. `pivot_table` thích hợp khi nhiều dòng thuộc cùng một cặp khu vực–mặt hàng và cần phép cộng.

~~~python
region_product = pd.pivot_table(
    orders,
    index="region",
    columns="product",
    values="order_value_vnd",
    aggfunc="sum",
    fill_value=0,
)
print(region_product)
~~~

Kết quả dự kiến:

| Khu vực | Bút (VND) | Sách (VND) | Vở (VND) |
| --- | ---: | ---: | ---: |
| Hà Nội | 0 | 360.000 | 0 |
| TP.HCM | 75.000 | 360.000 | 0 |
| Đà Nẵng | 0 | 0 | 120.000 |

`fill_value=0` ở đây mang nghĩa **không có dòng phát sinh trong nhóm**, phù hợp cho bảng cộng giá trị đã kiểm tra. Đừng áp dụng cách này một cách máy móc cho dữ liệu thiếu: **không quan sát thấy** và **giá trị bằng 0** có thể là hai tình huống khác nhau.

Ngược lại, `melt` chuyển bảng rộng thành bảng dài:

~~~python
long_report = (
    region_product.reset_index()
    .melt(
        id_vars="region",
        var_name="product",
        value_name="total_value_vnd",
    )
)
print(long_report.head())
~~~

Dạng dài thường thuận tiện để vẽ biểu đồ, lọc và nhóm thêm một lần nữa. Các ô 0 do `fill_value=0` được giữ trong bảng dài; nếu chỉ cần nhóm có giao dịch, lọc theo điều kiện thích hợp.

## 7. Ghép dữ liệu bằng merge

Trong dữ liệu thực, thông tin đơn hàng và danh mục khu vực thường lưu ở **hai bảng khác nhau**. Giả sử bảng danh mục đã được xác nhận:

~~~python
region_lookup = pd.DataFrame(
    {
        "region": ["Hà Nội", "TP.HCM", "Đà Nẵng"],
        "zone": ["Bắc", "Nam", "Trung"],
    }
)

enriched = orders.merge(
    region_lookup,
    on="region",
    how="left",
    validate="many_to_one",
    indicator=True,
)

if not enriched["_merge"].eq("both").all():
    raise ValueError("Có khu vực chưa ghép được với bảng danh mục")

enriched = enriched.drop(columns="_merge")
print(enriched[["order_id", "region", "zone"]])
~~~

**Các lựa chọn cần kiểm tra trước khi ghép:**

| Tham số | Ý nghĩa |
| --- | --- |
| `on="region"` | Dùng cột `region` làm khóa ghép |
| `how="left"` | Giữ các đơn của bảng bên trái, kể cả khi chưa tìm được khu vực |
| `validate="many_to_one"` | Mỗi khu vực có thể xuất hiện ở nhiều đơn nhưng chỉ có một dòng tương ứng trong bảng danh mục |
| `indicator=True` | Tạo cột `_merge` để biết dòng ghép được hay chỉ nằm ở một bên |

Nếu danh mục vô tình có **hai dòng cùng khóa** và không xác nhận kiểu ghép, số dòng sau merge có thể tăng, làm tổng giá trị bị đếm nhiều lần. Nên kiểm tra `len(enriched) == len(orders)` trong trường hợp mong đợi mỗi đơn chỉ tạo ra một dòng.

Trong tình huống ghép theo nhiều trường hoặc theo thời gian, cần xác định rõ tính hợp lệ của khóa, kỳ hiệu lực và thời điểm dữ liệu xuất hiện. Dữ liệu danh mục cập nhật sau khi đơn xảy ra có thể không phản ánh trạng thái tại thời điểm nhận đơn.

## 8. Quy trình kiểm tra trước khi dùng cho học máy

Công việc với pandas nên được tổ chức thành một quy trình có thể chạy lại và kiểm tra:

~~~mermaid
flowchart TD
    A["Đọc dữ liệu gốc (raw)"] --> B["Kiểm tra schema, khóa, kiểu và giá trị thiếu"]
    B --> C["Chuẩn hóa chuỗi, số, ngày giờ"]
    C --> D{"Dòng thỏa quy tắc?"}
    D -->|Không| E["Đưa vào rejected để rà soát"]
    D -->|Có| F["Tạo bảng orders hợp lệ"]
    F --> G["Tạo cột/đặc trưng đúng thời điểm"]
    G --> H["Tổng hợp và ghép bảng có kiểm tra khóa"]
    H --> I["Kiểm tra tổng, số dòng, phân bố và rò rỉ dữ liệu"]
    I --> J["Dữ liệu phục vụ phân tích hoặc pipeline ML"]
~~~

### Các phép kiểm tra nên tự động hóa

~~~python
assert len(raw) == 10
assert duplicate_count == 1
assert len(rejected) == 2
assert len(orders) == 7
assert orders["order_id"].is_unique
assert orders["quantity"].gt(0).all()
assert orders["unit_price"].ge(0).all()
assert orders["ordered_at"].notna().all()
assert int(orders["order_value_vnd"].sum()) == 915_000
assert len(enriched) == len(orders)
assert enriched["zone"].notna().all()
~~~

Những giá trị `10`, `1`, `2`, `7`, `915.000` chỉ dành cho **bộ dữ liệu ví dụ cố định**; trong pipeline sản xuất, cần dùng các phép kiểm tra nguyên tắc (khóa duy nhất, kiểu đúng, tỷ lệ lỗi trong giới hạn, tổng được đối soát) thay vì cố định một số lượng đơn.

### Tránh các lỗi thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Xử lý dữ liệu trước khi xác định một dòng là gì | Gộp nhầm các dòng chi tiết thành đơn hoặc làm mất cập nhật | Định nghĩa **grain** và khóa nghiệp vụ trước |
| `dropna()` cho toàn bộ bảng | Loại cả các đơn chưa có giờ hoàn tất | Xác định cột nào bắt buộc ở từng giai đoạn |
| `drop_duplicates(subset="order_id")` không kiểm tra | Có thể giữ dòng cũ, bỏ dòng cập nhật hợp lệ | Tách trùng khít và trùng khóa; đặt quy tắc ưu tiên |
| Điền `delivery_hours = 0` khi chưa giao | Làm sai thống kê giao hàng và nhãn | Giữ thiếu và dùng trạng thái kết quả đã xác minh |
| Lẫn VND với nghìn VND hoặc chuỗi dấu phẩy | Tổng sai đơn vị hoặc chuyển số sai | Chuẩn hóa đơn vị và định dạng trước phép tính |
| `merge` khi bảng danh mục có khóa trùng | Nhân bản dòng và tổng tiền | Dùng `validate`, `indicator`, so số dòng trước–sau |
| Dùng thống kê toàn tập để tạo đặc trưng trước khi chia dữ liệu | Có thể rò rỉ tập kiểm tra hoặc tương lai | Fit thao tác có học thống kê từ train; kiểm tra thời điểm |
| Chỉnh sửa trực tiếp nhiều lần lên dữ liệu gốc | Khó truy vết nguyên nhân lỗi | Giữ `raw` và tạo bản làm việc bằng `.copy()` |

**Hiệu năng:** ưu tiên thao tác theo cột như phép toán số, `.str`, `.dt`, `groupby` trước khi dùng vòng lặp Python trên từng dòng. Với bảng lớn, chỉ đọc cột cần thiết, đặt kiểu dữ liệu phù hợp, xử lý theo lô khi bộ nhớ không đủ và đo hiệu năng bằng dữ liệu đại diện. Không dùng `apply(axis=1)` cho mọi thao tác nếu có thể diễn đạt bằng phép toán vector hóa.

## 9. Bài tập tự luyện

Đọc lại bộ dữ liệu ở mục 1. Làm bài trước khi xem gợi ý tự đối chiếu; không cần dữ liệu bên ngoài.

### Bài 1 — Phân biệt lỗi và thiếu

a. Có bao nhiêu dòng trong bảng gốc, bao nhiêu dòng trùng khít, bao nhiêu dòng hợp lệ sau các quy tắc ở mục 3?

b. Vì sao `D006`, `D007` được đưa vào `rejected`, còn `D003`, `D009` được giữ lại?

c. Nếu một đơn có 3 mặt hàng và được lưu thành 3 dòng cùng `order_id`, có nên xóa hai dòng để giữ khóa duy nhất không?

### Bài 2 — Tạo đặc trưng

Hãy tính `order_value_vnd` cho `D002`, `D004` và `D008`. Xác định `is_weekend` của `D008` (ngày 04/10/2026) và giải thích vì sao `delivery_hours` không được dùng để dự đoán trễ ở thời điểm nhận đơn.

### Bài 3 — Tổng hợp và kiểm tra

a. Tính tổng giá trị đặt hàng hợp lệ của TP.HCM và tỷ trọng của khu vực này trong toàn bộ 7 đơn.

b. Hãy viết lệnh `groupby` cho số lượng đơn theo `product`; kết quả mong đợi của từng mặt hàng là gì?

c. Nếu `region_lookup` vô tình có hai dòng `TP.HCM`, điều gì có thể xảy ra nếu bỏ `validate="many_to_one"`?

### Bài 4 — Phát hiện rò rỉ dữ liệu

Một nhóm muốn dự đoán thời gian giao ngay khi nhận đơn và đề xuất dùng: `region`, `quantity`, `ordered_at`, `delivery_hours`, cùng trung bình `delivery_hours` của **mọi đơn trong toàn bộ tệp lịch sử, kể cả các đơn xảy ra sau ngày kiểm tra**. Hãy chỉ ra những cột hoặc phép tạo đặc trưng không hợp lệ, rồi đề xuất cách chuẩn bị đúng hơn.

### Gợi ý tự đối chiếu

**Bài 1.** a. Có **10 dòng gốc**, **1 dòng trùng khít**, **2 dòng cần rà soát**, cuối cùng **7 dòng hợp lệ**. b. `D006` thiếu số lượng bắt buộc; `D007` có số lượng âm; `D003` và `D009` chỉ chưa có giờ giao hoàn tất, được phép thiếu theo quy tắc hiện tại. c. **Không**: bảng nhiều mặt hàng cần khóa chi tiết như `(order_id, line_id)` hoặc tổng hợp theo đơn theo quy tắc rõ ràng.

**Bài 2.** `D002 = 3 × 15.000 = 45.000 VND`; `D004 = 4 × 30.000 = 120.000 VND`; `D008 = 1 × 120.000 = 120.000 VND`. Ngày **04/10/2026 là Chủ nhật**, nên `is_weekend=True`. `delivery_hours` chỉ có sau khi hoàn tất giao hàng nên dùng làm đặc trưng tại thời điểm nhận đơn sẽ gây rò rỉ.

**Bài 3.** a. TP.HCM có **435.000 VND**, tỷ trọng `435.000 / 915.000 ≈ 47,54%`. b. Ví dụ `orders.groupby("product")["order_id"].nunique()`; **Sách: 4 đơn** (`D001`, `D003`, `D005`, `D008`), **Bút: 2 đơn** (`D002`, `D009`), **Vở: 1 đơn** (`D004`). c. Các dòng đơn TP.HCM có thể bị nhân đôi sau merge, kéo theo tổng giá trị bị đếm trùng.

**Bài 4.** `delivery_hours` của chính đơn chưa tồn tại tại thời điểm dự đoán. Trung bình tính trên **toàn bộ tệp**, chứa cả đơn tương lai, không phản ánh thông tin sẵn có tại thời điểm dự đoán; nếu dùng nhãn để tạo đặc trưng càng phải kiểm soát kỹ hơn. Có thể giữ `region`, `quantity`, thời điểm nhận đơn và các thông tin biết trước; tạo thống kê lịch sử từ **những đơn đã hoàn tất trước thời điểm nhận đơn cần dự đoán**, và áp dụng quy trình đánh giá theo thời gian.

## Tổng kết

Xử lý bảng bằng pandas không chỉ là biến những cột `object` thành kiểu số hoặc viết vài dòng `groupby`. Một quy trình đáng tin cậy bắt đầu từ **định nghĩa một dòng và khóa của bảng**, kiểm tra dữ liệu gốc, áp dụng quy tắc làm sạch có lý do, giữ lại các bản ghi cần rà soát, rồi biến đổi và tổng hợp với các phép kiểm tra kết quả. Khi dữ liệu được dùng cho **AI_MACHINE_LEARNING**, cần đảm bảo đặc trưng tồn tại tại thời điểm dự đoán và tránh để thông tin từ tập kiểm tra hoặc tương lai đi vào quá trình huấn luyện. Những nguyên tắc này là nền tảng để huấn luyện, so sánh mô hình học máy cổ điển và phân tích sai số một cách có ý nghĩa.
