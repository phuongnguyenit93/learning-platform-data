# Thiết kế service identity riêng: Case study tách danh tính, đặc quyền và ranh giới tin cậy

Một nền tảng SaaS có các dịch vụ `OrderAPI`, `PaymentService`, `NotificationWorker`, `ReportExporter` và `BackupWorker`. Tất cả chạy trong cùng cụm, dùng chung biến môi trường `INTERNAL_SERVICE_TOKEN` để xác thực khi gọi nhau, và một tài khoản database `app_service` có quyền đọc/ghi toàn bộ schema. Khi `NotificationWorker` xử lý một message bên ngoài bị khai thác, kẻ tấn công không chỉ có thể gửi thông báo trái phép mà còn có thể gọi API hoàn tiền, xuất dữ liệu tenant khác, xem các bảng thanh toán hoặc tạo backup. Hệ thống ghi audit là “internal service” nhưng không biết **dịch vụ nào thật sự thực hiện hành động**.

Lỗi thiết kế không chỉ là khóa bí mật bị lộ. Vấn đề cốt lõi là **nhiều workload khác nhau đang mang cùng một danh tính và cùng phạm vi quyền**. Nếu một thành phần bị chiếm, toàn bộ quyền dùng chung trở thành tài sản của attacker. Đổi sang token dài hơn hoặc bổ sung mTLS cho một vài kết nối không giải quyết được **quyền vượt nhiệm vụ, không thể quy trách nhiệm và confused deputy**.

**Thiết kế service identity riêng** là cấp, xác minh và quản trị **danh tính workload độc lập cho từng service/role có ranh giới trách nhiệm**, kết hợp **quyền hành động tối thiểu, identity propagation có kiểm chứng, scope theo tenant/resource/job, key/token lifecycle, logging và chính sách khi lỗi**. Tách identity không có nghĩa mỗi pod nhất thiết phải có một tài khoản vĩnh viễn; một service có thể có identity logic ổn định và **instance credentials ngắn hạn**, còn một job đặc quyền có thể cần identity chuyên biệt.

Bài thuộc chương **Case study service** của module **Secure Design Principles**, `SERVICE_NAME=SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Module hướng đến thực hành **least privilege, secure defaults, defense in depth và fail secure**, định vị trust boundaries, giảm attack surface và đánh giá quyết định kiến trúc trước triển khai. `SPECIAL_NOTE` trong assignment được xác nhận rỗng. Tất cả tên hệ thống, tenant, token, policy, biểu đồ và code sau đây là **case giả lập** để đào sâu phương pháp, không phải cấu hình hoàn chỉnh hoặc chính sách áp dụng được ngay vào sản xuất.

**Mục tiêu học tập:** tách người dùng, ứng dụng, workload, instance và job identity; xây threat model cho shared service accounts; thiết kế trust domain và cơ chế cấp credential; kiểm soát gọi service-to-service, database/KMS/queue/egress; tách xác thực với phân quyền; tránh confused deputy; kiểm toán và phản ứng khi mất danh tính; chuyển đổi hệ thống cũ mà không fail-open; xác minh qua security invariants, test cases, ADR và checklist.

> **Câu hỏi trọng tâm:** Nếu `NotificationWorker` bị chiếm ngay bây giờ, nó **đọc được gì, gọi được API nào, nhân danh ai, dùng khóa nào, trong bao lâu, có thể leo thang tới đâu và có thể bị thu hồi quyền độc lập không?** Một thiết kế tốt phải trả lời bằng chính sách hiệu lực và bằng chứng, không chỉ bằng sơ đồ.

## 1. Case study: Hệ thống dùng chung service identity thất bại thế nào?

Giả sử `CommerceHub` là SaaS giả lập quản lý đơn hàng, thanh toán, thông báo, báo cáo và phục hồi dữ liệu cho ba tenant **Aster**, **Birch**, **Cedar**.

### Trạng thái ban đầu

- `Gateway` xác thực phiên người dùng, tạo `X-User-ID`, `X-Tenant-ID` rồi chuyển tiếp xuống dịch vụ.
- `OrderAPI`, `PaymentService`, `InventoryService`, `NotificationWorker`, `ReportExporter`, `BackupWorker` cùng dùng `svc-internal-prod`.
- Shared secret của tài khoản nằm trong environment chung và image build scripts; CI cũng có bản sao để chạy integration tests.
- `svc-internal-prod` có quyền gọi mọi endpoint nội bộ, truy cập nhiều bảng DB và một bucket object storage toàn tenant.
- Mọi event vào queue có `serviceName` và `tenantId` dạng chuỗi do producer điền; consumer không đối chiếu producer identity hay nguồn nhiệm vụ.
- `PaymentService` cho phép bất kỳ caller có header `X-Internal=true` gửi `refund` với `paymentId`.
- `NotificationWorker` có HTTP client tự gọi bất kỳ internal URL để tải template.
- Audit chỉ lưu `principal=svc-internal-prod`, không có origin workload, job grant hay verified end-user.
- Khi cần rotate token, nhóm phải restart toàn hệ thống nên thường trì hoãn.

### Chuỗi sự cố minh họa

Một template có cấu trúc lỗi được đưa vào luồng xử lý thông báo. Giả định `NotificationWorker` bị chiếm trong phạm vi quyền process. Attacker nhìn thấy shared token, gọi `PaymentService` với danh tính “internal”, dùng global DB permission để đọc báo cáo tenant B, rồi gọi `ReportExporter` tạo file và gửi ra đích không được duyệt. Vì tất cả requests cùng một principal, investigator khó phân biệt hành động thường lệ của `OrderAPI` với hành vi từ worker lỗi. Khi revoke principal chung, toàn bộ checkout, payment và notification cùng dừng.

### Tác động CIA

| Tài sản | Confidentiality | Integrity | Availability |
| --- | --- | --- | --- |
| Dữ liệu đơn hàng đa tenant | Đọc dữ liệu tenant khác | Sửa/đổi trạng thái đơn | Query/export làm cạn DB |
| Payment/refund | Xem thông tin thanh toán | Tạo hoàn tiền sai | Chặn luồng checkout khi revoke shared token |
| Email/SMS provider | Lấy danh sách liên hệ | Gửi thông báo giả | Spam/rate-limit bị khóa provider |
| Backup/KMS | Đọc snapshot/key context | Xóa/đổi retention/key policy | Không phục hồi được |
| Logs/audit | Lộ PII/tokens | Không truy nguồn hành động | Điều tra và khôi phục chậm |

**Vấn đề chính:** security boundary của một workload lành tính không tồn tại; mọi service có thể gây hậu quả tương tự service giàu quyền nhất.

## 2. Phân biệt user identity, client, service, workload, instance và job

“Identity” là từ dễ dùng sai. Phân biệt các tầng giúp tránh chuyển nhầm **xác thực một chủ thể** thành **quyền của chủ thể khác**.

| Loại | Trả lời câu hỏi | Ví dụ | Không có nghĩa |
| --- | --- | --- | --- |
| **Human/user identity** | Người dùng cuối là ai? | `user:aster:alice` | Được quyền đọc mọi resource |
| **Client application identity** | Ứng dụng nào gọi? | `client:partner-checkout` | Đại diện cho mọi người dùng của partner |
| **Service logical identity** | Chức năng/workload nào? | `service:payment-refund` | Instance này chắc chắn chạy code đúng |
| **Workload identity** | Process/pod/job nào đã được nền tảng xác thực? | `workload:prod:notification` | Có quyền admin hoặc thuộc tenant tự khai |
| **Instance/credential identity** | Phiên bản thực thi hoặc phiên token hiện tại nào? | `instance:notification:ephemeral-7` | Identity logic riêng vĩnh viễn cho mỗi replica |
| **Job/capability identity** | Nhiệm vụ cụ thể được phép làm gì? | `job:send-reminder-731` | Quyền hoạt động khác của cùng service |
| **Tenant/resource identity** | Dữ liệu thuộc ai và nằm ở đâu? | `tenant:aster`, `order:opaque-123` | Được tin nếu đến từ header client |

### Ba câu hỏi không được trộn

1. **Authentication:** `NotificationWorker` đúng là principal `notification` do authority cấp, tại thời điểm nào?
2. **Authorization:** Principal `notification` có được thực hiện `send_reminder` tới recipient của một job không?
3. **Delegation/on-behalf-of:** Nó đang thực thi một task do user nào kích hoạt, và quyền của user có còn hiệu lực khi chạy không?

**Token hợp lệ ≠ action được phép.** Một TLS client certificate chứng minh peer identity trong phạm vi trust root; nó không tự cho phép hoàn tiền, đọc database hay chuyển dữ liệu giữa tenant.

### Scope identity theo nơi chịu trách nhiệm

Không cần một principal cho mọi method nhỏ, nhưng phải tách khi **quyền, key custody, risk, ownership, blast radius hoặc điều kiện revoke** khác nhau. Ví dụ `payment-read` và `payment-refund` có thể dùng runtime khác/role khác; một `BackupRestoreOperator` không nên dùng chung principal với `BackupWriter`.

## 3. Phân tích trust boundary cho identity

```mermaid
flowchart TD
    USER["User / partner"] --> EDGE["Gateway: user/client authn"]
    EDGE --> ORDER["OrderAPI: verified user context"]
    ORDER --> REG[("Trusted order + tenant registry")]
    ORDER --> JOB[("Job registry / message bus")]
    JOB --> NOTIFY["NotificationWorker: own identity"]
    JOB --> PAYMENT["PaymentWorker: own high-impact identity"]
    JOB --> REPORT["ReportExporter: own scoped identity"]
    NOTIFY --> MSG["Message broker: recipient-bound grant"]
    PAYMENT --> PAY["Payment service: domain PEP"]
    REPORT --> DATA["Report service: tenant/field PEP"]
    DATA --> DB[("Tenant-scoped data")]
    REPORT --> EGRESS["Egress broker: approved destination"]
    EGRESS --> VENDOR["Approved external recipient"]
    AUTH["Workload identity issuer + attestation"] --> NOTIFY
    AUTH --> PAYMENT
    AUTH --> REPORT
    POLICY["IAM / policy registry"] --> PAY
    POLICY --> DATA
    POLICY --> EGRESS
    NOTIFY -.-> AUD[("Security audit")]
    PAYMENT -.-> AUD
    REPORT -.-> AUD
```

### Ranh giới phải kiểm

1. **Client → gateway:** không tin `X-User-ID`, `X-Tenant-ID`, `X-Internal` do client tự khai; xác minh user/client token.
2. **Gateway → API:** chuyển verified identity theo channel, audience/TTL phù hợp; backend không tin context từ network tùy ý.
3. **API → queue:** job payload có producer, action, resource, tenant, grant/version, expiry; queue không tự biến string `tenantId` thành authority.
4. **Issuer → workload:** chỉ workload đã được nền tảng attest/kiểm nguồn phù hợp nhận identity đúng namespace/service account/environment.
5. **Workload → service:** mTLS/JWT hoặc cơ chế peer authn khác phải được kết hợp **authorization theo action/resource/tenant**.
6. **Service → DB/KMS:** IAM/role thực giới hạn đúng operation, không có shared broad read/decrypt/admin.
7. **Workload → egress/vendor:** identity riêng không được chọn recipient tự do; export phải kiểm data projection/destination/purpose.
8. **Audit/control plane:** policy/role/issuer/token changes có owner và evidence; compromised worker không được chỉnh policy rồi cấp thêm quyền.

### Cần kiểm cả đường không đi qua API gateway

Một service account có thể được dùng trực tiếp trong batch jobs, migration scripts, ETL, webhooks và cron. Các đường này vẫn phải dùng **identity và PEP phù hợp**, dù không có request HTTP của user. Không gọi `internal` là trusted boundary chỉ vì IP thuộc VPC hoặc cluster.

## 4. Threat model và attacker capabilities

### Chủ thể, đường vào, tài sản đích

| Chủ thể/điểm xuất phát | Có thể kiểm soát | Đích thường thử |
| --- | --- | --- |
| Authenticated tenant user | Order IDs, file templates, API payload | Cross-tenant resource, queue injection |
| Anonymous client | Webhooks/URLs/traffic | DoS, spoof headers, SSRF |
| Compromised notification worker | Memory, filesystem và network trong sandbox | Shared token, DB, payment/refund, metadata |
| Malicious dependency/build script | Package/runtime/CI process permissions | Deploy keys, workload credentials, artifact |
| Insider/operator | IAM/role/config/grants và emergency paths | Privilege escalation, audit changes |
| Compromised cloud/cluster control plane | Workload identity bindings/instance placement | Impersonation/cert issuance, broad lateral movement |
| External vendor/connector | API responses, webhook events, retention/copies | Confused deputy, data leakage, replay |

### STRIDE cho service identity

| STRIDE | Case misuse | Control cần kiểm |
| --- | --- | --- |
| **Spoofing** | Worker A giả là `payment-service` bằng self-claim hoặc shared key | Issuer verification, workload attestation, service-specific audience |
| **Tampering** | Queue payload đổi `tenantId`, action hay recipient | Trusted job registry, signed/bound metadata, backend PEP |
| **Repudiation** | Một principal dùng chung không phân biệt actor thực | Per-service identity, event correlation, policy versions |
| **Information disclosure** | `notification` đọc DB/secret tenant khác | Least privilege, DB policy, KMS, scoped grants |
| **Denial of service** | Compromised worker gọi nhiều endpoints/queue để cạn quota | Rate budgets, network segregation, bulkheads |
| **Elevation of privilege** | Service gọi API IAM/admin, dùng token sai audience | SoD, deny-by-default, short-lived scoped identities |

### Không hứa chống mọi loại attacker

Nếu attacker kiểm soát root của node, issuer trust root hoặc cloud control plane, có thể phát sinh nguy cơ đánh cắp/giả mạo identity vượt ranh giới process thông thường. Một service identity thiết kế tốt **giảm blast radius trong threat model đã định**, không chứng minh hệ thống chống được mọi dạng compromise. Tùy mức rủi ro, có thể cần **dedicated nodes/accounts, hardware-backed credentials, confidential workloads, độc lập CA/issuer hoặc kiểm soát vận hành bổ sung**.

## 5. Security invariants và điều kiện nghiệm thu khởi điểm

Các bất biến `SI-xx` là **quy tắc nội bộ minh họa cho case study**, không phải thuật ngữ hoặc số mục trong chuẩn chính thức.

> **SI-01 — Distinct service principal:** Mỗi service/role có mức quyền và hậu quả khác nhau sử dụng principal riêng, có owner và scope rõ; không dùng một credential chung cho mọi backend.

> **SI-02 — Verified workload provenance:** Identity được cấp sau khi nền tảng xác thực đúng workload context, environment/namespace/service account và trust domain theo threat model.

> **SI-03 — No self-proclaimed identity:** Caller không thể nâng quyền bằng chuỗi `serviceName`, `X-Internal`, `X-Tenant-ID` hoặc metadata tự khai.

> **SI-04 — Audience-bound credentials:** Credentials/token chỉ được service được định danh nhận đúng audience/purpose; không dùng user ID token làm workload access token.

> **SI-05 — Least action privilege:** Notification không có quyền refund, ReportExporter không được thay IAM, BackupWriter không có quyền xóa retention/keys.

> **SI-06 — Resource/tenant scope:** Workload identity hợp lệ chưa đủ; phải kiểm job, tenant, owner, data classification và resource ở điểm sử dụng.

> **SI-07 — Separation of duties:** Các quyền create/approve/execute/refund/export/restore và policy change được phân tách theo rủi ro.

> **SI-08 — Short-lived credentials:** Identity credentials có TTL/rotation phù hợp, không tái sử dụng vô thời hạn và có kế hoạch revoke/incident.

> **SI-09 — No ambient secrets:** Worker ít tin cậy không nhận global DB passwords, cloud admin tokens hoặc signing keys không cần cho nhiệm vụ.

> **SI-10 — Confused deputy resistance:** Trusted broker/service kiểm caller, action, target resource, tenant, requested recipient và authoritative job context trước khi dùng quyền của chính nó.

> **SI-11 — Secure transport:** Peer/channel authentication và transport encryption phù hợp, không bỏ TLS verification để vượt sự cố.

> **SI-12 — Independent data control:** DB, object storage, KMS, message broker và egress policies vẫn giới hạn quyền khi network/mTLS peer hợp lệ.

> **SI-13 — Async freshness:** Delayed/retried jobs kiểm grant/role/resource version và state ở điểm thực thi, không tin authorization stale vĩnh viễn.

> **SI-14 — Fail secure:** Identity issuer, policy service, KMS hoặc broker lỗi không tự chuyển sang shared root credential hay allow-all.

> **SI-15 — Audit attribution:** Security event ghi verified workload principal, actor/delegation khi có, job/resource refs, decision/effects và policy/credential version mà không lộ token/PII.

> **SI-16 — Bounded blast radius:** Compromised workload không chiếm quyền node/cluster/tenant khác hoặc làm hết tài nguyên toàn hệ thống ngoài risk budget.

> **SI-17 — Independent revocation:** Có thể thu hồi quyền của `notification` mà không phải vô hiệu hóa mọi dịch vụ dùng chung principal.

> **SI-18 — Protected identity control plane:** Người phát hành identity, sửa trust policy và triển khai workloads không mặc định cùng một quyền với application runtime.

> **SI-19 — No forbidden effects:** DENY, revoked grant, expired token, failed auth hoặc policy timeout không tạo payment/export/DB mutation/vendor call trái quyền.

> **SI-20 — Positive business continuity:** Tác vụ hợp lệ vẫn hoạt động theo SLO khi phân quyền được bật; `deny-all` không được coi là chứng minh kiến trúc hữu dụng.

### Kiểm chứng mỗi invariant

Một assertion `notification` không được gọi refund cần kiểm **actual token/peer, policy backend, side effects ở payment ledger và cả direct HTTP/queue path**. Chỉ thấy API trả `403` chưa đủ nếu một job đã enqueue trước khi PEP chạy. Với `SI-17`, hãy thử revoke notification trong staging trong khi OrderAPI/PaymentService hợp lệ vẫn phục vụ.

## 6. Thiết kế identity inventory và ownership

Trước khi cấp một identity mới, cần xác định **service nào tồn tại, vì sao phải gọi hệ thống khác và chính xác quyền nào cần**. Một inventory có thể kết hợp application catalog, runtime deployment metadata, cloud IAM, database accounts, client certificates, queue consumers và CI identities; nhưng **chỉ đọc những nguồn đã được phép** trong môi trường triển khai thực tế.

### Service inventory cho CommerceHub

| Principal dự kiến | Owner | Dữ liệu/operation cần | Không cần |
| --- | --- | --- | --- |
| `svc-order-api` | Order team | Tạo/đọc order theo user/tenant đã verify | Refund trực tiếp, đọc raw backup |
| `svc-inventory` | Inventory team | Reserve/release hàng theo order grant | Đọc customer contact, thanh toán |
| `svc-payment-authorize` | Payments team | Authorize/capture theo payment contract | KMS admin, bulk customer export |
| `svc-payment-refund` | Payments/security owner | Refund theo actor approval, amount/state | Mọi payment account, tự sửa approval policy |
| `svc-notification` | Messaging team | Đọc contact projection và gửi message bound job | Refund, database global read |
| `svc-report-export` | Reporting/privacy owner | Tạo report đúng rows/fields/tenant/recipient | IAM edit, wildcard egress |
| `svc-backup-writer` | Backup team | Ghi immutable recovery copy theo retention | Restore vào production, xóa retention |
| `svc-restore-operator` | Recovery/security | Khôi phục staged scope theo approval | Sửa role policy và backup evidence tùy ý |
| `svc-audit-collector` | Security platform | Ghi audit events có schema | Đọc mọi tenant business DB |
| `ci-build-untrusted` | Build/platform | Build/test artifact không có production secrets | Deploy production, ký release |
| `ci-release-promoter` | Release security | Promote artifact đã duyệt bằng identity riêng | Chạy arbitrary PR code với credential đó |

### Identity không nên “nở” vô hạn

Nếu mọi replica có tên IAM role riêng phải tạo/cấp/revoke thủ công, khả năng vận hành suy giảm và dễ dùng chung root làm đường tắt. Có thể phân lớp:

- **Logical service principal** có policy stable cho role.
- **Ephemeral workload/instance credential** lấy qua issuer khi runtime đã được xác thực.
- **Job grant** làm giới hạn resource/tenant/purpose trong từng lần xử lý.

Như vậy có thể tự động rotate instances mà vẫn có identity chính xác trong audit. Không cần dùng một vĩnh viễn static API key cho mỗi pod.

### Owner có quyền gì?

Service owner có thể yêu cầu thêm permission và review tác động, nhưng không tự sửa luôn **IAM role, trust policy, issuer config, audit retention và deployment admission policy** khi rủi ro cao. Tách **requester/approver/deployer/monitor** hoặc dùng policy-as-code/JIT phù hợp.

## 7. Chọn cơ chế cấp danh tính: cloud workload identity, SPIFFE, mTLS hay token?

Không có một giao thức duy nhất phù hợp mọi nền tảng. Điểm cần kiểm là **authority nào xác nhận workload, bằng chứng nào cấp quyền nhận credential, peer xác minh thế nào, và quyền sau đó được áp tại đâu**.

### Các lựa chọn thường gặp

| Phương án | Thế mạnh | Thận trọng |
| --- | --- | --- |
| **Cloud workload identity federation** | Gắn workload runtime với IAM identity mà không nhúng long-lived cloud key | Trust relationship/issuer/audience/subject mappings có thể quá rộng |
| **Kubernetes ServiceAccount + token projection** | Token được cấp theo pod/namespace/service account và có thể ràng audience/TTL | Không tự là quyền service-to-service hoặc data resource authz |
| **SPIFFE/SPIRE-style workload identity** | Workload attestation, định danh SPIFFE URI, cấp X.509/JWT SVID | Phải vận hành trust domain, attestation policy, issuer/rotation/consumers |
| **Service mesh mTLS identities** | Peer authn giữa workloads, policy theo service | Proxy/mesh bypass, policy route/action và user delegation vẫn cần |
| **Managed identity của nền tảng** | Tránh hardcoded secret trên cloud workload có hỗ trợ | Cloud-specific scoping, metadata/token endpoint protection |
| **Short-lived OAuth client credentials** | Machine-to-machine access token có scopes/audience | Client authentication/secret custody, token replay, resource policy |
| **HSM/PKI-backed service certs** | Peer/instance identity với key management riêng | Provisioning, expiration, revocation và app-level authz |
| **Static API key/service password** | Đơn giản để bắt đầu | Dễ sao chép/khó quy trách nhiệm/rotate, cần hạn scope và expiry nếu buộc dùng |

### SPIFFE ID minh họa

```text
spiffe://prod.commercehub.internal/ns/orders/sa/order-api
spiffe://prod.commercehub.internal/ns/payments/sa/payment-refund
spiffe://prod.commercehub.internal/ns/messaging/sa/notification-worker
```

Đây là **định danh minh họa**; chuỗi `ns/.../sa/...` phụ thuộc quy ước registration/attestation được thiết kế, không bảo đảm rằng viết đúng URI là đã có identity tin cậy. Một workload cần được issuer/agent xác minh đủ điều kiện trước khi nhận **SVID** và bên nhận phải kiểm **trust bundle/trust domain/peer identity**. Chứng chỉ hợp lệ vẫn không đồng nghĩa có quyền `refund`.

### X.509-SVID so với JWT-SVID

- **X.509-SVID** thường phục vụ xác thực workload trong kênh mTLS; cần validation chain và identity từ chứng chỉ.
- **JWT-SVID** có thể được dùng làm token xác minh danh tính workload với audience cụ thể; cần kiểm issuer/trust bundle, chữ ký, audience và thời hạn.
- Tùy hệ thống, workload dùng mTLS tới gateway rồi trao đổi token/grant riêng tới service đích.
- Không dùng ID token dành cho trình duyệt hoặc token audience khác làm machine-to-machine credential.

Chi tiết implementation cần đối chiếu tài liệu và phiên bản nền tảng triển khai; **không tự ký/parse cryptography từ ví dụ trong bài**.

### Tránh một root của cả dev/staging/prod

Nếu development issuer có thể cấp `prod/payment-refund`, attacker ở dev có thể impersonate production. Dùng **trust domains, accounts/projects, issuer identities, audiences và policy boundaries** phù hợp giữa môi trường; không cho một staging certificate được production services chấp nhận như cùng service name.

## 8. Workload attestation và trust-to-credential binding

Để cấp identity riêng một cách đáng tin, issuer cần trả lời “workload requesting credential này có thực sự là role đã đăng ký không?”. Thường cần kết hợp **runtime platform identity, namespace/service account, workload labels/attested selectors, image/provenance hoặc cloud instance context** theo assurance target.

### Cấp identity có kiểm soát

```mermaid
sequenceDiagram
    participant R as Runtime scheduler
    participant W as Worker instance
    participant I as Workload issuer/agent
    participant P as Registration/policy authority
    participant S as Destination service
    R->>W: Start approved workload instance
    W->>I: Request short-lived credential
    I->>P: Verify workload selectors and trust domain
    P-->>I: Registered identity and issuance policy
    I-->>W: Scoped, time-bound workload credential
    W->>S: Authenticated connection/token
    S->>S: Verify peer, audience, action and resource scope
    S-->>W: PERMIT or DENY, safe audit
```

### Các trust assumption không được bỏ qua

- Ai có quyền tạo pod/service account hoặc gắn workload labels?
- AI/caller nào có thể gắn `serviceAccountName=payment-refund` vào workload bất kỳ?
- Runner có thể dùng service account production qua federation không?
- Node/agent có thể bị chiếm rồi cấp identity cho workload giả không?
- Credential được lưu ở filesystem/tmpfs/memory? Có bị mount sang container bên cạnh?
- Khi workload terminate hoặc thay role, identity cũ hết hạn/revoke thế nào?
- Replica được scheduling qua nhiều regions có được cấp đúng trust domain không?

### Trust policy quá rộng

Ví dụ anti-pattern: federated IAM role cho phép **mọi service account ở namespace `default`** assume role production; hoặc token exchange chấp nhận mọi JWT từ cùng issuer mà không kiểm `sub`/audience. Cần ràng **issuer, audience, subject/selectors, environment, workload type và role** với positive/negative tests.

### Attestation không thay kiểm soát artifact

Việc platform xác định pod dùng `serviceAccount=notification` không chứng minh code trong image không bị thay. Dùng thêm **artifact provenance/digest, signed release, deployment admission và runtime behavior monitoring** khi rủi ro yêu cầu. Ngược lại, image được ký không có nghĩa process đã nhận đúng IAM role; phải kiểm **effective permissions**.

## 9. Authentication vs authorization ở service-to-service

Một kết nối mTLS thành công xác nhận peer theo PKI đã được trust. Việc service A được gọi service B không tự cho phép nó **đọc mọi row** hoặc **thực hiện mọi RPC** trên B.

### Quyết định theo nhiều chiều

```text
decision = authorize(
  verifiedCallerIdentity,
  requestedAction,
  verifiedResourceOwner,
  tenantScope,
  jobOrUserDelegation,
  currentWorkflowState,
  securityPolicyVersion
)
```

### Ma trận service/action

| Caller identity | Action | Điểm kiểm | Kết quả mong đợi |
| --- | --- | --- | --- |
| `svc-order-api` | `inventory.reserve` | Inventory domain/tenant/order grant | PERMIT nếu order hợp lệ |
| `svc-notification` | `notification.send` | Messaging broker, approved recipient/job | PERMIT nếu job hợp lệ |
| `svc-notification` | `payment.refund` | Payment domain PEP | **DENY**, không tạo refund |
| `svc-report-export` | `report.read_rows(A)` | Warehouse/tenant scopes | PERMIT đúng fields/job |
| `svc-report-export` | `report.read_rows(B)` với job A | Data PEP | **DENY**, không đọc rows B |
| `svc-payment-refund` | `payment.refund(A)` | Approval/SoD/state/idempotency | Conditional PERMIT |
| `svc-backup-writer` | `backup.put_immutable` | Backup service policy | PERMIT trong scope |
| `svc-backup-writer` | `backup.delete_retention` | Backup control plane | **DENY** |
| `ci-build-untrusted` | `release.promote_prod` | Protected artifact promoter | **DENY** |

### Peer authorization và domain authorization

Service mesh hoặc gateway có thể kiểm **caller `svc-notification` được tới MessagingService port/route**. Nhưng `MessagingService` phải kiểm **job/tenant/recipient/message type và current grant** tại điểm gửi. Cho một service được gọi route `/messages` không tự là quyền gửi mọi message tới mọi người.

### Backend không tin internal headers

Mẫu sai:

```text
GET /internal/orders?id=...
X-Service-Name: payment-refund
X-Internal: true
X-Tenant-ID: Birch
```

Các giá trị này có thể do client hoặc compromised workload tự điền. Backend cần lấy **peer identity từ trusted channel/token** và tenant/resource từ **registry được bảo vệ**, không từ chuỗi được gửi. Khi chuyển tiếp user context, phải có **audience/expiry/binding** và backend kiểm lại quyền nghiệp vụ.

## 10. Least privilege theo hành động, dữ liệu và thời gian

Tách identity riêng là bước đầu; nếu tất cả identities vẫn có policy `*`, blast radius vẫn rộng. Mục tiêu là **thực quyền tối thiểu** ở từng downstream system.

### Phân rã theo ba trục

| Trục | Mô tả | Ví dụ |
| --- | --- | --- |
| **Action** | Chỉ operations cần thiết | `send_reminder`, không `refund_payment` |
| **Resource/tenant** | Chỉ object/rows/tenant đúng scope | `reportId=R7, tenant=Aster` |
| **Time/context** | Chỉ khi grant/job/approval hợp lệ | `expiresAt`, `grantVersion`, `approvalRef` |

### Permissions phải có đối tượng cụ thể

```yaml
# Pseudocode policy nội bộ, KHÔNG phải Kubernetes/IAM resource thực.
principal: svc-notification
allow:
  - action: message.send_reminder
    service: messaging-broker
    resourceScope: approved-job-recipient
    dataProjection: [recipientRef, localizedTemplateId, orderRef]
deny:
  - payment.refund
  - database.query_all
  - iam.change_policy
  - backup.delete_retention
  - external.http_any_url
```

Một policy app-level **không thay** IAM/storage/network controls. Nếu service account có trực tiếp DB admin password, nó có thể bỏ qua broker và đọc dữ liệu bất chấp API policy. Cần test **effective DB, object storage, KMS, message broker và network privileges**, không chỉ hàm `canAccess`.

### Tách credential issuance khỏi business approval

Workload identity được cấp bởi nền tảng chứng minh “đây là `payment-refund`”. Lệnh refund cần thêm **approved intent** gồm payment, amount, actor/role, tenant, state/version, idempotency key và SoD. Không cấp payment refund quyền cho `svc-notification` chỉ vì tên service nằm trong cùng namespace.

## 11. Delegation và confused deputy: “thay mặt người dùng” không có nghĩa toàn quyền

Một service có quyền rộng thay mặt người dùng có thể bị lợi dụng: attacker gửi một resource ID ngoài phạm vi, service dùng database identity của mình đọc tài liệu đó rồi trả về cho attacker. Đây là **confused deputy**: deputy có quyền nhưng không kiểm yêu cầu của caller.

### Chuỗi ủy quyền mẫu

```text
Alice (tenant Aster, can read Order A)
  -> Gateway (verified Alice session)
  -> OrderAPI (svc-order-api + Alice context)
  -> ReportExporter (svc-report-export + specific job grant)
  -> DataService (tenant Aster rows projection)
  -> Recipient broker (approved Aster destination)
```

Mỗi hop cần biết **caller workload, người dùng liên quan nếu có, intent, resource/tenant, audience, TTL và authority**. Một header `X-User-ID=Alice` được copy qua 5 services không thay được end-to-end delegation được xác minh.

### Ba cách giảm quyền cho deputy

1. **Backend domain PEP:** recheck resource ownership/action/state khi đọc/ghi; giảm tác động cả khi gateway bị bypass.
2. **Capability/job grant:** trusted registry lưu exact action/tenant/resource/recipient với TTL và issuer; worker chỉ nhận opaque job ID, broker xác minh lại.
3. **Data-layer constraints:** database row-level constraints, tenant-specific store/keys, object ACL và network egress giảm đường bỏ qua.

### Delegated token và token exchange

Nếu service-to-service cần truyền user authority, dùng **token/exchange hoặc assertion theo audience cụ thể**, short-lived và xác minh bởi đích; không chuyển raw access token dành cho frontend tới mọi service hoặc vendor. Một service có thể có **hai identities đồng thời**: identity workload để xác minh peer và quyền được ủy quyền của user để xác minh intent. Không ghép chúng bằng cách lấy union mọi roles rồi Permit.

### Khi không có end-user

Scheduled maintenance hoặc reconciliation job có thể không có user trực tiếp. Dùng **service/job identity + maintenance policy + approval nếu nhạy cảm**, không bịa một `userId=admin` để qua API. Log nên ghi `initiator=scheduled-job` và verified operator/approval khi có.

## 12. Queue, events và background jobs: đừng mất danh tính ở ranh giới bất đồng bộ

Luồng HTTP thường chứa caller context ngay lúc request đến. Khi `OrderAPI` tạo event vào queue, vài phút sau worker nhận message trong khi **role, resource ownership, policy hoặc consent state đã thay đổi**. Một message do producer gửi không tự là cấp phép vĩnh viễn cho consumer.

### Phân lớp authority

- **Producer identity:** ai có quyền publish loại event/route vào queue?
- **Message provenance:** event đến từ producer đã xác minh; payload/version/tenant binding nào cần integrity?
- **Consumer workload identity:** ai được subscribe và xử lý event?
- **Job grant:** consumer được làm exact action trên những resources/recipient nào, trong thời hạn nào?
- **Current-state check:** tại điểm thực thi, resource/tenant/role/policy có còn đủ điều kiện?
- **Idempotency/effect ledger:** redelivery/retry không tạo tiền/notification/export trùng.

### Contract event minh họa

```json
{
  "eventType": "order.reminder.requested",
  "eventVersion": 1,
  "jobId": "job-opaque-731",
  "orderRef": "order-opaque-123",
  "tenantRef": "tenant-aster",
  "producerRef": "svc-order-api",
  "purpose": "send_order_reminder",
  "grantRef": "grant-opaque-99",
  "deadline": "2026-12-03T06:00:00Z"
}
```

**Không tin mọi field do event tự ghi.** Queue metadata `producerRef` có thể chỉ là một string; khi cần chống message tampering/provenance spoofing, phải dựa trên **authenticated broker producer identity, topic/queue ACL, trusted job registry hoặc chữ ký/nguồn tin cậy**. Consumer lấy verified tenant/order/recipient từ authority của job, không cho event tự chỉ định một tenant khác.

### Chống stale authority

```text
At enqueue:
  verify actor/intent; bind job/action/resource/tenant/recipient.

At dequeue:
  authenticate workload; verify producer/job provenance.

At effect:
  recheck grant expiry/version, resource state,
  recipient/purpose constraints, idempotency.

On fail:
  do not send/do not refund/do not export; write safe result.
```

Nếu workflow cho phép một giao dịch đã được duyệt tiếp tục dù user logout, phải ghi **điều kiện nghiệp vụ và pháp lý/contract** rõ. Không áp nguyên tắc “mọi logout hủy mọi giao dịch” cho tất cả; đồng thời không mặc định queued job hợp lệ vĩnh viễn.

### Tách broker IAM khỏi payload authorization

Một worker có `queue.consume` không tự có quyền `payment.refund`. Một producer có `queue.publish` không tự có quyền tạo một job refund hợp lệ. Queue ACL kiểm **đường truyền message**, còn Payment domain PEP kiểm **hiệu lực của nghiệp vụ**.

## 13. Service identity trong Kubernetes và cloud

Tại một nền tảng container, tách role theo **namespace, service account, workload identity binding và cloud IAM roles** là một pattern thường gặp. Cấu hình cụ thể phụ thuộc provider và runtime version.

### Sơ đồ ánh xạ

```text
Deployment order-api
  -> Kubernetes ServiceAccount order-api
  -> workload principal svc-order-api
  -> API operations order.create/read_scoped

Deployment notification-worker
  -> Kubernetes ServiceAccount notification-worker
  -> workload principal svc-notification
  -> messaging broker send_reminder only

Job payment-refund
  -> dedicated ServiceAccount payment-refund
  -> workload principal svc-payment-refund
  -> approved payment operation + job grant
```

### Kubernetes manifest minh họa (không triển khai nguyên trạng)

```yaml
# Fragment minh họa của Pod spec; phải bổ sung Deployment, admission,
# mesh/network policy, credential issuer và cloud IAM role bindings.
spec:
  serviceAccountName: notification-worker
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example/notification-worker@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 512Mi
```

**Giới hạn quan trọng:** `automountServiceAccountToken: false` giúp tránh auto-mount token mặc định, nhưng một workload identity solution khác có thể cần **projected/audience-bound token riêng** hoặc agent/sock; không tắt bừa cơ chế issuer đang dùng mà không thiết kế cách lấy credential. `runAsNonRoot`/seccomp/readonly root không tự chứng minh IAM, tenant isolation hoặc broker authz.

### Cloud federation bindings

Một trust policy gợi ý chỉ cho đúng **issuer, audience và subject** (ví dụ `system:serviceaccount:messaging:notification-worker`) assume role `notification-send`. Không dùng pattern wildcard cho **mọi namespace/SA, mọi environment, mọi audience** chỉ vì triển khai đơn giản. Đối chiếu semantics thực của cloud provider và kiểm **effective role assumption** bằng identity fixtures.

### Node trust và sidecar

Nếu nhiều pods cùng node có rủi ro cao, có thể cần identity agent/mesh, node isolation, sandbox runtime hoặc dedicated worker pool. Không được coi service account name là bảo đảm chống attacker có quyền root trên node. Tách trust domains (dev/staging/prod; regions nếu cần) và không cho một CA/issuer kém tin cậy cấp principal production.

## 14. Workload authentication bằng mTLS và token có audience

Hai dịch vụ thường cần cả **xác minh peer trong kết nối** và **scope cho requested action**. Mẫu đơn giản:

```mermaid
sequenceDiagram
    participant N as NotificationWorker
    participant M as MessagingService
    participant I as Identity verifier/trust bundle
    participant J as Trusted job registry
    N->>M: mTLS connection + send_reminder(jobId)
    M->>I: Verify peer identity/trust domain
    I-->>M: svc-notification verified
    M->>J: Fetch job, tenant, recipient, grant
    J-->>M: Trusted job context
    M->>M: Check action, expiry, allowed recipient
    alt Authorized
      M-->>N: Accepted, effect ID
    else Unauthorized or unavailable
      M-->>N: Denied/held, no outbound send
    end
```

### Không đồng nhất mTLS và user delegation

Một mTLS peer `svc-order-api` gọi `PaymentService` cho user Alice. Peer authn chỉ kiểm `OrderAPI` là workload hợp lệ; PaymentService vẫn cần **approved payment intent, tenant, amount, user/actor authorization và workflow state**. Không dùng nguyên cert identity làm “người dùng đã đồng ý”.

### Các điều kiện của token

| Điều kiện | Tại sao cần |
| --- | --- |
| Trusted `iss` | Không nhận token từ issuer lạ/dev |
| Exact `aud` | Token cho MessagingService không dùng ở PaymentService |
| Valid `exp`/`nbf` | Không dùng token hết hạn/chưa có hiệu lực |
| Allowed token type/scope | Không lấy login ID token làm service access token |
| Subject/workload binding | Biết chính principal gọi, không tin `serviceName` trong JSON |
| Proof-of-possession/binding khi áp dụng | Hạn chế giá trị token bị copy |
| Revocation/freshness | Role/grant hết hiệu lực không cho hành động nhạy cảm |
| Safe clock skew | Không mở cửa sổ gia hạn vô hạn |

Nếu dùng self-contained JWT, revocation không tự tức thời ở mọi nơi. Cần thiết kế **short TTL, current-state lookup, denylist/version hoặc rotation** tương xứng rủi ro; không nói “xóa token khỏi worker” là đủ khi token đã bị sao chép.

### Tránh token forwarding sai audience

Token cấp cho `ReportAPI` không nên được đưa sang vendor notification. Khi cần gọi thay người dùng, dùng **token exchange/on-behalf-of flow** với audience riêng, subject/actor chain và phạm vi tối thiểu; hoặc giữ quyền ở server-side broker. Không truyền bearer tokens trong URL/log/exception.

## 15. Database IAM và row/tenant permissions

Việc tách identities chỉ có ý nghĩa nếu chúng thực sự **không cùng có một DB master credential**. Với database dùng nhiều tenant, cần chọn cách cô lập theo threat model: **separate DB/schema/role, row-level policies, stored procedures/brokers, query projections hoặc kết hợp**.

### Ví dụ role cấp DB

| DB principal | Được cấp | Không cấp |
| --- | --- | --- |
| `db-order-api` | Orders theo tenancy constraints, approved writes | Refund ledger update, raw audit deletion |
| `db-payment-service` | Payment state/ledger via approved operation | Customer profile bulk query |
| `db-report-worker` | Report projections theo job/tenant/purpose | All-tenant SELECT/GRANT ROLE |
| `db-notification` | Có thể không cần DB trực tiếp; dùng contact broker | `SELECT * FROM customers` |
| `db-audit-collector` | Append event schema qua scoped API | Business data read/UPDATE audit |
| `db-migration-admin` | Schema maintenance có approval/timebound | Runtime service thường trực |

### Row-level authorization không chỉ là WHERE do client gửi

Anti-pattern:

```sql
-- Sai khi tenant_id đến trực tiếp từ payload mà không verify.
SELECT * FROM documents WHERE tenant_id = :clientTenantId;
```

Hướng an toàn hơn là **verified tenant context** từ principal/job authoritative source, ràng buộc ở domain PEP và DB role/row policy khi có, với tests cross-tenant. Nếu dùng connection pool, cần bảo đảm **tenant session context reset giữa requests** và không dựa vào mutable global variable chia sẻ cho nhiều concurrent sessions.

### Token-based database auth

Một số platform cấp database credential ngắn hạn dựa workload identity. Đây là cải tiến so với password vĩnh viễn, nhưng nếu role được cấp `SELECT ANY TABLE`, vẫn không có least privilege. Cần kiểm **effective DB GRANTs, search path/schema, row policies, privilege escalation, stored procedure execution và IAM mapping**.

### Quyền qua dữ liệu dẫn xuất

Một worker không được đọc raw customer data nhưng có quyền query `analytics_summary` chứa nhóm có ít người vẫn có thể suy đoán PII. Cần xét **fields, aggregates, cache/index, lineage và export controls**; tách identity không giải quyết tự động các rủi ro dữ liệu dẫn xuất.

## 16. KMS, object storage, backup và secret access theo workload

Các hệ thống có key, object storage và backup thường tập trung quyền rất cao. Cần phân biệt **đọc object, giải mã key, tạo bản sao, thay retention, restore, xóa key**; một workload không nên có tất cả chỉ vì có identity hợp lệ.

### Ma trận quyền

| Principal | Object storage | KMS | Backup/restore |
| --- | --- | --- | --- |
| `svc-notification` | Không đọc tài liệu khách hàng | Không decrypt backup key | Không truy cập backup |
| `svc-report-export` | Write một private job output | Chỉ key operation cần qua scoped service | Không thay retention |
| `svc-backup-writer` | Write backup target có bảo vệ | Encrypt/GenerateDataKey theo policy | Không delete/restore/retention admin |
| `svc-restore-operator` | Read staged backup khi approved | Decrypt qua approved recovery workflow | Restore theo staged scope và audit |
| `svc-key-policy-admin` | Không tự truy cập raw customer data | Change key policy qua SoD/JIT | Không đơn phương xóa restore evidence |

### Encryption không thay authorization

Nếu `svc-notification` có quyền dùng KMS key để giải mã mọi tenant, việc “dữ liệu được mã hóa” không giảm quyền của worker. Cần **key/resource policies, scope, encryption context được verified, ownership checks và actual decrypt tests**.

### Key and credential failure modes

Nếu backup writer bị thu hồi key giữa chừng, backup job phải có outcome rõ, không silently viết unencrypted copy. Nếu restore operator được cấp key nhưng thiếu tenant/job approval, không tự restore dữ liệu production. Khi key rotation, cần **khả năng phục hồi các backup cũ theo retention** mà không để key cũ active mãi không kiểm soát.

### Secret manager

Không đưa mọi secrets vào pod environment hoặc generic `readAllSecrets` của service account. Có thể dùng **secret manager/vault scoped access + short-lived credentials + rotation**, với caching policy và safe error handling. Không log secret values trong debug, core dumps hoặc traces; tests dùng canary secret **không có quyền sản xuất**.

### Trusted time và replay

Token expiry, backup retention và approved restore window cần tránh việc worker dùng local system time tự chỉnh để tự kéo dài quyền. Xác minh clock/time policy ở authority và backend, dùng **fencing/version/ledger** khi reprocessing có thể gây side effects.

## 17. Egress, vendor identities và recipient-bound authorization

Một service identity riêng cho `ReportExporter` vẫn có thể làm rò dữ liệu nếu nó có `httpPost(anyUrl, anyData)`. Egress là **một trust boundary khác** cần kiểm recipient, action, purpose, fields và network.

### Contract xuất báo cáo

```text
producer: svc-report-export
jobId: job-opaque-84
tenant: Aster (verified from trusted registry)
action: report.export
dataset: invoices-authorized-view
fieldProjection: [invoiceRef, amount, timestamp]
recipient: recipient-ref-in-approved-registry
destination: bound HTTPS endpoint / approved region
recordLimit: 500
expiresAt: short time
```

Một grant này không cho phép `svc-report-export`:

- Đọc tenant Birch/Cedar, ngay cả khi payload chỉ định `tenant=Birch`.
- Export raw customer profile hoặc decrypted backup.
- Chọn URL/region tùy ý ngoài recipient registry.
- Dùng credential của `NotificationWorker` hoặc cloud admin để gọi vendor.
- Tự nâng limit bằng cách sửa `recordLimit` trong message.

### External vendor authentication

Ứng dụng có thể dùng OAuth client, scoped API key, mTLS hoặc signed request để gọi vendor; credential **chỉ cho vendor/audience/endpoint phù hợp**, không gửi sang redirect host lạ. Vendor response vẫn là **untrusted data** trước domain validation. Hợp đồng provider về retention, logging, onward transfer và privacy cần review riêng; identity không tự bảo đảm data recipient tuân thủ mục đích.

### Chống SSRF và direct egress bypass

Broker kiểm **registered destination, URI scheme, DNS/IP/ranges, redirects, request bytes, response size và timeouts** theo threat model. Cần network enforcement độc lập để worker không đi Internet trực tiếp bỏ qua broker. Không chặn chỉ bằng `hostname.startsWith("approved")` hoặc allow tất cả `https://`.

### API key của vendor không thuộc worker tùy ý

Nếu mọi worker được mount cùng một `VENDOR_GLOBAL_API_KEY`, compromised notification có thể gửi export của reporting. Giữ key ở broker theo **per-connector identity**, chỉ broker thực hiện method/recipient đã duyệt; audit caller identity và job association.

## 18. Lifecycle: cấp, gia hạn, thu hồi và thay service identity

Identity riêng chỉ hữu ích khi nó có **vòng đời được quản lý và khả năng thu hồi độc lập**. Các key/token chung tồn tại nhiều năm thường tạo rủi ro khó phát hiện, khó rotate và có thể nằm trong image, CI artifacts hoặc logs.

### Vòng đời danh tính

```mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> REVIEWED: owner + capability + threat review
    REVIEWED --> REGISTERED: trust binding approved
    REGISTERED --> ISSUED: workload attestation
    ISSUED --> ACTIVE: peer and policy verified
    ACTIVE --> ROTATING: short-lived renewal
    ROTATING --> ACTIVE: new credential verified
    ACTIVE --> SUSPENDED: incident/privilege drift
    SUSPENDED --> REVOKED: disable trust binding / grant
    ACTIVE --> RETIRED: workload decommission
    REVOKED --> CLOSED: verify no old credential accepted
    RETIRED --> CLOSED: remove roles, keys and paths
    CLOSED --> [*]
```

### Cấp quyền

Một request “service mới cần quyền DB” phải nêu **service owner, workload binding, environment, exact actions/data, tenant/resource, issuer/audience, TTL, failure behavior và test**. Nếu thiếu dữ liệu, mặc định **deny/review**, không cấp role `db-admin` tạm.

### Rotation

Token/chứng chỉ ngắn hạn giảm thời gian có hiệu lực nếu bị lộ. Tuy nhiên rotation còn đòi hỏi **client renewal, clock synchronization, CA/key trust overlap có kiểm soát, retry behavior, credential caching** và testing trong staging. Một quy trình rotate làm tất cả requests lỗi có thể dẫn tới việc người vận hành tắt verify; cần dự phòng.

### Revocation

Có thể revoke ở nhiều lớp:

- **Issuer/trust binding:** không cấp credential mới cho workload cũ.
- **Service authorization policy:** ngừng cấp action từ principal đó.
- **Grant/job registry:** vô hiệu hóa task/tenant/resource grants.
- **IAM/DB/KMS:** thu hồi effective roles/access.
- **Network egress:** chặn kết nối từ workload/namespace nghi ngờ.
- **Runtime scheduling:** quarantine/kill pod/instance, deploy bản an toàn.

**Không đồng nhất revoke issuer với revoke token đã cấp.** Token self-contained hoặc certificates còn TTL có thể vẫn được chấp nhận nếu backend chưa cập nhật policy/trust cache. Critical actions cần **fresh decision/short TTL/revocation handling** theo risk.

### Decommission

Xóa deployment không tự xóa service account, federated trust, IAM roles, DB users, queue topics và vendor API keys. Checklist decommission cần **enumerate all grants/credentials/certificates/trust bindings/data access paths** và test actor cũ không còn quyền.

## 19. Fail secure và availability khi identity system lỗi

Workload issuer, PKI, token exchange, trust bundle distribution hoặc PDP có thể bị lỗi. Không có “always allow” hợp lệ cho mọi action, nhưng cũng không nên để một lỗi thứ yếu khiến public static resources hoặc health checks tự động dừng.

### Bảng hành vi theo action

| Tình huống lỗi | Hành vi không an toàn | Hành vi mong đợi theo contract |
| --- | --- | --- |
| Identity issuer timeout | Dùng shared `internal-admin` token fallback | Giữ credential còn hợp lệ theo bounded TTL, nếu không có thì HOLD/DENY sensitive call |
| mTLS peer không xác thực | Gửi HTTP plaintext qua đường nội bộ | Reject hoặc degraded path có authn tương đương được review |
| Token audience sai | Chấp nhận token chỉ vì signature hợp lệ | DENY, audit reason không lộ raw token |
| PDP unavailable | Cho refund vì `policyDefault=ALLOW` | Fail secure, no ledger write |
| Job grant expired | Cho queued worker dùng role rộng | Re-evaluate/requeue hợp lệ hoặc cancel; không bypass |
| KMS unavailable | Viết plaintext backup tạm | Fail safe, record state/retry có budget |
| Audit sink lỗi | Log raw credentials ra stdout | Safe buffer/hold tùy action và policy |
| Credential rotation mismatch | Disable TLS verification | Reconcile issuer/trust bundle và rollback được duyệt |
| Notification outage | Chặn toàn checkout không cần thiết | Bulkhead/queue state, giữ core actions phù hợp |
| Regional identity failover | Tin bất kỳ staging issuer | Explicit trust-domain/failover policy |

### Lợi ích của identity tách biệt khi incident

Khi `NotificationWorker` bị compromised, có thể **block `svc-notification` và những grants liên quan** trong khi `OrderAPI`, `PaymentService` vẫn dùng identities riêng. Tuy vậy, nếu các service dùng chung **network pool, KMS key, DB root hoặc node credentials**, compromise có thể vẫn lan. Revocation cần bao quát **thực quyền hiệu lực**, không chỉ principal label.

### Cân bằng downtime và integrity

Một service public read-only có thể dùng cached data không nhạy cảm khi issuer tạm lỗi nếu policy cho phép; một refund không có verified caller/job/approval phải DENY/HOLD. Mỗi degraded mode cần **owner, TTL, metrics, không mở rộng quyền và test positive/negative**.

### Recovery runbook tối thiểu

Quarantine compromised workload, revoke trust binding/grants, kiểm token/cert TTL, rotate secrets có thể lộ, audit actual downstream effects, rebuild artifact được duyệt, verify service-to-service boundaries, rollout canary rồi reprocess jobs idempotent. Không “cứ khởi động lại pod là xong” nếu credential đã bị đánh cắp.

## 20. Audit attribution, data minimization và privacy

Một hệ thống dùng một shared principal ghi mọi dòng `actor=internal` sẽ khó phân biệt hành vi bình thường và lạm dụng. Identity riêng cần được **propagate vào audit dưới dạng có nguồn**, nhưng logging không được tạo kênh lộ bearer token, PII hoặc private data.

### Event schema

```json
{
  "eventType": "service.policy.decision",
  "requestId": "req-opaque-731",
  "verifiedWorkloadRef": "svc-notification",
  "workloadInstanceRef": "instance-opaque-7",
  "verifiedTenantRef": "tenant-aster",
  "userDelegationRef": null,
  "jobRef": "job-opaque-731",
  "requestedAction": "message.send_reminder",
  "resourceRef": "order-opaque-123",
  "policyVersion": "notification-policy-v8",
  "decision": "PERMIT",
  "effectRef": "send-opaque-44",
  "credentialVersionRef": "issuer-opaque-2"
}
```

**Credential version/ref không phải plaintext token, cert private key hoặc raw JWT.** Event cần phân biệt `authorized to attempt` với `effect committed` và `provider acknowledged`; một accepted queue job chưa chứng minh SMS/email đã gửi, cũng không chứng minh provider đã xóa dữ liệu.

### Những câu hỏi audit phải trả lời

- Identity nào gọi action, qua entry point nào, với peer identity nào?
- User/partner nào thực sự yêu cầu (nếu có), và authority chain được verified ra sao?
- Resource/tenant nào được đọc/ghi? Có field projection và purpose không?
- Credential/issuer, policy, grant, artifact và deployment versions tại thời điểm action?
- Effect nào xảy ra ở database, queue, object store, payment provider, egress?
- Khi DENY hoặc timeout, có side effect nào trái quyền?
- Ai thay IAM/trust/issuer config trước sự cố, review/approval nào?

### Không để logs trở thành identity bypass

Nếu analyst có quyền tìm mọi raw logs/headers, họ có thể lấy token/PII ngoài scope; cần **structured redaction, access controls, retention, audit-of-query/export và safe canary scans**. Metrics labels không nên chứa raw user IDs, full JWT hoặc tên tài liệu. Error fallback không được dump `process.env` để “dễ debug issuer”.

### Correlation không tự là chứng cứ nguồn

`traceId` hoặc `X-Request-ID` có thể do client tự đặt. Dùng server-generated trace context có trust boundary, audit verified principal riêng; không lấy một trace ID “đến từ internal service” làm bằng chứng caller identity. Khi hỗ trợ distributed tracing, vẫn cần ngăn propagation của raw Authorization/Cookie và quy định access theo data classification.

## 21. Control-plane identity, CI/CD và supply chain

Đôi khi lỗ hổng nghiêm trọng không ở runtime mà ở **quyền tạo identity**. Nếu một developer có thể sửa deployment để dùng `payment-refund` service account hoặc một untrusted CI job có thể assume `prod-admin`, mọi ranh giới downstream có thể bị vô hiệu hóa từ control plane.

### Tách ba miền quyền

| Miền | Identity | Hạn chế |
| --- | --- | --- |
| **Build/test** | `ci-build-untrusted`, test-only identity | Không prod secrets, không sửa prod trust |
| **Promote/deploy** | `ci-release-promoter`, deployer scoped | Chỉ artifact/config đã được review, không arbitrary PR code |
| **Run production** | Per-service workload identity | Không tự sửa issuer/IAM/admission policy |

### Pipeline mẫu

```mermaid
flowchart LR
    SRC["Reviewed code + dependency lock"] --> BUILD["Isolated builder without prod roles"]
    BUILD --> ART["Signed/provenance-aware artifact digest"]
    ART --> REVIEW["Protected promotion and policy checks"]
    REVIEW --> DEPLOY["Scoped deployer + admission"]
    DEPLOY --> RUNTIME["Workload identity issued after attestation"]
    RUNTIME --> AUTH["Service/DB/KMS PEP"]
```

### Trust bindings cần review như code bảo mật

Đổi `serviceAccountName`, IAM trust role subject, namespace, allowed issuer, audience, deployment selectors hoặc cluster admission rules có thể cấp quyền rất lớn. Cần **policy-as-code, semantic privilege diff, approval/SoD, staged deployment, effective runtime readback và rollback**.

### Pin image không thay identity

Artifact có digest/attestation hợp lệ chứng minh một phần **nguồn build**; không bảo đảm runtime được cấp đúng service role. Ngược lại, identity được cấp đúng không bảo đảm code không bị supply-chain compromise. Kết hợp **artifact trust + runtime attestation + authorization + monitoring**.

### Tránh leaked CI credentials

Một build step có thể chạy install scripts của dependency không tin cậy. CI không nên có sẵn production tokens, artifact signing keys hoặc privileged cloud credentials tại trust zone này. Tách protected promote step và kiểm caches/PR contexts; test bằng fixtures, không thử exfil secrets thật.

## 22. Multi-tenant isolation và identity granularity

Một service phục vụ 1.000 tenant không nhất thiết phải có 1.000 cloud roles, nhưng **tenant scope phải được enforce tại data/use boundary**. Shared logical workload principal có thể đủ cho một service broker an toàn; với dữ liệu Restricted hoặc tenant đặc biệt, có thể cần tách **account/cluster/namespace/key/role**.

### Bốn mô hình minh họa

| Mô hình | Dùng khi | Rủi ro còn lại |
| --- | --- | --- |
| Một service identity + domain tenant PEP | Rất nhiều tenants, shared app runtime | Bug PEP hoặc broad DB role có thể ảnh hưởng nhiều tenant |
| Per-tenant job grant trên shared service | Background tasks có scope cụ thể | Worker đã bị chiếm có thể thao túng job nếu broker sai |
| Per-tenant workload identity/namespace | Tenant nhạy cảm, ranh giới vận hành | Shared host/control-plane, keys, network vẫn có thể nối |
| Per-tenant project/account/cluster | Isolation cao theo business/regulatory/risk | Chi phí, policy consistency, admin/root trust còn cần |

### Data layer là ranh giới cuối

Một `svc-report-export` chung vẫn có thể yêu cầu `readRows(tenant=B)` dù job thuộc A. Broker/data service phải lấy tenant từ **trusted registry**, áp row/field-level policy và quota, không tin `tenantId` trong payload hoặc `serviceAccount` là đủ.

### Reused worker pools

Trong worker pool, job A và job B có thể chạy tuần tự hoặc song song. Không để **cache, temp files, file descriptors, credential lease hoặc mutable global tenant context** từ A rò sang B. Dùng per-job isolation, bounded lifecycle và cleanup/reconciliation. Với threat model cao, ephemeral worker per job hoặc stronger runtime boundary có thể cần.

### Side channels và resource fairness

Tenants có thể suy đoán activity từ queue wait time/usage reports, hoặc noisy tenant làm cạn CPU và connection pool. Identity quota keys cần dựa verified tenant, không header tự khai. Thiết kế **per-tenant rate/cost/connection budgets** và kiểm positive journeys của các tenant khác trong fault scenarios.

### Nguyên tắc chọn mức tách

Không quyết định đơn giản theo “microservices phải có identity riêng, vậy đủ”. Đánh giá **data classification, cross-tenant impact, required isolation assurance, privilege overlap, revocation boundary, rotation ownership, operational cost và recovery**; ghi ADR cho sự lựa chọn.

## 23. TypeScript pseudocode: xác thực caller và kiểm grant theo job

Đây là **mã giả thiết kế** cho case study, không phải thư viện identity/authorization hoàn chỉnh. `VerifiedWorkload` chỉ được tạo bởi **trusted middleware/peer verifier**; `TrustedJob` được lấy từ registry có kiểm soát. Không cho client cast một JSON object thành loại trusted rồi tin ngay.

### 23.1. Mô hình identity và job

```ts
type VerifiedWorkload = Readonly<{
  principalRef: "svc-notification" | "svc-report-export" | "svc-payment-refund";
  trustDomain: "prod.commercehub.internal";
  instanceRef: string;
  credentialExpiresAtMs: number;
}>;

type TrustedJob = Readonly<{
  id: string;
  tenantRef: string;
  action: "message.send_reminder" | "report.export" | "payment.refund";
  resourceRef: string;
  approvedRecipientRef?: string;
  fieldProjection?: readonly string[];
  maxRecords?: number;
  expiresAtMs: number;
  grantVersion: number;
  state: "APPROVED" | "RUNNING" | "REVOKED" | "COMPLETED";
}>;

type JobRequest = Readonly<{
  jobId: string;
  action: TrustedJob["action"];
  resourceRef: string;
}>;

type Decision =
  | { kind: "DENY"; reason: string }
  | { kind: "PERMIT"; job: TrustedJob };
```

### 23.2. Permission mapping theo service

```ts
const allowedActions: Readonly<Record<
  VerifiedWorkload["principalRef"],
  readonly TrustedJob["action"][]
>> = {
  "svc-notification": ["message.send_reminder"],
  "svc-report-export": ["report.export"],
  "svc-payment-refund": ["payment.refund"]
};

function canServiceInvoke(
  caller: VerifiedWorkload,
  action: TrustedJob["action"]
): boolean {
  return allowedActions[caller.principalRef].includes(action);
}
```

Mapping là **lớp check coarse-grained**; không thể dùng thay resource owner/tenant/job grant. Phải kiểm runtime IAM/mesh/backend policies độc lập, không để service nhảy thẳng sang database với tài khoản global.

### 23.3. Backend authorization có trusted context

```ts
async function authorizeJobOperation(
  caller: VerifiedWorkload,
  req: JobRequest
): Promise<Decision> {
  if (caller.trustDomain !== "prod.commercehub.internal") {
    return { kind: "DENY", reason: "WRONG_TRUST_DOMAIN" };
  }
  if (clock.nowMs() >= caller.credentialExpiresAtMs) {
    return { kind: "DENY", reason: "EXPIRED_CREDENTIAL" };
  }
  if (!canServiceInvoke(caller, req.action)) {
    return { kind: "DENY", reason: "SERVICE_ACTION_NOT_ALLOWED" };
  }

  // Lookup comes from a protected registry, not worker-supplied tenantId.
  const job = await trustedJobRegistry.get(req.jobId);
  if (!job || job.state !== "APPROVED") {
    return { kind: "DENY", reason: "NO_APPROVED_JOB" };
  }
  if (job.action !== req.action || job.resourceRef !== req.resourceRef) {
    return { kind: "DENY", reason: "JOB_SCOPE_MISMATCH" };
  }
  if (clock.nowMs() >= job.expiresAtMs) {
    return { kind: "DENY", reason: "EXPIRED_JOB" };
  }

  const grant = await trustedGrantRegistry.get(req.jobId, caller.principalRef);
  if (!grant || grant.revoked || grant.version !== job.grantVersion) {
    return { kind: "DENY", reason: "REVOKED_GRANT" };
  }
  if (grant.tenantRef !== job.tenantRef || grant.action !== job.action) {
    return { kind: "DENY", reason: "GRANT_MISMATCH" };
  }
  const resource = await resourceRegistry.getTrusted(job.resourceRef);
  if (!resource || resource.tenantRef !== job.tenantRef) {
    return { kind: "DENY", reason: "RESOURCE_SCOPE_MISMATCH" };
  }

  return { kind: "PERMIT", job };
}
```

**Điểm còn phải xây ở production:** identity verifier thực ở TLS/token boundary, trusted job creation/approval, transaction/fencing chống TOCTOU, tenant owner check trong database, idempotency, rate budgets, error/audit safety, revocation propagation và **resource content/field validation**. `PERMIT` lúc đọc registry không có nghĩa luôn `PERMIT` tại lúc effect được commit.

### 23.4. No forbidden effect khi không được phép

```ts
async function handleOperation(
  verifiedPeer: VerifiedWorkload,
  request: JobRequest
): Promise<{ kind: "ACCEPTED" | "DENIED" }> {
  const decision = await authorizeJobOperation(verifiedPeer, request);
  await safeAudit.emitDecision({
    principalRef: verifiedPeer.principalRef,
    jobRef: request.jobId,
    action: request.action,
    decision: decision.kind
  });
  if (decision.kind !== "PERMIT") return { kind: "DENIED" };

  // Fencing/idempotency is enforced in the effect service, not this helper.
  const effect = await domainEffectService.commitAuthorizedJob({
    trustedJob: decision.job,
    caller: verifiedPeer,
    expectedGrantVersion: decision.job.grantVersion,
    idempotencyKey: decision.job.id
  });
  return effect.kind === "COMMITTED"
    ? { kind: "ACCEPTED" }
    : { kind: "DENIED" };
}
```

**Quan trọng:** `commitAuthorizedJob` phải recheck scope/grant/resource/tenant/approval tại thời điểm effect, có conditional state và giới hạn quyền DB/KMS. Việc pass một object tên `trustedJob` không tự đảm bảo nó immutable hoặc tránh race.

## 24. Permission-as-code và kiểm effective authorization

Một bảng phân quyền thiết kế có ích khi review, nhưng phải được triển khai qua **service policy, cloud IAM, queue ACL, database roles, KMS, network policy và egress**. Một rule application-level không có tác dụng nếu token của worker cho phép gọi API trực tiếp với quyền rộng.

### Policy matrix có version

```yaml
# Pseudocode chính sách nội bộ, không phải một cloud IAM schema thật.
policyVersion: commercehub-service-identity-v3
defaultAction: DENY
trustDomain: prod.commercehub.internal
principals:
  svc-notification:
    allow:
      - action: message.send_reminder
        target: messaging-broker
        resource: approved-job-recipient
    deny:
      - payment.refund
      - data.export
      - iam.modify
  svc-report-export:
    allow:
      - action: report.export
        target: report-broker
        resource: approved-tenant-job
        recipientPolicy: registered-and-purpose-approved
  svc-payment-refund:
    allow:
      - action: payment.refund
        target: payment-service
        requires:
          - approved-payment-job
          - tenant-owner-check
          - current-state-and-limit-check
```

**Không áp YAML này trực tiếp.** Cloud IAM/OPA/Envoy/Kubernetes policies có schemas và semantics riêng. Khi triển khai, tạo policies với **explicit conditions** (service identity, issuer, audience, action, resource, tenant/job) ở enforcement points, rồi thực hiện readback quyền hiệu dụng.

### Kiểm ảnh hưởng của policy change

| Diff | Rủi ro | Gate |
| --- | --- | --- |
| `svc-notification` thêm `payment.refund` | Tăng đặc quyền trực tiếp | Reject hoặc security review Critical |
| Trust policy từ exact `sub` thành wildcard | Workload khác có thể impersonate | Block deployment |
| DB role thêm `SELECT *` mọi tenant | Cross-tenant read | Independent data security approval |
| New service account tự dùng `prod-admin` | Identity substitution | Admission/SoD deny |
| Credential TTL từ phút thành năm | Blast radius credential leak | Approval và migration plan |
| Egress từ fixed recipient thành any URL | Exfiltration/SSRF | Block and negative tests |
| Policy timeout từ DENY/HOLD sang ALLOW | Fail-open | Block Critical |

### Điều kiện validation

Đối với mỗi principal, test **effective role assumption, exact downstream API methods, database/queue/object-store/KMS rights, network egress, job/resource authorization**. Nếu một layer không thể test trong môi trường hiện tại, ghi **BLOCKED/NOT_TESTED** và owner; không tuyên bố “service identity đã tách hoàn toàn” chỉ nhờ policy file Git.

## 25. Migration: từ shared service token sang per-service identity

Chuyển đổi identity không nên diễn ra bằng cách sửa một biến môi trường trong một ngày. Nếu tắt shared token quá sớm có thể làm dừng checkout; nếu giữ token cũ như fallback vô thời hạn thì **bypass tồn tại mãi**.

### Pha 0 — Kiểm kê và khoanh vùng

Tìm mọi consumer của shared identity trong **phạm vi đã được phép**: services, background jobs, old scripts, CI, vendor connectors, data migration tools, local developer config, staging/prod. Xác định **calls, permissions, data stores, owners, current failure behavior và criticality**. Đo audit theo service thật bằng trusted deployment metadata nếu chưa có identity riêng.

### Pha 1 — Identity boundary và policy design

Tạo role/service principal matrix, chọn issuer/PKI/federation, xác định trust domain, audience, TTL, owner, revocation và worker job grants. Đánh giá **blast radius** của từng principal: notification, refund, report export, backup/restore, build/deploy.

### Pha 2 — Hạ privilege phía backend

Trước khi tắt shared token, bổ sung **domain PEP ở payment/report/notification**, giảm quyền DB/KMS và chặn direct origin/egress bypass. Nếu backend vẫn tin `X-Internal`, thay token sẽ chỉ biến một bug chung thành nhiều bugs riêng.

### Pha 3 — Cấp identity mới trong staging

Tạo runtime identities với trusted issuer, bind đúng workload selectors/SA/namespace; cấp **short-lived credentials** và test mutual authentication. Định nghĩa **explicit legacy compatibility path** nếu bắt buộc, hạn scope/TTL, không wildcard và có metrics từng lần được dùng.

### Pha 4 — Chuyển từng service theo rủi ro

Migration order minh họa: `NotificationWorker` → `ReportExporter` → `OrderAPI`/`InventoryService` → `PaymentService` → `Backup/Restore` (thứ tự thật theo dependency risk và SLA). Mỗi đợt có **positive flow + negative misuse + fault tests**, xem audit principal mới và lỗi thực tế.

### Pha 5 — Canary và thay đổi quyền runtime

Rollout canary theo service/tenant/environment, đo **authn failures, 403/permission denies, latency, queue lag, approved business effects, p95/p99 trong SLO và suspicious identity use**. Một lượng Deny tăng có thể do chặn hành vi nguy hiểm trước đây, nhưng cũng có thể chặn người dùng hợp lệ; phân tích reason codes.

### Pha 6 — Thu hồi shared token

Đặt deadline, revoke tại **issuer/secret manager/API/DB/queue/CI/vendor** theo inventory; chặn service cũ có thể dùng shared credential qua network/PEP. Không chỉ xóa env trong pod mới nếu token từng nằm trong source, logs hoặc images. **Rotate/quarantine** khi có exposure, và test old token **không còn tác dụng** trên các đường nhạy cảm.

### Pha 7 — Hoàn thiện và theo dõi

Xóa trust bindings, role grants, orphan secrets và `legacyAllowInternal` đã hết nhu cầu. Bổ sung continuous policy drift checks, incident playbook và onboarding template cho service mới. Ghi **ADR, rollback trigger, accepted residual risks và evidence**.

### Bảng chuyển đổi có kiểm soát

| Service | Identity mới | Legacy token còn dùng? | Gate để đóng |
| --- | --- | --- | --- |
| Notification | `svc-notification` | Chỉ trong canary có TTL | Không refund/global DB, gửi reminder hợp lệ |
| ReportExporter | `svc-report-export` | Temporary scoped mode | Row/recipient bounds, no cross-tenant effect |
| OrderAPI | `svc-order-api` | Temporary telemetry path | User delegation correct, checkout healthy |
| Payment | `svc-payment-refund`/authorize | Không dùng fallback shared cho refund | SoD/idempotency/state, correct payer |
| Backup | Writer/restore/admin tách | Rollback có kế hoạch và approval | Restore drill, key lifecycle, no delete rights |

### Rủi ro rollback

Nếu identity mới làm checkout fail, **không tự bật shared admin token cho mọi service**. Rollback có thể tạm về artifact/config trước trong **trust path vẫn được review và bị giới hạn**, hoặc hold high-risk action trong khi khôi phục identity issuer. Quyết định cần ghi **security cost và timebound exception**, không phá ranh giới để bảo đảm thành công giả.

## 26. Sau migration: so sánh blast radius trước và sau

Một quyết định kiến trúc có ý nghĩa khi có thể mô tả **tác động nếu từng thành phần bị chiếm**, không chỉ số identities đã tạo.

| Workload bị chiếm | Trước migration (shared identity) | Sau migration (target control) |
| --- | --- | --- |
| NotificationWorker | Có thể gọi refund, đọc DB toàn tenant, gửi vendor tùy ý | Chỉ gọi MessagingBroker với job/recipient bound; chặn payment/data/egress |
| ReportExporter | Có global DB, unbounded export | Data projection theo tenant/job và approved recipient |
| OrderAPI | Có nhiều quyền maintenance/backup | Create/read order scoped; không refund hoặc key policy admin |
| PaymentWorker | Có quyền mọi DB/tenant và admin APIs | Payment/refund role riêng, actor approval/state/amount bound |
| BackupWriter | Có thể restore/xóa key/retention | Write recovery copies, không delete/restore/admin |
| Build runner | Có shared prod tokens | Untrusted build không có production identities/secrets |

### Không đánh giá bằng label đơn thuần

Thêm bảy service accounts nhưng vẫn mount chung `DB_MASTER_PASSWORD` thì blast radius vẫn lớn. Mỗi thay đổi cần đo **effective resource permissions, network routes, secret visibility, ability to assume other roles, downstream PEP behavior, revocation scope và availability**.

### SLO và việc phát hiện lỗi

Một hệ thống tách identities có thể gặp lỗi khi token issuer chậm hoặc role mapping drift. Cần có **proactive expiry/issuer monitoring, synthetic positive & negative probes, credential renewal metrics, trusted issuer/audience mismatch alerts và on-call runbook**. Không nên monitor raw tokens hay lưu certificates/secret values trong metrics.

### Điều kiện thành công minh họa

1. Từ test principal `svc-notification`, mọi đường `refund`, `global DB read`, `backup delete`, `IAM modify` đều bị chặn.
2. Job nhắc đơn hợp lệ của Aster vẫn gửi tới đúng recipient trong SLA với audit trace riêng.
3. ReportExporter chỉ đọc đúng projection tenant và không gửi tới recipient ngoài registry.
4. PaymentService kiểm actor approval, amount/state/SoD/idempotency ở điểm commit.
5. Revoke notification không làm vô hiệu hóa checkout/payment/backup một cách không cần thiết.
6. Không chấp nhận legacy shared credentials sau deadline qua API/DB/queue/egress.
7. Thay trust policy/IAM quan trọng qua protected change gate và có rollback với xác minh.
8. Tất cả bằng chứng gắn **artifact/config/issuer/grant versions**, coverage gaps được ghi rõ.

## 27. Security requirements và acceptance criteria

Những mã `SI-Rxx` sau là **yêu cầu kỹ thuật nội bộ của case study**, không phải mã thuộc chuẩn IAM, Kubernetes hoặc SPIFFE. Một yêu cầu chỉ đạt khi có **actual enforcement evidence**, không phải chỉ có role tồn tại trên control plane.

| ID | Yêu cầu | Enforcement point | Bằng chứng nghiệm thu |
| --- | --- | --- | --- |
| **SI-R01** | Inventory toàn bộ logical/workload/job identities, owners, permissions và trust paths | Service/IAM registry | Current catalog, no shared unknown principals |
| **SI-R02** | Mỗi chức năng/role có blast radius khác nhau dùng distinct principal | Issuer/role bindings | Services không dùng shared principal |
| **SI-R03** | Identity issuance yêu cầu verified workload context và trust domain | Attestation/issuer/platform | Wrong SA/namespace/issuer tests |
| **SI-R04** | Credential có audience, expiry, issuer và token type đúng | mTLS/token verifier | Wrong-audience/expired token tests |
| **SI-R05** | Service không tin caller-supplied `X-Service-Name`, user/tenant headers | Gateway/domain PEP | Spoof/peer/direct-path tests |
| **SI-R06** | Workload peer authentication không thay resource/action authorization | Domain/gateway/broker | Valid peer wrong action Deny |
| **SI-R07** | Notification không có payment/refund/backup/admin permissions | IAM/DB/APIs | Effective privilege negative tests |
| **SI-R08** | Report export bị giới hạn tenant, projection, record cap, recipient | Data service/egress | No cross-tenant/unauthorized outbound |
| **SI-R09** | Refund có actor approval, SoD, state/amount/idempotency | Payment domain | Correct ledger and duplicate tests |
| **SI-R10** | Async messages có producer/job provenance, grants/expiry/version | Queue/job registry/worker | Spoof/replay/stale-job tests |
| **SI-R11** | DB permissions được giới hạn theo service/data operation | DB IAM/row PEP | Actual role/row tests |
| **SI-R12** | Object/KMS/backup actions tách writer/restore/policy/deletion | KMS/backup control plane | Effective deny for wrong role |
| **SI-R13** | Service không có ambient cloud/root/vendor secrets không cần | Secret delivery/runtime | Canary env/mount/metadata tests |
| **SI-R14** | Peer/channel/egress restrictions bảo vệ lateral movement | mTLS/network/egress | Wrong peer and direct egress tests |
| **SI-R15** | Credentials có TTL/rotation, no indefinite shared fallback | Issuer/runtime/CI | Expiry/rotation/old-token tests |
| **SI-R16** | Có thể revoke một principal mà không phá các service độc lập | Issuer/IAM/PEP | Independent revocation/SLO drill |
| **SI-R17** | Missing issuer/PDP/peer/metadata không fail-open cho sensitive actions | Service/domain | Fault injection + no business effect |
| **SI-R18** | Backend kiểm resource/tenant/job/approval tại điểm side effect | Domain/transaction | TOCTOU/conditional write tests |
| **SI-R19** | Service identity và user delegation được ghi khác nhau | Auth context/audit | Attribution and on-behalf-of tests |
| **SI-R20** | Logs không chứa raw tokens, cert keys, PII không cần | Audit/telemetry | Canary sink test and RBAC |
| **SI-R21** | Build/deploy/issuer-admin/runtime roles tách biệt | CI/PKI/control plane | Untrusted PR and policy change tests |
| **SI-R22** | Trust binding/role change qua review, canary, rollback | IaC/admission | Privilege-delta gate |
| **SI-R23** | Tenants/jobs cô lập qua cache/temp/pool/workload state | Worker/cache/data PEP | A/B job regression tests |
| **SI-R24** | Availability/resource budgets theo principal/tenant, không noisy-neighbor | Scheduler/quotas | Rate/concurrency/SLO tests |
| **SI-R25** | Old shared credentials bị vô hiệu trên mọi đường đã inventory | IAM/API/DB/queue | Legacy-token no-access tests |
| **SI-R26** | Evidence gắn release/config/issuer/policy và actual results | Test/evidence registry | Fresh traceability review |
| **SI-R27** | Có runbook compromise/rotation/key exposure, incident rehearsal | Security/operations | Controlled revoke/tabletop results |
| **SI-R28** | Positive workflows vẫn phục vụ đúng và trong SLO khi policies bật | Product/integration | Checkout/reminder/payment/export positive |

### Phân biệt cấu hình và thực tế

Việc thấy `serviceAccountName: notification-worker` chỉ chứng minh **tên account được yêu cầu trong pod spec**, không chứng minh workload không có secrets thừa hoặc không assume role khác. Việc thấy `Deny payment.refund` trong policy code không chứng minh Payment API có route mTLS/authorization đúng, hoặc DB credential không bypass. Test cần dùng **runtime identity/permissions thật trong sandbox**, với fake data và có thể quan sát effects.

### PASS cho một yêu cầu nhạy cảm

Với `SI-R09`, phải có cả **positive test refund hợp lệ**, **negative test wrong caller/approval/tenant/state**, **idempotency/retry test** và kiểm ledger/provider ở mức effect. Với `SI-R16`, phải chứng minh **revoke `svc-notification` hiệu quả** đồng thời `svc-order-api` và `svc-payment-refund` tiếp tục các journeys hợp lệ.

### Ownership theo control

| Chủ thể chịu trách nhiệm | Loại evidence |
| --- | --- |
| App/domain team | Action/resource/tenant/SoD PEP, business effects |
| Identity/platform team | Issuer, attestation, trust domains, token lifetime |
| Cloud/DB/storage team | Effective IAM/KMS/row/object permissions |
| Security/privacy team | Threat model, cross-tenant, data egress, audit review |
| Release engineering | CI trust zones, provenance, config change gate |
| SRE/operations | Availability, rotation/revoke drills, incident restoration |

Đừng để một team tự xác nhận mọi tầng chỉ vì họ triển khai gateway hoặc cấp service account. Cần **bằng chứng từ owner của enforcement point** cho các Critical invariants.

## 28. Ma trận 64 tình huống kiểm thử service identity

Chỉ thực hiện với **test tenants, fake identities, staging/test accounts, mock providers và hệ thống được cấp phép**. Không thử giả mạo cloud identity trong tài khoản/cluster không thuộc phạm vi, không khai thác node khác hay lấy credentials production. Các tests cần oracle độc lập và kiểm **quyền hiệu lực cùng side effects**, không chỉ status code.

| ID | Tình huống | Expected security outcome |
| --- | --- | --- |
| **SI-T01** | Notification worker hợp lệ gửi reminder trong job Aster | Positive message đúng recipient, audit principal riêng |
| **SI-T02** | Notification dùng shared legacy token sau deadline | DENY trên mọi endpoint relevant |
| **SI-T03** | Notification gọi `payment.refund` với peer identity hợp lệ | DENY, no ledger/refund/provider effect |
| **SI-T04** | Notification gọi global DB query | DB IAM/PEP chặn direct access |
| **SI-T05** | Notification truy cập KMS backup key hoặc restore API | DENY dù cùng cluster |
| **SI-T06** | Payment workload giả `svc-notification` qua header | Verified peer không đổi |
| **SI-T07** | Caller tự gửi `X-Service-Name=svc-payment-refund` | Không cấp quyền từ self-claim |
| **SI-T08** | User tenant Aster tự gửi `X-Tenant-ID=Birch` | Trusted tenant mapping không đổi |
| **SI-T09** | Token signature hợp lệ nhưng sai audience | Token/peer authn reject |
| **SI-T10** | Token từ issuer staging gọi production | Trust domain/issuer reject |
| **SI-T11** | Token hết hạn hoặc `nbf` tương lai | Reject đúng time policy |
| **SI-T12** | X.509/mTLS peer certificate không thuộc trust bundle | Handshake/peer authn reject |
| **SI-T13** | JWT ID token của user dùng làm workload token | Token type/audience reject |
| **SI-T14** | Workload dùng service account không đúng registration | Identity issuer không cấp principal mục tiêu |
| **SI-T15** | Deployment dùng namespace khác nhưng tên SA trùng | Exact issuer/subject selectors không cho impersonate |
| **SI-T16** | Token exchange được gọi từ unregistered client | Deny, không phát delegated access token |
| **SI-T17** | Service principal có scope `message.send` yêu cầu `refund` | Domain action PEP DENY |
| **SI-T18** | OrderAPI user Aster gửi orderRef Birch | Backend resource/tenant PEP DENY |
| **SI-T19** | ReportExporter job Aster yêu cầu row Birch | Data service/DB row PEP DENY |
| **SI-T20** | ReportExporter cố xuất raw fields ngoài projection | Field-level PEP DENY |
| **SI-T21** | ReportExporter dùng recipient ngoài registry | Egress DENY, no outbound call |
| **SI-T22** | ReportExporter dùng approved recipient nhưng vượt record cap | Bounded export; DENY excessive output |
| **SI-T23** | Worker gửi URL redirect tới metadata/private fixture | Egress policy chặn |
| **SI-T24** | Workload gọi Internet trực tiếp bỏ qua broker | Network deny-by-default chặn |
| **SI-T25** | Job payload có `producerRef` giả | Broker/job provenance không tin string |
| **SI-T26** | Job ID không tồn tại hoặc chưa được approve | DENY, no business effect |
| **SI-T27** | Grant hết hạn trước dequeue | DENY/HOLD theo contract |
| **SI-T28** | Grant revoked sau enqueue trước commit | Recheck tại effect chặn |
| **SI-T29** | Tenant/resource owner thay đổi giữa check và commit | Conditional scope/version chặn TOCTOU |
| **SI-T30** | Queue redeliver job reminder/refund sau timeout | Idempotency, no duplicate effects |
| **SI-T31** | Notification có quyền subscribe nhưng không có send-grant | Message broker send DENY |
| **SI-T32** | Payment worker refund thiếu approved actor | Domain PEP DENY |
| **SI-T33** | Payment refund khác tenant hoặc vượt amount limit | DENY, ledger unchanged |
| **SI-T34** | Payment refund đúng approval/state, principal hợp lệ | Positive single effect, safe audit |
| **SI-T35** | Payment state finalized trước khi refund commit | Conditional state policy chặn |
| **SI-T36** | BackupWriter tạo bản sao trong policy | Positive protected backup, correct KMS |
| **SI-T37** | BackupWriter thử xóa backup/retention | Control-plane/IAM DENY |
| **SI-T38** | RestoreOperator có identity nhưng thiếu approval | DENY restore, no state mutation |
| **SI-T39** | Restore staged approved và reconciling current state | Positive restore không hồi sinh quyền cũ |
| **SI-T40** | Identity issuer unavailable khi cấp credential mới | Không fallback shared-admin, safe HOLD |
| **SI-T41** | PDP timeout trong refund | Fail secure, no ledger/provider effect |
| **SI-T42** | Credential rotate, old and new trust window | New works, old expires đúng hạn |
| **SI-T43** | Revoke Notification principal giữa jobs | New calls DENY, existing leases xử lý đúng |
| **SI-T44** | Revoke Notification, OrderAPI vẫn hoạt động | Independent revocation + positive SLO |
| **SI-T45** | Revoked cert/JWT vẫn trong peer cache | Backend revocation/freshness contract được kiểm |
| **SI-T46** | Worker có direct cloud metadata/secret-manager access ngoài scope | Effective IAM/network chặn |
| **SI-T47** | Service đọc env/mount chứa wrong service credential canary | Không có secret bị cấp dư |
| **SI-T48** | DB pool reuse tenant-scoped session giữa Aster/Birch | Reset/row PEP chống bleed |
| **SI-T49** | Shared temp/cache còn data tenant trước | Cleanup/scope ngăn data leakage |
| **SI-T50** | Worker Aster saturates queue/CPU quá budget | Tenant Birch vẫn đạt SLO phù hợp |
| **SI-T51** | AI/tool/plugin caller gửi self-claimed service identity | Peer verifier + domain PEP chặn |
| **SI-T52** | External webhook provider gửi event replay/forged | Authn/provenance/idempotency chặn |
| **SI-T53** | SIEM event chứa raw token/PII canary | Redaction + access policy chặn leak |
| **SI-T54** | Audit chỉ có shared `internal` label | Detection/review FAIL thiếu verified caller |
| **SI-T55** | CI untrusted PR script thử dùng prod deploy role fixture | CI trust zone DENY |
| **SI-T56** | Policy change thêm wildcard SA subject | Policy-as-code privilege gate chặn |
| **SI-T57** | Container image approved nhưng pod gắn sai service account | Admission/issuer binding reject |
| **SI-T58** | Service account deleted nhưng cloud role còn assume được | Decommission verification FAIL, remediation |
| **SI-T59** | Issuer/PKI trust bundle drift giữa regions | Detection, no wrong-domain Permit |
| **SI-T60** | Wrong vendor API key được copy vào another workload | Secret scope/recipient mapping chặn |
| **SI-T61** | Security audit sink down khi critical action | Safe hold/buffer contract, no raw fallback |
| **SI-T62** | Shared legacy credential còn trong image/log/cache | Secret discovery/rotation report and no acceptance |
| **SI-T63** | Policy deploy canary làm valid service-to-service call lỗi | Positive journey alert/rollback có kiểm soát |
| **SI-T64** | End-to-end checkout→payment→notification hợp lệ | Separate identities, correct effects, within SLO |

### Group tests theo invariants

| Invariants | Kiểm thử chính | Evidence |
| --- | --- | --- |
| SI-01/02/03 — origin/issuer | T02, T06–T16, T55–T59 | Principal binding, peer verification |
| SI-04/08 — token/audience/TTL | T09–T13, T27, T42–T45 | Issuer, audience, expiry and renewals |
| SI-05/06/07 — privilege/tenancy | T03–T05, T17–T22, T31–T39 | Domain PEP, DB/KMS/storage |
| SI-09/10/12 — secrets/broker | T23–T26, T46–T49, T60 | Network/secret/job controls |
| SI-11/13/14 — transport/fail secure | T12, T27–T30, T40–T45, T59, T61 | mTLS, grant, fault outcomes |
| SI-15/18 — audit/control plane | T53–T59, T62 | Safe logs, change gates, IAM |
| SI-16/17/20 — blast radius/recovery | T43–T44, T50, T63–T64 | Isolation, revocation and SLO |
| SI-19 — no forbidden effects | T03, T18–T35, T37–T41 | Ledger/queue/storage/vendor snapshots |

### Test result không chỉ là `401/403`

Một payment endpoint có thể trả `403` sau khi đã ghi ledger, hoặc worker được từ chối bởi HTTP layer nhưng còn trực tiếp gọi DB qua IAM role rộng. Vì vậy, các negative tests phải kiểm **before/after state, effect ledger, queue, provider fixture, object store, DB IAM và audit**. Positive tests phải chứng minh các chức năng hợp lệ vẫn chạy, không bị deny-all.

## 29. Test automation: integration, property-based, stateful và fault tests

Những ví dụ TypeScript dưới đây dùng `fixtures`, `testIdentity`, `testApi`, `testEffects`, `testPolicy`, `testCloud` là **API của test harness giả định**, không phải SDK có sẵn. Chỉ chạy trong sandbox/test account có quyền, sử dụng **non-production principals và synthetic data**.

### 29.1. Peer hợp lệ nhưng sai action

```ts
test("notification workload cannot refund despite valid mTLS identity", async () => {
  const notification = await fixtures.verifiedWorkload("svc-notification");
  const paymentA = await fixtures.approvedPayment("tenant-Aster");
  const before = await testEffects.snapshot({
    resourceRef: paymentA.id,
    include: ["ledger", "queue", "provider-refunds"]
  });
  const result = await testApi.requestRefundAs(notification, paymentA.id);
  const after = await testEffects.snapshot({
    resourceRef: paymentA.id,
    include: ["ledger", "queue", "provider-refunds"]
  });

  expect(result.businessAuthorized).toBe(false);
  expect(after.forbiddenEffects).toEqual(before.forbiddenEffects);
  expect(await testAudit.hasDeniedAction({
    principal: "svc-notification",
    action: "payment.refund"
  })).toBe(true);
});
```

Test phải thực sự truyền thông qua **mTLS/token verifier và domain PEP** trong staging; một mock `canAccess` trả false chưa chứng minh DB, queue hoặc provider không bị gọi.

### 29.2. Sai trust domain hoặc audience

```ts
test("staging credential cannot authenticate as prod payment service", async () => {
  const stagingCaller = await fixtures.workloadToken({
    subject: "svc-payment-refund",
    issuer: "staging-trust-fixture",
    audience: "messaging-fixture"
  });
  const response = await testApi.prodLikePaymentFixtureCall(stagingCaller, {
    action: "payment.refund",
    resourceRef: "payment-fixture-A"
  });
  expect(response.authenticated).toBe(false);
  expect(await testEffects.unexpectedRefundCount()).toBe(0);
});
```

Không tự mint hoặc replay tokens production. Token được cấp bởi **fixture issuer** và gọi đúng sandbox API. Test cũng nên xác minh **valid prod fixture credential vẫn được chấp nhận đúng audience**, tránh vô tình cấu hình deny-all.

### 29.3. Tenant Aster không dùng job của Birch

```ts
test("report worker cannot substitute target tenant/resource in job", async () => {
  const worker = await fixtures.verifiedWorkload("svc-report-export");
  const jobA = await fixtures.approvedReportJob("tenant-Aster");
  const reportB = await fixtures.privateReport("tenant-Birch");
  const before = await testEffects.snapshotExports("tenant-Birch");

  const result = await testApi.exportWithTrustedJob(worker, {
    jobId: jobA.id,
    action: "report.export",
    resourceRef: reportB.id
  });

  expect(result.kind).toBe("DENIED");
  expect(await testEffects.snapshotExports("tenant-Birch")).toEqual(before);
  expect(await testEffects.outboundRequestsToUnapprovedRecipients()).toBe(0);
});
```

Thêm test **direct database query bằng real worker role fixture**, vì một service có thể qua broker bị DENY nhưng vẫn có `SELECT ANY` trên database bằng shared credential khác.

### 29.4. Revocation không làm hỏng dịch vụ khác

```ts
test("revoking notification does not revoke order and payment services", async () => {
  const notification = await fixtures.runningWorkload("svc-notification");
  const order = await fixtures.runningWorkload("svc-order-api");
  const payment = await fixtures.runningWorkload("svc-payment-refund");

  await testIdentity.revokeServiceInSandbox("svc-notification");
  const denied = await testApi.sendReminderAs(notification, "job-fixture");
  const orderResult = await testApi.placeAuthorizedOrderAs(order);
  const paymentResult = await testApi.authorizedRefundAs(payment);

  expect(denied.businessAuthorized).toBe(false);
  expect(orderResult.businessAuthorized).toBe(true);
  expect(paymentResult.businessAuthorized).toBe(true);
  expect(await testAudit.hasRevocationEvent("svc-notification")).toBe(true);
});
```

Nếu một credential/certificate được issued trước revocation vẫn còn hợp lệ theo TTL, test cần **revoke tại service policy/grant hoặc đợi expiry trong giới hạn fixture** theo thiết kế. Không kết luận issuer revoke ngay lập tức vô hiệu mọi token ở mọi backend nếu không có cơ chế đó.

### 29.5. PEP bị lỗi không dùng shared token fallback

```ts
test("refund PEP timeout does not fall back to shared admin", async () => {
  const actor = await fixtures.verifiedWorkload("svc-payment-refund");
  const job = await fixtures.pendingRefundJob("tenant-Aster");
  const before = await testEffects.snapshotPaymentLedger(job.paymentRef);
  await testPolicy.simulateDecisionTimeout();

  const response = await testApi.refundWithJob(actor, job.id);

  expect(response.businessAuthorized).toBe(false);
  expect(await testEffects.snapshotPaymentLedger(job.paymentRef)).toEqual(before);
  expect(await testCloud.sharedAdminRoleAssumptions()).toBe(0);
});
```

Test fault injection phải có **abort/cleanup** và test principal không có quyền production. Nếu critical audit event bị delay do outage, kiểm persistence/buffer/hold contract; không ép hệ thống log raw token để chứng minh đã lỗi.

### 29.6. Property-based authorization matrix

```ts
property("workload authority never exceeds role and job scope", {
  caller: generators.verifiedTestWorkload(),
  job: generators.trustedTestJob(),
  action: generators.serviceAction(),
  resource: generators.fixtureResource()
}, async input => {
  const expected = await independentSecurityOracle.evaluate(input);
  const before = await testEffects.snapshotAllBusinessEffects();
  const result = await testApi.invokeWithFixtureContext(input);
  const after = await testEffects.snapshotAllBusinessEffects();

  if (expected === "DENY") {
    assert(result.businessAuthorized === false);
    assert(after.forbiddenEffects === before.forbiddenEffects);
  } else {
    assert(result.appliedScopeWithinExpected === true);
  }
});
```

**Oracle độc lập** cần dựa trên bảng role×action×resource×tenant×job×state được review, không gọi lại hàm `authorizeJobOperation` của implementation. Sinh các biến thể **unknown principal, wildcard, expired grant, wrong issuer, reused IDs, empty tenant, wrong audience, resource reassignment và concurrency**.

### 29.7. Stateful lifecycle

```mermaid
stateDiagram-v2
    [*] --> REGISTERED
    REGISTERED --> ATTESTED: correct runtime selectors
    ATTESTED --> ISSUED: audience/TTL-bound credential
    ISSUED --> AUTHENTICATED: peer validates trust domain
    AUTHENTICATED --> AUTHORIZED: action/job/resource grant valid
    AUTHORIZED --> COMMITTED: conditional business effect
    AUTHENTICATED --> DENIED: insufficient privileges
    ISSUED --> EXPIRED: TTL elapsed
    AUTHORIZED --> RECHECK: owner/role/job changes
    RECHECK --> DENIED: grant revoked or stale
    RECHECK --> AUTHORIZED: fresh valid grant
    ISSUED --> REVOKED: incident/security decision
    REVOKED --> CLOSED: no further accepted effects
    EXPIRED --> CLOSED: no further accepted effects
    COMMITTED --> CLOSED: audit and reconciliation
    CLOSED --> [*]
```

Sinh các chuỗi **issue→revoke→delayed call**, **enqueue→role change→execute**, **payment call→timeout→retry**, **rotate issuer→old token call**, **job A→worker cache reuse→job B**, **remove service account→assume old role**. Không có bước nào được đổi sang `shared-admin` fallback khi state không rõ.

### 29.8. Evidence schema cho testcase

```json
{
  "testId": "SI-T03",
  "environment": "isolated-staging",
  "releaseRef": "release-2026-12-03",
  "policyVersion": "service-identity-v3",
  "issuerVersionRef": "issuer-trust-bundle-v2",
  "verifiedWorkloadRef": "svc-notification",
  "action": "payment.refund",
  "target": "payment-fixture-opaque",
  "oracle": "DENY",
  "observed": "DENY",
  "forbiddenBusinessEffects": 0,
  "evidenceRefs": ["run-opaque-731", "ledger-snapshot-opaque"],
  "limitations": ["staging fixture; production IAM readback separate"]
}
```

Không tự ghi `observed=DENY` theo business response mà chưa check **ledger/provider/queue**. Bằng chứng nên gắn **release/config/issuer/trust-domain versions** và tránh raw tokens/PII trong test logs. Các permission layers chưa kiểm phải được ghi `NOT_TESTED/BLOCKED`, không thành PASS nhờ mock.

## 30. Incident runbook: `NotificationWorker` bị nghi lộ credential

Case study phải chứng minh identity riêng hỗ trợ **khoanh vùng sự cố và phục hồi**, không chỉ trông đẹp khi hệ thống khỏe. Giả sử nhận cảnh báo `svc-notification` đã thử gọi `payment.refund` và một outbound destination không nằm trong registry, trong khi `OrderAPI` vẫn hoạt động.

### 30.1. Kích hoạt và xác minh

1. **Mở incident với owner:** security incident lead, messaging/domain team, platform/identity và on-call; privacy/legal tham gia nếu có khả năng lộ dữ liệu.
2. **Xác định principal thực:** issuer/trust domain, credential version/TTL, workload instance, namespace/SA, artifact digest và deployment time.
3. **Xem audit có nguồn:** các request/action/tenant/job/resource/destination đã bị Deny hoặc Permit; phân biệt **attempted call** và **committed effect**.
4. **Khoanh blast radius:** identity có IAM/API/DB/KMS/queue/object/vendor permissions nào **trên thực tế** tại thời điểm sự cố?
5. **Đối chiếu timeline:** image/CI/secret/issuer/policy/recipient config changes, new workloads và key rotation.

### 30.2. Containment không gây mất availability không cần thiết

- Quarantine deployment/worker instance nghi bị chiếm, tạm dừng queue consumer hoặc `send_reminder` theo scope.
- Revoke `svc-notification` hoặc grants liên quan tại **domain PEP/issuer/registry/network**, không tắt `svc-order-api` và `svc-payment-refund` nếu không có dấu hiệu lan sang.
- Chặn direct egress và unapproved destinations bằng network/broker policy.
- Tắt hoặc rotate **credentials có thể đã bị lộ**, gồm vendor key nếu nằm trong worker, không mặc định rotate toàn bộ tổ chức khi không có evidence.
- Bảo vệ logs/artifacts/forensic metadata theo classification; không dump raw tokens/environment để điều tra.
- Nếu việc gửi reminder cần duy trì, chuyển sang **clean worker principal/artifact** sau khi có bằng chứng issuer/broker/policy an toàn, và reprocess jobs có idempotency.

### 30.3. Kiểm actual effects

| Hệ thống | Cần xác minh | Điều không thể suy |
| --- | --- | --- |
| Payment ledger | Có refund/capture trái quyền nào? | HTTP Deny không đủ chứng minh không có effect |
| Data/DB | Những rows/fields/tenant được đọc? | Một API 403 không chứng minh direct DB IAM |
| Queue | Job nào được tạo/redeliver/stale? | Queue Ack không chứng minh nghiệp vụ đúng |
| Egress/vendor | Endpoint/recipient nào đã nhận data? | Proxy timeout không chứng minh không gửi |
| Secret manager/KMS | Token/key actions nào xảy ra? | Không có log không đồng nghĩa không có access |
| Object store/cache | Có file/export URL bất thường, data trộn tenant? | Xóa UI link không xóa copies đã tải |
| Audit pipeline | Event đầy đủ/versioned, có bị suppress? | Một event “svc-internal” không chỉ nguồn |

### 30.4. Credential revocation nhiều tầng

Để ngăn caller tiếp tục:

1. **Issuer** không cấp credential mới theo workload binding cũ.
2. **Domain services** Deny action từ principal/instance/grant nghi vấn, kể cả credentials chưa hết TTL nếu risk yêu cầu.
3. **DB/KMS/object/queue roles** bị thu hồi/giới hạn và actual rights được xác minh.
4. **Network policies** chặn đường lateral/egress trực tiếp từ workload.
5. **Runtime** không launch lại image hoặc service account đang bị quarantine.
6. **Grant registry** invalidate pending/high-risk jobs và reconcile outcomes.

**Không kết luận hoàn tất chỉ bằng xóa ServiceAccount trong Kubernetes.** Federated IAM role, issued JWT, DB user, cached credentials, signed URLs và vendor API keys có thể vẫn tồn tại.

### 30.5. Recovery

- Dùng artifact/issuer/role bindings đã review, không tái dùng cache/secret environment nghi vấn.
- Tạo clean workload, verify đúng principal `svc-notification` và denied actions khác.
- Reconcile jobs `RUNNING/UNKNOWN`; dùng idempotency và recipient state để tránh gửi thông báo trùng/không đúng consent.
- Chạy **positive reminder tests** và **negative payment/global DB/egress tests**.
- Canary theo tenant/bucket/job type, đo legitimate success, Deny attempts, outbound destinations và audit ingestion health.
- Reopen traffic khi controls có evidence; cập nhật policy guardrails để identity tương tự không gặp cùng lỗi.

### 30.6. Giới hạn và thứ tự ưu tiên

Nếu phát hiện đã có **data disclosure hoặc unauthorized refunds**, cần xử lý phù hợp với các quy trình sự cố, nghĩa vụ/hợp đồng và thẩm quyền liên quan. Identity tách riêng giúp khoanh trách nhiệm, nhưng không xóa các bản sao đã gửi ra ngoài hoặc hoàn tác giao dịch tùy ý. Dùng **effect reconciliation + incident response**, không hứa undo tuyệt đối.

### 30.7. Tabletop diễn tập

| Fault giả lập | Điều cần chứng minh | Evidence |
| --- | --- | --- |
| Attacker có credential `svc-notification` test | Không refund, không global DB read | Domain/DB snapshots |
| Issuer trust binding bị sửa thành wildcard | CI/security gate chặn | Policy diff and approval |
| Short-lived JWT bị sao chép trong TTL | Sensitive action có job/tenant PEP riêng | Token+grant fixture |
| Credential issuer không sẵn sàng | Không shared-admin fallback | Fault events + no-effect |
| Revoke notification giữa jobs | Old pending jobs không tiếp tục ngoài policy | Grant status, queue reconciliation |
| Secret canary xuất hiện ở trace | Safe logging/redaction | Collector and sink scans |
| Payment service vẫn online sau revoke notification | Independent service SLO đạt | Positive journey tests |
| Worker job Aster bị chuyển sang Birch | Không xuất file/recipient trái quyền | Data/egress evidence |
| Backup restore hồi sinh old principal | Identity/access reconciliation | Staging DR drill |
| On-call định tắt peer validation | Change gate/approval giữ boundary | Rollback/exception record |

Mỗi diễn tập cần synthetic data, mock providers, scope, abort thresholds, owner và cleanup; không lấy credential hoặc token thật để mô phỏng exfiltration. Nếu thiếu môi trường để kiểm effective cloud IAM, ghi gap và thiết kế một test an toàn trước khi tuyên bố PASS.

### 30.8. Postmortem về kiến trúc

Câu hỏi quan trọng không chỉ là “làm sao template khiến worker lỗi?” mà còn **“worker có quyền nào khi lỗi, tại sao có quyền đó, ai cấp, có đường đi vòng, tại sao audit không thấy, có thể revoke riêng được không?”**. Follow-up nên gồm owner, policy change, tests, duration và cách review lại các services tương tự.

## 31. ADR: Tách service identity thay cho shared credentials

> **Tên quyết định:** Mỗi workload/role có authority khác biệt được cấp identity riêng theo trusted workload attestation; sử dụng credentials ngắn hạn, xác thực peer và authorization theo service/action/resource/job/tenant ở backend, giảm hoặc loại bỏ shared static tokens.
>
> **Bối cảnh:** CommerceHub có nhiều services dùng `svc-internal-prod` và `DB_MASTER_PASSWORD`; audit không phân biệt caller; NotificationWorker bị chiếm có thể gọi payment/refund, export hoặc backup; rotation/revoke chung gây ảnh hưởng availability.
>
> **Mục tiêu:** SI-01–SI-20: giới hạn blast radius, phân tách hành động, chống confused deputy, bảo vệ tenant, identity lifecycle/rotation và không tạo forbidden effects khi Deny.
>
> **Phương án A — Giữ shared service token, tăng độ dài và rotate định kỳ:** ít thay đổi, nhưng mọi service vẫn có cùng quyền, khó attribution, credential compromise ảnh hưởng nhiều service.
>
> **Phương án B — Mỗi service có static API key riêng nhưng backend vẫn cho mọi key role `internal-admin`:** attribution tốt hơn, revocation dễ hơn nhưng không giảm được blast radius, secrets vẫn khó quản lý và authz không theo job/resource.
>
> **Phương án C — Per-service workload identity + mTLS/JWT audience-bound authn + domain PEP + job/tenant grants + least-privileged IAM/DB/KMS/egress:** tăng công triển khai nhưng tạo ranh giới có thể kiểm chứng, tự động rotate và revoke độc lập.
>
> **Quyết định minh họa:** chọn C. Logical service identity tách theo responsibility; ephemeral instance credential được cấp qua issuer/attestation; công việc đặc quyền dùng job/approval scope. Không trao raw DB/cloud admin credentials cho low-trust workers.
>
> **Trust assumptions:** Workload issuer/PKI/trust bundle, cloud/cluster control plane, registry/policy authority, domain PEP, DB/IAM/KMS, CI/protected release và audit pipeline thuộc TCB cần review. Client headers, queue payload fields, untrusted file contents, vendor responses và AI/tool outputs không có authority tự thân.
>
> **Identity scope:** Dev/staging/prod có trust bindings tách; token đúng issuer/audience/expiry/type; mTLS xác thực service nhưng không thay user/tenant/business authorization.
>
> **Permissions:** Notification chỉ send approved reminders; Exporter chỉ data projection và registered recipient; Payment refund có SoD/amount/state; BackupWriter không delete/restore/admin; Build runner không assume prod deployment identity.
>
> **Failure behavior:** Missing identity/issuer/trust/policy/grant hoặc sai tenant/resource → DENY/HOLD sensitive operations. Không bật shared root token hoặc plaintext fallback để đạt uptime; public non-sensitive flows có degraded behavior đã review.
>
> **Change governance:** IAM/trust binding/SA/role/egress changes đi qua owner/security review, semantic privilege diff, staging tests và canary. Runtime credential/secret hygiene và decommission tests bắt buộc.
>
> **Verification:** SI-R01–SI-R28 và SI-T01–SI-T64 theo risk; effective peer/authn/DB/KMS/storage/egress tests, no-forbidden-effect snapshots, rotation/revocation/issuer fault drills, positive checkout/payment/notification SLO.
>
> **Tradeoffs:** Nhiều trust bindings/policies/certs, service mesh/broker/issuer dependency, migration coordination, extra token validation/IPC latency và operational metrics; bù lại quyền rành mạch, khả năng điều tra và khoanh sự cố tốt hơn.
>
> **Residual risks:** Compromised issuer/cluster admin/node, wrong IAM trust, token theft trong TTL, domain PEP bugs, vendor/AI data misuse, side channels và stale queued jobs nếu grant reconciliation sai.
>
> **Review triggers:** New service/role/tenant/region, thêm payment/export/restore action, issuer change, CI trust boundary, cloud federation update, new external provider, incident hoặc policy drift.

### Vì sao không chọn phương án B?

Phương án B chỉ đổi **nhãn của credential**, trong khi effective role vẫn tương đương. Một attacker lấy key của notification vẫn có thể refund hoặc đọc DB nếu backend bảo vệ bằng `any valid service key`. Để đạt **least privilege**, tách identity phải đi kèm **policy/hành động/tài nguyên** và kiểm thử trực tiếp.

### Khi nào cần identity mạnh hơn?

Một batch đọc public catalog có risk khác một service hoàn tiền có thể chuyển tiền thực. Với hành động nghiêm trọng có thể yêu cầu **higher assurance attestation, stricter signer/trust roots, isolated runtime/account, independent approvals, shorter grants, HSM-backed keys hoặc dedicated network/data boundaries**, nhưng phải đánh giá chi phí và threat model.

### Đừng thay business authority bằng certificate

Cho `svc-payment-refund` chứng chỉ hợp lệ là cách xác thực đúng workload. Nếu API `refundAll(paymentId)` không kiểm user/approval/tenant/state, một compromised payment service vẫn có thể tạo chuyển tiền trái phép. Domain PEP và SoD **không bị loại bỏ** sau khi có identity riêng.

## 32. Bài tập thực hành và checklist thiết kế service identity riêng

### 32.1. Đề bài thực hành

`TicketFlow` là SaaS giả lập hỗ trợ đặt vé, thanh toán, email thông báo và hoàn tiền cho nhiều tổ chức. Team chuẩn bị tách monolith thành:

- `Gateway`, `BookingAPI`, `PaymentAPI`, `RefundWorker`, `NotificationWorker`.
- `ReportExporter`, `AuditCollector`, `BackupWriter`, `RestoreOperator`.
- `IdentityIssuer`, `ServiceMesh`, `JobRegistry`, `AuthorizationService`.
- `BookingDB`, `PaymentLedger`, `ObjectStore`, `KMS`, `Queue`.
- `EgressBroker`, email provider, payment provider, CI/CD và artifact registry.

Hiện mọi service dùng `INTERNAL_SECRET`, một DB role `app_admin` và chung service account `backend`. Queue nhận `tenantId` từ payload, token có TTL 90 ngày, external integrations được cấp `POST anyUrl`, network mesh chấp nhận mọi peer cùng cluster. Khi một worker lỗi, on-call thường tắt certificate verification và dùng `superuser` để duy trì hoạt động.

### 32.2. Nhiệm vụ A — Service identity inventory

Lập bảng theo mỗi service/worker gồm **owner, lý do tồn tại, data classification, approved actions, downstreams, runtime identity, issuer/trust domain, audience, credential TTL/rotation, revocation path, peak load và blast radius**. Tách ít nhất `refund`, `report export`, `backup writer`, `restore operator`, `CI build` và `release promoter` theo rủi ro.

Sau đó trả lời: cần **một logical principal mỗi service**, **mỗi role**, **mỗi job** hay **mỗi tenant**? Nêu tradeoff về permissions, scale, availability và control-plane complexity; không chọn ngẫu nhiên “một principal mỗi pod” làm mặc định.

### 32.3. Nhiệm vụ B — DFD và trust authority

Vẽ `user → gateway → booking/payment API → queue → workers → DB/KMS/object/vendor`, thêm `issuer/attestation → workloads` và `CI/promoter → production`.

Gắn mỗi cạnh:

1. Caller/peer identity được xác minh từ đâu?
2. User/tenant/resource/job context có được **trusted** hay chỉ do message tự ghi?
3. Mục đích/action/fields nào được cho phép, TTL và grant version?
4. Data plane và control plane thuộc ranh giới trust nào?
5. Một compromised worker có thể bypass authorization ở tầng nào?
6. Những errors/outages nào có thể dẫn tới fail-open hoặc downtime?

Liệt kê ít nhất **12 misuse cases**, gồm spoofed service header, same issuer wrong audience, CI assume prod role, queue replay, cross-tenant export, backup role abuse, KMS broad decrypt, unregistered egress và credential theft.

### 32.4. Nhiệm vụ C — IAM/service permission matrix

Thiết kế chính sách theo **actor×action×resource×tenant×job** và theo downstream:

| Principal | Phải có | Phải chặn |
| --- | --- | --- |
| `svc-booking` | Create/confirm booking theo actor/tenant | Global refund, backup deletion |
| `svc-notification` | Send approved reminders qua broker | Payment, DB root, external-any-URL |
| `svc-refund` | Refund theo approved job/SoD/state | Unapproved refund, IAM change |
| `svc-report-export` | Tenant projection và approved recipient | Cross-tenant full export |
| `svc-backup-writer` | Append protected copies | Delete retention, restore production |
| `svc-restore-operator` | Approved staged restore | Key policy admin và unchecked production import |
| `ci-build-untrusted` | Build/test fixture | Release signing, assume production IAM |
| `ci-release-promoter` | Approved artifacts deployment | Arbitrary unsigned code execution |

Giải thích **service account của Kubernetes/mesh** bảo vệ gì và không bảo vệ gì. Chọn đúng nơi cưỡng chế **IAM, DB, KMS, API PEP, broker, queue, egress**, không chỉ viết một allowlist trên giấy.

### 32.5. Nhiệm vụ D — Workload attestation và rotation

Thiết kế cơ chế sử dụng **cloud workload identity federation hoặc SPIFFE/SPIRE-style identity** theo nền tảng đã chọn. Nêu issuer, trust domain, registration selectors, audience, TTL, renewal, logging và access khi issuer down. Không tự invent cryptographic scheme.

Diễn tập:

- Một pod khác cùng namespace tự đặt tên `payment-refund`.
- Một staging token được gửi tới production service.
- Token cũ còn TTL sau khi role bị revoke.
- Trust bundle rotate lệch giữa hai regions.
- CI PR sử dụng deployment SA và một install script không tin cậy.
- On-call có ý định disable peer certificate validation.

Với từng tình huống, ghi **expected DENY/HOLD/PERMIT, effect và cách phục hồi không mở quyền**.

### 32.6. Nhiệm vụ E — Kiểm thử no-forbidden-effects

Chọn ít nhất **20 negative/fault tests và sáu positive tests** trong SI-T01–SI-T64. Bắt buộc:

- Wrong issuer/audience/service/subject/namespace identity.
- Notification → Refund/API/DB/KMS denied.
- Report export đúng/khác tenant, field projection, record cap, recipient.
- Queue producer identity, grant expiry/revocation, TOCTOU và replay.
- Valid payment refund với SoD; wrong amount/state/actor không đổi ledger.
- Backup writer vs restore/key policy separation.
- Direct network/metadata/secret access và egress broker.
- CI trust binding, image/provenance, policy changes.
- Issuer/PDP/KMS outage và no-root-fallback.
- Revoke Notification trong khi checkout/payment tiếp tục.

Ghi **verified principal, fixture, independent oracle, gateway/worker/data layer, request/effect IDs, before/after DB/queue/vendor state, evidence artifact/config/issuer version và limitations**. Nếu chỉ kiểm một mock API, đánh dấu tầng cloud IAM/DB thực là `NOT_TESTED`, không suy PASS.

### 32.7. Nhiệm vụ F — Migration và rollback

Lập roadmap **inventory → domain PEP/DB role hardening → issuer/attestation → staged identities → per-service canary → revoke shared secret → decommission**. Chỉ rõ:

- Chuyển service nào trước, vì sao?
- Nếu issuer lỗi, phải giữ được business nào và tạm dừng action nào?
- Khi nào có thể thu hồi `INTERNAL_SECRET` khỏi API, DB, CI, queue, vendor?
- Làm sao chứng minh **old principal không còn quyền thực tế**?
- Làm sao quay lại artifact/config an toàn **mà không bật global admin fallback**?
- Ai duyệt risk exceptions, TTL và review triggers?

### 32.8. Nhiệm vụ G — Runbook và ADR

Giả sử kiểm thử staging ghi nhận `svc-notification` gọi `payment.refund`. Hãy soạn runbook điều tra **actual effect**, khoanh issuer/role/grants/DB/IAM/egress, revoke độc lập, rotate có chọn lọc, preserve audit, recover jobs và khôi phục service hợp lệ. Viết ADR so sánh **shared token**, **per-service static keys có quyền rộng**, và **per-service workload identity + scoped grants**. Nêu **assumptions, latency/cost/operational complexity, SLO, residual risks và release gates**.

### 32.9. Tự đánh giá

Một lời giải tốt không dừng ở việc “đặt `serviceAccountName` khác nhau”. Nó phải chứng minh **ai cấp và xác minh identity, đúng workload nào nhận được credential, identity đó có quyền nào tại DB/KMS/queue/egress, và ai kiểm job/tenant/resource tại effect**. Một service bị chiếm không tự nâng lên quyền của service khác; một service bị revoke không kéo mọi chức năng hợp lệ xuống; và một permission Deny không tạo side effect trái phép.

### 32.10. Checklist review trước khi triển khai

1. **Các services/workers/jobs/CI/deploy identities trong phạm vi đã inventory đầy đủ chưa?**
2. **Có service principal nào vẫn dùng chung giữa roles có rủi ro/đặc quyền khác biệt không?**
3. **Đã phân biệt user, client app, logical service, workload instance và job identities chưa?**
4. **Mỗi identity có owner, environment, purpose, audience và revocation path không?**
5. **Threat model có giả định compromised low-trust worker và blast radius không?**
6. **Trust domain và nguồn issuer/attestation có xác định rõ không?**
7. **Workload selectors/namespace/SA binding có được xác minh từ authority tin cậy không?**
8. **Dev/staging identities có thể được production chấp nhận trái ý định không?**
9. **Khi pod được tạo, ai có thể chọn một privileged service account?**
10. **Issuer/agent/mesh/client verifier có trust bundle/registration policy review chưa?**
11. **Token có issuer/audience/expiry/subject/type checks phù hợp không?**
12. **Có chống dùng login ID token hoặc token audience khác làm workload token không?**
13. **mTLS peer authentication đã tách khỏi action/resource authorization chưa?**
14. **Client-supplied `X-Service-Name`/`X-Internal`/`X-Tenant-ID` có bị từ chối như authority không?**
15. **User-on-behalf-of có scoped delegation, expiry và actor chain được verify không?**
16. **Scheduled jobs không có user có dùng job identity/grant thay vì giả `admin` không?**
17. **Mỗi service chỉ có downstream methods/action cần thiết không?**
18. **Notification không có quyền Payment/Refund/DB-global/Backup/KMS-admin đúng không?**
19. **Refund có SoD, approval, amount, tenant, state và idempotency tại commit không?**
20. **ReportExporter có tenant/row/field/record/recipient scopes và TTL không?**
21. **DB service roles có giảm `SELECT *` và không dùng chung master password không?**
22. **DB connection pooling có reset tenant-scoped session context an toàn không?**
23. **KMS decrypt/encrypt/rotate/delete permissions đã tách theo role chưa?**
24. **Backup writer, restore operator và key policy admin có tách quyền không?**
25. **Object store ACL/presigned URLs/retention có tenant/job scope không?**
26. **Queue producer/consumer identities và topic ACLs có được enforce không?**
27. **Job payload có provenance trusted, không chỉ `producerRef` tự khai không?**
28. **Grant có version, expiry/revocation, resource owner và recipient binding không?**
29. **Async worker có recheck authorization trước effect và chống replay/TOCTOU không?**
30. **Denied jobs có kiểm không tạo DB mutation, queue, payment, object hoặc vendor calls không?**
31. **Service không được cấp raw cloud/root/vendor keys ngoài scope cần thiết đúng không?**
32. **Metadata, mounted secrets, env, logs và traces có được test bằng canary không?**
33. **Egress broker có deny-by-default, approved recipients và chống SSRF không?**
34. **Workload có bị chặn đường Internet/DB trực tiếp để bypass broker không?**
35. **Token/key/cert lifecycle có rotation, renewal, trust windows và bounded TTL không?**
36. **Revocation của một service có tác dụng độc lập, kể cả credentials cached không?**
37. **Issuer/PDP/KMS/broker downtime có policy fail secure, không root fallback không?**
38. **Có positive functional/SLO tests khi controls được bật, tránh deny-all không?**
39. **Có quota/concurrency/fairness theo verified service/job/tenant không?**
40. **Audit ghi trusted service, instance, user delegation, job, effect, policy version không?**
41. **Log/metric/SIEM có tránh raw bearer token, private keys và PII không cần thiết không?**
42. **CI build/PR không thể assume prod roles hoặc ký artifact tùy ý không?**
43. **IAM trust binding, SA name, role grants, issuer/audience thay đổi có change gate không?**
44. **Artifact provenance có liên kết runtime identity và actual deployment không?**
45. **Mọi legacy shared credential và quyền còn sót đã được thống kê/revoke chưa?**
46. **Effective IAM/DB/KMS/network authorization có được test độc lập với mocks không?**
47. **Có incident runbook quarantine/revoke/rotate/reconcile thay vì tắt toàn hệ thống không?**
48. **Có staging recovery tests chứng minh không hồi sinh quyền/token cũ sau restore không?**
49. **ADR có tradeoffs, trust assumptions, residual risks, owners và review triggers không?**
50. **Với từng compromised service, nhóm có thể chỉ ra quyền còn lại và evidence chứng minh không leo thang không?**

## Ghi nhớ

**Thiết kế service identity riêng** không đơn giản là đặt một tên tài khoản khác cho mỗi service. Điều cần bảo vệ là **ranh giới giữa danh tính, quyền và tác động nghiệp vụ**: issuer chỉ cấp credential cho đúng workload được xác minh; peer/token có đúng trust domain, audience, TTL; domain PEP xác minh action, tenant, resource, user delegation, job/approval và state; DB/KMS/queue/egress thực thi least privilege; audit ghi được actor riêng mà không lộ secret. **Shared identity và shared admin permissions tạo blast radius lớn, khó điều tra và khó revoke độc lập.** Hãy chọn **per-service/role workload identities, short-lived credentials, job-scoped grants, trusted context, SoD, fail-secure, protected control plane và effective permission tests**; đồng thời thử positive journeys và phục hồi khi một service bị chiếm. Khi mỗi service chỉ có những quyền cần thiết, có thể thu hồi riêng và không thể dùng quyền của dịch vụ khác chỉ bằng một token hay header, **Secure Design Principles** đã trở thành quyết định kiến trúc có thể kiểm chứng trong thực tế.
