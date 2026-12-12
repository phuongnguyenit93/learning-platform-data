# Phân biệt khả năng tương thích lược đồ với khả năng tích hợp thực tế

## 1. Một lược đồ hợp lệ chưa chứng minh hai ứng dụng tích hợp được

Trong hệ thống Java/Spring, provider có thể công bố OpenAPI hoặc JSON Schema hợp lệ, consumer có thể sinh DTO từ đặc tả và mọi kiểm tra cấu trúc đều xanh. Tuy vậy, khi hai ứng dụng chạy cùng nhau, request vẫn có thể bị từ chối, dữ liệu có thể được hiểu sai hoặc luồng nghiệp vụ có thể thất bại.

Lý do là **khả năng tương thích lược đồ (schema compatibility)** và **khả năng tích hợp thực tế (integration compatibility)** trả lời hai câu hỏi khác nhau:

- Schema compatibility xem cấu trúc và quy tắc dữ liệu của một phiên bản có thể được đọc/ghi bởi phiên bản khác hay không: field, kiểu dữ liệu, required/optional, enum, format, giới hạn và cấu trúc lồng nhau.
- Integration compatibility xem hai ứng dụng cụ thể có thể giao tiếp và hoàn thành hành vi đã thỏa thuận hay không: HTTP method/path, header, authentication, status, body thực tế, thời điểm gọi, trạng thái dữ liệu, xử lý lỗi và ý nghĩa nghiệp vụ.

Một schema có thể cho phép thêm field tùy chọn, nhưng provider mới vẫn có thể trả 401 do đổi authentication. Một response có thể đúng schema, nhưng field `available` luôn là `false` vì dữ liệu được tính sai. Ngược lại, hai ứng dụng có thể đang tích hợp tốt với một response mẫu dù schema tài liệu đã lỗi thời và không còn phản ánh response thật.

Trong module **kiểm thử hợp đồng trong Java/Spring**, ta dùng hai ứng dụng:

- `checkout-consumer`: gọi API lấy thông tin sản phẩm để xử lý đơn hàng.
- `product-provider`: cung cấp API sản phẩm và công bố schema/đặc tả cho consumer.

Bài học thuộc chương **Đặc tả và lược đồ**. Mục tiêu là hiểu đúng giới hạn của OpenAPI/JSON Schema, xác định hướng tương thích, kết hợp schema validation với Pact/Spring Cloud Contract và kiểm tra tích hợp trên ứng dụng thật trước khi triển khai.

Sau bài này, bạn có thể:

1. Phân biệt kiểm tra cấu trúc JSON với kiểm tra interaction và hành vi end-to-end.
2. Đánh giá một thay đổi schema theo cả phía writer (provider) và reader (consumer).
3. Nhận diện các thay đổi dễ gây lỗi dù schema validator vẫn PASS.
4. Thiết kế test suite kết hợp schema validation, contract testing và integration testing.
5. Đưa bằng chứng tương thích vào CI/CD và quyết định triển khai dựa trên đúng phiên bản ứng dụng.

## 2. Schema compatibility kiểm tra điều gì?

Schema mô tả hình dạng dữ liệu mà một thành phần chấp nhận hoặc phát ra. Ví dụ JSON Schema rút gọn cho response sản phẩm:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "id": { "type": "string" },
    "name": { "type": "string" },
    "available": { "type": "boolean" },
    "unitPrice": { "type": "number" }
  },
  "required": ["id", "name", "available"]
}
```

Theo schema này, object phải có `id`, `name` và `available`; `unitPrice` được phép vắng mặt. Schema cũng chỉ rõ kiểu dữ liệu của từng field. Một validator có thể kiểm tra một JSON document có phù hợp với những ràng buộc này hay không.

OpenAPI thường kết hợp schema với mô tả operation, path, parameter, request body, response status và security scheme. Vì thế OpenAPI rộng hơn một JSON Schema đơn lẻ, nhưng một file OpenAPI vẫn chỉ là **mô hình khai báo**. Nó không tự chứng minh server đang chạy thực hiện đúng mô hình đó.

### Schema validation trả lời câu hỏi gì?

- JSON có phải object/array/string/number/boolean theo yêu cầu?
- Field bắt buộc có hiện diện không?
- Giá trị có nằm trong giới hạn `minimum`, `maximum`, `minLength`, `maxLength`?
- Enum có chứa giá trị được phép không?
- Cấu trúc lồng nhau có đúng không?
- Chuỗi có thỏa pattern/format đã khai báo không?
- Những field bổ sung có được phép hay bị cấm?

### Schema validation không tự trả lời câu hỏi gì?

- Consumer có gọi đúng URL, method, header và authentication không?
- Provider có thực sự trả đúng status code trong điều kiện dữ liệu thật không?
- Field `available` có mang ý nghĩa tồn kho đúng như consumer hiểu không?
- Consumer có deserialize bằng Jackson configuration của ứng dụng không?
- Database, cache và dịch vụ phụ thuộc có tạo ra response nhất quán không?
- Hai phiên bản ứng dụng cụ thể có tương thích trong môi trường đang triển khai không?

Vì vậy, schema là một lớp kiểm tra cần thiết nhưng không phải bằng chứng tích hợp hoàn chỉnh.

## 3. Hướng tương thích: writer và reader

Khi đánh giá thay đổi schema, trước hết xác định:

- **Writer/producer:** thành phần tạo dữ liệu, trong ví dụ là `product-provider`.
- **Reader/consumer:** thành phần nhận và diễn giải dữ liệu, trong ví dụ là `checkout-consumer`.

Một thay đổi có thể tương thích theo một chiều nhưng không tương thích theo chiều ngược lại. Ví dụ, thêm field tùy chọn thường giúp reader mới đọc được dữ liệu cũ, nhưng reader cũ có thể từ chối dữ liệu mới nếu được cấu hình nghiêm ngặt với field lạ.

| Thay đổi schema | Reader cũ đọc dữ liệu mới? | Reader mới đọc dữ liệu cũ? | Nhận xét |
|---|---|---|---|
| Thêm field optional | Thường có, nếu cho phép field lạ | Có nếu field mới không bắt buộc | Cần kiểm tra unknown-field policy |
| Thêm field required | Có thể không nếu writer cũ chưa gửi | Không nếu dữ liệu cũ thiếu field | Thường là thay đổi rủi ro cao |
| Xóa field optional | Reader cũ có thể lỗi nếu vẫn cần field | Reader mới có thể đọc dữ liệu cũ nếu field không còn required | Phụ thuộc consumer còn sử dụng field |
| Xóa field required | Reader cũ có thể không nhận được dữ liệu cần | Reader mới có thể đọc nếu schema mới bỏ required | Breaking với reader còn phụ thuộc |
| Đổi string thành number | Thường không | Thường không | Kiểu JSON thay đổi |
| Mở rộng enum | Có thể lỗi nếu reader cũ chỉ nhận enum đã biết | Thường đọc được giá trị cũ | Phụ thuộc enum deserializer và xử lý default |
| Thu hẹp enum | Reader mới có thể từ chối giá trị writer cũ vẫn gửi | Không đảm bảo | Có thể làm hỏng dữ liệu đang tồn tại |
| Thu hẹp range | Dữ liệu cũ có thể nằm ngoài giới hạn mới | Reader cũ có thể chấp nhận dữ liệu mới | Phải kiểm tra dữ liệu thực tế |
| Đổi format timestamp | Parser cũ có thể thất bại hoặc hiểu sai múi giờ | Reader mới có thể không đọc timestamp cũ | Cùng kiểu string nhưng khác ngữ nghĩa |

Các nhận xét trong bảng là quy tắc định hướng, không phải kết luận tự động cho mọi schema language. Hãy xét cấu hình reader, cách sinh DTO, dữ liệu thực tế và chiều rollout.

### Ví dụ: thêm field optional

Provider muốn bổ sung `unitPrice`:

```json
{
  "id": "sku-42",
  "name": "Keyboard",
  "available": true,
  "unitPrice": 49.90
}
```

Nếu schema mới không đưa `unitPrice` vào `required`, dữ liệu cũ không có field này vẫn hợp lệ. Reader mới cần xử lý trường hợp field vắng mặt; reader cũ cần bỏ qua field lạ hoặc có chính sách tương ứng. Với Jackson, một DTO cũ có thể đọc được field bổ sung khi mapper cho phép unknown properties; nếu cấu hình `FAIL_ON_UNKNOWN_PROPERTIES` bật, việc thêm field có thể gây lỗi deserialize.

Vì thế, câu "thêm field optional là backward-compatible" chỉ đúng khi các reader liên quan chấp nhận field mới và provider không làm thay đổi hành vi khác.

### Ví dụ: thêm field required

Nếu schema mới yêu cầu `currency`:

```json
{
  "type": "object",
  "properties": {
    "id": { "type": "string" },
    "name": { "type": "string" },
    "currency": { "type": "string" }
  },
  "required": ["id", "name", "currency"]
}
```

Provider cũ hoặc dữ liệu cũ chỉ có `id` và `name` sẽ không còn hợp lệ theo schema mới. Nếu consumer mới được deploy trước provider mới, nó có thể gặp dữ liệu thiếu `currency`. Nếu provider mới bắt buộc consumer gửi `currency` trong request, consumer cũ cũng có thể bị từ chối.

Một thay đổi required cần kế hoạch migration: bổ sung khả năng đọc/ghi tương thích trước, cập nhật các bên phụ thuộc, xác nhận dữ liệu cũ đã được xử lý rồi mới siết ràng buộc.

## 4. Vì sao schema tương thích vẫn có thể tích hợp thất bại?

Có nhiều lớp giao tiếp nằm ngoài cấu trúc JSON. Dưới đây là những tình huống điển hình.

### 4.1. HTTP operation hoặc routing thay đổi

Schema response không đổi, nhưng provider đổi `GET /products/{id}` thành `POST /products/search`. JSON body có thể giống hệt, nhưng consumer vẫn gọi GET vào path cũ và nhận 404.

OpenAPI có thể mô tả path và method nếu được cập nhật chính xác. Một validator chỉ kiểm tra JSON response sẽ không phát hiện request routing sai.

### 4.2. Authentication và authorization thay đổi

Provider giữ nguyên schema nhưng yêu cầu scope `products:read` mới hoặc đổi token audience. Consumer gửi đúng request/body nhưng nhận 401/403. Schema không xác minh token, scope, TLS hay quyền truy cập.

### 4.3. HTTP status và error semantics thay đổi

Provider có thể trả JSON đúng cấu trúc nhưng dùng status 200 cho trường hợp lỗi, hoặc trả 204 khi consumer đang chờ body. Schema của body thành công không đủ để kiểm tra status và cách consumer xử lý lỗi.

### 4.4. Ý nghĩa nghiệp vụ thay đổi nhưng kiểu vẫn đúng

Field `available` vẫn là boolean, song provider đổi cách tính từ "còn hàng để bán" sang "có ít nhất một bản ghi trong kho". JSON vẫn đúng schema, nhưng consumer có thể cho phép đặt hàng khi sản phẩm đã bị khóa bán.

Schema kiểm tra kiểu dữ liệu, không xác minh toàn bộ ý nghĩa nghiệp vụ. Cần mô tả quy tắc trong contract/acceptance tests và kiểm tra logic thực tế.

### 4.5. Thời gian, tiền tệ và đơn vị đo

`unitPrice` vẫn là number nhưng provider đổi đơn vị từ USD sang cents. Hoặc `updatedAt` vẫn là string nhưng đổi timestamp UTC sang local time không kèm offset. Schema có thể vẫn hợp lệ trong khi consumer hiển thị sai giá hoặc tính sai thời điểm.

Để giảm mơ hồ, contract cần quy định đơn vị, currency code, format và timezone; kiểm thử cần dùng giá trị biên/đại diện để chứng minh cách diễn giải.

### 4.6. Field null, vắng mặt và giá trị mặc định

JSON `"unitPrice": null` khác với việc không có key `unitPrice`. Schema có thể cho phép null nhưng DTO Java dùng primitive hoặc logic mapping có thể không xử lý được. Ngược lại, field optional vắng mặt có thể bị gán mặc định 0, khiến consumer hiểu nhầm giá miễn phí.

Với DTO, cần phân biệt:

- Field bắt buộc và luôn có giá trị.
- Field optional có thể vắng mặt.
- Field có mặt nhưng giá trị null.
- Field có default khi thiếu.

### 4.7. Thứ tự, thời điểm và tính nhất quán

Schema không đảm bảo response được cập nhật ngay sau thao tác ghi. Provider có thể trả cấu trúc đúng nhưng dữ liệu đến từ cache cũ, hoặc hai request liên tiếp nhìn thấy trạng thái không nhất quán. Đây là vấn đề tích hợp/runtime cần test bằng luồng thực và quy tắc consistency.

## 5. OpenAPI, JSON Schema, Pact và Spring Cloud Contract có vai trò gì?

Các công cụ này bổ trợ nhau; không nên coi chúng là những cách đặt tên khác nhau cho cùng một phép kiểm tra.

| Công cụ/cách tiếp cận | Trọng tâm | Bằng chứng tạo ra | Giới hạn chính |
|---|---|---|---|
| JSON Schema validation | Cấu trúc và ràng buộc dữ liệu JSON | Document phù hợp/không phù hợp schema | Không tự kiểm tra HTTP interaction hoặc hành vi nghiệp vụ |
| OpenAPI | Mô tả API: operation, parameter, request/response, security, schema | Đặc tả API có thể dùng sinh client/docs/validator | Đặc tả có thể lệch implementation |
| Pact | Consumer-driven interactions thực sự cần | Consumer Pact và provider verification result | Chỉ kiểm tra các interaction đã mô tả |
| Spring Cloud Contract | Contract do producer quản lý, sinh provider test và stub | Generated provider tests, stub mappings/artifacts | Không tự đảm bảo mọi consumer thực tế đã được kiểm tra |
| Integration test | Các thành phần chạy cùng nhau trong cấu hình test | Bằng chứng luồng giao tiếp thực thi được | Phạm vi có thể lớn, chậm và phụ thuộc môi trường |
| End-to-end test | Luồng nghiệp vụ xuyên nhiều hệ thống | Bằng chứng một hành trình thực tế | Chi phí cao, khó khoanh vùng lỗi và không bao phủ mọi tổ hợp |

### Một quy trình kết hợp hợp lý

1. Dùng OpenAPI/JSON Schema để công bố cấu trúc và ràng buộc API.
2. Validate request/response mẫu hoặc dữ liệu test với schema để phát hiện sai kiểu/field.
3. Dùng Pact hoặc Spring Cloud Contract để mô tả interaction cần bảo vệ giữa consumer và provider.
4. Chạy provider verification với controller/HTTP converter thật, và consumer test với client/DTO thật.
5. Chạy integration/end-to-end test cho những quy tắc nghiệp vụ và cấu hình mà schema/contract chưa biểu diễn.
6. Trước deploy, kiểm tra phiên bản ứng dụng và bằng chứng tương thích trong Pact Broker hoặc cơ chế release tương đương.

Schema validation có thể bắt lỗi sớm và nhanh. Contract testing chứng minh các ứng dụng đã thống nhất về interaction. Integration test xác nhận các thành phần hoạt động cùng nhau. Không lớp nào thay thế hoàn toàn lớp khác.

## 6. Ví dụ kiểm tra schema trong ứng dụng Spring

Giả sử provider công bố JSON Schema cho Product response. Một unit test có thể đọc schema và kiểm tra JSON mẫu bằng thư viện validator tương thích với draft đang dùng. Pseudocode Java:

```java
class ProductSchemaTest {
    @Test
    void responseMatchesPublishedSchema() {
        String responseJson = """
            {
              "id": "sku-42",
              "name": "Mechanical Keyboard",
              "available": true,
              "unitPrice": 49.90
            }
            """;

        // Load schema JSON đã được phiên bản hóa.
        // Parse responseJson và validate với schema tương ứng.
        // Assertion thất bại nếu thiếu required field hoặc sai kiểu.
    }
}
```

Đây là pseudocode mô tả vị trí kiểm tra; cách tải schema, chọn JSON Schema draft và API validator phụ thuộc thư viện được dự án sử dụng. Hãy pin phiên bản validator/draft để cùng một tài liệu không được diễn giải khác nhau giữa máy local và CI.

### Test deserialize bằng ObjectMapper của Spring

Schema hợp lệ không chứng minh DTO thực tế đọc được JSON. Consumer có thể thêm test dùng mapper từ Spring context:

```java
@SpringBootTest
class ProductMappingTest {
    @Autowired
    ObjectMapper objectMapper;

    @Test
    void mapsProductResponseToDto() throws Exception {
        String json = """
            {
              "id": "sku-42",
              "name": "Keyboard",
              "available": true,
              "unitPrice": 49.90
            }
            """;

        ProductDto dto = objectMapper.readValue(json, ProductDto.class);

        assertEquals("sku-42", dto.id());
        assertEquals("Keyboard", dto.name());
        assertTrue(dto.available());
    }
}
```

Test này kiểm tra Jackson mapping trong context của ứng dụng, nhưng vẫn không gọi provider qua HTTP. Nếu client có interceptors, base URL, timeout hoặc error handling, cần test qua chính gateway/HTTP client của consumer.

## 7. Pact kiểm tra integration contract như thế nào?

Pact mô tả các interaction consumer thực sự cần. Ví dụ consumer cần GET sản phẩm và nhận ba field:

```java
@Pact(consumer = "checkout-consumer")
RequestResponsePact productAvailable(PactDslWithProvider pact) {
    return pact
            .given("product sku-42 exists and is available")
            .uponReceiving("a request for product sku-42")
            .path("/products/sku-42")
            .method("GET")
            .headers(Map.of("Accept", "application/json"))
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                    .stringValue("id", "sku-42")
                    .stringType("name")
                    .booleanType("available"))
            .toPact();
}
```

Consumer test cần gọi HTTP client production với Pact mock server và kiểm tra DTO. Khi publish Pact lên Broker, provider có thể tải interaction này và verify với ứng dụng Spring đang chạy.

Pact bổ sung thông tin quan trọng ngoài schema:

- Method, path, query và header của request.
- HTTP status và header của response.
- Request/response body theo matcher.
- Provider state mô tả điều kiện dữ liệu cần chuẩn bị.
- Quan hệ giữa consumer/provider participant và các phiên bản ứng dụng.

Nhưng Pact cũng có giới hạn: nếu consumer không mô tả một error case, Pact không tự phát hiện provider làm hỏng error case đó. Nếu matcher quá lỏng, sai khác có thể lọt qua. Nếu provider state dùng dữ liệu không cô lập, kết quả có thể không ổn định. Contract cần đại diện đúng nhu cầu thực tế.

## 8. Spring Cloud Contract: schema và interaction trong quy trình producer-driven

Spring Cloud Contract cho phép provider lưu contract DSL cùng repository, sinh provider tests và stub cho consumer. Contract có thể mô tả request/response cụ thể và matcher. Ví dụ:

```groovy
Contract.make {
    description "Return product details"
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
        body([
            id: "sku-42",
            name: "Keyboard",
            available: true
        ])
    }
}
```

Từ contract, plugin sinh test chạy với provider và stub mapping cho consumer. Provider test kiểm tra response thật; consumer stub test kiểm tra client xử lý response mô phỏng. Nếu OpenAPI/JSON Schema là tài liệu API chính, nhóm có thể dùng chúng cùng contract DSL, nhưng phải có quy ước tránh hai nguồn mô tả lệch nhau.

Ví dụ, OpenAPI cho phép `unitPrice` nhưng SCC contract chưa mô tả field này; consumer mới có thể sinh client DTO chứa `unitPrice` nhưng provider test không xác minh rằng implementation thực sự trả nó. Ngược lại, SCC contract có response field `shippingClass` mà OpenAPI không công bố; tài liệu API và generated clients có thể thiếu field consumer cần. Khi có hai loại đặc tả, hãy review đồng bộ hoặc quy định rõ tài liệu nào là nguồn sự thật cho từng mục đích.

## 9. Ma trận đánh giá một thay đổi schema

Giả sử provider muốn đổi Product response:

| Thay đổi | Schema validation | Contract test | Integration test cần chú ý |
|---|---|---|---|
| Thêm field optional `description` | Kiểm tra schema mới cho phép field và không bắt buộc | Xác nhận consumer cũ vẫn đọc được response; consumer mới chỉ yêu cầu nếu thực sự dùng | Jackson unknown-field policy, client mapping |
| Thêm required `currency` | Dữ liệu cũ thiếu field sẽ fail schema mới | Pact/SC Contract của consumer mới yêu cầu currency; provider phải đáp ứng | Thứ tự rollout, dữ liệu cũ và default |
| Đổi `available` boolean thành string | Fail nếu schema vẫn yêu cầu boolean | Provider verification phát hiện type mismatch nếu contract ràng buộc kiểu | Jackson coercion, business logic |
| Đổi ý nghĩa `available` nhưng giữ boolean | Vẫn PASS schema | Có thể PASS nếu contract chỉ kiểm tra kiểu | Test nghiệp vụ, fixture biên, acceptance |
| Đổi GET thành POST | Body schema có thể vẫn hợp lệ | Interaction method/path phát hiện sai khác | Routing, auth, caching, idempotency |
| Thêm scope bảo mật | Schema không đổi | Cần mô tả/kiểm tra request header nếu contract bao gồm | Security integration test, token claims |
| Đổi timezone của timestamp string | Schema string có thể PASS | Matcher format có thể phát hiện một số sai khác | Parse timezone và giá trị thời điểm thực |
| Đổi 404 thành 200 kèm body lỗi | Schema body có thể hợp lệ | Status/interaction contract phát hiện nếu đã mô tả | Consumer error handling và retry policy |

Ma trận giúp đặt câu hỏi cho từng lớp kiểm tra. Không cần mọi thay đổi đều có cả một end-to-end test mới; cần chọn lớp kiểm tra phù hợp với rủi ro và đảm bảo bằng chứng tổng hợp đủ để ra quyết định.

## 10. Dữ liệu và ví dụ biên: nơi schema và tích hợp thường khác nhau

Một schema có thể cho phép số `unitPrice` từ 0 trở lên. Nhưng integration có thể thất bại nếu provider trả:

- `-0.01` do lỗi quy đổi tiền tệ.
- Giá vượt giới hạn nghiệp vụ mà consumer không thể hiển thị.
- Số có độ chính xác quá lớn khiến consumer làm tròn sai.
- Giá của currency khác nhưng field currency bị thiếu.
- Giá cũ từ cache sau khi sản phẩm đã thay đổi.

Schema có thể đặt `minimum`, `maximum` và kiểu number, nhưng không phải lúc nào cũng mô tả đủ quy tắc tiền tệ, độ chính xác hoặc thời điểm cập nhật.

Với ngày giờ, schema có thể khai báo `format: date-time`. Điều đó không tự đảm bảo consumer hiểu cùng timezone, cùng độ chính xác hoặc cùng ý nghĩa của thời điểm. Dùng ví dụ UTC có offset rõ ràng, kiểm thử parse thành `Instant` và kiểm tra giá trị thực tế.

Với enum, thêm giá trị `BACKORDER` có thể hợp lệ trong schema mới nhưng làm consumer Java cũ lỗi khi deserialize enum nghiêm ngặt. Có thể dùng enum fallback/unknown handling nếu phù hợp, nhưng phải là quyết định rõ ràng, không phải ép Jackson bỏ qua lỗi để test xanh.

## 11. Thiết kế pipeline kiểm tra nhiều lớp

Một pipeline provider có thể:

1. Validate OpenAPI/JSON Schema và kiểm tra các mẫu request/response.
2. Build ứng dụng Spring và chạy unit/component tests.
3. Sinh, chạy Spring Cloud Contract generated tests hoặc Pact provider verification.
4. Publish kết quả verification và artifact/contract theo version.
5. Kiểm tra tương thích với các consumer versions đang sử dụng.
6. Trước deploy, chạy gate theo version/environment và chỉ triển khai artifact đã được kiểm tra.

Consumer pipeline có thể:

1. Validate payload/schema nếu consumer có trách nhiệm kiểm tra dữ liệu nhận.
2. Chạy DTO/Jackson mapping tests.
3. Chạy Pact consumer tests với HTTP client thật hoặc Spring Cloud Contract stubs.
4. Publish Pact hoặc sử dụng stub artifact version đã được review.
5. Kiểm tra tương thích trước khi deploy consumer mới.

```mermaid
flowchart TD
    A[OpenAPI / JSON Schema] --> B[Schema validation]
    B --> C[Spring build and component tests]
    C --> D[Contract tests: Pact or Spring Cloud Contract]
    D --> E[Provider verification / consumer stub tests]
    E --> F[Publish versioned evidence]
    F --> G[Compatibility check for target environment]
    G --> H{Evidence sufficient?}
    H -->|Yes| I[Deploy exact tested artifact]
    H -->|No| J[Block and investigate missing or failed evidence]
```

Không nên đặt một schema validation pass làm điều kiện duy nhất cho release. Cũng không nên bỏ schema validation chỉ vì đã có Pact: schema hữu ích cho kiểm tra dữ liệu tổng quát, sinh client và tài liệu, còn Pact bảo vệ interaction mà consumer cụ thể cần.

## 12. Tích hợp và triển khai: vì sao môi trường thật vẫn có thể lỗi?

Ngay cả khi schema và contract tests đều xanh, khác biệt môi trường có thể gây lỗi:

- URL base hoặc DNS khác giữa staging và production.
- Token/secret thiếu scope hoặc hết hạn.
- TLS certificate, proxy, gateway hoặc firewall thay đổi.
- Database migration chưa chạy hoặc dữ liệu cũ không đáp ứng ràng buộc mới.
- Feature flag bật ở production nhưng không bật trong test.
- Cache chưa được invalidated sau deploy.
- Consumer và provider được rollout theo thứ tự không tương thích.
- Một version cũ vẫn nhận traffic trong rolling deployment.

Contract testing không tự kiểm tra mọi điều kiện vận hành này. Trước deploy, cần kết hợp compatibility gate với cấu hình môi trường, smoke test và giám sát sau triển khai. Nếu consumer mới yêu cầu field mới, provider phải hỗ trợ field đó ở môi trường đích trước khi consumer chuyển traffic sang.

### Expand–migrate–contract

Khi thay đổi schema có khả năng phá vỡ, triển khai theo các giai đoạn:

1. **Expand:** provider bổ sung field/operation mới nhưng vẫn giữ cách cũ; consumer cũ tiếp tục hoạt động.
2. **Migrate:** consumer được cập nhật để đọc/ghi cách mới; Pact/SC Contract và integration tests xác minh cả hai phía.
3. **Observe:** theo dõi traffic/version còn sử dụng field cũ, xác nhận các consumer đã chuyển đổi.
4. **Contract:** chỉ xóa field/operation cũ khi không còn consumer được hỗ trợ phụ thuộc vào nó và release gate xác nhận tương thích.

Không dùng thay đổi schema "có vẻ tương thích" để bỏ qua việc kiểm tra các consumer versions đang chạy. Một reader cũ nghiêm ngặt có thể fail khi provider thêm field; một mobile app cũ có thể còn tồn tại lâu sau khi backend đã release version mới.

## 13. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Schema có thể thế nào? | Nên kiểm tra tiếp |
|---|---|---|
| JSON hợp lệ nhưng consumer nhận null | Schema có thể PASS | Jackson naming strategy, `@JsonProperty`, DTO mapping |
| Consumer nhận 401/403 | Body schema không liên quan | Token, scope, security filter, gateway |
| Provider trả 200 nhưng consumer xử lý lỗi | Body có thể hợp lệ | HTTP status semantics, error contract, retry logic |
| Giá đúng kiểu number nhưng hiển thị sai | Schema PASS | Currency/unit, precision, rounding, stale cache |
| Pact provider verification FAIL dù schema PASS | Schema chỉ kiểm tra body shape | Method/path/header/status/provider state và matcher |
| Stub test PASS nhưng API thật FAIL | Stub phản ánh contract, không phản ánh implementation thật | Generated provider tests hoặc provider verification |
| Provider test PASS nhưng production lỗi | Test environment có thể khác production | Environment config, secrets, data migration, routing |
| Thêm enum mới làm client cũ lỗi | Schema mới có thể hợp lệ | Jackson enum handling và consumer versions còn được hỗ trợ |

Khi sự cố xảy ra, thu thập request/response thực tế (đã loại bỏ thông tin nhạy cảm), version consumer/provider, schema version và Pact/contract đã dùng. Xác định lớp đầu tiên sai: cấu trúc, HTTP interaction, mapping, nghiệp vụ hay môi trường. Không nới schema hoặc matcher một cách máy móc chỉ để làm pipeline xanh.

## 14. Bài thực hành với Product API

Trên `product-provider` và `checkout-consumer`, thực hiện:

1. Viết JSON Schema cho response Product gồm `id`, `name`, `available`; xác định field nào required.
2. Validate hai JSON mẫu: một JSON hợp lệ và một JSON sai kiểu `available`.
3. Thêm field optional `unitPrice` vào schema; kiểm tra response cũ không có field này còn hợp lệ hay không.
4. Cập nhật DTO consumer với `BigDecimal unitPrice` và test deserialize bằng ObjectMapper của Spring context.
5. Viết Pact interaction yêu cầu consumer nhận `unitPrice`; chạy consumer test với HTTP client thật.
6. Chạy provider verification qua Spring HTTP endpoint và quan sát khi provider chưa trả field mới.
7. Bổ sung field ở provider, chạy lại verification và kiểm tra kết quả.
8. Thử đổi HTTP status thành 204 hoặc yêu cầu scope mới trong môi trường test; giải thích vì sao schema response vẫn có thể hợp lệ nhưng integration fail.
9. Đưa các bước schema validation, contract verification và compatibility gate vào CI theo thứ tự phù hợp.

### Bảng kết quả cần ghi

| Thay đổi | Schema validation | Consumer test | Provider verification | Integration/compatibility kết luận |
|---|---|---|---|---|
| Thêm optional unitPrice | Ghi PASS/FAIL | Ghi PASS/FAIL | Ghi PASS/FAIL | Field có thực sự được hỗ trợ? |
| Đổi available boolean thành string | Ghi PASS/FAIL theo schema | Ghi PASS/FAIL | Ghi PASS/FAIL | Consumer có deserialize đúng không? |
| Đổi GET thành POST | Body schema có thể vẫn PASS | Ghi kết quả | Ghi kết quả | Request interaction có còn tương thích? |
| Thiếu scope products:read | Schema có thể PASS | Có thể PASS với mock | Tùy cấu hình verification | Auth integration có hoạt động ở môi trường đích? |

Không điền PASS chỉ vì schema validator chạy thành công. Mỗi cột cần phản ánh phép kiểm tra đã thực hiện và phiên bản ứng dụng cụ thể.

## 15. Tiêu chí hoàn thành

Bạn đã nắm được chủ đề khi có thể giải thích:

- Schema compatibility nói về khả năng đọc/ghi cấu trúc dữ liệu theo các quy tắc đã khai báo, còn integration compatibility bao gồm HTTP, security, mapping, state, semantics và runtime.
- Thay đổi schema cần được đánh giá theo hướng writer/reader và các phiên bản còn được sử dụng; thêm field optional không tự động an toàn với mọi Jackson configuration.
- OpenAPI/JSON Schema, Pact, Spring Cloud Contract và integration tests tạo ra những loại bằng chứng khác nhau.
- Một schema validation xanh không chứng minh provider thật trả đúng interaction; một contract test xanh cũng không bao phủ mọi cấu hình, nghiệp vụ hoặc môi trường.
- Release cần ghép bằng chứng cấu trúc, interaction, version compatibility và trạng thái môi trường đích.

**Điểm cốt lõi:** schema mô tả dữ liệu có hình dạng nào; contract mô tả ứng dụng cần giao tiếp ra sao; integration test kiểm tra các thành phần có thực sự phối hợp được không. Kết hợp đúng các lớp này giúp nhóm Java/Spring thay đổi API có kiểm soát, phát hiện breaking changes sớm và triển khai mà không đánh đồng một tài liệu hợp lệ với một hệ thống tích hợp thành công.
