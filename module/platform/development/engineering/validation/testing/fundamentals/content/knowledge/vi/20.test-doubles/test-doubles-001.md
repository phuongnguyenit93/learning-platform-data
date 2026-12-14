# Test double là gì và vì sao đôi khi cần thay phụ thuộc thật

Một dịch vụ đặt vé có chức năng xác nhận thanh toán. Khi khách nhấn nút mua vé, ứng dụng gọi payment provider, ghi giao dịch, cập nhật booking và gửi email xác nhận. Nếu mỗi unit test đều gọi payment provider thật, test có thể mất nhiều giây, cần credential và mạng, tạo giao dịch ngoài ý muốn hoặc thất bại vì nhà cung cấp đang bảo trì. Nếu mỗi test đều gửi email thật, hộp thư thử nghiệm nhanh chóng đầy và người nhận có thể bị làm phiền.

Trong unit test, nhóm có thể thay payment provider bằng một đối tượng giả lập: đối tượng này trả về kết quả thanh toán thành công, từ chối hoặc timeout theo kịch bản đã định. Nhóm cũng có thể thay email gateway bằng một đối tượng ghi lại nội dung email thay vì gửi đi. Các đối tượng thay thế này được gọi chung là **test doubles**.

Test double giúp kiểm tra logic của thành phần đang được thử trong điều kiện nhanh, có thể kiểm soát và dễ tái lập. Tuy vậy, nó chỉ mô phỏng hoặc ghi nhận một phần hành vi của phụ thuộc. Nếu mock sai contract hoặc giả lập quá nhiều chi tiết nội bộ, test có thể pass trong khi tích hợp thật vẫn lỗi.

Bài học thuộc chương **Thành phần thay thế** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Nội dung giải thích test double là gì, vì sao đôi khi cần thay phụ thuộc thật, phân biệt dummy, stub, fake, spy và mock, cách thiết kế điểm thay thế, cách dùng trong unit test và giới hạn cần lưu ý khi đánh giá chất lượng.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích test double và mục đích thay một phụ thuộc thật trong kiểm thử.
2. Nhận diện các lý do nên dùng test double: tốc độ, cô lập, khả năng điều khiển và tránh tác động bên ngoài.
3. Phân biệt dummy, stub, fake, spy và mock theo vai trò.
4. Chọn loại test double phù hợp với mục tiêu kiểm thử.
5. Thiết kế test seam và dependency injection để thay phụ thuộc có kiểm soát.
6. Viết unit test minh họa với stub, fake, spy và mock.
7. Tránh các anti-pattern như over-mocking, mock quá sâu và kiểm tra chi tiết triển khai không ổn định.
8. Nhận diện khi nào cần kiểm thử với phụ thuộc thật bằng integration test hoặc contract test.
9. Đánh giá độ tin cậy của test double và quản lý sự khác biệt giữa mô hình giả lập với hệ thống thật.

## 2. Test double là gì?

**Test double** là một đối tượng hoặc thành phần thay thế được dùng trong kiểm thử để đứng vào vị trí của một phụ thuộc mà thành phần đang thử thường tương tác. Nó có thể cung cấp dữ liệu, trả kết quả đã định, ghi nhận lời gọi hoặc mô phỏng một phần hành vi của phụ thuộc.

Tên gọi lấy cảm hứng từ diễn viên đóng thế: test double đóng vai phụ thuộc trong bối cảnh kiểm thử. Nó không nhất thiết phải là một bản sao đầy đủ của thành phần thật.

Ví dụ, thành phần OrderService phụ thuộc vào:

- PaymentGateway để thu tiền.
- OrderRepository để lưu đơn hàng.
- EmailSender để gửi xác nhận.
- Clock để lấy thời gian hiện tại.

Trong unit test, có thể thay các phụ thuộc này bằng những đối tượng kiểm thử:

~~~text
                 Unit test
                     |
                     v
              OrderService
               /    |    \
              /     |     \
             v      v      v
       Payment    Order   Email
       double     fake    spy
~~~

Test tập trung kiểm tra logic của OrderService. Các đối tượng thay thế cung cấp điều kiện và bằng chứng cần thiết mà không phải gọi toàn bộ hệ thống bên ngoài.

### 2.1. Test double không phải lúc nào cũng là mock

Trong giao tiếp hằng ngày, nhiều người gọi tất cả đối tượng thay thế là mock. Trong cách phân loại phổ biến của kỹ thuật kiểm thử, mock chỉ là một loại test double. Dummy, stub, fake và spy cũng là các dạng khác, với mục tiêu khác nhau.

Phân biệt đúng giúp test dễ đọc hơn:

- Dummy chỉ được truyền vào để lấp chỗ trống, thường không được sử dụng.
- Stub cung cấp câu trả lời đã định trước.
- Fake có triển khai đơn giản nhưng hoạt động được trong phạm vi kiểm thử.
- Spy ghi lại cách đối tượng được sử dụng để có thể kiểm tra sau đó.
- Mock cho phép thiết lập kỳ vọng về tương tác và xác minh những kỳ vọng đó.

Một framework có thể dùng từ mock cho nhiều chức năng khác nhau. Khi thiết kế test, hãy mô tả vai trò thực tế của đối tượng thay thế thay vì phụ thuộc vào tên API của framework.

### 2.2. Phụ thuộc thật là gì?

Phụ thuộc thật là thành phần mà ứng dụng sẽ sử dụng trong môi trường thực tế hoặc trong một cấp kiểm thử cao hơn:

- Database thật.
- Payment provider hoặc adapter kết nối provider.
- SMTP/email service.
- Message broker.
- HTTP API của dịch vụ khác.
- File system hoặc object storage.
- Clock hệ thống.
- Dịch vụ định danh hoặc xác thực.

Không phải mọi phụ thuộc đều cần thay. Một unit test có thể dùng object thuần trong bộ nhớ, trong khi integration test dùng database thật trong container. Lựa chọn phụ thuộc vào câu hỏi cần trả lời.

## 3. Vì sao đôi khi cần thay phụ thuộc thật?

Test double có ích khi phụ thuộc thật làm cho phép kiểm thử chậm, khó điều khiển, không ổn định, tốn kém hoặc gây tác động không mong muốn.

### 3.1. Tăng tốc độ phản hồi

Gọi dịch vụ ngoài qua mạng có thể mất hàng chục hoặc hàng trăm mili giây, thậm chí lâu hơn khi có retry. Một unit test có hàng trăm trường hợp sẽ trở nên chậm nếu mỗi trường hợp đều gọi service thật.

Stub hoặc fake trong bộ nhớ thường phản hồi nhanh hơn nhiều. Nhóm có thể chạy unit test thường xuyên trong quá trình phát triển và nhận phản hồi sớm.

Tuy nhiên, tốc độ không phải lý do duy nhất. Nếu test cần xác minh database transaction hoặc HTTP contract, thay database/API bằng fake có thể làm mất chính điều cần kiểm tra.

### 3.2. Cô lập logic đang được thử

Giả sử OrderService tính tổng tiền, áp dụng giảm giá và quyết định có cho phép xác nhận đơn hay không. Nếu test gọi đồng thời payment gateway, database, email và inventory thật, khi test fail sẽ khó biết lỗi nằm ở logic tính giá hay ở một phụ thuộc.

Thay các phụ thuộc cho phép cô lập câu hỏi:

- OrderService có tính đúng tổng tiền không?
- Khi payment bị từ chối, order có giữ trạng thái phù hợp không?
- Email có được yêu cầu gửi sau khi đơn xác nhận không?

Các câu hỏi về kết nối thật, transaction và contract cần được kiểm tra riêng ở cấp tích hợp.

### 3.3. Điều khiển tình huống khó hoặc hiếm xảy ra

Một số tình huống khó tạo ra một cách tự nhiên:

- Payment provider trả về timeout.
- Database tạm thời mất kết nối.
- Email gateway trả lỗi 503.
- Message broker giao lại cùng message.
- Clock tiến đến đúng thời điểm hết hạn.
- Dịch vụ phụ thuộc trả dữ liệu thiếu trường.

Stub có thể trả các kết quả này theo kịch bản. Nhờ đó, test có thể kiểm tra cách thành phần xử lý failure mà không phải làm dịch vụ thật gặp sự cố.

### 3.4. Tránh tác động bên ngoài

Phụ thuộc thật có thể:

- Thu tiền thật hoặc tạo giao dịch có giá trị.
- Gửi email, SMS hoặc push notification.
- Tạo dữ liệu trong hệ thống của đối tác.
- Làm thay đổi quota hoặc giới hạn sử dụng.
- Gây tải không cần thiết cho dịch vụ dùng chung.
- Tiết lộ dữ liệu nếu môi trường hoặc credential cấu hình sai.

Test double giúp kiểm soát side effect. Ví dụ, EmailSender spy ghi lại email cần gửi để test xác minh recipient và nội dung mà không gửi thư thật.

### 3.5. Giảm phụ thuộc vào mạng và trạng thái môi trường

Test gọi dịch vụ ngoài có thể fail do DNS, TLS, mạng, rate limit, credential hết hạn hoặc downtime. Những lỗi này không nhất thiết liên quan đến logic đang được kiểm thử.

Thay phụ thuộc giúp unit test có kết quả ổn định hơn. Tuy nhiên, cần có kiểm thử khác để xác minh kết nối, xác thực và contract với dịch vụ thật.

### 3.6. Kiểm tra nhánh lỗi và biên

Một payment gateway thật có thể không dễ trả về mọi mã từ chối, timeout hoặc trạng thái bất thường theo yêu cầu của test. Stub cho phép mô phỏng từng response để xác minh xử lý lỗi có kiểm soát.

Không nên giả lập những response không thể xảy ra theo contract mà không có lý do. Nếu test dùng một response giả định sai, nó có thể buộc code xử lý một tình huống không tồn tại và làm tăng độ phức tạp.

## 4. Năm dạng test double phổ biến

### 4.1. Dummy

**Dummy** là đối tượng được truyền vào để đáp ứng chữ ký hàm hoặc constructor nhưng không được sử dụng trong phép thử. Nó thường chỉ tồn tại để lấp một tham số.

Ví dụ, một lớp báo cáo nhận cả Logger và Clock, nhưng test đang kiểm tra phần định dạng tên báo cáo và không cần logger:

~~~python
class NoOpLogger:
    def info(self, message):
        pass

    def error(self, message):
        pass

def test_report_title():
    report = ReportBuilder(
        logger=NoOpLogger(),
        clock=FixedClock("2026-12-14T10:00:00Z"),
    )

    assert report.title_for("sales") == "Sales report"
~~~

NoOpLogger là dummy nếu test không quan sát hoặc dựa vào lời gọi logger. Nếu test cần xác minh log được ghi, đối tượng này không còn đủ chức năng.

**Dấu hiệu nhận biết:** đối tượng được truyền vào nhưng không ảnh hưởng đến kết quả và không được kiểm tra.

### 4.2. Stub

**Stub** cung cấp câu trả lời được định trước cho lời gọi của thành phần đang thử. Nó giúp kiểm soát đầu vào gián tiếp.

Ví dụ:

~~~python
class ApprovedPaymentStub:
    def charge(self, amount, currency, idempotency_key):
        return {
            "status": "approved",
            "transaction_id": "txn-test-001",
            "amount": amount,
            "currency": currency,
        }

def test_order_is_confirmed_after_approved_payment():
    payment = ApprovedPaymentStub()
    service = OrderService(payment_gateway=payment)

    result = service.checkout(
        order=sample_order(),
        idempotency_key="order-test-001",
    )

    assert result.status == "CONFIRMED"
~~~

Stub này luôn trả kết quả approved. Nó phù hợp với test luồng thanh toán thành công. Để kiểm tra nhánh từ chối hoặc timeout, tạo stub có response tương ứng hoặc cấu hình response theo test.

Stub thường trả lời câu hỏi: “Nếu phụ thuộc trả về kết quả X, thành phần đang thử sẽ xử lý thế nào?”

### 4.3. Fake

**Fake** là một triển khai đơn giản nhưng có hoạt động thực trong phạm vi kiểm thử. Nó thường thay một thành phần phức tạp bằng phiên bản nhẹ hơn.

Ví dụ, repository thật lưu vào database; fake repository lưu trong dictionary:

~~~python
class InMemoryOrderRepository:
    def __init__(self):
        self.orders = {}

    def save(self, order):
        self.orders[order.id] = order

    def get(self, order_id):
        return self.orders.get(order_id)

    def all(self):
        return list(self.orders.values())

def test_order_service_persists_confirmed_order():
    repository = InMemoryOrderRepository()
    payment = ApprovedPaymentStub()
    service = OrderService(
        repository=repository,
        payment_gateway=payment,
    )

    order = sample_order()
    service.checkout(order, idempotency_key="test-order-01")

    saved = repository.get(order.id)
    assert saved.status == "CONFIRMED"
~~~

Fake repository có thể thực hiện save/get thật trong bộ nhớ. Nó giúp kiểm tra logic sử dụng repository mà không cần database. Nhưng nó không chứng minh transaction, index, SQL, constraint, locking hoặc hành vi database thật đúng.

Fake cần đơn giản, có giới hạn rõ và đủ giống contract mà thành phần đang thử sử dụng. Nếu fake trở nên phức tạp gần như một database mới, chi phí duy trì có thể lớn hơn lợi ích.

### 4.4. Spy

**Spy** ghi lại những lời gọi hoặc dữ liệu được truyền vào để test có thể kiểm tra sau khi hành động diễn ra. Spy có thể thực hiện hành vi thật hoặc ghi nhận tương tác rồi trả kết quả đơn giản.

Ví dụ, email spy không gửi email mà lưu lại các thông điệp:

~~~python
class EmailSpy:
    def __init__(self):
        self.sent_messages = []

    def send(self, recipient, subject, body):
        self.sent_messages.append({
            "recipient": recipient,
            "subject": subject,
            "body": body,
        })

def test_confirmation_email_is_requested_after_checkout():
    email = EmailSpy()
    service = OrderService(
        payment_gateway=ApprovedPaymentStub(),
        email_sender=email,
    )

    order = sample_order(customer_email="buyer@example.test")
    service.checkout(order, idempotency_key="test-order-02")

    assert len(email.sent_messages) == 1
    assert email.sent_messages[0]["recipient"] == "buyer@example.test"
~~~

Spy cho biết lời gọi nào đã xảy ra và với tham số nào. Trong ví dụ, test xác minh hệ thống yêu cầu gửi một email đến đúng địa chỉ.

Spy không tự chứng minh email đã được gửi, được provider chấp nhận hoặc đến hộp thư người nhận. Những hành vi đó cần integration test hoặc kiểm tra ở môi trường email sandbox.

### 4.5. Mock

**Mock** là đối tượng thay thế có kỳ vọng tương tác được thiết lập trước. Test xác minh các lời gọi có xảy ra đúng số lần, đúng thứ tự hoặc với tham số phù hợp theo mục tiêu.

Ví dụ với unittest.mock:

~~~python
from unittest.mock import Mock

def test_payment_gateway_receives_expected_amount():
    payment = Mock()
    payment.charge.return_value = {
        "status": "approved",
        "transaction_id": "txn-test-002",
    }
    service = OrderService(payment_gateway=payment)
    order = sample_order(total=250_000)

    service.checkout(order, idempotency_key="test-order-03")

    payment.charge.assert_called_once_with(
        amount=250_000,
        currency="VND",
        idempotency_key="test-order-03",
    )
~~~

Mock vừa cung cấp response đã định vừa cho phép xác minh tương tác. Trong ví dụ, test quan tâm OrderService gửi đúng số tiền, tiền tệ và idempotency key sang gateway.

Không nên xác minh mọi lời gọi nội bộ. Chỉ kiểm tra tương tác có ý nghĩa đối với hành vi hoặc contract mà test đang bảo vệ.

## 5. So sánh dummy, stub, fake, spy và mock

| Loại | Vai trò chính | Có cung cấp kết quả? | Có ghi nhận tương tác? | Ví dụ |
|---|---|---:|---:|---|
| Dummy | Lấp tham số không dùng | Không cần | Không | No-op logger |
| Stub | Trả kết quả định trước | Có | Không nhất thiết | Payment luôn approved |
| Fake | Triển khai đơn giản có hoạt động | Có | Có thể | In-memory repository |
| Spy | Ghi nhận tương tác | Có thể | Có | Email sender ghi danh sách message |
| Mock | Kiểm tra kỳ vọng tương tác | Có thể | Có | Gateway phải nhận một charge đúng amount |

Một đối tượng có thể kết hợp nhiều vai trò. Ví dụ một mock framework có thể tạo object vừa trả response vừa ghi nhận lời gọi. Phân loại nên dựa vào mục đích test đang sử dụng, không chỉ tên class hoặc thư viện.

### 5.1. Phân biệt stub và mock

Đây là cặp thường bị nhầm:

- Stub tập trung cung cấp câu trả lời để điều khiển đường chạy.
- Mock tập trung xác minh tương tác đã xảy ra theo kỳ vọng.

Ví dụ:

**Stub:** PaymentGateway trả approved để test OrderService chuyển order sang CONFIRMED.

**Mock:** PaymentGateway phải nhận đúng amount và idempotency key khi OrderService gọi charge.

Một mock có thể được cấu hình response như stub; nhưng khi xác định mục tiêu, hãy hỏi test đang cần kiểm soát câu trả lời hay xác minh tương tác.

### 5.2. Phân biệt fake và stub

Stub thường trả các câu trả lời cố định cho lời gọi. Fake có logic hoạt động đơn giản.

Ví dụ:

- Stub repository luôn trả về một order đã định.
- Fake repository cho phép save, get và query trên bộ nhớ.

Fake hữu ích khi cần trạng thái thay đổi theo hành động; stub hữu ích khi cần kiểm soát một kết quả cụ thể.

### 5.3. Phân biệt spy và mock

Spy thường ghi lại những gì đã xảy ra để test kiểm tra sau đó. Mock thường có kỳ vọng được khai báo và framework có thể báo lỗi khi kỳ vọng không được đáp ứng.

Ví dụ:

- Spy lưu các email được yêu cầu gửi, test kiểm tra danh sách sau khi chạy.
- Mock được cấu hình phải nhận đúng một lời gọi send với recipient cụ thể; framework xác minh kỳ vọng.

Ranh giới có thể khác nhau giữa framework. Điều quan trọng là phân biệt ghi nhận quan sát với thiết lập kỳ vọng.

## 6. Test seam và dependency injection

Muốn thay một phụ thuộc, code cần có điểm cho phép thay thế. Điểm đó thường được gọi là **test seam**: vị trí mà tại đó có thể thay cách kết nối hoặc hành vi phụ thuộc trong một bối cảnh kiểm thử.

### 6.1. Thiết kế qua interface/contract

Ví dụ, OrderService phụ thuộc vào một contract PaymentGateway:

~~~python
from typing import Protocol

class PaymentGateway(Protocol):
    def charge(self, amount: int, currency: str, idempotency_key: str):
        ...

class OrderService:
    def __init__(self, payment_gateway: PaymentGateway):
        self.payment_gateway = payment_gateway

    def checkout(self, order, idempotency_key):
        result = self.payment_gateway.charge(
            amount=order.total,
            currency=order.currency,
            idempotency_key=idempotency_key,
        )
        if result["status"] != "approved":
            return CheckoutResult(status="PAYMENT_FAILED")
        order.status = "CONFIRMED"
        return CheckoutResult(status="CONFIRMED")
~~~

OrderService nhận phụ thuộc qua constructor. Production có thể truyền adapter kết nối provider; unit test có thể truyền stub hoặc mock. Logic nghiệp vụ không cần biết implementation cụ thể.

### 6.2. Dependency injection

**Dependency injection (DI)** là cách cung cấp phụ thuộc từ bên ngoài thay vì để một lớp tự tạo và quản lý mọi phụ thuộc bên trong.

Các cách phổ biến:

- Constructor injection: truyền phụ thuộc khi tạo object.
- Parameter injection: truyền phụ thuộc vào hàm cần sử dụng.
- Setter/property injection: thay phụ thuộc sau khi tạo object, nếu thiết kế cho phép.
- Container/wiring: composition root hoặc dependency container tạo và kết nối implementation.

Constructor injection thường dễ nhìn thấy và dễ kiểm thử vì phụ thuộc được khai báo rõ. Không cần đưa mọi hàm vào một framework DI phức tạp; có thể truyền object trực tiếp.

### 6.3. Vì sao không nên tự tạo phụ thuộc thật bên trong logic?

Ví dụ thiết kế khó kiểm thử:

~~~python
class OrderService:
    def checkout(self, order):
        gateway = RealPaymentGateway(api_key=load_secret())
        return gateway.charge(order.total)
~~~

Mỗi lần gọi checkout tự tạo gateway thật. Test khó thay gateway mà không can thiệp global state hoặc patch implementation cụ thể.

Thiết kế dễ kiểm thử hơn:

~~~python
class OrderService:
    def __init__(self, payment_gateway):
        self.payment_gateway = payment_gateway

    def checkout(self, order):
        return self.payment_gateway.charge(order.total)
~~~

Composition root của ứng dụng quyết định dùng adapter thật; test quyết định dùng test double.

### 6.4. Không tạo abstraction chỉ để mock

Không phải mọi hàm hoặc lớp đều cần interface riêng. Nếu một hàm thuần nhận input và trả output, có thể test trực tiếp mà không cần mock. Abstraction nên phản ánh một ranh giới có ý nghĩa: network, persistence, clock, message bus, filesystem hoặc một năng lực độc lập.

Tạo quá nhiều interface chỉ để dễ thay trong test có thể làm thiết kế phức tạp, tăng số lớp trung gian và khiến code khó hiểu.

## 7. Ví dụ xuyên suốt: kiểm thử OrderService

Giả sử OrderService có trách nhiệm:

1. Nhận order.
2. Gọi payment gateway.
3. Nếu thanh toán được chấp nhận, lưu trạng thái CONFIRMED.
4. Yêu cầu gửi email xác nhận.
5. Trả kết quả checkout.

Các phụ thuộc:

- PaymentGateway.
- OrderRepository.
- EmailSender.

### 7.1. Test luồng thanh toán thành công

Mục tiêu: xác minh khi gateway trả approved, order được xác nhận và email được yêu cầu gửi.

Test doubles:

- Stub cho payment để điều khiển response.
- Fake repository để kiểm tra trạng thái được lưu.
- Spy email để kiểm tra nội dung/recipient được yêu cầu.

~~~python
def test_successful_checkout_confirms_order_and_requests_email():
    payment = ApprovedPaymentStub()
    repository = InMemoryOrderRepository()
    email = EmailSpy()
    service = OrderService(
        payment_gateway=payment,
        repository=repository,
        email_sender=email,
    )
    order = sample_order(customer_email="buyer@example.test")

    result = service.checkout(order, idempotency_key="order-100")

    assert result.status == "CONFIRMED"
    assert repository.get(order.id).status == "CONFIRMED"
    assert len(email.sent_messages) == 1
    assert email.sent_messages[0]["recipient"] == "buyer@example.test"
~~~

Test kiểm tra kết quả nghiệp vụ quan trọng. Nó không xác minh kết nối database, payment provider hoặc SMTP thật; các phần đó cần cấp test khác.

### 7.2. Test thanh toán bị từ chối

Mục tiêu: khi payment bị từ chối, order không được xác nhận và không gửi email xác nhận thành công.

~~~python
class DeclinedPaymentStub:
    def charge(self, amount, currency, idempotency_key):
        return {
            "status": "declined",
            "reason": "insufficient_funds",
        }

def test_declined_payment_does_not_confirm_order():
    payment = DeclinedPaymentStub()
    repository = InMemoryOrderRepository()
    email = EmailSpy()
    service = OrderService(payment, repository, email)
    order = sample_order()

    result = service.checkout(order, idempotency_key="order-101")

    assert result.status == "PAYMENT_FAILED"
    assert repository.get(order.id).status != "CONFIRMED"
    assert email.sent_messages == []
~~~

Đây là stub có kịch bản từ chối. Expected phải phù hợp chính sách thật: hệ thống có thể giữ order ở PENDING, PAYMENT_FAILED hoặc một trạng thái khác đã được định nghĩa.

### 7.3. Test timeout

Một stub có thể mô phỏng timeout:

~~~python
class TimeoutPaymentStub:
    def charge(self, amount, currency, idempotency_key):
        raise TimeoutError("payment provider timeout")
~~~

Test cần xác định OrderService phải làm gì:

- Trạng thái order có được giữ là PENDING không?
- Có retry không và retry theo chính sách nào?
- Idempotency key có được giữ nguyên không?
- Có ghi nhận trạng thái chưa rõ kết quả không?
- Có gửi email xác nhận hay không?

Không tự đặt câu trả lời. Expected cần dựa trên payment contract và quy tắc xử lý giao dịch không xác định.

## 8. Sử dụng mock để kiểm tra tương tác

Mock phù hợp khi tương tác với phụ thuộc là một phần của hành vi cần bảo vệ. Ví dụ, ứng dụng phải gửi đúng số tiền hoặc không được gọi email khi thanh toán bị từ chối.

### 8.1. Kiểm tra tham số

~~~python
from unittest.mock import Mock

def test_checkout_passes_order_amount_to_gateway():
    gateway = Mock()
    gateway.charge.return_value = {"status": "approved"}
    service = OrderService(payment_gateway=gateway)
    order = sample_order(total=425_000)

    service.checkout(order, idempotency_key="order-102")

    gateway.charge.assert_called_once()
    args, kwargs = gateway.charge.call_args
    assert kwargs["amount"] == 425_000
    assert kwargs["currency"] == "VND"
~~~

Nếu amount là một phần của payment contract, kiểm tra tham số là hợp lý. Nếu test kiểm tra cả thứ tự gọi từng helper nội bộ không thuộc contract, nó có thể quá gắn với implementation.

### 8.2. Kiểm tra số lần gọi

Ví dụ, cùng một request có thể được retry. Cần xác định contract yêu cầu:

- Không retry trong một số loại lỗi.
- Retry tối đa số lần xác định.
- Dùng cùng idempotency key khi retry.
- Không gửi nhiều giao dịch logic.

Mock có thể xác minh số lần gọi gateway, nhưng số lần gọi không luôn bằng số giao dịch đã được provider ghi nhận. Integration test với sandbox cần xác minh semantics của adapter/provider.

### 8.3. Kiểm tra không gọi phụ thuộc

Ví dụ, payment bị từ chối thì không gửi email xác nhận:

~~~python
def test_declined_payment_does_not_send_confirmation():
    gateway = Mock()
    gateway.charge.return_value = {"status": "declined"}
    email = Mock()
    service = OrderService(
        payment_gateway=gateway,
        email_sender=email,
    )

    service.checkout(sample_order(), idempotency_key="order-103")

    email.send.assert_not_called()
~~~

Kiểm tra không gọi là hữu ích khi side effect không được phép xảy ra. Tuy nhiên, đừng assert rằng mọi phụ thuộc đều không được gọi nếu điều đó không liên quan mục tiêu.

### 8.4. Kiểm tra thứ tự lời gọi khi có ý nghĩa

Thứ tự chỉ nên được xác minh khi contract hoặc bất biến yêu cầu. Ví dụ, hệ thống phải ghi nhận payment result trước khi phát hành vé. Nếu thứ tự chỉ là chi tiết triển khai và có thể thay đổi mà không ảnh hưởng hành vi, không nên khóa test vào thứ tự đó.

## 9. Chọn test double phù hợp

Hãy bắt đầu từ câu hỏi cần trả lời.

| Mục tiêu kiểm thử | Lựa chọn thường phù hợp |
|---|---|
| Cần lấp tham số không dùng | Dummy |
| Cần điều khiển response của phụ thuộc | Stub |
| Cần trạng thái đơn giản hoạt động được | Fake |
| Cần ghi nhận những gì đã được gọi | Spy |
| Cần xác minh tương tác theo kỳ vọng | Mock |
| Cần kiểm tra SQL/transaction/index | Database thật trong integration test |
| Cần xác minh HTTP auth/schema/TLS | Adapter và service sandbox/contract test |
| Cần xác minh email provider chấp nhận message | Email sandbox hoặc integration test |
| Cần kiểm tra tính tương thích với provider | Contract test và kiểm thử tích hợp có kiểm soát |

### 9.1. Quy tắc lựa chọn

1. Chọn loại đơn giản nhất đáp ứng mục tiêu.
2. Dùng stub để điều khiển phản hồi.
3. Dùng fake khi cần trạng thái và thao tác thực trong bộ nhớ.
4. Dùng spy khi cần quan sát side effect được yêu cầu.
5. Dùng mock khi tương tác là một phần quan trọng của contract.
6. Dùng phụ thuộc thật ở cấp tích hợp khi cần xác minh phần thay thế không thể chứng minh.

### 9.2. Không thay mọi thứ theo thói quen

Nếu test đang kiểm tra một hàm tính tổng thuần, không cần mock calculator hoặc mock mọi hàm nội bộ. Gọi trực tiếp hàm và kiểm tra output thường đơn giản, đáng tin hơn.

Nếu test đang kiểm tra transaction của repository, fake in-memory không thể chứng minh database rollback đúng. Hãy dùng database thật trong integration test.

## 10. Test double và các cấp độ kiểm thử

Test double thường xuất hiện nhiều trong unit test, nhưng có thể được dùng ở component test hoặc integration test khi cần thay một dependency cụ thể.

### 10.1. Unit test

Mục tiêu là kiểm tra logic nhỏ trong cô lập:

- Thay HTTP client bằng stub/mock.
- Thay repository bằng fake.
- Thay clock bằng fixed/fake clock.
- Thay message publisher bằng spy.

Unit test nên nhanh và tập trung. Không cần khởi động toàn bộ hệ thống nếu câu hỏi chỉ liên quan logic của một lớp.

### 10.2. Component test

Kiểm tra một thành phần lớn hơn với một số dependency được thay thế:

- Service xử lý booking dùng fake payment.
- Worker xử lý message dùng fake broker.
- API handler dùng fake repository.

Cần xác định ranh giới component và phần nào được thay. Nếu mục tiêu là kiểm tra serialization hoặc database mapping, thay phần đó có thể làm mất giá trị test.

### 10.3. Integration test

Kiểm tra các thành phần khi kết nối thực:

- Repository với database thật.
- Adapter với HTTP server giả lập theo contract hoặc sandbox.
- Producer/consumer với message broker.
- Transaction giữa các service.

Test double vẫn có thể dùng cho những dependency ngoài phạm vi, nhưng cần ít nhất một số integration test xác minh kết nối thật ở ranh giới quan trọng.

### 10.4. System và end-to-end test

Ở cấp hệ thống, nên giữ một tập test đi qua các luồng quan trọng với các thành phần tích hợp đại diện. Thay toàn bộ phụ thuộc bằng mock sẽ biến system test thành kiểm tra một mô hình giả, không còn chứng minh hành vi của hệ thống thật.

### 10.5. Kim tự tháp kiểm thử

~~~text
             /\
            /  \        Ít system/E2E test
           /----\       Nhiều thành phần thật
          /      \
         /--------\     Integration/contract test
        /          \    Xác minh ranh giới
       /------------\
      /              \  Nhiều unit test
     /________________\ Nhanh, cô lập, dùng doubles phù hợp
~~~

Đây là hình dung phổ biến, không phải tỷ lệ bắt buộc. Mỗi dự án cần cân bằng theo kiến trúc, rủi ro và chi phí bảo trì.

## 11. Test double cho thời gian, mạng và hệ thống ngoài

### 11.1. Clock double

Code gọi đồng hồ hệ thống trực tiếp có thể khó kiểm tra thời hạn:

~~~python
from datetime import datetime, timezone

class FixedClock:
    def __init__(self, instant):
        self.instant = instant

    def now(self):
        return self.instant

def is_expired(expires_at, clock):
    return clock.now() >= expires_at

def test_booking_expires_at_deadline():
    deadline = datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)
    clock = FixedClock(deadline)

    assert is_expired(deadline, clock) is True
~~~

FixedClock cho phép kiểm tra chính xác trước, tại và sau deadline mà không cần chờ thời gian thật. Ở system test, vẫn cần xác minh tích hợp clock và scheduler nếu đó là rủi ro.

### 11.2. HTTP stub server

Khi cần kiểm tra HTTP adapter, một server giả lập có thể trả response theo kịch bản:

- 200 với payload hợp lệ.
- 400/422 theo contract.
- 429 với Retry-After.
- 500/503.
- Response chậm hoặc connection reset.
- Payload thiếu trường hoặc sai kiểu.

HTTP stub server kiểm tra cách adapter gửi request và xử lý response. Nó không chứng minh provider thật đang hoạt động hoặc contract giữa hai bên vẫn tương thích nếu stub không được cập nhật theo contract.

### 11.3. Fake message publisher

Một publisher fake có thể lưu các message đã publish trong bộ nhớ:

~~~python
class InMemoryPublisher:
    def __init__(self):
        self.messages = []

    def publish(self, topic, payload, key=None):
        self.messages.append({
            "topic": topic,
            "payload": payload,
            "key": key,
        })
~~~

Test có thể kiểm tra event được tạo đúng nội dung và key. Nó không chứng minh broker thật lưu bền vững, phân phối đúng, bảo đảm thứ tự hoặc xử lý redelivery.

## 12. Những giới hạn của test doubles

Test double giúp kiểm soát test, nhưng nó tạo ra một khoảng cách giữa môi trường kiểm thử và phụ thuộc thật.

### 12.1. Double có thể mô phỏng sai contract

Nếu stub trả response khác API thật, test có thể pass trong khi ứng dụng không hoạt động với provider.

Ví dụ, stub luôn trả trường transaction_id, nhưng API thật có thể trả trường đó dưới một object lồng hoặc chỉ trả khi giao dịch thành công. Adapter có thể được test theo một hợp đồng không tồn tại.

**Cách giảm:** dùng contract được version hóa, contract test, schema validation và một số integration test với sandbox/provider thật.

### 12.2. Fake có thể khác hành vi thật

In-memory repository có thể không hỗ trợ transaction isolation, constraint, collation, locking hoặc query semantics như database. Một test pass trên fake không chứng minh SQL thực thi đúng.

**Cách giảm:** giữ integration test với database thật cho truy vấn, transaction và ràng buộc quan trọng.

### 12.3. Mock quá nhiều có thể kiểm tra implementation thay vì hành vi

Nếu test assert mọi lời gọi nội bộ, một refactor không đổi hành vi vẫn làm hàng loạt test fail.

**Cách giảm:** ưu tiên state verification và kết quả quan sát được; chỉ verify interaction có ý nghĩa với contract hoặc side effect.

### 12.4. Mock không kiểm tra chất lượng của dependency

Mock payment gateway trả approved không chứng minh payment provider xử lý giao dịch đúng. Mock email sender ghi message không chứng minh email được giao. Mock database trả bản ghi không chứng minh query và schema đúng.

**Cách giảm:** xác định ranh giới cần kiểm tra bằng integration, contract hoặc sandbox test.

### 12.5. Test double có thể che giấu lỗi về thời gian và đồng thời

Fake đồng bộ trong bộ nhớ thường không phản ánh độ trễ, retry, race condition và failure của hệ thống phân tán.

**Cách giảm:** bổ sung test có concurrency, network fault và dependency thật/giả lập ở cấp phù hợp. Test double có thể mô phỏng một số failure nhưng không thay mọi phép thử phân tán.

### 12.6. Chi phí duy trì tăng

Khi API đổi, các stub/fake/mock có thể cần cập nhật. Nếu chúng được viết rải rác và mô phỏng nhiều chi tiết, nhóm sẽ phải sửa nhiều nơi.

**Cách giảm:** dùng builder/helper ở ranh giới phù hợp, quản lý contract, tránh mock implementation nội bộ và review các doubles như code sản phẩm.

## 13. Những anti-pattern thường gặp

### 13.1. Over-mocking

**Over-mocking** là thay quá nhiều thành phần bằng mock đến mức test chỉ xác minh các mock đã được gọi theo kịch bản lập trình sẵn.

Hậu quả:

- Không kiểm tra đủ logic thật.
- Test dễ fail khi refactor.
- Setup dài và khó hiểu.
- Test pass dù các thành phần không thể tích hợp ngoài đời.

Giải pháp: chỉ thay dependency bên ngoài ranh giới mục tiêu; giữ logic đang thử thật; kiểm tra state/output quan trọng.

### 13.2. Mock implementation details

Không nên mock một helper private hoặc assert chính xác chuỗi gọi nội bộ nếu đó không phải contract.

Ví dụ, test yêu cầu calculate_tax() phải được gọi đúng một lần chỉ vì code hiện tại dùng helper này. Nếu refactor chuyển phép tính sang một hàm thuần khác mà output không đổi, test không nên fail.

### 13.3. Shared mutable mock

Một mock toàn cục được dùng chung giữa nhiều test có thể giữ lại call history hoặc response cấu hình từ test trước.

Giải pháp:

- Tạo double mới cho từng test.
- Reset state có chủ đích.
- Tránh mutable global fixture nếu không có lý do.
- Đảm bảo test chạy song song không ghi chung call history.

### 13.4. Fake quá phức tạp

Fake repository có thể dần tích lũy query language, transaction manager và concurrency semantics, trở thành một database thứ hai nhưng không giống database thật.

Giải pháp: giữ fake ở phạm vi nhỏ; nếu cần kiểm tra database semantics, dùng database thật trong integration test.

### 13.5. Stub không có khả năng phát hiện tương tác sai

Một stub luôn trả approved có thể khiến test pass dù service gọi charge sai amount hoặc gọi nhiều lần. Nếu amount/số lần gọi là một phần của mục tiêu, bổ sung spy/mock hoặc assertion ở boundary.

### 13.6. Mock không có oracle độc lập

Nếu expected trong mock được sao chép từ implementation đang thử, test có thể xác nhận lại cùng một lỗi. Expected phải dựa trên requirement, contract hoặc quy tắc độc lập.

### 13.7. Dùng mock để thay kiểm thử tích hợp

Mock mọi service trong một test được gọi là end-to-end không làm nó trở thành E2E. Hãy gọi đúng cấp độ và ghi rõ dependency nào là thật, dependency nào là double.

## 14. Thiết kế test có ý nghĩa: state verification và interaction verification

Hai cách xác minh thường dùng:

- **State verification:** kiểm tra trạng thái/kết quả sau hành động.
- **Interaction verification:** kiểm tra một tương tác có xảy ra theo kỳ vọng.

### 14.1. State verification

Ví dụ:

- Order chuyển sang CONFIRMED.
- Repository có một order với tổng tiền đúng.
- Booking không phát hành vé khi payment bị từ chối.
- Số giao dịch logic vẫn là một sau callback lặp.

State verification thường ít gắn với cách triển khai hơn nếu trạng thái được quan sát qua contract phù hợp.

### 14.2. Interaction verification

Ví dụ:

- Payment gateway nhận đúng amount và idempotency key.
- Email sender được yêu cầu gửi một message sau khi xác nhận.
- Không gọi refund khi giao dịch chưa được thanh toán.
- Event publisher phát đúng loại event khi trạng thái thay đổi.

Interaction verification phù hợp khi lời gọi hoặc side effect là một phần của hành vi cần bảo vệ.

### 14.3. Kết hợp có chọn lọc

Ví dụ, test checkout thành công có thể kiểm tra:

1. Kết quả trả về là CONFIRMED.
2. Repository lưu order ở trạng thái CONFIRMED.
3. Payment gateway nhận đúng amount.
4. Email được yêu cầu gửi đúng recipient.

Đây là các quan sát trực tiếp phục vụ mục tiêu. Không cần assert mọi hàm nội bộ đã chạy theo thứ tự hiện tại.

## 15. Contract test và kiểm soát độ lệch giữa double với hệ thống thật

Một vấn đề phổ biến là test double được viết từ giả định của developer và dần khác contract thật. **Contract testing** giúp xác minh hai phía giao tiếp vẫn tuân theo hợp đồng đã định.

### 15.1. Contract cần bao gồm gì?

Với một HTTP API hoặc provider, contract có thể xác định:

- Method, path và headers.
- Request schema và trường bắt buộc.
- Response schema và kiểu dữ liệu.
- Status code và semantics.
- Authentication/authorization.
- Error format.
- Retry, timeout và idempotency behavior.
- Versioning và compatibility.

### 15.2. Consumer/provider contract

Consumer là thành phần gọi API; provider là thành phần cung cấp API. Contract test có thể xác minh:

- Consumer chỉ dựa vào các trường được bảo đảm.
- Provider trả đúng schema và semantics đã công bố.
- Thay đổi contract không âm thầm phá vỡ consumer.

Mock/stub có thể được tạo từ contract hoặc được xác minh so với contract. Điều này giúp giảm nguy cơ test double tự định nghĩa một API không giống thực tế.

### 15.3. Integration test vẫn cần thiết

Contract test không nhất thiết xác minh mọi yếu tố vận hành như TLS, DNS, credential thực, network policy, rate limit hoặc transaction end-to-end. Một số integration test với sandbox hoặc môi trường kiểm thử tích hợp vẫn cần được duy trì cho ranh giới có rủi ro.

## 16. Quy trình tạo và review test double

### 16.1. Trước khi tạo

1. Xác định mục tiêu test và thành phần đang thử.
2. Xác định dependency nào nằm ngoài phạm vi.
3. Đọc interface/contract của dependency.
4. Xác định response, failure và side effect cần điều khiển.
5. Chọn dummy, stub, fake, spy hoặc mock.
6. Xác định phần nào vẫn cần kiểm thử thật ở cấp tích hợp.

### 16.2. Khi triển khai

- Dùng dependency injection hoặc test seam rõ ràng.
- Giữ double đơn giản.
- Chỉ triển khai hành vi cần cho test.
- Không nhúng bí mật hoặc credential thật.
- Đảm bảo state của double được reset giữa test.
- Đặt tên thể hiện vai trò và kịch bản.
- Ghi rõ phần nào là giả lập.

### 16.3. Khi review

Hãy hỏi:

- Double có phản ánh đúng contract cần dùng không?
- Có mô phỏng nhánh lỗi quan trọng không?
- Test đang kiểm tra hành vi hay chi tiết implementation?
- Có thể dùng fake/stub đơn giản hơn không?
- Có phần nào nên được kiểm tra với dependency thật?
- Test có thể chạy độc lập và song song không?
- Double có state dùng chung hoặc side effect ẩn không?
- Khi contract đổi, nhóm biết cập nhật test nào không?

## 17. Ví dụ chọn double theo một số tình huống

| Tình huống | Double gợi ý | Test cần xác minh |
|---|---|---|
| Test xử lý đơn khi payment approved | Stub | Order được xác nhận theo quy tắc |
| Test lưu order trong logic service | Fake repository | Trạng thái và dữ liệu được lưu đúng trong phạm vi logic |
| Test gửi email xác nhận | Spy | Email được yêu cầu gửi đúng recipient/content |
| Test payment nhận đúng số tiền | Mock | Lời gọi gateway tuân thủ contract |
| Test logger không được dùng | Dummy | Không có mục tiêu kiểm tra log |
| Test hết hạn booking | Fixed clock/fake clock | Hành vi trước, tại và sau deadline |
| Test query SQL và rollback | Database thật | Transaction và constraint hoạt động đúng |
| Test HTTP adapter serialize request | Stub HTTP server | Request/response theo contract |
| Test provider thật chấp nhận giao dịch sandbox | Sandbox provider | Tích hợp thực với provider |

## 18. Bài tập thực hành

### Bài 1 – Phân loại test double

Một đối tượng chỉ được truyền vào constructor nhưng không được gọi trong test. Nó thuộc loại nào?

**Đáp án:** Dummy. Nó lấp tham số nhưng không tham gia vào phép kiểm chứng.

### Bài 2 – Chọn stub hay mock

Bạn cần kiểm tra OrderService chuyển sang PAYMENT_FAILED khi gateway trả declined. Nên dùng loại nào?

**Gợi ý:** Stub là đủ để điều khiển response declined. Nếu còn cần xác minh amount hoặc idempotency key được gửi đúng, bổ sung interaction verification bằng mock/spy.

### Bài 3 – Chọn fake hay database thật

Test cần xác minh repository query dùng đúng index và transaction rollback. In-memory fake có đủ không?

**Đáp án:** Không. Cần integration test với database thật hoặc môi trường database tương đương để xác minh query, index và transaction semantics.

### Bài 4 – Phát hiện over-mocking

Một test mock 12 helper nội bộ của OrderService và assert thứ tự tất cả lời gọi. Khi refactor không đổi output, test fail. Vấn đề là gì?

**Gợi ý:** Test đang khóa vào implementation details. Giảm mock, giữ logic thật và kiểm tra output/state cùng các interaction có ý nghĩa ở boundary.

### Bài 5 – Kiểm tra side effect

Khi payment bị từ chối, email xác nhận không được gửi. Hãy đề xuất cách kiểm tra.

**Gợi ý:** Dùng spy hoặc mock EmailSender, cấu hình payment stub trả declined, thực thi checkout rồi xác minh không có lời gọi gửi email xác nhận.

### Bài 6 – Test timeout

Payment provider có thể timeout sau khi đã nhận request. Test double nên mô phỏng điều gì và expected cần lấy từ đâu?

**Gợi ý:** Mô phỏng timeout và có thể mô phỏng trường hợp kết quả giao dịch chưa rõ. Expected lấy từ payment contract/chính sách retry, idempotency và reconciliation đã duyệt.

### Bài 7 – Nhận diện fake sai contract

Fake repository cho phép lưu order thiếu customer ID, nhưng database thật có foreign key bắt buộc. Điều gì có thể xảy ra?

**Đáp án:** Unit test có thể pass trong khi integration thật fail. Fake cần phản ánh constraint quan trọng hoặc test phải bổ sung integration với database thật.

### Bài 8 – Xác định cấp kiểm thử

Một test dùng mock cho payment, fake repository và spy email. Có thể gọi đó là end-to-end test không?

**Đáp án:** Không. Đây thường là unit/component test tùy phạm vi logic được thử. Test double thay các ranh giới, nên test không chứng minh tích hợp đầu-cuối với payment, database và email thật.

### Bài 9 – Thiết kế điểm thay thế

Một lớp tự tạo HTTP client và đọc credential trực tiếp trong constructor. Hãy đề xuất thay đổi để dễ kiểm thử.

**Gợi ý:** Tách adapter HTTP thành dependency, truyền qua constructor hoặc composition root; quản lý secret bên ngoài; unit test truyền stub/mock, integration test xác minh adapter thật.

## 19. Checklist sử dụng test doubles

- [ ] Mục tiêu kiểm thử và ranh giới thành phần được xác định.
- [ ] Có lý do rõ ràng để thay dependency thật.
- [ ] Chọn đúng vai trò: dummy, stub, fake, spy hoặc mock.
- [ ] Double phản ánh contract cần thiết và không mô phỏng quá mức.
- [ ] Dependency được thay qua test seam/DI rõ ràng.
- [ ] Expected result có căn cứ độc lập.
- [ ] Mock chỉ xác minh tương tác có ý nghĩa với hành vi/contract.
- [ ] State của fake/spy/mock được cô lập và reset giữa test.
- [ ] Không dùng credential thật hoặc tạo side effect ngoài ý muốn.
- [ ] Test không phụ thuộc thứ tự hoặc state dùng chung.
- [ ] Có integration/contract test cho ranh giới quan trọng.
- [ ] Không dùng fake để kết luận về database/network/provider thật.
- [ ] Test double được cập nhật khi contract thay đổi.
- [ ] Báo cáo ghi rõ dependency nào là thật và dependency nào được thay.

## 20. Ghi nhớ

**Test double là đối tượng thay thế một phụ thuộc trong kiểm thử để tạo điều kiện có thể kiểm soát, cô lập và tái lập.** Dummy lấp tham số; stub trả lời đã định; fake có triển khai đơn giản; spy ghi nhận tương tác; mock xác minh kỳ vọng tương tác.

Hãy chọn loại đơn giản nhất phù hợp mục tiêu, tạo điểm thay thế rõ bằng dependency injection và giữ logic đang thử ở trạng thái thật. Dùng test double để kiểm tra nhánh lỗi, tránh side effect và tăng tốc phản hồi, nhưng đừng để mock quá nhiều khiến test chỉ xác nhận cách triển khai hiện tại.

Test double không chứng minh phụ thuộc thật hoạt động đúng. Fake repository không thay thế kiểm thử transaction database; mock payment không chứng minh provider thu tiền; spy email không chứng minh thư được giao. Hãy bổ sung contract/integration test tại các ranh giới có rủi ro và ghi rõ giới hạn của từng bằng chứng. Test đáng tin là test trả lời đúng câu hỏi, với mức cô lập phù hợp và có kiểm chứng thực tế ở nơi cần thiết.
