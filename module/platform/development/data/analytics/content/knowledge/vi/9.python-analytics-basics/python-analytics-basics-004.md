# Chọn dòng và cột trong pandas theo điều kiện nghiệp vụ

> **Chương:** Python cho phân tích cơ bản  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Từ câu hỏi kinh doanh tới tập dòng và cột cần lấy

Trong phân tích, thao tác **chọn dòng và cột** không chỉ là kỹ thuật dùng pandas. Nó xác định **quần thể được đo**, **đơn vị phân tích**, **những điều kiện hợp lệ** và **các thuộc tính thực sự cần dùng**.

Giả sử nhóm vận hành một nền tảng cho thuê hỏi:

> Trong các đơn thuê **được tạo trong tháng 6/2026 theo giờ Việt Nam**, **không phải đơn thử nghiệm**, có bao nhiêu đơn **hợp lệ**, bao nhiêu đơn **hủy**, và giá trị đơn hợp lệ phân bổ thế nào theo kênh thu hút?

Để trả lời đúng, người phân tích cần làm rõ hai loại phép chọn:

- **Chọn dòng (row filtering):** chỉ giữ đơn thuộc tháng 6, có cờ thử nghiệm xác định là false, rồi chọn theo trạng thái khi tính các chỉ số.
- **Chọn cột (column selection):** chỉ lấy order_id, customer_id, thời điểm tạo, trạng thái, kênh và giá trị đơn cần thiết; tránh mang theo dữ liệu cá nhân không phục vụ mục tiêu.

Nếu chọn sai dù một điều kiện, kết quả có thể sai ở cả **mẫu số**, **tử số** và **kết luận kinh doanh**. Một đơn có giá trị lớn nhưng thuộc môi trường thử nghiệm sẽ làm sai tổng tiền nếu không bị loại; một đơn hợp lệ có kênh chưa biết sẽ làm sai tỷ lệ theo kênh nếu bị loại khỏi toàn bộ dữ liệu.

### Sau bài học, bạn có thể

1. Tạo **mặt nạ Boolean** (Boolean mask) từ điều kiện nghiệp vụ.
2. Chọn dòng và cột bằng **.loc** và phân biệt với **.iloc**, dấu ngoặc vuông và **.query**.
3. Kết hợp điều kiện bằng **&**, **|** và **~** cùng dấu ngoặc đúng.
4. Lọc theo danh sách giá trị, khoảng thời gian, giá trị số và chuỗi.
5. Xử lý **NULL/NA** có chủ ý, đặc biệt khi cờ nghiệp vụ chưa xác định.
6. Giữ dữ liệu đã lọc thành bảng mới để tính toán an toàn, kiểm tra số lượng và báo cáo có thể đối soát.

## 2. Chốt định nghĩa KPI trước khi mở pandas

Ví dụ trong bài dùng **dữ liệu hoàn toàn giả định**, không đại diện cho số liệu của bất kỳ doanh nghiệp nào.

| Thành phần | Định nghĩa dùng trong bài |
| --- | --- |
| **Đơn vị phân tích** | Một **order_id** duy nhất; bảng nguồn có một dòng trên mỗi đơn |
| **Khoảng thời gian** | Từ **01/06/2026 00:00 +07** đến **trước 01/07/2026 00:00 +07** |
| **Thời điểm chọn kỳ** | **created_at**, tức lúc tạo đơn, không phải lúc hoàn tất |
| **Loại đơn thử nghiệm** | Chỉ giữ hàng có **is_test = False** một cách xác định |
| **Cờ thử nghiệm bị thiếu** | Chuyển sang nhóm cần kiểm tra; **không tự coi là False** |
| **Đơn hợp lệ** | Trạng thái **CONFIRMED** hoặc **COMPLETED** tại phiên bản dữ liệu đang xét |
| **Đơn hủy** | Trạng thái **CANCELLED** |
| **Các trạng thái khác** | **PENDING**, **REFUNDED** và trạng thái mới phải được ghi nhận riêng |
| **Giá trị đơn hợp lệ** | Tổng **amount_vnd** của các đơn hợp lệ; đơn vị **VND** |
| **Kênh chưa xác định** | Giữ dòng đơn, hiển thị nhóm **unknown**, không loại khỏi tổng |
| **Thời điểm nguồn** | Giả sử toàn bộ bảng là một bản dữ liệu nhất quán tại cùng mốc trích xuất |

Trong ví dụ, gọi đơn **CONFIRMED** là “hợp lệ” vì đó là quy ước cho phân tích này. Nó **không đồng nghĩa** đơn đã tạo doanh thu ghi nhận hoặc chắc chắn hoàn tất sau đó. Nếu định nghĩa kinh doanh thay đổi, hãy thay **quy tắc** trước khi thay **cú pháp lọc**.

Sơ đồ chuyển từ câu hỏi sang dữ liệu:

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh"] --> B["Đơn vị: một order_id"]
    B --> C["Chọn dòng theo created_at tháng 6"]
    C --> D["Xử lý cờ is_test: false / true / thiếu"]
    D --> E["Giữ đơn không phải test đã xác minh"]
    E --> F["Chọn cột cần dùng"]
    F --> G["Phân loại trạng thái bằng isin"]
    G --> H["Đối soát số đơn, tiền và phân khúc"]
    H --> I["Diễn giải kết quả và giới hạn"]
~~~

## 3. Bộ dữ liệu minh họa

Mỗi dòng là một đơn thuê. Bảng có **14 đơn** từ cuối tháng 5 đến đầu tháng 7; có một đơn thử nghiệm, một đơn **chưa biết cờ thử nghiệm**, một đơn **thiếu kênh** và một đơn **thiếu giá trị tiền**.

| order_id | channel | status | is_test | amount_vnd | created_at (+07) |
| --- | --- | --- | --- | ---: | --- |
| O101 | organic | COMPLETED | False | 500.000 | 02/06 09:00 |
| O102 | paid | CONFIRMED | False | 300.000 | 05/06 10:00 |
| O103 | organic | CANCELLED | False | 250.000 | 07/06 12:00 |
| O104 | paid | PENDING | False | 400.000 | 10/06 11:00 |
| O105 | organic | COMPLETED | False | 800.000 | 12/06 08:00 |
| O106 | paid | CANCELLED | False | 150.000 | 16/06 15:00 |
| O107 | **thiếu** | COMPLETED | False | 700.000 | 20/06 17:00 |
| O108 | partner | CONFIRMED | False | 600.000 | 23/06 09:00 |
| O109 | organic | REFUNDED | False | **thiếu** | 25/06 10:00 |
| O110 | paid | COMPLETED | **True** | 900.000 | 27/06 09:00 |
| O111 | paid | COMPLETED | **thiếu** | 350.000 | 28/06 12:00 |
| O112 | organic | CONFIRMED | False | 200.000 | 30/06 23:59 |
| O113 | paid | COMPLETED | False | 1.000.000 | **01/07 00:00** |
| O114 | organic | COMPLETED | False | 550.000 | **31/05 23:59** |

Tất cả ngày và giờ đều thuộc năm **2026**. Đơn O113 nằm **đúng mốc đầu tháng 7** nên không thuộc tháng 6; O114 thuộc tháng 5. Trong 12 đơn có ngày tạo tháng 6, O110 là test và O111 thiếu cờ test. Vì vậy tập phân tích **đã xác minh không phải test** có **10 đơn**.

### 3.1. Tạo DataFrame và khai báo kiểu dữ liệu

Đoạn mã Python sau có thể chạy với pandas. Không cần tệp CSV, máy chủ hay dữ liệu thật.

~~~python
import pandas as pd

records = [
    ("O101", "C01", "organic", "COMPLETED", False, 500_000,
     "2026-06-02T09:00:00+07:00"),
    ("O102", "C02", "paid", "CONFIRMED", False, 300_000,
     "2026-06-05T10:00:00+07:00"),
    ("O103", "C03", "organic", "CANCELLED", False, 250_000,
     "2026-06-07T12:00:00+07:00"),
    ("O104", "C04", "paid", "PENDING", False, 400_000,
     "2026-06-10T11:00:00+07:00"),
    ("O105", "C05", "organic", "COMPLETED", False, 800_000,
     "2026-06-12T08:00:00+07:00"),
    ("O106", "C06", "paid", "CANCELLED", False, 150_000,
     "2026-06-16T15:00:00+07:00"),
    ("O107", "C07", None, "COMPLETED", False, 700_000,
     "2026-06-20T17:00:00+07:00"),
    ("O108", "C08", "partner", "CONFIRMED", False, 600_000,
     "2026-06-23T09:00:00+07:00"),
    ("O109", "C09", "organic", "REFUNDED", False, None,
     "2026-06-25T10:00:00+07:00"),
    ("O110", "C10", "paid", "COMPLETED", True, 900_000,
     "2026-06-27T09:00:00+07:00"),
    ("O111", "C11", "paid", "COMPLETED", pd.NA, 350_000,
     "2026-06-28T12:00:00+07:00"),
    ("O112", "C12", "organic", "CONFIRMED", False, 200_000,
     "2026-06-30T23:59:00+07:00"),
    ("O113", "C13", "paid", "COMPLETED", False, 1_000_000,
     "2026-07-01T00:00:00+07:00"),
    ("O114", "C14", "organic", "COMPLETED", False, 550_000,
     "2026-05-31T23:59:00+07:00"),
]

columns = [
    "order_id", "customer_id", "channel", "status",
    "is_test", "amount_vnd", "created_at"
]
df = pd.DataFrame(records, columns=columns)

# Dùng kiểu nullable để phân biệt False và chưa biết.
df["is_test"] = pd.array(df["is_test"], dtype="boolean")
df["channel"] = df["channel"].astype("string")
df["status"] = df["status"].astype("string")
df["amount_vnd"] = pd.array(df["amount_vnd"], dtype="Int64")

# Đọc timestamp có offset và thống nhất cùng múi giờ.
df["created_at"] = (
    pd.to_datetime(df["created_at"], utc=True)
      .dt.tz_convert("Asia/Ho_Chi_Minh")
)

assert len(df) == 14
assert df["order_id"].is_unique
print(df.dtypes)
print(df.head(3))
~~~

**Vì sao khai báo kiểu quan trọng?**

- Kiểu **boolean** có khả năng chứa **pd.NA**, không đánh đồng chưa biết với false.
- Kiểu số nguyên mở rộng **Int64** giữ giá trị nguyên và hỗ trợ thiếu tiền.
- Kiểu **string** cho phép sử dụng các phép chọn chuỗi, đồng thời giữ giá trị thiếu.
- Timestamp có múi giờ giúp so sánh với ranh giới kỳ **+07** nhất quán.

Với dữ liệu thật, cần kiểm tra cột tồn tại, trạng thái hợp lệ, đơn vị tiền, mã danh mục và thời điểm trích xuất trước khi chạy phân tích. Kiểu đúng **không tự bảo đảm nghĩa nghiệp vụ đúng**.

## 4. Bốn cách chọn trong pandas: [], .loc, .iloc và .query

### 4.1. Chọn một cột hoặc nhiều cột bằng dấu ngoặc vuông

~~~python
# Một cột: thường là Series.
order_ids = df["order_id"]

# Nhiều cột: DataFrame, thứ tự theo danh sách đã chọn.
overview = df[["order_id", "status", "amount_vnd"]]

print(type(order_ids))
print(type(overview))
~~~

Một cặp ngoặc chọn **một Series**; danh sách tên cột trong hai lớp ngoặc chọn **DataFrame**. Nhầm giữa Series và DataFrame có thể làm các bước JOIN, groupby hoặc xuất báo cáo về sau hoạt động khác dự kiến.

### 4.2. .loc: chọn dòng theo điều kiện và cột theo tên

Cú pháp cơ bản:

~~~python
df.loc[row_selector, column_selector]
~~~

Trong đó:

- **row_selector:** mặt nạ Boolean, danh sách nhãn index hoặc lát cắt theo nhãn.
- **column_selector:** một tên cột, danh sách tên cột hoặc lát cắt theo nhãn.

Ví dụ:

~~~python
organic_only = df.loc[
    df["channel"].eq("organic").fillna(False),
    ["order_id", "status", "amount_vnd"]
]
print(organic_only)
~~~

Đây là lựa chọn nên ưu tiên khi điều kiện nghiệp vụ phức tạp: **dòng nào** và **cột nào** được trình bày cùng một chỗ, dễ đọc và kiểm tra.

### 4.3. .iloc: chọn theo vị trí số nguyên

~~~python
# Ba dòng đầu, và các cột vị trí 0, 2, 5.
sample = df.iloc[0:3, [0, 2, 5]]
print(sample)
~~~

Ở DataFrame được khai báo, các vị trí 0, 2, 5 tương ứng **order_id**, **channel**, **amount_vnd**. **.iloc** dùng vị trí, không dùng tên. Nếu đổi thứ tự cột, cùng chỉ số vị trí có thể chọn cột khác. Vì vậy .iloc phù hợp để xem mẫu theo vị trí, **không nên dựa vào số cột cố định trong pipeline có schema thay đổi**.

Lát cắt vị trí **0:3** lấy các vị trí **0, 1, 2**, không lấy 3. Ngược lại, lát cắt **.loc** theo nhãn thường bao gồm **cả nhãn đầu và nhãn cuối** nếu chúng tồn tại và thứ tự nhãn phù hợp; không áp quy tắc .iloc cho .loc.

### 4.4. .query: cách viết điều kiện gần ngôn ngữ truy vấn

~~~python
# Minh họa trên bảng đã lọc và có cột channel/status.
# Cùng ý nghĩa với phép dùng .loc nếu dữ liệu và kiểu phù hợp.
organic_completed = df.query(
    "channel == 'organic' and status == 'COMPLETED'"
)
print(organic_completed[["order_id", "status"]])
~~~

**.query** hữu ích với điều kiện ngắn nhưng cần lưu ý cú pháp, biến bên ngoài biểu thức, tên cột chứa khoảng trắng và kiểu dữ liệu mở rộng/NA. Với các quy tắc nhạy cảm như cờ test có thể thiếu hoặc nhiều điều kiện cần kiểm tra riêng, **mặt nạ Boolean với .loc thường minh bạch hơn**.

Không nối trực tiếp chuỗi do người dùng nhập vào biểu thức query rồi cho chạy tùy ý. Với bộ lọc do người dùng cung cấp, nên kiểm soát danh sách cột, toán tử và giá trị được chấp nhận trước khi áp dụng.

## 5. Biến điều kiện nghiệp vụ thành mặt nạ Boolean

Một **mặt nạ Boolean** là Series có index thẳng hàng với DataFrame và mỗi phần tử biểu thị dòng có đạt điều kiện hay không.

### 5.1. Khoảng tháng 6 theo giờ Việt Nam

~~~python
start = pd.Timestamp("2026-06-01T00:00:00+07:00")
end = pd.Timestamp("2026-07-01T00:00:00+07:00")

in_june = (
    df["created_at"].ge(start)
    & df["created_at"].lt(end)
)

print(df.loc[in_june, ["order_id", "created_at"]])
assert int(in_june.sum()) == 12
~~~

Hai phép so sánh được đặt trong ngoặc và nối bằng **&**:

\[
\text{in\_june}
=(\text{created\_at}\ge \text{start})
\land(\text{created\_at}<\text{end}).
\]

Khoảng **[start, end)** giúp đơn O112 được giữ và O113 ở **đúng 00:00 ngày 01/07** bị loại. Nếu dùng **≤ end**, ranh giới có thể được đếm ở cả tháng 6 và tháng 7. Nếu dùng **.dt.date** rồi so chuỗi, có nguy cơ mất thông tin múi giờ và giờ/phút.

### 5.2. Phân biệt đơn thật, đơn test và cờ chưa xác định

~~~python
# Chỉ giữ những dòng được xác nhận is_test = False.
known_non_test = df["is_test"].eq(False).fillna(False)

# Hai nhóm kiểm tra riêng trong tháng.
test_in_june = (
    in_june & df["is_test"].eq(True).fillna(False)
)
unknown_test_in_june = (
    in_june & df["is_test"].isna()
)

assert int((in_june & known_non_test).sum()) == 10
assert int(test_in_june.sum()) == 1
assert int(unknown_test_in_june.sum()) == 1

print(df.loc[
    unknown_test_in_june,
    ["order_id", "is_test", "status"]
])
~~~

Những dòng bị thiếu **is_test** không đủ bằng chứng để xếp vào đơn thật. Quy tắc minh họa ở đây là **cách ly và điều tra**, không tự coi NULL = False. Một doanh nghiệp khác có thể có chính sách được phê duyệt để suy từ nguồn bổ sung, nhưng phải mô tả và kiểm chứng nguồn ấy trước.

**Bảng kiểm tra phạm vi:**

| Nhóm đơn tạo trong tháng 6 | Số đơn | order_id liên quan |
| --- | ---: | --- |
| Cờ is_test xác định False | **10** | O101–O109 và O112 |
| Cờ is_test True | **1** | O110 |
| Cờ is_test thiếu | **1** | O111 |
| **Tổng tháng 6** | **12** | 10 + 1 + 1 |

Trong pandas, so sánh trên cột nullable có thể tạo **mặt nạ chứa pd.NA**. Một số thao tác lọc coi NA trong mặt nạ là không được chọn, nhưng **không nên dựa vào hành vi ngầm đó làm chính sách nghiệp vụ**. Ở đây, **.fillna(False)** được dùng **sau khi tách riêng nhóm thiếu**; bản ghi thiếu cờ vẫn được đưa vào báo cáo chất lượng dữ liệu.

## 6. Chọn đồng thời dòng và cột bằng .loc

Danh sách cột được chọn nên vừa đủ cho việc tổng hợp, đối soát và truy vết:

~~~python
selected_columns = [
    "order_id",
    "customer_id",
    "channel",
    "status",
    "amount_vnd",
    "created_at",
]

scoped = df.loc[
    in_june & known_non_test,
    selected_columns
].copy()

assert len(scoped) == 10
assert scoped["order_id"].is_unique
print(scoped)
~~~

Đây là bước nền tảng của quy trình phân tích:

- **Lọc dòng:** đúng kỳ và đúng điều kiện non-test.
- **Chọn cột:** bỏ cột không cần thiết sau khi đã dùng nó cho điều kiện; ví dụ **is_test** không còn trong bảng scoped nhưng vẫn có thể đối soát trên dữ liệu nguồn.
- **.copy():** tạo bảng độc lập để sau này thêm cột phân loại hoặc cột báo cáo mà không sửa nhầm DataFrame gốc.

Nếu cần kiểm toán chi tiết, có thể giữ **is_test** trong selected_columns hoặc lưu bước lọc/mã truy vấn và bảng kiểm tra các bản ghi bị loại. “Chọn ít cột” không có nghĩa bỏ mọi dấu vết khiến kết quả không thể tái lập.

### Dấu ngoặc và thứ tự điều kiện

~~~python
# ĐÚNG: mỗi phép so sánh có dấu ngoặc.
mask = (
    (df["created_at"] >= start)
    & (df["created_at"] < end)
    & df["is_test"].eq(False).fillna(False)
)

good = df.loc[mask, ["order_id", "status"]]
assert len(good) == 10
~~~

**Không dùng** Python **and**/**or** để kết hợp hai Series Boolean; các từ khóa đó cần một giá trị đúng/sai duy nhất, còn Series có nhiều phần tử. Hãy dùng **&**, **|** và **~** với dấu ngoặc khi cần. Không viết biểu thức trộn **&** và so sánh mà bỏ ngoặc tùy tiện vì độ ưu tiên toán tử dễ dẫn tới lỗi hoặc kết quả khác ý định.

## 7. Lọc theo danh sách trạng thái với .isin()

Sau khi đã có **scoped**, ta chỉ chọn các đơn hợp lệ:

~~~python
valid_statuses = ["CONFIRMED", "COMPLETED"]

valid_mask = scoped["status"].isin(valid_statuses)
cancelled_mask = scoped["status"].eq("CANCELLED").fillna(False)

valid_orders = scoped.loc[
    valid_mask,
    ["order_id", "customer_id", "channel",
     "status", "amount_vnd", "created_at"]
].copy()

cancelled_orders = scoped.loc[
    cancelled_mask,
    ["order_id", "customer_id", "channel", "status"]
].copy()

assert len(valid_orders) == 6
assert len(cancelled_orders) == 2

print("Valid:", valid_orders["order_id"].tolist())
print("Cancelled:", cancelled_orders["order_id"].tolist())
~~~

**Kết quả được mong đợi:**

| Nhóm | order_id | Số dòng |
| --- | --- | ---: |
| Hợp lệ | O101, O102, O105, O107, O108, O112 | **6** |
| Hủy | O103, O106 | **2** |
| Khác | O104 (PENDING), O109 (REFUNDED) | **2** |
| **Tổng scoped** |  | **10** |

Đặc biệt, **O107** hợp lệ dù channel bị thiếu; **O109** vẫn thuộc scoped dù amount_vnd bị thiếu. Gọi **scoped.dropna()** ngay trước bước này sẽ **loại nhầm hai đơn**, làm thay đổi KPI mà không có lý do nghiệp vụ.

### .isin thay cho chuỗi so sánh OR

Hai cách dưới đây tương đương về ý nghĩa đối với các trạng thái xác định trong ví dụ:

~~~python
mask_a = scoped["status"].isin(["CONFIRMED", "COMPLETED"])

mask_b = (
    scoped["status"].eq("CONFIRMED")
    | scoped["status"].eq("COMPLETED")
).fillna(False)

assert mask_a.astype(bool).equals(mask_b.astype(bool))
~~~

**.isin** gọn, dễ kiểm tra và phù hợp khi danh sách trạng thái hợp lệ được quản lý như **một cấu hình đã duyệt**. Nhưng nếu nguồn đổi nghĩa CONFIRMED theo thời gian, chỉ sửa danh sách giá trị là chưa đủ; cần quy tắc ngữ nghĩa theo phiên bản.

## 8. Kết hợp AND, OR, NOT trong điều kiện kinh doanh

Ba toán tử quan trọng:

- **& (AND):** giữ dòng khi tất cả điều kiện đều đúng.
- **| (OR):** giữ dòng khi ít nhất một điều kiện đúng.
- **~ (NOT):** đảo mặt nạ Boolean, sau khi xử lý tình huống thiếu theo chính sách.

Ví dụ muốn lấy **đơn hợp lệ từ organic hoặc paid**:

~~~python
main_channels = scoped["channel"].isin(["organic", "paid"])

main_channel_valid = scoped.loc[
    valid_mask & main_channels,
    ["order_id", "channel", "status", "amount_vnd"]
].copy()

assert main_channel_valid["order_id"].tolist() == [
    "O101", "O102", "O105", "O112"
]
~~~

Kết quả có **4** đơn. O107 không được đưa vào phân tích **riêng cho hai kênh đã chọn** vì channel thiếu; O108 ở partner. Tuy vậy, cả O107 và O108 **vẫn nằm trong số đơn hợp lệ toàn nền tảng**.

Nếu thay **&** bằng **|**:

~~~python
broad = scoped.loc[valid_mask | main_channels]
~~~

ý nghĩa trở thành “**hợp lệ HOẶC thuộc organic/paid**”, nên sẽ gồm cả các đơn hủy, pending hoặc refunded thuộc hai kênh. Đây **không** phải câu hỏi “đơn hợp lệ thuộc organic/paid”.

### Phủ định một điều kiện có NULL

Không nên mặc định:

~~~python
# Có thể loại dòng channel thiếu ngoài ý định.
not_paid_ambiguous = scoped.loc[scoped["channel"] != "paid"]
~~~

Với kiểu string nullable, so sánh trên giá trị thiếu có thể trả về NA, nên dòng O107 không được giữ theo cách người dùng tưởng “không phải paid”.

Nếu nghiệp vụ yêu cầu giữ cả những dòng **không phải paid và những dòng chưa rõ kênh**, hãy nêu rõ:

~~~python
not_paid_or_unknown = scoped.loc[
    scoped["channel"].ne("paid").fillna(True)
]

assert "O107" in not_paid_or_unknown["order_id"].tolist()
~~~

Còn nếu yêu cầu **kênh được biết và khác paid**, phải viết:

~~~python
known_not_paid = scoped.loc[
    scoped["channel"].notna()
    & scoped["channel"].ne("paid").fillna(False)
]
~~~

Hai kết quả khác nhau là hợp lý vì **hai định nghĩa kinh doanh khác nhau**, không phải vì pandas “chọn sai”.

## 9. Lọc giá trị số, khoảng thời gian và chuỗi

### 9.1. Số tiền và giá trị thiếu

Ví dụ tìm các đơn hợp lệ có **giá trị ít nhất 500.000 VND**, thuộc **organic hoặc paid**:

~~~python
high_value = scoped["amount_vnd"].ge(500_000).fillna(False)
eligible_channels = scoped["channel"].isin(["organic", "paid"])

priority_orders = scoped.loc[
    valid_mask & high_value & eligible_channels,
    ["order_id", "channel", "amount_vnd"]
]

assert priority_orders["order_id"].tolist() == ["O101", "O105"]
~~~

Điều kiện **ge(500_000)** nghĩa là **≥ 500.000**. O101 có giá trị đúng ngưỡng nên được giữ. O107 cũng có giá trị lớn nhưng channel chưa biết, vì thế không nằm trong danh sách của hai kênh đã chọn.

Không mặc định **fillna(0)** cho số tiền chỉ vì muốn phép so sánh không lỗi. Nếu tiền chưa có, “chưa biết” không đồng nghĩa giá trị kinh tế bằng 0. Ở đây dùng **fillna(False)** trên **kết quả điều kiện chọn**, còn giá trị gốc vẫn được giữ để kiểm tra riêng.

### 9.2. .between và ranh giới khoảng

~~~python
# Chọn đơn có tiền trong [300.000, 800.000], bao gồm cả hai đầu.
medium_value = scoped["amount_vnd"].between(
    300_000, 800_000, inclusive="both"
).fillna(False)

# Cửa sổ ngày tháng thường cần [start, end), loại trừ cuối.
month_mask = (
    df["created_at"].ge(start)
    & df["created_at"].lt(end)
)
~~~

**.between(..., inclusive="both")** bao gồm cả hai đầu theo tham số trên. Với tháng theo \([start,end)\), nên thể hiện chính xác bằng **.ge(start) & .lt(end)** hoặc dùng cấu hình inclusive tương ứng, tránh nhầm sự kiện ở đúng 00:00 đầu tháng kế tiếp.

### 9.3. Điều kiện văn bản

Nếu đội phân tích muốn kiểm tra mã kênh có chữ “organic” mà không phân biệt chữ hoa/thường:

~~~python
organic_text = scoped["channel"].str.contains(
    "organic", case=False, regex=False, na=False
)

print(scoped.loc[organic_text, ["order_id", "channel"]])
~~~

Cách này phù hợp với **tìm chuỗi** khi dữ liệu là nhãn văn bản. Nếu cần nhóm kênh nghiệp vụ chính thức, hãy ưu tiên **bảng mapping mã** được duyệt hoặc **.isin** trên mã chuẩn; tìm từ khóa có thể bắt nhầm mã có tên giống nhau nhưng ý nghĩa khác.

Với văn bản người dùng hoặc mã danh mục có khoảng trắng, có thể chuẩn hóa trong **cột mới**, ví dụ:

~~~python
scoped["channel_clean"] = (
    scoped["channel"].str.strip().str.lower()
)
~~~

Không âm thầm biến đổi mã nguồn nếu cách chuẩn hóa làm thay đổi nghĩa phân khúc; nên giữ **giá trị gốc** và lưu quy tắc mapping.

## 10. Kiểm tra giá trị thiếu trước và sau khi chọn

Ba phép cơ bản:

~~~python
df["channel"].isna()       # True với kênh thiếu
df["amount_vnd"].notna()   # True với tiền có giá trị
df["is_test"].isna()       # True với cờ chưa xác định
~~~

Trong tập scoped đã chọn:

~~~python
missing_summary = scoped[
    ["channel", "status", "amount_vnd"]
].isna().sum()

print(missing_summary)

assert int(missing_summary["channel"]) == 1
assert int(missing_summary["status"]) == 0
assert int(missing_summary["amount_vnd"]) == 1
~~~

Việc dữ liệu có NA **không tự chứng minh dòng phải bị xóa**. Cách xử lý phụ thuộc vào biến đang thiếu:

| Biến thiếu | Ví dụ trong mẫu | Cách xử lý minh họa |
| --- | --- | --- |
| Cờ **is_test** | O111 | Không biết có phải đơn test → chưa vào scoped, điều tra |
| **channel** | O107 | Đơn hợp lệ vẫn tính vào tổng; phân nhóm **unknown** |
| **amount_vnd** | O109 | Giữ đơn trong số lượng; không giả định số tiền bằng 0 |
| **status** | Không có trong mẫu | Giữ nhóm trạng thái chưa xác định, điều tra nguồn |
| **created_at** | Không có trong mẫu | Không thể xác định kỳ một cách tin cậy, cách ly trước khi dùng KPI theo thời gian |

Đặc biệt, **dropna() trên toàn bảng** chỉ nên dùng nếu mọi trường đều cần đầy đủ cho cùng mục đích và việc loại dòng đã được phê duyệt. Trong phân tích kinh doanh, các cột có vai trò khác nhau: thiếu kênh không nhất thiết làm đơn mất tư cách hợp lệ; thiếu cờ test có thể ảnh hưởng tới việc xác định quần thể KPI.

### Điểm kiểm soát khi lấy dữ liệu từ CSV/Excel

Dữ liệu ngoài đời có thể dùng chuỗi **"False"**, **"TRUE"**, số 0/1 hoặc ô trống. Không dùng **bool("False")** để chuẩn hóa: trong Python, chuỗi không rỗng có giá trị True. Nên viết quy tắc parse rõ ràng, kiểm tra mọi giá trị ngoài danh mục và chỉ chuyển sang kiểu nullable Boolean sau khi xác nhận.

## 11. Chọn xong rồi thêm cột: tránh chỉnh sửa dây chuyền

Mẫu dễ gây nhầm:

~~~python
# KHÔNG KHUYẾN KHÍCH: lọc lồng nhau rồi gán.
# scoped[valid_mask]["priority"] = "follow-up"
~~~

Biểu thức trên tạo một đối tượng trung gian; việc gán có thể **không cập nhật nơi người viết định cập nhật**, và ở một số cách vận hành pandas có thể phát sinh cảnh báo hoặc lỗi liên quan **chained assignment**.

Cách rõ ràng hơn:

~~~python
# scoped đã được tạo bằng .copy().
scoped["priority"] = "normal"
scoped.loc[
    valid_mask & scoped["amount_vnd"].ge(500_000).fillna(False),
    "priority"
] = "review"

print(scoped[["order_id", "status", "priority"]])
~~~

Ở đây:

- **scoped** là bảng mới, có thể thêm cột mà không sửa ngầm DataFrame nguồn.
- **.loc[mask, "priority"]** chọn vị trí cần gán **trong một thao tác**.
- Nếu muốn dùng bảng đã lọc độc lập cho downstream, tạo **.copy()** và ghi chú lý do lọc, thay vì dựa vào một view có hành vi chia sẻ bộ nhớ không rõ.

Trong pandas hiện đại, chi tiết **Copy-on-Write** và cảnh báo có thể khác giữa phiên bản, nhưng nguyên tắc kỹ thuật vẫn là: **xác định rõ DataFrame đích và sử dụng phép gán trực tiếp, tránh chained assignment**.

## 12. Đối soát số dòng, tiền và nhóm sau khi lọc

Đây là điểm biến thao tác pandas thành **phân tích có kiểm chứng**.

### 12.1. Tính các KPI cơ bản

~~~python
valid_mask = scoped["status"].isin(["CONFIRMED", "COMPLETED"])
cancelled_mask = scoped["status"].eq("CANCELLED").fillna(False)
other_mask = ~(valid_mask | cancelled_mask)

total_orders = len(scoped)
valid_count = int(valid_mask.sum())
cancelled_count = int(cancelled_mask.sum())
other_count = int(other_mask.sum())

valid_value_vnd = int(
    scoped.loc[valid_mask, "amount_vnd"].sum(min_count=1)
)

valid_share = valid_count / total_orders
cancelled_share_all = cancelled_count / total_orders
cancelled_share_selected = (
    cancelled_count / (valid_count + cancelled_count)
)

assert (total_orders, valid_count, cancelled_count, other_count) == (
    10, 6, 2, 2
)
assert valid_value_vnd == 3_100_000
assert (valid_share, cancelled_share_all) == (0.6, 0.2)
assert cancelled_share_selected == 0.25

print({
    "total_orders": total_orders,
    "valid_orders": valid_count,
    "cancelled_orders": cancelled_count,
    "other_orders": other_count,
    "valid_value_vnd": valid_value_vnd,
})
~~~

**Tổng tiền 3.100.000 VND** là:

\[
500.000+300.000+800.000+700.000+600.000+200.000
=3.100.000\ \text{VND}.
\]

Mẫu số phải được nêu rõ:

- **Tỷ trọng đơn hợp lệ trong tập phân tích:** \(6/10=60\%\).
- **Tỷ trọng hủy trên tất cả đơn trong tập phân tích:** \(2/10=20\%\).
- **Tỷ trọng hủy trong nhóm hợp lệ hoặc hủy:** \(2/(6+2)=25\%\).

Hai tỷ trọng hủy đo **hai quần thể khác nhau**. Không gọi tỷ trọng hủy hiện tại là “xác suất hủy cuối cùng” nếu đơn CONFIRMED và PENDING còn có thể thay đổi trạng thái trong tương lai.

### 12.2. Phân nhóm theo kênh, không đánh mất unknown

~~~python
by_channel = (
    scoped.assign(
        channel_report=scoped["channel"].fillna("unknown"),
        valid_flag=valid_mask.astype("int64"),
        cancelled_flag=cancelled_mask.astype("int64"),
    )
    .groupby("channel_report", dropna=False)
    .agg(
        total_orders=("order_id", "nunique"),
        valid_orders=("valid_flag", "sum"),
        cancelled_orders=("cancelled_flag", "sum"),
    )
    .sort_index()
)

print(by_channel)

assert int(by_channel["total_orders"].sum()) == 10
assert int(by_channel["valid_orders"].sum()) == 6
assert int(by_channel["cancelled_orders"].sum()) == 2
~~~

| channel_report | total_orders | valid_orders | cancelled_orders |
| --- | ---: | ---: | ---: |
| organic | 5 | 3 | 1 |
| paid | 3 | 1 | 1 |
| partner | 1 | 1 | 0 |
| unknown | 1 | 1 | 0 |
| **Tổng** | **10** | **6** | **2** |

**groupby mặc định có thể không hiển thị các nhóm có khóa thiếu**, tùy cách cấu hình và kiểu dữ liệu. Ở đây, **fillna("unknown")** tạo nhãn rõ ràng trên **bản báo cáo**, giữ nguyên tổng 10. Khi số người dùng có thể thuộc nhiều kênh, cộng nhóm không nhất thiết bằng số **khách hàng duy nhất**; phải xác định khóa và quan hệ phân khúc trước.

### 12.3. Kiểm tra bất biến quan trọng

Một số bất biến giúp phát hiện lỗi nhanh:

~~~python
assert len(df) == 14
assert int(in_june.sum()) == 12
assert int(test_in_june.sum()) == 1
assert int(unknown_test_in_june.sum()) == 1
assert len(scoped) == 10
assert scoped["order_id"].is_unique
assert total_orders == valid_count + cancelled_count + other_count

# Không có đơn ngoài tháng 6 trong scoped.
assert scoped["created_at"].ge(start).all()
assert scoped["created_at"].lt(end).all()

# Không có đơn test đã xác nhận lọt vào scoped.
assert not scoped["order_id"].isin(["O110", "O111"]).any()
~~~

Kết quả **PASS** chỉ cho biết dữ liệu thỏa các điều kiện kiểm tra đã viết; không chứng minh định nghĩa nghiệp vụ hoặc dữ liệu nguồn là hoàn toàn đúng. Với dữ liệu thật, còn phải kiểm tra lịch sử status, đối soát với hệ thống nguồn, thời điểm trích xuất, chính sách loại thử nghiệm và các sai lệch do cập nhật dữ liệu muộn.

## 13. Khi chọn dữ liệu để khám phá, kiểm định và dự báo

Thao tác chọn dòng/cột có thể tác động trực tiếp đến kết quả phân tích nâng cao.

### Khám phá dữ liệu (EDA)

Nếu đang muốn mô tả **mọi đơn trong tháng**, không được chỉ chọn đơn COMPLETED rồi công bố đó là cơ cấu **tất cả đơn**. Mẫu đã lọc sẽ có tỷ lệ trạng thái khác bản nguồn. Khi xem phân phối tiền, cần kiểm tra **missingness** và sự thay đổi tỷ trọng kênh trước/sau lọc.

### Phân khúc khách hàng

Nhóm **unknown** thường đáng theo dõi, không nên biến mất khi groupby. Nếu phân khúc dựa trên trạng thái **sau** khi triển khai can thiệp, không thể tự dùng phân khúc ấy làm yếu tố nền để so sánh tác động nhân quả; đó có thể là phân nhóm chịu ảnh hưởng của can thiệp.

### Kiểm định giả thuyết

Ví dụ muốn so giá trị đơn giữa organic và paid: phải chốt tập đơn đủ điều kiện, tình trạng tiền bị thiếu, cách xử lý giá trị ngoại lai và đơn vị độc lập trước kiểm định. Cùng một kết quả p không còn cùng nghĩa nếu một bên lọc **CONFIRMED + COMPLETED**, bên kia chỉ lấy **COMPLETED**.

### Dự báo và tránh rò rỉ thông tin

Nếu mục tiêu là dự báo **ngay khi đơn vừa được tạo** liệu đơn có bị hủy hay không, không được đưa **trạng thái cuối cùng** làm feature ở thời điểm tạo đơn. Trạng thái sau này là thông tin tương lai; việc chọn cột sai sẽ gây **data leakage** và làm mô hình trông tốt hơn thực tế.

Một danh sách cột feature cho mô hình cần căn cứ **thời điểm dự báo**. Chọn cột không chỉ vì chúng có trong DataFrame, mà vì chúng thực sự **đã biết tại thời điểm ra quyết định**.

## 14. Những lỗi phổ biến cần nhận diện

| Cách làm dễ sai | Vấn đề | Cách xử lý |
| --- | --- | --- |
| Chọn dữ liệu cả tháng bằng end inclusive | Đếm đơn đúng 00:00 tháng sau | Dùng khoảng **[start, end)** |
| Dùng **and/or** giữa hai Series | Series không phải một boolean đơn | Dùng **&**, **|** và dấu ngoặc |
| Bỏ ngoặc khi trộn & với so sánh | Khác thứ tự thực hiện mong đợi | Viết từng điều kiện rõ ràng |
| Dùng **df.dropna()** trước khi xác định KPI | Loại O107 và O109 không có căn cứ | Xử lý NA theo từng biến và mục tiêu |
| Gộp cờ is_test thiếu thành False | Cho đơn chưa xác định vào KPI | Báo riêng nhóm thiếu và xác minh nguồn |
| Lọc channel == organic để tính KPI toàn nền tảng | Làm thay đổi quần thể KPI | Tách tổng chung khỏi phân khúc riêng |
| Dùng **.iloc** với vị trí cột cố định | Sai cột khi schema thay đổi | Ưu tiên **.loc** theo tên |
| Lấy **df["order_id"]** nhưng tưởng DataFrame | Nhận Series, ảnh hưởng bước downstream | Dùng **df[["order_id"]]** khi cần DataFrame |
| Gán bằng **df[mask]["col"] = ...** | Chained assignment không rõ đích | Dùng **df.loc[mask, "col"] = ...** |
| Dùng **== None** để tìm NA | Không phải cách đáng tin cho pandas NA | Dùng **.isna()** / **.notna()** |
| Dùng **~(channel == paid)** mà không xử lý NA | Khóa thiếu có thể không được giữ | Quy định rõ unknown có nằm trong kết quả hay không |
| Chọn tiền thiếu bằng fillna(0) vô điều kiện | Đánh đồng “chưa biết” với “0” | Cách ly/kiểm tra; chỉ gán 0 khi nghiệp vụ cho phép |
| SUM tiền mà không kiểm tra đơn vị | Trộn VND và nghìn VND | Chuẩn hóa đơn vị trước |
| Lọc sau khi JOIN 1–n | Một đơn thành nhiều dòng | Tái lập grain một dòng/order_id trước KPI |
| Thống kê tháng theo created_at nhưng gọi “đơn hoàn tất trong tháng” | Sai trục thời gian nghiệp vụ | Ghi rõ tháng theo tạo đơn hay hoàn tất |
| Lọc dữ liệu sau khi xem kết quả rồi mới đặt giả thuyết | Thiên lệch chọn mẫu hoặc kết luận hậu nghiệm | Định trước quy tắc, ghi rõ khám phá |

## 15. Bài tập tự luyện

### Đề bài

Dùng chính **DataFrame df có 14 dòng** ở mục 3. Quy ước chỉ số và đơn vị phân tích vẫn như mục 2.

1. Viết mặt nạ lấy tất cả đơn **được tạo trong tháng 6/2026** theo giờ Việt Nam. Có bao nhiêu dòng?
2. Tách ba nhóm trong tháng 6: **is_test=False**, **is_test=True** và **is_test thiếu**. Mỗi nhóm có bao nhiêu dòng, đơn nào cần kiểm tra nguồn?
3. Tạo DataFrame **scoped** chỉ gồm đơn không phải test đã xác minh; chọn sáu cột order_id, customer_id, channel, status, amount_vnd, created_at. Có bao nhiêu dòng?
4. Chọn các đơn hợp lệ (CONFIRMED hoặc COMPLETED) bằng **.isin** và **.loc**. Nêu danh sách order_id.
5. Chọn các đơn hủy. Tính tỷ trọng hủy trên **toàn bộ scoped** và trong tập **hợp lệ hoặc hủy**.
6. Chọn đơn hợp lệ có giá trị **ít nhất 500.000 VND** và kênh thuộc **organic hoặc paid**. Kết quả gồm những order_id nào?
7. Vì sao **scoped.dropna()** là sai nếu muốn đếm số đơn hợp lệ trên toàn nền tảng?
8. Trong scoped, có bao nhiêu đơn thiếu channel? Nên xử lý thế nào khi báo cáo tổng và khi phân kênh?
9. Câu lệnh sau sai về ý nghĩa ở đâu?

   ~~~python
   df.loc[
       df["created_at"].between(start, end)
       & df["is_test"].eq(False).fillna(False)
   ]
   ~~~

10. Khi xây mô hình dự báo khả năng hủy **tại thời điểm tạo đơn**, vì sao không nên chọn status cuối cùng làm feature?

### Gợi ý tự đối chiếu

1. Dùng **created_at >= start** và **created_at < end**, tổng **12** dòng.
2. Trong tháng 6: **10** đơn False, **1** đơn True (O110), **1** đơn thiếu (O111); O111 cần xác minh.
3. **10** dòng, đúng sáu cột được yêu cầu; dùng **.loc[mask, columns].copy()**.
4. **6** đơn: **O101, O102, O105, O107, O108, O112**.
5. **2** đơn: **O103, O106**. Hủy trên tất cả scoped \(=2/10=20\%\); hủy trong nhóm hợp lệ hoặc hủy \(=2/(6+2)=25\%\).
6. **O101, O105**; O107 đủ giá trị nhưng không thuộc hai kênh đã biết.
7. Vì O107 thiếu channel nhưng **vẫn hợp lệ**; O109 thiếu amount nhưng **vẫn là đơn** trong scoped. Xóa mọi dòng thiếu có thể làm sai mẫu số và phân bố trạng thái.
8. Có **1** đơn thiếu kênh (O107). Vẫn tính vào KPI tổng; báo kênh dưới nhãn **unknown** và điều tra nguồn.
9. **.between(start, end)** theo mặc định thường **bao gồm hai đầu**; sẽ dễ đưa đơn O113 ở đúng đầu tháng 7 vào tháng 6 nếu cờ test là False. Phải dùng **.ge(start) & .lt(end)** hoặc khai báo inclusive phù hợp.
10. Vì **status cuối** là thông tin chưa biết khi tạo đơn; đưa vào feature gây **rò rỉ thông tin tương lai**, khiến kết quả dự báo offline không phản ánh khả năng dùng thực tế.

## 16. Checklist chọn dòng và cột có thể tái sử dụng

~~~text
MỤC TIÊU
[ ] Câu hỏi kinh doanh và KPI đã có định nghĩa bằng văn bản.
[ ] Đơn vị phân tích và grain dữ liệu đã xác định rõ.
[ ] Cửa sổ thời gian, múi giờ và timestamp dùng để lọc đã chốt.

ĐIỀU KIỆN DÒNG
[ ] Có mặt nạ riêng cho từng điều kiện, đặt tên dễ hiểu.
[ ] Dùng &, |, ~ và dấu ngoặc đúng; không dùng and/or giữa Series.
[ ] Dùng isin cho tập mã có định nghĩa; kiểm tra mã lạ.
[ ] Phân biệt cờ False/True/NA và xử lý có căn cứ.
[ ] Chọn khoảng [start, end) khi báo cáo theo kỳ.
[ ] Không dropna toàn bảng khi mỗi cột có vai trò khác nhau.

CHỌN CỘT VÀ BIẾN ĐỔI
[ ] Dùng loc để chọn đồng thời dòng/cột theo tên.
[ ] Không phụ thuộc vị trí iloc nếu schema có thể đổi.
[ ] Giữ những cột cần cho KPI, đối soát và truy vết.
[ ] Dùng copy và loc khi gán, tránh chained assignment.
[ ] Giữ nguyên dữ liệu gốc, chuẩn hóa vào cột mới khi cần.

KIỂM TRA VÀ DIỄN GIẢI
[ ] Đối soát số dòng nguồn, số dòng từng nhóm bị loại.
[ ] Kiểm tra order_id duy nhất và trạng thái đủ phân loại.
[ ] Tổng theo nhóm khớp tổng chung nếu các nhóm loại trừ nhau.
[ ] Kiểm tra đơn vị, tiền thiếu và cách tính tử số/mẫu số.
[ ] Không suy kết luận nhân quả từ so sánh phân khúc mô tả.
[ ] Nếu dự báo, chỉ chọn feature đã biết ở thời điểm dự báo.
[ ] Có ghi phiên bản dữ liệu và quy tắc lọc để tái lập.
~~~

**Ghi nhớ:** Trong pandas, **chọn dòng và cột theo điều kiện nghiệp vụ** là bước quyết định **ai hoặc giao dịch nào được đưa vào phép đo**. Hãy chốt định nghĩa trước, dựng mặt nạ minh bạch, chọn bằng **.loc**, xử lý NA theo từng biến, đối soát số dòng và giữ bảng kết quả độc lập khi cần biến đổi tiếp. Một bộ lọc đúng giúp những phân tích, kiểm định và dự báo phía sau có căn cứ hơn; một bộ lọc sai có thể khiến toàn bộ kết luận bị lệch.
