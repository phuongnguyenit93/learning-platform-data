# Vai trò của đặc tả máy đọc được và tài liệu hướng dẫn cho con người

Khi một nhóm công bố API cho hệ thống khác sử dụng, chỉ có endpoint hoạt động là chưa đủ. Bên tích hợp cần biết **có thể gọi gì, gửi dữ liệu nào, nhận kết quả nào**, nhưng cũng cần hiểu **khi nào nên gọi, vì sao một phản hồi xuất hiện, làm gì khi mất kết nối và cách nâng cấp mà không làm hỏng dữ liệu**. Hai nhu cầu ấy có điểm giao nhau nhưng không hoàn toàn giống nhau.

**Đặc tả máy đọc được (machine-readable API specification)** mô tả các phần của hợp đồng theo một cấu trúc mà công cụ có thể phân tích: đường dẫn, phương thức, tham số, schema, mã phản hồi, bảo mật và nhiều loại metadata. Ví dụ tiêu biểu của HTTP API là OpenAPI. Công cụ có thể dựng trang tham chiếu, sinh một phần mã SDK, kiểm tra cú pháp, phát hiện thay đổi và hỗ trợ kiểm thử.

**Tài liệu hướng dẫn cho con người (human-oriented documentation)** giải thích ý định và quy trình: bắt đầu từ đâu, lấy quyền truy cập thế nào, nên chọn luồng đồng bộ hay bất đồng bộ, diễn giải các trạng thái ra sao và cần xử lý ngoại lệ nào. Nó kết nối các phép gọi rời rạc thành một hành trình tích hợp đúng về nghiệp vụ.

Ví dụ, đặc tả cho biết `POST /v1/orders` có thể trả `201 Created`. Nhưng người tích hợp vẫn có thể cần câu trả lời: **nếu gateway timeout sau khi server đã tạo đơn, tôi có được POST lại hay không?** Một schema không tự diễn tả đầy đủ rủi ro ghi trùng, retention của idempotency key hoặc quy trình tra kết quả. Ngược lại, một bài hướng dẫn văn xuôi không thể thay thế thông tin chính xác về field required, kiểu dữ liệu và tất cả response mà client phải xử lý.

Bài học **“Vai trò của đặc tả máy đọc được và tài liệu hướng dẫn cho con người”** thuộc chương **Đặc tả và tài liệu phục vụ tích hợp**, trong module `INTEGRATION_API_FUNDAMENTALS`. Module tập trung xem API như **hợp đồng giao tiếp giữa các hệ thống**: từ request–response, dữ liệu và HTTP, tới lỗi, phiên bản, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng. Bài này chỉ ra cách kết hợp hai loại tài liệu để hợp đồng có thể **được kiểm tra bằng công cụ và được áp dụng đúng trong thực tế**.

Sau bài học, bạn cần có khả năng:

1. Phân biệt vai trò, người dùng và giới hạn của đặc tả máy đọc được với hướng dẫn cho con người.
2. Nhận diện OpenAPI, JSON Schema, AsyncAPI và định nghĩa giao thức kiểu Protobuf trong đúng bối cảnh.
3. Đọc một đặc tả HTTP API và hiểu những thông tin nào có thể được sinh/kiểm tra tự động.
4. Thiết kế quickstart, hướng dẫn workflow, lỗi/retry, bảo mật, phiên bản và ví dụ có ý nghĩa.
5. Tránh trường hợp đặc tả đúng cú pháp nhưng không phản ánh hành vi backend hoặc không đủ cho tích hợp.
6. Chọn design-first, code-first hoặc mô hình lai, với cơ chế đồng bộ và kiểm thử.
7. Xây quy trình review, xuất bản và duy trì tài liệu qua nhiều phiên bản API.

## 1. Từ endpoint hoạt động đến một hợp đồng có thể sử dụng

Giả sử `Orders Service` đã triển khai:

~~~text
POST /v1/orders
GET  /v1/orders/{orderId}
GET  /v1/orders
~~~

Ba dòng trên chỉ giúp biết có những địa chỉ nào. Chúng chưa trả lời:

- Ai được gọi? Token/scopes và giới hạn tenant thế nào?
- `POST` cần body JSON với field nào? Có field nullable không?
- `201` có `Location` trỏ tới tài nguyên mới không?
- Gọi `GET` ngay sau `POST` có thấy tài nguyên mới không?
- `status` của đơn có thể nhận những giá trị nào? Có thể bổ sung enum về sau không?
- `POST` bị timeout: thao tác đã commit hay chưa?
- Khi list nhiều đơn, dùng pagination/cursor như thế nào?
- Khi thêm field mới, SDK cũ được bảo đảm mức tương thích nào?
- Số lượng request và kích thước payload được giới hạn ra sao?

Hợp đồng tích hợp gồm **cấu trúc**, **hành vi**, **ràng buộc vận hành** và **ý nghĩa nghiệp vụ**. Một phần có thể mô hình hóa bằng máy, phần khác cần hướng dẫn, ví dụ và quy tắc bằng lời.

### Hai hình thức biểu đạt cùng một hợp đồng

~~~mermaid
flowchart TD
    A["Ý định nghiệp vụ và chính sách API"] --> B["Đặc tả máy đọc được"]
    A --> C["Hướng dẫn cho con người"]
    B --> D["Validation, docs reference, tooling"]
    C --> E["Quickstart, workflows, troubleshooting"]
    D --> F["Consumer triển khai đúng"]
    E --> F
    F --> G["Contract tests và phản hồi thực tế"]
    G --> A
~~~

Hai loại tài liệu **phải nhất quán với API thực chạy**, không phải hai nguồn sự thật độc lập tùy ý mâu thuẫn nhau.

## 2. Đặc tả máy đọc được trả lời những câu hỏi nào?

Một đặc tả có thể được parse bởi phần mềm và biểu diễn chính xác những quy tắc đã được hỗ trợ bởi ngôn ngữ đặc tả đó.

| Câu hỏi | Ví dụ thông tin máy đọc được |
| --- | --- |
| Gọi vào đâu? | `servers`, `paths` |
| Dùng phương thức nào? | `get`, `post`, `patch`, `delete` |
| Tham số nằm ở đâu? | `in: path`, `query`, `header`, `cookie` |
| Tham số nào bắt buộc? | `required: true` |
| Request dùng định dạng nào? | `requestBody.content.application/json` |
| Body có cấu trúc gì? | JSON Schema qua `schema` hoặc `$ref` |
| Response có những mã nào? | `responses: '200', '201', '400'` |
| Media type response? | `content: application/json` |
| Authentication scheme? | `components.securitySchemes` |
| Operation được gọi tên gì? | `operationId` |
| Tổ chức tái sử dụng schema? | `components.schemas` |
| Có ví dụ được khai báo không? | `example`, `examples` |

**Máy đọc được không có nghĩa công cụ nào cũng hiểu mọi thuộc tính và mọi version.** Công cụ phải hỗ trợ đúng specification version và feature được dùng. Một cấu trúc hợp lệ chưa chắc phù hợp mọi generator, linter hoặc test runner.

### Những lợi ích thực tế

- **Consistency:** giảm mâu thuẫn tên field/mã phản hồi giữa các trang.
- **Discoverability:** xây reference cho các operation có định nghĩa.
- **Validation:** kiểm tra một phần request/response so với schema.
- **Change detection:** so sánh hợp đồng giữa các bản phát hành.
- **Automation:** hỗ trợ sinh stub, DTO, client method hoặc mock.
- **Reviewability:** code review nhìn thấy diff của interface.
- **Collaboration:** frontend, backend, QA và đối tác trao đổi dựa trên cùng cấu trúc.

Không có lợi ích nào tự tạo ra sự đúng đắn nghiệp vụ nếu đặc tả thiếu hoặc sai.

## 3. Tài liệu cho con người trả lời những câu hỏi nào?

Một người tích hợp thường không bắt đầu bằng việc đọc tất cả schema. Họ cần con đường ngắn nhất để **hoàn thành một mục tiêu cụ thể**.

| Nhu cầu của người đọc | Loại nội dung phù hợp |
| --- | --- |
| “Tôi cần làm gì trước?” | Getting started / quickstart |
| “Tôi lấy credential ở đâu?” | Authentication setup và permissions |
| “Làm sao tạo rồi xác nhận đơn?” | Workflow guide / tutorial |
| “Khi nào dùng `201` hay `202`?” | Giải thích hành vi và lifecycle |
| “Lỗi `409` khác `422` ra sao?” | Error handling guide |
| “POST timeout có tạo đơn không?” | Idempotency và reconciliation |
| “Tôi nên poll bao lâu một lần?” | Async processing guide |
| “Webhook có được gửi lặp không?” | Delivery/replay contract |
| “Khi nào phải nâng SDK?” | Versioning, compatibility, migration |
| “Môi trường test khác production ra sao?” | Environment/configuration guide |
| “Không tích hợp được, tôi kiểm tra gì?” | Troubleshooting, diagnostics, support |

Tài liệu tốt giúp người đọc **quyết định và thao tác**, không chỉ liệt kê thuộc tính. Đặc tả có thể mô tả `idempotencyKey` dưới dạng header string, nhưng hướng dẫn phải giải thích key gắn với **một ý định nghiệp vụ**, khi nào được tái sử dụng và cách đối soát kết quả không chắc chắn.

## 4. Không nên xem hai loại tài liệu là đối thủ của nhau

Một tranh luận thường gặp:

- “Có OpenAPI thì không cần viết tài liệu thủ công.”
- “Tôi đã viết README rõ rồi, không cần OpenAPI.”

Cả hai đều đánh giá thấp một loại nhu cầu.

| Tiêu chí | Đặc tả máy đọc được | Hướng dẫn cho con người |
| --- | --- | --- |
| Đối tượng chính | Tooling, generator, validator và developer đọc reference | Developer, architect, QA, operator, đối tác |
| Cấu trúc | Quy tắc định dạng chặt | Diễn giải, hành trình, hình minh họa |
| Điểm mạnh | Field, path, schema, type, response chính xác | “Vì sao”, “khi nào”, quy trình, edge cases |
| Dễ tự động hóa | Cao trong phạm vi spec hỗ trợ | Hạn chế; có thể kiểm tra link/example một phần |
| Rủi ro | Cú pháp đúng nhưng thiếu semantics | Văn bản lỗi thời hoặc mô tả mơ hồ |
| Sinh SDK | Có thể hỗ trợ một phần | Không trực tiếp |
| Onboarding người mới | Reference hữu ích nhưng chưa đủ | Có thể hướng dẫn từ zero đến thành công |
| Review thay đổi | Diff có cấu trúc | Review trải nghiệm và ý nghĩa |
| Nguồn chính cho schema | Nên là spec đã được quản trị | Dẫn chiếu, không sao chép tùy tiện |
| Nguồn chính cho workflow | Có thể chứa description/examples | Nên có hướng dẫn theo tình huống |

Một tổ chức tốt có thể dùng **đặc tả làm nguồn có cấu trúc cho API reference**, còn hướng dẫn được biên tập riêng, liên kết trực tiếp tới operation/schema trong reference.

## 5. Các định dạng phổ biến và phạm vi của chúng

Không phải mọi API đều là HTTP JSON đồng bộ.

| Loại hợp đồng | Hình thức đặc tả thường gặp | Thế mạnh | Lưu ý |
| --- | --- | --- | --- |
| HTTP request–response | **OpenAPI** | Operation, parameters, request/response, security, schemas | Không thể mô tả đầy đủ mọi semantics phân tán |
| Cấu trúc JSON | **JSON Schema** | Kiểu dữ liệu, ràng buộc và validation trong phạm vi hỗ trợ | Không tự mô tả API endpoint |
| Event/message-based API | **AsyncAPI** | Channel, messages, operations theo phiên bản specification | Không tự bảo đảm delivery ordering/replay |
| gRPC/RPC với schema | **Protocol Buffers (`.proto`)** và service definition | Message types, service/methods, code generation | Cần hướng dẫn deadline, auth và behavior riêng |
| GraphQL | **GraphQL schema/SDL** | Type, field, query/mutation/subscription | Cần authz, cost limits, pagination và deprecation guide |
| API test examples | Postman collections hoặc tương đương | Dễ thử request theo workflow | Collection không nhất thiết là đặc tả hợp đồng đầy đủ |

Không nên đưa tất cả vào một công cụ chỉ vì muốn “machine-readable”. Hãy chọn cấu trúc phù hợp với giao thức và **khả năng quản trị** của nhóm.

### OpenAPI không tự mô tả mọi webhook một cách đầy đủ

Với HTTP API có callback, OpenAPI có khả năng biểu đạt một số callback/webhook interactions tùy phiên bản. Nhưng khi cần mô hình sự kiện theo channel, message, delivery/consumer semantics, AsyncAPI hoặc một tài liệu sự kiện riêng có thể phù hợp hơn. **Định dạng nào cũng cần mô tả bổ sung về retry, chữ ký, idempotency và thứ tự xử lý**.

## 6. Nhìn vào cấu trúc một tài liệu OpenAPI

Một OpenAPI document thông thường có các vùng:

~~~text
openapi                 phiên bản của định dạng đặc tả
info                    tên, phiên bản hợp đồng, mô tả
servers                 các server/base URL
tags                    nhóm operation
paths                   đường dẫn, phương thức và operation
components.schemas      kiểu dữ liệu được dùng lại
components.parameters   tham số được dùng lại
components.responses    response được dùng lại
components.securitySchemes
security                cơ chế bảo mật áp dụng
~~~

Ví dụ rút gọn về tổ chức:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
servers:
  - url: https://api.example.com
tags:
  - name: Orders
    description: Tài nguyên đơn hàng

paths:
  /v1/orders/{orderId}:
    get:
      tags: [Orders]
      operationId: getOrder
      summary: Lấy thông tin đơn hàng
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Đọc đơn thành công
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '404':
          description: Đơn không tồn tại hoặc không được công bố cho caller

components:
  schemas:
    Order:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [pending, confirmed, cancelled]
~~~

Trích đoạn này **không phải hợp đồng production hoàn chỉnh**. Nó minh họa ý nghĩa của `paths`, `operationId`, `parameters`, `responses` và `components`. Cần bổ sung security, vấn đề phân quyền, điều kiện lỗi, headers, quotas và thông tin vòng đời.

### Hai loại “version” khác nhau

Trong:

~~~yaml
openapi: 3.1.0
info:
  version: 1.0.0
~~~

`openapi` là **phiên bản của định dạng OpenAPI** mà công cụ phải hiểu; `info.version` là **phiên bản tài liệu/API contract do provider công bố**. Nó không tự động trùng với segment `/v1` hoặc binary version của service.

## 7. Ví dụ OpenAPI có thể dùng để sinh API reference

Dưới đây là trích đoạn OpenAPI 3.1 minh họa đủ các thành phần thường được sinh thành reference:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.2.0
  description: API quản lý đơn hàng cho đối tác tích hợp.
servers:
  - url: https://sandbox-api.example.com
    description: Sandbox dùng dữ liệu thử nghiệm

tags:
  - name: Orders

security:
  - bearerAuth: []

paths:
  /v1/orders:
    post:
      tags: [Orders]
      operationId: createOrder
      summary: Tạo một đơn hàng
      description: >
        Idempotency-Key được sử dụng theo hợp đồng chống tạo trùng.
        Nếu không nhận response, client cần đối soát kết quả.
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: Khóa ổn định cho một ý định tạo đơn.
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
              basic:
                summary: Tạo đơn cơ bản
                value:
                  customerId: cus_104
                  items:
                    - sku: SKU-A
                      quantity: 2
      responses:
        '201':
          description: Đơn đã được tạo
          headers:
            Location:
              description: URI của tài nguyên đơn được tạo
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          description: Request không đúng cú pháp hoặc không hợp lệ theo hợp đồng
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '401':
          description: Credential không hợp lệ hoặc còn thiếu
        '403':
          description: Caller không đủ quyền tạo đơn
        '409':
          description: Xung đột trạng thái hoặc idempotency
        '429':
          description: Vượt rate limit
        '503':
          description: Dịch vụ tạm không sẵn sàng

  /v1/orders/{orderId}:
    get:
      tags: [Orders]
      operationId: getOrder
      summary: Đọc trạng thái một đơn hàng
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Đọc đơn thành công
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          description: Credential không hợp lệ
        '403':
          description: Caller không có quyền đọc
        '404':
          description: Đơn không tìm thấy hoặc được che giấu

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    CreateOrder:
      type: object
      required: [customerId, items]
      properties:
        customerId:
          type: string
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            type: object
            required: [sku, quantity]
            properties:
              sku:
                type: string
              quantity:
                type: integer
                minimum: 1
    Order:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [pending, confirmed, cancelled]
        totalAmountMinor:
          type: integer
          minimum: 0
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
        instance:
          type: string
          format: uri-reference
~~~

Các địa chỉ và ID đều là **minh họa**, không phải endpoint thực tế. `bearerFormat: JWT` là gợi ý định dạng token, **không tự định nghĩa quy trình cấp token, audience, scope hay quyền truy cập**. Client cần hướng dẫn bảo mật riêng để thực hiện được request.

### Từ định nghĩa có cấu trúc đến công cụ

Công cụ phù hợp có thể đọc document để:

- Hiển thị `POST /v1/orders` cùng request model.
- Hiển thị field `items[].quantity` có `minimum: 1`.
- Liệt kê các mã phản hồi, media type và ví dụ.
- Sinh method `createOrder(...)` hoặc data models cho SDK.
- Tạo request mẫu hoặc mock response.
- Phát hiện khác biệt nếu `status` có enum value mới.
- Tạo test khởi đầu cho schema validation.

Điều này **không chứng minh server thực tế trả đúng JSON, có scope đúng hoặc idempotency hoạt động**. Tooling cần gắn với kiểm thử thực thi.

## 8. Đặc tả là tuyên bố, không phải bộ điều khiển runtime

Một tài liệu OpenAPI có thể khai báo:

~~~yaml
responses:
  '201':
    description: Đơn đã được tạo
~~~

Nhưng server thật có thể luôn trả `200`, hoặc lỗi gateway không được liệt kê là `504`. Đặc tả có thể khai:

~~~yaml
maxLength: 128
~~~

trong khi handler không kiểm tra chiều dài, hoặc DB truncates một cách âm thầm. `securitySchemes` có thể nêu bearer authentication nhưng backend lại không kiểm tra quyền theo tenant.

**Đặc tả đúng cú pháp ≠ triển khai đúng hợp đồng.**

### Ba lớp cần thống nhất

~~~mermaid
flowchart LR
    S["Spec: tuyên bố"] --> T["Tests: kiểm chứng"]
    T --> I["Implementation: hành vi thật"]
    I --> O["Observability: hành vi vận hành"]
    O --> S
~~~

- **Specification validity:** Document được parse và thỏa quy tắc của định dạng.
- **Contract conformance:** Server/client thực tế tuân theo phần có thể kiểm chứng.
- **Business correctness:** Side effect và quy tắc nghiệp vụ đúng, kể cả khi mạng lỗi.
- **Operational reliability:** Latency, retry, quota và security phù hợp với những gì đã công bố.

Một test schema giúp kiểm tra response body, nhưng không chứng minh đơn hàng không bị tạo trùng sau timeout. Những semantics như vậy cần contract tests và hướng dẫn riêng.

## 9. JSON Schema diễn đạt kiểu dữ liệu, nhưng cần hiểu giới hạn

Một schema cho request:

~~~json
{
  "type": "object",
  "required": ["customerId", "items"],
  "properties": {
    "customerId": {"type": "string", "minLength": 1},
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["sku", "quantity"],
        "properties": {
          "sku": {"type": "string", "minLength": 1},
          "quantity": {"type": "integer", "minimum": 1}
        }
      }
    }
  }
}
~~~

Một validator phù hợp có thể phát hiện `quantity=-1` hoặc thiếu `items`. Nhưng chưa thể tự biết:

- SKU có tồn tại và thuộc đúng tenant không?
- Kho còn hàng để xác nhận không?
- Đơn có bị tạo trùng do retry không?
- Giá/thuế có đúng chính sách nghiệp vụ không?
- Caller được phép dùng `customerId` đó không?
- Khi hết hạn deadline, commit đã xảy ra hay chưa?

**Validation cấu trúc là cần nhưng không đủ.** Không đặt business invariants vào một field description rồi tưởng JSON Schema sẽ tự thực thi.

### `required`, `null` và `default` không giống nhau

Trong schema object, `required` nói field **có mặt**, không tự loại bỏ giá trị `null` nếu kiểu cho phép null. Một field có thể không required nhưng khi xuất hiện vẫn phải đúng kiểu.

~~~yaml
type: object
required: [id]
properties:
  id:
    type: string
  deliveryNote:
    type: [string, "null"]
    default: null
~~~

Ở JSON Schema/OpenAPI, `default` là annotation/gợi ý cho consumer/tooling trong nhiều trường hợp; **không tự bảo đảm server hoặc validator sẽ chèn giá trị** khi field vắng mặt. Hướng dẫn phải làm rõ server xử lý giá trị vắng mặt thế nào.

### Kiểu dữ liệu và cú pháp chưa đủ cho ngữ nghĩa

`totalAmountMinor: integer` không nói đơn vị tiền, loại currency, cách rounding hoặc amount đã trừ discount chưa. Cần description có ngữ nghĩa và thường cần ví dụ/guide nghiệp vụ.
## 10. Một API reference tốt chưa chắc là một quickstart tốt

API reference được sinh từ đặc tả thường tổ chức theo operation:

~~~text
Orders
  POST /v1/orders
  GET /v1/orders/{orderId}
  GET /v1/orders
Security
  bearerAuth
Schemas
  CreateOrder
  Order
  Problem
~~~

Cách tổ chức này phù hợp khi người đọc **đã biết endpoint cần tra**. Nhưng người mới muốn “tạo đơn đầu tiên” thường cần một chuỗi bước:

~~~text
1. Đăng ký môi trường thử nghiệm
2. Lấy credential và token đúng scope
3. Cấu hình base URL
4. Chuẩn bị khách hàng/SKU thử nghiệm
5. Gửi POST có idempotency key
6. Đọc Location/ID được trả
7. Gọi GET kiểm tra trạng thái
8. Biết làm gì nếu phản hồi lỗi hoặc mất kết nối
~~~

Một tài liệu quickstart nên đưa người đọc **từ không biết gì đến một kết quả đã xác minh**, với các điều kiện tiền đề được nêu và một phản hồi có thể so sánh.

### Cấu trúc hai chiều nên kết nối nhau

- Hướng dẫn “Tạo đơn đầu tiên” dẫn đến **API reference `createOrder`**.
- API reference `POST /v1/orders` dẫn lại đến **Create-order guide**.
- Trong hướng dẫn dùng tên field và mã lỗi đúng với spec; tránh tự định nghĩa schema song song.
- Trang lỗi dẫn đến **Troubleshooting** và chính sách retry/đối soát.
- Trang bảo mật dẫn đến mô hình scopes trong API reference.

Khi tổ chức tốt, người mới tìm được lộ trình, người đã quen tìm được thông tin chính xác, và người vận hành tìm được cách xử lý sự cố.

## 11. Ví dụ quickstart: gọi API đầu tiên

Đây là ví dụ giáo dục cho một sandbox giả định; `api.example.com` và credential không phải dịch vụ công khai đang hoạt động.

### Bước 1 — Chuẩn bị môi trường

Các dữ kiện hướng dẫn cần công bố:

| Mục | Nội dung ví dụ |
| --- | --- |
| Base URL thử nghiệm | `https://sandbox-api.example.com` |
| Base URL production | `https://api.example.com` |
| Authentication | OAuth 2.0 bearer access token, theo flow được provider hỗ trợ |
| Scope để tạo đơn | `orders:create` |
| Media type | `application/json` |
| Yêu cầu trước | Có customer ID và SKU thử nghiệm hợp lệ |
| Kênh hỗ trợ | Developer support theo chính sách provider |

Ví dụ không đưa client secret, refresh token hoặc access token thật vào tài liệu. Với bất cứ flow OAuth nào, cần mô tả **cách cấp/đổi token cụ thể**, không chỉ viết “dùng OAuth 2.0”.

### Bước 2 — Gửi request

~~~bash
curl --request POST \
  "https://sandbox-api.example.com/v1/orders" \
  --header "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/json" \
  --header "Idempotency-Key: demo-create-order-001" \
  --data '{
    "customerId": "cus_104",
    "items": [
      {"sku": "SKU-A", "quantity": 2}
    ]
  }'
~~~

`YOUR_ACCESS_TOKEN` là placeholder; thay bằng credential thử nghiệm thực sự được cấp. Không ghi token vào commit, screenshot công khai hoặc support ticket. Trong ứng dụng production, quản lý token theo secret storage và vòng đời bảo mật thích hợp.

### Bước 3 — Nhận kết quả

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_517
Content-Type: application/json

{
  "id": "ord_517",
  "status": "pending",
  "totalAmountMinor": 350000
}
~~~

Hướng dẫn cần giải thích:

- `201 Created` nghĩa là order resource đã được tạo.
- `Location` trỏ tới tài nguyên mới **theo contract ví dụ này**.
- `status=pending` là trạng thái nghiệp vụ, không làm mất thành công của `201`.
- `totalAmountMinor` dùng đơn vị nhỏ của tiền; currency và quy tắc làm tròn phải được xác định nếu có trong domain.
- `Idempotency-Key` phải được giữ khi retry **cùng một ý định tạo đơn**, không dùng lại bừa bãi cho đơn khác.

### Bước 4 — Kiểm tra kết quả

~~~bash
curl --request GET \
  "https://sandbox-api.example.com/v1/orders/ord_517" \
  --header "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  --header "Accept: application/json"
~~~

Nếu nhận `404`, đừng tự kết luận đơn đã bị xóa khi chưa biết consistency model, quyền và khả năng ẩn sự tồn tại của resource. Tài liệu vận hành cần quy định **thời gian đồng bộ, cách tra cứu và mã lỗi**.

### Một quickstart hữu ích còn cần

- Điều kiện trước về tài khoản/scope, test data và môi trường.
- Cả request **và** response thực tế có thể tái tạo.
- Một bước xác minh kết quả độc lập.
- Mục “lỗi thường gặp” ngắn cho `401`, `403`, `422` và `429`.
- Link tới reference đầy đủ và guide xử lý timeout/retry.
- Lưu ý giới hạn sandbox và không sử dụng dữ liệu thật nhạy cảm nếu không được phép.

## 12. Tài liệu bảo mật phải vượt qua tên security scheme

OpenAPI có thể nêu:

~~~yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
~~~

Cấu trúc này cho công cụ biết cách **đặt credential trong request**, nhưng chưa đủ để khách hàng có thể lấy token và bảo vệ nó.

Tài liệu cho con người cần làm rõ:

1. **Ai được cấp quyền?** Ứng dụng, người dùng cuối, service account hay workload identity.
2. **Flow nào?** Authorization code, client credentials hoặc phương thức khác theo loại tích hợp.
3. **Token dùng ở đâu?** Audience/resource, environment và các API được phép gọi.
4. **Phạm vi quyền?** Scope, role và object/tenant authorization khác nhau thế nào.
5. **Thời hạn?** Access-token expiration, renewal và revocation.
6. **Cất giữ thế nào?** Secret vault, rotation, không log hoặc commit credential.
7. **Khi lỗi thì sao?** `401` khác `403`; không retry credential không hợp lệ vô hạn.
8. **Môi trường thử nghiệm?** Credential test và production có được tách biệt không.
9. **Đối tác nhiều tenant?** Một token có thể gọi tài nguyên của tenant nào; hạn chế truy cập chéo ra sao.
10. **Tình huống rủi ro?** Webhook signature, replay protection, mTLS hoặc IP policies nếu có.

### `401` và `403` không chỉ là hai hàng trong bảng responses

Nếu API trả `401 Unauthorized` do token hết hạn, SDK có thể xin lại token theo flow được phép rồi retry **trong deadline**. Nếu trả `403 Forbidden` vì thiếu `orders:create` hoặc không được truy cập customer ID, việc lặp request với cùng token không giúp ích.

Một trang hướng dẫn chỉ viết “401/403: authentication error” có thể làm người tích hợp tìm sai nguyên nhân hoặc phát sinh retry storm.

## 13. Tài liệu lỗi cần diễn giải cách xử lý, không chỉ liệt kê mã HTTP

Đặc tả có thể công bố:

~~~yaml
responses:
  '400':
    description: Request không hợp lệ
  '401':
    description: Credential không hợp lệ
  '403':
    description: Không có quyền
  '409':
    description: Xung đột
  '429':
    description: Vượt hạn mức
  '503':
    description: Dịch vụ tạm quá tải
~~~

Một bảng status không trả lời “client nên làm gì tiếp theo?”. Hướng dẫn lỗi phải kết nối **HTTP status, error code, nguyên nhân, khả năng retry và tác động nghiệp vụ**.

| HTTP status / lỗi | Ví dụ nguyên nhân | Hành động điển hình |
| --- | --- | --- |
| `400 Bad Request` | JSON sai cú pháp | Sửa payload, không retry mù |
| `401 Unauthorized` | Token thiếu/hết hạn | Lấy credential hợp lệ theo flow |
| `403 Forbidden` | Caller thiếu scope/quyền object | Kiểm tra phân quyền; không retry dồn |
| `404 Not Found` | Không có resource hoặc che giấu | Xác minh ID/scope và hợp đồng |
| `409 Conflict` | Trạng thái không cho thao tác hoặc idempotency conflict | Đối soát trạng thái rồi xử lý |
| `412 Precondition Failed` | `If-Match`/ETag không khớp | Đọc lại, giải quyết xung đột |
| `422 Unprocessable Content` | Cấu trúc hợp lệ nhưng sai validation nghiệp vụ | Sửa dữ liệu theo field errors |
| `429 Too Many Requests` | Vượt quota/rate | Giảm tốc, xét `Retry-After` |
| `503 Service Unavailable` | Tạm quá tải/bảo trì | Retry có giới hạn nếu an toàn |
| `504 Gateway Timeout` | Gateway chờ upstream không kịp | Kết quả có thể chưa chắc với thao tác ghi |
| Transport timeout | Không nhận HTTP response | Không tự gán status; đối soát khi có side effect |

**Mã HTTP cần phản ánh nguyên nhân thật** và khả năng client xử lý. Một `504` sau `POST` không chứng minh đơn chưa được tạo.

### Ví dụ Problem Details

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-Id: req_82b

{
  "type": "https://api.example.com/problems/idempotency-conflict",
  "title": "Khóa idempotency đang gắn với yêu cầu khác",
  "status": 409,
  "detail": "Không thể sử dụng cùng khóa cho nội dung yêu cầu khác.",
  "requestId": "req_82b"
}
~~~

Các thành viên `type`, `title`, `status`, `detail` thuộc mô hình Problem Details, còn `requestId` là extension minh họa. Không đặt thông tin bí mật, stack trace hoặc dữ liệu tenant khác trong lỗi. Hướng dẫn phải nói **field nào ổn định cho máy xử lý** và field nào chỉ nhằm diễn giải cho con người.

## 14. Retry và idempotency: một ví dụ không thể thiếu hướng dẫn

Khi client gửi `POST /v1/orders`:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Orders API
    participant D as Database
    C->>G: POST /orders + Idempotency-Key K
    G->>S: Forward
    S->>D: Tạo đơn + COMMIT
    D-->>S: Commit thành công
    Note over G: Gateway chờ upstream quá hạn
    G-->>C: 504 Gateway Timeout
    C->>G: Retry cùng K/payload theo hợp đồng
    G->>S: Idempotency lookup
    S-->>G: Kết quả của ý định ban đầu
    G-->>C: Trạng thái đã đối soát
~~~

Với client, `504` trông như thất bại. Nhưng DB có thể đã commit. Đặc tả khai báo `Idempotency-Key: string`, `504` hoặc `409` **không tự mô tả đầy đủ quy tắc**.

Tài liệu phải trả lời:

- **Định danh ý định:** key được đặt theo request, resource, principal, tenant hay operation?
- **Same key + same payload:** provider trả response cũ, resource ID hay trạng thái xử lý?
- **Same key + different payload:** mã lỗi và cách sửa.
- **TTL:** kết quả idempotency được giữ bao lâu?
- **Concurrent requests:** hai POST cùng key tới đồng thời được xử lý thế nào?
- **Downstream side effects:** xử lý payment/inventory có cùng cơ chế chống trùng không?
- **Unknown outcome:** client tra trạng thái ở endpoint nào khi không có response?
- **Retry budget:** retry bao nhiêu lần, cách tính deadline và backoff ra sao?
- **Phân loại:** GET đọc có thể retry khác với POST có tác động nghiệp vụ.

### Đặc tả và hướng dẫn cùng chia trách nhiệm

| Machine-readable | Human-readable |
| --- | --- |
| `Idempotency-Key` là header bắt buộc, kiểu string | Khi nào tạo mới, khi nào dùng lại |
| `409` có error response schema | Vì sao key conflict và cách đối soát |
| `504` có thể xảy ra ở gateway | Vì sao timeout không bảo đảm rollback |
| Response chứa `id`/`Location` | Workflow tra trạng thái và xác minh đơn |
| `Retry-After` nếu được định nghĩa trong response | Tôn trọng rate limit, jitter và total deadline |

**Nếu provider chỉ đưa một file OpenAPI, consumer phải tự suy đoán các quy tắc này** — điều không phù hợp một API tích hợp có side effect.

## 15. Tài liệu workflow: kết nối operation thành hành trình nghiệp vụ

Một endpoint đơn lẻ có thể hợp lệ nhưng bị sử dụng sai thứ tự.

Ví dụ quy trình tạo và xác nhận đơn:

~~~mermaid
flowchart TD
    A["Lấy credential + scope"] --> B["POST /orders"]
    B --> C{"Response đã xác minh?"}
    C -->|"Có"| D["GET /orders/{id}"]
    C -->|"Không/timeout"| E["Idempotency lookup / reconcile"]
    E --> D
    D --> F{"Order ở trạng thái nào?"}
    F -->|"pending"| G["POST confirmations theo quyền"]
    F -->|"confirmed"| H["Không xác nhận lại"]
    F -->|"cancelled"| I["Xử lý trạng thái cuối"]
    G --> J["Theo dõi kết quả nghiệp vụ"]
~~~

Đặc tả cho công cụ biết mỗi endpoint nhận/gửi gì. Hướng dẫn cho người đọc biết:

- Thứ tự và điều kiện gọi.
- Khi nào nên dừng.
- Tác vụ nào có thể lặp.
- Lỗi/trạng thái nào yêu cầu manual review.
- Quyền nào cần cho từng bước.
- Có cần transaction/saga/compensation hay không.

### Tránh viết hướng dẫn chỉ là bản sao reference

Một trang “Hướng dẫn tạo đơn” chỉ chép bảng request parameters và response schema không thực sự hướng dẫn. Nó nên có **mục tiêu, tiền điều kiện, các bước, kết quả mong đợi, tình huống lệch và hành động tiếp**.

## 16. Tác vụ bất đồng bộ cần cả job schema và hướng dẫn vòng đời

Một API xuất báo cáo có thể:

~~~text
POST /v1/export-jobs
GET  /v1/export-jobs/{jobId}
GET  /v1/export-jobs/{jobId}/result
~~~

Đặc tả mô tả request, `202 Accepted`, job representation và file result. Nhưng tài liệu phải nói:

- `202` chỉ xác nhận **tiếp nhận công việc**, không phải đã hoàn tất.
- Status nào là **non-terminal** và **terminal**.
- Khi nào client nên poll, có minimum/suggested interval hay không.
- Phải xử lý `429` và `503` thế nào khi poll.
- **Client wait deadline**, **job completion deadline** và **result TTL** khác nhau.
- `GET status 200` có thể có body `status=failed`: HTTP read thành công không đồng nghĩa job thành công.
- Khi job `succeeded`, kết quả đã chắc có thể tải chưa?
- Cách xử lý signed URL, quyền truy cập và file hết hạn.

### Ví dụ trạng thái

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "job_901",
  "status": "running",
  "progress": {
    "phase": "aggregating",
    "completedUnits": 640,
    "totalUnits": 1000
  },
  "polling": {
    "suggestedIntervalMs": 5000
  }
}
~~~

`polling.suggestedIntervalMs` là metadata **tùy ứng dụng**, không phải một field chuẩn của HTTP. Hướng dẫn cần giải thích đề xuất này có hiệu lực thế nào, đồng thời nêu trường hợp không có field hoặc nhận một trạng thái mới.

## 17. Webhook documentation: chỉ định dạng sự kiện là chưa đủ

Một event envelope:

~~~json
{
  "eventId": "evt_00121",
  "eventType": "order.paid",
  "resourceId": "ord_517",
  "resourceVersion": 12,
  "occurredAt": "2026-11-27T08:59:58Z"
}
~~~

Machine-readable event specification có thể mô tả field, kiểu và ví dụ. Human-oriented guide vẫn cần giải thích:

1. Subscription được tạo và xác minh thế nào.
2. Provider gửi `POST` tới callback với header signature nào.
3. Cách tính và kiểm tra signature **trên raw body** theo thuật toán được công bố.
4. Chữ ký/token được rotate thế nào.
5. Acknowledgment `2xx` có nghĩa nhận bền vững hay đã xử lý nghiệp vụ.
6. Retry window, backoff, `Retry-After`, DLQ và replay policy.
7. Event có thể được giao lặp hoặc sai thứ tự không.
8. Consumer dùng `eventId`/`resourceVersion` để tránh side effect lặp thế nào.
9. Khi mất event quá retention thì query/reconcile ở API nào.
10. Payload có PII và giới hạn lưu giữ như thế nào.

### Không dùng ví dụ webhook không có chữ ký như hướng dẫn production

Một request minh họa đơn giản có thể bỏ một số header để tập trung vào schema, nhưng quickstart production phải có **quy trình xác minh thật**. Hãy phân biệt “payload example” với “secure delivery walkthrough”.

## 18. Tài liệu truy vấn collection cần diễn giải pagination

Đặc tả có thể khai:

~~~yaml
parameters:
  - in: query
    name: limit
    schema:
      type: integer
      minimum: 1
      maximum: 100
  - in: query
    name: cursor
    schema:
      type: string
~~~

Nhưng consumer còn cần biết:

- `limit` mặc định là gì?
- Server có thể trả ít hơn `limit` dù còn dữ liệu không?
- Cursor opaque có hết hạn không?
- Cursor có gắn với sort/filter/tenant không?
- Khi dữ liệu đang thêm/xóa, thứ tự và độ đầy đủ được bảo đảm mức nào?
- Cần dừng khi `nextCursor=null` hay khi `hasMore=false`?
- Một trang có thể trống nhưng vẫn có `hasMore=true` không?
- Có thể gặp record lặp giữa các trang không?
- Khi cần đồng bộ chính xác, có snapshot/change feed khác không?

Một hướng dẫn nên có ví dụ từ **trang đầu đến trang cuối**, không chỉ một dòng “dùng cursor để phân trang”.

### Ví dụ hai trang

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {"id":"ord_517"},
    {"id":"ord_518"}
  ],
  "nextCursor": "opaque_page_2",
  "hasMore": true
}
~~~

Client gửi `cursor=opaque_page_2` ở lần tiếp theo và giữ cùng filter/sort/scope theo contract. Không coi giá trị cursor là số index để tự cộng; nó là continuation token do server định nghĩa.

## 19. Một tài liệu tham chiếu chính xác cần có ví dụ lỗi, không chỉ đường thành công

Một request test có thể sai:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Authorization: Bearer <redacted-token>

{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-A","quantity":0}]
}
~~~

Response:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Một hoặc nhiều trường không hợp lệ",
  "status": 422,
  "errors": [
    {
      "pointer": "/items/0/quantity",
      "code": "MUST_BE_POSITIVE"
    }
  ]
}
~~~

`errors` là extension ví dụ, không phải field bắt buộc của Problem Details. Công cụ có thể biết schema chứa `minimum: 1`, nhưng guide nên giải thích:

- `pointer` trỏ theo cú pháp gì; client map ra form field nào?
- Mã `MUST_BE_POSITIVE` có ổn định để xử lý bằng máy không?
- Người dùng nên sửa input hay service đang lỗi?
- Có được retry nguyên body không?
- Response lỗi có che được dữ liệu nhạy cảm không?

### “Copy–paste để gọi được” cần có giới hạn

Không nên chỉ cung cấp ví dụ thành công với giá trị lý tưởng; hãy thêm các trường hợp phổ biến như missing credential, invalid scope, conflict, rate limit và timeout. Nhưng cũng không nhồi tất cả vào quickstart đầu tiên: liên kết tới error guide theo nhu cầu.

## 20. Nhiều nhóm người đọc cần nhiều con đường, không phải nhiều nguồn dữ liệu mâu thuẫn

Người dùng tài liệu có thể gồm:

| Vai trò | Họ cần xem trước | Họ đi sâu vào |
| --- | --- | --- |
| Developer mới tích hợp | Quickstart và sandbox | Endpoint, request, response |
| SDK developer | OpenAPI/schema, version compatibility | Error mapping, pagination, auth |
| Architect | Workflow, async/webhook models | Reliability, idempotency, boundaries |
| QA automation | Contract/API reference | Example fixtures, negative tests |
| Security reviewer | Auth, scopes, data classification | Object-level auth, token/secret handling |
| SRE/operator | Errors, quotas, latency | Retry/timeout, tracing, incident runbooks |
| Business partner | Use cases, integration prerequisites | SLAs, migration, support process |

Không cần viết bảy bộ schema độc lập. Thay vào đó, **một nguồn hợp đồng có cấu trúc**, các guide được biên tập theo mục tiêu và những liên kết đúng chỗ thường giảm maintenance hơn.

### Thông điệp cần nhất quán

Nếu OpenAPI nói `quantity.minimum=1`, quickstart không được gửi `quantity=0` như ví dụ thành công. Nếu guide nói client nên retry POST với key cũ, schema phải khai header phù hợp; backend phải thật sự thực thi rule ấy.
## 21. Design-first: mô tả hợp đồng trước khi viết handler

**Design-first** là cách nhóm xác định và review hợp đồng API trước khi triển khai backend.

~~~mermaid
flowchart TD
    A["Nhu cầu tích hợp"] --> B["Thiết kế tài nguyên và workflow"]
    B --> C["OpenAPI + example + guide draft"]
    C --> D["Review với consumer / security / SRE"]
    D --> E["Mock hoặc prototype"]
    E --> F["Implement server + SDK"]
    F --> G["Contract tests + E2E tests"]
    G --> H["Publish cùng release"]
~~~

### Lợi ích

- Frontend, backend và đối tác có thể thống nhất interface trước khi code cố định.
- Có thể phát hiện request thiếu field, URI khó dùng và lỗi không rõ.
- SDK/mock và test có thể bắt đầu từ contract dự thảo.
- Security reviewer đánh giá auth/scope và dữ liệu nhạy cảm sớm.
- Breaking changes được nhận diện trước khi có nhiều consumer.

### Giới hạn

- Spec được duyệt vẫn có thể khó triển khai với SLO/transaction thật.
- Ví dụ giả có thể bỏ qua lỗi và trạng thái biên.
- Nếu code không tuân theo spec, design-first tạo cảm giác an toàn giả.
- Review chỉ nhìn schema không thể hiểu hết nghiệp vụ.

**Design-first không chỉ là viết YAML trước.** Phải gắn tài liệu với implementation, contract tests và guide.

## 22. Code-first: trích đặc tả từ code và annotation

**Code-first** lấy route/controller/DTO/framework annotations để sinh ra OpenAPI:

~~~text
Controller + DTO + annotations
    ↓
OpenAPI generator
    ↓
API reference / client generation / checks
~~~

### Điểm mạnh

- Giảm việc nhập lại kiểu dữ liệu và tên field bằng tay.
- Dễ sinh spec liên tục trong build/CI.
- Nếu generator được cấu hình đúng, spec có thể phản ánh nhiều chi tiết thực của code.
- Hữu ích khi chuẩn hóa một API đã tồn tại.

### Những điều generator có thể không biết

- `totalAmountMinor` là đơn vị nhỏ của loại currency nào.
- Khi dùng lại `Idempotency-Key` nào thì bị `409`.
- Vì sao `504` không chứng minh đơn chưa commit.
- Bảo đảm quyền theo tenant và object ở tầng nghiệp vụ.
- Retry window và thứ tự webhook events.
- Job deadline, result TTL và cách đối soát.
- SLO, rate limit và gateway-generated responses.
- Lý do nên gọi endpoint A trước endpoint B.

Generator cũng có thể bỏ sót middleware hoặc ghi `nullable/required` không khớp runtime. Vì vậy **code-first không tự sinh ra tài liệu tích hợp hoàn chỉnh**.

## 23. Mô hình lai và câu hỏi “nguồn sự thật nằm ở đâu?”

Một nhóm có thể:

- Thiết kế contract chính bằng OpenAPI trước.
- Sinh server interfaces hoặc client types từ một phần contract.
- Trích runtime annotations để so sánh với spec đã duyệt.
- Viết quy trình nghiệp vụ bằng guide riêng.
- Validate ví dụ và kiểm thử behavior trên sandbox.
- Cùng version control spec, SDK và guide theo một release.

Câu hỏi quan trọng không phải ai viết YAML trước, mà là:

> **Ai có quyền quyết định tên/kiểu field, ai quyết định semantics, và điều gì cảnh báo khi code–spec–docs khác nhau?**

| Thành phần | Nguồn quản trị cần xác định | Cách xác minh |
| --- | --- | --- |
| Path/method/parameters | Approved API contract | Route tests + OpenAPI diff |
| Types, required, nullability | Approved schema | Request/response conformance |
| State transition | Business contract | Scenario + invariant tests |
| Authentication/scope | Security policy + spec | Authn/authz tests |
| Gateway limits | Edge config + docs policy | End-to-end probes |
| Client SDK behavior | SDK release + contract | Compatibility tests |
| Onboarding workflow | Curated guide | Quickstart sandbox test |
| Migration/version | Release policy | Consumer coverage + notices |

Không nên có hai nơi cùng tùy ý chỉnh `required` hay định nghĩa lại HTTP status rồi mong các bên tự đồng bộ.

## 24. Tài liệu phải được quản lý phiên bản và truy vết

Một workflow phát hành:

~~~text
Contract revision
  ↔ backend implementation revision
  ↔ SDK / test fixture revision
  ↔ API reference revision
  ↔ human guides / changelog revision
~~~

Không bắt buộc tất cả cùng một repo, nhưng **phải truy vết được** một bản API đang phát hành ứng với những đặc tả, SDK và hướng dẫn nào.

Một pull request thay đổi API nên giải thích:

- Schema/operation nào thay đổi?
- Consumer/version nào bị ảnh hưởng?
- Hành vi cũ khi field vắng mặt còn giữ không?
- Lỗi, auth, rate limit hoặc performance có đổi không?
- Đã cập nhật examples, quickstart và migration guide chưa?
- Backend, gateway, event consumers, SDK và docs được rollout theo thứ tự nào?
- Có thể rollback an toàn không, kể cả dữ liệu đã tạo?

### Phân biệt version của specification format với API contract

~~~yaml
openapi: 3.1.0
info:
  version: 1.2.0
~~~

`openapi` là phiên bản định dạng mà tooling phải hiểu; `info.version` là phiên bản tài liệu/hợp đồng do provider công bố. Nó không mặc nhiên trùng với URL `/v1`, tên package SDK hay build number backend.

## 25. Tự động kiểm tra trong CI: nhiều lớp bổ sung nhau

Một pipeline minh họa:

~~~mermaid
flowchart TD
    A["Pull request: spec/docs/code"] --> B["Parse và validate OpenAPI"]
    B --> C["Lint conventions và completeness"]
    C --> D["Compare với contract phát hành"]
    D --> E["Validate JSON/HTTP examples"]
    E --> F["Generate preview reference + SDK smoke build"]
    F --> G["Provider contract tests"]
    G --> H["Consumer compatibility tests"]
    H --> I["Guide smoke test + links"]
    I --> J["Review + publish"]
~~~

| Kiểm tra | Giúp phát hiện | Không tự chứng minh |
| --- | --- | --- |
| Parser/validator | Cú pháp và cấu trúc OpenAPI | Hành vi backend đúng |
| Linter | Thiếu operationId, mô tả, security metadata | Business semantics đúng |
| Contract diff | Rủi ro field/route/status thay đổi | Mọi client cũ hoạt động |
| Example validation | Payload mẫu khớp schema | Example chạy được với account thật |
| Mock | Client dùng đúng cấu trúc cơ bản | Auth, persistence và side effects |
| Provider test | Phần runtime được kiểm thử khớp contract | Tất cả workflow phức tạp đúng |
| Consumer test | Nhu cầu của consumer tham gia vẫn được đáp ứng | Những consumer chưa được biết |
| E2E sandbox | Các bước cơ bản gọi được | Production SLO luôn đạt |
| Link/style check | Link, anchor, formatting hỏng | Nội dung không mâu thuẫn |

Tự động hóa phát hiện lỗi **có thể định nghĩa và đo được**, còn review chuyên môn cần kiểm tra ngữ nghĩa và việc sử dụng đúng.

### Lint không giống validation

Spec có thể hợp lệ với một operation tên `doStuff` và mô tả `200 OK`, nhưng API reference rất kém hữu ích. Linter tổ chức có thể yêu cầu operationId duy nhất, field descriptions, security metadata, errors, examples và naming thống nhất.

Tuy nhiên không nên ép “mọi POST đều có Idempotency-Key” hoặc “mọi operation đều trả 201” bằng quy tắc cứng: chuẩn review phải phù hợp **semantics của từng operation**.
## 26. Kiểm thử contract: runtime thực có tuân thủ đặc tả?

Spec khai:

~~~yaml
quantity:
  type: integer
  minimum: 1
~~~

Nhưng server có thể nhận `quantity=0` và tạo đơn như bình thường. Một provider contract test sẽ phát hiện sự lệch này nếu nó thực sự gọi handler/backend ở một môi trường kiểm thử phù hợp.

Các lớp test có thể gồm:

1. **Request validation:** required, type, enum, length, media type.
2. **Response conformance:** status, headers, body theo schema.
3. **Authentication:** yêu cầu credential phù hợp, phân biệt `401`/`403`.
4. **Object authorization:** không thể đọc/ghi tài nguyên tenant khác.
5. **Errors:** `Problem Details` hoặc schema lỗi ổn định, không rò secret.
6. **Idempotency:** cùng ý định POST không tạo hai resource.
7. **Caching:** ETag/`304`, `Cache-Control`, `Vary` theo contract.
8. **Async:** `202`, status resource và terminal outcomes.
9. **Quota/limits:** `429`, payload size, page size, timeout.
10. **Version:** client cũ vẫn hoạt động trong phạm vi hỗ trợ.

### Mã giả kiểm thử endpoint

~~~python
def test_create_order_contract(api):
    data = {
        "customerId": "cus_104",
        "items": [{"sku": "SKU-A", "quantity": 2}]
    }
    headers = {"Idempotency-Key": "contract-test-001"}

    first = api.post("/v1/orders", json=data, headers=headers)
    assert first.status_code == 201
    assert first.headers.get("Location")
    assert isinstance(first.json()["id"], str)

    repeated = api.post("/v1/orders", json=data, headers=headers)

    # Hợp đồng cụ thể phải nói response của lần lặp có status nào.
    assert repeated.json()["id"] == first.json()["id"]
~~~

Ví dụ giả định `api` là test client fixture, không thể chạy độc lập như mã production. Không tự giả định replay luôn trả `201` hoặc mọi provider đều giữ nguyên response bytes.

### Test schema chưa kiểm tra hết business invariant

API có thể trả body hợp lệ nhưng tạo hai đơn khi timeout/retry; hoặc không thực hiện đúng số lượng tồn kho. Cần kiểm thử nghiệp vụ và state, không chỉ assert JSON đúng kiểu.

## 27. Consumer-driven tests phát hiện điều mà spec diff có thể bỏ sót

Một API có nhiều consumer:

| Consumer | Phụ thuộc thực tế |
| --- | --- |
| Mobile SDK cũ | JSON deserializer strict |
| ERP adapter | Chỉ forward field đã biết |
| Admin app | Chuyển trạng thái theo enum đóng |
| Webhook receiver | Unknown event type bị reject |
| Data pipeline | Tự động lưu mọi field trả về |
| Partner batch | Sử dụng pagination/cursor trong nhiều giờ |

Provider thêm field `fulfillmentChannel` vào response. OpenAPI diff báo **optional property added**, nhưng một SDK cũ reject unknown properties. **Consumer-driven contract tests** cần thử chính consumer hoặc phiên bản tương đương với payload mới.

Consumer tests không tự bảo đảm tất cả consumer ngoài hệ thống đã được bao phủ. Cần inventory đối tác/SDK, chính sách hỗ trợ và migration khi phát hiện những phụ thuộc thực.

### Một ngộ nhận cần tránh

Có một test của consumer không có nghĩa provider phải giữ mọi phụ thuộc ngoài hợp đồng mãi mãi. Test phát hiện tương tác thực; nhóm kỹ thuật quyết định **có cam kết hỗ trợ hay cần thông báo deprecation/version**.

## 28. Sinh SDK từ đặc tả: tiết kiệm công sức nhưng không tự đủ chức năng

Một công cụ có thể sinh:

~~~text
OrdersApi.createOrder(...)
OrdersApi.getOrder(...)
CreateOrder
Order
Problem
~~~

Tùy ngôn ngữ, config và generator version, còn các câu hỏi:

- `operationId` có tạo tên method dễ hiểu không?
- Unknown enum/field xử lý thế nào?
- Optional/nullable được biểu diễn đúng không?
- Auth token cấp, refresh, rotate và lưu ở đâu?
- Lỗi transport khác HTTP error thế nào?
- Có tổng deadline và per-attempt timeout không?
- Có tự retry nhầm POST có side effect không?
- `Retry-After` được xử lý thế nào?
- Pagination có iterator đúng quy tắc cursor không?
- Streaming có tải toàn body vào RAM không?
- SDK có thể chạy với server phiên bản trước trong rolling deploy không?
- Logs có lộ token/signed URL không?

**SDK sinh tự động không thay thế lớp reliability và security của client thực tế.** Nó cần test riêng và tài liệu sử dụng phù hợp.

### Hướng dẫn SDK nên ở cấp hành động

~~~text
Khởi tạo client (base URL, credential)
→ createOrder(payload, idempotency key)
→ xử lý result hoặc unknown outcome
→ getOrder(id) / reconciliation
→ xử lý errors, rate limits, deadlines
~~~

Không nên chỉ cung cấp danh sách lớp generated code và gọi đó là quickstart.

## 29. Mock và sandbox hỗ trợ tích hợp, nhưng phải phân biệt rõ

Từ spec, nhóm có thể dựng mock:

~~~text
POST /orders → 201 + fixture
GET /orders/ord_517 → 200 + fixture
~~~

Mock giúp xây UI, test serializer và khám phá contract trước khi backend sẵn sàng. Tuy nhiên:

- Mock có thể luôn trả thành công dù body sai.
- Không bảo đảm transaction, idempotency hoặc rollback semantics.
- Không mô phỏng `504` sau commit.
- Không kiểm tra object-level authorization.
- Không chứng minh rate limits hoặc latency.
- Không chứa đủ job statuses, webhook retries, pagination races.
- Dễ tạo cảm giác “SDK tích hợp đã xong” khi mới parse JSON.

Sandbox chạy backend giả lập hoặc môi trường tách biệt có thể thực tế hơn mock, nhưng cũng thường có giới hạn khác production.

### Tài liệu cần chỉ ra khác biệt có ý nghĩa

| Khía cạnh | Mock | Sandbox | Production |
| --- | --- | --- | --- |
| Dữ liệu | Fixtures cố định | Dữ liệu thử nghiệm/giả | Dữ liệu thực theo quyền |
| Authentication | Có thể mô phỏng | Token thử nghiệm | Chính sách thật |
| Side effects | Thường không | Giới hạn hoặc mô phỏng | Tác động nghiệp vụ thật |
| Thời gian/latency | Có thể giả lập | Có thể khác | Theo SLO/traffic thực |
| Webhook/retry | Thường giản lược | Có thể khác | Hợp đồng đã công bố |
| Quota | Có thể không có | Giới hạn thử nghiệm | Theo plan/tenant |

Đừng dùng mock để chứng minh khả năng bảo mật hay độ tin cậy khi nó không triển khai các cơ chế đó.

## 30. Ví dụ phải được xác minh, không chỉ trông hợp lý

Những ví dụ thường lỗi thời khi API phát triển:

- Field đã đổi tên hoặc chuyển từ optional thành required.
- Header mới được bắt buộc.
- Base URL sandbox thay đổi.
- Token flow hoặc scope đã được cập nhật.
- Response status không còn đúng.
- Enum mới không được fixtures hỗ trợ.
- ID test data đã bị xóa.
- Link tới operation bị đổi.
- Ví dụ chứa ngày/timezone khiến kết quả lệch.

Quy trình duy trì ví dụ:

1. Cất request/response fixtures trong version control theo contract.
2. Validate JSON/YAML example theo schema.
3. Chạy quickstart quan trọng trên sandbox/test environment.
4. Không để token/secret thật trong lệnh được chia sẻ.
5. Kiểm tra status/headers/body và ý nghĩa outcome.
6. Hiển thị docs preview trong PR.
7. Kiểm tra link, anchors, code formatting và version label.
8. Khi đổi field, cập nhật các guide dùng nó trong cùng release.

### Không chạy tác vụ nguy hiểm lên production để kiểm chứng docs

Ví dụ `POST /refunds` hoặc `DELETE /customers` nên được kiểm thử bằng sandbox/fixtures và kiểm soát chặt. Một quickstart không cần tạo thanh toán thật chỉ để “có phản hồi 201”.

### Tránh ví dụ hợp lệ về schema nhưng mơ hồ về ngữ nghĩa

`createdFrom=2026-11-01` và `createdTo=2026-11-27` cần nói rõ timezone, inclusive/exclusive boundaries và tác động của pagination, không chỉ rằng đó là hai chuỗi định dạng ngày.

## 31. Documentation drift: khi các trang không còn phản ánh runtime

**Documentation drift** xảy ra khi tài liệu thay đổi chậm hơn API thực hoặc nhiều nguồn tài liệu đi theo các lịch phát hành khác nhau.

Ví dụ:

~~~text
OpenAPI: createOrder trả 201
Backend: một nhánh trả 200
Gateway: trả 504 khi upstream timeout
Quickstart: chỉ nói nhận 201
SDK: tự coi mọi non-201 là failure
~~~

Hậu quả: client có thể tự retry, tạo trùng dữ liệu hoặc báo lỗi sai dù server tạo đơn thành công.

### Dấu hiệu drift thường gặp

- Endpoint bị xóa nhưng portal vẫn hiển thị.
- Spec ghi field required, backend chấp nhận vắng mặt.
- Guide nói error code cũ đã bị đổi.
- SDK mới được phát hành nhưng docs dùng constructor cũ.
- Sandbox và production trả response không giống.
- Footer trang ghi version khác URL thực tế.
- Security scopes trong guide khác gateway config.
- Changelog có breaking change nhưng migration guide chưa có.

### Cách phát hiện

- Generate API reference từ approved spec có revision rõ.
- Compare runtime routes/response schemas với spec trong CI.
- Chạy smoke tests với quickstart.
- Check links và code samples.
- Theo dõi support tickets liên quan đến docs.
- Review doc trong cùng PR/release khi code thay đổi API.
- Có owner cho từng nhóm trang và thời hạn kiểm tra định kỳ.

**Drift không thể được xử lý chỉ bằng một nút “Regenerate docs”** nếu phần thiếu là business semantics, auth policy hoặc workflow guide đã cũ.

## 32. Phiên bản và migration guide: tài liệu cho thời gian chuyển tiếp

Khi API từ v1 sang v2, người tích hợp cần biết:

- Khi nào version mới khả dụng?
- Version cũ được hỗ trợ tới thời điểm nào?
- Endpoint/field nào bị thay đổi hoặc deprecated?
- Client phải đổi mã nguồn ra sao?
- Có thay đổi không tương thích ở error/status hay không?
- Sandbox nào hỗ trợ test trước?
- Có cần nâng SDK, credential hoặc webhook subscription không?
- Có thể chạy hai version song song trong một khoảng không?
- Khi rollback, client/đơn đã tạo ở version mới có bị ảnh hưởng không?

### Changelog, release notes và migration guide khác nhau

| Artifact | Vai trò |
| --- | --- |
| **Changelog** | Liệt kê thay đổi giữa các bản |
| **Release notes** | Nêu tác động, thời điểm, điểm đáng chú ý |
| **Migration guide** | Hướng dẫn cụ thể từ API/SDK cũ sang mới |
| **Deprecation policy** | Cách thông báo và thời hạn hỗ trợ |
| **Versioned reference** | Tra đúng field/endpoint của phiên bản đang dùng |

Một migration guide tốt có **before/after examples** và giải thích cách xử lý giá trị thiếu, trạng thái mới hoặc hành vi cũ khác.

~~~text
v1: GET /v1/orders/{id}
v2: GET /v2/orders/{id}
Migration:
  - field orderTotal đổi thành totalAmountMinor
  - amount chuyển sang đơn vị nhỏ (nếu đây là thay đổi thật)
  - enum status có thêm value on_hold
  - client phải có unknown-status fallback
~~~

Ví dụ trên minh họa một **thay đổi breaking**, không nên đưa vào v1 mà không có chiến lược tương thích. Changelog một dòng “v2 released” không đủ để consumer migrate an toàn.
## 33. Kiến trúc thông tin của một developer portal dễ dùng

Một portal có thể chứa rất nhiều nội dung mà vẫn khó tìm nếu không có cấu trúc phù hợp. Nên tổ chức theo **hành trình người đọc** và **khả năng tìm kiếm chính xác**.

Ví dụ:

~~~text
Developer Portal
├─ Overview
│  ├─ API làm được gì / giới hạn nghiệp vụ
│  ├─ Môi trường và điều kiện truy cập
│  └─ Các mô hình tích hợp
├─ Getting Started
│  ├─ Đăng ký sandbox / cấp credential
│  ├─ Tạo request đầu tiên
│  └─ Kiểm tra kết quả
├─ Guides
│  ├─ Authentication và authorization
│  ├─ Create → Confirm → Read order
│  ├─ Pagination / filtering
│  ├─ Errors, retries, idempotency
│  ├─ Async jobs / webhooks
│  └─ Security / limits / observability
├─ API Reference (sinh từ approved spec)
│  ├─ Orders
│  ├─ Jobs
│  └─ Events/Webhooks
├─ SDKs & Examples
├─ Versions, Changelog & Migrations
└─ Troubleshooting, Status & Support
~~~

Các đường dẫn trong portal nên trả lời hai kiểu tìm kiếm:

- **Theo mục tiêu:** “Làm sao xuất báo cáo 100.000 đơn?” → guide workflow.
- **Theo chi tiết:** “`quantity` có minimum bao nhiêu?” → API reference/schema.

### Một số nguyên tắc trình bày

1. Quickstart không bắt người dùng đọc toàn bộ OpenAPI trước.
2. Reference cho phép tìm theo `operationId`, path, HTTP method, field và error code.
3. Mỗi guide liên kết tới operation/schema tương ứng trong reference.
4. Trang version hiển thị rõ người đọc đang xem hợp đồng nào.
5. Ví dụ được copy thuận tiện nhưng luôn dùng placeholder, không có secret thật.
6. Lỗi có đường sang troubleshooting, retry và security guide.
7. Câu trả lời “khi nào nên dùng endpoint này?” không bị giấu trong mô tả dài hàng trăm dòng.
8. Trang cho partner biết environment, support channel và escalation phù hợp.

### Không trộn reference và guide thành một cuộn nội dung vô tận

API reference nên có khu vực xem schema đầy đủ. Guide nên ngắn gọn theo mục tiêu và dẫn tới reference thay vì sao chép tất cả field. Khi cần nội dung chuyên sâu, chia bài riêng và liên kết qua lại.

## 34. Mức chi tiết của tài liệu phải tương ứng rủi ro tích hợp

Không phải mọi operation cần hàng chục trang mô tả. Một GET chỉ đọc dữ liệu công khai có thể cần reference và ví dụ cơ bản. Một POST tạo thanh toán hoặc webhook nhiều tenant cần guide chi tiết hơn.

| Đặc điểm operation | Vì sao tăng nhu cầu tài liệu |
| --- | --- |
| Có side effect không thể đảo dễ dàng | Phải mô tả retry, idempotency, unknown outcome |
| Liên quan dữ liệu cá nhân/tài chính | Cần field-level auth, retention, audit |
| Có workflow nhiều trạng thái | Cần state machine, terminal/error outcomes |
| Có processing dài | Cần timeout, deadline, polling và job result TTL |
| Giao tiếp với hệ thống ngoài | Cần consistency, ordering, delivery/replay semantics |
| Có nhiều consumer/SDK versions | Cần compatibility, migration, fallback |
| Có cache hoặc pagination | Cần semantics consistency và cursor rules |
| Có SLA/quota nghiêm ngặt | Cần rate limit, backpressure và retry policy |

### Một trang hướng dẫn có thể khác một trang tham chiếu

Với `GET /v1/currencies`, reference có thể là đủ cho nội dung cơ bản. Với `POST /v1/payments`, dù schema ngắn, hướng dẫn **không được bỏ qua** side effects, reconciliation và giới hạn retry.

Nguyên tắc: **ưu tiên tài liệu cho các quyết định mà consumer có thể làm sai gây hậu quả nghiêm trọng**.

## 35. Bảo mật và quyền riêng tư trong tài liệu API

Một OpenAPI document có thể vô tình trở thành nguồn rò thông tin nếu được tự động xuất bản không có review:

- Internal-only endpoints và hostnames trong `servers`.
- Ví dụ chứa access token, refresh token hoặc API key thật.
- Dữ liệu cá nhân thật trong sample payload.
- Error descriptions lộ stack trace hoặc tên hạ tầng.
- Operation nội bộ được gắn nhầm vào public tag.
- Scope cao được gợi ý trong quickstart mà không cần thiết.
- Signed URLs và webhook secrets trong logs hoặc ví dụ.

### Biện pháp trước khi xuất bản

1. Tách **public contract** và **internal-only contract** theo quyền, không chỉ ẩn bằng CSS.
2. Dùng fictional test data, placeholder rõ và kiểm tra secret scanning.
3. Review field/classification và phạm vi các example.
4. Ghi đúng auth flow/scopes, không khuyến nghị token quyền tối đa.
5. Mô tả TLS, webhook signing và secret rotation theo phương thức thực tế.
6. Không đưa internal host/SQL/stack trace vào public Problem Details example.
7. Dùng sandbox credential riêng; không để hướng dẫn đề nghị hard-code token.
8. Khi generate SDK/docs, kiểm tra build artifacts có chứa secret không.
9. Kiểm tra access control của developer portal hoặc private partner docs.
10. Có quy trình cập nhật security guidance khi chính sách thay đổi.

### Một điểm thường bị bỏ quên: copy command và shell history

Lệnh cURL ví dụ dùng `YOUR_ACCESS_TOKEN` giúp dễ hiểu. Trong tài liệu production nên hướng dẫn quản lý secret phù hợp môi trường, thay vì khuyến khích đưa credential thật vào URL, commit hoặc terminal history được đồng bộ. Các ví dụ dễ copy không được đánh đổi an toàn.

## 36. Case study: đặc tả đúng nhưng đối tác vẫn tạo trùng đơn

**Bối cảnh:** Orders API cung cấp `POST /v1/orders` và `GET /v1/orders/{id}`. Đội backend viết OpenAPI đầy đủ về schema, response `201`, `409` và `504`, rồi tự động sinh API reference. Đối tác có thể gửi request thành công trong sandbox.

### Sự cố

Trong production, network gateway chậm:

~~~mermaid
sequenceDiagram
    participant P as Partner Client
    participant G as Gateway
    participant O as Orders Service
    participant D as Orders DB
    P->>G: POST /orders
    G->>O: Forward
    O->>D: INSERT + COMMIT order 517
    D-->>O: Commit thành công
    Note over G: Gateway chờ upstream quá hạn
    G-->>P: 504 Gateway Timeout
    P->>G: POST lại như request mới
    G->>O: Forward lần hai
    O->>D: INSERT + COMMIT order 518
    D-->>O: Commit thành công
    O-->>P: 201 Created order 518
~~~

Đối tác hiểu `504` là “đơn chưa tạo” vì API reference chỉ liệt kê status mà **không có hướng dẫn kết quả chưa xác định**. Backend cũng chưa bảo đảm idempotency cho operation, nên xảy ra duplicate.

### Vì sao chỉ sửa OpenAPI chưa đủ?

Nếu bổ sung một header `Idempotency-Key` trong spec nhưng backend chưa triển khai:

- Client có thể gửi key nhưng server bỏ qua.
- SDK sinh ra thêm parameter nhưng không chống duplicate.
- Test schema vẫn pass.
- Hành vi thực không đạt hợp đồng.

### Phương án khắc phục có nhiều lớp

1. **Behavior:** backend lưu và kiểm tra idempotency theo scope/key/payload, với atomic handling và TTL rõ.
2. **Machine-readable:** OpenAPI khai header, các response và schema lỗi/lookup liên quan.
3. **Human guide:** hướng dẫn dùng cùng key cho cùng ý định, cách đối soát sau timeout và giới hạn retry.
4. **SDK:** có API cho caller cấp key, xử lý transport timeout mà không giả HTTP `504` khi không có response.
5. **Tests:** tạo tình huống commit trước khi gateway timeout, retry cùng key và chứng minh chỉ một đơn.
6. **Observability:** liên kết request ID, order ID, idempotency key theo cách an toàn và metrics duplicate prevention.
7. **Release:** cập nhật reference/quickstart/error guide cùng với backend; thông báo nếu behavior trước đây không bảo đảm.

### Cặp tài liệu trước và sau

| Trước sự cố | Sau khi sửa |
| --- | --- |
| Spec ghi `201/504` nhưng thiếu header | Spec có `Idempotency-Key` và errors |
| Quickstart chỉ nêu trường hợp thành công | Quickstart có bước đối soát |
| SDK tự retry như request mới | SDK cho retry theo key và deadline |
| CI chỉ validate JSON schema | Contract tests có failure-after-commit |
| `504` bị hiểu là rollback | Guide nói rõ unknown outcome |
| Support không có mã tra cứu | Correlation ID và runbook hỗ trợ |

**Bài học:** Đặc tả máy đọc được và tài liệu cho con người phải được kết nối bằng **hành vi đã được triển khai, kiểm thử và duy trì**. Không loại nào tự thay loại còn lại.

## 37. Quy trình review một bộ tài liệu trước khi phát hành

Một lần review không nên chỉ hỏi “OpenAPI có build được không?”. Nên xem ba chiều:

### A. Hợp đồng có cấu trúc

- Mọi public endpoint/method có được định nghĩa không?
- Request/response media types và status có khớp thực tế?
- Required/nullable/default được biểu đạt đúng?
- Path/query/header parameter rõ ràng?
- Schemas tái sử dụng, `operationId` duy nhất, không có `$ref` hỏng?
- Auth/security metadata đúng phạm vi?
- Examples hợp lệ và không chứa secret?

### B. Hướng dẫn có thể làm theo

- Quickstart có nêu tiền điều kiện và kết quả mong đợi?
- Có workflow từ request đầu tới outcome cuối?
- Có hướng dẫn retry/timeout/idempotency cho operation ghi?
- Có lỗi phổ biến, troubleshooting và link tới reference?
- Có hướng dẫn async/webhook/pagination nếu API hỗ trợ?
- Có đường migration/versioning rõ?
- Người đọc phân biệt sandbox, mock và production?

### C. Hành vi có thể kiểm chứng

- Provider contract tests có chạy với backend thật ở môi trường test?
- Consumer SDKs quan trọng có thử với payload mới?
- Gateway, authz, rate limit và caching đã kiểm tra?
- Example cURL có chạy được và phản hồi đúng?
- Liên kết/anchors không hỏng?
- Không có trang dùng field/status đã bị xóa?
- Có metrics/owners để xử lý documentation drift sau phát hành?

Review này nên **tỷ lệ thuận với mức rủi ro**, không áp một quy trình nặng như nhau cho mọi sửa lỗi chính tả.
## 38. Những ngộ nhận thường gặp về đặc tả và tài liệu tích hợp

| Ngộ nhận | Vì sao không đúng | Cách tiếp cận phù hợp |
| --- | --- | --- |
| “Có OpenAPI thì không cần quickstart” | Spec không dẫn người mới qua auth và workflow | Guide có bước và kết quả mong đợi |
| “Có README là không cần spec” | Văn xuôi khó dùng để sinh SDK/validate nhất quán | Đặc tả có cấu trúc cho interface |
| “OpenAPI hợp lệ thì API đúng” | Parser không gọi backend và kiểm tra state | Provider/contract tests |
| “JSON Schema thể hiện mọi business rule” | Không tự biết tenant, inventory, idempotency | Business invariant tests và guide |
| “Có `securitySchemes` là an toàn” | Không bảo đảm runtime kiểm tra object/tenant | Authn/authz tests và security guide |
| “`bearerFormat: JWT` nghĩa tool tự cấp token” | Chỉ gợi ý định dạng token | Hướng dẫn flow, scope, audience |
| “`default` trong schema tự điền input” | Không phải validator/runtime nào cũng áp default | Mô tả và triển khai default thật |
| “`required` và non-null giống nhau” | Presence và nullability là hai điều khác | Schema đúng theo spec version |
| “Có response `504` nghĩa mọi timeout là 504” | Client có thể không nhận HTTP response | Transport error guide riêng |
| “Có field Idempotency-Key là chống trùng” | Header không tự thực thi transaction | Idempotency implementation/test |
| “SDK generator xử lý mọi retry đúng” | Retry side effects cần chính sách nghiệp vụ | SDK guide + safe retry tests |
| “Mock pass là production sẵn sàng” | Mock không phản ánh auth/state/tải | Sandbox và E2E conformance |
| “Spec code-first không thể drift” | Generator có thể bỏ sót gateway/biz semantics | Review và runtime comparison |
| “Design-first loại bỏ cần QA” | Implement có thể lệch hợp đồng | Automated + scenario tests |
| “OpenAPI diff xanh nghĩa không breaking” | Hành vi/enum/strict SDK có thể phá client | Consumer compatibility tests |
| “Quickstart chỉ cần request thành công” | Người dùng sẽ gặp lỗi, timeout và quyền | Negative cases + troubleshooting |
| “Tài liệu auth chỉ cần `401`/`403`” | Người dùng chưa biết lấy/renew token | Auth setup và permissions guide |
| “`202 Accepted` nghĩa job đã xong” | Chỉ là đã nhận xử lý | Job status/terminal guide |
| “Webhook có schema nghĩa giao đúng một lần” | Network có duplicate/reorder/gap | Delivery and reconciliation policy |
| “Cursor là số offset để tự cộng” | Opaque cursor có scope/TTL/consistency | Pagination guide thực |
| “Response example có thể chứa secret thật” | Rò token hoặc PII qua docs | Sanitized fixtures và secret scan |
| “Cache không liên quan đến tài liệu” | ETag/Vary/TTL ảnh hưởng dữ liệu client thấy | Cache semantics và tests |
| “Mọi người phải đọc cùng một danh sách endpoints” | Nhu cầu beginner/architect/QA khác nhau | Portal theo mục tiêu + reference |
| “Changelog một dòng đủ cho breaking change” | Consumer cần trước/sau và cách migrate | Migration guide + notices |
| “Tự động regenerate docs là sửa hết drift” | Semantics văn xuôi có thể vẫn sai | Có owner, review và smoke tests |
| “API reference ghi 200 tức nghiệp vụ thành công” | GET job failed cũng có thể trả 200 | Phân biệt HTTP và business status |
| “Càng nhiều mô tả càng tốt” | Thông tin lặp dễ mâu thuẫn, khó tìm | Một nguồn structured + guide liên kết |
| “Tài liệu ra xong là kết thúc” | API, SDK, quyền và quota luôn tiến hóa | Cùng lifecycle version và telemetry |

## 39. Checklist cho một bộ tài liệu API phục vụ tích hợp

### Đặc tả máy đọc được

- [ ] Chọn đúng ngôn ngữ đặc tả cho giao thức: OpenAPI, JSON Schema, AsyncAPI, Protobuf hoặc lựa chọn tương đương.
- [ ] Khai đúng phiên bản **định dạng** và **API contract**.
- [ ] Public paths/methods có `operationId` rõ, không trùng.
- [ ] Path/query/header parameters có nơi đặt, kiểu, required và default hợp lý.
- [ ] Request/response content types và schemas chính xác.
- [ ] Field required, nullable, enum, min/max, format và semantic descriptions được kiểm tra.
- [ ] HTTP responses gồm thành công, validation, auth, conflict, rate và các lỗi có thể quan sát.
- [ ] Error schema và mã lỗi ổn định được định nghĩa khi API hỗ trợ.
- [ ] Security schemes được khai đủ, không giả định tự thực thi authorization.
- [ ] Có example có căn cứ, không chứa secret hoặc dữ liệu cá nhân thật.
- [ ] Schemas/parameters/responses tái sử dụng qua `$ref` khi phù hợp.
- [ ] Spec parse và lint trong CI; so sánh diff với bản đang phát hành.
- [ ] Tài liệu reference được sinh từ **approved contract**, không sửa tay làm mất nguồn gốc.

### Hướng dẫn cho con người

- [ ] Có overview nói API giải quyết nhu cầu nghiệp vụ nào và những giới hạn chính.
- [ ] Có quickstart từ credential tới request và kết quả có thể xác minh.
- [ ] Có hướng dẫn tách sandbox/mock/production và dữ liệu thử nghiệm.
- [ ] Có auth flow, token scope, tenant policy và secret handling.
- [ ] Có workflow guides cho các use cases quan trọng, không chỉ bảng field.
- [ ] Có ví dụ HTTP/cURL/SDK hợp lệ, copy được và được kiểm tra.
- [ ] Có bảng lỗi: nguyên nhân, retryability, hành động tiếp theo.
- [ ] Có hướng dẫn timeout/idempotency và đối soát cho request có side effect.
- [ ] Có pagination/filter/sort/consistency guide nếu API cung cấp list.
- [ ] Có async job/polling/result TTL guide nếu có tác vụ dài.
- [ ] Có webhook signature, retry, dedup, replay/reconciliation nếu cung cấp events.
- [ ] Có cache/ETag, quota, rate limit và SLO khi đó là điều kiện tích hợp.
- [ ] Có versioning, changelog, deprecation policy và migration guide.
- [ ] Các guide liên kết tới đúng operation/schema, không sao chép tùy tiện.

### Xác minh và vận hành

- [ ] Provider contract tests chạy với backend phù hợp, không chỉ mock.
- [ ] Consumer/SDK phiên bản được hỗ trợ được kiểm tra tính tương thích.
- [ ] Có negative tests cho authentication, object authorization và validation.
- [ ] Có test cho lỗi timeout sau commit nếu operation có side effect.
- [ ] Quickstart cốt lõi được thử trên sandbox/test environment.
- [ ] Link/anchors, examples, version labels được kiểm tra tự động.
- [ ] Public documentation không lộ endpoint nội bộ, token hoặc PII.
- [ ] Gateway, backend, SDK và tài liệu có kế hoạch phát hành đồng bộ.
- [ ] Có owner chịu trách nhiệm duy trì từng phần nội dung.
- [ ] Có cách phát hiện documentation drift sau release.
- [ ] Có runbook cho incident liên quan đến API và đường liên hệ hỗ trợ.
- [ ] Thay đổi breaking có thông báo, migration và thời hạn rõ.
- [ ] Tiêu chí hoàn tất không chỉ là “spec build xanh”, mà còn là **client dùng được và xử lý đúng**.

## 40. Tự luyện: chọn tài liệu và kiểm chứng phù hợp

**Tình huống A — Spec đầy đủ nhưng người mới không gọi được.** OpenAPI đã khai bearer auth, nhưng đối tác hỏi “lấy token ở đâu?”. Thiếu loại tài liệu nào?

**Gợi ý:** Hướng dẫn authentication onboarding: đăng ký, flow cấp token, scopes, môi trường và rotation. `securitySchemes` không tự cấp credential.

**Tình huống B — Schema đúng nhưng server trả sai.** OpenAPI nói `POST /orders` trả `201`, backend một nhánh trả `200`. Linter có chắc phát hiện không?

**Gợi ý:** Không. Cần provider contract/runtime test so status và response thực với đặc tả.

**Tình huống C — Field mới có default.** Schema ghi `default: true` cho `notifyCustomer`, server cũ bỏ qua field vắng mặt. Có chắc validator tự thêm true không?

**Gợi ý:** Không. `default` là annotation/metadata trong nhiều hệ sinh thái; runtime phải công bố và thực thi semantics.

**Tình huống D — Client parse lỗi enum mới.** Provider thêm `on_hold` vào `status`; OpenAPI diff cho rằng chỉ thêm enum. Có đủ để kết luận tương thích không?

**Gợi ý:** Không. Test SDK/consumer cũ với enum mới và fallback an toàn.

**Tình huống E — `504` sau POST.** Gateway timeout, backend đã commit. Tài liệu chỉ nói “retry request”. Điều gì cần bổ sung?

**Gợi ý:** Idempotency key scope/TTL, cùng ý định dùng lại key, unknown outcome và reconciliation API; backend phải thực thi rule.

**Tình huống F — JSON example hợp lệ nhưng đơn vị không rõ.** `totalAmountMinor=350000` là bao nhiêu tiền? Cần thêm thông tin gì?

**Gợi ý:** Currency, đơn vị nhỏ, quy tắc rounding, thuế/giảm giá và cách hiển thị; schema integer không thể suy ra.

**Tình huống G — Webhook replay.** Spec khai `eventId` và `occurredAt`; consumer vẫn xử lý trùng. Thiếu gì?

**Gợi ý:** Delivery semantics, idempotent inbox/effects, retry, ordering, signature và reconciliation guide.

**Tình huống H — API list với cursor.** OpenAPI nói `cursor: string`; client tự cộng `cursor=2,3,4` và bị trùng/mất item. Thiếu gì?

**Gợi ý:** Cursor opaque, continuation, scope, filter/sort, expiry và consistency semantics trong hướng dẫn.

**Tình huống I — Mock pass 100%.** Client gọi mock tạo đơn và luôn nhận `201`. Đã sẵn sàng xử lý payment production chưa?

**Gợi ý:** Chưa. Mock không chứng minh authorization, side effect, idempotency, webhook, SLO và lỗi thực.

**Tình huống J — Documentation drift.** Backend thêm field bắt buộc, quickstart cũ không gửi; user nhận `422`. Cần sửa quy trình nào?

**Gợi ý:** Cùng PR cập nhật spec/guide/examples, validate quickstart và contract tests, review khả năng tương thích.

**Tình huống K — Có portal nhưng khó tìm.** Trang có 300 endpoints, người mới hỏi cách xác nhận một đơn. Giải pháp?

**Gợi ý:** Workflow guide theo mục tiêu và đường link đến các operation, không chỉ tăng số dòng reference.

**Tình huống L — Secret trong docs.** Ví dụ cURL chứa bearer token thật để “copy là chạy”. Có nên giữ không?

**Gợi ý:** Không. Dùng placeholder/sandbox và secret scanning; hướng dẫn lấy và quản lý credential an toàn.

**Tình huống M — Tool sinh SDK.** SDK đã tạo `createOrder` method. Có cần viết tài liệu retry và pagination không?

**Gợi ý:** Có. Generator không tự đảm bảo ứng xử an toàn trong lỗi transport, stateful workflow và cursor semantics.

**Tình huống N — Version khác nhau.** `openapi: 3.1.0`, `info.version: 2.4.0`, URL `/v1/orders`. Có bắt buộc ba số phải giống nhau không?

**Gợi ý:** Không. Chúng biểu diễn format version, contract/release version và API path version theo policy riêng.

**Tình huống O — Lỗi `200` nhưng job failed.** `GET /jobs/123` trả `200` kèm `status=failed`; tài liệu nói “200 là thành công”. Sai ở đâu?

**Gợi ý:** HTTP read thành công, workflow nghiệp vụ thất bại. Cần mô tả các lớp trạng thái riêng.

**Tình huống P — Release notes chỉ ghi “breaking changes”.** Đối tác muốn biết sửa field nào. Tài liệu gì còn thiếu?

**Gợi ý:** Migration guide với before/after, deadline/deprecation, ví dụ mã, SDK compatibility và rollout plan.

**Tình huống Q — Portal tự động sinh mà lỗi logic còn nguyên.** Spec ghi chính xác `If-Match` header, nhưng guide không nói cách xử lý `412`. Có nên coi tài liệu đã đủ?

**Gợi ý:** Không. Cần hướng dẫn ETag/optimistic concurrency và quy tắc đọc lại/giải quyết xung đột.

**Tình huống R — Tự động hóa tài liệu.** Có nên cho CI bắn refund thật để kiểm chứng ví dụ `POST /refunds` không?

**Gợi ý:** Không. Dùng sandbox/fixtures/controlled tests, không tạo side effect tài chính thật trong production.

**Tình huống S — Một event field mới có PII.** AsyncAPI mô tả schema đúng, webhook receiver lưu mọi payload vào log công khai. Có phải chỉ là lỗi triển khai?

**Gợi ý:** Đây là rủi ro security/data governance cần được review ở cả schema, tài liệu và vận hành, không chỉ một chỗ.

**Tình huống T — Hai nguồn mâu thuẫn.** OpenAPI nói field optional; guide nói bắt buộc. Đội nên tin nguồn nào?

**Gợi ý:** Không đoán. Cần xác định owner/approved contract, kiểm tra runtime, sửa mâu thuẫn trong cùng change/release và thông báo consumer nếu behavior đã thay đổi.

## Ghi nhớ

**Đặc tả máy đọc được và tài liệu cho con người là hai cách biểu đạt bổ sung của một hợp đồng API.** Đặc tả như OpenAPI, JSON Schema hoặc định nghĩa message giúp máy parse interface, kiểm tra schema, tạo API reference, hỗ trợ sinh SDK và phát hiện thay đổi. Nó không tự triển khai authorization, idempotency, retry, state machine hay mọi business rule.

**Tài liệu cho con người** nối những operation thành một quá trình tích hợp có ý nghĩa: từ credential, quickstart và workflow, qua xử lý lỗi, timeout, phân trang, job/webhook đến versioning và migration. Nó phải giải thích **vì sao, khi nào và phải làm gì tiếp theo**, không sao chép toàn bộ bảng field từ reference.

Một API dễ tích hợp cần **hợp đồng có cấu trúc đã được review, backend thực thi đúng, ví dụ có thể kiểm chứng và hướng dẫn được duy trì liên tục**. Hãy dùng design-first/code-first/hybrid phù hợp, kết hợp validation, lint, provider/consumer contract tests và kiểm tra documentation drift. Mục tiêu cuối không phải tạo được một file đặc tả hoặc một trang portal đẹp, mà là để các hệ thống **giao tiếp chính xác, an toàn, đáng tin và có thể tiến hóa**.
