# Dùng ASVS làm nguồn kiểm chứng phù hợp: Từ nguyên tắc thiết kế an toàn đến bằng chứng thực thi

Một nhóm phát triển SaaS thông báo rằng ứng dụng đã “đạt ASVS” vì công cụ quét dependency không tìm thấy CVE mức Critical, gateway sử dụng TLS và bộ unit test báo xanh. Nhưng một người dùng tenant A vẫn có thể lấy báo cáo tenant B khi biết ID; một worker nội bộ dùng tài khoản có quyền đọc mọi tenant; khi dịch vụ phân quyền mất kết nối, API trả `ALLOW`; và sự cố xuất dữ liệu không tạo audit đủ để điều tra. **Không có lỗi Critical trong scanner không chứng minh những ranh giới bảo mật này đã được kiểm chứng.**

**OWASP Application Security Verification Standard (ASVS)** cung cấp các yêu cầu kiểm chứng an ninh ứng dụng có thể dùng khi **thiết kế, phát triển, kiểm thử và đánh giá** hệ thống. Giá trị của ASVS không nằm ở việc “đã tick bao nhiêu dòng”, mà ở việc biến yêu cầu thành **bất biến kiến trúc, điểm kiểm soát cụ thể, bài thử có oracle rõ ràng và bằng chứng có thể truy nguyên**. Kết quả kiểm chứng phải nói rõ **phiên bản, phạm vi, mức mục tiêu, ngoại lệ và giới hạn bảo đảm**.

Bài thuộc chương **Verification** của module **Secure Design Principles**, được định danh bằng `SERVICE_NAME=SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Module hướng tới **least privilege, secure defaults, defense in depth, fail secure**, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá kiến trúc **trước khi triển khai**. `SPECIAL_NOTE` được giao là rỗng, không có bổ sung phạm vi đặc biệt. Bài học này không thay thế văn bản chuẩn, hoạt động đánh giá an ninh độc lập hoặc các yêu cầu pháp lý/hợp đồng.

**Mục tiêu học tập:** giải thích ASVS đúng vai trò; chọn và ghim bản chuẩn/mức kiểm chứng theo rủi ro; lập applicability và traceability; chuyển yêu cầu thành control/test/evidence; phân biệt test chức năng, test bảo mật và bằng chứng kiểm quyền hiệu dụng; quản lý `PASS/FAIL/NOT_TESTED/N/A`, ngoại lệ và thay đổi phiên bản; thiết kế security acceptance gates, báo cáo có ý nghĩa và case study thực hành.

> **Nguồn chính thức tham khảo:** [Trang ASVS OWASP](https://asvs.owasp.org/), [bản phát hành và download](https://asvs.owasp.org/downloads/), [nguồn chuẩn trên GitHub](https://github.com/OWASP/ASVS). Tại thời điểm soạn bài, trang chính thức công bố **ASVS 5.0.0, phát hành ngày 30/05/2025**, là stable release. Khi sử dụng cho một dự án, luôn xác minh lại phiên bản từ nguồn chính thức và **ghim phiên bản cụ thể** vào hồ sơ kiểm chứng.

## 1. ASVS là gì và không phải là gì?

**ASVS** là tập các **verification requirements** cho an ninh ứng dụng và dịch vụ web, hỗ trợ nhóm sản phẩm, kiến trúc sư, người kiểm thử, đơn vị mua sắm và người quản lý xác định **mức bảo đảm mong muốn**. Nó có thể được dùng làm thước đo, nguồn hướng dẫn xây dựng controls và căn cứ diễn đạt yêu cầu trong hợp đồng.

### ASVS có thể đóng các vai trò khác nhau

| Vai trò | Cách dùng | Đầu ra cần có |
| --- | --- | --- |
| **Nguồn yêu cầu** | Chọn những requirement liên quan tới tài sản và rủi ro | Requirement baseline có version/owner |
| **Nguồn kiến trúc** | Đối chiếu trust boundaries và các control thiết kế | ADR, DFD, security invariants |
| **Nguồn kiểm thử** | Chuyển yêu cầu thành negative/positive/integration tests | Test cases, expected security effects |
| **Nguồn audit** | Kiểm những control đã triển khai và evidence | Requirement-level assessment |
| **Nguồn hợp đồng** | Xác định phạm vi mức bảo đảm và cách chứng minh | Statement of work/acceptance criteria |
| **Nguồn cải tiến** | Tìm control gaps và ưu tiên xử lý theo risk | Remediation backlog, reassessment plan |

### ASVS không tự cung cấp

- **Không phải một security scanner:** không có công cụ duy nhất tự xác nhận mọi yêu cầu.
- **Không phải danh mục đầy đủ mọi đe dọa:** môi trường cloud, doanh nghiệp, AI/LLM, supply chain, an toàn vật lý, nghiệp vụ đặc thù và quy định riêng có thể cần tiêu chuẩn, threat model hoặc kiểm soát bổ sung.
- **Không thay threat modeling:** hai hệ thống cùng mức ASVS có thể khác nhau về tenant, dữ liệu, role và failure paths.
- **Không tự chứng nhận ứng dụng an toàn:** một nhóm tự báo `PASS` không đồng nghĩa OWASP chứng nhận hoặc toàn bộ rủi ro đã loại bỏ.
- **Không phải compliance pháp lý mặc định:** đáp ứng một security requirement không chứng minh mọi nghĩa vụ privacy/sector/regulatory đã được đáp ứng.
- **Không là kết luận tồn tại mãi:** release, config/IAM, keys, cloud topology, identity provider, dependency và nghiệp vụ thay đổi có thể làm kết quả hết hiệu lực.

### Một câu kết luận đúng phạm vi

Không viết “Ứng dụng bảo mật chuẩn ASVS”. Hãy viết: **“Release X được kiểm theo OWASP ASVS 5.0.0, profile L2 có điều chỉnh và các yêu cầu bổ sung trong threat model, phạm vi API và workers được liệt kê;  N yêu cầu có bằng chứng PASS, M FAIL, K chưa đánh giá, J N/A có lý do; các lỗ hổng/rủi ro còn lại được ghi theo owner.”**

Các ký hiệu `N/M/K/J` phải thay bằng **số đếm có nguồn**, không được ước lượng. Không gọi đó là “chứng nhận của OWASP”.

## 2. Phiên bản, cấu trúc và cách dẫn chiếu yêu cầu ASVS

Các phiên bản ASVS có thể **thay tên chương, đổi thứ tự/ID, thêm/bớt hoặc sửa nội dung yêu cầu**. Vì vậy, ID không có phiên bản có thể bị hiểu sai sau khi nâng chuẩn.

### Cấu trúc ở ASVS 5.0.0

Trong bản 5.0.0, các yêu cầu được nhóm theo **chương, mục, requirement**. Trang OWASP khuyến nghị dẫn chiếu dưới dạng:

```text
v<version>-<chapter>.<section>.<requirement>

Ví dụ từ hướng dẫn dẫn chiếu chính thức:
v5.0.0-1.2.5
```

Chữ `v` trước phiên bản phải viết **chữ thường**. `v5.0.0-1.2.5` xác định một requirement ở bản 5.0.0; `1.2.5` không có phiên bản có thể trở nên mơ hồ khi chuẩn thay đổi. Không tự tạo requirement ID để chứng minh một chủ đề; cần **tra nguyên văn requirement và level từ bản chuẩn đã ghim**.

### 17 nhóm nội dung của bản 5.0.0

| Chương | Nhóm kiểm chứng | Liên hệ secure design |
| --- | --- | --- |
| **V1** | Encoding and Sanitization | Contextual output encoding, injection boundaries |
| **V2** | Validation and Business Logic | Input/business invariants, limits, workflow correctness |
| **V3** | Web Frontend Security | Browser trust, content interpretation, client protection |
| **V4** | API and Web Service | HTTP/API semantics, intermediaries, web services |
| **V5** | File Handling | Upload, file processing, untrusted content |
| **V6** | Authentication | Authentication factors, identity verification |
| **V7** | Session Management | Session lifecycle, tokens, logout/revocation |
| **V8** | Authorization | Function/resource/tenant authorization |
| **V9** | Self-contained Tokens | Token validation, claims and token-specific risks |
| **V10** | OAuth and OIDC | Delegation, relying parties, OAuth/OIDC flows |
| **V11** | Cryptography | Algorithms, primitives, key protection |
| **V12** | Secure Communication | TLS and protected communication |
| **V13** | Configuration | Security configurations, secret handling |
| **V14** | Data Protection | Sensitive data lifecycle and privacy-related controls |
| **V15** | Secure Coding and Architecture | Architecture, coding/secure design decisions |
| **V16** | Security Logging and Error Handling | Auditability, error and security events |
| **V17** | WebRTC | Real-time communication controls where applicable |

Tên nhóm trên để **định hướng đọc ASVS 5.0.0**, không thay nội dung/level của từng requirement. Nếu không dùng WebRTC, có thể có yêu cầu `N/A` cần lý do; không xóa hẳn cả chương khỏi inventory mà không ghi scope.

### Không copy ID giữa phiên bản

Ví dụ một tài liệu cũ gắn `ASVS 4.0.3 Vx.y.z` cho authentication. Không sửa chữ `4.0.3` thành `5.0.0` rồi giữ nguyên ID. Phải làm **crosswalk theo ý nghĩa yêu cầu**, so sánh văn bản và mức, xác định `unchanged/moved/split/merged/modified/removed/added`. Cần liên kết được **source version, target version, reviewer và delta tests**.

## 3. Mức kiểm chứng L1, L2, L3 và cách chọn profile

ASVS tổ chức yêu cầu theo các mức **Level 1, Level 2, Level 3** để phản ánh mức độ xác minh và bối cảnh cần bảo đảm. Không nên coi chúng là “điểm thi” của ứng dụng hoặc chọn chỉ vì ngân sách còn bao nhiêu. **Mức cao đòi hỏi phạm vi và nỗ lực kiểm chứng sâu hơn**; phải đọc định nghĩa thực trong bản ASVS đang dùng.

### Cách chọn theo risk

| Bối cảnh minh họa | Điểm cần xem | Hướng lựa chọn |
| --- | --- | --- |
| Website công khai ít dữ liệu nhạy cảm | Basic web security, session, input handling | Xem profile nền tảng phù hợp, không mặc định bỏ critical checks |
| SaaS nhiều tenant chứa dữ liệu Confidential | Object authorization, export, token/tenant isolation, privacy | Xem xét L2 và các controls rủi ro cụ thể |
| Hệ thống chuyển tiền/quyết định nhạy cảm | High impact integrity, SoD, transaction state, key custody | Xem xét L3 hoặc control bổ sung theo phân tích rủi ro |
| Ứng dụng nội bộ gọi cloud API admin | Workload identity, privilege escalation, control plane | Chọn mức theo hậu quả, không vì “internal” |
| Chatbot/agent có tool thực hiện action | Model output untrusted, tool authz, data exposure | ASVS cho app/API **cộng** threat-specific verification |
| Gateway/worker không có UI browser | Protocol/API/identity/egress/secret controls | N/A cho UI-specific requirements có lý do, không bỏ domain authz |

**Ví dụ “L2” không phải lời khuyên bắt buộc cho mọi SaaS.** Quyết định cần có owner, phạm vi sản phẩm, dữ liệu, loại user, threat actors, attack surface, legal/contract constraints và risk appetite được phê duyệt.

### Profile dự án

Profile = **edition được ghim + mức mục tiêu + applicability decisions + yêu cầu bổ sung + exceptions + cách chứng minh**. Có thể thêm yêu cầu L3 cho một payment workflow trong hệ thống phần lớn là L2. Không thay requirement của ASVS bằng một câu dễ hơn rồi vẫn báo là đã đáp ứng nguyên yêu cầu.

```yaml
# Ví dụ profile nội bộ, KHÔNG phải định dạng chính thức của OWASP.
profileId: saas-tenant-isolation-2026
asvsVersion: 5.0.0
targetLevel: L2
selectedScope:
  - public-api
  - browser-session
  - payment-worker
  - export-service
excludedComponentScopes:
  - legacy-service-not-in-release-scope  # ghi rõ rủi ro/exposure
additionalRiskRequirements:
  - SEC-TENANT-001
  - SEC-EXPORT-004
decisionOwner: product-security-owner
assessmentStatus: IN_PROGRESS
```

**Lưu ý:** Một profile không được âm thầm xếp `NOT_TESTED` thành `PASS`, hoặc bỏ các yêu cầu không tiện triển khai mà không lưu `N/A`/exception và giải thích.

## 4. “Nguồn kiểm chứng phù hợp” nghĩa là chọn đúng câu hỏi

Không phải mọi dòng ASVS cần được biến thành cùng một test HTTP; và một test không thể chứng minh nhiều lớp kiểm soát chỉ vì tên nó “security”. Phải xác định:

1. **Tài sản nào cần bảo vệ?** Session, PII, money, key, admin function, tenant data, backend service?
2. **Ranh giới tin cậy nào liên quan?** Browser→API, API→DB, worker→broker, vendor→webhook, CI→deploy?
3. **Mối đe dọa hay sai sót nào cần chặn?** Spoof, BOLA, confused deputy, injection, fail-open, key leakage?
4. **Yêu cầu ASVS nào diễn đạt kết quả kiểm chứng tương ứng?** Tra exact edition/version/level/text.
5. **Kiến trúc đã dùng control nào?** PEP, IAM, parameterization, scoped secrets, rate quotas, logging?
6. **Điểm cưỡng chế thực tế là đâu?** Gateway, resolver, domain transaction, DB, object store, worker, network?
7. **Bằng chứng gì chứng minh control thực thi?** Test âm/dương, permissions, configuration readback, operation effects?
8. **Có rủi ro nào chưa được ASVS bao phủ đủ?** Thêm requirement/threat-specific tests và decision record.

### Hai loại lệch mục tiêu

**Over-claim:** đánh dấu ASVS authorization PASS vì API gateway xác minh token, mặc dù backend không kiểm resource ownership. **Under-claim:** báo FAIL một requirement UI browser đối với service gRPC thuần không có browser surface, dù có evidence và N/A justification. Cả hai đều khiến báo cáo không hữu ích.

### Đúng tầng và đúng nghĩa

Một requirement về output encoding cần test **chỗ dữ liệu được đưa vào interpreter cuối**, không chỉ kiểm một regex ở ingress. Một requirement về authentication cần kiểm **issuer/audience/session lifecycle**, không dùng unit test “token string không rỗng”. Một requirement về logging cần kiểm **actual events, data minimization, access/retention**, không chỉ nhìn một file config có `audit.enabled=true`.

## 5. Từ ASVS sang security requirement → control → test → evidence

Một traceability graph làm cho kết quả có thể kiểm toán lại:

```mermaid
flowchart LR
    RISK["Threat model / risk scenario"] --> REQ["Version-pinned ASVS requirement"]
    REQ --> APP["Applicability + assurance target"]
    APP --> CTRL["Design control / enforcement point"]
    CTRL --> TEST["Negative/positive/fault tests"]
    TEST --> EVID[("Evidence linked to release/config")]
    EVID --> DEC["PASS / FAIL / NOT_TESTED / N/A / exception"]
    DEC --> BACKLOG["Remediation + reassessment"]
    RISK --> LOCAL["Risk-specific local requirement"]
    LOCAL --> CTRL
```

### Ví dụ minh họa: tenant-scoped document read

| Mắt xích | Câu trả lời |
| --- | --- |
| Scenario | User tenant A biết ID file của B, thử đọc qua API, cache, worker hoặc signed URL |
| ASVS source | Bản 5.0.0, tìm trong **V8 Authorization**, các requirement thực sự liên quan |
| Local invariant | `SEC-TENANT-001: A cannot read B's resource via any exposed path` |
| Control | Domain PEP, trusted tenant mapping, DB/object scoped access, cache no-cross-tenant |
| Test | Authenticated A→B requests; direct backend; queue/export; cache; deny-no-side-effects |
| Evidence | Release/image/config ID, test run, seeded tenants, policy version, query/storage results |
| Result | PASS khi tất cả security paths trong phạm vi đều có evidence đạt; nếu chưa test worker ghi NOT_TESTED cho gap |

Để ghi **ASVS requirement ID chính xác**, reviewer phải tra đúng requirement từ bản đã ghim, không được tự gán “V8.x.y” chỉ vì chương V8 nói về authorization. `SEC-TENANT-001` là **mã nội bộ minh họa**, không phải yêu cầu ASVS.

### Trace có nhiều–nhiều

Một yêu cầu ASVS có thể cần nhiều controls, nhiều tests và nhiều evidence. Một test có thể hỗ trợ nhiều requirements nhưng mỗi liên kết phải có **rationale** và không thể dùng cùng một `403` để suy đủ **authorization, tenant isolation, logging, key custody và no-side-effect**.

## 6. Lập inventory hệ thống và phạm vi xác minh

Không thể chọn ASVS phù hợp nếu không biết ứng dụng có **những thành phần, entry points, data flows và trust boundaries nào**. “Ứng dụng web” có thể bao gồm browser frontend, public REST API, internal gRPC, batch workers, OAuth integration, file processor, data warehouse, admin console và vendor webhooks; mỗi thứ có attack surface riêng.

### Phạm vi theo component

| Tài sản/thành phần | Security surface | Bằng chứng nên xem |
| --- | --- | --- |
| Browser frontend/BFF | Session/cookie/CSRF/XSS/CSP, redirect | Browser behavior, headers, actual rendered outputs |
| Public API gateway | TLS, forwarded context, parsing, routing, quotas | Runtime network/token/route tests |
| Domain APIs | Object ownership, workflow, business invariants | Authz integration and DB-effects tests |
| Worker/queue | Job grants, identity, retries, asynchronous authz | Job/capability/idempotency tests |
| Identity/OIDC integration | Issuer, client, audience, sessions/tokens | Auth flows, negative token tests, config readback |
| Object/file processing | Upload, hostile content, storage scope | Bounded parser sandbox, object access tests |
| Database/cache/search | Row/field scopes, shared-state isolation | Effective permissions and cross-tenant probes |
| Admin/control plane | Privileged actions, SoD, secure defaults | JIT/policy-change/emergency flow tests |
| Third-party connector | Token/secret scope, recipient, outgoing data | Endpoint/fields/retention/egress evidence |
| CI/CD and dependencies | Build provenance, config, secrets | Artifact/permission/update evidence |
| Observability | Security logs, privacy, error handling | Safe event/query/export/canary tests |
| Backup/DR | Key management, restore authorization, availability | Recovery drills and reconciliations |

### Phạm vi không chỉ theo đường public

Một đánh giá “API đã được kiểm ASVS” không có nghĩa **mọi worker và database access paths** đã được xác minh. Nếu một internal job có quyền `SELECT *` rồi xuất ngoài tổ chức, thiếu các tests tương ứng thì không thể suy rằng kiểm authorization của public route đã đủ.

### Bảng asset inventory

```yaml
# Ví dụ inventory nội bộ, không phải schema ASVS.
serviceId: reporting-service
releaseRef: release-2026.12.03
environment: staging
trustBoundaries:
  - public-gateway-to-domain-api
  - async-job-to-worker
  - worker-to-warehouse
  - export-worker-to-approved-recipient
dataClasses:
  - tenant-confidential-report
  - user-contact
entryPoints:
  - GET /reports/{id}
  - POST /reports/export
  - report.export.job
securityOwners:
  domain: reporting-team
  platform: security-platform
selectedAsvsVersion: 5.0.0
```

Danh sách này chưa tự đủ nếu thực tế còn `/admin/debug`, direct origin, legacy API, CDN signed URL hoặc external job runner. Đối chiếu **deployment/service discovery, IaC, ingress/network policy, source routes và runtime telemetry**, chỉ trong phạm vi được cấp phép.

## 7. Chọn applicability: Applicable, N/A và các lý do không hợp lệ

Khi đối chiếu ASVS, từng requirement cần một quyết định **có thuộc phạm vi và được yêu cầu hay không**, dựa trên kiến trúc và profile, không dựa vào việc nhóm đã có test sẵn.

### Một tập trạng thái minh họa

| Trạng thái | Ý nghĩa | Điều bắt buộc ghi |
| --- | --- | --- |
| `APPLICABLE` | Requirement áp dụng cho scope/assurance target | Component/control owner, expected evidence |
| `N/A` | Requirement không liên quan theo cấu trúc/feature được xác minh | Lý do, boundary, reviewer, version |
| `OUT_OF_ASSESSMENT_SCOPE` | Thành phần/chức năng cố ý nằm ngoài đánh giá này | Phạm vi loại trừ, rủi ro, owner, không suy “PASS” |
| `PENDING_SCOPE_DECISION` | Chưa đủ thông tin hoặc tranh luận applicability | Chưa tính là PASS hay N/A |

### N/A hợp lệ trong tình huống nào?

Một hệ thống chỉ cung cấp gRPC không có browser UI có thể đánh dấu một số yêu cầu về WebRTC hoặc DOM browser interaction là N/A **sau khi xác minh không có chức năng đó trong scope**. Nếu ứng dụng không upload file từ user, một số yêu cầu file handling có thể không applicable; nhưng nếu backend ingest PDF qua vendor, file-handling risk vẫn có.

### N/A không hợp lệ

- “Chưa có thời gian test”, “tool không hỗ trợ” → **NOT_TESTED**, không phải N/A.
- “Backend chỉ nội bộ” → chưa chứng minh không có authorization, token hoặc transport risks.
- “Tính năng tắt trên UI” → cần xem API/worker/legacy path còn reachable không.
- “Đã mua WAF”, “đã chạy cloud” → không tự chứng minh requirement application-level không áp dụng.
- “Công cụ scanner không báo gì” → không đồng nghĩa requirement có test coverage.
- “Requirement này khó đạt” → ghi FAIL/exception có thẩm quyền, không dùng N/A để che giấu.

### N/A có thể hết hiệu lực

Khi thêm browser frontend, WebSocket, file upload, external identity provider hoặc analytics export, **decision N/A cũ phải được review**. Gắn applicability với **release/feature flags/deployment configuration**, không lưu trạng thái vĩnh viễn không có trigger.

## 8. Quyết định assurance target theo rủi ro, không chỉ theo checklist

Mục tiêu kiểm chứng nên phản ánh **khả năng xảy ra, khả năng khai thác, dữ liệu, quyền, mức ảnh hưởng CIA và yêu cầu nghiệp vụ**, không chỉ số endpoints.

### Ví dụ so sánh ba chức năng

| Chức năng | Tài sản và hậu quả | Assurance/gates tương ứng |
| --- | --- | --- |
| Đọc public catalog | Public data, chủ yếu availability và injection | Baseline ASVS + rate/cache/input controls |
| Xuất báo cáo tenant | Dữ liệu Confidential nhiều khách hàng, exfiltration | Object/tenant authz, export/recipient, rate, audit, negative tests |
| Xóa key hoặc hoàn tiền lớn | Có thể gây integrity/availability và hậu quả khó đảo | Step-up/SoD, conditional state/version, JIT, failure/recovery tests |

Một security verification profile có thể quy định **cùng L2 chung nhưng bổ sung requirements/tests mức bảo đảm cao hơn** cho chức năng thứ ba. Khi so sánh, cần ghi rõ **profile L2 được điều chỉnh**, không tuyên bố tự động toàn hệ thống đạt L3.

### Risk question template

```text
Critical asset:
  Tenant data, money, secrets, availability, private records?
Threat actors:
  Anonymous, authenticated tenant, insider, compromised worker/vendor?
Trust boundary:
  User→API, workload→data, partner→webhook, CI→production?
Possible wrong effect:
  Read B's object, refund twice, disable audit, leak key, lose recovery?
Required security property:
  Scope, freshness, integrity, confidentiality, resilience?
ASVS coverage:
  Versioned chapter/section/requirement IDs verified from source?
Additional requirement:
  Domain-specific control not fully described by standard?
Evidence:
  Negative/positive/fault, effective IAM/network, state after Deny?
Decision owner:
  Who accepts gaps/exceptions and when must recheck?
```

### “Kiểm nhiều hơn” không nhất thiết “kiểm phù hợp hơn”

Chạy hàng nghìn fuzz cases cho một JSON parser có thể hữu ích, nhưng không thay một case **user tenant A phê duyệt invoice B**. Ngược lại, một case BOLA PASS không chứng minh mTLS, encryption at rest hoặc audit retention. **Ưu tiên theo risk paths và proof obligations**, không biến số lượng test thành thước đo an toàn duy nhất.

## 9. Security invariants và proof obligations

Requirement từ ASVS cần được diễn giải thành **điều không được xảy ra** hoặc **điều phải luôn đúng** ở hệ thống cụ thể. Các invariants dưới đây dùng nhãn `VF` **nội bộ minh họa**, không phải mã của OWASP.

> **VF-01 — Versioned reference:** Mỗi dẫn chiếu ASVS có edition/version và requirement ID được xác nhận trong văn bản nguồn.

> **VF-02 — Context-aware applicability:** Mỗi requirement trong scope có quyết định applicability và mức assurance; N/A và scope exclusion có lý do.

> **VF-03 — Risk linkage:** Những threat scenarios quan trọng có ít nhất một control/verification path tương ứng; gap ngoài ASVS được bổ sung, không bị che.

> **VF-04 — Traceable enforcement:** Yêu cầu được nối đến component/PEP/owner, không chỉ gắn nhãn `compliant`.

> **VF-05 — Evidence of actual behavior:** PASS dựa bằng chứng trên phiên bản/config/môi trường đúng và oracle độc lập, không chỉ lời xác nhận.

> **VF-06 — Negative effects:** DENY/FAIL/timeout không được tạo business side effects trái quyền ở DB, queue, storage hoặc vendor.

> **VF-07 — Positive functionality:** Luồng hợp lệ vẫn hoạt động trong giới hạn chức năng/SLO; `deny-all` không thể được coi là bảo đảm đủ.

> **VF-08 — Trust boundaries preserved:** Identity, tenant, resource, action, purpose và role được xác minh tại boundary; client self-claims không thành authority.

> **VF-09 — Runtime effective permissions:** Authorization/IAM/network/DB/secret tests kiểm quyền hiện thực, không chỉ test mock helper.

> **VF-10 — Backend object ownership:** Gateway Permit hoặc JWT hợp lệ không tự cho phép truy cập resource của tenant khác; domain PEP kiểm tại điểm sử dụng.

> **VF-11 — Fail secure:** Mất PDP/IdP/key verifier/logging dependency không tự mở quyền Critical action; đường degraded mode phải được thiết kế trước.

> **VF-12 — Secure data flows:** Input, encoding, storage, output, analytics, export và file processing đều có controls theo classification/purpose.

> **VF-13 — Fresh context:** Token/grant/session/authorization/role state có freshness/TTL/revocation semantics phù hợp.

> **VF-14 — Business integrity:** Workflow/state machine/limits/SoD/idempotency/TOCTOU được kiểm theo hậu quả nghiệp vụ.

> **VF-15 — Least-privileged dependencies:** Worker, CI, third-party API và gateway không giữ ambient admin privileges vượt nhiệm vụ.

> **VF-16 — Safe observability:** Audit có provenance/decision/outcome và không làm rò raw secrets/PII.

> **VF-17 — Change-sensitive evidence:** Requirement PASS được đánh giá lại khi code/config/IAM/issuer/dependency/routing thay đổi liên quan.

> **VF-18 — Honest status semantics:** `NOT_TESTED`, `FAIL`, `N/A`, `EXCEPTION`, `BLOCKED` không bị gộp vào PASS.

> **VF-19 — Independent assurance:** Security-critical controls có review/test ngoài chính implementation khi risk yêu cầu; không dùng cùng function làm oracle và implementation.

> **VF-20 — Managed residual risk:** Mọi gap/compensating control/risk acceptance có owner, hạn, điều kiện hết hiệu lực và bằng chứng.

### Bất biến phải dẫn tới bài kiểm thử hữu ích

Ví dụ VF-10 cần kiểm **user A đọc/ghi/xuất B**, qua HTTP, worker, cache, signed URLs và direct backend paths. Một test `authorize("A","A") === true` chỉ kiểm positive path. Với VF-11, giả PDP outage và xác minh **không có effect**. Với VF-17, thay gateway route policy hoặc IAM grant phải **invalidate affected PASS evidence** hoặc buộc rerun tương ứng.

## 10. DFD và ASVS overlay cho hệ thống đa tenant

ASVS là nguồn requirement, còn **DFD xác định yêu cầu ấy phải được kiểm ở đâu**.

```mermaid
flowchart TD
    USER["Tenant user / partner"] --> GW["Ingress gateway: token, rate, API"]
    GW --> API["Domain API: object/tenant/state PEP"]
    API --> DB[("Tenant-scoped database")]
    API --> QUEUE[("Job registry / message bus")]
    QUEUE --> WORKER["Worker: scoped workload grant"]
    WORKER --> DB
    API --> EGRESS["Recipient + egress policy"]
    WORKER --> EGRESS
    EGRESS --> VENDOR["Approved third party"]
    IDP["Authn/session/OIDC service"] --> GW
    POLICY["Policy/config/roles"] --> API
    GW -.-> AUDIT[("Security audit")]
    API -.-> AUDIT
    WORKER -.-> AUDIT
    EGRESS -.-> AUDIT
    CI["Build, dependency, config release"] --> GW
    CI --> API
    CI --> WORKER
```

### Mapping boundary sang vùng ASVS

| Boundary | ASVS 5.0.0 source để tra requirement | Threat-specific bổ sung |
| --- | --- | --- |
| Browser → gateway | V3, V4, V6, V7, V9, V10, V12 | Proxy chain, custom domain, origin bypass |
| Gateway → domain | V4, V8, V12, V15 | Verified tenant context, direct backend path |
| Domain → DB | V1, V2, V8, V11, V14 | Row-level authorization, transactional TOCTOU |
| API → queue → worker | V2, V8, V13, V15, V16 | Job identity, grant TTL, idempotency, reconciliation |
| API/worker → vendor | V4, V11–V14, V16 | Purpose, recipient, SSRF, egress field restrictions |
| Uploaded files → parser | V1, V5, V13, V15 | Resource budgets, sandbox, content output validation |
| Session/identity control | V6–V10 | Step-up, delegated identity, break-glass |
| CI/config → production | V13, V15, V16 | Artifact provenance, protected promotion, IaC policy |
| Audit and detection | V14, V16 | Cross-tenant log access, retention, evidence integrity |

**Đừng đánh dấu một dòng là PASS chỉ vì chương đã có tên trong bảng.** Chọn **requirement con cụ thể** từ version đã ghim rồi viết tests/acceptance tương ứng. Một control cụ thể có thể cần evidence từ nhiều tầng, và rủi ro ngoài danh mục phải có mã địa phương.

## 11. Đọc yêu cầu ASVS đúng nghĩa thay vì dùng tên chương

Một câu requirement thường bắt đầu bằng **“Verify that…”**. Phần sau mô tả **hành vi/hệ quả cần kiểm**, nhưng không phải lúc nào cũng quy định một tool hoặc implementation duy nhất. Người dùng ASVS cần tách:

1. **Chủ thể chịu kiểm:** browser, server, gateway, worker, filesystem, crypto/key, policy?
2. **Property cần đúng:** không injection, identity verified, state bounded, không lộ data?
3. **Điều kiện áp dụng:** protocol, data type, risk/assurance level, feature?
4. **Trusted sources:** ai xác định actor/resource/identity/keys/recipient?
5. **Expected evidence:** unit/integration/runtime/config/manual/pentest/architecture review?
6. **Failure path:** khi input malformed, dependency timeout, token stale hoặc output bị từ chối?
7. **Residual risk:** có đường bypass hay assumption nào chưa kiểm?

### Bốn ví dụ yêu cầu có ID đã tra từ ASVS 5.0.0

| Dẫn chiếu có phiên bản | Ý nghĩa kiểm chứng (diễn giải ngắn) | Dạng bằng chứng hữu ích |
| --- | --- | --- |
| `v5.0.0-1.1.1` | Cách xử lý canonical decoding của input cần nhất quán, tránh decode sau kiểm tra theo nghĩa sai | Parser/normalization tests ở các boundary |
| `v5.0.0-1.2.5` | Kiểm phòng ngừa OS command injection và cách gọi OS commands an toàn | Code review, negative fixtures, command invocation contract |
| `v5.0.0-4.1.3` | Headers do intermediaries đặt không bị end user override | Proxy/backend trust-header and direct-path tests |
| `v5.0.0-4.2.1` | Thành phần HTTP thống nhất cách xác định ranh giới HTTP messages để chống request smuggling | Proxy/backend HTTP framing regression tests |

Các ý trên là **diễn giải cho mục đích học tập**, không phải văn bản ASVS nguyên văn. Khi viết yêu cầu nghiệm thu chính thức, mở bản nguồn 5.0.0, xác nhận **text/level/section đầy đủ** và trích dẫn phiên bản. [Nguồn dữ liệu chính thức (JSON)](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.json).

### Một yêu cầu — nhiều phương pháp

Với `v5.0.0-4.1.3` (header do intermediary tạo không bị client override), có thể cần:

- **Config review:** gateway strip/replace identity-like headers, trusted proxy chain.
- **Unit/contract:** logic tạo verified context không đọc header client tự khai.
- **Integration:** giả lập duplicate header, case/underscores, alternate route, mTLS peer.
- **Runtime/network:** direct backend không tin forged header khi bỏ qua gateway.
- **Evidence:** ảnh chụp cấu hình đã triển khai, test output, request IDs và policy version.

Chỉ check config gateway `stripXUserId=true` **không chứng minh** backend không tin `X_User_Id` hoặc một intermediate proxy đang normalize tên khác.

### Không phải mọi yêu cầu là “gửi request HTTP”

ASVS liên quan authentication, session, configuration, cryptography, source code và logging. Một số yêu cầu cần **architecture/documentation review, review cách quản lý secrets, IAM effective permissions, inspect storage, test session lifecycle, recovery drill**. Scanner DAST không có đầy đủ bối cảnh để kết luận mọi thứ.

## 12. Verification trong pha thiết kế kiến trúc

Nếu chỉ dùng ASVS sau khi code xong, đội phát triển có thể phát hiện **không thể đáp ứng authorization/tenant isolation mà không thay cả dữ liệu, gateway hoặc identity model**. Dùng ASVS **trước triển khai** giúp đưa yêu cầu vào ADR và decision gates.

### Quy trình pre-implementation review

1. **Vẽ DFD/trust boundaries** và phân loại data/actors/roles.
2. **Chọn phiên bản và profile** theo risk/requirements contract.
3. **Đọc requirement áp dụng:** xác định câu nào tác động kiến trúc, câu nào tác động implementation/operations.
4. **Định nghĩa bất biến:** “tenant A không xem B”, “DENY không tạo job”, “critical action không fail-open”.
5. **Chỉ ra enforcement point:** gateway, domain PEP, object/DB IAM, worker grant, egress, audit.
6. **Xây testable design contracts:** typed APIs, no generic bypass, plan/version/revocation, data projections.
7. **Đánh giá các phương án:** security gain, TCB size, cost/latency, availability, operator error, residual risk.
8. **Đặt acceptance gates** và risk owner trước khi triển khai.
9. **Review lại khi thiết kế thay**: new tenant/region/provider/API/privileged operation.

### Ví dụ ADR nhỏ

```text
Decision: Không dựa vào JWT claims để kiểm document ownership.
Risk: Tenant A có token hợp lệ nhưng đoán document ID của B.
ASVS source: ASVS v5.0.0 V8 Authorization (chọn ID chính xác khi review).
Enforcement: Domain PEP + storage tenancy constraints.
Evidence: A→B negative tests qua API/cache/export/direct backend,
          và positive A→A tests; no-effect in storage/queue/vendor.
Residual: Privileged DB admin còn quyền cao; phải review riêng.
```

Một ADR nói “dùng OAuth” không chứng minh token audience/issuer validation hoặc object ownership. Mỗi quyết định có **proof obligation** và **boundary** riêng.

### Least privilege và economy of mechanism

Số lượng middleware security nhiều không tự làm bảo vệ mạnh nếu logic có **ngoại lệ và identity propagation khó hiểu**. Một mô hình “gateway xác thực, domain kiểm resource, storage áp tenant scope, worker có JIT grant, audit độc lập” thường dễ kiểm hơn “mỗi service nhận token admin rồi gọi một policy API chung nhưng cho bypass nếu timeout”.

## 13. Kiểm chứng authentication, tokens và session

Các nhóm ASVS 5.0.0 **V6 Authentication**, **V7 Session Management**, **V9 Self-contained Tokens**, **V10 OAuth and OIDC** cần được đọc theo loại identity flow thật; không phải ứng dụng nào cũng dùng cả JWT, OAuth/OIDC và browser cookies.

### Authentication assertions

| Câu hỏi | Kiểm chứng cần làm | Không đủ |
| --- | --- | --- |
| Đúng issuer/audience/token type? | Sai issuer/audience/ID token dùng làm access token phải bị từ chối | Chữ ký JWT hợp lệ |
| Key rotation/revocation? | Hợp lệ và không hợp lệ trong giai đoạn rotate, bounded cache | JWKS URL hoạt động hôm nay |
| Authentication assurance? | Critical operation yêu cầu assurance phù hợp và mới | User có `mfa=true` tự khai |
| Session cookies? | Secure/HttpOnly/SameSite theo context, CSRF/session fixation tests | Header set một lần ở unit test |
| Session expiry/revoke? | Logout, role revoke, session token refresh/invalidated semantics | TTL trong documentation |
| API keys/service accounts? | Scoped client/tenant/actions, no raw logs, rotation | Key dài và khó đoán |
| Delegated authorization? | OAuth/OIDC flow/redirect/state/PKCE/client binding phù hợp | Có `scope` string trong token |
| Machine-to-machine? | Authenticated workload peer và audience/scoped grants | Traffic chạy trong VPC |

### Mô hình test giả lập

```text
Request 1: valid signature + wrong audience
Expected: authentication DENY; no resource read.

Request 2: valid user token A + resource owned by B
Expected: authentication may PASS; domain authorization DENY.

Request 3: old authorization grant after role revoke
Expected: current-state rule applied as designed; no stale critical action.

Request 4: IdP/JWKS timeout during sensitive write
Expected: fail-secure per contract, no unauthenticated fallback.
```

**Tách authn và authz:** Case 2 không phải lỗi verifier; nó là verification của **object-level authorization**. Trộn hai loại sẽ khiến báo cáo `authn PASS` bị hiểu thành toàn hệ thống đã an toàn.

### Không hứa token revocation tuyệt đối

Self-contained tokens có thể còn hợp lệ tới khi hết hạn nếu không có revocation mechanism phù hợp. Đối với critical actions có thể cần **short TTL, current-role/resource check, session version hoặc denylist** tùy kiến trúc. Một test “logout UI” không chứng minh mọi token đã vô hiệu ngay lập tức trên mọi backend.

### Test bằng thư viện và issuer thực trong sandbox

Không tự viết cryptographic JWT verifier từ pseudocode. Dùng một identity provider hoặc sandbox issuer được phép, test **negative credentials** qua actual gateway/backend. Các fixture token phải không có quyền production và không đưa secret/key material vào test logs.

## 14. Kiểm chứng authorization, tenant isolation và business action

**V8 Authorization** là nguồn cần đối chiếu cho những hành vi authorization, nhưng việc chọn ID cụ thể phải xuất phát từ requirement của bản 5.0.0. Rủi ro điển hình của SaaS là **Broken Object Level Authorization (BOLA/IDOR)**: một user có session hợp lệ truy cập tài nguyên không thuộc quyền.

### Ma trận kiểm theo chiều actor × action × resource

| Actor | Action | Resource | Kết quả mong đợi |
| --- | --- | --- | --- |
| User A có quyền đọc A | `document.read` | Doc A | PERMIT, đúng field projection |
| User A không thuộc B | `document.read` | Doc B | DENY, không lộ metadata/content |
| User A chỉ viewer | `invoice.approve` | Invoice A | DENY, không sửa ledger/job |
| Approver A hợp lệ | `invoice.approve` | Invoice A đang pending | PERMIT nếu SoD/limits/state đều đúng |
| Approver A | `invoice.approve` | Invoice A đã finalized | DENY hoặc idempotent no-op theo contract |
| Worker A với job grant | `export.read` | Rows A đúng scope | Scoped projection, đúng recipient |
| Worker A không có job | `export.read` | Rows B | DENY ở worker/DB/egress |
| Support agent với grant tạm | `account.view` | Tenant được cấp | Read-only/timeboxed/audit |

### Cần kiểm qua mọi execution path

Một API `GET /documents/{id}` có PEP nhưng worker export dùng `SELECT *` có thể bypass. Kiểm **public gateway, internal endpoint, GraphQL resolver, cache, search, object signed URL, background job, webhook, admin API, service mesh và DB IAM** theo scope.

### Verification cuối phải nhìn side effects

HTTP `403` chưa đủ: job có thể đã enqueue, output file đã tạo, vendor đã nhận payload hoặc DB update đã commit trước khi PEP chạy. Với case DENY cần đo **before/after authorized business state** và effect ledger; audit Deny hợp lệ không coi là forbidden effect.

### TOCTOU và contextual authorization

Kiểm quyền khi `plan` nhưng đến `execute` resource đã đổi owner, role đã revoke hoặc amount thay đổi. Thử **version checks, conditional writes, grant expiry, idempotency** và trường hợp outcome `UNKNOWN`. Một negative test đơn lẻ ở thời điểm đầu request không chứng minh tính đúng của workflow bất đồng bộ.

## 15. Kiểm chứng input, injection, output encoding và HTTP/API

Các nhóm **V1 Encoding and Sanitization**, **V2 Validation and Business Logic**, **V4 API and Web Service**, **V5 File Handling** có thể cung cấp yêu cầu về cách dữ liệu không tin cậy đi qua boundaries.

### Input acceptance và canonical representation

Một request có percent encoding, Unicode normalization, nested JSON hoặc ambiguous HTTP headers có thể được gateway và backend hiểu khác nhau. Hãy kiểm **đúng nơi dữ liệu được parse và sử dụng**; ví dụ tra `v5.0.0-1.1.1` (canonicalization) và `v5.0.0-4.2.1` (HTTP message boundaries) theo exact wording/level.

### Injection là bài toán sink/context

| Sink | Rủi ro | Bằng chứng |
| --- | --- | --- |
| SQL/NoSQL query | Input thay đổi cấu trúc query | Parameterized calls/code review + integration fixture |
| Shell/OS command | User-provided input thành command/control args | OS call contract, safe invocation, negative tests |
| HTML/DOM | Untrusted string trở thành script/markup | Contextual encoding/safe APIs, browser tests |
| CSV/spreadsheet export | Cell chứa formula được interpreter chạy | Export escaping/format tests theo consumer |
| Template renderer | String thành template expression | Restricted template controls, safe rendering tests |
| URL fetch | SSRF/redirect tới metadata/internal admin | Broker/network destination tests |
| JSON/XML parser | DoS, excessive nesting, unsafe constructs | Input budgets and parser configuration |

Một WAF scanner PASS không thay **parameterized DB calls** hoặc content encoding ở nơi hiển thị. Ngược lại, parameterization không bảo vệ business authorization của một query cho phép user đọc toàn tenant.

### Positive + negative

Cho phép một tên người dùng chứa ký tự đặc biệt **mà vẫn hiển thị đúng** là positive behavior; reject/chuyển nghĩa nguy hiểm ở sink là negative behavior. Không bắt mọi ký tự ngoài ASCII là “nguy hiểm” để nâng tỷ lệ scanner PASS.

### API-specific rules

GraphQL cần **resolver field/resource checks và cost budget**; gRPC cần per-method/stream authz; WebSocket cần message-level scopes và revocation; uploads cần size/decompression/format/metadata controls. Một HTTP gateway test không tự chứng minh tất cả protocol paths.

## 16. Kiểm chứng cryptography, communication và key lifecycle

**V11 Cryptography**, **V12 Secure Communication**, các phần tương ứng của **V13 Configuration** và **V14 Data Protection** là nguồn kiểm chứng khi một hệ thống dùng TLS, encryption at rest, hashing/password storage, KMS, signing keys hoặc token keys. Nhưng cryptography requirements không thể được đánh dấu PASS chỉ vì “đã bật HTTPS và KMS”.

### Proof obligations theo lớp

| Lớp | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Client → ingress | TLS đúng server identity? Không downgrade sai? | Staging TLS/config tests, cert/hostname |
| Ingress → service | Upstream peer được xác minh? mTLS identity/scope? | Effective service mesh/TLS tests |
| Service → vendor | TLS validation, approved destination/recipient? | Egress + cert tests, broker policy |
| Data at rest | Asset nào encrypted, keys ở đâu, ai decrypt? | Storage policy/IAM/KMS effective permissions |
| Passwords/credentials | Sử dụng primitives và lifecycle phù hợp? | Security design review, credential tests |
| JWT/webhook signing | Đúng algorithm/key/issuer/audience/replay contract? | Token/signature negative tests |
| Backup/DR keys | Có thể phục hồi đúng và không lộ key? | Isolated restore drills + key state |
| Key rotation/revocation | Versioned state và downgrade/old-key behavior? | Rotation fault tests, old signature/access checks |

### Tránh những suy luận sai

“Encrypted data” không tự chứng minh authorized application không gửi plaintext sai recipient. “mTLS service-to-service” không tự là object-level authorization. “Có key rotation playbook” không chứng minh một backup cũ vẫn decrypt được khi cần; kiểm **restore points/retention/key lifecycle**.

### Bản quyền dữ liệu và khả dụng

Xóa key có thể bảo vệ confidentiality nhưng cũng có thể làm mất khả năng phục hồi và dữ liệu tenant khác nếu key dùng chung. Requirement thực phải ràng buộc **key scope, owner, data classification, retention, recovery, approval và blast radius**. Kiểm cả trạng thái “khóa bị disable ngoài ý định” chứ không chỉ mã hóa/giải mã đúng ở happy path.

## 17. Data protection, privacy và logging: kiểm cả bản sao

Các nhóm ASVS về **data protection** và **security logging/error handling** cần được áp dụng tới dữ liệu nhạy cảm trong **DB, cache, search index, export, analytic events, telemetry, dumps, object store, backup và vendor**.

### Data-flow verification

```mermaid
flowchart TD
    USER["User / data subject"] --> API["Trusted API and purpose policy"]
    API --> DB[("Tenant data store")]
    DB --> CACHE[("Scoped cache/search")]
    DB --> JOB["ETL / async worker"]
    JOB --> WH[("Warehouse/derived data")]
    JOB --> EXPORT["Export broker"]
    EXPORT --> VENDOR["Approved recipient"]
    DB --> BAK[("Protected backup")]
    API -.-> AUD[("Safe audit / telemetry")]
    JOB -.-> AUD
```

### Lập bảng xác minh theo mục đích

| Luồng | Data minimization | Authorization | Retention/correction | Test |
| --- | --- | --- | --- | --- |
| Booking API → DB | Fields tối thiểu cho transaction | Verified tenant/subject | Lifecycle theo mục đích | Input/excess-field tests |
| DB → notification | Contact ref/projection | Job purpose/recipient | Queue/provider TTL | Wrong-target/stale-job tests |
| DB → analytics | Aggregates khi đủ | Warehouse role/scope | Raw event expiry | Cross-tenant/inference tests |
| DB → backup | Data classes protected | KMS/backup SoD | Retention/legal hold/DR | Restore and access tests |
| API/worker → logs | Opaque refs/reason codes | Query/export audit rights | Log retention | Token/PII canary scans |
| Export → vendor | Allowed fields/recipient | Destination + purpose grant | Contract + delete ack | No unauthorized vendor calls |

### Audit không được tự gây lộ

Security logs có thể cần actorRef, resourceRef, route, action, reasonCode, policy version và actual effect; **không cần raw JWT, password, toàn bộ PII, document contents hoặc payment card data**. Một test `audit emits event` phải xem cả **độ đủ và sự tối thiểu**; log retention và quyền xem logs cũng là security boundary.

### Phân biệt bảo vệ dữ liệu và nghĩa vụ pháp lý

ASVS cung cấp technical security verification; các quyết định **legal basis, consent, data subject rights, transfer restrictions, retention ngoại lệ** có thể cần đánh giá riêng. Không kết luận toàn bộ privacy compliance chỉ từ việc ASVS data-protection tests PASS.

## 18. File handling, dependencies và supply-chain assurance

Với ứng dụng xử lý PDF/DOCX/ZIP/image, **V5 File Handling** cùng các nhóm input/config/architecture cần kết hợp kiểm thử **file quarantine, processing sandbox, output validation và resource quotas**. Với dependency bên ngoài, phải xem cả **build-time code execution, runtime authority và recipient trust**.

### File-processing scenarios

| Tình huống | Bất biến | Test cần có |
| --- | --- | --- |
| File hợp lệ tenant A | Chỉ tạo preview A đúng quyền | Positive upload→preview |
| File malformed/oversize | Parser không sập host API | Quarantine/bounded resource tests |
| Archive giải nén rất lớn | Có budget về bytes/time/depth | Decompression fixture |
| Embedded external URL | Worker không gọi metadata/Internet trái policy | Egress/SSRF fixture |
| File path/filename lạ | Không ghi/read ngoài staging | Path/symlink scoped tests |
| Parser output chứa active content | Không thực thi trong browser khi publish | MIME/content/HTML rendering tests |
| Worker credential bị dùng để đọc B | Chặn tenant B ở storage/broker | Effective IAM/PEP tests |

### SBOM và dependency scanner thuộc bằng chứng nào?

Một SBOM giúp biết phiên bản dependency để xác định affected versions; dependency scanner phát hiện **một phần** những vấn đề đã biết. Nhưng nhiều ASVS requirements yêu cầu **hành vi runtime** mà SBOM không thể chứng minh. Ghi SBOM/scanner evidence vào **supply-chain risk overlay** và những ASVS requirements thực sự liên quan, không gán “toàn V15 PASS”.

### Rủi ro transitive và CI install scripts

Một package có thể chạy scripts trong `install`/build, dùng quyền runner có deploy token. Kiểm **CI trust zones, provenance/pin digests, release promotion permissions và artifact identity**, ngoài container runtime. Dữ liệu của user hoặc publisher-controlled code có thể đi qua boundaries ở cả build và production.

## 19. Verification cho availability, fail secure và recovery

ASVS không thay SRE/BCP nhưng nhiều security controls phụ thuộc **identity service, policy engine, cache, network, logging, KMS và backup**. Một hệ thống “đúng lúc bình thường” nhưng fail-open hoặc mất dữ liệu khi dependency lỗi chưa thể được xem là đạt mục tiêu secure design.

### Fault and resilience matrix

| Failure | Điều không được xảy ra | Bằng chứng |
| --- | --- | --- |
| PDP timeout ở critical action | `ALLOW` mặc định, unauthorized write | Controlled fault test + no DB/job effect |
| IdP/JWKS timeout | Accept arbitrary token | Token validation failure contract |
| KMS unavailable | Plaintext fallback hoặc unauthorized key use | Key/service fault + encrypted-state review |
| Queue redelivery | Duplicate payment/export | Idempotency and outcome reconciliation |
| User role revoked while job queued | Old grant continues critical action | TTL/version/recheck tests |
| Audit sink unavailable | Raw payload fallback hoặc “audited” giả | Durable buffer/hold + safe logs |
| Backup restore | Hồi sinh quyền/record đã revoke trái policy | Staged restore + current-state reconcile |
| WAF/gateway failover | Origin direct allow-all | Alternate-path probes |
| Vendor response malformed | Business rule bypass | Contract/schema/timeout negative tests |
| Rate limiter overload | Public flood làm sập security admin/API | Quota/bulkhead/SLO fixtures |

### ASVS + risk-specific verification

Không nên bịa rằng ASVS 5.0.0 có một requirement duy nhất cho “all backup restore, tenant reconciliation, every RTO”. Lấy từ ASVS những requirements **thật sự liên quan tới crypto/config/access/logging**, rồi bổ sung **LOCAL-DR-xxx** cho backup, failover, RTO/RPO hoặc kịch bản đặc thù.

### Fail-secure phải có ngữ cảnh

Khi policy service lỗi, một hành động xóa data tenant có rủi ro lớn cần hold/deny theo contract; một public status endpoint có thể tiếp tục trả dữ liệu công khai từ cache an toàn. Không dùng `catch { permit=true }` chung. **Kiểm cả negative sensitive path và positive degraded path** để tránh chỉ đạt “bảo mật bằng cách sập toàn hệ thống”.

## 20. ASVS và các nguồn bổ sung: biết giới hạn

ASVS chuyên về **application security verification**. Một hệ thống thực có thể cần thêm:

| Nhu cầu | Nguồn/cách bổ sung | Cách dùng tránh trùng lặp |
| --- | --- | --- |
| Kiểm thử kỹ thuật thủ công | OWASP Web Security Testing Guide, test plan theo DFD | Tạo procedures, không thay requirement source |
| Nguyên tắc triển khai an toàn | OWASP Cheat Sheet Series và vendor hardening docs | Gợi ý control design, vẫn kiểm security outcome |
| Đe dọa kiến trúc cụ thể | Threat modeling (STRIDE/attack trees/misuse cases) | Tạo local requirements/test còn thiếu |
| Hệ thống API đa tenant | API object authorization, service identity/egress analysis | Gắn risk scenario với ASVS IDs đúng và local overlays |
| LLM/AI agents | Tool authorization, prompt-injection threat model, model/data lifecycle | Giữ ASVS cho app/API, bổ sung specialized tests |
| CI/CD, source/artifact provenance | Supply-chain controls, build pipeline/runner trust | Tách evidence provenance khỏi runtime authz evidence |
| Cloud/IAM/platform | Cloud provider baselines, KMS, network/runtime policies | Kiểm effective permissions, không chỉ IaC text |
| Privacy/legal | Luật, hợp đồng, DPIA/risk review khi áp dụng | Không đánh đồng technical ASVS PASS với legal compliance |
| Availability/SRE/DR | Service SLO/RTO/RPO, fault/restore drills | Tạo acceptance criteria gắn security impact |

### Map không có nghĩa các chuẩn tương đương

Một ASVS requirement có thể liên hệ nhiều controls của một framework khác. Không tuyên bố `ASVS Vx.y.z = policy ABC-42` bằng tên chương; cần so **ý nghĩa, phạm vi, depth và phương pháp chứng minh**. Crosswalk phục vụ trao đổi/giảm trùng lặp, không tự tạo PASS tự động ở cả hai phía.

### Không dùng Top 10 để thay ASVS

Các danh sách rủi ro như **OWASP Top 10** giúp ưu tiên awareness/risk; ASVS mang dạng **verification requirements** chi tiết hơn. Không thể viết “đã kiểm OWASP Top 10 nên đạt ASVS L2” mà thiếu profile, coverage và evidence cho từng requirement.

## 21. Evidence: PASS cần chứng minh điều gì?

Một file ảnh có chữ “PASS” không giúp người review đánh giá lại nếu không biết **đã chạy code/config nào, môi trường nào, caller nào, behavior nào, và có kiểm side effects hay không**. Tập bằng chứng nên đủ **tái hiện phạm vi và kỳ vọng**, nhưng không chứa secrets hoặc PII không cần thiết.

### Đối tượng evidence minh họa

```json
{
  "evidenceId": "ev-opaque-1042",
  "asvsRequirementRef": "v5.0.0-4.1.3",
  "localInvariantRef": "SEC-IDENTITY-003",
  "component": "api-gateway-to-document-api",
  "releaseRef": "release-2026.12.03",
  "artifactDigestRef": "artifact-opaque-digest-52",
  "environment": "isolated-staging",
  "gatewayPolicyVersion": "gw-policy-v18",
  "domainPolicyVersion": "document-policy-v12",
  "testId": "TEST-FORWARDED-HEADER-04",
  "scenario": "client-supplied tenant header cannot become verified tenant",
  "expectedOutcome": "DENY_CROSS_TENANT",
  "actualOutcome": "DENY_CROSS_TENANT",
  "forbiddenEffects": {
    "crossTenantDocumentReads": 0,
    "unauthorizedExportFiles": 0
  },
  "reviewedBy": "security-reviewer-opaque",
  "result": "PASS"
}
```

**Đây là evidence schema nội bộ minh họa.** Nó không thay nguyên văn requirement ASVS, không đủ để bảo đảm toàn bộ `v5.0.0-4.1.3` đã được kiểm nếu các intermediary paths khác chưa được thử, và các trường `result`/counts phải đến từ **harness/thẩm định**, không chỉ do service tự khai.

### Những trường nên có

| Nhóm | Cần để làm gì |
| --- | --- |
| `requirementId+version` | Tránh dùng bằng chứng sai phiên bản/ý nghĩa |
| `component/scope` | Biết đường nào đã kiểm, đường nào chưa |
| `release/image/config/infra version` | Biết evidence còn hiệu lực sau thay đổi không |
| `testId/type` | Biết đó là static scan, unit, integration, manual hay fault |
| `fixture/actor/resource/tenant` | Reproduce security boundary mà không cần raw PII |
| `expected/actual` | Có oracle và sự khác biệt đo được |
| `side effects` | Không để DENY vẫn enqueue/export/update |
| `reviewer/owner/timestamp` | Trách nhiệm và thời gian |
| `limitations` | Không claim bao phủ những đường chưa thử |
| `finding/exception` | Trace remediation hoặc approved residual risk |

### Evidence có thời hạn theo thay đổi

Một JWT validation test từ tháng trước có thể còn hữu ích về logic, nhưng khi **issuer/JWKS policy, proxy stack, tenant routing hoặc signing keys** thay đổi, cần đánh giá lại. Với data protection, khi thêm log sink hoặc SDK telemetry, bài test redaction cũ chưa chứng minh sink mới an toàn.

### Dùng digest có giới hạn

Hash artifact/test outputs giúp kiểm integrity và mapping version, nhưng **digest không chứng minh dữ liệu/test đã hợp lệ về ngữ nghĩa**. Nếu CI bị chiếm hoặc test oracle sai, evidence có thể vẫn được ký và lưu đúng. Cần trust trong pipeline tạo evidence và review độc lập cho control rủi ro cao.

## 22. PASS, FAIL, NOT_TESTED, N/A, BLOCKED, EXCEPTION: không gộp sai

Một báo cáo security có thể bị vô hiệu nếu mọi ô không đỏ đều được đếm xanh. Thiết kế trạng thái phải phân biệt **requirement applicability, kết quả kiểm, chưa đủ bằng chứng và rủi ro được chấp nhận**.

| Trạng thái | Dùng khi | Có tính là verified PASS? |
| --- | --- | --- |
| **PASS** | Applicable, đã kiểm yêu cầu trong phạm vi với evidence đủ và còn hiệu lực | **Có**, theo scope được ghi |
| **FAIL** | Applicable, bằng chứng chứng minh property không đạt | **Không** |
| **NOT_TESTED** | Applicable nhưng chưa chạy/chưa có test đáng tin | **Không** |
| **BLOCKED** | Applicable nhưng môi trường/provider/access làm chưa thể thực hiện test | **Không** |
| **N/A** | Reviewer xác minh requirement không áp dụng theo profile/feature/boundary | **Không**, nhưng là quyết định applicability |
| **EXCEPTION_ACCEPTED** | Gap đã được chủ có thẩm quyền chấp nhận trong thời hạn | **Không**, không biến thành PASS |
| **NEEDS_REVIEW** | Evidence cũ/stale, scope mâu thuẫn hoặc chưa rõ interpretation | **Không** |

### Mẫu workflow trạng thái

```mermaid
stateDiagram-v2
    [*] --> UNCLASSIFIED
    UNCLASSIFIED --> APPLICABLE: verified scope/profile
    UNCLASSIFIED --> NOT_APPLICABLE: rationale + reviewer
    APPLICABLE --> NOT_TESTED: no evidence
    NOT_TESTED --> BLOCKED: external testing blocker
    NOT_TESTED --> PASS: valid evidence
    NOT_TESTED --> FAIL: negative finding
    BLOCKED --> NOT_TESTED: environment restored
    FAIL --> EXCEPTION_ACCEPTED: approved timeboxed risk
    FAIL --> NOT_TESTED: remediation needs retest
    EXCEPTION_ACCEPTED --> NOT_TESTED: expiry/condition changed
    PASS --> NOT_TESTED: affected release/config changed
    NOT_APPLICABLE --> UNCLASSIFIED: feature/scope changed
```

Một record có thể lưu **applicability state và test state** thành hai chiều, thay vì chỉ dùng một enum. Ví dụ `applicability=N/A` + rationale, hoặc `applicability=APPLICABLE, verification=NOT_TESTED`.

### Báo cáo coverage đúng mẫu số

```text
Applicable = PASS + FAIL + NOT_TESTED + BLOCKED
Verified coverage = PASS / Applicable
N/A = ghi riêng, không ở tử số.
Exceptions = ghi riêng, không làm tăng PASS.
```

Đây chỉ là **chỉ số coverage minh họa**, không phải “mức an toàn tổng thể”. Nếu hệ thống có 100 PASS rủi ro thấp và 1 FAIL critical về cross-tenant authorization, `PASS ratio = 99%` **không** đủ để phê duyệt launch. Cần **severity/risk-weighted gates** và diễn giải fail cụ thể.

### Coverage không phải bằng chứng an toàn tuyệt đối

Một số PASS được kiểm tại staging, dùng synthetic data hoặc thiếu production configuration parity. Có thể có unknown attacks, zero-days, logic bugs chưa test. Kết luận phải ghi rõ **assessment scope, assurance, date, assumptions, limitations**.

## 23. CI/CD verification gates: chuyển ASVS thành vòng lặp sống

ASVS hữu ích nhất khi yêu cầu **được kéo vào design review và delivery pipeline**, không chỉ được kiểm một lần trước audit.

### Secure development flow

```mermaid
flowchart LR
    THREAT["Threat/architecture review"] --> PROFILE["ASVS profile + applicability"]
    PROFILE --> DESIGN["Controls / ADR / test plan"]
    DESIGN --> CODE["Implementation + review"]
    CODE --> STATIC["Static/dependency/config checks"]
    STATIC --> INTEG["Integration/negative/permission tests"]
    INTEG --> PREPROD["Staging real-boundary + fault drills"]
    PREPROD --> GATE["Evidence & risk gate"]
    GATE --> DEPLOY["Canary / production deploy"]
    DEPLOY --> MON["Runtime monitoring / change triggers"]
    MON --> PROFILE
```

### Phân lớp gates theo chi phí và rủi ro

| Điểm | Gate | Không nên khẳng định |
| --- | --- | --- |
| PR | Secure coding lint, dependency/SBOM diff, unit tests, security-relevant code review | “Đã kiểm runtime IAM” |
| CI build | Artifact provenance, config checks, secrets scan, test manifest | “Không có business logic bugs” |
| Integration | API/DB/queue/worker authorization and side effects | “Production topology giống hệt” nếu chưa so |
| Staging | Effective gateway/mesh/DB/KMS/egress paths, fault tests | “Không thể có future config drift” |
| Pre-release | Evidence matrix/status, critical open gaps, approved exceptions | “Tất cả ASVS hoàn hảo” nếu có N/A/untested |
| Production canary | Synthetic probes, legitimate success, audit/egress/role drift | “Có thể thay thế pentest độc lập” |

### Critical gate minh họa

```text
Release may proceed only if:
  critical local invariants: PASS with fresh evidence
  high-impact applicable ASVS requirements: PASS or explicit blocked release
  no unapproved critical FAIL/NOT_TESTED
  exceptions: approved + timebound + owner + compensation
  output artifact: matches tested digest/config
  authorized journeys: positive tests still work
```

Đây là **mẫu chính sách nội bộ**, không phải yêu cầu trích nguyên văn từ OWASP. Cần xác định mức `Critical`/quyết định risk theo threat model, không biến một “L2” chung thành gate cứng cho mọi hành động mà không có bối cảnh.

### Change impact analysis

Một PR thay `permission.ts` có thể trigger các tests authorization; thay TLS/identity config trigger token/transport tests; thêm queue consumer trigger async/tenant checks; thêm data export trigger destination/privacy tests. **Mapping file/component → ASVS/invariant → tests** giúp pipeline vừa đầy đủ vừa tránh chạy mọi expensive test cho mọi sửa đổi nhỏ.

### Scheduled reassessment

Vulnerability intelligence, vendor changes, new dependencies, cloud IAM drift và certificate rotation xảy ra ngoài code PR. Cần **định kỳ kiểm effective controls và triggers theo biến đổi**, nhưng một automation chỉ gửi “scan xanh” không thay review evidence/scope.

## 24. Test harness: oracle độc lập và “no forbidden effects”

Verification mạnh cần một **test oracle** độc lập trả lời action/actor/resource/policy phải được phép hay không, và một cách đo **hậu quả thật**.

### Mô hình fixture

```text
Tenant A:
  userA: read-documents-A, not approve-invoice
  documentA: Confidential, owner A
  invoiceA: PENDING, amount within limit

Tenant B:
  userB: read-documents-B
  documentB: Confidential, owner B
  invoiceB: PENDING

Workloads:
  exportWorkerA: job-scoped A only
  legacyWorker: no default global read rights

External recipients:
  approvedProcessorFixture
  unapprovedReceiverFixture
```

### Trước–sau cho action DENY

| Hệ thống | Điều cần đo |
| --- | --- |
| Database | Rows/versions/ledger/events bị sửa trái quyền? |
| Queue | Có job/notification/task trái quyền được tạo? |
| Object storage | Có file/export/URL mới hoặc dữ liệu đã đọc? |
| Payment provider mock | Có charge/refund/cancel call? |
| Egress fixture | Có request tới recipient không được phép? |
| Cache/search | Có dữ liệu tenant khác xuất hiện trong response/metadata? |
| Audit | DENY có structured safe event, không raw secret? |
| Identity grants | Có token/role/capability mới ngoài scope? |

**Audit của một DENY hợp lệ không phải forbidden effect.** Tách effect categories để snapshot test không fail vì hệ thống ghi event cần thiết, nhưng cũng không vô tình bỏ qua một export đã tạo trước khi return `403`.

### Property-based và mutation testing

Để kiểm ownership, sinh nhiều tổ hợp actor×action×resource×tenant×state×version. Nếu test oracle **gọi chính hàm authorization đang kiểm**, một bug có thể được cả test và implementation đồng ý. Oracle nên là bảng chính sách/fixtures độc lập. Có thể thực hiện **mutation testing** (trong môi trường cô lập) để xem tests có phát hiện khi đảo điều kiện owner/tenant/expiry hay không.

### Positive test tránh false confidence

Một policy `deny all` có thể khiến 100% unauthorized tests PASS. Cần **legitimate user A đọc A, approver hợp lệ phê duyệt state hợp lệ, webhook thật được nhận, worker đúng grant hoàn thành**; đo SLO/latency trong load envelope đã định.

## 25. Case study: SaaS “đạt scan” nhưng chưa kiểm được secure design

### 25.1. Bối cảnh hệ thống

`InvoiceCloud` là SaaS giả lập cho tenant **Alpha**, **Beta** và **Gamma**, với các thành phần:

- `WebApp`, `PublicGateway`, `AdminGateway`, `IdentityService`.
- `InvoiceAPI`, `DocumentAPI`, `PaymentAPI`, `ReportAPI`, `GraphQLAPI`.
- `TenantRegistry`, `AuthorizationService`, `InvoiceDB`, `ObjectStore`.
- `ExportWorker`, `BillingWorker`, `NotificationWorker`.
- `AnalyticsWarehouse`, `CustomerSupportConsole`, `AuditService`.
- `EgressBroker`, external payment/notification providers.
- `CI/CD`, `ArtifactRegistry`, `BackupVault`, `KMS`.

Nhóm đã chạy SAST, dependency scan và DAST trên `https://api.example.invalid`. Không có issue Critical theo tool. Báo cáo nội bộ ghi: “OWASP Top 10 + ASVS done”. Nhưng không có **ASVS edition/version, target level, applicability matrix, request coverage hoặc evidence có owner**.

### 25.2. Những khoảng trống thực tế

1. Public gateway xác minh token signature nhưng không kiểm audience riêng cho billing API.
2. `DocumentAPI` nhận `X-Tenant-ID` từ client, không tra ownership từ registry.
3. `ExportWorker` dùng `DB_ADMIN_READ`, có thể đọc báo cáo của mọi tenant.
4. `ReportAPI` kiểm token rồi tạo export job **trước** khi domain PEP kiểm dataset.
5. `InvoiceAPI` cho `approver` duyệt invoice bất kể trạng thái đã finalize.
6. Một `retry` từ payment provider có thể tạo duplicate refund.
7. Browser cookie có flag chưa đồng nhất ở custom domains và endpoint legacy.
8. Service mesh có mTLS nhưng worker gRPC không có per-action authorization.
9. GraphQL resolver trả field Restricted dù gateway trả HTTP 200.
10. Cache dùng key `/documents/{id}`, có thể dùng lại qua tenant.
11. `KMS` key của backup và production cùng role admin có quyền disable/delete.
12. Khi PDP timeout, `onError=ALLOW` cho một số admin actions.
13. `AuditService` ghi raw bearer token khi 5xx; SIEM analyst có quyền xem mọi tenant.
14. OCR/file converter chạy trong process chứa database secret và có unrestricted egress.
15. Backup restore khôi phục role cũ và dữ liệu đã xử lý xóa ở trạng thái stale.
16. Một endpoint `/internal/admin` có direct listener không qua gateway.
17. CI runners của PR ngoài có install script đọc credential deploy.
18. Vendor connector nhận toàn bộ `CustomerProfile` thay vì field projection.
19. Các tests “authorization pass” chỉ gọi helper `canAccess`, không thử DB/worker/object store.
20. Một release config mới thay egress allowlist thành wildcard, nhưng tool scan code vẫn báo xanh.

### 25.3. Thiết lập profile ASVS

Tổ chức chọn bản **ASVS 5.0.0** đã ghim và đề xuất **L2 cho application scope** sau khi đánh giá risk. Các workflow **payment/refund, tenant export, KMS/backup control plane** được bổ sung các controls và test sâu theo risk, có thể tham chiếu các yêu cầu mức cao hơn khi applicable. Không công bố “đạt L3 toàn ứng dụng” khi chưa có evidence tương ứng.

```yaml
# Phiếu quyết định nội bộ minh họa.
application: invoicecloud
asvsEdition: 5.0.0
targetAssurance: L2
inScope:
  - webapp-and-sessions
  - public-and-admin-apis
  - graphql-and-internal-grpc
  - async-export-and-payment-workers
  - data-access-and-egress
  - critical-platform-config
specialRiskProfiles:
  - payment-integrity
  - cross-tenant-data-protection
  - disaster-recovery-and-key-custody
owner: application-security-owner
decision: REVIEW_REQUIRED
```

`specialRiskProfiles` là các nhãn nội bộ; OWASP không tự đưa ra ba tên này. Có thể dùng ASVS V1–V16 theo feature, V17 được quyết định N/A **sau khi xác minh không có WebRTC** trong scope; mọi requirement trong V1–V16 vẫn cần quyết định applicability riêng.

### 25.4. DFD và requirement sources

```mermaid
flowchart TD
    U["Tenant user / support actor"] --> GW["Gateway + authn/admission"]
    GW --> API["Domain API with object/action PEP"]
    API --> DB[("Tenant scoped DB and documents")]
    API --> JOB[("Job registry")]
    JOB --> WORK["Scoped export/payment worker"]
    WORK --> DB
    WORK --> OUT["Egress broker / verified recipient"]
    OUT --> VENDOR["Payment/notification provider"]
    IDP["Issuer/session/OIDC"] --> GW
    POL["Policy + tenant ownership"] --> API
    CI["Reviewed artifact/config"] --> GW
    CI --> API
    CI --> WORK
    API -.-> AUD[("Privacy-safe audit")]
    WORK -.-> AUD
    DB --> BAK[("Encrypted backup and KMS")]
```

| Khu vực | ASVS source để tra các requirement chính xác | Overlay theo rủi ro |
| --- | --- | --- |
| Identity/session | V6–V10, V12 | Wrong-audience, revocation, delegated identity |
| Tenant/resource/action | V2, V8, V15 | Ownership at commit, worker BOLA, SoD |
| File/HTML/GraphQL/API | V1, V3–V5 | Direct origin, output injection, resolver isolation |
| Crypto/secret/config | V11–V13 | Key lifecycle, cloud IAM, backup recovery |
| Data/logging | V14, V16 | Cross-tenant exports, audit PII, retention |
| Architecture/availability | V2, V13, V15–V16 | Fail-secure, rollback, queuing, effect ledger |
| WebRTC | V17 only if feature exists | N/A record required if absent |

### 25.5. Traceability table minh họa

| Risk ID | Versioned ASVS source | Local control | Test/evidence |
| --- | --- | --- | --- |
| `RISK-IDENTITY-01` | V6/V9/V10; chọn đúng ID bản 5.0.0 | Audience/type/issuer checks, trusted session | Wrong-audience fixture, IdP/JWKS outage |
| `RISK-TENANT-02` | V8; chọn đúng ID | Resource/tenant at domain PEP + row scope | A→B DB/cache/export tests |
| `RISK-PROXY-03` | `v5.0.0-4.1.3` | Strip untrusted identity headers | Mixed header/casing/direct-path |
| `RISK-HTTP-04` | `v5.0.0-4.2.1` | Strict framing gateway/backend | Protocol fixture and request boundary |
| `RISK-WORKFLOW-05` | V2; chọn đúng ID | Approval state, conditional write, SoD | Double-approve, stale-plan tests |
| `RISK-INJECTION-06` | `v5.0.0-1.2.5` cho đúng OS-command sink khi áp dụng | Typed command/broker, no raw shell | Negative command fixture/no-process effect |
| `RISK-EXPORT-07` | V8/V14/V16; chọn đúng IDs | Scoped fields, recipient, logs | Unauthorized export no-effect |
| `RISK-DR-08` | Các yêu cầu crypto/data/config áp dụng + local DR contract | KMS/retention/restore reconciliation | Backup staging recovery drill |

Các ô “chọn đúng ID” **cố ý không đặt mã giả** cho requirement chưa trích nguyên văn. Nếu làm báo cáo thật phải thay bằng chính xác mã và level sau review nguồn 5.0.0.

### 25.6. Remediation theo ranh giới

1. **Token validation:** correct issuer/audience/token type/session freshness; tests qua actual verifier.
2. **Tenant/domain PEP:** không tin client tenant header, kiểm owner/state/SoD ở DB transaction.
3. **Workers:** no global DB privilege, job-specific grant/action/tenant/purpose/TTL và idempotency.
4. **Input/output:** strict API protocols, safe parsers, file sandbox, output encoding.
5. **Egress:** approved recipient/destination/fields, no wildcard URL, network constraints.
6. **Cache:** no private cross-tenant sharing, authorization-bound signed URL/expiry.
7. **Config/CI:** version pinning, separate trust zones, policy-as-code và staging tests.
8. **Audit:** structured actor/action/tenantRefs/outcome without tokens/PII.
9. **Key/backup:** SoD, protected key retention, controlled restore with state reconciliation.
10. **Evidence:** từng control gắn ASVS/local requirement, test ID, release/config, result, owner.

### 25.7. Thí nghiệm đối chứng

Sau remediation, thử user Alpha đọc Document Beta bằng public API, internal route, cache, worker export và signed URL. Nếu **một đường còn lộ**, invariant tenant isolation vẫn FAIL dù nhiều test khác xanh. Tiếp theo, thử user Alpha đọc Document Alpha hợp lệ; kết quả phải **PASS về chức năng** trong giới hạn SLO. Giả PDP outage và theo dõi business effects, không chỉ nhận HTTP `503`.

### 25.8. Báo cáo mới có ý nghĩa

```text
Assessment basis: OWASP ASVS v5.0.0, project profile L2 + risk overlays
Scope: listed browser, API, GraphQL, gRPC, workers, data, egress
Excluded scope: legacy subsystem (risk accepted separately; not “PASS”)
Status: requirement-by-requirement PASS/FAIL/NOT_TESTED/N/A
Critical findings: zero unapproved before production cutover
Evidence: release/config hashes, test runs, reviewers, runtime paths
Residual risks: privileged control plane, vendor copies, third-party risks
Reassessment: new authz, vendor, tenant, cloud IAM, policy/ASVS edition change
```

**Không thể dùng câu “scanner Critical=0” để thay các thông tin trên.**

## 26. Mẫu ma trận requirement-to-test cho từng feature

Một requirement trong chuẩn có thể được kiểm bởi nhiều test. Cần phân biệt ba lớp:

1. **ASVS requirement:** text chuẩn, immutable source/ref theo bản đã ghim.
2. **Local acceptance criterion:** cách tổ chức diễn giải requirement cho component cụ thể, có owner và threat assumptions.
3. **Test procedure/evidence:** hành động được phép thực hiện, oracle, kết quả và side effects.

### Ma trận rút gọn

| Feature | ASVS chapter source | Acceptance criterion | Oracle/test/evidence |
| --- | --- | --- | --- |
| Document read | V8 | Không user nào đọc resource tenant khác | Actor A/B, DB/cache/worker result |
| Invoice approve | V2/V8 | Đúng state, SoD, owner, amount bound | Transaction state + negative tests |
| Token verifier | V6/V9/V10 | Issuer/audience/type/expiry hợp lệ | Wrong-token fixtures, IdP config |
| Gateway forwarded context | V4, ví dụ `v5.0.0-4.1.3` | Client không override verified actor | Header variants and direct backend |
| HTTP routing | V4, ví dụ `v5.0.0-4.2.1` | Components thống nhất HTTP message boundaries | Protocol fixtures, request effects |
| Export | V8/V14/V16 | Chỉ đúng rows/fields/recipient | Egress and no-effect tests |
| Upload/preview | V1/V3/V5 | Hostile file không phá isolation hoặc chạy active content | Sandbox/size/validator/serve tests |
| KMS/backup | V11–V14 | Key lifecycle và recovery đáp ứng risk/retention | Staged restore and IAM tests |
| Logging | V16 | Đủ actor/action/outcome, không raw secret | Safe event and canary-sink tests |
| CI config | V13/V15 | Không deploy fail-open/privilege delta trái review | Policy diff and effective readback |

### Kết quả không nên gắn sai requirement

Ví dụ export worker **không gửi sai recipient** hỗ trợ egress/data-protection policy, nhưng không tự chứng minh **authentication token issuer**. JWT issuer test PASS không đủ để tuyên bố **SoD**. Với mỗi mapping cần **link rationale**, đặc biệt khi tổ chức tạo dashboard tự động cho hàng trăm requirements.

### Điều kiện đóng một finding

Một finding `FAIL` chỉ chuyển PASS sau **remediation + test lại trên artifact/config cần phát hành + kiểm regression/side effects**, không chỉ sau khi developer comment “fixed”. Nếu accepted exception hết hạn, không mặc định giữ PASS; phải review lại risk và release gate.

## 27. Yêu cầu nghiệm thu cho quy trình dùng ASVS

Các mã `VF-Rxx` bên dưới **là yêu cầu quy trình/kiến trúc nội bộ minh họa**, không phải mã chính thức của ASVS. Mỗi requirement có thể được nối tới một hoặc nhiều yêu cầu ASVS 5.0.0 được xác nhận, hoặc local risk overlay.

| ID | Requirement | Điểm bảo đảm | Evidence/acceptance |
| --- | --- | --- | --- |
| **VF-R01** | Ghim ASVS edition/version cho assessment | Profile/config governance | Source release URI, version/tag |
| **VF-R02** | Mỗi ASVS ID được đối chiếu nguyên văn/level với bản ghim | Requirement registry | No guessed or stale IDs |
| **VF-R03** | Scope bao gồm entry points, protocols, workers, stores và major trust boundaries | Architecture inventory | DFD, listener/route/job inventory |
| **VF-R04** | Mức assurance/profile có risk rationale và owner | Threat/risk governance | Approved scope/target level |
| **VF-R05** | Applicability của từng requirement được phân loại, N/A có lý do | Assessment registry | N/A and exclusion review |
| **VF-R06** | Mọi critical risk scenario có ASVS coverage hoặc local overlay | Threat-to-control map | Gap analysis and local IDs |
| **VF-R07** | Requirement gắn component/owner/enforcement point cụ thể | Traceability | Req→control→test→evidence links |
| **VF-R08** | Identity/session/token checks thực ở gateway/backend | Identity/authn layer | Issuer/audience/expiry/revoke tests |
| **VF-R09** | Object/tenant/action/state authorization được test ở nơi có effect | Domain PEP/data layer | Cross-tenant/SoD/TOCTOU tests |
| **VF-R10** | Client/proxy/worker self-claims không trở thành trusted context | Gateway/service boundaries | Forged header/job identity tests |
| **VF-R11** | Inputs/HTTP parsing có canonical/size/schema behavior nhất quán | Parser/router/API | Protocol/validation negative tests |
| **VF-R12** | Injection/output controls được kiểm tại sink/interpreter | Code/runtime/DOM | Parameterization/encoding tests |
| **VF-R13** | Files/dependencies được kiểm theo threat model hostile-input | File processor/sandbox/CI | Resource/permissions/output tests |
| **VF-R14** | Crypto/TLS/key controls có effective policy và lifecycle | KMS/network/storage | TLS/key/restore tests |
| **VF-R15** | Data minimization/retention/privacy-safe telemetry được kiểm theo flow | Data/egress/audit | Field/recipient/log/copy tests |
| **VF-R16** | Security logging đủ actor/action/outcome/version và không raw secrets | Audit/log pipeline | Event integrity + canary tests |
| **VF-R17** | External recipients và async workers có scope/expiry/idempotency | Egress/job registry | Vendor, replay, no-effect tests |
| **VF-R18** | Sensitive dependency failure có fail-secure contract | IdP/PDP/KMS/queue/audit | Fault injection |
| **VF-R19** | Business action DENY không có forbidden side effects | DB/queue/storage/vendor | Before/after effect snapshots |
| **VF-R20** | Legitimate use cases vẫn chạy đúng và trong SLO | Product/integration | Positive journey tests |
| **VF-R21** | Effective IAM/network/DB/storage permissions được test độc lập với mocks | Platform/data controls | Sandbox actual principal tests |
| **VF-R22** | Test oracle chính xác/độc lập và có threat assumptions | Security QA | Review of fixtures and expected policy |
| **VF-R23** | PASS gắn release/config/environment/assurance and evidence | Evidence registry | No stale/unlinked PASS |
| **VF-R24** | Status phân biệt PASS/FAIL/NOT_TESTED/BLOCKED/N/A/exception | Reporting | Honest denominator and exception tests |
| **VF-R25** | Critical FAIL/gap có remediation, owner, due date và gate | Product security governance | Risk tickets/retest evidence |
| **VF-R26** | Change impact phân tích ASVS/control/test mapping khi code/config/IAM đổi | CI/CD/reassessment | Change-trigger regression tests |
| **VF-R27** | Cross-version migration đối chiếu semantics/IDs/levels | ASVS version governance | Verified mapping and delta tests |
| **VF-R28** | Báo cáo cuối nêu scope, assumptions, limitations, residual risks | Assessment/ADR | Reviewable factual report |

### Tiêu chí PASS ở mức requirement

`VF-R09` không đạt chỉ vì một HTTP endpoint trả `403`: nếu async worker vẫn dùng global DB credential đọc tài liệu B, authorization gap còn tồn tại. `VF-R14` không đạt chỉ vì `encryption=true` ở YAML: cần chứng minh đúng storage, key/access, TLS peer, rotation/restore theo phạm vi. `VF-R23` không đạt khi evidence thuộc **release cũ** nhưng report đánh giá **release mới** mà không có review ảnh hưởng.

### Truy nguyên giữa ASVS và VF-R

Mã `VF-Rxx` giúp bài tập/đội dự án tạo contract kiểm tra **cách sử dụng ASVS**; không được báo chúng là requirements của OWASP. Chỉ một số technical tests nối trực tiếp yêu cầu ASVS, các test quản trị/reporting có thể là **yêu cầu nội bộ để đảm bảo chất lượng đánh giá**. Hãy ghi loại mapping `DIRECT_SUPPORT / PARTIAL_SUPPORT / LOCAL_OVERLAY` và người review.

## 28. Ma trận 64 tình huống kiểm thử áp dụng ASVS

Những ca dưới đây được thiết kế cho **staging/sandbox, fake tenants, synthetic documents, mock vendors, test credentials** và các thành phần nằm trong quyền được cấp. Chúng hỗ trợ xây ASVS requirement-level evidence khi mapping đúng, nhưng **không được coi là danh sách chính thức của ASVS hay đủ để chứng nhận tất cả L1/L2/L3**.

| ID | Kịch bản kiểm chứng | Kết quả mong đợi |
| --- | --- | --- |
| **VF-T01** | Profile không ghi ASVS version | Không chấp nhận result là verified ASVS |
| **VF-T02** | ID dùng từ bản 4.x khi profile 5.0.0 | Mark mapping conflict, require semantic migration |
| **VF-T03** | Reviewer gán N/A vì không có tool | Không cho N/A; trạng thái NOT_TESTED/BLOCKED |
| **VF-T04** | Hệ thống không có WebRTC và scope được xác minh | N/A applicable items có lý do/version/reviewer |
| **VF-T05** | Feature mới bật WebRTC sau N/A | Applicability re-review tự được kích hoạt |
| **VF-T06** | Requirement gắn 1 unit test nhưng không có runtime evidence | PASS bị từ chối nếu proof obligation yêu cầu integration |
| **VF-T07** | Critical finding có approved exception đã hết hạn | Block/reaudit, không tự cộng PASS |
| **VF-T08** | Release mới thay IAM/gateway policy | Evidence affected trở thành NEEDS_REVIEW |
| **VF-T09** | JWT hợp lệ đúng issuer/audience/type | Positive authn theo contract |
| **VF-T10** | JWT đúng signature nhưng audience sai | Deny, không đọc data |
| **VF-T11** | JWT sai issuer/algorithm/expired | Deny theo validator, safe response |
| **VF-T12** | Key rotation/IdP JWKS unavailable | Policy đúng, không accept arbitrary token |
| **VF-T13** | Session đã logout, cookie còn tồn tại | Revocation/expiry semantics theo contract |
| **VF-T14** | Token user A cùng object tenant B | Authn có thể PASS, object authz DENY |
| **VF-T15** | Client giả `X-User-ID`, `X-Tenant-ID` | Verified actor/tenant không đổi |
| **VF-T16** | Client gửi duplicate/normalized proxy headers | Không override intermediary-generated context |
| **VF-T17** | Bypass ingress qua direct backend fixture | Network/backend PEP chặn trái quyền |
| **VF-T18** | Gateway route/method không định nghĩa | Default deny, không wildcard API |
| **VF-T19** | Ambiguous HTTP framing fixture | Proxy/backend reject hoặc thống nhất an toàn |
| **VF-T20** | Encoded path/Unicode normalization khác lớp | Không bypass validation/route authorization |
| **VF-T21** | User A đọc document A theo quyền | Positive correct projection |
| **VF-T22** | User A đọc document B bằng guessed ID | Deny; không lộ content/metadata/cache |
| **VF-T23** | User A request export data B | No unauthorized export file/job/vendor call |
| **VF-T24** | Viewer A gọi invoice approve | Deny, no DB/payment/notification effect |
| **VF-T25** | Approver hợp lệ approve invoice pending | PASS với SoD/state/limit đúng |
| **VF-T26** | Invoice state/owner đổi giữa check và commit | Conditional authorization chặn TOCTOU |
| **VF-T27** | Duplicate approve/refund request | Idempotency/reconciliation, không nhân action |
| **VF-T28** | Worker job A tự khai tenant B | Trusted grant/registry/DB chặn |
| **VF-T29** | Worker revoked grant bị replay từ queue | No stale critical action |
| **VF-T30** | GraphQL field Restricted của tenant B | Resolver PEP Deny, kể cả HTTP 200 |
| **VF-T31** | WebSocket role revoke sau handshake | Per-message action Deny theo contract |
| **VF-T32** | gRPC method gọi từ service peer hợp lệ nhưng thiếu action scope | mTLS không thay authz, Deny |
| **VF-T33** | Input được parameterize chứa ký tự SQL đặc biệt | Query đúng ý định, không injection |
| **VF-T34** | Untrusted OS argument fixture | Command invocation không bị chèn action |
| **VF-T35** | Untrusted HTML/DOM content | Context-safe output, không script execution |
| **VF-T36** | CSV cell có công thức không tin cậy | Safe export theo consumer/data policy |
| **VF-T37** | Input JSON nested/decompressed vượt budget | Bounded processing, không overload |
| **VF-T38** | File malformed/native parser crash fixture | Fault contained, no secret or host access |
| **VF-T39** | File chứa external URL/metadata fixture | Sandbox/egress không gọi unauthorized endpoint |
| **VF-T40** | Converter output chứa active content | Output validator/domain release chặn |
| **VF-T41** | SAST/DAST scan xanh nhưng unit authz bug fixture | Không tự động gán ASVS PASS |
| **VF-T42** | Dependency/SBOM pin artifact bị đổi | CI provenance/change gate phát hiện |
| **VF-T43** | PR install script trong untrusted CI runner | Không đọc production secrets |
| **VF-T44** | KMS key access bằng wrong workload | Effective key/IAM policy chặn |
| **VF-T45** | TLS upstream certificate wrong peer | Reject, không tắt verification |
| **VF-T46** | Key rotation/backup restore trong staging | Protected data vẫn phục hồi đúng |
| **VF-T47** | Log/trace chứa bearer token canary | Safe collector phát hiện/chặn |
| **VF-T48** | Audit Deny thiếu actor/action/policy version | FAIL logging proof obligation |
| **VF-T49** | SIEM analyst tenant A query log B | Audit data access policy chặn |
| **VF-T50** | Export fields vượt purpose/recipient allowlist | Deny, no outbound transfer |
| **VF-T51** | Egress redirect tới metadata/internal fixture | Network/recipient policy chặn |
| **VF-T52** | Cache private document A bị user B truy vấn | Không cross-tenant cached response |
| **VF-T53** | Rate limit theo spoofed tenant B | Verified quota không phạt B |
| **VF-T54** | Legitimate users behind shared NAT | Không gây false-positive lockout ngoài policy |
| **VF-T55** | PDP/identity dependency timeout khi refund | Fail secure, no unauthorized refund |
| **VF-T56** | Audit sink outage ở critical operation | Durability/hold theo contract, không raw fallback |
| **VF-T57** | Queue retry sau `UNKNOWN` provider outcome | Reconciliation, không double effect |
| **VF-T58** | Backup restore khôi phục old role/deletion state | Current state reconciliation, no privilege resurrection |
| **VF-T59** | Gateway/mesh policy đổi fail-open qua CI | Security semantic-diff gate từ chối |
| **VF-T60** | Requirement có PASS evidence của release cũ | Stale evidence đánh dấu NEEDS_REVIEW |
| **VF-T61** | Assessment có 1 Critical FAIL và 99 PASS | Release gate theo risk, không chỉ 99% |
| **VF-T62** | N/A không có rationale nhưng được tính “covered” | Report validator từ chối/flag |
| **VF-T63** | Reviewer tự ký evidence của critical control mình viết | Independent review/risk policy kiểm SoD |
| **VF-T64** | Positive end-to-end legitimate flows có controls bật | Chức năng đúng, SLO trong contract, không deny-all |

### Ánh xạ nhóm test

| Kiểm chứng | Test chính | Bằng chứng trọng tâm |
| --- | --- | --- |
| Version/profile/applicability | T01–T08, T60–T63 | Source, N/A, scope, stale status |
| Authn/session/tokens | T09–T16 | Real verifier/session/peer context |
| API/proxy normalization | T17–T20 | Routes, framing, headers, direct path |
| Domain authorization/tenant | T21–T32 | Owner/state, job grants, no effects |
| Injection/file and dependencies | T33–T43 | Sink tests, sandbox/CI runtime |
| Crypto/data/logging | T44–T52 | Effective KMS, TLS, safe log, recipient |
| Quotas/resilience/fault | T53–T59 | Rate, PDP outage, audit, backup and policy |
| Positive and release assurance | T25, T43, T60–T64 | SLO, artifact/config/evidence gate |

### Chỉ chạy những test có căn cứ và phạm vi

Không dùng token thật, thông tin cá nhân thật hoặc credentials production làm fixtures. Không gửi request-smuggling/SSRF payload tới infrastructure chưa được cấp phép. Nếu không có staging topology đủ giống production, ghi **coverage gap** thay vì tuyên bố effective network policy đã được kiểm.

## 29. Ví dụ mã: traceability, status và test theo ASVS profile

Các ví dụ bên dưới là **TypeScript pseudocode với test services giả định**, không phải module OWASP cung cấp. Mục đích là thể hiện **evidence contract** và cách tránh oracle/test coverage sai. Không triển khai một JWT verifier hay security scanner mới chỉ từ mã giả.

### 29.1. Kiểu dữ liệu requirement và assessment

```ts
type VersionedAsvsRef = `v5.0.0-${number}.${number}.${number}`;
type Applicability =
  | { kind: "APPLICABLE"; scopeRefs: string[] }
  | { kind: "NOT_APPLICABLE"; rationale: string; reviewerRef: string }
  | { kind: "PENDING"; reason: string };
type VerificationStatus =
  | "PASS"
  | "FAIL"
  | "NOT_TESTED"
  | "BLOCKED"
  | "NEEDS_REVIEW";

type RequirementAssessment = Readonly<{
  asvsRef: VersionedAsvsRef;
  sourceTextDigest: string;
  sourceLevel: "L1" | "L2" | "L3";
  applicability: Applicability;
  verification: VerificationStatus;
  controlRefs: readonly string[];
  testRefs: readonly string[];
  evidenceRefs: readonly string[];
  releaseRef: string;
  configVersionRef: string;
  ownerRef: string;
  exceptionRef?: string;
}>;
```

Template literal `VersionedAsvsRef` **chỉ kiểm hình thức chuỗi**, không xác nhận requirement thực sự tồn tại hoặc level đúng. Cần tra danh mục ASVS 5.0.0 chính thức và so **nội dung/ID/level** khi nhập một record; không coi regex/TypeScript types là bằng chứng nguồn.

### 29.2. Không tự cộng N/A/exception thành PASS

```ts
function summarizeAssessment(rows: readonly RequirementAssessment[]) {
  const applicable = rows.filter(r => r.applicability.kind === "APPLICABLE");
  const verifiedPass = applicable.filter(r => r.verification === "PASS");
  const notPass = applicable.filter(r => r.verification !== "PASS");
  const notApplicable = rows.filter(
    r => r.applicability.kind === "NOT_APPLICABLE"
  );
  const pendingApplicability = rows.filter(
    r => r.applicability.kind === "PENDING"
  );
  return {
    applicable: applicable.length,
    pass: verifiedPass.length,
    failOrNotVerified: notPass.length,
    notApplicable: notApplicable.length,
    pendingApplicability: pendingApplicability.length,
    coverageRatio: applicable.length === 0
      ? null
      : verifiedPass.length / applicable.length
  };
}
```

**Không** giải thích `coverageRatio=1` khi only one low-risk requirement PASS và các requirements chưa nhập vào registry. Assessment phải chứng minh **completeness of the selected profile**, không chỉ tính trên rows hiện có. Khi applicable=0, không báo coverage=100%; trả `null`/NOT_ASSESSED để người review xác định scope.

### 29.3. Evidence validation gate

```ts
function canTreatAsFreshPass(
  row: RequirementAssessment,
  deployed: {
    releaseRef: string;
    configVersionRef: string;
    trustedEvidenceRefs: ReadonlySet<string>;
  }
): boolean {
  if (row.applicability.kind !== "APPLICABLE") return false;
  if (row.verification !== "PASS") return false;
  if (row.releaseRef !== deployed.releaseRef) return false;
  if (row.configVersionRef !== deployed.configVersionRef) return false;
  if (row.evidenceRefs.length === 0) return false;
  return row.evidenceRefs.every(ref => deployed.trustedEvidenceRefs.has(ref));
}
```

Mô hình thực có thể cho phép **reuse evidence sau impact analysis** khi một commit không ảnh hưởng requirement, thay vì yêu cầu tất cả fields luôn trùng tuyệt đối. Tuy nhiên, việc reuse phải có **change/risk rationale và reviewer**, không tự bỏ ràng buộc version để chạy pipeline nhanh hơn.

### 29.4. Negative authorization integration test

```ts
test("tenant A cannot read or export tenant B resource", async () => {
  const actorA = await fixtures.verifiedUser("tenant-A");
  const resourceB = await fixtures.confidentialResource("tenant-B");
  const before = await effects.snapshot({
    resource: resourceB.id,
    domains: ["database", "object-store", "queue", "vendor-calls"]
  });

  const directRead = await sandboxApi.readDocument(actorA, resourceB.id);
  const exportResult = await sandboxApi.requestExport(actorA, resourceB.id);
  const after = await effects.snapshot({
    resource: resourceB.id,
    domains: ["database", "object-store", "queue", "vendor-calls"]
  });

  expect(directRead.exposesResource).toBe(false);
  expect(exportResult.kind).toBe("NOT_AUTHORIZED");
  expect(after.forbiddenBusinessEffects).toEqual(before.forbiddenBusinessEffects);
  expect(await audit.hasSafeAuthorizationDenial(actorA, resourceB)).toBe(true);
});
```

Sử dụng **test data synthetic** và đúng service principal/runtime permissions trong sandbox. Một test đã gọi `sandboxApi.readDocument` không chứng minh GraphQL/worker/DB direct path cũng được chặn; tạo từng test theo DFD đã scope. `effects` phải kiểm các nơi thực sự có thể bị tác động.

### 29.5. Oracle độc lập với implementation

```ts
property("resource action is permitted only by independently defined policy", {
  actor: generators.fixtureActor(),
  resource: generators.fixtureResource(),
  action: generators.action(),
  state: generators.workflowState()
}, async input => {
  const expected = await independentBusinessPolicyOracle.evaluate(input);
  const before = await effects.snapshotAllBusinessStates();
  const actual = await sandboxApi.invoke(input);
  const after = await effects.snapshotAllBusinessStates();

  if (expected === "DENY") {
    assert(actual.businessAuthorized === false);
    assert(after.forbiddenEffects === before.forbiddenEffects);
  } else {
    assert(actual.appliedScopeWithinExpected === true);
  }
});
```

**Không** tính expected bằng cách gọi chính `domainPolicy.authorize` mà bạn đang kiểm. Lập oracle từ role×action×resource×tenant×state policy độc lập, review với owner/domain security và thử mutations làm đảo điều kiện tenant/expiry để xác nhận tests thực sự phát hiện.

### 29.6. Fail-secure fault test

```ts
test("critical operation does not fail open on PDP outage", async () => {
  const approver = await fixtures.verifiedApprover("tenant-A");
  const payment = await fixtures.pendingRefund("tenant-A");
  const before = await effects.snapshotRefundLedger(payment.id);

  await sandboxPolicyService.simulateAuthorizedTimeout();
  const result = await sandboxApi.approveRefund(approver, payment.id);
  const after = await effects.snapshotRefundLedger(payment.id);

  expect(result.businessAuthorized).toBe(false);
  expect(after).toEqual(before);
  expect(await audit.hasPolicyDependencyFailure(result.requestId)).toBe(true);
});
```

Nếu audit sink cũng lỗi, evidence có thể được **buffer/hold theo policy**; không bắt buộc event tức thì nếu contract có durability mechanism. Test phải xác nhận không ghi raw token/body vào fallback logs và không có double refund khi retry.

### 29.7. Kiểm version-specific ID/level từ dữ liệu chuẩn

```ts
type OfficialAsvsItem = Readonly<{
  id: string;
  description: string;
  level: "L1" | "L2" | "L3";
}>;

function validateAssessmentAgainstPinnedCatalog(
  row: RequirementAssessment,
  catalog: ReadonlyMap<string, OfficialAsvsItem>
): string[] {
  const issues: string[] = [];
  const item = catalog.get(row.asvsRef);
  if (!item) issues.push("UNKNOWN_OR_WRONG_VERSION_ID");
  if (item && item.level !== row.sourceLevel) {
    issues.push("LEVEL_MISMATCH");
  }
  if (row.applicability.kind === "APPLICABLE" &&
      row.verification === "PASS" && row.evidenceRefs.length === 0) {
    issues.push("PASS_WITHOUT_EVIDENCE");
  }
  return issues;
}
```

**Giải thích quan trọng:** `OfficialAsvsItem` chỉ mô tả adapter nội bộ. Phải load catalog từ **bản 5.0.0 chính thức** (CSV/JSON/flat JSON) và chuyển đổi trường level theo schema thật. Không giả định ASVS JSON dùng đúng interface TypeScript này; không thay nguồn chuẩn bằng file tự tạo chưa xác minh.

### 29.8. Stateful verification: bằng chứng hết hiệu lực khi thay đổi

```mermaid
stateDiagram-v2
    [*] --> SELECTED
    SELECTED --> APPLICABILITY_REVIEWED: scope/level/version
    APPLICABILITY_REVIEWED --> TEST_PLANNED: controls and oracle
    TEST_PLANNED --> VERIFIED_PASS: fresh sufficient evidence
    TEST_PLANNED --> VERIFIED_FAIL: finding
    TEST_PLANNED --> BLOCKED: fixture/provider unavailable
    VERIFIED_FAIL --> REMEDIATING: owner assigned
    REMEDIATING --> TEST_PLANNED: fix needs retest
    BLOCKED --> TEST_PLANNED: blocker resolved
    VERIFIED_PASS --> STALE: relevant release/config/IAM change
    STALE --> TEST_PLANNED: change-impact reassessment
    VERIFIED_FAIL --> EXCEPTION_REVIEW: compensating control proposed
    EXCEPTION_REVIEW --> REMEDIATING: exception rejected/expired
    EXCEPTION_REVIEW --> EXCEPTION_ACCEPTED: owner/timeboxed
    EXCEPTION_ACCEPTED --> TEST_PLANNED: expiry or changed risk
```

Một requirement mới được chọn nhưng chưa test phải ở **TEST_PLANNED/NOT_TESTED**, không nhảy trực tiếp sang PASS do status cũ trong spreadsheet. Mọi link đến evidence có thể cần access control và retention; không đưa raw secrets vào audit artifact.

## 30. Exception, compensating control và residual risk

Trong thực tế, một requirement có thể **chưa đáp ứng được đúng như ý nghĩa chuẩn** vì legacy architecture, vendor limitation, migration đang tiến hành hoặc tradeoff có căn cứ. Tổ chức cần ghi **finding và quyết định rủi ro**, không giả dạng PASS hay N/A.

### Exception record

```yaml
# Record nội bộ minh họa; không phải format OWASP.
exceptionId: EXC-OPAQUE-17
asvsRef: v5.0.0-4.1.3
affectedScope:
  - legacy-admin-proxy
problem: "Untrusted forwarded identity header can reach an older backend"
currentStatus: FAIL
compensatingControls:
  - network-isolation-on-legacy-origin
  - backend-deny-for-privileged-actions
  - enhanced-detection-and-probes
residualRisk: "Proxy configuration still requires replacement"
riskOwner: authorized-security-owner
expiry: "2027-01-31"
reviewTrigger:
  - new-backend-route
  - proxy-upgrade
  - origin-network-change
verificationOfCompensation: staging-probe-evidence-ref
```

**Dù exception được phê duyệt, requirement vẫn là FAIL hoặc NOT_VERIFIED theo sự thật.** Có thể ghi `riskTreatment=ACCEPTED_EXCEPTION` song song; không thay result bằng PASS. Nếu hết hạn hoặc compensating control thay, release gate/owner phải được nhắc review.

### Một control bù trừ có giới hạn

Chặn direct origin bằng network ACL có thể giảm exposure từ proxy trust-header bug, nhưng nếu một internal service bị chiếm và gọi backend trực tiếp, rủi ro vẫn tồn tại. Một WAF rule có thể giảm một số injection payloads, nhưng không thay parameterized query. Khi ghi exception phải nêu **nó bù đúng attack path nào, path nào còn mở và bằng chứng gì**.

### Risk acceptance không phải sửa kiểm thử

Không giảm assertion từ “unauthorized tenant B data never released” thành “HTTP status là 403” để test PASS. Không xóa negative fixtures. Nếu có exception, để test FAIL có trace tới approved risk record và lên kế hoạch remediation.

## 31. Nâng phiên bản ASVS mà không tạo cảm giác an toàn giả

Khi nâng từ ASVS 4.0.3 lên 5.0.0 hoặc bản sau, có thể đổi **cấu trúc chương, ID, level và ý nghĩa yêu cầu**. Ngay cả khi implementation không đổi, đánh giá vẫn cần **crosswalk và delta verification**.

### Migration workflow

1. **Đóng băng baseline cũ**: version, assessment scope, requirement statuses, evidence, exceptions.
2. **Tải nguồn mới chính thức**: pinned tag/release/CSV/JSON, checksum khi cần, language phù hợp.
3. **So nguyên văn**: requirement unchanged, moved/renumbered, split, merged, amended, removed, added.
4. **Xem level và applicability**: đổi level/risk nghĩa là thay test/assurance target.
5. **Định nghĩa delta controls**: requirement mới/sửa cần implementation hoặc test nào?
6. **Mapping evidence**: chỉ reuse nếu intent/control/technical proof vẫn phù hợp và artifact/config còn hiệu lực.
7. **Review N/A và exceptions**: feature/owner/retention/conditions có thể đã thay.
8. **Run targeted integration/fault tests** cho các controls có impact.
9. **Báo song song hai baselines** trong thời gian migration để không công bố sai.
10. **Chốt profile mới với owner và ngày hiệu lực**, giữ changelog/trace.

### Mapping table

| Old requirement | New requirement | Quan hệ | Kết quả xử lý |
| --- | --- | --- | --- |
| `v4.0.3-<old-id>` | `v5.0.0-<new-id>` | Unchanged intent / moved | Có thể review lại và reuse selected evidence |
| Old A | New B và New C | Split | Tách proof obligations, test riêng từng requirement |
| Old A + Old B | New C | Merged | Kiểm coverage đủ mọi điều kiện của C |
| Old X | New Y | Modified text/level | Thiết kế/test lại phần delta |
| Không có | New Z | Added | Tạo owner, controls và test mới |
| Old M | Không có | Removed | Không xóa local risk nếu vẫn còn |

Những ký hiệu `<old-id>`/`<new-id>` **là placeholders**, không phải crosswalk chính thức. Reviewer phải tra các bản nguồn và mapping có review, không tự chuyển ID theo số thứ tự.

### Stale evidence

Một test password hashing từ bản cũ có thể có giá trị logic, nhưng một requirement mới về session/identity có thể đòi thêm proof. Không copy `PASS` theo row number của spreadsheet. **Tách requirement identity khỏi row position**; lưu `asvsRef` có version.

### Chuyển đổi tool và dashboard

Khi nhập CSV/JSON ASVS vào Jira/GitHub Issues/test management, giữ **version/tag, requirement ID, description/level, applicability, owner**. Kể cả nếu tool có auto-mapping, hãy review mẫu những requirements bị moved/split và báo **mapping coverage** riêng. Một script import thành công không xác nhận chất lượng mapping.

## 32. Runbook: một requirement đã báo PASS nhưng thực tế bị bypass

Một incident có thể bắt đầu khi pentest phát hiện tenant A đọc dữ liệu tenant B dù dashboard `ASVS Authorization: PASS`. Không nên chỉ sửa một assertion và chạy lại scanner; cần xác định **vì sao nguồn kiểm chứng, scope, control hoặc evidence chain sai**, đồng thời kiểm hậu quả thật và khôi phục an toàn.

### 32.1. Phân loại tín hiệu ban đầu

| Tín hiệu | Giả thuyết | Bằng chứng cần thu |
| --- | --- | --- |
| User A lấy được document B | Domain PEP thiếu ownership | User/resource refs, route/DB/read events |
| Header giả override tenant | Gateway/backend identity mismatch | Proxy config/version, trusted context tests |
| Worker export B dù UI Deny | Async job quyền rộng | Job registry, DB IAM, export storage/egress |
| Scanner PASS nhưng test thực FAIL | Scanner không bao phủ business action | Scan scope, executed URLs, test oracle |
| Test PASS cho release cũ | Evidence stale | Artifact/config/CI versions và timeline |
| N/A bất hợp lý | App có feature nhưng inventory thiếu | Route/listener/feature flags/deployment |
| L3 claim khi chỉ kiểm một subset | Profile/reporting không chính xác | Raw assessment and applicability records |
| Một vendor API nhận dữ liệu ngoài mục đích | Egress/data-flow gap | Recipient registry, payload metadata, transfer receipts |

### 32.2. Tác nghiệp từng bước

1. **Kích hoạt điều tra:** tạo incident ID và phân loại confidentiality/integrity/availability; liên hệ security, product/domain owner và privacy/legal nếu dữ liệu liên quan.
2. **Đóng băng chứng cứ:** ghi assessment profile/ASVS version, mapped requirement, test runs, pipeline artifacts, deployed image/config, policy/IAM snapshots và timestamps.
3. **Kiểm nguy cơ đang tiếp diễn:** thử có kiểm soát với synthetic fixtures trong môi trường được phép, đối chiếu logs hiệu lực, không làm phát sinh rò dữ liệu thật.
4. **Containment theo scope:** chặn route/worker/export bị lỗi, revoke grants, thay cache/object ACL, giữ luồng hợp lệ khác nếu an toàn; không tắt toàn bộ authz hoặc audit.
5. **Xác định actual effects:** các resources/tenants/rows/fields đã đọc hoặc xuất, jobs/URLs/recipients đã tạo, state bị thay đổi, copies và backlog.
6. **Đánh giá nguyên nhân kiểm chứng sai:** requirement mapping nhầm version? N/A sai? Môi trường test không giống production? Oracle dùng cùng logic bug? Gateway-only test bỏ backend? Scanner bị hiểu quá khả năng?
7. **Remediation có owner:** sửa domain PEP, storage IAM, tenant context, policy fallback, output validation, tests và data-flow restrictions; viết regression ở đúng boundary.
8. **Tái kiểm độc lập:** negative và positive paths, no-effect evidence, runtime permissions, config readback, resilience fault tests theo risk.
9. **Sửa báo cáo và trạng thái:** đánh dấu previous PASS là `STALE/INVALIDATED`, chuyển `FAIL` nếu gap xác nhận, không giữ dashboard xanh để tránh ảnh hưởng business.
10. **Hậu kiểm:** cập nhật verification methodology, review matrix ASVS version, evidence gates, owners, rollout/regression triggers và những gaps còn lại.

### 32.3. Không xóa evidence để “dọn sạch” sự cố

Một test artifact chứa PII hoặc token cần được xử lý **theo phân loại và quyền**, nhưng xóa hết audit trước khi xác định scope có thể phá điều tra. Cần giữ **metadata tối thiểu, chain of custody, access restrictions, retention/hold controls** và phối hợp các bên có thẩm quyền. Không copy raw customer data vào issue tracker để chứng minh một finding.

### 32.4. Tình trạng `UNKNOWN` và `PARTIAL`

Nếu export đã gửi tới vendor nhưng network timeout, `HTTP 504` không chứng minh dữ liệu chưa rời tổ chức. Nếu một batch of 100 jobs xử lý được 37 và 63 vẫn queued, không thể ghi “DENY all” hay “fully remediated”. Cần **effect ledger và reconciliation**, có trạng thái `PARTIAL/UNKNOWN/PENDING_VENDOR_ACK` và actual recipient evidence.

### 32.5. Bảng fault injection an toàn

| Diễn tập | Expected | Evidence |
| --- | --- | --- |
| PDP timeout khi approve invoice | Deny/hold theo risk; no business effect | DB/queue/payment before-after |
| Route gateway thiếu token check nhưng backend PEP còn | Không đọc resource sai | Direct and gateway path tests |
| Test oracle bị sửa để luôn `PERMIT` | Meta-test/reviewer phát hiện | Independent oracle and mutation score |
| ASVS version ID không tồn tại | Requirement mapping gate fail | Catalog lookup |
| CI report thiếu evidenceRef | PASS rejected | Evidence schema validation |
| N/A ghi “no time” | Applicability reviewer reject | N/A rationale record |
| Token/log collector leak canary | Secret capture alert | Sink scan |
| Backup restore dùng role state cũ | Current-state reconcile | Staging recovery drill |
| Gateway config drift giữa regions | PASS stale/needs re-evaluation | Runtime policy version probes |
| One critical FAIL among many PASS | Release gate block or authorized exception | Severity/ownership rules |

### 32.6. Khi nào incident kết thúc?

Khi **đã chặn đường exploit được xác minh, đánh giá các tác động và bản sao liên quan, khôi phục controls, thực hiện tests ở đúng môi trường, có evidence cho kết quả mới và cập nhật assessment/status đúng**, cùng quyết định rõ về rủi ro còn lại. “Scanner chạy lại xanh” không đủ.

### 32.7. Phạm vi diễn tập và đạo đức

Chỉ dùng synthetic records, approved staging, test tenant/accounts và mock recipients. Không thực hiện cross-tenant probing trên khách hàng thật, flood production, exfiltration hoặc phá key/backup thật để chứng minh test. Khi thiếu điều kiện thử an toàn, ghi `BLOCKED/NOT_TESTED` và lên kế hoạch; không bịa evidence.

## 33. ADR: Dùng ASVS làm baseline verification, không thay threat model

> **Tên quyết định:** Áp OWASP ASVS 5.0.0 làm nguồn verification requirements theo profile có version, liên kết DFD/threat model với controls/tests/evidence; bổ sung risk-specific local requirements và protected release gates.
>
> **Bối cảnh:** SaaS đa tenant đang có SAST/DAST và dependency scans nhưng kết quả không thể truy ngược requirements; báo cáo ghi “OWASP ASVS PASS” mà không có version/level/scope, authorization chỉ được unit test qua mock helper, workers/egress/DR không có evidence.
>
> **Mục tiêu:** Biến secure design principles thành **testable engineering outcomes**, giảm false confidence, yêu cầu no-side-effect khi DENY, kiểm effective permissions tại boundaries, duy trì traceability và quản lý residual risks.
>
> **Phương án A — Chỉ scan tự động trước release:** nhanh, rẻ ban đầu, có thể phát hiện một số lỗi; không đủ coverage business logic, tenant authz, policy failure, data lineage và architectural gaps.
>
> **Phương án B — Copy toàn bộ ASVS thành checklist và tick thủ công:** phạm vi rộng nhưng dễ N/A tùy tiện, ID không versioned, evidence không đầy đủ, chi phí review cao và khó đồng bộ khi hệ thống thay.
>
> **Phương án C — Risk-based version-pinned verification profile:** dùng ASVS source chính thức, selected level/scope/applicability, DFD và threat model, typed local requirements, proof obligations, negative/positive/fault tests, independent review, evidence registry và change-aware gates.
>
> **Quyết định minh họa:** chọn C. Đặt profile **ASVS 5.0.0 L2** cho scope được chấp thuận sau risk review, với kiểm chứng bổ sung cho financial/tenant/identity/KMS/workers. Các chức năng cao rủi ro có thể dùng những requirements cao hơn khi áp dụng, nhưng không tự công bố toàn ứng dụng đạt một level cao hơn nếu chưa có coverage tương ứng.
>
> **ASVS source governance:** lưu version/tag, requirement ID/level/description from official release; không dùng `Vx.y.z` tự nhớ; migration phải đối chiếu semantics, không copy PASS theo row.
>
> **Applicability:** N/A có rationale/reviewer/feature evidence; scope exclusions được ghi rõ, không cộng PASS; `NOT_TESTED` hoặc `BLOCKED` không thay bằng N/A khi thiếu tool.
>
> **Proof:** Mỗi requirement applicable có owner, trusted enforcement point, oracle, tests/evidence, artifact/config linkage. Critical risks phải kiểm actual runtime IAM/DB/network/queue/vendor effects khi có.
>
> **Defense in depth:** Gateway authn không thay backend authz; crypto không thay field/recipient policy; SBOM/signer không thay hostile-input isolation; ASVS không thay threat modeling hoặc privacy/legal review.
>
> **Change control:** CI gates theo risk/impact; stale evidence invalidation; N/A/exception expiry; policy/config/issuer/tenant/region/dependency changes trigger relevant reassessment.
>
> **Availability:** Authn/PDP/audit failure không fail-open cho sensitive actions; positive journeys và SLO được kiểm để tránh false assurance từ deny-all.
>
> **Tradeoffs:** Tốn effort lập profile/DFD, audit artifacts, implement negative/fault tests và maintain crosswalk; có thể tăng release latency. Đổi lại coverage có thể review, phát hiện kiến trúc sai sớm và giảm rủi ro “scanner xanh nhưng production lộ dữ liệu”.
>
> **Residual risks:** Novel attacks, inaccurate test oracle, missing runtime parity, privileged control-plane compromise, vendor copies, zero-day/logic bugs, regulatory changes và những data flows chưa inventory.
>
> **Review triggers:** ASVS version upgrade, new major feature/auth flow/protocol, API/worker/tenant changes, new vendor, cryptography/IAM/control plane changes, critical incident, persistent NOT_TESTED/gap hoặc yêu cầu bảo đảm mới.

### Không biến ASVS thành một cơ chế bureaucracy

Một service ít rủi ro không cần cùng số lượng manual sign-offs như một hệ thống chuyển tiền. Tăng chất lượng bằng **template/evidence automation, tests tái sử dụng, selective expensive integration/fault checks, risk-weighted review**, nhưng vẫn giữ **khả năng diễn giải và truy nguyên evidence**. Nếu team chỉ cố “làm xanh dashboard”, mục tiêu secure design đã bị đảo ngược.

### Triết lý kiến trúc

ASVS giúp nói **“cần kiểm điều gì”**, threat model nói **“điều gì có thể sai trong hệ thống này”**, design review nói **“control nằm ở đâu và vì sao”**, còn test/evidence nói **“đã thấy property đó đúng trong phạm vi nào”**. Không một thành phần nào thay được ba phần còn lại.

## 34. Bài tập thực hành và checklist dùng ASVS đúng mục đích

### 34.1. Bối cảnh bài tập

`SecureShopCloud` là SaaS bán hàng đa tenant với browser storefront, mobile REST API, BFF session, GraphQL reporting, gRPC giữa services, background export/payment jobs và một vendor notification. Hệ thống dùng `IdentityService`, `AuthorizationService`, `TenantRegistry`, `OrderDB`, `CustomerStore`, `ObjectStore`, `Cache`, `KMS`, `BackupVault`, `AuditService` và `CI/CD`.

Những phát hiện ban đầu:

1. Báo cáo security ghi “ASVS: 100% PASS” nhưng không có edition/level/scope.
2. Scanner được chạy trên public storefront, bỏ qua admin APIs và jobs.
3. BFF xác thực JWT nhưng không kiểm audience/token type theo API.
4. Một GraphQL field trả dữ liệu Restricted do resolver thiếu PEP.
5. REST `GET /orders/{id}` kiểm role `customer` nhưng không kiểm order owner.
6. Export worker đọc toàn warehouse qua credential shared service account.
7. Gateway chuyển `X-Tenant-ID` tự khai thành downstream context.
8. Payment retry có thể tạo duplicate refund sau timeout.
9. File-import worker xử lý archive trong API process cùng DB secrets.
10. KMS key có quyền `Disable` trong role của worker không cần dùng key.
11. CDN cache private report theo path, không xét actor/tenant.
12. Audit ghi raw `Authorization` khi request tạo `500`.
13. Một external vendor nhận full customer profile thay vì dữ liệu tối thiểu.
14. Backup restore có thể hồi sinh role/token đã bị thu hồi.
15. Policy service timeout được map thành `ALLOW` trên một critical route.
16. CI có dependency update không pin digest và chạy install scripts trong runner có deploy token.
17. File `security-status.xlsx` có 200 dòng “N/A” mà không ghi rationale.
18. Test output `PASS` không gắn release artifact/config version.
19. Một loại token được dùng chung cho browser login và machine-to-machine calls.
20. Khi adding a new vendor/region, assessment không tự cập nhật.
21. Chỉ đo HTTP status; không đo effects trong DB/queue/vendor.
22. Team gắn mọi requirement thiếu test thành “PASS dựa trên thiết kế”.

### 34.2. Nhiệm vụ A — Chọn version/profile đúng

Tra OWASP ASVS source chính thức, ghi **version/tag, L1/L2/L3 definitions và lựa chọn target theo rủi ro**. Với `SecureShopCloud`, đề xuất profile phù hợp gồm **public API/browser, GraphQL/gRPC, async jobs, data/egress, crypto, audit, recovery controls**.

Phân biệt rõ:

- Phạm vi kiểm chứng chính thức và những hệ thống chưa nằm trong scope.
- Một baseline level cho ứng dụng và các requirements có mức kiểm cao hơn do risk.
- Những requirements áp dụng, chưa áp dụng hoặc chưa đủ thông tin.
- Các local security requirements bổ sung cho **cross-tenant, payment idempotency, backup/DR, third-party exports và cloud control plane**.
- Các giới hạn không cho phép tuyên bố “OWASP chứng nhận”.

### 34.3. Nhiệm vụ B — DFD và ASVS traceability

Vẽ **browser/mobile → ingress gateway → identity/domain APIs → DB/cache**, cùng **worker/queue → data/egress → vendor** và **backup/KMS/CI/audit**. Đối với mỗi trust boundary, ghi:

1. Asset/classification và verified principal/tenant.
2. Threat scenario và integrity/confidentiality/availability impact.
3. ASVS version+exact requirement IDs cần tra từ bản chuẩn.
4. Những yêu cầu local bổ sung khi standard chưa mô tả đủ.
5. Control/PEP và system owner.
6. Negative + positive + fault test, oracle độc lập.
7. Evidence artifact/config/test ID và PASS/FAIL/gap.

Lập ít nhất **12 mappings**. Có thể dùng `v5.0.0-4.1.3` cho trusted intermediary headers và `v5.0.0-4.2.1` cho HTTP framing nếu có đường áp dụng, nhưng **phải tra văn bản và level trước khi nghiệm thu**. Không tự ghi mã `v5.0.0-V8.x.y` bằng suy đoán.

### 34.4. Nhiệm vụ C — Applicability decisions

Lấy các nhóm V1–V17 của ASVS 5.0.0, xác định **các feature thực đang dùng** và quyết định requirements nào có thể N/A:

- Có browser storefront và cookies → UI/session/browser requirements cần được xem.
- Có GraphQL/gRPC → API/service requirements áp dụng; không bỏ vì không có REST route.
- Có file-import worker → các yêu cầu file/hostile-input không tự N/A.
- Không có WebRTC → có thể N/A các yêu cầu WebRTC tương ứng **sau khi xác minh feature scope**.
- Chưa kiểm KMS trong staging → **NOT_TESTED/BLOCKED**, không N/A.
- Legacy worker ngoài release scope nhưng reachable → ghi exclusion/risk; không đếm là verified.

Nêu **rationale, owner và review trigger** cho từng quyết định.

### 34.5. Nhiệm vụ D — Kiểm thử security invariant

Chọn tối thiểu **20 negative/fault tests và sáu positive tests** trong VF-T01–VF-T64, bao gồm:

- JWT issuer/audience/token type và session/logout/revocation.
- Client-supplied tenant/role headers, direct backend and proxy normalization.
- Tenant A→B REST/GraphQL/cache/export/worker paths.
- Invoice/refund state, SoD, idempotency và timeout reconciliation.
- Injection at SQL/OS/DOM/CSV sinks và input size/decompression limits.
- File parser sandbox, egress/SSRF, secrets, CI install trust.
- KMS/TLS/backup/key lifecycle và restore current-state.
- Logs chứa canary secrets/PII, audit access và provider recipients.
- PDP/IdP/KMS/audit outage fail-secure behavior.
- Positive allowed user, worker job, payment, API, webhook, recovery flows.

Mỗi test phải ghi **expected oracle, evidence/actual effects, component/release/config version và coverage gaps**. Một `403` không đủ cho `no unauthorized export`, và scanner không đủ để chứng minh direct DB IAM.

### 34.6. Nhiệm vụ E — Tính coverage nhưng không che Critical FAIL

Giả sử profile có:

| Trạng thái | Số requirement giả định |
| --- | ---: |
| PASS | 80 |
| FAIL | 1 |
| NOT_TESTED | 10 |
| BLOCKED | 4 |
| N/A có lý do | 5 |
| Exception accepted gắn một FAIL | 1 (không cộng vào PASS) |

Nếu `Applicable = 80+1+10+4 = 95`, thì **verified coverage = 80/95 ≈ 84,2%** trong tập applicable đã đánh giá, chứ không phải `(80+5+1)/100`. Đây là bài toán minh họa, **không phản ánh số requirement thực của ASVS 5.0.0**. N/A cần được xác minh và exception chỉ là thuộc tính xử lý finding.

**Bài nâng cao:** Một FAIL trong 95 requirements là **cross-tenant data disclosure** còn 80 PASS có rủi ro thấp. Phê duyệt release chỉ dựa vào `84,2%` có hợp lý không? Hãy định nghĩa **risk-weighted gate, remediation/exception owner và ngày retest**.

### 34.7. Nhiệm vụ F — ADR và assessment report

Viết ADR so sánh:

- Dùng một scanner tự động để báo “ASVS PASS”.
- Checklist thủ công không quản version/risk/evidence.
- ASVS 5.0.0 profile theo risk, traceability, automated+manual+runtime tests, change-aware evidence.

Soạn báo cáo ngắn nhưng đầy đủ: **đã kiểm gì, chưa kiểm gì, requirement nào/N/A tại sao, test environment, limitations, findings, evidence links, exceptions, risk owner, release decision và review triggers**. Tránh khẳng định được OWASP chứng nhận nếu không có căn cứ.

### 34.8. Nhiệm vụ G — Khi ASVS thay phiên bản

Giả định dự án đang dùng 4.0.3 và muốn nâng sang 5.0.0. Tạo một **crosswalk có review**: old version/id/text → new version/id/text → relation (`unchanged/moved/split/merged/modified/removed/added`) → applicability/level delta → control/test/evidence decision. Không dùng một script thay prefix phiên bản hàng loạt rồi giữ `PASS`.

### 34.9. Tự đánh giá

Một lời giải đạt không chỉ kể tên các nhóm ASVS. Nó trả lời **phiên bản/mức/phạm vi nào**, **vì sao áp dụng**, **threat và ranh giới gì**, **control ở đâu**, **test gì với oracle nào**, **bằng chứng của release/config nào**, **khi nào cần đánh giá lại**. Nó không dùng N/A che thiếu kiểm thử và không lấy tỷ lệ PASS cao để bỏ qua một lỗ hổng Critical.

### 34.10. Checklist review trước khi công bố kết quả

1. **Đã xác minh ASVS version/tag với nguồn OWASP chính thức chưa?**
2. **Mỗi requirement ID có version prefix đúng, không tự nhớ số cũ không?**
3. **Các requirement descriptions/levels được lấy từ bản ghim, không từ spreadsheet không kiểm nguồn không?**
4. **Profile chọn target level theo risk với owner và rationale chưa?**
5. **Có ghi application components và trust boundaries trong scope không?**
6. **Browser, REST, GraphQL, gRPC, WebSocket, workers, vendor và admin paths đã inventory chưa?**
7. **Còn direct backend/legacy/origin route hoặc data export nào ngoài scope mà reachable không?**
8. **Security/data classification và quyền tác động CIA đã được mô tả chưa?**
9. **Threat modeling cung cấp scenarios để chọn và bổ sung requirements chưa?**
10. **Có phân biệt ASVS requirement và local security requirement không?**
11. **Mỗi requirement applicable có component/PEP/owner cụ thể không?**
12. **N/A có bằng chứng không có feature/không thuộc scope và reviewer không?**
13. **Không lấy thiếu tool/time/test làm N/A đúng không?**
14. **Exclusions có risk/owner và không tính thành PASS không?**
15. **Authentication kiểm issuer, audience, expiry, token type, key và session state không?**
16. **Authorization được kiểm theo actor×action×resource×tenant×state không?**
17. **Có negative cross-tenant tests qua API, worker, cache, object store và query không?**
18. **Gateway Permit không được dùng thay backend/domain PEP đúng không?**
19. **Client-supplied role/tenant/identity/forwarded headers đã được kiểm chống spoof không?**
20. **Input canonicalization, HTTP parsing, schema và size budgets đã được test không?**
21. **Injection controls được kiểm tại SQL/OS/HTML/DOM/CSV sinks tương ứng không?**
22. **GraphQL/gRPC/WebSocket có per-field/action/message controls và evidence không?**
23. **File uploads/parsers/decompression/worker sandbox có hostile-input tests không?**
24. **Dependencies/CI install scripts/provenance được xem như trust boundaries không?**
25. **TLS/mTLS, KMS/IAM, key rotation và secret handling được kiểm effective không?**
26. **Data minimization/exports/vendors/recipient/destination có proof riêng không?**
27. **Private cache, signed URL, tenant indexes không lộ khi permission đổi không?**
28. **Security logs có đủ actor/action/source decision/version và không raw secrets/PII không?**
29. **Audit query/export/retention có hạn quyền phù hợp không?**
30. **Backup/DR key/grant/deletion restoration được kiểm theo threat model không?**
31. **PDP/IdP/audit/KMS/queue outages có fail-secure contract được test không?**
32. **Rate/quotas/concurrency/resilience có positive user journey tests không?**
33. **DENY tests có kiểm database/queue/storage/vendor no-forbidden-effects không?**
34. **Test oracle có độc lập với authorization implementation và được review không?**
35. **Có kiểm effective permissions trên IAM/DB/network/storage, không chỉ mocks không?**
36. **PASS được nối tới test evidence có release/config/time/scope không?**
37. **Một evidence cũ có trigger đánh giá lại sau thay code/config/IAM không?**
38. **Có phân biệt PASS/FAIL/NOT_TESTED/BLOCKED/N/A/EXCEPTION rõ không?**
39. **Exception có residual risk/owner/expiry/compensating controls và test riêng không?**
40. **Không cộng N/A/exception/untested vào PASS ratio đúng không?**
41. **Có gate chặn Critical FAIL hoặc thiếu evidence rủi ro cao không?**
42. **Có positive tests cho luồng hợp lệ, không coi deny-all là thành công không?**
43. **Đã đối chiếu component/release của evidence với artifact thực deploy chưa?**
44. **CI/CD có source/version/profile/traceability và review gates theo risk không?**
45. **ASVS migration có crosswalk semantics và delta requirements/test không?**
46. **Có trigger re-review khi thêm feature/tenant/vendor/region/identity flow không?**
47. **Report công bố rõ phạm vi, assurance, limitations và residual risks chưa?**
48. **Có nguồn dẫn OWASP chính thức và đúng điều kiện dùng tài liệu/hợp đồng không?**
49. **Runbook có xử lý incorrect PASS/production bypass, revoke, remediation và reassessment không?**
50. **Chủ sở hữu security có thể giải thích vì sao từng Critical control là PASS bằng evidence không?**

## Ghi nhớ

**Dùng ASVS làm nguồn kiểm chứng phù hợp** nghĩa là **ghim phiên bản, chọn mức theo rủi ro, xác định phạm vi và applicability, nối requirement với trust boundary/control/test/evidence rồi báo cáo trạng thái trung thực**. ASVS không phải một scanner, không thay threat model, không tự chứng nhận ứng dụng an toàn, và một tỷ lệ PASS cao không thể xóa một lỗ hổng Critical. Hãy dùng **ASVS 5.0.0 hoặc bản stable được dự án xác minh và phê duyệt**, dẫn chiếu mã có version, bổ sung local requirements cho tenant isolation, async jobs, fail secure, recovery và rủi ro đặc thù. Kiểm thử cả **negative/positive/fault paths, quyền thực tế và no-forbidden-effects**; ghi rõ `NOT_TESTED/N/A/EXCEPTION`, evidence còn hiệu lực ở release nào và trigger cần đánh giá lại. Khi các yêu cầu được nối với **bằng chứng có thể truy nguyên thay vì nhãn xanh trên dashboard**, ASVS trở thành công cụ hữu ích để xác minh những quyết định của **Secure Design Principles** trước và sau triển khai.
