# Tránh để DTO dùng chung che khuất thay đổi định dạng qua mạng

## 1. DTO Java giống nhau không có nghĩa JSON trên mạng giống nhau

Trong hệ thống nhiều dự án Java/Spring, các nhóm thường tạo một thư viện chung như api-models.jar để chia sẻ DTO giữa provider và consumer. Cách làm này có vẻ tiện: provider trả ProductDto, consumer nhận đúng ProductDto; IDE kiểm tra kiểu dữ liệu, compiler phát hiện field không tồn tại và cả hai dự án cùng build thành công.

Nhưng giao tiếp giữa hai ứng dụng không diễn ra bằng object Java trong bộ nhớ. Nó diễn ra qua HTTP, message broker hoặc một giao thức khác, với dữ liệu được serialize thành JSON, XML, Avro hay định dạng cụ thể. **DTO dùng chung chỉ đồng bộ kiểu Java ở compile time; nó không tự chứng minh byte/JSON thực tế trên đường truyền tương thích giữa các phiên bản ứng dụng.**

Một thay đổi có thể bị che khuất khi cả provider và consumer cùng nâng version thư viện DTO, nhưng production vẫn có một consumer cũ chưa nâng cấp. Ngược lại, hai dự án có thể dùng cùng class DTO nhưng cấu hình Jackson khác nhau khiến một bên phát ra field khác tên, bỏ field null, đổi enum thành chuỗi khác hoặc thay đổi cách ghi ngày giờ.

Trong module **kiểm thử hợp đồng trong Java/Spring**, bài này thuộc chương **Tích hợp nhiều dự án**. Ta dùng ba thành phần:

- product-provider: ứng dụng Spring Boot cung cấp API sản phẩm.
- checkout-consumer: ứng dụng Spring Boot gọi API để tạo đơn hàng.
- api-models: thư viện Java chứa DTO dùng chung mà hai dự án cùng phụ thuộc.

Mục tiêu là hiểu ranh giới giữa Java type và wire contract, nhận diện coupling ẩn do shared DTO, kiểm tra định dạng JSON thực tế bằng Pact/Spring Cloud Contract và thiết kế versioning để thay đổi một dự án không vô tình làm hỏng dự án khác.

Sau bài này, bạn có thể:

1. Giải thích vì sao compile thành công không chứng minh JSON trên mạng tương thích.
2. Nhận diện thay đổi do Jackson, annotation, module và cấu hình Spring gây ra.
3. Kiểm tra wire format độc lập với class DTO dùng chung.
4. Thiết kế contract tests ở ranh giới HTTP/message giữa các dự án.
5. Quản lý version thư viện DTO và consumer/provider theo cách không tạo coupling triển khai.
6. Chọn khi nào nên chia sẻ domain model, khi nào nên duy trì API model riêng cho mỗi ứng dụng.

## 2. Cùng một DTO, nhiều cách serialize

Giả sử thư viện api-models định nghĩa:

```java
public record ProductDto(
        String id,
        String name,
        BigDecimal unitPrice,
        Instant updatedAt
) {}
```

Provider dùng DTO này làm response:

```java
@RestController
@RequestMapping("/products")
class ProductController {
    @GetMapping("/{id}")
    ProductDto find(@PathVariable String id) {
        return productService.findProduct(id);
    }
}
```

Consumer cũng phụ thuộc cùng artifact và deserialize response vào cùng class:

```java
ProductDto product = restClient.get()
        .uri("/products/{id}", id)
        .retrieve()
        .body(ProductDto.class);
```

Ở mức Java, hai dự án đều biết unitPrice là BigDecimal và updatedAt là Instant. Nhưng wire format còn phụ thuộc:

- Jackson version và các module đã đăng ký.
- ObjectMapper được Spring Boot tự cấu hình hay tự tạo.
- Naming strategy, inclusion rule và visibility.
- Annotation trên DTO, mix-in và custom serializer/deserializer.
- Module Java Time và cách ghi timestamp.
- Cấu hình enum, number, locale và timezone.
- HTTP message converter thực sự được endpoint sử dụng.

Ví dụ, provider có thể phát:

```json
{
  "id": "sku-42",
  "name": "Keyboard",
  "unitPrice": 49.90,
  "updatedAt": "2026-12-12T10:15:30Z"
}
```

Sau một thay đổi cấu hình, provider có thể phát:

```json
{
  "id": "sku-42",
  "name": "Keyboard",
  "unit_price": 49.90,
  "updated_at": 1797070530.000000000
}
```

Class Java có thể vẫn không thay đổi, nhưng tên field và cách biểu diễn thời gian đã khác. Nếu consumer vẫn mong đợi unitPrice và timestamp dạng chuỗi ISO-8601, integration có thể lỗi hoặc âm thầm hiểu sai dữ liệu.

**Wire contract là những gì thực sự được gửi/nhận qua giao thức. DTO chỉ là một cách biểu diễn trong code.**

## 3. Compile-time coupling che khuất consumer version cũ

Giả sử hai dự án cùng dùng api-models:2.0.0:

```text
product-provider
  -> api-models:2.0.0
  -> Jackson config A

checkout-consumer
  -> api-models:2.0.0
  -> Jackson config B
```

Trong môi trường phát triển, hai dự án có thể được nâng cấp cùng lúc. Nhưng production có thể đang chạy:

| Ứng dụng | Version triển khai | Thư viện DTO | Cấu hình wire |
|---|---|---|---|
| product-provider | provider-205 | api-models:2.0.0 | Jackson config A |
| checkout-consumer | checkout-108 | api-models:1.8.0 | Jackson config cũ |
| checkout-mobile | mobile-42 | Không dùng Java JAR; có model riêng | JSON decoder trên mobile |

Nếu provider thay đổi JSON dựa trên annotation mới trong api-models:2.0.0, consumer build mới có thể nhận đúng, nhưng checkout-108 và mobile app cũ vẫn có thể đọc response sai.

Một shared DTO làm nhóm dễ nghĩ rằng mọi consumer sẽ được cập nhật cùng lúc. Trên thực tế, mỗi consumer là một ứng dụng độc lập, có lịch build, release và rollout riêng. Mobile app còn có thể tồn tại nhiều tháng sau khi backend phát hành.

### Ba kiểu coupling cần phân biệt

| Kiểu coupling | Biểu hiện | Rủi ro |
|---|---|---|
| Source/API coupling | Consumer compile trực tiếp với class trong shared JAR | Thay đổi class có thể làm consumer build fail hoặc buộc nâng dependency |
| Serialization coupling | Hai bên dùng chung annotation/module/mapper assumptions | JSON có thể đổi dù method signature không đổi |
| Release coupling | Các dự án phải nâng cùng lúc để tương thích | Khó deploy độc lập, rollback phức tạp và tăng phạm vi sự cố |

Mục tiêu của contract testing là làm rõ release coupling ở ranh giới giao tiếp. Consumer cần kiểm tra dữ liệu mà nó thật sự nhận được, provider cần chứng minh dữ liệu mà nó thật sự phát ra.

## 4. Các thay đổi DTO thường làm wire format đổi

### 4.1. Đổi tên field bằng naming strategy

DTO có field unitPrice. Provider cấu hình PropertyNamingStrategies.SNAKE_CASE nên JSON trở thành unit_price. Consumer dùng mapper mặc định có thể vẫn map được nếu cũng dùng snake case; nhưng consumer cũ đang chờ camel case có thể không đọc được.

Điểm nguy hiểm là compile vẫn xanh vì tên field Java không đổi.

### 4.2. Thêm annotation hoặc mix-in

@JsonProperty("price") có thể đổi tên JSON property. @JsonIgnore có thể loại field khỏi response. Mix-in cấu hình ở một dự án có thể thay đổi serialization mà không cần sửa shared DTO.

### 4.3. Thay đổi inclusion của null/default

Provider đổi từ Include.ALWAYS sang Include.NON_NULL. Field null trước đây được gửi thành "description": null, nay biến mất hoàn toàn. Consumer có thể phân biệt null và missing để áp dụng default khác nhau.

### 4.4. Đổi enum serialization

Enum:

```java
public enum ProductStatus {
    IN_STOCK,
    BACKORDER,
    DISCONTINUED
}
```

Jackson mặc định thường serialize enum theo tên, nhưng cấu hình WRITE_ENUMS_USING_TO_STRING, JsonValue hoặc custom serializer có thể phát ra nhãn khác. Consumer dùng enum Java nghiêm ngặt có thể không nhận giá trị mới.

### 4.5. Đổi kiểu thời gian

Instant, OffsetDateTime và LocalDateTime biểu diễn thông tin thời gian khác nhau. Cùng một class DTO nhưng module Java Time, timestamp setting hoặc custom serializer có thể làm JSON chuyển từ chuỗi có offset sang số epoch hoặc chuỗi không có timezone.

### 4.6. Đổi số và độ chính xác

BigDecimal có thể được phát dưới dạng JSON number hoặc string tùy cấu hình. Scale, trailing zeros và cách làm tròn cũng có thể ảnh hưởng consumer. Nếu giá tiền bị serialize thành chuỗi trong khi consumer mong đợi number, DTO mapping có thể thất bại.

### 4.7. Đổi constructor/record/property visibility

Thay class mutable bằng record, đổi getter, field visibility hoặc annotation creator có thể ảnh hưởng deserialize. Một shared JAR có thể compile được ở cả hai dự án nhưng consumer runtime dùng Jackson module/version khác nên không khởi tạo DTO được.

| Thay đổi code/config | Wire format có thể thay đổi? | Compile có thể vẫn xanh? |
|---|---|---|
| Snake case naming strategy | Có, tên JSON key đổi | Có |
| JsonIgnore hoặc mix-in | Có, field biến mất | Có |
| NON_NULL inclusion | Có, field null biến mất | Có |
| Enum custom serializer | Có, giá trị enum đổi | Có |
| Java Time module/config | Có, timestamp đổi | Có |
| Jackson version/config | Có, hành vi mặc định hoặc module đổi | Có |
| Đổi DTO field type | Thường có | Có thể fail compile nếu source cùng nâng; consumer cũ vẫn có thể runtime fail |

## 5. Kiểm tra wire format thật tại provider boundary

Một unit test gọi objectMapper.writeValueAsString(dto) có ích, nhưng cần chắc chắn mapper đó chính là mapper được Spring HTTP endpoint sử dụng. Nếu controller đi qua một MappingJackson2HttpMessageConverter khác, test mapper riêng có thể không phản ánh response thật.

### Test serialization bằng Spring-configured ObjectMapper

```java
@SpringBootTest
class ProductJsonContractTest {
    @Autowired
    ObjectMapper objectMapper;

    @Test
    void serializesProductWithExpectedWireNames() throws Exception {
        ProductDto dto = new ProductDto(
                "sku-42",
                "Keyboard",
                new BigDecimal("49.90"),
                Instant.parse("2026-12-12T10:15:30Z")
        );

        JsonNode json = objectMapper.readTree(
                objectMapper.writeValueAsString(dto));

        assertTrue(json.has("unitPrice"));
        assertFalse(json.has("unit_price"));
        assertEquals("sku-42", json.path("id").asText());
    }
}
```

Test này kiểm tra mapper được inject trong Spring context. Nó vẫn chưa chứng minh toàn bộ HTTP response vì endpoint còn có thể áp dụng controller advice, response wrapper, converter hoặc header. Với contract testing, nên gửi request qua HTTP boundary hoặc MockMvc/WebTestClient đã cấu hình cùng ứng dụng.

### Test HTTP response qua Spring

Ví dụ với MockMvc:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ProductEndpointWireTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsProductUsingPublishedJsonNames() throws Exception {
        mockMvc.perform(get("/products/sku-42")
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.id").value("sku-42"))
            .andExpect(jsonPath("$.unitPrice").value(49.90))
            .andExpect(jsonPath("$.unit_price").doesNotExist());
    }
}
```

Test minh họa endpoint response; cần chuẩn bị fixture/provider state tương ứng và dependency import theo dự án. Với Pact provider verification chạy qua HTTP server cổng ngẫu nhiên, test sẽ kiểm tra cùng boundary bằng request được tạo từ Pact.

## 6. Consumer cần test response độc lập với shared DTO

Nếu consumer chỉ deserialize JSON vào cùng DTO class được provider dùng, test có thể vô tình tái sử dụng đúng giả định sai. Ví dụ cả hai dự án cùng nâng api-models và test với object Java được tạo trực tiếp, không có JSON serialization nào xảy ra.

Để kiểm tra wire format, consumer test nên nhận JSON qua HTTP client thật:

```java
ProductDto product = restClient.get()
        .uri("/products/{id}", id)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(ProductDto.class);

assertEquals("sku-42", product.id());
assertEquals(new BigDecimal("49.90"), product.unitPrice());
```

Trong Pact consumer test, mock server trả response JSON theo interaction; client production thực hiện request và Jackson của consumer deserialize. Nếu provider và consumer có Jackson configuration khác nhau, Pact vẫn giúp kiểm tra ranh giới HTTP thay vì chỉ so sánh object Java nội bộ.

### Vì sao không nên chỉ mock DTO?

Test sau đây không kiểm tra wire contract:

```java
when(productService.findProduct("sku-42"))
        .thenReturn(new ProductDto(
                "sku-42",
                "Keyboard",
                new BigDecimal("49.90"),
                Instant.now()
        ));

ProductDto result = controller.find("sku-42");
```

Nó chỉ xác nhận controller trả object Java. Nếu Jackson đổi key từ unitPrice sang unit_price, test vẫn có thể xanh. Cần test serialize/HTTP response hoặc contract verification để quan sát representation thực tế.

## 7. Pact: bảo vệ định dạng qua mạng giữa các dự án

Pact mô tả interaction mà consumer thực sự cần. Ví dụ consumer yêu cầu:

```java
@Pact(consumer = "checkout-consumer")
RequestResponsePact productDetails(PactDslWithProvider pact) {
    return pact
            .given("product sku-42 exists")
            .uponReceiving("a request for product details")
            .path("/products/sku-42")
            .method("GET")
            .headers(Map.of("Accept", "application/json"))
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                    .stringValue("id", "sku-42")
                    .stringType("name")
                    .decimalType("unitPrice", 49.90))
            .toPact();
}
```

Consumer test phải gọi client HTTP production với Pact mock server và assertion trên DTO/logic thực. Pact file ghi request/response interaction độc lập với việc provider và consumer có dùng chung JAR hay không.

Provider verification tải Pact từ Broker và chạy request vào Spring application thật. Nếu provider thay naming strategy làm response phát unit_price thay vì unitPrice, matcher của Pact có thể phát hiện mismatch.

### Đừng để matcher che khuất thay đổi

Nếu consumer phụ thuộc đúng key unitPrice, contract phải ràng buộc key đó. Không dùng matcher quá lỏng chỉ để chấp nhận mọi object JSON. Ngược lại, nếu consumer chỉ cần field có kiểu number và không phụ thuộc giá trị mẫu, matcher nên linh hoạt về giá trị nhưng vẫn kiểm tra key/type.

Pact bảo vệ những interaction đã mô tả. Nếu không có Pact nào yêu cầu updatedAt, provider đổi format timestamp có thể không bị phát hiện. Hãy thêm interaction/contract cho field khi consumer thật sự sử dụng nó.

### Versioning và deployment

Consumer version và provider version cần là định danh bất biến. Broker lưu Pact content, verification result và thông tin deployment/release. Provider phải verify Pact của các consumer versions đang deployed/released, không chỉ consumer build mới nhất trong workspace dùng shared DTO.

Trước deploy, can-i-deploy giúp hỏi liệu candidate version có tương thích với các phiên bản liên quan ở environment đích. Kết quả chỉ đáng tin khi Pact, verification và deployment metadata được publish đúng.

## 8. Spring Cloud Contract: contract và stub không phụ thuộc shared Java object

Với Spring Cloud Contract, provider có thể định nghĩa interaction bằng DSL, sinh provider tests và stub mappings. Contract mô tả JSON được gửi qua HTTP; consumer sử dụng stub artifact để test HTTP client.

Ví dụ Groovy DSL:

```groovy
Contract.make {
    name "product_details"
    request {
        method GET()
        urlPath("/products/sku-42")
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
            id: "sku-42",
            name: "Keyboard",
            unitPrice: 49.90
        )
    }
}
```

Contract chứa wire representation. Generated provider test gửi request tới ứng dụng Spring và so sánh response thực tế; stub mapping trả response theo contract cho consumer test. Cả hai phía đều đi qua HTTP/JSON, vì vậy có thể phát hiện khác biệt do Jackson và converter.

Nếu shared DTO JAR thay đổi annotation nhưng contract không đổi, provider generated test sẽ cho biết implementation có còn đáp ứng response đã cam kết hay không. Consumer stub test tiếp tục kiểm tra client với response contract đã được publish.

Không dùng stub test để kết luận provider implementation thật đúng. Cần generated provider test chạy trên ứng dụng thật trước khi publish stub artifact.

## 9. Shared DTO: khi nào hữu ích và khi nào gây rủi ro?

Không phải mọi thư viện DTO dùng chung đều sai. Chúng hữu ích khi có quy ước rõ ràng và versioning phù hợp. Rủi ro xuất hiện khi nhóm coi shared Java class là nguồn duy nhất của API contract và bỏ qua dữ liệu trên mạng.

### Có thể chia sẻ khi

- Các dự án cùng thuộc một release train và có thể nâng cấp có phối hợp.
- DTO là schema value object ổn định, ít annotation phụ thuộc runtime.
- Versioning artifact rõ ràng, immutable và có compatibility policy.
- Có contract tests xác minh wire format độc lập với compile-time types.
- Consumer vẫn kiểm thử với response JSON thật/stub, không chỉ tạo object DTO trực tiếp.

### Nên cân nhắc model riêng khi

- Provider và consumer phát hành độc lập với lịch khác nhau.
- Mobile/external consumers có vòng đời dài.
- Hai dự án cần biểu diễn cùng khái niệm theo cách khác nhau.
- Jackson configuration khác nhau hoặc annotation dùng cho một ứng dụng làm ảnh hưởng ứng dụng khác.
- Shared JAR kéo theo dependency graph nặng, xung đột Jackson/Spring hoặc ép nâng cấp không cần thiết.

Một cách thiết kế thường an toàn hơn là provider có response model nội bộ, consumer có request/response model riêng, còn wire contract được bảo vệ bằng Pact/OpenAPI/Spring Cloud Contract. Có thể chia sẻ schema/specification hoặc generated client theo version, nhưng không nhất thiết chia sẻ cùng class runtime.

| Phương án | Ưu điểm | Rủi ro/cái giá |
|---|---|---|
| Một DTO JAR dùng chung | Ít lặp class, refactor dễ nếu release đồng bộ | Coupling compile/runtime/release; annotation và Jackson có thể ảnh hưởng nhiều dự án |
| DTO riêng, contract chung | Mỗi ứng dụng kiểm soát mapping; contract mô tả wire format | Có mapping code và cần duy trì đồng bộ contract |
| Generated client từ OpenAPI | Giảm viết HTTP DTO/client thủ công | Generated model vẫn cần versioning; đặc tả có thể lệch implementation |
| Schema registry/message schema | Quản lý schema version và compatibility cho event/data | Không tự xác minh mọi hành vi nghiệp vụ hoặc HTTP interaction |

## 10. Kiểm tra Jackson configuration giữa nhiều dự án

Khi provider và consumer dùng chung DTO, hãy xem các điểm sau trong cấu hình thực tế:

| Cấu hình | Ảnh hưởng wire format | Câu hỏi cần kiểm tra |
|---|---|---|
| PropertyNamingStrategy | Tên JSON key | Camel case hay snake case? |
| JsonInclude | Field null/empty có được phát không | Missing khác null có quan trọng không? |
| JavaTimeModule | Biểu diễn date/time | Chuỗi ISO hay timestamp số? Có timezone không? |
| WRITE_DATES_AS_TIMESTAMPS | Timestamp number/array/string | Consumer parser có chấp nhận không? |
| WRITE_ENUMS_USING_TO_STRING | Giá trị enum | Tên enum hay label nghiệp vụ? |
| JsonProperty / mix-in | Tên và mapping property | Có khác giữa các service không? |
| FAIL_ON_UNKNOWN_PROPERTIES | Deserialize field mới | Consumer cũ có từ chối key lạ không? |
| Custom serializer/deserializer | Giá trị trên mạng | Có được đăng ký ở mọi application context không? |
| Number formatting | Number/string, precision | BigDecimal có giữ scale/precision mong muốn không? |

Đừng giả định Spring Boot mặc định giống nhau giữa hai dự án. Một dự án có thể tự khai báo ObjectMapper và vô tình bỏ các module/feature do auto-configuration đăng ký. Hãy test mapper được inject trong application context và test HTTP endpoint/client thực tế.

### Đặt cấu hình ở đâu?

Provider nên sở hữu quy tắc serialize response của chính nó. Consumer sở hữu quy tắc deserialize request/response mà nó dùng. Shared DTO không nên ép một bên phải dùng nguyên cấu hình Jackson của bên kia.

Nếu một field cần wire name cố định, annotation như JsonProperty("unitPrice") có thể giúp, nhưng vẫn phải xác minh qua HTTP boundary. Annotation không ngăn một custom serializer, mix-in hoặc converter khác thay đổi output.

## 11. Tích hợp nhiều dự án trong CI/CD

Một quy trình phù hợp có thể gồm:

1. Build api-models nếu dự án vẫn chia sẻ thư viện DTO; publish version immutable.
2. Build provider và chạy serialization/HTTP wire tests.
3. Chạy Pact provider verification hoặc Spring Cloud Contract generated tests.
4. Publish verification result và artifact/stub/spec theo version.
5. Build consumer với version DTO/client được pin rõ ràng.
6. Chạy consumer Pact tests với HTTP client thật hoặc SCC stub.
7. Kiểm tra các consumer versions đang deployed/released.
8. Gọi can-i-deploy trước khi deploy đúng artifact.
9. Record deployment sau khi rollout thành công.

```mermaid
flowchart TD
    A[Change DTO / Jackson config] --> B[Provider wire-format tests]
    B --> C[Provider contract verification]
    C --> D[Publish versioned evidence]
    E[Consumer build with pinned dependency] --> F[Consumer HTTP/Pact tests]
    F --> D
    D --> G[Pact Broker]
    G --> H[can-i-deploy for target environment]
    H --> I{Compatible?}
    I -->|Yes| J[Deploy exact artifact]
    I -->|No / Unknown| K[Block and investigate]
    J --> L[Record deployment]
```

Nếu shared DTO artifact thay đổi, không cần buộc tất cả dự án nâng cấp ngay trong cùng commit. Nhưng provider không được phát wire format mới trước khi các consumer đang hoạt động có thể đọc được hoặc có kế hoạch migration tương thích.

### Pin version và tránh dynamic dependency

Không dùng version động như latest hoặc + trong build release nếu cần tái lập chính xác. Consumer build nên pin phiên bản api-models hoặc generated client đã kiểm tra. Provider artifact, consumer artifact, Pact version và stub artifact cần ánh xạ được tới commit/build cụ thể.

Nếu CI tự resolve lại shared JAR trong lúc build, hai lần chạy cùng source có thể nhận các byte khác nhau. Điều này làm kết quả contract test khó truy vết và có thể khiến deployment khác với artifact đã xác minh.

## 12. Thay đổi DTO an toàn theo Expand–Migrate–Contract

Khi cần đổi wire format, dùng quy trình ba giai đoạn:

### Expand

- Provider bổ sung field/representation mới nhưng vẫn giữ field cũ.
- Provider wire tests xác nhận cả hai field xuất hiện đúng.
- Pact/SCC contract cũ và mới đều được provider verify.
- Consumer mới có thể bắt đầu đọc field mới nhưng chưa buộc consumer cũ nâng cấp.

### Migrate

- Consumer từng bước chuyển sang field mới.
- Mỗi consumer version chạy test với HTTP response/stub đúng contract.
- Broker ghi nhận consumer versions deployed/released.
- Theo dõi lỗi mapping và usage của field cũ.
- Provider tiếp tục giữ representation cũ trong suốt thời gian còn consumer phụ thuộc.

### Contract

- Xác nhận không còn consumer version được hỗ trợ dùng field cũ.
- Cập nhật selectors/retirement policy và tài liệu API.
- Xóa field cũ, bỏ contract cũ khỏi tập bắt buộc sau khi retirement được xác nhận.
- Chạy provider verification với các contract còn hiệu lực và gate trước deployment.

Không lấy việc mọi dự án compile với shared DTO mới làm điều kiện duy nhất để contract. Consumer có thể chưa được deploy, mobile app có thể chưa được cập nhật và external client có thể không nằm trong workspace Java.

## 13. Những lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Provider và consumer cùng DTO nhưng JSON key khác | Jackson naming strategy hoặc mix-in khác nhau | Lưu HTTP response thực, so sánh key và mapper config |
| Compile xanh nhưng consumer runtime lỗi mapping | Jackson/module/constructor khác version | Test deserialize bằng ObjectMapper trong consumer context |
| Test gọi controller xanh nhưng HTTP response sai | Test chỉ kiểm tra object Java | Gọi endpoint qua MockMvc/WebTestClient hoặc Pact |
| Consumer mới hoạt động, consumer cũ lỗi | Shared JAR nâng cấp cùng provider, consumer cũ chưa được xét | Verify Pact của consumer versions deployed/released |
| Field null biến mất sau nâng Spring Boot | JsonInclude hoặc auto-configuration thay đổi | Test missing/null semantics và response thực |
| Timestamp bị lệch giờ | Module/timezone/format thay đổi | Kiểm tra JSON raw, offset và parse thành Instant |
| Enum mới làm consumer cũ lỗi | Deserializer từ chối giá trị chưa biết | Thêm test enum unknown và kế hoạch compatibility |
| Stub test xanh nhưng provider response khác | Stub không được sinh từ contract hiện hành hoặc provider test chưa chạy | Chạy generated provider tests/verification |
| Consumer dùng nhầm shared JAR | Dynamic dependency hoặc cache build | Kiểm tra resolved dependency và artifact digest |
| Chỉ một project test fail sau đổi annotation | Annotation tác động serialization/deserialization khác nhau | Kiểm tra từng application context, không giả định mapper dùng chung |

Khi điều tra, lấy JSON request/response đã loại bỏ thông tin nhạy cảm, version provider/consumer, version shared JAR, Jackson version và cấu hình mapper. So sánh **wire payload** trước rồi mới xem class Java. Không chỉ diff source DTO và kết luận định dạng mạng không đổi.

## 14. Bài thực hành với ba dự án

Tạo hoặc dùng ba module:

- api-models chứa ProductDto.
- product-provider dùng DTO để trả response.
- checkout-consumer dùng DTO để nhận response.

Thực hiện:

1. Publish version api-models:1.0.0 và pin version này trong cả provider/consumer.
2. Tạo endpoint GET /products/sku-42 và kiểm tra JSON raw qua HTTP.
3. Viết consumer Pact test gọi client production qua Pact mock server.
4. Viết provider verification với Pact đã publish; xác nhận provider phát đúng key/type.
5. Thay Jackson naming strategy ở provider sang snake case nhưng giữ nguyên DTO Java; quan sát compile vẫn xanh nhưng wire test/verification phát hiện mismatch.
6. Thêm JsonInclude(NON_NULL) hoặc thay đổi Java Time module; kiểm tra khác biệt giữa null/missing và timestamp.
7. Nâng shared JAR trong provider nhưng giữ consumer version cũ trong ma trận; chứng minh vì sao test một workspace đồng bộ không đại diện production.
8. Khôi phục wire contract tương thích hoặc thực hiện Expand–Migrate–Contract với field mới.
9. Chạy consumer test bằng HTTP client thật và provider verification trên application context thật.
10. Ghi lại version của shared JAR, provider, consumer và Pact để có thể truy vết một response cụ thể.

### Bảng ghi nhận kết quả

| Thay đổi | Compile provider/consumer | Provider wire test | Consumer mapping test | Pact/provider verification |
|---|---|---|---|---|
| DTO không đổi, đổi naming strategy | Có thể PASS | Ghi PASS/FAIL | Ghi PASS/FAIL | Ghi PASS/FAIL |
| DTO thêm field optional | Có thể PASS | Kiểm tra JSON có field | Kiểm tra reader cũ | Xác minh contract cũ/mới |
| Jackson đổi timestamp format | Có thể PASS | Kiểm tra raw JSON | Parse bằng consumer mapper | Xác minh matcher/format |
| Consumer dùng shared JAR cũ | Có thể PASS | Provider dùng output mới | Kiểm tra DTO cũ | Verify Pact của consumer version cũ |

Không điền PASS chỉ vì cả hai dự án compile thành công. Các cột wire test, mapping test và contract verification phải phản ánh phép kiểm tra đã chạy trên đúng version.

## 15. Tiêu chí hoàn thành

Bạn nắm được chủ đề khi có thể giải thích:

- DTO dùng chung không phải wire contract; HTTP JSON là representation mà hai ứng dụng thực sự trao đổi.
- Jackson, Spring message converter, annotation, module và mapper config có thể đổi JSON dù class Java không đổi.
- Consumer/provider release độc lập nên shared JAR không chứng minh mọi consumer đã nâng version.
- Pact và Spring Cloud Contract kiểm tra interaction ở ranh giới mạng, trong khi compile-time checks chỉ kiểm tra code dependency.
- Wire tests cần dùng mapper/HTTP boundary thực tế của từng ứng dụng.
- Version hóa artifact, Pact/stub và deployment records giúp phát hiện mismatch giữa các dự án.
- Expand–Migrate–Contract cho phép đổi format mà vẫn hỗ trợ consumer cũ trong thời gian chuyển đổi.

**Điểm cốt lõi:** hãy kiểm tra những gì thực sự đi qua mạng. Shared DTO có thể giảm lặp code, nhưng không thay thế contract độc lập, wire-format tests và quản lý version của từng ứng dụng. Khi provider xác minh response thực tế, consumer kiểm tra bằng HTTP client thật và CI/CD theo dõi các consumer versions đang triển khai, thay đổi DTO hoặc Jackson sẽ không còn được xem là an toàn chỉ vì compiler không báo lỗi.
