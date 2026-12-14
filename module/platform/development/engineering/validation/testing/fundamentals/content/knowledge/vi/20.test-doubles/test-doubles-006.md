# Kiểm chứng trạng thái so với kiểm chứng tương tác

> **Chương: Thành phần thay thế** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Khi kiểm thử một component phụ thuộc repository, payment gateway, message queue hoặc dịch vụ thông báo, tester cần quyết định nên xác minh điều gì. **State verification** kiểm tra kết quả hoặc trạng thái có thể quan sát sau khi hành động hoàn tất. **Interaction verification** kiểm tra component đã giao tiếp với collaborator như thế nào: có gọi hay không, truyền đối số nào, gọi bao nhiêu lần và theo thứ tự nào. Hai cách trả lời những câu hỏi khác nhau. Chọn đúng cách giúp test bảo vệ hành vi có ý nghĩa; dùng sai cách có thể bỏ sót tác động phụ hoặc khiến test phụ thuộc quá mức vào chi tiết triển khai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích state verification và interaction verification trong kiểm thử component có dependency.
2. Phân biệt kết quả/trạng thái của đối tượng với lời gọi tới collaborator.
3. Nhận biết cách dùng fake, stub, mock và spy để hỗ trợ từng kiểu xác minh.
4. Chọn state verification khi kết quả là điều quan trọng và interaction verification khi giao tiếp/tác động phụ là một phần của hợp đồng.
5. Kết hợp hai cách khi một yêu cầu cần cả kết quả nghiệp vụ và hành vi tích hợp.
6. Viết test xác minh đối số, số lần gọi, thứ tự hoặc việc không gọi khi phù hợp.
7. Tránh overspecification, kiểm tra tương tác nội bộ không có ý nghĩa và phụ thuộc vào implementation.
8. Hiểu giới hạn của test double và biết khi nào cần contract, integration hoặc system test.

## 2. Hai câu hỏi khác nhau khi xác minh một test

Một component thường nhận đầu vào, thực hiện quy tắc, cập nhật trạng thái và giao tiếp với collaborator. Khi test chạy, có thể đặt hai nhóm câu hỏi:

**State verification — kiểm chứng trạng thái**

- Kết quả trả về là gì?
- Đối tượng có trạng thái nào sau thao tác?
- Dữ liệu được lưu có đúng không?
- Bất biến nghiệp vụ có còn đúng không?
- Người gọi có quan sát được kết quả đúng theo contract không?

**Interaction verification — kiểm chứng tương tác**

- Component có gọi collaborator cần thiết không?
- Gọi với đối số, định danh hoặc payload nào?
- Có gọi đúng số lần không?
- Có gọi theo thứ tự được yêu cầu không?
- Trong trường hợp bị từ chối, có tránh gọi một collaborator nhạy cảm không?

Ví dụ, khi đặt đơn hàng:

- State verification hỏi: đơn được lưu với tổng tiền và trạng thái đúng không?
- Interaction verification hỏi: payment gateway có được gọi với đúng số tiền và idempotency key không?

Một test kiểm tra trạng thái đơn có thể pass dù payment gateway chưa được gọi. Ngược lại, test xác nhận gateway được gọi đúng đối số vẫn có thể pass dù repository lưu sai trạng thái đơn. Nếu cả hai khía cạnh là yêu cầu, cần bằng chứng cho cả hai.

### 2.1. State không chỉ là dữ liệu trong database

State có thể là:

- Giá trị trả về từ một hàm hoặc API.
- Trạng thái domain object sau một hành động.
- Bản ghi trong repository hoặc database.
- Trạng thái của một workflow.
- Nội dung event hoặc kết quả được công bố.
- Bất biến của hệ thống sau một chuỗi thao tác.

Điều quan trọng là trạng thái đó có thể quan sát được qua một giao diện phù hợp và được đối chiếu với oracle.

### 2.2. Interaction không chỉ là lời gọi hàm

Tương tác có thể là:

- Gọi một interface hoặc service.
- Gửi message/event.
- Ghi một audit event.
- Gọi cổng thanh toán hoặc dịch vụ email.
- Đọc dữ liệu từ collaborator.
- Thực hiện retry hoặc yêu cầu bù trừ.

Không phải mọi lời gọi nội bộ đều cần xác minh. Chỉ nên kiểm tra tương tác có ý nghĩa với yêu cầu, contract hoặc rủi ro.

## 3. Test doubles và vai trò của chúng

**Test double** là đối tượng thay thế dependency thật trong một bài test. Nó cho phép kiểm soát đầu vào, mô phỏng phản hồi và quan sát tương tác.

| Loại | Vai trò thường dùng | Cách hỗ trợ xác minh |
| --- | --- | --- |
| **Dummy** | Được truyền vào để đủ chữ ký nhưng không được dùng | Thường không cần xác minh trạng thái hay tương tác |
| **Stub** | Trả dữ liệu/phản hồi được định trước | Hỗ trợ test trạng thái/kết quả theo đầu vào kiểm soát |
| **Fake** | Có implementation đơn giản nhưng hoạt động được | Cho phép kiểm tra state qua hành vi thực tế của fake |
| **Mock** | Đặt kỳ vọng tương tác và báo lỗi khi kỳ vọng không đạt | Hỗ trợ interaction verification |
| **Spy** | Ghi nhận lời gọi thực tế để test kiểm tra sau | Hỗ trợ interaction verification mà không nhất thiết áp đặt kỳ vọng trước |

Tên gọi giữa các thư viện và nhóm có thể khác nhau. Một object có thể vừa cung cấp phản hồi giả lập vừa ghi nhận lời gọi. Hãy mô tả vai trò của nó trong test thay vì chỉ dựa vào tên class.

### 3.1. Stub phù hợp khi cần kiểm soát đầu vào của component

Ví dụ, kiểm tra Order Service khi kho báo đủ hàng hoặc hết hàng. Stub Inventory Gateway trả kết quả được định trước để test tập trung vào quyết định của Order Service.

Test có thể xác minh:

- Với phản hồi đủ hàng, kết quả nghiệp vụ là gì?
- Với phản hồi hết hàng, trạng thái đơn có bị từ chối không?
- Với timeout, component có chuyển sang trạng thái phù hợp không?

Nếu chỉ cần biết component phản ứng đúng với một kết quả, không nhất thiết phải kiểm tra mọi lời gọi nội bộ.

### 3.2. Fake phù hợp khi cần quan sát trạng thái sau hành động

Fake repository có thể lưu object trong bộ nhớ, hỗ trợ thao tác lưu/đọc đơn giản. Test kiểm tra đơn sau khi service thực thi.

Fake không phải database thật. Nó giúp kiểm tra quy tắc ở phạm vi component, nhưng không chứng minh transaction, index, constraint, locking hoặc query của database production.

### 3.3. Mock phù hợp khi tương tác là hành vi cần bảo vệ

Ví dụ, khi đơn hợp lệ được gửi đi thanh toán, service phải gọi gateway đúng số tiền, currency và idempotency key. Nếu không gọi gateway, người mua không thể thanh toán dù đơn đã được tạo.

Mock có thể xác minh:

- Gateway được gọi đúng một lần cho một yêu cầu logic.
- Đối số khớp contract.
- Không gọi gateway khi đơn không hợp lệ.

Mock không chứng minh gateway thật đã nhận hoặc xử lý request. Để xác minh contract và tích hợp, cần test ở cấp phù hợp.

## 4. State verification — kiểm chứng trạng thái

State verification tập trung vào kết quả sau khi thực thi. Test thường chuẩn bị dependency, gọi hành động, rồi đọc trạng thái/kết quả qua một giao diện quan sát.

### 4.1. Quy trình

1. Thiết lập trạng thái ban đầu và dữ liệu.
2. Cung cấp phản hồi dependency cần thiết bằng stub/fake nếu phù hợp.
3. Gọi hành động đang kiểm tra.
4. Đọc kết quả trả về hoặc trạng thái sau hành động.
5. So sánh với expected result dựa trên oracle.
6. Xác minh bất biến/hậu điều kiện liên quan.

### 4.2. Ví dụ: kiểm tra trạng thái đơn bằng fake repository

Giả sử yêu cầu quy định đơn được tạo với trạng thái PENDING_PAYMENT và tổng tiền được tính từ các dòng hàng.

```python
from dataclasses import dataclass


@dataclass
class Order:
    order_id: str
    total: int
    status: str


class FakeOrderRepository:
    def __init__(self):
        self.orders = {}

    def save(self, order):
        self.orders[order.order_id] = order

    def get(self, order_id):
        return self.orders.get(order_id)


class CheckoutService:
    def __init__(self, repository):
        self.repository = repository

    def create_order(self, order_id, unit_price, quantity):
        order = Order(
            order_id=order_id,
            total=unit_price * quantity,
            status="PENDING_PAYMENT",
        )
        self.repository.save(order)
        return order


def test_create_order_persists_expected_state():
    repository = FakeOrderRepository()
    service = CheckoutService(repository)

    result = service.create_order("ORD-100", 100_000, 2)

    saved = repository.get("ORD-100")
    assert result.total == 200_000
    assert saved.total == 200_000
    assert saved.status == "PENDING_PAYMENT"
```

Test này xác minh:

- Kết quả trả về có tổng tiền đúng.
- Fake repository giữ một đơn có trạng thái đúng.
- Hậu điều kiện lưu đơn được thỏa mãn trong phạm vi fake.

Test chưa chứng minh database thật lưu đúng, transaction hoạt động, hay payment gateway được gọi. Đây là giới hạn cần ghi nhận khi tổng hợp bằng chứng.

### 4.3. State verification phù hợp khi nào?

- Quy tắc domain tạo ra kết quả xác định.
- Trạng thái sau hành động là điều quan trọng với người gọi.
- Có thể quan sát hậu điều kiện mà không phụ thuộc chi tiết nội bộ.
- Muốn kiểm tra một chuỗi thao tác và bất biến cuối cùng.
- Muốn test bền vững khi implementation thay đổi nhưng contract không đổi.

Ví dụ:

- Sau khi áp mã giảm giá, tổng tiền đơn đúng theo chính sách.
- Sau khi hủy đơn, trạng thái là CANCELLED và reservation được giải phóng theo quy tắc.
- Sau khi cập nhật hồ sơ, giá trị mới được trả về khi đọc lại.
- Sau khi từ chối đăng nhập, không có session hợp lệ được tạo.

### 4.4. Giới hạn của state verification

Chỉ quan sát trạng thái cuối có thể bỏ sót cách component đạt tới trạng thái đó. Ví dụ, đơn cuối cùng có trạng thái PAID nhưng hệ thống đã gửi hai lệnh thu tiền. Nếu yêu cầu cấm thu tiền trùng, chỉ kiểm tra trạng thái đơn là chưa đủ.

Một fake có thể không mô phỏng được lỗi database, transaction, concurrency hoặc eventual consistency. Khi rủi ro nằm ở những đặc tính này, cần integration/system test.

## 5. Interaction verification — kiểm chứng tương tác

Interaction verification kiểm tra component giao tiếp với collaborator như thế nào. Test có thể dùng mock hoặc spy để ghi nhận và xác minh lời gọi.

### 5.1. Các thuộc tính tương tác thường kiểm tra

- **Có gọi hay không:** một hành động bắt buộc có xảy ra không?
- **Đối số:** có gửi đúng amount, ID, currency, role hoặc payload không?
- **Số lần:** gọi một lần, không gọi hoặc retry theo giới hạn?
- **Thứ tự:** có phải xác thực trước khi ghi dữ liệu, hoặc ghi outbox trước khi phát message?
- **Điều kiện:** trong trường hợp invalid/unauthorized, có tránh gọi collaborator không?
- **Kết quả tương tác:** collaborator trả lỗi/timeout thì component xử lý ra sao?

### 5.2. Ví dụ: xác minh gọi payment gateway đúng cách

Giả sử yêu cầu quy định khi tạo đơn hợp lệ, service gửi yêu cầu authorize với tổng tiền, currency và idempotency key.

```python
from unittest.mock import Mock


class PaymentGateway:
    def authorize(self, amount, currency, idempotency_key):
        raise NotImplementedError


class PaymentService:
    def __init__(self, gateway):
        self.gateway = gateway

    def authorize_order(self, order_id, amount):
        return self.gateway.authorize(
            amount=amount,
            currency="VND",
            idempotency_key=order_id,
        )


def test_authorize_order_calls_gateway_with_contract_values():
    gateway = Mock(spec=PaymentGateway)
    gateway.authorize.return_value = {"status": "PENDING"}
    service = PaymentService(gateway)

    result = service.authorize_order("ORD-100", 200_000)

    assert result == {"status": "PENDING"}
    gateway.authorize.assert_called_once_with(
        amount=200_000,
        currency="VND",
        idempotency_key="ORD-100",
    )
```

Test xác minh service đã gửi đúng thông tin tới collaborator theo contract. Nó không chứng minh:

- Gateway thật nhận request.
- Gateway xử lý thanh toán thành công.
- Network/TLS/authentication hoạt động.
- Giao dịch đã được ghi nhận ở hệ thống bên ngoài.

Những điều đó cần bằng chứng từ contract/integration test hoặc môi trường sandbox được kiểm soát.

### 5.3. Ví dụ: xác minh không gọi gateway khi dữ liệu không hợp lệ

```python
from unittest.mock import Mock
import pytest


class Checkout:
    def __init__(self, gateway):
        self.gateway = gateway

    def pay(self, amount):
        if amount <= 0:
            raise ValueError("Amount must be positive")
        return self.gateway.authorize(
            amount=amount,
            currency="VND",
            idempotency_key="checkout-1",
        )


def test_invalid_amount_does_not_call_gateway():
    gateway = Mock()
    checkout = Checkout(gateway)

    with pytest.raises(ValueError):
        checkout.pay(0)

    gateway.authorize.assert_not_called()
```

Ở đây, việc không gọi gateway là một phần quan trọng của yêu cầu: request không hợp lệ không được tạo tác động thanh toán. Nếu chỉ kiểm tra ValueError mà không xác minh collaborator, component vẫn có thể gọi gateway trước rồi mới báo lỗi.

### 5.4. Interaction verification phù hợp khi nào?

- Lời gọi bên ngoài là tác động nghiệp vụ cần xảy ra.
- Một collaborator nhạy cảm không được gọi trong điều kiện nhất định.
- Đối số, định danh hoặc payload phải khớp contract.
- Retry, idempotency hoặc thứ tự giao tiếp có ý nghĩa.
- Kết quả cuối không thể cho biết một tác động phụ đã xảy ra hay chưa.
- Muốn xác minh component phối hợp đúng với collaborator tại ranh giới của nó.

Ví dụ:

- Gửi email xác nhận sau khi giao dịch đạt trạng thái phù hợp.
- Không gửi lệnh thu tiền khi đơn không hợp lệ.
- Phát event với đúng order ID và schema version.
- Gọi audit logger cho thao tác nhạy cảm.
- Gửi request với idempotency key để hạn chế tác động trùng.

## 6. So sánh trực tiếp hai cách xác minh

| Khía cạnh | State verification | Interaction verification |
| --- | --- | --- |
| Trọng tâm | Kết quả và trạng thái sau hành động | Giao tiếp với collaborator |
| Câu hỏi chính | Hệ thống kết thúc ở trạng thái nào? | Component đã gọi gì, khi nào và với dữ liệu nào? |
| Công cụ thường dùng | Fake, stub, repository, kết quả trả về | Mock, spy, call recorder |
| Bằng chứng | Giá trị, object state, bản ghi, bất biến | Call count, arguments, order, absence of call |
| Điểm mạnh | Gắn với hành vi quan sát được, thường ít phụ thuộc implementation | Phát hiện thiếu/sai tác động phụ hoặc giao tiếp |
| Rủi ro | Có thể bỏ sót tác động trung gian hoặc lời gọi trùng | Dễ overspecify và gắn chặt test với cách triển khai |
| Phù hợp | Quy tắc domain và hậu điều kiện | Hợp đồng tương tác và side effect |

Hai cách không loại trừ nhau. Một test có thể kiểm tra trạng thái cuối và một tương tác bắt buộc, nhưng chỉ nên làm vậy khi cả hai đều là phần có ý nghĩa của yêu cầu và test vẫn dễ hiểu.

## 7. Chọn cách xác minh theo bản chất yêu cầu

Hãy bắt đầu từ claim cần chứng minh:

| Claim cần chứng minh | Cách ưu tiên | Có thể bổ sung |
| --- | --- | --- |
| Hàm tính tổng trả kết quả đúng | State/output | Property-based hoặc boundary tests |
| Đơn được lưu với trạng thái đúng | State | Integration test với DB thật |
| Gateway nhận đúng số tiền và idempotency key | Interaction | Contract/integration test |
| Người không có quyền không xem được dữ liệu | State/security outcome | Interaction/audit nếu có yêu cầu |
| Không gửi email khi đơn bị từ chối | Interaction | State: không có notification record |
| Callback lặp không tạo khoản thu logic trùng | State/invariant | Interaction: retry hoặc event theo contract |
| Message được ghi vào outbox cùng transaction | State và persistence | Integration test xác minh transaction |
| Một thao tác phát đúng event schema | Interaction/payload | Contract test với consumer |

### 7.1. Khi kết quả đủ để chứng minh hành vi

Nếu yêu cầu chỉ nói “hàm trả tổng tiền chính xác”, state/output verification thường là đủ. Kiểm tra rằng hàm gọi helper A rồi helper B không tăng giá trị nếu cách phối hợp nội bộ có thể thay đổi mà kết quả vẫn đúng.

### 7.2. Khi tương tác chính là hợp đồng

Nếu yêu cầu nói “khi đơn được xác nhận, hệ thống phải phát event OrderConfirmed”, chỉ kiểm tra trạng thái đơn là chưa đủ. Cần xác minh event được tạo với payload và định danh đúng ở ranh giới phù hợp.

### 7.3. Khi cần cả hai

Nếu yêu cầu nói “sau khi giữ hàng thành công, đơn chuyển sang CONFIRMED và phát event”, có ít nhất hai claim:

- State: đơn được lưu ở trạng thái CONFIRMED sau khi giữ hàng thành công.
- Interaction: event được phát đúng theo contract.

Nếu giữ hàng thất bại:

- State: đơn không được xác nhận.
- Interaction: event OrderConfirmed không được phát.

Có thể kiểm tra trong một test nếu setup rõ và test không quá nhiều trách nhiệm; cũng có thể tách thành các test riêng để failure dễ chẩn đoán.

## 8. Ví dụ xuyên suốt: checkout và thanh toán

Giả sử một Checkout Service nhận yêu cầu đặt hàng, kiểm tra tồn kho, lưu đơn ở trạng thái chờ thanh toán và gọi Payment Gateway.

Yêu cầu minh họa:

1. Đơn hợp lệ được lưu ở trạng thái PENDING_PAYMENT.
2. Payment Gateway được gọi với đúng số tiền và currency.
3. Nếu tồn kho không đủ, đơn không được xác nhận và gateway không được gọi.
4. Một request logic có idempotency key ổn định.

### 8.1. State verification cho đơn hợp lệ

Fake repository giúp quan sát trạng thái được lưu:

```python
class FakeOrderRepository:
    def __init__(self):
        self.items = {}

    def save(self, order):
        self.items[order.order_id] = order

    def get(self, order_id):
        return self.items.get(order_id)


def test_valid_checkout_saves_pending_order(
    checkout_service, fake_order_repository
):
    result = checkout_service.create(
        order_id="ORD-200",
        unit_price=75_000,
        quantity=2,
    )

    saved = fake_order_repository.get("ORD-200")
    assert result.order_id == "ORD-200"
    assert saved.total == 150_000
    assert saved.status == "PENDING_PAYMENT"
```

Fixture checkout_service trong ví dụ được giả định đã cấu hình với fake repository. Test này xác minh trạng thái đơn trong phạm vi component.

### 8.2. Interaction verification cho payment gateway

```python
from unittest.mock import Mock


def test_valid_checkout_requests_payment(
    checkout_service, payment_gateway
):
    payment_gateway.authorize = Mock(return_value={"status": "PENDING"})

    checkout_service.create(
        order_id="ORD-200",
        unit_price=75_000,
        quantity=2,
    )

    payment_gateway.authorize.assert_called_once_with(
        amount=150_000,
        currency="VND",
        idempotency_key="ORD-200",
    )
```

Test này xác minh giao tiếp với gateway. Nó không thay thế test state cho đơn hoặc test tích hợp với sandbox.

### 8.3. Interaction verification khi tồn kho không đủ

```python
from unittest.mock import Mock
import pytest


def test_insufficient_stock_does_not_request_payment(
    checkout_service, inventory_gateway, payment_gateway
):
    inventory_gateway.reserve = Mock(return_value=False)
    payment_gateway.authorize = Mock()

    with pytest.raises(ValueError, match="Insufficient stock"):
        checkout_service.create(
            order_id="ORD-201",
            unit_price=75_000,
            quantity=2,
        )

    payment_gateway.authorize.assert_not_called()
```

Nếu yêu cầu còn quy định không có đơn CONFIRMED hoặc không tạo reservation một phần, hãy kiểm tra thêm state. Không gọi payment gateway là bằng chứng tương tác; nó chưa chứng minh repository không lưu đơn sai.

## 9. Xác minh số lần gọi, đối số và thứ tự

Interaction verification có thể kiểm tra nhiều thuộc tính. Chỉ dùng thuộc tính được contract hoặc rủi ro yêu cầu.

### 9.1. Số lần gọi

Ví dụ:

- Một lần tạo đơn logic gửi một yêu cầu authorize.
- Một request invalid không gọi gateway.
- Retry có giới hạn theo chính sách.

Không nên mặc định “mỗi hàm chỉ được gọi đúng một lần”. Một collaborator có thể được gọi nhiều lần hợp lệ để đọc dữ liệu hoặc retry. Số lần gọi phải xuất phát từ yêu cầu.

### 9.2. Đối số

Xác minh các giá trị có ý nghĩa:

- order ID hoặc correlation ID.
- amount và currency.
- idempotency key.
- tenant/customer ID.
- event type và schema version.
- trạng thái hoặc metadata được contract yêu cầu.

Tránh kiểm tra toàn bộ object nội bộ nếu chỉ một vài trường thuộc contract. Assertion quá chặt khiến test fail khi thêm một field không ảnh hưởng hành vi.

### 9.3. Thứ tự tương tác

Thứ tự chỉ quan trọng khi nó làm thay đổi tính đúng:

- Xác thực quyền trước khi đọc dữ liệu nhạy cảm.
- Giữ hàng thành công trước khi xác nhận đơn.
- Ghi outbox trong cùng transaction với thay đổi trạng thái.
- Kiểm tra chữ ký callback trước khi cập nhật trạng thái thanh toán.

Nếu hai lời gọi độc lập có thể xảy ra theo thứ tự khác nhau mà kết quả vẫn hợp lệ, không nên assert thứ tự cụ thể. Làm vậy sẽ ràng buộc test vào lịch thực thi không được cam kết.

### 9.4. Xác minh không có tương tác

Không gọi collaborator cũng có thể là một hành vi quan trọng:

- Không gọi payment gateway khi validation fail.
- Không gửi email khi giao dịch bị từ chối.
- Không phát event thành công khi transaction rollback.
- Không truy cập dữ liệu tenant khác.

Test cần xác minh đúng ranh giới. Ví dụ, kiểm tra không gọi một mock gateway chưa chứng minh không có một đường code khác gọi gateway thật; integration/security test có thể cần bổ sung.

## 10. Tránh overspecification và test gắn chặt implementation

**Overspecification** xảy ra khi test áp đặt nhiều chi tiết tương tác hơn yêu cầu cần bảo vệ. Test có thể fail sau một refactor hợp lệ dù hành vi bên ngoài không đổi.

### 10.1. Ví dụ kiểm tra chi tiết nội bộ không cần thiết

Một test của PricingService yêu cầu:

1. Gọi helper load tax rate đúng một lần.
2. Gọi helper normalize address trước helper calculate tax.
3. Gọi logger đúng một lần với chuỗi nội bộ.
4. Gọi repository theo một thứ tự cố định.

Nếu contract chỉ yêu cầu tổng tiền và thuế đúng, những kỳ vọng trên có thể không cần thiết. Developer có thể thay thuật toán hoặc cache mà kết quả vẫn đúng; test khi đó tạo false positive.

### 10.2. Nguyên tắc giảm overspecification

- Xác minh hành vi quan sát được hoặc hợp đồng tại ranh giới.
- Chỉ assert tương tác có ý nghĩa nghiệp vụ, bảo mật hoặc vận hành.
- Không kiểm tra lời gọi private helper chỉ vì có thể mock.
- Không khóa thứ tự nếu thứ tự không được yêu cầu.
- Không assert toàn bộ payload nếu contract chỉ quy định một phần.
- Ưu tiên fake/state verification khi kết quả đủ chứng minh.
- Tách test khi một test phải kiểm tra quá nhiều tương tác không liên quan.

### 10.3. Mock không phải mặc định tốt hơn fake

Mock rất hữu ích để kiểm tra giao tiếp, nhưng nhiều mock có thể khiến test phản ánh cấu trúc class hơn là hành vi. Fake đơn giản đôi khi tạo test dễ hiểu hơn vì test quan sát kết quả qua một API giống dependency thật.

Chọn test double theo mục tiêu:

- Stub: kiểm soát phản hồi đầu vào.
- Fake: quan sát trạng thái với implementation đơn giản.
- Mock: xác minh tương tác có ý nghĩa.
- Spy: ghi lại tương tác khi muốn kiểm tra sau.

## 11. Spy và ghi nhận tương tác mà không áp đặt quá sớm

Spy ghi lại lời gọi thực tế để assertion thực hiện sau hành động. Nó hữu ích khi muốn kiểm tra một số tương tác mà không cần khai báo tất cả kỳ vọng trước.

Ví dụ:

```python
class RecordingNotifier:
    def __init__(self):
        self.sent = []

    def send(self, recipient, template, data):
        self.sent.append({
            "recipient": recipient,
            "template": template,
            "data": data,
        })


def test_paid_order_records_confirmation_notification(
    order_service, recording_notifier
):
    order_service.mark_paid("ORD-300")

    assert len(recording_notifier.sent) == 1
    message = recording_notifier.sent[0]
    assert message["recipient"] == "buyer@example.test"
    assert message["template"] == "payment-confirmed"
```

RecordingNotifier là một test double có vai trò spy/recorder. Test xác minh một thông báo được ghi nhận với recipient và template phù hợp. Nó không chứng minh email thật đã được gửi hoặc tới hộp thư. Điều đó cần integration test hoặc xác minh provider/sandbox.

## 12. Kết hợp state và interaction trong cùng một test

Kết hợp có ích khi hai khía cạnh cùng thuộc một yêu cầu và một test có thể diễn đạt rõ:

- State xác minh kết quả nghiệp vụ.
- Interaction xác minh tác động phụ bắt buộc hoặc bị cấm.

Ví dụ, khi đơn bị từ chối do hết hàng:

1. State: đơn không ở trạng thái CONFIRMED.
2. State: không có reservation hợp lệ được tạo.
3. Interaction: payment gateway không được gọi.
4. Interaction: event OrderConfirmed không được phát.

Tuy nhiên, nếu một test kiểm tra quá nhiều chi tiết, nên tách:

- Test domain/service cho trạng thái.
- Test orchestration cho tương tác collaborator.
- Integration test cho transaction/outbox/gateway contract.

Một test thất bại nên chỉ ra rõ claim nào không đạt, tránh một failure kéo theo nhiều assertion không liên quan.

## 13. Tương tác bất đồng bộ, retry và idempotency

Các hệ thống dùng queue, event hoặc callback cần phân biệt lời gọi được thực hiện với tác động cuối cùng đã xảy ra.

### 13.1. Gửi message không đồng nghĩa consumer đã xử lý

Mock queue xác minh producer gọi publish với payload đúng. Nó không chứng minh:

- Broker đã nhận và lưu message.
- Consumer đã nhận message.
- Consumer xử lý thành công.
- Message không bị xử lý lặp.
- Trạng thái cuối của domain đúng.

Để kiểm tra sâu hơn, cần integration test với broker phù hợp, consumer test hoặc system test.

### 13.2. Retry không luôn có nghĩa gọi đúng một lần

Một request có thể được gửi lại do timeout. Hệ thống có thể thực hiện nhiều lần giao tiếp nhưng vẫn phải bảo đảm một tác động nghiệp vụ logic theo idempotency policy.

Vì vậy cần phân biệt:

- Số lần client gọi service.
- Số lần service gọi collaborator.
- Số message được broker nhận.
- Số lần consumer xử lý.
- Số tác động nghiệp vụ cuối cùng.

Không dùng một assertion call count để kết luận “không thể thanh toán trùng” nếu rủi ro nằm ở gateway hoặc database. Cần xác minh idempotency key và trạng thái giao dịch bằng integration/system test.

### 13.3. Eventual consistency

Nếu trạng thái được cập nhật bất đồng bộ, state verification cần chờ theo điều kiện và thời hạn được định nghĩa. Không nên đọc ngay rồi kết luận fail nếu hệ thống cho phép độ trễ trong SLA. Cũng không nên chờ vô hạn hoặc dùng sleep cố định không có căn cứ.

## 14. Chọn test level và test double

Test double không thay thế mọi cấp độ kiểm thử. Mỗi cấp cung cấp loại bằng chứng khác nhau:

| Cấp độ | Cách dùng double | Bằng chứng chính | Giới hạn |
| --- | --- | --- | --- |
| Unit | Stub/fake/mock collaborator để cô lập logic | Quy tắc, output, state và tương tác cục bộ | Không chứng minh tích hợp thật |
| Component integration | Một số dependency thật, một số sandbox/fake có kiểm soát | Contract và phối hợp trong phạm vi component | Cần ghi rõ dependency nào được thay |
| System integration | Sandbox/provider hoặc test endpoint | Giao tiếp qua ranh giới hệ thống | Sandbox có thể khác production |
| System | Hệ thống tích hợp, có thể dùng simulator cho dependency không an toàn | Luồng end-to-end và hậu điều kiện | Không chứng minh mọi biến thể production |
| Acceptance | Môi trường và dữ liệu đại diện nhiệm vụ người dùng | Mức phù hợp với nhu cầu và tiêu chí chấp nhận | Không thay thế xác minh kỹ thuật nội bộ |

Nếu một unit test dùng mock Payment Gateway pass, chỉ có thể kết luận component gửi đúng lời gọi theo kỳ vọng của mock. Không được báo “đã xác minh thanh toán với provider”.

## 15. Cách thiết kế test dễ bảo trì

### 15.1. Bắt đầu từ claim

Viết rõ claim cần chứng minh trước khi chọn mock:

- “Tổng tiền sau giảm giá được tính đúng.”
- “Gateway nhận đúng số tiền và currency.”
- “Đơn không được xác nhận khi giữ hàng thất bại.”
- “Một callback lặp không tạo thêm giao dịch logic.”

Sau đó chọn state, interaction hoặc cả hai.

### 15.2. Đặt tên test theo hành vi

Tên test nên mô tả điều kiện và kết quả:

- test_creates_pending_order_for_valid_checkout
- test_requests_payment_with_order_amount
- test_does_not_request_payment_when_stock_is_insufficient
- test_duplicate_callback_does_not_create_second_payment

Tên trên là ví dụ; quy ước dự án có thể khác.

### 15.3. Giữ arrange-act-assert rõ ràng

- **Arrange:** thiết lập dữ liệu, trạng thái ban đầu và test doubles.
- **Act:** gọi một hành động chính.
- **Assert:** kiểm tra state và/hoặc interaction gắn với claim.

Nếu test cần nhiều hành động không liên quan, cân nhắc tách để mỗi test có một mục tiêu rõ.

### 15.4. Dùng test double có contract nhỏ

Interface nhỏ giúp test doubles dễ hiểu và giảm kỳ vọng không cần thiết. Tránh mock cả một object lớn với hàng chục method khi test chỉ cần một hành vi.

### 15.5. Không để mock thay thế oracle

Mock có thể được cấu hình để trả “thành công”, nhưng đó không phải bằng chứng nghiệp vụ đúng. Expected result phải đến từ requirement, contract hoặc quy tắc được phê duyệt; mock chỉ tạo điều kiện để test kiểm tra component.

## 16. Sai lầm thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ kiểm tra state trong khi side effect là yêu cầu | Bỏ sót việc không gửi event/thanh toán/thông báo | Thêm interaction assertion ở ranh giới phù hợp |
| Chỉ kiểm tra mock được gọi | Không biết trạng thái nghiệp vụ cuối có đúng không | Kiểm tra state/hậu điều kiện |
| Mock mọi collaborator | Test gắn chặt implementation và bỏ lỡ lỗi tích hợp | Dùng fake hoặc dependency thật ở nơi phù hợp |
| Assert mọi lời gọi private helper | Refactor hợp lệ làm test fail | Chỉ kiểm tra contract/tương tác có ý nghĩa |
| Assert thứ tự không được quy định | Tạo test brittle | Chỉ kiểm tra thứ tự khi yêu cầu cần |
| Tin rằng call count một lần chứng minh exactly-once | Bỏ qua retry, broker và tác động bên ngoài | Xác minh idempotency và state ở cấp tích hợp |
| Dùng fake repository để tuyên bố DB transaction đúng | Diễn giải quá phạm vi | Bổ sung integration test với DB phù hợp |
| Mock trả response quá lý tưởng | Bỏ sót timeout, lỗi, pending và callback lặp | Thiết kế phản hồi theo các trạng thái trong contract |
| Kết hợp quá nhiều assertion không liên quan | Khó biết claim nào fail | Tách test theo hành vi |
| Kiểm tra interaction không có trong yêu cầu | Cản trở thay đổi implementation hợp lệ | Review lại oracle và mục tiêu test |

## 17. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Chọn state hay interaction

Yêu cầu: sau khi cập nhật hồ sơ thành công, API trả về tên mới khi đọc lại.

**Câu hỏi:** Nên ưu tiên cách xác minh nào?

**Đáp án gợi ý:** State verification: đọc lại hồ sơ và xác minh tên mới. Có thể thêm integration test với persistence thật. Không cần kiểm tra một helper nội bộ được gọi bao nhiêu lần nếu yêu cầu không quy định.

### Bài tập 2 — Tác động phụ bắt buộc

Yêu cầu: khi đơn được xác nhận, hệ thống phải phát event OrderConfirmed.

**Câu hỏi:** Chỉ kiểm tra đơn có trạng thái CONFIRMED có đủ không?

**Đáp án gợi ý:** Chưa. Cần interaction verification hoặc kiểm tra outbox/event store để xác minh event được tạo đúng schema và order ID. Nếu yêu cầu bảo đảm transaction, cần integration test xác minh trạng thái và outbox nhất quán.

### Bài tập 3 — Không gọi collaborator

Yêu cầu: số tiền bằng 0 không được gửi tới payment gateway.

**Câu hỏi:** Cần xác minh điều gì?

**Đáp án gợi ý:** Kiểm tra validation/kết quả theo oracle và xác minh gateway không được gọi. Nếu hệ thống có chính sách miễn phí, cần làm rõ luồng đó có bỏ qua payment hay dùng một phương thức xác nhận khác.

### Bài tập 4 — Overspecification

Test kiểm tra service gọi logger, mapper, validator và repository theo một thứ tự cố định, dù requirement chỉ yêu cầu trả về hồ sơ đã cập nhật.

**Câu hỏi:** Test có rủi ro gì?

**Đáp án gợi ý:** Test ràng buộc implementation và có thể fail sau refactor hợp lệ. Ưu tiên state verification trên hồ sơ trả về/lưu đúng; chỉ giữ interaction assertion nếu thứ tự hoặc lời gọi là một phần của contract.

### Bài tập 5 — Retry và idempotency

Một client gửi request thanh toán, timeout rồi retry cùng idempotency key. Mock gateway được gọi hai lần.

**Câu hỏi:** Có thể kết luận sản phẩm thu tiền hai lần không?

**Đáp án gợi ý:** Không. Hai lần gọi không tự chứng minh hai tác động tài chính. Cần kiểm tra contract idempotency, phản hồi của gateway và trạng thái giao dịch cuối; integration test với sandbox hoặc simulator phù hợp.

### Bài tập 6 — Fake repository

Một test dùng fake repository và xác minh đơn được lưu đúng.

**Câu hỏi:** Có thể kết luận database production sẽ lưu đúng không?

**Đáp án gợi ý:** Không. Test chứng minh logic tương tác với fake và trạng thái trong fake. Cần integration test với database/driver/schema phù hợp để kiểm tra query, transaction, constraint và migration.

### Bài tập 7 — Kết hợp hai cách

Yêu cầu: nếu giữ hàng thành công, đơn được xác nhận và event được phát; nếu giữ hàng thất bại, đơn không được xác nhận và không phát event thành công.

**Câu hỏi:** Nêu state và interaction assertions cho hai nhánh.

**Đáp án gợi ý:**

- Thành công: state đơn CONFIRMED; interaction event OrderConfirmed được phát với order ID đúng.
- Thất bại: state không CONFIRMED và reservation theo chính sách không còn; interaction event OrderConfirmed không được phát.
- Bổ sung integration test nếu cần xác minh transaction/outbox hoặc dependency thật.

### Bài tập 8 — Chọn test double

Test cần cung cấp response timeout giả lập từ Inventory Gateway để kiểm tra Checkout Service xử lý.

**Câu hỏi:** Nên dùng loại double nào?

**Đáp án gợi ý:** Stub hoặc mock được cấu hình để trả/raise timeout. Nếu chỉ cần kiểm tra trạng thái và kết quả của Checkout Service, stub là đủ. Nếu cần xác minh retry hoặc không gọi một collaborator khác, dùng mock/spy cho tương tác liên quan.

## 18. Checklist chọn cách xác minh

### Trước khi viết test

- [ ] Claim hoặc hành vi cần chứng minh đã rõ.
- [ ] Oracle và expected result có nguồn đáng tin.
- [ ] Đã xác định state/hậu điều kiện có thể quan sát.
- [ ] Đã xác định side effect hoặc tương tác nào là một phần của yêu cầu.
- [ ] Đã chọn test double theo mục tiêu, không theo thói quen.

### Khi dùng state verification

- [ ] Trạng thái được đọc qua giao diện phù hợp.
- [ ] Assertion kiểm tra kết quả và bất biến có ý nghĩa.
- [ ] Fake/stub không bị diễn giải như bằng chứng cho dependency thật.
- [ ] Đã xem xét tác động phụ mà trạng thái cuối không thể cho biết.

### Khi dùng interaction verification

- [ ] Lời gọi được kiểm tra thuộc contract hoặc rủi ro cần bảo vệ.
- [ ] Đối số, số lần và thứ tự chỉ được assert khi có căn cứ.
- [ ] Đã tránh kiểm tra chi tiết private/helper không cần thiết.
- [ ] Mock/spy không bị xem là bằng chứng provider thật đã xử lý.

### Khi kết hợp

- [ ] State và interaction đại diện cho các claim rõ ràng.
- [ ] Test không có quá nhiều trách nhiệm.
- [ ] Failure chỉ ra được assertion/claim không đạt.
- [ ] Cấp độ integration/system bổ sung được xác định khi cần.

---

## Ghi nhớ

**State verification** kiểm tra kết quả hoặc trạng thái có thể quan sát sau hành động; **interaction verification** kiểm tra component giao tiếp với collaborator như thế nào. State phù hợp khi kết quả nghiệp vụ là điều cần chứng minh; interaction phù hợp khi lời gọi, đối số, số lần, thứ tự hoặc việc không gọi là một phần của contract. Fake và stub thường giúp tạo điều kiện/quan sát state; mock và spy giúp ghi nhận tương tác. Hai cách có thể kết hợp khi yêu cầu đòi hỏi cả hậu điều kiện lẫn side effect. Hãy tránh mock quá mức, không assert chi tiết implementation không được cam kết và không diễn giải test double vượt phạm vi. **Chọn cách xác minh từ claim và rủi ro cần bảo vệ, không chọn chỉ vì framework cung cấp một hàm mock tiện dụng.**
