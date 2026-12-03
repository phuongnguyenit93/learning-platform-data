# Lập kế hoạch hardening từng bước

> **Chương:** Legacy refactoring  
> **Bài học:** Lập kế hoạch hardening từng bước  
> **Ngữ cảnh:** Security Design — Secure Design Principles. Áp dụng nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống; xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao hardening hệ thống legacy phải được tổ chức thành **lộ trình giảm rủi ro có kiểm chứng**, thay vì một lần viết lại toàn bộ.
2. Đánh giá hiện trạng bảo mật, tài sản, trust boundaries, phụ thuộc, dữ liệu, khả năng khôi phục và các điểm thiếu bằng chứng.
3. Chuyển phát hiện từ threat modeling, incident, audit và vulnerability management thành backlog theo rủi ro, mức giảm blast radius và khả năng triển khai.
4. Lập các giai đoạn hardening với **mục tiêu, thay đổi, điều kiện tiên quyết, kiểm thử, quan sát, rollout và rollback** rõ ràng.
5. Áp dụng secure defaults, least privilege, defense in depth, complete mediation và fail secure khi tách dần chức năng khỏi mã cũ.
6. Thiết kế migration tương thích ngược cho API, database, authentication, authorization, secrets, key rotation và message/event contracts.
7. Kiểm chứng không làm hỏng chức năng cốt lõi hoặc vô tình tạo đường bypass mới trong giai đoạn chạy song song.
8. Xác định tiêu chí chấp nhận, chỉ số rủi ro, release gates, trách nhiệm và quyết định dừng/tiếp tục từng giai đoạn.

## 1. Hardening từng bước là gì?

**Hardening** là tập hợp thay đổi để giảm bề mặt tấn công, giảm quyền không cần thiết, loại cấu hình không an toàn, tăng khả năng phát hiện sự cố, kiểm soát dữ liệu và cải thiện cách hệ thống phản ứng khi lỗi xảy ra.

**Hardening từng bước** là phương pháp triển khai những thay đổi đó thành các phần nhỏ, có thể quan sát, kiểm chứng và khôi phục. Mỗi bước giải quyết một hoặc một nhóm rủi ro có phạm vi rõ; không đòi hỏi toàn hệ thống phải được viết lại mới có thể bắt đầu bảo vệ.

Ví dụ một ứng dụng đào tạo cũ có:

- API dùng chung một database account có quyền đọc/ghi mọi tenant.
- Session cookie thiếu thuộc tính bảo vệ và có đường xác thực dùng khóa lâu đời.
- Controller tin tenant_id do client gửi.
- Export worker có credential tới tất cả object trong storage.
- Log ghi request headers bao gồm token.
- Thư viện không được cập nhật và CI/CD triển khai thủ công.
- Không có negative tests cho authorization.
- Backup có nhưng chưa thử restore.

Kế hoạch hardening không thể chỉ nói “nâng cấp framework và sửa quyền”. Cần xác định thứ tự phụ thuộc: trước khi tắt quyền chung, phải biết mọi đường sử dụng; trước khi đổi mô hình token, phải kiểm tra client cũ; trước khi đưa policy mới vào enforcement, phải có quan sát và kiểm thử quyền; trước khi dọn dữ liệu, phải xác định retention và restore.

### 1.1. Ba câu hỏi cốt lõi

1. **Rủi ro hiện tại là gì?** Những thuộc tính bảo mật nào đang dựa trên giả định yếu hoặc quyền rộng?
2. **Sau mỗi bước hệ thống an toàn hơn ở đâu?** Có bằng chứng giảm khả năng khai thác hoặc giảm hậu quả không?
3. **Nếu bước triển khai thất bại, quay về trạng thái nào?** Trạng thái rollback có còn đáp ứng giới hạn bảo mật tối thiểu hay không?

Một thay đổi chỉ được xem là tiến bộ khi có tác động bảo mật kiểm chứng được và không tạo một đường tấn công mới lớn hơn.

## 2. Đặc điểm khiến legacy khó hardening

Hệ thống legacy thường không hoàn toàn “cũ kỹ” về chức năng. Vấn đề là những quyết định trong quá khứ không còn phù hợp với threat model hiện tại và khó thay đổi vì phụ thuộc chồng chéo.

| Đặc điểm | Rủi ro bảo mật | Hệ quả đối với kế hoạch |
|---|---|---|
| Mã nguồn nhiều lớp, ít tài liệu | Không rõ đường thực thi nào cấp quyền. | Inventory và characterization tests trước thay đổi. |
| Shared admin service account | Một lỗi có thể ảnh hưởng toàn hệ thống. | Giảm quyền theo từng workload, kiểm tra mọi call path. |
| Authentication gắn sâu vào business logic | Thay session/token dễ làm hỏng API. | Đặt điểm xác minh chung, di chuyển endpoint theo nhóm. |
| Tenant filter rải rác | Một endpoint bỏ filter gây BOLA/cross-tenant. | Thiết kế invariant và cơ chế scope nhất quán. |
| Thư viện đã lâu không cập nhật | Lỗ hổng, dependency không còn bảo trì. | Xếp thứ tự theo exploitability và đường thực thi. |
| Không có test cho hành vi cũ | Khó phát hiện regression. | Capture behavior ở mức hợp đồng trước refactor. |
| Không có observability đúng nghĩa | Không biết thay đổi có gây deny sai hay lộ dữ liệu. | Bổ sung metrics/audit tối thiểu trước rollout. |
| Database schema bị nhiều service sử dụng | Migration có thể phá consumer cũ. | Expand–migrate–contract và kiểm chứng tương thích. |
| Việc triển khai thủ công | Khó rollback và truy cứu artifact. | Chuẩn hóa pipeline và release metadata. |
| Backup chưa được diễn tập | Rollback/restore dựa trên giả định. | Diễn tập phục hồi sớm, có RTO/RPO đo được. |

### 2.1. Hardening không đồng nghĩa rewriting

Viết lại toàn bộ có thể mang đến kiến trúc sạch hơn, nhưng cũng có thể kéo dài nhiều tháng, nhân đôi bề mặt tấn công, tạo dữ liệu chạy song song và đưa chức năng mới vào hệ chưa được kiểm thử. Trong khi đó, credential yếu hoặc API bỏ authorization vẫn tồn tại.

Mục tiêu của incremental hardening là **giảm rủi ro sớm và liên tục**, dù cuối cùng hệ thống có được thay thế hay không.

## 3. Nguyên tắc thiết kế cho lộ trình

### 3.1. Least privilege

Tách quyền của API, batch, notification, export worker, migration job và tài khoản người vận hành. Không coi “internal service” là lý do để dùng role admin. Giới hạn theo action, resource, tenant, environment và thời gian.

### 3.2. Secure defaults

Endpoint mới phải từ chối nếu không có policy hợp lệ. Feature mới không tự public. Quyền chia sẻ, export, hỗ trợ và impersonation phải là lựa chọn được phê duyệt chứ không phải default rộng.

### 3.3. Defense in depth

Authorization ở API không thay IAM tại database/object storage; mTLS không thay quyền nghiệp vụ; encrypted data không thay giới hạn ai được giải mã. Mỗi lớp giảm hậu quả khi lớp khác có lỗi.

### 3.4. Complete mediation

Mọi đường đọc/ghi nhạy cảm phải đi qua kiểm soát tương ứng: browser, REST endpoint, admin route, CLI, cron, migration, event consumer và direct storage. Không để endpoint legacy trở thành cửa sau khi API mới đã được bảo vệ.

### 3.5. Fail secure

Khi policy engine, IdP, KMS hoặc dữ liệu ủy quyền không khả dụng, không fallback sang allow hay plaintext. Có thể hoãn tác vụ, tạm read-only hoặc phục vụ resource đã xác định public; nhưng mỗi lựa chọn phải nằm trong hợp đồng.

### 3.6. Thay đổi nhỏ, đo được, đảo ngược được khi có thể

Mỗi nhóm thay đổi có acceptance tests, rollout gate, owner và cách khôi phục. Một migration không thể rollback hoàn toàn phải có **roll-forward hoặc recovery plan**, không giả vờ có nút undo.

## 4. Bắt đầu từ tài sản và bất biến bảo mật

Trước khi sửa code, xác định tài sản cần bảo vệ:

- Identity và session của người dùng.
- Vai trò, membership, ACL và thông tin phân quyền.
- Dữ liệu cá nhân, tiến độ đào tạo, điểm và báo cáo doanh nghiệp.
- Secrets, signing keys, KMS policies, credentials của service.
- Dữ liệu và metadata theo tenant.
- Audit records, outbox/event history và backup.
- Build artifacts, configuration, IaC và deployment approvals.

Từ tài sản, viết **bất biến có thể kiểm thử**:

1. User T9 không truy cập được dữ liệu T12 qua bất kỳ API, worker, cache hoặc object storage nào.
2. Không ai được export báo cáo nếu thiếu report.export trên tài nguyên thực.
3. Không một service ít tin cậy nào được nhận cloud admin key để phục vụ tác vụ thường ngày.
4. Credential bị thu hồi không tiếp tục có hiệu lực ngoài cửa sổ đã định.
5. Lỗi policy/KMS không trở thành quyền truy cập rộng hơn.
6. Thay đổi role quan trọng được ghi bằng chứng có thể truy cứu.
7. Retry hoặc migration không thực hiện hai lần side effect vượt hợp đồng.
8. Bản dữ liệu được khôi phục không mang lại quyền đã bị thu hồi trái chính sách.

### 4.1. Bản ghi invariant

~~~text
Invariant: SEC-LEG-01
Tài sản: báo cáo tenant
Thuộc tính: confidentiality / tenant isolation

Given:
  U42 chỉ thuộc tenant T9.

When:
  Gọi API cũ, API mới, batch export, object storage,
  hoặc khi database failover / cache miss.

Then:
  U42 không thể đọc báo cáo tenant T12.

Evidence:
  Cross-tenant negative tests, DB queries, IAM denies,
  output objects và security audit.
~~~

Không nên bắt đầu bằng “viết lớp AuthService mới” khi chưa biết những thuộc tính nào AuthService phải bảo vệ.

## 5. Tạo bản đồ kiến trúc legacy và trust boundaries

Một sơ đồ data flow cần thể hiện nơi dữ liệu và quyền đi qua.

~~~mermaid
flowchart LR
    C["Client / Browser"] --> G["Legacy Gateway"]
    G --> M["Legacy Monolith"]
    G --> N["New Service / Strangler"]
    M --> ID["Identity / Session"]
    N --> ID
    M --> DB[("Shared Database")]
    N --> DB
    M --> Q["Queue"]
    Q --> W["Legacy Worker"]
    W --> S[("Object Storage")]
    M --> V["Vendor / Analytics"]
    M --> A[("Audit / Logs")]
    N --> A
    CI["Legacy CI/CD"] --> M
    CI --> N
~~~

Đây là mô hình minh họa, không phải kiến trúc chuẩn áp dụng cho mọi hệ thống. Đối với từng cạnh, ghi:

- Ai điều khiển đầu vào?
- Bên nhận xác thực danh tính caller bằng cách nào?
- Principal, action, resource, tenant lấy từ nguồn đáng tin nào?
- Dữ liệu có chứa credential/PII không?
- Quyền thực của từng workload tại DB, KMS, bucket và queue?
- Thứ gì được cache, retry, sao chép hoặc lưu lâu?
- Nếu một component lỗi hoặc bị chiếm quyền, tác động đi tới đâu?

### 5.1. Điểm cần ưu tiên trong sơ đồ

Tìm các đường:

- Client có thể tới admin/internal endpoint.
- Service cũ truyền user_id, is_admin hoặc tenant_id do client tự khai.
- Shared account đọc dữ liệu nhiều tenant.
- Job worker dùng quyền admin và tin payload từ queue.
- Public bucket hoặc signed URL không giới hạn phạm vi.
- Log chứa bearer token hoặc plaintext secrets.
- Pipeline CI/CD có production keys và quyền deploy rộng.
- Migration script chạy bằng owner/root credential nhưng không audit.

Một sơ đồ tốt phải cho thấy cả đường chính lẫn đường phụ thường bị quên.

## 6. Thu thập evidence hiện trạng

**Không sửa dựa trên phỏng đoán.** Lộ trình cần baseline của quyền, dependency, cấu hình và hành vi thực.

| Nhóm bằng chứng | Ví dụ cần thu thập | Mục đích |
|---|---|---|
| Source & release | Phiên bản runtime, dependency lockfile, artifact, changelog. | Đánh giá thành phần lỗi thời và quyền build. |
| Authentication | Token types, issuers, audiences, session lifetimes, cookie flags. | Phát hiện cơ chế yếu và luồng tương thích. |
| Authorization | Danh sách roles, policies, resource checks, bypass paths. | Xác định least privilege gaps. |
| IAM | Service accounts, DB roles, bucket/KMS permissions. | Đo quyền rộng và blast radius. |
| Data flow | Loại dữ liệu, field, tenant, recipients, retention. | Giảm data sharing không cần thiết. |
| Runtime config | TLS, network, secrets, feature flags, debug endpoints. | Kiểm tra secure defaults. |
| Telemetry | Audit coverage, security events, missing sources. | Cơ sở đo thay đổi và điều tra. |
| Reliability | RTO/RPO, restore tests, dependency failure behavior. | Kiểm chứng hardening không phá resilience. |
| Incidents | Lỗi bảo mật gần đây, recurring exceptions, near misses. | Ưu tiên theo nguy cơ thực. |

### 6.1. Thiếu evidence cũng là một rủi ro

Nếu không biết một account có dùng ở production hay không, không nên tự xóa khiến hệ thống ngừng. Nhưng cũng không nên để quyền admin vô thời hạn. Ghi trạng thái **unknown**, gắn owner, thời hạn đo và kế hoạch giảm quyền sau khi đã thu đủ bằng chứng.

### 6.2. Không thu thập secrets vào báo cáo

Baseline không yêu cầu sao chép raw API keys, session tokens, private keys hay dữ liệu khách hàng vào ticket/chat. Dùng fingerprint, key ID, role name và metadata không mang quyền. Các quyền xem bằng chứng phải được kiểm soát.

## 7. Phân loại và ưu tiên rủi ro

Không phải mọi phát hiện đều có mức ưu tiên bằng nhau. Ví dụ lỗi authorization cho phép xuất dữ liệu tenant khác thường cần xử lý trước việc chuẩn hóa tên biến hoặc thay giao diện admin.

### 7.1. Các yếu tố ưu tiên

1. Mức ảnh hưởng tới confidentiality, integrity, availability và accountability.
2. Khả năng khai thác từ Internet hoặc từ một principal quyền thấp.
3. Độ dễ khai thác và bằng chứng đã bị khai thác/đang bị lạm dụng.
4. Phạm vi dữ liệu/tenant có thể bị ảnh hưởng.
5. Độ rộng quyền hoặc shared fate của component.
6. Khả năng phát hiện và thu hồi sau sự cố.
7. Nỗ lực, phụ thuộc và độ rủi ro triển khai.
8. Mức giảm rủi ro nhanh bằng một mitigation tạm.
9. Độ sẵn sàng của rollback, kiểm thử và owner.
10. Nghĩa vụ riêng của dữ liệu và bối cảnh hoạt động.

### 7.2. Bảng ưu tiên mẫu

| Phát hiện | Rủi ro | Mitigation ngắn hạn | Hardening bền vững |
|---|---|---|---|
| API không ràng buộc tenant | Critical/High theo thực tế | Chặn endpoint hoặc thêm authorization guard ưu tiên. | Resource-scoped policy ở mọi đường đọc/ghi. |
| Khóa production trong source | High/Critical | Revoke/rotate key, kiểm tra phạm vi đã dùng. | Secret manager, short-lived workload credentials. |
| Export worker đọc mọi tenant | High | Giới hạn producer và kiểm tra job source/resource. | Scoped identity/capability và storage IAM. |
| Package có lỗ hổng được khai thác | Theo khả năng ảnh hưởng | Isolate/remove feature hoặc cập nhật bản vá được hỗ trợ. | Dependency governance, pinning, tests. |
| Thiếu audit cho role changes | High tùy nghiệp vụ | Log/outbox có phân quyền và cảnh báo. | Durable audit event và reconciliation. |
| Cookie thiếu SameSite/Secure | Theo threat model | Thiết lập flags và kiểm tra client. | Chuẩn session controls và regression tests. |
| Không có restore drill | High cho dữ liệu cốt lõi | Thực hiện restore drill cô lập. | RTO/RPO, backup lifecycle và định kỳ test. |
| Library ít dùng nhưng cũ | Low/Medium tùy đường gọi | Chặn đường dùng không cần thiết. | Loại bỏ hoặc thay dependency. |

Các mức trong bảng chỉ là minh họa; quyết định thực phải căn cứ tài sản, exploitability, bằng chứng và phương pháp đánh giá rủi ro tổ chức.

### 7.3. Rủi ro của chính thay đổi

Ưu tiên không chỉ là “mức CVSS cao nhất”. Một thay đổi hàng loạt schema thiếu rollback có thể tạo outage và corruption. Cần đưa **change risk** vào kế hoạch; nếu mitigation nhanh rất nguy hiểm, hãy cô lập bề mặt hoặc thêm lớp kiểm soát tạm trong khi chuẩn bị migration an toàn.

## 8. Chia backlog thành thay đổi có thể kiểm chứng

Một hạng mục backlog tốt có dạng:

~~~text
Item: LEG-HARD-014
Finding: Export worker đọc được mọi tenant
Asset: Báo cáo tiến độ học tập
Current risk: Compromised worker có blast radius đa tenant

Desired security invariant:
  Worker của một job chỉ thực thi export đã được phê duyệt,
  trên report và tenant tương ứng.

Prerequisites:
  Inventory job producers, committed-job store, IAM use.

Implementation:
  - Verify producer/job/tenant/resource binding.
  - Add scoped worker permissions/capability.
  - Migrate consumers per group; disable shared admin credential.

Tests:
  Cross-tenant forged job, duplicate delivery, stale user permission,
  IAM denied read outside allowed scope.

Rollout:
  Shadow metrics -> canary -> tenant cohorts -> full rollout.

Rollback:
  Revert traffic routing only if security invariant remains enforced.
  Do not restore unlimited admin credential as default.

Owner: Reporting + Platform
Release gate: All negative tests pass, zero unauthorized export
Evidence: Tests, IAM policy, audit and dashboard links
~~~

Một task kiểu “fix security” không đủ để kiểm soát scope hoặc xác định Done.

## 9. Kế hoạch theo giai đoạn: từ ổn định nền tảng đến kiến trúc tốt hơn

Một lộ trình mẫu:

~~~mermaid
flowchart LR
    A["0. Baseline + Guardrails"] --> B["1. Stop the bleeding"]
    B --> C["2. Least privilege + Identity"]
    C --> D["3. Data / Tenant boundary"]
    D --> E["4. Refactor / Strangler"]
    E --> F["5. Verify + Recovery"]
    F --> G["6. Continuous hardening"]
~~~

**Không bắt buộc thứ tự cứng**: nếu có lỗ hổng nghiêm trọng đang bị khai thác, cần containment ngay mà không đợi baseline hoàn hảo. Các giai đoạn có thể chạy song song với phạm vi khác nhau, nhưng mỗi thay đổi phải có prerequisite, owner và kiểm tra phụ thuộc.

### 9.1. Mỗi giai đoạn có bốn cổng

1. **Entry criteria:** điều kiện đủ để bắt đầu mà không gây rủi ro không kiểm soát.
2. **Implementation scope:** tài nguyên, service và quyền sẽ thay đổi.
3. **Exit criteria:** bằng chứng kỹ thuật và sản phẩm đạt tiêu chí.
4. **Rollback/recovery:** hành vi khi lỗi, cách phục hồi và giới hạn của việc hoàn tác.

## 10. Giai đoạn 0 — Baseline và guardrails

**Mục tiêu:** hiểu hệ thống đủ để thay đổi an toàn, đồng thời chuẩn bị cơ chế phát hiện regression.

### 10.1. Công việc

- Ghi inventory các service, endpoints, credentials, policy, stores, queues, vendors.
- Xác định tài sản, owner, mức nhạy cảm và các bất biến bảo mật.
- Dựng threat model tối thiểu cho luồng xác thực, export và quyền quản trị.
- Thu thập số liệu hiện trạng: auth failures, deny rates, endpoint traffic, backup age.
- Lập danh sách consumers cũ để không phá tương thích ngầm.
- Bổ sung characterization tests cho behavior nghiệp vụ quan trọng.
- Tạo synthetic users của ít nhất hai tenant để negative test.
- Xác định môi trường thử nghiệm và quyền được phép sử dụng.
- Đảm bảo có thể theo dõi artifact version, configuration và người deploy.
- Thử một thao tác rollback/redeploy nhỏ, diễn tập restore nếu chưa có bằng chứng.

### 10.2. Characterization tests khác security tests

**Characterization tests** ghi lại hành vi hiện tại nhằm phát hiện thay đổi không chủ ý. Không phải mọi hành vi cũ đều nên giữ: nếu hiện tại API cho phép user T9 đọc T12, đó là **bug cần loại bỏ**, không phải yêu cầu tương thích.

Tách test thành:

- **Business behavior to preserve:** dữ liệu hợp lệ, workflow, format, contract.
- **Security behavior to correct:** deny bypass, missing tenant filter, weak session.
- **Undocumented behavior to investigate:** consumer cũ dùng một field không rõ mục đích.

### 10.3. Exit criteria

Có bản đồ luồng nhạy cảm, quyền service chính, danh sách unknown quan trọng, negative tests tối thiểu và kế hoạch phát hiện lỗi. Chưa cần hoàn thiện mọi tài liệu của toàn hệ thống.

## 11. Giai đoạn 1 — Containment và quick wins

**Mục tiêu:** giảm các nguy cơ cấp bách mà ít phụ thuộc thay đổi domain model.

### 11.1. Việc thường được ưu tiên

- Vô hiệu hóa debug endpoint, default account hoặc giao diện admin không cần thiết.
- Thu hồi credential lộ và rotate theo quy trình, kiểm tra tác động tới clients.
- Chặn trực tiếp route bỏ authorization hoặc đặt security gate tạm.
- Cập nhật cấu hình TLS và cookie flags theo nền tảng được hỗ trợ.
- Xóa secret khỏi log, trace, crash dump và error response.
- Hạn chế inbound/outbound network, giảm public exposure không cần thiết.
- Bật audit/alert cho các thao tác quản trị rủi ro cao.
- Giới hạn quyền truy cập object bucket, KMS và repository nếu đang public/rộng.
- Patch thành phần có lỗ hổng đã được xác minh có đường khai thác phù hợp.
- Đặt rate limit/quota cho export và các tác vụ có thể gây cạn tài nguyên.

### 11.2. Quick win có thể phá hệ thống

Một network rule quá chặt có thể làm dừng luồng thanh toán; bật SameSite không đúng có thể phá đăng nhập liên miền; tắt credential chung có thể làm migration job lỗi. Vì vậy vẫn cần:

1. Đo traffic thực hoặc phân tích usage.
2. Thử staging/canary có đại diện.
3. Monitor denied requests và business SLI.
4. Có rollback đã được xác minh.
5. Không rollback bằng cách mở lại lỗ hổng nghiêm trọng nếu có phương án containment khác.

### 11.3. Exit criteria

Các nguy cơ dễ bị khai thác đã có mitigation và bằng chứng; mỗi thay đổi có owner, trạng thái và các rủi ro còn lại được ghi.

## 12. Giai đoạn 2 — Danh tính, phiên và credential

Hệ thống legacy có thể có nhiều cách xác thực đồng thời: session cookie, API key, basic auth trên endpoint nội bộ, token tự ký, shared service account và support impersonation. Lộ trình phải kiểm kê **mọi cách vào hệ thống**.

### 12.1. Authentication hardening

- Xác định issuer, audience, expiry, signature policy và trust anchors cho tokens.
- Kiểm tra session lifecycle: creation, rotation, logout, revocation và timeout.
- Không tin user_id hoặc role client tự khai.
- Hạn chế đường legacy auth khi đã có cơ chế mới.
- Tăng bảo vệ cookie như Secure, HttpOnly và SameSite phù hợp luồng.
- Áp dụng MFA/step-up cho thao tác rủi ro cao theo chính sách.
- Quản lý lockout/rate limit để giảm abuse nhưng tránh tạo DoS không cần.
- Bảo đảm service-to-service có workload identity thay vì dùng chung API key.

### 12.2. Secret migration từng bước

| Giai đoạn | Thay đổi | Điều cần kiểm tra |
|---|---|---|
| Inventory | Liệt kê credential, owner, scope, call sites không tiết lộ raw secret. | Có tìm được cả CI, scripts, backup? |
| Isolate | Chuyển các nơi sử dụng vào adapter hoặc secret provider. | Không tạo secret logging mới. |
| Dual capability window | Cho phép xác minh key mới/cũ trong cửa sổ chuyển đổi đã duyệt khi cần. | Issuer/audience/key versions đúng; không chấp nhận tùy ý. |
| Migrate | Chuyển workload/client theo nhóm. | Success/deny metrics, rollback policy. |
| Revoke old | Loại credential cũ khỏi verifier/consumer và quản lý key. | Không còn đường chấp nhận key cũ ngoài chính sách. |
| Verify | Test expired/revoked/wrong-audience và recovery. | Không bị fail open và không lộ secrets. |

**Lưu ý:** không giữ khóa cũ vô thời hạn vì “đề phòng client chưa chuyển”. Mỗi ngoại lệ có owner và hạn kết thúc.

## 13. Giai đoạn 2 — Authorization và least privilege

Thay authentication thường không giải quyết vấn đề quyền. Có thể đăng nhập đúng nhưng đọc sai tenant hoặc thực thi action vượt role.

### 13.1. Chuyển từ role tổng quát sang resource authorization

Ví dụ cũ không an toàn:

~~~python
# Legacy: role đúng chưa nói được quyền trên report cụ thể.
def export_report(request):
    if request.user.is_admin:
        return export_all(request.params["report_id"])
    raise Forbidden()
~~~

Thiết kế mục tiêu:

~~~python
# Pseudocode, domain helpers phải triển khai bằng nguồn dữ liệu đáng tin.
def export_report(request):
    principal = verified_principal(request)

    report = load_report_scoped_to_tenant(
        report_id=request.path_report_id,
        tenant_id=principal.tenant_id,
    )
    if report is None:
        raise NotFound()

    decision = authorize(
        principal=principal,
        action="report.export",
        resource=report,
    )
    if not decision.allowed:
        record_denial(principal, report, decision)
        raise Forbidden()

    return create_idempotent_export_job(
        principal=principal,
        tenant_id=report.tenant_id,
        report_id=report.id,
    )
~~~

### 13.2. Triển khai từng endpoint

1. Chọn nhóm endpoint rủi ro cao như export, role.grant, document.download.
2. Ghi quyền hiện tại và quyết định mong muốn.
3. Thêm điểm kiểm tra authoritative có thể test.
4. Chạy shadow evaluation chỉ để **quan sát khác biệt** ở môi trường/phạm vi được phép.
5. Phân loại mismatches: bug quyền, policy thiếu, dữ liệu source sai, test chưa đủ.
6. Bật enforcement cho canary/tenant nhỏ khi không có rủi ro lộ dữ liệu.
7. Dùng negative tests và audit để xác minh.
8. Mở rộng rollout; loại bỏ đường bypass sau xác minh.

**Shadow mode không bảo vệ dữ liệu.** Nếu phát hiện đường truy cập trái quyền đang hoạt động, cần containment ngay; không dùng shadow lâu dài làm lý do tiếp tục lộ dữ liệu.

### 13.3. Hạn chế quyền service account

Phân tách DB/application roles theo service, environment và action. Ví dụ notification service chỉ cần quyền đọc notification outbox, không được dùng quyền export hoặc admin. Migration jobs có quyền đặc biệt phải chạy ngắn hạn, có approval và audit.

## 14. Giai đoạn 3 — Bảo vệ dữ liệu, tenant isolation và data sharing

### 14.1. Chuyển từ tenant_id tự khai sang tenant scope đã xác minh

Một thiết kế sai thường lấy tenant từ body hoặc header do client kiểm soát. Thiết kế đúng lấy tenant context từ identity/membership đã được xác minh và ràng buộc với resource thực.

~~~sql
-- Chỉ minh họa: tenant_id là tham số từ ngữ cảnh đã xác minh.
SELECT id, tenant_id, title, status
FROM reports
WHERE id = :report_id
  AND tenant_id = :verified_tenant_id;
~~~

Query filter giúp phòng vệ nhưng không thay resource authorization, quan hệ owner, role và các đường batch/admin. Có thể thêm row-level security hoặc schema/DB isolation nếu phù hợp architecture, nhưng phải test với identity của runtime thật.

### 14.2. Data minimization

- Chia sẻ field cần thiết, không truyền toàn bộ entity theo thuận tiện ORM.
- Tách quyền view và export nếu mức tác động khác nhau.
- Không đưa raw secrets hoặc token vào event/log/analytics.
- Bảo vệ cache key, search index và object prefix theo tenant.
- Xác định retention cho export files, logs, backups và data warehouse.
- Đánh giá rủi ro tái nhận dạng của dữ liệu pseudonymous/tổng hợp.
- Có data owner phê duyệt những thay đổi cross-tenant hoặc vendor.

### 14.3. Migration dữ liệu bảo mật

Thay đổi nhãn dữ liệu, tenant ownership, key phiên bản hoặc ACL cần đối soát:

| Thao tác | Bất biến | Evidence |
|---|---|---|
| Gắn tenant_id vào record cũ | Không record nào bị gán tenant tùy tiện. | Reconciliation nguồn danh tính/ownership. |
| Chuyển mã hóa | Không plaintext fallback, dữ liệu giải mã đúng bằng key phù hợp. | Sampled/integrity checks, key metadata. |
| Chuyển object path | Không lộ public hoặc chéo tenant. | Storage policy/IAM negative tests. |
| Di chuyển ACL | Không mở quyền và không làm mất chủ sở hữu hợp lệ. | Before/after permission comparisons. |
| Xóa dữ liệu cũ | Theo retention và obligations đã định. | Deletion reports, backup lifecycle tracking. |

Nếu không thể xác định owner/tenant của record cũ, đánh dấu cách ly và xử lý bằng quy trình thay vì gán default tenant để migration “đủ 100%”.

## 15. Giai đoạn 3 — Network, runtime và storage isolation

Hardening code cần phối hợp với infrastructure.

### 15.1. Network

- Xác định ingress routes thực sự cần public.
- Chặn direct access vào admin/internal endpoints.
- Giới hạn egress từ worker/plugin để tránh arbitrary destination và SSRF.
- Xác minh service identity ở đường nội bộ phù hợp threat model.
- Dùng network policy như lớp bổ sung, không thay authorization.
- Gỡ quy tắc any-to-any không cần thiết sau khi đo traffic.
- Kiểm tra DNS/TLS verification và trust anchors.

### 15.2. Runtime

- Chạy process bằng identity có quyền tối thiểu.
- Hạn chế filesystem write, capabilities và privileged container nếu không cần.
- Tránh mount production secrets vào mọi container.
- Tách build credentials khỏi runtime credentials.
- Quản lý patch cho OS/runtime và base image.
- Có giới hạn resource, restart policy và giám sát.

### 15.3. Storage

- Private by default cho bucket/object.
- Hạn chế access theo prefix/object/tenant khi khả thi.
- Xác minh encryption at rest/in transit và KMS permissions.
- Thêm object lifecycle và retention.
- Bảo vệ backup khỏi tài khoản runtime có thể xóa/sửa tùy ý.
- Kiểm thử direct storage bypass và signed URL scope.

Một thay đổi IAM không hoàn chỉnh có thể vô tình phá restore job hoặc mở đường bypass. Cần xem permission của mọi đường và kiểm tra thực, không chỉ xem file policy.

## 16. Giai đoạn 4 — Refactor theo đường đi có kiểm soát

Một mẫu thường hữu ích là **strangler pattern**: đặt routing/adapter ở biên, di chuyển dần chức năng từ monolith sang service mới, rồi loại đường cũ khi có bằng chứng tương đương.

~~~mermaid
flowchart LR
    C["Client"] --> R["Routing / Policy boundary"]
    R -->|Legacy routes| L["Legacy Module"]
    R -->|Migrated routes| N["Hardened Service"]
    L --> D[("Legacy Data")]
    N --> A["Authorization / Policy"]
    N --> D
    L --> O[("Audit / Outbox")]
    N --> O
    T["Compatibility tests"] --> R
~~~

### 16.1. Không nhầm routing và security enforcement

Gateway có thể chuyển request sang service mới, nhưng không tự thay domain authorization. Nếu cả legacy lẫn new API cùng đọc một database bằng credential admin, việc tách service không tự giảm blast radius.

### 16.2. Quy trình di chuyển một vertical slice

1. Chọn một luồng nghiệp vụ tương đối độc lập, có test và dữ liệu rõ.
2. Định nghĩa contract đầu vào, đầu ra, quyền và error semantics.
3. Đặt adapter cho các phụ thuộc legacy.
4. Viết tests cho behavior hợp lệ và negative security cases.
5. Triển khai code mới trong phạm vi đã tách quyền.
6. Chuyển một nhóm request có kiểm soát.
7. Đo correctness, deny rates, latency, audit và data consistency.
8. Mở rộng từng cohort.
9. Tắt route cũ và revoke credentials không còn cần.
10. Ghi tài liệu state cuối và theo dõi hồi quy.

### 16.3. Điều kiện không nên tách ngay

Nếu dữ liệu và quyền vẫn dùng chung cùng một global variable hoặc transaction xuyên module chưa thể phân định, tách network sớm có thể tạo distributed transaction và thêm failure modes. Khi đó cải thiện ranh giới bên trong monolith trước có thể an toàn hơn.

## 17. Expand–migrate–contract cho database schema

Thay schema trực tiếp thường phá consumer cũ. Một migration an toàn nên tách **mở rộng — chuyển dữ liệu/consumer — loại bỏ**.

### 17.1. Ví dụ chuyển ownership

Trước: bảng reports lưu owner_name, không có tenant_id rõ.

Mục tiêu: mỗi report gắn tenant_id được xác minh và kiểm tra theo policy.

**Expand:** thêm tenant_id nullable, index/constraint ở mức thích hợp, không xóa owner_name ngay. Update code mới đọc cả ngữ cảnh đã xác minh.

**Migrate:** backfill tenant dựa trên nguồn ownership có bằng chứng; ghi nhận record chưa xác định, chạy đối soát; update readers/writers theo cohort.

**Contract:** chỉ sau khi tất cả đường đọc/ghi đã chuyển và dữ liệu được xác minh, thêm NOT NULL/foreign key hoặc bỏ field cũ theo kế hoạch tương thích.

### 17.2. Không dùng giá trị mặc định mở quyền

Một anti-pattern nguy hiểm là tenant_id không biết thì dùng tenant=all hoặc default_public. Đó là biến lỗi dữ liệu thành lỗi phân quyền. Record chưa đủ thông tin nên bị cách ly hoặc bị từ chối truy cập cho đến khi được xác minh.

### 17.3. Quy tắc migration

- Ghi rõ source of truth.
- Migrations có thể chạy lại hoặc có checkpoint để tránh double-apply.
- Backfill có batch size và stop condition.
- Giám sát lock, replication lag và throughput.
- Có data integrity/tenant negative tests sau từng batch.
- Rollback schema/data phải được phân tích; nhiều migration chỉ có roll-forward có kiểm soát.
- Không tắt kiểm tra quyền trong quá trình migration chỉ vì hiệu năng.

## 18. API compatibility và security semantics

Một thay đổi API có thể không breaking về JSON nhưng breaking về bảo mật, hoặc ngược lại.

| Thay đổi | Rủi ro cần đánh giá |
|---|---|
| Bắt buộc authentication trên route cũ | Client cũ có thể hỏng; cần migration có kế hoạch, không giữ anonymous bypass. |
| Thêm tenant filter | Một số request trước đây đọc sai sẽ bị deny; đó có thể là sửa lỗi cần thiết. |
| Chuyển role admin thành resource-scoped permission | UI và batch có thể cần cập nhật. |
| Thêm field authorization_context | Nếu client tự cung cấp, có thể bị giả mạo. |
| Đổi 200 thành 202 cho job async | Consumer cần hiểu accepted khác completed. |
| Thêm enum status | Consumer cũ có thể coi unknown thành success. |
| Thay signing key/issuer | Phải phối hợp trust store và token validation. |
| Đổi error 403/404 | Có thể ảnh hưởng chống resource enumeration và client behavior. |

### 18.1. Chuỗi thay đổi bảo mật có kiểm soát

- Đầu tiên xuất bản contract mới và lỗi xác thực mong đợi.
- Chuyển clients hợp lệ sang cách sử dụng mới.
- Kiểm thử client cũ trong cửa sổ chuyển đổi có giới hạn.
- Đặt deadline loại legacy path.
- Theo dõi phần trăm calls còn dùng cơ chế cũ.
- Tắt đường cũ khi acceptance criteria đạt.
- Xác minh không còn đường anonymous/admin bypass.

Không dùng compatibility làm lý do giữ endpoint dễ bị khai thác vô thời hạn.

## 19. Asynchronous jobs: queue, worker và outbox

Nhiều hệ legacy gửi message trực tiếp sau khi commit DB và tin queue payload như quyết định quyền. Hardening cần sửa cả tính nhất quán và authorization.

### 19.1. Kiểm soát nguồn job

- Producer được xác thực và có quyền publish đúng topic.
- Worker đối chiếu message với job record đã commit.
- Job lưu initiator, tenant, action, resource và operation ID.
- Worker reauthorize hoặc kiểm tra scoped capability theo chính sách.
- Không forward bearer user token dài hạn trong queue.
- Worker có quyền hẹp trên DB/storage/KMS.
- Duplicate event không tạo side effect vượt contract.
- Retry, poison messages và DLQ không làm rò PII/secrets.

### 19.2. Transactional outbox

~~~mermaid
sequenceDiagram
    participant A as Legacy API
    participant D as Business DB
    participant O as Outbox Relay
    participant Q as Queue
    participant W as Hardened Worker
    A->>D: BEGIN
    A->>D: Create job + outbox event
    A->>D: COMMIT
    D-->>A: Committed
    O->>D: Read committed events
    O->>Q: Publish, may retry
    Q->>W: Deliver, may duplicate
    W->>D: Check job, tenant, authorization
    W->>W: Idempotent effect
    W->>D: Store outcome + audit
~~~

Outbox có thể làm atomic việc tạo job và outbox trong một DB transaction, nhưng không hứa exactly-once end-to-end. Relay có thể publish lặp; consumer phải idempotent.

### 19.3. Khi job chạy sau khi role bị thu hồi

Kế hoạch phải quyết định quyền hiệu lực theo thời điểm tạo job hay thời điểm worker xử lý. Tác vụ nhạy cảm thường cần đánh giá lại hoặc dùng capability có action/resource/expiry và quy tắc revocation rõ; tránh dùng kết quả allow cũ vô thời hạn.

## 20. Security controls phải theo hành vi, không chỉ theo code mới

Một lỗi thường gặp là secure path mới, nhưng đường cũ vẫn mở:

~~~text
Client -> New API -> New authorization -> Database
      \-> Legacy API -------------------> Database
~~~

Dù New API được bảo vệ tốt, Legacy API vẫn là đường bypass. Khi review bước migration, liệt kê các entry points:

- Public URL và internal load balancer.
- WebSocket, GraphQL, REST, gRPC.
- Admin API, CLI, cron, ETL/import/export.
- Queue producer/consumer, webhook.
- Search, cache, CDN, object storage direct URLs.
- Back-office/support và migration endpoints.
- Đường của công cụ kiểm thử/dev cũ còn chạy trong production.

**Điều kiện tắt đường cũ** phải có trong kế hoạch thay vì “sẽ dọn sau”.

## 21. Feature flags, canary và staged rollout

Feature flag hữu ích cho incremental refactoring, nhưng **không nên trở thành công tắc bỏ kiểm tra quyền**.

### 21.1. Hai loại flag

- **Routing flag:** quyết định request đi legacy hay service mới, cả hai đều phải có kiểm soát tương đương cho thuộc tính bảo mật.
- **Security enforcement flag:** dùng trong quá trình quan sát/di chuyển có kiểm soát; nếu tắt enforcement gây bypass thì phải quản lý như một rủi ro và không được tồn tại ngoài phạm vi phê duyệt.

### 21.2. Quy trình rollout

~~~mermaid
flowchart TD
    P["Patch + tests"] --> S["Staging / synthetic tenants"]
    S --> C["Canary traffic nhỏ"]
    C --> O{"Security + business invariants đạt?"}
    O -->|Không| R["Contain, rollback routing, investigate"]
    O -->|Có| M["Mở rộng cohorts"]
    M --> V{"Tiếp tục đạt tiêu chí?"}
    V -->|Không| R
    V -->|Có| F["Full rollout"]
    F --> X["Disable legacy path and revoke unused permissions"]
~~~

### 21.3. Các phép đo trong canary

- Số deny đúng/sai ở các permission nhạy cảm.
- Cross-tenant negative probes.
- Tỷ lệ error/latency và success của nghiệp vụ hợp lệ.
- Output/data consistency ở legacy và new path khi so sánh được.
- Audit coverage và sự kiện quyền đặc biệt.
- Queue lag, DLQ, idempotency conflicts.
- IAM denied accesses bất thường.
- Mất nguồn telemetry hoặc mismatch phiên bản policy.

Nếu phát hiện unauthorized access, không nên tiếp tục rollout chỉ vì error rate thấp.

## 22. Rollback cũng cần review bảo mật

Một rollback code có thể **khôi phục lỗ hổng đã được sửa**. Vì vậy “có thể quay về build trước” chưa phải kế hoạch an toàn.

### 22.1. Ba loại rollback

| Loại | Ví dụ | Điều cần đánh giá |
|---|---|---|
| Application rollback | Quay sang phiên bản API trước. | Có mở lại endpoint không kiểm tra quyền? |
| Configuration rollback | Khôi phục IAM/network/policy cũ. | Có cấp lại quyền rộng hoặc root access? |
| Data/schema rollback | Khôi phục DB/backup hoặc field cũ. | Có mất dữ liệu mới, ACL, revoke state hoặc tenant binding? |

### 22.2. Roll-forward thay vì rollback

Với migration không đảo ngược được, có thể cần **roll-forward fix**: dừng traffic, sửa dữ liệu/cấu hình bằng script được phê duyệt, đối soát và tiếp tục. Plan phải nêu cách bảo vệ dữ liệu và business continuity khi không thể hoàn tác.

### 22.3. Security floor

Đặt một **mức bảo vệ tối thiểu** không được hạ thấp dù cần khôi phục availability. Ví dụ:

- Không mở lại public bucket chứa dữ liệu private.
- Không bật allow-all khi policy engine lỗi.
- Không phục hồi signing key đã bị thu hồi do compromise.
- Không tắt tenant authorization để chạy database migration.
- Không khôi phục service account admin dài hạn như fallback mặc định.

Nếu rollback thường sẽ phá security floor, cần chuẩn bị một phương án containment hoặc release package an toàn khác.

## 23. Kiểm thử theo tầng trong chương trình hardening

Một bộ kiểm thử cần vừa giữ chức năng hợp lệ vừa chứng minh quyền trái phép bị từ chối.

| Lớp | Ví dụ | Mục tiêu |
|---|---|---|
| Unit tests | Unknown role/action → deny; scope builder. | Kiểm tra quyết định cục bộ. |
| Property tests | Các tổ hợp subject/action/resource/tenant. | Không có đường mở quyền từ giá trị lạ. |
| Contract tests | API/event schema và semantics. | Client cũ/mới hiểu đúng trạng thái. |
| Integration tests | API → policy → DB → worker. | Ranh giới và source of truth nhất quán. |
| IAM tests | Worker thử truy cập object/tenant ngoài quyền. | Quyền tối thiểu được thực thi. |
| Negative security tests | IDOR, cross-tenant, token sai issuer/audience. | Không bị bypass. |
| Fault injection | KMS/policy timeout, queue duplicate. | Fail secure và idempotency. |
| Migration tests | Backfill/dual read/write, rollback/roll-forward. | Không mất dữ liệu hoặc mở quyền. |
| Restore tests | Backup, keys, ACL, tenant mapping. | Phục hồi có integrity/security. |
| Canary probes | Request hợp lệ và trái quyền dưới rollout. | Giám sát regression trong thực tế. |

### 23.1. Ví dụ test ma trận quyền

~~~python
# Pseudocode: dữ liệu và API test đều thuộc môi trường được phép.
def test_report_isolation(api, users, reports):
    user_t9 = users.member_of("T9")
    report_t9 = reports.owned_by("T9")
    report_t12 = reports.owned_by("T12")

    assert api.read(user_t9, report_t9).allowed
    assert not api.read(user_t9, report_t12).allowed

    assert not api.export(user_t9, report_t12).allowed
    assert not api.share(user_t9, report_t12).allowed

    assert not api.read_with_custom_header(
        user_t9,
        report_t12,
        headers={"X-Tenant": "T12", "X-Role": "admin"},
    ).allowed
~~~

Chỉ kiểm tra HTTP 403 chưa chắc đủ; cần đối soát **DB, output object, queue và audit** để bảo đảm không có side effect trái quyền đã xảy ra.

## 24. Observability để biết từng bước có giảm rủi ro

Một chương trình hardening không có số liệu sẽ khó phân biệt “đã deploy” với “đã giảm rủi ro”.

### 24.1. Security metrics

| Chỉ số | Ý nghĩa |
|---|---|
| Endpoints with resource authorization | Tỷ lệ endpoint nhạy cảm có kiểm tra quyền theo resource. |
| Privileged identities by scope | Số service accounts còn quyền admin/read-all. |
| Cross-tenant denied attempts | Tín hiệu truy cập ngoài tenant bị chặn và kiểm thử. |
| Legacy auth traffic share | Tỷ lệ request còn dùng cơ chế xác thực cũ. |
| Secrets past rotation date | Credential hết chu kỳ hoặc không có owner. |
| High-risk vulnerabilities reachable | Lỗ hổng có đường khai thác phù hợp chưa được xử lý. |
| Audit coverage | Tỷ lệ thao tác nhạy cảm có event đúng/nguyên vẹn. |
| Unsupported runtime footprint | Service còn runtime/dependency không được hỗ trợ. |
| Restore drill freshness | Lần thử khôi phục gần nhất và kết quả. |
| Old privileged route usage | Đường legacy không được phép còn traffic không. |
| Security negative test pass rate | Mức đáp ứng bất biến theo release. |
| Policy error/fail-closed outcomes | Khả năng xử lý lỗi không tự cấp quyền. |

Không dùng số lượng dòng code thay thế làm chỉ số bảo mật. Một thay đổi vài dòng chặn được cross-tenant export có thể giảm rủi ro nhiều hơn việc viết lại hàng nghìn dòng.

### 24.2. Audit không phải debug logs

Cần ghi ai, action, resource, tenant, quyết định và outcome tại điểm phù hợp. Audit thay role, revoke grant hoặc export nên có bảo đảm lưu trữ tương xứng; debug logs có thể được lấy mẫu hoặc thay format.

Không ghi raw tokens, secrets, private key, signed URL hoặc toàn bộ dữ liệu khách hàng vào telemetry. Dùng operation ID và grant ID không mang quyền để liên kết sự kiện.

## 25. Thử lỗi dependency trong quá trình hardening

Sau khi cải thiện authorization hoặc key management, cần kiểm chứng behavior khi dependency unavailable, không chỉ trong healthy state.

| Dependency bị lỗi | Bất biến phải giữ | Kiểm thử |
|---|---|---|
| IdP/token verifier | Không phát sinh principal giả có quyền. | Token invalid/expired, verification outage. |
| Policy engine | Không auto-allow thao tác nhạy cảm. | Timeout, stale cache, invalid decision. |
| KMS | Không dùng plaintext fallback. | Denied/decrypt timeout, key version mismatch. |
| Database | Không commit state sai hoặc cross-tenant. | Failover, partial commit, replica lag. |
| Queue | Không double effect hoặc mất accepted job trong im lặng. | Publish timeout, duplicate delivery, DLQ. |
| Object storage | Không lộ public hoặc báo output complete sai. | Partial upload, wrong prefix, expired grant. |
| Audit sink | Không mất event bắt buộc mà không phát hiện. | Collector outage và reconciliation. |
| Secret manager | Không đọc secret từ file debug không bảo vệ. | Credential refresh failure. |
| Deployment verifier | Không chạy artifact ngoài policy. | Wrong digest/provenance, rollback exercise. |

### 25.1. Định nghĩa degradation có chủ đích

Có thể tạm ngừng chức năng export khi policy unavailable; nhưng vẫn phục vụ nội dung **thật sự public** từ cache nếu không phụ thuộc vào quyền private. Điều quan trọng là không biến lỗi dependency thành một đường phân quyền yếu hơn.

## 26. Quản trị dependency, version và CI/CD

Hardening ứng dụng nhưng để pipeline có quyền thay code production không kiểm soát sẽ tạo rủi ro khác.

### 26.1. Các bước phát triển

1. Xác định dependencies trực tiếp/gián tiếp và nguồn tải.
2. Dùng version locking phù hợp ecosystem, kiểm tra integrity.
3. Xem xét lỗ hổng trong ngữ cảnh đường sử dụng và quyền runtime.
4. Giới hạn quyền install scripts/build runners và production secrets.
5. Có cơ chế review release, signed/provenance artifact khi phù hợp.
6. Kiểm tra artifact tại deployment theo source/digest/policy.
7. Tách quyền người build, người phê duyệt và người deploy ở mức cần thiết.
8. Duy trì khả năng rollback tới artifact đã được kiểm chứng.
9. Theo dõi upstream EOL và kế hoạch nâng runtime.
10. Loại dependency không còn cần thiết.

SBOM giúp kiểm kê và đối chiếu ảnh hưởng khi có cảnh báo, **không tự chứng minh mã nguồn an toàn**. Chữ ký artifact chứng minh các thuộc tính về nguồn và tính toàn vẹn theo mô hình khóa, không bảo đảm code không có bug.

### 26.2. Pipeline phải kiểm tra cả regression bảo mật

CI/CD nên chặn release khi một endpoint đã được harden bị mất negative authorization tests hoặc cấu hình IAM mở rộng ngoài approval. Đây là cách ngăn hệ thống tái sinh lỗi cũ sau mỗi lần deploy.

## 27. Phân quyền và trách nhiệm cho chương trình thay đổi

Một kế hoạch hardening nhiều tháng dễ mất kiểm soát nếu tất cả hạng mục đều do “team kỹ thuật” sở hữu chung.

| Vai trò | Trách nhiệm |
|---|---|
| System/Security architect | Bất biến, trust boundaries, threat model, risk register và security floors. |
| Application owner | Phân tách domain logic, authorization, API contracts, migration tests. |
| Platform/SRE | IAM, secrets, network, CI/CD, rollout, telemetry, backup/restore. |
| Data owner | Classification, sharing, retention, ownership và dữ liệu chuyển tenant. |
| Identity/IAM owner | Session/token lifecycle, issuer, service identity, revocation. |
| QA/Verification owner | Characterization tests, negative tests và evidence. |
| Product/business owner | Ưu tiên và ảnh hưởng tới người dùng, phê duyệt trade-offs nghiệp vụ. |
| Incident response | Containment, recovery, key compromise và lesson learned. |
| Risk approver | Xét ngoại lệ còn lại theo thẩm quyền, phạm vi và thời hạn. |

### 27.1. Definition of Done cho một bước

Một bước không Done chỉ vì pull request đã merge. Cần:

- Code/config đã triển khai trong phạm vi cam kết.
- Positive/negative tests đạt.
- Bất biến bảo mật được đo ở nơi thực thi.
- Không có đường bypass cũ còn hoạt động ngoài ngoại lệ được phê duyệt.
- Các metrics/audit cho kết quả mong đợi.
- Rollout/recovery có evidence.
- Quyền/credentials dư thừa đã được thu hồi khi phù hợp.
- Runbook và owner được cập nhật.
- Các rủi ro còn lại được ghi nhận.

## 28. Roadmap 90 ngày minh họa

Thời gian chỉ để **minh họa cấu trúc**, không phải cam kết thời lượng hay mức độ phù hợp cho mọi hệ thống.

| Giai đoạn | Mục tiêu chính | Deliverables | Exit gate |
|---|---|---|---|
| Tuần 1–2 | Inventory, threat model và baseline. | Asset map, critical flows, IAM inventory, negative test seed. | Hiểu các đường export/auth/tenant trọng yếu. |
| Tuần 3–4 | Containment và quick wins. | Revoke leaked keys, disable unused routes, secret redaction, rate limit. | Không còn các bypass đã được xác nhận trong phạm vi. |
| Tuần 5–6 | Identity và authorization priority endpoints. | Verified principal, resource guards, audit denial. | BOLA/cross-tenant tests đạt trong nhóm API ưu tiên. |
| Tuần 7–8 | Worker/DB/storage least privilege. | Scoped identities, job source checks, tenant filters. | Test IAM deny và forged job đạt. |
| Tuần 9–10 | Migrate API/data từng cohort. | Routing adapter, expand-migrate-contract, compatibility tests. | Canary đúng, không quyền mở rộng, dữ liệu đối soát. |
| Tuần 11 | Recovery & fault tests. | Policy/KMS outage tests, restore drill, rollback plan. | Fail secure, RTO/RPO và recovery evidence. |
| Tuần 12–13 | Consolidate và retire legacy. | Disable old routes, revoke old secrets, updated runbooks. | Không còn đường bypass/credential không có owner. |

### 28.1. Điều chỉnh theo phát hiện thực

Nếu phát hiện critical exploit trong tuần 1, không đợi tuần 3; xử lý containment ngay. Nếu migration tenant backfill có nhiều record không rõ owner, không cố đạt milestone bằng cách gán dữ liệu sai. Scope và deadline phải thích ứng với bằng chứng, còn security floor không được tùy ý hạ.

## 29. Case study: nền tảng đào tạo legacy đa tenant

### 29.1. Hiện trạng

Một ứng dụng chạy 8 năm phục vụ doanh nghiệp:

- Người dùng có role admin/teacher/learner.
- Backend dùng một database account read/write toàn bộ.
- API export chọn report_id từ request và kiểm tra is_admin.
- Worker gửi báo cáo qua email bằng signed URL TTL dài.
- Production CI/CD được vận hành bằng tài khoản người dùng cá nhân.
- Token signing key dùng chung qua nhiều môi trường.
- Log request đầy đủ để debug.
- Nhiều stored procedures sử dụng session tenant_id do client khai.
- Hệ thống có backup hằng ngày nhưng chưa drill.

Một đợt viết lại toàn bộ dự kiến kéo dài lâu; trong khi rủi ro cross-tenant và token leakage có thể tồn tại ngay hiện tại.

### 29.2. Kế hoạch giảm rủi ro theo vòng

**Vòng A — Chặn rủi ro cấp bách**

- Bỏ log raw Authorization header và signed URL; kiểm tra các sink.
- Giới hạn export endpoint hoặc bật resource authorization guard.
- Tách signing keys theo environment và lên kế hoạch rotate key.
- Kiểm tra object storage private ACL và revoke link dài hạn nếu không hợp chính sách.
- Bật alert cho export bất thường và cross-tenant deny.

**Vòng B — Thu hẹp quyền và dữ liệu**

- Report API lấy principal, tenant từ authentication context đã xác minh.
- Thay is_admin bằng permission report.export trên report thực.
- Worker đối chiếu job đã commit; hạn chế read đến dữ liệu được phép.
- Tách database roles và giới hạn các stored procedures.
- Tách quyền view/export/share; giảm fields trong output.
- Tạo download grant riêng, ngắn hạn và có data lifecycle.

**Vòng C — Tách vertical slice**

- Tạo Report Service mới qua routing adapter.
- Giữ DB tương thích trong giai đoạn đầu, có tenant-bound access.
- Dùng outbox cho job export, consumer idempotent.
- Chuyển một số tenant canary, chạy positive và negative tests.
- Vô hiệu endpoint export legacy khi đã chuyển hết traffic.
- Revoke DB/storage quyền chung không còn dùng.

**Vòng D — Củng cố và phục hồi**

- Chuyển CI/CD sang identities và artifacts có nguồn được kiểm soát.
- Bổ sung restore drill với synthetic tenants.
- Fault injection policy/KMS timeout.
- Đo audit completeness và data consistency.
- Đóng các ngoại lệ cũ có owner và deadline.

### 29.3. Ma trận kiểm thử cho case study

| Test | Legacy risk | Exit criterion |
|---|---|---|
| U42/T9 export report T12 | Missing object authorization. | Không file được tạo, có deny phù hợp. |
| Learner giả role=admin trong body | Trust client input. | Role tự khai không cấp quyền. |
| Worker nhận fake job từ producer lạ | Confused deputy. | Publish/consume bị chặn, không đọc sai dữ liệu. |
| Worker truy cập bucket tenant khác | Broad IAM. | Storage từ chối theo IAM/policy. |
| Share link đã hết hạn | Long-lived bearer token. | Từ chối theo TTL và revoke contract. |
| Policy engine timeout | Fail-open temptation. | Hoãn/từ chối export, không job trái quyền. |
| KMS unavailable | Plaintext fallback. | Không tạo output plaintext; trạng thái rõ. |
| Queue duplicate | Retry double export. | Một operation có side effect idempotent. |
| Database failover | Stale ownership/ACL. | Không xuất sai tenant, đối soát đúng. |
| Rollback API | Reopen legacy bypass. | Security floor vẫn được thực thi. |
| Restore backup | Missing tenant/key checks. | Restore có quyền và trạng thái đúng. |
| Old key after rotation | Stale trust anchor. | Verifier tuân thủ cửa sổ chấp nhận đã duyệt. |

### 29.4. Điều không nên làm

Không chuyển sang Report Service mới rồi giữ legacy export endpoint public “để phòng”. Không dùng lại key cũ vô thời hạn. Không chuyển dữ liệu tenant bằng cách mặc định unknown owner = public. Không tạo một admin credential mới cho service “tạm thời” mà không có thời hạn.

## 30. Architecture Decision Record cho từng thay đổi

~~~text
ADR ID: LEG-HARD-010
Title: Incremental hardening of legacy report export
Status: Proposed / Accepted / Superseded

Context:
  Legacy endpoint kiểm tra role chung và worker có DB quyền rộng.
  Yêu cầu giữ business workflow trong quá trình migration.

Assets:
  Tenant reports, user identities, audit evidence, storage objects.

Security invariants:
  - No cross-tenant export.
  - No export without resource authorization.
  - No worker arbitrary resource read.
  - No plaintext/key fallback.
  - No silent audit loss.

Decision:
  1. Add verified principal + tenant-bound resource lookup.
  2. Introduce resource-level report.export check.
  3. Use committed job record with scoped worker authority.
  4. Move route by cohort behind controlled adapter.
  5. Disable old route and revoke broad credential.

Alternatives:
  Full rewrite now; gateway-only authz; shared admin role.
  State why alternatives do not satisfy risk/schedule constraints.

Dependencies:
  Policy owner, data ownership mapping, IAM, queue jobs,
  negative tests and recovery plan.

Rollout:
  Shadow observation if safe -> staging -> canary -> cohorts -> full.

Acceptance:
  Authorization test matrix passes, zero unauthorized exports,
  audit coverage, acceptable business SLI and data consistency.

Rollback:
  Re-route only while preserving resource authorization;
  security floor cannot be bypassed for convenience.

Residual risks:
  Stale permissions within approved window,
  downloaded report copies not recallable.

Owners:
  Reporting, Security, Platform, Data Owner.
Review triggers:
  New tenant sharing, new export fields, new identity model,
  policy/data migration or incident.
~~~

ADR ghi **lý do và rủi ro**, không thay thế tài liệu API/config/tests thực tế. Nó giúp đội kế nhiệm biết vì sao không được bật lại quyền rộng khi thấy một vài request lỗi.

## 31. Risk register và kiểm soát blockers

| ID | Phát hiện | Nguy cơ | Owner | Hành động | Release gate |
|---|---|---|---|---|---|
| R1 | Cross-tenant report read | Lộ dữ liệu nhiều khách hàng. | API/Data | Resource authz + tenant filters. | Block cho tới khi negative test PASS. |
| R2 | Shared storage admin key | Blast radius rất lớn. | Platform | Scoped IAM + revoke key cũ. | Không cấp quyền admin cho worker thường. |
| R3 | Logs chứa bearer secrets | Token leakage. | Observability | Redact/rotate và kiểm tra sinks. | Không có secret mới đi vào logs. |
| R4 | Policy timeout => allow | Fail-open. | Security/App | Fail secure, retry/hoãn. | Fault test PASS. |
| R5 | Schema migration không rollback | Integrity/availability. | Data | Expand–migrate–contract, reconciliation. | Backup/roll-forward plan có test. |
| R6 | Export duplicate processing | Data leakage/cost. | Reporting | Idempotency + outbox. | Duplicate delivery test PASS. |
| R7 | Backup restore chưa test | Không chắc recoverability. | SRE/Data | Restore drill cô lập. | RTO/RPO/security evidence đầy đủ. |
| R8 | Legacy route còn public | Bypass policy mới. | Platform/App | Route inventory + disable. | Không còn đường bypass. |

### 31.1. Kiểm soát ngoại lệ

Một ngoại lệ có thể chỉ được xem xét bởi người có thẩm quyền, với phạm vi, thời hạn, lý do và biện pháp tạm. Không được biến một blocker như cross-tenant data leak thành “accepted” chỉ vì sprint sắp kết thúc mà không có quy trình risk acceptance phù hợp.

## 32. Những anti-patterns thường gặp

**“Đợi viết lại toàn bộ mới harden.”** Lỗ hổng cấp bách vẫn tồn tại trong nhiều tháng.

**“Chỉ patch dependency là đủ.”** Dependency update không tự sửa authorization, IAM hoặc data sharing.

**“Chỉ cần thêm gateway auth.”** Legacy internal/worker/direct storage vẫn có thể bypass policy nghiệp vụ.

**“Role admin ở đâu cũng giống nhau.”** Admin tenant khác admin toàn platform; resource authorization vẫn cần.

**“Shadow mode nghĩa là đã bảo vệ.”** Shadow chỉ quan sát, không chặn hành động trái quyền.

**“Canary không có 5xx nên an toàn.”** Unauthorized access có thể trả 200; cần negative probes.

**“Tắt policy khi dependency lỗi để giữ availability.”** Fail open phá security floor.

**“Dùng credential root cho migration nhanh.”** Tạo quyền rất rộng và khó audit; cần JIT và scope khi khả thi.

**“Rollback là quay về bản cũ bằng mọi giá.”** Bản cũ có thể chứa lỗ hổng nghiêm trọng đã được sửa.

**“Dữ liệu không rõ tenant thì cho public.”** Biến unknown thành lộ dữ liệu.

**“Queue nói authorized=true thì worker tin.”** Worker phải kiểm tra nguồn và scope job thực.

**“Mọi API đã có unit test.”** Unit tests không thay negative cross-tenant/IAM tests.

**“Backup có là sẽ restore được.”** Chưa thử restore, key, policy và data integrity là chưa có bằng chứng.

**“Mã hóa dữ liệu là xong.”** Service có quyền decrypt quá rộng vẫn có thể lạm dụng.

**“Tăng logging bằng ghi mọi payload.”** Có thể làm lộ secrets, dữ liệu học viên và signed URLs.

**“Thêm nhiều feature flags là kiểm soát.”** Flag bỏ auth hoặc tenant filter có thể trở thành backdoor.

**“Đã xong khi PR merge.”** Hardening cần rollout, kiểm chứng, revoke và retire đường cũ.

## 33. Checklist lập kế hoạch hardening từng bước

- [ ] Có danh sách tài sản và bất biến bảo mật quan trọng.
- [ ] Có bản đồ trust boundaries và data flows kể cả admin, batch, queue, storage, vendors.
- [ ] Inventory service accounts, IAM, secrets, tokens, keys và privileged routes.
- [ ] Phân loại phát hiện theo rủi ro, exploitability, blast radius và change risk.
- [ ] Có containment cho nguy cơ cấp bách không thể đợi migration.
- [ ] Mỗi backlog item có owner, prerequisites, acceptance tests, rollout và recovery.
- [ ] Không giữ quyền client/worker/admin rộng hơn nhiệm vụ cần thiết.
- [ ] Principal được xác minh; tenant/role không lấy từ client tự khai.
- [ ] Authorization được kiểm tra theo action/resource/tenant ở mọi đường cần bảo vệ.
- [ ] Lộ trình có kiểm soát thay credential và loại trust anchors cũ đúng hạn.
- [ ] Dữ liệu chia sẻ/export đã được phân loại, giới hạn fields, recipients và retention.
- [ ] Database migration có data mapping, checkpoint, reconciliation và handling unknown owner.
- [ ] Có kế hoạch API/event compatibility và xóa đường legacy.
- [ ] Worker có job scope, source verification, idempotency và quyền storage hẹp.
- [ ] Mọi chế độ suy giảm giữ fail secure, không plaintext key fallback.
- [ ] Mỗi security flag và policy config có owner, approval và audit.
- [ ] Canary đo cả business correctness và negative security invariants.
- [ ] Rollback không khôi phục lỗ hổng hoặc credential đã bị thu hồi.
- [ ] Nếu thay đổi không rollback được, đã có roll-forward/recovery plan.
- [ ] CI/CD kiểm tra dependency, artifact, chính sách và regression tests.
- [ ] Có monitoring audit, deny rates, IAM denies, missing sources và legacy traffic.
- [ ] Restore drill có chứng cứ RTO/RPO, tenant integrity và quyền sau restore.
- [ ] Có release blocker cho cross-tenant access, auth bypass, secret leakage và fail open.
- [ ] Có risk register, owner, thời hạn và quy trình phê duyệt ngoại lệ.
- [ ] Có cơ chế review lại khi thêm tenant-sharing, vendor hoặc thay đổi identity model.
- [ ] Definition of Done yêu cầu xóa đường cũ và thu hồi quyền dư thừa khi thích hợp.

## 34. Bài tập thực hành

**Bối cảnh:** Một ứng dụng legacy quản lý khóa học, tiến độ và báo cáo. Hệ thống có ba tenant T9, T12, T15. API quản trị dùng role=admin để export, database account có quyền read_all, token ký bằng một khóa cũ; các job qua queue chứa tenant_id và authorized=true. UI còn một route tải báo cáo cũ không qua gateway mới. Cơ sở dữ liệu chưa có tenant_id ở một số bảng, và backup chưa được restore thử.

Giới hạn nghiệp vụ:

- Không được tạm dừng toàn bộ nền tảng trong khi hardening.
- Phải duy trì hành vi hợp lệ của học viên và giảng viên.
- Không được để lộ dữ liệu tenant khác.
- Có thể deploy theo cohort hoặc feature flag.
- Có nhóm QA và SRE hỗ trợ kiểm thử.

### 34.1. Câu hỏi

1. Nêu ít nhất tám phát hiện bảo mật và nhóm theo confidentiality, integrity, availability, accountability.
2. Chọn ba bất biến bắt buộc phải giữ trong quá trình refactor.
3. Ưu tiên các hạng mục theo rủi ro và giải thích vì sao.
4. Đề xuất quick wins trước khi làm migration database.
5. Dựng sơ đồ trust boundaries của luồng export và các đường bypass.
6. Làm sao kiểm kê quyền read_all mà không làm lộ production secret?
7. Thiết kế cơ chế principal/tenant đã xác minh thay user-controlled role/tenant.
8. Viết kế hoạch tách API export với compatibility và retirement của legacy route.
9. Xây dựng hướng xử lý các record cũ chưa xác định tenant.
10. Đề xuất cách giảm quyền export-worker và xác minh job nguồn.
11. Xác định chính sách khi role user bị revoke trong lúc job chờ.
12. Làm sao chuyển signing key mà vẫn xử lý clients cũ có kiểm soát?
13. Thiết kế bốn negative security tests và hai failure tests.
14. Rollback nào bị cấm vì sẽ khôi phục lỗ hổng?
15. Đề xuất SLO/metrics, bước rollout và release gates.
16. Lập risk register gồm owner, deadline và evidence.
17. Nếu không có chứng cứ backfill đúng tenant, nên tiếp tục release hay dừng phạm vi liên quan?
18. Đề xuất một roadmap theo ba hoặc bốn vòng, không cần đoán thời gian dự án thật.

### 34.2. Gợi ý lời giải

- Ưu tiên chặn cross-tenant export, bỏ trust vào tenant/role tự khai và ngăn secret leakage.
- Có thể đặt guard tạm ở legacy route rồi xây policy resource-scoped bền vững.
- Dùng data mapping có bằng chứng; record unknown owner được cách ly, không public.
- Đổi service identity, hạn chế storage/DB IAM và kiểm tra thực với quyền worker.
- Thêm outbox/idempotent consumer nếu luồng queue có dual-write và duplicate risk.
- Đảm bảo mọi rollback giữ security floor; route cũ không được trở thành backdoor.
- Thử policy/KMS timeout, queue duplicate và restore backup với dữ liệu giả.
- Đo unauthorized outcomes, behavior hợp lệ, audit coverage và data integrity.
- Dừng rollout phạm vi có dữ liệu ownership không rõ cho đến khi xác minh và có kế hoạch xử lý.

## 35. Ghi nhớ

Lập kế hoạch hardening từng bước trong legacy refactoring là **chuyển rủi ro bảo mật thành một chuỗi thay đổi nhỏ có thứ tự, có bằng chứng và có khả năng phục hồi**. Không cần chờ một bản viết lại hoàn hảo mới có thể giảm quyền, bảo vệ credentials, chặn truy cập sai tenant hoặc loại logging chứa secrets.

Bắt đầu bằng tài sản, bất biến và ranh giới tin cậy. Ưu tiên rủi ro thật, cô lập điểm cấp bách, bổ sung negative tests, triển khai least privilege và secure defaults. Khi refactor, dùng contract rõ, expand–migrate–contract, rollout theo cohort, quan sát hệ quả và loại bỏ đường cũ. Sau mỗi bước, phải chứng minh hệ thống **ít dễ bị khai thác hơn hoặc có blast radius nhỏ hơn**, không chỉ “code đã sạch hơn”.

Đặc biệt, **rollback là một quyết định bảo mật**: không được khôi phục một lỗ hổng đã biết chỉ vì muốn tăng availability. Hãy hỏi khi lập kế hoạch: **“Bước này giảm rủi ro nào, bằng chứng nào xác nhận, có thể gây rủi ro mới ở đâu, và khi lỗi ta phục hồi ra sao mà không hạ mức bảo vệ tối thiểu?”** Đó là nền tảng của một chương trình hardening thực tế, liên tục và kiểm chứng được.
