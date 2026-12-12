# Giữ nguyên cấu hình Jackson và quy tắc ánh xạ DTO

## 1. Vì sao contract test phải dùng cùng quy tắc JSON với ứng dụng thật?

Trong Java/Spring, một API contract không chỉ gồm HTTP method, path và status. **Tên field, kiểu dữ liệu JSON, cách biểu diễn thời gian, enum, giá trị null và chính sách xử lý field lạ** cũng là một phần của giao tiếp. Jackson thường thực hiện việc chuyển đổi giữa JSON trên đường truyền và DTO Java trong Spring Boot.

Khi kiểm thử consumer bằng Pact, ta thường chỉ cần thay địa chỉ HTTP của provider bằng mock server. Nếu đồng thời thay cả cách tạo HTTP client, ``ObjectMapper`` hoặc DTO, test có thể thành công dù consumer chạy thật không đọc được response. Lỗi tương tự xuất hiện khi provider verification dùng mapper khác với mapper do controller sử dụng trong môi trường chạy.

Bài học thuộc chương **Pact với Spring** dùng hai ứng dụng Spring Boot làm ví dụ xuyên suốt:

- ``checkout-consumer`` gọi HTTP API lấy thông tin sản phẩm trước khi đặt hàng.
- ``product-provider`` cung cấp endpoint ``GET /products/{id}`` và trả thông tin sản phẩm dưới dạng JSON.

Mục tiêu là bảo toàn **đường đi production từ HTTP đến DTO và ngược lại** khi thực hiện Pact consumer test, provider verification, sử dụng Pact Broker và stub trong hệ sinh thái Spring Cloud Contract. Nhờ vậy, các bài kiểm thử giúp phát hiện thay đổi phá vỡ tích hợp trước khi triển khai.

Sau bài này, bạn cần phân biệt được dữ liệu trên wire với DTO nội bộ, dùng mapper của Spring thay vì tự tạo mapper trong test, giải thích các phép ánh xạ quan trọng, và biết test nào chịu trách nhiệm phát hiện sai khác.

## 2. Một hợp đồng JSON và DTO cụ thể

Provider trả thông tin cho sản phẩm ``sku-42``:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "product_id": "sku-42",
  "display_name": "Mechanical Keyboard",
  "unit_price": 49.90,
  "in_stock": true,
  "updated_at": "2026-12-01T09:30:00Z"
}
```

Phía consumer có DTO:

```java
public record ProductDto(
        String productId,
        String displayName,
        BigDecimal unitPrice,
        boolean inStock,
        Instant updatedAt
) {}
```

Nếu Jackson được cấu hình với naming strategy ``SNAKE_CASE``, các field sẽ ánh xạ như sau:

| JSON trên wire | DTO Java | Quy tắc cần bảo toàn |
|---|---|---|
| ``product_id`` | ``productId`` (String) | Đổi snake_case thành camelCase |
| ``display_name`` | ``displayName`` (String) | Giữ đúng tên field mà consumer dựa vào |
| ``unit_price`` | ``unitPrice`` (BigDecimal) | JSON number thành số thập phân chính xác |
| ``in_stock`` | ``inStock`` (boolean) | JSON boolean, phân biệt với string ``"true"`` |
| ``updated_at`` | ``updatedAt`` (Instant) | Chuỗi ISO-8601 thành thời điểm UTC |

Provider có thể sử dụng entity, service và DTO khác consumer. Pact chỉ kiểm tra **những gì hai ứng dụng trao đổi qua HTTP**; nó không yêu cầu tên class hoặc cấu trúc cơ sở dữ liệu của hai bên giống nhau. Không nên đưa entity hay toàn bộ domain model trực tiếp vào hợp đồng chỉ vì chúng dễ dùng trong test.

### Phân biệt hai chiều ánh xạ

- **Serialize:** từ DTO Java sang JSON. Ở provider, controller trả ``ProductResponse`` và HTTP message converter tạo JSON cho consumer.
- **Deserialize:** từ JSON sang DTO Java. Ở consumer, HTTP client nhận body và Jackson tạo ``ProductDto``.

Một tùy chọn Jackson có thể chỉ ảnh hưởng một chiều. Chẳng hạn ``FAIL_ON_UNKNOWN_PROPERTIES`` ảnh hưởng việc **đọc** JSON; ``WRITE_DATES_AS_TIMESTAMPS`` chủ yếu ảnh hưởng việc **ghi** giá trị thời gian. Khi có lỗi, hãy xác định ứng dụng nào đang đọc, ứng dụng nào đang ghi và converter nào được gọi.

## 3. Cấu hình Jackson là một phần của hợp đồng vận hành

Với Spring Boot 3.x/Jackson 2, ví dụ cấu hình tập trung trong ``application.yml``:

```yaml
spring:
  jackson:
    property-naming-strategy: SNAKE_CASE
    deserialization:
      fail-on-unknown-properties: false
    serialization:
      write-dates-as-timestamps: false
```

Đây là một **chính sách minh họa**. Hệ thống thực tế có thể yêu cầu từ chối field lạ hoặc dùng format thời gian khác; phải giữ nguyên quyết định của ứng dụng production. Đừng nới lỏng cấu hình chỉ để làm Pact test qua.

Spring Boot còn có thể áp dụng ``Module``, ``Jackson2ObjectMapperBuilderCustomizer``, annotation trên DTO và cấu hình HTTP message converter. Việc test chỉ đọc vài dòng YAML không chứng minh nó đã dùng cùng mapper với ứng dụng. Đường thực thi qua HTTP client/controller mới là kiểm chứng quan trọng.

| Cấu hình hoặc quy tắc | Rủi ro khi lệch giữa test và production |
|---|---|
| Naming strategy | JSON ``product_id`` không đi vào ``productId``, dẫn đến null hoặc sai dữ liệu |
| Java Time module | Jackson không đọc được ``Instant``/``LocalDate`` hoặc tạo JSON ngày giờ khác |
| Timezone và ``@JsonFormat`` | Một thời điểm bị diễn giải sai offset hoặc sai định dạng |
| Number/coercion | Giá tiền bị đọc qua ``double``, mất độ chính xác hoặc chấp nhận kiểu string sai contract |
| ``@JsonProperty`` và ``@JsonAlias`` | Đổi tên field không chủ đích hoặc che giấu sai khác trong test |
| ``@JsonInclude`` | Field null bị bỏ khỏi response trong khi consumer mong đợi nó |
| Enum mapping | Consumer gặp giá trị enum chưa biết hoặc khác chữ hoa/chữ thường |
| Unknown properties | Thêm một field của provider làm consumer cũ lỗi deserialize |
| Constructor/record mapping | Class bất biến không tạo được do thiếu creator hoặc tên tham số không khớp |

Một ứng dụng có thể dùng ``@JsonProperty("sku")`` cho một field ngoại lệ, dù phần lớn DTO dùng snake_case. Trong trường hợp này, annotation cục bộ và cấu hình global đều phải được giữ khi refactor; chúng không tự triệt tiêu nhau.

## 4. Sai lầm: tạo Jackson và HTTP client riêng trong Pact test

Ví dụ sau tạo những đối tượng tách rời Spring:

```java
// Cách làm dễ gây lệch cấu hình:
ObjectMapper mapper = new ObjectMapper();
RestClient client = RestClient.builder()
        .baseUrl(pactMockServerUrl)
        .build();
```

``new ObjectMapper()`` có thể không nhận Java Time module, naming strategy và customizer đang được Boot quản lý. ``RestClient.builder()`` cũng có thể bỏ qua converter, interceptor hoặc chính sách lỗi mà ứng dụng thật áp dụng. Vì vậy, test Pact có thể kiểm chứng một đường truyền giả khác với đường production.

Thay vào đó, hãy xây dựng một đường tạo client được sử dụng chung. Ví dụ minh họa sử dụng ``RestClient`` của Spring Framework 6.1+:

```java
public final class ProductClient {
    private final RestClient restClient;

    public ProductClient(RestClient restClient) {
        this.restClient = restClient;
    }

    public ProductDto getProduct(String id) {
        return restClient.get()
                .uri("/products/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(ProductDto.class);
    }
}
```

```java
@Component
public final class ProductClientFactory {
    private final RestClient.Builder configuredBuilder;

    public ProductClientFactory(RestClient.Builder configuredBuilder) {
        this.configuredBuilder = configuredBuilder;
    }

    public ProductClient create(String baseUrl) {
        RestClient client = configuredBuilder.clone()
                .baseUrl(baseUrl)
                .build();
        return new ProductClient(client);
    }
}

@Configuration(proxyBeanMethods = false)
class ProductClientConfiguration {
    @Bean
    ProductClient productClient(
            ProductClientFactory factory,
            @Value("${product.api.base-url}") String baseUrl) {
        return factory.create(baseUrl);
    }
}
```

Trong production, ``product.api.base-url`` trỏ tới provider thật. Trong Pact test, ta dùng **chính factory này** nhưng truyền URL do Pact mock server cung cấp. ``RestClient.Builder`` đến từ Spring context, nên giữ các tùy chỉnh và HTTP message converter được Boot cấu hình. ``clone()`` tạo builder riêng cho từng base URL, tránh sửa builder đang được tái sử dụng.

Nếu ứng dụng còn có authentication, interceptor, request customizer, retry hoặc handler lỗi trong factory, nên giữ chúng trong đường dùng chung và chỉ thay những tham số môi trường bắt buộc cho test. Nếu ứng dụng dùng ``WebClient``, hãy tái sử dụng ``WebClient.Builder`` của Spring và codec tương ứng; không suy rằng cấu hình converter của ``RestClient`` sẽ tự áp dụng cho mọi HTTP client.

## 5. Consumer Pact test phải gọi client và DTO production

Pact tạo mock HTTP server dựa trên interaction do consumer định nghĩa. Test cần thực thi **mã client thật**, đọc response bằng cấu hình Jackson thật và kiểm tra kết quả DTO.

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE,
        properties = "product.api.base-url=http://unused.invalid"
)
@ExtendWith(PactConsumerTestExt.class)
class ProductClientPactTest {
    @Autowired
    ProductClientFactory factory;

    @Pact(consumer = "checkout-consumer")
    RequestResponsePact productExists(PactDslWithProvider pact) {
        return pact
                .given("product sku-42 exists")
                .uponReceiving("a request for product sku-42")
                .path("/products/sku-42")
                .method("GET")
                .headers(Map.of("Accept", "application/json"))
                .willRespondWith()
                .status(200)
                .headers(Map.of("Content-Type", "application/json"))
                .body(new PactDslJsonBody()
                        .stringValue("product_id", "sku-42")
                        .stringValue("display_name", "Mechanical Keyboard")
                        .decimalType("unit_price", 49.90)
                        .booleanValue("in_stock", true)
                        .stringValue("updated_at",
                                "2026-12-01T09:30:00Z"))
                .toPact();
    }

    @Test
    @PactTestFor(
            providerName = "product-provider",
            pactMethod = "productExists"
    )
    void readsProductUsingConfiguredJackson(MockServer mockServer) {
        ProductClient client = factory.create(mockServer.getUrl());
        ProductDto product = client.getProduct("sku-42");

        assertEquals("sku-42", product.productId());
        assertEquals("Mechanical Keyboard", product.displayName());
        assertEquals(0,
                product.unitPrice().compareTo(new BigDecimal("49.90")));
        assertTrue(product.inStock());
        assertEquals(Instant.parse("2026-12-01T09:30:00Z"),
                product.updatedAt());
    }
}
```

Đây là khung minh họa với Pact JVM/JUnit 5; dự án cần khai báo dependency và import đúng phiên bản Pact/Spring đang sử dụng. Test hoạt động theo thứ tự:

1. Pact khởi động mock server và chuẩn bị HTTP response đã mô tả.
2. Factory của ứng dụng tạo client từ Spring-managed builder, chỉ đổi base URL.
3. Client gửi đúng method, path, Accept header và deserialize body thành ``ProductDto``.
4. Assertion xác nhận tên sản phẩm, giá, tồn kho và thời điểm cập nhật được đọc đúng.
5. Pact xuất hợp đồng để provider có thể verify độc lập.

``decimalType("unit_price", 49.90)`` minh họa matcher cho JSON decimal. Literal ``49.90`` trong lời gọi DSL là số double dùng làm mẫu; **không dùng double để lưu tiền trong nghiệp vụ**. DTO vẫn dùng ``BigDecimal``. ``compareTo`` ở assertion so sánh theo giá trị, tránh việc ``49.9`` và ``49.90`` bị xem là sai chỉ vì khác scale; nếu scale là điều kiện API thật, hãy kiểm thử riêng.

Timestamp ở ví dụ đang cố định để dễ đọc. Với API có thời gian thay đổi liên tục, nên dùng Pact matcher kiểm tra định dạng thay vì đòi provider luôn trả một timestamp cụ thể. Chỉ đưa những ràng buộc consumer thực sự cần vào contract.

### Vì sao không đọc JSON thành String hoặc Map trong test?

Nếu Pact test gọi HTTP rồi chỉ assert body chứa chuỗi ``"product_id"``, nó có thể xanh dù production không deserialize được JSON thành ``ProductDto``. Tương tự, một DTO giả trong test có annotation riêng có thể che giấu việc DTO production thiếu cấu hình ``SNAKE_CASE``. Vì vậy, hãy để **mã client và DTO thật** chịu trách nhiệm đọc body.

## 6. Kiểm tra thêm các tình huống Jackson có rủi ro cao

Một Pact interaction không thể thay thế tất cả test về cấu hình JSON. Những trường hợp như thêm field, dữ liệu null, enum lạ hoặc format timestamp nên có test sử dụng mapper của ứng dụng.

Ví dụ test đọc JSON có field bổ sung bằng ``ObjectMapper`` lấy từ Spring:

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE,
        properties = "product.api.base-url=http://unused.invalid"
)
class ProductDtoJacksonTest {
    @Autowired
    ObjectMapper objectMapper;

    @Test
    void readsWireJsonUsingApplicationMapper() throws Exception {
        String json = """
            {
              "product_id": "sku-42",
              "display_name": "Mechanical Keyboard",
              "unit_price": 49.90,
              "in_stock": true,
              "updated_at": "2026-12-01T09:30:00Z",
              "internal_note": "new provider field"
            }
            """;

        ProductDto product = objectMapper.readValue(
                json, ProductDto.class);

        assertEquals("sku-42", product.productId());
        assertEquals(new BigDecimal("49.90"), product.unitPrice());
        assertTrue(product.inStock());
        assertEquals(Instant.parse("2026-12-01T09:30:00Z"),
                product.updatedAt());
    }
}
```

Test này theo chính sách ví dụ ``FAIL_ON_UNKNOWN_PROPERTIES=false``, do đó ``internal_note`` được bỏ qua. Nếu ứng dụng chọn chính sách nghiêm ngặt, hãy viết test theo chính sách đó. Không cần bổ sung ``internal_note`` vào Pact contract nếu consumer không sử dụng field này; làm vậy có thể biến một field không quan trọng thành yêu cầu bắt buộc với provider.

### Annotation là ngoại lệ có chủ đích

```java
public record PriceDto(
        @JsonProperty("sku") String productId,
        @JsonProperty("price_amount") BigDecimal amount,
        String currencyCode
) {}
```

Với naming strategy ``SNAKE_CASE``, ``currencyCode`` được ánh xạ thành ``currency_code``, nhưng hai field có ``@JsonProperty`` dùng chính tên trên annotation. Đổi annotation có thể là thay đổi API, ngay cả khi Java field và database không đổi.

### Field thiếu, null, giá trị mặc định

``boolean inStock`` là primitive. Tùy cấu hình mapper và cách khởi tạo DTO, field vắng mặt/null có thể khiến nó nhận giá trị mặc định ``false`` hoặc báo lỗi. Nếu “không biết tồn kho” khác với “hết hàng”, hãy cân nhắc ``Boolean`` kèm kiểm tra null hoặc cấu hình/validation bắt buộc field.

Với tiền, JSON number ``49.90`` khác JSON string ``"49.90"`` dù Jackson có thể được cấu hình ép kiểu. Hợp đồng nên mô tả đúng kiểu trên wire, còn validation nghiệp vụ kiểm tra giá không âm, đơn vị tiền tệ và giới hạn hợp lệ. Không dựa vào coercion tình cờ để xác nhận API tương thích.

## 7. Provider verification phải đi qua Spring và serializer thật

Sau khi consumer publish Pact lên Pact Broker, provider cần thực thi lại các interaction với ứng dụng đang chạy trong môi trường kiểm thử.

```mermaid
flowchart LR
    A[Pact interaction] --> B[HTTP request vào Spring Boot]
    B --> C[Controller và service]
    C --> D[Provider response DTO]
    D --> E[Jackson HTTP message converter]
    E --> F[JSON thực tế]
    F --> G[Pact so với contract]
```

Cấu trúc provider verification minh họa:

```java
@Provider("product-provider")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ProductProviderVerificationTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product sku-42 exists")
    void productExists() {
        // Chuẩn bị sản phẩm sku-42 trong database test.
        // Dùng dữ liệu xác định; không đọc database production.
    }
}
```

URL/credential Pact Broker và cách khai báo dependency được cấu hình theo dự án. Vì verification gọi provider qua HTTP ở cổng ngẫu nhiên, response đi qua controller và Jackson converter được Spring Boot cấu hình. Provider state chuẩn bị dữ liệu ổn định, **không thay response bằng JSON viết tay**. Nếu test giả lập luôn serializer, nó có thể bỏ qua chính lỗi ánh xạ cần phát hiện.

Giả sử provider vô tình bỏ cấu hình ``SNAKE_CASE`` và trả:

```json
{
  "productId": "sku-42",
  "displayName": "Mechanical Keyboard",
  "unitPrice": 49.90,
  "inStock": true,
  "updatedAt": "2026-12-01T09:30:00Z"
}
```

Unit test service của provider có thể vẫn xanh, nhưng Pact yêu cầu các field như ``product_id`` và ``unit_price``. Provider verification sẽ chỉ ra khác biệt. Nếu provider trả đúng JSON mà consumer production vẫn lỗi, cần kiểm tra mapper/client ở consumer. Hai phía kiểm thử bổ trợ nhau; không bên nào tự thay thế bên còn lại.

## 8. Spring Cloud Contract và stub cũng phải phản ánh mapping thật

Spring Cloud Contract có cách làm khác Pact: mô tả contract (thường trong mã nguồn provider), sinh test cho provider và sinh stub cho consumer. Tuy nhiên, sự nhất quán Jackson vẫn quan trọng:

- Generated provider test nên chạy qua controller và converter Spring thực tế, hoặc qua ``MockMvc`` đã được Spring context cấu hình đúng. Tạo converter thủ công trong test có thể bỏ qua customizer production.
- Stub thể hiện response theo contract, **không tự chứng minh** provider thật serialize DTO đúng. Generated provider test là bước xác nhận implementation.
- Consumer test dùng stub vẫn phải dùng HTTP client và DTO production; nếu đổi sang mapper riêng, chỉ kiểm tra được đường ánh xạ của test.
- Stub artifact cần có phiên bản rõ ràng và được lưu cùng phiên bản contract/provider phù hợp, tránh âm thầm ghi đè stub cũ.

Ví dụ thay đổi từ ``unit_price`` sang ``price``: cập nhật DTO, contract DSL và stub cùng lúc có thể làm test mới xanh, nhưng consumer đã triển khai vẫn đọc ``unit_price``. Cần phối hợp phiên bản consumer/provider. Với Pact, lưu kết quả verification trên Broker và kiểm tra ``can-i-deploy`` trước release; với Spring Cloud Contract, quản lý phiên bản stub/contract và vòng đời các consumer đang phụ thuộc.

## 9. Ma trận phát hiện thay đổi phá vỡ ánh xạ

| Thay đổi | Consumer Pact test | Provider verification | Test mapper/DTO bổ sung |
|---|---|---|---|
| Provider đổi ``product_id`` thành ``productId`` | Mock vẫn mô phỏng API cũ | Phát hiện sai field trên wire | Khoanh vùng cấu hình naming strategy provider |
| Consumer bỏ Java Time module | Lỗi deserialize ``Instant`` | Có thể vẫn xanh vì provider không đổi | Xác định mapper/module bị thiếu ở consumer |
| Provider thêm field không dùng | Thường không ảnh hưởng khi policy cho phép | Có thể vẫn xanh | Kiểm tra chính sách unknown properties |
| Provider đổi number thành string | Test mock chỉ mô phỏng contract cũ | Matcher kiểu số có thể phát hiện | Kiểm tra coercion và validation |
| Provider bỏ field ``in_stock`` | Mock vẫn trả field cũ | Phát hiện nếu contract yêu cầu field này | Kiểm tra khác biệt thiếu/null/false |
| Đổi định dạng ``updated_at`` | Test mock có thể chưa phản ánh thay đổi | Phát hiện nếu matcher/giá trị có ràng buộc | Kiểm tra timestamp parser và timezone |
| Consumer dùng DTO khác production | Có thể tạo kết quả xanh giả | Không nhìn thấy mã consumer | So sánh wiring và mapper thực tế |

Để tránh test giòn, chỉ đưa vào hợp đồng những trường consumer thực sự phụ thuộc. Để tránh test quá lỏng, đừng dùng matcher cho phép mọi kiểu dữ liệu khi consumer cần một kiểu cụ thể.

## 10. Những lỗi thường gặp và cách tìm nguyên nhân

**Pact consumer test xanh, production lỗi ``UnrecognizedPropertyException``:** kiểm tra consumer test có dùng builder/mapper từ Spring context không; xác định policy xử lý field lạ ở từng profile. Không dựa vào giá trị mặc định giả định của Jackson.

**DTO nhận null cho ``displayName``:** đối chiếu JSON thật có ``display_name`` không, naming strategy trên mapper thực tế là gì, DTO có annotation làm đổi tên property không.

**``InvalidDefinitionException`` với ``Instant``:** client/test có thể tạo ``new ObjectMapper()`` thiếu Java Time module. Giữ mapper phù hợp, tránh sửa kiểu thời gian thành ``String`` chỉ để test qua.

**Provider verification xanh nhưng consumer vẫn không parse được:** provider có thể đã tuân thủ JSON contract; consumer dùng sai converter, DTO không tương thích hoặc mapping bổ sung sau deserialize bị lỗi. Cần consumer contract test gọi client thật.

**Test đôi lúc xanh đôi lúc đỏ:** provider state có thể dùng dữ liệu chia sẻ, ID trùng hoặc phụ thuộc thời gian; cũng có thể test mutate bean mapper chung. Hãy dùng fixture độc lập, test database riêng và tránh thay cấu hình singleton theo từng test.

**Máy cá nhân và CI khác kết quả:** so sánh phiên bản JDK, Spring/Jackson, profile, timezone, locale, cấu hình Jackson module và dependency. Dùng định dạng dữ liệu nhất quán thay vì dựa vào mặc định môi trường.

Khi một test thất bại, hãy đặt ba câu hỏi theo thứ tự: *JSON thực sự trên wire là gì? Đối tượng/DTO thật nào đang được đọc hoặc ghi? Mapper/converter nào đã xử lý nó?* Không sửa Pact matcher để “cho qua” một thay đổi API chưa được thống nhất.

## 11. Đưa việc bảo toàn DTO mapping vào CI/CD

```mermaid
flowchart TD
    A[Commit checkout-consumer] --> B[Mapper và DTO tests]
    B --> C[Pact consumer tests qua Spring client]
    C --> D[Publish Pact và consumer version]
    D --> E[Pact Broker]
    F[Commit product-provider] --> G[Provider tests và DTO serialization]
    G --> H[Provider verification qua Spring HTTP]
    E --> H
    H --> I[Publish verification result và provider version]
    I --> J[can-i-deploy cho môi trường đích]
    J --> K{Tương thích?}
    K -->|Có| L[Tiếp tục deploy theo policy]
    K -->|Không| M[Chặn và điều tra sai khác]
```

Pipeline đáng tin cậy cần:

1. Test riêng các quy tắc Jackson dễ gây lỗi: snake_case, Java Time, enum, null, số thập phân và field mới.
2. Chạy Pact consumer test bằng client và DTO sản xuất, thay duy nhất endpoint và dữ liệu môi trường cần thiết.
3. Chạy provider verification qua Spring runtime để kiểm tra body sau khi Jackson serialize.
4. Publish Pact và verification result cùng định danh version bất biến (chẳng hạn commit SHA), branch/environment phù hợp.
5. Kiểm tra khả năng triển khai với phiên bản liên quan trong môi trường đích; một Pact đã publish chưa chứng minh provider đã verify.
6. Phối hợp release khi đổi format, tên field hoặc kiểu dữ liệu: tránh ngừng hỗ trợ consumer cũ khi chúng còn đang hoạt động.

Việc consumer đọc được mock, provider trả đúng JSON hợp đồng và hai phiên bản có bằng chứng tương thích trên Broker là **ba bằng chứng khác nhau**. Cả ba đều cần được xem xét trước một thay đổi tích hợp quan trọng.

## 12. Thực hành tự kiểm tra

Trên hai ứng dụng ``checkout-consumer`` và ``product-provider``, hãy lần lượt:

1. Tạo DTO ``ProductDto`` với ``BigDecimal``, ``Instant`` và cấu hình ``SNAKE_CASE`` như ví dụ.
2. Tạo ``ProductClientFactory`` dùng Spring-managed ``RestClient.Builder`` cho cả production lẫn test.
3. Viết Pact interaction ``GET /products/sku-42`` và assertion cho các giá trị DTO.
4. Chạy provider verification với state ``product sku-42 exists`` và dữ liệu test ổn định.
5. Cố tình đổi provider output từ ``product_id`` thành ``productId``, quan sát provider verification thất bại.
6. Khôi phục provider, rồi tạm bỏ naming strategy ở consumer test context, quan sát lỗi deserialize hoặc dữ liệu DTO sai.
7. Thêm một field JSON không được consumer sử dụng; kiểm tra chính sách unknown properties bằng mapper test riêng.
8. Giải thích test nào phát hiện từng lỗi, không sửa contract để che giấu sai khác.

Bạn đã hoàn thành mục tiêu khi có thể chứng minh: **Pact mô tả đúng HTTP interaction; Jackson của consumer đọc được response theo đúng cấu hình production; Jackson của provider tạo JSON đúng contract; và dữ liệu/phiên bản kiểm thử có thể được xác minh độc lập trong CI/CD.**
