# Tránh phụ thuộc vào portal duy nhất để thực hiện mọi thao tác

## 1. Vấn đề kiến trúc: portal là cửa vào, không phải toàn bộ nền tảng

Trong **Internal Developer Platform (IDP)**, developer portal thường là thành phần nhìn thấy rõ nhất. Người dùng mở giao diện để tìm service trong catalog, chọn một template, tạo repository, yêu cầu database, triển khai staging hoặc xem trạng thái operation. Portal giúp chuẩn hóa trải nghiệm và làm các golden paths dễ khám phá hơn.

Tuy nhiên, nếu **mọi thao tác chỉ có thể hoàn thành bằng việc bấm nút trên portal**, IDP có thể trở thành điểm nghẽn mới thay vì loại bỏ công việc thủ công. Một số tình huống rất thường gặp:

- Developer muốn tạo preview environment tự động cho mỗi pull request nhưng phải đăng nhập portal để bấm tạo.
- Pipeline cần cấp một tài nguyên tạm trong quá trình kiểm thử, nhưng chỉ có một form HTML và không có API được hỗ trợ.
- Một service đã khai báo trong Git thay đổi desired configuration, song GitOps không thể tự áp vì workflow đang đợi một thao tác trên portal.
- Portal hỏng hoặc không truy cập được, trong khi API và workflow backend vẫn khỏe; toàn bộ hoạt động tự phục vụ bị coi như ngừng.
- Người dùng sử dụng CLI hoặc script riêng phải giả lập các thao tác giao diện và gửi cookie trình duyệt.
- Nhóm platform cần khôi phục một operation bị kẹt nhưng chỉ có nút “Tạo lại”, dễ tạo trùng cloud resource.
- Dịch vụ catalog hoặc workflow mang logic phân quyền nằm trong frontend, khiến các kênh khác không thể dùng an toàn.

Mục tiêu kiến trúc của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** là **thiết kế IDP như một sản phẩm nội bộ với capability có hợp đồng ổn định**, không phải một bộ màn hình web. Portal, CLI, GitOps, CI/CD và automation đều là các **kênh tương tác khác nhau** vào những năng lực được quản lý và bảo vệ nhất quán.

> **Luận điểm chính:** Portal nên là một trải nghiệm tiện dụng, không phải điều kiện bắt buộc để một capability tồn tại. Các quyết định về danh tính, quyền, policy, quota, execution và audit phải được thực thi ở backend hoặc hệ thống có thẩm quyền, không chỉ ở frontend.

Bài này nằm trong chương **Kiến trúc**, tập trung vào cách tách portal khỏi control plane và thiết kế những đường tương tác thay thế mà **không tạo backdoor** hay nhân đôi business logic.

## 2. Dấu hiệu của một kiến trúc “portal-only”

Một IDP có thể có API nội bộ nhưng vẫn thực tế là **portal-only** nếu API đó chỉ được frontend gọi, không có hợp đồng, không có version, không có danh tính client ngoài browser và không có khả năng phục hồi tác vụ sau khi tab đóng.

### 2.1. Các anti-pattern dễ nhận diện

| Dấu hiệu | Vì sao là vấn đề | Hậu quả |
| --- | --- | --- |
| Nút bấm gọi trực tiếp cloud SDK từ frontend hoặc server-side page | Không có capability API ổn định | Khó audit, khó thay đổi UI, dễ cấp quyền rộng |
| Business rules chỉ nằm trong form | CLI/automation bỏ qua validation | Resource trái policy hoặc dữ liệu không nhất quán |
| Handler web chạy provisioning tới khi hoàn tất | Session và timeout gắn chặt execution | Tab đóng, API restart, mất progress và duplicate retry |
| Portal tự giữ trạng thái “đang tạo” trong local state | Không có operation store | User refresh không biết job ở đâu |
| Automation dùng browser scripting hoặc cookie | Giao diện thành API không chính thức | Dễ gãy khi UI thay đổi, rủi ro credential |
| Không có operation ID/idempotency | Không nhận diện yêu cầu đã gửi | Double-click tạo hai DB hoặc hai repo |
| Chỉ hỗ trợ “deploy” qua portal | Git/CI/CD không thể tự kích hoạt | Chậm release, không có quy trình khai báo |
| Chỉ có admin “Run again” trên UI | Không có resume/reconcile có kiểm soát | Tạo side effect lặp, thất bại khó phục hồi |
| Portal hỏng đồng nghĩa mọi API tắt | Deployment và failure domain trùng không cần thiết | Blast radius tăng |
| Sự kiện Git/CI không dẫn đến trạng thái IDP | Không có tích hợp nền | Portal hiển thị sai hoặc stale |

### 2.2. Câu hỏi chẩn đoán thực tế

Hãy thử trả lời:

1. Một developer có thể tạo cùng service từ **CLI** mà vẫn được kiểm tra team ownership, quota và template version như portal không?
2. Một pipeline có thể tạo preview environment bằng **service identity giới hạn quyền** mà không dùng tài khoản người dùng thật không?
3. Nếu người dùng đóng tab sau khi API trả accepted, công việc có chạy tiếp và tra cứu được bằng operation ID không?
4. Nếu portal không phục vụ, có thể xem trạng thái operation bằng một kênh được hỗ trợ khác không?
5. Khi GitOps đối soát deployment, nó có cần portal còn online hoặc một người bấm xác nhận tùy tiện không?
6. Có thể phát hiện một request trùng nhau từ portal và CLI, không tạo resource kép không?
7. Backend có kiểm tra lại policy ngay cả khi frontend ẩn các lựa chọn không hợp lệ không?

Nếu phần lớn câu trả lời là “không”, cần xem lại ranh giới **interaction / control / execution / state**.

## 3. Tách bốn lớp: tương tác, điều khiển, thực thi và trạng thái

Một mô hình dễ áp dụng là chia thành bốn lớp logic.

### 3.1. Interaction layer

Đây là nơi người hoặc hệ thống tự động biểu đạt ý định:

- **Developer portal**: tìm catalog, hướng dẫn, chọn golden path bằng form.
- **CLI**: thực hiện thao tác qua command line, tích hợp terminal và script cá nhân.
- **CI/CD automation**: pipeline kích hoạt action theo commit, PR hoặc release.
- **Git/declarative configuration**: thay desired state bằng pull request và code review.
- **ChatOps hoặc bot**: hỗ trợ tạo request và theo dõi trạng thái trong hệ cộng tác.
- **API client / SDK**: ứng dụng nội bộ tiêu thụ capability qua hợp đồng máy-máy.

Các kênh có UX khác nhau nhưng **không được sở hữu quyền hoặc policy riêng thiếu kiểm soát**.

### 3.2. Control layer

Đây là phần IDP cần định nghĩa rõ:

- Self-service API hoặc command ingestion contract.
- Authentication và authorization.
- Template registry, profile và schema validation.
- Ownership, policy, quota, approval.
- Idempotency, operation ID và version.
- Workflow orchestration và các điều kiện hoàn tất.
- Audit, resource bindings và trạng thái có thể truy vấn.

**Một command** từ portal hay CLI nên được chuyển thành **ý định chuẩn hóa** để xử lý cùng quy tắc, trừ khi tổ chức công bố capability hoặc permission khác nhau một cách có chủ đích.

### 3.3. Execution layer

Các hệ chuyên trách thực thi side effect:

- Git provider và template generation.
- CI build/test, artifact registry và CD release gates.
- IaC runner cho cloud resource.
- GitOps/Kubernetes reconciler.
- Secret manager, DNS, service provisioning APIs.
- Worker thực hiện những bước có checkpoint và retry.

IDP không nên biến portal thành worker và không nên bắt UI giữ mở kết nối cho một workflow kéo dài nhiều phút.

### 3.4. State và observation layer

Nơi trả lời “điều gì đã xảy ra”:

- **Operation store** giữ lịch sử request và trạng thái một lần thực thi.
- **Desired state** ghi điều người dùng muốn nền tảng duy trì.
- **Observed resource state** đến từ cloud/Kubernetes/GitOps.
- **Service catalog** phản ánh metadata và links, có thể là read projection.
- **Observability** cho biết sức khỏe của workload hiện tại.

**Operation SUCCEEDED** hôm qua không đồng nghĩa service luôn Healthy hôm nay. Cả portal, CLI và automation phải đọc cùng các nguồn trạng thái có thẩm quyền hoặc các bản chiếu được đánh dấu freshness phù hợp.

## 4. Sơ đồ API-first nhưng không chỉ có một đường vào

~~~mermaid
flowchart TD
    Dev["Developer"] --> Portal["Developer portal"]
    Dev --> CLI["CLI / SDK"]
    Auto["CI / release automation"] --> API["Self-service command API"]
    Portal --> API
    CLI --> API
    Bot["ChatOps / internal bot"] --> API
    Git["Git PR / desired spec"] --> Ingest["Declarative change controller"]
    Ingest --> Policy["Policy + ownership + quota"]
    API --> Policy
    Policy --> Ops["Durable operation / desired-state store"]
    Ops --> Queue["Outbox + queue / workflow trigger"]
    Queue --> Workflow["Workflow workers / orchestrator"]
    Workflow --> Adapters["Provider adapters"]
    Adapters --> Cloud["Git / CI-CD / IaC / cloud APIs"]
    Adapters --> GitOps["GitOps / Kubernetes controller"]
    Cloud --> Observe["Observe + verify"]
    GitOps --> Observe
    Observe --> Ops
    Ops --> Status["Operation status API"]
    Catalog["Catalog + search read model"] --> Query["Query API"]
    Status --> Portal
    Status --> CLI
    Status --> Auto
    Query --> Portal
    Query --> CLI
    Query --> Bot
~~~

Sơ đồ thể hiện **API-first** ở những action phù hợp và **declarative entry point** cho thay đổi từ Git. Đây là một kiến trúc tham khảo, không bắt buộc portal, API và worker là các microservice khác nhau.

Hai lưu ý quan trọng:

1. **Nhiều kênh không đồng nghĩa nhiều nguồn business logic.** Portal, CLI và pipeline không nên triển khai ba cách quyết định quota độc lập.
2. **Nhiều kênh dùng cùng API vẫn có thể cùng bị ảnh hưởng khi API hỏng.** Để giảm single point of failure thật, cần thiết kế HA, phân failure domain và khi cần một đường declarative/recovery có tính độc lập đã được kiểm soát. Việc có nhiều giao diện tự nó không tạo ra dự phòng.

## 5. Quyết định kênh tương tác theo từng hành trình

Không phải mọi thao tác đều cần portal, CLI, bot và GitOps. Chọn kênh dựa trên **ý định, tần suất, độ nhạy, khả năng tự động hóa và vòng đời desired state**.

| Hành trình | Kênh thích hợp | Vai trò của portal | Giới hạn quan trọng |
| --- | --- | --- | --- |
| Tìm service theo tên/team | Portal, CLI, query API | Khám phá trực quan, docs, owner | Read authorization, freshness |
| Xem template và profile | Portal, CLI, API | Form và giải thích lựa chọn | Cùng version/schema giữa kênh |
| Tạo service skeleton | Portal, CLI, automation theo nhu cầu | Golden path dễ bắt đầu | Idempotency, ownership |
| Tạo preview khi mở PR | CI pipeline, Git event, API | Xem link/status, trigger thủ công khi cần | Bot identity, TTL, quota |
| Cấp staging database | Portal hoặc CLI + async API | Hướng dẫn profile, tiến độ | Policy, provider idempotency |
| Sửa replica/image trong GitOps | Git PR và controller | Theo dõi revision, có thể tạo PR qua UI | Một source of truth, review |
| Triển khai production | CD pipeline, Git PR, API có approval | Theo dõi/khởi tạo thay đổi | Release gate, audited approval |
| Phê duyệt action nhạy cảm | Approval system/portal nếu được chỉ định | Hiển thị request và bằng chứng | Danh tính và segregation of duties |
| Hủy preview theo TTL | Scheduled controller/cleanup workflow | Hiển thị tình trạng và cho phép hủy sớm | Không phụ thuộc browser đang mở |
| Tra cứu operation sau sự cố | API, CLI, portal, operator tooling | Timeline và hướng dẫn | Quyền đọc và consistency |
| Phục hồi workflow bị kẹt | Operator API/CLI có kiểm soát | Runbook và thao tác có giới hạn | Không rerun create mù quáng |

**Portal rất hữu ích** cho khám phá, onboarding, hành trình phức tạp cần giải thích và theo dõi kết quả. Không cần hạ thấp giá trị portal; cần tránh dùng nó như **cơ chế kích hoạt duy nhất** của mọi thay đổi.

## 6. Thiết kế self-service API như một hợp đồng sản phẩm

### 6.1. API cần có semantics rõ hơn endpoint

Một API-first IDP nên công bố:

- **Action:** tạo service, cấp database, triển khai, xóa preview hoặc truy vấn catalog.
- **Input schema:** tên, team, environment, profile, template ID/version, các ràng buộc.
- **Actor context:** principal đã xác thực, delegation và quyền của client.
- **Idempotency:** khóa được scoped theo actor/tenant/action/target và payload hash.
- **Kết quả:** synchronous completed hay asynchronous accepted.
- **Operation status:** pending/running/waiting/ready/failed/needs-attention, reason và link.
- **Completion contract:** điều kiện nào chứng minh action đã hoàn tất.
- **Error semantics:** validation, policy denial, conflict, rate limit, upstream failure, unknown outcome.
- **Versioning/deprecation:** client cũ không bị phá vỡ bất ngờ khi nâng portal hoặc template.
- **Rate limit/quotas:** bảo vệ tài nguyên chung và công bằng giữa client.

### 6.2. Ví dụ API dùng được từ portal, CLI hoặc pipeline

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <validated-access-token>
Idempotency-Key: payments-billing-api-staging-v1
Content-Type: application/json

{
  "serviceName": "billing-api",
  "ownerTeam": "payments",
  "template": {
    "id": "http-api",
    "version": "2.3.0"
  },
  "environment": "staging",
  "databaseProfile": "postgres-small"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-3a71
Content-Type: application/json

{
  "operationId": "op-3a71",
  "status": "PENDING",
  "target": "payments/billing-api",
  "statusUrl": "/v1/operations/op-3a71"
}
~~~

Ví dụ trên chỉ mô tả **API contract giả định**. Khi trả **202 Accepted**, server cam kết đã nhận ý định theo điều kiện bền vững của hệ thống, **không** cam kết database hay workload đã Ready.

Nếu API không thể ghi operation vào storage đáng tin cậy, **không trả 202 để giữ vẻ ngoài thành công**. Nếu policy từ chối, trả mã lỗi thích hợp với lý do có thể hành động, không tạo resource để “thử”.

### 6.3. Read status là capability độc lập

~~~http
GET /v1/operations/op-3a71 HTTP/1.1
Authorization: Bearer <validated-access-token>
~~~

~~~json
{
  "operationId": "op-3a71",
  "status": "WAITING_EXTERNAL",
  "currentStep": "wait-database-ready",
  "templateVersion": "http-api@2.3.0",
  "conditions": [
    {"type": "RepositoryCreated", "status": "True"},
    {"type": "DatabaseReady", "status": "False", "reason": "StillProvisioning"},
    {"type": "WorkloadReady", "status": "Unknown"}
  ],
  "lastUpdatedAt": "2026-12-01T10:20:00Z"
}
~~~

Client có thể polling có giới hạn, sử dụng SSE/WebSocket hoặc webhook callback tùy sản phẩm. Trạng thái trả cho người dùng phải được **phân quyền đọc** và tránh tiết lộ secret, account admin URLs hoặc provider IDs nhạy cảm.

### 6.4. OpenAPI, client và hợp đồng phiên bản

Một hợp đồng HTTP được mô tả bằng OpenAPI hoặc tài liệu tương đương cho phép:

- Portal và CLI dùng cùng input model.
- Tạo SDK/client có type rõ.
- Contract test giữa client và backend.
- Quy định deprecation trước khi phá client tự động.
- Công bố error codes và retry semantics một lần.
- Tạo documentation và CLI help từ metadata chung nếu phù hợp.

**Không nên lấy việc có OpenAPI làm đủ.** Một API chỉ được thiết kế cho frontend session cookie và không có cách cấp token thích hợp cho CLI/service account vẫn chưa đủ để là capability tự phục vụ đa kênh.

## 7. CLI: một thin client, không phải backend thứ hai

CLI giúp developer thao tác trong terminal, tích hợp shell và thực hiện hành động theo script. Nhưng CLI không nên có bản sao policy/quota engine hay tự chứa cloud admin credentials.

### 7.1. Luồng thao tác gợi ý

~~~bash
# Cú pháp dưới đây là ví dụ giả định của một CLI mang tên idp.
idp auth login

idp templates list --environment staging

idp service create \
  --name billing-api \
  --team payments \
  --template http-api@2.3.0 \
  --environment staging \
  --database postgres-small

# CLI hiển thị operationId: op-3a71.
idp operations get op-3a71

# Chờ trạng thái terminal, exit code phản ánh kết quả.
idp operations wait op-3a71 --timeout 15m
~~~

Các lệnh này là **pseudo CLI**, không phải binary có sẵn. Một CLI tốt cần có **output JSON có schema ổn định** để script có thể đọc, và định dạng human-readable cho developer.

~~~bash
# Chế độ dùng bởi script; tránh parse bảng trình bày cho con người.
idp operations get op-3a71 --output json
~~~

### 7.2. Đăng nhập và token

Một CLI người dùng có thể dùng **OIDC Authorization Code + PKCE**, device authorization flow hoặc cơ chế SSO được tổ chức hỗ trợ. Token nên nằm trong credential store phù hợp, có thời hạn, audience và scope rõ.

Không nên:

- Yêu cầu developer dán cloud administrator key vào CLI.
- Dùng cookie phiên portal hoặc mật khẩu đã lưu trong script.
- Ghi token vào log shell, command history hoặc artifact CI.
- Tự suy ra team/role từ flag do user gõ thay vì backend xác minh.

CLI kiểm tra input cục bộ để cải thiện UX, nhưng **backend vẫn phải validate và authorize lại**. Nếu user cài CLI cũ, API versioning cần xử lý hoặc trả lỗi có hướng dẫn nâng cấp.

### 7.3. CLI phải sống được khi phiên tương tác ngắt

Sau khi gửi create, CLI có thể nhận operation ID rồi thoát. Workflow tiếp tục ở server. Developer quay lại bằng lệnh get/wait, không cần giữ một tiến trình terminal mở xuyên suốt provisioning.

Đây là khác biệt cốt lõi giữa **điều khiển một operation** và **thực thi trực tiếp provisioning trong CLI**.

## 8. CI/CD và automation là khách hàng hạng nhất của IDP

Golden path có thể được tự động hóa từ một pull request hoặc release. Điều này không có nghĩa pipeline có quyền làm mọi thứ mà một con người có thể bấm trên portal.

### 8.1. Automation identity và authorization

Một pipeline nên dùng **workload identity/service account** với scope cụ thể:

- Chỉ tạo preview trong namespace/team được giao.
- Chỉ sử dụng profile staging hoặc sandbox đã được duyệt.
- Chỉ được tạo tối đa số preview theo quota.
- Có quyền đọc trạng thái operation do nó tạo.
- Không thể cấp production database hoặc nâng IAM role bằng cách sửa payload.
- Mọi action gắn với repository, commit/PR, run ID và owner team.

Có thể sử dụng federation của CI runner đến identity provider để lấy **token ngắn hạn** nếu công cụ hỗ trợ, thay vì một API key có quyền rộng dùng mãi.

### 8.2. Ví dụ pipeline gọi capability API

~~~yaml
# Pseudo pipeline: không phải cấu hình của sản phẩm CI cụ thể.
name: preview-on-pull-request
trigger:
  event: pull_request
steps:
  - verify_repository_and_team:
      source: trusted_repository_context
  - request_preview:
      api: POST /v1/preview-environments
      auth: workload-identity
      input:
        repository: payments/billing-api
        revision: verified-pr-commit
        environment: preview
        ttlHours: 72
      idempotencyScope: repository-pr-revision
  - await_operation:
      api: GET /v1/operations/{operationId}
      timeoutMinutes: 20
  - publish_preview_link:
      when: SUCCEEDED
~~~

**Đây là cấu hình minh họa.** Trong triển khai thật, webhook từ PR phải xác minh nguồn, trạng thái repository và quyền kích hoạt workflow; chỉ nhận các thông số từ payload chưa xác minh có thể dẫn đến cấp tài nguyên trái policy.

### 8.3. Event-driven không được thay thế guardrails

Khi có event **pull_request_opened**, **release_created** hoặc **repository_archived**, automation có thể đề nghị tạo/dọn resource. Nhưng IDP cần giữ:

1. Deduplication theo event ID hoặc semantic key.
2. Idempotency theo resource logical ID.
3. Quyền của bot, repository, environment và team.
4. Quota/cost budget.
5. Checkpoints và trạng thái operation.
6. Condition để xử lý event đến muộn hoặc bị replay.
7. Lối kiểm tra, hủy và audit của người có quyền.

Một bot không có màn hình web không đồng nghĩa được miễn kiểm tra policy.

## 9. GitOps và declarative workflow: một đường thay đổi khác

Với ứng dụng và hạ tầng đã quản lý bằng **desired state** trong Git, việc developer tạo pull request để sửa manifest có thể là một cách self-service tự nhiên hơn điền lại biểu mẫu portal.

### 9.1. Nguồn sự thật và ranh giới ghi

Ví dụ team muốn tăng replica từ 2 lên 3:

- **Đường GitOps:** sửa manifest/values trong Git, tạo PR, kiểm tra policy và phê duyệt, merge; controller đối soát.
- **Đường portal:** portal tạo **một PR thay đổi desired config** hoặc gọi API có thẩm quyền cập nhật cùng nguồn mong muốn.
- **Đường CLI:** CLI có thể tạo PR hoặc gọi cùng API.

**Không nên** để portal trực tiếp chạy lệnh sửa Deployment đang do GitOps sở hữu, trong khi Git giữ replicas=2. GitOps có thể ghi đè thay đổi và tạo vòng lặp không hội tụ.

### 9.2. Sơ đồ hai đường vào nhưng một desired state

~~~mermaid
flowchart TD
    User["Developer"] --> Portal["Portal: Change replicas"]
    User --> PR["Git PR: Change replicas"]
    Portal --> Change["IDP change request / PR generator"]
    Change --> Review["Versioned Git desired config + review"]
    PR --> Review
    Review --> Gates["Policy/approval gates"]
    Gates --> Merge["Merge approved revision"]
    Merge --> Ctrl["GitOps reconciler"]
    Ctrl --> Actual["Kubernetes actual state"]
    Actual --> Condition["Observed revision + Ready/Degraded"]
    Condition --> Status["IDP query / status"]
    Status --> Portal
    Status --> CLI["CLI / automation"]
~~~

Trong sơ đồ, **Git** là authoritative desired state. Nếu tổ chức dùng một configuration API làm authority rồi xuất Git, cần đảo lại đường ghi; đừng định nghĩa hai nguồn authority ngang nhau chỉ để hỗ trợ nhiều giao diện.

### 9.3. PR đã merge không đồng nghĩa resource Ready

Một PR được chấp thuận có nghĩa cấu hình mong muốn đã đổi. Controller có thể chưa nhận revision, resource có thể đang rollout hoặc ứng dụng lỗi readiness.

Vì vậy status nên tách:

- **Proposed:** PR được tạo.
- **Approved/Merged:** desired revision đã được chấp nhận.
- **Synced/Applied:** controller đã đối soát theo revision.
- **Ready/Verified:** điều kiện vận hành theo hợp đồng đã đạt.
- **Degraded/Unknown:** có lỗi hoặc chưa có bằng chứng đủ mới.

Portal và CLI nên hiển thị cùng ngữ nghĩa, không ghi “deployed” khi chỉ có merge event.

### 9.4. Khi nào không nên GitOps hóa mọi thao tác?

Không phải yêu cầu nào cũng thích hợp để biểu diễn bằng Git:

- Một truy vấn tìm service không cần PR.
- Một operation tạo repository ban đầu có thể cần API hoặc job.
- Approval nhân sự nhạy cảm có thể thuộc hệ approval riêng.
- Tác vụ có dữ liệu bí mật không nên đưa giá trị secret thô vào Git.
- Cleanup tức thời trong sự cố có thể cần một workflow có quyền riêng và audit.

GitOps là **một đường điều khiển khai báo cho resource trong scope được quản lý**, không phải giải pháp thay thế mọi API.

## 10. Workflow bền vững: không cần người dùng giữ portal mở

Để portal không trở thành điểm thực thi duy nhất, công việc dài phải được lưu độc lập với vòng đời HTTP request, trình duyệt và CLI.

### 10.1. Chu trình nhận và thực thi

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Client as Portal / CLI / automation
    participant API as Self-service API
    participant DB as Operation DB + outbox
    participant Queue as Durable queue
    participant WF as Workflow worker
    participant Provider as Git / IaC / Cloud
    participant Observer as Verification

    Dev->>Client: Create service
    Client->>API: POST with identity + idempotency key
    API->>API: AuthN/AuthZ + template validation + policy
    API->>DB: Commit operation PENDING + outbox event
    API-->>Client: 202 + operation ID
    DB-->>Queue: Durable work event
    Queue->>WF: Deliver operation, may repeat
    WF->>DB: Claim operation + checkpoint
    WF->>Provider: Ensure resources by stable logical ID
    Provider-->>WF: External IDs + remote phases
    WF->>DB: Save bindings and progress
    WF->>Observer: Verify desired revision and readiness
    Observer-->>WF: Ready / pending / failed
    WF->>DB: SUCCEEDED / FAILED / NEEDS_ATTENTION
    Note over Client,WF: Browser or CLI can exit without canceling the operation
    Client->>API: GET /operations/{id}
    API->>DB: Authorize and fetch status
    DB-->>API: Current operation
    API-->>Client: Progress / safe outputs / reason
~~~

Một workflow chạy ở backend có thể tiếp tục sau khi user đóng trình duyệt. Nhưng **“worker chạy nền” chưa đủ** nếu state chỉ giữ trong memory hoặc queue không durable. Cần kiểm tra:

- Operation được commit trước khi API trả accepted.
- Có cách khôi phục nếu DB commit thành công nhưng chưa publish queue (**transactional outbox** hoặc tương đương).
- Worker có checkpoint theo step, lease/concurrency control và external resource bindings.
- Message đến trùng vẫn an toàn.
- Provider timeout sau side effect không khiến create được gửi lặp mù quáng.
- Có trạng thái terminal hoặc needs-attention với owner/runbook.
- Có status API độc lập với session portal.

### 10.2. Tách accepted, created và verified

| Mốc | Cái đã được chứng minh | Chưa thể khẳng định |
| --- | --- | --- |
| 202 Accepted | Operation được tiếp nhận bền vững theo hợp đồng | Resource đã được tạo |
| Provider accepted | Hệ thống đích nhận lệnh | Resource đã Ready |
| Resource exists | External ID được tìm thấy | Ứng dụng dùng được resource |
| Desired config applied | Revision được áp theo tool | Runtime đã khỏe |
| Ready condition | Resource đạt readiness đã định | Giao dịch nghiệp vụ đầy đủ luôn đúng |
| Smoke test passed | Đường sử dụng kiểm thử hoạt động | SLO runtime dài hạn được bảo đảm |

Dù action được khởi tạo bằng portal, CLI hay automation, **completion contract phải thống nhất**. Không thể vì portal muốn UX nhanh mà báo Ready sớm hơn pipeline.

## 11. Idempotency giữa nhiều kênh: nhấn lại không được tạo trùng

Nhiều kênh tạo nguy cơ lặp cao hơn: developer nhấn tạo trên portal, CLI chạy lại cùng tên, pipeline cũng nhận event từ pull request. IDP phải định nghĩa **định danh ngữ nghĩa** của resource và action.

### 11.1. Ba cấp chống trùng

1. **Client request idempotency:** cùng key trong scope được định nghĩa + cùng payload trả về cùng operation hoặc kết quả logic; key trùng với payload khác phải conflict.
2. **Operation/step idempotency:** queue có thể giao trùng, worker có thể restart; checkpoint, lease và state transition bảo vệ việc thực thi lặp.
3. **Provider resource idempotency:** logical ID, external ID, provider request token và kiểm tra ownership trước khi create.

Một **idempotency key do client cung cấp** không bảo vệ mọi trường hợp: portal và CLI có thể dùng hai key khác nhau nhưng đều yêu cầu cùng một resource. Vì vậy phải thêm **uniqueness/claim trên logical target** như team/service/environment và policy cho conflict/update.

### 11.2. Định danh logical resource

~~~yaml
# Định danh logic minh họa, không phụ thuộc cloud provider.
logicalResourceId: payments/billing-api/staging/postgres
action: ensure
desiredProfile: postgres-small
ownerTeam: payments
environment: staging
desiredRevision: rev-12
~~~

Workflow lưu provider binding:

~~~json
{
  "logicalResourceId": "payments/billing-api/staging/postgres",
  "operationId": "op-3a71",
  "provider": "managed-db",
  "externalResourceId": "db-481",
  "phase": "PROVISIONING"
}
~~~

Nếu provider create timeout, worker **tra cứu resource theo external/logical ID và owner trước khi gửi tạo lại**. Khi trạng thái vẫn chưa rõ, báo unknown outcome/needs attention; không tạo database thứ hai chỉ vì client đổi từ portal sang CLI.

### 11.3. Tài nguyên cùng tên nhưng owner khác

Không được coi một namespace, repository hoặc database trùng tên là thuộc action hiện tại. Cần xác minh owner/team, account, environment và resource tags/bindings. Tránh behavior nguy hiểm như “create or overwrite” chỉ dựa trên tên.

## 12. Danh tính và policy phải nhất quán giữa các kênh

Mỗi kênh có hình thức xác thực khác nhau, nhưng **quyền thực thi action** phải được đánh giá ở control plane hoặc điểm có thẩm quyền.

### 12.1. Phân loại principal

| Kênh/chủ thể | Loại danh tính thường gặp | Quyền phù hợp |
| --- | --- | --- |
| Portal | Interactive user qua SSO/OIDC | Thực hiện action được cấp theo team/role |
| CLI cá nhân | User token qua cơ chế SSO thích hợp | Như quyền user, với audience/scope phù hợp |
| CI runner | Workload identity / service principal | Preview/staging trong repo/team cụ thể |
| ChatOps bot | Bot identity + ngữ cảnh requester đã xác minh | Tạo request hoặc hành động đã được ủy quyền |
| GitOps controller | Controller workload identity | Reconcile resource trong scope được giao |
| IDP workflow worker | Service identity theo job/provider | Thực hiện side effect đã được policy cho phép |
| Application runtime | Runtime workload identity | Truy cập dependency/data cần thiết, không provision admin |

Không nên cho automation giả mạo một developer bằng cách gán một tên user trong payload. Nếu hành động được **ủy quyền thay mặt người dùng**, phải có delegation model và audit cả **actor** và **on-behalf-of subject**.

### 12.2. Kiểm tra policy ở đâu?

**Portal có thể ẩn nút production**, nhưng đây chỉ là UX. Backend phải kiểm tra:

- User/bot có thuộc owner team hoặc scope được ủy quyền?
- Template/profile/environment có được phép?
- Quota và budget còn đủ, reservation có thể ghi nguyên tử?
- Action có cần approval không?
- Resource đang thuộc chủ thể nào?
- Quyền có còn hợp lệ trước bước nguy hiểm sau thời gian chờ?
- Provider/runner IAM có giới hạn tương ứng với policy không?

Nếu backend bỏ qua kiểm tra vì “chỉ portal gọi được API” thì CLI và automation sẽ dễ trở thành đường bypass. **Defense in depth** đòi hỏi policy tại command ingress và quyền provider thực tế.

### 12.3. Khác nhau giữa user interactive và workload automation

Một số hành động có thể chỉ cho phép người có quyền approval tương tác, nhưng automation vẫn có thể **tạo yêu cầu chờ phê duyệt**. Cần định nghĩa rõ:

- Bot được tạo request hay được tự duyệt?
- Người khởi tạo và người duyệt có cần tách biệt?
- Token có expiration và workload/repository binding không?
- Khi CI job bị fork từ repository không tin cậy, pipeline có được cấp credential không?
- Quota của bot tính theo repo, team hay môi trường?
- Có ranh giới production và staging rõ không?

**Không sao chép phiên trình duyệt vào CI** và không đặt credential quyền rộng trong source repository hoặc CI logs.

## 13. Nhiều kênh nhưng một policy model và một service catalog

Một IDP đa kênh vẫn cần **khả năng khám phá chung**. Service catalog và template registry đóng vai trò giúp các client hiểu entity, owner, lựa chọn hợp lệ và đường dẫn kết quả.

### 13.1. Template phải độc lập với cách hiển thị

Một golden path có thể mô tả:

~~~yaml
# Định nghĩa minh họa về action trong template registry.
id: http-api
version: 2.3.0
displayName: Create HTTP API
inputs:
  serviceName:
    type: string
    required: true
  ownerTeam:
    type: verified-team-reference
    required: true
  environment:
    type: enum
    values: [development, staging]
  databaseProfile:
    type: enum
    values: [none, postgres-small]
requires:
  - owner-policy-check
  - quota-reservation
steps:
  - create-repository
  - create-runtime-resources
  - verify-readiness
completion:
  conditions: [RepositoryCreated, WorkloadReady]
~~~

Từ cùng registry:

- Portal render form và mô tả lựa chọn.
- CLI lấy schema để validate input, tạo help/completion.
- API validate lại và pin template version trong operation.
- Pipeline gọi action theo schema/version tương ứng.
- Docs giải thích golden path mà không cài một bộ quy tắc khác.

Không nhất thiết tất cả UI được generate tự động từ YAML; **source of truth của input và policy** cần rõ, còn mỗi kênh có thể điều chỉnh cách trình bày.

### 13.2. Không để channels tự tạo catalog riêng

Nếu portal đọc service owner từ một file Git, CLI từ bảng SQL cũ và automation từ branch metadata chưa chuẩn hóa, action có thể chấp nhận owner khác nhau. Nên xây **query API/read model chung** và trả source/freshness khi cần, đồng thời **không dựa vào cache stale** cho quyết định nhạy quyền.

### 13.3. Developer experience vẫn là một sản phẩm

Portal, CLI và automation cần thống nhất về:

- Tên action, resource/profile, version và điều kiện hoàn tất.
- Error codes, status và cách tìm runbook.
- Operation ID/correlation ID.
- Quyền đọc output và resource links.
- Chính sách retry/cancel.
- Documentation/onboarding.
- Feedback và kênh báo lỗi.

Khác biệt UX là hợp lý; **khác biệt semantics mà người dùng không được giải thích** mới là vấn đề.

## 14. Portal outage: điều gì cần tiếp tục hoạt động?

Một bài kiểm tra quan trọng là giả lập portal frontend bị lỗi trong khi backend IDP vẫn sẵn sàng.

### 14.1. Mức độ khả dụng theo capability

| Thành phần lỗi | Có thể tiếp tục | Có thể bị ảnh hưởng | Điều kiện để kết luận an toàn |
| --- | --- | --- | --- |
| Portal static frontend | CLI/API và các workflow đã nhận | Form, service discovery trực quan | Backend và auth vẫn độc lập |
| Portal BFF/proxy | CLI direct API nếu có đường hợp lệ | API gọi qua BFF chung | Auth, routing, audience vẫn hoạt động |
| Service search index | API operation và create nếu không phụ thuộc index cho policy | Tìm kiếm và browse catalog | Đọc authority khi action nhạy cảm |
| Self-service API | Worker đã nhận job; GitOps controller độc lập | Request mới từ portal/CLI | Operation store và queue/worker còn khỏe |
| Operation DB | Runtime apps và một số read-only query | Acceptance/status/resume | Không trả 202 khi không thể commit |
| Workflow queue | Read catalog/status, nhận job có giới hạn nếu outbox bền | Provisioning mới/tồn đọng | Backlog bounded, dispatcher có thể phục hồi |
| Identity/policy authority | Một số truy vấn read-only theo policy | Side-effect nhạy cảm | Không fail-open khi thiếu bằng chứng quyền |
| GitOps controller | Runtime hiện có có thể tiếp tục | Desired revision rollout/self-heal | Đặc tính workload và cluster thực tế |
| Cloud provider API | Runtime hiện hữu có thể tiếp tục | Tạo/update resource cloud | Không giả định mọi cloud service không bị ảnh hưởng |

Các tác động trong bảng là **khả năng có thể**, không phải SLA của hệ cụ thể. Portal và API có thể cùng nằm sau ingress/certificate/DNS chung; nếu dependency chung lỗi thì CLI gọi API cũng lỗi.

### 14.2. Graceful degradation với UX trung thực

Một thiết kế tốt có thể:

- Công bố status page hoặc thông báo qua kênh không phụ thuộc frontend chính.
- Cho developer dùng CLI/API **được hỗ trợ chính thức** khi chỉ UI lỗi.
- Tiếp tục xử lý các operation đã nhận bền vững.
- Cho đọc cached catalog với nhãn stale nếu dữ liệu và quyền cho phép.
- Cấm tự động triển khai nhạy cảm khi không thể đánh giá policy.
- Hiển thị/ghi nhận các operation có unknown outcome và hướng dẫn **không gửi lại tùy tiện**.
- Cung cấp link runbook cho nhóm vận hành và trạng thái service-specific.

Không nên duy trì nút “Tạo mới” như không có gì xảy ra nếu backend không thể commit operation. Khả năng suy giảm phải nêu rõ đâu là **read-only**, đâu là **accepted for later**, đâu là **blocked**.

## 15. Tránh biến API trung tâm thành SPOF mới

Tách portal khỏi API là bước đầu, nhưng có nguy cơ xây một gateway/backend mà **mọi đường vào đều phụ thuộc vào một endpoint và một database duy nhất**. Portal, CLI và pipeline đều không hoạt động khi API đó hỏng.

### 15.1. Phân biệt channel redundancy và execution resilience

- **Channel redundancy:** có nhiều cách gọi capability (web, CLI, automation).
- **API/control plane resilience:** command ingress, policy, operation store và worker có HA/DR và retry đúng.
- **Execution resilience:** provider adapter, queue, workflow và GitOps tiếp tục hoặc phục hồi sau lỗi.
- **Independent declarative path:** một số desired changes được reconcile trực tiếp từ Git/approved source mà không cần portal online.
- **Runtime independence:** ứng dụng đang chạy không cần IDP portal/API cho mỗi business request.

Chỉ khi kết hợp các lớp phù hợp với yêu cầu sản phẩm mới giảm blast radius thực sự.

### 15.2. Phân failure domain

| Nguồn rủi ro | Cách giảm phụ thuộc |
| --- | --- |
| Portal frontend deploy lỗi | Tách frontend/static delivery khỏi API/workers; canary rollback |
| API instance lỗi | Replicas, health routing, timeout và giới hạn tải |
| Operation DB lỗi | HA, backup/restore, schema migration an toàn, RTO/RPO |
| Queue/broker lỗi | Durable outbox, broker HA, backlog limits và recovery |
| Worker pool bị job flood | Partition/bulkhead theo provider, môi trường hoặc loại action |
| Shared credential bị thu hồi | Workload identity tách scope, rotation và cảnh báo |
| Shared GitOps/controller lỗi | Scope theo cluster/environment, version pin/canary |
| Dữ liệu policy không có | Fail closed cho action nhạy cảm; read-only an toàn |
| Một tenant gây nhiều request | Quota, rate limit, fair scheduling theo scope |
| Một cloud provider outage | Cô lập adapter, retry budget, không tạo fallback resource bừa |

**Thêm một đường bypass trực tiếp cloud admin** không phải chiến lược HA đáng tin: nó có thể phá ownership, quota và audit, làm tình hình tệ hơn khi phục hồi.

## 16. Operator API, recovery và break-glass: lối thoát có kiểm soát

Khi portal không hoạt động, đội platform có thể cần khôi phục operation hoặc triển khai một sửa lỗi production. Nhưng “làm qua lối khác” cần phân biệt **recovery capability** với **bypass không được quản trị**.

### 16.1. Operator actions chính thức

Một tập API/CLI riêng cho operator có thể cung cấp:

- Xem operation chi tiết theo quyền.
- Reconcile state giữa operation và provider resources.
- Resume từ checkpoint sau khi sửa lỗi cấu hình/provider.
- Pause/disable golden path đang gây tác hại.
- Cancel operation nếu trạng thái cho phép hủy an toàn.
- Đánh dấu resource orphan và yêu cầu cleanup có phê duyệt.
- Retry một step đã được chứng minh idempotent, không chạy lại toàn chuỗi mù quáng.
- Đọc audit/correlation và link logs/runbooks.

Các thao tác này cần **RBAC chặt, reason, audit, concurrency protection** và nên được thử nghiệm trước sự cố.

### 16.2. Break-glass không phải “bỏ hết policy”

Một **break-glass path** có thể cho phép nhóm được chỉ định thực hiện hành động khẩn cấp khi control plane chính không khả dụng. Thiết kế cần:

1. Mục đích cụ thể, scope resource, môi trường và thời hạn.
2. Principal khẩn cấp được kiểm soát/độc lập phù hợp.
3. Điều kiện phê duyệt hoặc quy trình escalation.
4. Credential ngắn hạn và quyền tối thiểu.
5. Audit ngoài đường lỗi chính nếu cần.
6. Hướng dẫn thực hiện, đối soát desired/resource state sau sự cố.
7. Hậu kiểm, thu hồi credential và báo cáo.

**Ví dụ:** trong một incident production, team có thể thực hiện một rollback được phê duyệt qua CD/GitOps control được tách khỏi portal frontend. Nhưng sau đó phải cập nhật Git desired state/operation audit để tránh controller ghi đè không chủ đích hoặc tạo drift kéo dài.

### 16.3. Không làm mất nguồn sự thật

Nếu operator trực tiếp sửa một Deployment do GitOps sở hữu, cần ghi **emergency override** và kế hoạch đưa trạng thái về Git. Nếu dùng cloud console sửa database profile do IaC quản lý, phải xử lý drift và state. Lối thoát khẩn cấp không được trở thành một nguồn cấu hình thứ hai tồn tại vĩnh viễn.

## 17. Quan sát: đo mức độc lập với portal bằng kết quả thực

Một IDP chỉ đo số lượt vào portal có thể đánh giá thấp việc tự phục vụ qua CLI/automation. Ngược lại, nhiều API requests không chứng minh trải nghiệm tốt nếu operation mắc kẹt hoặc developer phải mở ticket.

### 17.1. Các chỉ số kỹ thuật

| Nhóm | Chỉ số | Điều nó trả lời |
| --- | --- | --- |
| API command | Accepted request rate, p95 latency, errors, policy denials | Capability có nhận yêu cầu an toàn không? |
| Operation | Completion rate, submit-to-ready, stuck age | Resource có được tạo và xác minh không? |
| Cross-channel | Actions theo portal/CLI/CI/Git entrypoint | Nền tảng có bị bó vào portal không? |
| Idempotency | Duplicate suppressions, conflicts, unknown outcomes | Đường vào nhiều kênh có gây resource trùng không? |
| Workflow | Queue age, step retries, provider errors | Khả năng tiếp tục sau khi client thoát |
| Availability | Portal-only outage vs API/workflow outage | Lỗi UI ảnh hưởng capability ở mức nào? |
| Recovery | Resume success, operator action audit, RTO/RPO drill | Có khôi phục được mà không gây side effect sai? |
| GitOps | Convergence lag, observed generation drift | Declarative path có độc lập và đáng tin? |
| Security | Auth failures, unauthorized actions, policy bypass attempts | Các kênh có giữ guardrails nhất quán? |
| Developer experience | Time-to-first-deploy, ticket rate, abandonment, satisfaction | Golden path có giảm việc thủ công không? |

### 17.2. Không tối ưu chỉ số một chiều

Ví dụ **“80% action từ API/CLI”** không mặc nhiên tốt: developer mới có thể rất cần portal, còn pipeline tự động có thể thực hiện khối lượng lớn operations nhỏ. Cần đo **user journey**, độ tin cậy và thời gian đạt kết quả.

Có thể đặt SLO riêng:

- **Command API acceptance:** thao tác hợp lệ được nhận bền vững trong giới hạn latency.
- **Provisioning completion:** tỷ lệ operation đạt Ready trong thời gian đã cam kết.
- **Read capability:** tra cứu catalog/operation theo quyền trong điều kiện phù hợp.
- **Control plane recovery:** khôi phục command processing sau lỗi.
- **Declarative convergence:** desired revision được áp và quan sát đúng.

Số liệu SLO phải lựa chọn theo dữ liệu thực tế, không dùng một ngưỡng chung cho tạo repository, managed database và production deployment.

### 17.3. Audit xuyên kênh

Mỗi operation nên giữ:

- Actor: user/service account, và on-behalf-of khi có.
- Channel: portal, CLI, CI, Git event, ChatOps.
- Target: service ID, team, environment.
- Input digest, template version, policy/approval decisions.
- Idempotency scope/key và correlation ID.
- Workflow step IDs, external resource bindings và outcomes.
- Completion conditions, timing và partial failure state.
- Operator intervention nếu có.

Không ghi access token, API key, password, secret payload hoặc thông tin cá nhân không cần thiết vào audit. **Channel là metadata phục vụ điều tra**, không phải yếu tố cấp quyền tự thân.

## 18. Thiết kế trải nghiệm kênh nhất quán mà không đồng nhất hoàn toàn

Một sai lầm khi mở thêm CLI/automation là cố biến tất cả kênh giống portal từng bước. Chúng nên **nhất quán về hợp đồng**, không cần giống giao diện.

### 18.1. Những gì nên dùng chung

- Tên resource, enum profile, template version.
- Permission và quota constraints.
- Operation lifecycle và error code.
- Resource logical IDs và completion contract.
- API status/link có quyền đọc.
- Support contacts, runbooks và docs.
- Deletion/cleanup policy.

### 18.2. Những gì có thể khác theo kênh

| Kênh | Ưu tiên UX |
| --- | --- |
| Portal | Khám phá, biểu mẫu có giải thích, progress timeline, visual approval |
| CLI | Lệnh ngắn, output JSON, exit code, scripting, status wait |
| CI/CD | Non-interactive auth, retries/dedup, machine-readable artifacts |
| Git PR | Review, diff, desired state/version history |
| ChatOps | Short action, confirmation, link tới operation, hạn chế dữ liệu nhạy |
| Operator tooling | Chi tiết lỗi, quyền hạn đặc biệt và audit mạnh |

### 18.3. Thiết kế lỗi có thể hành động

Lỗi từ mọi kênh nên có code ổn định, lý do và hướng tiếp theo. Ví dụ:

~~~json
{
  "error": {
    "code": "TEAM_QUOTA_EXCEEDED",
    "message": "Nhóm payments đã dùng hết quota database staging.",
    "retryable": false,
    "action": "request-quota-increase",
    "documentationRef": "docs/quota/staging"
  },
  "correlationId": "corr-392"
}
~~~

Portal có thể render nút “Yêu cầu quota”; CLI in thông báo và exit code phù hợp; pipeline đánh dấu job dừng theo nguyên nhân. **Không kênh nào tự bỏ qua quota** để cố hoàn tất.

## 19. Lộ trình chuyển đổi từ portal-only sang capability-first

Một IDP đã có portal lớn không nhất thiết phải viết lại toàn bộ ngay. Có thể chuyển đổi theo từng golden path.

### Giai đoạn 1: lập bản đồ business logic

- Liệt kê những thao tác chỉ chạy qua UI.
- Xác định action input, owner, policy, side effects và completion conditions.
- Phân biệt các validation thuần UX với validation bắt buộc tại backend.
- Ghi các đoạn code frontend đang trực tiếp gọi provider hoặc quyết định quyền.
- Chọn một action có giá trị cao và rủi ro vừa phải, ví dụ tạo staging repository.

### Giai đoạn 2: chuẩn hóa backend contract

- Đưa business rules vào API/policy service hoặc authoritative system.
- Ghi operation/desired spec trước khi làm side effect.
- Thiết kế idempotency và status API.
- Tách worker/provider adapter khỏi HTTP handler.
- Ghi resource bindings, retries và failure states.

### Giai đoạn 3: portal là client của API

- Refactor form gọi documented API và nhận operation ID.
- Dùng status API để render tiến độ.
- Loại bỏ sự phụ thuộc vào trạng thái tab/browser để chạy tác vụ.
- Đảm bảo refresh/đăng nhập lại có thể truy cứu operation.
- Contract test theo template version.

### Giai đoạn 4: mở CLI/automation có kiểm soát

- Công bố OpenAPI/SDK hoặc CLI chính thức.
- Hỗ trợ user login và workload identity riêng.
- Thêm integration CI/PR event cho một golden path cần tự động.
- Giữ quota, policy, ownership và audit giống portal.
- Đo duplicate requests, retry, submit-to-ready và DevEx.

### Giai đoạn 5: giảm rủi ro portal và dependency chung

- Canaries/feature flags theo team/environment.
- Tách failure domain frontend/API/workers khi có mục tiêu rõ.
- Có operator tooling/resume/reconcile.
- Game day portal outage và workflow restart.
- Cập nhật runbooks và hướng dẫn đường thay thế hợp lệ.

### Bảng quyết định theo mức trưởng thành

| Mức | Năng lực đạt được | Lỗ hổng còn phải giải quyết |
| --- | --- | --- |
| M0: Portal-only | Developer có form và nút tạo | Không tự động hóa hoặc khôi phục đáng tin |
| M1: Backend command API | Business logic server-side, có auth | Có thể vẫn chạy sync trong HTTP handler |
| M2: Durable operations | Async jobs, status, retry/checkpoint | Mới hỗ trợ tốt portal, chưa có CLI/workload auth |
| M3: Multi-channel | Portal, CLI, automation dùng chung hợp đồng | API/control plane có thể vẫn SPOF |
| M4: Resilient control plane | HA/DR, declarative path thích hợp, bulkheads, operator recovery | Cần đo SLO và diễn tập liên tục |

Đây là **mô hình đánh giá nội bộ minh họa**, không phải thang chuẩn chính thức của một tổ chức tiêu chuẩn.

## 20. Kiểm chứng bằng test thay vì chỉ đếm số giao diện

Một IDP có CLI vẫn có thể phụ thuộc portal nếu CLI gọi backend-for-frontend không độc lập, dùng cookie portal, hoặc trạng thái job phụ thuộc một browser session. Cần kiểm chứng bằng test.

### 20.1. Bộ acceptance tests

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Portal frontend bị tắt nhưng command API vẫn khỏe | CLI/API vẫn thực hiện action được phép |
| Browser đóng ngay sau 202 | Workflow tiếp tục, operation status truy vấn được |
| User double-click create | Không có resource trùng cho cùng semantic request |
| Portal và CLI cùng tạo cùng target | Backend phát hiện conflict/dedup theo resource scope |
| CI token chỉ có quyền preview | Không thể tạo production DB dù sửa payload |
| CLI version cũ gửi enum không còn hỗ trợ | API trả lỗi contract rõ hoặc hỗ trợ compatibility |
| Policy service unavailable | Action write nhạy cảm dừng an toàn |
| Catalog search lag | Operation đã accepted vẫn đọc được qua status API |
| Queue giao message trùng | Worker không tạo duplicate resource |
| Provider timeout sau create | Observe-before-create, giữ unknown outcome |
| Git desired revision đổi | GitOps reconcile dù portal đã đóng |
| Portal muốn sửa field do GitOps sở hữu | Thay đổi đi qua authoritative Git/config path |
| Operator resume workflow | Chỉ step cần thiết được tiếp tục từ checkpoint |
| API gateway hỏng | Đánh giá tác động trên mọi kênh, không giả định CLI sống |
| Break-glass được dùng | Scope, approval, reason, audit, hậu kiểm đầy đủ |
| Hủy preview theo TTL | Cleanup xảy ra dù không có user đăng nhập |
| Một tenant flood preview jobs | Production workflow không bị nghẽn ngoài ngưỡng đã chọn |
| Data/projection stale | UI báo độ mới, policy backend kiểm tra authority |

### 20.2. Game day “Mất portal trong giờ cao điểm”

**Giả thuyết:** nếu frontend portal không thể phục vụ trong 30 phút ở môi trường thử nghiệm, các operation đã accepted vẫn tiến triển, CLI/API chính thức vẫn dùng được cho action hợp lệ, và không có resource trùng.

Quy trình diễn tập:

1. Chọn test account và những service không chứa dữ liệu thật; thông báo đội liên quan.
2. Gửi một operation từ portal, ghi operation ID.
3. Mô phỏng mất frontend hoặc định tuyến UI tới trang lỗi **mà không tắt backend API**.
4. Dùng CLI/API đã xác thực để đọc operation và tạo một action staging khác.
5. Gửi lại request cùng idempotency key và thử gửi từ kênh khác cùng target.
6. Quan sát queue, worker, database và provider resource IDs.
7. Khôi phục portal và xác nhận trạng thái tương ứng.
8. Kiểm tra audit và không còn resource orphan.

**Điểm dừng:** dữ liệu, production runtime, quota hoặc quyền truy cập bị ảnh hưởng ngoài phạm vi; có dấu hiệu duplicate resource hoặc policy bypass. Không tiến hành tiêm lỗi production thiếu quy trình phê duyệt.

**Giới hạn bài thử:** nó chỉ chứng minh khả năng chịu lỗi **frontend**, không chứng minh API hoặc operation database có HA. Cần game day riêng cho từng failure domain.

## 21. Bài tập tình huống: preview environment không cần ai mở portal

### 21.1. Bối cảnh

Công ty có 25 team và một IDP với portal duy nhất. Developer mở pull request cho **billing-api**, sau đó phải vào portal chọn team, PR và bấm **Create Preview**. Preview gồm một namespace, database thử nghiệm, Deployment, DNS/TLS và một URL; tự dọn sau **72 giờ**. Chỉ được có tối đa **3 preview đang hoạt động mỗi team**.

Khi frontend portal lỗi, developer không thể tạo preview dù CI/CD, Kubernetes và cloud provider vẫn sẵn sàng. Một nhóm đề xuất script tự gọi cloud API bằng admin key để bỏ qua portal.

### 21.2. Nhiệm vụ thiết kế

1. Vẽ kiến trúc để **portal, CLI và CI pipeline** cùng sử dụng một capability tạo preview.
2. Định nghĩa request/response và **operation lifecycle**, gồm PENDING, RUNNING, WAITING_EXTERNAL, SUCCEEDED, FAILED và NEEDS_ATTENTION.
3. Chọn **logical resource ID** dựa trên repository, pull request và environment. Đề xuất idempotency scope để một PR không tạo hai preview.
4. Thiết kế authentication cho CLI user và CI bot, giới hạn bot chỉ được dùng profile preview.
5. Thiết kế quota reservation nguyên tử khi hai PR cùng tranh suất thứ ba.
6. Định nghĩa completion conditions: DatabaseReady, WorkloadReady, DNSReady, TLSReady và SmokeTestPassed.
7. Quyết định desired config được quản lý bởi GitOps hay workflow trực tiếp, chỉ định owner rõ cho Deployment fields.
8. Thiết kế cleanup theo TTL độc lập portal và kiểm tra retention/ownership trước xóa.
9. Xử lý provider timeout sau khi đã tạo DB và event PR bị gửi trùng/đến muộn.
10. Định nghĩa cách tra cứu trạng thái từ portal/CLI/pipeline khi frontend hỏng.
11. Lập ma trận các trường hợp security: fork PR không đáng tin, bot token bị lộ, user không thuộc team, quota đầy.
12. Chọn phép đo kỹ thuật và developer experience để kiểm chứng cải thiện.

### 21.3. Phương án tham khảo

Một thiết kế có thể như sau:

- **Self-service API** nhận request đã xác thực và chuẩn hóa resource ID theo team/repository/PR. Không tin ownerTeam hay PR context chỉ do client cung cấp.
- **Policy engine** kiểm tra quyền user hoặc bot, profile preview, môi trường, quota. Reservation quota được thực hiện bằng transaction/atomic primitive phù hợp.
- **Operation store + outbox** ghi request bền vững và kích hoạt workflow; API trả 202 cùng operation ID.
- **CI automation** dùng workload identity ngắn hạn gắn với repository/PR, không dùng session cookie hay cloud admin key.
- **Workflow** tạo namespace/DB/DNS theo logical ID, ghi external IDs/checkpoint, chờ provider Ready; deployment dùng GitOps nếu desired state do Git sở hữu.
- **Observer** xác minh DNS/TLS/Deployment và smoke test, chỉ báo SUCCEEDED khi thỏa completion contract.
- **Portal/CLI/CI** đọc status API và resource links theo quyền; portal không tham gia vào thời gian thực thi của worker.
- **TTL controller/cleanup job** tự dọn preview sau 72 giờ theo owner/retention; báo cảnh báo nếu cleanup kẹt, giải phóng quota theo bằng chứng.
- **Failure handling** dùng observe-before-retry, event dedup, retry budget và NEEDS_ATTENTION nếu trạng thái provider không rõ.
- **Metrics** gồm submit-to-ready, completion rate, preview reuse/dedup rate, cleanup lag, policy denial, support ticket rate và thời gian developer chờ preview.

**Không sử dụng script admin key bỏ qua IDP** chỉ để có đường thay thế. Phương án ấy tạo một backend provisioning không được bảo vệ bằng cùng policy/quota/audit, khiến khó kiểm soát blast radius.

### 21.4. Đánh giá thiết kế bằng ba câu hỏi

- Nếu portal biến mất khỏi sơ đồ, **ai tiếp tục nhận ý định và vận hành operation**?
- Nếu người dùng thay đổi từ portal sang CLI, **kết quả, quyền và resource ID có giữ nguyên không**?
- Nếu cả portal và API cùng hỏng, **những controller/workload nào vẫn độc lập**, và có đường phục hồi chính thức được kiểm soát không?

Một thiết kế trả lời được cả ba câu hỏi sẽ có khả năng chống “portal-only dependency” tốt hơn việc chỉ thêm một giao diện thứ hai.

## 22. Checklist kiến trúc trước khi phát hành golden path

1. **Định nghĩa capability:** thao tác tạo/cập nhật/xóa có hợp đồng độc lập UI?
2. **Kênh:** portal, CLI, Git/CI automation cần hỗ trợ những action nào, có tài liệu chính thức?
3. **Authentication:** tương tác người dùng và workload automation có cơ chế token phù hợp?
4. **Authorization:** policy/quota/owner được kiểm tra ở backend và target, không chỉ frontend?
5. **Template schema:** một nguồn versioned cho input/default/completion conditions?
6. **API semantics:** phân biệt accepted, created, applied, ready và verified?
7. **Durable operation:** đã commit operation trước 202, có outbox và checkpoints?
8. **Idempotency:** cùng request, khác kênh cùng target và provider timeout không tạo trùng?
9. **Status interface:** client rời đi vẫn đọc được operation và error reason?
10. **Declarative ownership:** portal và GitOps có ghi đúng authoritative desired state?
11. **Background lifecycle:** cleanup/rotation/reconcile không cần browser session?
12. **Security:** bot identity, CI fork, secret scope, break-glass và audit có kiểm soát?
13. **Failure domains:** có phân biệt portal outage, API outage, queue outage và runtime?
14. **Graceful degradation:** read-only/paused/unknown được thể hiện trung thực?
15. **Operator recovery:** có resume, reconcile, cancel an toàn và runbooks?
16. **Consistency:** search/catalog stale không gây cấp quyền hoặc tạo resource sai?
17. **Observability:** mỗi kênh liên kết đến operation ID, logs, resources và completion evidence?
18. **DevEx:** time-to-ready, time-to-first-deploy, ticket rate và tính hữu ích của portal/CLI được đo?
19. **Contract tests:** CLI/automation vẫn hoạt động khi nâng UI/API một cách tương thích?
20. **Game day:** đã kiểm tra frontend mất, user thoát và retry cross-channel?

## 23. Tổng kết

Một **Internal Developer Platform** có developer portal đẹp chưa chắc là một nền tảng tự phục vụ đáng tin cậy. Nếu mọi action phải đi qua cùng một màn hình, cùng một phiên đăng nhập trình duyệt hoặc cùng một handler frontend, portal trở thành **nút thắt về tự động hóa, khả năng phục hồi và trải nghiệm developer**.

Hướng kiến trúc phù hợp là **đưa capability và policy ra khỏi giao diện**: portal là một client; CLI, CI/CD, GitOps và automation là những đường tương tác được hỗ trợ; self-service API, operation store và workflow giữ ngữ nghĩa chung; provider adapters thực thi side effects; controller/observer đưa trạng thái thực về kết quả có thể kiểm chứng.

Điều quan trọng là **không đổi một phụ thuộc portal-only thành nhiều đường bypass nguy hiểm**. Nền tảng vẫn cần nguồn dữ liệu có thẩm quyền, danh tính và quyền rõ ràng, quota nhất quán, trạng thái operation bền vững, chống tạo trùng, audit xuyên kênh và kế hoạch phục hồi khi shared backend hỏng.

Khi các nguyên tắc này được áp dụng, developer có thể **khám phá qua portal, thao tác bằng CLI, tự động tạo preview từ CI, thay desired state qua Git và theo dõi kết quả ở bất kỳ kênh phù hợp nào**. IDP vẫn vận hành như **một sản phẩm nội bộ thống nhất**, thay vì một tập hợp những nút bấm bắt buộc phải có người mở trình duyệt.
