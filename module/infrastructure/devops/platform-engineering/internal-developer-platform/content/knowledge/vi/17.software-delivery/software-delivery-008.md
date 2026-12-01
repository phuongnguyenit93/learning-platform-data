# Đặt cổng phê duyệt, kiểm tra chính sách và điều kiện phát hành

Một developer đã build <code>booking-api</code>, chạy các bài kiểm thử bắt buộc và publish image digest D vào registry. Staging chạy ổn định, nhưng khi yêu cầu đưa D lên production, hệ thống cần trả lời nhiều câu hỏi: artifact có nguồn gốc đáng tin không? Test evidence có gắn đúng digest không? Component có được phép phát hành vào environment này không? Thay đổi có cần approval của service owner, change manager hay security? Production change window có đang mở? Configuration revision có đáp ứng yêu cầu về IAM, network và secrets? Nếu canary không đạt SLO thì ai có quyền dừng rollout?

Một nút **Approve** đơn lẻ không thể trả lời tất cả. **Approval** là quyết định của người hoặc authority có thẩm quyền về một thay đổi cụ thể; **policy check** là việc đánh giá điều kiện có thể tự động hóa; **release gate** kết hợp các kết quả đó để cho phép, chặn hoặc yêu cầu thêm bằng chứng trước một hành động phát hành. Ba khái niệm phải liên kết nhưng vẫn có semantics riêng.

Trong một **Internal Developer Platform (IDP)**, các cổng này cần trở thành một phần của golden path: developer nhận được lý do rõ ràng khi bị chặn, approver biết chính xác đang duyệt artifact/config/target nào, hệ thống thực thi lại những điều kiện quan trọng tại backend, và mọi quyết định đều có thể truy vết.

Bài thuộc chương **Phân phối phần mềm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Module hướng tới việc thiết kế IDP như **một sản phẩm nội bộ** giúp developer tự tạo service, cấp tài nguyên và triển khai qua lộ trình chuẩn, kết hợp service catalog, template, self-service API, guardrail, vận hành nền tảng và đo trải nghiệm nhà phát triển. Bài này tập trung vào **thiết kế release governance có thể vận hành được**: policy-as-code, approval workflow, điều kiện phát hành, ngoại lệ, audit và kiểm soát tại điểm thực thi.

Các resource <code>idp.example/v1</code>, endpoint, policy và code bên dưới là **ví dụ kiến trúc**, không phải chuẩn API hay policy engine chính thức của nhà cung cấp nào.

> **Nguyên tắc:** Mỗi quyết định phát hành phải gắn với **artifact digest, target environment, configuration revision, evidence, policy version và actor** cụ thể. Một approval không biến evidence sai thành đúng; một policy pass không thay thế approval mà tổ chức yêu cầu; và một nút xanh trong portal không thay enforcement tại hệ thống thực thi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **policy evaluation**, **approval**, **release eligibility**, **deployment admission** và **post-deploy verification**.
2. Thiết kế release gate theo component, environment class, service criticality và loại thay đổi.
3. Xác định inputs đáng tin: source, builder, artifact digest, test evidence, SBOM, provenance, signature, configuration và target.
4. Viết policy rules có kết quả Allow, Deny, RequireApproval, NeedEvidence hoặc Unknown.
5. Tách quyền yêu cầu phát hành, quyền đánh giá policy, quyền phê duyệt và quyền thực thi.
6. Áp dụng separation of duties, least privilege, approval scope và expiry.
7. Tích hợp native branch protection, GitOps checks, CD approvals và runtime admission.
8. Thiết kế change window, risk-based approval, waiver/exception và break-glass.
9. Re-evaluate khi artifact, config, policy, target hoặc evidence thay đổi.
10. Xử lý policy service unavailable, stale evidence, duplicate approvals và concurrent release requests.
11. Lưu decision record/audit đủ để giải thích tại sao một release được cho phép hoặc bị chặn.
12. Kiểm thử policy positive/negative, backend bypass, approval scope và post-deploy gates.
13. Đo thời gian phê duyệt, tỷ lệ chặn có ích, exception debt và chất lượng trải nghiệm developer.

## 2. Tình huống xuyên suốt: booking-api chuẩn bị lên production

Giả sử <code>booking-api</code> thuộc <code>team-rentals</code>, có artifact digest D được tạo bởi trusted CI từ protected commit C. Unit và contract tests đã pass; image có provenance, SBOM và signature. Staging đã chạy smoke/integration checks với config S. Developer muốn phát hành D với config P tới production.

Một release gate có thể kiểm tra:

- Component owner và caller có quyền request production release không?
- Artifact D còn tồn tại, chưa bị quarantine và đúng repository không?
- Provenance có subject digest D và trusted builder không?
- Required test reports có gắn đúng source/build/artifact subject không?
- Vulnerability/license policy theo service class có đạt không?
- Configuration P có đúng environment, workload identity, secret refs, network và resource class không?
- Change có cần approval, có đúng approver và change window không?
- Production target có đủ capacity, registry pull permission và rollout capability không?
- Native CD/admission có cưỡng chế cùng những guardrail trọng yếu không?

~~~mermaid
flowchart TD
    REQ["Promotion request: D + P + production"] --> AUTH["Caller / ownership / target authorization"]
    AUTH --> ART["Artifact digest and registry verification"]
    ART --> EVID["Provenance, signature, SBOM, tests"]
    EVID --> CFG["Configuration and environment policy"]
    CFG --> RISK["Risk evaluation"]
    RISK --> APPROVAL{"Approval required?"}
    APPROVAL -->|"Yes"| WAIT["Authorized approval workflow"]
    APPROVAL -->|"No"| DECIDE["Release decision"]
    WAIT --> DECIDE
    DECIDE -->|"Allowed"| ADMIT["Native CD / admission gate"]
    DECIDE -->|"Denied or incomplete"| BLOCK["Block + reason + next action"]
    ADMIT --> ROLL["Progressive rollout"]
    ROLL --> POST["Post-deploy health / SLO gate"]
    POST --> READY["Release operation complete"]
~~~

**Release eligibility** có thể được xác nhận trước khi deploy; **deployment Ready** chỉ được kết luận sau khi hệ thống thực thi và runtime quan sát revision đạt điều kiện.

## 3. Phân biệt năm lớp quyết định

| Lớp | Câu hỏi | Chủ thể chính | Ví dụ kết quả |
| --- | --- | --- | --- |
| **Policy evaluation** | Các điều kiện tự động có đạt không? | Policy engine/authority | Pass, Deny, NeedEvidence |
| **Approval** | Người có thẩm quyền có chấp thuận thay đổi này không? | Approver/change authority | Approved, Rejected, Expired |
| **Release eligibility** | Artifact/config có đủ điều kiện cho target không? | Release service | Eligible, Blocked |
| **Deployment admission** | Backend có cho phép áp dụng workload không? | CD/admission/runtime policy | Admitted, Denied |
| **Post-deploy verification** | Revision đã chạy và đạt health chưa? | CD/runtime/monitoring | Ready, Degraded, Failed, Unknown |

### 3.1. Policy pass không đồng nghĩa release approved

Một artifact có thể đạt toàn bộ kiểm tra kỹ thuật nhưng production vẫn yêu cầu change approval. Ngược lại, một change manager có thể chấp thuận lịch triển khai nhưng không được quyền bỏ qua signature invalid hoặc artifact digest mismatch.

### 3.2. Approval không đồng nghĩa deployment thành công

Approver chấp thuận D+P tới production. Sau đó registry pull có thể thất bại, controller không sync hoặc canary vi phạm SLO. Approval chỉ cho phép tiến hành trong scope đã duyệt.

### 3.3. Release eligibility không đồng nghĩa service healthy

Một artifact có thể eligible nhưng chưa được deploy; service đang chạy bản cũ vẫn healthy. Cần tách release view khỏi service health view.

## 4. Release gate là một hợp đồng sản phẩm

Một release gate không nên là danh sách checkbox tùy tiện được nhúng trong portal. Nó là **contract được version hóa** giữa developer, service owner, platform, security, approver và hệ thống thực thi.

Một contract cần công bố:

- **Scope:** component, tenant, environment, service class, artifact kind.
- **Inputs:** artifact digest, source/build refs, evidence, config revision, change context.
- **Rules:** điều kiện bắt buộc, ngưỡng, ngoại lệ được phép.
- **Decision semantics:** Allow, Deny, RequireApproval, NeedEvidence, Unknown.
- **Authority:** ai được thay policy, ai đánh giá, ai phê duyệt.
- **Enforcement:** policy được kiểm tra ở portal, Git, CD, admission hay nhiều lớp.
- **Lifecycle:** expiry, revalidation, revocation và post-deploy checks.
- **Diagnostics:** reason code, owner, next action và native evidence links.
- **Audit:** policy version, input snapshot/reference, actor, timestamp, decision.

### 4.1. Developer-facing contract

Developer cần biết **cần đạt gì và sửa ở đâu**. Không nên yêu cầu họ hiểu mọi policy engine internals. Portal có thể hiển thị:

- Điều kiện đạt.
- Điều kiện chưa đạt.
- Điều kiện đang chờ evidence/approval.
- Điều kiện không áp dụng và lý do.
- Người/nhóm có quyền xử lý.
- Link tới test report, config diff, approval hoặc runbook.

### 4.2. Platform-facing contract

Platform cần biết policy thực sự được enforce ở đâu, nếu một caller bypass portal thì điều gì ngăn release, và khi policy service down thì backend phản ứng thế nào.

## 5. Phân loại gate: bắt buộc, có điều kiện và hậu triển khai

| Loại gate | Ví dụ | Thời điểm |
| --- | --- | --- |
| **Identity/authorization** | Caller sở hữu component và có quyền target | Trước request/admission |
| **Artifact integrity** | Digest tồn tại, immutable, subject đúng | Trước promotion/deploy |
| **Supply-chain trust** | Trusted builder, provenance, signature | Trước release |
| **Quality** | Required tests, code analysis, contract checks | Trước release |
| **Security/compliance** | Vulnerability, license, data classification | Trước release hoặc reevaluation |
| **Configuration** | IAM, network, secrets, resource bounds | Trước deployment |
| **Change governance** | Approval, change window, separation of duties | Trước production action |
| **Capacity/readiness** | Quota, target availability, registry replication | Trước dispatch |
| **Deployment admission** | Native policy chấp nhận workload | Tại điểm thực thi |
| **Progressive delivery** | Canary metrics, rollout health | Trong rollout |
| **Post-deploy** | SLO, smoke, business checks | Sau rollout |

Không phải mọi gate đều cần chạy ở cùng một thời điểm. Ví dụ, capacity có thể thay đổi giữa lúc approval và lúc dispatch; vì vậy cần recheck gần thời điểm thực thi.

### 5.1. Fail closed hay fail open?

Đối với các điều kiện bảo vệ cốt lõi như artifact integrity, caller authorization và production trust, không nên cho phép triển khai khi không thể xác minh. Với một tín hiệu telemetry không bắt buộc hoặc một dịch vụ tư vấn rủi ro, policy có thể cho phép tiếp tục theo quy tắc đã công bố. Mỗi gate cần định nghĩa hành vi khi input Unknown/unavailable.

### 5.2. Không dùng một “quality score” thay toàn bộ policy

Điểm tổng hợp 92/100 có thể che một lỗi nghiêm trọng như signer không tin cậy. Các điều kiện **hard deny**, **approval-required** và **advisory** cần tách rõ. Không cộng điểm để biến vi phạm không thể miễn trừ thành pass.

## 6. Inputs và evidence phải có nguồn đáng tin

Release policy chỉ tốt khi dữ liệu đầu vào có integrity và đúng subject.

| Input | Nguồn có thẩm quyền | Cần xác minh |
| --- | --- | --- |
| Component/owner | Service catalog/directory | Canonical ID, owner active, tenant |
| Source commit | Git/source provider | Full commit, repository, branch protection/review |
| Build run | CI engine | Native run ID, builder identity, profile |
| Artifact digest | Registry | Object exists, digest, repository, immutable identity |
| Test reports | Trusted test runner/evidence store | Subject, profile, result, timestamp |
| Provenance | Attestation/verifier | Subject digest, builder, inputs, signer |
| SBOM | Trusted generator/scanner | Subject digest, format, tool/version, scope |
| Signature | Signature verifier/trust store | Cryptographic validity, signer trust, revocation |
| Vulnerability findings | Scanner/advisory source | Scan time, severity policy, exceptions |
| Configuration revision | GitOps/deployment config source | Exact revision, target, resolved policy |
| Approval | Approval authority | Actor, role, scope, expiry, decision |
| Environment | Catalog/platform control plane | Criticality, region, data class, policy version |

### 6.1. Không tin Boolean do caller tự khai

Những field như <code>testsPassed=true</code>, <code>signatureVerified=true</code>, <code>productionApproved=true</code> hoặc <code>runtimeReady=true</code> không được coi là bằng chứng nếu chúng đến từ request của developer. Request chỉ nên chứa refs/intent; trusted services đưa ra conclusions.

### 6.2. Subject binding

Một test report gắn commit C không tự chứng minh image D đã được smoke test. Provenance gắn D1 không xác nhận D2. Approval cho D+P19 không mặc nhiên cho phép D2+P19 hoặc D+P20. Mỗi evidence/decision cần subject và scope rõ.

### 6.3. Freshness và evidence expiry

Một scan vulnerability có thể hết độ mới theo policy; một test report có thể vẫn hợp lệ cho digest bất biến; một approval có thể hết hạn khi change window đóng. Không dùng một TTL chung cho mọi evidence. Ghi <code>issuedAt</code>, <code>evaluatedAt</code>, <code>validUntil</code> khi phù hợp.

### 6.4. Khi nguồn evidence không khả dụng

Nếu verifier không truy cập được signature store, kết quả là Unknown hoặc policy service unavailable, không phải Verified. Cần có quy định rõ cho từng loại gate, và ghi lại việc decision bị trì hoãn/chặn vì nguồn nào.

## 7. Risk-based policy: cùng artifact, mức gate khác nhau

Một service sandbox và một service xử lý dữ liệu quan trọng không nhất thiết cần cùng quy trình phê duyệt. Policy có thể dựa trên:

- Service criticality/business impact.
- Data classification và regulatory scope.
- Environment: development, staging, production, region.
- Exposure: internal, partner-facing, public.
- Artifact trust và build provenance.
- Mức độ thay đổi: code, config, IAM, network, schema, secrets.
- Blast radius: replicas, tenants, regions, traffic.
- Thời điểm: change window, freeze, incident.
- Lịch sử exception và control effectiveness.

### 7.1. Ví dụ ma trận risk class

| Class minh họa | Điều kiện | Approval | Rollout |
| --- | --- | --- | --- |
| **Sandbox** | Non-production, dữ liệu thử nghiệm | Có thể self-service | Direct/basic |
| **Standard internal** | Nội bộ, tác động giới hạn | Owner/team approval theo policy | Rolling |
| **Business critical** | Ảnh hưởng core workflow | Change approval, stronger evidence | Canary/progressive |
| **Sensitive data** | Data classification cao | Security/data owner approval khi cần | Restricted target + monitoring |
| **Emergency** | Incident cần khôi phục nhanh | Break-glass có scope/expiry | Controlled canary/mitigation |

Đây là ma trận ví dụ. Tổ chức cần xác định tiêu chí phân loại và người sở hữu policy. Không suy ra service criticality chỉ từ tên service hoặc namespace.

### 7.2. Risk không chỉ là điểm số

Có thể dùng risk score để chọn approval path hoặc mức quan sát, nhưng hard constraints vẫn phải giữ. Ví dụ, một service có risk score thấp vẫn không được deploy artifact có digest mismatch.

### 7.3. Change type ảnh hưởng gate

| Change type | Rủi ro cần xem xét |
| --- | --- |
| Image digest update | Source/build/evidence, vulnerability, runtime compatibility |
| Config-only | Feature behavior, endpoint, resource, policy |
| IAM/permission | Privilege escalation, blast radius |
| Network exposure | Public ingress, data path, trust boundary |
| Secret reference/rotation | Availability, credential scope, reload behavior |
| Database migration | Compatibility, locking, backup, rollback |
| Policy change | Phạm vi control thay đổi, approver independence |
| Multi-region rollout | Replication, residency, failover, capacity |

Không áp cùng gate cho mọi loại thay đổi; nhưng phải nhận diện đúng loại thay đổi và ngăn caller tự khai sai để giảm kiểm soát.

## 8. Policy-as-code: rules rõ, có version và test

Policy-as-code giúp lưu rule trong source có review, test, version và audit. Một policy engine có thể nhận input chuẩn hóa và trả decision cùng violations. Không cần chọn một vendor cụ thể để hiểu contract.

### 8.1. Input model minh họa

~~~json
{
  "request": {
    "componentRef": "component:org-rental/booking-api",
    "environmentRef": "environment:org-rental/production",
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
    "requestedBy": "user:org-rental/developer-42",
    "changeRef": "change:org-rental/change-42"
  },
  "artifact": {
    "registryVerified": true,
    "provenanceVerified": true,
    "trustedBuilder": true,
    "signatureTrusted": true,
    "requiredTestsPassed": true,
    "criticalVulnerabilities": 0
  },
  "environment": {
    "class": "production",
    "changeWindowOpen": true,
    "approvalRequired": true
  },
  "approval": {
    "status": "Pending"
  }
}
~~~

Đây là **input đã được trusted adapters xác minh**, không phải payload mà developer được phép tự gửi. Mỗi Boolean cần trace về source/evidence.

### 8.2. Decision schema

~~~json
{
  "decision": "RequireApproval",
  "policyRef": "policy:org-rental/release-prod-v5",
  "policyVersion": "5",
  "evaluatedAt": "2026-12-01T10:00:00Z",
  "subject": {
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "environmentRef": "environment:org-rental/production",
    "configurationRevisionRef": "config-revision:org-rental/booking-production-19"
  },
  "violations": [],
  "requirements": [
    {
      "type": "ProductionChangeApproval",
      "status": "Pending",
      "approverRole": "change-manager"
    }
  ]
}
~~~

### 8.3. Ví dụ policy logic dạng pseudocode

~~~text
evaluateRelease(input):
  if not callerAuthorized(input.request):
      return Deny("CALLER_NOT_AUTHORIZED")

  if not registryDigestVerified(input.artifact):
      return Deny("ARTIFACT_NOT_VERIFIED")

  if not provenanceTrustedForSubject(input.artifact):
      return Deny("PROVENANCE_NOT_TRUSTED")

  if not requiredEvidencePresentAndFresh(input.artifact):
      return NeedEvidence("REQUIRED_EVIDENCE_MISSING")

  if hasNonWaivableCriticalFinding(input.artifact):
      return Deny("NON_WAIVABLE_SECURITY_FINDING")

  if not configurationAllowed(input.request, input.environment):
      return Deny("CONFIGURATION_POLICY_DENIED")

  if input.environment.class == "production":
      if not input.environment.changeWindowOpen:
          return Deny("CHANGE_WINDOW_CLOSED")
      if approvalRequired(input) and not approvalValid(input.approval):
          return RequireApproval("PRODUCTION_APPROVAL_REQUIRED")

  return Allow("RELEASE_POLICY_SATISFIED")
~~~

Pseudocode mô tả logic, không phải ngôn ngữ policy engine có thể chạy trực tiếp. Cần test các nhánh, đặc biệt Unknown, missing fields và revocation.

### 8.4. Policy evaluation phải có tính xác định

Cùng input snapshot và policy version nên tạo cùng decision, trừ khi policy phụ thuộc một tín hiệu có thời gian/biến động được khai báo. Nếu gọi vulnerability service live, ghi dữ liệu/scan version/time đã dùng để có thể giải thích kết quả sau này.

## 9. Các loại decision: Allow, Deny, NeedEvidence, RequireApproval và Unknown

| Decision | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| **Allow** | Các điều kiện hiện tại đạt trong scope | Có thể tiếp tục tới deployment admission |
| **Deny** | Có điều kiện không thể/không được miễn theo policy | Sửa vi phạm hoặc dùng quy trình appeal được phép |
| **NeedEvidence** | Thiếu bằng chứng bắt buộc hoặc evidence chưa đủ mới | Chạy kiểm tra, đồng bộ report |
| **RequireApproval** | Policy yêu cầu một quyết định con người/authority | Gửi đúng approval workflow |
| **Unknown** | Không đủ dữ liệu hoặc authority unavailable | Retry/reconcile hoặc giữ blocked theo policy |

### 9.1. Unknown không được tự map thành Allow

Nếu policy service hoặc verifier unavailable, release phải xử lý theo risk class và fail mode đã công bố. Với production trust/integrity gate, thường phải chặn dispatch cho tới khi xác minh được. Không giả rằng “không thấy lỗi” đồng nghĩa “đạt”.

### 9.2. Deny khác NeedEvidence

Artifact thiếu test report có thể được bổ sung evidence; signer không nằm trong trust policy có thể là hard deny. UI cần phân biệt việc developer có thể tự khắc phục với việc cần policy/security owner.

### 9.3. Decision có thể thay đổi theo thời gian

Một release request hôm nay là NeedEvidence, sau khi scan hoàn tất có thể được đánh giá lại. Một approval có thể Pending rồi Approved/Expired. Không sửa lịch sử decision cũ; tạo evaluation/transition mới với correlation.

## 10. Approval workflow: ai được duyệt điều gì?

Approval phải có **actor, role, scope, reason, subject, timestamp và validity**. “Có người bấm nút” không đủ để chứng minh có quyết định hợp lệ.

### 10.1. Các vai trò có thể tham gia

| Vai trò | Trách nhiệm | Giới hạn |
| --- | --- | --- |
| Requester/developer | Yêu cầu release, cung cấp change context | Không tự approve nếu separation-of-duties yêu cầu |
| Service owner | Đánh giá tác động và readiness của service | Không tự miễn mọi security control |
| Change manager | Duyệt thời điểm/phạm vi production change | Không sửa provenance/test result |
| Security approver | Duyệt exception hoặc control liên quan security theo quyền | Không biến hard-deny thành pass ngoài authority |
| Data owner | Duyệt data classification/access changes | Không duyệt thay mọi team |
| Platform operator | Xác nhận capacity/operational readiness | Không mặc định là business owner |
| Incident commander | Điều phối break-glass trong incident | Scope và expiry phải rõ |
| Policy owner | Thay đổi rule/version | Cần review/audit độc lập theo governance |

Một người có thể giữ nhiều vai trò trong tổ chức, nhưng policy cần quy định khi nào **không được tự phê duyệt yêu cầu của chính mình**.

### 10.2. Separation of duties

Với production/sensitive changes, có thể yêu cầu:

- Requester khác approver.
- Approver có role và scope phù hợp.
- Người thay policy không tự duyệt exception của policy đó nếu rủi ro cao.
- Approval của service owner không thay approval của data/security owner khi policy yêu cầu.
- Break-glass có người xác nhận độc lập hoặc hậu kiểm bắt buộc nếu tình huống không cho phép hai người cùng tham gia.

Không đặt quy tắc hai người cho mọi sandbox change nếu nó không giảm rủi ro tương ứng; áp dụng theo class.

### 10.3. Approval quorum và nhiều nhóm

Một change có thể cần **tất cả** approvals (AND) hoặc **một trong các role được chỉ định** (OR). Ví dụ, IAM change cần security owner **và** service owner; change thường chỉ cần một authorized production approver. Quorum phải rõ trước khi request được tạo.

## 11. Approval phải gắn với subject và scope cụ thể

Một approval record minh họa:

~~~yaml
apiVersion: idp.example/v1
kind: ReleaseApproval
metadata:
  id: approval-booking-prod-42
  tenant: org-rental
spec:
  subject:
    componentRef: component:org-rental/booking-api
    artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    configurationRevisionRef: config-revision:org-rental/booking-production-19
    environmentRef: environment:org-rental/production
    releaseRequestRef: release-request:org-rental/booking-prod-42
  approver:
    principalRef: user:org-rental/change-manager-7
    roleRef: role:org-rental/production-change-approver
  decision: Approved
  reason: "Change reviewed; staging verification and rollback plan available."
  validFrom: "2026-12-01T10:00:00Z"
  validUntil: "2026-12-01T12:00:00Z"
status:
  phase: Active
  recordedAt: "2026-12-01T10:00:00Z"
~~~

Các giá trị là ví dụ. Một approval chung kiểu “booking-api được deploy production” quá rộng nếu không gắn artifact/config/change/expiry.

### 11.1. Thay đổi subject phải revalidate

Nếu digest D chuyển thành D2, config P19 thành P20, target đổi region hoặc policy yêu cầu approval mới, approval cũ không tự áp dụng. Một số thay đổi metadata không làm tăng risk có thể không cần phê duyệt lại, nhưng quy tắc phải được định nghĩa rõ.

### 11.2. Approval expiry

Approval có thể hết hạn do change window, evidence stale, release bị trì hoãn hoặc risk context đổi. Sau expiry, phải re-evaluate/re-approve theo policy; không dùng token approval vô thời hạn.

### 11.3. Revocation

Approver hoặc authority có thể thu hồi approval trước dispatch nếu phát hiện thông tin mới. Nếu rollout đã bắt đầu, revocation cần xác định hành động tiếp theo: pause, abort, rollback hay incident review; không giả rằng xóa approval record sẽ tự đảo ngược runtime.

## 12. Change window, freeze và lịch phát hành

Change window là một **điều kiện thời gian** của policy, không phải chỉ một lịch hiển thị trong calendar.

Cần xác định:

- Time zone chuẩn, cách xử lý DST và clock source.
- Environment/region áp dụng.
- Loại change được phép trong window.
- Blackout/freeze periods.
- Người có quyền mở/đóng ngoại lệ.
- Thời gian tối đa giữa approval và dispatch.
- Cách xử lý deployment bắt đầu trước khi window đóng nhưng kết thúc sau đó.
- Emergency exception và audit.

### 12.1. Check window tại lúc nào?

Một release có thể được approve lúc 10:00, nhưng backend dispatch lúc 12:15 khi window đóng. Cần policy quy định **approval time** hay **dispatch/admission time** là điểm quyết định. Với production, thường phải recheck gần thời điểm dispatch và có quy tắc rõ cho rollout đang diễn ra.

### 12.2. Freeze không phải lệnh cấm mọi hoạt động

Một freeze có thể chặn feature release nhưng cho phép security fix hoặc reliability remediation. Policy cần phân biệt change type và authority, không để mọi developer tự gắn nhãn emergency.

### 12.3. Thời gian ở nhiều vùng

Lưu timestamp dạng UTC và timezone/region context cần thiết. Hiển thị local time cho người dùng nhưng decision/audit phải có thời gian chuẩn không nhập nhằng.

## 13. Pre-deploy policy gates: kiểm tra theo từng miền

### 13.1. Artifact và supply-chain trust

- Digest tồn tại, immutable và đúng repository.
- Artifact record liên kết đúng component/build run.
- Provenance subject digest khớp.
- Builder identity/trust root được chấp nhận.
- Signature hợp lệ và signer chưa bị revoke.
- SBOM có subject/tool/scope rõ.
- Required tests pass với subject phù hợp.
- Artifact không bị quarantine.
- Multi-platform variants được kiểm chứng theo target architecture.

### 13.2. Security và license

- Vulnerability severity và exploitability theo policy.
- Base image/dependency allowlist hoặc denylist nếu có.
- License obligations theo loại artifact và distribution scope.
- Secrets scanning và artifact leakage checks.
- Image configuration: user, capabilities, privileged mode, filesystem, ports.
- Admission constraints và runtime security profile.
- Scan freshness, exception expiry và remediation SLA.

### 13.3. Configuration và environment

- Component/environment mapping chính xác.
- Namespace/account/project và region được phép.
- Workload identity, IAM permissions theo least privilege.
- Network ingress/egress và service exposure.
- Secret refs tồn tại, đúng scope, không chứa plaintext.
- Resource requests/limits/quota và policy bounds.
- Data classification/residency và dependency bindings.
- Configuration revision đã được version/pin.

### 13.4. Operational readiness

- Target controller/API reachable.
- Registry mirror có digest và pull rights.
- Quota/capacity đủ.
- Health probes/metrics/alerts/runbook đã khai báo.
- On-call/support owner resolve được.
- Rollback/forward-fix plan phù hợp data/schema.
- Change window/maintenance constraints hợp lệ.

### 13.5. Không biến mọi advisory thành blocker

Policy nên phân loại **HardBlock**, **ApprovalRequired**, **Warning** và **Informational**. Một vulnerability finding có thể cần block theo criticality; một warning về optional metadata có thể cho phép tiếp tục. Mức độ phải dựa trên risk policy đã được owner duyệt, không do developer chọn khi request.

## 14. Policy cho vulnerability và security findings

Một finding cần context, không chỉ severity label:

- Package/image layer và version.
- Artifact digest/subject.
- Scanner/database version và scan time.
- CVE/advisory và severity.
- Exploitability/known exploitation nếu có dữ liệu đáng tin.
- Reachability/usage context nếu công cụ hỗ trợ.
- Fix availability và upgrade path.
- Environment/service criticality.
- Existing exception/mitigation và expiry.

### 14.1. Không có một threshold đúng cho mọi service

Production internet-facing và sandbox nội bộ có thể có remediation window khác nhau; nhưng policy không được hạ hard controls chỉ để đạt thời gian release. Công bố ngưỡng theo service class và loại finding.

### 14.2. Scan mới có thể thay decision cũ

Một digest D có thể đã pass scan tuần trước nhưng có advisory mới hôm nay. Khi release evaluation mới, hệ thống cần scan/reevaluate theo freshness policy. Giữ decision lịch sử cùng scanner/policy version để audit.

### 14.3. Exception phải có mitigation

Nếu policy cho phép waiver đối với một finding có thể miễn, cần ghi finding ID, digest, lý do, risk owner, mitigation, scope, expiry và remediation ticket. Không tạo một waiver “ignore all vulnerabilities” cho cả repository.

### 14.4. Non-waivable findings

Một số điều kiện nên không thể miễn theo quy trình thông thường, ví dụ digest mismatch, signer bị thu hồi vì compromise hoặc artifact đến từ builder không được phép. Nếu tổ chức có emergency override, phải định nghĩa authority, risk acceptance và hậu kiểm riêng; không gọi đó là policy pass.

## 15. Configuration policy: release không chỉ là image

Một artifact D được build đúng vẫn có thể được cấu hình sai trong production.

~~~yaml
apiVersion: idp.example/v1
kind: ConfigurationPolicyResult
metadata:
  id: booking-prod-config-check-42
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  configurationRevisionRef: config-revision:org-rental/booking-production-19
  checks:
    - name: workload-identity
      result: Pass
    - name: public-ingress
      result: Pass
    - name: secret-reference-scope
      result: Pass
    - name: resource-quota
      result: Pass
    - name: database-binding
      result: Pass
status:
  decision: Allowed
  policyRevisionRef: policy:org-rental/workload-prod-v6
~~~

### 15.1. Config approval khác artifact approval

Nếu approver duyệt D+P19, thay P19 thành P20 có thể làm decision không còn hợp lệ. Nếu P20 chỉ đổi một trường không ảnh hưởng risk, policy có thể cho phép re-evaluation tự động. Cần xác định field classification/impact, không chỉ so file path.

### 15.2. Secrets và credential rotation

Policy có thể xác nhận secret reference tồn tại, đúng namespace và version/rotation policy; không cần đọc plaintext. Nếu secret rotate sau approval, đánh giá xem có cần reapprove hay chỉ cần runtime health/reconciliation. Không ghi secret value vào approval snapshot.

### 15.3. Policy drift

Một environment có thể nhận policy revision mới trong khi DeploymentIntent không đổi. Nếu policy mới chặn config hiện tại, cần hiển thị **policy non-compliant** và quy trình remediation. Không giả rằng release approval cũ vĩnh viễn miễn mọi thay đổi policy.

## 16. Risk-based approval workflow

Một workflow minh họa:

~~~mermaid
flowchart TD
    REQUEST["Release request"] --> CLASS["Resolve service criticality/change type"]
    CLASS --> CHECK["Run non-human policy checks"]
    CHECK --> BLOCK{"Hard violation?"}
    BLOCK -->|"Yes"| DENY["Deny + remediation"]
    BLOCK -->|"No"| NEED{"Evidence missing?"}
    NEED -->|"Yes"| EVID["Request evidence"]
    NEED -->|"No"| RISK["Evaluate approval requirements"]
    RISK --> AUTO{"Auto-approval allowed?"}
    AUTO -->|"Yes"| ELIGIBLE["Eligible"]
    AUTO -->|"No"| APPROVERS["Resolve required approver roles"]
    APPROVERS --> APPROVE["Approval decision"]
    APPROVE --> REVALIDATE["Revalidate subject, policy and time"]
    REVALIDATE --> ELIGIBLE
    ELIGIBLE --> DISPATCH["Deployment admission"]
~~~

### 16.1. Auto-approval có giới hạn

Một staging deployment có thể tự động được duyệt khi artifact trust, tests và config policy đạt. Production auto-approval chỉ hợp lệ khi risk policy/organizational authority cho phép, không phải do developer bật checkbox.

### 16.2. Approver resolution

Tìm approver từ ownership/directory và policy roles, không hardcode email cá nhân trong template. Nếu không tìm được approver, request phải hiển thị <code>ApproverUnresolved</code> và đường escalation tới governance owner.

### 16.3. Approval delegation

Delegation có thể hữu ích khi người duyệt nghỉ phép, nhưng phải có scope, thời gian, role tương đương và audit. Không cho mọi team member tự nâng quyền mình thành production approver.

## 17. Approval lifecycle và trạng thái

| State | Ý nghĩa | Hành động |
| --- | --- | --- |
| <code>NotRequired</code> | Policy không yêu cầu approval | Tiếp tục nếu các gate khác đạt |
| <code>Pending</code> | Đang chờ người có quyền | Notify/track SLA |
| <code>Approved</code> | Được duyệt đúng subject/scope | Revalidate trước dispatch |
| <code>Rejected</code> | Bị từ chối | Hiển thị reason và request path nếu phù hợp |
| <code>Expired</code> | Quá hạn | Re-request/reapprove |
| <code>Revoked</code> | Authority thu hồi | Pause/reevaluate tùy execution phase |
| <code>Superseded</code> | Request/revision mới thay thế | Dẫn tới request hiện hành |
| <code>Unknown</code> | Không xác minh được approval source | Không tự coi approved |

### 17.1. Một approval record không phải mutable checkbox

Mỗi quyết định nên được lưu thành event/record có actor, timestamp, scope, reason và policy reference. Nếu approval thay đổi từ Pending sang Approved, giữ history của transition; không chỉ ghi đè một Boolean.

### 17.2. Duplicate approval events

Webhook approval có thể đến hai lần. De-duplicate theo provider event/decision ID và giữ idempotency. Một event Approved cũ không được ghi đè decision Revoked mới hơn nếu native source xác nhận revocation.

### 17.3. Revalidation trước dispatch

Ngay trước deployment admission, xác minh:
- Approval còn hiệu lực.
- Artifact digest và config revision không đổi.
- Target và policy version phù hợp.
- Change window còn mở theo rule.
- Không có quarantine/revocation mới.
- Backend/native controls vẫn cho phép.

## 18. Separation of duties và auditability

Một hệ thống có thể yêu cầu requester không được tự approve production change. Với policy owner, có thể yêu cầu reviewer độc lập cho thay đổi làm giảm guardrail.

### 18.1. Ví dụ decision matrix

| Hành động | Requester | Service owner | Change approver | Security owner | Platform |
| --- | --- | --- | --- | --- | --- |
| Request release | Có | Có | Có nếu role phù hợp | Có nếu role phù hợp | Theo quyền |
| Approve standard production | Không nếu SoD áp dụng | Có thể | Có | Theo scope | Không mặc định |
| Approve security exception | Không | Có thể góp ý | Theo policy | Có thẩm quyền | Có thể tư vấn |
| Change release policy | Không | Không | Không mặc định | Policy owner | Policy owner theo domain |
| Deploy/apply | Qua approved workflow | Qua approved workflow | Không cần trực tiếp | Không mặc định | CD identity |
| Revoke approval | Theo authority | Theo authority | Có nếu decision owner | Có theo scope | Không mặc định |

Ma trận là ví dụ. Tổ chức phải xác định role binding và SoD cụ thể, đặc biệt khi một team nhỏ có nhiều trách nhiệm.

### 18.2. Audit record cần đủ context

~~~json
{
  "eventType": "ReleaseApprovalGranted",
  "eventId": "approval-event-42",
  "actor": "user:org-rental/change-manager-7",
  "roleRef": "role:org-rental/production-change-approver",
  "subject": {
    "componentRef": "component:org-rental/booking-api",
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
    "environmentRef": "environment:org-rental/production"
  },
  "policyRevisionRef": "policy:org-rental/release-prod-v5",
  "decision": "Approved",
  "reason": "Staging evidence reviewed; rollback candidate verified.",
  "recordedAt": "2026-12-01T10:00:00Z",
  "requestId": "req-booking-prod-42"
}
~~~

Không ghi token, plaintext secrets hoặc thông tin cá nhân không cần thiết. Audit access cũng cần phân quyền.

### 18.3. Không sửa lịch sử decision để che lỗi

Nếu approval được cấp nhầm, tạo revocation/correction event có liên kết. Không xóa audit hoặc thay actor/time để làm lịch sử có vẻ hợp lệ.

## 19. Exception, waiver và break-glass

Không phải mọi policy exception đều giống nhau:

- **Waiver:** chấp nhận một finding cụ thể trong scope/thời hạn với mitigation.
- **Temporary exception:** cho phép một requirement chưa đáp ứng trong khoảng thời gian ngắn.
- **Break-glass:** đường khẩn cấp trong incident, có quyền tạm thời được quản trị.
- **Permanent policy change:** thay đổi baseline, cần policy governance chứ không phải waiver lặp lại.

### 19.1. Exception record minh họa

~~~yaml
apiVersion: idp.example/v1
kind: PolicyException
metadata:
  id: exception-booking-cve-42
  tenant: org-rental
spec:
  policyRef: policy:org-rental/vulnerability-production-v5
  findingRef: finding:org-rental/booking-api/CVE-example
  artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  reason: "Mitigation is active while vendor patch is validated."
  mitigation:
    - "Disable affected optional feature."
    - "Restrict network egress to approved dependency."
  ownerRef: team:org-rental/team-rentals
  approvedByRef: user:org-rental/security-owner-3
  expiresAt: "2026-12-02T10:00:00Z"
status:
  phase: Active
~~~

Dữ liệu chỉ minh họa. Exception phải gắn **finding/artifact/target**, không miễn chung toàn component.

### 19.2. Exception cần owner và remediation

Một waiver không có owner, expiry hoặc remediation path sẽ trở thành **debt vĩnh viễn**. Dashboard nên hiển thị exceptions sắp hết hạn/quá hạn, risk owner và ticket xử lý.

### 19.3. Break-glass trong incident

Một đường khẩn cấp có thể giảm thời gian chờ nhưng cần:
- Incident ID và lý do.
- Principal/role được phép.
- Target/action/artifact/config scope.
- Thời gian hiệu lực ngắn và thu hồi tự động nếu có thể.
- Approval hoặc hậu kiểm theo emergency governance.
- Audit mọi thao tác.
- Post-incident review và remediation deadline.

Không cho phép break-glass biến thành bypass mặc định cho developer.

### 19.4. Không miễn non-waivable integrity checks tùy tiện

Digest mismatch, compromised signer hoặc artifact không xác định nguồn gốc là rủi ro integrity nghiêm trọng. Nếu tổ chức định nghĩa emergency override, cần authority cao nhất, đánh giá rủi ro rõ và ghi nhận rằng đây là **exception**, không phải policy pass.

## 20. GitOps và Deployment API: enforce gate ở đâu?

### 20.1. GitOps path

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP
    participant POL as Policy/Approval
    participant GIT as GitOps Repo
    participant CD as GitOps Controller
    participant RUN as Runtime
    Dev->>IDP: Request release D + P
    IDP->>POL: Evaluate evidence and target
    POL-->>IDP: RequireApproval
    IDP->>POL: Record authorized approval
    POL-->>IDP: Eligible
    IDP->>GIT: Create PR pinning D + P
    GIT->>GIT: Branch checks / review / merge
    GIT-->>CD: Desired revision
    CD->>RUN: Apply after admission checks
    RUN-->>CD: Runtime conditions
    CD-->>IDP: Sync/rollout observation
~~~

Git PR checks có thể chạy policy-as-code; branch protection/CODEOWNERS giữ review authority. CD/admission tiếp tục enforce những điều kiện trọng yếu để ngăn direct commit hoặc bypass path.

### 20.2. Deployment API path

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP
    participant POL as Policy Authority
    participant API as Deployment API
    participant EXEC as Executor
    participant RUN as Runtime
    Dev->>IDP: Request deploy D + P
    IDP->>POL: Evaluate caller/artifact/config
    POL-->>IDP: Allowed + approvalRef
    IDP->>API: Submit typed intent + decision reference
    API->>API: Native authz/admission/revalidation
    API-->>IDP: Operation ID
    API->>EXEC: Execute revision
    EXEC->>RUN: Apply workload
    RUN-->>API: Observed status
    API-->>IDP: Operation and health
~~~

Deployment API backend phải xác thực decision reference và subject, không chỉ tin một field <code>approved=true</code> do IDP gửi.

### 20.3. Không để portal là enforcement duy nhất

Nếu developer có thể gọi native CD API trực tiếp, backend phải có authorization/admission tương ứng. Nếu GitOps branch protection cho phép một bot admin merge mọi thứ mà không check final content, pre-check ở portal không đủ.

### 20.4. Native gate và IDP gate phải thống nhất

Hai hệ thống có thể dùng cùng policy source hoặc chia sẻ signed decision reference. Nếu policy logic bị duplicate, version và test phải được quản trị để tránh portal cho Allow trong khi CD Deny, hoặc portal Deny nhưng native path lại cho deploy.

## 21. Approval scope, policy version và re-evaluation

Một decision record nên giữ:
- Policy ID/version.
- Artifact digest.
- Configuration revision.
- Environment/region/tenant.
- Evidence refs và freshness.
- Requester/approver.
- Change window và validity.
- Decision/violations.
- Backend/native operation refs.

### 21.1. Policy thay đổi giữa request và dispatch

Nếu request được Allow theo policy v5 nhưng trước dispatch production policy đổi sang v6, hệ thống phải có quy tắc:
- **Re-evaluate at dispatch** theo policy hiện hành; hoặc
- Có một approval window cho phép giữ decision v5 trong scope/expiry đã định nghĩa.

Không mặc định dùng policy cũ vô thời hạn. Ghi cả policy evaluation ban đầu và kết quả re-evaluation.

### 21.2. Evidence mới hoặc revoked

Nếu signer bị revoke hoặc artifact bị quarantine sau approval, decision phải được reevaluate và deployment mới bị chặn. Nếu deployment đang chạy, incident/revocation workflow quyết định pause, replace hoặc remediation.

### 21.3. Config hoặc target thay đổi

Đổi region, environment class, service criticality, secret reference hoặc IAM policy có thể làm decision không còn phù hợp. Approval phải pin target/config hoặc ghi những thay đổi nào buộc reapproval.

## 22. Deployment admission và post-deploy gates

Release policy không kết thúc khi CD nhận yêu cầu.

### 22.1. Admission tại đích

Backend/runtime có thể kiểm tra:
- Artifact digest và signature.
- Approved image repository.
- Workload security context.
- Namespace/tenant/environment.
- Identity/service account.
- Resource/network/data policy.
- Release decision validity.

Đây là defense in depth. Không giả định admission có thể thay mọi test/approval workflow; nó enforce các invariants cần đúng tại runtime.

### 22.2. Post-deploy verification

Sau apply/rollout, có thể yêu cầu:
- Desired digest/config đã được observed.
- Replicas/instances đạt điều kiện rollout.
- Smoke/synthetic checks thành công.
- Canary analysis đạt thresholds theo SLO.
- Không có critical alert hoặc policy violation mới.
- Business workflow quan trọng có thể hoàn tất.

### 22.3. Post-deploy gate fail xử lý thế nào?

Một canary thất bại không biến approval cũ thành “Rejected”; approval đã được cấp trong context trước rollout. Operation có thể chuyển <code>Failed</code>/<code>Aborted</code>, tạo incident hoặc rollback action. Giữ lịch sử quyết định và kết quả riêng.

### 22.4. Không auto rollback mọi alert

Alert có thể nhiễu hoặc thuộc dependency ngoài scope. Policy progressive delivery cần ngưỡng, cửa sổ, confidence và hành động: pause, evaluate, abort, rollback hoặc human review. Tránh tự động rollback theo một metric chưa được kiểm chứng.

## 23. API self-service cho release governance

Một bộ endpoint minh họa:

~~~http
POST /api/v1/release-requests
GET  /api/v1/release-requests/{requestId}
POST /api/v1/release-requests/{requestId}:evaluate
GET  /api/v1/policy-decisions/{decisionId}
POST /api/v1/approvals
POST /api/v1/approvals/{approvalId}:revoke
POST /api/v1/policy-exceptions
GET  /api/v1/deployments/{deploymentId}/admission
GET  /api/v1/operations/{operationId}
~~~

### 23.1. Request release minh họa

~~~http
POST /api/v1/release-requests HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: booking-api-prod-d-p19

{
  "componentRef": "component:org-rental/booking-api",
  "artifactRef": "artifact:org-rental/booking-api-build-381",
  "expectedDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "targetEnvironmentRef": "environment:org-rental/production",
  "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
  "changeRef": "change:org-rental/change-42",
  "reason": "Release đã được xác minh trên staging"
}
~~~

Request không có <code>approvalGranted</code>, <code>policyPassed</code> hoặc <code>deploymentReady</code>. Server lấy các dữ liệu đó từ authority tương ứng.

### 23.2. Response yêu cầu approval

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/release-requests/relreq-42

{
  "releaseRequestId": "relreq-42",
  "decisionRef": "policy-decision-42",
  "decision": "RequireApproval",
  "requirements": [
    {
      "type": "ProductionChangeApproval",
      "status": "Pending",
      "approverRole": "production-change-approver"
    }
  ],
  "nextActions": [
    {
      "action": "OPEN_APPROVAL",
      "label": "Gửi yêu cầu tới người có quyền phê duyệt"
    }
  ]
}
~~~

### 23.3. Approval action

~~~json
{
  "releaseRequestRef": "release-request:org-rental/relreq-42",
  "decision": "Approved",
  "reason": "Reviewed change, staging verification and rollback plan.",
  "subjectDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "configurationRevisionRef": "config-revision:org-rental/booking-production-19"
}
~~~

Server phải xác thực actor role, SoD, scope và subject; không nhận một approval từ user không có quyền chỉ vì JSON có <code>decision=Approved</code>.

### 23.4. Error envelope

~~~json
{
  "error": {
    "code": "APPROVAL_SCOPE_MISMATCH",
    "category": "authorization",
    "message": "Approval không áp dụng cho artifact hoặc cấu hình của release request.",
    "retryable": false,
    "violations": [
      {
        "field": "configurationRevisionRef",
        "expected": "config-revision:org-rental/booking-production-19",
        "approved": "config-revision:org-rental/booking-production-18"
      }
    ],
    "nextActions": [
      {
        "action": "REQUEST_REAPPROVAL",
        "label": "Gửi lại đúng configuration revision để phê duyệt"
      }
    ],
    "requestId": "req-relreq-42"
  }
}
~~~

Không đưa sensitive values vào response; hiển thị IDs/metadata chỉ khi caller được phép xem.

## 24. State machine của release request và approval

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Evaluating
    Evaluating --> Denied: Hard policy violation
    Evaluating --> NeedEvidence: Required evidence missing
    Evaluating --> AwaitingApproval: Approval required
    Evaluating --> Eligible: All automatic gates pass
    NeedEvidence --> Evaluating: Evidence ingested
    AwaitingApproval --> Evaluating: Approval recorded / revalidate
    AwaitingApproval --> Rejected: Authorized rejection
    AwaitingApproval --> Expired: Approval window elapsed
    Eligible --> Dispatching: Backend admission
    Dispatching --> Progressing: Execution accepted
    Dispatching --> Unknown: Dispatch outcome uncertain
    Progressing --> Ready: Post-deploy gates pass
    Progressing --> Failed: Rollout/post-deploy gate failed
    Unknown --> Progressing: Reconciled
    Denied --> [*]
    Rejected --> [*]
    Expired --> [*]
    Ready --> [*]
    Failed --> [*]
~~~

Sơ đồ là state machine tham khảo. Trong hệ thống thực, nên tách **ReleaseRequest**, **PolicyEvaluation**, **Approval**, **DeploymentOperation** và **RuntimeObservation** thành objects riêng để lưu lịch sử và ownership chính xác.

### 24.1. Không gộp PendingApproval vào Running

Approval đang chờ người xử lý không có nghĩa deployment đang chạy. UI có thể hiển thị “Release blocked on approval” trong khi runtime hiện tại vẫn khỏe.

### 24.2. Retry evaluation

Khi evidence tới, tạo evaluation mới hoặc transition có correlation tới evaluation cũ. Nếu policy revision đổi, ghi version mới. Không thay nội dung evaluation cũ như thể nó đã dùng evidence mới từ đầu.

## 25. Policy service availability, latency và resilience

Policy engine là dependency của đường release. Cần xác định:

- Availability/SLO của policy service.
- Timeout và retry/backoff.
- Cache policy bundle/version.
- Cách xác minh signed decision nếu tạm offline.
- Hành vi fail closed/open theo từng gate.
- Quy tắc stale decision và revalidation.
- Fallback/incident route.
- Audit khi policy service không khả dụng.

### 25.1. Không dùng cache cũ cho mọi quyết định

Một policy bundle đã ký và immutable có thể được cache để evaluate offline nếu contract cho phép; nhưng dữ liệu động như approval revocation, signer compromise, quarantine, change window hoặc target capacity có thể cần query mới. Tách **static policy bundle** khỏi **dynamic evidence/context**.

### 25.2. Latency không nên tạo bypass

Nếu policy service chậm, không nên thêm nút “skip policy” cho tất cả user. Có thể tối ưu parallel checks, cache đúng loại dữ liệu và hiển thị progress. Emergency path chỉ theo break-glass governance.

### 25.3. Partial failure

Nếu vulnerability scanner unavailable nhưng provenance verifier vẫn hoạt động, kết quả phải nói rõ gate nào Unknown. Policy có thể chặn production hoặc dùng scan snapshot trong freshness window được phê duyệt; không gộp mọi service lỗi thành một <code>PolicyPassed</code>.

## 26. Concurrency và race conditions

Release governance có thể gặp thay đổi trong khi request đang chờ:

- Artifact D bị quarantine sau khi approval Pending.
- Config P19 đổi thành P20 sau khi approver mở màn hình.
- Change window đóng trước dispatch.
- Production target đổi criticality/policy.
- Hai approver đưa ra quyết định trái ngược.
- Hai release request cùng target muốn ghi desired state.
- Approval bị revoke khi CD đang dispatch.

### 26.1. Revalidate trên server

Khi nhận approval, server xác nhận request còn active và subject chưa đổi. Trước dispatch, server xác minh approval còn hiệu lực và các hard gates vẫn pass. Không tin snapshot trên browser từ vài phút trước.

### 26.2. Optimistic concurrency

Có thể gắn <code>expectedPolicyRevision</code>, <code>expectedDeploymentRevision</code> hoặc ETag để tránh quyết định dựa trên context cũ. Khi conflict, trả current revision và yêu cầu người dùng review lại; không tự ghi đè.

### 26.3. Decision supersession

Nếu D2 thay D1 trước khi deploy, request D1 có thể được đánh <code>Superseded</code>. Approval cho D1 không tự chuyển sang D2. Mỗi operation phải có correlation và audit riêng.

### 26.4. Approval bị thu hồi sau dispatch

Tại thời điểm rollout đã bắt đầu, revocation cần action policy riêng: stop next stage, pause canary, abort, rollback hoặc incident review. Không hứa có thể “undo” một operation đã áp dụng.

## 27. Audit, evidence retention và khả năng giải trình

Một câu hỏi điều tra điển hình: **“Ai cho phép image này chạy production, dựa trên dữ liệu nào, và policy nào đã áp dụng?”**

Decision record nên truy được:

- Requester, component, tenant và change reason.
- Artifact digest, source/build refs và config revision.
- Evidence refs, subjects, issuers và freshness.
- Policy ID/version và input snapshot/reference.
- Mọi violations/warnings/requirements.
- Approver, role, decision, reason và expiry.
- Native Git PR/commit hoặc deployment operation.
- Admission decision, observed revision và post-deploy result.
- Exception/waiver refs, mitigation và remediation ticket.
- Thời điểm, correlation IDs và actor của mỗi transition.

### 27.1. Evidence retention khác artifact retention

Artifact bytes có thể bị xóa sau thời gian hỗ trợ; audit/decision record có thể cần giữ lâu hơn theo compliance/incident policy. Lưu evidence refs và immutable metadata cần thiết để sau này giải thích quyết định, nhưng không nhất thiết giữ mọi secret hoặc log nhạy cảm.

### 27.2. Tamper resistance

Audit store cần quyền ghi hẹp, retention controls và integrity protection phù hợp. Policy change, approval revocation và exception extension phải có lịch sử. Không cho service owner sửa trực tiếp decision record của mình.

### 27.3. Ai được xem audit?

Developer có thể xem reason và evidence của service mình; approver/security có thể xem quyết định thuộc scope; auditor có quyền theo policy. Audit có thể tiết lộ topology, vulnerabilities hoặc identity metadata, vì vậy read access cũng phải được kiểm soát.

## 28. Metrics cho release governance

| Metric | Định nghĩa | Điều cần theo dõi |
| --- | --- | --- |
| **Policy evaluation latency** | Thời gian từ request đến decision | Hiệu năng policy engine |
| **Approval wait time** | Thời gian chờ theo approver role | Bottleneck governance |
| **Release lead time** | Request đến eligible/dispatch/Ready | Tốc độ toàn hành trình |
| **Policy denial rate by reason** | Tỷ lệ bị chặn theo code | Guardrail hữu ích hay cấu hình lỗi |
| **Need-evidence rate** | Tỷ lệ request thiếu evidence | CI/template integration |
| **Approval rework rate** | Tỷ lệ phải xin lại do scope/expiry | UX/quality request |
| **Exception count and age** | Waivers đang active và tuổi | Exception debt |
| **Exception expiry violations** | Exception hết hạn nhưng vẫn được dùng | Enforcement gap |
| **Policy bypass incidents** | Deploy ngoài release gate | Native enforcement |
| **False allow/false deny incidents** | Decision sai so với policy intent | Policy quality |
| **Post-deploy gate failure rate** | Rollout/health fail sau eligibility | Release risk/quality |
| **Decision traceability coverage** | % releases có đủ subject/policy/actor/evidence | Auditability |
| **Approval load by team** | Số yêu cầu/approver | Capacity/fairness |
| **Developer self-resolution rate** | % denial được xử lý không cần ticket | DX |
| **Developer satisfaction** | Feedback về clarity/wait/appeal | Product value |

### 28.1. Đừng tối ưu tỷ lệ approval cao

Approval nhanh và nhiều không tự chứng minh governance tốt. Đo **chất lượng decision**, risk outcome, policy bypass và post-deploy failure cùng thời gian chờ.

### 28.2. Đừng tối ưu tỷ lệ denial thấp

Denial có thể phản ánh guardrail phát hiện vấn đề thật; nhưng tỷ lệ cao do thiếu docs hoặc adapter lỗi sẽ tạo ma sát. Phân loại reason và kết quả remediation.

### 28.3. Exception debt

Đếm số waiver active, tuổi trung vị, expiry overdue, owner chưa xác định và remediation ticket quá hạn. Mục tiêu là xử lý nguyên nhân gốc, không biến waiver thành quy trình release thông thường.

## 29. Runbook: các tình huống governance thường gặp

### 29.1. Policy trả Unknown

1. Xác định policy revision và gate nào Unknown.
2. Kiểm tra source/verifier/approval API và freshness.
3. Không gán Allow mặc định cho hard gates.
4. Retry/reconcile theo backoff và operation ID.
5. Nếu production cần khẩn cấp, dùng break-glass được quản trị, không bỏ audit.
6. Ghi impact, source outage và recovery.

### 29.2. Approval Pending quá lâu

1. Kiểm tra approver role và ownership mapping.
2. Xác định change window/expiry còn phù hợp không.
3. Notify đúng approver/escalation route.
4. Dùng delegation chỉ khi policy cho phép.
5. Không tự nâng requester thành approver.
6. Nếu request stale, expire/supersede thay vì để treo vô hạn.

### 29.3. Approval scope mismatch

1. So sánh digest/config/target được duyệt với request hiện tại.
2. Kiểm tra config hoặc artifact có đổi sau approval không.
3. Tạo request/approval mới cho subject chính xác.
4. Không sửa approval cũ để khớp payload mới.
5. Ghi correlation tới request bị supersede.

### 29.4. Vulnerability scan mới chặn artifact đã được approve

1. Xác minh finding, scanner DB/version và subject digest.
2. Xem policy có non-waivable condition không.
3. Nếu hard deny, chặn deployment mới; nếu artifact đang chạy, kích hoạt security response.
4. Xác định bản thay thế/mitigation.
5. Nếu policy cho waiver, yêu cầu owner, scope, expiry và mitigation.
6. Re-evaluate release và ghi decision mới.

### 29.5. Native CD chặn sau khi IDP Allow

1. Lấy native admission reason và policy version.
2. So sánh policy mapping/inputs giữa IDP và backend.
3. Xác định enforcement gap hay rule mismatch.
4. Không retry liên tục hoặc bypass native gate.
5. Sửa shared policy/binding/adapter và thêm contract test.
6. Cập nhật developer diagnostics.

### 29.6. Approval bị revoke trong rollout

1. Xác định rollout stage và revision đang chạy.
2. Áp dụng policy action: pause, stop expansion, abort hoặc incident escalation.
3. Kiểm tra tác động tới traffic và known-good revision.
4. Nếu cần rollback, kiểm tra artifact/config/data compatibility.
5. Ghi actor/reason/revocation time và runtime outcome.
6. Không xóa lịch sử approval trước đó.

## 30. Anti-pattern phổ biến

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Một nút Approve cho mọi gate | Nhầm approval với verification | Tách policy, approval, admission, post-deploy |
| Approval chỉ gắn service name | Áp dụng quá rộng | Pin digest/config/target/change |
| Approver có thể tự duyệt request của mình | Mất separation of duties | SoD theo risk class |
| Policy pass được coi như approval | Bỏ qua governance | Approval requirement độc lập |
| Approval được coi như test pass | Evidence sai vẫn release | Evidence verification hard gate |
| Client gửi <code>testsPassed=true</code> | Caller giả kết quả | Trusted evidence source |
| Một score tổng che hard violation | Critical issue lọt qua | Hard deny vs advisory |
| Policy engine down = Allow | Bypass khi outage | Explicit fail mode per gate |
| Policy duplicated không version | Portal/CD quyết định khác nhau | Shared contract/version/conformance |
| Approval không có expiry | Decision cũ dùng mãi | Validity và revalidation |
| Approval không pin config | Config đổi sau duyệt | Subject-bound approval |
| Waiver không có owner/expiry | Exception debt | Scoped exception/remediation |
| Break-glass không audit | Emergency trở thành bypass | Incident ref, expiry, post-review |
| Change window chỉ hiển thị UI | Backend vẫn dispatch ngoài giờ | Enforce tại dispatch/admission |
| Security finding luôn có thể waiver | Integrity risk bị bỏ qua | Non-waivable policy classes |
| Portal Allow nhưng native CD bypass | Enforcement chỉ ở UI | Backend admission controls |
| Re-evaluate bằng stale evidence | Decision không còn đúng | Freshness/subject checks |
| Approval revoke không dừng rollout | Quyết định không tác động runtime | Revocation action policy |
| Post-deploy failure đổi build thành Failed | Sai lịch sử và owner | Tách operation status |
| Không lưu policy version | Không giải thích được decision | Immutable decision record |
| Audit log có secret | Rò rỉ dữ liệu | Redaction và metadata refs |
| Denial không có next action | Ticket tăng, DX thấp | Reason/owner/remediation link |
| Auto-approval mọi production | Mất risk-based governance | Explicit policy by service class |
| Chỉ đo thời gian approval | Khuyến khích duyệt nhanh bất chấp risk | Decision quality + outcome metrics |

## 31. Bộ contract tests cho release gates

| Test case | Kết quả mong đợi |
| --- | --- |
| Caller không có quyền production | Deny trước dispatch |
| Artifact digest không tồn tại | Hard block |
| Digest bị mismatch với provenance subject | Hard block |
| Builder identity không trusted | Block theo supply-chain policy |
| Signature hợp lệ nhưng signer revoked | Không Allow |
| Required test report thiếu | NeedEvidence |
| Test report subject là D1, request dùng D2 | Không tái sử dụng evidence sai subject |
| Vulnerability scanner Unknown | Theo fail mode đã công bố, không tự pass |
| Non-waivable finding tồn tại | Deny, không waiver thường |
| Waiver đúng finding/digest/target còn hạn | Chỉ áp dụng trong scope |
| Waiver hết hạn | Không còn được dùng |
| Requester tự approve khi SoD cấm | Deny |
| Approver role không đúng target | Deny |
| Approval pin D+P19, request dùng D+P20 | Scope mismatch/reapproval |
| Approval đã revoke | Không dispatch mới |
| Approval hết hạn | Expired/reapprove |
| Change window đóng trước dispatch | Re-evaluate/block |
| Policy version đổi sau approval | Revalidation theo contract |
| Config có privileged mode ngoài allowlist | Config policy denied |
| Secret ref cross-tenant | Deny |
| Runtime registry pull permission thiếu | Admission/deploy blocked |
| Native CD gọi trực tiếp không có decision ref | Backend deny |
| Client gửi <code>policyPassed=true</code> | Field ignored/rejected |
| Policy service timeout | Unknown/blocked theo gate |
| Duplicate approval webhook | Không nhân đôi decision |
| Approval event cũ đến sau revocation | Không restore Approved |
| Hai release requests cùng target cạnh tranh | Concurrency conflict/queue |
| Canary post-deploy gate fail | Pause/abort theo policy |
| Health Unknown | Không báo Ready |
| Audit record thiếu actor/policy version | Contract test fail |
| Exception không có expiry/remediation | Reject |
| Break-glass hết hạn | Credential/permission revoked |
| Release Ready sau rollback | Giữ lịch sử request/decision cũ |

### 31.1. Test policy độc lập

Mỗi rule cần unit/fixture tests cho:
- Pass.
- Hard deny.
- Need evidence.
- Require approval.
- Unknown/missing source.
- Expired/revoked evidence.
- Wrong subject/target.
- Policy version migration.
- Conflict giữa rules.
- Exception scope/expiry.

### 31.2. Test enforcement tại backend

Gọi native Git/CD/admission path bằng principal thực trong môi trường kiểm thử để chứng minh portal không phải guardrail duy nhất. Kiểm tra cả đường direct deploy, sửa PR sau approval và đổi payload giữa validation với dispatch.

### 31.3. Test decision reproducibility

Với input snapshot và policy version cố định, decision phải có thể tái tạo hoặc giải thích. Nếu một input dynamic không thể snapshot, ghi rõ nguồn và thời điểm quan sát để auditor hiểu giới hạn.

## 32. Bài thực hành: thiết kế release gate cho booking-api

**Bối cảnh:** <code>team-rentals</code> sở hữu <code>booking-api</code>. CI build commit C thành OCI digest D bằng trusted builder; unit/contract tests pass; provenance và SBOM có sẵn; vulnerability scan có một finding mức cao nhưng chưa có bản vá. Staging đã chạy D với config S và smoke test pass. Developer muốn deploy D với config P tới production trong change window. Production policy yêu cầu change-manager approval; security policy có thể cho waiver với finding nếu có mitigation, owner và expiry.

### 32.1. Nhiệm vụ A — Thiết kế policy inputs

1. Liệt kê dữ liệu cần lấy từ Git, CI, registry, verifier, scanner, catalog, config và approval system.
2. Đánh dấu field nào do caller gửi, field nào phải lấy từ trusted source.
3. Thiết kế subject binding cho test report, provenance, signature và SBOM.
4. Xác định scan freshness và policy revision.
5. Xác định risk class của booking-api và lý do.

### 32.2. Nhiệm vụ B — Quyết định và approval

1. Viết policy decision ban đầu khi approval còn Pending.
2. Xác định finding nào hard deny, finding nào có thể waiver.
3. Thiết kế exception record với mitigation, owner, target, digest và expiry.
4. Phân quyền requester, service owner, change manager và security approver.
5. Định nghĩa separation-of-duties cho request/approval.
6. Nếu config P thay sau approval, điều kiện nào buộc re-evaluate/reapprove?
7. Nếu change window đóng trước dispatch, hệ thống làm gì?

### 32.3. Nhiệm vụ C — Enforcement và lifecycle

1. Thiết kế GitOps hoặc Deployment API path mang decision reference tới backend.
2. Nêu native guardrails phải được giữ.
3. Xác định pre-deploy, admission và post-deploy gates.
4. Nếu scanner/policy service unavailable, quyết định fail mode.
5. Nếu approval bị revoke trong canary, xử lý operation ra sao?
6. Lưu audit/decision record để giải thích release.

### 32.4. Nhiệm vụ D — Test và đo lường

1. Viết 10 test cho wrong subject, stale evidence, expired approval và waiver scope.
2. Viết test direct backend bypass.
3. Chọn metrics cho approval wait, policy denial clarity và exception debt.
4. Thiết kế trang portal cho developer biết gate nào đang block và ai có thể giải quyết.
5. Viết runbook khi native CD Deny nhưng IDP đã Allow.

### 32.5. Đáp án định hướng

**Inputs:** D phải được xác minh từ registry; provenance/signature/SBOM gắn D; tests có subject rõ; config P lấy từ revision có thẩm quyền; caller chỉ gửi intent/change reason. Finding được lấy từ scanner có timestamp/version.

**Decision:** nếu finding thuộc loại có thể waiver, kết quả ban đầu có thể <code>RequireSecurityException</code> hoặc <code>RequireApproval</code>; nếu hard deny thì block. Change-manager approval độc lập với security waiver.

**Scope:** approval phải gắn D+P+production+change và validity. Nếu D/P/target thay, revalidate. Waiver gắn đúng finding và expiry.

**Enforcement:** IDP pre-check để feedback sớm; GitOps/CD/admission xác minh decision/subject và policy trọng yếu tại đích. Post-deploy canary/SLO là gate riêng.

**Resilience:** policy/verifier unavailable không tự pass hard gates. Ghi Unknown, retry/reconcile hoặc break-glass theo governance.

**Metrics:** approval wait time theo role, denial reason/remediation rate, stale evidence, exception age và false-allow/bypass incidents.

## 33. Câu hỏi tự kiểm tra

**Câu 1.** Policy evaluation pass có nghĩa production change đã được approve?  
**Đáp án:** Không. Approval là quyết định riêng khi policy yêu cầu.

**Câu 2.** Người phê duyệt có thể làm một signature sai trở thành hợp lệ?  
**Đáp án:** Không. Approval không thay integrity/trust verification.

**Câu 3.** Approval “booking-api production” có đủ scope?  
**Đáp án:** Thường không. Cần artifact digest, config, target/change và expiry.

**Câu 4.** Test report cho D1 có thể được dùng tự động cho D2?  
**Đáp án:** Không nếu không có policy/bằng chứng xác nhận subject tương ứng.

**Câu 5.** Policy engine unavailable có nên Allow mọi request để giữ uptime?  
**Đáp án:** Không. Fail mode phải theo từng gate/risk; hard integrity/authorization gates thường phải chặn.

**Câu 6.** Requester tự approve production khi policy yêu cầu separation of duties được không?  
**Đáp án:** Không, trừ khi governance có quy định ngoại lệ cụ thể.

**Câu 7.** Approval còn hiệu lực sau khi configuration revision đổi?  
**Đáp án:** Không tự động. Cần kiểm tra scope/revalidation.

**Câu 8.** Change window đóng sau approval nhưng trước dispatch thì sao?  
**Đáp án:** Áp dụng policy tại thời điểm được định nghĩa, thường recheck gần dispatch.

**Câu 9.** Waiver không có expiry có phải exception tốt?  
**Đáp án:** Không. Nó tạo risk debt khó quản lý.

**Câu 10.** Tất cả vulnerability findings đều có thể được waiver?  
**Đáp án:** Không. Policy cần phân loại non-waivable và approver authority.

**Câu 11.** IDP portal Deny nhưng native CD cho phép deploy trực tiếp có đủ guardrail?  
**Đáp án:** Không. Backend enforcement còn thiếu.

**Câu 12.** Git PR được merge có nghĩa application Ready?  
**Đáp án:** Không. Còn sync, rollout và post-deploy health.

**Câu 13.** Approval bị revoke sau khi rollout bắt đầu thì chỉ xóa approval record?  
**Đáp án:** Không. Cần action policy cho pause/abort/rollback/incident.

**Câu 14.** Một score risk thấp có thể bỏ qua digest mismatch?  
**Đáp án:** Không. Hard integrity constraints không được che bởi tổng điểm.

**Câu 15.** Policy v5 Allow, policy v6 Deny; có nên giữ Allow cũ vô thời hạn?  
**Đáp án:** Không. Re-evaluation/validity phải theo contract và ghi cả hai decision.

**Câu 16.** Một approver có thể duyệt mọi environment nếu role tên “Approver”?  
**Đáp án:** Không. Role cần scope/target/tenant cụ thể.

**Câu 17.** Exception có nên gắn với cả repository để khỏi xin lại?  
**Đáp án:** Chỉ nếu policy cho phép phạm vi đó; mặc định nên giới hạn finding, digest, component, target và thời hạn.

**Câu 18.** Post-deploy SLO failure làm CI build result thành Failed?  
**Đáp án:** Không. Đó là release/deployment outcome riêng.

**Câu 19.** Approval Pending có nghĩa runtime hiện tại down?  
**Đáp án:** Không. Request mới đang chờ, service hiện tại có thể vẫn Healthy.

**Câu 20.** Audit record chỉ cần ghi “Approved” và timestamp?  
**Đáp án:** Không. Cần actor/role, subject, target, policy version, evidence, reason và scope.

## 34. Checklist triển khai release governance

- [ ] Tách policy evaluation, approval, release eligibility, deployment admission và post-deploy verification.
- [ ] Release contract có scope, inputs, rules, authority, enforcement, lifecycle và diagnostics.
- [ ] Component/service criticality và data classification có nguồn sở hữu.
- [ ] Artifact được pin bằng digest và xác minh từ registry.
- [ ] Provenance, signature, SBOM và test reports gắn đúng subject.
- [ ] Evidence có timestamp, freshness và revocation semantics.
- [ ] Hard deny, approval-required, need-evidence, warning và informational được phân biệt.
- [ ] Policy có version, review, test và decision reproducibility.
- [ ] Unknown/unavailable có fail mode theo từng gate.
- [ ] Approval gắn digest/config/target/change/expiry.
- [ ] Role/tenant/environment scope được kiểm tra; separation of duties áp dụng theo risk.
- [ ] Change window/freeze được enforce tại thời điểm thích hợp.
- [ ] Exception có finding/scope/owner/mitigation/expiry/remediation.
- [ ] Break-glass có incident reference, scope, time limit, audit và post-review.
- [ ] Policy revalidation chạy khi artifact/config/target/policy/evidence thay đổi.
- [ ] GitOps/Deployment API giữ native branch protection, approval và admission.
- [ ] Backend không tin Boolean policy/approval do caller gửi.
- [ ] Deployment admission và post-deploy health gates có semantics riêng.
- [ ] Audit giữ actor, decision, subject, policy version, evidence và native operation.
- [ ] API hỗ trợ idempotency, concurrency, expiry/revocation và reason codes.
- [ ] Portal có next action/owner cho mỗi blocked condition.
- [ ] Contract tests bao gồm direct bypass, wrong subject, stale evidence, SoD và race conditions.
- [ ] Metrics đo decision quality, wait time, exception debt, bypass và developer self-resolution.
- [ ] STEP 4 readback hoàn thành không đồng nghĩa đã QA học thuật hoặc triển khai policy production.

## 35. Tổng kết

**Đặt cổng phê duyệt, kiểm tra chính sách và điều kiện phát hành** là xây dựng một **hệ thống quyết định có thể giải thích và cưỡng chế được** xuyên suốt software delivery. Policy engine đánh giá các điều kiện tự động; approval authority chấp thuận thay đổi cụ thể; release service xác nhận artifact/config đủ điều kiện; CD/admission cho phép áp dụng; runtime và monitoring xác nhận kết quả sau triển khai. Mỗi lớp cần giữ đúng subject, scope, owner và nguồn có thẩm quyền.

Một IDP tốt giúp developer biết vì sao request được phép, bị chặn hay đang chờ; approver biết chính xác mình duyệt digest/config/environment nào; platform biết guardrail được enforce tại backend nào; auditor truy được actor, policy version, evidence và operation. **Approval không thay verification, policy pass không thay approval, và deployment accepted không thay runtime Ready.**

Khi service catalog cung cấp ownership và risk context, template tạo sẵn policy-aware workflow, self-service API kiểm tra quyền và evidence, GitOps/CD/admission giữ native enforcement, exception có expiry và audit, còn platform đo decision quality cùng developer experience, **Internal Developer Platform vận hành như một sản phẩm nội bộ đáng tin cậy**. Release nhanh hơn vì điều kiện rõ và có thể tự phục vụ; rủi ro được quản lý vì mỗi quyết định đều có bằng chứng và trách nhiệm.
