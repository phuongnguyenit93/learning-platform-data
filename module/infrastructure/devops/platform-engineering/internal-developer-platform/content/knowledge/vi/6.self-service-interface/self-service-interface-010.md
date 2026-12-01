# Cung cấp API ổn định cho tự động hóa mà không phụ thuộc thao tác giao diện

## 1. Từ "bấm nút trên portal" đến một hợp đồng có thể tự động hóa

Một developer mở **Internal Developer Platform (IDP)**, chọn "Tạo database" trên portal, điền vài trường và bấm Submit. Trải nghiệm có vẻ tự phục vụ. Nhưng khi nhóm muốn tạo 20 môi trường thử nghiệm từ CI, họ phát hiện thao tác chỉ chạy được qua phiên trình duyệt: hệ thống không có endpoint công bố, payload phụ thuộc state của giao diện, phải giả lập click hoặc gọi các API nội bộ chưa được hỗ trợ.

Đây là một **giới hạn kiến trúc**, không chỉ là thiếu CLI. Một tính năng chỉ hoạt động ổn định qua UI khó có thể trở thành nền tảng cho pipeline, template, GitOps và tích hợp giữa các nhóm.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được xây như **một sản phẩm nội bộ** giúp lập trình viên tạo service, cấp tài nguyên và triển khai theo các *golden paths*, kết hợp service catalog, template, self-service API, chính sách bảo vệ, vận hành nền tảng và đo trải nghiệm developer. Vì thế, API phải là **giao diện sản phẩm có hợp đồng**, không phải endpoint bí mật nằm sau một nút bấm.

**Mục tiêu:** cùng một ý định như "cấp một database quan hệ cho `orders-api` ở staging" có thể được gửi từ portal, CLI, CI pipeline, Git reconciler hoặc hệ thống tích hợp mà **không đổi ngữ nghĩa, không bỏ qua guardrail và không phụ thuộc vòng đời phiên trình duyệt**.

Một API đáng tin cậy phải trả lời:

1. **Tôi có thể yêu cầu capability nào?** Có khả năng khám phá schema, phiên bản, quyền và giới hạn.
2. **Tôi gửi yêu cầu thế nào?** Request/response và lỗi được tài liệu hóa, ổn định.
3. **Điều gì xảy ra khi chạy lâu?** Có operation ID, trạng thái, kết quả và cách phục hồi.
4. **Thử lại có an toàn không?** Có idempotency và xử lý conflict.
5. **Khi nào thay đổi sẽ làm hỏng automation?** Có versioning, compatibility policy và deprecation.
6. **Tôi có thể vận hành, quan sát và hỗ trợ tích hợp không?** Có audit, correlation ID, SLO và hướng khắc phục.

### Kết quả học tập

Sau bài này, bạn có thể thiết kế **capability-oriented API**, tách control plane API khỏi portal, dùng schema và OpenAPI cho tích hợp, thiết kế tác vụ bất đồng bộ, xử lý auth/policy/idempotency/concurrency, đảm bảo tương thích qua các phiên bản, kiểm thử contract và đo độ tin cậy của API như một sản phẩm.

## 2. "API-first" là tư duy hợp đồng, không phải thêm endpoint cuối dự án

**API-first** trong IDP không có nghĩa mọi chức năng đều phải là REST. Nó có nghĩa các thao tác trọng yếu được mô hình hóa bằng **hợp đồng miền độc lập với UI**, có định danh, trạng thái, chính sách và ngữ nghĩa có thể kiểm tra.

### Ba cách tổ chức thường gặp

| Cách làm | Hậu quả với automation |
| --- | --- |
| **UI-first không có contract:** frontend gọi các endpoint tùy biến theo màn hình | CLI phải bắt chước request của trình duyệt; thay UI có thể làm pipeline hỏng |
| **API wrapper quanh script:** mỗi endpoint chạy một script hạ tầng | Thao tác khó chuẩn hóa, lỗi không nhất quán, khó kiểm soát retry/partial failure |
| **Capability contract + control plane:** portal/CLI/API/Git gửi cùng intent vào lớp miền | Có thể giữ schema, policy, status và version ổn định qua nhiều kênh |

**Không phụ thuộc giao diện** không có nghĩa mọi người phải dùng API. Portal vẫn là một kênh quan trọng, đặc biệt cho khám phá, biểu mẫu có hướng dẫn và preview. Nhưng **logic nghiệp vụ, quyền và operation tracking không được chỉ tồn tại ở frontend**.

### Sơ đồ kiến trúc

~~~mermaid
flowchart TD
    Portal["Developer Portal"] --> API["Public Internal Platform API"]
    CLI["CLI / SDK"] --> API
    CI["CI / Automation"] --> API
    Git["GitOps Adapter / PR workflow"] --> API
    API --> Auth["Authentication + Authorization"]
    Auth --> Domain["Capability contract / validation"]
    Domain --> Policy["Policy + quota + approval"]
    Policy --> Plan["Plan / diff / cost"]
    Plan --> Workflow["Durable workflow orchestrator"]
    Workflow --> Adapters["Resource adapters / deployment controllers"]
    Adapters --> Infra["Cloud / Kubernetes / services"]
    Workflow --> Store["Operation / resource status"]
    API --> Store
    Store --> Portal
    Store --> CLI
    Store --> CI
~~~

Đây là **kiến trúc logic tham khảo**. Các thành phần có thể cùng triển khai trong một dịch vụ hoặc tách riêng tùy quy mô. Điểm bắt buộc là **hợp đồng và trách nhiệm rõ ràng**, không phải số lượng microservice.

## 3. Phân biệt API sản phẩm với API của nhà cung cấp hạ tầng

Một IDP có thể sử dụng Kubernetes, Terraform, cloud API hoặc SaaS để hiện thực capability. Không nên sao chép nguyên tham số của các hệ thống ấy vào self-service API mà không có lý do.

| Developer muốn | API theo capability | API phơi lộ hạ tầng |
| --- | --- | --- |
| Một database dùng được bởi service | `managed-database` với `serviceRef`, `size`, `dataClass` | `instanceClass`, `subnetGroupId`, `iamRoleArn`... |
| Môi trường preview cho PR | `preview-environment`, `sourceRef`, `ttlHours` | Namespace YAML, ingress controller, helm release |
| Triển khai phiên bản ứng dụng | `deployment`, `artifact`, `environment`, `strategy` | Điều khiển thủ công các controller API rời rạc |
| Cho ứng dụng publish event | `event-publisher-binding` với principal và topic | Policy JSON tùy ý cấp quyền rộng |

**Capability API** nhận ý định và ràng buộc có ý nghĩa với developer; **adapter** quyết định chi tiết implementation phù hợp golden path và policy.

Tuy nhiên, không nên giả vờ mọi khác biệt hạ tầng đều không tồn tại. Các capability có thể cần extension được quản lý, profile theo môi trường, hoặc trường hợp ngoại lệ có review. Trừu tượng hóa tốt **giấu độ phức tạp không cần thiết, nhưng không giấu giới hạn và hậu quả quan trọng**.

## 4. Định nghĩa hợp đồng miền cho một yêu cầu

Một contract nên có những thành phần:

- **Capability ID và version:** cho biết đang yêu cầu khả năng nào với ngữ nghĩa nào.
- **Target và owner:** service, team, environment hoặc resource đang thay đổi.
- **Intent:** kết quả mong muốn và các thông số nghiệp vụ.
- **Constraints:** phân loại dữ liệu, yêu cầu sẵn sàng, TTL, policy tier.
- **Source reference:** commit/PR/artifact khi là triển khai.
- **Lifecycle:** persistent hay temporary, expiry và cách quản lý.
- **Metadata có kiểm soát:** labels/annotations trong phạm vi cho phép.
- **Request identity:** idempotency key, actor từ auth context và correlation ID.
- **Output contract:** operation/status/resource references khi được tiếp nhận.

Ví dụ manifest **minh họa** cho database:

~~~yaml
apiVersion: idp.example.internal/v1
kind: CapabilityRequest
metadata:
  name: orders-db
spec:
  capability: managed-relational-database
  capabilityVersion: v1
  serviceRef: team-commerce/orders-api
  environment: staging
  intent:
    workload: transactional
    size: standard
    storageGiB: 20
    dataClass: internal
  lifecycle:
    mode: persistent
~~~

YAML trên không phải API của sản phẩm cụ thể. Nó chỉ cho thấy developer mô tả **database cần dùng** thay vì phải biết cấu trúc VPC hoặc Terraform module.

### Không tin dữ liệu actor từ request body

Actor/identity phải đến từ cơ chế xác thực tin cậy (token, workload identity, mTLS hoặc cơ chế tổ chức lựa chọn). Nếu payload có `requestedBy` để thuận tiện hiển thị, trường đó **không được dùng thay danh tính đã xác thực** khi quyết định quyền.

## 5. Tạo danh mục capability có thể khám phá bằng máy

Automation cần biết capability nào tồn tại và schema nào hợp lệ. Nếu người dùng phải đọc wiki hoặc scrape HTML mới tìm ra profile, API chưa đủ self-service.

Một lớp discovery có thể công bố:

| Năng lực | Ví dụ API | Ý nghĩa |
| --- | --- | --- |
| Danh sách capability | `GET /v1/capabilities` | Những capability người gọi có thể biết |
| Chi tiết capability | `GET /v1/capabilities/{id}` | Mô tả, version, ownership, output |
| Request schema | `GET /v1/capabilities/{id}/schemas/{version}` | Fields, enums, constraints |
| Supported profiles | Qua detail/schema hoặc endpoint riêng | Size, region, backup tier, TTL |
| Policy/eligibility summary | API kiểm tra theo actor/target | Quyền và giới hạn có thể công bố |
| Examples/docs | Links có version | Mẫu request cho CLI/CI/Git |

### Metadata khả năng minh họa

~~~json
{
  "id": "managed-relational-database",
  "version": "v1",
  "displayName": "Database quan hệ được quản lý",
  "lifecycle": "supported",
  "profiles": ["small", "standard", "high-availability"],
  "environments": ["dev", "staging", "production"],
  "requestSchemaRef": "/v1/capabilities/managed-relational-database/schemas/v1",
  "documentation": "/docs/capabilities/managed-database/v1",
  "owner": "platform-data",
  "supports": ["plan", "provision", "update", "decommission"]
}
~~~

Dữ liệu chỉ là ví dụ; tên profile, owner và environment phải lấy từ catalog thực. Discovery có thể **lọc hoặc ẩn thuộc tính** theo quyền, song backend vẫn phải thực thi authorization cuối cùng khi request đến.

## 6. Schema rõ ràng để cả người và công cụ hiểu giống nhau

Đối với request/response, nên có schema chuẩn hóa: JSON Schema, OpenAPI hoặc định dạng tương đương tùy hệ sinh thái. Một schema có ích phải chỉ rõ:

- Kiểu dữ liệu, trường bắt buộc, nullable/optional, enum và phạm vi giá trị.
- Đơn vị: GiB hay GB, giây hay giờ, currency và kỳ tính.
- Default do server áp dụng và cách trả lại giá trị đã chuẩn hóa.
- Ràng buộc giữa nhiều field; khi schema chưa diễn đạt đủ phải có domain validation riêng.
- Khả năng mở rộng và quy tắc xử lý unknown fields.
- Giá trị read-only, server-generated và trường user được phép nhập.
- Version và chính sách compatibility.
- Ví dụ hợp lệ và không hợp lệ.

Một trích đoạn JSON Schema giả định:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "DatabaseIntent",
  "type": "object",
  "additionalProperties": false,
  "required": ["size", "storageGiB", "dataClass"],
  "properties": {
    "size": {
      "type": "string",
      "enum": ["small", "standard", "high-availability"]
    },
    "storageGiB": {
      "type": "integer",
      "minimum": 1
    },
    "dataClass": {
      "type": "string",
      "enum": ["public", "internal", "confidential"]
    }
  }
}
~~~

Schema chỉ kiểm tra hình thức và một số invariants. **Quyền, quota, tính khả thi và policy động** phải được backend kiểm tra theo context; không dùng form validation làm hàng rào bảo mật.

### Không bỏ qua field sai chính tả âm thầm

Nếu client gửi `storagGiB` thay vì `storageGiB`, việc server lặng lẽ dùng default có thể tạo resource sai chi phí. Với input contract, nên có quy tắc rõ: từ chối unknown fields ở các payload nhạy cảm hoặc có cơ chế kiểm tra tương đương, kèm field path và hướng sửa. Đối với response, client thường cần chịu được trường mới theo compatibility policy đã công bố.

## 7. OpenAPI như một hợp đồng có kiểm thử

OpenAPI hữu ích để mô tả đường dẫn, operation, parameter, schema, response, security và error codes; từ đó sinh tài liệu, SDK và các phép kiểm tra hợp đồng.

Trích đoạn OpenAPI tối giản **mang tính minh họa**:

~~~yaml
openapi: 3.1.0
info:
  title: Internal Developer Platform API
  version: 1.0.0
paths:
  /v1/capability-requests:
    post:
      operationId: createCapabilityRequest
      summary: Submit a capability request
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CapabilityRequest"
      responses:
        "202":
          description: Request accepted for asynchronous processing
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/AcceptedOperation"
        "422":
          description: Domain validation failed
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CapabilityRequest:
      type: object
      required: [capability, serviceRef, environment, intent]
      properties:
        capability: {type: string}
        serviceRef: {type: string}
        environment: {type: string}
        intent: {type: object}
    AcceptedOperation:
      type: object
      required: [requestId, operationId, state]
      properties:
        requestId: {type: string}
        operationId: {type: string}
        state: {type: string}
~~~

Bản trích đoạn chưa đủ để diễn đạt toàn bộ policy, status schema hoặc error responses. Triển khai thật phải xác định những phần ấy và kiểm thử tính đúng đắn của tài liệu. **OpenAPI file tồn tại không có nghĩa API vận hành đúng contract** nếu backend, gateway và SDK không được kiểm tra tương thích.

## 8. Xác định các thao tác cốt lõi: discovery, plan, request, status, lifecycle

Không nên bắt automation làm các bước UI giả tạo. API có thể biểu diễn một hành trình đầy đủ thành những thao tác rõ ràng.

| Nhóm | Thao tác | Điều cần cam kết |
| --- | --- | --- |
| **Discover** | List/detail capabilities, profiles, templates | Dữ liệu có version và quyền truy cập rõ |
| **Validate/Plan** | Kiểm tra request, tính tác động dự kiến | Không có side effects ngoài những gì đã công bố |
| **Submit** | Tạo request/change operation | Idempotency, trả operation ID |
| **Status** | Đọc state, steps, errors và links | Trạng thái bền vững, timestamps |
| **Events** | Đọc lịch sử hoặc subscribe | Thứ tự/deduplication/replay khi có |
| **Inspect resource** | Đọc spec và observed readiness | Phân biệt desired/actual |
| **Update** | Yêu cầu đổi cấu hình | Concurrency, preview và version |
| **Decommission** | Yêu cầu thu hồi | Policy, retention, approval, kết quả cleanup |

API không cần ép mọi capability vào một endpoint khổng lồ. Có thể có resource-specific API hoặc generic capability-request API, nhưng mỗi trường hợp phải rõ **trách nhiệm, schema và vòng đời**. Dùng generic contract mà chấp nhận bất kỳ JSON tùy ý thường làm mất khả năng validate/version.

## 9. Một hành trình tự động hóa đầy đủ: tạo database từ CI

Xét một CI pipeline cần database thử nghiệm cho `orders-api` ở staging. Quy trình khuyến nghị:

1. CI lấy **workload identity** có quyền giới hạn trên đúng service/environment.
2. Tra discovery/schema hoặc dùng phiên bản contract đã pin.
3. Sinh intent từ cấu hình đã review; không lấy giá trị bí mật từ file repo.
4. Gọi **plan** nếu cần để xem validation, quota, policy, chi phí và resource diff.
5. Gửi request kèm **idempotency key ổn định theo ý định**.
6. Nhận `requestId` và `operationId`; không coi HTTP `202` là database đã READY.
7. Theo dõi operation có timeout/backoff; nếu cần approval, ghi nhận trạng thái chờ.
8. Chỉ chạy migration/test sau khi **completion contract** và trạng thái resource phù hợp.
9. Thu hồi tài nguyên thử nghiệm theo lifecycle/TTL/policy.
10. Lưu operation ID, resource ID và kết quả trong CI logs có kiểm soát quyền.

~~~mermaid
sequenceDiagram
    participant CI as CI Pipeline
    participant API as IDP API
    participant Policy as Policy / Quota
    participant WF as Workflow
    participant DB as Resource Provider
    CI->>API: POST plan (intent)
    API->>Policy: Validate request and permissions
    Policy-->>API: Decision + constraints
    API-->>CI: Plan + assumptions
    CI->>API: POST request + idempotency key
    API-->>CI: 202 + operationId
    CI->>API: GET operation status
    API-->>CI: RUNNING / NOT_READY
    WF->>DB: Provision + bind + verify
    DB-->>WF: Observed results
    CI->>API: GET operation status
    API-->>CI: SUCCEEDED + resource READY
    CI->>DB: Run migration / integration test
~~~

Đây là hành trình **minh họa**. Trong thực tế CI cũng phải xử lý `REJECTED`, `WAITING_APPROVAL`, `FAILED`, timeout, quota thay đổi hoặc lỗi mạng. Không giả định operation luôn thành công.

## 10. HTTP semantics: nhận yêu cầu khác hoàn tất công việc

Đối với tác vụ bất đồng bộ, một thiết kế rõ ràng có thể dùng `POST` và trả `202 Accepted` kèm đường theo dõi.

~~~http
POST /v1/capability-requests
Authorization: Bearer <workload-token>
Idempotency-Key: build-184-orders-db-staging
Content-Type: application/json

{
  "capability": "managed-relational-database",
  "capabilityVersion": "v1",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "name": "orders-db-pr-184",
  "intent": {
    "size": "small",
    "storageGiB": 10,
    "dataClass": "internal"
  }
}
~~~

Response minh họa:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-2042
Retry-After: 3
Content-Type: application/json

{
  "requestId": "req-2042",
  "operationId": "op-2042",
  "state": "RECEIVED",
  "resourceReady": false,
  "links": {
    "status": "/v1/operations/op-2042",
    "service": "/v1/services/team-commerce/orders-api"
  }
}
~~~

`202` chỉ phản ánh **đã nhận để xử lý**, không bảo đảm kết quả sẽ thành công. `Retry-After: 3` nếu có là gợi ý thời điểm thăm dò, **không** cam kết resource READY sau ba giây.

### Khi nào dùng 200/201/202?

| Phản hồi | Sử dụng điển hình | Điều cần tránh |
| --- | --- | --- |
| `200 OK` | Đọc dữ liệu hoặc thao tác đồng bộ trả kết quả đầy đủ | Hiểu lầm kết quả HTTP là health của resource |
| `201 Created` | Resource đã được tạo theo hợp đồng synchronous create, có URL định danh khi phù hợp | Trả 201 khi chỉ enqueue job mà không nói rõ đối tượng tạo là operation |
| `202 Accepted` | Yêu cầu sẽ được xử lý bất đồng bộ | Gọi đó là provisioning completed |
| `4xx` có cấu trúc | Input, auth, conflict, policy, quota hoặc điều kiện client phải xử lý | Trả một lỗi "Bad request" chung cho mọi trường hợp |
| `5xx` | Lỗi phía server/phụ thuộc | Khuyên retry vô điều kiện nếu request có side effect |

Không phải API nào cũng dùng tất cả status; điều quan trọng là **ngữ nghĩa nhất quán và tài liệu đầy đủ**.

## 11. Hợp đồng operation cho tác vụ chạy lâu

API chỉ ổn định thực sự khi có **cách quan sát và phục hồi** sau khi submit. Một operation object nên có:

- `operationId`, `requestId`, `type` và target.
- `state` với trạng thái được công bố.
- `currentStep`, lịch sử attempts, progress có ý nghĩa.
- `resourceRefs` và `result` khi có.
- `error.code`, failed step, remediation khi lỗi.
- `createdAt`, `updatedAt`, `completedAt` và trạng thái nguồn.
- `nextActions` theo state và quyền hiện tại.
- `links` tới resource, docs, logs, support/PR.
- Version/schema và correlation ID phục vụ tích hợp.

Ví dụ truy vấn:

~~~http
GET /v1/operations/op-2042
Authorization: Bearer <workload-token>
Accept: application/json
~~~

Kết quả khi chạy:

~~~json
{
  "operationId": "op-2042",
  "requestId": "req-2042",
  "type": "managed-database.provision",
  "state": "RUNNING",
  "stateVersion": 12,
  "currentStep": {
    "id": "configure-service-binding",
    "state": "RUNNING",
    "attempt": 1
  },
  "resource": {
    "id": "team-commerce/staging/orders-db-pr-184",
    "readinessState": "NOT_READY"
  },
  "updatedAt": "2026-12-01T08:05:00Z",
  "links": {
    "self": "/v1/operations/op-2042",
    "history": "/v1/operations/op-2042/events"
  }
}
~~~

### Trạng thái operation và resource không phải một

| Operation | Resource | Ý nghĩa |
| --- | --- | --- |
| `RECEIVED` | Chưa tồn tại | Request đã ghi nhận, chưa có resource |
| `WAITING_APPROVAL` | Chưa thay đổi | Cần review trước khi thực thi |
| `RUNNING` | `PROVISIONING` | Workflow đang tạo/cấu hình |
| `VERIFYING` | `NOT_READY` | Chưa đạt tiêu chí sử dụng |
| `SUCCEEDED` | `READY` | Với operation provisioning, tiêu chí đã đạt |
| `FAILED` | `PARTIAL` | Có tài nguyên tạo một phần nhưng capability chưa dùng được |
| `SUCCEEDED` | `DEGRADED` về sau | Operation lịch sử đã xong, health hiện tại đã suy giảm |

**Điều kiện quan trọng:** ý nghĩa `SUCCEEDED` phụ thuộc **loại operation**. Operation tạo PR thành công chỉ chứng minh PR đã tạo; deployment/runtime là vòng đời riêng.

## 12. Idempotency: yêu cầu không được nhân đôi khi client thử lại

CI có thể bị restart, mạng có thể timeout sau khi backend đã nhận request, SDK có thể retry. Nếu mỗi lần `POST` tạo một database khác, API không đủ an toàn cho automation.

### Hợp đồng idempotency cần định nghĩa

1. Client cung cấp `Idempotency-Key` cho một **ý định cụ thể**.
2. Backend lưu key cùng actor/tenant/scope, payload fingerprint và kết quả request.
3. Retry **cùng key, cùng payload** trong thời hạn hiệu lực trả lại request/operation tương ứng.
4. **Cùng key nhưng payload khác** bị từ chối theo contract; không âm thầm sửa request đã gửi.
5. Xử lý **hai request đồng thời** bằng cơ chế atomic/uniqueness, không chỉ tra cứu rồi tạo.
6. Công bố **thời gian lưu key**; sau expiry, client không được giả định vẫn chống trùng.
7. Khi provider timeout, workflow phải đối soát resource thực trước khi retry bước có side effect.
8. Mọi replay/retry có audit và correlation, không biến request trùng thành resource trùng.

### Minh họa retry sau timeout

~~~text
CI gửi POST (key=build-184-orders-db-staging)
        |
        +-- Backend lưu req-2042 / op-2042
        |
        +-- Response bị mất do mạng
        |
CI retry POST cùng key và payload
        |
        +-- Backend trả lại op-2042
        |
        +-- Không tạo database thứ hai
~~~

**Disable nút Submit trên portal không thay thế idempotency backend.** CI không có nút; hai runner có thể gửi đồng thời, và một lần mất response có thể khiến người dùng thử lại từ thiết bị khác.

### Đặt key theo ý định hay theo lần build?

Nếu mỗi lần CI chạy lại một **công việc mong muốn tạo cùng một resource**, key cần phản ánh quy tắc deduplication của công việc đó. Nếu mỗi build cần môi trường **riêng**, phải dùng resource identity/key khác có chủ ý. Đừng lấy timestamp ngẫu nhiên cho mọi retry rồi mong backend hiểu đó là cùng yêu cầu.

## 13. Retry, timeout, rate limit và backoff

Không phải mọi lỗi đều có thể retry. Cần tách **mức transport**, **request**, **operation** và **provider step**.

| Tình huống | Diễn giải | Hành động phù hợp |
| --- | --- | --- |
| HTTP connect timeout khi submit | Chưa biết request có tới backend không | Tra theo key/request ID hoặc retry idempotent |
| HTTP `429` | Quá mức gọi API cho phép | Tôn trọng `Retry-After` nếu có; backoff |
| HTTP `503` | Server/dependency tạm lỗi | Retry theo contract; không tạo key mới cho cùng intent |
| HTTP `422` | Input/domain validation lỗi | Sửa dữ liệu, không retry nguyên payload |
| `WAITING_APPROVAL` | Cần quyết định người duyệt | Theo dõi/đưa context, không spam POST |
| `RUNNING` | Workflow đang chạy | Poll có giới hạn, không gửi request khác |
| `FAILED` retryable step | Lỗi trong workflow, có đường recovery | Gọi action có quyền/idempotency, không tự tạo mới |
| Client `wait` timeout | Công cụ ngừng chờ | Operation có thể tiếp tục; giữ ID |
| Provider timeout | Không chắc side effect đã xảy ra | Reconcile resource trước khi retry |

### Chính sách polling

Một client tốt có thể:

- Bắt đầu theo gợi ý `Retry-After`/polling guidance của API.
- Dùng backoff có giới hạn, thêm jitter để tránh nhiều CI đồng loạt gọi.
- Có deadline chờ tổng, không poll vô hạn.
- Xử lý `401`/`403` theo auth, không retry mù quáng.
- Khi deadline hết, **trả operation ID và trạng thái quan sát cuối**.
- Dừng polling khi operation terminal theo contract của operation type.
- Không coi "đã chờ 15 phút" là workflow thất bại nếu backend vẫn chạy.
- Khi operation status chưa truy cập được, báo **không xác minh được** thay vì đoán kết quả.

Một CLI/SDK có thể cung cấp `waitUntilReady`, nhưng **hàm đó phải kiểm tra đúng readiness contract**, không chỉ thấy status API trả 200.

## 14. HTTP errors và mã lỗi domain có cấu trúc

Automation cần phân nhánh theo mã lỗi ổn định, không parse câu thông báo được bản địa hóa.

Ví dụ response khi storage vượt quota:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://idp.example.internal/problems/quota-exceeded",
  "title": "Quota exceeded",
  "status": 422,
  "detail": "Storage request exceeds available team quota.",
  "code": "QUOTA_EXCEEDED",
  "instance": "/v1/requests/req-2042",
  "errors": [
    {
      "path": "intent.storageGiB",
      "requestedGiB": 20,
      "availableGiB": 10
    }
  ],
  "requestId": "req-2042"
}
~~~

Đây là mẫu **mở rộng Problem Details minh họa**, không phải mẫu bắt buộc. `code`, `errors` và `requestId` là các extension theo API contract; nếu request bị chặn trước khi lưu, không được bịa request ID đã được lưu. Những giá trị quota có thể cần lọc theo quyền người xem.

### Bảng lỗi thực dụng

| HTTP code thường dùng | Domain code ví dụ | Client nên làm gì |
| --- | --- | --- |
| `400` | `REQUEST_MALFORMED` | Sửa format/schema |
| `401` | `AUTHENTICATION_REQUIRED` | Lấy token hợp lệ theo flow đã công bố |
| `403` | `PERMISSION_DENIED` | Xin quyền hoặc đổi target |
| `404` | `TARGET_NOT_FOUND` | Kiểm tra ID/quyền; không dò tài nguyên khác |
| `409` | `RESOURCE_CONFLICT` | Đọc trạng thái hiện tại, đổi intent hoặc giải quyết xung đột |
| `412` | `PRECONDITION_FAILED` | Làm mới version/plan trước cập nhật |
| `422` | `QUOTA_EXCEEDED` hoặc `POLICY_VALIDATION_FAILED` | Sửa payload/giới hạn |
| `429` | `RATE_LIMITED` | Backoff theo guidance |
| `500` / `503` | `PLATFORM_DEPENDENCY_UNAVAILABLE` | Kiểm tra retryability; giữ cùng idempotency key |

Cách chọn status thực tế có thể khác nhưng **phải có quy ước nhất quán**. Không trả `200 OK` với `{"error":"failed"}` làm cách duy nhất cho client phát hiện lỗi. Không trả stack trace hoặc secret trong error detail.

## 15. Xác thực và danh tính dành riêng cho automation

Một portal thường dùng danh tính người qua SSO; CI/CD chạy không tương tác nên cần **workload identity**. Dùng cookie trình duyệt hoặc tài khoản cá nhân cố định trong pipeline tạo rủi ro bảo mật và vận hành.

### Những mô hình có thể chọn

- **OIDC/OAuth-based workload identity** theo mô hình identity provider của tổ chức; token có audience, lifetime, subject và scope phù hợp.
- **Federated identity** giữa CI và cloud/IDP, giảm nhu cầu lưu secret dài hạn.
- **mTLS/service identity** trong hạ tầng nơi phù hợp.
- **Short-lived access token** với cơ chế cấp/rotate được công bố.
- **User-delegated auth** cho CLI tương tác, theo flow được phê duyệt (ví dụ browser/device flow khi thích hợp).
- **Service account** có ownership/audit rõ thay vì chia sẻ tài khoản cá nhân.

Lựa chọn cụ thể phụ thuộc IAM, gateway và threat model. Không coi **Bearer token** là đủ an toàn nếu quyền, vòng đời và lưu trữ token chưa được thiết kế.

### Các thuộc tính cần kiểm tra

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `issuer`, `audience` | Token do nguồn tin cậy cấp, dành cho API này |
| `subject` | Danh tính workload/human rõ |
| Scope/role | Hạn chế hành động được cấp |
| Team/service binding | Danh tính được phép thao tác resource nào |
| Environment | Dev/staging/production không bị hiểu lẫn |
| Expiry/revocation | Quyền có thời hạn và có thể thu hồi |
| Provenance | Pipeline/repository/branch hoặc workload nào đã phát sinh |
| Audit correlation | Gắn request với actor thật và operation |

**Không lấy danh tính từ một header do client tự đặt** như `X-User: admin` nếu gateway không xác thực/ghi đè header đúng cách. Backend nên xác minh claims và policy theo source tin cậy.

## 16. Authorization, policy, quota và approval thống nhất mọi kênh

Automation không được trở thành đường tắt vượt quyền chỉ vì không qua portal.

Một policy decision thường dựa trên:

~~~text
Decision = evaluate(
  authenticatedActor,
  action,
  targetService,
  environment,
  capability,
  dataClassification,
  requestIntent,
  organizationPolicy,
  quotaAndBudgetContext
)
~~~

Ví dụ:

- Pipeline của `orders-api` có thể tự tạo preview database với TTL trong staging.
- Cùng pipeline **không** được tự tạo production database nếu thiếu review.
- Developer có quyền gửi change request nhưng chưa có quyền apply production.
- Mọi yêu cầu phải thỏa encryption, backup, network isolation và data policy.
- Đối tượng được phép xem operation không đương nhiên được retry hoặc cancel.

### Policy decision có thể bao gồm

| Decision | Nghĩa | Automation xử lý |
| --- | --- | --- |
| `ALLOWED` | Được thực hiện trong điều kiện hiện tại | Tiếp tục plan/submit |
| `DENIED` | Không được phép | Trả lỗi cấu trúc và remediation |
| `REQUIRES_APPROVAL` | Được nộp yêu cầu nhưng cần người duyệt | Nhận operation/PR chờ review |
| `BLOCKED_BY_QUOTA` | Vượt hạn mức kỹ thuật | Đổi profile/TTL hoặc xin quota |
| `UNKNOWN` | Chưa thể xác minh quyết định | Không bypass guardrail, trả trạng thái rõ |

Backend cần **tái kiểm tra** ở bước nhạy cảm trước apply; policy/quota có thể đổi sau plan hoặc approval. Chữ ký token hợp lệ không có nghĩa actor được sửa mọi service.

## 17. Plan và dry-run phải có ngữ nghĩa thực

Một bước `plan` hữu ích để client/CI nhận được **validation, policy, quota, cost estimate và resource impact** trước khi gửi thao tác có side effect.

~~~http
POST /v1/capability-requests:plan
Authorization: Bearer <workload-token>
Content-Type: application/json

{
  "capability": "managed-relational-database",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "intent": {
    "size": "small",
    "storageGiB": 10,
    "dataClass": "internal"
  }
}
~~~

Response ví dụ:

~~~json
{
  "planId": "plan-2042",
  "status": "READY_TO_SUBMIT",
  "expiresAt": "2026-12-01T09:30:00Z",
  "authorization": {
    "decision": "ALLOWED"
  },
  "policyChecks": [
    {"code": "ENCRYPTION_REQUIRED", "status": "PASS"},
    {"code": "NETWORK_PRIVATE", "status": "PASS"}
  ],
  "cost": {
    "currency": "USD",
    "period": "month",
    "estimateType": "SCENARIO",
    "amount": null,
    "unknowns": ["No current pricing data for this profile"]
  },
  "impact": {
    "creates": ["managed-database", "service-binding"],
    "updates": [],
    "deletes": []
  }
}
~~~

Dữ liệu là **ví dụ**. `amount: null` minh họa trường hợp **chưa có giá đáng tin**, không đồng nghĩa chi phí bằng 0.

### Những câu hỏi plan phải trả lời

- **Có side effect không?** Nếu có reservation, quota lock hoặc resource tạm, phải công bố.
- **Plan valid đến khi nào?** Có `expiresAt`, revision/hash nếu cần.
- **Policy/cost ở thời điểm nào?** Cần timestamp và assumptions.
- **Điều gì chắc chắn, điều gì còn thay đổi?** Provider capacity và usage costs có thể không đoán được.
- **Khi nào phải review lại?** Nếu payload, policy, desired revision hoặc tác động thay đổi.
- **API submit có chấp nhận plan ID?** Nêu rõ cách liên kết và điều kiện invalidation.

Không bao giờ coi "plan pass" là quyền thực thi vĩnh viễn.

## 18. Concurrency control: hai client cùng sửa một tài nguyên

Một workflow tự động có thể bị race condition với portal hoặc pipeline khác. Ví dụ CI muốn tăng replica từ 2 lên 3, còn developer đổi profile trong portal, cả hai gửi dựa trên trạng thái cũ.

### Những chiến lược thông dụng

- **Optimistic concurrency:** resource có version/ETag; update yêu cầu `If-Match` hoặc `expectedVersion`.
- **Per-resource serialization:** tuần tự hóa operation thay đổi cùng resource.
- **Conflict-aware merge:** chỉ hợp nhất những field có ngữ nghĩa rõ, không tự merge IAM hoặc storage bất cẩn.
- **Leases/locks:** dùng khi cần, với expiry và khả năng phục hồi sau crash.
- **Reconciliation:** phát hiện desired/actual drift sau thao tác thất bại hoặc callback đến muộn.

Ví dụ update:

~~~http
PATCH /v1/resources/team-commerce%2Fstaging%2Forders-db
Authorization: Bearer <workload-token>
If-Match: "resource-version-17"
Content-Type: application/merge-patch+json

{
  "spec": {"size": "standard"}
}
~~~

Đường dẫn và media type chỉ minh họa; production API cần chọn **cách định danh resource và patch semantics phù hợp**, tránh sự mơ hồ khi ID có dấu `/`. Nếu resource version đã đổi, backend có thể trả `412 Precondition Failed`, client đọc lại trạng thái và lập plan mới.

**Không tự retry PATCH với phiên bản cũ** như thể lỗi tạm thời: đó có thể là xung đột nghiệp vụ cần quyết định lại.

## 19. Pagination, filtering, ordering và kết quả có thể lặp lại

Automation thường phải tìm tất cả service/resource/operation phù hợp. API list thiếu pagination hoặc trả thứ tự ngẫu nhiên có thể khiến script bỏ sót hoặc nhân đôi đối tượng.

### Cần công bố

- Giới hạn page size và default.
- Cursor hoặc page token opaque.
- Thứ tự trả có tính ổn định phù hợp với phương thức phân trang.
- Bộ lọc hỗ trợ (service, environment, status, owner) và ý nghĩa từng trường.
- Quy tắc field selection nếu có; tránh trả metadata nhạy cảm.
- Cách xử lý dữ liệu thay đổi giữa các trang.
- Số lượng item trả, next cursor và khả năng hết cursor.
- Retention/tầm nhìn của API list và quyền hiện tại.

Ví dụ:

~~~http
GET /v1/operations?serviceRef=team-commerce%2Forders-api&state=RUNNING&limit=50
Authorization: Bearer <workload-token>
Accept: application/json
~~~

~~~json
{
  "items": [
    {
      "operationId": "op-2042",
      "state": "RUNNING",
      "updatedAt": "2026-12-01T08:05:00Z"
    }
  ],
  "nextCursor": "opaque-cursor-example"
}
~~~

Nếu danh sách thay đổi liên tục, cursor chỉ đảm bảo điều gì **theo contract đã công bố**; không tự hứa snapshot consistency nếu backend không hỗ trợ. Các tác vụ audit/đối soát có thể cần snapshot token hoặc watermark để tránh thiếu bản ghi.

### Không cho phép tự do truy vấn dữ liệu ngoài quyền

Pagination và filtering không thay authorization. API không được để một client suy ra service của team khác bằng cách thay filter `owner` hoặc tăng page size.

## 20. Webhook và event subscription cho quy trình bất đồng bộ

Polling là bước khởi đầu đơn giản; với nhiều pipeline hoặc công việc dài, webhook/event stream có thể giảm số request và giúp tự động hóa theo kết quả.

Event minh họa:

~~~json
{
  "eventId": "evt-2042-ready",
  "eventType": "platform.operation.completed",
  "operationId": "op-2042",
  "operationType": "managed-database.provision",
  "state": "SUCCEEDED",
  "resourceId": "team-commerce/staging/orders-db-pr-184",
  "resourceReadiness": "READY",
  "occurredAt": "2026-12-01T08:08:00Z",
  "version": 1
}
~~~

### Hợp đồng delivery nên nêu rõ

1. **At-least-once hay best-effort?** Consumer không tự tin sẽ nhận chính xác một lần.
2. **Thứ tự:** theo operation/resource hay không có bảo đảm ordering.
3. **Event ID và dedup:** consumer chống xử lý trùng.
4. **Replay hoặc cursor:** điều gì xảy ra khi consumer offline.
5. **Retry/delivery policy:** khi endpoint trả lỗi hoặc timeout.
6. **Bảo mật:** chữ ký/HMAC hoặc phương án xác thực được phê duyệt, rotation và kiểm tra replay.
7. **Phân quyền:** subscription thấy những service/operation nào.
8. **Schema version:** consumer xử lý trường mới và event type mới thế nào.
9. **Fallback:** đọc status API để đối chiếu khi event cũ, mất hoặc không đáng tin.

Một event `operation.completed` có thể là operation tạo PR, không phải resource READY. Consumer cần kiểm tra **operationType** và **readiness** theo contract trước khi chạy bước phụ thuộc.

## 21. API, CLI và SDK phải là các cách dùng cùng sản phẩm

Một CLI hữu ích thường là **API client chính thức**: dùng cùng endpoint, error code, auth flow, operation state và schema, thay vì chạy script đặc biệt bỏ qua guardrail.

Ví dụ lệnh (chỉ minh họa):

~~~bash
idp capabilities describe managed-relational-database
idp resources plan --file database-request.yaml --output json
idp resources request --file database-request.yaml --idempotency-key build-184-db
idp operations get op-2042 --output json
idp operations wait op-2042 --until ready --timeout 15m
~~~

CLI cần:

- `--help` rõ, có examples và mô tả đơn vị.
- Output con người đọc được **và** JSON ổn định cho script.
- Exit code có ý nghĩa được tài liệu hóa; log diagnostic không làm hỏng JSON.
- Non-interactive mode cho CI, không mở browser bắt buộc khi chạy máy.
- Phân biệt lệnh **submit thành công** với **operation đạt kết quả**.
- Hỗ trợ lấy lại operation ID sau timeout/retry.
- Không in secret/token/cấu hình nhạy cảm.
- Cung cấp version, compatibility matrix và cơ chế cập nhật.

SDK cho Go/TypeScript/Python hoặc ngôn ngữ khác có thể sinh từ OpenAPI, nhưng nên thêm wrappers cho **idempotent submit, pagination, polling, retry-safe errors và typed operation result**. Một SDK mã hóa timeout sai vẫn có thể làm hỏng automation dù OpenAPI đúng.

### Gắn CLI version với API compatibility

Không nhất thiết buộc một phiên bản CLI tương ứng chính xác một phiên bản backend. Nên có **ma trận tương thích** và kiểm thử các phiên bản client được hỗ trợ với backend hiện tại.

## 22. GitOps và API không nên là hai control plane cạnh tranh

GitOps mô tả trạng thái mong muốn trong Git; API có thể tiếp nhận yêu cầu trực tiếp. Nếu cả hai cùng sửa resource mà không có quy tắc ownership, hệ thống dễ rơi vào drift và vòng lặp ghi đè.

### Các mô hình nhất quán

| Mô hình | Vai trò API | Vai trò Git |
| --- | --- | --- |
| **API tạo PR** | Validate/plan yêu cầu và sinh change proposal | Nguồn được review, reconciler áp dụng |
| **Git là source of truth** | Discovery, plan, status và tạo PR; không tự ghi đè resource Git-managed | Desired state được quyết định qua commit/review |
| **API quản lý resource trực tiếp** | Control plane áp dụng và quản lý state | Có thể chứa code tiêu thụ resource, không quản lý desired spec |
| **Kết hợp có phân vùng ownership** | API quản một nhóm resource/field, Git quản nhóm khác theo contract | Tránh hai writer trên cùng thuộc tính |

### Hành trình API tạo change qua Git

1. Developer/CI gửi intent qua API.
2. API validate, policy-check và tạo plan.
3. API trả operation hoặc change request để tạo PR.
4. PR có diff, cost/impact, owner và required checks.
5. Sau approve/merge, GitOps reconciler áp dụng desired revision.
6. Runtime health/ready được quan sát và liên kết tới request/operation.
7. API status phân biệt `PR_CREATED`, `MERGED`, `RECONCILING` và `READY`.

**Không báo deployment thành công chỉ vì PR merge.** Giống như portal, GitOps cũng cần operation tracking và completion contract.

## 23. Versioning: tránh phá pipeline đang chạy

Automation khác với người dùng portal: nó có thể chạy ban đêm, dùng client version cũ hoặc nằm trong repository ít được cập nhật. Một thay đổi nhỏ về field hay enum có thể làm hàng trăm pipeline thất bại.

### Những kiểu thay đổi API

| Thay đổi | Mức rủi ro | Hướng xử lý |
| --- | --- | --- |
| Bổ sung response field tùy chọn | Thường ít rủi ro với client tolerant | Công bố, kiểm tra client không reject unknown fields |
| Bổ sung request field optional | Thường tương thích nếu default/behavior giữ nguyên | Kiểm thử giá trị mặc định và validation |
| Đổi ý nghĩa field hiện có | **Breaking về ngữ nghĩa** | Version mới hoặc migration rõ |
| Đổi kiểu/đơn vị field | Breaking | Không lặng lẽ đổi GiB sang GB |
| Bắt buộc field trước đây optional | Breaking | Chuyển tiếp với cảnh báo/adapter |
| Xóa hoặc đổi tên endpoint/field | Breaking | Deprecation, dual support/migration |
| Thêm enum response | Có thể breaking với client exhaustive switch | Compatibility policy và test |
| Đổi auth scope/policy | Có thể phá automation dù schema không đổi | Giai đoạn chuyển tiếp, thông báo và review |
| Đổi error code/status | Có thể phá retry logic | Giữ mã ổn định hoặc version hóa |
| Đổi ordering/pagination | Có thể phá script đối soát | Định nghĩa rõ contract và migration |
| Thêm webhook event type | Có thể ảnh hưởng consumer không tolerant | Version/event subscription filtering |

**Tương thích cấu trúc chưa đủ.** Đổi default retention từ 7 sang 1 ngày có thể phá kỳ vọng nghiệp vụ dù payload không đổi schema. Đánh giá **semantic compatibility** song song với OpenAPI diff.

### Một số chiến lược version

- **API major version trong path** như `/v1`, `/v2` cho thay đổi lớn.
- **Capability version riêng** khi cùng endpoint quản nhiều loại tài nguyên.
- **Event schema version** vì consumer có vòng đời độc lập.
- **Template/golden-path version** để giữ hành vi provision có thể dự đoán.
- **Media type/header versioning** nếu tổ chức có lý do và công cụ hỗ trợ.

Không phải mọi phiên bản đều cần tăng cùng lúc. Tài liệu cần chỉ rõ **version nào quyết định ngữ nghĩa request, schema, workflow output và lifecycle**.

## 24. Deprecation và migration như một phần của sản phẩm

Nếu một API cũ sẽ bị thay thế, đừng chỉ xóa endpoint rồi chờ ticket.

### Quy trình đề xuất

1. **Công bố chính sách hỗ trợ:** thời hạn dự kiến, loại breaking changes, nơi thông báo.
2. **Gắn cảnh báo:** docs, CLI, SDK, response metadata hoặc header thích hợp.
3. **Có migration guide:** field mapping, ví dụ trước/sau, điểm thay đổi ngữ nghĩa.
4. **Cho chạy song song khi khả thi:** `v1`/`v2` trong cửa sổ chuyển tiếp.
5. **Đo usage phiên bản:** client/app nào còn gọi contract cũ, có phân quyền phù hợp.
6. **Thử nghiệm trên consumer thật:** canary/contract tests và sandbox.
7. **Có rollout/rollback plan:** nếu phát hiện lỗi nghiêm trọng.
8. **Chốt ngày ngừng hỗ trợ theo thỏa thuận nội bộ:** không phỏng đoán mọi consumer đã chuyển.
9. **Lưu lịch sử operation và đường dẫn cũ** nếu resource/operation dài hơn vòng đời API version.

### Ví dụ thay đổi không an toàn

`v1` dùng `size: "standard"` với bộ tài nguyên và chi phí nhất định. `v2` muốn thay profile chuẩn. Giữ nguyên chuỗi `standard` nhưng đổi hành vi không thông báo có thể khiến pipeline tạo resource lớn hơn dự kiến. Nên version hóa **semantics của profile** hoặc công bố migration có preview tác động, thay vì nghĩ schema không đổi là an toàn.

## 25. Contract tests và consumer-driven tests

Một file OpenAPI và vài unit tests chưa đủ chứng minh API ổn định. Cần kiểm thử cả **hợp đồng bên ngoài** và **quy tắc miền**.

### Các lớp kiểm thử

| Loại test | Mục tiêu |
| --- | --- |
| Schema validation | Request/response đúng định dạng và các ràng buộc cơ bản |
| API contract test | Status codes, headers, field types, error shapes, links |
| Consumer contract test | CLI, SDK, CI, GitOps adapter vẫn hiểu response |
| Authorization/policy test | User/CI bị hạn chế đúng trên service/environment |
| Idempotency test | Cùng key+payload không tạo trùng, kể cả gửi đồng thời |
| Concurrency test | ETag/If-Match hoặc version tránh lost update |
| Workflow/operation test | Trạng thái hợp lệ, history, retry và completion criteria |
| Failure injection | Provider timeout, queue crash, network disconnect, partial effects |
| Compatibility diff | Breaking schema/semantic changes bị phát hiện trước release |
| Load/rate-limit test | Pagination, polling, throughput, 429/backoff |
| Security test | IDOR, token scope, secret leakage, webhook replay, injection |
| Docs/example test | Lệnh và ví dụ đã công bố tương thích môi trường test |

### Given–When–Then cho idempotency

**Given** client gửi một request tạo database với key `ci-run-184-db` và backend đã ghi nhận `op-2042`, **when** cùng client gửi lại đúng payload/key trong phạm vi hiệu lực, **then** API trả lại operation cũ và không tạo resource thứ hai.

**Given** key đã dùng với storage 10 GiB, **when** client dùng lại key đó với storage 50 GiB, **then** API từ chối hoặc báo conflict theo hợp đồng, không tự biến một request cũ thành request mới.

### Given–When–Then cho auth và policy

**Given** workload identity chỉ có quyền tạo preview resource trong staging, **when** nó gửi yêu cầu production qua API, **then** backend từ chối hoặc chuyển đúng luồng review được phép, bất kể portal có khóa nút hay không.

### Given–When–Then cho async

**Given** `POST` trả `202`, **when** CI đọc `GET /operations/{id}`, **then** operation trả trạng thái và lịch sử có thể theo dõi; chỉ khi điều kiện READY đạt mới khởi động tác vụ phụ thuộc.

## 26. Test môi trường mô phỏng không nên bỏ qua hành vi khó

Một mock API luôn trả `202` rồi `SUCCEEDED` sau một lần poll rất thuận tiện nhưng giấu những lỗi hay gặp nhất.

### Các tình huống nên có trong test harness

- API trả `429` kèm thời gian gợi ý retry.
- Response submit bị mất sau khi backend đã ghi nhận.
- `GET operation` tạm `503` nhưng workflow vẫn chạy.
- Step retry nội bộ nhiều lần rồi thành công.
- Workflow thất bại một phần, resource đã tồn tại.
- Approval chờ và review bị từ chối.
- Plan hết hạn hoặc policy/quota thay đổi trước submit.
- Hai client cùng update resource version cũ.
- Event webhook đến trùng hoặc sai thứ tự.
- Schema response có field mới/enum mới.
- Resource READY rồi DEGRADED về sau.
- Git PR merge nhưng runtime chưa healthy.
- Cleanup TTL bị lỗi và còn resource tính phí.

**Mock là công cụ hợp đồng, không thay thử nghiệm tích hợp thật với provider** trong giới hạn có thể. Test nên phân biệt môi trường giả lập và kết quả vận hành thực.

## 27. Quan sát API như một sản phẩm: SLI, SLO và telemetry

Một API dành cho automation có chất lượng kém nếu thường xuyên timeout, không phân biệt lỗi hoặc trạng thái bị trễ. Độ tin cậy phải được đo theo **trải nghiệm sử dụng**.

| Nhóm chỉ số | Ví dụ SLI | Ý nghĩa |
| --- | --- | --- |
| **Availability** | Tỷ lệ request hợp lệ nhận response đúng contract | Client có gọi được API không? |
| **Latency** | Phân vị thời gian của discovery, plan, submit, status | Client có thể thao tác trong thời gian chấp nhận? |
| **Error classification** | 4xx do input, 429, 5xx theo endpoint | Lỗi của caller hay platform? |
| **Idempotency correctness** | Số duplicate resource sau retried submit | API có an toàn khi retry? |
| **Operation completion** | Tỷ lệ đạt completion contract theo capability | Kết quả tự phục vụ có đáng tin? |
| **Time to usable resource** | Từ request tới READY, tách queue/approval/provision | Developer chờ bao lâu mới dùng được? |
| **Status freshness** | Lag giữa event source và snapshot/webhook | Automation có thấy trạng thái kịp? |
| **Webhook delivery** | Tỷ lệ giao thành công, retry, DLQ | Event consumer có đáng tin? |
| **Compatibility** | Số contract break hoặc consumer failure do thay API | API có ổn định qua release? |
| **Adoption** | Số workflow/kênh dùng contract công bố | API có phục vụ tự động hóa thật? |
| **Support burden** | Ticket trên 1000 operations, theo error code | Đường tự phục hồi có tốt? |

### Đừng tính mọi 4xx là lỗi availability

Nếu backend từ chối `403` đúng policy hoặc `422` đúng validation, đó có thể là **hành vi đúng của API**, không phải availability failure. SLI nên định nghĩa **valid requests** và phân loại lỗi cụ thể, không chỉ đếm status code.

### Trace và correlation

Có thể gắn request ID, operation ID, target service, capability type và trace context xuyên API gateway, workflow và adapter, với quy tắc privacy. Không đưa token hoặc payload chứa dữ liệu nhạy cảm vào logs/metrics. Một workflow kéo dài có thể dùng nhiều trace được liên kết bởi operation ID; không giả định toàn bộ workflow là một HTTP trace duy nhất.

## 28. Vận hành API: sở hữu contract, migration và sự cố

Một API ổn định cần owner và quy trình vận hành như bất kỳ sản phẩm nào.

| Vai trò | Trách nhiệm |
| --- | --- |
| **IDP product owner** | Nhu cầu developer, trải nghiệm và kết quả end-to-end |
| **API owner** | Contract, versioning, review và tương thích |
| **Capability owner** | Domain schema, defaults, outputs, readiness |
| **Workflow/platform owner** | Operation store, retry, idempotency, reconciliation |
| **Security/IAM owner** | Identity, RBAC/ABAC, token, audit, threat model |
| **FinOps/policy owner** | Quota/budget/chi phí và approval guardrails |
| **Observability/on-call** | API SLO, incident, logs/trace và runbook |
| **Developer enablement** | SDK/CLI, examples, sandbox, migration guide |

### Cần có runbook cho sự cố API

Một số sự cố cần quy trình rõ:

- **Submit API down:** client retry an toàn thế nào, operation đã nhận có còn chạy không?
- **Status API stale:** client phân biệt "không xác minh được" với FAILED ra sao?
- **Queue backlog:** độ trễ/giới hạn, cách quan sát và xử lý ưu tiên.
- **Provider outage:** timeout/partial provisioning, circuit breaker/reconciliation.
- **Webhook delivery failure:** retry/đối soát event và status API.
- **Breaking release:** phát hiện consumer bị ảnh hưởng, rollback hoặc tạm dual-version.
- **Auth token incident:** revoke, rotate, audit và không làm lộ log.

Nếu không có status endpoint và durable operation IDs, nhóm platform sẽ khó hỗ trợ automation khi client gặp timeout.

## 29. Mẫu triển khai đầu cuối: API plan → submit → wait

Một SDK hoặc pipeline có thể dùng thuật toán sau. Đây là **pseudocode độc lập ngôn ngữ**, không phải API client có thể chạy trực tiếp:

~~~text
function provisionDatabase(intent, stableIntentKey, deadline):
    actor = obtainWorkloadIdentity()
    plan = api.plan(intent, actor)

    if plan.hasBlockingErrors:
        raise ActionableValidationError(plan.errors)

    if plan.requiresApproval:
        return PendingReview(plan.reviewLink)

    operation = api.submit(
        intent = intent,
        planId = plan.id,
        idempotencyKey = stableIntentKey,
        actor = actor
    )

    while now() < deadline:
        status = api.getOperation(operation.id)

        if status.state == "REJECTED":
            raise RequestRejected(status.error)

        if status.state == "FAILED":
            raise OperationFailed(
                operationId = operation.id,
                resourceRefs = status.resourceRefs,
                remediation = status.nextActions
            )

        if status.state == "SUCCEEDED":
            resource = api.getResource(status.resourceId)
            if resource.readinessState == "READY":
                return resource
            raise CompletionContractMismatch(operation.id)

        if status.state == "WAITING_APPROVAL":
            return PendingReview(status.reviewLink)

        sleep(withBackoffAndJitter(status.pollingHint))

    return StillRunning(
        operationId = operation.id,
        lastKnownState = status.state
    )
~~~

### Những điều cần cải tiến khi thành production code

- Nếu **submit response mất**, client retry với **cùng key**, không tạo key mới.
- Nếu status API tạm lỗi, bắt lỗi transport và retry giới hạn, không coi `FAILED`.
- Nếu plan không có cost/impact đủ tin cậy, làm theo policy; không mặc định cho phép.
- Nếu operation type khác (ví dụ tạo PR), `SUCCEEDED` không đồng nghĩa resource READY.
- Nếu step có partial effects, không tự động gửi request create mới.
- Nếu deadline đến, trả operation ID; không tự hủy workflow.
- Nếu token hết hạn, refresh theo workload identity flow được công bố.
- Nếu CI artifact chứa operation ID, không kèm credential/secret.
- Nếu readinessState có thể `UNKNOWN`/`DEGRADED`, quyết định theo capability contract.

Pseudocode trên minh họa nguyên lý; không thay một SDK có retry, auth, pagination, timeout và policy handling được kiểm thử.

## 30. Ví dụ tiêu chí hoàn tất cho nhiều loại capability

Automation muốn biết **đầu ra thực sự sử dụng được** chứ không chỉ endpoint trả thành công.

| Capability | Operation có thể coi hoàn tất khi | Automation nên đợi gì |
| --- | --- | --- |
| **Tạo service template** | Repository/pipeline/catalog entry đáp ứng scope operation | Với deploy tiếp theo, đợi deployment riêng |
| **Database cho service** | Provider resource + binding + checks bắt buộc đạt | Database capability READY |
| **Queue/topic** | Resource tồn tại, ACL/binding cần thiết áp dụng | Producer/consumer được phép truy cập |
| **Preview environment** | Commit đã deploy, endpoint/health đạt, TTL ghi nhận | URL dùng được theo completion contract |
| **Production release** | Reconcile, rollout và health/smoke checks đã xác nhận | Applied revision và release READY |
| **IAM access request** | Approval và policy được áp dụng, scope đúng | Effective grant theo kiểm tra được phép |
| **Decommission** | Cleanup/retention contract đã đạt | Resource thực sự thu hồi, không chỉ request accepted |

Nếu hệ thống chỉ kiểm tra được một phần, phải công bố rõ **mức chứng thực của READY**. Không hứa mọi kiểm thử nghiệp vụ đều xanh chỉ vì readiness probe đạt.

## 31. Anti-pattern làm API không đáng tin cho automation

| Anti-pattern | Hậu quả | Cách thay |
| --- | --- | --- |
| **CLI gọi endpoint nội bộ của portal** | UI thay đổi làm CI hỏng | API sản phẩm có version và contract |
| **Tất cả resource dùng payload JSON tùy ý** | Không validate/phiên bản hóa được | Capability schemas và domain invariants |
| **200 = thành công mọi trường hợp** | Client không phân biệt lỗi/trạng thái | HTTP semantics + structured errors |
| **202 bị coi là READY** | CI chạy tiếp trước khi resource sẵn sàng | Operation status + completion contract |
| **POST không idempotent** | Retry sinh tài nguyên trùng | Idempotency key + atomic dedup |
| **Client tự retry bất kỳ lỗi nào** | Nhân side effects, che lỗi input | Retryability theo status/domain code |
| **Token cá nhân lưu trong CI secret** | Quyền vượt phạm vi, rotation khó | Workload identity ngắn hạn |
| **Portal có policy, API không có** | Automation bypass guardrail | Authorization/policy tại backend |
| **Không có optimistic concurrency** | Lost updates/drift | Version/ETag và conflict response |
| **Breaking change không có migration** | Script đổ hàng loạt | Compatibility policy, dual versions, guide |
| **Webhook chỉ gửi một lần, không retry** | Consumer bỏ lỡ sự kiện | Delivery contract + status fallback |
| **List endpoint không phân trang** | Timeout và không scale | Cursor pagination/filtering |
| **Operation status chỉ ở memory worker** | Restart làm mất dấu tiến trình | Durable state và reconciliation |
| **Giấu thông số cost/policy trong UI** | API consumer không biết rủi ro | Plan/preview contract chung |
| **SDK luôn parse message text** | Hỏng khi bản địa hóa thông báo | Typed error code và fields |
| **Không lưu actor/operation correlation** | Không điều tra, khó audit | Tracing/audit theo định danh chuẩn |

API-first không loại bỏ nhu cầu UX. Ngược lại, **API tốt thường làm portal và CLI đơn giản, nhất quán và dễ phục hồi hơn** vì không phải tự suy luận logic.

## 32. Ma trận nghiệm thu trước khi công bố API

| Nhóm kiểm thử | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Discovery | Client truy vấn capability/version/schema | Có hợp đồng đủ tạo request và kiểm tra giá trị |
| Validation | Field sai kiểu, unknown field, cross-field conflict | Lỗi path/code rõ; không tạo resource |
| Authentication | Token thiếu, sai audience, hết hạn | Không vượt quyền; error không lộ secret |
| Authorization | CI staging gọi production | Bị từ chối hoặc đúng approval path |
| Plan | Resource có tác động phá hủy | Hiển thị CREATE/REPLACE/DELETE và guardrail |
| Plan freshness | Quota/policy đổi giữa plan và submit | Revalidate, báo plan stale hoặc lỗi rõ |
| Async | POST trả `202` | Có operation ID và status endpoint |
| Readiness | Provider created nhưng binding thiếu | Không báo capability READY |
| Idempotency | Retry cùng key/payload | Không tạo trùng, trả operation trước |
| Idempotency conflict | Cùng key khác payload | Trả conflict có cấu trúc |
| Concurrency | Hai client update cùng version | Một cập nhật không ghi đè âm thầm |
| Rate limiting | Client bị 429 | Có thông tin backoff phù hợp |
| Pagination | Danh sách lớn, dữ liệu đổi khi phân trang | Client hiểu order/cursor semantics |
| Webhook | Event trùng/sai thứ tự | Consumer dedup, đọc snapshot khi cần |
| Partial failure | Database có nhưng binding lỗi | Operation FAILED/PARTIAL và resource refs |
| Client disconnect | Submit response thất lạc | Truy xuất request an toàn qua key hoặc lookup |
| GitOps | PR merged, rollout unhealthy | Status phân biệt merge và READY |
| Compatibility | Response thêm field/enum theo policy | Clients được hỗ trợ vẫn vận hành |
| Audit | Request từ CI/service account | Actor, target, policy, operation traceable |
| Security | User sửa resourceRef để đọc team khác | 403/404 theo policy, không lộ dữ liệu |
| SDK/CLI | Chạy không tương tác, JSON output | Không cần thao tác portal, logs không phá JSON |
| Docs | Copy example từ tài liệu | Có thể chạy trong sandbox/test contract tương ứng |

### Given–When–Then cho tính độc lập UI

**Given** một pipeline có workload identity được phép tạo database staging, **when** portal không khả dụng nhưng Platform API và workflow vẫn hoạt động, **then** pipeline vẫn có thể plan, submit, theo dõi operation và nhận resource theo contract mà không cần đăng nhập trình duyệt.

**Given** một request đã được ghi nhận, **when** client khởi động lại, **then** dùng operation ID hoặc idempotency key có thể tìm lại trạng thái, lịch sử và kết quả theo quyền.

**Given** response `202 Accepted`, **when** client muốn chạy migration, **then** phải đợi completion contract xác nhận database capability READY, không chỉ đợi HTTP response.

**Given** API nâng version, **when** CLI/SDK phiên bản còn được hỗ trợ chạy contract tests, **then** sự thay đổi tương thích vẫn hoạt động; thay đổi breaking bị phát hiện trước triển khai.

**Given** actor không có quyền production, **when** request đi qua portal, CLI, API hoặc Git adapter, **then** backend áp dụng cùng policy và không có đường bypass.

## 33. Bài tập tình huống: bỏ phụ thuộc automation vào thao tác portal

**Bối cảnh:** đội `team-commerce` đang tạo preview environment thủ công bằng portal cho mỗi PR. Pipeline mới muốn tự động tạo và thu hồi môi trường, nhưng portal đang gọi các endpoint mang tên theo UI step: `/ui/preview/start-wizard`, `/ui/preview/next` và `/ui/preview/finish`.

Hiện tại:

- Auth bằng session cookie của người dùng.
- Những tham số như cluster và namespace do frontend tự tính.
- Không có API discovery/schema.
- Submit timeout khiến CI bấm gọi lại và tạo trùng.
- Portal báo "Success" ngay khi job được enqueue.
- Không có endpoint tra operation sau khi pipeline restart.
- Không có thông báo deprecated khi UI thay đổi.

### 33.1. Thiết kế lại hợp đồng

Một request theo intent:

~~~yaml
apiVersion: idp.example.internal/v1
kind: PreviewEnvironmentRequest
metadata:
  name: orders-pr-184
spec:
  serviceRef: team-commerce/orders-api
  sourceRef:
    pullRequest: 184
    commit: abc123
  profile: standard
  ttlHours: 24
  visibility: team-only
  testData: synthetic
~~~

Backend chọn cluster/namespace, GitOps template, network policy và cleanup rule theo golden path. Các trường thuộc intent có contract/version; không tiếp tục sử dụng đường UI wizard làm API public.

### 33.2. Thiết kế pipeline

1. CI lấy token theo workload identity gắn repository/branch/team.
2. Discovery xác nhận preview capability và TTL profile.
3. Plan trả cost/impact/quota và policy decision.
4. CI gửi request với key ổn định cho `PR 184 + commit abc123` theo mục tiêu resource.
5. Server trả operation ID, không tuyên bố môi trường READY.
6. CI theo dõi state, có backoff và giới hạn chờ.
7. Khi READY, CI đăng URL preview vào PR theo quyền.
8. Khi PR đóng hoặc TTL hết, hệ thống gửi yêu cầu cleanup có tracking riêng.
9. Nếu cleanup FAILED, resource còn tồn tại được báo rõ vì có thể tiếp tục phát sinh phí.

### 33.3. Thiết kế tương thích

- Version API và capability rõ; portal được chuyển sang gọi API mới.
- Có migration guide từ wizard endpoints cũ.
- Contract tests với portal, CLI và CI consumer.
- Feature flag/dual-run hoặc shadow validation nếu phù hợp để so sánh output.
- Cảnh báo và thời điểm ngừng hỗ trợ endpoint cũ.
- Operation/PR links không mất sau chuyển đổi.

### 33.4. Câu hỏi tự đánh giá

1. Vì sao chỉ tạo một wrapper HTTP cho lệnh `kubectl apply` chưa đủ API sản phẩm?
2. Idempotency key nên thể hiện **PR**, **commit** hay **một môi trường sống lâu theo PR**? Hệ quả của mỗi lựa chọn?
3. Khi CI timeout sau submit, cơ chế nào giúp tránh tạo preview thứ hai?
4. Nếu PR đã merge nhưng rollout chưa healthy, API status phải thể hiện gì?
5. Làm thế nào đảm bảo CLI và portal cùng chính sách TTL/quota?
6. Nếu `v2` đổi đơn vị TTL từ giờ sang giây, việc này có breaking không?
7. CI lấy danh sách 10.000 preview operations thế nào mà không bị giới hạn bởi một response quá lớn?
8. Nếu webhook giao event READY hai lần, consumer cần làm gì?
9. Khi cleanup preview thất bại, resource, cost và operation history cần biểu diễn ra sao?
10. Những chỉ số nào chứng minh automation mới đáng tin hơn thao tác portal cũ?

## 34. Lộ trình triển khai API ổn định trong IDP

Một đội platform không nhất thiết phải xây mọi capability cùng lúc. Có thể triển khai theo các giai đoạn:

### Giai đoạn 1 — Chọn một hành trình có giá trị

Chọn capability thường dùng, ví dụ preview environment hoặc database staging. Xác định user intent, các profile, quyền, kết quả READY và vòng đời.

### Giai đoạn 2 — Contract và identity

Định nghĩa schema, OpenAPI, error codes, authentication cho người và workload, policy/quota, request/operation/resource IDs. Tách domain logic khỏi portal.

### Giai đoạn 3 — Async và độ bền

Xây durable operation store, status endpoint, lịch sử, idempotency, retry/reconciliation và readiness checks. Kiểm thử mất mạng, worker crash, partial effects.

### Giai đoạn 4 — Tooling và integrations

Cho portal dùng API chính thức. Bổ sung CLI, SDK/examples, webhook hoặc event khi có nhu cầu, GitOps PR flow và docs theo version. Không bắt mọi client triển khai lại retry và status semantics.

### Giai đoạn 5 — Compatibility và vận hành

Đặt version/deprecation policy, contract tests, consumer compatibility matrix, SLO/telemetry, audit, runbook và owner. Dùng phản hồi developer để loại bỏ endpoint khó hiểu và hành trình không đạt kết quả.

### Giai đoạn 6 — Mở rộng có kiểm soát

Mở thêm capability từ service catalog, template provisioning, IAM access, deployments và decommissioning. Giữ cùng những bảo đảm cốt lõi: **identity, validation, policy, plan, operation, idempotency, status, compatibility**.

Một API ít endpoint nhưng có hợp đồng ổn định, vận hành được thường có giá trị hơn một danh sách endpoint lớn thiếu ownership và tương thích.

## 35. Checklist thiết kế API cho tự động hóa

- [ ] Tác vụ nghiệp vụ có contract độc lập portal; CLI/CI/Git không phải giả lập click.
- [ ] Có capability IDs, versions, schemas, profiles và discovery phù hợp.
- [ ] API request hỏi intent/constraints, không phơi mọi biến hạ tầng không cần thiết.
- [ ] Schema có units, defaults, required/optional fields, unknown-field policy và ví dụ.
- [ ] OpenAPI/docs được kiểm thử khớp implementation; có SDK/CLI examples.
- [ ] Auth hỗ trợ workload identity không tương tác, token ngắn hạn và scope tối thiểu.
- [ ] Policy/authorization/quota/approval áp dụng tại backend cho mọi kênh.
- [ ] Plan/preview có tác động, chi phí dự kiến, dữ liệu không chắc chắn và freshness.
- [ ] Submit bất đồng bộ có `202`, operation ID, status URL và đúng ngữ nghĩa.
- [ ] Operation state, resource readiness và deployment health được phân biệt.
- [ ] Operation store bền vững qua refresh/restart, có audit, errors và resource refs.
- [ ] Idempotency key xử lý submit retry và concurrent duplicate; quy tắc TTL/scope rõ.
- [ ] Retries/backoff/rate limit có hợp đồng; timeout client không tự hủy workflow.
- [ ] Update có version/ETag hoặc concurrency strategy, không silently overwrite.
- [ ] List APIs có filter, ordering, pagination, giới hạn và quyền truy cập rõ.
- [ ] Webhook/event có ID, schema version, auth, retry/dedup và status fallback.
- [ ] GitOps và API có ownership rõ, tránh hai control plane ghi đè một resource.
- [ ] Error responses có domain code, field path, remediation và request/correlation IDs.
- [ ] Không có secret/credential hoặc metadata ngoài quyền trong API/log/event.
- [ ] Có compatibility policy cho field, enum, status, units, defaults và error codes.
- [ ] Breaking changes có deprecation, migration guide và consumer tests.
- [ ] Có contract, integration, idempotency, security, concurrency, failure-injection tests.
- [ ] API có SLI/SLO, observability, runbook, owner và hỗ trợ theo ngữ cảnh.
- [ ] Có môi trường thử nghiệm hoặc test harness để consumer tích hợp an toàn.
- [ ] Thời gian tới resource READY được đo, không chỉ số request `202`.
- [ ] Developer có thể tiếp tục công việc qua API/CLI/Git khi portal không khả dụng.

## 36. Kết luận

Một **Internal Developer Platform** chỉ thực sự hỗ trợ tự động hóa khi **API là sản phẩm có hợp đồng ổn định**, chứ không phải giao thức tình cờ giữa frontend và backend. Hợp đồng ấy phải mô tả capability và ý định, giữ policy và quyền nhất quán, trả operation có thể theo dõi, cho phép retry an toàn và cam kết tương thích để pipeline không bất ngờ hỏng khi giao diện hoặc implementation thay đổi.

Khi portal, CLI, CI, SDK và GitOps cùng tiêu thụ **một nền tảng năng lực, trạng thái và guardrail**, developer có thể chọn cách làm việc phù hợp mà không phải hiểu mọi chi tiết hạ tầng. Nền tảng cũng dễ vận hành, kiểm toán và đo chất lượng hơn — từ khả năng nhận request, độ tin cậy operation đến **thời gian mang lại tài nguyên thực sự sử dụng được**. Đó là nền tảng của self-service API được thiết kế và quản trị **như một sản phẩm nội bộ**.
