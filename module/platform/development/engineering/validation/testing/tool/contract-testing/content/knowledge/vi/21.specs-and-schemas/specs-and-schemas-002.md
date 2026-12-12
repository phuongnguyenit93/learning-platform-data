# Kiểm tra request và response thực tế theo đặc tả

Một API có OpenAPI document hợp lệ chưa có nghĩa implementation đang chạy tuân thủ đặc tả. File OpenAPI có thể mô tả đúng endpoint, nhưng controller vẫn trả sai status; client có thể gửi thiếu header; JSON serializer có thể biến number thành string; gateway có thể đổi path hoặc loại bỏ query parameter. Vì vậy, kiểm tra đặc tả phải quan sát **request và response thực sự được truyền qua ranh giới HTTP**, rồi đối chiếu chúng với quy tắc đã công bố.

Trong Java/Spring, có thể kết hợp OpenAPI, JSON Schema, Spring Cloud Contract (SCC), Pact và các HTTP test tools để thực hiện việc này. Mỗi công cụ trả lời một câu hỏi khác nhau: schema validation kiểm tra message có đúng cấu trúc và constraints không; contract tests kiểm tra interaction consumer cần có được provider đáp ứng không; integration tests kiểm tra các thành phần thực tế có phối hợp đúng trong một môi trường cụ thể không.

Bài thuộc chương **Đặc tả và lược đồ** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Module thực hành tự động hóa contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions tới provider verification, stub generation, cô lập dữ liệu, quản lý phiên bản và CI/CD. Bài này tập trung vào cách biến đặc tả thành kiểm tra có thể chạy trên HTTP message thật và lưu bằng chứng theo version.

**Mục tiêu:** đọc đúng request/response requirements từ OpenAPI; kiểm tra method, URL, headers, query, body, status và response schema; phân biệt lỗi serialization với mismatch nghiệp vụ; chạy kiểm tra ở consumer/provider boundary; kiểm soát giới hạn của schema validation; và đưa kết quả vào CI/CD.

## 1. Đặc tả là nguồn quy tắc, traffic là dữ liệu cần kiểm tra

OpenAPI mô tả API ở mức giao tiếp: paths, operations, parameters, request bodies, responses, schemas, security schemes và content types. JSON Schema mô tả cấu trúc dữ liệu và constraints của JSON. Chúng có thể xác định những điều như:

- Request body bắt buộc có field `sku` dạng string.
- `quantity` là integer trong khoảng 1 đến 100.
- Header `Content-Type` phải chỉ ra JSON.
- Response thành công có status 201 và media type JSON.
- Response body có `quoteId`, `amount` và `currency`.
- Field có thể optional, nullable, có pattern, enum hoặc giới hạn độ dài.

Nhưng đặc tả chỉ là **mô tả kỳ vọng**. Để biết implementation có tuân thủ hay không, cần lấy message từ một lần thực thi và kiểm tra message đó.

```mermaid
flowchart LR
    S[OpenAPI / JSON Schema] --> R[Rules for request and response]
    T[Actual HTTP exchange] --> Q[Capture request and response]
    R --> V[Validator]
    Q --> V
    V --> D{Conforms?}
    D -->|Yes| P[Schema conformance evidence]
    D -->|No| F[Violation report]
    P --> C[Contract / release evidence]
```

Một kết quả validator PASS chứng minh message nằm trong phạm vi schema đã kiểm tra. Nó không tự chứng minh provider có business behavior đúng, mọi consumer đều tương thích hoặc phiên bản đó đã deployed an toàn.

## 2. Phân biệt OpenAPI, JSON Schema và contract testing

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| OpenAPI | API có operation, parameters, request/response và security requirements nào? | `POST /v1/quotes` trả 201 |
| JSON Schema | JSON instance có đúng type, required fields và constraints không? | `quantity` là integer từ 1 đến 100 |
| Consumer contract test | Consumer thực sự gửi interaction nào và cần response ra sao? | Checkout gửi SKU-42, đọc amount |
| Provider verification | Provider implementation có đáp ứng interaction/expectation đó không? | Pricing trả đúng status và body |
| Integration test | Các thành phần trong test environment phối hợp ra sao? | Gateway, auth, database và service cùng hoạt động |

OpenAPI có thể bao gồm JSON Schema cho request/response models, nhưng hai khái niệm không đồng nhất. OpenAPI còn mô tả operation, parameters, responses, security và media types. Contract testing thường tập trung vào tập interactions mà consumer thật sự sử dụng, có thể hẹp hơn toàn bộ schema.

### 2.1. Vì sao cần kiểm tra cả hai chiều?

Nếu chỉ validate request, có thể biết client gửi đúng body nhưng không biết provider trả sai response. Nếu chỉ validate response, có thể bỏ qua client gửi query/header sai mà server tình cờ vẫn trả 200.

Trong một exchange, nên kiểm tra:

1. Request method/path/query/header/body.
2. Response status/header/body.
3. Correlation giữa operation được gọi và response thực tế.
4. Version của spec và application build.
5. Validator/report có chạy trên đúng traffic hay không.

## 3. Ví dụ API và OpenAPI contract

Giả sử `checkout-service` gọi `pricing-service` để tạo báo giá. OpenAPI operation cần mô tả request và response đủ cụ thể.

```yaml
openapi: 3.1.0
info:
  title: Pricing API
  version: 1.0.0
paths:
  /v1/quotes:
    post:
      operationId: createQuote
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required:
                - sku
                - quantity
              properties:
                sku:
                  type: string
                  minLength: 1
                quantity:
                  type: integer
                  minimum: 1
                  maximum: 100
      responses:
        "201":
          description: Quote created
          content:
            application/json:
              schema:
                type: object
                required:
                  - quoteId
                  - amount
                  - currency
                properties:
                  quoteId:
                    type: string
                    format: uuid
                  amount:
                    type: integer
                    minimum: 0
                  currency:
                    type: string
                    pattern: "^[A-Z]{3}$"
        "400":
          description: Invalid request
```

Đây là fragment rút gọn. API thực tế cần mô tả servers, security, headers, error schemas, examples, reusable components và response codes đã thống nhất. OpenAPI 3.1 dựa trên JSON Schema hiện đại; OpenAPI 3.0 có khác biệt về nullable và schema keywords, nên validator phải hỗ trợ đúng dialect.

### 3.1. Đặc tả phải thể hiện đúng consumer-visible behavior

Nếu consumer cần phân biệt 400 với 404, không mô tả chung “4xx error”. Nếu `amount` được serialize là integer, không khai báo chung là number rồi bỏ qua scale/precision mà client phụ thuộc. Nếu header tenant bắt buộc, phải đưa vào parameters/security scheme đúng cách.

Đặc tả quá lỏng sẽ cho phép response sai lọt qua; quá chặt có thể khóa provider vào những field nội bộ consumer không cần. Mức chặt phải xuất phát từ behavior và compatibility policy.

## 4. Thu thập request/response thực tế ở đâu?

| Điểm thu thập | Quan sát được | Giới hạn |
|---|---|---|
| Consumer HTTP client test | Request client tạo và response nhận từ mock/stub/provider | Mock server không chứng minh provider thật |
| Provider integration test | Request gửi vào provider và response provider trả | Chỉ bao phủ test environment/state |
| API gateway test | Message trước hoặc sau gateway theo vị trí capture | Phải rõ capture ở phía nào của gateway |
| End-to-end test | Exchange qua nhiều thành phần thật trong test environment | Khó cô lập, chậm, khó định vị lỗi |
| Production traffic sampling | Message đã chạy production | Cần privacy/security controls và redaction |

Với contract testing, thường ưu tiên consumer client test và provider verification. Consumer test bắt lỗi request serialization; provider verification bắt lỗi response implementation. Gateway/E2E tests bổ sung khi routing, auth hoặc transformation nằm ngoài phạm vi unit-level contract test.

### 4.1. Capture phải đúng boundary

Nếu test capture object Java trước khi Jackson serialize, bạn chỉ kiểm tra DTO state, chưa kiểm tra JSON bytes/headers thực tế. Nếu dùng MockMvc, bạn quan sát HTTP request/response trong mock servlet environment. Nếu dùng random-port server, request đi qua network stack của embedded server. Mức độ thực tế khác nhau; report nên ghi rõ test mode.

Đối với consumer adapter, nên gọi chính client production (RestClient, WebClient hoặc Feign) và capture request tại HTTP boundary. Đối với provider, gửi request qua endpoint thực tế của Spring application rồi kiểm tra raw status, headers và response body.

## 5. Kiểm tra request line, path và method

Method/path định danh operation. Một request có JSON body đúng nhưng gửi nhầm PUT thay vì POST vẫn không tuân thủ đặc tả.

Các lỗi thường gặp:

- Sai HTTP method.
- Thiếu hoặc thừa path segment.
- Sai version prefix như `/v1` thành `/v2`.
- Path parameter chưa URL-encode.
- Dùng trailing slash khác với routing rule.
- Gọi nhầm base URL hoặc service discovery target.

Ví dụ gửi request bằng RestAssured:

```java
given()
    .baseUri(pricingBaseUrl)
    .contentType(ContentType.JSON)
    .body(new CreateQuoteRequest("SKU-42", 2))
.when()
    .post("/v1/quotes")
.then()
    .statusCode(201);
```

Đoạn này cho thấy cách gửi request, nhưng nếu mục tiêu là kiểm tra adapter production thì nên gọi method của adapter thay vì tự dựng request trong test. Sau đó capture request đã phát ra hoặc dùng validator filter ở client boundary.

### 5.1. Operation resolution

Validator cần biết request tương ứng operation nào trong OpenAPI. Nó thường dựa vào method và path template, ví dụ `/v1/items/{itemId}`. Nếu path thực tế là `/v1/items/A%2FB`, validator phải match theo semantics URL đúng, không tự thay đổi URI trước khi xác định operation.

Khi hai paths có thể match mơ hồ, sửa spec/path design hoặc cấu hình resolver rõ ràng. Không chọn operation theo tên test case rồi bỏ qua path thật.

## 6. Kiểm tra query parameters và encoding

Đặc tả có thể khai báo query parameter bắt buộc, optional, enum, format và serialization style. Những trường hợp cần kiểm tra:

- Parameter bị thiếu.
- Giá trị rỗng so với không xuất hiện.
- Parameter lặp nhiều lần.
- Dấu cách, Unicode, dấu cộng, dấu phần trăm.
- Mảng được serialize thành repeated keys hay comma-separated value.
- Giá trị boolean/number được serialize thành text đúng quy ước.

Ví dụ:

```http
GET /v1/items?tag=clearance&tag=fragile&page=2
```

Nếu contract quy định `tag` là array serialized bằng repeated parameters, client phải gửi hai key. `tag=clearance,fragile` có thể không tương đương.

### 6.1. Không validate query bằng cách chỉ nhìn DTO

Một DTO có `List<String> tags` không chứng minh HTTP serializer đã tạo đúng query string. Hãy capture URI thực tế, kiểm tra encoding và so với OpenAPI parameter serialization rules.

## 7. Kiểm tra headers và content negotiation

Headers có thể ảnh hưởng trực tiếp đến operation:

- `Content-Type` mô tả định dạng request body.
- `Accept` mô tả response media types consumer chấp nhận.
- Authorization/cookie mang security credentials.
- Correlation ID, tenant ID hoặc idempotency key có thể là contract-relevant headers.
- Header versioning có thể chọn representation khác.

Ví dụ client gửi JSON nhưng thiếu `Content-Type`; provider có thể trả 415. Hoặc `Accept: application/xml` khiến provider trả representation không được consumer parse.

Không đưa mọi header transport/internal vào contract. Chỉ ràng buộc header có ý nghĩa với consumer hoặc policy API. Tránh ghi token thật trong test report và payload capture.

### 7.1. Header names và value comparison

HTTP header names không phân biệt chữ hoa/chữ thường, nhưng value semantics tùy header. Validator cần tuân thủ HTTP rules thay vì so sánh raw header map như chuỗi tùy tiện. Với Content-Type, có thể có parameters như charset; test nên xác định mức chính xác cần thiết.

## 8. Kiểm tra request body theo schema

Với JSON request, validator có thể kiểm tra:

- JSON syntax hợp lệ.
- Object/array đúng cấu trúc.
- Required fields có mặt.
- Type đúng: string, integer, number, boolean, array, object.
- Enum, pattern, min/max, length, format.
- Nested object và array item.
- Additional properties theo policy.

Request hợp lệ:

```json
{
  "sku": "SKU-42",
  "quantity": 2
}
```

Các request sai cần được test:

```json
{
  "sku": "SKU-42",
  "quantity": "2"
}
```

```json
{
  "sku": "SKU-42",
  "quantity": 0
}
```

```json
{
  "sku": "SKU-42"
}
```

Ba trường hợp lần lượt sai type, vi phạm minimum và thiếu required field. Đặc tả có thể yêu cầu provider trả 400 với error schema cụ thể; chỉ xác nhận validator phát hiện invalid chưa đủ chứng minh error response cũng đúng.

### 8.1. Required khác nullable và empty

Ba trạng thái cần phân biệt:

- Field không xuất hiện.
- Field xuất hiện với giá trị null.
- Field xuất hiện với giá trị rỗng như `""`, `[]` hoặc `{}`.

Trong JSON Schema, `required` chỉ bắt buộc property xuất hiện. Muốn cấm null, type/schema phải không cho null. Muốn cấm string rỗng, thêm `minLength`. Muốn cấm array rỗng, thêm `minItems`. Không suy diễn các điều kiện này từ required.

## 9. Kiểm tra response status và headers

Response validation phải bắt đầu từ status code, vì cùng body nhưng status khác có thể mang semantics khác:

- 200: request thành công với response representation.
- 201: resource được tạo; có thể kèm Location.
- 202: đã nhận để xử lý bất đồng bộ, chưa hoàn tất.
- 204: thành công nhưng không có response body.
- 400: request không hợp lệ.
- 401/403: xác thực/ủy quyền.
- 404: resource không tìm thấy.
- 409: xung đột trạng thái.
- 422: dữ liệu hiểu được nhưng không xử lý được theo quy tắc.
- 429: giới hạn tần suất.
- 5xx: lỗi phía server.

Danh sách chỉ là ví dụ HTTP phổ biến; API contract cần chọn status theo semantics operation. Không validate body 201 nếu operation thực tế trả 204, và không cho phép mọi 2xx nếu consumer phân biệt 201 với 202.

Response headers cũng có thể là một phần hợp đồng: Content-Type, Location, ETag, Cache-Control, Retry-After hoặc correlation ID. Kiểm tra những header consumer thực sự sử dụng và những header bắt buộc theo API policy.

## 10. Kiểm tra response body và nested schemas

Ví dụ response:

```json
{
  "quoteId": "9d7f0c2e-3a2b-4f1c-8d5e-1a2b3c4d5e6f",
  "amount": 250000,
  "currency": "VND",
  "items": [
    {
      "sku": "SKU-42",
      "quantity": 2
    }
  ]
}
```

Schema có thể xác định:

- `quoteId` là UUID string.
- `amount` là integer không âm.
- `currency` là chuỗi mã tiền tệ ba chữ cái.
- `items` là array; mỗi phần tử có sku và quantity.
- `quantity` là integer dương.
- Các fields khác có thể optional hoặc bị cấm theo policy.

Nếu validator chỉ kiểm tra response có phải JSON object, hầu hết lỗi contract sẽ lọt qua. Cần dùng schema tương ứng với status và media type đã thực sự trả.

### 10.1. Response không có body

Với 204, không được yêu cầu JSON body nếu OpenAPI không khai báo. Với 304, response thường không có representation body. Validator phải chọn response definition theo status và xử lý body absence đúng semantics.

## 11. Dùng JSON Schema validator đúng dialect

OpenAPI 3.0 và 3.1 có khác biệt quan trọng trong schema model. Ví dụ OpenAPI 3.0 có keyword `nullable`; OpenAPI 3.1 theo JSON Schema 2020-12 semantics và biểu diễn null qua type union. Một JSON Schema validator thuần có thể không hiểu toàn bộ OpenAPI operation semantics; ngược lại OpenAPI validator phải biết dialect/schema location đang được dùng.

Trong Java, có thể chọn:

- OpenAPI request/response validator tích hợp với RestAssured hoặc Spring MockMvc.
- JSON Schema validator như NetworkNT khi cần validate JSON instance với schema đã trích xuất/định nghĩa riêng.
- Contract verification của SCC/Pact để kiểm tra interaction thực tế.
- OpenAPI parser để load và resolve references, components, parameters và response definitions.

Không lấy schema fragment từ OpenAPI rồi đưa vào validator không tương thích dialect, đặc biệt khi có `$ref`, `oneOf`, `anyOf`, discriminator, nullable hoặc format assertions.

### 11.1. Format có thể chỉ là annotation nếu validator không bật assertion

Các format như uuid, date, date-time, email đôi khi được xử lý theo cấu hình validator. Một số validator chỉ coi format là annotation hoặc hỗ trợ subset. Nếu API phụ thuộc format chặt, cấu hình format assertions hoặc thêm test cụ thể; đừng nghĩ cứ khai báo format: uuid là mọi runtime validator tự kiểm tra.
## 12. Kiểm tra response theo status-specific schema

OpenAPI cho phép mỗi response status có schema riêng. Đừng lấy schema của 200 áp dụng cho mọi kết quả. Ví dụ pricing API có:

```yaml
responses:
  "201":
    description: Quote created
    content:
      application/json:
        schema:
          $ref: "#/components/schemas/Quote"
  "400":
    description: Invalid request
    content:
      application/problem+json:
        schema:
          $ref: "#/components/schemas/Problem"
  "404":
    description: SKU not found
    content:
      application/problem+json:
        schema:
          $ref: "#/components/schemas/Problem"
```

Khi provider trả 404, validator phải chọn response 404 và media type problem+json. Nếu test chỉ validate body theo Quote schema, lỗi có thể bị báo sai nguyên nhân.

### 12.1. Content-Type là một phần lựa chọn schema

Cùng một status có thể trả nhiều media types. Validator cần chọn schema theo Content-Type thực tế, xử lý parameters hợp lệ và báo lỗi nếu provider trả media type không được đặc tả. Không tự parse mọi response thành JSON nếu server trả plain text hoặc không có body.

## 13. Cài validator ở consumer và provider

Có hai điểm dùng validator phổ biến:

**Ở consumer:** capture request trước khi gửi và response sau khi nhận. Mục tiêu là xác minh client serialization/deserialization và assumptions của consumer theo OpenAPI. Nếu response đến từ stub, kết quả chỉ nói consumer xử lý representation stub; nó không chứng minh provider thật tuân thủ.

**Ở provider:** gửi request vào application đang chạy trong test context, capture response thực tế và validate theo OpenAPI. Mục tiêu là phát hiện controller, serializer, exception handler hoặc security configuration tạo message khác spec.

Ví dụ kiến trúc provider test:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingOpenApiConformanceTest {

    @LocalServerPort
    int port;

    @Test
    void createsQuoteResponseConformingToOpenApi() {
        Response response =
            given()
                .baseUri("http://localhost")
                .port(port)
                .contentType("application/json")
                .body(Map.of("sku", "SKU-42", "quantity", 2))
            .when()
                .post("/v1/quotes");

        // Validate actual request/response against the pinned OpenAPI document.
        // Assert the operation, status, headers and response schema.
    }
}
```

Đây là skeleton để làm rõ điểm capture. Trong project thật, gắn OpenAPI validation filter/library phù hợp vào RestAssured hoặc dùng validator service đã cấu hình; phần comment phải được thay bằng lời gọi validator thực tế. Không được báo test PASS nếu chỉ gửi request và không thực hiện validation.

### 13.1. Consumer-side capture

Nếu dùng RestClient/WebClient, có thể cài interceptor/filter để capture method, URI, headers và body bytes trước khi gửi; capture status, headers và body bytes sau khi nhận. Cần buffer body đúng cách vì response stream thường chỉ đọc được một lần. Đảm bảo instrumentation không làm thay đổi request, content length, encoding hoặc stream semantics.

## 14. Ví dụ OpenAPI validation trong Java

Một thiết kế dễ kiểm thử là bọc thư viện OpenAPI validator sau interface riêng:

```java
public interface ApiMessageValidator {
    ValidationReport validateRequest(
        String method,
        URI uri,
        HttpHeaders headers,
        byte[] body
    );

    ValidationReport validateResponse(
        String method,
        URI uri,
        int status,
        HttpHeaders headers,
        byte[] body
    );
}
```

Implementation sẽ load một OpenAPI document đã pin, resolve operation từ method/path, chọn request/response schema và trả report có violation locations. Interface này là **abstraction của ứng dụng**, không phải API chuẩn có sẵn của một thư viện cụ thể.

Một test có thể dùng validator:

```java
ValidationReport report = validator.validateResponse(
    "POST",
    URI.create("/v1/quotes"),
    response.statusCode(),
    response.headers(),
    response.body()
);

assertThat(report.isValid())
    .as(report.describeViolations())
    .isTrue();
```

Lợi ích là test không lặp logic chọn schema. Nhưng implementation cần kiểm thử riêng: references resolution, path templating, media type, status selection, schema dialect và format assertions.

### 14.1. Validator không nên sửa message

Validator phải quan sát message nguyên bản và báo violations. Nếu nó tự trim string, thêm header, ép "2" thành số 2 hoặc loại bỏ unknown fields trước khi validate, nó đã che lỗi serialization. Normalization chỉ được áp dụng nếu đặc tả/HTTP semantics cho phép, ví dụ header name case-insensitivity hoặc URI normalization đúng chuẩn.

## 15. Kết hợp OpenAPI với Spring Cloud Contract

SCC có thể sinh provider tests từ contract DSL và stub mappings cho consumer. OpenAPI validator có thể bổ sung một góc nhìn rộng hơn: message thực tế có phù hợp API description không?

Hai lớp có thể bổ trợ:

- SCC interaction test: xác minh một interaction cụ thể consumer cần, có request/response expectations.
- OpenAPI conformance: xác minh message phù hợp operation/schema công bố.
- Provider integration test: xác minh Spring application thật tạo message qua HTTP boundary.

Ví dụ: SCC contract chỉ kiểm tra checkout dùng field sku, quantity và amount. OpenAPI schema còn có constraints về currency pattern, nested items hoặc error response. Validator có thể phát hiện provider trả currency sai format dù SCC contract hiện tại chưa assert field đó.

Không nên tạo hai nguồn sự thật mâu thuẫn. Nếu SCC contract và OpenAPI spec mô tả cùng operation nhưng khác status/body, cần quy trình đồng bộ/review và xác định artifact nào canonical cho từng mục đích.

## 16. Kết hợp OpenAPI với Pact

Pact tập trung vào interactions mà consumer thực sự thực thi và publish. OpenAPI thường mô tả API surface rộng hơn. Có thể dùng cả hai:

- OpenAPI kiểm tra API conformance tổng thể theo operation/schema đã công bố.
- Pact bảo vệ consumer-specific expectations và compatibility giữa consumer/provider versions.
- Pact Broker quản lý pact content, verification results và deployment records.
- OpenAPI document version được gắn với provider build để biết schema nào đã được validate.

Pact PASS không tự chứng minh mọi response field đều phù hợp toàn bộ OpenAPI schema; nó chứng minh interactions/matchers trong pact được provider đáp ứng. Ngược lại, OpenAPI schema PASS không chứng minh consumer-specific behavior hoặc provider/consumer version pair đã được verify.

## 17. Strictness: additionalProperties, unknown fields và compatibility

Schema có thể cho phép hoặc cấm properties không được khai báo. Ví dụ:

```yaml
type: object
additionalProperties: false
properties:
  quoteId:
    type: string
  amount:
    type: integer
```

Nếu provider thêm `debugLabel`, strict schema có thể báo invalid. Điều này có thể phù hợp với request payload mà provider muốn reject unknown fields, nhưng response schema thường cần cân nhắc forward compatibility: consumer cũ có thể bỏ qua field mới.

Một policy thực dụng:

- Request schema: strictness dựa trên cách provider xử lý unknown input và security requirements.
- Response schema: cân nhắc cho phép additive fields nếu consumer phải tolerant với response mở rộng.
- Contract consumer-specific: chỉ assert field consumer cần, tránh phụ thuộc field nội bộ.
- Security-sensitive object: cấm field ngoài danh sách khi unknown input có thể gây mass assignment hoặc data leakage.

Không có một giá trị additionalProperties phù hợp mọi schema. Quyết định cần nhất quán với versioning/compatibility policy.

### 17.1. Required field mới có thể breaking

Thêm optional response field thường tương thích hơn thêm required request field. Nhưng nếu consumer strict deserializer, ngay cả response field mới cũng có thể gây lỗi. Hãy test client thực và các consumer versions cần hỗ trợ; đừng suy tương thích chỉ từ thay đổi schema.

## 18. Dynamic values, timestamps và format matching

Response thực tế thường có UUID, timestamp, trace ID hoặc giá trị được tính. Nếu so sánh exact payload với fixture cố định, test có thể fail dù behavior đúng.

Dùng schema constraints phù hợp:

- UUID: format hoặc pattern theo policy.
- Timestamp: date-time với timezone/offset hợp lệ.
- Amount: numeric type, precision/range phù hợp.
- ID: string pattern/length.
- Dynamic fields không được consumer dùng: không cần assert exact value.

Nhưng format validator có thể không bật assertions; cần xác nhận. Đặc tả cũng phải định nghĩa timezone semantics, precision, units và whether value nullable. Chỉ kiểm tra “là string” không đủ nếu consumer parse date-time.

### 18.1. Fixed clock vẫn hữu ích

Nếu response có expiresAt hoặc createdAt, provider tests nên inject Clock cố định để kiểm tra boundary semantics như expiration trước/sau thời điểm hiện tại. Schema validation xác nhận format; business assertion xác nhận thời điểm có đúng quy tắc. Hai việc bổ sung nhau.

## 19. Security và dữ liệu nhạy cảm trong message capture

Request/response thực tế có thể chứa bearer tokens, cookies, email, địa chỉ hoặc dữ liệu tài chính. Không ghi raw payload vào report/CI logs một cách mặc định.

Nên:

- Redact Authorization, Cookie, Set-Cookie và fields nhạy cảm.
- Dùng synthetic test data.
- Giới hạn quyền đọc reports/artifacts.
- Giữ raw payload chỉ khi cần debug và theo retention policy.
- Không gửi dữ liệu production vào public validator hoặc third-party endpoint không được phê duyệt.
- Giữ hash/correlation metadata khi cần truy vết mà không lưu giá trị bí mật.

Redaction phải diễn ra ở nơi lưu log/report; validator cần kiểm tra đúng message trước redaction. Nếu redaction trước validation làm mất required fields, kết quả không còn là conformance check đầy đủ.

## 20. Negative tests: chứng minh validator bắt được lỗi

Một validator chỉ có test PASS với payload hợp lệ chưa chứng minh nó phát hiện vi phạm. Tạo test cho những lỗi dự kiến:

| Mutation | Vi phạm mong đợi |
|---|---|
| Đổi quantity từ integer thành string | Type mismatch |
| Bỏ sku | Required property missing |
| quantity = 0 | Minimum constraint |
| Currency = "vnd" | Pattern/enum mismatch nếu schema yêu cầu uppercase |
| Response status 200 thay 201 | Response status not declared/expected |
| Content-Type thành text/plain | Unsupported media type |
| Thiếu Location nếu operation yêu cầu | Required response header missing |
| Trả body cho 204 | Response body không phù hợp semantics/definition |
| Thêm unknown field khi schema cấm | Additional property violation |

Negative tests nên chứng minh validator trả violation có path/keyword dễ hiểu, không chỉ throw một exception chung. Ví dụ report cần chỉ ra `response.body.amount` expected integer but was string.

### 20.1. Không biến negative request thành test thành công chỉ vì validator báo lỗi

Trong test suite conformance, có thể assert validator phát hiện invalid fixture. Trong provider behavior suite, gửi request invalid và assert provider trả error response theo spec. Đây là hai mệnh đề khác nhau: validator nhận diện message sai; provider xử lý input sai theo quy tắc.

## 21. CI/CD: pin spec, chạy validator và lưu bằng chứng

Pipeline nên version hóa OpenAPI document cùng provider code hoặc tham chiếu một artifact spec immutable. Trình tự gợi ý:

```mermaid
flowchart TD
    A[Checkout commit] --> B[Resolve pinned OpenAPI spec]
    B --> C[Build provider and consumer test contexts]
    C --> D[Capture actual HTTP requests/responses]
    D --> E[Validate operation and schemas]
    E --> F{Conformance}
    F -->|Fail| G[Report violations and block gate]
    F -->|Pass| H[Store reports with build identity]
    H --> I[Run SCC/Pact verification gates]
    I --> J[Compatibility and deployment decision]
```

Metadata nên lưu:

```text
Application: pricing-service
Application version: P-204
Git commit: immutable SHA
OpenAPI document version/digest: 1.0.0 / checksum
Validator implementation/version: pinned
OpenAPI dialect: 3.1.0
Test target: random-port provider
Operations validated: createQuote, getQuote
Request/response count: actual executed count
Result: PASS or FAIL
Report: CI artifact reference
```

Nếu OpenAPI document lấy từ repository khác, lưu artifact coordinate/digest để có thể tái hiện. Không dùng URL trỏ tới spec mutable mà không ghi revision.

### 21.1. Chỉ PASS khi validator thật sự chạy

Một pipeline có thể xanh dù validator bị tắt qua profile, test filter loại bỏ suite, hoặc request không match operation nên validation bị skip. Hãy kiểm tra test count, operation count, skipped count và report. Nếu không có operation match, kết quả nên là validation error/UNKNOWN tùy policy, không phải PASS mặc định.

## 22. Chẩn đoán các mismatch phổ biến

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| Request body sai type | Serializer/DTO mapping không đúng | Capture raw JSON bytes |
| Required field bị thiếu | Null omission hoặc mapper config | So sánh serialized body với schema |
| Query bị gộp sai | Array serialization style không khớp | Capture raw URI |
| 415 Unsupported Media Type | Content-Type sai hoặc thiếu | Capture request headers |
| Provider trả 200 thay 201 | Controller/exception mapping sai | Kiểm tra operation response definitions |
| Response có field thêm bị reject | additionalProperties strict | Review compatibility policy |
| UUID/date-time không bị phát hiện sai | Format assertion chưa bật | Kiểm tra validator dialect/config |
| 404 bị validate bằng success schema | Response selector sai | Chọn schema theo status thực |
| OpenAPI references không resolve | Relative URI/base path hoặc parser config | Kiểm tra document root và references |
| Test pass dù không có request | Suite skip hoặc assertion không được gọi | Kiểm tra executed test/operation count |
| Local và CI khác nhau | Spec version hoặc validator version khác | Pin artifact và tool versions |
| Report lộ token | Capture logging không redact | Redact trước khi persist report |

Không sửa OpenAPI chỉ để làm test xanh. Trước tiên xác định implementation sai, spec stale hay test đang chọn sai operation/schema. Khi spec và implementation bất đồng, cần review contract change và version policy.

## 23. Bài tập: validate createQuote end-to-end ở test boundary

Một repository có:

- `checkout-service` là consumer.
- `pricing-service` là provider.
- OpenAPI 3.1 document mô tả `POST /v1/quotes`.
- SCC sinh provider tests/stubs.
- Pact consumer test mô tả interaction checkout cần.
- CI có thể chạy provider random-port test và consumer Stub Runner test.

### 23.1. Nhiệm vụ

1. Xác định OpenAPI document version và pin digest.
2. Viết request schema: sku required, quantity integer từ 1 đến 100.
3. Viết response schema theo status 201 và error response 400/404.
4. Gọi production PricingClient từ checkout test.
5. Capture raw method/path/query/headers/body.
6. Validate request theo operation OpenAPI.
7. Gọi provider implementation trong provider test context.
8. Capture raw status/headers/body của response.
9. Validate response theo status/media type.
10. Thêm negative mutations cho type, required, range và media type.
11. Chạy SCC generated provider tests và Pact provider verification riêng.
12. Ghi spec digest, app versions, validator version, test counts và report.

### 23.2. Ma trận bằng chứng mong đợi

| Test | PASS chứng minh | Không chứng minh |
|---|---|---|
| Checkout request schema validation | Client gửi request hợp lệ theo OpenAPI | Pricing thật xử lý request đúng |
| Checkout test với SCC stub | Client tương tác đúng stub artifact đã pin | Provider deployed tương thích |
| Provider response schema validation | Response thực của provider phù hợp schema | Consumer business behavior đúng |
| SCC generated provider test | Provider đáp ứng interaction từ SCC contract | Mọi operation trong OpenAPI đều đúng |
| Pact provider verification | Provider đáp ứng pact content của consumer | Toàn bộ OpenAPI surface đều hợp lệ |
| Integration/E2E | Các thành phần trong test env phối hợp theo scenario | Production environment chắc chắn giống test |

### 23.3. Cách đọc kết quả

Nếu request schema PASS nhưng provider trả 500, lỗi nằm ở provider behavior/runtime, không phải request conformance. Nếu provider trả 201 nhưng response schema FAIL vì amount là string, implementation đang không tuân thủ representation đã công bố. Nếu schema PASS nhưng Pact verification FAIL vì consumer yêu cầu currency cụ thể, đó là khác biệt giữa structural conformance và consumer-specific expectation.

## 24. Checklist trước khi đưa spec validation thành release gate

- [ ] OpenAPI document có version/digest bất biến.
- [ ] Validator hỗ trợ đúng OpenAPI version và JSON Schema dialect.
- [ ] Request method/path được resolve từ HTTP exchange thực tế.
- [ ] Query parameters được kiểm tra serialization/encoding.
- [ ] Headers, media type và security requirements được kiểm tra đúng scope.
- [ ] Request body được validate cả required, type, range, pattern và nested fields.
- [ ] Response schema được chọn theo status và Content-Type thực tế.
- [ ] Response headers và body absence được xử lý đúng semantics.
- [ ] Format assertions được cấu hình rõ, không mặc định rằng format luôn được enforce.
- [ ] `$ref`, oneOf/anyOf và discriminator được resolve đúng.
- [ ] Capture xảy ra tại boundary cần bảo vệ, sau serialization/trước parse.
- [ ] Validator không tự sửa message trước khi kiểm tra.
- [ ] Có negative tests chứng minh validator phát hiện violations.
- [ ] Consumer schema test không bị hiểu nhầm là provider verification.
- [ ] Provider schema test không bị hiểu nhầm là deployment compatibility.
- [ ] SCC/Pact được dùng cho consumer-specific interactions phù hợp.
- [ ] Strictness/additionalProperties phù hợp forward/backward compatibility.
- [ ] Dynamic values, UUID, date-time và timezone có matching policy rõ.
- [ ] Raw payload/token được redacted trước khi lưu reports.
- [ ] CI xác nhận validator suite và operation count thực sự chạy.
- [ ] Reports gắn application version, commit, spec digest và validator version.
- [ ] Thiếu operation match hoặc thiếu evidence không được mặc định PASS.
- [ ] Release gate phân biệt FAIL với UNKNOWN và có hướng xử lý rõ.

**Kết luận:** kiểm tra request/response theo đặc tả có giá trị khi validator nhìn thấy message thực tế ở đúng HTTP boundary và dùng đúng OpenAPI/JSON Schema version. Request method, path, query, headers, media type, body, response status và schema đều cần được kiểm tra; schema PASS chỉ chứng minh message phù hợp cấu trúc và constraints đã mô tả. Kết hợp nó với SCC generated tests, Pact consumer/provider verification và integration tests sẽ tạo bằng chứng nhiều lớp, miễn là từng kết quả được gắn đúng operation, contract/spec revision và application version. Khi CI xác nhận validator thực sự chạy và lưu report truy vết được, đặc tả trở thành một kiểm soát có thể thực thi thay vì tài liệu chỉ để tham khảo.
