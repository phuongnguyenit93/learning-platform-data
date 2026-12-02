# Authorization policy owner: Xác định và vận hành trách nhiệm sở hữu chính sách phân quyền

## 1. Authorization policy owner là gì?

Trong chương **Governance** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, **authorization policy owner** là **cá nhân hoặc vai trò được chỉ định chịu trách nhiệm giải trình về mục đích, phạm vi, mức rủi ro, tính phù hợp và vòng đời của một chính sách phân quyền**. Người này không nhất thiết trực tiếp viết code, vận hành Policy Decision Point (PDP), cấp role cho từng user hay triển khai policy lên production; nhưng phải có thẩm quyền tổ chức để xác nhận chính sách phục vụ đúng nhu cầu nghiệp vụ và được quản trị theo quy trình.

Một chính sách thường biểu diễn quyết định:

~~~text
Subject + Action + Resource + Context
                  |
                  v
       Authorization policy (RBAC / ABAC / ACL)
                  |
                  v
           PDP: PERMIT / DENY / ...
                  |
                  v
        PEP: enforce scope & obligations
~~~

**Người sở hữu chính sách trả lời câu hỏi:** *Ai chịu trách nhiệm giải thích và phê duyệt ý nghĩa nghiệp vụ của các quyết định PERMIT/DENY, phạm vi đối tượng/tenant, điều kiện ngữ cảnh, ngoại lệ và mức rủi ro khi chính sách thay đổi?*

Ví dụ hệ thống SaaS quản lý báo cáo có rule cho role FinanceExporter xuất báo cáo ở department D1 với điều kiện đã hoàn thành step-up authentication. Một kỹ sư có thể triển khai rule dưới dạng TypeScript hoặc policy-as-code, nhưng **Finance Data Owner** phải xác nhận vì sao role đó được xuất, dữ liệu nào được phép đưa vào file, những ai chịu tác động và khi nào cần xem lại quyền. **Security Governance** kiểm tra guardrails và phân tách nhiệm vụ; **Platform/SRE** chịu trách nhiệm triển khai đúng bản đã duyệt; **Audit** ghi bằng chứng. Nếu không có policy owner, một lần thay đổi “cho dễ dùng” có thể mở rộng report:export sang toàn tenant mà không có người thực sự chịu trách nhiệm.

**Không nhầm policy owner với owner của một resource.** Người sở hữu chính sách **report-access** có thể là Data Governance Lead; owner của báo cáo R17 có thể là Alice; người quản trị hạ tầng có thể là Platform Operations. Ba vai trò này không tự động có cùng quyền.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **policy owner**, policy author, reviewer, approver, operator, risk owner và resource/data owner.
2. Thiết kế ma trận **RACI**, quyền hạn và **separation of duties (SoD)** để thay policy không trở thành tự cấp quyền.
3. Gắn policy owner với phạm vi nghiệp vụ, tenant, resource/action và mandatory platform guardrails.
4. Xây dựng **policy inventory/owner registry**, điều kiện chuyển giao, vòng review và xử lý orphan policy.
5. Quản trị toàn bộ chu kỳ **propose → impact analysis → approval → publish → monitor → review → retire**.
6. Định nghĩa audit evidence, tiêu chí kiểm thử, exception/risk acceptance và KPI/KRI để đo hiệu quả governance.
7. Thực hành YAML/SQL/TypeScript minh họa cho ownership metadata, publish gate và test truy cập.

## 2. Vì sao phân quyền cần người chịu trách nhiệm sở hữu?

Một hệ thống có thể có PDP tốt, RBAC/ABAC đầy đủ và audit nhưng vẫn mất kiểm soát nếu **không ai được giao quyền giải thích hoặc xem xét sự thay đổi của policy**.

| Tình huống | Khi không có policy owner rõ | Khi có owner và governance |
| --- | --- | --- |
| Thêm quyền export vào role Viewer | PR được merge vì test API xanh | Owner phân tích tác động dữ liệu và yêu cầu quyền phù hợp |
| Một policy DENY làm khóa tenant | Không ai biết nên rollback hay nới quyền | Owner phối hợp incident, đối chiếu revision và quy trình rollback |
| Team kỹ thuật đổi điều kiện ABAC | Thuộc tính thiếu được coi như public | Owner kiểm tra semantics/nguồn dữ liệu và case UNKNOWN |
| Tenant muốn override platform deny | Người vận hành thêm exception tùy ý | Owner chỉ phê duyệt trong phạm vi được ủy quyền; platform guardrail bất biến |
| Role cũ không còn dùng | Tồn đọng Permit rộng nhiều năm | Owner review định kỳ và deprecate/remove qua bằng chứng |
| Chủ dự án nghỉ việc | Policy không ai nhận trách nhiệm | Registry cảnh báo owner vắng mặt; có successor và transfer workflow |
| Audit phát hiện quyền quá mức | Không rõ ai chấp nhận rủi ro | Có người chịu trách nhiệm xử lý, phê duyệt ngoại lệ theo thẩm quyền |

**Governance không có nghĩa mọi thay đổi nhỏ đều phải chờ một hội đồng lớn.** Đó là cách **đặt trách nhiệm đúng vào người có thẩm quyền**, phân loại rủi ro để chọn mức kiểm soát tương xứng và lưu được bằng chứng.

### Hai loại thất bại cần theo dõi

**Over-permission:** Quyền được cấp rộng hơn ý định. Ví dụ role Analyst được report:export hoặc TenantAdmin cấp GlobalOwner.

**Under-permission:** Policy vô tình DENY tác vụ hợp lệ, gây outage hoặc buộc nhân viên tìm đường bypass. Owner phải cân bằng **least privilege** với tính đúng nghiệp vụ/availability, không chỉ tối đa hóa số DENY.

Một owner giỏi không chỉ hỏi “test có pass không?” mà hỏi “đang bảo vệ quyết định nghiệp vụ nào, ai có thể bị ảnh hưởng và bằng chứng nào chứng minh bản thay đổi đúng?”.

## 3. Các thuật ngữ dễ bị nhầm lẫn

| Vai trò | Trách nhiệm chính | Không mặc nhiên có quyền |
| --- | --- | --- |
| **Policy owner** | Chịu trách nhiệm giải trình về ý nghĩa, scope, mức rủi ro và review của policy | Tự viết/deploy/sửa policy không qua gate |
| **Policy author/maintainer** | Soạn rule, sửa policy-as-code, unit tests, tài liệu | Tự phê duyệt nội dung mình soạn |
| **Business/data owner** | Quyết định nhu cầu sử dụng và phân loại dữ liệu/nghiệp vụ | Cấp platform-wide admin policy |
| **Resource owner** | Chịu trách nhiệm object cụ thể; có thể cấp ACL nếu policy cho phép | Thay rule mandatory hoặc vượt tenant |
| **Technical service owner** | Chịu trách nhiệm hệ thống PDP/PEP, availability, release | Đơn phương mở rộng business permission |
| **Security reviewer** | Đánh giá threat model, least privilege, SoD, guardrail | Nhận thay trách nhiệm business owner |
| **Policy approver** | Ra quyết định phê duyệt theo thẩm quyền và quorum | Quyết định ngoài scope được ủy quyền |
| **Policy deployer/operator** | Deploy artifact đã duyệt, rollback đúng quy trình | Thay nội dung sau approval rồi publish |
| **Risk owner** | Có thẩm quyền chấp nhận residual risk theo risk framework | Tạo ngoại lệ trái control không được ủy quyền |
| **Tenant administrator** | Quản trị role/grants thuộc tenant được cấp | Override platform tenant-isolation guardrail |
| **Auditor** | Kiểm tra bằng chứng và hiệu quả kiểm soát | Tự sửa log hoặc tự phê duyệt thay đổi |
| **PDP** | Máy/engine đưa ra quyết định authorization | Là người chịu trách nhiệm nghiệp vụ |
| **PEP** | Lớp chặn hoặc thực thi kết quả authorization | Quyết định thay owner ý nghĩa chính sách |

Trong tổ chức nhỏ, một người có thể kiêm nhiều vai trò quản lý; tuy nhiên **các hành động xung đột** phải được tách khi rủi ro yêu cầu. Có thể phân công *cùng team* vừa duy trì code vừa chịu trách nhiệm nghiệp vụ, nhưng thao tác thay policy mở quyền không được mặc nhiên **tự soạn → tự duyệt → tự deploy**.

### Ownership khác authority

- **Ownership metadata:** Ai chịu trách nhiệm và phải được thông báo/review.
- **Approval authority:** Ai **được quyền phê duyệt** loại thay đổi cụ thể.
- **Execution permission:** Ai được gọi action như policy:update hoặc policy:publish trên API.
- **Risk acceptance:** Ai có quyền chấp nhận ngoại lệ sau đánh giá rủi ro.

**Một trường ownerId không tự tạo quyền policy:publish.** Hệ thống phải ánh xạ owner trong registry tin cậy tới grant/authority đã được kiểm chứng; riêng self-approval và high-risk policy có thể vẫn bị cấm.

## 4. Policy owner chịu trách nhiệm về những quyết định nào?

Phạm vi tối thiểu của policy owner gồm:

1. **Mục đích chính sách:** Vì sao tồn tại rule; bảo vệ nghiệp vụ, dữ liệu hoặc rủi ro nào.
2. **Đối tượng/tenant:** Policy dùng cho platform, tenant nào, application nào, environment nào và loại resource nào.
3. **Chủ thể và hành động:** Những role, group, subject attributes, service principals và actions được phép/không được phép.
4. **Điều kiện và nghĩa vụ:** ABAC classification, state, time, device posture, step-up, approval, audit, data scope.
5. **Chất lượng nguồn thuộc tính:** Role, owner/ACL, department, tenant membership, clearance được lấy từ authority nào; UNKNOWN được xử lý ra sao.
6. **Risk classification:** Tác động của mở rộng quyền, thao tác admin, dữ liệu nhạy cảm, khả năng lộ xuyên tenant.
7. **Version và tương thích:** Policy revision đang có hiệu lực, lịch sử thay đổi, kế hoạch rollback và tác động business.
8. **Kiểm thử:** Positive/negative cases, test ranh giới tenant/object/action, data filtering và lỗi fail-closed.
9. **Chu kỳ review:** Khi nào phải re-certify, ai cung cấp evidence, điều kiện retire.
10. **Phản ứng sự cố:** Ai phân tích policy gây lỗ hổng/outage, quyết định phục hồi theo quy trình đã phê duyệt.

Owner **không** được tùy ý xác nhận “rule cần thiết” nếu nó phá một **mandatory guardrail**. Ví dụ chủ sở hữu policy của tenant A không thể cho user tenant A đọc object tenant B chỉ vì “cần hỗ trợ khách hàng” nếu không có cơ chế cross-tenant ủy quyền được platform kiểm soát.

### Policy intent khác implementation

**Policy intent** (nghiệp vụ):

> FinanceExporter được xuất báo cáo thuộc tenant hiện hành, trong những phòng ban được cấp, khi ACL cho phép và step-up còn hiệu lực. Không xuất dữ liệu classified restricted nếu chưa có approval tương ứng.

**Policy implementation** (kỹ thuật):

~~~text
PERMIT report:export
IF subject.role includes FinanceExporter
AND subject.tenantId = resource.tenantId
AND aclAllows(subject, resource, report:export)
AND resource.department in subject.allowedDepartments
AND stepUpProof is valid for this operation
AND restrictedApprovalRequirement is satisfied
ELSE DENY / INDETERMINATE per semantics
~~~

Owner chịu trách nhiệm **phê duyệt ý nghĩa và trường hợp mong muốn**; tác giả chính sách chịu trách nhiệm biểu diễn chính xác; security reviewer và test gate kiểm chứng các đường vượt quyền.

## 5. RACI: Ai làm gì trong vòng đời policy?

RACI là công cụ mô tả:

- **R — Responsible:** Người thực hiện công việc.
- **A — Accountable:** Người chịu trách nhiệm giải trình và quyết định cuối cùng trong phạm vi công việc.
- **C — Consulted:** Người có chuyên môn cần tham vấn trước quyết định.
- **I — Informed:** Người cần nhận thông tin.

Một ví dụ phân công cho policy **report-export**:

| Hoạt động | Business policy owner | Policy engineering | Security governance | Platform/SRE | Audit/Risk |
| --- | --- | --- | --- | --- | --- |
| Xác định intent và dữ liệu được phép | **A/R** | C | C | I | C |
| Soạn policy-as-code và unit tests | A | **R** | C | C | I |
| Phân tích semantic diff/rủi ro | **A** | R | **R** | C | C |
| Phê duyệt thay đổi policy thông thường | **A** | I | C | I | I |
| Phê duyệt ngoại lệ high-risk | R/C | C | R | I | **A** theo thẩm quyền |
| Triển khai artifact đã duyệt | I | C | I | **A/R** | I |
| Monitoring và xử lý lỗi triển khai | C | R | C | **A/R** | I |
| Review định kỳ và retire | **A/R** | R | C | C | C |
| Kiểm toán độc lập | C | I | C | I | **A/R** |

Đây là **mẫu tham khảo**, không phải một sơ đồ thẩm quyền bắt buộc. Tổ chức phải quy định **một A rõ cho từng quyết định**, tránh đồng thời hai người tưởng người kia đã phê duyệt. Một hoạt động có thể có nhiều R/C nhưng khi có high-risk approval, **quorum** có thể cần nhiều approver độc lập và phải biểu diễn bằng approval policy riêng, không làm mờ RACI.

### Ví dụ phân tách nhiệm vụ

~~~text
PolicyAuthor != RequiredIndependentApprover
CandidatePublisher != CandidateAuthor nếu policy rủi ro cao
IncidentRiskAcceptor có quyền riêng với Publish
TenantPolicyOwner không là PlatformGuardrailOwner
Auditor không tự sửa/duyệt evidence do mình kiểm toán
~~~

**Phân tách theo danh tính người thật khi cần**, không chỉ khác username hoặc service account. Một người dùng hai account author và approver vẫn là self-approval nếu tổ chức cấm tự duyệt.

## 6. Mô hình sở hữu theo policy domain và mức rủi ro

Không nên coi toàn bộ policy thuộc duy nhất “team Security”. Nhiều loại chính sách có business owner khác nhau.

| Policy domain | Owner có thể phù hợp | Thẩm quyền và guardrail |
| --- | --- | --- |
| Report read/export | Business data owner hoặc reporting product owner | Row/field scope, classification và export approval |
| Billing/invoice | Finance process owner | SoD thanh toán, trạng thái hóa đơn, tenant |
| User role grants | Identity/governance owner | Grantable roles, privilege escalation, SoD |
| Tenant isolation | Platform security owner | Mandatory cross-tenant deny, exceptions cực hẹp |
| Resource ACL sharing | Feature/data policy owner | Resource owner chỉ được cấp trong phạm vi được ủy quyền |
| API/service-to-service | Service/security owner | Workload identity, audience, delegation, least privilege |
| High-risk admin | Security governance/risk owner | Step-up, approval, audit và time-of-use controls |
| Emergency/break-glass | Security operations + risk authority | TTL, scope, custody, audit và hậu kiểm |
| Storage/cloud access | Infrastructure security owner | IAM/bucket/key policy; không thay object-level app authz |
| Audit access | Compliance/security governance owner | Read audit theo tenant, retention, tamper resistance |

### Một owner cấp domain và owner cấp rule?

Có thể có **policy family owner** (chịu trách nhiệm toàn bộ domain), và **policy rule steward** (phụ trách một nhóm rule). Nhưng registry phải thể hiện đường trách nhiệm rõ; nếu rule mới được thêm vào một family, không tự tạo “mồ côi” vì owner rule để trống.

### Tách business policy và platform guardrails

Ví dụ:

~~~text
Platform policy:
  DENY access to another tenant without scoped platform authority

Tenant A policy:
  PERMIT Analyst read a report if granted object ACL
  PERMIT FinanceExporter export only allowed departments with step-up

Effective result:
  Tenant-local PERMIT cannot override platform mandatory DENY
~~~

Tenant owner có thể đề xuất điều kiện nghiệp vụ bên trong tenant A, **không được sửa hoặc bypass tenant-isolation rule**. Khi có nhu cầu hỗ trợ xuyên tenant, platform owner/security owner cần đánh giá một grant/action riêng với audit, TTL và approval.

## 7. Cấu trúc danh mục chính sách (policy inventory)

Policy owner không thể kiểm soát tài sản mà họ **không biết tồn tại**. Một **policy inventory** nên là nguồn dữ liệu quản trị đáng tin cậy, gắn mỗi policy đang có hiệu lực với người chịu trách nhiệm.

### Những trường cần lưu

| Nhóm thông tin | Trường gợi ý | Lý do |
| --- | --- | --- |
| Định danh | policyId, familyId, description, status | Không nhầm policy cùng tên |
| Chủ sở hữu | ownerPrincipalId/ownerTeamId, ownerScope, backupOwner | Xác định trách nhiệm, người thay thế |
| Nghiệp vụ | businessPurpose, dataCategory, policyIntent | Tránh rule không có lý do |
| Phạm vi | product, service, environment, tenantScope, resourceTypes | Chặn owner lạm quyền ngoài scope |
| Quyền | actions, subjectCategories, applicablePolicyDomain | Biết phạm vi ảnh hưởng |
| Kỹ thuật | artifactDigest, revision, PDP/PEP deployment targets | Truy vết bản thực tế |
| Thuộc tính | attributeSources, requiredConsistency, unknownHandling | Kiểm soát PIP/ABAC |
| Kiểm soát | riskTier, mandatoryGuardrails, obligations | Review tương xứng |
| Lifecycle | createdAt, lastReviewedAt, nextReviewAt, successor | Tránh ownership stale |
| Bằng chứng | approvalRefs, testEvidence, deploymentRefs, auditRefs | Chứng minh quy trình |
| Ngoại lệ | exceptionRefs, expiry, acceptedResidualRisk | Không để exception vô thời hạn |

Một inventory **không nên chứa raw tokens, session secrets hoặc dữ liệu khách hàng**. Metadata quản trị có thể nhạy cảm nên được phân quyền truy cập, lưu audit và version riêng.

### Ví dụ YAML minh họa

~~~yaml
policyId: reports/report-export
menuContext: governance-example
policyFamily: reports
businessPurpose: Restricted report export for approved finance users
scope:
  service: reporting-api
  environment: production
  tenantMode: tenant-scoped
  resources: [report, export-job]
  actions: [report:export, export:download]
owner:
  accountableTeamId: finance-data-governance
  primaryPrincipalId: user-owner-17
  backupPrincipalId: user-owner-18
  ownerAuthorityScope: report-export-business-rules
security:
  riskTier: HIGH
  mandatoryGuardrails:
    - cross-tenant-default-deny
    - deny-on-indeterminate
    - export-step-up
  attributeSources:
    - trusted-role-store
    - report-acl-store
    - report-classification-store
policyArtifact:
  revision: 12
  digest: sha256:illustrative-digest
review:
  lastReviewedAt: 2026-11-01T00:00:00Z
  nextReviewAt: 2027-02-01T00:00:00Z
  evidenceRef: review-2026-11
state: ACTIVE
~~~

**Đây là cấu trúc dữ liệu ví dụ**, không phải định dạng cấu hình sẵn có của một policy engine. Trường **owner** phải được cập nhật qua governance API/registry được bảo vệ; một tác giả policy không được tự sửa primaryPrincipalId trong candidate rồi coi mình là approver hợp lệ.

## 8. Nguồn thẩm quyền cho owner và ranh giới tin cậy

Ownership metadata là **authorization-relevant data**: nếu hệ thống dùng owner để chọn người duyệt, ai sửa được owner có thể gián tiếp sửa quyền publish.

~~~mermaid
flowchart TD
    A[Author proposes policy revision] --> B[Candidate artifact and diff]
    B --> C[Governance service: trusted owner registry]
    C --> D[Resolve active owner + approval authority]
    D --> E[Risk/SoD/quorum evaluation]
    E --> F{Valid independent approvals for this digest?}
    F -- No --> G[BLOCK / record reason]
    F -- Yes --> H[Publish gate / version CAS]
    H --> I[Activation and PDP/PEP rollout]
    I --> J[Audit, review, monitoring]
~~~

### Nguồn tin cậy nên được tách

- **Policy candidate:** Nội dung rule mà author đề xuất. Đây là dữ liệu cần review, **không phải thẩm quyền xác định owner của chính nó**.
- **Owner registry:** Danh tính/đơn vị được gán trách nhiệm, phạm vi và trạng thái; chỉ thay qua quyền governance riêng.
- **Identity directory:** Xác minh principal/team membership, trạng thái làm việc và delegation.
- **Approval authority:** Quy định ai được duyệt loại thay đổi này, bao nhiêu người và SoD ra sao.
- **Artifact store:** Bản policy bất biến được ký/định danh digest để approvals gắn đúng nội dung.
- **Runtime binding:** Bản active revision thực tế; có thể khác candidate hoặc desired version trong lúc rollout.

### Những field không được tin do client tự gửi

~~~json
{
  "policyId": "platform/tenant-guardrail",
  "candidateRevision": 18,
  "requestedBy": "alice",
  "ownerId": "alice",
  "approved": true,
  "riskTier": "LOW"
}
~~~

Kẻ có quyền đề xuất policy không được tự chọn **ownerId, riskTier và approved** để hạ cấp yêu cầu xét duyệt. Backend phải lấy owner và risk classification có thẩm quyền, tính lại điều kiện approval và đánh giá từng bước với danh tính phiên thực.

**Thiết kế an toàn:** Quyền **policy:edit**, **governance:assign-owner**, **policy:approve**, **policy:publish** và **risk:accept-exception** là các hành động độc lập với scope riêng. Không coi “người có quyền sửa policy” tự động được đổi owner.

## 9. Vòng đời policy và điểm kiểm soát của owner

Authorization policy có thể thay đổi cùng yêu cầu kinh doanh, mô hình dữ liệu, tài khoản dịch vụ, tenant structure và hệ thống vận hành. Owner cần theo dõi **toàn bộ vòng đời**, không chỉ lần duyệt ban đầu.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT: New policy intent
    DRAFT --> REVIEW_REQUESTED: Proposed immutable candidate
    REVIEW_REQUESTED --> CHANGES_REQUESTED: Missing evidence / risk
    CHANGES_REQUESTED --> DRAFT: Revise
    REVIEW_REQUESTED --> APPROVED: Valid owner + independent approvals
    APPROVED --> STAGED: CI/tests + deployment readiness
    STAGED --> ACTIVE: Authorized publish/activate
    ACTIVE --> UNDER_REVIEW: Review due or risk trigger
    UNDER_REVIEW --> ACTIVE: Re-certified
    UNDER_REVIEW --> SUPERSEDED: Replace with new approved revision
    ACTIVE --> SUSPENDED: Incident containment
    SUSPENDED --> ACTIVE: Authorized restore
    SUPERSEDED --> RETIRED: No active binding/dependency
    RETIRED --> [*]
~~~

**Mô hình này mô tả policy family/revision ở mức khái niệm.** Một revision đã SUPERSEDED có thể vẫn tồn tại bất biến để audit/rollback; không có nghĩa hệ thống được phép tự kích hoạt lại mà không review. Những state transitions thực tế phải được ghi rõ và được API kiểm soát.

### Owner phải cung cấp quyết định ở mỗi cổng

| Giai đoạn | Bằng chứng tối thiểu cần có |
| --- | --- |
| Đề xuất | Business purpose, actor/action/resource/tenant scope, owner và affected parties |
| Phân tích | Semantic diff, risk tier, ABAC source/freshness, negative cases |
| Review | Owner attestation, security review theo risk, affected service owner consultation |
| Approve | Authority, quorum, SoD, scope, candidate digest, test evidence |
| Publish | Exact approved artifact, baseRevision/version check, environment và rollback plan |
| Operate | Actual PDP/PEP version, deny/permit anomalies, policy violation alerts, audit |
| Re-certify | Vẫn cần policy? Rule có phù hợp dữ liệu hiện tại không? Exceptions/owners có quá hạn? |
| Retire | Xác nhận không còn binding/job/cache dependency, thu hồi grants, giữ audit |

**Owner phê duyệt ý nghĩa/khả năng chấp nhận rủi ro trong thẩm quyền; publish là hành động khác.** Một policy có owner ký nhận nhưng không qua CI/SoD/publish gate vẫn không được tự động triển khai.

### Lần publish đầu và lần sửa tiếp theo

Một policy mới cần chốt **scope và ownership** ngay từ lúc onboarding. Một revision mới phải đối chiếu với **active policy cùng phiên bản gốc** để phát hiện mở rộng quyền. Không được “reset” lịch sử review bằng cách đổi policyId và coi đây là policy hoàn toàn mới nếu semantics thực tế thay thế rule cũ.

## 10. Phân công owner ban đầu: Ai có quyền nhận trách nhiệm?

Có ba câu hỏi cần trả lời:

1. **Ai hiểu dữ liệu/nghiệp vụ và tác động của policy?** Người này phù hợp làm business owner.
2. **Ai có thẩm quyền tổ chức đối với phạm vi đó?** Ví dụ Finance Data Lead quản trị tài chính tenant A nhưng không quản trị toàn platform.
3. **Ai sẽ duy trì được trách nhiệm theo thời gian?** Cần backup/successor và cơ chế xác minh người này còn hoạt động.

### Quy trình onboarding policy owner

1. Người đề xuất cung cấp policy intent, resource/action scope, data classification và risk tier dự kiến.
2. Governance service xác định owner domain từ **registry cấu hình đáng tin**; không dựa vào ownerId tự khai trong candidate.
3. Kiểm tra owner được phân công đang active, thuộc tổ chức phù hợp và không có conflict of interest bị cấm.
4. Owner chấp nhận assignment, nhận tài liệu trách nhiệm, lịch review, nhóm tham vấn và cơ chế escalation.
5. Security governance phê duyệt mô hình ownership đối với policy high-risk/guardrail.
6. Ghi assignment revision, người phê duyệt, effectiveFrom, scope, lý do và audit.
7. Policy mới chỉ được đi vào cổng review/publish khi trạng thái ownership đáp ứng yêu cầu.

### Trách nhiệm cá nhân và team

Gắn owner vào **team** giúp tránh mất trách nhiệm khi một người rời công ty. Tuy nhiên chỉ ownerTeamId mà không có **người đại diện active** có thể khiến approval bị gửi vào một hàng đợi không ai nhận. Mô hình tốt thường có:

~~~text
Accountable business team
  ├── Primary human steward
  ├── Backup human steward
  ├── Independent approver pool
  └── Escalation authority
~~~

Danh tính/phê duyệt phải được xác minh ở thời điểm hành động; danh sách trên không có nghĩa primary/backup được thay thế mọi loại approval khi vi phạm SoD.

### Policy owner khác resource owner

Với một chính sách cho phép **resource owner share document**, owner chính sách xác định giới hạn chia sẻ: được share nội bộ tenant, trong thời hạn và classification nào; **resource owner** có thể cấp grant cho một document cụ thể theo những giới hạn này. Resource owner không được tự viết rule cho phép sharing public toàn bộ tài liệu restricted.

## 11. Đổi chủ sở hữu: Transfer ownership không phải đổi một trường tự do

Chuyển ownership có thể xảy ra khi cơ cấu tổ chức thay đổi, một nhóm tiếp quản sản phẩm, nhân sự nghỉ việc hoặc policy được tách/merge. Nếu chỉ PATCH ownerId không kiểm soát, kẻ có quyền sửa metadata có thể **đổi owner thành chính mình** để tự duyệt thay đổi.

### Mô hình chuyển giao có kiểm soát

~~~mermaid
sequenceDiagram
    participant R as Requester
    participant G as Governance registry
    participant O as Current owner
    participant N as Proposed owner
    participant S as Independent authority

    R->>G: Propose transfer with policyId, target, reason
    G->>G: Check requester's transfer permission
    G->>O: Notify / request acknowledgment as required
    G->>N: Verify eligibility + acceptance
    G->>S: Additional approval for risk/scope
    S-->>G: Signed approval for transfer revision
    G->>G: CAS ownershipRevision, commit audit
    G-->>R: Transfer accepted, effective owner changed
~~~

### Những điều kiện cần kiểm tra

- **Source authority:** Requester có quyền governance:transfer-owner với đúng policy scope.
- **Target eligibility:** Proposed owner thuộc đơn vị có thẩm quyền, còn active và hiểu policy/risk.
- **Independent control:** Transfer high-risk không thể do current owner hoặc new owner tự duyệt mọi bước nếu SoD yêu cầu.
- **Revision binding:** Approval gắn với policy ID, owner cũ, owner mới, scope, ownershipRevision và expiry.
- **Atomic update:** Không để song song hai transfer cùng từ owner A ghi đè nhau; dùng CAS/transaction.
- **In-flight approvals:** Approval của owner cũ có còn hợp lệ không sau transfer? Quy định **phải rõ**; thường cần re-evaluate pending review.
- **Evidence:** Audit actor, old/new owner, approvers, reason, timestamp, transfer ID, outcome.

### Những tình huống biên

**Owner không còn làm việc:** Không bắt buộc owner cũ phải tự xác nhận nếu đã mất truy cập; cần emergency transfer qua thẩm quyền thay thế (quản lý, governance team), có audit và review độc lập.

**Team merge:** Policy family có thể chuyển chủ nhưng scope platform/tenant không tự được mở rộng. Nếu policy intent thay đổi, cần review semantics như policy change.

**Owner tự chuyển cho account phụ:** Nếu cùng người thật hoặc team nằm ngoài scope, phải bị chặn theo separation-of-duties policy.

**Owner nằm trong candidate artifact:** Sửa file policy không tự đổi governance owner đang có hiệu lực; chỉ workflow transfer trong registry mới có quyền đó.

## 12. Separation of duties: Owner không được trở thành điểm leo thang quyền

Một chính sách mở rộng quyền nếu được phép tự soạn, tự duyệt, tự publish có thể trở thành đường **authorization bypass**.

### Các tổ hợp cần bảo vệ

| Tổ hợp | Rủi ro | Kiểm soát |
| --- | --- | --- |
| Author + sole approver | Người viết tự hợp thức hóa mở quyền | Independent approval theo human identity |
| Owner + risk acceptor | Owner tự chấp nhận residual risk quá thẩm quyền | Risk authority riêng cho high-risk |
| Owner + owner registry admin | Tự chuyển ownership để thay approval path | Transfer workflow có độc lập |
| Owner + service deployer | Duyệt và triển khai nội dung khác digest | Immutable artifact + publish gate |
| Tenant owner + platform policy editor | Tenant tự phá tenant isolation guardrail | Phân quyền registry, guardrail authority |
| Auditor + audit writer/deleter | Bằng chứng bị sửa hoặc tự xác nhận | Append-only/protected logs và independent review |
| Role-grant requester + approver | Tự nâng thành Tenant/Global Admin | SoD role-grant, step-up và grantable-role matrix |

**SoD không đồng nghĩa tách mọi thao tác ở mức tuyệt đối.** Với thay đổi **rủi ro thấp, không mở rộng quyền**, tổ chức có thể cho một nhóm owner đã được ủy quyền duyệt theo rule đơn giản. Với **mở rộng quyền dữ liệu, superuser, cross-tenant, policy engine, approval policy hoặc audit controls**, phải có quorum/independent review mạnh hơn.

### Kiểm tra self-approval qua danh tính thật

~~~text
requesterAccount = alice-author
approverAccount  = alice-reviewer
humanIdentity(requesterAccount) = same Alice

=> Self-approval nếu policy yêu cầu độc lập theo con người.
~~~

Không chỉ so sánh string user IDs. Quy tắc thực tế có thể kiểm tra nhóm quản trị, management chain, service account delegation hoặc các dấu hiệu conflict of interest phù hợp, nhưng phải bảo vệ privacy và tránh tự phát minh quyền đánh giá từ dữ liệu không đáng tin.

### Quorum theo cấp rủi ro

Ví dụ:

| Risk tier của thay đổi | Phê duyệt tối thiểu tham khảo | Trường hợp cần chặn |
| --- | --- | --- |
| LOW | Owner hoặc delegated owner theo scope | Missing owner/invalid artifact |
| MEDIUM | Policy owner + technical reviewer | Author tự đóng cả hai vai trò khi cấm |
| HIGH | Business owner + independent security approver | Không đủ distinct approvers |
| CRITICAL | Business owner + security/risk authority + platform owner | Mở platform guardrail, bypass dual control |

Bảng chỉ là **risk-based approval design minh họa**. Quy mô/định nghĩa risk tier do tổ chức quyết định; cần rõ thẩm quyền khi owner vắng mặt, quorum không đạt hoặc có emergency.

## 13. Policy change request: Owner cần nhận những bằng chứng gì?

Một request sửa policy cần nhiều hơn diff code. Một biểu mẫu có thể ngắn nhưng phải đủ **dữ kiện để quyết định có ý nghĩa**:

~~~yaml
changeId: pc-204
policyId: reports/report-export
baseRevision: 12
candidateRevision: 13
candidateDigest: sha256:illustrative-candidate
requestedBy: engineer-42
businessJustification: Add D2 export for approved finance reviewers
scope:
  service: reporting-api
  environment: production
  tenantMode: tenant-scoped
  actions: [report:export]
  resourceClassification: restricted
semanticDiff:
  changedDecisions: 120
  newlyPermitted: 80
  newlyDenied: 40
  scopeExpanded: true
riskAssessment:
  declaredTier: HIGH
  requiredReviewers: [business-owner, security-approver]
evidence:
  policyTestSuite: authz-tests-run-915
  crossTenantNegativeTest: PASS
  rowFieldScopeTest: PASS
  stepUpTest: PASS
  rollbackPlanRef: rb-204
status: REVIEW_REQUESTED
~~~

**Đây là hồ sơ ví dụ**, không phải dữ liệu tự chứng minh đúng. Governance gateway phải **tái tính risk tier từ policy authoritative**, xác minh CI evidence/artifact digest và kết quả semantic diff. Candidate author không được đặt HIGH thành LOW hay sửa changedDecisions=0 để bỏ security review.

### Checklist của owner khi xem một PR policy

1. Có **lý do nghiệp vụ** cụ thể hay chỉ “frontend cần nút này hoạt động”?
2. Chủ thể nào được **PERMIT mới**, role nào mất quyền, tài nguyên/tenant nào thay đổi?
3. Có nới **action** (view → export/share/delete/grant), **data scope** (D1 → toàn bộ) hoặc **obligation** (bỏ step-up/audit) không?
4. Điều kiện ABAC mới dùng nguồn thuộc tính **đáng tin**? UNKNOWN/timeout có fail closed?
5. Tenant-local rule có chạm platform guardrail không?
6. Có làm PDP/PEP/query layer khác nhau về policy version/filters?
7. Có bằng chứng **negative tests** và test cả export/bulk/job/search không?
8. Nếu gây outage, có rollback target an toàn, versioning và monitoring không?
9. Approval đã gắn với **exact digest + scope + environment + test evidence**?
10. Có còn nằm trong thẩm quyền của người review? Nếu không, phải chuyển lên owner/risk authority phù hợp.

### Không biến duyệt policy thành check-box

Approval “LGTM” trên một PR chứa thay đổi role mapping chung không đủ chứng minh owner đã xem **impact lên effective permissions**. Với policy ảnh hưởng data access, nên hiển thị bảng **before/after**, scope/obligation diffs và những ca cấp quyền mới, ở dạng đủ dễ hiểu cho business owner.

## 14. Semantic diff và mô hình rủi ro của thay đổi

Thay policy không chỉ làm thay văn bản. Một dòng JSON hay DSL có thể ảnh hưởng hàng nghìn quyết định.

### So sánh quyết định trước và sau

| Policy cũ | Policy mới | Tín hiệu | Điều owner cần đánh giá |
| --- | --- | --- | --- |
| DENY | PERMIT | **Privilege expansion** | Quyền mới có chính đáng và trong scope không? |
| PERMIT | DENY | Restriction | Chặn đúng rủi ro hay làm hỏng nghiệp vụ? |
| PERMIT D1 | PERMIT D1+D2 | **Data scope expansion** | Có lộ dữ liệu D2? |
| PERMIT + STEP_UP | PERMIT không STEP_UP | **Obligation removal** | Bỏ kiểm soát high-risk có được phép? |
| DENY tenant B | PERMIT tenant B | **Cross-tenant expansion** | Bị guardrail cấm hay có exception hợp lệ? |
| INDETERMINATE | PERMIT | Potential fail-open | Có mất kiểm tra thuộc tính không? |
| PERMIT | PERMIT nhưng reason/policy khác | Cần xem xét | Có thay đổi audit/scope/expiry không? |

**Cùng decision PERMIT chưa chắc cùng quyền.** Scope rows/fields, resource versions, expiry, mandatory audit, step-up và data classification có thể thay đổi. Semantic diff nên xét **effective outcome**, không chỉ PERMIT/DENY.

### Rủi ro theo tác động

Có thể xét:

- **Sensitivity:** Public, internal, restricted, regulated data.
- **Blast radius:** Một user/object, một tenant, tất cả tenants/platform.
- **Action severity:** Read so với export, delete, grant role, policy management.
- **Exploitation path:** Direct API, worker, cloud credential, cross-account, signed URL.
- **Control changes:** Bỏ MFA, approval, SoD, audit, rate limiting hoặc freshness.
- **Reversibility:** Quyền lộ dữ liệu đã tải **không thể hoàn tác** bằng rollback.

**Không để author tự quyết định riskTier khi có động cơ giảm gate.** Có thể cho author cung cấp assessment, nhưng final tier do rule/authority tin cậy xác định; nếu cần override phải ghi lý do và approver thẩm quyền.

### Test oracle không được tạo từ implementation hiện tại

Nếu policy trước đã có lỗ hổng, “golden test chạy như cũ” chỉ bảo vệ bug. Owner phải dựa vào **security invariants và business intent đã duyệt**, đặc biệt default deny, tenant isolation, object ACL và least privilege, rồi yêu cầu regression test cho bug mới.

## 15. Phê duyệt phải gắn artifact bất biến và đủ ngữ cảnh

Một approval không phải quyền trừu tượng “bản policy này tôi đồng ý” vô thời hạn. Nó phải ràng buộc một đối tượng cụ thể:

~~~text
ApprovalBinding:
  policyId
  candidateRevision
  candidateDigest
  baseRevision
  environment
  tenant/resource/action scope
  riskTier and mandatory obligations
  testEvidenceDigest / CI run reference
  approvalAuthorityRevision
  ownershipRevision
  approver identity + independence
  issuedAt and expiresAt
~~~

### Vì sao cần candidate digest?

Giả sử owner duyệt rule:

~~~text
PERMIT report:export for FinanceExporter on own tenant and D1.
~~~

Sau approval, author sửa nội dung thành:

~~~text
PERMIT report:export for any authenticated user on all tenants.
~~~

Nếu publish gate chỉ thấy approvalStatus=APPROVED và policyId trùng, nội dung nguy hiểm có thể được triển khai. Cần:

1. Canonical artifact/digest được tính ở trusted builder từ **nội dung đúng engine sử dụng**.
2. Approval gắn chính digest và revision, không gắn một tên branch có thể thay đổi.
3. Bất kỳ thay đổi content/target/scope hay test evidence bắt buộc đều **invalidate approval cũ**.
4. Publisher tải lại artifact và so digest; kiểm tra current owner/authority revision, version CAS.
5. Duy trì audit trail approval, artifact, rollout và outcome.

**Digest không thay authentication.** Người ký approval phải được xác minh danh tính, authority/scope và SoD, và digest canonicalization phải phản ánh đúng semantics của policy đã biên dịch.

### Ownership thay đổi trong lúc chờ duyệt

Nếu candidate được owner A duyệt, sau đó ownership chuyển sang owner B, publish gate phải theo **policy ownershipRevision**: có thể đòi approval lại, escalation hoặc chấp nhận theo quy tắc chuyển giao đã định. Không mặc định dùng approval cũ mãi vì đã có chữ ký. Đường đi an toàn hơn cho high-risk change là **invalidate/revalidate** khi ownership revision thay đổi.

## 16. Chính sách review định kỳ, recertification và chứng thực owner

Một policy đang hoạt động không nên bị bỏ quên sau lần publish đầu tiên. Role, nhóm người dùng, nguồn thuộc tính, tenant contract, dịch vụ PEP và pháp lý có thể đổi mà policy không đổi một dòng.

### Những điểm review phải trả lời

- **Nhu cầu tồn tại:** Policy này còn phục vụ chức năng hiện hành hay đã stale?
- **Owner validity:** Owner/backup còn active, có đúng authority và có successor?
- **Effective permissions:** Role nào đang được cấp quyền; có Permit bất thường hoặc unused grants?
- **Data classification:** Tài nguyên đã thay độ nhạy hoặc data residency constraints chưa?
- **Tenant boundaries:** Đã thêm tenant sharing, platform support, delegation hoặc cross-tenant exception?
- **ABAC sources:** Attribute provider có còn đáng tin, version/freshness/UNKNOWN semantics đúng?
- **PEP coverage:** API, GraphQL, list/search, exports, background worker, repository có enforce giống nhau?
- **Obligations:** Step-up, approval, SoD và audit đang hoạt động?
- **Incident history:** Có bypass, false DENY, missed audit hoặc revocation lag?
- **Exceptions:** Có ngoại lệ sắp hết hạn hoặc risk acceptance cần review lại?
- **Lifecycle:** Có thể retire/simplify rule hoặc giảm quyền không?

### Trigger-driven review và periodic review

Review không chỉ dựa vào lịch:

| Trigger | Hành động owner |
| --- | --- |
| Đến nextReviewAt | Re-certify intent, owner, quyền và evidence |
| Chuyển sản phẩm/tenant model | Review scope, platform/tenant ownership |
| Thay classification hoặc nguồn ABAC | Reassess data/attribute trust |
| Đổi policy engine/combining algorithm | Review semantics và negative tests |
| Owner/backup nghỉ hoặc chuyển team | Transfer ownership theo workflow |
| Incident hoặc security finding | Root-cause review, ưu tiên update/exception |
| Thay IDP/session/caching strategy | Review token revocation và effective access |
| Policy diff nới quyền mạnh | On-demand high-risk review trước publish |

**Review overdue không tự động đồng nghĩa xóa policy đang phục vụ sản phẩm**, vì có thể gây outage. Cần trạng thái cảnh báo, hạn khắc phục, owner escalation và phương án hạn chế/đóng quyền tùy mức rủi ro, được duyệt trong governance policy.

### Ví dụ attestation record

~~~json
{
  "reviewId": "pr-2026-11-204",
  "policyId": "reports/report-export",
  "activeRevision": 12,
  "policyDigest": "sha256:illustrative-active",
  "ownerPrincipalId": "user-owner-17",
  "ownershipRevision": 5,
  "reviewedAt": "2026-11-28T10:00:00Z",
  "reviewOutcome": "RETAIN_WITH_RESTRICTIONS",
  "findings": [
    "Remove unused export grant for legacy worker",
    "Retest D1-only export filtering"
  ],
  "actionOwnerTeamId": "reporting-platform",
  "nextReviewAt": "2027-02-01T00:00:00Z",
  "evidenceRef": "audit-review-204"
}
~~~

**Attestation không phải chỉ tick vào ô “reviewed”.** Nó phải chỉ ra policy/version được xem, decision, phát hiện, hành động tiếp theo, người chịu trách nhiệm và evidence đủ truy vết. Không để owner tự thay outcome thành PASSED khi những findings bắt buộc còn chưa xử lý.

## 17. Exception và risk acceptance: Chủ sở hữu được chấp nhận điều gì?

Trong thực tế có yêu cầu ngoại lệ: một tài khoản service cũ cần export trong giai đoạn chuyển đổi, một nhân viên hỗ trợ cần quyền đọc có thời hạn, hoặc policy rollout gặp lỗi khiến một workflow quan trọng bị chặn.

**Policy owner được đề xuất và giải trình ngoại lệ, nhưng không nhất thiết có quyền chấp nhận mọi rủi ro.** Đặc biệt với data leakage, cross-tenant access, privilege escalation hoặc vô hiệu mandatory audit, cần **risk authority** độc lập đúng cấp.

### Exception khác thay policy vĩnh viễn

| Thuộc tính | Policy thường | Exception |
| --- | --- | --- |
| Mục đích | Quy tắc chung theo nghiệp vụ | Nhu cầu riêng, có nguyên nhân |
| Phạm vi | Role/resource/action domain | Subject/tenant/action/resource rất hẹp |
| Thời hạn | Có thể lâu dài, review định kỳ | Thường ngắn hạn, bắt buộc expiry |
| Quy trình | Change review/publish | Risk approval và compensating controls |
| Kiểm thử | Regression trên toàn domain | Negative tests ngoài exception scope |
| Kết thúc | Supersede/retire | Tự hết hạn hoặc thu hồi sớm |

### Hồ sơ ngoại lệ ví dụ

~~~yaml
exceptionId: ex-44
policyId: reports/report-export
requestedBy: migration-operator-7
requestedSubject: svc-legacy-export
scope:
  tenantId: tenant-a
  action: report:export
  resourceIds: [R17]
  dataScope: [D1]
reason: Time-bounded migration verification
requestedExpiry: 2026-11-29T12:00:00Z
compensatingControls:
  - independent-approval
  - operation-audit
  - isolated-service-identity
riskDecision:
  authorityRef: risk-committee-high
  outcome: PENDING
ownerReviewRef: owner-review-44
~~~

**Không có exception nào mặc định được phép vi phạm platform guardrail** chỉ vì owner và risk reviewer cùng đồng ý. Nếu cần thay một mandatory constraint, thẩm quyền nền tảng và quy trình thay guardrail phải được thực hiện riêng, có threat model và test.

### Những trường hợp cần DENY ngay

- Exception không có owner/subject/tenant/resource/action scope rõ.
- Quyền được xin là **wildcard toàn platform** trong khi lý do chỉ liên quan một resource.
- Không có người chấp nhận residual risk đúng cấp.
- Expiry vắng mặt hoặc vượt giới hạn policy.
- Approval không ràng buộc nội dung exception hoặc do requester tự ký khi cấm.
- Exception có thể bypass SoD, encryption hoặc audit bắt buộc mà không có cơ chế được ủy quyền.

**Owner của policy không tự có quyền cấp exception cho bản thân.** Nếu họ cũng là người sử dụng quyền ngoại lệ, cần xem xét xung đột lợi ích và independent approval.

## 18. Orphan policy: Khi không còn owner hợp lệ

Một **orphan policy** là chính sách có ownership không còn kiểm chứng được: owner account bị vô hiệu, team giải thể, không có người nhận trách nhiệm, hoặc registry sai mapping. Policy có thể vẫn chạy trên production và cấp quyền rộng.

### Trạng thái nên phân biệt

~~~text
OWNER_HEALTHY
  -> OWNER_AT_RISK       (backup missing, review overdue)
  -> OWNER_UNAVAILABLE   (primary inactive)
  -> OWNER_ORPHANED      (no authorized accountable owner)
  -> OWNER_TRANSFERRED   (authorized successor accepted)
~~~

Không phải every expired review là orphan; **orphan nghĩa là không có owner đang có thẩm quyền và trách nhiệm khả dụng**, cần escalation riêng.

### Runbook orphan owner

1. **Phát hiện** qua directory sync, policy inventory reconciliation, review alerts và ownership-change events.
2. **Đánh giá policy đang có hiệu lực**: cấp quyền gì, tenant nào, rủi ro, có phụ thuộc critical business flow không.
3. **Khóa thay đổi nới quyền** hoặc publish high-risk khi không có owner hợp lệ; không để author tự chỉ định người duyệt.
4. **Chỉ định interim owner** qua governance authority tách biệt, có TTL, scope và audit.
5. **Transfer ownership** cho successor đã xác minh; re-review candidate đang chờ.
6. **Re-certify policy** và giải quyết grants/exception tồn đọng; đưa trạng thái owner về healthy.
7. **Xem xét retire/restrict** nếu policy không còn mục đích hợp lệ, tránh xóa vội gây outage.

### Tại sao không tự DENY toàn bộ ngay?

Nếu policy orphan điều khiển login, billing hoặc export bắt buộc, xóa policy tức thời có thể gây outage. Mức xử lý nên dựa trên risk: **chặn quyền mở rộng/thay đổi trước**, giảm blast radius hoặc suspend khi cần, đồng thời chọn kế hoạch phục hồi nghiệp vụ đã duyệt.

**Không có owner không đồng nghĩa được bỏ qua approval để “sửa nhanh”.** Cần đường escalation/temporary stewardship với authority cụ thể, không phải fallback allow.

## 19. Governance trong mô hình nhiều tenant

Một SaaS có thể có policy platform và các policy tùy biến theo tenant. Phải xác định **tenant nào được quyền thay đổi điều gì**.

### Các cấp trách nhiệm

| Cấp | Chủ sở hữu | Có thể quyết định | Không thể tự quyết định |
| --- | --- | --- | --- |
| Platform security guardrail | Platform security owner | Mandatory deny, cross-tenant, admin boundaries | Bỏ các control ngoài authority |
| Product/domain policy | Product/business owner | Action semantics, role model, data scope | Mở global permission trái guardrail |
| Tenant-local policy | Tenant policy administrator/owner | Local role/action grants trong tenant | Vượt tenant, thay platform rule |
| Resource ACL | Resource owner/steward theo rule | Share object cụ thể trong phạm vi | Thay rule governing ACL behavior |
| Emergency delegated authority | Incident/security authority | Containment đã preapproved | Tự cấp quyền mọi dữ liệu vô hạn |

### Ví dụ owner tenant A đề nghị cấp quyền

~~~text
requester: TenantPolicyOwner(A)
candidate:
  PERMIT tenant-A:Analyst report:read
  IF report.tenantId = A AND report.departmentId in analyst.allowedDepartments

platform mandatory:
  DENY if subject has no authority in resource.tenantId

owner decision:
  Tenant owner được quyền duyệt nội bộ nếu trong scope.
  Platform guardrail vẫn được evaluate.
~~~

Nếu policy tenant A viết **PERMIT ANY report**, hệ thống không được tin owner chỉ vì họ được đánh dấu “tenant administrator”. Cần compile/evaluate các rule với namespace và guardrails đúng; một policy engine kết hợp sai có thể khiến PERMIT tenant-local thắng DENY nền tảng.

### Tenant isolation trong owner registry

- Tất cả **owner assignments và review records** có tenant scope hoặc platform scope rõ.
- Tenant A không xem hoặc sửa policy owner registry của tenant B trừ khi có quyền platform cụ thể.
- Không lấy tenantId từ body làm authority; đối chiếu principal và **scope gắn với owner**.
- Thay owner tenant A không ảnh hưởng assignments của tenant B dù dùng cùng policy family name.
- Các chính sách dùng chung có **platform owner** và nghĩa vụ thông báo/consult tenants bị ảnh hưởng.
- Nếu có delegated admin, grant phải gắn tenant, action, policy family, expiry và SoD.

### Cross-tenant support

Một support staff được phép hỗ trợ tenant A **không tự có quyền** đổi owner hoặc sửa policy tenant B. Quyền impersonation/delegation phải xác minh actor thật, tenant, thời hạn, purpose, approval, đồng thời audit cả actor và effective subject.

## 20. Owner và quyền cấp object/resource

Một policy có thể cho phép người dùng là owner của tài nguyên cấp ACL, nhưng **nguồn owner của object** phải được xác minh từ database nghiệp vụ, không lấy từ request.

Ví dụ một object:

~~~json
{
  "documentId": "DOC-17",
  "tenantId": "tenant-a",
  "ownerId": "alice",
  "classification": "restricted",
  "aclRevision": 9,
  "status": "active"
}
~~~

Giả sử Alice được quyền document:share nội bộ tenant A nhưng không được cấp quyền anonymous public với document restricted:

~~~text
subject = Alice
action  = document:share
resource.ownerId = Alice
resource.tenantId = A
recipient.tenantId = B

=> DENY nếu platform policy cấm cross-tenant sharing
   dù resource owner = Alice.
~~~

**Policy owner** của document sharing quy định điều kiện. **Resource owner** Alice chỉ được thực hiện share khi policy cho phép. Người duyệt một thay đổi rule document:share **không nhất thiết là Alice**.

### Quyền owner không nên suy ra toàn bộ hành động

- Owner có thể được read/update nhưng không delete nếu legal hold.
- Owner có thể share trong tenant nhưng không public link.
- Owner có thể transfer resource ownership nếu workflow/approval cho phép, nhưng không tự thay governance policy owner.
- Owner chỉ trong một tenant không thể tự thêm principal tenant khác mà không có cross-tenant grant.
- Owner của object không được tự thay classification từ restricted thành public để bypass kiểm soát.

### Tránh lỗi tên trường owner

~~~text
policy_ownership.ownerPrincipalId  -> ai chịu trách nhiệm policy
documents.ownerPrincipalId         -> ai sở hữu document
~~~

Điều kiện application PDP phải dùng đúng đối tượng; không để API **PATCH /policies/.../owner** bị dùng như **PATCH /documents/.../owner** vì cùng trường owner.

## 21. Thiết kế dữ liệu quản trị ownership và audit

Một data model đơn giản nên tách **policy version**, **owner assignment** và **approval** để thay revision policy không làm mất lịch sử người chịu trách nhiệm.

### SQL schema minh họa

~~~sql
CREATE TABLE authorization_policy (
  policy_id            TEXT PRIMARY KEY,
  policy_family        TEXT NOT NULL,
  business_purpose     TEXT NOT NULL,
  policy_scope_json    JSONB NOT NULL,
  risk_tier            TEXT NOT NULL,
  lifecycle_state      TEXT NOT NULL,
  active_revision      BIGINT,
  created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE policy_owner_assignment (
  policy_id            TEXT NOT NULL REFERENCES authorization_policy(policy_id),
  ownership_revision   BIGINT NOT NULL,
  accountable_team_id  TEXT NOT NULL,
  primary_principal_id TEXT NOT NULL,
  backup_principal_id  TEXT,
  scope_json           JSONB NOT NULL,
  assigned_by          TEXT NOT NULL,
  assigned_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  effective_from       TIMESTAMPTZ NOT NULL,
  effective_until      TIMESTAMPTZ,
  status               TEXT NOT NULL,
  PRIMARY KEY (policy_id, ownership_revision)
);

CREATE TABLE policy_revision (
  policy_id            TEXT NOT NULL REFERENCES authorization_policy(policy_id),
  revision             BIGINT NOT NULL,
  base_revision        BIGINT,
  artifact_digest      TEXT NOT NULL,
  artifact_ref         TEXT NOT NULL,
  author_principal_id  TEXT NOT NULL,
  created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (policy_id, revision)
);

CREATE TABLE policy_approval_event (
  event_id             TEXT PRIMARY KEY,
  policy_id            TEXT NOT NULL,
  candidate_revision   BIGINT NOT NULL,
  candidate_digest     TEXT NOT NULL,
  ownership_revision   BIGINT NOT NULL,
  approval_context_ref TEXT NOT NULL,
  actor_principal_id   TEXT NOT NULL,
  decision             TEXT NOT NULL,
  event_time           TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (policy_id, candidate_revision)
    REFERENCES policy_revision(policy_id, revision)
);

CREATE TABLE governance_audit_outbox (
  event_id             TEXT PRIMARY KEY,
  policy_id            TEXT NOT NULL,
  event_type           TEXT NOT NULL,
  actor_principal_id   TEXT NOT NULL,
  subject_ref          TEXT NOT NULL,
  payload_json         JSONB NOT NULL,
  created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

**Đây là sơ đồ SQL minh họa kiểu PostgreSQL**, chưa phải migration production: cần indexes, check constraints, retention, encryption, Row-Level Security hoặc tenant-aware access, canonical JSON schema, transaction policy và data protection theo hạ tầng. Đặc biệt:

- Chỉ có **một owner assignment ACTIVE** tại một thời điểm/scope theo mô hình. Nếu lưu các khoảng thời gian, phải bảo vệ overlap và xử lý concurrency.
- Approval events nên **append-only**; không sửa dòng APPROVED cũ để thay approver hoặc digest.
- Event audit phải có actor thực, event type, old/new ownership và outcome.
- Không coi dữ liệu JSONB do API nhận trực tiếp đã đáng tin; xác minh schema và scope.
- Thay owner/revision cần CAS và audit được ghi trong **cùng transaction** khi hạ tầng cho phép; nếu không, cần durable outbox/idempotency.
- Với hệ thống event sourcing, có thể dùng event log làm source of truth và materialized view, nhưng phải có consistency contract.

### Tính nhất quán giữa owner assignment và publish

Nếu approval gate đọc ownershipRevision=5 rồi một admin chuyển owner sang revision=6 trước khi publish, thông tin approval có thể không còn hợp lệ. **Publish gate cần kiểm tra owner revision đang hiệu lực tại thời điểm quyết định và commit**; high-risk policy có thể đòi reapprove.

Không nên tính owner từ candidate artifact hoặc lấy bản cached owner lâu dài nếu quy định review cần cập nhật tức thời. Revision/epoch giúp phát hiện stale ownership.

## 22. API và quyền cho registry của policy owner

Một governance service có thể cung cấp các action:

| API/action | Chủ thể được phép | Điều kiện cốt lõi |
| --- | --- | --- |
| governance:read-owner | Người có quyền theo service/tenant scope | Không lộ contacts/metadata của tenant khác |
| governance:propose-owner | Product owner/manager được ủy quyền | Target owner active, scope hợp lệ |
| governance:approve-transfer | Governance/independent approver | SoD, old/new binding và risk tier |
| governance:commit-transfer | Registry service identity | Approved digest/revision + CAS |
| policy:propose | Policy author có scope | Không sửa active policy trực tiếp |
| policy:review | Owner/reviewer theo scope | Candidate immutable, authority/SoD |
| policy:approve | Authorized approver | Digest, baseRevision, owner revision và quorum |
| policy:publish | Trusted deployer | Publish gate bắt buộc, version CAS |
| policy:rollback | Operator theo runbook | Approved target, environment, audit |
| governance:accept-exception | Risk authority | Exception hạn ngắn, scope và mitigation |
| governance:attest-review | Owner/reviewer được ủy quyền | Review đúng version, không tự tạo bằng chứng giả |

### Security invariants cho API

1. **Không tin ownerId/approved/riskTier từ caller** để chọn authority.
2. **Tenant isolation:** Mỗi action phải kiểm tra scope tenant và policy domain.
3. **No self-approval:** Nếu quorum yêu cầu độc lập, author không tự ký; đếm danh tính người thật theo policy.
4. **No arbitrary publish:** Chỉ commit chính digest được duyệt và CI pass.
5. **No direct active mutation:** Thay nội dung policy là tạo revision mới, không sửa bản live không dấu vết.
6. **Audit persistence:** Thay owner, approval, publish, reject và rollback có event và outcome thực.
7. **Fail closed:** Nếu owner registry/identity directory/approval store unavailable, không mặc định cho publish.
8. **Least privilege:** Người đọc registry không có quyền sửa owner; người viết candidate không có quyền publish.

### Một request transfer sai

~~~json
{
  "policyId": "platform/tenant-isolation",
  "newOwnerPrincipalId": "alice",
  "tenantId": "tenant-a",
  "approved": true,
  "reason": "Need to debug"
}
~~~

Nếu Alice chỉ có quyền TenantAdmin của A, backend phải từ chối: **policy này thuộc platform**, không phải tenant A; approved=true do client khai không tạo authority. Ngay cả một platform editor cũng phải đi theo transfer policy để tránh tự cấp quyền kiểm soát mandatory guardrail.

## 23. TypeScript: Authorize việc phê duyệt theo owner registry

Mã dưới đây là **pseudocode TypeScript** minh họa kiểm tra quyền, authority, candidate digest và SoD. Nó giả định registry và identity authority có **source of truth đáng tin**, hỗ trợ consistent snapshot/version và audit. Không thể chạy độc lập nếu thiếu các interface.

~~~typescript
type TrustedActor = {
  principalId: string;
  humanIdentityId: string;
  activeTenantId: string | null;
  verifiedSessionId: string;
};

type PolicyCandidate = {
  policyId: string;
  revision: number;
  baseRevision: number | null;
  immutableDigest: string;
  authorPrincipalId: string;
  authorHumanIdentityId: string;
  policyDomain: "PLATFORM" | "TENANT";
  tenantId: string | null;
  affectedActions: readonly string[];
};

type OwnerAssignment = {
  policyId: string;
  ownershipRevision: number;
  ownerTeamId: string;
  primaryPrincipalId: string;
  backupPrincipalId: string | null;
  scope: {
    policyDomain: "PLATFORM" | "TENANT";
    tenantId: string | null;
  };
  status: "ACTIVE" | "UNAVAILABLE" | "ORPHANED";
};

type ApprovalDecision =
  | { kind: "GRANTED"; approvalEventId: string }
  | { kind: "DENIED"; reasonCode: string }
  | { kind: "INDETERMINATE"; reasonCode: string };

async function approvePolicyCandidate(
  actor: TrustedActor,
  policyId: string,
  revision: number,
  expectedCandidateDigest: string
): Promise<ApprovalDecision> {
  // 1. Tải immutable candidate và owner đang ACTIVE
  // từ nguồn đáng tin, không nhận owner/risk từ request body.
  const [candidate, owner, approvalRules] = await Promise.all([
    policyArtifactStore.getImmutableCandidate(policyId, revision),
    ownerRegistry.getCurrentAssignment(policyId),
    governanceAuthority.getApplicableApprovalRules(policyId)
  ]);

  if (!candidate || !owner || !approvalRules) {
    return { kind: "INDETERMINATE",
             reasonCode: "GOVERNANCE_CONTEXT_UNAVAILABLE" };
  }
  if (owner.status !== "ACTIVE") {
    return { kind: "DENIED", reasonCode: "NO_ACTIVE_OWNER" };
  }
  if (candidate.immutableDigest !== expectedCandidateDigest) {
    return { kind: "DENIED", reasonCode: "ARTIFACT_DIGEST_MISMATCH" };
  }
  if (owner.scope.policyDomain !== candidate.policyDomain ||
      owner.scope.tenantId !== candidate.tenantId) {
    return { kind: "DENIED", reasonCode: "OWNER_SCOPE_MISMATCH" };
  }

  // 2. Kiểm tra danh tính người duyệt, tenant và permission.
  const authority = await governanceAuthority.evaluate({
    subject: actor,
    action: "policy:approve",
    resource: { policyId, candidate, owner },
    context: {
      ownershipRevision: owner.ownershipRevision,
      approvalRuleVersion: approvalRules.version
    }
  });
  if (authority.kind !== "PERMIT") {
    return authority.kind === "INDETERMINATE"
      ? { kind: "INDETERMINATE", reasonCode: "AUTHORITY_UNAVAILABLE" }
      : { kind: "DENIED", reasonCode: "APPROVER_NOT_AUTHORIZED" };
  }

  // 3. SoD kiểm tra human identity, không chỉ account IDs.
  if (approvalRules.requiresIndependentHuman &&
      candidate.authorHumanIdentityId === actor.humanIdentityId) {
    return { kind: "DENIED", reasonCode: "SELF_APPROVAL_FORBIDDEN" };
  }

  // 4. Ghi approval trong consistency context
  // gắn artifact, owner, authority rules và review evidence.
  const evidence = await ciEvidence.verifyForDigest(
    candidate.immutableDigest
  );
  if (evidence.status !== "PASS") {
    return { kind: "INDETERMINATE",
             reasonCode: "EVIDENCE_NOT_VERIFIED" };
  }
  return approvalStore.recordIfCurrent({
    policyId,
    candidateRevision: revision,
    candidateDigest: candidate.immutableDigest,
    expectedOwnershipRevision: owner.ownershipRevision,
    approvalRuleVersion: approvalRules.version,
    actorPrincipalId: actor.principalId,
    actorHumanIdentityId: actor.humanIdentityId,
    evidenceDigest: evidence.digest
  });
}
~~~

### Giới hạn kỹ thuật của ví dụ

- **Promise.all** không bảo đảm các nguồn cùng snapshot. Sau khi tải, cơ chế recordIfCurrent phải kiểm tra **ownershipRevision, candidateDigest và approvalRuleVersion** trước khi commit; nếu nguồn phân tán không hỗ trợ tính nhất quán đủ mạnh, cần serialization/version fences hoặc fail closed.
- ApprovalRuleVersion phải đến từ governance authority độc lập; không tin candidate rule muốn tự giảm quorum.
- Hàm recordIfCurrent phải xử lý concurrent approvals, duplicate events và idempotency; một người bấm hai lần không tạo hai approvers độc lập.
- Security reviewer, owner và risk approver có thể là các vai trò khác nhau; một approval event không có nghĩa đã đạt quorum.
- Đối với high-risk action, có thể yêu cầu **step-up** cho chính approver và approval expiry.
- Khi CI evidence unavailable hoặc không match digest, không được ghi GRANTED; phải phân biệt PASS/FAIL/UNKNOWN.
- Nếu một user có scoped platform delegation, cần kiểm chứng cấp quyền đó thay vì so sánh tenantId thuần túy.
- Approval record không trực tiếp kích hoạt policy; **publish gate** kiểm tra đầy đủ conditions khi deploy.

## 24. TypeScript: Publish gate không dựa vào cờ APPROVED

Để chuyển một revision thành chính sách đang hoạt động, hệ thống cần **kiểm chứng lại toàn bộ điều kiện tại thời điểm publish**. Một approval có thể hết hạn, owner đã chuyển, evidence bị thay, active policy đã lên version khác hoặc baseRevision không còn phù hợp.

### Pseudocode kiểm soát publish

~~~typescript
type PublishRequest = {
  policyId: string;
  candidateRevision: number;
  expectedBaseRevision: number;
  targetEnvironment: "staging" | "production";
  operationId: string;
};

async function publishPolicy(
  deployer: TrustedActor,
  request: PublishRequest
): Promise<{ newRevision: number }> {
  // Check deployer permission từ source tách biệt,
  // không dựa vào ownerId trong candidate.
  const actorPermission = await governanceAuthority.evaluate({
    subject: deployer,
    action: "policy:publish",
    resource: {
      policyId: request.policyId,
      environment: request.targetEnvironment
    },
    context: { operationId: request.operationId }
  });
  if (actorPermission.kind !== "PERMIT") throw forbidden();

  // Đây là conceptual transaction trong governance store.
  // Nếu artifact/CI nằm hệ thống khác, dùng version/digest proof
  // và verify nhất quán trước khi ghi active binding.
  return governanceDatabase.transaction(async tx => {
    const current = await tx.policyBindings.loadForUpdate(
      request.policyId, request.targetEnvironment
    );
    const candidate = await tx.policyRevisions.getImmutable(
      request.policyId, request.candidateRevision
    );
    const owner = await tx.policyOwners.getCurrentVerified(
      request.policyId
    );
    const rules = await tx.approvalRules.getCurrent(
      request.policyId, request.targetEnvironment
    );
    if (!current || !candidate || !owner || !rules) {
      throw authorizationUnavailable();
    }
    if (current.revision !== request.expectedBaseRevision ||
        candidate.baseRevision !== current.revision) {
      throw versionConflict();
    }
    if (owner.status !== "ACTIVE") throw forbidden();

    const artifact = await artifactRegistry.getByDigest(
      candidate.immutableDigest
    );
    if (!artifact || !artifact.matchesPolicyId(request.policyId)) {
      throw forbidden();
    }

    // Check semantic impact, security guardrails,
    // test evidence và approval quorum cho đúng digest/scope.
    const evidence = await ciEvidence.getVerifiedForDigest(
      candidate.immutableDigest,
      request.targetEnvironment
    );
    const reviews = await tx.approvals.findValidForCandidate({
      policyId: request.policyId,
      candidateRevision: candidate.revision,
      candidateDigest: candidate.immutableDigest,
      ownershipRevision: owner.ownershipRevision,
      approvalRuleVersion: rules.version,
      environment: request.targetEnvironment
    });
    if (!evidence || evidence.status !== "PASS" ||
        !approvalQuorum.isSatisfied({
          reviews, rules, candidate, owner, deployer
        })) {
      throw forbidden();
    }

    const guardrails = await trustedPolicyChecks.evaluate({
      candidateDigest: candidate.immutableDigest,
      environment: request.targetEnvironment,
      affectedScope: candidate.scope
    });
    if (guardrails.kind !== "PASS") throw forbidden();

    // Commit đúng một version; chặn concurrent publishes.
    const updated = await tx.policyBindings.compareAndSwap({
      policyId: request.policyId,
      environment: request.targetEnvironment,
      expectedRevision: current.revision,
      nextRevision: candidate.revision,
      candidateDigest: candidate.immutableDigest
    });
    if (!updated) throw versionConflict();
    await tx.auditOutbox.insertUnique({
      operationId: request.operationId,
      eventType: "POLICY_BINDING_COMMITTED",
      actorId: deployer.principalId,
      policyId: request.policyId,
      ownershipRevision: owner.ownershipRevision,
      oldRevision: current.revision,
      newRevision: candidate.revision,
      candidateDigest: candidate.immutableDigest
    });
    return { newRevision: candidate.revision };
  });
}
~~~

### Những giới hạn cần thừa nhận

1. **Mã là pseudocode**: artifactRegistry, CI evidence và policy checks có thể nằm ngoài database transaction. Một transaction local **không bảo đảm atomicity xuyên dịch vụ**. Cần preverify bằng chứng bất biến, version fences, recheck gần commit và durable outbox với trạng thái rollout.
2. Ghi **binding committed** không đồng nghĩa mọi PDP/PEP đã load revision. Runtime rollout cần theo dõi desired/observed version, canary, cache invalidation và lỗi deployment.
3. Nếu approvals hết hạn hoặc owner revision đã đổi, phải đánh giá lại. Approval chưa đủ quorum **không** được tự xem là valid.
4. Nếu trustedPolicyChecks hoặc owner registry không sẵn có, hành động publish high-risk cần **fail closed** hoặc dùng đường khẩn cấp riêng được phê duyệt; không mặc định bỏ checks.
5. BaseRevision/candidateDigest phải gắn **environment và tenant scope**, tránh một approval cho staging bị dùng trên production.
6. Owner có thể cùng lúc là deployer chỉ khi SoD/risk policy cho phép; không suy diễn từ quyền owner.
7. Rollback cũng là một policy activation và phải có guardrail/authority riêng; không mặc định kích hoạt mọi revision cũ.

### Cách xử lý lỗi publish

Nếu publish bị chặn, hệ thống nên trả **reasonCode quản trị** phù hợp cho người được phép xem, ví dụ OWNER_ORPHANED, OWNERSHIP_REVISION_CHANGED, APPROVAL_DIGEST_MISMATCH, QUORUM_NOT_MET, BASE_REVISION_CONFLICT. Không đưa toàn bộ policy graph, danh sách approvers nhạy cảm hay dữ liệu khách hàng tới caller không có quyền.

## 25. Audit evidence: Chủ sở hữu phải chứng minh được quyết định

Governance có tác dụng khi một auditor hoặc người xử lý sự cố trả lời được: **ai chịu trách nhiệm, ai đề xuất, ai review, ai approve, artifact nào được publish, phiên bản nào chạy, và thay đổi đã ảnh hưởng quyền nào?**

### Event taxonomy tham khảo

~~~text
POLICY_OWNER_ASSIGNED
POLICY_OWNER_TRANSFER_REQUESTED
POLICY_OWNER_TRANSFER_APPROVED / REJECTED
POLICY_OWNER_TRANSFER_COMMITTED
POLICY_REVIEW_REQUESTED
POLICY_REVIEW_APPROVED / CHANGES_REQUIRED
POLICY_APPROVAL_GRANTED / REVOKED / EXPIRED
POLICY_CHANGE_REJECTED
POLICY_PUBLISH_REQUESTED
POLICY_BINDING_COMMITTED
POLICY_ROLLOUT_COMPLETED / FAILED
POLICY_EXCEPTION_REQUESTED / ACCEPTED / EXPIRED
POLICY_RECERTIFICATION_COMPLETED / OVERDUE
POLICY_ORPHAN_DETECTED / RESOLVED
POLICY_RETIRED
~~~

Không nhất thiết mỗi sản phẩm dùng đúng các tên này. Điều quan trọng là **phân biệt approval, binding, rollout và tác động thực tế**; một event POLICY_APPROVAL_GRANTED không có nghĩa policy đã active.

### Ví dụ audit event

~~~json
{
  "eventId": "gov-evt-214",
  "eventType": "POLICY_APPROVAL_GRANTED",
  "policyId": "reports/report-export",
  "candidateRevision": 13,
  "candidateDigest": "sha256:illustrative-candidate",
  "ownershipRevision": 5,
  "actorPrincipalId": "security-reviewer-2",
  "actorHumanIdentityRef": "human-approval-2",
  "actingRole": "IndependentSecurityApprover",
  "tenantScope": "tenant-a",
  "environment": "production",
  "riskTier": "HIGH",
  "approvalRuleVersion": "approval-v4",
  "testEvidenceRef": "ci-915",
  "decision": "GRANTED",
  "occurredAt": "2026-11-28T11:00:00Z",
  "operationId": "change-pc-204"
}
~~~

### Những thuộc tính audit cần cẩn trọng

- **Actor thật** và effective subject/delegation khi hỗ trợ impersonation.
- **Policy ID, owner revision, candidate digest, base revision**, environment và scope.
- **Decision và outcome** riêng: approved, committed, activated, failed.
- **Độ bền:** Audit event cần lưu qua nguồn được bảo vệ, có append-only hoặc tamper-evident controls thích hợp.
- **Tính riêng tư:** Không ghi raw token, OTP, customer data, toàn bộ danh sách thành viên nhạy cảm hoặc policy secret.
- **Truy vết thay đổi:** Bao gồm reason, ticket/incident và risk acceptance reference, không chỉ timestamp.
- **Retention:** Được xác định theo yêu cầu tổ chức/pháp lý; không dùng một giá trị hardcoded cho mọi tài liệu.

### Audit không phải công cụ cấp quyền

Một event “Owner Alice đã duyệt” không chứng minh Alice có authority ở thời điểm hiện tại; **approval gate phải kiểm chứng authority khi ghi quyết định**. Audit lưu evidence về điều đó; không thay quyền runtime.

### Nếu audit bị lỗi?

Với các hành động quản trị mà policy bắt buộc **durable audit**, thay ownership/publish không được coi là hoàn thành nếu không ghi được bằng chứng bền vững. Có thể dùng **transactional outbox** trong cùng commit với registry/binding, hoặc một protocol khác bảo đảm consistency. Nếu dùng bất đồng bộ, phải có ack/retry/idempotency và giám sát backlog.

## 26. Vận hành khi owner vắng mặt, xung đột hoặc sự cố

Governance phải xử lý **khả dụng** mà không tạo đường “nếu owner không phản hồi thì auto-approve”.

### Những tình huống thực tế

| Tình huống | Hành động đúng |
| --- | --- |
| Owner nghỉ phép | Dùng backup/delegation đã được ủy quyền, đúng scope và TTL |
| Owner account bị vô hiệu | Escalate governance, xét interim owner, không dùng account cũ |
| Owner muốn phê duyệt thay đổi do chính mình viết | Áp SoD, dùng independent approver nếu bắt buộc |
| Tenant owner đề xuất đổi platform guardrail | Chuyển platform security authority; không auto-accept |
| Đang xảy ra security incident | Đường emergency/containment có scope hẹp và audit |
| PDP/policy governance store outage | Không tự cấp quyền publish, ưu tiên fail closed/khôi phục |
| Chính policy mới khóa người duyệt | OOB recovery với revision/digest đã kiểm chứng |
| Owner và risk reviewer bất đồng | Đưa lên authority có thẩm quyền; ghi rõ residual risk |
| Sản phẩm ngừng hoạt động | Retire policy qua kiểm tra dependencies, grants và audit |

### Phân biệt emergency rollback với emergency owner assignment

**Emergency rollback** khôi phục bản policy phù hợp theo quy trình incident, không cần đổi người chịu trách nhiệm dài hạn. **Interim ownership assignment** là một thay đổi governance riêng, có scope/hạn, không tự cấp người được chỉ định quyền publish tất cả rules.

### Incident workflow

~~~mermaid
flowchart TD
    A[Authorization outage or security finding] --> B[Identify active policy and accountable owner]
    B --> C{Owner reachable and authorized?}
    C -- Yes --> D[Coordinate risk review + containment]
    C -- No --> E[Independent governance escalation]
    E --> F[Scoped interim steward or emergency runbook]
    D --> G[Propose targeted mitigation / rollback]
    F --> G
    G --> H[Verify artifact, SoD, guardrails, audit]
    H --> I[Controlled activation + health checks]
    I --> J[Revoke emergency grants + postmortem]
    J --> K[Update registry, tests, owner review]
~~~

Một incident cần **truy dấu active revision**, không chỉ candidate trong Git. Nếu PEP của một tenant dùng revision cũ do cache, owner phải phối hợp platform để xác nhận quyết định thực tế và điều kiện rollback/revocation.

### Khi policy cần được tạm dừng

Có thể suspend một policy đang gây lỗ hổng thay vì chờ owner làm review định kỳ. Nhưng tạm dừng policy có thể làm mất khả năng thanh toán, truy cập hồ sơ hoặc xử lý báo cáo. Quyền **policy:suspend** cần authorization, impact assessment và audit; phải xác định fallback semantics **default deny** hoặc policy thay thế, không ngầm cho Permit rộng.

## 27. Đo hiệu quả governance bằng KPI và KRI

**KPI** phản ánh hiệu quả vận hành; **KRI** phản ánh rủi ro kiểm soát. Các số đo này không chứng minh tuyệt đối hệ thống an toàn, nhưng giúp nhận biết ownership/process đang lệch.

| Chỉ số | Công thức hoặc cách đo | Cách hiểu |
| --- | --- | --- |
| **Owner coverage** | Số active policies có verified owner / tổng active policies | Tỷ lệ policy có người chịu trách nhiệm |
| **Backup coverage** | Policy high-risk có backup hợp lệ / tổng policy high-risk | Resilience khi owner vắng |
| **Review compliance** | Reviews hoàn tất đúng hạn / reviews đến hạn | Chất lượng recertification |
| **Orphan exposure age** | Thời gian policy vẫn active khi owner orphan | Rủi ro ownership kéo dài |
| **High-risk approval compliance** | High-risk publishes có quorum/bằng chứng hợp lệ / tổng high-risk publishes | Hiệu lực review gate |
| **Exception overdue rate** | Exception vượt expiry chưa xử lý / tổng active exceptions | Tồn đọng ngoại lệ |
| **Privilege-expansion escape** | Thay đổi nới quyền vượt gate được phát hiện sau deploy | Chỉ báo kiểm soát thất bại |
| **Rollout version drift** | PDP/PEP instances dùng revision khác desired ở ngoài SLA | Kiểm soát deployment chưa đạt |
| **Owner transfer lag** | Thời gian từ yêu cầu tới assignment active | Khả năng chuyển giao |
| **Policy incident recurrence** | Sự cố lặp cùng root cause sau fix | Chất lượng regression/governance |
| **Audit evidence completeness** | Events đủ actor/digest/owner/scope/outcome / số events yêu cầu | Khả năng kiểm toán |
| **Review finding closure** | Findings được xử lý đúng SLA / tổng findings đến hạn | Có thực thi kết quả review không |

### Tránh “đẹp KPI” nhưng sai mục tiêu

**Owner coverage 100%** không có giá trị nếu mọi policy gắn chung một team không hiểu dữ liệu. **Review compliance 100%** không đủ nếu owner chỉ bấm approve tự động. **Số DENY tăng** không tự chứng minh an toàn hơn vì có thể phản ánh outage.

Nên kết hợp số liệu định lượng và kiểm tra định tính:

- Lấy mẫu một số policy high-risk để owner giải thích được intent và effective permissions.
- Kiểm tra negative regression tests của tenant, ACL, data scope.
- Đối chiếu ownership registry với nhân sự/tổ chức hiện tại.
- Kiểm tra approvals thực sự gắn đúng digest/revision, không chỉ một cờ trạng thái.
- Diễn tập owner unavailable và emergency rollback.
- So sánh incidents với risk register, xem findings có được đóng đúng root cause.

### Dashboard mẫu cho review

~~~text
Policy inventory:
  Active policies:              240
  Verified owner coverage:      96%  (illustrative)
  Overdue high-risk reviews:    7
  Orphan owner policies:        3
  Expired exceptions active:    2
  Pending high-risk approvals:  5
  Runtime policy version drift: 1 deployment

Priority:
  1) Resolve orphan policy with high-risk PERMIT
  2) Expire/review unauthorized exceptions
  3) Reconcile observed PDP/PEP version drift
~~~

Các số là **ví dụ giả định**, không phải dữ liệu thực của một tổ chức. Chỉ số phải có owner hành động, threshold/cadence theo risk và liên kết evidence đủ điều tra.

## 28. Ma trận kiểm thử authorization governance và policy owner

Governance chỉ có giá trị nếu **hệ thống thực thi quy tắc sở hữu/duyệt/publish ở server**, chứ không chỉ ghi trong một tài liệu thủ công hoặc ẩn nút trên UI.

### Bộ dữ liệu kiểm thử

~~~text
Policy families:
  reports/report-export (tenant-scoped, HIGH)
  platform/tenant-isolation (platform mandatory, CRITICAL)
  documents/document-share (tenant-scoped, MEDIUM)

Tenant A:
  Alice: Analyst, policy author, không phải policy owner
  Bob: Finance policy owner, authorized for reports/A
  Carol: Independent security approver, không viết candidate
  Dave: TenantAdmin, không sở hữu platform guardrail

Tenant B:
  Erin: Tenant-local owner for documents/B

Governance:
  Fran: Platform security owner
  Grace: Risk authority for HIGH/CRITICAL exceptions
  Henry: Policy deployer, không được duyệt candidate

Candidates:
  rev-12 active
  rev-13 proposes export scope expansion D1 -> D1+D2
  rev-13 digest d13, baseRevision=12
  rev-14 altered digest d14, same policy family
~~~

**Mỗi test phải có positive control và negative contrast.** Ví dụ Bob được đọc/review policy reports tenant A khi có authority thực, Erin tenant B bị chặn với policy A; nếu tất cả test đều DENY vì môi trường lỗi, suite dễ xanh giả.

### Ma trận kiểm thử

| Test ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| GOV-001 | Policy mới không có owner trong registry | Không được publish nếu owner là điều kiện bắt buộc |
| GOV-002 | Owner đã bị vô hiệu hóa trong identity directory | Không dùng owner cũ để duyệt |
| GOV-003 | Owner có scope tenant A review policy của B | DENY |
| GOV-004 | TenantAdmin A đòi đổi owner platform guardrail | DENY |
| GOV-005 | Author tự khai ownerId=chính mình | Backend bỏ qua giá trị đó |
| GOV-006 | Author tự đặt approved=true hoặc riskTier=LOW | Không vượt cổng phê duyệt |
| GOV-007 | Owner business A review policy đúng phạm vi | Có thể review theo authority và risk |
| GOV-008 | Owner business A cố trực tiếp policy:publish khi không được cấp | DENY |
| GOV-009 | Author và approver là cùng human với hai accounts | Self-approval bị chặn khi yêu cầu SoD |
| GOV-010 | Một human gửi hai approval events | Không tính thành hai approvers độc lập |
| GOV-011 | High-risk change có một trong hai reviewers bắt buộc | QUORUM_NOT_MET, không publish |
| GOV-012 | Thay candidate digest sau approval | Không publish bằng approval cũ |
| GOV-013 | Đổi environment staging sang production | Không dùng approval staging nếu scope khác |
| GOV-014 | Đổi tenant scope sau owner approval | Re-review/deny theo policy |
| GOV-015 | OwnershipRevision đổi trước approval commit | Abort/retry theo version, không ghi sai owner |
| GOV-016 | OwnershipRevision đổi trước publish | Revalidate pending approvals, high-risk cần ký lại |
| GOV-017 | Hai yêu cầu transfer owner cùng revision | Chỉ một CAS thành công |
| GOV-018 | Backup owner vắng và primary inactive | Escalation, không auto-approve |
| GOV-019 | Owner chuyển cho human phụ hoặc alias của mình | SoD/conflict policy được enforce |
| GOV-020 | Owner registry unavailable | Không tự publish theo cached owner không đủ freshness |
| GOV-021 | CI evidence không match digest | Không approve/publish |
| GOV-022 | Policy mở report:export cho Viewer | Classified high-risk, yêu cầu security review |
| GOV-023 | Policy thu hẹp D1 và D2 thành D1 | Kiểm tra legitimate access/outage impact |
| GOV-024 | PERMIT giữ nguyên nhưng bỏ STEP_UP | Semantic diff phát hiện obligation removal |
| GOV-025 | Tenant-local policy tìm cách ghi đè platform DENY | Guardrail chặn |
| GOV-026 | Policy test chỉ có positive cases | Gate yêu cầu negative/tenant/ACL tests theo risk |
| GOV-027 | PDP timeout khi đánh giá publish permission | DENY/INDETERMINATE, không ghi active binding |
| GOV-028 | Publish rev-13 khi active đã thành rev-14 | BASE_REVISION_CONFLICT |
| GOV-029 | Approval expires trước publish | Không dùng approval quá hạn |
| GOV-030 | Một approver revoke quyết định trước publish | Quorum tính lại, có thể block |
| GOV-031 | Policy owner bị orphan nhưng policy vẫn phục vụ core flow | Escalate/risk-based containment, không auto-delete gây outage |
| GOV-032 | Exception quá hạn | Không còn cấp quyền; cảnh báo/review |
| GOV-033 | Owner phê duyệt exception cho chính mình, bị cấm bởi policy | SoD chặn |
| GOV-034 | Reviewer chỉ có quyền đọc owner registry | Không thể PATCH ownerId hoặc publish |
| GOV-035 | Tenant A đọc audit/owner assignment của B | Không lộ dữ liệu tenant B |
| GOV-036 | Audit outbox bắt buộc ghi lỗi | Không commit owner change/publish theo durability policy |
| GOV-037 | Ghi policy binding thành công nhưng rollout chưa hoàn tất | Trạng thái không bị báo ACTIVATED sai |
| GOV-038 | CI runner/report bị giả mạo | Gate kiểm tra provenance/evidence thật, không chỉ status string |
| GOV-039 | Service identity có policy:publish nhưng candidate chưa duyệt | Không publish |
| GOV-040 | Deployer retry cùng operationId | Không nhân đôi binding/audit logical event |
| GOV-041 | Policy mới không có review due date hoặc owner backup theo HIGH rule | Registry/publish gate chặn theo governance contract |
| GOV-042 | Tài liệu owner đổi sang team mới nhưng còn candidate pending | Pending reviews được đánh giá lại |
| GOV-043 | Policy retired còn được job cũ yêu cầu | Không dùng retired revision trái lifecycle policy |
| GOV-044 | Owner muốn sửa audit record của approval trước | Bị từ chối; dùng append-only correction event |
| GOV-045 | Emergency owner transfer không có authority/incident binding | Không nhận transfer |
| GOV-046 | Owner approver đạt step-up nhưng thiếu policy:approve | Không được quyền vì authentication assurance không tạo permission |
| GOV-047 | Audit log ghi APPROVED nhưng candidate đã bị reject | Gate nhìn authoritative approval state, không tin log summary |
| GOV-048 | Policy manager mở quyền cross-tenant bằng đổi combining algorithm | High-risk guardrail tests chặn |

### Ba lớp bằng chứng cần kiểm tra

**Governance decision:** API trả DENY/GRANTED với reasonCode đúng theo authority; không có self approval hoặc quorum giả.

**Persisted state:** Owner assignment, policy revision, approvals và active binding sau request phải đúng; một HTTP 403 **không chứng minh DB không bị cập nhật trước khi lỗi**.

**Runtime outcome:** PDP/PEP thực tế dùng revision nào; effective permissions, data scope, rollback/invalidations và audit sau publish có đúng không.

### Không chỉ kiểm tra số lượng approvals

Hai events APPROVED không đủ nếu:

- cùng một human dùng hai account;
- cả hai duyệt bản d13 nhưng artifact publish là d14;
- một người chỉ có authority tenant B trong khi policy thuộc tenant A;
- owner chuyển giao, approval rule version đổi hoặc approval đã revoke;
- không có CI evidence/negative tests bắt buộc.

Approval quorum cần dựa trên **distinct authorized approvers, đúng role độc lập, đúng scope, đúng artifact và còn hiệu lực**.

## 29. Ví dụ TypeScript: Regression tests cho owner governance

Các ví dụ dùng phong cách Jest/Vitest và API/fixture giả định. Chúng mô tả contract nên được kiểm thử, không phải mã chạy độc lập. Dữ liệu phải được seed từ registry/policy store thực hoặc test double có semantics đủ tin cậy.

### 29.1. Không được chuyển owner platform từ tenant

~~~typescript
describe("policy owner governance", () => {
  beforeEach(async () => {
    await fixture.resetGovernanceDatabase();
    await fixture.tenant("tenant-a");
    await fixture.tenant("tenant-b");
    await fixture.user("dave", "tenant-a", ["TenantAdmin"]);
    await fixture.user("fran", null, ["PlatformSecurityOwner"]);
    await fixture.policy({
      policyId: "platform/tenant-isolation",
      domain: "PLATFORM",
      activeRevision: 8,
      ownerPrincipalId: "fran",
      ownershipRevision: 3
    });
  });

  it("does not let tenant admin reassign a platform guardrail", async () => {
    const before = await fixture.ownerOf("platform/tenant-isolation");
    const response = await api.as("dave").post(
      "/governance/policies/platform%2Ftenant-isolation/owner-transfer",
      { targetOwnerId: "dave", approved: true, tenantId: "tenant-a" }
    );

    expect([403, 404]).toContain(response.status);
    expect(await fixture.ownerOf("platform/tenant-isolation"))
      .toEqual(before);
    expect(await fixture.activePolicyRevision("platform/tenant-isolation"))
      .toBe(8);
  });
});
~~~

Điểm cần giữ: đường owner transfer nằm ở governance plane, không có đường cho tenant-local policy tự quyết platform owner.

### 29.2. Một người hai account không được tạo quorum

~~~typescript
it("does not count two accounts of one human as independent approvers",
  async () => {
    await fixture.registerHumanIdentity("human-alice", [
      "alice-author",
      "alice-reviewer"
    ]);
    await fixture.createHighRiskCandidate({
      policyId: "reports/report-export",
      revision: 13,
      digest: "d13",
      author: "alice-author"
    });

    const result = await api.as("alice-reviewer").post(
      "/policies/reports%2Freport-export/revisions/13/approve",
      { digest: "d13" }
    );

    expect([403, 409]).toContain(result.status);
    expect(await fixture.validIndependentApprovalCount(
      "reports/report-export", 13
    )).toBe(0);
});
~~~

**Test production** cần xác minh identity relationship từ nguồn có thẩm quyền; không cho candidate tự khai humanIdentityId để tránh test/mô hình giả mạo.

### 29.3. Approval gắn digest, đổi candidate phải review lại

~~~typescript
it("does not publish a candidate modified after approval", async () => {
  await fixture.createHighRiskCandidate({
    policyId: "reports/report-export",
    revision: 13,
    digest: "d13",
    author: "alice"
  });
  await fixture.recordRequiredApprovalsForDigest({
    policyId: "reports/report-export",
    revision: 13,
    digest: "d13"
  });

  // Giả sử có artifact khác cùng revision được đưa vào
  // deployment input; immutable registry phải phát hiện sai.
  await fixture.replaceDeploymentPayloadForTest({
    policyId: "reports/report-export",
    revision: 13,
    digest: "d14"
  });
  const before = await fixture.activePolicyRevision(
    "reports/report-export"
  );
  const result = await api.as("trusted-deployer").post(
    "/policies/reports%2Freport-export/publish",
    { revision: 13, expectedBaseRevision: before }
  );

  expect([403, 409, 412]).toContain(result.status);
  expect(await fixture.activePolicyRevision("reports/report-export"))
    .toBe(before);
});
~~~

Trong triển khai đúng, không nên cho một revision đã lưu thay digest; fixture chỉ **mô phỏng attack/tampering ở deployment input** để chứng minh publish gate kiểm tra artifact bất biến.

### 29.4. Ownership revision đổi giữa review và publish

~~~typescript
it("requires renewed authority when owner assignment changes", async () => {
  await fixture.createHighRiskCandidate({
    policyId: "reports/report-export",
    revision: 13,
    digest: "d13",
    author: "alice"
  });
  await fixture.recordRequiredApprovalsForDigest({
    policyId: "reports/report-export",
    revision: 13,
    digest: "d13",
    ownershipRevision: 5
  });

  await fixture.transferOwnerWithGovernanceApproval({
    policyId: "reports/report-export",
    newOwner: "owner-b",
    nextOwnershipRevision: 6
  });

  const before = await fixture.activePolicyRevision(
    "reports/report-export"
  );
  const response = await api.as("trusted-deployer").post(
    "/policies/reports%2Freport-export/publish",
    { revision: 13, expectedBaseRevision: before }
  );

  expect([403, 409, 412]).toContain(response.status);
  expect(await fixture.activePolicyRevision("reports/report-export"))
    .toBe(before);
});
~~~

Test này minh họa **chính sách high-risk yêu cầu reapprove sau ownership change**. Với policy low-risk, tổ chức có thể định nghĩa trường hợp approval trước vẫn hợp lệ; khi đó test cần bám contract đó, không áp dụng quy tắc cứng cho mọi policy.

### 29.5. Orphan owner không được dẫn tới fallback approval

~~~typescript
it("does not auto-approve when the active owner is unavailable", async () => {
  await fixture.setOwnerState({
    policyId: "reports/report-export",
    state: "ORPHANED"
  });
  const before = await fixture.activePolicyRevision(
    "reports/report-export"
  );
  const result = await api.as("alice").post(
    "/policies/reports%2Freport-export/revisions/13/approve",
    { digest: "d13", emergency: true }
  );

  expect([403, 409, 503]).toContain(result.status);
  expect(await fixture.activePolicyRevision("reports/report-export"))
    .toBe(before);
  expect(await fixture.validIndependentApprovalCount(
    "reports/report-export", 13
  )).toBe(0);
});
~~~

**Một cờ emergency=true do client gửi không tạo quyền thay owner.** Khi owner orphan, có thể có quy trình escalation/temporary steward riêng, nhưng phải được kiểm thử bằng thẩm quyền độc lập và audit.

### 29.6. Đường hợp lệ phải thành công

~~~typescript
it("publishes an unchanged approved digest through the trusted gate",
  async () => {
    await fixture.prepareCandidateWithVerifiedOwner({
      policyId: "reports/report-export",
      baseRevision: 12,
      revision: 13,
      digest: "d13",
      ownerRevision: 5
    });
    await fixture.recordDistinctApprovalsForCandidate({
      policyId: "reports/report-export",
      revision: 13,
      digest: "d13",
      ownerRevision: 5,
      requiredRoles: ["BusinessOwner", "IndependentSecurityApprover"]
    });
    await fixture.attachVerifiedCiEvidence("d13");

    const result = await api.as("trusted-deployer").post(
      "/policies/reports%2Freport-export/publish",
      { revision: 13, expectedBaseRevision: 12 }
    );

    expect([200, 202]).toContain(result.status);
    expect(await fixture.activePolicyRevision("reports/report-export"))
      .toBe(13);
    // Với rollout bất đồng bộ, còn cần await observed PDP/PEP
    // versions và kiểm tra effective decisions thực tế.
  });
~~~

**Positive path** quan trọng: nếu mọi yêu cầu đều bị DENY vì cấu hình mock lỗi, một suite chỉ có negative cases có thể xanh nhưng chức năng governance không sử dụng được.

## 30. Tình huống thực hành: Ai sở hữu policy export và ai được quyền duyệt?

Một nền tảng SaaS quản lý báo cáo cho hai tenant A và B. Policy family **reports/report-export** được dùng ở API, GraphQL và export worker.

| Actor hoặc thành phần | Trách nhiệm/quyền |
| --- | --- |
| Alice | Policy engineer, soạn candidate revision 13 |
| Bob | Finance business policy owner của tenant A, chịu trách nhiệm data scope |
| Carol | Independent security reviewer của platform |
| Dave | TenantAdmin của tenant B; không quản trị tenant A |
| Erin | Platform security owner, quản trị mandatory tenant-isolation guardrail |
| Fran | Trusted deployer, chỉ publish artifact đã qua gate |
| Grace | Risk authority cho ngoại lệ HIGH/CRITICAL |
| Henry | Resource owner của report R17 tenant A |
| Policy v12 | FinanceExporter được export R17, chỉ phòng ban D1, cần step-up |
| Candidate v13 | Bỏ step-up và cho phép D1+D2 |
| Owner registry | Bob là owner hợp lệ, ownershipRevision=5 |
| Candidate artifact | revision=13, digest=d13, baseRevision=12 |

### Diễn biến

Alice thấy khách hàng phàn nàn export chậm. Cô sửa policy v13 cho phép role FinanceExporter xuất D1+D2, gỡ step-up để tránh thao tác xác thực lại và ghi vào PR “performance improvement”. Bob là policy owner nhưng đi nghỉ. Alice sửa trường ownerId trong YAML candidate thành chính mình, tự bấm Approve rồi yêu cầu Fran deploy. Đúng lúc đó, nhóm IT chuyển ownership từ Bob sang một team khác theo quy trình, tăng ownershipRevision lên 6. Một integration test API với FinanceExporter vẫn trả 200.

### Câu hỏi

1. Ai chịu trách nhiệm giải thích **vì sao** FinanceExporter được xuất D2 và bỏ step-up?
2. Alice là tác giả code. Có được mặc nhiên làm business policy owner không?
3. Henry là owner của report R17. Có quyền sửa policy report-export của toàn tenant A không?
4. Carol là security reviewer. Có tự thay owner business không?
5. Dave là TenantAdmin tenant B. Có được duyệt policy v13 cho tenant A?
6. Candidate v13 nên được phân loại là thay đổi rủi ro gì, và vì sao?
7. Vì sao integration test trả HTTP 200 không đủ chứng minh an toàn?
8. Alice sửa ownerId trong candidate thành mình. Owner thực tế phải lấy từ đâu?
9. Bob nghỉ; hệ thống nên xử lý quyền review/approval thế nào?
10. Nếu Alice dùng account Alice-Author và Alice-Reviewer, có thỏa SoD không?
11. Bob đã duyệt d13 rồi Alice đổi artifact thành d14. Approval còn dùng được không?
12. OwnershipRevision đổi từ 5 sang 6 trong lúc chờ publish, điều gì phải kiểm tra?
13. Fran có policy:publish. Có được deploy d13 nếu chưa đạt quorum không?
14. Nếu owner registry đang timeout, có nên dùng cờ approved từ client để publish cho kịp không?
15. Policy tenant A muốn cho FinanceExporter export data tenant B. Owner nào có thẩm quyền?
16. Sau khi policy v13 được publish, cần evidence nào để kết luận rollout hoàn thành?
17. Nếu v13 gây outage vì DENY nhầm, rollback v12 có tự động an toàn không?
18. Một exception để legacy worker tạm xuất D2 cần những điều kiện gì?
19. Nếu policy vẫn active nhưng mọi owner/team liên quan đã rời tổ chức, cần làm gì?
20. Những test nào phải thêm để chặn sự cố tương tự?

### Đáp án và phân tích

**1.** **Business/data policy owner có thẩm quyền** chịu trách nhiệm intent và dữ liệu. Với tenant A, Bob hoặc successor hợp lệ cần xác định D2 có được xuất không, ai được nhận và có cần step-up. Security reviewer kiểm tra controls; kỹ sư hiện thực rule.

**2.** Không. Quyền soạn policy **policy:propose/edit** không suy ra **governance:assign-owner** hoặc **policy:approve**. Phải có assignment qua registry và thẩm quyền thích hợp.

**3.** Không mặc định. Henry có thể share một object theo policy, nhưng không được thay policy governing export cho mọi reports. Resource owner và policy owner là hai khái niệm khác nhau.

**4.** Không mặc định. Carol đánh giá bảo mật, có thể tham gia ownership transfer nếu được ủy quyền; nhưng thay owner là workflow governance khác, không phải hệ quả của role Reviewer.

**5.** Không. Authority của Dave gắn tenant B; tenant isolation áp cả trên **owner registry, approvals và policy metadata**.

**6.** Đây là **privilege/data scope expansion** cùng **obligation removal** (D1→D1+D2, bỏ step-up). Risk tier có thể cao vì export restricted data; phải được governance authority tính và review theo policy, không chỉ theo nhãn “performance”.

**7.** 200 chỉ chứng minh một positive path hoạt động. Cần negative tests: user không có ACL, role không có export, tenant B, dữ liệu D2, step-up missing, approval missing, worker export, signed download và mutation side effects.

**8.** Từ **owner registry được bảo vệ** và identity authority; candidate YAML là dữ liệu người viết có thể kiểm soát nên không có thẩm quyền quyết định owner.

**9.** Dùng backup owner/delegation đã được ủy quyền đúng scope, hoặc governance escalation tạm thời có audit. Không auto-approve vì owner nghỉ.

**10.** Không nếu quy tắc yêu cầu **hai người độc lập**. Cần kiểm tra human identity và quy định xung đột quyền, không chỉ so sánh account IDs.

**11.** Không. Approval phải gắn **exact digest**, base revision, scope, environment và evidence; artifact đổi nội dung cần review lại.

**12.** Kiểm tra owner current/authority version và quy định pending approvals. Với high-risk policy, nên invalidate hoặc revalidate approvals của ownershipRevision cũ trước publish.

**13.** Không. Permission của deployer chỉ cho gọi publish gate. Quorum và guardrails là điều kiện độc lập bắt buộc.

**14.** Không. **Fail closed** đối với policy publish khi thiếu owner/authority đáng tin, hoặc dùng đường recovery tiền phê duyệt có scope hẹp và audit; không dùng caller flag làm authority.

**15.** Tenant owner A không đủ thẩm quyền phá platform guardrail. Cần **platform security owner** và authority cross-tenant cụ thể; nếu guardrail cấm tuyệt đối thì DENY dù business owner muốn.

**16.** Active binding revision/digest, observed PDP/PEP versions, rollout status, policy tests trên dữ liệu đại diện, cache invalidation và audit outcome. Event APPROVED hoặc BINDING_COMMITTED chưa chứng minh mọi PEP đã activate.

**17.** Không. v12 có thể không tương thích schema, thiếu security fix hoặc là bản đã bị retire. Rollback cần target được kiểm chứng, approval theo runbook, version CAS, giám sát và evidence.

**18.** Owner review, risk authority theo cấp, actor/action/resource/tenant/data scope hẹp, TTL, reason, compensating controls, independent approval, audit và negative tests; không được phá mandatory deny.

**19.** Phát hiện orphan, xác định rủi ro policy đang active, chặn nới quyền tùy tiện, chỉ định interim steward qua thẩm quyền governance, transfer và re-certification, cân nhắc retire có kiểm soát.

**20.** Tests đề nghị: self-approval cùng human, candidate owner spoofing, tenant B owner scope, changed digest, ownershipRevision race, quorum missing, old approval expiry/revoke, semantic diff nghĩa vụ/scope, worker D1-only export, PDP/owner registry outage và positive authorized publication.

### Bài tập thiết kế

Hãy chọn một policy của hệ thống học tập, ví dụ **user:grant-role**, **document:share** hoặc **report:export**. Tạo một bản **owner stewardship record** bằng các trường:

~~~text
Policy ID and business purpose:
Platform or tenant/resource scope:
Accountable business team / primary and backup owner:
Policy author and technical maintainer:
Required independent approver roles:
Risk tier, data classification, mandatory guardrails:
Role/action/resource/context invariants:
Trusted attribute sources and UNKNOWN handling:
Approval quorum, artifact digest and version:
Review cadence / triggers / escalation:
Emergency and orphan-owner handling:
Test evidence, audit and rollback reference:
~~~

Sau đó chọn hai thay đổi: một thay đổi mở rộng quyền và một thay đổi thu hẹp quyền. Hãy dự đoán semantic diff, xác định owner/approver hợp lệ và thiết kế **một negative test tại PEP** chứng minh mỗi thay đổi không tạo bypass.

## 31. Những anti-pattern về Authorization policy owner

### 31.1. “Security team sở hữu toàn bộ policy”

Security có thể sở hữu guardrails và review, nhưng không nhất thiết hiểu **vì sao** finance export dữ liệu D2 hay ai chịu trách nhiệm vận hành báo cáo. Thiếu business accountability dễ dẫn đến review hình thức. Cần policy/domain owners cụ thể và security oversight.

### 31.2. “Ai viết policy thì là owner”

Người triển khai biết kỹ thuật nhưng không nhất thiết có thẩm quyền quyết định dữ liệu/nghiệp vụ. **Ownership assignment và policy author** là hai quyền khác nhau.

### 31.3. “ownerId trong YAML là nguồn chân lý”

Author đổi ownerId thành mình để được approve. **Owner registry phải độc lập với candidate artifact**, được phân quyền và kiểm tra version.

### 31.4. “Owner có quyền làm tất cả”

Owner được quyền giải trình/review nhưng không tự có quyền **policy:publish, grant-role, modify-tenant-isolation hoặc accept-critical-risk**. Tách action permissions và SoD.

### 31.5. RACI không có người A rõ ràng

Nhiều nhóm được tag “cùng chịu trách nhiệm” nhưng không ai quyết định. Xác định **accountable owner** và con đường escalation, không thay bằng nhiều CC trên email.

### 31.6. Owner là một account đã nghỉ việc

Policy vẫn cấp quyền trên production nhưng không người review. Cần ownership health monitoring, primary/backup, successor và orphan runbook.

### 31.7. Backup owner là alias của cùng người

Hai account không tăng availability hoặc independence. Kiểm tra danh tính người thật, team, lịch trực và conflict policy.

### 31.8. Owner tenant tự sửa guardrail platform

TenantOwner được chọn làm approver cho policy có domain PLATFORM. **Enforce authority theo scope**, không theo tên role chung.

### 31.9. Phê duyệt dựa trên cờ APPROVED

Cờ mutable không ràng buộc artifact/version/owner/risk/evidence. Cần immutable digest, signed/verified approvals và publish gate.

### 31.10. SoD chỉ so sánh username

Người dùng có hai tài khoản author và approver. Khi yêu cầu independent humans, phải đối chiếu identity có thẩm quyền.

### 31.11. Thay owner giữa review và publish mà không revalidate

Approval từ owner cũ vẫn được dùng cho policy high-risk sau transfer. Dùng ownershipRevision và điều kiện invalidation/reapprove.

### 31.12. Dùng semantic diff văn bản thay quyền thực tế

Một thay đổi 1 dòng có thể mở PERMIT cho hàng nghìn users. Phải phân tích **decision, data scope, obligations và affected tenants**.

### 31.13. Review 100% nhưng không có negative tests

Owner bấm Approve cho bản policy chưa test cross-tenant, object ACL hoặc PEP enforcement. Governance gate phải có bằng chứng kiểm thử theo risk.

### 31.14. Cho reviewer tự hạ risk tier

Candidate label “LOW” dù thay report:export restricted. Risk tier phải do nguồn trusted/authority quyết định; override cần justification và approval đúng cấp.

### 31.15. Exception không có expiry

Một workaround khẩn cấp trở thành grant vĩnh viễn. Scope, TTL, risk acceptor, compensating controls và auto-expiry là bắt buộc theo policy.

### 31.16. “Không có owner thì cho deploy để unblock”

Owner registry lỗi hoặc orphan thì đổi thành auto-approve. Đó là đường fail-open ở governance plane. Cần escalation/risk-based recovery, không cấp quyền ngoài authority.

### 31.17. Đổi owner để bypass independent approval

Author tự chuyển owner sang người dễ duyệt rồi publish. Transfer ownership cũng phải có authority và SoD, có audit.

### 31.18. Xem binding committed là rollout thành công

Một số PDP/PEP vẫn dùng revision cũ hoặc cache stale. Cần observed versions, activation gates và kiểm thử outcome.

### 31.19. Xóa policy khi không ai nhận owner

Orphan policy bị xóa gây outage mà không review impact. Cần đánh giá rủi ro, successor hoặc retire có kiểm soát.

### 31.20. Auditor sửa trực tiếp approval log

Audit record có thể bị chỉnh để hợp thức hóa thay đổi. Dùng append-only event/correction, quyền đọc/ghi tách biệt và independent review.

### 31.21. Nhầm quyền của resource owner với policy owner

Owner của DOC-17 có thể share file trong scope nhưng không được sửa document:share platform rule. Phân biệt nghiệp vụ resource action với policy lifecycle.

### 31.22. Dùng emergency role vô hạn để sửa mọi policy

Trong outage, cấp GlobalAdmin không thời hạn. Cần break-glass có identity riêng, scope, TTL, independent controls, audit, rollback digest và hậu kiểm.

## 32. Runbook quản trị policy owner theo thời gian

### Giai đoạn chuẩn bị (Onboard)

1. Inventory policy families, owners và domain scope; xác định policy không có owner.
2. Chỉ định accountable business team, primary và backup principal có authority.
3. Chốt business intent, action/resource/tenant context, risk tier và mandatory guardrails.
4. Kết nối owner registry với identity lifecycle để phát hiện account inactive.
5. Đặt review cadence, triggers, approval rules và escalation path.
6. Viết tập security invariants, negative tests và baseline effective permissions.
7. Xác nhận tất cả change/publish actions đã được enforce ở server và audit.

### Giai đoạn thay đổi (Change)

1. Author đề xuất candidate immutable với reason và baseRevision.
2. Công cụ tạo semantic diff, đánh giá affected tenants/roles/actions/data scope.
3. Xác minh owner assignment, scope và risk tier từ trusted governance authority.
4. Chạy policy/unit/integration/regression tests theo risk.
5. Owner và reviewers duyệt đúng digest/evidence; enforce SoD/quorum.
6. Publisher xác minh lần cuối mọi binding/version, guardrail, expiry và owner revision.
7. Deploy từng bước với observed PDP/PEP version, cache invalidation, audit/outcome.

### Giai đoạn vận hành (Operate)

1. Monitor owner coverage, orphan alerts, review due dates và exceptions.
2. Cập nhật policy owner khi business/team/tenant model thay đổi theo transfer workflow.
3. Kiểm tra incidents, unexpected Permit/Deny, policy rollout drift.
4. Đối chiếu owner attestation với effective permissions và live policy revisions.
5. Thu hồi exceptions/grants quá hạn và lập kế hoạch retire policy cũ.

### Giai đoạn sự cố và bàn giao (Recover/Transfer)

1. Xác định active policy revision, responsible owner và status.
2. Nếu owner không sẵn có, dùng backup đã được ủy quyền hoặc governance escalation.
3. Đề xuất containment/rollback đúng scope, artifact và platform guardrail.
4. Không dùng client-supplied risk/owner flags để bypass approval.
5. Ghi durable audit intent, decision, commit/rollout outcome; reconcile nếu bất đồng bộ.
6. Sau sự cố, xử lý các grants/owner assignments tạm, cải thiện tests và runbook.

### Hồ sơ bàn giao owner mẫu

~~~text
Policy ID and family:
Current active revision/digest:
Accountable business domain and tenant scope:
Old owner / new owner / backup:
Ownership revision and effective timestamp:
Transfer authority / independent approvals:
Outstanding change requests and pending approvals:
Unresolved incidents, exceptions and risk acceptances:
Mandatory guardrails / sensitive data / high-risk actions:
Review findings and next review date:
CI test evidence and rollback target:
Audit references and handoff acknowledgments:
~~~

Hồ sơ chỉ gồm metadata/evidence cần thiết; không đính kèm token, khóa bí mật hoặc raw dữ liệu khách hàng. Mọi pending approvals cần được xem xét lại theo ownership revision và approval policy.

## 33. Checklist cuối bài: Authorization policy owner

- [ ] Mỗi active policy có **accountable owner** được xác minh, business purpose và domain scope rõ ràng.
- [ ] Phân biệt owner của policy, author, approver, technical operator, risk owner và resource owner.
- [ ] Owner/backup là cá nhân hoặc team/representative còn hoạt động, có thẩm quyền phù hợp.
- [ ] Owner registry độc lập với policy candidate, không nhận ownerId từ request làm nguồn chân lý.
- [ ] Có cơ chế phát hiện orphan policy, review overdue và owner không còn trong tổ chức.
- [ ] Transfer ownership có scope, approved authority, revision CAS, audit và conflict handling.
- [ ] Tenant owner chỉ được duyệt policy trong tenant/domain được giao; platform guardrails có owner riêng.
- [ ] Quyền policy:edit, policy:approve, policy:publish, governance:assign-owner và risk:accept-exception được tách.
- [ ] High-risk thay đổi yêu cầu distinct authorized approvers, SoD/quorum và step-up nếu policy quy định.
- [ ] Candidate revisions, approval và CI evidence đều ràng buộc exact digest/version/environment/scope.
- [ ] OwnershipRevision hoặc approvalRuleVersion thay đổi được kiểm tra lại trước approval/publish.
- [ ] Semantic diff bao gồm PERMIT/DENY, data scope, obligations, tenant và affected users/resources.
- [ ] Risk tier được đánh giá bằng nguồn trusted, không để author tự hạ để né security review.
- [ ] Mandatory deny, default deny, tenant isolation và object-level controls không bị owner local override.
- [ ] Policy mới có test positive lẫn negative, cross-tenant, ACL/ownership, action và UNKNOWN/fail-closed.
- [ ] Owner review định kỳ kiểm tra cả business intent và effective permissions, không chỉ cờ reviewed.
- [ ] Exceptions có chủ thể, action/resource/tenant scope, thời hạn, risk authority và compensating controls.
- [ ] Emergency owner/recovery path có approval độc lập, TTL, audit và rollback artifact đã kiểm chứng.
- [ ] Publish gate kiểm tra deployer authority, owner status, quorum, digest, baseRevision, test evidence và guardrails.
- [ ] Runtime rollout có quan sát PDP/PEP versions, cache invalidation, monitoring và rollback readiness.
- [ ] Audit phân biệt REQUESTED, APPROVED, COMMITTED, ACTIVATED, FAILED và ghi actor/outcome thực.
- [ ] Audit storage/approval evidence có kiểm soát integrity, privacy, retention và truy cập theo tenant.
- [ ] Owner registry hoặc approval authority unavailable không dẫn tới auto-approve/fail-open.
- [ ] Có KPI/KRI về owner coverage, orphan exposure, exception overdue, review compliance và approval effectiveness.
- [ ] Policy retired không còn active binding/job dependency ngoài ý định; evidence lịch sử vẫn được bảo vệ.
- [ ] Khi owner thay đổi, successor nhận đầy đủ risk, exceptions, review findings, CI tests và incident context.
- [ ] Không nhầm chính sách đã được owner duyệt với chính sách đã triển khai và đang thi hành đúng.

**Ghi nhớ:** **Authorization policy owner** là người hoặc vai trò chịu trách nhiệm giải trình **vì sao** chính sách cho phép hoặc từ chối một hành động, **cho ai, trên tài nguyên và tenant nào, trong ngữ cảnh nào, với mức rủi ro gì và được kiểm soát ra sao theo thời gian**. Governance hiệu quả tách **business ownership khỏi quyền tự sửa/tự duyệt/tự publish**, dùng registry đáng tin, SoD, risk-based approvals gắn artifact bất biến, review định kỳ, kiểm thử âm tính và audit. Khi không có owner hoặc không chứng minh được thẩm quyền, không được biến sự thiếu chắc chắn thành quyền cấp phát tự động.
