# Xây dựng cặp dịch vụ đơn hàng và danh mục sản phẩm

## 1. Mục tiêu dự án

Trong dự án thực hành này, bạn xây dựng hai ứng dụng Java/Spring độc lập:

- **catalog-service** quản lý danh mục sản phẩm và cung cấp thông tin sản phẩm qua HTTP API.
- **order-service** tiếp nhận đơn hàng, gọi catalog-service để xác nhận sản phẩm và lấy giá, sau đó tính tổng tiền và tạo đơn.

order-service là **consumer** của API catalog-service; catalog-service là **provider**. Hai ứng dụng có thể được build, kiểm thử và triển khai riêng. Vì vậy, khi provider đổi path, status, header hoặc response field, consumer có thể hỏng dù mỗi repository vẫn build thành công riêng lẻ.

Mục tiêu là dùng contract testing để bảo vệ ranh giới giữa hai service:

1. Viết consumer interaction trong order-service bằng Pact.
2. Publish pact lên Pact Broker với version và branch rõ ràng.
3. Xác minh catalog-service thực sự đáp ứng pact bằng provider verification.
4. Dùng Spring Cloud Contract để mô tả provider-owned contract và sinh test/stub phục vụ phát triển, khi nhóm cần workflow đó.
5. Tích hợp kết quả vào CI/CD và kiểm tra khả năng triển khai bằng version đang chạy.

Module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** tập trung thực hành tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions đến provider verification, stub generation, cô lập dữ liệu, quản lý version và CI/CD. Bài này kết nối các kỹ thuật đó thành một dự án có thể mở rộng.

Sau khi hoàn thành, bạn có thể giải thích ranh giới giữa hai service, chạy consumer contract test, xác minh provider trên Spring Boot thật, quản lý fixture/provider state, phát hành contract artifact và thiết kế pipeline ngăn một phiên bản không tương thích được triển khai.

## 2. Kịch bản nghiệp vụ

Khách hàng tạo đơn hàng gồm một hoặc nhiều SKU. order-service không sở hữu dữ liệu danh mục; nó hỏi catalog-service để biết sản phẩm có tồn tại, đang được kinh doanh và có giá bao nhiêu.

Ví dụ:

~~~text
Request tạo đơn:
  SKU-123 x 2
  SKU-456 x 1

Catalog trả:
  SKU-123: 129000 VND, active=true
  SKU-456:  89000 VND, active=true

Order service tính:
  2 * 129000 + 1 * 89000 = 347000 VND
~~~

Nếu SKU không tồn tại, order-service từ chối tạo đơn. Nếu sản phẩm tồn tại nhưng inactive, order-service cũng từ chối theo quy tắc nghiệp vụ. Giá được đọc từ catalog tại thời điểm tạo đơn và được lưu vào order line để đơn đã tạo không thay đổi khi catalog cập nhật giá sau đó.

Đây là một mô hình học tập đơn giản. Hệ thống thương mại thực tế có thể cần reservation, price quote, tax, promotion, currency conversion, inventory và idempotency riêng. Không đưa tất cả những phần đó vào project đầu tiên vì mục tiêu chính là bảo vệ hợp đồng giữa order-service và catalog-service.

## 3. Kiến trúc tổng thể

~~~mermaid
flowchart LR
    Client["API client"] --> Order["order-service"]
    Order -->|"GET /api/products/{sku}"| Catalog["catalog-service"]
    Order --> OrderDB[("Order database")]
    Catalog --> CatalogDB[("Catalog database")]
    PactTest["Pact consumer tests"] --> Mock["Pact mock provider"]
    Order -. "consumer contract" .-> Broker["Pact Broker"]
    Broker -. "pacts to verify" .-> CatalogTest["Catalog provider verification"]
    Catalog -. "verification result" .-> Broker
    SCC["Spring Cloud Contract"] --> Stubs["Versioned stub artifact"]
    Stubs -. "local consumer tests" .-> Order
~~~

Luồng chính:

1. Client gửi POST /api/orders tới order-service.
2. order-service gọi GET /api/products/{sku} cho từng sản phẩm cần xác minh.
3. catalog-service trả thông tin sản phẩm hoặc lỗi 404.
4. order-service kiểm tra active, currency và quantity, tính tổng tiền.
5. order-service lưu đơn và trả 201 Created.
6. Pact tests bảo vệ interaction mà order-service cần từ catalog-service.
7. Pact Broker lưu pact và provider verification results để pipeline ra quyết định triển khai.

Pact Broker không nằm trên đường truyền request nghiệp vụ. Runtime order-service vẫn gọi catalog-service trực tiếp qua HTTP; Broker lưu và điều phối contract artifacts cùng verification results.

## 4. Phân chia trách nhiệm và quyền sở hữu

| Thành phần | Trách nhiệm | Contract cần bảo vệ |
| --- | --- | --- |
| catalog-service | Tra cứu sản phẩm theo SKU | GET product, success/error response |
| order-service | Tạo đơn và gọi catalog | Request/response cần thiết từ catalog |
| Pact consumer test | Mô tả interaction order-service phụ thuộc | Method, path, headers, status và body |
| Pact provider verification | Chạy interaction trên catalog-service thật | Catalog đáp ứng các pact đã publish |
| Pact Broker | Lưu pact/version/branch và kết quả verification | Compatibility evidence |
| Spring Cloud Contract | Provider-owned HTTP contracts, generated tests và stubs | Hợp đồng được provider công bố |

Consumer sở hữu câu hỏi: "Tôi cần provider trả gì để thực hiện use case của mình?" Provider sở hữu câu hỏi: "Tôi cam kết cung cấp API nào?" Hai góc nhìn bổ sung nhau.

Trong dự án này, Pact là luồng consumer-driven chính giữa order-service và catalog-service. Spring Cloud Contract được dùng như luồng provider-owned bổ sung để tạo executable contract tests và stub artifact. Nếu nhóm quyết định cả hai công cụ cùng mô tả một interaction, phải có quy trình đồng bộ để tránh hai nguồn hợp đồng mâu thuẫn.

## 5. Cấu trúc repository đề xuất

Có thể dùng monorepo để học, nhưng mỗi service vẫn có build lifecycle riêng:

~~~text
order-catalog-contract-lab/
  pom.xml
  catalog-service/
    pom.xml
    src/main/java/com/acme/catalog/
      CatalogApplication.java
      api/ProductController.java
      application/ProductQueryService.java
      domain/Product.java
      infrastructure/ProductRepository.java
    src/main/resources/
      application.yml
    src/test/java/com/acme/catalog/
      ProductControllerTest.java
      CatalogProviderPactTest.java
      CatalogContractBase.java
    src/test/resources/contracts/
      product/
        get-product.groovy
  order-service/
    pom.xml
    src/main/java/com/acme/order/
      OrderApplication.java
      api/OrderController.java
      application/CreateOrderService.java
      catalog/CatalogClient.java
      domain/Order.java
    src/main/resources/
      application.yml
    src/test/java/com/acme/order/
      CreateOrderServiceTest.java
      CatalogClientPactTest.java
      OrderApiTest.java
~~~

Pact consumer tests thuộc order-service vì consumer định nghĩa nhu cầu. Provider verification thuộc catalog-service vì provider chạy application thật để xác minh pact. SCC contract files thuộc catalog-service nếu catalog team sở hữu provider contract và phát hành stub.

Không đặt Pact consumer test vào catalog-service chỉ vì đó là service được kiểm tra. Làm vậy sẽ đảo ngược quyền sở hữu và khó biết ai chịu trách nhiệm cập nhật interaction.

## 6. Công nghệ và dependency

Một stack phù hợp cho bài thực hành:

- Java 21 hoặc phiên bản Java được Spring Boot release train của dự án hỗ trợ;
- Spring Boot;
- Spring Web và Spring Validation;
- Spring Data JPA cùng H2 cho test hoặc database riêng;
- Spring Kafka không bắt buộc cho project HTTP này;
- Pact JVM JUnit 5 consumer và provider modules;
- Pact Broker;
- Spring Cloud Contract Maven plugin và verifier;
- Spring Cloud Contract Stub Runner cho consumer tests cần provider stub;
- Maven Surefire/Failsafe theo cách tổ chức unit và integration tests.

Khai báo dependency theo BOM/version matrix được dự án chọn. Không trộn ngẫu nhiên Spring Boot, Spring Cloud release train, Pact JVM, Avro hoặc Confluent versions chỉ vì từng dependency có bản mới nhất.

Ví dụ dependency consumer trong order-service:

~~~xml
<dependency>
  <groupId>au.com.dius.pact.consumer</groupId>
  <artifactId>junit5</artifactId>
  <scope>test</scope>
</dependency>
~~~

Ví dụ provider verification trong catalog-service:

~~~xml
<dependency>
  <groupId>au.com.dius.pact.provider</groupId>
  <artifactId>junit5</artifactId>
  <scope>test</scope>
</dependency>
~~~

Ví dụ SCC verifier:

~~~xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-verifier</artifactId>
  <scope>test</scope>
</dependency>
~~~

Order-service có thể dùng thêm spring-cloud-starter-contract-stub-runner trong test scope nếu cần chạy stub artifact được publish từ catalog-service. Các dependency/plugin version nên được quản lý ở parent POM hoặc dependency management.

## 7. Định nghĩa API của catalog-service

Endpoint:

~~~http
GET /api/products/{sku}
Accept: application/json
~~~

Response thành công:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "name": "Mechanical Keyboard",
  "unitPrice": 129000.00,
  "currency": "VND",
  "active": true
}
~~~

Response khi không tồn tại:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "PRODUCT_NOT_FOUND",
  "message": "Product was not found"
}
~~~

Các quyết định contract:

- SKU là string và xuất hiện trong path.
- unitPrice là JSON number, được xử lý trong Java bằng BigDecimal.
- currency là mã tiền tệ, ví dụ VND.
- active cho biết sản phẩm có được phép đặt hàng không.
- SKU không tồn tại trả 404 cùng error body có code ổn định.
- Content-Type là application/json cho cả success và error response.

Không đưa giá trị giá cụ thể 129000.00 thành invariant cho mọi sản phẩm. Consumer cần biết field là numeric và có semantics tiền tệ; fixture cụ thể chỉ dùng để tái tạo interaction.

## 8. Model và response DTO của catalog-service

Domain model có thể đơn giản:

~~~java
public record Product(
    String sku,
    String name,
    BigDecimal unitPrice,
    String currency,
    boolean active
) {}
~~~

DTO cho HTTP response:

~~~java
public record ProductResponse(
    String sku,
    String name,
    BigDecimal unitPrice,
    String currency,
    boolean active
) {
    static ProductResponse from(Product product) {
        return new ProductResponse(
            product.sku(),
            product.name(),
            product.unitPrice(),
            product.currency(),
            product.active()
        );
    }
}
~~~

Controller:

~~~java
@RestController
@RequestMapping("/api/products")
class ProductController {
    private final ProductQueryService products;

    ProductController(ProductQueryService products) {
        this.products = products;
    }

    @GetMapping("/{sku}")
    ProductResponse get(@PathVariable String sku) {
        return ProductResponse.from(products.getRequired(sku));
    }
}
~~~

Nếu ProductQueryService không tìm thấy SKU, nó ném domain exception. @RestControllerAdvice chuyển exception thành 404 với ErrorResponse. Việc chuyển exception phải được kiểm tra qua HTTP integration test, vì test trực tiếp service không xác minh status và body cuối cùng.

## 9. Fixture dữ liệu cho catalog-service

Tạo fixture có định danh ổn định:

| SKU | Name | Unit price | Currency | Active |
| --- | --- | ---: | --- | --- |
| SKU-123 | Mechanical Keyboard | 129000.00 | VND | true |
| SKU-456 | Wireless Mouse | 89000.00 | VND | true |
| SKU-789 | Retired Headset | 250000.00 | VND | false |

Các state dùng trong test:

- SKU-123 tồn tại và active;
- SKU-789 tồn tại nhưng inactive;
- SKU-MISSING không tồn tại.

Fixture phải được tạo lại hoặc reset cho từng test/provider state. Không phụ thuộc dữ liệu của developer hoặc một database staging có thể bị người khác sửa.

## 10. Định nghĩa API của order-service

Endpoint tạo đơn:

~~~http
POST /api/orders
Content-Type: application/json
~~~

Request:

~~~json
{
  "items": [
    {"sku": "SKU-123", "quantity": 2},
    {"sku": "SKU-456", "quantity": 1}
  ]
}
~~~

Response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "ORD-1001",
  "status": "CREATED",
  "currency": "VND",
  "total": 347000.00
}
~~~

Nếu catalog trả 404 cho một SKU, order-service trả 422 Unprocessable Entity với error code PRODUCT_NOT_ORDERABLE. Nếu sản phẩm inactive, order-service cũng từ chối. Không lưu order một phần khi một line không hợp lệ.

Đây là API của order-service; nó không phải interaction mà Pact consumer test đang publish cho catalog-service. Pact trong dự án này tập trung vào request outbound từ order-service tới catalog-service.

## 11. Order-service gọi catalog-service qua adapter

Tách HTTP client thành một adapter giúp test business logic độc lập với chi tiết HTTP:

~~~java
public record CatalogProduct(
    String sku,
    String name,
    BigDecimal unitPrice,
    String currency,
    boolean active
) {}

public class CatalogClient {
    private final RestClient http;

    public CatalogClient(RestClient.Builder builder, String baseUrl) {
        this.http = builder.baseUrl(baseUrl).build();
    }

    public CatalogProduct getProduct(String sku) {
        return http.get()
            .uri("/api/products/{sku}", sku)
            .retrieve()
            .body(CatalogProduct.class);
    }
}
~~~

Trong ứng dụng thật, base URL được bind từ configuration properties, ví dụ catalog.base-url. Test có thể tạo adapter với URL của Pact mock server hoặc Stub Runner. Không hard-code localhost và một cổng cố định vào production code.

Nên xử lý lỗi HTTP trong adapter hoặc một lớp mapping rõ ràng. Ví dụ 404 từ catalog được chuyển thành ProductNotOrderableException ở application layer; lỗi 5xx/timeouts được phân loại thành dependency unavailable để order API không trả nhầm thành PRODUCT_NOT_FOUND.

## 12. Logic tạo đơn và tính tiền

Application service:

~~~java
public Order create(CreateOrderCommand command) {
    if (command.items().isEmpty()) {
        throw new InvalidOrderException("Order must contain items");
    }

    List<OrderLine> lines = new ArrayList<>();
    String currency = null;

    for (CreateOrderItem item : command.items()) {
        CatalogProduct product = catalogClient.getProduct(item.sku());

        if (!product.active()) {
            throw new ProductNotOrderableException(item.sku());
        }
        if (item.quantity() < 1) {
            throw new InvalidOrderException("Quantity must be positive");
        }
        if (currency != null && !currency.equals(product.currency())) {
            throw new MixedCurrencyOrderException();
        }

        currency = product.currency();
        BigDecimal lineTotal = product.unitPrice()
            .multiply(BigDecimal.valueOf(item.quantity()));
        lines.add(new OrderLine(
            product.sku(),
            product.name(),
            item.quantity(),
            product.unitPrice(),
            lineTotal,
            product.currency()
        ));
    }

    BigDecimal total = lines.stream()
        .map(OrderLine::lineTotal)
        .reduce(BigDecimal.ZERO, BigDecimal::add);

    return orderRepository.save(
        Order.created(lines, total, currency)
    );
}
~~~

Đây là pseudocode gần với Java để làm rõ flow; constructor/domain factory cần khớp model thực tế của project. Dự án nên lưu snapshot tên/đơn giá/currency trên từng order line để lịch sử đơn không bị thay đổi khi catalog cập nhật sản phẩm.

## 13. Consumer contract đầu tiên: sản phẩm tồn tại

order-service cần một interaction:

~~~text
Given: SKU-123 tồn tại và active
Upon: GET /api/products/SKU-123
Expect:
  status = 200
  Content-Type = application/json
  body có sku, name, unitPrice, currency, active
~~~

Pact consumer test tạo mock provider theo interaction đó. order-service gọi CatalogClient thật qua HTTP đến mock server; test không gọi trực tiếp một method giả để trả CatalogProduct.

Ví dụ Pact JVM JUnit 5:

~~~java
@ExtendWith(PactConsumerTestExt.class)
class CatalogClientPactTest {

    @Pact(consumer = "order-service", provider = "catalog-service")
    V4Pact productExists(PactDslWithProvider builder) {
        return builder
            .given("SKU-123 exists and is active")
            .uponReceiving("order service looks up an active product")
            .path("/api/products/SKU-123")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-123")
                .stringType("name", "Mechanical Keyboard")
                .decimalType("unitPrice", 129000.00)
                .stringValue("currency", "VND")
                .booleanType("active", true))
            .toPact(V4Pact.class);
    }

    @TestTemplate
    @PactTestFor(providerName = "catalog-service", pactMethod = "productExists")
    void readsProductFromCatalog(MockServer mockServer) {
        CatalogClient client = new CatalogClient(
            RestClient.builder(),
            mockServer.getUrl()
        );

        CatalogProduct product = client.getProduct("SKU-123");

        assertEquals("SKU-123", product.sku());
        assertEquals("Mechanical Keyboard", product.name());
        assertEquals(new BigDecimal("129000.0"), product.unitPrice());
        assertEquals("VND", product.currency());
        assertTrue(product.active());
    }
}
~~~

Pact DSL method signatures có thể thay đổi nhẹ giữa các major versions. Hãy đồng bộ imports và API với Pact JVM version đã pin trong project. Ví dụ minh họa các điểm quan trọng: consumer/provider names, provider state, request, response và HTTP client thực gọi mock server do Pact cung cấp.

## 14. Không over-specify response

Consumer order-service cần sku, name, unitPrice, currency và active. Nếu catalog response còn có:

~~~json
{
  "sku": "SKU-123",
  "name": "Mechanical Keyboard",
  "unitPrice": 129000.00,
  "currency": "VND",
  "active": true,
  "internalWarehouseCode": "WH-03",
  "searchRank": 12
}
~~~

order-service không cần phụ thuộc internalWarehouseCode hoặc searchRank. Pact nên mô tả field consumer thực sự sử dụng. Nếu khóa toàn bộ payload và mọi giá trị phụ, provider sẽ khó thêm metadata không ảnh hưởng consumer.

Tuy vậy, không được lỏng tới mức bỏ qua semantics cần thiết. unitPrice phải là number; currency phải là mã mà order-service hỗ trợ; active phải là boolean. Contract cân bằng giữa bảo vệ consumer và cho phép provider tiến hóa.

## 15. Interaction thứ hai: SKU không tồn tại

order-service cần biết provider trả 404 theo format nào:

~~~text
Given: SKU-MISSING does not exist
Upon: GET /api/products/SKU-MISSING
Expect:
  status = 404
  Content-Type = application/json
  body.code = PRODUCT_NOT_FOUND
~~~

Pact interaction:

~~~java
@Pact(consumer = "order-service", provider = "catalog-service")
V4Pact productMissing(PactDslWithProvider builder) {
    return builder
        .given("SKU-MISSING does not exist")
        .uponReceiving("order service looks up a missing product")
        .path("/api/products/SKU-MISSING")
        .method("GET")
        .willRespondWith()
        .status(404)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "PRODUCT_NOT_FOUND")
            .stringType("message", "Product was not found"))
        .toPact(V4Pact.class);
}
~~~

Consumer adapter cần ánh xạ 404 thành domain exception. Không để HTTP exception tràn qua toàn bộ application mà không có quy ước. Cũng không chuyển mọi lỗi thành 404: timeout hoặc 503 không có nghĩa sản phẩm không tồn tại.

## 16. Interaction thứ ba: sản phẩm inactive

SKU-789 tồn tại nhưng active=false:

~~~text
GET /api/products/SKU-789
-> 200
{
  "sku": "SKU-789",
  "name": "Retired Headset",
  "unitPrice": 250000.00,
  "currency": "VND",
  "active": false
}
~~~

Về contract HTTP, đây vẫn là product resource tồn tại. order-service đọc active=false rồi từ chối tạo đơn. Không cần biến inactive thành 404 nếu catalog định nghĩa sản phẩm vẫn tồn tại và có thể được tra cứu.

Test application service nên xác minh:

- CatalogClient nhận được response inactive;
- order-service ném ProductNotOrderableException;
- orderRepository không lưu đơn;
- API trả status/error body theo contract của order-service.

Đây là ví dụ cho thấy contract HTTP và business rule của consumer liên quan nhưng không đồng nhất.

## 17. Test provider state và cô lập dữ liệu

Pact provider verification phải chuẩn bị state mà interaction yêu cầu. Provider state là fixture setup cho mỗi interaction, không phải trạng thái production được dùng chung.

Ví dụ trong catalog-service:

~~~java
@State("SKU-123 exists and is active")
void activeProductExists() {
    productRepository.deleteAll();
    productRepository.save(new ProductEntity(
        "SKU-123",
        "Mechanical Keyboard",
        new BigDecimal("129000.00"),
        "VND",
        true
    ));
}

@State("SKU-MISSING does not exist")
void missingProduct() {
    productRepository.deleteBySku("SKU-MISSING");
}
~~~

Đây là dạng minh họa. Tên annotation và imports phải theo Pact provider JUnit 5 module. Với database test, nên chạy transaction/reset hoặc tạo schema riêng để state không rò rỉ qua interaction.

Nguyên tắc:

- Dữ liệu fixture có SKU cố định;
- Mỗi state có thể chạy độc lập;
- Không dựa vào thứ tự interaction;
- Không gọi production database;
- Không dùng một shared mutable singleton làm state;
- Cleanup sau test hoặc tạo test database mới;
- Test chạy song song không ghi cùng fixture nếu chưa có isolation.

Nếu provider state "SKU-123 exists" chỉ pass khi một test khác chạy trước, suite chưa được cô lập đúng.

## 18. Provider verification trong catalog-service

Provider verification chạy các interaction được publish trong Pact Broker trên catalog-service thật. Một skeleton JUnit 5:

~~~java
@Provider("catalog-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CatalogProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-123 exists and is active")
    void activeProductExists() {
        // Prepare deterministic catalog fixture.
    }

    @State("SKU-MISSING does not exist")
    void missingProduct() {
        // Ensure this SKU is absent.
    }
}
~~~

Provider verification phải trỏ tới Spring application đang chạy trong test context, không trỏ vào Pact mock server. Pact mock server phục vụ consumer test; provider test gọi catalog-service.

Pact Broker URL và token được cấp qua environment/secret store hoặc system properties phù hợp. Không hard-code credentials trong source, POM hay test report. Annotation/provider configuration cần được ghim theo Pact JVM version của dự án.

## 19. Gắn version và branch cho Pact

Pact document cần được publish cùng metadata cho biết consumer version nào đã tạo ra nó. Thông thường dùng commit SHA hoặc build version bất biến; branch name giúp Broker biết contract thuộc nhánh nào.

Ví dụ metadata:

~~~text
consumer: order-service
consumer version: 8d7b1c4
branch: feature/catalog-price
provider: catalog-service
~~~

Provider verification cũng cần publish provider version tương ứng. Nếu chỉ publish pact mà không publish verification result, Broker không có bằng chứng rằng provider build cụ thể đã xác minh interaction đó.

Không publish mọi pact dưới cùng một version tĩnh như local hoặc latest. Version bất biến giúp truy nguyên build và quyết định can-i-deploy.

## 20. Pact Broker trong vòng đời phát triển

~~~mermaid
sequenceDiagram
    participant O as order-service CI
    participant B as Pact Broker
    participant C as catalog-service CI
    O->>O: Run consumer Pact tests
    O->>B: Publish pact + consumer version/branch
    C->>B: Fetch pacts selected for verification
    C->>C: Start catalog Spring application
    C->>C: Verify interactions and provider states
    C->>B: Publish provider verification result
    O->>B: Query compatibility for deployment
    B-->>O: Compatible or not verified
~~~

Broker quản lý:

- Consumer/provider participants;
- Pact versions;
- Branches and tags;
- Provider verification results;
- Deployment/release metadata nếu pipeline publish;
- Các truy vấn compatibility cho deployment decision.

Broker không tự chạy test và không thay thế CI runner. CI phải gửi đúng artifact/version và thực hiện provider verification.

## 21. Consumer version selectors và provider verification

catalog-service không nhất thiết phải verify mọi pact từng được publish. Nó cần chọn các consumer versions còn liên quan, ví dụ:

- Consumer versions đang deployed;
- Consumer version trên main branch;
- Consumer branch được team đánh dấu cần hỗ trợ;
- Các pact được chọn bởi policy release.

Selector phải phản ánh thực tế triển khai. Nếu catalog chỉ verify latest pact, một consumer cũ đang chạy production có thể bị bỏ qua. Nếu verify mọi pact lịch sử vô thời hạn, build có thể bị chặn bởi consumer đã retire.

Hãy định nghĩa support window:

~~~text
Verify:
  - currently deployed consumer versions
  - main branch consumer version
  - explicitly supported release branches

Retire:
  - consumer versions no longer deployed or supported
~~~

Các selector cụ thể được cấu hình trong Pact Broker/Pact provider plugin theo version đang dùng. Lưu policy cùng tài liệu release để team hiểu vì sao một pact được chọn hoặc bỏ qua.

## 22. can-i-deploy và deployment safety

Trước khi deploy catalog-service version mới, pipeline có thể hỏi Broker liệu provider version đó tương thích với consumer versions đang deployed hay không. Trước khi deploy order-service, pipeline có thể kiểm tra consumer pact của version đó đã được provider xác minh hay chưa.

~~~text
Build order-service v8d7b1c4
  -> publish pact
  -> catalog-service verifies pact
  -> publish verification result
  -> can-i-deploy order-service v8d7b1c4
  -> deploy only if compatible
~~~

~~~text
Build catalog-service v9f0a21d
  -> verify selected consumer pacts
  -> publish provider verification result
  -> can-i-deploy catalog-service v9f0a21d
  -> deploy only if compatible
~~~

Kết quả "not verified" khác với "verified and failed". Cả hai đều không nên bị coi là compatible; pipeline cần xử lý trạng thái chưa có bằng chứng theo policy fail-safe. Không bypass gate bằng cách gắn version sai hoặc dùng latest.

## 23. Spring Cloud Contract: provider-owned contract

Ngoài Pact consumer-driven contract, catalog-service có thể sở hữu SCC contract để mô tả API provider và sinh test/stub. Ví dụ Groovy DSL:

~~~groovy
Contract.make {
    name "getProductBySku"
    request {
        method GET()
        urlPath("/api/products/SKU-123")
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
            sku: "SKU-123",
            name: "Mechanical Keyboard",
            unitPrice: 129000.00,
            currency: "VND",
            active: true
        )
    }
}
~~~

SCC plugin có thể sinh provider-side test từ contract và đóng gói stub mappings trong artifact classifier stubs. Provider test vẫn cần base class/application setup và fixture phù hợp để thực thi request.

SCC contract này thuộc catalog-service vì provider team sở hữu mô tả endpoint. Nó không tự động thay thế Pact pact mà order-service đã publish. Hai workflow cần được hiểu đúng:

- Pact: consumer mô tả interaction cần thiết; provider xác minh các pact được chọn.
- SCC: provider định nghĩa contract; generated tests kiểm tra provider và stub artifacts có thể được consumer dùng.

Nếu cả hai cùng kiểm tra GET /api/products/{sku}, hãy dùng chung fixtures và review thay đổi đồng bộ. Không để Pact yêu cầu currency nhưng SCC contract vô tình bỏ currency hoặc ngược lại.

## 24. Dùng Stub Runner trong order-service

Stub artifact do catalog-service build/publish có thể được dùng để chạy order-service tests mà không khởi động catalog-service thật.

Ví dụ:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = {"com.acme:catalog-service:1.2.0:stubs"},
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class OrderCatalogStubTest {
    @Autowired
    StubFinder stubFinder;

    @Test
    void usesCatalogStub() {
        URL catalogUrl = stubFinder.findStubUrl(
            "com.acme", "catalog-service"
        );
        assertNotNull(catalogUrl);

        // Configure CatalogClient with catalogUrl and run order use case.
    }
}
~~~

Port của stub là dynamic. Lấy URL từ StubFinder sau khi runner sẵn sàng; không hard-code 8080 hoặc một port khác. Artifact version nên pin trong CI để test tái tạo được, còn port thay đổi giữa các lần chạy là bình thường.

Stub Runner hữu ích cho local integration tests và các test cần response cố định. Nó không thay provider verification với application thật: stub chỉ phát response đã khai báo, không chạy catalog business logic hoặc database.

## 25. Khi nào dùng Pact mock server và khi nào dùng SCC stub?

| Nhu cầu | Công cụ phù hợp |
| --- | --- |
| Viết interaction mà order-service cần | Pact consumer test |
| Xác minh catalog-service đáp ứng interaction | Pact provider verification |
| Lưu contract/version/verification evidence | Pact Broker |
| Provider công bố contract và sinh provider tests | Spring Cloud Contract |
| Tạo HTTP stub artifact từ SCC contract | SCC Stub Runner |
| Kiểm tra business logic order-service độc lập | Unit test với fake CatalogClient |
| Kiểm tra order-service gọi đúng HTTP client behavior | Pact mock server hoặc SCC stub tùy test scope |

Không dùng một fake object trả Product DTO để tuyên bố đã kiểm tra HTTP contract. Không dùng stub artifact để tuyên bố provider implementation thật đã được xác minh.

## 26. Cô lập dữ liệu giữa hai service

catalog-service và order-service nên có database/test fixture độc lập. Consumer contract test không nên phụ thuộc catalog database; Pact mock provider trả interaction response mà test đã khai báo.

Provider verification thì cần catalog fixture thật để endpoint trả đúng response. Hai test layers có data setup khác nhau:

| Test | Dữ liệu | Nguồn |
| --- | --- | --- |
| Order unit test | Fake CatalogClient | Test code |
| Pact consumer test | Mock provider response | Pact interaction |
| Pact provider verification | Product rows | Provider state |
| SCC provider test | Product rows | SCC base class/setup |
| Stub Runner consumer test | Stub mappings | Versioned SCC artifact |
| End-to-end test | Catalog + order data | Isolated test environment |

Không chia sẻ một database mutable giữa consumer và provider test chỉ để giảm setup. Điều đó tạo coupling và khiến kết quả phụ thuộc thứ tự chạy.

## 27. Kiểm thử API order-service

Ngoài contract outbound tới catalog, order-service cần integration tests cho API inbound của chính nó:

- POST đơn hợp lệ trả 201;
- Thiếu items hoặc quantity không hợp lệ trả 400;
- SKU không tồn tại trả 422;
- Product inactive trả 422;
- Catalog timeout/5xx trả lỗi dependency phù hợp, không giả làm SKU missing;
- Currency khác nhau bị từ chối hoặc được xử lý theo policy rõ ràng.

Test này kiểm tra public behavior của order-service. Nếu có consumer khác sử dụng order API, có thể tạo Pact riêng với provider order-service; không nhồi interaction inbound đó vào pact order-service -> catalog-service.

## 28. Error mapping và timeout

Catalog có thể trả:

| Kết quả catalog | Ý nghĩa | Cách order-service xử lý |
| --- | --- | --- |
| 200 active=true | Sản phẩm có thể đặt | Tiếp tục tính đơn |
| 200 active=false | Sản phẩm không bán | Từ chối đơn |
| 404 PRODUCT_NOT_FOUND | SKU không tồn tại | Trả lỗi nghiệp vụ 422 |
| 400 | Request SKU không hợp lệ theo API | Điều tra mapping/client input |
| 429 | Rate limit | Retry/backoff theo policy |
| 5xx | Provider gặp lỗi | Trả dependency error hoặc retry có giới hạn |
| Timeout/network error | Không nhận được response | Không kết luận sản phẩm không tồn tại |

Pact có thể mô tả response 404 mà consumer cần xử lý. Timeout thường là resilience behavior, nên kiểm tra bằng test riêng cho HTTP client/retry policy thay vì giả định Pact response contract đã bao phủ network failure.

## 29. CI pipeline cho catalog-service

Một pipeline provider:

~~~text
Checkout catalog-service
        |
        v
Compile + unit tests
        |
        v
Run SCC generated provider tests
        |
        v
Start Spring application for Pact verification
        |
        v
Fetch selected pacts from Pact Broker
        |
        v
Prepare provider states and verify interactions
        |
        v
Publish provider verification result
        |
        v
Package application + SCC stubs
        |
        v
can-i-deploy / deployment gate
~~~

Provider verification cần biết provider version/branch đang được build. Nếu pipeline publish verification dưới version khác với artifact sắp deploy, Broker có thể đưa ra kết quả không đúng build.

## 30. CI pipeline cho order-service

Consumer pipeline:

~~~text
Checkout order-service
        |
        v
Compile + unit tests
        |
        v
Run Pact consumer tests with mock provider
        |
        v
Publish pact with commit version + branch
        |
        v
Run order API integration tests
        |
        v
can-i-deploy / deployment gate
~~~

Consumer tests phải publish pact được tạo từ đúng source revision. Không publish pact cũ từ target directory còn sót sau build trước. Dọn output build hoặc bảo đảm plugin chỉ publish artifact của lần chạy hiện tại.

## 31. CI secrets và môi trường

Các cấu hình cần quản lý theo environment:

~~~text
PACT_BROKER_URL
PACT_BROKER_TOKEN
CATALOG_BASE_URL
SPRING_PROFILES_ACTIVE
~~~

Pact Broker token được lưu trong CI secret store. Không ghi token vào application.yml commit vào repository hoặc in ra test log.

Trong consumer Pact test, base URL là URL của mock server do Pact JVM tạo. Trong provider verification, target là Spring application đang chạy. Trong Stub Runner test, base URL được lấy từ StubFinder. Ba địa chỉ này có lifecycle khác nhau; không tái sử dụng một giá trị localhost cố định cho mọi test.

## 32. Quy trình chạy local theo thứ tự

Một developer có thể làm theo:

1. Build catalog-service và chạy unit/integration tests.
2. Chạy SCC contract tests và tạo stub artifact local nếu dùng SCC.
3. Chạy order-service unit tests với fake CatalogClient.
4. Chạy Pact consumer tests để tạo pact file.
5. Kiểm tra pact file chứa đúng consumer/provider, method/path/status/header/body.
6. Chạy Pact provider verification trên catalog-service với fixture state.
7. Publish pact lên Pact Broker dev/test nếu cần kiểm tra workflow Broker.
8. Chạy order-service stub integration tests với stub artifact đã pin.
9. Chạy order-service API integration tests.
10. Thử một thay đổi breaking có kiểm soát để quan sát test fail.

Các bước trên là hướng dẫn thao tác, không phải kết quả đã chạy trong bài này. Hãy dùng Maven wrapper và version đã được repository của nhóm pin khi triển khai project thật.

## 33. Thử nghiệm breaking change: đổi tên unitPrice

Giả sử catalog-service đổi response:

~~~json
{
  "sku": "SKU-123",
  "name": "Mechanical Keyboard",
  "price": 129000.00,
  "currency": "VND",
  "active": true
}
~~~

order-service vẫn đọc unitPrice. Kết quả có thể là:

- Pact provider verification fail vì response không có unitPrice;
- order-service deserialize unitPrice thành null hoặc lỗi tùy DTO/configuration;
- business logic có thể ném exception khi tính total.

Không sửa Pact để đổi unitPrice thành price chỉ để làm build pass nếu chưa xác định consumer migration. Provider phải giữ contract hoặc triển khai compatibility window/versioning.

## 34. Thử nghiệm non-breaking change: thêm description

catalog-service thêm field description vào response:

~~~json
{
  "sku": "SKU-123",
  "name": "Mechanical Keyboard",
  "description": "Compact mechanical keyboard",
  "unitPrice": 129000.00,
  "currency": "VND",
  "active": true
}
~~~

Nếu order-service không phụ thuộc description, Pact interaction có thể vẫn pass tùy matcher/strictness. Đây là lợi ích của contract tập trung vào consumer needs.

Tuy nhiên, nếu consumer deserializer được cấu hình strict để reject unknown fields, runtime có thể vẫn lỗi. Hãy kiểm tra Jackson configuration và generated DTO behavior của ứng dụng thực, không suy từ Pact matcher một mình.

## 35. Versioning và rollout

Khi thay đổi API:

1. Tạo consumer Pact mới khi order-service thực sự cần behavior mới.
2. Publish với consumer version/branch mới.
3. Provider verify các consumer versions còn deployed hoặc được hỗ trợ.
4. Nếu provider change breaking, tạo migration/versioning plan.
5. Triển khai consumer/provider theo thứ tự tương thích.
6. Ghi nhận deployed versions trong Broker nếu pipeline sử dụng deployment records.
7. Chạy can-i-deploy trước rollout.
8. Chỉ retire contract/version cũ sau khi consumer cũ không còn nằm trong support window.

Không dùng branch latest như bằng chứng duy nhất cho compatibility. Một consumer version cũ có thể vẫn đang chạy production dù main branch đã chuyển sang API mới.

## 36. Ma trận kiểm thử và acceptance criteria

| ID | Scenario | Expected evidence |
| --- | --- | --- |
| A1 | Consumer tra SKU active | Pact interaction GET/200 được tạo |
| A2 | Consumer tra SKU missing | Pact interaction GET/404 được tạo |
| A3 | Consumer tra SKU inactive | Application từ chối tạo đơn |
| A4 | Provider state active product | Catalog trả đúng 200 response |
| A5 | Provider state missing product | Catalog trả 404 error schema |
| A6 | Consumer publish pact | Broker có consumer version/branch |
| A7 | Provider verify pact | Broker có verification result cho provider version |
| A8 | Breaking rename unitPrice | Provider verification fail |
| A9 | Add unrelated optional field | Consumer vẫn hoạt động nếu deserializer cho phép |
| A10 | Deployment gate | Không deploy khi chưa có compatibility evidence theo policy |

Project đạt mục tiêu khi:

- Hai service chạy độc lập;
- order-service gọi catalog-service qua HTTP client thật;
- Pact consumer tests mô tả ít nhất success và not-found interactions;
- Provider states tạo dữ liệu cô lập, tái tạo được;
- Provider verification chạy trên catalog-service thật;
- Pact được publish với version và branch;
- Verification result được publish đúng provider version;
- CI có gate dựa trên compatibility;
- SCC contract có thể sinh provider test/stub artifact nếu nhóm bật workflow SCC;
- Một breaking change có thể được tái hiện và bị phát hiện trước deploy.

## 37. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách điều tra |
| --- | --- | --- |
| Pact consumer test không khớp | Path, method, header hoặc body không giống interaction | Xem mismatch report từ mock server |
| Provider verification không tìm thấy pact | Broker URL/token hoặc selector sai | Kiểm tra broker config và selected pacts |
| Provider state không chạy | Tên state khác giữa pact và method | So khớp chính xác state description |
| Provider trả dữ liệu cũ | Fixture không reset hoặc test dùng DB dùng chung | Tạo state độc lập và cleanup |
| Pact pass nhưng order API lỗi | Business logic hoặc error mapping sai | Kiểm tra service tests và API integration tests |
| 404 bị hiểu thành timeout | Adapter catch exception quá rộng | Phân loại HTTP status và network errors |
| Stub Runner không tìm thấy artifact | Sai group/artifact/version/classifier hoặc repository | Kiểm tra artifact coordinates |
| Client gọi sai cổng stub | Hard-code port | Lấy URL từ StubFinder |
| can-i-deploy báo chưa xác minh | Verification result thiếu hoặc version khác | So khớp consumer/provider version |
| CI pass nhưng production consumer cũ lỗi | Selector bỏ qua consumer deployed cũ | Chọn deployed versions đúng |
| Pact và SCC mâu thuẫn | Hai contract sources không được đồng bộ | Chỉ định ownership và review chung |
| Test flaky | Fixture/shared state hoặc random dữ liệu | Cố định test data và isolate state |

## 38. Checklist hoàn thành dự án

- [ ] catalog-service và order-service là hai ứng dụng độc lập.
- [ ] API GET product có success và not-found behavior rõ.
- [ ] Order service gọi CatalogClient qua HTTP, không truy cập database catalog.
- [ ] Base URL được cấu hình theo môi trường.
- [ ] Consumer Pact test dùng mock server và client thật.
- [ ] Pact bao phủ product active và product missing.
- [ ] Provider state được đặt tên thống nhất với pact.
- [ ] Provider verification chạy trên Spring application thật.
- [ ] Provider fixture được reset và không phụ thuộc thứ tự test.
- [ ] Pact Broker lưu pact theo consumer version/branch.
- [ ] Provider verification result được publish theo provider version.
- [ ] Consumer selectors bao phủ versions còn deployed/được hỗ trợ.
- [ ] can-i-deploy được dùng trước deploy theo policy.
- [ ] Token/credentials nằm trong secret store.
- [ ] SCC contracts thuộc provider ownership và có generated tests.
- [ ] Stub Runner dùng artifact version rõ ràng và dynamic port.
- [ ] Không nhầm stub test với provider verification.
- [ ] Breaking change được thử nghiệm và phát hiện.
- [ ] Non-breaking field addition được đánh giá theo consumer deserializer.
- [ ] CI reports có thể truy vết build, contract và verification.

## 39. Mở rộng sau dự án đầu tiên

Khi cặp service cơ bản đã ổn định, có thể mở rộng theo từng bước:

- Thêm batch endpoint để tra cứu nhiều SKU và giảm số lần gọi HTTP;
- Thêm idempotency key cho POST /api/orders;
- Thêm price quote để cố định giá trước khi tạo đơn;
- Thêm inventory-service để reservation stock;
- Thêm event OrderCreated qua Kafka và contract messaging;
- Dùng Testcontainers cho database/broker integration tests;
- Thêm security scopes cho catalog API;
- Thêm consumer thứ hai như reporting-service để thực hành nhiều pact consumers;
- Quản lý deployed versions và support windows trong Pact Broker;
- So sánh OpenAPI runtime validation với Pact consumer-driven contracts.

Mỗi mở rộng nên có một mục tiêu contract rõ ràng. Không đưa thêm service chỉ để tăng số lượng; hãy thêm khi có một ranh giới độc lập cần được bảo vệ.

## 40. Tổng kết

**Dự án cặp order-service và catalog-service cho thấy contract testing bảo vệ một ranh giới service cụ thể bằng interaction có thể tái tạo và xác minh.** order-service định nghĩa nhu cầu qua Pact consumer tests; catalog-service chứng minh behavior bằng provider verification; Pact Broker lưu version và verification evidence; Spring Cloud Contract có thể bổ sung provider-owned contracts cùng stub artifacts.

~~~text
order-service
  |
  | consumer Pact interaction
  v
Pact mock server
  |
  v
Publish pact + consumer version
  |
  v
Pact Broker
  |
  v
catalog-service provider verification
  |
  v
Publish verification + provider version
  |
  v
can-i-deploy
  |
  v
Safe deployment decision
~~~

Ba nguyên tắc cần nhớ:

1. **Consumer test nhu cầu thực tế.** Pact chỉ nên khóa những response fields và behavior mà order-service thực sự sử dụng.
2. **Provider verification chạy ứng dụng thật.** Mock server giúp consumer tạo pact; nó không chứng minh catalog-service implementation đúng.
3. **Version và dữ liệu phải tái tạo được.** Provider states cô lập, pact versions bất biến, selectors phản ánh consumer đang được hỗ trợ và deployment gate dùng đúng build versions.

Khi hoàn thành project, bạn có một nền tảng để mở rộng sang nhiều consumer/provider, HTTP và messaging contracts, schema evolution và CI/CD compatibility checks mà vẫn giữ được trách nhiệm rõ ràng giữa các service.
