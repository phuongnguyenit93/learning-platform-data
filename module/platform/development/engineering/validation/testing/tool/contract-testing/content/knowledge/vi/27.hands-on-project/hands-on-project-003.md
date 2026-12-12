# Xác minh provider với dữ liệu có và không tồn tại

Một provider chỉ thực sự đáp ứng contract khi trả đúng kết quả trong cả trường hợp dữ liệu tồn tại lẫn không tồn tại. Kiểm tra riêng happy path có thể bỏ sót lỗi thường gặp: endpoint luôn trả 200 với object rỗng, trả 500 khi repository không tìm thấy bản ghi, hoặc trả 404 nhưng body và Content-Type không đúng điều consumer cần. Bài thực hành này xây dựng hai tương tác cho cùng một endpoint, chuẩn bị dữ liệu provider một cách xác định, rồi xác minh cả hai bằng **Pact provider verification** và **Spring Cloud Contract (SCC)**.

Bối cảnh là hệ thống Java/Spring có **order-service** cung cấp API đọc đơn hàng cho **checkout-service**. Với đơn tồn tại, provider trả 200 cùng dữ liệu đơn. Với mã đơn không tồn tại, provider trả 404 cùng lỗi có cấu trúc. Consumer cần phân biệt hai kết quả để hiển thị đơn hàng hoặc xử lý trường hợp không tìm thấy.

Bài học thuộc chương **Thực hành tổng hợp** trong module contract testing Java/Spring bằng **Pact, Pact Broker và Spring Cloud Contract**. Mục tiêu là thực hiện trọn luồng từ định nghĩa interaction, chuẩn bị provider state, chạy verification trên ứng dụng Spring thật, đọc mismatch, cô lập dữ liệu và đưa kết quả vào CI/CD.

Sau bài này, bạn có thể:

- Xây dựng hai contract cho GET order: một ID có dữ liệu và một ID không có dữ liệu.
- Biểu diễn hai trạng thái bằng Pact provider states và callback **@State**.
- Chuẩn bị fixture cho provider test sao cho mỗi interaction chạy độc lập.
- Dùng Spring Cloud Contract generated tests để xác minh cùng hai response.
- Phân biệt lỗi 404 nghiệp vụ với lỗi 500 do exception mapping hoặc hạ tầng.
- Kiểm tra status, headers, body, JSON types và error schema.
- Chạy lại verification ổn định trong CI mà không truy cập dữ liệu staging/production.

## 1. Kịch bản và tiêu chí chấp nhận

Provider có endpoint:

~~~http
GET /v1/orders/{orderId}
Accept: application/json
~~~

Hai trường hợp cần bảo vệ:

| Trường hợp | Dữ liệu provider | HTTP status | Response body |
|---|---|---:|---|
| Đơn tồn tại | ORD-42 có trong test database | 200 | Order JSON |
| Đơn không tồn tại | ORD-404 không có trong test database | 404 | Problem Details JSON |

Response thành công:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000
}
~~~

Response không tìm thấy:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "Order ORD-404 was not found"
}
~~~

Các giá trị trên là fixture tổng hợp cho bài tập. Trong API thực tế, error format có thể dùng RFC 9457 Problem Details hoặc schema riêng đã được consumer thống nhất.

**Tiêu chí chấp nhận không chỉ là status code.** Provider phải trả đúng status, media type, các field consumer sử dụng và kiểu JSON của từng field. Ví dụ totalCents phải là JSON number; chuỗi "125000" không tương đương số 125000.

## 2. Phân biệt ba lớp: contract, provider state và provider behavior

Ba khái niệm này phối hợp để tạo một verification có ý nghĩa:

| Thành phần | Vai trò | Ví dụ trong bài |
|---|---|---|
| Contract interaction | Mô tả request và response kỳ vọng | GET ORD-42 → 200; GET ORD-404 → 404 |
| Provider state | Chuẩn bị tiền điều kiện trước mỗi interaction | Có order ORD-42 hoặc không có order ORD-404 |
| Provider behavior | Code Spring thực sự xử lý request | Controller, service, repository và exception handler |

~~~mermaid
flowchart TD
  A["Provider verifier nhận interaction"] --> B["Áp dụng provider state"]
  B --> C["Chuẩn bị dữ liệu test"]
  C --> D["Gửi HTTP request đến Spring provider"]
  D --> E["Controller + service + repository"]
  E --> F["HTTP response thực tế"]
  F --> G["So sánh status, headers, body"]
  G --> H{"Khớp contract?"}
  H -->|Có| I["Verification PASS"]
  H -->|Không| J["Mismatch report"]
~~~

Contract không tự chèn dữ liệu vào database. Provider state không tự chứng minh response đúng. Verifier phải gọi provider đang chạy trong test context và so sánh response thực tế với interaction.

### 2.1. Vì sao cần hai trạng thái?

Nếu chỉ kiểm tra ORD-42, provider có thể hoạt động đúng khi repository tìm thấy bản ghi nhưng xử lý sai khi Optional.empty().

Nếu chỉ kiểm tra ORD-404, provider có thể trả 404 đúng nhưng lại trả 404 cho mọi ID, kể cả đơn tồn tại.

Hai interaction bổ sung cho nhau:

- Dữ liệu có: chứng minh đường đọc và mapping entity → response hoạt động.
- Dữ liệu không có: chứng minh provider chuyển trạng thái không tìm thấy thành HTTP 404 đúng contract.

## 3. Thiết kế fixture có tính xác định

Dùng một tập dữ liệu nhỏ, rõ ràng và có thể tái tạo:

~~~text
Test database: contract_test
  ORD-42
    status: PAID
    totalCents: 125000

  ORD-404
    không tồn tại
~~~

Quy ước:

1. ORD-42 luôn được tạo trong provider state của interaction thành công.
2. ORD-404 được bảo đảm không tồn tại trước interaction 404.
3. Mỗi interaction tự chuẩn bị state; không dựa vào test khác đã chạy trước.
4. Test không đọc database staging hoặc production.
5. Fixture không chứa thông tin khách hàng thật, token hay dữ liệu thanh toán thật.
6. Database test được reset hoặc namespace riêng giữa các lần verification.

Có thể dùng H2, Testcontainers hoặc database test chuyên biệt. Chọn loại database phản ánh đủ behavior quan trọng của provider. Nếu production dùng PostgreSQL và logic phụ thuộc kiểu dữ liệu, constraint hoặc SQL riêng, Testcontainers PostgreSQL thường cho bằng chứng gần production hơn H2.

### 3.1. Dữ liệu phải được commit trước request

Nếu provider test khởi động HTTP server trên thread khác, transaction tạo fixture phải được commit trước khi request đi vào repository. Một test transaction bị rollback cuối test có thể khiến server thread không nhìn thấy dữ liệu.

Vì vậy:

- Không bọc toàn bộ provider verification trong một transaction test rồi kỳ vọng HTTP server thread đọc được dữ liệu chưa commit.
- Chuẩn bị fixture qua repository/service trong state callback với transaction hoàn tất trước request.
- Nếu dùng SQL setup, xác nhận thứ tự thực thi và transaction boundary.
- Dọn dữ liệu trong database test cô lập.

## 4. Provider implementation cần có hai nhánh kết quả

Một service đơn giản có thể dùng repository trả Optional:

~~~java
@Service
public class OrderQueryService {

    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    public OrderView getOrder(String orderId) {
        OrderEntity order = repository.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        return new OrderView(
            order.getId(),
            order.getStatus().name(),
            order.getTotalCents()
        );
    }
}
~~~

Controller:

~~~java
@RestController
@RequestMapping("/v1/orders")
public class OrderController {

    private final OrderQueryService service;

    public OrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{orderId}")
    public OrderView getOrder(@PathVariable String orderId) {
        return service.getOrder(orderId);
    }
}
~~~

Exception handler:

~~~java
@RestControllerAdvice
public class OrderExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> orderNotFound(
            OrderNotFoundException exception) {

        ProblemDetail problem = ProblemDetail.forStatus(404);
        problem.setTitle("Not Found");
        problem.setDetail(exception.getMessage());

        return ResponseEntity.status(404)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(problem);
    }
}
~~~

Các lớp trên chỉ minh họa boundary cần được xác minh. Tên DTO, constructor và exception có thể khác trong ứng dụng. Điều quan trọng là exception không tìm thấy phải được ánh xạ thành 404 với media type và body đúng contract; không để exception rơi xuống handler tổng quát và biến thành 500.

### 4.1. Không biến mọi exception thành 404

Không nên bắt mọi Exception rồi trả 404. Database connection failure, lỗi mapping hoặc bug trong service không có nghĩa đơn hàng không tồn tại. Chỉ exception biểu diễn đúng trạng thái nghiệp vụ not found mới được ánh xạ thành 404.

Nếu provider trả 404 cho lỗi database, contract test chỉ với dữ liệu không tồn tại có thể che một vấn đề nghiêm trọng. Cần giữ error mapping có phân loại.

## 5. Định nghĩa hai Pact consumer interactions

Pact consumer contract ghi lại những request mà consumer thực sự gửi và response mà consumer cần xử lý.

Interaction thứ nhất:

- Provider state: an order exists.
- Request: GET /v1/orders/ORD-42.
- Response: 200, application/json, order JSON.

Interaction thứ hai:

- Provider state: no order exists.
- Request: GET /v1/orders/ORD-404.
- Response: 404, application/problem+json, Problem Details.

Ví dụ Pact JVM DSL:

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
public RequestResponsePact existingOrder(PactDslWithProvider builder) {
    return builder
        .given("an order exists", Map.of("orderId", "ORD-42"))
        .uponReceiving("a request for an existing order")
            .path("/v1/orders/ORD-42")
            .method("GET")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("orderId", "ORD-42")
                .stringValue("status", "PAID")
                .integerType("totalCents", 125000))
        .toPact();
}

@Pact(consumer = "checkout-service", provider = "order-service")
public RequestResponsePact missingOrder(PactDslWithProvider builder) {
    return builder
        .given("no order exists", Map.of("orderId", "ORD-404"))
        .uponReceiving("a request for an unknown order")
            .path("/v1/orders/ORD-404")
            .method("GET")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(404)
            .headers("Content-Type", "application/problem+json")
            .body(new PactDslJsonBody()
                .stringValue("type", "about:blank")
                .stringValue("title", "Not Found")
                .integerType("status", 404)
                .stringValue("detail", "Order ORD-404 was not found"))
        .toPact();
}
~~~

Đây là ví dụ Pact JVM minh họa; imports, JUnit integration và API overload cần khớp version dự án.

### 5.1. Vì sao provider state nằm trong given?

given nói rõ điều kiện provider phải có trước khi replay interaction. Nó không phải một phần của HTTP request. Provider verifier đọc state description và gọi state handler tương ứng để chuẩn bị fixture.

Hai state nên mô tả điều kiện nghiệp vụ:

- an order exists
- no order exists

Không đặt state là return 200 hoặc return 404. Status code là kết quả cần kiểm tra, không phải trạng thái dữ liệu đầu vào. Nếu state callback chỉ cấu hình response mong muốn thay vì chuẩn bị provider data, verification sẽ mất ý nghĩa.

### 5.2. State parameters giúp tái sử dụng

Pact có thể truyền tham số cho provider state, ví dụ orderId. Khi đó callback có thể dùng cùng một handler cho nhiều ID. Hãy giữ parameter đơn giản, validate trước khi dùng và không cho pact payload điều khiển truy vấn tùy ý vào hệ thống ngoài test.

## 6. Viết provider state handlers bằng Pact JVM

Provider verification cần callback chuẩn bị state theo tên đã ghi trong Pact. Ví dụ:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("order-service")
@PactBroker
@ExtendWith(PactVerificationInvocationContextProvider.class)
class OrderProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderRepository repository;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("an order exists")
    void orderExists(Map<String, Object> parameters) {
        String orderId = (String) parameters.get("orderId");

        repository.deleteById(orderId);
        repository.save(new OrderEntity(
            orderId,
            OrderStatus.PAID,
            125000L
        ));
    }

    @State("no order exists")
    void orderDoesNotExist(Map<String, Object> parameters) {
        String orderId = (String) parameters.get("orderId");
        repository.deleteById(orderId);
    }
}
~~~

Đoạn code là skeleton cho Pact JVM JUnit 5; cách khởi tạo HttpTestTarget, annotation imports và method signatures có thể thay đổi theo version. Nếu state không dùng parameters, callback có thể không cần tham số. Hãy đối chiếu API của Pact JVM đang pin.

### 6.1. Callback state phải chuẩn bị dữ liệu, không giả lập response

Trong orderExists, repository lưu một entity thật vào test database. Sau đó Pact verifier gửi HTTP request tới Spring application; controller và service truy vấn entity đó.

Trong orderDoesNotExist, callback xóa đúng ID khỏi test database. Verifier gửi request tới cùng endpoint; repository trả empty và exception handler phải tạo 404.

Nếu callback dùng mock web server để trả sẵn JSON, provider implementation không được gọi. Đó là consumer mock test, không phải provider verification.

### 6.2. Dọn state và tránh ảnh hưởng interaction kế tiếp

Một state handler nên có thể chạy lặp lại. deleteById có thể ném exception nếu record không tồn tại tùy repository; dùng deleteById sau khi kiểm tra hoặc API delete-if-present phù hợp.

Có thể bổ sung teardown nếu test framework/version hỗ trợ state teardown. Tuy nhiên, cách đáng tin cậy là mỗi state callback tự chuẩn bị đầy đủ điều kiện cần thiết, không dựa vào cleanup trước đó.

### 6.3. Không chạy provider verification song song trên cùng dữ liệu dùng chung

Nếu hai interaction dùng chung ID hoặc cùng một database schema và chạy song song, state callback có thể ghi/xóa dữ liệu trong lúc request khác đang đọc. Hậu quả là test flaky.

Giải pháp:

- Dùng ID riêng cho từng interaction.
- Dùng database/schema/container riêng theo test worker nếu chạy song song.
- Nếu chưa cô lập được, chạy verification tuần tự.
- Không dùng một database staging dùng chung làm provider state store.

## 7. Cấu hình Pact provider verification

Provider verification phải resolve Pact artifact phù hợp từ Pact Broker, khởi động provider và publish kết quả gắn với đúng version.

Cấu hình ví dụ:

~~~text
pact.provider.version=<immutable-provider-commit>
pact.provider.branch=<provider-branch>
pactbroker.url=<broker-url>
pactbroker.auth.token=<secret-from-ci>
~~~

Không commit token vào source hoặc test resources. CI inject secret bằng secret store. Provider version nên là commit SHA hoặc build identifier bất biến; branch được truyền riêng.

Nếu dùng selector theo branch/deployment, xác nhận Pact Broker trả về cả hai interactions. Với bài tập này, report phải thể hiện:

- Pact của checkout-service được resolve.
- Interaction a request for an existing order được verify.
- Interaction a request for an unknown order được verify.
- Provider state handler tương ứng được gọi.
- Verification result được publish cho đúng provider version.

### 7.1. Cấu hình target theo kiểu ứng dụng

Với Spring Boot random port, target cần trỏ tới port mà ứng dụng test thực sự bind. Không hard-code port 8080 nếu test server được cấu hình random.

Nếu dùng MockMvc target, provider test chạy trong Spring test context mà không mở TCP port. Chọn một target nhất quán với mục tiêu kiểm tra:

- MockMvc phù hợp kiểm tra controller/filter/serialization trong servlet test context.
- HTTP target với random port kiểm tra ứng dụng qua HTTP listener thật.
- WebTestClient target phù hợp WebFlux/reactive application.

Dù chọn target nào, provider service/repository và exception mapping cần được thực thi thật trong boundary cần bảo vệ.

## 8. Kỳ vọng mismatch cho trường hợp dữ liệu tồn tại

Với ORD-42, response cần khớp:

| Thành phần | Kỳ vọng |
|---|---|
| HTTP status | 200 |
| Content-Type | application/json |
| orderId | Chuỗi ORD-42 |
| status | Chuỗi PAID |
| totalCents | JSON integer/number 125000 |

Các lỗi điển hình:

- Provider trả 404: fixture không được lưu, transaction chưa commit hoặc service tìm sai ID.
- Provider trả 500: mapper hoặc repository ném lỗi không được xử lý.
- totalCents là string: DTO hoặc serializer khai báo sai kiểu.
- Thiếu status: response mapper bỏ field hoặc serialization configuration không như mong đợi.
- Content-Type là text/plain: message converter hoặc controller response configuration sai.

Đừng sửa Pact expectation để khớp một response sai mà consumer không thể sử dụng. Trước tiên xác định OpenAPI/public API và consumer requirement đang thống nhất kiểu nào.

## 9. Kỳ vọng mismatch cho trường hợp dữ liệu không tồn tại

Với ORD-404, response cần khớp:

| Thành phần | Kỳ vọng |
|---|---|
| HTTP status | 404 |
| Content-Type | application/problem+json |
| type | about:blank |
| title | Not Found |
| status | JSON number 404 |
| detail | Order ORD-404 was not found |

Các lỗi điển hình:

- 200 với body rỗng: provider không chuyển empty result thành not found.
- 500: NoSuchElementException hoặc exception khác rơi xuống generic handler.
- 404 nhưng application/json: Content-Type không khớp consumer error decoder.
- 404 nhưng body là chuỗi: error schema không đúng.
- Field status là chuỗi "404": sai JSON type.
- detail chứa stack trace: rò rỉ thông tin nội bộ.
- Body nói ORD-42: state/fixture hoặc exception message dùng sai ID.

Một response 404 đúng status nhưng sai body vẫn có thể phá consumer nếu consumer parse ProblemDetail hoặc dựa vào detail để phân loại lỗi.

## 10. Xác minh hai trường hợp bằng Spring Cloud Contract

Spring Cloud Contract có thể mô tả cùng hai HTTP interactions bằng Groovy DSL. Ví dụ contract thành công:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Return an existing paid order'

    request {
        method GET()
        url('/v1/orders/ORD-42')
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ORD-42',
            status: 'PAID',
            totalCents: 125000
        )
    }
}
~~~

Contract không tìm thấy:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Return not found for an unknown order'

    request {
        method GET()
        url('/v1/orders/ORD-404')
        headers {
            accept(applicationJson())
        }
    }

    response {
        status NOT_FOUND()
        headers {
            contentType('application/problem+json')
        }
        body(
            type: 'about:blank',
            title: 'Not Found',
            status: 404,
            detail: 'Order ORD-404 was not found'
        )
    }
}
~~~

Plugin SCC sinh provider tests và WireMock mappings từ hai contracts. Cú pháp DSL và generated test conventions phụ thuộc Spring Cloud Contract version.

### 10.1. Chuẩn bị provider data cho generated tests

Một base class JUnit 5 có thể chuẩn bị baseline dữ liệu dùng cho cả hai interaction:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class OrderContractBase {

    @Autowired
    private OrderRepository repository;

    @BeforeEach
    void prepareContractData() {
        repository.deleteAll();

        repository.save(new OrderEntity(
            "ORD-42",
            OrderStatus.PAID,
            125000L
        ));
    }
}
~~~

Cấu hình SCC Maven plugin trỏ baseClassForTests tới lớp này và dùng test framework phù hợp. Generated test cho ORD-42 tìm thấy bản ghi; generated test cho ORD-404 không tìm thấy vì baseline không tạo ID đó.

Cách này dùng cùng baseline cho cả hai contract nên đơn giản và xác định. Nếu dự án có nhiều provider states hoặc dữ liệu phức tạp hơn, dùng cơ chế setup theo từng generated test/contract được hỗ trợ bởi version SCC đang dùng. Đừng giả định Pact @State callback tự động được SCC gọi; hai framework có cơ chế state setup riêng.

### 10.2. Khi dùng HTTP target thay cho MockMvc

Nếu provider test chạy trên server thật với cổng động, setup fixture phải commit trước khi request được gửi. Cấu hình target và base class theo mode SCC đã chọn. Không để một transaction bao ngoài test rollback fixture trước khi server thread đọc.

## 11. So sánh Pact và Spring Cloud Contract trong bài thực hành

| Tiêu chí | Pact | Spring Cloud Contract |
|---|---|---|
| Nơi mô tả interaction | Consumer Pact test | Groovy/YAML contract source |
| Biểu diễn trạng thái dữ liệu | given(...) trong Pact interaction | Fixture/setup trong provider generated test base hoặc cơ chế state phù hợp version |
| Provider setup | Provider state callback như @State | Generated test chạy với test base/setup được cấu hình |
| Verification | Pact provider verifier | SCC generated provider tests |
| Consumer stub | Pact mock server | WireMock mappings/Stub Runner |
| Artifact | Pact JSON trong Broker | Stubs JAR hoặc contract artifact theo workflow |
| Compatibility workflow | Broker matrix và can-i-deploy | CI/build/repository policy của tổ chức |

Không dùng Pact given trong SCC DSL hoặc ngược lại. Cả hai đều có thể bảo vệ response có/không có dữ liệu, nhưng cần giữ đúng lifecycle và cơ chế chuẩn bị state của từng framework.

## 12. Consumer phải kiểm tra cách xử lý 200 và 404

Provider verification chứng minh provider trả response phù hợp. Consumer test cần chứng minh ứng dụng gọi client và xử lý cả hai kết quả.

Ví dụ logic consumer:

~~~java
public OrderSummary loadOrder(String orderId) {
    try {
        Order order = orderClient.getOrder(orderId);
        return OrderSummary.found(order);
    } catch (OrderNotFoundException exception) {
        return OrderSummary.missing(orderId);
    }
}
~~~

Consumer test nên xác nhận:

- Với 200, generated/production client deserialize đúng DTO và business flow dùng được dữ liệu.
- Với 404, error decoder nhận đúng status và Problem Details.
- Consumer phân biệt not found với 401, 403, 409 và 5xx.
- Không chuyển mọi exception thành “order không tồn tại”.
- Không retry 404 như lỗi transient nếu policy không yêu cầu.
- Không log body có dữ liệu nhạy cảm.

Pact consumer test thường gọi client production qua Pact mock server. SCC Stub Runner có thể khởi động WireMock stub được sinh từ contract để consumer kiểm tra client. Đây là consumer-side tests; chúng không thay provider verification.

## 13. Test matrix tối thiểu

Hai interaction chính có thể mở rộng thành ma trận:

| ID | Provider state | Request | Expected | Mục đích |
|---|---|---|---|---|
| A | Order ORD-42 tồn tại | GET ORD-42 | 200 + Order | Happy path |
| B | Order ORD-404 không tồn tại | GET ORD-404 | 404 + Problem | Not found |
| C | Order tồn tại nhưng bị hủy | GET ORD-42 | 200 + CANCELLED | Kiểm tra status nghiệp vụ nếu consumer phụ thuộc |
| D | Order ID sai định dạng | GET invalid ID | 400 + Problem | Validation path |
| E | Database unavailable | GET ORD-42 | 5xx theo policy | Phân biệt lỗi hạ tầng với not found |

Bài tập chính yêu cầu A và B. C, D, E là các mở rộng có thể thêm khi consumer thật phụ thuộc các behavior đó. Không đưa một database outage vào provider state “không tồn tại”; hai tình huống có ý nghĩa khác nhau.

## 14. Kiểm tra status, headers và body như một đơn vị

Một contract verification nên đọc toàn bộ response:

1. **Status:** 200 hay 404 có đúng state không?
2. **Content-Type:** response thành công là JSON, lỗi là Problem JSON?
3. **Body shape:** field required có mặt không?
4. **JSON types:** number, string, boolean, null có đúng không?
5. **Values:** order ID/status/detail có khớp fixture không?
6. **Headers khác:** cache, correlation hoặc API version nếu consumer phụ thuộc.

Không chỉ assert status == 404. Consumer có thể nhận 404 nhưng không parse được body do media type sai; khi đó contract vẫn chưa bảo vệ interaction đủ.

### 14.1. Tránh exact-match các giá trị động không cần thiết

Nếu response có timestamp, traceId hoặc requestId, dùng matcher theo type/format nếu consumer chỉ cần biết field tồn tại và đúng dạng. Exact-match các giá trị này làm test phụ thuộc thời gian hoặc run ID.

Ngược lại, orderId, status và totalCents trong ví dụ là dữ liệu nghiệp vụ quan trọng; giữ matcher đủ chặt để phát hiện provider trả nhầm đơn hoặc sai số tiền.

## 15. Cô lập dữ liệu và chạy lặp lại

Một provider state tốt phải có thể chạy độc lập nhiều lần:

- orderExists(ORD-42) xóa/ghi lại fixture theo ID để tránh dữ liệu cũ.
- orderDoesNotExist(ORD-404) bảo đảm ID vắng mặt trước request.
- Test database được reset theo test suite hoặc namespace.
- Không phụ thuộc thứ tự interaction.
- Không dùng ID ngẫu nhiên nếu contract yêu cầu exact path.
- Nếu chạy parallel, mỗi worker có database/schema riêng hoặc dữ liệu tách biệt.
- Cleanup không xóa dữ liệu của test khác.

### 15.1. Vì sao chỉ gọi deleteAll một lần ở đầu suite là rủi ro?

Nếu test retry, rerun một interaction hoặc chạy riêng một method, state có thể không còn giống trạng thái ban đầu. Một setup chỉ chạy một lần khiến kết quả phụ thuộc thứ tự và lịch sử test.

Ưu tiên state callback idempotent hoặc fixture setup trước từng interaction. Nếu dùng database container chung, namespace theo test run/worker.

### 15.2. Không dùng production-like shared environment làm state store

Dữ liệu staging có thể bị người khác sửa hoặc cleanup. Contract verification cần dữ liệu kiểm soát được, không phụ thuộc lịch chạy của team khác. Testcontainers hoặc database ephemeral giúp tái lập kết quả.

## 16. Chẩn đoán lỗi theo interaction

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Pact state không được gọi | State description trong pact khác tên @State | So khớp chuỗi state và provider verifier log |
| 200 interaction trả 404 | Fixture không được lưu/commit hoặc ID sai | State callback, transaction, repository query |
| 404 interaction trả 200 | Record cũ còn tồn tại hoặc state callback không xóa đúng ID | Test database và cleanup |
| 404 interaction trả 500 | Exception not found chưa được ánh xạ | ControllerAdvice và exception type |
| Status đúng nhưng verification fail | Header/body/schema không khớp | Mismatch report từng field |
| Content-Type sai | Controller/exception handler thiếu media type | Response headers thực tế |
| JSON number thành string | DTO/serializer khai báo sai kiểu | Raw response và Jackson config |
| Test pass riêng nhưng fail khi chạy suite | Shared state, order dependency hoặc parallel race | Reset fixture và database isolation |
| Provider test không gọi ứng dụng thật | Target trỏ mock hoặc test double | Pact target/SCC test configuration |
| Consumer mock test pass nhưng provider verify fail | Client interaction đúng nhưng provider behavior sai | Provider verification report |
| Không thấy Pact trong Broker | Publish/selector/participant metadata sai | Pact version, branch và selectors |
| Verification result không xuất hiện | Publish result fail hoặc provider version sai | Broker credentials và provider version |
| SCC generated tests chạy 0 test | Plugin không phát hiện contract hoặc lifecycle sai | Contract directory, generated sources, test report |

### 16.1. Quy trình xử lý khi 404 contract fail

1. Xác nhận Pact/SCC interaction đang yêu cầu ID nào.
2. Xem state setup đã chạy hay chưa.
3. Query test database để xác nhận ID thực sự vắng mặt.
4. Gửi request trực tiếp qua provider test target và lưu status/body.
5. Xem exception handler có nhận đúng OrderNotFoundException không.
6. Kiểm tra Content-Type và Problem Details fields.
7. So sánh JSON type với contract.
8. Chạy lại interaction sau khi reset fixture.
9. Chỉ sửa contract khi yêu cầu API/consumer expectation thực sự thay đổi.

## 17. Bằng chứng trong CI/CD

Provider verification nên tạo report đủ để truy nguyên:

~~~text
provider: order-service
providerVersion: <provider-commit-sha>
providerBranch: main
consumer: checkout-service
consumerVersion: <consumer-commit-sha>
interactions:
  - description: a request for an existing order
    providerState: an order exists
    result: PASS
  - description: a request for an unknown order
    providerState: no order exists
    result: PASS
providerTarget: Spring Boot random-port test server
testDatabase: isolated contract-test database
verificationPublished: true
~~~

Pipeline nên:

1. Khởi tạo database test cô lập.
2. Khởi động provider test context.
3. Resolve Pact versions cần verify hoặc generate SCC tests.
4. Chuẩn bị provider state cho từng interaction.
5. Gửi request tới provider implementation.
6. Kiểm tra status, headers và body.
7. Lưu mismatch report khi fail.
8. Publish Pact verification result hoặc lưu SCC test report.
9. Gắn kết quả với immutable provider version.
10. Dùng compatibility gate phù hợp trước khi deploy.

### 17.1. Đừng coi không có interaction là pass

Nếu Pact Broker selector trả về 0 pact, provider test có thể không thực hiện interaction nào. Pipeline cần kiểm tra số pact/interaction được resolve theo policy. Với SCC, cũng cần xác nhận generated test count lớn hơn 0 khi module phải có contracts.

### 17.2. Deployment gate và provider verification là hai bước

Provider verification trả lời provider có đáp ứng pact được chọn không. can-i-deploy của Pact Broker trả lời version có tương thích với các participant versions liên quan tới môi trường đích dựa trên verification/deployment records không. Một job verification pass không thay thế deployment gate.

## 18. Bài tập thực hành

### Bài tập A — Hoàn thiện provider state

Cho OrderRepository và endpoint GET order.

Yêu cầu:

1. Tạo fixture ORD-42, status PAID, totalCents 125000.
2. Viết state handler an order exists.
3. Viết state handler no order exists.
4. Đảm bảo handler chạy lặp lại không phụ thuộc test trước.
5. Kiểm tra state callback hoàn tất ghi/xóa dữ liệu trước HTTP request.
6. Không kết nối database production hoặc staging.

### Bài tập B — Định nghĩa hai Pact interactions

Yêu cầu:

1. Interaction existing order có provider state, request path và response 200.
2. Interaction missing order có provider state, request path và response 404.
3. Kiểm tra Content-Type khác nhau giữa success và error.
4. Dùng JSON body matchers đúng kiểu.
5. Publish pact dưới consumer version bất biến.

### Bài tập C — Chạy provider verification

Yêu cầu:

1. Khởi động Spring Boot provider trên random port.
2. Cấu hình Pact verifier target.
3. Resolve pact từ Broker.
4. Chạy cả hai state handlers.
5. Xác nhận generated/request replay thực sự gọi controller, service và repository.
6. Đọc report và publish verification result.
7. Xác nhận hai interaction đều pass.

### Bài tập D — Dùng Spring Cloud Contract

Yêu cầu:

1. Tạo Groovy contract cho ORD-42 → 200.
2. Tạo Groovy contract cho ORD-404 → 404.
3. Cấu hình SCC plugin sinh provider tests.
4. Chuẩn bị base fixture trước mỗi generated test.
5. Chạy test trong MockMvc hoặc HTTP mode đã chọn.
6. Kiểm tra generated test count và report.
7. Dùng generated WireMock stubs trong consumer test nếu phù hợp.

### Bài tập E — Cố ý tạo lỗi để đọc mismatch

Thử lần lượt:

- Đổi response totalCents từ number thành string.
- Cho state no order exists không xóa record.
- Đổi Content-Type 404 thành application/json.
- Để exception not found rơi xuống generic handler trả 500.
- Xóa field detail khỏi Problem response.

Với mỗi lỗi, ghi interaction fail, expected value, actual value và lớp code cần sửa. Sau đó khôi phục behavior đúng contract.

## 19. Checklist nghiệm thu bài thực hành

### Contract
- [ ] Có interaction cho dữ liệu tồn tại.
- [ ] Có interaction cho dữ liệu không tồn tại.
- [ ] Request method/path/Accept rõ ràng.
- [ ] Success status/body schema đúng.
- [ ] Not-found status/error schema đúng.
- [ ] JSON types được kiểm tra, không chỉ so chuỗi.

### Provider state và dữ liệu
- [ ] Pact given khớp chính xác với provider @State.
- [ ] State có dữ liệu tạo sẵn hoặc bảo đảm dữ liệu vắng mặt.
- [ ] Fixture dùng ID tổng hợp.
- [ ] Setup có thể chạy lặp lại và độc lập.
- [ ] Transaction commit trước request nếu target dùng HTTP server.
- [ ] Test database được cô lập.
- [ ] Không dùng dữ liệu production/staging.
- [ ] Parallel test không chia sẻ state có thể ghi đè nhau.

### Provider behavior
- [ ] Request đi qua controller/service/repository thật trong test boundary.
- [ ] Order tồn tại trả 200.
- [ ] Order không tồn tại trả 404.
- [ ] 404 không bị biến thành 500.
- [ ] 5xx không bị che thành 404.
- [ ] Content-Type và error body đúng.
- [ ] Không rò rỉ stack trace hoặc dữ liệu nhạy cảm.

### CI/CD
- [ ] Provider version/branch được publish chính xác.
- [ ] Pact selectors lấy đúng consumer pact versions.
- [ ] Số interaction được verify không bằng 0 ngoài trường hợp dự kiến.
- [ ] Verification result được publish hoặc report được lưu.
- [ ] SCC generated test count được xác nhận nếu dùng SCC.
- [ ] Có log/report đủ để chẩn đoán mismatch.
- [ ] Deployment compatibility gate chạy theo policy.

## 20. Tài liệu tham khảo theo phiên bản

- [Pact JVM — Provider verification](https://docs.pact.io/implementation_guides/jvm/provider)
- [Pact JVM — JUnit 5](https://docs.pact.io/implementation_guides/jvm/provider/junit5)
- [Pact — Provider states](https://docs.pact.io/getting_started/provider_states)
- [Pact Broker — Consumer version selectors](https://docs.pact.io/pact_broker/advanced_topics/consumer_version_selectors)
- [Pact Broker — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Contract DSL](https://docs.spring.io/spring-cloud-contract/reference/project-features-contract.html)
- [Spring Cloud Contract — Maven plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)
- [Spring Framework — Problem Details](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html)
- [Testcontainers for Java](https://java.testcontainers.org/)

Các API của Pact JVM, provider target, Spring Cloud Contract plugin và generated test conventions phụ thuộc phiên bản đang pin. Hãy đối chiếu đúng release và kiểm tra provider verification log/generated test source trước khi áp dụng nguyên mẫu.

---

**Kết luận:** Xác minh provider với cả dữ liệu có và không tồn tại chứng minh hai nhánh quan trọng của cùng một API: trả tài nguyên khi tìm thấy và trả lỗi not found có cấu trúc khi không tìm thấy. Contract mô tả hai interactions; provider states chuẩn bị fixture; verifier gọi Spring application thật và so sánh toàn bộ status, headers, body. Khi dữ liệu được cô lập, state callback chạy lặp lại và kết quả được gắn với version bất biến, nhóm Java/Spring có thể phát hiện lỗi repository, exception mapping, serialization và API compatibility trước khi phát hành.

