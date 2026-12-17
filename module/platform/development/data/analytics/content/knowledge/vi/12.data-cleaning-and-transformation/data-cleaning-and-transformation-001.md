# Chuẩn hóa tên cột, kiểu dữ liệu và đơn vị đo

Cùng một đơn thuê thiết bị có thể xuất hiện trong ba nguồn dữ liệu với các trường `"Mã đơn "`, `"booking_id"` và `"Order Code"`; thời lượng thuê được ghi bằng **giờ** ở nguồn này nhưng bằng **ngày** ở nguồn khác; phí giao hàng ghi bằng **VND** hoặc **nghìn VND**. Nếu ghép bảng và tính KPI ngay, chương trình có thể vẫn chạy mà số liệu sai do không thống nhất **tên trường, ý nghĩa kiểu và đơn vị**.

Bài học thuộc chương **Làm sạch và biến đổi** trong học phần **DATA_ANALYTICS**. Học phần hướng đến việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Ở bài này, ta xây dựng một quy trình **chuẩn hóa có thể tái lập và kiểm chứng**, thay vì chỉ đổi vài tên cột cho đẹp.

**Nguyên tắc trung tâm:** *chuẩn hóa không phải đoán ý nghĩa*. Việc đổi `"Phí giao"` thành `delivery_fee_vnd` chỉ đúng nếu biết dữ liệu gốc đang ghi bằng đơn vị nào, một dòng đại diện cho điều gì, và giá trị thiếu hoặc bất thường được xử lý ra sao.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **đổi tên cột**, **chuyển kiểu**, **chuyển đơn vị đo** và **làm sạch giá trị nghiệp vụ**.
2. Xây dựng bảng ánh xạ từ tên nguồn sang **tên chuẩn**, kiểm tra cột thiếu, cột lạ và **va chạm tên sau chuẩn hóa**.
3. Giữ mã định danh dạng chuỗi; kiểm tra và chuyển đúng kiểu số, thời gian, danh mục, không tự biến lỗi thành giá trị hợp lệ.
4. Chuyển đổi có kiểm soát giữa **giờ/ngày**, **mét/km**, **VND/nghìn VND** trên cơ sở quy tắc được công nhận.
5. Sử dụng `pandas`, `Decimal` và các kiểm tra số học để tránh mất dấu thập phân, tràn số, làm tròn và đánh tráo đơn vị.
6. Tạo **báo cáo lỗi cấp bản ghi**, vùng dữ liệu cách ly và bộ kiểm tra đối soát trước/sau chuẩn hóa.
7. Giải thích vì sao việc chuẩn hóa ảnh hưởng trực tiếp tới KPI, phân khúc, dự báo và khả năng kết hợp dữ liệu.

## 2. Chuẩn hóa thực sự cần giải quyết những gì?

Ba thao tác cốt lõi được phân biệt như sau:

| Thành phần | Câu hỏi | Ví dụ dữ liệu thô | Kết quả mong muốn |
|---|---|---|---|
| **Tên cột** | Cột này diễn đạt thuộc tính gì? | `" Mã Đơn "`, `"Mã đơn"` | `booking_id` theo hợp đồng |
| **Kiểu dữ liệu** | Giá trị được biểu diễn và tính toán bằng kiểu nào? | `"000101"`, `"1,5"`, `"2026-11-01 09:00"` | Mã dạng string; số chính xác; timestamp có múi giờ |
| **Đơn vị đo** | Đại lượng này tính theo đơn vị nào? | `1,5 km`; `35 nghìn VND` | `1500 m`; `35000 VND` |

Ngoài ra phải kiểm tra **ý nghĩa nghiệp vụ**. Ví dụ:

- `created_at` là **thời điểm tạo đơn**, không nhất thiết là **thời điểm thanh toán**.
- `rental_days` có thể nghĩa là **ngày lịch thuê**, không nhất thiết là khoảng thời gian dài đúng 24 giờ.
- `daily_rate` và `total_amount` đều là tiền nhưng một trường có đơn vị **VND/ngày**, trường kia **VND/đơn**. Không được coi chúng là cùng đơn vị chỉ vì cùng loại số.
- `user_id` và `booking_id` đều có thể chứa chữ số nhưng là **khóa định danh**, không dùng phép cộng hoặc lấy trung bình.

Chuẩn hóa thành công có nghĩa là sau khi xử lý, mọi người biết **dữ liệu mới được tạo bằng quy tắc nào**, **giá trị nào chưa thể chuẩn hóa**, và **số liệu quan trọng có còn đúng**.

### 2.1. Luồng làm sạch có kiểm soát

~~~mermaid
flowchart TD
    A["Nguồn và hợp đồng dữ liệu"] --> B["Giữ bản raw bất biến"]
    B --> C["Ánh xạ tên cột, kiểm schema"]
    C --> D{"Có tên lạ, trùng, thiếu?"}
    D -- "Có" --> X["Chặn schema, hỏi chủ nguồn"]
    D -- "Không" --> E["Parse kiểu theo quy ước locale"]
    E --> F["Kiểm giá trị thiếu, sai cú pháp và miền"]
    F --> G["Chuyển đơn vị bằng hệ số được duyệt"]
    G --> H{"Chuyển được và còn chính xác?"}
    H -- "Không" --> Q["Cách ly bản ghi + mã lỗi"]
    H -- "Có" --> I["Dữ liệu chuẩn + kiểm tra đối soát"]
    I --> J["Phân tích KPI / mô hình / báo cáo"]
    Q --> R["Sửa tại nguồn và chạy kiểm tra lại"]
    X --> R
~~~

Nên tách **bản nguồn (raw)** khỏi **bản đã chuẩn hóa (canonical/clean)**; không ghi đè raw để che mất nguyên nhân lỗi. Chuẩn hóa là một phép biến đổi có thể **theo dõi phiên bản** và chạy lại, không phải thao tác sửa thủ công khó kiểm chứng.

## 3. Định nghĩa data contract trước khi biến đổi

Ta dùng ví dụ một nền tảng cho thuê thiết bị có thông tin về đơn, thời lượng, khoảng cách giao và phí giao. **Toàn bộ dữ liệu trong bài đều giả định để thực hành**, không phải quy định hay số liệu của doanh nghiệp thực.

Mỗi dòng tương ứng **một đơn thuê**, có `booking_id` duy nhất. Dữ liệu nguồn dùng giờ Việt Nam, phí có thể ghi bằng VND hoặc nghìn VND, khoảng cách có thể ghi bằng m hoặc km.

### 3.1. Tên trường đích và ý nghĩa

| Tên cột chuẩn | Kiểu logic | Đơn vị chuẩn | Kiểm tra quan trọng |
|---|---|---|---|
| `booking_id` | Chuỗi định danh | Không áp dụng | Đúng 6 chữ số ASCII, giữ số 0 đầu, duy nhất |
| `ordered_at_utc` | Timestamp có timezone UTC | Thời điểm tuyệt đối | Parse ngày địa phương theo format, chuyển đúng timezone |
| `duration_hours` | Số nguyên nullable trong bước xử lý; bản cuối không thiếu | Giờ | Từ trên 0 đến tối đa 720 giờ trong ví dụ |
| `distance_m` | Số nguyên nullable trong bước xử lý; bản cuối không thiếu | Mét | Từ 0 đến 100.000 m trong ví dụ |
| `delivery_fee_vnd` | Số nguyên nullable trong bước xử lý; bản cuối không thiếu | VND | Từ 0 đến 10.000.000 VND trong ví dụ |
| `channel` | Danh mục | `app`, `web`, `partner` | Chỉ nhận các nhãn đã được duyệt |

**Giả định quan trọng về đơn vị:**

- Một `ngày` thuê được quy ước bằng **24 giờ liên tục**; một `giờ` bằng 1 giờ. Quy ước này **không tự đúng** đối với hợp đồng thuê theo ngày lịch, đêm lưu trú hoặc ca sử dụng. Nếu nghiệp vụ tính theo lịch, cần mô hình khác thay vì nhân 24.
- `1 km = 1000 m` là quy đổi độ dài.
- `1 nghìn VND = 1000 VND`. Đây là thay đổi **bội số hiển thị của cùng đồng tiền**, **không phải đổi tiền tệ theo tỷ giá**.
- Các khoảng giá trị trong bảng chỉ là ngưỡng **minh họa**. Hệ thống thật cần xác nhận với chủ nghiệp vụ và chú ý các trường hợp ngoại lệ hợp lệ.
- Các chuỗi thời gian nguồn có dạng `YYYY-MM-DD HH:MM`, múi giờ `Asia/Ho_Chi_Minh`, rồi được chuyển về UTC; không tự coi chuỗi chưa có múi giờ là UTC.

### 3.2. Những thông tin hợp đồng không được bỏ qua

Một data contract sử dụng được phải nêu rõ: **nguồn phát hành**, **đơn vị bản ghi (grain)**, **khóa**, **tên cột chuẩn**, **kiểu logic**, **đơn vị đo**, **cách ghi thiếu**, **miền giá trị**, **múi giờ**, **phiên bản ánh xạ**, **quy tắc xử lý lỗi**, **người sở hữu** và **thời điểm có hiệu lực**.

Nếu hai nguồn dùng tên `"Phí giao"` nhưng một nguồn tính phí **trước giảm giá** và nguồn kia tính **phí khách thực trả**, chỉ đổi cả hai thành `delivery_fee_vnd` là không đủ. Phải xác định chúng có thật sự cùng **ý nghĩa và thời điểm ghi nhận** hay không.

## 4. Chuẩn hóa tên cột: dễ đọc nhưng không được đánh tráo ý nghĩa

### 4.1. Quy tắc đặt tên được đề xuất

Một bộ tên chuẩn nên:

- Dùng `snake_case`, không dấu, có ý nghĩa rõ: `booking_id`, `ordered_at_utc`, `delivery_fee_vnd`.
- Ghi đơn vị trong tên đại lượng khi hữu ích: `distance_m`, `duration_hours`, `weight_kg`.
- Phân biệt thời điểm sự kiện: `ordered_at_utc`, `paid_at_utc`, `refunded_at_utc`.
- Tránh tên mơ hồ như `value`, `date`, `price` khi có nhiều trường tương tự.
- Dùng từ vựng nhất quán giữa bảng, tránh `customer_id` ở một bảng nhưng `client_number` ở bảng khác nếu hai trường thực sự là một định danh.

Đây là **quy ước đặt tên**, không phải lý do để tự động suy nghĩa mọi chuỗi đầu vào.

### 4.2. Bảng ánh xạ từ nguồn tới chuẩn

| Header nguồn (đã bỏ khoảng trắng thừa) | Cột trung gian | Cột chuẩn cuối khi đã kiểm tra |
|---|---|---|
| `Mã đơn` | `booking_id` | `booking_id` |
| `Thời điểm đặt` | `ordered_at_local` | `ordered_at_utc` |
| `Thời lượng` + `Đơn vị thuê` | `duration_value`, `duration_unit` | `duration_hours` |
| `Khoảng cách giao` + `Đơn vị khoảng cách` | `distance_value`, `distance_unit` | `distance_m` |
| `Phí giao` + `Đơn vị phí` | `delivery_fee_value`, `fee_unit` | `delivery_fee_vnd` |
| `Kênh` | `channel` | `channel` |

Như vậy, **một đại lượng chuẩn có thể cần hai cột nguồn**: giá trị và đơn vị. Không đổi `"Phí giao"` trực tiếp thành `delivery_fee_vnd` trước khi biết một dòng ghi VND hay nghìn VND.

### 4.3. Va chạm tên sau chuẩn hóa

Giả sử file có hai header `"Mã đơn"` và `" Mã Đơn "`. Sau `strip()` và chuyển chữ thường, cả hai có thể trở thành **cùng một khóa**. Nếu cứ đổi tên và lấy cột đầu tiên, dữ liệu còn lại có thể bị bỏ qua hoặc ghép sai.

Quy trình an toàn:

1. Lưu danh sách tên cột gốc cùng thứ tự và phiên bản nguồn.
2. Chuẩn hóa **hình thức header** để tìm trong bảng ánh xạ đã duyệt.
3. Kiểm tra **tên đầu vào chưa nhận diện**, **tên chuẩn bị thiếu** và **tên chuẩn bị trùng**.
4. Chặn hoặc yêu cầu xác nhận khi có xung đột; **không tự lấy “cột gần giống nhất”**.

Với CSV, một số công cụ đọc có thể **tự thêm hậu tố** khi header trùng trước khi DataFrame được tạo. Kiểm tra `df.columns.is_unique` trên DataFrame chỉ phản ánh tên **sau khi đọc**; nếu cần kiểm toán trùng header gốc, phải kiểm tra tầng đọc/ingest.

## 5. Chuẩn hóa kiểu dữ liệu: phải bảo toàn thông tin

### 5.1. Định danh là chuỗi, không phải số

Mã đơn `"000101"` không phải số lượng. Nếu chuyển sang số nguyên, nó trở thành `101`, mất ba số 0 ở đầu. Khi JOIN bảng thanh toán theo mã đơn gốc, liên kết có thể thất bại.

~~~python
import pandas as pd

booking_ids = pd.Series(["000101", "000102"], dtype="string")

print(booking_ids.tolist())           # ['000101', '000102']
print(booking_ids.astype("int64"))    # 101, 102: không còn giá trị mã ban đầu
~~~

**Không tự chuyển mã thành số chỉ vì mọi ký tự đều là chữ số**. Khi đọc CSV, nên khai báo cột định danh là string nếu có thể; số 0 đã bị Excel loại bỏ trước khi xuất CSV thường không tự phục hồi được.

### 5.2. Số nguyên, số thực và số tiền

| Tình huống | Kiểu phù hợp | Lưu ý |
|---|---|---|
| Số lượng đơn nguyên | `int64` hoặc pandas `Int64` nếu có missing | Kiểm tra phạm vi và giá trị âm |
| Khoảng cách cần độ lẻ | `Decimal`, số nguyên ở đơn vị nhỏ nhất hoặc float theo dung sai | Không làm tròn khi chưa có quy tắc |
| Tiền nguyên VND | `int64` hoặc `Int64` sau khi xác thực | Chú ý tràn số khi cộng nhiều bản ghi |
| Tiền có phần thập phân | `Decimal` hoặc kiểu decimal chính xác ở kho dữ liệu | Không xem float là biểu diễn tiền tuyệt đối chính xác |
| Tỷ lệ thống kê | `float64` thường phù hợp | Xử lý mẫu số 0 và missing |
| Mã định danh | `string` | Không thể dùng dtype số như một cách tiết kiệm bộ nhớ an toàn |

CSV chứa `"1,5"` có thể nghĩa là **1,5** theo định dạng dấu phẩy thập phân. Nhưng chuỗi `"1,500"` ở nguồn khác lại có thể nghĩa là **một nghìn năm trăm**. **Không được tự đoán locale** bằng cách xóa mọi dấu phẩy.

Đối với ví dụ này, ta quy định **dấu phẩy là dấu thập phân, không có dấu phân cách hàng nghìn**. Chuỗi `"1,5"` sẽ được parse thành `Decimal("1.5")`. Chuỗi `"1.500"` phải bị từ chối theo quy tắc nguồn của ví dụ; muốn nhận nó cần cập nhật hợp đồng và hàm parse.

### 5.3. Giữ rõ missing và giá trị sai kiểu

- `pd.NA`: chưa biết/thiếu, khi dùng các dtype nullable của pandas.
- `None`: giá trị Python thường gặp trong cấu trúc thô.
- `NaT`: thời điểm thiếu hoặc parse không hợp lệ sau khi chuyển datetime.
- `"hai"`: **chuỗi sai cú pháp số**, không được biến thành 2 nếu không có mapping chính thức.
- `"0"`: **giá trị số 0 hợp lệ về cú pháp**, chỉ đúng nghiệp vụ nếu miền cho phép.

Khi dùng `pd.to_numeric(errors="coerce")`, các giá trị không chuyển được có thể thành missing. Nó giúp nhận diện lỗi nhưng **không giải thích nguồn gốc lỗi** nếu không giữ chuỗi ban đầu và cờ kiểm tra. Tuyệt đối không tự `fillna(0)` cho số tiền hoặc thời lượng khi chưa có căn cứ.

### 5.4. Thời điểm địa phương và UTC

Một thời điểm `2026-11-01 09:00` tại Việt Nam tương ứng `2026-11-01 02:00 UTC`. Nếu coi chuỗi nguồn là UTC rồi chuyển sang Việt Nam, kết quả sai **7 giờ** và có thể đổi ngày phân tích.

~~~python
import pandas as pd

s = pd.Series(["2026-11-01 09:00"], dtype="string")
local_time = pd.to_datetime(
    s, format="%Y-%m-%d %H:%M", errors="raise"
).dt.tz_localize("Asia/Ho_Chi_Minh")

utc_time = local_time.dt.tz_convert("UTC")
print(utc_time.iloc[0])
# 2026-11-01 02:00:00+00:00
~~~

`tz_localize()` **gắn** múi giờ cho timestamp chưa có timezone; `tz_convert()` **đổi cách hiển thị cùng thời điểm tuyệt đối** sang múi giờ khác. Với dữ liệu từ nhiều quốc gia có giờ mùa hè, cần quy định xử lý thời điểm **không tồn tại** hoặc **bị lặp**; đừng tự chọn múi giờ chỉ từ vị trí người chạy notebook.

## 6. Chuẩn hóa đơn vị: phép biến đổi có ngữ nghĩa

Việc quy đổi cần **giá trị**, **đơn vị gốc**, **hệ số**, **đơn vị đích** và **quy tắc làm tròn** nếu phát sinh phần lẻ.

### 6.1. Đơn vị thời lượng

Ví dụ quy ước thuê theo giờ liên tục:

\[
\text{duration\_hours} =
\begin{cases}
\text{duration\_value}\times 24, & \text{nếu đơn vị là ngày},\\
\text{duration\_value}, & \text{nếu đơn vị là giờ}.
\end{cases}
\]

Ví dụ `2 ngày = 48 giờ`; `1,5 ngày = 36 giờ`. Nếu thuê theo **ngày lịch** (ví dụ tính phí theo ngày nhận/trả), phép quy đổi 24 có thể **không mô tả đúng thời lượng tính tiền**. Khi đó nên giữ riêng trường ngày bắt đầu/kết thúc, quy tắc tính ngày và đơn vị định giá, thay vì ép thành giờ chỉ vì tiện tính toán.

### 6.2. Khoảng cách

\[
\text{distance\_m} =
\begin{cases}
\text{distance\_value}\times 1000, & \text{nếu đơn vị là km},\\
\text{distance\_value}, & \text{nếu đơn vị là m}.
\end{cases}
\]

Ví dụ `1,5 km = 1500 m`; `750 m = 750 m`. Nếu một nguồn dùng **mile (mi)** nhưng hợp đồng chưa công nhận đơn vị này, không tự đoán rằng **mi** là `m` hoặc `km` và cũng không im lặng bỏ bản ghi. Cần cập nhật bảng hệ số sau khi chủ nguồn xác nhận ý nghĩa.

### 6.3. Tiền và bội số đơn vị

\[
\text{delivery\_fee\_vnd} =
\begin{cases}
\text{delivery\_fee\_value}\times 1000, & \text{nếu đơn vị là nghìn VND},\\
\text{delivery\_fee\_value}, & \text{nếu đơn vị là VND}.
\end{cases}
\]

Ví dụ `35 nghìn VND = 35.000 VND` và `40.000 VND = 40.000 VND`. **Không nhập hai giá trị “35” và “40.000” cùng một cột fee_vnd trước khi chuẩn hóa đơn vị.**

Nếu gặp USD và VND, đó là **chuyển đổi tiền tệ** cần **tỷ giá, loại tỷ giá, thời điểm hiệu lực và quy tắc kế toán**, không thể xử lý bằng bảng bội số 1.000 đơn giản.

### 6.4. Kiểm tra độ chính xác và phạm vi

Nếu đơn vị chuẩn là **số nguyên mét** nhưng nguồn có `1,2345 km`, phép quy đổi cho **1234,5 m**. Không được âm thầm ép `int(Decimal("1234.5"))` thành 1234 m. Có ba lựa chọn tùy yêu cầu:

- Lưu **decimal mét** để giữ độ lẻ.
- Chọn đơn vị nhỏ hơn, ví dụ **milimét**, nếu đã thỏa thuận.
- Làm tròn theo **quy tắc chính thức**, ghi độ chính xác và mức thay đổi.

Trong ví dụ thực hành, chỉ những giá trị đổi ra **số nguyên theo đơn vị chuẩn** mới được đưa vào DataFrame kết quả. Những giá trị còn phần lẻ phải báo lỗi, không ép xuống số nguyên.

## 7. Bộ dữ liệu thực hành xuyên suốt

Dữ liệu nguồn có **8 đơn giả định**, với tên cột tiếng Việt không thống nhất về viết hoa và khoảng trắng. Các giá trị dưới đây là văn bản như khi xuất CSV; nguồn dùng dấu phẩy thập phân.

| Mã đơn | Thời điểm đặt (giờ VN) | Thời lượng | Đơn vị thuê | Khoảng cách giao | Đơn vị khoảng cách | Phí giao | Đơn vị phí | Kênh |
|---|---|---:|---|---:|---|---:|---|---|
| 000101 | 2026-11-01 09:00 | 2 | ngày | 1,5 | km | 35 | nghìn VND | App |
| 000102 | 2026-11-01 10:30 | 48 | giờ | 750 | m | 40000 | VND | WEB |
| 000103 | 2026-11-02 14:00 | 1,5 | ngày | 2 | km | 50 | nghìn VND | web |
| 000104 | 2026-11-02 16:00 | 24 | giờ | 1250 | m | 45 | nghìn VND | Partner |
| 000105 | 2026-11-03 09:15 | **−1** | giờ | 0,5 | km | 0 | VND | App |
| 000106 | 2026-11-03 11:45 | 1 | **tuần** | 3 | km | 70 | nghìn VND | web |
| 000107 | 2026-11-04 08:00 | **hai** | ngày | 2 | **mi** | 60 | nghìn VND | App |
| 000108 | **2026-11-31 08:00** | 2 | giờ | 1 | km | 20 | VND | App |

Các vấn đề đã cài có chủ đích:

- **000105:** `-1` giờ đúng cú pháp số nhưng sai miền thời lượng dương.
- **000106:** `tuần` chưa nằm trong tập đơn vị thời gian đã được phê duyệt.
- **000107:** `hai` sai định dạng số và `mi` là đơn vị khoảng cách chưa được hỗ trợ.
- **000108:** ngày 31/11/2026 không tồn tại, nên sai timestamp.
- Các nhãn kênh `App`, `WEB`, `Partner` khác chữ hoa/thường nhưng có thể chuẩn hóa theo bảng giá trị `app/web/partner` đã duyệt.

**Bốn dòng 000101–000104 là các dòng hợp lệ theo hợp đồng giả định này.** Kết quả được dùng để đối soát mã ở mục sau, không phải lý do để xóa vĩnh viễn bốn dòng lỗi còn lại.

### 7.1. Giá trị kỳ vọng của bốn dòng hợp lệ

| booking_id | ordered_at_utc | duration_hours | distance_m | delivery_fee_vnd | channel |
|---|---|---:|---:|---:|---|
| 000101 | 2026-11-01 02:00 UTC | 48 | 1500 | 35000 | app |
| 000102 | 2026-11-01 03:30 UTC | 48 | 750 | 40000 | web |
| 000103 | 2026-11-02 07:00 UTC | 36 | 2000 | 50000 | web |
| 000104 | 2026-11-02 09:00 UTC | 24 | 1250 | 45000 | partner |
| **Tổng số đo** | | **156 giờ** | **5500 m** | **170000 VND** | |

Cách tính:

\[
48+48+36+24=156\text{ giờ}
\]

\[
1500+750+2000+1250=5500\text{ m}
\]

\[
35000+40000+50000+45000=170000\text{ VND}.
\]

Đây là **tổng trên bốn dòng đạt quy tắc**, không phải tổng của toàn bộ tám đơn nguồn. Không kết luận 170.000 VND là tổng phí giao toàn hệ thống trong kỳ nếu bốn dòng khác đang bị cách ly.

## 8. Python thực hành: từ bản raw đến DataFrame chuẩn

Đoạn mã sau **tự chứa**, chỉ cần Python có `pandas`; `decimal`, `re` và `unicodedata` thuộc thư viện chuẩn. Để người học tự đối chiếu, bài minh họa trong bộ nhớ, không yêu cầu tải file.

### 8.1. Nạp dữ liệu dạng chuỗi, giữ nguyên nguồn

~~~python
import re
import unicodedata
from decimal import Decimal

import pandas as pd

raw = pd.DataFrame({
    " Mã Đơn ": [
        "000101", "000102", "000103", "000104",
        "000105", "000106", "000107", "000108",
    ],
    "Thời điểm đặt": [
        "2026-11-01 09:00", "2026-11-01 10:30",
        "2026-11-02 14:00", "2026-11-02 16:00",
        "2026-11-03 09:15", "2026-11-03 11:45",
        "2026-11-04 08:00", "2026-11-31 08:00",
    ],
    "Thời lượng": [
        "2", "48", "1,5", "24", "-1", "1", "hai", "2",
    ],
    "Đơn vị thuê": [
        "ngày", "giờ", "ngày", "giờ",
        "giờ", "tuần", "ngày", "giờ",
    ],
    "Khoảng cách giao": [
        "1,5", "750", "2", "1250",
        "0,5", "3", "2", "1",
    ],
    "Đơn vị khoảng cách": [
        "km", "m", "km", "m", "km", "km", "mi", "km",
    ],
    "Phí giao": [
        "35", "40000", "50", "45", "0", "70", "60", "20",
    ],
    "Đơn vị phí": [
        "nghìn VND", "VND", "nghìn VND", "nghìn VND",
        "VND", "nghìn VND", "nghìn VND", "VND",
    ],
    "Kênh": [
        "App", " WEB ", "web", "Partner",
        "App", "web", "App", "App",
    ],
}, dtype="string")

# Không sửa dữ liệu raw. Một dòng = một đơn trong ví dụ.
assert raw.shape == (8, 9)
print(raw.columns.tolist())
~~~

Việc dùng `dtype="string"` lúc đầu giúp giữ `booking_id` với số 0 đầu và những chuỗi không thể parse, chẳng hạn `"hai"`. Ở nguồn CSV thật, giá trị thập phân có dấu phẩy phải được **đặt trong dấu nháy theo chuẩn CSV** khi delimiter là dấu phẩy, hoặc file phải dùng delimiter khác đã xác nhận; nếu không, file có thể bị lệch cột ngay từ khi đọc.

### 8.2. Ánh xạ tên cột và chặn xung đột schema

~~~python
HEADER_MAP = {
    "mã đơn": "booking_id",
    "thời điểm đặt": "ordered_at_local",
    "thời lượng": "duration_value",
    "đơn vị thuê": "duration_unit",
    "khoảng cách giao": "distance_value",
    "đơn vị khoảng cách": "distance_unit",
    "phí giao": "delivery_fee_value",
    "đơn vị phí": "fee_unit",
    "kênh": "channel",
}

def normalize_header(label):
    # NFKC + bỏ khoảng trắng dư + casefold cho việc tra bảng mapping.
    label = unicodedata.normalize("NFKC", str(label))
    return re.sub(r"\s+", " ", label.strip()).casefold()

if not raw.columns.is_unique:
    raise ValueError("Tên cột trong DataFrame bị trùng")

mapped = [
    HEADER_MAP.get(normalize_header(col))
    for col in raw.columns
]

if any(name is None for name in mapped):
    unknown = [
        col for col, name in zip(raw.columns, mapped)
        if name is None
    ]
    raise ValueError(f"Header chưa có ánh xạ: {unknown}")

if len(set(mapped)) != len(mapped):
    raise ValueError("Nhiều cột nguồn trỏ tới cùng một tên chuẩn")

expected = set(HEADER_MAP.values())
if set(mapped) != expected:
    raise ValueError(
        f"Thiếu={sorted(expected - set(mapped))}; "
        f"thừa={sorted(set(mapped) - expected)}"
    )

data = raw.copy(deep=True)
data.columns = mapped
data = data.reset_index(drop=True)

print(data.columns.tolist())
# ['booking_id', 'ordered_at_local', 'duration_value',
#  'duration_unit', 'distance_value', 'distance_unit',
#  'delivery_fee_value', 'fee_unit', 'channel']
~~~

Hàm `normalize_header` chỉ xử lý **hình thức viết header**, không tự chuyển một header lạ thành trường gần giống nhất. Bảng `HEADER_MAP` mới là nơi diễn đạt **quyết định nghiệp vụ về sự tương ứng** của các trường.

Nên duy trì phiên bản của bảng ánh xạ. Khi nguồn đổi `"Phí giao"` thành `"Phí sau giảm"`, không được tự chấp nhận là cùng dữ liệu nếu chưa rõ ý nghĩa.

### 8.3. Parse thời gian có timezone và giá trị số chính xác

~~~python
# Chuỗi giờ Việt Nam, định dạng được quy định rõ.
local_naive = pd.to_datetime(
    data["ordered_at_local"],
    format="%Y-%m-%d %H:%M",
    errors="coerce",
)

ordered_at_utc = (
    local_naive.dt.tz_localize("Asia/Ho_Chi_Minh")
    .dt.tz_convert("UTC")
)

# Chỉ nhận số nguyên hoặc số thập phân dùng dấu phẩy.
# Không nhận dấu chấm phân cách hàng nghìn hoặc đơn vị kèm theo.
DECIMAL_COMMA = re.compile(r"[+-]?[0-9]+(?:,[0-9]+)?")

def parse_decimal_comma(value):
    if pd.isna(value):
        return None
    text = str(value).strip()
    if not DECIMAL_COMMA.fullmatch(text):
        return None
    return Decimal(text.replace(",", "."))

numeric_fields = [
    "duration_value",
    "distance_value",
    "delivery_fee_value",
]

parsed = {
    name: [parse_decimal_comma(v) for v in data[name]]
    for name in numeric_fields
}

assert parsed["duration_value"][2] == Decimal("1.5")
assert parsed["duration_value"][6] is None  # 'hai'
assert pd.isna(ordered_at_utc.iloc[7])      # 31/11 không hợp lệ
~~~

Ở bước này, `parse_decimal_comma` trả `None` khi đầu vào trống hoặc không đúng cú pháp; sau đó **báo mã lỗi dựa trên giá trị gốc**. Không nên xóa dấu phẩy bằng `replace(",", "")` vì `"1,5"` sẽ thành `15`, làm thời lượng và khoảng cách tăng mười lần.

### 8.4. Định nghĩa phép đổi đơn vị từ bảng hệ số được duyệt

~~~python
DURATION_FACTORS = {
    "giờ": Decimal("1"),
    "ngày": Decimal("24"),
}
DISTANCE_FACTORS = {
    "m": Decimal("1"),
    "km": Decimal("1000"),
}
FEE_FACTORS = {
    "vnd": Decimal("1"),
    "nghìn vnd": Decimal("1000"),
}

SPECS = [
    ("duration_value", "duration_unit",
     "duration_hours", DURATION_FACTORS),
    ("distance_value", "distance_unit",
     "distance_m", DISTANCE_FACTORS),
    ("delivery_fee_value", "fee_unit",
     "delivery_fee_vnd", FEE_FACTORS),
]

def normalize_unit(text):
    if pd.isna(text):
        return None
    return re.sub(r"\s+", " ", str(text).strip()).casefold()

normalized = {
    target: [None] * len(data)
    for _, _, target, _ in SPECS
}

errors = {i: [] for i in data.index}

# Khóa đơn: phải giữ kiểu chuỗi, đúng định dạng và duy nhất.
duplicate_ids = data["booking_id"].duplicated(keep=False)
allowed_channels = {"app", "web", "partner"}
channel = data["channel"].str.strip().str.casefold()

for i in data.index:
    booking = data.at[i, "booking_id"]

    if pd.isna(booking) or not re.fullmatch(
        r"[0-9]{6}", str(booking)
    ):
        errors[i].append("booking_id:invalid_format")
    if bool(duplicate_ids.loc[i]):
        errors[i].append("booking_id:duplicate")

    if pd.isna(ordered_at_utc.iloc[i]):
        errors[i].append("ordered_at_local:invalid_datetime")
    if pd.isna(channel.iloc[i]) or channel.iloc[i] not in allowed_channels:
        errors[i].append("channel:unknown")

    for value_col, unit_col, target_col, factors in SPECS:
        value = parsed[value_col][i]
        unit = normalize_unit(data.at[i, unit_col])

        if value is None:
            errors[i].append(f"{value_col}:missing_or_invalid")
        if unit not in factors:
            errors[i].append(f"{unit_col}:unsupported_unit")

        if value is not None and unit in factors:
            converted = value * factors[unit]
            normalized[target_col][i] = converted

            # Không được âm thầm cắt bỏ phần thập phân.
            if converted != converted.to_integral_value():
                errors[i].append(f"{target_col}:fractional_result")

            if target_col == "duration_hours":
                if not Decimal("0") < converted <= Decimal("720"):
                    errors[i].append("duration_hours:out_of_range")
            elif target_col == "distance_m":
                if not Decimal("0") <= converted <= Decimal("100000"):
                    errors[i].append("distance_m:out_of_range")
            elif target_col == "delivery_fee_vnd":
                if not Decimal("0") <= converted <= Decimal("10000000"):
                    errors[i].append("delivery_fee_vnd:out_of_range")

# Một bản ghi có thể mang nhiều mã lỗi khác nhau.
report = data[["booking_id"]].copy()
report["error_codes"] = [
    ", ".join(errors[i]) for i in data.index
]
report["valid"] = report["error_codes"].eq("")

print(report.to_string(index=False))
print("Dòng hợp lệ:", int(report["valid"].sum()))  # 4
print("Dòng cần xử lý:", int((~report["valid"]).sum()))  # 4
~~~

**Kết quả báo lỗi mong đợi:**

| booking_id | valid | Lỗi được báo |
|---|---|---|
| 000101 | True | Không |
| 000102 | True | Không |
| 000103 | True | Không |
| 000104 | True | Không |
| 000105 | False | `duration_hours:out_of_range` |
| 000106 | False | `duration_unit:unsupported_unit` |
| 000107 | False | `duration_value:missing_or_invalid`, `distance_unit:unsupported_unit` |
| 000108 | False | `ordered_at_local:invalid_datetime` |

Với nguồn lớn, cần thêm kiểm tra **giới hạn số nguyên 64-bit**, số lượng chữ số thập phân và độ phức tạp của định dạng nguồn trước khi chuyển sang `int64`. Bảng hệ số trong mã là **hợp đồng của ví dụ**, không tự động áp dụng cho mọi loại hợp đồng thuê.

### 8.5. Chỉ tạo DataFrame chuẩn từ các dòng đạt kiểm tra

~~~python
good = report.index[report["valid"]]

clean = pd.DataFrame(index=good)
clean["booking_id"] = data.loc[good, "booking_id"]
clean["ordered_at_utc"] = ordered_at_utc.loc[good]

for target in normalized:
    # Đã kiểm tra converted là số nguyên, đúng miền.
    clean[target] = pd.array(
        [int(normalized[target][i]) for i in good],
        dtype="Int64",
    )

clean["channel"] = pd.Categorical(
    channel.loc[good],
    categories=["app", "web", "partner"],
    ordered=False,
)
clean = clean.reset_index(drop=True)

# Dữ liệu lỗi vẫn còn nguyên tại raw và trong report.
quarantine_raw = raw.loc[~report["valid"]].copy()

assert len(raw) == 8
assert len(clean) == 4
assert len(quarantine_raw) == 4
assert clean["booking_id"].tolist() == [
    "000101", "000102", "000103", "000104"
]
assert clean["duration_hours"].sum() == 156
assert clean["distance_m"].sum() == 5500
assert clean["delivery_fee_vnd"].sum() == 170000

print(clean.to_string(index=False))
~~~

**Giải thích kết quả:**

- `booking_id` giữ **đủ sáu ký tự** và số 0 đầu.
- `ordered_at_utc` là timestamp UTC, không còn là chuỗi giờ địa phương chưa xác định.
- `duration_hours`, `distance_m`, `delivery_fee_vnd` là các cột định lượng có **đơn vị chuẩn được ghi ngay trong tên**.
- `channel` là danh mục có ba giá trị đã duyệt, tránh nhập các biến thể `WEB`, `web`, ` Web ` thành các nhóm khác nhau.
- Các dòng **không đạt quy tắc** vẫn có thể truy về `raw` và mã lỗi, không bị sửa thành 0 hoặc bỏ đi trong im lặng.

**Cảnh báo về phép tính tổng:** các tổng kiểm tra 156 giờ, 5500 m và 170000 VND chỉ thuộc **bốn bản ghi hợp lệ của bài tập**. Nếu dòng lỗi chứa phần chi phí lớn, loại chúng có thể gây thiên lệch nghiêm trọng. Không được suy rộng tổng đó cho cả tám đơn.

## 9. Khác biệt giữa làm sạch cú pháp và làm sạch ngữ nghĩa

Một thao tác có thể đúng về kỹ thuật nhưng sai về kinh doanh.

| Dữ liệu | Làm sạch cú pháp | Vẫn cần xác nhận nghiệp vụ |
|---|---|---|
| `" WEB "` | `strip()` và `casefold()` thành `web` | `WEB` có thật cùng kênh với `web` hay là mã hệ thống khác? |
| `"1,5"` | Parse theo dấu phẩy thập phân thành `Decimal("1.5")` | Giá trị này là ngày thuê, giờ thuê hay khoảng cách? |
| `"35"` trong phí | Parse ra số 35 | Đơn vị là VND hay nghìn VND; đã trừ khuyến mãi chưa? |
| `2026-11-01 09:00` | Parse ngày/giờ có định dạng | Là giờ địa phương nào, ngày tạo hay ngày thanh toán? |
| `"000101"` | Giữ string | Khóa có duy nhất theo từng hệ thống hay cả nền tảng? |
| `"mi"` trong khoảng cách | Có thể nhận biết chuỗi `mi` | Chủ nguồn có xác nhận là mile và có chấp nhận chuyển sang mét không? |

Tương tự, cột `price_vnd` có kiểu số đúng chưa chắc đo **doanh thu thực thu**. Nếu đó là giá niêm yết trước giảm giá, không nên đổi tên thành `revenue_vnd` chỉ vì muốn dùng cho báo cáo.

### 9.1. Đừng dùng heuristic để sửa những giá trị có nhiều cách diễn giải

Những quy tắc như “nếu số dưới 100 thì là nghìn VND; số lớn hơn là VND” có thể tạo lỗi rất khó phát hiện. **Mức giá không xác định đơn vị**. Mỗi bản ghi hoặc mỗi nguồn cần có đơn vị được quy định rõ và một bảng ánh xạ có hiệu lực.

Tương tự, chuỗi ngày `01/02/2026` có thể là **ngày 1 tháng 2** hoặc **ngày 2 tháng 1** tùy locale. Nếu không biết định dạng nguồn, **đừng để pandas tự suy đoán** rồi dùng ngày đó làm cohort.

## 10. Khi chuẩn hóa cần thêm đối soát nào?

Một bản kiểm tra đạt yêu cầu không chỉ xác minh đoạn mã chạy xong mà còn đánh giá các **bất biến**:

| Bất biến / kiểm tra | Kết quả mong đợi | Ý nghĩa |
|---|---|---|
| **Số dòng nguồn** | `len(raw) = 8` | Bảo toàn dữ liệu gốc |
| **Dòng đạt + dòng cách ly** | `4 + 4 = 8` | Mọi dòng có trạng thái xử lý rõ ràng |
| **Khóa không đổi** | `000101` vẫn là `000101` | Không mất số 0, không sai JOIN |
| **Datetime theo múi giờ đúng** | `09:00 VN → 02:00 UTC` | Đúng cùng thời điểm tuyệt đối |
| **Đơn vị đúng** | `1,5 km → 1500 m`; `35 nghìn VND → 35000 VND` | Không nhầm hệ số 1000 |
| **Độ chính xác** | Không còn phần lẻ trước khi đổi sang integer | Không bị cắt số hoặc làm tròn ngầm |
| **Tổng trong phạm vi hợp lệ** | 156 giờ, 5500 m, 170000 VND | Đối soát phép biến đổi |
| **Dữ liệu lỗi có dấu vết** | Bản raw, khóa dòng, mã lỗi và batch | Có thể sửa tại nguồn và chạy lại |
| **Schema đích ổn định** | Tên/kiểu/đơn vị đúng hợp đồng | Báo cáo và mô hình không thay cách hiểu |

Đối soát **tổng giá trị tiền** không thể thay thế việc đối soát **từng giao dịch**. Hai lỗi trái dấu có thể bù trừ làm tổng đúng. Nên lấy mẫu kiểm tra từng dòng, xác nhận khóa, cùng thời điểm, hệ số và quy tắc làm tròn.

### 10.1. Mẫu số và thiên lệch khi loại dữ liệu

Nếu chỉ công bố tổng phí giao của bốn dòng hợp lệ, cần nói rõ: **4/8 đơn có dữ liệu đạt yêu cầu**, tức **50%** số đơn nguồn trong ví dụ. Không gọi 170000 VND là tổng phí giao của cả tám đơn.

Với dữ liệu thật, các dòng lỗi có thể tập trung ở một kênh hoặc loại thiết bị. Khi so sánh KPI theo kênh, phải báo tỷ lệ lỗi **theo từng nhóm**. Nếu nhóm giá cao có nhiều lỗi chuẩn hóa, loại chúng có thể làm trung bình chi phí giảm giả tạo.

### 10.2. Những trường hợp cần chặn ở cấp batch

Không phải lỗi nào cũng chỉ cách ly được một dòng. Ví dụ:

- Thiếu cột đơn vị phí của **toàn lô**, khiến không biết giá trị nào dùng VND và giá trị nào dùng nghìn VND.
- Có **hai header** cùng ánh xạ vào `booking_id`, không xác định cột nào là mã chính thức.
- Nguồn âm thầm thay quy tắc ngày thuê từ 24 giờ sang **ngày lịch**.
- Phần lớn timestamp không có múi giờ, nguồn không xác nhận được khu vực.
- Kiểu số thay đổi từ số tiền sang chuỗi kèm ký hiệu không thể parse an toàn.

Khi đó có thể phải **chặn sử dụng cả batch** cho KPI liên quan, báo chủ dữ liệu và chỉ công bố lại sau khi đủ thông tin; tiếp tục nạp raw để phục vụ điều tra là một quyết định kỹ thuật riêng.

## 11. Chuẩn hóa có tính lặp lại và quản lý phiên bản

Một pipeline nên cho cùng một kết quả khi chạy lại **trên cùng dữ liệu nguồn, cùng hợp đồng và cùng phiên bản mã**. Tính chất này thường được gọi là **khả năng tái lập** hoặc tính ổn định của phép biến đổi.

**Không được áp dụng chuyển đơn vị hai lần.** Nếu đã có `delivery_fee_vnd = 35000`, chạy lại phép nhân 1000 vì tưởng nó vẫn là “35 nghìn VND” sẽ thành **35.000.000 VND**. Cách bảo vệ:

1. Đặt tên rõ cho **cột nguồn** (`delivery_fee_value`, `fee_unit`) và **cột chuẩn** (`delivery_fee_vnd`).
2. Chạy chuyển đổi từ **raw** hoặc lớp trung gian có schema định nghĩa, không lấy output chuẩn làm input thô.
3. Ghi **version** của mapping, đơn vị và ngưỡng kiểm tra.
4. Dùng kiểm thử dữ liệu mẫu và đối soát các trường hợp biên khi thay đổi công thức.
5. Khi quy ước thay đổi, xem xét ảnh hưởng tới **chuỗi KPI lịch sử** và kế hoạch tái tính nếu cần.

### 11.1. Schema drift và phiên bản định nghĩa

Nguồn có thể đổi `"Kênh"` thành `"Nguồn đặt"`, thêm `"social"`, chuyển từ `km` sang `m` hoặc thay định nghĩa phí. Với mỗi thay đổi, cần hỏi:

- Đây là **thay đổi tên**, **kiểu**, **đơn vị** hay **ngữ nghĩa**?
- Thay đổi có tương thích với bộ dữ liệu và mô hình cũ không?
- Ai phê duyệt ánh xạ mới; ngày hiệu lực nào?
- Có cần tái xử lý các batch trước và ghi phiên bản kết quả không?

Có thể coi việc thêm một cột **tùy chọn** là tương thích nếu hợp đồng cho phép, nhưng xóa trường đơn vị khi bản thân giá trị vẫn có thể ghi bằng nhiều đơn vị là thay đổi nghiêm trọng.

### 11.2. Xuất dữ liệu và đọc lại

CSV thường **không lưu metadata kiểu** đầy đủ; sau khi xuất rồi nạp lại, một cột `booking_id` có thể bị suy thành số, cột thời gian mất múi giờ hoặc kiểu category trở về chuỗi.

Với dữ liệu chuyển giao giữa hệ thống, nên cung cấp **data contract** đi kèm, dùng định dạng lưu kiểu phù hợp (ví dụ Parquet với engine tương thích) và **kiểm tra schema cùng giá trị sau round-trip**. Ngay cả khi dùng Parquet, vẫn phải xác minh rằng hệ thống nhận hiểu đúng timezone, số nguyên nullable và đơn vị đo.

## 12. Ứng dụng vào DATA_ANALYTICS

### 12.1. KPI và phân khúc

Giả sử muốn so sánh **phí giao bình quân theo kênh đặt**. Nếu không đổi `35 nghìn VND` thành `35000 VND`, bảng trung bình sẽ coi 35 nhỏ hơn 40000 một nghìn lần và cho kết luận sai. Nếu không chuẩn hóa `App` và `app`, cùng một kênh có thể bị tách thành hai nhóm.

Tuy nhiên, dù đã chuẩn hóa, không nên tính trung bình trên bốn dòng hợp lệ rồi coi nó đại diện cho toàn bộ tám dòng. Cần báo số quan sát, tỷ lệ lỗi, miền giá trị và xem liệu dữ liệu cách ly có tập trung ở một phân khúc.

### 12.2. Kiểm định giả thuyết

Nếu muốn kiểm định nhóm thuê qua app có thời lượng dài hơn nhóm qua web không, mọi giá trị thời lượng phải ở **cùng đơn vị**. So `2 ngày` với `48 giờ` như số 2 và 48 sẽ tạo ra khác biệt giả.

Ngoài thống nhất đơn vị, cần kiểm tra phân phối, cỡ mẫu, dữ liệu lỗi, nguyên nhân thiếu và giả định thống kê. **Chuẩn hóa không thay thế thiết kế kiểm định**.

### 12.3. Dự báo

Mô hình dự báo có thể gặp sự cố nếu dữ liệu huấn luyện dùng `distance_m` còn dữ liệu dự đoán mới dùng `distance_km`, dù cả hai cột đều có dtype float. Đây là **schema/semantic drift** gây sai dự báo có hệ thống.

Nên bảo đảm pipeline tiền xử lý cho train và inference dùng **cùng hợp đồng đơn vị**; biến thời gian tại thời điểm dự báo chỉ được tính từ dữ liệu đã sẵn có, tránh rò rỉ thông tin tương lai.

### 12.4. Đánh giá tác động

Một thay đổi chính sách giảm phí giao có thể đồng thời thay định nghĩa cột phí ở nguồn. Nếu nhóm phân tích so KPI trước/sau mà không kiểm tra hợp đồng giá trị và đơn vị, sự thay đổi đo lường có thể bị nhầm thành **tác động của chính sách**. Trước khi suy luận nhân quả, phải xác định phép đo tương đương giữa các giai đoạn và thiết kế đối chứng hợp lệ.

## 13. Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Đổi mọi tên cột sang chữ thường rồi dùng ngay | Hai cột khác nhau có thể va chạm; tên có thể mơ hồ | Dùng ánh xạ được duyệt, phát hiện cột thiếu/lạ/trùng |
| Đổi `price` thành `revenue` vì đều là tiền | Đánh tráo giá niêm yết với tiền thực thu | Chốt định nghĩa nghiệp vụ trước khi đổi |
| Đọc `"000101"` thành số 101 | Mất mã định danh, sai JOIN | Giữ ID là string ngay từ đầu |
| Xóa mọi dấu phẩy trước khi parse số | `1,5` thành `15` | Xác nhận locale và parse theo quy tắc cụ thể |
| Dùng `float32` cho tiền cần đối soát | Có thể mất độ chính xác | Integer theo đơn vị tiền hoặc Decimal chính xác |
| Thay lỗi parse bằng 0 | Biến “không biết” thành 0 | Báo lỗi, cách ly và xác minh nguồn |
| Nhân mọi giá trị tiền với 1000 | Trộn VND với nghìn VND | Đổi theo **đơn vị của từng bản ghi/nguồn** |
| Cho rằng `1 ngày = 24 giờ` trong mọi hợp đồng | Sai thời lượng hoặc phí thuê theo ngày lịch | Xác nhận cách tính thời lượng nghiệp vụ |
| Tự gộp `mi` vào `m` | Sai đơn vị lớn | Chặn đơn vị chưa duyệt và hỏi chủ nguồn |
| Chỉ ép `int()` sau khi đổi đơn vị | Cắt phần lẻ âm thầm | Kiểm tra chính xác/đặt quy tắc làm tròn |
| Gắn timezone UTC cho giờ Việt Nam | Lệch 7 giờ, sai ngày/tháng | Localize giờ nguồn rồi convert UTC |
| Tự loại dòng lỗi khỏi KPI | Mất mẫu và tạo thiên lệch chọn mẫu | Báo tỷ lệ lỗi, đánh giá ảnh hưởng, lưu quarantine |
| Chạy phép đổi đơn vị hai lần | Chi phí có thể tăng giả 1000 lần | Tách schema raw/canonical, không đổi trên output |
| Chỉ đối chiếu tổng | Lỗi trái chiều có thể bù nhau | Đối chiếu cấp bản ghi, khóa và nhóm |
| Thêm mapping khi không ghi phiên bản | KPI trước/sau có thể không so được | Quản lý phiên bản và ngày hiệu lực |

## 14. Bài tập thực hành

### Đề bài

Dùng **tám đơn giả định ở mục 7** và đúng quy tắc data contract trong bài. Không cần tải thêm dữ liệu.

1. **Tên cột:** vì sao nên ánh xạ `" Mã Đơn "` sang `booking_id` nhưng không nên tự động gộp hai cột cùng ánh xạ vào tên này?
2. **Định danh:** nếu `"000101"` được chuyển thành số nguyên `101`, những phép JOIN/đối soát nào có thể sai?
3. **Kiểu số:** chuỗi `"1,5"` trong nguồn được hiểu như thế nào theo quy ước bài học? Vì sao `replace(",", "")` không phù hợp?
4. **Thời gian:** thời điểm `2026-11-01 09:00` tại Việt Nam tương ứng thời điểm UTC nào? Phân biệt `tz_localize` và `tz_convert`.
5. **Đơn vị thời lượng:** đổi `2 ngày`, `48 giờ`, `1,5 ngày` và `24 giờ` thành giờ; tính tổng.
6. **Khoảng cách:** tính tổng mét giao hàng của bốn dòng hợp lệ. Nếu nguồn có `1,2345 km`, phải làm gì nếu cột đích yêu cầu **số nguyên mét**?
7. **Phí giao:** chuẩn hóa `35 nghìn VND`, `40000 VND`, `50 nghìn VND`, `45 nghìn VND`; tính tổng.
8. **Lỗi dữ liệu:** chỉ ra bốn dòng cần xử lý và phân biệt **sai cú pháp**, **sai miền**, **đơn vị chưa hỗ trợ**, **ngày không hợp lệ**.
9. **Phạm vi KPI:** có thể kết luận tổng phí giao của cả tám đơn là 170000 VND không? Nêu mẫu số và rủi ro.
10. **Quy tắc nghiệp vụ:** khi nào `1 ngày = 24 giờ` không phản ánh đúng hợp đồng thuê, dù phép nhân toán học là đúng?
11. **Tính ổn định:** nếu chạy lại phép chuẩn hóa phí trên cột đã là `delivery_fee_vnd`, lỗi nào có thể xảy ra? Thiết kế cách ngăn lỗi.
12. **Ánh xạ mới:** nếu nguồn bổ sung đơn vị `mi` với nghĩa mile đã xác nhận, cần cập nhật gì trước khi sử dụng? Có nên sửa thẳng raw không?
13. **Viết code:** viết câu lệnh pandas để kiểm tra `booking_id` trùng và tổng số dòng đã giữ lại sau khi lọc hợp lệ.
14. **Đánh giá tác động:** một KPI phí giao giảm mạnh ngay khi chuyển nguồn dữ liệu. Ngoài hiệu quả vận hành, những khác biệt về schema, đơn vị và mẫu số nào cần kiểm tra trước khi kết luận?

### Gợi ý tự đối chiếu

1. Ánh xạ được duyệt bảo đảm ý nghĩa rõ; hai cột cùng tên chuẩn có thể là dữ liệu xung đột, không được tự chọn một cột.
2. Mất số 0 có thể khiến không khớp `booking_id` với đơn của hệ thống khác hoặc làm việc đối soát không thể truy về giao dịch gốc.
3. Theo quy ước dấu phẩy thập phân, `"1,5" = 1.5`. Xóa dấu phẩy làm thành 15, sai gấp mười lần.
4. `2026-11-01 02:00 UTC`. `tz_localize` gắn múi giờ cho thời điểm chưa timezone; `tz_convert` chuyển cùng thời điểm tuyệt đối sang múi giờ khác.
5. Lần lượt **48, 48, 36, 24 giờ**, tổng **156 giờ** theo giả định 1 ngày = 24 giờ.
6. **1500 + 750 + 2000 + 1250 = 5500 m**. Với 1234,5 m, phải giữ kiểu decimal/đơn vị nhỏ hơn hoặc áp dụng quy tắc làm tròn được duyệt; không tự cắt phần lẻ.
7. **35000 + 40000 + 50000 + 45000 = 170000 VND**.
8. **000105:** −1 giờ sai miền. **000106:** tuần chưa hỗ trợ. **000107:** `"hai"` sai định dạng số, `mi` là đơn vị chưa được duyệt. **000108:** 31/11 là ngày không tồn tại.
9. **Không**. Chỉ có **4/8 đơn** đủ điều kiện tính theo quy tắc bài học; bốn đơn cách ly có thể chứa phí lớn hoặc khác cơ cấu.
10. Khi tính theo **ngày lịch, qua đêm, ca, kỳ thanh toán** hoặc chính sách khác không tương đương 24 giờ.
11. Nhân thêm 1000 làm khoản phí tăng sai. Cần schema raw/canonical tách biệt, quy trình chỉ nhận input raw đúng phiên bản và kiểm tra đơn vị trước khi đổi.
12. Xác nhận `mi` có nghĩa mile, thêm hệ số chính xác và quy tắc độ chính xác vào data contract, cập nhật mapping/test và phiên bản; không sửa raw.
13. Ví dụ `data["booking_id"].duplicated(keep=False).sum()` để đếm dòng có khóa lặp, và `len(clean)` để đếm dòng được giữ (được **4** trong ví dụ).
14. Kiểm tra xem nguồn mới dùng VND hay nghìn VND, phí trước/sau khuyến mãi, thời điểm cập nhật, cột bị đổi ý nghĩa, bản ghi thiếu/lỗi và mẫu số/phân khúc có đổi không. Không suy tác động nhân quả từ thay đổi số đo.

## 15. Checklist trước khi bàn giao bảng đã chuẩn hóa

- [ ] Đã xác nhận **nguồn**, **một dòng đại diện cho gì** và khóa định danh.
- [ ] Có bản raw bất biến, thông tin batch và phiên bản quy tắc biến đổi.
- [ ] Có bảng ánh xạ từ tên nguồn đến tên chuẩn do nghiệp vụ chấp thuận.
- [ ] Đã phát hiện tên thiếu, tên lạ, tên trùng và **va chạm sau chuẩn hóa**.
- [ ] Tên cột chuẩn diễn đạt rõ **ý nghĩa, đơn vị và thời điểm** khi cần.
- [ ] Đã phân biệt mã định danh dạng chuỗi với đại lượng số; không mất số 0 đầu.
- [ ] Đã xác nhận locale số: dấu thập phân, dấu phân nhóm, tiền tệ và kiểu số.
- [ ] Có cờ cho giá trị **thiếu, không parse được và sai miền**.
- [ ] Đã chọn timezone nguồn và cách đổi về UTC đúng.
- [ ] Mỗi phép đổi đơn vị có **đơn vị gốc, hệ số, đơn vị đích và owner**.
- [ ] Không tự quy đổi đơn vị chưa được công nhận hoặc nhập nhằng về nghiệp vụ.
- [ ] Kiểm tra phạm vi, độ chính xác và quy tắc làm tròn trước khi ép integer.
- [ ] Có nhật ký lỗi và chính sách **fail/quarantine/warn**.
- [ ] Có đối soát **số dòng, khóa, giá trị mẫu và tổng** trong đúng phạm vi.
- [ ] Có báo tỷ lệ dòng bị cách ly và đánh giá thiên lệch có thể xảy ra.
- [ ] Phân biệt chỉ số kỹ thuật/giá trị trước giảm với doanh thu, lợi nhuận thực tế.
- [ ] Pipeline không đổi đơn vị lần hai khi chạy lại; có test với các trường hợp biên.
- [ ] Dữ liệu khi xuất–đọc lại vẫn giữ ý nghĩa dtype, timezone, đơn vị và khóa.
- [ ] Người dùng biết phiên bản schema, khoảng thời gian, dữ liệu chưa đủ và giới hạn áp dụng.

**Ghi nhớ:** chuẩn hóa có giá trị khi **giữ đúng ý nghĩa** của dữ liệu, không chỉ khi các cột có tên đẹp và dtype giống nhau. Tên cột cần ánh xạ có kiểm soát; kiểu dữ liệu cần giữ định danh, missing và độ chính xác; đơn vị đo cần hệ số và ngữ nghĩa rõ ràng. Hãy giữ raw, gắn cờ những trường hợp không chắc chắn, đối soát trước/sau và chỉ dùng dữ liệu đã đạt quy tắc cho quyết định kinh doanh phù hợp.
