# Quyền trên portal không khớp quyền thực tế của hệ thống thực thi

Một developer đăng nhập vào portal của Internal Developer Platform (IDP), chỉ nhìn thấy các thao tác được phép theo vai trò của mình. Họ không có quyền xóa production database nên nút Delete không xuất hiện. Tuy nhiên, backend provisioning service chạy bằng một service account có quyền quản trị rộng trên cloud provider. Khi developer gọi trực tiếp endpoint API hoặc gửi lại một request cũ, backend vẫn thực hiện thao tác xóa vì chỉ kiểm tra quyền của service account. Giao diện đã ẩn chức năng, nhưng hệ thống thực thi vẫn chấp nhận hành động vượt quyền.

Một tình huống khác xảy ra theo chiều ngược lại. Portal xác nhận developer có quyền deploy một service, nhưng worker xử lý job dùng workload identity thiếu quyền ghi vào namespace đích. Request hiển thị “đã được chấp nhận”, sau đó thất bại trong execution plane. Developer không biết lỗi đến từ policy, Kubernetes RBAC, cloud IAM hay identity của worker. Team platform phải can thiệp thủ công và trạng thái trên portal không còn phản ánh thực tế.

Đây là nhóm sự cố **quyền trên portal không khớp quyền thực tế của hệ thống thực thi**. Nguyên nhân thường nằm ở việc coi role trên giao diện là authorization boundary, dùng service account dùng chung quá rộng, không truyền đúng danh tính/ủy quyền qua các bước bất đồng bộ, hoặc không đồng bộ policy giữa portal, orchestrator và provider. Hậu quả có thể là privilege escalation, cross-tenant access, thao tác ngoài ý muốn, request thất bại, audit không truy vết được và mất niềm tin vào self-service.

Bài này hướng dẫn nhận diện, thiết kế phòng ngừa, điều tra và khắc phục authorization mismatch trong IDP. Trọng tâm là phân biệt người yêu cầu, principal được ủy quyền, identity thực thi và resource scope; đặt kiểm tra quyền tại backend; truyền context an toàn qua workflow; và xác minh quyền ở hệ thống đích trước khi thay đổi tài nguyên.

Một **Internal Developer Platform** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** khám phá service catalog, template, self-service API, chính sách bảo vệ, vận hành nền tảng và cách đo trải nghiệm nhà phát triển. Bài thuộc chương **Sai lầm và sự cố**, tập trung vào một lỗi bảo mật và vận hành quan trọng khi quyền hiển thị trên portal không tương ứng với quyền của execution plane.

Các principal, policy, API, role và log trong bài là ví dụ minh họa. Tên dịch vụ và cách tích hợp IAM thực tế phụ thuộc cloud provider, Kubernetes distribution, CI/CD platform và policy architecture của tổ chức.

> **Nguyên tắc:** Portal có thể cải thiện trải nghiệm bằng cách chỉ hiển thị hành động phù hợp, nhưng quyết định cho phép phải được thực thi ở backend và hệ thống đích. Không suy ra quyền của người dùng từ quyền của service account; không tin vào role hoặc resource scope do client tự gửi; và phải giữ được bằng chứng ai yêu cầu, ai phê duyệt, identity nào thực thi hành động nào trên tài nguyên nào.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt authentication, authorization, UI visibility và execution permission.
2. Mô tả các principal trong một workflow IDP: requester, approver, orchestrator, worker và workload identity.
3. Nhận diện các dạng mismatch giữa portal, backend, policy engine và hệ thống đích.
4. Giải thích rủi ro confused deputy, privilege escalation, confused identity và cross-tenant access.
5. Thiết kế authorization check theo subject, action, resource và context.
6. Phân biệt quyền người dùng với quyền service account.
7. Chọn mô hình delegated authorization hoặc controlled service execution.
8. Truyền identity/authorization context an toàn qua asynchronous jobs.
9. Xử lý token audience, expiry, revocation và re-authorization.
10. Thiết kế resource ownership, tenant scope và least privilege.
11. Xây dựng policy enforcement points và policy decision points.
12. Đồng bộ role/policy với IAM, Kubernetes RBAC, CI/CD và cloud provider.
13. Thiết kế audit trail có thể truy vết end-to-end.
14. Điều tra và khoanh vùng authorization mismatch.
15. Kiểm thử negative cases, direct API access, cross-tenant và role revocation.
16. Xây dựng runbook, guardrails và quy trình phục hồi sau sự cố.

## 2. Authentication, authorization và UI visibility khác nhau

Ba khái niệm này thường bị gộp khi thiết kế portal.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Authentication | Ai đang đăng nhập? | OIDC xác thực developer |
| Authorization | Principal này được làm action gì trên resource nào? | Developer được deploy service thuộc team mình vào dev namespace |
| UI visibility | Portal nên hiển thị nút, menu hoặc dữ liệu nào? | Ẩn nút Delete với role Developer |
| Execution permission | Identity nào có quyền thực hiện thao tác tại hệ thống đích? | Worker workload identity được cập nhật một namespace cụ thể |

### 2.1. UI visibility là lớp trải nghiệm

Ẩn nút giúp người dùng không chọn nhầm thao tác và giảm lỗi UX. Nhưng endpoint vẫn phải kiểm tra quyền khi nhận request. Người dùng có thể gọi API trực tiếp, sửa payload, replay request hoặc dùng một client khác.

### 2.2. Backend authorization là lớp bắt buộc

API/orchestrator phải xác minh:
- Identity đã được xác thực.
- Action được yêu cầu.
- Resource và tenant scope.
- Role/relationship/attributes hiện hành.
- Policy áp dụng.
- Trạng thái workflow và điều kiện phê duyệt.

### 2.3. Execution permission là quyền tại hệ thống đích

Cloud IAM, Kubernetes RBAC, database grants, SCM permissions và CI runner permissions quyết định operation có được thực hiện hay không. Backend authorization không thay thế kiểm soát ở execution plane.

### 2.4. Hai lớp cần nhất quán về ý nghĩa

Backend có thể cho phép request vào workflow nhưng provider từ chối khi thực thi. Đây có thể là một thiết kế hợp lệ nếu portal thể hiện rõ “accepted/pending execution”, nhưng không được báo “completed” trước khi hệ thống đích xác nhận.

## 3. Mô hình principal trong một workflow IDP

Một workflow self-service thường có nhiều danh tính khác nhau.

| Principal | Vai trò | Câu hỏi authorization |
| --- | --- | --- |
| Requester | Người khởi tạo yêu cầu | Có được yêu cầu action này trên resource này không? |
| Approver | Người đưa ra quyết định | Có thẩm quyền approve scope/risk này không? |
| Portal backend | API nhận request | Có được tạo workflow thay mặt requester không? |
| Orchestrator | Điều phối các stage | Có được gọi worker/action tiếp theo không? |
| Worker | Thực hiện một operation | Có được chạy operation cụ thể không? |
| Workload identity | Credential của workload | Quyền tại provider/cluster có đúng scope không? |
| Resource owner | Chủ sở hữu resource | Có quyền quản lý hoặc phê duyệt theo policy không? |
| Break-glass principal | Danh tính khẩn cấp | Có được kích hoạt trong điều kiện đặc biệt và có audit không? |

### 3.1. Requester không nhất thiết là executor

Developer có thể yêu cầu tạo database; một controller thực hiện provision bằng workload identity. Audit phải ghi cả người yêu cầu lẫn identity thực thi.

### 3.2. Executor không tự động thừa hưởng quyền requester

Một service account có quyền tạo database không có nghĩa mọi developer có thể yêu cầu tạo mọi database. Backend phải xác định requester có quyền yêu cầu operation trên resource scope đó.

### 3.3. Approver là principal riêng

Không dùng danh tính requester làm approver. Approval phải gắn với người/nhóm có thẩm quyền, policy version, scope và thời điểm.

### 3.4. Resource owner không đồng nghĩa platform operator

Ownership metadata có thể xác định người chịu trách nhiệm service, nhưng không tự cấp quyền quản trị cloud hoặc namespace. Phân biệt relationship/ownership với administrative permission.

## 4. Các dạng quyền không khớp thường gặp

| Dạng mismatch | Biểu hiện | Rủi ro |
| --- | --- | --- |
| UI-only authorization | Nút bị ẩn nhưng API vẫn thực hiện | Bypass UI, privilege escalation |
| Overprivileged executor | Worker dùng service account quyền rộng | Confused deputy, blast radius lớn |
| Underprivileged executor | Portal cho phép nhưng provider từ chối | Request fail, retry và support toil |
| Stale authorization | Role đã revoke nhưng cache/session còn hiệu lực | Quyền tồn tại lâu hơn dự kiến |
| Wrong resource scope | Quyền đúng nhưng áp dụng nhầm tenant/namespace | Cross-team/cross-tenant access |
| Identity loss | Job async không giữ requester/approval context | Không thể kiểm tra đúng policy |
| Identity substitution | Worker dùng principal không đúng với operation | Audit sai, quyền vượt scope |
| Policy drift | Portal và provider dùng policy khác nhau | Kết quả cho phép/từ chối không nhất quán |
| Ownership drift | Catalog owner khác owner ở hệ thống đích | Routing/approval sai |
| State mismatch | Portal báo complete trước provider verification | False success, hành động chưa hoàn tất |

### 4.1. Một request có thể đồng thời có nhiều mismatch

Ví dụ worker dùng service account quá rộng, job thiếu tenant binding và audit chỉ ghi tên service account. Khi có sự cố, khó xác định ai đã yêu cầu thao tác trên resource của team nào.

### 4.2. Không phải mọi provider denial là bug bảo mật

Provider có thể từ chối đúng vì quota, IAM hoặc policy thay đổi. Cần xác định mismatch là policy bug, permission drift, thiếu quyền hợp lệ hay dữ liệu context sai.

### 4.3. Mismatch phải được phân loại theo stage

Một workflow có thể được authorize đúng lúc submit nhưng mất quyền trước lúc worker chạy. Ghi decision và context theo từng stage quan trọng.

## 5. Portal không phải security boundary

Một lỗi thiết kế phổ biến là chỉ kiểm tra role trong frontend hoặc chỉ dựa vào menu/route.

~~~mermaid
flowchart TD
    U["Developer browser"] --> UI["Portal UI"]
    UI -->|Button hidden or shown| UX["User experience"]
    U -->|Direct API / modified request| API["Backend API"]
    API --> AUTH["Server-side authorization"]
    AUTH -->|Allow| ORCH["Orchestrator"]
    AUTH -->|Deny| STOP["403 / policy denial"]
    ORCH --> PEP["Execution policy enforcement"]
    PEP --> TARGET["Cloud / Kubernetes / CI / Database"]
~~~

### 5.1. Direct API access

Người dùng có thể gọi API bằng curl/SDK, sửa HTTP request, replay request hoặc dùng endpoint cũ. Mọi endpoint có side effect phải enforce authorization phía server.

### 5.2. IDOR và object-level authorization

Không chỉ kiểm tra role “Developer”. Cần kiểm tra requester có quyền trên đúng object/resource ID. Thay serviceId trong request không được phép mở quyền sang service của team khác.

### 5.3. Không tin client-supplied role

Không chấp nhận role=admin, teamId, namespace hoặc ownerId do browser gửi như nguồn sự thật. Resolve từ identity provider, membership/ownership registry và policy service có thẩm quyền.

### 5.4. Frontend guard chỉ là defense-in-depth cho UX

Frontend có thể ẩn hành động không phù hợp và tránh tạo request không hợp lệ. Backend vẫn phải kiểm tra độc lập và trả lỗi có reason code phù hợp.

## 6. Service account quá rộng và lỗi confused deputy

Confused deputy xảy ra khi một thành phần có quyền cao bị người khác lợi dụng để thực hiện hành động mà requester không có quyền làm.

### 6.1. Ví dụ

- Portal backend có quyền wildcard trên cloud project.
- Developer chỉ có quyền quản lý service thuộc team mình.
- Developer gửi request chứa project/resource ID của team khác.
- Backend dùng credential của chính nó để thực hiện operation mà không kiểm tra quyền requester.
- Provider chấp nhận vì service account có quyền rộng.

Backend trở thành deputy có quyền cao nhưng không kiểm tra đầy đủ authority của người nhờ nó.

### 6.2. Tác động

- Đọc/ghi/xóa resource ngoài scope.
- Tạo IAM binding hoặc secret access không hợp lệ.
- Deploy vào namespace của team khác.
- Truy cập dữ liệu cross-tenant.
- Thay đổi policy hoặc ownership.
- Audit ghi service account thay vì người yêu cầu thực sự.

### 6.3. Giảm quyền executor

Tách workload identity theo capability, environment và resource scope. Ví dụ worker database development chỉ có quyền provision trong project/namespace dành cho development, không có quyền quản trị production IAM.

### 6.4. Không dùng một service account cho mọi workflow

Nếu portal service account vừa tạo repository, vừa sửa cluster RBAC, vừa cấp database, compromise một endpoint có thể ảnh hưởng toàn bộ platform. Chia identity và permission theo operation boundary.

## 7. Chọn mô hình delegated authorization

Có hai mô hình thường gặp; lựa chọn phụ thuộc provider và workflow.

### 7.1. Delegated execution

Backend dùng token/delegation đại diện requester hoặc token exchange có scope giới hạn. Hệ thống đích có thể kiểm tra quyền của user hoặc delegated principal.

Ưu điểm:
- Authority gắn với user/request.
- Provider audit có thể ghi principal rõ hơn.
- Revocation/consent có thể được áp dụng theo token semantics.

Hạn chế:
- Token lifecycle và audience phức tạp.
- Một số provider không hỗ trợ delegation.
- User token không nên được lưu lâu cho job async.
- Cần thiết kế refresh/re-auth và failure behavior.

### 7.2. Controlled service execution

Worker dùng workload identity riêng để thực hiện operation. Backend/policy layer kiểm tra requester có quyền yêu cầu operation và giới hạn operation/resource scope trước khi worker thực thi.

Ưu điểm:
- Phù hợp controller/automation.
- Không cần giữ user credential dài hạn.
- Có thể cấp quyền nhỏ theo capability.

Hạn chế:
- Dễ thành confused deputy nếu backend check thiếu.
- Provider audit có thể chỉ thấy workload identity.
- Cần audit mapping requester → authorized job → executor.
- Service account scope phải được kiểm soát chặt.

### 7.3. Mô hình lai

Có thể dùng requester identity để quyết định quyền và workload identity để thực thi một operation đã được ủy quyền có scope cụ thể. Điều quan trọng là authorization decision phải gắn với job/resource/action, không phải một quyền chung chung của portal.

### 7.4. Không forward access token tùy tiện

Không chuyển nguyên user access token tới mọi worker/provider. Token phải có audience đúng, scope tối thiểu, expiry ngắn và được dùng theo contract. Nếu provider không phải audience hợp lệ, dùng token exchange hoặc service identity có delegation metadata phù hợp.

## 8. Authorization theo subject, action, resource và context

Một quyết định quyền cần đủ ngữ cảnh.

~~~text
Authorization decision =
  subject
  + action
  + resource
  + context
  + policy version
~~~

### 8.1. Subject

Ai đang yêu cầu hoặc thực thi? Ví dụ user ID, group, workload identity, service principal.

### 8.2. Action

Hành động cụ thể nào? create, read, update, delete, deploy, bind-identity, approve, rotate-secret không nên gộp thành “manage”.

### 8.3. Resource

Resource nào, thuộc tenant/team/environment/project/namespace nào? Resolve canonical ID ở backend; không chỉ tin display name.

### 8.4. Context

Có thể gồm:
- Environment.
- Service class.
- Data/risk classification.
- Request state.
- Approval state.
- Resource ownership.
- Network/device/session context nếu policy yêu cầu.
- Time/expiry.
- Change window.

### 8.5. Deny by default

Nếu thiếu subject, resource scope, policy decision hoặc required context, từ chối operation hoặc đưa vào trạng thái cần xác minh. Không fallback sang quyền rộng của service account.

## 9. RBAC, ABAC và relationship-based access

Một hệ thống IDP thường cần kết hợp nhiều kiểu authorization.

| Mô hình | Dựa trên | Ví dụ |
| --- | --- | --- |
| RBAC | Role và permission | PlatformOperator được xem provisioning queue |
| ABAC | Attributes của subject/resource/context | Developer chỉ deploy dev workload có risk class phù hợp |
| ReBAC | Quan hệ giữa principal và resource | Thành viên team được sửa service thuộc team |
| Policy-as-code | Quy tắc tập trung, versioned | Production delete cần approval độc lập |

### 9.1. RBAC đơn thuần có thể quá thô

Role Developer không cho biết developer thuộc team nào, service nào, environment nào hoặc resource có dữ liệu nhạy cảm không.

### 9.2. Relationship/ownership phải có source of truth

Membership và ownership có thể thay đổi. Dùng registry có effective date, lifecycle và reconciliation; tránh hardcode danh sách team trong frontend.

### 9.3. Attributes phải được tin cậy

Không lấy environment=dev từ payload nếu client có thể đổi thành dev để vượt policy production. Resolve từ canonical resource record hoặc deployment target registry.

### 9.4. Policy version cần được audit

Mỗi decision nên ghi policy ID/version và reason code. Khi policy đổi, có thể giải thích vì sao request hôm qua được phép nhưng hôm nay bị từ chối.

## 10. Authorization ở từng lớp kiến trúc

Một kiến trúc an toàn có nhiều enforcement points.

| Layer | Trách nhiệm | Kiểm tra chính |
| --- | --- | --- |
| Portal UI | Hiển thị hành động phù hợp | UX hints, không phải security boundary |
| API gateway | Xác thực request/token | Issuer, audience, expiry, signature |
| Backend API | Authorization request | Subject/action/resource/context |
| Orchestrator | Kiểm tra job và state transitions | Requester, approval, scope, replay |
| Worker | Chỉ thực hiện operation được giao | Job binding, capability, target scope |
| Policy engine | Quyết định policy tập trung | Versioned allow/deny + reason |
| Provider/cluster | Enforcement cuối tại resource | IAM/RBAC/ACL/native policy |
| Audit pipeline | Ghi lại quyết định và execution | Principal, action, resource, outcome |

### 10.1. Policy decision point và policy enforcement point

Policy Decision Point (PDP) đánh giá policy và trả quyết định. Policy Enforcement Point (PEP) chặn hoặc cho phép request dựa trên quyết định đó. Một hệ thống có thể đặt PDP trong policy service và PEP ở API, orchestrator, worker hoặc admission controller.

### 10.2. Không để worker tự suy policy

Worker nhận một job có operation cụ thể, không tự đoán quyền từ tên queue hoặc payload do client gửi. Nó cần kiểm tra job signature/integrity và context được backend tin cậy tạo.

### 10.3. Provider vẫn là enforcement cuối

Nếu provider hỗ trợ IAM/RBAC/native authorization, cấu hình để giới hạn blast radius. Policy của portal không thể thay thế permission boundary tại cloud/cluster.

### 10.4. Failure mode của policy service

Nếu PDP unavailable:
- Với action nhạy cảm, fail closed hoặc queue chờ policy decision theo thiết kế.
- Với read-only low-risk, có thể có fallback được phê duyệt rõ ràng.
- Không fallback mặc định sang allow.
- Ghi trạng thái policy unavailable và correlation ID.

## 11. Đồng bộ quyền giữa portal và execution plane

Permission drift có thể xảy ra khi các hệ thống quản lý role riêng biệt.

### 11.1. Các nguồn quyền

- Identity provider groups.
- HR/team membership system.
- Service catalog ownership.
- Platform RBAC.
- Cloud IAM.
- Kubernetes RBAC.
- CI/CD project roles.
- Database grants.
- Secret manager policies.

### 11.2. Xác định source of authority

Mỗi loại quyền phải có owner và nguồn có thẩm quyền. Ví dụ membership thuộc identity/team directory; service ownership thuộc catalog governance; cloud role binding thuộc IAM controller.

### 11.3. Desired state và observed state

Lưu desired permission từ policy/registry và observed permission từ provider. Reconciliation phát hiện:
- Binding thiếu.
- Binding thừa.
- Role sai scope.
- Owner drift.
- Revocation chưa áp dụng.
- Permission thủ công ngoài workflow.

### 11.4. Không tự động sửa drift nguy hiểm khi chưa hiểu nguồn

Nếu provider có binding thủ công được phê duyệt cho incident, controller không nên xóa ngay mà không kiểm tra exception/ownership. Drift cần classification, owner và remediation policy.

### 11.5. Reconciliation phải có audit

Ghi expected state, observed state, diff, decision, action, actor/executor và result. Với destructive correction, yêu cầu approval hoặc staged remediation theo policy.

## 12. Identity propagation qua workflow bất đồng bộ

Portal thường tạo job rồi worker thực hiện sau vài giây hoặc vài giờ. Quyền có thể thay đổi trong khoảng đó.

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant P as Portal API
    participant A as Authorization/PDP
    participant Q as Job Queue
    participant W as Worker
    participant X as Cloud/Cluster
    U->>P: Request action on resource
    P->>A: Check subject + action + resource + context
    A-->>P: Allow + policy version + scope
    P->>Q: Enqueue signed job with decision reference
    Q->>W: Deliver job
    W->>A: Re-check authorization / job validity
    A-->>W: Allow or deny
    W->>X: Execute with scoped workload identity
    X-->>W: Operation result
    W-->>P: Status + audit correlation
~~~

### 12.1. Lưu authorization context đáng tin cậy

Job có thể tham chiếu:
- Requester principal ID.
- Tenant/team/resource canonical ID.
- Action.
- Approval reference.
- Policy decision ID/version.
- CreatedAt/expiry.
- Idempotency key.
- Request/journey correlation ID.

Không tin các field này nếu job có thể bị client sửa; ký job hoặc chỉ cho worker đọc từ queue/store đáng tin cậy.

### 12.2. Re-authorize lúc thực thi

Nếu membership bị revoke, resource chuyển owner hoặc policy đổi trong lúc job chờ, worker cần áp dụng quy tắc re-authorization. Đặc biệt với action nhạy cảm hoặc job có delay dài.

### 12.3. Snapshot vs current policy

Có hai nhu cầu:
- Giữ decision snapshot đã approve để workflow có thể hoàn tất nhất quán.
- Re-check current policy để chặn operation khi quyền/risks đã thay đổi.

Chọn theo loại action và policy. Có thể yêu cầu cả decision snapshot còn hiệu lực lẫn current safety check. Không dùng snapshot cũ như giấy phép vĩnh viễn.

### 12.4. Expiry và cancellation

Job cần expiry, cancel semantics và xử lý khi quyền hết hạn. Không để request pending vô thời hạn rồi thực thi nhiều ngày sau với context đã lỗi thời.

### 12.5. Không giữ user token dài hạn trong queue

Ưu tiên decision reference, short-lived delegated token hoặc workload identity. Không lưu bearer token lâu trong message, dead-letter queue hoặc logs.

## 13. Token, audience, scope và credential lifecycle

Token là credential có authority cụ thể.

### 13.1. Kiểm tra token

Backend cần xác minh theo protocol:
- Issuer/trust domain.
- Signature/key rotation.
- Audience.
- Expiry/not-before.
- Subject/client identity.
- Scope/claims cần thiết.
- Token type và intended use.

### 13.2. Audience separation

Token dành cho portal API không tự động hợp lệ với cloud provider hoặc Kubernetes API. Không chuyển token tới service khác nếu audience/contract không cho phép.

### 13.3. Scope tối thiểu

Delegated token hoặc workload credential chỉ nên có action/resource scope cần thiết. Tránh token quản trị toàn project nếu operation chỉ tạo resource trong một namespace.

### 13.4. Short-lived credentials

Dùng workload identity federation hoặc token ngắn hạn khi nền tảng hỗ trợ. Tránh static keys lâu dài trong environment variables, config map hoặc queue payload.

### 13.5. Revocation và cache

Token có thể chưa bị revoke tức thời ở mọi provider. Đặt TTL/cache theo risk, kiểm tra revocation/authorization ở thời điểm cần thiết và có cơ chế disable identity khi sự cố.

### 13.6. Không log token

Audit ghi token ID/fingerprint phù hợp nếu cần correlation, nhưng không ghi raw bearer token, private key, secret hoặc credential payload.

## 14. Resource scope, tenant isolation và ownership

Authorization phải gắn với resource thật và tenant boundary.

### 14.1. Resolve resource từ canonical registry

Ví dụ client gửi serviceId. Backend tra:
- Service canonical ID.
- Owning team/tenant.
- Environment.
- Resource/project/namespace.
- Data classification.
- Lifecycle status.

Không tin client gửi đồng thời serviceId và teamId rồi coi hai field khớp nhau.

### 14.2. Tenant binding bất biến trong job

Sau khi backend xác định resource thuộc tenant nào, bind tenant ID vào job context có integrity protection. Worker phải kiểm tra target resource thuộc đúng tenant đó.

### 14.3. Cross-tenant negative tests

Một developer của team A thử đọc/update/delete resource team B phải bị từ chối ở API và execution plane. Kiểm tra cả object ID, nested resources và indirect references.

### 14.4. Ownership transfer

Khi service chuyển team, xác định:
- Thời điểm hiệu lực.
- Request đang pending.
- Approval cũ còn hợp lệ không.
- Permission binding nào cần đổi.
- Resource owner ở provider có cần cập nhật.
- Audit history giữ mapping cũ/mới ra sao.

### 14.5. Namespace/project name không phải identity

Tên có thể trùng hoặc thay đổi. Dùng canonical provider resource ID và verified tenant mapping.

## 15. Quyền theo action và risk

Không gộp các action nhạy cảm vào permission “manage”.

| Action | Ví dụ guardrail |
| --- | --- |
| Read metadata | Team membership/resource visibility |
| Create dev resource | Approved profile, quota, owner |
| Update configuration | Resource ownership và allowed fields |
| Deploy | Environment, service ownership, policy checks |
| Bind identity | Least privilege, approved role set |
| Read secret | Explicit secret access policy, audit |
| Delete resource | Ownership, lifecycle, confirmation/approval |
| Change IAM/policy | Restricted admin role, independent review |
| Production change | Risk-based approval and verification |
| Break glass | Time-bound, reason, audit, post-review |

### 15.1. Separate duties

Người yêu cầu không tự approve action rủi ro cao nếu policy yêu cầu independent approval. Worker không được tự cấp quyền cho chính workload identity của mình.

### 15.2. Step-up authorization

Với action nhạy cảm, có thể yêu cầu re-authentication, stronger approval hoặc confirmation. Xác định rõ risk threshold.

### 15.3. Policy reason dễ hiểu

Deny response nên có reason code và next action không tiết lộ policy internals hoặc thông tin nhạy cảm. Ví dụ RESOURCE_OUT_OF_TEAM_SCOPE hoặc APPROVAL_REQUIRED.

### 15.4. Không biến support role thành admin mặc định

Support cần khả năng chẩn đoán; không nhất thiết cần quyền đọc secret hoặc sửa production resource. Dùng delegated, time-bound access có audit.

## 16. Authorization decision và API contract

API contract nên làm rõ identity và resource context.

Ví dụ request body chỉ chứa dữ liệu nghiệp vụ; backend lấy requester từ authenticated context:

~~~json
{
  "serviceId": "svc-rentals-api",
  "environment": "development",
  "databaseProfile": "standard",
  "requestedAction": "provision"
}
~~~

Backend resolve owner/tenant từ registry, kiểm tra policy rồi tạo job. Không nhận requesterRole, effectiveUser, tenantId hoặc isAdmin từ client như nguồn authority.

Một decision record minh họa:

~~~json
{
  "decisionId": "dec-7f3a",
  "decision": "allow",
  "subject": {
    "type": "user",
    "id": "usr-opaque-42"
  },
  "action": "database.provision",
  "resource": {
    "id": "svc-rentals-api",
    "tenantId": "team-rentals",
    "environment": "development"
  },
  "policy": {
    "id": "database-dev-standard",
    "version": "v4"
  },
  "constraints": {
    "profile": "standard",
    "maxTtlHours": 72
  },
  "expiresAt": "2026-12-01T10:00:00Z"
}
~~~

### 16.1. Allow có thể kèm constraints

Decision có thể là allow trong một scope cụ thể: profile, namespace, quota, TTL, region hoặc required approval. Worker phải enforce constraints, không chỉ đọc boolean allow.

### 16.2. Deny và indeterminate

Phân biệt:
- Deny: policy xác định không cho phép.
- Indeterminate/error: không thể đưa ra quyết định đáng tin, ví dụ PDP unavailable.
- Not applicable: policy không áp dụng; cần workflow rule rõ.

Không biến PDP error thành allow.

### 16.3. Idempotency và replay

Request/job cần idempotency key và state transition hợp lệ. Một job đã hoàn thành hoặc bị revoke không được replay để lặp lại side effect trái phép.

## 17. Cache, revocation và time-of-check/time-of-use

Quyền được kiểm tra tại một thời điểm có thể không còn đúng khi operation thực thi.

### 17.1. TOCTOU

Time-of-check/time-of-use xảy ra khi:
1. Portal kiểm tra developer có quyền.
2. Quyền bị revoke hoặc ownership thay đổi.
3. Worker chạy sau đó vẫn dùng quyết định cũ.

### 17.2. Cache TTL theo risk

Read-only metadata có thể dùng cache dài hơn. Production delete, secret access hoặc IAM mutation cần freshness/revalidation cao hơn. Không dùng một TTL chung cho mọi action.

### 17.3. Invalidate theo sự kiện

Role revocation, team membership change, owner transfer và policy update có thể phát invalidation event. Dù vậy, event delivery có thể trễ; operation nhạy cảm vẫn cần check tại execution time.

### 17.4. Permission snapshot có expiry

Nếu policy cho phép snapshot decision, ghi issuedAt, expiresAt, policyVersion, scope và approval reference. Sau expiry, yêu cầu reauthorization.

### 17.5. Race conditions

Hai request đồng thời có thể cùng pass check trước khi một request xóa hoặc chuyển ownership. Dùng state transition, optimistic concurrency/version check hoặc lock phù hợp cho resource lifecycle.

## 18. Đồng bộ portal role và provider permissions

### 18.1. Permission mapping

Duy trì mapping có owner:

| Portal capability | Backend action | Provider permission |
| --- | --- | --- |
| Create dev database | database.provision | Create database trong project/scope dev |
| Deploy service | service.deploy | Update workload trong namespace được phép |
| Bind workload identity | identity.bind | Attach approved identity role |
| Read service logs | observability.read | Read telemetry trong service scope |
| Delete production resource | resource.delete | Delete permission + independent approval |

### 18.2. Mapping không phải one-to-one

Một portal action có thể cần nhiều provider permissions. Ví dụ deploy cần đọc artifact, cập nhật deployment, đọc rollout status và ghi event. Xác định chính xác các permissions tối thiểu.

### 18.3. Review permission drift

Định kỳ so desired policy với observed IAM/RBAC:
- Role grants không còn cần.
- Binding ngoài quản lý.
- Wildcard permission.
- Service account dùng chung.
- Stale group membership.
- Resource scope rộng hơn thiết kế.

### 18.4. Không chỉ kiểm tra lúc provision

Quyền có thể drift sau khi resource tạo. Kiểm tra khi deploy, rotate, update, delete và khi policy/ownership thay đổi.

## 19. Audit trail: truy vết từ requester tới executor

Audit cần trả lời:
- Ai khởi tạo?
- Ai approve?
- Hệ thống quyết định theo policy nào?
- Identity nào thực thi?
- Action gì trên resource nào?
- Tenant/environment nào?
- Khi nào và qua correlation ID nào?
- Provider trả kết quả gì?
- Có retry/replay hoặc exception không?

Ví dụ audit event:

~~~json
{
  "eventId": "audit-9001",
  "occurredAt": "2026-12-01T09:30:00Z",
  "requestId": "req-42",
  "jobId": "job-42",
  "correlationId": "corr-42",
  "requester": "usr-opaque-42",
  "approver": "group-platform-approvers",
  "executor": "workload-id-db-dev",
  "action": "database.provision",
  "resourceId": "db-rentals-dev-01",
  "tenantId": "team-rentals",
  "policyId": "database-dev-standard",
  "policyVersion": "v4",
  "decision": "allow",
  "executionResult": "success"
}
~~~

### 19.1. Audit decision và execution riêng

Một request có thể được authorize nhưng execution fail; hoặc execution được retry. Ghi decision event và provider execution event riêng, liên kết bằng request/job IDs.

### 19.2. Audit integrity

Dùng storage/retention và access controls phù hợp để hạn chế sửa/xóa trái phép. Đồng bộ timestamp và lưu source identity.

### 19.3. Không log secrets

Không ghi raw token, private key, password, connection string hoặc secret value. Redact payload có thể chứa sensitive fields.

### 19.4. Trace không thay audit

Distributed trace hỗ trợ debug latency/call path; audit record là bằng chứng security/governance. Giữ mục đích và retention riêng.

## 20. Quan sát và cảnh báo authorization mismatch

Một số tín hiệu có thể phát hiện sớm:

- Portal allow nhưng provider deny tăng.
- Backend allow cho resource ngoài requester tenant.
- Worker dùng identity không đúng capability.
- Provider role grants có wildcard hoặc scope rộng bất thường.
- Job được thực thi sau expiry/revocation.
- Resource ownership ở catalog khác provider.
- Request thành công nhưng audit thiếu requester.
- Tỷ lệ 403, 401, policy_indeterminate tăng.
- Portal báo completed nhưng provider state chưa verified.
- Có action nhạy cảm không có approval reference.

### 20.1. Correlate theo request/job

Dashboard cần nối portal decision, PDP response, worker identity và provider result. Nếu chỉ xem HTTP status ở portal, không đủ biết stage nào từ chối.

### 20.2. Alert theo severity và action

Một provider denial trên dev resource có thể là permission drift. Một cross-tenant success hoặc production IAM mutation ngoài policy là sự cố nghiêm trọng hơn. Alert cần phân biệt action/risk/scope.

### 20.3. Theo dõi authorization coverage

Có thể đo tỷ lệ side-effect endpoints có server-side policy enforcement và tỷ lệ execution events có đầy đủ requester/decision correlation. Đây là control coverage, không phải bằng chứng tuyệt đối rằng policy đúng.

## 21. Điều tra sự cố khi portal và execution plane lệch quyền

Một quy trình điều tra:

1. Xác định request/job/resource bị ảnh hưởng.
2. Xác định requester, approver, backend và executor principal.
3. Thu thập policy decision và policy version.
4. Kiểm tra canonical tenant/owner/resource scope.
5. Đối chiếu provider IAM/RBAC thực tế tại thời điểm xảy ra.
6. Kiểm tra cache, token audience/expiry và revocation.
7. Kiểm tra job payload, signature, replay và state transitions.
8. Xác định operation có side effect nào đã hoàn tất.
9. Đánh giá blast radius và các request tương tự.
10. Khoanh vùng, thu hồi quyền/credential nếu cần.
11. Reconcile resource/permission state.
12. Ghi timeline, root cause và corrective actions.

### 21.1. Giữ bằng chứng

Bảo toàn audit logs, policy decisions, provider events, job metadata và configuration version. Không chỉnh sửa log hoặc xóa job trước khi thu thập evidence theo quy trình incident.

### 21.2. Xác định authorization boundary bị bỏ qua

Tìm endpoint nào chỉ kiểm tra UI/role chung, worker nào dùng quyền rộng hoặc stage nào không reauthorize. Tránh chỉ sửa một role mapping nếu nguyên nhân là kiến trúc.

### 21.3. Phân biệt deny hợp lệ và mismatch

Nếu portal allow nhưng provider deny, so sánh policy intent, provider permission và resource state. Có thể backend đã chấp nhận request hợp lệ nhưng worker thiếu quyền cần thiết; không tự động nới provider role.

## 22. Runbook: portal cho phép nhưng provider từ chối

1. Xác nhận request ID, job ID và target resource.
2. Kiểm tra provider error code và stage thất bại.
3. Xác định workload identity thực thi.
4. Đối chiếu expected permission với observed IAM/RBAC.
5. Xác nhận requester authorization và approval còn hiệu lực.
6. Kiểm tra resource scope/tenant binding.
7. Nếu thiếu quyền hợp lệ, cập nhật permission theo least privilege qua change process.
8. Nếu request không còn hợp lệ, deny/cancel job.
9. Retry chỉ khi operation idempotent và state đã reconcile.
10. Cập nhật portal status/reason code và thông báo next action.

Không cấp wildcard/admin permission chỉ để làm request thành công. Xác định quyền nhỏ nhất cần cho operation và scope cụ thể.

## 23. Runbook: portal từ chối nhưng provider identity vẫn có quyền

Đây là tình huống có thể che giấu confused deputy.

1. Tạm dừng endpoint/worker có khả năng thực thi ngoài scope nếu cần.
2. Xác minh provider action đã xảy ra hay chưa.
3. Kiểm tra request trực tiếp, replay và payload tampering.
4. Kiểm tra backend authorization có kiểm tra object-level/tenant scope không.
5. Xác định service account permissions và các workload dùng chung identity.
6. Revoke/rotate credential hoặc thu hẹp role nếu có nguy cơ tiếp tục bị lạm dụng.
7. Tìm các request khác đã thực hiện bằng cùng principal.
8. Reconcile resource, IAM binding và audit records.
9. Sửa enforcement ở API/orchestrator/worker.
10. Chạy negative tests trước khi mở lại capability.

Nếu có evidence truy cập trái phép hoặc cross-tenant, xử lý theo incident response và notification policy của tổ chức.

## 24. Kiểm thử authorization end-to-end

Không chỉ test nút UI. Kiểm tra toàn bộ đường đi từ identity tới provider.

### 24.1. Positive tests

- Developer tạo resource trong scope được phép.
- Owner update service của team mình.
- Approver phê duyệt request thuộc quyền.
- Worker thực hiện job có decision hợp lệ và còn hiệu lực.

### 24.2. Negative tests

- Gọi API trực tiếp khi UI ẩn nút.
- Thay resource ID sang resource team khác.
- Giả mạo team/tenant/role trong payload.
- Dùng token sai audience hoặc hết hạn.
- Replay job đã hoàn thành/cancelled.
- Thực thi job sau khi requester bị revoke.
- Dùng worker identity cho capability khác.
- Thực hiện production action khi thiếu approval.
- Truy cập secret bằng role support không đủ quyền.

### 24.3. Cross-tenant tests

Kiểm tra read, create, update, delete và indirect references qua nested resources. Không chỉ test một endpoint GET.

### 24.4. Revocation/TOCTOU tests

Tạo job pending, revoke membership hoặc đổi ownership, sau đó cho worker xử lý. Kết quả phải theo policy đã định trước, không chạy bằng snapshot cũ vô thời hạn.

### 24.5. Provider contract tests

Trong sandbox, xác minh workload identity thực sự chỉ có quyền cần thiết và provider từ chối các operation ngoài scope. Kiểm tra cả role bindings thực tế, không chỉ policy file.

### 24.6. Test audit completeness

Mỗi test cần xác nhận có requester, executor, action, resource, policy decision/version, timestamp và correlation IDs; không có secret trong logs.

## 25. Bảo vệ workflow bằng policy-as-code

Policy-as-code giúp version, review và test quyết định quyền.

Ví dụ pseudo-policy minh họa:

~~~text
allow database.provision when:
  requester is authenticated
  AND requester belongs to resource.owner_team
  AND resource.environment == "development"
  AND resource.profile in approved_profiles
  AND request.tenant_id == resource.owner_team
  AND quota_check == "pass"
  AND job.expires_at > now
  AND policy_decision is current
~~~

### 25.1. Policy cần input đáng tin

resource.owner_team, environment, risk_class và membership phải được resolve từ trusted sources. Không lấy giá trị client tự khai.

### 25.2. Unit test policy

Test allow/deny cho:
- Role hợp lệ/không hợp lệ.
- Owner đúng/sai.
- Dev/prod.
- Quota pass/fail.
- Approval có/không.
- Expired job.
- Unknown resource.
- Cross-tenant request.

### 25.3. Policy review

Policy change cần owner, reviewer, version, effective date, tests và rollout plan. Với production/privilege changes, áp dụng separation of duties.

### 25.4. Policy decision explanation

Trả reason code có thể hiểu được nhưng không tiết lộ chi tiết nội bộ có thể giúp bypass. Ví dụ hiển thị “Bạn không có quyền quản lý service này; liên hệ owner của team” thay vì toàn bộ policy expression.

## 26. Thiết kế permission theo capability và blast radius

Một worker nên có quyền vừa đủ cho operation cụ thể.

### 26.1. Tách workload identity

Ví dụ:
- idp-db-dev-provisioner.
- idp-service-deployer.
- idp-catalog-sync.
- idp-secret-binding-worker.

Không để một identity duy nhất có quyền quản trị mọi resource.

### 26.2. Tách environment

Development, staging và production có trust boundary khác nhau. Dùng identity/role và account/project/namespace tách biệt khi kiến trúc hỗ trợ.

### 26.3. Scope theo resource

Ưu tiên namespace/project/resource group cụ thể thay vì organization-wide wildcard. Dùng constraints/conditions theo labels hoặc resource attributes nếu provider hỗ trợ.

### 26.4. Giới hạn thời gian và số lượng

Có thể giới hạn:
- Job expiry.
- Resource TTL.
- Quota.
- Concurrent operations.
- Rate limit.
- Approval validity.

Các giới hạn giảm blast radius khi request hoặc credential bị lạm dụng.

### 26.5. Break-glass

Emergency access cần:
- Principal riêng.
- Strong authentication.
- Reason/ticket.
- Time limit.
- Alert.
- Audit.
- Post-incident review.
- Credential revocation/rotation.

Không biến break-glass thành đường đi thường xuyên để né workflow.

## 27. Các anti-pattern phổ biến

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Ẩn nút là đủ bảo mật | Direct API bypass | Server-side authorization |
| Service account quyền admin | Confused deputy/blast radius | Workload identity nhỏ theo capability |
| Dùng role chung Developer | Thiếu object/tenant scope | Subject + action + resource + context |
| Tin teamId từ client | Cross-tenant access | Resolve canonical ownership |
| Portal allow là execution chắc chắn | False success | Provider verification |
| Worker không biết requester | Audit/authorization mất context | Signed job/decision reference |
| Lưu user token trong queue | Credential exposure | Short-lived delegation/reference |
| Cache permission quá lâu | Revocation không hiệu lực | TTL theo risk/revalidation |
| Fallback PDP error thành allow | Fail-open | Fail closed cho action nhạy cảm |
| Một identity cho mọi worker | Blast radius lớn | Separate identities/scopes |
| Approval và requester cùng principal | Separation-of-duties failure | Independent approver |
| Không kiểm tra replay | Duplicate/unauthorized side effects | Idempotency và state validation |
| Chỉ audit service account | Không truy requester | End-to-end audit correlation |
| Policy drift không reconcile | Portal/provider lệch quyền | Desired/observed permission reconciliation |
| Không test cross-tenant | IDOR lọt production | Negative tests ở mọi action |
| Role mapping không version | Không giải thích được lịch sử | Policy/version/effective date |
| Support role có quyền rộng | Privilege misuse | Time-bound delegated access |
| Owner metadata được coi là ACL | Ownership nhầm thành quyền | Separate ownership and authorization |
| Retry mù khi provider deny | Tạo side effect hoặc che policy issue | Classify error and reconcile state |
| Break-glass không expiry | Emergency privilege tồn tại mãi | Time-bound access and review |

## 28. Bài thực hành: portal cho phép deploy sai namespace tại Rental App

**Bối cảnh:** Rental App có IDP portal cho phép developer deploy service vào development namespace của team mình. Portal backend gửi job tới deployment worker. Worker chạy bằng một Kubernetes service account được cấp quyền edit trên nhiều namespace để phục vụ nhiều team.

Một developer thuộc team-rentals gửi request deploy service svc-rentals-api. Request payload có namespace=team-payments-prod. Portal UI không cho chọn namespace này, nhưng API backend chỉ kiểm tra role Developer, không kiểm tra ownership của service và namespace. Worker thực hiện bằng service account có quyền edit, deployment thành công.

Dữ liệu audit hiện có:
- Requester: user thuộc team-rentals.
- Executor: idp-deploy-worker.
- Resource: svc-rentals-api.
- Namespace trong payload: team-payments-prod.
- Policy decision: chỉ ghi allow, không ghi policy version hoặc tenant scope.
- Provider result: deployment success.

### 28.1. Nhiệm vụ A — Xác định lỗi

1. Authorization boundary nào bị bỏ qua?
2. Vì sao UI restriction không ngăn được request?
3. Worker service account tạo ra rủi ro gì?
4. Những resource attributes nào cần được resolve từ trusted source?
5. Có thể xác định cross-tenant action chỉ từ audit hiện tại không?

### 28.2. Nhiệm vụ B — Khoanh vùng

1. Tìm các request khác dùng cùng executor.
2. Xác định namespace/service bị tác động.
3. Kiểm tra provider audit và deployment history.
4. Xác minh có secret, config hoặc workload identity nào bị thay đổi.
5. Kiểm tra service account permissions trên tất cả namespaces.
6. Bảo toàn evidence và correlation IDs.

### 28.3. Nhiệm vụ C — Khắc phục

1. Tạm dừng worker hoặc endpoint bị ảnh hưởng.
2. Thu hẹp service account scope theo namespace/capability.
3. Thêm object-level authorization cho service và target namespace.
4. Gắn tenant/resource scope vào signed job.
5. Reauthorize khi worker thực thi.
6. Ghi requester, approver, executor, policy version và provider result.
7. Chạy cross-tenant negative tests trước khi mở lại.

### 28.4. Nhiệm vụ D — Phòng ngừa

1. Thiết kế permission mapping cho dev/staging/prod.
2. Định nghĩa ownership source of truth.
3. Viết policy tests cho namespace mismatch.
4. Thiết kế alert cho cross-tenant deployment.
5. Xây reconciliation giữa desired role và observed RBAC.
6. Viết runbook cho portal allow/provider deny và portal deny/provider allow.

### 28.5. Đáp án định hướng

- Lỗi chính: backend chỉ kiểm tra role chung, không kiểm tra requester có quyền deploy service đó vào namespace đích hay không. Worker dùng service account quá rộng, tạo confused deputy.
- UI restriction chỉ ảnh hưởng giao diện; API trực tiếp vẫn gửi payload đã sửa.
- Backend phải resolve service owner, tenant và approved deployment target từ catalog/registry tin cậy; không tin namespace do client tự gửi.
- Audit hiện tại cho thấy requester và executor khác nhau, nhưng thiếu policy version/tenant scope nên chưa chứng minh đầy đủ vì sao request được allow. Cần đối chiếu provider audit và canonical ownership.
- Khắc phục: disable path/worker theo mức rủi ro, thu hẹp RBAC, kiểm tra blast radius, reconcile deployment, thêm backend/worker enforcement và negative tests.
- Policy nên ràng buộc service.owner_team == requester.team và target.namespace == approved_namespace(service, environment) cùng approval/risk conditions.
- Alert khi requester tenant khác resource tenant hoặc worker action nằm ngoài approved scope.
- Không chỉ sửa UI hoặc thêm một điều kiện ở frontend; cần enforcement xuyên suốt tới execution plane.

## 29. Checklist vận hành và phòng ngừa authorization mismatch

- [ ] Authentication, authorization, UI visibility và execution permission được phân biệt.
- [ ] Mọi side-effect API có server-side authorization.
- [ ] Authorization kiểm tra subject, action, resource và context.
- [ ] Object-level và tenant-level access được enforce.
- [ ] Role/team/owner/environment được resolve từ trusted sources.
- [ ] Requester, approver, backend, worker và workload identity được phân biệt.
- [ ] Service account không được thừa hưởng quyền admin rộng.
- [ ] Workload identities được tách theo capability/environment.
- [ ] Delegation/token audience/scope/expiry có contract rõ.
- [ ] Async jobs có integrity protection, expiry và idempotency.
- [ ] Re-authorization được thực hiện tại stage nhạy cảm.
- [ ] Cache/revocation/ownership transfer có semantics rõ.
- [ ] PDP/PEP có deny-by-default và failure behavior an toàn.
- [ ] Provider IAM/RBAC là enforcement cuối.
- [ ] Desired/observed permissions được reconcile.
- [ ] Approval tách khỏi requester khi policy yêu cầu.
- [ ] Audit nối requester, approver, executor, action, resource và policy version.
- [ ] Logs không chứa raw token, secret hoặc sensitive payload.
- [ ] Có alert cho cross-tenant, overprivileged identity và policy drift.
- [ ] Có positive, negative, direct API, replay và revocation tests.
- [ ] Có provider contract tests trong sandbox.
- [ ] Có runbook cho cả portal allow/provider deny và portal deny/provider allow.
- [ ] Break-glass có expiry, reason, audit và review.
- [ ] Ownership metadata không bị dùng nhầm làm quyền quản trị.
- [ ] Portal status chỉ báo completed sau khi execution plane xác minh outcome.
- [ ] STEP 4/readback không đồng nghĩa authorization architecture đã được triển khai hoặc QA học thuật.

## 30. Tổng kết

**Quyền trên portal không khớp quyền thực tế của hệ thống thực thi** là lỗi có thể gây cả sự cố bảo mật lẫn trải nghiệm self-service kém. Portal có thể ẩn nút nhưng API vẫn bị gọi trực tiếp; backend có thể cho request qua nhưng worker thiếu quyền tại provider; hoặc worker có quyền quá rộng và thực hiện hành động mà requester không được phép yêu cầu. Vì vậy cần tách authentication, authorization, UI visibility và execution permission.

Mỗi quyết định phải gắn với subject, action, resource và context đáng tin cậy. Requester, approver và executor là các principal khác nhau; quyền của service account không đại diện cho quyền người dùng. Với workflow bất đồng bộ, job cần giữ requester/tenant/action/approval context có integrity protection, expiry và policy reference; worker phải kiểm tra tính hợp lệ và quyền tại thời điểm thực thi. Provider IAM/RBAC vẫn là enforcement cuối cùng.

Phòng ngừa đòi hỏi least privilege, workload identity tách theo capability, ownership/tenant mapping có source of truth, policy-as-code, reconciliation giữa desired và observed permissions, audit end-to-end và kiểm thử negative cases. Khi xảy ra mismatch, phải xác định side effects, blast radius, thu hồi quyền cần thiết, reconcile resource và khắc phục enforcement xuyên suốt workflow. Không chữa một lỗi authorization bằng cách cấp thêm quyền rộng cho service account.

Khi service catalog cung cấp ownership đáng tin, portal hiển thị hành động đúng ngữ cảnh, backend và worker enforce cùng một policy contract, còn execution plane xác minh quyền ở resource đích, **Internal Developer Platform có thể cung cấp self-service an toàn, truy vết được và nhất quán từ thao tác của developer tới hành động thực tế của hệ thống**.
