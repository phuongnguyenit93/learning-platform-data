# Thiết kế hợp đồng tự phục vụ với đầu vào, quyền và tiêu chí sẵn sàng

Internal Developer Platform (IDP) giúp developer yêu cầu tài nguyên và capability qua portal, CLI hoặc API. Để self-service an toàn và dễ dùng, mỗi capability cần một hợp đồng rõ ràng: người dùng gửi thông tin gì, hệ thống xác minh điều gì, ai có quyền thực hiện, policy nào được áp dụng và khi nào kết quả được xem là sẵn sàng.

Trong bài lab này, bạn sẽ thiết kế hợp đồng self-service cho một capability cụ thể: tạo database staging cho một service. Bài tập đi từ request schema tới authorization, policy/quota, workflow bất đồng bộ, readiness checks, audit và kiểm thử. Kết quả là một contract mà developer có thể hiểu, platform team có thể triển khai và các hệ thống khác có thể tích hợp mà không phải dựa vào trao đổi thủ công.

Lab thuộc module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, tập trung vào cách thiết kế service catalog, self-service API, policy guardrail và quy trình vận hành nền tảng. Các ví dụ sử dụng tên và giá trị giả lập; khi áp dụng thực tế, cần thay bằng service catalog, identity provider, policy engine và resource provider của tổ chức.

## 1. Mục tiêu thực hành

Sau khi hoàn thành, bạn có thể:

- Xác định ranh giới và consumer của một self-service capability.
- Viết request contract với input rõ ràng, kiểu dữ liệu, enum, default và validation.
- Phân biệt dữ liệu do requester cung cấp với dữ liệu hệ thống phải suy ra từ identity/catalog.
- Thiết kế authorization theo actor, owner team, service, environment và action.
- Áp dụng policy về quota, network exposure, backup, TTL và cost.
- Xác định readiness criteria có thể kiểm tra được.
- Thiết kế API bất đồng bộ với request ID, trạng thái, idempotency và error contract.
- Lưu audit evidence cho request, approval, provisioning và cleanup.
- Xây dựng test matrix bao phủ happy path, policy denial, permission denial và failure recovery.
- Đánh giá contract bằng acceptance criteria trước khi đưa vào golden path.

## 2. Bối cảnh và bài toán

Một nhóm phát triển có service `invoice-api` và cần database staging để chạy integration test. Quy trình hiện tại gồm gửi ticket, chờ platform operator hỏi lại kích thước database, xác nhận owner, kiểm tra quota, tạo database trên provider, cấu hình network và gửi connection details qua kênh hỗ trợ.

Quy trình này có nhiều điểm dễ lỗi:

- Request thiếu service ID hoặc environment nên operator phải hỏi lại.
- Người yêu cầu tự nhập owner team, dẫn tới metadata không khớp service catalog.
- Không có kiểm tra quyền trước khi tạo tài nguyên.
- Một request retry có thể tạo hai database.
- Quota và budget chỉ được kiểm tra sau khi provider đã tạo resource.
- API trả `success` khi resource đã tồn tại nhưng chưa thể kết nối.
- Secret được gửi qua ticket hoặc chat.
- Không có TTL và cleanup owner cho database staging.
- Khi provisioning thất bại giữa chừng, không rõ resource nào cần rollback.

Mục tiêu là thay chuỗi thao tác này bằng một self-service contract. Developer gửi một request có cấu trúc; IDP kiểm tra identity, service ownership, policy và quota; workflow tạo database, cấu hình network/secret integration, kiểm tra kết nối và chỉ đánh dấu `ready` khi các điều kiện bắt buộc đạt.

### 2.1. Phạm vi lab

Trong lab, database provider được xem là một dịch vụ giả lập có API tạo database. Bạn thiết kế contract và mô tả cách tích hợp. Không cần kết nối cloud thật hoặc tạo tài nguyên production.

**Trong phạm vi:** request/response, schema, authorization, policy, quota, workflow state, readiness, audit, error handling và test.

**Ngoài phạm vi:** triển khai database engine, thiết lập mạng thực, tạo credential thật hoặc phát hành production API.

## 3. Chuẩn bị môi trường và giả định

Bạn cần hiểu cơ bản REST API, JSON/YAML, identity, service catalog và resource provisioning. Chuẩn bị một workspace lab hoặc tài liệu để lưu các đầu ra sau:

1. Problem statement và consumer map.
2. Request schema và response contract.
3. Authorization matrix và policy rules.
4. Readiness checklist.
5. Workflow state machine.
6. Audit/error model.
7. Test matrix và acceptance criteria.

Sử dụng các giả định sau cho bài tập:

| Thành phần | Giá trị giả định |
|---|---|
| Service | `invoice-api` |
| Owner team | `team-finance` |
| Environment | `staging` |
| Database engine | `postgresql` |
| Default tier | `small` |
| Default storage | 20 GiB |
| Maximum staging storage | 100 GiB |
| Default TTL | 7 ngày |
| Maximum TTL | 30 ngày |
| Network exposure | Private only |
| Backup profile | `staging-basic` |
| API version | `v1` |

Các giới hạn này chỉ là dữ liệu của lab. Một tổ chức thực tế cần lấy quota, tier, region và retention từ policy/catalog có thẩm quyền.

### 3.1. Vai trò trong tình huống

| Vai trò | Nhiệm vụ |
|---|---|
| Developer/requester | Gửi yêu cầu database cho service mình được phép quản lý |
| Service owner | Xác nhận nhu cầu và chịu trách nhiệm sử dụng tài nguyên |
| Platform API | Nhận request, xác thực, điều phối workflow và trả trạng thái |
| Policy engine | Đánh giá quyền, quota, tier, environment và guardrail |
| Provisioning worker | Gọi provider và cấu hình tài nguyên |
| Platform operator | Xử lý exception hoặc lỗi cần can thiệp |
| Auditor | Truy xuất bằng chứng về quyết định và hành động |

## 4. Bước 1 — Xác định ranh giới của contract

Trước khi thiết kế JSON schema, hãy xác định consumer và trách nhiệm của API.

**Capability:** `database-provisioning`.

**Consumer chính:** developer hoặc automation identity được phép yêu cầu database staging cho một service đã đăng ký trong catalog.

**Kết quả đầu ra:** một database instance có định danh, endpoint reference, trạng thái readiness và thông tin vận hành không chứa secret.

**System of record:** service catalog giữ owner/service metadata; identity provider xác thực actor; policy engine quyết định quyền và giới hạn; provisioning service lưu resource/request state.

### 4.1. Contract phải nói rõ điều gì thuộc trách nhiệm của API

API chịu trách nhiệm:

- Kiểm tra request syntax và semantic constraints.
- Xác minh actor và scope quyền.
- Tra cứu service owner và environment từ catalog.
- Đánh giá policy, quota và budget guardrail.
- Tạo workflow request và thực hiện provisioning.
- Cung cấp trạng thái, error code và correlation ID.
- Ghi audit event và hỗ trợ truy vết.
- Chỉ trả trạng thái `ready` sau khi readiness checks đạt.

API không nên cho client tự quyết định owner team, trạng thái policy approval hoặc provider credential. Các dữ liệu đó phải được xác minh từ nguồn tin cậy.

### 4.2. Xác định các operation

Một contract tối thiểu có thể gồm:

| Operation | Method/path | Mục đích |
|---|---|---|
| Create request | `POST /v1/database-instances` | Gửi yêu cầu tạo database |
| Read request | `GET /v1/requests/{requestId}` | Theo dõi workflow request |
| Read instance | `GET /v1/database-instances/{instanceId}` | Xem metadata và readiness của database |
| Delete request | `DELETE /v1/database-instances/{instanceId}` | Yêu cầu cleanup database theo policy |

Nếu workflow có thể mất nhiều phút, `POST` nên trả `202 Accepted` cùng request ID và URL trạng thái. Không giữ kết nối HTTP mở cho tới khi provider hoàn tất.

## 5. Bước 2 — Phân loại input: requester cung cấp và hệ thống suy ra

Một contract tốt chỉ yêu cầu developer cung cấp thông tin họ thực sự biết và có quyền quyết định.

| Field | Nguồn | Có cho client gửi? | Lý do |
|---|---|---|---|
| `serviceId` | Service catalog | Có | Chọn service đích; server phải xác minh tồn tại và ownership |
| `environment` | Requester/policy | Có | Chọn environment trong danh sách được phép |
| `engine` | Catalog capability/policy | Có hoặc default | Chọn engine được hỗ trợ |
| `tier` | Requester/policy | Có hoặc default | Chọn profile tài nguyên |
| `storageGiB` | Requester/policy | Có hoặc default | Nhu cầu dung lượng có giới hạn |
| `region` | Policy/provider availability | Thường không hoặc chỉ chọn từ allowlist | Không cho phép region tùy ý |
| `networkExposure` | Policy | Có enum hẹp hoặc server default | Lab chỉ cho `private` |
| `backupProfile` | Policy/service profile | Thường do server chọn | Tránh requester tắt kiểm soát bắt buộc |
| `ttlDays` | Requester/policy | Có với giới hạn | Quản lý vòng đời staging resource |
| `ownerTeam` | Identity/catalog | Không | Server lấy từ service record |
| `requesterId` | Identity token | Không | Lấy từ authenticated principal |
| `costCenter` | Service catalog | Không | Tránh tự gán chi phí sang cost center khác |
| `providerAccount` | Provisioning control plane | Không | Chi tiết hạ tầng nội bộ |
| `status` | Workflow | Không | Trạng thái do server quản lý |

### 5.1. Tránh tin dữ liệu ownership do client tự khai

Nếu request body cho phép `ownerTeam: "team-admin"`, requester có thể cố gắng gán resource vào team khác. Server cần lấy actor từ token, tra cứu service trong catalog và xác định owner hiện hành. Client chỉ được chọn `serviceId`; quyền sử dụng service đó được policy engine xác minh.

### 5.2. Default phải được công bố

Nếu bỏ `tier`, API có thể dùng `small`. Nếu bỏ `ttlDays`, staging database có thể dùng 7 ngày. Default phải xuất hiện trong API documentation và response metadata để người dùng hiểu hệ thống đã áp dụng gì.

### 5.3. Không dùng default để che giấu quyết định quan trọng

Các field ảnh hưởng dữ liệu, exposure, region hoặc chi phí lớn có thể cần lựa chọn rõ ràng hoặc approval. Nếu một default có thể làm thay đổi risk profile, cần giải thích và hiển thị trong kết quả.

## 6. Bước 3 — Thiết kế request schema

Request schema xác định field bắt buộc, kiểu dữ liệu, giới hạn, enum và field không được phép. Ví dụ dưới đây dùng JSON Schema Draft 2020-12.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://idp.example.internal/schemas/database-provision-request-v1.json",
  "title": "DatabaseProvisionRequest",
  "type": "object",
  "additionalProperties": false,
  "required": ["serviceId", "environment"],
  "properties": {
    "serviceId": {
      "type": "string",
      "pattern": "^[a-z][a-z0-9-]{2,62}$",
      "description": "Service ID đã đăng ký trong service catalog"
    },
    "environment": {
      "type": "string",
      "enum": ["development", "staging"]
    },
    "engine": {
      "type": "string",
      "enum": ["postgresql"],
      "default": "postgresql"
    },
    "tier": {
      "type": "string",
      "enum": ["small", "medium"],
      "default": "small"
    },
    "storageGiB": {
      "type": "integer",
      "minimum": 10,
      "maximum": 100,
      "default": 20
    },
    "networkExposure": {
      "type": "string",
      "const": "private",
      "default": "private"
    },
    "ttlDays": {
      "type": "integer",
      "minimum": 1,
      "maximum": 30,
      "default": 7
    },
    "purpose": {
      "type": "string",
      "minLength": 10,
      "maxLength": 240
    }
  }
}
```

Schema này kiểm tra cấu trúc và một số ràng buộc cơ bản. Nó chưa xác minh service tồn tại, requester có quyền, quota còn đủ hoặc tier có sẵn ở region. Các kiểm tra đó cần thực hiện ở application/policy layer.

### 6.1. Vì sao dùng `additionalProperties: false`?

Field lạ như `ownerTeam`, `providerAccount` hoặc `admin` sẽ bị từ chối thay vì bị bỏ qua âm thầm. Điều này giúp phát hiện client gửi nhầm field hoặc cố truyền dữ liệu vượt contract. Nếu API cần mở rộng, hãy version hóa và thêm field có chủ đích.

### 6.2. Validation nhiều lớp

| Lớp | Kiểm tra | Ví dụ lỗi |
|---|---|---|
| Syntax | JSON hợp lệ, content type đúng | `INVALID_JSON` |
| Schema | Required, type, enum, min/max, unknown field | `SCHEMA_VALIDATION_FAILED` |
| Semantic | Quan hệ giữa các field và service | Service không hỗ trợ engine đã chọn |
| Identity | Token hợp lệ, actor active | `UNAUTHENTICATED` |
| Authorization | Actor được phép action trên service/environment | `FORBIDDEN` |
| Policy | Quota, region, exposure, TTL, data rule | `POLICY_DENIED` |
| Provider capability | Engine/tier/region có sẵn | `CAPACITY_UNAVAILABLE` |
| Readiness | Tài nguyên và tích hợp đã hoạt động | `READINESS_CHECK_FAILED` |

### 6.3. Không kiểm tra mọi thứ ở form UI

Portal có thể hỗ trợ validation sớm để cải thiện UX, nhưng API phải tự kiểm tra lại. Client-side validation không phải ranh giới bảo mật vì caller có thể gọi API trực tiếp.

## 7. Bước 4 — Thiết kế response contract

API tạo request nên trả về một resource theo dõi, không khẳng định database đã sẵn sàng ngay lập tức.

Ví dụ response khi request được tiếp nhận:

```json
{
  "requestId": "dbr-01J9M7K2Q4",
  "status": "validating",
  "serviceId": "invoice-api",
  "environment": "staging",
  "acceptedAt": "2026-12-01T09:00:00Z",
  "statusUrl": "/v1/requests/dbr-01J9M7K2Q4",
  "correlationId": "corr-7f83a1"
}
```

Khi hoàn tất, resource instance có thể trả metadata như:

```json
{
  "instanceId": "dbi-01J9M7M1A8",
  "requestId": "dbr-01J9M7K2Q4",
  "serviceId": "invoice-api",
  "environment": "staging",
  "engine": "postgresql",
  "tier": "small",
  "storageGiB": 20,
  "networkExposure": "private",
  "status": "ready",
  "readiness": {
    "providerResourceCreated": true,
    "networkConfigured": true,
    "secretReferenceAvailable": true,
    "connectionVerified": true
  },
  "expiresAt": "2026-12-08T09:00:00Z"
}
```

Không trả password, connection string chứa credential hoặc provider access token trong response. Có thể trả secret reference hoặc hướng dẫn truy cập qua secrets manager bằng identity được cấp.

### 7.1. Phân biệt accepted, provisioned và ready

- `accepted`: API đã xác nhận request và tạo workflow record.
- `provisioned`: provider đã tạo resource.
- `ready`: resource đã qua các readiness checks cần thiết.

Nếu client cần kết nối database ngay, chỉ trạng thái `ready` mới nên được xem là hoàn tất.

### 7.2. Status endpoint

Status response cần có `requestId`, `status`, `updatedAt`, `currentStep`, `retryable`, `error` nếu có và liên kết tới resource khi được tạo. Không tiết lộ log nội bộ hoặc credential qua status API.

## 8. Bước 5 — Thiết kế API bất đồng bộ

Provisioning thường kéo dài hơn giới hạn thời gian của HTTP request. Dùng asynchronous request-reply pattern.

```mermaid
sequenceDiagram
    participant D as Developer
    participant P as IDP API
    participant I as Identity/Catalog
    participant E as Policy Engine
    participant W as Workflow Worker
    participant R as Resource Provider
    D->>P: POST /database-instances
    P->>I: Resolve actor and service owner
    I-->>P: Principal and service metadata
    P->>E: Authorize and evaluate policy
    E-->>P: Allow / deny / approval required
    P-->>D: 202 Accepted + requestId + statusUrl
    P->>W: Enqueue provisioning request
    W->>R: Create database
    R-->>W: Provider resource ID
    W->>R: Configure network and validate connection
    W-->>P: Update readiness and workflow state
    D->>P: GET statusUrl
    P-->>D: Current status and readiness
```

### 8.1. `202 Accepted` không có nghĩa đã tạo xong

Response 202 chỉ cho biết request đã được tiếp nhận. API nên trả `Location` hoặc `statusUrl` để caller poll hoặc đăng ký callback theo khả năng của platform. Documentation cần mô tả polling interval và giới hạn request.

### 8.2. Idempotency key

Client gửi `Idempotency-Key` duy nhất cho một thao tác tạo. Nếu request bị timeout và client retry cùng key với cùng payload, server trả lại request hiện có thay vì tạo database mới.

Nếu cùng key nhưng payload khác, trả conflict như `IDEMPOTENCY_KEY_REUSED`. Idempotency record cần có retention phù hợp với thời gian retry và audit.

### 8.3. Concurrency và duplicate request

Ngoài idempotency key, có thể cần constraint chống tạo nhiều instance cho cùng service/environment nếu policy yêu cầu. Không áp dụng unique constraint này một cách cứng nếu service hợp lệ cần nhiều database. Quy tắc phải được định nghĩa trong capability policy.

### 8.4. Timeout và retry

Retry chỉ phù hợp với lỗi transient và operation idempotent. Lỗi schema, authorization hoặc policy denial không được retry tự động. Worker cần backoff, retry limit và trạng thái cuối rõ ràng.

## 9. Bước 6 — Thiết kế identity và authorization

Authentication trả lời “ai đang gọi API?”. Authorization trả lời “actor đó được phép thực hiện action nào trên resource nào trong điều kiện nào?”. Hai bước phải được tách rõ.

### 9.1. Nguồn identity

Ví dụ, developer đăng nhập qua OIDC và gọi API bằng access token. API xác minh issuer, audience, signature, expiry và subject. Actor ID được lấy từ token; không tin `requesterId` do body gửi.

Với automation, dùng workload identity/service principal riêng có owner và scope. Không dùng token cá nhân của developer trong CI pipeline hoặc template.

### 9.2. Quyết định authorization

Authorization có thể kết hợp RBAC và ABAC:

- Role: developer, service owner, platform operator, auditor.
- Subject: user hoặc workload identity.
- Resource: service ID, database instance, environment.
- Action: `database.create`, `database.read`, `database.delete`.
- Attributes: team membership, service ownership, environment, criticality, approval state.

Ví dụ policy matrix:

| Actor | Resource scope | Action | Kết quả dự kiến |
|---|---|---|---|
| Developer thuộc owner team | Service được sở hữu, staging | Create/read | Allow nếu quota và policy đạt |
| Developer không thuộc owner team | Service của team khác | Create/read | Deny |
| Service automation identity | Service được bind, staging | Create | Allow trong scope binding |
| Service owner | Database của service | Read/delete | Allow theo policy và confirmation |
| Platform operator | Resource thuộc platform scope | Diagnose/reconcile | Allow có audit |
| Auditor | Audit metadata | Read audit | Allow, không có quyền mutate |
| Bất kỳ actor nào | Production database qua endpoint lab | Create | Deny vì endpoint lab chỉ hỗ trợ non-production |

### 9.3. Server-side owner resolution

Luồng authorization:

1. Xác thực token và lấy actor ID.
2. Tra cứu membership/role từ identity source.
3. Tra cứu `serviceId` trong service catalog.
4. Lấy owner team, lifecycle state và environment eligibility.
5. Kiểm tra actor có quan hệ hợp lệ với owner team/service.
6. Đánh giá action và attributes bằng policy engine.
7. Ghi quyết định và reason code vào audit.

Không dùng `ownerTeam` từ request body làm bằng chứng quyền. Không để client truyền `approved: true` để bỏ qua approval.

### 9.4. Default deny và least privilege

Nếu identity hoặc catalog không xác định được owner, từ chối request an toàn và trả lỗi có thể hành động. Quyền create database không tự động bao gồm quyền đọc mọi secret, truy cập production hoặc xóa resource của team khác.

## 10. Bước 7 — Xác định policy và guardrail

Policy quyết định request có phù hợp với quy tắc tổ chức và năng lực hiện có hay không. Validation schema chỉ kiểm tra input có hình dạng hợp lệ; policy đánh giá liệu yêu cầu đó có được phép trong ngữ cảnh hiện tại.

| Policy | Điều kiện ví dụ | Hành vi |
|---|---|---|
| Environment | Chỉ `development` và `staging` trong lab | Từ chối `production` |
| Engine | Chỉ PostgreSQL được hỗ trợ | Từ chối engine ngoài allowlist |
| Tier | `small` hoặc `medium` | Từ chối tier không có trong catalog |
| Storage | Tối đa 100 GiB cho staging | Từ chối nếu vượt limit |
| TTL | 1-30 ngày, default 7 | Từ chối hoặc yêu cầu approval khi vượt policy |
| Network | Private only | Không cho public exposure |
| Backup | Dùng profile `staging-basic` | Không cho bỏ backup policy bắt buộc |
| Quota | Team còn đủ allocation | Deny hoặc route tới quota exception workflow |
| Budget | Forecast không vượt guardrail | Yêu cầu budget approval nếu vượt ngưỡng |
| Lifecycle | Service đang active | Từ chối service retired/suspended |

### 10.1. Policy decision cần có giải thích

Policy engine nên trả decision như `allow`, `deny` hoặc `approval_required`, kèm policy ID/version và reason code. Ví dụ `QUOTA_EXCEEDED` tốt hơn thông báo chung “Request failed”. Không trả chi tiết nội bộ nhạy cảm cho người dùng không có quyền.

### 10.2. Approval là một bước riêng

Nếu request cần approval, tạo workflow chờ approver phù hợp. Sau khi được duyệt, đánh giá lại policy và quota trước khi provision vì điều kiện có thể đã thay đổi. Approval cũ không nên tự động bỏ qua các policy mới.

### 10.3. Quota reservation

Để tránh hai request đồng thời cùng tiêu thụ phần quota cuối cùng, cần reserve capacity/quota atomically hoặc dùng cơ chế reservation có expiry. Khi provisioning thất bại, giải phóng reservation. Khi thành công, chuyển reservation thành allocation thực tế.

### 10.4. Policy versioning

Ghi policy version được dùng để quyết định request. Nếu policy thay đổi giữa lúc submit và apply, workflow cần xác định có phải re-evaluate trước khi tiếp tục hay không.

## 11. Bước 8 — Định nghĩa readiness criteria

Một resource chỉ nên được đánh dấu `ready` khi đáp ứng điều kiện sử dụng của consumer. Provider trả về resource ID chưa đủ.

Readiness checklist cho database staging:

| Điều kiện | Cách xác minh | Nếu không đạt |
|---|---|---|
| Provider resource exists | Query provider theo resource ID | Retry hoặc fail provisioning |
| Resource state healthy | Provider health/status API | Chờ hoặc chuyển failed |
| Network configured | Kiểm tra private endpoint/rule | Retry cấu hình hoặc escalate |
| Identity binding ready | Xác minh service identity được cấp quyền | Không đánh dấu ready |
| Secret reference available | Xác minh reference/lease tồn tại, không đọc secret ra log | Retry hoặc fail |
| Connection verified | Thực hiện authenticated connection test | Retry có giới hạn |
| Backup profile attached | Kiểm tra policy/configuration theo tier | Chặn readiness nếu bắt buộc |
| Catalog metadata updated | Resource liên kết đúng service/owner/environment | Reconcile trước khi hoàn tất |
| Expiry/TTL recorded | Có thời điểm hết hạn và cleanup owner | Chặn staging readiness |
| Audit complete | Request, policy decision và provider resource được liên kết | Retry event delivery hoặc báo lỗi theo policy |

### 11.1. Readiness khác liveness

Liveness thường cho biết process còn hoạt động. Readiness cho biết service hoặc resource có thể phục vụ nhu cầu. Database provider có thể báo instance running nhưng client vẫn chưa kết nối được vì network rule hoặc identity chưa sẵn sàng.

### 11.2. Readiness theo profile

Development database có thể không cần backup tương đương production, nhưng vẫn cần owner, TTL, access control và cleanup. Không dùng một checklist production critical cho mọi resource; hãy gắn điều kiện với environment và service tier.

### 11.3. Readiness evidence

Mỗi check nên lưu `checkId`, thời điểm, kết quả, version và reference tới log/measurement an toàn. Tránh lưu password hoặc raw connection string trong evidence.

## 12. Bước 9 — Thiết kế workflow state machine

Workflow cần thể hiện trạng thái trung thực và hỗ trợ failure recovery.

```mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> Validating
    Validating --> Rejected: schema/identity/policy denied
    Validating --> PendingApproval: approval required
    Validating --> Provisioning: policy allow
    PendingApproval --> Rejected: rejected
    PendingApproval --> Validating: approved, re-evaluate
    Provisioning --> Configuring: provider resource created
    Provisioning --> Failed: terminal provider error
    Configuring --> Verifying: network/identity/secret configured
    Configuring --> Failed: configuration failed
    Verifying --> Ready: all readiness checks pass
    Verifying --> Failed: checks exhausted
    Failed --> Provisioning: safe retry/reconcile
    Ready --> Deleting: delete approved
    Deleting --> Deleted: cleanup verified
    Deleting --> CleanupPending: cleanup incomplete
    CleanupPending --> Deleting: retry cleanup
    Rejected --> [*]
    Deleted --> [*]
```

Các trạng thái nên có ý nghĩa rõ:

| State | Ý nghĩa |
|---|---|
| `submitted` | Request đã được tiếp nhận |
| `validating` | Kiểm tra schema, identity, catalog và policy |
| `pending_approval` | Đang chờ quyết định có thẩm quyền |
| `provisioning` | Đang tạo resource ở provider |
| `configuring` | Đang cấu hình network, identity và secret reference |
| `verifying` | Đang chạy readiness checks |
| `ready` | Có thể sử dụng theo contract |
| `rejected` | Bị từ chối bởi validation/authorization/policy/approval |
| `failed` | Workflow không thể tiếp tục tự động |
| `deleting` | Đang cleanup resource |
| `cleanup_pending` | Cleanup chưa hoàn tất và cần retry/escalation |
| `deleted` | Resource đã được thu hồi và xác minh |

Không chuyển từ `provisioning` thẳng sang `ready` chỉ vì provider trả resource ID. Không coi `cleanup_pending` là `deleted`.

## 13. Bước 10 — Thiết kế error contract

Error response cần ổn định, có thể xử lý bằng máy và đủ thông tin để developer biết bước tiếp theo.

Ví dụ:

```json
{
  "error": {
    "code": "QUOTA_EXCEEDED",
    "message": "Team quota không đủ cho cấu hình được yêu cầu.",
    "retryable": false,
    "requestId": "dbr-01J9M7K2Q4",
    "correlationId": "corr-7f83a1",
    "details": [
      {
        "field": "storageGiB",
        "reason": "Requested 80 GiB; available allocation is 40 GiB."
      }
    ],
    "nextAction": "Giảm storageGiB hoặc gửi yêu cầu quota exception theo quy trình."
  }
}
```

### 13.1. Phân loại lỗi

| HTTP status | Error code ví dụ | Retry? | Hành động |
|---|---|---|---|
| 400 | `INVALID_JSON` | Không | Sửa request syntax |
| 401 | `UNAUTHENTICATED` | Sau khi xác thực lại | Lấy token hợp lệ |
| 403 | `FORBIDDEN` | Không | Kiểm tra service ownership/role |
| 404 | `SERVICE_NOT_FOUND` | Không | Kiểm tra service ID/catalog |
| 409 | `IDEMPOTENCY_KEY_REUSED` | Không với payload khác | Dùng key mới cho thao tác mới |
| 422 | `SCHEMA_VALIDATION_FAILED` | Không | Sửa field không hợp lệ |
| 429 | `RATE_LIMITED` | Có, theo Retry-After | Backoff |
| 503 | `CAPACITY_UNAVAILABLE` | Có thể | Thử lại sau hoặc chọn capacity được phép |
| 500 | `INTERNAL_ERROR` | Chỉ nếu contract cho phép | Dùng request ID để support điều tra |

### 13.2. Không rò rỉ thông tin nội bộ

Không trả stack trace, provider credential, internal hostname nhạy cảm hoặc policy implementation detail cho caller. Dùng correlation ID để operator tra cứu log có kiểm soát.

### 13.3. Phân biệt retryable và action required

Lỗi quota, permission hoặc schema cần người dùng thay đổi request/quyền; retry tự động không giải quyết được. Lỗi provider tạm thời có thể retry theo backoff. Contract phải phân biệt để tránh retry storm.

## 14. Bước 11 — Thiết kế audit contract

Audit cần trả lời ai yêu cầu, yêu cầu điều gì, policy nào được áp dụng, ai phê duyệt, hệ thống nào thực hiện và kết quả ra sao.

Một event minh họa:

```json
{
  "eventId": "aud-01J9M7N2",
  "eventType": "database.provisioning.started",
  "occurredAt": "2026-12-01T09:00:05Z",
  "requestId": "dbr-01J9M7K2Q4",
  "correlationId": "corr-7f83a1",
  "actor": {
    "type": "user",
    "id": "user-opaque-82"
  },
  "serviceId": "invoice-api",
  "ownerTeam": "team-finance",
  "environment": "staging",
  "action": "database.create",
  "policy": {
    "id": "staging-database-policy",
    "version": "12"
  },
  "decision": "allow",
  "resourceId": null
}
```

Audit events có thể gồm `request.submitted`, `authorization.denied`, `policy.evaluated`, `approval.granted`, `provisioning.started`, `resource.created`, `readiness.passed`, `provisioning.failed`, `resource.deleted` và `cleanup.verified`.

Không ghi password, token, private key hoặc raw secret. Nếu cần liên kết credential, lưu secret reference/lease ID thay vì giá trị bí mật. Audit storage cần có quyền ghi/đọc tách biệt và retention theo policy.

## 15. Bước 12 — Viết API contract tổng thể

Đoạn OpenAPI rút gọn dưới đây minh họa operation tạo request và đọc trạng thái. Schema chi tiết có thể được đặt trong `components/schemas` hoặc file JSON Schema riêng.

```yaml
openapi: 3.1.0
info:
  title: IDP Database Provisioning API
  version: 1.0.0
paths:
  /v1/database-instances:
    post:
      operationId: createDatabaseInstance
      summary: Request a staging database
      security:
        - oidc: [database:create]
      parameters:
        - name: Idempotency-Key
          in: header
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
              $ref: '#/components/schemas/DatabaseProvisionRequest'
      responses:
        '202':
          description: Request accepted for asynchronous processing
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProvisionRequestStatus'
        '400':
          description: Invalid request syntax
        '401':
          description: Authentication required
        '403':
          description: Actor is not authorized
        '409':
          description: Idempotency conflict
        '422':
          description: Request validation failed
        '429':
          description: Rate limit exceeded
        '503':
          description: Capacity temporarily unavailable
  /v1/requests/{requestId}:
    get:
      operationId: getProvisionRequest
      summary: Read provisioning request status
      security:
        - oidc: [database:read]
      parameters:
        - name: requestId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Current request state
        '403':
          description: Actor cannot read this request
        '404':
          description: Request not found
components:
  securitySchemes:
    oidc:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://identity.example.internal/authorize
          tokenUrl: https://identity.example.internal/token
          scopes:
            database:create: Create an eligible database
            database:read: Read eligible database metadata
  schemas:
    DatabaseProvisionRequest:
      type: object
      additionalProperties: false
      required: [serviceId, environment]
      properties:
        serviceId:
          type: string
        environment:
          type: string
          enum: [development, staging]
        tier:
          type: string
          enum: [small, medium]
          default: small
        storageGiB:
          type: integer
          minimum: 10
          maximum: 100
          default: 20
        ttlDays:
          type: integer
          minimum: 1
          maximum: 30
          default: 7
    ProvisionRequestStatus:
      type: object
      required: [requestId, status, statusUrl]
      properties:
        requestId:
          type: string
        status:
          type: string
        statusUrl:
          type: string
          format: uri-reference
```

Đây là contract minh họa cho lab; URL identity, scope và schema phải được thay bằng giá trị thật. OpenAPI mô tả giao diện công khai, còn policy engine và server-side validation vẫn phải thực thi các ràng buộc về ownership, quota và readiness.

## 16. Bước 13 — Thiết kế test matrix

Một contract chưa hoàn chỉnh nếu chỉ có happy path. Hãy kiểm tra input, authorization, policy, workflow, idempotency, readiness và cleanup.

| ID | Tình huống | Input/điều kiện | Kết quả mong đợi |
|---|---|---|---|
| T01 | Request hợp lệ | Owner team, staging, small, quota đủ | 202 và request ID |
| T02 | Thiếu service ID | Không có `serviceId` | 422 schema validation |
| T03 | Field không hỗ trợ | Gửi `ownerTeam` trong body | 422, unknown property |
| T04 | Storage ngoài giới hạn | `storageGiB=200` | 422 validation |
| T05 | Service không tồn tại | ID không có trong catalog | 404 |
| T06 | Actor không thuộc owner team | User team khác | 403 |
| T07 | Environment production | Request production qua lab API | Policy deny |
| T08 | Quota vượt | Team không còn allocation | Deny hoặc approval workflow theo policy |
| T09 | TTL quá dài | `ttlDays=45` | 422 hoặc policy denial theo contract |
| T10 | Retry cùng idempotency key | Cùng key, cùng payload | Trả lại cùng request/resource |
| T11 | Key dùng lại với payload khác | Cùng key, body khác | 409 conflict |
| T12 | Provider timeout | Provider tạm unavailable | Retry có backoff, không tạo duplicate |
| T13 | Network config thất bại | Resource đã tạo nhưng chưa private reachable | Không đánh dấu ready; cleanup/reconcile |
| T14 | Connection check thất bại | DB running nhưng auth/network sai | `verifying` rồi failed hoặc retry bounded |
| T15 | Secret reference thiếu | Identity/secret binding chưa sẵn sàng | Không trả ready |
| T16 | Status request trái quyền | Actor không thuộc service scope | 403 |
| T17 | Cleanup thất bại | Provider delete timeout | `cleanup_pending`, retry và alert |
| T18 | Expiry reached | TTL hết hạn | Cleanup workflow và audit |
| T19 | Catalog owner thay đổi | Owner đổi giữa submit và apply | Revalidate authorization |
| T20 | Policy version thay đổi | Rule chặt hơn trước khi provision | Re-evaluate theo policy hiện hành |

### 16.1. Kiểm thử contract tự động

Có thể dùng schema validation trong unit test, API contract test với mock server và integration test trên sandbox. Test nên kiểm tra status code, error code, response schema và không có secret trong response/log.

### 16.2. Kiểm thử state transition

Xác nhận chỉ các transition hợp lệ được phép. Ví dụ `ready` không thể chuyển ngược về `provisioning`; resource đã `deleted` không thể được đọc như còn hoạt động. Nếu cần recreate, phải tạo request/instance mới.

### 16.3. Kiểm thử failure injection

Giả lập timeout sau khi provider tạo resource nhưng trước khi worker nhận response. Workflow cần reconcile theo provider idempotency key hoặc resource tag để tránh tạo bản thứ hai.

## 17. Bước 14 — Thực hành thiết kế policy decision

Viết policy decision table cho capability. Một request chỉ được phép provision khi tất cả điều kiện bắt buộc đạt.

Ví dụ logic khái niệm:

```text
ALLOW database.create WHEN
  actor.is_authenticated
  AND actor.is_active
  AND actor.belongs_to(service.owner_team)
  AND service.lifecycle == "active"
  AND request.environment IN ["development", "staging"]
  AND request.engine IN service.allowed_engines
  AND request.tier IN policy.allowed_tiers
  AND request.storageGiB <= policy.max_storage_gib
  AND request.ttlDays <= policy.max_ttl_days
  AND request.networkExposure == "private"
  AND quota.reservation_succeeded
  AND budget.guardrail_passed
```

Nếu một điều kiện thất bại, trả reason code cụ thể. Nếu policy yêu cầu approval, trạng thái phải là `approval_required` và workflow định tuyến tới approver; không được xem approval là allow vô điều kiện. Sau approval, re-evaluate các điều kiện có thể thay đổi như quota, owner và policy version.

### 17.1. Tách deny khỏi approval required

`DENY` nghĩa là request không được phép trong điều kiện hiện tại. `APPROVAL_REQUIRED` nghĩa là policy cho phép xem xét ngoại lệ bởi người có thẩm quyền. Không dùng approval để vượt qua ranh giới non-waivable như environment không được hỗ trợ trong lab.

### 17.2. Kiểm tra quota đồng thời

Hai request có thể cùng đọc quota còn 20 GiB rồi mỗi request xin 15 GiB. Nếu không reserve atomically, tổng allocation vượt quota. Thiết kế reservation phải có transaction hoặc cơ chế đồng bộ tương đương.

## 18. Bước 15 — Viết acceptance criteria

Acceptance criteria mô tả bằng chứng để biết contract đã sẵn sàng cho consumer. Dùng Given/When/Then để làm rõ hành vi.

**AC1 — Request hợp lệ**

- Given requester đã xác thực và thuộc owner team của `invoice-api`.
- And service đang active, quota đủ và policy cho phép staging.
- When requester gửi request với schema hợp lệ và idempotency key mới.
- Then API trả 202, request ID và status URL; workflow bắt đầu xử lý.

**AC2 — Request thiếu quyền**

- Given requester không thuộc owner team và không có entitlement phù hợp.
- When requester tạo database cho `invoice-api`.
- Then API trả 403 với error code ổn định; không tạo provider resource và có audit denial event.

**AC3 — Policy không cho phép production**

- Given endpoint lab chỉ hỗ trợ development/staging.
- When request chọn `production`.
- Then request bị từ chối trước khi gọi provider.

**AC4 — Retry không tạo duplicate**

- Given request đã được tiếp nhận với idempotency key K.
- When client retry cùng payload và key K.
- Then API trả lại cùng request ID và chỉ có một resource được tạo.

**AC5 — Readiness thực sự đạt**

- Given provider đã tạo database nhưng network chưa cấu hình xong.
- When client đọc status.
- Then trạng thái chưa phải `ready` và readiness report chỉ ra check còn thiếu.

**AC6 — Secret không bị lộ**

- Given database đã sẵn sàng.
- When API trả instance metadata hoặc ghi audit.
- Then response/audit chỉ chứa secret reference, không chứa password/token.

**AC7 — Cleanup được xác minh**

- Given TTL staging đã hết hoặc owner yêu cầu delete hợp lệ.
- When cleanup workflow hoàn tất.
- Then provider resource đã bị thu hồi, catalog cập nhật trạng thái và audit có bằng chứng xác minh.

## 19. Bước 16 — Kiểm tra tính nhất quán giữa các lớp

Contract cần nhất quán giữa portal, API, policy engine, workflow và catalog. Một field có tên giống nhau nhưng ý nghĩa khác nhau sẽ tạo lỗi khó phát hiện.

| Thành phần | Cần thống nhất |
|---|---|
| Portal form | Field, default, enum, validation message |
| API schema | Required, type, constraints và version |
| Policy engine | Attribute names, owner source, environment và limit |
| Workflow | Request ID, state, retry, timeout và approval |
| Provider adapter | Mapping tier/region/storage và error translation |
| Service catalog | Service ID, owner, environment, resource relation |
| Cost system | Cost center, resource tag, quota và allocation |
| Audit | Actor, action, policy version, resource ID và result |

### 19.1. Contract versioning

Thay đổi thêm optional field có thể tương thích nếu client cũ bỏ qua được. Thay đổi enum, required field hoặc semantics có thể breaking. Cần version API/schema và thông báo deprecation/migration.

### 19.2. Không để UI là nguồn chân lý

Portal có thể render form từ schema, nhưng backend là nơi thực thi validation và authorization. CLI hoặc automation client phải nhận cùng contract và policy behavior.

### 19.3. Error semantics ổn định

Portal có thể diễn giải error code thành hướng dẫn tiếng Việt, CLI có thể hiển thị gợi ý và automation có thể quyết định retry dựa trên `retryable`. Vì vậy error code không nên thay đổi tùy ý giữa các client.

## 20. Bước 17 — Mô phỏng một request đầu cuối

Giả sử Alice thuộc `team-finance`, là contributor của `invoice-api` và gửi request staging database với `tier=small`, `storageGiB=20`, `ttlDays=7`.

1. Portal lấy service ID từ catalog và gửi request tới API.
2. API xác thực OIDC token và lấy actor ID từ subject.
3. API tra cứu service record, xác định owner team là `team-finance`.
4. Authorization xác nhận Alice có quyền `database.create` trong staging.
5. Schema validation xác nhận field và giới hạn hợp lệ.
6. Policy engine kiểm tra engine, tier, storage, private network, TTL và lifecycle.
7. Quota service reserve allocation 20 GiB cho request.
8. API tạo request record, audit event và trả 202.
9. Worker gọi provider với idempotency token riêng cho provider operation.
10. Provider tạo database; worker lưu provider resource ID.
11. Worker cấu hình private network, workload identity và secret reference.
12. Readiness worker xác minh provider health và thực hiện connection test.
13. Catalog cập nhật resource relation và expiry metadata.
14. Workflow chuyển sang `ready` và phát event hoàn tất.
15. Developer lấy secret qua cơ chế được phê duyệt và kết nối từ staging workload.

Nếu bước 11 thất bại, workflow không được trả `ready`. Nó có thể retry nếu lỗi transient; nếu lỗi terminal, chuyển `failed`, cleanup resource đã tạo hoặc giữ ở trạng thái reconcile rõ ràng. Quota reservation phải được giải phóng hoặc chuyển thành allocation tương ứng với trạng thái thực tế.

## 21. Bước 18 — Thiết kế observability cho contract

Một self-service API cần được quan sát ở cả chất lượng request và kết quả workflow.

Metrics gợi ý:

- Request volume theo capability, team và environment.
- Schema validation failure rate theo field/error code.
- Authorization/policy denial rate theo reason code.
- Approval wait time và approval rejection rate.
- Provisioning duration p50/p95.
- Readiness success rate và thời gian từ provisioned tới ready.
- Provider failure/retry rate.
- Duplicate request prevented count.
- Quota reservation conflict/failure.
- Cleanup success và cleanup pending age.
- Cost per successful provision.
- Support cases trên 100 request.

### 21.1. Correlation xuyên suốt

Truyền `requestId` và `correlationId` từ API tới workflow, provider adapter, audit, catalog event và support case. Không dùng email hoặc secret làm correlation key.

### 21.2. Alert có hành động

Alert cho provisioning failure spike, queue age, readiness stuck, quota reservation leak hoặc cleanup pending cần owner và runbook. Không alert từng validation error do user nhập sai nếu đó là hành vi bình thường; hãy dùng dashboard/trend để cải thiện UX.

### 21.3. Không log payload nhạy cảm

Log request metadata cần thiết nhưng redact token, password, secret, PII và connection string. Log phải đủ để chẩn đoán mà không biến thành bản sao của dữ liệu nhạy cảm.

## 22. Bước 19 — Đánh giá contract bằng checklist

Trước khi công bố API cho consumer, hãy review các nhóm sau:

| Nhóm | Câu hỏi review |
|---|---|
| Consumer | Ai gọi API và họ cần đạt kết quả nào? |
| Input | Field nào thực sự cần requester cung cấp? |
| Validation | Có schema, semantic rule và error code rõ không? |
| Identity | Actor được xác thực từ nguồn nào? |
| Authorization | Quyền có giới hạn theo service/team/environment/action không? |
| Policy | Quota, budget, region, exposure, TTL và lifecycle có được kiểm tra không? |
| Approval | Trường hợp nào cần approval và ai có thẩm quyền? |
| Async | Request ID, status endpoint và state transition đã rõ chưa? |
| Idempotency | Retry có thể tạo duplicate không? |
| Readiness | Điều kiện `ready` có thể kiểm chứng không? |
| Secrets | Response/log có thể lộ credential không? |
| Audit | Có thể truy vết actor, decision, policy version và resource không? |
| Failure | Retry, cleanup, reconcile và escalation có rõ không? |
| Cost/capacity | Có quota reservation, cost metadata và owner không? |
| Lifecycle | TTL, delete, expiry và cleanup được quản lý thế nào? |
| Compatibility | Schema/API version và deprecation policy đã rõ chưa? |
| Observability | Metrics, logs, traces và alert có owner không? |
| Documentation | Consumer biết cách dùng, lỗi và support path không? |

## 23. Deliverables của lab

Hoàn thành lab bằng cách tạo một bộ contract package gồm:

1. **Problem statement:** mô tả developer cần gì và điểm nghẽn hiện tại.
2. **Consumer/ownership map:** requester, service owner, platform API, policy engine và provider.
3. **Request schema:** field, type, required, enum, default và validation.
4. **Response/error contract:** 202/status model, error code và retry semantics.
5. **Authorization matrix:** actor, resource scope, action và quyết định.
6. **Policy decision table:** quota, tier, TTL, environment, network và budget.
7. **Readiness checklist:** điều kiện có thể xác minh trước khi `ready`.
8. **Workflow state machine:** transition, retry, failure và cleanup.
9. **Audit model:** event, actor, policy version, correlation ID và result.
10. **Test matrix:** positive, negative, authorization, idempotency và failure cases.
11. **Acceptance criteria:** Given/When/Then cho các hành vi cốt lõi.
12. **Observability plan:** metrics, logs, traces, dashboard và alert owner.

## 24. Tiêu chí hoàn thành

Lab được xem là hoàn thành khi:

- [ ] Request schema không cho client tự gán requester, owner team, provider account hoặc status.
- [ ] Field có type, enum, giới hạn và default được công bố.
- [ ] API kiểm tra schema ở server-side.
- [ ] Identity được xác thực từ token hoặc workload identity.
- [ ] Authorization giới hạn theo service ownership, environment và action.
- [ ] Policy có reason code cho allow/deny/approval-required.
- [ ] Quota được kiểm tra và reservation không bị race condition.
- [ ] API bất đồng bộ trả request ID và status URL.
- [ ] Retry cùng idempotency key không tạo duplicate.
- [ ] `ready` chỉ xuất hiện khi readiness checks đạt.
- [ ] Secret không xuất hiện trong response, audit hoặc log.
- [ ] Failure có retry/cleanup/reconcile strategy.
- [ ] Audit liên kết actor, request, policy version và resource.
- [ ] Test matrix có happy path và failure path.
- [ ] Acceptance criteria kiểm tra hành vi quan sát được.
- [ ] Có owner cho API, policy, workflow, provider adapter và support.
- [ ] Có TTL, cleanup owner và lifecycle state cho staging resource.

## 25. Bài tập mở rộng

Sau khi hoàn thành contract database staging, hãy mở rộng thiết kế theo một trong các hướng:

**A. Preview environment:** thêm `pullRequestId`, branch reference, ephemeral namespace, TTL ngắn, cleanup khi merge/close và quota theo repository. Xác định cách chống request giả mạo và giới hạn network access.

**B. Production database:** bổ sung data classification, backup/restore, RPO/RTO, encryption, approval, maintenance window, access review và change record. Xác định hard gate không thể bỏ qua.

**C. CLI và portal cùng contract:** định nghĩa cách CLI và portal dùng chung schema, error code, idempotency và status model. Kiểm tra không có validation/authorization chỉ nằm ở UI.

**D. Provider thay thế:** thêm provider adapter thứ hai. Xác định phần nào thuộc public contract, phần nào là provider-specific mapping và cách chuẩn hóa lỗi mà không để consumer phụ thuộc provider.

Với mỗi hướng, cập nhật request schema, authorization matrix, policy, readiness, workflow và test matrix. Giữ tương thích với consumer hiện tại hoặc mô tả rõ version/migration plan.

## 26. Câu hỏi tự đánh giá

1. Vì sao `ownerTeam` nên được lấy từ service catalog thay vì tin request body?
2. Sự khác nhau giữa schema validation, authorization và policy evaluation là gì?
3. Khi nào API nên trả `202 Accepted` thay vì `201 Created`?
4. Vì sao provider resource đã tồn tại chưa đủ để đánh dấu database `ready`?
5. Idempotency key xử lý tình huống timeout và retry như thế nào?
6. Điều gì xảy ra nếu quota được kiểm tra nhưng không được reserve atomically?
7. Làm thế nào phân biệt `deny` với `approval_required`?
8. Khi policy version thay đổi trong lúc request đang chạy, workflow cần làm gì?
9. Vì sao `cleanup_pending` không thể được coi là `deleted`?
10. Những dữ liệu nào tuyệt đối không nên xuất hiện trong response hoặc audit log?

## Kết luận

Một self-service capability chỉ đáng tin cậy khi contract mô tả rõ đầu vào, identity, quyền, policy, trạng thái và tiêu chí sẵn sàng. Schema giúp client gửi request nhất quán; authorization và policy bảo vệ resource; workflow bất đồng bộ cùng idempotency xử lý provisioning dài và retry; readiness checks xác nhận kết quả thực sự dùng được; audit, observability và cleanup duy trì khả năng vận hành. Khi các phần này được thiết kế thành một hợp đồng thống nhất, portal, CLI và automation có thể dùng cùng capability với hành vi dự đoán được, còn platform team có thể mở rộng self-service mà vẫn kiểm soát được rủi ro và trách nhiệm.
