# Chế độ chạy qua HTTP thật và giới hạn của chế độ mô phỏng

## Mục tiêu bài học

**Kiểm thử provider qua HTTP thật** và **kiểm thử provider bằng cơ chế mô phỏng lời gọi HTTP trong tiến trình** có thể cùng xác minh một contract, nhưng không tạo ra bằng chứng giống nhau. Chế độ mô phỏng thường phản hồi nhanh, dễ cô lập web layer; trong khi chế độ HTTP thật đưa request qua một server đang lắng nghe trên cổng mạng, vì vậy kiểm tra thêm việc khởi động server, HTTP client, bộ chuyển đổi dữ liệu và một phần hành vi runtime. Cả hai vẫn có thể bỏ sót lỗi nếu mock các lớp nghiệp vụ không đúng phạm vi hoặc dùng dữ liệu test thiếu đại diện.

Đây là bài trong chương **Sinh kiểm thử provider**, thuộc module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`: thực hành tự động hóa kiểm thử hợp đồng trong Java/Spring với Pact, Pact Broker và Spring Cloud Contract; từ tương tác consumer đến xác minh provider, sinh stub, cô lập dữ liệu và đưa kết quả vào CI/CD.

Sau bài này, bạn có thể:

- Giải thích **HTTP thật** nghĩa là gì trong một bài provider contract test, khác thế nào với MockMvc và mock server.
- Phân biệt **mô phỏng HTTP transport** với **mock service/repository**: đây là hai quyết định độc lập.
- Cấu hình minh họa Spring Cloud Contract-generated tests theo hướng MockMvc và EXPLICIT HTTP.
- Tổ chức base test class Spring Boot phù hợp với cả hai chế độ.
- Chọn `HttpTestTarget` hoặc `MockMvcTestTarget` khi dùng Pact JVM provider verification.
- Nhận ra lớp lỗi nào bị MockMvc bỏ qua, lớp lỗi nào vẫn được kiểm tra trong MockMvc.
- Thiết kế provider state, database test, thời gian chờ, cổng động và cleanup để test ổn định.
- Xây dựng chiến lược chạy nhanh ở pull request nhưng vẫn có bằng chứng HTTP thật trước khi phát hành.
- Chẩn đoán trường hợp contract tests PASS mà client vẫn lỗi ở môi trường triển khai.

## 1. Provider contract test đang chứng minh điều gì?

Giả sử hệ thống có hai ứng dụng Java/Spring:

- **Checkout** là consumer, gọi API của **Pricing**.
- **Pricing** là provider Spring Boot, phục vụ endpoint `GET /api/v1/prices/{sku}`.

Một tương tác mà Checkout cần:

~~~http
GET /api/v1/prices/sku-42 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "available": true
}
~~~

Contract xác định hình dạng và ý nghĩa hành vi ở ranh giới tích hợp: đường dẫn, method, status, headers và các field consumer phụ thuộc. **Provider verification** cần chạy một implementation của Pricing và kiểm tra implementation có đáp ứng contract đó hay không.

Không nên coi hai điều sau là tương đương:

1. Test trả về JSON mẫu giống contract.
2. Provider thật, qua đúng ranh giới HTTP cần kiểm tra, tạo được response đó từ dữ liệu và logic thực.

Điều thứ nhất là bằng chứng có thể đạt được bằng một stub. Điều thứ hai đòi hỏi chọn phạm vi ứng dụng, cơ chế gọi HTTP và dữ liệu test phù hợp.

## 2. Ba trục quyết định phạm vi kiểm thử

Trước khi chọn “mock hay HTTP thật”, cần tách ba trục.

| Trục | Lựa chọn thường gặp | Câu hỏi |
| --- | --- | --- |
| **Transport** | MockMvc/in-process hoặc HTTP socket thật | Request có đi qua một HTTP server đang lắng nghe không? |
| **Application scope** | Controller slice hoặc full Spring context | Những bean, filter, converter, service nào thực sự được nạp? |
| **Dependencies/data** | Mock/stub hoặc database/downstream test instance | Logic phía sau endpoint có chạy trên dữ liệu đại diện không? |

Các tổ hợp đều có thể xảy ra:

- **MockMvc + full context + database test:** không mở cổng HTTP thật nhưng service/repository có thể chạy thật.
- **MockMvc + `@WebMvcTest` + mocked service:** nhanh, chỉ xác minh chủ yếu web slice và behavior của mock.
- **HTTP thật + `@SpringBootTest(RANDOM_PORT)` + mocked service:** có server thật nhưng nghiệp vụ có thể vẫn bị mock.
- **HTTP thật + full context + database test:** đi qua server và phần lớn xử lý nội bộ của provider, nhưng downstream bên ngoài vẫn có thể dùng stub.

**Mấu chốt:** “HTTP thật” không tự bảo đảm bạn đang kiểm tra toàn bộ logic nghiệp vụ; “MockMvc” không đồng nghĩa mọi bean đều là mock.

### Sơ đồ hai chế độ

~~~mermaid
flowchart LR
  A["Contract expectation"] --> B{"Provider test mode"}
  B --> C["MockMvc / in-process"]
  B --> D["HTTP client / socket"]
  C --> E["Spring web layer"]
  D --> F["Embedded HTTP server"]
  F --> E
  E --> G["Controller/filter/serialization"]
  G --> H["Service"]
  H --> I["Repository / downstream"]
  J["Test scope và mock policy"] -. "Quyết định bean nào thật" .-> H
~~~

Sơ đồ cho thấy transport khác nhau, nhưng cả hai có thể đi tiếp tới cùng web layer và service; mức độ thật/giả của dependency phụ thuộc test configuration.

## 3. Chế độ mô phỏng HTTP với MockMvc

**Spring MockMvc** thực thi request qua Spring MVC testing infrastructure trong cùng tiến trình mà không mở cổng TCP để một HTTP client bên ngoài truy cập. Nó có thể gọi controller, request mappings, argument resolvers, message converters, validation, exception handlers và filter chain *nếu được đưa vào test setup*.

Ví dụ một test controller:

~~~java
@WebMvcTest(PriceController.class)
@AutoConfigureMockMvc
class PriceControllerWebTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    PriceService priceService;

    @Test
    void returnsPrice() throws Exception {
        given(priceService.priceFor("sku-42"))
            .willReturn(
                new PriceResponse(
                    "sku-42", 199000L, "VND", true
                )
            );

        mockMvc.perform(
                get("/api/v1/prices/sku-42")
                    .accept(MediaType.APPLICATION_JSON)
            )
            .andExpect(status().isOk())
            .andExpect(
                jsonPath("$.priceMinor").value(199000)
            )
            .andExpect(
                jsonPath("$.currency").value("VND")
            );
    }
}
~~~

Đây là ví dụ minh họa Spring MVC/JUnit và Mockito support; `@MockitoBean` thuộc các phiên bản Spring Framework hiện đại, còn dự án cũ có thể dùng API thay thế tương ứng. Imports và các lớp domain cần được cung cấp trong dự án thật.

Ưu điểm:

- Không khởi động server socket, thường nhanh và ít phụ thuộc port.
- Tập trung kiểm tra URL mapping, HTTP status, response fields và validation.
- Có thể tích hợp tốt với generated tests của Spring Cloud Contract.
- Dễ mô phỏng kết quả dependency khi cần kiểm tra các nhánh lỗi controller.

Giới hạn cần hiểu rõ:

- Không thực thi giao tiếp TCP/HTTP với server đang lắng nghe.
- Không tự kiểm tra server connector, network listener hoặc cấu hình container thực.
- `@WebMvcTest` thường không nạp toàn bộ service, repository, cache hoặc security integration như production nếu test không đưa vào.
- Mock service có thể trả DTO đúng dù service thật tính toán hoặc map dữ liệu sai.
- Filter/security/exception handler chỉ được kiểm tra trong phạm vi đã thực sự đăng ký; không thể suy từ chữ MockMvc rằng chúng mặc nhiên bị bỏ qua hoặc mặc nhiên được nạp đầy đủ.

### 3.1. MockMvc có phải “mock server” không?

Không hoàn toàn. MockMvc mô phỏng việc đi vào tầng Spring MVC. Một **stub/mock server** như WireMock hoặc Pact mock server là một HTTP endpoint giả dành cho phía consumer hoặc downstream dependency.

Ba khái niệm khác nhau:

| Công cụ | Hành động | Ranh giới thông thường |
| --- | --- | --- |
| MockMvc | Gọi web layer Spring MVC trong tiến trình | Test provider/controller |
| Pact mock server | Đóng vai provider theo Pact trong consumer test | Test consumer client |
| WireMock/MockWebServer | Đóng vai HTTP dependency với response định sẵn | Test adapter hoặc cô lập downstream |
| Embedded HTTP server | Nhận request socket HTTP vào ứng dụng thật | Provider integration/contract test |

Một provider verification không có giá trị nếu bạn thay thế *chính Pricing provider* bằng mock server rồi chỉ xác minh mock trả response được lập trình sẵn. Mock server có ích khi thay thế **dependency nằm phía sau Pricing**, không phải ranh giới được giao xác minh.

## 4. Chế độ chạy qua HTTP thật là gì?

Trong phạm vi bài này, **HTTP thật** nghĩa là test tạo HTTP request tới một tiến trình/server ứng dụng đang mở cổng (thường là embedded Tomcat/Jetty/Undertow đối với Spring MVC hoặc Reactor Netty với WebFlux). Request đi qua HTTP client, địa chỉ host/port, server connector, rồi mới tới Spring application.

Ví dụ chạy Pricing trên cổng động:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PriceHttpIT {

    @LocalServerPort
    int port;

    @Test
    void exposesPriceThroughRealHttp() {
        RestAssured
            .given()
            .port(port)
            .accept(ContentType.JSON)
            .when()
            .get("/api/v1/prices/sku-42")
            .then()
            .statusCode(200)
            .body("sku", equalTo("sku-42"))
            .body("priceMinor", equalTo(199000));
    }
}
~~~

Đây là khung minh họa. Provider state/fixture phải tạo SKU `sku-42` trước khi gọi API; RestAssured, JUnit, Spring Boot Test và datasource test cần được khai báo đúng.

Lợi ích bổ sung so với MockMvc thuần:

- Có embedded server thật nhận kết nối.
- Có HTTP client gửi request và nhận response được serialize qua network stack.
- Thường bộc lộ lỗi port, server startup, content negotiation, headers và runtime filter/connector configuration.
- Có thể kiểm tra redirects, cookies, response headers, status codes và behavior qua client thật.
- Phù hợp với Pact `HttpTestTarget`, Spring Cloud Contract EXPLICIT HTTP và integration tests.

Tuy nhiên **HTTP thật tới localhost không phải end-to-end production**:

- Không tự đi qua API gateway, ingress, load balancer, service mesh hoặc TLS termination ngoài ứng dụng.
- Không tự kiểm tra DNS, network policy, proxy headers hoặc WAF production.
- Không tự xác minh identity provider bên ngoài nếu nó được fake.
- Không tự chứng minh dữ liệu production hay distributed transactions vận hành đúng.
- Vẫn có thể chạy trên profile test, datasource test, mocks và stubs.

Một câu chính xác hơn là: **HTTP thật kiểm tra thêm boundary server/transport trong cấu hình test đã chạy**, chứ không chứng minh toàn hệ thống production.

## 5. So sánh MockMvc và HTTP thật theo hành vi

| Tiêu chí | MockMvc/in-process | HTTP thật với embedded server |
| --- | --- | --- |
| TCP socket | Không | Có |
| Embedded server startup | Không bắt buộc | Có |
| HTTP client thực | Không phải client mạng thông thường | Có |
| Controller mappings | Có, theo loaded context | Có |
| Jackson/message converters | Có nếu cấu hình và dùng thực | Có trên response HTTP |
| Servlet filters | Có nếu filter chain được cấu hình | Có theo server runtime configuration |
| Spring Security | Có thể có; phụ thuộc setup | Có theo application context và filters |
| Server connector-specific behavior | Không | Có thể kiểm tra một phần |
| Gateway/ingress ngoài ứng dụng | Không | Không, trừ khi request thật đi qua chúng |
| Service/repository thật | Phụ thuộc loaded context | Phụ thuộc loaded context |
| Test data isolation | Phải thiết kế | Phải thiết kế; chú ý khác thread/transaction |
| Chi phí chạy | Thường thấp hơn | Thường cao hơn |
| Phù hợp | Fast feedback, web contract slice | Higher-fidelity provider boundary verification |

Không được dùng bảng này để kết luận “MockMvc không bao giờ kiểm tra security”. Nếu test nạp security filter và dùng request tương ứng, MockMvc có thể phát hiện nhiều lỗi authentication/authorization ở web layer. Ngược lại, HTTP thật với profile bypass security không chứng minh security production.

## 6. Spring Cloud Contract: sinh provider tests bằng hai chế độ

**Spring Cloud Contract (SCC)** cho phép mô tả contract source rồi sinh provider-side tests và stubs. Chế độ thực thi HTTP của generated tests thường được chọn bằng cấu hình plugin/test mode, tùy release train và phiên bản đang dùng.

Một contract Groovy minh họa cho Pricing:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description("Pricing returns active VND price")

    request {
        method GET()
        urlPath("/api/v1/prices/sku-42")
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
            sku: "sku-42",
            priceMinor: 199000,
            currency: "VND",
            available: true
        )
    }
}
~~~

Contract source này mô tả hành vi. **Cùng một contract** có thể dẫn tới các dạng generated provider tests khác nhau tùy test mode. Điều cần xác minh là generated test thực tế dùng MockMvc hay gửi HTTP tới server; không suy từ tên file Groovy/YAML.

### 6.1. MockMvc mode trong SCC

Ở chế độ MockMvc, generated test dùng API hỗ trợ MockMvc/RestAssuredMockMvc (tùy release) để gửi request vào Spring MVC trong tiến trình. Base class có thể chuẩn bị môi trường như sau:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class BasePriceContractTest {

    @Autowired
    MockMvc mockMvc;

    @BeforeEach
    void configureMockMvc() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
~~~

Generated tests cần kế thừa base class hoặc dùng cơ chế configuration mà generator yêu cầu. Cấu hình chính xác của base class, imports và naming tùy SCC version/plugin configuration.

Nếu base class chỉ nạp controller và mock service, generated test kiểm tra được response của controller với fake service. Nó không chứng minh logic `PriceService` hoặc repository.

Nếu base class nạp full context và dùng database test, MockMvc vẫn có thể kiểm tra service/repository thật mà không cần HTTP socket.

### 6.2. EXPLICIT mode: gọi HTTP tới server

Ở những phiên bản SCC hỗ trợ chế độ **EXPLICIT**, generated tests được tổ chức để gửi request HTTP thật (thường qua REST Assured). Một base class có thể chuẩn bị server và cổng:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
public abstract class BasePriceHttpContractTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureHttpClient() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }
}
~~~

Generated tests phải được cấu hình để dùng base class này và khởi động ứng dụng trước khi gửi request. Nếu suite chạy song song, việc sửa trạng thái tĩnh của `RestAssured.port` có thể gây race giữa tests dùng cổng khác nhau; cân nhắc test isolation hoặc request specification riêng.

Một cấu hình Maven plugin **minh họa** cách yêu cầu EXPLICIT mode:

~~~xml
<plugin>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-contract-maven-plugin</artifactId>
  <version>PROJECT_SCC_VERSION</version>
  <extensions>true</extensions>
  <configuration>
    <testMode>EXPLICIT</testMode>
    <baseClassForTests>
      com.example.pricing.contract.BasePriceHttpContractTest
    </baseClassForTests>
  </configuration>
</plugin>
~~~

`PROJECT_SCC_VERSION` chỉ là placeholder, không phải version có thể chạy. Tên option và mode khả dụng phải được xác nhận theo SCC plugin version của dự án, cùng dependency management/test framework được dùng. Không tự thay plugin version và xem đây là cấu hình production hoàn chỉnh.

### 6.3. Chế độ cho reactive Spring WebFlux

Với WebFlux, cần dùng test client và test mode phù hợp. `MockMvc` là hạ tầng test Spring MVC/Servlet, không phải lựa chọn mặc định để xác minh reactive routing.

**WebTestClient có hai cách dùng khác nhau**:

- Bind vào controller/application context: thử trong tiến trình, không nhất thiết qua socket thật.
- Bind vào running server qua URL/port: gửi HTTP thật.

Vì vậy, chỉ nhìn thấy `WebTestClient` trong test không đủ để khẳng định đã thử HTTP thật. Phải xem test client đang bind tới đâu và Spring test environment có mở cổng hay không.

### 6.4. Generated test không tự chứng minh nó đã được chạy

Có contract source hợp lệ và plugin sinh Java test chưa đủ. Cần chắc chắn:

1. Generator phát hiện file contract.
2. Generated source được thêm vào test source set.
3. Maven Surefire/Failsafe/JUnit nhận diện class test.
4. Test thực sự chạy.
5. Test fail khi provider trả sai status/body.
6. CI fail khi không sinh test nào trong job yêu cầu contract verification.

Không chỉ kiểm tra file output tồn tại rồi coi provider đã được xác minh.

## 7. Pact JVM: thay đổi verification target, không thay đổi Pact

Pact tập trung vào việc provider đáp ứng consumer expectations đã ghi trong Pact. Pact JVM provider verification có thể dùng target phù hợp với cấu hình của provider test.

### 7.1. Pact với HTTP target thật

Ví dụ JUnit 5 provider verification cho Pricing:

~~~java
@Provider("pricing-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderPactIT {

    @LocalServerPort
    int port;

    @Autowired
    PriceRepository repository;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("sku-42 has an active VND price")
    void seedPrice() {
        repository.deleteBySku("sku-42");
        repository.save(
            new PriceEntity("sku-42", 199000L, "VND", true)
        );
    }
}
~~~

Đây là khung code minh họa, không phải class có đủ imports/constructors/migrations. Cần provider state cleanup và datasource test phù hợp. `@PactBroker` yêu cầu Broker configuration/credentials và selector policy của dự án.

`HttpTestTarget` gửi HTTP request đến server trên `localhost:port`. Pact verifier so sánh response thật nhận được với contract. Header, status và body được quan sát qua HTTP target đó.

### 7.2. Pact với MockMvc target

Với Spring MVC, Pact JVM cũng có cơ chế verification thông qua MockMvc khi dùng module/adapter hỗ trợ:

~~~java
@Provider("pricing-service")
@SpringBootTest
@AutoConfigureMockMvc
class PricingProviderMockMvcPactTest {

    @Autowired
    MockMvc mockMvc;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new MockMvcTestTarget(mockMvc));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Đây là phần khung minh họa. Bộ dependency, constructor và cách đăng ký target cần tương ứng với Pact JVM provider MockMvc integration của phiên bản đang dùng. Khi dùng Pact Broker, bổ sung nguồn Pact/selector và provider states cần thiết.

Kết quả verification ở cả hai cách vẫn kiểm tra cùng những yêu cầu consumer mô tả. **Điểm khác nhau là đường thực thi của request**, không phải tự động mở rộng phạm vi contract.

### 7.3. HTTP thật qua Pact cũng không tự kiểm tra downstream thật

Nếu Pricing được cấu hình `@MockitoBean CarrierClient` hoặc trỏ downstream tới WireMock, `HttpTestTarget` vẫn là HTTP thật vào Pricing nhưng Carrier dependency là fake. Điều này có thể phù hợp: hợp đồng cần xác minh Pricing, không nhất thiết kiểm tra Carrier cùng lúc.

Ngược lại, nếu mock `PricingService` để luôn trả đúng DTO, provider verification chỉ chứng minh controller mapping/serialization và bỏ qua logic Pricing quan trọng. Mức độ chấp nhận phụ thuộc loại bằng chứng đang cần.

## 8. Một false positive điển hình: mô phỏng pass, production lỗi

Giả sử Pricing API cần trả `priceMinor` tính từ giá lưu trong database. Domain lưu giá ở đơn vị chính dưới dạng decimal:

~~~java
BigDecimal priceMajor = new BigDecimal("1990.00");
~~~

Theo API, `priceMinor` biểu thị đơn vị nhỏ nhất của tiền, với currency và quy ước scale được định nghĩa rõ.

Controller gọi service:

~~~java
@GetMapping("/api/v1/prices/{sku}")
PriceResponse getPrice(@PathVariable String sku) {
    return priceService.getPrice(sku);
}
~~~

Trong test slice:

~~~java
given(priceService.getPrice("sku-42"))
    .willReturn(
        new PriceResponse(
            "sku-42", 199000L, "VND", true
        )
    );
~~~

MockMvc trả đúng JSON và test PASS. Nhưng service thật có thể chứa bug:

~~~java
long wrongMinor = priceMajor.longValue();
~~~

Với ví dụ này, service có thể trả 1990 thay vì 199000. Vì mock service bỏ qua logic chuyển đơn vị, test slice không phát hiện.

Một verification dùng **service thật + database fixture đại diện** có thể phát hiện sai lệch. Không nhất thiết phải dùng HTTP thật nếu MockMvc full context đã thực thi service và mapper; điều cần giải quyết là **application/data scope**. Tuy nhiên khi muốn xác minh cả web server boundary, kết hợp full context + HTTP thật sẽ cung cấp bằng chứng rộng hơn.

### 8.1. Kịch bản hỏng do transport

Một nhóm lỗi khác chỉ xuất hiện khi có HTTP server thật, chẳng hạn:

- Server port/configuration không khởi động như dự kiến.
- Embedded connector áp dụng header/body size limit khác MockMvc.
- HTTP response bị thay đổi bởi server/container configuration.
- Cookie, redirect hoặc request encoding đi qua transport khác với test in-process.
- Content length, transfer encoding hoặc compression gặp lỗi trong integration thực.

Ở đây HTTP thật có lợi hơn MockMvc, với điều kiện test server cấu hình đủ gần môi trường mục tiêu.

## 9. Những hành vi MockMvc có thể kiểm tra tốt

Tránh phủ định quá mức năng lực của MockMvc. Khi test setup đầy đủ, MockMvc có thể kiểm tra:

- Request mapping theo method/path/query.
- Header input và content negotiation.
- JSON serialization/deserialization qua configured message converter.
- Bean Validation và xử lý 400.
- Exception handler và error body.
- Servlet filter chain nếu được đăng ký trong test.
- Spring Security behavior khi security config/filter được nạp.
- Response status, headers, cookies và body ở mức Spring MVC abstraction.
- Controller logic và service/repository thật khi chúng được nạp vào test context.

Ví dụ một negative case:

~~~java
mockMvc.perform(
        get("/api/v1/prices/invalid id")
            .accept(MediaType.APPLICATION_JSON)
    )
    .andExpect(status().isBadRequest())
    .andExpect(
        jsonPath("$.code").value("INVALID_SKU")
    );
~~~

Nếu request chứa khoảng trắng trong path, test có thể bị ảnh hưởng bởi URI encoding trước khi tới validation handler; cần chọn cách dựng request hợp lệ cho case cụ thể. Ý chính là các nhánh validation/error mapping của web layer có thể được kiểm tra mà không cần mở socket.

## 10. Những gì HTTP thật vẫn chưa bảo đảm

HTTP thật qua embedded server giải quyết một số khoảng trống nhưng không phải chứng nhận toàn hệ thống:

| Hạng mục | HTTP tới localhost có đủ không? | Cần bổ sung gì khi quan trọng? |
| --- | --- | --- |
| Controller + serializer | Thường có nếu context thật | Assert response theo contract |
| Server startup và port | Có | Kiểm soát profile và cổng động |
| Container-specific limits | Có thể, tùy config | Test config tương đồng runtime |
| Database migrations | Chỉ khi chạy migration và DB đúng loại | Integration test với DB thích hợp |
| API gateway/ingress | Không nếu bypass gateway | Test qua gateway/cấu hình deployed |
| TLS termination | Không nếu localhost HTTP | Test deployed TLS/edge boundary |
| Load balancer/DNS | Không | Smoke/integration trên môi trường phù hợp |
| Service mesh authorization | Không | Environment-level tests |
| Real downstream behavior | Không nếu dùng stub | Contract riêng + selected E2E |
| Security configuration production | Không nếu profile test bypass | Security tests/profile parity |
| Distributed consistency | Không | Targeted E2E/chaos tests |
| SLA/throughput | Không chỉ bằng contract test | Load/performance tests |

Không đặt kỳ vọng rằng một provider verification 200 OK chứng minh toàn bộ user journey, đặc biệt với API gateway, authentication, message brokers hoặc transaction phân tán.

## 11. Thiết kế provider test database và state

Một contract scenario thường có điều kiện:

~~~text
Provider state:
  "sku-42 has an active VND price"

Expected:
  GET /api/v1/prices/sku-42
  -> 200 + priceMinor/currency/available
~~~

Provider state nên tạo đủ dữ liệu để implementation thật tạo response. Ví dụ:

~~~java
@State("sku-42 has an active VND price")
void setUpPrice() {
    repository.deleteBySku("sku-42");
    repository.save(
        new PriceEntity(
            "sku-42", 199000L, "VND", true
        )
    );
}
~~~

Đây là cách minh họa; entity construction và repository API phụ thuộc dự án. Tên state phải khớp với contract tương ứng.

### 11.1. Cô lập dữ liệu giữa các interactions

Các provider interactions không nên phụ thuộc thứ tự chạy. Mỗi state cần:

1. Setup đủ dữ liệu cho tương tác của chính nó.
2. Có khả năng chạy lại mà không tích lũy bản ghi.
3. Không xóa dữ liệu ngoài phạm vi fixture.
4. Cleanup dữ liệu sau verification nếu framework/lifecycle yêu cầu.
5. Cô lập giữa CI workers nếu chạy song song.
6. Reset cache và fake downstream khi chúng ảnh hưởng response.

Nếu state A seed SKU rồi state B kỳ vọng SKU không tồn tại, state B phải tự bảo đảm điều kiện “không tồn tại”, không dựa vào cleanup ngẫu nhiên của A.

### 11.2. Cảnh báo quan trọng: transaction và HTTP server thread

Với `@SpringBootTest(RANDOM_PORT)`, test method và request handler trên embedded server thường chạy ở **khác thread, khác transaction**. Nếu bạn chỉ dùng `@Transactional` trên test method rồi hy vọng toàn bộ database writes trong HTTP request tự rollback cùng test transaction, giả định đó có thể sai.

Các hệ quả:

- Provider state seed dữ liệu trong transaction chưa commit có thể không nhìn thấy từ request server.
- Dữ liệu được server ghi trong transaction riêng có thể không rollback khi test kết thúc.
- Test trước để lại dữ liệu khiến test sau pass/fail không ổn định.

Giải pháp là thiết kế setup/cleanup có commit, transaction boundary rõ, dùng database riêng/isolated schema hoặc reset cụ thể. Với MockMvc chạy cùng thread, hành vi transaction có thể khác, nhưng vẫn cần hiểu propagation và test lifecycle thực tế.

### 11.3. Dùng database test gần production khi cần

Nếu mục tiêu chỉ kiểm tra JSON shape và controller response, một service mock có thể đủ cho test nhanh. Nếu mục tiêu bao gồm mapping SQL, type conversion hoặc migrations, dùng repository/database integration tests hoặc provider test với database thích hợp, chẳng hạn Testcontainers PostgreSQL khi production dùng PostgreSQL.

Không thay cả database bằng mock khi sự cố cần phát hiện nằm ở query, mapping, constraints hoặc transaction.

## 12. Hành vi HTTP cần test riêng khi thay đổi cấu hình

Dưới đây là các trường hợp thực tế dễ bỏ sót nếu chỉ chạy in-process hoặc chỉ kiểm tra happy path.

### 12.1. Content negotiation và charset

Provider phải thống nhất body JSON với content type:

~~~http
Content-Type: application/json
~~~

Một số client kiểm tra chặt media type, encoding hoặc không chấp nhận HTML error body. Hãy test response thực có đúng header và JSON structure mà consumer cần.

Đừng so sánh response string nguyên văn chỉ vì thứ tự JSON keys có thể thay đổi không có ý nghĩa với consumer.

### 12.2. Headers và cookies

Nếu consumer phụ thuộc `Cache-Control`, `ETag`, `Location` hoặc `Set-Cookie`, đưa các kỳ vọng phù hợp vào contract. Với cookie cần quan tâm attributes như `SameSite`, `HttpOnly`, `Secure` và path/domain; một phần được web framework set, một phần có thể bị reverse proxy thay đổi.

MockMvc có thể quan sát header/cookie mà Spring MVC tạo, nhưng không chứng minh proxy production giữ nguyên chúng.

### 12.3. Redirect và status code

Một redirect 301/302/307/308 có thể đổi cách client xử lý method hoặc body. Provider contract cần quy định status mà consumer thật sự dựa vào. Chế độ HTTP thật có thể kiểm tra `Location` và behavior HTTP client; cần vô hiệu hóa auto-follow redirect khi test muốn assert response redirect gốc.

### 12.4. Authentication và filters

Nếu test dùng profile làm bypass security, HTTP thật vẫn có thể PASS dù production yêu cầu token. Tương tự MockMvc với security filters bị loại không bảo vệ đường auth.

Một bộ test hữu ích bao gồm:

- Không có credential → status theo policy (thường 401).
- Credential hợp lệ → response thành công.
- Credential không có quyền → 403 khi đó là contract.
- Header identity giả từ client không được tin cậy.
- Error response không làm rò secret hoặc stack trace.

Không đưa bearer token production vào Pact file hoặc contract source.

### 12.5. CORS, forwarded headers và gateway

CORS là policy trình duyệt liên quan đến preflight/response headers. Một HTTP test tới localhost có thể kiểm tra những header ứng dụng phát ra nếu gửi đúng `Origin` và preflight request, nhưng không chứng minh ingress/gateway sửa header trong production.

Nếu ứng dụng thực tế nằm sau gateway, cần có test riêng tại boundary gateway hoặc deployed environment. Không kết luận route/public API đúng chỉ từ direct call tới backend port.

## 13. Chọn mode theo rủi ro thay vì mặc định dùng “thật nhất”

Một ma trận chọn chiến lược:

| Mục đích chính | Mode đề xuất | Bằng chứng |
| --- | --- | --- |
| Xác minh controller mapping/validation nhanh | MockMvc web slice | Contract/web-layer behavior với dependencies mô phỏng |
| Xác minh service thật nhưng tránh socket | MockMvc full Spring context | Spring MVC + application logic thật theo cấu hình test |
| Xác minh embedded server và HTTP serialization | Real HTTP + RANDOM_PORT | Network boundary vào provider |
| Xác minh provider với consumer Pact | Pact verifier + target theo nhu cầu | Pact-compatible behavior của provider |
| Xác minh Spring Cloud Contract generated tests | SCC mode phù hợp + base test | Provider thực thi contract source |
| Xác minh DB mapping/migrations | Integration test với DB thật kiểu tương ứng | Persistence behavior |
| Xác minh gateway/TLS/load balancer | Deployed environment/API gateway tests | Infrastructure boundary |
| Xác minh business invariants | Unit/domain/integration tests | Tính toán và quy tắc nghiệp vụ |

Điểm đánh đổi:

- MockMvc thường nhanh, ổn định, dễ chỉ ra lỗi ở controller.
- Real HTTP tốn thời gian startup và test infrastructure, nhưng quan sát thêm server boundary.
- Running full context + test DB có thể đắt hơn việc đổi transport từ MockMvc sang HTTP.
- Chạy E2E cho mọi Pact interaction thường tăng coupling và làm khó xác định nguyên nhân lỗi.

Vì vậy, một hệ thống trưởng thành có thể dùng **cả hai mode** ở hai cấp bảo vệ khác nhau thay vì tìm một mode thay thế tất cả.

## 14. Lựa chọn ở CI/CD: chạy nhanh nhưng giữ release gate

Một pipeline minh họa:

~~~mermaid
flowchart TD
  A["Provider pull request"] --> B["Unit tests + MockMvc quick checks"]
  B --> C["Generated contract tests"]
  C --> D["Real HTTP provider verification"]
  D --> E["Publish result with provider version"]
  E --> F["can-i-deploy for target environment"]
  F --> G{"Compatible?"}
  G -- "Không" --> H["Chặn triển khai và điều tra"]
  G -- "Có" --> I["Deploy đúng artifact/version"]
  I --> J["Readiness / smoke checks"]
  J --> K["Record deployment sau thành công"]
~~~

### 14.1. Surefire và Failsafe

Một cách tổ chức thường gặp trong Maven:

- Unit tests và một số generated MockMvc tests chạy trong `test` qua Surefire.
- Provider integration tests cần embedded server và database có thể đặt trong class `*IT` và chạy qua Failsafe ở `integration-test` và `verify`.
- Lệnh `mvn test` không chạy các tests Failsafe gắn ở phases sau.
- Lệnh `mvn verify` đi qua integration-test và verify theo cấu hình Maven.

Generated SCC tests có thể đang được bind vào Surefire ở `test` dù chúng dùng HTTP thật. **Mode transport không tự quyết định lifecycle phase**; plugin executions và class naming quyết định test chạy khi nào.

Một vài lệnh minh họa:

~~~bash
# Kiểm tra nhanh
mvn test

# Chạy qua verify cho integration tests nếu Failsafe đã cấu hình
mvn verify

# Chọn một Failsafe test khi debug
mvn -Dit.test=PricingProviderPactIT verify
~~~

Các lệnh trong bài chỉ là ví dụ để người học áp dụng trong dự án. Chúng không cần được chạy trong quá trình biên soạn tài liệu.

### 14.2. Gắn kết quả với Pact Broker đúng phiên bản

Với Pact:

- Consumer publish Pact với consumer version bất biến.
- Provider verification dùng selector policy để kiểm tra các consumer versions liên quan, gồm versions còn deployed/released.
- Kết quả verification phải được publish gắn với provider version thực sự được test.
- `can-i-deploy` được gọi cho target environment trước rollout theo policy.
- `record-deployment` chỉ được ghi sau khi application deployment thành công.

Một provider test chạy HTTP thật nhưng chỉ xác minh Pact của consumer branch mới nhất vẫn có thể bỏ sót consumer version cũ đang chạy. **Phạm vi Pact selection độc lập với test mode.**

### 14.3. Khi nào bắt buộc real HTTP?

Có thể đặt quy tắc ví dụ:

1. Mỗi provider PR chạy unit tests và generated/provider contract tests.
2. Với thay đổi controller, converters, filters, server configuration hoặc security, PR phải chạy real HTTP provider tests.
3. Trước release, chạy real HTTP verification với full required Pact selector set.
4. Test deployed gateway/TLS chỉ chạy có chọn lọc tại environment thích hợp.
5. Không cho phép release chỉ vì một nhóm MockMvc tests xanh nếu policy yêu cầu real HTTP.

Quy tắc cụ thể cần dựa vào rủi ro và thời gian chạy thực tế. Không có một chuẩn bắt buộc mọi dự án phải dùng EXPLICIT mode cho tất cả interactions.

## 15. Cách xác nhận test thực sự đang chạy qua HTTP

Đôi khi team đặt tên class là `PriceHttpIT` nhưng test vẫn dùng MockMvc và không mở cổng. Cần xác minh:

| Dấu hiệu | Ý nghĩa |
| --- | --- |
| `RANDOM_PORT` / web server address | Ứng dụng được yêu cầu mở server |
| `HttpTestTarget` | Pact verifier dùng HTTP client tới host/port |
| REST Assured gọi `localhost:port` | HTTP client gửi request tới socket |
| `MockMvcTestTarget` hoặc `RestAssuredMockMvc` | Request đi qua MockMvc, không cần socket |
| `WebTestClient.bindToServer` | WebTestClient gọi server qua HTTP |
| `WebTestClient.bindToApplicationContext` | WebTestClient thử trong tiến trình |
| Generated test source | Bằng chứng trực tiếp về API gọi request |
| Actual test report | Bằng chứng test được thực thi, không chỉ được sinh |

Không cần phỏng đoán từ tên mode. Hãy hiểu generated source và test runner của toolchain đã được chọn. Nếu cần kiểm tra port, test runtime có thể ghi nhận local port và target base URL trong report/log kỹ thuật, không nên để lộ secret.

## 16. Chẩn đoán các trường hợp PASS giả và lỗi không ổn định

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| MockMvc PASS, real HTTP không khởi động | Embedded server config/port/profile lỗi | Kiểm tra server startup và RANDOM_PORT |
| MockMvc PASS, HTTP trả status khác | Filter, content negotiation hoặc runtime config khác | So sánh loaded context, filters và headers |
| Cả hai PASS nhưng production tính giá sai | Service nghiệp vụ bị mock | Chạy service thật với test data đại diện |
| Generated test được tạo nhưng không chạy | Surefire/Failsafe không nhận class | Kiểm tra plugin executions và reports |
| Provider verification PASS với mock target nhưng production fail | Test chỉ nạp MVC slice hoặc stub sai mức | Mở rộng app/data scope, thêm real HTTP test |
| HTTP thật PASS nhưng gateway public API sai | Test bypass gateway/ingress | Test public gateway boundary |
| HTTP test pass local nhưng fail CI vì port | Hardcode port hoặc conflict giữa jobs | RANDOM_PORT và dynamic base URL |
| Test lúc PASS lúc FAIL do dữ liệu | State không idempotent hoặc fixture không cleanup | Reset data/caches theo test ownership |
| HTTP server không thấy fixture | Test setup chưa commit, khác transaction/thread | Rà soát transaction boundary và datasource |
| Một số interactions fail do timing | Clock hiện tại, timeout hoặc race | Clock cố định, deterministic fixtures |
| Response JSON khác dù body object đúng | Converter/serialization config khác | Kiểm tra actual HTTP body và media type |
| Pact verifier không nhận Pact mới | Selector/branch/provider name sai | Rà soát Broker metadata |
| Real HTTP verification pass nhưng Broker matrix thiếu | Không publish verification result đúng version | Kiểm tra publish flags/provider version |
| Security tests PASS nhưng production 401 | Test profile bypass security hoặc token policy khác | Security integration tests và config parity |
| Test chỉ kiểm tra 200, bỏ qua lỗi | Contract interactions thiếu error cases | Thêm 400/404/401/5xx theo consumer behavior |

### 16.1. Khi test thất bại, xác định lỗi ở trục nào

Dùng ba câu hỏi:

1. **Transport:** request có đi qua socket và server thật không?
2. **Application scope:** controller/filter/service/repository nào được nạp hoặc bị mock?
3. **Contract/data:** interaction/matcher và provider state nào được dùng?

Ví dụ lỗi `404` có thể do wrong route, fixture thiếu, security mask resource hoặc Pact path khác endpoint thật. Phân tách ba trục sẽ giúp tránh “sửa” bằng cách làm matcher lỏng hơn mà không giải quyết nguyên nhân.

## 17. Checklist thiết kế provider HTTP contract verification

### Phạm vi và mode

- [ ] Đã ghi rõ provider boundary cần kiểm tra.
- [ ] Đã phân biệt MockMvc, Pact mock server, HTTP target thật và downstream stub.
- [ ] Đã xác định transport mode thực tế của generated tests.
- [ ] Nếu dùng WebFlux, không nhầm MockMvc với WebTestClient bound to server.
- [ ] Nếu cần real HTTP, ứng dụng đã mở RANDOM_PORT và client gọi đúng port.
- [ ] Nếu dùng MockMvc, filters/converters/security cần thiết có trong test setup.
- [ ] Nếu cần business mapping, service/repository chính không bị mock ngoài ý muốn.

### Dữ liệu và tính ổn định

- [ ] Provider state chuẩn bị đủ fixture để real implementation trả response.
- [ ] Fixture idempotent, có cleanup và không phụ thuộc thứ tự interactions.
- [ ] Database test phù hợp với loại lỗi muốn phát hiện.
- [ ] Đã xem xét khác transaction/thread giữa test setup và HTTP handler.
- [ ] Không dùng random IDs/timestamps không kiểm soát trong exact expected values.
- [ ] Không chia sẻ cổng cố định hoặc dữ liệu không cô lập giữa CI workers.

### Contract và CI

- [ ] Test kiểm tra status, content type, body và headers consumer thực sự cần.
- [ ] Có negative/error interactions quan trọng, không chỉ 200.
- [ ] Generator/verifier version và test mode được ghi rõ.
- [ ] Generated tests thực sự chạy, CI fail nếu required tests không được phát hiện.
- [ ] Pact selectors bảo vệ các consumer versions liên quan.
- [ ] Verification results được publish với immutable provider version.
- [ ] Release gate dùng đúng environment và không bỏ qua real HTTP tests khi policy yêu cầu.
- [ ] Không ghi deployment record trước khi rollout thành công.

## 18. Bài tập thực hành

Bạn có Pricing Spring Boot API và Checkout consumer Pact cho:

~~~text
GET /api/v1/prices/sku-42
-> 200
-> JSON {sku, priceMinor, currency, available}
~~~

### Phần A — Phân biệt transport và application scope

1. Viết một controller MockMvc test dùng `@WebMvcTest` và mocked service.
2. Viết một MockMvc test trên full Spring context, dùng service thật và database test.
3. Viết real HTTP test dùng `@SpringBootTest(RANDOM_PORT)` và REST Assured.
4. Cho service tính sai `priceMinor` từ giá decimal; xác định test nào phát hiện lỗi và vì sao.
5. Cho route/HTTP server configuration sai; xác định test nào có khả năng phát hiện.
6. Chỉ ra MockMvc vẫn có thể kiểm tra validation và security khi cấu hình thích hợp.

### Phần B — Sinh provider tests

7. Viết một SCC Groovy contract cho GET price.
8. Cấu hình generated tests chạy qua MockMvc và xác định base class cần nạp gì.
9. Chuyển sang EXPLICIT HTTP mode theo phiên bản SCC đang dùng.
10. Cấu hình base test dùng random port và HTTP client đúng.
11. Quan sát generated tests để xác nhận API gọi request đã thay đổi.
12. Thử sửa response thành sai kiểu hoặc thiếu `currency`; xác định generated test phải fail thế nào.

### Phần C — Pact và CI/CD

13. Tạo Pact provider verification dùng `MockMvcTestTarget` cho MVC boundary.
14. Tạo phiên bản dùng `HttpTestTarget` và server RANDOM_PORT.
15. Seed provider state và cleanup; không để test phụ thuộc order.
16. Kiểm tra dữ liệu ghi qua HTTP handler có nằm ngoài test transaction rollback không.
17. Thiết kế pipeline chạy fast tests ở PR và real HTTP tests trước release.
18. Publish verification với đúng provider version; chạy `can-i-deploy` cho staging.
19. Bổ sung một test cho response lỗi 404 và một test cho authentication 401/403.
20. Lập bảng: điều gì đã được chứng minh bởi MockMvc, real HTTP, provider verification và deployed smoke tests.

**Tiêu chí đạt:** người học giải thích được giới hạn của mô phỏng transport, cấu hình được đường chạy HTTP thật, không nhầm HTTP thật với full-stack business coverage và biết gắn kết quả verification vào quality gate đúng phạm vi.

## Tổng kết

**Chạy qua HTTP thật và mô phỏng HTTP không đối lập tuyệt đối; chúng bảo vệ những rủi ro khác nhau.** MockMvc có thể kiểm tra web layer Spring MVC nhanh và sâu, kể cả converter/filter/security nếu test context nạp đúng. Real HTTP với embedded server và client thật kiểm tra thêm việc khởi động server, HTTP transport và một phần cấu hình runtime, nhưng vẫn không tự bao phủ gateway, TLS, database thật, downstream hay production topology. Với Spring Cloud Contract, cần xem generated tests đang dùng MockMvc hay EXPLICIT mode; với Pact JVM, cần chọn `MockMvcTestTarget` hoặc `HttpTestTarget` theo nhu cầu. Kết hợp đúng test mode, application scope, dữ liệu cô lập và CI/Broker verification mới tạo được bằng chứng provider tương thích đáng tin cậy.
