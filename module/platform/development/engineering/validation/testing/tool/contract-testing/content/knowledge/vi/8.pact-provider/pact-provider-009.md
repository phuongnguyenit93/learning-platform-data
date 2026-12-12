# Phạm vi cho phép khi thay thế các phụ thuộc phía sau provider

## Mục tiêu bài học

Khi xác minh Pact tại **provider**, ta muốn chứng minh rằng phiên bản provider đang được kiểm thử thực sự đáp ứng các tương tác do consumer yêu cầu. Tuy nhiên, provider thường còn gọi cơ sở dữ liệu, một dịch vụ bên thứ ba, hàng đợi, hệ thống thanh toán hoặc một API nội bộ khác. Nếu mọi phụ thuộc đều chạy thật, bài kiểm thử khó lặp lại và dễ hỏng vì môi trường. Nếu giả lập quá sâu, bài kiểm thử có thể xanh dù API thực tế trả sai.

Sau bài này, bạn có thể:

- Xác định **ranh giới cần giữ thật** khi chạy Pact provider verification trong ứng dụng Java/Spring.
- Phân loại phụ thuộc phía sau provider: phụ thuộc có thể thay thế, phụ thuộc nên dùng bản test thực và phần không được giả lập nếu muốn kiểm tra hợp đồng có ý nghĩa.
- Thiết lập **provider state** và dữ liệu cô lập, thay thế đúng cổng kết nối bên ngoài bằng mock/stub hoặc fake có kiểm soát.
- Phân biệt xác minh **hợp đồng consumer–provider** với kiểm thử adapter, cơ sở dữ liệu, tính đúng nghiệp vụ và kiểm thử end-to-end.
- Thiết kế bằng chứng kiểm thử và cổng CI/CD để tránh tình trạng Pact xanh nhưng triển khai thực tế phá vỡ tích hợp.

## 1. Hỏi đúng câu: Ta đang chứng minh điều gì?

Giả sử hệ thống có ba thành phần:

- **Checkout** gọi Orders API để đọc trạng thái đơn hàng; Checkout là *consumer* của Orders.
- **Orders** là *provider* của API mà Checkout dùng. Orders có controller, service, repository, serializer và xử lý lỗi.
- **Carrier** là dịch vụ vận chuyển mà Orders gọi để lấy trạng thái giao hàng; Carrier là một **downstream dependency** theo góc nhìn của Orders.

Checkout cần tương tác sau:

~~~http
GET /api/v1/orders/ord-42 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord-42",
  "totalMinor": 125000,
  "deliveryStatus": "READY"
}
~~~

Pact consumer test của Checkout mô tả request, response và các matching rule mà Checkout thực sự phụ thuộc. **Pact provider verification** gửi request tương ứng đến bản Orders đang chạy và so khớp response với Pact. Nó cần chứng minh rằng Orders nhận HTTP request, tìm thông tin đơn hàng, ghép dữ liệu, serialize JSON và trả response đúng cam kết.

Nhưng để thực hiện phép thử đó, **không bắt buộc phải gọi Carrier thật**. Nếu Carrier được thay bằng một adapter giả cung cấp dữ liệu ổn định, phép thử vẫn có giá trị đối với **hợp đồng giữa Checkout và Orders** — với điều kiện code Orders chịu trách nhiệm xử lý request và response vẫn chạy thật.

~~~mermaid
flowchart LR
    P["Pact verifier gửi HTTP request"] --> C["Orders: routing / filter / controller"]
    C --> S["Orders: service và mapping"]
    S --> D["Orders: repository + test database"]
    S --> G["Orders: CarrierGateway"]
    G --> F["Stub hoặc mock Carrier"]
    S --> R["Orders: JSON / HTTP response thật"]
    R --> V["Pact so khớp response"]
~~~

**Ranh giới kiểm chứng** là interface mà Checkout nhìn thấy ở Orders. Thay thế các lời gọi **đi ra khỏi Orders** có thể hợp lý; thay thế chính cơ chế Orders tạo response tại interface đó có thể làm mất giá trị bằng chứng.

## 2. Các khái niệm dễ nhầm

| Khái niệm | Vai trò trong tình huống Orders | Câu hỏi cần trả lời |
| --- | --- | --- |
| Consumer | Checkout | Checkout phụ thuộc những hành vi nào? |
| Provider under verification | Orders | Bản build Orders có thực hiện được Pact không? |
| Downstream dependency | Carrier, cổng thanh toán, hệ thống thông báo | Đầu ra nào cần điều khiển để bài test ổn định? |
| Test double | Mock, stub, fake của CarrierGateway | Nó thay thế **phụ thuộc nào** và làm mất phạm vi kiểm chứng nào? |
| Provider state | Cấu hình trạng thái để Orders trả response có ý nghĩa | Cần seed đơn hàng, dữ liệu hoặc hành vi downstream nào trước request? |
| Pact Broker | Nơi quản lý Pact và kết quả xác minh theo version | Cặp consumer/provider version nào đã được xác minh? |

**Mock** thường là đối tượng có hành vi được lập trình và có thể ghi nhận lời gọi; **stub** trả response đã định nghĩa; **fake** có triển khai đơn giản nhưng hoạt động, như in-memory repository. Trong thực tế các tên đôi khi dùng lẫn nhau, nên điều quan trọng là **double đang thay thế phần nào**, không phải tên class.

**Provider state** không phải là nơi giả lập toàn bộ API response. Nó là bước chuẩn bị điều kiện cần thiết để **provider thật** tự sinh response, chẳng hạn tạo bản ghi ord-42 và cho CarrierGateway trả trạng thái READY.

## 3. Nguyên tắc quyết định phạm vi giả lập

Một tiêu chí thực dụng:

> Trong provider verification, giữ thật những thành phần thực hiện cam kết quan sát được của provider; chỉ thay thế phụ thuộc bên ngoài hoặc những adapter có lý do cô lập rõ ràng, và bổ sung bài test khác cho phần bị thay thế.

### 3.1. Bản đồ các thành phần

| Thành phần khi xác minh HTTP API | Cách xử lý khuyến nghị | Rủi ro nếu giả lập |
| --- | --- | --- |
| HTTP route, HTTP method, path, query, status | **Chạy thật** qua ứng dụng/controller | Không phát hiện route hoặc mã trạng thái bị đổi |
| JSON serialization, DTO, header, content type | **Chạy thật** | Hợp đồng xanh dù Jackson đổi tên field hoặc đổi kiểu |
| Validation và exception mapping | **Chạy thật** nếu hành vi thuộc Pact | Không phát hiện 400/404/409 bị đổi thành response khác |
| Authentication/authorization ở endpoint | **Chạy thật** nếu consumer phụ thuộc vào đó; dùng credential test | Bỏ lọt thay đổi header/token hoặc 401/403 |
| Service logic tạo response của provider | **Chạy thật** trong phạm vi tương tác được verify | Mock service trả sẵn DTO làm test gần như vô nghĩa |
| Repository/data store do Orders sở hữu | Ưu tiên **database test thực với fixture**; fake/mock chỉ khi cân nhắc phạm vi | Có thể bỏ sót query, mapping và vấn đề transaction/schema |
| Client gọi Carrier qua network | **Có thể stub/mock/fake** tại ranh giới outbound | Không kiểm tra adapter HTTP, timeout, error translation của client đó |
| External email/SMS, Kafka publisher, telemetry | **Có thể thay thế** nếu side effect không nằm trong Pact đang kiểm tra | Không kiểm tra việc phát thông điệp hay gửi email |
| Đồng hồ, random ID, nguồn dữ liệu biến động | Có thể cố định hoặc inject nguồn deterministic | Nếu mock sai mức, có thể che lỗi định dạng/ý nghĩa |
| Web server HTTP của Orders | Nên dùng server thật hoặc HTTP layer thực phù hợp | Kiểm thử quá thấp tầng có thể bỏ sót cấu hình production |

Đây là **khuyến nghị theo mức bằng chứng**, không phải lệnh bắt buộc mọi test phải dùng cùng một kiến trúc. Một contract test dùng MockMvc vẫn có thể đủ để chứng minh routing/serialization/controller nếu cấu hình thật được nạp; một test dùng cổng HTTP ngẫu nhiên giúp kiểm tra thêm lớp network/server. Cần ghi rõ mức nào được sử dụng.

### 3.2. Ba câu hỏi trước khi thay thế một dependency

1. **Dependency nằm phía nào của ranh giới?** Nếu đó là client gọi hệ thống ngoài, thay thế thường hợp lý. Nếu đó là controller hoặc response mapper của Orders, thay thế sẽ đi vào vùng đang cần kiểm tra.
2. **Nó ảnh hưởng cam kết nào của Pact?** Nếu consumer phụ thuộc vào việc Orders chuyển timeout Carrier thành 503 với mã lỗi cụ thể, test phải đi qua logic chuyển lỗi đó; có thể cho mock Carrier *ném timeout*, nhưng không mock sẵn controller trả 503.
3. **Phần bị cô lập có bài test khác bảo vệ không?** Mock CarrierGateway bỏ qua cách adapter xây HTTP request, parse response và xử lý lỗi network. Cần kiểm tra adapter với stub HTTP hoặc kiểm thử tích hợp tương ứng.

## 4. Ví dụ cụ thể: giữ Orders thật, thay CarrierGateway

Giả sử Orders có kiến trúc sau:

~~~text
GET /api/v1/orders/{id}
  -> OrderController
  -> OrderService
       -> OrderRepository (PostgreSQL)
       -> CarrierGateway (gọi Carrier API)
  -> OrderResponseMapper
  -> Jackson / HTTP response
~~~

**Điều cần xác minh:** Orders trả đúng status 200, Content-Type, id, totalMinor và deliveryStatus mà Checkout đã mô tả trong Pact. Carrier là nhà cung cấp trạng thái phía sau Orders; không thuộc hợp đồng trực tiếp giữa Checkout và Orders.

### 4.1. Pact ở phía consumer

Ví dụ rút gọn bằng Pact JVM Java DSL (các import và dependency được lược bỏ):

~~~java
@Pact(consumer = "checkout", provider = "orders")
RequestResponsePact orderReady(PactDslWithProvider builder) {
    return builder
        .given("order ord-42 exists and carrier reports READY")
        .uponReceiving("checkout reads an order")
        .path("/api/v1/orders/ord-42")
        .method("GET")
        .headers("Accept", "application/json")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringType("id", "ord-42")
            .numberType("totalMinor", 125000)
            .stringValue("deliveryStatus", "READY"))
        .toPact();
}
~~~

Ở ví dụ này, id và totalMinor được khai báo theo kiểu, trong khi deliveryStatus được cố định bằng giá trị READY. Đó là **quyết định của Checkout**: nếu Checkout chỉ cần trạng thái thuộc một tập enum, có thể thiết kế matching rule thích hợp; nếu hành vi UI phụ thuộc đúng READY, cần interaction mô tả READY.

Pact test ở phía Checkout chỉ mô phỏng provider. Để biết Orders thật có đáp ứng được Pact, phải chạy **provider verification**.

### 4.2. Provider verification với Spring Boot và dependency giả

Một lớp test minh họa chạy Orders qua HTTP thật:

~~~java
@Provider("orders")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrdersPactProviderTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderRepository orderRepository;

    // Spring Framework 6.2+; dự án cũ có thể dùng @MockBean.
    @MockitoBean
    CarrierGateway carrierGateway;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("order ord-42 exists and carrier reports READY")
    void readyOrder() {
        orderRepository.deleteAll();
        orderRepository.save(
            new OrderEntity("ord-42", 125000, "trk-42")
        );
        when(carrierGateway.statusFor("trk-42"))
            .thenReturn("READY");
    }

    @State("order ord-404 does not exist")
    void missingOrder() {
        orderRepository.deleteAll();
    }
}
~~~

**Đây là khung minh họa**, chưa phải file Java biên dịch độc lập: OrderEntity, OrderRepository và CarrierGateway là lớp của ứng dụng; cần các import, dependency Pact/Spring/Mockito, cấu hình Broker, test database và các Pact tương ứng. `@MockitoBean` là annotation của Spring Framework 6.2 trở lên; phiên bản Spring Boot cũ thường dùng `@MockBean`. Nếu Orders có xác thực, còn phải cấu hình credential test hợp lệ.

Các điểm quan trọng:

- `@SpringBootTest(RANDOM_PORT)` chạy ứng dụng Spring Boot; Pact gửi request vào HTTP port thật.
- `@Provider` chọn provider name khớp với Pact; `@PactBroker` là cách lấy Pact từ Broker theo cấu hình của dự án.
- `@State` chuẩn bị trạng thái trước interaction, tạo dữ liệu ord-42 và phản hồi của CarrierGateway. Nó không tự trả HTTP response cho Pact.
- **OrderController, OrderService, response mapper và Jackson vẫn chạy thật**. Nếu controller đổi `totalMinor` thành `amount`, verification phải báo lỗi dù CarrierGateway là mock.
- `@MockitoBean` chỉ thay một **cổng outbound**. Nó không chứng minh HTTP client adapter gọi Carrier đúng path/header; phần đó cần test riêng.

Ví dụ cần reset mock và fixture theo cơ chế test phù hợp để không có trạng thái rò rỉ giữa các interaction. Khi dùng chung database, xóa dữ liệu toàn cục có thể xung đột với test chạy song song; ưu tiên database/schema/container riêng hoặc cơ chế seed/reset cô lập.

### 4.3. Điều tuyệt đối nên tránh

Ví dụ sau làm suy yếu provider verification:

~~~java
// Phản ví dụ: giả lập chính service tạo response của Orders.
@MockitoBean
OrderService orderService;

@State("order ord-42 exists and carrier reports READY")
void ready() {
    when(orderService.getOrder("ord-42"))
        .thenReturn(new OrderResponse(
            "ord-42", 125000, "READY"
        ));
}
~~~

Nếu OrderService chứa logic mapping, validation hoặc tính giá, test này không còn chạy phần logic đó. Test có thể xanh trong khi implementation thật chuyển status sai, làm tròn giá sai hoặc gọi sai repository. Nó vẫn có thể kiểm tra một số phần của HTTP controller/serialization, nhưng **không đủ để kết luận provider triển khai tương tác chính xác từ đầu đến cuối trong phạm vi ứng dụng**.

Một phản ví dụ tệ hơn là trả response trực tiếp trong test controller hoặc dùng mock HTTP server **thay cho chính Orders**. Khi đó Pact chỉ so khớp một response do test tự tạo; bản build provider không được kiểm chứng.

## 5. Thay mock object bằng stub HTTP khi cần bao phủ adapter

Có hai kiểu thay thế một phụ thuộc bên ngoài, với hai mức bằng chứng khác nhau:

| Cách làm | Phần thực tế được kiểm tra | Phần không được kiểm tra |
| --- | --- | --- |
| Mock `CarrierGateway` interface bằng Mockito | Orders controller/service/mapping; phản ứng của Orders với giá trị hoặc lỗi do gateway trả | HTTP client adapter, base URL, header, JSON mapping từ Carrier |
| Cho Orders gọi một HTTP stub như WireMock/MockWebServer | Orders và adapter HTTP Carrier: phương thức/path/header/request parser/response parser tới stub | Carrier production thực, xác thực production và độ ổn định mạng thật |
| Gọi Carrier thật trong môi trường tích hợp | Đường đi network qua hai ứng dụng nếu điều kiện test ổn định | Vẫn có thể không đại diện mọi trạng thái production, và test dễ phụ thuộc môi trường |

Nếu Orders cần chứng minh việc chuyển response Carrier sang response Checkout, một **HTTP stub ở ranh giới Carrier** có thể phù hợp hơn Mockito tại gateway.

Ví dụ stub HTTP diễn tả Carrier response:

~~~json
{
  "request": {
    "method": "GET",
    "url": "/v1/tracking/trk-42"
  },
  "response": {
    "status": 200,
    "headers": {
      "Content-Type": "application/json"
    },
    "jsonBody": {
      "trackingCode": "trk-42",
      "state": "READY"
    }
  }
}
~~~

Đây là ví dụ một mapping WireMock. Trong test, cấu hình `carrier.base-url` trỏ tới WireMock chạy ở port test, để **CarrierHttpClient của Orders vẫn thật**. Provider Pact verification đi qua adapter HTTP trước khi tạo response Checkout. Khi đó lỗi Orders gửi sai đường dẫn hoặc parse sai trường `state` có thể bị phát hiện.

Spring Cloud Contract cũng có thể tạo **stub artifact** cho phụ thuộc Carrier nếu Carrier công bố hợp đồng qua Spring Cloud Contract. Orders có thể dùng Stub Runner trong các test tích hợp downstream. Điều này bổ sung kiểm soát cho hợp đồng Orders–Carrier; nó **không thay thế** việc Orders phải xác minh Pact do Checkout tạo ra.

### Chọn độ sâu theo mục đích

**Nếu mục tiêu duy nhất** là xác minh các cam kết Checkout–Orders, mock gateway ở ngoài phạm vi là một lựa chọn hợp lệ khi phần mapping nội bộ được giữ thật. **Nếu mục tiêu còn bao gồm cách Orders tích hợp Carrier**, dùng HTTP stub và thêm test riêng cho adapter. Không ép một bài Pact provider test duy nhất phải chứng minh đồng thời mọi lời gọi mạng và mọi thuộc tính vận hành của hệ thống.

## 6. Database có phải phụ thuộc được thay thế không?

Database nằm phía sau provider, nhưng không phải lúc nào cũng nên mock. Nó có thể quyết định trực tiếp response và làm phát sinh lỗi ở câu SQL, ORM mapping, transaction, timezone hoặc serialization từ entity sang DTO.

### Lựa chọn theo độ tin cậy

1. **Test database gần production** (ví dụ PostgreSQL trong Testcontainers): phù hợp khi provider state tạo dữ liệu và endpoint đọc nó. Giúp kiểm tra repository/ORM/query với hành vi sát thực tế.
2. **In-memory database**: thiết lập nhanh, nhưng có thể khác production về SQL dialect, constraint và transaction. Chỉ dùng khi các khác biệt này được chấp nhận hoặc đã có test bảo vệ.
3. **In-memory fake repository**: hữu ích cho contract test tập trung vào mapping và response. Phải hiểu rằng query/ORM không còn nằm trong phạm vi xác minh.
4. **Mockito mock repository**: cách cô lập hẹp nhất. Có thể hợp lệ với bài test HTTP/controller nếu phần persistence được kiểm tra ở nơi khác, nhưng khó chứng minh behavior tích hợp của provider nếu quá nhiều logic dựa vào repository thật.

Hãy phân biệt **tính lặp lại** với **mức thực tế**: dữ liệu giả không bắt buộc database phải giả. Một PostgreSQL test container với bản ghi giả `ord-42` vừa cô lập dữ liệu vừa kiểm tra implementation repository thực.

### Provider state phải chuẩn bị điều kiện, không viết thay kết quả

Ví dụ hai trạng thái:

| Provider state | Fixture | Kỳ vọng tương tác |
| --- | --- | --- |
| `order ord-42 exists and carrier reports READY` | Bản ghi ord-42 có totalMinor=125000 và trackingCode=trk-42; CarrierGateway trả READY | 200 với body hợp lệ |
| `order ord-404 does not exist` | Không có bản ghi ord-404 | 404 và mã lỗi đã cam kết |

Trong state thứ hai, nếu implementation vô tình trả 200 cho đơn không tồn tại, provider verification cần phát hiện. Không được mock OrderService để trả sẵn 404 chỉ vì muốn test đi qua.

**Cô lập dữ liệu** phải đảm bảo state 200 không còn tồn tại khi kiểm tra 404. Một chiến lược phù hợp là tạo schema/database riêng cho mỗi test suite, reset fixture trước interaction và tránh chạy song song vào cùng bảng nếu không có cơ chế khóa.

## 7. Kiểm tra lỗi và hành vi suy giảm của downstream

Thay thế downstream không có nghĩa chỉ trả phản hồi “thành công”. Nếu Checkout phụ thuộc vào hành vi khi Carrier timeout hoặc trả lỗi, provider Pact cần chứa tương tác tương ứng, còn provider state điều khiển phụ thuộc giả để kích hoạt đúng nhánh xử lý.

Giả sử hợp đồng đã thống nhất:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{
  "code": "DELIVERY_STATUS_UNAVAILABLE"
}
~~~

Một trạng thái kiểm thử phía Orders có thể như sau:

~~~java
@State("carrier cannot provide status for ord-42")
void carrierUnavailable() {
    orderRepository.deleteAll();
    orderRepository.save(
        new OrderEntity("ord-42", 125000, "trk-42")
    );

    when(carrierGateway.statusFor("trk-42"))
        .thenThrow(new CarrierUnavailableException());
}
~~~

Lưu ý: cách này kiểm tra **OrderService và exception handler của Orders** có chuyển lỗi gateway thành response 503 đúng cam kết hay không. Nó **không kiểm tra** adapter thực sẽ ném `CarrierUnavailableException` khi HTTP timeout, 502 hoặc kết nối bị ngắt. Cần một test adapter riêng, ví dụ HTTP stub gây chậm, trả mã 5xx hoặc ngắt kết nối để xác nhận mapping lỗi.

Một bảng tình huống:

| Tín hiệu từ downstream | Bằng chứng cần kiểm tra ở provider | Test bổ sung ngoài Pact |
| --- | --- | --- |
| Carrier trả trạng thái READY | Orders ánh xạ đúng deliveryStatus và JSON | Adapter parse response Carrier đúng |
| Carrier báo tracking code không tồn tại | Orders trả error/status đã cam kết với Checkout | Adapter phân biệt 404 Carrier với lỗi kết nối |
| Carrier timeout | Orders trả 503 hoặc fallback theo thỏa thuận | HTTP timeout, retry và circuit breaker thực |
| Carrier trả malformed JSON | Orders xử lý lỗi có kiểm soát | Decoder/deserializer và logging adapter |
| Event publisher không khả dụng | Chỉ đưa vào Pact nếu làm thay đổi response mà consumer dựa vào | Contract/event test hoặc resilience test riêng |

Không thêm lỗi 503 vào Pact chỉ để “bao phủ hết hệ thống” nếu Checkout không phụ thuộc vào tương tác đó. Pact nên diễn tả kỳ vọng của consumer; các lỗi vận hành nội bộ có thể phù hợp hơn với integration/resilience tests.

## 8. Tác động tới bảo mật, xác thực và side effect

### 8.1. Xác thực phía trước provider

Nếu Checkout gửi `Authorization: Bearer ...` và phụ thuộc vào mã lỗi 401/403, security filter và chính sách bảo vệ endpoint thuộc **phạm vi contract**. Có thể giả lập issuer hoặc khóa ký, sử dụng token test và môi trường OAuth/JWKS giả, nhưng không nên vô hiệu hóa toàn bộ Spring Security rồi kết luận hợp đồng xác thực đã được kiểm tra.

Với Pact provider verification qua HTTP, việc dùng một annotation test bypass security có thể làm request không đi qua cơ chế mà consumer thực sự gặp. Hãy chọn credential test hợp lệ và giữ bộ lọc cần kiểm chứng. Nếu test cố tình chỉ xác minh response nghiệp vụ mà không kiểm tra auth, ghi rõ giới hạn bằng chứng và có security test khác.

### 8.2. Side effect phía sau provider

Sau GET, Orders có thể ghi audit log, phát sự kiện hoặc đẩy metric. Những side effect không được Checkout quan sát trong HTTP response có thể được thay thế trong Pact verification để tránh gây tác động ra môi trường ngoài.

Nhưng nếu Checkout phụ thuộc vào việc POST tạo đơn dẫn đến một event hoặc một trạng thái truy vấn tiếp theo, **không được lờ đi hành vi đó chỉ vì nó ở phía sau provider**. Hãy xác định hợp đồng đúng loại (HTTP interaction, message Pact, hoặc kiểm thử quy trình riêng) và test trên ranh giới quan sát được của consumer.

Ví dụ: mock KafkaPublisher cho phép xác minh HTTP 201 của POST /orders, nhưng **không chứng minh** event OrderCreated được publish với schema đúng. Cần test message contract hoặc adapter/message publishing tương ứng.

## 9. Các mức test cần phối hợp

Pact provider verification là **một lớp bằng chứng**, không thay thế tất cả loại test.

| Loại kiểm thử | Câu hỏi trả lời | Phụ thuộc thường thay thế |
| --- | --- | --- |
| Unit test service | Quy tắc tính toán/nhánh lỗi của Orders có đúng? | Repository, gateway có thể mock |
| Pact provider verification | Orders build này có đáp ứng tương tác Checkout đang dùng? | Carrier và side effect bên ngoài có thể stub; giữ HTTP/logic response thật |
| Adapter integration test | CarrierHttpClient gửi/đọc đúng request, header, timeout, lỗi? | Carrier thật được thay bằng WireMock/MockWebServer |
| Repository integration test | SQL/ORM/migration/query có đúng với database mục tiêu? | Dùng database test thực, không mock repository |
| Message contract test | Event xuất ra có schema mà consumer của event cần? | Broker hoặc transport có thể dùng test infrastructure |
| End-to-end/smoke test | Nhiều service đang triển khai có kết nối được không? | Ít giả lập hơn, phụ thuộc môi trường thật hơn |
| Load/resilience test | Thời gian đáp ứng, retry, circuit breaker dưới tải có đúng? | Phụ thuộc thiết lập thử nghiệm chuyên biệt |

Với một API quan trọng, tổ hợp thường có giá trị là **Pact provider verification với downstream stub + adapter integration tests + repository tests + một số smoke tests qua môi trường tích hợp**. Mỗi lớp có mục tiêu riêng, vì vậy một bài test xanh phải được diễn giải đúng theo lớp của nó.

### Hai lỗi về phạm vi bằng chứng

**Lỗi A: “Pact xanh nên downstream hoạt động đúng.”** Không có căn cứ nếu CarrierGateway bị mock. Pact chỉ chứng minh Orders đã xử lý phản hồi mô phỏng theo hợp đồng với Checkout.

**Lỗi B: “Không mock gì mới là contract test thật.”** Gọi toàn bộ dependency thật có thể khiến test không ổn định hoặc phụ thuộc trạng thái môi trường. Pact không yêu cầu phải thử toàn bộ hệ thống end-to-end; nó yêu cầu xác minh đúng **provider thực tại ranh giới hợp đồng**.

## 10. Checklist thực hành khi quyết định thay thế dependency

Trước khi tạo provider verification test, trả lời:

1. **Pact này được viết bởi consumer nào, mô tả HTTP/message interface nào?**
2. **Request của verifier có đi qua HTTP routing, filter, DTO serialization và exception handler thật của provider không?**
3. **Những lớp nào thực sự quyết định status, body và header mà Pact so khớp? Chúng có bị mock không?**
4. **Dependency cần cô lập ở đâu?** Chọn interface outbound hoặc remote HTTP endpoint, tránh mock controller/service xây response.
5. **Provider state tạo dữ liệu gì?** Cần đảm bảo độc lập giữa các interaction và không sử dụng dữ liệu production.
6. **Double mô phỏng đủ cả thành công và nhánh lỗi consumer phụ thuộc chưa?** Nếu không, tạo thêm state và test có mục tiêu.
7. **Phần code không chạy vì mock được kiểm thử ở đâu?** Gắn với adapter/database/message tests tương ứng.
8. **Kết quả verification gắn với provider version, consumer Pact version và môi trường triển khai nào?** Không dùng kết quả của build cũ để quyết định bản mới.

Một quy trình lựa chọn nhanh:

~~~mermaid
flowchart TD
    A["Muốn thay thế một dependency trong provider test"] --> B{"Nó có tạo response ở ranh giới Pact?"}
    B -- "Có" --> C["Giữ code thật; tạo fixture ở phía sau"]
    B -- "Không, là outbound" --> D{"Cần kiểm tra adapter HTTP thật?"}
    D -- "Có" --> E["Dùng HTTP stub / test server"]
    D -- "Không" --> F["Mock hoặc fake gateway"]
    C --> G["Chạy Pact verification qua provider build"]
    E --> G
    F --> G
    G --> H["Bổ sung test cho phần bị cô lập và ghi lại phạm vi"]
~~~

## 11. Dấu hiệu provider test đã bị cô lập quá mức

| Dấu hiệu | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Pact gửi request tới stub server đại diện cho Orders | Không hề xác minh Orders build thật | Trỏ verifier tới Orders application/controller thật |
| Mock cả OrderService và OrderResponseMapper | Response được dựng gần như hoàn toàn trong test | Giữ logic/mapping thật; chỉ mock CarrierGateway |
| Thêm provider state chỉ để trả một DTO cố định | Test bỏ qua dữ liệu và chuyển đổi thực | Seed state ở database/gateway, để Orders tự trả response |
| Tắt security nhưng vẫn tuyên bố verify auth contract | Không chạy bộ lọc/kiểm tra token | Dùng test issuer/token hoặc test security riêng |
| Dùng H2 rồi coi là đã kiểm tra PostgreSQL query | Hai database có thể xử lý SQL khác nhau | Thêm repository test với PostgreSQL thực trong test container |
| Mock gateway timeout rồi kết luận retry hoạt động | Mock exception không tạo kết nối mạng/độ trễ thật | Dùng WireMock hoặc test resilience xác minh retry/timeout |
| Mỗi state ghi dữ liệu vào cùng database dùng chung | Interaction khác làm thay đổi response | Cô lập schema/container và reset fixture có kiểm soát |
| Provider verification xanh trên bản cũ | Không chứng minh candidate mới an toàn | Publish verification gắn đúng commit/build/version |
| Kết quả Pact xanh nhưng client Carrier parse sai JSON | Adapter HTTP đã bị mock | Thêm adapter integration test hoặc verify qua HTTP stub |

## 12. Tích hợp vào CI/CD và quản lý phiên bản

Trong mô hình consumer-driven contract:

1. **Checkout CI** chạy Pact consumer tests và publish Pact của Checkout với consumer version/branch xác định lên **Pact Broker**.
2. **Orders CI** build ứng dụng, khởi chạy provider verification với fixture cô lập và downstream doubles được cấu hình rõ.
3. Verifier lấy Pact phù hợp từ Broker, gửi request vào bản Orders đang kiểm tra và công bố **verification result gắn provider version**.
4. Pipeline chạy thêm các bài test adapter/database cần thiết để bảo vệ phần được thay thế.
5. Trước khi deploy, dùng thông tin Pact Broker (chẳng hạn `can-i-deploy`) và dữ liệu phiên bản đã deploy/released trong môi trường đích để xem **có đủ bằng chứng tương thích** hay không.

~~~mermaid
sequenceDiagram
    participant C as Checkout CI
    participant B as Pact Broker
    participant P as Orders CI
    participant D as Stub Carrier / test DB
    C->>B: Publish Pact với Checkout version
    P->>B: Lấy Pact cần verify
    P->>D: Chuẩn bị provider state
    P->>P: Gửi request HTTP tới Orders build thật
    P->>D: Orders gọi downstream stub và test DB
    P->>P: So khớp response với Pact
    P->>B: Publish verification với Orders version
    P->>P: Chạy adapter và repository tests
    P->>B: Kiểm tra khả năng deploy đúng môi trường
~~~

Khi nhận kết quả **PASS**, cần hiểu chính xác: “Phiên bản Orders X đã đáp ứng các tương tác Pact được chọn trong điều kiện provider state và phụ thuộc được mô phỏng theo cấu hình test”. Kết quả không có nghĩa “Carrier production đã được xác nhận hoạt động”.

Nếu dùng **Spring Cloud Contract** để sinh stub cho Carrier, phải biết stub đến từ phiên bản hợp đồng nào và bản Carrier nào đã được xác minh. Stub chạy được trong Orders CI vẫn không chứng minh Carrier production hiện hành có cùng hành vi nếu không có verification tương ứng.

## 13. Tình huống áp dụng: thay đổi lỗi Carrier ảnh hưởng Checkout

Trước đây Carrier trả `state: "READY"`; Orders chuyển thành `deliveryStatus: "READY"`. Sau một thay đổi, Carrier bắt đầu trả `state: "QUEUED"` hoặc trả HTTP 404 cho tracking code chưa tồn tại.

Phân tích theo từng lớp:

- **Pact Checkout–Orders:** Nếu Checkout không biết trạng thái QUEUED, nó có thể crash hoặc hiển thị sai. Thêm provider state thích hợp và Pact interaction khi Checkout thực sự phụ thuộc hành vi đó.
- **Adapter Orders–Carrier:** Test với HTTP stub để bảo đảm adapter parse QUEUED hoặc 404 theo đúng quy ước mới; nếu Orders chưa hỗ trợ, kiểm tra phải thất bại.
- **Logic Orders:** Giữ mapper thực để quyết định QUEUED được chuyển thành trạng thái công khai nào (ví dụ PENDING), không mock nó thành một OrderResponse hợp lệ.
- **Thay đổi tương thích:** Nếu Orders sắp bổ sung một giá trị enum mới trong response Checkout, phải xác minh Checkout hiện tại có xử lý được trước khi triển khai. Provider có thể dùng trạng thái trung gian hoặc version hóa API khi cần.

Một phép thử chỉ mock `CarrierGateway.statusFor()` thành `"READY"` sẽ không phát hiện Carrier đổi API. Nó vẫn có ích để bảo vệ hợp đồng Checkout–Orders với trạng thái READY, nhưng cần thêm adapter test và kiểm tra phiên bản hợp đồng ở ranh giới Orders–Carrier.

## 14. Bài tập thực hành

Tạo Spring Boot Orders API với endpoint `GET /api/v1/orders/{id}`, một `OrderRepository` và một `CarrierGateway`. Checkout có Pact yêu cầu 200 với id, totalMinor, deliveryStatus và 404 khi đơn không tồn tại.

Thực hiện:

1. Viết provider state tạo `ord-42` trong test database, để CarrierGateway trả READY; xác minh Pact bằng HTTP request qua Orders thật.
2. Chủ động đổi tên JSON field `totalMinor` thành `amount` trong controller/mapper. Quan sát provider verification phải phát hiện thay đổi.
3. Viết phiên bản test sai bằng cách mock OrderService trả `OrderResponse` sẵn. Giải thích vì sao test có thể tiếp tục xanh và đã bỏ sót phần nào.
4. Thay vì mock CarrierGateway, chạy một HTTP stub để Orders gọi Carrier adapter thật. Cố ý đổi đường dẫn remote từ `/v1/tracking/trk-42` sang đường dẫn không có stub và xác định test nào báo lỗi.
5. Tạo state `order ord-404 does not exist` và bảo đảm response 404 đi qua exception handler thật. Chạy lại test theo thứ tự khác để xem fixture có bị rò rỉ không.
6. Giả lập Carrier timeout và kiểm tra Orders ánh xạ sang HTTP 503 theo cam kết; bổ sung adapter test riêng cho timeout network thật.
7. Ghi bảng phạm vi kiểm chứng gồm: thành phần nào chạy thật, thành phần nào được thay, vì sao được thay và bài test nào bảo vệ phần bị thay.

**Tiêu chí đạt:** Pact verifier gọi đúng bản Orders, việc sửa hợp đồng HTTP làm test fail, fixture độc lập, downstream được thay ở ranh giới hợp lý, và các hành vi adapter bị cô lập có bài test bổ sung rõ ràng.

## Tổng kết

Phạm vi hợp lý khi thay thế phụ thuộc phía sau provider được quyết định bởi **ranh giới hợp đồng đang kiểm chứng**. Với Pact Checkout–Orders, có thể giả lập Carrier và các side effect ngoài phạm vi, nhưng cần giữ thực các đường xử lý tạo HTTP status, header, body và lỗi mà Checkout quan sát. Dùng provider state để điều khiển fixture, không dựng sẵn response thay provider. Kết hợp Pact provider verification với adapter/database/message tests và dữ liệu phiên bản trong Pact Broker giúp có bằng chứng đáng tin mà vẫn giữ bài kiểm thử ổn định, có thể lặp lại.
