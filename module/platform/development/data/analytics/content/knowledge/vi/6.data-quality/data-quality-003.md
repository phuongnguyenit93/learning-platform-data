# Phát hiện bản ghi trùng và quy tắc chọn bản ghi đại diện

> **Nguyên tắc:** Trước khi loại bản ghi trùng, phải xác định **một bản ghi đại diện cho điều gì**: một khách hàng, một đơn đặt chỗ, một sự kiện, hay trạng thái mới nhất của một đơn. Sau đó mới quyết định bản ghi nào thực sự trùng và quy tắc giữ bản ghi nào. Không xóa các bản ghi chỉ vì chúng có vài trường giống nhau.

Trong chương **Chất lượng dữ liệu** của module **DATA_ANALYTICS**, mục tiêu là chuẩn bị dữ liệu đáng tin để chuyển câu hỏi kinh doanh thành kế hoạch phân tích. Python hoặc R có thể giúp khám phá và làm sạch dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo. Nhưng nếu bản ghi trùng khiến số đơn bị đếm nhiều lần hoặc người dùng bị gộp sai, mọi phân tích và khuyến nghị tiếp theo đều có thể lệch. Bài học này tập trung vào **phát hiện bản ghi trùng, phân biệt trùng thật với bản ghi hợp lệ, chọn bản ghi đại diện có thể giải thích và kiểm chứng kết quả sau xử lý**.

Sau bài này, người học có thể: định nghĩa đúng đơn vị quan sát (*grain*), phân loại các kiểu trùng, thiết kế khóa nhóm, đưa ra quy tắc chọn bản ghi đại diện có thứ tự ưu tiên, xử lý trường hợp xung đột, viết mã Python/pandas minh họa và lập kiểm tra chất lượng để tránh tái phát.

## 1. “Trùng” luôn phụ thuộc vào câu hỏi kinh doanh và grain

Một nguồn dữ liệu có thể lưu nhiều dòng cùng `booking_id` vì nó ghi **lịch sử thay đổi trạng thái**. Trong bảng lịch sử sự kiện, các dòng đó có thể hoàn toàn hợp lệ. Nhưng với bảng báo cáo “một dòng trên mỗi đơn đặt chỗ ở trạng thái hiện tại”, chúng không thể cùng xuất hiện như các đơn khác nhau.

| Câu hỏi kinh doanh | Grain đúng | Điều có thể bị xem là trùng |
|---|---|---|
| “Có bao nhiêu thông điệp xác nhận được hệ thống gửi?” | Một thông điệp phát ra (`message_id`) | Chỉ trùng khi cùng thông điệp bị lưu lặp do quy trình nạp dữ liệu; nhiều thông điệp khác nhau là có thật. |
| “Có bao nhiêu lần trạng thái đặt chỗ thay đổi?” | Một sự kiện thay đổi trạng thái (`event_id`) | Cùng một sự kiện được gửi lại nhiều lần do retry là trùng kỹ thuật. |
| “Có bao nhiêu đơn được xác nhận?” | Một đơn hợp lệ (`booking_id`), có quy tắc trạng thái/thời gian | Nhiều dòng cùng đơn không được đếm thành nhiều đơn, nhưng cần xét ý nghĩa sự kiện lịch sử. |
| “Trạng thái hiện tại của từng đơn là gì?” | Một trạng thái đại diện trên mỗi `booking_id` tại thời điểm chốt dữ liệu | Phải chọn trạng thái có hiệu lực mới nhất, không cộng tất cả snapshot cũ. |
| “Một khách có bao nhiêu lần đặt chỗ?” | Một khách, kèm tập các đơn khác nhau | Hai đơn của cùng `customer_id` vẫn là **hai đơn hợp lệ**. |
| “Có bao nhiêu khách hàng duy nhất?” | Một thực thể khách hàng | Hai `customer_id` có thể là một người trong thực tế, nhưng cần bằng chứng nhận diện và quy tắc gộp riêng. |

**Quy tắc bắt buộc:** Ghi rõ “một dòng đại diện cho X” trước khi dùng `drop_duplicates()`, `DISTINCT` hay `ROW_NUMBER()`.

### Ba nhóm hiện tượng thường bị gọi chung là “duplicate”

1. **Bản sao kỹ thuật (*exact/event duplicate*):** Cùng `event_id` và cùng nội dung nghiệp vụ xuất hiện nhiều lần vì retry, ghi đúp hoặc nạp lại batch. Thường có thể loại bản sao ở lớp chuẩn hóa, nếu ID và payload đã được kiểm chứng.
2. **Nhiều phiên bản hợp lệ của một thực thể (*multiple versions*):** Cùng `booking_id` nhưng có sự kiện `PENDING → CONFIRMED → CANCELLED`. Đây là **lịch sử hợp lệ**. Chỉ cần chọn đại diện khi xây bảng trạng thái tại một thời điểm; không xóa lịch sử gốc.
3. **Bản ghi gần giống (*near duplicate/entity resolution*):** Hai khách có họ tên, số điện thoại hoặc địa chỉ tương tự, nhưng khác khóa. Có thể là cùng người, cũng có thể là hai người hoặc một khách có hai đơn riêng. Chỉ gộp khi có quy tắc nhận diện và mức tin cậy phù hợp; trường hợp không chắc chắn phải đưa vào kiểm tra.

Một bảng có `COUNT(*) > COUNT(DISTINCT booking_id)` **không tự động là bảng có dữ liệu hỏng**. Đây chỉ là tín hiệu rằng số dòng lớn hơn số khóa và cần kiểm tra xem điều đó có trái với grain dự kiến không.

## 2. Vì sao phát hiện trùng phải xảy ra trước khi tính KPI?

Giả sử ứng dụng cho thuê muốn tính **số đặt chỗ mới xác nhận**. Nếu dùng `COUNT(*)` trên bảng sự kiện, một lần xác nhận được gửi lại hai lần sẽ tạo ra **hai dòng**, khiến số đặt chỗ bị thổi phồng. Nếu dùng `COUNT(DISTINCT booking_id)` mà bỏ qua trạng thái hoặc kỳ đo, đơn đã hủy, đơn thử nghiệm hoặc đơn của tháng khác vẫn có thể bị tính.

Hệ quả không chỉ dừng ở tổng số:

- **Tỷ lệ chuyển đổi sai:** tử số đếm theo dòng sự kiện trong khi mẫu số là số người dùng, khiến tỷ lệ bị tăng ảo.
- **Phân khúc sai:** khách bị gộp nhầm có lịch sử mua hàng không thực tế, làm sai điểm RFM hoặc phân cụm.
- **Thử nghiệm A/B sai:** cùng người bị tính nhiều lần như các quan sát độc lập có thể làm giảm giả tạo độ bất định và sai lệch kết luận.
- **Dự báo sai:** bản ghi phát lại sau nạp dữ liệu tạo đỉnh giả trong chuỗi thời gian, khiến mô hình học sai mùa vụ hoặc xu hướng.
- **Vận hành sai:** nhiều đơn bị đếm hai lần khiến bộ phận hỗ trợ phân bổ nhân lực quá mức; đơn thật bị gộp mất khiến nhu cầu bị đánh giá thấp.

Ngược lại, **xóa trùng quá tay** cũng gây tổn thất. Hai đơn đặt chỗ khác nhau của cùng khách, cùng thời điểm và cùng mức giá vẫn có thể là hai giao dịch hợp lệ.

## 3. Tình huống minh họa: Chín dòng dữ liệu và năm đơn

Đây là **bộ dữ liệu giả định dùng để học**, không phải dữ liệu thực của doanh nghiệp. Hệ thống lưu các sự kiện cập nhật đơn đặt chỗ. Tất cả thời điểm thuộc ngày **10/12/2026**, múi giờ **Asia/Ho_Chi_Minh (+07:00)**. Thời gian rút gọn trong bảng đều có cùng ngày và múi giờ này.

| raw_id | booking_id | event_id | updated_at (nghiệp vụ) | ingested_at (nạp dữ liệu) | status | source | customer_id |
|---|---|---|---|---|---|---|---|
| r01 | B101 | E100 | 09:00 | 09:01 | PENDING | core | U01 |
| r02 | B101 | E101 | 09:05 | 09:06 | CONFIRMED | core | U01 |
| r03 | B101 | E101 | 09:05 | 09:07 | CONFIRMED | core | U01 |
| r04 | B102 | E201 | 10:00 | 10:01 | CONFIRMED | core | U02 |
| r05 | B102 | E201 | 10:00 | 10:02 | CONFIRMED | core | U02 |
| r06 | B103 | E301 | 10:30 | 11:00 | CONFIRMED | legacy | U03 |
| r07 | B103 | E302 | 10:30 | 11:01 | CANCELLED | core | U03 |
| r08 | B104 | E401 | 11:30 | 11:31 | CONFIRMED | core | U04 |
| r09 | B105 | E501 | 11:30 | 11:32 | CONFIRMED | core | U04 |

Hãy phân biệt các hiện tượng:

- **r02 và r03** có cùng `event_id=E101`, cùng payload nghiệp vụ, nhưng khác thời gian nạp. Đây là **hai bản sao của một sự kiện**; chỉ cần một lần xuất hiện của E101 trong bảng sự kiện chuẩn.
- **r04 và r05** lặp cùng `event_id=E201` theo cơ chế tương tự.
- **r01 và r02** có cùng `booking_id=B101` nhưng **khác sự kiện và thời điểm cập nhật**. Chúng phản ánh hai trạng thái hợp lệ. Với bảng trạng thái hiện tại, r02 đại diện cho B101; bảng lịch sử vẫn phải giữ cả E100 và E101.
- **r06 và r07** cùng `booking_id=B103`, có **cùng thời điểm cập nhật nghiệp vụ** nhưng trạng thái xung đột (`CONFIRMED` và `CANCELLED`). Không thể tự giải quyết bằng cách chọn dòng nạp sau chỉ vì 11:01 lớn hơn 11:00. Phải xác minh thứ tự sự kiện, phiên bản trạng thái hoặc nguồn có thẩm quyền.
- **r08 và r09** có cùng khách U04 và cùng mốc cập nhật, nhưng `booking_id` khác nhau. Chúng **không phải hai bản sao của một đơn** chỉ vì cùng khách.

Các phép đếm đúng theo từng tầng:

| Phép đếm | Kết quả | Ý nghĩa |
|---|---:|---|
| Số dòng thô | **9** | Bao gồm retry và lịch sử nhiều trạng thái. |
| Số `event_id` khác nhau | **7** | Loại hai bản sao kỹ thuật r03, r05; vẫn giữ các sự kiện nghiệp vụ riêng. |
| Số `booking_id` khác nhau | **5** | Có năm đơn B101–B105, không đồng nghĩa cả năm đều đủ điều kiện xuất bản snapshot. |
| Số `booking_id` đã chọn đại diện không mâu thuẫn | **4** | B101, B102, B104, B105. |
| Số `booking_id` cần xử lý xung đột | **1** | B103 chưa xác định trạng thái đại diện đáng tin. |

Số **9 − 5 = 4 dòng vượt grain “một dòng/đơn”** không có nghĩa cả bốn đều là dữ liệu lỗi: có **2 dòng retry**, **1 phiên bản lịch sử hợp lệ** của B101 và **1 phiên bản xung đột cần điều tra** của B103. Phân loại đúng giúp sửa lỗi đúng chỗ.

## 4. Quy trình phát hiện bản ghi trùng

### Bước 1 — Xác định khóa định danh và grain đích

Với bảng sự kiện đặt chỗ, grain là **một sự kiện nghiệp vụ trên mỗi `event_id`**. Với bảng snapshot trạng thái, grain là **một `booking_id` trên mỗi thời điểm chốt**.

Ưu tiên khóa bất biến có định nghĩa rõ, ví dụ `event_id`, `booking_id` hoặc khóa ghép (`source_system`, `source_event_id`) nếu `event_id` chỉ duy nhất trong từng nguồn. Tránh dùng họ tên, số điện thoại, số tiền hoặc thời điểm gần nhau như khóa duy nhất cho giao dịch: các trường này có thể không phân biệt được hai giao dịch hợp lệ.

Trường hợp **khóa rỗng** phải được tách riêng để xử lý. Không được gom mọi dòng `booking_id = NULL` thành một “đơn đại diện” chỉ vì nhóm theo giá trị rỗng.

### Bước 2 — Chuẩn hóa dữ liệu trước khi so

Chuẩn hóa định dạng chữ hoa/thường và khoảng trắng **chỉ khi quy tắc hệ thống cho phép**. Chuyển timestamp về cùng chuẩn, thường dùng UTC để so thứ tự và đổi sang múi giờ nghiệp vụ khi báo cáo. Rà soát kiểu dữ liệu, khóa liên kết và các mã trạng thái.

Ví dụ `" B101 "` và `"B101"` có thể là cùng ID nếu hệ thống quy định trim được phép. Nhưng `"00123"` và `"123"` **không thể tự ý coi là cùng** nếu số 0 đầu có nghĩa trong hệ thống nguồn.

### Bước 3 — Đo mức độ lặp theo đúng lớp

Một số phép kiểm tra khám phá hữu ích:

```sql
-- Các booking_id xuất hiện nhiều dòng trong nguồn sự kiện.
-- Đây là danh sách cần khảo sát, KHÔNG phải toàn bộ bản ghi lỗi.
SELECT
    booking_id,
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT event_id) AS unique_events
FROM raw_booking_events
WHERE booking_id IS NOT NULL
GROUP BY booking_id
HAVING COUNT(*) > 1
ORDER BY raw_rows DESC, booking_id;
```

Với dữ liệu ví dụ: B101 có 3 dòng / 2 sự kiện; B102 có 2 / 1; B103 có 2 / 2. Các đơn còn lại mỗi đơn 1 / 1. Số dòng lặp theo `event_id` cho thấy retry; nhiều event_id theo `booking_id` có thể là tiến trình hợp lệ.

Cần kiểm tra thêm **cùng event_id có payload khác nhau hay không**. Nếu cùng E101 nhưng một dòng ghi `CONFIRMED`, dòng kia ghi `CANCELLED`, không thể chỉ dùng `drop_duplicates("event_id")` rồi tùy tiện lấy một dòng. Đây là lỗi hợp đồng nguồn hoặc dữ liệu cần cách ly.

### Bước 4 — Phân loại theo bản chất nghiệp vụ

| Dấu hiệu | Câu hỏi điều tra | Cách xử lý ban đầu |
|---|---|---|
| Cùng `event_id`, payload nghiệp vụ giống hệt | Có phải retry hoặc nạp lại batch? | Giữ một sự kiện chuẩn, bảo toàn bản ghi thô và vết nạp. |
| Cùng `event_id`, payload khác | ID có bị tái sử dụng hoặc đồng bộ sai? | Cách ly để điều tra; không chọn ngẫu nhiên. |
| Cùng `booking_id`, phiên bản/trạng thái khác, thời điểm có thứ tự | Có phải lịch sử trạng thái đúng? | Giữ lịch sử; chỉ chọn phiên bản hiện hành trong bảng snapshot. |
| Cùng `booking_id`, cùng thời điểm nhưng trạng thái khác | Có version/sequence hoặc hệ thống nguồn đáng tin hơn không? | Đưa vào danh sách xung đột; chỉ chọn theo ưu tiên nguồn đã được phê duyệt. |
| Khác `booking_id` nhưng cùng khách, giá hoặc thời gian | Có thật là cùng giao dịch không? | Không gộp tự động chỉ bằng đặc trưng giống nhau. |
| Thiếu khóa hoặc khóa không hợp lệ | Có thể phục hồi ID từ hệ thống nguồn không? | Cách ly, bổ sung mapping đáng tin và ghi nhận mức độ ảnh hưởng. |

### Bước 5 — Chọn bản ghi đại diện đúng với mục tiêu

Nếu mục tiêu là **trạng thái hiện tại của từng đơn**, cần quy tắc có thứ tự rõ ràng:

1. **Hợp lệ trước:** chỉ xét bản ghi đã qua kiểm tra ID, schema, nguồn và điều kiện nghiệp vụ. Không để bản ghi nhập lỗi “thắng” chỉ vì timestamp mới hơn.
2. **Xác định thời điểm có hiệu lực:** chọn sự kiện mới nhất theo `business_updated_at` hoặc version/sequence **được xác nhận là phản ánh thứ tự thay đổi thực tế**.
3. **Xử lý đồng thời và xung đột:** nếu cùng thời điểm nhưng nội dung quan trọng khác nhau, ưu tiên dùng version/sequence hoặc nguồn có thẩm quyền **đã được quy định trước**. Nếu không xác minh được, đưa vào danh sách cần xét, không “đoán” bằng thời điểm ETL.
4. **Tie-break kỹ thuật có tính xác định:** khi nội dung nghiệp vụ tương đương nhau, có thể chọn thời gian nạp sớm nhất rồi `raw_id` ổn định để bảo đảm chạy lại cho cùng kết quả. Không dùng thứ tự vật lý trong file hoặc kết quả truy vấn không có `ORDER BY`.
5. **Bảo toàn nguồn và khả năng giải thích:** ghi bản ghi nào được chọn, lý do, phiên bản quy tắc, các bản ghi bị loại khỏi *view* và danh sách xung đột.

Không tồn tại một quy tắc “giữ dòng mới nhất” áp dụng cho mọi bảng. Bài toán “khách đầu tiên sử dụng sản phẩm khi nào?” cần **thời điểm sớm nhất**; bài toán “trạng thái hiện tại” thường cần **phiên bản mới nhất**; bài toán “giao dịch có giá trị đã được đối soát” có thể cần ưu tiên nguồn tài chính và trạng thái kiểm chứng.

## 5. Quy tắc chọn bản ghi đại diện phải công khai và kiểm thử được

Đối với tình huống ở mục 3, quy tắc đại diện của bảng snapshot được đề xuất:

| Thứ tự | Điều kiện | Hành động |
|---|---|---|
| 1 | Cùng `event_id` nhưng nội dung nghiệp vụ khác nhau | Cách ly nhóm event; điều tra lỗi nguồn. |
| 2 | Cùng `event_id` và nội dung nghiệp vụ giống nhau | Chỉ giữ một bản sao sự kiện, ưu tiên bản nạp sớm nhất để tái lập. |
| 3 | Mỗi `booking_id` có các sự kiện với thời điểm nghiệp vụ khác nhau | Chọn sự kiện có thời điểm nghiệp vụ mới nhất **tại thời điểm chốt**. |
| 4 | Nhiều sự kiện cùng thời điểm mới nhất, khác trạng thái | Gắn nhãn `CONFLICT` và chuyển kiểm tra, trừ khi có thứ tự/nguồn ưu tiên đã được phê duyệt. |
| 5 | Nhiều sự kiện ở thời điểm mới nhất có cùng trạng thái và thuộc tính có ý nghĩa | Chọn bản đại diện bằng tie-break kỹ thuật xác định; giữ dấu vết các dòng tương đương. |

Kết quả diễn giải từ dữ kiện giả định:

| booking_id | Đại diện / trạng thái | Lý do |
|---|---|---|
| B101 | **r02 / CONFIRMED** | E101 mới hơn E100; r03 là retry giống hệt r02. |
| B102 | **r04 / CONFIRMED** | r05 là retry E201 của r04. |
| B103 | **Chưa chọn; cần điều tra** | E301 và E302 có cùng thời điểm nghiệp vụ nhưng trạng thái xung đột. |
| B104 | **r08 / CONFIRMED** | Đơn riêng biệt hợp lệ. |
| B105 | **r09 / CONFIRMED** | Đơn riêng biệt dù cùng khách U04 với B104. |

Không loại hẳn B103 khỏi **dữ liệu nguồn**. Có thể loại khỏi bảng snapshot **đã xác minh** và ghi trạng thái ngoại lệ, đồng thời công bố độ phủ: 4/5 đơn có trạng thái đại diện đã kiểm tra. Nếu dashboard buộc phải có đủ 5 đơn, cần quyết định nghiệp vụ về cách hiển thị `UNKNOWN/CONFLICT`, không âm thầm coi bản ghi là `CONFIRMED` hoặc `CANCELLED`.

## 6. Ví dụ Python/pandas: phát hiện retry, chọn đại diện và tách xung đột

Đoạn mã sau là **ví dụ minh họa độc lập** từ toàn bộ bảng giả định ở mục 3. Nó chỉ xử lý dữ liệu trong bộ nhớ, không xóa dữ liệu gốc hoặc ghi đè bảng nguồn.

```python
import pandas as pd

rows = [
    ("r01", "B101", "E100", "09:00", "09:01", "PENDING", "core",   "U01"),
    ("r02", "B101", "E101", "09:05", "09:06", "CONFIRMED", "core", "U01"),
    ("r03", "B101", "E101", "09:05", "09:07", "CONFIRMED", "core", "U01"),
    ("r04", "B102", "E201", "10:00", "10:01", "CONFIRMED", "core", "U02"),
    ("r05", "B102", "E201", "10:00", "10:02", "CONFIRMED", "core", "U02"),
    ("r06", "B103", "E301", "10:30", "11:00", "CONFIRMED", "legacy", "U03"),
    ("r07", "B103", "E302", "10:30", "11:01", "CANCELLED", "core", "U03"),
    ("r08", "B104", "E401", "11:30", "11:31", "CONFIRMED", "core", "U04"),
    ("r09", "B105", "E501", "11:30", "11:32", "CONFIRMED", "core", "U04"),
]
columns = [
    "raw_id", "booking_id", "event_id",
    "business_updated_at", "ingested_at",
    "status", "source", "customer_id",
]
raw = pd.DataFrame(rows, columns=columns)

# Chuyển về timestamp có timezone. Trong thực tế ưu tiên dữ liệu ISO-8601.
for col in ["business_updated_at", "ingested_at"]:
    raw[col] = pd.to_datetime(
        "2026-12-10 " + raw[col] + ":00+07:00",
        utc=True,
    )

assert raw["raw_id"].is_unique
assert raw["event_id"].notna().all()
assert raw["booking_id"].notna().all()

# 1. Cùng event_id mà payload nghiệp vụ khác nhau phải được điều tra.
payload_cols = [
    "event_id", "booking_id", "business_updated_at",
    "status", "source", "customer_id",
]
unique_payloads = raw[payload_cols].drop_duplicates()
payload_count = unique_payloads.groupby("event_id").size()
if (payload_count > 1).any():
    raise ValueError("Event ID có payload xung đột; cần cách ly trước khi chọn")

# 2. Retry cùng event_id và cùng payload: giữ lần nạp sớm nhất.
events = (
    raw.sort_values(
        ["event_id", "ingested_at", "raw_id"],
        kind="stable",
    )
    .drop_duplicates("event_id", keep="first")
    .copy()
)

# 3. Chọn các sự kiện có thời điểm nghiệp vụ mới nhất của mỗi booking.
latest_time = events.groupby("booking_id")[
    "business_updated_at"
].transform("max")
latest_candidates = events.loc[
    events["business_updated_at"].eq(latest_time)
].copy()

# 4. Trạng thái xung đột tại cùng thời điểm mới nhất => cần kiểm tra.
status_counts = latest_candidates.groupby("booking_id")[
    "status"
].nunique(dropna=False)
conflict_ids = set(status_counts[status_counts > 1].index)

needs_review = latest_candidates.loc[
    latest_candidates["booking_id"].isin(conflict_ids)
].copy()

# 5. Với các nhóm không xung đột, chọn một đại diện xác định.
representatives = (
    latest_candidates.loc[
        ~latest_candidates["booking_id"].isin(conflict_ids)
    ]
    .sort_values(
        ["booking_id", "ingested_at", "raw_id"],
        kind="stable",
    )
    .drop_duplicates("booking_id", keep="first")
    .sort_values("booking_id")
    .copy()
)

print("Số dòng thô:", len(raw))                 # 9
print("Số sự kiện sau khử retry:", len(events))  # 7
print("Số booking_id:", raw["booking_id"].nunique())  # 5
print("Đại diện hợp lệ:", representatives[["booking_id", "raw_id", "status"]])
print("Cần kiểm tra:", sorted(conflict_ids))   # ['B103']

# Kiểm tra tập khóa không bị đánh rơi âm thầm:
raw_ids = set(raw["booking_id"])
published_ids = set(representatives["booking_id"])
assert published_ids == {"B101", "B102", "B104", "B105"}
assert conflict_ids == {"B103"}
assert published_ids.isdisjoint(conflict_ids)
assert published_ids | conflict_ids == raw_ids
```

**Kết quả dự kiến:** 9 dòng thô, 7 sự kiện sau khử retry, 5 đơn khác nhau, 4 trạng thái đại diện đã kiểm tra và 1 đơn B103 cần xem xét. B104 và B105 **không bị gộp** dù cùng `customer_id`.

**Giới hạn cố ý của ví dụ:** Chương trình dùng `assert`/`ValueError` để dừng khi dữ liệu thiếu khóa hoặc `event_id` có payload xung đột. Với hệ thống thật, nên chuyển các dòng lỗi vào một bảng ngoại lệ có mã nguyên nhân, phân công điều tra và quy trình sửa dữ liệu. Nếu đồng thời có xung đột ở các trường quan trọng khác ngoài `status` (chẳng hạn số tiền, chủ thể giao dịch, thời điểm hiệu lực), cần kiểm tra các trường đó nữa. Chỉ khi quy tắc nguồn và độ ưu tiên được phê duyệt mới tự động chọn bản đại diện trong tình huống nhiều nguồn đưa thông tin khác nhau.

### Vì sao không dùng một dòng `drop_duplicates("booking_id", keep="last")`?

Kết quả phụ thuộc vào **thứ tự dòng hiện tại**, vốn có thể đổi sau join, nạp lại file hoặc xử lý song song. `keep="last"` cũng có thể giữ bản nạp muộn của trạng thái cũ, không phải sự kiện nghiệp vụ mới nhất. Quy trình đúng cần có **thứ tự nghiệp vụ rõ ràng**, điều kiện xung đột và tie-break xác định.

## 7. Chọn bản đại diện trong SQL: chỉ sau khi đã kiểm soát xung đột

Hệ thống kho dữ liệu thường dùng hàm cửa sổ `ROW_NUMBER()`. Ví dụ sau minh họa nguyên tắc lấy phiên bản mới nhất từ bảng sự kiện **đã loại retry, đã chuẩn hóa timestamp, đã kiểm tra các trường xung đột và đã tách các `booking_id` cần rà soát**:

```sql
WITH ranked AS (
    SELECT
        booking_id,
        event_id,
        status,
        business_updated_at,
        ingested_at,
        raw_id,
        ROW_NUMBER() OVER (
            PARTITION BY booking_id
            ORDER BY
                business_updated_at DESC,
                ingested_at ASC,
                raw_id ASC
        ) AS row_num
    FROM validated_events
    WHERE booking_id IS NOT NULL
      AND booking_id NOT IN (
          SELECT booking_id FROM booking_conflicts
      )
)
SELECT
    booking_id,
    event_id,
    status,
    business_updated_at,
    raw_id
FROM ranked
WHERE row_num = 1;
```

Đây là **mẫu minh họa**, không phải pipeline hoàn chỉnh. `validated_events` và `booking_conflicts` phải được xây từ quy tắc xác thực tương ứng; không được tạo `booking_conflicts` chỉ bằng “khác trạng thái ở bất kỳ thời điểm nào”, vì trạng thái có thể thay đổi hợp lệ theo thời gian. Cần phát hiện **xung đột tại phiên bản/thời điểm cuối cùng cần chọn** hoặc xung đột ID sự kiện. Với bảng history không cần snapshot, đừng áp dụng truy vấn này để xóa các sự kiện quá khứ.

Khi dùng `ROW_NUMBER()`, cột cuối cùng của `ORDER BY` phải bảo đảm một thứ tự xác định đối với các ứng viên đồng hạng, hoặc cần phát hiện và xử lý trường hợp chưa có cách phân giải. Chọn `ingested_at DESC` theo thói quen có thể đưa bản đến muộn của trạng thái cũ lên đầu và làm sai thứ tự nghiệp vụ.

## 8. Trùng gần đúng: khách hàng hay giao dịch có thông tin tương tự

Nếu hai dòng có khác `customer_id` nhưng cùng email hoặc số điện thoại, có thể cần xử lý **giải quyết thực thể (*entity resolution*)**. Đây là bài toán khác khử retry.

Một quy trình an toàn gồm:

1. **Chuẩn hóa có kiểm soát:** loại khoảng trắng thừa, chuẩn hóa định dạng số điện thoại theo quốc gia, phân biệt trường có thể thay đổi theo thời gian. Không sửa mất dữ liệu gốc.
2. **Tạo ứng viên:** tìm những cặp có đặc điểm gần nhau thay vì so toàn bộ cặp với mọi cặp; giữ dấu vết quy tắc tìm cặp.
3. **Đánh giá bằng chứng:** so ID đã xác minh, email/điện thoại xác nhận, thời gian cập nhật, địa chỉ; mỗi tín hiệu có độ tin cậy khác nhau.
4. **Phân loại:** trùng đã xác minh, không trùng, hoặc cần kiểm tra thủ công. Chỉ gộp khi ngưỡng và quy tắc đã được chấp thuận.
5. **Duy trì bảng ánh xạ:** từ các ID nguồn sang ID thực thể chuẩn, có lịch sử liên kết/tách liên kết và người phê duyệt.

Không gộp hai giao dịch chỉ vì cùng người thuê, cùng sản phẩm hoặc số tiền giống nhau. Đối với dữ liệu cá nhân, chỉ dùng các trường thực sự cần thiết và tuân theo quyền truy cập, mục đích sử dụng đã được phê duyệt.

**Lưu ý:** “Chọn bản ghi đại diện” trong thực thể khách hàng có thể cần **hợp nhất thuộc tính** theo nguồn đáng tin và thời điểm xác minh (chẳng hạn email đã xác thực từ một nguồn, địa chỉ cập nhật từ nguồn khác) thay vì giữ nguyên một dòng duy nhất. Việc hợp nhất phải có quy tắc cho từng thuộc tính và dấu vết nguồn gốc, không tùy tiện lấy mọi trường của bản ghi mới nhất.

## 9. Kiểm tra sau loại trùng: đủ để kết quả được dùng ra quyết định

Không chỉ kiểm tra số dòng giảm. Hãy kiểm tra cả **độ phủ, tính đúng, tính ổn định và tác động tới KPI**.

| Kiểm tra | Điều mong đợi | Vì sao quan trọng |
|---|---|---|
| **Khóa đại diện duy nhất** | Mỗi `booking_id` xuất hiện tối đa một lần trong snapshot đã xuất bản. | Ngăn nhân bản khi join và đếm đơn. |
| **Sự kiện không bị mất** | Lịch sử gốc và các event hợp lệ vẫn truy được. | Phục vụ audit, phân tích vòng đời và xử lý sai sót sau này. |
| **Không mất khóa âm thầm** | Tập booking đầu vào được chia thành đã xuất bản hoặc ngoại lệ có nguyên nhân. | Không che giấu đơn B103 bằng cách loại bỏ không báo cáo. |
| **Quy tắc tái lập** | Cùng snapshot + cùng phiên bản quy tắc → cùng bản đại diện. | Kết quả ổn định khi chạy lại hoặc thay thứ tự vật lý dữ liệu. |
| **Không có xung đột chưa giải quyết trong bản xuất** | Các trạng thái cùng thời điểm, payload khác nhau được cách ly hoặc phân giải có lý do. | Tránh báo KPI với bản đại diện tùy ý. |
| **Đúng cửa sổ thời gian** | Dùng thời điểm nghiệp vụ và chính sách xử lý sự kiện đến muộn nhất quán. | Giữ so sánh theo ngày/tuần đáng tin. |
| **So sánh KPI trước/sau** | Chênh lệch được giải thích theo từng loại: retry, nhiều phiên bản, xung đột. | Phân biệt cải thiện chất lượng dữ liệu với thay đổi kinh doanh thật. |

Một scorecard chất lượng có thể báo: **9 dòng thô**, **2 bản sao retry**, **7 sự kiện nghiệp vụ duy nhất**, **5 đơn**, **4 đơn có trạng thái đại diện đã xác minh**, **1 đơn xung đột**, tỷ lệ có thể công bố **4/5 = 80%** trong bộ dữ liệu nhỏ này. 80% chỉ là **độ phủ snapshot đã xác minh**, không phải 80% đơn xác nhận.

Nếu sau khử trùng lặp số đặt chỗ trong dashboard giảm, phải xem đó có phải loại retry đúng, đổi định nghĩa, hay gộp nhầm đơn hợp lệ. Không thể kết luận “doanh thu giảm” chỉ vì báo cáo sau sửa dữ liệu thấp hơn.

### Duy trì kết quả qua các lần nạp dữ liệu

- **Lưu dữ liệu thô bất biến** hoặc bảo đảm khả năng khôi phục; xây lớp chuẩn hóa và lớp snapshot riêng.
- Dùng khóa sự kiện ổn định và cơ chế **idempotent** khi nạp: cùng event được gửi lại không tạo thêm hiệu ứng nghiệp vụ.
- Thiết kế **watermark / cửa sổ nhận dữ liệu đến muộn**: sau khi dữ liệu lịch sử được bổ sung, snapshot có thể phải tính lại theo đúng thời điểm hiệu lực.
- Lưu **phiên bản quy tắc**, thời điểm chốt snapshot, mã lô xử lý và nguồn gốc bản đại diện.
- Theo dõi cảnh báo: tỷ lệ retry đột biến, `event_id` xung đột payload, tỷ lệ khóa rỗng, số thực thể bị đưa vào kiểm tra tăng, tỷ lệ nguồn không khớp.
- Khi phát hiện lỗi chọn bản đại diện, ưu tiên tái tạo từ raw và cập nhật bảng dẫn xuất; tránh sửa/xóa thủ công lịch sử nguồn làm mất căn cứ.

## 10. Những sai lầm hay gặp

| Cách làm sai | Hậu quả | Cách sửa |
|---|---|---|
| Dùng `DISTINCT *` rồi tuyên bố hết trùng | Hai bản sao khác thời gian nạp vẫn còn; bản ghi khác thuộc tính có thể là cùng thực thể. | Chọn khóa và trường nghiệp vụ phù hợp với grain. |
| `drop_duplicates("customer_id")` trên dữ liệu đơn | Xóa nhiều đơn hợp lệ của cùng một khách. | Dedupe theo `booking_id` khi đếm đơn; dùng phép giải quyết thực thể riêng khi đếm khách. |
| Mặc định `ingested_at` lớn nhất là bản đúng | Bản trạng thái cũ có thể đến muộn. | Ưu tiên thời gian hiệu lực/sequence nghiệp vụ. |
| Chọn `MAX(status)` để xác định “mới nhất” | Thứ tự từ điển của trạng thái không phản ánh thứ tự vòng đời. | Dùng lịch sử trạng thái, version và quy tắc nghiệp vụ. |
| Cùng khóa, cùng thời điểm nhưng giá trị khác vẫn chọn bừa | Che giấu xung đột và sai KPI. | Cách ly, điều tra, dùng nguồn có thẩm quyền nếu được phê duyệt. |
| Đếm số dòng trên bảng đã join 1–n | Nhân bản đơn, tăng ảo chỉ số. | Đối chiếu grain trước/sau join, tiền tổng hợp bảng con hoặc đếm khóa theo định nghĩa. |
| Không lưu lý do loại dòng | Không audit được, khó phục hồi. | Lưu tập đại diện, tập ngoại lệ và metadata chọn bản ghi. |
| Bỏ qua khóa null | Nhiều dòng bị gộp vào một nhóm rỗng. | Tách nguồn lỗi khóa và xử lý theo quy tắc phục hồi. |
| Tính “tỷ lệ trùng” chung từ chênh `COUNT(*)` và `COUNT(DISTINCT)` | Nhầm phiên bản lịch sử hợp lệ thành lỗi. | Báo riêng retry kỹ thuật, nhiều phiên bản và xung đột. |
| Chỉ kiểm tra tổng số bằng nhau | Hai nguồn có thể thiếu/thừa các khóa khác nhau nhưng tổng bằng nhau. | Đối chiếu tập khóa, ngoại lệ và tác động KPI theo nhóm. |

## 11. Mẫu tài liệu quy tắc chọn bản đại diện

Điền mẫu này **trước khi triển khai làm sạch một bảng quan trọng**:

```text
CÂU HỎI KINH DOANH:
- KPI hoặc phân tích sẽ dùng kết quả:
- Một dòng đại diện cho (grain):
- Đơn vị thời gian, thời điểm chốt:

ĐỊNH DANH VÀ PHÂN LOẠI:
- Khóa thực thể / khóa sự kiện, phạm vi duy nhất:
- Những trường tạo thành payload nghiệp vụ:
- Các loại trùng kỹ thuật và lịch sử hợp lệ:
- Điều kiện cách ly khóa null / payload xung đột:

QUY TẮC CHỌN:
- Bản ghi đủ điều kiện:
- Thứ tự business_version hoặc business_updated_at:
- Nguồn ưu tiên (nếu có) và bằng chứng phê duyệt:
- Cách xử lý tie và xung đột:
- Tie-break kỹ thuật cuối cùng:
- Những trường có thể hợp nhất từ nhiều nguồn:

VẬN HÀNH VÀ KIỂM TRA:
- Raw dữ liệu cần giữ:
- Bảng representative và bảng ngoại lệ:
- Kiểm tra tính duy nhất, độ phủ và tái lập:
- Ảnh hưởng tới KPI trước/sau:
- Owner, phiên bản, thời điểm hiệu lực và kế hoạch backfill:
```

## 12. Bài tập tự kiểm tra

**Bài 1 — Trùng thật hay lịch sử?** Có bảy dòng thuộc bốn đơn:

| raw_id | booking_id | event_id | business_updated_at | status |
|---|---|---|---|---|
| a1 | M201 | X1 | 09:00 | PENDING |
| a2 | M201 | X2 | 09:05 | CONFIRMED |
| a3 | M201 | X2 | 09:05 | CONFIRMED |
| a4 | M202 | Y1 | 10:00 | CONFIRMED |
| a5 | M202 | Y2 | 10:00 | CANCELLED |
| a6 | M203 | Z1 | 11:00 | CONFIRMED |
| a7 | M204 | Z2 | 11:00 | CONFIRMED |

Giả sử a2 và a3 có cùng payload nghiệp vụ, a3 đến muộn hơn; M203 và M204 là hai giao dịch khác nhau của cùng khách. Hãy cho biết số event duy nhất, số đơn duy nhất, số đơn có thể chọn bản đại diện và danh sách cần điều tra nếu không có nguồn/sequence ưu tiên.

**Bài 2 — Sắp xếp thời gian.** Cùng một đơn K301 có sự kiện `CONFIRMED` được cập nhật lúc 14:00 nhưng nạp lúc 14:20, rồi sự kiện `CANCELLED` được cập nhật lúc 14:10 và nạp lúc 14:11. Nếu chỉ xét bảng snapshot đã nhận đủ hai sự kiện, trạng thái đại diện phải là gì? Vì sao chọn `ingested_at DESC` là sai?

**Bài 3 — KPI bị thổi phồng.** Bảng giả định ở mục 3 có bảy dòng mang trạng thái `CONFIRMED` nhưng chỉ có bốn bản đại diện đã xác minh mang trạng thái đó và B103 còn xung đột. Có thể báo “7 đơn xác nhận hiện tại” không? Hãy giải thích sự khác nhau giữa **số sự kiện**, **số đơn từng được xác nhận** và **số đơn hiện đang xác nhận**.

**Bài 4 — Giải quyết thực thể.** Hai tài khoản có họ tên giống, cùng số điện thoại chưa xác minh, nhưng email khác và lịch sử đặt chỗ riêng. Có nên tự động gộp hai tài khoản để tính tỷ lệ khách quay lại không? Hãy nêu dữ liệu và quy trình cần bổ sung.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** Có **6 event_id duy nhất** vì a2 và a3 cùng X2; có **4 booking_id**. M201 chọn a2 theo thời điểm nghiệp vụ mới nhất, M203 chọn a6, M204 chọn a7: **3 đơn có đại diện**. M202 có hai trạng thái đối nghịch cùng thời điểm, nên **1 đơn cần điều tra**. Không gộp M203/M204 chỉ vì cùng khách.
- **Bài 2:** `CANCELLED` lúc **14:10** là sự kiện nghiệp vụ mới hơn `CONFIRMED` lúc **14:00**. Trạng thái đại diện là `CANCELLED` nếu nguồn/thứ tự nghiệp vụ đã được xác minh; sự kiện CONFIRMED đến muộn hơn ở lớp ETL không làm nó trở thành mới hơn.
- **Bài 3:** **Không.** Bảy dòng có thể gồm retry, phiên bản lịch sử và nguồn mâu thuẫn. “Từng được xác nhận” cần định nghĩa event duy nhất trong lịch sử và điều kiện tính, còn “đang xác nhận” cần trạng thái hiện tại trên từng đơn. Theo tập đại diện đã xác minh ở ví dụ có **4 đơn CONFIRMED và 1 đơn chưa đủ dữ liệu để kết luận**; không tự báo tổng toàn hệ thống là 4 hoặc 5 khi thiếu xử lý B103.
- **Bài 4:** **Chưa nên gộp.** Cần bằng chứng xác minh định danh, logic liên kết có giải thích, kiểm tra ngoại lệ và khả năng tách lại. Có thể dùng tập ứng viên để đánh giá thủ công trước khi thay đổi mã khách chuẩn; đo tỷ lệ gộp nhầm, bỏ sót và tác động tới cohort khách quay lại.

</details>

## Ghi nhớ

- **Xác định grain và khóa trước, chọn quy tắc đại diện sau.** Cùng khóa kinh doanh không đồng nghĩa mọi dòng đều trùng kỹ thuật.
- **Retry, phiên bản lịch sử và trùng gần đúng** có bản chất, rủi ro và cách xử lý khác nhau.
- Chọn bản đại diện theo **thời điểm/phiên bản nghiệp vụ đáng tin**, với quy tắc xung đột và tie-break xác định.
- Không xóa dữ liệu thô hoặc gộp nhầm hai giao dịch hợp lệ; luôn giữ **lý do chọn, dấu vết nguồn và danh sách ngoại lệ**.
- Sau xử lý phải kiểm tra **tính duy nhất, độ phủ, khả năng chạy lại và tác động lên KPI**, để phân tích và khuyến nghị kinh doanh có căn cứ.

