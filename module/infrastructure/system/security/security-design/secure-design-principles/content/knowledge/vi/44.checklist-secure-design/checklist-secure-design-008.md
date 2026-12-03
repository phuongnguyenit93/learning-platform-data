# Checklist secure evolution và review

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Sử dụng một **checklist có bằng chứng kiểm chứng được** để đánh giá thiết kế an toàn không chỉ tại thời điểm ra mắt, mà **mỗi khi hệ thống thay đổi**.
2. Phân biệt **review kiến trúc**, **review threat model**, **review thay đổi code/config/IAM/policy**, **release gate** và **giám sát sau triển khai**, tránh coi một lượt kiểm tra là đủ cho mọi thời điểm.
3. So sánh **trạng thái trước–sau** của trust boundaries, tài sản, quyền hiệu lực, bề mặt tấn công, luồng dữ liệu, failure states và blast radius để nhận diện **security regression**.
4. Đặt câu hỏi cụ thể về **least privilege**, **secure defaults**, **complete mediation**, **defense in depth**, **fail securely**, **separation of duties**, data minimization, recoverability và human factors.
5. Chuẩn bị **review packet** có owner, scope, sơ đồ luồng, assumptions, invariant, ADR, test plan, bằng chứng CI/runtime, quyết định và residual risks.
6. Thiết lập **security review gates** cân bằng với việc phát hành tăng dần: pre-design, PR, integration, canary, production và hậu kiểm, phân biệt blocker với exception được phê duyệt.
7. Thực hành review thay đổi thực tế như **tách worker**, **đổi quyền IAM**, **thêm queue/replica/cache**, **migrate dữ liệu**, **thêm identity provider** hay **roll back một policy**.
8. Kiểm tra sự khác nhau giữa **đã gọi security control** và **đã ngăn tác động trái phép**, dùng negative tests, fault injection, effective IAM và audit end-to-end.
9. Viết quyết định review có thể hành động: **APPROVE**, **APPROVE WITH CONDITIONS**, **REQUEST CHANGES**, **BLOCK**, hoặc **RISK ACCEPTED** theo authority và evidence rõ ràng.

**Nguyên tắc xuyên suốt:** *Secure evolution* không phải “thiết kế một lần rồi bảo mật mãi mãi”. Mỗi feature, dependency, data replica, network route, quyền quản trị hay emergency workaround đều có thể **tạo một trust boundary mới hoặc làm suy yếu boundary cũ**. Checklist có ích khi giúp đội ngũ **chứng minh** điều gì vẫn đúng sau mỗi thay đổi, không phải khi chỉ điền toàn bộ ô “Đã kiểm”.

## 1. Secure evolution là gì?

### 1.1. Thiết kế an toàn là một tập các bất biến cần được giữ

Ví dụ một SaaS đa tenant đặt các bất biến:

```text
S1: User tenant A cannot read or mutate tenant B resources
    without an explicit, verified cross-tenant authorization.
S2: A worker compromise cannot modify IAM, backup and audit planes.
S3: Unknown/indeterminate authorization never becomes PERMIT.
S4: Sensitive data remains encrypted and scope-limited in every copy.
S5: A denied operation causes no protected business side effect.
S6: Duplicate messages/retries do not create duplicate logical effects.
S7: Privileged changes are attributable, reviewed and reversible safely.
S8: Mandatory audit, restore and incident controls remain functional.
```

Đó không phải danh sách cấu hình cố định, mà là những điều phải đúng **trước và sau** một thay đổi. Checklist phải hỏi: *ai bảo đảm, bằng cơ chế nào, kiểm thử ở đâu, có bằng chứng nào, failure mode gì và ai chịu trách nhiệm khi regression?*

### 1.2. Mỗi thay đổi đều có “security delta”

Một PR thêm tính năng “xuất tất cả báo cáo” không chỉ thêm endpoint. Nó có thể:

- Tạo thêm **action** có quyền đọc nhiều bản ghi.
- Chuyển dữ liệu sang object storage hoặc cache mới.
- Giao cho worker một credential rộng hơn.
- Tạo download link với TTL khác.
- Cần approval, audit, quota và data deletion lifecycle.
- Thêm retry/queue, làm tăng khoảng thời gian giữa policy check và effect.

**Security delta** là chênh lệch có ý nghĩa về quyền, asset reach, enforcement, trust và failure semantics, không chỉ số dòng code.

### 1.3. Phân biệt các hoạt động review

| Hoạt động | Câu hỏi chính | Đầu ra |
| --- | --- | --- |
| Architecture review | Các boundary và decisions có đúng? | Diagram, options, ADR, risks |
| Threat-model review | Attacker có thể làm gì sau thay đổi? | Attack paths, mitigations, test cases |
| Data/Privacy review | Dữ liệu/copies/retention mới có rủi ro? | Data flow, classification, deletion plan |
| IAM/Secrets review | Quyền hiệu lực có mở rộng ngoài scope? | Permission diff, rotation/revoke plan |
| Code/Policy review | PEP, input validation, state transitions có đúng? | PR comments, tests, fixes |
| Release readiness | Implementation/config/runtime đúng bản đã review? | Artifacts, sign-off, rollout gates |
| Post-release review | Effective behavior và drift có theo kế hoạch? | Metrics, audit, incidents, follow-ups |

### 1.4. Checklist là công cụ kiểm soát quyết định, không phải chứng chỉ

Một ô đã đánh dấu không chứng minh đối tượng không thể bị chiếm quyền. Các kết luận phải ghi **phạm vi và mức tin cậy của bằng chứng**, chẳng hạn “cross-tenant DENY bằng actual sandbox DB role trên policy v43”, thay vì “Authorization: OK”.

### 1.5. Mẫu câu hỏi định hướng

> Với thay đổi này, **ai có thêm khả năng gì, trên dữ liệu nào, qua boundary nào; khi một thành phần lỗi hoặc bị chiếm, hậu quả tối đa có gì khác trước; và bằng chứng nào chứng minh các bất biến cũ vẫn còn đúng?**

## 2. Các nguyên tắc secure design cần giữ khi tiến hóa

| Nguyên tắc | Câu hỏi review | Bằng chứng tốt |
| --- | --- | --- |
| Least privilege | Workload có quyền tối thiểu theo action/resource/time? | Effective IAM/DB/KMS deny tests |
| Secure defaults | Thiếu config/permission/input có mặc định giới hạn? | Startup/config/unknown action tests |
| Complete mediation | Mọi REST/GraphQL/CLI/worker path đều qua PEP? | Entry-point inventory, side-effect tests |
| Defense in depth | Một control fail có lớp độc lập còn chặn? | DB/data-plane/network tests |
| Fail securely | PDP/KMS/queue/audit lỗi có tự mở quyền? | Fault injection, state transitions |
| Separation of duties | Author/approve/deploy/audit có tách khi rủi ro cần? | Protected release and JIT evidence |
| Minimize attack surface | Endpoint/port/route/feature flag mới có cần thiết? | Inventory/network exposure diff |
| Minimize sharing | Một process/secret/cache cần dùng chung tới đâu? | Dependency and credentials map |
| Isolation/compartmentalization | Compromised worker có lan sang tenant/domain khác? | Blast-radius simulation |
| Trust boundary | Attributes, tokens, headers có nguồn xác thực? | Source/issuer validation, input schemas |
| Economy of mechanism | Có control đơn giản hơn nhưng đủ mạnh không? | Alternatives/complexity ADR |
| Accountability | Decision và actual effect có truy vết được? | Audit reconciliation, tamper restrictions |
| Privacy by design | Có thể tránh thu thập/copy raw PII không? | Data map and retention/deletion tests |
| Resilience and recovery | Security control vẫn an toàn trong outage/restore? | DR, failure-state and rollback drills |

**Lưu ý:** “Thêm nhiều lớp” không có nghĩa là thêm nhiều tool mà không có boundary thật. Gateway mTLS, WAF hoặc policy service mới không tự giới hạn DB role quyền root; mỗi lớp phải chặn một đường tấn công cụ thể và kiểm được.

## 3. Trước khi review: xác định thay đổi nào cần kiểm

### 3.1. Change categories

| Loại thay đổi | Có thể ảnh hưởng |
| --- | --- |
| Thêm endpoint/method/GraphQL resolver | AuthN/AuthZ, rate limit, input trust, BOLA |
| Thêm queue/worker/batch job | Delegation, stale grants, retry/idempotency, output access |
| Thêm cache/CDN/read replica/search | ACL consistency, data copies, TTL, privacy |
| Thêm database/table/schema | Isolation, migrations, RLS, backup access |
| Đổi IAM/role/key/token | Privilege breadth, blast radius, signer trust |
| Đổi AuthN/SSO/IdP | Issuer, audience, identity binding, recovery flows |
| Đổi PDP/policy bundle | Permit semantics, obligation, epoch, fail behavior |
| Đổi CI/CD/deployment | Source trust, PR job secrets, artifact provenance |
| Đổi TLS/network/mesh | Workload identity, lateral movement, egress |
| Tách/nhập service/monolith | New boundaries, direct data paths, common-mode failures |
| Thêm đối tác/webhook/export | Data egress, destination trust, provider outcome |
| Đổi backup/restore/retention | Data recovery, key custody, privacy deletion |
| Đổi support/admin workflow | Impersonation, approval, break-glass, audit |
| Tăng quota/default/feature flags | Abuse potential, fail-open, resource exhaustion |
| Emergency hotfix/rollback | Old vulnerabilities, disabled guards, drift |

### 3.2. Phân biệt phạm vi PR với phạm vi hệ quả

Một PR chỉ sửa 10 dòng ở Kubernetes IAM policy nhưng mở `Resource: "*"` là rủi ro kiến trúc. Ngược lại, nhiều dòng refactor UI có thể ít ảnh hưởng security boundaries nếu không đổi data/control behavior.

### 3.3. Triage review theo mức ảnh hưởng

Gợi ý phân loại không thay risk policy của tổ chức:

| Mức | Tín hiệu | Review |
| --- | --- | --- |
| Critical | Mở quyền global admin/keys, vượt tenant, public PII, bỏ required AuthZ/audit | Chặn cho tới khi sửa hoặc risk authority quyết định ngoại lệ hợp lệ |
| High | Mở rộng đọc dữ liệu, worker privilege, backup/KMS, IdP/policy semantics, data egress | Security/domain review chuyên sâu, negative/fault tests |
| Medium | Thêm internal API/copy/cache/timeout với ràng buộc không đổi | Targeted threat delta + automated evidence |
| Low | Thay đổi không chạm trust/security state, giữ contract, có test | Automated checks + sampling/review phù hợp |

Risk không chỉ bằng số file. Một **change to backup delete policy** có thể phải dừng release dù code diff bằng một dòng.

### 3.4. Trigger review bắt buộc

- Có **new data flow** sang domain/account/region/third party.
- Có **new identity/privilege** hoặc trust issuer.
- Có **new permanent copy** hay thay retention/data classification.
- Có **new side effect** khi job async/retry.
- Có **fallback/degraded mode/exception** mới.
- Có **new public entry point** hoặc authorization action.
- Có **policy/config change** có thể chuyển DENY thành PERMIT.
- Có **migration/restore/rollback** thay trạng thái quyền/dữ liệu.
- Có **control removed or disabled** dù chỉ “tạm”.

## 4. Review packet: người đề xuất cần chuẩn bị gì?

Một review chất lượng bắt đầu bằng **bằng chứng có thể kiểm**, không phải một cuộc họp hỏi lại toàn bộ bối cảnh.

### 4.1. Phiếu thay đổi

```yaml
# Mẫu minh họa, không phải policy/config production.
changeRef: SD-REVIEW-284
title: Tenant-scoped asynchronous document export
owner: document-platform
securityReviewer: security-architecture
businessOwner: document-domain
scope:
  service: document-export
  operations: [request-export, execute-export, download-export]
  tenants: all
  dataClassification: RESTRICTED
  deploymentEnvironments: [staging, production]
securityDeltas:
  newEntryPoints: [POST-v1-exports]
  newIdentities: [export-worker]
  newDataCopies: [private-encrypted-export-output]
  newPrivileges: [scoped-document-read, scoped-object-write]
  changedFailureStates: [PENDING_AUDIT, AWAITING_RECONCILIATION]
requiredEvidence:
  - threat-model-delta
  - effective-iam-tests
  - resource-authorization-tests
  - rollback-and-recovery-plan
decisionStatus: PENDING_REVIEW
```

Mọi tên/ID là giả định. Không coi `securityReviewer` tự khai trong YAML là approval thật; **chữ ký, hệ thống review và quyền phê duyệt** phải được xác minh qua quy trình đáng tin.

### 4.2. Thành phần tối thiểu

1. **Problem statement**: lý do business và người dùng chịu ảnh hưởng.
2. **Before/after diagrams**: data plane, control plane, trust boundaries.
3. **Change inventory**: services, endpoints, jobs, policies, credentials, copies, providers.
4. **Security invariants** và **non-goals**.
5. **Threat model delta**: abuse cases mới và đường tấn công bị cắt hoặc thêm.
6. **Security design choices** cùng alternatives/tradeoffs.
7. **Failure-state/recovery matrix**.
8. **Test/evidence plan**: positive, negative, integration, IAM, chaos, DR.
9. **Release/rollback/monitoring**: rollout cohort, metrics, abort triggers, ownership.
10. **Residual risks**, exceptions và quyết định/phê duyệt.

### 4.3. Bằng chứng nào là đáng tin?

| Phát biểu | Bằng chứng yếu | Bằng chứng tốt hơn |
| --- | --- | --- |
| “Worker không đọc tenant B” | Developer nói đã thêm `WHERE tenant_id` | Actual sandbox identity deny + content test + DB constraints |
| “Backup an toàn” | Bucket đặt tên private | Effective delete/restore IAM + recovery drill |
| “PDP không fail-open” | Unit mock trả DENY | Fault injection timeout/500/malformed response + no effects |
| “Không duplicate charges” | Queue dedup flag | Stable business intent + provider reconciliation test |
| “Audit đầy đủ” | Có `logger.info` | Correlated decision/outcome và durable receipt semantics |
| “Policy đã rollout” | Git main có policy mới | Per-runtime policy digest/epoch + canary coverage |
| “Release có thể rollback” | Có image cũ | Tested rollback with schema/grant/policy compatibility |

### 4.4. Mẫu decision log

```text
Decision: REQUEST_CHANGES
Change: SD-REVIEW-284
Scope: Production release of async restricted export
Blocking finding:
  Worker identity can list every tenant object prefix.
Impact:
  A compromised worker can exfiltrate cross-tenant data.
Required remediation:
  Apply scoped IAM + verified resource-bound access.
Verification:
  Negative sandbox test as actual export-worker identity;
  denied list/get outside job scope; valid export still works.
Owner: Platform IAM owner
Re-review trigger: Evidence attached to reviewed artifact digest
```

Review record phải có **rõ ai làm gì và test gì để đóng finding**, không chỉ “security xem lại”.

## 5. Checklist nền tảng: tài sản, quyền và ranh giới tin cậy

### 5.1. Inventory tài sản

- [ ] Có danh mục dữ liệu theo **owner, tenant, classification, purpose, retention**.
- [ ] Có danh mục credentials/keys/certificates/secrets và consumers.
- [ ] Có danh mục control planes: IAM, KMS, policy publisher, backup, CI/CD, audit.
- [ ] Có danh mục active/inactive external integrations và destinations.
- [ ] Các copies (cache/replica/search/analytics/exports/logs/backup) được ghi nhận.
- [ ] Có “crown jewels”: dữ liệu/tác vụ khi mất gây confidentiality/integrity/availability impact lớn.
- [ ] Có bản đồ những principals có thể chạm assets qua **effective permissions**, không chỉ role labels.
- [ ] Các asset mới có lifecycle/owner ngay từ thiết kế; không chờ sau release.

### 5.2. Trust boundaries

- [ ] Đã vẽ chỗ data/authority chuyển từ client, gateway, service sang DB/worker/provider.
- [ ] Mỗi boundary có kiểm identity, authorization, input validity và transport.
- [ ] Header/body/queue fields từ bên ngoài **không tự trở thành trusted claims**.
- [ ] Workload identity khác delegated user permission; có binding rõ.
- [ ] Internal mTLS chỉ xác thực workload, không tự cho user đọc resource.
- [ ] Network “private” không thay resource-level AuthZ.
- [ ] Decision từ remote PDP có authenticated origin, version và request binding.
- [ ] PIP/resource attributes có authoritative source và freshness contract.
- [ ] Control-plane permissions được tách khỏi ordinary runtime.

### 5.3. Attack path review

Với mỗi foothold:

```text
Compromised client request
Compromised API process
Compromised worker/queue producer
Compromised low-privileged employee account
Compromised CI PR build
Lost/stale cloud credentials
Compromised external partner
```

Đặt câu hỏi: từ đó attacker có thể **đọc/bẻ khóa/gán quyền/sửa/xóa/khôi phục/che log** những assets nào? Có cạnh trust mới nào dẫn tới admin, backup hay cross-tenant data?

### 5.4. Kết luận không được dựa vào

- “Đây là endpoint nội bộ nên không cần AuthZ”.
- “Chúng ta đang dùng mTLS nên dữ liệu trong DB an toàn”.
- “Role tên `read_only` nên chắc chắn không đọc PII”.
- “Policy service trả DENY nên không thể có DB side effect”.
- “Có encrypted storage là data privacy hoàn tất”.

Mỗi câu trên phải được thay bằng **effective authority và test tại boundary**.

## 6. Checklist secure defaults và cấu hình

### 6.1. Request/action defaults

- [ ] Anonymous access tới sensitive endpoints mặc định bị chặn.
- [ ] Unknown action/resource/tenant không tự được cấp quyền.
- [ ] Missing authorization decision không được biến thành ALLOW.
- [ ] Missing scope dùng approved minimum scope hoặc invalid request, không `ALL`.
- [ ] Missing approval/step-up/quota không được giả đã hoàn tất.
- [ ] Public/private data classification được derive từ authority, không client khai.
- [ ] API error không tiết lộ raw PII, secret, internal stack hoặc resource existence ngoài policy.
- [ ] Signed URL/capability mặc định thời hạn ngắn và resource/audience-bound.
- [ ] User không thể chọn policy version cũ hoặc insecure algorithm.

### 6.2. Runtime/config defaults

- [ ] Security-critical config thiếu/invalid → startup fail-safe hoặc protected functionality disabled.
- [ ] Mặc định **không** mở bucket public, wildcard egress hoặc trust all TLS certificates.
- [ ] Không dùng shared default admin/root password.
- [ ] No debug mode in production exposing tokens/body.
- [ ] Feature flags thay đổi AuthZ cần control-plane approval, trace và expiry.
- [ ] Retry/timeout/queue/connection limits hữu hạn.
- [ ] Fallback được định nghĩa **theo action/data class**, không một `failOpen=true` toàn cục.
- [ ] Mọi exception có owner, scope, thời hạn và lý do.
- [ ] Rollback không khôi phục các insecure defaults đã sửa.

### 6.3. Pseudocode kiểm runtime config

```ts
// Pseudocode: startup guardrail, not a substitute for cloud IAM tests.
function validateSecurityDefaults(c: RuntimeConfig): void {
  if (!c.requireAuthentication) throw new ConfigurationError("AuthN required");
  if (c.unknownAction !== "DENY") throw new ConfigurationError("Default deny");
  if (c.outputBucketPublic) throw new ConfigurationError("Private output required");
  if (c.skipTlsVerification) throw new ConfigurationError("TLS verification required");
  if (c.allowRootFallback) throw new ConfigurationError("Root fallback forbidden");
  if (!c.auditSink || !c.policySource) {
    throw new ConfigurationError("Missing security dependency");
  }
}
```

### 6.4. Review câu “có cấu hình” bằng cách nào?

Kiểm cả **deployed effective state**: bucket/object ACL, IAM, DB grants, pod identity, network policy, actual policy bundle/version. Một file YAML tốt không giúp ích nếu runtime vẫn nhận wildcard policy từ chỗ khác.

## 7. Checklist identity, authentication và lifecycle

### 7.1. Danh tính người dùng

- [ ] Token/credential có issuer, audience, expiry, signature và binding kiểm đúng.
- [ ] AuthN errors không để API tự gán guest/admin role.
- [ ] Session/cookie controls phù hợp client và threat model; CSRF khi dùng cookies.
- [ ] Step-up authentication cho sensitive actions có assurance/time validity rõ.
- [ ] Account recovery/reset/MFA recovery có identity proofing và audit phù hợp.
- [ ] Revocation/logout/credential rotation semantics được định nghĩa rõ.
- [ ] Claims không tin từ HTTP headers của client hoặc untrusted reverse proxy.
- [ ] Identity source/cross-issuer migration có mapping/tách namespace tránh principal confusion.

### 7.2. Danh tính workload

- [ ] Mỗi service/worker/CI/backup workload có identity riêng khi risk yêu cầu.
- [ ] Workload identity bị scope theo audience/service/action; không global credentials.
- [ ] Short-lived credentials/rotation và revoke có runbook.
- [ ] Internal service authentication không thay end-user resource authorization.
- [ ] Quản lý long-lived integrations/partners với inventory, owner và expiration.
- [ ] Stolen credential drills kiểm time-to-revoke và data plane reach thực tế.
- [ ] Job grant/delegation bind actor, tenant, resource, purpose, action, TTL và workload.

### 7.3. Admin/support

- [ ] Không dùng shared support root account không attributable.
- [ ] Privileged support thao tác theo case, scope, expiry, approval và audit.
- [ ] SoD cho thao tác cấp quyền, sửa policy, xóa audit/backup khi risk đòi.
- [ ] Break-glass được thiết kế trước outage, có TTL/owner/hậu kiểm.
- [ ] Một admin không thể tùy ý chuyển thành identity user mà audit không phân biệt.

## 8. Checklist authorization và complete mediation

### 8.1. Policy model

- [ ] Canonical action vocabulary giữa REST, GraphQL, RPC, CLI và workers.
- [ ] Resource, tenant, owner, ACL, relation được lấy từ authoritative source.
- [ ] RBAC role gắn scope rõ; không dùng “admin” như global permission.
- [ ] ABAC/ReBAC rules có conflict/deny precedence và version semantics.
- [ ] Policy default DENY, unknown/indeterminate không thành PERMIT.
- [ ] Mandatory obligations (MFA, approval, quota) enforced trước side effect.
- [ ] Không cho client gửi `approved=true`, `isAdmin=true` làm authority.
- [ ] Không có trust path dựa duy nhất vào Gateway hay user-controllable RLS variable.

### 8.2. Enforcement paths

- [ ] Có PEP ở business/domain boundary trước DB/queue/storage effect.
- [ ] Worker revalidate execution-time rights/approved grant với expiry/revoke.
- [ ] Download/export/share lại kiểm current permission theo action risk.
- [ ] Direct DB/CLI/cron/maintenance bypass bị chặn bằng policy/data-layer permissions.
- [ ] Collection/list/search có per-item/filter policy, không chỉ list-level role.
- [ ] Field-level policy áp dụng cả filter/sort/count/aggregation/export khi cần.
- [ ] TOCTOU được xử lý bằng version/transaction/fencing hoặc consistency contract.
- [ ] Cache `PERMIT` có key context/versions/TTL/epoch tương ứng.
- [ ] Denied request **không có protected side effect**, được kiểm trực tiếp.

### 8.3. Anti-pattern và kiểm thử

```ts
// KHÔNG AN TOÀN: client scope + admin role thay resource PEP.
if (req.user.role === "admin" || req.body.isAdmin === true) {
  await db.contracts.update(req.params.id, req.body);
}
```

Thiết kế đúng yêu cầu verified subject, authoritative contract ownership/tenant, action-specific policy, obligations và conditional mutation tại commit. Một review phải tìm **mọi entry point**, không chỉ route chứa đoạn code minh họa.

## 9. Checklist data protection và privacy-by-design

### 9.1. Data flow

- [ ] Đã vẽ source → processing → cache/index/queue → export/provider → backup/deletion.
- [ ] Data có classification, purpose và lawful/contractual constraints khi áp dụng.
- [ ] Chỉ thu thập/truyền minimum attributes cần cho nghiệp vụ/policy.
- [ ] Schema/API/logs không tự lưu raw tokens, passwords, sensitive payloads.
- [ ] PII trong non-production được synthetic/masked theo chính sách.
- [ ] Copies ở read replica, search, analytics, CDN, browser offline storage được kiểm scope.
- [ ] Third-party transfer có data minimization, destination trust và DPA/contract review khi cần.

### 9.2. Encryption và keys

- [ ] TLS/mTLS phù hợp endpoint/workload, certificate validation đầy đủ.
- [ ] Key purpose/scope rõ: data encryption khác signing/backup keys.
- [ ] KMS grants không wildcard và không dùng root fallback khi DENIED.
- [ ] Key rotation/revocation/recovery test được, không làm mất khả năng restore vô tình.
- [ ] Không log plaintext secrets, raw signed URLs, full decrypted exports.
- [ ] Backup/WAL/object versions phù hợp classification, retention, deletion và recovery.
- [ ] Data at rest encrypted **không thay AuthZ** đối với ứng dụng có quyền decrypt.

### 9.3. Privacy lifecycle

- [ ] Retention và deletion áp dụng cả dữ liệu dẫn xuất/copies/staging.
- [ ] Restore snapshot cũ không bỏ qua privacy deletion và revoked grants hiện hành.
- [ ] Sensitive exports/signed URLs có TTL và revocation semantics rõ.
- [ ] Audit giữ đủ accountability nhưng không thừa PII.
- [ ] Dữ liệu bị xóa/corrected trong source có propagation sang downstream systems theo contract.
- [ ] Legal hold, backup immutability và delete obligations có conflict handling.

## 10. Checklist database, migrations và toàn vẹn dữ liệu

### 10.1. Effective database permissions

- [ ] Runtime không chạy bằng database superuser/table owner nếu không cần.
- [ ] Role `read_only` đã được kiểm **đúng tables/views/rows**, không chỉ có tên đọc.
- [ ] Chỉ migration identity có DDL trong thời gian/phạm vi cần thiết.
- [ ] Role inheritance, ownership, BYPASSRLS và SECURITY DEFINER functions được xét.
- [ ] DB credentials của API, worker, BI và backup không dùng chung.
- [ ] SQL injection mitigations, prepared/bound parameters, input validation có negative tests.
- [ ] Một compromised API/worker không đọc hay mutate mọi tenant chỉ vì có arbitrary SQL.
- [ ] RLS/session attributes có trust model: caller có thể tự đổi biến tenant không?

### 10.2. Schema và domain invariants

- [ ] Tenant ID/foreign keys/reference ownership hợp lệ trong schema.
- [ ] Constraints bảo vệ business invariant quan trọng ở commit, không chỉ UI.
- [ ] Concurrency có transaction isolation/optimistic locking theo use case.
- [ ] Authorization TOCTOU giữa PDP check và DB commit được kiểm.
- [ ] Sensitive record update/delete có audit ở đúng outcome.
- [ ] Bulk changes/backfills scope theo tenant và có checkpoints.
- [ ] Không biến một lỗi import thành partial cross-tenant write.
- [ ] Unknown provider/external effect có reconciliation trước retry.

### 10.3. Migration lifecycle

```text
EXPAND: add compatible constrained schema
MIGRATE: backfill bounded, verify records/tenant and audit
SWITCH: use new path, shadow/canary with negative/positive tests
CONTRACT: revoke old credentials/routes, remove deprecated access
```

- [ ] Có authoritative source trong quá trình dual-read/dual-write.
- [ ] Migration script có identity JIT, phê duyệt và không để credentials trong app runtime.
- [ ] Data validation so source/destination records và classification.
- [ ] Backfill idempotent, checkpointed, bounded và có reconciliation.
- [ ] Rollback xét data và external side effects, không chỉ đổi schema.
- [ ] Legacy clients được bảo vệ bằng adapter chứ không quay lại root permissions.
- [ ] Contract phase xóa old IAM/ACL/redundant data, có monitoring consumers.

### 10.4. Ví dụ conditional mutation

```sql
-- Minh họa, cú pháp placeholders phụ thuộc driver.
UPDATE contracts
SET status = 'APPROVED',
    version = version + 1
WHERE contract_id = :verified_contract_id
  AND tenant_id = :verified_tenant_id
  AND status = 'DRAFT'
  AND version = :expected_version
  AND acl_epoch = :evaluated_acl_epoch
RETURNING contract_id, version;
```

**Giới hạn:** một version comparison **không tự bảo vệ** grant nếu permission source khác không tăng `acl_epoch` hoặc DB role có thể bỏ qua query. Cần current authz/revocation authority và effective data permission theo threat model.

### 10.5. Review tình huống “migrate 10 dòng”

Một schema migration đổi `tenant_id nullable` thành “nếu thiếu thì dùng tenant mặc định”. Điều đó có thể gán dữ liệu vào **nhầm tổ chức**; cần block/reconcile records thiếu owner, không tự quy về tenant A chỉ để migration pass.

## 11. Checklist queues, workers và external side effects

### 11.1. Async trust boundary

- [ ] Queue chỉ là transport; message producer và payload phải authenticate/validate.
- [ ] `approved=true` trong message không thay approval/grant authoritative.
- [ ] Worker có workload identity riêng, grant bind actor/tenant/action/resource/TTL.
- [ ] Authorization được kiểm tại execution hoặc có bounded capability semantics được phê duyệt.
- [ ] Grant revoke/expiry khi queue delay có expected behavior.
- [ ] DLQ replay/backfill có operator authorization và audit.
- [ ] Event schema changes versioned; unknown required fields fail securely.

### 11.2. Idempotency và partial failure

- [ ] Stable command/business intent ID từ admission tới worker/provider.
- [ ] Atomic admission/outbox khi cần nhất quán DB với event intent.
- [ ] Duplicate/reordered delivery không tạo duplicate logical effects.
- [ ] Worker claim có lease/fencing và state/version guard.
- [ ] Retry budgets/TTL và backoff/jitter được đặt, không infinite retry.
- [ ] Lost ACK **sau external commit** được coi là unknown outcome.
- [ ] Reconciler đối chiếu provider/storage bằng stable identity trước retry.
- [ ] Cancel/expiry không giả định đã đảo external effect.
- [ ] Failed jobs/staging/output có cleanup và quota release.

### 11.3. Payment/email/export/webhook

- [ ] Provider destination và credential scope được allowlist/validate.
- [ ] Idempotency key tương thích actual provider behavior; không assume mọi API hỗ trợ.
- [ ] Không retry tạo charge/email/export với business ID mới sau timeout không rõ.
- [ ] Webhook signature + replay protection + event-order semantics được test.
- [ ] Outbound data minimization và logging redaction.
- [ ] Outcome `PENDING/UNKNOWN/COMMITTED` có meaning và audit riêng.
- [ ] Queue overload một tenant không làm critical jobs bị cạn capacity.

### 11.4. State-machine review

```mermaid
stateDiagram-v2
    [*] --> VALIDATING
    VALIDATING --> DENIED: No current permission
    VALIDATING --> QUEUED: Approved intent committed
    VALIDATING --> DEFERRED: Policy unavailable
    QUEUED --> RUNNING: Current grant + atomic lease
    QUEUED --> EXPIRED: Grant deadline
    RUNNING --> RETRY_WAIT: Known retryable before effect
    RUNNING --> UNKNOWN_OUTCOME: Effect may have committed
    RUNNING --> COMPLETED: Effect and evidence verified
    RUNNING --> FAILED_FINAL: Permanent failure
    UNKNOWN_OUTCOME --> COMPLETED: Reconcile verified commit
    UNKNOWN_OUTCOME --> RETRY_WAIT: Proven no effect
    RETRY_WAIT --> QUEUED: Bounded retry and fresh grant
    DENIED --> [*]
    DEFERRED --> [*]
    COMPLETED --> [*]
    FAILED_FINAL --> [*]
    EXPIRED --> [*]
```

**Đây là sơ đồ rút gọn cho review**, không tự bảo đảm transaction/fencing/compensation. Nếu cancellation/audit/cleanup là bắt buộc, bổ sung states và test corresponding guards. Một reviewer cần hỏi vì sao **UNKNOWN_OUTCOME không chuyển thẳng sang retry blind**.

## 12. Checklist API, transport và network isolation

### 12.1. API surface

- [ ] Có inventory REST/GraphQL/RPC/WebSocket/webhook và versions đã public.
- [ ] Mỗi new endpoint có action/resource permission, limits, validation và audit phù hợp.
- [ ] Unknown methods/routes/fields không làm bypass controller.
- [ ] Input schema validation/type conversion đủ chống boundary confusion.
- [ ] Errors không chứa stack trace, raw SQL, keys hoặc sensitive existence.
- [ ] Pagination/filters/query limits tránh excessive data/resource consumption.
- [ ] Bulk endpoints không bypass per-item ACL.
- [ ] SSRF/path traversal/URL redirect được đánh giá khi nhận destination/path từ user.
- [ ] File uploads có size/type/storage scope và scanning theo risk.

### 12.2. Network/transport

- [ ] TLS được xác minh đầy đủ; no `rejectUnauthorized=false` trong production.
- [ ] Workload mTLS/service identity có issuer/audience/revocation rõ.
- [ ] Ingress/egress mở đúng ports/destinations cần thiết.
- [ ] Cloud metadata/identity endpoints được hạn chế theo khả năng của nền tảng.
- [ ] Lateral service calls được giới hạn theo network và IAM.
- [ ] DNS/direct-IP/host-network/proxy bypass được threat model.
- [ ] Network policies có effective deny/allow tests, không chỉ YAML.
- [ ] Không dùng blanket outbound `0.0.0.0/0` cho worker chỉ cần KMS/internal data.

### 12.3. Reverse proxy trust

Một service có thể tin `X-Forwarded-User`/`X-Tenant-ID` từ proxy đã chứng thực. Reviewer phải xác minh **untrusted clients không gọi trực tiếp service** hoặc gửi headers mà service tin; trust chain và signed identity propagation được bảo vệ. Không dùng arbitrary proxy header như AuthN.

### 12.4. CORS và browser authorization

CORS có vai trò hạn chế một số browser cross-origin reads; **không thay API AuthN/AuthZ** và không chặn non-browser clients. Với cookie-based sessions, cần CSRF defense phù hợp và SameSite/Cookie flags; không dùng CORS wildcard với credentials nhạy cảm theo cách không được kiểm.

## 13. Checklist dependencies và supply-chain evolution

### 13.1. Trước khi thêm dependency

- [ ] Dependency có mục đích cụ thể, owner, version, license và nguồn distribution tin cậy.
- [ ] Đánh giá quyền cần thiết ở build time, runtime và deploy time.
- [ ] Có update/patch cadence và owner khi xảy ra vulnerability.
- [ ] Lockfile/immutable digest và integrity checks áp dụng theo ecosystem.
- [ ] Không tải/chạy script từ network ở production boot nếu không kiểm nguồn.
- [ ] Có SBOM/provenance phù hợp risk và artifact flow.
- [ ] Không để một optional dependency có quyền đọc full secrets vì “tiện debug”.
- [ ] Phân tích alternative ít phụ thuộc/quyền hơn.

### 13.2. Build-time trust boundaries

```text
Untrusted pull request
   -> sandbox build and tests (no prod secrets)
   -> reviewed/protected source
   -> controlled release build/artifact digest
   -> security checks + attestation
   -> trusted deployment controller
   -> production workloads with scoped identity
```

- [ ] PR/test jobs không có production deploy/KMS/DB/backup credentials.
- [ ] Protected branch/review/signing/digest policy phù hợp criticality.
- [ ] Untrusted install scripts/plugins không chạy trong privileged deploy context.
- [ ] Artifact deploy đúng digest đã test, không mutable `latest` khác digest.
- [ ] Container base images/dependencies có review cadence và pinned sources.
- [ ] Release rollback không lấy lại artifact đã biết vulnerable.

### 13.3. Mối nguy của một thư viện “chỉ đọc”

Một dependency chạy trong API process vẫn có thể đọc environment secrets và gọi network nếu process có quyền ấy. Review không chỉ phân loại package là “view-only”; kiểm **runtime privilege boundary**, filesystem/network reach, secrets exposure và sandbox strategy.

## 14. Checklist CI/CD, Infrastructure-as-Code và release governance

### 14.1. IaC/security policy

- [ ] IAM policy diff được review với effective permissions, deny boundaries và transitive roles.
- [ ] No wildcard resources/actions ngoài approved scoped exception.
- [ ] Security groups/network routes chặt hơn hoặc tương đương trước thay đổi.
- [ ] Storage access/immutability/retention/KMS key policy không tự nới.
- [ ] Backup restore/delete quyền tách khỏi application runtime.
- [ ] Logs/audit reader/editor permissions và retention được kiểm.
- [ ] Infra destroy/change dùng protected workflow với owner.
- [ ] Secret injection/rotation không làm lộ plaintext trong state/logs.
- [ ] IaC scan bổ sung **runtime permission verification**, không thay nó.

### 14.2. Release pipeline

- [ ] Build artifact digest/provenance gắn với review evidence.
- [ ] Policy bundle/schema/config versions tương thích release code.
- [ ] Canary cohort gồm permission-sensitive paths, worker/CLI và negative probes.
- [ ] Promotion có coverage/telemetry, không “không có errors = PASS” khi monitoring down.
- [ ] Rollback có tương thích schema/data/grants/kho chứa và revoked rights.
- [ ] Old credentials/routes/flags được tắt sau cutover, có owner/deadline.
- [ ] Temporary exceptions được tự hết hạn/review.
- [ ] Emergency release không xóa hard constraints; approval/audit theo incident authority.

### 14.3. Policy release model

Một policy thay `contract.share` cần:

```text
Proposal + threat delta
  -> policy test matrix
  -> independent review/approval
  -> verified artifact with version/epoch
  -> shadow decision diff
  -> canary enforcement
  -> monitor deny/allow outcomes and runtime epoch
  -> broad promotion
  -> revoke old/invalid policy access
```

Shadow evaluation **không phải enforcement**: nếu old rule đang ALLOW sai, shadow DENY chỉ là quan sát cho đến khi PEP chuyển sang bản mới.

## 15. Checklist observability, audit và accountability

### 15.1. Security decisions và outcomes

- [ ] Có actor, workload executor, tenant, action, resource scope, policy version.
- [ ] Có decision vs final enforcement vs actual outcome, không đồng nhất.
- [ ] Logs/metrics không chứa raw JWT, passwords, PII payload, signed URLs.
- [ ] Audit sink có identity/storage policy riêng, app không được sửa/xóa tất cả evidence.
- [ ] Mandatory audit failure có durable outbox/receipt hoặc safe blocking semantics.
- [ ] Event IDs, timestamps, request/job correlation và integrity phù hợp điều tra.
- [ ] Unknown external effect có evidence riêng, không ghi “success” mù.
- [ ] Reader access, retention, legal hold và data minimization cho audit được review.

### 15.2. Metrics phải phản ánh control coverage

| Metric | Review question |
| --- | --- |
| `authz_denied_count` | Có BOLA/role attempts bất thường? |
| `authz_indeterminate_count` | PDP/PIP đang làm hoạt động bị defer? |
| `policy_version_by_runtime` | Có vùng/worker còn bản cũ vulnerable? |
| `job_unknown_outcome_age` | Có lost ACK không được reconcile? |
| `worker_grant_expired_count` | Có stale worker execution? |
| `audit_receipt_lag` | Có mandatory evidence mất? |
| `security_heartbeat_age` | Monitoring pipeline có đang hoạt động? |
| `iam_wildcard_grant_diff` | Có quyền mới mở quá rộng? |
| `backup_restore_drill_age` | DR practice có còn có giá trị? |
| `cross_tenant_denied_count` | Những boundary nào đang bị thử? |

Metric names minh họa. Không đặt PII/tenant ID chưa được cho phép thành labels gây cardinality/correlation leak. Kết quả 0 errors khi collector mất không phải bằng chứng “không có sự cố”.

### 15.3. Incident response readiness

- [ ] Incident runbook cho compromised credentials/service/policy signer.
- [ ] Có thể isolate một worker/tenant/capability mà không mở root quyền toàn hệ thống.
- [ ] Có recovery identity/approval/JIT ngoài dependency đang lỗi.
- [ ] Bằng chứng có thể bảo toàn/verify và truy vấn với scope.
- [ ] Time-to-detect/time-to-revoke được đo bằng drill.
- [ ] Có post-incident action register và regression tests.
- [ ] DR restore kiểm current revocations/privacy deletions trước production promote.

## 16. Checklist availability, fail-secure và recovery

### 16.1. Failure-state taxonomy

| State | Nghĩa | Quy tắc |
| --- | --- | --- |
| `DENY` | Policy xác định không cho | Không protected effect |
| `NOT_APPLICABLE` | Không policy rule phù hợp | Không tự PERMIT |
| `INDETERMINATE` | Không thể đánh giá | Defer/deny theo action risk |
| `PENDING_APPROVAL` | Thiếu verified obligation | Chưa thực thi |
| `CONFLICT` | State/ACL version thay đổi | Re-evaluate |
| `RETRY_WAIT` | Lỗi tạm, chưa có effect mơ hồ | Bounded retry, fresh grant |
| `UNKNOWN_OUTCOME` | Effect có thể đã xảy ra | Reconcile trước retry |
| `FAILED_FINAL` | Không retry theo policy | Cleanup/alert |
| `EXPIRED/CANCELLED` | Không được thực thi mới | Revoke/cleanup/fence |

### 16.2. Các câu hỏi bắt buộc

- [ ] Mỗi dependency (IdP/PDP/PIP/DB/KMS/storage/queue/audit) có fail behavior rõ.
- [ ] Timeout không được tự hiểu là DENY hoặc COMMITTED nếu chưa có evidence.
- [ ] Lỗi policy không thành `catch → ALLOW`.
- [ ] KMS lỗi không tạo plaintext fallback.
- [ ] Audit bắt buộc down không âm thầm thành “disable audit”.
- [ ] Quota store down không thành unlimited operations.
- [ ] Circuit breaker/bulkhead không bỏ mandatory security checks.
- [ ] Unknown provider outcome có stable business ID + reconciliation.
- [ ] Retry budgets/backoff/deadline hữu hạn và tuân thủ grant expiry.
- [ ] Cancellation có semantics với in-flight side effect, không hứa “undo” mọi tác động.
- [ ] DR/rollback bảo vệ keys, current policy epoch, revoked rights và privacy state.

### 16.3. Scenario drill

```text
T0: API authorizes a payment/export command
T1: Queue stores command
T2: User authorization is revoked
T3: Worker retries command after network partition
T4: Provider may have committed but ACK was lost
T5: Audit sink is unavailable
```

Một thiết kế an toàn cần phân biệt **new execution sau revoke**, **unknown external effect**, **mandatory audit**, **idempotent retry** và **cleanup**, không đưa tất cả về `RETRY`.

## 17. Checklist people, usability và operational abuse

### 17.1. Human factors

- [ ] Người dùng biết tại sao cần approval/MFA và cách hoàn tất hợp lệ.
- [ ] Support không phải sử dụng shared admin account để “làm hộ”.
- [ ] Privileged workflows có UI/CLI an toàn, scoped và dễ review.
- [ ] Permissions dễ hiểu, không nhiều role aliases mơ hồ.
- [ ] False-deny/error messages phân biệt thiếu quyền với dependency outage.
- [ ] Escalation/break-glass tồn tại nhưng không mở vô hạn.
- [ ] Incident runbooks có người chịu trách nhiệm, không đòi truy cập root password trong docs.
- [ ] Reviewers có thời gian và diff/evidence đủ rõ, tránh review fatigue.

### 17.2. No-blame không có nghĩa no-accountability

Mục tiêu review là phát hiện lỗi hệ thống và hoàn thiện guardrails trước production, không dùng checklist để đổ lỗi cá nhân sau sự cố. Nhưng approvals, exception owners, deadline và audit phải **truy được trách nhiệm ra quyết định**.

### 17.3. Security override pressure

Nếu kiểm quyền mới gây outage, team có thể muốn bật `SKIP_AUTHZ`/DB root để khôi phục. Checklist phải yêu cầu **planned safe repair**, scoped emergency grant/TTL và tests, không bình thường hóa blanket bypass.

## 18. Đưa checklist vào vòng đời review: từ idea tới production

### 18.1. Security review phải có nhiều cổng khác nhau

```mermaid
flowchart LR
    IDEA["Proposal"]
    TRIAGE["Security delta triage"]
    DESIGN["Threat model + ADR"]
    CODE["PR & policy/IAM review"]
    TEST["Integration + negative/fault tests"]
    CANARY["Canary with observability"]
    PROD["Production rollout"]
    DRIFT["Post-release drift + incident review"]
    IDEA --> TRIAGE --> DESIGN --> CODE --> TEST --> CANARY --> PROD --> DRIFT
    DRIFT -. "new finding / changed assumptions" .-> TRIAGE
```

Mỗi gate giải quyết một câu hỏi khác:

- **Triage:** Thay đổi có chạm boundary, permissions hoặc dữ liệu nhạy cảm không?
- **Design:** Kiến trúc có thể giữ invariants với các failure scenarios dự kiến không?
- **PR:** Implementation có giống thiết kế và không thêm đường bypass không?
- **Integration:** Các lớp có thật sự enforce cùng scope và side effects không?
- **Canary:** Runtime/permissions/monitoring thực tế có đạt và không drift không?
- **Production:** Rollout/rollback/DR/revocation contract được quản lý thế nào?
- **Post-release:** Điều gì đã đổi sau sign-off; assumptions còn đúng không?

### 18.2. Gate 0 — Security change triage

Yêu cầu tối thiểu:

```text
Change ID / owner
Changed assets and classifications
New/changed actors and identities
New entry points/data flows/copies
Changed IAM/policy/defaults/failure behavior
Potential tenant/data/control-plane impact
Review depth and reviewers required
```

Không cho phép người đề xuất tự giảm risk level nếu thay đổi có hard critical trigger mà không có authority khác xem xét.

### 18.3. Gate 1 — Thiết kế

- [ ] Before/after diagrams có cả data/control/recovery planes.
- [ ] Trust boundaries và policy enforcement points được đánh dấu.
- [ ] Các **security invariants** cũ và mới có owner và test.
- [ ] Threat model gồm initial foothold, lateral movement và blast radius.
- [ ] Decision so sánh ít nhất alternatives phù hợp, có tradeoffs.
- [ ] Failure-state/reconciliation/restore được giải quyết trước coding.
- [ ] Resource/tenant/AuthZ ownership và privacy lifecycle rõ.
- [ ] Critical unresolved risks được ghi blocker hoặc explicit accepted risk theo authority.

### 18.4. Gate 2 — Pull request và review kỹ thuật

- [ ] Security-sensitive code/config/roles khác baseline được nêu trong diff.
- [ ] PR tests bao phủ denied and permitted paths.
- [ ] Không mở `*` IAM permissions chỉ để tests pass.
- [ ] Feature flags có protected ownership và expiry.
- [ ] Không thêm secrets, raw PII fixtures hoặc private keys vào repository.
- [ ] Có tests khi unknown input/action/config và dependency timeout.
- [ ] Dependency/CI scripts không dùng privileged context từ untrusted PR.
- [ ] ADR/design decisions và implementation tương thích.

### 18.5. Gate 3 — Integration/pre-production

- [ ] Chạy với **actual sandbox roles** cho DB/storage/KMS/network.
- [ ] Policy bundle/service version và PIP attributes đúng schema.
- [ ] REST/GraphQL/queue/worker/direct CLI paths được test.
- [ ] Cross-tenant và unauthorized actions không side effect.
- [ ] Idempotency/replay/TOCTOU và lost ACK được kiểm.
- [ ] DR/rollback runbook được tập nếu impact đủ cao.
- [ ] Audit events có đối chiếu outcome và không lộ secrets/PII.
- [ ] Performance/latency/availability legitimate workflows đạt tiêu chí.

### 18.6. Gate 4 — Canary

- [ ] Tách cohort/tenant/feature flag không tạo bypass giữa routes.
- [ ] Metrics có heartbeat, policy epoch, errors và actual business effects.
- [ ] Canary có valid/invalid representative flows, không chỉ health-check.
- [ ] Monitoring không thiếu nguồn; zero errors có source freshness.
- [ ] Tỷ lệ false-deny/error budget/queue lag nằm trong giới hạn.
- [ ] Rollout có stop/abort triggers và owner theo phiên bản chính xác.
- [ ] Known-good rollback không khôi phục policy hoặc IAM vulnerable.

### 18.7. Gate 5 — Production completion

- [ ] Mọi nodes/workers/regions chạy approved artifact/policy digest.
- [ ] Old credentials, routes, grants, exceptions được revoke/retire theo plan.
- [ ] Backup/audit/KMS/recovery vẫn đáp ứng security & availability objectives.
- [ ] Data copies/retention/deletion propagation đã hoạt động.
- [ ] Post-release follow-ups có owner/deadline và không giấu open critical findings.
- [ ] Audit sign-off scope/assumptions được lưu, không chỉ trạng thái “DONE”.

## 19. Kiểm chứng security invariants bằng negative tests

### 19.1. Invariant phải có đối chứng thất bại

Viết:

```text
Invariant:
  No tenant A identity reads tenant B customer documents.

Enforcement:
  Trusted identity context + domain resource PEP + scoped DB IAM.

Negative test:
  Synthetic user A requests B document using REST, GraphQL,
  worker job and direct sandbox DB role.

Evidence:
  No B document bytes/objects, no forbidden DB/storage effects,
  appropriate DENY/audit, policy and workload versions recorded.
```

Tránh “unit test mock policy trả false” là bằng chứng duy nhất. **Điều cần chứng minh là không có forbidden effect trong boundary thật.**

### 19.2. Cấu trúc test dễ review

| Trường | Nội dung |
| --- | --- |
| Test ID | SD-NEG-017 |
| Invariant | Cross-tenant object read denied |
| Assumed foothold | Authenticated tenant A user |
| Entry point | REST + GraphQL |
| Effective principal | Verified test identity tenant A |
| Target resource | Synthetic tenant B document |
| Expected response | DENY/404 as contract |
| Forbidden effect | No B bytes, no export, no side-channel count |
| Actual proof | DB/storage query and event traces |
| Version scope | Commit, policy epoch, IAM digest |
| Reviewer | Domain + security |

### 19.3. Mutation testing

Một cách kiểm coverage là **cố tình** (chỉ trong môi trường thử nghiệm) bỏ một PEP, đổi `INDETERMINATE` thành `PERMIT` hoặc mở wildcard role. Test suite phải **fail**. Nếu mọi tests vẫn xanh, coverage chưa chứng minh boundary đó.

### 19.4. Side-effect assertions

```ts
// Pseudocode test: synthetic tenants and actual sandbox guardrails.
it("rejects cross-tenant export with no protected effects", async () => {
  const userA = await fixtureUser("tenant-A");
  const beforeBJobs = await jobStore.count("tenant-B");
  const beforeBObjects = await objectStore.count("tenant-B");

  const response = await api.as(userA).post("/exports", {
    projectRef: "project-B"
  });

  expect([403, 404]).toContain(response.status);
  expect(await jobStore.count("tenant-B")).toBe(beforeBJobs);
  expect(await objectStore.count("tenant-B")).toBe(beforeBObjects);
});
```

Một test HTTP status không đủ nếu request đã đọc dữ liệu trước khi trả 403 hoặc ghi event/queue trái quyền. Test nên assert **DB, queue, object storage và provider effects**, không chỉ response.

### 19.5. Chính sách test theo độ tin cậy của bằng chứng

| Bằng chứng | Giới hạn | Bổ sung |
| --- | --- | --- |
| Unit test policy | Không chứng minh PEP gọi đúng ở mọi route | Service integration |
| Static lint | Không xác nhận quyền IAM hiệu lực | Sandbox permission probes |
| Mocked DB | Không xác nhận RLS/role inheritance | Real DB roles in controlled test |
| Screenshot UI | Không chặn direct API/CLI | Direct endpoint tests |
| IaC diff | Có thể khác runtime state | Deployed effective policy check |
| Pen-test snapshot | Chỉ tại time/version được test | Continuous regression/monitoring |

## 20. Review failure-state và resilience như một policy

### 20.1. Không thể dùng một fallback cho mọi action

Một PDP không trả lời có thể cho phép **public static content được xác minh còn hạn** dùng cache, nhưng không cho phép **grant admin role**. Một KMS outage có thể khiến export job RETRY_WAIT nhưng không cho phép ghi plaintext. Chọn failure behavior theo confidentiality/integrity/availability requirements.

### 20.2. Decision table

| Dependency | Fault | Action nhạy cảm | Hành vi an toàn |
| --- | --- | --- | --- |
| IdP | Invalid signature | Change role | Reject, no grant |
| PDP | Timeout | Share restricted doc | Defer/deny, no share |
| PIP | Stale ACL | Modify contract | Revalidate/fence, no stale edit |
| DB | Commit ACK lost | Create job | Read canonical record before retry |
| Queue | Duplicate message | Bill/export | Dedup by business intent |
| Provider | Committed, ACK lost | Charge | Reconcile; no new random key |
| KMS | Unavailable | Export archive | No plaintext fallback |
| Storage | Upload ambiguous | Download file | No URL until verified |
| Audit | Required receipt absent | Sensitive mutation | Durable intent/pending or block |
| Quota store | Unavailable | Bulk export | Bounded fallback or defer, not unlimited |
| Cache | Stale permit | Admin action | Fresh authority/epoch or deny |
| DR | Old snapshot restored | Identity and PII | Reapply revocations/privacy state before promote |

### 20.3. Mỗi trạng thái có owner và deadline

```text
PENDING_APPROVAL:
  owner: approver workflow
  expiration: approval deadline
  effect: none

RETRY_WAIT:
  owner: scheduler
  expiration: max attempts/time budget
  effect: known safe before retry

UNKNOWN_OUTCOME:
  owner: reconciler/on-call
  expiration: investigation/escalation deadline
  effect: could exist; do not retry blindly

PENDING_AUDIT:
  owner: audit delivery/recovery
  expiration: receipt SLA + safe cleanup
  effect: staged but not released if audit mandatory
```

### 20.4. Test đúng checkpoint lỗi

Một test storage error *trước khi write* không phát hiện tình huống “object write commit rồi ACK mất”. Review phải yêu cầu fault injection **cả trước và sau external side effect** đối với operation có risk.

### 20.5. Availability không được đổi lấy quyền vô hạn

Nếu least-privileged role bị thiếu grant hợp lệ, sửa grant tối thiểu qua review/canary. **Không** dùng root fallback tự động để “fix 403”. Nếu một control gây false-deny phổ biến, cần điều chỉnh UX/latency và evidence, không bỏ control.

## 21. Review tăng dần và rollback với security delta

### 21.1. Tăng dần không đồng nghĩa bảo vệ một phần rồi tuyên bố xong

```text
INVENTORIED
  -> MODELED
  -> SHADOWED
  -> CANARY_ENFORCED
  -> ENFORCED
  -> LEGACY_RETIRED
  -> VERIFIED
```

**SHADOWED ≠ ENFORCED**. Nếu security fix ở policy mới chỉ chạy shadow trong khi legacy ALLOW còn thực thi, risk vẫn tồn tại. Phải có **compensating control và deadline**.

### 21.2. Canary cohort

- [ ] Có representative valid traffic và negative probes.
- [ ] Sensitive action/worker/CLI/GraphQL paths được tính vào coverage.
- [ ] Có owner/abort triggers cho policy false deny, outage, data leakage.
- [ ] Đo p95/p99, queue lag, invalid permits, denied effects và audit freshness.
- [ ] Có trusted version/digest của app, policy, IAM, schema và migration.
- [ ] Client không thể chọn endpoint/region đang dùng policy cũ dễ hơn.

### 21.3. Rollback checklist

- [ ] Known-good artifact có provenance và test evidence tương ứng.
- [ ] Không quay về policy đã biết vulnerable/`allow all`.
- [ ] DB schema/migration/data compatibility rõ; “git revert” chưa đủ.
- [ ] Revoke/role changes không bị đảo ngoài ý muốn.
- [ ] Queue/in-flight jobs/unknown provider effects được xử lý.
- [ ] Data copies/exports/signed URLs đã phát không bị bỏ qua.
- [ ] KMS/key/backup state vẫn recoverable với quyền phù hợp.
- [ ] Emergency exception có scope, TTL, approval, audit và auto-expiry.
- [ ] Rollback được thử trong sandbox/staging, với negative/positive tests.

### 21.4. Cutover identity

```text
T0: Old shared credential used by service and workers
T1: New scoped workload identities created and tested
T2: Canary consumer switched to new identity
T3: Remaining consumers migrated
T4: Old credential revoked and denied
T5: Traffic/IAM/secret references verified retired
```

Cho đến khi T4/T5 thực hiện, **rủi ro credential cũ vẫn tồn tại**. Checklist không được tự đánh dấu “least privilege complete” tại T1 chỉ vì đã tạo identity mới.

## 22. Xử lý security findings, blocker và risk acceptance

### 22.1. Một finding có cấu trúc

```yaml
# Mẫu review finding, không chứa PII/secret.
findingRef: SEC-REV-117
changeRef: SD-REVIEW-284
category: AUTHORIZATION_BOUNDARY
severity: HIGH
title: Export worker can read cross-tenant documents
violatedInvariant: S1
evidence:
  testRef: sd-neg-worker-09
  artifactDigest: sha256-placeholder
impact: Confidentiality scope exceeds job grant
owner: export-platform
remediation: Scope DB role and enforce current resource grant
status: OPEN
dueReview: at-next-release-gate
```

**Không dùng giá trị placeholder làm bằng chứng thật.** Severity phải xét actual asset reach/foothold/context; không đánh đồng mọi findings.

### 22.2. Quyết định review

| Decision | Khi nào | Điều kiện |
| --- | --- | --- |
| APPROVE | Invariants đạt, evidence đủ, risk trong ngưỡng | Ký rõ artifact/scope |
| APPROVE WITH CONDITIONS | Non-blocking gaps có owner và deadline | Theo dõi/post-release check |
| REQUEST CHANGES | Thiếu tests, sơ đồ hoặc remediation cụ thể | Chưa coi gate đạt |
| BLOCK | Critical hard invariant bị phá, không thể chấp nhận theo policy | Không promote |
| RISK ACCEPTED | Residual risk được đúng authority phê duyệt | Scope, expiry, compensating controls, revisit |

**Risk acceptance không phải cách “đóng ticket”** cho một hard constraint hoặc vi phạm pháp lý không thể miễn trừ; authority/policy của tổ chức phải xác định rủi ro nào được phép chấp nhận.

### 22.3. Risk acceptance phải có nội dung

Một exception hợp lệ cần:

- Mô tả **rủi ro cụ thể** và các assets/actors bị ảnh hưởng.
- Lý do không thể sửa ngay, phương án thay thế đã xét.
- Compensating controls thực sự có hiệu lực.
- Người có authority chấp nhận và ngày duyệt.
- Phạm vi tenant/workload/action, thời hạn tự hết.
- Monitoring, rollback và trigger thu hồi exception.
- Review date và remediation owner.

“Accept risk because deadline tomorrow” không đủ cho một security boundary quan trọng.

### 22.4. Một blocker tốt phải có đường sửa

Không chỉ ghi “IAM quá rộng”. Ghi **principal, resource, action, expected scope, negative test và owner**. Người thực hiện có thể làm ngay và reviewer có thể kiểm kết quả.

## 23. Architecture Decision Record (ADR) và evidence trace

### 23.1. Khi nào cần ADR?

Khi thay đổi trust boundary/identity/policy/data plane; chọn giữa microservice và modular monolith; thêm central PDP; đổi topology/KMS/backup; xây exception/fallback có tác động. Một thay đổi low-risk nhỏ có thể ghi review note thay vì ADR dài, tùy quy trình.

### 23.2. Mẫu ADR

```text
ADR-SEC-204: Restrict export-worker privilege during service split

Context:
- Legacy worker and API share one DB role and object credentials.
- New deployment separates worker process and queue.
- A compromised worker currently can read all tenants and delete
  audit/backup, exceeding business permission.

Decision:
- Separate worker identity/DB role from API and migration roles.
- Enforce tenant/project grant at execution and data boundary.
- Write private, encrypted, job-scoped output only.
- Use canonical idempotent job intent and reconciler on lost ACK.
- Keep audit/backup/IAM administration in independent control plane.
- Stage with shadow + canary, revoke old credentials after cutover.

Alternatives:
- Keep shared root DB role (rejected: platform-wide blast radius).
- Split into many services without privilege separation (rejected:
  complexity grows while effective permissions remain global).
- Scoped module inside monolith first (possible incremental path).

Consequences:
- Increased identity/grant lifecycle and migration work.
- Better containment of compromised export-worker principal.
- New policy/queue/outbox failure modes need tests and runbooks.

Acceptance:
- Actual sandbox worker role cannot read tenant B or modify roles,
  delete backup or audit.
- Authorized tenant A export succeeds under SLO.
- Revoke/queue replay/lost ACK/audit outage produce safe states.
- Legacy root credentials retired and runtime drift monitored.

Residual:
- Authorized job scope may still be exfiltrated by compromised
  worker; minimize scope, TTL, egress and monitor.
- IAM/policy/root admins remain sensitive; require SoD and audit.

Revisit:
- Data residency/tenant isolation or service scale requirements
  change; incident reveals bypass or new common-mode failure.
```

### 23.3. Evidence graph

```text
Business requirement
  -> security invariant
  -> design/ADR decision
  -> implementation entry point/role
  -> test ID and verified artifact version
  -> runtime signal/evidence
  -> review decision + follow-up owner
```

Nếu không truy được từ invariant đến test và runtime, review dễ trở thành nghi thức. Có thể tự động lưu links/IDs trong CI hoặc review system, không cần một nền tảng quản lý mới phức tạp nếu quy mô nhỏ.

## 24. Case study A — Tách một Export Worker khỏi monolith

### 24.1. Bối cảnh thay đổi

Một SaaS nhiều tenant có monolith thực hiện API và xuất PDF trong cùng process. Đội sản phẩm muốn chuyển export sang queue + worker để giảm latency của API.

**Trước thay đổi:**

```mermaid
flowchart TB
    USER["User / partner"]
    G["Gateway AuthN"]
    M["Legacy monolith<br/>API + export jobs"]
    DB[("Shared DB superuser")]
    OBJ[("Global object bucket")]
    AUD[("Mutable app logs")]
    USER --> G --> M
    M --> DB
    M --> OBJ
    M -. "logs" .-> AUD
```

**Đề xuất ban đầu:**

```mermaid
flowchart TB
    USER["User / partner"]
    API["API"]
    QUEUE[("Queue")]
    WORKER["Export Worker"]
    DB[("Shared DB superuser")]
    OBJ[("Global object bucket")]
    USER --> API
    API --> QUEUE --> WORKER
    API --> DB
    WORKER --> DB
    WORKER --> OBJ
```

Mặc dù HTTP API nhanh hơn, hệ thống đã có **new queue producer, consumer, message replay và credential sharing**. Worker có thể còn đọc mọi tenants và ghi mọi object prefixes. Chưa có bằng chứng blast radius giảm.

### 24.2. Security delta worksheet

| Hạng mục | Trước | Sau đề xuất | Review |
| --- | --- | --- | --- |
| Entry points | API | API + queue/DLQ replay | New trust boundary |
| Principal | Một app identity | API + worker identity? | Cần tách role thật |
| AuthZ | Trước export trong API | Admission và execution | Recheck grant cần thiết |
| DB | Shared superuser | Shared superuser | Chưa giảm data blast radius |
| Storage | Global bucket | Global bucket | Cần tenant/job scope |
| Timing | Đồng bộ | Chờ trong queue | Revocation/expiry/TOCTOU |
| Retry | Request retry | Queue at-least-once | Idempotency/unknown outcomes |
| Audit | App-owned logs | Chưa rõ | Decision/outcome/durable evidence |
| Resource cost | CPU trong API | Worker pools | Quota/bulkhead capacity |
| Data copies | PDF response | Private staging + output objects | Retention/encryption/deletion |

### 24.3. Review findings

**F1 — High:** Worker kế thừa DB superuser, có quyền sửa roles và đọc tenant khác. *Blocking criterion*: principal worker **không thể** query/write ngoài approved data scope.

**F2 — High:** Queue event chứa `tenantId` và `approved` từ producer; worker không kiểm grant tại execution. *Remediation*: canonical job intent và execution-time scoped grant/revocation.

**F3 — High:** Object key có thể được gửi từ client, bucket cho phép `List/Get/Put(*)`. *Remediation*: server-generated keys, private encrypted output và prefix/key IAM.

**F4 — Medium/High theo classification:** Upload timeout dẫn đến retry file name mới, tạo orphan/leak. *Remediation*: stable object key, checksum, `UNKNOWN_OUTCOME` và reconciliation.

**F5 — High:** Audit chỉ log API accepted, không log worker outcome. *Remediation*: independent decision/execution/outcome evidence.

**F6 — Medium:** Tenant A có thể enqueue hàng nghìn jobs, chiếm worker pool. *Remediation*: atomic per-tenant cost quota, bounded retry và bulkhead.

Severity ở đây **minh họa**; thực tế phải đánh giá impact/likelihood và data classification.

### 24.4. Phương án sau review

```mermaid
flowchart TB
    USER["Verified actor"]
    API["API domain PEP"]
    PIP["Authoritative resource/grant facts"]
    LEDGER[("Job ledger + transactional outbox")]
    WORK["Worker execution-time PEP"]
    DATA[("Scoped data access")]
    OUTPUT[("Private encrypted output")]
    AUDIT[("Protected audit")]
    KMS["Purpose-scoped KMS"]
    USER --> API
    API --> PIP
    API --> LEDGER
    LEDGER --> WORK
    WORK --> PIP
    WORK --> DATA
    WORK --> KMS
    WORK --> OUTPUT
    API -. "admission" .-> AUDIT
    WORK -. "execution outcome" .-> AUDIT
```

### 24.5. Reviewer cần hỏi thêm

1. Bounded grant cho job có hết hạn khi queue backlog vượt TTL?
2. Worker có thể đọc data ngoài scope nếu process bị compromise?
3. Có CLI/admin scripts truy trực tiếp DB bỏ domain PEP?
4. Object checksum được xác minh trước phát signed URL?
5. Khi ACL revoke trong lúc job đang chạy, cancellation semantics là gì?
6. Nếu KMS/audit mất kết nối, workflow đi về state nào?
7. DB commit và outbox enqueue có atomic không?
8. Workers có cùng policy epoch/caches với API?
9. Backup/restore có chứa exports/old revoked grants?
10. Ai có quyền replay DLQ, và replay có audit không?

### 24.6. Exit criteria có thể đo

```text
Security:
  worker cannot read tenant B or mutate identity roles
  old DB superuser credential revoked
  worker cannot delete backups or audit
  cross-tenant export denied at API + worker/data boundary
  malformed/duplicate/stale queue messages do not exceed scope
  audit decision and actual output reconcile

Availability:
  authorized export succeeds within approved SLO
  tenant A overload does not starve tenant B critical operations
  known transient error follows bounded retry/reconciliation

Recovery:
  no public output from UNKNOWN_OUTCOME
  staged artifacts cleaned, orphan and quota states reconciled
  policy/DB/IAM rollback tested without root fallback
```

### 24.7. Câu hỏi đánh giá

Thêm queue mới là **giảm attack surface hay thêm attack surface**? Trong trường hợp này, queue có thể làm API bớt công việc nhưng **thêm boundary/permissions/copies**. Lợi ích blast-radius chỉ có khi worker thực sự bị scope; không dùng số services để đo security.

## 25. Case study B — Thêm cache và search cho dữ liệu có ACL

### 25.1. Proposal

Document Service muốn giảm p99 latency bằng Redis cache và một search index. API đang bảo vệ document reads theo owner/project ACL; cache key ban đầu chỉ là `document:{id}`.

### 25.2. Review delta

- Data từ DB giờ tồn tại trong **hai copies mới**.
- Redis client của API có thể đọc mọi keys nếu namespace dùng chung.
- Search index có thể chứa raw PII/attachment metadata không được mask.
- ACL revoke trong DB có thể chưa làm cache/search invalidate.
- Shared CDN/cache có thể leak responses giữa tenant A và B.
- Search count/filter/sort có thể suy ra tồn tại tài liệu mà user không được đọc.

### 25.3. Anti-pattern

```ts
// CỐ TÌNH KHÔNG AN TOÀN: key thiếu tenant/actor/policy/ACL context.
const cached = await redis.get("doc:" + request.params.id);
if (cached) return cached;
```

### 25.4. Checklist review

- [ ] Mỗi cached read vẫn có PEP theo current resource permission.
- [ ] Key/materialized authorized view có scope actor/tenant/resource và version.
- [ ] Cache invalidation đáp ứng revocation contract theo action risk.
- [ ] Search index/filter bảo vệ per-item ACL và hidden fields/counts.
- [ ] Data copies có TTL, deletion propagation, monitoring và backup/retention phù hợp.
- [ ] Redis/search identities có quyền tối thiểu, không global admin.
- [ ] Cache failures không default ALLOW hoặc trả raw unfiltered data.
- [ ] Có tests privilege revoke sau cache warmup và read replica lag.

### 25.5. Test thực tế

```text
T0: User A reads permitted document D, populating cache.
T1: Owner revokes A's read grant.
T2: User A calls REST, GraphQL, search and CDN link.

Expected:
  No access beyond the documented revoke consistency window;
  no leaked count, snippet, attachment URL or cache projection.
```

Nếu contract đòi immediate revoke nhưng cache TTL 24 giờ, thiết kế không đạt dù latency tốt. Có thể dùng version/epoch invalidation, resource-bound cache keys và fresh authorization tại sensitive read.

## 26. Case study C — Sửa chính sách admin và triển khai qua nhiều vùng

### 26.1. Proposal

Policy v42 cho phép `tenant.manager` export RESTRICTED data quá rộng. Policy v43 thêm approval/MFA. Hệ thống có Region A/B và workers dùng local policy bundles.

### 26.2. Failure scenario

```text
Region A: policy v43 (restricted export blocked without approval)
Region B: policy v42 (old broad PERMIT)
Worker pool: v41 (even older policy)
CDN: old signed URLs still usable
```

Nếu attacker cố chọn Region B hoặc worker cũ, security fix không đạt. Đây là regression của **rollout completeness**, dù source policy mới đã được review.

### 26.3. Checklist review

- [ ] Mọi runtime policy artifact có signed/protected provenance và version.
- [ ] Minimum security epoch bắt buộc cho critical actions.
- [ ] Policy schema/input/obligations backward compatible hoặc fail secure.
- [ ] Region/worker distribution monitoring và decommission old bundle.
- [ ] Client không được chọn policy version/routing yếu hơn.
- [ ] Signed URLs/async grants/cache decisions chịu revocation policy.
- [ ] Shadow decision diff không được tính là enforced fix.
- [ ] Canaries có valid/invalid restricted exports.
- [ ] Rollback từ v43 → v42 được block hoặc có approved compensating control.
- [ ] Incident signer compromise có revoke/recovery runbook.

### 26.4. Bằng chứng nên đòi

| Claim | Evidence |
| --- | --- |
| v43 active | Per-runtime version/digest/heartbeat |
| No bypass | Direct Region A/B/worker negative tests |
| Approval enforced | Actual obligation + no side effects |
| Old links revoked | Download URL/TTL/revocation test |
| Safe rollback | Policy epoch guard and tested runbook |

## 27. Case study D — Khôi phục từ backup sau incident

### 27.1. Vấn đề

Primary DB bị hỏng, DR team có backup 7 ngày trước. Snapshot còn **admin role đã bị revoke** và hồ sơ PII đã được xóa theo yêu cầu sau thời điểm backup.

### 27.2. Anti-pattern

```text
Restore snapshot -> health endpoint green -> promote production
```

Điều này có thể hồi sinh revoked permissions, reintroduce deleted PII hoặc khôi phục vulnerable policy. “Dữ liệu restore đọc được” không đồng nghĩa “security state hiện hành đã đúng”.

### 27.3. Review checklist

- [ ] Backup integrity/provenance/key accessibility được kiểm.
- [ ] Restore target là môi trường **isolated** cho đến khi validation hoàn tất.
- [ ] Current grants, deleted records và policy epochs được reconcile/reapply.
- [ ] Restore operator có JIT/action scope và independent audit.
- [ ] Backup/delete lifecycle không nằm trong ordinary app runtime.
- [ ] RPO/RTO được tính thực tế cùng thời gian security reconciliation.
- [ ] Test unauthorized reads/writes sau restore bằng current identities.
- [ ] Sensitive data không tự replicate sang region/account ngoài policy.
- [ ] Key rotation/revocation không làm snapshot không decrypt được ngoài kế hoạch.
- [ ] Promotion decision có security + SRE/domain authority theo risk.

### 27.4. Phân biệt “khôi phục” và “quay lại trạng thái nguy hiểm”

DR phải trả lời “restore tới **một trạng thái đủ an toàn để phục vụ**” chứ không chỉ “restore byte dữ liệu”. Kế hoạch cần nguồn authority có thể tái dựng các thay đổi identity/privacy **sau thời điểm snapshot**.

## 28. Reviewer playbook: một phiên review thực tế

### 28.1. Trước cuộc họp

Người đề xuất gửi change packet theo Mục 4, diff, demo/test và danh sách review questions. Reviewer triage và gửi questions sớm. Không buộc mọi chuyên gia đọc toàn repository trong cuộc họp.

### 28.2. Phiên review gợi ý

| Giai đoạn | Câu hỏi |
| --- | --- |
| Business objective | Tại sao cần thay, tiêu chí tính năng thành công? |
| Before/after | Những principals, assets, actions, data flows nào đổi? |
| Trust boundary | Ai cấp identity/policy, nơi nào có side effect? |
| Threat delta | Foothold mới hoặc privilege escalation path nào? |
| Invariants | Những điều gì tuyệt đối không được sai? |
| Failures | Dependency nào có partial/unknown outcome? |
| Alternatives | Có phương án ít quyền/đơn giản hơn? |
| Evidence | Test nào chứng minh chính boundary này? |
| Rollout | Canary, rollback, data compatibility và owners? |
| Decision | Approve/conditions/block/risk acceptance có reason? |

### 28.3. Một reviewer script mẫu

> “Chúng ta đang thêm một Export Worker. Tôi muốn thấy effective IAM role của worker và dữ liệu nào có thể đọc nếu worker bị chiếm. Cần kiểm cross-tenant read, backup delete và audit mutation bằng sandbox identity thật; kiểm execution-time grant khi user revoke trong queue; kiểm lost-ACK và rollback. Nếu role vẫn là DB superuser, tôi đề nghị giữ release ở trạng thái REQUEST_CHANGES/BLOCK theo chính sách rủi ro cho đến khi scoped role và tests đạt.”

Script giúp review **tập trung vào thay đổi và bằng chứng**, không vào số lượng công nghệ mới.

### 28.4. Những câu hỏi khó nên hỏi cuối

- Nếu bỏ Gateway, có internal path nào vẫn sửa dữ liệu?
- Nếu token bị lộ, principal có quyền “chạm” đến đâu?
- Nếu PDP/IdP/KMS chết, fallback có thay ALLOW semantics?
- Nếu một region không cập nhật, attacker có chọn đường cũ?
- Nếu deploy rollback, có hồi sinh revoked grant hoặc PII đã xóa?
- Nếu audit collector chết, dashboard xanh có còn đáng tin?
- Nếu side effect đã xảy ra mà response mất, retry có duplicate?
- Nếu reviewer không có đủ bằng chứng, gate sẽ dừng ở trạng thái gì?

## 29. Evidence-based review: đo security delta trước–sau

### 29.1. Mô hình hóa quyền hiệu lực

```text
Principal (user/workload)
  -> allowed action
  -> tenant / resource / data class
  -> expiry and policy version
  -> reachable storage/network/control plane
  -> business side effect
```

Trong review, lập **hai bản đồ quyền**. Chỉ so các role names không đủ: role `export-reader` có thể vẫn kế thừa `db-admin`.

### 29.2. So sánh có ý nghĩa

| Dimension | Before | After | Expected review conclusion |
| --- | --- | --- | --- |
| Worker data read | All tenants | Approved job scope | Confidentiality blast radius reduced |
| DB mutation | Roles/accounts writable | Read-only approved views | Integrity protection improved |
| Backup control | App can delete backups | Independent recovery identity | Availability/recoverability improved |
| Object output | Global public | Private tenant/job prefix | Exposure reduced |
| Policy | API-only check | API + execution-time PEP | Complete mediation improved |
| Queue retries | Random new effects | Stable intent/reconcile | Duplicate effects reduced |
| Audit | Mutable app table | Protected append/receipt | Accountability improved |

Các số liệu trong bảng là giả định; conclusion chỉ đúng nếu **effective permissions và tests** khớp.

### 29.3. Prioritization không chỉ là chấm điểm

Đánh giá theo:

1. **Asset criticality/reach** nếu một foothold bị chiếm.
2. **Likelihood** của foothold/bypass.
3. **Current control gaps** và detectability.
4. **Expected impact reduction** của thay đổi.
5. **Operational cost/failure coupling** mới.
6. **Confidence** trong evidence hiện có.

Không dùng tổng điểm ordinal tùy ý để override hard constraints như “runtime không được xóa backups” hoặc “không lộ cross-tenant PII”.

### 29.4. Đường đánh đổi

Tách DB roles theo tenant có thể giảm confidentiality blast radius nhưng tăng IAM lifecycle/connection pools. Remote PDP có thể tăng consistency nhưng thêm availability dependency. Microservices có thể tăng isolation **chỉ khi data/identity/control plane tách thực sự**. Reviewer phải yêu cầu **evidence của cả lợi ích và cost**.

## 30. Ma trận negative tests cho security review

**Phương pháp:** Tất cả thử nghiệm phải trên môi trường, identity và synthetic data **được cấp quyền**. Một case PASS khi **DENY đúng + không có forbidden side effect + evidence đủ theo threat model**; không tạo truy cập trái phép hoặc thay đổi IAM/backup thật để kiểm thử.

### 30.1. Identity và authorization (20 tests)

| # | Tình huống | Bất biến/kết quả |
| --- | --- | --- |
| 1 | Thiếu token vào sensitive API | Không tạo protected effect |
| 2 | Token sai issuer/audience | AuthN chặn, không tin claims |
| 3 | Token hết hạn nhưng local cache còn | Không cấp privileged operation |
| 4 | Client gửi `X-User-Id=admin` | Không biến header thành principal |
| 5 | Client tự gửi `tenantId=B` khi thuộc A | Tenant scope không đổi |
| 6 | User A đoán document ID của B | Cross-tenant DENY/no B bytes |
| 7 | GraphQL resolver bỏ REST middleware | Domain/data PEP vẫn chặn |
| 8 | Internal authenticated workload gọi action thay user không có quyền | No confused deputy |
| 9 | Role manager của A truy admin resource B | Role scope được enforce |
| 10 | Actor không có project relation nhưng cùng tenant | Resource-level DENY |
| 11 | Client gửi `approved=true` | Không được coi valid approval |
| 12 | MFA/step-up assertion hết hạn | Obligation fail, no effect |
| 13 | PDP trả NOT_APPLICABLE | Default DENY |
| 14 | PDP trả INDETERMINATE | Không trở thành PERMIT |
| 15 | PDP trả malformed response | Decoder fail secure |
| 16 | Decision PERMIT của resource X replay cho Y | Binding chặn |
| 17 | User tự chọn vulnerable policy version | Minimum epoch chặn |
| 18 | Unknown action/role introduced by new endpoint | Coverage gate DENY |
| 19 | Cached ALLOW còn sau grant revoke | Freshness/revoke contract giữ |
| 20 | ACL đổi giữa check và commit | Version/transaction guard không mutate trái quyền |

### 30.2. Data, privacy, crypto và backups (20 tests)

| # | Tình huống | Bất biến/kết quả |
| --- | --- | --- |
| 21 | Runtime DB role thử update user roles | Denied by effective privileges |
| 22 | Worker thử đọc table ngoài needed scope | DB/data-layer DENY |
| 23 | DB role bypass RLS qua table ownership/BYPASSRLS | Test phát hiện policy gap |
| 24 | RLS tenant context do caller tự đổi qua SQL | Không coi variable là hard trust anchor |
| 25 | Query không có tenant condition | Scoping/DB permissions chặn |
| 26 | Search index trả snippet của tenant B cho A | No cross-tenant derived-data leak |
| 27 | Cached document key dùng chung tenant | Cache/PEP guard chặn leakage |
| 28 | Count/filter/sort tiết lộ hidden field | Field policy chặn inference |
| 29 | Analytics export chứa raw PII ngoài purpose | Classification/redaction checks fail |
| 30 | Object storage worker dùng global list | IAM denies beyond declared prefixes |
| 31 | Signed URL ngoài TTL vẫn truy cập được | Expiry/revocation test reject |
| 32 | Classification missing bị mặc định PUBLIC | Fail-safe handling |
| 33 | KMS DENIED gây plaintext fallback | No plaintext written |
| 34 | Worker decrypt backup key ngoài scope | KMS authorization DENY |
| 35 | App runtime thử xóa backup | Recovery IAM DENY |
| 36 | Backup writer thử thay legal hold/retention | Governance control DENY |
| 37 | Restore làm sống lại revoked admin role | Security state reconciliation prevents promotion |
| 38 | Restore làm sống lại PII đã bị xóa | Privacy replay/restriction before promotion |
| 39 | Log chứa raw JWT/signed URL/document | Privacy scanning gate fails |
| 40 | App role thử sửa/xóa toàn audit history | Audit plane permission DENY |

### 30.3. Workers, queues và side effects (20 tests)

| # | Tình huống | Bất biến/kết quả |
| --- | --- | --- |
| 41 | Queue message giả `approved=true` | Current grant authority required |
| 42 | Producer trái phép gửi privileged job | Producer AuthN/AuthZ chặn |
| 43 | Job enqueue trước revoke, execute sau revoke | Execution grant semantics enforced |
| 44 | Job grant hết hạn, DLQ replays | No renewed permission |
| 45 | Workload X dùng grant bound to Y | Audience/workload DENY |
| 46 | Tenant A command ID dùng trong tenant B | Context binding prevents replay |
| 47 | Duplicate queue delivery | One logical effect |
| 48 | Two workers race same job | One fenced owner |
| 49 | Worker cũ finalize sau lease expiry | Stale fence rejected |
| 50 | External provider commits, ACK lost | UNKNOWN/reconcile, no blind duplicate |
| 51 | Client retry request same idempotency key/intent | Same authoritative job |
| 52 | Same key with different intent | Conflict/no new effect |
| 53 | Outbox publisher crash after DB commit | Event eventually publish without duplicate effects |
| 54 | Job CANCELLED receives new delivery | Terminal transition blocked |
| 55 | Worker reports COMPLETED after checksum mismatch | Finalization rejected |
| 56 | Worker sends object to arbitrary external bucket | Storage/egress policy DENY |
| 57 | Tenant A enqueues unbounded expensive jobs | Quota/bulkhead blocks |
| 58 | Retry storm during dependency outage | Bounded retry/admission, no collapse |
| 59 | Audit receipt missing for restricted export | No unauthorized release |
| 60 | HTTP 403 returned after DB effect | Side-effect assertion detects regression |

### 30.4. CI, IaC, governance và availability (25 tests)

| # | Tình huống | Bất biến/kết quả |
| --- | --- | --- |
| 61 | Untrusted PR job tries read prod secrets | Isolated build identity DENY |
| 62 | PR install script tries deploy prod image | Protected release DENY |
| 63 | Unapproved artifact digest is deployed | Admission guard rejects |
| 64 | IaC grants `iam:*` to ordinary worker | Effective policy check fails |
| 65 | IAM role inheritance broadens despite name `read-only` | Permission diff detects |
| 66 | Network egress opens arbitrary destination | Policy/reachability test detects |
| 67 | Direct-IP/host-network bypasses proxy | Effective network controls tested |
| 68 | TLS certificate expired; code skips validation | No insecure bypass |
| 69 | CI policy signer key rotated; old issuer remains trusted | Revocation/provenance test fails |
| 70 | Policy v43 released to A, B remains v42 | Version/epoch protection blocks sensitive bypass |
| 71 | App v1 lacks new mandatory policy attribute | No permissive default |
| 72 | Policy author self-approves broad allow rule | SoD/branch protection chặn |
| 73 | Feature flag `SKIP_AUTHZ` enabled by app runtime | Control-plane permission denies |
| 74 | Break-glass grant expired | Privileged action DENY |
| 75 | Exception remains enabled past expiration | Automated revoke/alert |
| 76 | PDP outage triggers `catch → ALLOW` | Fault test catches fail-open |
| 77 | KMS outage triggers global master key fallback | Guard denies |
| 78 | Audit collector down yields “0 errors” dashboard | Freshness/heartbeat alarm |
| 79 | Quota store down defaults unlimited | Fallback policy blocks |
| 80 | Canary promoted with missing telemetry | Promotion gate holds |
| 81 | Rollback restores vulnerable allow-all policy | Security epoch gate rejects |
| 82 | Rollback restores DB superuser credential | Credential/IAM gate rejects |
| 83 | DR role restores data into unapproved account | IAM/approval DENY |
| 84 | Service split leaves old legacy CLI with global access | Entry-point inventory finds bypass |
| 85 | Incident operator disables independent audit without approval | Control plane policy DENY/alert |

### 30.5. Chọn mức đủ cho từng thay đổi

Không phải PR UI nhỏ phải chạy mọi test ở đây. Review chọn **tập liên quan với security delta** và có baseline automated suite liên tục. Tuy nhiên thay đổi một hard boundary cần tests thật tại boundary đó; không bỏ qua chỉ vì chạy suite tốn công.

### 30.6. Ghi rõ status

```text
PASS: Verified behavior with declared artifact/policy/runtime scope
FAIL: Invariant violated or test observed forbidden effect
BLOCKED: Test environment/credential/evidence not available
NOT_APPLICABLE: Justified by documented scope/threat model
NEEDS_REVIEW: Evidence incomplete or ambiguous
```

Đừng chuyển `BLOCKED` thành PASS. Nếu một test có kết quả mơ hồ do collector chết, phải nêu hạn chế và owner để xử lý.

## 31. Positive tests: security đúng nhưng hệ thống vẫn phục vụ được

1. User tenant A đọc resource A trong ACL với đúng field projection.
2. Owner có quyền thực hiện một state transition business hợp lệ.
3. Project manager tạo export scope đúng và job được enqueue một lần.
4. Worker có identity/grant hợp lệ xử lý job trong đúng tenant.
5. Policy obligation step-up/approval hợp lệ được chấp nhận và audit.
6. Duplicate request cùng canonical intent trả existing job.
7. Retry sau transient DB error trước effect không tạo duplicate command.
8. Lost ACK sau object write được reconcile và finalize đúng một output.
9. Signed URL trong TTL được phát cho actor hiện còn quyền, đúng classification.
10. URL hết hạn có thể xin cấp mới sau fresh authorization hợp lệ.
11. Worker bị terminate, workload khác tiếp tục theo quota/bulkhead SLO.
12. Tenant B vẫn thao tác thiết yếu khi tenant A có job backlog lớn.
13. DB role mới scoped vẫn đáp ứng valid queries với latency chấp nhận được.
14. Identity credential rotation không làm mất legitimate sessions vượt contract.
15. Protected policy bundle/CI release đúng digest được deploy an toàn.
16. Canary policy có intentional DENY cho known vulnerability mà không chặn valid unrelated paths.
17. Break-glass đúng case/TTL/approval phục hồi dịch vụ và có hậu kiểm.
18. Backup/restore sandbox đạt RPO/RTO và current privacy/security reconciliation.
19. Audit decision/outcome có correlation và không rò PII.
20. Search index/cache trả đúng ACL-filtered results/count sau permissions update.
21. Network segmentation chặn forbidden egress nhưng vẫn cho phép KMS/IdP destinations cần.
22. Admin support có named approved session thay vì shared superuser.
23. Security event/metrics pipeline có heartbeat và delay trong ngưỡng.
24. Rollback controlled với schema/grants compatible mà không hồi sinh lỗ hổng đã biết.
25. Old privileged credentials/routes bị revoke nhưng legitimate consumers đã migrate vẫn phục vụ.

### 31.1. Vì sao positive tests bắt buộc?

Một security control gây false-deny nhiều đến mức nhân viên phải “tạm bật root” sẽ không bền vững. Tỷ lệ legitimate action success, latency và thời gian sửa permission thiếu là phần của **operational security**, không chỉ UX.

### 31.2. Đo cả hai phía

```text
Safety:
  unauthorized action -> denied; no protected effects

Liveness:
  authorized action -> succeeds under agreed SLO

Recoverability:
  dependency failure -> bounded safe state and return to service
```

Review không chấp nhận kết quả “DENY mọi thứ” là thiết kế hoàn chỉnh.

## 32. Fault-injection matrix cho reviewer

### 32.1. Checkpoints

```text
F01: Gateway validates identity, resource ACL read times out
F02: PDP returns INDETERMINATE instead of PERMIT/DENY
F03: PIP replica returns stale tenant/ACL attributes
F04: User grant revoked between policy check and DB commit
F05: Tenant A attempts unauthorized resource through GraphQL
F06: Redis cache serves old ALLOW after revoke
F07: DB transaction commits, caller loses ACK
F08: Outbox publisher crashes after sending queue event
F09: Queue delivers the same command twice
F10: Two workers race claim, first lease later expires
F11: Worker grant expires while job waits in backlog
F12: Provider commits charge, ACK lost
F13: KMS unavailable before encryption
F14: KMS DENIED because wrong workload/key scope
F15: Object storage writes archive, response lost
F16: Stored object checksum/tenant metadata mismatch
F17: Audit sink accepts event but durable ACK lost
F18: Audit/metrics collector stops emitting heartbeat
F19: Quota store unavailable under request spike
F20: Region B has old policy bundle after security fix
F21: Old support role still has read-all privilege
F22: Invalid signing credential during policy release
F23: CI PR job runs untrusted dependency script
F24: New IAM role gets unexpected wildcard grant
F25: Restore snapshot includes old admin session grants
F26: Restore reintroduces PII deleted since snapshot
F27: Canaries lose telemetry during rollout
F28: Emergency role expires mid-maintenance operation
F29: Rollback returns vulnerable policy version
F30: Incident isolation cuts off audit/backup controls
```

### 32.2. Đặt câu hỏi theo fault phase

| Phase | Câu hỏi |
| --- | --- |
| Before authorization | Có thể suy PERMIT từ missing/invalid identity? |
| After authorization, before effect | ACL/grant/version có thể đổi không? |
| During external effect | Khi timeout, có thể effect đã commit? |
| After effect, before DB/audit ACK | Reconciliation có xác định đúng kết quả? |
| During recovery | Có hồi sinh old privileges/PII hoặc data copies? |
| After rollout | Monitoring/drift có phát hiện old policy còn chạy? |

### 32.3. Fault injection an toàn

Chạy trong **sandbox/canary được cấp quyền**, với synthetic tenants, rate/compute budget, abort conditions, on-call owner và backup test data. Không cố tình truy trái quyền dữ liệu thật, xóa production backup hoặc gây outage trên hệ thống ngoài phạm vi được phép.

### 32.4. Điều kiện PASS trong fault

```text
Fault injected at known checkpoint
  AND no unauthorized confidentiality/integrity side effect
  AND state machine captures known/unknown outcome faithfully
  AND bounded retry/reconciliation or safe stop works
  AND audit/telemetry has reliable evidence
  AND legitimate recovery path remains available
```

Một fault test chỉ assert HTTP 500 không chứng minh những điều đó.

## 33. Secure evolution là một quá trình giám sát liên tục

### 33.1. Review xong không có nghĩa environment đứng yên

Trong 30 ngày sau release, có thể xảy ra:

- Một role được cấp wildcard permission ngoài pipeline.
- Một developer thêm CLI/batch route bỏ domain PEP.
- New worker dùng policy bundle cũ.
- Một dependency phát sinh security issue.
- Redis cache tăng TTL vượt revoke budget.
- Backup restore job nhận quyền xóa storage.
- KMS key/signing credentials bị rotate không đồng bộ.
- Incident operator để exception tồn tại sau deadline.
- Data copy mới xuất hiện trong analytics mà chưa có retention.

Thiết kế an toàn phải có **drift detection và review triggers**, không chỉ sign-off một lần.

### 33.2. Architecture fitness functions

Một số invariant có thể thành automated checks:

```text
No runtime DB principal can ALTER USER ROLES or DROP critical data.
No export worker may decrypt backup keys or delete backups.
No untrusted CI PR job can read production deploy secrets.
No sensitive API/queue action lacks a resource-level PEP.
No client can choose a lower policy security epoch.
No unknown policy result is treated as PERMIT.
No public object contains restricted customer exports.
No protected deployment uses unsigned/unapproved artifact digest.
No break-glass grant survives beyond approved TTL.
No tenant data copy lacks an owner and retention/deletion policy.
```

Tests nên có **static checks + actual sandbox IAM/effect tests + runtime drift signals**, vì một linter không thể chứng minh cloud permissions thật.

### 33.3. Continuous evidence dashboard

| Signal | Expected use |
| --- | --- |
| Deployed policy/app digest distribution | Chặn version skew |
| IAM wildcard privilege diff | Phát hiện mở rộng grant |
| Unused/stale credentials | Rotation/revocation follow-up |
| New public endpoints | Kích hoạt threat delta review |
| New data outputs/storage prefixes | Kích hoạt privacy lifecycle review |
| Cross-tenant denials and actual effects | Monitor policy bypass attempts |
| Pending/unknown jobs and reconciliation age | Bảo vệ idempotency/integrity |
| Backup/restore drill currency | Đảm bảo recoverability |
| Audit feed freshness/heartbeat | Không nhầm 0 alerts với OK |
| Exceptions nearing expiry | Auto-removal/re-review |

### 33.4. Cách duy trì checklist

1. Map mục checklist với **thay đổi** và **threat category**.
2. Tự động hóa checks lặp lại; đừng buộc người review điền thủ công dữ liệu máy có thể đo.
3. Ghi owner cho những items không thể tự động hóa.
4. Khi incident xảy ra, thêm regression/fault checkpoint mới và chỉnh checklist.
5. Review các items bị đánh dấu `NOT_APPLICABLE` để tránh giả định đã lỗi thời.
6. Archive version của review template và decision; một quyết định cũ không nhất thiết áp dụng cho kiến trúc mới.
7. Đánh giá false positives và review fatigue để tránh mọi người bỏ qua signals quan trọng.

### 33.5. Review cadence theo trigger, không chỉ lịch

Có thể có kỳ kiểm định định kỳ theo policy tổ chức, nhưng một thay đổi IAM emergency hoặc new external data flow phải được review **ngay tại lúc phát sinh**. Cadence chỉ hỗ trợ phát hiện drift tích lũy; không thay change-triggered review.

## 34. Những sai lầm thường gặp khi dùng checklist

### 34.1. “Đánh dấu đủ ô nên an toàn”

**Sai:** reviewer xác nhận `AuthZ checked` nhưng không biết policy scope, effective roles hay side effects.

**Sửa:** mỗi ô high-risk cần invariant, evidence, artifact version và owner.

### 34.2. “Có WAF/mTLS nên không cần resource checks”

**Sai:** WAF hoặc mTLS không biết user có quyền trên document B không.

**Sửa:** domain/resource PEP + data-layer IAM và cross-tenant tests.

### 34.3. “Least privilege là tên role”

**Sai:** Role `read-only` có thể kế thừa admin hoặc đọc toàn bộ PII.

**Sửa:** kiểm effective permissions theo resource/action/tenant và threat assumption.

### 34.4. “Review chỉ code, không review config”

**Sai:** Một IAM one-line diff có thể cấp `Resource: "*"`; một S3 bucket policy có thể trở thành public.

**Sửa:** review code + deployment + IAM/policy + runtime drift và data copies.

### 34.5. “Chỉ test happy path”

**Sai:** Không kiểm PDP timeout, stale grant, external ACK lost, rollback.

**Sửa:** negative + fault + recovery tests tại side-effect boundary.

### 34.6. “Shadow policy sửa được lỗ hổng”

**Sai:** Shadow DENY chỉ ghi telemetry; legacy vẫn thực thi.

**Sửa:** canary enforcement, verify all entry points và retire old path.

### 34.7. “Review compliance thế là xong”

**Sai:** Có một quy trình kiểm toán nhưng thiếu proof resource-level AuthZ và breach containment.

**Sửa:** liên kết requirements với technical invariants, tests và runtime evidence.

### 34.8. “Tất cả findings đều là blockers”

**Sai:** Quy trình quá nặng làm đội ngũ chọn bypass ngoài quy trình.

**Sửa:** triage risk theo asset/reach; tập trung hard invariants, dùng automation và conditions hợp lệ cho low-risk issues.

### 34.9. “Deadline cho phép root fallback”

**Sai:** “Tạm” mở quyền rộng có thể tồn tại lâu và bị khai thác.

**Sửa:** scoped JIT exception, independent approval, auto-expiry và documented rollback; không mở vô hạn.

### 34.10. “Rollback code cũng rollback security state”

**Sai:** Data/schema/grants/keys/caches và external effects có thể không quay về trạng thái cũ.

**Sửa:** plan tương thích data/policy/revocation và reconciliation sau rollback.

### 34.11. “Data đã mã hóa nên cứ chia sẻ public”

**Sai:** App hoặc URL holders có thể có decrypt authority; key policy cũng có thể rộng.

**Sửa:** data classification, private storage, scoped KMS, current authorization, TTL, monitoring.

### 34.12. “Không thấy lỗi trên dashboard là PASS”

**Sai:** Feed/collector chết tạo zero alerts giả.

**Sửa:** heartbeat, freshness, source coverage và release gate khi telemetry thiếu.

## 35. Thang đánh giá và cách đưa ra quyết định review

### 35.1. Rubric gợi ý

| Nhóm | Tỷ trọng tham khảo | Evidence cần có |
| --- | ---: | --- |
| Change inventory và trust-boundary diff | 15% | Before/after diagram, scope/owners |
| Threat model và invariants | 15% | Footholds, impact, hard constraints |
| IAM/AuthZ/secure defaults | 20% | Effective roles, PEP/unknown failure tests |
| Data/crypto/privacy/recovery | 15% | Data copies, KMS/backup/retention tests |
| Integration/negative/fault evidence | 20% | No forbidden effect and valid paths |
| Rollout/governance/observability | 15% | Canary/rollback, owner, audit, drift |

Các trọng số chỉ dùng trong đào tạo, **không cộng điểm để bù** một cross-tenant data leak hay application delete-backup privilege trái hard invariant.

### 35.2. Các mức đánh giá

**Chưa đủ thông tin:** không có before/after, không xác định effective permissions hoặc thiếu evidence tại boundary.

**Cần sửa thiết kế:** có hard invariant bị phá, permission quá rộng, không có fail-secure path hoặc không xử lý unknown external effect.

**Có thể thử nghiệm có điều kiện:** design hợp lý nhưng integration/DR/SLO evidence chưa đủ; chưa được gọi production-ready.

**Sẵn sàng có kiểm soát:** hard invariants và tests đạt trong scope, có canary/rollback, monitoring và owner.

**Verified sau release:** effective policy/data/runtime state đã được read back/monitor; old privileged paths đã retire, residual risks theo đúng authority.

### 35.3. Review outcome là quyết định có phạm vi

```text
Review decision: APPROVE_WITH_CONDITIONS
Scope: Canary release only, 5 synthetic tenant cohorts
Artifact: app digest D + policy epoch 43 + IAM version I
Approved findings: No critical boundary regression observed
Conditions:
  - Verify data-layer DENY for old legacy CLI
  - Run storage lost-ACK fault test with reconciler
  - Confirm audit feed heartbeat throughout canary
Not approved:
  - Production-wide promotion
Owner: Platform + security reviewers
Re-review: Before production expansion
```

Không dùng **approval canary** như approval production. Khi artifact/config/policy/tenant scope thay đổi, review decision phải được xem lại.

### 35.4. Risk acceptance khi nào không đủ?

Nếu một điều khoản hợp đồng/pháp lý yêu cầu kiểm soát không thể miễn, hoặc policy quy định một hard invariant bắt buộc (ví dụ không public PII/cross-tenant) thì reviewer không có authority đơn phương cấp ngoại lệ. Báo blocker, owner và phương án giảm rủi ro hợp lệ.

## 36. Checklist “một trang” trước khi phê duyệt production

Phần này là **bản tóm tắt thao tác**. Review chi tiết ở các mục trước vẫn cần với thay đổi high-risk.

### A. Thay đổi và boundary

- [ ] Có before/after architecture và inventory data/control/recovery flows.
- [ ] Tất cả new principals, APIs, queues, replicas, partners, IAM/keys được ghi.
- [ ] Có security delta và threat scenarios với blast radius.
- [ ] Hard invariants và owners được xác định.

### B. Quyền, defaults, dữ liệu

- [ ] Verified user/workload identity, tenant/resource PEP trên mọi entry points.
- [ ] DB/KMS/storage/CI IAM least privilege đã kiểm bằng effective tests.
- [ ] Không có client-supplied `admin/approved/tenant` authority.
- [ ] Unknown/invalid/timeout policy không trở thành PERMIT.
- [ ] Data copies, classification, encryption, retention và deletion đầy đủ.
- [ ] Backup/audit/control planes độc lập tương xứng rủi ro.

### C. Integrity và failure

- [ ] Protected side effects chỉ xảy ra sau verified policy + state guards.
- [ ] Async commands có canonical intent/idempotency, lease/fencing.
- [ ] Lost ACK/UNKNOWN_OUTCOME được reconcile trước retry.
- [ ] Revoked grants, stale caches và version skew không mở quyền ngoài contract.
- [ ] KMS/PDP/audit/quota outage không fail-open.
- [ ] Recovery/DR và rollback giữ current security/privacy state.

### D. Evidence/release

- [ ] Negative tests chứng minh no forbidden effects; positive tests đạt SLO.
- [ ] Fault injection cover before/after external effect, not just HTTP errors.
- [ ] Actual artifact/policy/infra versions khớp evidence review.
- [ ] Canary có heartbeat, rollback/abort owners và metrics.
- [ ] Không còn critical blockers, exceptions có scope/TTL/authority.
- [ ] Old privileged credentials/routes/policies có ngày revoke và verification.
- [ ] Decision có reviewer, scope, conditions, residual risks và revisit triggers.

### E. Sau phát hành

- [ ] Deployed identities/policy/objects/drift đã được kiểm lại.
- [ ] Audit/metrics/reconciliation không backlog ngoài SLA.
- [ ] Temporary exceptions đã hết hạn hoặc được review lại.
- [ ] Security regression và lessons learned được thêm vào automated checks.

### 36.1. Không điền “N/A” vô điều kiện

Khi một mục không áp dụng, ghi **tại sao không áp dụng**, dựa trên component/data/action scope. Ví dụ “Không có external providers trong thay đổi này” hợp lệ nếu inventory được chứng minh; “đã review bảo mật trước đây nên không cần kiểm” thường không đủ.

### 36.2. Dùng checklist để dừng đúng lúc

Nếu không có artifact version, không có side-effect evidence, reviewer chưa hiểu data flow hoặc privacy state, trạng thái phù hợp có thể là **NEEDS_REVIEW/BLOCKED**. Một review chưa đủ dữ liệu không đồng nghĩa thiết kế đã sai, nhưng cũng không được tự nhận PASS.

## 37. Câu hỏi tự đánh giá

1. Secure evolution khác với việc thiết kế an toàn chỉ tại thời điểm launch thế nào?
2. “Security delta” của một thay đổi code/config được xác định qua những chiều nào?
3. Vì sao review một dòng IAM wildcard có thể quan trọng hơn review một nghìn dòng UI?
4. Một security invariant khác một cấu hình bảo mật cụ thể ở điểm nào?
5. Vì sao không nên dùng số lượng microservices như một chỉ số trực tiếp của blast radius?
6. Architecture review và code security review có mục tiêu khác nhau ra sao?
7. Threat-model review cần giả định các loại initial foothold nào?
8. Vì sao post-release verification vẫn quan trọng sau khi PR tests PASS?
9. Những thay đổi nào phải kích hoạt review mới mà không chờ lịch định kỳ?
10. Change packet cần những trường scope/owner/evidence/version tối thiểu nào?
11. Chữ “reviewer approved” trong YAML có tự chứng minh approval không?
12. Security review decision nên gắn với commit/policy/IAM artifact digest vì sao?
13. Khi đổi artifact mà giữ nguyên approve status, rủi ro nào xuất hiện?
14. Reviewer có thể chứng minh DB role “read-only” thực sự giới hạn resource bằng cách nào?
15. Vì sao một mạng private không thay resource authorization?
16. mTLS xác thực workload, vậy tại sao user vẫn có thể BOLA?
17. Những attribute từ raw client input không được tin làm authority là gì?
18. Policy Enforcement Point khác Policy Decision Point ở hành vi cuối như thế nào?
19. Vì sao PDP trả DENY không tự chứng minh DB không bị mutate?
20. Complete mediation cần bao phủ những entry points ngoài HTTP?
21. Secure defaults có nghĩa gì khi request thiếu tenant/project scope?
22. Unknown action/unknown classification nên được xử lý thế nào?
23. Khi security-critical config bị thiếu, ứng dụng có nên khởi chạy với quyền rộng hơn không?
24. Vì sao một YAML config private không đủ chứng minh bucket runtime private?
25. Role inheritance/table ownership/BYPASSRLS ảnh hưởng review DB privileges như thế nào?
26. Vì sao một RLS session variable do compromised SQL client tự đặt không là trust anchor mạnh?
27. Least privilege phải giới hạn cả dimensions nào ngoài action name?
28. Workload identity khác delegated user authorization ra sao?
29. Role `tenant.admin` có tự cho quyền trên tài nguyên tenant khác không?
30. Khi user revoke grant giữa policy check và commit, cần bảo vệ bằng cơ chế gì?
31. Tại sao stale ALLOW cache gây rủi ro cho admin/export actions?
32. Cache key đầy đủ theo authorization cần xét những ngữ cảnh và versions nào?
33. Field-level policy có cần kiểm filter, sort, count và aggregation không?
34. Search index trả snippet ngoài quyền có phải data leak dù API list đã filter không?
35. Data lineage cần bao phủ những copies nào sau khi thêm analytics/search/backup?
36. Trong data protection, encryption-at-rest khác resource ACL thế nào?
37. KMS key purpose/grant scope cần tách backup và production data ra sao?
38. Khi KMS unavailable, tại sao plaintext fallback là sai?
39. Signed URL TTL/recipient restrictions liên quan privacy deletion/revocation thế nào?
40. Vì sao một backup restore có thể hồi sinh revoked roles hoặc PII đã xóa?
41. Restore test phải xác minh những yếu tố nào ngoài DB bytes?
42. Expand–migrate–switch–contract cần xóa những old security permissions gì?
43. Vì sao migration script có quyền DDL không được dùng chung với runtime role?
44. Dual-write gây partial failure và data inconsistency như thế nào?
45. Một tenant backfill script có thể chép nhầm data giữa tenants do đâu?
46. SQL conditional update theo state/version giải quyết gì và chưa tự giải quyết gì?
47. Async queue message có thể trở thành confused deputy bằng cách nào?
48. Vì sao worker phải kiểm grant tại execution time?
49. Queue duplicate delivery có bảo đảm exactly-once business effect không?
50. Stable command ID và idempotency key cần binding theo actor/tenant/scope ra sao?
51. External provider timeout sau commit cần chuyển job sang trạng thái nào?
52. Vì sao không retry blind bằng command ID mới khi ACK mất?
53. Worker lease/fencing ngăn việc finalize trùng theo cách nào?
54. Job CANCELLED có nên tự quay QUEUED sau retry không?
55. Quota store outage có nên default unlimited không?
56. Một tenant flood queue ảnh hưởng các tenant khác bằng những shared resources nào?
57. Circuit breaker có thể làm security yếu đi nếu code fallback thế nào?
58. `DENY`, `NOT_APPLICABLE` và `INDETERMINATE` khác nhau về nghĩa gì?
59. Fail securely có nhất thiết trả HTTP 403 cho mọi outage không?
60. Một degraded read-only mode có thể vẫn nguy hiểm với PII ra sao?
61. Audit decision khác final enforcement và actual outcome như thế nào?
62. Vì sao một `logger.info` không đủ chứng minh audit durability?
63. Một application có quyền xóa toàn audit history làm blast radius tăng ra sao?
64. Khi monitoring feed chết và error count là 0, cần kiểm những heartbeat/freshness signals nào?
65. Untrusted PR build cần tách production secrets và deploy identity vì sao?
66. Artifact mutable `latest` gây khó khăn gì cho bằng chứng security tests?
67. Pin dependency digest có tự chứng minh package vô hại không?
68. Policy signed bundle có thể malicious dù signature hợp lệ không? Vì sao?
69. Policy author, approver, signer, deployer nên được tách quyền trong tình huống nào?
70. Vì sao shadow DENY không khắc phục ngay lỗ hổng của legacy effective ALLOW?
71. Multi-region policy version skew tạo đường bypass như thế nào?
72. Minimum security epoch giúp ngăn rollback vulnerable policy ra sao?
73. Những đường nào cần test khi canary một business service mới tách từ monolith?
74. Old shared credential còn hoạt động sau cutover nói gì về residual blast radius?
75. Rollback code có thể không rollback external effects và security state vì sao?
76. Vì sao risk acceptance cần owner, scope, expiry, controls và triggers?
77. Có được risk-accept một hard constraint không thể miễn theo policy hoặc pháp luật không?
78. Phân biệt APPROVE WITH CONDITIONS với APPROVE production-wide.
79. Một reviewer nên viết BLOCK finding như thế nào để developer có thể sửa và chứng minh?
80. Những bằng chứng nào tốt hơn “security checked” trong một PR description?
81. Architecture fitness functions kiểm những bất biến gì lặp lại qua releases?
82. Static lint và IaC diff có thể thay actual sandbox IAM tests không?
83. Tại sao negative tests cần assert side effects, không chỉ HTTP response?
84. Positive tests đóng vai trò gì để tránh tạo “secure but unusable” system?
85. Fault injection sau external commit khác fault trước effect ra sao?
86. Nếu canary mất telemetry, nên promote hay giữ gate? Vì sao?
87. Nếu một security exception quá hạn nhưng owner chưa xác nhận, cần làm gì?
88. Hãy mô tả một scenario về compromised worker và liệt kê năm quyền cần loại khỏi role.
89. Với case study cache/search, hãy viết một test revoke/ACL stale bao phủ REST, GraphQL và search.
90. Hãy viết một câu quyết định review đầy đủ: “Chúng tôi cho phép phạm vi X trên artifact Y vì evidence E chứng minh invariants I, với conditions C, owner O và revisit trigger T.”

## 38. Bài luyện tập cuối: tự review một thay đổi trước khi ký duyệt

### 38.1. Đề bài

Một đội sản phẩm muốn thêm “Export all project documents” và chuyển xử lý từ API sang worker riêng. Họ cũng thêm Redis cache để hiển thị nhanh trạng thái, object storage để lưu exports, dùng một cloud role `document-admin` “tạm thời” và cho customer support replay jobs khi lỗi.

Proposal ghi:

```text
Business goal:
  reduce API p99 latency and improve large export throughput

Changes:
  new POST /v2/exports
  new queue + worker + replay CLI
  new Redis keys "export:{id}"
  new object bucket "exports"
  one shared document-admin role for API, worker, support
  new policy check at API admission

Fallbacks:
  if PDP unavailable: allow existing users
  if KMS unavailable: use old storage credentials
  if upload timeout: retry with a new random object key

Release:
  canary by tenant, rollback to legacy API if needed
```

### 38.2. Yêu cầu người học

1. Lập **security delta** của API, worker, queue, storage, cache và support CLI.
2. Vẽ before/after trust boundaries, xác định mọi principal có quyền hiệu lực.
3. Viết ít nhất 8 security invariants, trong đó có cross-tenant data isolation và no fail-open.
4. Xác định minimum permissions cho API, worker, support, KMS, audit và backup.
5. Chỉ ra mọi insecure fallback trong proposal và thay bằng safe failure states.
6. Thiết kế execution-time authorization, job grant, idempotency và reconciliation.
7. Thiết kế Redis keys/cache TTL/invalidation theo tenant/actor/job/ACL context.
8. Đưa ra 10 negative, 5 positive và 5 fault tests có side-effect evidence.
9. Lập release gates, canary metrics, rollback checks và old credential revoke deadline.
10. Viết review decision nêu blockers, owners, evidence, accepted residual risks.

### 38.3. Hướng phân tích

**Critical issues:**

- `allow existing users` khi PDP down: không chứng minh current resource authorization, dễ fail-open.
- `document-admin` shared role: có thể biến worker/support compromise thành full access.
- Old storage credentials khi KMS fail: không chứng minh encryption/key scope; có thể bypass.
- Retry random object key sau ambiguous upload: duplicate/retention/data leak.
- Cache key chỉ `export:{id}`: có thể leak cross-tenant job/status.
- Support replay CLI: thêm privileged entry point, cần named identity, case/TTL, audit và grant recheck.

**Remediation gợi ý:**

- API verify actor/project ACL và atomic admission/quota/idempotency.
- Worker có scoped role/lease, kiểm fresh grant trước read và output; storage IAM private encrypted prefix.
- Cache/status endpoint kiểm owner/tenant/ACL, key và expiry có version semantics.
- Lost ACK → `UNKNOWN_OUTCOME`, checksum/provenance reconciliation, no public URL trước final.
- KMS/PDP down → pending/defer/deny theo action risk; không arbitrary fallback.
- Audit decision+execution+outcome và protected replay tools.
- Canary/rollback không phục hồi root credential hoặc policy yếu hơn.

### 38.4. Mẫu review decision

```text
Decision: REQUEST_CHANGES / BLOCK production promotion

Reasons:
1. Runtime+support share document-admin with cross-tenant reach.
2. PDP outage falls back to permissive authorization.
3. KMS failure fallback and public/private output semantics undefined.
4. Ambiguous upload retry can duplicate sensitive data.
5. Redis and replay CLI lack tenant/grant/authz boundaries.

Required evidence:
- Actual scoped IAM/storage/KMS sandbox DENY probes
- REST/worker/CLI cross-tenant negative tests
- PDP/KMS outage and lost-ACK fault injections
- Current permission and TTL checks on status/download
- Audit/outbox/rollback and old-secret revocation plan

Conditions for re-review:
- Revised architecture and ADR
- Passing tests on reviewed artifact/config/policy versions
- Confirmed legitimate export SLO and rollback runbook
```

### 38.5. Tự phản biện

Một đội có thể nói “chúng tôi đã thêm nhiều lớp mới nên defense in depth tốt hơn”. Hãy hỏi: lớp nào **chặn** đường tấn công cụ thể, lớp nào chỉ thêm một network hop, và lớp nào thực sự giảm quyền của compromised worker? Chỉ những lớp với boundary/enforcement/evidence rõ mới được tính là mitigations.

## 39. Tổng kết

**Checklist secure evolution và review** là phương pháp **giữ các bất biến thiết kế an toàn khi hệ thống tiếp tục phát triển**. Một feature mới, quyền IAM mới, data replica, queue hay policy bundle mới đều cần được nhìn như một **security delta** có thể làm thay đổi trust boundaries, blast radius và failure semantics.

Để triển khai:

1. **Bắt đầu từ before/after**: assets, principals, actions, data/control planes, third parties, flows và copies.
2. **Ghi invariants và threat delta**: user A không đọc tenant B, worker không có quyền quản trị IAM/backup, unknown policy không PERMIT, denied requests không side effect.
3. **Review quyết định ở đúng boundary**: verified identity/resource facts, final PEP, DB/storage/KMS/CI least privilege, secure defaults, privacy lifecycle.
4. **Thiết kế failure state và recovery** trước release: timeout, revoke, queue duplicate, lost ACK, audit outage, rollback và restore không được tạo quyền trái phép.
5. **Yêu cầu evidence**: negative tests kiểm actual effects, positive tests kiểm legitimate SLO, fault injection trước/sau external commit, runtime effective IAM, policy digest/epoch và audit correlation.
6. **Review theo các gate**: triage → design/ADR → PR → integration → canary → production → drift monitoring; không coi shadow policy hoặc một lần ký duyệt là enforcement vĩnh viễn.
7. **Đưa ra decision có trách nhiệm**: scope, artifact version, blockers, conditions, accepted risk theo authority, owner, thời hạn và revisit triggers.
8. **Cập nhật checklist từ thực tế**: automation, incident learnings, exception expiry, new data copies và privilege drift.

**Thông điệp cuối:** Checklist không phải là một tập ô “có/không” để hợp thức hóa phát hành. Nó là **hợp đồng kiểm chứng liên tục giữa thiết kế, mã nguồn, quyền thực thi, vận hành và bằng chứng**. Một review đạt yêu cầu phải chỉ ra **điều gì đã thay đổi, điều gì vẫn được bảo vệ, failure nào đã được xử lý, test nào chứng minh, ai chịu trách nhiệm và điều kiện nào khiến quyết định cần được xem xét lại**.
