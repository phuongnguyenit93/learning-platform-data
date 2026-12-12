# Chọn tích hợp Pact phù hợp với Spring Framework và Spring Boot

Một dự án Java/Spring có thể dùng Pact ở **phía consumer**, **phía provider**, hoặc cả hai. Nhưng “dùng Pact với Spring” không chỉ là thêm một dependency vào `pom.xml`: cách ghép Pact vào JUnit 5, Spring Test, HTTP client và môi trường chạy quyết định **hợp đồng nào được kiểm tra**, **provider thật có được gọi không** và **bằng chứng có đủ để hỗ trợ CI/CD hay không**.

Ví dụ, một service dùng Spring MVC và chạy bằng `@SpringBootTest(RANDOM_PORT)` có thể xác minh Pact qua HTTP thật. Một controller test dùng `@WebMvcTest` lại không tự mở HTTP port; nó có thể cần `MockMvcTestTarget` trong tích hợp Pact phù hợp. Với ứng dụng WebFlux, gọi `WebTestClient` trong test thông thường không đồng nghĩa Pact verifier đã biết cách dùng WebTestClient. Nếu chọn sai mô hình test target, nhóm dễ gặp lỗi “connection refused”, các filter bảo mật bị bỏ qua hoặc có một test xanh chỉ xác minh mock thay vì ứng dụng cần triển khai.

Bài thuộc chương **Pact với Spring**, trong module thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Ta sẽ đi từ cách nhận diện ứng dụng, chọn integration theo vai trò consumer/provider, tới ví dụ Java, quản lý fixture, phiên bản hợp đồng, CI/CD và các lỗi tích hợp phổ biến. Đích đến là một **quyết định có căn cứ theo kiến trúc và mục tiêu kiểm thử**, không phải một cấu hình cố định áp dụng cho mọi Spring project.

## 1. Trước tiên phân biệt ba lớp tích hợp

Các thành phần dễ bị nhầm thành một công cụ duy nhất:

| Lớp | Vai trò thực sự | Ví dụ |
|---|---|---|
| **Pact consumer** | Mô tả tương tác mà consumer cần; chạy client thật với mock provider và sinh Pact JSON | `PactConsumerTestExt`, `@Pact`, `@PactTestFor` |
| **Pact provider** | Chạy verifier với những Pact đã có trên provider runtime/test target | `@Provider`, `@PactBroker`, `PactVerificationInvocationContextProvider` |
| **Spring Test** | Dựng application context, HTTP stack, MVC slice, WebFlux runtime và test dependencies | `@SpringBootTest`, `@WebMvcTest`, `MockMvc`, `@WebFluxTest` |
| **Pact Broker** | Lưu Pact, version và verification results; hỗ trợ đánh giá khả năng deploy | Publish Pact, publish provider verification, `can-i-deploy` |
| **Spring Cloud Contract** | Một hướng tổ chức contract khác, thường qua DSL sinh provider tests và stub | Contract DSL, Verifier, Stub Runner |

Pact là **framework kiểm thử hợp đồng**; Spring Framework và Spring Boot cung cấp **mã ứng dụng cùng test infrastructure**. Spring Cloud Contract là **công cụ khác**, không phải dependency bắt buộc để Pact hoạt động.

Đặc biệt, cùng một ứng dụng có thể vừa là consumer của dịch vụ A, vừa là provider của dịch vụ B. Khi đó nó cần **hai bộ test với hai trách nhiệm khác nhau**, dù đặt trong cùng repository.

## 2. Ma trận quyết định nhanh

| Bối cảnh | Điểm tích hợp nên cân nhắc trước | Lý do |
|---|---|---|
| Spring Boot là **consumer** gọi HTTP API khác | Pact JVM consumer JUnit 5 + client thật + Pact mock server | Đảm bảo request do client gửi và response client giải mã đúng |
| Spring Boot MVC là **provider**, cần kiểm tra toàn HTTP stack | Pact JVM provider JUnit 5 + `@SpringBootTest(RANDOM_PORT)` + `HttpTestTarget` | Gọi endpoint HTTP thật, bao gồm MVC binding, filters và serialization |
| Spring MVC là provider, chỉ muốn kiểm tra controller slice | Tích hợp Pact JUnit 5 Spring với `MockMvcTestTarget`, nếu version hỗ trợ | Không cần mở port; kiểm tra controller với Spring MVC test infrastructure |
| Spring WebFlux là provider | `@SpringBootTest(RANDOM_PORT)` + Pact `HttpTestTarget` | Dùng HTTP thật, không phụ thuộc việc verifier có adapter WebTestClient hay không |
| Spring Boot consumer dùng `RestTemplate`/`RestClient`/`WebClient` | Cùng Pact consumer JUnit 5; thay base URL client thành URL mock | Pact không buộc client dùng một thư viện HTTP nhất định |
| Dự án cũ chỉ chạy JUnit 4 | Pact JUnit 4 tích hợp tương ứng hoặc kế hoạch chuyển JUnit 5 | Không trộn cơ chế runner/rule JUnit 4 với extension JUnit Jupiter |
| API chỉ xử lý message/event | Pact message interactions và provider message verification | Không dùng `HttpTestTarget` cho một hợp đồng không phải HTTP |
| Nhiều consumer deploy độc lập | Pact Broker + version selectors + verification publication | Giữ bằng chứng tương thích theo participant/version |
| Nhóm muốn contract DSL sinh stub JAR cho Spring | Đánh giá Spring Cloud Contract thay vì mặc nhiên ghép Pact | Mô hình sinh artifact/test khác nhau |

**Ưu tiên mặc định thực tế:** với HTTP provider Spring Boot, khi mục tiêu là bảo vệ giao diện mà consumer sẽ gọi ở production, **kiểm chứng qua HTTP port thật** thường cho độ bao phủ tích hợp sát thực tế hơn controller slice. Chỉ chọn slice khi ranh giới muốn kiểm thử và những gì được mock đã được nêu rõ.

## 3. Sơ đồ chọn đường đi theo vai trò

```mermaid
flowchart TD
    A["Service Spring đang đứng ở vai trò nào?"] --> B{"Consumer gọi service khác?"}
    B -->|Có| C["Pact consumer JUnit 5 + client thật + mock provider"]
    B -->|Không| D{"Provider nhận request HTTP?"}
    C --> E["Sinh Pact JSON, publish với consumer version"]
    D -->|Có| F{"Có cần xác minh toàn HTTP stack?"}
    F -->|Có| G["SpringBootTest RANDOM_PORT + HttpTestTarget"]
    F -->|Không, MVC slice là đủ| H["WebMvcTest + MockMvcTestTarget nếu tích hợp hỗ trợ"]
    D -->|Không, message/event| I["Pact message contract + message test target"]
    G --> J["Provider verification + @State"]
    H --> J
    I --> J
    E --> K["Pact Broker"]
    J --> L["Publish verification + provider version"]
    L --> K
    K --> M["can-i-deploy theo môi trường"]
```

Nếu một service vừa nhận HTTP từ các consumer khác vừa gọi downstream, nó đi qua **cả nhánh consumer lẫn provider**. Không nên dùng một test class duy nhất để làm cả hai: Pact mock server dành cho **consumer test** khác với test target đang phục vụ **provider verification**.

## 4. Chọn artifact/dependency đúng theo JUnit và phía tích hợp

Trong một dự án Spring Boot mới sử dụng JUnit Jupiter, các artifact Pact JVM thường được lựa chọn theo **consumer** và **provider**. Ví dụ phụ thuộc Gradle Groovy DSL mang tính định hướng:

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'

    // Chỉ khi module này có consumer Pact tests:
    testImplementation 'au.com.dius.pact.consumer:junit5:<pact-version>'

    // Chỉ khi module này cần provider Pact verifier JUnit 5:
    testImplementation 'au.com.dius.pact.provider:junit5:<pact-version>'

    // Khi dùng các adapter Pact chuyên cho Spring, ví dụ MockMvc:
    testImplementation 'au.com.dius.pact.provider:junit5spring:<pact-version>'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

`<pact-version>` là placeholder: cần thay bằng **phiên bản Pact JVM được dự án xác nhận tương thích**. Tên artifact, package và API của một số integration có thể thay đổi theo dòng Pact JVM; hãy kiểm tra module thực sự được phát hành cho phiên bản định dùng trước khi đưa vào build. Dự án không cần thêm tất cả artifact chỉ vì bảng có liệt kê.

Tương tự, đoạn Maven phụ thuộc consumer:

```xml
<dependency>
    <groupId>au.com.dius.pact.consumer</groupId>
    <artifactId>junit5</artifactId>
    <version>YOUR_PACT_VERSION</version>
    <scope>test</scope>
</dependency>
```

Provider test dùng dependency phía provider tương ứng; nếu dùng adapter Spring MockMvc, bổ sung module tích hợp chuyên biệt của dòng phiên bản đó. Hãy giữ các module Pact trong cùng một tập phiên bản tương thích thay vì ghép consumer một major version và provider integration một major khác.

### 4.1. Checklist tương thích hệ sinh thái

- **JUnit 5/Jupiter hay JUnit 4?** `@ExtendWith` và `@TestTemplate` thuộc hệ JUnit 5; `@RunWith` và `@Rule` thuộc JUnit 4.
- **Spring Framework hay Spring Boot?** Boot cung cấp auto-configuration và test starter thuận tiện; Pact vẫn có thể dùng trong ứng dụng Spring không dùng Boot nếu test target được dựng đúng.
- **Spring MVC hay WebFlux?** Cách chạy HTTP target và controller slice khác nhau.
- **Java baseline, Spring Boot major version, namespace `javax`/`jakarta`?** Đây là điểm có thể gây xung đột dependency/bytecode khi chọn Pact/Spring Test version.
- **HTTP hay messaging?** Pact HTTP interactions và message interactions có API/test targets khác nhau.
- **Pact specification version?** Consumer pact và provider verifier/Broker phải hiểu định dạng tương ứng.
- **Pact Broker/self-hosted platform?** Chọn cơ chế authentication và version selectors phù hợp.
- **Maven Surefire/Gradle Test?** Test runner phải thực sự khám phá và chạy JUnit Jupiter tests.

Không nên thêm một Spring starter chỉ để làm Pact “tự chạy”. Với HTTP consumer test, consumer mock server của Pact hoạt động độc lập với provider Spring application context.

## 5. Tích hợp ở phía consumer: Spring HTTP client gọi Pact mock server

Giả sử `checkout-service` dùng Spring `RestClient` để gọi `catalog-api`:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json
```

Consumer cần response:

```json
{
  "sku": "sku-42",
  "price": {
    "amount": 89.90,
    "currency": "VND"
  }
}
```

Một client tối giản:

```java
record PriceDto(BigDecimal amount, String currency) {}
record ProductDto(String sku, PriceDto price) {}

final class CatalogClient {
    private final RestClient http;

    CatalogClient(RestClient http) {
        this.http = http;
    }

    ProductDto getProduct(String sku) {
        return http.get()
            .uri("/products/{sku}", sku)
            .header("Accept", "application/json")
            .retrieve()
            .body(ProductDto.class);
    }
}
```

Ví dụ dùng `RestClient` có ở những phiên bản Spring Framework phù hợp; với ứng dụng dùng `RestTemplate` hay `WebClient`, thay cách gọi HTTP nhưng **không thay vai trò Pact test**. Hãy inject base URL vào client thay vì cố định địa chỉ thật trong code, để test trỏ được tới mock server.

### 5.1. Pact consumer test JUnit 5

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CatalogConsumerPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact availableProduct(PactDslWithProvider pact) {
        return pact
            .given("product sku-42 has a price")
            .uponReceiving("checkout requests an available product")
                .method("GET")
                .path("/products/sku-42")
                .headers("Accept", "application/json")
            .willRespondWith()
                .status(200)
                .headers("Content-Type", "application/json")
                .body(new PactDslJsonBody()
                    .stringType("sku", "sku-42")
                    .object("price")
                        .decimalType("amount", 89.90)
                        .stringValue("currency", "VND")
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "availableProduct")
    void clientReadsProductPrice(MockServer mockServer) {
        RestClient http = RestClient.builder()
            .baseUrl(mockServer.getUrl())
            .build();

        CatalogClient client = new CatalogClient(http);
        ProductDto product = client.getProduct("sku-42");

        assertEquals("sku-42", product.sku());
        assertEquals("VND", product.price().currency());
        assertTrue(product.price().amount().signum() > 0);
    }
}
```

Các import, dependency và helper DTO ngoài đoạn mã được giả định nằm trong project thật. Phân biệt:

1. `PactConsumerTestExt` đăng ký tích hợp JUnit 5.
2. `@Pact` dựng interaction sẽ được lưu vào Pact JSON.
3. `@PactTestFor` chọn provider và phương thức tạo pact tương ứng cho ca test.
4. `MockServer` cung cấp URL mock để client thực sự gọi.
5. `@Test` chứng minh client tạo đúng request và xử lý response.
6. `given(...)` chỉ mô tả provider state cho verification sau này; consumer test không seed database provider thật.

**Không cần khởi động toàn bộ Spring Boot application cho consumer test** nếu có thể tạo client với dependency đơn giản. Với client có nhiều interceptor/codec/security, có thể dùng Spring test context để tạo client đúng như production nhưng vẫn chuyển base URL sang mock server. Tránh dùng một mock `CatalogClient` do Mockito dựng sẵn rồi tuyên bố đã kiểm thử hợp đồng HTTP: như vậy không có request thực nào đi tới Pact mock server.

### 5.2. Khi consumer dùng WebClient

Với Spring WebFlux hoặc ứng dụng dùng `WebClient`, Pact consumer test vẫn cần client gửi HTTP tới `mockServer.getUrl()`. Ví dụ nguyên tắc:

```java
WebClient webClient = WebClient.builder()
    .baseUrl(mockServer.getUrl())
    .build();

ProductDto product = webClient.get()
    .uri("/products/{sku}", "sku-42")
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .bodyToMono(ProductDto.class)
    .block();
```

`block()` ở đây chỉ để test minh họa đồng bộ dễ đọc; trong code reactive production, cần tôn trọng mô hình bất đồng bộ và tránh blocking trên event loop. Có thể dùng StepVerifier để assert reactive stream. Điều Pact quan tâm là **HTTP request thật của WebClient tới mock server**, không phải test có sử dụng blocking hay không.

### 5.3. Những lỗi consumer integration đặc trưng

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Pact mock báo chưa nhận interaction | Client gọi URL thật/hardcode thay vì mock URL | Inject base URL từ `MockServer` |
| Pact mock từ chối request | Path/method/query/header khác hợp đồng | So log HTTP request với Pact |
| Test xanh nhưng không tạo Pact file | Chưa gắn Pact extension/factory method đúng hoặc output khác | Kiểm tra test discovery, pactMethod và output |
| WebClient không giải mã response | Sai `Content-Type`/codec hoặc DTO | Kiểm tra client config và media type |
| Test fail vì network proxy/service discovery | Client bị auto-wiring tới endpoint thật | Cô lập cấu hình client trong test |
| Client nhận additional JSON field rồi lỗi | JSON decoder cấu hình strict | Quyết định chính sách unknown fields của client theo API |

Khi test consumer chạy thành công, Pact JSON được publish từ consumer CI theo **consumer application version**. Chưa có bằng chứng rằng provider thật đang đáp ứng; phần đó nằm ở provider verification.

## 6. Provider Spring Boot qua HTTP thật: lựa chọn cơ sở

Nếu `catalog-api` là provider dùng Spring Boot và cần verify những Pact do consumer đã publish, cách dễ hiểu là khởi động Spring Boot trên port test và để Pact gửi HTTP request tới ứng dụng.

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Provider("catalog-api")
@PactBroker
class CatalogPactProviderVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    ProductRepository products;

    @BeforeEach
    void setupTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("product sku-42 has a price")
    void pricedProduct() {
        // Chỉ thao tác với database kiểm thử cô lập.
        products.deleteAll();
        products.save(productFixture("sku-42", "89.90", "VND"));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là skeleton cần bổ sung imports, repository/entity, `productFixture`, Pact Broker credentials, selectors và publication settings theo bản Pact JVM được dùng. `@LocalServerPort` thuộc Spring Boot test infrastructure; cách import có thể thay đổi giữa các dòng Boot.

Ý nghĩa của từng annotation/cấu hình:

| Thành phần | Trách nhiệm |
|---|---|
| `@SpringBootTest(RANDOM_PORT)` | Khởi động Spring Boot server test trên cổng thực |
| `@Provider("catalog-api")` | Khai báo provider identity trùng với Pact consumer |
| `@PactBroker` | Lấy Pact từ Broker theo cấu hình, không tự publish result |
| `@State(...)` | Dựng điều kiện dữ liệu tương ứng với `given` ở Pact |
| `HttpTestTarget("localhost", port)` | Định tuyến HTTP verifier tới server test |
| `@TestTemplate` | JUnit chạy các invocation cho interactions |
| `PactVerificationInvocationContextProvider` | Cung cấp các invocation dựa trên Pact |
| `context.verifyInteraction()` | Thực hiện kiểm chứng response provider thật |

### 6.1. Tại sao RANDOM_PORT thường phù hợp hơn MOCK?

`@SpringBootTest(webEnvironment = MOCK)` thường tải Spring web application context nhưng **không mở HTTP server trên port thật**. Nếu gắn `HttpTestTarget("localhost", 8080)`, verifier có thể nhận `connection refused` hoặc vô tình gọi một process khác đang chạy.

Khi muốn test HTTP qua network stack, dùng `RANDOM_PORT` và port được Spring Boot cung cấp. Không khóa port 8080/9090 nếu không có yêu cầu đặc biệt, vì CI chạy song song dễ đụng cổng.

Đặt Pact verifier HTTP target vào chính `@SpringBootTest` có thể bao phủ nhiều phần giống production hơn slice:

- Routing/handler mapping;
- Spring MVC hoặc WebFlux HTTP stack đang chạy;
- Filters, interceptors và security chain (nếu cấu hình test không tắt chúng);
- Serialization, headers, content negotiation;
- Global exception handling;
- Bean wiring và service/business behavior có sẵn ở test context.

Tuy nhiên, đây vẫn là **test environment**, không chứng minh toàn bộ production configuration, gateway, TLS hay network middleware hoạt động đúng. Có thể cần integration/E2E test bổ sung.

### 6.2. Spring Framework không dùng Boot

Nếu provider chỉ dùng Spring Framework, không có `@SpringBootTest` hoặc `@LocalServerPort`. Pact vẫn có thể verify bằng `HttpTestTarget` khi dự án dựng được HTTP server test bằng phương thức phù hợp. Điều cần giữ là **endpoint target phải thực sự lắng nghe** và chạy implementation cần kiểm chứng.

Không nên chọn tích hợp chỉ theo tên framework: một Spring app chạy trên embedded servlet container, một app chạy external Tomcat và một WebFlux app chạy Reactor Netty cần cơ chế khởi động test khác nhau, dù Pact HTTP verifier gửi request theo nguyên tắc tương tự.

## 7. Provider Spring MVC controller slice: MockMvcTestTarget

Có những trường hợp nhóm muốn xác minh một controller MVC với `@WebMvcTest`, không dựng đầy đủ application server và database. Spring MVC hỗ trợ `MockMvc` để gọi controller trong cùng process mà không mở HTTP port.

```java
@WebMvcTest(ProductController.class)
@Provider("catalog-api")
@PactFolder("pacts")
class CatalogControllerPactSliceTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    ProductService productService;

    @BeforeEach
    void setup(PactVerificationContext context) {
        context.setTarget(new MockMvcTestTarget(mockMvc));
    }

    @State("product sku-42 has a price")
    void productAvailable() {
        when(productService.getProduct("sku-42"))
            .thenReturn(productDto("sku-42", "89.90", "VND"));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đoạn này là **khung minh họa**, không phải class tự biên dịch: `productDto` cần định nghĩa; mock bean API có thể khác theo Spring Boot version (ví dụ `@MockitoBean` trong dòng mới thay cho `@MockBean` ở một số thiết lập), và `MockMvcTestTarget` yêu cầu dependency/adapter Pact Spring hỗ trợ cùng phiên bản. `@PactFolder("pacts")` chỉ minh họa kiểm chứng từ Pact cục bộ, không mặc nhiên tạo bằng chứng Broker.

**Điều cần hiểu:**

- `MockMvcTestTarget` không mở server HTTP; nó dùng MockMvc để chuyển request tới Spring MVC test context.
- `@WebMvcTest` chỉ tải một slice và thường mock tầng service/repository; do đó có thể bỏ qua lỗi wiring, transaction và phụ thuộc của ứng dụng đầy đủ.
- Một consumer Pact sẽ so request/response với controller đã setup, nhưng những hành vi bị mock không được test.
- Có thể bổ sung provider Pact source từ Broker theo cấu hình tích hợp phù hợp; không nhầm folder-local PASS với Broker verification results.

### 7.1. Khi nào slice là lựa chọn có căn cứ?

Chọn MockMvc slice khi mục tiêu chính là **HTTP mapping, validation, JSON serialization và exception handling của một controller**, đặc biệt nếu khởi động full application context rất nặng. Điều kiện là nhóm **chấp nhận phạm vi kiểm chứng hẹp** và có các bài test khác để bảo vệ service/database behavior.

Không chọn slice chỉ vì nó chạy nhanh nếu lỗi từng xảy ra ở security filter, persistence hoặc service layer mà slice đang mock bỏ qua. Với contract liên quan quyền truy cập/authorization, cần bảo đảm security chain thực sự được test hoặc dùng HTTP integration target.

### 7.2. Khác biệt HTTP target và MockMvc target

| Khía cạnh | `HttpTestTarget` trên RANDOM_PORT | `MockMvcTestTarget` trên `@WebMvcTest` |
|---|---|---|
| Server lắng nghe HTTP | Có | Không |
| Bao phủ network/servlet-reactive adapter | Gần sát runtime test | Giả lập trong Spring MVC test framework |
| Cần khởi động đầy đủ Spring Boot | Thường có | Không; slice |
| Service/repository | Dùng bean thật trừ phần override test | Thường được mock |
| Filter/security | Theo cấu hình integration test | Phụ thuộc slice/filter config |
| Tốc độ | Có thể chậm hơn | Thường nhẹ hơn |
| Rủi ro | Fixture phức tạp, startup lâu | False confidence khi mock quá nhiều |
| Hợp đồng chứng minh | Provider instance ở HTTP boundary | Controller behavior trong mock MVC boundary |

## 8. Provider WebFlux: tránh đồng nhất WebTestClient với Pact target

Spring WebFlux có `WebTestClient`, một công cụ mạnh để test reactive endpoints. Nhưng việc một unit/integration test dùng `WebTestClient` **không tự tạo kết nối giữa WebTestClient và Pact provider verifier**.

Nếu dự án chưa có adapter Pact cho `WebTestClient` được phiên bản library hỗ trợ, đường đi chắc chắn dễ hiểu là:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Provider("reactive-catalog-api")
@PactBroker
class ReactiveCatalogPactVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Provider state handlers/fixture và broker configuration cần bổ sung tương tự MVC. Pact verifier gửi HTTP request tới WebFlux application đang chạy; WebFlux xử lý request với router/controller, codecs và reactive services.

Với `@WebFluxTest`, một test có thể bind WebTestClient trực tiếp vào application context mà không mở port. **Không thể dùng một `HttpTestTarget` trỏ vào cổng tưởng tượng.** Nếu cần verification theo kiểu không mở server, chỉ sử dụng adapter được công cụ phiên bản đó tài liệu hóa và có test chứng minh nó thực thi Pact interaction đúng; nếu không, dùng server HTTP test hoặc phạm vi test khác.

### 8.1. Chú ý lỗi thời gian và reactive scheduling

- Nếu handler dùng timeouts hoặc retry, Pact provider verification vẫn so response của HTTP request thực; test cần giới hạn thời gian hợp lý.
- Tránh fixture phụ thuộc vào event chưa hoàn tất khi verifier gửi request.
- Không dùng `block()` trong event-loop production chỉ để làm vừa test.
- Nếu response là Server-Sent Events hoặc streaming lâu dài, Pact HTTP request/response tiêu chuẩn có thể không thể diễn đạt hết giao thức thời gian thực; cần chiến lược kiểm thử bổ sung.

## 9. Provider state: lựa chọn tích hợp quyết định cách cô lập dữ liệu

`@State` là cầu nối giữa lời mô tả trong consumer Pact và điều kiện cần có khi provider verification. Ví dụ consumer ghi:

```text
Given "product sku-42 has a price"
When  GET /products/sku-42
Then  200 and price.amount is number
```

Với full `@SpringBootTest`, state handler có thể tạo dữ liệu trong database thử nghiệm. Với `@WebMvcTest`, state handler có thể cấu hình hành vi Mockito stub cho `ProductService`. Hai cách có ý nghĩa khác nhau:

| Test target | Cách chuẩn bị state | Điều có thể chứng minh | Điều chưa chứng minh |
|---|---|---|---|
| Full HTTP Spring Boot | Seed database test, stub dependency ngoài được xác định | Controller + service + persistence trong phạm vi test | Môi trường production hoàn chỉnh |
| MockMvc controller slice | Configure mocked service trả DTO | Mapping + serialization + controller logic | Truy xuất database và nghiệp vụ bị mock |
| WebFlux full HTTP | Seed reactive repository hoặc mock dependency ngoài có kiểm soát | Reactive HTTP pipeline cùng application beans | Hành vi gateway/message stream ngoài test |
| Message verification | Setup producer/message factory | Nội dung message phù hợp contract | Việc gửi nhận qua toàn bộ broker/bus nếu không được test |

Trong mọi trường hợp, không dùng database production, không phụ thuộc thứ tự chạy các interaction và không đưa dữ liệu khách hàng thật vào Pact file. Fixture nên có ID, timestamp và enum cố định hoặc matcher phù hợp.

### 9.1. Transaction và RANDOM_PORT

Một bẫy phổ biến: test setup lưu entity trong transaction gắn với test thread rồi verifier gọi server HTTP trong một thread/transaction khác. Dữ liệu chưa commit có thể không hiện diện và provider trả 404 dù `@State` trông đúng.

Cần quản lý cách seed/cleanup phù hợp để dữ liệu được ứng dụng nhìn thấy, ví dụ fixture committed trên test DB hoặc cleanup rõ ràng cho mỗi state. Không vô tình dựa vào rollback của test method nếu request được thực thi ngoài transaction đó. Khi test chạy song song, dùng schema/container/database riêng hoặc chiến lược isolation để các state không xung đột.

## 10. Chọn nguồn Pact và xuất bản bằng chứng

Provider test có thể lấy Pact từ file trong workspace hoặc từ Pact Broker. Những cách này không hoàn toàn tương đương về **khả năng truy vết phiên bản**:

- `@PactFolder`: phù hợp khi cần debug/tái hiện với Pact JSON cục bộ hoặc có quy trình artifact riêng.
- `@PactBroker`: thích hợp khi provider CI cần chọn Pact theo consumer version/branch/deployment từ Broker.

Cấu hình một provider verification test với Broker **không tự động publish result**. Có hai việc tách biệt:

1. **Tải Pact** mà consumer đã publish.
2. **Ghi verification result** gắn với đúng provider application version.

Các project Pact JVM thường cấu hình publication bằng các JVM properties kiểu:

```text
pact.verifier.publishResults=true
pact.provider.version=<immutable-provider-version>
pact.provider.branch=<provider-branch>
```

Kiểm tra tên property và phạm vi hỗ trợ theo Pact JVM version thực tế. Chỉ bật publish trong CI có build identity đáng tin và credentials thích hợp; tránh publish PASS từ laptop dưới tên version của một build khác.

Một pipeline mô hình:

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    participant D as Deploy CI
    C->>C: Pact JUnit 5 consumer test
    C->>B: Publish Pact + consumer SHA
    P->>B: Chọn Pact của versions liên quan
    P->>P: Spring test target + @State + verifier
    P->>B: Publish verification + provider SHA
    D->>B: can-i-deploy theo environment
    B-->>D: Kết quả tương thích
    D->>D: Deploy đúng artifact nếu hợp lệ
```

### 10.1. Local PASS không phải Broker evidence

Một provider test `@SpringBootTest` chạy 12 interactions PASS nhưng publication tắt chưa cung cấp bằng chứng cho `can-i-deploy`. Tương tự, publish PASS của `catalog-api@p41` không thể dùng để chứng minh `catalog-api@p42` tương thích nếu đó là một binary khác. Phải theo dõi:

- Provider participant name trùng với Pact metadata;
- Consumer Pact versions được chọn và thực sự được chạy;
- Provider build version bất biến;
- Publish result thành công;
- Environment/deployment record được cập nhật sau deploy.

Khi dùng Pact Broker, một lệnh release gate điển hình:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-api \
  --version "$PROVIDER_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Đây là lệnh minh họa CI, không thực thi trong bài học. Không lưu token trong source, Pact JSON hoặc log, và không coi `can-i-deploy` PASS là chứng cứ ứng dụng **đã deploy**; cần ghi nhận deployment sau khi triển khai thành công.

## 11. Spring Boot auto-configuration và những nơi hay gây nhiễu

Spring Boot giúp cấu hình nhanh nhưng có thể làm contract test khó phân tích nếu môi trường test khác production.

### 11.1. Profile và cấu hình runtime

Nếu test dùng `@ActiveProfiles("test")`, các controller, filters, exception handlers hoặc JSON mapper có thể được cấu hình khác. Sự khác biệt cần được **chủ động giới hạn**:

- Cho phép thay database, secret, hostname của dependency ngoài, rate limit hoặc tracing để test ổn định.
- Không âm thầm vô hiệu hóa validation, serialization hoặc security khi contract phụ thuộc chúng.
- Khi mock downstream, kiểm tra giới hạn phạm vi test; đừng suy ra provider đã verify cả hệ thống phân tán.

### 11.2. Serialization JSON và version Jakarta

Một provider Spring Boot nâng major version có thể thay Jackson config, validation annotation, Spring Security behavior hoặc namespace `javax`/`jakarta`. Pact verifier sẽ phát hiện sai response nếu interaction mô tả đúng. Nhưng dependency conflict có thể ngăn test khởi động **trước khi có verification**.

Phân loại:

| Lỗi | Bản chất | Cách tiếp cận |
|---|---|---|
| `NoClassDefFoundError` cho lớp `javax.servlet` hoặc `jakarta.servlet` | Không tương thích dependency/API | Kiểm tra Spring/Pact integration versions |
| `NoSuchMethodError` trong Spring Test hoặc Pact | Xung đột dependency versions | Căn chỉnh thư viện/Dependency Management |
| `No tests found` | JUnit discovery/run config | Kiểm tra Jupiter/TestTemplate và task |
| `Connection refused` | Target không lắng nghe HTTP | Kiểm tra RANDOM_PORT và `HttpTestTarget` |
| Response `401/403` | Security config hoặc thiếu auth contract/fixture | Đánh giá interface đã công bố và security test setup |
| Response `404` cho state có dữ liệu | Route, seed/transaction, base path | Kiểm tra target, fixture, mapping |
| JSON khác field naming | Jackson naming policy, DTO, module | So expected/actual theo Pact matcher |
| `Content-Type` khác | Content negotiation/converter | Kiểm tra API media type |
| Test rất nhanh nhưng provider không được gọi | Mock/stub hoặc slice sai phạm vi | Xác nhận target và số invocation |

### 11.3. Test context caching và chạy song song

Spring Test có thể cache application context giữa tests. Provider state có thể làm thay đổi database hoặc mock behavior trong context được tái sử dụng. Nếu test suite chạy song song và dùng chung mutable state, một interaction có thể ảnh hưởng interaction khác. Giải pháp là fixture isolation, reset mocks, database scope rõ, và khi cần tách test tasks hoặc context. Không dựa vào thứ tự test để build Pact verification thành công.

## 12. Một cách chọn môi trường test theo mức tin cậy

Có ba mức, từ nhanh đến sát ứng dụng:

### Mức A — consumer client với Pact mock server

Dùng khi **service đang tiêu thụ API khác**. Không cần Boot context trừ khi client wiring đòi hỏi. Test xem request do client gửi có đúng với interaction và DTO có xử lý response không. Không chứng minh provider thật.

### Mức B — provider controller slice với MockMvc

Dùng khi muốn kiểm tra giao diện của controller MVC riêng lẻ. Kiểm tra bindings, validation và response mapping trong phạm vi slice. Không chứng minh repository/service không được mock.

### Mức C — provider full HTTP với SpringBootTest

Dùng khi cần bằng chứng provider thực sự đáp ứng contract qua HTTP boundary, gồm nhiều bean và infrastructure hơn. Tốn tài nguyên hơn nhưng gần hành vi tích hợp hơn.

```text
Phạm vi tương tác được kiểm chứng:

Consumer:
  Client thật -> Pact mock server
  (không có provider thật)

Provider MVC slice:
  Pact verifier -> MockMvc -> controller/test slice
  (không có HTTP listener và thường mock service)

Provider full HTTP:
  Pact verifier -> HTTP port -> Spring application
  (HTTP stack + các bean của test context)
```

Đây không phải thứ hạng chất lượng tuyệt đối. Mức A và Mức C trả lời **hai câu hỏi khác nhau** nên thường cần cả hai ở hai repository. Mức B có thể tăng tốc feedback cho controller nhưng không nên thay thế Mức C nếu yêu cầu release gate đòi hỏi provider end-to-end HTTP compatibility.

## 13. So sánh Pact với Spring Cloud Contract khi đang chọn tích hợp

Trong cùng hệ sinh thái Spring, Spring Cloud Contract (SCC) là một lựa chọn khác. Dễ nhầm vì cả hai có thể dựng stub, chạy JUnit tests và phát hiện lỗi schema.

| Tiêu chí | Pact JVM + Pact Broker | Spring Cloud Contract |
|---|---|---|
| Nguồn hợp đồng thường gặp | Interaction sinh từ consumer tests | Contract DSL Groovy/YAML hoặc nguồn hợp đồng được cấu hình |
| Consumer test | Client dùng Pact mock server và sinh Pact JSON | Client dùng generated stub, thường qua Stub Runner |
| Provider verification | Verifier chạy Pact được publish trên provider test target | Verifier sinh provider tests từ contract DSL |
| Tích hợp Spring | JUnit 5 consumer/provider, adapter HTTP/MockMvc thích hợp | Plugin SCC, test base class, Stub Runner |
| Artifact | Pact JSON theo consumer/provider | Generated tests, stub mappings và stub JAR |
| Bằng chứng cặp version | Broker lưu Pact và provider verification results | Không mặc định có ma trận Pact Broker chỉ vì stub tests PASS |
| Release gate | `can-i-deploy` theo dữ liệu Broker | CI/artifact/release policy cần được thiết kế phù hợp |

Nếu nhóm cần **consumer-driven contracts với phiên bản consumer độc lập và ma trận compatibility trước deploy**, Pact + Broker thường là lựa chọn tự nhiên. Nếu nhóm muốn **DSL sinh provider tests và stub JAR** sâu trong Spring build, SCC có thể phù hợp. Không cần bắt buộc cả hai cho cùng endpoint; dùng song song thiếu nguồn chân lý có thể tạo các hợp đồng mâu thuẫn.

## 14. Kịch bản chọn sai tích hợp và hậu quả

### 14.1. Chỉ kiểm tra WebMvcTest nhưng triển khai lỗi do service layer

`catalog-api` có controller trả DTO từ `ProductService`. Test slice mock `ProductService` trả `price.currency = "VND"` và Pact pass. Nhưng production service đã đổi phép mapping, luôn trả `currency = null`. Slice không nhìn thấy lỗi vì đã mock đúng thành phần chứa bug.

**Cách khắc phục:** dùng HTTP provider verification với service thật và fixture trong test DB hoặc bổ sung integration test cho mapping. Không xóa provider Pact matcher cho `currency` chỉ để làm test xanh.

### 14.2. Consumer test gọi provider staging thay vì Pact mock

`CheckoutCatalogPactTest` có `@Pact` nhưng client tự đọc `catalog.base-url` từ cấu hình staging, không dùng `MockServer.getUrl()`. Test có thể fail do network hoặc vô tình pass vì staging trả dữ liệu đúng, trong khi Pact mock không nhận interaction kỳ vọng.

**Cách khắc phục:** bảo đảm test client sử dụng mock URL được cấp bởi Pact; các HTTP interceptors vẫn được cấu hình như mong muốn. Test phải thực hiện interaction thực với mock.

### 14.3. Provider test có @PactBroker nhưng không publish result

Verifier tải Pact và báo PASS, song CI không bật result publication hoặc dùng sai provider SHA. Broker không có đủ bằng chứng để `can-i-deploy` cho candidate provider version.

**Cách khắc phục:** tách test gate và evidence gate, bật publication có kiểm soát, kiểm tra đúng version, rồi mới hỏi compatibility. Đừng sửa business contract để khắc phục lỗi metadata.

### 14.4. Boot MVC app nhưng cấu hình reactive target sai

Dự án dùng Spring MVC, nhưng test setup dùng WebFlux slice hoặc tưởng rằng `WebTestClient` là Pact target mặc định. Kết quả có thể không khởi động target hợp lệ hoặc bỏ qua MVC-specific filters/serialization.

**Cách khắc phục:** chọn đường HTTP target phù hợp actual runtime; với MVC dùng `MockMvc` khi thật sự cần slice và adapter hỗ trợ, còn full HTTP target dùng `RANDOM_PORT` khi cần verify toàn request boundary.

### 14.5. JUnit 4/5 API bị trộn

Một tutorial dùng `@RunWith(PactRunner.class)` hoặc JUnit 4 rule, trong khi build hiện dùng Jupiter `@TestTemplate` và `PactConsumerTestExt`. Cố copy cả hai có thể dẫn tới không chạy test hoặc runner không được kích hoạt.

**Cách khắc phục:** chọn rõ JUnit platform; dùng đúng artifact/annotation của cùng integration và version đã được kiểm tra. Không tự cho rằng `@PactConsumerTest` là annotation có sẵn trong mọi phiên bản Pact JUnit 5: thiết lập thông dụng là `@ExtendWith(PactConsumerTestExt.class)`.

## 15. Bài tập lựa chọn theo tình huống

### Tình huống A — Spring Boot service sử dụng API ngân hàng

`payment-service` chỉ gọi HTTPS `GET /accounts/{id}` qua `WebClient` và dùng ba field trong response. Team không kiểm soát provider code. Nên:

1. Viết consumer Pact test sử dụng **WebClient thật** trỏ tới Pact mock URL.
2. Chỉ đưa vào Pact các request/response mà payment phụ thuộc.
3. Publish Pact với consumer version nếu provider và tổ chức đồng ý tham gia Pact verification/Broker.
4. Không cố tạo một Spring `@WebMvcTest` cho provider nằm ngoài quyền sở hữu.
5. Nếu provider không tham gia verification, nêu rõ đây mới là bằng chứng phía consumer; cần cơ chế tích hợp/thỏa thuận bổ sung để đảm bảo tương thích.

### Tình huống B — Spring MVC provider có repository và security filters

`orders-api` cung cấp `GET /orders/{id}`, dữ liệu phải được lọc theo tenant và quyền. Rủi ro nằm ở security filters và JPA query. Nên:

1. Dùng `@SpringBootTest(RANDOM_PORT)` với `HttpTestTarget`.
2. Seed dữ liệu cho các provider states, kiểm tra tenant/authorization theo contract.
3. Không mock hoàn toàn service/repository liên quan nếu mục tiêu là bảo vệ ranh giới bảo mật.
4. Publish verification result đúng provider version; dùng Broker release gate.
5. Giữ thêm security/integration tests cho các hành vi contract không mô tả đủ.

### Tình huống C — Spring MVC controller thuần để serialize DTO

`catalog-api` có một read-only controller với logic chủ yếu là mapping DTO, service layer đã được kiểm tra độc lập. CI phải phản hồi nhanh cho PR. Có thể:

1. Dùng `@WebMvcTest` với `MockMvcTestTarget` nếu Pact Spring integration version hỗ trợ.
2. Mock service một cách có chủ đích, tạo state phản ánh DTO expected.
3. Ghi rõ bài test kiểm chứng controller slice, không phải toàn provider.
4. Duy trì ít nhất một đường kiểm chứng HTTP/integration nếu release cần tin tưởng behavior đầy đủ.
5. Không publish result như bằng chứng toàn provider khi chính sách tổ chức yêu cầu full-stack coverage mà test chưa đạt.

### Tình huống D — WebFlux provider phát message Kafka

Một WebFlux service vừa cung cấp endpoint HTTP vừa publish event Kafka. Nên tách:

1. Pact HTTP interactions cho endpoint WebFlux, verify qua HTTP port thật.
2. Message contracts cho event payload và message provider verification phù hợp.
3. Dùng test Kafka/integration riêng cho delivery semantics, consumer groups và retry.
4. Tránh dùng `HttpTestTarget` để kiểm tra nội dung event như thể đó là HTTP response.

## 16. Checklist trước khi chọn và đưa vào CI

- [ ] Đã xác định service là consumer, provider hay cả hai.
- [ ] Đã xác định HTTP API, message/event hay cả hai loại giao tiếp.
- [ ] Đã chọn JUnit Jupiter hoặc JUnit 4 nhất quán với Pact integration.
- [ ] Pact JVM artifacts và Spring Boot/Spring Framework/Test versions tương thích nhau.
- [ ] Không vô tình kéo nhầm `javax`/`jakarta` hoặc các phiên bản thư viện xung đột.
- [ ] Với consumer, test sử dụng HTTP client thật và `MockServer.getUrl()`, không mock client bằng Mockito.
- [ ] Với consumer, Pact DSL chỉ bảo vệ những field/behavior consumer thực sự cần.
- [ ] Với provider HTTP, đã quyết định full HTTP server hay MVC slice theo mục tiêu verification.
- [ ] `HttpTestTarget` chỉ trỏ đến server thật đang lắng nghe; `MockMvcTestTarget` chỉ dùng với adapter hỗ trợ.
- [ ] Không coi `@WebFluxTest`/`WebTestClient` tự động là Pact provider target.
- [ ] Có provider state handlers đúng tên `given` và fixture cô lập, tái lập được.
- [ ] Test chứng minh đúng serialization, status, media type, errors và các filter cần thiết.
- [ ] Nếu full provider context quá nặng, các dependency ngoài được stub có kiểm soát và phạm vi mock được ghi rõ.
- [ ] JUnit suite thực sự chạy các interaction mong đợi; 0 tests/0 interactions không được coi là thành công.
- [ ] Consumer Pact được sinh, kiểm tra và publish đúng consumer version.
- [ ] Provider verifier chọn đúng Pact cần bảo vệ và publish result đúng provider version.
- [ ] Broker auth/token và version metadata được cấp an toàn trong CI.
- [ ] Trước deploy, `can-i-deploy` đánh giá theo môi trường đích với dữ liệu phiên bản đang hoạt động.
- [ ] Sau triển khai thành công, deployment record được cập nhật để Broker không dùng dữ liệu lỗi thời.
- [ ] Nếu dùng Spring Cloud Contract, đã phân biệt generated tests/stub artifacts với Pact JSON/verification records.

## Kết luận

**Chọn tích hợp Pact phù hợp với Spring Framework và Spring Boot** bắt đầu từ vai trò và ranh giới kiểm thử, không phải từ tên dependency. Ở phía **consumer**, dùng Pact JUnit 5 với **HTTP client thật gọi mock provider** để mô tả những tương tác consumer cần. Ở phía **provider**, lựa chọn **HTTP target trên Spring Boot runtime thật** khi cần bảo vệ giao diện gần với production, hoặc **MockMvc slice** khi phạm vi mong muốn chỉ là controller MVC và adapter tương thích đã có. Với WebFlux, HTTP server test thường là lựa chọn rõ ràng để Pact verifier kiểm chứng endpoint.

Spring Test chịu trách nhiệm dựng môi trường; Pact chịu trách nhiệm kiểm chứng tương tác; Pact Broker gắn bằng chứng với participant/version và hỗ trợ ra quyết định triển khai. Chọn đúng các lớp đó, cô lập fixture và không nhầm test PASS với việc Broker đã ghi nhận kết quả sẽ giúp nhóm Java/Spring phát hiện breaking change sớm mà không phải hy sinh tính chính xác của hợp đồng.

