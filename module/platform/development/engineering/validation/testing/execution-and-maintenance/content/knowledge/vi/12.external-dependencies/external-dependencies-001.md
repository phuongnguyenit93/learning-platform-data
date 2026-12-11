# Phân biệt dependency thật, test double và dịch vụ giả lập

Một ứng dụng hiếm khi hoạt động độc lập. Khi xử lý đơn hàng, hệ thống có thể gọi dịch vụ thanh toán, xác thực danh tính, gửi email, truy vấn kho dữ liệu hoặc phát sự kiện sang message broker. Những thành phần đó là **dependency** của ứng dụng. Khi kiểm thử, nhóm phải quyết định lúc nào nên kết nối dependency thật, lúc nào thay nó bằng một đối tượng thay thế trong test code và lúc nào dựng một dịch vụ giả lập ở ranh giới mạng.

Ba lựa chọn này phục vụ những mục đích khác nhau. Dependency thật cho bằng chứng về tích hợp thực tế với hệ thống được sử dụng. **Test double** thay thế một collaborator để kiểm soát đầu vào, kết quả và tương tác trong phạm vi test. **Dịch vụ giả lập** cung cấp endpoint hoặc giao thức mô phỏng một hệ thống bên ngoài để kiểm tra ứng dụng qua ranh giới tích hợp mà không cần gọi nhà cung cấp thật trong mọi lần chạy.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, việc chọn đúng loại dependency ảnh hưởng trực tiếp tới độ tin cậy, thời gian chạy, khả năng tái lập và chất lượng bằng chứng. Một test suite tốt thường kết hợp cả ba, đồng thời ghi rõ phần nào đã được xác minh bằng hệ thống thật và phần nào mới được xác minh với mô hình thay thế.

## 1. Dependency thật là gì?

**Dependency thật (real dependency)** là thành phần mà ứng dụng thực sự tích hợp hoặc dự kiến sử dụng trong môi trường vận hành. Ví dụ:

- PostgreSQL hoặc một database engine thật.
- Identity provider thật trong tenant thử nghiệm.
- Payment provider sandbox hoặc môi trường thử nghiệm do nhà cung cấp cấp.
- SMTP server, dịch vụ email, object storage hoặc message broker.
- API của một hệ thống nội bộ khác.

“Thật” không nhất thiết có nghĩa là production. Một database chạy trong container, một broker cài trên máy CI hoặc tenant sandbox của nhà cung cấp vẫn là dependency thật nếu phần mềm thực tế của dependency đang chạy và ứng dụng giao tiếp với nó qua giao thức/tích hợp thật.

Dependency thật hữu ích khi cần xác minh:

- Cấu hình kết nối, DNS, TLS, chứng thư, authentication và authorization.
- Tương thích giao thức, serialization, schema và phiên bản API.
- Transaction, constraint, query, locking, retry hoặc hành vi của database/broker.
- Khác biệt giữa hợp đồng tài liệu và hành vi thực tế của hệ thống tích hợp.
- Một luồng end-to-end có các thành phần thực sự phối hợp.

Đổi lại, dependency thật có thể làm test chậm hơn và phụ thuộc vào mạng, quota, trạng thái dịch vụ, dữ liệu, lịch bảo trì hoặc quyền truy cập. Nếu dùng môi trường dùng chung, một test có thể ảnh hưởng test khác. Vì vậy, cần chọn đúng phạm vi tích hợp và có chiến lược cô lập, timeout, cleanup cùng cách xử lý khi dịch vụ không sẵn sàng.

## 2. Test double là gì?

**Test double** là tên gọi chung cho một đối tượng thay thế dependency trong lúc kiểm thử. Nó có thể cung cấp dữ liệu giả, trả về kết quả định trước, ghi nhận lời gọi hoặc thực hiện một phiên bản đơn giản của hành vi thật.

Test double thường được đặt ở ranh giới giữa code đang kiểm tra và collaborator. Ví dụ, khi kiểm thử `OrderService`, nhóm có thể thay `PaymentGateway` bằng một đối tượng trả về kết quả “đã được chấp thuận”, để tập trung xác minh quy tắc tạo đơn mà không gọi mạng hoặc tạo giao dịch trong sandbox.

Test double có thể được viết thủ công hoặc tạo bởi thư viện mocking. Các loại thường gặp gồm:

| Loại | Mục đích | Ví dụ |
|---|---|---|
| Dummy | Đối tượng được truyền vào nhưng không được test sử dụng thực sự. | Một context rỗng để thỏa chữ ký constructor. |
| Stub | Trả về kết quả định trước để kiểm soát nhánh xử lý. | `paymentGateway.charge()` luôn trả `APPROVED`. |
| Fake | Có triển khai hoạt động đơn giản nhưng không phù hợp production. | Repository lưu dữ liệu trong map thay vì database thật. |
| Mock | Được cấu hình kỳ vọng về tương tác và có thể xác minh lời gọi. | Xác minh service gọi `paymentGateway.charge()` đúng một lần với số tiền dự kiến. |
| Spy | Bao bọc hoặc theo dõi một đối tượng để ghi nhận lời gọi, đôi khi vẫn gọi hành vi thật. | Theo dõi số lần adapter được gọi trong khi giữ logic của adapter. |

Các thuật ngữ này mô tả mục đích và cách sử dụng, không phải mọi thư viện đều phân biệt chúng bằng cùng một API. Trong hội thoại, “mock” đôi khi được dùng như tên chung cho mọi test double; khi viết tài liệu hoặc review, nên nói rõ đang dùng stub, fake hay mock theo nghĩa nào.

## 3. Dịch vụ giả lập và service virtualization

**Dịch vụ giả lập (simulated service)** là một chương trình hoặc thành phần chạy riêng, thường cung cấp endpoint, cổng mạng hoặc giao thức tương tự dependency thật. Ứng dụng kết nối tới nó như một dịch vụ, thay vì gọi trực tiếp một đối tượng thay thế trong cùng process.

Các hình thức thường gặp:

- **Mock server:** HTTP server trả response đã cấu hình cho request phù hợp, có thể mô phỏng mã lỗi, header, độ trễ hoặc payload.
- **Service virtualization:** mô hình hóa hành vi của một dependency hoặc một phần hệ thống phức tạp, gồm nhiều operation, state transition, dữ liệu, lỗi và tình huống bất thường.
- **Emulator:** mô phỏng nền tảng hoặc thiết bị ở mức rộng hơn, ví dụ emulator thiết bị di động hoặc một số thành phần hạ tầng.
- **Sandbox của nhà cung cấp:** môi trường thử nghiệm do chính nhà cung cấp vận hành. Đây là hệ thống thật ở chế độ thử nghiệm, không phải mock server do nhóm tự dựng.

Ranh giới phân loại phụ thuộc mục đích và mức độ mô phỏng. Một mock server có thể là một dạng service virtualization đơn giản. Một sandbox có thể trả dữ liệu giả và không tạo giao dịch thật, nhưng nó vẫn là endpoint do nhà cung cấp vận hành với authentication, quota và hành vi mạng thực tế.

Điểm khác biệt quan trọng so với test double trong code là ứng dụng thường giao tiếp với dịch vụ giả lập qua cùng loại ranh giới tích hợp mà nó dùng khi chạy thật: HTTP, gRPC, TCP, message broker hoặc giao thức khác. Nhờ vậy, test có thể kiểm tra URL, serialization, HTTP client, timeout, retry và cách xử lý response tại ranh giới đó.

## 4. So sánh ba lựa chọn

| Tiêu chí | Dependency thật | Test double trong code | Dịch vụ giả lập |
|---|---|---|---|
| Vị trí | Hệ thống hoặc tiến trình dependency thực | Trong process test hoặc được inject vào code | Service riêng, thường qua mạng/giao thức |
| Giao tiếp | Tích hợp thật với dependency | Lời gọi method/interface | Request/response hoặc message qua ranh giới dịch vụ |
| Hành vi | Do dependency thực quyết định | Do test cấu hình hoặc code fake quyết định | Do mô hình/service giả lập quyết định |
| Tốc độ | Thường chậm hơn và biến động hơn | Thường nhanh | Nhanh hơn dependency ngoài trong nhiều trường hợp, nhưng có chi phí khởi chạy và network |
| Cô lập | Cần tenant/schema/resource riêng hoặc sandbox | Cao nếu không có side effect ngoài | Có thể cô lập theo instance/namespace/run |
| Lỗi mạng/TLS/protocol | Có thể xác minh thật | Thường không xác minh được | Có thể xác minh một phần hoặc phần lớn ranh giới giao tiếp |
| Tái lập | Phụ thuộc trạng thái và phiên bản dependency | Cao nếu test double xác định | Cao nếu version và scenario được quản lý |
| Rủi ro | Quota, dữ liệu, downtime, chi phí và side effect | Mô hình quá đơn giản hoặc sai khác hành vi thật | Mô hình không theo kịp hợp đồng/hành vi dependency |
| Bằng chứng | Tích hợp với hệ thống thực đã hoạt động | Logic ứng dụng xử lý kết quả thay thế đúng | Ứng dụng giao tiếp đúng với mô hình dịch vụ ở ranh giới tích hợp |

Không có lựa chọn nào chứng minh mọi thứ. Test dùng mock có thể chứng minh service xử lý một kết quả thanh toán bị từ chối, nhưng không chứng minh request được serialize đúng hoặc provider thật chấp nhận nó. Test gọi provider sandbox có thể xác minh tích hợp ở môi trường sandbox, nhưng không chứng minh mọi hành vi production hoặc mọi sự cố mạng đều đã được kiểm tra.

## 5. Chọn loại dependency theo mục tiêu kiểm thử

Hãy bắt đầu từ câu hỏi mà test cần trả lời, sau đó mới chọn công cụ:

| Mục tiêu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Kiểm tra quy tắc nghiệp vụ trong một service | Stub/fake/mock ở ranh giới collaborator | Tập trung vào logic, nhanh và kiểm soát được nhánh kết quả. |
| Kiểm tra repository với database engine | Database thật trong container hoặc môi trường test riêng | Xác minh SQL, transaction, constraint và hành vi engine. |
| Kiểm tra HTTP client xử lý response/error | Mock server hoặc service virtualization | Đi qua HTTP stack thật, điều khiển được response và lỗi. |
| Kiểm tra authentication với provider | Provider sandbox/tenant thử nghiệm hoặc identity server thật trong môi trường test | Xác minh flow, token, issuer, key rotation và cấu hình thực tế. |
| Kiểm tra contract giữa hai service | Consumer/provider contract test, có thể kết hợp provider thật hoặc mock theo contract | Phát hiện sai lệch schema và kỳ vọng tương thích. |
| Kiểm tra end-to-end quan trọng | Dependency thật hoặc sandbox được cô lập | Xác minh các thành phần phối hợp trong luồng gần thực tế. |
| Kiểm tra timeout, lỗi 5xx, rate limit | Stub, mock server hoặc service virtualization | Tạo lỗi có chủ đích mà không cần làm gián đoạn hệ thống thật. |
| Kiểm tra khả năng phục hồi với sự cố hạ tầng | Fault injection có kiểm soát trên môi trường cô lập | Xác minh retry, circuit breaker, fallback và recovery. |

Một chiến lược thường hiệu quả là dùng test double cho nhiều trường hợp logic, mock server cho các test ở ranh giới giao thức, và một tập nhỏ test tích hợp với dependency thật hoặc sandbox. Tỷ lệ cụ thể phụ thuộc rủi ro, kiến trúc, chi phí và yêu cầu release; không nên áp một tỷ lệ cứng cho mọi dự án.

## 6. Test double giúp kiểm soát logic nhưng có thể tạo false confidence

Test double cho phép test kiểm tra nhiều kết quả khó tạo với dependency thật: thanh toán bị từ chối, dịch vụ ngoài timeout, tài khoản bị khóa, quota đã hết hoặc phản hồi không hợp lệ.

Ví dụ, một service đặt hàng cần xử lý ba kết quả từ cổng thanh toán:

1. Thanh toán được chấp thuận: đơn chuyển sang `CONFIRMED`.
2. Thanh toán bị từ chối: đơn không được xác nhận và trả lỗi nghiệp vụ phù hợp.
3. Cổng thanh toán không phản hồi: service áp dụng timeout/retry hoặc trạng thái chờ theo chính sách.

Stub có thể trả từng kết quả để test các nhánh một cách xác định. Tuy nhiên, nếu stub trả một object không đúng schema hoặc hành vi thật của provider, test vẫn pass trong khi tích hợp production có thể lỗi. Vì vậy, test double cần dựa trên hợp đồng đã thống nhất và được kiểm tra chéo bằng contract/integration test.

## 7. Ví dụ test double viết thủ công

Giả sử ứng dụng phụ thuộc interface `PaymentGateway`. Test service không cần biết provider cụ thể:

```java
interface PaymentGateway {
    PaymentResult charge(String orderId, long amountInCents);
}

record PaymentResult(boolean approved, String reference) {}

class OrderService {
    private final PaymentGateway paymentGateway;

    OrderService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }

    OrderStatus confirm(String orderId, long amountInCents) {
        PaymentResult result = paymentGateway.charge(orderId, amountInCents);
        return result.approved()
            ? OrderStatus.CONFIRMED
            : OrderStatus.PAYMENT_REJECTED;
    }
}
```

Một stub có thể trả kết quả định trước:

```java
class ApprovedPaymentStub implements PaymentGateway {
    @Override
    public PaymentResult charge(String orderId, long amountInCents) {
        return new PaymentResult(true, "stub-payment-001");
    }
}

class RejectedPaymentStub implements PaymentGateway {
    @Override
    public PaymentResult charge(String orderId, long amountInCents) {
        return new PaymentResult(false, "stub-payment-002");
    }
}
```

Test có thể inject stub tương ứng:

```java
@Test
void confirmsOrderWhenPaymentIsApproved() {
    OrderService service = new OrderService(new ApprovedPaymentStub());

    OrderStatus actual = service.confirm("order-123", 2500);

    assertEquals(OrderStatus.CONFIRMED, actual);
}
```

Đây là unit test cho logic của `OrderService`. Nó không gọi provider, không kiểm tra HTTP request, authentication hay serialization. Tên test và report nên phản ánh đúng phạm vi đó.

## 8. Mock và verify tương tác có chủ đích

Khi mục tiêu là xác minh service gửi đúng yêu cầu tới collaborator, mock có thể ghi nhận tương tác. Ví dụ với Mockito:

```java
@Test
void chargesTheExpectedAmountOnce() {
    PaymentGateway gateway = mock(PaymentGateway.class);
    when(gateway.charge("order-123", 2500))
        .thenReturn(new PaymentResult(true, "payment-456"));

    OrderService service = new OrderService(gateway);
    OrderStatus actual = service.confirm("order-123", 2500);

    assertEquals(OrderStatus.CONFIRMED, actual);
    verify(gateway, times(1)).charge("order-123", 2500);
    verifyNoMoreInteractions(gateway);
}
```

Ví dụ giả định Mockito được khai báo trong test dependency. `when(...).thenReturn(...)` cấu hình phản hồi; `verify(...)` kiểm tra tương tác. Chỉ nên verify lời gọi khi tương tác đó là một phần quan trọng của hành vi/hợp đồng. Nếu test xác minh mọi lời gọi nội bộ không có ý nghĩa với người dùng, refactor implementation nhỏ có thể làm test vỡ dù hành vi sản phẩm không đổi.

Tránh dùng mock quá sâu cho các object dữ liệu đơn giản hoặc mock từng lớp nội bộ của cùng một module. Test nên kiểm tra ranh giới có ý nghĩa và kết quả quan sát được, không khóa chặt mọi chi tiết triển khai.

## 9. Fake có logic hoạt động đơn giản

Fake là một triển khai thực sự có hành vi nhưng được đơn giản hóa để phù hợp test. Ví dụ, một repository trong bộ nhớ có thể thực hiện lưu/tìm/xóa để test service mà không khởi động database.

```java
class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }

    @Override
    public void deleteById(String id) {
        orders.remove(id);
    }
}
```

Fake giúp test logic service nhanh và dễ tái lập. Nhưng nó không chứng minh query SQL, transaction isolation, unique constraint, index hoặc hành vi locking của database thật. Các khác biệt đó cần được kiểm tra bằng integration test với database engine phù hợp.

## 10. Mock server và dịch vụ giả lập qua HTTP

Khi cần kiểm tra HTTP client, mock server cho phép ứng dụng gửi request thật qua HTTP stack nhưng nhận response được cấu hình. Ví dụ với WireMock, có thể mô phỏng provider thanh toán trả `503`:

```java
stubFor(post(urlEqualTo("/payments"))
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"code":"TEMPORARILY_UNAVAILABLE"}
            """)));

PaymentResponse response = paymentClient.charge(orderRequest);

assertEquals(PaymentState.PENDING, response.state());
```

Đây là đoạn minh họa API WireMock; cần khởi chạy server, cấu hình base URL của client trỏ tới server test và dọn server sau test theo phiên bản thư viện đang dùng. Test đi qua HTTP client, serialization và response parser của ứng dụng. Nó vẫn không chứng minh provider thật sẽ trả đúng response đó trong mọi tình huống.

Mock server có thể mô phỏng:

- Response thành công, validation error, unauthorized, forbidden, not found và server error.
- Header, content type, schema sai hoặc body bị thiếu trường.
- Độ trễ, timeout, connection reset hoặc response không đầy đủ nếu công cụ hỗ trợ.
- Nhiều bước stateful, ví dụ tạo payment rồi truy vấn trạng thái.
- Rate limit, pagination, token hết hạn hoặc retry-after.

Khi chạy song song, mỗi test hoặc worker cần port/instance/namespace riêng, hoặc server phải có khả năng định tuyến scenario theo request ID. Tránh để hai test cùng thay đổi mapping của một mock server dùng chung mà không có cô lập.

## 11. Service virtualization mô phỏng state và chuỗi tương tác

Một mock endpoint đơn giản thường trả kết quả dựa trên request hiện tại. Service virtualization có thể mô hình hóa nhiều trạng thái và quy trình hơn, ví dụ:

1. Ứng dụng gửi yêu cầu tạo giao dịch.
2. Dịch vụ giả lập trả trạng thái `PENDING` cùng reference.
3. Ứng dụng truy vấn trạng thái sau một khoảng thời gian.
4. Dịch vụ giả lập chuyển trạng thái sang `APPROVED` hoặc `DECLINED` theo scenario.
5. Ứng dụng nhận callback hoặc webhook và cập nhật đơn hàng.

Mô hình cần xác định rõ state transition, dữ liệu, timeout, thứ tự message và lỗi. Nếu service virtualization được chia sẻ giữa nhiều test, state phải được reset hoặc tách theo scenario/run ID.

Service virtualization đặc biệt hữu ích khi dependency khó truy cập, tốn phí, có quota thấp, không có môi trường test ổn định hoặc có các lỗi khó tái hiện. Nó giúp test những tình huống hiếm mà không phải chờ nhà cung cấp thực sự tạo ra lỗi. Tuy nhiên, mô hình phải được duy trì theo contract/version; nếu không, nó có thể trở thành một hệ thống giả khác xa dependency thật.

## 12. Sandbox khác gì mock server?

Sandbox do nhà cung cấp vận hành thường có endpoint, credential và dữ liệu thử nghiệm riêng. Nó có thể mô phỏng một phần hành vi production, nhưng vẫn là dịch vụ thật ở ranh giới mạng.

| Khía cạnh | Provider sandbox | Mock server do nhóm dựng |
|---|---|---|
| Ai vận hành | Nhà cung cấp bên ngoài | Nhóm phát triển/QA hoặc nền tảng test |
| Giao thức và auth | Thường gần hệ thống provider thực | Do nhóm cấu hình để mô phỏng hợp đồng |
| Dữ liệu | Dữ liệu test theo quy tắc sandbox | Dữ liệu/scenario do nhóm kiểm soát |
| Tính sẵn sàng | Có thể có lịch bảo trì, quota hoặc giới hạn | Có thể khởi chạy riêng theo run |
| Kiểm soát lỗi hiếm | Phụ thuộc khả năng sandbox | Có thể cấu hình chính xác nhiều lỗi |
| Bằng chứng | Xác minh tích hợp với sandbox provider | Xác minh client và logic với mô hình được dựng |

Sandbox thường phù hợp cho smoke/integration test với nhà cung cấp. Mock server phù hợp cho test xác định và các lỗi khó kích hoạt. Một suite có thể dùng cả hai: nhiều test chạy với mock server, còn một số test xác minh kết nối/auth/contract với sandbox theo lịch hoặc trước release.

Không gọi sandbox là production. Cũng không mặc định sandbox có đầy đủ tính năng, dữ liệu, giới hạn hoặc độ tin cậy giống production; cần đọc hợp đồng và giới hạn của môi trường thử nghiệm.

## 13. Contract test nối test double với dependency thật

**Contract testing** kiểm tra các bên giao tiếp có tuân thủ một hợp đồng đã thống nhất hay không. Hợp đồng có thể mô tả method, endpoint, request/response schema, status code, message format, event hoặc quy tắc tương thích.

Một cách dùng phổ biến là consumer-driven contract:

1. Consumer ghi lại request và response mà nó cần từ provider.
2. Contract được xuất bản hoặc chia sẻ cho provider team.
3. Provider xác minh implementation của mình đáp ứng contract.
4. Pipeline kiểm tra compatibility trước khi deploy hoặc tích hợp.

Mock server có thể được tạo từ contract để consumer test chạy ổn định. Provider test xác minh service thật đáp ứng cùng contract. Nhờ vậy, test double không chỉ là một giả định tự tạo; nó được liên kết với một hợp đồng có thể kiểm tra ở cả hai phía.

Contract test không thay thế mọi integration test. Nó thường tập trung vào tương thích giao tiếp; vẫn cần test riêng cho transaction, hiệu năng, network, quyền và các hành vi tích hợp không được contract bao phủ.

## 14. Kiểm soát lỗi và tình huống bất thường

Dependency thật có thể không dễ tạo ra lỗi theo yêu cầu. Test double hoặc dịch vụ giả lập giúp kích hoạt có kiểm soát các tình huống như:

- Timeout kết nối hoặc timeout đọc response.
- HTTP 429 và `Retry-After`.
- HTTP 5xx, connection reset hoặc response body lỗi định dạng.
- Token hết hạn, chữ ký không hợp lệ hoặc thiếu quyền.
- Message đến trễ, trùng lặp, sai thứ tự hoặc không đến.
- Dependency trả dữ liệu thiếu trường hoặc giá trị biên.
- Circuit breaker mở, retry hết số lần hoặc fallback được kích hoạt.

Khi kiểm tra retry, xác minh cả số lần gọi và tác động phụ. Một request ghi được retry không có idempotency có thể tạo giao dịch trùng. Khi mô phỏng timeout, cần phân biệt trường hợp server không nhận request với trường hợp server đã xử lý nhưng response bị mất; hai trường hợp có rủi ro khác nhau.

Fault injection trên dependency thật cần được thực hiện trong môi trường cô lập và có phạm vi cho phép. Không làm gián đoạn hệ thống dùng chung hoặc production chỉ để kiểm tra khả năng phục hồi nếu chưa có kế hoạch và phê duyệt phù hợp.

## 15. Cô lập dữ liệu, state và danh tính

Dù dùng dependency thật hay giả lập, mỗi test run cần biết dữ liệu và trạng thái nào thuộc về nó.

- Gắn `run_id`, `worker_id`, correlation ID hoặc tenant ID vào dữ liệu và request khi phù hợp.
- Dùng account và credential thử nghiệm có quyền tối thiểu; tách biệt theo môi trường.
- Reset state của fake/mock server trước test hoặc tạo instance riêng.
- Dùng database/schema/queue/bucket riêng nếu test có ghi dữ liệu.
- Không để test dùng chung một payment reference hoặc session có thể chuyển trạng thái.
- Thu hồi token, đóng connection và cleanup tài nguyên sau test.
- Không ghi secret, token, cookie hoặc dữ liệu cá nhân thật vào mapping, fixture, log và report.

Một mock server có thể trả response đúng nhưng dữ liệu dùng chung bị test khác thay đổi; khi đó test vẫn flaky. Mô hình thay thế cũng cần lifecycle, ownership và cleanup giống tài nguyên khác.

## 16. Quản lý cấu hình endpoint và chuyển đổi giữa real/double

Không nên viết điều kiện rải rác trong test code để chọn provider thật hay giả. Hãy inject dependency hoặc cấu hình adapter ở một điểm có kiểm soát.

Ví dụ khái niệm:

```text
PaymentGateway interface
  ├── RealPaymentGateway -> provider sandbox endpoint
  ├── StubPaymentGateway -> kết quả định trước trong unit test
  └── HttpPaymentGateway -> mock server/service virtualization
```

Test chọn implementation qua dependency injection, profile hoặc fixture. Cấu hình endpoint cần xác minh hostname và môi trường để tránh test vô tình gọi production. Không đặt secret trong source code, file fixture đã commit hoặc command line; cấp credential qua secret store của CI.

Khi chuyển giữa real và simulated service, ghi metadata cho biết implementation nào đã được dùng. Test result nên cho người đọc biết đây là unit test với stub, integration test với mock server hay test tích hợp với sandbox. Nếu không, một report “payment integration passed” có thể gây hiểu nhầm về mức độ xác minh.

## 17. Chiến lược sử dụng theo tầng kiểm thử

Một test strategy thực tế có thể phối hợp dependency như sau:

| Tầng kiểm thử | Dependency thường dùng | Điều được xác minh |
|---|---|---|
| Unit test | Stub, fake, mock | Logic, nhánh nghiệp vụ, xử lý kết quả và tương tác có ý nghĩa. |
| Component/service test | Fake, mock server, database container | Hành vi của một component với các ranh giới đã kiểm soát. |
| Integration test | Database/broker thật trong môi trường test, provider sandbox, contract verification | Kết nối, serialization, schema, transaction và hợp đồng tích hợp. |
| End-to-end test | Các dependency thật hoặc sandbox quan trọng | Luồng nhiều service phối hợp trong môi trường gần thực tế. |
| Resilience/fault test | Service virtualization, fault injection có kiểm soát và một số dependency thật | Retry, timeout, fallback, circuit breaker và recovery. |

Không nên đưa toàn bộ test lên dependency thật vì chi phí và độ biến động có thể khiến feedback chậm. Cũng không nên chỉ dùng test double vì có thể bỏ sót lỗi giao thức, cấu hình và tích hợp. Hãy chọn số lượng test thật theo rủi ro và tác động của dependency.

## 18. Đánh giá độ trung thực của mô hình giả lập

Mức độ mô phỏng (fidelity) cần được đánh giá theo những đặc tính mà test phụ thuộc vào, không chỉ theo số endpoint mà mock server có.

Các câu hỏi rà soát:

1. Request/response schema có khớp contract và phiên bản API không?
2. Mã HTTP, header, encoding và content type có được mô phỏng đúng không?
3. Authentication, token expiry, permission và TLS có được kiểm tra ở nơi phù hợp không?
4. State transition, idempotency và thứ tự message có phản ánh hành vi cần thiết không?
5. Timeout, retry, rate limit và error mapping có được mô hình hóa không?
6. Mock/fake có bỏ qua constraint hoặc side effect quan trọng của dependency thật không?
7. Mô hình được cập nhật khi provider contract thay đổi như thế nào?
8. Có test nào định kỳ đối chiếu mô hình với sandbox hoặc implementation thật không?

Không cần mô phỏng mọi chi tiết của provider nếu test không phụ thuộc vào chúng. Mục tiêu là mô phỏng chính xác phần hợp đồng liên quan tới hành vi cần kiểm tra và ghi rõ những phần không được bao phủ.

## 19. Ví dụ xuyên suốt: kiểm thử tích hợp thanh toán

Giả sử dịch vụ đặt hàng gọi Payment Provider để thu tiền. Một cách tổ chức có thể gồm:

1. **Unit test cho OrderService:** inject stub được chấp thuận, bị từ chối và timeout; xác minh trạng thái đơn và quy tắc retry.
2. **Test HTTP client:** trỏ client tới mock server; xác minh method, path, headers, request body, parsing response và xử lý mã 4xx/5xx.
3. **Contract test:** xác minh request/response mà consumer mong đợi khớp contract đã chia sẻ với provider.
4. **Integration test sandbox:** dùng credential test để tạo một giao dịch sandbox theo luồng thật; xác minh authentication, endpoint, serialization và trạng thái giao dịch.
5. **End-to-end test:** kiểm tra luồng tạo đơn, nhận kết quả thanh toán và cập nhật trạng thái trên các service liên quan.
6. **Resilience test:** dùng mock server/service virtualization để tạo timeout, 429, 503, response lỗi hoặc callback trễ; xác minh retry, idempotency và trạng thái cuối.
7. **Evidence:** report ghi loại dependency, endpoint profile, mock scenario/contract version, run ID và correlation ID; secret được che.
8. **Cleanup:** thu hồi payment intent sandbox nếu hỗ trợ, xóa dữ liệu order test và dừng mock server thuộc run.

Nếu unit test pass nhưng sandbox integration fail, không nên kết luận logic OrderService sai ngay. Cần kiểm tra request thật, auth, cấu hình endpoint, contract và response provider. Ngược lại, nếu sandbox tạm thời không sẵn sàng, test logic với stub vẫn có thể cung cấp feedback; integration test cần được đánh dấu blocked/setup failure theo quy ước thay vì giả vờ đã pass.

## 20. Những anti-pattern cần tránh

- **Mock tất cả mọi thứ:** test không còn kiểm tra tích hợp thật, nhưng report lại tạo cảm giác toàn hệ thống đã được xác minh.
- **Không mock gì cả:** mọi unit test phụ thuộc mạng, dữ liệu và trạng thái dịch vụ ngoài, khiến suite chậm và khó tái lập.
- **Mock chi tiết implementation:** test gắn chặt vào thứ tự lời gọi nội bộ và dễ vỡ khi refactor mà không có thay đổi hành vi.
- **Dùng fake thay cho database thật trong mọi test:** fake không tái hiện SQL, constraint, transaction isolation hoặc query planner.
- **Coi sandbox là production:** hành vi, dữ liệu, quota và tính năng có thể khác môi trường thật.
- **Dùng mock server không theo contract:** mapping lỗi thời làm test pass nhưng ứng dụng không tương thích provider.
- **Dùng state chung giữa test:** scenario của test trước ảnh hưởng response của test sau.
- **Không phân biệt mock với dependency thật trong report:** người đọc đánh giá sai phạm vi bằng chứng.
- **Retry mù quáng với thao tác ghi:** có thể tạo giao dịch hoặc tài nguyên trùng.
- **Gọi production do cấu hình sai:** endpoint override không được kiểm tra hoặc profile test dùng nhầm secret.
- **Không cleanup server hoặc sandbox resource:** test double và dependency tạm trở thành nguồn rò rỉ giữa các run.
- **Giả lập lỗi trên môi trường dùng chung:** fault injection không cô lập có thể ảnh hưởng các nhóm khác.

## 21. Checklist lựa chọn và vận hành dependency

**Trước khi viết test**

- [ ] Xác định dependency và ranh giới tích hợp đang được kiểm tra.
- [ ] Nêu rõ câu hỏi test cần trả lời và bằng chứng mong đợi.
- [ ] Chọn dependency thật, test double hay dịch vụ giả lập theo mục tiêu.
- [ ] Xác định phần hành vi chưa được lựa chọn đó bao phủ.
- [ ] Kiểm tra contract, phiên bản API và dữ liệu cần dùng.

**Khi cấu hình**

- [ ] Endpoint được ràng buộc với profile môi trường được phép.
- [ ] Secret lấy từ secret store, không nằm trong source hoặc fixture.
- [ ] Mock/fake/service virtualization có state reset và namespace riêng.
- [ ] Timeout, retry, rate limit và fault scenario được định nghĩa.
- [ ] Tài khoản test có quyền tối thiểu và dữ liệu được cô lập.

**Trong và sau khi chạy**

- [ ] Report ghi rõ dependency thật, sandbox hay test double đã dùng.
- [ ] Lưu run ID, contract/mock scenario version và correlation ID phù hợp.
- [ ] Bằng chứng request/response đã che dữ liệu nhạy cảm.
- [ ] Cleanup connection, server, session, dữ liệu và tài nguyên tạm.
- [ ] Test tích hợp thật được chạy ở tần suất phù hợp với rủi ro.
- [ ] Mô hình giả lập được đối chiếu và cập nhật khi contract thay đổi.

Dependency thật, test double và dịch vụ giả lập là ba công cụ bổ sung cho nhau. Dependency thật cung cấp bằng chứng về tích hợp thực tế; test double giúp kiểm tra logic trong điều kiện xác định; dịch vụ giả lập kiểm tra ranh giới giao thức và các tình huống khó tái hiện. Khi lựa chọn theo mục tiêu, duy trì contract, cô lập state, ghi rõ phạm vi bằng chứng và quản lý cleanup, nhóm có thể cân bằng tốc độ phản hồi với độ tin cậy của test suite trong CI/CD.
