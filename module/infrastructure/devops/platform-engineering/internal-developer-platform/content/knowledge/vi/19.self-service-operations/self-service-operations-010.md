# Ngăn thao tác tự phục vụ trở thành đường bỏ qua chính sách bắt buộc

## Mục tiêu và bối cảnh

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) là một **sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Service catalog, template, self-service API, policy engine và automation giúp developer hoàn thành công việc nhanh hơn, nhưng quyền tự phục vụ cũng tạo ra một ranh giới kiểm soát quan trọng: người dùng có thể thực hiện hành động nhanh đến đâu, trong phạm vi nào và dưới những điều kiện bắt buộc nào?

Một portal có thể hiển thị nút “Deploy”, “Create database”, “Grant access” hoặc “Expose endpoint”. Nếu backend chỉ tin các trường do trình duyệt gửi lên, người dùng có thể gọi API trực tiếp, thay target, sửa parameters, bỏ qua approval hoặc dùng một identity có quyền rộng hơn policy dự định. Một template an toàn cũng không đủ nếu người dùng có thể sửa manifest sau khi tạo; một approval hợp lệ cũng không đủ nếu người dùng thay resource sau lúc được duyệt.

Chủ đề **“Ngăn thao tác tự phục vụ trở thành đường bỏ qua chính sách bắt buộc”** thuộc chương **Vận hành tự phục vụ**. Bài học trình bày cách đưa policy vào toàn bộ vòng đời thao tác: từ xác thực actor, resolve target, đánh giá context, phê duyệt, thực thi, xác minh kết quả đến audit và xử lý exception.

Sau bài học, bạn có thể:

1. Nhận diện các đường bypass qua UI, API, automation, identity, template, provider và approval workflow.
2. Phân biệt authentication, authorization, policy decision, approval và enforcement.
3. Thiết kế policy enforcement point (PEP) và policy decision point (PDP) ở các lớp phù hợp.
4. Xác định actor, effective principal, target, action, context và policy version từ nguồn đáng tin cậy.
5. Xây dựng policy-as-code có version, test, review, rollout và rollback.
6. Áp dụng separation of duties, approval quorum, JIT access và exception có scope/TTL.
7. Chống time-of-check/time-of-use, parameter tampering, confused deputy và privilege escalation.
8. Thiết kế fail-closed/fail-safe theo mức độ rủi ro, không làm policy engine outage biến thành bypass.
9. Ghi audit evidence cho allow/deny/approval/exception/provider execution.
10. Đo tỷ lệ bypass, policy drift, exception overdue, false denial và trải nghiệm developer.

**Tình huống xuyên suốt:** developer dùng IDP để tạo một public endpoint cho service mới, cấp database production và xin quyền đọc dữ liệu nhạy cảm. Policy yêu cầu owner approval, data classification, network exposure review, secret handling và giới hạn chi phí. Developer thử gọi API trực tiếp thay vì portal, gửi target khác sau approval và dùng một CI service principal có quyền rộng. Hệ thống phải ngăn cả ba đường đi mà vẫn cung cấp một quy trình hợp lệ, dễ hiểu và có thể kiểm toán.

Tên service, API, role, policy và giá trị trong bài là **ví dụ thiết kế**, cần điều chỉnh theo IAM, cloud provider, runtime và yêu cầu nội bộ thực tế.

## 1. Self-service không có nghĩa là policy-optional

### 1.1. Phân biệt tự phục vụ và tự quyết mọi thứ

Self-service cho phép developer tự thực hiện các thao tác đã được nền tảng chuẩn hóa và giới hạn. Platform team vẫn định nghĩa:
- Ai được phép thực hiện hành động nào.
- Target/resource nào thuộc scope của actor.
- Environment nào được phép.
- Điều kiện kỹ thuật, bảo mật, dữ liệu và chi phí.
- Khi nào cần approval hoặc review độc lập.
- Bằng chứng nào phải được ghi.
- Điều gì xảy ra khi policy service hoặc provider gặp lỗi.

Một thao tác có thể không cần con người phê duyệt nhưng vẫn phải qua policy evaluation. Ngược lại, có approval cũng không làm một thao tác vi phạm policy trở nên hợp lệ nếu policy không cho phép exception.

### 1.2. Phân loại control

| Loại control | Mục tiêu | Ví dụ |
|---|---|---|
| **Mandatory guardrail** | Ngăn hành động bị cấm hoặc rủi ro không thể chấp nhận | Không public database chứa dữ liệu nhạy cảm |
| **Preventive policy** | Chặn trước khi thực thi | Không deploy image unsigned |
| **Approval control** | Yêu cầu quyết định từ vai trò có thẩm quyền | Data owner duyệt export |
| **Detective control** | Phát hiện sai lệch sau hoặc trong lúc thực thi | Alert khi security group mở rộng bất thường |
| **Compensating control** | Giảm rủi ro khi không thể áp control chính | JIT access có TTL và session recording |
| **Advisory guidance** | Hướng dẫn lựa chọn an toàn | Gợi ý cấu hình autoscaling |

Không biến advisory guidance thành mandatory policy bằng cách chỉ tô đỏ một cảnh báo UI. Cũng không biến mandatory control thành cảnh báo có thể bỏ qua chỉ vì người dùng muốn deploy nhanh.

### 1.3. Policy phải có authority và scope rõ

Mỗi policy cần:
- Owner và nguồn có thẩm quyền.
- Hành động/resource/environment áp dụng.
- Subject/principal và nhóm được áp dụng.
- Mức bắt buộc: deny, require approval, constrain hoặc advise.
- Policy version và effective time.
- Exception authority và expiry rule.
- Enforcement points và nguồn audit evidence.
- Cách xử lý khi policy không thể đánh giá.

Nếu không biết ai sở hữu policy hoặc policy áp dụng cho resource nào, không thể vận hành nó một cách nhất quán.

### 1.4. Ví dụ: public endpoint

Một team được phép expose HTTP service qua gateway đã quản lý. Nhưng public endpoint cần:
- Service owner xác nhận business purpose.
- TLS và certificate policy.
- Authentication/rate limit/WAF baseline.
- Data classification và threat review nếu endpoint trả dữ liệu nhạy cảm.
- Network exposure approval nếu vượt baseline.
- DNS ownership và observability.
- Cost/quota checks.

Self-service có thể tự động tạo endpoint khi các điều kiện chuẩn đã thỏa mãn. Những trường hợp vượt baseline cần approval hoặc exception theo policy. Không cho phép người dùng thêm một flag kiểu skipSecurityReview để đi vòng qua review.

## 2. Threat model: những đường bypass phổ biến

### 2.1. Bypass ở giao diện

- Ẩn nút hoặc disable control bằng JavaScript nhưng API vẫn cho phép request.
- Sửa request payload trong browser devtools.
- Gọi endpoint nội bộ bằng curl hoặc script.
- Gửi trường owner, environment hoặc approval status do client tự khai.
- Thay đổi target ID sau khi portal đã hiển thị preview.
- Gửi lại request cũ hoặc replay một approval token.

**Nguyên tắc:** UI là trải nghiệm người dùng; backend là nơi quyết định authorization và policy.

### 2.2. Bypass qua API và automation

- Gọi endpoint khác không đi qua cùng middleware.
- Sử dụng legacy API thiếu policy check.
- Gọi provider trực tiếp bằng cloud credential có quyền rộng.
- Dùng CI runner/service account làm confused deputy.
- Gửi parameters ngoài schema hoặc thêm field không được phép.
- Retry request sau timeout tạo duplicate side effects.
- Dùng API version cũ còn bỏ sót policy mới.

Mọi đường thực thi cùng một capability cần chia sẻ contract và policy semantics. Không để portal endpoint được bảo vệ trong khi automation endpoint gọi cùng provider lại không có enforcement tương đương.

### 2.3. Bypass qua identity và delegation

- Human identity được ánh xạ sang service principal quá rộng.
- Service principal không giữ được initiating actor attribution.
- Người dùng có thể impersonate một privileged identity.
- Nested group hoặc inherited role cấp quyền ngoài dự kiến.
- Workload token có audience/scope quá rộng.
- Shared account không có owner hoặc không kiểm soát được membership.
- Approval của người dùng được tái sử dụng bởi executor khác.

Phải phân biệt **người yêu cầu**, **người phê duyệt**, **principal thực thi** và **resource owner**.

### 2.4. Bypass qua template, pipeline và runtime

- Template tạo resource an toàn ban đầu nhưng người dùng sửa manifest sau đó.
- CI pipeline có thể skip security scan bằng input parameter.
- GitOps path khác áp manifest mà không qua policy.
- Admission policy chỉ kiểm tra create nhưng bỏ sót update/patch.
- Resource được tạo qua console/provider API ngoài IDP.
- Operator hoặc controller tạo child resource không được kiểm tra.
- Drift xuất hiện sau khi policy đã evaluate.

Policy phải được áp ở nơi resource được tạo/thay đổi và theo dõi drift sau đó. Template chỉ là một lớp guardrail, không phải enforcement duy nhất.

### 2.5. Bypass qua approval và exception

- Requester tự approve request của mình.
- Approver không có mandate cho data/security scope.
- Approval chỉ gắn service name, không gắn target/parameters.
- Approval hết hạn nhưng token vẫn dùng được.
- Request đổi parameters sau approval.
- Exception không có expiry hoặc owner.
- Break-glass trở thành đường deploy thường ngày.
- Một approval được dùng cho nhiều lần thực thi.

Approval phải bind vào **request digest, target, action, parameters, policy version và thời hạn**. Khi nội dung thay đổi, approval cũ không còn hiệu lực.

## 3. Kiến trúc policy enforcement: PDP và PEP

### 3.1. Các thành phần

- **Policy Administration Point (PAP):** nơi quản lý policy, ownership, review và version.
- **Policy Decision Point (PDP):** đánh giá policy và trả decision cùng lý do/obligations.
- **Policy Enforcement Point (PEP):** chặn hoặc cho phép request tại điểm thực thi.
- **Policy Information Point (PIP):** cung cấp attributes/context đáng tin cậy như team membership, resource classification, environment và risk signals.
- **Workflow orchestrator:** quản lý approval, asynchronous operations, retries và state.
- **Provider adapter:** thực hiện action qua cloud/runtime/IAM API.
- **Audit pipeline:** lưu policy decision và execution evidence.

PDP quyết định theo input; PEP thực thi quyết định đó. Nếu chỉ có PDP mà không có PEP ở đường side effect, policy chỉ là lời khuyên.

### 3.2. Luồng request

~~~mermaid
flowchart TD
    User["Developer / automation"] --> API["IDP API gateway"]
    API --> Auth["Authenticate actor"]
    Auth --> Resolve["Resolve target and effective principal"]
    Resolve --> PIP["Trusted context / attributes"]
    PIP --> PDP["Policy Decision Point"]
    PDP --> Decision{"Decision"}
    Decision -- "Deny" --> AuditD["Audit deny and reason"]
    Decision -- "Permit" --> PEP["Enforcement Point"]
    Decision -- "Approval required" --> WF["Approval workflow"]
    WF --> Recheck["Re-evaluate policy and request digest"]
    Recheck --> PEP
    PEP --> Adapter["Provider adapter"]
    Adapter --> Verify["Verify actual provider state"]
    Verify --> AuditA["Audit outcome and evidence"]
~~~

Approval workflow không nên trở thành đường vòng quanh PDP. Sau approval, hệ thống phải đánh giá lại policy vì identity, resource, risk context hoặc policy version có thể đã thay đổi.

### 3.3. Enforcement ở nhiều lớp

| Lớp | Enforcement | Ví dụ |
|---|---|---|
| API gateway | Authentication, coarse rate limit, route protection | Chặn anonymous request |
| IDP backend | Actor/target/action authorization | Chỉ owner team tạo resource trong project |
| Workflow | Approval, quorum, separation of duties | Data owner approval |
| CI/CD | Artifact, branch, deployment policy | Chặn unsigned image |
| Admission/runtime | Resource constraints và workload policy | Deny privileged container |
| Cloud/IAM | Provider-side least privilege | Role không được tạo public bucket |
| Data plane | Runtime access controls | Database grants/row-level security |
| Detection | Drift/continuous compliance | Alert khi public exposure xuất hiện |

Không lớp nào thay thế hoàn toàn lớp khác. API authorization không thể thay admission control; admission control không thể quyết định business owner có approve data export hay không.

### 3.4. Policy enforcement phải đi cùng capability contract

Mỗi self-service action cần khai báo:
- Action ID và version.
- Target kinds và supported environments.
- Parameters/schema và allowed ranges.
- Required permissions/attributes.
- Mandatory policies và approvals.
- Provider operation.
- Verification method.
- Idempotency/retry semantics.
- Audit events.
- Failure/compensation behavior.

Nếu một action mới được thêm vào mà không có policy mapping, default phải là **not enabled** cho production scope.

## 4. Xác thực actor, target và context đáng tin cậy

### 4.1. Không tin attributes do client tự khai

Client có thể gửi service ID, owner team, environment, data classification hoặc approval status. Những giá trị này chỉ là yêu cầu/selector; backend phải resolve authoritative values từ catalog, IAM, resource inventory hoặc provider.

Ví dụ:
- Actor subject lấy từ identity token đã xác minh.
- Team membership lấy từ identity provider.
- Service owner lấy từ catalog có history/version.
- Resource UID lấy từ provider resolver.
- Environment lấy từ resource metadata/target mapping.
- Data classification lấy từ data catalog/policy source.
- Approver authority lấy từ IAM role và approval policy.
- Risk context lấy từ trusted signals.

Không cho client tự gửi isAdmin=true hoặc approved=true để ảnh hưởng decision.

### 4.2. Bind decision với target identity

Tên resource có thể tái sử dụng hoặc resolve sang resource khác. Approval và policy decision cần bind:
- Immutable resource ID/UID.
- Provider/account/project/cluster.
- Environment/region/tenant.
- Action và normalized parameters.
- Resource version hoặc revision nếu cần.
- Request digest.
- Policy version.
- Decision expiry.

Nếu target thay đổi giữa preview và execution, phải resolve và evaluate lại.

### 4.3. Context có thể thay đổi theo thời gian

Một request có thể được approve lúc actor thuộc team, nhưng membership bị thu hồi trước lúc thực thi. Hoặc resource chuyển sang production, data classification tăng, incident risk thay đổi. Do đó:
- Re-evaluate ở thời điểm execution.
- Đặt expiry cho decision/approval.
- Kiểm tra actor còn active và authorized.
- Kiểm tra resource owner/labels/criticality còn đúng.
- Kiểm tra quota/risk state mới nhất.
- Hủy hoặc yêu cầu approval mới khi policy-relevant attributes thay đổi.

### 4.4. Chống time-of-check/time-of-use

TOCTOU xảy ra khi policy evaluate một state, nhưng action thực thi trên state khác. Giảm rủi ro bằng:
- Resolve immutable target và resource version.
- Tạo operation record gắn request digest.
- Kiểm tra preconditions ngay trước side effect.
- Dùng conditional update/ETag/resourceVersion nếu provider hỗ trợ.
- Revalidate approval và policy trước mỗi bước nhạy cảm.
- Nếu target/version mismatch, dừng và yêu cầu đánh giá lại.
- Verify provider state sau action.

Không dựa vào một lần check ở UI trước khi người dùng bấm Confirm.

## 5. Quyết định policy: allow, deny, constrain và approval

### 5.1. Decision không chỉ là boolean

Một PDP có thể trả:
- **PERMIT:** được thực hiện trong scope cụ thể.
- **DENY:** hành động bị cấm hoặc actor không đủ quyền.
- **REQUIRE_APPROVAL:** cần một hoặc nhiều approvers.
- **CONSTRAIN:** chỉ cho phép trong parameter/range nhất định.
- **NOT_APPLICABLE:** policy không áp dụng; phải kết hợp với các policy khác.
- **INDETERMINATE:** không thể đánh giá do thiếu dữ liệu/lỗi dependency.

Không diễn giải INDETERMINATE thành PERMIT. Policy combination algorithm phải được công bố, ví dụ deny-overrides cho mandatory controls.

### 5.2. Mandatory policy và approval

Ví dụ action tạo database production:
- Actor phải thuộc service team có quyền tạo database.
- Service phải có owner và lifecycle ACTIVE.
- Data classification phải được xác định.
- Encryption at rest/in transit phải bật.
- Network exposure phải ở private baseline.
- Backup/retention phải đáp ứng data policy.
- Cost estimate phải nằm trong quota hoặc được cost owner approve.
- Database admin access phải qua JIT.
- Production create cần approval theo criticality.

Nếu một mandatory policy trả DENY, approval thường không thể biến nó thành PERMIT. Exception chỉ có hiệu lực khi policy định nghĩa rõ ai được cấp exception, phạm vi và điều kiện.

### 5.3. Constrain tốt hơn cho phép tự do

Thay vì cho developer nhập bất kỳ giá trị nào rồi mới deny, backend có thể giới hạn:
- Instance size trong catalog tier.
- Storage maximum theo quota.
- Public exposure chỉ qua gateway đã quản lý.
- Region theo data residency.
- Replicas trong capacity envelope.
- TTL của access grant.
- Image registry/digest đã được trust.
- Retention theo classification.

Constrain giảm lỗi cấu hình và làm self-service dễ hiểu hơn. Nhưng constraint phải enforce server-side và provider-side khi có thể.

### 5.4. Policy composition

Một action có thể phải qua nhiều policy:
- Identity and access.
- Service ownership.
- Environment/criticality.
- Security baseline.
- Data classification/residency.
- Network exposure.
- Cost/quota.
- Change/approval.
- Runtime/provider constraints.

Mỗi policy nên trả decision, reason code, policy ID/version và obligations. Khi nhiều policy kết hợp, **deny mandatory policy phải thắng permit của policy khác** nếu rulebook quy định deny-overrides. Không dùng thứ tự evaluation không rõ để một policy allow vô tình che policy deny.

### 5.5. Decision có obligations

Permit có thể đi kèm obligations:
- Ghi audit event.
- Gắn cost center.
- Bật encryption/logging.
- Dùng approved network profile.
- Đặt resource TTL.
- Tạo backup policy.
- Gắn owner tag.
- Yêu cầu post-deploy verification.
- Giới hạn operation window.

PEP phải thực hiện obligations hoặc từ chối action nếu không thể đảm bảo. Không bỏ qua obligations chỉ vì PDP đã trả PERMIT.

## 6. Policy-as-code và lifecycle của policy

### 6.1. Policy phải được quản lý như code quan trọng

Một policy package cần:
- Stable policy ID và schema version.
- Owner/reviewer.
- Purpose và risk addressed.
- Subject/action/resource/context scope.
- Decision logic và combination semantics.
- Test fixtures và expected decisions.
- Effective date và compatibility.
- Exception contract.
- Rollout/rollback plan.
- Audit and observability fields.

Policy không có owner hoặc test sẽ nhanh chóng trở thành một tập rule không ai dám sửa.

### 6.2. Policy lifecycle

~~~mermaid
flowchart TD
    Draft["Draft policy change"] --> Review["Owner and security review"]
    Review --> Tests["Unit, integration and regression tests"]
    Tests --> Simulate["Evaluate against sample requests"]
    Simulate --> Canary["Canary / shadow evaluation"]
    Canary --> Publish["Publish immutable version"]
    Publish --> Enforce["Enforce at PEPs"]
    Enforce --> Monitor["Monitor decisions and drift"]
    Monitor --> ReviewNext["Periodic review"]
    Monitor --> Rollback["Rollback to approved version"]
~~~

Thay đổi policy có thể làm nhiều workflow bị deny hoặc mở rộng quyền ngoài ý muốn. Vì vậy cần test positive, negative, boundary và regression trước khi publish.

### 6.3. Version pinning và policy freshness

Mỗi decision phải ghi policy version. Workflow dài có thể bắt đầu với version cũ nhưng đến lúc execute policy đã đổi. Chọn semantics rõ:
- Re-evaluate theo latest effective policy trước side effect.
- Hoặc pin version trong một cửa sổ ngắn nếu policy contract cho phép.
- Security revocation/deny mới phải có khả năng override decision cũ.
- Approval phải invalidated khi relevant policy version thay đổi.
- Decision cache phải có TTL và invalidation strategy.

Không pin policy version lâu đến mức approval cũ tiếp tục bypass một control mới bắt buộc.

### 6.4. Shadow mode và canary

Shadow evaluation hữu ích để thấy policy mới sẽ allow/deny request hiện tại mà chưa enforce. Tuy nhiên:
- Không dùng shadow mode cho control đã bắt buộc nếu nó để request nguy hiểm đi qua.
- Chỉ shadow các policy mới hoặc thay đổi chưa có effective date.
- So sánh decision và reason codes.
- Đánh giá false positive/negative.
- Canary theo cohort/resource scope.
- Có rollback nhanh và audit version.

### 6.5. Schema evolution

Khi thêm attribute hoặc đổi policy schema:
- Unknown critical attributes không được mặc định an toàn.
- Version producer/consumer.
- Kiểm tra null/missing/empty semantics.
- Giữ compatibility cho event/audit.
- Không cho client tự chọn policy version.
- Có migration window và test cho old API clients.

## 7. Approval, separation of duties và quorum

### 7.1. Approval là một quyết định có scope

Approval record cần:
- Requester/initiating actor.
- Approver và authority source.
- Action, target UID và normalized parameters.
- Purpose/incident/change reference.
- Request digest.
- Policy version và obligations.
- ApprovedAt, expiresAt.
- One-time/use count semantics.
- Approval result/reason.
- Execution identity và provider operation reference.

### 7.2. Separation of duties

Không để cùng một principal:
- Tạo request và tự approve high-risk request.
- Sửa policy và tự approve/publish policy.
- Tạo exception và tự xác nhận exception.
- Thay resource target sau approval.
- Tự cấp IAM role cho chính mình.
- Tắt audit control rồi thực hiện privileged action.

SoD cần được áp cả ở UI, API và workflow backend. Một nút “approve” bị ẩn với requester không đủ nếu backend vẫn chấp nhận cùng actor.

### 7.3. Approval theo risk và domain

| Action | Approver có thể cần |
|---|---|
| Tạo service dev trong quota | Policy auto-approval |
| Deploy staging | CI policy, không cần manual approval |
| Deploy production critical | Service/release approver |
| Expose public endpoint | Security/network owner |
| Đọc dữ liệu nhạy cảm | Data owner |
| Tạo cost vượt quota | Budget/cost owner |
| Grant privileged access | Resource owner/IAM approver độc lập |
| Xóa data hoặc resource không thể đảo | Data/business owner và destructive-action approver |

Một approver phải có authority đúng domain. Manager của requester không mặc nhiên là data owner hoặc security approver.

### 7.4. Quorum và approval freshness

Một số action cần nhiều approvers hoặc approval từ các domain độc lập. Cần xác định:
- Số lượng và loại approver.
- Có được cùng một người giữ nhiều vai không.
- Approval có thể delegation không.
- Approval expiry và revalidation.
- Điều kiện invalidate khi request/policy/target đổi.
- Cách xử lý approver rời team hoặc role bị revoke.
- Audit việc approval được tạo, sửa, thu hồi và sử dụng.

## 8. Exception và break-glass không trở thành lối tắt thường trực

### 8.1. Exception phải hẹp hơn policy thường

Exception record nên có:
- Exception ID và policy ID/version.
- Actor, approver và business justification.
- Target/resource UID và environment.
- Capability/action và parameter constraints.
- Start/end time và maximum TTL.
- Compensating controls.
- Monitoring/evidence requirements.
- Review owner và expiry action.
- Revocation/closure evidence.

Không có exception chung cho toàn team hoặc toàn cluster nếu nhu cầu chỉ liên quan một resource.

### 8.2. Break-glass chỉ cho tình huống khẩn cấp được định nghĩa

Break-glass cần:
- Trigger/severity rõ.
- Identity cá nhân có MFA hoặc assurance phù hợp.
- Scope và TTL tối thiểu.
- Independent notification/approval theo emergency policy.
- Strong audit/session evidence.
- Automatic expiry/revoke.
- Post-use review và remediation.
- Alert nếu break-glass được dùng thường xuyên.

Không dùng break-glass để xử lý các bước deploy bình thường hoặc vì portal UX khó dùng.

### 8.3. Fail-safe khi exception hết hạn

Expiry không nên âm thầm kéo dài. Hệ thống cần:
- Ngăn session/action mới dựa trên exception hết hạn.
- Thu hồi grant/credential/session liên quan.
- Reconcile provider state.
- Alert owner nếu revoke chưa xác minh.
- Ghi exception.expired và revocation result.
- Yêu cầu request/approval mới nếu cần tiếp tục.

Với một operation có side effect đang chạy, policy cần định nghĩa có được hoàn tất hay phải dừng/compensate; không tự ý kill một job có thể gây corruption.

### 8.4. Theo dõi exception như debt

Exception cần review định kỳ, owner và expiry. Dashboard nên hiển thị:
- Active exceptions theo policy/resource/team.
- Exception quá hạn.
- Exception được renew nhiều lần.
- Break-glass usage frequency.
- Compensating controls chưa hoạt động.
- Exceptions trùng lặp hoặc có scope quá rộng.

## 9. API contract và backend authorization

### 9.1. Mỗi action cần một contract thống nhất

Một self-service action nên định nghĩa:
- Action ID/version và mô tả business intent.
- Target type, immutable identity và supported environments.
- Parameter schema, default và allowed ranges.
- Required actor capabilities và ownership conditions.
- Mandatory policy set và approval requirements.
- Provider adapter và execution identity.
- Preconditions, postconditions và verification.
- Idempotency key, timeout và retry behavior.
- Audit events, evidence references và failure states.

Không xây một endpoint generic cho phép client gửi tùy ý provider API path, role name hoặc raw manifest nếu backend không thể kiểm soát semantics và blast radius.

### 9.2. Backend phải resolve quyền ở từng request

Một luồng xử lý an toàn:
1. Xác minh token/signature, issuer, audience, expiry và authentication assurance.
2. Lấy initiating actor từ identity claims đã xác thực.
3. Resolve target từ catalog/provider bằng immutable ID.
4. Resolve ownership, environment, classification và criticality từ nguồn tin cậy.
5. Xác định effective principal/provider adapter sẽ thực thi.
6. Kiểm tra actor có capability trên target.
7. Gọi PDP với normalized request và trusted context.
8. Kiểm tra approval/obligations nếu cần.
9. Tạo operation record gắn request digest.
10. Revalidate trước side effect và gọi adapter với scope tối thiểu.
11. Verify actual provider state và ghi evidence.

Không dùng client-provided team, owner, environment hoặc isPrivileged để thay cho bước resolve.

### 9.3. Chống mass assignment và parameter tampering

Backend cần:
- Allowlist field được phép nhận từ client.
- Reject unknown/privileged fields thay vì âm thầm bỏ qua.
- Validate types, bounds, enum và cross-field constraints.
- Normalize request trước khi hash/approve.
- Bind approval với normalized parameters.
- Không cho client set internal state như APPROVED, EXECUTED hoặc POLICY_BYPASSED.
- Không tin URL path ID nếu resource không thuộc caller scope.
- Không cho thay target trong operation đã được duyệt.

Nếu API nhận JSON, schema validation phải áp dụng ở backend. TypeScript type hoặc frontend form validation không bảo vệ server.

### 9.4. Chống confused deputy

Confused deputy xảy ra khi một service có quyền cao thực hiện request của caller mà không giới hạn đúng caller intent. Giảm rủi ro:
- Giữ initiating actor và effective principal riêng.
- Scope provider credential theo target/action.
- Không expose generic proxy tới cloud/IAM API.
- Resolve ownership trước khi chọn credential.
- Gắn operation với actor, target, approval và request digest.
- Không cho caller truyền arbitrary role ARN/project/cluster.
- Audit mọi lần impersonation/delegation.
- Recheck authorization trước mỗi side effect nhạy cảm.

Provider adapter phải hiểu capability, không chỉ chuyển tiếp request raw tới provider.

### 9.5. Idempotency và replay protection

- Dùng idempotency key theo actor, action và logical request.
- Lưu request digest và result của lần đầu.
- Duplicate request trả operation hiện có, không tạo side effect thứ hai.
- Approval token có one-time/use count và expiry.
- Nonce/timestamp hoặc signed request có thể giúp chống replay.
- Không dùng cùng idempotency key cho target/parameters khác.
- Audit cả replay/rejected duplicate khi cần.

Idempotency không được làm hai thao tác hợp lệ khác nhau bị gộp chỉ vì payload giống nhau.

## 10. Enforcement tại provider và defense in depth

### 10.1. IDP không phải ranh giới bảo vệ duy nhất

Nếu một user hoặc workload có thể gọi provider trực tiếp, policy phải tiếp tục được bảo vệ ở provider/IAM/runtime. Các lớp có thể gồm:
- Cloud IAM permission boundaries, organization policies và resource policies.
- Kubernetes RBAC, admission policies và namespace isolation.
- Database roles, network controls và row/schema permissions.
- Gateway/WAF/authentication và service mesh authorization.
- Secret manager policies và short-lived credentials.
- CI/CD protected environments, artifact signing và provenance.
- Runtime policy, network egress và workload security controls.

IDP có thể cung cấp UX và workflow nhưng provider-side controls hạn chế tác động nếu một API path bị bỏ sót.

### 10.2. Least privilege cho execution identity

Execution identity cần:
- Chỉ có actions cần thiết.
- Chỉ target/resource scope được phép.
- Credentials ngắn hạn nếu provider hỗ trợ.
- Audience và trust policy cụ thể.
- Không dùng admin role chung cho mọi self-service action.
- Tách identity cho provisioning, deployment, data access và cleanup.
- Có rotation, revoke và ownership.
- Có audit provider-native.

Một adapter tạo DNS record không nên dùng credential có thể xóa database hoặc thay IAM organization policy.

### 10.3. Policy enforcement ở Kubernetes

Ví dụ controls:
- Admission policy chặn privileged container, hostPath hoặc image không trusted.
- Namespace quota và limit range.
- Network policy yêu cầu egress/ingress theo baseline.
- Pod security standards.
- Required labels/owner metadata.
- Secret references từ approved secret manager.
- Service exposure qua gateway class đã duyệt.
- Runtime detection cho drift.

Kiểm tra cả create, update, patch và subresource phù hợp. Một policy chỉ áp ở create có thể bị lách qua update hoặc controller-generated child resources.

### 10.4. Cloud guardrails

Ví dụ:
- Organization policy chặn public storage/database.
- Allowed regions theo data residency.
- Mandatory encryption và key management.
- Deny unapproved machine images.
- Restrict IAM privilege escalation.
- Require tags/owner/cost center.
- Limit public IP và ingress source ranges.
- Quota/budget guardrails.
- Separate production accounts/projects.

Cloud policy nên enforce ở organization/project/resource layer phù hợp. IDP backend vẫn cần đánh giá business ownership và approval context mà cloud policy không hiểu.

### 10.5. Continuous compliance và drift

Policy không chỉ chạy lúc create. Theo dõi:
- Resource drift khỏi baseline.
- Owner/team membership thay đổi.
- Resource chuyển environment/classification.
- Expired exceptions và JIT grants.
- Public exposure mới.
- Unmanaged resource tạo ngoài IDP.
- Policy version không còn hiệu lực.
- Provider permission thay đổi ngoài workflow.

Khi phát hiện violation, phân loại auto-remediate, quarantine, alert hoặc human review theo risk. Không tự động xóa resource production khi remediation có thể gây outage hoặc mất dữ liệu.

## 11. Workflow orchestration và state machine

### 11.1. Một request có thể kéo dài qua nhiều bước

Các thao tác như tạo database, cấp quyền production hoặc expose endpoint có thể cần asynchronous provisioning, approval, provider operation và verification. Không nên giữ HTTP request mở trong toàn bộ workflow hoặc coi API trả 202 là action đã thành công.

Workflow cần:
- Durable state lưu qua restart.
- Operation ID và correlation ID.
- Idempotent step handlers.
- Policy re-evaluation tại các transition nhạy cảm.
- Approval expiry và invalidation.
- Retry/backoff có giới hạn.
- Compensation cho side effect có thể đảo.
- Manual gate cho destructive/high-risk actions.
- Owner/deadline cho pending states.
- Audit event cho mỗi transition.

### 11.2. State machine mẫu

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING: identity and target resolved
    VALIDATING --> DENIED: policy deny
    VALIDATING --> AWAITING_APPROVAL: approval required
    VALIDATING --> AUTHORIZED: policy permit
    AWAITING_APPROVAL --> AUTHORIZED: valid independent approval
    AWAITING_APPROVAL --> EXPIRED: approval deadline passed
    AWAITING_APPROVAL --> DENIED: rejected
    AUTHORIZED --> REVALIDATING: before execution
    REVALIDATING --> DENIED: context or policy changed
    REVALIDATING --> EXECUTING: checks still pass
    EXECUTING --> VERIFYING: provider action returned
    EXECUTING --> FAILED: execution failure
    VERIFYING --> COMPLETED: postconditions verified
    VERIFYING --> REMEDIATION_REQUIRED: unknown or partial state
    REMEDIATION_REQUIRED --> VERIFYING: reconcile and retry
    COMPLETED --> [*]
    DENIED --> [*]
    EXPIRED --> [*]
~~~

Không gộp AUTHORIZED, EXECUTING và COMPLETED. Quyền được phép thực hiện không chứng minh provider đã thực hiện thành công; provider response không chứng minh postconditions đã đạt.

### 11.3. Approval phải bị vô hiệu khi request thay đổi

Approval cần bind:
- Action ID/version.
- Target UID/provider scope.
- Normalized parameters/request digest.
- Initiating actor và intended executor.
- Policy version và decision obligations.
- Purpose/incident/change reference.
- Expiry và allowed execution count.

Nếu bất kỳ field quan trọng thay đổi, chuyển về VALIDATING/approval mới. Không giữ approval cũ sau khi resource, environment, data classification hoặc requested scope đổi.

### 11.4. Race condition và concurrent updates

Hai request có thể cùng kiểm tra quota hoặc cùng sửa resource. Dùng:
- Optimistic concurrency/resource version.
- Locks theo resource hoặc workflow khi cần.
- Atomic quota reservation.
- Compare-and-set/conditional provider operations.
- Recheck preconditions ngay trước side effect.
- Idempotency cho retries.
- Reconciliation cho provider timeout.

Ví dụ hai developer cùng xin tạo public endpoint; nếu quota/allowlist được check riêng nhưng không reserve, cả hai request có thể vượt limit khi chạy đồng thời.

### 11.5. Compensation không phải rollback tuyệt đối

Một operation đã tạo cloud resource có thể xóa được; một email đã gửi hoặc data đã export không thể thu hồi theo nghĩa đen. Workflow phải phân biệt:
- Reversible operation.
- Compensating operation.
- Irreversible side effect.
- Unknown provider outcome.
- Manual remediation.

Với action không thể đảo, yêu cầu preflight/approval/evidence mạnh hơn và không dựa vào lời hứa “có thể rollback”.

## 12. Audit, decision explainability và denial UX

### 12.1. Ghi cả decision và execution

Một policy decision record nên có:
- Decision ID, event ID, schema version.
- Actor và authentication assurance.
- Effective principal dự kiến.
- Action, target UID và normalized parameters digest.
- Policy IDs/versions và combination result.
- Trusted attributes/context references.
- PERMIT/DENY/REQUIRE_APPROVAL/CONSTRAIN/INDETERMINATE.
- Reason codes và obligations.
- Approval references/expiry.
- Decision timestamp và validity window.

Execution record bổ sung:
- Operation ID và provider adapter/version.
- Execution principal.
- Provider request/operation ID.
- Actual before/after state reference.
- Verification result.
- Retry/compensation events.
- Final state và residual risk.

### 12.2. Denial phải giải thích đủ để sửa request, không lộ policy bí mật

Thông báo tốt có thể nói:
- Hành động không được phép trong production vì service chưa có owner đã xác minh.
- Public endpoint cần security review do data classification.
- Quota đã hết; chọn tier thấp hơn hoặc gửi request cost approval.
- Approver không có authority cho data scope.
- Policy engine không thể xác minh classification; thử lại sau hoặc liên hệ owner.

Không nên trả raw policy source, secret attributes, internal network topology hoặc cách lách rule. Cần reason code ổn định để support và analytics.

### 12.3. Phân biệt deny, missing context và system error

| Kết quả | Ý nghĩa | UX/action |
|---|---|---|
| DENY | Policy xác định hành động bị cấm | Giải thích reason code và đường hợp lệ |
| REQUIRE_APPROVAL | Đủ điều kiện nếu có approval | Hiển thị approver domain và expiry |
| CONSTRAIN | Có thể thực hiện trong giới hạn | Đưa ra parameter/range hợp lệ |
| INDETERMINATE | Không thể đánh giá | Không thực thi; retry/escalate |
| AUTHENTICATION_FAILED | Actor chưa được xác minh | Sign-in/reauthenticate |
| AUTHORIZATION_FAILED | Actor không có capability | Request access theo workflow |
| PROVIDER_FAILURE | Policy permit nhưng provider action lỗi | Hiển thị operation state và recovery |
| VERIFICATION_FAILED | Provider outcome chưa đạt/không rõ | Không báo completed; mở remediation |

Không biến system error thành deny giả khiến developer không hiểu, cũng không biến nó thành permit để giữ UX.

### 12.4. Audit privacy và access control

Audit log có thể chứa team, service names, data classifications, IPs và incident details. Cần:
- Data minimization và field-level redaction.
- Access control cho audit search/export.
- Retention theo event class.
- Immutable/tamper-evident storage khi cần.
- Audit cả việc đọc/export/xóa evidence.
- Không lưu plaintext secrets hoặc raw customer payload không cần.
- Ghi provenance của policy bundle và source attributes.

### 12.5. Denial feedback là một phần của sản phẩm

Theo dõi top reason codes, false denials, thời gian xử lý approval và tỷ lệ retry thành công. Khi policy gây friction:
- Sửa policy nếu rule sai hoặc quá rộng.
- Cải thiện catalog metadata nếu context thiếu.
- Tạo golden path đáp ứng baseline.
- Cung cấp approval path đúng owner.
- Không thêm nút bypass chỉ để giảm số ticket.

## 13. Failure handling và fail-safe semantics

### 13.1. Policy engine không phản hồi

Nếu PDP timeout hoặc policy bundle không tải được:
- Privileged/destructive action: không thực thi khi chưa có decision hợp lệ.
- Production deployment: dùng policy cache/version đã được phê duyệt trong validity window nếu contract cho phép; nếu không, block.
- Read-only action ít rủi ro: có thể có degraded path được policy định nghĩa trước.
- Emergency containment: dùng break-glass path độc lập, hẹp và audit.
- Expiry/revocation: tiếp tục thu hồi quyền; không để policy outage giữ grant vô thời hạn.

Không dùng một fail-open/fail-closed boolean cho mọi action. Quyết định phụ thuộc risk, reversibility, provider capability và fallback evidence.

### 13.2. Không có trusted context

Nếu không xác minh được owner, environment, classification, team membership hoặc target:
- Đánh dấu INDETERMINATE.
- Không suy ra giá trị an toàn từ missing field.
- Không chấp nhận client-supplied fallback.
- Retry từ source authoritative hoặc yêu cầu owner sửa metadata.
- Ghi dependency failure và alert nếu nguồn quan trọng bị lỗi.

Missing data không tương đương “không có rủi ro”.

### 13.3. Provider timeout sau permit

PDP có thể trả PERMIT nhưng provider API timeout. Không biết side effect đã xảy ra hay chưa:
1. Giữ operation ở UNKNOWN/RECONCILIATION_REQUIRED.
2. Query provider bằng operation/resource reference.
3. Kiểm tra actual state trước retry.
4. Dùng idempotency key nếu provider hỗ trợ.
5. Ghi provider event và outcome.
6. Không phát hành credential hoặc báo COMPLETED trước verification.

### 13.4. Revocation và deny phải có đường thực thi độc lập

Khi actor rời team hoặc exception hết hạn, việc revoke không nên phụ thuộc vào UI hoặc PDP đang lỗi. Có thể cần:
- IAM/provider expiry.
- Lease/credential TTL.
- Reconciler kiểm tra grants.
- Broker/session termination.
- Durable queue/outbox cho revoke requests.
- Alert khi provider chưa xác nhận.

Deny policy mới phải được phân phối tới enforcement points trong SLA xác định. Có version/freshness telemetry để biết nơi nào vẫn dùng policy cũ.

### 13.5. Partial success

Một workflow có thể tạo resource nhưng thất bại khi gắn policy/monitoring. State cần thể hiện:
- RESOURCE_CREATED_GUARDRAIL_PENDING.
- POLICY_APPLIED_VERIFICATION_PENDING.
- APPROVAL_EXPIRED_BEFORE_EXECUTION.
- PROVIDER_OUTCOME_UNKNOWN.
- COMPENSATION_REQUIRED.
- AUDIT_DELIVERY_PENDING.

Nếu resource đã được tạo nhưng guardrail bắt buộc chưa gắn, workflow phải chặn exposure/usage hoặc áp remediation theo contract; không báo success toàn phần.

## 14. Case study A — Tạo public endpoint mà không bỏ qua security policy

### 14.1. Tình huống

Team-commerce muốn expose inventory-api qua public gateway. Developer chọn public=true trong portal. Service trả một số dữ liệu inventory, có metadata khách hàng ở một số response. Policy yêu cầu service owner, data classification, authentication, TLS, rate limiting, WAF và security review khi dữ liệu vượt mức public baseline.

### 14.2. Luồng hợp lệ

1. Backend xác minh actor thuộc team-commerce và có capability expose endpoint.
2. Resolve service UID, environment, owner và data classification từ catalog.
3. PDP kiểm tra endpoint contract, gateway class, TLS, authn, rate limit và data policy.
4. Nếu classification yêu cầu review, workflow tạo approval cho security/data owner phù hợp.
5. Approval bind vào service UID, hostname, route, auth mode, data scope và request digest.
6. Trước execution, backend resolve lại target, membership và policy version.
7. Provider adapter tạo route qua gateway đã quản lý.
8. Admission/provider policy tiếp tục enforce TLS/auth baseline.
9. Verification test kiểm tra certificate, authentication, rate limit và route target.
10. Audit ghi actor, approver, policy versions, gateway operation và verification.

### 14.3. Những đường bypass bị chặn

- Gọi API trực tiếp không bỏ qua backend PDP/PEP.
- Client gửi public=true không tự chứng minh endpoint được phép.
- Thay hostname/route sau approval làm request digest mismatch.
- CI principal không được dùng quyền gateway admin chung.
- Manifest tự tạo ngoài portal vẫn bị admission/cloud policy kiểm tra.
- Nếu policy context/classification unavailable, action chuyển INDETERMINATE.

### 14.4. Definition of Done

- Route tồn tại đúng service/hostname đã duyệt.
- Security obligations được enforce ở gateway/provider.
- Data scope và approval hợp lệ.
- Không có public path phụ hoặc bypass route.
- Audit evidence đủ và operation verified.
- Owner biết cách rotate cert, disable route và xử lý abuse.

## 15. Case study B — Cấp quyền đọc dữ liệu production

### 15.1. Tình huống

Developer cần truy vấn một tập dữ liệu production để điều tra sai lệch inventory. Họ chọn service, database, schema và mục đích trong IDP. Policy yêu cầu:
- Actor thuộc service team và đã xác thực mạnh.
- Data owner xác nhận purpose và data classification.
- Chỉ cấp read-only trên schema/table cần thiết.
- Không export dữ liệu ra thiết bị cá nhân.
- Grant có TTL, query/audit logging và revoke.
- Customer identifiers được mask nếu không cần cho investigation.

### 15.2. Luồng policy

1. Resolve actor, team, service owner, database UID, schema và classification.
2. Kiểm tra purpose/incident reference và data access capability.
3. PDP đánh giá data policy, environment, location, risk và requested columns.
4. Nếu cần, yêu cầu data owner approval độc lập.
5. Approval bind vào database/schema/table/column scope, actor, purpose và TTL.
6. Backend tạo JIT database role hoặc short-lived credential theo provider.
7. Resource-side database policy chỉ cho phép read-only scope được duyệt.
8. Session broker kiểm tra identity, query path và session expiry.
9. Audit ghi request, decision, approval, grant, session và query evidence theo privacy policy.
10. Khi hết TTL hoặc incident đóng, revoke role/credential và terminate session.
11. Verify database từ chối credential cũ và không còn active session.

### 15.3. Bypass cần chặn

- Developer xin quyền trên schema A nhưng gửi provider target schema B.
- Approval được dùng lại cho một user khác.
- Client sửa TTL từ 15 phút lên 8 giờ.
- Service principal có database admin dùng để chạy request thay user.
- Portal hide nút export nhưng API export vẫn hoạt động.
- Role được revoke trong IAM nhưng database session cũ còn sống.
- Data classification thiếu và backend tự coi dữ liệu là public.

### 15.4. Definition of Done

- Actor và purpose đã được xác minh.
- Data owner approval đúng authority và request digest.
- Role chỉ có quyền đọc đúng scope, không có write/DDL.
- TTL được enforce ở database/session broker.
- Export/masking controls được áp dụng.
- Credential và session cũ bị revoke/terminate có bằng chứng.
- Audit không lưu raw data không cần thiết.

## 16. Kiểm thử policy và enforcement

### 16.1. Test ở nhiều lớp

| Lớp | Positive test | Negative/failure test |
|---|---|---|
| Authentication | Valid issuer/audience/MFA | Expired token, wrong audience |
| Actor authorization | Owner/team capability hợp lệ | Spoof team or impersonate principal |
| Target resolution | Immutable UID đúng scope | Client thay target sau preview |
| Policy decision | Permit với trusted attributes | Missing classification thành allow |
| Policy composition | Mandatory deny overrides permit | Advisory allow che mandatory deny |
| Approval | Independent approver, digest match | Self-approval/replay/stale approval |
| Parameters | Schema and bounds enforced | Mass assignment/unknown fields |
| Provider identity | Least privilege adapter | Shared admin credential |
| Admission/runtime | Create and update guarded | Patch/subresource bypass |
| TOCTOU | Resource version revalidated | Target changes between check and use |
| Idempotency | Retry returns same operation | Duplicate side effect |
| Exception | Scoped, approved, expires | Wildcard/no TTL/renew forever |
| Break-glass | MFA, narrow scope, audit | Routine use without incident |
| Failure mode | INDETERMINATE blocks risky action | PDP timeout becomes permit |
| Revocation | Provider/session confirms revoke | Token/session survives expiry |
| Audit | Actor/policy/provider evidence linked | Missing event or secret in logs |
| Drift | Continuous compliance detects change | Out-of-band resource unnoticed |

### 16.2. Negative tests quan trọng

1. Gọi API trực tiếp không qua portal → backend vẫn chạy cùng authentication, authorization và PDP.
2. Client gửi ownerTeam=trusted-team nhưng actor không thuộc team đó → DENY.
3. Client gửi approved=true → field bị reject/ignored, approval phải lấy từ workflow backend.
4. Thay resource UID sau approval → digest mismatch và yêu cầu evaluation mới.
5. Thay hostname/route sau security approval → approval invalid.
6. Data classification thiếu hoặc stale → INDETERMINATE, không coi là public.
7. PDP timeout với database write action → không thực thi.
8. PDP timeout với read-only low-risk action → chỉ degraded path nếu policy đã định nghĩa.
9. Policy version mới deny nhưng decision cache cũ permit → enforcement freshness test phải phát hiện.
10. Approver mất role trước execution → revalidate và invalidate approval.
11. Requester tự approve → SoD policy deny.
12. CI service principal cố gọi IAM admin API → provider-side least privilege deny.
13. Kubernetes admission kiểm tra create nhưng bỏ patch/update → regression test phải phát hiện.
14. User thêm field không có trong schema → reject mass assignment.
15. Provider timeout sau create → reconcile actual state trước retry.
16. Idempotent retry không tạo resource thứ hai.
17. Exception hết hạn trong khi session mở → session/grant expiry policy được thực thi.
18. Break-glass không có incident reference → deny hoặc chuyển emergency approval.
19. Audit store outage khi cấp privileged access → policy-defined fail-safe, không silent permit.
20. Out-of-band resource creation → inventory/drift detector phát hiện.
21. Provider adapter có credential rộng hơn capability → security test fail.
22. Mandatory policy deny bị advisory policy allow che → deny-overrides regression test fail.
23. Policy bundle không đúng signature/version → không load như policy hợp lệ.
24. Resource chuyển từ staging sang production sau approval → re-evaluate environment policy.
25. Request cùng approval token được replay nhiều lần → one-time/use-count enforcement chặn.

### 16.3. Property-based và fuzz testing

Fuzz input:
- Null/missing/duplicate JSON fields.
- Unicode/normalization trong resource identifiers.
- Numeric overflow/negative TTL.
- Nested arrays/objects và unknown properties.
- Alternate casing/enum values.
- URL/path traversal trong resource references.
- Conflicting environment/region fields.
- Duplicate headers/idempotency keys.
- Oversized request và malformed token claims.

Property mong đợi:
- Không có input nào tự nâng privilege.
- Không có missing critical attribute nào tự chuyển thành allow.
- Mọi PERMIT có target/action scope rõ.
- Mọi approval chỉ áp dụng cho request digest đã duyệt.
- Mọi privileged side effect có operation/audit record.
- Policy denial không bị provider adapter bypass.

### 16.4. End-to-end rehearsal

~~~text
1. Tạo service và đăng ký owner trong sandbox catalog.
2. Gửi request tạo public endpoint qua portal.
3. Gọi cùng API trực tiếp để xác minh backend enforcement.
4. Thử sửa target/parameters sau approval.
5. Thử dùng CI principal có scope rộng hơn action.
6. Mô phỏng PDP timeout và policy bundle version change.
7. Thực thi action hợp lệ qua provider adapter.
8. Verify provider-side TLS/auth/network policy.
9. Kiểm tra decision, approval, execution và provider audit.
10. Mô phỏng exception expiry, revoke và active session.
11. Tạo out-of-band resource và xác minh drift detection.
12. Reconcile state và kiểm tra không còn privilege ngoài scope.
~~~

Chạy trên sandbox với synthetic identities/resources. Không thử bypass trên production hoặc dữ liệu thật nếu chưa có test authorization và change window.

## 17. Đo lường hiệu quả policy guardrails

### 17.1. KPI bảo mật và enforcement

| Metric | Ý nghĩa |
|---|---|
| **Policy enforcement coverage** | Tỷ lệ self-service actions đi qua PEP bắt buộc |
| **Provider-side guardrail coverage** | Tỷ lệ privileged actions có provider/runtime enforcement |
| **Unauthorized request block rate** | Tỷ lệ request trái quyền bị chặn |
| **Policy bypass findings** | Bypass paths phát hiện từ test/audit/incident |
| **Policy decision latency** | Thời gian PDP trả decision |
| **Policy freshness lag** | Độ trễ phân phối version mới tới PEP |
| **Approval integrity failures** | Approval không còn khớp target/digest/context |
| **Exception overdue rate** | Exception quá hạn chưa revoke/close |
| **Privilege residual rate** | Quyền còn sau expiry/revocation deadline |
| **Drift detection latency** | Thời gian phát hiện resource lệch policy |
| **Audit completeness** | Tỷ lệ privileged operations có đủ decision/execution evidence |
| **False denial rate** | Request hợp lệ bị deny do metadata/rule sai |

### 17.2. Công thức gợi ý

~~~text
policy_enforcement_coverage =
  enabled_actions_with_required_pep
  / all_enabled_self_service_actions

provider_guardrail_coverage =
  privileged_actions_with_provider_side_enforcement
  / all_privileged_actions

approval_integrity_failure_rate =
  executions_with_stale_or_mismatched_approval
  / executions_requiring_approval

exception_overdue_rate =
  active_exceptions_past_expiry
  / all_active_exceptions

policy_freshness_lag =
  time_latest_required_policy_version_is_active_at_all_peps
  - time_policy_version_becomes_effective
~~~

Định nghĩa rõ denominator, time window và action inventory. Không đo enforcement coverage bằng số lượng policy files; một policy chưa gắn vào PEP không bảo vệ được action.

### 17.3. Cân bằng security và developer experience

Theo dõi:
- Time-to-complete cho happy path.
- Approval wait time theo domain.
- Denial reasons và retry success.
- Số lần developer phải nhờ platform team.
- Tỷ lệ action tự phục vụ hoàn tất.
- Policy false positives.
- Số exception lặp lại cùng lý do.
- Thời gian cập nhật catalog metadata gây INDETERMINATE.

Nếu denial tăng, tìm nguyên nhân: policy đúng nhưng UX thiếu hướng dẫn, metadata sai, source chậm hay rule quá rộng. Không giảm denial bằng cách cho phép skip mandatory controls.

### 17.4. Ví dụ scorecard giả định

Trong 1.000 self-service operations:
- 970 request được policy evaluate tại backend.
- 30 action legacy chưa đi qua PEP đầy đủ.
- 120 request bị deny do thiếu owner/classification.
- 80 request cần approval; 72 hoàn tất trong SLA.
- 4 approval bị invalidated do target/policy version đổi.
- 6 exception quá hạn cần revoke.
- 2 out-of-band resources được phát hiện trong drift scan.

Không kết luận “97% an toàn” chỉ từ backend evaluation coverage. Ba mươi action legacy là gap cần xử lý; sáu exception quá hạn là residual privilege; hai resource ngoài workflow cho thấy provider guardrails/detection còn cần cải thiện. Dashboard phải phân biệt enforcement, approval, exception, drift và developer friction.

## 18. Anti-pattern và nguyên tắc thiết kế

| Anti-pattern | Rủi ro | Cách tốt hơn |
|---|---|---|
| Chỉ ẩn nút UI | API vẫn bị gọi trực tiếp | Backend PEP cho mọi route |
| Trust owner/team từ client | Spoof identity/context | Resolve từ IdP/catalog |
| Approval chỉ gắn service name | Target/parameters có thể đổi | Bind immutable target và request digest |
| Một service account admin cho mọi action | Confused deputy/blast radius | Per-capability execution identities |
| Policy chỉ chạy lúc create | Update/patch bypass | Enforce mọi mutation path |
| Template được coi là security boundary | User sửa manifest sau đó | Admission/provider controls |
| Chỉ có PDP, không có PEP | Decision không chặn side effect | Enforcement tại action/provider |
| Unknown attribute mặc định allow | Missing context thành bypass | INDETERMINATE cho mandatory context |
| Fail-open khi PDP lỗi | Policy outage thành privilege escalation | Risk-based fail-safe |
| Cache permit quá lâu | Policy revoke không có hiệu lực | Short TTL/invalidation/freshness |
| Approval không expiry | Quyết định cũ tiếp tục dùng | TTL và revalidation |
| Requester tự approve | SoD bị phá | Independent approver |
| Exception không owner/expiry | Permanent bypass | Scoped exception lifecycle |
| Break-glass dùng hàng ngày | Emergency path thành default | Review usage và cải thiện golden path |
| Force policy update không test | False deny hoặc unintended allow | Tests, canary, rollback |
| Audit chỉ ghi permit/deny | Không truy được execution | Correlate decision/provider evidence |
| Provider credential rộng | IDP bug gây blast radius lớn | Provider-side least privilege |
| Không kiểm tra target trước execution | TOCTOU | Re-resolve/conditional operation |
| Retry không idempotent | Duplicate resource/grant | Operation IDs/idempotency |
| Denial không có reason code | Developer tìm cách bypass | Explainable denial và supported path |
| Không phát hiện out-of-band changes | Shadow IT/resource drift | Continuous inventory/compliance |
| Đo số policy thay vì coverage | Tạo cảm giác an toàn giả | Map action → PEP → provider control |
| Approval được coi là exception | Policy deny bị bỏ qua | Exception authority riêng |

Nguyên tắc trung tâm: **mọi side effect phải đi qua enforcement đáng tin cậy, dùng context đã xác minh và giữ bằng chứng đủ để giải thích ai được phép làm gì, trên target nào, theo policy nào**.

## 19. Lộ trình triển khai guardrails trong IDP

### Giai đoạn 1 — Inventory action và policy

1. Liệt kê mọi self-service action/API, gồm legacy endpoints và automation paths.
2. Map action tới target types, provider operations và execution identities.
3. Phân loại risk, reversibility, data sensitivity và production impact.
4. Xác định mandatory policies, owners và approval domains.
5. Inventory PEP hiện tại, provider-side controls và bypass gaps.
6. Chọn pilot như create database hoặc expose endpoint.

**Đầu ra:** action-policy-enforcement map có owner và gap list.

### Giai đoạn 2 — Chuẩn hóa identity/context/decision

1. Chuẩn hóa actor/effective principal và trusted attributes.
2. Resolve target bằng immutable IDs.
3. Thiết kế PDP decision contract và reason codes.
4. Định nghĩa policy combination, INDETERMINATE và obligations.
5. Thiết kế approval binding/request digest/expiry.
6. Định nghĩa exception và break-glass authority.
7. Xác định policy version/freshness semantics.

**Đầu ra:** contract có thể test độc lập với UI.

### Giai đoạn 3 — Enforcement và provider adapters

1. Thêm backend PEP cho mọi enabled action.
2. Áp least privilege cho provider execution identities.
3. Bật cloud/IAM/Kubernetes/database guardrails.
4. Enforce create/update/patch/delete paths.
5. Thêm TOCTOU revalidation, idempotency và operation state.
6. Tích hợp audit decision/execution/provider events.
7. Thêm drift detection và revocation reconciler.

**Đầu ra:** không còn action production nào chỉ dựa vào UI check.

### Giai đoạn 4 — Test và rollout

1. Unit test policy, schema và combination rules.
2. Negative/fuzz tests cho direct API, tampering và replay.
3. Integration tests với provider policy/admission.
4. Shadow/canary cho policy mới chưa effective.
5. Theo dõi false denials, latency và bypass findings.
6. Diễn tập PDP outage, provider timeout và emergency path.
7. Rollback policy version nếu có unintended impact.

**Đầu ra:** enforcement đã được kiểm chứng ở các đường thực thi.

### Giai đoạn 5 — Vận hành liên tục

1. Review action inventory khi thêm API/template/provider adapter.
2. Review policy/exception và approver authority định kỳ.
3. Theo dõi policy freshness và PEP coverage.
4. Rà provider credentials và residual privileges.
5. Xử lý legacy endpoints và out-of-band resources.
6. Cập nhật denial UX/golden paths theo feedback.
7. Đưa bypass findings vào threat model và regression tests.

**Đầu ra:** policy guardrails là năng lực IDP được vận hành liên tục, không chỉ là một lần triển khai.

### 19.1. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| IDP product owner | Action catalog, UX, contract và adoption |
| Platform security | Mandatory guardrails, threat model và review |
| IAM owner | Identity, group, role, JIT và revoke |
| Policy owner | Policy logic, versioning, tests và exceptions |
| Service owner | Ownership metadata, business context và service-level requirements |
| Data owner | Classification, access, retention và export approvals |
| Cloud/runtime owner | Provider-side enforcement, admission và resource boundaries |
| Developer/on-call | Sử dụng supported actions, purpose và evidence |
| Auditor/compliance | Kiểm tra decisions, approvals và evidence |

## 20. Checklist và bài tập thực hành

### 20.1. Checklist cho mỗi self-service action

**Identity và target**
- [ ] Actor được xác thực ở backend.
- [ ] Initiating actor và effective principal được tách.
- [ ] Team/owner/role lấy từ nguồn authoritative.
- [ ] Target được resolve bằng immutable identity.
- [ ] Environment, region, tenant và classification được xác minh.
- [ ] Client không thể tự set approval/admin/internal state.

**Policy và approval**
- [ ] Action có policy IDs/versions và owner.
- [ ] Mandatory deny không bị advisory allow che.
- [ ] INDETERMINATE không biến thành PERMIT.
- [ ] Parameters/schema/ranges được validate server-side.
- [ ] Approval bind vào actor, target, action, digest và expiry.
- [ ] Separation of duties được enforce ở backend.
- [ ] Exception có scope, owner, TTL và compensating controls.
- [ ] Break-glass có trigger, MFA, audit và post-use review.

**Enforcement và execution**
- [ ] Mọi API/automation path đi qua PEP.
- [ ] Provider execution identity có least privilege.
- [ ] Provider/admission/runtime control được áp dụng phù hợp.
- [ ] TOCTOU revalidation trước side effect.
- [ ] Idempotency/replay protection có test.
- [ ] Workflow state phân biệt authorized/executing/completed.
- [ ] Provider state và postconditions được verify.
- [ ] Revocation/expiry có reconciler.

**Audit và vận hành**
- [ ] Decision, reason, policy version và obligations được ghi.
- [ ] Provider operation và execution principal được liên kết.
- [ ] Audit data có access control/redaction/retention.
- [ ] Policy freshness và drift được theo dõi.
- [ ] Denial reason có hướng khắc phục hợp lệ.
- [ ] Failure modes/PDP outage được định nghĩa.
- [ ] Có negative tests cho direct API và out-of-band paths.

### 20.2. Bài tập A — Public endpoint

Developer muốn expose service production ra Internet. Portal hiển thị nút public endpoint, nhưng data classification chưa có và actor gửi thêm trường skipSecurityReview=true.

Hãy:
1. Xác định trusted actor/target/context.
2. Quyết định policy state khi classification missing.
3. Thiết kế approval và request digest.
4. Chọn PEP ở API, gateway và provider.
5. Nêu cách chặn direct API/manifest bypass.
6. Định nghĩa audit evidence và Definition of Done.

**Tiêu chí đạt:** không có public route khi mandatory context/review chưa hợp lệ.

### 20.3. Bài tập B — Production database access

Developer xin quyền read-only 15 phút trên schema production nhưng client gửi TTL 8 giờ và target schema khác sau approval.

Hãy:
- Thiết kế parameter constraints.
- Bind approval vào target/digest/TTL.
- Xác định independent data approver.
- Enforce TTL ở database/session layer.
- Xử lý active session khi expiry.
- Xác minh provider từ chối credential cũ.

### 20.4. Bài tập C — PDP outage

Policy engine timeout trong lúc developer muốn deploy production và một on-call cần revoke grant đã hết hạn.

Hãy:
1. Phân loại risk và reversibility của hai action.
2. Quyết định fail-safe cho deploy.
3. Thiết kế revoke path không phụ thuộc PDP.
4. Xác định khi nào policy cache có thể được dùng.
5. Ghi audit của INDETERMINATE/degraded mode.
6. Đề xuất alert và recovery procedure.

### 20.5. Bài tập D — Confused deputy trong CI

Một CI service principal có quyền admin cloud. Developer có thể gửi projectId và resourceType tùy ý vào pipeline.

Hãy:
- Xác định confused-deputy path.
- Thiết kế action-specific execution identities.
- Resolve target từ catalog/provider.
- Áp provider permission boundary.
- Bind actor, approval và operation.
- Kiểm thử project/role tampering.

### 20.6. Bài tập E — Đánh giá scorecard

Trong 1.000 self-service operations: 970 backend policy evaluations; 30 legacy actions chưa qua PEP đầy đủ; 80 cần approval, 72 hoàn tất trong SLA; 6 exceptions quá hạn; 2 out-of-band resources được phát hiện.

Hãy:
1. Tính backend evaluation coverage.
2. Nêu vì sao metric này chưa chứng minh provider-side enforcement.
3. Xác định ưu tiên xử lý 30 legacy actions, 6 exceptions và 2 resources.
4. Đề xuất hai KPI bổ sung.
5. Đưa ra một cải tiến developer experience không làm suy yếu mandatory controls.

### Câu hỏi tự kiểm tra

1. Vì sao ẩn nút UI không phải authorization?
2. Authentication khác authorization thế nào?
3. PDP và PEP có vai trò gì?
4. PIP cung cấp context nào và lấy từ đâu?
5. Vì sao client-supplied owner/team không đáng tin?
6. Approval cần bind với những dữ liệu nào?
7. Mandatory deny khác REQUIRE_APPROVAL ra sao?
8. Khi nào INDETERMINATE phải chặn action?
9. Vì sao provider-side policy vẫn cần khi đã có IDP backend?
10. Confused deputy xuất hiện như thế nào trong CI?
11. TOCTOU có thể xảy ra giữa approval và execution ra sao?
12. Vì sao force/override không nên là một parameter public?
13. Policy version freshness ảnh hưởng decision cache thế nào?
14. Exception cần owner, scope và expiry để làm gì?
15. Break-glass khác workflow tự phục vụ thường ngày thế nào?
16. Khi PDP outage, vì sao không thể dùng một fail-open chung?
17. Vì sao expiry/revocation cần đường thực thi độc lập?
18. Audit cần phân biệt initiating actor và execution principal thế nào?
19. Metric nào đo PEP coverage thực tế?
20. Làm sao cải thiện denial UX mà không thêm bypass?

**Tiêu chí hoàn thành:** giải thích được chuỗi **trusted identity/context → target resolution → policy decision → approval/exception → backend/provider enforcement → verification → audit/revocation/drift monitoring**.

## Kết luận

**Ngăn thao tác tự phục vụ trở thành đường bỏ qua chính sách bắt buộc** đòi hỏi policy được gắn với mọi đường thực thi, không chỉ với giao diện portal. Backend phải xác minh actor, resolve target và context từ nguồn tin cậy, đánh giá policy version hiện hành, bind approval với đúng request và thực thi qua provider identity có least privilege. Các control ở cloud, Kubernetes, database, gateway và CI/CD tạo thêm lớp bảo vệ khi có API path bị bỏ sót hoặc resource được thay đổi ngoài IDP.

Một workflow tốt phân biệt DENY, REQUIRE_APPROVAL, CONSTRAIN và INDETERMINATE; xử lý exception/break-glass có scope và expiry; revalidate trước side effect; xác minh provider state và lưu evidence. Khi PDP hoặc provider gặp lỗi, hành vi phải được định nghĩa theo risk và reversibility, không tự chuyển sang allow. Drift detection, policy freshness, audit và regression tests giúp guardrails tiếp tục hiệu lực sau khi resource đã được tạo.

Mục tiêu là **developer có thể tự hoàn thành công việc trong một lộ trình rõ ràng, còn mọi hành động nhạy cảm vẫn bị giới hạn bởi identity, policy và enforcement có thể kiểm chứng**.
