# Đồng bộ tài liệu với hành vi thực tế và kiểm soát sai lệch hợp đồng

## 1. Khi OpenAPI ghi 201 nhưng server trả 202: tài liệu sai là lỗi tích hợp

Một đội triển khai API cho phép đối tác tạo báo cáo đối soát đơn hàng. Trang tài liệu ghi:

```http
POST /v1/report-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json

{"from":"2026-11-01","before":"2026-12-01","format":"csv"}
```

```http
HTTP/1.1 201 Created
Location: /v1/report-exports/exp_901
Content-Type: application/json

{"id":"exp_901","downloadUrl":"/v1/report-exports/exp_901/content"}
```

Đối tác làm đúng tài liệu: sau POST, họ lấy `downloadUrl` và bắt đầu tải file. Nhưng phiên bản server vừa triển khai đã đổi sang xử lý bất đồng bộ:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Retry-After: 10

{"operationId":"op_901","state":"QUEUED"}
```

Đây không chỉ là sai khác mã HTTP: client kỳ vọng **file đã có** nhưng thực tế tác vụ **mới được tiếp nhận**. Nếu SDK chỉ giải mã response kiểu `201`, nó có thể báo lỗi. Nếu một client khác coi `202` là thành công cuối cùng, nó có thể ghi nhận báo cáo chưa tồn tại như đã hoàn tất. Cả hai đều là lỗi trong **hợp đồng tích hợp**.

Một số dạng sai lệch khác:

- Tài liệu nói `limit` tối đa 100 nhưng gateway từ chối khi vượt 50.
- OpenAPI ghi body `application/json` nhưng server trả `application/problem+json` không được khai báo.
- Hợp đồng nói `PATCH` trả `204` nhưng server trả body với `200`, phá code generated SDK.
- Docs không đề cập `429 Retry-After` trong khi hệ thống thường xuyên rate limit.
- Swagger UI mô tả field là optional nhưng validator runtime lại yêu cầu.
- Server mở thêm trường nhạy cảm và SDK cũ không xử lý được.
- Tài liệu có ví dụ token và email thật, gây rủi ro lộ thông tin.

**Tài liệu API là một phần của sản phẩm giao tiếp giữa hệ thống, không phải ghi chú tùy chọn sau khi viết code.** Cả mô tả và phần thực thi phải tiến hóa cùng nhau, có bằng chứng kiểm chứng được.

Bài **“Đồng bộ tài liệu với hành vi thực tế và kiểm soát sai lệch hợp đồng”** thuộc chương **Đặc tả và tài liệu phục vụ tích hợp** của module `INTEGRATION_API_FUNDAMENTALS`. Module xây nền tảng thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ mô hình request–response, dữ liệu trao đổi và HTTP đến lỗi, phiên bản và khả năng tương thích; đồng thời xem xét bảo mật, độ tin cậy, hiệu năng và cách thiết kế API phù hợp nhu cầu tích hợp.

Sau bài học, người học có thể:

1. Phân biệt **đặc tả mong đợi**, **tài liệu hướng dẫn**, **hành vi thực thi** và **bằng chứng từ môi trường chạy**.
2. Nhận diện sai lệch (*contract drift*) ở path, method, status, header, body, schema, xác thực, quyền, retry, phân trang và semantics nghiệp vụ.
3. Dùng OpenAPI, ví dụ kiểm chứng được, provider/consumer contract tests, lint, diff và CI để ngăn drift trước deploy.
4. Thiết kế cách theo dõi drift trong production mà **không ghi log bí mật hoặc dữ liệu cá nhân**.
5. Xử lý sự cố, versioning, rollout nhiều môi trường và cơ chế chịu trách nhiệm cập nhật tài liệu.

## 2. “Hợp đồng” rộng hơn file OpenAPI

Một API contract gồm những kỳ vọng mà producer và consumer cùng dựa vào, không chỉ một file YAML.

| Thành phần | Ví dụ | Hậu quả nếu sai |
|---|---|---|
| **Điểm truy cập** | Base URL, path, API version | Client gọi sai nơi |
| **HTTP method** | GET, POST, PATCH, DELETE | Side effect và retry bị hiểu sai |
| **Request parameters** | `limit`, `cursor`, `If-Match` | Sai dữ liệu chọn hoặc cập nhật |
| **Media type** | `application/json`, `application/problem+json` | Parser không biết cách đọc |
| **Request/response schema** | required, null, enum, format | Validation/deserialization lỗi |
| **Status codes** | 200, 201, 202, 204, 304, 409, 429 | Client hiểu sai tiến trình |
| **HTTP response headers** | `Location`, `ETag`, `Retry-After` | Không theo dõi job hoặc retry sai |
| **Xác thực** | OAuth2 bearer, API key, mTLS | Không kết nối hoặc hạ mức bảo mật |
| **Phân quyền** | Role, tenant, object ownership | Lộ dữ liệu hoặc từ chối sai |
| **Hành vi nghiệp vụ** | Đã thanh toán khi nào? Hủy có hoàn tác không? | Trùng tiền, trạng thái sai |
| **Độ tin cậy** | Idempotency, deadline, retry | Tạo tác vụ trùng và retry storm |
| **Hiệu năng** | Quota, page max, cache, payload size | Timeout, quá tải |
| **Tiến hóa** | Default, unknown fields, version | Client cũ ngừng hoạt động |
| **Thông tin hỗ trợ** | Sandbox, ví dụ, error codes, changelog | Đối tác tự đoán khi tích hợp |

OpenAPI giúp mô tả **rất nhiều** thành phần trong bảng, nhưng các yêu cầu như “thời điểm thanh toán thật sự được commit” hoặc “hủy tác vụ là best effort” thường vẫn cần **diễn giải bằng văn bản, sơ đồ trạng thái và kiểm thử hành vi**.

### Ba loại đầu ra nên tách

- **Machine-readable specification**: ví dụ OpenAPI 3.1, JSON Schema và các mô tả sự kiện tương ứng.
- **Human-readable documentation**: giải thích mục đích, mẫu request/response, luồng nghiệp vụ, lỗi, chú ý bảo mật và migration.
- **Executable evidence**: contract tests, integration tests, synthetic smoke tests và telemetry có thể chứng minh những hành vi đã cam kết.

Ba thành phần phải liên kết tới **cùng phiên bản hợp đồng**, không thể để Swagger mới, tài liệu đối tác cũ và production là ba sự thật khác nhau.

## 3. Định nghĩa contract drift: có những dạng nào?

*Contract drift* là tình huống tài liệu/đặc tả và hành vi thực tế **không còn thống nhất** trong phạm vi phiên bản và môi trường đã công bố.

### 3.1. Drift cấu trúc

```text
OpenAPI: POST /v1/orders returns 201 with:
  { id: string, status: string }

Runtime returns:
  201 with { order_id: number, state: string }
```

Tên field và type khác; client generated có thể thất bại.

### 3.2. Drift giao thức HTTP

```text
Docs: 201 Created + Location: /v1/orders/{id}
Runtime: 200 OK without Location
```

Client kỳ vọng có URI của tài nguyên mới, nhưng không nhận được.

### 3.3. Drift ngữ nghĩa

```text
Docs: "Cancel the payment intent before capture"
Runtime: "Cancel returns 200 but capture may still proceed silently"
```

JSON có thể hợp schema và vẫn **sai lời hứa nghiệp vụ**.

### 3.4. Drift bảo mật

```text
Docs: mọi GET /v1/orders/{id} cần quyền trên từng order
Runtime: cache hit bỏ kiểm tra tenant
```

Một response `200` hợp schema không chứng minh quyền đúng.

### 3.5. Drift vận hành

```text
Docs: limit <= 100, rate limit 1000 requests/minute
Gateway: limit <= 50, rate limit 200 requests/minute
```

Tài liệu kỹ thuật có thể đúng ở backend nhưng **sai đối với hành vi caller thực sự nhìn thấy qua gateway**.

### 3.6. Drift thời gian và trạng thái

```text
Docs: task operation kept for 7 days
Runtime: status resource returns 404 after 24 hours
```

Một lần chạy thử bình thường không bắt được sai lệch TTL; cần test theo lịch hoặc fake clock.

## 4. Tại sao drift xuất hiện dù đội có OpenAPI?

Các nguyên nhân phổ biến:

1. **Spec và code sửa ở hai pull requests độc lập**, không có điều kiện kiểm chứng.
2. Một developer thay handler/status nhưng quên update docs.
3. Gateway, CDN, WAF hoặc proxy thay đổi header/status mà đội API không thấy.
4. CI chỉ validate syntax YAML, không gửi request tới producer thật.
5. Generated SDK và tài liệu được build từ **bản spec khác commit**.
6. Ví dụ copy tay trong README/portal không được chạy lại khi schema đổi.
7. Nhiều vùng deploy khác version hoặc config khác nhau.
8. Mock server mô phỏng **spec**, nhưng integration tests không so spec với runtime.
9. Các trường dữ liệu mới được thêm vào response từ database mapping mà không kiểm tra compatibility.
10. Những yêu cầu phi cấu trúc như **idempotency, pagination ordering, 404 vs 403** không có tests.
11. Thông tin rate limit/quota ở gateway không thuộc quyền sở hữu của team viết spec.
12. Không có người chịu trách nhiệm khi phát hiện sai lệch hoặc không có quy trình deprecation.

**Một file OpenAPI hợp cú pháp chỉ chứng minh file đó parse được. Nó không chứng minh server thực hiện đúng.**

## 5. Chọn nguồn sự thật và xác định thứ tự trách nhiệm

Có thể quản trị API theo **design-first**, **code-first** hoặc **hybrid**, nhưng luôn cần quy tắc rõ về **nguồn hợp đồng được chấp thuận**.

| Cách làm | Mô tả | Điểm mạnh | Nguy cơ |
|---|---|---|---|
| **Design-first** | Thảo luận/duyệt OpenAPI trước khi triển khai; server và client tuân theo contract | Thích hợp phối hợp nhiều đội/đối tác | Spec có thể đi trước code quá xa nếu không có contract tests |
| **Code-first** | Tạo phần mô tả OpenAPI từ annotation/schema/router | Tài liệu path/types cơ bản gần code | Không tự bao phủ quyền, tác động nghiệp vụ, proxy và ngoại lệ runtime |
| **Hybrid** | Định nghĩa contract, codegen/validate ở các điểm phù hợp, kiểm tra hai chiều | Linh hoạt theo toolchain | Cần ownership rõ, tránh có nhiều nguồn cạnh tranh |

### Quy tắc quản trị thiết yếu

- Có **một bản hợp đồng được xét duyệt cho mỗi API version và môi trường phát hành**.
- Việc sửa code hoặc spec làm thay đổi hành vi phải có **change record** liên kết tới contract.
- Artifact tài liệu/SDK/mock/test phải dùng **cùng revision** khi build một release.
- CI phải kiểm chứng **implementation conformance**, không chỉ diff hai mô tả.
- Release notes nêu phần thay đổi ảnh hưởng consumer.
- Runtime observations dùng để **phát hiện mismatch**, không âm thầm sửa spec để hợp thức hóa hành vi sai.

Một phương pháp “spec-first” không có tests có thể tạo **spec đúng mong muốn nhưng không đúng thực thi**. Một phương pháp “code-first” không có review dễ coi mọi thay đổi bất cẩn trong code là **contract mới được tự động chấp nhận**.

## 6. Truy xuất nguồn gốc: từ yêu cầu nghiệp vụ đến bản phát hành

Một thay đổi tốt có đường truy vết:

```mermaid
flowchart TD
    A[Nhu cầu tích hợp và behavior mong đợi] --> B[Đề xuất thay đổi hợp đồng]
    B --> C[Review nghiệp vụ, bảo mật, tương thích]
    C --> D[OpenAPI + docs + examples]
    D --> E[Implementation + tests]
    E --> F[CI: lint, schema, contract, integration]
    F --> G[Release artifact cùng spec revision]
    G --> H[Staging/sandbox và smoke tests]
    H --> I[Deploy production theo version/region]
    I --> J[Runtime verification, telemetry, feedback]
    J --> B
```

Có thể lưu metadata:

```json
{
  "service": "orders-api",
  "apiVersion": "v1",
  "specRevision": "git-commit-example-abc123",
  "implementationRevision": "git-commit-example-def456",
  "environment": "staging",
  "deploymentId": "release-2026-11-27.2"
}
```

Đây là **metadata minh họa**, không phải JSON bắt buộc trả cho người dùng. Không để các trường version/revision chứa secret, đường dẫn nội bộ nhạy cảm hoặc thông tin không cần công bố.

### Đừng đồng nhất version của tài liệu và URL

Một bản OpenAPI `info.version: 1.4.2` có thể mô tả một API gọi qua `/v1`. `info.version` là phiên bản **tài liệu/API theo quy ước producer**, không tự là cơ chế routing hay giới hạn URI. Cần mô tả version policy chính xác.

## 7. Kiểm kê contract: mỗi endpoint cần những gì?

Với mỗi operation, tài liệu nên cung cấp tối thiểu:

| Hạng mục | Nội dung cần mô tả |
|---|---|
| Mục tiêu | Use case và tài nguyên nghiệp vụ |
| Path + method | `GET /v1/orders/{id}` |
| Authn/authz | Credential, scopes/roles, tenant/object-level access |
| Parameters | Path, query, headers, allowlist, default, max |
| Request body | Content type, required/optional/null, giới hạn size |
| Success responses | Mỗi status có nghĩa gì, body/headers nào |
| Error responses | 4xx/5xx, error code, retryability, remediation |
| Concurrency | ETag, `If-Match`, conflict semantics |
| Idempotency | Operation nào cần key; mismatch/retention |
| Pagination | Filter, sort, cursor, consistency |
| Cache | `Cache-Control`, `Vary`, `ETag` và data classification |
| Async | Status resource, polling, cancel, expiry |
| Quota | Rate limit, `429`, `Retry-After`, batch cost |
| Examples | Hợp lệ, thiếu quyền, validation, retry, conflict |
| Compatibility | Field extension, enum, deprecation, version |
| SLO/limits | Timeout, payload, batch, expected scale nếu công bố |

Không phải mọi endpoint đều có tất cả mục trên; nhưng **mục nào ảnh hưởng quyết định client phải có chủ sở hữu và được công bố ở nơi phù hợp**.

### Đặc biệt: không chỉ liệt kê status code

Dòng `"409": "Conflict"` trong OpenAPI chưa đủ. Consumer cần biết **conflict gì**, có phải do phiên bản ETag, trạng thái nghiệp vụ, idempotency mismatch hay hạn mức? Hướng xử lý có thể rất khác nhau.

## 8. Ví dụ OpenAPI 3.1 rút gọn: đơn hàng và tác vụ xuất báo cáo

Một đặc tả cho hai dạng hành vi:

```yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.4.0
servers:
  - url: https://api.example.test
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Đọc đơn hàng thuộc phạm vi đã xác thực
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Đọc representation hiện tại thành công
          headers:
            Cache-Control:
              schema:
                type: string
              description: Chính sách cache của dữ liệu riêng tư
            ETag:
              schema:
                type: string
              description: Validator cho selected representation
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "304":
          description: Chưa thay đổi cho một conditional GET hợp lệ
          headers:
            ETag:
              schema:
                type: string
        "401":
          description: Chưa xác thực
        "403":
          description: Không có quyền
        "404":
          description: Không tìm thấy hoặc được che theo chính sách
  /v1/report-exports:
    post:
      operationId: createReportExport
      summary: Tạo tác vụ xuất báo cáo bất đồng bộ
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          description: Khóa ổn định cho một ý định tạo export
          schema:
            type: string
            minLength: 1
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateExportRequest"
      responses:
        "202":
          description: Đã tiếp nhận yêu cầu; chưa bảo đảm kết quả cuối
          headers:
            Location:
              description: URI theo dõi operation của API này
              schema:
                type: string
            Retry-After:
              description: Gợi ý nhịp polling theo contract cụ thể
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "400":
          description: Input sai hoặc thiếu
        "401":
          description: Chưa xác thực
        "403":
          description: Không có quyền tạo export
        "409":
          description: Trạng thái xung đột theo mã lỗi đã công bố
        "429":
          description: Vượt quota; có thể kèm Retry-After
        "503":
          description: Dịch vụ tạm không sẵn sàng
  /v1/operations/{operationId}:
    get:
      operationId: getOperation
      summary: Theo dõi trạng thái tác vụ
      security:
        - bearerAuth: []
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Đọc trạng thái thành công; job có thể chưa hoàn thành
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "404":
          description: Không tồn tại hoặc bị che theo chính sách
        "410":
          description: Tài nguyên trạng thái đã hết hạn truy xuất
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Order:
      type: object
      required: [id, status, totalAmountMinor, currency]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [READY, PACKING, SHIPPED]
        totalAmountMinor:
          type: integer
          minimum: 0
        currency:
          type: string
          pattern: "^[A-Z]{3}$"
      additionalProperties: true
    CreateExportRequest:
      type: object
      required: [from, before, format]
      properties:
        from:
          type: string
          format: date
        before:
          type: string
          format: date
        format:
          type: string
          enum: [csv]
      additionalProperties: false
    Operation:
      type: object
      required: [operationId, state]
      properties:
        operationId:
          type: string
        state:
          type: string
          enum: [QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED]
      additionalProperties: true
```

**Đây là OpenAPI đào tạo, không phải hợp đồng production đã hoàn chỉnh.** Nó chưa cung cấp mọi example, schema Problem Details, tất cả field/TTL và chi tiết scope quyền. Đặc tả thể hiện một điểm quan trọng: **tạo report là 202/operation**, không thể để tài liệu văn bản mô tả 201/file tức thì.

### 8.1. 200 trên operation không nghĩa job đã thành công

`GET /v1/operations/op_901` có thể trả `200 OK` với `state: RUNNING` hoặc `FAILED`. HTTP `200` xác nhận **request đọc status resource thành công**, không xác nhận công việc nền đã đạt outcome thành công.

### 8.2. OpenAPI không làm runtime tự tuân thủ

Khai báo `additionalProperties: false` trên CreateExportRequest không ngăn một handler bỏ qua unknown input nếu không validate. Khai báo `bearerAuth` không tự đảm bảo mọi gateway/handler kiểm tra quyền. Cần **code, policy và executable tests** tương ứng.

## 9. Đồng bộ HTTP method, status và response headers

HTTP semantics là một trong những nơi dễ drift nhất vì nhiều đội chỉ tập trung vào body JSON.

| Hành vi | Hợp đồng cần đúng | Drift cần phát hiện |
|---|---|---|
| `GET` đọc tài nguyên | Không gây side effect nghiệp vụ do client yêu cầu | GET làm ghi/charge ngoài dự đoán |
| `HEAD` | Semantics như GET nhưng không có response content | API gửi body hoặc metadata sai không giải thích |
| Tạo resource đồng bộ | Thường `201 Created` và `Location` nếu hợp đồng công bố URI | Đổi sang 200/202 mà không update client |
| Accepted async | `202 Accepted` + cách theo dõi theo quy ước API | Docs nói completed nhưng job còn queued |
| Response `204` | Không gửi message body | Handler serialize JSON sau 204 |
| Conditional GET | `ETag`, `If-None-Match`, `304` theo điều kiện HTTP | Trả 304 trước khi kiểm tra quyền |
| Concurrency | `If-Match`, `412` khi precondition thất bại | API lặng lẽ ghi đè phiên bản cũ |
| Redirect | `Location`, method semantics, bảo vệ token | SDK tự theo redirect lộ Authorization |
| Rate limit | `429`, `Retry-After` nếu có; phạm vi quota | Server giảm tốc nhưng docs khuyên retry ngay |
| Service temporarily unavailable | `503`, retry theo policy, có thể `Retry-After` | Docs chỉ ghi 500 chung |
| Expired resource | `404`/`410` tùy lịch sử và privacy | Tài liệu hứa giữ 7 ngày nhưng xóa sớm |

### 9.1. Status trả thành công có phải body không?

Một API trả `204 No Content` không được gửi body. Nếu OpenAPI mô tả `204` cùng `content: application/json` rồi SDK luôn cố giải mã JSON, hai phía không nhất quán. Cần test raw HTTP response, không chỉ object server-side trước khi framework serialize.

### 9.2. Location, Content-Location và Retry-After không thay nhau

`Location` thường được dùng trong create/redirect workflows, `Content-Location` mô tả URI liên quan đến representation và `Retry-After` truyền chỉ dẫn về thời điểm theo HTTP. Tài liệu không nên coi chúng là ba nhãn thay thế cho một “status URL”.

### 9.3. Gateway có thể là nơi phát response

Nếu gateway trả `429` trước backend, việc chỉ test Orders handler sẽ bỏ sót header/payload mà consumer nhận. **Contract ở ranh giới public** phải được kiểm ở đường đi qua gateway/CDN/WAF tương ứng.

## 10. Đồng bộ request schema và quy tắc validation

Hợp đồng phải trả lời cụ thể:

- Trường nào `required`?
- Trường nào được phép `null`?
- Khi field vắng mặt, server có default thật sự hay chỉ schema có chú thích `default`?
- Unknown fields bị từ chối hay bỏ qua?
- Type là số nguyên, string hay decimal string?
- Kiểu ngày, timezone, precision và ranh giới thời gian?
- Giới hạn body, array length, field length, depth?
- Enum là tập khép kín hay có thể mở?
- PUT/PATCH có ngữ nghĩa cập nhật và concurrency gì?
- Field nào chỉ đọc, trường nào có thể ghi, role nào có quyền?

Ví dụ drift:

```yaml
# OpenAPI snippet
type: object
required: [customerId, deliveryMethod]
properties:
  customerId:
    type: string
  deliveryMethod:
    type: string
    enum: [HOME, PICKUP]
additionalProperties: false
```

Nhưng handler thực tế:

```text
Input: {"customerId":"cust_17","deliveryMethod":"DRONE"}
Runtime: 201 Created

→ Vi phạm enum contract nếu server chấp nhận DRONE
  mà tài liệu không công bố; ngược lại, nếu DRONE
  là tính năng hợp lệ, cần rollout/version/schema đúng.
```

### 10.1. Test both positive and negative

Kiểm thử dữ liệu hợp lệ chưa đủ. Phải gửi thiếu field, null, sai type, enum lạ, unknown key, array vượt max, Unicode và con số vượt safe integer, rồi so status/error/body **và side effect** với hợp đồng.

### 10.2. Đừng hiểu OpenAPI default là runtime guarantee

Schema có `default: 20` cho `limit` là mô tả ý nghĩa; server phải thực hiện đúng. Một số tool sẽ đưa default vào SDK, tool khác không. Không mặc định API framework đã tự điền.

### 10.3. Request vs response có thể mở/đóng khác nhau

Server có thể từ chối unknown fields ở request command để ngăn silent drop, trong khi client có thể bỏ qua unknown response fields để hỗ trợ tiến hóa additive. Tài liệu phải nói rõ policy hai chiều; OpenAPI schema không tự buộc tất cả deserializers cư xử giống nhau.

## 11. Đồng bộ error contract, không chỉ happy path

Một error response dự kiến:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 422,
  "code": "INVALID_DELIVERY_METHOD",
  "invalidParams": [
    {
      "name": "/deliveryMethod",
      "reason": "Supported values are HOME and PICKUP."
    }
  ]
}
```

Trong RFC 9457, `type`, `title`, `status`, `detail`, `instance` là các thành phần được xác định của Problem Details; `code` và `invalidParams` là **extension members theo contract ví dụ**, không phải trường bắt buộc của mọi lỗi HTTP.

### Các câu hỏi cần ghi vào docs

- Trong điều kiện nào trả `400` so với `422`?
- Khi sai credential, có `401` và challenge phù hợp không?
- Khi caller không có quyền biết tài nguyên tồn tại, API chọn `403` hay `404`?
- Khi cập nhật xung đột, là `409` hay `412`?
- Khi idempotency key được dùng lại với payload khác, lỗi có mã nào?
- Khi `429`, trường hợp nào có `Retry-After`?
- Khi timeout mà upstream có thể đã commit, client được tra cứu ý định cũ thế nào?
- Error code có ổn định qua version không; unknown code nên fallback ra sao?
- Tài liệu có lộ stack trace, nội bộ hoặc PII trong ví dụ không?

**Không được nâng một 500 ngẫu nhiên thành “hợp đồng chính thức” chỉ vì nó xuất hiện trong production.** Cần xác định đó là lỗi implementation/hạ tầng hay thay đổi chủ đích.

## 12. Đồng bộ xác thực, phân quyền và privacy

OpenAPI có thể khai báo:

```yaml
security:
  - bearerAuth: []
```

Nhưng điều đó chỉ mô tả cơ chế xác thực ở mức API operation. Nó **không biểu đạt đầy đủ**:

- Tenant hiện tại được xác định từ đâu?
- User có được xem một order cụ thể không?
- Client-credential token được dùng cho những endpoint nào?
- Có cần scope/role nào ngoài credential không?
- Trường email, địa chỉ và file download được kiểm tra quyền như thế nào?
- Permission bị thu hồi giữa lúc request và cache hit có được áp dụng?
- Những endpoint public thật sự có thể dùng shared cache không?
- Webhook delivery xác minh chữ ký/certificate thế nào?
- Những dữ liệu nào không được ghi vào logs, docs và ví dụ?

### Một drift bảo mật có thể không bị schema test phát hiện

```text
GET /v1/orders/ord_401
Token user A → 200 đúng đơn A
Token user B → 200 cũng đúng schema, nhưng trả đơn của A

OpenAPI schema validation: PASS
Authorization contract: FAIL nghiêm trọng
```

Do đó cần **cross-user/tenant negative tests** ở producer và gateway, không chỉ kiểm content type hoặc required fields.

### Tài liệu không được lưu credential thật

Ví dụ trên portal và collection thử nghiệm phải dùng **token giả, account giả và dữ liệu tổng hợp/anonymized đã được phép công bố**. Không đưa bearer token, cookie, HMAC secret, signed URL, thông tin cá nhân thật hoặc internal hostname nhạy cảm vào OpenAPI examples.

## 13. Đồng bộ phân trang, filter và sorting

Một collection contract có thể ghi:

```http
GET /v1/orders?status=READY&sort=createdAt,id&limit=20 HTTP/1.1
Authorization: Bearer <access_token>
```

```json
{
  "items": [
    {"id":"ord_401","status":"READY"},
    {"id":"ord_402","status":"READY"}
  ],
  "page": {
    "limit": 20,
    "nextCursor": "opaque-example",
    "hasMore": true
  }
}
```

Những điều **không thể chỉ xem schema là biết**:

- `limit` mặc định và tối đa; endpoint/gateway có giống nhau không?
- Filter áp trước hay sau authorization và pagination?
- `sort` có tie-breaker ổn định không?
- Cursor có gắn với filter/tenant/sort không?
- Snapshot nào được bảo đảm khi dữ liệu đang thay đổi?
- `hasMore` chính xác hay là gợi ý?
- `totalCount` có cần/được tính chính xác?
- Các field của item summary có thay đổi theo `fields`/`include` không?

**Giữ nguyên JSON nhưng thay sort order mặc định có thể là thay đổi hành vi breaking.** Kiểm thử contract phải bao phủ ngữ nghĩa và pagination dưới dữ liệu biến động, không chỉ “GET trả 200, array là array”.

## 14. Đồng bộ cache, ETag và headers liên quan

Một tài liệu có thể hứa:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "ord_401-v5"
Content-Type: application/json

{"id":"ord_401","status":"READY"}
```

Client gọi lại:

```http
GET /v1/orders/ord_401 HTTP/1.1
Authorization: Bearer <access_token>
If-None-Match: "ord_401-v5"
```

Nếu representation chưa thay đổi **và caller hiện vẫn có quyền**, API có thể trả `304 Not Modified`. Nếu quyền đã bị thu hồi, không được trả 304 chỉ vì ETag cũ khớp.

### Những lỗi drift thường thấy

- Tài liệu nói `no-store` nhưng CDN đã override thành cache public.
- Docs mô tả `ETag` mà server không phát hoặc không đổi khi response đổi.
- `Vary` thiếu header/variant ảnh hưởng representation.
- Shared cache trả dữ liệu user A cho user B vì key thiếu quyền/tenant.
- Server trả 304 cho client không có cached representation phù hợp.
- Data expiry hoặc revocation không làm mất quyền đọc cached content đúng chính sách.
- `Cache-Control: no-cache` bị giải thích sai là “không được lưu”.

**`no-cache` cho phép cache lưu nhưng yêu cầu revalidation trước reuse; `no-store` ngăn HTTP cache lưu theo semantics RFC 9111.** Docs nên mô tả lựa chọn phù hợp cho dữ liệu public/private, không chỉ ghi tên directive.

### 14.1. Những tầng phải được kiểm

- Origin service và middleware của framework.
- API Gateway/proxy/CDN.
- Client HTTP cache và service worker nếu có.
- Backend application cache như Redis.
- Configuration khác nhau giữa production/staging/region.

Một spec đúng tại origin có thể **không còn đúng tại edge**; hành vi ở public boundary mới là điều consumer thực sự thấy.

## 15. Đồng bộ độ tin cậy, retry, idempotency và tác vụ nền

Docs hứa “gửi POST lại nếu gặp timeout” mà không có idempotency policy có thể làm trùng thanh toán hay export.

### 15.1. Mất response không chứng minh thao tác thất bại

```text
Client POST /v1/report-exports
Server tạo op_901 và commit
Response 202 bị mất do kết nối
Client retry với key mới
Server tạo op_902

→ Hai công việc cho một ý định của người dùng.
```

Hợp đồng cần công bố `Idempotency-Key`, phạm vi, fingerprint so khớp payload, retention và cách tra lại operation theo ý định. Tests phải mô phỏng **response loss after commit**.

### 15.2. HTTP timeout khác operation deadline

```text
POST timeout: 10 giây ở client
Export job execution deadline: 30 phút
Status retention: 7 ngày
Result retention: 24 giờ
```

Các mốc này **khác nhau**; ghi một trường `timeout: 10s` trong docs có thể khiến đối tác nghĩ job bị hủy khi HTTP client ngừng chờ. Cần tách rõ từng khái niệm và state machine.

### 15.3. Retry-After là một chỉ dẫn có ngữ nghĩa HTTP

`Retry-After` có thể là **số giây nguyên không âm** hoặc **HTTP-date**, và được dùng trong những ngữ cảnh như `503`, `3xx` hoặc `429`. Với `202` polling, API có thể dùng nó làm gợi ý theo **quy ước được công bố**, không phải mặc định mọi `202` đều có.

Contract tests cần kiểm cả định dạng, đơn vị, giá trị hợp lệ, và việc client không retry sớm hơn mốc server yêu cầu.

### 15.4. Idempotency không được tự hiểu từ retry

Một request POST non-idempotent không tự trở nên an toàn chỉ vì status `503` có `Retry-After`. Specs và docs phải chỉ cách **tra trạng thái/đối soát** khi kết quả chưa rõ.

## 16. Ví dụ request/response là tài sản kiểm thử, không nên chỉ copy tay

Một trang API có thể chứa:

```http
POST /v1/report-exports HTTP/1.1
Authorization: Bearer <test_token>
Content-Type: application/json
Idempotency-Key: export-intent-example-1

{"from":"2026-11-01","before":"2026-12-01","format":"csv"}
```

và response:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_demo_901
Content-Type: application/json

{"operationId":"op_demo_901","state":"QUEUED"}
```

Nếu team sửa schema thành `"operationId" → "id"` nhưng quên ví dụ, tài liệu bắt đầu tự mâu thuẫn. Có thể quản lý ví dụ bằng **golden fixtures** được validate trong CI:

1. Parse JSON của ví dụ.
2. Validate request/response theo schema tương ứng.
3. Kiểm tra status/media type/headers khớp operation.
4. Dùng mock hoặc test producer thực trong staging để xác nhận ví dụ vẫn khả thi.
5. Snapshot/diff ví dụ sau mỗi change; review các khác biệt về ý nghĩa.
6. Sinh ví dụ người dùng từ **fixture đã được xét duyệt**, không từ traffic production chứa PII.

### 16.1. Ví dụ đúng schema có thể sai nghiệp vụ

Một JSON sample hợp type vẫn có thể ghi `state: "SUCCEEDED"` trước khi job tạo file. Do đó phải có **scenario tests** kiểm tra đường chuyển trạng thái hoặc kiểm tra producer thật, không chỉ schema snapshot.

### 16.2. Không dùng ID/token có thể gây side effect thật

Collection ví dụ nên hướng tới **sandbox/test tenants** và tài nguyên giả; request POST minh họa không được vô tình tạo payment/send email trong production khi người học bấm “Try it out”.


## 17. SDK, mock server và portal phải cùng xuất phát từ hợp đồng

Một hệ sinh thái API có thể cung cấp:

- Trang tài liệu tham khảo (reference portal).
- OpenAPI JSON/YAML để tải về.
- SDK Java, JavaScript, Python hoặc ngôn ngữ khác.
- Postman collection hoặc mẫu `curl`.
- Mock server và sandbox.
- Ví dụ webhook/event payload.
- Hướng dẫn error handling, migration và changelog.

Nếu mỗi artifact được sửa riêng, sai lệch có thể xuất hiện **giữa chính các tài liệu**, ngay cả trước khi gọi server.

### 17.1. Thứ tự phát hành được khuyến nghị

```text
Reviewed Contract Revision
       │
       ├─> OpenAPI / schema validation
       │
       ├─> Reference documentation render
       │
       ├─> SDK generation/build/test
       │
       ├─> Mock behavior + example fixtures
       │
       ├─> Consumer/provider contract tests
       │
       └─> Changelog + migration guide
```

Các công cụ có thể khác nhau, nhưng cần **revision identity** để biết SDK `v1.4.0` được sinh từ đặc tả nào và test với producer revision nào.

### 17.2. Generated code không tự bảo đảm đúng behavior

SDK sinh từ OpenAPI thường biết path, request type, response type hoặc status dự kiến. Nó có thể **không biết**:

- Khoảng chờ `Retry-After` của API cụ thể.
- Thời điểm một tác vụ `202` thực sự hoàn thành.
- Idempotency key phải giữ ổn định sau timeout.
- Độ trễ nhất quán của read model.
- Quyền object-level của từng user.
- Điểm không thể hủy hoặc tác động từng phần.

Phần này cần documentation và logic client tương ứng, đôi khi phải có **SDK integration tests**. Không dựa vào việc codegen thành công để tuyên bố consumer chắc chắn đúng.

### 17.3. Mock chỉ chứng minh hợp đồng giả lập

Mock server được cấu hình từ OpenAPI có thể trả đúng `202` trong khi production vẫn trả `201`. Test chỉ chạy với mock chứng minh client hiểu **hợp đồng mong đợi**, chưa chứng minh **producer thực hiện hợp đồng**.

Cần ít nhất một đường kiểm tra producer thật tại môi trường kiểm soát, và có kế hoạch xác minh ở ranh giới public sau deploy.

## 18. Kiểm tra theo nhiều cấp: mỗi cấp bắt một loại drift

Một chiến lược kiểm chứng thường có nhiều lớp:

| Cấp | Kiểm tra | Bắt được | Không tự bảo đảm |
|---|---|---|---|
| **Parse/lint spec** | Cú pháp, references, style và quy tắc tài liệu | OpenAPI lỗi, thiếu mô tả | Runtime có đúng không |
| **Schema/example validation** | Body sample khớp schema | Required/type/mẫu sai | Workflow và phân quyền |
| **Provider contract test** | Handler/server thật so với spec | Mismatch status/headers/schema | Mọi đường gateway/region |
| **Consumer-driven test** | Các expectation consumer đang sử dụng | Thay đổi phá consumer cụ thể | Consumer chưa được ghi nhận |
| **Integration test** | Gateway, DB, auth, cache, queue, upstream | Sai khác giữa các tầng | Mọi tải/traffic production |
| **End-to-end journey** | Tác vụ hoàn chỉnh | Lỗi workflow/side effect | Các trường hợp chưa được mô phỏng |
| **Post-deploy smoke test** | Public endpoint trên release mới | URL/config/route/headers sai | Toàn bộ nghiệp vụ |
| **Runtime conformance signal** | Quan sát có giới hạn với traffic thật | Drift phát sinh do config/feature flags | Tính đúng 100% của mọi response |

**Độ tin cậy đến từ sự phối hợp các lớp, không từ một công cụ duy nhất.**

### 18.1. Đừng làm CI chỉ “OpenAPI parse thành công”

Một tài liệu hợp YAML, tất cả `$ref` đúng và không thiếu `operationId` vẫn có thể nói POST trả `201` trong khi server trả `202`. Phải có **conformance evidence** từ implementation.

### 18.2. Test theo rủi ro và thay đổi

Các endpoint thanh toán, cấp quyền, tải dữ liệu nhạy cảm và update trạng thái quan trọng cần kiểm tra kỹ hơn một GET catalog công khai. Có thể phân tầng tests để CI đủ nhanh, nhưng **không được bỏ rủi ro chỉ vì tests khó viết**.

## 19. Một pipeline CI ngăn contract drift từ pull request

Một pipeline có thể thiết kế theo luồng:

```mermaid
flowchart TD
    A[PR đổi code hoặc contract] --> B[Parse + lint OpenAPI]
    B --> C[Validate JSON Schema + examples]
    C --> D[So sánh với contract release cũ]
    D --> E{Breaking change không được duyệt?}
    E -- Có --> X[Block PR hoặc yêu cầu version/migration]
    E -- Không --> F[Build/test provider]
    F --> G[Provider conformance tests]
    G --> H[Consumer contracts + SDK tests]
    H --> I[Integration/negative/security tests]
    I --> J{Tất cả gate quan trọng PASS?}
    J -- Không --> Y[Không tạo release artifact]
    J -- Có --> K[Đóng gói spec + docs + SDK theo revision]
    K --> L[Deploy staging và smoke test]
    L --> M[Phát hành từng đợt + giám sát production]
```

Đây là **thiết kế pipeline minh họa**, không phải cam kết một hệ thống CI sẽ tự tạo các gate này. Mỗi nhóm phải chọn công cụ và đánh giá chi phí.

### 19.1. Những điều nên fail build

- OpenAPI không parse được, `$ref` không resolve hoặc cấu trúc sai.
- Operation bị xóa/đổi method không theo version policy.
- Response mẫu không khớp schema đã công bố.
- Provider trả status/content type/body khác hợp đồng trong test.
- Field required bị bỏ hoặc kiểu dữ liệu bị thay không có migration.
- Consumer-driven contract tests của consumer được cam kết hỗ trợ thất bại.
- Endpoint nhạy cảm mất yêu cầu auth/security test thất bại.
- Changelog/migration bị thiếu khi quy tắc phát hành yêu cầu.

### 19.2. Những điều cần review thủ công

Không phải mọi diff đều cho phép máy phán “breaking” chính xác. Ví dụ thay `status` từ “đã ghi nhận yêu cầu” sang “đã hoàn thành thanh toán” không đổi schema JSON. Cần người chịu trách nhiệm nghiệp vụ xác nhận ý nghĩa, cập nhật tài liệu, test kịch bản và công bố thay đổi.

## 20. Lint và validate OpenAPI: hữu ích nhưng có giới hạn

Linting có thể tìm các lỗi kiểu:

- Path parameter `{orderId}` thiếu parameter `in: path`.
- `$ref` sai hoặc schema không thể resolve.
- Thiếu `operationId`/summary/description theo style guide nội bộ.
- Response `204` lại khai báo payload không phù hợp.
- Các endpoint dùng naming/error conventions không thống nhất.
- Endpoint cần security nhưng thiếu khai báo.
- Ví dụ dùng sai format, type hoặc enum.
- Mô tả `Retry-After` thiếu hoặc không thống nhất với policy.
- Có schema/operation bị bỏ dùng mà chưa có migration plan.

### 20.1. Lint có thể kiểm quy tắc nội bộ

Ví dụ một rule-set quản trị:

```text
Every public operation:
  - has a stable operationId
  - declares authentication expectations
  - documents common error shape or approved exception
  - has at least one valid success example
  - has an owner and changelog link
  - declares request size/page size bounds when relevant
  - declares 429 and related throttle behavior when rate-limited
```

Đây là policy nội bộ minh họa; không phải mỗi mục trên đều bắt buộc theo OpenAPI hoặc HTTP. Điều cần phân biệt là **syntax error**, **style policy violation** và **runtime contract mismatch**.

### 20.2. JSON Schema format và validator versions

OpenAPI 3.1 dùng hệ schema phù hợp JSON Schema 2020-12. Tuy nhiên, không phải mọi thư viện đều tự thực thi `format: date-time` như một assertion bắt buộc trong mọi cấu hình. Nếu ứng dụng cần bảo đảm timestamp hợp lệ, phải kiểm tra cụ thể **validator mode và runtime validation**, không chỉ thấy keyword trong schema.

### 20.3. Không tự coi “không có response schema” là “mọi body đều đúng”

Một response thiếu content schema có thể tránh bị test bắt lỗi, nhưng đó là **lỗ hổng phủ kiểm chứng**. Nếu endpoint trả JSON được consumer dùng, nên mô tả ít nhất những trường và trạng thái mà client phụ thuộc, cùng quy tắc mở rộng.

## 21. Provider contract test: so OpenAPI với server thực thi

Một provider test gửi request vào **implementation đang chạy**, nhận raw HTTP response và đối chiếu:

- Method/path.
- Authentication + authorization.
- Status code.
- Response `Content-Type` và headers cần thiết.
- Body schema, required/optional/null.
- Error shape, failure status.
- Hành vi do test setup quy định, ví dụ side effect hoặc state transition.

### 21.1. Ví dụ test behavior `202`

Đoạn TypeScript/Node.js sau là **mẫu minh họa** dựa trên server test cô lập; nó chỉ xác minh một phần contract, không thay validation schema/ủy quyền đầy đủ:

```typescript
import assert from "node:assert/strict";
import { test } from "node:test";

const baseUrl = process.env.API_TEST_BASE_URL;
const accessToken = process.env.API_TEST_TOKEN;

test("POST report exports accepts an asynchronous operation", async () => {
  assert.ok(baseUrl, "Configure isolated test server");
  assert.ok(accessToken, "Configure test-only credential");

  const response = await fetch(baseUrl + "/v1/report-exports", {
    method: "POST",
    headers: {
      Authorization: "Bearer " + accessToken,
      "Content-Type": "application/json",
      "Idempotency-Key": "fixture-report-export-001"
    },
    body: JSON.stringify({
      from: "2026-11-01",
      before: "2026-12-01",
      format: "csv"
    })
  });

  assert.equal(response.status, 202);
  assert.match(
    response.headers.get("content-type") ?? "",
    /^application\/json(?:\s*;|$)/i
  );

  const location = response.headers.get("location");
  assert.ok(location, "202 response must carry status URI in this API");

  const body: unknown = await response.json();
  assert.ok(
    body && typeof body === "object" && !Array.isArray(body),
    "JSON object required"
  );

  const parsed = body as Record<string, unknown>;
  assert.equal(typeof parsed.operationId, "string");
  assert.equal(parsed.state, "QUEUED");
});
```

**Giới hạn của test mẫu:**

- `API_TEST_BASE_URL` phải trỏ môi trường an toàn, dữ liệu giả; không chạy test POST tác động nghiệp vụ lên production ngoài quyền.
- Một idempotency key cố định có thể va chạm khi chạy lặp; test fixture cần cô lập/reset hoặc dùng intent ID riêng phù hợp.
- Test đang kiểm một đường `QUEUED` dự kiến của fixture; production có thể đưa operation lên `RUNNING` rất nhanh, nên contract thực tế có thể chỉ yêu cầu state thuộc tập hợp non-terminal. Test phải gắn vào **fixture và timing thực sự bảo đảm**.
- Test chưa kiểm `Location` trỏ đúng operation, quyền, lỗi, schema đầy đủ hay callback.
- HTTP method/status/headers của **gateway public** có thể khác test gọi nội bộ; cần bổ sung một lớp integration/smoke.

### 21.2. Khẳng định HTTP body có nghĩa hơn việc đọc object internal

Nếu handler trả một object JavaScript hợp lệ nhưng framework/proxy biến thành `204` không body hoặc đổi `Content-Type`, unit test handler có thể PASS trong khi client nhận response sai. Contract tests nên kiểm **HTTP wire representation** tại điểm cần cam kết.

### 21.3. Kiểm tra side effect

Với POST tạo operation, kiểm tra database/queue chỉ tạo **một operation** trong phạm vi idempotency. Nếu response mất sau commit, retry cùng key không được tạo operation thứ hai. Test schema riêng không phát hiện được điều đó.

## 22. Consumer-driven contract tests: bảo vệ kỳ vọng đang được sử dụng

Provider có thể cho rằng thêm một trường response là thay đổi không phá vỡ; nhưng SDK cũ dùng strict decoder có thể reject field mới. Một **consumer-driven contract** ghi lại những kỳ vọng mà consumer được hỗ trợ đang dựa vào.

Ví dụ:

```text
Consumer Warehouse UI:
  - GET /v1/orders/{id} with authorized token
  - requires id: string
  - requires status: "READY" | "PACKING" | "SHIPPED"
  - accepts additional response properties
  - treats unknown status as unsupported, not delivered

Consumer Report Batch:
  - POST /v1/report-exports with Idempotency-Key
  - expects 202 and status URL
  - polls until terminal state
  - does not assume file ready at HTTP 202
```

Provider verifies các expectation này với implementation thực, không chỉ với mock.

### 22.1. Điều gì làm consumer contract hữu ích?

- Nó bắt đúng **field/hành vi consumer thật sự dùng**.
- Khi provider thay behavior, test phản ánh ảnh hưởng tới người tích hợp cụ thể.
- Có thể chạy trước khi release để phát hiện incompatibility.
- Giúp team chủ động liên hệ consumer khi muốn thay đổi contract.

### 22.2. Giới hạn

- Một consumer contract không bao phủ những consumer không được ghi nhận.
- Consumer có thể chưa cập nhật test sau khi business flow đổi.
- Contract chỉ kiểm những gì đã mô tả, không tự phát hiện lỗ hổng phân quyền, consistency, cache hay retry.
- Mỗi nhóm consumer có thể trông đợi các trường khác nhau; không nên ép tất cả vào một mock cố định không theo task.

Cần kết hợp **producer conformance, consumer contracts, security/negative tests và theo dõi phiên bản**.

## 23. Integration tests: kiểm tra cả gateway, cache, queue và upstream

Một request thực đi qua nhiều lớp:

```mermaid
sequenceDiagram
    participant C as API Client
    participant G as Gateway/CDN
    participant A as Orders API
    participant D as Database
    participant Q as Job Queue
    C->>G: POST /report-exports + token/key
    G->>A: Forward và áp policy
    A->>D: Persist operation intent
    A->>Q: Schedule job theo outbox/policy
    A-->>G: 202 + Location
    G-->>C: 202 + Location hoặc response đã biến đổi
```

Dù API handler luôn trả `202`, gateway có thể:

- Xóa/viết lại `Location`.
- Trả `429` theo quota chưa được tài liệu hóa.
- Từ chối header `Idempotency-Key` hoặc giới hạn kích thước khác.
- Thêm redirect hoặc redirect sai origin.
- Thay `Content-Type` và body lỗi.
- Cache một response không được phép.
- Timeout sau khi backend đã commit.

### Những tests tích hợp quan trọng

1. **Public base URL** trỏ đúng deployment/version.
2. Credential/role/tenant được áp đồng nhất qua gateway và service.
3. `Location` và status URI dùng được từ bên ngoài.
4. `Retry-After` và quota semantics nhìn thấy từ client.
5. Error bodies consistent, không lộ internal PII.
6. Caching headers và ETag/304 đúng ở edge.
7. Timeout không gây retry POST trùng tự động tại nhiều tầng.
8. Operation status đọc được sau restart/worker recovery.
9. Feature flag/region không tạo response khác contract mà không được khai báo.
10. Sandbox có thể tái tạo các tình huống đã công bố.

**Test origin pass không đủ chứng minh public contract pass.**

## 24. Kiểm thử ngữ nghĩa và trạng thái: ngoài JSON Schema

Một response JSON có thể luôn khớp schema trong khi hệ thống xử lý sai.

### 24.1. Kịch bản trạng thái xuất báo cáo

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    QUEUED --> CANCEL_REQUESTED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> SUCCEEDED: Đã vượt điểm không thể dừng
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

Nếu tài liệu nói hủy chỉ là **best effort**, client không được tự coi `202` của yêu cầu cancel là `CANCELLED`. Tests phải kiểm race giữa cancel và commit, retry cancel, cleanup và trạng thái terminal.

### 24.2. Kịch bản thanh toán

Các phép kiểm có thể gồm:

- POST có idempotency key tạo nhiều nhất một ý định thanh toán trong scope.
- Response timeout sau provider charge không gây double charge khi client retry cùng key.
- `SUCCEEDED` chỉ khi payment state có đủ bằng chứng theo contract.
- Client mới không thể lợi dụng unknown field để đổi phí/role.
- Trả lỗi xung đột/timeout nhưng không tự công bố “chưa trừ tiền” khi kết quả chưa rõ.

### 24.3. Kịch bản phân trang

Hai trang kết quả phải tuân thủ filter, sort và cursor policy, kể cả khi có insert/delete, không phải chỉ trả một mảng JSON hợp lệ. Nếu API cam kết snapshot, tests cần tạo dữ liệu thay đổi và xác minh snapshot giữ đúng.

### 24.4. Kịch bản bảo mật

Một user B không thể xem, cập nhật hoặc tải file của user A chỉ vì biết ID. Điều này phải đúng ở **cache hit, conditional GET, batch, include, Range và signed URL issuance**.

## 25. Negative tests, boundary tests và mô phỏng lỗi

Happy path thường không lộ lỗi documentation drift. Hãy thử những trường hợp người tích hợp thực sự gặp:

| Trường hợp | Điều cần chứng minh |
|---|---|
| Request thiếu required field | Status, error code, không side effect |
| Unknown field sai chính tả | Chính sách reject/ignore đúng, không thành công giả |
| Field null trong khi schema không cho phép | Validation đúng, không thay đổi dữ liệu |
| Enum value không được hỗ trợ | Lỗi/fallback hợp đồng |
| Số lớn, ngày không hợp lệ, Unicode | Type/format/range xử lý nhất quán |
| Body quá lớn hoặc batch quá nhiều ID | Status/limit công bố, không cạn tài nguyên |
| Tenant B truy cập ID tenant A | 403/404 theo policy, không rò metadata |
| Idempotency key cùng payload | Return same intent/result theo retention |
| Idempotency key khác payload | Lỗi mismatch, không chạy side effect thứ hai |
| Mất response sau commit | Client có đường tra cứu/reconcile |
| ETag sai trong PATCH/PUT | 412 nếu precondition thất bại theo contract |
| File/result hết hạn | 404/410/renew signed URL theo policy |
| `Retry-After` quá dài | Client không retry sớm vì deadline |
| Gateway trả 429 trước handler | Error/header đúng theo public contract |
| Webhook lặp/đến sai thứ tự | Dedup, authoritative status, không ghi đè state |
| Worker crash giữa commit và event | Outbox/recovery, không mất notification hoặc tạo trùng |
| Có cache stale và đổi quyền | Không phục vụ data ngoài quyền |
| Schema version mới ở một region | Mọi caller được route tới version phù hợp |

### Không thử bừa ở production

Các kịch bản có thể gây mất dữ liệu, charge hoặc spike tải nên chạy ở sandbox/staging với synthetic resources và mock dependencies phù hợp. Production smoke checks phải **an toàn, idempotent hoặc read-only theo hợp đồng** và không vượt quota.

## 26. Contract diff: phát hiện breaking changes trước khi phát hành

So OpenAPI giữa bản đã phát hành và bản đề xuất có thể chỉ ra:

- Xóa/đổi path hoặc HTTP method.
- Bỏ một status/response header client đang phụ thuộc.
- Chuyển optional thành required trên request.
- Thắt chặt giới hạn field, array, enum hay body.
- Đổi type/format, ví dụ integer → string.
- Bỏ một property response cần thiết.
- Đổi security requirements hoặc scopes.
- Bỏ media type đã hỗ trợ.
- Đổi cách xử lý unknown fields, default, pagination.
- Thay error contract hoặc retry behavior.

### 26.1. “Additive” không phải lúc nào tương thích

| Thay đổi | Rủi ro |
|---|---|
| Thêm response field | Client strict decoder có thể lỗi; response lớn hơn |
| Thêm enum value | Exhaustive switch/decision logic có thể lỗi |
| Thêm optional request field | Client mới gửi tới server cũ có thể bị reject/silent drop |
| Thêm status `202` vào endpoint trước đây luôn `201` | Thay đổi workflow quan trọng |
| Thêm required response field | Client mới đọc server cũ có thể lỗi |
| Thêm authorization scope bắt buộc | Client trước đây thành công nay bị từ chối |
| Nâng default page size | Tăng bytes, latency và hiệu năng |
| Đổi cache policy | Tác động staleness/privacy và request rate |

**Diff tool không tự biết ý nghĩa nghiệp vụ.** Cần người review định nghĩa khi nào thay đổi yêu cầu version mới, migration guide, opt-in hoặc deprecation.

### 26.2. Một thay đổi tài liệu cũng có thể breaking

Nếu producer đã hoạt động sai trong một thời gian và consumer đã dựa vào behavior thực tế, chỉ sửa OpenAPI cho khớp runtime có thể hợp thức hóa một **breaking discrepancy** đối với những consumer làm theo docs. Cần đánh giá phạm vi ảnh hưởng, không tự quyết “runtime là chân lý nên chỉ update docs”.

## 27. Kiểm tra runtime drift có kiểm soát và bảo vệ dữ liệu

Trong production, telemetry có thể giúp phát hiện response không được công bố hoặc header bị biến đổi:

```json
{
  "route": "POST /v1/report-exports",
  "apiVersion": "v1",
  "deploymentId": "release-example-2026-11-27",
  "httpStatus": 202,
  "contentType": "application/json",
  "hasLocation": true,
  "responseSchemaCheck": "PASS",
  "specRevision": "example-abc123"
}
```

Đây là log **tổng hợp/minh họa**, không cần chứa raw request/response body hoặc token.

### 27.1. Những tín hiệu thực tế

- Các status code chưa xuất hiện trong approved contract.
- Media type khác dự kiến.
- Response mất `Location`/`ETag`/`Retry-After` khi contract yêu cầu.
- Tỷ lệ schema mismatch ở sampled responses có kiểm soát.
- Endpoint trả 404/410 trước retention đã công bố.
- Rate-limit rejection tăng sau đổi gateway config.
- p95/p99 tăng sau khi thêm fields vào response.
- SDK deserialization failures do consumer reporting.
- Các region trả schema/behavior khác nhau cùng một version.
- Authorization tests phát hiện access khác nhau giữa cache hit và miss.

### 27.2. Không dùng traffic sampling như license ghi PII

Tuyệt đối không cần gửi raw bearer token, cookie, card data, địa chỉ hoặc toàn bộ body cá nhân lên hệ thống quan sát chỉ để validate schema. Có thể:

- Ghi metadata/status/schema validation result mà không lưu payload.
- Validate trên đường đi có kiểm soát rồi chỉ xuất **mã lỗi dạng aggregate**.
- Dùng synthetic canary requests với test credentials.
- Mask/redact fields/headers theo data classification.
- Có retention, sampling, quyền đọc và audit cho telemetry.
- Không ghi raw signed URLs vào logs.

### 27.3. Một response chưa thấy trong production không đồng nghĩa không tồn tại

Rare errors, edge cases và vùng không có traffic có thể chưa được quan sát. Runtime checking là **một lớp phát hiện**, không thể thay tests hợp đồng các kịch bản khó.

## 28. Môi trường, region và feature flags: cùng tên API chưa chắc cùng behavior

Một đội có:

```text
Sandbox       /v1/report-exports → 202, trả operationId
Staging       /v1/report-exports → 202, trả operationId
Production A  /v1/report-exports → 202, trả operationId
Production B  /v1/report-exports → 201, trả downloadUrl
```

Nếu production B chưa được nâng cấp, spec mới không mô tả chính xác mọi vùng phục vụ người dùng. Một client load-balanced giữa A và B có thể lỗi không ổn định.

### Hợp đồng nhiều môi trường cần nêu

- Version nào được triển khai ở từng environment/region.
- Feature nào là **opt-in**, feature nào mặc định.
- Sandbox có behavior tương ứng hay có giới hạn giả lập.
- Những chỗ khác nhau (quota, auth, data, billing, webhook delivery) đã được tài liệu hóa.
- Đường chuyển đổi/migration và thời hạn hỗ trợ bản cũ.
- Mốc release/spec revision đã được kiểm chứng.
- Nếu rollback, client mới có còn gửi field mà backend cũ không hiểu không?

### 28.1. Sandbox không nên tạo tự tin giả

Một sandbox luôn trả một JSON tĩnh `200` không giúp đối tác hiểu `429`, `503`, idempotency mismatch, async poll hoặc webhook retry. Có thể cung cấp **test triggers/fixtures** để consumer mô phỏng các nhánh quan trọng, với giới hạn an toàn và docs rõ.

### 28.2. Nếu behavior khác hợp đồng do cấu hình lỗi

Không nên tự động đổi tài liệu public để mô tả sự cố tạm. Hãy xác định expected contract, mở incident và sửa config/rollout. Nếu hành vi mới được phê duyệt là contract mới, cần version/change-control phù hợp.

## 29. Ownership và quy trình cập nhật tài liệu

Một spec có thể bị “mồ côi” khi không team nào chịu trách nhiệm. Cần ít nhất:

| Vai trò | Trách nhiệm |
|---|---|
| **API product/domain owner** | Phê duyệt semantics nghiệp vụ, lifecycle và deprecation |
| **API implementation owner** | Code, schema enforcement, provider tests |
| **Security/privacy reviewer** | Xác thực, phân quyền, dữ liệu nhạy cảm, docs examples |
| **Platform/gateway owner** | Routing, quota, cache, headers và edge behavior |
| **SDK/client owner** | Consumer compatibility, generated SDK tests |
| **Documentation owner** | Reference, guides, examples, portal, changelog |
| **Release/SRE owner** | Deployment revision, smoke checks, drift alerts và incident |

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ. Điều quan trọng là **mỗi điểm khác biệt có đường xử lý và người quyết định**, thay vì chỉ định chung “dev team”.

### 29.1. Khi PR làm thay đổi contract

Một checklist review có thể hỏi:

1. Thay đổi được mô tả trong OpenAPI chưa?
2. Bản docs/example tương ứng đã được update chưa?
3. Runtime validator/schema parser có hỗ trợ không?
4. Consumer cũ còn hoạt động không?
5. Có cần migration/deprecation/version?
6. Security/authz/caching/quota có thay đổi không?
7. Gateway/CDN có cần config mới không?
8. Tests positive/negative và provider/consumer có được thêm không?
9. Monitoring/rollback được chuẩn bị chưa?
10. Release artifact link tới revision được duyệt chưa?

### 29.2. Không “cập nhật tài liệu sau deploy” như quy trình mặc định

Nếu một thay đổi đã biết sẽ phá client, docs phải được chuẩn bị trước/cùng thời điểm rollout để consumer có thời gian nâng cấp. Với thay đổi không breaking, có thể phát hành docs tương ứng cùng version nhưng không được để ví dụ cũ gây hiểu nhầm trong nhiều tuần.

## 30. Khi phát hiện drift trong production: phân loại và khắc phục

Ví dụ: đối tác thông báo `POST /report-exports` trả 202 nhưng docs vẫn nói 201. Không chỉ sửa một dòng trong Swagger UI; cần tìm **nguyên nhân, phạm vi và tác động**.

### Quy trình xử lý

```mermaid
flowchart TD
    A[Phát hiện mismatch] --> B[Xác minh bằng request và revision an toàn]
    B --> C[Phân loại: lỗi code, config, spec hay thay đổi có chủ đích]
    C --> D[Ước lượng consumer, region, security và side effects]
    D --> E{Có rủi ro khẩn cấp?}
    E -- Có --> F[Giảm tác động: rollback, feature gate, bypass cache hoặc tạm ngừng]
    E -- Không --> G[Chọn sửa code hoặc contract qua review]
    F --> G
    G --> H[Thêm regression/contract tests]
    H --> I[Phát hành docs, SDK, migration nếu cần]
    I --> J[Theo dõi và đóng incident]
```

### 30.1. Chọn sửa code hay sửa tài liệu?

| Tình huống | Hướng chính |
|---|---|
| Code làm sai lời hứa đã chấp thuận | Sửa code/rollback để tuân thủ |
| Tài liệu lỗi thời, behavior mới đã được phê duyệt và migrate | Sửa docs/examples/SDK, xác minh tương thích |
| Producer và consumer hiểu khác ý nghĩa nghiệp vụ | Điều chỉnh contract qua review, có thể cần version |
| Gateway trả response ngoài chính sách | Sửa gateway config và test public boundary |
| Behavior mới phát sinh ngoài dự định gây lộ dữ liệu | Xử lý như sự cố bảo mật, không chỉ sửa docs |
| Không xác định hệ thống nào đúng | Không tự suy luận; liên hệ owner, tái hiện và chọn expected semantics |

### 30.2. Thông báo ảnh hưởng cho consumer

Khi thay đổi ảnh hưởng người tích hợp, cần nêu:

- Endpoint và phiên bản.
- Hành vi đã được tài liệu hóa và hành vi thực tế.
- Thời điểm/phạm vi ảnh hưởng nếu đã xác định.
- Cách tạm xử lý an toàn; đặc biệt với POST có side effect.
- Bản sửa/migration và hướng kiểm chứng.
- Quy tắc idempotency/đối soát nếu đã có operations bị lặp/không rõ kết quả.

Không hứa “hãy retry tất cả” khi có khả năng double charge hoặc create job trùng.

## 31. Tình huống thực hành: tích hợp xuất báo cáo nhiều môi trường

Một công ty cung cấp `INTEGRATION_API_FUNDAMENTALS` như nền tảng học về cách thiết kế hợp đồng giao tiếp; hãy áp dụng kiến thức vào API xuất báo cáo thực tế dưới đây.

### Bối cảnh

Một đối tác tích hợp Orders API:

- OpenAPI ghi `POST /v1/report-exports` trả `201 Created` với `downloadUrl`.
- Server mới trả `202 Accepted` với `operationId`.
- Gateway giới hạn 50 requests/phút nhưng docs ghi 200.
- `GET /operations/{id}` ở staging có `ETag`, production không có.
- Một region mới trả `state: "PROCESSING"` trong khi enum chỉ ghi `QUEUED|RUNNING|SUCCEEDED|FAILED`.
- Khi job hết hạn, một region trả 410, region khác trả 404.
- Tài liệu giới thiệu `Idempotency-Key` nhưng SDK mặc định tạo key mới ở mỗi retry.
- Sandbox chỉ có mock `200`, không mô phỏng `429`/`503`.
- Gateway đôi khi trả HTML khi 502, nhưng SDK luôn parse JSON.
- Webhook `report-export.succeeded` có event ID; consumer chưa dedup.
- Response examples trong portal chứa email và đường dẫn file thật từ log cũ.
- Một developer đề xuất đổi toàn bộ spec cho khớp production hiện tại và bỏ qua tests.

### Nhiệm vụ của bạn

1. Phân loại những mismatch thuộc **schema, HTTP, behavior, auth/privacy và operations**.
2. Xác định expected contract cho POST export: 201 hay 202? Cần thông tin quyết định nào từ domain owner?
3. Tác động của 201 → 202 tới các client cũ là gì? Vì sao không chỉ đổi số status?
4. Đề xuất quy tắc error body khi gateway trả lỗi 502/503; trong điều kiện nào API có thể không kiểm soát được body?
5. Lập kế hoạch đồng bộ OpenAPI, reference docs, SDK, mock/sandbox và runtime.
6. Đề xuất provider contract tests cho POST và GET operation.
7. Đề xuất consumer tests cho polling, unknown state, retry và idempotency.
8. Thiết kế smoke test sau deploy qua gateway để phát hiện region config drift.
9. Viết chính sách ví dụ không chứa PII/token hoặc signed URL thật.
10. Đề xuất version/migration strategy cho client chỉ biết `201`.
11. Nêu tối thiểu mười test bảo mật/hành vi lỗi.
12. Lập bảng owner, gate CI, rollback và điều kiện công bố hoàn tất.

### Gợi ý giải quyết

- **(1)** 201/202 và Location là HTTP/semantics; state enum là schema; quota/ETag/expiry là operational drift; email thật là privacy incident risk; SDK retry là correctness/reliability.
- **(2)** Nếu báo cáo tạo bất đồng bộ, 202 + operation status có ý nghĩa hơn; vẫn phải xác nhận contract đã phát hành, migration và consumer impact trước khi chọn.
- **(3)** Client có thể tải file chưa tồn tại, parse sai body hoặc ghi nhận hoàn thành giả. Cần version/capability/adapter, không chỉ sửa YAML.
- **(4)** API/gateway nên cố chuẩn hóa lỗi do mình kiểm soát; khi một intermediary/load balancer hỏng, body có thể không theo schema và client cần fallback an toàn theo HTTP status.
- **(5)** Quản lý spec revision duy nhất, sinh docs/SDK/mock cùng nguồn, provider tests với implementation, e2e qua gateway, post-deploy sampling.
- **(6)** Kiểm `202`, media type, Location, operationId, trạng thái, authorization và không tạo duplicate jobs.
- **(7)** Dùng key ổn định, polling có backoff, unknown enum fallback an toàn, kiểm lost-response recovery.
- **(8)** Chạy synthetic canary từng region, kiểm response headers/status và đối chiếu revision đã phát hành.
- **(9)** Thay mọi credential và thông tin cá nhân bằng synthetic fixtures; audit artifact docs/SDK/test logs.
- **(10)** Cần đánh giá breaking change và migration guide cho client 201; có thể duy trì version cũ hoặc opt-in contract mới.
- **(11)** Test cross-tenant, invalid token, insufficient scope, 429, 503, timeout after commit, status expired, cache permission, unknown fields, webhook dedup và CDN config.
- **(12)** Mỗi hạng mục có owner, gate, pass/fail criteria và incident escalation.

**Bài tập mở rộng:** Tạo một ma trận ba chiều **endpoint × behavior × môi trường** cho production A/B, staging và sandbox. Mỗi ô ghi expected status/body/header và kết quả test thực tế; dùng màu/nhãn để phát hiện drift. Tạo một “contract diff report” khi thêm enum value hoặc đổi `Idempotency-Key` policy, giải thích tại sao cần review nghiệp vụ ngay cả khi schema diff tool báo additive.

## 32. Ma trận kiểm thử tổng hợp cho tài liệu và runtime

Một bộ test cần có **trọng tâm bao phủ**, không chỉ nhiều case trùng nhau.

| # | Điều được công bố | Cách xác minh | Kỳ vọng |
|---|---|---|---|
| 1 | Path/method đúng | Gửi request qua public route | Không bị route nhầm hoặc 404 bất ngờ |
| 2 | 202 async khi tạo export | Provider test với fixture | Status/body/Location khớp |
| 3 | 201 chỉ dùng khi resource đã tạo đúng contract | Scenario khác nếu có | Không mô tả 201 cho job chưa hoàn thành |
| 4 | Request required fields | Thiếu `format` | Lỗi có cấu trúc, không tạo operation |
| 5 | Unknown fields | Thêm `unexpectedField` | Policy reject/ignore công bố |
| 6 | Response schema | Validate body runtime | Kiểu/required/null đúng |
| 7 | Unknown enum | Producer trả value mới có kiểm soát | Client fallback hoặc version đúng |
| 8 | Authentication | Không gửi/bearer token sai | 401/challenge đúng |
| 9 | Object-level auth | Tenant B đọc operation A | Không lộ dữ liệu |
| 10 | Field-level auth | Yêu cầu field riêng | Không trả vượt quyền |
| 11 | ETag/304 | Conditional GET | Auth trước 304, variant đúng |
| 12 | Cache-Control | Qua CDN và browser | Không shared-cache PII |
| 13 | Pagination | Filter/sort/cursor nhiều trang | Dữ liệu đúng scope và order |
| 14 | Default/max `limit` | Không gửi và gửi quá max | Hành vi đúng tài liệu |
| 15 | 429/Retry-After | Vượt quota có kiểm soát | Đúng status/header và phạm vi quota |
| 16 | 503/gateway errors | Giả lập upstream unavailable | Client xử lý body bất định an toàn |
| 17 | Idempotent POST retry | Lost response after commit | Chỉ một operation/intent |
| 18 | Idempotency mismatch | Cùng key, payload khác | Lỗi, không tác động thứ hai |
| 19 | Async operation states | Poll đến terminal | Transition đúng policy |
| 20 | Cancel behavior | Race cancel/complete | Không xác nhận CANCELLED sai |
| 21 | Expiry | Fake clock qua status/result TTL | 404/410/metadata đúng |
| 22 | Webhook dedup | Gửi event lặp | Không chạy side effect trùng |
| 23 | Webhook auth | Chữ ký sai | Không dispatch |
| 24 | Docs examples | Validate fixture theo spec | Không sai schema, không chứa PII |
| 25 | Generated SDK | Test consumer V1/V2 | Không parse lỗi hoặc workflow sai |
| 26 | Mock vs provider | Cùng scenario test | Không có khác biệt chưa công bố |
| 27 | Region rollout | Test ở từng region | Contract/version được phục vụ đúng |
| 28 | Gateway header transformations | So origin vs edge | Các header bắt buộc không bị mất |
| 29 | Schema diff | So approved spec vs proposal | Breaking changes được review |
| 30 | Runtime drift signal | Synthetic/sampled metadata | Cảnh báo sai lệch mà không lưu PII |
| 31 | Rollback | Chạy với dữ liệu đã tạo ở version mới | Không mất dữ liệu/side effect ngoài ý định |
| 32 | Documentation publication | Build docs từ release revision | Không phục vụ spec cũ nhầm release mới |

### 32.1. Những bài test không nên chỉ dựa vào HTTP code

`POST /report-exports` trả 202 nhưng thực tế tạo hai operations do retry → **contract failure** dù status hợp lệ.

`GET /orders/{id}` trả 200 với đủ field, nhưng là dữ liệu của tenant khác → **security contract failure** dù JSON hợp schema.

`GET /orders?limit=20` trả array 20 items nhưng lọc quyền sau phân trang → có thể **lọt dữ liệu hoặc thiếu trang**, dù response schema pass.

`POST /cancel` trả 202 rồi báo `CANCELLED` trong khi payment đã charge → **semantic drift**.

## 33. Checklist giữ tài liệu đúng qua vòng đời API

- [ ] Có một bản contract được phê duyệt cho mỗi release/version công bố.
- [ ] Tài liệu, OpenAPI, examples, SDK và mock gắn cùng spec revision.
- [ ] Có owner cho semantics nghiệp vụ, implementation, gateway, security, docs và release.
- [ ] Mỗi endpoint có method/path, auth, parameters, body, status, headers và errors.
- [ ] Request/response schema phân biệt required/optional/null/default/unknown.
- [ ] JSON Schema/OpenAPI validators được cấu hình phù hợp phiên bản công bố.
- [ ] Status 200/201/202/204/304/4xx/5xx được mô tả đúng ngữ nghĩa.
- [ ] `Location`, `ETag`, `Cache-Control`, `Retry-After` và media type được test.
- [ ] Error codes và Problem Details extensions có ví dụ không chứa dữ liệu thật.
- [ ] Phân quyền tenant/object/field được kiểm riêng ngoài schema validation.
- [ ] Pagination/filter/sort/cursor có semantics và tests dưới dữ liệu thay đổi.
- [ ] Idempotency/retry/timeout/lost-response được công bố và có kịch bản test.
- [ ] Async operation, webhook, cancellation và retention có state machine/contract rõ.
- [ ] Cache/CDN/gateway behavior được kiểm ở public boundary.
- [ ] Lint, `$ref` resolution, schema validation và examples checks chạy trong CI.
- [ ] Provider tests so response implementation thật với approved spec.
- [ ] Consumer-driven contracts bảo vệ những consumer đang được hỗ trợ.
- [ ] Negative/boundary/security tests kiểm cả side effects.
- [ ] Contract diff xác định breaking changes cần review và migration.
- [ ] Release notes, deprecation và version policy được cập nhật cùng deployment.
- [ ] Sandbox/mock mô phỏng các nhánh lỗi quan trọng, không chỉ happy path.
- [ ] Staging/production/regions có mapping version và smoke checks phù hợp.
- [ ] Telemetry phát hiện unexpected status/schema/header không log secret/PII.
- [ ] Có quy trình triage và quyết định **sửa code hay sửa docs** khi phát hiện drift.
- [ ] Không tự đồng nhất runtime hiện tại với hành vi đúng đã được phê duyệt.
- [ ] Mỗi thay đổi có rollback strategy cho cả code, dữ liệu và consumer behavior.
- [ ] Docs/portal không để user chạy nhầm request có side effect thật.
- [ ] CI pass và readback thành công không bị hiểu là bảo đảm học thuật hay vận hành hoàn hảo; vẫn cần QA chuyên môn và xác minh thực tế.

## 34. Ghi nhớ

**Tài liệu API là một phần của hợp đồng giao tiếp**, không phải bản mô tả phụ có thể chậm vài phiên bản. Nếu OpenAPI hứa `201 Created` mà runtime trả `202 Accepted`, hoặc nếu spec hứa `no-store` nhưng CDN trả data người dùng từ shared cache, đó là những sai lệch có thể làm hỏng tích hợp và an toàn dữ liệu.

**Đồng bộ hợp đồng cần ba nguồn bằng chứng bổ sung cho nhau:** (1) bản đặc tả và tài liệu đã được review, (2) tests chạy với **implementation thực** — bao gồm provider, consumer, integration và kịch bản nghiệp vụ — và (3) kiểm chứng sau triển khai tại ranh giới mà caller thực sự sử dụng. Kiểm tra cú pháp OpenAPI hoặc code generation thành công **không đủ** để khẳng định behavior đúng.

**Kiểm soát drift là một quy trình liên tục.** Đặt owner cho mỗi contract, liên kết spec revision với docs/examples/SDK, phát hiện breaking diff trong CI, xác nhận authz/HTTP semantics, kiểm gateway/region sau deploy, quan sát những mismatch cần thiết mà không ghi raw PII/token, và có đường sửa code/config hoặc cập nhật contract có phê duyệt. Với thay đổi có tác động nghiệp vụ, không sửa tài liệu để hợp thức hóa lỗi hiện hữu khi chưa đánh giá consumer và rủi ro.

**Trong module `INTEGRATION_API_FUNDAMENTALS`**, thực hành này kết nối mọi kiến thức về HTTP, dữ liệu, bảo mật, phiên bản, độ tin cậy và hiệu năng thành một mục tiêu chung: **consumer có thể tin rằng điều API công bố chính là điều nó thực hiện trong phạm vi hợp đồng đã được chọn**.

**Tài liệu tham khảo:**

- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html) — biểu diễn API operations, request/response bodies, headers, schema, security và examples.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12) — object validation, required, null, keywords, format và schema composition.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP methods, response semantics, status codes, conditional requests và representation metadata.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — Cache-Control, validators, shared/private cache và reuse.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — lỗi có cấu trúc và extension members.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — `429 Too Many Requests` và những mã liên quan.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902) và [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396) — ngữ nghĩa cập nhật từng phần.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — rủi ro phân quyền và sử dụng tài nguyên khi thực thi API.
