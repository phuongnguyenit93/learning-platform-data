# Phát hiện chênh lệch giữa đặc tả và ứng dụng đang chạy

## 1. Mục tiêu và bối cảnh

Một API có thể có tài liệu OpenAPI rất đẹp nhưng khi chạy thật lại trả sai status, thiếu header, dùng tên field khác hoặc xử lý một request theo quy tắc không được mô tả. Chiều ngược lại cũng xảy ra: ứng dụng đã bổ sung field, endpoint hoặc nhánh lỗi nhưng đặc tả chưa được cập nhật. Khi đó tài liệu không còn phản ánh đúng behavior mà consumer đang nhận.

Khoảng cách giữa **đặc tả** và **ứng dụng đang chạy** được gọi là contract drift hoặc specification drift. Drift có thể xuất hiện dần qua nhiều pull request nhỏ: controller đổi response DTO, Jackson thay cách serialize null, security filter thêm một status, gateway đổi prefix, hoặc một service thêm query parameter nhưng không cập nhật OpenAPI.

Contract testing giúp phát hiện drift sớm bằng cách xác minh behavior ở boundary. Với Java/Spring, có thể kết hợp OpenAPI schema validation, Spring integration tests, Spring Cloud Contract, Pact và dữ liệu quan sát runtime. Mỗi cách có phạm vi riêng:

- OpenAPI mô tả API HTTP dự kiến: path, method, request, response, headers, schema và security.
- Schema validator kiểm tra request/response thực tế có phù hợp tài liệu hay không.
- Spring integration test chạy application thật trong test context và kiểm tra behavior qua HTTP boundary.
- Pact kiểm tra các interaction mà consumer cụ thể cần và provider đã xác minh.
- Spring Cloud Contract mô tả HTTP/message contract và có thể sinh provider tests cùng stub.
- Runtime telemetry/captured traffic cho thấy request/response đã xảy ra trong môi trường được quan sát, nhưng phải được xử lý cẩn thận về dữ liệu và tính đại diện.

Bài thuộc chương **Đặc tả và lược đồ** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Module thực hành tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ viết tương tác consumer đến xác minh provider và sinh stub. Người học cũng quản lý version, cô lập dữ liệu, phát hiện thay đổi phá vỡ tích hợp và kết nối các bài test với CI/CD.

Trọng tâm của bài là phát hiện **chênh lệch giữa OpenAPI/schema và runtime behavior**. Sau bài học, bạn có thể:

1. Phân loại drift giữa OpenAPI/schema và runtime.
2. Phân biệt kiểm tra cú pháp đặc tả, so sánh hai phiên bản đặc tả và kiểm tra ứng dụng đang chạy.
3. Thiết kế integration tests để gửi request thật vào Spring application và xác thực response với OpenAPI.
4. Dùng Pact/Spring Cloud Contract để kiểm tra nhu cầu consumer và behavior provider.
5. Thu thập bằng chứng runtime có kiểm soát và phân biệt drift thật với dữ liệu không đại diện.
6. Xác định nguồn sửa phù hợp: cập nhật ứng dụng, cập nhật đặc tả hoặc thay đổi contract có version/migration.
7. Đưa drift detection vào CI/CD mà không tạo false positive khó xử lý.

## 2. Đặc tả và runtime là hai nguồn bằng chứng khác nhau

**Đặc tả** là tuyên bố về behavior được hỗ trợ. **Runtime** là behavior mà ứng dụng thực sự thể hiện khi nhận request trong một điều kiện cụ thể.

Ví dụ OpenAPI nói:

~~~yaml
paths:
  /api/stocks/{sku}:
    get:
      responses:
        '200':
          description: Stock found
          content:
            application/json:
              schema:
                type: object
                required: [sku, available]
                properties:
                  sku:
                    type: string
                  available:
                    type: integer
        '404':
          description: Stock not found
~~~

Ứng dụng đang chạy có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "quantityAvailable": 7
}
~~~

Runtime trả 200 đúng nhưng body không khớp schema: thiếu available và có quantityAvailable. Đây là drift về payload, dù endpoint vẫn hoạt động và JSON parse thành công.

Một ví dụ khác: OpenAPI ghi 404 khi SKU không tồn tại nhưng controller trả 200 với body error. Consumer dựa vào status để phân nhánh có thể xử lý sai.

Không thể kết luận chỉ từ một phía:

- File OpenAPI hợp lệ không chứng minh application tuân thủ nó.
- Một integration test pass không chứng minh mọi request/response hợp lệ đã được đặc tả.
- Một log production không chứng minh behavior quan sát được là behavior được hỗ trợ lâu dài.

Muốn phát hiện drift, phải xác định **đặc tả nào là baseline**, **runtime nào được quan sát**, **request nào đã kích hoạt behavior** và **quy tắc so sánh nào được áp dụng**.

## 3. Các loại drift thường gặp

| Nhóm drift | Đặc tả | Runtime | Rủi ro |
| --- | --- | --- | --- |
| Endpoint | GET /api/stocks/{sku} | Chỉ còn GET /stocks/{sku} | Consumer gọi path cũ bị 404. |
| HTTP method | POST /reservations | Runtime chỉ nhận PUT | Request không được xử lý như contract. |
| Status | 404 khi không tồn tại | 200 với error body | Consumer phân nhánh sai. |
| Content type | application/json | text/plain hoặc vendor type khác | Decoder không chọn đúng converter. |
| Required field | available bắt buộc | Runtime bỏ available | Consumer lỗi hoặc dùng default sai. |
| Type | quantity là integer | Runtime serialize thành string | Deserialization/logic số học lỗi. |
| Optionality | note có thể vắng mặt | Runtime luôn trả null hoặc bỏ field | Consumer phân biệt missing/null bị ảnh hưởng. |
| Enum | status chỉ có CREATED/CONFIRMED | Runtime thêm UNKNOWN | Consumer cũ có thể reject. |
| Header | Location bắt buộc khi 201 | Runtime không trả Location | Consumer không tìm được resource vừa tạo. |
| Security | Bearer token bắt buộc | Runtime cho phép anonymous | Lỗ hổng bảo mật. |
| Error model | code và message | Runtime dùng errorCode và detail | Error handler không đọc được. |
| Constraint | quantity >= 1 | Runtime chấp nhận 0 | Business rule không được bảo vệ. |

Drift có thể là **breaking**, **non-breaking**, **security-sensitive** hoặc **chỉ khác do môi trường**. Không phải mọi khác biệt đều cần sửa ngay; phải phân loại theo semantics và consumer dependencies.

## 4. Bốn câu hỏi trước khi so sánh

Trước khi chạy công cụ, trả lời:

1. **Baseline là gì?** OpenAPI được publish, SCC contract, Pact từ consumer hay schema registry artifact?
2. **Runtime nào?** Local Spring test, test environment, staging hay production?
3. **Traffic nào?** Request đại diện cho consumer nào, version nào, trạng thái dữ liệu nào?
4. **Mức so sánh nào?** Status/header/schema, semantic constraints, security, latency hay toàn bộ?

Ví dụ, nếu OpenAPI được generate từ code ở branch hiện tại, so sánh chính file đó với runtime cùng build có thể chỉ chứng minh code và generator nhất quán. Nó không nhất thiết chứng minh consumer cũ còn tương thích. Nếu baseline là OpenAPI đã publish ở release trước, việc so sánh có thể phát hiện thay đổi chưa được thông báo.

Nên lưu metadata của lần kiểm tra:

~~~text
service: inventory-service
application-version: 7.3.0+commit.1d80f4a
spec-version: 7.2.1
environment: contract-test
request-source: inventory-api-contract-suite
timestamp: build-generated
validator-version: pinned-by-build
~~~

Thông tin này giúp phân biệt drift của ứng dụng với drift do validator, schema version hoặc môi trường.

## 5. Phân biệt ba loại kiểm tra đặc tả

### Kiểm tra file đặc tả có hợp lệ không

Kiểm tra OpenAPI document parse được, version đúng, reference resolve được, schema hợp lệ và operation có cấu trúc hợp lệ. Đây là static specification validation. Nó không gửi request tới application.

### So sánh hai phiên bản đặc tả

Ví dụ OpenAPI release 1.4 với release 1.5. Công cụ diff có thể báo path bị xóa, response status đổi, field required mới hoặc enum bị thu hẹp. Đây là spec-to-spec compatibility analysis.

### So sánh đặc tả với ứng dụng đang chạy

Gửi request tới application và xác thực response hoặc request được nhận theo schema/contract. Đây mới là runtime conformance/drift detection.

| Kiểm tra | Đầu vào | Phát hiện |
| --- | --- | --- |
| Spec lint/validation | OpenAPI document | File đặc tả sai cấu trúc hoặc convention. |
| OpenAPI diff | Hai bản OpenAPI | Thay đổi giữa hai bản đặc tả. |
| Runtime schema validation | OpenAPI + HTTP exchange | Request/response thực tế không khớp đặc tả. |
| Pact provider verification | Pact interactions + provider | Provider không đáp ứng consumer interactions. |
| SCC provider test | SCC contracts + provider | Provider không đáp ứng contract đã khai báo. |
| Traffic analysis | Captured HTTP exchanges | Behavior quan sát được chưa được mô tả hoặc khác dự kiến. |

Không gọi OpenAPI diff là runtime drift detector nếu công cụ chỉ nhận hai file đặc tả. Nó có thể hữu ích trong pipeline, nhưng cần thêm bước thực thi application.

## 6. Xây dựng baseline OpenAPI đáng tin cậy

Với Spring Boot, nhóm có thể tạo OpenAPI từ annotations/metadata qua springdoc-openapi hoặc duy trì file YAML/JSON riêng. Dù cách nào, cần quyết định nguồn nào là nguồn sự thật:

- Code annotations sinh OpenAPI;
- OpenAPI file-first, code phải tuân thủ;
- Contract-first kết hợp generator;
- Một quy trình review đồng bộ code và spec.

Ví dụ operation:

~~~yaml
openapi: 3.0.3
info:
  title: Inventory API
  version: 1.4.0
paths:
  /api/stocks/{sku}:
    get:
      operationId: getStock
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Stock found
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/StockResponse'
        '404':
          description: Stock not found
components:
  schemas:
    StockResponse:
      type: object
      required:
        - sku
        - available
      properties:
        sku:
          type: string
          pattern: '^SKU-[A-Z0-9-]+$'
        available:
          type: integer
          minimum: 0
~~~

Đặc tả nên có operationId ổn định, request path/query/header/body rõ, các response status được hỗ trợ, content type chính xác, required fields và schema type, error response cần thiết, security requirements, ví dụ representative, version và lifecycle policy.

Nếu schema thiếu constraints hoặc response branch, runtime validator không thể phát hiện một số drift. Chất lượng drift detection phụ thuộc chất lượng baseline.

## 7. Chuẩn hóa runtime environment trước khi so sánh

Một request có thể trả response khác nhau theo:

- Application version;
- Active Spring profile;
- Authentication principal/role;
- Tenant;
- Feature flags;
- Database fixture;
- Locale/timezone;
- Gateway/proxy;
- Downstream dependency availability;
- Content negotiation headers.

Nếu đặc tả cam kết 401 khi không có token nhưng test chỉ gửi token hợp lệ, nhánh 401 không được kiểm tra. Nếu response có note tùy chọn theo tenant, chỉ test một tenant sẽ bỏ sót nhánh khác.

Nên lập bộ test scenarios:

| Scenario | Request condition | Behavior cần kiểm tra |
| --- | --- | --- |
| Stock exists | SKU có trong fixture | 200 + StockResponse |
| Stock missing | SKU không tồn tại | 404 + error schema |
| Invalid SKU | Path value sai format | 400 theo policy |
| Unauthorized | Không có token | 401 |
| Forbidden | Role không đủ quyền | 403 |
| Unsupported media type | Content-Type không hỗ trợ | 415 nếu được cam kết |
| Accept unsupported | Accept không được hỗ trợ | 406 nếu được cam kết |

Không dùng production database hay dữ liệu thật để làm fixture contract. Dùng ID cố định, reset dữ liệu và cô lập test để kết quả có thể tái tạo.

## 8. Kiểm tra response của Spring application bằng HTTP integration test

Một Spring Boot integration test có thể khởi động ứng dụng trên cổng ngẫu nhiên và gửi request qua HTTP:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryApiRuntimeTest {

    @LocalServerPort
    int port;

    @Test
    void returnsStockForExistingSku() {
        RestClient client = RestClient.create(
            "http://localhost:" + port
        );

        ResponseEntity<String> response = client.get()
            .uri("/api/stocks/SKU-123")
            .retrieve()
            .toEntity(String.class);

        assertEquals(200, response.getStatusCode().value());
        assertTrue(response.getHeaders().getContentType()
            .isCompatibleWith(MediaType.APPLICATION_JSON));
    }
}
~~~

Test này kiểm tra behavior HTTP thật của application trong test context. Nhưng assertions mới kiểm tra status và content type; chưa xác minh toàn bộ body schema. Có thể bổ sung JSON schema/OpenAPI validator hoặc deserialize DTO và kiểm tra field.

Đừng chỉ gọi service method trực tiếp nếu mục tiêu là phát hiện drift tại HTTP boundary. Gọi method nội bộ bỏ qua routing, serialization, headers, security filters và exception mapping.

## 9. Validate response runtime với OpenAPI

Một hướng trong Java là dùng thư viện OpenAPI request/response validator tích hợp với RestAssured. Ví dụ hệ sinh thái Swagger Request Validator có module cho RestAssured; API cụ thể cần ghim theo version của dự án:

~~~java
OpenApiValidationFilter validationFilter =
    new OpenApiValidationFilter("openapi.yaml");

given()
    .filter(validationFilter)
    .baseUri("http://localhost:" + port)
    .accept("application/json")
    .when()
    .get("/api/stocks/SKU-123")
    .then()
    .statusCode(200);
~~~

Khi filter quan sát response, nó có thể đối chiếu status, headers và body với OpenAPI. Tùy validator/version, cần cấu hình cách resolve file, base path, formats, security và những extension được hỗ trợ.

Điều quan trọng:

- Chạy request tới application thực trong test.
- Validator nhận đúng OpenAPI baseline cần tuân thủ.
- Test gửi request đại diện cho operation.
- Failure report phải chỉ ra operation và JSONPath/header/status bị lệch.

Chỉ khởi tạo OpenApiValidationFilter nhưng không attach vào request chain thì không có runtime validation. Chỉ parse OpenAPI YAML thì cũng chưa kiểm tra application.

## 10. Kiểm tra request mà application nhận được

Drift có thể xảy ra ở chiều request: client gửi request theo đặc tả nhưng Spring application chấp nhận hoặc từ chối sai.

Ví dụ OpenAPI yêu cầu quantity là integer >= 1:

~~~yaml
requestBody:
  required: true
  content:
    application/json:
      schema:
        type: object
        required: [sku, quantity]
        properties:
          sku:
            type: string
          quantity:
            type: integer
            minimum: 1
~~~

Runtime có thể chấp nhận quantity=0, chấp nhận quantity="2" qua coercion, không trả 400 khi thiếu sku hoặc trả 500 khi body JSON malformed thay vì error response được công bố.

Để phát hiện, gửi cả valid và invalid requests qua HTTP boundary. Kiểm tra status/error schema và side effects. Một request invalid không được tạo reservation rồi mới trả 400.

Ví dụ DTO:

~~~java
public record ReservationRequest(
    @NotBlank String sku,
    @NotNull @Min(1) Integer quantity
) {}
~~~

Controller cần kích hoạt validation, thường qua @Valid:

~~~java
@PostMapping("/api/reservations")
ResponseEntity<ReservationResponse> create(
        @Valid @RequestBody ReservationRequest request) {
    return ResponseEntity.status(HttpStatus.CREATED)
        .body(service.create(request));
}
~~~

Nếu @Valid bị bỏ hoặc exception handler trả schema lỗi không đúng, runtime có thể lệch OpenAPI dù annotations của DTO nhìn có vẻ đầy đủ.

## 11. Phân loại mismatch ở status và headers

Ví dụ OpenAPI:

~~~yaml
responses:
  '201':
    description: Reservation created
    headers:
      Location:
        schema:
          type: string
    content:
      application/json:
        schema:
          $ref: '#/components/schemas/ReservationResponse'
  '409':
    description: Insufficient stock
~~~

Runtime trả 201 nhưng thiếu Location. Đây có thể là drift nếu Location là header được cam kết và consumer dùng để truy cập resource mới.

Các kiểm tra:

- Status code chính xác;
- Content-Type tương thích;
- Location/ETag/Cache-Control nếu được đặc tả;
- Header casing không nên bị coi là khác biệt vì HTTP header names không phân biệt hoa thường;
- Header values phải được so theo semantics phù hợp;
- Không khóa header do proxy hoặc server tự thêm nếu consumer không phụ thuộc.

Ví dụ: OpenAPI ghi application/json nhưng runtime trả application/problem+json. Hai media types có thể đều biểu diễn JSON, nhưng không tự động tương đương về contract. Consumer converter có thể chấp nhận cả hai hoặc chỉ một; baseline phải nói rõ.

## 12. Schema drift trong object và array

Giả sử OpenAPI:

~~~yaml
StockResponse:
  type: object
  required: [sku, available]
  properties:
    sku:
      type: string
    available:
      type: integer
    warehouse:
      type: object
      required: [id]
      properties:
        id:
          type: string
~~~

Runtime:

~~~json
{
  "sku": "SKU-123",
  "available": "7",
  "warehouse": {
    "warehouseId": "WH-01"
  }
}
~~~

Có hai mismatch:

1. available là string thay vì integer;
2. warehouse.id bị thay thành warehouse.warehouseId.

Nếu consumer dùng Integer available và warehouse.id, deserialize hoặc logic sẽ lỗi. JSON vẫn hợp lệ về cú pháp, nhưng không phù hợp schema.

### Các trường hợp cần kiểm tra riêng

- Required field bị thiếu;
- Field bị đổi tên;
- Type đổi integer/number/string/boolean;
- Object đổi thành array hoặc ngược lại;
- Array element shape thay đổi;
- Enum value mới;
- Numeric range bị nới hoặc thu hẹp;
- Pattern/format không còn đúng;
- Nested property chuyển null/missing;
- Additional properties bị thêm hoặc bị cấm.

Không kết luận thêm field luôn là non-breaking. Consumer có strict deserialization, generated DTO hoặc schema validation có thể reject field lạ.

## 13. Required, nullable và optional không đồng nghĩa

Trong OpenAPI 3.0, required là thuộc tính của object schema; nullable có thể được dùng trên schema property. OpenAPI 3.1 dùng JSON Schema semantics khác hơn, vì vậy cần đọc đúng version document.

Ví dụ:

~~~yaml
type: object
required:
  - sku
properties:
  sku:
    type: string
  note:
    type: string
    nullable: true
~~~

Trong OpenAPI 3.0:

- sku bắt buộc phải hiện diện;
- note không nằm trong required nên có thể vắng mặt;
- nếu note hiện diện, nullable true cho phép JSON null.

Những dạng response sau khác nhau:

~~~json
{"sku":"SKU-123"}
~~~

~~~json
{"sku":"SKU-123","note":null}
~~~

~~~json
{"sku":"SKU-123","note":""}
~~~

Nếu runtime chỉ trả note=null nhưng spec cho phép field vắng mặt, response vẫn có thể phù hợp. Nếu spec yêu cầu note luôn có mặt và nullable, missing field là drift. Nếu consumer phân biệt ba dạng, cần contract tests bao phủ chúng.

## 14. Enum và format drift

OpenAPI:

~~~yaml
status:
  type: string
  enum: [PENDING, CONFIRMED, CANCELLED]
~~~

Runtime bắt đầu trả PARTIALLY_FULFILLED. Đây là schema drift dù field vẫn là string.

Rủi ro phụ thuộc consumer:

- Java enum deserialize strict có thể ném exception;
- Consumer có fallback UNKNOWN có thể xử lý được;
- UI có thể không có label cho trạng thái mới;
- Downstream state machine có thể không biết transition mới.

Tương tự format:

- OpenAPI ghi date-time nhưng runtime trả chuỗi không có timezone;
- UUID format nhưng runtime trả mã ngắn;
- email format nhưng runtime trả text bất kỳ.

Validator có thể không kiểm tra mọi semantic format giống nhau ở mọi phiên bản. Nếu format quan trọng với consumer, bổ sung assertion rõ hoặc kiểm thử parser/business behavior.

## 15. Error response drift

API thường có nhiều response lỗi hơn success response. Nếu OpenAPI chỉ mô tả 200, drift detection không thể biết runtime 400/401/403/404/409/422/500 có phù hợp hay không.

Một error schema:

~~~yaml
ErrorResponse:
  type: object
  required: [code, message]
  properties:
    code:
      type: string
    message:
      type: string
    details:
      type: array
      items:
        type: object
        required: [field, reason]
        properties:
          field:
            type: string
          reason:
            type: string
~~~

Nếu runtime trả:

~~~json
{
  "errorCode": "STOCK_NOT_FOUND",
  "detail": "No stock"
}
~~~

thì schema lệch. Consumer đọc code/message sẽ không hoạt động.

Spring Boot có thể dùng @RestControllerAdvice để chuẩn hóa error response. Nhưng annotations và DTO không đủ; phải gọi endpoint để xác minh exception mapping thực tế.

Nên có test cho validation errors, resource not found, authentication/authorization, conflict/business rule, downstream unavailable nếu API công bố 503 và unexpected errors theo policy public error envelope.

Không expose stack trace hoặc internal exception message như một phần contract công khai.

## 16. Security drift là một nhóm riêng

OpenAPI có thể khai báo:

~~~yaml
security:
  - bearerAuth: []
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
~~~

Nhưng runtime endpoint vô tình cho anonymous truy cập do security matcher sai. Schema response vẫn đúng; đây là drift về security behavior.

Kiểm tra ít nhất:

| Request | Kỳ vọng |
| --- | --- |
| Không có token | 401 |
| Token hợp lệ nhưng thiếu role | 403 |
| Token hợp lệ và đủ role | 200 |
| Token sai/expired | 401 |

OpenAPI security requirement là tuyên bố, không tự cấu hình Spring Security. Integration tests cần chạy qua security filter chain thật, không chỉ gọi controller method trực tiếp.

Không dùng token production hoặc dữ liệu xác thực thật trong test fixtures. Dùng test identity/keys riêng và giữ secret trong CI secret store.

## 17. Runtime traffic: quan sát nhưng không suy rộng quá mức

Captured traffic từ staging/production có thể phát hiện response mà test suite chưa bao phủ. Ví dụ log/trace cho thấy endpoint trả 206 Partial Content nhưng OpenAPI chỉ mô tả 200.

Tuy nhiên traffic quan sát được có giới hạn:

- Chỉ thể hiện những request đã xảy ra;
- Có thể bị sampling;
- Có thể bị gateway thay đổi header/body;
- Có thể chứa dữ liệu cá nhân hoặc secrets;
- Một response bất thường do lỗi tạm thời không nhất thiết là contract;
- Không chứng minh nhánh chưa xuất hiện là không được hỗ trợ.

Do đó, traffic analysis nên là nguồn **tìm ứng viên drift**, sau đó tái tạo bằng test fixture/an toàn và xác nhận với owner của API.

### Tách điểm quan sát

~~~text
Consumer
   |
   v
Gateway / ingress
   |
   v
Spring application
   |
   v
Downstream services
~~~

Nếu captured response lấy ở gateway, header hoặc body có thể đã bị rewrite. Muốn xác định drift thuộc application hay gateway, so sánh tại boundary phù hợp và ghi lại vị trí capture.

## 18. Chuẩn hóa traffic trước khi diff

Không nên diff raw HTTP bytes một cách ngây thơ. Những khác biệt sau thường không mang nghĩa contract:

- Header order;
- JSON object key order;
- Whitespace/formatting;
- Request ID hoặc trace ID ngẫu nhiên;
- Date/time runtime;
- UUID được sinh mới;
- Header hop-by-hop do proxy;
- Compression;
- Header casing.

Chuẩn hóa có kiểm soát:

1. Parse status và headers theo semantics HTTP.
2. Parse JSON thành cây dữ liệu trước khi so schema.
3. Bỏ hoặc mask dynamic fields chỉ khi chúng không phải contract.
4. Giữ nguyên các field mà consumer cần.
5. Không bỏ qua mọi unknown fields nếu schema policy cần phát hiện field addition.
6. Ghi lại quy tắc normalization để không che drift.

Ví dụ, xóa toàn bộ header trước khi so sánh sẽ che mất drift của Content-Type, Location hoặc ETag. Masking phải theo allowlist có lý do, không phải xóa mọi khác biệt.

## 19. Dùng Pact để phát hiện drift theo nhu cầu consumer

Pact mô tả các interaction mà một consumer cụ thể yêu cầu. Consumer test tạo pact artifact; provider verification chạy provider implementation với các interaction đó và publish kết quả.

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockInteraction(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 có tồn kho")
        .uponReceiving("Checkout tra cứu tồn kho")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .integerType("available", 7))
        .toPact();
}
~~~

Nếu provider đổi available thành quantityAvailable, provider verification có thể phát hiện mismatch nếu pact yêu cầu available.

Pact không thay thế OpenAPI:

- Pact kiểm tra nhu cầu của consumer cụ thể;
- OpenAPI mô tả API rộng hơn, gồm operations và responses được công bố;
- Một interaction Pact không bao phủ tất cả response branches của API;
- Provider có thể pass toàn bộ pacts hiện có nhưng vẫn drift ở endpoint chưa có consumer pact.

Đây là lý do kết hợp OpenAPI conformance và consumer-driven contract tests thường có giá trị hơn chỉ dùng một loại.

## 20. Dùng Spring Cloud Contract để kiểm tra provider behavior

SCC contract có thể định nghĩa HTTP request/response và sinh provider-side tests. Ví dụ:

~~~groovy
Contract.make {
    name "getStockWhenSkuExists"
    request {
        method GET()
        urlPath("/api/stocks/SKU-123")
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-123",
            available: 7
        )
    }
}
~~~

Khi generated test chạy trên provider, nó có thể phát hiện status runtime khác 200, Content-Type không đúng, body thiếu/đổi field hoặc giá trị/matcher không phù hợp.

SCC và OpenAPI có thể cùng tồn tại nhưng cần một quy trình ownership rõ. Nếu OpenAPI là public API baseline còn SCC là consumer/provider executable interaction, tránh duy trì hai mô tả mâu thuẫn mà không có bước đồng bộ.

## 21. Dùng OpenAPI validator cùng Spring integration tests

Một test suite có thể chia theo operation:

~~~text
InventoryOpenApiRuntimeTest
  - GET /api/stocks/{sku} -> 200
  - GET /api/stocks/{sku} -> 404
  - POST /api/reservations -> 201
  - POST /api/reservations -> 400
  - POST /api/reservations -> 409
~~~

Mỗi test:

1. Chuẩn bị fixture/state xác định.
2. Khởi động Spring application hoặc dùng test environment phù hợp.
3. Gửi HTTP request qua network/client.
4. Attach OpenAPI validation filter hoặc validate response bằng schema validator.
5. Assert behavior nghiệp vụ cụ thể.
6. Reset fixture.

Schema validator trả lời "response có phù hợp document không?". Business assertion trả lời "ứng dụng có xử lý đúng trường hợp này không?". Cả hai cần thiết; một response có schema hợp lệ vẫn có thể mang giá trị nghiệp vụ sai.

## 22. So sánh OpenAPI version và runtime build

Một pipeline có thể giữ hai artifact:

~~~text
published/openapi-1.4.0.yaml
current-build/openapi.yaml
current-build/application
~~~

Các so sánh:

| So sánh | Phát hiện |
| --- | --- |
| Published spec vs current generated spec | Code annotations/spec mới đã thay đổi so với release. |
| Current spec vs current runtime | Application có tuân thủ spec được build cùng không. |
| Published spec vs current runtime | Application mới có giữ behavior đã công bố không. |
| Consumer Pact vs current runtime | Provider mới có giữ interactions consumer đang dùng không. |

Đừng chỉ so current generated spec với current runtime rồi bỏ qua published baseline: code và spec có thể cùng thay đổi sai cách trong một pull request, khiến so sánh nội bộ vẫn pass nhưng consumer cũ bị phá.

## 23. Phân loại drift: lỗi ứng dụng, lỗi đặc tả hay thay đổi có chủ ý

Khi validator báo mismatch, chưa nên tự động sửa spec để khớp runtime. Trước tiên phân loại:

### Runtime sai so với contract đã công bố

Ví dụ spec yêu cầu 404, runtime trả 200. Nếu behavior cũ được hỗ trợ và consumer phụ thuộc, sửa application để tuân thủ contract.

### Đặc tả cũ hơn behavior được phê duyệt

Ví dụ đã có quyết định thêm optional field và consumer đã migration, nhưng OpenAPI chưa cập nhật. Cập nhật spec, version và tài liệu release.

### Behavior thay đổi có chủ ý nhưng breaking

Ví dụ đổi path hoặc xóa field bắt buộc. Cần version/migration, hỗ trợ song song hoặc release coordination; không chỉ sửa spec và coi drift đã hết.

### Sai khác do môi trường hoặc test setup

Ví dụ staging gateway thêm prefix, fixture thiếu record, feature flag khác hoặc test gọi nhầm application version. Sửa môi trường/fixture và chạy lại trước khi thay contract.

| Bằng chứng | Hành động phù hợp |
| --- | --- |
| Contract cũ được hỗ trợ, runtime vi phạm | Sửa runtime hoặc rollback thay đổi. |
| Behavior mới được phê duyệt, spec chưa cập nhật | Cập nhật spec và phát hành version. |
| Breaking change đã có kế hoạch | Thực hiện migration/version strategy. |
| Runtime sample không đại diện | Tái tạo request và kiểm tra environment. |
| Validator không hỗ trợ một schema feature | Bổ sung validator/explicit assertions, ghi rõ giới hạn. |

## 24. OpenAPI diff không đủ để chứng minh backward compatibility

Giả sử OpenAPI v1 và v2 giống nhau, nhưng application v2 đổi behavior theo feature flag hoặc data state. Spec-to-spec diff không thấy khác biệt. Runtime vẫn có thể trả response khác.

Ngược lại, OpenAPI v2 thêm một optional field nhưng runtime hiện chưa trả field đó. Nếu consumer không yêu cầu field, có thể chưa có breaking behavior; nhưng nếu spec nói server luôn trả field, đó là mismatch.

Compatibility cần xem schema change, HTTP semantics, consumer usage, runtime configuration, data state, security behavior và supported versions.

OpenAPI diff là một gate hữu ích cho thay đổi tài liệu, không phải bằng chứng cuối cùng về runtime conformance.

## 25. False positives và false negatives

### False positive

Validator báo drift nhưng khác biệt không phá contract:

- JSON key order khác;
- Dynamic timestamp khác example;
- Gateway thêm trace header không ảnh hưởng consumer;
- Spec format chưa được validator hỗ trợ;
- Runtime response có extension field được phép.

### False negative

Validator không báo nhưng có drift:

- Test suite không gọi endpoint đã thay đổi;
- Chỉ kiểm tra 200, không kiểm tra 404/409;
- Matcher quá lỏng;
- Bỏ qua mọi unknown fields;
- Chỉ kiểm tra spec với spec;
- Test dùng mock controller/service thay vì HTTP boundary;
- Chỉ quan sát một tenant/role/feature flag.

Giảm false positive bằng normalization có kiểm soát và exception được review. Giảm false negative bằng scenario coverage, matcher có chủ đích và kết hợp runtime conformance với consumer contracts.

## 26. Dữ liệu động và matching rules

Một response có timestamp, ID hoặc giá trị tính toán:

~~~json
{
  "reservationId": "res-unique-83921",
  "createdAt": "2026-12-12T10:30:01.492Z",
  "status": "CREATED"
}
~~~

Nếu spec chỉ yêu cầu reservationId là string và createdAt là date-time, không nên equality-match vào một giá trị cụ thể. Dùng schema format/type hoặc Pact/SCC matcher phù hợp.

Tuy nhiên, không mask dynamic field một cách tùy tiện. Nếu consumer dùng reservationId để gọi GET /reservations/{id}, sự hiện diện và format của ID là contract quan trọng. Nếu createdAt phải có timezone UTC theo policy, chỉ kiểm tra string type là quá lỏng.

Mỗi field cần phân loại: exact value, type, format/pattern, range, required/optional/nullability, business invariant hoặc không thuộc contract.

Schema validator thường xử lý các nhóm cấu trúc; business invariants có thể cần assertion bổ sung.

## 27. Error reporting có thể hành động được

Một report drift hữu ích:

~~~text
Operation: GET /api/stocks/{sku}
Application version: 7.3.0+commit.1d80f4a
OpenAPI version: 7.2.1
Scenario: existing SKU

Mismatch:
  JSONPath: $.available
  Expected: integer, required
  Actual: missing

Additional observation:
  JSONPath: $.quantityAvailable
  Actual: integer

Likely change:
  Response field was renamed without updating the published contract.
~~~

Report nên nêu operation/method/path, scenario và input, application/spec version, status và header thực tế, JSONPath hoặc schema location, expected vs actual, test/trace ID có thể truy vết, nguồn runtime và môi trường.

Không đưa full sensitive payload vào log mặc định. Mask PII, tokens, payment data và các trường bí mật trước khi lưu artifact.

## 28. CI/CD gate theo nhiều tầng

Một pipeline có thể tổ chức:

~~~mermaid
flowchart TD
    A["Lint + validate OpenAPI"] --> B["Diff spec với published baseline"]
    B --> C["Build Spring application"]
    C --> D["Run HTTP integration scenarios"]
    D --> E["Validate runtime request/response với OpenAPI"]
    E --> F["Run Pact provider verification"]
    F --> G["Run SCC provider contract tests"]
    G --> H["Publish reports và versioned artifacts"]
    H --> I["Compatibility/deployment decision"]
~~~

Không phải dự án nào cũng cần cả Pact và SCC cho cùng một boundary. Chọn công cụ theo ownership và workflow hiện tại, nhưng vẫn cần một cách kiểm tra runtime với đặc tả được công bố.

### Gate nên có mức độ

| Gate | Ví dụ | Hành động khi fail |
| --- | --- | --- |
| Static spec | OpenAPI invalid | Chặn merge |
| Spec diff | Breaking change chưa có migration | Chặn merge hoặc yêu cầu approval |
| Runtime conformance | Response sai schema/status | Chặn merge |
| Consumer Pact | Provider không đáp ứng consumer | Chặn release/deploy |
| SCC provider tests | Provider không đáp ứng contract | Chặn build |
| Runtime observation | Traffic mới chưa có trong spec | Tạo finding để review, không tự sửa |

Không dùng một ngưỡng pass/fail cho mọi finding. Security drift có thể cần chặn ngay; telemetry bất thường chưa tái tạo có thể cần điều tra trước.

## 29. Monorepo và nhiều phiên bản consumer

Trong monorepo, provider và consumer có thể cùng thay đổi trong một commit. Test với code mới của cả hai có thể pass nhưng không chứng minh provider vẫn tương thích consumer đã deploy.

Ví dụ:

~~~text
checkout-service v4.8 deployed
checkout-service v4.9 current branch
inventory-service v7.3 current branch
~~~

Provider v7.3 cần giữ tương thích với checkout v4.8 nếu v4.8 còn được hỗ trợ. Chỉ chạy checkout v4.9 với inventory v7.3 là chưa đủ.

Kết hợp Pact Broker selectors để lấy consumer versions còn deployed/released, SCC contract artifacts/stub versions được pin, OpenAPI published baseline, runtime integration tests của provider và deployment metadata để biết version nào đang hoạt động.

Không để một branch mới ghi đè bằng chứng của version cũ hoặc dùng tag latest thay cho version bất biến.

## 30. Phát hiện drift qua runtime traffic một cách an toàn

Nếu dùng traffic capture/proxy/observability:

1. Chọn boundary cần quan sát: ingress, gateway hay application.
2. Mask authorization, cookies, personal data, payment details và secrets.
3. Chuẩn hóa JSON/header dynamic values theo policy.
4. So sánh với đúng OpenAPI version đang áp dụng.
5. Gom mismatch theo operation và schema path.
6. Loại trừ request lỗi do environment hoặc dependency tạm thời.
7. Tạo reproducer bằng fixture giả lập.
8. Chuyển drift đã xác nhận thành integration/contract test.

Captured production traffic không nên tự động trở thành fixture có dữ liệu thật. Dữ liệu được lưu lại cần tuân thủ chính sách bảo mật và retention của tổ chức.

### Không gửi mọi traffic vào validator như một phép thử tuyệt đối

Traffic thực có thể chứa request bị cắt, retries, health checks, malformed probes hoặc phiên bản client cũ không còn được hỗ trợ. Phân loại nguồn traffic và client version trước khi biến một mismatch thành defect.

## 31. Phân biệt drift với behavior không được công bố

Một API có thể có behavior runtime mà spec không nói tới:

- Header phụ được thêm bởi gateway;
- Error response của reverse proxy;
- Debug endpoint chỉ bật ở local profile;
- Field nội bộ xuất hiện do serializer;
- Endpoint legacy chưa được hỗ trợ chính thức.

Không tự động thêm tất cả những gì runtime trả về vào OpenAPI. Hãy hỏi behavior này có được chủ ý hỗ trợ không, consumer nào được phép dựa vào nó, nó có thuộc public API boundary không, có yêu cầu security/privacy không và nó cần version/lifecycle nào.

Nếu behavior không được hỗ trợ, có thể cần loại bỏ hoặc chặn truy cập. Nếu behavior là public commitment, cập nhật đặc tả và test.

## 32. Ví dụ end-to-end: phát hiện response field bị đổi tên

OpenAPI baseline:

~~~yaml
StockResponse:
  type: object
  required: [sku, available]
  properties:
    sku:
      type: string
    available:
      type: integer
~~~

Controller trả DTO:

~~~java
public record StockResponse(
    String sku,
    Integer quantityAvailable
) {}
~~~

Runtime JSON:

~~~json
{
  "sku": "SKU-123",
  "quantityAvailable": 7
}
~~~

Quy trình phát hiện:

1. Integration test gọi GET /api/stocks/SKU-123 qua HTTP.
2. Validator dùng OpenAPI baseline 1.4.0.
3. Validation báo $.available required nhưng missing.
4. Report chỉ ra $.quantityAvailable là field bổ sung.
5. Team xác định đây là rename ngoài kế hoạch.
6. Sửa DTO/serialization để trả available hoặc triển khai migration có version nếu rename là chủ ý.
7. Chạy lại OpenAPI validation, Pact provider verification và SCC provider tests.
8. Publish application version/spec version tương ứng.

Nếu consumer hiện tại đọc available, sửa spec để đổi tên thành quantityAvailable sẽ chỉ làm tài liệu khớp runtime nhưng vẫn phá consumer. Quyết định phải dựa trên compatibility và release policy.

## 33. Ví dụ drift ở status và error schema

OpenAPI:

~~~yaml
responses:
  '404':
    description: Stock not found
    content:
      application/json:
        schema:
          $ref: '#/components/schemas/ErrorResponse'
~~~

Runtime controller trả:

~~~java
return ResponseEntity.ok(
    new ErrorResponse("STOCK_NOT_FOUND", "Stock item does not exist")
);
~~~

HTTP status 200 khiến consumer chỉ kiểm tra status có thể coi request thành công và xử lý body sai. Contract validation phải kiểm tra status lẫn schema; chỉ assert body code không đủ.

Sửa đúng phụ thuộc public API policy:

~~~java
return ResponseEntity.status(HttpStatus.NOT_FOUND)
    .body(new ErrorResponse(
        "STOCK_NOT_FOUND",
        "Stock item does not exist"
    ));
~~~

Sau đó test phải gọi request với SKU không tồn tại và xác nhận 404 cùng error body. Không chỉ test một method helper tạo ErrorResponse.

## 34. Chiến lược xử lý drift theo mức độ

| Mức | Ví dụ | Hành động |
| --- | --- | --- |
| Critical/security | Endpoint bỏ authentication so với spec | Chặn deploy, điều tra ngay. |
| Breaking contract | Xóa required field, đổi status/path | Chặn release hoặc yêu cầu migration/versioning. |
| Consumer-specific | Provider đổi field Pact consumer đang dùng | Provider verification fail, sửa hoặc phối hợp release. |
| Spec stale | Runtime mới được phê duyệt nhưng OpenAPI cũ | Cập nhật spec, changelog và version. |
| Non-breaking extension | Thêm field optional được consumer bỏ qua | Review compatibility và cập nhật baseline. |
| Environment-only | Gateway thêm prefix trong staging | Sửa cấu hình/validator target, không sửa API contract vội. |
| Unconfirmed traffic | Một response lạ từ sample | Tạo finding, tái tạo rồi mới phân loại. |

Không tự động fix drift bằng cách cập nhật OpenAPI cho mọi response thực tế. Điều đó có thể hợp thức hóa bug hoặc lộ behavior ngoài ý muốn thành public API.

## 35. Bài tập thực hành có đáp án

Một OpenAPI baseline mô tả:

~~~yaml
GET /api/reservations/{id}
200:
  application/json:
    required: [id, status, items]
    properties:
      id: string
      status: enum [PENDING, CONFIRMED]
      items: array
404:
  application/json:
    required: [code, message]
~~~

Runtime quan sát được:

~~~json
HTTP 200
{
  "id": "RES-1001",
  "status": "PROCESSING",
  "items": null,
  "createdBy": "checkout-service"
}
~~~

### Nhiệm vụ A — tìm mismatch

- status PROCESSING không nằm trong enum;
- items là null trong khi schema chỉ mô tả array;
- createdBy là field bổ sung chưa có trong schema;
- response status 200 vẫn khớp operation nhưng body không khớp schema.

### Nhiệm vụ B — phân loại

Hỏi owner:

- PROCESSING có phải trạng thái public mới được hỗ trợ không?
- items có thể null hay phải là []?
- createdBy có phải public field consumer được phép dựa vào không?
- Có consumer strict parser nào bị ảnh hưởng bởi field mới?

### Nhiệm vụ C — đề xuất xử lý

Nếu PROCESSING là trạng thái mới, cập nhật enum và consumer handling trước khi phát hành. Nếu items luôn là collection, sửa serializer/provider để trả [] khi không có phần tử. Chỉ thêm createdBy vào spec nếu đó là commitment có chủ ý.

### Nhiệm vụ D — thiết kế test

1. Test response PENDING với items rỗng.
2. Test response CONFIRMED có item.
3. Test 404 với ErrorResponse.
4. Test PROCESSING nếu state này được hỗ trợ.
5. Chạy validator trên runtime và provider contract tests.

### Câu hỏi tự kiểm tra

1. OpenAPI file hợp lệ có chứng minh runtime tuân thủ không?
2. OpenAPI diff giữa hai bản có trực tiếp kiểm tra application đang chạy không?
3. Vì sao phải gọi qua HTTP boundary để phát hiện serialization/security drift?
4. Runtime thêm field mới có luôn non-breaking không?
5. Traffic capture có thể được coi là nguồn sự thật duy nhất không?
6. Nếu spec cũ và runtime mới cùng thay đổi trong một pull request, cần baseline nào để kiểm tra consumer cũ?

**Đáp án:** (1) Không. (2) Không, đó là spec-to-spec. (3) Vì routing, filters, serialization và exception handling nằm ở boundary. (4) Không, strict consumers có thể reject. (5) Không; traffic có thể sampling, không đại diện hoặc chứa behavior lỗi. (6) Published spec và consumer contracts/versions còn được hỗ trợ.

## 36. Checklist phát hiện spec/runtime drift

- [ ] Chọn rõ OpenAPI/schema baseline và version.
- [ ] Xác định application build/version đang chạy.
- [ ] Ghi environment, profile, feature flags và security context.
- [ ] Test đúng method/path/query/header/body.
- [ ] Bao phủ success và error status quan trọng.
- [ ] Validate status, content type và headers được cam kết.
- [ ] Validate required fields, type, enum, format và constraints.
- [ ] Kiểm tra nested objects/arrays và optional/null/missing.
- [ ] Kiểm tra security requirements qua filter chain thật.
- [ ] Chạy qua HTTP boundary thay vì chỉ gọi service method.
- [ ] Dùng fixtures ổn định và reset dữ liệu.
- [ ] Phân biệt spec lint, spec diff và runtime conformance.
- [ ] Kết hợp Pact/SCC khi cần bảo vệ consumer interactions.
- [ ] Không coi pass một consumer pact là bằng chứng toàn bộ OpenAPI đã đúng.
- [ ] Không coi captured traffic là toàn bộ behavior được hỗ trợ.
- [ ] Normalize dynamic values có kiểm soát.
- [ ] Không mask header/field quan trọng.
- [ ] Báo mismatch theo operation, JSONPath, expected/actual và version.
- [ ] Phân loại drift trước khi sửa code hoặc spec.
- [ ] Có migration/version strategy cho breaking changes.
- [ ] Kiểm tra consumer versions còn deployed/released.
- [ ] Giữ secrets/PII khỏi logs và reports.
- [ ] Đưa runtime conformance vào CI với policy fail rõ ràng.
- [ ] Lưu test evidence có thể truy vết về build và spec.

## 37. Tổng kết

**Drift chỉ được phát hiện đáng tin cậy khi so sánh một baseline có chủ đích với behavior runtime được kích hoạt bởi request đại diện.** OpenAPI mô tả API rộng; Pact bảo vệ interactions mà consumer cần; Spring Cloud Contract tạo provider tests/stubs từ contract; integration tests và schema validators kiểm tra application thực sự trả gì.

~~~text
Published API specification
        |
        v
Build Spring application
        |
        v
Run representative HTTP scenarios
        |
        v
Capture status + headers + body
        |
        v
Validate against OpenAPI baseline
        |
        +--> Pact provider verification
        |
        +--> SCC provider contract tests
        |
        v
Classify drift: app / spec / environment / planned change
        |
        v
Fix, version, migrate and publish evidence
~~~

Ba nguyên tắc cần nhớ:

1. **Đừng nhầm spec validation với runtime validation.** File OpenAPI hợp lệ không chứng minh ứng dụng tuân thủ.
2. **Đừng sửa đặc tả chỉ để che bug runtime.** Phải xác định behavior nào được cam kết và consumer nào đang phụ thuộc.
3. **Dùng nhiều bằng chứng có chủ đích.** OpenAPI conformance, Pact/SCC và traffic observations bổ sung cho nhau, nhưng mỗi nguồn có giới hạn riêng.

Khi đưa drift detection vào integration tests và CI/CD, nhóm Java/Spring có thể phát hiện sớm response/status/header/schema sai, duy trì khả năng tương thích giữa các phiên bản consumer/provider và cập nhật API có kiểm soát.
