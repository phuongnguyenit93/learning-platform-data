# Tạo cùng tình huống HTTP bằng Spring Cloud Contract

Trong contract testing, một tình huống HTTP cần được mô tả đủ rõ để cả provider lẫn consumer có thể kiểm tra độc lập. Ví dụ, checkout-service cần đọc thông tin đơn hàng từ orders-api. Consumer muốn gọi GET /api/orders/ord-100 và nhận về một đơn hàng đã xác nhận. Nếu mỗi repository tự viết một JSON mẫu riêng, hai phía có thể cùng xanh dù API thật đã thay đổi.

Spring Cloud Contract (SCC) giải quyết vấn đề này bằng một contract có phiên bản làm nguồn chung. Từ cùng một contract DSL, provider có thể sinh kiểm thử xác minh implementation; stub mappings cũng được sinh để consumer chạy HTTP client của mình mà không cần khởi động provider thật. Bài thực hành này xây dựng **cùng một tình huống HTTP** ở cả hai phía: định nghĩa contract, chuẩn bị provider state, chạy generated provider test, sinh stub artifact và dùng Stub Runner trong consumer test.

Bài nằm trong chương **Thực hành tổng hợp** của module tự động hóa contract testing Java/Spring với Pact, Pact Broker và Spring Cloud Contract. Mục tiêu là hiểu toàn bộ vòng đời một interaction HTTP trong SCC và biết mỗi test chứng minh điều gì. Ví dụ dùng Groovy DSL, Spring Boot, Gradle, JUnit 5 và Spring MVC/MockMvc; phiên bản plugin, BOM và cú pháp task phải được đồng bộ với release train mà dự án đang sử dụng.

## 1. Kịch bản nghiệp vụ và ranh giới hợp đồng

Ta có hai ứng dụng:

- **Provider:** orders-api sở hữu dữ liệu đơn hàng và cung cấp HTTP endpoint.
- **Consumer:** checkout-service gọi endpoint để hiển thị trạng thái trước khi hoàn tất checkout.

Tình huống cần kiểm tra:

```http
GET /api/orders/ord-100
Accept: application/json
```

Response mong đợi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "orderId": "ord-100",
  "status": "CONFIRMED",
  "amountMinor": 12500,
  "currency": "VND"
}
```

Consumer phụ thuộc vào các điểm sau:
- Method là GET.
- Path có prefix /api/orders và order ID.
- Request chấp nhận JSON.
- Response trả HTTP 200.
- Response có content type JSON.
- orderId là định danh đơn hàng.
- status có giá trị CONFIRMED cho tình huống này.
- amountMinor là số nguyên theo đơn vị minor currency.
- currency xác định đơn vị tiền.

Contract không nhất thiết khóa mọi field của provider. Nó cần bảo vệ những gì consumer thực sự dùng và những quy tắc provider cam kết. Các field không liên quan có thể được phép mở rộng theo matching policy.

### 1.1. Luồng kiểm thử cần tạo

```mermaid
flowchart TD
    A["SCC Groovy contract"] --> B["Generate provider verification test"]
    A --> C["Generate WireMock stub mapping"]
    B --> D["Run against orders-api"]
    D --> E{"Provider satisfies contract?"}
    E -->|No| F["Fix implementation or contract"]
    E -->|Yes| G["Verification report PASS"]
    C --> H["Package stub JAR"]
    G --> I["Publish verified artifact"]
    H --> I
    I --> J["checkout-service Stub Runner"]
    J --> K["Real consumer HTTP client"]
    K --> L["Consumer assertions"]
```

Provider verification và consumer test cùng bắt nguồn từ contract, nhưng kiểm tra hai hành vi khác nhau. Provider test gửi request đến implementation thật; consumer test gửi request từ client thật đến stub server được sinh từ contract.

## 2. Tổ chức project và contract source

Ví dụ cấu trúc rút gọn của provider project:

```text
orders-api/
  build.gradle
  src/
    main/
      java/com/example/orders/
        OrderController.java
        OrderService.java
        OrderRepository.java
    test/
      java/com/example/orders/contract/
        BaseContractTest.java
      resources/
        contracts/
          order/
            get-confirmed-order.groovy
```

Tên thư mục có thể được tổ chức theo domain hoặc consumer. Điều quan trọng là SCC plugin đọc đúng contract DSL directory đã cấu hình. Không để cùng một interaction được copy thành nhiều file không có ownership rõ ràng.

Consumer project có cấu trúc riêng:

```text
checkout-service/
  build.gradle
  src/
    main/java/com/example/checkout/
      OrdersClient.java
      OrderView.java
    test/java/com/example/checkout/
      OrdersClientContractTest.java
```

Contract source thuộc nơi được nhóm thống nhất quản lý, thường là provider repository hoặc một contract repository riêng. Consumer nhận stub artifact từ repository; consumer không tự sửa generated mapping.

## 3. Cấu hình Spring Cloud Contract ở provider

Ví dụ Gradle cấu hình plugin theo hướng JUnit 5 và MockMvc:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-plugin-version>'
    id 'org.springframework.cloud.contract' version '<scc-version>'
    id 'maven-publish'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}

contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.orders.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Đây là cấu hình định hướng, cần thay placeholder bằng phiên bản tương thích của Spring Boot, Spring Cloud Contract, Gradle và Java. Dependency management nên dùng BOM/release train phù hợp. Tên property của plugin có thể thay đổi theo version; xác nhận cấu hình trong project trước khi áp dụng.

### 3.1. Chọn test mode

Với Spring MVC, MOCKMVC thường phù hợp để chạy generated tests qua Spring MVC test infrastructure mà không mở cổng mạng. Các mode khác có thể phù hợp hơn:
- WEBTESTCLIENT cho WebFlux hoặc test client phù hợp.
- EXPLICIT khi base class cung cấp cách trigger riêng.
- RANDOM_PORT hoặc mode dựa trên HTTP server thật khi cần kiểm tra network stack.

Không chọn mode theo thói quen. Mode phải phù hợp với ứng dụng và generated test harness.

## 4. Viết contract DSL cho HTTP interaction

Tạo file get-confirmed-order.groovy:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "returns a confirmed order by id"

    request {
        method GET()
        urlPath($(consumer(regex('/api/orders/[a-z0-9-]+')),
                  producer('/api/orders/ord-100')))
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
            orderId: "ord-100",
            status: "CONFIRMED",
            amountMinor: 12500,
            currency: "VND"
        )
    }
}
```

Đoạn DSL trên mô tả request path có định dạng order ID và response cho ví dụ cụ thể. Consumer-side value và producer-side value trong SCC DSL có vai trò tùy theo phía kiểm tra/generation; cú pháp matcher có thể cần điều chỉnh theo SCC release đang dùng. Với contract này, provider verification sẽ gửi request theo producer-side example, còn stub có thể sử dụng consumer-side example phù hợp.

Một lựa chọn đơn giản hơn cho bài đầu tiên là dùng path exact /api/orders/ord-100. Sau khi hiểu luồng, mới mở rộng matcher để cho phép nhiều ID. Đừng làm matcher quá rộng chỉ để tránh test fail.

### 4.1. Contract bảo vệ cả request và response

Trong request:
- Method và path phải đúng.
- Header Accept mô tả media type consumer mong muốn.
- Path matcher phải giới hạn đúng định dạng ID.

Trong response:
- Status code.
- Content-Type.
- Body fields consumer phụ thuộc.
- Matching rules cho dữ liệu động nếu có.

Nếu API có query, authorization hoặc tenant header là điều kiện consumer cần, hãy mô tả chúng trong contract. Không đưa token thật vào contract artifact.

### 4.2. Exact value hay matcher?

Exact value phù hợp với:
- Enum/discriminator như status.
- Currency code trong scenario.
- Constant response code/header.
- Example ID nếu interaction cần một provider state cụ thể.

Matcher phù hợp với:
- ID sinh động theo format.
- Timestamp.
- UUID.
- Field number/string có miền hợp lệ.
- Array/field mở rộng mà consumer không phụ thuộc exact contents.

Matcher phải mô tả đúng miền giá trị provider được phép trả. Ví dụ regex quá rộng có thể chấp nhận chuỗi rỗng và tạo false confidence.

## 5. Cài đặt provider endpoint

Provider implementation cần đáp ứng cùng request. Ví dụ DTO:

```java
public record OrderResponse(
    String orderId,
    String status,
    long amountMinor,
    String currency
) {}
```

Controller:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{orderId}")
    public ResponseEntity<OrderResponse> getOrder(
            @PathVariable String orderId) {
        return orderService.findById(orderId)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

Service/repository có thể được thiết kế theo domain. Provider verification không nên gọi một controller giả hoặc một mock trả response cố định nếu mục tiêu là xác minh provider implementation. Với MockMvc mode, request đi qua Spring MVC stack và bean wiring thực tế trong test context.

### 5.1. Dữ liệu provider state

Contract có thể khai báo:

```groovy
given("order ord-100 exists")
```

Provider test cần thiết lập state tương ứng. State này là fixture/test setup, không phải dữ liệu production. Cần bảo đảm order có:
- ID ord-100.
- Status CONFIRMED.
- Amount 12500.
- Currency VND.

Nếu state không được seed, provider có thể trả 404 và verification fail. Đừng sửa contract response thành 404 để che fixture thiếu nếu business scenario thực sự là order tồn tại.

## 6. Viết base class cho generated provider test

Ví dụ base class:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    private OrderRepository orderRepository;

    @BeforeEach
    void prepareProviderState() {
        orderRepository.deleteAll();

        orderRepository.save(new OrderEntity(
            "ord-100",
            "CONFIRMED",
            12500L,
            "VND"
        ));
    }
}
```

Đây là skeleton, constructor/entity fields phải khớp project thực. Base class được generated test kế thừa theo cấu hình SCC. Khi generator chạy provider interaction, fixture phải làm cho state tương ứng với given.

### 6.1. Provider state cần cô lập

Không dựa vào dữ liệu còn lại từ test trước. Mỗi interaction cần state có thể tạo lại và dọn dẹp. Nếu test chạy song song, deleteAll trên shared database có thể xóa dữ liệu của test khác. Dùng database/schema/namespace riêng hoặc fixture key riêng; chỉ tuần tự hóa suite khi không thể cô lập.

### 6.2. Transaction và MockMvc

MockMvc thường xử lý request trong cùng test process, nhưng transaction semantics còn phụ thuộc Spring test configuration và cách repository/service commit. Đừng mặc định rollback test tự động dọn mọi side effect trong mọi mode. Với RANDOM_PORT hoặc HTTP request trên thread khác, transaction của test thread không tự bao phủ request thread.

## 7. Sinh và chạy provider verification tests

SCC plugin đọc contract DSL và sinh provider tests. Các task cụ thể phụ thuộc plugin version, nhưng quy trình thường gồm:
1. Generate tests từ contracts.
2. Compile generated source.
3. Chạy JUnit test task.
4. Đọc report theo từng interaction.

Các lệnh ví dụ để developer chạy trong project:

```bash
./gradlew clean test
```

Hoặc chạy task generation/verification riêng theo task names của plugin version. Không đoán task name khi chưa xem Gradle task graph của dự án.

Provider verification phải thực thi trên implementation. Nếu provider trả:
- HTTP 200 đúng body/headers: interaction có thể PASS.
- HTTP 404 do state thiếu: fixture/provider state cần điều tra.
- Field orderId thiếu hoặc amountMinor sai kiểu: implementation không đáp ứng contract.
- Content-Type khác: response headers cần kiểm tra.
- Path không được map: controller routing hoặc test mode có vấn đề.

### 7.1. Không chấp nhận build xanh với zero tests

Nếu contract DSL directory sai hoặc generated tests không được JUnit discover, build có thể chạy các unit tests khác và vẫn xanh. Cần kiểm tra generated test count và report. Nếu có contract interaction dự kiến mà không có test invocation, không được ghi nhận provider verification PASS.

### 7.2. Provider verification evidence

Lưu lại:
- Contract source revision/commit.
- Provider build/version.
- Generated test count.
- JUnit XML/test report.
- Kết quả từng interaction.
- Provider state/test mode.
- Build ID gắn với lần verify.

Bằng chứng này giúp xác định stub artifact sau đó được sinh từ cùng contract revision nào và provider build nào đã đáp ứng.

## 8. Sinh stub mappings và stub JAR

Cùng contract DSL có thể sinh WireMock-compatible stub mappings. SCC Gradle plugin thường cung cấp task đóng gói stub JAR, thường được gọi là verifierStubsJar trong các cấu hình phổ biến.

Artifact ví dụ:

```text
com.example.platform:orders-api:1.4.2:stubs:jar
```

Stub JAR khác application JAR:
- Application JAR chạy provider.
- Stub JAR chứa HTTP mappings cho Stub Runner.
- Cùng group/artifact/version có thể có classifier khác nhau.

Không chỉnh sửa generated mappings trực tiếp. Nếu response cần đổi, sửa contract DSL, generate lại và verify lại provider.

### 8.1. Publication

Ví dụ cấu trúc Gradle Maven Publish minh họa:

```groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifact(tasks.named('verifierStubsJar')) {
                classifier = 'stubs'
            }
        }
    }
}
```

Đây là ví dụ định hướng. SCC plugin có thể đã tích hợp stub artifact vào publication tùy version; thêm lại thủ công có thể gây duplicate classifier. Kiểm tra publication model/output trước khi tùy chỉnh.

### 8.2. Gate trước publication

Một artifact có thể được sinh ngay cả khi provider verification chưa chạy. Nếu tổ chức gọi artifact là verified stub, CI phải bảo đảm:
- Generated provider tests tồn tại.
- Required interactions được discover.
- Tests chạy và PASS.
- Stub artifact được sinh từ cùng contract revision.
- Artifact version/digest immutable.
- Publication chỉ chạy sau gate thành công.

Classifier stubs chỉ chỉ ra loại artifact, không phải chứng nhận provider compatibility.

## 9. Consumer client dùng HTTP abstraction thật

Consumer cần client gọi đúng API. Ví dụ Java client đơn giản dùng RestClient:

```java
@Component
public class OrdersClient {

    private final RestClient restClient;

    public OrdersClient(RestClient.Builder builder,
                        @Value("${orders.api.base-url}") String baseUrl) {
        this.restClient = builder.baseUrl(baseUrl).build();
    }

    public OrderView findById(String orderId) {
        return restClient.get()
            .uri("/api/orders/{id}", orderId)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(OrderView.class);
    }
}
```

Ví dụ dùng Spring Framework có RestClient; nếu project dùng WebClient, Feign hoặc RestTemplate thì giữ abstraction thực tế đó. Consumer contract test nên sử dụng cùng client bean/interceptors/serialization như production, chỉ thay base URL để trỏ tới stub server được sinh từ contract.

DTO:

```java
public record OrderView(
    String orderId,
    String status,
    long amountMinor,
    String currency
) {}
```

Nếu consumer test tự tạo một client khác với production client, test có thể không phát hiện lỗi path/header/auth trong client thật.

## 10. Cấu hình Stub Runner ở consumer

Consumer project cần dependency Stub Runner phù hợp với Spring Boot/SCC release train. Cấu hình minh họa:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.platform:orders-api:1.4.2:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrdersClientContractTest {

    @StubRunnerPort("orders-api")
    int ordersPort;

    @Autowired
    OrdersClient ordersClient;

    @Test
    void readsConfirmedOrder() {
        OrderView order = ordersClient.findById("ord-100");

        assertEquals("ord-100", order.orderId());
        assertEquals("CONFIRMED", order.status());
        assertEquals(12500L, order.amountMinor());
        assertEquals("VND", order.currency());
    }
}
```

Đây là skeleton. Test context phải có cấu hình base URL trỏ đúng Stub Runner port. Cách inject dynamic port vào client properties phải theo Stub Runner version và context lifecycle. Đừng dùng static DynamicPropertySource như thể nó có thể đọc instance field ordersPort; hai lifecycle đó không tự tương thích.

Một cách cấu hình phổ biến là sử dụng annotation/property support của SCC để map stub port vào property, sau đó inject property đó vào client bean. Cần kiểm tra API/property name đúng version. Mục tiêu là:
- Stub Runner resolve đúng artifact.
- Server được khởi chạy trên dynamic port.
- Consumer client base URL trỏ tới server đó.
- Test không gọi provider thật hoặc staging.

### 10.1. Local, remote và classpath mode

- LOCAL: lấy stub từ local Maven repository đã install.
- REMOTE: lấy stub từ repository dùng chung.
- CLASSPATH: dùng stub resources có trên test classpath.

Chọn mode theo nơi artifact thực sự tồn tại. Local success không chứng minh remote repository đã có artifact.

## 11. Cùng một interaction ở consumer

Consumer test gọi client thật và assert kết quả:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.platform:orders-api:1.4.2:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrdersClientContractTest {

    @Autowired
    OrdersClient ordersClient;

    @Test
    void readsConfirmedOrder() {
        OrderView order = ordersClient.findById("ord-100");

        assertEquals("ord-100", order.orderId());
        assertEquals("CONFIRMED", order.status());
        assertEquals(12500L, order.amountMinor());
        assertEquals("VND", order.currency());
    }
}
```

Đây là skeleton; test context phải có cấu hình base URL trỏ đúng Stub Runner port. Nếu base URL vẫn là một địa chỉ provider thật, test có thể gọi service thật hoặc fail connection dù stub server đã chạy.

### 11.1. Cùng tình huống nghĩa là cùng behavior, không phải cùng code

Provider verification và consumer test không cần dùng chung Java DTO hoặc source code. Chúng dùng chung contract expectation:
- Provider phải trả response phù hợp.
- Stub phải trả response được contract mô tả.
- Consumer client phải gửi request và xử lý response phù hợp.

Dùng chung DTO giữa producer/consumer có thể giảm boilerplate nhưng cũng có thể che schema drift nếu cả hai cùng cập nhật thư viện. Contract độc lập vẫn cần kiểm tra compatibility.

### 11.2. Consumer test không xác minh provider

Consumer test xanh với stub chỉ chứng minh consumer client tương thích với stub/contract đã tải. Nó không chứng minh provider version đang deploy đã đáp ứng contract. Bằng chứng đó đến từ provider verification hoặc quy trình compatibility/deployment tương ứng.

## 12. So sánh cùng một interaction qua hai phía

| Thuộc tính | Contract DSL | Provider verification | Consumer Stub Runner test |
|---|---|---|---|
| Method | GET | Request thực gửi tới provider | Client thực gửi GET |
| Path | /api/orders/ord-100 | Controller route được gọi | Client URI được match |
| Accept | JSON | Provider nhận header | Stub matcher kiểm tra header |
| Status | 200 | Provider phải trả 200 | Stub trả 200 |
| Content-Type | application/json | Provider response header | Consumer decoder nhận JSON |
| orderId | ord-100 | Provider body có ID đúng | Client DTO có ID đúng |
| status | CONFIRMED | Provider body có status | Consumer đọc status |
| amountMinor | 12500 | Provider trả integer/number phù hợp | Consumer parse đúng số |
| currency | VND | Provider trả currency | Consumer sử dụng đúng currency |

Nếu provider verification fail, sửa implementation hoặc contract theo quyết định nghiệp vụ. Nếu provider pass nhưng consumer fail, kiểm tra client path/header/decoder/base URL và stub version. Nếu cả hai pass nhưng production lỗi, điều tra deployment/config/network/version selection ngoài phạm vi hai test này.

## 13. Mở rộng scenario: order không tồn tại

Một contract khác có thể mô tả 404:

```groovy
Contract.make {
    description "returns not found for an unknown order"

    request {
        method GET()
        urlPath("/api/orders/ord-404")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status NOT_FOUND()
    }
}
```

Tình huống này nên có provider state rõ ràng: order không tồn tại. Không dựa vào database state ngẫu nhiên. Consumer test có thể kiểm tra client phân loại 404 thành domain result/exception đúng cách.

### 13.1. Không overfit vào một response example

Một contract happy path không thay thế error-path interactions nếu consumer cần xử lý chúng. Thêm interaction cho 404, 400 hoặc 409 khi đó là behavior consumer phụ thuộc. Đừng đưa mọi status code có thể tưởng tượng vào contract; tập trung vào behavior thật.

## 14. Matching rules cho dữ liệu động

Nếu ID, timestamp hoặc correlation ID được sinh động, dùng matching rules thay vì khóa exact value. Ví dụ ý tưởng:

```groovy
body(
    orderId: $(consumer(regex('ord-[a-z0-9-]+')),
               producer('ord-100')),
    status: "CONFIRMED",
    amountMinor: $(consumer(regex('[0-9]+')),
                   producer(12500)),
    currency: "VND"
)
```

Cú pháp matcher chính xác và kiểu dữ liệu regex cần phù hợp SCC DSL version. Đặc biệt, JSON number không nên bị vô tình biến thành string chỉ vì matcher regex biểu diễn text. Hãy dùng matcher hỗ trợ kiểu số nếu cần bảo vệ numeric semantics.

### 14.1. Consumer example phải nằm trong producer matcher

Nếu producer-side matcher chỉ cho phép ord theo chữ số nhưng consumer example là order-100, stub example và provider matcher mâu thuẫn. Chọn example thuộc miền matcher. Nếu amount là số nguyên dương, đừng dùng matcher cho phép chuỗi rỗng hoặc số âm.

### 14.2. Semantic assertions

Matcher type/regex không thể tự xác nhận:
- Amount dùng minor hay major currency.
- Timestamp là UTC hay local time.
- Enum có ý nghĩa gì.
- ID thuộc tenant nào.
- Currency có nằm trong domain allowed set.

Dùng contract examples và provider/consumer semantic tests để bảo vệ các invariant này.

## 15. Chẩn đoán khi provider và consumer test không cùng kết quả

| Hiện tượng | Khả năng | Cách điều tra |
|---|---|---|
| Provider test fail 404 | State fixture thiếu hoặc route sai | Provider state, controller mapping |
| Provider test fail body | Implementation khác contract | JSON fields/types/matcher |
| Stub Runner không tải artifact | Stub JAR chưa publish hoặc sai coordinates | Group/artifact/version/classifier/repository |
| Stub server chạy nhưng consumer nhận 404 | Request path/header/query không match | Client URI và generated mapping |
| Consumer nhận body cũ | Stub version stale/cache | Resolved coordinates/digest |
| Provider pass, consumer fail | Client/decoder/base URL hoặc stub selection | HTTP client configuration |
| Consumer pass, provider chưa chạy | Chưa có provider evidence | Provider CI reports/gate |
| Build xanh nhưng generated tests bằng 0 | Test discovery/DSL directory | Generated source/JUnit report |
| Local pass, CI fail | Repository mode/credentials/version | Compare resolved artifact and config |
| Provider test state flake | Shared DB/parallel test data | Isolate fixtures and test context |

Không sửa stub mapping thủ công để consumer pass nếu contract source/producer implementation vẫn sai. Sửa nguồn, regenerate và verify lại.

## 16. Quản lý version và publication

Stub artifact cần version để consumer biết chính xác contract revision nào đang sử dụng. Ví dụ:

```text
orders-api:1.4.1:stubs
orders-api:1.4.2:stubs
```

Không overwrite 1.4.2 bằng mappings khác. Consumer test cần pin version hoặc ghi lại resolved version/digest. Với release workflow, provider verification và stub artifact phải gắn cùng contract revision; artifact publish chỉ sau gate PASS.

Nếu dùng Pact Broker ở phần khác của module, không nhầm Pact version selection với SCC Maven classifier. SCC Stub Runner thường lấy stub JAR từ Maven/Ivy repository; Pact Broker lưu Pact contracts và verification/deployment records. Hai hệ thống có thể cùng tham gia CI nhưng artifact formats và evidence model khác nhau.

## 17. Bài thực hành theo từng bước

### Bước 1 — chốt interaction

Ghi rõ:
- Provider: orders-api.
- Consumer: checkout-service.
- Request: GET /api/orders/ord-100.
- Header: Accept: application/json.
- Response: 200 JSON.
- Fields: orderId, status, amountMinor, currency.

### Bước 2 — viết contract

Tạo một SCC Groovy contract trong thư mục đã cấu hình. Đặt description dễ đọc và provider state cho order tồn tại. Xác nhận matcher không rộng quá mức.

### Bước 3 — chuẩn bị provider

Implement controller/service để trả response. Viết base class seed đúng provider state và bảo đảm test isolation.

### Bước 4 — generate và chạy provider test

Chạy generation/test tasks phù hợp SCC plugin version. Xác nhận generated test được discover và interaction thực sự chạy. Đọc report; không chấp nhận zero tests.

### Bước 5 — sinh stub JAR

Tạo stub artifact từ cùng contract revision. Kiểm tra classifier stubs, coordinates, JAR contents và mappings.

### Bước 6 — publish artifact

Publish lên repository mà consumer có quyền đọc. Dùng immutable version. Nếu gọi artifact là verified, gate publication theo provider test result.

### Bước 7 — cấu hình consumer Stub Runner

Pin group/artifact/version/classifier. Chọn LOCAL/REMOTE/CLASSPATH đúng nguồn. Inject dynamic stub port vào client base URL.

### Bước 8 — chạy consumer test

Dùng HTTP client bean thật của checkout service. Gọi method tương ứng và assert DTO/domain behavior. Xác nhận test không gọi provider runtime.

### Bước 9 — thử một thay đổi phá vỡ

Đổi response provider từ orderId sang id trong implementation mà không đổi contract. Provider verification phải fail nếu contract yêu cầu orderId. Consumer test với stub cũ có thể vẫn pass; đây là lý do cần provider verification độc lập.

### Bước 10 — sửa và phát hành version mới

Khôi phục behavior hoặc thiết kế migration có versioning. Chạy provider verification, regenerate stub và publish version mới; cập nhật consumer có kiểm soát.

## 18. Những gì cần ghi nhận trong CI

Một pipeline thực tế nên lưu:
- Contract commit/digest.
- Provider application version/commit.
- Generated provider test count.
- Provider JUnit report.
- Stub artifact coordinates/classifier/digest.
- Repository publication result.
- Consumer resolved stub version.
- Consumer test report.
- CI run links và branch metadata.

Không gộp hai test result thành một trạng thái “contract green” không giải thích. Provider verification PASS và consumer Stub Runner PASS là hai bằng chứng khác nhau. Nếu một trong hai không chạy, cần ghi trạng thái chưa có evidence.

### 18.1. Gate tối thiểu

- Provider verification phải chạy đủ interactions dự kiến.
- Không publish verified stub nếu provider test fail/skip/0 tests.
- Stub artifact phải từ cùng contract revision đã verify.
- Consumer phải resolve đúng immutable artifact.
- Consumer test phải dùng đúng Stub Runner port.
- Build reports phải truy vết được version.

## 19. Checklist hoàn thành bài thực hành

### Contract
- [ ] Có một SCC contract mô tả cùng HTTP interaction.
- [ ] Provider/consumer names và description rõ.
- [ ] Method/path/header được mô tả.
- [ ] Status/content type/body được mô tả.
- [ ] Matching rules bảo vệ field và semantics quan trọng.
- [ ] Provider state mô tả đúng dữ liệu scenario.

### Provider
- [ ] Controller/service implement interaction.
- [ ] Base class chuẩn bị state.
- [ ] Generated tests được sinh.
- [ ] JUnit discover và chạy interaction.
- [ ] Provider verification PASS.
- [ ] Test report gắn với provider build và contract revision.

### Stub
- [ ] Stub mappings được sinh từ cùng contract.
- [ ] Stub JAR có classifier stubs.
- [ ] JAR chứa mappings đúng.
- [ ] Artifact coordinates/version immutable.
- [ ] Publication chạy sau verification gate.
- [ ] Consumer repository có thể resolve artifact.

### Consumer
- [ ] Stub Runner dùng đúng coordinates/classifier.
- [ ] Mode local/remote/classpath đúng.
- [ ] Stub server được khởi chạy.
- [ ] Client base URL dùng dynamic stub port.
- [ ] Test dùng HTTP client thật.
- [ ] Assertions kiểm tra consumer behavior.
- [ ] Consumer không gọi provider thật.

## Kết luận

Cùng một tình huống HTTP trong Spring Cloud Contract bắt đầu từ một contract DSL có phiên bản. Provider dùng contract đó để sinh verification test chạy trên implementation và chuẩn bị provider state; consumer dùng stub mappings được sinh từ chính contract để chạy HTTP client thật qua Stub Runner. Hai phía vì thế kiểm tra cùng method, path, headers, status và body nhưng ở hai ranh giới khác nhau.

Một consumer test xanh chỉ chứng minh client tương thích với stub đã resolve; nó không thay thế provider verification. Một stub JAR được sinh cũng chưa tự chứng minh provider đã PASS. Hãy xác nhận generated tests thực sự chạy, gate publication theo verification result, pin classifier/version và gắn artifact với contract revision. Khi thay đổi implementation làm provider test fail, contract đã phát hiện drift trước khi consumer gặp lỗi ở môi trường tích hợp.

