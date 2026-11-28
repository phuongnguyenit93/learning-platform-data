# Documentation obligation: Nghĩa vụ tài liệu hóa trong quản trị phân quyền

## 1. Vì sao phân quyền cần tài liệu và bằng chứng?

Một hệ thống có thể thực thi RBAC, ABAC, ACL và tenant isolation đúng hôm nay nhưng vẫn khó quản trị nếu không ai trả lời được: **Ai được làm gì? Vì sao? Quy tắc nào đang có hiệu lực? Ai đã phê duyệt thay đổi? Có thể chứng minh và tái hiện quyết định không?**

Ví dụ, người dùng An được cấp quyền `report.export` trên dữ liệu nhạy cảm trong tenant Acme. Ba tháng sau xảy ra sự cố rò rỉ dữ liệu. Nếu thay đổi quyền không có lý do, người duyệt, phạm vi resource, thời hạn, kết quả kiểm thử và sự kiện thu hồi, nhóm điều tra rất khó biết quyền đã được cấp hợp lệ hay hệ thống bị cấu hình sai.

**Documentation obligation** trong quản trị authorization là **yêu cầu phải tạo, duy trì, phê duyệt và lưu giữ tài liệu hoặc bằng chứng cần thiết cho một chính sách, quyền được cấp, quyết định hoặc thay đổi phân quyền**. Mục tiêu là tăng khả năng giải trình, kiểm toán, phản ứng sự cố và phát hiện thay đổi trái quy trình.

~~~text
Để publish policy mở quyền export dữ liệu nhạy cảm:
  - biết policy owner và data owner
  - biết subject, action, resource, context, tenant scope
  - có lý do và change ID
  - có impact/risk analysis và negative authorization tests
  - có approval đúng thẩm quyền, độc lập khi cần
  - approval gắn với digest của candidate
  - có rollout và rollback plan
Thiếu bằng chứng bắt buộc => chưa được publish
~~~

Tài liệu hóa **không thay thế** runtime authorization. Một policy document ghi “chỉ HR được xem lương” không ngăn API trả lương cho người không có quyền. Ngược lại, code đang chặn đúng cũng không thay thế nhu cầu biết lý do và bằng chứng của thay đổi.

Bài thuộc chương **Governance** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nó kết nối việc xác thực và quyết định cấp quyền theo **subject – action – resource – context** với RBAC, ABAC, ACL cấp đối tượng, phân tách tenant, PEP/PDP/PIP, kiểm toán và kiểm thử lỗ hổng truy cập.

Mục tiêu học tập:

1. Phân biệt nghĩa vụ tài liệu hóa governance và nghĩa vụ thực thi trả về từ policy engine.
2. Xác định hồ sơ tối thiểu cho policy, role, grant, ACL, exception và thay đổi nhạy cảm.
3. Gắn đúng owner, scope, version, approval, evidence và decision audit với từng policy.
4. Thiết kế gate không cho publish/cấp quyền khi tài liệu bắt buộc còn thiếu.
5. Quản lý lịch sử, tính toàn vẹn, retention và quyền truy cập bằng chứng.
6. Viết kiểm thử âm tính chứng minh thiếu tài liệu hoặc approval không gây side effect.
7. Phát hiện drift giữa tài liệu, code và policy thực sự được thực thi.

## 2. Hai nghĩa khác nhau của obligation

Thuật ngữ **obligation** trong hệ thống phân quyền có thể chỉ hai việc:

| Nghĩa | Nội dung | Ví dụ |
| --- | --- | --- |
| **Documentation obligation** ở tầng governance | Hồ sơ/giải trình bắt buộc trong vòng đời policy | Không publish thay đổi role.admin nếu thiếu approval |
| **Decision obligation** ở tầng thực thi | Hành động PEP/workflow phải thực hiện khi PDP đưa ra quyết định | ALLOW nhưng bắt buộc ghi audit hoặc che trường nhạy cảm |

Hai tầng có thể liên kết, nhưng **không đồng nhất**. Không phải mọi policy engine đều hỗ trợ một loại output tên `obligations`; nhiều hệ thống kiểm tra bằng chứng trong workflow hoặc service logic riêng.

Một output PDP *minh họa*:

~~~json
{
  "decision": "ALLOW",
  "policyVersion": "v12",
  "obligations": [
    {"type": "RECORD_APPROVAL_EVIDENCE", "required": true},
    {"type": "AUDIT_ACTION", "required": true}
  ]
}
~~~

Nếu obligation là bắt buộc, PEP không được bỏ qua khi thực thi. Nếu cần bảo đảm một audit event bền vững, có thể ghi vào transactional outbox cùng transaction của thay đổi quyền; publisher giao tới audit sink sau commit và phải có retry/giám sát. **Có outbox bền vững không đồng nghĩa audit sink đã nhận event ngay lập tức**.

Nếu nghĩa vụ là che field trong response, phải che **trước khi trả dữ liệu**, không thể ghi một event async rồi coi đã hoàn thành.

## 3. Nguồn xác định nghĩa vụ tài liệu hóa

Không có một danh sách cố định bắt buộc cho mọi tổ chức. Nghĩa vụ có thể xuất phát từ:

- Quy định quản trị và kiểm soát thay đổi nội bộ.
- Chính sách phân loại dữ liệu và quyết định của data owner.
- Hợp đồng, cam kết với khách hàng hoặc audit scope.
- Yêu cầu pháp luật/ngành áp dụng cho sản phẩm và khu vực cụ thể.
- Risk assessment đối với role admin, export, thay đổi ACL, truy cập khẩn cấp.
- Chính contract kỹ thuật của hệ thống policy administration.

Vì vậy, cần một **documentation requirement matrix** được phê duyệt, không khẳng định mọi trường hoặc mọi thời hạn retention đều bắt buộc theo một chuẩn chung.

| Thay đổi | Hồ sơ thường cần | Cơ chế phê duyệt minh họa |
| --- | --- | --- |
| Cập nhật mô tả không thay semantics | Revision, author, rationale | Chủ tài liệu |
| Thêm permission đọc nội bộ | Policy scope, impact, positive/negative tests | Policy owner |
| Mở quyền export nhạy cảm | Risk assessment, data owner, test, rollback | Data owner + security reviewer |
| Gán admin trong tenant | Subject, tenant, role, lý do, thời hạn | Authority của tenant |
| Mở quyền platform-wide | Phạm vi, tách nhiệm vụ, test security | Người có authority cấp platform |
| Break-glass | Incident, scope, expiry, monitoring, review | Quy trình emergency được duyệt |
| Thu hồi quyền | Actor, target, thời điểm, outcome, audit | Theo thẩm quyền và policy |

Đây là ví dụ thiết kế, không thay thế quy định thực tế của tổ chức.

## 4. Bản đồ hồ sơ cần liên kết

Một hệ thống phân quyền có thể cần các loại tài liệu sau:

| Loại | Mục đích | Khóa tham chiếu |
| --- | --- | --- |
| Policy specification | Rule, target, effect, condition và phạm vi | `policy_id`, `policy_version` |
| Permission catalog | Action và resource type được phép | `permission_id` |
| Role catalog | Vai trò và mapping permission | `role_id`, `role_revision` |
| Data classification | Độ nhạy cảm và data owner | `resource_type`, classification |
| Grant/assignment record | Ai được cấp role/ACL, trong scope nào | `grant_id` |
| Change request | Lý do, base version, diff, impact | `change_id` |
| Approval evidence | Người duyệt, thẩm quyền, digest | `approval_id` |
| Test evidence | Bộ test và build/policy được test | `test_run_id`, digest |
| Deployment evidence | Version/digest active trên target | `bundle_id`, `target_id` |
| Decision audit | Quyết định và outcome thực tế | `decision_id`, request ID |
| Exception/break-glass | Thẩm quyền vượt lệ thường và expiry | `exception_id` |
| Review/incident | Hậu kiểm và remediation | `review_id`, `incident_id` |

Hồ sơ có thể nằm ở Git, IAM, change management, CI, policy registry hoặc audit store. Điều quan trọng là **tham chiếu bền vững, version rõ và kiểm soát truy cập**. Một URL tới ticket có thể thay đổi; với bằng chứng quan trọng, cần snapshot/digest hoặc lưu trữ đáp ứng yêu cầu integrity.

## 5. Mô tả policy theo subject – action – resource – context

Một policy specification tốt phải trả lời:

- **Subject:** user hoặc workload identity nào; role/group, trạng thái account, membership.
- **Action:** tên permission có nghĩa cụ thể, ví dụ `document.read`, `document.export`, `role.assign`.
- **Resource:** loại đối tượng, tenant, owner, ACL, classification và quan hệ parent–child.
- **Context:** assurance, giờ truy cập, session, thiết bị, risk, purpose và thời hạn grant.
- **Effect và kết hợp rule:** ALLOW, DENY, default deny, deny-overrides hay cơ chế khác.
- **Dữ kiện:** đến từ PIP nào, freshness và hành vi khi missing/error.
- **Enforcement:** API, service, repository, worker, export, download và thời điểm commit.
- **Obligations:** audit, masking, approval, transaction confirmation hoặc step-up.
- **Governance:** owner, approver, version, test, rollback, review date.

Nếu mô tả chỉ ghi “Admin có mọi quyền” nhưng không nói **admin của tenant hay platform**, tài liệu chưa đủ để review ranh giới quyền.

Không dùng một câu mô tả user-facing thay thế contract kỹ thuật. Reviewer phải biết rule áp dụng cho **đúng subject, action, resource và context** nào.

## 6. Mẫu YAML hồ sơ governance

Đây là **DSL hồ sơ minh họa**, không phải schema policy engine chính thức:

~~~yaml
documentation_schema: 1
policy:
  id: document-export
  version: 12
  scope:
    type: tenant
    tenant_id: tenant-acme
  owner_team: data-platform
  data_owner_role: tenant-data-owner
  default_decision: DENY
  combining: deny-overrides

authorization:
  subject:
    types: [user]
    membership_state: ACTIVE
    permission: document.export
  action: document.export
  resource:
    type: document
    same_verified_tenant_required: true
    object_grant_required: true
  conditions:
    - classification_allows_export
    - current_acl_allows_export
    - session_assurance_sufficient
  missing_data_behavior: FAIL_CLOSED

enforcement:
  points:
    - export-api
    - export-worker
    - download-api
  recheck_before_commit: true
  dependency_revisions:
    - policy
    - membership
    - object_acl

change_control:
  change_id: CHG-731
  rationale_ref: DOC-44
  approved_bundle_digest: sha256:illustrative-value
  approval_refs: [APR-18]
  test_run_ref: CI-926
  required_tests:
    - cross_tenant_negative
    - revoked_acl_negative
    - export_item_authorization

review:
  effective_from: "2026-11-28T08:00:00Z"
  next_review_at: "2027-02-28T00:00:00Z"
  exceptions: []
~~~

Các định danh, digest và mốc thời gian chỉ là ví dụ. YAML này **không phải bằng chứng runtime đã thực thi đúng**: cần liên kết tới policy bundle thật, test report thật và trạng thái activation của PEP/PDP.

Tài liệu có thể mô tả *intent* và evidence; policy engine quyết định; PEP thực thi. Không được giả định ba phần tự đồng bộ chỉ vì dùng chung tên `policy_id`.

## 7. RBAC documentation: permission và role cần có nghĩa cụ thể

Một catalog role nên có:

| Thuộc tính | Ví dụ | Tại sao cần |
| --- | --- | --- |
| Role ID | `TENANT_REPORT_EDITOR` | Tránh nhầm với global admin |
| Scope | Tenant | Chặn quyền vượt tenant |
| Permissions | `report.read`, `report.update_draft` | Xác định rõ từng action |
| Eligibility | User ACTIVE có membership | Ngăn cấp cho subject không hợp lệ |
| Restrictions | Không tự cấp role, không export sensitive | Giới hạn vai trò |
| Grant authority | Tenant admin có `role.assign` phù hợp | Xác minh người cấp |
| Owner/version | Data owner, role revision | Truy vết mapping thay đổi |
| Review trigger | Khi quyền mở rộng hoặc role không còn dùng | Hỗ trợ tái chứng nhận |

Role `ADMIN` trong tenant Acme không đồng nghĩa role `ADMIN` ở Beta hoặc admin toàn hệ thống. Cần ghi namespace/scope, quyền cấp thêm quyền, điều kiện thu hồi và inheritance.

Thay đổi role-to-permission mapping có thể ảnh hưởng **mọi subject đang sở hữu role**, dù không tạo grant mới. Change documentation phải nêu blast radius và kiểm thử negative cases tương ứng.

## 8. ABAC documentation: dữ kiện và ngữ nghĩa

ABAC cần mô tả các thuộc tính theo kiểu, nguồn tin cậy và freshness:

~~~text
allowRead =
    activeMember(subject, resource.tenant_id)
    AND subject.clearance_rank >= resource.classification_rank
    AND context.session_assurance >= resource.required_assurance
~~~

| Thuộc tính | Kiểu | Source of truth | Thiếu hoặc lỗi |
| --- | --- | --- | --- |
| `subject.clearance_rank` | Integer/rank | IAM/profile service | ERROR; không tự cấp quyền |
| `resource.classification_rank` | Integer/rank | Resource DB | ERROR; không mặc định public |
| `resource.tenant_id` | Tenant ID | Resource repository | ERROR/404 theo contract |
| `subject.membership_state` | Enum | Tenant membership service | DENY/ERROR theo nguyên nhân |
| `context.session_assurance` | Enum/rank | AuthN/session service | Không đạt hoặc ERROR |
| `context.now` | UTC timestamp | Server clock | Không tin client time |

Một condition như “chỉ thiết bị đáng tin được export” phải nói **ai xác nhận thiết bị**, freshness bao lâu và khi dịch vụ không sẵn sàng phải xử lý ra sao. Để tránh sai kiểu, không so `HIGH` với `MEDIUM` theo thứ tự chữ cái; dùng rank đã định nghĩa.

Các thuộc tính từ request body như `isOwner=true` hoặc `tenantId=beta` là ý định do client cung cấp, không tự trở thành fact đáng tin cho policy.

## 9. Tài liệu ACL cấp đối tượng và tenant isolation

Ví dụ An thuộc tenant Acme, có role REPORT_VIEWER, được chia sẻ report-41 nhưng không được xem report-42 của Bình. Một policy chỉ ghi “REPORT_VIEWER đọc report” có thể bỏ qua ACL.

Hồ sơ nên nêu:

1. Owner có được cấp quyền tự động không và bị giới hạn bởi điều kiện nào?
2. ACL có thể cấp những action nào; có phân biệt read, update, delete và export?
3. Grant có scope, approver, expiry và revocation revision nào?
4. Tenant membership có luôn là guard bắt buộc?
5. Thừa kế quyền từ project/folder hoạt động thế nào?
6. Resource chuyển owner/classification/tenant thì quyền được đánh giá lại thế nào?
7. API search, list, attachment, export và background worker có dùng cùng rule không?

Ví dụ viết điều kiện sai:

~~~text
allow = isOwner OR (hasRole("VIEWER") AND sameTenant)
~~~

Nếu resource ở tenant khác nhưng isOwner đúng, nhánh OR có thể bỏ qua tenant. Một cách viết rõ ràng hơn:

~~~text
allow =
    activeMembership(subject, resource.tenant_id)
    AND sameVerifiedTenant(subject, resource)
    AND (
      isOwner(subject, resource)
      OR hasReadObjectGrant(subject, resource)
      OR roleAllowsRead(subject)
    )
~~~

Đây là policy minh họa, trong đó owner/ACL có thể độc lập cấp quyền đọc. Nếu role permission là điều kiện bắt buộc cho tất cả, phải đưa nó ra ngoài OR. Nghĩa vụ tài liệu hóa phải làm rõ **ý định kết hợp** chứ không chỉ liệt kê tên các thuộc tính.

## 10. Ghi rõ PEP, PDP, PIP và đường thực thi

Một rule được tài liệu hóa đúng nhưng có endpoint không gọi rule vẫn gây lỗ hổng. Vì vậy, hồ sơ enforcement cần chỉ rõ:

- **PEP:** nơi thực thi quyết định, ví dụ API handler, service, worker, repository.
- **PDP:** evaluator hoặc policy service, version nào và ngữ nghĩa ERROR.
- **PIP:** membership, role, ACL, classification, resource state đến từ đâu.
- **Propagation:** downstream service nhận delegated identity và tenant context ra sao.
- **Cache:** key, TTL, version/revision, invalidation và mức nhất quán.
- **Audit:** nơi ghi decision và business outcome, ai có quyền đọc.
- **Fallback:** khi PDP/PIP lỗi, request có fail closed không?

~~~mermaid
flowchart TD
  A[API hoặc worker] --> B[Authentication]
  B --> C[Resolve subject tenant resource]
  C --> D[PIP membership role ACL attributes]
  D --> E[PDP evaluate policy version]
  E --> F{Decision}
  F -- ALLOW --> G[PEP enforce and commit]
  F -- DENY --> H[PEP block]
  F -- ERROR --> I[Fail closed]
  G --> J[Audit outcome]
  H --> J
  I --> J
~~~

Điều quan trọng là **liệt kê mọi entry point**: REST, GraphQL, gRPC, export, search, download, message consumer, CLI admin và tác vụ nền. Ghi “authorization được kiểm tra” mà không nêu endpoint/PEP cụ thể thường chưa đủ làm bằng chứng.

## 11. Documentation gate cho thay đổi quyền

Các hành động có thể cần justification và bằng chứng trước khi thực hiện:

- Cấp role admin hoặc role có quyền tự cấp thêm quyền.
- Publish policy mở rộng ALLOW hoặc đổi cách kết hợp rule.
- Chia sẻ object nhạy cảm ra ngoài nhóm hoặc tenant.
- Export dữ liệu nhạy cảm ngoài workflow chuẩn.
- Thay classification, owner hoặc khả năng truy cập tệp.
- Tạo exception/cross-tenant support access.

Một predicate minh họa:

~~~text
canPublish(subject, candidate, context) =
    authenticated(subject)
    AND hasPermission(subject, "policy.publish")
    AND scopeCovers(subject, candidate.scope)
    AND candidate.validation_passed
    AND candidate.required_negative_tests_passed
    AND approvedDigest(candidate) == digest(candidate.bundle)
    AND independentApprovalValid(candidate)
    AND requiredEvidenceComplete(candidate.change_id)
~~~

`requiredEvidenceComplete` phải kiểm tra hồ sơ **đã xác minh**. Không tin flag `documented=true` hay URL approval do client tự khai.

Một workflow có thể là:

~~~text
PROPOSED -> VALIDATED -> DOCUMENTED -> APPROVED -> PUBLISHED
~~~

Nếu thiếu tài liệu bắt buộc, giữ trạng thái `PENDING_DOCUMENTATION`/`VALIDATION_FAILED` theo contract. Không publish trước rồi chỉ nhắc người tạo cập nhật sau khi chính sách quy định tài liệu là điều kiện tiên quyết.

## 12. Obligations runtime và thứ tự thực thi

Một số engine hỗ trợ decision kèm obligation:

~~~text
decision: ALLOW
obligations:
  - redact_fields
  - record_audit
  - attach_approval_reference
~~~

Cần phân biệt bốn loại:

| Loại | Thời điểm | Hành vi khi không thể thực hiện |
| --- | --- | --- |
| Precondition | Trước authorize/commit | Không cho action |
| Synchronous mandatory obligation | Trước khi trả response hoặc commit | Dừng, trả lỗi hoặc rollback |
| Durable post-commit obligation | Ghi outbox cùng transaction, xử lý sau | Commit chỉ khi đã ghi durable obligation |
| Advice/optional telemetry | Theo khả năng | Không coi là nghĩa vụ bảo mật |

Ví dụ, việc che field bắt buộc phải được hoàn tất **trước khi trả object**. Một audit event có thể được bảo đảm bằng transactional outbox; nhưng khi hợp đồng yêu cầu audit sink đã nhận trước khi xử lý, outbox async không đáp ứng yêu cầu đó.

Nếu PDP trả ALLOW cùng obligation bắt buộc mà PEP không hiểu, PEP không được coi đó là một ALLOW vô điều kiện. Tài liệu contract phải ghi rõ ai thực thi obligation và cách xác minh.

## 13. Change request: tài liệu trước và sau publish

**Trước thay đổi** nên có:

- Policy ID, base version, scope, owner.
- Động cơ nghiệp vụ, ticket và actor.
- Semantic diff các rule, permission, grant, ACL.
- Tập subject/action/resource bị ảnh hưởng, đặc biệt các chuyển DENY → ALLOW.
- Risk assessment: cross-tenant, privilege escalation, IDOR, field leak, TOCTOU.
- Bộ positive/negative tests và nguồn test result.
- Review/approval, digest, rollout/rollback plan.

**Sau thay đổi** cần:

- Bundle ID/digest/version thực sự được publish.
- Target/region/PEP/PDP đã activate, mốc thời gian.
- Kết quả canary, smoke test và kiểm thử sau deploy.
- Sự cố, drift, exception và remediation.
- Owner tiếp nhận vận hành và thời điểm review tiếp theo.

**Approved không đồng nghĩa published; published không đồng nghĩa active.** Hồ sơ không được ghi “đã hoàn tất” khi các PDP bắt buộc còn chạy version cũ mà quy trình yêu cầu rollout đồng bộ.

## 14. Approval phải gắn với đúng candidate digest

Một lỗi thường gặp:

~~~text
09:00 Reviewer phê duyệt candidate A.
09:05 Author sửa candidate thành B, mở thêm role.assign.
09:06 Pipeline publish B bằng approval dành cho A.
~~~

Nếu approval chỉ gắn policy ID hoặc tên file, người duyệt không thật sự phê duyệt nội dung triển khai. Do đó cần gắn **approval + candidate digest + base version + scope + change ID**.

~~~mermaid
flowchart TD
  A[Candidate and evidence] --> B[Validate and test]
  B --> C[Compute immutable digest]
  C --> D[Independent review]
  D --> E{Approval digest matches candidate}
  E -- No --> F[Reject and request new approval]
  E -- Yes --> G[Publish immutable bundle]
  G --> H[Rollout and target acknowledgement]
  H --> I[Audit and verify activation]
~~~

Bất kỳ sửa đổi nào làm đổi candidate digest phải khiến approval cũ không được tái dùng, trừ khi có workflow duyệt lại rõ ràng. Test report cũng phải gắn với đúng source/policy version.

Hash giúp ràng buộc nội dung, nhưng không tự xác minh người duyệt, scope hay tính toàn vẹn kho lưu approval.

## 15. Separation of duties và authority của reviewer

Hồ sơ approval phải được **ủy quyền và kiểm chứng**, không chỉ có tên một người trong ticket.

Một số nguyên tắc:

- Người đề xuất không tự phê duyệt thay đổi nhạy cảm nếu workflow yêu cầu maker-checker.
- Tenant admin Acme không có thẩm quyền duyệt policy Beta hoặc global.
- Data owner nên có thẩm quyền trên loại dữ liệu mà thay đổi ảnh hưởng.
- Approval có trạng thái ACTIVE, không revoked/expired tại mốc cần kiểm tra.
- Reviewer nhìn thấy đúng diff, impact, test và digest.
- Pipeline service account không tự có quyền publish mọi chính sách.
- Quyền phê duyệt cũng cần audit và review theo scope.

Ví dụ:

~~~text
canApproveChange(actor, change) =
    actor.account_active
    AND hasPermission(actor, "policy.approve")
    AND approvalScopeCovers(actor, change.scope)
    AND actor.id != change.proposer_id
    AND change.candidate_digest == change.reviewed_digest
~~~

Đây là một **quyết định authorization** đối với chính workflow governance. Nếu thiếu evidence hoặc người duyệt không đúng scope, không được “bỏ qua cho nhanh”.

## 16. Grant record và role assignment

Hồ sơ cấp quyền cần gắn đúng **subject, tenant, role/action, resource scope, thời gian và actor**.

~~~json
{
  "grant_id": "grant-411",
  "subject_ref": "user-pseudo-an",
  "grantor_ref": "admin-pseudo-binh",
  "tenant_ref": "tenant-acme",
  "role_id": "TENANT_REPORT_EDITOR",
  "resource_scope": "reports/project-7",
  "effective_from": "2026-11-28T09:00:00Z",
  "expires_at": "2026-12-05T09:00:00Z",
  "justification_ref": "ticket-730",
  "approval_ref": "approval-119",
  "change_id": "change-81",
  "status": "ACTIVE"
}
~~~

Các ID ở đây là ví dụ giả. Không dùng ticket status như nguồn duy nhất xác định grant còn hiệu lực; runtime phải hỏi source of truth, kiểm tra membership, expiry, revocation và role/ACL revision.

Khi thu hồi grant, ghi actor, lý do, thời điểm commit, phạm vi và kết quả cập nhật các PEP/cache theo consistency contract. Không xóa toàn bộ lịch sử nếu audit cần chứng minh quyền đã từng tồn tại.

## 17. Emergency exception và break-glass

Tình huống khẩn cấp đôi khi cần bỏ qua một số bước phê duyệt thông thường, nhưng không có nghĩa bỏ quản trị.

Một hồ sơ break-glass cần:

1. Incident ID và lý do cần truy cập khẩn cấp.
2. Người yêu cầu và authority chấp nhận rủi ro.
3. Action/resource/tenant scope được cấp.
4. Giới hạn thời gian, điều kiện tự hết hạn và cách revoke.
5. Step-up/high assurance nếu policy yêu cầu.
6. Audit mức cao trong toàn bộ thời gian sử dụng.
7. Hậu kiểm độc lập, bằng chứng thu hồi, incident closure.
8. Biện pháp phòng ngừa lần sau.

~~~text
Exception EX-42
  Subject: on-call-responder
  Action: audit-metadata.read
  Scope: tenant-acme, incident-731
  Validity: 30 minutes
  Approval: emergency process
  Extra: high-assurance session and elevated audit
  Review: after incident closure
~~~

Đây là thiết kế ví dụ. Nếu quy trình cho phép review sau thay vì approve trước, phải ghi rõ loại action được phép, giới hạn và thời điểm hậu kiểm. Không cấp một wildcard permanent admin để thay thế exception có scope.

## 18. Version của tài liệu, policy, role và dữ kiện quyền

Một quyết định runtime có thể phụ thuộc nhiều version:

~~~text
effective authorization:
  platform-policy v8
  tenant-policy Acme v12
  role-definition revision 18
  membership revision 8
  resource-ACL revision 21
  session revision 4
~~~

Documentation obligation cần cho phép truy ra **phiên bản tài liệu giải thích đúng snapshot đó**. Nếu chỉ lưu “policy hiện tại” có thể mất khả năng tái hiện quyết định cũ khi v13 đã thay thế v12.

Ví dụ rollout:

~~~text
Approved: policy v12, digest D12
Published: v12, digest D12

Runtime:
  API-A PDP active v12
  API-B PDP active v11

Rollout: PARTIAL, not VERIFIED
~~~

Không dùng một flag `deployed=true` che giấu trạng thái từng target. Cần lưu version/digest thực tế và mốc activation. Nếu nhiều namespace/region, áp dụng đúng scope và kiểm tra khi node cũ quay lại.

## 19. Documentation as code và CI gate

Lưu policy và tài liệu quản trị cùng Git có thể giúp review, nhưng cần kiểm tra thực tế:

~~~text
Pull request:
  -> Validate documentation schema and required fields
  -> Verify permission/action catalog
  -> Lint tenant scope and wildcard permissions
  -> Run positive/negative decision tests
  -> Generate impact report
  -> Compute candidate digest
  -> Verify reviewer authority and approval
  -> Publish immutable bundle
  -> Observe activation and audit
~~~

Các kiểm tra tự động có ích:

- Policy thiếu owner hoặc tenant scope.
- Permission được dùng trong role nhưng không có catalog entry.
- Rule ALLOW trên tài nguyên tenant nhưng thiếu tenant guard.
- Thay đổi mở quyền không có negative tests.
- Approval hoặc test artifact không khớp candidate digest.
- Link evidence không tồn tại hoặc reviewer không có quyền truy cập.
- Exception hết hạn nhưng runtime grant còn ACTIVE.
- Policy v12 active nhưng tài liệu đang mô tả v11.
- Một worker hoặc endpoint export không có PEP theo hồ sơ.

Nếu runtime còn cho phép chỉnh policy trực tiếp trong dashboard ngoài GitOps, documentation as code **chưa tự ngăn drift**; cần hạn chế đường thay đổi ngoài quy trình hoặc giám sát reconciliation.

## 20. Audit event khác với change documentation

**Change documentation** trả lời “vì sao và ai duyệt”. **Runtime audit** trả lời “thực tế đã xảy ra gì, kết quả nào”.

Ví dụ audit cấp role:

~~~json
{
  "event_type": "authorization.role_granted",
  "request_id": "req-901",
  "actor_ref": "admin-pseudo-1",
  "subject_ref": "user-pseudo-17",
  "tenant_ref": "tenant-acme",
  "role_id": "TENANT_REPORT_EDITOR",
  "resource_scope": "reports/project-7",
  "policy_version": "v12",
  "grant_id": "grant-411",
  "change_id": "change-81",
  "approval_ref": "approval-119",
  "outcome": "COMMITTED"
}
~~~

Một ticket đánh dấu Done không chứng minh transaction đã commit. Tương tự, PDP trả ALLOW không chứng minh business action thành công. Nên phân biệt `authorization.decision` và `business.operation_outcome`, liên kết bằng request/trace ID.

Đối với DENY/ERROR, ghi reason code nội bộ an toàn và không giả thành ALLOW hoặc COMMITTED. Khi policy yêu cầu che giấu sự tồn tại của tài nguyên, response client có thể trả 404 chung, nhưng audit nội bộ được phân quyền có thể ghi nguyên nhân thật.

## 21. Bảo vệ bằng chứng và quyền riêng tư

Hồ sơ authorization có thể chứa identity, role nhạy cảm, tenant scope, ACL, incident và đường dẫn tới dữ liệu. Cần kiểm soát:

- Phân quyền đọc/sửa tài liệu theo owner, auditor, reviewer và scope tenant.
- Quyền thay approval và xóa evidence phải tách khỏi người đề xuất khi cần.
- Pseudonymization hoặc redaction trước khi chia sẻ rộng.
- Không log/lưu access token thô, refresh token, password, OTP, private key hoặc signed URL còn hiệu lực.
- Kiểm soát lịch sử chỉnh sửa và integrity.
- Retention/deletion theo loại bằng chứng và yêu cầu áp dụng.
- Audit cả việc truy cập hồ sơ nhạy cảm.
- Bảo vệ backup, export và index tìm kiếm tài liệu.

**Không cố định mọi hồ sơ phải giữ cùng một số năm.** Thời hạn phụ thuộc chính sách nội bộ, hợp đồng và pháp luật áp dụng, mục đích và loại dữ liệu.

Hash/digest giúp kiểm tra nội dung có đổi hay không nếu nguồn lưu digest đáng tin; nó không tự chứng minh approval hợp lệ hoặc chống xóa. Với bằng chứng giá trị cao có thể cần append-only/WORM và kiểm soát quyền chuyên biệt.

## 22. Kiểm soát tài liệu lỗi thời và policy drift

Một số dấu hiệu drift:

- Catalog ghi `document.read` nhưng API thực tế cho export.
- Role permission mapping đổi nhưng tài liệu role chưa cập nhật.
- Approval mô tả v11, runtime đang chạy v12.
- Exception hết hạn trên ticket nhưng grant chưa bị revoke.
- Worker hoặc internal API bỏ qua bước field filtering.
- Docs ghi fail closed nhưng PDP timeout làm fail open.
- Tài liệu tenant isolation mâu thuẫn với query repository.

Phương pháp phát hiện:

1. Thu thập version/digest đang active từ PEP/PDP.
2. So với source bundle và hồ sơ đã approved.
3. So role/permission/ACL runtime với catalog/grant records.
4. Chạy negative tests trên API, worker, search và export.
5. Đối chiếu exception ACTIVE với expiry/approval.
6. Mở finding có owner, priority, deadline và biện pháp khắc phục.
7. Ghi evidence reconciliation và xác nhận closure.

Không coi việc nhắc “cập nhật tài liệu” là đủ khi drift đang mở quyền. Các sai lệch nghiêm trọng cần chặn publish, revoke hoặc hạn chế action theo risk contract.

## 23. Mức độ bắt buộc và hành vi khi lỗi

Không nên biến lỗi chính tả nhỏ thành outage, cũng không nên biến approval thiếu thành một cảnh báo không bắt buộc.

| Mức | Ví dụ | Hành vi |
| --- | --- | --- |
| Blocking documentation precondition | Thiếu approval/digest/scope cho policy nhạy cảm | Không publish |
| Blocking runtime obligation | Không thực thi redaction hoặc step-up | Không trả dữ liệu/commit |
| Durable post-commit | Ghi audit outbox cùng transaction | Không commit nếu ghi outbox bắt buộc thất bại |
| Review required | Runbook thiếu phần hậu kiểm | Đưa vào backlog theo SLA, không giả đã review |
| Advisory | Bổ sung ví dụ/sơ đồ | Không làm sai quyết định quyền |
| Emergency exception | Quy trình cho phép hậu kiểm | Chỉ action/scope/thời hạn được duyệt |

Nếu dịch vụ tài liệu lỗi, **policy publish** cần bằng chứng bắt buộc phải fail closed. Nhưng một API đọc tài liệu công khai không nhất thiết phải bị dừng chỉ vì ticket service đang down: phân biệt dependency của governance workflow và runtime request.

## 24. Pseudocode TypeScript: publish có documentation gate

Ví dụ này là pseudocode minh họa, không phụ thuộc thư viện:

~~~typescript
type PublishResult =
  | { kind: "PUBLISHED"; version: number }
  | { kind: "DENIED" }
  | { kind: "MISSING_EVIDENCE"; fields: string[] }
  | { kind: "CONFLICT" }
  | { kind: "UNAVAILABLE" };

async function publishPolicy(
  actor: VerifiedPrincipal,
  changeId: string
): Promise<PublishResult> {
  const change = await changeRepo.load(changeId);
  if (!change) return { kind: "DENIED" };

  const decision = await adminPdp.authorize({
    subject: actor,
    action: "policy.publish",
    resource: { id: change.policyId, scope: change.scope }
  });
  if (decision.kind === "ERROR") return { kind: "UNAVAILABLE" };
  if (decision.kind !== "ALLOW") return { kind: "DENIED" };

  const evidence = await evidenceService.readVerified(changeId);
  if (evidence.kind !== "OK") return { kind: "UNAVAILABLE" };

  const missing = validateRequiredEvidence(change, evidence);
  if (missing.length > 0) {
    return { kind: "MISSING_EVIDENCE", fields: missing };
  }

  const candidateDigest = sha256(change.bundle);
  if (candidateDigest !== evidence.approvedDigest) {
    return { kind: "CONFLICT" };
  }

  return database.transaction(async tx => {
    const active = await tx.policyVersions.lock(change.policyId);
    if (active.version !== change.baseVersion) {
      return { kind: "CONFLICT" };
    }

    const approval = await tx.approvals.readForUpdate(changeId);
    if (
      !approval.active ||
      approval.digest !== candidateDigest ||
      !approval.scopeCovers(change.scope) ||
      !approval.independentOf(change.proposerId)
    ) {
      return { kind: "CONFLICT" };
    }

    const version = active.version + 1;
    await tx.policyBundles.insertImmutable({
      policyId: change.policyId,
      version,
      digest: candidateDigest,
      bundle: change.bundle
    });
    await tx.outbox.append({
      type: "policy.published",
      changeId,
      policyId: change.policyId,
      version,
      digest: candidateDigest
    });
    return { kind: "PUBLISHED", version };
  });
}
~~~

**Điểm cần lưu ý:**

- Evidence nằm ở service khác có thể thay đổi giữa lúc đọc và commit; cần immutable snapshot, version/digest binding, coordination hoặc cơ chế nhất quán phù hợp.
- Approval phải được kiểm tra bởi workflow có thẩm quyền; không chỉ tin trường người dùng cung cấp.
- Transaction thực tế phải bảo đảm không commit từng phần nếu có conflict.
- `PUBLISHED` không có nghĩa mọi PEP/PDP đã `ACTIVATED`. Rollout cần acknowledgement.
- Outbox bảo đảm event bền vững khi được ghi trong transaction, còn publisher phải có retry/idempotency/monitoring.
- Mọi thao tác administration vẫn cần tenant guard và separation of duties.
- Không chạy mã giả này trực tiếp nếu chưa thiết kế API, transaction và error semantics cụ thể.

## 25. Ma trận kiểm thử documentation obligation

Để test, tạo hai tenant Acme/Beta; actor proposer, reviewer, data owner, auditor; policy v11/v12; approval valid/expired/revoked; bundle digest khác nhau và một PIP/PDP có thể timeout.

| Tình huống | Kỳ vọng |
| --- | --- |
| Candidate có scope, test, evidence và approval hợp lệ | Đi tiếp theo workflow |
| Thiếu owner hoặc action/resource scope bắt buộc | Validation fail |
| Policy mở quyền nhưng thiếu negative test | Gate chặn |
| Link ticket tồn tại nhưng không có evidence đáng tin | Không chấp nhận |
| Approval của policy A dùng cho policy B | Reject |
| Approved digest khác candidate | Reject |
| Base version đã đổi sau review | Conflict/review lại |
| Proposer tự duyệt khi yêu cầu maker-checker | Reject |
| Approver đúng role nhưng không có scope tenant | Reject |
| Approval expired/revoked | Reject |
| Role grant thiếu justification hoặc expiry bắt buộc | Không cấp grant |
| Admin Acme cấp quyền trên Beta | DENY, không side effect |
| Exception hết hạn vẫn còn ACTIVE | Phát hiện và revoke theo contract |
| Break-glass thiếu incident reference | Chặn hoặc đi đúng emergency workflow |
| Policy publish nhưng PDP chưa activate | Không báo VERIFIED |
| Outbox write bắt buộc thất bại | Không báo commit thành công |
| Audit sink offline nhưng outbox đã commit | Retry/alert; không nói đã được sink nhận |
| Evidence service timeout | Không fail open cho publish |
| Runtime GET không phụ thuộc docs service | Không bị chặn vô cớ |
| Evidence bị sửa sau approval | Không tái sử dụng approval cũ |
| Test artifact từ commit khác | Reject nếu không đúng candidate |
| Tài liệu chứa token thô | Security scan phát hiện |
| API export không có PEP theo tài liệu | Integration test phát hiện |
| DENY nhưng thao tác đã commit | Test thất bại nghiêm trọng |
| Rollback tạo version mới | Lịch sử vẫn tái hiện được |

Các bất biến:

~~~text
assert publish_implies_required_evidence_is_verified
assert published_digest_equals_approved_digest
assert sensitive_change_requires_authorized_independent_approver
assert approval_scope_covers_change_scope
assert denied_change_has_no_unauthorized_side_effect
assert publication_does_not_imply_activation
assert mandatory_obligation_is_enforced_or_action_blocked
assert audit_outbox_is_durable_with_sensitive_change
assert revoked_or_stale_approval_cannot_publish
assert documentation_does_not_replace_runtime_authorization
~~~

Nên có controlled clock để test expiry, integration tests qua API thật, fault injection cho evidence/outbox, concurrency test khi candidate đổi giữa approve và publish, và test tenant isolation.

## 26. Case study: tài liệu đầy đủ nhưng quyền vẫn stale

An ở tenant Acme được cấp `report.export` trong 24 giờ theo change request đã duyệt. Sau khi admin thu hồi grant, token An vẫn còn hạn và một PDP node giữ cached ALLOW.

Nếu chỉ kiểm tra **documentation**, ticket có thể ghi “revoked” dù runtime vẫn export được. Nếu chỉ kiểm tra **runtime**, hệ thống có thể chặn đúng nhưng không biết ai đã phê duyệt, lý do và scope của grant.

Cần hai tuyến:

~~~text
Governance:
  request -> approval -> grant -> revocation -> audit evidence

Runtime:
  authenticated subject
    -> current tenant membership
    -> role/ACL/grant revision
    -> authorize export on each resource
    -> worker recheck when required
    -> secure download authorization
~~~

Test tích hợp: sau thời điểm revoke commit, request mới không được tạo export trái phép theo consistency contract. Đồng thời audit phải thể hiện actor, grant revision, scope và kết quả thực tế. **Tài liệu tốt + enforcement đúng** mới giúp chứng minh kiểm soát hoạt động.

## 27. Đo chất lượng documentation obligation

Các metrics hữu ích:

| Metric | Điều phản ánh | Giới hạn |
| --- | --- | --- |
| % policy có owner/scope | Mức đầy đủ | Có owner trên giấy chưa chắc đang hoạt động |
| % thay đổi có test và approval đúng digest | Tuân thủ workflow | Link tồn tại chưa chứng minh đúng version |
| Exception hết hạn vẫn ACTIVE | Rủi ro tồn quyền | Phải lấy từ grant runtime |
| Docs–runtime drift count | Mức không nhất quán | Cần kiểm tra target đang active |
| Revoke-to-enforcement latency | Hiệu lực thu hồi | Không thể suy từ ticket status |
| Evidence retrieval failure | Khả năng audit | Phải xét phân quyền đọc đúng |
| Negative test coverage | Mức kiểm thử quyền sai | Đếm số test chưa nói hết chất lượng |

Không đưa raw user ID, token, resource ID hoặc dữ liệu tenant nhạy cảm thành metric labels. Không khẳng định “100% documented” chỉ vì các field không rỗng; phải kiểm tra đúng scope, version, approval và runtime.

## 28. Bài tập thực hành và checklist

**Bài toán:** SaaS hai tenant Acme/Beta có các quyền `report.read`, `report.export`, `report.delete`, `role.assign`, `policy.publish`. Một change request đề xuất cho Viewer trong Acme export report nhạy cảm.

Hãy thực hiện:

1. Tạo policy specification cho subject/action/resource/context, tenant, owner, ACL, default deny và fail closed.
2. Tạo permission/role catalog phân biệt read, export, delete và grant.
3. Viết documentation requirement matrix cho thay đổi mở quyền export nhạy cảm.
4. Quy định approver, data owner, security reviewer và phạm vi authority Acme/Beta.
5. Tạo change record có base version, candidate digest, risk assessment và test evidence.
6. Xây gate ngăn publish nếu thiếu evidence, approval sai digest/scope hoặc tự duyệt.
7. Thiết kế immutable bundle + transactional outbox + activation evidence.
8. Test revoke quyền khi JWT vẫn còn hạn; tránh cached ALLOW stale vượt SLA.
9. Tạo audit event cho role grant/revoke, policy change và runtime decision.
10. Thiết kế emergency exception có expiry, monitoring và hậu kiểm.

**Checklist trước khi vận hành:**

- Có owner, scope, version, rationale và mô hình subject/action/resource/context rõ?
- Có phân biệt RBAC, ABAC, ACL, tenant và đường cấp quyền không?
- Thuộc tính ABAC có kiểu, source và missing-data behavior?
- Có chỉ rõ PEP của API, worker, search, export và đường download?
- Documentation gate có chặn change nhạy cảm thiếu approval/test/evidence?
- Approval gắn với đúng candidate digest, base version và scope?
- Reviewer có authority và separation of duties hợp lệ?
- Exception có expiry và break-glass hậu kiểm?
- Có ghi sự khác biệt approved/published/activated?
- Audit có decision, operation outcome và correlation ID?
- Tài liệu được phân quyền, bảo vệ integrity và retention phù hợp?
- Có kiểm thử thiếu evidence, wrong tenant, revocation, concurrency và drift?
- Có đối chiếu docs với runtime, không coi ticket Done là quyền đã được thu hồi?

**Ghi nhớ:** **Documentation obligation là một kiểm soát quản trị có thể kiểm chứng, không phải việc điền biểu mẫu cho đủ.** Nghĩa vụ phải gắn với **subject – action – resource – context**, tenant, rule, owner, approval, version, test và audit evidence. Với thay đổi nhạy cảm, thiếu bằng chứng bắt buộc phải chặn workflow theo contract. Với runtime, obligation bắt buộc phải được thực thi hoặc bảo đảm một cách bền vững; tài liệu không thay thế phân quyền server-side. Hệ thống an toàn khi **policy được hiểu, được duyệt đúng nội dung, được thực thi đúng phiên bản và có bằng chứng để kiểm tra lại**.
