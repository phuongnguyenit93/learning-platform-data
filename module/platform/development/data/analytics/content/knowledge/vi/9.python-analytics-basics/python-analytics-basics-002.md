# Đọc tệp vào DataFrame và kiểm tra tên cột, kiểu dữ liệu, số dòng

Một file CSV có thể mở được trong Excel, nhưng điều đó **chưa đảm bảo** dữ liệu phù hợp để phân tích bằng Python. Cột mã khách có thể mất số 0 ở đầu khi bị suy luận thành số, cột số ngày thuê có lẫn chữ, tên cột thay đổi sau khi nguồn dữ liệu được cập nhật, hoặc file chỉ chứa một phần bản ghi. Nếu bắt đầu tính KPI ngay sau khi tải file, nhóm phân tích có thể đưa ra một kết luận sai mà không biết nguyên nhân nằm ở khâu nhập dữ liệu.

Bài học thuộc chương **Python cho phân tích cơ bản** của học phần **DATA_ANALYTICS**. Học phần hướng đến việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Ở bài này, trọng tâm là thao tác đầu tiên trong quy trình Python: **đưa dữ liệu từ tệp vào pandas DataFrame và kiểm tra cấu trúc ngay lập tức**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tệp dữ liệu**, **DataFrame**, **dòng (row)**, **cột (column)** và **kiểu dữ liệu (dtype)**.
2. Đọc CSV vào DataFrame bằng **pandas.read_csv()**, nhận biết trường hợp cần chỉ định đường dẫn, mã hóa, dấu phân cách và kiểu.
3. Kiểm tra **tên cột** bằng **df.columns**, **số dòng và số cột** bằng **df.shape** và **len(df)**.
4. Kiểm tra **kiểu dữ liệu** bằng **df.dtypes** và **df.info()**; phân biệt kiểu suy luận khi nhập với kiểu nghiệp vụ mong muốn.
5. Xác định sớm cột thiếu/thừa, giá trị NULL, dữ liệu chuyển kiểu lỗi và bản ghi có thể làm sai số lượng khi phân tích.
6. Viết một đoạn **kiểm tra đầu vào có thể chạy lại** trước khi lọc, tính chỉ số hoặc xây dựng mô hình.

## 2. DataFrame là gì và vì sao phải kiểm tra ngay sau khi đọc?

**pandas DataFrame** là cấu trúc dữ liệu dạng bảng hai chiều: mỗi hàng thường đại diện cho một đối tượng hoặc sự kiện; mỗi cột mô tả một thuộc tính.

Ví dụ bảng **đơn thuê thiết bị**:

| booking_id | customer_id | created_at | status | rental_days | daily_rate_vnd |
|---|---|---|---|---|---|
| BK-001 | U-101 | 2026-11-01T09:00:00Z | confirmed | 3 | 200000 |
| BK-002 | U-102 | 2026-11-02T10:30:00Z | pending | 1 | 150000 |

Một hàng có thể là **một đơn thuê**; khi đó **booking_id** phải định danh một đơn. Nếu file thực sự chứa **lịch sử trạng thái** của đơn, một booking_id có thể xuất hiện nhiều lần và **mỗi hàng là một sự kiện**, không còn là một đơn. Số dòng trong file **chỉ là số bản ghi**, không thể tự đổi tên thành số đơn hay số khách.

Khi đọc dữ liệu, pandas phải suy luận hoặc nhận hướng dẫn về cách diễn giải từng cột. Chẳng hạn chuỗi `"003"` trong mã định danh có thể bị chuyển thành số `3`, còn cột chứa cả `"2"` và `"hai"` có thể bị giữ ở dạng chuỗi dù người dùng kỳ vọng số nguyên.

Vì vậy, trước khi phân tích cần trả lời ba câu hỏi:

- **Tập cột:** Có đúng các cột nghiệp vụ cần dùng không?
- **Kiểu:** Mỗi cột có thể được hiểu theo kiểu dữ liệu nào, và kiểu đó có đúng ý nghĩa nghiệp vụ không?
- **Kích thước:** Có bao nhiêu bản ghi, bao nhiêu thuộc tính; số lượng có hợp lý với kỳ, nguồn và phạm vi dự kiến không?

Kiểm tra này là **bước sàng lọc đầu vào**. Nó chưa chứng minh toàn bộ dữ liệu đúng; dữ liệu có thể có đủ sáu cột và đúng kiểu nhưng chứa số ngày thuê âm hoặc giao dịch trùng.

## 3. Những thông tin phải biết về tệp đầu vào

Trước khi gọi hàm đọc, nên ghi lại:

| Thông tin | Câu hỏi cần làm rõ | Ví dụ |
|---|---|---|
| **Đường dẫn** | File nằm ở đâu; đường dẫn tương đối tính từ thư mục làm việc nào? | `data/bookings.csv` |
| **Định dạng** | CSV, Excel, Parquet hay JSON? | CSV UTF-8 |
| **Dấu phân cách** | Dùng dấu phẩy, chấm phẩy hay tab? | Dấu phẩy `,` |
| **Header** | Dòng đầu có phải tên cột không? | Có, gồm sáu tên cột |
| **Mã hóa** | UTF-8, UTF-8 có BOM hay mã khác? | UTF-8 |
| **Đơn vị bản ghi** | Một dòng đại diện cho gì? | Một đơn thuê |
| **Phạm vi dữ liệu** | Kỳ thời gian, khu vực, loại bản ghi nào? | Các đơn trong một kỳ minh họa |
| **Kiểu nghiệp vụ** | Trường nào là mã, số, ngày, danh mục? | booking_id là chuỗi; rental_days là số nguyên |
| **Cách ghi thiếu** | Trống, NULL, NA hoặc mã đặc biệt? | Ô customer_id để trống |
| **Chủ dữ liệu** | Ai xác nhận cấu trúc và giải thích giá trị bất thường? | Người phụ trách hệ thống đơn thuê |

**Không tự phỏng đoán** dấu phân cách hoặc định dạng ngày khi chúng ảnh hưởng đến giá trị phân tích. Đọc sai dấu phân cách có thể khiến toàn bộ một hàng CSV bị nhập thành **một cột duy nhất**. Đọc sai ngày có thể tráo tháng/ngày hoặc mất múi giờ.

### 3.1. CSV, Excel và Parquet khác nhau thế nào?

| Loại tệp | Hàm pandas phổ biến | Điều đáng chú ý |
|---|---|---|
| **CSV** | `pd.read_csv(...)` | Cần biết encoding, delimiter, header, cách nhận NULL; CSV không lưu metadata kiểu đáng tin |
| **Excel (.xlsx)** | `pd.read_excel(...)` | Phải chọn sheet; ô có thể chứa số, văn bản, ngày, công thức; thường cần engine như openpyxl |
| **Parquet** | `pd.read_parquet(...)` | Có metadata kiểu và thường hiệu quả cho dữ liệu lớn; cần engine phù hợp như pyarrow |
| **JSON** | `pd.read_json(...)` | Cần biết cấu trúc records hoặc nested; đôi khi phải chuẩn hóa JSON lồng nhau |

Bài thực hành dùng **CSV** vì dễ hiểu cấu trúc và làm rõ quá trình chuyển kiểu.

## 4. Dữ liệu thực hành: sáu dòng với ba vấn đề cần phát hiện

Giả sử một nền tảng đặt thuê xuất bảng **bookings**. Dữ liệu dưới đây **hoàn toàn giả định cho học tập**, không phải dữ liệu thực tế của doanh nghiệp. Đầu vào có **sáu cột** và **sáu dòng dữ liệu** (không tính dòng header).

| booking_id | customer_id | created_at | status | rental_days | daily_rate_vnd |
|---|---|---|---|---:|---:|
| BK-001 | U-101 | 2026-11-01T09:00:00Z | confirmed | 3 | 200000 |
| BK-002 | U-102 | 2026-11-02T10:30:00Z | pending | 1 | 150000 |
| BK-003 | U-101 | 2026-11-03T14:00:00Z | confirmed | 2 | 180000 |
| BK-004 | *(trống)* | 2026-11-04T08:00:00Z | cancelled | 4 | 120000 |
| BK-005 | U-105 | 2026-11-05T11:00:00Z | confirmed | hai | 170000 |
| BK-006 | U-106 | 2026-11-06T16:00:00Z | confirmed | 2 | abc |

Có ba dấu hiệu ban đầu:

- **BK-004:** thiếu mã khách `customer_id`.
- **BK-005:** `rental_days = "hai"`, không phải biểu diễn số nguyên hợp lệ.
- **BK-006:** `daily_rate_vnd = "abc"`, không phải biểu diễn số tiền hợp lệ.

Trong ví dụ, **booking_id** là khóa đơn duy nhất; trạng thái **confirmed**, **pending**, **cancelled** chỉ mô tả trạng thái đặt thuê, **không mặc định** khẳng định đơn đã được thanh toán hay đã tạo doanh thu thực thu.

### 4.1. Tạo DataFrame từ CSV giả lập trong bộ nhớ

Để người học có thể chạy toàn bộ ví dụ **không cần tạo file**, dùng `StringIO` biến một chuỗi CSV thành đối tượng giống tệp. Trong dự án thực tế, thay nó bằng đường dẫn file như mục 5.

~~~python
from io import StringIO
import pandas as pd

csv_text = """booking_id,customer_id,created_at,status,rental_days,daily_rate_vnd
BK-001,U-101,2026-11-01T09:00:00Z,confirmed,3,200000
BK-002,U-102,2026-11-02T10:30:00Z,pending,1,150000
BK-003,U-101,2026-11-03T14:00:00Z,confirmed,2,180000
BK-004,,2026-11-04T08:00:00Z,cancelled,4,120000
BK-005,U-105,2026-11-05T11:00:00Z,confirmed,hai,170000
BK-006,U-106,2026-11-06T16:00:00Z,confirmed,2,abc
"""

# Bước nạp ban đầu: giữ mọi trường dạng string để rà soát
# và tránh việc suy luận kiểu làm mất thông tin gốc.
df = pd.read_csv(StringIO(csv_text), dtype="string")

print(df.shape)              # (6, 6)
print(len(df))               # 6 dòng
print(df.columns.tolist())
# ['booking_id', 'customer_id', 'created_at', 'status',
#  'rental_days', 'daily_rate_vnd']

print(df.head(3).to_string(index=False))
~~~

Giá trị rỗng ở `customer_id` của BK-004 được pandas nhận là **giá trị thiếu** trong thiết lập mặc định của ví dụ. Giá trị `"hai"` và `"abc"` vẫn được giữ nguyên để có thể truy ra nguồn lỗi.

Tại sao chọn `dtype="string"` cho lần nạp thăm dò? CSV không chứa kiểu dữ liệu chuẩn cho từng cột; đọc chuỗi giúp bảo toàn mã và các giá trị bất thường để kiểm tra. **Đây không phải yêu cầu phải giữ toàn bộ dữ liệu dưới dạng chuỗi trong mọi phép tính**. Sau khi xác thực, ta sẽ chuyển cột ngày và số sang kiểu phù hợp.

Nếu file thật có các mã như `NA`, `NULL` hoặc `N/A` mang nghĩa nghiệp vụ đặc biệt, cần cấu hình quy tắc nhận giá trị thiếu bằng `keep_default_na`/`na_values`; pandas có thể mặc định coi một số chuỗi đó là thiếu. Hãy thống nhất với chủ dữ liệu thay vì âm thầm đổi nghĩa mã.

## 5. Đọc tệp CSV thực tế bằng pandas

Khi tệp đã có sẵn, ví dụ ở đường dẫn tương đối `data/bookings.csv`:

~~~python
from pathlib import Path
import pandas as pd

file_path = Path("data/bookings.csv")

if not file_path.is_file():
    raise FileNotFoundError(f"Không tìm thấy tệp: {file_path.resolve()}")

df = pd.read_csv(
    file_path,
    encoding="utf-8-sig",
    sep=",",
    dtype="string",
)

print("Tệp:", file_path.resolve())
print("Số dòng, số cột:", df.shape)
~~~

Đây là **mẫu cho tệp có thật**: đường dẫn `data/bookings.csv` chỉ để minh họa, không được tạo tự động trong bài. `utf-8-sig` đọc được UTF-8 có BOM thường gặp ở đầu file và cũng dùng được với UTF-8 thông thường. Khi thực hành, hãy chọn **một trong hai cách nạp**: dùng `StringIO` ở mục 4 để tái tạo đúng các kết quả sáu dòng, hoặc dùng đường dẫn tệp thật ở mục này và tự đối chiếu với dữ liệu của mình; không chạy thay thế `df` rồi mong những số liệu mẫu ở các mục sau giữ nguyên.

### 5.1. Ba lỗi đọc tệp thường gặp

**Sai đường dẫn.** Với đường dẫn tương đối, nơi pandas tìm file phụ thuộc vào **thư mục làm việc hiện tại**, không nhất thiết là thư mục chứa notebook. Có thể xem:

~~~python
from pathlib import Path
print(Path.cwd())
~~~

Với đường dẫn tuyệt đối hoặc pipeline đã triển khai, nên cấu hình vị trí nguồn qua tham số thay vì rải nhiều chuỗi đường dẫn cố định trong mã.

**Sai dấu phân cách.** File thực tế có thể dùng dấu chấm phẩy. Nếu đầu file có dạng:

~~~text
booking_id;customer_id;created_at;status;rental_days;daily_rate_vnd
BK-001;U-101;2026-11-01T09:00:00Z;confirmed;3;200000
~~~

thì phải đặt `sep=";"`. Nếu sau khi đọc thấy **một cột dài** chứa cả dấu chấm phẩy, cần kiểm tra delimiter trước khi xử lý dữ liệu.

**Sai encoding.** Nếu dấu tiếng Việt biến thành ký tự lạ hoặc pandas báo lỗi giải mã, cần xác định encoding từ nguồn. Không nên dùng `encoding_errors="ignore"` để làm mất ký tự mà không biết, nhất là với tên khách, sản phẩm hoặc mã định danh.

### 5.2. Ví dụ đọc Excel và Parquet

~~~python
# Excel: cần tệp thực, sheet đúng và engine phù hợp
# df_excel = pd.read_excel(
#     "data/bookings.xlsx",
#     sheet_name="bookings",
#     dtype="string",
#     engine="openpyxl",
# )

# Parquet: thường giữ metadata về kiểu;
# có thể cần cài pyarrow hoặc engine tương đương.
# df_parquet = pd.read_parquet("data/bookings.parquet")
~~~

Khi đọc Excel, một ô có vẻ là mã chứa số 0 đầu có thể đã bị Excel **lưu thành số ngay từ trước lúc pandas đọc**. Chuyển cột sang string **sau đó không khôi phục được số 0 đã mất**. Cần kiểm tra định dạng và dữ liệu tại nguồn.

## 6. Kiểm tra tên cột: đúng, đủ, không trùng

Lệnh đầu tiên sau khi đọc là:

~~~python
print(df.columns.tolist())
~~~

Với dữ liệu mẫu ở mục 4, kết quả phải gồm:

~~~text
['booking_id', 'customer_id', 'created_at',
 'status', 'rental_days', 'daily_rate_vnd']
~~~

Tên cột **phân biệt với nội dung cột**: `booking_id` là tên, còn `BK-001` là giá trị ở một dòng. Sai tên cột thường xảy ra do đổi hệ thống xuất dữ liệu, dùng ký tự đặc biệt, khoảng trắng ở đầu/cuối hoặc nhầm chữ hoa/chữ thường.

### 6.1. So sánh với schema mong đợi

~~~python
required_columns = [
    "booking_id",
    "customer_id",
    "created_at",
    "status",
    "rental_days",
    "daily_rate_vnd",
]

actual_columns = df.columns.tolist()

missing = sorted(set(required_columns) - set(actual_columns))
unexpected = sorted(set(actual_columns) - set(required_columns))
duplicated_names = df.columns[df.columns.duplicated()].tolist()

print("Thiếu cột:", missing)
print("Cột ngoài hợp đồng:", unexpected)
print("Tên cột bị trùng:", duplicated_names)

assert not missing, f"Thiếu cột bắt buộc: {missing}"
assert not duplicated_names, f"Trùng tên cột: {duplicated_names}"

# Hợp đồng ví dụ yêu cầu đúng 6 cột, không cho cột thừa.
assert not unexpected, f"Cột không được phép: {unexpected}"
~~~

Với dữ liệu mẫu, tất cả danh sách lỗi đều **rỗng**.

Phân biệt hai chính sách:

- **Schema nghiêm ngặt:** cột thiếu và cột thừa đều là lỗi; phù hợp khi cần giao diện cố định và kiểm soát chặt.
- **Schema cho phép mở rộng:** thiếu cột bắt buộc vẫn là lỗi; cột mới có thể chỉ cảnh báo, chưa tự đưa vào KPI hoặc mô hình.

**Lưu ý:** một số phiên bản/hàm đọc CSV có thể **tự đổi tên các header trùng** (ví dụ thêm hậu tố như `.1`). Vì vậy `df.columns.is_unique` là kiểm tra trên tên cột **sau khi đọc**, không đảm bảo file gốc chưa từng có hai header giống nhau. Nếu nguồn CSV có rủi ro header trùng, cần xác minh trực tiếp dòng header gốc hoặc áp dụng kiểm tra tại tầng ingest.

### 6.2. Có nên tự động sửa tên cột?

Một thao tác thường thấy là:

~~~python
# Chỉ thực hiện nếu quy ước nguồn cho phép:
df.columns = df.columns.str.strip()
~~~

Nó xóa khoảng trắng ở hai đầu tên cột, nhưng có thể làm **hai tên cột khác nhau trở thành trùng nhau**, ví dụ `"status"` và `" status "`. Sau khi chuẩn hóa phải **kiểm tra tên cột trùng lại** và lưu dấu các thay đổi. Không tự đổi `price` thành `daily_rate_vnd` nếu chưa biết ý nghĩa thực tế có giống nhau không.

### 6.3. Kiểm tra thứ tự cột

Trong nhiều phép chọn cột theo tên, thứ tự không quan trọng; nhưng khi xuất dữ liệu cho hệ thống khác hoặc đổi tên cột theo vị trí, thứ tự có thể quan trọng.

~~~python
expected_order = required_columns
if df.columns.tolist() != expected_order:
    print("Thứ tự cột khác với hợp đồng đã thỏa thuận")
~~~

Chỉ coi khác thứ tự là **lỗi chặn** khi hệ thống sử dụng thực sự yêu cầu thứ tự; không nên cứng nhắc làm hỏng pipeline vô cớ.

## 7. Kiểm tra số dòng, số cột và các kiểu đếm khác nhau

### 7.1. Các lệnh cần nhớ

| Câu lệnh | Ý nghĩa | Kết quả ví dụ |
|---|---|---|
| `df.shape` | Bộ `(số dòng, số cột)` | `(6, 6)` |
| `df.shape[0]` | Số dòng | `6` |
| `df.shape[1]` | Số cột | `6` |
| `len(df)` | Số dòng | `6` |
| `df.size` | Số ô dữ liệu = số dòng × số cột | `36` |
| `df.empty` | Có ít nhất một chiều có kích thước 0? | `False` |
| `df["customer_id"].count()` | Số giá trị customer_id **không thiếu** | `5` |
| `df["customer_id"].nunique(dropna=True)` | Số mã khách khác nhau, **bỏ thiếu** | `4` |

Vì **U-101 xuất hiện hai lần** và có một dòng thiếu mã khách, DataFrame có sáu dòng, năm giá trị mã khách không thiếu nhưng chỉ có **bốn mã khách khác nhau**: U-101, U-102, U-105 và U-106.

~~~python
print("Số dòng:", len(df))                          # 6
print("Số cột:", df.shape[1])                      # 6
print("Số ô:", df.size)                            # 36
print("Mã khách không thiếu:", df["customer_id"].count())  # 5
print("Mã khách duy nhất:", df["customer_id"].nunique())   # 4
~~~

**Không gọi `len(df)` là số khách** nếu một khách có thể có nhiều đơn. Không gọi `df["customer_id"].count()` là số khách duy nhất; nó chỉ loại giá trị thiếu, không loại trùng.

### 7.2. Số dòng có đúng kỳ vọng không?

Một bảng có sáu dòng nhưng nguồn hứa giao 6.000 dòng vẫn có thể là lỗi. Ngoài việc đọc `df.shape`, nên đối chiếu:

- **Số dòng nguồn thông báo** so với số dòng pandas đã đọc.
- **Khoảng thời gian thực tế** của dữ liệu so với kỳ yêu cầu.
- **Quy tắc loại bỏ dòng** (nếu có) và số dòng trước/sau mỗi bước.
- **Tình trạng trùng khóa** và trường hợp một đơn có nhiều sự kiện.
- **Số dòng mỗi phân khúc/ngày** để phát hiện thiếu cả một khoảng thời gian.

Ví dụ đếm khóa đơn trong bộ dữ liệu mẫu:

~~~python
print("Số mã đơn thiếu:", df["booking_id"].isna().sum())  # 0
print("Có trùng mã đơn?", df["booking_id"].duplicated().any())  # False
print("Số mã đơn duy nhất:", df["booking_id"].nunique())  # 6
~~~

**Chú ý:** dữ liệu đọc bằng `nrows=100`, `head(100)` hoặc lấy mẫu sẽ chỉ có **100 dòng đầu/mẫu**, không phải toàn bộ tệp. Khi cần đối soát số dòng nguồn, phải phân biệt **số dòng toàn tệp** với **số dòng đã lấy mẫu**.

### 7.3. Kiểm tra trước và sau bộ lọc

~~~python
before = len(df)

confirmed = df.loc[df["status"] == "confirmed"].copy()
after = len(confirmed)

print("Trước lọc:", before)  # 6
print("Sau lọc confirmed:", after)  # 4
print("Đã loại khi lọc:", before - after)  # 2
~~~

Hai dòng bị loại là **pending** và **cancelled**, không phải hai dòng dữ liệu lỗi. Luôn ghi lại ý nghĩa bộ lọc để tránh nhầm **mất dữ liệu khi ingest** với **chủ động thay đổi phạm vi phân tích**.

## 8. Kiểm tra kiểu dữ liệu bằng dtypes và info

### 8.1. Xem kiểu mà pandas đang dùng

~~~python
print(df.dtypes)
df.info()
~~~

Trong ví dụ nhập mọi cột bằng `dtype="string"`, sáu cột sẽ có dtype **StringDtype** (thường hiển thị `string`; cách biểu diễn chi tiết có thể khác theo phiên bản pandas). `df.info()` cũng cung cấp số giá trị không thiếu từng cột và thông tin bộ nhớ.

Với dữ liệu mẫu, số giá trị không thiếu phải là:

| Cột | Số giá trị không thiếu |
|---|---:|
| booking_id | 6 |
| customer_id | **5** |
| created_at | 6 |
| status | 6 |
| rental_days | 6 |
| daily_rate_vnd | 6 |

Hai cột **rental_days** và **daily_rate_vnd** không chứa ô trống nên `df.info()` vẫn cho **6/6 giá trị không thiếu**, mặc dù có chữ **"hai"** và **"abc"**. Đây là lý do **kiểm tra thiếu dữ liệu khác kiểm tra giá trị có đúng kiểu nghiệp vụ hay không**.

### 8.2. Một số kiểu pandas thường gặp

| Dtype | Ý nghĩa | Cạm bẫy |
|---|---|---|
| `object` | Kiểu Python tổng quát; thường dùng cho chuỗi hoặc dữ liệu trộn | Không đảm bảo mọi phần tử thực sự là chuỗi |
| `string` | Kiểu chuỗi có hỗ trợ giá trị thiếu | Không thể cộng số học như cột tiền |
| `int64` | Số nguyên không có missing theo biểu diễn NumPy truyền thống | Không nhận `pd.NA` trực tiếp theo cách như kiểu nullable |
| `Int64` | Số nguyên nullable của pandas (chữ **I** hoa) | Khác với `int64`; hữu ích khi có giá trị lỗi/thiếu trong quá trình kiểm tra |
| `float64` | Số thực | Có thể không chính xác tuyệt đối cho tiền; số nguyên lớn có nguy cơ mất độ chính xác |
| `bool` / `boolean` | Cờ đúng/sai; kiểu `boolean` nullable | Không tự quy chuỗi `"False"` thành boolean chuẩn |
| `datetime64[ns, UTC]` | Timestamp có múi giờ UTC | Cần phân biệt giờ UTC với giờ hiển thị và ngày kinh doanh |
| `category` | Giá trị phân loại hữu hạn | Không thay cho việc kiểm tra tập trạng thái hợp lệ |

Khi dùng kiểu nullable, **chữ hoa/chữ thường của tên dtype là có ý nghĩa**; `Int64` của pandas không đồng nhất với `int64` NumPy.

### 8.3. Suy luận kiểu tự động có thể gây hiểu nhầm

Nếu dùng:

~~~python
df_auto = pd.read_csv(StringIO(csv_text))
print(df_auto.dtypes)
~~~

pandas thường suy ra **rental_days** và **daily_rate_vnd** thành kiểu chuỗi/object do có giá trị **"hai"** và **"abc"**, trong khi các cột số hoàn toàn hợp lệ có thể được suy thành số nguyên. Đừng viết kiểm tra phụ thuộc tuyệt đối vào tên dtype suy luận trong mọi phiên bản pandas và mọi bộ dữ liệu; hãy khai báo **kiểu logic kỳ vọng** của nguồn rồi xác thực.

Đặc biệt, mã có số 0 đầu như `"000123"` phải được đối xử như **định danh chuỗi**, không phải số để tính toán.

## 9. Chuyển kiểu có kiểm soát sau khi kiểm tra

Một hướng làm đáng tin cậy gồm:

1. **Giữ dữ liệu raw** để có thể truy vết.
2. **Kiểm tra cú pháp** của từng trường theo hợp đồng.
3. **Thử chuyển kiểu** và đánh dấu bản ghi không chuyển được.
4. **Kiểm tra miền giá trị** sau chuyển kiểu, như số ngày trong khoảng cho phép.
5. Chỉ đưa bản ghi đã đạt yêu cầu vào phép tính KPI; **không âm thầm xóa** dòng lỗi.

### 9.1. Ví dụ chuyển số và thời gian

~~~python
# Giữ df gốc, tạo bản dùng cho kiểm tra/chuyển kiểu.
cleaned = df.copy()

# Nhận đúng chuỗi gồm chữ số (không nhận "hai", "2.5", dấu tiền...).
valid_day_syntax = (
    df["rental_days"].str.fullmatch(r"[0-9]+").fillna(False)
)
valid_rate_syntax = (
    df["daily_rate_vnd"].str.fullmatch(r"[0-9]+").fillna(False)
)

# errors="coerce" trả NA ở dòng lỗi để ta đánh dấu,
# KHÔNG phải cách tự động sửa dòng dữ liệu lỗi.
days_parsed = pd.to_numeric(
    df["rental_days"].where(valid_day_syntax),
    errors="coerce",
).astype("Int64")

rate_parsed = pd.to_numeric(
    df["daily_rate_vnd"].where(valid_rate_syntax),
    errors="coerce",
).astype("Int64")

time_parsed = pd.to_datetime(
    df["created_at"],
    format="%Y-%m-%dT%H:%M:%SZ",
    utc=True,
    errors="coerce",
)

cleaned["rental_days_int"] = days_parsed
cleaned["daily_rate_vnd_int"] = rate_parsed
cleaned["created_at_utc"] = time_parsed

print(cleaned[[
    "booking_id", "rental_days_int",
    "daily_rate_vnd_int", "created_at_utc",
]].to_string(index=False))
~~~

Kết quả dự kiến:

- BK-001, BK-002, BK-003, BK-004 có số ngày và đơn giá chuyển được.
- **BK-005:** `rental_days_int` là **<NA>** vì chuỗi **"hai"**.
- **BK-006:** `daily_rate_vnd_int` là **<NA>** vì chuỗi **"abc"**.
- Cả sáu chuỗi ngày mẫu đều có thể chuyển thành timestamp UTC theo định dạng đã thống nhất.

Vì cần dấu vết lỗi, **không thay `<NA>` bằng 0**: số ngày thuê bằng 0 hoặc giá thuê bằng 0 là một giá trị có ý nghĩa khác, không phải bằng chứng dữ liệu hợp lệ.

Cũng cần kiểm tra **giá trị quá lớn vượt giới hạn kiểu số** trước khi chuyển thành integer trong dữ liệu thật; trong hệ thống tài chính có thể cần kiểu decimal và đơn vị tiền rõ ràng. Ví dụ này dùng các giá trị nguyên nhỏ để tập trung vào kiểm tra ban đầu.

### 9.2. Kiểm tra lỗi chuyển kiểu và NULL

~~~python
missing_customer = df["customer_id"].isna()

invalid_days = (
    df["rental_days"].notna()
    & cleaned["rental_days_int"].isna()
)
invalid_rates = (
    df["daily_rate_vnd"].notna()
    & cleaned["daily_rate_vnd_int"].isna()
)
invalid_times = (
    df["created_at"].notna()
    & cleaned["created_at_utc"].isna()
)

print("Thiếu customer_id:", int(missing_customer.sum()))  # 1
print("Sai kiểu rental_days:", int(invalid_days.sum()))    # 1
print("Sai kiểu daily_rate_vnd:", int(invalid_rates.sum())) # 1
print("Sai timestamp:", int(invalid_times.sum()))          # 0
~~~

Ở đây dùng điều kiện **giá trị gốc không NULL** để tách **lỗi chuyển kiểu** khỏi **giá trị đầu vào bị thiếu**. Nếu một ô đã thiếu từ đầu, nên có một mã lỗi riêng như **missing_required_value** thay vì gộp thành “không parse được số”.

### 9.3. Gắn cờ những dòng cần xử lý

~~~python
checks = pd.DataFrame({
    "booking_id": df["booking_id"],
    "missing_customer_id": missing_customer,
    "invalid_rental_days": invalid_days,
    "invalid_daily_rate_vnd": invalid_rates,
    "invalid_created_at": invalid_times,
})

check_columns = [
    "missing_customer_id",
    "invalid_rental_days",
    "invalid_daily_rate_vnd",
    "invalid_created_at",
]

row_has_error = checks[check_columns].any(axis=1)
bad_rows = checks.loc[row_has_error].copy()

print("Số dòng cần rà soát:", int(row_has_error.sum()))  # 3
print(bad_rows.to_string(index=False))

assert len(df) == 6
assert int(row_has_error.sum()) == 3
~~~

Kết quả cần rà soát gồm **BK-004**, **BK-005**, **BK-006**, mỗi dòng có một vấn đề khác nhau. Những dòng **không bị gắn cờ** chỉ mới vượt qua **các kiểm tra đã khai báo ở đây**, chưa chắc hoàn toàn chính xác về nghiệp vụ.

Ví dụ một dòng có **rental_days = "99"** vẫn parse thành số nguyên nhưng có thể sai quy định thuê tối đa. Do đó **kiểm tra kiểu** phải đi tiếp tới **kiểm tra miền giá trị**, tính duy nhất và kiểm tra liên trường khi bài toán yêu cầu.

### 9.4. Không tự động loại dòng lỗi khi chưa đánh giá tác động

Nếu BK-005 và BK-006 là hai đơn `confirmed` có giá trị lớn, bỏ chúng rồi tính tổng tiền sẽ khiến chỉ số thấp hơn thực tế. Trong khi đó BK-004 là đơn `cancelled`, việc thiếu mã khách có thể ảnh hưởng ít đến một KPI nhưng vẫn rất quan trọng với một KPI khác.

Quy trình an toàn hơn:

- Giữ **bản raw**, bản báo lỗi và các thông tin nguồn/batch.
- Hỏi chủ nghiệp vụ về quy tắc sửa **"hai"** và **"abc"**; không tự đoán.
- Cách ly hoặc chặn sử dụng dữ liệu cho KPI bị ảnh hưởng tùy mức độ nghiêm trọng.
- Chạy lại các kiểm tra và đối soát số dòng trước khi công bố kết quả.

## 10. Viết hàm kiểm tra đầu vào có thể sử dụng lại

Trong dự án thực tế, nên đóng gói các bước quan trọng thành một hàm. Hàm dưới đây minh họa **kiểm tra cấu trúc tối thiểu**, không phải bộ kiểm tra chất lượng hoàn chỉnh.

~~~python
def inspect_dataframe(frame: pd.DataFrame, expected_columns: list[str]) -> dict:
    """Trả về kết quả kiểm tra cột, số dòng và kiểu hiện tại."""
    actual = frame.columns.tolist()
    duplicated_columns = frame.columns[frame.columns.duplicated()].tolist()
    result = {
        "row_count": len(frame),
        "column_count": frame.shape[1],
        "missing_columns": sorted(set(expected_columns) - set(actual)),
        "unexpected_columns": sorted(set(actual) - set(expected_columns)),
        "duplicated_columns": duplicated_columns,
        "dtypes": {column: str(dtype)
                   for column, dtype in frame.dtypes.items()},
        "null_count": {
            column: int(value)
            for column, value in frame.isna().sum().items()
        },
    }
    return result


summary = inspect_dataframe(df, required_columns)

print(summary["row_count"])           # 6
print(summary["column_count"])        # 6
print(summary["missing_columns"])     # []
print(summary["unexpected_columns"])  # []
print(summary["null_count"]["customer_id"])  # 1
~~~

**Hạn chế:** nếu DataFrame có hai cột trùng tên, biểu diễn **dtypes** dạng dictionary có thể mất một entry do khóa giống nhau. Vì vậy, **phải coi `duplicated_columns` là lỗi trước khi sử dụng bản đồ dtypes này cho quyết định**. Khi có yêu cầu kiểm toán tên cột thô, cần kiểm tra ngay tại nguồn như phần 6.1.

Có thể nâng hàm theo mức độ quan trọng của hệ thống: kiểm tra mẫu dữ liệu, số dòng tối thiểu, tập trạng thái, khóa duy nhất, schema version và thời gian nạp.

## 11. Quy trình kiểm tra đầu vào trước khi phân tích

~~~mermaid
flowchart TD
    A["Nguồn tệp: CSV / Excel / Parquet"] --> B["Kiểm tra đường dẫn, định dạng, encoding"]
    B --> C["Đọc vào pandas DataFrame"]
    C --> D["In tên cột, shape, dtypes, info"]
    D --> E{"Schema đúng và kích thước hợp lý?"}
    E -- "Không" --> F["Ghi lỗi, hỏi chủ dữ liệu, sửa tại nguồn"]
    E -- "Có" --> G["Đo NULL và kiểm tra giá trị thô"]
    G --> H["Chuyển kiểu có kiểm soát"]
    H --> I{"Kiểu, miền và quy tắc cần thiết đạt?"}
    I -- "Không" --> J["Gắn cờ/cách ly, đánh giá ảnh hưởng đến KPI"]
    I -- "Có" --> K["Cho phép phân tích, ghi phiên bản và thông số đọc"]
    F --> B
    J --> F
~~~

Với dữ liệu quan trọng, nên lưu lại:

| Thông tin kiểm tra | Ví dụ minh họa | Vì sao có ích |
|---|---|---|
| File và phiên bản nguồn | bookings.csv, batch minh họa | Biết đang phân tích bản nào |
| Thời điểm kiểm tra | Thời điểm pipeline đọc file | Xác định báo cáo được tạo từ dữ liệu lúc nào |
| Tên cột / schema | 6 trường theo hợp đồng | Phát hiện thay đổi nguồn |
| Số dòng | 6 | Đối soát với bên phát hành dữ liệu |
| Kiểu dữ liệu raw và đã chuyển | string → Int64/datetime UTC | Truy vết lỗi diễn giải |
| Số giá trị thiếu | customer_id: 1 | Biết giới hạn phân tích khách |
| Số bản ghi lỗi chuyển kiểu | 2 | Định lượng rủi ro KPI |
| Chính sách xử lý | Chặn/cách ly/cảnh báo | Tránh tự ý loại bỏ dữ liệu |
| Người phụ trách | Chủ hệ thống nguồn và analyst | Có đầu mối sửa và xác nhận |

Một pipeline thường có nhiều tệp hoặc nhiều ngày nạp. Kiểm tra cần chạy **mỗi batch**, không chỉ lần đầu thiết kế notebook. Khi số dòng hoặc dtype thay đổi đột ngột, nên điều tra trước khi dùng kết quả.

## 12. Những lỗi thường gặp và cách sửa

| Lỗi thường gặp | Tại sao nguy hiểm | Cách sửa |
|---|---|---|
| Đọc file CSV sai delimiter | Toàn bộ dòng có thể nhập thành một cột | Xác nhận dấu phân cách, kiểm tra `df.columns` và `df.shape` |
| Đọc được file là coi đã đúng | Có thể thiếu cột hoặc sai kiểu logic | Kiểm tra schema, dtypes, số dòng, giá trị thiếu |
| Tên cột có khoảng trắng nhưng không kiểm tra | Lệnh chọn cột lỗi hoặc trỏ sai dữ liệu | Rà tên cột gốc, chuẩn hóa có kiểm soát |
| Chuyển mã định danh thành số | Mất số 0 đầu, sai join | Khai báo mã là string từ lúc đọc |
| Chỉ nhìn `df.head()` | Năm dòng đầu không đại diện toàn bộ file | Kết hợp shape, null count, thống kê và kiểm tra toàn cột |
| Dùng `df.count()` để lấy số dòng | Đếm giá trị không NULL **từng cột** | Dùng `len(df)` hoặc `df.shape[0]` để lấy số dòng |
| Dùng `df.nunique()` để đo số dòng | Nó đếm số giá trị khác nhau theo cột | Phân biệt đơn vị dòng và mã duy nhất |
| Dùng `errors="coerce"` rồi bỏ qua kết quả | Lỗi kiểu bị biến thành NA và có thể bị bỏ khỏi KPI | Đếm lỗi và báo bản ghi đã chuyển kiểu thất bại |
| Dùng `fillna(0)` cho mọi lỗi | “Không biết” bị hiểu thành giá trị 0 | Phân loại và xử lý giá trị thiếu theo nghiệp vụ |
| Xóa dòng trùng không xem grain | Có thể mất sự kiện hợp lệ | Xác định khóa và cấp bản ghi trước khi deduplicate |
| Báo số dòng của `head()` là toàn file | Là số dòng **trích xem**, không phải tập dữ liệu đầy đủ | Đối soát kích thước DataFrame gốc và dữ liệu nguồn |
| Suy kiểu từ vài dòng đầu | Giá trị lạ ở cuối tệp bị bỏ sót | Đọc và kiểm tra toàn bộ cột hoặc theo batch có cơ chế báo lỗi |

## 13. Bài tập thực hành

### Đề bài

Dùng đúng dữ liệu **sáu dòng** ở mục 4. Đây là dữ liệu giả định, không cần tải thêm tệp.

1. Cho biết **df.shape**, **len(df)**, **df.size** và số lượng tên cột mong đợi.
2. Giải thích vì sao `df["customer_id"].count()` khác `df["customer_id"].nunique(dropna=True)` trên bộ dữ liệu này.
3. Chỉ ra ba dòng có vấn đề và phân loại: **giá trị thiếu**, **lỗi định dạng số ngày**, **lỗi định dạng đơn giá**.
4. Nếu một phiên bản file chỉ có tên cột **booking_code** thay cho **booking_id**, phép kiểm tra schema ở mục 6.1 báo gì? Có nên tự đổi tên ngay không?
5. Tại sao `dtype="string"` có ích trong lần nạp ban đầu? Khi nào nên chuyển sang số nguyên và datetime?
6. Viết ba lệnh để in **tên cột**, **kiểu của từng cột** và **số dòng**.
7. Nếu lọc chỉ còn các đơn `confirmed`, còn bao nhiêu dòng? Hai dòng bị loại có đồng nghĩa dữ liệu hỏng không?
8. Nếu `daily_rate_vnd` chứa chuỗi **"abc"**, có nên thay bằng **0** trước khi tính giá trị tiền? Nêu ảnh hưởng lên KPI.
9. Nêu một trường hợp file có đúng tên cột, đúng dtype và đủ số dòng nhưng **vẫn chưa đáng tin để phân tích**.

### Gợi ý tự đối chiếu

1. `df.shape = (6, 6)`, `len(df) = 6`, `df.size = 36`, có **sáu cột** mong đợi.
2. `count() = 5` vì BK-004 thiếu customer_id; `nunique(dropna=True) = 4` vì U-101 xuất hiện ở hai đơn. **Không phải số người thật** nếu một người có nhiều mã định danh.
3. **BK-004** thiếu customer_id; **BK-005** có rental_days = "hai"; **BK-006** có daily_rate_vnd = "abc".
4. **Thiếu booking_id** và **thừa booking_code**. Không tự đổi trước khi xác nhận hai trường có cùng ý nghĩa, phạm vi và quy tắc định danh.
5. Kiểu string bảo toàn dữ liệu thô và các biểu diễn bất thường. Sau khi kiểm tra cú pháp/miền và xử lý lỗi, chuyển các cột số/giờ sang **Int64**, timestamp UTC hoặc kiểu chính xác tương ứng.
6. `print(df.columns.tolist())`, `print(df.dtypes)`, `print(len(df))`.
7. Có **4** đơn confirmed; pending và cancelled bị loại theo **bộ lọc nghiệp vụ**, không có nghĩa hai dòng đó bị lỗi dữ liệu.
8. **Không**. Giá trị lỗi là “chưa biết/không hợp lệ”, không phải đơn giá miễn phí. Thay 0 có thể kéo thấp tổng/giá trị trung bình và làm sai phép phân tích.
9. Ví dụ **booking_id trùng** dù schema/kiểu/số dòng đúng; hoặc ngày tạo đơn hợp lệ nhưng nằm ngoài kỳ đang báo cáo; hoặc số ngày thuê âm vẫn có dtype số nguyên.

## 14. Checklist trước khi bắt đầu tính KPI bằng pandas

- [ ] Xác định đúng **tệp, định dạng, encoding, delimiter, header và phạm vi dữ liệu**.
- [ ] Đã ghi **đơn vị một hàng** là gì và đâu là khóa định danh.
- [ ] Đã đọc DataFrame, kiểm tra **df.columns.tolist()**.
- [ ] Đã so tên cột với danh sách bắt buộc, kiểm tra cột thiếu/thừa và tên cột trùng.
- [ ] Đã kiểm tra **df.shape**, **len(df)** và đối chiếu số dòng với dữ liệu nguồn.
- [ ] Đã xem **df.dtypes**, **df.info()** và phân biệt dtype tự suy luận với kiểu logic mong muốn.
- [ ] Đã đếm NULL và phân biệt nó với giá trị **sai kiểu**.
- [ ] Đã kiểm tra định dạng ngày, mã định danh và số trước khi chuyển kiểu.
- [ ] Đã xem xét miền giá trị, khóa trùng, phân phối và các quy tắc liên trường quan trọng.
- [ ] Có báo cáo các dòng lỗi; không tự động xóa/chuyển thành 0 khi chưa đánh giá tác động.
- [ ] Có người phụ trách nguồn, cách xử lý lỗi và khả năng chạy lại kiểm tra với batch mới.

**Ghi nhớ:** ba lệnh **df.columns**, **df.dtypes** và **df.shape** giúp trả lời nhanh **“có những cột nào, pandas đang hiểu chúng theo kiểu gì, và có bao nhiêu dòng/cột?”**. Đó là bước khởi đầu bắt buộc để bảo vệ chất lượng KPI, kiểm định giả thuyết và mô hình dự báo; sau bước này vẫn phải xác thực giá trị và ngữ nghĩa nghiệp vụ trước khi đưa ra khuyến nghị.
