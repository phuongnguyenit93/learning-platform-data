# Chốt ngày ghi nhận, đơn hủy và chính sách hoàn tiền trong từ điển chỉ số

> **Chương:** Dự án tổng hợp Data Analyst  
> **Module:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu capstone:** thiết kế từ điển chỉ số có thể kiểm chứng cho vòng đời đơn hàng; phân biệt ngày tạo đơn, ngày thanh toán được ghi nhận, ngày hủy và ngày hoàn tiền; xác định cách xử lý đơn hủy trước/sau thanh toán; tách hoàn tiền theo thời điểm và theo cohort đơn; xây dựng SQL/Python đối soát số đơn và số tiền; trình bày giả định, giới hạn và quyết định cần nghiệp vụ/Finance phê duyệt.

## 1. Bối cảnh và câu hỏi kinh doanh

Một doanh nghiệp thương mại điện tử có nhiều báo cáo cùng mang tên “doanh thu theo ngày” nhưng cho kết quả khác nhau. Báo cáo vận hành nhóm đơn theo ngày khách bấm đặt hàng; báo cáo thanh toán nhóm theo ngày payment gateway xác nhận capture; báo cáo tài chính dùng ngày ghi nhận theo chính sách kế toán. Khi đơn bị hủy sau khi thanh toán, nhóm vận hành trừ toàn bộ giá trị đơn khỏi ngày đặt hàng, trong khi nhóm thanh toán chỉ ghi khoản refund vào ngày giao dịch hoàn tiền được xác nhận. Một số dashboard lại coi mọi đơn hủy là chưa từng tạo doanh thu.

Điều này làm số liệu giữa các nhóm khó đối chiếu. Một đơn có thể được tạo trong ngày này, capture trong ngày khác, hủy sau đó và hoàn tiền vào một ngày tiếp theo. Nếu chỉ dùng một cột ngày hoặc một trạng thái cuối cùng, lịch sử giao dịch sẽ bị viết lại.

**Câu hỏi capstone:** làm thế nào định nghĩa nhất quán ngày ghi nhận đơn hàng, đơn hủy và hoàn tiền trong từ điển chỉ số để báo cáo theo ngày và theo cohort trả lời đúng câu hỏi, không đếm trùng, không xóa lịch sử thanh toán và có thể đối soát?

Đầu ra cần bàn giao:

1. Từ điển chỉ số có tên, định nghĩa, grain, ngày ghi nhận, bộ lọc, mẫu số và ngoại lệ;
2. Bảng sự kiện hoặc fact table thể hiện được các mốc tạo, capture, hủy và refund;
3. SQL/Python tính được chỉ số theo event date và order cohort;
4. Bộ kiểm tra chất lượng và đối soát;
5. Báo cáo ngắn nêu số liệu, giả định, rủi ro và quyết định cần phê duyệt.

## 2. Phạm vi và quy ước của bộ dữ liệu thực hành

Toàn bộ ID, timestamp và số tiền trong capstone là **dữ liệu giả định để học tập**, không phải giao dịch thật. Đơn vị tiền là VND.

### 2.1. Múi giờ và thời điểm chốt dữ liệu

- Timestamp nguồn được lưu dưới dạng UTC.
- Báo cáo kinh doanh dùng múi giờ Asia/Ho_Chi_Minh (UTC+7).
- Cửa sổ dữ liệu minh họa: từ đầu ngày 01/05/2026 đến hết ngày 07/05/2026 theo giờ Việt Nam.
- Thời điểm as-of của bộ dữ liệu: 08/05/2026 00:00:00 giờ Việt Nam.
- Chỉ các capture thành công và refund có trạng thái settled được tính vào các metric tương ứng.

Khi chuyển timestamp sang ngày địa phương, phải chuyển timezone **trước khi** cắt phần ngày. Ví dụ 30/04/2026 18:00 UTC là 01/05/2026 01:00 tại Việt Nam, thuộc ngày 01/05 trong báo cáo địa phương.

### 2.2. Bảng orders

Mỗi dòng là một order; order_id là khóa dự kiến duy nhất trong fixture.

| order_id | customer_id | created_at_utc | order_amount_vnd |
|:--|:--|:--|--:|
| A1001 | C01 | 2026-04-30 17:30:00Z | 100.000 |
| A1002 | C02 | 2026-04-30 19:00:00Z | 120.000 |
| A1003 | C03 | 2026-05-01 05:00:00Z | 80.000 |
| A1004 | C01 | 2026-05-02 02:00:00Z | 200.000 |
| A1005 | C04 | 2026-05-02 16:30:00Z | 150.000 |
| A1006 | C05 | 2026-05-03 03:00:00Z | 90.000 |
| A1007 | C06 | 2026-05-04 01:00:00Z | 80.000 |
| A1008 | C07 | 2026-05-04 11:00:00Z | 70.000 |
| A1009 | C08 | 2026-05-05 07:00:00Z | 110.000 |
| A1010 | C09 | 2026-05-05 13:00:00Z | 60.000 |

order_amount_vnd là giá trị đơn được ghi trên order tại thời điểm tạo. Không mặc định cột này bằng số tiền thực capture: có thể có voucher, điều chỉnh, capture một phần, nhiều lần capture hoặc chênh lệch thanh toán. Fixture đơn giản hóa để số tiền capture thành công khớp với số tiền order ở các đơn đã thanh toán.

### 2.3. Bảng captures

Mỗi dòng là một lần thử/capture thanh toán. Trong fixture, mỗi order được capture thành công tối đa một lần; dữ liệu thực tế có thể nhiều payment attempts hoặc nhiều capture transactions.

| capture_id | order_id | captured_at_utc | capture_status | captured_amount_vnd |
|:--|:--|:--|:--|--:|
| CP501 | A1001 | 2026-04-30 18:00:00Z | succeeded | 100.000 |
| CP502 | A1002 | 2026-04-30 19:10:00Z | succeeded | 120.000 |
| CP504 | A1004 | 2026-05-02 02:05:00Z | succeeded | 200.000 |
| CP505 | A1005 | 2026-05-02 17:15:00Z | succeeded | 150.000 |
| CP506 | A1006 | 2026-05-03 03:05:00Z | succeeded | 90.000 |
| CP507 | A1007 | 2026-05-04 01:05:00Z | succeeded | 80.000 |
| CP509 | A1009 | 2026-05-05 07:05:00Z | succeeded | 110.000 |
| CP510 | A1010 | 2026-05-05 13:05:00Z | succeeded | 60.000 |

A1003 và A1008 không có capture thành công. Không có nghĩa chúng không từng xuất hiện trong hệ thống; chúng vẫn là order được tạo và có thể có cancellation event.

### 2.4. Bảng cancellations

Mỗi dòng là một sự kiện hủy đã được hệ thống ghi nhận. canceled_at_utc là thời điểm hủy có hiệu lực theo event contract giả định.

| cancel_id | order_id | canceled_at_utc | cancellation_status | reason |
|:--|:--|:--|:--|:--|
| CN502 | A1002 | 2026-04-30 20:00:00Z | effective | customer_request |
| CN503 | A1003 | 2026-05-01 05:30:00Z | effective | payment_timeout |
| CN506 | A1006 | 2026-05-03 04:00:00Z | effective | customer_request |
| CN508 | A1008 | 2026-05-04 11:20:00Z | effective | customer_request |

A1002 và A1006 bị hủy **sau khi đã capture**. A1003 và A1008 bị hủy **trước khi capture thành công**. Cần giữ khác biệt này trong phân tích.

### 2.5. Bảng refunds

Mỗi dòng là một giao dịch refund. Một order có thể có nhiều refund; chỉ refund đã settled được cộng vào metric tiền hoàn trong fixture.

| refund_id | order_id | refund_status | settled_at_utc | refund_amount_vnd |
|:--|:--|:--|:--|--:|
| RF502A | A1002 | settled | 2026-05-02 02:00:00Z | 120.000 |
| RF504A | A1004 | settled | 2026-05-04 05:00:00Z | 30.000 |
| RF506A | A1006 | settled | 2026-05-05 03:00:00Z | 90.000 |
| RF507A | A1007 | settled | 2026-05-04 05:00:00Z | 20.000 |
| RF510A | A1010 | settled | 2026-05-06 02:00:00Z | 10.000 |
| RF510B | A1010 | settled | 2026-05-07 02:00:00Z | 5.000 |

Lưu ý:

- A1004 và A1007 có refund nhưng không có cancellation event trong fixture.
- A1010 có hai refund một phần, tổng 15.000 VND.
- Refund của A1002 và A1006 xảy ra sau ngày order bị hủy.
- Refund amount không được suy ra từ order amount hoặc cancellation status; phải lấy từ giao dịch refund thực tế.

## 3. Xác định các loại ngày trong vòng đời đơn hàng

### 3.1. Một order có nhiều mốc thời gian

| Mốc | Ý nghĩa | Câu hỏi phù hợp |
|:--|:--|:--|
| created_at | Order được tạo trong hệ thống | Có bao nhiêu order được đặt trong ngày? |
| confirmed_at | Order được xác nhận nếu quy trình có bước này | Bao nhiêu order được xác nhận? |
| captured_at | Thanh toán được capture thành công | Bao nhiêu tiền capture trong ngày? |
| canceled_at | Cancellation có hiệu lực | Có bao nhiêu order bị hủy trong ngày? |
| refund_requested_at | Khách hoặc hệ thống yêu cầu refund | Có bao nhiêu yêu cầu hoàn tiền? |
| refund_approved_at | Refund được duyệt | Bao nhiêu yêu cầu được duyệt? |
| refund_settled_at | Giao dịch refund hoàn tất theo payment provider | Bao nhiêu tiền refund settled trong ngày? |
| delivered_at | Hàng được giao thành công | Bao nhiêu order giao trong ngày? |
| recognized_at | Ngày ghi nhận doanh thu theo chính sách kế toán | Doanh thu kế toán thuộc kỳ nào? |

Không có một cột ngày đúng cho mọi chỉ số. Ngày phải đi cùng định nghĩa metric.

### 3.2. Ngày tạo đơn không phải ngày ghi nhận thanh toán

A1001 được tạo lúc 30/04 17:30 UTC và capture lúc 30/04 18:00 UTC:

- Theo giờ Việt Nam, order được tạo ngày **01/05 lúc 00:30**;
- Capture thành công ngày **01/05 lúc 01:00**.

A1005 được tạo ngày 02/05 lúc 23:30 giờ Việt Nam, nhưng capture ngày **03/05 lúc 00:15**. Nếu báo cáo gross captured theo created_at, 150.000 VND sẽ bị gán nhầm sang ngày 02/05.

### 3.3. Ngày hủy không xóa ngày capture

A1002 capture ngày 01/05, bị hủy ngày 01/05 và refund settled ngày 02/05. Lịch sử phải thể hiện đủ ba sự kiện:

1. Capture 120.000 VND ngày 01/05;
2. Cancellation ngày 01/05;
3. Refund 120.000 VND ngày 02/05.

Không xóa capture khỏi lịch sử chỉ vì trạng thái order hiện tại là cancelled. Nếu cần báo cáo giá trị cohort còn lại, có thể trừ refund theo một metric riêng và một mốc as-of rõ ràng.

### 3.4. Ngày yêu cầu refund khác ngày refund settled

Một yêu cầu hoàn tiền có thể được tạo, duyệt, gửi đến payment provider và settled vào các thời điểm khác nhau. Nếu KPI tên “tiền đã hoàn”, dùng event settled theo contract. Nếu KPI tên “yêu cầu hoàn tiền đang chờ”, dùng trạng thái và timestamp của request. Không cộng cả request và settlement như hai khoản refund.

### 3.5. Ngày kế toán cần được Finance xác nhận

captured_at là ngày thanh toán được capture; nó không tự động là ngày ghi nhận doanh thu theo chuẩn kế toán. Thời điểm ghi nhận có thể phụ thuộc giao hàng, chuyển giao quyền kiểm soát, VAT, phí vận chuyển, voucher, hàng trả lại, điều khoản hợp đồng và chính sách kế toán của doanh nghiệp.

Trong capstone này, các chỉ số tiền được gọi rõ là **gross captured** và **captured less settled refunds**. Không gọi chúng là “doanh thu kế toán” nếu Finance chưa xác nhận.

## 4. Từ điển chỉ số cần bàn giao

Mỗi chỉ số phải ghi tên, business question, grain, ngày ghi nhận, bộ lọc, công thức, mẫu số, nguồn và ngoại lệ. Không để người dùng tự suy đoán từ tên cột.

### 4.1. Chỉ số order

| Tên metric | Định nghĩa | Grain / ngày ghi nhận | Công thức |
|:--|:--|:--|:--|
| Orders created | Số order ID duy nhất được tạo | Order / created_at local date | COUNT(DISTINCT order_id) |
| Captured orders | Số order có ít nhất một capture thành công, mỗi order chỉ đếm một lần | Order / ngày capture đầu tiên thành công | COUNT(DISTINCT order_id) theo first-capture date |
| Orders canceled | Số order có lần cancellation hiệu lực đầu tiên | Order / first canceled_at local date | COUNT(DISTINCT order_id) |
| Pre-capture canceled orders | Order bị hủy trước khi có capture thành công | Order / cancellation date | Số order canceled và chưa từng captured tại thời điểm hủy |
| Post-capture canceled orders | Order bị hủy sau capture thành công | Order / cancellation date | Số order canceled có capture trước cancellation |
| Created-cohort cancellation rate | Tỷ lệ order được tạo trong cohort và bị hủy trong follow-up window | Order cohort theo created_at | Canceled orders trong cohort / eligible created orders trong cohort |
| Post-capture cancellation rate | Tỷ lệ captured orders sau đó bị hủy | Captured-order cohort | Post-capture canceled orders / captured orders đủ thời gian quan sát |

**Quan trọng:** captured orders và canceled orders có thể overlap. Một order capture rồi mới hủy vẫn nằm trong cả hai tập. Không cộng hai tỷ lệ này rồi kỳ vọng bằng 100%.

### 4.2. Chỉ số tiền

| Tên metric | Định nghĩa | Ngày ghi nhận | Công thức |
|:--|:--|:--|:--|
| Gross captured | Tổng các capture transaction thành công | captured_at local date của từng transaction | SUM(captured_amount_vnd) |
| Settled refund amount | Tổng refund settled | settled_at local date | SUM(refund_amount_vnd) |
| Refunded orders | Số order ID có ít nhất một refund settled | Refund settled date hoặc cohort tùy câu hỏi | COUNT(DISTINCT order_id) |
| Net captured less settled refunds (period flow) | Capture trong kỳ trừ refund settled trong kỳ | Event date của từng giao dịch | Gross captured flow − settled refund flow |
| Cohort net captured after refunds | Gross capture của order cohort trừ mọi refund settled liên quan đến các order đó đến as-of | Capture cohort + as-of cutoff | Cohort gross captured − refunds settled for cohort orders through cutoff |

Không dùng một metric tên chung “net revenue” cho cả hai cách tính cuối. Một cách đo luồng giao dịch theo ngày sự kiện; cách còn lại đo giá trị ròng của cohort đơn tại thời điểm chốt.

### 4.3. Định nghĩa cancellation rate

Tên “cancellation rate” thường bị dùng cho nhiều mẫu số. Hãy chọn và ghi rõ:

1. **Created-cohort cancellation rate:** số order trong cohort tạo đơn bị hủy trong cửa sổ theo dõi / số order đủ điều kiện trong cohort.
2. **Pre-capture cancellation rate:** số order bị hủy trước capture / số order được tạo hoặc số order đủ điều kiện thanh toán, tùy câu hỏi.
3. **Post-capture cancellation rate:** số captured orders bị hủy sau capture / số captured orders đã đủ thời gian theo dõi.

Nếu muốn đo cancellation incidence cuối cùng, phải xác định follow-up window và maturity. Một cohort mới tạo hôm qua chưa có đủ thời gian để kết luận rằng order “không bị hủy”.

### 4.4. Metadata bắt buộc trong data dictionary

| Trường metadata | Ví dụ |
|:--|:--|
| metric_name | gross_captured_vnd |
| business_definition | Tổng số tiền capture thành công trong ngày địa phương. |
| grain | Capture transaction. |
| date_field | captured_at_utc chuyển sang Asia/Ho_Chi_Minh. |
| timezone | Asia/Ho_Chi_Minh. |
| filters | capture_status = 'succeeded'. |
| aggregation | SUM(captured_amount_vnd). |
| currency | VND; không cộng khác tiền tệ khi chưa quy đổi. |
| source | Capture transaction fact. |
| owner | Data + Payments; Finance phê duyệt nếu dùng làm báo cáo tài chính. |
| as_of_policy | Snapshot/watermark và quy tắc late-arriving events. |
| known_limitations | Không đồng nghĩa doanh thu kế toán. |

## 5. Phân loại đơn hủy trước và sau capture

### 5.1. Bảng trạng thái cuối không đủ để tái dựng lịch sử

Nếu bảng orders chỉ giữ status='cancelled', analyst không biết:

- Đơn từng capture thành công chưa?
- Cancellation xảy ra trước hay sau capture?
- Có refund request, refund approved hay refund settled?
- Refund toàn phần hay một phần?
- Có nhiều refund transactions hay không?

Để trả lời, cần event history hoặc các timestamp có độ tin cậy. Trạng thái hiện tại có thể hữu ích cho vận hành nhưng không thay thế lịch sử sự kiện.

### 5.2. Phân loại fixture

| Order | Capture thành công? | Canceled? | Loại | Refund settled |
|:--|:--:|:--:|:--|--:|
| A1001 | Có | Không | Captured, không hủy | 0 |
| A1002 | Có | Có | Hủy sau capture | 120.000 |
| A1003 | Không | Có | Hủy trước capture | 0 |
| A1004 | Có | Không | Captured, refund một phần | 30.000 |
| A1005 | Có | Không | Captured, không refund | 0 |
| A1006 | Có | Có | Hủy sau capture | 90.000 |
| A1007 | Có | Không | Captured, refund một phần | 20.000 |
| A1008 | Không | Có | Hủy trước capture | 0 |
| A1009 | Có | Không | Captured, không refund | 0 |
| A1010 | Có | Không | Captured, nhiều refund một phần | 15.000 |

Kết quả:

- Orders created: **10**;
- Captured orders: **8**;
- Orders canceled: **4**;
- Pre-capture canceled: **2**;
- Post-capture canceled: **2**;
- Captured orders không bị hủy: **6**.

Hai tập captured và canceled giao nhau ở A1002, A1006. Tập kết quả cuối cùng loại trừ nhau có thể mô tả thành 2 canceled-before-capture, 2 captured-then-canceled và 6 captured-not-canceled; nhưng các event metric vẫn cần giữ nguyên.

### 5.3. Vì sao không trừ toàn bộ đơn hủy khỏi gross capture?

A1003 và A1008 chưa từng capture, nên chúng không đóng góp vào gross captured. Trừ thêm order amount của chúng khỏi gross sẽ làm giảm tiền hai lần hoặc tạo số âm giả.

A1002 và A1006 đã capture, nên gross captured vẫn được ghi nhận ở ngày capture. Refund được ghi nhận khi refund settled. Khi báo cáo giá trị cohort còn lại, trừ refund liên quan theo as-of; không xóa event capture.

### 5.4. Cancellation không đồng nghĩa refund

- Hủy trước capture có thể không có khoản tiền cần hoàn;
- Hủy sau capture có thể phát sinh full refund, partial refund hoặc refund chưa settled;
- Một order không bị hủy vẫn có thể được refund một phần (A1004, A1007, A1010);
- Một refund settled không chứng minh toàn bộ order đã bị hủy;
- Không giả định refund amount bằng order amount.

Nếu chính sách yêu cầu cancellation sau capture phải có refund, hãy tạo kiểm tra ngoại lệ cho order hủy nhưng chưa có refund sau SLA; không tự điền refund bằng giá trị order.

## 6. Tính toán baseline theo event date

### 6.1. Orders created theo ngày địa phương

| Ngày tạo local | Orders created |
|:--|--:|
| 01/05/2026 | 3 |
| 02/05/2026 | 2 |
| 03/05/2026 | 1 |
| 04/05/2026 | 2 |
| 05/05/2026 | 2 |
| **Tổng** | **10** |

A1001 được tạo lúc 00:30 ngày 01/05 giờ Việt Nam dù UTC date là 30/04.

### 6.2. Gross captured theo ngày capture local

| Ngày capture local | Orders captured | Gross captured |
|:--|--:|--:|
| 01/05/2026 | 2 | 220.000 |
| 02/05/2026 | 1 | 200.000 |
| 03/05/2026 | 2 | 240.000 |
| 04/05/2026 | 1 | 80.000 |
| 05/05/2026 | 2 | 170.000 |
| **Tổng** | **8** | **910.000** |

A1005 được tạo ngày 02/05 nhưng capture ngày 03/05; 150.000 VND thuộc ngày capture 03/05.

### 6.3. Cancellation theo ngày hủy local

| Ngày hủy local | Orders canceled | Pre-capture | Post-capture |
|:--|--:|--:|--:|
| 01/05/2026 | 2 | 1 | 1 |
| 03/05/2026 | 1 | 0 | 1 |
| 04/05/2026 | 1 | 1 | 0 |
| **Tổng** | **4** | **2** | **2** |

Ngày hủy trả lời câu hỏi “hôm nay có bao nhiêu order bị hủy?”. Nó không phải ngày capture và cũng không phải ngày refund.

### 6.4. Refund settled theo ngày refund local

| Ngày settled local | Refund transactions | Refunded orders | Refund amount |
|:--|--:|--:|--:|
| 02/05/2026 | 1 | 1 | 120.000 |
| 04/05/2026 | 2 | 2 | 50.000 |
| 05/05/2026 | 1 | 1 | 90.000 |
| 06/05/2026 | 1 | 1 | 10.000 |
| 07/05/2026 | 1 | 1 | 5.000 |
| **Tổng** | **6** | **5** | **275.000** |

Refund transactions là 6, nhưng refunded orders chỉ là 5 vì A1010 có hai giao dịch refund.

Lưu ý total row của refunded orders là **5 order duy nhất trên toàn cửa sổ**, không phải tổng các distinct orders theo ngày. Nếu cộng các dòng ngày sẽ được 6 order-day occurrences vì A1010 có refund settled cả ngày 06/05 và 07/05. Distinct count không cộng được qua các ngày có entity overlap.

### 6.5. Net captured less settled refunds theo event date

| Ngày local | Gross capture flow | Refund settled flow | Capture − refund |
|:--|--:|--:|--:|
| 01/05 | 220.000 | 0 | 220.000 |
| 02/05 | 200.000 | 120.000 | 80.000 |
| 03/05 | 240.000 | 0 | 240.000 |
| 04/05 | 80.000 | 50.000 | 30.000 |
| 05/05 | 170.000 | 90.000 | 80.000 |
| 06/05 | 0 | 10.000 | -10.000 |
| 07/05 | 0 | 5.000 | -5.000 |
| **Tổng** | **910.000** | **275.000** | **635.000** |

Đây là **luồng capture trừ refund theo ngày sự kiện**. Nó có thể âm trong ngày không có capture nhưng có refund settled. Không diễn giải là doanh thu kế toán hoặc số dư tiền mặt nếu chưa đối soát phí, chargeback, settlement và chính sách kế toán.

## 7. Cohort net và period flow trả lời hai câu hỏi khác nhau

### 7.1. Cohort theo ngày capture

Với mỗi cohort capture, lấy gross của các order capture trong ngày đó, sau đó trừ tất cả refund settled liên quan đến những order này đến as-of 08/05/2026 00:00 giờ Việt Nam.

| Capture cohort | Gross captured | Refund của các order cohort đến as-of | Cohort net |
|:--|--:|--:|--:|
| 01/05 | 220.000 | 120.000 | 100.000 |
| 02/05 | 200.000 | 30.000 | 170.000 |
| 03/05 | 240.000 | 90.000 | 150.000 |
| 04/05 | 80.000 | 20.000 | 60.000 |
| 05/05 | 170.000 | 15.000 | 155.000 |
| **Tổng** | **910.000** | **275.000** | **635.000** |

### 7.2. Period flow theo event date

Period flow ghi nhận capture trong ngày và refund settled trong ngày, bất kể refund thuộc order được capture trong ngày nào. Ví dụ ngày 02/05 có:

- Capture 200.000 VND của A1004;
- Refund 120.000 VND của A1002, order đã capture ngày 01/05;
- Net flow trong ngày = 80.000 VND.

### 7.3. Cohort net theo as-of có thể thay đổi khi dữ liệu đến muộn

Ngày 01/05, cohort capture có gross 220.000 VND. Tại thời điểm đó refund của A1002 chưa settled; cohort net tạm thời là 220.000. Đến as-of 08/05, refund 120.000 đã settled nên cohort net còn 100.000.

Không ghi đè kết quả lịch sử mà không lưu as-of/version. Một dashboard có thể:

- Hiển thị event flow theo ngày giao dịch;
- Hiển thị cohort net với ngày chốt rõ ràng;
- Cho phép restatement có lịch sử hoặc ghi chú khi số liệu cohort thay đổi.

### 7.4. Phân biệt ba loại “net”

| Tên nên dùng | Cách tính | Dùng để trả lời |
|:--|:--|:--|
| Net capture-refund flow | Capture trong kỳ − refund settled trong kỳ | Trong kỳ, lượng giao dịch capture trừ giao dịch refund là bao nhiêu? |
| Cohort net captured after refunds | Gross capture của cohort − refund settled liên quan đến cohort đến as-of | Cohort đơn này còn lại bao nhiêu sau các refund đã biết? |
| Accounting net revenue | Theo chính sách ghi nhận doanh thu, returns, discounts, taxes và các điều chỉnh được Finance duyệt | Doanh thu kế toán của kỳ là bao nhiêu? |

Không dùng một công thức cho cả ba. Nếu Finance chưa phê duyệt, không đặt tên metric analytics là accounting revenue.

## 8. SQL triển khai cho từ điển chỉ số

Ví dụ sau dùng PostgreSQL. Các timestamp là timestamptz UTC; ngày báo cáo được chuyển sang Asia/Ho_Chi_Minh. Trong production, cần điều chỉnh tên bảng/cột, status mapping, tenant key và policy thực tế.

### 8.1. Chuẩn hóa event date

```sql
SELECT
    order_id,
    (created_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS created_date_local
FROM orders;

SELECT
    capture_id,
    order_id,
    (captured_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS captured_date_local,
    captured_amount_vnd
FROM captures
WHERE capture_status='succeeded';
```

Với PostgreSQL, biểu thức timestamptz AT TIME ZONE zone trả về local timestamp; lấy ::date sau chuyển đổi. Nếu cột nguồn là timestamp không timezone, phải biết rõ giá trị đang được lưu theo timezone nào trước khi cast.

### 8.2. Aggregate riêng từng loại event

```sql
WITH created_daily AS (
    SELECT
        (created_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS metric_date,
        COUNT(DISTINCT order_id) AS orders_created
    FROM orders
    GROUP BY 1
),
first_capture_by_order AS (
    SELECT
        order_id,
        MIN(captured_at_utc) AS first_captured_at
    FROM captures
    WHERE capture_status='succeeded'
      AND captured_at_utc < TIMESTAMPTZ '2026-05-08 00:00:00+07'
    GROUP BY order_id
),
first_capture_daily AS (
    SELECT
        (first_captured_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS metric_date,
        COUNT(*) AS captured_orders
    FROM first_capture_by_order
    GROUP BY 1
),
capture_daily AS (
    SELECT
        (captured_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS metric_date,
        COUNT(*) AS capture_transactions,
        COUNT(captured_amount_vnd) AS capture_amount_rows,
        COUNT(*) FILTER (
            WHERE captured_amount_vnd IS NULL
        ) AS missing_capture_amount_rows,
        SUM(captured_amount_vnd) AS gross_captured_vnd
    FROM captures
    WHERE capture_status='succeeded'
    GROUP BY 1
),
cancel_daily AS (
    SELECT
        (first_canceled_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS metric_date,
        COUNT(*) AS canceled_orders
    FROM (
        SELECT
            order_id,
            MIN(canceled_at_utc) AS first_canceled_at
        FROM cancellations
        WHERE cancellation_status='effective'
          AND canceled_at_utc < TIMESTAMPTZ '2026-05-08 00:00:00+07'
        GROUP BY order_id
    ) AS first_cancellation
    GROUP BY 1
),
refund_daily AS (
    SELECT
        (settled_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS metric_date,
        COUNT(*) AS settled_refund_transactions,
        COUNT(refund_amount_vnd) AS refund_amount_rows,
        COUNT(*) FILTER (
            WHERE refund_amount_vnd IS NULL
        ) AS missing_refund_amount_rows,
        COUNT(DISTINCT order_id) AS refunded_orders,
        SUM(refund_amount_vnd) AS settled_refund_vnd
    FROM refunds
    WHERE refund_status='settled'
    GROUP BY 1
),
calendar AS (
    SELECT generate_series(
        DATE '2026-05-01',
        DATE '2026-05-07',
        INTERVAL '1 day'
    )::date AS metric_date
)
SELECT
    d.metric_date,
    COALESCE(o.orders_created,0) AS orders_created,
    COALESCE(fc.captured_orders,0) AS captured_orders,
    COALESCE(c.capture_transactions,0) AS capture_transactions,
    COALESCE(c.missing_capture_amount_rows,0)
        AS missing_capture_amount_rows,
    CASE
      WHEN COALESCE(c.missing_capture_amount_rows,0)=0
      THEN COALESCE(c.gross_captured_vnd,0)
      ELSE NULL
    END AS gross_captured_vnd,
    COALESCE(x.canceled_orders,0) AS canceled_orders,
    COALESCE(r.settled_refund_transactions,0)
        AS settled_refund_transactions,
    COALESCE(r.refunded_orders,0) AS refunded_orders,
    COALESCE(r.missing_refund_amount_rows,0)
        AS missing_refund_amount_rows,
    CASE
      WHEN COALESCE(r.missing_refund_amount_rows,0)=0
      THEN COALESCE(r.settled_refund_vnd,0)
      ELSE NULL
    END AS settled_refund_vnd,
    CASE
      WHEN COALESCE(r.missing_refund_amount_rows,0)=0
       AND COALESCE(c.missing_capture_amount_rows,0)=0
      THEN COALESCE(c.gross_captured_vnd,0)
         - COALESCE(r.settled_refund_vnd,0)
      ELSE NULL
    END AS net_capture_refund_flow_vnd
FROM calendar AS d
LEFT JOIN created_daily AS o USING(metric_date)
LEFT JOIN first_capture_daily AS fc USING(metric_date)
LEFT JOIN capture_daily AS c USING(metric_date)
LEFT JOIN cancel_daily AS x USING(metric_date)
LEFT JOIN refund_daily AS r USING(metric_date)
ORDER BY d.metric_date;
```

Mỗi CTE aggregate về đúng một dòng/ngày trước khi nối vào calendar. Không nối raw captures, cancellations và refunds với nhau theo order rồi cộng tiền; nhiều event trên cùng order sẽ nhân dòng. Calendar giúp hiển thị ngày không có event với số 0.

Trong query này, captured_orders được gán vào ngày capture thành công đầu tiên để mỗi order chỉ được đếm một lần trên toàn kỳ. Gross captured vẫn được cộng theo ngày của từng capture transaction. Nếu hệ thống có nhiều lần partial capture trên nhiều ngày, hai chuỗi này có thể khác nhau: số order mới được capture lần đầu và số tiền capture phát sinh trong ngày. Khi amount của một capture/refund bị thiếu, query trả metric tiền là NULL và báo số dòng thiếu; không tự coi missing là 0.

### 8.3. Phân loại cancellation trước/sau capture

```sql
WITH successful_capture AS (
    SELECT
        order_id,
        MIN(captured_at_utc) AS first_captured_at
    FROM captures
    WHERE capture_status='succeeded'
      AND captured_at_utc < TIMESTAMPTZ '2026-05-08 00:00:00+07'
    GROUP BY order_id
),
effective_cancel AS (
    SELECT
        order_id,
        MIN(canceled_at_utc) AS first_canceled_at
    FROM cancellations
    WHERE cancellation_status='effective'
      AND canceled_at_utc < TIMESTAMPTZ '2026-05-08 00:00:00+07'
    GROUP BY order_id
)
SELECT
    c.order_id,
    c.first_canceled_at,
    p.first_captured_at,
    CASE
      WHEN p.first_captured_at IS NULL
        OR c.first_canceled_at < p.first_captured_at
        THEN 'pre_capture_cancel'
      ELSE 'post_capture_cancel'
    END AS cancellation_type
FROM effective_cancel AS c
LEFT JOIN successful_capture AS p USING(order_id);
```

Đây là rule minh họa khi mỗi order có thể được phân loại theo lần capture thành công đầu tiên và lần cancellation có hiệu lực đầu tiên. Nếu có capture sau cancellation, cancellation reversal, re-open hoặc nhiều vòng fulfillment, cần state-transition policy chính thức; không áp dụng MIN() máy móc.

Nếu hai event có cùng timestamp, timestamp không đủ để xác định thứ tự. Cần event sequence/version từ nguồn hoặc quy tắc tie-break được owner phê duyệt; không tự kết luận trước hay sau chỉ dựa vào thứ tự dòng trong bảng.

### 8.4. Cohort net theo capture date và as-of cutoff

```sql
WITH first_capture AS (
    SELECT
        order_id,
        MIN(captured_at_utc) AS first_captured_at
    FROM captures
    WHERE capture_status='succeeded'
      AND captured_at_utc < TIMESTAMPTZ '2026-05-08 00:00:00+07'
    GROUP BY order_id
),
capture_by_order AS (
    SELECT
        c.order_id,
        (f.first_captured_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS capture_cohort_date,
        COUNT(*) AS capture_rows,
        COUNT(c.captured_amount_vnd) AS capture_amount_rows,
        SUM(c.captured_amount_vnd) AS gross_captured_vnd
    FROM captures AS c
    JOIN first_capture AS f USING(order_id)
    WHERE c.capture_status='succeeded'
      AND c.captured_at_utc < TIMESTAMPTZ '2026-05-08 00:00:00+07'
    GROUP BY c.order_id,f.first_captured_at
),
refund_by_order AS (
    SELECT
        order_id,
        COUNT(*) AS refund_rows,
        COUNT(refund_amount_vnd) AS refund_amount_rows,
        SUM(refund_amount_vnd) AS refund_vnd
    FROM refunds
    WHERE refund_status='settled'
      AND settled_at_utc < TIMESTAMPTZ '2026-05-08 00:00:00+07'
    GROUP BY order_id
)
SELECT
    c.capture_cohort_date,
    CASE
      WHEN COUNT(*) FILTER (
        WHERE c.capture_rows<>c.capture_amount_rows
      )=0
      THEN SUM(c.gross_captured_vnd)
      ELSE NULL
    END AS gross_captured_vnd,
    CASE
      WHEN COUNT(*) FILTER (
        WHERE r.refund_rows IS NOT NULL
          AND r.refund_amount_rows<>r.refund_rows
      )=0
      THEN SUM(COALESCE(r.refund_vnd,0))
      ELSE NULL
    END AS settled_refund_vnd_as_of,
    CASE
      WHEN COUNT(*) FILTER (
        WHERE r.refund_rows IS NOT NULL
          AND r.refund_amount_rows<>r.refund_rows
      )=0
       AND COUNT(*) FILTER (
        WHERE c.capture_rows<>c.capture_amount_rows
      )=0
      THEN SUM(c.gross_captured_vnd-COALESCE(r.refund_vnd,0))
      ELSE NULL
    END AS cohort_net_captured_vnd,
    COUNT(*) FILTER (
      WHERE r.refund_rows IS NOT NULL
        AND r.refund_amount_rows<>r.refund_rows
    ) AS orders_with_missing_refund_amount,
    COUNT(*) FILTER (
      WHERE c.capture_rows<>c.capture_amount_rows
    ) AS orders_with_missing_capture_amount
FROM capture_by_order AS c
LEFT JOIN refund_by_order AS r USING(order_id)
GROUP BY c.capture_cohort_date
ORDER BY c.capture_cohort_date;
```

Giả định của query: một capture thành công đầu tiên là ngày gán cohort; mọi capture thành công liên quan được cộng ở order grain; refunds chỉ tính đến as-of cutoff. Nếu có nhiều capture transaction hoặc partial capture, cần quyết định cohort gross là tổng tất cả capture hay chỉ capture đủ điều kiện theo hợp đồng thanh toán.

### 8.5. Tính cancellation rate theo created cohort

```sql
WITH created AS (
    SELECT
        order_id,
        (created_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS created_cohort_date
    FROM orders
    WHERE created_at_utc < TIMESTAMPTZ '2026-05-08 00:00:00+07'
),
canceled AS (
    SELECT DISTINCT order_id
    FROM cancellations
    WHERE cancellation_status='effective'
      AND canceled_at_utc < TIMESTAMPTZ '2026-05-08 00:00:00+07'
)
SELECT
    c.created_cohort_date,
    COUNT(*) AS created_orders,
    COUNT(x.order_id) AS canceled_orders_as_of,
    COUNT(x.order_id)::numeric / NULLIF(COUNT(*),0)
        AS created_cohort_cancellation_rate
FROM created AS c
LEFT JOIN canceled AS x USING(order_id)
GROUP BY c.created_cohort_date
ORDER BY c.created_cohort_date;
```

Đây là tỷ lệ order trong cohort tạo đơn có cancellation event đến as-of. Cần công bố follow-up window; cohort mới chưa đủ trưởng thành có thể có tỷ lệ hủy thấp giả tạo.

## 9. Triển khai bằng pandas

### 9.1. Chuyển UTC sang ngày địa phương

```python
import pandas as pd

orders = pd.DataFrame([
    ("A1001","C01","2026-04-30T17:30:00Z",100_000),
    ("A1002","C02","2026-04-30T19:00:00Z",120_000),
    ("A1003","C03","2026-05-01T05:00:00Z",80_000),
    ("A1004","C01","2026-05-02T02:00:00Z",200_000),
    ("A1005","C04","2026-05-02T16:30:00Z",150_000),
    ("A1006","C05","2026-05-03T03:00:00Z",90_000),
    ("A1007","C06","2026-05-04T01:00:00Z",80_000),
    ("A1008","C07","2026-05-04T11:00:00Z",70_000),
    ("A1009","C08","2026-05-05T07:00:00Z",110_000),
    ("A1010","C09","2026-05-05T13:00:00Z",60_000),
],columns=[
    "order_id","customer_id","created_at_utc","order_amount_vnd"
])

orders["created_at_utc"] = pd.to_datetime(
    orders["created_at_utc"],utc=True
)
orders["created_at_local"] = (
    orders["created_at_utc"].dt.tz_convert("Asia/Ho_Chi_Minh")
)
orders["created_date_local"] = (
    orders["created_at_local"].dt.date
)

assert orders["order_id"].is_unique
assert orders["created_date_local"].value_counts().sum()==10
assert (
    orders.loc[orders["order_id"].eq("A1001"),
               "created_date_local"].iloc[0]
    == pd.Timestamp("2026-05-01").date()
)
```

Không dùng dt.date trực tiếp trên UTC rồi đổi timezone sau đó. Thứ tự đúng là parse thành timezone-aware UTC, convert sang timezone nghiệp vụ, rồi mới lấy date.

### 9.2. Tính capture và refund riêng

```python
captures = pd.DataFrame([
    ("CP501","A1001","2026-04-30T18:00:00Z","succeeded",100_000),
    ("CP502","A1002","2026-04-30T19:10:00Z","succeeded",120_000),
    ("CP504","A1004","2026-05-02T02:05:00Z","succeeded",200_000),
    ("CP505","A1005","2026-05-02T17:15:00Z","succeeded",150_000),
    ("CP506","A1006","2026-05-03T03:05:00Z","succeeded",90_000),
    ("CP507","A1007","2026-05-04T01:05:00Z","succeeded",80_000),
    ("CP509","A1009","2026-05-05T07:05:00Z","succeeded",110_000),
    ("CP510","A1010","2026-05-05T13:05:00Z","succeeded",60_000),
],columns=[
    "capture_id","order_id","captured_at_utc",
    "capture_status","captured_amount_vnd"
])

refunds = pd.DataFrame([
    ("RF502A","A1002","settled","2026-05-02T02:00:00Z",120_000),
    ("RF504A","A1004","settled","2026-05-04T05:00:00Z",30_000),
    ("RF506A","A1006","settled","2026-05-05T03:00:00Z",90_000),
    ("RF507A","A1007","settled","2026-05-04T05:00:00Z",20_000),
    ("RF510A","A1010","settled","2026-05-06T02:00:00Z",10_000),
    ("RF510B","A1010","settled","2026-05-07T02:00:00Z",5_000),
],columns=[
    "refund_id","order_id","refund_status",
    "settled_at_utc","refund_amount_vnd"
])

for frame,col in [
    (captures,"captured_at_utc"),
    (refunds,"settled_at_utc")
]:
    frame[col] = pd.to_datetime(frame[col],utc=True)
    frame[col.replace("_utc","_local")] = (
        frame[col].dt.tz_convert("Asia/Ho_Chi_Minh")
    )

captures["capture_date_local"] = (
    captures["captured_at_local"].dt.date
)
refunds["refund_date_local"] = (
    refunds["settled_at_local"].dt.date
)
as_of_utc = pd.Timestamp("2026-05-07T17:00:00Z")
```

### 9.3. Aggregate theo event date

```python
capture_daily = (
    captures.loc[
        captures["capture_status"].eq("succeeded")
        & captures["captured_at_utc"].lt(as_of_utc)
    ]
    .groupby("capture_date_local",as_index=False)
    .agg(
        capture_transactions=("capture_id","nunique"),
        missing_capture_amount_rows=(
            "captured_amount_vnd",lambda s:s.isna().sum()
        ),
        gross_captured_vnd=(
            "captured_amount_vnd",lambda s:s.sum(min_count=1)
        )
    )
)

first_capture_by_order = (
    captures.loc[
        captures["capture_status"].eq("succeeded")
        & captures["captured_at_utc"].lt(as_of_utc)
    ]
    .groupby("order_id",as_index=False)
    .agg(first_captured_at=("captured_at_utc","min"))
)
first_capture_by_order["first_capture_date_local"] = (
    first_capture_by_order["first_captured_at"]
    .dt.tz_convert("Asia/Ho_Chi_Minh")
    .dt.date
)
first_capture_daily = (
    first_capture_by_order
    .groupby("first_capture_date_local",as_index=False)
    .agg(captured_orders=("order_id","nunique"))
)

refund_daily = (
    refunds.loc[
        refunds["refund_status"].eq("settled")
        & refunds["settled_at_utc"].lt(as_of_utc)
    ]
    .groupby("refund_date_local",as_index=False)
    .agg(
        refund_transactions=("refund_id","nunique"),
        refunded_orders=("order_id","nunique"),
        missing_refund_amount_rows=(
            "refund_amount_vnd",lambda s:s.isna().sum()
        ),
        settled_refund_vnd=(
            "refund_amount_vnd",lambda s:s.sum(min_count=1)
        )
    )
)

assert captures["captured_amount_vnd"].sum()==910_000
assert refunds["refund_amount_vnd"].sum()==275_000
assert captures["order_id"].nunique()==8
assert refunds["refund_id"].nunique()==6
assert refunds["order_id"].nunique()==5
```

### 9.4. Tạo calendar và net event flow

```python
calendar = pd.DataFrame({
    "metric_date":pd.date_range(
        "2026-05-01","2026-05-07",freq="D"
    ).date
})

daily = (
    calendar
    .merge(
        first_capture_daily,
        left_on="metric_date",
        right_on="first_capture_date_local",
        how="left",
        validate="one_to_one"
    )
    .merge(
        capture_daily,
        left_on="metric_date",
        right_on="capture_date_local",
        how="left",
        validate="one_to_one"
    )
    .merge(
        refund_daily,
        left_on="metric_date",
        right_on="refund_date_local",
        how="left",
        validate="one_to_one"
    )
)

for col in [
    "captured_orders","capture_transactions","gross_captured_vnd",
    "missing_capture_amount_rows","refund_transactions","refunded_orders",
    "missing_refund_amount_rows",
    "settled_refund_vnd"
]:
    daily[col] = daily[col].fillna(0)

daily["gross_captured_vnd"] = daily["gross_captured_vnd"].where(
    daily["missing_capture_amount_rows"].eq(0)
)
daily["settled_refund_vnd"] = daily["settled_refund_vnd"].where(
    daily["missing_refund_amount_rows"].eq(0)
)
daily["net_capture_refund_flow_vnd"] = (
    daily["gross_captured_vnd"]-daily["settled_refund_vnd"]
)

assert daily["gross_captured_vnd"].sum()==910_000
assert daily["captured_orders"].sum()==8
assert daily["settled_refund_vnd"].sum()==275_000
assert daily["net_capture_refund_flow_vnd"].sum()==635_000
```

### 9.5. Tạo cohort net bằng cách aggregate refund theo order

```python
capture_by_order = (
    captures.loc[
        captures["capture_status"].eq("succeeded")
        & captures["captured_at_utc"].lt(as_of_utc)
    ]
    .groupby("order_id",as_index=False)
    .agg(
        first_capture_at=("captured_at_utc","min"),
        capture_rows=("capture_id","size"),
        capture_amount_rows=("captured_amount_vnd","count"),
        gross_captured_vnd=(
            "captured_amount_vnd",lambda s:s.sum(min_count=1)
        )
    )
)
capture_by_order["capture_cohort_date"] = (
    capture_by_order["first_capture_at"]
    .dt.tz_convert("Asia/Ho_Chi_Minh")
    .dt.date
)

refund_by_order = (
    refunds.loc[
        refunds["refund_status"].eq("settled")
        & refunds["settled_at_utc"].lt(as_of_utc)
    ]
    .groupby("order_id",as_index=False)
    .agg(
        refund_rows=("refund_id","size"),
        refund_amount_rows=("refund_amount_vnd","count"),
        refund_vnd=(
            "refund_amount_vnd",lambda s:s.sum(min_count=1)
        )
    )
)

cohort_order = capture_by_order.merge(
    refund_by_order,
    on="order_id",
    how="left",
    validate="one_to_one"
)
cohort_order["capture_amount_complete"] = (
    cohort_order["capture_rows"].eq(cohort_order["capture_amount_rows"])
)
cohort_order["refund_amount_complete"] = (
    cohort_order["refund_rows"].isna()
    | cohort_order["refund_rows"].eq(
        cohort_order["refund_amount_rows"]
    )
)
cohort_order.loc[
    cohort_order["refund_rows"].isna(),"refund_vnd"
] = 0
cohort_order.loc[
    ~cohort_order["refund_amount_complete"],"refund_vnd"
] = pd.NA
cohort_order["cohort_net_vnd"] = (
    cohort_order["gross_captured_vnd"]-cohort_order["refund_vnd"]
)
cohort_order.loc[
    ~cohort_order["capture_amount_complete"]
    | ~cohort_order["refund_amount_complete"],
    "cohort_net_vnd"
] = pd.NA

cohort_daily = (
    cohort_order.groupby("capture_cohort_date",as_index=False)
    .agg(
        gross_captured_vnd=(
            "gross_captured_vnd",lambda s:s.sum(min_count=len(s))
        ),
        settled_refund_vnd=("refund_vnd",lambda s:s.sum(min_count=len(s))),
        cohort_net_vnd=(
            "cohort_net_vnd",lambda s:s.sum(min_count=len(s))
        ),
        orders_with_missing_capture_amount=(
            "capture_amount_complete",lambda s:(~s).sum()
        ),
        orders_with_missing_refund_amount=(
            "refund_amount_complete",lambda s:(~s).sum()
        )
    )
)

assert cohort_daily["gross_captured_vnd"].sum()==910_000
assert cohort_daily["settled_refund_vnd"].sum()==275_000
assert cohort_daily["cohort_net_vnd"].sum()==635_000
assert cohort_daily["orders_with_missing_capture_amount"].sum()==0
assert cohort_daily["orders_with_missing_refund_amount"].sum()==0
```

As-of 2026-05-07T17:00:00Z tương đương 08/05/2026 00:00 tại Việt Nam. Khi chạy trên dữ liệu thật, hãy truyền cutoff như tham số và lưu cùng kết quả; không hard-code một mốc trong production.

Trong pipeline thật, nếu một order có capture transaction với amount null, giữ cờ thiếu amount và không công bố cohort gross/net như số đã đối soát. Tương tự, refund record tồn tại nhưng thiếu amount không được xem như không có refund.

### 9.6. Phân loại cancellation ở cấp order

```python
cancellations = pd.DataFrame([
    ("CN502","A1002","2026-04-30T20:00:00Z"),
    ("CN503","A1003","2026-05-01T05:30:00Z"),
    ("CN506","A1006","2026-05-03T04:00:00Z"),
    ("CN508","A1008","2026-05-04T11:20:00Z"),
],columns=["cancel_id","order_id","canceled_at_utc"])
cancellations["canceled_at_utc"] = pd.to_datetime(
    cancellations["canceled_at_utc"],utc=True
)

first_capture = (
    captures.loc[
        captures["capture_status"].eq("succeeded")
        & captures["captured_at_utc"].lt(as_of_utc)
    ]
    .groupby("order_id",as_index=False)
    .agg(first_captured_at=("captured_at_utc","min"))
)
first_cancel = (
    cancellations.loc[
        cancellations["canceled_at_utc"].lt(as_of_utc)
    ]
    .groupby("order_id",as_index=False)
    .agg(first_canceled_at=("canceled_at_utc","min"))
)

cancel_class = first_cancel.merge(
    first_capture,
    on="order_id",
    how="left",
    validate="one_to_one"
)
cancel_class["cancel_type"] = "post_capture"
cancel_class.loc[
    cancel_class["first_captured_at"].isna()
    | cancel_class["first_canceled_at"].lt(
        cancel_class["first_captured_at"]
    ),
    "cancel_type"
] = "pre_capture"

assert cancel_class["cancel_type"].value_counts().to_dict()=={
    "post_capture":2,
    "pre_capture":2
}
```

Quy tắc trên dùng lần capture thành công đầu tiên và lần hủy đầu tiên. Nếu hệ thống cho phép capture sau cancellation hoặc hủy được đảo ngược, cần mô hình state transition đầy đủ thay vì chỉ so sánh hai timestamp đầu tiên.

## 10. Kiểm tra chất lượng, reconciliation và ngoại lệ

### 10.1. Kiểm tra khóa và cardinality

- orders.order_id unique và not null theo scope;
- capture_id, cancel_id, refund_id unique;
- Mỗi event tham chiếu một order tồn tại;
- created_at_utc, captured_at_utc, canceled_at_utc và settled_at_utc bắt buộc có giá trị khi status tương ứng yêu cầu timestamp đó;
- Một order có thể có nhiều payment attempts, capture hoặc refund; không giả định mọi quan hệ là 1:1;
- Nếu order ID chỉ unique theo tenant, dùng composite key (tenant_id, order_id).

### 10.2. Kiểm tra thứ tự thời gian

Với các event hợp lệ:

- created_at <= captured_at nếu có capture;
- created_at <= canceled_at nếu có cancellation;
- Refund settled phải xảy ra sau capture đủ điều kiện hoàn; nếu không, kiểm tra timezone, event mapping và payment reference;
- Refund settled không thể trước refund request/approval theo state machine;
- Cancellation trước capture phải được phân loại riêng;
- Cancellation sau capture không xóa capture;
- Event đến muộn phải có available_at hoặc ingestion timestamp để tái dựng as-of.

Nếu timestamp bằng nhau hoặc event đến sai thứ tự, kiểm tra độ chính xác timestamp, timezone, clock drift và event source. Không tự sửa timestamp để ép qua test.

### 10.3. Kiểm tra tiền và giới hạn refund

- Tổng refund settled theo order không nên vượt quá số tiền đủ điều kiện hoàn theo policy;
- Nếu có nhiều capture, refund phải được đối soát với amount captured/settled phù hợp;
- Refund pending/failed không cộng vào settled refund amount;
- Partial refund phải giữ transaction-level amount và cộng theo order khi cần;
- Chargeback/dispute không được gộp vào refund nếu từ điển chỉ số định nghĩa riêng;
- Phí, voucher, shipping, tax và store credit cần quy tắc riêng.

Nếu refund vượt capture, tạo exception để Payments/Finance điều tra; không clip về capture amount trong query để che vấn đề.

### 10.4. Reconciliation tổng thể cho fixture

| Kiểm tra | Giá trị kỳ vọng |
|:--|--:|
| Orders created | 10 |
| Captured orders | 8 |
| Gross captured | 910.000 VND |
| Canceled orders | 4 |
| Pre-capture canceled | 2 |
| Post-capture canceled | 2 |
| Settled refund transactions | 6 |
| Refunded orders | 5 |
| Settled refund amount | 275.000 VND |
| Net capture less settled refunds | 635.000 VND |

Các con số phải được tính từ đúng nguồn và cùng as-of. Không suy ra gross captured bằng tổng order_amount_vnd nếu có order chưa capture hoặc số tiền capture khác order amount.

### 10.5. Các assertion nên có trong pipeline

```python
assert orders["order_id"].notna().all()
assert orders["order_id"].is_unique
assert captures["capture_id"].is_unique
assert refunds["refund_id"].is_unique
assert captures["order_id"].isin(orders["order_id"]).all()
assert refunds["order_id"].isin(orders["order_id"]).all()

assert captures.loc[
    captures["capture_status"].eq("succeeded"),
    "captured_amount_vnd"
].ge(0).all()

assert refunds.loc[
    refunds["refund_status"].eq("settled"),
    "refund_amount_vnd"
].gt(0).all()

assert captures.loc[
    captures["capture_status"].eq("succeeded"),
    "captured_amount_vnd"
].sum()==910_000
assert refunds.loc[
    refunds["refund_status"].eq("settled"),
    "refund_amount_vnd"
].sum()==275_000
```

Đây là assertions cho fixture. Trong production, ngưỡng và điều kiện cần lấy từ contract, có tolerance cho dữ liệu late-arriving và xử lý exception có owner.

### 10.6. Các test bổ sung cho refund theo order

```sql
WITH captured_by_order AS (
    SELECT order_id,SUM(captured_amount_vnd) AS captured_vnd
    FROM captures
    WHERE capture_status='succeeded'
    GROUP BY order_id
),
refund_by_order AS (
    SELECT order_id,SUM(refund_amount_vnd) AS refund_vnd
    FROM refunds
    WHERE refund_status='settled'
    GROUP BY order_id
)
SELECT
    r.order_id,
    c.captured_vnd,
    r.refund_vnd
FROM refund_by_order AS r
LEFT JOIN captured_by_order AS c USING(order_id)
WHERE c.order_id IS NULL
   OR r.refund_vnd > c.captured_vnd;
```

Query tìm refund không có capture tương ứng hoặc tổng refund vượt tổng capture. Đây là exception report; có thể có ngoại lệ hợp lệ theo policy (ví dụ goodwill credit), nhưng phải phân loại và được owner phê duyệt.

## 11. Các quyết định nghiệp vụ phải chốt trước khi publish

Data Analyst có thể đề xuất metric contract, nhưng không tự quyết định chính sách kế toán, pháp lý hay payment operations.

| Quyết định | Câu hỏi cần chủ sở hữu xác nhận | Ảnh hưởng |
|:--|:--|:--|
| Ngày ghi nhận order | created_at, confirmed_at, captured_at hay recognized_at? | Phân bổ đơn và tiền theo ngày. |
| Timezone | UTC, timezone cửa hàng hay timezone khách hàng? | Ranh giới ngày/tháng và so sánh địa phương. |
| Capture | Một order nhiều capture được tính như một order hay nhiều transaction? | Count order và gross amount. |
| Cancellation | Hủy có hiệu lực khi yêu cầu, duyệt hay hệ thống xác nhận? | Ngày hủy và cancellation rate. |
| Hủy sau capture | Có giữ gross capture và ghi refund riêng không? | Lịch sử giao dịch và cohort net. |
| Refund | Dùng requested, approved, submitted hay settled? | Thời điểm và số tiền hoàn. |
| Partial refund | Cộng các refund transaction hay chỉ latest state? | Tổng tiền hoàn. |
| Refund nhiều lần | Một order có thể nhiều refund không? Có giới hạn tổng? | Cardinality và reconciliation. |
| Net metric | Event flow hay cohort net? | Cách phân bổ theo kỳ. |
| Accounting revenue | Chính sách ghi nhận, thuế, phí, shipping, voucher, returns? | Báo cáo tài chính chính thức. |
| Maturity | Bao lâu sau ngày tạo mới kết luận order không bị hủy? | Denominator và cohort rate. |
| Restatement | Khi refund đến muộn, lịch sử có được cập nhật không? | Snapshot và khả năng tái lập. |

Ghi người phê duyệt, ngày hiệu lực và phiên bản policy trong từ điển chỉ số. Khi policy thay đổi, không âm thầm áp dụng ngược cho toàn bộ lịch sử nếu chưa có quyết định restatement.

## 12. Bài tập capstone cần bàn giao

**Bài tập độc lập:** sử dụng các bảng orders, captures, cancellations và refunds trong mục 2. Dữ liệu giả định; timezone Asia/Ho_Chi_Minh; as-of 08/05/2026 00:00.

### 12.1. Nhiệm vụ

1. Viết từ điển cho ít nhất sáu metric: orders created, captured orders, gross captured, canceled orders, settled refund amount và net capture-refund flow.
2. Tính created orders theo ngày local.
3. Tính gross captured theo ngày capture local.
4. Phân loại từng canceled order thành pre-capture hoặc post-capture.
5. Tính cancellation rate theo created cohort và nêu rõ mẫu số.
6. Tính settled refund transactions, refunded orders và refund amount theo ngày settled.
7. Tính period flow và cohort net; giải thích vì sao cùng tổng nhưng phân bổ ngày khác nhau.
8. Viết ít nhất năm quality checks/reconciliation assertions.
9. Liệt kê những điểm cần Finance/Payments/Operations phê duyệt trước khi dùng metric trong dashboard chính thức.

### 12.2. Ràng buộc

- Chuyển UTC sang timezone local trước khi lấy date.
- Không xóa capture event khi order bị hủy.
- Không coi mọi order hủy là đã refund.
- Không coi refund request/pending là settled.
- Không nối raw nhiều event tables rồi cộng tiền.
- Không gọi gross captured là accounting revenue.
- Mọi rate phải có numerator, denominator, cohort/window và maturity rule.

## 13. Đáp án đối chiếu

### 13.1. Orders created theo ngày

| Ngày local | Orders |
|:--|--:|
| 01/05 | 3 |
| 02/05 | 2 |
| 03/05 | 1 |
| 04/05 | 2 |
| 05/05 | 2 |
| **Tổng** | **10** |

### 13.2. Gross captured theo ngày

| Ngày local | Orders captured | Gross |
|:--|--:|--:|
| 01/05 | 2 | 220.000 |
| 02/05 | 1 | 200.000 |
| 03/05 | 2 | 240.000 |
| 04/05 | 1 | 80.000 |
| 05/05 | 2 | 170.000 |
| **Tổng** | **8** | **910.000** |

### 13.3. Cancellation

| Order | Loại |
|:--|:--|
| A1002 | Post-capture |
| A1003 | Pre-capture |
| A1006 | Post-capture |
| A1008 | Pre-capture |

Created-cohort cancellation rate tổng thể = 4 / 10 = **40%**. Pre-capture cancellation trên created orders = 2 / 10 = **20%**. Post-capture cancellation trên captured orders = 2 / 8 = **25%**.

Ba tỷ lệ có mẫu số khác nhau; không cộng chúng với nhau. Nếu dùng cohort rate, báo thêm follow-up window và xác định cohort đã mature.

### 13.4. Refund

| Ngày settled local | Transactions | Orders | Amount |
|:--|--:|--:|--:|
| 02/05 | 1 | 1 | 120.000 |
| 04/05 | 2 | 2 | 50.000 |
| 05/05 | 1 | 1 | 90.000 |
| 06/05 | 1 | 1 | 10.000 |
| 07/05 | 1 | 1 | 5.000 |
| **Tổng** | **6** | **5** | **275.000** |

### 13.5. Period flow và cohort net

- Tổng gross captured = 910.000 VND;
- Tổng refund settled = 275.000 VND;
- Tổng capture less settled refunds = **635.000 VND**.

Period flow theo ngày là 220.000; 80.000; 240.000; 30.000; 80.000; -10.000; -5.000. Cohort net theo capture date là 100.000; 170.000; 150.000; 60.000; 155.000. Cả hai cùng cộng thành 635.000 nhưng trả lời câu hỏi khác nhau.

### 13.6. Created-cohort cancellation rate theo ngày tạo

| Created cohort | Orders created | Orders canceled đến as-of | Rate |
|:--|--:|--:|--:|
| 01/05 | 3 | 2 | **66,7%** |
| 02/05 | 2 | 0 | **0%** |
| 03/05 | 1 | 1 | **100%** |
| 04/05 | 2 | 1 | **50%** |
| 05/05 | 2 | 0 | **0%** |
| **Tổng** | **10** | **4** | **40%** |

Các tỷ lệ theo ngày chỉ có ý nghĩa khi cohort có follow-up tương đương. Trong fixture mọi outcome đã được cung cấp đến as-of; dữ liệu thực tế cần kiểm tra maturity và censoring.

### 13.7. Các lỗi cần phát hiện

- Dùng UTC date mà không convert: A1001 bị đẩy về 30/04.
- Dùng created date để nhóm gross captured: A1005 bị gán sai ngày.
- Loại capture của A1002/A1006 vì trạng thái cuối là cancelled: mất gross lịch sử.
- Trừ order amount của A1003/A1008 khỏi gross: trừ khoản chưa từng capture.
- Gộp refund transaction với cancellation event: sai số lần và ngày ghi nhận.
- Đếm refund rows thành refunded orders: A1010 có hai refund nhưng chỉ một order.
- Join raw captures/refunds theo order trước khi aggregate: có thể nhân tiền nếu nhiều capture/refund.
- Gọi net capture-refund flow là doanh thu kế toán: vượt phạm vi định nghĩa.

## 14. Checklist nghiệm thu từ điển chỉ số

**Ngữ nghĩa và thời gian**

- [ ] Mỗi metric có business question và grain.
- [ ] Ngày ghi nhận được chỉ rõ theo event tương ứng.
- [ ] UTC/local timezone, cutoff và timezone policy được ghi.
- [ ] created_at, captured_at, canceled_at, settled_at không bị dùng thay thế nhau.
- [ ] Có as-of, watermark và quy tắc late-arriving/restatement.

**Đơn hủy và thanh toán**

- [ ] Pre-capture và post-capture cancellation được phân loại.
- [ ] Capture event được giữ dù order hủy sau capture.
- [ ] Order hủy trước capture không bị trừ khỏi gross đã capture.
- [ ] Cancellation không mặc định đồng nghĩa refund.
- [ ] Refund pending/failed không cộng vào settled refund.
- [ ] Partial/multiple refunds được cộng từ transaction-level records.
- [ ] Chargeback, dispute, fee, tax, shipping và voucher có policy riêng.

**Rate và cohort**

- [ ] Numerator/denominator và population được ghi rõ.
- [ ] Cancellation rate có follow-up window/maturity.
- [ ] Captured và canceled có thể overlap; không giả định hai tập loại trừ.
- [ ] Period flow được phân biệt với cohort net.
- [ ] Cohort net có as-of cutoff và restatement policy.

**Kỹ thuật và đối soát**

- [ ] Business keys, composite keys và cardinality được kiểm.
- [ ] Event tables được aggregate đúng grain trước khi join.
- [ ] Có uniqueness, orphan, timestamp-order và refund-limit tests.
- [ ] Tổng capture/refund đối soát với nguồn cùng filter và snapshot.
- [ ] Calendar hiển thị ngày không có event.
- [ ] SQL/Python có test cho ranh giới timezone và nhiều refund trên một order.

**Quản trị và bàn giao**

- [ ] Finance xác nhận thuật ngữ accounting revenue.
- [ ] Payments xác nhận capture/refund status mapping.
- [ ] Operations xác nhận cancellation effective time.
- [ ] Owner, version, effective date và change history của metric dictionary được lưu.
- [ ] Dashboard hiển thị tên metric đủ rõ để tránh diễn giải nhầm.

**Kết luận:** một order có thể có nhiều ngày nghiệp vụ và nhiều event tiền. Hãy chọn ngày theo câu hỏi, giữ lịch sử capture/hủy/refund, phân loại hủy trước và sau capture, chỉ tính refund theo trạng thái đã định nghĩa, và tách period flow khỏi cohort net. Từ điển chỉ số chỉ đáng tin khi grain, timezone, mẫu số, as-of và policy owner đều được ghi rõ và kiểm chứng.
