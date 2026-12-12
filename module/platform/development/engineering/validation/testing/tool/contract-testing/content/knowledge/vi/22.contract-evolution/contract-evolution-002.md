# Thêm trường response và khả năng giải tuần tự của consumer

## Mục tiêu bài học

Một thay đổi response tưởng như an toàn — **thêm một trường JSON mới** — vẫn có thể làm consumer cũ ngừng hoạt động. Provider có thể trả thêm dữ liệu mà không xóa hoặc đổi tên trường hiện có, nhưng client Java/Spring có thể từ chối payload vì cấu hình giải tuần tự nghiêm ngặt, schema đóng, DTO không chấp nhận thuộc tính lạ hoặc logic xử lý dữ liệu không tương thích.

Bài học thuộc module **Thực hành tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract**. Sau bài này, bạn có thể:

- Giải thích vì sao thêm response field thường là thay đổi mở rộng nhưng không tự động an toàn với mọi consumer.
- Phân biệt **Pact matching**, **JSON deserialization**, **schema validation** và **business logic** của client.
- Kiểm tra hành vi của Jackson trong Java/Spring khi gặp thuộc tính JSON chưa biết.
- Thiết kế DTO và cấu hình mapper để consumer có mức độ dung nạp phù hợp.
- Viết consumer tests bằng Pact và các bài kiểm tra bổ sung để chứng minh client cũ chịu được trường mới.
- Dùng provider verification để bảo vệ consumer cũ và consumer mới trong quá trình triển khai.
- Thực hiện thay đổi theo trình tự **expand → migrate → contract**, tránh làm client đang chạy bị lỗi.
- Nhận diện trường hợp một field mới vẫn có thể gây lỗi do kiểu dữ liệu, nullability, enum, schema hoặc tác dụng phụ.

## 1. Tình huống: thêm field nhưng ứng dụng cũ không đọc được response

Giả sử Checkout là consumer và Pricing là provider. Phiên bản Checkout hiện tại chỉ dùng giá và tiền tệ:

~~~http
GET /api/v1/prices/sku-42 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

Pricing cần bổ sung số tiền giảm giá để Checkout mới hiển thị giá khuyến mãi:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "discountMinor": 20000,
  "currency": "VND"
}
~~~

Về mặt cấu trúc, provider đã **thêm** một thuộc tính. Các trường cũ vẫn còn, tên và kiểu không đổi. Nếu consumer bỏ qua thuộc tính chưa biết, response mới vẫn có thể được giải tuần tự thành DTO cũ và ứng dụng tiếp tục hoạt động.

Nhưng nếu consumer dùng JSON mapper hoặc schema validator yêu cầu **chỉ được xuất hiện các trường đã khai báo**, nó có thể từ chối response ngay khi thấy `discountMinor`. Khi đó:

- Consumer Pact cũ có thể vẫn PASS vì contract chỉ yêu cầu các trường cũ.
- Provider verification với Pact cũ có thể PASS vì response vẫn chứa các trường được yêu cầu.
- Ứng dụng consumer cũ ngoài production vẫn có thể ném lỗi deserialize khi nhận response thực tế có field mới.

Đây là điểm cần phân biệt: **Pact kiểm tra tương tác được mô tả trong contract; nó không tự kiểm tra mọi cấu hình parser và mọi phiên bản binary đang chạy ngoài đời.**

## 2. Bốn lớp quyết định một response có tương thích hay không

~~~mermaid
flowchart TD
    A["Pricing gửi JSON response"] --> B["HTTP client nhận bytes"]
    B --> C["JSON parser / deserializer"]
    C --> D["Schema validation (nếu có)"]
    D --> E["DTO / domain model"]
    E --> F["Business logic của Checkout"]
    G["Pact contract + matching rules"] -. "So khớp response tại provider verification" .-> A
    H["Consumer compatibility tests"] -. "Kiểm tra parser và client thực" .-> C
~~~

Có ít nhất bốn lớp độc lập:

| Lớp | Câu hỏi | Ví dụ lỗi |
| --- | --- | --- |
| **Pact matching** | Provider response có thỏa các kỳ vọng được ghi trong Pact không? | Thiếu `priceMinor`, đổi kiểu `currency` |
| **Deserialization** | Parser có chuyển JSON thành DTO được không? | `UnrecognizedPropertyException` với field lạ |
| **Schema validation** | Payload có đúng schema mà client áp dụng không? | JSON Schema đặt `additionalProperties: false` |
| **Business logic** | Client có xử lý dữ liệu sau khi parse đúng không? | Field mới làm thay đổi nhánh tính giá hoặc hiển thị |

Một bài test chỉ xác minh một lớp không thể tự chứng minh các lớp còn lại. Ví dụ Pact provider verification PASS không đảm bảo consumer có thể parse mọi response mới; ObjectMapper test PASS cũng không đảm bảo provider thật đang trả đúng dữ liệu.

## 3. Pact xử lý field bổ sung như thế nào?

Trong một Pact HTTP interaction, consumer mô tả những trường mà nó phụ thuộc trong response. Với JSON object, matching thông thường tập trung vào các key được mô tả trong expected body. **Các key bổ sung trong actual response thường được chấp nhận**, trừ khi contract, matcher, plugin hoặc schema validation bổ sung ràng buộc khác.

Ví dụ consumer Pact cũ:

~~~java
@Pact(consumer = "checkout", provider = "pricing")
RequestResponsePact readsPrice(PactDslWithProvider builder) {
    return builder
        .given("sku-42 has a VND price")
        .uponReceiving("checkout reads the current price")
        .path("/api/v1/prices/sku-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "sku-42")
            .numberType("priceMinor", 199000)
            .stringValue("currency", "VND"))
        .toPact();
}
~~~

Consumer này không yêu cầu `discountMinor`. Khi provider thêm field đó, provider verification với Pact cũ thường vẫn PASS nếu các field được mô tả vẫn khớp và không có rule khác cấm field bổ sung.

Điều này hữu ích: provider không cần buộc tất cả consumer nâng cấp cùng lúc chỉ vì response được mở rộng.

Tuy nhiên, có hai giới hạn:

1. **Pact không tự chạy binary consumer cũ.** Provider verifier gọi provider và so khớp response với contract.
2. **Pact không tự biết parser của consumer có strict hay không.** Nếu consumer Pact test dùng response mẫu cũ không chứa `discountMinor`, test đó chưa kiểm tra khả năng parse payload mới.

Vì vậy, thêm field cần được đánh giá cả ở provider contract và ở consumer deserialization.

### 3.1. Không biến Pact thành phép so sánh JSON toàn cục

Nếu consumer chỉ phụ thuộc `sku`, `priceMinor` và `currency`, hãy mô tả đúng những field đó. Tránh tạo contract yêu cầu chính xác toàn bộ response khi các field khác không có ý nghĩa với consumer; điều đó khiến thay đổi mở rộng vô hại cũng bị chặn.

Ngược lại, nếu consumer thực sự phụ thuộc vào `discountMinor`, field này phải xuất hiện trong Pact của consumer mới với matcher phù hợp. Không thể chỉ thêm field vào DTO rồi cho rằng provider đã được kiểm tra.

### 3.2. Khi nào field bổ sung có thể bị từ chối?

Các tình huống có thể làm provider verification hoặc consumer runtime thất bại:

- Contract hoặc plugin áp dụng schema đóng, cấm thuộc tính ngoài danh sách.
- JSON Schema được dùng trong consumer đặt `additionalProperties: false`.
- Consumer chạy validator nghiêm ngặt trước khi deserialize.
- Consumer bật `FAIL_ON_UNKNOWN_PROPERTIES`.
- Parser tùy chỉnh hoặc thư viện mapping từ chối field không được khai báo.
- Response được ký, hash hoặc so sánh byte/canonical JSON theo cách mà field mới làm thay đổi nội dung.
- Gateway, proxy hoặc adapter trung gian có schema riêng và từ chối payload mới.

Do đó, câu “thêm field luôn backward compatible” chỉ đúng khi **toàn bộ consumer liên quan chấp nhận cấu trúc mở rộng đó**.

## 4. Jackson trong Java/Spring: unknown property là gì?

Khi Jackson đọc JSON, nó tìm cách ánh xạ từng key vào property, setter, constructor parameter hoặc field của Java class. Một key không có nơi nhận được gọi là **unknown property** đối với kiểu đích.

Ví dụ DTO cũ:

~~~java
public record PriceResponse(
    String sku,
    long priceMinor,
    String currency
) {}
~~~

Payload mới:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "discountMinor": 20000,
  "currency": "VND"
}
~~~

DTO không có thành phần `discountMinor`. Kết quả phụ thuộc cấu hình Jackson và cách DTO được tạo.

### 4.1. Cấu hình strict

Một ObjectMapper độc lập của Jackson thường bật `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` theo mặc định. Với cấu hình này, parser có thể ném `UnrecognizedPropertyException`:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();

assertThrows(
    UnrecognizedPropertyException.class,
    () -> strictMapper.readValue(jsonWithDiscount, PriceResponse.class)
);
~~~

Đây là lựa chọn phù hợp nếu client muốn phát hiện mọi thay đổi payload ngoài schema đã khai báo. Nhưng nó làm tăng độ nhạy với **field bổ sung** và cần phối hợp versioning chặt chẽ.

### 4.2. Cấu hình tolerant

Có thể cấu hình mapper bỏ qua thuộc tính không biết:

~~~java
ObjectMapper tolerantMapper = JsonMapper.builder()
    .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();

PriceResponse response =
    tolerantMapper.readValue(jsonWithDiscount, PriceResponse.class);

assertEquals("sku-42", response.sku());
assertEquals(199000L, response.priceMinor());
assertEquals("VND", response.currency());
~~~

Khi đó `discountMinor` không được lưu trong DTO cũ, nhưng response vẫn giải tuần tự thành công. Consumer cũ tiếp tục sử dụng các trường mà nó hiểu.

Một cách giới hạn phạm vi theo DTO là:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public record PriceResponse(
    String sku,
    long priceMinor,
    String currency
) {}
~~~

Annotation này thể hiện rõ ý định: DTO chấp nhận và bỏ qua field không được khai báo. Cần kiểm tra phiên bản Jackson đang dùng có hỗ trợ kiểu DTO/record tương ứng và annotation được áp dụng đúng trên đường giải tuần tự thực tế.

### 4.3. Spring Boot có thể cấu hình khác ObjectMapper mặc định

Không nên suy luận cấu hình ứng dụng Spring Boot từ hành vi của `new ObjectMapper()` trong một unit test riêng. Spring Boot có thể tự cấu hình ObjectMapper và các Jackson feature theo property, customizer hoặc bean do ứng dụng khai báo. Một số cấu hình mặc định của Spring Boot thường cho phép bỏ qua unknown properties, nhưng dự án có thể đã bật strict mode lại.

Vì vậy:

- Test bằng **ObjectMapper thực sự được inject** trong consumer application context.
- Kiểm tra custom `Jackson2ObjectMapperBuilderCustomizer`, module và `ObjectMapper` bean.
- Kiểm tra `MappingJackson2HttpMessageConverter` hoặc HTTP client converter mà ứng dụng đang sử dụng.
- Nếu dùng `RestClient`, `WebClient` hoặc Feign, xác minh codec/converter thực tế; không giả định mọi client dùng cùng mapper.
- Nếu dùng Kotlin, Jackson Kotlin module, record, Lombok hoặc constructor-based DTO, test đúng kiểu dữ liệu production.

Một unit test tự tạo mapper tolerant không chứng minh client thực cũng tolerant nếu client đang dùng một mapper khác.

## 5. Thiết kế DTO và chính sách unknown fields

Có ba chiến lược thường gặp.

### 5.1. Cho phép bỏ qua field lạ

Dùng khi API muốn hỗ trợ tiến hóa theo hướng thêm field mà consumer cũ vẫn hoạt động:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public record PriceResponse(
    String sku,
    long priceMinor,
    String currency
) {}
~~~

**Ưu điểm:**

- Consumer không phải cập nhật chỉ vì provider thêm field.
- Client ít phụ thuộc vào các chi tiết response mà nó không sử dụng.
- Phù hợp với API JSON có chính sách mở rộng additive.

**Đổi lại:**

- Field mới có thể bị bỏ qua âm thầm.
- Nếu provider đổi nhầm tên field mà consumer cần, parser tolerant không báo lỗi; field cũ có thể trở thành null/0 hoặc không được ánh xạ.
- Không phù hợp nếu client phải từ chối mọi payload ngoài schema vì yêu cầu an toàn, quy định hoặc integrity.

Do đó, tolerant deserialization cần đi cùng contract tests và validation cho **các field consumer thực sự phụ thuộc**.

### 5.2. Strict ở cấp DTO hoặc API

Có thể giữ strict mode khi payload phải tuân thủ schema đóng, chẳng hạn một giao thức nội bộ có version hóa rõ ràng hoặc dữ liệu tài chính cần kiểm soát chặt.

Nếu chọn cách này, thêm field là một thay đổi cần phối hợp. Có thể phải:

1. Tạo endpoint hoặc API version mới.
2. Dùng content negotiation/version header.
3. Chỉ gửi field mới cho consumer đã khai báo hỗ trợ.
4. Đợi consumer nâng cấp trước khi thay đổi schema.
5. Duy trì response cũ trong thời gian chuyển đổi.

Strict mode không sai; rủi ro nằm ở việc **không biết consumer đang dùng strict mode** nhưng vẫn triển khai additive change như thể mọi client đều tolerant.

### 5.3. Thu nhận field mở có kiểm soát

Nếu consumer cần giữ lại field chưa biết để forward hoặc audit, có thể dùng `@JsonAnySetter`/`@JsonAnyGetter`:

~~~java
public class ExtensiblePriceResponse {
    private String sku;
    private long priceMinor;
    private String currency;
    private final Map<String, JsonNode> extensions = new HashMap<>();

    @JsonAnySetter
    void captureUnknown(String name, JsonNode value) {
        extensions.put(name, value);
    }

    @JsonAnyGetter
    Map<String, JsonNode> extensions() {
        return extensions;
    }

    // Getter/setter cho các field chính được lược bỏ.
}
~~~

Cách này không đơn giản là “bỏ qua”: nó **lưu lại** các thuộc tính chưa biết. Chỉ dùng khi có nhu cầu rõ ràng, vì dữ liệu mở có thể chứa thông tin nhạy cảm, kích thước lớn hoặc nội dung không được tin cậy. Cần giới hạn kích thước, kiểm soát logging và xác định field nào được phép forward.

## 6. Các trường hợp additive nhưng vẫn có thể phá consumer

Thêm field là thay đổi mở rộng ở cấp object, nhưng nhiều chi tiết khác có thể làm nó trở nên không tương thích.

| Thay đổi đi kèm field mới | Rủi ro | Cách bảo vệ |
| --- | --- | --- |
| Field mới là object lồng nhau rất lớn | Tăng payload, timeout hoặc memory | Giới hạn kích thước, test payload và hiệu năng |
| Field mới chứa dữ liệu nhạy cảm | Client cũ có thể log/cache toàn bộ response | Review data exposure, masking và quyền truy cập |
| Field mới là enum value mà client cũ không biết | Enum deserialization hoặc switch logic có thể lỗi | Enum fallback/unknown handling và test giá trị mới |
| Field cũ bị đổi tên đồng thời | Consumer cũ mất field đang dùng | Giữ field cũ trong giai đoạn migrate |
| Field mới là bắt buộc ở schema strict | Client cũ không có schema cập nhật | Version schema hoặc triển khai schema trước |
| Field cũ vẫn có nhưng đổi ngữ nghĩa | Client parse được nhưng xử lý sai | Contract expectation và business tests |
| Field mới xuất hiện với null | DTO non-null/validation có thể thất bại | Thống nhất omitted/null/default semantics |
| Field mới đổi kiểu giữa các response | Parser có thể thất bại theo một số dữ liệu | Kiểu ổn định, matcher và boundary tests |
| Field mới làm đổi format JSON ký số | Signature/canonicalization mismatch | Version hóa payload/signature contract |
| Field mới kích hoạt logic tự động trong client | Hành vi thay đổi dù parser chấp nhận | Feature flag, explicit opt-in và consumer tests |

### 6.1. Unknown field khác unknown enum value

Ví dụ DTO cũ có:

~~~java
public enum DeliveryStatus {
    READY,
    SHIPPED
}
~~~

Provider thêm giá trị `RETURNED` cho một field `deliveryStatus` đã tồn tại. Đây không còn là unknown **property**; nó là unknown **enum value** của một property đã biết. Bật bỏ qua unknown properties không nhất thiết giải quyết được trường hợp này.

Consumer có thể:

- Ném lỗi khi Jackson không ánh xạ được enum value.
- Ánh xạ sang fallback nếu cấu hình `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE` và enum có `@JsonEnumDefaultValue`.
- Dùng `String` và tự xử lý giá trị chưa biết.
- Vẫn parse được nhưng business logic có switch không xử lý nhánh mới.

Hãy test riêng enum evolution; không coi tolerant property parsing là bảo đảm cho mọi thay đổi response.

### 6.2. Omitted, null và default không giống nhau

Với Java:

- Field `long` bị thiếu có thể nhận giá trị mặc định `0` trong một số kiểu binding.
- Field `Long` có thể là `null`.
- Field được gửi rõ `null` có thể đi qua nhánh xử lý khác với field bị bỏ qua.
- Constructor validation hoặc Bean Validation có thể từ chối cả hai trường hợp.
- Kotlin non-null property và constructor parameter có thể có quy tắc khác tùy module/cấu hình Jackson.

Ví dụ:

~~~json
{ "sku": "sku-42", "priceMinor": 199000 }
~~~

khác với:

~~~json
{ "sku": "sku-42", "priceMinor": 199000, "discountMinor": null }
~~~

và khác với:

~~~json
{ "sku": "sku-42", "priceMinor": 199000, "discountMinor": 0 }
~~~

Khi thiết kế field mới, thống nhất rõ:

- Field có thể vắng mặt không?
- Field có thể null không?
- `0` mang nghĩa “không có giảm giá” hay là giá trị hợp lệ?
- Consumer cũ có bỏ qua được không?
- Consumer mới cần phân biệt omitted và null không?

## 7. JSON Schema và OpenAPI: response object mở hay đóng?

Một schema JSON có thể cho phép field bổ sung hoặc cấm chúng. Ví dụ schema đóng:

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string" },
    "priceMinor": { "type": "integer" },
    "currency": { "type": "string" }
  },
  "required": ["sku", "priceMinor", "currency"],
  "additionalProperties": false
}
~~~

Nếu consumer validate response bằng schema này, `discountMinor` có thể bị từ chối. Trong JSON Schema, khi không khai báo `additionalProperties`, hành vi mặc định cho phép các thuộc tính chưa được liệt kê; nhưng schema, validator hoặc OpenAPI tooling có thể áp dụng quy tắc riêng.

Đối với một API có chủ đích hỗ trợ additive response evolution:

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string" },
    "priceMinor": { "type": "integer" },
    "discountMinor": { "type": "integer" },
    "currency": { "type": "string" }
  },
  "required": ["sku", "priceMinor", "currency"],
  "additionalProperties": true
}
~~~

Điểm cần nhớ:

- **Schema của provider** mô tả payload provider có thể phát.
- **Schema/validator của consumer** mô tả payload consumer chấp nhận.
- **Pact** mô tả những tương tác mà consumer thực sự cần và provider phải đáp ứng.
- Ba nguồn này cần thống nhất, nhưng không tự động đồng bộ nếu team duy trì riêng.

Không chỉ cập nhật OpenAPI phía provider rồi giả định consumer đã cập nhật schema của mình. Nếu consumer cũ có schema đóng, cần biết điều đó trước khi phát hành response có field mới.

## 8. Thiết kế consumer test để bắt lỗi deserialize

Một consumer Pact test thông thường tạo mock response theo contract. Nếu contract cũ không có `discountMinor`, test đó có thể không đưa field mới vào payload. Cần thêm **bài kiểm tra forward-compatibility** chạy trên deserializer/client thật.

### 8.1. Test trực tiếp ObjectMapper của ứng dụng

Ví dụ dùng ObjectMapper được Spring inject:

~~~java
@SpringBootTest
class PriceResponseDeserializationTest {

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void oldDtoCanReadResponseWithAnAdditionalField()
            throws Exception {
        String payload = """
            {
              "sku": "sku-42",
              "priceMinor": 199000,
              "discountMinor": 20000,
              "currency": "VND"
            }
            """;

        PriceResponse response =
            objectMapper.readValue(payload, PriceResponse.class);

        assertEquals("sku-42", response.sku());
        assertEquals(199000L, response.priceMinor());
        assertEquals("VND", response.currency());
    }
}
~~~

Đây là ví dụ test; cần DTO và Jackson configuration của ứng dụng. Nếu test này FAIL với `UnrecognizedPropertyException`, consumer chưa chấp nhận payload mở rộng. Không nên chỉ sửa test bằng một mapper riêng; cần thay đổi cấu hình hoặc DTO mà HTTP client production thực sự dùng.

### 8.2. Test qua HTTP client adapter

ObjectMapper test kiểm tra parser, nhưng adapter có thể dùng converter khác. Với `RestTemplate`, `RestClient`, `WebClient` hoặc Feign, hãy gửi payload mới qua HTTP test server như MockWebServer/WireMock và gọi **client production**.

Ví dụ luồng:

~~~text
Mock HTTP server:
  GET /api/v1/prices/sku-42
  -> response JSON có discountMinor

Checkout's actual PricingClient:
  gọi endpoint test server
  deserialize bằng converter production

Assertions:
  client không ném lỗi
  sku, priceMinor, currency vẫn đúng
  consumer cũ không cần đọc discountMinor
~~~

Nếu client có retry/error decoder, test cần xác nhận lỗi deserialize không bị hiểu nhầm thành lỗi network có thể retry mãi.

### 8.3. Test strict mode có chủ đích

Nếu team quyết định consumer phải strict, viết test thể hiện hành vi đó và đưa nó vào quy trình phối hợp version:

~~~java
@Test
void strictConsumerRejectsUnregisteredFields() {
    assertThrows(
        UnrecognizedPropertyException.class,
        () -> strictObjectMapper.readValue(
            responseWithDiscount,
            PriceResponse.class
        )
    );
}
~~~

Kết quả này không phải test “xấu”. Nó là **bằng chứng rằng thêm field có thể phá consumer này**. Khi đó provider cần version hóa response, gửi field theo negotiated capability, hoặc chờ consumer nâng cấp trước khi bật field.

## 9. Consumer Pact và provider verification khi thêm field

### 9.1. Consumer cũ

Pact cũ mô tả:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

Pact consumer test gọi client thật với mock server response chỉ chứa các field mà client đang dùng. Nó chứng minh client sử dụng đúng response **được mô tả trong Pact**, nhưng chưa chứng minh khả năng giải tuần tự khi có key mới.

Bổ sung forward-compatibility test bằng payload chứa `discountMinor` như phần trước.

### 9.2. Provider mới

Pricing trả:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "discountMinor": 20000,
  "currency": "VND"
}
~~~

Provider verification với Pact cũ kiểm tra các field cũ. Nếu matching rules không cấm field bổ sung, verification có thể PASS. Đó là bằng chứng rằng Pricing vẫn đáp ứng những gì consumer cũ mô tả.

### 9.3. Consumer mới thực sự dùng field mới

Khi Checkout mới cần hiển thị giảm giá, Pact mới phải mô tả `discountMinor`:

~~~java
.body(new PactDslJsonBody()
    .stringValue("sku", "sku-42")
    .numberType("priceMinor", 199000)
    .numberType("discountMinor", 20000)
    .stringValue("currency", "VND"))
~~~

Provider verification với Pact mới sẽ FAIL nếu Pricing chưa trả field hoặc trả kiểu không tương thích. Sau khi provider bổ sung field, Pact mới có thể PASS.

**Bằng chứng cần có gồm cả hai phía:**

| Kiểm tra | Điều được chứng minh |
| --- | --- |
| Consumer cũ Pact | Các field cũ vẫn được cung cấp |
| Consumer cũ deserialization test với field mới | Parser/client cũ chịu được response mở rộng |
| Provider verify Pact cũ | Provider mới vẫn đáp ứng consumer cũ |
| Consumer mới Pact | Client mới thực sự phụ thuộc field mới theo contract |
| Provider verify Pact mới | Provider mới đáp ứng kỳ vọng mới |
| Business tests | Giá trị và quy tắc tính discount đúng |

Không một kiểm tra đơn lẻ nào thay thế tất cả các dòng trên.

## 10. Chiến lược triển khai expand → migrate → contract

Một thay đổi an toàn nên được chia thành các giai đoạn.

~~~mermaid
flowchart TD
    A["Hiện trạng: consumer cũ chỉ biết field priceMinor"] --> B["Expand: provider thêm discountMinor, giữ field cũ"]
    B --> C["Verify Pact cũ + test deserialize consumer cũ"]
    C --> D["Deploy provider mở rộng"]
    D --> E["Migrate: consumer mới đọc discountMinor"]
    E --> F["Publish Pact mới và verify provider"]
    F --> G["Theo dõi version consumer còn sử dụng field cũ"]
    G --> H{"Tất cả consumer liên quan đã migrate/hết hỗ trợ?"}
    H -- "Chưa" --> G
    H -- "Rồi" --> I["Contract: xem xét bỏ field priceMinor"]
    I --> J["Verify toàn bộ Pact còn hiệu lực và can-i-deploy"]
~~~

### Giai đoạn 1 — Expand provider

- Thêm field mới, giữ nguyên field cũ.
- Giữ nguyên tên, kiểu và ngữ nghĩa của các field cũ.
- Đảm bảo consumer cũ tolerant với field mới hoặc có một cách version hóa nếu consumer strict.
- Chạy provider verification với tất cả Pact còn cần hỗ trợ.
- Chạy deserialization tests của các consumer quan trọng.

### Giai đoạn 2 — Migrate consumer

- Cập nhật DTO và business logic của consumer mới.
- Thêm Pact interaction/matcher cho field mới nếu client phụ thuộc vào nó.
- Chạy test client thật qua payload chứa field mới.
- Publish Pact với consumer version bất biến.
- Chạy provider verification cho Pact mới.
- Rollout theo kênh và theo dõi các version còn dùng field cũ.

### Giai đoạn 3 — Contract field cũ

Chỉ xem xét bỏ `priceMinor` khi:

- Các consumer còn triển khai hoặc còn được hỗ trợ đã chuyển sang `discountMinor`/`unitPriceMinor` theo đúng nghĩa mới.
- Release/deployment records phản ánh vòng đời consumer.
- Provider verification không còn Pact nào yêu cầu field cũ trong tập phải phục vụ.
- Các đối tác/SDK bên ngoài đã được thông báo và có bằng chứng migration.
- Candidate bỏ field cũ đã được verify với những Pact vẫn phải hỗ trợ.
- Deploy gate kiểm tra đúng environment và version.

Không xóa field cũ chỉ vì branch main của consumer đã đổi. Binary cũ có thể vẫn đang được sử dụng.

## 11. Khi nào cần version hóa API thay vì chỉ thêm field?

Nếu consumer strict không thể thay đổi ngay, có thể chọn:

### 11.1. Endpoint version mới

~~~http
GET /api/v1/prices/sku-42
~~~

Response v1 giữ schema cũ.

~~~http
GET /api/v2/prices/sku-42
~~~

Response v2 có field mới hoặc cấu trúc mới.

Ưu điểm là ranh giới rõ, consumer tự chọn version. Đổi lại, provider phải duy trì hai contract và hai đường hỗ trợ trong thời gian chuyển đổi.

### 11.2. Content negotiation hoặc capability

Consumer có thể gửi header biểu thị khả năng:

~~~http
GET /api/prices/sku-42 HTTP/1.1
Accept: application/vnd.example.price-v2+json
~~~

Hoặc dùng một capability header đã được thiết kế rõ. Provider chỉ gửi field/shape mới khi consumer yêu cầu. Cách này yêu cầu định nghĩa fallback, cache key theo header, gateway và observability; không tự thêm header ngẫu nhiên mà không có contract.

### 11.3. Feature flag hoặc staged exposure

Provider có thể bật field mới theo consumer identity, tenant hoặc rollout flag. Phải đảm bảo phân quyền và tránh rò dữ liệu giữa tenant. Contract tests cần kiểm tra cả response cũ và mới theo điều kiện đã công bố.

Version hóa không phải lúc nào cũng cần thiết cho một field additive. Nó phù hợp khi **không thể bảo đảm consumer cũ chấp nhận payload mới** hoặc khi thay đổi ngữ nghĩa lớn hơn việc bổ sung một thuộc tính.

## 12. Các định dạng khác: không áp dụng máy móc quy tắc JSON

Bài học dùng JSON/Jackson vì đây là trường hợp phổ biến trong Spring REST, nhưng các định dạng khác có quy tắc riêng.

| Định dạng | Hành vi thường gặp khi thêm field | Điều cần kiểm tra |
| --- | --- | --- |
| JSON + Jackson | Phụ thuộc FAIL_ON_UNKNOWN_PROPERTIES, annotation và converter | ObjectMapper thực tế, DTO, schema validator |
| JSON + Gson | Thường bỏ qua field không ánh xạ khi deserialize mặc định | Type adapters, custom deserializer và null handling |
| Protobuf binary | Field mới với field number mới thường có thể được client cũ bỏ qua theo wire format | Field number, reserved fields, scalar default/presence, enum và generated code |
| Avro | Schema evolution phụ thuộc writer/reader schema và default | Compatibility policy của schema registry |
| XML | Parser/binder phụ thuộc cấu hình và schema | XSD, unknown element, namespace, strict validation |
| GraphQL | Client query thường chỉ nhận các field được yêu cầu; schema evolution có quy tắc riêng | Query validation, deprecation và generated client |
| CSV/fixed-width | Thêm cột có thể làm lệch parser theo vị trí | Header handling, column mapping và format version |

Không kết luận rằng “Protobuf luôn backward compatible” chỉ vì thêm field mới. Dùng field number mới, không tái sử dụng số đã xóa, xem xét reserved, enum evolution, oneof, JSON mapping và generated client version. Tương tự, thêm element XML có thể bị XSD strict từ chối.

Pact contract và plugin cần phù hợp với transport/content type đang được kiểm tra. Một JSON Pact không tự chứng minh Protobuf decoder của consumer cũ tương thích.

## 13. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Provider verification Pact cũ PASS nhưng consumer cũ lỗi runtime | Consumer deserializer strict với unknown field | Test actual client với payload mới; đổi policy hoặc version hóa |
| Unit test ObjectMapper PASS nhưng HTTP client lỗi | Client dùng converter/ObjectMapper khác | Test qua HTTP adapter production |
| DTO không lỗi nhưng discountMinor luôn null | Field name mismatch, naming strategy hoặc property access | Kiểm tra JSON property mapping và generated DTO |
| Consumer mới parse được nhưng hiển thị discount sai | Business logic hoặc đơn vị tiền không thống nhất | Unit tests, exact expectations và semantics |
| Chỉ một số consumer version lỗi | Một version có schema/mapper khác | Matrix theo binary version và Pact/compatibility test |
| Spring Boot local PASS nhưng production FAIL | Customizer/profile/converter khác môi trường | Kiểm tra ObjectMapper trong profile tương ứng |
| Thêm field làm tăng response latency | Payload lớn hoặc client xử lý cây JSON quá nặng | Đo payload, memory và latency; cân nhắc lazy/separate resource |
| Field null làm client lỗi | DTO non-null/constructor validation | Thống nhất null/omitted/default semantics |
| Unknown enum value gây lỗi dù đã ignore unknown property | Enum value không phải unknown object key | Enum fallback hoặc string-based tolerant handling |
| Pact mới PASS nhưng consumer không đọc được field | Consumer Pact test không dùng client/parser thật hoặc matcher không đúng | Test consumer thực, kiểm tra field mapping |
| Consumer cũ không lỗi trong test nhưng crash ở production | Test payload không có field mới | Thêm forward-compatibility fixture đúng response mới |
| Thêm field chứa dữ liệu nhạy cảm bị lộ | Coi additive schema là vô hại về bảo mật | Review data classification, response authorization và logging |

## 14. Checklist review trước khi thêm response field

### Phía provider

- [ ] Field mới có tên, kiểu, đơn vị và semantics rõ ràng.
- [ ] Không đổi/xóa field cũ trong cùng thay đổi nếu chưa có kế hoạch migrate.
- [ ] Giá trị null, omitted, default và zero được định nghĩa.
- [ ] Response không vô tình tiết lộ dữ liệu nhạy cảm cho consumer cũ.
- [ ] Payload size và latency không tăng ngoài giới hạn.
- [ ] Provider Pact verification chạy với các consumer versions liên quan.
- [ ] Pact mới của consumer sử dụng field mới được verify.
- [ ] Provider state tạo dữ liệu ổn định và có test logic cho giá trị mới.

### Phía consumer

- [ ] Xác định parser thực tế: Jackson, Gson, Protobuf, XML hay custom codec.
- [ ] Kiểm tra unknown-field policy của client production.
- [ ] Kiểm tra schema validator và additionalProperties.
- [ ] Test DTO cũ với response chứa field mới.
- [ ] Test qua HTTP/RPC client thực, không chỉ một ObjectMapper tự tạo.
- [ ] Kiểm tra enum, nullability, constructor và validation.
- [ ] Business logic vẫn hoạt động khi field mới bị bỏ qua.
- [ ] Consumer mới có Pact mô tả field nó thực sự dùng.

### Phía CI/CD và vận hành

- [ ] Publish Pact theo consumer version bất biến.
- [ ] Provider verification kết quả gắn đúng provider version.
- [ ] Không chỉ kiểm tra Pact mới nhất; giữ consumer cũ còn triển khai/hỗ trợ trong selectors.
- [ ] Có kế hoạch rollout provider trước consumer khi consumer mới cần field.
- [ ] Có theo dõi lỗi deserialize sau khi deploy.
- [ ] Không bỏ field cũ trước khi mọi consumer liên quan đã migrate hoặc hết hỗ trợ hợp lệ.
- [ ] can-i-deploy đánh giá đúng môi trường đích.

## 15. Bài tập thực hành

Bạn có một Pricing API Spring Boot. Consumer Checkout cũ dùng DTO:

~~~java
public record PriceResponse(
    String sku,
    long priceMinor,
    String currency
) {}
~~~

Provider muốn thêm:

~~~json
{
  "discountMinor": 20000
}
~~~

### Phần A — Tái hiện strict deserialization

1. Tạo một ObjectMapper strict với FAIL_ON_UNKNOWN_PROPERTIES bật.
2. Giải tuần tự response có discountMinor; ghi nhận exception.
3. Tạo DTO hoặc mapper tolerant, giải tuần tự cùng payload và xác minh các field cũ vẫn giữ đúng giá trị.
4. So sánh với ObjectMapper được inject trong Spring Boot context của consumer.
5. Xác định client HTTP production có đang dùng chính ObjectMapper đó không.

### Phần B — Contract tests

6. Viết Pact consumer interaction cũ chỉ mô tả sku, priceMinor, currency.
7. Provider thêm discountMinor, giữ các trường cũ; chạy provider verification với Pact cũ.
8. Viết forward-compatibility test cho client cũ bằng payload thật có field mới.
9. Tạo consumer version mới đọc discountMinor, cập nhật Pact để yêu cầu field này.
10. Cố ý cho provider bỏ field mới hoặc trả sai kiểu; xác nhận Pact provider verification phát hiện.

### Phần C — Evolution và rollout

11. Đề xuất thứ tự triển khai provider/consumer cho cả trường hợp consumer tolerant và strict.
12. Thiết kế expand → migrate → contract, xác định điều kiện bỏ field cũ.
13. Thử thêm enum value mới và giải thích vì sao ignore unknown JSON property chưa đủ.
14. Tạo schema JSON đóng với additionalProperties: false, sau đó chuyển sang schema mở và giải thích ảnh hưởng.
15. Đề xuất metrics/log để phát hiện lỗi deserialize trên các version consumer cũ sau rollout.

**Tiêu chí đạt:** giải thích được vì sao provider Pact cũ có thể PASS nhưng client cũ vẫn lỗi deserialize, chứng minh được hành vi của ObjectMapper/converter production, có Pact mới bảo vệ field mới, và xây dựng được kế hoạch tiến hóa response không phá các consumer còn hỗ trợ.

## Tổng kết

**Thêm một response field chỉ an toàn khi consumer thực sự có thể chấp nhận payload mở rộng.** Pact matching thường cho phép field bổ sung ngoài những field consumer mô tả, nhưng Pact không tự chạy parser của mọi consumer binary. Trong Java/Spring, cần kiểm tra ObjectMapper và HTTP converter thực tế, unknown-property policy, schema validation, DTO, enum và nullability. Kết hợp Pact cũ/mới, forward-compatibility deserialization tests và chiến lược expand → migrate → contract giúp provider bổ sung dữ liệu mà vẫn bảo vệ consumer đang triển khai. Nếu một consumer phải strict, hãy phối hợp version hóa hoặc capability rõ ràng thay vì giả định mọi field bổ sung đều tương thích.
