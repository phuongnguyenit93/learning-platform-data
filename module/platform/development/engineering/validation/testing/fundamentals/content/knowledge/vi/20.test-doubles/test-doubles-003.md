# Stub: cung cấp phản hồi đã chuẩn bị

Một dịch vụ đặt chỗ cần gọi hệ thống thanh toán để xác nhận giao dịch. Khi kiểm thử logic đặt chỗ, nhóm có thể không muốn mỗi lần chạy đều gọi nhà cung cấp thanh toán thật: giao dịch có thể tốn phí, kết quả phụ thuộc mạng, sandbox có giới hạn hoặc hệ thống ngoài đang bảo trì. Thay vào đó, test có thể thay cổng thanh toán bằng một thành phần nhỏ luôn trả về phản hồi đã chuẩn bị: thanh toán thành công, thẻ bị từ chối, giao dịch đang chờ hoặc dịch vụ tạm thời không khả dụng.

Thành phần thay thế như vậy là **stub**. Stub cung cấp phản hồi được xác định trước để phần mềm được kiểm thử có thể tiếp tục xử lý trong một tình huống có kiểm soát. Người kiểm thử chủ động chọn phản hồi, thực thi luồng nghiệp vụ và quan sát kết quả của hệ thống.

Stub giúp cô lập dependency, làm cho test nhanh và lặp lại được, đồng thời cho phép kiểm tra những tình huống khó tái hiện với dịch vụ thật. Tuy nhiên, một stub trả lời đúng theo kịch bản không chứng minh ứng dụng tích hợp đúng với dịch vụ thật. Muốn kiểm tra hợp đồng, giao tiếp và hành vi thực tế của dependency, cần có các phép kiểm tra bổ sung ở cấp phù hợp.

Bài học thuộc chương **Thành phần thay thế** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào cách thiết kế và sử dụng stub có chủ đích, xác định phản hồi, quản lý trạng thái, viết expected result và hiểu giới hạn của bằng chứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích stub là gì và vai trò của nó trong kiểm thử phần mềm.
2. Phân biệt stub với mock, fake, spy và dummy ở mức mục đích sử dụng.
3. Xác định dependency nào nên được thay bằng stub và vì sao.
4. Thiết kế phản hồi đã chuẩn bị cho các nhánh thành công, từ chối, lỗi, timeout và dữ liệu biên.
5. Tạo stub tĩnh, stub theo request, stub trả chuỗi phản hồi và stub cho xử lý bất đồng bộ.
6. Tiêm stub qua dependency injection hoặc seam phù hợp mà không làm thay đổi logic nghiệp vụ cần kiểm tra.
7. Kiểm tra hành vi của hệ thống dựa trên expected result và oracle độc lập.
8. Nhận biết stub không mô phỏng đầy đủ dịch vụ thật và thiết kế kiểm thử tích hợp bổ sung.
9. Tránh các lỗi như stub quá dễ dãi, response sai hợp đồng, dùng chung trạng thái và kiểm tra sai mục tiêu.

## 1. Stub là gì?

**Stub** là một test double thay thế dependency bằng một thành phần cung cấp phản hồi đã được chuẩn bị cho tình huống kiểm thử. Test double là tên gọi chung cho đối tượng hoặc thành phần được dùng thay một dependency thật trong test.

Ví dụ, ứng dụng gọi PaymentGateway.authorize(amount, cardToken). Trong test, một stub có thể được cấu hình để:

- Trả về APPROVED với mã giao dịch giả.
- Trả về DECLINED với mã lý do đã định.
- Trả về PENDING để kiểm tra xử lý chờ.
- Ném lỗi kết nối để kiểm tra nhánh phục hồi.
- Trả timeout theo cách test harness hỗ trợ.

Ứng dụng nhận phản hồi từ stub thông qua cùng một interface hoặc hợp đồng mà dependency thật cung cấp. Test có thể kiểm tra trạng thái đơn hàng, thông báo hoặc kết quả nghiệp vụ mà ứng dụng tạo ra.

### 1.1. Ý nghĩa của “phản hồi đã chuẩn bị”

Phản hồi đã chuẩn bị là kết quả được người viết test lựa chọn trước khi chạy hoặc xác định bằng quy tắc rõ ràng trong stub. Nó không phụ thuộc vào dịch vụ ngoài ở thời điểm test.

Một phản hồi có thể gồm:

- Giá trị trả về, ví dụ mã giao dịch.
- Trạng thái nghiệp vụ, ví dụ APPROVED hoặc DECLINED.
- Metadata, ví dụ provider reference hoặc thời điểm.
- Dữ liệu lỗi có cấu trúc.
- Ngoại lệ được ném ra.
- Trạng thái hoặc chuỗi sự kiện theo thời gian.

Phản hồi cần đủ thực tế để phù hợp với hợp đồng mà ứng dụng sử dụng. Nếu ứng dụng mong đợi trường transaction_id nhưng stub chỉ trả status, test có thể thất bại vì stub sai. Nếu stub luôn trả một response đơn giản hơn hợp đồng thật, test có thể PASS nhưng không phát hiện ứng dụng xử lý sai payload thực tế.

### 1.2. Stub tác động vào đâu?

Stub thường thay một collaborator hoặc dependency ở ranh giới:

- HTTP client gọi dịch vụ ngoài.
- Repository truy cập database.
- Adapter gửi email hoặc SMS.
- Payment gateway.
- Clock/time provider.
- File storage.
- Message publisher hoặc consumer.
- Identity provider.

Stub không nên thay chính logic mà test đang muốn xác minh. Nếu mục tiêu là kiểm tra quy tắc tính tiền, hãy giữ logic tính tiền thật và chỉ stub nguồn tỷ giá hoặc cổng thanh toán nếu cần. Nếu stub luôn trả sẵn tổng tiền cuối cùng, test không còn kiểm tra được logic tính tiền của ứng dụng.

### 1.3. Stub không phải dữ liệu giả tùy tiện

Một stub tốt có cấu hình, phạm vi và mục tiêu rõ:

- Dependency nào đang được thay?
- Test condition nào cần phản hồi này?
- Phản hồi được tạo từ hợp đồng hoặc fixture nào?
- Kịch bản nào sẽ dùng stub?
- Trạng thái có được reset giữa các test không?
- Bằng chứng nào xác nhận hệ thống xử lý phản hồi đúng?

Một object được viết tạm để trả null hoặc một chuỗi ngẫu nhiên chưa chắc là stub hữu ích. Nếu response không đại diện cho tình huống có ý nghĩa, test có thể kiểm tra sai đường đi hoặc tạo lỗi giả.

## 2. Vì sao sử dụng stub?

### 2.1. Cô lập hệ thống khỏi dependency

Một test cho OrderService có thể cần kiểm tra quy tắc xác nhận đơn, nhưng không cần kiểm tra mạng, TLS, quota hay uptime của payment provider. Stub cho phép kiểm tra logic OrderService mà không phụ thuộc provider.

Việc cô lập có ích khi:

- Dependency ngoài không sẵn sàng hoặc không ổn định.
- Test cần chạy thường xuyên trong CI.
- Gọi dịch vụ thật tốn phí hoặc tạo side effect.
- Không có quyền truy cập môi trường thật.
- Cần kiểm tra phản hồi hiếm hoặc khó kích hoạt.
- Cần kiểm soát chính xác thời điểm hoặc thứ tự phản hồi.

### 2.2. Tạo kết quả lặp lại được

Nếu test phụ thuộc dịch vụ thật, cùng input có thể nhận kết quả khác nhau theo thời gian, tài khoản, quota, trạng thái mạng hoặc dữ liệu bên ngoài. Stub loại bỏ nhiều nguồn biến động này.

Ví dụ, test xử lý thanh toán DECLINED luôn nhận cùng mã lỗi và payload, nhờ đó expected có thể được đánh giá ổn định. Khi test thất bại, người kiểm thử có thể tập trung vào logic ứng dụng thay vì phải điều tra nhà cung cấp.

### 2.3. Kiểm tra tình huống khó tái hiện

Một dịch vụ ngoài có thể hiếm khi trả lỗi 503, timeout hoặc payload không đầy đủ. Stub giúp chủ động tạo các phản hồi đó để kiểm tra:

- Retry và backoff.
- Circuit breaker.
- Rollback hoặc compensation.
- Trạng thái PENDING.
- Xử lý dữ liệu không hợp lệ.
- Thông báo lỗi cho người dùng.
- Không tạo side effect trùng lặp.

Không cần chờ một dịch vụ thật gặp sự cố mới có thể kiểm tra nhánh lỗi.

### 2.4. Tăng tốc độ và giảm chi phí

Stub thường nhẹ hơn việc khởi tạo nhiều dependency thật. Nó có thể giúp test unit/component chạy nhanh, song song và ít cần hạ tầng. Tuy nhiên, lợi ích này chỉ có ý nghĩa khi nhóm vẫn duy trì kiểm thử tích hợp phù hợp để xác minh các ranh giới thật.

## 3. Phân biệt stub với các test double khác

Các thuật ngữ test double có thể được dùng hơi khác nhau giữa framework và nhóm. Cách phân biệt thực hành dưới đây tập trung vào mục đích chính.

| Loại | Mục đích chính | Ví dụ |
| --- | --- | --- |
| **Stub** | Cung cấp phản hồi đã chuẩn bị | Payment stub trả APPROVED |
| **Mock** | Đặt kỳ vọng và xác minh tương tác | Xác minh OrderService gọi authorize đúng số tiền |
| **Fake** | Có triển khai đơn giản nhưng hoạt động được | In-memory repository lưu và truy vấn bản ghi |
| **Spy** | Ghi nhận lời gọi/tham số để quan sát | Spy ghi số lần gửi notification |
| **Dummy** | Đối tượng placeholder được truyền vào nhưng không dùng | Truyền một context rỗng vào hàm không đọc context |

### 3.1. Stub và mock

Stub trả phản hồi để test quan sát kết quả của hệ thống. Mock thường được cấu hình kỳ vọng về tương tác: phương thức nào được gọi, gọi bao nhiêu lần, với tham số nào và có đúng thứ tự không.

Ví dụ:

- Stub: authorize trả APPROVED; test xác minh order chuyển sang CONFIRMED.
- Mock: xác minh authorize được gọi đúng một lần với amount 245000.

Một framework có thể cho phép cùng một object vừa trả dữ liệu vừa xác minh tương tác. Dù vậy, cần hiểu mục tiêu của assertion. Nếu test chỉ quan tâm kết quả nghiệp vụ, không nên buộc chặt các chi tiết gọi hàm nội bộ không thuộc hợp đồng.

### 3.2. Stub và fake

Fake có logic hoạt động đơn giản, ví dụ in-memory repository thực sự lưu object và cho phép truy vấn sau đó. Stub thường tập trung trả phản hồi đã định trước, không nhất thiết mô phỏng toàn bộ hành vi của dependency.

Ví dụ:

- Stub repository luôn trả danh sách hai đơn đã chuẩn bị.
- Fake repository nhận lệnh save, lưu vào dictionary trong bộ nhớ và trả kết quả khi query.

Fake phù hợp khi test cần nhiều thao tác đọc/ghi có trạng thái. Stub phù hợp khi test chỉ cần dependency trả một kết quả xác định.

### 3.3. Stub và spy

Spy quan sát tương tác thực tế bằng cách ghi lại lời gọi, tham số hoặc kết quả. Stub chủ yếu cung cấp phản hồi. Có thể kết hợp hai vai trò, nhưng hãy tách câu hỏi:

- Test cần một response có kiểm soát?
- Hay cần biết dependency đã được gọi như thế nào?

Không nên thêm spy chỉ để đếm mọi lời gọi nếu điều đó không liên quan tới yêu cầu hoặc rủi ro.

### 3.4. Chọn đúng loại double

| Mục tiêu kiểm thử | Lựa chọn thường phù hợp |
| --- | --- |
| Kiểm tra xử lý khi payment được chấp thuận | Stub |
| Kiểm tra ứng dụng gửi đúng amount và idempotency key | Mock hoặc spy |
| Kiểm tra nhiều thao tác trên repository đơn giản | Fake |
| Hàm cần một tham số bắt buộc nhưng không sử dụng | Dummy |
| Kiểm tra request/response thật giữa hai service | Integration test với dependency thật hoặc sandbox |

Không có quy tắc rằng mỗi test chỉ được dùng một loại. Nhưng nếu test có quá nhiều double, cần xem lại ranh giới kiểm thử và liệu phần mềm thực đang được kiểm tra có còn đủ logic hay không.

## 4. Xác định dependency cần stub

### 4.1. Bắt đầu từ test objective

Trước khi tạo stub, hãy viết rõ điều cần kiểm tra. Ví dụ:

> Khi payment provider xác nhận giao dịch thành công, OrderService lưu đơn ở trạng thái CONFIRMED và phát đúng một sự kiện OrderConfirmed.

Trong test này, payment provider là dependency cần điều khiển. OrderService, logic cập nhật trạng thái và logic tạo event vẫn phải là phần mềm thật đang được kiểm tra.

Nếu mục tiêu là kiểm tra adapter HTTP của payment provider, stub ở cấp OrderService có thể che khuất chính adapter cần test. Khi đó nên dùng provider sandbox hoặc một HTTP server giả có hợp đồng được xác định, để kiểm tra request/response ở ranh giới phù hợp.

### 4.2. Chọn seam hoặc interface

Seam là điểm mà test có thể thay cách một dependency được cung cấp mà không cần sửa logic nghiệp vụ. Các seam thường gặp:

- Constructor injection.
- Interface/port và adapter.
- Factory hoặc provider được cấu hình.
- HTTP client được truyền vào.
- Repository được truyền vào service.
- Clock hoặc scheduler abstraction.

Ví dụ:

~~~python
class PaymentGateway:
    def authorize(self, amount, idempotency_key):
        raise NotImplementedError


class OrderService:
    def __init__(self, payment_gateway, order_repository, event_publisher):
        self.payment_gateway = payment_gateway
        self.order_repository = order_repository
        self.event_publisher = event_publisher

    def place_order(self, order):
        payment = self.payment_gateway.authorize(
            order.total,
            order.idempotency_key,
        )
        if payment.status != "APPROVED":
            return "PAYMENT_REJECTED"
        self.order_repository.save(order.confirm())
        self.event_publisher.publish("OrderConfirmed", order.id)
        return "CONFIRMED"
~~~

Test có thể truyền payment stub vào constructor. OrderService vẫn chạy logic thật; chỉ cổng thanh toán được thay.

### 4.3. Tránh stub quá sâu

Nếu test thay cả OrderService, repository, domain rule, event publisher và controller bằng stub, phần còn lại có thể chỉ là một đoạn gọi qua lại không mang nhiều giá trị kiểm thử.

Nguyên tắc thực hành:

- Giữ phần logic mục tiêu là thật.
- Thay dependency ở ranh giới phù hợp.
- Chỉ thay các thành phần gây nhiễu hoặc nằm ngoài mục tiêu.
- Ghi rõ phần nào được giả lập và phần nào được thực thi thật.

## 5. Thiết kế phản hồi đã chuẩn bị

Một stub cần trả phản hồi đúng với tình huống và hợp đồng. Có thể chuẩn bị phản hồi tĩnh, phản hồi theo input hoặc chuỗi phản hồi.

### 5.1. Phản hồi thành công

Ví dụ payment provider trả:

~~~json
{
  "status": "APPROVED",
  "transaction_id": "txn-test-104",
  "amount": 245000,
  "currency": "VND"
}
~~~

Test cần xác minh OrderService dùng kết quả đó đúng cách: đơn được xác nhận, transaction reference được liên kết và event được phát theo yêu cầu. Không nên chỉ kiểm tra rằng stub đã trả APPROVED.

### 5.2. Phản hồi từ chối

~~~json
{
  "status": "DECLINED",
  "reason_code": "INSUFFICIENT_FUNDS",
  "transaction_id": null
}
~~~

Expected có thể là đơn không chuyển sang CONFIRMED, người dùng nhận thông báo phù hợp và không có event xác nhận đơn. Nếu hệ thống tạo trạng thái PAYMENT_FAILED, test cần kiểm tra đúng trạng thái đó.

### 5.3. Phản hồi đang chờ

~~~json
{
  "status": "PENDING",
  "transaction_id": "txn-test-pending-01",
  "retry_after_seconds": 10
}
~~~

PENDING khác DECLINED và APPROVED. Stub cho phép xác minh ứng dụng giữ đơn ở trạng thái chờ, không báo thành công sớm và tiếp tục xử lý theo cơ chế callback/polling đã thiết kế.

### 5.4. Lỗi kỹ thuật

Stub có thể trả:

- HTTP 503 Service Unavailable.
- HTTP 429 Too Many Requests.
- Connection refused.
- Read timeout.
- Invalid JSON.
- Payload thiếu trường bắt buộc.
- Certificate/handshake error trong môi trường mô phỏng.

Không gộp mọi lỗi thành một response chung. Các lỗi khác nhau có thể kích hoạt chính sách khác nhau: retry, backoff, circuit breaker, thông báo hoặc fail fast.

### 5.5. Dữ liệu biên và response không đầy đủ

Ví dụ:

- Amount bằng 0 hoặc vượt giới hạn.
- Currency không nằm trong danh sách hỗ trợ.
- Transaction ID rỗng.
- Status không thuộc enum.
- Field optional bị thiếu.
- Field bắt buộc có kiểu sai.
- Response quá lớn hoặc chứa dữ liệu ngoài hợp đồng.

Chỉ dùng payload không hợp lệ khi mục tiêu là kiểm tra khả năng phòng vệ của ứng dụng. Nếu stub luôn trả payload sai trong tất cả test, nó không còn đại diện cho dependency thông thường và sẽ làm nhiều test thất bại không liên quan.

### 5.6. Phản hồi cần gắn với nguồn hợp đồng

Response fixture nên được tạo từ API contract, schema, ví dụ được provider xác nhận hoặc test fixture đã review. Khi hợp đồng thay đổi, fixture và test liên quan cần được xem xét.

Không nên tự bịa field hoặc enum chỉ vì dễ viết. Một stub có response không giống dependency thật có thể làm test PASS giả, hoặc tạo defect giả do test double sai.

## 6. Các kiểu stub phổ biến

### 6.1. Static stub

Static stub luôn trả cùng một phản hồi đã chuẩn bị, không phụ thuộc input.

Ví dụ: mọi lời gọi authorize đều trả APPROVED. Kiểu này đơn giản và phù hợp khi test chỉ cần một nhánh cụ thể.

Hạn chế: nếu input thay đổi mà response không đổi, test có thể bỏ qua lỗi ứng dụng gửi sai amount, currency hoặc account reference.

### 6.2. Request-based stub

Request-based stub chọn phản hồi dựa trên dữ liệu request:

~~~python
class PaymentStub:
    def authorize(self, amount, idempotency_key):
        if amount <= 0:
            return {"status": "DECLINED", "reason_code": "INVALID_AMOUNT"}
        if amount > 10000000:
            return {"status": "DECLINED", "reason_code": "LIMIT_EXCEEDED"}
        return {
            "status": "APPROVED",
            "transaction_id": "txn-test-001",
            "amount": amount,
        }
~~~

Stub này linh hoạt hơn, nhưng điều kiện của nó phải rõ. Nếu logic stub tự tính toán phức tạp hoặc lặp lại logic của ứng dụng, test có thể trở nên khó hiểu và phụ thuộc vào một implementation thứ hai không được kiểm chứng.

### 6.3. Response mapping stub

Có thể khai báo bảng ánh xạ input hoặc key tới response:

| Request key | Response đã chuẩn bị |
| --- | --- |
| payment-success | APPROVED |
| payment-declined | DECLINED |
| payment-pending | PENDING |
| payment-unavailable | HTTP 503 |

Mapping làm cho kịch bản dễ đọc, dễ review và phù hợp với fixture theo test case.

### 6.4. Sequential stub

Sequential stub trả các phản hồi theo thứ tự lời gọi:

1. Lần đầu trả 503.
2. Lần thứ hai trả 503.
3. Lần thứ ba trả APPROVED.

Kiểu này hữu ích để kiểm tra retry/backoff. Tuy nhiên, cần reset bộ đếm giữa test và tránh dùng chung một stub có trạng thái cho các test chạy song song.

### 6.5. Stateful stub

Stateful stub giữ trạng thái nội bộ, ví dụ giao dịch chuyển từ PENDING sang APPROVED sau một lần poll. Nó có thể mô phỏng workflow hoặc callback.

Dùng stateful stub khi mục tiêu cần nhiều lần tương tác có quan hệ. Giữ state tối thiểu và công bố rõ chuyển trạng thái. Nếu stub mô phỏng quá nhiều quy tắc của provider, có thể tốt hơn khi dùng fake hoặc sandbox.

### 6.6. Stub cho thời gian và lịch

Clock stub trả thời điểm đã chuẩn bị, cho phép kiểm tra deadline, token expiry, lịch định kỳ và ngày chuyển tháng. Nó tránh test phụ thuộc thời gian thực.

Ví dụ: clock được cố định ở 23:59:59 UTC, test xác minh đơn nộp trước deadline; sau đó clock được tiến tới 00:00:01 UTC để kiểm tra hành vi sau hạn. Việc tiến thời gian phải qua abstraction được ứng dụng sử dụng, không thay đổi đồng hồ hệ điều hành của môi trường dùng chung.

## 7. Ví dụ: xây dựng payment stub cho OrderService

### 7.1. Interface của dependency

~~~python
class PaymentGateway:
    def authorize(self, amount, currency, idempotency_key):
        raise NotImplementedError
~~~

### 7.2. Stub có phản hồi cấu hình được

~~~python
class ConfigurablePaymentStub(PaymentGateway):
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error

    def authorize(self, amount, currency, idempotency_key):
        if self.error is not None:
            raise self.error
        return self.response
~~~

Stub này được cấu hình trước khi test chạy. Test thành công cung cấp response APPROVED; test lỗi cấu hình exception; test từ chối cung cấp DECLINED.

### 7.3. Test nhánh thành công

~~~python
def test_order_is_confirmed_when_payment_is_approved():
    payment_stub = ConfigurablePaymentStub(
        response={
            "status": "APPROVED",
            "transaction_id": "txn-test-104",
            "amount": 245000,
            "currency": "VND",
        }
    )
    repository = InMemoryOrderRepository()
    publisher = RecordingEventPublisher()
    service = OrderService(payment_stub, repository, publisher)

    result = service.place_order(sample_order(total=245000))

    assert result == "CONFIRMED"
    saved_order = repository.get("order-test-104")
    assert saved_order.status == "CONFIRMED"
    assert saved_order.payment_reference == "txn-test-104"
    assert publisher.events == [
        ("OrderConfirmed", "order-test-104")
    ]
~~~

Trong ví dụ, payment gateway là stub; repository có thể là fake; event publisher có thể là fake hoặc spy tùy mục tiêu. Test kiểm tra logic OrderService thực sự chạy. Các assertion dùng expected từ quy tắc nghiệp vụ và fixture đã chuẩn bị.

### 7.4. Test nhánh bị từ chối

~~~python
def test_declined_payment_does_not_confirm_order():
    payment_stub = ConfigurablePaymentStub(
        response={
            "status": "DECLINED",
            "reason_code": "INSUFFICIENT_FUNDS",
            "transaction_id": None,
        }
    )
    repository = InMemoryOrderRepository()
    publisher = RecordingEventPublisher()
    service = OrderService(payment_stub, repository, publisher)

    result = service.place_order(sample_order(total=245000))

    assert result == "PAYMENT_REJECTED"
    assert repository.confirmed_orders() == []
    assert publisher.events == []
~~~

Expected không chỉ là kết quả PAYMENT_REJECTED; nó còn xác minh đơn không được xác nhận và không phát event OrderConfirmed.

### 7.5. Test nhánh dependency lỗi

~~~python
def test_provider_unavailable_keeps_order_unconfirmed():
    payment_stub = ConfigurablePaymentStub(
        error=ConnectionError("provider unavailable")
    )
    repository = InMemoryOrderRepository()
    publisher = RecordingEventPublisher()
    service = OrderService(payment_stub, repository, publisher)

    result = service.place_order(sample_order(total=245000))

    assert result == "PAYMENT_TEMPORARILY_UNAVAILABLE"
    assert repository.confirmed_orders() == []
    assert publisher.events == []
~~~

Đây là mã minh họa; hệ thống thật có thể dùng exception type, result object hoặc async API khác. Test phải theo interface thực của module và chính sách lỗi đã được duyệt.

## 8. Stub cho API HTTP và dịch vụ bất đồng bộ

### 8.1. HTTP stub server

Khi test cần kiểm tra HTTP client hoặc adapter, có thể dùng một HTTP stub server ở endpoint thử. Server trả response theo route, method, header hoặc request body đã cấu hình.

Ví dụ kịch bản:

| Method/path | Điều kiện request | Response |
| --- | --- | --- |
| POST /payments | Amount hợp lệ, key K1 | 201 APPROVED |
| POST /payments | Key K2 | 402 DECLINED |
| POST /payments | Key K3 | 503 SERVICE_UNAVAILABLE |
| GET /payments/T1 | Transaction T1 | 200 PENDING |
| GET /payments/T1 | Sau khi test kích hoạt trạng thái hoàn tất | 200 APPROVED |

HTTP stub server phù hợp để kiểm tra serialization, headers, status mapping, timeout và retry ở ranh giới HTTP. Nó vẫn không chứng minh provider thật có cùng hành vi nếu fixture không được đối chiếu với contract.

### 8.2. Kiểm tra request và response riêng biệt

Với HTTP stub:

- Response stub trả dữ liệu đã chuẩn bị.
- Request capture có thể ghi lại method, path, headers và body.
- Assertion về request thuộc mục tiêu kiểm tra giao tiếp.
- Assertion về kết quả nghiệp vụ thuộc mục tiêu kiểm tra service.

Nếu cần xác minh ứng dụng gửi đúng header Authorization hoặc idempotency key, hãy dùng spy/request recorder hoặc mock expectation phù hợp. Đừng nhầm việc stub trả response với việc request đã đúng.

### 8.3. Stub cho queue và event

Có thể dùng stub publisher để trả kết quả publish đã chuẩn bị hoặc một fake queue để giữ message trong bộ nhớ. Test cần phân biệt:

- Ứng dụng đã yêu cầu publish.
- Broker đã nhận message.
- Consumer đã xử lý message.
- Trạng thái nghiệp vụ cuối đã được cập nhật.

Stub publisher trả success chỉ chứng minh service nhận được phản hồi từ double. Nó không chứng minh broker thật lưu message bền vững hoặc consumer thật xử lý đúng.

### 8.4. Callback và polling

Với quy trình bất đồng bộ, stub có thể mô phỏng:

- Callback đến ngay.
- Callback đến trễ.
- Callback lặp.
- Callback sai chữ ký hoặc thiếu trường.
- Poll trả PENDING nhiều lần rồi APPROVED.
- Không có callback trong thời hạn.

Expected phải nêu trạng thái trung gian, timeout và trạng thái cuối. Không nên dùng sleep cố định mà không có điều kiện chờ và giới hạn thời gian.

## 9. Stub cho lỗi, timeout và retry

### 9.1. Phân biệt các kiểu lỗi

| Tình huống stub | Điều cần kiểm tra |
| --- | --- |
| HTTP 400 | Ứng dụng xử lý request không hợp lệ hoặc lỗi client |
| HTTP 401/403 | Authentication/authorization và cách xử lý credential |
| HTTP 404 | Mapping tài nguyên không tồn tại |
| HTTP 409 | Conflict, duplicate hoặc trạng thái không phù hợp |
| HTTP 429 | Rate limit, Retry-After và backoff |
| HTTP 500/503 | Lỗi server hoặc dependency tạm thời |
| Connection refused | Xử lý không kết nối được |
| Timeout | Kết quả chưa rõ và chính sách retry/idempotency |
| Invalid payload | Validation và xử lý lỗi protocol |

Không phải lỗi nào cũng nên retry. Retry lỗi 400 thường không giúp ích; retry 429 có thể cần tuân thủ Retry-After; retry timeout cần xem liệu thao tác trước đã được xử lý hay chưa.

### 9.2. Retry không được tạo side effect trùng

Một test có thể cấu hình stub:

1. Lần đầu ném timeout sau khi mô phỏng trạng thái kết quả chưa rõ.
2. Lần tiếp theo trả transaction đã được chấp thuận cho cùng idempotency key.

Expected là ứng dụng không tạo hai đơn hoặc hai giao dịch. Nếu test chỉ kiểm tra cuối cùng có một response APPROVED mà không kiểm tra state và side effect, nó có thể bỏ sót lỗi lặp.

### 9.3. Timeout và thời gian

Stub có thể trì hoãn response trong một khoảng xác định để kiểm tra timeout. Cần tránh dùng delay quá dài khiến test suite chậm. Có thể dùng clock/scheduler giả hoặc cơ chế đồng bộ test thay vì chờ thực tế khi framework hỗ trợ.

Ghi rõ:

- Timeout của client.
- Delay do stub tạo.
- Số lần retry.
- Khoảng backoff.
- Tổng thời gian tối đa.
- Trạng thái cuối mong đợi.

### 9.4. Circuit breaker

Stub có thể liên tiếp trả 503 để kích hoạt circuit breaker. Test nên xác minh:

- Sau ngưỡng lỗi, circuit chuyển OPEN.
- Request tiếp theo không gọi dependency trong khoảng OPEN.
- Sau thời gian quy định, circuit chuyển HALF_OPEN.
- Kết quả probe quyết định CLOSED hoặc OPEN.
- Người dùng nhận phản hồi phù hợp.

Nếu cần xác minh số lần gọi dependency, dùng spy/mock hoặc request recorder bên cạnh stub. Bản thân phản hồi 503 không chứng minh circuit breaker đã ngăn request tiếp theo.

## 10. Thiết kế test case khi dùng stub

### 10.1. Các bước thiết kế

1. Xác định test objective và phần logic cần giữ thật.
2. Liệt kê dependency có thể làm nhiễu hoặc khó kiểm soát.
3. Chọn seam/interface để thay dependency.
4. Xác định response theo hợp đồng và test condition.
5. Chuẩn bị fixture cho success, negative, error và boundary.
6. Tiêm stub vào phần mềm được kiểm thử.
7. Thực thi hành động và thu actual từ hệ thống mục tiêu.
8. So sánh actual với expected độc lập.
9. Reset trạng thái double và cleanup fixture.
10. Ghi rõ phần dependency nào đã được thay và giới hạn của test.

### 10.2. Ma trận phản hồi

Ví dụ cho PaymentGateway:

| Test ID | Phản hồi stub | Expected của OrderService |
| --- | --- | --- |
| PAY-01 | APPROVED | Đơn CONFIRMED, lưu transaction reference |
| PAY-02 | DECLINED | Không xác nhận đơn, trả lỗi nghiệp vụ |
| PAY-03 | PENDING | Đơn chờ thanh toán, chưa phát event xác nhận |
| PAY-04 | HTTP 503 | Xử lý dependency tạm thời không sẵn sàng |
| PAY-05 | Timeout | Kết quả chưa rõ được xử lý theo idempotency policy |
| PAY-06 | Payload thiếu transaction_id | Từ chối response không hợp lệ và ghi nhận lỗi phù hợp |
| PAY-07 | APPROVED với amount khác request | Không chấp nhận dữ liệu không nhất quán theo contract |

### 10.3. Expected và actual

Không đặt expected bằng chính response của stub rồi chỉ so hai giá trị với nhau. Stub là input của tình huống, còn actual cần quan sát ở phần mềm đang được kiểm thử.

Ví dụ:

- Stub trả DECLINED.
- Actual: OrderService trả PAYMENT_REJECTED.
- Actual bổ sung: order không CONFIRMED, không phát OrderConfirmed.
- Expected: đúng các điều kiện trên theo quy tắc nghiệp vụ.

Nếu chỉ assertion rằng stub trả DECLINED, test không kiểm tra logic ứng dụng.

### 10.4. Test data và fixture

Fixture cần:

- Có tên mô tả kịch bản.
- Dùng ID giả và dữ liệu không nhạy cảm.
- Đúng schema/hợp đồng.
- Độc lập giữa các test khi cần.
- Có reset/teardown rõ ràng.
- Không chứa token, mật khẩu hoặc thông tin thanh toán thật.

Không chia sẻ một stateful stub giữa test song song nếu các test có thể làm thay đổi thứ tự phản hồi hoặc bộ đếm.

## 11. Rủi ro và giới hạn của stub

### 11.1. Stub có thể lệch hợp đồng thật

Nếu API provider thay đổi enum, field hoặc semantics nhưng stub vẫn giữ fixture cũ, test có thể tiếp tục PASS. Đây là rủi ro lớn của test double: nó có thể tạo một thế giới nhất quán nhưng khác hệ thống thật.

Giảm rủi ro bằng cách:

- Lấy fixture từ contract/version được duyệt.
- Có contract tests ở ranh giới.
- Chạy integration tests với sandbox hoặc dependency thật theo kế hoạch.
- Review fixture khi schema hoặc dependency version thay đổi.
- Theo dõi các field bắt buộc, enum và error semantics.

### 11.2. Stub quá dễ dãi

Stub luôn trả APPROVED, bất kể amount, currency hoặc idempotency key. Điều này có thể khiến ứng dụng gửi request sai mà test vẫn PASS.

Nếu request correctness là mục tiêu, cần kiểm tra request bằng mock/spy/recorder hoặc contract assertion. Stub response và request verification là hai nhiệm vụ khác nhau.

### 11.3. Stub mô phỏng quá nhiều logic

Một stub có hàng trăm dòng logic, state machine phức tạp và quy tắc nghiệp vụ riêng có thể trở thành một implementation thứ hai. Khi đó:

- Khó biết lỗi nằm ở app hay stub.
- Stub có thể có defect riêng.
- Test trở nên khó bảo trì.
- Logic stub có thể trùng với implementation cần kiểm tra.

Giữ stub đơn giản, rõ kịch bản và tập trung vào phản hồi dependency. Nếu cần mô phỏng hành vi có trạng thái phong phú, cân nhắc fake hoặc sandbox.

### 11.4. Stub không chứng minh tích hợp thật

Test dùng stub thường không kiểm tra:

- DNS, TLS, certificate và network routing.
- Authentication thật giữa service.
- Serialization/HTTP client tương thích với provider.
- Rate limit và quota thật.
- Persistence và delivery semantics của broker.
- Transaction hoặc consistency của dependency.

Hãy bổ sung contract/integration tests ở ranh giới có rủi ro cao. Không cần mọi test đều gọi dependency thật, nhưng phải biết phần nào đã được kiểm chứng ở đâu.

### 11.5. State leakage giữa test

Sequential hoặc stateful stub có thể giữ bộ đếm, trạng thái hoặc response queue. Nếu không reset, test sau có thể nhận response của test trước.

Biện pháp:

- Tạo instance stub riêng cho từng test.
- Reset trong setup/teardown.
- Không chia sẻ state mutable giữa worker/test song song.
- Dùng deterministic fixture.
- Nếu cố ý kiểm tra tương tác nhiều lần, ghi rõ thứ tự và expected.

### 11.6. Stub che giấu lỗi do setup

Nếu test thay quá nhiều dependency, có thể bỏ qua lỗi cấu hình hoặc wiring trong môi trường thật. Một unit test có stub đúng không chứng minh dependency injection ở production được cấu hình đúng.

Giữ một số integration/smoke checks để xác minh wiring, credentials reference, endpoint và contract ở môi trường phù hợp.

## 12. Stub trong các cấp độ kiểm thử

| Cấp độ | Cách dùng stub | Mục tiêu |
| --- | --- | --- |
| Unit | Thay collaborator trực tiếp | Kiểm tra logic nhỏ và nhánh phản hồi |
| Component | Thay dịch vụ ngoài component | Kiểm tra component trong ranh giới cô lập |
| Integration | Stub dịch vụ ngoài phạm vi, giữ các dependency cần kiểm tra thật | Kiểm tra một phần tích hợp có kiểm soát |
| System/E2E | Có thể stub dịch vụ bên thứ ba không nằm trong mục tiêu | Kiểm tra hành trình với giới hạn được ghi |
| Acceptance | Thường ưu tiên hành vi gần thực tế; stub chỉ dùng khi đã thống nhất | Xác nhận nhu cầu và tiêu chí chấp nhận |

Stub phổ biến ở unit/component test. Ở integration/system/acceptance, việc dùng stub cần cân nhắc mục tiêu: nếu cần chứng minh tích hợp với provider thật, stub provider sẽ làm mất bằng chứng đó.

### 12.1. Stub trong CI

Stub có thể giúp CI chạy nhanh và ổn định:

- Không cần gọi dịch vụ ngoài trong mỗi pull request.
- Tạo được nhánh lỗi hiếm.
- Chạy song song với fixture độc lập.
- Giảm chi phí và rủi ro side effect.

Tuy nhiên, CI nên có các tầng kiểm tra phù hợp: unit/component với stub, contract tests, integration tests định kỳ hoặc theo release, và smoke checks cho cấu hình triển khai.

## 13. Ví dụ xuyên suốt: gửi thông báo khi học viên nộp bài

### 13.1. Bối cảnh

SubmissionService nhận bài nộp, lưu bản ghi và yêu cầu NotificationGateway gửi email xác nhận. Mục tiêu của test là kiểm tra SubmissionService xử lý đúng kết quả gửi thông báo.

Dependency cần thay: NotificationGateway. Phần giữ thật: SubmissionService và quy tắc tạo trạng thái bản nộp.

### 13.2. Kịch bản phản hồi

| Scenario | Stub response | Expected |
| --- | --- | --- |
| Gửi thành công | ACCEPTED, message_id giả | Bản nộp được lưu; trạng thái notification được ghi nhận theo policy |
| Nhà cung cấp từ chối | REJECTED, reason INVALID_RECIPIENT | Bản nộp vẫn được lưu nếu nghiệp vụ cho phép; notification ghi lỗi |
| Tạm thời không khả dụng | UNAVAILABLE | Bản nộp không mất; notification được retry hoặc xếp hàng theo policy |
| Timeout | Không có response trong giới hạn | Không tạo thông báo trùng; trạng thái gửi được quản lý |
| Payload không hợp lệ | Response thiếu message_id bắt buộc | Adapter/service xử lý lỗi response theo contract |

### 13.3. Test case thành công

**ID:** STUB-NOTIFY-01

**Tiền điều kiện:**

- Học viên A ACTIVE.
- Assignment AS-10 OPEN.
- Tệp PDF fixture F-01 hợp lệ.
- Notification stub được cấu hình trả ACCEPTED với message ID MSG-TEST-01.

**Hành động:**

1. Gửi bài nộp F-01 qua SubmissionService.
2. Service lưu submission và gọi NotificationGateway.
3. Stub trả phản hồi ACCEPTED.
4. Truy vấn trạng thái submission và notification record.

**Expected:**

- Có đúng một submission liên kết với A và AS-10.
- Nội dung/metadata được lưu đúng theo test objective.
- Notification được ghi nhận ACCEPTED với message ID MSG-TEST-01.
- Không tạo submission hoặc notification trùng.

**Evidence:**

- Submission ID.
- Request/correlation ID.
- Notification stub fixture ID.
- Record trạng thái trước/sau.
- Event hoặc outbox record nếu có.

### 13.4. Test case provider tạm thời không khả dụng

**ID:** STUB-NOTIFY-02

Stub trả UNAVAILABLE.

Expected phụ thuộc chính sách sản phẩm:

- Nếu thông báo là side effect không chặn nộp bài, submission vẫn được lưu và notification được xếp hàng retry.
- Nếu thông báo là điều kiện bắt buộc của một nghiệp vụ đặc biệt, service có thể trả trạng thái chờ hoặc lỗi theo hợp đồng.
- Không được báo notification đã gửi thành công khi stub trả UNAVAILABLE.
- Retry phải tránh gửi trùng khi nhà cung cấp đã nhận message nhưng response bị mất.

Test phải lấy expected từ quy tắc đã duyệt. Không tự giả định mọi hệ thống đều phải rollback submission khi email lỗi.

### 13.5. Điều test này chưa chứng minh

Vì NotificationGateway được stub, test chưa chứng minh:

- SMTP/provider thật nhận message.
- DNS, TLS và sender domain đúng.
- Email thực sự đến inbox.
- Provider xử lý quota hoặc bounce giống fixture.
- Nội dung email hiển thị đúng trên mọi client.

Những mục tiêu này cần contract/integration test hoặc kiểm thử end-to-end chuyên biệt.

## 14. Quy trình review stub và test double

Trước khi merge hoặc đưa test vào suite, review:

1. Stub thay đúng dependency ngoài mục tiêu test?
2. Phần logic cần kiểm tra vẫn là implementation thật?
3. Response fixture phù hợp contract/version?
4. Có đủ success, negative, error và boundary cần thiết?
5. Expected được xây từ nguồn độc lập?
6. Test xác minh actual ở phần mềm mục tiêu?
7. Có kiểm tra hậu trạng thái và side effect quan trọng?
8. Stub có state không, và state có được reset?
9. Test chạy song song có thể ảnh hưởng nhau không?
10. Có integration/contract test bù cho phần bị stub không?
11. Fixture có chứa secret hoặc dữ liệu thật không?
12. Giới hạn của test có được ghi trong báo cáo không?

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Stub cả logic đang cần kiểm tra | Test chỉ kiểm tra test double | Giữ logic mục tiêu là thật |
| Stub luôn trả success | Bỏ sót nhánh từ chối và lỗi | Chuẩn bị response theo condition |
| Response không theo contract | Test sai hoặc tạo PASS giả | Dùng fixture được review theo schema |
| Chỉ kiểm tra stub response | Không xác minh ứng dụng xử lý đúng | Assert actual và hậu trạng thái |
| Stub quá dễ dãi với request | Không phát hiện app gửi sai tham số | Dùng mock/spy/request recorder khi cần |
| Dùng stub thay integration test | Không thấy lỗi mạng, auth hoặc serialization thật | Bổ sung contract/integration tests |
| Stateful stub không reset | Test phụ thuộc thứ tự chạy | Instance riêng hoặc reset rõ |
| Chia sẻ stub mutable giữa test song song | Race trong test và kết quả flaky | Cô lập state theo test run |
| Stub mô phỏng quá nhiều nghiệp vụ | Khó bảo trì và có thể có defect riêng | Giữ stub đơn giản hoặc dùng fake/sandbox |
| Retry stub nhưng không kiểm tra side effect | Bỏ sót giao dịch hoặc thông báo trùng | Kiểm tra trạng thái và số lượng effect |
| Ghi credential vào fixture | Rủi ro lộ bí mật | Dùng dữ liệu giả và secret reference |
| Không ghi phần đã được thay | Người đọc hiểu nhầm phạm vi bằng chứng | Nêu rõ stubbed dependency và giới hạn |

## 16. Bài tập thực hành: stub cho dịch vụ kiểm tra hạn nộp

Một SubmissionService gọi DeadlineService để xác định bài tập còn hạn hay không. Hợp đồng giả định:

- DeadlineService trả OPEN nếu thời điểm server hiện tại không muộn hơn deadline.
- Trả CLOSED nếu đã quá deadline.
- Trả UNAVAILABLE nếu dịch vụ không phản hồi.
- SubmissionService không được tự xác nhận bài nộp thành công khi trạng thái deadline chưa xác định.

### Câu hỏi

1. Dependency nào nên được thay bằng stub nếu mục tiêu là kiểm tra SubmissionService?
2. Chuẩn bị ít nhất ba response fixture.
3. Với mỗi response, expected của SubmissionService là gì?
4. Làm sao kiểm tra test không chỉ xác minh stub trả đúng response?
5. Khi nào cần kiểm tra DeadlineService thật hoặc sandbox?
6. Nếu stub là stateful và được dùng trong nhiều test song song, cần kiểm soát gì?

### Lời giải định hướng

**1. Dependency:** DeadlineService được thay bằng stub; SubmissionService và logic xử lý bài nộp giữ thật.

**2. Fixture:**

- OPEN với deadline và policy reference hợp lệ.
- CLOSED với thời điểm đã quá hạn.
- UNAVAILABLE hoặc timeout.

**3. Expected:**

- OPEN: bài nộp hợp lệ được lưu và trạng thái SUBMITTED.
- CLOSED: từ chối nộp theo hợp đồng; không tạo submission thành công.
- UNAVAILABLE: trả trạng thái lỗi/chờ phù hợp; không báo đã xác nhận nộp.

**4. Kiểm tra actual:** xác minh response của SubmissionService, bản ghi submission, trạng thái, event/notification và side effect. Không chỉ assert object stub chứa OPEN/CLOSED.

**5. Kiểm tra thật:** khi mục tiêu là xác minh contract, serialization, authentication, timezone semantics, timeout và tích hợp giữa SubmissionService với DeadlineService.

**6. Kiểm soát state:** tạo instance riêng theo test, reset response sequence, tránh dùng chung mutable counter, ghi seed/fixture và đảm bảo cleanup. Nếu cần concurrency, thiết kế test riêng có đồng bộ rõ.

## 17. Checklist sử dụng stub

### Mục tiêu và ranh giới

- [ ] Test objective được viết rõ?
- [ ] Dependency cần thay đã được xác định?
- [ ] Logic mục tiêu vẫn là implementation thật?
- [ ] Seam/interface phù hợp và không làm thay đổi semantics?
- [ ] Đã phân biệt mục tiêu unit/component với mục tiêu integration?

### Phản hồi đã chuẩn bị

- [ ] Response dựa trên contract/schema hoặc fixture đã review?
- [ ] Có các trường hợp thành công, từ chối, pending, lỗi và boundary phù hợp?
- [ ] Request-specific hoặc sequential behavior được mô tả rõ?
- [ ] State của stub được reset hoặc cô lập?
- [ ] Timeout/retry được kiểm soát và có giới hạn?

### Assertion và evidence

- [ ] Expected độc lập với response stub?
- [ ] Test xác minh actual của phần mềm đang kiểm thử?
- [ ] Hậu trạng thái và side effect quan trọng được kiểm tra?
- [ ] Request correctness được kiểm tra riêng khi cần?
- [ ] Evidence gắn với test ID, fixture và run ID?

### Giới hạn và bảo trì

- [ ] Dependency nào đã được stub được ghi rõ?
- [ ] Có contract/integration test bổ sung cho ranh giới quan trọng?
- [ ] Không có secret hoặc dữ liệu thật trong fixture?
- [ ] Test song song không chia sẻ state ngoài ý muốn?
- [ ] Fixture được cập nhật khi contract thay đổi?
- [ ] Giới hạn của bằng chứng được nêu trong báo cáo?

**Ghi nhớ:** stub thay một dependency bằng phản hồi đã chuẩn bị để phần mềm được kiểm thử chạy trong điều kiện có thể kiểm soát. Hãy chọn đúng ranh giới, chuẩn bị response theo contract, giữ logic mục tiêu là thật và so sánh actual với expected độc lập. Stub giúp kiểm tra nhiều nhánh khó tái hiện, nhưng không chứng minh tích hợp với dependency thật. Một test suite đáng tin cần kết hợp test dùng stub với contract/integration checks ở những ranh giới có rủi ro.
