# Mock server, SDK sinh tự động và giới hạn của các công cụ theo đặc tả

## 1. SDK chạy được với mock không đồng nghĩa tích hợp thật đã an toàn

Một nhóm đang xây API quản lý đơn hàng cho đối tác. Nhóm API viết tài liệu OpenAPI, sinh mock server và tạo SDK TypeScript từ cùng bản đặc tả. Trong buổi demo, client gửi:

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: partner-order-001

{
  "externalOrderId": "WEB-001",
  "items": [{"sku": "SKU-12", "quantity": 2}]
}
```

Mock trả ngay:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ORD-100

{
  "id": "ORD-100",
  "externalOrderId": "WEB-001",
  "status": "created"
}
```

SDK parse được response, không báo lỗi kiểu, và màn hình hiển thị “Tạo đơn thành công”. Thế nhưng trên server thật, hai yêu cầu song song cùng `externalOrderId` có thể tạo trùng, kho có thể hết hàng sau khi client đọc catalog, token có thể không có quyền trong tenant đó, hoặc response đã commit nhưng bị mất khiến client retry và tạo đơn thứ hai.

**Mock đã chứng minh điều gì?** Với cách cấu hình phù hợp, mock chứng minh client biết **gọi đúng URI/method, gửi fields đúng hình dạng và đọc một response được mô phỏng theo contract**. Nó **không tự chứng minh** transaction, authorization, concurrency, idempotency, hiệu năng, consistency và hoạt động của hạ tầng sản xuất.

Trong chương **Đặc tả và tài liệu phục vụ tích hợp** thuộc module `INTEGRATION_API_FUNDAMENTALS`, bài này trình bày cách khai thác **mock server**, **SDK sinh tự động** và **đặc tả API** để phát triển song song, nhưng vẫn giữ tư duy API là **hợp đồng giao tiếp giữa các hệ thống**. Các lựa chọn phải được cân nhắc theo nhu cầu tích hợp, độ tin cậy, bảo mật, hiệu năng và khả năng tương thích.

**Luận điểm chính:** **Đặc tả giúp thống nhất điều các bên kỳ vọng; công cụ giúp tăng tốc và kiểm tra một phần hợp đồng; hành vi thật phải được kiểm chứng trên implementation và các đường lỗi thực.**

## 2. Bản đồ vai trò: specification, documentation, mock, SDK và implementation

| Thành phần | Trả lời câu hỏi | Giá trị chính | Giới hạn |
| --- | --- | --- | --- |
| **API specification** | Có endpoints, parameters, schemas, security schemes, statuses nào? | Hợp đồng máy đọc được, đầu vào cho review/tooling. | Không tự chạy domain logic. |
| **Human documentation** | Khi nào gọi, ví dụ gì, retry/permissions/consistency thế nào? | Truyền đạt ý nghĩa và quy trình. | Có thể lệch thực tế nếu không kiểm chứng. |
| **Mock server** | Nếu gửi request như vậy, một response giả định sẽ ra sao? | Frontend/consumer phát triển song song, demo, thử negative cases. | Có thể tĩnh, không có state/race/backend. |
| **Generated SDK** | Làm sao gọi HTTP và ánh xạ types/models theo spec? | Giảm code lặp, tăng discoverability/type safety. | Không hiểu business intent; có thể cần sửa cấu hình và wrapper. |
| **Server stub/scaffold** | Làm sao tạo router/interfaces cho provider triển khai? | Khởi tạo server nhanh, ràng buộc signatures. | Chưa có domain service, policies và persistence. |
| **Conformance/contract tests** | Implementation thật có tuân những cam kết được kiểm tra không? | Phát hiện drift giữa spec, SDK và server. | Chỉ bao phủ trường hợp được kiểm thử; không chứng minh toàn bộ hệ thống. |
| **Production API** | Dưới lỗi mạng và tải thật, cam kết có được duy trì? | Hành vi có thẩm quyền với dữ liệu thật. | Cần quan sát, bảo trì, versioning và test liên tục. |

Một workflow phổ biến:

```mermaid
flowchart LR
    R["Nhu cầu tích hợp"] --> S["Đặc tả + mô tả ngữ nghĩa"]
    S --> M["Mock server"]
    S --> K["Sinh SDK/client"]
    S --> P["Server implementation"]
    M --> C["Consumer development"]
    K --> C
    P --> V["Contract/integration tests"]
    C --> V
    V --> O["Triển khai & quan sát"]
    O --> S
```

Không phải lúc nào cũng đi theo đúng thứ tự này. Đội code-first có thể xây server trước, rồi trích xuất spec; đội contract-first chốt spec sớm. **Điều quan trọng là có một quy trình phát hiện và xử lý drift**, không tranh luận rằng tên gọi “spec-first” tự làm ra chất lượng.

## 3. OpenAPI mô tả được gì và không mô tả được gì?

OpenAPI 3.1 có thể mô tả đường dẫn, HTTP methods, parameters, request body, response statuses, media types, security scheme requirements, schemas dựa trên JSON Schema và examples.

Ví dụ các câu hỏi có thể được mô tả rõ:

- `POST /v1/orders` nhận `application/json` có `externalOrderId` và `items`.
- `GET /v1/orders/{orderId}` nhận path parameter `orderId`.
- `201` có body `Order` và `Location`; `409` có body `application/problem+json`.
- `quantity` là integer dương; `status` thuộc tập giá trị công bố.
- Operation cần bearer security scheme theo tài liệu.

Những điều **không tự được thực thi chỉ nhờ OpenAPI**:

- Có thật sự xác minh chữ ký/access-token, audience và scope không?
- Caller có được quyền trên **đơn hàng cụ thể** và tenant của nó không?
- Hai requests đồng thời có tạo cùng business key hoặc vượt tồn kho không?
- Idempotency key có được lưu atomically và replay đúng sau mất response không?
- `409 INSUFFICIENT_STOCK` được trả trong điều kiện nghiệp vụ nào?
- Collection sort theo gì khi query liên tục thay đổi? Cursor gắn với filter/tenant ra sao?
- Service có p99 latency và rate limits đúng yêu cầu không?
- Webhook có chữ ký đúng và được xử lý idempotently không?
- Nếu gateway trả HTML/`502` thay vì Problem Details thì SDK xử lý thế nào?

**OpenAPI `description` và extension fields có thể ghi những quy tắc trên bằng lời**, nhưng không có nghĩa mọi generator/mock/test tool sẽ hiểu hoặc thực thi chúng. Đây là ranh giới giữa **mô tả hợp đồng** và **bảo đảm hành vi ở runtime**.

### 3.1. “Đúng schema” mới là điều kiện cần

Một response:

```json
{"id":"ORD-100","status":"created"}
```

có thể đúng schema `Order`, nhưng sai nghiệp vụ nếu order đó không thực sự được commit, không thuộc caller có quyền, hoặc đã bị cancelled trước khi response được gửi. Vì vậy, contract test phải bao gồm **preconditions, state transitions, side effects và negative paths** khi có thể, chứ không chỉ validate body.

### 3.2. Ba nguồn nội dung dễ bị lệch

```text
OpenAPI nói: POST orders có thể trả 409 + code DUPLICATE_ORDER
Document web nói: Duplicate tự trả order cũ với 200
Server thật:       Database unique violation thành 500
```

Consumer không biết phải tin nguồn nào. Một quy trình tốt định nghĩa **thứ gì là source of truth**, build docs/SDK/mock từ bản có version, và dùng tests kiểm tra behavior thật. Khi thực tế khác spec, sửa đúng nguồn rồi kiểm lại, không chỉnh tài liệu để hợp thức hóa một bug không được cho phép.

## 4. Ba cách tạo mock server và phạm vi tin cậy

| Loại | Cách hoạt động | Hợp cho | Rủi ro |
| --- | --- | --- | --- |
| **Example-based static mock** | Chọn response đã khai báo trong spec/fixtures. | Demo, frontend dựng UI, xem shape/status. | Luôn trả cùng order/status, không có state và concurrency. |
| **Schema-driven dynamic mock** | Sinh values thỏa types/constraints; có thể chọn ví dụ. | Kiểm deserializer với input đa dạng, phát triển sớm. | Dữ liệu ngẫu nhiên có thể vô lý về quan hệ nghiệp vụ; response vẫn chỉ “đúng shape”. |
| **Stateful / scenario mock** | Có lưu trạng thái hoặc kịch bản transition riêng. | Workflow create→get→cancel, retry/invalid state, consumer test. | Trở thành implementation thứ hai dễ lệch server thật; chưa chứng minh production. |

Ngoài ra còn **service virtualization/proxy record-replay**, ghi/diễn lại các interactions với hệ thống thật. Phương pháp này hữu ích cho môi trường thiếu upstream, nhưng phải loại bỏ secrets/PII, biết dữ liệu đã stale, quản lý quyền ghi/đọc recordings và tránh giả định các lỗi mới đều có trong bản ghi.

### 4.1. Mock fidelity có nhiều chiều

Một mock có thể có:

- **Shape fidelity:** đúng URI, fields, media types và status.
- **Behavior fidelity:** hiểu state transitions, validation và business errors.
- **Temporal fidelity:** mô phỏng timeout, delay, retry, eventual consistency.
- **Security fidelity:** mô phỏng deny/allow theo identity và tenant.
- **Operational fidelity:** rate limits, quotas, paging, load shedding, backend failures.

Không phải mock nào cũng cần mô phỏng đủ năm chiều. Nhưng tài liệu/test report phải nói **chiều nào đang được kiểm tra**, tránh ghi “integration passed” khi thực ra mới test response examples.

## 5. Ví dụ OpenAPI 3.1 làm nguồn cho mock và SDK

Đây là một đặc tả **rút gọn, có cấu trúc** cho Orders API; các URI/IDs và domain rules đều là ví dụ. Ta dùng cùng file này để giải thích giới hạn của mock và code generation.

```yaml
openapi: 3.1.0
info:
  title: Partner Orders API
  version: 1.0.0
  description: >
    API minh họa để tạo, đọc và liệt kê đơn hàng.
    Một số quy tắc idempotency, authorization và consistency
    được mô tả bằng văn bản nhưng phải thực thi tại runtime.
servers:
  - url: https://api.shop.example/v1
security:
  - bearerAuth: []
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
      description: >
        Bearer credentials cho resource server. bearerFormat là
        gợi ý tài liệu, không tự xác minh chữ ký hoặc JWT claims.
  schemas:
    OrderLine:
      type: object
      additionalProperties: false
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
        quantity:
          type: integer
          minimum: 1
    CreateOrder:
      type: object
      additionalProperties: false
      required: [externalOrderId, items]
      properties:
        externalOrderId:
          type: string
          minLength: 1
          maxLength: 120
        items:
          type: array
          minItems: 1
          items:
            $ref: "#/components/schemas/OrderLine"
    Order:
      type: object
      required: [id, externalOrderId, status, createdAt]
      properties:
        id:
          type: string
        externalOrderId:
          type: string
        status:
          type: string
          enum: [created, confirmed, cancelled]
        createdAt:
          type: string
          format: date-time
    OrderPage:
      type: object
      required: [items, pageInfo]
      properties:
        items:
          type: array
          items:
            $ref: "#/components/schemas/Order"
        pageInfo:
          type: object
          required: [hasNextPage, nextCursor]
          properties:
            hasNextPage:
              type: boolean
            nextCursor:
              type: [string, "null"]
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
          description: Extension ứng dụng, không phải member bắt buộc RFC 9457.
paths:
  /orders:
    post:
      operationId: createOrder
      summary: Tạo một đơn hàng
      description: >
        externalOrderId là unique theo tenant. Cùng Idempotency-Key,
        cùng logical request trong TTL của hợp đồng không tạo đơn thứ hai.
        201 chỉ khi order resource đã được tạo.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
          description: Key cho một logical operation trong phạm vi tenant.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrder"
            examples:
              simple:
                summary: Tạo đơn hàng một mặt hàng
                value:
                  externalOrderId: WEB-001
                  items:
                    - sku: SKU-12
                      quantity: 2
      responses:
        "201":
          description: Đơn hàng được tạo
          headers:
            Location:
              description: URI của order resource mới tạo
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
              examples:
                created:
                  value:
                    id: ORD-100
                    externalOrderId: WEB-001
                    status: created
                    createdAt: "2026-11-27T09:00:00Z"
        "400":
          description: Request malformed
        "401":
          description: Credential không hợp lệ hoặc thiếu
        "403":
          description: Caller không được phép tạo order
        "409":
          description: Business key hoặc idempotency conflict
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
              examples:
                duplicateReference:
                  value:
                    type: https://api.shop.example/problems/order-duplicate
                    title: External reference đã được sử dụng
                    status: 409
                    code: EXTERNAL_ORDER_DUPLICATE
        "422":
          description: Nội dung hợp lệ về syntax nhưng sai semantic
        "429":
          description: Vượt quota gọi API
  /orders/{orderId}:
    get:
      operationId: getOrder
      summary: Tra cứu một đơn hàng
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order trong phạm vi caller được phép đọc
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "404":
          description: Không tồn tại hoặc không được tiết lộ
  /orders/search:
    get:
      operationId: searchOrders
      summary: Liệt kê orders theo cursor
      description: >
        Default sort minh họa: createdAt DESC, id DESC.
        Cursor opaque, ràng buộc tenant/filter/sort, không hứa
        snapshot bất biến khi dữ liệu liên tục thay đổi.
      parameters:
        - name: limit
          in: query
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          schema:
            type: string
      responses:
        "200":
          description: Trang kết quả (kể cả items rỗng)
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderPage"
        "400":
          description: Invalid cursor hoặc query
```

### 5.1. Điều spec đang làm tốt

Spec trên cho generator biết:

1. Có các operations `createOrder`, `getOrder`, `searchOrders`.
2. `Idempotency-Key` bắt buộc cho tạo đơn (ở mức contract khai báo).
3. Request field `quantity` là integer dương.
4. Mã thành công/tình huống lỗi có hình dạng dự kiến.
5. `OrderPage.pageInfo.nextCursor` chấp nhận string hoặc `null` trong JSON Schema của OpenAPI 3.1.
6. Có ví dụ `201` và `409` để mock server hoặc docs dùng.

### 5.2. Điều spec không thể tự quyết định

OpenAPI không biết `SKU-12` có tồn kho không, `WEB-001` đã tồn tại trong tenant hay chưa, `JWT` có đúng signature/audience/scope không, hay với 10 calls đồng thời có một order trùng bị commit không. `description` tuyên bố business rule nhưng cần storage constraints và logic xác minh riêng.

### 5.3. Những chỗ cố ý chưa đầy đủ

Ví dụ rút gọn chưa mô tả đầy đủ tất cả 5xx, Error Problem schemas cho mọi status, caching/pagination TTL, scope-based authorization và error recovery policy. **Không coi ví dụ là production-ready API**. Mục đích là nhận diện phần công cụ có thể sinh và phần bắt buộc con người thiết kế/thử nghiệm.

## 6. Static mock sử dụng response examples như thế nào?

Với một công cụ mock dựa trên OpenAPI, ta có thể gửi:

```http
POST /v1/orders HTTP/1.1
Host: localhost:4010
Content-Type: application/json
Idempotency-Key: example-K

{"externalOrderId":"WEB-001","items":[{"sku":"SKU-12","quantity":2}]}
```

và nhận một response `201` theo example đã khai báo. Đây là tình huống **minh họa luồng phát triển local**, không phải cam kết mọi mock framework đều chọn response theo cách giống nhau. Một số cho phép yêu cầu status cụ thể qua configuration/header riêng; một số chỉ trả response default.

### 6.1. Mock có thể không đọc body

Một static mock đơn giản có thể vẫn trả `201` cho:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"externalOrderId":"","items":[]}
```

mặc dù payload không thỏa schema. Đừng giả định công cụ đang **validate request** chỉ vì nó đã được cấp OpenAPI file; cần bật validation mode và test cả trường hợp sai. Kể cả khi validate được schema, điều kiện “external reference phải unique” vẫn nằm ngoài khả năng thuần schema.

### 6.2. Một example thường là “happy path”

Nếu spec chỉ có `201` example, consumer có thể hoàn tất UI tạo đơn nhưng chưa hề xử lý `401`, `409`, `429` hay `503`. Cần **nhiều examples/scenarios**, và khuyến khích test cố tình lỗi:

| Scenario | Response mong đợi | Consumer phải chứng minh |
| --- | --- | --- |
| Valid order | `201` + `Location`/`Order` | Lưu order ID và trạng thái. |
| Missing/invalid token | `401` + error | Không leak bearer token; auth recovery đúng. |
| Tenant không có quyền | `403` hoặc `404` theo policy | Không đọc lén tài nguyên. |
| Duplicate external ref | `409 EXTERNAL_ORDER_DUPLICATE` | Không tạo đơn thứ hai hoặc retry mù. |
| Malformed JSON | `400` | Hiển thị input error. |
| Quantity/semantic invalid | `422` theo contract | Sửa request, không thử lại nguyên payload. |
| Rate quota | `429` + optional `Retry-After` | Backoff và retry budget. |
| Gateway failure | `502/503/504` hoặc timeout | Không giả định luôn có Problem JSON; đối soát operation. |

### 6.3. Không nhầm expected mock result với tính đúng của provider

Nếu mock luôn trả `201`, không suy rằng API thật sẽ luôn thành công. Nếu mock trả `409` theo fixture, không suy rằng transaction thật bảo vệ uniqueness đúng khi nhiều requests cạnh tranh. Mock là **bộ ví dụ/hệ thay thế**; chỉ server thật có domain authority.

## 7. Stateful mock: mô phỏng quy trình mà không tạo ảo tưởng độ tin cậy

Một kịch bản hữu ích:

```text
Trạng thái mock ban đầu: không có ORD-100

POST /orders (WEB-001)  → 201 + ORD-100, status=created
GET  /orders/ORD-100   → 200 + created
POST /orders (WEB-001) → 409 + EXTERNAL_ORDER_DUPLICATE
POST /orders/ORD-100/cancellations → 200/202 theo contract
GET  /orders/ORD-100   → 200 + cancelled
```

Muốn làm vậy, mock cần logic state, identity/scope và transition. Điều này tốt cho end-to-end UI tests, nhưng càng nhiều business rules trong mock thì càng có nguy cơ **maintain hai implementations khác nhau**.

### 7.1. Nên mô phỏng gì?

- **Những trạng thái consumer phải xử lý:** created, confirmed, cancelled, failed.
- **Luồng giao tiếp:** create, read, update, list, pagination, error paths.
- **Timing:** độ trễ và kết quả không đến ngay trong async tasks.
- **Response variability:** missing optional fields, null, unknown enum và HTTP errors.
- **Failure modes:** timeout trước/ sau khi mock lưu operation, duplicate deliveries, malformed gateway body.

Không nhất thiết mô phỏng thuật toán phân bổ tồn kho thật trong mock frontend. Khi mô hình domain phức tạp, nên có **test environment tích hợp thật** thay vì gán cho mock nhiệm vụ chứng minh correctness.

### 7.2. Replay không luôn idempotent

Nếu mock lưu record trong memory và restart, state bị mất; cùng POST với key cũ có thể tạo order mới. Nếu test không bật persistence, một “idempotency test” có thể chỉ có ý nghĩa trong cùng một process. Với transaction/restart/lease tests, cần môi trường lưu trữ thật hoặc đủ tương đương.

## 8. Mô phỏng lỗi theo tầng: schema error, HTTP error và network failure

Một API consumer cần phân biệt:

```text
1. Request validation error → có response HTTP 400/422.
2. Domain conflict           → có response HTTP 409 + code.
3. Authentication failure    → có response HTTP 401/403.
4. Overload/rate limiting    → có response HTTP 429/503.
5. Gateway error             → có response 502/503/504, body có thể HTML.
6. Network timeout/drop      → không nhất thiết nhận được response HTTP.
7. Partial/truncated body    → có thể nhận headers rồi mất kết nối giữa body.
8. Successful commit, lost response → client không biết đã thành công.
```

**Không thể thay tình huống “không có HTTP response” bằng một mock `HTTP 500`** rồi gọi là đã test timeout đúng. Client handling cần thử network drop, abort, DNS/TLS/connect timeout theo môi trường cho phép, và phải xem một POST có thể đã commit trước khi response mất.

### 8.1. Gắn mô phỏng với mục tiêu kiểm thử

| Mục tiêu | Cơ chế thích hợp |
| --- | --- |
| Xem UI validation | Static mock với `400/422`. |
| SDK phân biệt lỗi | Fixture/generator trả nhiều statuses/media types. |
| Retry `429` | Mock hỗ trợ `Retry-After` và xác nhận số attempts/backoff. |
| Client timeout | Proxy/fault injection cắt kết nối hoặc trì hoãn vượt deadline. |
| Server crash sau commit | Integration environment + storage + kill/fault injection. |
| Race duplicate order | Concurrency test trên DB/service thật. |
| Webhook redelivery | Event sender test phát lại cùng event ID. |

Mock tốt khi làm rõ **giới hạn của giả lập**, không khi nó che đi những phần chưa được kiểm chứng.

## 9. Mock authentication khác bảo mật thật

Khai báo:

```yaml
security:
  - bearerAuth: []
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
```

không làm server tự xác minh token, issuer, audience, expiry, signature, key rotation hoặc principal. Một mock thường chỉ kiểm có header `Authorization`, có khi không kiểm gì.

### 9.1. Những bài test phải có ở môi trường có enforcement

1. Không token → `401` theo contract.
2. Token hết hạn/sai audience/issuer → từ chối.
3. Token đúng nhưng thiếu scope/action → `403` hoặc policy tương ứng.
4. Caller tenant A dùng order ID tenant B → không đọc/ghi được.
5. User không được xem details về order khác → errors không làm lộ existence/state.
6. Resource URL hoặc signed download URL không vượt qua quyền đã thu hồi.
7. Gateway và application cùng kiểm claims phù hợp; không tin `tenantId` tự khai từ request.

### 9.2. Mock public là một bề mặt phơi lộ

Không đưa production secrets, live access tokens, khách hàng thật hay đầy đủ response PII vào examples/fixtures public. Nếu mock server được host trên Internet, cần auth/rate limits riêng, log redaction, giới hạn dữ liệu và kiểm quyền. Một mock chứa trích xuất dữ liệu production đã được “thay tên” qua loa vẫn có thể lộ thông tin nhạy cảm.

## 10. Giới hạn của mock về idempotency và đồng thời

Một response `201` chính xác theo schema **không chứng minh** at-most-one business effect:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Order API
    participant D as Storage
    C->>A: POST /orders + key K
    A->>D: Commit order ORD-100
    D-->>A: Committed
    A--xC: 201 response lost
    C->>A: Retry POST /orders + same key K
    A->>D: Find recorded operation K
    D-->>A: Existing ORD-100
    A-->>C: Replay/result per contract
```

Một mock tĩnh có thể trả cùng `ORD-100` cả hai lần **mà không hề xử lý persistence**. Điều đó không chứng minh service thật có idempotency record, key scope, fingerprint, TTL, concurrent insert protection hoặc crash recovery.

### 10.1. Một bài kiểm tra thật

Chạy nhiều requests đồng thời:

```text
POST K, body A   đồng thời x 10
→ đúng một logical order/business effect
→ các phản hồi replay/in-progress theo contract
→ DB constraint và outbox không tạo 10 đơn hoặc 10 events khác nghĩa

POST K, body B (khác fingerprint) 
→ conflict theo contract, không chấp nhận như replay A

POST K sau response lost
→ tra lại operation/result cũ, không tạo thứ hai trong TTL
```

Một provider có thể chọn HTTP status replay khác theo contract, nhưng invariants cần đúng. Không dựa vào mock response body giống nhau để kết luận “idempotency passed”.

### 10.2. Hai operation khác key vẫn cần business constraints

Nếu `K1` và `K2` cùng tạo `externalOrderId=WEB-001`, idempotency **theo key** không tự chặn duplication business key. Cần unique constraint `(tenantId, externalOrderId)` hoặc cơ chế tương đương và map conflict đúng. Mock “trả 409 trên request thứ hai” có thể tập client behavior; production cần bảo vệ race.

## 11. Mock pagination: hình dạng trang chưa chứng minh duyệt dữ liệu đúng

Một static mock có thể dùng:

```json
{
  "items": [
    {
      "id": "ORD-100",
      "externalOrderId": "WEB-001",
      "status": "created",
      "createdAt": "2026-11-27T09:00:00Z"
    }
  ],
  "pageInfo": {
    "hasNextPage": true,
    "nextCursor": "mock-next"
  }
}
```

Nếu `GET ...?cursor=mock-next` vẫn trả cùng body, consumer có thể lặp vô hạn. Trong mock, cần **tối thiểu hai pages và một trang cuối**, cố tình cho nhiều records có timestamp trùng nhau, một trang ít hơn limit nhưng vẫn còn next page, và kiểm client không dựa vào `items.length < limit` để dừng.

### 11.1. Những semantics không tự đến từ schema

- Thứ tự mặc định và tie-breaker có bảo đảm không?
- Cursor có opaque, ràng buộc tenant/filter/sort không?
- Cursor expired được biểu diễn bằng mã gì?
- Collection là live hay snapshot? Khi có insert/delete giữa pages thì sao?
- Có exact `total`, estimated total hay không có?
- Client có trách nhiệm dedup/reconciliation không?
- Page size nào được cho phép và có bị clamp không?

Một `OrderPage` JSON Schema chỉ mô tả `items[]` và `pageInfo`, **không chứng minh data completeness hoặc ordering correctness**. Đối với đồng bộ hệ thống quan trọng, cần integration tests trên dữ liệu đang biến động và có checkpoint/sequence theo business contract.

### 11.2. Test mock với cố định scenarios

```text
Request 1: GET /orders/search?limit=2
Response: items=[A, B], hasNextPage=true, nextCursor=C1

Request 2: GET /orders/search?limit=2&cursor=C1
Response: items=[C], hasNextPage=false, nextCursor=null

Request 3: GET /orders/search?cursor=BAD
Response: 400 INVALID_CURSOR

Request 4: GET /orders/search?limit=2&cursor=C1&sort=other
Response: 400 CURSOR_SCOPE_MISMATCH hoặc policy-defined error
```

Đó là contract scenarios, không phải một token format chuẩn. Cần verify với server thật rằng cursor logic nhất quán trên data set, tenant isolation và các chuyển đổi state.

## 12. Mock async operations và webhooks: các trạng thái không thể suy từ 202

API báo cáo có thể trả:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-42
Content-Type: application/json

{"id":"OP-42","status":"queued"}
```

Mock có thể cho client poll:

```text
GET OP-42 lần 1 → queued
GET OP-42 lần 2 → running
GET OP-42 lần 3 → succeeded + result URI
```

Nhưng server thật có thể retry attempts, ngừng vì quota, bị cancel giữa lúc hoàn thành, gọi downstream timeout, hoặc webhook đến hai lần/sai thứ tự. Không được coi `202` là `succeeded`; không dùng mock “đến lần 3 luôn thành công” làm cơ sở cho SLO hoặc consistency.

### 12.1. Webhook events cần hợp đồng riêng

Webhook không tự được mô tả hoàn chỉnh bởi request/response paths thông thường; OpenAPI 3.1 có cơ chế mô tả `webhooks` nhưng người dùng vẫn phải định nghĩa **event schema, ký payload, event ID, delivery retries, authentication, out-of-order, retention và idempotent receiving**.

Một mock webhook receiver/sender có thể giúp thử serializer, HTTP callback và SDK webhook handler. Nó không chứng minh production secret rotation, network firewall, dead-letter queue hoặc transactional outbox.

### 12.2. Cancellation race

Mock kịch bản hủy nên gồm ít nhất:

- Cancel trước khi worker start → `cancelled`.
- Cancel lúc running → `cancellation_requested`, sau đó `cancelled` hoặc success/failure theo contract.
- Cancel khi đã succeeded → conflict hoặc trả current state theo contract, **không giả hủy thành công**.

Ở production, state transitions phải được bảo vệ bằng transaction/expected version/lease fencing, không chỉ dựa vào một script mock tuần tự.

## 13. SDK sinh tự động giúp gì trong tích hợp API?

SDK (*Software Development Kit*) thường bao gồm models/types, methods gọi endpoints, phần xây URL/query, serialize body, đặt headers, và parse responses. Công cụ **OpenAPI Generator**, **Swagger Codegen** hoặc một số generator được duy trì khác có thể biến OpenAPI document thành client code cho những ngôn ngữ/runtime đã được hỗ trợ.

Một bộ client TypeScript sinh ra có thể cung cấp giao diện tương tự:

```typescript
interface CreateOrderRequest {
  externalOrderId: string;
  items: Array<{ sku: string; quantity: number }>;
}

interface Order {
  id: string;
  externalOrderId: string;
  status: "created" | "confirmed" | "cancelled";
  createdAt: string;
}

interface OrdersApi {
  createOrder(
    body: CreateOrderRequest,
    idempotencyKey: string
  ): Promise<Order>;

  getOrder(orderId: string): Promise<Order>;
}
```

**Đây là interface minh họa**, không phải cấu trúc hàm/method signature được mọi generator tạo giống hệt. Cùng một spec, các generator/language templates có thể đặt tên class, property, options object và HTTP result wrapper khác nhau.

### 13.1. Lợi ích thiết thực

- **Discoverability:** IDE gợi ý operations, parameters, request types.
- **Ít boilerplate:** giảm việc tự nối URI, encode path/query, set media type và parse response.
- **Consistency:** nhiều consumer có cùng nguyên tắc serialize và error handling mặc định.
- **Speed:** frontend/mobile/backend có thể bắt đầu từ spec trước khi provider hoàn tất.
- **Versioning:** có thể phát hành SDK theo một phiên bản OpenAPI được chốt.
- **Contract drift signal:** thay đổi schema làm code generation/typecheck lộ sai khác, tùy generator.

Lợi ích chỉ thành hiện thực khi generator **hỗ trợ đúng OpenAPI version/features** và generated code được review/test trên runtime đích.

### 13.2. SDK không phải service

SDK là **một cách gọi API**, không thay authentication/authorization của resource server, transaction, retry policies nghiệp vụ, snapshot consistency hay monitoring. Một lỗi phổ biến là “chúng ta có SDK, vậy client chắc chắn gửi đúng mọi thứ”. Thực tế SDK có thể cho caller truyền giá trị ngoài business range khi runtime không validate, hoặc token vẫn hết hạn giữa hai requests.

## 14. Quy trình sinh SDK có thể tái lập và kiểm soát

Một pipeline điển hình:

```mermaid
flowchart TD
    A["OpenAPI source revision"] --> B["Lint + semantic review"]
    B --> C["Bundle/resolve refs"]
    C --> D["Generate SDK (pinned tool/template)"]
    D --> E["Format/lint/typecheck/build"]
    E --> F["Run SDK tests vs mock"]
    F --> G["Run integration tests vs provider"]
    G --> H["Publish versioned SDK"]
    H --> I["Release notes + consumer upgrades"]
```

### 14.1. Minh họa command

Ví dụ lệnh với một cấu hình OpenAPI Generator CLI phù hợp:

```bash
openapi-generator-cli generate \
  -i openapi/orders-api.yaml \
  -g typescript-fetch \
  -o generated/orders-client
```

Lệnh chỉ **minh họa workflow**, không có nghĩa máy hiện tại đã có CLI, template hoặc phiên bản phù hợp. Trong CI, cần **pin version** của generator và image/runtime, template/custom config; không luôn lấy bản “latest” rồi mong output diff chỉ đến từ OpenAPI.

### 14.2. Chốt nguồn sinh SDK

Để có một build có thể tái lập, ghi:

| Thuộc tính | Ví dụ cần lưu |
| --- | --- |
| **OpenAPI revision** | Commit hash/tag của đặc tả đã review. |
| **Generator name/version** | Công cụ và phiên bản chính xác. |
| **Templates/config** | Flags như cách map nullable/enum/date và custom codegen. |
| **Target runtime** | Node/browser/JVM, HTTP client, module format, TypeScript version. |
| **Dependencies** | Lockfile, transitive deps, security scan. |
| **Artifact version** | SDK version tương ứng contract API và change log. |
| **Validation results** | Spec lint, typecheck, unit/integration tests. |

### 14.3. Regenerate có thể ghi đè sửa tay

Nếu developer sửa trực tiếp file generated để vá một URL encoder, lần sinh sau có thể xóa mất. Hãy ưu tiên:

- Sửa spec nếu nguyên nhân là contract.
- Sửa cấu hình/template hoặc report lỗi upstream nếu generator có bug.
- Đặt custom logic vào **handwritten wrapper/middleware** bên ngoài generated directory.
- Dùng post-generation patch có kiểm soát nếu bắt buộc, kèm test/owner, không vá âm thầm.

Generated code là **artifact cần quản trị**, không phải vùng mà ai cũng có thể chỉnh tùy ý rồi quên cập nhật nguồn sinh.

## 15. Mức hỗ trợ OpenAPI/JSON Schema có thể khác theo công cụ

OpenAPI 3.1 liên kết với **JSON Schema Draft 2020-12** thông qua dialect của OAS; nhiều generator/mocking tools có lịch sử hỗ trợ OpenAPI 3.0 hoặc JSON Schema không đồng đều. Cần thử tính năng **được dùng trong spec thực tế**, không chỉ kiểm công cụ “mở được file”.

### 15.1. Type và null trong OpenAPI 3.1

```yaml
properties:
  approvedAt:
    type: [string, "null"]
    format: date-time
  note:
    type: string
required: [approvedAt]
```

Ba trạng thái không giống nhau:

1. Không có key `approvedAt` → sai schema nếu field required.
2. `"approvedAt": null` → hợp lệ với union type trên.
3. `"approvedAt": "2026-11-27T09:00:00Z"` → hợp lệ nếu đúng format.

Nếu SDK sinh thành `approvedAt?: string` (optional string) và **không cho `null`**, đã mất thông tin contract. Nếu generator chuyển mọi field nullable thành optional, nó có thể khiến client gửi thiếu field mà server yêu cầu.

### 15.2. `nullable` của OAS 3.0 không phải cách chuẩn trong 3.1

Trong OpenAPI 3.0 có keyword `nullable: true`. Với OAS 3.1 và JSON Schema union type, dùng `type: [string, "null"]` theo dialect phù hợp. Công cụ upgrade từ 3.0 lên 3.1 có thể diễn giải không chính xác hoặc bỏ qua keyword nếu vẫn theo schema cũ.

### 15.3. `readOnly`/`writeOnly` không phải “đổi tên field”

`readOnly` biểu thị field dùng cho response, `writeOnly` biểu thị field dùng cho request theo semantics schema. Một generator có thể tách request/response model hoặc tái sử dụng type, tùy khả năng. Nếu dùng chung type cho `CreateOrder` và `Order` rồi đánh dấu ID là required/readOnly mà không test, SDK có thể **yêu cầu caller cung cấp server-issued ID** sai.

### 15.4. `additionalProperties` và client forward compatibility

`additionalProperties: false` áp vào schema object đang kiểm và có thể ngăn thêm fields trong validation; một SDK strict có thể loại/drop unknown response fields. Nếu provider muốn tiến hóa theo additive fields mà vẫn tương thích, cần cân nhắc:

- Input object có cần chặn unknown fields vì bảo mật và ý định caller không?
- Output object có cho phép consumer bỏ qua fields mới không?
- Client SDK serializer/deserializer có hoạt động “tolerant reader” không?
- Mỗi loại schema request và response có chính sách khác nhau không?

Không nói “thêm field luôn tương thích” nếu chính generated SDK bị cấu hình reject unknown fields.

## 16. `oneOf`, `anyOf`, `allOf` và polymorphism

Một API có nhiều loại thanh toán:

```yaml
PaymentMethod:
  oneOf:
    - $ref: "#/components/schemas/CardMethod"
    - $ref: "#/components/schemas/BankTransferMethod"
  discriminator:
    propertyName: kind
    mapping:
      card: "#/components/schemas/CardMethod"
      bank_transfer: "#/components/schemas/BankTransferMethod"
```

Để ví dụ có ý nghĩa, các schemas tham chiếu phải định nghĩa `kind` và fields tương ứng một cách nhất quán. `oneOf` đòi hỏi instance khớp **đúng một** schema theo JSON Schema semantics; `anyOf` cần ít nhất một; `allOf` đòi hỏi thỏa **tất cả**. Không được hiểu `allOf` đơn giản là “kế thừa class” ở mọi runtime.

### 16.1. Các kiểu lỗi codegen

- Sinh union type nhưng mất discriminator mapping.
- Coi `oneOf` như interface rất rộng, không validate variant.
- Ép optional fields từ variant này thành required trong variant khác.
- Khi gặp variant mới, deserializer ném lỗi thay vì có fallback được định nghĩa.
- Tạo models bị trùng tên hoặc cycle references do tool limitations.

### 16.2. Cách kiểm thử

Tạo fixtures cho **mỗi variant**, missing discriminator, unknown discriminator, ambiguous schema matching và nested unions. Test SDK serialize→HTTP→deserialize với server thật/validator, không chỉ typecheck. Với payment/identity, đừng để một variant mới tự được xử lý như loại cũ sai semantics.

## 17. Kiểu số, timestamp, binary và mối nguy mất dữ liệu

Thực tế API có dữ liệu không biểu diễn an toàn bằng những types mặc định phổ biến.

| Đặc trưng hợp đồng | Rủi ro codegen/runtime | Hướng xử lý |
| --- | --- | --- |
| `integer` lớn/`int64` | JavaScript `number` không biểu diễn chính xác mọi integer trên 2^53−1. | Chọn string/BigInt-aware mapping và wire contract rõ. |
| Tiền thập phân | Binary floating point có sai số. | Integer minor units hoặc decimal representation/codec chính xác. |
| ISO date-time | Timezone offsets bị bỏ/làm tròn; parser khác nhau. | RFC 3339 với timezone, mapping/tolerance được test. |
| `format: uuid` | Một số generator coi như string, không validate. | Runtime validation nếu cần; không suy UUID là auth. |
| Binary file | Generator buffer toàn body vào memory. | Dùng streaming client hoặc endpoint file API thích hợp. |
| `application/x-ndjson` | SDK mặc định gọi JSON parser cho một JSON document. | Hỗ trợ incremental parser riêng. |
| Map/object keys | Serializer đổi casing hoặc bỏ field null/undefined. | Test exact wire representation và semantics null/absent. |
| Header enum/HTTP-date | Tool map thành string mà không parse hoặc escape đúng. | Tests cho headers/status/codec và client clock skew. |

### 17.1. `format: int64` không phải giải pháp tự động cho JS

OpenAPI có các `format` metadata phổ biến, nhưng không bảo đảm SDK JavaScript dùng `bigint` trên wire hoặc chính xác khi parse JSON number lớn. Nếu client cần giữ chính xác IDs, account numbers hoặc minor units lớn, **hãy chọn representation và serializer có kiểm thử**. Với các ID dạng chuỗi, tuyệt đối không chuyển sang number làm mất leading zeros.

### 17.2. Timestamp không tự quy định nguồn thời gian

Một `format: date-time` cho biết hình thức thời gian, không cho biết là **server commit time**, **client event time** hay **business effective time**. Nếu SDK biến mọi timestamp thành `Date` rồi serialize về UTC, cần đảm bảo điều đó không đổi ý nghĩa wall-time local (ví dụ khung giờ giao hàng).

## 18. Sinh SDK không tự tạo authorization và quản lý secret đúng

Một SDK generator có thể thêm bearer token vào header:

```typescript
const client = new OrdersClient({
  baseUrl: "https://api.shop.example/v1",
  accessToken: "<access-token>"
});
```

Đây **chỉ là ví dụ API cấu hình SDK**, không đại diện mọi generator. SDK biết **gửi credential** nhưng không tự:

- Kiểm issuer, audience, signature và scope tại server.
- Thiết kế OAuth/OIDC flow, PKCE, client credentials hoặc secret rotation đúng ứng dụng.
- Đảm bảo token được lưu an toàn trên web/mobile/server.
- Chặn browser code vô tình nhúng **client secret** hoặc service account key.
- Ngăn token bị forward tới URL bên ngoài qua redirect hoặc link trả về.
- Kiểm object-level authorization và tenant isolation.

### 18.1. Base URL và redirect

Một generated SDK có thể cho caller chọn `baseUrl`. Đừng đưa `Authorization` tới URL lấy trực tiếp từ user hoặc đối tượng response chưa xác minh origin. Nếu API trả `next`/`Location` absolute URI, wrapper cần **validate scheme/origin/allowlist** trước khi gửi credential; một số SDK/network stacks xử lý redirect khác nhau.

### 18.2. Header logging và tracing

Generated HTTP client có thể hỗ trợ debug logs; nếu bật verbose mà log raw `Authorization`, `Cookie`, API keys, request body nhạy cảm hoặc signed URLs, nguy cơ rò credentials rất lớn. Cần redaction, audit policy và sandbox test không dùng dữ liệu thật.

### 18.3. “Security scheme required” không đồng nghĩa mọi consumer có quyền

`security: [{bearerAuth: []}]` ghi rằng operation yêu cầu bearer authentication theo contract, nhưng server vẫn phải kiểm **resource-level permissions**. Với `GET /orders/{orderId}`, một bearer token hợp lệ của tenant B không có quyền đọc order tenant A; mock không có store/tenant có thể không phát hiện.

## 19. Error handling: SDK sinh ra thường không biết sửa nghiệp vụ

Một SDK có thể ném exception khi HTTP non-2xx hoặc trả một result wrapper chứa status/body/headers. Nhưng nó không tự biết:

- `409 EXTERNAL_ORDER_DUPLICATE` có thể yêu cầu **đối soát reference**, không retry như `503`.
- `412 Precondition Failed` cần re-fetch ETag và review state, không ép version mới.
- `422 INVALID_QUANTITY` cần sửa input.
- `429`/`503` cần backoff có giới hạn và `Retry-After` khi có.
- `504`/network timeout khi POST có thể xảy ra **sau commit**.
- `GET /operations/{id}` trả `200 + status:"failed"` nghĩa GET thành công, nhưng business operation thất bại.
- Gateway có thể trả HTML hoặc empty body thay Problem Details mà spec mô tả ở app server.

### 19.1. Error contracts ở hai lớp

```text
HTTP response status: 409
Content-Type: application/problem+json
Problem type/code: EXTERNAL_ORDER_DUPLICATE
  → caller nên tra business key và xử lý conflict

HTTP response status: 503
Content-Type: text/html (gateway)
  → caller không giả định res.json() thành công
  → retry GET an toàn theo budget; POST phải dùng idempotency

Network error: response không đến
  → không biết HTTP status và operation commit outcome
  → đối soát theo key/operation ID thay vì tạo logical operation mới
```

### 19.2. SDK abstraction có thể làm mất headers quan trọng

Nếu generated method chỉ trả `Promise<Order>` và bỏ `Location`, `ETag`, `Retry-After`, `Link` hoặc `X-Request-ID`, consumer mất tín hiệu để điều khiển workflow. Nên kiểm SDK có **raw response/with-http-info** hoặc middleware để đọc status/headers; chọn generator/template phù hợp.

Không phải lúc nào cũng cần expose mọi header công khai; cần giữ **những tín hiệu contract yêu cầu consumer sử dụng**.

## 20. Retry, timeout và idempotency nên ở lớp policy có kiểm chứng

Một anti-pattern thường gặp:

```typescript
// Nguy hiểm: tự động retry tất cả lỗi HTTP trên mọi phương thức.
async function callWithInfiniteRetry(action: () => Promise<unknown>) {
  for (;;) {
    try {
      return await action();
    } catch {
      // Không giới hạn attempts, không phân biệt lỗi/side effects.
    }
  }
}
```

Nếu `POST /orders` đã commit nhưng response bị mất, retry với **Idempotency-Key mới** có thể tạo đơn thứ hai. Nếu `429` được retry đồng loạt tức thì, hàng trăm client có thể gây retry storm.

### 20.1. Một retry policy cần quyết định rõ

| Thuộc tính | Câu hỏi |
| --- | --- |
| Idempotency | Method/operation nào an toàn khi retry? Có key/fingerprint/TTL? |
| Error classification | Network timeout, 429/503, 409, 401/403/422 khác nhau ra sao? |
| Attempt budget | Tối đa bao nhiêu lần thử cho một logical operation? |
| Total deadline | Khi nào dừng dù còn attempts? |
| Backoff/jitter | Giảm trùng thời điểm retry thế nào? |
| `Retry-After` | Parse delta-seconds/HTTP-date và phối hợp backoff ra sao? |
| Cancellation | Caller abort có cắt chờ, đóng kết nối đúng không? |
| Observability | Correlation/operation ID, số attempts và kết quả cuối được lưu thế nào? |

`Idempotency-Key` là một convention được nhiều APIs sử dụng, nhưng **không phải một cơ chế thần kỳ áp lên mọi POST**. Scope, fingerprint, TTL, concurrent replay và kết quả khi key reuse phải được server thực thi/công bố.

### 20.2. Một wrapper minh họa không tự retry POST

```typescript
async function readOrderSafely(
  orderId: string,
  token: string,
  fetchOrder: (id: string, token: string) => Promise<Order>
): Promise<Order> {
  // GET thường idempotent theo HTTP semantics, nhưng retry vẫn cần
  // classify failures, total deadline, backoff và endpoint auth.
  try {
    return await fetchOrder(orderId, token);
  } catch (err) {
    // Domain-specific error adapter nên giữ HTTP status, headers,
    // Problem Details và correlation ID khi có.
    throw normalizeClientError(err);
  }
}
```

Ví dụ này **không triển khai retry**, chỉ minh họa tách error normalization khỏi generated client. `normalizeClientError` phải do ứng dụng định nghĩa. Với POST có side effects, policy cần logic riêng; đừng dùng generic retry wrapper thiếu contract.

## 21. Pagination, streaming và binary: SDK thường cần lớp hỗ trợ bổ sung

Một client sinh từ `GET /orders/search` có thể hỗ trợ từng request:

```typescript
const page = await api.searchOrders({ limit: 20, cursor: "..." });
```

Nó chưa chắc hỗ trợ đúng **duyệt tất cả pages** hoặc dữ liệu có biến động.

### 21.1. Pagination iterator không chỉ là vòng lặp

Một iterable cần:

1. Dùng đúng `nextCursor`/`hasNextPage` theo contract, không tự tăng number.
2. Giữ filter, sort, tenant, credential và page policy nhất quán.
3. Phát hiện cursor lặp hoặc hết hạn, có max pages/deadline để tránh vòng lặp vô hạn.
4. Xử lý `429`/`503` theo retry budget, không làm mất checkpoint.
5. Không ghép các pages từ snapshot khác nhau nếu workflow cần nhất quán.
6. Dedup theo stable ID và version/event ID khi cần business processing.
7. Không giữ hàng triệu records trong memory nếu workload lớn.

Một SDK không có iterator có thể vẫn dùng được, nhưng consumer phải tạo logic đó. **Generator không thể suy toàn bộ paging semantics chỉ từ `items[]` và `nextCursor` type.**

### 21.2. Streaming và multipart responses

Nếu endpoint trả NDJSON, SSE hoặc file 5 GiB, generated SDK có thể:

- Cố parse body như một JSON document duy nhất.
- Buffer toàn file trước khi trả object.
- Bỏ qua backpressure hoặc cancellation.
- Không expose HTTP range/ETag để resume.
- Không xử lý signed download URI có TTL hoặc khác origin an toàn.

Hãy thử đường dữ liệu lớn thật; có thể cần dùng low-level HTTP streaming API thay cho generated model parser, hoặc tạo dedicated wrapper. `206 Partial Content` cho byte ranges khác với page logic của `GET /orders?cursor`.

### 21.3. Nén/Content-Encoding

Generator thường không quyết định hoàn toàn gzip/Brotli/HTTP/2; HTTP runtime/proxy có thể tự xử lý compression. Client phải biết runtime có auto-decompress không, không double decode. Mock server tĩnh trả JSON thuần không chứng minh SDK hoạt động với gzip response và ETag/cache variants thật.

## 22. Browser, Node.js, mobile và server: generated code cần đúng runtime

Một SDK TypeScript chạy tốt trên Node 22 chưa chắc chạy tương tự trong browser:

| Yếu tố | Browser | Server/Node |
| --- | --- | --- |
| CORS | Fetch chịu CORS/preflight và exposed response headers. | Thường không có browser CORS enforcement. |
| Secrets | Không chứa confidential client secret. | Có thể dùng secrets trong secret manager, không hardcode. |
| Cookie/session | SameSite/credentials, CSRF protections. | Cookie jar và auth config riêng. |
| Streaming | ReadableStream hỗ trợ tùy runtime/browser. | Node streams/Fetch/HTTP clients khác nhau. |
| TLS/proxy | Quản lý chủ yếu bởi browser/OS. | Có cấu hình proxy/CA/TLS cần kiểm tra. |
| Redirect | Browser có các hạn chế/cơ chế khác. | HTTP client có policy riêng; phải ngăn token leakage. |
| Package | ESM/CJS, bundling, tree-shaking và globals. | Node version, module system và dependencies. |

### 22.1. CORS không phải authorization

Một mock server có thể bật `Access-Control-Allow-Origin: *` để demo. Production có thể yêu cầu origin allowlist, credential restrictions và preflight response. CORS chỉ là **cơ chế browser** quyết định JavaScript cross-origin được đọc response theo policy; nó không thay object-level auth và không chặn non-browser caller.

### 22.2. Generated SDK là phần mềm cần bảo trì

Theo dõi dependency vulnerabilities, module format breakages, runtime minimum versions, package integrity/signing, changelog và API compatibility. Đừng phát hành SDK chỉ vì generator trả exit code 0; cần build/test/import smoke test trong runtime mục tiêu.

## 23. Khi nào cần custom SDK wrapper thay vì sửa trực tiếp generated code?

Một kiến trúc hay dùng:

```mermaid
flowchart TD
    A["Application business flow"] --> B["Handwritten integration adapter"]
    B --> C["Generated API client"]
    C --> D["HTTP transport/runtime"]
    D --> E["API provider"]
    B --> F["Auth provider/token refresh"]
    B --> G["Retry/deadline/idempotency policy"]
    B --> H["Pagination/operation polling"]
    B --> I["Error mapping/telemetry"]
```

**Generated client** chịu trách nhiệm chuyển các operation/fields theo spec thành requests/responses. **Adapter viết tay** áp business policies và những điều generator không biết. Cách chia này giúp regenerate SDK an toàn mà không xóa logic quan trọng.

### 23.1. Một ví dụ wrapper cho nghiệp vụ đặt hàng

```typescript
type CreateOrderIntent = {
  externalOrderId: string;
  items: Array<{ sku: string; quantity: number }>;
  operationId: string;
};

async function submitOrder(
  sdk: GeneratedOrdersApi,
  intent: CreateOrderIntent
): Promise<Order> {
  const idempotencyKey = intent.operationId;
  if (!idempotencyKey) throw new Error("Missing stable operation ID");

  try {
    return await sdk.createOrder({
      externalOrderId: intent.externalOrderId,
      items: intent.items
    }, idempotencyKey);
  } catch (error) {
    const normalized = normalizeClientError(error);
    if (normalized.code === "EXTERNAL_ORDER_DUPLICATE") {
      // Tra cứu reference đã tồn tại theo policy và kiểm thuộc tenant.
      // Không tự coi mọi conflict là request trước đã thành công.
      throw new Error("Order reference conflict: reconcile before retry");
    }
    throw normalized;
  }
}
```

Các types/functions `GeneratedOrdersApi` và `normalizeClientError` là **mã minh họa**. Production phải xác định idempotency key scope, fingerprint, TTL, persisted intent và quy trình phục hồi khi connection mất. Key không được chứa dữ liệu nhạy cảm hay phụ thuộc thời gian hiện tại ở mỗi retry.

### 23.2. Wrapper không nên âm thầm che contract drift

Nếu server trả mã lỗi hoặc schema khác spec, đừng bắt mọi lỗi trong wrapper rồi biến thành `null`/`[]` để UI không văng. Điều đó làm sai behavior nghiệp vụ và mất tín hiệu drift. Nên normalize nhưng giữ status/code/correlation, báo metrics và test độ lệch.

## 24. “Contract test” gồm những mức kiểm chứng khác nhau

Nói “đã có contract tests” vẫn chưa đủ. Một hợp đồng API có **cú pháp, schema, behavior và vận hành**, nên bộ kiểm chứng cũng cần nhiều lớp.

| Mức | Mục đích | Ví dụ | Không tự chứng minh |
| --- | --- | --- | --- |
| **Spec lint** | OpenAPI hợp lệ, naming/style thống nhất. | Không trùng `operationId`, mọi `$ref` trỏ được. | Server thật thực thi đúng. |
| **Schema validation** | Body/request khớp declared JSON Schema. | `quantity` integer ≥ 1. | Uniqueness trong DB hoặc quyền tenant. |
| **Example verification** | Examples có khớp response schema? | `201` example có `createdAt` required. | Business result thật sự đã commit. |
| **Mock contract test** | Consumer xử lý được shape/status được mô phỏng. | `201`, `409`, `429`, `204`. | Timeout sau commit, race hoặc gateway behavior thật. |
| **Provider contract test** | Server thật trả đúng method/status/schema/headers. | `409` có Problem Details khi trùng business key. | Mọi lỗi đồng thời, scale hoặc bảo mật nếu chưa test. |
| **Consumer-driven contract test** | Provider đáp ứng nhu cầu hợp đồng mà consumer cụ thể sử dụng. | Consumer A cần `Order.id` và `status`. | Những endpoints/flows ngoài scenarios của consumer đó. |
| **Integration/E2E test** | Các components thật phối hợp đúng. | DB unique + outbox + auth + retry. | Toàn bộ điều kiện production và SLO nếu môi trường nhỏ. |
| **Non-functional/security tests** | Capacity, tenant isolation, fault tolerance. | Races, rate limits, malformed input. | Một chứng minh toán học cho mọi execution. |

Một spec linter kiểm chữ `format: date-time` không thay việc đo hệ thống có trả đúng UTC/offset. Một consumer test `GET /orders/ORD-100` không thay kiểm `GET /orders/ORD-OTHER-TENANT` được từ chối.

### 24.1. Mock pass + provider pass là hai assertions khác nhau

Giả sử test cùng một request:

```text
Against mock:
  POST /orders → 201 with sample id=ORD-100
  PASS: client can deserialize shape

Against provider:
  POST /orders → 201, Location matches created resource
  GET Location → order exists and belongs to caller tenant
  Retry same idempotency key → no second order
  Concurrent duplicate business key → at most one resource
  PASS: selected business/transport contract conditions hold
```

Một assertion `Order.status` thuộc enum chưa chứng minh cả workflow; cần chọn **observables** phù hợp cho mỗi loại postcondition.

## 25. Provider contract verification: kiểm chính server thật

Một provider test tạo order ở môi trường kiểm thử có thể:

1. Đọc một version OpenAPI đã chốt.
2. Chuẩn bị actor/tenant, auth và test data có thể cô lập.
3. Gửi HTTP qua đúng route/gateway cần kiểm.
4. Đối chiếu status, media type, body, headers với contract.
5. Truy vấn/kiểm business state nếu contract cam kết side effect.
6. Cleanup dữ liệu có kiểm soát, không tác động tài khoản thật.

### 25.1. Ví dụ test bằng pseudocode

```typescript
test("createOrder keeps a stable idempotent result", async () => {
  const key = "test-op-" + uniqueTestId();
  const body = {
    externalOrderId: "test-ext-" + uniqueTestId(),
    items: [{ sku: "SKU-TEST", quantity: 1 }]
  };

  const first = await api.post("/v1/orders", body, {
    headers: { "Idempotency-Key": key },
    auth: testTenantCredential
  });
  expect(first.status).toBe(201);
  expect(first.headers.location).toMatch(/^\/v1\/orders\//);

  const replay = await api.post("/v1/orders", body, {
    headers: { "Idempotency-Key": key },
    auth: testTenantCredential
  });
  // Exact replay status có thể là 200 hoặc 201 theo contract API.
  expect([200, 201]).toContain(replay.status);
  expect(replay.body.id).toBe(first.body.id);

  const resources = await adminTestHarness.findOrdersByExternalRef(
    body.externalOrderId
  );
  expect(resources).toHaveLength(1);
});
```

Các helpers `uniqueTestId`, `api`, `testTenantCredential` và `adminTestHarness` là **mã giả lập**, cần được triển khai an toàn trong test environment. Nếu provider chọn trả `202`/operation resource, test phải đổi theo **contract thật**, không ép mọi API dùng 201 và body identical.

### 25.2. Khi validate response phải biết content negotiation

Nếu consumer gửi `Accept: application/json`, provider không được trả `application/xml` chỉ vì response vẫn mang nội dung cùng nghĩa. Nếu response có `Content-Encoding: gzip`, validator cần xử lý content coding đúng; `204` không có body để validate như JSON. Với errors từ gateway, phải tách **contract của application** và **contract error envelope của gateway**.

### 25.3. Status code không chỉ là số

Một provider trả `HTTP 200 {"status":"failed"}` có thể hợp lệ khi đây là **GET operation monitor**, nhưng không thể tự thay `HTTP 409` của `POST /orders` bằng body `{"success":false}` mà vẫn tuyên bố giữ nguyên contract. Test cần hiểu **HTTP method và operation semantics**, không so status tách rời ngữ cảnh.

## 26. Consumer-driven contract: xác minh điểm giao nhau thực sự

Thay vì provider giả định khách hàng dùng toàn bộ API, một consumer có thể công bố những interactions quan trọng:

```text
Consumer: Mobile Checkout
Request:  POST /v1/orders
          Content-Type: application/json
          Idempotency-Key: stable-key
          body externalOrderId/items

Expected:
  201 → response contains id/status + Location
  409 + code EXTERNAL_ORDER_DUPLICATE → reconcile by reference
  429 + Retry-After → wait/backoff

Consumer: Warehouse Synchronizer
Request: GET /v1/orders/search?limit=100&cursor=...
Expected:
  200 → items[] and pageInfo.nextCursor
  400 + INVALID_CURSOR → restart safely
```

Những interactions có thể được biểu diễn bằng một framework consumer-driven contract (ví dụ Pact trong các hệ phù hợp), hoặc fixtures/tests có version và review chung. Không có framework nào thay thế việc **định nghĩa semantic expectations chính xác**.

### 26.1. Lợi ích

- Provider biết field/status nào consumer thực sự phụ thuộc.
- Breaking changes có thể được phát hiện **trước release**.
- Các bên trao đổi bằng test cases cụ thể thay vì câu “sẽ tương thích”.
- Cấu trúc contract là tài sản có thể chạy lại khi thay provider version.

### 26.2. Giới hạn

Một consumer contract không kiểm những trường hợp nó chưa khai báo. Nếu tất cả consumers chỉ test `201` happy path, `409`/timeout/tenant leaks vẫn có thể xảy ra. Nếu chỉ có một mock broker đưa ra interaction, chưa chắc server production chạy provider verification theo đúng version hoặc deployment topology.

### 26.3. Tránh để consumer test khóa chặt chi tiết không được hứa

Nếu spec nói `Order` có thể chứa optional fields thêm về sau, test consumer không nên assert **body phải có đúng ba keys, không hơn** trừ khi đó là cam kết có lý do. Consumer-driven tests nên tập trung vào những **required observables** và constraints thật, không biến serialization order hoặc human-readable `detail` thành giao thức ngầm.

## 27. Kiểm thử những gì OpenAPI khó diễn đạt: states, races và dữ liệu động

### 27.1. Domain invariants

Một business constraint như “tổng refunds thành công và đang được giữ không vượt captured amount” cần test **transactional behavior**:

```text
Given payment captured=500000 minor units
  refunded=200000
  held=0

When two requests concurrently reserve 200000 each
Then at most one new 200000 hold commits
And refunded + held <= captured remains true
And the rejected operation returns its documented conflict
```

Mock stateful có thể minh họa `409` cho consumer, nhưng DB transaction/isolation thật mới quyết định invariant dưới concurrency.

### 27.2. Event/webhook ordering

```text
Received: operation.succeeded(version=7)
Then received: operation.running(version=5)

Expected: consumer does not overwrite version 7 with 5
```

Một OpenAPI `webhooks` schema có thể validate event structure, nhưng **không ép receiver dedup theo eventId** hoặc apply version ordering. Cần scenario tests có duplicate, delays, invalid signature và failed ACK.

### 27.3. Pagination consistency

Test nhiều records có timestamp bằng nhau; thêm/xóa/cập nhật sort key giữa hai pages. Nếu API hứa snapshot, phải chứng minh cursor giữ cùng dataset/version theo semantics. Nếu live, cần tài liệu về duplicates/missing và consumer reconciliation; không hứa “exactly once” chỉ vì page iterator trong SDK đi hết vòng lặp.

### 27.4. Lỗi hạ tầng giữa các commits

Đặc biệt với POST:

```text
T1: DB commit order
T2: Server chuẩn bị trả 201
T3: Connection bị cắt
T4: Client không nhận HTTP response
T5: Client retry POST cùng key
```

Mock static không thể chứng minh crash recovery, vì nó chưa thật sự commit. Test có fault injection + storage thật sẽ làm rõ idempotency semantics và khả năng lookup operation.

## 28. CI/CD: phát hiện drift trước khi phát hành

Một pipeline gợi ý:

```mermaid
flowchart TD
    A["PR thay OpenAPI hoặc server"] --> B["Parse + lint spec"]
    B --> C["Check references + examples"]
    C --> D["Compatibility diff vs released contract"]
    D --> E{"Breaking change được phê duyệt?"}
    E -->|Không| X["Fail PR / sửa contract"]
    E -->|Có| F["Generate SDK + compile"]
    F --> G["Mock-based consumer tests"]
    G --> H["Provider verification on test deployment"]
    H --> I["Security + concurrency + fault tests"]
    I --> J["Publish versioned docs/SDK"]
    J --> K["Release with observability"]
```

### 28.1. Lint và diff là điều kiện cần, không phải phán quyết cuối

Một tool so sánh OpenAPI versions có thể phát hiện:

- Xóa endpoint/HTTP method/parameter.
- Biến optional field thành required.
- Đổi enum response/request.
- Xóa response status hoặc schema property.
- Đổi media type hoặc security requirement.

Nhưng có thể **không phát hiện**:

- Đổi default ordering trong `description` hoặc implementation.
- Đổi business semantics của `409` mà vẫn giữ code.
- Hạ TTL cursor/idempotency key.
- Thay response latency 200 ms → 30 s.
- Không kiểm tenant isolation ở server thật.
- Đổi behavior retry side effects sau timeout.

Vì vậy, **tool diff report là input cho review**, không thay con người đánh giá hành vi và consumer compatibility.

### 28.2. Tránh quá tin auto-fix spec

Tool lint có thể sửa tên `operationId` hay điền default missing status, nhưng những thay đổi đó có thể đổi public SDK method names. Không auto-merge “format-only” changes vào released spec nếu làm generated SDK khác API surface.

### 28.3. Spec và generated artifacts phải cùng commit/release

Nếu mock deploy từ spec commit A, SDK package từ spec B và server từ release C, kết quả test dễ bị giả. Nên gắn **spec revision/generator version/server release** với build metadata và logs để xác định những components nào đang được so sánh.

## 29. Giới hạn của “lint xanh”, “mock xanh” và “compile xanh”

Ba câu dưới đây có ý nghĩa khác nhau:

```text
OpenAPI lint PASS
  → tài liệu đạt tập quy tắc lint đã bật

Generated SDK TypeScript compile PASS
  → code được sinh thỏa typechecking/build trong môi trường đó

Mock-based client tests PASS
  → client xử lý được những mock scenarios đã cấu hình

Provider integration tests PASS
  → một tập expectations đã được kiểm trên provider test environment

Production SLO/security PASS
  → cần quan sát/đánh giá riêng với tải, dữ liệu và quyền thật
```

### 29.1. Những false positives điển hình

| Báo cáo “PASS” | Vì sao vẫn chưa đủ? |
| --- | --- |
| Generated SDK method có đúng tên | HTTP path/query encoding có thể sai với reserved characters. |
| Create request compile được | API có thể trả `409` do business state không được mô phỏng. |
| Mock auth pass với chuỗi "token" | Server thật kiểm scope/audience/tenant. |
| Mock trả cùng order khi retry | Service thật chưa atomic dedup dưới race. |
| SDK parse trang 1 | Trang 2 có thể lặp, cursor hết hạn hoặc filter đổi. |
| Swagger UI hiển thị 201 | Gateway có thể trả 502 HTML hoặc network timeout. |
| Server response đúng schema | Side effect có thể tạo trùng hoặc dữ liệu ngoài quyền. |
| Contract diff không thấy breaking | Default sort, TTL, semantics error có thể đã đổi. |

### 29.2. Những false negatives có thể gặp

Một spec validation tool có thể báo lỗi vì chưa hỗ trợ JSON Schema features được dùng hợp lệ trong OAS 3.1; generator có thể thiếu `type: ["string","null"]` dù server thực thi đúng. Khi đó cần **xác minh tool compatibility**, không phá contract có chủ đích chỉ để qua một tool cũ.

## 30. Quản lý phiên bản spec, mock, SDK và server

Một hệ thống có thể có nhiều version **không đồng nhất**:

| Thứ được version | Ví dụ | Điều cần biết |
| --- | --- | --- |
| API contract | `/v1`, `/v2` hoặc date/media header. | Những requests/responses/semantics nào được hỗ trợ. |
| OpenAPI document | `info.version: 1.2.0`, source revision. | Tài liệu có thể thay vì sửa lỗi mà không đổi endpoint major. |
| Generated SDK package | `@shop/orders-sdk@3.1.0`. | API của chính thư viện, runtime dependency và generator output. |
| Mock fixture/scenarios | `mock-cases@5`. | Những test cases/mode đang mô phỏng. |
| Provider deployment | `orders-service 2026.11.27.2`. | Code đã deploy và migrations đã áp dụng. |

**Không giả định SDK v3 có nghĩa chỉ gọi HTTP API v3.** SDK major version có thể tăng do đổi TypeScript exports, runtime minimum hoặc cách biểu diễn errors mà không đổi protocol version. Ngược lại, API v2 có thể được hỗ trợ bởi cùng một SDK package nếu generator/wrapper thiết kế vậy.

### 30.1. Breaking changes khi regenerate SDK

Không chỉ thay OpenAPI mới làm SDK breaking:

- Generator update đổi signature từ positional args sang request object.
- Date mapping từ string sang `Date`.
- Exception type/name đổi, callers catch không còn đúng.
- HTTP client dependency đổi redirect/retry defaults.
- Package đổi ESM-only, phá môi trường CommonJS cũ.
- Enum từ string union sang enum object, breaking tại compile/runtime.
- Tên operation thay đổi vì chỉnh `operationId`.
- SDK bắt đầu reject unknown fields trước đây bỏ qua.

Vì vậy, cần **changelog của SDK** và semver/version policy phù hợp ngay cả khi provider API không đổi.

### 30.2. Deprecation và migration

Nếu API sắp ngừng hỗ trợ một field/endpoint, đừng chỉ xóa nó khỏi generated SDK mới. Hãy công bố thời điểm, alternative, migration guide, SDK version mapping, cảnh báo sử dụng phiên bản cũ và contract tests trong giai đoạn chuyển đổi. Với HTTP, `Deprecation` và `Sunset` có các RFC riêng, nhưng headers không thay tài liệu và trao đổi với đối tác.

### 30.3. Multiple SDK languages

Không phải vì TypeScript generator test pass mà Java/Kotlin/Python/C# cũng đúng. Ngôn ngữ khác nhau ở nullability, integer precision, time type, HTTP stack, async IO và error handling. Chọn **mỗi runtime/ngôn ngữ quan trọng ít nhất một consumer smoke/integration suite** thay vì giả mọi generated outputs tương đương.

## 31. Bảo vệ chuỗi công cụ và mã sinh

Generator, spec và template là một phần của **software supply chain**:

1. **Spec input không phải code đáng tin tuyệt đối.** Có thể có remote `$ref`, URLs, example payload và vendor extensions đến từ nguồn không đáng tin.
2. **Templates/codegen** có thể tạo source code hoặc build scripts; chỉ chạy từ dependencies/templates được review và pin version.
3. **Plugins/packages** có transitive dependencies và lỗ hổng; scan, lock, review licenses và provenance.
4. **Mock server public** có thể nhận traffic độc hại; đặt rate limits, không mở các admin/test routes ở production.
5. **Example credentials** không được là secret thật; không commit access tokens, private keys hay production PII trong OpenAPI examples.
6. **Generated code** vẫn cần SAST/lint/dependency scan; output tự động không đồng nghĩa an toàn.
7. **CI permissions** phải tối thiểu: job generate docs/SDK không cần quyền production database/secrets.
8. **Remote refs** có thể đổi độc lập; bundle hoặc pin source theo quy trình, tránh build từ nội dung bất ngờ ở URL bên ngoài.

### 31.1. Lỗi đường dẫn và header injection

Nếu generator encode path parameters sai, một `externalOrderId` chứa `/`, `?`, `#` hoặc Unicode đặc biệt có thể làm thay đổi target URI. Cần test percent encoding, query arrays/repeated parameters, header escaping và path template precedence (`/orders/search` so với `/orders/{orderId}`). Không tin input được SDK encode đúng chỉ vì type là `string`.

### 31.2. Supply chain của examples

Tài liệu công khai thường được index/copy rộng rãi. Đưa token production vào `example` có thể làm lộ bí mật dù sau đó xóa khỏi Git. Dùng placeholder rõ ràng và quy trình secret scanning, đồng thời đặt fixtures synthetic cho data có vẻ thật.

### 31.3. Mock endpoint và SSRF

Một số test/mocking harness cho phép chuyển tiếp request hoặc gọi callback URL do cấu hình nhập. Nếu URL bị lấy trực tiếp từ user, có thể tạo SSRF tới metadata service/nội bộ. Cần kiểm allowlist/origin, DNS/IP/redirects và egress policy. Mock không nên có quyền network rộng chỉ để phục vụ demo.

## 32. Case study: SDK và mock đều xanh nhưng đối tác tạo đơn trùng

### 32.1. Bối cảnh

Một nền tảng thương mại điện tử tích hợp với đối tác ERP. Provider công bố OpenAPI và sinh SDK TypeScript, đồng thời đưa đối tác một mock server.

Hợp đồng công khai:

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: erp-order-00017
Content-Type: application/json

{
  "externalOrderId": "00017",
  "items": [{"sku": "SKU-12", "quantity": 2}]
}
```

Mock luôn trả:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-100
Content-Type: application/json

{
  "id":"ORD-100",
  "externalOrderId":"00017",
  "status":"created",
  "createdAt":"2026-11-27T09:00:00Z"
}
```

Đối tác chạy unit tests và mock integration: tất cả xanh. Provider cũng có một test tạo order tuần tự, nhưng không kiểm hai requests đồng thời hoặc response mất. Khi triển khai thật, giao thức xảy ra:

```mermaid
sequenceDiagram
    participant C as ERP Consumer
    participant A as Order API
    participant D as DB
    C->>A: POST /orders + key K
    A->>D: INSERT Order ORD-201
    D-->>A: Commit
    A--xC: 201 response lost
    C->>A: Retry with new key K2
    A->>D: INSERT Order ORD-202
    D-->>A: Commit
    A-->>C: 201 ORD-202
    Note over C,D: Hai orders do không bảo vệ uniqueness trong scope
```

Một vấn đề phụ: SDK consumer cố parse `externalOrderId="00017"` thành number `17` để “đồng bộ kiểu”, làm mất leading zeros. Sau đó client không tìm đúng reference khi đối soát.

### 32.2. Vì sao từng công cụ không phát hiện?

| Công cụ/kiểm thử | Điều đã kiểm | Điều bị bỏ sót |
| --- | --- | --- |
| OpenAPI lint | Paths, types và refs hợp lệ. | `externalOrderId` được giữ như opaque string trong mọi hệ thống không? |
| Static mock | `201` body deserialize thành công. | Có lưu state/idempotency key không? |
| Generated SDK | Request/response type compile. | Client tự đổi key khi retry, tự ép ID thành number. |
| Provider happy-path test | Một order được tạo. | Duplicate concurrent insert, DB unique constraint và lost response. |
| UI demo | Có trang xác nhận đơn. | Hai order đã được commit trong DB với cùng business reference. |
| HTTP monitoring | Tỷ lệ `201` cao. | Business duplication và đối soát sai. |

### 32.3. Sửa hợp đồng và implementation

**Provider:**

1. Định nghĩa `externalOrderId` là **opaque string** với uniqueness theo `(tenantId, externalOrderId)`.
2. Tạo unique constraint ở storage, không chỉ query “đã tồn tại?” trước insert.
3. Ràng buộc `Idempotency-Key` với tenant, operation type và request fingerprint trong TTL được công bố.
4. Lưu operation record và order business effect atomically hoặc có recovery protocol.
5. Map business duplicate sang `409` với stable Problem Details code; xác định rõ replay cùng key trả thế nào.
6. Thêm negative examples vào spec và stateful mock để consumer luyện handling.
7. Kiểm concurrency trên DB thật, crash sau commit/trước response, isolation và downstream outbox.

**Consumer:**

1. Lưu một stable logical operation ID/key **trước lần gửi đầu**, dùng lại khi retry.
2. Không tự tạo key mới khi timeout, không suy timeout là operation thất bại.
3. Giữ `externalOrderId` dưới dạng string cả khi đọc/ghi database, không cắt leading zeros.
4. Phân biệt `409` vì business key conflict với replay hợp lệ cùng key.
5. Khi trạng thái mơ hồ, dùng lookup/reference và đối soát theo contract.
6. Thêm test client với mock/network fault injection và integration environment thật.

### 32.4. Chạy kiểm thử hồi quy

```text
Test A — SDK serialize:
  input externalOrderId = "00017"
  wire body vẫn chứa "00017", không phải 17

Test B — same key replay:
  N concurrent POST same key + same fingerprint
  at most one logical order được commit

Test C — business-key collision:
  two distinct keys with same tenant+externalOrderId
  at most one order; other receives documented conflict

Test D — crash-after-commit:
  response first attempt lost
  retry using same key obtains reference to original order

Test E — token scope:
  tenant B cannot fetch/create/reconcile orders của tenant A

Test F — 429/503:
  client respects retry budget and Retry-After without minting new key
```

Chỉ sau các tests trên mới có bằng chứng mạnh hơn về contract thực thi. Một bộ mock tốt giúp consumer phát triển sớm; **trách nhiệm bảo đảm tính nhất quán vẫn thuộc provider có storage có thẩm quyền**, và consumer phải dùng key/reference đúng.

## 33. Ma trận thực hành: công cụ nào kiểm được điều gì?

| Tình huống | Static/schema mock | Stateful mock | Generated SDK test | Provider/integration test |
| --- | --- | --- | --- | --- |
| URI, method, query names | Tốt nếu spec/tool đúng. | Tốt. | Tốt với wire assertions. | Cần kiểm gateway/routing thật. |
| Response JSON schema | Tốt. | Tốt. | Deserialize/type assertions. | Cần validate provider output. |
| Request `required`/minLength | Chỉ nếu validation bật. | Có thể. | Có thể compile, runtime chưa chắc. | Bắt buộc test validator thật. |
| `null` vs missing | Chỉ nếu fixtures đa dạng. | Có thể. | Đặc biệt hữu ích cho type/serialization. | Kiểm server contract thật. |
| `oneOf`/discriminator | Có thể không đầy đủ. | Cần script. | Kiểm mapping generator. | Validate variants thực. |
| `204` no body | Tốt nếu chọn scenario. | Tốt. | Kiểm parser branch. | Xác minh server/gateway. |
| `409` Problem Details | Fixture có thể. | Mô phỏng domain conflict. | Kiểm lỗi/status/code. | Bảo đảm conflict thật. |
| `429 Retry-After` | Fixture headers. | Có thể mô phỏng quota. | Kiểm backoff policy. | Quota/gateway behavior thật. |
| Invalid/expired token | Thường không có auth thật. | Có thể giả lập. | Kiểm auth header handling. | Bắt buộc security verification. |
| Cross-tenant ID access | Không tự có. | Cần identity model. | SDK không bảo đảm. | Auth/object-level test thật. |
| Concurrent duplicate keys | Thường không. | Giới hạn fidelity. | Client có thể phát đồng thời. | DB unique/transaction test thật. |
| Idempotency after crash | Không. | Thường không bền. | Client reuse key test. | Storage + fault injection. |
| Paginated response shape | Có. | Có. | Có. | Có. |
| Stable pagination under mutations | Không. | Cần model phức tạp. | Logic checkpoint test. | Data/state/DB test thật. |
| Async `202` operation lifecycle | Fixture từng trạng thái. | Tốt cho UI flow. | Polling handler test. | Worker/queue/outbox test thật. |
| Webhook duplicate/order | Chủ yếu manual fixture. | Có thể phát events. | Receiver logic test. | Signature/delivery integration. |
| Compression/streaming | Hạn chế theo tool. | Hạn chế. | Runtime decode/parser tests. | Proxy/CDN/large data test. |
| Gateway HTML/timeout | Cần fault proxy. | Cần mock nâng cao. | Network failure handling. | Đường lỗi qua gateway thật. |
| p95/p99 performance | Không đại diện. | Không đại diện. | Microbenchmark không đủ. | Load/observability thật. |
| Security của SDK dependencies | Không. | Không. | SCA/SAST/toolchain scan. | Kiểm provider khác. |

Ma trận là **định hướng chọn kỹ thuật**, không nói một công cụ cụ thể chắc chắn có/không mọi tính năng. Một mock framework chuyên sâu có thể hỗ trợ fault injection và stateful scripts, nhưng mức tương đồng production vẫn phải được đánh giá theo implementation thực.

### 33.1. Một test plan tối thiểu cho API đơn hàng

Để không chỉ test happy path, chọn ít nhất:

```text
Transport/schema:
  GET/POST đúng path, params, Content-Type, Accept, headers, 201/409.

Validation:
  quantity 0, missing items, unknown field, null vs absent,
  malformed JSON, Unicode/leading zeros, max lengths.

Security:
  invalid token, wrong scope, cross-tenant get/create, response redaction.

Idempotency/concurrency:
  same key replay, same key different payload,
  different keys same business reference, crash-after-commit.

Pagination:
  limit 1/100, final page, cursor mismatch/expiry,
  tied timestamps, inserts/deletes during traversal.

Reliability:
  429/503/Retry-After, connection drop, gateway HTML error,
  malformed/truncated body, SDK deadline and backoff.

Evolution:
  new optional field, unknown enum, new error code,
  spec change + regenerated SDK across runtimes.
```

## 34. Bài tập vận dụng

**Bài 1 — Giới hạn mock.** Client gửi POST và static mock trả 201 với order ID. Điều gì được kiểm, điều gì chưa thể kết luận về backend thật?

**Bài 2 — Contract shape vs domain.** `quantity=2` thỏa schema nhưng kho không còn hàng. Mock trả 201 có chứng minh nghiệp vụ đúng không?

**Bài 3 — OpenAPI security.** `security: [{bearerAuth: []}]` có khiến server tự xác thực JWT và kiểm tenant không? Cần test gì?

**Bài 4 — Status handling.** SDK gọi `response.json()` trên mọi `2xx`. Nó sẽ gặp vấn đề gì nếu server trả `204 No Content`?

**Bài 5 — HTTP errors.** Mock chỉ trả JSON Problem Details, gateway thật đôi khi trả HTML `502`. SDK cần phản ứng thế nào?

**Bài 6 — Missing/null.** OpenAPI 3.1 định nghĩa `approvedAt` là required với `type:[string,"null"]`. Generated SDK tạo `approvedAt?: string`. Điểm sai là gì?

**Bài 7 — oneOf.** `PaymentMethod` có variants card và bank transfer. Generator chọn model đầu tiên cho mọi payload. Cần test nào?

**Bài 8 — Số lớn.** `externalOrderId="00017"` được SDK chuyển sang integer. Những lỗi gì có thể xuất hiện?

**Bài 9 — Int64.** Backend trả số 9007199254740993 trong JSON, SDK JavaScript map thành `number`. Vì sao nguy hiểm?

**Bài 10 — Retry.** Client POST tạo đơn, server commit rồi connection mất. SDK retry với key mới. Điều gì có thể xảy ra và cách sửa?

**Bài 11 — Error code.** SDK switch theo `problem.detail`. Provider đổi ngôn ngữ thông điệp. Cách thiết kế tốt hơn?

**Bài 12 — Mock state.** Vì sao mock tĩnh trả `ORD-100` nhiều lần không chứng minh tính idempotent sau restart?

**Bài 13 — Cursor.** Mock trả `hasNextPage:true` và cùng `nextCursor` mãi. Client cần bảo vệ gì?

**Bài 14 — Pagination consistency.** Dùng keyset cursor và stable sort, có thể khẳng định mỗi record được thấy đúng một lần khi `updatedAt` liên tục đổi không?

**Bài 15 — SDK headers.** Generator chỉ trả `Order`, bỏ `ETag`/`Retry-After`. Những hành vi nào bị ảnh hưởng?

**Bài 16 — CORS.** Browser không gọi được API vì CORS, Node SDK vẫn chạy. Có phải API authorization đúng không?

**Bài 17 — Spec diff.** Tool báo không breaking vì schema không đổi, nhưng provider đổi default sort từ `createdAt DESC` sang `updatedAt DESC`. Có thể breaking không?

**Bài 18 — Test scope.** Provider contract test chỉ kiểm `201` happy path. Vì sao `409` conflict và cross-tenant vẫn có thể sai?

**Bài 19 — Packaging.** SDK regenerate bằng generator mới, đổi ESM/CJS dù OpenAPI không đổi. Có cần version/release note riêng cho SDK không?

**Bài 20 — SSRF.** Test harness cho phép nhập callback URL để gửi webhook; attacker đưa private metadata endpoint. Rủi ro và biện pháp?

**Bài 21 — Async.** Mock trả `202 + operationId` và lần poll thứ ba luôn succeeded. Client có được coi `202` là business success không?

**Bài 22 — Credential leak.** SDK tự động forward bearer token khi redirect tới URL do response cung cấp. Vấn đề gì và cách phòng?

**Bài 23 — Contract-driven workflow.** Hãy nêu tối thiểu bốn lớp kiểm tra từ OpenAPI source đến release SDK.

**Bài 24 — Consumer-driven contract.** Nếu một consumer chỉ yêu cầu `Order.id` và `status`, provider có được xóa `createdAt` đã cam kết trong public spec không?

**Bài 25 — File lớn.** Endpoint trả NDJSON hàng GiB nhưng generated SDK tự parse toàn response như JSON object. Cần thay đổi gì?

**Bài 26 — Sửa mismatch.** Mock, docs và server trả ba loại lỗi khác nhau cho duplicate order. Bước đầu nên làm gì thay vì sửa mock để luôn trả 201?

<details>
<summary>Gợi ý đáp án</summary>

1. Chỉ chứng minh một interaction mock đúng hình dạng/parse được theo cấu hình; chưa chứng minh domain write, auth, uniqueness, concurrency, durability hay performance.
2. Không. Schema chỉ kiểm shape/range của input; business inventory cần trạng thái thật và atomic enforcement; mock có thể dùng 409 scenario để luyện client.
3. Không. Đây là khai báo yêu cầu bảo mật; server phải xác minh token/claims/quyền; kiểm 401/403, audience/scope, object/tenant-level access.
4. `204` không có response content; parse JSON sẽ lỗi. SDK cần branch theo status/Content-Type và contract.
5. Không giả định luôn Problem JSON; kiểm status/content-type, giữ raw diagnostic an toàn, retry/abort theo policy và không che lỗi thành business success.
6. Field **required** nghĩa phải xuất hiện; union string/null nghĩa giá trị có thể là null. Optional string cho phép thiếu và không cho null, sai cả hai hướng.
7. Test fixtures của từng variant, discriminator/unknown values, malformed/ambiguous variants, serialize/deserialize qua API thật.
8. Mất leading zeros, đổi identity/business key, lookup/uniqueness sai, có thể gom các IDs khác nhau thành một.
9. `number` không giữ chính xác mọi integer vượt Number.MAX_SAFE_INTEGER; cần wire representation và mapping chính xác như string/BigInt-aware codec.
10. Có thể tạo order thứ hai nếu không bảo vệ business key; giữ stable idempotency key/fingerprint/scope và lookup operation khi response ambiguous.
11. Dùng stable Problem `type`/`code` kết hợp HTTP status; `detail` dành cho người đọc và có thể được localize.
12. Mock có thể luôn trả cùng fixture mà không lưu state; restart/race/transaction không được kiểm.
13. Max pages, detect repeated cursor, deadline, pagination invariant và bảo vệ khỏi infinite loop; kiểm server thật về continuation.
14. Không. Mutable sort keys có thể khiến records di chuyển qua cursor; cần snapshot/change feed/reconciliation đúng mục tiêu.
15. Conditional update/ETag, cache revalidation, retry `429/503` và diagnostics có thể sai/thiếu; cần raw-response access/wrapper.
16. Không. CORS là chính sách browser, không thay authentication/authorization; Node không chịu cùng browser CORS enforcement.
17. Có. Thứ tự là behavioral contract và ảnh hưởng pagination/sync; schema diff không thấy mọi thay đổi semantics.
18. Một success test không bao gồm conflicts, tenant leaks, state validation, retry sau timeout; cần negative/concurrency/security suites.
19. Có. SDK có API surface/runtime compatibility riêng, cần version và changelog dù HTTP API không đổi.
20. SSRF đến metadata/nội bộ; validate callback destinations/redirects/DNS/IP, egress allowlist và quyền truy cập/rate limits.
21. Không. `202` chỉ xác nhận chấp nhận xử lý, có thể thất bại hoặc bị hủy; cần theo dõi operation tới terminal và xem postcondition.
22. Bearer token bị lộ sang host ngoài; validate trusted origin/TLS, disable hoặc kiểm redirect, không tự forward credentials tới arbitrary URL.
23. Parse/lint spec, schema/example validation, compatibility diff, generate+compile SDK, mock consumer tests, provider verification, security/race tests, publish versioned artifact.
24. Không chỉ dựa vào một consumer test. Public contract có thể cam kết `createdAt` cho consumers khác; xóa field là breaking trừ khi có version/migration thích hợp.
25. Dùng stream parser/NDJSON handling với backpressure, memory bound, abort, checkpoint và completeness verification; có thể cần low-level HTTP wrapper.
26. Xác định canonical contract và consumer expectations, so nguồn lệch, chọn behavior đúng ngữ nghĩa, bổ sung tests/fixtures rồi sửa implementation/docs/mock nhất quán.

</details>

## 35. Checklist dùng mock server và generated SDK có trách nhiệm

1. **Mục tiêu:** đang kiểm UI shape, runtime semantics, security hay business effects? Có nói rõ test scope?
2. **Nguồn chân lý:** OpenAPI, tài liệu và server có quy trình reconcile drift hay không?
3. **Spec validity:** OAS version, refs, parameters, media types, errors và examples được parse/lint đúng?
4. **OpenAPI 3.1 features:** generator/mock tool hỗ trợ đúng JSON Schema union/null/oneOf/allOf/discriminator?
5. **Examples:** có ít nhất happy path, auth errors, validation, conflicts, rate/overload và empty collection?
6. **Mock mode:** static/dynamic/stateful/record-replay và những fidelity dimensions được công bố?
7. **Mock security:** không có real secrets/PII, có giới hạn public traffic và callback URL safety?
8. **Business state:** không coi example `201` là bằng chứng DB đã commit hoặc authorization đúng?
9. **Idempotency:** scope/key/fingerprint/TTL/replay, concurrent race và lost response có tests thật?
10. **SDK generation:** pin spec revision, generator version/templates, dependencies và build target?
11. **Custom logic:** wrapper riêng cho authentication, idempotency, retry, polling, pagination và telemetry?
12. **Data types:** null/missing, int64, decimals, timestamps, opaque IDs và enum unknown có test wire fidelity?
13. **HTTP:** `200/201/202/204/409/412/422/429/503`, media types, headers và empty response được xử lý đúng?
14. **Errors:** app Problem Details, gateway HTML/empty response, network timeout có fallback an toàn?
15. **Retries:** không retry non-idempotent operations mù; có deadline/backoff/jitter/Retry-After?
16. **Client runtime:** browser CORS, Node/mobile streams, TLS, module format và redirects đã thử?
17. **Pagination:** default sort, cursor binding/expiry, terminal pages, mutations, dedup và checkpoint semantics rõ?
18. **Async/webhooks:** `202` không đồng nghĩa success; event signature/ordering/dedup/cancel race được test?
19. **Large data:** SDK không buffer file/NDJSON vượt giới hạn RAM, hỗ trợ abort/streaming khi cần?
20. **Provider tests:** server thật được kiểm schema, status, headers và business effects trong scope test?
21. **Consumer contracts:** các interactions quan trọng được version và chạy verification trên provider?
22. **Security:** object-level auth, tenant isolation, secret redaction, arbitrary URL/SSRF được kiểm?
23. **CI/CD:** spec diff, examples validation, SDK generation/compile, mock tests và provider tests đều chạy?
24. **Versioning:** API version khác SDK package version; thay generator/runtime cũng được review như một release?
25. **Observability:** detect drift, unknown codes, retries, cursor failures và SDK adoption trong production?
26. **Review:** có phân biệt “tool PASS” với “implementation đáp ứng contract và business invariants” không?

## 36. Tài liệu tham khảo và kết luận

- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): định nghĩa OpenAPI document, operations, security schemes, examples, schemas, callbacks/webhooks và constraints của đặc tả.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12): cơ sở cho schema validation, `type` union, composition keywords và handling null.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, status codes, media types, content negotiation, validators, `202`, `204`, `409`, `412` và retry concerns.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): định dạng phản hồi lỗi chuẩn và extension members; tránh logic theo text `detail`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` và `429 Too Many Requests`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache controls, validators và privacy.
- [OpenAPI Generator](https://openapi-generator.tech/): hệ sinh thái sinh client SDK/server stubs từ OpenAPI, với những generators/templates khác nhau.
- [Swagger Codegen](https://github.com/swagger-api/swagger-codegen): công cụ sinh mã dựa trên OpenAPI/Swagger; cần kiểm mức hỗ trợ spec version thực tế.
- [Stoplight Prism](https://github.com/stoplightio/prism): ví dụ công cụ API mocking/validation dựa trên API descriptions; tính năng phụ thuộc phiên bản/cấu hình.
- [WireMock](https://wiremock.org/): ví dụ công cụ HTTP stubbing/mocking có thể dùng cho scenarios và fault testing; không tự biểu diễn business invariants của hệ thống thật.
- [Pact](https://docs.pact.io/): tài liệu về consumer-driven contract testing; provider verification vẫn cần chạy trên implementation phù hợp.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): các nguy cơ object-level auth, data exposure, resource consumption và API inventory.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): tham khảo các thực hành bảo mật HTTP API, credentials, validation và logging.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/): đọc mở rộng về concurrency, failure semantics, event ordering và consistency xuyên hệ thống.

**Điểm ghi nhớ:** **Mock server** giúp các bên phát triển sớm, kiểm shape và luyện những kịch bản đã cấu hình; **SDK sinh tự động** giúp giảm boilerplate, hỗ trợ type checking và tăng tính nhất quán khi gọi API. Nhưng **cả hai không phải bằng chứng backend đã thực thi đúng hợp đồng nghiệp vụ**. OpenAPI giúp các bên nói cùng một ngôn ngữ về path, schema, response và security requirements; những cam kết như **authorization theo tài nguyên, uniqueness, idempotency, retry sau timeout, state transitions, pagination consistency, webhook delivery và SLO** phải được thiết kế, triển khai và kiểm bằng provider/consumer contract tests, integration/security tests cùng quan sát thực tế. Công cụ mạnh nhất khi **biết chính xác nó đang kiểm điều gì — và chưa kiểm điều gì**.
