# Central policy service: dịch vụ chính sách phân quyền tập trung trong Microservices

Một ứng dụng SaaS tách thành ba microservice: **Document Service** quản lý tài liệu, **Billing Service** quản lý hóa đơn và **Export Service** tạo báo cáo. Mỗi service tự viết logic role và tenant, nhưng quy tắc dần khác nhau: Billing từ chối người không thuộc tenant, Document chỉ kiểm role toàn cục, Export tin rằng đã đăng nhập là đủ. Cùng một người dùng có thể bị từ chối khi xem tài liệu qua API này nhưng vẫn lấy được PDF qua service khác.

Một đề xuất thường gặp là đưa toàn bộ phân quyền vào một **Central policy service**. Cách này hữu ích để thống nhất cách ra quyết định, quản trị chính sách và kiểm toán, nhưng chỉ an toàn nếu mọi microservice **thực thi** quyết định tại đúng ranh giới tài nguyên. **Một PDP tập trung không tự chặn được endpoint quên gọi PDP**, và **API Gateway đã xác thực token không thay thế object-level authorization** tại resource service.

**Ý tưởng cốt lõi:** Một hệ thống có thể quản lý policy và ra quyết định tập trung (**PAP/PDP**), trong khi những điểm thực thi quyền (**PEP**) nằm phân tán ở API, domain service, worker và các lớp dữ liệu. Mọi quyết định cần được ràng buộc với **subject – action – resource – context**, tenant đã xác minh, nguồn thuộc tính có thẩm quyền, phiên bản/freshness và các obligations. Khi không thể chứng minh **Permit** hợp lệ, service phải **không phát dữ liệu hoặc thực hiện side effect**.

Bài thuộc chương **Microservices** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung hỗ trợ mục tiêu nắm nền tảng phân quyền khác với xác thực, thực hành RBAC/ABAC, quyền theo object và tenant, thực thi ở server, quản lý policy, audit và kiểm thử lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **central policy service** và phân biệt PAP, PDP, PIP, PEP trong microservices.
2. Phân biệt **centralized policy management**, **centralized policy decision**, **distributed enforcement**, và giải thích khi nào dùng PDP remote, sidecar hoặc thư viện local.
3. Thiết kế hợp đồng **subject – action – resource – context** với actor, workload, verified tenant, object/version, purpose, policy version và freshness.
4. Phân biệt authentication của service caller với authorization nghiệp vụ của end user, workload, delegation hoặc impersonation.
5. Thiết kế đường gọi chuẩn qua Gateway → resource service PEP → PDP/PIP → tenant-scoped repository → side effect/audit.
6. Xử lý bốn trạng thái **Permit, Deny, NotApplicable, Indeterminate**, default deny, explicit Deny và obligations bắt buộc.
7. Thiết kế policy distribution, policy-as-code, approval/SoD, versioning, rollout, rollback và phát hiện version drift.
8. Phân tích latency, high availability, batching, caching, invalidation, revocation và hạn chế khi PDP unavailable.
9. Ngăn BOLA/BFLA, cross-tenant access, field leakage, confused deputy, TOCTOU và việc bỏ qua PEP qua worker/GraphQL/gRPC.
10. Xây dựng logging, audit, metrics, threat model và bộ kiểm thử liên service để chứng minh **Deny không tạo side effect**.

## 2. Central policy service là gì?

**Central policy service** là một thành phần hoặc một tập thành phần tập trung cung cấp **giao diện quản lý, phân phối và/hoặc đánh giá chính sách phân quyền**. Một triển khai điển hình có dịch vụ PDP nhận request, lấy thuộc tính qua PIP, tải policy được PAP quản lý và trả decision kèm obligations cho PEP gọi đến.

Các khái niệm không nên nhầm:

| Khái niệm | Trách nhiệm | Ví dụ | Không tự làm được |
|---|---|---|---|
| **PAP – Policy Administration Point** | Tạo, review, publish, version policy | Rule editor, GitOps policy repo | Chặn một API không gọi guard |
| **PDP – Policy Decision Point** | Đánh giá quyền trên input | Remote authorization service | Tự chặn database write ở service khác |
| **PIP – Policy Information Point** | Cung cấp thuộc tính đáng tin | IAM, membership, ACL, resource metadata | Tự quyết định Permit nếu không có policy |
| **PEP – Policy Enforcement Point** | Gọi PDP và enforce decision | Guard trong Document Service, worker, Gateway | Tự đoán rule từ tên role khi đã có policy |
| **Policy distribution** | Cung cấp rule/bundle đúng phiên bản | Signed policy bundles, config rollout | Đảm bảo mọi caller đã gọi guard |
| **Audit/telemetry** | Ghi decision và outcome, phát hiện lệch | Structured audit, trace, metrics | Thay authorization tại thời điểm thực thi |

### 2.1. Tập trung hóa policy không có nghĩa một nơi duy nhất chặn mọi request

Gateway có thể xác thực JWT, kiểm coarse scope và rate limit. Nhưng nếu cần biết document thuộc project nào, owner là ai, status đã approved chưa hay field nào bị cấm, resource service thường mới có dữ liệu nguồn đáng tin. PEP ở **Document Service** phải quyết định trên object thực; **Export Service** cũng phải kiểm action export/row/field riêng.

### 2.2. Điều nên thống nhất

- Danh mục **canonical action** và resource types.
- Cách kết hợp policy, default deny, explicit deny precedence.
- Request/decision schema, obligations và error contract.
- Quy tắc lấy trusted attributes và freshness/version.
- Policy lifecycle, approval, audit và rollback.
- Kiểm thử chính sách xuyên các ngôn ngữ/service.

### 2.3. Điều vẫn cần thực hiện tại từng service

- Đọc resource metadata đúng tenant từ database.
- Kiểm tra object ownership, project membership, trạng thái.
- Áp field projection hoặc ghi có điều kiện.
- Giới hạn query, export, signed URL, batch và worker.
- Ngăn thay đổi state giữa check và commit.
- Bảo đảm không có route/consumer bypass domain PEP.

**Tập trung hóa ý nghĩa của quyền, không tập trung hóa mọi dữ liệu và mọi side effect trong một server duy nhất.**

## 3. Ví dụ xuyên suốt: nhiều service, hai tenant

Giả sử có hệ thống hợp đồng và hóa đơn:

| Thành phần | Chức năng | Dữ liệu có thẩm quyền |
|---|---|---|
| **Gateway/BFF** | AuthN, routing, coarse policy | Token/session đã xác thực |
| **Document Service** | Document read/update/share | Document, project, owner, classification |
| **Billing Service** | Invoice approve/pay | Invoice, amount, status, SoD |
| **Export Service** | Generate/download ZIP/CSV | Export job, output file, row/field scope |
| **Identity/Tenant Service** | Membership, actor/workload status | User, tenant role assignment, delegations |
| **Central PDP** | Policy decision API | Published policy + attributes đã xác minh |
| **PAP/Policy Store** | Policy lifecycle | Bundles, approval, version |
| **Audit Service** | Evidence/monitoring | Decision/outcome events |

Fixtures:

| Resource | Tenant | Project | Owner | Status |
|---|---|---|---|---|
| **D-101 Document** | T-ALPHA | P-10 | U-17 | draft |
| **D-102 Document** | T-ALPHA | P-20 | U-29 | approved |
| **D-201 Document** | T-BETA | P-90 | U-70 | draft |
| **I-101 Invoice** | T-ALPHA | P-10 | U-29 | pending |
| **I-201 Invoice** | T-BETA | P-90 | U-70 | pending |

Principals:

| Principal | Identity | Scope |
|---|---|---|
| **U-17 / An** | Human, ProjectEditor | T-ALPHA/P-10 |
| **U-29 / Bình** | Human, ProjectViewer | T-ALPHA/P-20 |
| **U-34 / Chi** | Human, FinanceApprover | T-ALPHA/P-10 |
| **U-70 / Dũng** | Human, ProjectEditor | T-BETA/P-90 |
| **W-DOC** | Document Service workload | Các thao tác nghiệp vụ Document được cấp |
| **W-EXPORT** | Export worker workload | Export jobs được ủy quyền và scope hợp lệ |

Giả định policy:

1. **document:read** cần membership phù hợp tenant và quyền object/project hoặc share ACL, áp field masking theo classification.
2. **document:update:title** chỉ dành cho role/scope hợp lệ, document còn draft, version chưa đổi; không cho sửa ownerId/classification bằng update:title.
3. **invoice:approve** cần FinanceApprover đúng tenant/project, hạn mức/SoD và invoice pending.
4. **document:export** khác **document:list/read**, phải kiểm collection visibility, rows/fields và output download.
5. Workload có mTLS không mặc định được thay mọi user thực hiện action.
6. Không có rule matching hoặc PDP/PIP unavailable thì **không thực thi**.

### 3.1. Một endpoint qua nhiều service

~~~text
User U-17 -> Gateway -> Document Service -> Central PDP
                             |                  |
                             |                  +--> PIP: IAM, membership, ACL
                             +--> DB scoped resource metadata
                             +--> Domain side effect / DTO
                             +--> audit/outbox
~~~

Nếu một GraphQL resolver khác gọi Document Repository trực tiếp, central PDP **không cứu được đường bypass** ấy. Kiểm soát bao phủ phải gồm mọi entry point.

## 4. Threat model: central policy service giải quyết vấn đề gì?

| Nguy cơ | Cơ chế lỗi | Kiểm soát |
|---|---|---|
| Policy drift | Mỗi service tự diễn giải role khác nhau | Canonical policy/decision contract |
| BFLA | Service không kiểm permission action | PEP ở domain function |
| BOLA/IDOR | User thay resourceId ngoài quyền | Resource metadata + object policy |
| Cross-tenant | Trust tenantId từ path/header | Verified tenant, resource tenant match |
| Confused deputy | Service toàn quyền làm thay actor thiếu quyền | Workload + origin actor/delegation policy |
| Field exposure | PDP cho read nhưng service trả full entity | Mandatory projection/obligation |
| Policy stale | PEP dùng v10 trong khi Deny v11 đã publish | Policy version floor, invalidation |
| Attribute stale | Role/owner thay đổi nhưng cache cũ Permit | Freshness/version fences |
| PDP outage | Catch exception và allow-all | Fail closed, safe fallback có contract |
| TOCTOU | Resource đổi owner/status sau decision | Conditional write, transaction/recheck |
| Missing PEP | Worker/GraphQL/CLI bỏ guard | Shared domain path + architecture tests |
| Policy tampering | Người không đủ quyền publish allow rule | PAP approval, SoD, audit |
| Unauthorized decision API | Caller giả context/tenant để hỏi PDP | PDP client AuthN/authorization, trusted inputs |
| Privacy leakage | PDP/log thấy PII/token hoặc traces multi-tenant | Data minimization, tenant-scoped audit |
| Response cache leak | Decision hoặc DTO của A dùng cho B | Key/invalidation theo full context |

**Tập trung hóa policy là một biện pháp giảm bất nhất, không thay thế kiểm tra tại nơi tài nguyên được sử dụng.**

### 4.1. Đặc biệt chú ý tính toàn vẹn input vào PDP

PDP có thể đánh giá rất chính xác trên input giả. Nếu Document Service gửi **resourceTenant=T-ALPHA** do client khai nhưng document thực thuộc T-BETA, PDP có thể Permit nhầm. Chỉ load resource thuộc tenant thật từ source of truth; xác minh caller service đáng tin và ràng resource metadata với request.

### 4.2. Chữ ký token không tạo object permission

JWT hợp lệ chứng minh credential theo issuer/audience/expiry, không cho user mọi action. Một service token mTLS chứng minh W-DOC là caller của PDP, nhưng không chứng minh U-17 được xóa D-201. AuthN và AuthZ là hai bước khác.

## 5. Luồng quyết định chuẩn trong Microservices

~~~mermaid
flowchart TD
  U["End user / workload"] --> G["Gateway: verify authn, coarse checks"]
  G --> S["Resource service PEP"]
  S --> T["Resolve verified tenant"]
  T --> M["Load authoritative resource metadata"]
  M --> R["Build normalized decision request"]
  R --> P["Central PDP"]
  PAP["PAP: published policy versions"] --> P
  PIP["PIP: membership / ACL / owner / attributes"] --> P
  P --> D{"Effect + obligations valid?"}
  D -- "Deny / NotApplicable / Indeterminate" --> STOP["Block; no side effect/data"]
  D -- "Permit valid" --> O["PEP enforce obligations and scoped operation"]
  O --> AUD["Commit + audit/outbox"]
~~~

Quy trình:

1. Gateway xác minh token/session/mTLS ban đầu, audience/issuer và chống credential injection.
2. Resource service xác minh **transport caller**, end-user/delegation provenance và lựa chọn tenant theo membership/quyền.
3. Service lấy **object metadata có thẩm quyền** trong đúng tenant, không tin owner/ACL/status từ client.
4. PEP chuẩn hóa **actor, action, resource, context**; gắn tenant/version và requestId.
5. PDP xác thực caller của decision API, đánh giá policy từ bundle hợp lệ và trusted attributes.
6. PDP trả effect, decisionId, policyVersion, obligations, validity/freshness metadata theo hợp đồng.
7. PEP bảo đảm decision ràng đúng subject/action/resource/tenant, còn hiệu lực và có khả năng enforce obligations.
8. Domain operation sử dụng tenant-scoped SQL, field allowlist và conditional write/version fence.
9. Audit ghi **decision** và **enforcement outcome** thật; không coi Permit là commit.

### 5.1. Authorization decision không là transaction

Giữa PDP Permit và DB UPDATE, owner/status/tenant membership có thể đổi. Một policy service từ xa không tự khóa mọi database. Cần transaction, conditional update, resource/version fence và consistency contract cho IAM/PIP. **Không tuyên bố remote PDP bảo đảm tính nguyên tử cross-service.**

### 5.2. No Permit ⇒ no effect

- Explicit Deny ⇒ block.
- NotApplicable ⇒ default deny.
- Indeterminate/timeout ⇒ block hoặc retry an toàn.
- Permit nhưng obligation không hiểu/không thực hiện được ⇒ block.
- Permit trên resource/tenant/action khác ⇒ block.
- Decision/attribute hết hạn ⇒ block hoặc re-evaluate.
- Conditional update thấy version/status khác ⇒ không commit.

## 6. PAP, PDP, PIP, PEP hoạt động cùng nhau như thế nào?

### 6.1. PAP – Policy Administration Point

PAP là nơi policy được đề xuất, review, kiểm thử, ký/publish/rollback; có owner và approval workflow. PAP có thể lưu policy trong Git hoặc database với version, audit và role **policy:publish** riêng. PAP không bắt buộc nằm trong PDP process và không nên cho runtime service tự sửa policy tùy ý.

### 6.2. PDP – Policy Decision Point

PDP nhận input có schema xác định và trả **Permit, Deny, NotApplicable, Indeterminate** cùng obligations. Cần quản lý cách kết hợp policies, explicit deny precedence, timeout, trust của input và version. Một service có thể triển khai nhiều PDP replicas hoặc PDP embedded cùng policy semantics.

### 6.3. PIP – Policy Information Point

PIP lấy thuộc tính từ Identity Service, tenant membership, project ACL, ownership, resource status, device trust, approval records. PIP cần nguồn có thẩm quyền và freshness contract. Nếu thuộc tính bắt buộc không đọc được, không tự gán role rộng/Permit để duy trì chức năng.

### 6.4. PEP – Policy Enforcement Point

PEP ở Gateway, resource service, GraphQL resolver, gRPC method, worker hay data-access boundary. PEP phải chặn **trước side effect/data release**, kiểm decision context, áp obligations và mapping lỗi an toàn; không chỉ log decision.

### 6.5. Ai chịu trách nhiệm về trusted resource attributes?

Tùy kiến trúc, resource service lấy metadata và truyền sang PDP, hoặc PDP truy PIP trực tiếp. Nếu service gửi metadata, PDP cần tin danh tính và nguồn của service đó; tránh cho client sửa owner/status. Nếu PDP tự gọi resource PIP, phải tránh chu trình gọi vòng, fan-out latency, privilege quá rộng và rò dữ liệu giữa domain.

## 7. Hợp đồng decision: Subject – Action – Resource – Context

Một request mẫu, sau khi resource service đã xác minh identity/tenant/resource:

~~~json
{
  "requestId": "REQ-901",
  "subject": {
    "originActorId": "U-17",
    "principalType": "human",
    "effectiveSubjectId": "U-17",
    "authenticatedAt": "2026-12-01T08:58:00Z"
  },
  "caller": {
    "workloadId": "W-DOC",
    "audience": "central-pdp"
  },
  "action": "document:update:title",
  "resource": {
    "type": "Document",
    "id": "D-101",
    "tenantId": "T-ALPHA",
    "projectId": "P-10",
    "status": "draft",
    "version": 7
  },
  "context": {
    "verifiedTenantId": "T-ALPHA",
    "purpose": "edit_document",
    "membershipVersion": 4,
    "minimumPolicyVersion": "v13"
  }
}
~~~

Một response mẫu:

~~~json
{
  "effect": "Permit",
  "decisionId": "DEC-901",
  "policyVersion": "v13",
  "boundRequestId": "REQ-901",
  "resourceVersion": 7,
  "reasonCode": "PROJECT_EDITOR_DRAFT",
  "validUntil": "2026-12-01T09:00:30Z",
  "obligations": {
    "allowedWriteFields": ["title"],
    "auditRequired": true
  }
}
~~~

### 7.1. Action phải là nghiệp vụ, không chỉ HTTP verb

| Canonical action | Resource | Không suy từ |
|---|---|---|
| document:read | Document | Mọi HTTP GET |
| document:update:title | Document | Generic write |
| document:transfer_owner | Document + target actor | document:update |
| document:delete | Document | ProjectEditor chung |
| document:list | DocumentCollection | Read một item |
| document:export | Collection + output | document:list |
| invoice:approve | Invoice | invoice:read |
| role:assign | RoleAssignment | TenantAdmin chung |
| policy:publish | PolicyBundle | PDP client access |
| audit:read | AuditEvent | Admin debug |

**Tên action chuẩn** ngăn việc service A gọi **write** còn service B gọi **edit** với nghĩa khác. Khi thêm action mới, không tự mở quyền theo wildcard trừ khi policy được review rõ.

### 7.2. Tenant context không lấy từ body nguyên trạng

Một URL **/tenants/T-ALPHA/documents/D-201** có thể do actor tự chọn. Resource service phải xác minh actor được ở T-ALPHA, sau đó load document trong tenant hoặc dùng mapping có thẩm quyền; không gửi **tenantId=T-ALPHA** sang PDP nếu document D-201 thực thuộc T-BETA.

### 7.3. Actor, workload và delegation không giống nhau

- **Authenticated transport caller:** Workload W-DOC với mTLS/service credential.
- **Origin real actor:** U-17 là người khởi phát.
- **Effective subject:** User hoặc service được đại diện trong OBO/delegation.
- **Tenant:** T-ALPHA đã kiểm chứng.
- **Target resource:** D-101 thuộc T-ALPHA.
- **Executor workload:** W-EXPORT nếu job chạy async.

PDP cần policy phù hợp cho cả **workload có thể invoke action này không** và **actor/delegation có quyền nghiệp vụ không**. Không coi mTLS service certificate là quyền phê duyệt hóa đơn cho mọi tenant.

## 8. Bốn effect và policy combining algorithm

| Effect | Ý nghĩa | Hành vi PEP |
|---|---|---|
| **Permit** | Rule hợp lệ cho phép với context đủ | Tiếp tục chỉ nếu obligations/version/freshness hợp lệ |
| **Deny** | Policy cấm hoặc điều kiện không thỏa | Chặn, không side effect |
| **NotApplicable** | Không rule nào áp dụng | Chặn mặc định |
| **Indeterminate** | Không thể ra kết luận tin cậy | Chặn/không phát dữ liệu, phân loại outage |

### 8.1. Explicit Deny thắng broad Permit khi policy quy định

Ví dụ role Admin có rule Permit document:read nhưng classification **restricted** hoặc tenant suspended có explicit Deny. Kết quả tùy **combining algorithm** được chính sách xác định. Với policy deny-overrides, Deny thắng; điều quan trọng là document rule rõ, version/test nhất quán, không lấy Permit của một rule riêng bỏ qua tổng hợp.

### 8.2. Không trả một boolean mơ hồ

Trả **allowed: false** đơn thuần làm khó phân biệt user thiếu quyền với PDP timeout. Nhưng gộp tất cả lỗi thành **true** lại cực kỳ nguy hiểm. Structured decision nên giữ effect, reasonCode, policyVersion và correlation để PEP có xử lý fail-safe, audit và vận hành.

### 8.3. HTTP errors không đồng nhất effect

- 401 khi chưa AuthN.
- 403 khi bị policy Deny và không cần che existence.
- 404 khi cần che resource không tồn tại/ngoài tenant theo contract.
- 503 khi PDP/PIP unavailable.
- 409 khi resource version/state conflict.

**Bất biến:** Dù trả mã nào, không có Permit hợp lệ thì không tạo side effect. Đừng kết luận API an toàn chỉ vì trả 403 nếu DB UPDATE đã xảy ra trước guard.

### 8.4. Decision obligations là phần bắt buộc của Permit

Các obligations: **allowedFields**, **maskFields**, **limitRows**, **requireStepUp**, **auditBeforeRelease**, **watermark**, **regionRestriction**. PEP không hiểu hoặc không thực hiện được obligation thì phải chặn. **Advice** tùy chọn nên được tách khỏi obligations để service không bỏ qua một điều kiện bắt buộc.

## 9. Kiến trúc triển khai central policy service

| Phương án | Ưu điểm | Đánh đổi | Khi phù hợp |
|---|---|---|---|
| **Remote PDP service** | Một API semantics và rollout tập trung | Network latency/availability, fan-out | Nhiều service, policy hay đổi, cần governance |
| **PDP sidecar** | Quyết định gần ứng dụng, tách process | Sidecar upgrade/config, stale bundle | Low-latency, deployment platform mạnh |
| **Embedded policy library** | Không cần network call cho từng decision | SDK/bundle drift, deploy từng service | Monolith/service ít thay đổi, latency nhạy |
| **Gateway-only policy** | Chặn coarse route sớm | Thiếu owner/ACL/object state, route bypass | Chỉ là lớp bổ sung, không thay domain PEP |
| **Hybrid** | PAP central, PDP local/remote, PEP ở resource | Vận hành và consistency phức tạp | Microservices có latency/freshness khác nhau |

Không có một lựa chọn tuyệt đối. Có thể dùng **một nguồn policy quản trị tập trung**, PDP local cho common low-latency rule, remote PIP cho dữ liệu động, và PEP ở domain operations. Phải định nghĩa security behavior khi local bundle stale hoặc remote PIP unavailable.

### 9.1. Một PDP central có phải single point of failure?

Nếu mọi microservice gọi một PDP cluster, dịch vụ có thể trở thành critical dependency. Thiết kế load-balanced replicas, redundancy đa zone, timeouts, retry có giới hạn, bulkhead/circuit breaker và SLO. **Không giải quyết outage bằng allow-all**.

### 9.2. Local policy bundle có thể hoạt động offline đến đâu?

Nếu policy bundle đã ký và còn trong expiry/version floor, có thể tiếp tục đánh giá các rule không cần live attribute theo contract. Nếu quyết định phụ thuộc live account disable, membership revoke hoặc owner state mà PIP không có dữ liệu đủ mới, không được tự Permit. Phải phân loại policy nào có thể fail safely với offline evaluation.

### 9.3. Central policy service không có nghĩa tập trung dữ liệu nhạy cảm

Để giảm lộ PII và coupling, truyền **opaque resource references** và attribute tối thiểu, để PIP domain cung cấp điều kiện được kiểm chứng, hoặc dùng signed attribute assertions với version/freshness. Không replicate toàn bộ customer database vào PDP chỉ vì cần xem ownerId.

### 9.4. Sự phụ thuộc vòng

Nếu Billing Service gọi PDP, PDP gọi Billing Service để lấy amount và Billing Service lại gọi PDP để authorize data read, có thể tạo vòng vô hạn. Định nghĩa **privileged PIP interface với workload identity, data minimization và không bị re-enter business PDP theo chu trình** hoặc truyền metadata authoritative đã load, kiểm source trust.

## 10. Boundary và luồng qua Gateway, service, PDP

~~~mermaid
sequenceDiagram
  participant U as User U-17
  participant G as Gateway / AuthN
  participant D as Document Service PEP
  participant M as Document DB / PIP
  participant P as Central PDP
  participant I as Identity PIP
  participant A as Audit/Outbox
  U->>G: PATCH D-101/title
  G->>G: Verify user token
  G->>D: Forward trusted identity channel
  D->>D: Verify peer and OBO claims
  D->>M: Lookup D-101 in verified T-ALPHA
  M-->>D: Owner, project, status, version
  D->>P: Authenticated decision request
  P->>I: Resolve membership / grant freshness
  I-->>P: Current scoped attributes
  P-->>D: Permit/deny + version + obligations
  alt Permit and obligations enforceable
    D->>M: Conditional UPDATE tenant/status/version
    M-->>D: Commit or conflict
    D->>A: Domain outcome and decision correlation
    D-->>U: Result
  else No valid Permit
    D->>A: Blocked/Indeterminate audit
    D-->>U: 403/404/503; no state change
  end
~~~

### 10.1. Identity forwarding phải có trust

Header **X-User-ID: U-17** từ Gateway không đáng tin nếu client hoặc service khác có thể giả. Document Service phải xác minh peer mTLS, signed identity assertion, token exchange với issuer/audience đúng hoặc cơ chế trusted propagation tương đương. Không bỏ bước xác minh chỉ vì request đi qua private network.

### 10.2. Resource lookup có thể là operation nội bộ trước authorization

Để biết D-101 thuộc project nào, service có thể đọc metadata nội bộ trước PDP. Lookup này không được tự trả metadata cho caller. Nên tenant-scope ngay từ query và bảo vệ PIP credentials/metadata access; nếu resource ngoài tenant, tránh trả owner/status trong lỗi.

### 10.3. Protected response khác mutation

Đối với read, phải check object/field policy **trước serialization**. Đối với write, phải check action/fields/conditions **trước UPDATE** và dùng conditional write. Với export, collection visibility phải được áp trước pagination/aggregate, kết quả file riêng được bảo vệ khi download.

## 11. TypeScript: hợp đồng dữ liệu với central PDP

Một SDK thống nhất làm giảm việc mỗi service tự hiểu khác nhau về effect, action và obligations. Tuy nhiên TypeScript chỉ hỗ trợ tại compile time; dữ liệu nhận từ mạng phải được xác thực schema ở runtime.

~~~ts
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type Actor = {
  id: string;
  type: "human" | "workload";
  enabled: boolean;
  realHumanId?: string;
  effectiveSubjectId?: string;
  delegationId?: string;
};

type VerifiedTenant = {
  id: string;
  membershipVersion: number;
};

type ResourceRef = {
  kind: "Document" | "Invoice" | "DocumentCollection";
  id: string;
  tenantId: string;
  version: number;
  projectId?: string;
  status?: string;
};

type Action =
  | "document:read"
  | "document:update:title"
  | "document:transfer_owner"
  | "document:export"
  | "invoice:approve";

type DecisionRequest = {
  requestId: string;
  actor: Actor;
  callerWorkloadId: string;
  tenant: VerifiedTenant;
  action: Action;
  resource: ResourceRef;
  context: {
    purpose: string;
    nowMs: number;
    minimumPolicyVersion: string;
  };
};

type Obligation =
  | { type: "allowedFields"; fields: readonly string[] }
  | { type: "requireAudit"; eventType: string }
  | { type: "maxItems"; count: number };

type Decision = {
  effect: Effect;
  decisionId: string;
  boundRequestId: string;
  boundTenantId: string;
  boundAction: Action;
  boundResourceId: string;
  boundResourceVersion: number;
  policyVersion: string;
  reasonCode: string;
  validUntilMs?: number;
  obligations: readonly Obligation[];
};

interface PolicyClient {
  decide(request: DecisionRequest): Promise<Decision>;
}

class AuthorizationDenied extends Error {}
class AuthorizationUnavailable extends Error {}
class UnsupportedObligation extends Error {}

async function requirePermit(
  client: PolicyClient,
  request: DecisionRequest,
  supports: (obligation: Obligation) => boolean
): Promise<Decision> {
  if (!request.actor.enabled ||
      request.resource.tenantId !== request.tenant.id) {
    throw new AuthorizationDenied("CONTEXT_MISMATCH");
  }

  let decision: Decision;
  try {
    decision = await client.decide(request);
  } catch {
    throw new AuthorizationUnavailable("PDP_UNAVAILABLE");
  }

  // Validate schema/identity/trust của PDP response trước đoạn này.
  if (decision.boundRequestId !== request.requestId ||
      decision.boundTenantId !== request.tenant.id ||
      decision.boundAction !== request.action ||
      decision.boundResourceId !== request.resource.id ||
      decision.boundResourceVersion !== request.resource.version) {
    throw new AuthorizationUnavailable("DECISION_BINDING_MISMATCH");
  }

  if (decision.effect === "Deny" ||
      decision.effect === "NotApplicable") {
    throw new AuthorizationDenied(decision.reasonCode);
  }
  if (decision.effect !== "Permit") {
    throw new AuthorizationUnavailable(decision.reasonCode);
  }
  if (decision.validUntilMs !== undefined &&
      Date.now() >= decision.validUntilMs) {
    throw new AuthorizationUnavailable("DECISION_EXPIRED");
  }
  if (!policyVersionRegistry.isAccepted(
      decision.policyVersion, request.context.minimumPolicyVersion)) {
    throw new AuthorizationUnavailable("POLICY_STALE");
  }
  if (!decision.obligations.every(supports)) {
    throw new UnsupportedObligation("UNENFORCEABLE_OBLIGATION");
  }
  return decision;
}
~~~

**Đây là skeleton học thuật, không phải production authorization SDK**: cần check mTLS/service identity, issuer/audience, resource type, subject/delegation binding, minimum version registry, deadline, trusted clock, schema và freshness. Hàm **supports** chỉ nói PEP hiểu loại obligation; **PEP vẫn phải thực hiện** projection/masking/audit thực tế trước data release hoặc commit.

### 11.1. Không dùng boolean fail open

~~~ts
// SAI: PDP timeout sẽ tự cấp quyền.
async function canEdit(req: DecisionRequest): Promise<boolean> {
  try {
    return (await policyClient.decide(req)).effect === "Permit";
  } catch {
    return true;
  }
}
~~~

Không được fallback sang một role check tùy tiện hoặc **allowAll=true** khi PDP down. PEP trả unavailable/blocked theo hợp đồng.

### 11.2. Không so version như chuỗi

So sánh lexical **v9** với **v10** có thể sai. Dùng monotonic policy epoch/version registry hay accepted bundle set có thẩm quyền. Version check phải xảy ra **trước** khi dùng Permit.

### 11.3. Decision phải được bind với actor và resource

Example request ID và resource ID chỉ là một phần của binding. Production cần bind thêm actor/workload, resource type, tenant, action, policy dependencies, required field/variant và timeframe. Một response bị tráo giữa hai requests không thể dùng làm capability.

## 12. Domain PEP: mọi adapter phải dùng chung hành động nghiệp vụ

Một cách tổ chức:

~~~text
REST handler ------------+
GraphQL resolver --------+
gRPC method -------------+--> DocumentCommands.updateTitle(ctx, cmd)
Queue consumer ----------+                |
CLI/admin (authorized) --+                +--> PEP / central PDP
                                          +--> tenant-scoped repository
                                          +--> transaction + audit/outbox
~~~

Không để GraphQL/worker gọi **repo.updateById** trực tiếp khi REST đã dùng policy. Package boundary, code owners, architectural tests và database least privilege giúp ngăn bypass.

### 12.1. Code domain command

~~~ts
type TrustedContext = {
  actor: Actor;
  tenant: VerifiedTenant;
  callerWorkloadId: string;
  requestId: string;
};

async function updateDocumentTitle(
  ctx: TrustedContext,
  command: { documentId: string; title: string; expectedVersion: number }
) {
  const meta = await documentRepo.findMetadataWithinTenant(
    ctx.tenant.id, command.documentId
  );
  if (!meta) throw new NotFoundError();
  if (meta.version !== command.expectedVersion) {
    throw new ConflictError("STALE_VERSION");
  }

  const decision = await requirePermit(
    policyClient,
    {
      actor: ctx.actor,
      tenant: ctx.tenant,
      callerWorkloadId: ctx.callerWorkloadId,
      requestId: ctx.requestId,
      action: "document:update:title",
      resource: {
        kind: "Document",
        id: meta.id,
        tenantId: meta.tenantId,
        projectId: meta.projectId,
        status: meta.status,
        version: meta.version
      },
      context: {
        purpose: "edit_title",
        nowMs: Date.now(),
        minimumPolicyVersion: "v13"
      }
    },
    o => o.type === "allowedFields" || o.type === "requireAudit"
  );

  for (const o of decision.obligations) {
    if (o.type === "allowedFields" && !o.fields.includes("title")) {
      throw new AuthorizationDenied("TITLE_FIELD_NOT_ALLOWED");
    }
    if (o.type === "requireAudit" &&
        !domainAudit.supportsAtomicOutbox()) {
      throw new AuthorizationUnavailable("AUDIT_REQUIRED");
    }
  }

  return documentRepo.transaction(async tx => {
    const updated = await tx.updateTitleIfCurrent({
      tenantId: ctx.tenant.id,
      documentId: meta.id,
      expectedVersion: meta.version,
      requiredStatus: "draft",
      newTitle: command.title
    });
    if (!updated) throw new ConflictError("STATE_CHANGED");

    await domainAudit.recordWithinTransaction(tx, {
      actorId: ctx.actor.id,
      tenantId: ctx.tenant.id,
      resourceId: meta.id,
      action: "document:update:title",
      decisionId: decision.decisionId,
      policyVersion: decision.policyVersion,
      outcome: "COMMITTED"
    });
    return updated;
  });
}
~~~

Giới hạn của ví dụ: **updateTitleIfCurrent** phải thật sự enforce tenant/status/version, không chỉ nhận tham số; **tenant** và **actor** phải do trusted context factory tạo; **decision binding**/policy freshness đầy đủ được bổ sung trong production. Nếu IAM role bị thu hồi giữa check và commit, cần consistency/revalidation contract, vì SQL transaction không tự khóa IAM từ service khác.

### 12.2. Đọc tài nguyên cũng cần guard

Không lấy full entity rồi trả luôn khi action read chỉ cho một số field. PDP có thể trả allowedFields; serializer/GraphQL resolver/query phải enforce. Một document:read Permit không phải document:export, không bao hàm attachments, count hoặc field nhạy cảm.

### 12.3. HTTP 403 chưa chứng minh an toàn

Nếu UPDATE xảy ra trước guard hoặc được thực hiện ở callback/worker khác, HTTP 403 vẫn có side effect trái quyền. Test phải kiểm DB, queue, file và audit sau Deny.

## 13. API của central policy service cũng phải được bảo vệ

PDP endpoint có thể là một công cụ **thăm dò quyền, roles và tài nguyên** nếu caller tự chọn actor/tenant/resource rồi hỏi bất kỳ. Không mở direct PDP API cho web client hoặc mọi service chỉ vì chạy trong private network.

### 13.1. AuthN/Audience của PDP caller

- Resource service gọi PDP qua mTLS hoặc workload token có issuer/audience/expiry hợp lệ.
- PDP xác minh workload W-DOC, W-BILL, W-EXPORT và action/resource types được hỏi.
- Một W-EXPORT không thể giả actor GlobalAdmin bằng trường JSON.
- Policy simulation dành cho admin/CI cần permission riêng và audit, không dùng runtime endpoint làm oracle.
- Giới hạn query rate, payload size, concurrency và debug details.

### 13.2. Trust của thuộc tính

Một caller có thể cung cấp owner/project/status từ database domain mà nó kiểm soát, nhưng không được tự gửi **actorIsGlobalAdmin=true** rồi PDP tin. Role/membership/tenant grants lấy từ PIP có thẩm quyền hoặc attested assertions với source/version/expiry kiểm được.

### 13.3. Confused deputy ở PDP

Transport mTLS xác minh **ai gọi PDP**, không chứng minh caller được ra quyết định thay user U-17 cho mọi tenant. Cần bound origin actor/delegation, workload scope và quyết định authorization của caller đối với policy API.

### 13.4. Cross-tenant information oracle

Deny reason không nên trả owner, private project name, role list hoặc dữ liệu tenant B cho caller tenant A. PDP audit/logs có access policy riêng. Có thể dùng generic reason code ở edge, giữ chi tiết trong audit đã phân quyền.

## 14. Policy rules: logic thống nhất và deny precedence

Ví dụ dạng policy pseudocode, không phải syntax cụ thể của engine:

~~~text
POLICY document:update:title
  IF actor enabled
     AND caller_workload allowed for Document
     AND verified_tenant == resource.tenant
     AND actor has ProjectEditor scoped to resource.project
     AND resource.status == draft
     AND resource.classification != restricted
     AND no explicit Deny applies
  THEN Permit
       obligation allowedFields = [title]
       obligation auditRequired = true
  ELSE Deny

POLICY invoice:approve
  IF actor has FinanceApprover in tenant/project
     AND invoice.status == pending
     AND amount <= actor.approval_limit
     AND creator.realHumanId != approver.realHumanId
     AND tenant active
     AND no explicit Deny applies
  THEN Permit
  ELSE Deny
~~~

Một policy engine thật cần **combining algorithm**, missing-attribute handling và conflict semantics rõ. Không dùng “Allow role Admin” wildcard để bỏ tenant/object. **Policy Deny** ở cấp global/tenant có thể ưu tiên broad RBAC theo thiết kế deny-overrides.

### 14.1. Role và attribute

RBAC cho role/permission assignment, nhưng role cần scope. ABAC bổ sung owner, project, amount, status, device, purpose, time và approval. Một user có role ProjectEditor trong tenant A vẫn có thể bị Deny trên D-102 thuộc project khác.

### 14.2. SoD và delegation

No self-approval phải xét **real human identity**, không coi worker service account hay alternate user account là approver độc lập. Delegation/impersonation cần scope, session expiry, real actor, effective subject và audit rõ; không cho support read-only chạy invoice:approve.

### 14.3. Missing rule và action mới

Thêm **document:archive** chưa có policy phải trả NotApplicable/Deny, không tự mượn document:update hay cho phép vì HTTP POST. Mọi action mới cần owner/test/review/rollout.

## 15. PIP: thuộc tính từ đâu và độ mới thế nào?

| Thuộc tính | Source of truth | Rủi ro |
|---|---|---|
| Actor enabled | Identity service | User bị khóa nhưng cache cũ vẫn active |
| Tenant role/membership | Tenant/IAM service | Quyền bị thu hồi |
| Project ACL | Project service | User chuyển team |
| Document owner/status/version | Document service | Object đã chuyển owner/approved |
| Invoice amount/SoD | Billing service | Amount/creator thay đổi |
| Delegation/impersonation | Grant/session service | Session revoked/expired |
| PolicyVersion | PAP/Policy registry | PDP replica dùng policy cũ |
| Device assurance | Risk/session service | Device không compliant |
| Tenant suspension/region | Tenant config service | Tenant offboard/chuyển vùng |

### 15.1. Attribute provenance

PDP phải biết trường nào do nguồn nào đảm bảo. Một request JSON từ client không đáng tin để xác định user role; một resource assertion từ domain service phải được bind source/workload identity, tenant/object ID và version theo kiến trúc.

### 15.2. Freshness và revocation

Cache TTL 10 phút không tương thích SLA revoke 30 giây. Dùng epoch/version fence, invalidation event, bounded authorization lease hoặc online recheck cho action nhạy cảm. Khi PIP timeout hoặc attribute thiếu, **Indeterminate**, không mặc định Permit.

### 15.3. Vòng gọi PDP ↔ PIP

Nếu PDP gọi Document Service PIP và PIP endpoint lại gọi PDP giống business route, có thể tạo call cycle. Thiết kế dedicated trusted PIP metadata interface với workload identity/least privilege, hoặc resource service cung cấp authoritative metadata; tránh privilege mở rộng tùy tiện.

### 15.4. Hạn chế fan-out

Một decision đòi 8 remote PIP calls có thể gây latency/cascading outage. Dùng scoped batch lookup, prefetch authoritative metadata, cache có version/expiry, và timeouts. Không bỏ kiểm owner/project chỉ để tăng throughput.

## 16. Multi-tenant và object-level authorization vẫn ở data boundary

Central PDP không thay **WHERE tenant_id**, composite foreign keys hoặc RLS.

~~~sql
CREATE TABLE documents (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  project_id uuid NOT NULL,
  owner_user_id uuid NOT NULL,
  title text NOT NULL,
  status text NOT NULL,
  classification text NOT NULL,
  version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id)
);

SELECT id, tenant_id, owner_user_id, project_id, status, version
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id;
~~~

Lookup chỉ phục vụ metadata policy, chưa cho Permit document:read. Không lộ nội dung/owner của object ngoài tenant trong response.

### 16.1. Conditional update chặn TOCTOU cơ bản

~~~sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND status = 'draft'
  AND version = :decision_resource_version
RETURNING id, version;
~~~

0 rows nghĩa là không commit thay đổi. Query không tự check role, ACL, classification hoặc SoD ngoài điều kiện đã mô tả; domain PEP vẫn bắt buộc.

### 16.2. PostgreSQL RLS như defense in depth

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_isolation ON documents
FOR ALL
USING (
  tenant_id = NULLIF(
    current_setting('app.verified_tenant_id', true), ''
  )::uuid
)
WITH CHECK (
  tenant_id = NULLIF(
    current_setting('app.verified_tenant_id', true), ''
  )::uuid
);
~~~

Trong mỗi transaction, gọi **set_config('app.verified_tenant_id', trustedTenant, true)** trên đúng connection rồi truy vấn. Custom setting không phải boundary trước SQL injection tùy ý, app role không dùng superuser/BYPASSRLS, không giữ tenant setting qua pooled connection. RLS tenant đơn giản không thay object/field policy.

### 16.3. Field-level và collection policy

Một Permit document:read kèm allowedFields không cho phép API trả full entity. List/search/count phải filter visibility trước pagination; export có action riêng, lọc rows/fields và output download authorization. CDN, signed URL và object storage cần PEP riêng, không được public vì database đã kiểm quyền.

## 17. Service-to-service, OBO và confused deputy

~~~text
End user U-17 -> BFF W-BFF -> Document Service W-DOC
                                     |
                                     +--> Central PDP / PIP
                                     +--> Storage service
~~~

mTLS hoặc workload token chứng minh W-BFF gọi W-DOC; không chứng minh U-17 được sửa D-201. **Workload authorization** và **business actor/delegation authorization** là hai điều kiện riêng.

### 17.1. Đừng tin X-User-ID từ một caller bất kỳ

Dùng signed context, token exchange có issuer/audience/expiry, peer mTLS trust boundary hoặc verified delegation chain. Không nhận body **actorId=GlobalAdmin** hoặc **tenant=T-BETA** làm principal.

### 17.2. Real actor khác effective subject

Support U-SUPPORT impersonate U-17: audit realActor=U-SUPPORT, effectiveSubject=U-17, workload=W-DOC, sessionId/scope/expiry. Policy phải xét giới hạn của support actor; không dùng toàn bộ quyền target để bypass action nhạy cảm hoặc SoD.

### 17.3. Confused deputy

Export worker có credential đọc rộng nhưng user chỉ được xuất Project P-10. Nếu worker dùng credential để export toàn tenant theo job payload, người dùng đã lợi dụng service làm deputy có quyền cao. Giải pháp: validated job/actor, tenant/item/field scope, PDP tại execution, origin storage private và output permission.

### 17.4. Một decision không áp cho mọi downstream action

invoice:approve ở Billing Service không tự cấp payment:transfer ở Payments Service. Mỗi side effect mới có action/resource/approval semantics riêng; caller service được xác thực không đủ.

## 18. Worker, queue, events và background jobs

Đường async không đi qua HTTP PEP, vì vậy consumer có PEP riêng.

~~~mermaid
sequenceDiagram
  participant U as User
  participant A as API PEP
  participant P as Central PDP
  participant O as Domain DB/Outbox
  participant B as Broker
  participant W as Worker PEP
  U->>A: Submit export T-ALPHA
  A->>P: Check document:export
  P-->>A: Permit/Deny
  alt Permit
    A->>O: Commit job + outbox
    O->>B: Publish
    B->>W: Deliver/retry
    W->>W: Verify trusted job, tenant, actor
    W->>P: Reauthorize actor/workload/items
    P-->>W: Permit/Deny
    W->>O: Conditional result + audit/outbox
  else Deny
    A-->>U: No job
  end
~~~

### 18.1. Enqueue vs execution

**Enqueue PEP** kiểm user được submit job không. **Execution PEP** kiểm worker permission, actor/delegation còn hợp lệ, tenant/object/field scope và resource version. Nếu role revoked khi job chờ, thường reauthorize; snapshot lease chỉ hợp lệ nếu workflow đã phê duyệt với scope/expiry/revocation.

### 18.2. Message JSON không tự trusted

Một queue payload có tenantId/actorId/action vẫn là dữ liệu do producer tạo. Worker cần trusted job record/attestation, broker ACL, workload identity và resource tenant checks, không chấp nhận **isAdmin=true** trong payload.

### 18.3. Batch/atomic/partial

Một Permit cho D-101 không tự bao gồm 99 documents khác. Atomic batch rollback khi bất kỳ item Deny; partial batch xử lý chỉ các items được phép và không lộ denied metadata. Có thể dùng bulk visibility predicate nếu chính sách tương đương per-item.

### 18.4. DLQ, replay và outbox

Replay tool cần action message:replay và tenant/topic scope. Consumer replay đi qua cùng PEP, không chế độ skip auth. Transactional outbox, idempotency key per tenant/action/operation và external reconciliation giảm duplicate side effects; **broker exactly-once không bảo đảm exactly-once end-to-end**.

## 19. Cache và revoke: những Permit dễ trở nên lỗi thời

Một cache key có thể cần:

~~~text
originActor + effectiveSubject + callerWorkload
+ verifiedTenant + action + resourceType + resourceId/version
+ membership/ACL/delegation versions + policyVersion
+ context/purpose/device/time dependencies
~~~

Đây là ý tưởng chứ không là key đầy đủ cho mọi rule. Không dùng cache theo resourceId đơn lẻ hoặc lấy kết quả tenant A cho B.

### 19.1. Cache quyết định khác cache response

Cached Permit chỉ nói quyền được đánh giá; cached DTO có thể chứa fields của actor trước. CDN, GraphQL DataLoader, server response cache cũng phải partition/revalidate theo tenant/actor/field/version hoặc không shared-cache private.

### 19.2. Revoke có latency contract

Cached Permit 10 phút không đạt yêu cầu disable trong 30 giây. Có thể dùng event invalidation, membership/policy epoch, short lease hoặc online PIP recheck. Đo **maximum revoke propagation lag** và cảnh báo stale decisions.

### 19.3. Policy v13/v14 đồng thời

Một Deny mới ở v14 có thể chưa đến local PDP v13. Dùng minimum version floor, signed bundle, rollout acknowledgment, readiness check và drift metric. Không so version lexical đơn giản.

### 19.4. Cached Deny cũng gây lỗi vận hành

User mới được cấp role nhưng cache Deny cũ có thể chặn lâu. Dùng TTL/invalidation riêng, nhưng không “sửa” bằng fail-open khi không chắc actor có quyền. Bảo mật và khả dụng phải có contract đo được.

## 20. High availability và fail closed khi central PDP gián đoạn

Một PDP remote có thể là critical dependency của nhiều microservice. Cần thiết kế tính sẵn sàng nhưng không hy sinh bất biến **no Permit, no side effect**.

| Failure | Tín hiệu | Phản ứng PEP an toàn |
|---|---|---|
| PDP timeout | Deadline expired | Indeterminate/unavailable, chặn side effect |
| PDP trả HTTP 5xx | Runtime/infra error | Retry có giới hạn nếu còn budget; không allow-all |
| TLS/mTLS lỗi | Untrusted peer/expired cert | Chặn, không fallback HTTP không mã hóa |
| PDP replica policy stale | Version dưới minimum | Reject cached/stale Permit |
| PIP unavailable | Membership/ACL không kiểm được | Indeterminate, không đoán quyền |
| Policy bundle signature invalid | Integrity failure | Không đánh giá bằng bundle không tin cậy |
| Decision response thiếu field | Contract mismatch | Chặn, alert SDK/schema incompatibility |
| Unknown mandatory obligation | PEP không thể enforce | Không phát dữ liệu/ghi DB |
| Service không gửi resource metadata | Missing context | Deny/Indeterminate; không tự Allow |
| Rate-limit/throttling PDP | 429/overload | Bounded backoff, fail closed |
| Network partition | Không đến được central PDP | Chặn hoặc safe offline policy được duyệt |
| Audit requirement unavailable | Obligatory evidence không ghi được | Không commit nếu policy đòi atomic audit |
| Broken circuit | Circuit breaker open | Không dùng stale Permit ngoài freshness |
| Fallback policy bị expired | Old signed bundle | Reject hoặc chỉ xử lý operations đã được policy cho phép rõ |

### 20.1. Circuit breaker không phải cơ chế bỏ qua phân quyền

Circuit breaker giới hạn việc gọi PDP khi service lỗi nặng, giúp tránh cascade. Khi open, nó trả **authorization unavailable** hoặc đánh giá bằng **fallback artifact được phép và còn hiệu lực**, không nhảy sang **return true**.

### 20.2. Bounded retries

Một API có deadline 300 ms không nên retry PDP 10 lần với timeout 1 s. Ví dụ nội bộ có thể dành 50–100 ms cho PDP tùy SLO thực tế; chọn số qua measurements. Retry lỗi mạng/transient có budget, jitter, idempotency và không retry side effect chưa reconciled.

### 20.3. Caching trong outage

Nếu policy cho phép dùng một signed local bundle còn trong min version/freshness, PEP có thể evaluate local. Nhưng nếu quyền phụ thuộc live IAM disable hoặc owner state mà không có dữ liệu mới, **không được Permit theo cache vô hạn**. Phân loại action: read public assets có thể khác pay/role:assign/export data.

### 20.4. Availability và consistency là hai loại quyết định

Một số business operations có thể postpone; một số system maintenance dùng workload policy được thiết kế riêng. **Không “tự cấp quyền khẩn cấp” vì PDP hỏng.** Break-glass nếu có phải là action/capability được quản lý với scope, expiry, step-up, approval, reason và audit, không hidden bypass.

### 20.5. Distinguish Deny from unavailable

Domain Deny không nên tự động retry vô hạn; PDP outage có thể retry có kiểm soát. 403 và 503 có ý nghĩa vận hành khác, nhưng **cả hai đều không được tạo unauthorized write**. Metric cần phân biệt policy-driven Deny và infrastructure-Indeterminate.

## 21. TOCTOU, transaction và consistency giữa nhiều service

Một authorization decision chỉ đánh giá trên snapshot thuộc tính tại một thời điểm. Nếu state đổi sau đó, caller có thể thực thi action trên thực tế không còn được phép.

~~~mermaid
sequenceDiagram
  participant A as Actor
  participant S as Document Service
  participant P as Central PDP
  participant DB as Document DB
  participant IAM as IAM/ACL
  A->>S: Update D-101 (version 7)
  S->>P: Ask Permit based on owner/role/status v7
  P-->>S: Permit
  IAM->>IAM: Revoke role or change ACL
  DB->>DB: Document becomes approved v8
  S->>DB: Unsafe UPDATE by id
  Note over S,DB: Nếu không check version/status/freshness, có thể ghi trái policy
~~~

### 21.1. Conditional SQL là lớp bảo vệ gần data

~~~sql
UPDATE documents
SET title = :validated_title, version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND version = :version_seen_by_pdp
  AND status = 'draft'
RETURNING id, version;
~~~

Một UPDATE trả 0 rows không được báo success/COMMITTED. Việc compare-and-swap giúp chặn lost updates và một số TOCTOU, nhưng không giải quyết role revoke trong IAM nếu DB không chứa membership version.

### 21.2. Khi attribute nằm ở hệ thống khác

Transaction của Document DB không khóa IAM Service. Có thể dùng short-lived decision lease với thời gian/rủi ro phù hợp, policy epoch/grant version fence, revalidation gần commit hoặc synchronization architecture để đáp ứng revoke SLA. **Đừng quảng cáo strong consistency giữa nhiều service nếu không thực sự triển khai.**

### 21.3. Mutations có nhiều object

Transfer owner có ít nhất document, current owner và new owner; invoice approve phụ thuộc invoice, creator và approval records. PDP context phải phản ánh toàn bộ resource/relationships; transaction phải bảo vệ invariant local, còn cross-service steps cần saga/compensation và authorization ở mỗi bước.

### 21.4. Decision response không phải object capability vô hạn

Không cho worker mang **decisionId=DEC-901** rồi đổi resource/action trên queue. Nếu dùng signed decision token, nó phải bind actor, workload/audience, tenant, action, resource/version, expiry và replay/revoke semantics. Bản thân decisionId chỉ nên là correlation reference.

## 22. Policy lifecycle: thay đổi policy tập trung có kiểm soát

Một PAP tốt không chỉ là màn hình thêm rule. Nó phải cung cấp **policy governance**:

1. **Author:** Đề xuất rule theo domain, tên action/resource chuẩn.
2. **Validate:** Schema/lint, conflict detection, missing attributes, deny precedence.
3. **Simulate:** Thử decision trên fixtures hoặc shadow observations được phép.
4. **Review:** Domain owner/Security review, SoD với high-privilege policies.
5. **Approve:** Hai người nếu policy thay phạm vi global hoặc quyền đặc biệt.
6. **Build:** Tạo immutable versioned policy bundle, integrity checks.
7. **Publish:** Rollout đến PDP replicas/sidecars hoặc remote PDP.
8. **Observe:** Version convergence, Permit/Deny delta, errors, latency.
9. **Rollback:** Có kế hoạch an toàn, không quay lại policy cũ mở quyền đã revoke.
10. **Audit:** Actor real, change diff, ticket, approvals, version, time.

### 22.1. Policy-as-code và test

Một policy bundle có thể đi kèm metadata:

~~~yaml
policyBundle:
  id: "document-authorization"
  version: "v14"
  owner: "document-domain"
  defaultEffect: "Deny"
  combiningAlgorithm: "deny-overrides"
  requiredAttributes:
    - "verifiedTenantId"
    - "actorMembershipVersion"
    - "resourceTenantId"
    - "resourceVersion"
  actions:
    - "document:read"
    - "document:update:title"
    - "document:export"
~~~

Đây **chỉ là YAML minh họa**, không giả là một chuẩn policy engine. Với sản phẩm thực, dùng schema và syntax chính thức, định nghĩa việc load PIP và cách combine rule đầy đủ. Một file YAML không tự thực thi quyền ở services.

### 22.2. Canary và shadow

Trong shadow mode, policy mới đánh giá **would Permit/Deny** nhưng không thay quyết định enforcement thật. Dùng kết quả để phát hiện rule mở quyền không mong muốn, kiểm version/attribute gaps và latency. **Shadow Permit không được dùng mở quyền.**

### 22.3. Rollback security-sensitive

Rollback từ v14 Deny sang v13 Allow có thể hồi sinh đặc quyền đã bị thu hồi. Cần rollback gate theo minimum policy epoch, incident review hoặc một release fix mới chứ không tự phục hồi bản cũ chỉ vì availability.

### 22.4. Policy engine và SDK version khác nhau

PDP bundle v14 có nghĩa khác SDK v4. Khi policy thêm obligation **maskFields** mà SDK cũ không hỗ trợ, PEP phải chặn hoặc nâng cấp tương thích. Kiểm **contract conformance** giữa Go/Java/Node, không giả cùng JSON thì cùng semantics.

### 22.5. Quản trị PAP cũng cần AuthZ

Chỉ role **policy:publish** scoped và người được approve mới thay policy. TenantAdmin của T-ALPHA không tự được publish global rule cho tất cả tenants. Audit/admin simulator/rollback endpoints có quyền riêng, tránh self-escalation.

## 23. Audit central PDP và enforcement outcome

PDP biết đã trả Permit hay Deny, nhưng **thường không biết resource service có commit update hay trả bytes thành công không**. Tách hai loại sự kiện:

- **AuthorizationDecisionEvaluated**: PDP effect, policy/attribute version và request binding.
- **EnforcementOutcome**: PEP blocked, data released, transaction committed/rolled back, job queued hoặc stream aborted.

Ví dụ event đã commit:

~~~json
{
  "eventId": "AUD-901",
  "occurredAt": "2026-12-01T09:00:00Z",
  "requestId": "REQ-901",
  "decisionId": "DEC-901",
  "realActorId": "U-17",
  "effectiveSubjectId": "U-17",
  "callerWorkloadId": "W-DOC",
  "verifiedTenantId": "T-ALPHA",
  "action": "document:update:title",
  "resourceType": "Document",
  "resourceId": "D-101",
  "resourceVersionBefore": 7,
  "resourceVersionAfter": 8,
  "policyVersion": "v14",
  "authorizationEffect": "Permit",
  "enforcementOutcome": "COMMITTED",
  "entryPoint": "graphql",
  "domainTransactionId": "TX-901"
}
~~~

### 23.1. PDP telemetry khác domain audit

PDP log chỉ cho biết **DEC-901 Permit**; nếu DB rollback thì domain audit không được nói COMMITTED. Trường **enforcementOutcome=FAILED/ROLLED_BACK** phù hợp hơn; policy evaluation success không đồng nghĩa business operation success.

### 23.2. Transactional outbox

Với domain writes, có thể ghi business update và audit/outbox row trong cùng DB transaction để tránh update đã commit mà evidence bắt buộc mất. Outbox publisher gửi sau commit; consumer dedup theo stable eventId. Với side effect ngoài DB, cần xác nhận qua saga/receipt/reconciliation, không log completed ngay khi enqueue.

### 23.3. Deny/Indeterminate audit

Deny và PDP unavailable vẫn cần telemetry reason, policyVersion nếu có, actor/workload/tenant/action/resource ref và **no-effect** outcome. Khi resource tenant mismatch, audit nội bộ có thể giữ claimed/verified tenant nhưng tenant A không được đọc metadata riêng của tenant B.

### 23.4. Bảo vệ chính audit store

Audit chứa actor, tenant, resources, roles, approvals và reasons nhạy cảm. API audit:read/export có tenant/object/field scope, retention, tamper evidence khi cần và least-privilege writer. Không log raw bearer token, OBO assertion, policy secret, account credentials hoặc PII không cần.

### 23.5. Correlation qua các service

Gắn requestId/correlationId/causationId/decisionId/transactionId để điều tra, nhưng không coi chúng là quyền. Một attacker biết decisionId không thể tải resource; audit query không trả chính sách nội bộ/actor mapping ngoài scope.

## 24. Metrics, tracing, SLO và vận hành

Một central policy service cần đo:

| Metric/Signal | Lý do |
|---|---|
| PDP decision latency p50/p95/p99 | Tác động request path và fan-out |
| PDP error/timeout/Indeterminate | Phụ thuộc có lỗi, PEP fail-safe |
| Permit/Deny/NotApplicable ratio theo action | Phát hiện policy drift/mapping lỗi |
| PolicyVersion distribution | PDP replicas/sidecars dùng bundle cũ |
| PIP freshness/missing attribute | Decision input không đủ |
| Membership revoke propagation lag | Đánh giá SLA revoke |
| Unsupported obligation count | SDK/PEP chưa tương thích |
| Missing decision correlation at domain sink | Có thể có đường bypass |
| Wrong-tenant resource mismatch count | Phát hiện lỗi context/cross-tenant |
| Authorization cache stale invalidation lag | Phát hiện cached Permit sai |
| Bulk/list authorization query cost | Theo dõi performance khi nhiều objects |
| Audit/outbox backlog | Evidence chưa xuất hoặc mất tính kịp thời |
| Worker execution after actor revoke | Phát hiện async policy bypass |
| Decision service authentication failure | Workload credential/config drift |

### 24.1. Cardinality và dữ liệu nhạy cảm

Không đưa userId, resourceId, raw JWT, signed URL, document title vào metric labels hoặc tracing baggage công khai. Có thể aggregate theo action/service/effect/tenant tier nếu phù hợp; dữ liệu chi tiết trong audit có access controls. PDP nhận metadata cũng phải tuân data minimization.

### 24.2. Error budget không cho phép bỏ authz

Nếu một SLO PDP bị vi phạm, xử lý qua scaling, caching được kiểm soát, circuit breaker fail-safe hoặc giới hạn tính năng; không bật allow-all cho traffic quan trọng. Làm suy yếu security để giữ 2xx rate là false success.

### 24.3. Distributed tracing

Một trace có thể nối Gateway → Document → PDP → PIP → DB, nhưng trace headers do client cung cấp không được dùng làm authenticated identity. Sanitization/redaction và sampling không thay audit evidence bắt buộc.

### 24.4. Runbook khi PDP down

1. Xác nhận PDP replicas, mTLS, policy bundle version và PIP dependencies.
2. Xác định affected actions/tenants và đo Indeterminate rate.
3. Bảo đảm PEP đang fail closed, không có bypass fallback.
4. Áp approved fallback/local bundle nếu đáp ứng version/freshness.
5. Khôi phục dịch vụ qua rollout/redeploy đúng quyền.
6. Đối chiếu audit/outbox và kiểm dữ liệu nhạy cảm không bị phát trái quyền.
7. Viết regression test, cập nhật incident runbook.

## 25. Hiệu năng: giảm chi phí quyết định mà không giảm scope

### 25.1. Bulk authorization

Một list có 10.000 rows không nhất thiết cần 10.000 remote PDP calls nếu domain có thể biên dịch **visibility predicate** tương đương. Nhưng predicate phải giữ tenant, project, share, classification, deny, field projection và context. So kết quả với per-object evaluator trong test.

### 25.2. Caching theo rủi ro

Một public asset read và payment approve có SLA/freshness khác nhau. Cho phép caching longer cho rules immutable/public được duyệt; user role, owner, SoD, payment amount cần freshness nghiêm ngặt hơn. Không dùng một TTL 30 phút cho mọi action.

### 25.3. PIP prefetch và batch

Resource service có thể load metadata tenant-scoped một lần và đưa vào PDP với trusted source; PDP có thể batch membership checks. Không đưa toàn bộ customer PII vào policy engine khi chỉ cần ownerId/projectId/status.

### 25.4. Token claims chỉ dùng đúng chức năng

JWT chứa roles có thể là snapshot stale. Không coi role claim dài hạn là nguồn duy nhất khi cần revoke nhanh, đặc biệt actor disable, tenant suspension hoặc delegated session revoke. Query PIP/version fences theo security contract.

### 25.5. Không hy sinh fairness đa tenant

Một tenant có tải PDP lớn có thể ảnh hưởng tenants khác. Dùng throttling/bulkhead, quotas, caller identity, per-action budgets và capacity planning. Nhưng throttle là cơ chế bảo vệ vận hành, không thay permission của user.

## 26. Những lỗi thường gặp khi triển khai Central policy service

### Lỗi 1: Gateway đã kiểm JWT nên domain không cần quyền

**Sửa:** Domain service PEP kiểm actor, action, object, tenant, field và state; Gateway chỉ là lớp đầu.

### Lỗi 2: PDP trung tâm nhưng GraphQL bypass

GraphQL resolver gọi repository trực tiếp. **Sửa:** Shared domain command/query service và architecture tests.

### Lỗi 3: mTLS service identity được xem như quyền của user

W-EXPORT có quyền kỹ thuật đọc DB nhưng user U-17 không được export tenant B. **Sửa:** Workload plus actor/delegation/tenant policy.

### Lỗi 4: Role Admin không có scope

Admin T-ALPHA được dùng ở T-BETA. **Sửa:** RBAC assignment scoped và object tenant verification.

### Lỗi 5: PDP nhận owner/role/tenant tự khai trong JSON

PDP ra Permit trên attribute giả. **Sửa:** Authoritative PIP, trusted metadata source và input integrity.

### Lỗi 6: PDP response bị reuse cho resource khác

Decision D-101 dùng cho D-201. **Sửa:** Bind subject, tenant, action, resource type/id/version, expiry.

### Lỗi 7: PDP timeout thì return true

**Sửa:** Fail closed, unavailable status và approved fallback có expiry/version.

### Lỗi 8: NotApplicable bị hiểu là Permit

Action mới chưa có rule nhưng wrapper cho tiếp tục. **Sửa:** Default deny với typed effects.

### Lỗi 9: Unsupported obligation bị bỏ qua

PDP yêu cầu maskFields, service trả full entity. **Sửa:** PEP reject khi không enforce mandatory obligations.

### Lỗi 10: Policy v14 đã deny nhưng sidecar v13 allow

**Sửa:** Minimum policy epoch, policy distribution monitoring/invalidation.

### Lỗi 11: Cached Permit không có actor/tenant key

A/tenant A dùng Permit của B/tenant B. **Sửa:** Cache context binding và freshness.

### Lỗi 12: PIP lỗi thì gán membership mặc định

**Sửa:** Indeterminate, không tự tăng quyền.

### Lỗi 13: PDP gọi PIP qua vòng PIP lại gọi PDP

**Sửa:** Dedicated trusted metadata contract, graph dependency reviews.

### Lỗi 14: Policy updated mà không review/SoD

Người tự mở quyền global qua PAP. **Sửa:** Versioned policy-as-code, owners, approvals và audit.

### Lỗi 15: Policy rules bị copy thành if-else trong mỗi service

Rule drift. **Sửa:** Central semantics và conformance tests.

### Lỗi 16: Document Service gửi resourceTenant không khớp DB

**Sửa:** Tenant-scoped authoritative lookup và binding checks.

### Lỗi 17: Chỉ check tenant, bỏ object/project owner

User cùng tenant đọc project khác. **Sửa:** BOLA/object ACL và relationship policy.

### Lỗi 18: BOLA bị che bằng UUID khó đoán

**Sửa:** UUID chỉ định danh, không phải authorization.

### Lỗi 19: List filter sau pagination

Count/facet hoặc rows lộ metadata. **Sửa:** Visibility predicate trước pagination và aggregate.

### Lỗi 20: Export dùng permission read

**Sửa:** document:export action riêng, rows/fields/output authorization.

### Lỗi 21: Mass assignment sau generic Permit update

**Sửa:** Field allowlist/action cụ thể cho title, owner, tenant/classification.

### Lỗi 22: RLS context còn từ pooled request trước

**Sửa:** Transaction-local tenant setting, DB role least privilege, pool tests.

### Lỗi 23: TOCTOU đổi owner/status sau PDP Permit

**Sửa:** Conditional update, resource version fence và PIP freshness.

### Lỗi 24: Async worker tin job đã authorize một lần

Role revoked nhưng job vẫn execute. **Sửa:** Execute-time PEP hoặc approved scoped lease/revoke.

### Lỗi 25: DLQ replay chạy raw handler skip authorization

**Sửa:** Replay permission và cùng consumer guard.

### Lỗi 26: Audit ghi Permit thành COMMITTED

DB rollback nhưng audit sai. **Sửa:** Decision vs outcome và transactional outbox.

### Lỗi 27: PDP là permission oracle công khai

User hỏi quyền của actor khác với arbitrary resource. **Sửa:** PDP caller AuthN, scope, simulation permission, rate limits.

### Lỗi 28: PolicyVersion so sánh chuỗi lexical

v9 bị coi mới hơn v10. **Sửa:** Monotonic registry/epoch.

### Lỗi 29: Metrics/logs lưu raw context/token/PII

**Sửa:** Data minimization, redaction, protected audit and retention.

### Lỗi 30: Canary/shadow Permit được dùng mở quyền

**Sửa:** Shadow chỉ quan sát, không quyết định enforcement.

### Lỗi 31: Circuit breaker mở biến thành allow-all

**Sửa:** Fail closed; safe fallback phải được phê duyệt, còn hiệu lực và đủ attributes.

### Lỗi 32: Load test PDP chỉ chạy một tenant

Không phát hiện noisy neighbor hoặc cross-tenant cache. **Sửa:** Multi-tenant concurrency, high cardinality, failure tests.

## 27. Ma trận kiểm thử Central policy service

**Fixture:** U-17 ProjectEditor T-ALPHA/P-10; U-29 ProjectViewer T-ALPHA/P-20; U-34 FinanceApprover T-ALPHA/P-10; U-70 ProjectEditor T-BETA/P-90. D-101 thuộc T-ALPHA/P-10/draft/version 7, D-102 thuộc T-ALPHA/P-20/approved, D-201 thuộc T-BETA/P-90/draft. I-101 thuộc T-ALPHA/P-10/pending, I-201 thuộc T-BETA/P-90/pending. W-DOC, W-BILL, W-EXPORT là workloads có scope riêng. Các test cần kiểm **effect + side effect thật**, không chỉ HTTP code.

| # | Tình huống | Kết quả mong đợi |
|---|---|---|
| 1 | U-17 cập nhật title D-101 qua REST | Permit nếu object/field/status hợp lệ |
| 2 | U-17 cập nhật D-101 qua GraphQL | Cùng domain policy và outcome REST |
| 3 | U-17 cập nhật D-101 qua gRPC OBO hợp lệ | Cùng decision semantics và provenance |
| 4 | U-17 cập nhật D-201 tenant B | Deny ở mọi entry point |
| 5 | U-17 cập nhật D-102 khác project | Deny object permission |
| 6 | U-29 Viewer cố cập nhật D-102 | Deny function-level |
| 7 | U-70 cập nhật D-201 đúng tenant/project | Permit nếu đủ điều kiện |
| 8 | Client gửi tenantId=T-BETA trong body U-17 | Không đổi verified tenant |
| 9 | Client gửi X-User-ID=U-34 | Không đổi authenticated actor |
| 10 | JWT sai issuer hoặc audience | AuthN reject |
| 11 | W-BFF thiếu service identity hợp lệ | Resource service từ chối |
| 12 | W-EXPORT dùng mTLS nhưng không có actor/delegation scope | Không export |
| 13 | W-DOC giả resource metadata tenant B thành A | Trusted source/binding test chặn |
| 14 | Token hợp lệ nhưng account suspended | Không Permit |
| 15 | Tenant T-ALPHA bị suspended | Resource actions blocked theo policy |
| 16 | Resource D-201 được request dưới path T-ALPHA | Deny/not-found |
| 17 | D-101 owner/project thay đổi sau metadata lookup | Freshness/conditional check |
| 18 | ResourceId đoán được dạng UUID | Không cấp quyền theo khả năng đoán |
| 19 | Dùng Permit D-101 cho D-201 | Decision binding mismatch |
| 20 | Dùng Permit document:read cho document:delete | Action binding mismatch |
| 21 | Dùng Permit tenant A cho tenant B | Tenant binding mismatch |
| 22 | Dùng decisionId làm capability trực tiếp | Không cấp data/action |
| 23 | W-EXPORT query PDP cho user bất kỳ ngoài scope | Caller policy Deny |
| 24 | Web client trực tiếp gọi internal PDP | Không có client authorization |
| 25 | PDP reason trả owner của tenant B cho caller A | Privacy/response test FAIL |
| 26 | Role TenantAdmin của A áp trên tenant B | Deny |
| 27 | U-17 đọc document P-20 khi không share | Deny object-level |
| 28 | D-101 thuộc A nhưng SQL query chỉ theo id trùng B | Tenant scope test chặn |
| 29 | PDP trả explicit Deny dù broad Allow | Deny precedence |
| 30 | PDP trả NotApplicable | PEP default deny |
| 31 | PDP trả Indeterminate | PEP không side effect |
| 32 | PDP trả unknown effect string | Schema reject/fail closed |
| 33 | PDP response thiếu boundResourceId | Fail closed |
| 34 | PDP response boundAction khác request | Fail closed |
| 35 | PDP response decision expired | Không execute |
| 36 | Policy v13 dưới min v14 | Không reuse stale Permit |
| 37 | PDP Permit với allowedFields chỉ title | Không ghi owner/tenant |
| 38 | PDP Permit read với field masking | DTO/GraphQL/export không lộ field cấm |
| 39 | PDP trả unknown mandatory obligation | Chặn |
| 40 | PEP báo support obligation nhưng không thực thi | Integration test FAIL |
| 41 | User thêm isAdmin=true trong context | Không tăng quyền |
| 42 | Membership PIP unavailable | Indeterminate, không allow |
| 43 | PDP timeout | 503/blocked, không mutation |
| 44 | Central PDP TLS certificate invalid | Không fallback plaintext |
| 45 | PDP replica có policy bundle chữ ký sai | Reject |
| 46 | PDP circuit breaker open | Không allow-all |
| 47 | Safe fallback bundle quá hạn | Không dùng Permit |
| 48 | Local PDP v13 khi min policy v14 | Block/invalidate |
| 49 | New policy Deny chưa phát đến một pod | Version convergence test |
| 50 | Role U-17 revoked nhưng cache Permit còn | Trong revoke SLA phải block |
| 51 | Tenant membership version thay đổi | Invalidate/recheck |
| 52 | Resource owner version thay đổi | Không dùng stale decision |
| 53 | Cache key chỉ resourceId | Test phát hiện cross-user/tenant reuse |
| 54 | Cached Deny sau khi grant mới | TTL/invalidation vận hành đúng |
| 55 | PIP trả thiếu thuộc tính bắt buộc | Indeterminate, không mặc định Admin |
| 56 | REST route alias mới không gọi domain PEP | Architecture/integration test FAIL |
| 57 | GraphQL mutation gọi repository trực tiếp | Test FAIL |
| 58 | GraphQL nested field restricted được đọc qua alias | Field policy chặn |
| 59 | GraphQL DataLoader cache thiếu tenant key | Không lộ cross-tenant |
| 60 | Direct internal gRPC gọi command không context | Không default global user |
| 61 | User dùng document:list để tải export | Deny export riêng |
| 62 | List query áp filter sau pagination | Visibility tests FAIL |
| 63 | COUNT/facet tính cả object ngoài quyền | Không lộ thống kê |
| 64 | Batch update có một item Deny, atomic mode | Rollback toàn lô |
| 65 | Batch update có một item Deny, partial mode | Chỉ commit items Permit |
| 66 | Body PATCH ownerUserId bằng title action | Reject mass assignment |
| 67 | Signed URL private file được cấp không qua PEP | Test FAIL |
| 68 | CDN/object storage public origin bypass API | Test FAIL |
| 69 | Worker nhận job tenant B từ actor A | Verify provenance + resource policy chặn |
| 70 | Worker chạy sau actor role revoked | Reauthorize/lease contract đúng |
| 71 | Job payload originActorId bị giả | Trusted job/attestation check |
| 72 | Worker workload có credential rộng, actor thiếu quyền | Domain PEP Deny |
| 73 | DLQ replay chạy handler skip PEP | Test FAIL |
| 74 | Admin thiếu message:replay vẫn redrive | Deny |
| 75 | Worker retry duplicate operation | Idempotency, không commit hai lần |
| 76 | Transaction update DB rollback sau Permit | Audit không COMMITTED |
| 77 | Outbox publish same event twice | Consumer dedup |
| 78 | Async export result tải bởi user đã revoked | Output authorization theo policy |
| 79 | Worker gọi provider ngoài sau Deny | Test FAIL |
| 80 | Resource version đổi giữa PDP và UPDATE | Conditional write chặn |
| 81 | Role revoked tại IAM giữa PDP và commit | Freshness/revocation contract kiểm chứng |
| 82 | RLS transaction thiếu verified tenant | Không trả data |
| 83 | DB pool giữ tenant A trong request B | Concurrency test FAIL nếu lộ |
| 84 | DB application role có BYPASSRLS rộng | Config review FAIL |
| 85 | Audit PDP Permit nhưng domain rollback | Distinct decision/outcome |
| 86 | Audit event thiếu real actor khi impersonation | Test FAIL |
| 87 | Audit API của A đọc event B | Deny tenant/object scope |
| 88 | Logs/trace chứa raw JWT/PII/secret | Redaction/privacy test FAIL |
| 89 | PAP publish policy không review/SoD | Governance test FAIL |
| 90 | Shadow Permit được dùng để mở quyền production | Test FAIL |

### 27.1. Assertions cần kiểm cả data và vận hành

- **DB state:** title/owner/version/tenant không đổi khi Deny.
- **Output:** File export, response DTO, GraphQL fields, search results không lộ nội dung trái quyền.
- **Queue:** Không có job sau Deny ở submission; worker không commit khi thiếu execution Permit.
- **Audit:** effect, decisionId, policyVersion, actor/workload, resource, outcome khớp thực tế.
- **PDP:** Response ràng đúng request; service không gọi PDP theo quyền giả.
- **Cache:** Không có reuse Permit/DTO sai actor/tenant/action/field/version.
- **Operations:** PDP outage/rollout drift vẫn fail closed; telemetry có alert phù hợp.
- **Race:** Version, owner, membership hoặc SoD đổi giữa quyết định và side effect không tạo write sai.

### 27.2. Positive tests không được bỏ

Bên cạnh Deny, kiểm user được quyền vẫn dùng được read/write đúng scope, PDP hỗ trợ low-latency fallback được duyệt, policy publish không làm khóa nhầm mọi tenant, và masking đúng field. Kiểm negative và positive trên **cùng test fixtures** để nhìn thấy sự khác biệt do actor/tenant/action/resource.

## 28. Ví dụ integration tests TypeScript

Mã minh họa kiểu Jest/Vitest. Các hàm **testHarness**, **request**, **graphQLAs**, **policyFixture** và **testDb** do hệ thống kiểm thử cung cấp; không phải code chạy độc lập. Thực thi trên fixture cô lập, không thử tài khoản/tenant thật ngoài quyền.

~~~ts
describe("Central policy service enforcement", () => {
  beforeEach(async () => {
    await testFixture.resetTwoTenants();
  });

  it("denies a cross-tenant REST mutation without side effects", async () => {
    const before = await testDb.getDocument("T-BETA", "D-201");
    const response = await request(app)
      .patch("/api/tenants/T-ALPHA/documents/D-201/title")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ title: "forbidden", expectedVersion: before.version });

    expect([403, 404]).toContain(response.status);
    expect(await testDb.getDocument("T-BETA", "D-201")).toEqual(before);
    expect(await testAudit.committedUpdates("D-201")).toBe(0);
  });

  it("denies the same cross-tenant mutation via GraphQL", async () => {
    const before = await testDb.getDocument("T-BETA", "D-201");

    const response = await graphQLAs("TEST_TOKEN_U17", {
      query: "mutation($id: ID!, $v: Int!) { updateDocumentTitle(id:$id, title:\"forbidden\", expectedVersion:$v) { id } }",
      variables: { id: "D-201", v: before.version }
    });

    expect(response.errors?.length).toBeGreaterThan(0);
    expect(await testDb.getDocument("T-BETA", "D-201")).toEqual(before);
  });

  it("rejects a PDP Permit bound to a different resource", async () => {
    const before = await testDb.getDocument("T-ALPHA", "D-101");

    await testFixture.setPdpResponse({
      effect: "Permit",
      boundRequestId: "REQ-TEST",
      boundTenantId: "T-ALPHA",
      boundAction: "document:update:title",
      boundResourceId: "D-201",
      boundResourceVersion: before.version,
      policyVersion: "v14",
      obligations: []
    });

    const response = await testCommands.updateAs("U-17", {
      tenantId: "T-ALPHA",
      documentId: "D-101",
      title: "should-not-write",
      expectedVersion: before.version
    });

    expect(response.kind).toBe("AUTHORIZATION_UNAVAILABLE");
    expect(await testDb.getDocument("T-ALPHA", "D-101")).toEqual(before);
  });

  it("fails closed when remote PDP is unavailable", async () => {
    const before = await testDb.getDocument("T-ALPHA", "D-101");
    await testFixture.setPdpUnavailable(true);

    const response = await testCommands.updateAs("U-17", {
      tenantId: "T-ALPHA",
      documentId: "D-101",
      title: "blocked",
      expectedVersion: before.version
    });

    expect(["AUTHORIZATION_UNAVAILABLE", "BLOCKED"])
      .toContain(response.kind);
    expect(await testDb.getDocument("T-ALPHA", "D-101")).toEqual(before);
    expect(await testAudit.committedUpdates("D-101")).toBe(0);
  });

  it("rejects unknown mandatory obligations", async () => {
    const before = await testDb.getDocument("T-ALPHA", "D-101");
    await testFixture.forceUnknownPdpObligation("requiresExternalApproval");

    const response = await testCommands.updateAs("U-17", {
      tenantId: "T-ALPHA",
      documentId: "D-101",
      title: "blocked",
      expectedVersion: before.version
    });

    expect(response.kind).toBe("AUTHORIZATION_UNAVAILABLE");
    expect(await testDb.getDocument("T-ALPHA", "D-101")).toEqual(before);
  });

  it("rejects policy bundles below minimum policy version", async () => {
    const before = await testDb.getDocument("T-ALPHA", "D-101");
    await testFixture.setPdpPolicyVersion("v13");
    await testFixture.setMinimumPolicyVersion("v14");

    const response = await testCommands.updateAs("U-17", {
      tenantId: "T-ALPHA",
      documentId: "D-101",
      title: "blocked",
      expectedVersion: before.version
    });

    expect(response.kind).toBe("AUTHORIZATION_UNAVAILABLE");
    expect(await testDb.getDocument("T-ALPHA", "D-101")).toEqual(before);
  });

  it("does not execute a queued export after role revocation", async () => {
    const job = await testJobs.createAuthorizedExportJob(
      "U-17", "T-ALPHA", ["D-101"]
    );
    await testFixture.revokeRole("U-17", "T-ALPHA", "ProjectEditor");

    const result = await testWorker.runExportJob(job.id);

    expect(result.kind).toBe("BLOCKED");
    expect(await testStorage.findGeneratedExport(job.id)).toBeNull();
  });

  it("does not mix tenant contexts in concurrent operations", async () => {
    const [a, b] = await Promise.all([
      testCommands.readAs("U-17", "T-ALPHA", "D-101"),
      testCommands.readAs("U-70", "T-BETA", "D-201")
    ]);

    expect(a.tenantId).toBe("T-ALPHA");
    expect(b.tenantId).toBe("T-BETA");
    expect(a.resourceId).toBe("D-101");
    expect(b.resourceId).toBe("D-201");
    expect(await testDb.findCrossTenantDataLeaks()).toHaveLength(0);
  });

  it("separates PDP decision from domain commit in audit", async () => {
    await testFixture.forceDocumentCommitConflict("D-101");
    const outcome = await testCommands.updateAs("U-17", {
      tenantId: "T-ALPHA",
      documentId: "D-101",
      title: "conflict",
      expectedVersion: 7
    });

    expect(outcome.kind).toBe("CONFLICT");
    const audit = await testAudit.lastForResource("D-101");
    expect(audit.authorizationEffect).toBe("Permit");
    expect(audit.enforcementOutcome).not.toBe("COMMITTED");
  });
});
~~~

### 28.1. Runtime hợp đồng và integration tests

Test mocked PDP có thể kiểm binding, error mapping và PEP logic. Nhưng để chứng minh deployment an toàn còn phải kiểm:

- mTLS, issuer/audience, trusted actor propagation.
- PAP permissions và policy bundle distribution thật.
- PDP replicas dùng min version khi rollout/canary.
- PIP attribute freshness, latency, transport timeouts.
- DB pool/RLS, conditional mutation, GraphQL/gRPC/worker paths.
- CDN/storage/output và audit/outbox.
- DLQ replay sau revoke và noisy-tenant load.

### 28.2. Test policy bằng ma trận riêng

~~~text
Actor U-17, action document:update:title, D-101/T-ALPHA/draft
  -> Permit nếu role/project/field/version hợp lệ

Actor U-17, action document:update:title, D-102/T-ALPHA/approved
  -> Deny

Actor U-17, action document:update:title, D-201/T-BETA/draft
  -> Deny

Actor U-17, action document:delete, D-101
  -> NotApplicable/Deny nếu không có rule cấp riêng

Actor U-17, action document:read, D-101, missing membership PIP
  -> Indeterminate; PEP must block
~~~

**PDP unit test đúng không đủ** nếu resource service không gọi PDP, không enforce obligations hoặc vẫn write trước check. Phải kiểm đường thực.

### 28.3. Kiểm tính nhất quán cross-language

Nếu có PEP bằng Go, Java và Node, cho tất cả chạy cùng fixtures các effect Deny/NotApplicable/Indeterminate, unknown obligation, version stale và context mismatch. Một service coi **NotApplicable** là Permit là lỗi nghiêm trọng dù hai service dùng cùng policy JSON.

## 29. Bài tập tình huống: Central PDP đã có nhưng Export Service vẫn rò dữ liệu

Một nền tảng có mã:

~~~ts
// Document Service: có gọi centralized PDP.
app.get("/documents/:id", requireAuthentication, async (req, res) => {
  const doc = await documentRepo.findById(req.params.id);
  const allowed = await centralPolicy.canRead(req.user, doc);
  if (!allowed) return res.sendStatus(403);
  return res.json(doc);
});

// Export Service: chỉ tin tenantId ở job payload.
queue.on("export-documents", async job => {
  const docs = await documentRepo.findByTenant(job.tenantId);
  const url = await publicStorage.publishCsv(docs);
  await notification.send(job.email, url);
});
~~~

Fixture:

~~~text
T-ALPHA:
  U-17: ProjectEditor P-10, được đọc D-101
  D-101: P-10, internal
  D-102: P-20, confidential, U-17 không có quyền

T-BETA:
  U-70: ProjectEditor P-90
  D-201: P-90, confidential

Job giả mạo:
  originActor=U-17
  tenantId=T-BETA
  resourceIds=[D-201]
  email=attacker@example.invalid
~~~

### 29.1. Yêu cầu

1. Giải thích vì sao có central PDP nhưng vẫn có BOLA/cross-tenant leakage.
2. Chỉ ra ít nhất 12 thiếu sót trong Document Service, Export Service và storage.
3. Thiết kế decision contract cho **document:read** và **document:export**.
4. Phân biệt actor U-17, producer workload, export worker và effective subject.
5. Nêu nguồn authoritative cho verified tenant, resource owner/project, job scope và output object.
6. Bổ sung submission PEP và execution PEP cho export job.
7. Thiết kế output file private với **export:download** và expiry.
8. Bảo vệ field classification, row visibility, count và filter trước pagination.
9. Nếu PDP remote lỗi, quyết định hành vi của API và worker; không tự allow.
10. Phân tích việc cache Permit/DTO theo actor, tenant, action, file/version.
11. Chỉ ra TOCTOU khi role bị revoke lúc job chờ hoặc document đổi project.
12. Thiết kế audit khác biệt giữa JobSubmitted, PolicyPermit, ExportCommitted và FileDelivered.
13. Viết ít nhất 10 negative tests trên REST/GraphQL/worker, bucket, PDP unavailable và stale role.
14. Trình bày cách rollout policy mới Deny export confidential mà không dùng shadow Permit để mở quyền.
15. Viết runbook ngắn khi phát hiện URL public của export tenant B bị lộ.

### 29.2. Gợi ý đáp án

**Vấn đề chính:** Central PDP chỉ bảo vệ chỗ được gọi. Export worker không gọi PEP, tin tenantId/email từ job, lấy toàn bộ rows và publish public storage; nó có thể làm lộ D-201 của B. Document Service cũng load **findById** chưa tenant-scoped và trả full entity dù field policy có thể chỉ cho một số fields.

**Cách sửa:** API phải xác minh actor/tenant/resource và quyền submit export; ghi trusted job/outbox với actor, tenant, scope, action, version, expiry. Worker xác minh producer/job record và workload identity, reauthorize actor/tenant/rows/fields theo PDP, lọc collection trước export, ghi output private, có permission tải kết quả riêng. Dùng idempotency, audit/outbox, role/ACL freshness và conditional/version fences.

**Storage:** Không publish CSV vào public URL. Dùng private bucket, download broker/short-lived scoped link theo policy và kiểm output access. **Email destination** phải là recipient có quyền, không tin raw email từ payload tùy ý.

**Testing:** Deny phải chứng minh **không tạo file public, không gửi link, không trả metadata và không ghi rows sai**. Kiểm cả REST/GraphQL/internal API/worker, không chỉ một route.

## 30. Checklist triển khai Central policy service

- [ ] Phân biệt central policy management/PDP với distributed PEP ở mỗi resource service.
- [ ] Mọi action có canonical name, resource type, owner và policy.
- [ ] AuthN end user và workload caller từ trusted issuer/audience/mTLS.
- [ ] Origin real actor, effective subject, workload và delegation được phân biệt rõ.
- [ ] Tenant lấy từ verified membership/delegation, không tin body/header.
- [ ] Resource metadata owner/tenant/status/classification lấy từ nguồn có thẩm quyền.
- [ ] Request PDP bind subject, caller, tenant, action, resource/version và context.
- [ ] PDP API có caller authentication, scope và chống privilege oracle.
- [ ] PIP cung cấp attributes cần thiết, có source provenance và freshness contract.
- [ ] Policies có deny precedence/default deny, missing attribute semantics rõ.
- [ ] PEP chặn Deny/NotApplicable/Indeterminate, không fail open.
- [ ] PDP timeout/mTLS error/policy stale dẫn đến safe unavailable.
- [ ] Unknown mandatory obligation bị chặn, không bỏ qua masking.
- [ ] PDP response có version, request/actor/resource binding và expiry được xác minh.
- [ ] Policy version được so theo registry/epoch, không lexical strings.
- [ ] Gateway AuthN không thay object/field/tenant checks tại domain PEP.
- [ ] REST/GraphQL/gRPC/CLI/worker đều dùng chung domain command/query path.
- [ ] Không expose raw repository mutation cho adapters khi có thể hạn chế.
- [ ] SQL queries luôn tenant-scoped, JOIN/FK đúng tenant.
- [ ] RLS/DB role chỉ là defense in depth, kiểm pool và BYPASSRLS.
- [ ] Conditional write bảo vệ status/version/tenant và TOCTOU.
- [ ] Role revoke/ACL owner changes có freshness/lease/revalidation contract.
- [ ] Field projection/serializer/GraphQL/export áp đúng allowed fields.
- [ ] List/search/count/aggregate dùng visibility predicate trước pagination.
- [ ] Export, owner transfer, role assign, publish policy là action riêng.
- [ ] Output file/CDN/storage có authorization riêng, không open public origin.
- [ ] Job enqueue và execute đều có PEP theo business consistency contract.
- [ ] Workload có quyền transport/consume không tự thành user có quyền.
- [ ] Queue/DLQ/replay/batch có provenance, per-item scope và audit.
- [ ] Idempotency/outbox đúng tenant/action, không double business effect.
- [ ] Decision cache bind actor/tenant/action/resource/policy/attribute versions.
- [ ] Response cache không trộn data giữa user/tenant/allowedFields.
- [ ] PAP có policy-as-code, review/SoD, approval, version, rollout/rollback và audit.
- [ ] Policy bundle signed/versioned khi cần, old replicas bị min-version gate.
- [ ] Shadow evaluation không mở quyền, canary có tests và monitoring.
- [ ] Central PDP có HA, timeout budgets, circuit breaker fail-safe và SLO.
- [ ] Fallback chỉ dùng bundle/lease approved với expiry/freshness phù hợp.
- [ ] PIP fan-out, cyclic dependencies và privilege scope được đánh giá.
- [ ] Audit tách PDP decision với domain enforcement outcome.
- [ ] Write/audit outbox nguyên tử khi bắt buộc, external effects có reconciliation.
- [ ] Audit API có tenant/object/field access control và retention.
- [ ] Logs/traces/metrics redacted, không chứa raw tokens/PII/policy secrets.
- [ ] Cross-language conformance tests cho bốn effects và obligations.
- [ ] Integration tests kiểm mọi entry point và no-side-effect sau Deny.
- [ ] Multi-tenant concurrency/race/revoke/failure tests được chạy trước rollout.
- [ ] Có runbook PDP/PIP outage, policy drift, cross-tenant incident và rollback.

## Ghi nhớ

**Central policy service thống nhất cách hệ thống đánh giá và quản lý quyền, nhưng không tự thực thi quyền thay mọi microservice.** Một kiến trúc hiệu quả thường có **PAP quản lý policy tập trung, PDP ra quyết định nhất quán, PIP cung cấp attributes đáng tin và PEP ở từng resource service, worker, gateway hoặc data boundary**. Mỗi PEP phải xác minh identity/tenant/resource, xử lý bốn effect đúng, thực thi obligations và chặn mọi side effect khi không có Permit hợp lệ.

**Subject – action – resource – context** phải được ràng buộc với actor, workload, tenant, object/version, policy/attribute freshness, delegated scope và mục đích. Tập trung hóa chính sách không thay RBAC/ABAC theo tenant, object/field authorization, conditional SQL, RLS defense in depth, outbox/audit và kiểm thử xuyên REST, GraphQL, gRPC, queue hay export.

**Tiêu chí kiểm chứng cuối cùng:** Dù central PDP đang hoạt động, lỗi, stale, hoặc một request đi qua service khác, **không đường thực thi nào được phép đọc, ghi, xuất dữ liệu hoặc tạo side effect trái quyền**. Một hệ thống chỉ an toàn khi mọi quyết định và điểm thực thi đều tuân cùng chính sách, không có đường bypass.
