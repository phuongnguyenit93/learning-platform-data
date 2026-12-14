# Spy và mock: quan sát hoặc kiểm chứng tương tác

> **Thành phần thay thế** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Khi kiểm thử một thành phần, điều quan trọng đôi khi không chỉ là giá trị trả về mà còn là cách thành phần đó giao tiếp với các phụ thuộc: có gọi đúng dịch vụ, truyền đúng dữ liệu, gọi đúng số lần và tuân thủ thứ tự cần thiết hay không. Spy giúp quan sát các tương tác đã xảy ra, còn mock cho phép thiết lập hành vi giả lập cùng những kỳ vọng tương tác cần được xác minh. Bài học trình bày cách chọn và sử dụng hai loại test double này để kiểm tra hợp đồng tương tác mà không làm test phụ thuộc quá mức vào chi tiết cài đặt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của spy và mock trong kiểm thử thành phần có phụ thuộc.
2. Phân biệt state verification với behavior/interaction verification.
3. Mô tả cách spy ghi nhận lời gọi và cách mock thiết lập hành vi cùng kỳ vọng.
4. Phân biệt spy, mock, stub và fake trong ngữ cảnh test double.
5. Xác định tương tác nào là một phần của hợp đồng cần kiểm chứng.
6. Kiểm tra đối tượng nhận lời gọi, phương thức, tham số, số lần và thứ tự khi có căn cứ.
7. Sử dụng spy để quan sát mà không vô tình kích hoạt side effect ngoài ý muốn.
8. Sử dụng mock để cô lập phụ thuộc bên ngoài và kiểm tra hành vi của thành phần đang xét.
9. Thiết kế kiểm tra tương tác cho luồng thành công, thất bại, retry và bất đồng bộ.
10. Nhận diện test brittle do xác minh quá sâu chi tiết nội bộ và lựa chọn mức kiểm tra phù hợp.

## 1. Tình huống mở đầu: kết quả đúng nhưng tương tác có thể sai

Một ứng dụng bán hàng có chức năng đặt hàng. Khi đơn được tạo thành công, hệ thống cần gửi thông báo xác nhận cho khách hàng.

Một test chỉ kiểm tra response của API:

> API trả mã thành công và response chứa mã đơn hàng.

Test này hữu ích, nhưng chưa trả lời được một số câu hỏi:

- Dịch vụ thông báo có được gọi không?
- Thông báo có được gửi cho đúng người nhận không?
- Nội dung có chứa đúng mã đơn không?
- Nếu người dùng gửi lại request do timeout, hệ thống có gửi hai thông báo không?
- Nếu lưu đơn thất bại, thông báo có bị gửi nhầm không?

Có thể kiểm tra những tương tác đó bằng **spy** hoặc **mock**.

- Dùng spy để quan sát lời gọi tới cổng gửi thông báo và xem tham số thực tế đã truyền.
- Dùng mock để thay cổng gửi thông báo bằng một đối tượng kiểm soát được, thiết lập hành vi và xác minh nó được gọi đúng một lần với dữ liệu theo hợp đồng.

Hai kỹ thuật đều giúp kiểm tra tương tác, nhưng cách sử dụng và mục tiêu có khác biệt. Nếu xác minh mọi lời gọi nội bộ mà không có lý do, test có thể trở nên mong manh: chỉ cần đổi cách tổ chức code là test fail dù hành vi bên ngoài vẫn đúng.

Bài học này tập trung vào câu hỏi: **khi nào cần quan sát tương tác, khi nào cần kiểm soát và xác minh tương tác, và cần kiểm tra đến mức nào để test có giá trị?**

## 2. Test double và kiểm thử tương tác

### 2.1. Test double là gì?

**Test double (thành phần thay thế trong kiểm thử)** là đối tượng hoặc thành phần được dùng thay cho một phụ thuộc thật trong test. Nó giúp cô lập đối tượng đang kiểm thử, tạo điều kiện có thể kiểm soát và quan sát cách các thành phần phối hợp.

Ví dụ, một dịch vụ đặt hàng phụ thuộc vào:

- Payment gateway.
- Email sender.
- Inventory service.
- Clock.
- Message publisher.

Trong test, không nhất thiết phải gọi hệ thống thanh toán thật hoặc gửi email thật. Có thể thay các phụ thuộc đó bằng test double phù hợp với mục tiêu.

Một số loại test double thường gặp:

| Loại | Vai trò chính | Ví dụ |
| --- | --- | --- |
| Dummy | Được truyền vào để thỏa chữ ký nhưng không được sử dụng trong phép thử | Một đối tượng context không cần đọc |
| Stub | Trả dữ liệu hoặc kết quả đã định trước | Repository trả về một đơn hàng mẫu |
| Fake | Cài đặt đơn giản nhưng có hành vi thực tế ở mức giới hạn | Repository in-memory |
| Spy | Ghi nhận lời gọi và tham số để kiểm tra sau khi thực thi | Spy ghi nhận email sender được gọi |
| Mock | Thiết lập kỳ vọng tương tác và thường cung cấp hành vi giả lập | Mock yêu cầu payment gateway được gọi một lần |

Tên gọi và API có thể khác giữa framework. Một thư viện có thể gọi mọi đối tượng ghi nhận lời gọi là mock, trong khi thư viện khác phân biệt spy và mock rõ hơn. Cần hiểu hành vi thực tế của công cụ thay vì chỉ dựa vào nhãn.

### 2.2. State verification và behavior verification

Có hai hướng kiểm tra phổ biến:

**State verification (kiểm tra trạng thái):** xác nhận kết quả hoặc trạng thái sau hành động.

Ví dụ:
- Đơn hàng chuyển sang PAID.
- Tổng tiền được tính đúng.
- Repository lưu một bản ghi với trạng thái mong đợi.

**Behavior/interaction verification (kiểm tra hành vi/tương tác):** xác nhận thành phần đã tương tác với phụ thuộc theo hợp đồng.

Ví dụ:
- Payment gateway nhận yêu cầu đúng số tiền.
- Notification publisher được gọi một lần.
- Không gọi dịch vụ giao hàng nếu địa chỉ không hợp lệ.

Hai hướng bổ sung cho nhau. Kiểm tra trạng thái thường cho biết kết quả cuối; kiểm tra tương tác giúp xác nhận một hành động hoặc lời gọi có ý nghĩa đã xảy ra. Không nên thay mọi state assertion bằng interaction assertion.

### 2.3. Khi nào cần kiểm tra tương tác?

Interaction verification hữu ích khi:

- Tác động bên ngoài quan trọng nhưng không thể hoặc không nên thực hiện thật trong test.
- Cần bảo đảm một lệnh được gửi tới phụ thuộc.
- Cần kiểm tra số lần gọi để tránh side effect trùng.
- Cần xác nhận dữ liệu được truyền qua ranh giới thành phần.
- Cần bảo đảm một hành động không xảy ra trong điều kiện nhất định.
- Cần xác minh thứ tự giữa các tương tác có quan hệ nhân quả.
- Trạng thái cuối không đủ để chứng minh hành vi theo hợp đồng.

Ví dụ, nếu một hàm tính tổng tiền trả về đúng giá trị, thường chỉ cần kiểm tra kết quả. Không cần mock mọi hàm nội bộ mà nó gọi. Nhưng nếu dịch vụ thanh toán phải gửi đúng amount và idempotency key tới gateway, tương tác đó có ý nghĩa nghiệp vụ và có thể cần xác minh.

## 3. Spy là gì?

**Spy** là test double ghi nhận những tương tác xảy ra với một đối tượng hoặc hàm. Spy có thể theo dõi một đối tượng thật, thường bằng cách bọc (wrap) đối tượng đó và ghi lại lời gọi trước hoặc sau khi chuyển tiếp tới implementation thật.

Spy thường cho phép kiểm tra sau khi hành động kết thúc:

- Phương thức nào được gọi.
- Gọi bao nhiêu lần.
- Đối số nào được truyền.
- Thứ tự lời gọi.
- Kết quả hoặc exception nếu công cụ hỗ trợ ghi nhận.
- Đối tượng nào thực hiện tương tác.

### 3.1. Spy có thể chuyển tiếp tới đối tượng thật

Một spy bọc collaborator thật có thể hoạt động như sau:

~~~text
Thành phần đang kiểm thử
        |
        v
       Spy  ---- ghi nhận lời gọi
        |
        v
Đối tượng thật ---- thực hiện hành vi
~~~

Ví dụ, một formatter thật tạo chuỗi thông báo. Spy ghi nhận rằng formatter nhận đúng dữ liệu và vẫn để formatter thực thi thật.

Điểm cần lưu ý: vì lời gọi có thể được chuyển tiếp, spy có thể kích hoạt side effect thật. Nếu đối tượng được theo dõi là email sender, payment client hoặc file writer, việc dùng spy không tự động làm các tác động đó trở nên an toàn.

### 3.2. Spy có thể quan sát mà không gọi implementation thật

Một số framework cho phép thay thế hành vi của một phương thức cụ thể trong spy. Khi đó, test có thể ghi nhận lời gọi nhưng trả về giá trị giả lập thay vì thực thi phương thức gốc.

Cách dùng này gần với partial mock hoặc stub trên spy. Cần đọc rõ chế độ call-through của framework:

- Call-through: ghi nhận rồi gọi implementation thật.
- Replace/stub: ghi nhận nhưng dùng hành vi thay thế.
- Partial: một số phương thức gọi thật, một số phương thức bị thay thế.

Không nên giả định mọi spy đều tự động gọi thật hoặc luôn chặn lời gọi thật.

### 3.3. Ví dụ spy quan sát thông báo

Giả sử thành phần OrderService gọi NotificationSender.send() sau khi tạo đơn. Ta muốn quan sát lời gọi trong một môi trường test an toàn.

~~~text
sender_spy = Spy.wrap(sandbox_notification_sender)

service = OrderService(
    repository = test_repository,
    notification_sender = sender_spy
)

result = service.place_order(valid_order_request)

assert result.status == "CREATED"
assert sender_spy.call_count("send") == 1
assert sender_spy.last_call("send").recipient == expected_email
assert sender_spy.last_call("send").payload.order_id == result.order_id
~~~

Đây là pseudocode minh họa, không phải cú pháp của một framework cụ thể.

Spy cho biết phương thức send đã được gọi, số lần và dữ liệu truyền vào. Đối tượng được bọc vẫn là sender sandbox, vì vậy test không gửi email thật.

### 3.4. Khi nào spy phù hợp?

- Muốn quan sát collaborator thật hoặc một fake an toàn.
- Muốn xác nhận tham số thực tế mà không thay toàn bộ hành vi.
- Muốn kiểm tra một sự kiện hoặc callback đã được phát.
- Muốn đo số lần gọi để phát hiện thao tác lặp.
- Muốn tìm hiểu tương tác trong một luồng có nhiều bước.

Spy đặc biệt hữu ích khi đối tượng thật đã có hành vi phù hợp với test nhưng cần thêm khả năng quan sát.

## 4. Mock là gì?

**Mock** là test double được cấu hình để cung cấp hành vi giả lập và/hoặc đặt kỳ vọng về cách đối tượng đang kiểm thử tương tác với nó. Sau khi thực thi, test xác minh những kỳ vọng đó đã được đáp ứng.

Một mock có thể định nghĩa:

- Phương thức nào được phép gọi.
- Phương thức trả về giá trị nào.
- Phương thức phát sinh exception nào.
- Đối số nào phải được truyền.
- Số lần gọi mong đợi.
- Thứ tự lời gọi nếu có ý nghĩa.
- Tương tác nào không được phép xảy ra.

Trong một số framework, kỳ vọng được khai báo trước khi chạy và được kiểm tra tự động ở cuối test. Framework khác cho phép tạo mock, chạy hành động rồi gọi assertion riêng.

### 4.1. Mock kiểm soát phụ thuộc

~~~text
Thành phần đang kiểm thử
        |
        v
       Mock
        |
        +-- trả response đã cấu hình
        |
        +-- ghi nhận lời gọi
        |
        +-- xác minh kỳ vọng
~~~

Ví dụ, mock payment gateway có thể trả kết quả thanh toán thành công mà không gọi nhà cung cấp thật. Test đồng thời xác minh amount và idempotency key.

### 4.2. Ví dụ mock cổng thanh toán

~~~text
gateway_mock = Mock()
gateway_mock.expect(
    method = "charge",
    times = 1,
    arguments = {
        amount: 250000,
        currency: "VND",
        idempotency_key: "PAY-TEST-001"
    },
    returns = PaymentResult(status = "AUTHORIZED")
)

service = PaymentService(gateway = gateway_mock)

result = service.pay(order_with_total_250000)

assert result.status == "PAID"
gateway_mock.verify_expectations()
~~~

Ví dụ dùng pseudocode. Trong ứng dụng thực tế, trạng thái đơn có thể là PAYMENT_PENDING cho đến khi có xác nhận theo đúng quy trình. Expected result phải dựa trên hợp đồng đã được xác nhận.

### 4.3. Mock kỳ vọng một tương tác không xảy ra

Mock cũng có thể giúp xác nhận một phụ thuộc không được gọi.

Ví dụ: nếu giỏ hàng không hợp lệ, dịch vụ không được yêu cầu thanh toán.

~~~text
gateway_mock.expect_never("charge")

result = service.pay(invalid_order)

assert result.status == "REJECTED"
gateway_mock.verify_expectations()
~~~

Kiểm tra không gọi là hữu ích khi lời gọi có side effect hoặc có ý nghĩa về quyền, chi phí hay trạng thái. Không nên xác minh mọi phương thức không liên quan đều không được gọi.

### 4.4. Mock không phải hệ thống thật

Mock phản ánh hợp đồng mà test thiết lập, không bảo đảm dịch vụ thật có hành vi giống hệt. Nếu mock trả một response không thể xảy ra trong thực tế, test có thể Pass nhưng không phản ánh tích hợp thật.

Vì vậy:
- Mock cần dựa trên API contract hoặc hành vi đã xác nhận.
- Dùng contract test hoặc integration test để kiểm tra tương thích với dịch vụ thật.
- Không để mock trở thành nguồn định nghĩa duy nhất cho expected behavior.
- Cập nhật mock khi hợp đồng thay đổi.

## 5. So sánh spy và mock

| Tiêu chí | Spy | Mock |
| --- | --- | --- |
| Mục tiêu chính | Quan sát tương tác đã xảy ra | Thiết lập hành vi và kỳ vọng tương tác |
| Hành vi mặc định | Thường có thể chuyển tiếp tới đối tượng thật, tùy công cụ | Thường dùng hành vi được cấu hình thay cho phụ thuộc thật |
| Cách xác minh | Kiểm tra lịch sử lời gọi sau khi thực thi | Xác minh kỳ vọng đã khai báo hoặc assertion sau thực thi |
| Phụ thuộc thật | Có thể bọc đối tượng thật hoặc fake | Thường thay thế phụ thuộc bằng đối tượng giả lập |
| Điều khiển response | Có thể có, tùy framework | Là mục đích sử dụng phổ biến |
| Rủi ro | Vô tình kích hoạt side effect thật | Mô phỏng sai hợp đồng, test quá gắn với chi tiết gọi |
| Ví dụ | Theo dõi sender sandbox được gọi với payload nào | Thay gateway bằng mock và yêu cầu charge đúng một lần |

Tên gọi không hoàn toàn thống nhất giữa framework. Một thư viện có thể có Mock ghi nhận lời gọi và cho phép kiểm tra như spy; thư viện khác tách Spy và Mock. Khi sử dụng, cần hiểu ba điều: hành vi có được chuyển tiếp tới đối tượng thật không, response được cấu hình ở đâu và kỳ vọng được xác minh như thế nào.

### 5.1. Chọn theo câu hỏi cần trả lời

- “Lời gọi thực tế có xảy ra không và mang dữ liệu gì?” — Spy có thể phù hợp.
- “Tôi muốn thay phụ thuộc bằng hành vi kiểm soát được và xác nhận hợp đồng tương tác” — Mock phù hợp.
- “Tôi chỉ cần trả dữ liệu cố định để test logic” — Stub thường đơn giản hơn.
- “Tôi cần một triển khai đơn giản nhưng có hành vi thực tế” — Fake có thể phù hợp.
- “Tôi chỉ cần một tham số không được sử dụng” — Dummy là đủ.

Không nên chọn mock chỉ vì framework hỗ trợ dễ dàng. Chọn loại test double tối giản có thể chứng minh mục tiêu.

## 6. Xác định hợp đồng tương tác cần kiểm tra

Trước khi tạo spy hoặc mock, hãy xác định tương tác nào thuộc trách nhiệm của thành phần.

### 6.1. Đối tượng nhận lời gọi

Cần xác định lời gọi phải tới collaborator nào. Ví dụ:

- PaymentService gọi PaymentGateway.
- OrderService gọi OrderRepository.
- AccessService gọi AuditPublisher.
- ReportService gọi StorageClient.

Nếu test chỉ quan tâm hành vi của OrderService, không cần xác minh mọi phương thức nội bộ mà OrderService sử dụng.

### 6.2. Phương thức hoặc thông điệp

Tên phương thức có thể không phải hợp đồng ổn định. Điều quan trọng là ý nghĩa của hành động.

Ví dụ:
- charge tạo yêu cầu thanh toán.
- publish phát sự kiện đơn hàng.
- send gửi thông báo.
- reserve giữ tồn kho.

Nếu nhóm đổi tên phương thức nhưng hợp đồng tương tác không đổi, test không nên fail chỉ vì tên nội bộ thay đổi, trừ khi tên đó là một phần của API công khai đang được kiểm tra.

### 6.3. Đối số và nội dung dữ liệu

Xác minh các dữ liệu quan trọng:

- Số tiền và đơn vị tiền tệ.
- Mã đối tượng.
- Người nhận.
- Quyền hoặc tenant.
- Correlation ID.
- Idempotency key.
- Loại sự kiện.
- Phiên bản schema.

Không nên so sánh toàn bộ object nếu nhiều trường là metadata ngẫu nhiên hoặc không liên quan. Có thể dùng matcher kiểm tra một tập trường có ý nghĩa.

### 6.4. Số lần gọi (cardinality)

Các kỳ vọng thường gặp:

- Exactly once: đúng một lần.
- At least once: ít nhất một lần.
- At most once: không quá một lần.
- Never: không được gọi.
- Between: trong khoảng số lần được quy định.

Chọn cardinality theo hợp đồng. Ví dụ gửi thông báo xác nhận có thể yêu cầu một event logic cho mỗi đơn, nhưng message broker có thể giao message ít nhất một lần và consumer phải xử lý idempotent. Không nhầm số lần gọi API với số lần side effect thực sự được ghi nhận.

### 6.5. Thứ tự tương tác

Chỉ kiểm tra thứ tự khi có quan hệ nhân quả hoặc yêu cầu rõ.

Ví dụ:
1. Lưu đơn thành công.
2. Sau đó phát sự kiện OrderCreated.

Nếu phát event trước khi lưu đơn và lưu thất bại, consumer có thể nhận một sự kiện không phản ánh dữ liệu đã commit.

Tuy nhiên, không nên kiểm tra thứ tự của các lời gọi độc lập nếu thứ tự không thuộc hợp đồng. Điều đó làm test phụ thuộc chi tiết triển khai và giảm khả năng thay đổi kiến trúc.

### 6.6. Kết quả hoặc lỗi của phụ thuộc

Mock có thể trả:

- Kết quả thành công.
- Từ chối nghiệp vụ.
- Timeout.
- Lỗi kết nối.
- Exception.
- Response không đầy đủ hoặc không hợp lệ.

Mỗi hành vi cần có căn cứ trong hợp đồng hoặc mục tiêu kiểm thử. Không nên tạo response tùy tiện khiến test xác minh một tình huống không thể xảy ra.

## 7. Quy trình sử dụng spy và mock trong test

Một test có interaction verification thường đi theo cấu trúc Arrange–Act–Assert.

~~~mermaid
flowchart TD
    A["Arrange<br/>Tạo test subject và spy/mock"] --> B["Configure<br/>Định nghĩa hành vi hoặc kỳ vọng"]
    B --> C["Act<br/>Thực hiện hành động cần kiểm thử"]
    C --> D["Assert state<br/>Kiểm tra kết quả nghiệp vụ"]
    D --> E["Verify interaction<br/>Kiểm tra lời gọi và tham số"]
    E --> F["Cleanup<br/>Khôi phục tài nguyên test"]
~~~

### 7.1. Arrange — chuẩn bị

- Xác định đối tượng đang kiểm thử.
- Chọn collaborator cần quan sát hoặc thay thế.
- Tạo spy/mock đúng ranh giới.
- Chuẩn bị dữ liệu và tiền điều kiện.
- Cấu hình response hoặc expectation.
- Bảo đảm không gọi dịch vụ thật ngoài ý muốn.

### 7.2. Act — thực hiện

Gọi hành động công khai của đối tượng đang kiểm thử, ví dụ placeOrder hoặc pay. Tránh gọi trực tiếp phương thức nội bộ chỉ để kích hoạt expectation nếu mục tiêu là kiểm tra hành vi của thành phần qua giao diện công khai.

### 7.3. Assert — kiểm tra trạng thái

Xác minh kết quả nghiệp vụ chính:
- Đơn được tạo hay bị từ chối.
- Trạng thái cuối đúng.
- Response phù hợp.
- Dữ liệu đã lưu đúng.

### 7.4. Verify — kiểm tra tương tác

Kiểm tra:
- Collaborator đúng được gọi.
- Phương thức đúng được gọi.
- Tham số quan trọng đúng.
- Số lần gọi đúng.
- Thứ tự nếu cần.
- Không có tương tác bị cấm.

Tùy framework, verify có thể nằm trong bước assert hoặc được thực hiện tự động khi test kết thúc.

### 7.5. Cleanup — dọn dẹp

- Reset spy/mock nếu được tái sử dụng.
- Thu hồi dữ liệu và session.
- Dọn resource sandbox.
- Chờ hoặc dừng callback/background work.
- Giữ lại bằng chứng cần thiết.

Không dùng lại mock có lịch sử hoặc expectation từ test trước nếu framework không tự reset đúng cách.

## 8. Ví dụ: xác minh gửi thông báo sau khi tạo đơn

### 8.1. Hợp đồng cần kiểm tra

Giả định yêu cầu đã được xác nhận:

- Đơn hợp lệ được lưu thành công.
- Sau khi lưu, hệ thống phát một thông báo OrderCreated.
- Thông báo có order ID và customer ID chính xác.
- Nếu lưu đơn thất bại, không phát OrderCreated.

### 8.2. Test thành công với mock

~~~text
repository = FakeOrderRepository()
publisher = Mock()

publisher.expect(
    method = "publish",
    times = 1,
    arguments_match = event.type == "OrderCreated"
                     and event.order_id == expected_order_id
                     and event.customer_id == expected_customer_id
)

service = OrderService(repository, publisher)

result = service.place_order(valid_request)

assert result.status == "CREATED"
assert repository.contains(result.order_id)
publisher.verify_expectations()
~~~

Test này xác minh trạng thái đơn và tương tác phát sự kiện. Mock thay publisher để không gửi message ra broker thật.

### 8.3. Test lưu đơn thất bại

~~~text
repository = StubOrderRepository(save_raises = StorageUnavailable)
publisher = Mock()
publisher.expect_never("publish")

result = OrderService(repository, publisher).place_order(valid_request)

assert result.status == "ERROR"
publisher.verify_expectations()
~~~

Kỳ vọng không phát sự kiện bảo đảm hệ thống không thông báo đơn đã tạo khi thao tác lưu thất bại.

### 8.4. Dùng spy khi muốn quan sát publisher an toàn

Nếu có một publisher test hoặc in-memory publisher thực hiện ghi sự kiện vào bộ nhớ, có thể bọc nó bằng spy:

~~~text
event_sink_spy = Spy.wrap(in_memory_event_sink)

service = OrderService(repository, event_sink_spy)
result = service.place_order(valid_request)

assert result.status == "CREATED"
assert event_sink_spy.call_count("publish") == 1
assert event_sink_spy.calls[0].event.type == "OrderCreated"
~~~

Ở đây spy quan sát một collaborator an toàn. Không nên bọc publisher production đang kết nối broker thật trong test nếu không muốn tạo message thật.

## 9. Kiểm tra tham số một cách bền vững

### 9.1. So sánh chính xác khi mọi trường đều có ý nghĩa

Nếu hợp đồng yêu cầu toàn bộ payload cố định, so sánh chính xác có thể phù hợp.

Ví dụ:
- event type.
- order ID.
- customer ID.
- currency.
- amount.

### 9.2. Dùng matcher cho dữ liệu biến đổi

Một số giá trị được tạo lúc chạy:
- Timestamp.
- UUID.
- Trace ID.
- Nonce.
- Metadata chẩn đoán.

Không nên hard-code giá trị ngẫu nhiên. Dùng matcher hoặc kiểm tra thuộc tính:
- Timestamp nằm trong khoảng hợp lý.
- ID không rỗng và có định dạng hợp lệ.
- Amount và currency đúng.
- Event có correlation ID trùng test run.

### 9.3. Kiểm tra ngữ nghĩa thay vì biểu diễn nội bộ

Nếu payload có thể được serialize thành JSON theo thứ tự key khác nhau, không nên so sánh chuỗi JSON nguyên văn khi thứ tự key không có ý nghĩa.

Nên parse và kiểm tra các trường thuộc hợp đồng. Tương tự, không nên so sánh toàn bộ object nội bộ nếu chỉ một số trường được truyền ra ngoài.

### 9.4. Tránh matcher quá rộng

Matcher kiểu “bất kỳ đối tượng nào” có thể làm test không phát hiện lỗi dữ liệu. Cần kiểm tra tối thiểu những trường quyết định hành vi và rủi ro.

Ví dụ, với lệnh thanh toán, kiểm tra amount và currency là quan trọng. Chỉ kiểm tra charge được gọi có thể bỏ sót việc gửi sai số tiền.

## 10. Cardinality và tương tác lặp

### 10.1. Exactly once

Dùng khi hợp đồng yêu cầu một hành động logic duy nhất.

Ví dụ:
- Một yêu cầu tạo đơn hợp lệ phát một sự kiện OrderCreated.
- Một yêu cầu hoàn tiền được chấp nhận tạo một lệnh hoàn theo ID nghiệp vụ.

Cần phân biệt “một lần gọi method” với “một side effect được ghi nhận đúng một lần”. Nếu hệ thống có retry, một method có thể được gọi nhiều lần nhưng idempotency bảo đảm chỉ một side effect logic.

### 10.2. Never

Dùng khi hành động không được phép xảy ra:

- Không gọi payment gateway khi giỏ hàng không hợp lệ.
- Không gửi email xác nhận khi đơn chưa được tạo.
- Không gọi service dữ liệu khi quyền truy cập bị từ chối trước đó.

Không nên đặt expectation never cho mọi collaborator không liên quan. Chỉ kiểm tra những tương tác có ý nghĩa về nghiệp vụ, bảo mật, chi phí hoặc side effect.

### 10.3. At least once và retry

Với hệ thống message delivery hoặc retry, hợp đồng có thể là ít nhất một lần. Khi đó, kiểm tra exactly once ở lớp publish có thể sai nếu retry được thiết kế.

Thay vào đó, có thể kiểm tra:
- Có ít nhất một lần gửi thành công.
- Các lần gửi dùng cùng idempotency/correlation identity theo hợp đồng.
- Consumer chỉ tạo một side effect nghiệp vụ.
- Retry dừng theo giới hạn.
- Trạng thái cuối hội tụ đúng.

### 10.4. Tránh kiểm tra số lần gọi do chi tiết cài đặt

Một implementation có thể gọi hai helper nội bộ nhưng chỉ tạo một tương tác bên ngoài. Nếu helper không thuộc hợp đồng, không nên khóa test vào số lần gọi của chúng.

Nên đặt kỳ vọng tại ranh giới có ý nghĩa: gateway, repository, event publisher hoặc collaborator công khai.

## 11. Xác minh thứ tự và chuỗi tương tác

### 11.1. Khi thứ tự có ý nghĩa

Thứ tự cần kiểm tra khi nó ảnh hưởng đến tính đúng:

- Kiểm tra quyền trước khi đọc dữ liệu được bảo vệ.
- Lưu dữ liệu trước khi phát event theo hợp đồng.
- Xác nhận tồn kho trước khi chấp nhận đơn.
- Xác minh chữ ký trước khi xử lý callback.
- Hoàn tất giao dịch trước khi gửi thông báo thành công.

Ví dụ luồng thanh toán:

~~~text
validate_order()
    -> reserve_inventory()
    -> request_payment()
    -> confirm_order()
    -> publish_order_created()
~~~

Thứ tự thật phải dựa trên thiết kế và hợp đồng. Một hệ thống dùng transactional outbox có thể lưu đơn và event trong cùng transaction rồi publisher chuyển event sau commit; không nhất thiết gọi broker ngay trong cùng call stack.

### 11.2. Khi không nên kiểm tra thứ tự

Nếu hai tương tác độc lập có thể xảy ra theo bất kỳ thứ tự nào, assertion thứ tự sẽ làm test brittle.

Ví dụ gửi hai metric độc lập hoặc đọc hai cấu hình không có quan hệ nhân quả. Nếu kết quả nghiệp vụ không phụ thuộc thứ tự, hãy xác minh cả hai tương tác đã xảy ra thay vì ép thứ tự.

### 11.3. Kiểm tra chuỗi có thể đọc được

Một test cần kiểm tra thứ tự nên mô tả chuỗi ở mức hợp đồng, không kiểm tra mọi lời gọi nội bộ. Có thể ghi nhận danh sách sự kiện hoặc call log rồi so sánh các mốc quan trọng.

## 12. Spy và mock trong xử lý bất đồng bộ

Tương tác bất đồng bộ xuất hiện khi thành phần gửi message, đăng ký callback, tạo background job hoặc chờ dịch vụ ngoài.

### 12.1. Không xác minh quá sớm

Nếu lời gọi được xử lý trong background, assertion ngay sau khi gọi hành động có thể chạy trước khi tương tác xảy ra.

Cần:
- Chờ điều kiện hoàn tất có giới hạn.
- Await future/promise nếu API cung cấp.
- Drain test queue hoặc chạy worker test có kiểm soát.
- Dùng synchronization point thay vì sleep cố định.
- Đặt timeout rõ để tránh test treo.

### 12.2. Xác minh callback

Ví dụ:
- Đăng ký callback thành công.
- Callback nhận đúng transaction ID.
- Callback chỉ được xử lý một lần theo chính sách idempotency.
- Lỗi callback được ghi nhận và retry đúng quy tắc.

Spy có thể ghi nhận callback được gọi. Mock có thể mô phỏng callback thành công, thất bại hoặc đến trễ. Cần kiểm tra cả trạng thái nghiệp vụ sau callback.

### 12.3. Kiểm soát thời gian và retry

Mock clock hoặc scheduler test có thể giúp kiểm tra retry mà không chờ thời gian thực. Cần xác minh:
- Số lần retry.
- Khoảng chờ theo chính sách.
- Dừng khi thành công.
- Không retry lỗi không thể khắc phục nếu hợp đồng quy định.
- Không tạo side effect trùng.

Không nên dùng sleep dài hoặc phụ thuộc lịch chạy thật vì test dễ chậm và flaky.

## 13. Spy/mock cho luồng lỗi và bảo mật

### 13.1. Lỗi từ phụ thuộc

Mock có thể mô phỏng:
- Timeout.
- Connection refused.
- Rate limit.
- Response không hợp lệ.
- Lỗi xác thực.
- Exception.
- Dịch vụ tạm thời không sẵn sàng.

Test cần xác minh thành phần:
- Trả lỗi phù hợp.
- Không để lộ dữ liệu nhạy cảm.
- Retry hoặc không retry theo chính sách.
- Không tạo side effect sai.
- Giữ trạng thái nhất quán.
- Ghi nhận telemetry cần thiết.

### 13.2. Kiểm tra không gọi khi chưa đủ quyền

Một ví dụ bảo mật:

~~~text
data_service_mock.expect_never("read_sensitive_record")

result = controller.get_record(
    user = user_without_permission,
    record_id = protected_record_id
)

assert result.status == "FORBIDDEN"
data_service_mock.verify_expectations()
~~~

Kỳ vọng không gọi data service phù hợp nếu kiến trúc yêu cầu kiểm tra quyền trước khi truy cập dữ liệu. Nếu thiết kế cho phép service tự thực hiện authorization, test cần xác minh đúng ranh giới đó thay vì áp đặt một kiến trúc giả định.

### 13.3. Không thay kiểm thử bảo mật thật bằng mock

Mock có thể xác minh thành phần truyền identity hoặc gọi authorization collaborator, nhưng không chứng minh:
- Cấu hình quyền trên hệ thống thật đúng.
- Token được xác thực đúng.
- Không có đường truy cập khác.
- Dữ liệu được bảo vệ ở tầng lưu trữ.
- Tích hợp identity provider hoạt động đúng.

Cần kết hợp unit/component test với integration và security testing phù hợp.

## 14. Chọn spy, mock hay cách kiểm tra khác?

| Câu hỏi kiểm thử | Cách tiếp cận có thể phù hợp | Lý do |
| --- | --- | --- |
| Hàm trả đúng giá trị với đầu vào đã biết? | State assertion, không cần double nếu không có phụ thuộc | Kết quả là bằng chứng trực tiếp |
| Collaborator đã được gọi với tham số nào? | Spy | Quan sát lịch sử lời gọi |
| Phụ thuộc ngoài cần trả response thành công/thất bại có kiểm soát? | Mock hoặc stub | Cô lập và mô phỏng hành vi |
| Một sự kiện được phát đúng một lần? | Mock hoặc spy ở event publisher | Xác minh cardinality và payload |
| Cần kiểm tra logic với triển khai đơn giản trong bộ nhớ? | Fake | Có hành vi đủ thực tế mà không cần hệ thống ngoài |
| Cần xác nhận API thật và client tương thích? | Contract/integration test | Mock không chứng minh tích hợp thật |
| Cần xác nhận luồng người dùng qua nhiều dịch vụ? | System/end-to-end test | Cần bằng chứng trên hệ thống tích hợp |

Một chiến lược cân bằng thường dùng:
- Test đơn vị tập trung logic bằng state assertions và stub/fake.
- Test tương tác ở ranh giới bằng mock/spy khi có hợp đồng cần xác minh.
- Test tích hợp kiểm tra tương thích với dịch vụ thật hoặc môi trường đại diện.
- Test end-to-end xác nhận một số hành trình quan trọng.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Mock mọi collaborator | Test gắn chặt với cấu trúc nội bộ và ít xác nhận hành vi thật | Chỉ thay phụ thuộc cần kiểm soát |
| Verify mọi lời gọi helper | Refactor nhỏ làm test fail dù hành vi không đổi | Xác minh hợp đồng ở ranh giới có ý nghĩa |
| Spy một dịch vụ production có side effect | Gửi email, thu tiền hoặc ghi dữ liệu ngoài ý muốn | Dùng sandbox/fake hoặc mock ở ranh giới ngoài |
| Chỉ kiểm tra method được gọi | Bỏ sót tham số sai hoặc số lần sai | Kiểm tra dữ liệu và cardinality quan trọng |
| Matcher quá rộng | Test vẫn Pass khi truyền sai dữ liệu | Kiểm tra trường quyết định hành vi |
| Expectation không có căn cứ | Khóa test theo giả định của người viết | Dựa vào yêu cầu và hợp đồng |
| Mock response không thực tế | Test Pass nhưng tích hợp thật thất bại | Đồng bộ mock với contract và có contract test |
| Kiểm tra thứ tự không cần thiết | Test brittle, cản trở refactor | Chỉ xác minh thứ tự có ý nghĩa nhân quả |
| Quên verify expectation | Tương tác mong đợi có thể không được kiểm tra | Dùng verify tự động hoặc assertion rõ |
| Dùng chung mock giữa nhiều test | Lịch sử và expectation rò rỉ | Tạo mới hoặc reset rõ ràng cho từng test |
| Không xử lý async | Assertion chạy trước khi tương tác hoàn tất | Await hoặc chờ điều kiện có timeout |
| Retry cho đến khi Pass | Che giấu lỗi không ổn định | Ghi từng lần chạy và điều tra nguyên nhân |
| Nhầm số lần gọi với số side effect | Kết luận sai trong hệ thống retry | Kiểm tra cả tương tác lẫn trạng thái nghiệp vụ cuối |

## 16. Bài thực hành: kiểm chứng tương tác khi hủy đơn

### Bối cảnh

Một hệ thống cho phép khách hủy đơn trước khi đơn được bàn giao cho đơn vị vận chuyển. Khi hủy thành công:

- OrderService cập nhật trạng thái đơn thành CANCELLED.
- InventoryService giải phóng số lượng đã giữ.
- NotificationPublisher phát sự kiện OrderCancelled.
- Nếu đơn đã được giao, yêu cầu hủy trực tiếp bị từ chối.
- Nếu cập nhật trạng thái thất bại, không được phát sự kiện hủy thành công.

### Nhiệm vụ

1. Xác định các tương tác thuộc hợp đồng cần kiểm chứng.
2. Chọn mock hay spy cho InventoryService và NotificationPublisher; giải thích.
3. Viết test case hủy thành công, kiểm tra số lần gọi và dữ liệu truyền.
4. Viết test case từ chối hủy đơn đã giao, xác minh các tương tác không được xảy ra.
5. Viết test case khi lưu trạng thái CANCELLED thất bại.
6. Nêu những assertion trạng thái cần có ngoài interaction verification.
7. Chỉ ra assertion nào sẽ làm test brittle nếu kiểm tra quá sâu implementation.

### Gợi ý phân tích

**1. Hợp đồng tương tác**

- Khi hủy hợp lệ, giải phóng đúng các dòng hàng và số lượng.
- Phát một sự kiện OrderCancelled sau khi trạng thái hủy được xác nhận.
- Không giải phóng hàng hoặc phát event nếu đơn không đủ điều kiện.
- Không phát event thành công nếu cập nhật trạng thái thất bại.

**2. Chọn test double**

- Mock InventoryService nếu muốn mô phỏng phản hồi giải phóng hàng và xác minh lệnh gửi.
- Mock NotificationPublisher để tránh publish ra broker thật và kiểm tra payload.
- Spy phù hợp nếu dùng một in-memory collaborator an toàn và muốn quan sát lời gọi thực tế.

**3. Hủy thành công**

- Arrange: đơn ở trạng thái PROCESSING nhưng chưa bàn giao; repository hoạt động; inventory và publisher được thay bằng mock.
- Act: gọi cancel_order(order_id).
- Assert: kết quả thành công; đơn thành CANCELLED.
- Verify: giải phóng đúng SKU/số lượng; publisher nhận đúng order ID và customer ID đúng một lần.

**4. Đơn đã giao**

- Arrange: đơn DELIVERED.
- Act: yêu cầu hủy.
- Assert: kết quả bị từ chối; trạng thái vẫn DELIVERED.
- Verify: không gọi giải phóng hàng và không phát OrderCancelled.
- Nếu nghiệp vụ có quy trình trả hàng riêng, test này không nên giả định rằng hệ thống không có bất kỳ hành động nào khác; chỉ xác minh các tương tác thuộc hợp đồng hủy trực tiếp.

**5. Cập nhật trạng thái thất bại**

- Repository trả lỗi.
- Kết quả thể hiện lỗi phù hợp.
- Đơn không được báo là CANCELLED.
- Không phát event OrderCancelled.
- Cách xử lý reservation phụ thuộc thiết kế transaction/saga; expected result cần theo hợp đồng bù trừ đã xác nhận.

**6. State assertions**

Kiểm tra trạng thái đơn, số lượng tồn kho/reservation và kết quả nghiệp vụ. Interaction assertion không thay thế việc kiểm tra trạng thái cuối.

**7. Assertion brittle**

Không nên kiểm tra thứ tự gọi từng helper nội bộ như formatMessage, buildPayload, normalizeSku nếu chúng không phải hợp đồng. Nên tập trung vào tương tác với InventoryService và NotificationPublisher cùng dữ liệu có ý nghĩa.

## 17. Tự kiểm tra kiến thức

**Câu 1.** Spy chủ yếu dùng để làm gì?

**Đáp án:** Ghi nhận tương tác với đối tượng hoặc hàm để có thể kiểm tra phương thức, tham số, số lần và thứ tự lời gọi sau khi thực thi.

**Câu 2.** Mock khác spy ở điểm nào?

**Đáp án:** Mock thường được cấu hình để thay thế hành vi phụ thuộc và đặt kỳ vọng tương tác; spy thường tập trung quan sát lời gọi, có thể chuyển tiếp tới đối tượng thật tùy framework.

**Câu 3.** State verification khác interaction verification thế nào?

**Đáp án:** State verification kiểm tra trạng thái/kết quả sau hành động; interaction verification kiểm tra cách thành phần giao tiếp với collaborator.

**Câu 4.** Khi nào nên xác minh một phương thức không được gọi?

**Đáp án:** Khi việc không gọi là một phần của hợp đồng hoặc cần ngăn side effect, truy cập dữ liệu trái quyền hay chi phí không mong muốn.

**Câu 5.** Có nên kiểm tra thứ tự mọi lời gọi nội bộ không?

**Đáp án:** Không. Chỉ kiểm tra thứ tự có ý nghĩa nghiệp vụ hoặc quan hệ nhân quả. Thứ tự nội bộ không liên quan làm test brittle.

**Câu 6.** Spy có thể gửi email thật không?

**Đáp án:** Có thể, nếu spy chuyển tiếp tới implementation thật. Cần dùng sandbox hoặc đối tượng an toàn và hiểu chế độ call-through của framework.

**Câu 7.** Mock gateway trả thành công có chứng minh gateway thật hoạt động không?

**Đáp án:** Không. Nó chỉ kiểm tra logic thành phần theo hành vi mock. Cần contract/integration test để xác minh tích hợp thật.

**Câu 8.** Khi xử lý bất đồng bộ, vì sao cần await hoặc synchronization point?

**Đáp án:** Để bảo đảm tương tác đã hoàn tất trước khi verify; nếu kiểm tra quá sớm, test có thể báo sai hoặc flaky.

## 18. Tổng kết

Spy và mock là hai cách kiểm tra tương tác giữa thành phần đang xét và các phụ thuộc:

- **Spy** ghi nhận lời gọi, tham số, số lần và thứ tự; tùy framework có thể chuyển tiếp tới đối tượng thật hoặc thay thế một phần hành vi.
- **Mock** thường thay thế phụ thuộc bằng hành vi được cấu hình và cho phép xác minh những kỳ vọng tương tác.
- State verification xác nhận kết quả/trạng thái; interaction verification xác nhận hợp đồng giao tiếp. Hai cách bổ sung cho nhau.
- Cần kiểm tra đúng collaborator, phương thức, tham số, cardinality và thứ tự khi các yếu tố đó có ý nghĩa.
- Mock/spy phải dựa trên yêu cầu hoặc contract; mock không chứng minh dịch vụ thật hoạt động.
- Cẩn trọng với spy call-through vì nó có thể tạo side effect thật.
- Với retry và bất đồng bộ, cần phân biệt số lần gọi, số lần giao message và số side effect nghiệp vụ.
- Không mock hoặc verify quá sâu chi tiết nội bộ; ưu tiên ranh giới có ý nghĩa để test bền vững khi refactor.
- Luôn kết hợp interaction verification với state assertions và kiểm thử tích hợp phù hợp.

**Nguyên tắc thực hành:** trước khi thêm spy hoặc mock, hãy nêu rõ tương tác nào thuộc hợp đồng và vì sao cần kiểm tra nó. Nếu một assertion không bảo vệ hành vi có ý nghĩa với người dùng, nghiệp vụ hoặc ranh giới hệ thống, hãy cân nhắc bỏ nó để test tập trung và dễ bảo trì hơn.
