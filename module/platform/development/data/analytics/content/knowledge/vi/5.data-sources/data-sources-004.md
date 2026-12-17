# Hiểu cách dữ liệu được sinh ra từ quy trình kinh doanh

## 1. Vì sao người phân tích phải hiểu quy trình tạo dữ liệu?

Trong **Data Analytics**, truy vấn SQL, notebook Python/R hay mô hình dự báo chỉ đáng tin khi người phân tích hiểu **dữ liệu đại diện cho hành động nào trong thế giới kinh doanh**. Cùng một thao tác “đặt thuê” có thể tạo ra lượt nhấn nút trên ứng dụng, một yêu cầu gửi tới máy chủ, một giao dịch thanh toán, một bản ghi đơn hàng, nhiều lần đổi trạng thái và các sự kiện phục vụ báo cáo. Không phải bản ghi nào cũng đồng nghĩa với **một đơn đặt thuê thành công**.

Ví dụ, khách bấm nút “Thanh toán” ba lần do mạng chậm. Hệ thống giao diện có thể ghi ba sự kiện nhấn, dịch vụ thanh toán nhận hai yêu cầu thử lại, nhưng cơ sở dữ liệu chỉ xác nhận **một** đặt thuê. Nếu đếm số lần nhấn hoặc số yêu cầu thanh toán thành công như số đơn hàng, kết quả phân tích sẽ sai.

Vì thế, để chuyển câu hỏi kinh doanh thành kế hoạch phân tích có căn cứ, cần lần theo đường đi:

**Quy trình nghiệp vụ → hành động/trạng thái thực tế → ghi nhận bằng hệ thống → truyền và biến đổi dữ liệu → bảng phục vụ phân tích → metric → quyết định.**

Bài học này giúp bạn:

- Xác định mỗi sự kiện, bảng dữ liệu và trường thông tin được sinh ra ở bước nghiệp vụ nào.
- Phân biệt **sự kiện** (event), **trạng thái** (state), **giao dịch** (transaction) và **ảnh chụp trạng thái** (snapshot).
- Chọn đúng **đơn vị quan sát (grain)**, khóa liên kết, mốc thời gian và quy tắc tính chỉ số.
- Nhận diện dữ liệu thiếu, trùng, đến muộn, đảo thứ tự hoặc bị lệch do quy trình ghi nhận.
- Lập kế hoạch đối soát, khám phá bằng Python/R và xác định giới hạn kết luận trước khi kiểm định, phân khúc, phân tích thử nghiệm hoặc dự báo.

## 2. Bắt đầu từ quy trình nghiệp vụ, chưa bắt đầu từ tên bảng

Giả sử một **nền tảng đặt thuê** có hành trình phổ biến: khách tìm sản phẩm, mở trang chi tiết, bắt đầu đặt thuê, xác nhận thông tin, thanh toán, nhận xác nhận đặt thuê và có thể hủy hoặc hoàn tiền sau đó. Đây là tình huống **giả định để học**, không phải mô tả hệ thống thực tế của một doanh nghiệp.

Một bản đồ quy trình đủ hữu ích cần thể hiện **bước nghiệp vụ, người/hệ thống tham gia, kết quả tạo ra và ngoại lệ**:

| Bước | Hành động hoặc điều kiện nghiệp vụ | Hệ thống thường ghi nhận | Lưu ý khi phân tích |
| --- | --- | --- | --- |
| Khám phá | Khách tìm kiếm, xem chi tiết tài sản | Sự kiện ứng dụng/web: tìm kiếm, xem chi tiết | Một khách có thể xem nhiều lần; chặn quảng cáo hoặc mất kết nối làm thiếu sự kiện |
| Bắt đầu checkout | Khách mở luồng đặt thuê | Sự kiện checkout_started, bản ghi checkout | Lượt mở lại màn hình có thể tạo sự kiện trùng; cần ID checkout ổn định |
| Xác nhận thông tin | Khách chọn thời gian, giá, điều khoản | Sự kiện chuyển bước, bản nháp/cập nhật checkout | Bản nháp chưa phải đơn thành công; giá có thể thay đổi |
| Thanh toán | Dịch vụ gửi yêu cầu và nhận phản hồi | Payment attempt, payment authorization/capture, webhook | Một checkout có nhiều lần thử; gửi thành công chưa có nghĩa tiền đã thu |
| Xác nhận đặt thuê | Backend kiểm tra điều kiện và xác nhận | Booking ID, trạng thái confirmed, sự kiện booking_confirmed | Phải xác định “thành công” theo sự kiện hoặc trạng thái nghiệp vụ chuẩn |
| Sau đặt thuê | Hủy, hoàn tiền, đổi lịch, hoàn tất sử dụng | Booking status history, refund/adjustment | Đơn từng confirmed có thể hủy sau đó; định nghĩa doanh thu thuần và booking cần quy tắc riêng |

Các **nhánh ngoại lệ** quan trọng không kém “happy path”: thanh toán thất bại, người dùng bỏ dở, hết tồn kho, webhook đến muộn, yêu cầu thử lại, xác nhận thành công nhưng thông báo gửi thất bại, hoặc đơn được điều chỉnh thủ công qua bộ phận hỗ trợ. Nếu chỉ khảo sát hành trình thành công, người phân tích dễ bỏ sót nguyên nhân và sai lệch dữ liệu.

### Sơ đồ từ hoạt động đến dữ liệu

~~~mermaid
flowchart TD
    A["Khách bắt đầu checkout"] --> B["Ứng dụng ghi sự kiện"]
    A --> C["Backend tạo/cập nhật checkout"]
    C --> D["Dịch vụ thanh toán / phản hồi"]
    D --> E{"Điều kiện xác nhận đạt?"}
    E -->|"Có"| F["Booking được xác nhận"]
    E -->|"Không"| G["Bỏ dở, lỗi hoặc chờ xử lý"]
    F --> H["CSDL giao dịch: trạng thái booking"]
    G --> H
    B --> I["Thu thập event"]
    H --> J["CDC / trích xuất bảng vận hành"]
    I --> K["Kho dữ liệu thô"]
    J --> K
    K --> L["Làm sạch, đối soát, mô hình phân tích"]
    L --> M["KPI, báo cáo, dashboard, notebook"]
~~~

Sơ đồ chỉ minh họa các nguồn thường gặp. Có hệ thống không sử dụng CDC, có hệ thống không ghi đủ event giao diện hoặc dùng kiến trúc luồng dữ liệu khác. Điều quan trọng là hiểu **nguồn nào xác nhận sự thật nghiệp vụ nào**, không mặc định mọi đường ghi nhận đều đồng nhất.

## 3. Phân biệt event, state, transaction và snapshot

| Loại dữ liệu | Nội dung | Ví dụ | Câu hỏi giải đáp tốt |
| --- | --- | --- | --- |
| **Event** | Một hành động hoặc sự kiện được ghi tại một thời điểm | checkout_started, payment_failed, booking_confirmed | Chuyện gì xảy ra và khi nào? |
| **State** | Trạng thái hiện tại của một thực thể | booking.status = confirmed | Đơn đang ở trạng thái nào? |
| **Transaction** | Thao tác nghiệp vụ có tính nhất quán của hệ thống lưu trữ | Tạo booking và cập nhật số lượng còn có thể thuê trong một giao dịch | Thay đổi nào đã được hệ thống cam kết lưu? |
| **Snapshot** | Ảnh chụp trạng thái tại một mốc xác định | Số booking đang active cuối ngày 30/11 | Tại thời điểm đó có bao nhiêu đối tượng đạt điều kiện? |
| **Change log/CDC** | Các thay đổi được trích từ cơ sở dữ liệu theo thời gian | pending → confirmed → cancelled | Trạng thái đã biến động qua các phiên bản ra sao? |

Một dòng trong bảng trạng thái **hiện tại** có thể chứa booking.status = cancelled. Điều đó không trả lời trực tiếp câu hỏi “tháng trước có bao nhiêu booking **từng** được xác nhận?”. Muốn đo lịch sử phải có event xác nhận, lịch sử trạng thái, audit log hoặc snapshot đủ chi tiết. Ngược lại, đếm mọi lần xuất hiện booking_confirmed trong luồng sự kiện có thể bị phóng đại nếu thông điệp được gửi lại.

Một đơn đặt thuê còn có thể trải qua nhiều trạng thái:

~~~text
draft → pending_payment → confirmed → in_use → completed
                           ↘ cancelled → refund_pending → refunded
       ↘ payment_failed → retry_payment
~~~

Đây là ví dụ về **state machine**: các chuyển trạng thái được phép phụ thuộc quy tắc nghiệp vụ. Không phải mọi hệ thống có chính xác các trạng thái trên, và một trạng thái như refunded có thể thuộc đối tượng **refund** riêng chứ không phải booking. Hãy xác minh tài liệu và hành vi thực tế của hệ thống trước khi dùng sơ đồ để viết truy vấn.

**Bẫy quan trọng:** “đã từng confirmed”, “đang confirmed”, “hoàn tất sử dụng” và “đã thu tiền” là **bốn câu hỏi khác nhau**. Chỉ số phải ghi rõ loại sự thật mà nó đại diện.

## 4. Từ hành động thực tế đến bản ghi: những điểm có thể lệch

### 4.1. Giao diện và backend có thể ghi nhận những sự thật khác nhau

Sự kiện client như button_clicked phản ánh một **tín hiệu tương tác**; request_sent phản ánh một lần gửi yêu cầu; response_success phản ánh phản hồi ứng dụng; bản ghi booking được backend cam kết phản ánh **kết quả nghiệp vụ**. Chúng có thể khác nhau vì mất mạng, tải lại trang, thử lại tự động, chặn công cụ đo, đổi phiên bản ứng dụng hoặc logic kiểm tra điều kiện.

Ví dụ: một lượt nhấn “Đặt thuê” chỉ nên được dùng để đo tương tác với nút; dùng nó để tính số booking thành công sẽ sai khi có thanh toán lỗi hoặc hệ thống từ chối xác nhận.

### 4.2. Đồng bộ không có nghĩa các sự kiện luôn đến đúng thứ tự

Hệ thống có thể nhận webhook thanh toán sau khi khách đã rời màn hình, hoặc luồng ghi dữ liệu đưa một event mới vào kho trước một event cũ. Hãy phân biệt:

- **event_time:** thời điểm nghiệp vụ được ghi nhận là đã xảy ra.
- **ingested_at:** thời điểm pipeline nhận bản ghi.
- **processed_at:** thời điểm dữ liệu được xử lý hoặc tính lại.
- **effective_at/valid_from:** thời điểm một trạng thái hoặc quy tắc có hiệu lực, nếu hệ thống quản lý lịch sử hiệu lực.

Nếu một event xảy ra 23:59 ngày 30/11 nhưng được thu thập lúc 00:02 ngày 01/12, nhóm phải thống nhất liệu nó thuộc **ngày sự kiện** hay **ngày thu thập**. Với KPI hành vi, thường dùng event_time sau khi đã kiểm tra độ tin cậy; với giám sát pipeline, ingested_at lại rất quan trọng.

### 4.3. Thử lại và gửi thông điệp ít nhất một lần tạo bản ghi trùng

Nhiều hệ thống ưu tiên không làm mất sự kiện bằng cách **gửi lại khi chưa nhận xác nhận**. Cùng một nghiệp vụ có thể xuất hiện nhiều thông điệp. Vì vậy, cần biết khóa định danh:

- **event_id:** định danh một lần phát sinh sự kiện, dùng để khử trùng lặp bản sao thông điệp nếu ổn định.
- **checkout_id:** định danh một phiên đặt thuê nghiệp vụ; nhiều event có thể thuộc cùng checkout.
- **payment_attempt_id:** mỗi lần thử thanh toán; một checkout có thể có nhiều attempt.
- **booking_id:** mã đặt thuê đã tạo; có thể liên quan một checkout hoặc một quy trình đặt qua kênh khác.
- **user_id:** định danh người dùng; không nhất thiết tương ứng duy nhất một thiết bị hoặc phiên.

Không có một **khóa duy nhất phù hợp mọi câu hỏi**. Đếm event_id dùng cho lượng sự kiện; đếm DISTINCT checkout_id phù hợp với số checkout hợp lệ nếu quy trình cấp ID đúng; đếm booking_id phù hợp với số đối tượng booking. Khóa chỉ có giá trị khi đã xác minh tính duy nhất, độ ổn định và các quan hệ giữa bảng.

### 4.4. Dữ liệu có thể thay đổi sau khi đã ghi

Sửa số tiền, hủy, hoàn tiền hoặc backfill lịch sử khiến kết quả tính từ trạng thái mới nhất khác báo cáo từng chốt trước đó. Cần xác định chỉ số là:

- **Theo sự kiện đã xảy ra (as occurred):** đếm việc booking từng được xác nhận.
- **Theo trạng thái tại thời điểm xem (current state):** đếm booking hiện còn confirmed.
- **Theo trạng thái tại một mốc quá khứ (as of):** đếm booking đạt trạng thái ở cuối ngày/kỳ theo lịch sử có thể tái tạo.

Trong trường hợp cần tái hiện báo cáo lịch sử, hãy lưu phiên bản logic, thời gian chốt và dùng event history, snapshot hoặc bảng có valid time phù hợp. Nếu chỉ còn trạng thái hiện tại, đừng tuyên bố có thể khôi phục chính xác mọi trạng thái quá khứ.

## 5. Tìm đúng nguồn dữ liệu và “nguồn sự thật”

Nguồn sinh dữ liệu điển hình bao gồm ứng dụng, dịch vụ backend, cơ sở dữ liệu giao dịch, hệ thống thanh toán, CRM/chăm sóc khách hàng, tệp đối soát và nguồn bên ngoài. Mỗi nguồn có mục đích vận hành, độ trễ và giới hạn riêng.

| Nguồn | Thường mạnh về | Điểm cần kiểm tra |
| --- | --- | --- |
| **Client analytics SDK** | Lượt xem, nhấn, bước giao diện, nguồn truy cập | Người dùng từ chối tracking, mất mạng, event thiếu/trùng, thay phiên bản |
| **Backend event/log** | Yêu cầu được xử lý, kết quả validate, lỗi dịch vụ | Định nghĩa success/fail, retry, correlation ID, log retention |
| **Database giao dịch (OLTP)** | Thực thể và trạng thái hệ thống đã lưu | Mô hình dữ liệu, quyền truy cập, trạng thái bị ghi đè, soft delete |
| **Thanh toán / đối soát** | Các lần thử, giao dịch được chấp nhận, hoàn tiền | Webhook đến muộn, nhiều attempt, khác múi giờ, khác khái niệm thu tiền |
| **CDC / event bus** | Lịch sử biến động hoặc luồng thay đổi dữ liệu | Bản ghi lặp, thứ tự, mất kết nối, schema evolution, offset |
| **Warehouse / data mart** | Bảng đã làm sạch, chuẩn hóa và ghép cho KPI | Lịch làm mới, phiên bản phép biến đổi, metric definition, lineage |
| **CRM / hỗ trợ khách hàng** | Khiếu nại, lý do liên hệ, tác vụ thủ công | Nhập liệu tự do, thiếu chuẩn hóa, bias do chỉ khách liên hệ được ghi |

**Source of truth** phải xác định **cho từng thuộc tính hoặc sự thật nghiệp vụ**, không nhất thiết là một hệ thống duy nhất. Ví dụ, cơ sở dữ liệu đặt thuê có thể là nguồn chuẩn cho trạng thái confirmed; nhà cung cấp thanh toán hoặc bảng đối soát được phê duyệt có thể là nguồn chuẩn cho tiền đã thu; bảng tính tạm của nhóm kinh doanh không mặc nhiên là nguồn chuẩn cho cả hai.

Khi chọn nguồn, hãy hỏi:

1. Sự kiện hoặc giá trị **được tạo bởi thao tác nào** và hệ thống nào có thẩm quyền xác nhận?
2. Bảng có chứa **tất cả các trường hợp**, kể cả thất bại/hủy/ngoại lệ, không?
3. Khóa chính, khóa ngoại và quan hệ **1–1, 1–n, n–n** là gì?
4. Dữ liệu đến theo **batch hay streaming**, mất bao lâu và có được sửa/bổ sung sau không?
5. Có lịch sử cần thiết để so sánh **as of** hoặc phân tích cohort không?
6. Có hạn chế truy cập, bảo mật hoặc mục đích sử dụng nào phải tôn trọng?

## 6. Dòng đời dữ liệu từ hệ thống vận hành đến phân tích

~~~mermaid
flowchart LR
    A["Hành động / quy tắc nghiệp vụ"] --> B["Client event / backend / OLTP"]
    B --> C["SDK, API, CDC, file hoặc streaming"]
    C --> D["Raw: lưu dấu nguồn và thời gian nhận"]
    D --> E["Clean: kiểm tra schema, trùng, khóa, thời gian"]
    E --> F["Mart: thực thể, fact, dimension, metric"]
    F --> G["SQL / Python / R"]
    G --> H["Báo cáo, dashboard, kiểm định, dự báo"]
~~~

Các tên lớp **raw / clean / mart** chỉ là một mô hình tổ chức phổ biến, không phải yêu cầu bắt buộc cho mọi hệ thống. Nguyên tắc quan trọng là mỗi bước biến đổi phải giữ được khả năng truy vết:

- **Nguồn:** hệ thống và bảng/sự kiện ban đầu, phiên bản schema, thời điểm và phạm vi trích xuất.
- **Quy tắc biến đổi:** chuẩn hóa kiểu, lọc bản ghi thử, chọn khóa, gộp event retry, chuyển múi giờ, logic tính trạng thái.
- **Đối soát:** số bản ghi đầu vào/đầu ra, số bản ghi loại, số ID trùng, tỷ lệ khóa không khớp, lượng sự kiện đến muộn.
- **Đầu ra:** tên bảng phân tích, grain, lịch cập nhật, phiên bản truy vấn, người sở hữu, kiểm thử dữ liệu.

### Khi ghép bảng: phải kiểm tra grain

Giả sử một bảng có **một dòng trên checkout**, bảng khác có **một dòng trên payment attempt**. Nếu checkout C01 có ba attempt và ghép trực tiếp theo checkout_id, kết quả có thể trở thành **ba dòng cho cùng C01**. Việc đếm COUNT(*) sau JOIN sẽ nhân ba checkout này.

Các phương án đúng tùy mục đích:

- Muốn biết **bao nhiêu checkout**: bắt đầu từ bảng checkout có một dòng/ID, hoặc khử trùng lặp checkout_id theo định nghĩa.
- Muốn biết **bao nhiêu lần thử thanh toán**: phân tích bảng payment_attempt ở grain attempt.
- Muốn biết **checkout có từng thanh toán thành công không**: tạo một cờ tổng hợp theo checkout hoặc dùng EXISTS, tránh làm nổ số hàng.
- Muốn biết **chi phí/giá trị**: xác định giao dịch được cộng, điều chỉnh/hoàn tiền và quy tắc ghi nhận trước khi SUM.

Một câu hỏi không thể trả lời chính xác chỉ bằng việc “JOIN được bảng”; **mỗi dòng sau JOIN đang đại diện cho điều gì** mới quyết định phép tính có đúng không.

## 7. Ví dụ sự kiện và KPI: “Tỷ lệ hoàn tất checkout trong 24 giờ”

Giả sử metric được định nghĩa:

\[
\text{Tỷ lệ hoàn tất 24 giờ}
= \frac{\text{Số checkout bắt đầu hợp lệ có booking confirmed trong 24 giờ}}
{\text{Tổng checkout bắt đầu hợp lệ có đủ 24 giờ theo dõi}}.
\]

Đếm theo **checkout_id duy nhất**, thời gian được tính từ sự kiện checkout_started đầu tiên; booking_confirmed phải thuộc cùng checkout, xảy ra trong khoảng từ lúc bắt đầu đến **không quá 24 giờ sau**. Cohort được gán theo ngày bắt đầu trong **múi giờ nghiệp vụ đã thống nhất**.

### Dữ liệu minh họa

Tất cả thời điểm dưới đây dùng **UTC+07:00**, thuộc một ví dụ giả định; giả sử trích dữ liệu lúc **03/11/2026 12:00**, khi mọi checkout bắt đầu ngày 01/11 đã có đủ thời gian theo dõi.

| Event ID | Checkout | Thời điểm xảy ra | Event | Diễn giải |
| --- | --- | --- | --- | --- |
| E01 | C01 | 01/11 10:00 | checkout_started | Bắt đầu lần đầu |
| E01 | C01 | 01/11 10:00 | checkout_started | Bản sao của cùng event do retry ingest |
| E02 | C01 | 01/11 10:08 | booking_confirmed | Xác nhận sau 8 phút |
| E03 | C02 | 01/11 11:00 | checkout_started | Bắt đầu checkout khác |
| E04 | C02 | 01/11 11:07 | payment_failed | Thất bại, chưa có confirmed |
| E05 | C03 | 01/11 14:00 | checkout_started | Bắt đầu checkout thứ ba |
| E06 | C03 | 02/11 11:30 | booking_confirmed | Xác nhận sau 21 giờ 30 phút |
| E07 | C04 | 01/11 16:00 | checkout_started | Bắt đầu checkout thứ tư |
| E08 | C04 | 02/11 20:00 | booking_confirmed | Xác nhận sau 28 giờ, ngoài cửa sổ 24 giờ |

Đọc đúng nghiệp vụ:

- Có **4 checkout bắt đầu duy nhất**: C01, C02, C03, C04. Bản sao E01 không tạo checkout mới.
- Có **3 checkout từng được xác nhận**, nhưng chỉ **2 checkout xác nhận trong 24 giờ**: C01, C03.
- Với định nghĩa trên, tỷ lệ là **2/4 = 50%**. C04 không được tính thành công trong 24 giờ, dù đã xác nhận sau đó.
- Nếu chỉ lọc booking_confirmed xảy ra **trong ngày 01/11**, sẽ bỏ sót C03. Nếu đếm tất cả booking_confirmed bất kể khoảng cách thời gian, lại tính sai C04.

Đây là lý do quan trọng để **chốt metric trước khi viết SQL hoặc Python**: một người có thể báo “3 đơn thành công”, người khác báo “2 checkout hoàn tất trong 24 giờ”; cả hai có thể xuất phát từ cùng dữ liệu nhưng trả lời **hai câu hỏi khác nhau**.

### Truy vấn SQL minh họa

Giả sử bảng events chứa các cột checkout_id, event_name, event_time (kiểu có múi giờ). Truy vấn dưới đây dùng cú pháp **PostgreSQL**, tính chỉ số trên cohort ngày 01/11/2026 theo UTC+07:00. Tham số as_of_timestamp phải do pipeline cung cấp theo thời điểm dữ liệu đã được chốt; ví dụ dưới dùng mốc sau khi cohort trưởng thành.

~~~sql
WITH first_starts AS (
    SELECT
        checkout_id,
        MIN(event_time) AS started_at
    FROM events
    WHERE event_name = 'checkout_started'
      AND checkout_id IS NOT NULL
    GROUP BY checkout_id
),
eligible AS (
    SELECT s.checkout_id, s.started_at
    FROM first_starts AS s
    WHERE s.started_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND s.started_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND s.started_at <= TIMESTAMPTZ '2026-11-03 12:00:00+07'
                          - INTERVAL '24 hours'
),
per_checkout AS (
    SELECT e.checkout_id,
           CASE WHEN EXISTS (
               SELECT 1
               FROM events AS b
               WHERE b.checkout_id = e.checkout_id
                 AND b.event_name = 'booking_confirmed'
                 AND b.event_time >= e.started_at
                 AND b.event_time <= e.started_at + INTERVAL '24 hours'
           ) THEN 1 ELSE 0 END AS completed_24h
    FROM eligible AS e
)
SELECT COUNT(*) AS started_checkouts,
       COALESCE(SUM(completed_24h), 0) AS completed_24h,
       1.0 * SUM(completed_24h) / NULLIF(COUNT(*), 0) AS completion_rate_24h
FROM per_checkout;
~~~

Trong mẫu trên, **MIN(event_time)** chọn mốc checkout_started đầu tiên và **EXISTS** giúp tránh đếm nhiều booking_confirmed của cùng checkout. Với bảng ví dụ, kết quả dự kiến là started_checkouts = **4**, completed_24h = **2**, completion_rate_24h = **0,5**.

Trong sản phẩm thật còn cần lọc checkout hợp lệ, loại môi trường thử nghiệm, xác minh quan hệ checkout–booking, giới hạn dữ liệu đã nhận theo thời điểm as_of, phát hiện event đến muộn và kiểm tra tính nhất quán với nguồn giao dịch. Điều kiện đủ 24 giờ theo đồng hồ **chưa đảm bảo** mọi sự kiện đã tới pipeline; cần xem độ trễ và cơ chế backfill.

### Kiểm tra nhanh bằng Python

Một notebook khám phá có thể dùng pandas để rà soát số event trùng ID, số checkout và thứ tự thời gian trước khi dựng các phép kiểm định sâu hơn:

~~~python
import pandas as pd

# Giả sử df chứa các cột event_id, checkout_id, event_name,
# event_time, ingested_at; thời gian đã được chuẩn hóa về UTC.
required = {"event_id", "checkout_id", "event_name", "event_time", "ingested_at"}
assert required.issubset(df.columns)

df["event_time"] = pd.to_datetime(df["event_time"], utc=True)
df["ingested_at"] = pd.to_datetime(df["ingested_at"], utc=True)

null_keys = df[["event_id", "checkout_id"]].isna().sum()
duplicate_messages = df.duplicated(subset=["event_id"]).sum()
late_arrivals = (df["ingested_at"] - df["event_time"]).dt.total_seconds() > 3600

print("Missing keys:", null_keys.to_dict())
print("Duplicate event IDs:", int(duplicate_messages))
print("Events ingested more than 1 hour late:", int(late_arrivals.sum()))

# Khám phá chi tiết bản ghi nghi vấn trước khi quyết định loại bỏ.
suspect = df.loc[late_arrivals | df.duplicated(["event_id"], keep=False)]
print(suspect[["event_id", "checkout_id", "event_name"]].head())
~~~

Đây là **đoạn minh họa** trên biến df do người học nạp; không phải một script chạy độc lập khi chưa có dữ liệu đầu vào. Một event có ingested_at sớm hơn event_time đôi khi do lệch đồng hồ; cần kiểm tra thêm các giá trị độ trễ âm. Không nên tự động xóa mọi event được coi là trùng theo event_id nếu hệ thống cấp ID không ổn định hoặc dữ liệu payload có mâu thuẫn.

## 8. Đường sinh dữ liệu quyết định sai lệch phân tích

### 8.1. Thiếu dữ liệu có thể không ngẫu nhiên

Sự kiện ứng dụng thường thiếu ở những người chặn tracking, dùng phiên bản cũ hoặc gặp mất mạng. Nếu chính những người này cũng có hành vi mua khác biệt, tập sự kiện quan sát được không đại diện đầy đủ cho tất cả khách hàng. Kết quả phân khúc hoặc mô hình dự báo có thể bị **selection bias**; bổ sung số lượng hàng không tự khắc phục sai lệch.

Ví dụ: chỉ những khách liên hệ hỗ trợ mới có “lý do hủy” được gắn nhãn. Dùng bảng hỗ trợ để suy ra cơ cấu lý do hủy cho **mọi** khách có thể sai, vì nhóm không liên hệ hỗ trợ không được quan sát.

### 8.2. Dữ liệu được sinh ra bởi hành động của chính doanh nghiệp

Khuyến mãi, chính sách giá, giao diện và thuật toán gợi ý tác động đến **ai xuất hiện trong dữ liệu** và hành vi của họ. Khi nhóm kinh doanh chỉ phát ưu đãi cho khách có nguy cơ rời bỏ cao, tương quan giữa ưu đãi và tỷ lệ rời bỏ không đủ để kết luận ưu đãi gây tăng rời bỏ.

Muốn đo tác động, cần thiết kế thử nghiệm ngẫu nhiên hoặc phương pháp suy luận nhân quả phù hợp, với giả định rõ ràng. **Quy trình phân bổ ưu đãi** là một phần của quá trình sinh dữ liệu, không phải chi tiết có thể bỏ qua.

### 8.3. Chỉ quan sát các đối tượng đã đi qua một cổng

Phân tích giá trị đơn hàng trung bình của các booking **đã thành công** không mô tả hành vi của những người đã bỏ checkout. Nếu một thay đổi sản phẩm làm nhiều đơn giá thấp rời phễu hơn, giá trị trung bình **trong nhóm còn lại** có thể tăng dù doanh nghiệp mất giao dịch. Cần luôn xác định ai được đưa vào mẫu số và ai bị loại.

### 8.4. Mốc thời gian của biến kết quả phải xảy ra sau biến giải thích

Khi dự báo người dùng sẽ hủy trong 30 ngày, đặc trưng chỉ được lấy từ dữ liệu **có sẵn tại thời điểm dự báo**. Nếu dùng trường “lý do hủy” được ghi sau khi khách hủy, mô hình sẽ bị **rò rỉ dữ liệu (data leakage)** và đạt kết quả kiểm thử không thực tế.

Một lần nữa, hiểu sự kiện được ghi **khi nào, bởi ai và sau bước nào** quyết định việc phân tích có hợp lệ hay không.

## 9. Chất lượng dữ liệu phải đối chiếu với hành vi nghiệp vụ

Không phải lỗi nào cũng thấy được từ việc kiểm tra cột có NULL. Hãy thiết kế các phép kiểm tra dựa trên **quy tắc của quy trình**:

| Kiểm tra | Ví dụ điều kiện | Hành động khi bất thường |
| --- | --- | --- |
| **Tính duy nhất** | Một checkout_id duy nhất ở bảng master checkout | Kiểm tra retry, thao tác upsert và khóa nguồn |
| **Tính hợp lệ** | Số tiền không âm; trạng thái thuộc danh sách hợp lệ | Kiểm tra logic nhập liệu, bản ghi điều chỉnh hoặc schema mới |
| **Toàn vẹn tham chiếu** | Payment attempt có checkout liên quan; booking có khóa hợp lệ | Tìm sự kiện đến muộn, kênh ngoại lệ hoặc lỗi JOIN |
| **Thứ tự nghiệp vụ** | Confirmed không trước started trong cùng checkout theo cùng chuẩn đồng hồ | So sánh event_time, timezone, clock skew, luồng ngoại lệ |
| **Độ đầy đủ theo phễu** | Lượt confirmed có đường liên hệ được tới checkout hoặc nguồn đặt trực tiếp | Xác định kênh khác, tracking thiếu hoặc thay đổi quy trình |
| **Độ trễ và độ tươi** | Event đến trong ngưỡng được kỳ vọng; batch được cập nhật đúng lịch | Điều tra pipeline, webhook hoặc cơ chế backfill |
| **Tính nhất quán tổng** | Tổng confirmed theo nguồn chuẩn khớp mart trong phạm vi đã thống nhất | Rà soát lọc, grain, event trùng, xử lý trạng thái |
| **Tính liên tục của định nghĩa** | Phiên bản ứng dụng mới không làm rơi event bất thường | Kiểm tra release, schema và đổi tên event |

Không phải mọi ngoại lệ đều sai dữ liệu. **Booking confirmed không có checkout_started** có thể là đơn được tạo qua API đối tác hoặc thao tác của tổng đài. Trước khi xóa, cần xác nhận đó là luồng nghiệp vụ hợp lệ hay tracking bị thiếu.

### Bản đồ lineage tối thiểu cho một KPI

~~~text
KPI: checkout_completion_24h
  → Bảng phân tích: mart_checkout_cohorts
      → Logic: first checkout_started per checkout_id;
               any booking_confirmed in [started_at, started_at + 24h]
          → Nguồn event: backend checkout service
          → Nguồn đối soát: booking transaction / status history
  → Lịch dữ liệu: làm mới theo chu kỳ đã thống nhất
  → Kiểm tra: unique checkout_id, missing keys, late events, reconciliation
  → Chủ sở hữu: nhóm nghiệp vụ checkout và nhóm dữ liệu
~~~

Lineage giúp người sử dụng báo cáo trả lời **“con số này từ đâu đến?”** và giúp điều tra khi một bảng, trường, bước nghiệp vụ hoặc phần mềm thu thập sự kiện thay đổi.

## 10. Bảo vệ dữ liệu khi tìm hiểu quy trình sinh dữ liệu

Hiểu dòng dữ liệu không đồng nghĩa cần truy cập toàn bộ thông tin cá nhân. Đối với dữ liệu người dùng và thanh toán:

- Chỉ lấy **những trường cần cho câu hỏi**; ưu tiên dữ liệu tổng hợp hoặc ID giả danh (pseudonymous) khi phù hợp.
- Không sao chép mật khẩu, token thanh toán, số thẻ hoặc thông tin nhạy cảm vào notebook, log, ảnh chụp hay báo cáo.
- Kiểm soát phân quyền, mục đích sử dụng, thời hạn lưu giữ và cách chia sẻ theo quy định áp dụng.
- Chú ý khả năng **tái định danh** khi kết hợp nhiều bảng hoặc lọc các nhóm có rất ít người.
- Khi cần dữ liệu từ đối tác hay nguồn bên ngoài, ghi điều kiện cho phép sử dụng và kiểm tra phạm vi đồng ý/ủy quyền phù hợp.

Một tập dữ liệu có tính kỹ thuật “join được” không tự động đồng nghĩa có quyền dùng nó cho mục đích phân tích mới.

## 11. Quy trình làm việc cho một yêu cầu phân tích

Khi nhận câu hỏi: **“Vì sao tỷ lệ đặt thuê thành công giảm?”**, có thể làm theo trình tự:

1. **Làm rõ quyết định:** người quản lý cần khoanh vùng sự cố, đánh giá thay đổi hay phê duyệt thử nghiệm? Mốc thời gian cần câu trả lời là khi nào?
2. **Vẽ hành trình nghiệp vụ:** checkout bắt đầu ở đâu, trạng thái xác nhận là gì, những ngoại lệ và kênh đặt trực tiếp nào tồn tại?
3. **Lập bản đồ nguồn:** event từ client/backend, booking từ cơ sở dữ liệu giao dịch, payment từ dịch vụ tương ứng, mart được tạo bởi pipeline nào?
4. **Chốt metric contract:** checkout duy nhất; booking confirmed trong 24 giờ; cohort theo started_at; múi giờ, loại trùng, kỳ đối chiếu và thời điểm khóa.
5. **Đối soát nguồn–mart:** kiểm tra tỷ lệ thiếu/trùng, mapping checkout–booking, thay đổi schema, độ trễ, số lượng ở từng giai đoạn.
6. **Khám phá bằng Python/R hoặc SQL:** xu hướng, phân khúc thiết bị/phiên bản/kênh, cơ cấu người dùng, mẫu số và biên độ biến động.
7. **Đánh giá mức suy luận có thể hỗ trợ:** mô tả biến động, kiểm định giả thuyết, phân tích A/B test hoặc dự báo; nêu rõ đâu là quan sát và đâu là giả thuyết cần kiểm chứng.
8. **Bàn giao kết quả:** kết luận gắn với nguồn dữ liệu, giới hạn, độ tin cậy, hướng kiểm chứng tiếp và người chịu trách nhiệm hành động.

Một câu hỏi “vì sao” đôi khi chỉ có thể trả lời trước mắt rằng **“nhóm nào và giai đoạn nào đóng góp vào biến động”**; chứng minh quan hệ nhân quả cần thêm dữ liệu hoặc thiết kế kiểm định. Công khai giới hạn này giúp quyết định kinh doanh đáng tin hơn.

## 12. Bài tập: đọc dấu vết nghiệp vụ

### Đề bài

Giả sử một nhóm dữ liệu nhận được những ghi nhận sau, **độc lập với ví dụ mục 7**:

| Bản ghi | Nội dung | Mã liên hệ |
| --- | --- | --- |
| 1 | 08:00:00, checkout_started | checkout K01 |
| 2 | 08:00:05, payment_attempt_created | attempt P01, checkout K01 |
| 3 | 08:00:08, payment_failed | attempt P01, checkout K01 |
| 4 | 08:01:10, payment_attempt_created | attempt P02, checkout K01 |
| 5 | 08:01:13, payment_success | attempt P02, checkout K01 |
| 6 | 08:01:15, booking_confirmed | booking B01, checkout K01 |
| 7 | 08:01:15, booking_confirmed | booking B01, checkout K01 (bản sao do ingest retry) |

**Yêu cầu:**

1. Có bao nhiêu checkout, bao nhiêu payment attempt, bao nhiêu lần thử thất bại và bao nhiêu booking được xác nhận duy nhất?
2. Nếu nhóm dùng số hàng JOIN checkout với payment_attempt rồi đếm COUNT(*), lỗi gì có thể xảy ra?
3. Nêu một trường hợp cùng booking được xác nhận nhưng sự kiện xác nhận tới kho muộn; KPI chốt lúc nào sẽ có nguy cơ thiếu?
4. Trình bày ba điều cần xác minh trước khi dùng dữ liệu để đánh giá tác động của việc rút gọn bước thanh toán.

### Tự đối chiếu

- Có **1 checkout K01**, **2 payment attempt P01 và P02**, **1 attempt thất bại**, **1 booking B01 được xác nhận duy nhất**. Hai hàng booking_confirmed ở cuối không phải hai đơn nếu thực chất là bản sao của cùng thông điệp/nghiệp vụ.
- Nếu JOIN trực tiếp bảng checkout một dòng/K01 với bảng attempt hai dòng/K01, sẽ có **hai hàng cho cùng checkout**. COUNT(*) sau JOIN đo số hàng kết quả JOIN, không phải số checkout.
- Nếu sự kiện booking_confirmed đến kho **sau thời điểm chốt KPI**, dashboard được cập nhật sớm có thể đếm thiếu. Cần theo dõi độ trễ và quy tắc tính lại/backfill; không chỉ kiểm tra thời điểm xảy ra của event.
- Trước khi nói bước thanh toán rút gọn gây cải thiện, cần xác minh **định nghĩa tỷ lệ thành công và chất lượng tracking**, **cách phân nhóm/thiết kế thử nghiệm hoặc nhóm so sánh**, **các yếu tố đồng thời và chỉ số bảo vệ** như lỗi thanh toán/hoàn tiền. Số liệu trước–sau đơn thuần chưa chứng minh quan hệ nhân quả.

## 13. Checklist trước khi tin vào một nguồn dữ liệu

- [ ] Tôi mô tả được **hành động nghiệp vụ** sinh ra mỗi dữ kiện quan trọng.
- [ ] Tôi biết nguồn đang ghi **event, trạng thái hiện tại, lịch sử thay đổi hay snapshot**.
- [ ] Tôi hiểu **grain, khóa chính/khóa ngoại, quan hệ JOIN** và nơi có thể sinh bản ghi trùng.
- [ ] Tôi phân biệt được event_time, ingested_at, độ trễ và cửa sổ quan sát.
- [ ] Tôi đã ghi **định nghĩa KPI**, mẫu số, phạm vi, cohort và quy tắc khử trùng lặp.
- [ ] Tôi đã khảo sát **luồng thất bại, retry, hủy, hoàn tiền, thao tác thủ công** và các kênh ngoài ứng dụng.
- [ ] Tôi biết dữ liệu đã đi qua những **pipeline, phép biến đổi và phiên bản** nào.
- [ ] Tôi đã kiểm tra độ đầy đủ, tính duy nhất, toàn vẹn tham chiếu, thứ tự trạng thái và đối soát nguồn–mart.
- [ ] Tôi hiểu **ai có mặt và ai vắng mặt** trong dữ liệu, để tránh ngộ nhận về đại diện và quan hệ nhân quả.
- [ ] Tôi sử dụng dữ liệu đúng quyền, đúng mục đích và chỉ đưa thông tin cần thiết vào đầu ra.
- [ ] Tôi có thể giải thích giới hạn của dữ liệu trước khi đưa ra khuyến nghị.

**Ghi nhớ:** Một con số không xuất hiện độc lập; nó là kết quả của **một hành động, một quy tắc nghiệp vụ, một cơ chế ghi nhận và một chuỗi biến đổi dữ liệu**. Hiểu chuỗi đó là điều kiện để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo tạo ra kết luận có thể kiểm chứng và khuyến nghị có căn cứ.
