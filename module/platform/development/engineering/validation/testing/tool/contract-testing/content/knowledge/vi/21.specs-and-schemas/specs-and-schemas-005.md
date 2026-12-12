# Kiểm tra thay đổi OpenAPI có khả năng phá vỡ tương thích

## 1. Vì sao cần kiểm tra diff của OpenAPI trước khi phát hành?

OpenAPI mô tả một HTTP API qua các path, operation, parameter, request body, response, schema, header và security requirement. Khi provider sửa file OpenAPI, thay đổi có thể ảnh hưởng trực tiếp đến consumer đang tích hợp: client không còn gọi được endpoint, request bị từ chối, response không deserialize được hoặc code client sinh tự động không biên dịch.

Một pull request có thể chỉ đổi vài dòng YAML nhưng tạo breaking change. Ví dụ:

- Xóa `GET /products/{id}`.
- Đổi parameter `id` từ path thành query.
- Thêm request field bắt buộc mà consumer cũ chưa gửi.
- Xóa field response mà consumer đang đọc.
- Đổi kiểu `available` từ boolean sang string.
- Bỏ response `404` mà consumer đang xử lý.
- Thay security scheme khiến request cũ không còn được xác thực.

Ngược lại, không phải mọi thay đổi OpenAPI đều breaking. Thêm một operation độc lập hoặc thêm response field optional thường có thể tương thích với nhiều consumer, nhưng còn phụ thuộc cách client deserialize, generator và policy xử lý field không biết.

**Kiểm tra OpenAPI compatibility là việc so sánh đặc tả mới với baseline đã phát hành, phân loại thay đổi theo tác động lên consumer, rồi yêu cầu bằng chứng phù hợp trước khi deploy.** Không nên chỉ nhìn diff văn bản hoặc kết luận từ việc file YAML vẫn parse được.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, OpenAPI diff bổ sung cho Pact, Pact Broker và Spring Cloud Contract:

- OpenAPI mô tả bề mặt API và cấu trúc dữ liệu.
- Diff tool phát hiện thay đổi cấu trúc/semantics có khả năng breaking.
- Consumer contract tests xác nhận những interaction consumer thực sự sử dụng.
- Provider verification xác nhận ứng dụng Spring phát response phù hợp.
- Pact Broker hoặc quy trình release tương ứng giúp đối chiếu version đang hoạt động trước deployment.

Sau bài này, bạn có thể:

1. Chọn đúng baseline OpenAPI để so sánh.
2. Nhận diện breaking changes ở path, method, parameter, request, response, schema, enum và security.
3. Phân biệt thay đổi cấu trúc với thay đổi có ý nghĩa tương thích thực tế.
4. Dùng static diff cùng consumer/provider contract tests.
5. Đưa kiểm tra breaking change vào pull request và CI/CD.
6. Lập kế hoạch migration khi API buộc phải thay đổi không tương thích.

## 2. Baseline phải đại diện cho API consumer đang dùng

Diff chỉ có ý nghĩa khi hai đầu so sánh đúng:

- **Baseline:** OpenAPI của version API đã phát hành hoặc version đã được chọn làm mốc tương thích.
- **Candidate:** OpenAPI được tạo từ commit đang review, chuẩn bị phát hành.

Ví dụ:

| Bản | Định danh | Ý nghĩa |
|---|---|---|
| Baseline | `product-provider` release `v1.8.0` | Đặc tả đã được phát hành cho consumer |
| Candidate | Commit `a81c4e2` | Đặc tả sau thay đổi đang review |
| Consumer đang chạy | `checkout-service@c-204` | Ứng dụng có thể vẫn gọi API v1.8.0 |
| Consumer mới | `checkout-service@c-219` | Build đã cập nhật để dùng thay đổi mới |

Không so sánh candidate với file OpenAPI từ nhánh development bất kỳ nếu nhánh đó đã chứa thay đổi chưa phát hành. Không dùng `latest` làm baseline vì nội dung có thể thay đổi giữa hai lần chạy CI.

### Chọn baseline theo chính sách phát hành

Một tổ chức có thể chọn một trong các mốc:

- Phiên bản OpenAPI mới nhất đã phát hành chính thức.
- Phiên bản đang được production sử dụng.
- Phiên bản được consumer cụ thể pin trong dependency/client generation.
- Tập các phiên bản còn được hỗ trợ nếu provider duy trì nhiều API major versions.

Nếu API version `v1` và `v2` cùng tồn tại, so sánh candidate của `v1` với baseline `v1`, không vô tình so với `v2` rồi bỏ sót consumer cũ.

### Lưu baseline bất biến

Có thể lưu OpenAPI theo Git tag/release artifact hoặc registry đặc tả. Điều quan trọng:

1. Có định danh version hoặc commit rõ.
2. Nội dung baseline không bị ghi đè.
3. CI biết candidate đang được so với baseline nào.
4. Test report lưu cả hai định danh.
5. Có thể tái chạy diff khi điều tra sự cố.

Một diff không ghi baseline commit/version sẽ khó giải thích sau vài tuần, đặc biệt khi nhiều release cùng diễn ra.

## 3. Đọc OpenAPI như một hợp đồng có cấu trúc

Ví dụ rút gọn OpenAPI 3:

```yaml
openapi: 3.0.3
info:
  title: Product API
  version: 1.8.0
paths:
  /products/{id}:
    get:
      operationId: getProduct
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Product found
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Product'
        '404':
          description: Product not found
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ApiError'
components:
  schemas:
    Product:
      type: object
      required: [id, name, available]
      properties:
        id:
          type: string
        name:
          type: string
        available:
          type: boolean
    ApiError:
      type: object
      required: [code]
      properties:
        code:
          type: string
        message:
          type: string
```

Một OpenAPI contract không chỉ là danh sách field. Các yếu tố sau đều có thể ảnh hưởng consumer:

- Path và HTTP method.
- Path/query/header/cookie parameters.
- Required/optional, nullable và default.
- Request body và content type.
- Response status, headers và body.
- Schema type, format, enum, range, pattern và composition.
- Security scheme và security requirement.
- Server URL, operation ID, tag và metadata được client generator sử dụng.

Một diff tool tốt hiểu cấu trúc OpenAPI và tham chiếu `$ref`, thay vì chỉ so sánh dòng YAML. Tuy nhiên, tool vẫn cần policy và ngữ cảnh consumer để phân loại đúng mọi thay đổi.

## 4. Breaking change ở path, method và parameter

### Xóa path hoặc operation

Baseline có:

```yaml
paths:
  /products/{id}:
    get:
      operationId: getProduct
```

Candidate xóa path hoặc operation `get`. Consumer đang gọi endpoint sẽ nhận 404/405 hoặc không thể tạo client từ spec mới.

Đây thường là breaking change đối với consumer đã sử dụng operation đó.

### Đổi HTTP method

Đổi `GET` thành `POST` làm request cũ không còn tương thích. Dù response body giữ nguyên, consumer gửi GET sẽ không được xử lý như trước.

### Đổi vị trí parameter

Baseline:

```yaml
parameters:
  - name: id
    in: path
    required: true
    schema:
      type: string
```

Candidate đổi `in: path` thành `in: query` hoặc đổi tên parameter. Consumer cũ vẫn tạo URL `/products/sku-42`, trong khi provider mới chờ `/products?id=sku-42`.

### Thêm parameter bắt buộc

Thêm query/header parameter với `required: true` có thể làm request cũ thiếu thông tin và bị từ chối. Đây là thay đổi có khả năng breaking ngay cả khi operation vẫn tồn tại.

Thêm parameter optional thường ít rủi ro hơn, nhưng vẫn cần xem server có xử lý request cũ như trước hay không.

### Thay đổi kiểu hoặc constraint của parameter

Ví dụ:

- `id` từ string sang integer.
- `pageSize` có `maximum: 100` trước đây nhưng candidate giảm xuống 20.
- Pattern của mã sản phẩm không còn chấp nhận ID hợp lệ cũ.
- Parameter chuyển từ optional sang required.

Các thay đổi thu hẹp tập request được chấp nhận có thể phá vỡ consumer.

## 5. Breaking change ở request body

Request body là dữ liệu consumer gửi cho provider. Những thay đổi sau thường có nguy cơ breaking:

| Thay đổi | Tác động |
|---|---|
| Thêm property mới vào `required` | Consumer cũ chưa gửi property sẽ bị từ chối |
| Xóa property consumer đang gửi và provider không còn chấp nhận | Request cũ có thể lỗi hoặc mất dữ liệu |
| Đổi property type | Serialization/deserialization không còn tương thích |
| Thu hẹp enum | Consumer có thể gửi giá trị trước đây hợp lệ nhưng nay bị từ chối |
| Tăng `minLength`, `minimum` hoặc thêm `pattern` | Giá trị request cũ có thể không còn hợp lệ |
| Đổi content type | Client gửi media type cũ có thể bị 415 |
| Chuyển request body thành required | Request cũ không có body bị từ chối |

Ví dụ baseline cho tạo đơn:

```yaml
CreateOrderRequest:
  type: object
  required: [productId, quantity]
  properties:
    productId:
      type: string
    quantity:
      type: integer
      minimum: 1
    note:
      type: string
```

Candidate thêm `currency` thành required:

```yaml
CreateOrderRequest:
  type: object
  required: [productId, quantity, currency]
  properties:
    productId:
      type: string
    quantity:
      type: integer
      minimum: 1
    currency:
      type: string
      enum: [VND, USD]
    note:
      type: string
```

Consumer cũ chỉ gửi `productId` và `quantity`; request không còn thỏa schema mới. Thêm field optional với default server-side thường là cách mở rộng an toàn hơn, nếu nghiệp vụ cho phép.

### Thêm required và thêm optional không giống nhau

Trong JSON Schema/OpenAPI, property có mặt trong `properties` không tự động có nghĩa là bắt buộc. Danh sách `required` mới xác định property phải có.

Với request do consumer tạo, thêm required property thường breaking. Thêm optional property có thể tương thích nếu provider chấp nhận request cũ và logic server có default phù hợp.

Không chỉ dựa vào diff của dòng `required`; cần xác minh provider thực sự xử lý payload cũ ra sao bằng consumer/provider tests.

## 6. Breaking change ở response body

Response là dữ liệu provider gửi cho consumer. Consumer thường chỉ đọc một phần schema, nhưng việc provider xóa hoặc đổi field có thể làm client lỗi.

| Thay đổi | Rủi ro với consumer |
|---|---|
| Xóa property đã công bố | Client dùng field có thể nhận null/missing hoặc lỗi |
| Đổi type | JSON mapper/client model có thể không deserialize |
| Đổi tên property | Client không tìm thấy key cũ |
| Đổi field required thành optional | Consumer có thể không còn nhận field mà nó giả định luôn tồn tại |
| Thu hẹp enum | Consumer có thể nhận giá trị không được mô tả hoặc không còn nhận giá trị cũ |
| Thu hẹp numeric/string constraints | Giá trị trước đây hợp lệ có thể biến mất |
| Xóa response status | Consumer mất một outcome mà logic đang xử lý |
| Đổi content type | Client parser có thể không xử lý response |

Ví dụ baseline:

```yaml
Product:
  type: object
  required: [id, name, available]
  properties:
    id:
      type: string
    name:
      type: string
    available:
      type: boolean
```

Candidate xóa `available` hoặc đổi thành:

```yaml
available:
  type: string
  enum: ["YES", "NO"]
```

Consumer đang đọc boolean sẽ không còn tương thích. Có thể thêm field mới `availabilityStatus` trong giai đoạn chuyển tiếp, giữ field cũ và chỉ xóa sau khi consumer đã migrate.

### Thêm response field có luôn an toàn?

Không. Thêm một property optional thường tương thích với client bỏ qua field không biết. Nhưng một số client generator hoặc JSON mapper được cấu hình strict có thể từ chối unknown properties. Với enum, thêm một giá trị mới cũng có thể làm consumer dùng switch exhaustive hoặc enum deserializer nghiêm ngặt lỗi.

Vì vậy, phân loại static diff là tín hiệu để điều tra; hãy kiểm tra cách consumer thực sự parse response và chính sách unknown-field/unknown-enum.

## 7. Enum, union, nullable và composition

### Enum

Baseline:

```yaml
status:
  type: string
  enum: [PENDING, CONFIRMED, CANCELLED]
```

Thu hẹp enum bằng cách xóa `CANCELLED` có thể làm consumer không còn gửi/nhận giá trị hợp lệ cũ. Thêm `REFUNDED` có thể gây rủi ro với consumer không hỗ trợ giá trị mới.

Với response enum, thêm giá trị mới thường được xem là potentially breaking đối với client xử lý exhaustive. Với request enum, provider cần cân nhắc liệu chấp nhận thêm giá trị có ảnh hưởng nghiệp vụ và bảo mật không.

### Nullable và optional là hai khái niệm khác nhau

- Optional: property có thể không xuất hiện.
- Nullable: property có thể xuất hiện với giá trị JSON `null` (theo dialect/schema đang dùng).

Một thay đổi từ optional sang required có thể buộc consumer gửi field. Một thay đổi từ nullable sang non-null có thể làm payload cũ chứa `null` không còn hợp lệ.

OpenAPI 3.0 thường dùng `nullable: true`; OpenAPI 3.1 dựa trên JSON Schema dialect nên cách biểu diễn union với `null` khác. Không copy cú pháp giữa 3.0 và 3.1 mà không kiểm tra phiên bản `openapi` và toolchain.

### allOf, oneOf và anyOf

Thay đổi schema composition có thể ảnh hưởng client generator và validator:

- `allOf`: dữ liệu phải đáp ứng tất cả schema được ghép.
- `oneOf`: phải khớp chính xác một nhánh theo semantics validator.
- `anyOf`: có thể khớp một hoặc nhiều nhánh.
- `discriminator`: giúp chọn subtype trong một số mô hình đa hình.

Thêm một nhánh vào `oneOf` có thể làm một payload trước đây khớp đúng một nhánh nay khớp nhiều nhánh hoặc làm generated client đổi cách deserialize. Đừng phân loại composition chỉ bằng số lượng dòng thêm/xóa; dùng validator và test payload đại diện.

## 8. Response status, headers và security cũng là contract

### Xóa status code đã công bố

Consumer có thể xử lý riêng:

- 200: kết quả thành công.
- 201: tài nguyên được tạo.
- 202: yêu cầu được nhận xử lý bất đồng bộ.
- 204: thành công không có body.
- 400: request không hợp lệ.
- 401/403: xác thực/phân quyền.
- 404: không tìm thấy.
- 409: xung đột.

Nếu provider bỏ 404 khỏi OpenAPI hoặc thực tế chuyển lỗi thành 200 với body lỗi, consumer có thể không phân nhánh đúng. Static diff phát hiện response bị xóa; provider verification và integration tests xác minh runtime status.

### Header

Xóa hoặc đổi semantics của header như `ETag`, `Location`, `Retry-After`, `Content-Type` hay header correlation có thể ảnh hưởng consumer. Header nội bộ không được công bố thì không nhất thiết là API breaking change; header đã cam kết và được consumer sử dụng thì có.

### Security

Thay đổi `securitySchemes` hoặc thêm security requirement bắt buộc có thể khiến request cũ bị 401/403. Cần kiểm tra:

- Scheme (Bearer, API key, OAuth2, mutual TLS).
- Scope/role yêu cầu cho operation.
- Global security và operation-level override.
- Header/query/cookie vị trí credential.

Đổi security policy có thể là thay đổi đúng về bảo mật nhưng vẫn cần phối hợp consumer. Không bỏ qua vì schema request/response không đổi.

## 9. operationId và các thay đổi ảnh hưởng generated client

`operationId` thường được dùng làm tên method trong code client sinh tự động. Đổi `getProduct` thành `findProduct` có thể không đổi HTTP wire behavior, nhưng generated client được tạo lại có thể đổi method signature/naming và làm source consumer không compile.

Tương tự:

- Đổi tag có thể đổi nhóm API class.
- Đổi schema/component name có thể đổi tên model sinh tự động.
- Đổi server URL có thể thay endpoint mặc định.
- Đổi parameter name có thể đổi method parameter trong generated client.

Do đó, cần phân biệt:

1. **Wire compatibility:** request/response trên mạng còn hoạt động không?
2. **Source compatibility:** consumer code dùng generated client có còn biên dịch không?
3. **Behavioral compatibility:** consumer có còn nhận đúng semantics và outcome không?

Một thay đổi có thể không breaking ở wire level nhưng vẫn breaking đối với source generated client. Nếu consumer pin generated client, hãy thêm compile test hoặc kiểm tra diff của client artifact.

## 10. Dùng OpenAPI diff tool để tìm thay đổi có cấu trúc

Các công cụ OpenAPI diff đọc hai đặc tả và phân tích thay đổi ở path, operation, parameter, schema, response và security. Một số công cụ có chế độ chỉ báo breaking changes; một số cung cấp báo cáo chi tiết và mức severity.

Ví dụ công cụ thường gặp:

- `oasdiff`: so sánh OpenAPI và có khả năng phát hiện breaking changes theo rule set.
- `openapi-diff`: tạo báo cáo thay đổi giữa hai đặc tả OpenAPI.
- OpenAPI Generator: sinh client/server code; compile generated client có thể bổ sung kiểm tra source compatibility.

Tên lệnh và flag phụ thuộc phiên bản công cụ. Một dạng lệnh minh họa với `oasdiff`:

```bash
oasdiff breaking openapi-baseline.yaml openapi-candidate.yaml
```

Trước khi đưa vào pipeline, hãy pin version tool và xác nhận cú pháp với bản đã chọn. Không để CI tải một bản `latest` thay đổi hành vi rule giữa các lần chạy.

### Đọc báo cáo diff

Một báo cáo hữu ích nên chỉ ra:

- Operation nào được thêm/xóa.
- Parameter nào thay đổi required/type/location/constraints.
- Request/response schema nào đổi.
- Property/enum nào được thêm, xóa hoặc đổi type.
- Response code/content type/header nào thay đổi.
- Security requirement nào đổi.
- Mức độ breaking/potentially breaking/non-breaking theo rule set.

Không coi mọi warning là cùng một mức độ. Một operation nội bộ không được consumer dùng có thể không ảnh hưởng trực tiếp, nhưng vẫn cần review. Một property optional thêm vào response có thể được phân loại non-breaking bởi tool nhưng cần kiểm tra client strict.

### Kiểm tra đặc tả hợp lệ trước khi diff

Diff tool cần hai tài liệu parse được. Pipeline nên validate OpenAPI syntax/schema trước, sau đó mới diff. Nếu candidate không hợp lệ, dừng với lỗi validation; không diễn giải việc diff không chạy là "không có breaking changes".

## 11. Static diff không thay thế contract testing

OpenAPI diff kiểm tra thay đổi trong đặc tả. Nó không chứng minh ứng dụng Spring thật sự triển khai đúng đặc tả, cũng không biết mọi consumer thực tế sử dụng field nào.

| Cơ chế | Câu hỏi trả lời | Giới hạn |
|---|---|---|
| OpenAPI validation | File đặc tả có hợp lệ không? | Không chứng minh runtime implementation |
| OpenAPI diff | Candidate có thay đổi cấu trúc/semantics có nguy cơ breaking không? | Rule set không biết toàn bộ consumer behavior |
| Consumer Pact test | Consumer thực sự cần interaction nào? | Chỉ bao phủ interaction được consumer test |
| Provider verification | Provider build đáp ứng contract đã chọn không? | Chỉ các contract/version được verify |
| Spring Cloud Contract | Provider/stub có đáp ứng DSL đã quản lý không? | Chỉ behavior được mô tả và test target thực thi |
| Consumer generated-client compile | Source code còn tương thích với client sinh mới không? | Không thay thế wire/runtime test |

Một pipeline vững chắc kết hợp các lớp:

```mermaid
flowchart TD
    A[OpenAPI baseline + candidate] --> B[Validate candidate]
    B --> C[Semantic OpenAPI diff]
    C --> D{Breaking or risky change?}
    D -->|Yes| E[Review / migration plan]
    D -->|No| F[Run consumer and provider contracts]
    E --> F
    F --> G[Compile client and integration checks]
    G --> H[Compatibility gate]
    H --> I[Deploy exact tested artifact]
```

OpenAPI diff giúp sàng lọc thay đổi sớm. Pact/SCC cung cấp bằng chứng ở ranh giới mà consumer thật sự sử dụng. Hai lớp bổ trợ nhau thay vì cạnh tranh.

## 12. Ví dụ end-to-end: một PR đổi Product API

Baseline `v1.8.0`:

```yaml
paths:
  /products/{id}:
    get:
      operationId: getProduct
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Product found
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Product'
        '404':
          description: Product missing
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ApiError'
```

Candidate PR:

1. Đổi `available` thành `stockState` string.
2. Xóa response `404`.
3. Đổi operationId thành `findProduct`.

Đánh giá:

| Thay đổi | Wire impact | Source/client impact | Quyết định ban đầu |
|---|---|---|---|
| `available` → `stockState` | Breaking với consumer đọc field cũ | Model/method access có thể đổi | Chặn nếu chưa migration |
| Xóa response 404 | Breaking với consumer phân nhánh 404 | Generated response model/handler có thể đổi | Chặn nếu chưa có thay thế |
| `getProduct` → `findProduct` | Có thể không đổi HTTP wire | Generated client method có thể đổi | Kiểm tra client source compatibility |

Một kế hoạch migration an toàn hơn:

1. Giữ `available` và bổ sung `stockState` optional.
2. Giữ 404 và error schema trong giai đoạn chuyển tiếp.
3. Có thể giữ `operationId` cũ hoặc quản lý generated client version theo kế hoạch rõ.
4. Thêm contract mới cho consumer sử dụng `stockState`.
5. Provider verify cả contract cũ và mới.
6. Consumer migrate và release từng phiên bản.
7. Chỉ xóa field/status cũ sau khi không còn consumer được hỗ trợ phụ thuộc.

## 13. Thay đổi nào có thể tương thích? Hãy xét chiều dữ liệu

Một quy tắc hữu ích là xem ai gửi và ai nhận:

- Với **request**, consumer gửi dữ liệu và provider đọc.
- Với **response**, provider gửi dữ liệu và consumer đọc.

| Thay đổi | Request consumer → provider | Response provider → consumer |
|---|---|---|
| Thêm optional property | Thường tương thích nếu provider cũ/mới chấp nhận | Thường tương thích nếu consumer bỏ qua field lạ |
| Thêm required property | Thường breaking với consumer cũ | Có thể không breaking nếu provider luôn phát; nhưng thay đổi semantics phải xem xét |
| Xóa property | Có thể tương thích nếu provider không còn cần; có thể breaking nếu logic cần | Thường breaking nếu consumer đọc field |
| Đổi type | Thường breaking | Thường breaking |
| Thêm enum value | Provider có thể chấp nhận thêm, nhưng phải xét nghiệp vụ | Potentially breaking với consumer enum strict |
| Xóa enum value | Có thể làm provider từ chối request cũ | Có thể làm mất outcome mà consumer xử lý |
| Thu hẹp constraint | Thường breaking với request hợp lệ cũ | Có thể làm response cũ không còn được phát |
| Nới constraint | Thường tương thích về cấu trúc, nhưng cần kiểm tra validation/security | Có thể cho phép dữ liệu mới consumer chưa hiểu |

Đây là nguyên tắc định hướng, không phải định lý áp dụng cho mọi generator/serializer. Ví dụ, một consumer strict có thể fail khi response thêm property; một provider có thể reject unknown request fields. Hãy xác minh cấu hình thực tế và interaction consumer.

## 14. Chiến lược Expand–Migrate–Contract khi diff phát hiện breaking change

Nếu thay đổi thật sự cần thiết, tránh đổi provider và yêu cầu tất cả consumer nâng cấp cùng lúc.

### Expand

- Bổ sung field/path/version mới trong khi giữ behavior cũ.
- Không đổi semantics field cũ trong cùng một bước.
- Cập nhật OpenAPI để mô tả cả representation mới và cũ nếu API cần.
- Thêm consumer contracts mới và giữ các contract cũ còn hiệu lực.
- Provider verification phải xanh với consumer versions đang được hỗ trợ.

### Migrate

- Consumer chuyển dần sang field/operation mới.
- Pin client/stub/spec version rõ ràng.
- Theo dõi usage của endpoint/field cũ.
- Kiểm tra các consumer deployed/released, kể cả mobile hoặc partner ngoài workspace.
- Không xem build consumer mới nhất là đại diện cho tất cả client.

### Contract

- Xác nhận không còn consumer được hỗ trợ dùng API cũ.
- Đánh dấu deprecated trong OpenAPI trước khi xóa theo policy.
- Loại bỏ path/field cũ ở major version hoặc mốc release đã thống nhất.
- Chạy diff so với baseline thích hợp và provider/consumer contract verification.

`deprecated: true` là tín hiệu cho người dùng API và tooling, không tự làm operation biến mất hay buộc client ngừng gọi. Cần thông báo, timeline và dữ liệu usage để quyết định thời điểm xóa.

## 15. Tích hợp vào CI/CD và pull request

Một pipeline có thể tổ chức:

```text
1. Checkout candidate commit
2. Resolve pinned OpenAPI baseline
3. Validate candidate OpenAPI
4. Run semantic breaking-change diff
5. Publish diff report to pull request
6. Run consumer/provider contract tests
7. Compile generated client if project publishes one
8. Check active consumer versions / compatibility evidence
9. Package immutable artifact
10. Deploy only after required gates pass
```

Ví dụ logic pipeline:

```bash
set -euo pipefail

openapi-validator openapi-candidate.yaml
oasdiff breaking openapi-baseline.yaml openapi-candidate.yaml

./gradlew test contractTest
```

Các tên command ở đây là ví dụ; validator, diff tool và task Gradle phải được thay bằng công cụ/version thực tế của repository. Không coi đoạn lệnh này là script đã chạy.

### Chính sách xử lý kết quả

| Kết quả | Hành động CI |
|---|---|
| OpenAPI invalid | Fail pipeline; sửa đặc tả |
| Breaking change | Block merge/release hoặc yêu cầu approval/migration plan theo policy |
| Potentially breaking | Review consumer usage, generated client và contract tests |
| Non-breaking | Tiếp tục consumer/provider verification |
| Diff tool lỗi/không tải được baseline | Fail closed hoặc báo trạng thái chưa xác định; không tự coi là PASS |
| Contract verification FAIL | Block release cho participant/version liên quan |
| Không có test được thực thi | Không chấp nhận là verification PASS |

Một breaking change có thể được chấp thuận nếu có major version mới, endpoint version mới hoặc migration hoàn chỉnh. Điều quan trọng là quyết định đó có chủ đích, được review và không âm thầm phát hành như một thay đổi tương thích.

### Lưu bằng chứng

Report CI nên ghi:

- Baseline OpenAPI version/commit.
- Candidate commit.
- Diff tool và version.
- Danh sách breaking/potentially breaking changes.
- Consumer/provider contract test results.
- Generated client version nếu có.
- Provider artifact version/digest.
- Approval/migration reference nếu có exception.

Nhờ vậy, khi consumer lỗi, nhóm có thể xác định thay đổi nào được chấp thuận và bằng chứng nào đã được dùng cho quyết định release.

## 16. Những giới hạn của tự động hóa diff

Static diff không biết đầy đủ:

- Consumer nào thực sự gọi operation nào.
- Consumer có bật strict unknown-property handling hay không.
- Gateway có rewrite header/status/body không.
- Runtime validation có khớp OpenAPI không.
- Một schema change có làm thay đổi business semantics nhưng vẫn giữ cùng type không.
- Message/HTTP traffic ngoài các client đã đăng ký.

Ví dụ, đổi mô tả `available` từ "có thể đặt hàng" sang "còn ít nhất một đơn vị ở kho chính" không đổi JSON schema nhưng thay semantics nghiệp vụ. Diff tool có thể không báo breaking change. Cần review nội dung và consumer tests.

Ngược lại, một diff tool có thể báo warning cho thay đổi generated client naming dù wire protocol không đổi. Nếu consumer không dùng generated client đó, mức rủi ro có thể khác.

**Không thay thế review kỹ thuật bằng một con số diff.** Tool hỗ trợ phát hiện; người sở hữu API và consumer chịu trách nhiệm quyết định compatibility.

## 17. Lỗi thường gặp khi kiểm tra OpenAPI changes

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Diff báo không có thay đổi dù file candidate khác | So sai baseline hoặc tool không theo `$ref` như mong đợi | Xác nhận input paths/version và resolved references |
| CI luôn báo breaking | Baseline là nhánh chưa phát hành hoặc rule set quá nghiêm | Pin baseline release và review rule |
| Diff xanh nhưng consumer lỗi | Thay đổi semantics/runtime không thể suy ra từ schema | Chạy Pact/SCC và consumer integration tests |
| Thêm response field làm client cũ lỗi | Consumer strict unknown-property policy | Kiểm tra mapper/generator và rollout client |
| OpenAPI hợp lệ nhưng runtime trả schema khác | Đặc tả và implementation drift | Provider verification/HTTP tests |
| Đổi operationId làm build client fail | Generated method/model naming đổi | Compile generated client và quản lý source compatibility |
| Thêm required request field | Consumer cũ không gửi field | Giữ optional/default hoặc migrate consumer |
| Enum thêm giá trị làm consumer crash | Enum deserializer/switch exhaustive | Unknown-value handling và version/migration |
| Diff không chạy vì baseline không tải được | Registry/network/auth lỗi | Báo trạng thái unknown; không bỏ qua gate |
| Chỉ test latest consumer | Bỏ sót consumer đang deployed/released | Dùng inventory/version evidence của môi trường |

## 18. Bài thực hành: phân loại thay đổi OpenAPI

Tạo baseline `product-api-v1.yaml` với:

- `GET /products/{id}` trả 200 `Product` và 404 `ApiError`.
- `Product` có required fields `id`, `name`, `available`.
- `available` là boolean.
- `id` là path parameter bắt buộc kiểu string.

Tạo lần lượt các candidate:

1. Thêm optional response field `description`.
2. Xóa response field `available`.
3. Đổi `available` từ boolean thành string enum.
4. Thêm request property `currency` vào danh sách required.
5. Xóa response 404.
6. Đổi path parameter `id` thành query parameter.
7. Thêm enum value `BACKORDER`.
8. Đổi `operationId` từ `getProduct` thành `findProduct`.
9. Đổi security requirement từ public sang Bearer token bắt buộc.
10. Đánh dấu operation cũ `deprecated: true` và bổ sung operation mới.

Với mỗi candidate:

- Chạy validator để bảo đảm OpenAPI hợp lệ.
- Chạy semantic diff với baseline đã pin.
- Phân loại wire compatibility và generated-client source compatibility.
- Xác định consumer có thể bị ảnh hưởng.
- Viết hoặc cập nhật Pact/SCC contract cho interaction liên quan.
- Nếu là breaking change, lập kế hoạch Expand–Migrate–Contract.

### Ma trận kết quả cần ghi

| Thay đổi | Diff tool | Wire risk | Source/client risk | Consumer evidence |
|---|---|---|---|---|
| Thêm optional response field | Ghi kết quả | Thường thấp, tùy strict parser | Có thể thấp | Test consumer parser |
| Xóa `available` | Ghi kết quả | Cao | Cao | Pact/SCC interaction |
| Đổi boolean thành string | Ghi kết quả | Cao | Cao | Deserialize test |
| Thêm required request field | Ghi kết quả | Cao | Cao | Consumer request contract |
| Xóa 404 | Ghi kết quả | Cao | Có thể đổi generated response handling | Error-path test |
| Path → query | Ghi kết quả | Cao | Cao | HTTP client test |
| Thêm enum value | Ghi kết quả | Potentially breaking | Có thể cao | Unknown enum test |
| Đổi operationId | Ghi kết quả | Có thể không đổi | Có thể cao | Generated client compile |
| Thêm Bearer requirement | Ghi kết quả | Cao nếu client chưa gửi token | Security config/client impact | 401/403 contract |
| Deprecate và thêm path mới | Ghi kết quả | Thường tương thích nếu giữ path cũ | Có thể cần migrate | Test cả hai operations |

Không điền PASS chỉ vì diff command exit code 0. Ghi rõ baseline/candidate, rule set và consumer evidence thực tế. Một thay đổi có thể được chấp thuận dù breaking nếu đã có version mới và migration được kiểm soát.

## 19. Checklist trước khi merge hoặc phát hành

- [ ] Candidate OpenAPI hợp lệ và resolve được references.
- [ ] Baseline là phiên bản đã phát hành/được policy chọn, không phải file thay đổi tùy tiện.
- [ ] Diff tool/version được pin và báo cáo được lưu.
- [ ] Path, method, parameters và required flags đã được xem xét.
- [ ] Request/response schema, enum, nullable và constraints đã được đánh giá.
- [ ] Response status, headers, content type và security requirement đã được kiểm tra.
- [ ] `operationId`, tags và component names được xét nếu có generated client.
- [ ] Potentially breaking changes được đối chiếu với consumer behavior thực tế.
- [ ] Pact/SCC provider/consumer verification chạy trên đúng version.
- [ ] Không coi diff tool lỗi hoặc test task rỗng là PASS.
- [ ] Breaking change có versioning/migration/approval rõ ràng.
- [ ] Artifact được deploy chính là artifact đã kiểm tra.

## 20. Tự đánh giá

Bạn hiểu chủ đề khi có thể trả lời:

1. Vì sao baseline OpenAPI phải gắn với release/commit bất biến?
2. Thêm optional property vào request khác thêm required property như thế nào?
3. Vì sao thêm enum value vào response vẫn có thể phá consumer?
4. Đổi `operationId` có thể breaking ở wire level hay source level?
5. Vì sao OpenAPI diff không chứng minh provider runtime đúng đặc tả?
6. Pact và Spring Cloud Contract bổ sung bằng chứng gì cho static diff?
7. Khi nào dùng Expand–Migrate–Contract thay vì chặn mọi thay đổi?
8. Nếu diff tool không tải được baseline, vì sao không thể coi kết quả là non-breaking?

**Điểm cốt lõi:** kiểm tra OpenAPI compatibility phải bắt đầu từ baseline phát hành đúng, hiểu thay đổi theo chiều request/response và phân biệt wire compatibility với generated-client compatibility. Semantic diff giúp phát hiện sớm nguy cơ; Pact, Pact Broker và Spring Cloud Contract kiểm chứng interaction thực tế; versioning và CI/CD giữ cho quyết định phát hành dựa trên bằng chứng của đúng consumer/provider versions.
