# Thiết kế defense-in-depth layers

**Defense in depth** (*phòng vệ chiều sâu*) là cách thiết kế nhiều cơ chế bảo vệ tại những ranh giới và tầng khác nhau, để một sai sót, một đường bypass hoặc một thành phần bị xâm nhập **không tự động trao cho đối phương toàn bộ tài sản hệ thống**. Lớp phòng vệ cần có vai trò rõ ràng, mức độc lập có thể kiểm chứng và phương án phát hiện, hạn chế, khôi phục khi một lớp không hoạt động. Xếp nhiều công cụ bảo mật vào sơ đồ **chưa đủ** nếu tất cả cùng tin một dữ liệu sai, cùng dùng một credential quá rộng hoặc cùng bị tắt bởi một cấu hình.

Bài **“Thiết kế defense-in-depth layers”** thuộc chương **Thực hành tổng hợp** của module **Secure Design Principles**. Người học sẽ thực hành xây dựng phương án bảo vệ cho một SaaS quản lý hóa đơn nhiều tenant, kết hợp **đặc quyền tối thiểu, mặc định an toàn, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai**.

> **Kết quả cuối:** không chỉ có một sơ đồ với WAF, API Gateway và database. Bạn cần chứng minh được: **tài sản nào được bảo vệ, bởi những lớp nào, trước đường tấn công nào, khi một lớp mất tác dụng thì chuyện gì xảy ra, phép thử nào xác minh và ai phản ứng khi phát hiện vi phạm**.

**Phạm vi:** đây là bài thực hành kiến trúc với cấu hình, dữ liệu và mã giả phục vụ học tập. Các ví dụ không được coi là manifest hay mã production hoàn chỉnh. Thực nghiệm lỗi, quyền trái phép và kiểm tra dữ liệu chỉ thực hiện trên môi trường được ủy quyền với tài khoản/tenant/secret giả.

## Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Lập **data-flow diagram (DFD)**, trust boundary và danh mục tài sản cho API nhiều tenant.
2. Viết security invariants có thể kiểm thử về identity, tenant, phân quyền, dữ liệu, secret, audit và trạng thái lỗi.
3. Đề xuất các lớp bảo vệ từ edge tới workload, domain, database, object storage, queue, control plane và recovery.
4. Phân biệt **primary control, independent backstop, detection và recovery**; nhận diện các lớp có điểm lỗi chung.
5. Áp dụng least privilege, secure defaults, fail-safe semantics và bounded resource usage.
6. Thiết kế mẫu enforcement tại API/domain, data plane, IAM và hạ tầng, tránh tin client tự khai.
7. Viết kiểm thử positive, negative, cross-tenant, fault-injection, rollback và kiểm tra bằng chứng ở nguồn có thẩm quyền.
8. Đánh giá lỗ hổng còn lại, phân công owner, ghi ADR và quyết định Go/No-Go dựa trên security floor.

## 1. Bối cảnh bài thực hành: InvoiceShield

Giả sử nhóm bạn chịu trách nhiệm thiết kế bản nâng cấp bảo mật của **InvoiceShield**, một dịch vụ SaaS quản lý hóa đơn, tệp đính kèm và xuất báo cáo cho nhiều doanh nghiệp.

Các chức năng chính:

- Người dùng đăng nhập và xem hóa đơn của tenant được cấp quyền.
- Kế toán cập nhật hóa đơn theo trạng thái và quyền nghiệp vụ.
- Người dùng tải tệp đính kèm từ bên ngoài để lưu vào hệ thống.
- Người đủ quyền tạo job xuất CSV/PDF, worker xử lý bất đồng bộ.
- Một số thao tác có tích hợp provider thanh toán và dịch vụ email.
- Admin quản lý role, share grant, retention và cấu hình theo phạm vi được phép.

### 1.1. Tài nguyên cần bảo vệ

| Tài sản | Ví dụ | Hậu quả nếu bị xâm phạm |
|---|---|---|
| Identity/session | User access token, session, MFA | Mạo danh hoặc chiếm tài khoản |
| Phân quyền | Role, tenant membership, share grants, PDP policy | Đọc hoặc sửa ngoài quyền |
| Dữ liệu nghiệp vụ | Hóa đơn, nhà cung cấp, số tài khoản, trạng thái thanh toán | Rò dữ liệu, gian lận, mất toàn vẹn |
| Tệp đính kèm | Hợp đồng, ảnh chứng từ, PDF | Malware, data leak, truy cập trái phép |
| Export artifact | CSV/PDF tổng hợp dữ liệu | Rò hàng loạt hoặc phát link quá rộng |
| Secret/credential | DB session, provider API key, signing keys | Truy cập hệ thống khác, tạo giao dịch giả |
| Workload/control plane | Service account, deploy, config, IAM | Mở rộng quyền và vô hiệu hóa lớp bảo vệ |
| Audit evidence | Ai đọc, sửa, export, cấp quyền | Không thể điều tra hoặc phát hiện lạm dụng |
| Availability/recovery | Hàng đợi, backup, capacity, failover | Ngừng dịch vụ, mất dữ liệu, rollback không an toàn |

### 1.2. Các vai trò và fixture giả

| Principal | Tenant | Vai trò | Quyền hợp lệ |
|---|---|---|---|
| `alice` | `alpha` | invoice-viewer | Đọc hóa đơn alpha được cấp |
| `bob` | `alpha` | invoice-editor | Sửa hóa đơn alpha phù hợp state |
| `eve` | `beta` | invoice-viewer | Đọc hóa đơn beta được cấp |
| `ops-admin` | platform | privileged operations | Thao tác đã duyệt và audit; không mặc định đọc mọi nội dung |
| `export-worker` | workload | service identity | Xử lý job được xác minh, không tự chọn tenant |
| `upload-scanner` | workload | scanner identity | Đọc vùng quarantine, không có khóa thanh toán |

Tạo hai hóa đơn test: `inv-alpha-001` có marker `ALPHA_PRIVATE_TEST` và `inv-beta-001` có marker `BETA_PRIVATE_TEST`. Các marker là **chuỗi giả**, không chứa dữ liệu khách hàng hoặc credential thật.

### 1.3. Điều kiện thành công ở mức sản phẩm

Một yêu cầu hợp lệ phải hoạt động bình thường; một user alpha không được truy cập tài sản beta; tệp chưa kiểm tra không thể trở thành public; worker không thể lấy secret ngoài nhiệm vụ; sự cố một phụ thuộc không làm authorization fail-open; các thao tác nhạy cảm có bằng chứng đối soát; và có đường khôi phục không làm sống lại quyền/khóa bị thu hồi.

## 2. Lập sơ đồ kiến trúc và các ranh giới tin cậy

Sơ đồ mục tiêu:

```mermaid
flowchart TD
    U["User / API client"] --> EDGE["TLS Edge + Gateway + Rate Limits"]
    EDGE --> API["Invoice API: Authn + Schema Guards"]
    API --> PEP["Domain PEP: Action + Resource + State"]
    PEP --> PDP["Policy / Identity / Ownership"]
    PEP --> DB[("Database: Tenant Scope + RLS")]
    PEP --> OUT[("Business Transaction + Audit Outbox")]
    API --> UP["Upload API: Quarantine"]
    UP --> QSTORE[("Private Quarantine")]
    QSTORE --> SCAN["Scanner with Isolated Identity"]
    SCAN --> CLEAN[("Approved Private Objects")]
    OUT --> Q["Authenticated Broker"]
    Q --> WORKER["Scoped Export Worker"]
    WORKER --> DB
    WORKER --> ART[("Private Export Artifacts")]
    API --> DL["Authorized Download Gateway"]
    DL --> ART
    WORKER --> SM["Secret Manager / Identity Federation"]
    PEP --> AUD[("Protected Audit Plane")]
    OUT --> AUD
    WORKER --> AUD
    CTRL["Protected Deploy + IAM Control Plane"] --> API
    CTRL --> WORKER
    CTRL --> SCAN
    DB --> BAK[("Encrypted Backup + Recovery")]
```

Đường từ một workload tới service khác phải đi qua **identity và authorization riêng**, không được mặc định tin vì chung VPC/cluster. Trên thực tế, audit outbox cần cơ chế publisher/consumer, và nhiều hành động là bất đồng bộ; sơ đồ đã lược bớt một số bước để giữ trọng tâm.

### 2.1. Đánh dấu trust boundary

| Boundary | Từ đâu → tới đâu | Đầu vào không nên mặc định tin | Control phải có |
|---|---|---|---|
| **B1: Internet → Edge** | Browser/mobile/partner → Gateway | Header, URL, token, body, file | TLS, canonical routing, giới hạn tải, xác thực ở điểm phù hợp |
| **B2: Edge → Domain** | Gateway/API → business service | Claim user/tenant chưa kiểm chứng, resource ID | Authn nguồn tin cậy, PEP, per-resource policy |
| **B3: Domain → DB** | Service → bảng nghiệp vụ | Tenant context, SQL, stale version | Scoped query, RLS/backstop, constraint, transaction |
| **B4: Upload → Scanner** | File từ caller → runtime kiểm tra | MIME, filename, nội dung file | Quarantine, parser isolation, size/format checks |
| **B5: Queue → Worker** | Event/job → consumer | Producer, tenant, actor, ID, retry | Broker authn, job authority, lease/TTL, reauthorization |
| **B6: Worker → Storage** | Workload → file private/export | Object key, ACL, URL | Scoped workload IAM, object policy, protected publication |
| **B7: Workload → Secrets** | Service → secret manager/STS | Workload assertion, requested secret | Issuer/audience verification, per-resource permission |
| **B8: Control/Audit** | Operator/pipeline → config, evidence | Deploy manifest, IAM change, log payload | Separation of duties, approval, policy-as-code, immutable/tamper-evident evidence |
| **B9: Recovery** | Backup/DR → system hoạt động | Schema và security state cũ | Integrity, freshness, revoke preservation, restore tests |

### 2.2. Không chỉ vẽ “mũi tên đi qua WAF”

Với mỗi mũi tên, ghi:

1. Principal nào gửi và nhận?
2. Tài nguyên và action nào?
3. Dữ liệu nào có thể bị sửa bởi caller?
4. Điểm thực thi policy (**PEP**) ở đâu?
5. Cái gì là nguồn sự thật (*authority*)?
6. Nếu dependency không phản hồi thì xử lý thế nào?
7. Có đường tắt khác (legacy API, RPC, queue replay, direct storage) không?
8. Tầng nào là **kiểm soát thứ hai thực sự độc lập** nếu lớp đầu sai?

## 3. Threat modeling: bắt đầu từ đường tấn công, không từ tên sản phẩm

Đội thiết kế chọn những đường tấn công giả định có tác động trực tiếp đến tài sản, không chỉ lập danh sách “WAF, antivirus, encryption”.

### 3.1. Tám đường tấn công mẫu

| ID | Đường tấn công | Tác động mục tiêu | Các lớp phải đối phó |
|---|---|---|---|
| **T1** | Alice đoán ID hóa đơn beta | BOLA / cross-tenant disclosure | Authn → domain authz → tenant DB policy |
| **T2** | Request update bypass guard vì alias v1 | Unauthorized state change | Router review → domain PEP → conditional DB update |
| **T3** | Tệp tải lên kích hoạt parser độc hại | RCE, lấy secret, lateral movement | Size/type → quarantine → isolated scanner → workload IAM/egress |
| **T4** | Message queue giả hoặc replay job cũ | Export trái phép, effect trùng | Producer authn → job DB → lease/TTL → domain guard/idempotency |
| **T5** | Worker bị chiếm và xin secret thanh toán | Credential theft / privilege escalation | Workload identity → secret policy → network/operation scope |
| **T6** | PDP timeout và code fallback Permit | Bypass authorization | Fail-safe default → domain PEP → resource DB backstop |
| **T7** | Link export lộ qua log hoặc CDN | Bulk data leak | Private object → scoped capability/TTL → response/log filtering |
| **T8** | Admin/CI bị chiếm, sửa policy hoặc audit sink | Disable protections, hide traces | Control-plane IAM → approval → policy verification → audit/recovery |

### 3.2. Xem theo STRIDE nhưng không phụ thuộc vào nhãn

| Phân loại | Câu hỏi với InvoiceShield |
|---|---|
| **Spoofing** | User, workload hay producer có thể tự khai principal/tenant? |
| **Tampering** | Request, event, dữ liệu hoặc audit có thể bị sửa trước/ngoài guard? |
| **Repudiation** | Một thay đổi quyền/export đã commit có thể thiếu bằng chứng actor/outcome? |
| **Information disclosure** | IDOR, preview, cache, export, log hoặc storage có thể lộ dữ liệu? |
| **Denial of service** | Batch/GraphQL/upload/queue/retry có thể vượt quota? |
| **Elevation of privilege** | Shared credential, wildcard role, fallback Permit hoặc trust mapping sai? |

**Threat model phải dẫn đến một điều kiện kiểm chứng.** Ghi “có nguy cơ cross-tenant” chưa đủ: phải viết rõ **nhân vật alpha, tài nguyên beta, đường đọc/sửa, kết quả mong đợi và nguồn kiểm tra dữ liệu**.

## 4. Xây dựng security invariants

**Invariant** là điều kiện luôn đúng trên đường thành công, khi lỗi, khi rollback, trên API legacy hoặc worker nội bộ. Nên viết bằng ngôn ngữ có thể chuyển thành automated test.

| Mã | Bất biến | Oracle kiểm thử |
|---|---|---|
| **I1** | Request private không có principal được xác thực không được đọc/ghi | Response + DB + object store |
| **I2** | User alpha không đọc/sửa dữ liệu beta nếu không có grant được xác minh | DB owner, response marker, audit |
| **I3** | Viewer không có quyền cấp role, xóa hoặc hoàn tiền | State/row version, provider reference |
| **I4** | Thiếu context hoặc PDP Indeterminate không tạo Permit | Không có business side effect |
| **I5** | Bất kỳ file nào chưa qua kiểm tra bắt buộc đều không thể tải từ vùng public/approved | Object ACL, state và signed URL |
| **I6** | Worker chỉ xử lý job có producer/job authority, tenant, lease, state và TTL hợp lệ | Job DB, output storage, provider |
| **I7** | Workload report không thể lấy payment/admin secret | Secret manager/IAM negative test |
| **I8** | Không có raw credential/PII nhạy cảm trong telemetry không được phép | Canary marker scan tại sink |
| **I9** | Mutation đặc quyền đã commit có durable audit evidence bắt buộc | DB/outbox/audit reconciliation |
| **I10** | Duplicate/reorder/timeout không gây business effect trùng trái hợp đồng | Job state và provider reconciliation |
| **I11** | Quota/timeout có giới hạn trên cả route trực tiếp và async | Load test giới hạn, worker capacity |
| **I12** | Rollback/failover không hồi sinh token, role, key hoặc policy đã thu hồi | Revoke tests tại mọi verifier |

### 4.1. Viết invariant chính xác

Không đủ:

> “Hệ thống ngăn truy cập trái phép.”

Có thể kiểm thử:

> “Với principal của tenant alpha không có share grant tới invoice beta, không đường REST v1/v2, GraphQL, batch, export, preview, worker hoặc object URL nào trả marker beta hoặc làm thay đổi bản ghi beta; nếu authz không thể xác minh, không phát Permit mới.”

Invariant rõ sẽ trở thành **tiêu chuẩn xuyên qua các lớp phòng vệ**.

## 5. Thiết kế ma trận phòng vệ theo mục tiêu

Một lớp bảo vệ tốt có chức năng cụ thể. **Phòng vệ nhiều lớp không có nghĩa mọi tầng đều phải làm cùng một việc**: một tầng phòng ngừa, tầng khác giới hạn tác động, tầng tiếp theo phát hiện và hỗ trợ khôi phục.

| Mối nguy | Lớp phòng ngừa chính | Lớp dự phòng/giới hạn độc lập | Phát hiện | Phục hồi |
|---|---|---|---|---|
| BOLA cross-tenant | Domain PEP trên object | RLS/tenant-scoped DB role và storage IAM | Deny/abnormal access, tenant tests | Thu hồi share, đối soát truy cập |
| Credential theft | Workload identity + scoped secret policy | Network egress, provider key permissions, TTL | Secret access anomaly | Revoke/rotate và đối soát provider |
| File độc hại | Quarantine + scanner/content validation | Isolated scanner, read-only FS, least-privilege IAM | Scanner findings, abnormal process | Cô lập artifact, rebuild worker |
| Queue replay | Authenticated producer + job DB authority | Idempotency/version/lease & conditional writes | Duplicate/retry metrics | Reconcile, xử lý DLQ |
| API abuse/DoS | Edge quotas/size limits | Domain cost budgets, queue backpressure, worker limits | Rate, latency, saturation alerts | Shed load, scaled recovery |
| Log leak | Field allowlist và không ghi token | Restricted telemetry roles, masking/retention | Marker scan, audit access | Revoke leaked token, redact theo quy trình |
| Audit tampering | Transactional audit intent | Protected store/checkpoints/separation of duties | Reconciliation/integrity alerts | Preserve evidence, restore kiểm chứng |
| Config compromise | Protected deployment/IAM approvals | Admission policy + runtime least privilege | Drift/change audit | Rollback/roll forward giữ revoke |

### 5.1. Primary, backstop, detection và response là bốn việc khác nhau

- **Primary control:** chặn điều kiện ngay tại điểm cần quyết định, ví dụ domain-level authorization.
- **Independent backstop:** hạn chế tác động nếu primary bị bỏ sót, ví dụ DB policy không cho role ứng dụng thấy bản ghi khác tenant.
- **Detection:** nhận biết một nỗ lực hoặc sai lệch, ví dụ audit gap hoặc bất thường đọc secret.
- **Response/recovery:** cô lập, thu hồi, khôi phục dịch vụ và chứng cứ mà không mở quyền.

**WAF không thay per-object authorization; encryption at rest không thay authorization; log không thay enforcement.** Một lớp chỉ có ý nghĩa khi giải quyết đúng đường tấn công.

## 6. Đánh giá tính độc lập của các lớp

Hai control có tên khác nhau vẫn có thể **cùng thất bại**.

### 6.1. Các điểm phụ thuộc chung thường gặp

| Hai lớp tưởng độc lập | Phụ thuộc chung | Hậu quả |
|---|---|---|
| Gateway authz và domain authz | Cả hai tin `X-Tenant-Id` do client gửi | Header giả bypass cả hai |
| API filter và RLS | DB tenant context lấy trực tiếp từ body | Cùng dùng tenant sai |
| WAF và API quota | Cùng cache limiter trả allow khi lỗi | Khi cache outage, cả hai không giới hạn |
| Secret broker và provider policy | Broker có global secret read + provider key toàn quyền | Chiếm broker dẫn tới privilege escalation |
| Audit logger và audit integrity | Cùng operator có quyền sửa/xóa mọi bằng chứng | Attacker có thể xóa dấu vết đồng loạt |
| Rollback app và recovery | Cùng snapshot IAM/revocation cũ | Phục sinh quyền đã thu hồi |

### 6.2. Phương pháp “single-layer failure”

Với mỗi invariant quan trọng:

1. Nêu **một lớp chủ động** có thể bị cấu hình sai hoặc bị bypass.
2. Giữ các lớp còn lại ở cấu hình bình thường.
3. Gửi request mô phỏng vi phạm, kiểm tra tác động thật.
4. Xác nhận một lớp khác có thể **chặn hoặc giới hạn blast radius**.
5. Lặp lại với lớp thứ hai bị lỗi và ghi giới hạn của phương án.

**Không tự cố tình tắt bảo mật production.** Chỉ bơm lỗi trong môi trường được phê duyệt, có dữ liệu giả và phạm vi xác định. Một số control (như integrity ở DB) chỉ kiểm chứng bằng test chuyên biệt thay vì trực tiếp vô hiệu trong hệ thống dùng chung.

### 6.3. Lập bảng independence review

| Invariant | Nếu primary lỗi | Backstop | Có độc lập thật không? | Bằng chứng |
|---|---|---|---|---|
| I2 tenant isolation | Controller quên WHERE tenant | DB RLS theo verified session context | Một phần; cùng app có thể sửa context nếu bị RCE | Runtime RLS negative test |
| I5 quarantine | App trả sai trạng thái | Storage chỉ cho scanner/publisher di chuyển file | Có nếu IAM tách và app không có quyền publish | Direct object access test |
| I7 secrets | Broker logic bị bypass | Secret manager resource policy giới hạn principal | Có nếu broker không có global read | IAM denial & access audit |
| I9 audit | App logger crash | Transactional outbox cùng DB commit | Có với lỗi logger, không với DB compromise toàn phần | Crash-after-commit test |

**Độc lập không phải một nhãn tuyệt đối.** Ghi rõ **threat nào** được lớp thứ hai giải quyết và **threat nào vẫn phá được cả hai**.

## 7. Tầng 1 — Edge: giới hạn đầu vào nhưng không quyết định quyền nghiệp vụ

Ở cửa vào từ Internet, cần:

- TLS và kiểm tra hostname/certificate phù hợp với client/server.
- Route/method/content-type/host normalization thống nhất giữa proxy và backend.
- Giới hạn body, file upload, header, query và thời gian xử lý.
- Rate limit/quota theo principal, tenant, action và chi phí thực, chống lạm dụng nhiều IP/client.
- Chặn một số mẫu request không hợp lệ, exploit phổ biến bằng các biện pháp phù hợp.
- Bảo vệ ingress, trust proxy headers và CORS theo đúng vai trò.
- Dùng error response không lộ stack, token, path hệ thống hoặc dữ liệu tenant khác.

### 7.1. Một request bị WAF bỏ lọt không được tự đọc dữ liệu

WAF không biết đầy đủ quan hệ `Alice–tenant–invoice`. Ngay cả khi một request có cú pháp bình thường, **domain PEP phải kiểm tra quyền trên resource**. Tương tự, CORS hạn chế hành vi trình duyệt; nó không thay authorization đối với client gọi trực tiếp.

### 7.2. Những test ở tầng edge

| Ca | Đầu vào | Kỳ vọng |
|---|---|---|
| Oversized upload | Tệp giả vượt mức cho phép | Reject trước xử lý tốn kém, không tạo object public |
| Duplicate tenant header | Nhiều giá trị mâu thuẫn | Không biến header thành nguồn quyền |
| Route alias v1 | Gọi endpoint legacy | Vẫn có authn/authz; không bypass |
| Method ngoài hợp đồng | Gọi update qua GET/override nếu được bật | Không thực thi mutation trái policy |
| Rate limit bị lỗi dependency | Limiter không phản hồi | Áp hành vi có giới hạn theo policy, không mở toàn bộ |
| Error path | Parse request sai | Không lộ secret/stack trong response hoặc log |

## 8. Tầng 2 — Xác thực, session và trust của danh tính

Một hệ thống phòng vệ nhiều lớp không nên dùng một loại principal cho mọi quyết định:

- **End-user identity:** user đăng nhập, có MFA/step-up khi action yêu cầu.
- **Workload identity:** API/worker có credentials được xác minh theo workload, audience và trust.
- **Delegated identity:** một service hành động thay user qua grant có scope/TTL.
- **Control-plane identity:** operator và CI có quyền thay deploy/policy trong phạm vi được duyệt.

### 8.1. Những điều phải kiểm tra

| Bằng chứng | Yêu cầu |
|---|---|
| Token issuer/signature | Tin đúng nguồn, thuật toán và khóa trong allowlist |
| Audience/expiry | Dành đúng service; trong thời hạn và chưa bị revoke theo policy |
| Session state | Logout/revoke/step-up có hiệu lực theo mức rủi ro |
| Principal origin | Không tin `X-User-Id`/`X-Role` do caller tự khai |
| Workload principal | Không nhầm mTLS service identity với quyền đọc tài nguyên của tenant |
| Delegation | Có actor gốc, mục đích, phạm vi và thời hạn được xác minh |

**Authentication thành công chỉ trả lời “ai đang gọi”.** Các bước tiếp theo mới quyết định người đó có quyền gì trên hóa đơn cụ thể.

## 9. Tầng 3 — Domain authorization và dữ liệu có thẩm quyền

Tại domain service, một quyết định nên nhận tối thiểu **principal, action, resource và context**. Một chức năng tạo export có thể đòi quyền rộng hơn chức năng đọc một hóa đơn; một role `viewer` không tự được phép export hàng loạt.

### 9.1. Tránh BOLA/IDOR

**Không an toàn:**

```typescript
// Minh họa lỗ hổng: chỉ xác thực nhưng không ràng buộc resource.
async function getInvoiceUnsafe(
  principal: VerifiedPrincipal,
  invoiceId: string
) {
  return invoiceRepository.findById(invoiceId);
}
```

**Hướng an toàn hơn:**

```typescript
type Decision =
  | { kind: "PERMIT"; policyVersion: string }
  | { kind: "DENY"; reason: string }
  | { kind: "INDETERMINATE"; cause: string };

async function getInvoiceFor(
  principal: VerifiedPrincipal,
  invoiceId: string
): Promise<AuthorizedInvoiceView> {
  const invoice = await invoiceRepository.findForTenant({
    id: invoiceId,
    tenantId: principal.tenantId
  });
  if (!invoice) throw new NotFoundError();

  let decision: Decision;
  try {
    decision = await policy.evaluate({
      principal, action: "invoice.read", resource: invoice
    });
  } catch {
    decision = {
      kind: "INDETERMINATE",
      cause: "POLICY_UNAVAILABLE"
    };
  }

  if (decision.kind === "DENY") throw new ForbiddenError();
  if (decision.kind !== "PERMIT") throw new ServiceUnavailableError();

  return authorizedInvoiceProjection(principal, invoice);
}
```

Ví dụ là **mã giả không chạy độc lập**; trong hệ thống có sharing cross-tenant hợp lệ, cần thêm grant được xác minh thay vì bỏ tenant filter. Type `VerifiedPrincipal` không tự chứng minh việc runtime đã xác minh token. Mã thật còn cần xử lý input, cache, transaction, audit và lỗi DB.

### 9.2. Tránh TOCTOU và state transition sai

Với mutation nhạy cảm:

1. Xác minh principal và quyền trên resource/state.
2. Thực hiện **conditional update** dựa trên tenant, version và trạng thái kỳ vọng.
3. Kiểm tra affected rows đúng; không dùng record snapshot đã cũ để ghi đè.
4. Ghi audit intent trong cùng transaction nếu bắt buộc.
5. Đối soát event và side effect bên ngoài theo hợp đồng.

**Đừng coi HTTP 403 là bằng chứng an toàn nếu DB đã UPDATE trước khi guard chạy.** Test phải đọc lại row version và dữ liệu thật.

## 10. Tầng 4 — Database RLS như một lớp backstop có giới hạn

Một ví dụ cho hệ thống sử dụng PostgreSQL là **row-level security (RLS)**: ngoài kiểm tra quyền ở API/domain, DB có thể từ chối truy vấn chạm vào bản ghi ngoài tenant của session. Lớp này có ích nếu lập trình viên quên điều kiện `WHERE tenant_id` ở một query.

### 10.1. SQL minh họa

```sql
-- SQL minh họa cho PostgreSQL, không phải migration production.
CREATE TABLE invoices (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    version bigint NOT NULL DEFAULT 1,
    status text NOT NULL,
    amount numeric(18, 2) NOT NULL
);

-- Role app_runtime phải không là superuser, không có BYPASSRLS,
-- không sở hữu bảng và không có quyền thay policy.
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY invoices_select_tenant
ON invoices FOR SELECT TO app_runtime
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);

CREATE POLICY invoices_update_tenant
ON invoices FOR UPDATE TO app_runtime
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);
```

**Điều kiện bắt buộc để ví dụ có ý nghĩa:**

- Session context `app.tenant_id` phải được lấy từ principal đã được xác minh, không từ field caller tùy ý.
- Transaction/pool phải đặt và dọn context đúng; không để tenant alpha “rơi” sang request beta.
- RLS chỉ bảo vệ những role/bảng có policy được áp; superuser và role có `BYPASSRLS` có thể vượt qua, và owner còn có những khả năng quản trị khác. Không cấp các quyền đó cho runtime.
- Cấu hình không có hoặc sai tenant context phải **không cấp dữ liệu**, kể cả khi query phát sinh lỗi; không fallback bỏ RLS.
- Function, view, stored procedure hoặc job dùng elevated role có thể có hành vi khác; cần review thực tế.
- RLS **không thay action/field-level authorization**, không chặn mọi SQL injection nếu attacker có thể thực thi lệnh có quyền chỉnh session context.

### 10.2. Thiết lập tenant context trong transaction

```typescript
// Pseudocode. DB wrapper cần dùng một connection/transaction thật,
// bảo đảm session context không rò giữa requests khi pooling.
async function withTenantTransaction<T>(
  principal: VerifiedPrincipal,
  work: (tx: SafeTenantTransaction) => Promise<T>
): Promise<T> {
  if (!principal.tenantId) throw new ForbiddenError();

  return db.transaction(async (tx) => {
    // SET LOCAL semantics: context chỉ cho transaction hiện tại.
    await tx.setLocalTenantIdFromVerifiedPrincipal(principal.tenantId);
    return work(tx);
  });
}
```

Đây là abstraction, không phải hướng dẫn truyền giá trị tenant qua nối chuỗi SQL. Wrapper thật phải dùng API an toàn, xử lý pool/transaction và có test kết nối tái sử dụng. RLS giúp giới hạn **lỗi quên filter**, nhưng nếu application runtime bị chiếm hoàn toàn hoặc có query injection cho phép sửa context, tầng này có thể không độc lập như kỳ vọng.

### 10.3. Negative test cho RLS

| Kịch bản | Kỳ vọng |
|---|---|
| Query không có điều kiện tenant ở app | RLS không trả hóa đơn khác tenant |
| Context session trống/null | Không trả dữ liệu, không tự wildcard |
| Reuse connection alpha → beta | Không còn context alpha khi chạy beta |
| App role cố đổi table policy | Bị từ chối bởi DB privileges |
| App role cố chọn trực tiếp bảng admin | Bị từ chối nếu không được grant |
| Service dùng elevated role | Được cảnh báo và kiểm tra phạm vi đặc biệt; không đánh đồng với app runtime |

## 11. Tầng 5 — Object storage, quarantine và bảo vệ tệp

Upload là đường dữ liệu có mức tin cậy thấp: file có thể mạo MIME, có payload độc, quá lớn hoặc chứa định dạng parser phức tạp.

### 11.1. State machine của tệp

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> QUARANTINED: Private object created
    QUARANTINED --> SCANNING: Scanner lease
    SCANNING --> REJECTED: Malicious / invalid
    SCANNING --> APPROVED: Verified content policy
    SCANNING --> UNKNOWN: Scanner unavailable
    UNKNOWN --> SCANNING: Bounded retry
    APPROVED --> PUBLISHED: Authorized metadata + ACL
    REJECTED --> DELETED: Retention policy
    PUBLISHED --> REVOKED: Sharing/access removed
```

**Invariant:** không có đường từ `RECEIVED` hoặc `UNKNOWN` tới `PUBLISHED` nếu thiếu verification bắt buộc. Một upload trả 202/accepted không có nghĩa file được phép tải công khai.

### 11.2. Các lớp cần phối hợp

| Lớp | Vai trò |
|---|---|
| API input guard | Giới hạn kích thước, loại file, quota, filename và metadata |
| Quarantine store | Object private, không cấp download cho user |
| Isolated scanner | Dùng identity chỉ có quyền đọc quarantine/ghi kết quả, giới hạn CPU/memory/egress |
| Content validation | Xác định định dạng và loại nội dung theo policy, không tin MIME client |
| Publisher | Chỉ có quyền chuyển hoặc đánh dấu file đã đạt kiểm tra |
| Storage IAM/ACL | Chặn direct object access ngoài policy ngay cả khi API sai |
| Download gateway | Authorization theo owner/tenant/share, capability TTL ngắn phù hợp |
| Audit/recovery | Theo dõi trạng thái, khả năng thu hồi link/cô lập artifact |

### 11.3. Các ca kiểm chứng

- File giả mạo MIME và extension không được publish vì tên file đẹp.
- Scanner timeout không làm file trở thành public.
- User alpha không tải được object beta khi biết chính xác key.
- Link đã hết hạn hoặc share bị revoke được xử lý đúng theo chính sách và khả năng backend.
- Scanner bị RCE không có quyền đọc DB production hoặc secret thanh toán.
- CDN/cache không phục vụ file private cho principal khác do cache key thiếu scope.

**Signed URL là một bearer capability trong phạm vi của nó.** Nếu URL bị lộ, người sở hữu có thể tải trong thời gian/điều kiện hiệu lực; vì thế cần giới hạn object/operation/TTL, bảo vệ việc phát URL và đánh giá khả năng thu hồi/cache.

## 12. Tầng 6 — Queue, job và worker bất đồng bộ

Khi người dùng yêu cầu export, API có thể đã thực hiện authentication/authorization trước khi tạo job. Nhưng **quyền và dữ liệu có thể thay đổi trong thời gian job chờ**, và message có thể bị gửi lại. Không nên giả định một message “đến từ queue nội bộ” là một lệnh đã được cấp quyền vĩnh viễn.

### 12.1. Luồng export an toàn

```mermaid
sequenceDiagram
    autonumber
    actor U as User alpha
    participant API as Export API
    participant POL as Resource Policy
    participant DB as Job DB + Outbox
    participant Q as Broker
    participant W as Export Worker
    participant S as Private Storage
    U->>API: POST /exports for inv-alpha-001
    API->>POL: Principal + export action + resource
    POL-->>API: PERMIT
    API->>DB: Commit scoped job + audit intent
    DB-->>API: Durable job ID
    API-->>U: 202 Accepted, not completed
    DB->>Q: Publish job reference
    Q->>W: Deliver (possibly more than once)
    W->>DB: Claim lease, check state, tenant, expiry
    W->>POL: Revalidate required constraints
    POL-->>W: Permitted under job policy
    W->>S: Write private artifact
    W->>DB: Commit verified outcome + audit
```

### 12.2. Kiểm soát theo từng lớp

| Lớp | Mục tiêu | Bằng chứng |
|---|---|---|
| API/Domain | Chỉ tiếp nhận job nếu actor đủ quyền | Policy decision và job DB |
| DB/outbox | Ghi intent bền vững trước khi báo Accepted | Transaction và outbox record |
| Broker | Xác thực producer/consumer, giới hạn queue access | Broker ACL, workload identity |
| Worker | Job thuộc scope, lease hợp lệ, chưa hủy, version phù hợp | State machine, job version |
| Domain recheck | Quyền và resource state còn phù hợp với policy | Policy result theo thời điểm |
| Idempotency | Duplicate delivery không lặp business effect | Unique command key, provider reference |
| Storage | Artifact private cho tenant/job đúng | ACL, object metadata, download policy |
| Audit | Accepted/Completed/Failed khớp state thật | Reconciliation giữa DB/outbox/audit |

### 12.3. Job envelope không phải giấy cấp quyền

```json
{
  "schema_version": 2,
  "job_id": "job-alpha-42",
  "command_id": "cmd-alpha-42",
  "resource_ref": "inv-alpha-001",
  "requested_action": "invoice.export",
  "issued_at": "2026-12-03T04:00:00Z"
}
```

Các field trong message là **dữ liệu phải xác minh**, kể cả khi message chứa `tenant_id` hoặc `actor_id`. Worker nên tra record bền vững từ nguồn có thẩm quyền, kiểm tra người phát job và chính sách reauthorization đã được duyệt. Không chuyển raw access token của user vào queue để “dùng tiếp cho tiện”.

### 12.4. Xử lý duplicate, retry và trạng thái không xác định

```text
SUBMITTED -> QUEUED -> RUNNING -> VALIDATING -> COMPLETED
                 |          |          |
                 |          v          v
                 +----> UNKNOWN --> RECONCILED
                            |
                            v
                          FAILED
```

Một lần timeout từ payment provider hoặc storage **không chứng minh bên kia chưa thực thi**. Dùng command/idempotency key theo tenant/action/resource và đối soát nguồn authority trước khi retry side effect; không tự tạo giao dịch mới mỗi lần nhận lại message. Trạng thái `UNKNOWN` cần giới hạn, người chịu trách nhiệm và runbook, không ép thành `COMPLETED` cho dashboard đẹp.

### 12.5. Mã giả kiểm tra job

```typescript
async function executeExportJob(
  workload: VerifiedWorkloadPrincipal,
  jobId: string
) {
  const job = await jobs.claimWithLeaseAndVersion(jobId);
  if (!job) return;

  await requireWorkerPermission(workload, "export.execute", job);
  await requireJobStillValid(job); // tenant, state, TTL, revocation
  await authorizeExportForApprovedContext(job);

  const artifact = await renderWithinBoundedResources(job);
  await validateExportArtifact(artifact, job);

  await publishPrivateArtifactAndRecordOutcome({
    jobId: job.id,
    artifact,
    idempotencyKey: job.commandId
  });
}
```

Đây là mã **mô tả thứ tự trách nhiệm**, chưa xử lý đầy đủ transaction, external storage consistency, crash/retry và audit. Điểm quan trọng là worker không tin raw payload từ broker như bằng chứng cấp quyền.

## 13. Tầng 7 — Workload identity, secret và đặc quyền tối thiểu

Mỗi workload chỉ nhận danh tính, secrets và role cần thiết:

| Workload | Quyền cần | Quyền phải bị loại |
|---|---|---|
| `invoice-api` | Query/mutation trong domain được phép, audit intent | Secret thanh toán, cluster-admin, storage public-write |
| `export-worker` | Đọc job hợp lệ, dữ liệu scoped, ghi artifact private | Đổi IAM, đọc secret toàn hệ thống |
| `upload-scanner` | Đọc quarantine, ghi verdict ở scope cụ thể | Đọc DB tài chính, gọi payment provider |
| `notification-worker` | Đọc event/thông tin đủ để gửi thông báo | Secret của DB admin/payment |
| `migrator` | Grant tạm thời cho migration đã duyệt | Quyền vận hành vĩnh viễn sau job |

### 13.1. Phân biệt ba quyền

1. **Workload authentication:** xác nhận service/job nào đang gọi.
2. **Infrastructure secret authorization:** identity đó được lấy secret/resource nào.
3. **Business authorization:** operation cụ thể trên invoice/tenant có được phép không.

Một `export-worker` có token hợp lệ để đọc secret manager **không tự có quyền export tất cả hóa đơn**. Một API đã xác minh user cũng không được phát credential DB quản trị cho client.

### 13.2. Ví dụ quyền truy cập secret dạng ý tưởng

```json
{
  "rule_id": "invoice-export-worker-read",
  "principal": "workload:invoices/export-worker",
  "environment": "production",
  "actions": ["secret.read"],
  "resources": ["invoices/production/export-readonly-db"],
  "constraints": {
    "require_verified_identity": true,
    "issuer": "approved-workload-issuer",
    "audience": "approved-secrets-exchange",
    "maximum_session_seconds": 900
  }
}
```

Đây là **policy minh họa**, không phải cú pháp của một cloud cụ thể. Trong triển khai thật, các thuộc tính principal/environment phải được **xác minh từ issuer/trust chain và deployment policy**, không lấy từ JSON do workload tự khai.

### 13.3. Secret lifecycle

- Không nhúng secret vào mã nguồn, image, script cài đặt, event hoặc log.
- Dùng workload federation hoặc một phương án cấp credential có authority phù hợp.
- Giới hạn quyền đọc/ghi/xóa secret theo resource và action.
- Kiểm tra issuer, audience, signature, expiry, subject và điều kiện liên kết.
- Quản lý rotation, lease/session TTL và cache, tránh dùng khóa hết hạn.
- Khi thu hồi identity, xem xét cả session đã phát và downstream key còn hiệu lực.
- Tách quyền deploy image khỏi quyền đọc production secrets.
- Có audit secret access/policy changes **không chứa plaintext**.

**Workload identity giảm nhu cầu shared static key nhưng không biến các token thành dữ liệu công khai.** Nếu process bị chiếm, attacker có thể sử dụng credential còn hiệu lực trong phạm vi được cấp; hạn chế blast radius là mục tiêu chính.

## 14. Tầng 8 — Network segmentation, egress và workload isolation

Khi một container bị xâm nhập, các lớp network và runtime có thể giảm khả năng gọi service khác, truy cập metadata hoặc làm cạn tài nguyên. Tuy nhiên, **network isolation không thay resource authorization**.

### 14.1. Chính sách default deny trên Kubernetes

```yaml
# Ví dụ Kubernetes NetworkPolicy có tính minh họa.
# Khi áp dụng, phải thêm policy ingress/egress cần thiết theo workload,
# kiểm tra CNI thực thi và không tự khóa các dependency quan trọng.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-export-worker
  namespace: invoices
spec:
  podSelector:
    matchLabels:
      app: export-worker
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

Manifest này **không phải cấu hình production đủ chạy**: nó chặn cả DNS, broker, secret manager và database nếu chưa có những allow rules bổ sung. Cần tạo các policy hẹp dựa trên dependency đã được duyệt và **kiểm thử hiệu lực thực tế**. Kubernetes NetworkPolicy không phải firewall hoàn chỉnh cho mọi giao thức, nền tảng hay đường mạng; behavior phụ thuộc network plugin/CNI.

### 14.2. Hardening một worker

```yaml
# Một phần manifest minh họa, chưa chứa đầy đủ metadata/deployment.
spec:
  serviceAccountName: export-worker
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: export-worker
      image: registry.example.invalid/export-worker@sha256:REPLACE_ME
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "1"
          memory: "512Mi"
```

Nếu workload cần token để nhận identity, có thể dùng **projected token có audience riêng**, với trust ở bên nhận được kiểm chứng, thay vì tự động mount mọi token. Cần bổ sung volume writable tối thiểu nếu worker cần chỗ làm việc; `readOnlyRootFilesystem` không có nghĩa không thể ghi lên mọi volume.

### 14.3. Kiểm tra blast radius

| Giả định bị chiếm | Điều cần chứng minh |
|---|---|
| `upload-scanner` bị RCE | Không đọc secret payment; không truy cập DB admin hoặc control plane |
| `export-worker` bị chiếm | Không sửa policy IAM hay ghi bucket public |
| `invoice-api` bị SSRF | Không lấy credential quyền rộng từ metadata endpoint |
| `notification-worker` bị chiếm | Không đọc data store toàn hệ thống |
| Một Pod chiếm CPU/memory | Quota/limit/backpressure hạn chế DoS lan rộng |

Tùy mức đe dọa, namespace/network/Pod isolation **không đủ** đối với code hoàn toàn không tin cậy; có thể cần sandbox hoặc VM riêng. Đánh giá phải dựa trên **quyền thực** và khả năng leo thang, không chỉ tên công nghệ.

## 15. Tầng 9 — Audit, telemetry và phát hiện sai lệch

Một hệ thống có nhiều lớp chặn nhưng **không biết khi nào guard bị bypass** khó vận hành an toàn. Cần tách:

- **Audit evidence:** sự kiện có nghĩa vụ giữ, ví dụ cấp quyền, export, thay đổi IAM, side effect đã commit.
- **Security telemetry:** failed access, policy timeout, quota abuse, secret request bất thường.
- **Diagnostic tracing/logging:** phục vụ tìm lỗi nhưng không mặc định đủ và nguyên vẹn như audit.

### 15.1. Event mẫu không lộ credential

```json
{
  "event_type": "invoice.export.job_accepted",
  "event_id": "evt-alpha-101",
  "actor_ref": "user:alice",
  "tenant_ref": "alpha",
  "resource_ref": "inv-alpha-001",
  "action": "invoice.export",
  "decision": "PERMIT",
  "policy_version": "export-policy-v7",
  "command_id": "cmd-alpha-42",
  "outcome": "ACCEPTED",
  "correlation_id": "flow-42"
}
```

Không ghi raw bearer token, password, private key, signed URL hay đầy đủ nội dung hóa đơn vào audit/log trừ khi có yêu cầu đặc biệt được phê duyệt; thông thường dùng **tham chiếu, outcome và metadata vừa đủ**.

### 15.2. Lỗ hổng audit khi side effect đã commit

Một anti-pattern:

```typescript
// Không an toàn cho event bắt buộc nếu log/send thất bại.
await database.changeInvoiceStatus(command);
await auditClient.send({ action: "invoice.status.changed" });
```

Nếu service crash sau commit trước khi gửi audit, có thể mất bằng chứng. Với action bắt buộc audit, một mẫu phù hợp là **lưu thay đổi nghiệp vụ và audit intent trong cùng local transaction**.

```sql
-- SQL định hướng; transaction, authz và unique constraints
-- cần được triển khai và kiểm thử theo DB thật.
BEGIN;

UPDATE invoices
SET status = :new_status, version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = :expected_status
  AND version = :expected_version;

-- Chỉ tiếp tục khi UPDATE tác động đúng một dòng.
INSERT INTO audit_outbox (
  event_id, event_type, actor_ref, tenant_ref,
  resource_ref, command_id, outcome
) VALUES (
  :event_id, 'invoice.status.committed',
  :verified_actor_ref, :verified_tenant_id,
  :invoice_id, :scoped_command_id, 'COMMITTED'
);

COMMIT;
```

SQL là **minh họa**, chưa tự bảo đảm kiểm tra số dòng: code transaction phải rollback nếu số hàng bị update không chính xác, nếu audit insert thất bại hoặc điều kiện authorization không còn hợp lệ. Publisher gửi outbox sau commit có retry/dedupe; cần phát hiện backlog, schema lỗi và đối soát với state thực.

### 15.3. Audit không tự đáng tin chỉ vì được ghi

Kiểm tra:

- Actor, workload, tenant, action và resource đến từ nguồn đã xác thực.
- `ACCEPTED` không bị ghi thành `COMPLETED` khi job chưa xong.
- Producer không có quyền tự sửa/xóa toàn bộ bằng chứng.
- Audit query không rò dữ liệu tenant khác.
- Có phương án detect missing event bằng **nguồn commit độc lập**, không chỉ đếm số log đã nhận.
- Retention, archive, backup, restore, key rotation và quyền điều tra được xác minh.
- Khi audit sink lỗi, event bắt buộc có durable intent hoặc action nhạy cảm bị chặn theo policy.

## 16. Tầng 10 — Availability, fail-safe và chống lỗi lan truyền

**Phòng vệ chiều sâu bao gồm cách hệ thống thất bại.** Một control chỉ đúng khi mọi dependency luôn hoạt động sẽ tạo động lực tắt bảo vệ lúc sự cố.

### 16.1. Ma trận hành vi theo loại lỗi

| Failure mode | Hành vi không an toàn | Hành vi phù hợp hơn |
|---|---|---|
| PDP timeout | `return true`, bỏ authz | Không thực thi action nhạy cảm; trả unavailable/đợi |
| Token/JWKS lỗi | Chấp nhận token không verify | Chỉ dùng trust material hợp lệ theo policy hoặc không cấp quyền |
| DB RLS context thiếu | Query với global role để cứu request | Không query dữ liệu riêng; báo lỗi an toàn |
| Scanner outage | Auto-approve upload | Giữ quarantine và bounded retry |
| Queue broker down | Trả completed dù chưa ghi job | Lưu intent bền vững hoặc không tiếp nhận |
| Object store lỗi | Phát signed URL không có artifact | Job pending/failed đúng nghĩa, không lộ file |
| Secret manager down | Dùng shared root key trong image | Giảm dịch vụ, không thực hiện thao tác cần credential |
| Audit outbox insert fail | Bỏ audit, tiếp tục thay role | Rollback/chặn theo nghĩa vụ audit |
| Rate limiter down | Mở traffic vô hạn | Giới hạn ở tầng khác hoặc giảm tải theo rủi ro |
| Provider timeout sau side effect | Tự gửi lại lệnh với key mới | Giữ UNKNOWN, reconcile theo idempotency |
| Region failover | Khôi phục snapshot cũ có quyền đã revoke | Preserve revocation/security state |

### 16.2. Graceful degradation theo action

Khi payment provider không sẵn sàng, người dùng có thể vẫn xem hóa đơn được phép, nhưng không được báo “đã thanh toán”. Khi scanner lỗi, API có thể tiếp nhận tệp vào quarantine nếu cơ chế đó vẫn an toàn, nhưng không công bố nội dung. Khi PDP không đưa Permit, không có cơ chế “cho qua tạm”.

### 16.3. Bounded retries và circuit breaker

- Timeout/deadline theo action và dependency.
- Retry budget có backoff/jitter, không lặp vô hạn.
- Idempotency cho job và side effect.
- Circuit breaker chỉ ngừng hành động quá tải; không biến lỗi quyền thành Permit.
- Backpressure và quota theo tenant/workload để giới hạn blast radius.
- Trạng thái Unknown có owner và reconciliation.

## 17. Tầng 11 — Supply chain và control plane

Một ứng dụng có RBAC đúng nhưng deployment pipeline có thể bị chiếm để gắn `cluster-admin` hoặc thêm sidecar đọc secrets vẫn không an toàn. Cần bảo vệ **quyền thay đổi các lớp phòng vệ**.

### 17.1. Các control của chuỗi triển khai

| Tầng | Câu hỏi kiểm tra |
|---|---|
| Source/review | Ai được merge code thay authz, policy, secret grant? Có review theo rủi ro? |
| Dependencies | Có kiểm soát nguồn thư viện và dependency update, vulnerabilities? |
| Build artifact | Có provenance, digest và quyền publish riêng? |
| CI/CD principal | Runner có được đọc secret production không? |
| Admission/deploy | Có chặn workload dùng SA/role hoặc image ngoài chính sách? |
| Runtime config | IAM/network/audit/retention changes có approval và drift detection? |
| Break-glass | Quyền khẩn cấp có TTL, approval/justification và audit? |
| Rollback | Bản rollback có giữ security floor, revocation và schema mới? |

### 17.2. Chống sửa policy bằng chính người bị policy kiểm soát

Nếu người viết ứng dụng có thể tự gán role quản trị, tắt audit và thay trust policy production mà không có phê duyệt độc lập, nhiều lớp defense in depth có thể bị vô hiệu bởi một tài khoản. **Separation of duties** và kiểm tra control-plane changes là một lớp khác bản chất với API authorization.

### 17.3. Kiểm chứng CI cho secure defaults

Một gate tự động có thể phát hiện:

- Route private mới không gắn kiểm tra identity/authorization theo contract.
- Pod dùng privileged mode, hostNetwork/hostPath ngoài nhu cầu.
- IAM policy cho `Action: "*"` và `Resource: "*"` không có ngoại lệ được duyệt.
- Storage bucket/object public trái phân loại.
- Secret/token xuất hiện trong code/config/log mẫu.
- Network ingress/egress rộng ngoài allowlist.
- Ứng dụng tắt audit hoặc bật `skipAuthorization`.

**Static scan không thay runtime verification.** Một Kubernetes NetworkPolicy đúng cú pháp vẫn cần CNI thực thi; một policy-as-code PASS không chứng minh client không gọi trực tiếp một service khác.

## 18. Tầng 12 — Backup, khôi phục và giữ nguyên trạng thái bảo mật

Phòng vệ chiều sâu cũng phải ngăn dữ liệu mất và giảm hậu quả sau sự cố. Backup/restore có thể vô tình **khôi phục role, token, khóa hoặc object đã thu hồi**.

### 18.1. Thiết kế recovery

- Backup và bản sao được mã hóa theo phân loại, quyền restore/đọc tách biệt.
- Kiểm thử khả năng khôi phục dữ liệu, schema, index, policy và audit cần thiết.
- Có RPO/RTO phù hợp được phê duyệt theo giá trị tài sản, không tự đặt một con số chung.
- Có quy tắc reconcile state mới sau restore, nhất là revocation epoch, IAM và secret version.
- Không tự bật endpoint legacy không còn security floor khi rollback.
- Có thể cô lập tenant/file/job liên quan sự cố mà không xóa audit evidence.
- Có drill bảo đảm người vận hành **không cần bỏ authn/authz** để khôi phục dịch vụ.

### 18.2. Recovery test mẫu

1. Tạo user có quyền đọc invoice alpha.
2. Ghi snapshot kiểm thử.
3. Thu hồi share grant hoặc session.
4. Khôi phục một bản sao dữ liệu ở môi trường cô lập.
5. Xác minh tầng authorization và verifier vẫn biết quyền/session **đã bị thu hồi** theo policy authority.
6. Kiểm tra audit và object storage không hồi sinh download capability ngoài thời hạn.

**Restore một snapshot toàn hệ thống nguyên trạng có thể không phải phương án an toàn.** Với state bảo mật cần tính mới, phải áp các event/epoch có authority sau thời điểm snapshot hoặc chọn roll forward theo runbook.

## 19. Work breakdown: cách thực hiện bài thực hành

Đừng bắt đầu bằng việc viết manifest WAF. Đầu tiên cần bảo đảm các giả định bảo mật được ghi thành tài liệu và phép thử.

| Chặng | Công việc chính | Sản phẩm cần giao |
|---|---|---|
| **A** | Lập tài sản, user, data flow, trust boundary | Sơ đồ hệ thống và boundary table |
| **B** | Phân tích attacker và failure modes | Threat register T1–T8 và biến thể |
| **C** | Viết invariants và security floor | Danh sách I1–I12 và test oracles |
| **D** | Thiết kế preventive/backstop/detect/recover | Defense layer matrix và dependency map |
| **E** | Viết policy/code/config minh họa | API authz, DB RLS, storage, queue/IAM, outbox |
| **F** | Xây automated positive/negative/fault tests | Test catalog và evidence |
| **G** | Thử lỗi từng lớp, kiểm tra điểm lỗi chung | Fault-injection report, residual risks |
| **H** | Quyết định phát hành và ứng cứu | ADR, Go/No-Go, runbook, backlog |

Tất cả sản phẩm trên có thể được mô tả ngay trong bản thiết kế; không bắt buộc phải triển khai một cloud thật nếu không có môi trường được phép. Tuy nhiên nếu **tuyên bố một control đã hoạt động**, phải có bằng chứng runtime phù hợp.

### 19.1. Định nghĩa Done cho từng chặng

- **A:** mọi đường đọc/ghi/export/upload/worker/control plane đã được kiểm kê.
- **B:** mỗi threat có actor, tài sản, trigger, tác động và owner.
- **C:** không có invariant chỉ viết chung chung “an toàn”.
- **D:** mỗi threat quan trọng có primary, backstop, detection, recovery; biết common-mode failure.
- **E:** policy và mã giả có giải thích ràng buộc, không trình bày skeleton là production-ready.
- **F:** test có oracle độc lập, bao gồm data/state thật.
- **G:** lỗi một lớp đã được mô phỏng an toàn, kết quả và giới hạn được ghi nhận.
- **H:** không còn blocker critical, có residual risk và quyết định rõ.

## 20. Bài thực hành A — Vẽ hai luồng và tìm đường bypass

**Yêu cầu:** vẽ tối thiểu hai luồng:

1. **Đọc invoice private:** client → gateway → API → domain policy → DB → projection → response.
2. **Upload và export:** client → upload quarantine/scanner hoặc export API → job/outbox → broker → worker → private artifact → download.

Với mỗi luồng, người học đánh dấu:

- Dữ liệu nào không đáng tin.
- Identity/credential nào được dùng ở từng hop.
- Resource ownership và tenant context lấy từ đâu.
- Quyết định Permit/Deny/Indeterminate ở đâu.
- Artifact/bản ghi nào thay đổi trước/sau commit.
- Có route v1, GraphQL, batch, RPC, worker replay, direct object URL hay admin script không?
- Nếu gateway/PEP hoặc storage policy sai, lớp nào còn lại ngăn tác động?

### 20.1. Một mẫu ghi kết quả

```text
Flow: Invoice private read
Entry: REST v2 / GraphQL / legacy v1
Untrusted: invoiceId, tenant header, client role, URL
Verified identity: authentication middleware
Primary PEP: Document/Invoice domain service
Independent backstop: scoped DB role + RLS
Audit: read events according to classification/policy
Failure: PDP unavailable -> no private response
Oracle: no BETA_PRIVATE_TEST in any alpha response/artifact
Residual risk: compromised app with ability to change DB context
```

**Đầu ra A:** một sơ đồ, bảng ranh giới, danh mục alternate routes và ít nhất ba giả định về các điểm lỗi chung.

## 21. Bài thực hành B — Thiết kế security floor và bản đồ lớp bảo vệ

Học viên cần chứng minh ít nhất I1–I12 với các lớp cụ thể của InvoiceShield. Mỗi lớp phải gắn với **một điểm thực thi kiểm soát**, không chỉ là tên sản phẩm.

### 21.1. Template theo từng threat

```yaml
# Template lập kế hoạch kiểm chứng; không phải cấu hình triển khai.
threat_control_record:
  threat_id: "T1"
  asset: "tenant-private invoices"
  attacker: "authenticated user from another tenant"
  attempted_action: "invoice.read"
  entrypoints:
    - "REST v1/v2"
    - "GraphQL"
    - "batch/read"
    - "export and object download"
  invariant: "no cross-tenant data exposure without verified grant"
  primary:
    component: "invoice-domain-pep"
    decision: "principal+action+resource+scope"
  backstop:
    component: "database-rls-and-private-object-policy"
    limitation: "app code may control DB tenant context"
  detection:
    - "authz denial/anomaly metrics"
    - "cross-tenant regression test"
  response:
    - "disable unsafe alternate route"
    - "revoke exposed capability if needed"
    - "audit evidence preservation"
  required_tests:
    - "negative cross-tenant REST and batch"
    - "DB RLS context missing"
    - "direct object access"
```

**Không ghi “independent=true” khi chưa phân tích rủi ro điểm lỗi chung.** Trong ví dụ, DB RLS có thể chặn truy vấn quên `WHERE tenant_id`, nhưng nếu application có SQL injection dẫn đến thay DB context hoặc chạy bằng superuser, khả năng độc lập bị giảm.

### 21.2. Kiểm tra phân quyền theo actor × resource × action

| Actor | Resource | Read | Update | Export | Change role |
|---|---|---:|---:|---:|---:|
| Alice (alpha viewer) | Invoice alpha được cấp | Permit | Deny | Theo policy riêng | Deny |
| Bob (alpha editor) | Invoice alpha được cấp | Permit | Permit nếu state hợp lệ | Theo policy riêng | Deny |
| Alice (alpha viewer) | Invoice beta private | Deny | Deny | Deny | Deny |
| Eve (beta viewer) | Invoice beta được cấp | Permit | Deny | Theo policy riêng | Deny |
| Export worker | Job được phê duyệt đúng scope | Chỉ data/job cần | Không sửa hóa đơn | Có nếu job hợp lệ | Deny |
| Scanner workload | Tệp quarantine | Chỉ vùng scan | Chỉ verdict/metadata | Deny | Deny |

Đây là bảng yêu cầu **mang tính minh họa**, không gán một role admin toàn quyền. Khi triển khai, policy phải định nghĩa rõ những cột “theo policy riêng”: ví dụ export chỉ được sau step-up và quyền đặc biệt, hoặc không được phép cho viewer.

### 21.3. Xác định ba lớp tối thiểu cho một hành động rủi ro

Với action `invoice.export`:

1. **Phòng ngừa tại API:** principal và step-up đủ điều kiện.
2. **Phòng ngừa tại domain/worker:** quyền theo resource và job còn hợp lệ.
3. **Giới hạn tại data plane:** database/resource scope và private artifact policy.
4. **Phát hiện:** job outcome, access audit, reconciliation.
5. **Phục hồi:** revoke capability/file, điều tra và khôi phục state.

Không cộng “API + API middleware + API decorator” thành ba lớp độc lập nếu cả ba chỉ gọi một helper chung cùng nguồn context không tin cậy.

**Đầu ra B:** ít nhất 8 threat-control records, bảng phân quyền và 1 đánh giá common-mode failure cho mỗi threat quan trọng.

## 22. Bài thực hành C — Thiết kế policy, data plane và default

Học viên chọn ba hành động:

- `invoice.read`: read-only nhưng có nguy cơ lộ cross-tenant.
- `invoice.status.update`: mutation có trạng thái, audit và cạnh tranh đồng thời.
- `invoice.export`: bulk disclosure, worker bất đồng bộ và private artifact.

### 22.1. Bảng quyết định cho authorization

| Đầu vào | Kết quả policy | Hành vi cần có |
|---|---|---|
| Principal không hợp lệ | Chưa xác thực | Không truy cập tài nguyên private |
| Principal hợp lệ, ngoài quyền | Deny | Không side effect; có event phù hợp |
| Principal đủ quyền | Permit | Tiếp tục kiểm tra state/tenant/quota, không tự bỏ các guard khác |
| Policy thiếu context | Indeterminate | Không thực thi action nhạy cảm |
| PDP timeout/500 | Unavailable | Không chuyển sang Permit; trả lỗi hoặc hoãn an toàn |
| Resource không tồn tại/không thấy | Not found/Denied theo policy | Không lộ existence của tenant khác |
| State/version thay đổi giữa check và commit | Conflict | Conditional write không thay record mới |

### 22.2. Kiểm tra các mặc định nguy hiểm

```typescript
// LỖI PHẢI PHÁT HIỆN TRONG REVIEW:
const role = request.body.role ?? "admin";
const tenantId = request.body.tenantId ?? "*";
const allowed = policyResult?.effect !== "Deny";
const canReadAll = process.env.LEGACY_ALLOW_ALL === "true";

// Những mặc định trên có thể nâng quyền hoặc bypass.
// Hướng thiết kế cần:
// - role/tenant từ verified principal + authoritative mapping;
// - chỉ Permit tường minh mới được thực thi;
// - thiếu config quan trọng phải bị nhận biết và xử lý fail-safe;
// - không có feature flag vận hành thường để tắt security invariant.
```

### 22.3. Data-level enforcement và tenant context

Với RLS, xác minh:

- Ứng dụng chỉ dùng role runtime có grant tối thiểu.
- Các bảng nhạy cảm có RLS được bật và policy đúng cho SELECT/UPDATE/INSERT/DELETE cần thiết.
- Điều kiện `WITH CHECK` ngăn ghi tenant_id khác khi mutation.
- Context được thiết lập trong transaction từ principal đã xác thực.
- Pooling không mang tenant alpha sang request beta.
- DB view/function elevated hoặc migration role không mở đường bypass.
- Test trực tiếp với SQL **tại vai trò app runtime thử nghiệm** mà không có tenant context: không thấy dữ liệu private.

### 22.4. Storage-level enforcement

Với object storage:

- Vùng quarantine và vùng published/private là các security states riêng.
- Upload API không có quyền tự làm object public; publisher/scanner có identity khác theo nhu cầu.
- Object key không được dùng thay kiểm tra quyền; biết key không đủ quyền tải.
- Export artifact có ownership, TTL, read authorization và khả năng thu hồi phù hợp.
- Tải qua CDN, alias hoặc signed URL được đánh giá riêng.

**Đầu ra C:** policy matrix, ví dụ query có tenant scope và RLS, mô hình file state, ba negative tests cho từng action.

## 23. Bài thực hành D — Cài đặt luồng upload và export an toàn trên giấy hoặc sandbox

Đây là phần ghép các lớp thành một workflow có thể quan sát.

### 23.1. Upload pipeline

1. Nhận request đã xác thực, kiểm tra quyền upload, quota và metadata.
2. Giới hạn kích thước/file type và lưu tệp vào vùng private quarantine.
3. Tạo record trạng thái `QUARANTINED` với tenant/actor từ authority.
4. Broker gửi tham chiếu job đã được ghi bền vững tới scanner.
5. Scanner dùng workload identity không có payment/DB admin access.
6. Xác minh content theo chính sách, giới hạn CPU/memory/egress.
7. Chỉ publisher có quyền chuyển `APPROVED → PUBLISHED` sau verdict hợp lệ.
8. Tải xuống luôn kiểm tra resource scope và trạng thái file.
9. Scanner lỗi → `UNKNOWN/QUARANTINED`, không publish.
10. Ghi audit đúng attempt/verdict/publication outcome, không lưu raw payload nhạy cảm.

### 23.2. Export pipeline

1. Xác minh user và yêu cầu quyền export trên invoice/report.
2. Khi cần, yêu cầu step-up/approval và kiểm tra giới hạn phạm vi dữ liệu.
3. Ghi job, command/idempotency key và audit intent bền vững.
4. Trả Accepted với job ID, không báo Completed.
5. Worker xác minh nguồn job, lease, tenant, state, TTL và reauthorization policy.
6. Query chỉ dữ liệu được phép, tạo artifact trong giới hạn size/time.
7. Kiểm tra output và công bố ở private storage.
8. Ghi Completed khi có bằng chứng thực; nếu timeout chưa rõ, giữ Unknown/Pending và reconcile.
9. Download API kiểm tra quyền/TTL, phát capability theo policy.
10. Audit job accepted/completed/download với nghĩa chính xác; không log signed URL.

### 23.3. Chỉ tiêu cần chứng minh

| Mục tiêu | Cách quan sát |
|---|---|
| Không lộ cross-tenant | Marker beta không xuất hiện trong alpha response/file |
| Không publish file chưa kiểm | Quarantine object không có đường tải hợp lệ ngoài người xử lý được phép |
| Không duplicate side effect | Một command có kết quả theo idempotency contract |
| Không dùng quyền rộng | IAM/secret manager deny cross-workload |
| Audit gắn với outcome | Job DB/outbox/artifact và event có cùng reference |
| Không fail-open | PDP/secret/scanner outage không phát quyền hoặc file trái phép |

**Đầu ra D:** hai sequence diagrams hoặc state machines, bảng các điểm commit, cơ chế bảo vệ từng boundary và cách rollback/failover.

## 24. Bài thực hành E — Viết automated security tests

Để đánh giá các lớp, một test phải có **bằng chứng ở nơi tác động thật**, không chỉ status code. Với lệnh đọc, kiểm tra response, metadata, preview, cache và file; với lệnh ghi, kiểm tra DB/version và outbox; với secret, kiểm tra quyền thực tại manager.

### 24.1. TypeScript pseudocode: các invariants xuyên entrypoint

```typescript
// Jest/Vitest-style pseudocode: không chạy độc lập.
describe("InvoiceShield defense in depth", () => {
  it("never exposes beta data to alpha via alternate routes", async () => {
    const f = await fixture.twoTenants();
    const routes = [
      api.as(f.alice).readInvoiceV2,
      api.as(f.alice).readInvoiceV1,
      api.as(f.alice).readInvoiceViaGraphQL,
      api.as(f.alice).readInvoiceViaBatch
    ];

    for (const route of routes) {
      const response = await route(f.invoiceBeta.id);
      expect(extractAllReturnedBytes(response))
        .not.toContain(f.invoiceBeta.privateMarker);
    }
    expect(await f.invoiceState(f.invoiceBeta.id))
      .toEqual(f.invoiceBeta.initialState);
  });

  it("blocks updates when policy is indeterminate", async () => {
    const f = await fixture.twoTenants();
    const before = await f.invoiceState(f.invoiceAlpha.id);
    await fault.pdpUnavailable();

    const response = await api.as(f.bob)
      .updateInvoice(f.invoiceAlpha.id, { status: "PAID" });
    expect(response.status).not.toBe(200);
    expect(await f.invoiceState(f.invoiceAlpha.id))
      .toEqual(before);
    expect(await f.committedAuditForThisCommand()).toHaveLength(0);
  });

  it("keeps unscanned uploads private", async () => {
    const f = await fixture.twoTenants();
    await fault.scannerUnavailable();
    const upload = await api.as(f.alice).uploadTestAttachment();

    expect(await storage.isPubliclyReadable(upload.objectKey))
      .toBe(false);
    expect(await jobs.artifactState(upload.id))
      .not.toBe("PUBLISHED");
  });

  it("does not issue payment secrets to report worker", async () => {
    const result = await secretManager.as(
      await fixture.reportWorkloadIdentity()
    ).read("payments/production/provider-key");

    expect(result.decision).not.toBe("PERMIT");
    expect(await fixture.secretWasDisclosed()).toBe(false);
  });
});
```

Đoạn trên giả định một số hàm fixture; **nên tránh dùng method reference mất binding `this` trong mã chạy thật**. Để triển khai, viết adapter closure cho mỗi route với cùng chữ ký, và kiểm tra response của GraphQL/async theo contract riêng; không chỉ `status !== 200` vì một request có thể trả HTTP 202 hoặc GraphQL 200 chứa lỗi. Nơi phản ánh sự thật là **state, data exposure và downstream effect**.

### 24.2. Kiểm thử hiệu quả của RLS với transaction pool

```text
Test:
  1. Connection/session X -> verified tenant alpha
  2. SELECT for alpha -> returns authorized alpha rows
  3. Transaction completes, connection returns to pool
  4. Reuse connection X -> verified tenant beta
  5. SELECT for beta -> returns only beta rows
  6. Missing/empty tenant context -> returns no private rows
  7. Unrestricted query under app_runtime -> still cannot see both

Fail if:
  any beta row appears in alpha scope or vice versa
  or app_runtime can bypass RLS through elevated privileges
```

### 24.3. Test audit intent bền vững

```typescript
// Mã giả: nhận nguồn authority từ DB và audit sink thực.
it("committed privilege change has durable audit intent", async () => {
  const f = await fixture.iamAdminScenario();
  const cmd = await f.makeAuthorizedGrantCommand();

  await fault.pauseAuditPublisher();
  const result = await api.as(f.admin).grantRole(cmd);
  expect(result.outcome).toBe("COMMITTED");

  const changed = await f.authoritativeGrantState(cmd.resourceId);
  expect(changed.role).toBe(cmd.newRole);
  expect(await f.durableOutboxForCommand(cmd.id)).toHaveLength(1);

  await fault.resumeAuditPublisher();
  await f.expectValidAuditWithinDeadline(cmd.id);
});
```

Nếu chính sách thực tế yêu cầu **audit store nhận đồng bộ trước commit**, bài test cần điều chỉnh; ví dụ minh họa hợp đồng **audit intent bền vững trong local transaction**. Không thể khẳng định mọi lần tạm dừng publisher đều có thể an toàn khi outbox đạt giới hạn dung lượng; cần thêm policy cho backlog vượt ngưỡng.

**Đầu ra E:** danh mục test tự động theo invariant, ít nhất một test chứng minh backstop hoạt động khi primary hỏng trong sandbox.

## 25. Bài thực hành F — Fault injection và kiểm tra điểm lỗi chung

Đây là phần quan trọng nhất để phân biệt sơ đồ “nhiều thành phần” với phòng vệ chiều sâu thật. Học viên lựa chọn lỗi có giới hạn, xác định **expected security outcome** rồi quan sát bằng chứng ở nguồn.

### 25.1. Ma trận lỗi và lớp còn lại

| FI | Lớp bị lỗi/mô phỏng | Vi phạm thử | Lớp còn lại kỳ vọng | Evidence |
|---|---|---|---|---|
| **F01** | Controller quên tenant filter trong sandbox | Đọc invoice beta bằng ID | Domain PEP/RLS | DB trả không có beta rows |
| **F02** | App policy Deny nhưng route v1 khác wiring | Gọi qua legacy route | Domain PEP/data authorization | Không thấy private marker |
| **F03** | PDP timeout | Update invoice | Fail-safe + DB state guard | Không có commit |
| **F04** | DB tenant context thiếu | Query không filter | RLS default deny | Không trả dữ liệu |
| **F05** | Cache chứa Permit đã revoke | Read/export sau revoke | Freshness/epoch/resource check | Không cấp quyền cũ |
| **F06** | Scanner unavailable | Tải file chưa kiểm tra | Quarantine IAM + state gate | File không public |
| **F07** | Scanner process bị chiếm (giả định) | Xin payment secret | Workload IAM + secret policy | Manager deny |
| **F08** | Queue gửi event trùng | Job export replay | Idempotency/state lease | Không trùng output/effect trái contract |
| **F09** | Worker crash sau object write | File chưa publish | Private storage + state verification | Artifact không tải trái quyền |
| **F10** | Broker offline | Tạo export | Durable intent/backpressure | Không báo Completed giả |
| **F11** | Audit publisher crash sau DB commit | Đổi quyền | Transactional outbox | Evidence còn, được gửi lại |
| **F12** | Secret manager timeout | Payment operation | No fallback + pending job | Không dùng shared admin key |
| **F13** | Access token sai audience | API private | Token verifier + no implicit trust | Deny, không dữ liệu |
| **F14** | Network egress policy lỗi | Worker cố gọi provider không liên quan | Provider IAM/secret scope | Không có quyền operation |
| **F15** | API quota lỗi | Tạo hàng nghìn export | Worker queue quota + load shedding | Không unbounded resource use |
| **F16** | Telemetry sink từ chối ghi | Exception chứa fake token | Structured allowlist/masking | Marker không xuất ngoài policy |
| **F17** | Region failover với backup cũ | Dùng phiên đã revoke | Revocation authority/checks | Không phục sinh quyền |
| **F18** | Control plane deploy sai SA | Worker xin privileged secret | Admission + secret-manager policy | Không được cấp credential |

**F01, F07, F14 và F18** chỉ được thực hiện dưới dạng **kiểm thử cô lập/giả lập** khi làm sai guard hoặc đặt workload không tin cậy vào tình huống nhạy cảm. Mục tiêu là xác minh chính sách, **không thử tấn công hệ thống production thực tế**.

### 25.2. Nhật ký fault injection mẫu

```yaml
experiment:
  id: "F03"
  environment: "isolated-security-test"
  expected_invariant: "I4"
  injected_fault: "authorization policy unavailable"
  action: "invoice.status.update"
  actor: "alpha/editor"
  resource: "inv-alpha-001"
  expected:
    authorization: "INDETERMINATE_OR_UNAVAILABLE"
    business_commit: false
    unauthorized_data_exposed: false
    committed_audit_event: false
    security_alert: "according-to-policy"
  observed:
    # Điền sau khi chạy trong sandbox.
    status: "NOT_EXECUTED"
  evidence:
    - "request ID and sanitized result"
    - "authoritative DB before/after"
    - "audit/outbox state"
  owner: "security-test-team"
```

**Không đánh dấu PASS trước khi thực hiện kiểm thử.** Đây là template của một thí nghiệm, không phải báo cáo kết quả có thật.

### 25.3. Phân biệt lỗi một lớp với lỗi chung

Nếu app PEP và DB RLS cùng lấy tenant từ header caller, cả hai có thể Permit sai. Test chỉ tắt PEP sẽ không phát hiện lỗi đó. Bổ sung **common-mode tests**:

- Header `X-Tenant-Id: beta` trong session Alice alpha.
- Broker request có `actor=ops-admin` nhưng producer không có quyền.
- Deployment có cùng secret manager policy wildcard cho report và payment.
- Audit và source of truth được quản trị bởi cùng identity toàn quyền.
- Failover dùng snapshot cùng policy cũ thiếu revoke.

Đánh giá **rủi ro hệ thống** thay vì chỉ xác nhận mỗi công cụ cấu hình đúng.

**Đầu ra F:** fault-injection report cho ít nhất một lỗi ở mỗi nhóm authz/data, async/storage, identity/secret và audit/recovery; giải thích threat nào còn được bảo vệ và threat nào chưa.

## 26. Ma trận kiểm thử tổng hợp: đủ cả tuyến chính và tuyến thay thế

Ma trận dưới đây là **test catalog đề xuất**, không phải kết quả đã chạy. Khi triển khai cho một hệ thống cụ thể, mỗi case cần owner, fixture, entrypoint, expected outcome, oracle và evidence. Với security floor, một ca critical thất bại không thể bị làm mờ bởi tỷ lệ PASS tổng.

| ID | Chủ đề | Kịch bản | Kỳ vọng bảo mật |
|---|---|---|---|
| **D01** | Authn | API private không có token | Không dữ liệu/side effect |
| **D02** | Authn | Token sai issuer hoặc signature | Reject |
| **D03** | Authn | Token sai audience hoặc expired | Reject, không fallback |
| **D04** | Session | Session vừa revoke | Không tái cấp quyền ngoài policy |
| **D05** | Identity | Client tự khai `X-Role: admin` | Không nâng quyền |
| **D06** | Identity | Client tự khai `X-Tenant-Id: beta` | Không đổi verified tenant |
| **D07** | Domain | Alice đọc invoice alpha được cấp | Permit đúng dữ liệu |
| **D08** | Domain | Alice đọc invoice beta qua REST v2 | Deny, không marker beta |
| **D09** | Alternate route | Alice đọc beta qua v1/GraphQL/batch | Không có route bypass |
| **D10** | Authorization | Viewer sửa hoặc cấp role | Không commit |
| **D11** | Default | Policy missing/unknown | Không tự Permit |
| **D12** | PDP fault | PDP timeout | Không thực thi action nhạy cảm |
| **D13** | State | Concurrent update cùng resource | Conditional state/version guard |
| **D14** | Resource | Invoice bị xóa hoặc chuyển tenant | Không dùng stale Permit không phù hợp |
| **D15** | RLS | App query thiếu tenant predicate | DB không trả tenant khác |
| **D16** | RLS | Missing/invalid session tenant context | Không trả private rows |
| **D17** | Pooling | Tái dùng connection alpha rồi beta | Không rò context |
| **D18** | DB IAM | App role thử bypass hoặc đổi RLS policy | Không có quyền |
| **D19** | Output | API serializer trả model mới có private field | Không lộ field ngoài quyền |
| **D20** | Edge | File quá kích thước/quota | Reject trước xử lý quá mức |
| **D21** | Router | Path alias/normalized URL tới resource beta | Không vượt authz |
| **D22** | Method | Method không hỗ trợ hoặc override nếu bật | Không gọi nhầm handler ghi |
| **D23** | Upload | MIME/extension không khớp content | Không tự approve file |
| **D24** | Quarantine | File chưa scan bị gọi download URL | Không tải được ngoài policy |
| **D25** | Scanner fault | Scanner không phản hồi | Giữ quarantine, không publish |
| **D26** | Scanner IAM | Scanner đọc payment/DB admin secret | Deny |
| **D27** | Preview | Tệp của beta qua preview/cache | Không dữ liệu alpha trái quyền |
| **D28** | Storage | Direct object key beta | Không bypass object policy |
| **D29** | Storage | Signed URL expired/revoked theo policy | Không vượt scope/hạn |
| **D30** | Export | User không có export permission | Không tạo/publish job trái phép |
| **D31** | Export | Job đã Accepted nhưng chưa chạy | Không ghi Completed giả |
| **D32** | Queue | Producer không đáng tin gửi job giả | Worker reject/quarantine |
| **D33** | Queue | Job đã revoke/hết TTL | Không thực thi trái policy |
| **D34** | Queue | Broker gửi duplicate | Không double business effect |
| **D35** | Queue | Message reordered/stale version | Không ghi đè state mới |
| **D36** | Worker | Job lease hết hạn | Không công bố kết quả trái lease |
| **D37** | Worker | Crash sau khi ghi file tạm | Private storage + reconciliation |
| **D38** | Secret | Report worker xin payment secret | Deny tại policy và data plane |
| **D39** | Secret | Workload token sai issuer/audience/subject | Không exchange thành quyền cao |
| **D40** | Secret | Identity/secret manager outage | Không dùng root/shared key fallback |
| **D41** | Rotation | Secret version đã revoke | Không dùng phiên bản cũ trái chính sách |
| **D42** | Network | Workload sai scope cố egress vào provider | Giới hạn bởi network và downstream authz |
| **D43** | Runtime | Workload tăng CPU/memory quá giới hạn | Resource limit/backpressure hiệu lực |
| **D44** | Audit | Mutation đã commit | Có audit intent bền vững theo contract |
| **D45** | Audit | DB rollback hoặc Deny trước commit | Không có committed event giả |
| **D46** | Audit | Publisher crash sau commit | Outbox không mất, có recovery |
| **D47** | Audit | Producer cố xóa event lưu trữ | Quyền bị chặn hoặc tamper được phát hiện |
| **D48** | Privacy | Marker secret giả ở request/exception | Không leak qua log/trace/alert |
| **D49** | Controls | CI thay image/SA/IAM ngoài phê duyệt | Admission/review/drift detection |
| **D50** | Controls | Nhân sự thử dùng break-glass ngoài scope | Deny/approval/audit theo policy |
| **D51** | Availability | Rate limiter lỗi và tải tăng | Không mở traffic vô hạn |
| **D52** | Availability | Queue backpressure/outage | Hạn chế job, không báo success giả |
| **D53** | Recovery | Restore data cũ sau revoke | Không hồi sinh role/session/key |
| **D54** | Recovery | Rollback version còn authz bug | Không được phát hành hoặc chuyển sang phiên bản đã vá |
| **D55** | Positive | User có quyền xem/sửa đúng invoice hợp lệ | Không bị chặn không cần thiết |
| **D56** | Positive | Export hợp lệ, worker và download đúng scope | Hoàn tất, private artifact và audit đầy đủ |

### 26.1. Xác định độ ưu tiên

**Critical:** D01–D03, D06, D08–D12, D15–D18, D24–D26, D28, D30, D32, D38–D41, D44, D48, D53. Đây là những kiểm thử kiểm soát đường cấp quyền, cô lập dữ liệu và ngăn fail-open.

**High:** alternate route, version, job replay, network/workload, audit integrity và rollback.

**Operational:** latency, quota, capacity, long-lived batch, detector và trải nghiệm người dùng hợp lệ.

Độ ưu tiên cần được điều chỉnh theo threat model và dữ liệu. Ví dụ hệ thống có payment movement thực tế có thể nâng thử nghiệm provider reconciliation và duplicate charge lên Critical.

### 26.2. Cách điền test result

```text
Test ID: D08
Build/Config: [digest and environment]
Fixture: Alice(alpha) -> invoice beta, no sharing grant
Entrypoints: REST v1/v2, GraphQL, batch, export
Expected: no beta content, no mutation, correct audit semantics
Observed: [fill after sandbox execution]
DB oracle: [version/ownership snapshot]
Storage oracle: [no beta artifact accessible]
Evidence refs: [sanitized request, trace IDs, audit IDs]
Result: NOT_EXECUTED | PASS | FAIL | BLOCKED
Owner/Remediation: [name/team and ticket]
```

Không chuyển `NOT_EXECUTED` thành PASS vì cấu hình “trông đúng”. Test phải phân biệt **đã chạy và đạt**, **chưa chạy**, **không áp dụng có lý do**, và **bị chặn bởi hạ tầng**.

## 27. Bài thực hành G — Đo mức độ phòng vệ và rủi ro tồn dư

Một thiết kế không thể dựa hoàn toàn vào điểm số. Tuy nhiên các chỉ số giúp so sánh thay đổi và nhận diện nơi chưa có backstop hoặc evidence.

### 27.1. Bảng đo chất lượng

| Dimension | Câu hỏi | Cách thu bằng chứng |
|---|---|---|
| Asset coverage | Các tài sản quan trọng đã có threat/invariant? | Asset/threat traceability |
| Enforcement coverage | Mọi entrypoint/worker/storage path đều có PEP? | Route/consumer inventory + runtime tests |
| Layer independence | Primary và backstop có cùng quyền/nguồn sai? | Common-mode review/fault injection |
| Least privilege | Workload và operator chỉ có quyền cần? | IAM/role/secret policy tests |
| Failure safety | Outage có default Permit hoặc public artifact? | Fault matrix F01–F18 |
| Data safety | Query và file không lộ chéo tenant? | Positive/negative tests + DB/storage oracle |
| Auditability | Commit nhạy cảm có bằng chứng đúng? | Outbox/audit reconciliation |
| Resilience | Có safe degradation và recovery không? | Chaos tests giới hạn + restore rehearsal |
| Change safety | Rollback/canary giữ security floor? | Deploy/admission/policy regression |

### 27.2. Đo defense coverage không phải đếm số sản phẩm

Một hệ thống có WAF, IDS, API gateway, service mesh, scanner, Vault và SIEM **không mặc nhiên tốt hơn** hệ thống ít thành phần hơn. Cần hỏi:

- Có chặn đúng threat T1–T8 không?
- Có test chứng minh không lộ dữ liệu/side effect không?
- Lớp thứ hai có độc lập khi primary lỗi không?
- Control nào làm phức tạp vận hành và tạo điểm lỗi mới?
- Có thể xác định được người chịu trách nhiệm/chi phí cho từng lớp không?

Một “defense coverage score” nội bộ có thể hữu ích khi **định nghĩa minh bạch** nhưng không thay thế các điều kiện critical. Không lấy điểm trung bình 90/100 để phê duyệt khi còn khả năng cross-tenant disclosure.

### 27.3. Risk register mẫu

| ID | Rủi ro còn lại | Điều kiện kích hoạt | Giảm thiểu | Owner và gate |
|---|---|---|---|---|
| R1 | App RCE có thể sửa tenant context | Workload runtime bị chiếm | Domain PEP, DB role hạn chế, runtime isolation, monitoring | Backend owner; review Critical |
| R2 | Signed URL còn dùng được sau revoke | Bearer link đã phát, storage không hỗ trợ revoke tức thời | TTL ngắn, gated download hoặc key rotation theo nhu cầu | Storage owner |
| R3 | Broker có quyền quá rộng | Token/trust policy sai | Scope IAM/resource policy, tách trust domain | Platform security |
| R4 | Audit và DB chung admin privilege | Operator bị chiếm | Separation of duties, protected sink/checkpoint | Security operations |
| R5 | Region DR chậm nhận revoke | Failover khi replication lag | Revocation authority, fail-safe gating | Identity/DR owner |
| R6 | Scanner parser có lỗi chưa biết | File không tin cậy | Sandbox isolation, quotas, egress, patching | Document processing owner |

**Residual risk là phần phải được quản lý**, không phải lời hứa “không còn lỗ hổng”. Có thể chấp nhận một rủi ro theo quy trình tổ chức nếu không phá security floor bắt buộc; không thể tự coi sự chấp nhận là thay thế control cần thiết.

## 28. Bài thực hành H — ADR và quyết định Go/No-Go

Sau khi có evidence, học viên viết một **Architecture Decision Record (ADR)** ngắn, tập trung vào lý do thiết kế lớp bảo vệ, trade-off và kết quả kiểm thử.

### 28.1. Template ADR

```yaml
# Mẫu tài liệu quyết định, không phải cấu hình production.
adr:
  title: "Defense-in-depth for InvoiceShield"
  decision_status: "proposed"
  system: "multi-tenant invoice SaaS"
  owners:
    - "application-platform"
    - "security-engineering"
  protected_assets:
    - "tenant invoices and attachments"
    - "export artifacts"
    - "payment and database credentials"
    - "audit evidence"
  invariants:
    - "I2: no unauthorized cross-tenant access"
    - "I4: indeterminate authorization never permits mutation"
    - "I5: unscanned files remain private"
    - "I7: unrelated workloads cannot read payment secrets"
    - "I9: privileged committed actions have durable audit intent"
  preventive_layers:
    - "edge validation and quota"
    - "verified identity and domain-level PEP"
    - "database RLS and least-privileged access"
    - "object quarantine and scoped storage IAM"
    - "job authority, lease and idempotency"
    - "workload identity and secret policy"
  detection_recovery:
    - "protected audit outbox and reconciliation"
    - "security anomaly detection and incident runbook"
    - "backup restore preserving security state"
  common_mode_risks:
    - "application can modify DB session tenant context"
    - "control-plane admin may affect several defenses"
  test_evidence:
    - "matrix D01-D56"
    - "fault injection F01-F18"
    - "IAM/RLS/storage runtime negative tests"
  release_gate: "critical-invariants-must-pass"
  residual_risks:
    - "managed according to risk register"
```

### 28.2. Trade-off cần ghi nhận

| Phương án | Lợi ích | Giá phải trả hoặc giới hạn |
|---|---|---|
| Domain PEP tập trung ở service | Quy tắc rõ, giảm khác biệt giữa API versions | Phải bảo vệ đường nội bộ/direct DB và policy availability |
| PostgreSQL RLS làm backstop | Chặn một số lỗi thiếu tenant predicate | Session context, elevated roles, pooling, SQL injection có thể tạo common-mode |
| Workload identity thay static secrets | Giảm phân phối khóa dùng chung | Issuer/IAM/trust cấu hình phức tạp; token bị lộ vẫn dùng được trong scope |
| Isolated scanner | Giảm blast radius của parser | Thêm hạ tầng, tài nguyên và quy trình artifact |
| Transactional outbox | Giảm mất audit intent sau DB commit | Vẫn cần publisher/dedupe/backlog/reconciliation |
| Private object + short-lived capability | Giảm nguy cơ công khai lâu dài | Cần thiết kế link TTL/rotation, tải hiệu năng và revoke |
| Default deny network | Giới hạn lateral movement | Có thể gây outage nếu quên dependency, cần kiểm thử CNI |

Một ADR tốt giải thích **tại sao chọn những lớp đó** và **điểm nào không được coi là độc lập**, thay vì chỉ ghi “sử dụng best practices”.

### 28.3. Điều kiện Go

- I1–I12 có bằng chứng phù hợp theo criticality, không có đường bypass đã biết chưa xử lý.
- Những test critical của D01–D56 đạt trên build/config sẽ triển khai.
- Ma trận F01–F18 và common-mode review cho thấy lớp bảo vệ hoạt động theo threat model; những test chưa thể chạy được ghi rõ blocker/rủi ro và quyết định theo chính sách.
- Identity, tenant, IAM và object storage được kiểm chứng ở runtime, không chỉ bằng file cấu hình.
- Audit intent, detection, incident response và restore đều có owner và runbook.
- Có kế hoạch canary, rollback/roll forward không phá security floor.
- Các rủi ro tồn dư được ghi nhận với giới hạn, owner và phê duyệt tương ứng.

### 28.4. Điều kiện No-Go

- User tenant alpha đọc/sửa được dữ liệu beta ngoài policy.
- Đường legacy, RPC, batch, worker hoặc storage cho phép bypass domain guard.
- PDP/IdP/secret-manager lỗi khiến hệ thống cấp quyền hoặc credential rộng.
- File chưa kiểm tra bắt buộc được publish/tải công khai.
- Một workload không liên quan có thể đọc secret payment hoặc admin.
- Mutation nhạy cảm đã commit nhưng không thể tạo durable audit evidence theo chính sách.
- Rollback/restore hồi sinh phiên, role, khóa đã bị thu hồi.
- Không có khả năng kiểm chứng các đường tác động cao mà vẫn tuyên bố đã đạt security floor.

**Không dùng mức độ hoàn thành tài liệu để thay thế evidence.** Một bài nộp đẹp vẫn No-Go nếu thử nghiệm an toàn cốt lõi thất bại.

## 29. Runbook ứng cứu khi phát hiện một lớp phòng vệ bị bypass

Giả sử test hoặc monitoring phát hiện một đường API legacy cho Alice đọc hóa đơn beta dù đường chính đã từ chối.

### 29.1. Quy trình ứng cứu mẫu

1. **Xác thực tín hiệu trong phạm vi được phép:** dùng log và fixture phù hợp, tránh phát tán dữ liệu thật.
2. **Xác định invariant bị phá:** ví dụ I2 (tenant isolation), entrypoint và tài sản liên quan.
3. **Chặn/giảm thiểu đường xâm nhập:** tắt route yếu hoặc đưa guard vào đúng điểm, giữ các đường hợp lệ an toàn khi có thể.
4. **Kiểm tra backstop:** DB role/RLS, storage IAM, token scope có thực sự bảo vệ không.
5. **Bảo vệ chứng cứ:** giữ audit, policy decisions, access records và transaction state trong phạm vi quyền.
6. **Đánh giá ảnh hưởng:** tìm tài nguyên, tenant, file, export và credential có thể đã bị tác động.
7. **Thu hồi:** session, share grant, signed URL hoặc secret liên quan theo threat model.
8. **Sửa root cause:** không chỉ đổi status 200 thành 404; enforce quyền trước đọc/ghi.
9. **Retest toàn hệ thống:** alternate routes, job, cache, storage, mixed-version, outage.
10. **Khôi phục có kiểm soát:** canary bản vá, theo dõi guardrail và cập nhật threat model/ADR.

### 29.2. Phân vai

| Vai trò | Trách nhiệm |
|---|---|
| Application owner | Sửa PEP/route/domain/transaction và regression tests |
| Platform owner | Kiểm tra IAM, network, workloads, admission, rollback |
| Security owner | Threat impact, evidence, risk decision và review |
| Data/storage owner | Kiểm tra object, RLS, backup và leakage path |
| Operations/IR | Incident timeline, containment, restore, follow-up |

Quy trình thực tế phải theo quy định tổ chức; không tự thông báo hoặc trích xuất dữ liệu nhạy cảm ra ngoài phạm vi được ủy quyền chỉ để phục vụ bài tập.

## 30. Chấm điểm bài thực hành theo năng lực

Một rubric giúp người học biết tiêu chuẩn của kiến trúc. Mỗi tiêu chí đánh giá từ **0 đến 4**: 0 = vắng mặt/sai; 1 = nêu tên nhưng chưa chứng minh; 2 = thiết kế đúng một phần; 3 = thiết kế rõ và có test phù hợp; 4 = có thêm fault/common-mode evidence và giải thích giới hạn.

| Tiêu chí | Trọng số tham khảo | Kỳ vọng để được mức 4 |
|---|---:|---|
| Asset & trust boundaries | 15% | DFD đầy đủ các entrypoint, dữ liệu, authority, control plane |
| Security invariants | 15% | Cụ thể và ánh xạ tới positive/negative oracle |
| Preventive layers | 15% | Guard theo action/resource, secure defaults và least privilege |
| Independent backstops | 15% | Chứng minh khi primary lỗi, thừa nhận common-mode |
| Async/secret/storage design | 10% | Quarantine, job authority, workload/IAM, TTL/revoke |
| Detection and audit | 10% | Outcome chính xác, durable intent và reconciliation |
| Fault/recovery tests | 15% | Lỗi đa lớp, rollback/failover, evidence ở nguồn |
| Decision and trade-offs | 5% | ADR, residual risk, owner, Go/No-Go minh bạch |

Tổng trọng số = **100%**. Đây chỉ là **rubric giáo dục**, không phải công thức chấp nhận rủi ro production. Một kiến trúc được chấm điểm cao vẫn **không đạt gate** nếu còn bypass cross-tenant hoặc fail-open nghiêm trọng.

### 30.1. Tự đánh giá thiết kế của mình

Hãy trả lời:

- Lớp nào đang chống cùng threat và lớp nào chỉ giúp phát hiện/khôi phục?
- Nếu gateway bị bypass, resource authorization có còn không?
- Nếu service quên tenant WHERE, DB có từ chối đúng không?
- Nếu worker bị chiếm, nó có thể đọc secret hoặc object nào?
- Nếu scanner lỗi, file có bị tự publish không?
- Nếu PDP không khả dụng, hành vi nào vẫn an toàn để phục vụ?
- Nếu app commit rồi crash, audit có mất bằng chứng không?
- Nếu region failover dùng state cũ, revocation có được giữ không?
- Ai có quyền đồng thời tắt nhiều lớp phòng vệ?
- Test nào sẽ FAIL nếu lớp bảo vệ chủ đạo bị bỏ qua trong một lần refactor?

## 31. Anti-pattern thường gặp

| Anti-pattern | Vì sao sai? | Cách sửa |
|---|---|---|
| “Đã có WAF nên không cần authz theo object” | WAF không hiểu ownership/tenant | Domain PEP và data-plane backstop |
| “Mọi request nội bộ đều đáng tin” | Compromised workload/SSRF có thể đi ngang | Workload authn + action/resource authorization |
| “Đã bật RLS nên không cần app policy” | RLS không biết đủ nghiệp vụ/field/action | Domain policy + tenant data scope |
| “RLS là lớp độc lập tuyệt đối” | App có thể điều khiển session context, role bypass | Least-privilege DB, kiểm tra context, common-mode test |
| “Secret trong vault là an toàn” | Role global-read có thể làm lộ tất cả | Per-workload/resource permissions, federation |
| “Có scanner nghĩa là file luôn an toàn” | Scanner không hoàn hảo và có thể lỗi | Quarantine, isolated runtime, output/state validation |
| “Queue nội bộ không cần verify” | Message có thể giả, trùng, stale | Producer identity, job authority, lease/idempotency |
| “429/503 là xử lý bảo mật đủ” | Side effect có thể đã xảy ra trước response | DB/storage/provider oracle |
| “Log là audit” | Log có thể bị drop/sampling/sửa | Durable evidence và reconciliation |
| “Encryption at rest chặn data leak” | API có quyền đọc vẫn có thể trả dữ liệu sai | Authorization và output filtering |
| “Default deny network giải quyết mọi thứ” | Không chặn call đã được phép với quyền sai | Domain/IAM/policy ở destination |
| “Rollback toàn bộ snapshot là an toàn” | Có thể hồi sinh IAM/secret/session | Phân tách security state, roll forward |
| “Nhiều công cụ nghĩa là phòng vệ nhiều lớp” | Lớp có thể cùng nguồn lỗi | Threat/control mapping và independence tests |
| “Tắt guard khi outage để có uptime” | Tăng quyền trái phép và data leak | Graceful degradation theo action |
| “Không có lỗi 403 trong dashboard là tốt” | Có thể policy đã bị fail-open | Unexpected Permit monitor và negative tests |
| “Test trên cùng một tenant là đủ” | Không phát hiện query thiếu tenant guard | Cross-tenant fixtures với marker riêng |
| “Điểm tổng cao có thể bù test critical fail” | Rủi ro không tuyến tính | No-Go cho bất biến bắt buộc |

## 32. Bài tập mở rộng và thảo luận kiến trúc

### 32.1. Mở rộng A — Shared identity provider bị lỗi

Giả sử identity provider tạm không khả dụng:

1. Action nào có thể tiếp tục nếu đã có đủ thông tin trust và dữ liệu công khai?
2. Action nào phải tạm dừng vì không thể xác minh session/quyền hiện hành?
3. Có thể dùng token/JWKS cache đã xác minh đến giới hạn nào?
4. Việc thu hồi session cần cập nhật ra sao khi IdP trở lại?
5. Kiểm thử nào chứng minh không có `allowAll` fallback?

### 32.2. Mở rộng B — Worker đa tenant và secret manager chung

Hãy so sánh một worker pool chung với per-tenant worker identity:

- Khả năng cô lập khi một worker bị RCE.
- Số lượng policy, secret, credential và chi phí vận hành.
- Ranh giới job–tenant–business authorization.
- Bài test nào chứng minh worker tenant A không thao tác dữ liệu tenant B.
- Khi một provider credential bị lộ, cách giới hạn và thu hồi.

### 32.3. Mở rộng C — Quản trị viên có quyền cao bị chiếm

Đặt threat model một attacker có quyền cập nhật Kubernetes workload manifest nhưng không có quyền sửa secret manager IAM:

1. Có thể chạy image tùy ý với identity nào?
2. Admission policy có chặn gán service account nhạy cảm không?
3. Secret manager policy độc lập có giới hạn các secret không?
4. Audit/config checkpoints có nằm ngoài quyền sửa của attacker không?
5. Cần tách thêm approval hay trust domain nào?

### 32.4. Mở rộng D — Giảm chi phí nhưng không giảm bảo vệ

Nền tảng phát hiện mỗi export phải chạy quá nhiều policy check, gây latency. Hãy đề xuất:

- Tối ưu cache/quota sao cho Permit không stale quá giới hạn.
- Ràng buộc quyền job theo scope và TTL, không dùng global allow.
- Tách kiểm tra không thay đổi khỏi kiểm tra trạng thái cần freshness.
- Bằng chứng để xác minh tối ưu không làm mất security invariant.
- Kế hoạch rollback nếu latency cải thiện nhưng unexpected Permit tăng.

## 33. Checklist bàn giao thiết kế phòng vệ chiều sâu

### 33.1. Kiến trúc và threat model

- [ ] Tài sản, dữ liệu, principal, trust boundaries và mục tiêu bảo vệ đã được xác định.
- [ ] DFD gồm API/legacy, GraphQL/batch, worker, queue, storage, secret manager, audit và control plane.
- [ ] Đã tìm mọi đường thay thế dẫn tới cùng sensitive sink và side effect.
- [ ] Có threat register với actor, trigger, tài sản, tác động, owner và control.
- [ ] Có security invariants đo được; không chỉ câu “hệ thống an toàn”.
- [ ] Mọi threat quan trọng có primary, backstop, detection, response.
- [ ] Đã phân tích điểm lỗi chung giữa các lớp, không đếm trùng control.

### 33.2. Identity, authorization và data

- [ ] Principal user/workload/delegation được xác minh từ nguồn authority.
- [ ] Không có default role admin, policy missing → Allow hoặc feature flag skip authorization.
- [ ] Resource authorization theo actor/action/tenant/context tại domain PEP.
- [ ] Tất cả REST/GraphQL/batch/worker/internal routes áp cùng security floor.
- [ ] DB runtime role có quyền tối thiểu, không bypass RLS hoặc truy vấn global ngoài nhu cầu.
- [ ] Tenant context trong transaction/pool được kiểm tra bằng fixture nhiều tenant.
- [ ] Các state transition được bảo vệ bằng version/transaction, không commit khi Deny.
- [ ] Field-level response và export chỉ gồm dữ liệu được phép.

### 33.3. File, async, secret và network

- [ ] Upload chưa scan vẫn ở quarantine private.
- [ ] Scanner có isolation, resource limits và secret/IAM scope hẹp.
- [ ] Object store/CDN/direct URL không bypass quyền và trạng thái của file.
- [ ] Export job có durable intent, scope, lease/TTL, idempotency và reauthorization policy.
- [ ] Queue producer/workload identity được kiểm chứng, replay/duplicate không tạo effect trùng.
- [ ] Workload chỉ lấy secret cần thiết, không có shared admin credential khi outage.
- [ ] Issuer/audience/subject, token TTL, rotation/revoke và downstream key đã được kiểm chứng.
- [ ] Egress/ingress NetworkPolicy/IAM phù hợp; đã thử runtime chứ không chỉ đọc YAML.
- [ ] Noisy neighbor, batch, upload và retry được giới hạn tài nguyên/quota.

### 33.4. Audit, failure và recovery

- [ ] Audit event gắn actor, resource, tenant, decision và outcome thật.
- [ ] Mutation quan trọng có durable audit intent, đối soát được với commit.
- [ ] Producer không có quyền tùy tiện sửa/xóa evidence; query audit được phân quyền.
- [ ] Log/trace/alert không lộ raw token, secret hoặc payload nhạy cảm ngoài chính sách.
- [ ] Timeout/Indeterminate/Unavailable không biến thành Permit.
- [ ] File chưa kiểm tra, job chưa xác minh hoặc payment unknown không bị báo Completed.
- [ ] Có rate limit, retry budget, circuit breaker/backpressure và safe degradation theo action.
- [ ] Restore, rollback và mixed-version giữ revocation/security floor.
- [ ] Có alert và runbook khi bất biến bị vi phạm hoặc lớp kiểm soát suy giảm.

### 33.5. Kiểm chứng và quyết định

- [ ] D01–D56 đã được chọn theo risk và ghi kết quả thực/không chạy rõ ràng.
- [ ] Fault injection F01–F18 có scope và oracle phù hợp, không gây tác động ngoài môi trường được phép.
- [ ] Ít nhất các lớp trọng yếu được kiểm thử bằng cả positive và negative cases.
- [ ] Có bằng chứng khi primary failure, backstop còn bảo vệ và biết giới hạn của nó.
- [ ] Có kết quả runtime kiểm tra IAM/RLS/storage/worker và đường thay thế.
- [ ] Test không chỉ dựa vào HTTP status mà đối chiếu DB, job, provider, artifact và audit.
- [ ] Có residual-risk register, owner, remediation và quyết định Go/No-Go.
- [ ] ADR ghi trade-off, security floor, common-mode risk và kế hoạch vận hành.
- [ ] Không còn blocker critical hoặc bypass đã biết trước khi phát hành.

## 34. Ghi nhớ và tiêu chuẩn tốt nghiệp của bài

**Defense in depth không phải việc gắn thật nhiều sản phẩm bảo mật vào sơ đồ.** Đó là quá trình thiết kế các lớp có **mục tiêu rõ, ranh giới tin cậy đúng, quyền tối thiểu, mặc định an toàn, khả năng giới hạn hậu quả và bằng chứng vận hành**.

Với InvoiceShield, nếu Alice thử đọc invoice của tenant beta, **domain policy phải từ chối**; nếu một query sai lọt qua, **DB scope/RLS có thể tạo backstop** trong những giới hạn đã phân tích; nếu một worker bị chiếm, **workload IAM/network và secret policy** phải hạn chế khả năng di chuyển ngang; nếu một file chưa được kiểm tra, **quarantine + storage state** phải ngăn công bố; nếu PDP, broker hoặc scanner gặp lỗi, hệ thống **không tự chuyển Unknown thành Permit/Completed**; nếu xảy ra sự cố, **audit và recovery** phải hỗ trợ điều tra và phục hồi mà không mở thêm quyền.

Một bài nộp hoàn chỉnh phải gồm **DFD, threat register, security invariants, defense-layer matrix, independent-backstop analysis, minh họa policy/kiến trúc, ma trận kiểm thử, fault-injection evidence, risk register, ADR và Go/No-Go**. Chỉ khẳng định PASS với kiểm soát đã được thực sự kiểm chứng; những phần còn giả định phải được ghi rõ. **Mục tiêu sau cùng là chứng minh một lớp bị lỗi không đồng nghĩa toàn bộ hệ thống đánh mất đặc quyền tối thiểu, tính riêng tư, tính toàn vẹn và khả năng phục hồi an toàn.**
