# Kiểm thử hợp đồng API, schema và quy tắc kiểm tra dữ liệu

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **API contract**, **schema contract**, **consumer/provider contract** và **data validation rules**; phân biệt chúng với kiểm thử unit, integration và end-to-end.
2. Thiết kế hợp đồng REST/HTTP và event-driven API; mô tả request, response, error, authentication, authorization, idempotency và versioning.
3. Dùng OpenAPI, JSON Schema hoặc AsyncAPI làm nguồn mô tả có thể kiểm tra tự động; hiểu vai trò của contract-first và generated clients.
4. Đánh giá **backward compatibility**, **forward compatibility** và khả năng tiến hóa schema khi consumer/provider được triển khai ở các thời điểm khác nhau.
5. Thiết kế consumer-driven contract tests, provider verification, schema conformance, compatibility tests và negative tests.
6. Xây dựng quy tắc dữ liệu ở nhiều lớp: cú pháp, cấu trúc, ngữ nghĩa, nghiệp vụ, quyền truy cập và ràng buộc lưu trữ.
7. Tích hợp contract checks vào CI/CD và Internal Developer Platform; quản lý contract registry, owner, phiên bản, drift và quy trình thay đổi.
8. Đo chất lượng contract bằng defect leakage, compatibility failures, consumer breakage, validation effectiveness và thời gian phản hồi của developer.

## 1. Bối cảnh: API vẫn trả HTTP 200 nhưng hệ thống đã bị phá vỡ

Một nhóm platform phát hành API tạo workspace cho các service team. API nhận request, trả HTTP 200 và một workspace ID. Nhưng sau khi triển khai, portal không hiển thị trạng thái; client mới không đọc được trường response; một consumer hiểu nhầm trạng thái QUEUED thành READY; hoặc một event schema đổi tên field khiến worker cũ không xử lý được message.

Một vài ví dụ khác:

- Provider đổi field owner từ string thành object. JSON vẫn hợp lệ, nhưng consumer đang gọi string methods bị lỗi.
- API đổi error code từ QUOTA_EXCEEDED sang RESOURCE_LIMIT mà không thông báo. Client không còn hiển thị đúng remediation.
- Một field trước đây optional trở thành required; ứng dụng cũ không gửi field mới nên request bị từ chối.
- Một event thêm field có default ở producer, nhưng consumer dùng strict schema và reject toàn bộ message.
- API validation chỉ kiểm tra kiểu dữ liệu, bỏ qua điều kiện domain như expiry phải sau createdAt.
- Database cho phép lưu hai resource có cùng external ID vì thiếu unique constraint; API vẫn trả success nhưng dữ liệu bị nhân đôi.
- Portal validate request trước khi gửi, nhưng một client khác gọi API trực tiếp và bypass validation.
- Schema tài liệu nói field có thể null, trong khi runtime serializer bỏ field khi null; consumer không phân biệt absent với explicit null.
- Một migration đổi kiểu cột nhưng worker cũ vẫn đang chạy, dẫn đến lỗi đọc/ghi trong rolling deployment.

Các lỗi này không nhất thiết xuất hiện trong unit test của từng service. Chúng nằm ở **ranh giới giữa các thành phần** và **ý nghĩa của dữ liệu được trao đổi**. Đó là lý do cần kiểm thử hợp đồng API, schema và quy tắc kiểm tra dữ liệu.

Trong mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform được thiết kế như sản phẩm nội bộ giúp lập trình viên tự tạo service, cấp tài nguyên và triển khai qua lộ trình chuẩn. Service catalog, template và self-service API đều dựa trên hợp đồng giữa portal, control plane, provisioner, resource providers và các consumer khác. Contract rõ và có kiểm thử giúp platform team thay đổi nhanh mà không phá vỡ developer workflow.

> **Nguyên tắc:** một API không được xem là tương thích chỉ vì nó trả response hợp lệ về cú pháp. Hợp đồng phải mô tả đúng hành vi, ngữ nghĩa, quyền và invariant mà consumer thực sự phụ thuộc.

## 2. Phân biệt contract, schema và validation rule

Ba khái niệm liên quan nhưng không đồng nhất.

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **API contract** | Consumer được gọi gì, gửi gì, nhận gì và hành vi nào được cam kết? | POST tạo workspace trả 202 và operation ID |
| **Schema** | Cấu trúc dữ liệu gồm field, type, format, constraint nào? | workspaceId là string; state thuộc enum |
| **Validation rule** | Dữ liệu có hợp lệ trong ngữ cảnh nghiệp vụ và trạng thái hiện tại không? | expiryAt phải sau createdAt |
| **Consumer expectation** | Một consumer cụ thể thực sự dùng những phần nào của contract? | Portal đọc operationId, state và statusUrl |
| **Provider behavior** | Service thực thi contract ra sao? | Kiểm tra quota trước khi provision |
| **Data invariant** | Điều kiện nào phải luôn đúng trong dữ liệu? | Một idempotency key không tạo hai workspace |
| **Compatibility policy** | Thay đổi nào được phép mà không phá consumer? | Thêm optional response field |

### 2.1. API contract rộng hơn OpenAPI schema

Một OpenAPI document có thể mô tả path, HTTP method, request/response schema, status codes và security schemes. Nhưng nhiều cam kết hành vi cần được viết rõ thêm:

- Request tạo resource là đồng bộ hay bất đồng bộ?
- Có hỗ trợ idempotency không?
- Retry khi timeout có tạo resource thứ hai không?
- Khi resource chưa sẵn sàng, client nhận state nào?
- Pagination dùng cursor hay offset?
- Error response có cấu trúc và mã ổn định nào?
- Một request được authorize theo user, team, project hay resource owner?
- Thứ tự event có được bảo đảm không?
- Một trạng thái terminal có thể quay lại trạng thái active không?
- Thời hạn retention và semantics của delete là gì?

**Schema hợp lệ không chứng minh behavior đúng.** Contract testing cần kiểm tra cả cấu trúc và hành vi mà consumer dựa vào.

### 2.2. Data validation không chỉ là kiểm tra kiểu

Một request có thể đúng JSON nhưng sai nghiệp vụ:

~~~json
{
  "workspaceName": "checkout-dev",
  "region": "restricted-region",
  "profile": "gpu-large",
  "maxLifetimeHours": -12,
  "ownerTeam": "team:unknown"
}
~~~

JSON parser có thể đọc được. Schema có thể xác nhận các field đều là string/number. Nhưng rule nghiệp vụ có thể từ chối vì maxLifetimeHours âm hoặc vượt giới hạn profile; team không tồn tại hoặc user không có quyền yêu cầu thay team; region không được phép cho data classification; GPU profile cần approval/quota riêng; workspace name trùng trong scope bắt buộc unique.

Vì vậy nên phân lớp validation và test từng lớp.

## 3. Các bên tham gia hợp đồng

Trong hệ thống phân tán, consumer và provider là vai trò tương đối. Một service có thể là consumer của API khác và đồng thời là provider cho service phía sau.

| Thành phần | Vai trò ví dụ | Contract cần kiểm tra |
|---|---|---|
| Developer Portal | Consumer của Workspace API | Request, response, operation state, errors |
| Workspace API | Provider cho Portal; consumer của Policy API | API contract và policy result contract |
| Provisioner | Consumer của Compute/Storage providers | Resource request, status, idempotency |
| Service catalog | Consumer của metadata API | Entity schema, owner, lifecycle |
| CI workflow | Consumer của Artifact/Build API | Build status, digest, provenance |
| Event worker | Consumer của WorkspaceReady event | Event schema, ordering, duplicate delivery |
| Database | Provider cho persistence layer | Column constraints, transaction semantics |
| External resource provider | Provider cho cloud/cluster operations | API version, errors, eventual consistency |

### 3.1. Consumer contract và provider contract

**Consumer contract** ghi lại những điều consumer cần từ provider. Nó nên tập trung vào phần thực sự được dùng, không sao chép toàn bộ provider schema.

**Provider contract** mô tả những hành vi provider cam kết. Provider phải xác minh implementation thực tế đáp ứng contract được công bố.

Ví dụ Portal cần:
- Gửi request tạo workspace với profile và repository reference.
- Nhận operation ID.
- Poll status endpoint.
- Hiển thị READY, FAILED hoặc WAITING_FOR_CAPACITY.
- Đọc error code ổn định để hiển thị remediation.

Portal có thể không cần đọc mọi field nội bộ của provisioner. Nếu consumer phụ thuộc vào field không được cam kết, đó là coupling cần được nhận diện.

### 3.2. Contract ownership

Mỗi contract nên có provider owner, consumer owners, schema/contract owner, version/revision, compatibility policy, test evidence và deprecation policy. Không để contract chỉ là file OpenAPI vô chủ trong repository. Contract phải có owner và lifecycle như một sản phẩm.

## 4. Contract-first và code-first

### 4.1. Contract-first

Contract-first bắt đầu bằng việc thiết kế schema/hành vi, review với consumer, rồi mới implement provider và client.

Lợi ích:
- Consumer có thể phát triển mock/client trước provider.
- API design được review độc lập với implementation.
- Schema và error semantics có thể được chuẩn hóa.
- CI có thể kiểm tra breaking changes sớm.
- Documentation và generated clients có nguồn chuẩn.

Rủi ro:
- Contract có thể mô tả điều provider chưa implement.
- Contract-first quá cứng có thể làm chậm thử nghiệm.
- Nếu không có runtime verification, document dễ drift.

### 4.2. Code-first

Code-first bắt đầu từ implementation rồi sinh schema/documentation. Cách này phù hợp khi framework tạo OpenAPI/JSON Schema chính xác từ annotations hoặc type definitions.

Rủi ro:
- Contract phản ánh chi tiết implementation không nên public.
- Annotation có thể thiếu hoặc sai semantics.
- Thay đổi code nhỏ có thể vô tình đổi API.
- Generated schema không tự chứng minh behavior.

### 4.3. Kết hợp hai cách

1. Consumer/provider thống nhất API behavior và schema.
2. Contract được review và version control.
3. Implementation sinh hoặc validate contract từ source.
4. CI so sánh generated contract với bản đã duyệt.
5. Provider tests xác minh runtime behavior.
6. Consumer tests xác minh expectation thực tế.

**Nguồn chuẩn phải được chỉ định rõ.** Không để OpenAPI, generated TypeScript types và README cùng được xem là nguồn chân lý độc lập.

## 5. REST API contract với OpenAPI

OpenAPI mô tả HTTP API theo cấu trúc máy đọc được. Nó hỗ trợ path, operations, parameters, request bodies, responses, schemas, authentication và metadata.

### 5.1. Ví dụ API tạo workspace

Đây là **ví dụ OpenAPI 3.1 rút gọn** cho API giả định của IDP. Nó minh họa contract, không phải endpoint đang tồn tại ở hệ thống cụ thể.

~~~yaml
openapi: 3.1.0
info:
  title: Internal Developer Platform Workspace API
  version: 1.0.0
paths:
  /platform/v1/workspaces:
    post:
      operationId: createWorkspace
      summary: Request a development workspace
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 16
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateWorkspaceRequest'
      responses:
        '202':
          description: Request accepted for asynchronous provisioning
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/WorkspaceOperation'
        '400':
          description: Invalid request
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '403':
          description: Caller is not allowed to request this workspace
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '409':
          description: Idempotency conflict or incompatible current state
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '429':
          description: Request quota exceeded
          headers:
            Retry-After:
              schema:
                type: integer
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '500':
          description: Unexpected provider failure
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateWorkspaceRequest:
      type: object
      additionalProperties: false
      required:
        - componentRef
        - repository
        - ref
        - profile
      properties:
        componentRef:
          type: string
          minLength: 1
        repository:
          type: string
          minLength: 1
        ref:
          type: string
          minLength: 1
        profile:
          type: string
          minLength: 1
        region:
          type: string
    WorkspaceOperation:
      type: object
      additionalProperties: false
      required:
        - operationId
        - workspaceId
        - state
        - statusUrl
      properties:
        operationId:
          type: string
        workspaceId:
          type: string
        state:
          type: string
          enum:
            - VALIDATING
            - PROVISIONING
            - READY
            - FAILED
        statusUrl:
          type: string
          format: uri-reference
    Problem:
      type: object
      required:
        - code
        - title
      properties:
        code:
          type: string
        title:
          type: string
        detail:
          type: string
        correlationId:
          type: string
~~~

Trong ví dụ, request không nhận ownerTeam hoặc trustLevel từ client như sự thật đã được xác minh. Provider xác định principal/team từ identity và policy. Response 202 chỉ nói request được chấp nhận xử lý; nó không nói workspace đã READY.

### 5.2. Contract test cho request/response

Những assertion có ích:
- POST path và method đúng.
- Header Idempotency-Key được yêu cầu.
- Request hợp lệ được chấp nhận và trả 202.
- Response chứa operationId, workspaceId, state và statusUrl đúng type/format.
- Invalid request trả 400 theo Problem schema.
- Caller không đủ quyền nhận 403.
- Quota denial trả error contract ổn định.
- Retry cùng idempotency key không tạo hai workspace.
- Poll status URL trả state hợp lệ theo state machine.
- State terminal không quay lại state không hợp lệ.

### 5.3. HTTP semantics là một phần của contract

| Mã | Ý nghĩa thường gặp | Consumer cần xử lý |
|---|---|---|
| 200 | Request thành công, có representation | Đọc response body theo schema |
| 201 | Resource được tạo | Xử lý Location/resource identity |
| 202 | Đã nhận xử lý bất đồng bộ | Poll/subscribe trạng thái |
| 204 | Thành công, không có body | Không parse JSON |
| 400 | Request không hợp lệ | Hiển thị lỗi field/remediation |
| 401 | Chưa xác thực hoặc credential không hợp lệ | Đăng nhập/refresh theo policy |
| 403 | Đã xác thực nhưng không được phép | Không retry vô hạn |
| 404 | Resource/route không tồn tại hoặc không được tiết lộ | Phân biệt theo contract |
| 409 | Conflict với trạng thái hoặc idempotency | Refresh state hoặc xử lý conflict |
| 422 | Request hiểu được nhưng không thỏa rule nghiệp vụ nếu API chọn dùng | Hiển thị validation errors |
| 429 | Rate/quota limit | Tuân thủ Retry-After/backoff |
| 5xx | Provider/gateway failure | Retry có điều kiện, dùng idempotency |

Không bắt buộc mọi API dùng 422; tổ chức phải chọn semantics nhất quán. Không trả 200 cho operation đã thất bại chỉ vì request được nhận vào queue.

### 5.4. Error schema phải ổn định

Error response nên có machine-readable code ổn định; human-readable title/detail không chứa secret; field-level violations khi phù hợp; correlation/request ID; retryability hoặc retry guidance nếu contract hỗ trợ; documentation link hoặc remediation code.

Client nên branch theo code, không parse chuỗi detail để quyết định logic. Detail có thể được viết lại hoặc bản địa hóa.

## 6. Contract cho event-driven API với AsyncAPI

REST không phải ranh giới duy nhất. Nền tảng có thể phát event như WorkspaceRequested, WorkspaceReady, WorkspaceFailed hoặc ResourceExpired. Consumer cần biết channel, message name, payload schema, headers, delivery semantics và version.

### 6.1. Ví dụ event schema

~~~yaml
asyncapi: 3.0.0
info:
  title: Workspace Lifecycle Events
  version: 1.0.0
channels:
  workspaceLifecycle:
    address: platform.workspace.lifecycle
    messages:
      WorkspaceReady:
        $ref: '#/components/messages/WorkspaceReady'
operations:
  publishWorkspaceReady:
    action: send
    channel:
      $ref: '#/channels/workspaceLifecycle'
    messages:
      - $ref: '#/channels/workspaceLifecycle/messages/WorkspaceReady'
components:
  messages:
    WorkspaceReady:
      name: WorkspaceReady
      contentType: application/json
      payload:
        type: object
        additionalProperties: false
        required:
          - eventId
          - eventType
          - occurredAt
          - workspaceId
          - operationId
          - profile
        properties:
          eventId:
            type: string
          eventType:
            const: WorkspaceReady
          occurredAt:
            type: string
            format: date-time
          workspaceId:
            type: string
          operationId:
            type: string
          profile:
            type: string
~~~

Đây là ví dụ minh họa; cú pháp và khả năng AsyncAPI phải được kiểm tra bằng phiên bản toolchain tổ chức sử dụng.

### 6.2. Những semantics event cần ghi

- **Delivery:** at-most-once, at-least-once hoặc behavior cụ thể của broker.
- **Ordering:** thứ tự trong partition/key có được bảo đảm không?
- **Duplication:** consumer có thể nhận cùng event nhiều lần không?
- **Idempotency:** consumer xử lý event trùng ra sao?
- **Schema evolution:** consumer cũ xử lý field mới thế nào?
- **Retry/dead-letter:** lỗi transient và lỗi permanent được phân biệt ra sao?
- **Event time:** occurredAt khác thời điểm consumer nhận.
- **Correlation:** event nối với request/operation nào?
- **Security:** event có chứa PII, credential hoặc internal details không?

Không giả định message broker luôn giao event đúng một lần hoặc theo thứ tự toàn cục. Contract cần phản ánh guarantee thật của transport và consumer logic.

### 6.3. Kiểm thử consumer event

Consumer test nên xác minh message hợp lệ được parse và xử lý; field optional absent/null/default được hiểu đúng; event duplicate không tạo side effect trùng; event đến muộn không làm state quay ngược; unknown event type được xử lý theo policy; payload sai schema bị reject/quarantine và có observability; consumer không dùng event payload làm nguồn xác thực principal hoặc quyền.

## 7. Schema contract: JSON Schema, database và message formats

Schema có thể mô tả JSON payload, database records, event messages, protobuf messages hoặc file import/export.

### 7.1. JSON Schema

JSON Schema giúp kiểm tra type, required fields, format, min/max, length, pattern, enum/const, nested object và array items, additional properties, conditional schema và composition.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["workspaceId", "createdAt", "expiresAt", "state"],
  "properties": {
    "workspaceId": {
      "type": "string",
      "minLength": 1
    },
    "createdAt": {
      "type": "string",
      "format": "date-time"
    },
    "expiresAt": {
      "type": "string",
      "format": "date-time"
    },
    "state": {
      "type": "string",
      "enum": ["PROVISIONING", "READY", "FAILED", "SUSPENDED"]
    },
    "labels": {
      "type": "object",
      "additionalProperties": {
        "type": "string"
      }
    }
  }
}
~~~

JSON Schema kiểm tra cấu trúc và một số constraint. Nó không tự xác minh expiresAt sau createdAt nếu validator không có rule custom tương ứng; cũng không thể biết caller có quyền tạo workspace hay không.

### 7.2. Absent, null và default

Ba trạng thái cần phân biệt:
- Field **absent**: không được gửi hoặc không được trả.
- Field **null**: được gửi rõ ràng với giá trị null nếu schema cho phép.
- Field có **default**: consumer/provider áp giá trị theo semantics đã định nghĩa.

Không phải mọi JSON Schema validator tự động điền default. Default trong schema thường là annotation trừ khi implementation chủ động áp dụng. Contract phải nói rõ default do provider áp hay consumer phải gửi.

### 7.3. Database schema contract

Database schema bao gồm column type, nullability, default, primary/foreign key, unique/check constraints, indexes và query behavior, transaction/isolation expectations, migration order và compatibility window.

Database constraints bảo vệ invariant ở tầng lưu trữ kể cả khi nhiều API hoặc job cùng ghi. Validation ở API vẫn cần để trả lỗi thân thiện; database constraint là lớp cuối bảo vệ tính đúng đắn trước race condition.

### 7.4. Schema formats khác

| Format | Thường dùng | Lưu ý tương thích |
|---|---|---|
| JSON Schema | JSON API/payload | Draft/version, required, additionalProperties |
| OpenAPI schemas | REST request/response | Tooling có thể diễn giải format/nullability khác nhau |
| AsyncAPI | Event API | Message/channel/operation và payload schema |
| Avro | Event/data serialization | Compatibility theo reader/writer schema và registry |
| Protocol Buffers | RPC/event/binary messages | Field numbers, reserved fields, wire compatibility |
| SQL schema | Persistent data | Expand/contract migrations, constraints |
| GraphQL schema | Query/mutation API | Field deprecation, nullability, resolver behavior |

Không áp dụng một quy tắc compatibility giống nhau cho mọi format. Protobuf field number không được tái sử dụng; JSON consumers có thể strict hoặc tolerant; database migration phải xét nhiều phiên bản app chạy đồng thời.

## 8. Schema evolution và backward/forward compatibility

### 8.1. Định nghĩa theo chiều thay đổi

Giả sử producer/provider thay schema từ V1 sang V2:

- **Backward compatibility (reader cũ đọc writer mới):** consumer cũ vẫn đọc được dữ liệu do producer mới tạo.
- **Forward compatibility (reader mới đọc writer cũ):** consumer mới vẫn đọc được dữ liệu cũ.
- **Full compatibility:** đáp ứng cả hai chiều theo policy của format/registry.
- **Breaking change:** thay đổi khiến một hoặc nhiều consumer hợp lệ không thể tiếp tục hoạt động.

Tên gọi backward/forward có thể được một số schema registry định nghĩa theo góc nhìn khác; luôn ghi rõ **writer/reader direction** khi mô tả policy.

### 8.2. Quy tắc thay đổi thường gặp với JSON API

| Thay đổi | Rủi ro | Hướng xử lý |
|---|---|---|
| Thêm optional response field | Thấp với tolerant reader; có thể cao với strict schema | Kiểm tra consumer behavior |
| Thêm required request field | Breaking với client cũ | Default/optional transition hoặc version |
| Bỏ response field | Breaking nếu consumer còn dùng | Deprecation, usage check, version |
| Đổi field type | Thường breaking | Field mới + migration |
| Đổi enum value | Có thể phá exhaustive switch | Unknown value handling hoặc version |
| Thu hẹp accepted range | Có thể phá request hợp lệ trước đây | Version/rule migration |
| Đổi meaning nhưng giữ tên | Rất nguy hiểm, silent semantic break | Field mới/explicit version |
| Đổi absent/null/default behavior | Có thể phá business logic | Contract test cụ thể |
| Đổi error code | Phá client branching | Giữ code hoặc deprecate có thời hạn |

### 8.3. Additive change không luôn an toàn

Thêm field có thể phá consumer dùng strict schema với additionalProperties=false; generated client dùng exhaustive enum/union; signature/hash logic tính trên toàn payload; consumer serialize payload lại và provider reject field; hoặc data pipeline có schema registry strict.

Do đó không được mặc định “thêm field luôn backward compatible”. Cần kiểm tra consumer thật và compatibility policy.

### 8.4. Expand-and-contract migration

Khi cần đổi field, có thể:
1. **Expand:** thêm field mới, provider hỗ trợ cả cũ và mới.
2. **Dual-read/write:** đọc dữ liệu mới và cũ; ghi đồng bộ nếu cần.
3. **Migrate consumers:** chuyển từng consumer sang field mới.
4. **Observe:** xác minh không còn consumer dùng field cũ.
5. **Deprecate:** thông báo thời hạn bỏ field.
6. **Contract:** xóa field cũ sau khi hết compatibility window.

Với database:
- Thêm nullable column/default phù hợp.
- Deploy app đọc cả hai dạng.
- Backfill dữ liệu theo batch.
- Chuyển writer sang field mới.
- Thêm constraint sau khi dữ liệu đã hợp lệ.
- Ngừng đọc field cũ rồi mới drop column.

Không deploy một migration destructive cùng lúc với code mới nếu rolling deployment vẫn có instance cũ.

## 9. Kiểm thử quy tắc kiểm tra dữ liệu theo nhiều lớp

Validation nên được phân lớp để rule nằm đúng nơi và không bị bypass.

| Lớp | Kiểm tra | Ví dụ |
|---|---|---|
| **Transport/parsing** | Body có parse được, content type đúng | JSON malformed trả 400 |
| **Structural/schema** | Type, required, length, enum, format | profile là string hợp lệ |
| **Semantic** | Quan hệ giữa các field | expiresAt > createdAt |
| **Domain/business** | Quy tắc nghiệp vụ | Profile GPU cần entitlement |
| **Authorization** | Principal có quyền trên resource? | User chỉ tạo workspace trong team được phép |
| **State transition** | Operation hợp lệ trong state hiện tại? | Không suspend workspace đã DELETED |
| **Persistence** | Invariant được bảo vệ khi concurrent writes | Unique idempotency key |
| **Cross-service** | Quan hệ với hệ thống khác | Region phù hợp data classification |

### 9.1. Validate ở đâu?

- **Client/UI:** feedback nhanh và hướng dẫn nhập liệu; không phải ranh giới bảo mật.
- **API edge:** parsing, request size, basic schema, rate limits.
- **Application/domain layer:** business rules, authorization, state transitions.
- **Database:** unique, foreign key, check constraints, transaction invariants.
- **Async consumer:** validate event/schema và kiểm tra state trước side effects.
- **Downstream provider:** xác minh resource-specific rules tại hệ thống đích.

Không cần copy mọi business rule vào frontend. Server/provider phải là nơi quyết định cuối cùng.

### 9.2. Ví dụ quy tắc domain

Một workspace request có thể cần:
- Profile tồn tại và đang được hỗ trợ.
- User thuộc team owner của component hoặc có delegated permission.
- Region nằm trong tập được phép cho classification.
- Requested lifetime không vượt profile maximum.
- Team còn quota và budget policy cho phép.
- Repository/ref được phép sử dụng.
- Resource class tương thích với project type.
- Idempotency key không bị dùng lại cho payload khác.

### 9.3. Cross-field validation

Ví dụ: expiresAt phải sau createdAt; minReplicas không lớn hơn maxReplicas; storageGiB không nhỏ hơn profile minimum; startDate trước endDate; currency khớp amount; event sequence/version hợp lệ với operation state.

Schema có thể kiểm tra từng field; domain validator cần kiểm tra quan hệ và ngữ nghĩa.

### 9.4. Validation errors có cấu trúc

~~~json
{
  "code": "VALIDATION_FAILED",
  "title": "Workspace request is invalid",
  "violations": [
    {
      "field": "maxLifetimeHours",
      "rule": "MAXIMUM_EXCEEDED",
      "message": "Requested lifetime exceeds the selected profile limit"
    },
    {
      "field": "region",
      "rule": "REGION_NOT_ALLOWED",
      "message": "Selected region is not allowed for this project"
    }
  ],
  "correlationId": "req-7f32"
}
~~~

Client nên dùng code và rule để xác định hành vi; message dành cho con người có thể thay đổi hoặc dịch. Không đưa internal policy secrets, SQL details hoặc stack trace vào response.

## 10. Consumer-driven contract testing

Consumer-driven contract testing (CDCT) ghi lại expectation mà consumer thực sự cần và xác minh provider đáp ứng chúng.

### 10.1. Quy trình

1. Consumer viết test mô tả request nó gửi và response nó cần.
2. Test tạo contract artifact.
3. Contract được publish vào registry hoặc nơi chia sẻ có version.
4. Provider chạy verification đối với contract của các consumer liên quan.
5. Kết quả được gắn với provider version/build.
6. Pipeline quyết định deploy dựa trên compatibility policy.

### 10.2. Vì sao cần consumer-driven?

Provider có thể có API lớn, nhiều field và behavior. Mỗi consumer chỉ phụ thuộc một phần. CDCT giúp phát hiện thay đổi phá đúng phần consumer đang dùng, tránh phải viết một integration environment đầy đủ cho mọi tổ hợp.

### 10.3. Giới hạn

- Không tự kiểm tra mọi consumer nếu consumer không publish contract.
- Không chứng minh mọi business flow end-to-end.
- Contract có thể lỗi thời nếu consumer không cập nhật.
- Provider verification không chứng minh production deployment đã đúng config.
- Cần quản lý secrets/test data và endpoint interactions an toàn.

### 10.4. Pseudocode consumer expectation

~~~typescript
// Pseudocode minh họa, không gắn với một thư viện Pact cụ thể.
const expectedRequest = {
  method: "POST",
  path: "/platform/v1/workspaces",
  headers: {
    "Content-Type": "application/json",
    "Idempotency-Key": "test-request-000001"
  },
  body: {
    componentRef: "component:default/checkout-api",
    repository: "scm-repo-415",
    ref: "refs/heads/feature/test",
    profile: "node-medium"
  }
};

const expectedResponse = {
  status: 202,
  body: {
    operationId: "operation-example",
    workspaceId: "workspace-example",
    state: "PROVISIONING",
    statusUrl: "/platform/v1/operations/operation-example"
  }
};
~~~

Pseudocode mô tả expectation, không phải test chạy trực tiếp. Contract framework thực tế sẽ tạo interaction, mock provider và publish artifact theo cách riêng.

## 11. Provider verification và schema conformance

### 11.1. Provider verification

Provider chạy implementation thật hoặc test instance với các interaction từ consumer contract. Cần xác minh endpoint/method/path; header/query/body parsing; response status/body/header; error behavior; auth behavior theo principal/test fixture; state transitions và idempotency; provider không trả dữ liệu ngoài contract gây lộ thông tin.

### 11.2. Schema conformance

Schema conformance test kiểm tra payload runtime với schema được công bố:
- Request hợp lệ được chấp nhận.
- Request sai schema bị reject.
- Response/event provider phát ra phù hợp schema.
- Unknown field được xử lý theo policy.
- Optional/nullable/default semantics chính xác.
- Format validator được bật đúng.

Một schema validator có thể bỏ qua một số format nếu cấu hình không bật assertion. Phải xác minh validator behavior và version, không chỉ nhìn schema file.

### 11.3. Contract drift

Contract drift xảy ra khi document, generated client và runtime không còn đồng bộ. Phát hiện bằng:
- Sinh OpenAPI từ implementation rồi diff với bản committed.
- Validate request/response samples từ runtime.
- Provider verification trong CI.
- Consumer contract verification.
- API inventory và runtime telemetry.
- Review change có impact analysis.

Không tự động commit mọi generated diff. CI nên hiển thị diff, yêu cầu owner review và phân loại breaking/additive/metadata-only changes.

## 12. Kiểm thử schema compatibility

### 12.1. Compatibility matrix

| Producer | Consumer | Kiểm tra |
|---|---|---|
| V1 | V1 | Baseline behavior |
| V2 | V1 | Reader cũ có đọc được payload mới? |
| V1 | V2 | Reader mới có đọc được payload cũ? |
| V2 | V2 | Behavior mới có đúng? |
| Old app + new DB | Rolling deployment compatibility |
| New app + old DB | Deploy ordering compatibility |
| Old event + new consumer | Event replay/backfill compatibility |
| New event + old consumer | Consumer rollout window |

Không phải mọi cặp đều cần test cho mọi service. Chọn matrix theo deployment strategy, retention, rollback needs và format semantics.

### 12.2. Database expand-contract test

Một migration test hữu ích:
1. Tạo database ở schema revision N.
2. Chạy phiên bản application cũ và xác nhận behavior.
3. Apply migration N→N+1 theo chiến lược production.
4. Chạy application cũ trong compatibility window.
5. Chạy application mới.
6. Kiểm tra read/write và constraints.
7. Backfill sample data.
8. Xác nhận rollback/forward recovery theo policy.

Không phải migration nào cũng rollback an toàn. Nếu destructive migration đã xóa dữ liệu, rollback cần backup/restore hoặc forward fix; contract test cần phản ánh thực tế đó.

### 12.3. Event schema compatibility

Với event stream, consumer có thể đọc message tồn tại lâu trong topic/archive. Schema mới cần được kiểm tra với event mới từ producer mới; event cũ đang lưu; consumer mới đọc cả hai; consumer cũ trong rolling deployment; unknown fields và enum values; replay và duplicate/out-of-order events.

Schema registry compatibility mode có thể hỗ trợ một phần, nhưng semantics business và consumer behavior vẫn cần test.

## 13. Negative testing, boundary testing và property-based testing

### 13.1. Negative tests

Kiểm tra dữ liệu sai, quyền sai và state sai:
- Thiếu required field.
- Sai type/format.
- String quá dài hoặc number ngoài range.
- Unknown enum.
- Null khi không được phép.
- Field không được phép gửi.
- Resource ID không tồn tại.
- Principal không có quyền.
- Duplicate idempotency key với payload khác.
- State transition không hợp lệ.
- Rate/quota exceeded.
- Event malformed hoặc unsupported version.

### 13.2. Boundary tests

Test tại biên:
- minLength-1, minLength, maxLength, maxLength+1.
- Lifetime bằng 0, bằng max, vượt max.
- Timestamp sát nhau, bằng nhau và đảo thứ tự.
- Integer min/max và overflow.
- Array rỗng, một phần tử, max items, vượt max.
- Unicode, whitespace, case sensitivity.
- Decimal precision và rounding.
- Pagination cursor hết hạn hoặc không hợp lệ.

### 13.3. Property-based tests

Property-based testing sinh nhiều input và xác minh invariant thay vì chỉ dùng một vài example cố định.

Ví dụ properties:
- Với mọi request hợp lệ, response operation ID không rỗng.
- Idempotency retry cùng key và payload không tạo thêm resource.
- Với mọi lifetime âm, validation từ chối.
- Một workspace DELETED không thể quay lại READY.
- Event duplicate không làm tăng side effect count.
- Một user không thể đọc resource ngoài scope được authorize.

Property-based testing hữu ích cho parser, serializer, date/range logic và state machines. Cần seed/replay để tái tạo case fail.

### 13.4. Fuzz testing

Fuzzing có thể tìm parser edge cases, malformed payloads và crash. Nên chạy trong môi trường sandbox, giới hạn tài nguyên và không đưa dữ liệu thật. Fuzz test không thay contract tests hoặc business examples; nó bổ sung coverage cho input bất thường.

## 14. Quy tắc dữ liệu và database constraints

### 14.1. API validation và database constraint bổ sung nhau

Ví dụ một workspace name phải unique trong project:
- API validator kiểm tra trước và trả lỗi thân thiện.
- Database unique constraint bảo vệ khi hai request đồng thời cùng kiểm tra rồi cùng insert.
- Conflict mapping chuyển DB constraint error thành 409 hoặc validation response theo contract.
- Telemetry ghi constraint code/correlation ID, không leak SQL.

Nếu chỉ kiểm tra ở API, race condition có thể tạo duplicate. Nếu chỉ dùng DB constraint, consumer nhận lỗi khó hiểu.

### 14.2. Invariants cần được bảo vệ

| Invariant | Lớp kiểm tra phù hợp |
|---|---|
| Workspace ID duy nhất | Database primary key |
| Một idempotency key không tạo nhiều operation trong scope | Unique constraint + transaction |
| Owner phải tồn tại | Foreign key hoặc domain lookup tùy ownership model |
| Expiry sau creation | Domain validation và DB check nếu khả thi |
| Resource state transition hợp lệ | Domain state machine + concurrency control |
| Quota không bị vượt do concurrent requests | Atomic reservation/transaction |
| Event side effect chỉ áp dụng một lần theo event ID | Consumer idempotency store |
| Referential integrity của resource mapping | Foreign keys/reconciliation |

Một số invariant xuyên nhiều hệ thống không thể chỉ dùng database constraint; cần workflow, saga, reconciliation và compensating action.

### 14.3. Transaction và concurrency tests

Các test nên mô phỏng hai request cùng tạo resource với một idempotency key; hai request cùng tiêu thụ phần quota cuối cùng; một request delete đồng thời với update; event duplicate đến khi consumer đang retry; migration chạy trong khi worker cũ còn xử lý message.

Kiểm tra transaction isolation, unique constraints, optimistic locking/version fields và retry semantics.

## 15. Test API security và authorization contract

### 15.1. Authentication và authorization khác nhau

- **Authentication:** ai đang gọi?
- **Authorization:** principal đó được làm hành động nào trên resource nào?
- **Validation:** request có hợp lệ theo schema/domain?
- **Audit:** quyết định và hành động được ghi nhận ra sao?

Một request schema hợp lệ từ user không có quyền vẫn phải bị từ chối. Không được xem ownerTeam hoặc projectId client gửi là bằng chứng authorization.

### 15.2. Test matrix theo principal

| Principal | Hành động | Kết quả mong đợi |
|---|---|---|
| Developer đúng team | Tạo workspace trong project được phép | Allow |
| Developer team khác | Tạo workspace trong project private | Deny |
| Workspace workload identity | Poll operation trong scope | Allow |
| Workspace workload identity | Gọi API provision cluster admin | Deny |
| CI job untrusted | Request release credential | Deny |
| CI job protected | Publish artifact theo policy | Allow có scope |
| Service account hết hạn | Tạo resource mới | Deny |
| Platform operator | Thao tác break-glass | Approval/audit theo policy |

### 15.3. Không để validation error tiết lộ dữ liệu

Response không nên cho biết resource private có tồn tại hay không nếu policy không cho phép; SQL query, schema nội bộ hoặc stack trace; secret, token, connection string; chi tiết policy nhạy cảm giúp bypass; data của tenant khác.

Contract cần quy định error behavior và test theo từng principal.

## 16. Contract testing trong CI/CD

### 16.1. Pipeline tham khảo

~~~mermaid
flowchart TD
    Change["API/schema change"] --> Lint["Lint OpenAPI / schema"]
    Lint --> Diff["Breaking-change analysis"]
    Diff --> Consumer["Consumer contract tests"]
    Consumer --> Provider["Provider verification"]
    Provider --> Data["Validation / migration / invariant tests"]
    Data --> Security["AuthZ and negative tests"]
    Security --> Review["Owner review and compatibility decision"]
    Review --> Publish["Publish versioned contract"]
    Publish --> Deploy["Deploy with rollout policy"]
    Deploy --> Observe["Observe errors and consumer behavior"]
~~~

### 16.2. CI gates gợi ý

| Gate | Khi chạy | Điều kiện |
|---|---|---|
| Schema lint | Mọi pull request | Schema hợp lệ, naming/conventions |
| OpenAPI diff | Khi API contract đổi | Không có breaking change chưa được duyệt |
| Consumer contract | Khi provider đổi hoặc theo schedule | Consumer expectations được đáp ứng |
| Provider verification | Provider PR/build | Implementation đáp ứng contracts đang active |
| Schema compatibility | Schema/event change | Reader/writer compatibility theo policy |
| Migration tests | Database change | Old/new app và schema rollout tương thích |
| Validation tests | Business rule change | Positive, negative, boundary cases |
| Security contract | Auth/policy change | Principal matrix đạt |
| Runtime smoke/conformance | Sau deploy | Runtime response/event khớp contract |
| Deprecation check | Trước khi bỏ field/endpoint | Không còn consumer active hoặc migration window hết |

### 16.3. Branch protection và exception

Breaking change có thể được chấp thuận nếu có lý do và migration plan; consumer owners đã xác nhận; có version/endpoint/event strategy; compatibility window và rollback plan; test evidence và release sequencing; exception có approver và expiry nếu tạm thời.

Không để flag allow-breaking=true tồn tại vô thời hạn trong CI. Mọi exception cần owner, scope và deadline.

### 16.4. Deploy ordering

Với nhiều service deploy độc lập:
1. Mở rộng provider để chấp nhận old và new form.
2. Deploy provider compatible version.
3. Migrate consumer theo đợt.
4. Quan sát usage/error telemetry.
5. Deprecate old form.
6. Remove sau thời hạn và verification.

Với event-driven systems, thường cần consumer tolerant trước khi producer phát payload mới. Xem xét replay và retention vì message cũ vẫn tồn tại.

## 17. Contract registry và quản lý phiên bản

Contract registry có thể là schema registry, artifact repository, Git repository có policy hoặc platform catalog. Dù dùng công cụ nào, cần quản lý contract identifier/version, format/specification version, provider/service owner, consumer references, compatibility mode, schema fingerprint/hash, approval/changelog, deprecation/sunset dates, test verification status và immutable artifact revision.

### 17.1. Versioning strategy

Có thể dùng:
- API major version trong path hoặc header khi breaking behavior.
- Minor/additive changes theo compatibility policy.
- Schema revision riêng cho event payload.
- SemVer cho client SDK/library nếu phù hợp.
- Immutable contract artifact cho mỗi release.

Không nên tăng major version chỉ vì sửa typo trong description; cũng không nên giữ cùng version khi semantics thay đổi phá consumer.

### 17.2. Deprecation

Khi bỏ endpoint/field:
1. Thông báo consumer owners.
2. Đưa replacement và migration guide.
3. Thêm deprecation metadata/header nếu phù hợp.
4. Theo dõi runtime usage.
5. Đặt sunset date và hỗ trợ migration.
6. Xác nhận không còn consumer hợp lệ.
7. Remove và giữ changelog/audit.

Runtime telemetry có thể không thấy consumer offline hoặc batch job chạy theo lịch. Cần kết hợp inventory, owner confirmation và logs trước khi remove.

## 18. Contract tests cho self-service API của IDP

Một self-service API thường có các luồng tạo workspace/service/database/namespace; kiểm tra operation status; cấp hoặc thu hồi resource binding; resize hoặc suspend/resume; xóa tài nguyên; lấy catalog/template metadata.

### 18.1. Hợp đồng operation bất đồng bộ

Request create trả operation ID. Operation có thể đi qua ACCEPTED, VALIDATING, PROVISIONING, READY, FAILED và CANCELLED.

Contract phải nói:
- Poll interval/rate limit.
- Terminal states.
- Error object khi FAILED.
- Retry/cancel semantics.
- Idempotency scope và retention.
- Operation expiry.
- Authorization để đọc operation.
- Event notification nếu có.

### 18.2. Test idempotency

1. Gửi request với key K và payload P.
2. Retry K/P do client timeout.
3. Xác nhận cùng operation/resource được trả về.
4. Gửi K với payload P2 khác.
5. Xác nhận conflict theo contract.
6. Gửi key mới K2.
7. Xác nhận operation mới nếu policy cho phép.

Idempotency key cần scope rõ theo principal/endpoint và retention window. Không giả định mọi POST tự idempotent.

### 18.3. Test quota và reservation

Hai request đồng thời có thể cùng thấy quota còn 1 và cùng provision. Cần test atomic reservation để chỉ một request thành công, request còn lại nhận lỗi quota hoặc queue theo policy. Kiểm tra cleanup/release reservation khi provisioning fail.

### 18.4. Test delete và eventual consistency

Delete có thể bất đồng bộ. Contract nên phân biệt delete accepted; resource no longer available to user; provider cleanup completed; retention data remains; final state confirmed.

Không trả DELETED trước khi điều kiện cleanup trong contract đạt. Nếu provider eventual consistency, mô tả trạng thái pending và retry/poll behavior.

## 19. Test data governance và privacy

Contract tests thường dùng payload đại diện; phải tránh đưa dữ liệu production nhạy cảm vào fixtures.

- Dùng synthetic data và deterministic IDs.
- Không commit access token, secret hoặc connection string.
- Redact PII trong snapshots, logs và failure output.
- Không sao chép response production nguyên vẹn vào test fixture.
- Dữ liệu fixture cần owner, classification và retention.
- Contract examples nên dùng email/domain giả theo chuẩn nội bộ.
- Test authorization dùng principal giả có scope được định nghĩa.
- Kiểm tra validator không echo raw input nhạy cảm vào error.

Một fixture tốt vừa đại diện edge cases vừa có thể chia sẻ trong repository mà không tạo rủi ro data leakage.

## 20. Observability: phát hiện contract drift trong runtime

CI không bao phủ mọi consumer, mọi phiên bản và mọi cấu hình production. Runtime observability cần bổ sung:
- Request/response schema validation ở boundary có chọn lọc.
- Error rates theo API version, operation và error code.
- Unknown enum/field observations nếu phù hợp.
- Consumer version/user-agent/service identity.
- Event deserialization failures và dead-letter counts.
- Provider verification status và deployed contract revision.
- Deprecated field/endpoint usage.
- Correlation IDs nối request, operation và event.

Không log toàn bộ payload mặc định; có thể chứa PII, secret hoặc dữ liệu kinh doanh. Telemetry nên ghi field/rule/error metadata cần thiết, áp redaction và access controls.

### 20.1. Alert có ý nghĩa

Alert khi contract validation failures tăng đột biến sau deploy; consumer nhận enum/state chưa biết; dead-letter queue tăng do schema mismatch; API version deprecated vẫn có traffic; provider deployed revision khác contract revision đã duyệt; validation rejects tăng sau khi đổi rule; consumer contract verification fail ở release candidate.

Alert cần owner và runbook; không tạo cảnh báo cho mọi request invalid thông thường nếu đó là hành vi user hợp lệ.

## 21. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ lint OpenAPI | Schema đẹp nhưng runtime không tuân thủ | Provider verification và runtime conformance |
| Chỉ test provider unit | Không biết consumer phụ thuộc field nào | Consumer-driven contracts |
| Cho rằng thêm field luôn an toàn | Strict clients/schema có thể fail | Compatibility test và tolerant-reader policy |
| Validate chỉ ở frontend | Client khác bypass | Server/domain/database validation |
| Chỉ dùng DB constraint | Lỗi khó hiểu, feedback muộn | API validation + DB invariant |
| Thay enum value tùy ý | Consumer exhaustive switch fail | Unknown-value strategy/versioning |
| Bỏ field không theo dõi usage | Consumer cũ hỏng | Deprecation và inventory |
| Dùng production payload làm fixture | Rò dữ liệu | Synthetic data |
| Chỉ test happy path | Bỏ qua quota, auth, conflict, invalid state | Negative/boundary matrix |
| Không test concurrent requests | Duplicate resource/quota oversubscription | Race/transaction tests |
| Contract registry không có owner | Schema drift và version rác | Ownership/governance |
| Bỏ qua event replay | Consumer mới không đọc message cũ | Compatibility/replay tests |

## 22. KPI đánh giá chất lượng contract

| KPI | Định nghĩa gợi ý | Ý nghĩa |
|---|---|---|
| **Contract verification pass rate** | Provider builds pass active consumer contracts / tổng provider builds được kiểm tra | Provider giữ cam kết? |
| **Breaking change escape rate** | Breaking changes phát hiện sau deploy / tổng breaking changes | Gate có bắt lỗi sớm? |
| **Consumer breakage incidents** | Incident do API/schema incompatibility theo kỳ | Tác động thực tế |
| **Schema validation failure rate** | Payload không đạt schema / tổng payload được validate | Drift hoặc producer bug |
| **Business validation rejection rate** | Request bị domain rule từ chối / tổng request hợp lệ về cấu trúc | Rule có phù hợp và rõ? |
| **Unknown enum/field rate** | Giá trị consumer không hiểu / tổng giá trị tương ứng | Khả năng tiến hóa |
| **Deprecated API usage** | Request vào endpoint/field sắp sunset | Migration còn bao nhiêu |
| **Contract coverage** | Consumer/provider integrations có contract test / tổng integrations thuộc phạm vi | Khoảng trống test |
| **Mean time to compatibility fix** | Từ phát hiện tới khi provider/consumer tương thích | Khả năng xử lý |
| **Validation defect leakage** | Rule/data defects lọt tới staging/production | Hiệu quả validation |
| **Consumer onboarding time** | Thời gian từ contract access tới first successful integration | DX |
| **Contract feedback latency** | Thời gian từ PR tới compatibility result | Tốc độ developer |

### 22.1. Ví dụ breaking change escape rate

Trong một quý, nhóm phát hiện 12 breaking changes:
- 10 bị chặn trong PR/CI.
- 2 chỉ phát hiện sau khi deploy.

~~~
Breaking change escape rate = 2 / 12 × 100% = 16.7%
Pre-deploy detection rate = 10 / 12 × 100% = 83.3%
~~~

Đây là số liệu giả định. Cần thống nhất cách phân loại breaking change và tránh tính một incident nhiều lần. Một tỷ lệ thấp không có nghĩa an toàn tuyệt đối nếu contract coverage thấp.

### 22.2. Contract coverage không phải số file schema

Một API có OpenAPI document nhưng không có consumer verification hoặc provider conformance có thể vẫn chưa được kiểm thử đầy đủ. Nên đo theo **integration boundaries** và critical consumer flows, không đếm số YAML/JSON files.

## 23. Lộ trình triển khai cho platform team

1. **Inventory:** liệt kê self-service APIs, events, consumers, schemas, data stores và owners.
2. **Chọn critical path:** bắt đầu với workspace create/status/delete hoặc service provisioning API.
3. **Viết contract:** OpenAPI/AsyncAPI/schema với request, response, errors, state, auth và idempotency.
4. **Định nghĩa validation:** structural, semantic, domain, authorization và persistence invariants.
5. **Thêm consumer tests:** ghi expectation thật của portal/CLI/automation.
6. **Thêm provider verification:** chạy contract artifacts trên provider implementation.
7. **Schema compatibility:** kiểm tra old/new readers/writers và database migration window.
8. **CI gates:** lint, diff, breaking-change check, negative tests, migration tests.
9. **Registry/ownership:** version, owner, consumers, deprecation, changelog.
10. **Runtime observation:** error taxonomy, schema failures, unknown enum và deprecated usage.
11. **Mở rộng:** áp dụng cho catalog metadata, templates, resource bindings, CI events và service APIs.

### 23.1. MVP có ích

Một MVP có thể bắt đầu với một REST API self-service có OpenAPI; một consumer chính là portal hoặc CLI; một provider verification suite; error schema và idempotency behavior rõ; schema validation và một số business invariants; compatibility diff trong CI; owner và version của contract; dashboard lỗi contract/validation cơ bản.

Không cần áp dụng full contract registry cho toàn bộ hệ thống ngay từ đầu. Hãy chứng minh một boundary quan trọng có contract, test, owner và quy trình thay đổi rõ ràng rồi mở rộng.

## 24. Bài tập tình huống: thay đổi Workspace API mà không phá portal và CLI

**Bối cảnh:** IDP có Workspace API được dùng bởi Developer Portal, CLI và một automation service. API V1 trả:

~~~json
{
  "workspaceId": "ws-123",
  "state": "READY",
  "owner": "team:commerce",
  "expiresAt": "2026-12-15T10:00:00Z"
}
~~~

Nhóm provider muốn phát hành V2:
- owner đổi thành object gồm teamId và displayName.
- state thêm giá trị WAITING_FOR_CAPACITY.
- expiresAt có thể null cho workspace không có expiry.
- POST create chuyển từ response 201 synchronous sang 202 asynchronous.
- API thêm quota validation và idempotency key.
- Database migration đổi owner column và tách operation table.
- Event WorkspaceReady được phát sau khi provision xong.

Hiện trạng:
- Portal dùng owner như string và switch exhaustive cho state.
- CLI parse response theo schema strict.
- Automation retry POST khi timeout nhưng chưa có idempotency key.
- Worker nhận event và giả định event luôn đến đúng một lần.
- Một số integration test dùng shared database và reset dữ liệu bằng script.

### Yêu cầu thực hành

1. **Consumer inventory:** xác định field/behavior nào từng consumer phụ thuộc.
2. **Breaking change analysis:** phân loại từng thay đổi và giải thích rủi ro.
3. **Migration plan:** đề xuất expand-and-contract để hỗ trợ V1/V2 trong rolling deployment.
4. **OpenAPI:** viết schema request/response/error cho POST 202 và operation status.
5. **Consumer contract:** mô tả expectation của Portal và CLI.
6. **Provider verification:** chọn positive/negative cases.
7. **Schema evolution:** kiểm tra reader cũ với event mới và reader mới với event cũ.
8. **Idempotency:** thiết kế test retry cùng key, payload khác và concurrency.
9. **Data rules:** xác định expiresAt nullable có nghĩa gì, quota reservation và owner validation.
10. **Database migration:** thiết kế migration tương thích với old app/new app cùng tồn tại.
11. **Event semantics:** xử lý duplicate, out-of-order và replay.
12. **Security:** xác minh owner/team không thể bị spoof bằng request body.
13. **CI gates:** xác định checks bắt buộc trước merge và deploy.
14. **Observability:** chọn metrics/alerts phát hiện contract drift sau deploy.
15. **Developer experience:** thiết kế thông báo lỗi và migration guide cho consumer owners.

### Gợi ý hướng giải

Không đổi trực tiếp field owner và state trong cùng một lần nếu Portal/CLI chưa được migrate. Có thể thêm owner object hoặc field mới song song, giữ field cũ trong compatibility window. Khi thêm WAITING_FOR_CAPACITY, consumer cần xử lý unknown state theo policy thay vì giả định enum luôn đóng. Với expiresAt null, contract phải định nghĩa rõ null nghĩa là no expiry, unknown hay not applicable; không dùng cùng một null cho ba ý nghĩa.

POST 202 cần operation endpoint và idempotency semantics. Provider phải reserve quota atomically và trả cùng operation cho retry cùng key/payload. Database migration dùng expand-and-contract để app cũ và mới cùng hoạt động. Event consumer cần idempotency store theo eventId và kiểm tra state transition trước side effect. Contract CI cần consumer verification, provider verification, schema compatibility, migration tests, authorization matrix và negative tests.

### Tiêu chí đánh giá

| Tiêu chí | Bài làm đạt khi |
|---|---|
| **Consumer inventory** | Biết ai dùng contract và field/behavior nào |
| **Compatibility** | Phân loại breaking/additive và có migration plan |
| **API semantics** | 202, operation status, errors và idempotency rõ |
| **Schema evolution** | Reader/writer cũ/mới được kiểm tra |
| **Data correctness** | Cross-field, quota, owner và state invariants được bảo vệ |
| **Persistence** | Migration hỗ trợ rolling deployment |
| **Event reliability** | Duplicate/replay/out-of-order được xử lý |
| **Security** | Authorization dựa principal đáng tin, không dựa body |
| **Operations** | Metrics, alerts, owner và rollback/remediation rõ |
| **Developer Experience** | Consumer có hướng dẫn và feedback dễ hiểu |

## 25. Câu hỏi tự kiểm tra

1. API contract khác schema ở điểm nào?
2. Schema hợp lệ có chứng minh business behavior đúng không?
3. Consumer contract và provider contract khác nhau như thế nào?
4. Contract-first có lợi ích và rủi ro gì?
5. Vì sao OpenAPI lint chưa đủ để xác minh runtime behavior?
6. HTTP 202 khác 201 như thế nào trong API bất đồng bộ?
7. Idempotency key cần scope và retention ra sao?
8. Vì sao error code ổn định quan trọng hơn việc client parse error message?
9. Absent, null và default khác nhau thế nào?
10. JSON Schema có tự thực thi mọi business rule không?
11. Backward và forward compatibility cần xác định reader/writer direction ra sao?
12. Thêm optional field có thể phá consumer trong trường hợp nào?
13. Vì sao enum mới có thể phá generated client?
14. Expand-and-contract giúp rolling deployment như thế nào?
15. Consumer-driven contract test phát hiện điều gì và không chứng minh điều gì?
16. Provider verification nên kiểm tra request, response và auth như thế nào?
17. Vì sao DB unique constraint vẫn cần dù API đã validate?
18. Làm sao bảo vệ quota khi hai request đồng thời cùng thấy quota còn?
19. Event consumer nên xử lý duplicate và out-of-order như thế nào?
20. Khi nào dùng JSON Schema, AsyncAPI, Avro hoặc Protobuf?
21. Validation ở UI có thể thay server-side validation không?
22. Làm sao tránh error response tiết lộ resource hoặc data của tenant khác?
23. Vì sao migration test cần old app và new app trong cùng compatibility window?
24. Contract coverage nên đo theo file schema hay integration boundary?
25. Một schema compatibility check pass có chứng minh mọi business flow an toàn không?

## Thuật ngữ tham khảo

| Thuật ngữ | Nghĩa |
|---|---|
| **API contract** | Cam kết về request, response, behavior, errors và semantics |
| **Schema** | Cấu trúc, type và constraint của dữ liệu |
| **Validation rule** | Điều kiện xác định dữ liệu có hợp lệ trong ngữ cảnh hay không |
| **Consumer** | Thành phần sử dụng API/event/data |
| **Provider** | Thành phần cung cấp API/event/data |
| **Consumer-driven contract testing** | Kiểm thử provider theo expectation thực tế của consumer |
| **Provider verification** | Xác minh implementation đáp ứng contract |
| **Schema conformance** | Kiểm tra payload runtime tuân thủ schema |
| **Backward compatibility** | Reader cũ xử lý được dữ liệu writer mới theo policy |
| **Forward compatibility** | Reader mới xử lý được dữ liệu writer cũ theo policy |
| **Contract drift** | Document, generated clients và runtime không còn đồng bộ |
| **Expand-and-contract** | Mở rộng tương thích, migrate consumer, rồi mới loại bỏ phần cũ |
| **Idempotency** | Lặp request theo contract không tạo side effect trùng |
| **Data invariant** | Điều kiện phải luôn đúng trong dữ liệu/hệ thống |
| **Contract registry** | Nơi quản lý contract/schema version, owner và compatibility |
| **Deprecation** | Thông báo và lộ trình loại bỏ API/field/schema cũ |

## Kết luận

**Kiểm thử hợp đồng API, schema và quy tắc kiểm tra dữ liệu** giúp các thành phần phát triển độc lập mà vẫn giao tiếp đúng. API contract phải mô tả request, response, error, authentication, authorization, state và retry semantics; schema xác định cấu trúc dữ liệu; validation rules bảo vệ ngữ nghĩa và invariant ở domain/database. Consumer-driven tests, provider verification, schema conformance, compatibility tests, negative/boundary tests và migration tests bổ sung cho nhau.

Trong **Internal Developer Platform**, các contract quan trọng nằm ở service catalog, template metadata, self-service API, workspace/resource lifecycle, CI events và các provider tích hợp. Đưa contract vào version control, gắn owner, kiểm tra compatibility trong CI và quan sát drift sau deploy giúp platform team thay đổi an toàn. Developer nhận được API có hành vi dự đoán được, lỗi có cấu trúc và hướng sửa rõ ràng; platform giữ được khả năng tiến hóa mà không làm gãy workflow của consumer.

