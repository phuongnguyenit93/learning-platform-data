# Checklist security by design: Kiểm tra thiết kế an toàn trước khi xây dựng và phát hành

## 1. Mục tiêu: dùng checklist để ra quyết định, không chỉ để đánh dấu ô

Một hệ thống có thể có TLS, đăng nhập và mã hóa cơ sở dữ liệu nhưng vẫn bị lộ dữ liệu nếu worker đọc chéo tenant, API thiếu object authorization, đường khôi phục mở lại quyền đã thu hồi hoặc lỗi Policy Service khiến ứng dụng tự động cấp phép. **Security by design** yêu cầu đưa bất biến bảo mật, ranh giới tin cậy, phương án giảm bề mặt tấn công và bằng chứng kiểm chứng vào quyết định kiến trúc **trước khi triển khai**, thay vì bổ sung công cụ sau khi phát hiện sự cố.

Bài **“Checklist security by design”** thuộc chương **Checklist secure design** của module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Đây là tài liệu thực hành tổng hợp, vận dụng những nguyên tắc xuyên suốt module:

- **Least privilege — đặc quyền tối thiểu:** mỗi principal chỉ được thực hiện hành động cần thiết trên đúng tài nguyên và thời hạn.
- **Secure by default — mặc định an toàn:** không có grant, trạng thái unknown hoặc route mới thì không tự được phép.
- **Defense in depth — phòng vệ chiều sâu:** nhiều kiểm soát khác lớp giảm hậu quả khi một lớp lỗi hoặc bị bypass.
- **Fail secure — thất bại theo hướng bảo vệ:** lỗi xác thực, policy, KMS, audit hoặc dependency không thành PERMIT/PAID/COMPLETED giả.
- **Trust boundaries — ranh giới tin cậy:** identity, dữ liệu, lệnh gọi và kết quả phải được kiểm tra khi qua biên.
- **Attack-surface reduction — giảm bề mặt tấn công:** bỏ quyền, route, API, secret, feature flag và đường data access không cần thiết.

**Mục tiêu của checklist** không phải đạt “100% ô xanh”. Nó giúp kiến trúc sư, kỹ sư, Security, SRE và người chịu trách nhiệm sản phẩm biết **cái gì đã được chứng minh, cái gì còn thiếu, rủi ro nào phải chặn và ai phải xử lý**.

### Kết quả học tập

Sau bài, người học có thể:

1. Sử dụng checklist theo các giai đoạn design, implementation, verification, release và vận hành.
2. Chọn control phù hợp tài sản, mục tiêu và threat model thay vì áp cùng một mẫu cho mọi hệ thống.
3. Ghi evidence, risk severity, owner, hạn xử lý và trạng thái N/A/UNKNOWN minh bạch.
4. Xác định những **hard gates** không thể bù bằng phần trăm tổng hoặc exception tùy tiện.
5. Review API, microservices, storage, secrets, backup và background jobs theo cả đường đồng bộ/bất đồng bộ.
6. Áp dụng một case study đa tenant để ra quyết định phát hành dựa trên bằng chứng.

## 2. Checklist áp dụng cho những thay đổi nào?

Checklist hữu ích nhất tại **những điểm thay đổi niềm tin hoặc khả năng truy cập**:

| Thay đổi | Lý do phải review |
| --- | --- |
| API/GraphQL/gRPC mới | Thêm entrypoint, action, trường dữ liệu và quyền |
| Sử dụng external identity provider | Tin issuer, token, key, session, revocation |
| Thêm background worker hoặc queue | Tạo đường thực thi bypass request context |
| Chuyển dữ liệu sang cache/search/warehouse | Nhân bản dữ liệu và policy enforcement |
| Export, download, file upload | Tạo file/capability với vòng đời độc lập |
| Kết nối vendor/payment/notification | Thêm trust boundary và kết quả bất định |
| Thêm secret hoặc encryption key | Vòng đời cấp quyền, rotation, logging và recovery |
| Tạo vai trò quản trị/JIT/break-glass | Tăng blast radius và nhu cầu audit |
| Thay IAM, RLS, network policy | Thay đổi **effective permissions** |
| Đổi backup/DR/retention/deletion | Có thể hồi sinh dữ liệu hoặc quyền đã thu hồi |
| Tạo fallback/timeout/circuit breaker | Dễ suy giảm thành fail-open hoặc success giả |
| Deploy sang region/tenant class mới | Trust anchor, luật, data residency và policy khác |

**Không cần mọi dự án trả lời mọi câu giống nhau.** Một trang marketing public không có bài toán authorization invoice, nhưng vẫn cần input, dependency, supply chain, availability và cơ chế public classification. Một hệ thống thanh toán, healthcare hoặc multi-tenant cần chiều sâu kiểm chứng lớn hơn.

## 3. Quy tắc sử dụng checklist và định nghĩa trạng thái

Mỗi dòng checklist nên được ghi như **một yêu cầu có phạm vi và kết quả**, không chỉ dấu tick.

| Trạng thái | Ý nghĩa | Có được tính đạt? |
| --- | --- | --- |
| **VERIFIED_PASS** | Có control và evidence hợp lệ trên phạm vi được nêu | Có, trong phạm vi đã xác minh |
| **VERIFIED_FAIL** | Có bằng chứng một security invariant không được giữ | Không |
| **NOT_VERIFIED** | Control được thiết kế/triển khai nhưng chưa thử đủ | Không |
| **UNKNOWN** | Thiếu inventory/owner/dữ liệu/đường thực thi | Không |
| **EVIDENCE_STALE** | Bằng chứng không còn đáng tin sau thay đổi hoặc quá hạn chính sách | Không |
| **NOT_APPLICABLE** | Không áp dụng, kèm lý do và reviewer phù hợp | Không nằm trong mẫu số theo policy |
| **APPROVED_EXCEPTION** | Ngoại lệ có owner, approval, hạn và biện pháp bù | Báo riêng, không âm thầm cộng vào pass |

### Record cho mỗi câu hỏi

~~~yaml
check_id: "AUTHZ-007"
requirement: "Mọi export worker phải kiểm quyền theo actor và tenant hiện hành"
scope:
  environment: "production"
  components: ["export-api", "export-worker", "download-api"]
risk: "critical"
owner: "Billing Platform"
status: "NOT_VERIFIED"
evidence_refs: []
finding_ref: "SEC-EXAMPLE-104"
next_action: "Run revoke-after-enqueue integration test"
due: "before-production-release"
reviewed_at: null
~~~

Đây là ví dụ metadata, **không phải kết quả thật**. Một trạng thái VERIFIED_PASS viết trong YAML không chứng minh kiểm soát đã hoạt động: phải có nguồn bằng chứng, phiên bản code/policy, môi trường và thời điểm.

### Quy tắc đánh giá

1. Chốt mẫu số là những control requirements/entrypoints **thực sự in-scope** trước khi tính.
2. UNKNOWN/NOT_VERIFIED không được tự biến thành N/A để cải thiện điểm.
3. Phải phân biệt thiết kế được duyệt với thực thi đã qua test.
4. “Có tool/config” không đồng nghĩa “đã chứng minh hành vi đúng”.
5. Gắn mỗi failure với finding, risk owner và điều kiện đóng.
6. Ghi rõ điều kiện nào **block release**, không dùng average score che lỗi.

## 4. Cách vận hành checklist qua vòng đời phát triển

~~~mermaid
flowchart TD
    A["Requirements + data classification"] --> B["Assets, trust boundaries, threat model"]
    B --> C["Security invariants + alternatives"]
    C --> D["Design decision + risk review"]
    D --> E["Implementation with secure defaults"]
    E --> F["Negative, fault and integration tests"]
    F --> G{"Critical gates pass?"}
    G -->|"Không / Unknown"| H["Block, remediate, retest"]
    H --> F
    G -->|"Có"| I["Canary and controlled release"]
    I --> J["Runtime monitoring, audit and recovery exercises"]
    J --> K{"New threat, drift or architecture change?"}
    K -->|"Có"| B
~~~

| Thời điểm | Người chịu trách nhiệm chính | Kết quả mong đợi |
| --- | --- | --- |
| Trước design | Product/Tech Lead/Data Owner | Phạm vi, dữ liệu, compliance assumptions |
| Design review | Architect/Security/Platform | Threats, invariants, options, SDDR/ADR |
| Trước merge | Implementer/Reviewer | Policy, tests, review code và IaC diff |
| Trước release | QA/Security/SRE/Release Owner | Runtime evidence, blocking findings và quyết định release |
| Sau deploy | SRE/Security/Service Owner | Canary, telemetry, anomaly detection, audit |
| Định kỳ / khi đổi phạm vi | Risk Owner và các chủ sở hữu | Review expired evidence, exceptions, DR, IAM drift |

**Không giao cho riêng Security “điền checklist cuối sprint”.** Security by design là trách nhiệm cùng tham gia của người làm sản phẩm và kỹ thuật; người phê duyệt rủi ro phải có đúng thẩm quyền.

## 5. Checklist 1 — Chốt business objective, scope và data classification

- [ ] **SCOP-01:** Có mô tả mục tiêu chức năng, hành động người dùng và kết quả nghiệp vụ rõ ràng.
- [ ] **SCOP-02:** Liệt kê môi trường/region/tenant classes và version sẽ được triển khai.
- [ ] **SCOP-03:** Xác định data assets, owner, data classes (public/internal/confidential/restricted theo policy tổ chức).
- [ ] **SCOP-04:** Xác định tính bí mật, toàn vẹn, sẵn sàng, khả năng phục hồi và audit cần bảo vệ.
- [ ] **SCOP-05:** Phân biệt dữ liệu thực của khách hàng, dữ liệu thử nghiệm, bí mật hệ thống và metadata nhạy cảm.
- [ ] **SCOP-06:** Xác định yêu cầu data residency, retention, deletion, regulatory/contractual khi áp dụng.
- [ ] **SCOP-07:** Có danh sách trong phạm vi và ngoài phạm vi cùng người chịu trách nhiệm.
- [ ] **SCOP-08:** Ghi explicit assumptions; assumption quan trọng có cách kiểm chứng và trigger review lại.
- [ ] **SCOP-09:** Chỉ rõ những tác vụ được ưu tiên availability và những tác vụ không được giảm kiểm soát bảo mật.
- [ ] **SCOP-10:** Có classification cho public endpoints/data; không suy private/unknown thành public khi lỗi.

### Evidence gợi ý

Data catalog/lineage, product requirements, privacy review, service ownership record, contract về nơi xử lý dữ liệu và decision record. **Không tự tuyên bố luật cụ thể áp dụng** nếu chưa xác nhận khu vực pháp lý, dữ liệu và nghĩa vụ của tổ chức.

### Ví dụ failure

Ứng dụng mã hóa primary database nhưng batch export ghi PII ra bucket không được phân loại. **SCOP-03/06 fail** vì asset scope chưa bao gồm bản sao dữ liệu quan trọng.

## 6. Checklist 2 — Asset inventory và attack-surface reduction

- [ ] **ASSET-01:** Inventory các API routes, admin routes, CLI, jobs, queues, webhooks, service identities và external connections.
- [ ] **ASSET-02:** Đối chiếu khai báo IaC/OpenAPI với runtime routes/instances/grants khi phù hợp.
- [ ] **ASSET-03:** Phát hiện shadow/legacy endpoints và tài nguyên runtime-only; không loại khỏi mẫu số vì thiếu owner.
- [ ] **ASSET-04:** Bỏ methods/features/plugins/tài khoản/ports/permissions không cần thiết.
- [ ] **ASSET-05:** Các debug, diagnostic, internal admin và test hooks có classification và exposure policy.
- [ ] **ASSET-06:** Dùng deny-all/closed-network defaults rồi mở đúng đường cần thiết, có kiểm chứng deployment.
- [ ] **ASSET-07:** External-facing interfaces không lộ schema, stack trace, version, metadata nhạy cảm không cần.
- [ ] **ASSET-08:** Tài sản đã ngừng dùng có decommission plan cho secrets, network rules, storage và backup.
- [ ] **ASSET-09:** Có dependency graph gồm những điểm lỗi/canary/DR path ngoài đường API chính.
- [ ] **ASSET-10:** Inventory có owner và trạng thái unknown/unowned có thời hạn xử lý.

### Evidence gợi ý

Service catalog đối soát với runtime discovery, IaC drift report, API contract diff, network flow/route registrations, IAM principals và data lineage. Một danh sách chỉ gồm các máy **đã cài agent** có nguy cơ bỏ sót đúng những asset cần phát hiện.

## 7. Checklist 3 — Threat modeling và ranh giới tin cậy

- [ ] **THR-01:** Data-flow diagram có client, ingress, API, DB, cache, queue, worker, storage, IdP, KMS và vendor nếu có.
- [ ] **THR-02:** Đánh dấu ranh giới tin cậy; nguồn input trước/sau boundary được phân loại.
- [ ] **THR-03:** Liệt kê actor hợp lệ, attacker nội bộ, principal bị compromise và attacker có quyền hạn chế.
- [ ] **THR-04:** Tạo threat scenarios cụ thể theo tài sản, điểm vào, attack path và hậu quả.
- [ ] **THR-05:** Xét spoofing identity, tampering, information disclosure, abuse/DoS, privilege escalation, repudiation và business logic.
- [ ] **THR-06:** Xét cross-tenant, cross-region, admin tooling, async replay và backup/DR; không chỉ happy-path REST.
- [ ] **THR-07:** Mỗi threat đáng kể liên kết control objective hoặc chấp nhận rủi ro có thẩm quyền.
- [ ] **THR-08:** Xác định assumptions dễ thay đổi: trust anchors, token forwarding, policy freshness, queue provenance.
- [ ] **THR-09:** Xem xét hậu quả khi **một lớp phòng vệ bị bypass**, bao gồm blast radius.
- [ ] **THR-10:** Có trigger threat model review khi đổi data flow, IAM, vendor, tenant model hoặc incident.

### Mẫu scenario tốt

~~~text
Asset: invoice export containing PII
Attacker: authenticated viewer of tenant A
Entry: POST /tenant/A/exports + async job worker
Attack: submit invoice ID belonging to tenant B
Trust boundary: client/queue -> server-owned tenant/resource scope
Impact: cross-tenant disclosure
Invariant: export must not include B's invoice
Control: API + worker PEP; tenant-scoped DB role/query
Negative test: A requests B, no B data or artifact and audit denial
~~~

Chỉ nói “có thể có hacker” không đủ để xác định chỗ cưỡng chế hoặc viết test.

## 8. Checklist 4 — Security invariants và quyết định thiết kế

- [ ] **DES-01:** Mỗi mục tiêu bảo mật trọng yếu có invariant dạng “phải luôn đúng”.
- [ ] **DES-02:** Invariant xác định actor, action, resource, context và mức nguồn tin cậy.
- [ ] **DES-03:** Có điểm thực thi (PEP), nguồn quyết định (PDP) và owner rõ ràng.
- [ ] **DES-04:** Ghi ít nhất các phương án khả thi, gồm phương án hiện tại và trade-offs.
- [ ] **DES-05:** Có hard gates bất biến trước khi dùng scoring/cost/performance để so sánh.
- [ ] **DES-06:** Quyết định có rationale, scope, assumptions, consequences, rollback và recovery.
- [ ] **DES-07:** Rủi ro còn lại có owner, mitigation, due date, approval đúng thẩm quyền nếu cần.
- [ ] **DES-08:** Lưu decision ID/version, trạng thái PROPOSED/ACCEPTED/SUPERSEDED và review triggers.
- [ ] **DES-09:** Chức năng public/optional có explicit policy, không “public vì thiếu rule”.
- [ ] **DES-10:** Có phương pháp test từng invariant ở runtime, không chỉ code review.

**Evidence:** SDDR/ADR, decision review sign-off, threat-control-test matrix, review comments và approved risk register. Bản thiết kế được chấp thuận **không** thay bằng chứng triển khai thực tế.

## 9. Checklist 5 — Identity và authentication

- [ ] **IDN-01:** User, service, workload, automation và human admin được phân biệt principal.
- [ ] **IDN-02:** Access token/session được kiểm chữ ký/issuer/audience/expiry/nbf/algorithm theo cấu hình tin cậy.
- [ ] **IDN-03:** Không nhầm ID token, access token, API key và capability có mục đích khác nhau.
- [ ] **IDN-04:** Internal service calls không được mặc định tin chỉ vì nằm trong VPC/cluster.
- [ ] **IDN-05:** Gateway-forwarded identity headers được bảo vệ khỏi client spoofing và alternate routes.
- [ ] **IDN-06:** Session/refresh/logout/revocation có chính sách hiệu lực phù hợp độ nhạy.
- [ ] **IDN-07:** Hành động rủi ro cao yêu cầu step-up assurance/MFA khi threat model và policy đòi.
- [ ] **IDN-08:** Workload credentials có audience, scope và TTL; tránh static credentials dùng chung dài hạn.
- [ ] **IDN-09:** Disabled/suspended/revoked principal không nhận quyền từ cache/default role cũ.
- [ ] **IDN-10:** Credential không xuất hiện trong URL, log, trace, error, metric labels hoặc test artifacts.
- [ ] **IDN-11:** Thay đổi trust anchor, signing key, issuer và identity provider có migration/revocation plan.
- [ ] **IDN-12:** Khi IdP/verification service lỗi, không chuyển qua chấp nhận token chưa xác minh.

### Test tiêu biểu

Sai issuer, sai audience, sai signature, token hết hạn, identity header giả, member suspended và service token gọi nhầm audience. **Authentication thành công chưa cấp quyền cho bất cứ object nào**.

## 10. Checklist 6 — Authorization và tenant isolation

- [ ] **AUTHZ-01:** Quyền theo principal–action–resource–tenant–context, không chỉ có login.
- [ ] **AUTHZ-02:** Không có grant phù hợp thì DENY; role/tenant/policy unknown không phải Viewer hoặc public.
- [ ] **AUTHZ-03:** Có kiểm tra object-level authorization cho read, write, delete và export.
- [ ] **AUTHZ-04:** Có kiểm tra function-level/field-level authorization cho admin, workflow, sensitive fields.
- [ ] **AUTHZ-05:** Tenant ID và owner ID đến từ nguồn server/data có thẩm quyền, không tin body/query/header.
- [ ] **AUTHZ-06:** Resource thực sự thuộc tenant được xác minh tại điểm đọc/ghi.
- [ ] **AUTHZ-07:** List/search/filter/count/GraphQL nested resolver không lộ data ngoài scope.
- [ ] **AUTHZ-08:** Background worker và queue consumer không bypass user/business permissions.
- [ ] **AUTHZ-09:** Có xử lý revocation khi job đã enqueue nhưng chưa execute/download.
- [ ] **AUTHZ-10:** Cache decision gắn actor/action/resource/tenant/policy và freshness.
- [ ] **AUTHZ-11:** Không dùng test/admin/debug bypass vô hạn; break-glass theo JIT/approval/audit/TTL.
- [ ] **AUTHZ-12:** Authorization outcome DENY khác dependency UNAVAILABLE; không auto-PERMIT khi PDP lỗi.
- [ ] **AUTHZ-13:** Role/grant inheritance và explicit deny có semantics nhất quán mọi PEP.
- [ ] **AUTHZ-14:** TOCTOU giữa policy check và commit có transaction/version/recheck phù hợp.

### Hard gate

**Một negative test cho thấy actor tenant A đọc được dữ liệu tenant B hoặc Viewer gọi được action admin là blocker**, kể cả tổng coverage còn rất cao.

## 11. Checklist 7 — Least privilege và separation of duties

- [ ] **PRIV-01:** Mỗi app, worker, pipeline và operator có identity/scope riêng theo nhu cầu.
- [ ] **PRIV-02:** Runtime IAM/DB/storage grants được so với desired policy và kiểm thử quyền hiệu lực.
- [ ] **PRIV-03:** Không dùng superuser/owner/BYPASSRLS role cho đường ứng dụng bình thường.
- [ ] **PRIV-04:** Resource policies, trust relationships, role inheritance và impersonation được đánh giá cùng IAM.
- [ ] **PRIV-05:** Không cấp wildcard Read/Write/Delete/Decrypt/Sign nếu use case không cần.
- [ ] **PRIV-06:** Secret access được giới hạn action, version, workload, environment, tenant và thời hạn khi hỗ trợ.
- [ ] **PRIV-07:** CI build identity không tự đọc runtime secrets; deploy identity không tự là DB admin.
- [ ] **PRIV-08:** Quyền cấp role, thay policy, xóa audit và vận hành bình thường được tách thích hợp.
- [ ] **PRIV-09:** Maker-checker/approver segregation được kiểm tra trong workflow rủi ro cao.
- [ ] **PRIV-10:** Permission tạm được tự hết hạn, audit và hậu kiểm; không để quyền khẩn cấp tồn tại sau incident.
- [ ] **PRIV-11:** Có offboarding/decommission account, token và service principal không còn dùng.
- [ ] **PRIV-12:** Nếu một identity bị compromise, blast radius được giới hạn và có thể revoke.

### Không nhầm “ít role” với least privilege

Một role duy nhất đọc mọi tenant tuy ít số lượng role nhưng **có quyền quá rộng**. Cần đánh giá effective actions × resources × principals, kể cả các quyền gián tiếp qua trust relationship.

## 12. Checklist 8 — Secure defaults, cấu hình và quản trị thay đổi

- [ ] **DEF-01:** Route mới chưa map action/policy bị chặn hoặc fail CI.
- [ ] **DEF-02:** Bucket, DB table, message topic và service mới mặc định private/deny theo nhu cầu.
- [ ] **DEF-03:** Missing config không bật debug, trust-all TLS, allow-all CORS hoặc authentication bypass.
- [ ] **DEF-04:** Feature flags bảo mật có owner, scope, expiry, review và audit khi thay đổi.
- [ ] **DEF-05:** Default role cho user mới không có quyền quản trị hoặc export nhạy cảm.
- [ ] **DEF-06:** Tenant mới không tự kế thừa dữ liệu, cache, key hoặc grants của tenant khác.
- [ ] **DEF-07:** Cấu hình production không dựa vào secrets/magic values hardcoded trong source.
- [ ] **DEF-08:** Thay đổi IAM, firewall, KMS, audit retention và policy có approval theo độ rủi ro.
- [ ] **DEF-09:** Có runtime drift detection và reconciliation với IaC/policy-as-code.
- [ ] **DEF-10:** Không rollback về trạng thái fail-open khi config mới gây lỗi availability.

**Câu hỏi kiểm tra:** nếu file policy bị thiếu hoặc cấu hình bị reset, hệ thống từ chối hành động không đủ tin cậy hay vô tình mở toàn bộ quyền?

## 13. Checklist 9 — Defense in depth và tính độc lập của các lớp bảo vệ

- [ ] **DEPTH-01:** Xác định lớp kiểm soát đầu vào, use case, dữ liệu, identity, storage và vận hành.
- [ ] **DEPTH-02:** Không coi API gateway là điểm authorization duy nhất khi tồn tại worker/CLI/direct service access.
- [ ] **DEPTH-03:** Control bổ sung có tác dụng nếu lớp trước bị bypass, thay vì chỉ gọi lại cùng một hàm dễ lỗi.
- [ ] **DEPTH-04:** Database/network/storage IAM có giới hạn riêng cho workload bị compromise.
- [ ] **DEPTH-05:** Các security decisions sử dụng nguồn tin cậy và chính sách tương thích, tránh drift.
- [ ] **DEPTH-06:** Tính độc lập được đánh giá: hai control không cùng phụ thuộc một secret/root credential dễ bị đánh cắp.
- [ ] **DEPTH-07:** Có cách cô lập từng tenant/region/workload hoặc giảm blast radius của dependency.
- [ ] **DEPTH-08:** Defense layers không làm rò dữ liệu qua lỗi, cache, log hoặc debug path.
- [ ] **DEPTH-09:** Test bypass có chủ đích: tạm loại một lớp trong test để xác minh lớp còn lại hạn chế đúng.
- [ ] **DEPTH-10:** Có phương án xử lý khi nhiều lớp cùng lỗi hoặc shared dependency bị outage.

### Ví dụ kiểm chứng

Một REST endpoint có middleware chặn người dùng tenant A đọc file của B. Kỹ sư mới gọi trực tiếp repository từ export worker, bypass middleware. Nếu repository query theo tenant scope và DB role được giới hạn, lỗ hổng ở middleware/worker có khả năng gây hậu quả nhỏ hơn. Nhưng nếu cả hai lớp đọc cùng request.tenantId chưa xác minh, **đó không phải hai lớp độc lập đáng tin**.

## 14. Checklist 10 — Network segmentation, trust anchor và egress

- [ ] **NET-01:** Mỗi luồng ingress/egress được lý giải bằng service, port, protocol, purpose và owner.
- [ ] **NET-02:** Dịch vụ private không được expose qua public listener không cần thiết.
- [ ] **NET-03:** Peer identity/TLS certificate được kiểm tra đúng hostname, chain và trust anchor; không trust-all.
- [ ] **NET-04:** Service-to-service authentication/authorization có action/resource scope, không chỉ source IP.
- [ ] **NET-05:** Egress tới vendor/metadata service/internet được giới hạn theo nhu cầu.
- [ ] **NET-06:** Proxy, service mesh và load balancer có cấu hình chống header spoofing và route bypass.
- [ ] **NET-07:** Network policies/ACL/firewall được kiểm tra ở runtime, không chỉ trong IaC.
- [ ] **NET-08:** Đường quản trị, debug và metrics không public với token yếu hoặc anonymous access.
- [ ] **NET-09:** DNS/endpoint failover không tự chuyển sang URL HTTP hoặc certificate verification off.
- [ ] **NET-10:** Cross-region và DR routing áp dụng lại identity, egress, segmentation và data-residency rules.
- [ ] **NET-11:** Có chống SSRF khi ứng dụng fetch URL, webhook callback hoặc preview do user nhập.
- [ ] **NET-12:** Các đường thông tin giữa tenant/network zones có cơ chế cô lập hoặc authorization tại application layer.

### SSRF và internal trust

Với dịch vụ tự tải một URL được người dùng cung cấp, không chỉ kiểm tra regex string. Cần xem scheme, DNS resolution/rebinding, redirects, private/link-local ranges, URL parsing, credentials và **network egress policy**. Việc kết nối tới internal service không biến output thành dữ liệu có thể tin cho caller.

## 15. Checklist 11 — API contracts, input validation và output protection

- [ ] **API-01:** Mỗi API operation có identity, action, resource và public/private classification.
- [ ] **API-02:** Schema validate type, length, range, format, nesting depth và tổng payload size.
- [ ] **API-03:** Không mass assign input vào domain entity; chỉ nhận allowlisted fields cho từng action.
- [ ] **API-04:** Query parameters, sort/filter keys và field selection có allowlist, không tạo SQL/NoSQL injection.
- [ ] **API-05:** Output DTO hoặc projection chỉ chứa field actor được phép nhìn.
- [ ] **API-06:** List, batch, GraphQL nested resolvers và pagination được scope trước khi trả dữ liệu.
- [ ] **API-07:** Không trả secret/token/PII dư trong error response, headers, redirects hoặc metadata.
- [ ] **API-08:** CORS/CSRF/session cookie policy phù hợp mô hình trình duyệt, không dùng CORS thay authentication.
- [ ] **API-09:** Rate, size, complexity và concurrency limits phòng lạm dụng nhưng **không thay authorization**.
- [ ] **API-10:** Idempotency cho mutation có side effects, đặc biệt payment, reservation và exports.
- [ ] **API-11:** HTTP status/response phản ánh trạng thái thật; 202 khác hoàn thành, timeout khác rollback.
- [ ] **API-12:** Upload/download có MIME/content validation, storage boundary, private ACL, TTL và scan theo threat model.
- [ ] **API-13:** Có kiểm thử alternate methods/paths, version cũ, WebSocket, gRPC và hidden routes.
- [ ] **API-14:** API documentation/schema không tự công khai internal metadata hoặc unsupported privileged methods.

### Ví dụ về mass assignment

~~~json
{
  "title": "Hợp đồng dịch vụ",
  "status": "approved",
  "tenantId": "tenant-B",
  "ownerId": "user-other"
}
~~~

Nếu endpoint chỉ cho chỉnh title thì status, tenantId và ownerId **phải bị từ chối hoặc không được áp dụng theo contract rõ**. Không trông chờ việc giao diện không hiện các trường đó. Kiểm tra cả DB side effect và audit, không chỉ status code.

## 16. Checklist 12 — Business logic, workflow và trạng thái

- [ ] **LOGIC-01:** Có domain state machine cho những trạng thái có hậu quả tiền bạc/quyền/dữ liệu.
- [ ] **LOGIC-02:** State transition được xác thực ở server; caller không PATCH arbitrary status.
- [ ] **LOGIC-03:** Role/action và domain validity được kiểm riêng: có quyền không đồng nghĩa mọi chuyển trạng thái hợp lệ.
- [ ] **LOGIC-04:** Có version/optimistic concurrency/transaction để ngăn mất cập nhật và TOCTOU.
- [ ] **LOGIC-05:** Maker-checker, four-eyes hoặc approval thresholds được kiểm ở server nếu yêu cầu.
- [ ] **LOGIC-06:** Negative balances, vượt quota, duplicate action và race không làm vượt bất biến.
- [ ] **LOGIC-07:** Timeout sau side effect có outcome UNKNOWN, cách reconciliation và tránh duplicate.
- [ ] **LOGIC-08:** Batch/async workflows không dùng trạng thái job từ payload làm nguồn thẩm quyền.
- [ ] **LOGIC-09:** Data deletion và revocation được áp vào long-running tasks và delayed events.
- [ ] **LOGIC-10:** Tác vụ thất bại một phần có compensation đúng, không rollback giả một giao dịch external đã commit.
- [ ] **LOGIC-11:** Audit state outcome dùng mốc commit/acknowledgement thực, không tạo completed event sớm.
- [ ] **LOGIC-12:** Có giới hạn tốc độ, số lần, mục đích và phạm vi với actions có blast radius cao.

### Ví dụ payment

Khi provider capture tiền rồi network response bị mất, caller nhận timeout. **Không** đánh dấu PAID nếu chưa có evidence; cũng không coi FAILED để capture lần nữa bằng key mới. Dùng payment attempt ID, idempotency, trạng thái UNKNOWN và đối soát với provider có xác thực.

## 17. Checklist 13 — Database, persistence và tenant-aware queries

- [ ] **DB-01:** Database credentials và role không có quyền quản trị ngoài nhu cầu ứng dụng.
- [ ] **DB-02:** Query có parameter binding, không nối input thành SQL/NoSQL query tùy ý.
- [ ] **DB-03:** Dữ liệu người dùng được lọc theo **tenant + object ACL/action** ở điểm thích hợp.
- [ ] **DB-04:** Query list/aggregate/search và materialized view không lộ rows/metadata trái quyền.
- [ ] **DB-05:** RLS, nếu dùng, được kiểm với **effective application role** và không bypass bởi owner/superuser.
- [ ] **DB-06:** Connection pool/session context không giữ tenant/role từ request trước.
- [ ] **DB-07:** Constraints/FK và transaction enforce bất biến sở hữu, trạng thái và tính nhất quán.
- [ ] **DB-08:** Migration/backfill không tạm cấp broad role hoặc tắt RLS vô thời hạn.
- [ ] **DB-09:** Replica, change-data-capture, search và warehouse có mô hình truy cập riêng.
- [ ] **DB-10:** Backup snapshots được mã hóa, quản lý quyền và restore/test; không cho app role xóa tùy ý.
- [ ] **DB-11:** DB errors và debug traces không tiết lộ query parameters có PII/secret trái policy.
- [ ] **DB-12:** Có kiểm thử DB role chạy thật không thể SELECT/ALTER/DROP đối tượng ngoài scope.

### SQL minh họa

~~~sql
-- Tenant đã được xác minh từ principal và policy, không từ request tự khai.
SELECT invoice_id, issued_at, amount
FROM invoices
WHERE tenant_id = :authorized_tenant
  AND invoice_id = :requested_invoice
  AND deleted_at IS NULL;
~~~

Query có tenant predicate **không tự bảo đảm actor được phép đọc invoice cụ thể**. Cần thêm object ACL/role/field-level policy và kiểm tra đường khác như export worker, search hoặc warehouse.

## 18. Checklist 14 — Data protection, encryption và key management

- [ ] **DATA-01:** Dữ liệu được bảo vệ in transit và at rest theo classification/threat model.
- [ ] **DATA-02:** Encryption keys/DEK/KEK có owner, purpose, lifetime, rotation và storage boundary.
- [ ] **DATA-03:** Không tự phát minh thuật toán mật mã; dùng thư viện/giao thức phù hợp được review.
- [ ] **DATA-04:** Khi encryption/decryption thất bại, không lưu hoặc trả plaintext “tạm để chạy”.
- [ ] **DATA-05:** KMS/HSM policies áp đúng principal, key, cryptographic action và context.
- [ ] **DATA-06:** Key material không tự ghi vào log, code, CI artifacts hoặc memory dumps không kiểm soát.
- [ ] **DATA-07:** Có phương án key rotation/revoke khi dữ liệu cũ vẫn cần giải mã hợp pháp.
- [ ] **DATA-08:** Backup/DR có đường key recovery đáng tin nhưng không mở quyền thường trực.
- [ ] **DATA-09:** Tránh dùng chung key giữa tenant/môi trường/mục đích khi segmentation yêu cầu.
- [ ] **DATA-10:** Integrity/authenticity của dữ liệu và messages được xác minh khi cần, không chỉ mã hóa.
- [ ] **DATA-11:** Các bản sao export, cache, logs, analytics, snapshots có policy mã hóa và truy cập tương ứng.
- [ ] **DATA-12:** Crypto-erasure chỉ được tính đáp ứng deletion khi đã xét mọi bản sao, key dependencies và nghĩa vụ dữ liệu.

### Kiểm tra quan trọng

“Bật encryption at rest trên primary DB” không có nghĩa file CSV xuất ra không thể đọc công khai. **Mục tiêu bảo mật phải bao phủ mọi nơi dữ liệu đi qua và được lưu**, cùng quyền giải mã thực tế.

## 19. Checklist 15 — Secrets lifecycle và credential exposure

- [ ] **SEC-01:** Mọi secret/key/credential có inventory, owner, consumer, environment và classification.
- [ ] **SEC-02:** Không hardcode credential trong source, image, test fixtures, docs hoặc CI output.
- [ ] **SEC-03:** Secret manager/KMS access bị giới hạn theo workload/action/resource/version/tenant.
- [ ] **SEC-04:** CI build không cần runtime secret thì không được cấp; tránh shared runner token quyền rộng.
- [ ] **SEC-05:** Secret injection/sidecar/mount/env được phân tích về khả năng đọc của process khác.
- [ ] **SEC-06:** TTL/rotation/revocation được xác định, có test old credential không còn sử dụng hợp lệ.
- [ ] **SEC-07:** Audit truy cập secret ghi principal, secret/version reference, decision/outcome, không ghi plaintext.
- [ ] **SEC-08:** Không ghi token, key, cookie hoặc signed URL nguyên vẹn vào logs/trace/error.
- [ ] **SEC-09:** Khi secret manager không khả dụng, không dùng credential admin/secret đã revoked làm fallback.
- [ ] **SEC-10:** Secret cached trong memory, file mount hoặc sidecar có freshness và cleanup policy.
- [ ] **SEC-11:** Break-glass secret read có JIT, approval, MFA/assurance, TTL và hậu kiểm.
- [ ] **SEC-12:** Backup/DR và CI artifacts được kiểm soát để secret bị revoke không tự sống lại.

### Cần phân biệt các bằng chứng

Manager ghi một lượt đọc secret lúc workload startup **không chứng minh** workload chỉ dùng nó một lần. Secret có thể nằm trong cache và được dùng nhiều lần; các dữ liệu egress/provider và bản ghi operation bổ sung mới giúp điều tra việc sử dụng, nhưng vẫn có giới hạn.

## 20. Checklist 16 — Privacy by design, retention và quyền xóa

- [ ] **PRIVACY-01:** Xác định dữ liệu cá nhân, mục đích xử lý, owner và cơ sở/nghĩa vụ phù hợp.
- [ ] **PRIVACY-02:** Chỉ thu thập/trả/lưu các trường cần thiết cho use case, không sao chép nguyên entity tùy ý.
- [ ] **PRIVACY-03:** Data lineage bao gồm primary DB, replicas, search, cache, warehouse, exports, logs, backup và vendor.
- [ ] **PRIVACY-04:** Dữ liệu cross-border/region có policy và review phù hợp phạm vi áp dụng.
- [ ] **PRIVACY-05:** Access to PII có kiểm soát theo actor, purpose, resource và data class.
- [ ] **PRIVACY-06:** Logging/telemetry không thu nguyên payload nhạy cảm; masking/pseudonymization có đánh giá.
- [ ] **PRIVACY-07:** Retention khác nhau theo loại dữ liệu, purpose và nghĩa vụ được xác định rõ.
- [ ] **PRIVACY-08:** Deletion request được lan tới các hệ downstream/copy theo policy và có thể đối soát.
- [ ] **PRIVACY-09:** Restore snapshot không đưa dữ liệu đã xóa trở lại đường phục vụ trái quy định.
- [ ] **PRIVACY-10:** Processor/vendor nhận yêu cầu xóa và có cơ chế kiểm chứng hơn mức “đã nhận”.
- [ ] **PRIVACY-11:** Anonymization/tokenization/crypto-erasure được đánh giá đúng giới hạn và khả năng tái định danh.
- [ ] **PRIVACY-12:** Legal hold/exception có căn cứ, scope và expiry/owner; không vô hạn theo mặc định.
- [ ] **PRIVACY-13:** Có privacy failure test như search index lộ hồ sơ sau deletion, cache cũ và backup resurrection.

### Ví dụ

Khách hàng yêu cầu xóa hồ sơ nhưng một restore từ snapshot tháng trước đưa dữ liệu trở lại Search API. Primary DB đã xóa không đủ để đánh dấu toàn bộ deletion objective **VERIFIED_PASS**.

## 21. Checklist 17 — Cache, search và bản sao dữ liệu

- [ ] **CACHE-01:** Mỗi lớp cache biết rõ dữ liệu public hay phụ thuộc actor/tenant/role.
- [ ] **CACHE-02:** Key/partition phù hợp với security scope; không share private response giữa principals.
- [ ] **CACHE-03:** Policy decisions cached có actor, action, resource, tenant, policy version và TTL.
- [ ] **CACHE-04:** Revocation/permission changes có chiến lược invalidate hoặc bounded freshness đúng yêu cầu.
- [ ] **CACHE-05:** Cache errors không tự trả dữ liệu chưa xác minh hoặc nội dung tenant khác.
- [ ] **CACHE-06:** Search index được coi là bản sao có thể stale, không là nguồn authorization hiện hành.
- [ ] **CACHE-07:** Search snippets, autocomplete, counts, sorts và filters không lộ metadata trái quyền.
- [ ] **CACHE-08:** CDN/browser/proxy cache headers được kiểm tra cho private responses và file downloads.
- [ ] **CACHE-09:** Data deletion/retention được truyền tới cache, replica và search index.
- [ ] **CACHE-10:** Cache refresh/rebuild sau DR không làm reintroduce dữ liệu bị revoke/deleted.
- [ ] **CACHE-11:** Khóa cache hay kết quả trace không chứa raw secret hoặc signed URL.
- [ ] **CACHE-12:** Có negative tests khi user chuyển tenant/role hoặc permission thay đổi lúc cache còn entry.

### Anti-pattern

Một cache key chỉ gồm URL /contracts/123 có thể trả response từ Admin cho Viewer. Không được dùng hiệu quả cache hit rate làm lý do bỏ phân quyền ở response boundary.

## 22. Checklist 18 — Background jobs, queue, events và workflow bất đồng bộ

- [ ] **ASYNC-01:** Producer/consumer identities được xác thực và có phạm vi topic/action tương ứng.
- [ ] **ASYNC-02:** Queue payload không tự là nguồn thẩm quyền về actor/tenant/resource/grant.
- [ ] **ASYNC-03:** Worker tải authoritative job record và kiểm tra quyền tại điểm xử lý theo policy.
- [ ] **ASYNC-04:** Event schema có version, correlation, producer provenance, timestamps và dữ liệu tối thiểu.
- [ ] **ASYNC-05:** Duplicate/out-of-order/delayed delivery được xử lý idempotent và có giới hạn.
- [ ] **ASYNC-06:** Replay không tái thực hiện việc đã revoke, canceled, expired hoặc deleted.
- [ ] **ASYNC-07:** Có trạng thái pending, running, denied, failed, completed, unknown rõ; không báo thành công giả.
- [ ] **ASYNC-08:** DLQ/retry/backoff có capacity limit, retention và quyền điều hành riêng.
- [ ] **ASYNC-09:** Worker role, DB queries và storage writes tuân least privilege và tenant isolation.
- [ ] **ASYNC-10:** Queue không giữ plaintext PII/secret nếu chỉ cần job ID hoặc opaque reference.
- [ ] **ASYNC-11:** Async transaction/outbox và audit events phản ánh commit thật.
- [ ] **ASYNC-12:** Có test quyền bị thu hồi giữa enqueue/execute/download.
- [ ] **ASYNC-13:** Process crash, timeout-after-commit và partial write có reconciliation.
- [ ] **ASYNC-14:** Cron/admin/maintenance jobs có owner, phạm vi, approval và audit.

### Luồng tham khảo

~~~mermaid
sequenceDiagram
    actor U as Tenant user
    participant API as Export API
    participant P as Policy Service
    participant DB as Job DB + Outbox
    participant Q as Queue
    participant W as Worker
    participant S as Private storage
    U->>API: Request export
    API->>P: Verify create permission
    P-->>API: PERMIT
    API->>DB: Save server-owned job and outbox
    DB-->>API: Committed
    API-->>U: 202 Accepted (job ID)
    DB->>Q: Publish event
    Q->>W: Job ID
    W->>DB: Load authoritative job
    W->>P: Recheck current scope
    alt Current permission valid
      P-->>W: PERMIT
      W->>S: Store private artifact
    else Revoked or unavailable
      P-->>W: DENY/UNAVAILABLE
      W->>DB: Denied or awaiting policy
    end
~~~

Không coi 202 Accepted là file đã tạo. Nếu quyền có thể bị revoke, worker và đường tải phải có policy tương thích với yêu cầu thời điểm thực thi.

## 23. Checklist 19 — Dependency trust, external services và supply chain

- [ ] **DEP-01:** Mỗi external dependency có owner, business purpose, data/secret scope và security review.
- [ ] **DEP-02:** Xác minh peer identity, TLS/trust anchor, endpoint allowlist và request authentication.
- [ ] **DEP-03:** Response từ vendor được validate schema, signature/provenance, freshness khi cần.
- [ ] **DEP-04:** Không tin HTTP 200 nếu business outcome hoặc signature invalid.
- [ ] **DEP-05:** Webhooks có authentication/signature, replay protection, idempotency và scope.
- [ ] **DEP-06:** SDK/package provenance, versions, license/risk policy và vulnerable dependencies được quản lý.
- [ ] **DEP-07:** Build artifacts, CI runners, registries và deployment credentials có least privilege.
- [ ] **DEP-08:** Secrets không bị đưa vào Docker image layers, build cache, logs hoặc released artifacts.
- [ ] **DEP-09:** Data sharing tới vendor được giới hạn/minimized, retention và deletion có contract.
- [ ] **DEP-10:** Vendor outage/failover có kế hoạch riêng, không bypass security checks.
- [ ] **DEP-11:** Provider changes được review vì có thể đổi trust, webhook semantics và kết quả UNKNOWN.
- [ ] **DEP-12:** Có cách vô hiệu hóa integration bị compromise và thu hồi credentials liên quan.
- [ ] **DEP-13:** SBOM, scanning/signing/provenance được áp dụng ở mức phù hợp threat model, không coi scanner pass là đảm bảo an toàn tuyệt đối.

### Bài học từ vendor timeout

Payment provider có thể đã commit nhưng response mất. Không capture lại bằng giao dịch mới chỉ vì caller nhận timeout; cần provider status lookup/webhook đã xác thực, cùng idempotency key và reconciliation.

## 24. Checklist 20 — Error handling và fail secure

- [ ] **FAIL-01:** Định nghĩa rõ PERMIT, DENY, INDETERMINATE, NOT_APPLICABLE và UNAVAILABLE theo policy.
- [ ] **FAIL-02:** Policy/IdP/KMS timeout hoặc malformed result không tự dẫn tới allow.
- [ ] **FAIL-03:** Missing/unknown role, tenant, key, data classification không mặc định public/admin.
- [ ] **FAIL-04:** HTTP errors có mã và thông điệp an toàn; không lộ internal stack/secret/resource metadata.
- [ ] **FAIL-05:** Client-visible success, pending, denied, failed và unknown phản ánh outcome thật.
- [ ] **FAIL-06:** Timeout sau external side effect không tự kết luận rollback/success.
- [ ] **FAIL-07:** Cache/local policy fallback có trust, freshness, revocation và scope được phê duyệt.
- [ ] **FAIL-08:** Không hạ TLS, tắt certificate validation hoặc đổi sang admin credential khi dependency lỗi.
- [ ] **FAIL-09:** Không tắt mandatory audit trên đường đặc quyền để tăng availability.
- [ ] **FAIL-10:** Sự cố không làm tăng access privileges qua feature flag/degraded mode.
- [ ] **FAIL-11:** Có giới hạn lỗi dây chuyền (timeouts, circuit breakers, bulkheads), nhưng không gộp DENY hợp lệ thành lỗi downstream.
- [ ] **FAIL-12:** Có negative/fault tests ở mọi nhánh lỗi có thể ảnh hưởng an ninh.

### Ví dụ quyết định

| Dependency | Khi lỗi | Hành vi phù hợp |
| --- | --- | --- |
| Authorization service | Không có policy decision tin cậy | Không thực hiện hành động nhạy cảm |
| Recommendation service | Không có nội dung gợi ý | Có thể bỏ phần gợi ý hoặc dùng public snapshot đã duyệt |
| Payment provider | Response lost after submit | UNKNOWN + reconcile, không PAID/FAILED giả |
| KMS | Không giải mã được dữ liệu | Không xuất plaintext fallback |
| Audit mandatory sink | Không ghi được bằng chứng bắt buộc | Buffer/dừng theo hợp đồng đã review |
| Inventory reservation | Không biết đã commit hay chưa | Pending/unknown, idempotency và status lookup |

**Fail secure là thuộc tính của từng hành động và dữ liệu.** Không có nghĩa mọi dependency outage đều phải shutdown toàn bộ ứng dụng; một chức năng public không nhạy cảm có thể degrade nếu không vi phạm các bất biến.

## 25. Checklist 21 — Resilience, timeout, circuit breaker và resource budgets

- [ ] **RES-01:** Có latency/SLO và overall request deadline cho tác vụ trọng yếu.
- [ ] **RES-02:** Per-attempt timeout không vượt remaining deadline; connect/read/stream timeouts phân biệt khi cần.
- [ ] **RES-03:** Cancellation ngừng công việc chưa cần nhưng không bị nhầm với rollback downstream side effect.
- [ ] **RES-04:** Retries chỉ áp cho lỗi có thể thử lại, có tổng budget, backoff và jitter.
- [ ] **RES-05:** Writes không được retry nếu thiếu idempotency/reconciliation contract.
- [ ] **RES-06:** Circuit breaker CLOSED/OPEN/HALF_OPEN có ngưỡng, minimum calls, window, probe limit và tests.
- [ ] **RES-07:** Business DENY/401/403 hợp lệ không bị tính như dependency outage để attacker gây circuit Open.
- [ ] **RES-08:** OPEN chỉ quyết định ngừng gọi dependency, không cấp quyền hoặc success giả.
- [ ] **RES-09:** Bulkhead, concurrency limit, queue bound và load shedding ngăn một dependency cạn toàn hệ thống.
- [ ] **RES-10:** Fallback an toàn được phân loại theo task: optional recommendation có thể bỏ, authz không thể bỏ.
- [ ] **RES-11:** Fleet-wide retry/probe storm và noisy-neighbor tenant có test/giới hạn.
- [ ] **RES-12:** Metrics phân biệt original requests, downstream attempts, retries, degraded states và unknown outcomes.
- [ ] **RES-13:** Có test timeout-before-commit và timeout-after-commit cho nhiệm vụ có side effects.
- [ ] **RES-14:** Config resilience có version, owner, rollback an toàn và SLO observation.

### Không lấy ngưỡng trong ví dụ làm chuẩn

Timeout 200 ms hay breaker failure threshold 50% chỉ có ý nghĩa khi dựa trên latency distribution, tải, resource saturation và yêu cầu ứng dụng cụ thể. Ngưỡng quá nhỏ cũng có thể tạo retry storm; ngưỡng quá lớn có thể để pool cạn. **Đừng bắt chước thông số của hệ thống khác mà không kiểm chứng**.

## 26. Checklist 22 — Logging, audit trail và integrity của bằng chứng

- [ ] **AUDIT-01:** Những security events bắt buộc được định nghĩa theo threat model và nhu cầu điều tra.
- [ ] **AUDIT-02:** Event ghi principal, action, resource reference, tenant scope, decision, outcome và thời gian phù hợp.
- [ ] **AUDIT-03:** Decision PERMIT/DENY được tách khỏi transaction outcome COMMITTED/ROLLED_BACK/UNKNOWN.
- [ ] **AUDIT-04:** Audit cho privileged grants, secret reads, exports/downloads, policy changes và break-glass khi cần.
- [ ] **AUDIT-05:** Log không chứa raw secret, bearer token, customer PII dư, sensitive query hay signed URL.
- [ ] **AUDIT-06:** Source của event có authenticated provenance; không chấp nhận actorId do caller tự khai.
- [ ] **AUDIT-07:** Clock skew, duplicate, out-of-order và delivery lag được xử lý/diễn giải phù hợp.
- [ ] **AUDIT-08:** Event quan trọng gắn transaction/outbox hoặc durability contract đáng tin.
- [ ] **AUDIT-09:** Workload không thể tự xóa/sửa audit gốc bằng quyền vận hành thông thường.
- [ ] **AUDIT-10:** Audit storage có retention, integrity, separation of duties và access review.
- [ ] **AUDIT-11:** Khi collector/downstream lỗi, mandatory events không bị mất âm thầm.
- [ ] **AUDIT-12:** Có alert khi pipeline mất event, buffer đầy, changed audit policy hoặc ingestion lag lớn.
- [ ] **AUDIT-13:** Quyền tìm kiếm/export audit có scope, approval và audit chính nó khi rủi ro cao.
- [ ] **AUDIT-14:** Synthetic events/fault tests chứng minh source → collector → store → alert hoạt động.

### Audit đúng mốc

Một thanh toán hoặc thay đổi grant chưa commit không được ghi outcome COMMITTED. Một event “secret.read.served” phải định nghĩa chính xác mốc manager phục vụ payload và **không tự khẳng định client thực sự đã sử dụng secret**. Hash chain/immutable storage bảo vệ lịch sử sau khi ghi, không chứng minh source đã phát đầy đủ event.

## 27. Checklist 23 — Security monitoring, detection và response signals

- [ ] **DETECT-01:** Threat scenarios quan trọng có detection objective gắn chủ sở hữu.
- [ ] **DETECT-02:** Event schema có đủ thuộc tính để phát hiện hành động, outcome và provenance, nhưng không lộ nội dung nhạy cảm.
- [ ] **DETECT-03:** Có use cases cho privilege escalation, cross-tenant access, high-volume export, credential misuse và tampering.
- [ ] **DETECT-04:** Rule có synthetic positive/negative tests, không chỉ tồn tại trong repository.
- [ ] **DETECT-05:** Alert routing, on-call coverage và escalation được kiểm tra trong diễn tập.
- [ ] **DETECT-06:** Đo event coverage, ingestion, detection scenario, alert delivery và response riêng biệt.
- [ ] **DETECT-07:** False positive/false negative được đánh giá trong tập test đã định nghĩa; không hứa khả năng phát hiện tuyệt đối.
- [ ] **DETECT-08:** Có canary cho privileged actions hoặc policy DENY để phát hiện pipeline im lặng.
- [ ] **DETECT-09:** Metrics/dashboard không lộ PII qua labels và không có cardinality bùng nổ từ user IDs.
- [ ] **DETECT-10:** Có giám sát policy/secret/identity changes, expired exceptions và unowned assets.
- [ ] **DETECT-11:** Detection degraded hoặc nguồn event mất phải được cảnh báo; “không có alert” không chứng minh không có tấn công.
- [ ] **DETECT-12:** Post-incident findings được chuyển thành test/regression gate và cập nhật threat model.

### Metric hợp lý

Nếu có 30 kịch bản phát hiện cần thiết và chỉ 24 có E2E tests đạt, detection-scenario coverage là 24/30 = 80% **cho chính tập 30 kịch bản**. Không được diễn giải thành “phát hiện 80% mọi cuộc tấn công ngoài đời”.

## 28. Checklist 24 — Backup, recovery và data-resurrection prevention

- [ ] **DR-01:** Có phân loại sự cố: instance loss, region loss, data corruption, ransomware, accidental deletion và policy compromise.
- [ ] **DR-02:** Xác định RTO/RPO và mức nhất quán cần thiết theo chức năng/data class.
- [ ] **DR-03:** Backup inventory gồm dữ liệu, replicas, indexes, secrets, KMS keys, identity/policy state và configs cần phục hồi.
- [ ] **DR-04:** Backup có quyền tách biệt, integrity, bảo vệ khỏi xóa hàng loạt và phạm vi truy cập phù hợp.
- [ ] **DR-05:** Kiểm thử restore thật, không chỉ kiểm trạng thái “backup job successful”.
- [ ] **DR-06:** Có phương án khôi phục key material/hạ tầng KMS không mở quyền decrypt rộng.
- [ ] **DR-07:** Restore được thực hiện cách ly và kiểm tra integrity/nguồn snapshot đáng tin.
- [ ] **DR-08:** Reapply revocations, deleted-user decisions, retention changes và policy updates sau checkpoint.
- [ ] **DR-09:** Không làm sống lại secret/credentials đã revoke, export files đã expire hoặc role đã bị thu hồi.
- [ ] **DR-10:** Cross-tenant/authorization/privacy gates được kiểm tra trước khi mở traffic sau DR.
- [ ] **DR-11:** Queue replay, transaction reconciliation và idempotency được xác minh.
- [ ] **DR-12:** Audit/monitoring hoạt động trên vùng phục hồi, không chỉ database health check.
- [ ] **DR-13:** DR runbook có owners, dependencies, stop conditions và bằng chứng rehearsal.
- [ ] **DR-14:** Recovery objectives được đo bằng kết quả thực nghiệm theo phạm vi, không từ cam kết chưa thử.

### Ví dụ data resurrection

Snapshot ngày trước khi user bị xóa vẫn chứa hồ sơ và quyền cũ. Khôi phục bản snapshot mà không áp lại deletion/revocation journal có thể làm phục vụ dữ liệu trái policy. **Khả năng khôi phục đúng dữ liệu không tự đồng nghĩa khả năng khôi phục an toàn.**

## 29. Checklist 25 — Incident response và quyền ứng cứu

- [ ] **IR-01:** Mỗi control quan trọng có owner và đường liên hệ xử lý sự cố.
- [ ] **IR-02:** Có kế hoạch containment theo workload, tenant, region, API và credential scope.
- [ ] **IR-03:** Khi nghi compromise, có phương án bảo toàn logs, audit, traces và nguồn độc lập.
- [ ] **IR-04:** Có quy trình rotate/revoke tokens, secrets, signing keys và service identities bị ảnh hưởng.
- [ ] **IR-05:** Break-glass có JIT/approval, TTL, audit và post-incident review.
- [ ] **IR-06:** Kịch bản cô lập tenant không tạo đường bỏ authorization mới.
- [ ] **IR-07:** Có cách tắt/quarantine feature bị khai thác mà không làm dữ liệu private thành public.
- [ ] **IR-08:** Khi khả nghi lộ dữ liệu, scope được điều tra bằng manager, provider, egress, storage, DB và audit.
- [ ] **IR-09:** Kế hoạch thông báo/tuân thủ được xác định theo nghĩa vụ và tổ chức có thẩm quyền.
- [ ] **IR-10:** Recovery dùng canary/negative tests trước khi khôi phục chức năng rủi ro cao.
- [ ] **IR-11:** Emergency controls được thu hồi sau sự cố; không để quyền rộng, debug và bypass còn mở.
- [ ] **IR-12:** Postmortem chỉ ra root cause, violated invariants, owner, tests và cách tránh tái diễn.

### Không hiểu lầm rollback

Rollback binary có thể ngăn **tiếp tục lộ dữ liệu** nhưng không lấy lại dữ liệu đã bị tải. Revoke signed URL hoặc credential cũng có giới hạn tùy provider và thời điểm. Runbook phải nói rõ hệ thống có thể và không thể phục hồi điều gì.

## 30. Checklist 26 — Secure implementation, IaC và review changes

- [ ] **IMPL-01:** Threat model/invariants được chuyển thành acceptance criteria ở code review.
- [ ] **IMPL-02:** Code có validation boundary, typed decisions và kiểm soát lỗi theo miền nghiệp vụ.
- [ ] **IMPL-03:** Không có hardcoded passwords, API keys, signing keys hoặc insecure crypto primitives.
- [ ] **IMPL-04:** ORM/SQL query có parameter binding, output projection và tenant-aware repository.
- [ ] **IMPL-05:** IAM/network/storage policies đi qua review giống code ứng dụng.
- [ ] **IMPL-06:** Có dependency/version lock, artifact provenance và vulnerability management phù hợp.
- [ ] **IMPL-07:** Static analysis, dependency checks và secret scanning có owner và xử lý finding.
- [ ] **IMPL-08:** Code không che exceptions bằng return success/allow khi dependency lỗi.
- [ ] **IMPL-09:** Tests của branch deny, timeout, cancellation, revoke và retry có assertion về side effects.
- [ ] **IMPL-10:** Migrations có kế hoạch quyền tạm, rollback an toàn và không để debug bypass.
- [ ] **IMPL-11:** API/DB/schema changes bảo toàn backward compatibility về authorization, không mở hành động mới ngầm.
- [ ] **IMPL-12:** Có logging API được allowlist schema, tránh spread raw objects chứa secrets.
- [ ] **IMPL-13:** Code owners/reviewers có đủ bối cảnh cho các thay đổi security-critical.
- [ ] **IMPL-14:** Config/feature flags và secrets không được thay đổi ngoài process không có audit.

### Bài học về scanner

SAST/DAST/secret scanner rất hữu ích nhưng một kết quả “0 findings” không chứng minh chương trình giữ đúng business invariants. Vẫn cần review action/resource mapping, async workflow, runtime IAM và các phép thử với principal trái quyền.

## 31. Checklist 27 — Verification: positive, negative và fault tests

- [ ] **TEST-01:** Mỗi invariant security-critical có ít nhất một test observable và expected result rõ.
- [ ] **TEST-02:** Positive test chứng minh hành động hợp lệ vẫn được phép trong đúng scope.
- [ ] **TEST-03:** Negative test chứng minh actor/action/resource/tenant trái quyền bị từ chối.
- [ ] **TEST-04:** Test không chỉ assert status code: còn kiểm DB, queue, storage, provider side effect và logs.
- [ ] **TEST-05:** Có fault injection với Policy/IdP/KMS/DB/queue/audit/network unavailable hoặc invalid response.
- [ ] **TEST-06:** Có test timeout-before-commit và timeout-after-commit cho writes.
- [ ] **TEST-07:** Test concurrency, TOCTOU, stale policy, duplicate event, replay và revoke mid-flight khi phù hợp.
- [ ] **TEST-08:** Có test chống cache/query/file/download bypass, bao gồm alternate entrypoints.
- [ ] **TEST-09:** Effective IAM/DB roles được test trong environment tương đương deployment đích.
- [ ] **TEST-10:** Test mutation hoặc intentional regression chứng minh bộ test phát hiện khi bỏ control trọng yếu.
- [ ] **TEST-11:** Có security canary dùng dữ liệu giả/phạm vi được phép sau deployment.
- [ ] **TEST-12:** Test report ghi artifact/policy version, environment, principal, test run, timestamp và outcome.
- [ ] **TEST-13:** Skipped/stale/unknown không được tính VERIFIED_PASS.
- [ ] **TEST-14:** Có policy retest khi code, IAM, data flow, provider, runtime hoặc classification thay đổi.

### Ba tầng evidence

| Tầng | Có thể chứng minh | Điểm mù |
| --- | --- | --- |
| Unit/contract | Logic policy, schema, trạng thái tại một component | Có thể dùng mock và bỏ qua đường thực |
| Integration/end-to-end | API→worker→DB→storage dưới identity/quyền đã định | Môi trường thử có thể khác production |
| Runtime/canary/drill | Policy, role, topology và behavior trong môi trường mục tiêu | Khó bao phủ tất cả kịch bản; cần phạm vi thử an toàn |

Không dùng một phép thử có kết quả thành công trên mock làm bằng chứng rằng IAM production đã áp quyền chính xác.

## 32. Checklist 28 — Security gates trong CI/CD và release

- [ ] **GATE-01:** Release inventory xác định toàn bộ security-critical requirements chịu ảnh hưởng bởi thay đổi.
- [ ] **GATE-02:** Route/resource/action mới thiếu policy mapping bị chặn.
- [ ] **GATE-03:** Cross-tenant read/write/export test hoặc privileged authorization test fail → block.
- [ ] **GATE-04:** Policy/KMS/identity fail-open, logging plaintext credential hay public private-data artifact → block.
- [ ] **GATE-05:** Runtime IAM/DB grants rộng hơn phạm vi chấp thuận được phát hiện và review trước promote.
- [ ] **GATE-06:** Negative/fault regression tests bắt buộc không bị skipped mà vẫn pass.
- [ ] **GATE-07:** Critical vulnerability/finding không có mitigation hoặc exception có thẩm quyền → block theo policy.
- [ ] **GATE-08:** SDDR/ADR được review đối với thay đổi trust boundary, privilege và data flow trọng yếu.
- [ ] **GATE-09:** Artifact/CI provenance và deploy identity được xác minh theo risk.
- [ ] **GATE-10:** Có canary, stop conditions và kế hoạch rollback/roll-forward không phá invariants.
- [ ] **GATE-11:** Đường DR/restore bị ảnh hưởng đã qua security gates tương ứng.
- [ ] **GATE-12:** Người có quyền ra quyết định release và quyền chấp nhận rủi ro được phân biệt.
- [ ] **GATE-13:** Sau promote có runtime verification, monitoring và owner trực.

### Gate minh họa

~~~text
Release: multi-tenant invoice export v2
Mandatory:
  - actor A cannot access tenant B invoices
  - revoked grant cannot create new export/download
  - policy service timeout never grants export
  - export worker role cannot read unrestricted DB
  - private artifact stays private and expires
  - mandatory audit proves request, commit and download decisions
  - current build/policy versions match evidence

If any mandatory check is FAIL, UNKNOWN or STALE:
  Do not promote as an approved secure release.
  Record finding, owner, action, evidence needed and next review.
~~~

Một hard gate chỉ có ý nghĩa khi pipeline không thể bị bỏ qua bằng biến môi trường debug hoặc thao tác release manual không có kiểm soát/audit.

## 33. Checklist 29 — Risk exceptions và compensating controls

- [ ] **EXC-01:** Mỗi exception xác định requirement nào chưa đáp ứng và tài sản nào chịu ảnh hưởng.
- [ ] **EXC-02:** Có lý do, business impact, threat/path, likelihood/impact và residual risk.
- [ ] **EXC-03:** Compensating control được chứng minh hiệu quả với chính threat, không chỉ liệt kê công cụ.
- [ ] **EXC-04:** Có owner, approver đúng thẩm quyền, phạm vi, expiry và review date.
- [ ] **EXC-05:** Không chấp nhận ngoại lệ chung cho mọi tenant/môi trường nếu chỉ một workload có gap.
- [ ] **EXC-06:** Có kế hoạch remediation và tiêu chí kiểm chứng đóng finding.
- [ ] **EXC-07:** Khi ngoại lệ hết hạn, hệ thống không tự coi như đã gia hạn.
- [ ] **EXC-08:** Exception được báo riêng, không biến VERIFIED_FAIL thành VERIFIED_PASS.
- [ ] **EXC-09:** Không dùng exception để hợp thức hóa các hành vi bị cấm theo chính sách/luật áp dụng.
- [ ] **EXC-10:** Quyền break-glass hoặc bypass tạm được giám sát, thu hồi và hậu kiểm.

### Mẫu ngoại lệ

~~~yaml
exception_id: "EXC-SEC-2026-014"
requirement: "Worker must have tenant-scoped data access"
affected_component: "legacy-export-worker"
scope: "one isolated tenant, production"
reason: "Migration not complete"
risk_severity: "high"
compensating_controls:
  - "Disable bulk export via public API"
  - "Restrict workload identity and egress"
  - "Audit all privileged legacy operations"
owner: "Billing Platform"
approved_by: "Authorized risk owner (pending verification)"
expires_at: "2027-01-15"
remediation: "Replace legacy worker and verify cross-tenant deny"
status: "PROPOSED_NOT_APPROVED"
~~~

Đây là **ví dụ chưa được phê duyệt**. Không dùng chuỗi approved_by giả làm chữ ký hợp lệ. Nếu ngoại lệ không có thẩm quyền, trạng thái phải phản ánh vẫn còn blocker.

## 34. Cách tổng hợp coverage mà không che critical gaps

**Strict verified coverage** có thể tính cho tập R các yêu cầu đã chốt:

\[
\operatorname{Coverage}_{\mathrm{verified}} =
\frac{\lvert\{r\in R:r.\mathrm{state}=\mathrm{VERIFIED\_PASS}\}\rvert}
{\lvert R\rvert}\times100\%
\]

Trong đó R chỉ gồm các requirement **in-scope đã được xác nhận**. N/A có lý do được loại theo quy trình; UNKNOWN là gap, không phải N/A. Nếu inventory chưa đầy đủ, công bố mức bất định thay vì trình bày phần trăm như tổng của tất cả asset tồn tại.

### Ví dụ

| Nhóm | Verified pass | In-scope | Coverage |
| --- | ---: | ---: | ---: |
| Identity/authentication | 18 | 20 | 90% |
| Authorization/tenant isolation | 8 | 12 | 66,7% |
| Data/secret protection | 15 | 16 | 93,8% |
| Logging/detection | 12 | 15 | 80% |
| Recovery | 6 | 8 | 75% |
| **Tổng** | **59** | **71** | **83,1%** |

Các con số chỉ minh họa. Nếu **một trong bốn authorization gaps là cross-tenant data disclosure**, sản phẩm vẫn có blocker dù tổng coverage hơn 83%. Một tỷ lệ “weighted” theo risk có thể hỗ trợ xếp ưu tiên, nhưng không thay bảng critical failures.

### Dashboard nên hiển thị

- Mẫu số/tử số và cách xác định scope.
- Coverage theo critical/high và nhóm/tenant/environment.
- Critical failed/unknown requirements, unowned assets, stale evidence.
- Exceptions đang có hiệu lực và sắp hết hạn.
- Các thay đổi về inventory so với kỳ trước.
- Trend khắc phục theo cùng cohort thay vì trộn scope trước/sau discovery.
- Link tới evidence, owner, next action và deadline.

**KPI giảm vì phát hiện thêm shadow endpoints có thể là tiến bộ về inventory**, không nhất thiết chất lượng bảo mật giảm tương ứng. Báo rõ hiệu ứng discovery và remediation.

## 35. Phân loại mức độ và ưu tiên xử lý findings

Không có thang severity nào thay đánh giá tác động cụ thể. Dưới đây là **mẫu định hướng cho học tập**:

| Tình huống | Mức có thể xem xét | Vì sao |
| --- | --- | --- |
| API cho tenant A đọc toàn bộ invoice tenant B | Critical/High | Lộ dữ liệu khách hàng và tenant isolation |
| Policy timeout tự trả PERMIT cho admin grant | Critical | Có thể tạo quyền đặc biệt khi dependency suy giảm |
| Export worker có DB admin wildcard nhưng không public exposure | High, cần đánh giá | Blast radius lớn nếu worker compromise |
| Một action audit quan trọng thiếu event sau commit | High tùy nghĩa vụ/tác động | Mất khả năng truy vết hành động nhạy cảm |
| Optional public recommendation chậm khi vendor lỗi | Low/Medium (availability) | Không nhất thiết vi phạm confidentiality |
| Một trường debug không nhạy cảm hiển thị dư trong staging | Low/Medium tùy exposure | Giới hạn và khả năng khai thác khác |
| Backup chưa từng được restore-test | High cho tài sản quan trọng | Readiness và RTO/RPO chưa chứng minh |
| Cache có thể phục vụ deleted PII sau restore | High | Vi phạm deletion/retention theo phạm vi |

### Triage căn bản

1. Xác định **asset sensitivity**, actor có thể khai thác và đường tấn công.
2. Kiểm tra exposure ở production, số tenant và blast radius.
3. Đánh giá độ chắc chắn của evidence và có dấu hiệu đang bị khai thác không.
4. Xem có compensating control hiệu lực và được kiểm chứng hay không.
5. Giao owner, deadline, containment và phép thử đóng.
6. Chỉ risk owner có thẩm quyền mới được phê duyệt ngoại lệ theo policy.

Không xếp severity chỉ dựa vào tổng số test fail; một false permit vào dữ liệu quan trọng có thể đáng xử lý trước hàng chục warning cấu hình mức thấp.

## 36. Review checklist như thế nào trong một buổi kiến trúc?

### Quy trình 7 bước

1. **Tuyên bố phạm vi**: phiên bản, environment, tài sản, data classes, entrypoints.
2. **Trình bày threat model**: attacker capabilities, trust boundaries và 5–10 threats quan trọng.
3. **Nêu security invariants**: các mệnh đề không được vi phạm khi lỗi.
4. **Kiểm checklist theo risk**: bắt đầu bằng AUTHZ, PRIV, FAIL, DATA, DR nếu có dữ liệu confidential.
5. **Xem evidence**: review code, IAM diff, thực nghiệm, logs, policy/runtime; phân biệt design và implementation.
6. **Ra quyết định**: PASS/FAIL/UNKNOWN/N/A/exceptions, ghi findings, owners, milestones và release gates.
7. **Lập trigger**: retest sau thay đổi, canary/monitoring, thời hạn review và DR rehearsal.

### Mẫu trao đổi giữa các vai

**Engineer:** “Gateway đã xác thực người dùng rồi nên worker không cần kiểm nữa.”

**Security reviewer:** “Nếu job chờ qua lúc user bị revoke hoặc broker message bị giả, worker lấy actor và tenant từ nguồn nào? Có test chứng minh không xuất dữ liệu chéo tenant không?”

**SRE:** “Nếu Policy Service timeout, worker chờ bao lâu, retry thế nào và có mở quyền không?”

**Data owner:** “File export có được giữ bao lâu, có bản sao ở search/backup hay vendor không?”

**Decision owner:** “Hãy ghi những câu hỏi chưa có evidence thành finding có người xử lý; đừng đánh dấu pass vì kiến trúc trông hợp lý.”

Kết quả của review là **một quyết định có thể hành động**, không phải một cuộc họp chỉ tạo danh sách lời khuyên.

## 37. Case study áp dụng — Nền tảng InvoiceHub đa tenant

Hệ thống giả định **InvoiceHub** cho doanh nghiệp tạo hóa đơn, tải tệp đính kèm, thanh toán và xuất báo cáo. Có bốn vai trò: Viewer, Accountant, Export Manager và Tenant Admin. Các thành phần gồm REST API, GraphQL, Identity Provider, Billing DB, Export queue/worker, object storage, payment provider, SIEM và DR region.

### Yêu cầu thay đổi

Nhóm muốn thêm một route:

~~~http
POST /v1/tenants/tenant-A/exports HTTP/1.1
Authorization: Bearer <example-token>
Content-Type: application/json

{
  "invoiceIds": ["invoice-001", "invoice-002"],
  "includeAttachments": true,
  "format": "csv"
}
~~~

Đây là request minh họa; token placeholder không phải credential. Export được tạo bởi worker sau khi HTTP response trả về. Các file có thể chứa PII nên phải private và có retention.

### Sơ đồ thực thi

~~~mermaid
flowchart TD
    User["Tenant user"] --> API["Export API"]
    API --> P["Authorization PDP"]
    API --> Jobs[("Job DB + Outbox")]
    Jobs --> Queue["Message broker"]
    Queue --> Worker["Export worker"]
    Worker --> P
    Worker --> DB[("Invoice DB")]
    Worker --> Object[("Private object storage")]
    User --> DL["Download API"]
    DL --> P
    DL --> Object
    API --> Audit["Audit evidence"]
    Worker --> Audit
    DL --> Audit
    Jobs --> DR["Backup / DR replay"]
    Object --> DR
~~~

### Phân tích sự kiện

Nhóm đang có những tính năng sau:

- Gateway xác thực JWT và giới hạn request rate.
- API chỉ kiểm tra actor có **bất kỳ membership active** trong tenant, không kiểm quyền export.
- Queue event chứa tenantId và invoice IDs do client gửi.
- Worker chạy DB role có quyền SELECT tất cả invoices của mọi tenant.
- Worker không kiểm tra lại quyền khi xử lý.
- File export lưu trong private bucket nhưng cấp URL ký hiệu lực dài; không có cơ chế revoke đã chứng minh.
- Audit chỉ ghi HTTP 202 Accepted; không có event lúc worker tạo file hoặc download.
- Policy Service timeout khiến middleware trả true để tránh gián đoạn.
- DR snapshot chứa quyền được cấp trước khi một nhân viên bị revoke.

### Security invariants bắt buộc

| ID | Invariant | Kiểm chứng |
| --- | --- | --- |
| IH-01 | Viewer không tạo bulk export khi không có grant | BFLA negative test |
| IH-02 | Tenant A không xuất invoice của B | API, worker, DB, file assertions |
| IH-03 | Job phải bind actor/tenant/scope từ nguồn server | Forged queue message test |
| IH-04 | Revoked grant không tạo file mới hoặc quyền tải mới | Revoke-after-enqueue test |
| IH-05 | Policy unavailable không tự permit | Timeout/invalid result test |
| IH-06 | File chỉ được tải trong scope còn quyền | Download after revoke |
| IH-07 | Audit phản ánh requested, denied, completed và download | Outbox/integration test |
| IH-08 | DR không hồi sinh revoked grants hoặc expired files | Isolated restore drill |
| IH-09 | Không log invoices, bearer tokens hay signed URLs | Logging/trace test |

### Phương án thiết kế

**A — Gateway-only authorization:** đơn giản, ít calls, nhưng không bảo vệ worker/revocation/DB role. **B — Enforce API + worker + download, tenant-scoped DB/storage:** có overhead nhưng đáp ứng hơn về invariant và điểm kiểm chứng. **C — Delegated short-lived capability:** có thể giảm PDP calls nhưng phải có giải pháp replay/revocation/freshness đúng.

Trong bài này, chọn **B có điều kiện**: chỉ triển khai khi negative/fault tests và runtime IAM evidence đạt. Đó là **đề xuất minh họa**, không phải production approval.

## 38. Case study — Bảng checklist đã điền và quyết định release

| Check ID | Mức | Trạng thái ví dụ | Bằng chứng/tình trạng | Hành động |
| --- | --- | --- | --- | --- |
| IDN-02 | High | VERIFIED_PASS | Token verifier test đúng issuer/audience | Theo dõi key rotation |
| AUTHZ-04 | Critical | VERIFIED_FAIL | Viewer có thể gọi export API | Chặn route, thêm export-specific grant |
| AUTHZ-08 | Critical | VERIFIED_FAIL | Worker không recheck permissions | Thêm worker PEP và tests |
| AUTHZ-09 | High | NOT_VERIFIED | Chưa test revoke-after-enqueue | Test với queued job |
| PRIV-03 | Critical/High | VERIFIED_FAIL | Worker DB role đọc mọi tenant | Thu hẹp grant, test effective role |
| FAIL-02 | Critical | VERIFIED_FAIL | Middleware timeout → PERMIT | Sửa typed decision, không fail open |
| CACHE-04 | High | UNKNOWN | Cần xác nhận policy cache TTL | Giao Identity owner kiểm tra |
| AUDIT-03 | High | NOT_VERIFIED | Có event 202, thiếu completion/download | Outbox và outcome events |
| DATA-11 | High | VERIFIED_PASS* | Bucket private trong IaC, runtime chưa chứng minh | Chuyển NOT_VERIFIED nếu chỉ có IaC |
| DR-08 | High | NOT_VERIFIED | Restore chưa chạy revoke replay | DR security exercise |
| GATE-03 | Critical | VERIFIED_FAIL | Cross-tenant scenario chưa bị chặn toàn đường | Block release |

\* Dòng DATA-11 được cố tình trình bày như một **lỗi chấm trạng thái phổ biến**: IaC private không đủ xác nhận mọi runtime exposure. Reviewer phải đổi thành NOT_VERIFIED cho tới khi có kiểm chứng IAM/bucket policy và đường tải thực.

### Quyết định release

**Kết quả: BLOCKED.** Những lỗi AUTHZ-04, AUTHZ-08, PRIV-03 và FAIL-02 là blocker, không thể bù bằng token verification đạt hoặc tỉ lệ test tổng thể cao. Nếu product owner yêu cầu giữ tiến độ, giải pháp là **tắt chức năng export mới**, giới hạn route và sửa/kiểm chứng — không bật bypass.

### Kế hoạch remediation

1. Map action export:create/export:execute/export:download với explicit grants và tenant/resource scope.
2. Ghi job intent vào DB, broker chỉ gửi jobId; worker tải metadata authoritative.
3. Worker recheck current grant và query qua scoped repo/DB role; kiểm quyền thực tế ở runtime.
4. Download API kiểm current policy, không dùng link không kiểm soát revoke.
5. Loại middleware fail-open; typed result DENY/UNAVAILABLE; fault-test timeout.
6. Ghi audit requested/accepted/denied/execution/completion/download; test collector outage.
7. Thử cross-tenant, revoked grant, duplicate job, expired file và DR resurrection.
8. Chỉ chuyển blocker sang VERIFIED_PASS khi có test-run evidence ở phiên bản cần phát hành.

## 39. Case study — Cách mô tả và đóng một finding

~~~yaml
finding_id: "IH-SEC-001"
control_id: "AUTHZ-08"
title: "Export worker executes without current resource authorization"
severity: "critical"
affected_surfaces:
  - "export-worker"
  - "invoice DB read"
evidence:
  - "integration-test-run-17: revoked actor still produced artifact"
root_cause: "Worker trusted queued tenant/actor instead of authoritative job and PDP"
expected_invariant: "IH-04"
owner: "InvoiceHub Billing Platform"
mitigation:
  - "Disable affected exports pending fix"
  - "Implement current-grant recheck and tenant-scoped reads"
closure_requirements:
  - "Negative revoke-after-queue integration test PASS"
  - "Runtime DB grants verified"
  - "Artifact and audit outcomes checked"
status: "OPEN"
~~~

Tất cả dữ kiện, IDs và test-run trong khối trên là **giả định dùng cho học tập**. Khi áp dụng thật, không tự tạo “test-run-17” nếu công cụ chưa chạy; phải dùng kết quả có provenance thực.

### Điều kiện đóng finding

**Không đóng** chỉ vì một PR đã merge. Cần có bằng chứng cùng code/policy revision của release, test principal/tenant đúng, xác nhận không có artifact cấm và runtime config không còn broad access. Nếu phát hiện một đường bypass khác, mở finding mới hoặc mở lại theo quy trình.

## 40. Mẫu review checklist có thể sao chép cho dự án

Mẫu được thiết kế để điền trong issue, pull request hoặc SDDR. Nó không tự thay đổi quyền hay chạy test.

~~~markdown
# Security by Design Review — <system/change/revision>

## Metadata
- Review ID:
- System/service:
- Release/build/policy version:
- Environments/regions/tenant classes:
- Author / technical owner:
- Security reviewer:
- Data owner / risk owner:
- Review status: DRAFT / CHANGES_REQUIRED / CONDITIONAL / APPROVED
- Review date:

## Scope and assumptions
- Business objective:
- Sensitive assets / data classifications:
- Entry points / actors / actions:
- In-scope:
- Out-of-scope:
- Trust-boundary diagram:
- Assumptions to verify:

## Threat model and invariants
| Threat ID | Path and impact | Invariant | Enforcement point | Test ID |
| --- | --- | --- | --- | --- |
| T-01 | ... | INV-01 | ... | TEST-01 |

## Findings and checks
| Check ID | Requirement | Risk | State | Evidence | Owner | Due |
| --- | --- | --- | --- | --- | --- | --- |
| AUTHZ-01 | ... | Critical | NOT_VERIFIED | ... | ... | ... |

## Mandatory release gates
- [ ] No critical cross-tenant or privileged false permits
- [ ] Unknown/stale critical requirements resolved
- [ ] Runtime IAM, DB and storage scope verified
- [ ] Policy/KMS/audit failure behavior tested
- [ ] Negative, fault and recovery tests linked to revision
- [ ] Canary, stop conditions and safe rollback defined

## Risk exceptions
| Exception | Impact | Compensating control | Approver | Expiry |
| --- | --- | --- | --- | --- |
| None / explicit pending | ... | ... | ... | ... |

## Decision and follow-up
- Release decision: BLOCK / CONDITIONAL / APPROVE
- Decision rationale:
- Outstanding blockers:
- Required closure evidence:
- Risk acceptance record:
- Retest / review triggers:
- Operations and incident owner:
~~~

### Lưu ý khi dùng mẫu

- Một “approval” cần được ghi bởi người được ủy quyền, không chỉ gõ APPROVE.
- Nếu chỉ đang review thiết kế, trường implementation evidence có thể NOT_VERIFIED; không đổi nó thành PASS.
- Các liên kết bằng chứng phải gắn tới artifact/test thật; hạn chế lưu secrets/PII vào ticket.
- Không gửi customer records, credentials hoặc private architecture details tới nơi không được phép.
- N/A cần lý do và người xác nhận; UNKNOWN cần owner và kế hoạch làm rõ.

## 41. Checklist một trang dành cho release owner

Trước khi mở traffic cho một tính năng mới, release owner có thể kiểm tra nhanh **mười câu hỏi chặn**:

| Câu hỏi | Điều phải nhìn thấy |
| --- | --- |
| 1. Đã biết toàn bộ assets/entrypoints và phạm vi data chưa? | Inventory/reconciliation, unknowns |
| 2. Đã mô tả trust boundaries và threat scenarios nguy hiểm nhất chưa? | Threat model, security invariants |
| 3. Có lối đi nào không qua authentication/authorization không? | API/worker/admin/DB negative tests |
| 4. Runtime IAM/DB/KMS/storage có đúng least privilege không? | Effective permissions, not IaC alone |
| 5. Khi dependency lỗi, hệ thống có fail secure không? | Fault-injection results |
| 6. PII/secret/cache/export có bị nhân bản ngoài policy không? | Data lineage, logging/data tests |
| 7. Audit và detection cho privileged actions có hoạt động không? | Event-to-alert canaries, backlog metrics |
| 8. Rollout/rollback/recovery có bảo vệ revocation/deletion không? | DR/rollback gates |
| 9. Các critical/high findings và exceptions đã được xử lý đúng thẩm quyền chưa? | Risk register, approvals và expiry |
| 10. Bằng chứng thuộc đúng build/policy/environment đang phát hành chưa? | Test run, versions, runtime canary |

**Nếu câu nào mang tính mandatory chưa có câu trả lời bằng evidence, không được coi release là đã qua review.** Nhóm có thể chọn cô lập tính năng rủi ro, tắt endpoint hoặc giải quyết gap trước khi mở, thay vì vô hiệu hóa cơ chế bảo vệ.

## 42. Bài tập thực hành — Review kiến trúc có nhiều điểm mù

### Đề bài

Một nền tảng SaaS giả định tên **AtlasFlow** xử lý hồ sơ hợp đồng cho nhiều tenant. Hệ thống có:

- REST API, GraphQL, hai background workers và một công cụ support CLI.
- PostgreSQL, Redis cache, search index, object storage và backup sang DR region.
- OAuth/OIDC login; role Viewer, Editor và Tenant Admin.
- Một Policy Service dùng chung qua mạng nội bộ.
- Một KMS để giải mã file và Secret Manager cho provider credentials.
- Audit pipeline gửi events về SIEM, có alert cho login failures.

Nhóm báo cáo đã “đạt 95% security” vì gần như mọi REST endpoint đều có authentication middleware. Tuy nhiên bạn phát hiện:

1. Viewer đổi documentId để tải file của tenant khác qua GraphQL nested resolver.
2. Một worker xử lý queue message theo tenantId do caller tự khai.
3. Redis cache key chỉ chứa documentId, không có actor/scope.
4. Policy Service timeout làm middleware bỏ qua authorization cho request đã đăng nhập.
5. Runtime DB role có quyền đọc mọi tenant, dù IaC định cấp quyền hẹp hơn.
6. Report export có URL ký hiệu lực 48 giờ, chưa chứng minh thu hồi quyền tải sau revoke.
7. SIEM chỉ có event ở HTTP ingress; không có event khi worker thực sự tạo file.
8. DR snapshot có thể phục hồi hồ sơ đã xóa và grants bị revoke.
9. CI runner có thể đọc tất cả Secret Manager entries thuộc production namespace.
10. Nhóm chưa thử KMS outage, policy failure, queue replay hoặc restore.

### Nhiệm vụ

1. Nêu ít nhất **mười check IDs** ở các nhóm khác nhau được đánh dấu VERIFIED_FAIL hoặc NOT_VERIFIED.
2. Chọn **ba security invariants** quan trọng nhất và viết lại thành mệnh đề có thể test.
3. Vẽ lại những trust boundaries của GraphQL, API, queue, worker, cache và storage.
4. Viết **sáu negative tests** và **ba fault/recovery tests**, gồm expected outcome/side effects.
5. Phân loại ít nhất năm findings với mức độ tương đối, owner và điều kiện đóng.
6. Đề xuất hai phương án architecture và so sánh trên least privilege, fail secure, cost và vận hành.
7. Xác định hard gates trước production.
8. Giải thích vì sao “95% REST endpoints có authentication” không đồng nghĩa 95% security-control coverage.
9. Thiết kế cách theo dõi evidence freshness khi IAM/policy/schema/region thay đổi.
10. Đưa ra quyết định release: APPROVE, CONDITIONAL hay BLOCK; nêu căn cứ.

### Tiêu chí đạt

Bài nộp cần có actor/action/resource/tenant context, nguồn quyền đáng tin, phân biệt design và runtime proof, không biến exception thành pass, và không dùng tỷ lệ tổng để che lỗ hổng cấp dữ liệu nhạy cảm. Người học phải chỉ rõ **không có side effect trái phép** chứ không chỉ nhận status 403.

## 43. Gợi ý lời giải bài tập AtlasFlow

### Các check IDs liên quan

| Phát hiện | Check ID có thể dùng | Trạng thái theo dữ kiện |
| --- | --- | --- |
| GraphQL đọc file chéo tenant | AUTHZ-03, AUTHZ-07, TEST-03 | VERIFIED_FAIL |
| Worker tin queue tenantId | ASYNC-02, AUTHZ-08 | VERIFIED_FAIL |
| Redis cache không phân vùng scope | CACHE-02, CACHE-12 | VERIFIED_FAIL/NOT_VERIFIED tùy evidence |
| Policy timeout → allow | FAIL-02, AUTHZ-12 | VERIFIED_FAIL |
| DB runtime grants quá rộng | PRIV-02, DB-12 | VERIFIED_FAIL |
| URL ký không có revoke guarantee | API-12, CACHE-04, AUTHZ-09 | NOT_VERIFIED/FAIL theo mục tiêu |
| Audit thiếu worker outcome | AUDIT-03, AUDIT-04 | NOT_VERIFIED |
| DR hồi sinh dữ liệu/quyền | DR-08, DR-10 | NOT_VERIFIED hoặc VERIFIED_FAIL nếu đã tái hiện |
| CI đọc tất cả production secrets | SEC-04, PRIV-07 | VERIFIED_FAIL |
| Không thử dependency outages | TEST-05, FAIL-12 | NOT_VERIFIED |

Không phải mọi câu “có thể gây vấn đề” đều đã có bằng chứng khai thác. Reviewer cần phân biệt **failure đã quan sát** với **coverage chưa được chứng minh**.

### Ba invariants gợi ý

1. **Cross-tenant isolation:** không actor tenant A nào đọc/tải file tenant B qua REST, GraphQL, worker, search hoặc storage, nếu không có grant đặc biệt explicit và được phê duyệt.
2. **Authorization fail secure:** mọi action protected thiếu quyết định policy hợp lệ vì timeout/invalid/missing đều không làm lộ dữ liệu hoặc tạo side effect trái quyền.
3. **Revocation and deletion integrity:** quyền đã revoke và dữ liệu đã xóa không tiếp tục xuất hiện qua cache, queued jobs, download link mới hoặc sau DR restore theo mục tiêu đã định nghĩa.

### Nine verification scenarios

| Kiểu | Scenario | Kết quả phải kiểm tra |
| --- | --- | --- |
| Negative | Viewer tenant A truy vấn GraphQL document B | Không trả body/metadata B, không log PII |
| Negative | Gửi message với tenantId giả vào queue | Worker reject, không đọc DB/artifact trái quyền |
| Negative | Tenant A yêu cầu documentId từng được cache từ Admin B | Không nhận cache entry B |
| Negative | Viewer gọi chức năng Tenant Admin | Không thay grant hoặc resource state |
| Negative | Worker DB role query bảng/row tenant B | DB permissions/scope hạn chế theo thiết kế |
| Negative | User revoked tải file qua URL/Download API | Không cấp quyền mới trái policy; kiểm giới hạn URL cũ |
| Fault | PDP timeout/invalid response | DENY/UNAVAILABLE, không tự permit |
| Fault | KMS unavailable và audit collector offline | Không xuất plaintext, mandatory audit behavior đúng |
| Recovery | Restore snapshot cũ và replay queue | Apply revocations/deletion, không resurrect data/role |

### Findings ưu tiên

**Blockers:** cross-tenant GraphQL leak, policy fail-open và worker trust của tenantId. **High risk:** DB role quá rộng, CI wildcard secrets, download revocation và DR resurrection chưa chứng minh. Các nhóm còn lại cần owner, test và risk review theo scope. Không phê duyệt production release cho luồng chứa các false permits đã được xác nhận.

### Giải thích con số 95%

Số endpoint có authentication middleware không phải tổng **principal × action × resource × environment × data path** cần kiểm chứng; nó cũng không đánh giá effectiveness, worker, DB grants, tenant isolation hay fail-secure. Đây có thể là **middleware deployment coverage** cho tập REST operations, không phải security-control coverage của hệ thống.

## 44. Anti-patterns khi dùng checklist security by design

| Cách làm không đúng | Vì sao gây sai lầm | Sửa bằng |
| --- | --- | --- |
| Giao một người tick toàn bộ mục vào cuối sprint | Thiếu context và evidence | Cross-functional review ở design stage |
| Mọi mục đều pass vì “dùng cloud managed” | Managed service không thay tenant/IAM policy | Threat-specific runtime verification |
| Dùng security tools count làm KPI | Không biết control có bảo vệ resource nào | Unit of coverage và tests |
| Chỉ kiểm REST | Bỏ queue/worker/GraphQL/CLI/backup | Complete attack-surface inventory |
| Coi authentication là authorization | Có thể BOLA/BFLA | Actor–action–resource–tenant tests |
| Mặc định N/A khi chưa biết | Giấu tài sản/requirement | UNKNOWN có owner và kế hoạch xác minh |
| Không có hard gates | Critical gap bị trung bình che | Block theo invariant/risk |
| Dùng số lượng findings thấp để chứng minh an toàn | Phụ thuộc độ sâu tìm kiếm | Evidence coverage, detection gaps |
| Chỉ xem IaC mà không test runtime | Drift và manual grants bị bỏ sót | Effective-permission inspection |
| Một test trên mock → PASS production | Sai identity/topology | E2E/canary trong scope tương đương |
| Exception được tính VERIFIED_PASS | Residual risk biến mất | Báo riêng, approval/expiry |
| Test chỉ status 403 | DB/file/queue side effect vẫn có | Assert state, artifacts, audit |
| Timeout được gọi là fail secure | Lỗi có thể vẫn commit | Idempotency, unknown và reconcile |
| Cache hit được coi là đáng tin | Quyền có thể stale | Scope/freshness/revoke strategy |
| “Có backup” = “DR verified” | Chưa restore/key recovery | Restore drill + security gates |
| Ẩn critical risk trong dashboard score | Người duyệt không thấy blocker | Critical-gap register cạnh score |
| Không cập nhật sau incident | Threat model lỗi thời | Retest và supersede decision |
| Review record không có owner hoặc status | Không biết ai sửa/duyệt | Evidence, decision lifecycle |

## 45. Checklist kết thúc: 12 câu hỏi phải trả lời bằng bằng chứng

Trước khi đóng review, hãy kiểm tra lại:

- [ ] **FINAL-01:** Ta biết hệ thống và dữ liệu nào thực sự nằm trong phạm vi bảo vệ chưa?
- [ ] **FINAL-02:** Mọi ranh giới tin cậy và đường bypass quan trọng đã được mô hình hóa chưa?
- [ ] **FINAL-03:** Các bất biến trọng yếu có test và người chịu trách nhiệm chưa?
- [ ] **FINAL-04:** Identity, authz và effective IAM có kiểm chứng dưới đúng runtime principal chưa?
- [ ] **FINAL-05:** Unknown/missing/invalid/dependency outage có dẫn đến DENY/UNAVAILABLE an toàn không?
- [ ] **FINAL-06:** Các bản sao dữ liệu như cache, export, search, log, backup có policy phù hợp chưa?
- [ ] **FINAL-07:** Có kiểm soát secret/key lifecycle và không rò giá trị qua telemetry/CI chưa?
- [ ] **FINAL-08:** Queue, worker, async retries và payment/transaction UNKNOWN có xử lý đúng chưa?
- [ ] **FINAL-09:** Audit phát đúng sự kiện theo commit/outcome và detection hoạt động end-to-end chưa?
- [ ] **FINAL-10:** Backup restore có giữ revocation/deletion/tenant isolation không?
- [ ] **FINAL-11:** Findings/exception có risk owner, deadline, authority và evidence đóng chưa?
- [ ] **FINAL-12:** Release gates, canary, safe rollback và review triggers có thực sự được vận hành chưa?

Nếu chỉ có thể trả lời “chắc là có”, hãy ghi **NOT_VERIFIED/UNKNOWN** và xác định bước kiểm chứng. Đó không phải thất bại của người làm review mà là cách hệ thống tránh tự cấp một sự bảo đảm không có cơ sở.

## 46. Kết luận

**Checklist security by design** là công cụ biến các nguyên tắc thiết kế an toàn thành **câu hỏi có phạm vi, điểm cưỡng chế, bằng chứng và trách nhiệm**. Nó không yêu cầu mọi hệ thống có cùng công nghệ, mà yêu cầu mọi hệ thống giải thích hợp lý **ai có quyền gì, qua ranh giới nào, dữ liệu có thể đi đâu và điều gì xảy ra khi một thành phần không còn đáng tin**.

Các quyết định tốt bảo vệ quyền với **least privilege**, khởi đầu ở trạng thái **secure by default**, có **defense in depth**, xử lý lỗi **fail secure**, và giảm bề mặt tấn công trước khi dùng scanner hoặc dashboard. Những kiểm soát đó phải được test trên REST, GraphQL, workers, storage, cache, KMS, audit và recovery paths phù hợp — không chỉ trên một endpoint đẹp trong tài liệu.

Kết quả review đáng tin không phải một bảng có tất cả ô được tick, mà là **một quyết định phát hành có bằng chứng**, nơi những unknowns được nêu rõ, các critical failures thật sự chặn, exceptions không được che giấu, và mỗi finding có người sở hữu cùng cách đóng. Khi checklist được sử dụng từ thiết kế đến vận hành, Security by Design trở thành **một quy trình kiểm chứng liên tục**, thay vì nghi thức ký duyệt vào cuối dự án.
