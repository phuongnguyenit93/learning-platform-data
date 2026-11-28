# So sánh cách tiếp cận design-first với code-first

## 1. Cùng một API, hai điểm xuất phát khác nhau

Một nền tảng tích hợp muốn cung cấp **Orders API** cho ứng dụng đối tác. Yêu cầu cơ bản:

- Đối tác có thể tạo đơn với **POST /v1/orders**.
- Đối tác có thể truy vấn đơn bằng **GET /v1/orders/{orderId}**.
- Request và response dùng JSON, có quy tắc validation, authentication, lỗi và tương thích phiên bản.
- Nhiều nhóm client cần chuẩn bị song song; server dự kiến triển khai sau khi các nhóm thống nhất hợp đồng.

Hai nhóm kỹ thuật có thể tiếp cận cùng mục tiêu bằng hai cách:

**Design-first:** Làm rõ nhu cầu consumer, mô hình nghiệp vụ và **hợp đồng API** trước khi viết phần xử lý chính. Nhóm tạo và review OpenAPI, ví dụ payload, lỗi, semantics, sau đó triển khai server/SDK/tests theo hợp đồng đã thống nhất.

**Code-first:** Bắt đầu từ việc thiết kế và triển khai route/controller, validation, DTO và business logic trong mã nguồn. Nhóm dùng annotations, framework metadata hoặc công cụ để **sinh OpenAPI** từ code, rồi review và công bố tài liệu cho đối tác.

~~~mermaid
flowchart TB
    R["Yêu cầu tích hợp và use cases"]
    R --> D["Design-first: thiết kế hợp đồng API"]
    R --> C["Code-first: thiết kế endpoint trong code"]
    D --> S["Review OpenAPI, examples, semantics"]
    S --> DI["Implement server, SDK, contract tests"]
    C --> CI["Chạy/generate OpenAPI từ framework"]
    CI --> CR["Review, sửa thiếu metadata và sai lệch"]
    DI --> V["Kiểm thử conformance và compatibility"]
    CR --> V
    V --> P["Publish API contract + tài liệu + hành vi thực"]
~~~

**Khác biệt cốt lõi không phải “có OpenAPI hay không”**, mà là **hợp đồng xuất hiện khi nào, ai quyết định nó và nguồn chân lý nào được dùng để quản lý thay đổi**.

Bài **“So sánh cách tiếp cận design-first với code-first”** thuộc chương **Đặc tả và tài liệu phục vụ tích hợp** của module **INTEGRATION_API_FUNDAMENTALS**. Module xây nền tảng thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ request-response, HTTP và dữ liệu trao đổi đến lỗi, phiên bản và khả năng tương thích; đồng thời cân nhắc bảo mật, độ tin cậy và hiệu năng của tích hợp.

**Kết thúc bài, người học có thể:**

1. Mô tả quy trình design-first, code-first và những biến thể kết hợp.
2. Chỉ ra ưu điểm, chi phí và rủi ro của từng phương án trong nhóm API đa consumer.
3. Hiểu vị trí của OpenAPI, examples, code generation, mocks, contract tests và CI.
4. Định nghĩa **source of truth**, ownership, review gate và quy trình thay đổi hợp đồng.
5. Nhận diện khác biệt giữa **schema hợp lệ**, **HTTP semantics đúng** và **runtime behavior đúng**.
6. Lựa chọn cách tiếp cận theo tuổi đời sản phẩm, kỹ năng team, số consumer, compliance và tốc độ thay đổi.
7. Đề xuất workflow thực tế không để tài liệu và code trôi xa nhau.

> **Nguyên tắc:** Design-first ưu tiên **thỏa thuận hợp đồng trước khi triển khai**; code-first ưu tiên **hành vi triển khai rồi trích xuất hợp đồng**. Cả hai chỉ đáng tin khi **spec, code, tests và API đang chạy nhất quán**.

## 2. API contract là gì trong bài này?

Một API contract không chỉ là danh sách URL. Nó mô tả điều client **có thể dựa vào** khi giao tiếp với server.

| Thành phần | Ví dụ trên Orders API | Vì sao quan trọng |
| --- | --- | --- |
| Resource và route | GET /v1/orders/{orderId} | Client biết đang thao tác với tài nguyên nào |
| HTTP method | POST tạo đơn, GET đọc đơn | Thống nhất semantics, side effect và retry |
| Request model | externalOrderId, items, currency | Biết cấu trúc và ý nghĩa dữ liệu gửi |
| Response model | id, status, createdAt | Biết điều có thể kỳ vọng nhận |
| Media type | application/json | Chống hiểu sai representation |
| Status codes | 201, 200, 400, 401, 409, 422 | Phân biệt success, input và conflict |
| Error format | application/problem+json | Client parse lỗi nhất quán |
| Security | OAuth scope orders:create | Gắn tài liệu với yêu cầu quyền |
| Validation | items tối thiểu 1 phần tử | Ngăn client gửi giá trị không hợp lệ |
| Pagination/limits | pageSize tối đa 100 | Giới hạn tải và bảo vệ client |
| Idempotency | Idempotency-Key khi tạo đơn | Giảm duplicate khi retry |
| Compatibility | Thêm field optional, deprecation | Nâng cấp mà không làm hỏng client |
| Operational behavior | Timeout, rate/quota, retries | Client xử lý failure thực tế |
| Examples | JSON request-response thật hợp đồng | Dễ onboard và tạo tests |

OpenAPI mô tả được nhiều khía cạnh: **paths, operations, parameters, requestBody, responses, schemas, security, examples**. Tuy nhiên một số quy tắc như **idempotency, trạng thái nghiệp vụ, cross-field validation, quyền theo tài nguyên, eventual consistency hoặc quota theo tenant** cần mô tả bằng văn bản, extensions có quy ước, rules engine và tests ngoài schema.

### 2.1. Documentation khác specification ở đâu?

- **Specification:** biểu diễn có cấu trúc, máy có thể đọc, giúp validate, generate SDK, mock, test hoặc dựng portal.
- **Documentation:** giải thích hành vi, ngữ cảnh, quy tắc, ví dụ, hướng dẫn tích hợp và lỗi thường gặp cho con người.
- **Runtime behavior:** API server thực sự làm gì khi request đến.

Ba lớp cần bổ trợ, không thể suy rằng có YAML hợp lệ thì khách hàng đã hiểu API hoặc backend đã tuân đúng.

### 2.2. “Contract-first” có đồng nghĩa “design-first” không?

Trong nhiều nhóm, hai từ được dùng gần nhau: **contract-first** nhấn mạnh có một giao kèo giữa provider và consumer **trước khi hai phía phụ thuộc vào nhau**, còn **design-first** nhấn mạnh quá trình khám phá/thiết kế API trước code. Một thiết kế contract-first thực tế thường review OpenAPI từ sớm, nhưng không nhất thiết mọi chi tiết đều viết tay một lần rồi khóa cứng.

Tránh tranh luận thuật ngữ mà quên kiểm tra: **các consumer đã cùng thỏa thuận semantics chưa và implementation có bị kiểm thử theo thỏa thuận đó không?**

## 3. Quy trình design-first chi tiết

Một quy trình design-first có thể bắt đầu trước cả khi tạo controller:

~~~mermaid
flowchart TD
    N["Phân tích nhu cầu consumer và use cases"] --> M["Thiết kế resources, operations, domain model"]
    M --> H["Chọn HTTP semantics, media types, lỗi"]
    H --> O["Soạn OpenAPI, examples, mô tả nghiệp vụ"]
    O --> R{"Review với consumers/security/ops"}
    R -->|Cần sửa| M
    R -->|Đồng thuận| B["Mock API, SDK/types, contract tests"]
    B --> I["Server implementation"]
    I --> T["Conformance + integration + security tests"]
    T --> P["Release + version contract + docs"]
~~~

### 3.1. Giai đoạn phân tích

Trước khi viết spec, team thảo luận:

- Đối tác thực sự cần thao tác gì, với dữ liệu nào?
- Tài nguyên thuộc consumer, tenant hay toàn hệ thống?
- Khi tạo đơn trùng business key, API nên trả gì?
- Đơn có trạng thái nào và được chuyển trạng thái ra sao?
- Trạng thái nào cần đồng bộ tức thời, trạng thái nào chấp nhận async?
- Client có phải retry khi timeout, và làm sao chống duplicate?
- Có những phiên bản client cũ nào cần hỗ trợ?
- Những lỗi nào cần máy đọc được để xử lý tự động?

Đây là điểm mạnh của design-first: **làm rõ bất đồng khi chi phí thay đổi còn thấp**.

### 3.2. Soạn bản thảo hợp đồng

Nhóm có thể viết OpenAPI 3.1, ví dụ JSON và prose cho semantics. Chưa nhất thiết có database hay backend.

### 3.3. Review đa bên

Provider engineers, consumer developers, security, platform operations và domain experts có thể xem contract **trước khi tích hợp mã**. Consumer kiểm tra tên field, loại dữ liệu, lỗi, pagination, scopes, versioning; backend kiểm tra khả năng thực thi và non-functional constraints.

### 3.4. Mock và chuẩn bị song song

Một mock server từ spec có thể hỗ trợ client viết request, dựng màn hình và tạo contract tests. Nhưng mock chỉ phản ánh những ví dụ/quy tắc đã cấu hình; **mock chạy được không chứng minh backend đã implement đúng business rules hoặc hiệu năng**.

### 3.5. Triển khai và giữ đúng contract

Server implement theo spec, nhưng không chỉ dựa vào compile. CI có thể kiểm tra:

~~~text
OpenAPI syntax/semantic lint
-> breaking-change check so với bản đã publish
-> generated API models/stubs nếu dùng
-> request-response schema conformance tests
-> integration tests với backend thật
-> security/negative tests
-> publish spec+docs cùng release
~~~

### 3.6. Ưu điểm lớn nhất

**Bất đồng về hợp đồng được phát hiện sớm hơn**; team frontend, mobile, partner và backend có thể triển khai song song dựa trên tài liệu được review.

### 3.7. Rủi ro lớn nhất

Nếu thiết kế quá xa thực tiễn hoặc được duyệt mà không kiểm tra khả năng triển khai, **spec đẹp nhưng không build được**, hoặc code đã đổi mà spec không cập nhật. Design-first không tự tạo correctness; nó đòi hỏi kỷ luật đồng bộ spec và server.

## 4. Quy trình code-first chi tiết

Code-first thường bắt đầu với route/controller/model và cơ chế serialization của framework:

~~~mermaid
flowchart TD
    U["Nhu cầu và backlog"] --> C["Viết controller/handler, DTO, validators"]
    C --> I["Triển khai security/domain behavior"]
    I --> G["Generate OpenAPI từ annotations/schema/runtime"]
    G --> R{"Review contract đã sinh"}
    R -->|Thiếu/sai| C
    R -->|Đạt| T["Snapshot, compatibility + contract tests"]
    T --> P["Publish spec+docs cùng artifact"]
~~~

### 4.1. Prototype triển khai thật

Team tạo route, gọi service, xử lý JSON, status codes và validations. Framework có thể lấy metadata để tạo OpenAPI. Với một nhóm nhỏ, điều này cho phép thử end-to-end nhanh, quan sát dữ liệu thật và điều chỉnh API sau feedback.

### 4.2. Sinh spec từ code

Các công cụ có thể dựa trên:

- Annotations/decorators ở handlers và models.
- Type information và schema declarations.
- Framework registration metadata.
- Bổ sung mô tả, examples hoặc OpenAPI customizations.

Lưu ý **không phải mọi framework tự suy ra đầy đủ API**. Chỉ nhìn kiểu trả về function thường không biết HTTP status khi quyền sai, retry/idempotency behavior, cross-field validation hoặc các scopes thực tế.

### 4.3. Review output, không chỉ review annotations

Đã có route trong code không bảo đảm output OpenAPI chính xác. Cần kiểm tra file spec cuối cùng được sinh ra:

~~~text
Code annotations -> Generated openapi.json
           -> lint
           -> diff với bản public trước
           -> consumer review
           -> contract conformance tests
           -> publish
~~~

Nếu review chỉ chú ý code runtime và bỏ qua diff OpenAPI, các thay đổi tưởng nhỏ như **required field** hoặc **nullable** có thể làm hỏng SDK client.

### 4.4. Ưu điểm lớn nhất

**Giảm độ lệch của cấu trúc dễ suy ra giữa implementation và specification**, đặc biệt khi framework thống nhất serialization, models và routes. Nhà phát triển có thể thay model rồi sinh spec ngay từ build.

### 4.5. Rủi ro lớn nhất

**Contract có thể bị quyết định một cách ngẫu nhiên bởi chi tiết code**: một DTO nội bộ bị expose, tên field thiếu thống nhất, response error không được mô tả, annotation chưa đủ hoặc một refactor làm spec thay đổi ngoài ý muốn. Có source of truth trong code không đồng nghĩa consumer đã chấp thuận những thay đổi đó.

## 5. Bảng so sánh design-first và code-first

| Tiêu chí | **Design-first** | **Code-first** |
| --- | --- | --- |
| Điểm khởi đầu | Nhu cầu consumer và hợp đồng | Handler/model/implementation |
| Artifact đầu tiên | Bản draft contract/spec/examples | Code hoạt động hoặc prototype |
| Source of truth thông thường | Spec được quản lý/versioned | Code + metadata sinh spec |
| Phối hợp consumer | **Sớm**, trước khi backend hoàn tất | Thường đến khi có code/spec generated, nếu không tổ chức review từ sớm |
| Khả năng làm song song | Dễ cho SDK/frontend/mock khi spec ổn | Phụ thuộc tốc độ expose generated spec và thay đổi code |
| Thử nghiệm business behavior | Phải mock/POC, có thể còn giả định | Dễ test bằng server chạy thật sớm |
| Rủi ro drift | Spec đổi nhưng implementation chưa theo | Code thay đổi làm spec hoặc docs thay ngoài ý muốn |
| Review breaking changes | Bắt ngay trên spec PR | Bắt từ generated spec diff trong code PR |
| Governance | Tự nhiên với spec review gate | Cần quy tắc review generated artifact |
| Onboarding team nhỏ | Có thể thêm chi phí ban đầu | Thường nhanh khi framework hỗ trợ tốt |
| Multi-team external APIs | Thường có lợi cho hợp đồng ổn định | Vẫn dùng được nếu có consumer review và gates |
| Khả năng mô tả runtime behavior khó suy ra | Được viết chủ đích trong spec/docs | Phải thêm annotations/prose/tests ngoài code |
| Code generation | Sinh stubs/types/SDK/mock trước code | Sinh spec từ code, rồi có thể sinh SDK/docs |
| Tốc độ đổi wire contract | Có thể chậm nếu review quá nặng | Có thể nhanh nhưng dễ tạo breaking changes thiếu thông báo |
| Phụ thuộc tooling | Editor/linter/mock/generator/conformance tests | Framework/spec generator/annotation conventions |
| Trách nhiệm đồng bộ | Giữ code khớp spec | Giữ generated spec/docs khớp code và nhu cầu consumer |

### 5.1. Không có một lựa chọn chiến thắng cho mọi đội

Một API phục vụ nhiều đối tác bên ngoài, có versioning và chi phí breaking change cao thường hưởng lợi từ **review contract sớm**. Một prototype nội bộ ít người gọi, cần kiểm tra domain/DB nhanh có thể khởi đầu hiệu quả bằng **code-first**.

Sự trưởng thành của quy trình quan trọng hơn tên phương pháp: **contract có được quản lý như public interface hay chỉ là tài liệu phụ sau release?**

### 5.2. Cả hai có thể đạt mức chất lượng như nhau

Design-first có thể tạo một API kém nếu thiếu tests hoặc không hiểu runtime constraints. Code-first có thể tạo một API rất chặt nếu output spec được review với consumer, có semantic tests và compatibility policies. Không gắn nhãn phương pháp để suy đoán chất lượng tự động.

## 6. Ví dụ yêu cầu chung: POST /v1/orders

Hợp đồng mong muốn:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: create-order-P-42
Content-Type: application/json
Accept: application/json

{
  "externalOrderId": "P-42",
  "currency": "VND",
  "items": [
    {"sku":"p01","quantity":2}
  ]
}
~~~

Response thành công:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_42
Content-Type: application/json

{
  "id": "ord_42",
  "externalOrderId": "P-42",
  "status": "CREATED",
  "currency": "VND",
  "items": [
    {"sku":"p01","quantity":2}
  ]
}
~~~

Một số rule cần thống nhất **trước khi client dùng**:

- **201 Created** và **Location** nếu tài nguyên mới được tạo.
- **externalOrderId** có duy nhất theo tenant không?
- **Idempotency-Key** có bắt buộc cho POST không, lưu trong bao lâu và scope theo caller nào?
- **items** không rỗng; quantity nguyên và lớn hơn 0.
- **currency** là ISO currency code hay enum giới hạn theo sản phẩm? Có chính sách validation riêng.
- Client gửi field chưa được hỗ trợ sẽ bị từ chối, bỏ qua hay giữ?
- Nếu SKU chưa tồn tại, trả 404, 422 hay mã domain khác? Theo contract.
- Nếu payload đã được nhận nhưng reply mất, retry cùng key trả gì?
- Nếu xử lý cần thời gian dài, có dùng **202 Accepted** + job status không?

Đây là nơi design-first có lợi: thảo luận trước khi code vô tình tạo default behavior. Code-first vẫn có thể làm tốt nếu team **viết và review những câu trả lời này song song** với prototype.

## 7. Bản OpenAPI 3.1 design-first rút gọn

Một spec dạng contract được thảo luận trước khi implement:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
  description: >
    API minh họa quản lý đơn hàng cho đối tác tích hợp.
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    CreateOrder:
      type: object
      required: [externalOrderId, currency, items]
      additionalProperties: false
      properties:
        externalOrderId:
          type: string
          minLength: 1
          maxLength: 100
        currency:
          type: string
          enum: [VND, USD]
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            type: object
            required: [sku, quantity]
            additionalProperties: false
            properties:
              sku:
                type: string
                minLength: 1
              quantity:
                type: integer
                minimum: 1
    Order:
      type: object
      required: [id, externalOrderId, status, currency, items]
      properties:
        id:
          type: string
        externalOrderId:
          type: string
        status:
          type: string
          enum: [CREATED, CONFIRMED, CANCELLED]
        currency:
          type: string
          enum: [VND, USD]
        items:
          type: array
          items:
            type: object
            properties:
              sku:
                type: string
              quantity:
                type: integer
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        requestId:
          type: string
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Tạo đơn hàng
      description: >
        Idempotency-Key xác định một ý định tạo đơn trong
        phạm vi tenant và thời gian lưu đã công bố.
        Quyền truy cập resource và các quy tắc nghiệp vụ
        được kiểm tra tại server.
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: Chuỗi định danh ổn định cho cùng một ý định tạo đơn.
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrder'
            examples:
              valid:
                value:
                  externalOrderId: P-42
                  currency: VND
                  items:
                    - sku: p01
                      quantity: 2
      responses:
        '201':
          description: Tài nguyên mới được tạo
          headers:
            Location:
              schema:
                type: string
                format: uri-reference
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          description: Request sai cú pháp
        '401':
          description: Thiếu hoặc sai credential
        '403':
          description: Không đủ quyền
        '409':
          description: Xung đột business key/trạng thái
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '422':
          description: Input có cú pháp hợp lệ nhưng không thỏa quy tắc
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '429':
          description: Đã vượt giới hạn tốc độ/quota
        '503':
          description: Dịch vụ tạm không sẵn sàng
  /v1/orders/{orderId}:
    parameters:
      - in: path
        name: orderId
        required: true
        schema:
          type: string
    get:
      operationId: getOrder
      summary: Đọc một đơn hàng được phép truy cập
      security:
        - bearerAuth: []
      responses:
        '200':
          description: Đơn hàng được phép đọc
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          description: Thiếu hoặc sai credential
        '403':
          description: Không đủ quyền
        '404':
          description: Không có resource có thể cung cấp
~~~

**Lưu ý về ví dụ:** Đây là một bản rút gọn nhằm thể hiện workflow contract-first. **bearerFormat: JWT** chỉ là hint về dạng credential, **không khiến API tự verify JWT**; muốn bắt buộc OAuth scopes có thể khai báo một security scheme phù hợp thực tế. Schema **Order** trong ví dụ chưa đóng kín mọi nested object vì đây là demo, không phải mẫu production bắt buộc.

### 7.1. Spec làm rõ cái gì ngay từ đầu?

Các bên có thể tranh luận ngay về:

- Tên field **externalOrderId** có dễ nhầm với **id** server tạo không?
- **items** required và minItems=1 có phù hợp nghiệp vụ không?
- 201 có trả Order đầy đủ, partial hay chỉ Location?
- Khi externalOrderId trùng thì 409 hay 200 duplicate theo quy tắc idempotency?
- Một operation ID có ổn định cho SDK generation không?
- Có cần **If-Match** khi cập nhật trạng thái trong phiên bản tương lai không?
- Error code cho validation và business conflict đã đủ không?

### 7.2. OpenAPI không nói hết semantics

Spec mô tả các kiểu thành phần, nhưng không tự bảo đảm:

- **Idempotency-Key** được xử lý atomically.
- Một key chỉ áp dụng cho đúng payload/intent.
- Caller chỉ đọc đơn thuộc tenant được phép.
- Response **201** không được gửi khi DB commit thất bại.
- Các thao tác liên quan Inventory/Payment được xử lý nhất quán.
- Rate limit, timeout và retry behavior đáp ứng SLA.
- Query SQL được tối ưu và không gây quá tải.

Những điều này phải được diễn giải, kiểm thử và giám sát ngoài OpenAPI schema.

## 8. Cách code-first tạo ra một hợp đồng tương tự

Một framework có thể sinh OpenAPI từ route annotations và data models. Ví dụ **pseudocode minh họa phong cách decorator Python**, không phải chương trình hoàn chỉnh:

~~~python
from typing import Literal
from pydantic import BaseModel, Field

class Item(BaseModel):
    sku: str = Field(min_length=1)
    quantity: int = Field(ge=1)

class CreateOrder(BaseModel):
    externalOrderId: str = Field(min_length=1, max_length=100)
    currency: Literal["VND", "USD"]
    items: list[Item] = Field(min_length=1, max_length=100)

# Framework/router annotations bên dưới chỉ mô tả ý tưởng.
@router.post("/v1/orders", status_code=201, response_model=Order)
async def create_order(request: CreateOrder, idempotency_key: Header):
    actor = authenticate_and_authorize()
    return await orders_service.create(
        actor=actor,
        payload=request,
        idempotency_key=idempotency_key
    )
~~~

Framework hỗ trợ có thể suy ra **POST, path, status 201, request schema, response schema và required header** từ metadata. Nhưng còn nhiều chi tiết vẫn cần khai báo/kiểm tra:

- **401/403/409/422** thực sự được trả và documented thế nào?
- **Location** có được phát không?
- **Idempotency-Key** có đúng format/header casing và phạm vi tenant không?
- Response error có phải **application/problem+json** không?
- **additionalProperties**, nullability, enums và numeric constraints có trùng output JSON không?
- Runtime DTO là domain object nội bộ hay public API model?
- Scope, example và description có được bổ sung không?

### 8.1. Không đánh đồng type annotations và hợp đồng đầy đủ

Một field có kiểu **str** có thể vẫn nhận chuỗi rỗng hoặc không thỏa business rule; **int** có thể quá lớn đối với client JavaScript. Nếu public API dùng int64, UUID, Money, timezone hoặc decimal, phải xác định wire semantics qua schema và examples, không chỉ dựa vào kiểu ngôn ngữ backend.

### 8.2. Không bê nguyên database entity ra ngoài

Một anti-pattern phổ biến:

~~~text
Database OrderEntity
    id, tenant_id, internal_state, deleted_at,
    fraud_score, billing_reference, retry_counter
        ↓ serialize tự động
Public GET /orders/{id}
~~~

Ngay cả khi framework sinh OpenAPI hoàn toàn “đúng code”, public contract có thể rò field nhạy cảm, coupling với schema DB và thay đổi không cần thiết khi refactor. Cần DTO/representation model riêng và field-level permissions.

### 8.3. Từ code-first vẫn có thể review spec trước khi publish

Một quy trình trưởng thành:

~~~text
Code PR
  -> generated openapi.json (deterministic)
  -> lint + compatibility diff
  -> consumer/security review
  -> contract tests
  -> merge + release spec đúng version server
~~~

Điểm quan trọng là **review output API contract**, không chỉ tin framework.

## 9. Source of truth: chính xác cái gì được quyền quyết định contract?

**Source of truth** không nên là khẩu hiệu mơ hồ “spec là đúng” hoặc “code là đúng”. Cần chỉ rõ artifact nào có thẩm quyền cho mỗi loại thông tin, cách thay đổi và gate tự động.

### 9.1. Design-first với spec được quản lý

~~~text
api/orders/openapi.yaml
         ↓
lint, review, diff, mock
         ↓
generated server interfaces / SDK types
         ↓
implementation + contract tests
         ↓
published spec version
~~~

Spec là **contract được xét duyệt**; code phải phù hợp. Nhưng những quy tắc runtime không diễn đạt bằng OpenAPI vẫn cần source riêng, tests và domain policies.

### 9.2. Code-first với generated spec được quản lý

~~~text
src/controllers + DTO annotations + policy metadata
         ↓
build/generate OpenAPI
         ↓
review generated diff + lint
         ↓
publish immutable spec artifact
         ↓
consumer SDK / portal / conformance tests
~~~

Code và annotations là **nguồn tạo spec**, nhưng bản generated spec đã publish là **lời hứa đối với consumer**. Thay đổi code không được âm thầm phá lời hứa ấy.

### 9.3. Tránh hai bản hợp đồng do hai phía sửa độc lập

Nếu team vừa sửa **openapi.yaml** bằng tay vừa để framework overwrite generated file từ code, khả năng drift cao:

~~~text
Spec yêu cầu externalOrderId
Code DTO đổi thành clientOrderId
Generator overwrite spec
Client SDK cũ vẫn gửi externalOrderId
    -> integration break
~~~

Chọn luồng chỉnh sửa có một nguồn thẩm quyền hoặc định nghĩa rõ cách hai nguồn được reconciled, ai review và test gì.

### 9.4. Source of truth theo loại thông tin

| Thông tin | Source of truth ví dụ | Cần kiểm tra |
| --- | --- | --- |
| Wire schema/routes | OpenAPI được duyệt hoặc code-generated spec được kiểm soát | Diff/conformance |
| Business state machine | Domain design + tests | Integration tests |
| Authorization per tenant | Security policy + implementation | Negative/security tests |
| Performance SLO | Service contract/ops policy | Load tests/telemetry |
| Idempotency semantics | API contract prose + operation store | Retry/failure tests |
| Deprecation timeline | Product/API lifecycle policy | Release governance |
| SDK compatibility | Public spec + compatibility tests | Consumer builds |
| Runtime availability | Observability/SRE | SLO monitoring |

Không phải mọi aspect đều có thể sinh tự động từ annotations hoặc OpenAPI YAML.

## 10. Ai là consumer và khi nào cần họ tham gia?

Một API có thể có **consumer trong cùng team**, team khác, mobile app, đối tác bên ngoài hoặc hệ thống chạy phiên bản cũ nhiều năm.

### 10.1. API chỉ có một caller trong cùng codebase

Code-first có thể rất hiệu quả: cùng nhóm sở hữu cả caller và server, có thể deploy synchronized changes, CI integration tests. Dù vậy, một interface đã deploy vẫn là contract và cần đảm bảo backward compatibility trong thời gian rollout không đồng bộ.

### 10.2. Nhiều teams deploy độc lập

Design-first có lợi ở việc consumer review sớm các phần **khó sửa sau khi phát hành**: naming, defaults, required fields, errors, pagination, auth scopes. Code-first vẫn khả thi nếu generated spec được review trước mỗi thay đổi breaking và consumer có thời gian thích ứng.

### 10.3. External partner API

Đối tác thường có vòng phát triển, môi trường test và lịch release riêng. Hợp đồng cần **ổn định và được công bố có phiên bản**. Với kiểu này, contract-first/design-first hoặc code-first có governance chặt thường tốt hơn “code chạy rồi gửi swagger URL sau”.

### 10.4. API versioning đã có hàng nghìn clients

Chi phí thay đổi required fields, status codes, sorting, IDs và auth có thể lớn hơn chi phí review design. Ưu tiên compatibility tests, deprecation policy và consumer communication dù bắt đầu từ cách nào.

### 10.5. Consumer-driven contracts

**Consumer-driven contract testing** cho phép consumer mô tả những tương tác họ dựa vào và provider chạy verify. Nó **không thay thế** một public OpenAPI đầy đủ hoặc security review, nhưng giúp kiểm tra có consumer cụ thể bị ảnh hưởng bởi thay đổi không.

## 11. Chi phí thay đổi: sửa một bản spec và sửa một client đã deploy

Thời điểm phát hiện bất đồng quyết định chi phí.

~~~text
Thiết kế: đổi tên field trong spec draft
  -> sửa examples/mock/tests chưa phụ thuộc production

Sau phát hành: đổi tên field public
  -> SDKs, clients, docs, stored requests,
     monitoring, deprecation, migration và hỗ trợ
~~~

### 11.1. Design-first tối ưu điều gì?

Giảm chi phí **đổi wire contract muộn** bằng việc thảo luận sớm. Đó là lợi ích rõ khi API phụ thuộc nhiều consumers và thay đổi sẽ lan rộng.

### 11.2. Code-first tối ưu điều gì?

Giảm thời gian từ ý tưởng đến **prototype chạy thực**, giúp kiểm chứng domain và khả năng triển khai, nhất là khi yêu cầu chưa rõ. Nhưng cần chốt contract trước khi consumer dựa vào prototype như một giao diện ổn định.

### 11.3. Đừng “đóng băng” thiết kế quá sớm

Design-first quá nặng quy trình có thể tạo đặc tả dài nhưng ít kiểm chứng, dẫn tới overdesign. Dùng **timeboxed design**, POC/vertical slice cho các điểm chưa chắc (payment, consistency, search), rồi review lại contract.

### 11.4. Đừng publish prototype như API ổn định không thông báo

Một code-first spike có thể dùng model nội bộ, default status 200, lỗi HTML hoặc nullability thiếu rõ. Nếu client kết nối rồi phụ thuộc vào đó, những lựa chọn tạm trở thành de facto contract. Nên phân biệt **experimental/internal** với **stable/published** bằng versioning và communication.

## 12. Testing và CI: làm sao bảo đảm spec với code không lệch?

Một tài liệu đúng syntax nhưng server trả khác response là **contract drift**. Cần thử từ nhiều hướng.

### 12.1. Kiểm tra specification tĩnh

Ví dụ pipeline:

~~~text
parse openapi.yaml
validate against OpenAPI 3.1
lint operationId, descriptions, security, responses, examples
check $ref resolution
compare compatibility vs last public release
generate docs/SDK types nếu cần
~~~

Một spec parse YAML thành công **không có nghĩa** hợp lệ với OpenAPI; một spec OpenAPI hợp lệ **không có nghĩa** business semantics hợp lý.

### 12.2. Request schema conformance

Gửi request hợp lệ/không hợp lệ, kiểm tra server trả đúng success hoặc validation error. Test nên thử thiếu required field, sai type, chuỗi rỗng, unknown enum, array empty, null, số nguyên quá lớn và content types sai.

### 12.3. Response conformance

Backend chạy thật phải trả response thỏa schema đã publish ở từng status/Content-Type:

~~~text
POST /orders -> 201
- Header Location phù hợp?
- Content-Type application/json?
- Có id, status, externalOrderId?
- items là array đúng shape?
- Không có field nội bộ nhạy cảm?
~~~

**Không chỉ test happy-path 200/201**. Các 401/403/409/422/429/503 cũng là một phần contract.

### 12.4. Semantic conformance

Schema không bảo vệ mọi quy tắc:

~~~text
Given: cùng Idempotency-Key + cùng payload
When: retry POST sau timeout
Then: không tạo hai đơn riêng cho cùng intent

Given: tenant A và B
When: B GET order của A
Then: không trả dữ liệu của A

Given: quantity=0
Then: reject theo validation contract
~~~

### 12.5. Compatibility diff

Một CI job so public API spec mới với bản đã publish trước, phát hiện:

- Xóa path/operation.
- Đổi field từ optional thành required.
- Đổi kiểu dữ liệu, enum, nullability hoặc response status.
- Thay auth scopes/required credentials.
- Thay default/pagination/error semantics.

Diff tự động không thể quyết định mọi breaking change. Ví dụ thay ordering mặc định, side-effect hoặc idempotency semantics có thể không xuất hiện trong schema diff.

### 12.6. Test generator output không phải nguồn sự thật tuyệt đối

Nếu cả SDK và server được sinh từ cùng một **spec sai**, chúng có thể đồng ý về shape nhưng sai so với nghiệp vụ hoặc quy định bên ngoài. Cần review domain và test hành vi độc lập, không chỉ kiểm tra “hai phía biên dịch”.

### 12.7. Triển khai contract gates trong cả hai workflow

| Gate | Design-first | Code-first |
| --- | --- | --- |
| Schema validity | Lint spec PR | Lint generated spec |
| Consumer review | Trước implementation | Trước merge/release generated changes |
| Compatibility | Diff spec PR | Diff generated spec trong code PR |
| Conformance | Implement phải khớp spec | Server phải khớp generated/published spec |
| Security | Review contract + runtime | Review annotations/spec + runtime |
| Documentation | Sinh docs từ approved spec | Sinh docs từ reviewed generated spec |
| Release | Pin spec version và server release | Pin generated spec artifact và server release |

## 13. Các quyết định không thể giao hoàn toàn cho code generator

### 13.1. HTTP semantics

Nếu framework default trả **200 OK** cho POST tạo đơn, code-first generator có thể mô tả 200 đúng theo code. Nhưng nếu hợp đồng nghiệp vụ muốn biểu diễn một resource mới và cung cấp Location, cần chủ đích chọn **201 Created** (hoặc lý do khác) thay vì mặc định framework.

### 13.2. Error taxonomy

Một exception có thể bị framework tự biến thành HTML 500 hoặc JSON không nhất quán. Contract cần phân biệt 400, 401, 403, 404, 409, 415, 422, 429 và 5xx theo ngữ nghĩa. Generator không suy ra taxonomy nghiệp vụ chỉ từ kiểu exception.

### 13.3. Idempotency và retries

**POST** không mặc nhiên idempotent, còn **PUT** idempotent theo intended effect không thay thế concurrency protection. Những chính sách như **Idempotency-Key**, duplicate detection, retry sau timeout và committed-but-response-lost phải được định nghĩa/test.

### 13.4. Authentication vs authorization

Khai báo bearer auth không tự enforce quyền trên từng tenant và từng resource. Code-first annotations có thể biểu diễn scopes, nhưng runtime phải kiểm tra token audience/time và authorization; design-first cũng vậy.

### 13.5. Performance, pagination và quotas

Schema pageSize maximum không tự enforce DB query cost, default sort stability, cursor consistency hay rate limits. Phải có runtime code, load tests và operational policies.

### 13.6. Data semantics và compatibility

**null vs missing**, int64 trên JavaScript, decimal money, time zone UTC, enum mở/ràng buộc và partial update semantics đều cần quyết định API contract. Generator có thể suy ra sai nếu type system backend khác JSON/wire semantics.

## 14. Mô hình hybrid: thống nhất contract trước release, code và spec cùng phản hồi

Trong nhiều dự án, lựa chọn tốt nhất không phải “một bên thắng”, mà là kết hợp điểm mạnh:

~~~mermaid
flowchart TD
    A["User story / consumer use case"] --> B["Draft contract + sample requests"]
    B --> C["POC một vertical slice bằng code"]
    C --> D["Điều chỉnh spec theo thực nghiệm"]
    D --> E{"Review consumer/security/ops"}
    E -->|Chưa đạt| B
    E -->|Đồng thuận| F["Approve contract milestone"]
    F --> G["Implement + generate artifacts"]
    G --> H["Conformance + compatibility + integration tests"]
    H --> I["Release cùng spec, SDK, migration notes"]
    I --> J["Observe và đề xuất contract changes có phiên bản"]
~~~

### 14.1. Design-first ở mức quyết định khó đảo ngược

Tên resource, semantics của method, error contract, identifier, pagination, security scopes, phiên bản và data types nên có **consumer review sớm**. Đây là các quyết định có chi phí thay đổi cao sau khi phát hành.

### 14.2. Code-first ở mức prototype để giảm bất định

Nếu chưa biết backend có thể lọc danh sách trong p95 200 ms hoặc transactional outbox có cần thiết không, team có thể viết **spike nhỏ** để kiểm chứng trước khi chốt hợp đồng. Kết quả POC quay lại cải thiện design.

### 14.3. Giữ một workflow duy nhất cho mỗi artifact

Có thể cho phép cả spec edits và code experiments, nhưng tới khi release cần rõ:

- Bản spec nào đã **được phê duyệt**?
- Generator chạy từ nguồn nào?
- Ai chịu trách nhiệm sửa khi code lệch spec?
- CI có fail khi contract đã publish bị phá không?
- SDK/docs/mocks lấy từ artifact đã được versioned hay lấy runtime endpoint bất định?

Không để “hybrid” trở thành **hai nguồn sự thật mâu thuẫn**.

### 14.4. Contract freeze không đồng nghĩa ngừng thay đổi vĩnh viễn

Freeze là thời điểm mọi thay đổi **phải qua quy trình compatibility/review**. Một API vẫn có thể bổ sung endpoint, field tùy chọn và deprecate tính năng theo chính sách phát hành.

## 15. Tổ chức source control và pull request review

### 15.1. Design-first: spec PR trước implementation PR

Một luồng minh họa:

~~~text
Branch feature/order-create
  1. openapi.yaml + examples + semantic rules
  2. Spec lint, schema checks, mock tests
  3. Consumer/security/domain sign-off
  4. Implement handler+service+storage
  5. Contract/integration tests verify behavior
  6. Publish frozen versioned spec+docs+SDK
~~~

Cần tránh spec PR bị merge rồi nằm đó nhiều tháng không được triển khai, đặc biệt nếu public portal vô tình công bố tính năng chưa có. Có thể phân biệt **draft/approved/implemented/released** trong lifecycle.

### 15.2. Code-first: review generated diff cùng code PR

~~~text
Branch feature/order-create
  1. Change controller+DTO+validators
  2. Run tests
  3. Generate OpenAPI snapshot deterministically
  4. Compare with last published version
  5. Review generated diff + consumer/security sign-off
  6. Publish artifact cùng build/deployment
~~~

Nếu generated spec được commit, CI có thể re-generate và fail khi diff bất ngờ, tránh developer quên cập nhật. Nếu không commit, phải lưu **immutable generated artifact** trong build/release và tạo diff đáng tin với bản publish trước đó.

### 15.3. Không tạo hai bản “mới nhất” khác nhau

Một lỗi phổ biến:

~~~text
Public portal: openapi.yaml từ nhánh main hôm qua
SDK: generated spec từ build hôm nay
Server: deployment release tuần trước
~~~

Client nhìn thấy field mới nhưng production chưa hỗ trợ. Nên ghép artifact theo version/deployment stage: **spec v1.4 ↔ server release x ↔ SDK generated từ spec v1.4**, với compatibility policy rõ.

### 15.4. Trạng thái của hợp đồng cần có nghĩa

Ví dụ:

| Trạng thái | Ý nghĩa | Có nên đưa consumer production vào dùng? |
| --- | --- | --- |
| Draft | Đang thảo luận, chưa chốt | Không |
| Approved | Đã đồng thuận thiết kế | Không mặc định, chưa triển khai |
| Implemented | Server đã hiện thực và test ở môi trường chỉ định | Theo môi trường và feature rollout |
| Released | Hợp đồng được công bố cho phiên bản API đang vận hành | Có theo entitlement/availability |
| Deprecated | Vẫn hỗ trợ nhưng có kế hoạch chuyển đổi | Có, cần migration |
| Retired | Không còn được hỗ trợ | Không |

Lưu ý lifecycle ví dụ không phải enum bắt buộc của OpenAPI; có thể do quy trình quản trị của tổ chức định nghĩa.

## 16. Code generation: công cụ giảm thao tác, không phải chứng nhận chất lượng

### 16.1. Design-first có thể sinh gì?

Từ OpenAPI được duyệt, tooling có thể tạo:

- Interface/server stubs và typed request/response models.
- Client SDK cho các ngôn ngữ được hỗ trợ.
- Documentation/interactive API portal.
- Mock responses.
- Schema validation hoặc contract-test scaffolding.

Điều đó giúp tránh lặp tay cấu trúc. Nhưng server stub sinh ra **chưa có business logic**, và SDK generated chưa biết user authorization hay retry safety nếu contract không mô tả đủ.

### 16.2. Code-first có thể sinh gì?

Từ controller/model:

- OpenAPI JSON/YAML.
- SDK và docs từ generated OpenAPI.
- Schema types, test scaffolds, endpoint inventory.
- Snapshot dùng để kiểm tra thay đổi API giữa các builds.

Cần kiểm soát version tooling để output **deterministic**; nếu thứ tự fields hoặc generated IDs đổi ngẫu nhiên, diff noise làm reviewer khó thấy breaking change thực.

### 16.3. Generated code có thể cần lớp adapter

Không nên sửa tay code generated rồi mất khi chạy generator lần sau. Tốt hơn:

~~~text
Generated interfaces/types (không sửa trực tiếp)
          ↓
Thin adapter/controller
          ↓
Domain service
          ↓
Infrastructure
~~~

Đối với client, có thể bọc SDK generated bằng lớp phù hợp policy retry, auth refresh, error mapping và observability. **Generator không tự quyết định các quy tắc vận hành nhạy cảm**.

### 16.4. Hạn chế do ngôn ngữ đích

OpenAPI 3.1 dùng JSON Schema dialect; một số generators/tooling hỗ trợ đầy đủ khác nhau với **nullable union types, oneOf/anyOf, discriminator, additionalProperties, format, precision**. Một spec hợp lệ có thể sinh SDK chưa chính xác cho một ngôn ngữ cụ thể.

Cần thử build và runtime serialization bằng **ngôn ngữ client mục tiêu**, thay vì chỉ kiểm tra YAML parse.

### 16.5. Lock version generator

Một bản generator mới có thể thay:

- Data type mapping.
- Optional vs nullable behavior.
- Exception hierarchy.
- Operation naming.
- HTTP client/retry defaults.

Nên pin generator version và so output diff trong CI như một thay đổi công nghệ có kiểm soát.

## 17. Mock API: song song phát triển nhưng không làm giả sự thật

### 17.1. Mock hữu ích trong design-first

Khi backend chưa sẵn sàng, client có thể dựa vào spec để gửi:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Accept: application/json
~~~

Mock trả ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_42",
  "externalOrderId": "P-42",
  "status": "CREATED",
  "currency": "VND",
  "items": [{"sku":"p01","quantity":2}]
}
~~~

Nhóm có thể kiểm tra UI và client serializers, cùng lúc backend phát triển.

### 17.2. Mock không chứng minh quy tắc business

Một mock dựa trên ví dụ cố định có thể luôn trả 200 dù:

- Token sai audience.
- Tenant không có quyền.
- SKU hết hàng.
- Idempotency-Key bị dùng lại với payload khác.
- Downstream payment timeout.
- Request quá rate limit.

Mock phù hợp cho **shape và luồng UX ban đầu**, không thay thế integration/contract/security/load tests ở server thật.

### 17.3. Mock drift

Nếu mock dùng version spec chưa released mà SDK cài version khác, consumer có thể “pass mock” rồi fail production. Nên pin mock đến **cùng approved contract artifact** mà consumer được phép dùng, và hiển thị rõ môi trường/feature flags.

### 17.4. Dùng mock response examples có nhãn rõ

Không ghi giá trị ví dụ như **id=ord_42** thành invariant. Client phải chấp nhận ID hợp lệ khác; code generation và tests không nên hard-code toàn bộ dữ liệu mock trừ khi đang thử mẫu cụ thể.

## 18. Governance: những thay đổi nào cần review?

Một API chưa có nhiều consumers vẫn có thể cần governance nhẹ: review trong cùng team, CI gates. API external hoặc multi-team thường cần quy trình rõ hơn.

### 18.1. Review checklist cho contract mới

- Endpoint đúng resource và HTTP method?
- Entity/DTO có rò nội bộ?
- Data fields, nullability, requiredness và constraints rõ?
- Các request/response examples có đúng schema?
- Success 200/201/202/204 và Location phù hợp?
- Authentication, scopes, tenant isolation và field-level permissions?
- Error statuses, Problem Details và code máy đọc được?
- Retry/idempotency/timeout?
- Pagination/filtering/sorting và giới hạn payload?
- Backward compatibility và migration cho clients cũ?
- Performance, observability, rate/quota?
- Bản dịch/docs cho đối tác có giữ đúng semantics?

### 18.2. Review roles

| Vai trò | Kiểm tra trọng tâm |
| --- | --- |
| API owner/product | Use case, business rules, contract stability |
| Provider engineer | Khả năng triển khai, hiệu năng, storage behavior |
| Consumer engineer | Naming, error handling, SDK, workflow integration |
| Security reviewer | Authn/authz, PII, secrets, abuse protection |
| QA/contract owner | Negative tests, schema/rules conformance |
| Platform/SRE | Capacity, rate limits, latency, reliability, docs publication |

Không cần họp 6 bên cho mỗi typo. Có thể áp phân loại thay đổi và tự động gates; nhưng **thay đổi public semantics** cần người chịu trách nhiệm rõ.

### 18.3. Contract review không được trở thành quyền phủ quyết vô căn cứ

Một quy trình quá nặng tạo bottleneck: design-first bị kéo dài, team tìm cách bypass để ship. Nên xác định SLA review, templates, API style guide, auto lint, tiêu chí breaking change và cách escalation hợp lý.

### 18.4. Cần ownership sau release

Ai sửa tài liệu khi backend đổi? Ai xử lý lỗi contract test? Ai quyết định deprecation? Ai cập nhật SDK? Nếu “mọi người đều chịu trách nhiệm”, khả năng cao chẳng ai thực hiện đủ. Ghi rõ **owner của contract, implementation và release artifacts**.

## 19. Compatibility: thay đổi nào dễ phá client?

Compatibility không chỉ là file OpenAPI mới có parse được không. Cần xem từ phía **consumer đang chạy**.

### 19.1. Ví dụ các thay đổi thường nguy hiểm

| Thay đổi | Vì sao có thể breaking? |
| --- | --- |
| Xóa route hoặc HTTP method | Client cũ nhận 404/405 |
| Đổi tên field public | Client không đọc được dữ liệu cũ |
| Optional → required trong request | Request client cũ bị từ chối |
| String → integer | Serialization/parsing đổi |
| Enum đóng thêm giá trị bất ngờ | Client dùng exhaustive switch có thể lỗi |
| Response field bắt buộc bị xóa | Typed clients có thể fail |
| Đổi default pagination/sorting | Hành vi đồng bộ dữ liệu thay |
| Đổi 201 thành 202 async | Client không còn nhận resource ngay |
| Thêm scope bắt buộc | Credential cũ thiếu quyền |
| Thay error semantics | Retry/error recovery có thể sai |
| Thay idempotency behavior | Nguy cơ duplicate/charge trùng |
| Giảm rate limit rất nhiều | Client không hoàn thành trong deadline |

**Không có thuật toán schema diff nào tự phát hiện toàn bộ thay đổi hành vi**.

### 19.2. Thêm optional response field có luôn an toàn?

Thường là thay đổi hướng tương thích, nhưng vẫn có client parse JSON theo chế độ **reject unknown fields**. Nếu hợp đồng đã hứa response extensible, client nên bỏ qua fields không biết theo quy tắc đã công bố; nhưng không mặc định mọi đối tác hiện có đều làm vậy.

### 19.3. Thêm enum value có thể phá SDK

Nếu generated client dùng enum đóng và deserializer không chấp nhận giá trị mới, bổ sung enum trong response có thể breaking. Contract nên xác định enum mở/đóng hoặc **unknown value fallback** nếu nghiệp vụ có khả năng thêm trạng thái.

### 19.4. Nullability/requiredness không thể sửa bừa

Ví dụ trước:

~~~json
{
  "id": "ord_42",
  "note": "Giao đầu giờ"
}
~~~

Sau đổi:

~~~json
{
  "id": "ord_42",
  "note": null
}
~~~

Nếu SDK dùng **note: string** không nullable, ứng dụng có thể lỗi. **Field vắng mặt**, **null** và **chuỗi rỗng** không đồng nghĩa. Design-first buộc bàn sớm; code-first cần kiểm tra mapping từ nullable types.

### 19.5. Cần semantic versioning hay path versioning?

Một public API có thể version theo **URI (/v1)**, media type, header hoặc artifact release. Version semantic (major/minor/patch) có thể dùng cho **spec/SDK**, không nhất thiết phản ánh chính xác version HTTP endpoint.

Điều quan trọng là **quy tắc deprecation/compatibility** được công bố và phù hợp cách client deploy. Tránh tuyên bố tăng minor luôn non-breaking nếu thực tế đổi behavior client dựa vào.

### 19.6. Compatibility checks trong design-first và code-first

**Design-first:** diff spec PR với bản public trước, bắt breaking trước implement.

**Code-first:** generate spec từ code PR rồi diff trước merge/release.

Cả hai cần tests về **behavior không thể hiện trong schema** và migration/deprecation khi không thể tránh breaking change.

## 20. Error contract và security không nên bị mặc định hóa

### 20.1. Dùng cùng một vấn đề để so hai workflow

Giả sử POST /orders nhận payload hợp lệ về JSON nhưng **currency=EUR** không được hỗ trợ:

~~~json
{
  "externalOrderId": "P-42",
  "currency": "EUR",
  "items": [{"sku":"p01","quantity":2}]
}
~~~

Design-first có thể định nghĩa rõ schema enum VND/USD và lỗi validation. Code-first có thể dựa framework enum validation. Nhưng **status và error body** phải được thống nhất, ví dụ:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Dữ liệu đơn hàng không hợp lệ",
  "status": 422,
  "code": "INVALID_CURRENCY",
  "errors": [
    {"path": "/currency", "reason": "UNSUPPORTED_VALUE"}
  ]
}
~~~

Trong contract ví dụ, **errors** và **code** là extensions của RFC 9457, cần docs riêng. Không tự coi mọi validation error phải là 422; có API dùng 400 theo convention. Điều quan trọng là **nhất quán, có căn cứ và client xử lý được**.

### 20.2. Authentication vs authorization

Một OpenAPI security scheme giúp mô tả credential, nhưng không tự đảm bảo:

~~~text
Token được ký đúng, còn hạn, issuer/audience phù hợp
                 +
Scope orders:read
                 +
Tenant/ownership cho orderId cụ thể
~~~

Cần runtime authn/authz và security integration tests dù spec bắt đầu từ đâu.

### 20.3. Không publish secrets trong examples

Một ví dụ đúng nên ghi:

~~~http
Authorization: Bearer <access-token>
~~~

không commit token thật, client secret, private key hay API key của staging/production. Mock data cũng không nên chứa email/địa chỉ thật nếu không được phép.

### 20.4. Các rủi ro security từ code-first

- Framework tự serialize field nội bộ nhạy cảm.
- Auth annotation quên ở route mới.
- Spec thiếu security requirements dù handler yêu cầu.
- Response lỗi tiết lộ stack trace.
- Default CORS/redirect/cookie policies không được review.

### 20.5. Các rủi ro security từ design-first

- Spec ghi yêu cầu OAuth scope nhưng implementation không enforce.
- Mock cho phép mọi request làm nhóm consumer tưởng đã có quyền.
- Error/authorization semantics đẹp trên giấy nhưng khác deployment gateway.
- Quyết định data residency/PII không được kiểm chứng khi backend thật implement.

**Spec review + code review + runtime security tests** là bộ ba bổ sung nhau.

## 21. Tài liệu hướng dẫn tích hợp còn phải đi xa hơn OpenAPI

Một API portal tốt cho đối tác nên bao gồm:

1. **Quickstart:** lấy credential trong sandbox, gọi endpoint đơn giản.
2. **Authentication:** grant, token lifetime, scopes, audience và secret handling.
3. **Use cases:** tạo đơn → đọc trạng thái → cập nhật/hủy.
4. **Request/response examples** cho thành công và lỗi.
5. **Errors:** HTTP status, Problem Details, retry behavior.
6. **Pagination/filtering:** thứ tự, cursor và độ ổn định dữ liệu.
7. **Idempotency:** key scope, lifetime, duplicate handling.
8. **Reliability:** timeouts, 429/503, Retry-After, async polling.
9. **Security:** dữ liệu nhạy cảm, tenancy và audit.
10. **Versioning/deprecation:** notice và thời gian migration.
11. **Changelog:** sự khác biệt giữa các phiên bản.
12. **SDKs:** ngôn ngữ, generator/runtime version và mẫu lỗi.
13. **Test/sandbox:** mock khác thật ở điểm nào.
14. **Support:** correlation/requestId và quy trình báo lỗi.

OpenAPI có thể tạo trang reference rất hữu ích, nhưng **reference không tự thay bài hướng dẫn workflow hoặc troubleshooting**.

### 21.1. Design-first nên viết docs ngay trong giai đoạn thiết kế

Mô tả intent của từng endpoint trong **description**, examples và semantic notes để reviewer phát hiện mơ hồ. Điều đó cũng giúp viết docs hướng dẫn ngay khi consumer chuẩn bị code.

### 21.2. Code-first nên bổ sung docs mà generator không suy được

Dùng descriptions, annotations, examples và standalone guides có version, không để trang reference chỉ có **POST /v1/orders** và **schema object** thiếu bối cảnh.

### 21.3. Test chất lượng tài liệu

Một người không tham gia dự án có thể thực hiện từ đầu tới cuối hướng dẫn trong sandbox hay không? Nếu phải đọc source code nội bộ mới hiểu scope, lỗi hoặc pagination, tài liệu chưa đủ làm hợp đồng tích hợp.

## 22. Khi API không dùng REST/HTTP request-response

Dù bài tập trung vào OpenAPI cho HTTP API, ý tưởng design-first/code-first có thể áp dụng rộng hơn.

### 22.1. GraphQL

GraphQL có SDL/schema và resolver implementation. Một nhóm có thể thiết kế schema trước resolver hoặc phát triển schema/code song song. Vẫn cần review compatibility, auth field-level, pagination, complexity và errors; **có GraphQL schema không chứng minh runtime behavior**.

### 22.2. gRPC/Protocol Buffers

Protobuf definitions thường là artifact contract rõ ràng, có thể sinh client/server code. Việc quản lý field numbers, reserved fields, backward compatibility và service semantics phải tuân workflow, không chỉ compile .proto.

### 22.3. Event-driven APIs

Một producer phát **OrderCreated** cho consumers có thể design-first bằng schema/event contract hoặc code-first từ event classes. Cần thống nhất event name/version, payload, partition/order, idempotency, delivery semantics, retries và dead-letter handling. **AsyncAPI** có thể giúp mô tả message channels/operations khi phù hợp.

### 22.4. Không áp OpenAPI vào tất cả giao thức

OpenAPI phù hợp nhiều HTTP APIs; không nên dùng nó như mô hình bắt buộc cho gRPC hay mọi event bus. Chọn ngôn ngữ đặc tả phù hợp giao thức rồi giữ tư duy **consumer contract + versioning + conformance testing**.

## 23. Chọn cách tiếp cận theo đặc điểm tổ chức

| Hoàn cảnh | Xu hướng phù hợp | Lý do |
| --- | --- | --- |
| Public API cho nhiều đối tác độc lập | **Design-first hoặc contract-led hybrid** | Cần review semantics sớm, giới hạn breaking change |
| API mới có domain chưa rõ, cần prototype | **Code-first POC rồi contract review** | Kiểm chứng feasibility trước khi chốt |
| API nội bộ cùng team, triển khai đồng bộ | **Code-first có generated spec gates** | Tốc độ iteration và một codebase |
| API giữa nhiều teams có lịch deploy khác nhau | **Design-first/hybrid** | Consumer có thời gian chuẩn bị |
| Tổ chức đã dùng style guide/OpenAPI governance | **Design-first thường thuận** | Công cụ review và policy hỗ trợ sẵn |
| Framework hỗ trợ sinh OpenAPI rất tốt | **Code-first hoặc hybrid** | Giảm metadata duplication |
| Ứng dụng heavily regulated/auditable | **Versioned contract review + traceability** | Cần bằng chứng chấp thuận và kiểm soát thay đổi |
| Legacy API không có đặc tả | **Extract code-first trước, rồi chuẩn hóa** | Lấy baseline thực trước khi redesign |
| SDK dùng nhiều ngôn ngữ | **Spec-driven consumer workflow** | Cần wire contract ổn định cho generators |
| Event-driven với schema registry | **Schema/contract-first khi nhiều consumers** | Tránh producer deploy phá downstream |
| Small experimental feature | **Code-first được, nhưng không publish stable quá sớm** | Tránh quy trình nặng hơn giá trị |
| Monorepo nhưng release không đồng bộ | **Hybrid/contract gate** | Dù cùng repo, client cũ vẫn tồn tại |

### 23.1. “Tốc độ cao” có thể là ngộ nhận

Code-first có thể nhanh ở **ngày đầu** nhưng tốn thời gian sửa clients khi contract đổi bất ngờ. Design-first có thể chậm ở **tuần đầu** nhưng giảm vòng sửa và support sau release. Cần đánh giá **end-to-end lead time tới integration hoàn chỉnh**, không chỉ thời gian tạo endpoint đầu tiên.

### 23.2. Ngược lại, “cứ design-first là an toàn” cũng sai

Nếu approval kéo dài mà spec không được validate bằng POC hoặc tests, backend có thể không đáp ứng đúng semantics. Contract-first cần **technical feasibility feedback** sớm, không nên trở thành bước giấy tờ tách khỏi implementation.

### 23.3. Kỹ năng và tooling quyết định chi phí

Một team có linter, review template, mocks, CI diff và conformance tests có thể làm design-first nhẹ nhàng. Một team chỉ biết annotations có thể code-first nhanh hơn, nhưng cần đầu tư generated-spec review để tránh public drift. Chọn theo năng lực hiện tại và kế hoạch nâng trưởng thành.

## 24. Quy trình hybrid gợi ý cho Orders API có nhiều đối tác

Một flow có thể triển khai trong 4 pha; mỗi pha có tiêu chí đầu ra cụ thể, không phải “thiết kế vô hạn rồi code”.

### 24.1. Pha A — Discovery và contract draft

~~~text
Input:
  Use cases, consumers, dữ liệu, SLO, security constraints

Output:
  Operations: POST /orders, GET /orders/{id}
  Wire models + validation
  HTTP semantics + error taxonomy
  Auth scopes, tenant boundaries
  Idempotency/retry policy
  Examples, unresolved questions
~~~

**Completion criterion:** consumer biết họ cần gửi gì và có thể xử lý success/error ra sao; backend chỉ ra được điểm còn bất định.

### 24.2. Pha B — Thử nghiệm điểm khó

~~~text
POC:
  Conditional insert/upsert business key
  Duplicate request và concurrency
  Location header sau 201
  Token scopes, tenant isolation
  Latency/DB load cho query chính
~~~

**Completion criterion:** không còn giả định rủi ro cao mà không có bằng chứng. Nếu POC làm thay semantics, cập nhật và review contract trước khi khóa.

### 24.3. Pha C — Implementation song song

- Backend implement models/handlers/storage đúng approved spec.
- Consumer dùng mocks/types/SDK trên spec version đã duyệt.
- Provider dựng contract tests và negative tests.
- Docs writer tạo quickstart và troubleshooting theo examples.
- Security/ops kiểm tra auth, rate limits, timeouts và telemetry.

**Completion criterion:** cả provider và ít nhất một reference consumer chạy được end-to-end trên test environment.

### 24.4. Pha D — Release và lifecycle

~~~text
1. Diff với public contract trước đó
2. Run conformance, integration, security tests
3. Publish spec+docs+SDK cùng version/build
4. Deploy server với compatibility window phù hợp
5. Monitor requests/errors/latency/consumer issues
6. Ghi changelog, deprecation và migration khi cần
~~~

**Completion criterion:** consumer có thể tìm đúng **đặc tả tương ứng version đang chạy**, và issue được truy về contract/test/release owner.

## 25. CI pipeline: cùng đích kiểm soát contract, khác điểm bắt đầu

Một hệ thống chưa đủ tin cậy nếu chỉ có một file YAML parse được, hay một annotation có thể sinh Swagger UI. CI cần chứng minh **artifact sắp phát hành phù hợp với lời hứa public**.

### 25.1. Pipeline design-first

~~~yaml
# Pseudocode CI minh họa, không phải cú pháp của một provider cụ thể.
pull_request:
  files: [api/orders/openapi.yaml, docs/orders]
steps:
  - name: Parse and validate OpenAPI
    action: validate_oas
  - name: Check style and examples
    action: lint_and_test_examples
  - name: Compare against last public contract
    action: breaking_change_diff
  - name: Review by consumers and API owner
    action: enforce_contract_approval
  - name: Generate mock and client types
    action: generate_from_approved_spec
  - name: Test implementation conformance
    action: test_staging_when_ready
~~~

Ở spec PR đầu tiên có thể chưa có backend để test staging. Nhưng **trước release**, conformance phải được kiểm tra trên implementation thực. Các action chỉ là nhãn trách nhiệm, không phải lệnh cụ thể có thể chạy ngay.

### 25.2. Pipeline code-first

~~~yaml
# Pseudocode CI minh họa, không phải config trực tiếp chạy được.
pull_request:
  files: [src/controllers, src/models, api-metadata]
steps:
  - name: Build and unit test
    action: build_server
  - name: Generate contract deterministically
    action: generate_openapi
  - name: Validate generated contract
    action: validate_oas_and_examples
  - name: Compare against last public contract
    action: breaking_change_diff
  - name: Review generated API surface
    action: enforce_contract_approval
  - name: Test actual HTTP behavior
    action: provider_conformance_tests
  - name: Publish artifact with server release
    action: versioned_release
~~~

**Generated spec diff phải được review**, vì server code có thể thay contract ngoài ý muốn khi đổi DTO, annotations hoặc default framework.

### 25.3. Đừng so sánh với sai baseline

Nếu dùng bản OpenAPI sinh từ **code trong PR** làm baseline cho chính bản OpenAPI cũng sinh từ PR, diff sẽ không phát hiện breaking change. Hãy so với **contract của phiên bản đã công bố cho consumers**.

### 25.4. Generation cần deterministic

Pin generator version và dependency. Cùng source + cùng generator nên tạo artifact tương đương về semantics. Có thể chuẩn hóa thứ tự không có ý nghĩa để giảm diff noise, nhưng không được loại bỏ thay đổi **required/nullable/enum, HTTP status hoặc parameter location**.

### 25.5. Ghép spec, docs, SDK và server theo release

Một release cần ghi rõ: OpenAPI artifact nào mô tả server version nào, SDK nào được generate từ spec nào, và feature nào chưa rollout. **Public portal không nên tự lấy spec từ nhánh main chưa deploy rồi trình bày như API production.**

## 26. Các anti-pattern và quyết định dễ sai

| Anti-pattern | Biểu hiện | Cách khắc phục |
| --- | --- | --- |
| Design-first thành tài liệu trưng bày | YAML đẹp, backend trả sai | Runtime conformance tests |
| Code-first không review contract | Refactor DTO phá SDK | Generated-spec diff + approval |
| Hai sources cùng chỉnh tay | Spec/annotations mâu thuẫn | Source of truth và generation direction |
| Overdesign trước khi thử feasibility | Contract không thực thi được | POC/timeboxed design |
| Prototype bị xem là stable | Client phụ thuộc default framework | Experimental lifecycle và freeze policy |
| Chỉ test mock | Mock luôn 200, server lỗi auth | Negative/integration/security tests |
| Generator là bằng chứng chất lượng | SDK compile nhưng runtime sai | Consumer tests + domain validation |
| Chỉ có response 200 trong spec | Client không parse lỗi | Error taxonomy và Problem Details |
| DTO public bằng DB entity | Rò internal fields | Explicit public representation |
| Spec lỗi thời trên portal | Docs không khớp production | Versioned contract artifact |
| Thiếu owner | Không ai sửa drift | Contract ownership rõ |
| Không test nullable/enum | Mobile SDK fail | Cross-language compatibility tests |
| Chỉ diff schema | Đổi sorting/idempotency bị bỏ sót | Semantic regression tests |
| Thay auth scope đột ngột | Client credential cũ fail | Security compatibility review |
| Mọi change đều phải họp lớn | Team bypass governance | Risk-based review và automation |
| Tài liệu chứa token thật | Credential leakage | Placeholders + secret scanning |
| Thiếu migration plan | Đối tác cần sửa gấp | Deprecation/transition window |
| Mọi POST đều tự retry | Trùng đơn/thanh toán | Idempotency contract rõ |
| Quyền chỉ nằm trên giấy | Spec có scope, backend bỏ check | Authn/authz runtime tests |
| Không version generator | Output mapping thay đột ngột | Pin toolchain và diff |

### 26.1. Refactor code có thể là breaking change public

Giả sử public request cũ:

~~~json
{
  "externalOrderId": "P-42",
  "items": [{"sku":"p01","quantity":2}]
}
~~~

Backend đổi field model từ **externalOrderId** thành **clientOrderId**, và generator tạo spec với required field mới. Client cũ tiếp tục gửi externalOrderId và có thể bị từ chối.

- **Design-first:** Spec PR sẽ thể hiện đổi public field và được review trước code.
- **Code-first:** Generated spec diff cần chặn hoặc yêu cầu migration trước merge.
- **Cả hai:** Có thể refactor tên nội bộ nhưng giữ public wire contract cũ bằng DTO mapping.

### 26.2. Breaking change không phải lúc nào cũng hiện trong spec diff

Backend giữ nguyên endpoint **GET /v1/orders**, nhưng thay default sorting từ **createdAt DESC** thành **orderId ASC**. OpenAPI schema có thể không thay trong khi consumer dùng cursor/offset có thể bỏ sót hoặc lặp đơn khi đồng bộ.

Cần tài liệu behavioral contract, semantic regression tests và changelog. **Schema compatibility không chứng minh behavioral compatibility.**

### 26.3. Enum trong response cần đánh giá consumer

Nếu response Order.status thêm **ARCHIVED** vào tập **CREATED, CONFIRMED, CANCELLED**, một client có exhaustive switch hoặc deserializer enum đóng có thể lỗi. Cần thống nhất open/closed enum policy, unknown value fallback và rollout.

## 27. Ma trận 55 tình huống kiểm thử contract và workflow

| # | Tình huống | Điều cần xác minh |
| --- | --- | --- |
| 1 | OpenAPI YAML sai cú pháp | Parser báo lỗi trước review |
| 2 | YAML hợp lệ nhưng sai OAS 3.1 | Specification validator fail |
| 3 | $ref trỏ component không có | Build contract fail |
| 4 | Hai operations trùng operationId | Linter phát hiện |
| 5 | Example request không khớp schema | Example validator báo lỗi |
| 6 | 201 response example thiếu field required | Bắt trước publish |
| 7 | Spec nói 201, code trả 200 | Runtime conformance fail |
| 8 | Spec yêu cầu Location, backend không phát | Header conformance fail |
| 9 | Content-Type khác hợp đồng | Test phát hiện mismatch |
| 10 | Request thiếu externalOrderId | Validation đúng |
| 11 | items là array rỗng | Enforce minItems |
| 12 | quantity=0 hoặc âm | Enforce minimum |
| 13 | currency nằm ngoài enum | Error status/code đúng contract |
| 14 | Không rõ null/missing/empty string | Contract rõ và tests phân biệt |
| 15 | int64 lớn vượt JS safe integer | Không mất precision |
| 16 | Decimal money | Không làm tròn sai |
| 17 | Datetime và timezone | Wire semantics ổn định |
| 18 | Unknown field trong request | Behavior theo schema policy |
| 19 | Response field optional chuyển thành required | Đánh giá compatibility |
| 20 | Request field optional chuyển required | Breaking diff bị chặn |
| 21 | Xóa endpoint đang được dùng | Breaking check |
| 22 | Đổi HTTP method | Breaking check |
| 23 | Đổi public parameter location | Breaking check |
| 24 | Đổi default sorting | Semantic regression test |
| 25 | Đổi pagination limit | Behavior/performance review |
| 26 | Đổi 201 sync thành 202 async | Consumer workflow review |
| 27 | Thêm auth scope bắt buộc | Compatibility/security gate |
| 28 | Token sai audience | Runtime reject |
| 29 | Token thiếu scope | Error contract và security test |
| 30 | User sai tenant | Không lộ dữ liệu |
| 31 | Idempotency-Key bị thiếu | Bắt theo hợp đồng |
| 32 | POST retry cùng key/payload | Không tạo trùng business operation |
| 33 | Cùng key, payload khác | Conflict theo policy |
| 34 | 401/403 lỗi trả HTML thay vì Problem Details | Error contract test |
| 35 | 429 do gateway thiếu Retry-After mà docs đã hứa | Gateway conformance |
| 36 | 503 proxy trả body khác spec | SDK fallback an toàn |
| 37 | Code-first generator thiếu response header | Generated-spec review |
| 38 | Code-first DTO expose fraudScore nội bộ | Security/schema review |
| 39 | Design-first spec mô tả field backend chưa hỗ trợ | Conformance test |
| 40 | Mock always-success với invalid token | Không đánh đồng mock và auth test |
| 41 | Portal publish spec trước deployment | Release gate ngăn lệch |
| 42 | SDK generate từ spec chưa phát hành | Version-pinning test |
| 43 | Generator đổi mapping nullable | Snapshot + runtime SDK tests |
| 44 | Client closed enum gặp value mới | Compatibility review |
| 45 | Security annotation thiếu ở route | Spec/code security checks |
| 46 | Spec có scopes nhưng backend không enforce | Runtime authz test |
| 47 | Async 202 job bị fail sau accept | Status polling/error contract |
| 48 | Conditional update stale If-Match | 412 theo contract |
| 49 | Client retry mọi 503 vô hạn | Reliability/retry-budget test |
| 50 | Đổi business rule nhưng không đổi schema | Semantic changelog/test |
| 51 | Consumer-driven contract bản cũ | Provider verification |
| 52 | Deprecated field vẫn có consumer dùng | Telemetry + migration |
| 53 | Rollback server sau spec mới | Compatibility với public artifact |
| 54 | API event producer đổi schema | Consumer/registry compatibility |
| 55 | Error docs thiếu requestId/recovery guidance | Docs review và support flow |

### 27.1. Unit tests chưa đủ

Tests cho schemas và annotations cần kết hợp **request-response conformance**, auth/security, domain integration, concurrency, retries, load testing và quan sát production. Một contract test dùng mock cũng chưa thể chứng minh payment không double charge.

### 27.2. Test với phiên bản client cũ

Nếu app mobile hoặc đối tác dùng SDK v1 đã phát hành, CI không nên chỉ build SDK mới nhất. Kiểm tra các phiên bản đang được cam kết hỗ trợ, đặc biệt với enums, nullability, requiredness và auth scopes.

### 27.3. Contract diff cần có khả năng phân loại rủi ro

Một số thay đổi schema là breaking rõ ràng. Một số cần reviewer phán đoán: field response optional mới, enum mới, sort semantics, error code, quota giảm hay idempotency behavior thay đổi. Không tự gắn “non-breaking” chỉ vì tool trả exit code 0.

## 28. Case study: code-first làm thay đổi contract mà không ai nhận ra

Một API cho 12 đối tác ban đầu chấp nhận:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{
  "externalOrderId": "P-42",
  "items": [{"sku":"p01","quantity":2}]
}
~~~

Backend refactor và generator tự publish spec mới với **clientOrderId** required, **currency** required, response **200 thay cho 201** và lỗi HTML/JSON framework thay vì Problem Details. Không có contract diff, không báo cho đối tác và portal tự động hiển thị bản mới nhất từ nhánh đang phát triển.

### 28.1. Hậu quả

- SDK cũ gửi request hợp lệ theo hợp đồng trước đó nhưng nhận 400/422.
- Một số clients dựa vào 201/Location không hiểu 200.
- Error parser không phân loại được retry/validation.
- Support không biết portal mô tả version đã deploy hay chưa.
- Nhóm nói “generated spec đúng code”, nhưng **không đúng lời hứa public với consumer**.

### 28.2. Vì sao không phải lỗi tất yếu của code-first?

Code-first vẫn ổn nếu có:

1. Generate spec trong mỗi code PR.
2. Diff với public contract baseline.
3. API owner và consumer review.
4. Conformance test cho status, Location và error schema.
5. DTO public tách khỏi DB entities.
6. Deprecation/migration policy trước breaking changes.
7. Publish spec, SDK, docs cùng server release.

### 28.3. Design-first có giải quyết tự động không?

Nếu contract PR đã được review trước, nhóm có thể tránh quyết định thay required field/status tùy tiện. Nhưng backend vẫn có thể implement sai spec nếu không có runtime conformance tests. **Review hợp đồng sớm là lợi thế, không phải chứng chỉ đúng tuyệt đối**.

### 28.4. Lộ trình sửa thực tế

Lấy **contract đã được công bố** làm baseline, thêm compatibility layer giữ public fields cũ, sửa error format, ghép release artifacts, bổ sung CI gates. Nếu không thể giữ semantics cũ, có thông báo, thời gian migration, phiên bản mới và hỗ trợ các consumer đang active.

## 29. Bài tập chọn workflow theo bối cảnh

### 29.1. Dự án A: prototype nội bộ

Một team có một caller, đang thử data model và query performance. Chưa public stable interface.

**Gợi ý:** Code-first spike nhanh, lấy feedback thực từ DB; trước khi caller khác dựa vào API, review generated spec, chốt semantics và triển khai compatibility tests.

### 29.2. Dự án B: 20 đối tác bên ngoài

Nhiều clients triển khai độc lập, chi phí breaking change cao, có yêu cầu audit, security và SDK đa ngôn ngữ.

**Gợi ý:** Design-first/contract-led hybrid; consumer/security review sớm; mock, examples, approved OpenAPI; POC các điểm khó, rồi contract/integration/security tests bắt buộc.

### 29.3. Dự án C: legacy API 5 năm không có tài liệu

Team không rõ chính xác lỗi và field mà các client đang dùng. Một spec viết từ ý tưởng hiện tại có thể khác behavior production.

**Gợi ý:** Trích xuất baseline từ code/runtime một cách có kiểm soát, sau đó chuẩn hóa spec, phân biệt observed behavior với desired future contract và có migration plan.

### 29.4. Bảng câu hỏi tự đánh giá

| Câu hỏi | Nghiêng design-first nếu... | Nghiêng code-first nếu... |
| --- | --- | --- |
| Có nhiều consumer deploy độc lập? | Có | Ít |
| Chi phí phá contract cao? | Cao | Thấp và chưa publish |
| Domain/feasibility rõ? | Đủ rõ để review | Chưa, cần POC |
| Cần SDK/mock trước backend? | Có | Chưa cần |
| Tooling hiện có? | OAS lint/mock/review mạnh | Framework generator mạnh |
| Compliance/audit? | Cần approved contract trước release | Vẫn được nếu có review/gates |
| Release client/server đồng bộ? | Không | Phần lớn có |
| API legacy thiếu spec? | Sau khi baseline rõ | Extract từ code trước |

Không dùng bảng này như thuật toán cho điểm tuyệt đối. Một dự án có thể bắt đầu code-first để khám phá, rồi contract-first khi đưa ra public API.

### 29.5. Câu hỏi tự kiểm tra

1. Khác biệt chính của design-first và code-first là gì?
2. Code-first có thể tạo OpenAPI không?
3. Design-first có ngăn backend lệch spec mà không test không?
4. Vì sao generated spec không tự đủ về authorization?
5. Source of truth nên được quyết định thế nào?
6. Mock giúp điều gì và không giúp điều gì?
7. Vì sao enum mới có thể breaking?
8. Vì sao schema diff không phát hiện mọi thay đổi?
9. Ai nên review contract của API external?
10. Làm sao tránh portal docs không khớp production?
11. Legacy API nên bắt đầu từ behavior thực hay bản spec lý tưởng?
12. Vì sao hybrid không nên có hai public sources of truth?
13. Spec và SDK nên version/release cùng cái gì?
14. Vì sao một API có DTO type đúng vẫn có thể lỗi idempotency?
15. Đâu là điều kiện để công bố một API là stable?

**Đáp án gợi ý:** (1) Điểm xuất phát và ownership hợp đồng. (2) Có. (3) Không. (4) Runtime phải enforce quyền. (5) Chỉ rõ authority/chiều generation. (6) Giúp frontend chuẩn bị shape, không xác minh backend business/security. (7) SDK enum đóng. (8) Semantics ngoài schema. (9) Consumer/provider/domain/security/ops tùy rủi ro. (10) Pin versioned artifacts. (11) Baseline thực trước. (12) Gây drift. (13) Với contract/server release thích hợp. (14) Side effect và retries không được quyết định bởi type. (15) Approved contract, tests, lifecycle và docs chính xác.

## 30. Checklist thiết kế và quản trị contract

1. **Consumers:** Đã xác định người dùng API và lịch deploy của họ?
2. **Method:** Đã chọn design-first/code-first/hybrid với lý do rõ?
3. **Source of truth:** Artifact nào có thẩm quyền đối với wire contract?
4. **Ownership:** Ai duyệt/spec/code/SDK/docs và xử lý drift?
5. **Discovery:** Đã làm rõ use cases, resource boundaries và business rules?
6. **Feasibility:** Rủi ro performance/storage/consistency đã có POC?
7. **OpenAPI:** Đúng version, refs và schemas/paths hợp lệ?
8. **Models:** Null/missing, int64/decimal, datetime và enums có wire semantics?
9. **HTTP:** Methods/status/headers/mime types đúng hợp đồng?
10. **Security:** Auth, scopes, tenant ownership, dữ liệu nhạy cảm?
11. **Errors:** Problem Details và retry guidance rõ?
12. **Idempotency:** Đã xử lý duplicate, timeout và committed-but-response-lost?
13. **Pagination:** Sort/cursor/defaults được mô tả?
14. **Compatibility:** Diff public baseline + semantic review?
15. **Examples:** Có tests chứng minh examples khớp schema?
16. **Mock:** Consumer biết giới hạn của mock?
17. **Generator:** Version/toolchain được pin, output deterministic?
18. **SDK:** Generated clients có test với ngôn ngữ mục tiêu?
19. **Conformance:** Server có được test với published contract?
20. **Security testing:** Authn/authz, BOLA, secret leak và error cases?
21. **Operations:** Rate/quota/timeout/availability được document/test?
22. **Governance:** Review gates tương xứng mức rủi ro?
23. **Lifecycle:** Draft/approved/released/deprecated có nghĩa rõ?
24. **Publication:** Spec/docs/SDK có khớp deployment/version?
25. **Migration:** Breaking change có deprecation, notices và rollback?
26. **Consumer testing:** Đã thử phiên bản client cũ còn được hỗ trợ?
27. **Observability:** Có requestId, alerts cho contract mismatch và support?
28. **Usability:** Một kỹ sư ngoài team có thể theo quickstart trong sandbox?
29. **Maintenance:** Ai cập nhật docs khi behavior thay đổi?
30. **Learning loop:** Có thu thập lỗi integration để cải thiện contract?

## 31. Ghi nhớ

- **Design-first** bắt đầu từ nhu cầu consumer và hợp đồng, sau đó triển khai. Được lợi từ review sớm, thiết kế nhất quán và làm song song giữa các nhóm.
- **Code-first** bắt đầu từ implementation và dùng framework/annotations để sinh spec. Được lợi từ prototype nhanh và metadata gần code thật.
- **Code-first không đồng nghĩa thiếu OpenAPI**, và design-first không đồng nghĩa cấm POC. Cả hai đều có thể xây API chất lượng.
- **Source of truth phải được định nghĩa rõ**; không sửa độc lập hai hợp đồng rồi để docs và runtime mâu thuẫn.
- **Spec đúng cú pháp chưa chắc đúng nghiệp vụ**; **generated spec đúng code chưa chắc đúng lời hứa public**. Cần review, compatibility diff và conformance tests.
- **OpenAPI không tự enforce security, idempotency, transaction, retries hoặc SLO**. Cần runtime implementation và tests ngoài schema.
- **Mock và code generation là công cụ hỗ trợ**, không thay thế implementation đúng hoặc security tests.
- **Breaking change nhìn từ consumer**: đổi requiredness, enum, HTTP status, auth scopes, sorting và defaults có thể làm hỏng client cũ.
- **Hybrid có thể tối ưu cả hai**: review những quyết định public khó đảo ngược trước, dùng POC để kiểm chứng điểm rủi ro, rồi release với một nguồn contract thống nhất.
- **Chất lượng quy trình được đo bằng khả năng giữ đúng lời hứa API khi thay đổi**, không phải tên gọi design-first hay code-first.

**Tài liệu tham khảo:** [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0), [OpenAPI Initiative](https://www.openapis.org/), [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902) và [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest).

Một API đáng tin cậy không chỉ là **code có endpoint** hay **YAML liệt kê đầy đủ paths**, mà là **một hợp đồng có thể kiểm thử và có vòng đời** giữa bên cung cấp và bên tích hợp. Dù chọn design-first, code-first hay hybrid, mục tiêu sau cùng vẫn là **hợp đồng rõ ràng, triển khai đúng và thay đổi có kiểm soát để không làm hỏng consumer ngoài dự kiến**.
