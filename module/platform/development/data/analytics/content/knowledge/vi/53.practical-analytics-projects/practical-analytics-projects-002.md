# Khám phá, làm sạch và đối soát bộ dữ liệu giao dịch bằng Python hoặc R

Một báo cáo doanh thu có thể sai dù tổng số nhìn qua vẫn hợp lý. Một giao dịch bị lặp có thể làm doanh thu tăng gấp đôi; một khoản hoàn tiền bị bỏ sót khiến số tiền thu ròng cao hơn thực tế; một trạng thái “pending” bị đổi thành “failed” có thể làm tỷ lệ thanh toán thất bại tăng giả tạo. Khi hai hệ thống dùng hai múi giờ hoặc hai định nghĩa về “giao dịch hoàn tất”, số liệu theo ngày cũng có thể không khớp.

Dự án này hướng dẫn người học đi từ dữ liệu giao dịch thô đến một bộ dữ liệu đã được kiểm tra và một bảng đối soát có thể giải thích. Bạn sẽ khám phá cấu trúc, xác định grain, chuẩn hóa kiểu dữ liệu và trạng thái, phát hiện bản ghi lỗi, liên kết giao dịch với sự kiện thanh toán, tính chênh lệch và lập danh sách ngoại lệ cần điều tra. Cả Python và R đều được trình bày để người học chọn công cụ phù hợp.

Bài **“Khám phá, làm sạch và đối soát bộ dữ liệu giao dịch bằng Python hoặc R”** thuộc chương **Dự án thực hành** của module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Mục tiêu của dự án:** Tạo ra dữ liệu phân tích có thể truy nguyên, xác định rõ những giao dịch khớp và chưa khớp, giải thích nguyên nhân có thể có, đồng thời chỉ ra giới hạn của kết quả. “Làm sạch” không có nghĩa là xóa mọi dòng bất thường; mọi loại bỏ, sửa đổi và quyết định cần có quy tắc cùng dấu vết kiểm toán.

*Toàn bộ tên bảng, giao dịch, số tiền, thời gian và kết quả trong bài là dữ liệu giả lập phục vụ học tập. Không đại diện dữ liệu hay quy trình thực tế của một doanh nghiệp.*

## Mục tiêu học tập

Hoàn thành dự án, người học có thể:

1. Chuyển yêu cầu đối soát của bộ phận kinh doanh thành câu hỏi, phạm vi và tiêu chí nghiệm thu rõ ràng.
2. Xác định grain, khóa định danh, nguồn dữ liệu và quan hệ giữa bảng giao dịch với payment ledger.
3. Khám phá schema, kiểu dữ liệu, phân phối, missing values, duplicate, status và phạm vi thời gian.
4. Xây dựng data quality profile với numerator, denominator và rule cho từng kiểm tra.
5. Chuẩn hóa ngày giờ, tiền tệ, trạng thái và khóa mà không làm mất thông tin nguồn.
6. Phân biệt bản ghi không hợp lệ, bản ghi cần review, giao dịch pending và ngoại lệ nghiệp vụ hợp lệ.
7. Đối soát partial captures, refunds, chargebacks và voids ở đúng grain.
8. Phát hiện orphan events, currency mismatch, duplicate events và chênh lệch số tiền.
9. Dùng Python/pandas hoặc R để tạo bảng kết quả có thể tái lập.
10. Báo cáo kết quả, ngoại lệ, giới hạn và hành động tiếp theo cho người ra quyết định.

## 1. Đề bài và bối cảnh dự án

Một marketplace cho thuê cần kiểm tra dữ liệu giao dịch trong một kỳ báo cáo. Nhóm Finance nhận tổng giá trị giao dịch từ hệ thống booking và tổng tiền thu từ payment provider, nhưng hai con số không khớp. Nhóm Analytics được giao chuẩn bị một bộ dữ liệu đã kiểm tra để trả lời:

- Có bao nhiêu giao dịch hợp lệ trong kỳ?
- Bao nhiêu giao dịch đã được thu đủ, thu thiếu hoặc thu thừa?
- Có khoản capture, refund, chargeback hoặc void nào chưa ghép được với giao dịch?
- Những lỗi nào xuất phát từ dữ liệu, những trường hợp nào chỉ đang chờ settlement hoặc ingestion?
- Có thể dùng dữ liệu hiện tại để báo cáo doanh thu chưa?

### 1.1. Phạm vi

Dự án dùng hai nguồn giả định:

- **Transactions:** Một dòng cho mỗi nghĩa vụ tài chính canonical của booking, có số tiền cần thu theo pricing record đã được duyệt.
- **Payment events:** Một dòng cho mỗi sự kiện tài chính do payment provider ghi nhận. Một giao dịch có thể có nhiều sự kiện: capture từng phần, refund, chargeback hoặc void.

Phạm vi là đối soát số tiền khách bị tính/hoàn ở cấp giao dịch. Phí xử lý của payment provider, payout cho người cho thuê và hạch toán kế toán có thể là các luồng riêng; không cộng lẫn nếu chưa có định nghĩa và nguồn đối chiếu tương ứng.

### 1.2. Tiêu chí nghiệm thu

Bài làm được xem là hoàn thành khi:

- Grain và khóa của từng nguồn được ghi rõ.
- Raw files được giữ nguyên; mọi thay đổi diễn ra trong bản xử lý.
- Có profile về số dòng, null, duplicate, status, thời gian và số tiền.
- Có danh sách bản ghi bị quarantine cùng lý do.
- Payment events được liên kết bằng khóa giao dịch và cùng currency.
- Net payment được tính từ các event hợp lệ, không cộng pending/failed/void như tiền đã thu.
- Mỗi giao dịch có expected amount, net paid, delta và reconciliation status.
- Orphan events và các ngoại lệ khác được báo riêng.
- Tổng số và số tiền có thể tái tính từ dữ liệu nguồn cùng quy tắc đã ghi.
- Báo cáo nêu rõ phần nào đã khớp, phần nào chưa thể kết luận.

## 2. Data contract và grain

Trước khi viết code, thống nhất ý nghĩa mỗi dòng và các trường cần thiết. Tên cột trong dự án là schema giả lập; khi làm với nguồn thật, mapping tên cột phải được data owner xác nhận.

### 2.1. Bảng transactions.csv

**Grain:** Một dòng cho một transaction_id, đại diện nghĩa vụ thanh toán canonical của một booking.

| Cột | Kiểu mong đợi | Ý nghĩa |
| --- | --- | --- |
| transaction_id | string | Khóa giao dịch duy nhất dùng để nối payment events |
| booking_id | string | Khóa booking nguồn |
| created_at_utc | timestamp | Thời điểm tạo giao dịch, chuẩn UTC |
| currency | string | Mã tiền tệ, ví dụ VND |
| expected_collectible_minor | integer | Số tiền khách cần thanh toán sau các điều chỉnh đã được duyệt |
| booking_status | category | Trạng thái booking canonical |

expected_collectible_minor phải được tạo từ nguồn pricing/booking đã được phê duyệt, gồm các khoản phí, thuế, discount và cancellation fee áp dụng tại snapshot đối soát. Cần ghi rõ định nghĩa và thời điểm snapshot. Không tự suy ra số tiền kỳ vọng từ một cột amount không rõ ý nghĩa.

### 2.2. Bảng payment_events.csv

**Grain:** Một dòng cho một payment event; một transaction có thể có nhiều event.

| Cột | Kiểu mong đợi | Ý nghĩa |
| --- | --- | --- |
| payment_event_id | string | ID duy nhất của event |
| transaction_id | string | Khóa liên kết tới transaction |
| event_at_utc | timestamp | Thời điểm event ở provider, chuẩn UTC |
| ingested_at_utc | timestamp | Thời điểm event vào data platform |
| event_type | category | CAPTURE, REFUND, CHARGEBACK hoặc VOID |
| event_status | category | POSTED, PENDING hoặc FAILED |
| amount_minor | integer | Số tiền dương của event, theo đơn vị nhỏ nhất của currency |
| currency | string | Mã tiền tệ của event |
| provider_reference | string | Tham chiếu từ provider để điều tra idempotency |

amount_minor là số nguyên theo đơn vị nhỏ nhất của currency. Với VND, dữ liệu ví dụ dùng đồng nguyên; với currency khác, phải dùng quy tắc exponent tương ứng. Không dùng số thực floating point để cộng tiền.

### 2.3. Quy tắc tính net payment

Chỉ event có event_status = POSTED được tính vào dòng tiền đã ghi nhận:

\[
NetPaid =
PostedCaptures - PostedRefunds - PostedChargebacks.
\]

- CAPTURE: cộng số tiền.
- REFUND: trừ số tiền.
- CHARGEBACK: trừ số tiền.
- VOID: không phải dòng tiền đã capture; không cộng vào net paid.
- PENDING và FAILED: không tính là tiền đã ghi nhận.

Một transaction có thể có nhiều partial captures và nhiều refunds. Không loại các event chỉ vì transaction_id lặp lại; đó là quan hệ một-nhiều hợp lệ. Dùng payment_event_id để kiểm tra event duplicate.

### 2.4. Công thức đối soát

\[
Delta = NetPaid - ExpectedCollectible.
\]

- Delta = 0: khớp theo quy tắc và snapshot đã chọn.
- Delta < 0: thu thiếu so với expected amount.
- Delta > 0: thu thừa so với expected amount.

Đây là đối soát ở góc nhìn số tiền khách bị tính/hoàn. Nếu cần đối soát payout ròng sau phí provider, phải dùng settlement/payout ledger và công thức khác.

### 2.5. Xác định snapshot và thời điểm chốt

Mỗi lần chạy cần lưu:
- as_of_utc: thời điểm snapshot.
- ingestion_watermark_utc: đến thời điểm nào provider events đã được nạp đầy đủ.
- business_period: kỳ giao dịch theo định nghĩa nghiệp vụ.
- metric_version: phiên bản quy tắc tính expected amount và net payment.

Không so sánh transactions chốt ở cuối ngày với payment events mới nạp một phần. Một transaction chưa có event có thể chưa được thanh toán, đang pending, hoặc event chưa đến data platform. Phải phân biệt ba tình huống này.

## 3. Dữ liệu mẫu của dự án

Các bảng sau đủ nhỏ để kiểm tra bằng tay trước khi chạy code.

### 3.1. Transactions

| transaction_id | booking_id | created_at_utc | currency | expected_collectible_minor | booking_status |
| --- | --- | --- | --- | ---: | --- |
| T001 | B001 | 2026-11-01 09:00:00 | VND | 1100000 | COMPLETED |
| T002 | B002 | 2026-11-02 10:15:00 | VND | 800000 | CONFIRMED |
| T003 | B003 | 2026-11-03 11:30:00 | VND | 400000 | COMPLETED |
| T004 | B004 | 2026-11-04 14:00:00 | VND | 1400000 | COMPLETED |
| T005 | B005 | 2026-11-05 08:45:00 | VND | 0 | CANCELLED |

Trong ví dụ, T003 có expected amount 400.000 đồng sau một điều chỉnh được duyệt; T005 bị hủy và không phát sinh số tiền phải thu.

### 3.2. Payment events

| payment_event_id | transaction_id | event_type | event_status | amount_minor | currency |
| --- | --- | --- | --- | ---: | --- |
| P001 | T001 | CAPTURE | POSTED | 1100000 | VND |
| P002 | T002 | CAPTURE | POSTED | 500000 | VND |
| P003 | T002 | CAPTURE | POSTED | 250000 | VND |
| P004 | T003 | CAPTURE | POSTED | 500000 | VND |
| P005 | T003 | REFUND | POSTED | 100000 | VND |
| P006 | T004 | CAPTURE | POSTED | 1500000 | VND |
| P007 | T004 | REFUND | POSTED | 100000 | VND |
| P008 | T005 | VOID | POSTED | 0 | VND |
| P009 | T999 | CAPTURE | POSTED | 200000 | VND |
| P010 | T002 | CAPTURE | FAILED | 50000 | VND |

Một số điểm cần chú ý:
- T002 có hai capture hợp lệ, tổng 750.000 đồng; đây là partial captures, không phải duplicate chỉ vì cùng transaction_id.
- T003 có capture 500.000 và refund 100.000; net payment là 400.000.
- T004 có capture 1.500.000 và refund 100.000; net payment là 1.400.000.
- P008 là void, không phải capture.
- P009 tham chiếu T999 không có trong transactions; đây là orphan event.
- P010 failed, không được cộng vào net payment.

### 3.3. Kết quả kỳ vọng khi đối soát bằng tay

| Transaction | Expected | Net paid | Delta | Kết quả |
| --- | ---: | ---: | ---: | --- |
| T001 | 1.100.000 | 1.100.000 | 0 | MATCH |
| T002 | 800.000 | 750.000 | -50.000 | SHORT |
| T003 | 400.000 | 400.000 | 0 | MATCH |
| T004 | 1.400.000 | 1.400.000 | 0 | MATCH |
| T005 | 0 | 0 | 0 | MATCH |

Tổng expected amount của năm transactions là 3.700.000 đồng. Tổng net payment được liên kết với năm transactions là 3.650.000 đồng. Chênh lệch là -50.000 đồng, nằm ở T002. P009 trị giá 200.000 đồng phải được báo trong orphan exceptions, không tự ghép vào một transaction khác hoặc cộng vào tổng đã đối soát.

## 4. Chuẩn bị môi trường và tổ chức dữ liệu

Một cấu trúc dự án đơn giản:

~~~text
transaction-reconciliation/
├── data/
│   ├── raw/
│   │   ├── transactions.csv
│   │   └── payment_events.csv
│   ├── staging/
│   └── output/
├── notebooks/
├── src/
└── reports/
~~~

Nguyên tắc:
- data/raw/ là bản nguồn bất biến; không ghi đè sau khi đọc.
- staging/ chứa dữ liệu đã chuẩn hóa, có thể tái tạo từ raw.
- output/ chỉ chứa bảng phân tích/ngoại lệ được phép lưu.
- reports/ ghi phương pháp, kết quả, giới hạn và quyết định.
- Không lưu credential, token hoặc dữ liệu cá nhân không cần thiết trong notebook.
- Không đưa raw transaction/payment rows vào công cụ AI chưa được phê duyệt.

Ghi version của Python/R và packages, snapshot timestamp, file hash nếu quy trình yêu cầu, đường dẫn nguồn và tham số chạy. Một notebook chạy lại được trên cùng input cần tạo cùng kết quả, trừ những thành phần ngẫu nhiên có seed được khai báo.

## 5. Khám phá dữ liệu trước khi làm sạch

EDA giúp hiểu dữ liệu đang có trước khi áp quy tắc. Không bắt đầu bằng việc drop null hoặc duplicate hàng loạt.

### 5.1. Kiểm tra kích thước và schema

Với mỗi file, ghi:
- Số dòng và số cột.
- Tên cột, kiểu dữ liệu đọc vào và kiểu mong đợi.
- Dung lượng file.
- Min/max timestamp.
- Số transaction_id/event_id distinct.
- Số currency và status khác nhau.
- Số dòng có khóa hoặc amount bị thiếu.

### 5.2. Kiểm tra phân phối và miền giá trị

Đối với số tiền:
- Min, median, quantiles, max.
- Số amount âm, bằng 0 và null.
- Phân phối theo currency và event_type.
- Outlier theo transaction type.

Đối với thời gian:
- Khoảng ngày.
- Event xảy ra trước transaction creation.
- Ingestion delay = ingested_at - event_at.
- Số event đến sau watermark.
- Khoảng thời gian có đột biến row count.

Đối với category:
- Booking status.
- Event type/status.
- Currency.
- Nguồn/provider.
- Giá trị viết hoa/thường, khoảng trắng hoặc alias.

### 5.3. Kiểm tra duplicate theo đúng grain

Có hai tình huống khác nhau:

- transactions.transaction_id bị lặp: vi phạm grain nếu contract quy định một dòng cho mỗi transaction. Quarantine để điều tra; không tự chọn dòng đầu.
- payment_events.transaction_id bị lặp: bình thường vì một transaction có thể có nhiều event.
- payment_events.payment_event_id bị lặp: có thể là duplicate ingestion hoặc provider retry; kiểm tra provider_reference và payload trước khi xử lý.

Không dùng drop_duplicates() trên toàn bộ payment ledger vì có thể xóa partial capture/refund hợp lệ.

### 5.4. Lập data quality profile

| Kiểm tra | Công thức/logic | Mục đích |
| --- | --- | --- |
| Transaction key completeness | Non-null transaction_id / rows | Có khóa để đối soát? |
| Transaction key uniqueness | Distinct transaction_id / non-null rows | Có đúng grain? |
| Event key uniqueness | Distinct payment_event_id / non-null rows | Có duplicate event? |
| Amount validity | Amount parse được và không âm | Có giá trị hợp lệ? |
| Currency validity | Currency thuộc registry được duyệt | Có thể cộng cùng đơn vị? |
| Status validity | Status nằm trong domain đã định nghĩa | Có mapping chưa biết? |
| Referential integrity | Event transaction_id tồn tại ở transaction source | Có orphan event? |
| Temporal validity | Timestamp parse được, thứ tự hợp lý | Có lỗi thời gian? |
| Reconciliation coverage | Transactions có trạng thái đối soát xác định / eligible transactions | Có thể kết luận bao nhiêu? |

Báo cả số lỗi và tỷ lệ. Ví dụ “12 event lỗi trên 20.000 event (0,06%)” rõ hơn “dữ liệu có ít lỗi”.

## 6. Làm sạch dữ liệu có kiểm soát

### 6.1. Không sửa raw file

Đọc raw thành dataframe mới. Giữ cột nguồn hoặc thêm source_file, source_row_number, loaded_at_utc, run_id. Khi sửa một giá trị, ghi:
- Giá trị ban đầu.
- Giá trị chuẩn hóa.
- Rule áp dụng.
- Lý do.
- Thời điểm và phiên bản script.

### 6.2. Chuẩn hóa text và category

Có thể:
- Trim khoảng trắng đầu/cuối.
- Chuẩn hóa chữ hoa/thường.
- Map alias status theo bảng mapping được duyệt.
- Chuẩn hóa currency code.
- Giữ nguyên raw category để đối chiếu.

Không tự map status lạ sang một status gần giống. Ví dụ REFUNDED_PARTIAL không nhất thiết tương đương REFUNDED; cần business owner xác nhận.

### 6.3. Parse timestamp

- Parse với errors="coerce" hoặc chế độ tương đương để đưa giá trị không hợp lệ vào danh sách lỗi.
- Xác nhận timestamp nguồn có timezone hay đang là local time.
- Chuẩn hóa về UTC sau khi hiểu timezone gốc.
- Không gán UTC cho một timestamp local chưa rõ múi giờ.
- Giữ riêng event time và ingestion time.
- Không loại event đến muộn chỉ vì event time nằm ngoài ngày ingestion.

### 6.4. Xử lý amount

- Parse sang số nguyên theo currency minor unit.
- Không dùng float để cộng tiền.
- Không tự đổi amount âm thành dương bằng abs().
- Refund/chargeback lưu amount dương ở event source, dấu được xác định bởi event type khi tính net.
- Amount âm, không parse được hoặc amount zero ở event không cho phép cần được quarantine/review theo rule.
- Không cộng amount của nhiều currency trước khi có FX conversion policy.

### 6.5. Quarantine thay vì xóa

Tạo bảng quarantine riêng cho:
- Khóa null hoặc duplicate.
- Timestamp không parse được.
- Amount không hợp lệ.
- Currency không biết.
- Status/event type ngoài domain.
- Orphan events.
- Currency mismatch.
- Duplicate provider event.
- Bất thường về thời gian hoặc số tiền.

Một số dòng có thể hợp lệ về nghiệp vụ nhưng chưa đủ điều kiện đối soát, ví dụ PENDING hoặc event đến sau watermark. Phân biệt PENDING, REVIEW_EXCEPTION và INVALID; không gộp tất cả thành “bad data”.

## 7. Quy trình đối soát

### 7.1. Kiểm tra điều kiện trước khi tính

Trước khi so sánh:
1. Xác nhận snapshot transactions và payment ledger có cùng cutoff/as-of.
2. Xác nhận ingestion watermark của payment provider.
3. Xác nhận expected collectible amount dùng cùng định nghĩa và currency.
4. Xác nhận chỉ event POSTED được tính.
5. Xác nhận mapping CAPTURE/REFUND/CHARGEBACK/VOID.
6. Kiểm tra duplicate event và foreign key.
7. Kiểm tra event currency khớp transaction currency.

Nếu ledger chưa complete, không xem transaction không có event là đã thanh toán 0 đồng. Đánh dấu PENDING_RECON hoặc chờ watermark theo quy trình.

### 7.2. Tổng hợp payment events

Ở mỗi transaction và currency:

\[
NetPaid_{t,c} =
\sum PostedCapture_{t,c}
-\sum PostedRefund_{t,c}
-\sum PostedChargeback_{t,c}.
\]

Không đưa vào net:
- Pending capture.
- Failed capture.
- Void authorization.
- Event không liên kết được.
- Event sai currency.
- Duplicate event chưa được xác minh.

### 7.3. Phân loại kết quả

| Trạng thái | Điều kiện | Hành động |
| --- | --- | --- |
| MATCH | Delta bằng 0 và quality checks pass | Có thể đóng đối soát theo snapshot |
| SHORT | Net paid thấp hơn expected | Kiểm tra partial capture, payment failure hoặc thiếu event |
| OVER | Net paid cao hơn expected | Kiểm tra duplicate capture, refund thiếu hoặc expected amount |
| PENDING_RECON | Chưa đủ watermark/settlement window hoặc còn event pending | Chờ và chạy lại theo lịch |
| REVIEW_EXCEPTION | Orphan, currency mismatch, duplicate hoặc dữ liệu cần review | Điều tra, không tự sửa |
| INVALID | Không thể xác định transaction/event hợp lệ theo contract | Quarantine, sửa nguồn theo quy trình |

Nếu có tolerance, phải định nghĩa theo currency và quy tắc nghiệp vụ. Với ví dụ VND nguyên đồng, tolerance bằng 0. Không tự đặt tolerance để ép các giao dịch khớp.

### 7.4. Kiểm tra refund và chargeback

Ngoài delta:
- Tổng refund không nên vượt capture hợp lệ nếu không có cơ chế reversal riêng.
- Chargeback có thể phát sinh sau kỳ booking; cần xác định period attribution.
- Refund có thể được ghi nhận ở kỳ khác với capture; báo cả event date và transaction date.
- Refund pending không được coi là đã hoàn tiền.
- Reversal của refund/chargeback phải có event type riêng và mapping được duyệt.

## 8. Python: khám phá và chuẩn hóa dữ liệu

Ví dụ dùng pandas. Các file CSV có schema như phần 2; đường dẫn là ví dụ. Chạy trong môi trường được phê duyệt với dữ liệu được phép truy cập.

~~~python
from pathlib import Path
from decimal import Decimal, InvalidOperation
import pandas as pd

DATA = Path("data/raw")

raw_tx = pd.read_csv(DATA / "transactions.csv", dtype="string")
raw_pay = pd.read_csv(DATA / "payment_events.csv", dtype="string")

# Preserve raw data. All transformations happen in new dataframes.
tx = raw_tx.copy()
pay = raw_pay.copy()

print("transactions:", raw_tx.shape)
print("payment events:", raw_pay.shape)
print(raw_tx.dtypes)
print(raw_pay.dtypes)

print("transaction nulls:")
print(raw_tx.isna().sum())

print("payment nulls:")
print(raw_pay.isna().sum())

print("booking statuses:")
print(raw_tx["booking_status"].value_counts(dropna=False))

print("event types/statuses:")
print(raw_pay[["event_type", "event_status"]].value_counts(dropna=False))

# Normalize text fields while retaining raw_tx/raw_pay.
for col in ["transaction_id", "booking_id", "currency", "booking_status"]:
    tx[col] = tx[col].str.strip()

for col in [
    "payment_event_id", "transaction_id", "currency",
    "event_type", "event_status", "provider_reference",
]:
    pay[col] = pay[col].str.strip()

tx["transaction_id"] = tx["transaction_id"].replace("", pd.NA)
tx["currency"] = tx["currency"].str.upper().replace("", pd.NA)
tx["booking_status"] = tx["booking_status"].str.upper()

pay["payment_event_id"] = pay["payment_event_id"].replace("", pd.NA)
pay["transaction_id"] = pay["transaction_id"].replace("", pd.NA)
pay["currency"] = pay["currency"].str.upper().replace("", pd.NA)
pay["event_type"] = pay["event_type"].str.upper()
pay["event_status"] = pay["event_status"].str.upper()

tx["created_at_utc"] = pd.to_datetime(
    tx["created_at_utc"], utc=True, errors="coerce"
)
pay["event_at_utc"] = pd.to_datetime(
    pay["event_at_utc"], utc=True, errors="coerce"
)
pay["ingested_at_utc"] = pd.to_datetime(
    pay["ingested_at_utc"], utc=True, errors="coerce"
)

def parse_minor_units(value):
    if pd.isna(value) or str(value).strip() == "":
        return pd.NA
    try:
        amount = Decimal(str(value).strip())
    except InvalidOperation:
        return pd.NA
    if not amount.is_finite() or amount != amount.to_integral_value():
        return pd.NA
    if amount < -(2**63) or amount > (2**63 - 1):
        return pd.NA
    return int(amount)

tx["expected_num"] = (
    tx["expected_collectible_minor"].map(parse_minor_units).astype("Int64")
)
pay["amount_num"] = (
    pay["amount_minor"].map(parse_minor_units).astype("Int64")
)

print("transaction date range:",
      tx["created_at_utc"].min(), tx["created_at_utc"].max())
print("payment event date range:",
      pay["event_at_utc"].min(), pay["event_at_utc"].max())
~~~

Các lệnh value_counts, isna và date range chỉ là bước khám phá. Không tự động loại một market hoặc status chỉ vì số lượng thấp.

## 9. Python: kiểm tra khóa, quarantine và đối soát

### 9.1. Kiểm tra transaction rows

~~~python
allowed_booking_status = {
    "CONFIRMED", "COMPLETED", "CANCELLED", "PENDING"
}

tx_duplicate = (
    tx["transaction_id"].isna()
    | tx["transaction_id"].duplicated(keep=False)
)

tx_invalid = (
    tx["created_at_utc"].isna()
    | tx["expected_num"].isna()
    | tx["expected_num"].lt(0).fillna(True)
    | tx["expected_num"].mod(1).ne(0).fillna(True)
    | tx["currency"].isna()
    | ~tx["booking_status"].isin(allowed_booking_status)
)

tx_quarantine = tx.loc[tx_duplicate | tx_invalid].copy()
tx_valid = tx.loc[~(tx_duplicate | tx_invalid)].copy()

tx_valid["expected_collectible_minor"] = (
    tx_valid["expected_num"].astype("int64")
)

print("valid transactions:", len(tx_valid))
print("quarantined transactions:", len(tx_quarantine))
~~~

Quarantine giữ nguyên bản ghi và cần có issue codes trong pipeline thực tế. Đoạn ví dụ dùng hai dataframe để minh họa; production nên tạo một cột issue_codes với một hoặc nhiều lý do cho mỗi dòng.

### 9.2. Kiểm tra payment event rows

~~~python
allowed_event_types = {"CAPTURE", "REFUND", "CHARGEBACK", "VOID"}
allowed_event_status = {"POSTED", "PENDING", "FAILED"}

pay_duplicate = (
    pay["payment_event_id"].isna()
    | pay["payment_event_id"].duplicated(keep=False)
)

pay_invalid = (
    pay["transaction_id"].isna()
    | pay["event_at_utc"].isna()
    | pay["ingested_at_utc"].isna()
    | pay["amount_num"].isna()
    | pay["amount_num"].lt(0).fillna(True)
    | pay["amount_num"].mod(1).ne(0).fillna(True)
    | pay["currency"].isna()
    | ~pay["event_type"].isin(allowed_event_types)
    | ~pay["event_status"].isin(allowed_event_status)
    | (
        pay["event_type"].ne("VOID")
        & pay["amount_num"].le(0).fillna(True)
    )
)

pay_quarantine = pay.loc[pay_duplicate | pay_invalid].copy()
pay_valid = pay.loc[~(pay_duplicate | pay_invalid)].copy()
pay_valid["amount_minor"] = pay_valid["amount_num"].astype("int64")

print("valid payment events:", len(pay_valid))
print("quarantined payment events:", len(pay_quarantine))
print("event status counts:")
print(pay_valid["event_status"].value_counts(dropna=False))
~~~

FAILED và PENDING không phải duplicate hoặc invalid chỉ vì chúng không được tính vào net payment. Chúng là trạng thái cần báo riêng. Một provider retry có thể tạo cùng provider_reference; cần idempotency rule đã được provider/data owner xác nhận trước khi loại event.

### 9.3. Liên kết, tìm orphan và currency mismatch

~~~python
posted = pay_valid.loc[
    pay_valid["event_status"].eq("POSTED")
].copy()

tx_lookup = tx_valid[["transaction_id", "currency"]].rename(
    columns={"currency": "transaction_currency"}
)

linked = posted.merge(
    tx_lookup,
    on="transaction_id",
    how="left",
    indicator=True,
    validate="many_to_one",
)

orphan_events = linked.loc[linked["_merge"].eq("left_only")].copy()

currency_mismatch = linked.loc[
    linked["_merge"].eq("both")
    & linked["currency"].ne(linked["transaction_currency"])
].copy()

usable = linked.loc[
    linked["_merge"].eq("both")
    & linked["currency"].eq(linked["transaction_currency"])
    & linked["event_type"].ne("VOID")
].copy()

print("orphan posted events:", len(orphan_events))
print("currency mismatch events:", len(currency_mismatch))
~~~

validate="many_to_one" giúp phát hiện transaction lookup không còn unique. Nếu join thất bại vì duplicate transaction keys, dừng để xử lý grain thay vì để số tiền bị nhân lên.

### 9.4. Tính net payment và reconciliation status

Chỉ chạy phần này khi data owner xác nhận payment ledger đã đầy đủ tới ingestion watermark đã chọn. Nếu snapshot chưa complete, giao dịch không có event phải được đánh dấu pending thay vì mặc định paid = 0.

~~~python
ledger_snapshot_complete = True  # Set only after checking the provider watermark.
if not ledger_snapshot_complete:
    raise RuntimeError("Payment ledger is not complete for this snapshot")

sign = {
    "CAPTURE": 1,
    "REFUND": -1,
    "CHARGEBACK": -1,
}

usable["signed_minor"] = (
    usable["amount_minor"]
    * usable["event_type"].map(sign).astype("int64")
)

ledger_by_tx = (
    usable.groupby(["transaction_id", "currency"], as_index=False)
    .agg(
        net_paid_minor=("signed_minor", "sum"),
        posted_event_count=("payment_event_id", "nunique"),
    )
)

recon = tx_valid.merge(
    ledger_by_tx,
    on=["transaction_id", "currency"],
    how="left",
    validate="one_to_one",
)

recon["net_paid_minor"] = (
    recon["net_paid_minor"].fillna(0).astype("int64")
)
recon["delta_minor"] = (
    recon["net_paid_minor"] - recon["expected_collectible_minor"]
)

recon["recon_status"] = "MATCH"
recon.loc[recon["delta_minor"].lt(0), "recon_status"] = "SHORT"
recon.loc[recon["delta_minor"].gt(0), "recon_status"] = "OVER"

pending_ids = set(
    pay_valid.loc[
        pay_valid["event_status"].eq("PENDING"), "transaction_id"
    ].dropna()
)
bad_event_ids = set(pay_quarantine["transaction_id"].dropna())
currency_issue_ids = set(currency_mismatch["transaction_id"].dropna())

recon.loc[
    recon["transaction_id"].isin(pending_ids),
    "recon_status"
] = "PENDING_RECON"

recon.loc[
    recon["transaction_id"].isin(bad_event_ids | currency_issue_ids),
    "recon_status"
] = "REVIEW_EXCEPTION"

print(recon[[
    "transaction_id", "currency", "expected_collectible_minor",
    "net_paid_minor", "delta_minor", "recon_status"
]])
~~~

Trong pipeline thật, cần bổ sung issue code chi tiết cho từng transaction và giữ riêng orphan events. Nếu event bị quarantine nhưng có transaction_id, transaction liên quan phải được review; không được kết luận MATCH chỉ vì event đó bị bỏ khỏi phép cộng.

### 9.5. Tổng hợp kết quả

~~~python
summary = (
    recon.groupby(["currency", "recon_status"], as_index=False)
    .agg(
        transaction_count=("transaction_id", "nunique"),
        expected_minor=("expected_collectible_minor", "sum"),
        net_paid_minor=("net_paid_minor", "sum"),
        delta_minor=("delta_minor", "sum"),
    )
)

print(summary)
print("orphan posted amount by currency:")
print(
    orphan_events.groupby("currency", as_index=False)
    .agg(orphan_event_count=("payment_event_id", "nunique"),
         orphan_amount_minor=("amount_num", "sum"))
)
~~~

Không gộp các currency vào một tổng duy nhất. Khi báo cáo theo market hoặc thời gian, phải xác định rõ transaction được gán vào kỳ theo created_at, event theo event_at hay ingestion theo ingested_at.

## 10. R: khám phá, làm sạch và đối soát

Ví dụ dùng readr, dplyr, stringr và lubridate. Tên file và schema giống phần Python.

### 10.1. Đọc và khám phá

~~~r
library(readr)
library(dplyr)
library(stringr)
library(lubridate)

raw_tx <- read_csv(
  "data/raw/transactions.csv",
  col_types = cols(.default = col_character()),
  show_col_types = FALSE
)

raw_pay <- read_csv(
  "data/raw/payment_events.csv",
  col_types = cols(.default = col_character()),
  show_col_types = FALSE
)

tx <- raw_tx
pay <- raw_pay

dim(raw_tx)
dim(raw_pay)
summary(raw_tx)
summary(raw_pay)

colSums(is.na(raw_tx))
colSums(is.na(raw_pay))

count(raw_tx, booking_status, sort = TRUE)
count(raw_pay, event_type, event_status, sort = TRUE)
~~~

### 10.2. Chuẩn hóa và quarantine transactions

~~~r
tx <- tx %>%
  mutate(
    transaction_id = na_if(str_trim(transaction_id), ""),
    booking_id = str_trim(booking_id),
    currency = na_if(str_to_upper(str_trim(currency)), ""),
    booking_status = str_to_upper(str_trim(booking_status)),
    created_at_utc = ymd_hms(created_at_utc, tz = "UTC", quiet = TRUE),
    expected_num = parse_double(expected_collectible_minor)
  )

allowed_booking_status <- c(
  "CONFIRMED", "COMPLETED", "CANCELLED", "PENDING"
)

tx <- tx %>%
  group_by(transaction_id) %>%
  mutate(duplicate_transaction = is.na(first(transaction_id)) | n() > 1) %>%
  ungroup() %>%
  mutate(
    invalid_transaction =
      is.na(created_at_utc) |
      is.na(expected_num) |
      expected_num < 0 |
      expected_num != floor(expected_num) |
      is.na(currency) |
      !booking_status %in% allowed_booking_status
  )

tx_quarantine <- tx %>%
  filter(duplicate_transaction | invalid_transaction)

tx_valid <- tx %>%
  filter(!duplicate_transaction, !invalid_transaction) %>%
  mutate(expected_collectible_minor = as.numeric(expected_num))
~~~

Trong dự án lớn, có thể dùng count(transaction_id) để lập bảng duplicate key riêng và lưu issue codes. Không chọn tùy ý một bản ghi trong nhóm duplicate để giữ lại.

### 10.3. Chuẩn hóa payment events

Ví dụ R dùng numeric cho các số tiền nhỏ trong bộ dữ liệu giả lập. Numeric của R là double; số nguyên chỉ được biểu diễn chính xác tới 2^53. Nếu dữ liệu production có amount vượt giới hạn này, dùng kiểu integer64 (ví dụ package bit64) hoặc decimal arithmetic xuyên suốt thay vì parse sang double.

~~~r
pay <- pay %>%
  mutate(
    payment_event_id = na_if(str_trim(payment_event_id), ""),
    transaction_id = na_if(str_trim(transaction_id), ""),
    currency = na_if(str_to_upper(str_trim(currency)), ""),
    event_type = str_to_upper(str_trim(event_type)),
    event_status = str_to_upper(str_trim(event_status)),
    event_at_utc = ymd_hms(event_at_utc, tz = "UTC", quiet = TRUE),
    ingested_at_utc = ymd_hms(ingested_at_utc, tz = "UTC", quiet = TRUE),
    amount_num = parse_double(amount_minor)
  )

allowed_event_types <- c("CAPTURE", "REFUND", "CHARGEBACK", "VOID")
allowed_event_status <- c("POSTED", "PENDING", "FAILED")

pay <- pay %>%
  group_by(payment_event_id) %>%
  mutate(duplicate_event = is.na(first(payment_event_id)) | n() > 1) %>%
  ungroup() %>%
  mutate(
    invalid_event =
      is.na(transaction_id) |
      is.na(event_at_utc) |
      is.na(ingested_at_utc) |
      is.na(amount_num) |
      amount_num < 0 |
      amount_num != floor(amount_num) |
      is.na(currency) |
      !event_type %in% allowed_event_types |
      !event_status %in% allowed_event_status |
      (event_type != "VOID" & amount_num <= 0)
  )

pay_quarantine <- pay %>%
  filter(duplicate_event | invalid_event)

pay_valid <- pay %>%
  filter(!duplicate_event, !invalid_event) %>%
  mutate(amount_minor = as.numeric(amount_num))
~~~

### 10.4. Link payment events và tính net

Chỉ chạy phần này sau khi xác nhận payment ledger đã đầy đủ tới ingestion watermark. Nếu feed chưa hoàn tất, không được hiểu transaction không có event là paid bằng 0.

~~~r
ledger_snapshot_complete <- TRUE  # Set only after verifying the provider watermark.
if (!ledger_snapshot_complete) {
  stop("Payment ledger is not complete for this snapshot")
}
~~~

~~~r
posted <- pay_valid %>%
  filter(event_status == "POSTED") %>%
  left_join(
    tx_valid %>% select(transaction_id, transaction_currency = currency),
    by = "transaction_id"
  )

orphan_events <- posted %>%
  filter(is.na(transaction_currency))

currency_mismatch <- posted %>%
  filter(!is.na(transaction_currency), currency != transaction_currency)

usable <- posted %>%
  filter(
    !is.na(transaction_currency),
    currency == transaction_currency,
    event_type != "VOID"
  ) %>%
  mutate(
    signed_minor = case_when(
      event_type == "CAPTURE" ~ amount_minor,
      event_type %in% c("REFUND", "CHARGEBACK") ~ -amount_minor,
      TRUE ~ 0
    )
  )

ledger_by_tx <- usable %>%
  group_by(transaction_id, currency) %>%
  summarise(
    net_paid_minor = sum(signed_minor),
    posted_event_count = n_distinct(payment_event_id),
    .groups = "drop"
  )

recon <- tx_valid %>%
  left_join(
    ledger_by_tx,
    by = c("transaction_id", "currency")
  ) %>%
  mutate(
    net_paid_minor = coalesce(net_paid_minor, 0),
    delta_minor = net_paid_minor - expected_collectible_minor,
    recon_status = case_when(
      delta_minor == 0 ~ "MATCH",
      delta_minor < 0 ~ "SHORT",
      delta_minor > 0 ~ "OVER"
    )
  )

pending_ids <- pay_valid %>%
  filter(event_status == "PENDING") %>%
  pull(transaction_id)

exception_ids <- unique(c(
  pay_quarantine$transaction_id,
  currency_mismatch$transaction_id
))

recon <- recon %>%
  mutate(
    recon_status = case_when(
      transaction_id %in% pending_ids ~ "PENDING_RECON",
      transaction_id %in% exception_ids ~ "REVIEW_EXCEPTION",
      TRUE ~ recon_status
    )
  )

print(recon)
print(orphan_events)
print(currency_mismatch)
~~~

Trước khi thay NA net payment thành 0, phải xác nhận ledger snapshot complete. Nếu provider feed chưa qua watermark, các transaction chưa có event cần được giữ ở trạng thái chờ.

## 11. Diễn giải kết quả và điều tra ngoại lệ

### 11.1. Đọc bảng đối soát

Với dữ liệu mẫu:
- T001 khớp: capture 1.100.000.
- T002 thu thiếu 50.000: hai capture tổng 750.000 so với expected 800.000.
- T003 khớp: capture 500.000 trừ refund 100.000.
- T004 khớp: capture 1.500.000 trừ refund 100.000.
- T005 khớp ở mức 0; void không được xem là tiền đã thu.
- P009 là orphan event 200.000; cần điều tra transaction_id T999 ở nguồn booking hoặc mapping provider.

Không tự động sửa T002 bằng cách cộng event FAILED P010. Failed event không phải tiền đã thu. Cần kiểm tra provider reference, retry, capture bổ sung hoặc lỗi ingestion theo đúng nguồn.

### 11.2. Ma trận điều tra

| Ngoại lệ | Nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| SHORT | Capture một phần, event đến muộn, payment failure | Tra provider reference, watermark, retry history |
| OVER | Duplicate capture, refund thiếu, expected amount sai | Kiểm tra idempotency, refund events, pricing snapshot |
| Orphan event | Transaction không có trong snapshot, sai key hoặc sai kỳ | Kiểm tra booking source và event mapping |
| Currency mismatch | Mapping currency lỗi, FX/settlement khác currency | Xác minh provider contract và FX record |
| Duplicate event | Retry hoặc duplicate ingestion | So provider event ID, reference và payload |
| Pending | Provider chưa hoàn tất | Chờ settlement/timeout theo SLA |
| Invalid amount | Parse lỗi, đơn vị sai, dấu sai | Đối chiếu raw payload và currency exponent |

### 11.3. Không biến ngoại lệ thành kết luận gian lận

Một giao dịch thu thiếu hoặc orphan event không tự chứng minh fraud. Có thể do partial capture, ingestion delay, refund timing, sai khóa hoặc mapping. Gắn nhãn rủi ro cần bằng chứng, quy trình và owner phù hợp.

### 11.4. Theo dõi tỷ lệ đối soát

Có thể theo dõi:
- Match rate theo số giao dịch.
- Match rate theo giá trị tiền.
- Short/over count và amount.
- Orphan event count/value.
- Duplicate event rate.
- Pending age.
- Currency mismatch.
- Reconciliation completion lag.

Luôn ghi rõ denominator. Ví dụ match rate theo count khác match rate theo amount; một giao dịch lớn có thể chi phối amount mismatch dù chỉ có một transaction lỗi.

## 12. Bài tập độc lập

*Bài tập dùng dữ kiện giả định dưới đây; không cộng dồn với dữ liệu mẫu ở phần 3. Hãy tự giải trước khi đọc phần lời giải.*

Một kỳ đối soát có ba giao dịch và sáu payment events:

**Transactions**

| transaction_id | currency | expected_collectible_minor | booking_status |
| --- | --- | ---: | --- |
| X101 | VND | 600000 | COMPLETED |
| X102 | VND | 900000 | CONFIRMED |
| X103 | USD | 10000 | COMPLETED |

**Payment events**

| payment_event_id | transaction_id | event_type | event_status | amount_minor | currency |
| --- | --- | --- | --- | ---: | --- |
| Q001 | X101 | CAPTURE | POSTED | 400000 | VND |
| Q002 | X101 | CAPTURE | POSTED | 200000 | VND |
| Q003 | X102 | CAPTURE | POSTED | 900000 | VND |
| Q004 | X102 | REFUND | POSTED | 100000 | VND |
| Q005 | X103 | CAPTURE | POSTED | 10000 | USD |
| Q006 | X999 | CAPTURE | POSTED | 50000 | VND |

### Câu hỏi

1. Xác định grain của hai bảng và cardinality khi join.
2. Tính net paid cho X101, X102 và X103.
3. Tính delta và phân loại từng transaction.
4. Xác định orphan event.
5. Có được cộng 10.000 USD với các amount VND để tính một grand total không?
6. Nếu Q004 là PENDING thay vì POSTED, net paid của X102 thay đổi thế nào?
7. Nếu Q002 bị lặp payment_event_id, cần xử lý ra sao?
8. Nêu ba kiểm tra cần hoàn thành trước khi kết luận X101 đã được thanh toán đủ.
9. Đề xuất một bảng exception report cho Finance.
10. Viết hai câu kết luận: một câu cho kết quả đã xác định và một câu nêu điều còn cần điều tra.

## 13. Lời giải gợi ý

### 13.1. Grain và join

- Transactions: một dòng mỗi transaction_id.
- Payment events: một dòng mỗi payment_event_id.
- Quan hệ: một transaction có thể có nhiều payment events, tức one-to-many.
- Join phải kiểm tra transaction lookup unique; không join payment events với bảng transaction có duplicate key.

### 13.2. Net paid và delta

| Transaction | Net paid | Expected | Delta | Status |
| --- | ---: | ---: | ---: | --- |
| X101 | 400.000 + 200.000 = 600.000 VND | 600.000 | 0 | MATCH |
| X102 | 900.000 - 100.000 = 800.000 VND | 900.000 | -100.000 | SHORT |
| X103 | 10.000 USD | 10.000 USD | 0 | MATCH |

X999 là orphan event 50.000 VND vì không có transaction tương ứng trong bảng transactions.

Không cộng USD với VND. Nếu cần quy đổi, phải dùng FX rate, nguồn tỷ giá, thời điểm và currency conversion policy đã được duyệt.

### 13.3. Pending, duplicate và kiểm tra

Nếu Q004 là PENDING, chỉ 900.000 VND capture được tính là posted net tại snapshot; tuy nhiên transaction cần được đánh dấu PENDING_RECON nếu còn pending event, không kết luận SHORT cuối cùng cho tới khi trạng thái được giải quyết.

Nếu Q002 lặp payment_event_id, quarantine các dòng cùng ID, kiểm tra provider reference/payload và idempotency. Không tùy tiện giữ một bản ghi nếu chưa xác định dòng canonical.

Trước khi xác nhận X101:
- Snapshot payment ledger đã qua ingestion watermark.
- Hai capture có event ID duy nhất và status POSTED.
- Currency khớp, expected amount đúng version và cùng transaction_id.
- Không có refund/chargeback posted khác trong cửa sổ đối soát.

### 13.4. Exception report

Một exception report hữu ích có:
- transaction_id hoặc payment_event_id.
- Exception type.
- Expected amount và net paid theo currency.
- Delta.
- Event count và provider reference.
- Event time, ingestion time và snapshot.
- Source file/version.
- Owner điều tra.
- Next action, due date và resolution status.

Kết luận mẫu:

> “Trong snapshot giả định, X101 và X103 khớp với expected amount trong từng currency; X102 có net posted payment 800.000 VND, thấp hơn expected 100.000 VND. Event Q006 là orphan 50.000 VND và cần được điều tra riêng. Nếu event còn pending hoặc ledger chưa qua watermark, trạng thái cuối cùng phải chờ xác nhận trước khi đóng kỳ.”

## 14. Sản phẩm bàn giao và tiêu chuẩn chất lượng

Một dự án thực hành tốt nên bàn giao các artifact sau:

| Artifact | Nội dung tối thiểu |
| --- | --- |
| Data contract | Grain, key, field, type, currency, status, source owner |
| EDA profile | Shape, types, distributions, nulls, duplicates, time ranges |
| Cleaning rules | Mapping, parse rules, invalid conditions, version |
| Quarantine report | Record key, issue code, source reference, resolution |
| Reconciliation table | Expected, net paid, delta, status, currency |
| Exception report | Orphan, mismatch, pending, duplicate, invalid |
| Summary report | Counts, amounts, match rate, caveats, snapshot |
| Reproducible code | Python/R script hoặc notebook có tham số và version |

### 14.1. Tiêu chí nghiệm thu kỹ thuật

- Raw source không bị ghi đè.
- Không mất dấu vết source row.
- Không có duplicate key chưa giải quyết trong bảng canonical.
- Không có join fanout làm nhân số tiền.
- Tiền được tính bằng integer minor units hoặc decimal chính xác.
- Không cộng khác currency khi chưa quy đổi.
- Failed/Pending/Void được xử lý theo đúng semantics.
- Orphan events được báo riêng.
- Kết quả có thể tái lập từ cùng snapshot.
- Mọi ngoại lệ có issue code và owner/action.

### 14.2. Tiêu chí nghiệm thu phân tích

- Expected amount và net paid có định nghĩa tương thích.
- Transaction date, event date và ingestion date không bị đánh đồng.
- Denominator của match rate được nêu rõ.
- Snapshot completeness và watermark được ghi.
- Phân biệt data error, timing difference và business exception.
- Không suy diễn fraud hoặc nguyên nhân chỉ từ delta.
- Báo giới hạn của dữ liệu và điều kiện cần để kết luận.

## 15. Checklist trước khi đóng dự án

### A. Nguồn và khám phá

- [ ] Có data owner và định nghĩa nguồn.
- [ ] Đã ghi snapshot/as-of và ingestion watermark.
- [ ] Grain và primary key của từng bảng được xác nhận.
- [ ] Đã kiểm tra row count, schema, null, duplicate và status.
- [ ] Đã kiểm tra thời gian, currency và phân phối amount.
- [ ] Đã xác định source coverage và khoảng thời gian thiếu.

### B. Làm sạch

- [ ] Raw files được giữ nguyên.
- [ ] Parse errors được quarantine.
- [ ] Text/status mapping có rule được duyệt.
- [ ] Timezone được xác nhận trước khi chuẩn hóa UTC.
- [ ] Amount dùng integer/decimal chính xác.
- [ ] Không dùng abs() để che dấu amount âm.
- [ ] Không drop duplicate payment events theo transaction_id.
- [ ] Duplicate event IDs có quy trình idempotency review.

### C. Đối soát

- [ ] Expected amount có source và version.
- [ ] Chỉ POSTED capture/refund/chargeback được tính theo rule.
- [ ] VOID, PENDING và FAILED không bị coi là settled cash.
- [ ] Payment events join đúng transaction và currency.
- [ ] Orphan/currency mismatch được báo riêng.
- [ ] Snapshot đủ watermark trước khi coi missing payment là zero.
- [ ] Delta và tolerance được định nghĩa theo currency.
- [ ] Không cộng nhiều currency nếu chưa có FX rule.
- [ ] Refund/chargeback timing được kiểm tra theo kỳ.

### D. Báo cáo và bàn giao

- [ ] Match rate theo count và amount có denominator rõ.
- [ ] Exceptions có owner, action và resolution status.
- [ ] Không suy luận fraud từ ngoại lệ chưa điều tra.
- [ ] Code có thể chạy lại và có version.
- [ ] Summary nêu snapshot, assumptions và limitations.
- [ ] Artifact không chứa credential hoặc dữ liệu cá nhân không cần thiết.

## Ghi nhớ

Đối soát tốt bắt đầu bằng **grain và data contract**, không bắt đầu bằng một lệnh join. Transactions và payment events có quan hệ one-to-many; partial captures và refunds là các sự kiện hợp lệ. Chỉ những event đã POSTED, đúng currency và được liên kết hợp lệ mới tham gia phép tính net payment theo quy tắc đã thống nhất.

Làm sạch cần giữ nguyên nguồn, quarantine dữ liệu không hợp lệ và ghi lại mọi mapping. Một giao dịch không khớp có thể là thu thiếu, thu thừa, event đến muộn, orphan, currency mismatch hoặc khác biệt định nghĩa. Hãy phân loại trước khi hành động.

Trong **DATA_ANALYTICS**, dự án này minh họa cách biến một câu hỏi kinh doanh thành quy trình khám phá, kiểm tra và đối soát có thể tái lập bằng Python hoặc R. Kết quả đáng tin không chỉ là một con số tổng; đó còn là bằng chứng về nguồn, quy tắc, ngoại lệ, giới hạn và bước tiếp theo có owner.

