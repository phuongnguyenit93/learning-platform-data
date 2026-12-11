# Mock, stub, fake và ranh giới cần kiểm soát khi thực thi

Một test có thể phụ thuộc vào dịch vụ thanh toán, hệ thống định danh, API của đối tác, message broker, email server hoặc một service khác trong cùng sản phẩm. Gọi trực tiếp các hệ thống này ở mọi test thường làm suite chậm, khó tái lập và dễ thất bại vì mạng, dữ liệu hoặc dịch vụ bên ngoài. Thay thế dependency bằng mock, stub hoặc fake giúp kiểm soát điều kiện thực thi, nhưng nếu dùng sai ranh giới, test có thể chỉ xác minh cách code được viết mà không chứng minh hành vi sản phẩm.

Để lựa chọn đúng, cần hiểu mục đích của từng loại test double, xác định ranh giới mà test muốn kiểm tra và quyết định dependency nào nên giữ thật. **Mock, stub và fake là công cụ thay thế một dependency trong phạm vi test; chúng không tự chứng minh tích hợp với hệ thống thật hoạt động đúng.** Vì vậy, test dùng double cần được bổ sung bằng contract test hoặc integration test ở những ranh giới quan trọng.

## 1. Dependency bên ngoài và ranh giới kiểm thử

Dependency là thành phần mà đối tượng đang kiểm thử cần sử dụng để hoàn thành hành vi. Dependency có thể nằm trong cùng tiến trình hoặc ở một hệ thống khác. Trong chủ đề này, ranh giới cần chú ý là nơi code giao tiếp với một thành phần mà test không trực tiếp kiểm soát.

Ví dụ một Order service có thể phụ thuộc vào:

- Payment gateway để tạo giao dịch và nhận kết quả thanh toán.
- Inventory service để giữ hoặc xác nhận tồn kho.
- Identity provider để xác thực danh tính và quyền.
- Message broker để phát sự kiện đơn hàng.
- Email/SMS provider để gửi thông báo.
- Clock, random generator hoặc ID provider để tạo thời gian và định danh.
- File storage hoặc object storage để lưu tài liệu.

Ranh giới thường được thể hiện qua interface, API, message contract, adapter, repository hoặc cổng giao tiếp (port). Một test có thể thay dependency ở ranh giới đó bằng test double để kiểm soát response và side effect.

```mermaid
flowchart LR
    A[Test] --> B[Order service]
    B --> C[Payment port]
    C --> D{Implementation}
    D --> E[Real payment adapter]
    D --> F[Test double]
    E --> G[External payment provider]
    F --> H[Controlled response/state]
```

Trong production, port được nối với adapter thật. Trong test, dependency injection có thể cung cấp double. Phần cần kiểm tra là Order service phản ứng đúng với kết quả của port và giữ đúng quy tắc nghiệp vụ.

## 2. Test double là gì?

Test double là đối tượng hoặc thành phần thay thế dependency thật trong một test. Nó tạo ra môi trường có thể kiểm soát, ví dụ trả về response định trước, ghi nhận lời gọi, mô phỏng một phần hành vi hoặc cung cấp một triển khai đơn giản.

Các loại thường gặp:

| Loại | Mục tiêu chính | Hành vi điển hình |
| --- | --- | --- |
| Dummy | Lấp vị trí tham số nhưng không được sử dụng | Được truyền vào để thỏa chữ ký hàm |
| Stub | Cung cấp câu trả lời định trước | Trả về một response hoặc exception theo input |
| Mock | Xác minh tương tác được kỳ vọng | Ghi nhận lời gọi và cho phép kiểm tra số lần/tham số |
| Fake | Có triển khai hoạt động đơn giản | In-memory repository hoặc simulator nhẹ |
| Spy | Quan sát lời gọi trên một object thật hoặc object được bọc | Cho phép kiểm tra tương tác và đôi khi thay một số hành vi |

Các thuật ngữ có thể được dùng hơi khác nhau giữa framework và nhóm phát triển. Trong thực hành, điều quan trọng là ghi rõ double được dùng để cung cấp dữ liệu, mô phỏng hành vi, hay xác minh tương tác.

## 3. Stub: trả kết quả đã định trước

Stub cung cấp response được xác định trước để test kiểm soát nhánh code cần chạy. Stub thường không quan tâm dependency được gọi bao nhiêu lần, trừ khi framework hoặc cách triển khai có thêm cơ chế ghi nhận.

Ví dụ, Order service cần kiểm tra kết quả thanh toán:

```java
interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

final class SuccessfulPaymentStub implements PaymentGateway {
    @Override
    public PaymentResult charge(PaymentRequest request) {
        return PaymentResult.approved("pay-test-001");
    }
}
```

Test có thể dùng stub để xác minh khi gateway trả approved, đơn hàng được chuyển sang trạng thái phù hợp. Một stub khác có thể trả declined hoặc ném timeout để kiểm tra các nhánh tương ứng.

Stub phù hợp khi mục tiêu là kiểm tra **code phản ứng thế nào trước một kết quả đầu vào**. Ví dụ:

- Gateway trả approved, declined hoặc timeout.
- Inventory service báo hết hàng.
- Identity provider trả token hết hạn.
- Repository không tìm thấy bản ghi.
- Clock trả một thời điểm xác định.

Không nên dùng stub như bằng chứng rằng request thực tế gửi tới provider có schema đúng hoặc provider sẽ trả response đó. Các điều đó cần contract/integration test.

## 4. Mock: xác minh tương tác với dependency

Mock thường được cấu hình với các kỳ vọng về tương tác: phương thức nào phải được gọi, tham số nào phải được truyền và số lần gọi là bao nhiêu. Sau khi thực thi, test xác minh các kỳ vọng đó.

Ví dụ dùng Mockito:

```java
@Test
void sendsOneChargeRequestForAnOrder() {
    PaymentGateway gateway = mock(PaymentGateway.class);
    when(gateway.charge(any(PaymentRequest.class)))
        .thenReturn(PaymentResult.approved("pay-001"));

    OrderService service = new OrderService(gateway);
    service.pay(orderWithTotal(250_000));

    verify(gateway, times(1)).charge(argThat(request ->
        request.amount().equals(new Money("VND", 250_000))
    ));
}
```

Ví dụ này vừa định nghĩa response để service có thể chạy, vừa xác minh gateway nhận đúng một request với số tiền mong đợi. Phần quan trọng là tương tác được xác minh có ý nghĩa nghiệp vụ: một lần charge với đúng số tiền.

Mock hữu ích khi tương tác là một phần của contract cần bảo vệ, chẳng hạn:

- Không gửi yêu cầu thanh toán nếu đơn hàng không hợp lệ.
- Chỉ phát một sự kiện khi đơn hàng được xác nhận.
- Không gửi email khi giao dịch bị từ chối.
- Truyền đúng idempotency key khi retry.
- Gọi dependency đúng một lần để tránh side effect trùng.

Tránh xác minh mọi lời gọi nội bộ hoặc thứ tự gọi không thuộc yêu cầu. Nếu test yêu cầu `save()` được gọi trước `map()` chỉ vì code hiện tại viết như vậy, một refactor hợp lệ có thể làm test hỏng dù hành vi sản phẩm không đổi. Chỉ dùng `InOrder` hoặc kiểm tra thứ tự khi thứ tự đó có ý nghĩa bên ngoài, ví dụ phải reserve inventory trước khi capture payment.

## 5. Fake: triển khai đơn giản nhưng có hành vi thật

Fake là một triển khai thay thế có thể thực hiện một phần chức năng của dependency thật, nhưng được đơn giản hóa để phù hợp với test. Fake thường giữ state và xử lý thao tác thực tế trong phạm vi nhỏ.

Ví dụ một repository trong bộ nhớ:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }
}
```

Fake này có thể hỗ trợ test domain/service mà không cần khởi động database. Nó thực hiện lưu và đọc state, khác với stub chỉ trả về một kết quả cố định.

Fake phù hợp khi:

- Cần nhiều thao tác đọc/ghi trong một test hoặc một nhóm test.
- Hành vi của dependency có thể mô phỏng đơn giản nhưng vẫn nhất quán.
- Muốn chạy nhanh mà không cần hạ tầng bên ngoài.
- Muốn tránh cấu hình mock phức tạp cho nhiều tình huống.

Fake không nên được xem là bản sao đầy đủ của hệ thống thật. In-memory repository có thể không tái hiện transaction, isolation, collation, constraint, locking hoặc query behavior của database. Fake cần có mục đích và giới hạn được ghi rõ; các đặc tính quan trọng của hệ thống thật cần được kiểm tra bằng integration test.

## 6. Spy và khi nào nên dùng

Spy bọc hoặc quan sát một object có triển khai thật. Nó có thể ghi nhận tương tác, đồng thời cho phép một số lời gọi chạy theo hành vi gốc hoặc được thay thế có chọn lọc.

Spy hữu ích khi cần quan sát một object khó thay thế hoàn toàn, hoặc khi cần xác minh một phần tương tác trong khi vẫn giữ phần lớn hành vi thật. Tuy nhiên, spy có thể khiến test phụ thuộc vào chi tiết nội bộ và gây bất ngờ nếu lời gọi thật có side effect.

Ví dụ với Mockito:

```java
List<String> names = new ArrayList<>();
List<String> namesSpy = spy(names);

namesSpy.add("Ada");

assertEquals(List.of("Ada"), namesSpy);
verify(namesSpy).add("Ada");
```

Không nên spy một service thật có kết nối mạng, ghi database hoặc gửi giao dịch mà không hiểu rõ lời gọi nào vẫn chạy thật. Nếu mục tiêu là cô lập dependency, tạo port và inject stub/mock/fake thường rõ ràng hơn.

## 7. Chọn double theo mục tiêu test

Không có một loại double tốt nhất cho mọi trường hợp. Hãy bắt đầu từ câu hỏi test cần trả lời.

| Câu hỏi cần kiểm tra | Lựa chọn thường phù hợp | Ví dụ |
| --- | --- | --- |
| Service phản ứng ra sao khi dependency trả lỗi? | Stub | Gateway trả timeout hoặc declined |
| Service có gửi đúng request/side effect không? | Mock | Verify charge đúng amount và idempotency key |
| Nhiều thao tác cần một dependency có state? | Fake | In-memory repository giữ order trong test |
| Cần quan sát lời gọi nhưng vẫn dùng hành vi gốc? | Spy | Theo dõi adapter/helper cụ thể |
| Cần xác minh tích hợp thật? | Real dependency trong integration test | Database thật trong container hoặc provider sandbox |

Một test có thể kết hợp nhiều loại double. Ví dụ service test dùng fake repository để lưu state, stub payment gateway để điều khiển kết quả và mock event publisher để xác minh sự kiện phát ra đúng một lần. Cần giữ số lượng double ở mức vừa đủ để test dễ đọc.

## 8. Xác định ranh giới nên thay thế

Thay dependency ở ranh giới có contract rõ ràng. Những vị trí thường phù hợp gồm:

- Outbound HTTP client hoặc SDK của nhà cung cấp.
- Message producer/consumer interface.
- Repository hoặc data access port khi test domain/service.
- Clock, random generator và ID generator.
- File/object storage adapter.
- Email/SMS/notification sender.
- Payment, identity, shipping hoặc inventory gateway.

Tránh mock sâu các class nội bộ chỉ để ép test đi qua một đường code cụ thể. Nếu một test phải mock hàng chục collaborator để tạo một đối tượng, có thể ranh giới module chưa rõ hoặc test đang kiểm tra quá nhiều chi tiết triển khai.

### Ports and adapters

Một kiến trúc có port giúp thay implementation mà không đổi logic nghiệp vụ:

```java
interface PaymentPort {
    PaymentResult charge(PaymentRequest request);
}

final class OrderService {
    private final PaymentPort payment;

    OrderService(PaymentPort payment) {
        this.payment = payment;
    }

    Order pay(Order order) {
        PaymentResult result = payment.charge(
            new PaymentRequest(order.id(), order.total())
        );
        return result.approved()
            ? order.markPaid(result.transactionId())
            : order.markPaymentFailed();
    }
}
```

Production inject payment adapter thật. Unit/component test inject mock, stub hoặc fake. Nhờ vậy, test thay dependency ở ranh giới ổn định thay vì phụ thuộc vào class SDK cụ thể.

## 9. Không mock điều mà test cần xác minh

Một nguyên tắc quan trọng là giữ thật phần hành vi nằm trong phạm vi test. Nếu test cần xác minh repository lưu đúng dữ liệu nhưng lại mock repository và chỉ verify `save()` được gọi, test không chứng minh dữ liệu được lưu đúng. Nếu test cần xác minh mapping JSON của HTTP adapter nhưng mock HTTP client ở phía dưới, test không kiểm tra serialization thực tế.

Ví dụ lựa chọn:

| Mục tiêu | Giữ thật | Có thể thay bằng double |
| --- | --- | --- |
| Domain rule tính tổng đơn | Domain logic | Clock hoặc pricing source nếu nằm ngoài phạm vi |
| Mapping request HTTP | HTTP adapter, serializer và request builder | Server nhận request có thể là stub server |
| Lưu dữ liệu vào database | Database engine và repository adapter | Dịch vụ ngoài không liên quan |
| Xử lý callback | Callback handler và mapping trạng thái | Provider gửi callback có thể là simulator |
| Gửi event đúng contract | Event serializer/producer adapter nếu thuộc phạm vi | Broker có thể là container hoặc broker test |

Test cần có ít nhất một lớp xác minh mỗi contract quan trọng bằng implementation thật hoặc môi trường tương thích. Nếu tất cả test đều mock một dependency, thay đổi contract có thể không bị phát hiện.

## 10. Phân biệt mock object với mock server

Mock object thay một collaborator trong cùng tiến trình. Mock server là một server giả lập giao thức mạng, có thể nhận request HTTP thật từ client và trả response định trước. Hai cách này kiểm tra các ranh giới khác nhau.

| Hình thức | Ranh giới được kiểm tra | Ví dụ |
| --- | --- | --- |
| Mock object | Lời gọi interface/method trong tiến trình | Mockito mock `PaymentPort` |
| Stub HTTP server | Request thực qua HTTP và response đã định trước | WireMock hoặc MockWebServer |
| Fake service | Một service nhỏ có state và API mô phỏng | In-memory inventory service |
| Provider sandbox | Kết nối với môi trường thử nghiệm của nhà cung cấp | Payment sandbox |

Mock server phù hợp khi muốn kiểm tra URL, method, header, body, serialization, timeout và mapping response của HTTP client. Nó vẫn không chứng minh provider thật hoạt động giống hoàn toàn, nhưng kiểm tra được nhiều chi tiết giao thức hơn mock object.

Ví dụ kịch bản HTTP có thể cấu hình server giả trả `503 Service Unavailable`, response chậm hoặc body không hợp lệ để kiểm tra retry, timeout và error mapping. Test cần xác minh client gửi đúng request và service phản ứng đúng.

## 11. Mô phỏng lỗi và tình huống bất thường

Một lợi ích lớn của double là tạo ra các điều kiện khó hoặc không an toàn khi tái hiện bằng dependency thật. Tuy nhiên, lỗi cần được mô phỏng ở đúng ranh giới và có expected behavior rõ.

Các tình huống thường cần kiểm tra:

- Timeout hoặc kết nối bị reset.
- HTTP 4xx/5xx và response body sai định dạng.
- Token hết hạn hoặc không đủ quyền.
- Rate limit và retry-after.
- Callback trùng hoặc đến sai thứ tự.
- Message được gửi lại hoặc xử lý nhiều lần.
- Dependency trả dữ liệu rỗng, thiếu field hoặc giá trị ngoài miền hợp lệ.
- File storage không sẵn sàng hoặc hết dung lượng.
- Clock lệch, thời gian hết hạn hoặc chuyển ngày.

Không nên dùng mock để mô phỏng tất cả lỗi một cách tùy tiện. Với timeout HTTP, một mock method trả `TimeoutException` kiểm tra nhánh xử lý exception trong service; một mock server trì hoãn response kiểm tra timeout thực của HTTP client. Hai test có mục tiêu khác nhau và bổ sung cho nhau.

## 12. Xác minh contract khi dùng test double

Test double chỉ biết hành vi mà người viết đã lập trình. Nếu stub trả response không còn đúng với API thật, test có thể pass trong khi production fail. Vì vậy, các ranh giới quan trọng cần có contract test.

Contract có thể gồm:

- HTTP method, path, query và header.
- Request/response schema, kiểu dữ liệu và field bắt buộc.
- Status code và error format.
- Message/event schema, version và semantics.
- Idempotency, retry và timeout behavior.
- Authentication, authorization và correlation metadata.

Contract test có thể chạy consumer/provider verification theo công cụ của dự án hoặc chạy client thật với mock server có expectation dựa trên schema được quản lý. Khi có provider sandbox, bổ sung integration test định kỳ để xác nhận contract được triển khai thực tế.

Không nên xem một stub response viết trực tiếp trong test là nguồn contract chính thức. Nếu response thay đổi, fixture và contract cần được cập nhật có review, không sửa stub để làm test xanh mà bỏ qua thay đổi API.

## 13. Chiến lược nhiều lớp: unit, component, contract và integration

Một chiến lược cân bằng dùng test double ở các lớp phù hợp và giữ một số test tích hợp với dependency thật.

| Lớp test | Dependency | Mục tiêu | Tốc độ/chi phí tương đối |
| --- | --- | --- | --- |
| Unit | Hầu hết collaborator được thay thế hoặc không cần | Kiểm tra logic nhỏ và nhánh nghiệp vụ | Nhanh, chi phí thấp |
| Component/service | Dependency ngoài được thay có chọn lọc; component chính chạy thật | Kiểm tra behavior qua interface của component | Nhanh đến trung bình |
| Contract | Client/provider contract được kiểm tra rõ | Phát hiện không tương thích giao tiếp | Trung bình |
| Integration | Một số dependency thật hoặc container/sandbox | Kiểm tra kết nối, serialization, transaction và tương tác | Chậm hơn, cần môi trường |
| End-to-end | Nhiều thành phần thật trong môi trường gần production | Kiểm tra hành trình người dùng quan trọng | Tốn kém nhất |

Không cần chạy mọi tổ hợp lỗi ở end-to-end. Unit/component test với stub có thể bao phủ nhiều response hiếm; integration test xác minh một số luồng thật; end-to-end tập trung vào hành trình rủi ro cao.

## 14. Thiết kế test double dễ bảo trì

Một double tốt có tên thể hiện vai trò, dữ liệu rõ và ít logic ẩn. Khi fake bắt đầu chứa nhiều nhánh phức tạp hoặc tái triển khai gần như toàn bộ production service, cần xem xét dùng dependency thật trong test integration hoặc tách simulator thành thành phần riêng.

Các nguyên tắc:

- Đặt tên theo hành vi, ví dụ `DecliningPaymentStub`, `InMemoryOrderRepository`.
- Dùng builder/factory để tạo response nhất quán.
- Tránh default response quá rộng khiến test vô tình pass khi code gọi sai.
- Cấu hình mock sát với mục tiêu của từng test.
- Chỉ verify interaction có ý nghĩa nghiệp vụ hoặc contract.
- Không chia sẻ mutable mock/fake giữa test chạy song song nếu không reset an toàn.
- Giữ fake đơn giản và ghi rõ các khác biệt so với implementation thật.
- Dọn state sau mỗi test hoặc tạo instance mới.
- Đưa contract/schema vào quản lý phiên bản nếu double mô phỏng giao thức.

### Tránh lenient mock che lỗi

Một mock được cấu hình quá rộng hoặc lenient có thể không báo khi code không còn dùng stub như dự kiến. Điều này làm test khó phát hiện thay đổi hành vi. Ưu tiên cấu hình tường minh và để framework cảnh báo unused stubbing khi phù hợp. Nếu cần lenient, giải thích lý do và giữ phạm vi nhỏ.

## 15. Quản lý thời gian, random và concurrency

Không phải dependency khó kiểm soát nào cũng là API bên ngoài. Clock, random generator, UUID generator và scheduler cũng có thể làm test khó tái lập.

Thay vì gọi trực tiếp thời gian hệ thống ở nhiều nơi, inject `Clock` hoặc abstraction tương đương. Test có thể dùng fixed clock để xác minh expiry, ngày nghiệp vụ và lịch chạy. Với random, inject generator có seed hoặc ID provider để test tái lập được. Với concurrency, ưu tiên synchronization primitive rõ ràng thay vì `sleep()` cố định.

Ví dụ:

```java
final class TokenService {
    private final Clock clock;

    TokenService(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}

@Test
void treatsTokenAsExpiredAtExpiryInstant() {
    Clock fixedClock = Clock.fixed(
        Instant.parse("2026-12-11T03:00:00Z"),
        ZoneOffset.UTC
    );
    TokenService service = new TokenService(fixedClock);

    assertTrue(service.isExpired(Instant.parse("2026-12-11T03:00:00Z")));
}
```

Test không cần đợi đồng hồ thật chạy tới thời điểm hết hạn. Nó kiểm tra trực tiếp boundary của quy tắc thời gian.

## 16. Những dấu hiệu đang mock sai ranh giới

Một số dấu hiệu cho thấy test đang phụ thuộc quá sâu vào chi tiết triển khai:

- Một test cần mock quá nhiều class nội bộ để gọi một hành vi đơn giản.
- Chỉ cần đổi tên method hoặc tách class đã làm hàng loạt test thất bại dù behavior không đổi.
- Test verify thứ tự gọi nội bộ không có ý nghĩa với contract.
- Stub trả đúng kết quả mong đợi nhưng không kiểm tra request đầu vào.
- Không có contract/integration test nào xác minh dependency thật.
- Fake có nhiều logic và bug riêng, khác xa implementation production.
- Test dùng mock database nên không phát hiện constraint, transaction hoặc query sai.
- Test mock HTTP client nên không phát hiện URL, header hoặc serialization sai.

Khi gặp các dấu hiệu này, xem lại ranh giới domain/adapter, đưa dependency ra interface rõ ràng và phân bổ lại kiểm tra giữa unit, component, contract và integration.

## 17. Ví dụ xuyên suốt: kiểm thử thanh toán đơn hàng

Giả sử `OrderService` cần tính tổng đơn, gửi yêu cầu tới payment gateway, cập nhật trạng thái và phát sự kiện `OrderPaid` khi giao dịch thành công.

Một bộ test hợp lý có thể được tổ chức như sau:

| Test | Dependency được thay thế | Điều cần xác minh |
| --- | --- | --- |
| Unit: tính tổng đơn | Không cần dependency ngoài | Giá, thuế, phí và giảm giá đúng |
| Service: thanh toán thành công | Stub gateway, fake repository, mock event publisher | Đơn chuyển `PAID`, lưu transaction ID, phát một event |
| Service: gateway từ chối | Stub gateway trả declined | Đơn không chuyển `PAID`, không phát `OrderPaid` |
| Service: gateway timeout | Stub ném timeout | Trạng thái và retry policy đúng |
| Service: callback trùng | Fake/controlled event store | Chỉ ghi nhận một giao dịch theo idempotency rule |
| HTTP adapter test | Mock HTTP server | URL, header, payload, timeout và mapping response đúng |
| Contract test | Contract đã version hóa/provider verification | Schema và semantics tương thích |
| Integration test | Database/broker thật trong container, gateway sandbox hoặc simulator | Transaction, event và callback phối hợp đúng |
| End-to-end | Các thành phần chính trong staging | Người dùng hoàn tất hành trình đặt hàng/thanh toán |

Trong service test, không cần kết nối payment provider thật cho mọi tình huống declined, timeout hoặc callback lặp. Stub cho phép tạo những phản hồi đó một cách lặp lại. Tuy nhiên, cần có test adapter với HTTP thật tới mock server và integration test định kỳ với sandbox để xác minh request/response contract.

Nếu mock event publisher, test có thể verify `OrderPaid` được phát một lần với đúng order ID. Nhưng test đó không chứng minh broker thật nhận message, consumer xử lý thành công hoặc event được lưu bền vững. Các khía cạnh đó thuộc integration test với broker thật hoặc test contract của message pipeline.

## 18. Checklist lựa chọn và sử dụng mock, stub, fake

Trước khi thay một dependency bằng test double, hãy xác nhận:

- [ ] Mục tiêu test đã rõ: kiểm tra response, tương tác, state hay contract?
- [ ] Ranh giới dependency được xác định qua interface/API/port có ý nghĩa.
- [ ] Phần hành vi nằm trong phạm vi test vẫn được thực thi thật.
- [ ] Double được chọn đúng mục đích: stub, mock, fake hoặc spy.
- [ ] Response và dữ liệu test phản ánh contract đã thống nhất.
- [ ] Mock chỉ verify tương tác có ý nghĩa, tránh phụ thuộc chi tiết nội bộ.
- [ ] Fake đủ đơn giản và giới hạn của nó được ghi nhận.
- [ ] Test bao phủ lỗi, timeout, retry và dữ liệu bất thường cần thiết.
- [ ] Có contract/integration test cho các ranh giới quan trọng.
- [ ] State của double được cô lập giữa test và worker song song.
- [ ] Không có side effect thật ngoài ý muốn khi dùng spy hoặc adapter thật.
- [ ] Report cho biết dependency nào là thật, mock, stub, fake hoặc sandbox.

Mock, stub và fake giúp kiểm soát dependency để test nhanh, ổn định và bao phủ được nhiều tình huống lỗi. Hiệu quả của chúng phụ thuộc vào việc thay đúng ranh giới và giữ thật phần hành vi cần xác minh. Khi test double được dùng có chủ đích, contract được quản lý và integration test vẫn kiểm tra các kết nối quan trọng, test suite vừa dễ tái lập vừa giảm nguy cơ tạo cảm giác an toàn giả về hệ thống bên ngoài.
