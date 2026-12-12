# OpenAPI mô tả hợp đồng HTTP và nhu cầu xác minh triển khai

OpenAPI là một định dạng đặc tả máy có thể đọc được để mô tả API HTTP. Một tài liệu OpenAPI có thể nêu endpoint, HTTP method, path/query/header parameters, request body, response status, response headers, schema dữ liệu, security scheme và ví dụ. Nhờ đó, consumer và provider có một mô tả chung về giao diện mà service công bố.

Tuy nhiên, **một tài liệu OpenAPI hợp lệ không tự chứng minh ứng dụng đang chạy tuân thủ đặc tả đó**. File YAML có thể parse thành công, schema có thể hợp lệ, client có thể được generate, nhưng controller vẫn trả sai status, thiếu field, dùng sai content type hoặc yêu cầu một header không được mô tả. Để biến OpenAPI thành bằng chứng contract testing, pipeline phải kiểm tra cả đặc tả lẫn request/response thực tế của implementation.

Bài thuộc chương **Đặc tả và lược đồ**, trong module thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là hiểu OpenAPI như hợp đồng HTTP, xác định phần nào đặc tả có thể biểu đạt, phân biệt kiểm tra tài liệu với xác minh runtime, và thiết kế quy trình kiểm tra triển khai trong CI/CD.

## 1. OpenAPI mô tả điều gì?

Một API HTTP không chỉ là danh sách URL. Consumer cần biết cách gọi endpoint và hình dạng dữ liệu trao đổi. OpenAPI mô tả những thành phần quan trọng của giao diện đó:

- **Paths và operations:** tài nguyên, path và HTTP methods như GET, POST, PUT, PATCH, DELETE.
- **Parameters:** path, query, header và cookie parameters.
- **Request body:** media type và schema của payload gửi lên.
- **Responses:** status code, headers, media type và schema body cho từng kết quả.
- **Components:** schema, parameters, responses, security schemes và các thành phần tái sử dụng.
- **Security:** cơ chế như HTTP bearer, API key hoặc OAuth2.
- **Servers:** địa chỉ server theo môi trường hoặc cấu hình.
- **Examples:** dữ liệu ví dụ để hiểu cách sử dụng operation.

Ví dụ, consumer gọi GET /api/stock/SKU-42 có thể cần biết path parameter sku là bắt buộc và phải có định dạng nào; request có cần Accept: application/json không; thành công trả 200 với field nào; SKU không tồn tại trả 404 theo schema lỗi nào; endpoint yêu cầu Bearer token hay không.

OpenAPI cung cấp một mô tả có cấu trúc để công cụ có thể phân tích, tạo tài liệu, sinh client/server scaffolding và kiểm tra sự phù hợp của request/response.

## 2. OpenAPI là hợp đồng giao diện, không phải toàn bộ hành vi nghiệp vụ

Đặc tả thường mô tả điều consumer có thể quan sát ở ranh giới HTTP. Nó có thể nêu rằng một request hợp lệ tới endpoint trả 200 với một schema cụ thể. Nhưng nó không tự mô tả đầy đủ mọi quy tắc nghiệp vụ nội bộ.

Ví dụ, schema có thể nói:

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

Đặc tả có thể quy định availableQuantity là số nguyên không âm. Tuy nhiên, chỉ nhìn schema chưa biết hệ thống tính tồn kho theo kho nào, có trừ hàng đã được giữ chỗ hay không, dữ liệu nhất quán trong bao lâu, hai request đồng thời có thể giữ cùng một đơn vị hàng hay không, hoặc người dùng nào có quyền xem kho nào.

Những quy tắc đó cần mô tả bổ sung bằng tài liệu nghiệp vụ, ví dụ, test nghiệp vụ, event/sequence contract hoặc các kiểm thử chuyên biệt.

**Không nên nhồi toàn bộ logic nghiệp vụ vào schema.** OpenAPI nên làm rõ giao diện HTTP và các ràng buộc có thể kiểm tra ở biên; những điều không thể biểu đạt chính xác bằng schema cần có bằng chứng kiểm thử khác.

## 3. Một OpenAPI document tối thiểu

Ví dụ sau dùng OpenAPI 3.1.0 để mô tả API tồn kho:

```yaml
openapi: 3.1.0
info:
  title: Inventory API
  version: 2.8.0
servers:
  - url: https://inventory.example.test
paths:
  /api/stock/{sku}:
    get:
      operationId: getStock
      summary: Read available stock for a SKU
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
            minLength: 1
      responses:
        "200":
          description: Stock was found
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/StockResponse"
        "404":
          description: SKU was not found
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ApiError"
components:
  schemas:
    StockResponse:
      type: object
      required:
        - sku
        - availableQuantity
      properties:
        sku:
          type: string
        availableQuantity:
          type: integer
          minimum: 0
    ApiError:
      type: object
      required:
        - code
        - message
      properties:
        code:
          type: string
        message:
          type: string
```

Đây là ví dụ rút gọn. Một tài liệu production có thể bổ sung descriptions, examples, headers, security, pagination, error cases, reusable parameters và schema đầy đủ.

Với GET /api/stock/{sku}, operationId là tên định danh ổn định cho operation trong tooling; sku nằm trong path nên required true; response 200 có media type application/json; body 200 phải phù hợp StockResponse; response 404 có body phù hợp ApiError.

Nếu ứng dụng trả 200 nhưng body thiếu availableQuantity, response không phù hợp schema. Nếu ứng dụng trả 404 nhưng không có body trong khi đặc tả yêu cầu JSON error body, implementation cũng không tuân thủ mô tả.

## 4. Phân biệt ba loại kiểm tra OpenAPI

Cùng một file OpenAPI có thể tham gia nhiều bước kiểm tra. Các bước này trả lời những câu hỏi khác nhau:

| Loại kiểm tra | Đối tượng | Câu hỏi |
|---|---|---|
| Document validation | File YAML/JSON | Tài liệu có đúng cấu trúc OpenAPI và schema dialect không? |
| Design/lint review | Nội dung đặc tả | API có tuân thủ quy ước thiết kế, naming, error format và security policy không? |
| Runtime conformance | Request/response thực tế | Ứng dụng đang chạy có tuân thủ operation và schema được mô tả không? |

Document validation có thể PASS khi tài liệu hoàn toàn hợp lệ về cú pháp nhưng mô tả sai implementation. Lint có thể PASS theo quy ước nhưng endpoint thật vẫn trả sai status. Chỉ runtime conformance mới đối chiếu hành vi HTTP thực tế với đặc tả.

Vì vậy, pipeline contract testing nên có các bước riêng và báo kết quả riêng. Không gộp tất cả thành một dòng OpenAPI test passed mà không cho biết tài liệu, style hay runtime đã được kiểm tra.

## 5. OpenAPI khác Pact ở đâu?

OpenAPI thường là một mô tả API do provider công bố hoặc được quản lý theo cách design-first. Nó có thể mô tả toàn bộ public API và các response mà provider hỗ trợ.

Pact là một dạng consumer-driven contract: consumer ghi lại những interaction mà chính consumer cần, sau đó provider xác minh các interaction đó. Pact Broker quản lý Pact versions, verification results và compatibility Matrix.

| Khía cạnh | OpenAPI | Pact |
|---|---|---|
| Góc nhìn | Mô tả giao diện API | Mô tả interaction consumer thực sự dùng |
| Phạm vi | Có thể bao phủ nhiều operations của API | Tập trung vào các interactions đã được consumer ghi nhận |
| Nguồn phổ biến | Provider/design team hoặc API governance | Consumer tests |
| Kiểm tra cấu trúc | Schema và operation definition | Request/response matching theo Pact |
| Xác minh provider | Cần runtime conformance/test integration | Provider verifier chạy interactions trong Pact |
| Quản lý compatibility | Cần tooling/policy bổ sung | Pact Broker Matrix và deployment records |

Hai cách tiếp cận có thể bổ sung nhau:

- OpenAPI giúp công bố API tổng thể, tạo tài liệu và client SDK.
- Pact giúp kiểm tra các nhu cầu giao tiếp cụ thể giữa consumer versions và provider versions.

OpenAPI hợp lệ không thay thế Pact provider verification nếu tổ chức dùng Broker để quản lý compatibility giữa các participant. Ngược lại, một số Pact interactions PASS không chứng minh toàn bộ public API đã được mô tả đầy đủ trong OpenAPI.

## 6. OpenAPI khác Spring Cloud Contract ở đâu?

Spring Cloud Contract cung cấp DSL và plugin để sinh provider tests cùng stub mappings. OpenAPI là format mô tả API; nó không tự tạo toàn bộ SCC workflow.

| Khía cạnh | OpenAPI | Spring Cloud Contract |
|---|---|---|
| Vai trò | API description/specification | Framework/tooling cho contract tests và stubs |
| Source | YAML/JSON OpenAPI document | Contract DSL hoặc nguồn contract được cấu hình |
| Generated output | Client/server code, docs hoặc artifacts tùy generator | Provider tests và stub mappings |
| Provider verification | Phải tích hợp validator/test harness | Generated verifier tests chạy trên provider |
| Consumer stubs | Cần công cụ tạo/mock từ spec hoặc test server | Stubs JAR và Stub Runner |
| Build gate | Tooling/lint/runtime validator | Generated test execution và publish policy |

Có thể dùng OpenAPI làm nguồn mô tả chính rồi xây runtime validator hoặc chuyển đổi sang một workflow khác. Tuy nhiên, không nên giả định SCC plugin tự động hiểu mọi chi tiết OpenAPI chỉ vì dự án có openapi.yaml. Nếu dùng converter/plugin, cần kiểm tra rõ phạm vi OpenAPI version và các keyword được hỗ trợ.

## 7. Đặc tả phải rõ request parameters

Mỗi parameter cần mô tả đúng vị trí, tên, kiểu, tính bắt buộc và quy tắc serialize.

Ví dụ:

```yaml
parameters:
  - name: sku
    in: path
    required: true
    schema:
      type: string
      minLength: 1
  - name: warehouse
    in: query
    required: false
    schema:
      type: string
  - name: X-Tenant-Id
    in: header
    required: true
    schema:
      type: string
```

Nếu provider thực tế yêu cầu X-Tenant-Id nhưng OpenAPI không mô tả, consumer có thể sinh client mà không gửi header cần thiết. Nếu OpenAPI đánh dấu parameter là optional trong khi provider từ chối request thiếu nó, đó là sai lệch contract.

Cần kiểm tra path parameter phải được đánh dấu required; query parameter có default hay không; array/object parameter được serialize theo style/explode nào; header có semantics HTTP phù hợp; parameter có bị lặp tên ở nhiều vị trí gây mơ hồ không; kiểu và format có được client/server tooling hỗ trợ nhất quán không.

## 8. Đặc tả request body và media type

OpenAPI mô tả request body theo media type:

```yaml
requestBody:
  required: true
  content:
    application/json:
      schema:
        $ref: "#/components/schemas/ReserveStockRequest"
      examples:
        reserveTwo:
          value:
            sku: SKU-42
            quantity: 2
```

Schema có thể quy định:

```yaml
ReserveStockRequest:
  type: object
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
```

requestBody.required true nói rằng body phải xuất hiện. Mảng required trong object schema nói rằng các property đó phải có trong JSON object. Đây là hai cấp độ khác nhau.

Một request có thể có body nhưng thiếu quantity; request đó vẫn vi phạm schema. Một request có đủ field nhưng gửi Content-Type text/plain trong khi operation chỉ mô tả application/json cũng không phù hợp media type.

## 9. Response phải mô tả theo status code và content type

Không nên chỉ khai báo response thành công. Consumer cần biết các kết quả lỗi có cấu trúc nào.

Ví dụ:

```yaml
responses:
  "200":
    description: Stock found
    content:
      application/json:
        schema:
          $ref: "#/components/schemas/StockResponse"
  "400":
    description: Invalid request
    content:
      application/json:
        schema:
          $ref: "#/components/schemas/ApiError"
  "401":
    description: Authentication required
  "404":
    description: SKU not found
    content:
      application/json:
        schema:
          $ref: "#/components/schemas/ApiError"
  "500":
    description: Unexpected server error
    content:
      application/json:
        schema:
          $ref: "#/components/schemas/ApiError"
```

Một số response có thể không có body, như 204 No Content. Không nên gắn schema body vào status không có payload. Response headers như Location, ETag hoặc Retry-After cũng cần được mô tả nếu consumer phụ thuộc vào chúng.

Nếu provider trả status không được mô tả, runtime validator có thể báo operation response không được đặc tả. Nhóm API cần quyết định có bổ sung response đó vào OpenAPI hay implementation đang trả status ngoài cam kết.

## 10. Required, optional, absent và null

Schema phải diễn đạt đúng sự khác nhau giữa field bắt buộc, field có thể vắng mặt và field có thể nhận null.

Trong OpenAPI 3.1 với JSON Schema dialect tương thích, một field có thể cho phép null bằng type union:

```yaml
properties:
  displayName:
    type:
      - string
      - "null"
```

Nếu field không nằm trong required, property có thể vắng mặt. Nếu field có trong required và schema cho phép null, property phải xuất hiện nhưng giá trị có thể là null.

Trong OpenAPI 3.0, cách diễn đạt nullable khác, thường dùng nullable: true với một type cụ thể. Không sao chép cú pháp giữa 3.0 và 3.1 mà không kiểm tra phiên bản và tooling.

| Trạng thái JSON | Ý nghĩa |
|---|---|
| Field không có trong object | Absent; có thể hợp lệ nếu không required |
| displayName: null | Explicit null; chỉ hợp lệ nếu schema cho phép null |
| displayName: "" | String rỗng; khác null và absent |
| displayName: "An" | String có giá trị |

Một schema mơ hồ có thể làm generated client, validator và provider hiểu khác nhau. Cần xác định semantics mà consumer thật sự cần và tạo test cho các trường hợp đó.

## 11. Reuse schema bằng components và $ref

Một API thường dùng chung schema cho nhiều operations. OpenAPI hỗ trợ định nghĩa trong components rồi tham chiếu:

```yaml
components:
  schemas:
    StockResponse:
      type: object
      required: [sku, availableQuantity]
      properties:
        sku:
          type: string
        availableQuantity:
          type: integer
          minimum: 0
paths:
  /api/stock/{sku}:
    get:
      responses:
        "200":
          description: Stock found
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/StockResponse"
```

Reuse giúp giảm trùng lặp, nhưng thay đổi một schema dùng chung có thể ảnh hưởng nhiều operations. Trước khi sửa schema, cần tìm các nơi tham chiếu trong cùng tài liệu và đánh giá consumer impact bằng tooling hoặc test phù hợp.

External $ref có thể trỏ tới file khác hoặc URL. Pipeline cần resolve được reference trong môi trường build, tránh phụ thuộc một URL không ổn định hoặc tài liệu private không có credential. Với release, nên pin revision của external spec và lưu provenance.

## 12. Schema constraint có thể kiểm tra được gì?

OpenAPI schema có thể biểu đạt nhiều ràng buộc cấu trúc:

- type: string, integer, number, boolean, object, array.
- required: property bắt buộc.
- enum: tập giá trị cho phép.
- minimum/maximum: giới hạn số.
- minLength/maxLength: độ dài chuỗi.
- pattern: regex cho string.
- minItems/maxItems: kích thước array.
- uniqueItems: phần tử array không trùng theo semantics schema.
- format: gợi ý định dạng như date, date-time, email hoặc UUID.
- additionalProperties: kiểm soát property không khai báo theo schema.

Ví dụ:

```yaml
StockResponse:
  type: object
  additionalProperties: false
  required:
    - sku
    - availableQuantity
  properties:
    sku:
      type: string
      pattern: "^[A-Z0-9-]+$"
    availableQuantity:
      type: integer
      minimum: 0
```

Nếu bật additionalProperties false, response có thêm field ngoài schema có thể bị validator từ chối. Điều này có thể làm API khó mở rộng nếu consumer không cần giới hạn chặt. Nên quyết định rõ policy: consumer có được bỏ qua field mới hay provider phải giữ schema đóng.

format có thể được validator xử lý như annotation hoặc assertion tùy dialect/tooling. Nếu format là điều kiện bắt buộc, hãy xác nhận validator thực sự enforce nó; đừng chỉ dựa vào việc OpenAPI document chứa format: uuid.

## 13. oneOf, anyOf và allOf trong response polymorphic

API có thể trả nhiều dạng response theo discriminator hoặc trạng thái.

- oneOf: dữ liệu phải phù hợp đúng một schema trong danh sách.
- anyOf: dữ liệu phải phù hợp ít nhất một schema.
- allOf: dữ liệu phải phù hợp tất cả schema được kết hợp.

Khi sử dụng composition, cần kiểm tra JSON Schema dialect và validator version. Một schema có nhiều nhánh chồng lấn có thể khiến oneOf thất bại dù payload trông hợp lý.

Nếu dùng discriminator để ánh xạ subtype, phải kiểm tra generated client và runtime validator có hỗ trợ theo cách dự án mong đợi hay không. Tài liệu hiển thị đúng chưa đủ; consumer deserialization cũng phải được test.

## 14. Security scheme và security requirements

OpenAPI có thể mô tả cách xác thực:

```yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
security:
  - bearerAuth: []
```

Đặt security ở cấp root áp dụng mặc định cho operations, trừ khi operation override. Một operation có thể dùng security: [] để chỉ rõ endpoint không yêu cầu security theo đặc tả.

Tuy nhiên, OpenAPI security scheme chủ yếu mô tả cơ chế và requirement. Nó không xác minh JWT signature, token expiry, issuer, audience hay role policy của provider. Các kiểm tra đó cần security integration tests hoặc test runtime phù hợp.

Runtime conformance có thể kiểm tra request thiếu Authorization có trả status được mô tả không, nhưng việc xác minh nội dung token là một concern khác. Dùng test token/identity provider giả lập phù hợp; không đưa credential production vào contract examples.

## 15. Examples giúp hiểu contract nhưng không tự tạo coverage

OpenAPI example hoặc examples giúp consumer hiểu request/response hợp lệ. Một example có thể được dùng để tạo mock hoặc test data, nhưng **một example không phải toàn bộ test suite**.

Ví dụ availableQuantity: 5 không kiểm tra quantity bằng 0, SKU không tồn tại, request thiếu sku, header tenant bị thiếu, response 503 khi dependency tạm unavailable hoặc payload có field null.

Nhóm cần chọn examples và test cases phản ánh các tương tác quan trọng. Có thể sinh test data từ schema, nhưng vẫn cần xác định expected behavior và assertion.

## 16. Document validation: kiểm tra file OpenAPI trước tiên

Bước đầu tiên là xác nhận YAML/JSON có thể parse và tuân thủ cấu trúc OpenAPI version được khai báo.

Các lỗi có thể phát hiện:

- Thiếu openapi hoặc info.
- Path item/operation sai cấu trúc.
- Response không có description.
- Reference không resolve.
- Schema keyword sai vị trí.
- Dùng cú pháp 3.1 trong document khai báo 3.0.
- YAML indentation hoặc duplicate keys.

Một linter/parser có thể chạy trong CI và fail nếu document không hợp lệ. Nhưng kết quả chỉ chứng minh **đặc tả hợp lệ**, chưa chứng minh provider implementation tuân thủ nó.

OpenAPI 3.0 và 3.1 có khác biệt về schema dialect và cách mô tả null. Tooling có thể hỗ trợ không đồng đều. Ghi rõ version, pin validator/generator version và nâng cấp có kiểm soát để tránh cùng tài liệu được hiểu khác nhau giữa developer và CI.

## 17. Lint và review design contract

Lint kiểm tra quy ước thiết kế, ví dụ:

- Mọi operation có operationId.
- Error responses tuân theo một format chung.
- Path naming nhất quán.
- Mọi request/response quan trọng có description.
- Security requirements được khai báo rõ.
- Không dùng schema quá rộng như type object không có properties nếu không chủ ý.
- Không tham chiếu URL ngoài không kiểm soát.
- Breaking changes phải có review.

Lint rules có thể là quy tắc tổ chức, không phải quy tắc bắt buộc của OpenAPI Specification. Một tài liệu có thể hợp lệ theo chuẩn nhưng fail lint nội bộ. Report cần nói rõ lỗi thuộc chuẩn, policy hay style.

## 18. Runtime conformance: xác minh implementation đang chạy

Để kiểm tra provider thực sự tuân thủ OpenAPI, test cần:

1. Đọc OpenAPI document đúng version.
2. Khởi động provider trong test environment.
3. Gửi request tới operation được chọn.
4. Thu thập status, headers và body.
5. Xác định operation tương ứng với request.
6. Kiểm tra response status có được mô tả không.
7. Kiểm tra media type và response headers liên quan.
8. Validate body theo schema response.
9. Lưu request/response và diagnostic phù hợp.
10. Fail build khi có mismatch.

```mermaid
flowchart TD
    A[OpenAPI document] --> B[Resolve operation and schemas]
    C[Start Spring provider] --> D[Send HTTP request]
    D --> E[Capture actual response]
    B --> F[Runtime conformance validator]
    E --> F
    F --> G{Conforms?}
    G -->|Yes| H[Record PASS evidence]
    G -->|No| I[Report status/header/schema mismatch]
```

Không phải mọi operation đều cần test bằng cùng một cách. Có thể chọn các operation có rủi ro cao, tạo test từ examples, hoặc dùng generated clients/test data. Điều quan trọng là report phải cho biết phạm vi operations đã kiểm tra; không suy rộng một vài test PASS thành toàn bộ API đã được xác minh.

## 19. Kiểm tra response status trước khi validate body

Validator cần xác định status thực tế có response definition tương ứng không.

Ví dụ OpenAPI mô tả 200, 404 và 500. Provider trả 202 Accepted có thể là mismatch nếu không có response 202 hoặc default response phù hợp.

OpenAPI cho phép khai báo response theo status cụ thể, response range như 2XX trong các phiên bản hỗ trợ, và default cho response không được mô tả riêng. Tooling có thể có giới hạn riêng trong cách chọn response.

Sau khi chọn đúng response definition, validator kiểm tra headers và content theo response đó. Nếu response không có content, không nên cố parse body như JSON.

| Actual response | OpenAPI expectation | Kết luận |
|---|---|---|
| 200 + đúng JSON schema | 200 JSON | PASS cho interaction |
| 200 + thiếu required field | 200 JSON | Schema mismatch |
| 200 + text/plain | 200 application/json | Media type mismatch |
| 404 + đúng error body | 404 JSON error | PASS cho interaction |
| 404 + HTML proxy page | 404 JSON error | Content mismatch |
| 202 không được mô tả | Chỉ có 200/404 | Status mismatch |
| 204 có body JSON | 204 không content | Response semantics mismatch |

## 20. Kiểm tra request theo OpenAPI

Runtime validator có thể kiểm tra request consumer gửi:

- Method và path có khớp operation không.
- Path/query/header parameters có đúng kiểu và required constraints không.
- Request media type có được operation hỗ trợ không.
- Body có validate theo schema không.
- Security requirement có được đáp ứng ở mức kiểm tra phù hợp không.

Điều này đặc biệt hữu ích khi kiểm tra consumer adapter. Ví dụ, consumer có thể serialize quantity thành string "2" thay vì integer 2, hoặc gửi sai query parameter name.

Có thể đặt request validation trong consumer integration tests hoặc API gateway test. Tuy nhiên, cần xác định test đang kiểm tra consumer request hay provider response; hai hướng này tạo ra hai loại bằng chứng khác nhau.

## 21. Tích hợp OpenAPI validator vào Java/Spring tests

Một cách tổ chức là tạo test harness đọc OpenAPI spec, khởi động Spring Boot provider và dùng một thư viện validator tương thích để so sánh request/response với operation tương ứng.

Ví dụ cấu trúc test ở mức khái niệm:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryOpenApiConformanceTest {

    @LocalServerPort
    int port;

    @Test
    void getStockResponseConformsToOpenApi() {
        // 1. Prepare deterministic provider state.
        // 2. Send GET /api/stock/SKU-42 to the running application.
        // 3. Capture status, headers and response body.
        // 4. Resolve GET /api/stock/{sku} in the OpenAPI document.
        // 5. Validate the actual response against the selected response schema.
        // 6. Fail with a diagnostic if the response does not conform.
    }
}
```

Đây là khung minh họa, không phải API hoàn chỉnh của một validator cụ thể. Mỗi thư viện có cách load OpenAPI, resolve operation, capture response và validate khác nhau. Chọn thư viện hỗ trợ đúng OpenAPI version, schema dialect, parameter serialization và media types mà dự án dùng.

Nếu mục tiêu là xác minh provider, request phải đi tới controller/service/serializer thật. Có thể dùng test database hoặc Testcontainers cho persistence và fake outbound dependency không thuộc boundary. Không mock controller để trả sẵn response đúng schema.

## 22. Dùng MockMvc hay HTTP thật?

| Cách test | Ưu điểm | Giới hạn |
|---|---|---|
| MockMvc | Nhanh, không cần TCP port, kiểm tra Spring MVC mapping/serialization | Không kiểm tra HTTP server socket hoặc proxy |
| WebTestClient bind to application | Hữu ích cho WebFlux và một số integration setup | Phải xác định bind mode và server thực tế |
| RANDOM_PORT + HTTP client | Kiểm tra HTTP server thật trong ứng dụng | Tốn tài nguyên hơn; cần readiness/port lifecycle |
| Deployed environment test | Kiểm tra ingress/gateway/network path | Dễ phụ thuộc môi trường và dữ liệu ngoài |

OpenAPI mô tả giao diện HTTP bên ngoài. Nếu muốn xác minh toàn bộ behavior trên wire, test nên gửi HTTP thật vào provider. MockMvc vẫn hữu ích cho contract conformance ở Spring MVC layer, nhưng không chứng minh các thành phần mạng bên ngoài app.

## 23. OpenAPI và Spring Boot: giữ spec đồng bộ với code

Một dự án Spring Boot có thể quản lý OpenAPI theo hai hướng:

**Design-first:** file OpenAPI được review như source contract; implementation phải tuân thủ tài liệu. Code generation hoặc validator có thể hỗ trợ.

**Code-first:** annotation/model trong Spring code được dùng để sinh OpenAPI document, ví dụ qua thư viện tích hợp springdoc-openapi. Spec sinh ra vẫn cần được review và kiểm tra vì annotation không tự bảo đảm semantics đúng.

Dù chọn hướng nào, CI nên lưu artifact OpenAPI versioned cùng provider build. Nếu spec được sinh từ application, hãy tạo nó từ đúng commit/build đang kiểm tra, không tải tài liệu từ server đang chạy một version khác.

Với design-first, API owner review OpenAPI diff, generated client/interface có thể được cập nhật, runtime tests kiểm tra implementation và breaking changes được đánh giá trước release.

Với code-first, controller/DTO annotations mô tả endpoint; build sinh OpenAPI artifact; lint và diff kiểm tra thay đổi; runtime conformance kiểm tra response thực tế. Không để generated spec bị bỏ quên hoặc khác với artifact release.

## 24. OpenAPI Generator không phải runtime conformance verifier

OpenAPI Generator có thể tạo client SDK, server stubs hoặc code models từ OpenAPI document. Điều đó hữu ích nhưng không tự chứng minh server đang chạy tuân thủ tài liệu.

Ví dụ generated client có thể deserialize availableQuantity thành integer vì schema nói như vậy. Nếu provider trả string, client có thể lỗi khi chạy. Việc generate client thành công chỉ cho biết generator đã đọc được spec và tạo source theo template; cần chạy consumer/provider tests để kiểm tra thực tế.

Tương tự, server interface được sinh từ OpenAPI không tự đảm bảo controller implementation trả đúng response. Phải có test thực thi và validator.

## 25. Dùng OpenAPI để sinh consumer test data

Schema và examples có thể hỗ trợ tạo request/response test cases:

- Example request hợp lệ cho từng operation.
- Boundary values từ minimum, maximum, minLength, maxLength.
- Enum values và giá trị ngoài enum.
- Required property bị thiếu.
- Null và absent nếu schema phân biệt.
- Array rỗng, array vượt min/max items.
- Format như UUID/date-time.

Tuy nhiên, generated test data không tự biết expected business outcome nếu spec chỉ mô tả schema. Ví dụ quantity âm có thể bị schema từ chối, nhưng status nên là 400 hay 422 cần được quy định trong responses.

Tạo test cases từ schema nên kết hợp với expected response definitions và test oracle rõ ràng. Nếu chỉ gửi random payload và kiểm tra server không crash, đó chưa phải contract conformance đầy đủ.

## 26. Compatibility: thay đổi OpenAPI có phá vỡ consumer không?

Một thay đổi schema có thể ảnh hưởng consumer ngay cả khi OpenAPI document vẫn hợp lệ.

| Thay đổi | Rủi ro thường gặp |
|---|---|
| Xóa response field consumer đang dùng | Breaking |
| Đổi field type từ integer sang string | Breaking |
| Thêm required request field | Có thể breaking với consumer cũ |
| Thêm optional response field | Thường tương thích nếu consumer bỏ qua field lạ |
| Thu hẹp enum response | Có thể breaking với consumer xử lý giá trị cũ |
| Bỏ response status consumer dựa vào | Breaking |
| Đổi path hoặc HTTP method | Breaking |
| Đổi field nullable thành non-null | Có thể breaking |
| Thêm response error mới | Có thể ảnh hưởng nếu consumer xử lý status không xác định |
| Nới constraint request | Thường không phá consumer nhưng cần policy |

Không phải mọi thay đổi additive đều an toàn. Ví dụ, thêm một enum value có thể làm generated consumer code dùng exhaustive switch thất bại hoặc đưa ứng dụng vào nhánh không xử lý. Cần hiểu cách consumer parse và xử lý response.

## 27. OpenAPI diff và breaking-change checks

Có thể chạy công cụ so sánh hai phiên bản OpenAPI:

- Base spec từ branch/release trước.
- Candidate spec từ pull request/build hiện tại.
- Report về operation/schema changes.
- Policy quyết định thay đổi nào được phép.

Một pipeline có thể lấy OpenAPI artifact của base version; sinh candidate OpenAPI từ source revision mới; validate cả hai document; chạy linter; chạy breaking-change diff; chạy runtime conformance tests trên provider; lưu report và spec artifact; chỉ cho phép release khi policy đạt.

OpenAPI diff tool thường dùng heuristic về compatibility. Một thay đổi có thể bị đánh dấu breaking theo schema rules nhưng vẫn tương thích với một consumer cụ thể; ngược lại, một thay đổi không bị đánh dấu breaking vẫn có thể phá consumer do semantic behavior. Vì vậy diff là tín hiệu review, không thay thế consumer-driven verification.

## 28. OpenAPI và Pact Broker có thể phối hợp thế nào?

OpenAPI mô tả API tổng thể. Pact Broker theo dõi interactions cụ thể của consumer versions và provider verification results.

Một pipeline kết hợp có thể publish OpenAPI artifact theo provider release/build; lint và diff OpenAPI để kiểm tra API governance; consumer tạo Pact từ các interactions thực sự dùng và publish lên Broker; provider verification chạy Pact interactions và publish results; Pact Broker Matrix cho biết provider version có tương thích với consumer versions liên quan không; deployment gate dùng can-i-deploy cho environment đích.

Không nên đưa OpenAPI document vào Broker rồi giả định nó tự tạo Pact verification result. Pact Broker không tự chạy runtime validation chỉ vì nhận được một spec. Hai loại bằng chứng cần được lưu và liên kết theo provider version/source commit.

## 29. OpenAPI và Spring Cloud Contract có thể phối hợp thế nào?

Nếu tổ chức chọn OpenAPI làm API design source nhưng dùng SCC cho provider tests/stubs, cần xác định cơ chế chuyển đổi hoặc đồng bộ:

1. OpenAPI được review và version hóa.
2. Tooling tạo test cases hoặc contract source theo mapping được xác định.
3. Generated provider tests chạy trên application thật.
4. Stub mappings được sinh và publish theo version.
5. Consumer dùng stub theo version cụ thể.
6. Pipeline lưu liên kết giữa OpenAPI revision và SCC contract/stub artifact.

Không giả định chuyển đổi OpenAPI sang SCC hoàn hảo. Một OpenAPI schema có thể chứa composition, security, callback hoặc constraints mà converter không hỗ trợ đầy đủ. Phải kiểm tra những phần bị bỏ qua hoặc thay đổi semantics.

Nếu không có converter phù hợp, có thể dùng OpenAPI runtime validator song song với SCC cho những interactions cần consumer-driven stubs. Cần tránh tạo hai source contract độc lập rồi để chúng trôi lệch.

## 30. Những phần OpenAPI không mô tả đầy đủ

OpenAPI chủ yếu mô tả giao diện HTTP request/response. Một số behavior cần cơ chế khác:

- **Message/event contract:** Kafka, AMQP hoặc message broker cần schema/event contract phù hợp.
- **Ordering và timing:** thứ tự event, eventual consistency và timeout thường cần sequence/behavior tests.
- **Idempotency semantics:** header có thể được mô tả, nhưng quy tắc lặp request cần test nghiệp vụ.
- **Concurrency:** race condition và transaction isolation cần integration tests.
- **Side effects:** gửi email, thanh toán, cập nhật database cần test riêng.
- **Business invariants:** quy tắc nghiệp vụ liên quan nhiều resource cần scenario tests.
- **Consumer-specific expectations:** một consumer chỉ dùng một phần API; Pact có thể mô tả interaction cụ thể hơn.

Nếu provider có cả HTTP API và async messages, không nên dùng một OpenAPI document để thay thế event schema. Có thể dùng OpenAPI cho HTTP và AsyncAPI hoặc schema registry/event contract cho messaging.

## 31. Test negative cases và error contract

Một contract tốt cần xác định các lỗi consumer có thể gặp. Ví dụ:

```yaml
responses:
  "400":
    description: Invalid quantity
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
  "409":
    description: Reservation conflict
    content:
      application/problem+json:
        schema:
          $ref: "#/components/schemas/Problem"
```

Provider runtime tests cần tạo điều kiện tương ứng để xác minh mỗi response. Không chỉ test 200 rồi kết luận toàn bộ operation conformant.

Cần thống nhất error schema có field nào bắt buộc; code là machine-readable hay message text; correlation ID có được trả lại không; validation error có cấu trúc ổn định không; retryable error có được phân biệt không; error response có chứa dữ liệu nhạy cảm không.

Nếu provider trả stack trace hoặc HTML error page trong khi OpenAPI mô tả Problem JSON, đó là mismatch cần phát hiện.

## 32. Kiểm tra security và dữ liệu test

Khi runtime validator chạy trên provider, test cần dùng dữ liệu xác định và credential test. Không gọi production endpoints hoặc sử dụng dữ liệu thật chỉ để tạo response phù hợp schema.

Với Spring Boot:

- Dùng profile contract hoặc test.
- Dùng database test/Testcontainers nếu persistence thuộc phạm vi.
- Seed fixture độc lập cho từng operation.
- Fake outbound dependency không thuộc boundary.
- Cấp token test hoặc identity giả lập có kiểm soát.
- Tắt scheduled jobs không liên quan.
- Không log authorization token hoặc payload nhạy cảm.

OpenAPI có thể chứa examples, nhưng không dùng thông tin cá nhân hoặc credential thật trong examples. Đặc tả thường được chia sẻ rộng trong tổ chức; không nhúng secret vào server URLs hay extension fields.

## 33. Tách lỗi validator khỏi lỗi provider/hạ tầng

Một runtime conformance test có thể thất bại vì nhiều nguyên nhân:

| Dấu hiệu | Phân loại ban đầu | Cách điều tra |
|---|---|---|
| OpenAPI YAML parse error | Document | Kiểm tra cú pháp/version |
| $ref không resolve | Document/build input | Kiểm tra relative path, external ref và packaging |
| Provider port connection refused | Test infrastructure | Kiểm tra Spring startup/port |
| Database fixture setup fail | Test dependency/state | Kiểm tra database readiness và transaction |
| HTTP 200 nhưng thiếu required field | Runtime contract mismatch | Kiểm tra DTO/mapper/serializer |
| HTTP 200 với content type sai | Runtime contract mismatch | Kiểm tra controller/produces/converter |
| HTTP 404 operation không có trong spec | Runtime/spec mismatch | Kiểm tra route hoặc tài liệu |
| Validator không hỗ trợ schema keyword | Tooling limitation | Kiểm tra version/dialect và chọn validator phù hợp |
| Broker không truy cập được | Pact workflow infrastructure | Kiểm tra Broker URL/credential/network |
| Generated client compile fail | Code generation/tooling | Kiểm tra generator version và schema |

Không coi mọi test exit code khác 0 là breaking change. Báo rõ giai đoạn fail và loại bằng chứng chưa được tạo. Nếu validator không hỗ trợ một keyword, không được bỏ qua nó rồi báo PASS toàn bộ spec.

## 34. Một pipeline OpenAPI conformance cho Spring Boot

Một pipeline provider có thể được tổ chức như sau:

```mermaid
flowchart TD
    A[Checkout provider commit] --> B[Generate or load OpenAPI]
    B --> C[Validate document]
    C --> D[Lint and review diff]
    D --> E[Build Spring Boot provider]
    E --> F[Start isolated test environment]
    F --> G[Run runtime conformance tests]
    G --> H{All selected operations conform?}
    H -->|No| X[Fail build and retain diagnostics]
    H -->|Yes| I[Publish OpenAPI artifact and reports]
    I --> J[Publish provider artifact]
    J --> K[Compatibility/deployment gates]
```

Một pipeline đầy đủ nên ghi source commit và provider version; OpenAPI document version/hash; validator/linter version; các operations đã được kiểm tra; request/response examples hoặc test case IDs; runtime conformance report; provider artifact digest; Pact/SCC verification evidence nếu workflow sử dụng; build URL và deployment target.

Nếu chỉ chạy document validation và lint, report phải ghi đúng hai bước đó. Không ghi provider verified nếu chưa chạy request/response trên implementation.

## 35. Ví dụ kiểm tra một operation end-to-end

Với GET /api/stock/SKU-42, test có thể làm:

1. Khởi động inventory-service trong Spring Boot test context.
2. Tạo fixture cho SKU-42 với quantity 5.
3. Gửi HTTP GET vào random port.
4. Thu response status, headers và body.
5. Resolve operation getStock trong OpenAPI.
6. Chọn response definition 200.
7. Kiểm tra content type application/json.
8. Validate body theo StockResponse.
9. Chạy thêm interaction SKU-404 để xác minh response 404.
10. Lưu report theo provider commit và spec revision.

Kết quả có thể là:

| Interaction | Actual | Expected | Result |
|---|---|---|---|
| SKU tồn tại | 200 JSON, quantity 5 | 200 + StockResponse | PASS |
| SKU không tồn tại | 404 JSON error | 404 + ApiError | PASS |
| Thiếu tenant header | 200 | Spec yêu cầu 400/401 | FAIL |
| Body quantity là string | availableQuantity: "5" | Integer | FAIL |

Một PASS chỉ áp dụng cho các interactions đã chạy. Nếu chưa test authorization, pagination hoặc error cases khác, không suy rộng kết luận tới chúng.

## 36. Quản lý version OpenAPI và artifact trong CI/CD

OpenAPI document cần version hóa như một artifact có nguồn gốc:

- Lưu spec trong Git hoặc sinh từ đúng provider build.
- Ghi info.version theo API release policy, không nhầm với Git commit.
- Gắn source commit và build URL.
- Lưu checksum của spec artifact.
- Pin validator/generator versions.
- So sánh với base spec trước release.
- Giữ report và spec theo retention policy.
- Không overwrite spec release version đã publish.

info.version là version của API description theo quy ước dự án. Nó không tự động là provider version trong Pact Broker, cũng không phải digest của binary. Pipeline cần liên kết các định danh đó rõ ràng.

Nếu OpenAPI document được publish lên artifact repository, consumer có thể tải đúng spec version để generate client hoặc kiểm tra compatibility. Không dùng latest cho release build nếu cần tái lập.

## 37. Những lỗi thiết kế phổ biến

**1. Chỉ validate YAML rồi gọi API verified.** Document hợp lệ không chứng minh runtime tuân thủ. Thêm runtime conformance tests.

**2. Chỉ sinh client và coi đó là kiểm thử provider.** Code generation không gửi request tới provider. Chạy test trên implementation.

**3. Chỉ mô tả response 200.** Consumer không biết lỗi có cấu trúc nào. Bổ sung error responses cần thiết.

**4. Đánh dấu mọi field optional.** Spec quá lỏng, validator không phát hiện provider thiếu field consumer cần. Khai báo required chính xác.

**5. Không phân biệt absent và null.** Consumer có thể xử lý sai dữ liệu. Dùng schema dialect phù hợp và test từng trường hợp.

**6. Dùng cú pháp 3.1 trong document 3.0.** Validator/generator có thể hiểu khác. Pin version và dialect.

**7. Coi format là luôn được enforce.** Tooling có thể xử lý format như annotation. Xác nhận validator có assertion cho format quan trọng.

**8. Dùng additionalProperties false ở mọi object.** Có thể biến field additive thành breaking change ngoài ý muốn. Chọn policy mở/đóng có chủ đích.

**9. Mock controller trong runtime conformance.** Test không đi qua implementation cần xác minh. Giữ controller/serializer thật.

**10. Không lưu spec revision trong report.** Không biết test đã dùng contract nào. Ghi spec hash/version và provider commit.

**11. Trộn OpenAPI, Pact và SCC như một nguồn duy nhất.** Mỗi công cụ tạo loại bằng chứng khác nhau. Quy định nguồn sự thật và liên kết version.

**12. Không kiểm tra response lỗi.** API có thể trả HTML/stack trace dù spec yêu cầu error JSON. Test negative cases.

## 38. Checklist trước khi kết luận provider tuân thủ OpenAPI

| Câu hỏi | Điều kiện chấp nhận |
|---|---|
| OpenAPI version có được khai báo rõ? | 3.0/3.1 đúng với schema dialect |
| Document có validate? | Parser/schema validation PASS |
| $ref có resolve? | Không còn reference thiếu |
| Design lint có chạy? | Policy report được lưu |
| Operations cần kiểm tra có xác định? | Có danh sách/path/method |
| Parameters có được mô tả chính xác? | Location, type, required, serialization |
| Request body/media type có rõ? | Required và schema đúng |
| Responses có status/error cases? | Có response cần thiết, không chỉ 200 |
| Required/nullable/absent có rõ? | Semantics nhất quán |
| Security requirement có đúng? | Test profile/credential phù hợp |
| Provider implementation có được khởi động thật? | Test đi vào boundary cần xác minh |
| Request/response có được validate runtime? | Status, headers, media type, body |
| Tooling có hỗ trợ schema dialect? | Không bỏ qua keyword quan trọng |
| Fixture/dependency có cô lập? | Kết quả tái lập |
| Report ghi spec revision và provider version? | Truy nguyên được |
| Có tách lỗi hạ tầng và mismatch? | Diagnostics theo giai đoạn |
| Pact/SCC evidence có liên kết khi dùng? | Không nhầm vai trò công cụ |

## 39. Ghi nhớ

OpenAPI cung cấp một **mô tả có cấu trúc của hợp đồng HTTP**: operations, parameters, request bodies, response status, headers, schemas và security requirements. Tài liệu có thể hỗ trợ API governance, sinh client và kiểm tra cấu trúc dữ liệu.

Nhưng OpenAPI document hợp lệ không tự chứng minh provider triển khai đúng. Muốn có bằng chứng runtime, cần gửi request tới Spring application thật, đối chiếu status/headers/media type/body với operation và schema tương ứng, chạy các trường hợp thành công lẫn lỗi, và lưu kết quả theo source/spec version.

OpenAPI, Pact và Spring Cloud Contract có thể bổ sung nhau: OpenAPI mô tả API tổng thể; Pact quản lý interactions consumer cần và verification Matrix; SCC sinh provider tests cùng stubs JAR từ contract DSL. Hãy giữ rõ nguồn sự thật, version và loại bằng chứng của từng công cụ. Chỉ khi pipeline nối được spec revision với provider implementation đã kiểm tra thì nhóm mới có cơ sở nói deployment tuân thủ hợp đồng HTTP đã công bố.
