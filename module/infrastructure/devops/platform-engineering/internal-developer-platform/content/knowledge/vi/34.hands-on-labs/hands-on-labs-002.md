# Thiết kế hợp đồng tự phục vụ với đầu vào, quyền và tiêu chí sẵn sàng

## 1. Bài lab: biến một nút “Tạo tài nguyên” thành hợp đồng có thể kiểm chứng

Một developer cần database PostgreSQL cho service mới. Họ mở portal, chọn “Create database”, nhập tên và bấm Submit. Nhưng request này còn thiếu nhiều thông tin quan trọng: database thuộc service/team nào, môi trường nào, dữ liệu có nhạy cảm không, kích thước nào phù hợp, có cần backup không, workload identity nào được kết nối, chi phí do ai chịu và khi nào tài nguyên hết hạn?

Nếu portal tự suy đoán hoặc cấp quyền rộng, developer có thể vô tình tạo database ở sai môi trường, vượt quota, mở network không cần thiết hoặc nhận credential có quyền quá lớn. Nếu platform hỏi mọi chi tiết nhưng không giải thích, self-service trở thành một biểu mẫu dài và khó dùng. Hợp đồng self-service phải xác định rõ dữ liệu đầu vào, quyền của người gọi, policy cần áp dụng, kết quả trả về và tiêu chí để xác nhận operation đã hoàn thành.

Trong bài lab này, bạn sẽ thiết kế một hợp đồng cho yêu cầu cấp database phục vụ service mẫu `order-status-api`. Bạn sẽ mô hình hóa request, định nghĩa validation và authorization, mô tả trạng thái bất đồng bộ, tạo error contract và viết readiness criteria. Sau đó kiểm tra hợp đồng qua các trường hợp hợp lệ, thiếu field, vượt quyền, vượt quota, retry trùng và provisioning thất bại.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP là sản phẩm nội bộ giúp developer tự tạo service, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Hợp đồng self-service là ranh giới giữa nhu cầu developer và capability có quyền thực thi của platform. Nó cần đủ dễ dùng để developer tự phục vụ, đủ rõ để policy engine kiểm tra và đủ chặt để platform vận hành có thể dự đoán.

**Mục tiêu:** thiết kế một hợp đồng có thể trả lời bốn câu hỏi: developer yêu cầu điều gì, identity nào được phép yêu cầu, platform sẽ thực hiện theo policy nào và bằng chứng nào chứng minh kết quả đã sẵn sàng.

## 2. Kết quả học tập

Sau lab, bạn có thể:

1. Phân biệt user input, server-derived context, policy-controlled value và secret.
2. Thiết kế schema có kiểu dữ liệu, required/optional fields, constraints và defaults rõ ràng.
3. Chuẩn hóa naming, ownership, environment, resource profile và lifecycle.
4. Tách authentication khỏi authorization và xác định permission theo action/resource/environment.
5. Áp quota, policy và approval vào đúng bước của request lifecycle.
6. Thiết kế operation API cho tác vụ bất đồng bộ, có idempotency và retry semantics.
7. Chuẩn hóa response, error codes và correlation/operation IDs.
8. Xác định readiness criteria bằng trạng thái quan sát được thay vì chỉ dựa vào việc provider trả success.
9. Duy trì cùng semantics qua portal, API, CLI và GitOps.
10. Viết positive/negative acceptance tests cho contract.
11. Ghi audit, ownership và evidence để hỗ trợ vận hành.
12. Đánh giá usability và giảm số lần developer phải hỏi platform team.

## 3. Phạm vi và quy ước

Lab thiết kế hợp đồng cho một capability cụ thể: **yêu cầu cấp database managed PostgreSQL trong sandbox** cho service `order-status-api`. Cùng phương pháp có thể áp dụng cho queue, cache, bucket, namespace, secret binding hoặc service scaffold.

Các endpoint, field và lệnh trong bài là ví dụ vendor-neutral. Chúng minh họa semantics của hợp đồng; hãy ánh xạ sang portal/API/CLI thực tế của môi trường. Không giả định một IDP cụ thể hỗ trợ đúng tên field hoặc route bên dưới.

### Phạm vi được phép

- Môi trường `development` và `staging` trong sandbox.
- Database nhỏ với quota do lab công bố.
- Workload identity binding.
- Network profile nội bộ.
- Backup profile mặc định của lab nếu được hỗ trợ.
- Operation status và audit record.

### Ngoài phạm vi

- Tạo database production hoặc truy cập production data.
- Cấp cloud administrator role hoặc database superuser cho developer.
- Nhập secret value trực tiếp trong request.
- Public exposure nếu không có use case và approval.
- Thay đổi global policy, quota hoặc trust root.
- Xóa shared resource hoặc resource không thuộc lab.

### Placeholder

| Placeholder | Ý nghĩa |
| --- | --- |
| `<IDP_PORTAL>` | Portal của môi trường thực hành |
| `<IDP_API>` | Base URL của self-service API |
| `<TEAM>` | Team được cấp trong lab |
| `<SERVICE>` | `order-status-api` |
| `<ENVIRONMENT>` | `development` hoặc `staging` |
| `<NAMESPACE>` | Namespace/project sandbox |
| `<LAB_ID>` | Mã phiên lab |
| `<OPERATION_ID>` | ID tác vụ bất đồng bộ |
| `<IDEMPOTENCY_KEY>` | Khóa chống tạo trùng request |
| `<WORKLOAD_IDENTITY>` | Principal của service runtime |

Không đưa access token, password, private key hoặc secret value vào ví dụ, ticket hay lab journal.

## 4. Kiến thức và môi trường cần có

### Kiến thức nền

- JSON/YAML và schema validation cơ bản.
- HTTP methods, status codes và REST API.
- Authentication, RBAC và service identity ở mức khái niệm.
- Resource quota, provisioning và asynchronous jobs.
- Biết đọc operation logs và policy decision.

### Thành phần môi trường

| Thành phần | Vai trò trong lab | Quyền tối thiểu |
| --- | --- | --- |
| IDP portal | Khám phá capability và nhập request | Tạo request sandbox |
| Self-service API | Nhận/validate request | Gọi endpoint được phép |
| Identity provider | Xác thực user/workload | Role lab |
| Policy engine | Evaluate authorization, quota, guardrails | Evaluate-only |
| Provisioning broker | Tạo database qua provider identity | Scope sandbox |
| Resource provider | Cấp database | Project/namespace lab |
| Secret manager | Lưu và cấp secret reference | Không đọc secret value |
| Operation store | Theo dõi trạng thái job | Đọc operation của team |
| Audit service | Ghi actor, decision và resource | Đọc record lab |

Nếu môi trường chỉ có portal mô phỏng, bạn vẫn có thể hoàn thành phần thiết kế schema, decision table và test cases trên giấy hoặc file lab. Ghi rõ capability nào chưa được thực thi thật.

### Kiểm tra trước khi bắt đầu

1. Đăng nhập bằng identity được cấp.
2. Xác nhận team, namespace và environment là sandbox.
3. Đọc quota database/CPU/storage của lab.
4. Xác nhận bạn có quyền tạo request và đọc operation status.
5. Xác định owner của policy và provisioning capability.
6. Xác nhận lab có cleanup/expiry process.

**Checkpoint:** bạn biết actor, resource scope, quota, support owner và nơi xem operation. Nếu không rõ environment hoặc quyền, dừng trước khi submit request.

## 5. Kiến trúc của một self-service contract

Hợp đồng không chỉ là JSON schema. Nó bao gồm request model, identity/authorization, policy, operation lifecycle, response/error semantics và readiness criteria.

~~~mermaid
flowchart TD
    Actor["Developer / automation"] --> AuthN["Authenticate identity"]
    AuthN --> Context["Resolve team, roles, service ownership"]
    Context --> Schema["Validate request schema"]
    Schema --> AuthZ["Authorize action and resource scope"]
    AuthZ --> Policy["Evaluate quota and guardrails"]
    Policy --> Decision{"Decision"}
    Decision -->|Deny| Error["Structured error response"]
    Decision -->|Review| Approval["Approval workflow"]
    Decision -->|Allow| Operation["Create operation"]
    Approval -->|Approved| Operation
    Approval -->|Rejected| Error
    Operation --> Broker["Provisioning broker"]
    Broker --> Provider["Resource provider"]
    Provider --> Verify["Verify observed readiness"]
    Verify --> Ready["Ready response + resource reference"]
    Verify --> Failed["Failed / remediation state"]
    Ready --> Audit["Audit and catalog update"]
    Failed --> Audit
~~~

### Sáu phần của hợp đồng

1. **Input contract:** field nào được gửi, kiểu/format, required/optional, constraint và default.
2. **Identity contract:** ai đang gọi, team/service nào đại diện, role nào được dùng.
3. **Authorization contract:** action/resource/environment nào được phép.
4. **Policy contract:** quota, network, data classification, approval và guardrails.
5. **Operation contract:** operation ID, trạng thái, retry, idempotency, cancellation.
6. **Outcome contract:** resource reference, readiness evidence, error reason và audit correlation.

## 6. Bài toán mẫu và actor

Một team muốn database cho `order-status-api`. Dữ liệu chỉ là trạng thái đơn hàng giả lập. Team có thể yêu cầu một profile nhỏ ở development hoặc staging. IDP sẽ tạo database, cấu hình network nội bộ và bind workload identity để service kết nối.

### Actor

| Actor | Mục tiêu | Quyền dự kiến |
| --- | --- | --- |
| Developer | Tạo resource cho service của team | Request resource trong quota |
| Service owner | Chịu trách nhiệm service và nhu cầu | Xác nhận ownership/criticality |
| Platform API | Validate và điều phối request | Tạo operation |
| Policy engine | Đánh giá điều kiện | Allow/review/deny |
| Provisioning broker | Gọi provider | Quyền tạo resource giới hạn |
| Resource provider | Tạo database | Scope sandbox/project |
| Workload identity | Kết nối database runtime | Quyền DB cần thiết |
| Approver | Xem xét request đặc biệt | Approve trong delegated authority |
| Operator | Hỗ trợ lỗi vận hành | Read/operate theo role |

### Resource identity

Một resource cần có định danh ổn định và metadata:

- Resource ID do provider/platform cấp.
- Service/team/environment owner.
- Resource type/profile.
- Region/zone hoặc placement nếu có.
- CreatedAt/expiry.
- Operation ID tạo resource.
- Policy evaluation/approval reference.
- Connection/secret reference, không phải secret value.

## 7. Bước 0 — Viết user story và xác định outcome

Viết user story:

> Là developer thuộc team `<TEAM>`, tôi muốn yêu cầu một database PostgreSQL nhỏ cho service `order-status-api` trong sandbox, để service có thể lưu dữ liệu thử nghiệm qua workload identity mà không cần tự quản lý cloud credential.

### Acceptance criteria ban đầu

- Request chỉ được tạo cho service có owner hợp lệ.
- Environment phải nằm trong allowlist của lab.
- Resource profile phải thuộc catalog.
- Quota phải được kiểm tra trước provisioning.
- Developer không được chỉ định arbitrary provider account/role.
- Secret được cấp qua secret manager/workload identity.
- Operation trả ID để theo dõi.
- `Ready` chỉ khi database/network/identity binding được xác minh.
- Mọi decision và side effect có audit correlation.

### Bước thực hiện

1. Ghi actor và nhu cầu bằng một câu.
2. Xác định resource cần tạo và consumer nào dùng nó.
3. Chỉ rõ environment và dữ liệu giả lập.
4. Viết điều kiện thành công có thể quan sát.
5. Liệt kê điều kiện phải từ chối.

### Expected

Bạn có một user story và ít nhất tám acceptance criteria rõ ràng. Tránh tiêu chí mơ hồ như “database hoạt động tốt”; thay bằng endpoint/connection check, identity binding và trạng thái provider.

### Evidence 0

Lưu user story, resource type, actor, environment và acceptance criteria.

## 8. Bước 1 — Phân loại các field đầu vào

Không phải dữ liệu nào cũng nên do developer gửi. Hãy chia field theo nguồn và mức tin cậy.

| Nhóm | Ví dụ | Nguồn | Cách xử lý |
| --- | --- | --- | --- |
| User input | Description, service, environment | Developer | Validate schema và allowlist |
| Identity-derived | Subject, team, role | Identity provider | Server resolve; không tin body |
| Catalog-derived | Owner, supported profile, template | Catalog | Resolve từ source-of-truth |
| Policy-derived | Quota, network profile, approval requirement | Policy engine | Server quyết định |
| Provider-generated | Resource ID, endpoint reference, timestamps | Provider/broker | Server ghi lại |
| Secret/reference | Secret path, binding ID | Secret manager | Chỉ expose reference |
| Observed state | Connection test, health, readiness | Runtime/provider | Đo và xác minh |

### Nguyên tắc

- Không cho client gửi `requesterRole`, `isAdmin`, `approved` hoặc `quotaLimit`.
- Không tin `ownerTeam` trong body nếu identity/catalog đã có source-of-truth.
- Client có thể chọn service/environment trong phạm vi được phép; server phải kiểm tra lại ownership.
- Không trả secret value trong response.
- Không cho client chọn provider credential, raw IAM role hoặc arbitrary network ID.
- Nếu cho override một default, phải nêu rõ ai được phép và policy nào kiểm tra.

### Expected

Mỗi field của request được gắn một nguồn đáng tin cậy. Bạn có thể giải thích tại sao field đó được client nhập hoặc được server suy ra.

## 9. Bước 2 — Thiết kế request schema

Thiết kế schema cho database request. Schema mô tả cấu trúc và cú pháp; authorization, quota và policy vẫn phải được kiểm tra phía server.

### Field đề xuất

| Field | Required | Nguồn | Constraint |
| --- | --- | --- | --- |
| serviceRef | Có | User input, server verifies | Catalog entity tồn tại và caller có quyền |
| environment | Có | User input | Enum allowlist |
| resourceProfile | Có | User input | Profile đang supported |
| dataClassification | Có | User input/owner confirms | Enum theo taxonomy |
| backupProfile | Không | Policy default hoặc user choice | Chỉ profile được catalog công bố |
| networkProfile | Không | Policy default | Không cho arbitrary network |
| workloadIdentityRef | Có | Catalog/identity | Principal thuộc service |
| purpose | Có | User input | 20–300 ký tự |
| expiry | Theo lab policy | Server default hoặc user choice | Không vượt max lifetime |
| costCenter | Có nếu policy yêu cầu | Catalog/team | Phải thuộc team được phép |
| idempotencyKey | Có với create API | Client header | Opaque, bounded length |
| requester | Không | Identity provider | Server-derived |
| ownerTeam | Không | Catalog/identity | Server-derived |
| quota | Không | Policy engine | Server-derived |
| providerAccount | Không | Broker configuration | Client không điều khiển |
| secretValue | Không bao giờ | Secret manager | Không nằm trong payload |

### Schema YAML minh họa

~~~yaml
apiVersion: platform.example.internal/v1
kind: DatabaseRequest
metadata:
  name: order-status-db
spec:
  serviceRef: order-status-api
  environment: development
  resourceProfile: postgres-small
  dataClassification: internal-test
  purpose: "Lưu trạng thái đơn hàng giả lập cho lab"
  workloadIdentityRef: order-status-api
  backupProfile: lab-default
  expiry: "2026-12-08T00:00:00Z"
~~~

`metadata.name` là tên hiển thị/định danh trong scope của team. Platform vẫn phải kiểm tra naming collision và quyền sở hữu.

### JSON Schema rút gọn

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["serviceRef", "environment", "resourceProfile", "dataClassification", "purpose", "workloadIdentityRef"],
  "properties": {
    "serviceRef": {
      "type": "string",
      "minLength": 3,
      "maxLength": 80,
      "pattern": "^[a-z][a-z0-9-]+$"
    },
    "environment": {
      "type": "string",
      "enum": ["development", "staging"]
    },
    "resourceProfile": {
      "type": "string",
      "enum": ["postgres-small"]
    },
    "dataClassification": {
      "type": "string",
      "enum": ["public-test", "internal-test"]
    },
    "purpose": {
      "type": "string",
      "minLength": 20,
      "maxLength": 300
    },
    "workloadIdentityRef": {
      "type": "string",
      "minLength": 3,
      "maxLength": 120
    },
    "backupProfile": {
      "type": "string",
      "enum": ["lab-default", "none"]
    },
    "expiry": {
      "type": "string",
      "format": "date-time"
    }
  }
}
~~~

Đây là schema mẫu để học contract design. Một schema production cần thêm versioning, documentation, compatibility rules và validation phù hợp implementation. Trường additionalProperties bị tắt giúp phát hiện field ngoài contract thay vì âm thầm bỏ qua.

### Việc cần làm

1. Chọn field tối thiểu để mô tả nhu cầu.
2. Đánh dấu nguồn tin cậy của từng field.
3. Xác định required/optional và enum.
4. Đặt length/range/format constraints.
5. Loại bỏ field client không được quyền điều khiển.
6. Xác định defaults và nơi áp dụng default.
7. Kiểm tra schema có thể mở rộng version sau này không.

### Expected

Bạn có request schema với field rõ ràng, không chứa quyền hoặc secret do client tự khai báo.

### Evidence 2

Lưu schema version, field table, JSON/YAML example và rationale của các constraint.

## 10. Bước 3 — Chuẩn hóa input và defaults

Schema validation không thay thế normalization. Hai request có thể biểu diễn cùng ý định nhưng khác cách viết; contract phải định nghĩa cách xử lý.

### Quy tắc normalization

- Trim whitespace ở đầu/cuối chuỗi.
- Chuẩn hóa casing cho slug theo naming convention.
- Reject ký tự không được phép thay vì tự biến đổi gây nhầm resource.
- Chuẩn hóa timestamp về UTC và yêu cầu timezone rõ.
- Parse enum theo exact value; không đoán synonym.
- Chuẩn hóa units về representation nội bộ.
- Không thay giá trị sai bằng default im lặng.
- Không truncate purpose/description rồi tiếp tục.

### Defaults

| Field | Default gợi ý | Ai quyết định |
| --- | --- | --- |
| backupProfile | lab-default | Policy/platform |
| networkProfile | internal-only | Policy/platform |
| expiry | Lab maximum lifetime | Server/policy |
| region | Default approved region | Policy/platform |
| resource size | Không tự nâng; yêu cầu profile | Catalog/user |
| replicas/HA | Theo profile | Catalog/policy |
| owner | Resolve từ catalog | Server |
| tags | lab-id, team, service, environment | Server |

Default phải hiển thị trong request summary/operation result để developer hiểu tài nguyên sẽ được tạo như thế nào. Nếu user không gửi backup profile, server có thể chọn lab-default nhưng cần ghi effective value vào resolved request.

### Invalid input phải trả rõ

Ví dụ environment production không thuộc enum sandbox. API nên trả field path, code và allowed values, không tự đổi thành staging.

## 11. Bước 4 — Định nghĩa authentication và identity context

Authentication trả lời **ai đang gọi**. Authorization trả lời **actor đó được làm gì với resource nào**.

### Identity context cần resolve

- Subject/user ID từ identity provider.
- Team/group membership.
- Role/entitlement.
- Service ownership từ catalog.
- Environment và tenant/project scope.
- Authentication method và token audience.
- Workload identity nếu request do automation gọi.

### Không tin các field sau trong request body

- requesterId
- requesterRole
- team
- isOwner
- isAdmin
- approvedBy

Server lấy chúng từ token đã xác minh, group/role mapping và catalog source-of-truth. Nếu user chọn team/service, server kiểm tra caller có membership và quyền đại diện cho team đó.

### Expected

Bạn có sơ đồ identity resolution chỉ ra identity provider, catalog và policy engine cung cấp dữ liệu nào. Requester identity được audit cùng operation.

## 12. Bước 5 — Thiết kế authorization theo action và resource

Không nên chỉ hỏi “user có role developer không?”. Quyền cần ràng buộc theo action, service, environment, resource type và team scope.

### Permission model

| Action | Developer | Service owner | Platform operator | Approver |
| --- | --- | --- | --- | --- |
| View catalog/profile | Có | Có | Có | Có |
| Create request | Team scope | Team scope | Theo support role | Không mặc định |
| Read own/team operation | Team scope | Team scope | Theo support role | Theo approval scope |
| Cancel pending request | Request owner/team | Team scope | Theo support role | Không mặc định |
| Approve special request | Không | Theo delegated role nếu được cấp | Không mặc định | Trong authority |
| Change global policy | Không | Không | Policy owner only | Theo governance |
| Read secret value | Không qua API | Không qua API | Không mặc định | Không |
| Delete shared resource | Không | Không | Theo change control | Không |

Bảng này là ví dụ. Role mapping thực tế cần dựa trên identity group và governance của tổ chức.

### Authorization decision

Mỗi request cần kiểm tra tối thiểu:

1. Caller authenticated và token audience đúng.
2. Caller có action database:create.
3. Caller thuộc team sở hữu service.
4. Service tồn tại và lifecycle cho phép provisioning.
5. Environment nằm trong caller scope.
6. Workload identity thuộc service đó.
7. Resource profile được phép ở environment.
8. Caller không tự cấp approval bằng field trong body.

### Deny by default

Nếu identity/context không xác định được, policy engine lỗi hoặc service owner không rõ, không suy diễn quyền allow. Trả outcome phù hợp (UNAUTHENTICATED, FORBIDDEN hoặc CONTEXT_UNAVAILABLE) và audit decision.

### Expected

Bạn có ma trận action/resource và có thể giải thích sự khác biệt giữa HTTP 401 và 403 trong contract.

## 13. Bước 6 — Gắn quota, policy và approval vào request

Quota và policy là server-side constraints. Không cho client gửi quota limit hoặc yêu cầu provider account tùy ý.

### Policy evaluation inputs

- Verified caller/team/service ownership.
- Environment và tenant/namespace.
- Resource profile và requested count/size.
- Current usage và quota.
- Data classification.
- Network/backup profile.
- Workload identity scope.
- Cost center/budget nếu áp dụng.
- Lifecycle, expiry và approval requirement.

### Decision outcomes

| Outcome | Ý nghĩa | Hành động |
| --- | --- | --- |
| ALLOW | Request đáp ứng policy | Tạo operation |
| DENY | Vi phạm hard control | Không provision; trả reason code |
| REVIEW | Cần approval | Tạo approval workflow, chưa provision |
| UNKNOWN | Thiếu context hoặc policy service unavailable | Không coi là allow; yêu cầu retry/review |
| NOT_APPLICABLE | Rule không áp dụng theo context đã xác minh | Ghi evidence/rationale |

### Ví dụ policy decision table

| Điều kiện | Outcome | Lý do |
| --- | --- | --- |
| Caller thuộc owner team, profile trong quota | ALLOW | Request hợp lệ |
| Caller không thuộc team service | DENY | Ownership boundary |
| Environment là production trong lab | DENY | Ngoài scope |
| Requested size vượt quota | DENY hoặc REVIEW theo policy | Quota/cost |
| Data classification không được profile hỗ trợ | DENY | Data policy |
| Backup profile đặc biệt | REVIEW | Cần owner approval |
| Policy engine unavailable | UNKNOWN | Không thể xác minh guardrail |
| Service lifecycle deprecated | DENY/REVIEW | Lifecycle policy |

### Expected

Bạn xác định được bước nào evaluate policy, bước nào tạo approval và đảm bảo broker chỉ chạy sau khi có decision hợp lệ.

## 14. Bước 7 — Xử lý secret và workload identity

Database provisioning thường cần tạo credential hoặc connection binding. Contract phải giữ secret value ngoài request/response và gắn quyền vào workload identity.

### Flow gợi ý

1. Developer chọn workload identity đã đăng ký cho service.
2. Server xác minh identity thuộc service và environment.
3. Broker tạo database role/user với quyền tối thiểu.
4. Secret manager lưu credential hoặc cấp dynamic credential.
5. Platform tạo binding/reference cho workload.
6. Runtime nhận credential qua identity/secret integration.
7. Rotation/revocation được quản lý bởi secret manager/platform.

### Contract fields

| Field | Có trả về không? | Ghi chú |
| --- | --- | --- |
| workloadIdentityRef | Có | Identity reference đã xác minh |
| secretBindingId | Có | ID/reference của binding |
| secretPath | Có thể | Chỉ nếu caller có quyền xem metadata |
| username | Theo policy | Có thể là metadata không nhạy cảm |
| password/token | Không | Không trả qua self-service response |
| rotationPolicy | Có | Mô tả TTL/rotation behavior |
| connectionEndpoint | Có theo access policy | Không đồng nghĩa endpoint public |

### Expected

Response có binding/reference và hướng dẫn cách runtime sử dụng. Không có secret value trong response, event, audit hoặc log.

## 15. Bước 8 — Thiết kế API contract cho request và operation

Một provisioning job thường mất lâu hơn thời gian của một HTTP request. API nên nhận request, xác thực/authorize, tạo operation và trả về ID để client theo dõi.

### Endpoint tham khảo

| Method | Path | Mục đích |
| --- | --- | --- |
| GET | /v1/resource-profiles | Liệt kê profile được phép |
| POST | /v1/database-requests | Tạo yêu cầu database |
| GET | /v1/operations/{operationId} | Đọc trạng thái operation |
| POST | /v1/operations/{operationId}:cancel | Yêu cầu hủy nếu còn khả thi |
| GET | /v1/services/{serviceRef}/resources | Liệt kê resource trong scope |
| GET | /v1/resources/{resourceId} | Đọc metadata resource |
| POST | /v1/requests/{requestId}:validate | Validate-only/dry-run nếu hỗ trợ |

Route/action syntax là ví dụ. Có thể dùng REST resource, RPC hoặc GraphQL, miễn semantics và authorization nhất quán.

### Submit response

Nếu request được chấp nhận và operation bắt đầu, trả HTTP 202 Accepted:

~~~json
{
  "requestId": "req-lab-001",
  "operationId": "op-lab-001",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op-lab-001",
  "submittedAt": "2026-12-01T10:00:00Z",
  "correlationId": "corr-lab-001"
}
~~~

Nếu request đồng bộ bị validation/authorization từ chối, trả lỗi tương ứng và không tạo operation provisioning.

### Operation response

~~~json
{
  "operationId": "op-lab-001",
  "requestId": "req-lab-001",
  "kind": "DATABASE_PROVISION",
  "status": "PROVISIONING",
  "progress": {
    "currentStep": "CREATE_DATABASE",
    "completedSteps": 2,
    "totalSteps": 5
  },
  "createdAt": "2026-12-01T10:00:00Z",
  "updatedAt": "2026-12-01T10:01:30Z",
  "statusUrl": "/v1/operations/op-lab-001",
  "correlationId": "corr-lab-001"
}
~~~

Progress là thông tin quan sát, không phải cam kết phần trăm chính xác nếu workflow không đo được.

### Expected

Bạn phân biệt được request submission với operation execution. Client có thể nhận 202 rồi poll operation status mà không phải giữ kết nối mở.

## 16. Bước 9 — Định nghĩa idempotency và retry

Client có thể timeout sau khi server đã nhận request. Nếu client gửi lại, platform không được tạo database thứ hai ngoài ý muốn.

### Idempotency contract

- Client gửi `Idempotency-Key` cho create operation.
- Key có scope theo caller/team và endpoint/action.
- Server lưu key cùng request fingerprint và operation ID.
- Cùng key + cùng payload semantic trả về operation hiện tại.
- Cùng key + payload khác trả conflict.
- Key có retention window được công bố.
- Khi hết retention, client không được giả định key vẫn chống trùng.
- Server xử lý race condition bằng atomic reservation/unique constraint.

### Retry behavior

| Tình huống | Hành vi |
| --- | --- |
| Client timeout, request đã được nhận | Retry cùng key trả operation cũ |
| Cùng key, body khác | 409 IDEMPOTENCY_KEY_REUSED |
| 429 rate limited | Retry sau Retry-After với backoff |
| 5xx tạm thời trước khi tạo operation | Retry theo guidance |
| Operation đang provisioning | Không tạo operation thứ hai |
| Operation terminal FAILED | Retry mới theo retry policy/key mới hoặc explicit retry action |
| Provider timeout, outcome không rõ | Reconcile provider state trước khi retry create |

Không retry mù khi provider timeout: tài nguyên có thể đã được tạo nhưng response bị mất. Broker cần reconciliation theo provider request ID/resource tags.

### Expected

Bạn có thể mô tả kết quả của ít nhất bốn trường hợp retry và phân biệt idempotent replay với retry tạo mới.

## 17. Bước 10 — Mô hình hóa operation lifecycle

Operation status phải có nghĩa rõ và transition hợp lệ. Không dùng một trạng thái RUNNING duy nhất nếu client cần biết đang chờ approval hay đã provisioning.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> VALIDATING
    VALIDATING --> DENIED
    VALIDATING --> AWAITING_APPROVAL
    AWAITING_APPROVAL --> DENIED
    AWAITING_APPROVAL --> PROVISIONING
    VALIDATING --> PROVISIONING
    PROVISIONING --> CONFIGURING
    CONFIGURING --> VERIFYING
    VERIFYING --> READY
    VERIFYING --> FAILED
    PROVISIONING --> FAILED
    CONFIGURING --> FAILED
    PENDING --> CANCELLED
    VALIDATING --> CANCELLED
    AWAITING_APPROVAL --> CANCELLED
    FAILED --> RECONCILING
    RECONCILING --> READY
    RECONCILING --> FAILED
~~~

### Status definitions

| Status | Ý nghĩa | Client action |
| --- | --- | --- |
| PENDING | Request đã nhận, chưa validate xong | Poll |
| VALIDATING | Schema, identity, policy đang kiểm tra | Poll |
| AWAITING_APPROVAL | Chờ approval bắt buộc | Hiển thị approver/status |
| PROVISIONING | Broker đang gọi provider | Poll; không submit trùng |
| CONFIGURING | Đang cấu hình network/identity/binding | Poll |
| VERIFYING | Đang kiểm tra readiness | Poll |
| READY | Tất cả readiness criteria đạt | Dùng resource reference |
| DENIED | Request bị policy từ chối | Đọc reason/remediate |
| FAILED | Operation thất bại | Đọc failure stage và remediation |
| RECONCILING | Đối soát outcome provider không rõ | Không tạo request mới |
| CANCELLED | Hủy thành công trước side effect không thể đảo | Không dùng resource |

### Terminal vs non-terminal

Terminal states trong ví dụ: READY, DENIED, FAILED, CANCELLED. RECONCILING là non-terminal vì platform còn phải xác định provider state. Nếu resource được tạo nhưng cấu hình thất bại, không được báo CANCELLED; phải ghi resource/partial side effect và remediation path.

### Expected

Bạn có state machine với transition hợp lệ và client action tương ứng. Operation status có timestamps và failure details.

## 18. Bước 11 — Thiết kế error contract

Một error response hữu ích phải cho biết request sai ở đâu, vì sao bị từ chối, có thể sửa gì và cần liên hệ ai. Không trả stack trace hoặc provider credential.

### Error shape minh họa

~~~json
{
  "error": {
    "code": "QUOTA_EXCEEDED",
    "message": "Requested profile exceeds the team's sandbox quota.",
    "field": "spec.resourceProfile",
    "details": {
      "requested": "postgres-small",
      "availableProfiles": []
    },
    "retryable": false,
    "remediation": "Choose a supported profile or request quota review.",
    "owner": "platform-resource-governance"
  },
  "correlationId": "corr-lab-002"
}
~~~

Details chỉ chứa dữ liệu an toàn để hiển thị. Không trả internal stack, SQL, secret path nhạy cảm hoặc raw provider response.

### Error code catalog

| HTTP | Code | Khi dùng | Retryable |
| --- | --- | --- | --- |
| 400 | INVALID_ARGUMENT | JSON/schema/format sai | Không trước khi sửa |
| 401 | UNAUTHENTICATED | Token thiếu/sai/expired | Sau khi xác thực lại |
| 403 | FORBIDDEN | Caller không có action/scope | Không nếu quyền không đổi |
| 404 | NOT_FOUND | Resource/operation không tồn tại trong scope | Không |
| 409 | CONFLICT | State conflict hoặc idempotency key reused | Tùy code |
| 422 | POLICY_DENIED | Request vi phạm policy | Không trước khi remediate |
| 429 | RATE_LIMITED | Vượt request rate | Có, theo Retry-After |
| 503 | DEPENDENCY_UNAVAILABLE | Policy/provider dependency unavailable | Có điều kiện |
| 500 | INTERNAL | Lỗi không dự kiến | Chỉ retry theo guidance |

### Error design rules

- Có stable machine-readable code.
- Có field path khi lỗi gắn với input.
- Có human-readable message và remediation.
- Có retryable flag nhưng client vẫn phải tuân theo Retry-After/backoff.
- Có correlation ID để support tìm log.
- Không tiết lộ resource thuộc team khác.
- Không phân biệt quá chi tiết giữa “resource tồn tại” và “không có quyền xem” nếu điều đó làm lộ thông tin.
- Không biến lỗi provider thành HTTP 200 với body status FAILED.

### Expected

Bạn có error catalog cho schema, auth, policy, conflict, rate limit và dependency failure.

## 19. Bước 12 — Xác định readiness criteria có thể quan sát

READY là lời cam kết của platform rằng resource có thể được consumer sử dụng theo contract. Provider API trả “create succeeded” chưa đủ.

### Readiness dimensions

| Dimension | Điều kiện quan sát được | Evidence |
| --- | --- | --- |
| Resource existence | Provider resource ID tồn tại và state active | Provider describe/read |
| Network | Endpoint route/firewall/profile áp đúng | Network policy/config read |
| Identity | Workload identity binding tồn tại, scope đúng | IAM/binding inspection |
| Secret delivery | Reference/binding sẵn sàng; secret không lộ | Secret manager metadata |
| Connectivity | Consumer identity kết nối được | Connection test từ test workload |
| Database | Database/user/schema cơ bản đã tạo | Read-only smoke query |
| Ownership | Owner/service/environment tags đúng | Resource metadata |
| Policy | Final policy checks pass | Evaluation record |
| Observability | Audit/operation/resource metrics có thể truy vết | Correlation/audit event |

### Readiness checklist

- [ ] Database provider state là active/available.
- [ ] Endpoint reference được tạo và đúng network profile.
- [ ] Workload identity thuộc đúng service/environment.
- [ ] Binding/secret reference tồn tại và consumer có thể resolve.
- [ ] Connection test thành công bằng workload identity.
- [ ] Database role chỉ có quyền cần thiết.
- [ ] Resource tags/owner/LAB_ID đúng.
- [ ] Policy finalization đạt.
- [ ] Operation/audit record được ghi.
- [ ] Catalog/resource inventory được cập nhật nếu capability hỗ trợ.

### Readiness vs liveness

- **Readiness** cho biết resource/service có thể nhận workload traffic hoặc được consumer sử dụng.
- **Liveness** cho biết process còn sống và có thể cần restart nếu không khỏe.
- **Provider state** là trạng thái từ provider, không thay thế end-to-end readiness.
- **Business health** là chất lượng chức năng thực tế, có thể cần smoke test riêng.

### Expected

Bạn định nghĩa được điều kiện nào cần pass trước khi operation chuyển READY. Nếu một điều kiện chưa quan sát được, status phải tiếp tục VERIFYING/UNKNOWN hoặc FAILED theo policy, không tự đánh dấu READY.

## 20. Bước 13 — Giữ semantics giống nhau giữa portal, API, CLI và GitOps

Một capability có thể có nhiều interface, nhưng không nên có nhiều bộ luật khác nhau. Portal không được cho phép điều mà API từ chối; CLI không được có đường tắt bỏ qua policy.

### Contract parity

| Hành vi | Portal | API | CLI | GitOps |
| --- | --- | --- | --- | --- |
| Liệt kê profile | Catalog view | GET profiles | list profiles | Tài liệu/reference |
| Tạo request | Form submit | POST request | create request | Commit manifest |
| Validate-only | Preview | validate endpoint | validate command | PR check |
| Xem operation | Operation page | GET operation | get operation | Status/check |
| Hủy request | Cancel action | cancel endpoint | cancel command | Revert/desired-state update theo semantics |
| Xem lỗi | Inline reason | Error response | Exit code + message | PR/status condition |
| Approval | Approval workflow | Approval resource | Approval link/action | Protected approval/check |

### Nguyên tắc parity

- Cùng schema/version và server-side validation.
- Cùng identity resolution và authorization.
- Cùng policy engine/rules; không nhân bản policy logic trong frontend.
- Cùng operation lifecycle và error codes.
- Cùng idempotency semantics cho create action.
- Cùng readiness criteria.
- Cùng audit fields và correlation IDs.
- UI có thể cải thiện UX nhưng không được mở rộng quyền.

### Bước thực hành

1. Chọn một request hợp lệ.
2. Validate qua portal/API/CLI nếu lab hỗ trợ.
3. So sánh resolved request và policy result.
4. Gửi cùng một request qua hai interface với cùng idempotency key trong môi trường test.
5. Xác nhận không tạo resource trùng.
6. So sánh error code khi dùng input không hợp lệ.

### Expected

Bạn có một bảng parity và xác định được interface nào chỉ là client của cùng contract, interface nào còn thiếu capability.

## 21. Bước 14 — Versioning và schema evolution

Contract sẽ thay đổi khi platform bổ sung resource profile, field hoặc policy. Versioning phải tránh làm hỏng client đang dùng.

### Compatibility rules

- Thêm optional field có default an toàn thường có thể backward-compatible.
- Thêm required field mới thường breaking nếu client cũ không gửi.
- Đổi kiểu dữ liệu, enum semantics hoặc default behavior có thể breaking.
- Xóa field hoặc thay meaning phải có deprecation period.
- Thay đổi authorization/policy có thể thay behavior dù schema không đổi.
- Response nên cho biết API/contract version và operation schema version.
- Client phải bỏ qua unknown response fields nếu policy/SDK conventions cho phép.
- Server không nên âm thầm bỏ qua unknown request fields nếu schema cần strict validation.

### Versioning strategy

Có thể dùng URL version, media type version hoặc schema version riêng. Điều quan trọng là xác định:

- Version support window.
- Deprecation notice và sunset date.
- Migration guide.
- Contract tests giữa client/server.
- Compatibility matrix.
- Cách migrate operation đang chạy khi server được nâng cấp.

### Ví dụ deprecation

Field `backupProfileLegacy` được đánh dấu deprecated, có ngày sunset và replacement `backupProfile`. Trong giai đoạn chuyển tiếp, server có thể chấp nhận cả hai nhưng phải định nghĩa precedence và cảnh báo rõ. Không được để hai field xung đột rồi chọn ngẫu nhiên.

### Expected

Bạn phân biệt được thay đổi additive và breaking, có kế hoạch nâng contract mà không làm mất request đang chạy.

## 22. Bước 15 — Audit, ownership và traceability

Mỗi request cần nối được actor → request → decision → operation → provider resource → readiness result. Nếu thiếu một mắt xích, platform khó điều tra hoặc xác định trách nhiệm.

### Audit record tối thiểu

- Request ID và operation ID.
- Correlation/trace ID.
- Actor subject và authenticated client.
- Team/service/environment scope.
- Request schema/API version.
- Request fingerprint hoặc sanitized payload reference.
- Policy bundle version và rule outcomes.
- Approval ID/approver nếu có.
- Broker/provider operation reference.
- Resource ID và metadata.
- State transitions, timestamps và failure reason.
- Readiness evidence và final outcome.

### Ownership

- Requester: người/automation gửi yêu cầu.
- Service owner: chịu trách nhiệm nhu cầu và consumer.
- Resource owner: team/service sở hữu resource sau khi tạo.
- Platform capability owner: chịu trách nhiệm API/broker.
- Policy owner: chịu trách nhiệm guardrails.
- Operator: xử lý operation stuck/partial failure.

### Audit security

- Không ghi token, password, secret value hoặc private key.
- Sanitize payload trước khi log.
- Giới hạn ai xem request/operation của team khác.
- Bảo vệ audit log khỏi sửa/xóa bởi requester.
- Retention theo policy.
- Ghi cả denied request và successful operation.
- Correlation ID không được dùng thay authorization.

### Expected

Bạn có sơ đồ traceability và chỉ rõ owner của từng failure domain.

## 23. Bước 16 — Xử lý partial failure, cancellation và compensation

Provisioning thường gồm nhiều side effect: tạo database, network rule, role, secret binding, catalog entry. Một bước fail không có nghĩa mọi bước trước đó tự rollback thành công.

### Ví dụ partial failure

Database đã được tạo nhưng network binding thất bại. Operation không thể báo CANCELLED như thể không có gì xảy ra. Nó cần báo FAILED/RECONCILING, liệt kê resource đã tạo và tạo remediation/compensation operation.

### Compensation contract

- Mỗi step ghi provider operation ID và resource ID.
- Retry step phải idempotent.
- Compensation action được xác định trước cho từng side effect.
- Không xóa resource nếu ownership/identity không xác minh được.
- Nếu rollback không an toàn, giữ resource ở trạng thái quarantined/needs-attention và tạo ticket.
- Operation response chỉ expose partial resource metadata theo quyền.
- Final status chỉ terminal sau khi reconciliation/compensation đạt điều kiện.

### Cancellation

- Cancel chỉ là request, không phải bảo đảm mọi side effect biến mất.
- Trước provisioning, có thể hủy dễ dàng.
- Khi provider operation đang chạy, cancellation có thể không được hỗ trợ.
- Sau khi database đã tạo, cần deprovision workflow riêng.
- Response phải cho biết cancellation accepted, rejected hay pending.
- Ghi rõ resource nào còn tồn tại sau cancel.

### Expected

Bạn mô tả được hành vi khi từng bước provisioning fail và phân biệt cancel request với deprovision.

## 24. Bước 17 — Rate limits, abuse protection và cost guardrails

Self-service không có nghĩa request không giới hạn. Contract cần bảo vệ API và tài nguyên dùng chung.

### Controls

- Rate limit theo subject/team/client.
- Concurrency limit cho provisioning operation.
- Quota theo resource type/profile/environment.
- Maximum resource lifetime trong lab.
- Budget/cost threshold và approval trigger.
- Anti-automation abuse và anomaly signal.
- Backpressure khi provider/queue quá tải.
- Pagination/filter limits cho list operations.
- Request body size limits.
- Timeout và retry budget.

### Rate-limit response

Khi vượt limit, trả 429, stable error code và Retry-After. Không khuyến khích client retry liên tục. Dùng exponential backoff có jitter theo client guidance.

### Cost visibility

Resolved request nên hiển thị profile, size, estimated cost band nếu có dữ liệu đáng tin, owner/cost center và expiry. Không đưa con số ước tính nếu hệ thống không có nguồn giá phù hợp.

### Expected

Bạn xác định được ai bị giới hạn, theo resource dimension nào và client nên làm gì khi nhận 429 hoặc quota deny.

## 25. Bước 18 — Thiết kế OpenAPI outline

Dưới đây là outline minh họa cho một endpoint create và operation lookup. Đây là tài liệu contract tham khảo; cần hoàn thiện schema/component/security definitions theo API implementation.

~~~yaml
openapi: 3.1.0
info:
  title: IDP Database Self-Service API
  version: 1.0.0
paths:
  /v1/database-requests:
    post:
      operationId: createDatabaseRequest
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
              $ref: '#/components/schemas/DatabaseRequest'
      responses:
        '202':
          description: Request accepted as an asynchronous operation
        '400':
          description: Invalid request
        '401':
          description: Authentication required
        '403':
          description: Action or scope not permitted
        '409':
          description: Conflict or idempotency mismatch
        '422':
          description: Policy denied
        '429':
          description: Rate limit exceeded
  /v1/operations/{operationId}:
    get:
      operationId: getOperation
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: operationId
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Current operation state
        '404':
          description: Operation not found in caller scope
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    DatabaseRequest:
      type: object
      additionalProperties: false
      required:
        - serviceRef
        - environment
        - resourceProfile
        - dataClassification
        - purpose
        - workloadIdentityRef
      properties:
        serviceRef:
          type: string
        environment:
          type: string
          enum: [development, staging]
        resourceProfile:
          type: string
          enum: [postgres-small]
        dataClassification:
          type: string
          enum: [public-test, internal-test]
        purpose:
          type: string
          minLength: 20
          maxLength: 300
        workloadIdentityRef:
          type: string
~~~

OpenAPI outline này chưa mô tả hết response bodies, error schema, server-derived context, policy outcomes hoặc operation state machine. Hãy bổ sung chúng vào contract hoàn chỉnh.

### Expected

Bạn có OpenAPI outline nhất quán với request schema, authentication, idempotency và async operation model.

## 26. Bước 19 — Tạo resolved request và phân biệt client input với server context

Sau khi validate, server nên tạo một resolved request snapshot. Snapshot ghi cả input gốc đã sanitize và các giá trị được server resolve/default để broker thực thi nhất quán.

### Ví dụ resolved request

~~~yaml
requestId: req-lab-002
schemaVersion: v1
actor:
  subject: user-lab-014
  team: team-orders
  roles:
    - developer
service:
  ref: order-status-api
  owner: team-orders
  lifecycle: experimental
target:
  environment: development
  namespace: lab-team-orders
resource:
  type: managed-postgresql
  profile: postgres-small
  dataClassification: internal-test
  networkProfile: internal-only
  backupProfile: lab-default
identity:
  workloadIdentityRef: order-status-api-dev
policy:
  outcome: ALLOW
  bundleVersion: policy-lab-3
  evaluationId: eval-lab-002
limits:
  expiry: "2026-12-08T00:00:00Z"
  costCenter: training
~~~

Các identity, owner, namespace, network profile, backup profile, policy outcome và expiry trong ví dụ là dữ liệu minh họa đã được server resolve. Client không được tự khẳng định các giá trị đó.

### Việc cần làm

1. Lấy request body ở bước schema.
2. Resolve actor/team/service từ identity provider và catalog.
3. Áp defaults từ policy/catalog.
4. Tính quota availability từ server-side usage.
5. Tạo policy evaluation record.
6. Tạo snapshot bất biến cho operation.
7. Đảm bảo broker chỉ đọc snapshot đã được authorize.

### Expected

Resolved request có thể được replay/audit và không bị thay đổi nếu client gửi lại request body khác. Mọi giá trị quan trọng đều có nguồn.

## 27. Bước 20 — Chạy positive test và xác minh contract

Dùng sandbox hoặc mock provider. Không tạo database ngoài scope lab.

### Positive test

1. Caller authenticated bằng identity lab.
2. Caller thuộc owner team của service.
3. Service tồn tại và lifecycle cho phép provisioning.
4. Environment là development.
5. Resource profile nằm trong catalog và quota.
6. Data classification phù hợp profile.
7. Workload identity thuộc service/environment.
8. Purpose đủ độ dài và không chứa secret.
9. Idempotency key hợp lệ.
10. Policy outcome ALLOW.
11. API trả 202 và operation ID.
12. Operation đi qua các trạng thái hợp lệ.
13. Provider resource tồn tại.
14. Network/identity/secret binding được cấu hình.
15. Readiness checks pass.
16. Operation chuyển READY và trả resource reference.

### Expected response cuối

~~~json
{
  "operationId": "op-lab-002",
  "status": "READY",
  "resource": {
    "resourceId": "db-lab-002",
    "type": "managed-postgresql",
    "profile": "postgres-small",
    "endpointRef": "endpoint://lab/db-lab-002",
    "secretBindingId": "binding-lab-002"
  },
  "readiness": {
    "providerActive": true,
    "networkVerified": true,
    "identityVerified": true,
    "connectionTest": "PASSED",
    "policyFinalized": true
  },
  "completedAt": "2026-12-01T10:05:00Z",
  "correlationId": "corr-lab-002"
}
~~~

Endpoint/secret binding ID ở đây là reference giả lập, không phải credential.

### Evidence 20

Lưu request ID, operation ID, resolved request reference, policy evaluation ID, resource ID và readiness report.

## 28. Bước 21 — Chạy negative tests và kiểm tra deny behavior

Mục tiêu là chứng minh contract từ chối an toàn khi input hoặc context không hợp lệ. Dùng validate-only/mock mode; không tạo side effect thật.

| Test | Input/context thay đổi | Kết quả mong đợi |
| --- | --- | --- |
| Missing required field | Thiếu serviceRef | 400 INVALID_ARGUMENT |
| Unknown field | Thêm requesterRole | Schema reject |
| Invalid environment | production | 400/422 theo contract; không operation |
| Invalid slug | Tên có space/ký tự cấm | 400 INVALID_ARGUMENT |
| Purpose quá ngắn | 3 ký tự | 400 INVALID_ARGUMENT |
| Unauthenticated | Không có token | 401 UNAUTHENTICATED |
| Wrong team | Caller không sở hữu service | 403 FORBIDDEN |
| Wrong workload identity | Identity thuộc service khác | 403/POLICY_DENIED |
| Profile unsupported | Profile không có trong catalog | 422 POLICY_DENIED |
| Quota exceeded | Profile vượt quota | DENY hoặc REVIEW theo policy |
| Policy unavailable | Policy engine timeout | UNKNOWN; không provision |
| Duplicate idempotency | Cùng key, cùng body | Trả operation cũ |
| Key payload mismatch | Cùng key, body khác | 409 IDEMPOTENCY_KEY_REUSED |
| Rate limit | Vượt limit | 429 + Retry-After |
| Provider timeout | Outcome chưa rõ | RECONCILING; reconcile trước retry |
| Readiness failed | Connection test fail | Không READY |
| Unauthorized operation read | Đọc operation team khác | 403/404 theo anti-enumeration policy |
| Expired request | Expiry vượt maximum | Reject hoặc yêu cầu sửa |
| Secret in payload | Có field password | Reject và không log value |

### Kiểm tra side effects

Với mỗi negative case, xác minh:

- Không có database mới ngoài dự kiến.
- Không có secret binding hoặc IAM grant ngoài scope.
- Không có operation provisioning nếu preflight deny.
- Có audit record của deny.
- Reason code không tiết lộ thông tin nhạy cảm.
- Client biết remediation hoặc owner tiếp theo.

### Expected

Tất cả negative tests có kết quả xác định. Không có case nào biến UNKNOWN hoặc DENY thành ALLOW do timeout/default.

## 29. Bước 22 — Kiểm tra idempotency, concurrency và partial failure

Chạy các test này trong mock/sandbox chuyên dụng.

### Idempotency tests

- Gửi hai request đồng thời với cùng key và cùng payload.
- Xác nhận chỉ có một logical operation/resource.
- Gửi cùng key với payload khác và xác nhận conflict.
- Timeout client sau submit rồi retry cùng key.
- Retry sau khi operation FAILED theo đúng policy.

### Concurrency tests

- Hai request khác key cùng lúc tiêu thụ quota cuối cùng.
- Xác nhận quota reservation atomic; không cấp vượt quota.
- Kiểm tra operation queue và rate limit.
- Xác nhận request bị từ chối không để lại reservation mồ côi.

### Partial failure tests

Mô phỏng provider đã tạo database nhưng bước network binding fail:

1. Operation chuyển FAILED hoặc RECONCILING, không chuyển READY.
2. Provider resource ID được ghi vào operation.
3. Reconciliation xác định resource đã tồn tại.
4. Compensation/deprovision được gọi nếu policy cho phép.
5. Nếu cleanup không an toàn, tạo needs-attention/ticket.
6. Resource inventory phản ánh trạng thái thực.
7. Retry không tạo thêm database thứ hai.

### Expected

Bạn chứng minh được request create an toàn trước timeout, concurrency và provider partial failure.

## 30. Bước 23 — Kiểm tra readiness và operation terminal states

Đối chiếu operation status với evidence thực tế.

| Điều kiện | Status được phép |
| --- | --- |
| Schema/identity đang validate | VALIDATING |
| Cần approval | AWAITING_APPROVAL |
| Provider đang tạo database | PROVISIONING |
| Network/identity binding chưa xong | CONFIGURING |
| Đang connection test | VERIFYING |
| Tất cả readiness criteria pass | READY |
| Policy hard deny | DENIED |
| Provider/configuration lỗi đã xác định | FAILED |
| Provider outcome chưa rõ | RECONCILING |
| Cancel thành công trước side effect | CANCELLED |

### Bài thực hành

1. Chụp operation status ở từng stage.
2. Liên kết state transition với event/audit record.
3. Kiểm tra timestamp không lùi và state không nhảy qua approval.
4. Kiểm tra READY luôn có readiness report.
5. Kiểm tra terminal state không tự đổi trừ khi có explicit reconciliation/reopen event theo contract.
6. Kiểm tra resource response chỉ xuất hiện khi caller có quyền xem.

### Expected

Mỗi trạng thái có semantics, event và client action rõ. READY luôn gắn với evidence của đúng resource.

## 31. Bước 24 — Viết Given–When–Then acceptance tests

Các test sau có thể chuyển thành automated contract tests.

**Given** developer thuộc owner team và gửi request hợp lệ, **when** schema, authorization, quota và policy đều pass, **then** API trả 202 cùng request ID/operation ID và chỉ một provisioning operation được tạo.

**Given** caller không thuộc team sở hữu service, **when** caller gửi create request, **then** API trả FORBIDDEN và không tạo resource hoặc secret binding.

**Given** client retry cùng idempotency key và payload, **when** request trước đã được nhận, **then** API trả lại operation hiện tại mà không tạo database thứ hai.

**Given** cùng idempotency key được dùng với payload khác, **when** request thứ hai đến, **then** API trả conflict với code ổn định.

**Given** policy engine unavailable, **when** request cần policy evaluation, **then** outcome là UNKNOWN/DEPENDENCY_UNAVAILABLE và provisioning không bắt đầu.

**Given** provider đã tạo database nhưng network configuration fail, **when** operation reconcile, **then** resource được ghi nhận, operation không báo READY và compensation/remediation được kích hoạt.

**Given** database active nhưng workload identity chưa bind, **when** readiness check chạy, **then** operation tiếp tục CONFIGURING/VERIFYING hoặc FAILED theo policy, không trả READY.

**Given** mọi readiness criteria đạt và final policy pass, **when** operation hoàn tất, **then** response chứa resource reference, readiness evidence và correlation ID, không chứa secret value.

**Given** request bị vượt quota, **when** policy evaluate, **then** operation bị DENY/REVIEW theo rule và không có provider side effect trước approval.

**Given** requester cố gửi field requesterRole hoặc approvedBy, **when** strict schema validation chạy, **then** field bị reject và server chỉ dùng identity/approval đã xác minh.

## 32. Troubleshooting — chẩn đoán contract failure

| Triệu chứng | Kiểm tra | Hướng xử lý |
| --- | --- | --- |
| 400 INVALID_ARGUMENT | Field path, schema version, enum | Sửa payload theo schema |
| 401 UNAUTHENTICATED | Token expiry/audience/issuer | Đăng nhập lại qua identity provider |
| 403 FORBIDDEN | Team/service ownership và action scope | Xin đúng membership/role |
| 404 operation | Operation ID và caller scope | Xác nhận ID và quyền đọc |
| 409 idempotency mismatch | Key fingerprint và prior request | Dùng key mới cho payload mới |
| 422 POLICY_DENIED | Rule ID và policy version | Remediate hoặc approval đúng quy trình |
| 429 RATE_LIMITED | Retry-After và team limit | Backoff, giảm concurrency |
| 503 dependency unavailable | Policy/provider/secret manager health | Chờ dependency phục hồi; không bypass |
| Operation stuck | Last state transition, queue/provider event | Tìm capability owner; không submit trùng |
| RECONCILING lâu | Provider request ID/resource tags | Reconcile inventory trước retry |
| READY nhưng app không connect | Network/identity/binding/readiness evidence | Kiểm tra consumer identity và endpoint |
| Secret binding missing | Secret manager event và workload principal | Sửa binding qua platform workflow |
| Resource vượt quota | Current usage và reservation | Dọn resource lab hoặc request review |
| Duplicate resource | Idempotency store/provider tags | Stop retry; reconcile và báo owner |
| Cancel không xóa resource | Operation side effects | Chạy deprovision workflow riêng |
| Audit thiếu correlation | Request/operation context propagation | Sửa trace propagation và kiểm thử |

### Quy tắc triage

1. Bắt đầu bằng request ID, operation ID và correlation ID.
2. Xác định state cuối cùng hợp lệ.
3. Đọc error code và stage cụ thể.
4. Xác định failure domain: identity, schema, policy, broker, provider hay readiness.
5. Kiểm tra resource inventory trước khi retry.
6. Không sửa trực tiếp provider resource nếu platform sở hữu lifecycle.
7. Ghi lại remediation và owner.

## 33. Rubric đánh giá lab

Tổng điểm đề xuất: 100.

| Hạng mục | Điểm | Tiêu chí |
| --- | ---: | --- |
| User story/outcome | 10 | Actor, resource, environment và measurable criteria rõ |
| Input schema | 15 | Required/optional, constraints, defaults và field source đúng |
| Identity/authorization | 15 | Authentication tách authorization; matrix action/scope rõ |
| Policy/quota/secrets | 15 | Server-side controls, least privilege và secret boundary |
| Operation/error contract | 15 | Async lifecycle, idempotency, retry và error codes |
| Readiness criteria | 10 | Evidence quan sát được, không đánh dấu READY sớm |
| Tests | 10 | Positive, negative, concurrency, partial failure |
| Audit/UX/parity | 10 | Traceability, reason codes và parity giữa interfaces |

### Điều kiện bắt buộc

Lab chưa đạt nếu:

- Client có thể tự khai báo role, approval hoặc quota.
- Secret value xuất hiện trong request/response/log.
- Caller ngoài team có thể tạo resource cho service.
- Policy timeout lại mặc định ALLOW.
- Retry có thể tạo database trùng.
- Operation trả READY trước khi identity/network/connectivity được xác minh.
- Cancel báo thành công trong khi resource vẫn tồn tại mà không ghi nhận.
- Error response làm lộ credential hoặc resource của team khác.

### Mức hoàn thành

- **90–100:** Contract rõ, có positive/negative tests và readiness evidence.
- **75–89:** Phần lớn contract đúng, còn thiếu một số test hoặc audit field.
- **60–74:** Có schema và flow cơ bản nhưng chưa chứng minh authorization/idempotency/readiness.
- **Dưới 60:** Cần làm lại input model và trust/permission boundary.

## 34. Bài tập mở rộng và câu hỏi phản tư

Chỉ thực hiện trong sandbox/mock environment.

### Bài tập A — Mở rộng sang queue

Thiết kế contract tạo message queue. Xác định retention, throughput profile, producer/consumer identities, encryption, DLQ và quota. Giữ nguyên identity/policy/operation semantics.

### Bài tập B — Tạo request cho bucket

Thiết kế contract tạo object storage bucket. Thêm data classification, public access prohibition, lifecycle/retention, encryption profile và workload access binding. Viết negative tests cho public ACL và cross-team access.

### Bài tập C — So sánh sync và async

Chọn một thao tác có thể hoàn thành nhanh và một thao tác provisioning dài. Quyết định khi nào dùng synchronous response và khi nào trả 202 operation. Nêu timeout, idempotency và retry implications.

### Bài tập D — Thiết kế version migration

Giả sử resource profile cũ bị deprecated. Viết deprecation notice, migration path, compatibility window và test đảm bảo operation đang chạy không bị hỏng.

### Bài tập E — Đánh giá UX của form

Cho một developer mới xem form request. Đo thời gian hoàn thành, field bị hiểu nhầm, số lần cần trợ giúp và khả năng hiểu policy denial. Đề xuất cách giảm cognitive load mà không xóa guardrail.

### Câu hỏi phản tư

1. Field nào developer thực sự cần nhập và field nào platform có thể resolve?
2. Authorization được kiểm tra ở những boundary nào?
3. Khi policy engine unavailable, vì sao không được mặc định allow?
4. Idempotency key được scope và lưu trong bao lâu?
5. Provider timeout có thể tạo duplicate resource như thế nào?
6. Điều gì chứng minh resource đã READY?
7. Cancel request khác deprovision ra sao?
8. Error message nào có thể làm lộ thông tin team khác?
9. Portal, API và CLI có đang dùng cùng contract không?
10. Thay đổi schema nào sẽ breaking với client cũ?
11. Operation có đủ audit để support tìm nguyên nhân không?
12. Làm sao để developer hiểu lý do bị deny và bước tiếp theo?

## 35. Checklist bàn giao hợp đồng self-service

- [ ] User story có actor, need, resource và outcome.
- [ ] Scope/environment/quota của lab được xác định.
- [ ] Field được phân loại theo user input, identity, catalog, policy, provider và secret.
- [ ] Schema có required/optional, types, enum, range, format và additional-field behavior.
- [ ] Defaults được xác định, có owner và hiển thị trong resolved request.
- [ ] Identity được lấy từ verified token/provider.
- [ ] Authorization gắn action, service, team, environment và resource type.
- [ ] Deny-by-default áp dụng khi identity/context/policy không xác minh được.
- [ ] Quota và policy được kiểm tra phía server trước provisioning.
- [ ] Approval không thể tự khai báo trong request body.
- [ ] Secret value không nằm trong request/response/log.
- [ ] Workload identity binding có scope tối thiểu.
- [ ] API contract phân biệt request và asynchronous operation.
- [ ] Idempotency key, fingerprint và retention window được định nghĩa.
- [ ] Retry behavior có backoff và provider reconciliation.
- [ ] Operation state machine có transition/terminal states rõ.
- [ ] Error contract có stable code, field, remediation và correlation ID.
- [ ] Readiness criteria có evidence từ provider, network, identity và connectivity.
- [ ] READY không dựa duy nhất vào provider create success.
- [ ] Portal/API/CLI/GitOps có semantics nhất quán.
- [ ] Versioning/deprecation có compatibility window.
- [ ] Partial failure/cancellation/compensation được mô tả.
- [ ] Rate limits, concurrency và cost guardrails được xác định.
- [ ] Audit record nối actor, request, decision, operation, resource và readiness.
- [ ] Positive/negative/concurrency/partial-failure tests được chạy.
- [ ] Handoff có owner, support path và known limitations.

### Handoff record

Tóm tắt khi chuyển contract cho implementation owner:

- API/schema version và link tới contract.
- Supported resource profiles và environment.
- Identity/authorization matrix và policy owner.
- Operation state machine, retry/idempotency rules.
- Readiness checklist và evidence sources.
- Error code catalog và support/escalation owner.
- Acceptance test results.
- Known limitations, capability chưa được hỗ trợ và follow-up owner.

Không ghi secret, access token hoặc raw provider credentials vào handoff.

## 36. Kết luận

Bài lab **“Thiết kế hợp đồng tự phục vụ với đầu vào, quyền và tiêu chí sẵn sàng”** đưa một yêu cầu tưởng như đơn giản — tạo database cho service — thành một contract có thể kiểm tra từ đầu tới cuối. Developer chỉ cần khai báo nhu cầu thuộc phạm vi của họ. Platform resolve identity, ownership và defaults; validate schema; authorize action/resource/environment; evaluate quota và policy; sau đó mới tạo operation cho provisioning broker thực thi.

Một contract tốt không kết thúc ở HTTP 202 hay provider trả create success. Nó định nghĩa idempotency để retry không tạo tài nguyên trùng, state machine để client biết operation đang ở đâu, error code để developer sửa đúng vấn đề và readiness criteria để chỉ báo READY khi database, network, identity binding, connectivity, policy và audit đều đạt. Khi có partial failure, contract phải ghi nhận side effects và chỉ rõ compensation/reconciliation.

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, cùng semantics phải được giữ qua portal, API, CLI và GitOps. Developer cần nhìn thấy field nào bắt buộc, quyền nào đang được dùng, profile nào được phép, vì sao request bị từ chối và ai sở hữu bước tiếp theo. Platform team cần schema/version, policy, operation, audit và readiness evidence có thể vận hành được.

**Hợp đồng self-service tốt làm rõ đầu vào, giới hạn quyền và định nghĩa bằng chứng sẵn sàng.** Khi ba phần này nhất quán, developer có thể tự phục vụ trong phạm vi được cấp, còn platform có thể thực thi request an toàn, lặp lại và truy vết được.

