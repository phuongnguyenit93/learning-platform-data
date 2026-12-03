# Viết Security Design Decision Record: Thực hành ghi lại một quyết định kiến trúc an toàn, có thể kiểm chứng

## 1. Mở đầu: Vì sao một quyết định bảo mật cần được ghi lại?

Hãy tưởng tượng một nhóm phát triển sản phẩm SaaS chuẩn bị mở chức năng **xuất dữ liệu khách hàng theo tenant**. Một kỹ sư đề xuất xác thực tại API gateway; một kỹ sư khác muốn kiểm tra quyền ngay tại worker tạo file; nhóm vận hành lo ngại policy service lỗi sẽ làm export gián đoạn; nhóm dữ liệu muốn cấp quyền đọc rộng để giảm độ phức tạp truy vấn.

Trong buổi họp, nhóm thống nhất “dùng authorization và logging”. Sáu tháng sau, một incident xảy ra: một export job vẫn hoàn tất dù người yêu cầu đã bị thu hồi quyền; file có thể tải bằng URL ký quá lâu. Người trực sự cố không biết nhóm từng đánh giá các phương án gì, đã chấp nhận rủi ro nào, tại sao không tái kiểm tra quyền khi worker chạy, và bằng chứng nào chứng minh thiết kế ban đầu an toàn.

**Security Design Decision Record (SDDR)** là bản ghi một quyết định thiết kế có tác động đến an ninh: mô tả **vấn đề, phạm vi, tài sản, giả định, ranh giới tin cậy, nguy cơ, các phương án, quyết định, lý do, rủi ro còn lại, người chịu trách nhiệm và cách kiểm chứng**. Nó tạo lịch sử để kỹ sư mới, reviewer, Security và SRE biết không chỉ *đã chọn gì* mà còn *vì sao*, *giới hạn nào* và *khi nào phải xem lại*.

SDDR không thay thế bản thiết kế chi tiết, threat model, ADR, test plan hoặc tài liệu vận hành. Nó **liên kết** các tài liệu ấy tại thời điểm ra quyết định và đưa ra tiêu chí để kiểm tra quyết định có được triển khai đúng không.

Trong module **Secure Design Principles**, bài thực hành tổng hợp này áp dụng **least privilege, secure by default, defense in depth, fail secure, phân định trust boundaries, giảm attack surface và review trước triển khai**. Ngôn ngữ thực hiện là tiếng Việt; thuật ngữ tiếng Anh được giữ khi cần để nối với code, kiến trúc và công cụ.

### Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt Security Design Decision Record với tài liệu yêu cầu, ADR chung và báo cáo sự cố.
2. Xác định **decision boundary**: điều gì phải quyết định, điều gì ngoài phạm vi, ai có quyền phê duyệt.
3. Viết mục tiêu bảo mật dưới dạng **security invariants** có test được.
4. Phác thảo trust boundaries, tài sản, đối thủ, luồng dữ liệu và threat scenarios thực tế.
5. So sánh phương án trên cùng tiêu chí, ghi rõ trade-off và lý do loại bỏ.
6. Xử lý rủi ro còn lại, ngoại lệ, quyền phê duyệt, thời hạn và trigger review lại.
7. Liên kết quyết định với **verification evidence, rollout gates, rollback và recovery**.
8. Tự viết một SDDR hoàn chỉnh và đánh giá nó bằng checklist, rubric và tình huống thay đổi.

## 2. Sản phẩm đầu ra của bài thực hành

Trong một phiên thực hành, học viên cần tạo ra:

| Sản phẩm | Để trả lời câu hỏi | Điều kiện đạt |
| --- | --- | --- |
| Một SDDR có ID, trạng thái, owner, ngày | Ai chịu trách nhiệm và phiên bản nào có hiệu lực? | Metadata đủ và không mâu thuẫn |
| Context, phạm vi và giả định | Quyết định giải quyết vấn đề gì? | In-scope/out-of-scope rõ |
| Sơ đồ data flow + trust boundaries | Dữ liệu đi đâu và đổi miền tin cậy khi nào? | Đủ các đường đọc, ghi, queue, storage |
| Threat/control mapping | Kịch bản tấn công nào cần ngăn? | Tài sản, threat, control, test nối được |
| Ít nhất ba alternatives | Vì sao phương án được chọn tốt hơn? | So sánh công bằng cùng tiêu chí |
| Quyết định cụ thể | Triển khai ở lớp nào, hành vi khi lỗi ra sao? | Có enforcement points và security invariants |
| Risk/exception register | Rủi ro nào vẫn còn? | Severity, owner, hạn xử lý, approval hợp lệ |
| Verification plan | Làm sao biết thiết kế có hiệu lực? | Positive/negative/fault tests và evidence |
| Rollout, fallback, rollback, recovery | Cần làm gì khi thay đổi thất bại? | Không phá bất biến bảo mật |
| Review/approval và review triggers | Ai chấp thuận và khi nào phải xét lại? | Decision lifecycle có thể quản lý |

**Quy tắc chính:** một SDDR được viết đẹp nhưng không xác minh được bằng test hoặc không có người chịu trách nhiệm **chưa đạt**. Một record được phê duyệt cũng không tự chứng minh implementation đã an toàn.

## 3. Phân biệt SDDR, ADR, threat model và security assessment

| Tài liệu | Mục tiêu chính | Đầu ra đặc trưng | Quan hệ với SDDR |
| --- | --- | --- | --- |
| Product requirement | Nêu hành vi và nhu cầu người dùng | Use case, acceptance criteria | Cung cấp bối cảnh và giá trị cần bảo vệ |
| Architecture Decision Record (ADR) | Ghi quyết định kiến trúc và trade-off | Context, options, decision, consequences | SDDR có thể là ADR chuyên sâu về bảo mật |
| Threat model | Phân tích tài sản, tác nhân, đường tấn công | Data flow, threats, assumptions | Là bằng chứng đầu vào cho quyết định |
| Security Design Decision Record | Ghi một lựa chọn an ninh và điều kiện kiểm chứng | Phương án, bất biến, residual risk, release gates | Là nguồn quyết định có lịch sử |
| Security review finding | Ghi một lỗ hổng/thiếu sót được tìm thấy | Severity, evidence, owner, remediation | Có thể buộc sửa hoặc thay quyết định |
| Implementation spec | Định nghĩa interface/config/code chi tiết | API schemas, policies, migration steps | Hiện thực quyết định đã được chấp thuận |
| Verification/test plan | Chứng minh thuộc tính bảo mật | Assertions, test cases, evidence | Xác nhận các điều kiện trong SDDR |
| Incident postmortem | Học từ sự cố thực tế | Timeline, impact, root cause, actions | Có thể kích hoạt SDDR mới/superseded |

Ví dụ SDDR không nên chứa hàng nghìn dòng code của policy engine. Thay vào đó, nó ghi **control objective**, **enforcement boundary**, contract, tiêu chí thành công và tham chiếu bản thiết kế/kiểm thử đã được kiểm soát phiên bản.

## 4. Khi nào nên tạo một SDDR?

Không phải mọi thay đổi CSS hay refactor nhỏ cần một record. SDDR đặc biệt hữu ích khi lựa chọn:

- Thay đổi cách xác thực, cấp quyền hoặc truyền danh tính qua service boundaries.
- Thay đổi public/private classification, quyền export, truy cập cross-tenant.
- Đưa dữ liệu nhạy cảm đến vendor, vùng mới, backup, analytics hoặc AI service.
- Chọn cách lưu secret, mã hóa, dùng KMS/HSM, rotate hoặc khôi phục khóa.
- Thêm cache, job, queue, webhook, gRPC hoặc đường truy cập bỏ qua gateway.
- Chọn fail open/fail closed, độ mới của policy, cache decision, timeout/fallback.
- Thêm chức năng quản trị, break-glass, privileged operations hoặc support tooling.
- Quyết định logging/audit bắt buộc, retention, dữ liệu phải xóa và DR path.
- Đánh đổi giữa SLO/availability với một kiểm soát bảo mật.
- Chấp thuận ngoại lệ có rủi ro cao hoặc thay một control bằng compensating control.

### Chia nhỏ decision boundary

**Quá rộng:** “Thiết kế bảo mật cho toàn bộ hệ thống SaaS” — không thể so sánh phương án hoặc biết quyết định cụ thể nào thay đổi.

**Có thể quyết định:** “Tại đâu và khi nào kiểm tra object-level authorization cho export job đã xếp hàng trong hệ thống đa tenant?”.

Nếu nhiều quyết định độc lập như lưu khóa, tenant isolation và data deletion được gộp vào một record, việc review và supersede sẽ khó. Có thể tạo nhiều record liên kết bằng ID; **trong bài thực hành này, chỉ viết một record chính** để có thể học trọn vẹn.

## 5. Bài toán xuyên suốt: Export hóa đơn của Northstar Ledger

Ta sẽ sử dụng hệ thống giả định **Northstar Ledger**, một SaaS quản lý hóa đơn cho nhiều tenant. Mỗi tenant có người dùng ở các vai trò Viewer, Accountant, Export Manager và Tenant Admin. Hóa đơn chứa PII, chi tiết thanh toán và thông tin đối tác. Một người dùng có thể có quyền xem một nhóm hóa đơn nhưng không nhất thiết được xuất hàng loạt.

### Nhu cầu kinh doanh

Doanh nghiệp muốn tạo báo cáo xuất hóa đơn thành file CSV để đối soát. Export có thể mất hàng chục giây hoặc vài phút nên phải chạy qua queue và background worker. Quyền người dùng có thể thay đổi **sau khi job được chấp nhận và trước khi worker tạo hoặc trả file**.

### Các câu hỏi tranh luận

1. Kiểm tra quyền khi API nhận job có đủ không?
2. Có nên truyền tenantId, role và danh sách invoice IDs trực tiếp trong queue message?
3. Worker có được dùng service account đọc mọi tenant để tăng tốc?
4. Nếu Policy Service timeout, cho phép export theo quyền cũ trong cache hay trả lỗi?
5. Khi quyền của người yêu cầu bị thu hồi giữa lúc xử lý, có được xuất tiếp?
6. File đã tạo có được phép tải sau khi grant bị thu hồi?
7. Audit cần ghi những trạng thái gì và có được bỏ audit khi collector lỗi?
8. Khi rollout policy mới gây chặn nhầm, rollback theo cách nào không mở quyền?

**Decision question cho SDDR mẫu:** *Chúng ta sẽ thiết kế điểm kiểm tra quyền, scope dữ liệu và kiểm soát file như thế nào để export bất đồng bộ không thể vượt quyền hoặc đọc chéo tenant, kể cả khi dependency lỗi hoặc quyền bị thay đổi?*

## 6. Tài sản, phân loại dữ liệu và trách nhiệm

| Tài sản | Độ nhạy | Người chịu trách nhiệm | Hậu quả nếu lộ/sai |
| --- | --- | --- | --- |
| Invoice records | Confidential, có dữ liệu cá nhân | Data Platform/Billing | Lộ tài chính và dữ liệu nhiều tenant |
| Membership/roles/grants | Security-critical | Identity Platform | Quyền trái phép và chuyển tenant |
| Export job intent | Security-sensitive metadata | Billing Platform | Thay scope/owner, tạo job giả |
| Queue message | Untrusted until verified | Platform/Billing | Replay, forged tenantId, injection |
| Export artifact | Confidential, bản sao tập trung | Billing/Data Platform | Exfiltration diện rộng |
| Pre-signed URL/capability | Bearer capability | File Access Service | Tải file không qua policy nếu bị lộ |
| Policy decision/version | Security-critical | Security/Identity | Fail open, stale grant, policy drift |
| Audit events | Evidence-sensitive | Security Platform | Không điều tra được thao tác export |
| Backup/DR snapshot | Confidential, long-lived | Platform/SRE | Dữ liệu đã xóa sống lại, quyền cũ |

### Principal và các ranh giới chính

- **End user:** user đã đăng nhập, có role và grant *trong từng tenant*.
- **API workload:** xác thực request, nhận intent và gọi authorization.
- **Export worker:** xử lý job, không tự đồng nhất service identity với quyền của user.
- **Policy decision service:** có nguồn dữ liệu grant đáng tin.
- **Database:** lưu job, invoice và kết quả; có scoped roles và transaction.
- **Queue/broker:** vận chuyển job IDs; không tự là nơi cấp quyền.
- **Object storage:** chứa file private, áp scope/retention và khả năng tải.
- **Audit pipeline:** lưu các sự kiện quan trọng với provenance và quyền riêng.

## 7. Data-flow và trust-boundary diagram

~~~mermaid
flowchart TD
    U["Tenant user"] --> GW["API gateway + validated identity"]
    GW --> A["Export API / PEP"]
    A --> PDP["Policy decision service"]
    A --> J[("Job DB + transactional outbox")]
    J --> Broker["Queue / untrusted delivery"]
    Broker --> W["Export worker"]
    W --> J
    W --> PDP
    W --> Repo["Tenant-scoped data access"]
    Repo --> DB[("Invoices DB")]
    W --> Store[("Private object storage")]
    U --> D["Download API / PEP"]
    D --> PDP
    D --> Store
    A --> Audit["Protected audit pipeline"]
    W --> Audit
    D --> Audit
~~~

### Nhận diện ranh giới

| Biên | Dữ liệu đi qua | Cần xác minh |
| --- | --- | --- |
| User → Gateway | Token, tenant, filters | Chữ ký, issuer, audience, expiry; input chưa tin |
| Gateway → API | Principal/claims | Peer identity, không chấp nhận internal headers giả |
| API → PDP | Actor/action/resource/context | Membership và quyền export hiện hành |
| API → Job DB | Job intent và scope | Bind tenant/actor/server-owned fields và commit |
| DB → Broker → Worker | Job ID, retry event | Nguồn, idempotency, job record, deadline |
| Worker → PDP/Repo | Actor + tenant + classification | Reauthorization, scoped reads và DB role |
| Worker → Storage | File và metadata | Private bucket, encryption, TTL, owner/job binding |
| Download API → Storage | File identity/capability | Check quyền hiện hành và phạm vi file |
| Mọi thành phần → Audit | Event metadata | Schema, redaction, durability, integrity |

**Điểm mấu chốt:** queue message và file key không phải bằng chứng quyền. Gateway không bao phủ các job được xử lý về sau; worker cần cơ chế kiểm tra riêng.

## 8. Viết security invariants: chuyển khẩu hiệu thành mệnh đề có thể test

Một câu “phải có phân quyền” không đủ làm tiêu chí phê duyệt. Security invariant là điều **phải luôn đúng** cho một hành vi đã được định nghĩa, kể cả khi hệ thống lỗi.

### Danh sách cho case study

| ID | Invariant | Phép kiểm chứng gợi ý |
| --- | --- | --- |
| INV-01 | Actor tenant A không export invoices của tenant B | Cross-tenant negative E2E |
| INV-02 | Chỉ principal có grant export hiện hành được tạo job | API authz denied/permit tests |
| INV-03 | Worker không tin tenant/role trong broker payload | Forged message/injected tenant test |
| INV-04 | Job chưa được xử lý phải bị chặn nếu quyền đã revoke | Revoke-after-queue fault test |
| INV-05 | Worker không xuất fields ngoài export schema được duyệt | Schema/PII redaction tests |
| INV-06 | Policy unavailable/invalid không trở thành PERMIT | PDP timeout/malformed test |
| INV-07 | File chỉ được tải bởi actor còn quyền ở thời điểm cấp quyền tải | Download after revocation test |
| INV-08 | Worker role không thể query bảng của tenant khác qua đường quyền rộng | DB grants/RLS negative test |
| INV-09 | Job retry không tạo artifact mới không kiểm soát | Idempotency/duplicate event test |
| INV-10 | Audit xuất file phản ánh requested, accepted, denied, completed, downloaded | Commit/outbox/collector fault test |
| INV-11 | Restore/replay không hồi sinh quyền/file đã thu hồi hoặc dữ liệu đã xóa | Isolated recovery drill |
| INV-12 | Không có secret hoặc plaintext invoice trong operational logs ngoài mục đích được duyệt | Log/trace scan bằng dữ liệu thử |

Trong SDDR, một invariant nên kèm **owner, enforcement point và acceptance evidence**. Nếu chưa biết cách test, phải ghi là khoảng trống cần giải quyết, không mặc định pass.

## 9. Threat scenarios và cách viết một giả định có thể kiểm tra

Giả định kẻ tấn công là một người dùng hợp lệ ở tenant A, có quyền xem hóa đơn của chính tenant mình nhưng **không có quyền export**, hoặc là một workload bị compromise có thể đưa message vào queue.

| Threat ID | Scenario | Tác động | Biện pháp thiết kế |
| --- | --- | --- | --- |
| T-01 | BOLA: thay tenantId/invoiceIds khi tạo job | Lộ dữ liệu tenant B | Server-bound job scope + PDP + scoped query |
| T-02 | Broken function-level authz: Viewer gọi export trực tiếp | Exfiltration | Explicit export action, deny default |
| T-03 | Forged queue message chứa tenantRef giả | Worker chạy quyền rộng | Worker load authoritative job; validate producer |
| T-04 | Grant bị revoke sau khi job đã queue | Quyền đã hết nhưng export vẫn chạy | Recheck at execution và download |
| T-05 | PDP timeout và fallback allow | Tự mở quyền khi outage | Fail secure + unavailable response |
| T-06 | Presigned URL sống quá lâu | Tải file sau revoke hoặc bị chia sẻ | Short TTL, protected delivery, revocation strategy |
| T-07 | Worker có DB wildcard | Một lỗ hổng worker ảnh hưởng nhiều tenant | Least-privilege DB role, scoped access |
| T-08 | Audit collector lỗi khi file đã tạo | Mất chứng cứ exfiltration | Durable audit contract/outbox |
| T-09 | Log chứa body/file URL/token | Lộ bản sao dữ liệu và capability | Allowlists/redaction/no-store |
| T-10 | Restore backup cũ | Role revoked và artifacts đã xóa quay lại | Replay revocations/deletions + recovery gate |

### Viết giả định rõ ràng

**Giả định có thể test:** “Mỗi export job được lưu bền với tenantRef và actorRef do backend xác minh; broker chỉ gửi jobId; worker không thực thi nếu không tải được record đó”.

**Giả định yếu:** “Internal queue đáng tin nên worker không cần kiểm tra”.

Nếu một giả định trở nên sai vì thay queue provider, thêm consumer hoặc đổi trust model, SDDR phải được review lại.

## 10. Xác định tiêu chí đánh giá trước khi so sánh phương án

Để tránh chọn phương án theo sở thích, hãy xác định tiêu chí có trọng số hoặc hard gate **trước khi** xem kết quả:

| Tiêu chí | Câu hỏi đánh giá | Loại |
| --- | --- | --- |
| Tenant isolation | Có thể đọc chéo tenant không? | Bắt buộc |
| Default deny | Không có grant, policy lỗi hoặc không rõ có thực thi không? | Bắt buộc |
| Revocation freshness | Quyền bị thu hồi có được áp vào job chưa xử lý/tải không? | Bắt buộc theo threat model |
| Audit integrity | Có chứng cứ về commit, completion, download? | Bắt buộc với sự kiện nhạy cảm |
| Least privilege | Workload compromise có blast radius nào? | Rủi ro |
| Reliability | Retry, duplicate, queue delay và timeout xử lý đúng không? | Rủi ro/vận hành |
| Complexity | Bao nhiêu policy points và cơ chế phải duy trì? | Trade-off |
| Latency/throughput | Có đáp ứng nhu cầu kinh doanh thực tế không? | Trade-off |
| Migration | Có thể triển khai từng bước không? | Trade-off |
| Observability | Có thể chứng minh bất biến và phát hiện drift? | Bắt buộc theo mục tiêu |

Một phương án bị fail ở hard gate **không được cứu** bằng điểm cộng ở performance hoặc cost. Điểm số tổng chỉ hỗ trợ quyết định sau khi tất cả điều kiện không thể thương lượng đã được xét.

## 11. Ba phương án thiết kế cần cân nhắc

### Phương án A — Chỉ kiểm tra quyền khi API nhận job

API kiểm quyền lúc POST /exports và ghi job với tenantId. Worker tin job record, tạo file bằng service account đọc rộng. Download dùng link đã cấp mà không tái kiểm tra.

**Lợi ích:** đơn giản, throughput cao, ít call Policy Service.

**Lỗi nghiêm trọng:** quyền có thể bị revoke sau khi enqueue; worker có quyền rộng, download không phản ánh quyền hiện hành. Nếu INV-04 và INV-07 là hard gates, phương án này không đạt.

### Phương án B — Kiểm quyền lúc tạo job, lúc thực thi và lúc tải

API xác minh grant và tạo job bền với actor/tenant/scope. Worker chỉ dùng job ID, tải record gốc, kiểm lại chính sách, đọc dữ liệu qua scope tenant. File riêng tư; download API kiểm quyền trước khi phát capability ngắn hạn hoặc proxy file.

**Lợi ích:** giảm cửa sổ stale grant, tenant isolation xuyên các tầng, tách permission theo action, có điểm gắn audit.

**Đánh đổi:** thêm policy calls, state transitions, hỗ trợ revoke trong giai đoạn file đã tạo và xử lý policy outage.

### Phương án C — Dùng delegated short-lived export capability

API cấp capability được ký, gắn tenant, actor, action, scope, expiry; worker kiểm chứng capability và phục vụ trong giới hạn. Có thể kết hợp kiểm quyền hiện hành tại các điểm rủi ro.

**Lợi ích:** giảm phụ thuộc vào PDP trực tiếp khi worker chạy; quyết định theo scope có thể kiểm chứng.

**Đánh đổi:** revoke trước expiry phức tạp, quản lý signing keys và replay/clock skew; capability không được hiểu là quyền bất biến nếu chính sách yêu cầu thu hồi ngay.

Phương án C **không tự xấu**. Nó có thể phù hợp khi task đã được chấp nhận như một nghĩa vụ độc lập, nhưng yêu cầu tình huống đang xét là **thu hồi grant phải ảnh hưởng job chưa hoàn tất**. Nếu capability không có kiểm tra revocation, nó không thỏa.

## 12. Bảng so sánh và quyết định sơ bộ

| Tiêu chí | A: Check at enqueue | B: Recheck at execute/download | C: Delegated capability |
| --- | --- | --- | --- |
| Tenant isolation | Phụ thuộc worker đọc scope đúng; thiết kế hiện tại yếu | Có PEP + scoped repository/DB role | Có scope ở capability nhưng cần bảo vệ consumption |
| Immediate revocation | Không | Có thể thiết kế đạt với trạng thái/grant hiện hành | Không bảo đảm nếu token vẫn hiệu lực |
| Policy unavailable | Có nguy cơ thực thi job đã cấp trước | Không chạy hành động nhạy cảm khi thiếu quyết định | Có thể hoạt động theo token còn hạn; phải review freshness |
| Least privilege | Worker role quá rộng | Worker role được giới hạn | Phụ thuộc capability + backing workload IAM |
| Audit | Dễ ghi request, yếu ở execution/download | Đầy đủ decision/outcome points | Cần bổ sung evidence ở mọi lần consume |
| Operational complexity | Thấp | Trung bình | Trung bình/cao |
| Latency và throughput | Tốt nhất về số PDP calls | Chi phí nhiều PDP calls | Ít online PDP calls |
| Đạt hard gates hiện tại | **Không** | **Có, nếu test pass** | **Chưa, thiếu revocation guarantee** |

**Quyết định sơ bộ:** chọn **B**, kết hợp database scope, job state machine, idempotency, private storage, audit bền và release gates.

Đây là lựa chọn **cho yêu cầu và giả định của Northstar Ledger**, không phải luật chung cho mọi hệ thống. Record phải nêu rõ điều kiện nào khiến lựa chọn này cần xem xét lại.

## 13. SDDR mẫu hoàn chỉnh — Header, trạng thái và phạm vi

Các mục 13–29 hợp thành **một SDDR mẫu xuyên suốt**. Khi sử dụng thật, có thể đặt chúng vào một record riêng được quản lý phiên bản; ở đây ta chia theo từng khối để giải thích cách viết.

~~~yaml
id: "SDDR-EXPORT-008"
title: "Current authorization for asynchronous invoice exports"
system: "Northstar Ledger — illustrative"
status: "PROPOSED"
authors:
  - "Billing Platform — technical owner"
decision_owner: "Billing Engineering Lead"
security_reviewer: "Security Architecture"
business_risk_owner: "Data Product Owner"
reviewers:
  - "Identity Platform"
  - "Platform SRE"
  - "Privacy/Data Governance"
created_at: "2026-12-03"
last_reviewed_at: null
target_release: "export-v2"
scope:
  - "Export API, job state, worker, invoice read, file delivery, audit"
  - "Production and disaster-recovery execution paths"
out_of_scope:
  - "Redesign of the global Identity Provider"
  - "Choice of CSV data-format library"
links:
  threat_model: "THREAT-EXPORT-V2"
  api_contract: "EXPORT-API-V2"
  verification_plan: "TEST-EXPORT-SECURITY"
supersedes: null
superseded_by: null
~~~

**Quan trọng:** những nhóm, ID, ngày, version đều là ví dụ. Status **PROPOSED** phản ánh một bài tập chưa được người thật phê duyệt, không phải khẳng định hệ thống đang triển khai phương án này.

### Trường metadata không nên thiếu

| Trường | Tại sao quan trọng |
| --- | --- |
| ID và tiêu đề định hướng hành động | Dễ truy vết, liên kết, tìm và thay thế |
| Status với semantics rõ | Phân biệt DRAFT, PROPOSED, ACCEPTED, REJECTED, SUPERSEDED |
| Decision owner | Chịu trách nhiệm lựa chọn và triển khai |
| Security reviewer | Đánh giá các security invariants và threat coverage |
| Risk owner | Có thẩm quyền chấp nhận rủi ro theo quy trình |
| Scope, môi trường và phiên bản | Không áp kết luận vượt phạm vi đã review |
| Decision date và history | Xác định giả định còn hiệu lực |
| Supersedes/superseded_by | Giữ lịch sử, không ghi đè lập luận cũ |
| Evidence links | Gắn test và kết quả runtime có thể kiểm chứng |

Đừng coi record là được duyệt chỉ vì trong metadata có một tên reviewer. SDDR cần trạng thái phê duyệt và bằng chứng quyết định từ đúng người có thẩm quyền.

## 14. SDDR mẫu — Context và vấn đề cần quyết định

**Context.** Job export chạy bất đồng bộ vì đọc nhiều hóa đơn và tạo file có thể mất nhiều thời gian. User có thể bị thu hồi grant trong khi job chờ. API và worker có workload identities khác nhau; broker dùng at-least-once delivery. Export artifact chứa dữ liệu confidential được lưu tạm trong object storage.

**Problem.** Thiết kế hiện tại chỉ kiểm quyền khi API nhận request, worker dùng role đọc database quá rộng và file có thể tải bằng URL sống lâu. Cách này không chứng minh được INV-01, INV-04, INV-07, INV-08 khi grant bị revoke, queue chậm hoặc message bị giả.

**Decision needed.** Xác định **điểm thực thi authorization, authoritative data sources, revocation semantics, data scope, download enforcement và failure contract** cho cả vòng đời export job.

**Business drivers.**

- Người dùng có quyền hợp lệ phải xuất được dữ liệu trong giới hạn dịch vụ.
- Không giữ HTTP connection mở suốt quá trình tạo file.
- Không có dữ liệu tenant khác hoặc field ngoài quyền xuất trong CSV.
- Khi policy unavailable, có thể từ chối tạm thời thay vì xuất dữ liệu trái quyền.
- Có chứng cứ điều tra ai yêu cầu, thực thi, tải hoặc bị từ chối.

**Non-goals.** Không thay thế IdP toàn hệ thống, không chọn thư viện CSV chi tiết và không giải quyết toàn bộ bài toán hiệu năng database.

Context tốt phải chứa **sự kiện làm quyết định có ý nghĩa**, không chỉ câu chung chung như “cần bảo mật tốt hơn”.

## 15. SDDR mẫu — Mô hình quyền và policy contract

**Security objective:** mỗi hành động xuất, tạo file và cấp quyền tải dựa trên principal, action, resource, tenant và context đã được xác minh.

### Action taxonomy

| Action | Principal | Quyền |
| --- | --- | --- |
| export:create | Human actor qua API | Tenant, invoice filters, classification |
| export:execute | Worker đại diện job đã cấp phép | Actor, tenant, scope và grant hiện hành |
| export:read_status | Actor có quyền xem job | Trạng thái không lộ dữ liệu trái quyền |
| export:download | Human actor hoặc delegation đã duyệt | Artifact và quyền export hiện hành |
| export:cancel | Actor được phép hủy | Scope và job state |
| export:purge | Lifecycle service theo retention | Xóa artifact đúng hạn, legal hold |

### Policy pseudocode

~~~text
evaluate(principal, action, job, context):
  if principal not authentically identified: DENY
  if action unknown or not explicitly granted: DENY
  if job missing, canceled, expired or tenant unknown: DENY
  if job.tenantRef != context.authorizedTenantRef: DENY
  if actor membership not currently active: DENY
  if current grant does not cover action and data scope: DENY
  if classification needs stronger assurance and it is absent: DENY
  if explicit block or current revocation applies: DENY
  if policy inputs/status untrusted or unavailable: INDETERMINATE
  return PERMIT bound to actor, action, job, tenant, scope, expiry
~~~

**Decision semantics:** chỉ PERMIT hợp lệ cho request hiện hành mới cho phép thực thi. DENY, NOT_APPLICABLE, INDETERMINATE hoặc UNAVAILABLE không được tạo ra một hành động nhạy cảm.

Workload identity của worker cho phép truy cập queue, DB hoặc Policy Service trong scope hệ thống; nó không tự tạo quyền cho **người dùng** đối với mọi invoice. Job phải liên kết actor và tenant từ nguồn authoritative, tránh actorId do message tự khai.

## 16. SDDR mẫu — Ba điểm cưỡng chế authorization

### PEP-1: Khi API nhận yêu cầu tạo job

1. Xác thực access token bằng issuer, audience, signature và expiry tin cậy.
2. Kiểm tra export grant với actor, tenant, loại dữ liệu và scope.
3. Validate filters; giới hạn số lượng và độ lớn file.
4. Sinh job ID/actorRef/tenantRef từ backend và nguồn đã kiểm chứng.
5. Ghi job intent và outbox event trong transaction.
6. Trả 202 Accepted với ID chỉ sau khi đã lưu intent bền vững.

### PEP-2: Khi worker thực thi

1. Broker chỉ gửi job ID và correlation tối thiểu.
2. Worker xác minh producer, chống message replay trái policy.
3. Tải job record từ DB, không tin scope/role trong payload.
4. Kiểm tra job state, actor, tenant, scope, version, classification và expiry.
5. Tái kiểm tra **current export grant**; nếu revoked hoặc unknown, không đọc invoice.
6. Truy vấn qua repository hạn chế tenant và projection allowlist.
7. Ghi file private theo retention, cập nhật outcome và audit có bối cảnh thật.

### PEP-3: Khi tải file

1. Xác thực requester và kiểm tra quyền với job/artifact/tenant hiện hành.
2. Không tiết lộ object key hay đường tải ngoài scope.
3. Proxy download có authorization tại mỗi request, hoặc capability được giới hạn nếu hợp đồng revoke cho phép.
4. Audit mốc cấp quyền và các hoạt động tải quan sát được.
5. Từ chối khi file đã expired/deleted, grant đã revoked hoặc policy unavailable.

**Giới hạn:** URL ký có TTL vẫn có thể được dùng trong cửa sổ đó sau khi quyền bị thu hồi. Nếu hợp đồng yêu cầu thu hồi tức thời, phải có khả năng reauthorization/revocation phù hợp, không hứa quá khả năng công nghệ.

## 17. SDDR mẫu — Job state, queue và idempotency

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Queued: Intent and outbox committed
    Queued --> Authorizing: Worker claims job
    Authorizing --> Running: Current permission verified
    Authorizing --> Denied: Revoked or invalid permission
    Authorizing --> AwaitingPolicy: Policy unavailable
    AwaitingPolicy --> Authorizing: Bounded retry
    Running --> Completed: Private artifact durably stored
    Running --> Failed: Confirmed failure
    Queued --> Canceled: Authorized cancellation
    Running --> Canceled: Safe cancellation and cleanup
    Completed --> Expired: TTL / retention
~~~

### Các thuộc tính bắt buộc

- Job ID do server sinh, bind actor, tenant, scope, classification và policy version.
- Event có thể được deliver nhiều lần; worker phải idempotent.
- Job đã revoked/canceled không sống lại bởi replay hoặc retry.
- COMPLETED chỉ khi artifact đã được lưu bền đúng quyền.
- AWAITING_POLICY là trạng thái hoãn, **không phải PERMIT**.
- Cancellation sau khi ghi file cần cleanup/cách ly artifact và audit.
- Timeout sau lúc lưu file nhưng trước commit outcome cần reconciliation; không giả rằng file chưa tồn tại.

### Broker message tối thiểu

~~~json
{
  "event_type": "export.job.ready",
  "event_id": "evt-40c1",
  "job_ref": "job-9f31",
  "schema_version": 1,
  "correlation_ref": "req-71aa"
}
~~~

Broker không chứa plaintext invoices, bearer token, role tự khai hoặc bản grant chưa xác minh. Worker tra authoritative job record và policy.

## 18. SDDR mẫu — Least privilege tại data boundary

| Principal | Quyền cần thiết | Quyền không nên mặc định |
| --- | --- | --- |
| Export API | Tạo intent/outbox, đọc policy | Đọc mọi invoice hoặc xóa audit |
| Export worker | Claim job, đọc invoice theo scope, tạo object private | Database superuser hoặc wildcard mọi tenant |
| Download API | Xác minh job, stream file được cấp quyền | List toàn bucket và đọc tùy ý |
| Policy service | Đọc grants và context cần đánh giá | Sửa invoice, tự cấp grant |
| Lifecycle worker | Purge theo retention | Cấp quyền tải hoặc đọc nội dung không cần |
| Audit collector | Append/forward event | Sửa/xóa lịch sử, đọc PII ngoài phạm vi |

### Scoped query minh họa

~~~sql
-- authorized_invoice_ids phải được xác minh ở policy/resource layer.
SELECT invoice_id, issued_at, amount, currency, customer_ref
FROM invoices
WHERE tenant_id = :authorized_tenant_id
  AND deleted_at IS NULL
  AND invoice_id = ANY(:authorized_invoice_ids)
ORDER BY invoice_id
LIMIT :capped_limit;
~~~

Chính việc câu SQL có tenant predicate chưa đủ nếu authorized tenant do client tự khai, hoặc invoice IDs chưa được kiểm quyền. DB role cần quyền hạn chế, có thể dùng RLS theo tenant và scoped views làm phòng vệ chiều sâu.

**RLS cũng có giới hạn:** role owner/superuser hoặc BYPASSRLS tùy DB, tenant context rò qua connection pool, queries từ search/warehouse và backup. Không thay thế policy ở mức actor/action.

## 19. SDDR mẫu — Storage, encryption, TTL và khả năng revoke

**Decision:** export artifact nằm trong private object storage, có job owner, tenant, classification, version, expiry và encryption policy. Không có public bucket hoặc link vĩnh viễn.

### Quy định tải

Với dữ liệu confidential, chọn **Download API proxy có tái kiểm tra quyền tại mỗi request** làm baseline trong case study. Có thể dùng signed capability ngắn hạn ở những ngữ cảnh mà độ trễ revoke được business/risk owner chấp nhận và kiểm chứng.

Các điều kiện review:

- Không cho caller tùy ý đặt object key/path.
- Quyền đọc file khác quyền liệt kê bucket hoặc xóa artifact.
- Có giới hạn size, content type, retention và lifecycle cleanup.
- Không log raw link/token hoặc nội dung CSV nhạy cảm.
- Cache/CDN/browser không được chia sẻ artifact private giữa principals.
- Có khả năng thu hồi **những lượt tải về sau** theo chính sách.
- Không tuyên bố có thể thu hồi file mà người dùng đã tải về thiết bị hợp lệ.
- Restore không làm file expired/deleted xuất hiện lại trong đường download.

## 20. SDDR mẫu — Audit và bảo vệ bằng chứng

Sự kiện cần phân biệt REQUESTED, ACCEPTED, DENIED, AUTHORIZED_AT_EXECUTION, COMPLETED, DOWNLOAD_AUTHORIZED, DOWNLOADED và PURGED theo khả năng quan sát thực tế.

~~~json
{
  "schema_version": 1,
  "event_type": "invoice.export.execution",
  "event_id": "evt-4108",
  "occurred_at": "2026-12-03T08:20:00Z",
  "actor_ref": "user-21",
  "workload_ref": "export-worker-prod",
  "tenant_ref": "tenant-33",
  "job_ref": "job-9f31",
  "action": "export:execute",
  "decision": "permit",
  "policy_version": "policy-v18",
  "outcome": "completed",
  "artifact_ref": "artifact-f4d1",
  "correlation_ref": "req-71aa"
}
~~~

Không ghi invoice CSV, PII chi tiết, signed URL, secret hoặc bearer token vào audit; metadata cũng cần classification, RBAC và retention.

### Audit contract

- Ghi job intent và audit/outbox cần thiết trong cùng transaction khi có nghĩa vụ theo commit.
- Publisher retry, consumer idempotent; không gộp event duplicate thành bằng chứng “không có thêm thao tác”.
- App không có quyền sửa/xóa audit gốc; storage có integrity/retention phù hợp.
- Có metrics queue lag, missing/invalid event và synthetic canaries.
- Khi audit bắt buộc lỗi, hành động nhạy cảm không được tiếp tục âm thầm; phải có failure contract.
- Đối chiếu log API, worker, object storage, IAM và job DB trong điều tra.

Một event COMPLETED chứng minh kết quả worker theo contract đã định nghĩa, **không** chứng minh người dùng đã tải hoặc dùng file. Cần event riêng cho download.

## 21. SDDR mẫu — Timeout, dependency failures và fail secure

Một record chỉ thiết kế happy path là chưa hoàn chỉnh. Các dịch vụ policy, DB, queue, KMS và audit có thể suy giảm độc lập; cần nói rõ **khi nào từ chối, trì hoãn, retry, đối soát hoặc dừng**, không gom tất cả thành success/failure boolean.

| Tình huống | Quyết định xử lý | Điều cần bảo toàn |
| --- | --- | --- |
| Policy trả DENY | Không tạo/thực thi/download trái action | Không fail open |
| PDP timeout hoặc response invalid | Unavailable/AwaitingPolicy, không tiếp tục export | Không cấp quyền khi thiếu bằng chứng |
| Membership revoked sau enqueue | Worker từ chối hoặc dừng job theo policy | Quyền đã thu hồi có hiệu lực |
| DB lỗi trước commit | Không trả accepted giả | Phản ánh transaction thật |
| DB commit nhưng API response mất | Idempotency key + status lookup | Không tạo job trùng |
| Queue deliver duplicate | Worker kiểm tra job/version, idempotent | Không tạo nhiều artifact ngoài ý muốn |
| KMS không mã hóa được | Dừng/cách ly, không trả plaintext file | Không hạ mức bảo vệ |
| Audit mandatory sink lỗi | Buffer/chặn theo guarantee đã duyệt, alert | Không âm thầm mất chứng cứ |
| Object storage timeout sau upload | Reconcile bằng object/job ID có thẩm quyền | Không báo COMPLETED giả |
| Download policy service lỗi | Không stream file | Không bypass PEP |

Timeout, retry, circuit breaker và bulkhead giúp giới hạn tài nguyên; **chúng không tự quyết định authorization**. Một circuit breaker OPEN ở PDP không cho phép chuyển sang database admin credential hoặc cached PERMIT chưa được chứng minh còn hiệu lực.

### Hợp đồng với client

~~~text
POST /exports
  202 Accepted: job intent đã commit
  401/403: không xác thực/không có quyền
  503: policy hoặc dependency bắt buộc unavailable

GET /exports/{jobId}
  queued, running, awaiting_policy, denied, failed,
  completed hoặc expired, theo nguồn trạng thái thực

GET /exports/{jobId}/download
  chỉ stream khi quyền hiện hành được xác minh
~~~

Không khẳng định “chưa tạo file” chỉ vì client nhận 504. Nếu side effect đã xảy ra nhưng response thất lạc, cần đối soát thay vì retry tạo file mới vô điều kiện.

## 22. SDDR mẫu — Residual risk register

Một record tốt công bố các rủi ro **chưa được loại bỏ hoàn toàn**, không dùng câu “mọi rủi ro đã xử lý”.

| Risk ID | Rủi ro | Mức giả định | Mitigation/kiểm soát | Owner & trigger |
| --- | --- | --- | --- | --- |
| R-01 | Download proxy có thể quá tải | Medium (availability) | Streaming, bulkhead, rate limit, SLO | Download team, trước GA |
| R-02 | Grant bị revoke khi worker đã bắt đầu đọc | High (privacy) | Recheck trước file commit, trước tải, xử lý mid-stream | Identity/Billing, trước GA |
| R-03 | User đã tải file hợp lệ có thể giữ bản sao ngoài hệ thống | Residual | Usage policy, retention, watermark khi phù hợp | Data Governance |
| R-04 | Worker compromise vẫn có khả năng đọc theo DB role | High (blast radius) | Scoped grants, network/egress, audit, isolate role | Platform Security |
| R-05 | Audit pipeline suy giảm khiến export bị dừng | Medium (availability) | Durable outbox, runbook, capacity | Security Platform |
| R-06 | File tạm chưa purge đúng hạn | High tùy classification | Storage lifecycle + cleanup retry + audit | Data Platform |
| R-07 | Policy/cache stale dẫn tới cho phép sai | High | Freshness bound, revoke invalidation, negative tests | Identity Platform |

**Severity chỉ là ví dụ.** Risk owner phải đánh giá theo ảnh hưởng, xác suất hợp lý, scope dữ liệu, quy định và khả năng phát hiện. Một rủi ro High có thể là blocker nếu chính sách yêu cầu sửa trước GA.

### Risk acceptance khác quyết định kỹ thuật

Decision owner có trách nhiệm lựa chọn và triển khai. Risk owner có **thẩm quyền được tổ chức giao** mới có thể chấp nhận một rủi ro còn lại theo quy trình. Một kỹ sư không thể tự hợp thức hóa lỗ hổng cross-tenant bằng cách điền status ACCEPTED.

Record phải có:

- Risk ID và mô tả tác động.
- Phạm vi dữ liệu, người dùng, môi trường và thời hạn.
- Mức rủi ro trước/sau mitigation, nếu phương pháp tổ chức yêu cầu.
- Control thay thế (nếu có) và bằng chứng thực thi.
- Người phê duyệt, ngày, điều kiện và expiry của exception.
- Cơ chế follow-up và trigger đánh giá lại.

## 23. SDDR mẫu — Verification plan gắn với invariants

| Invariant | Phép thử | Bằng chứng | Gate |
| --- | --- | --- | --- |
| INV-01 | Tenant A yêu cầu invoice thuộc B qua API và worker | Denied; không có invoice B trong file | Mandatory |
| INV-02 | Viewer tạo export; Manager có grant tạo export | Deny/permit với policy version đúng | Mandatory |
| INV-03 | Giả message chứa tenantRef/role trái phép | Worker không dùng payload như nguồn quyền | Mandatory |
| INV-04 | Revoke grant sau enqueue trước execute | Job denied/canceled, không có file | Mandatory |
| INV-05 | Thêm trường nhạy cảm vào ORM | File projection không tự chứa field mới | Mandatory |
| INV-06 | PDP timeout/invalid signature | Không có export side effect | Mandatory |
| INV-07 | Revoke trước download, thử link cũ | Không cấp stream/capability mới trái quyền | Mandatory |
| INV-08 | Worker role query ngoài scope | DB access bị hạn chế theo thiết kế | Mandatory |
| INV-09 | Lặp event/job ID nhiều lần | Một artifact hợp lệ, idempotent outcome | Mandatory |
| INV-10 | Collector offline, process crash sau DB commit | Audit bền theo contract hoặc hệ thống block | Mandatory |
| INV-11 | Restore snapshot trước revoke/deletion | Replay decisions, tenant/privacy gate đạt | Mandatory nếu DR path thay đổi |
| INV-12 | Inject fake secret/PII trong error paths | Không xuất dữ liệu nhạy vào log/trace | Mandatory |

### Mức evidence

Mỗi test cần có **artifact revision, policy revision, environment, principal, expected result, actual result, timestamp và test-run reference**. Unit mock chỉ đủ chứng minh logic một hàm, không chứng minh runtime IAM, queue provenance hoặc DB grants.

**Bằng chứng không được coi là pass khi:** test bị skipped, evidence quá cũ sau thay đổi liên quan, staging có quyền khác production hoặc chỉ khẳng định HTTP 403 trong khi worker vẫn tạo file.

### Bài kiểm chứng sự cố chủ đích

1. Gửi export hợp lệ, sau đó revoke quyền trước khi worker nhận job.
2. Gửi duplicate job event 20 lần để kiểm idempotency.
3. Tạm làm PDP timeout và xác minh không có file được tạo.
4. Cho DB transaction commit rồi cố tình cắt response để kiểm tra trạng thái UNKNOWN.
5. Đưa object vào trạng thái expired rồi thử download bằng link cũ.
6. Làm audit collector gián đoạn trong tình huống đã được phê duyệt và xác minh guarantee.

Đo cả business impact, queue lag và khả năng phục hồi; **không fault-inject vào dữ liệu production nhạy cảm ngoài phạm vi được phép**.

## 24. SDDR mẫu — Rollout, canary và stop conditions

~~~mermaid
flowchart TD
    A["Policy, data flow and review"] --> B["Code, IAM and DB grants"]
    B --> C["Negative and fault tests"]
    C --> G{"Mandatory gates pass?"}
    G -->|"Không"| X["Block, remediate, retest"]
    G -->|"Có"| S["Staging end-to-end exercise"]
    S --> K["Limited canary"]
    K --> H{"Security canaries and SLO pass?"}
    H -->|"Không"| X
    H -->|"Có"| P["Gradual production rollout"]
    P --> M["Runtime monitoring and review triggers"]
~~~

### Kế hoạch triển khai

1. Bổ sung migration của job state, identity riêng cho worker, DB role ít quyền.
2. Triển khai PEP ở API, worker, download cùng policy version rõ.
3. Chặn hoặc loại bỏ legacy worker có đường đọc quá rộng.
4. Chạy tests theo invariants trên build và policy tương ứng.
5. Canary có phạm vi rõ, dữ liệu giả hoặc được phép, đo false permits/false denies.
6. Tăng lưu lượng theo đợt, quan sát queue lag, artifact count, authz denies, audit delivery và SLO.
7. Thu hồi tạm quyền/migration flags sau khi ổn định.
8. Review lại nếu có tenant class, vùng DR, cache hoặc download routing mới.

### Stop conditions

- Actor tenant A tải invoice thuộc B.
- Job bị revoke vẫn xuất hoặc download trái policy.
- PDP unavailable làm system PERMIT.
- Object storage file private trở thành public hoặc capability rò qua log.
- Runtime worker principal có quyền vượt mức đã duyệt.
- Mandatory audit bị mất mà vẫn tuyên bố thành công.

**Rollback không được làm rollback security invariants.** Nếu policy mới chặn nhầm, có thể dừng export tạm hoặc roll forward một policy đã review, không quay về chế độ cho phép mọi người dùng.

## 25. SDDR mẫu — Recovery và rollback có phân biệt

**Rollback ứng dụng** thường thay image/config về phiên bản trước. **Recovery dữ liệu** có thể phục hồi snapshot, queue, credentials và chính sách. Hai thao tác không tương đương và có nguy cơ khác nhau.

| Hoạt động | Rủi ro | Security gate |
| --- | --- | --- |
| Rollback policy | Chính sách cũ cho quyền rộng hơn | Không cho false permit, review diff quyền |
| Rollback worker binary | Worker mới/cũ dùng event schema khác | Contract compatibility và deny default |
| Replay queue | Job đã revoked hoặc canceled được xử lý lại | Check current grant và job version |
| Restore DB snapshot | Membership/grants cũ sống lại | Reapply revocation/deletion records |
| Restore object storage | File expired/deleted trở lại | Retention/access checks trước phục vụ |
| DR failover | Vùng mới có IAM/KMS/routing khác | Identity and tenant isolation canary |
| Emergency access | Break-glass quyền rộng tồn tại sau sự cố | JIT expiry, audit, post-review |

### Kế hoạch phục hồi cụ thể

1. Xác minh source checkpoint, dữ liệu và policy có đáng tin không.
2. Restore vào vùng cách ly khi cần.
3. Reconcile grants, revocations, deletion journal và job states sau checkpoint.
4. Xác minh policy engine, workload identity, KMS và audit hoạt động.
5. Chạy cross-tenant, revoke-before-download và replay idempotency tests.
6. Chỉ mở lưu lượng export sau khi các security gates đạt.

Nếu không có evidence về revocation/deletion sau checkpoint, không tự mặc định snapshot đã an toàn.

## 26. SDDR mẫu — Những hậu quả của quyết định

**Positive consequences:**

- Mỗi bước nhạy cảm dùng quyền có scope rõ và có thể đối chiếu audit.
- Chặn stale-grant cho job chờ và những lần tải mới.
- Một worker bị compromise khó đọc tất cả tenant hơn nếu DB/IAM được giới hạn đúng.
- Dễ kiểm chứng mối liên hệ giữa actor, job, artifact và policy decision.
- Dùng một hợp đồng fail-secure nhất quán cho mọi service boundaries.

**Negative consequences / costs:**

- Thêm latency và dependency vào Policy Service tại thời điểm execution/download.
- Phải quản lý job state, retries, idempotency, cancellation và cleanup.
- Tăng chi phí test, phát triển observability và on-call.
- Download proxy có thể cần capacity/bandwidth lớn.
- Migration cần chạy song song các policy versions và tránh drift.

**Trade-off được chấp nhận trong đề xuất:** tăng độ phức tạp và chi phí vận hành để đạt các invariants về tenant isolation và revocation. Điều này chỉ hợp lệ khi owner đồng ý với mục tiêu và test cho thấy đạt mức service availability cần thiết.

### Không che giấu ảnh hưởng vận hành

Một quyết định security có thể gây false deny và giảm trải nghiệm hợp lệ nếu policy bị lỗi. SDDR cần nêu cách giám sát, sửa và đáp ứng SLO, nhưng không biến mục tiêu availability thành cớ bỏ authorization.

## 27. SDDR mẫu — Approval, decision state và review trigger

### Quy trình trạng thái đề xuất

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Proposed: Author ready for review
    Proposed --> Accepted: Required approvals recorded
    Proposed --> Rejected: Decision rejected with rationale
    Proposed --> Draft: Changes requested
    Accepted --> Superseded: Replacement decision accepted
    Accepted --> Deprecated: No longer applicable
    Rejected --> [*]
    Superseded --> [*]
    Deprecated --> [*]
~~~

### Những ai cần xác nhận?

- **Decision owner:** phương án triển khai, nguồn lực và trade-off.
- **Security Architecture:** các bất biến, threat/control mapping, fail-secure.
- **Identity Platform:** authorization source, revocation semantics, policy version.
- **Data Governance/Privacy:** classification, retention, deletion và scope dữ liệu.
- **Platform SRE:** SLO, audit availability, retry/recovery và DR gates.
- **Business risk owner:** chấp thuận ngoại lệ theo quyền hạn khi cần.

Ví dụ record hiện đang **PROPOSED**, chưa được chấp thuận. Một implementation chạy thành công không tự thay status; phải có quyết định của đúng người và bằng chứng release gates.

### Review triggers

- Thêm service/queue/GraphQL/CLI hoặc đường đọc bỏ qua PEP.
- Đổi model tenancy, data classification, role/grants.
- Chuyển sang signed URL khác cơ chế revoke.
- Đổi Policy Engine, cache freshness, KMS hoặc backup/DR topology.
- Phát hiện false permit, incident exfiltration, audit tampering hoặc stale grant.
- SDDR mới có quyết định thay thế, kèm đường supersedes.

**Không sửa lặng lẽ lập luận đã phê duyệt để làm như lựa chọn khác luôn đúng từ đầu.** Ghi decision history/superseding record.

## 28. SDDR mẫu — Record quyết định dạng ngắn cho người phê duyệt

Một người review có thể cần nhìn một trang đầu trước khi đọc chi tiết. Mẫu tóm tắt:

> **Decision ID:** SDDR-EXPORT-008 — PROPOSED.  
> **Vấn đề:** Export bất đồng bộ có thể vượt quyền khi grant thay đổi, queue bị giả hoặc file tồn tại lâu.  
> **Đã xem:** (A) chỉ authz khi enqueue; (B) authz tại enqueue/execute/download; (C) delegated capability.  
> **Đề xuất:** Chọn B, kết hợp scoped DB role, private object storage, job idempotency, audit bền và fail-secure.  
> **Rủi ro còn lại:** tải policy/latency, revoke mid-stream, worker compromise, artifact lifecycle.  
> **Điều kiện trước phát hành:** INV-01..INV-12 có evidence phù hợp; không có false permit; người có thẩm quyền phê duyệt các ngoại lệ.  
> **Chưa phải phê duyệt:** mọi status, ID và sign-off trong ví dụ này chỉ dùng cho học tập.

Phần tóm tắt **không thay** context, threat model, bảng phương án hoặc test plan. Nó giúp người phê duyệt không phải tìm quyết định chính giữa hàng chục trang.

## 29. Cách viết rationale có khả năng bảo vệ được trước phản biện

Một rationale tốt nối **yêu cầu → nguy cơ → giải pháp → trade-off → bằng chứng**.

### Rationale thiếu cơ sở

“Chọn B vì bảo mật cao hơn và team đã quen với cách này.”

### Rationale có thể kiểm chứng

“Chọn B vì quyền export phải có hiệu lực tại execution và download (INV-04, INV-07); phương án A không có kiểm tra sau enqueue, trong khi capability của C có cửa sổ stale grant chưa đáp ứng yêu cầu revoke. B cho phép worker tra authoritative job, kiểm current grant và hạn chế DB scope. Đổi lại phải trả thêm chi phí PDP, xử lý policy outage và download proxy; các rủi ro đó được ghi trong R-01, R-05 và kiểm thử tại TEST-EXPORT-SECURITY. Quyết định vẫn phụ thuộc vào evidence của các release gates và thẩm quyền phê duyệt.”

### Câu hỏi phản biện

1. Quy tắc nào khiến một phương án không đạt?
2. Có cách nào khác đạt cùng bất biến với chi phí thấp hơn không?
3. Nếu một giả định về revocation hoặc policy freshness sai thì sao?
4. Có thành phần nào có thể bypass enforcement point?
5. Quyền hiệu lực trong production có đúng với sơ đồ không?
6. Ai chịu trách nhiệm khi rủi ro còn lại xảy ra?
7. Khi nào quyết định phải được thay thế?

Đây là loại lập luận mà security reviewer có thể kiểm tra và người vận hành có thể sử dụng trong incident.

## 30. Quy trình 90 phút cho buổi thực hành

Thời lượng dưới đây chỉ là **gợi ý tổ chức buổi học**, không phải yêu cầu về công cụ.

| Giai đoạn | Phút | Hoạt động | Sản phẩm |
| --- | ---: | --- | --- |
| Xác định vấn đề | 0–10 | Chốt decision question và out-of-scope | Một câu quyết định rõ |
| Tài sản/biên tin cậy | 10–25 | Inventory, data flow, principal và assumptions | Sơ đồ & bảng boundary |
| Threat/invariant | 25–40 | Chọn threats trọng yếu và viết testable invariants | Threat-control map |
| Phương án | 40–55 | Đưa ra ít nhất ba lựa chọn | Alternatives table |
| Quyết định/rủi ro | 55–65 | Rationale, residual risk và owner | Decision + risk register |
| Verification/rollout | 65–80 | Chọn negative/fault tests và gates | Evidence plan |
| Peer review | 80–90 | Một nhóm khác phản biện/đánh giá | Findings và bản sửa |

Nếu học cá nhân, dùng hai vai: tác giả viết trước rồi tự chuyển sang reviewer đọc lại từ giả định **không tin các kết luận chưa có evidence**. Đừng vừa viết vừa tự tuyên bố các test đã pass.

## 31. Mẫu SDDR điền được cho dự án thật

Mẫu dưới đây cố ý **không đưa sẵn kết luận**. Thay các phần trong ngoặc bằng dữ kiện dự án, giữ cả các mục “chưa biết” để reviewer nhìn ra khoảng trống.

~~~markdown
# SDDR-<ID>: <Câu quyết định, ngắn và cụ thể>

## Metadata
- Status: DRAFT / PROPOSED / ACCEPTED / REJECTED / SUPERSEDED
- Created / updated: <date>
- System / version / environments: <scope>
- Author / decision owner: <name or team>
- Security reviewer: <name or team>
- Risk owner and approvers: <names/roles>
- Supersedes / related ADRs: <IDs or none>

## Decision question
<Một câu xác định phải chọn cơ chế nào, với đối tượng/phạm vi nào>

## Context and constraints
- Business objective: <why>
- Current design and problem: <facts>
- In-scope: <systems/data/flows>
- Out-of-scope: <explicit non-goals>
- Constraints: <availability, privacy, vendor, compliance, budgets>
- Assumptions: <source, owner, verification plan>

## Assets and trust boundaries
- Data classification: <assets>
- Principals / workloads / tenants: <identities>
- Entry points and data flows: <diagram link>
- Authoritative data sources: <identity, policy, resource>

## Threats and invariants
- Threat T-01: <actor, attack path, impact>
- Invariant INV-01: <must always hold>
- Enforcement PEP: <component and call site>
- Test/evidence: <case ID, expected outcome>

## Alternatives
| Option | Benefits | Risks / costs | Hard-gate result |
| --- | --- | --- | --- |
| A | ... | ... | ... |
| B | ... | ... | ... |
| C | ... | ... | ... |

## Decision
<Selected option and exact contract>
<Why selected; why each alternative was rejected or deferred>
<Behavior on missing/invalid/unavailable dependencies>

## Consequences and residual risks
| Risk ID | Impact | Severity | Mitigation | Owner | Due/expiry |
| --- | --- | --- | --- | --- | --- |
| R-01 | ... | ... | ... | ... | ... |

## Verification and acceptance
- Tests: <positive, negative, fault, concurrency, recovery>
- Evidence: <build/policy version, environment, test run>
- Blocking gates: <specific conditions>
- Unknowns: <what is not yet proven>

## Delivery and operations
- Migration / rollout: <steps and dependencies>
- Canary and monitoring: <signals>
- Stop conditions: <when to block>
- Rollback and recovery: <safe procedures and gates>
- Incident owner / runbook: <link>

## Decision lifecycle
- Review outcome and signatures: <pending/approved with evidence>
- Open actions: <owner, due, closure proof>
- Revisit when: <triggers>
- Decision history: <links to superseding records>
~~~

### Quy tắc sử dụng mẫu

1. Không đổi status thành ACCEPTED khi chưa có approval thật.
2. Không tự điền “none” cho threat, unknown hoặc residual risk nếu chưa review.
3. Không dùng tên file hoặc ticket URL như bằng chứng khi chưa kiểm tra đúng nội dung.
4. Không đưa bí mật, khóa riêng, password hoặc dữ liệu khách hàng thật vào bản SDDR.
5. Không xóa mục out-of-scope: cần phân biệt không áp dụng và chưa phân tích.
6. Không để owner “team” chung chung nếu không biết ai nhận và xác nhận task.

## 32. Ví dụ viết lại những câu mơ hồ thành quyết định kiểm chứng được

| Câu yếu | Vấn đề | Câu thay thế |
| --- | --- | --- |
| “Áp dụng least privilege” | Không biết role nào, quyền gì | “Export worker chỉ có DB read scope với tenant đã được job xác minh; test cross-tenant bằng chính runtime role” |
| “Dùng authentication mạnh” | Không có trust contract | “Token phải có issuer/audience/signature/expiry hợp lệ; token sai không được tạo job” |
| “Khi lỗi sẽ fallback” | Dễ fail open | “PDP unavailable → job AwaitingPolicy hoặc request 503, không đọc invoice” |
| “Ghi log đầy đủ” | Có thể log PII/secret | “Audit actor/action/tenant/job/outcome; loại trừ invoice body, secret và signed URL” |
| “Có backup nên an toàn” | Chưa chứng minh restore | “Restore drill trước GA xác minh revocations/deletions và authz gates” |
| “Dùng cache để nhanh” | Cache có thể stale grant | “Cache decision bound actor/action/resource/tenant và TTL; revoke-sensitive path tái kiểm tra” |
| “Bật RLS” | Không biết có bypass không | “App role không BYPASSRLS; test role thực không đọc được row tenant B” |
| “Triển khai dần” | Thiếu điều kiện dừng | “Canary dừng khi có false permit, file public hoặc audit mandatory event loss” |
| “Security đã approve” | Không có provenance | “Approval record từ reviewer có thẩm quyền, ngày, scope và exceptions” |
| “Sẽ xử lý nợ kỹ thuật” | Không có trách nhiệm | “Risk R-04 có owner, deadline, mitigation và closure test cụ thể” |

### Kiểm tra một câu bằng ba câu hỏi

1. **Ai/cái gì?** Principal, resource, action, scope và boundary nào?
2. **Khi nào/kết quả?** Điều kiện nào dẫn đến PERMIT, DENY, unavailable hoặc commit?
3. **Bằng chứng?** Ai có thể thử hoặc quan sát việc thiết kế được thực thi đúng?

Nếu câu không trả lời ít nhất một trong ba nhóm, có thể nó chỉ là nguyện vọng, chưa phải quyết định.

## 33. Chuyển từ threat model sang test cases có thể review

Đừng để threat model kết thúc ở một bảng rủi ro mà không có hành động xác minh.

### Mẫu nối traceability

~~~text
Asset: Confidential invoice data
Threat: T-01 Cross-tenant export via forged tenant ID
Invariant: INV-01 No cross-tenant invoice inclusion
Control: PEP at API + worker, scoped DB role
Requirement: REQ-EXPORT-SEC-001
Tests:
  - TEST-001: tenant-A actor tries tenant-B invoice
  - TEST-002: forged queue tenant in duplicate event
  - TEST-003: worker DB principal queries tenant-B
Evidence:
  - build revision and policy version
  - test environment/principal/expected result
  - actual DB/file/audit outcomes
Release gate: All mandatory tests pass
~~~

### Các trường hợp phải thử

| Lớp | Positive | Negative | Fault/concurrency |
| --- | --- | --- | --- |
| Identity | Manager đúng tenant | Viewer/no membership/suspended user | Token expired, IdP unavailable |
| Policy | Grant hợp lệ | Action unknown, wrong scope | PDP timeout/invalid version |
| API | Input filters hợp lệ | Mass assignment actor/tenant, oversized request | Crash after commit |
| Broker | Job ID hợp lệ | Forged event, wrong producer | Duplicate, out-of-order |
| Worker | File đúng invoice | Read invoice B | Revoke during processing |
| DB | Query có scope | Unauthorized tenant row | Connection pool tenant-context leak |
| Storage | File private authorized | Public/read via wrong actor | Partial upload, stale object |
| Download | Grant hiện hành | Revoked role, expired file | Policy unavailable mid-stream |
| Audit | Outcome đúng | Event injection/PII in logs | Collector outage/backlog |
| DR | Clean restore | Restore revoked permissions | Replay and reconciliation |

### Chất lượng assertion

Một test **chỉ trả 403** có thể bỏ qua việc file đã được tạo trong storage. Tốt hơn, assertion xác minh:

- Response không chứa dữ liệu trái quyền.
- Không có side effect bị cấm trong DB, queue, storage hoặc provider.
- Audit ghi denial/unknown đúng, không chứa dữ liệu nhạy cảm.
- Tác vụ không được phép không tiếp tục ngầm qua một worker khác.
- Kết quả dùng đúng principal và policy revision của deployment mục tiêu.

## 34. Viết evidence plan thay vì ghi “sẽ kiểm thử”

**Evidence plan** phải trả lời ai tạo bằng chứng, ở môi trường nào, khi nào và cách kiểm tra tính còn hiệu lực.

~~~yaml
requirement_id: "INV-04"
objective: "Revoked export grant blocks a queued job"
test_id: "TEST-EXPORT-REVOKE-001"
method: "integration-fault-test"
environment: "staging-prod-parity"
principal_fixture: "export-manager-tenant-A"
scenario:
  - "Create valid export intent"
  - "Pause worker before authorization"
  - "Revoke grant in authoritative policy store"
  - "Resume worker"
expected:
  job_state: "denied"
  artifact_created: false
  secret_or_pii_leak: false
  audit_outcome: "denied"
evidence_required:
  - "Build and policy revision"
  - "Test-run ID and timestamps"
  - "Job DB state and storage verification"
  - "Audit event correlation"
owner: "Billing Platform"
gate: "blocking"
~~~

Đây là **kế hoạch minh họa**, không phải kết quả test đã chạy. Chỉ khi thực hiện mới ghi PASS/FAIL và liên kết evidence thật.

### Evidence expiry

Một test pass hôm qua có thể hết hiệu lực khi hôm nay:

- đổi schema job, worker code, API routing hoặc action mapping;
- thay IAM, DB roles, RLS, Policy Service hoặc revocation model;
- thêm tenant class, data classification hoặc provider;
- chuyển sang cache/signed URL mới;
- thay đổi source of truth cho membership;
- thay vùng DR hoặc pipeline audit.

SDDR nên ghi **trigger retest** thay vì một thời hạn mặc định áp cho mọi loại kiểm soát.

## 35. Chuyển SDDR thành kiểm tra tự động trong CI/CD

SDDR không cần máy hiểu toàn bộ văn bản để hữu ích. Những quyết định quan trọng có thể ánh xạ thành kiểm tra máy đọc.

### Các control gates

- Mọi route export phải khai báo action hợp lệ, route thiếu action bị chặn.
- Export worker image chỉ chạy dưới workload identity được duyệt.
- Production IAM diff không tạo quyền wildcard ngoài chính sách.
- Unit/contract/integration tests của INV-01..INV-12 được liên kết test IDs.
- Không có secret/capability URL trong logs/traces thử nghiệm.
- Không có policy fallback trả PERMIT khi unavailable.
- Artifact storage luôn private theo runtime policy.
- Khi code/policy thay đổi ảnh hưởng một invariant, evidence được invalidated hoặc retest.

### Pseudocode quality gate

~~~typescript
type GateResult = {
  requirementId: string;
  critical: boolean;
  state: "PASS" | "FAIL" | "UNKNOWN" | "STALE" | "SKIPPED";
};

function mayPromote(results: GateResult[]): boolean {
  const critical = results.filter((r) => r.critical);
  if (critical.length === 0) return false; // Chưa có inventory đáng tin.
  return critical.every((r) => r.state === "PASS");
}
~~~

Đoạn mã chỉ minh họa ý tưởng. Trong production, cần kiểm tra completeness của danh mục requirements, nguồn event, build/policy binding và quyền sửa kết quả; một attacker không được thay PASS trong file JSON để qua gate.

### Đừng lấy tổng code coverage làm evidence duy nhất

95% line coverage không chứng minh 100% security-control coverage. Một test có thể chạy qua hàm authorization mà không khẳng định DENY cho actor trái quyền. SDDR cần chỉ đích danh **security properties, entrypoints, negative/fault tests** và những gap chưa được kiểm chứng.

## 36. Peer review: kịch bản đối thoại có cấu trúc

Trong buổi review, tác giả trình bày **decision question, invariants, selected option và evidence gaps** trước khi chiếu toàn bộ sơ đồ.

Reviewer có thể hỏi:

1. *Bạn dùng nguồn nào để xác định actor và tenant tại worker?*
2. *Nếu broker message bị sửa tenantRef thì sao?*
3. *Nếu grant bị revoke sau khi tạo job nhưng trước khi export xong thì sao?*
4. *Nếu Policy Service timeout, bộ xử lý có còn đọc một phần invoice không?*
5. *Nếu download link đã cấp vẫn còn hạn, khả năng revoke thật đến đâu?*
6. *Có đường GraphQL, CLI, direct DB, search, backup hoặc support tooling bỏ qua PEP không?*
7. *Đang dùng DB role nào ở production, và đã thử negative test bằng role đó chưa?*
8. *Ai có thể sửa/xóa audit hoặc thay trạng thái export đã COMPLETED?*
9. *Một lần replay sau DR có làm sống lại job đã canceled không?*
10. *Phương án rẻ hơn nào đã bị loại, và bằng chứng loại bỏ là gì?*
11. *Trong record, điều nào là giả định, điều nào có test và điều nào đang UNKNOWN?*
12. *Ai có thẩm quyền chấp nhận một high-risk exception nếu không sửa kịp?*

### Ghi kết quả review

| ID | Phát hiện hoặc câu hỏi mở | Mức | Owner | Bằng chứng đóng |
| --- | --- | --- | --- | --- |
| F-01 | Chưa test revoke giữa Running và Completed | High | Billing | Fault test + artifact verification |
| F-02 | Worker DB grants chưa được đọc từ production runtime | High | Platform | Effective-permission audit + negative test |
| F-03 | RTO khi Policy Service unavailable chưa được đo | Medium | SRE | Load/fault drill và SLO report |
| F-04 | Chưa có quy tắc expire link khi job canceled | High | File Access | Download revoke test |

Không cần phải đồng ý mọi ý kiến ngay. Có thể ghi **OPEN** với owner và due date; song không được gắn ACCEPTED cho phương án có blocker mà chưa có quyết định xử lý phù hợp.

## 37. Bài thực hành độc lập: Quyết định quản lý secret cho webhook verifier

Một bài thực hành tốt phải yêu cầu người học **tự ra quyết định**, không chỉ chép bản SDDR mẫu.

### Đề bài

Một hệ thống nhận webhook thanh toán ở ba vùng. Webhook verifier cần dùng secret/key để xác minh chữ ký. Hiện các instance đọc một shared secret từ environment variable do CI/CD chèn vào lúc deploy. Rotation yêu cầu restart toàn bộ service; một số legacy instances còn dùng phiên bản cũ. Security audit chỉ ghi khi CI đọc secret, không biết bản nào đã được phân phối cho runtime.

**Bất biến bắt buộc:**

- Không chấp nhận webhook khi chữ ký/algorithm, message freshness hoặc key scope không hợp lệ.
- Một region bị compromise không dễ đọc mọi key phiên bản/môi trường.
- Không ghi plaintext key, token hoặc webhook secrets vào logs/traces.
- Có thể rotate/revoke và nhận diện instance còn dùng key cũ trong phạm vi thiết kế.
- Lỗi Secret Manager/KMS không kích hoạt đường verify bỏ qua chữ ký.
- Kênh phục hồi và DR không làm credential đã revoke sống lại.

### Ba phương án ban đầu

A. Giữ một shared secret trong env của tất cả instance, restart khi rotate.

B. Mỗi workload dùng identity để lấy secret version được cấp, có agent cache và audit distribution; verifier hỗ trợ giai đoạn chuyển đổi có kiểm soát.

C. Provider dùng asymmetric signature; verifier chỉ cần public verification keys có nguồn tin cậy và version/rotation policy, không lưu shared secret ở mỗi instance.

### Nhiệm vụ

1. Xác định tài sản, principal, trust boundaries và những giới hạn kỹ thuật của provider.
2. Viết ít nhất sáu threat scenarios.
3. Viết ít nhất tám invariants/acceptance tests.
4. So sánh A/B/C theo blast radius, availability, rotation, audit và migration cost.
5. Chọn phương án phù hợp **với giả định được nêu rõ**; nếu provider không hỗ trợ C, ghi constraint thay vì loại C cảm tính.
6. Viết failure behavior cho unavailable KMS/manager, unknown version, stale cache.
7. Thiết kế audit không làm lộ secret/key và cách kiểm tra instance đã rotate.
8. Đặt ba release gates và ba review triggers.

Không có một đáp án “chọn B” hoặc “chọn C” luôn đúng. C chỉ khả thi khi provider thực sự hỗ trợ mô hình ký/chứng thực tương ứng và trust distribution được kiểm chứng. B cần xử lý đường cache và revoke. A đơn giản nhưng có thể không đạt yêu cầu blast radius hoặc attribution.

## 38. Gợi ý đáp án bài thực hành độc lập

### Threats tiêu biểu

| Threat | Ví dụ kiểm soát |
| --- | --- |
| Forged webhook | Signature verification đúng algorithm/issuer, raw body, replay controls |
| Shared key lộ ở một instance | Separate per-scope identities/versions và rotate |
| Cache phục vụ key đã revoke | Bounded freshness, agent invalidation và negative test |
| CI log secret | Runtime distribution, log allowlist, no plaintext |
| Downgrade khi KMS lỗi | Fail secure, không skip verify |
| Key rotation gây reject toàn hệ thống | Overlap window có review và test |
| Cross-region misuse | Region/workload scope và provider constraints |
| DR restore key cũ | Revocation journal, restore security gate |

### Tiêu chí phương án

- Nếu provider hỗ trợ asymmetric signatures và public key distribution có nguồn tin cậy, **C có thể giảm số nơi giữ shared secret**; vẫn cần validate key rotation, endpoint source và replay.
- Nếu buộc dùng shared secret, **B có thể tăng attribution và scope** so với A, nhưng phải ghi audit manager-read khác cache/local-use.
- Nếu startup phụ thuộc manager, phải có deadline, cache TTL/rotation và kế hoạch unavailable; **không** chuyển sang kiểm tra chữ ký luôn đúng.
- Một phương án “ít phụ thuộc hơn” nhưng để secret trong image, debug logs hoặc build artifacts có thể tăng rủi ro tổng thể.

### Kết luận mẫu

“Với giả định provider chưa hỗ trợ asymmetric signatures, chọn B cùng per-workload identity, versioned secret, bounded agent cache và gradual rotation. Reviewer phải kiểm chứng quyền cross-service, old-version revoke, cache refresh, logs không plaintext và khả năng khôi phục khi manager unavailable. Xem lại SDDR nếu provider hỗ trợ C hoặc threat model của key compromise thay đổi.”

Đây là **một kết luận có điều kiện**, không phải quyết định cho hạ tầng ngoài đời thực.

## 39. Bài tập nâng cao: Khi các mục tiêu bảo mật xung đột với availability

**Tình huống:** Policy Service thỉnh thoảng chậm 3–5 giây. Product owner yêu cầu export job không bị dừng; đề xuất lưu PERMIT trong cache 24 giờ ngay cả sau khi grant bị revoke. Security yêu cầu quyền bị thu hồi ảnh hưởng mọi job chưa hoàn tất.

### Phân tích theo phương pháp SDDR

1. Mục tiêu availability: có thể chờ policy, retry có giới hạn hoặc hiển thị pending không?
2. Invariant: revoke phải có hiệu lực ở mốc nào? *Ngay sau commit revoke*, *trước khi tạo artifact*, hay *trước lúc tải*?
3. Actor/tenant/resource: cache key có đủ ngữ cảnh và được bảo vệ khỏi cross-tenant reuse không?
4. Control: signed policy snapshot có thể đáp ứng một tập hành động ít rủi ro nhưng không đủ cho export confidential?
5. Dependency: có thể tăng capacity, giảm tail latency, dùng local authorization library hoặc replicated decision store an toàn không?
6. Alternatives: dừng export khi PDP unavailable, defer/retry, hoặc delegated short-lived capability kèm revocation checks.
7. Verification: fault test PDP offline và revoke mid-flight.
8. Risk acceptance: ai được quyền chấp thuận residual risk và trong điều kiện nào?

**Kết luận theo yêu cầu đã cho:** cached PERMIT 24 giờ không đáp ứng revocation invariant. Nếu chưa có phương án khác thỏa cả SLO và an ninh, SDDR phải ghi conflict và chọn degrade/queue hoặc **block quyết định**, không âm thầm thay invariant để giữ KPI.

## 40. Chấm bài bằng rubric 100 điểm

| Tiêu chí | Điểm tối đa | Điều kiện điểm cao |
| --- | ---: | --- |
| Decision question, context và scope | 10 | Quyết định đủ hẹp, assumptions và out-of-scope rõ |
| Asset/data classification/trust boundaries | 15 | Dòng dữ liệu, principal, storage và entrypoints đầy đủ |
| Threat scenarios và security invariants | 20 | Mapped tới tác động, có testable assertions |
| Alternatives và rationale | 15 | Ít nhất ba phương án, so sánh cùng tiêu chí, hard gates |
| Quyết định cụ thể và fail-secure behavior | 15 | Enforcement points, identities, semantics lúc lỗi |
| Residual risk/owner/approval | 10 | Không che rủi ro, owner và due/expiry thực |
| Evidence, tests, rollout và recovery gates | 10 | Negative/fault tests với kết quả mong đợi |
| Clarity, lifecycle và traceability | 5 | ID, version, status, review triggers và history |
| **Tổng** | **100** | **Không thay thế các điều kiện an toàn bắt buộc** |

### Cách diễn giải

- **90–100:** record đủ dùng để tiến hành review quyết định, còn phụ thuộc vào evidence/approval thực tế.
- **75–89:** có cấu trúc hợp lý nhưng cần giải quyết các khoảng trống để review xong.
- **60–74:** thiếu một số liên kết threat–control–test hoặc chưa nêu trade-off quan trọng.
- **Dưới 60:** phải viết lại phần context, decision boundary hoặc tính kiểm chứng.

Đây là **rubric đào tạo**, không phải công cụ chấp thuận rủi ro. Dù đạt 98 điểm, một record cho phép cross-tenant export khi PDP timeout vẫn không đạt gate bảo mật.

## 41. Những anti-pattern khiến SDDR trở nên vô dụng

| Anti-pattern | Biểu hiện | Cách khắc phục |
| --- | --- | --- |
| Decision quá rộng | “Bảo mật tất cả API” | Chọn một đường dữ liệu, quyền hoặc trust boundary |
| Decision không có alternatives | “Chúng ta dùng công nghệ X” | Ít nhất hai phương án khả thi và một phương án hiện trạng |
| Rationale bằng sở thích | “X đơn giản, Y khó” | Ràng buộc với invariant, evidence và chi phí |
| Không có attack path | Chỉ nói “hacker có thể truy cập” | Actor, entrypoint, trust boundary, resource, tác động |
| Không có out-of-scope | Kết luận bị áp cho mọi thành phần | Liệt kê hệ thống/tenant/môi trường chưa đánh giá |
| “Có auth” là đủ | Không chỉ ra object-level authorization | Actor–action–resource–tenant–context |
| Fallback không định nghĩa | Policy lỗi thì cho qua | DENY/UNAVAILABLE và nghiệp vụ trì hoãn an toàn |
| Bỏ background workers | Chỉ kiểm API gateway | Kiểm tất cả entrypoint và queue consumers |
| Chỉ happy path | Không có negative/fault tests | Test deny, revoked role, timeout, replay, restore |
| Vẽ RLS là xong | Không test DB role thật | Effective grants và negative query |
| Chỉ đếm unit tests | Không test runtime policy/storage | Integration/end-to-end evidence |
| Rủi ro viết “accepted” tùy tiện | Không có người duyệt | Named risk owner, giới hạn, expiry và approval |
| Không ghi trade-off | Hứa vừa nhanh vừa an toàn tuyệt đối | Nêu latency, cost, complexity và residual risks |
| Không quản lý revision | Lặng lẽ sửa record đã ACCEPTED | New revision hoặc superseding decision |
| Dùng công cụ làm bằng chứng | “Đã mua SIEM/KMS/WAF” | Test control objective tại đường thực thi |
| Có link nhưng không có bằng chứng | Link ticket trống hoặc test đã stale | Test-run, artifact, policy revision và kết quả |
| Không có recovery | Restore tự làm sống lại quyền | Reapply revocations/deletions, kiểm gate |
| Status ACCEPTED ngay khi viết | Giả approval | Review và ghi nhận quyết định thật |

### Bản SDDR ngắn vẫn có thể tốt

Không cần ép mọi decision thành hàng chục trang. Với một vấn đề nhỏ, một record **2–4 trang** có context, alternatives, decision, consequences và testable gates có thể tốt hơn một bản dài lặp lại. Những quyết định có dữ liệu nhạy cảm, nhiều ranh giới, quyền cao hoặc dependency độc lập nên có nội dung sâu hơn.

**Chất lượng nằm ở tính ra quyết định và kiểm chứng**, không phải số dòng.

## 42. Checklist trước khi gửi SDDR đi review

### A. Mục tiêu và phạm vi

- [ ] Có một decision question rõ và có thể chọn phương án.
- [ ] Ghi ID, owner, reviewer, status, scope và phiên bản.
- [ ] Phân biệt facts, assumptions, constraints và unknowns.
- [ ] Có business objective, non-goals và out-of-scope.
- [ ] Nêu assets, classification, môi trường và tenant classes liên quan.
- [ ] Có trust-boundary/data-flow diagram bao quát queue, cache, storage, DR khi áp dụng.

### B. Nguy cơ và bất biến

- [ ] Threat scenarios có actor, attack path, tài sản và hậu quả cụ thể.
- [ ] Các security invariants là mệnh đề có thể test được.
- [ ] Least privilege và effective permission được chỉ rõ.
- [ ] Secure by default và fail secure có hành vi khi thiếu, invalid, unavailable.
- [ ] Defense in depth không chỉ dựa vào một gateway/middleware.
- [ ] Tất cả entrypoints quan trọng gồm API, worker, CLI, file delivery và recovery đã được xét.
- [ ] Có review bề mặt attack mới và đường bypass.

### C. Phương án và quyết định

- [ ] Nêu ít nhất các phương án thực sự có thể cân nhắc và phương án hiện trạng.
- [ ] So sánh trên cùng một bộ tiêu chí và hard gates.
- [ ] Ghi rõ lý do chọn, bỏ hoặc hoãn từng phương án.
- [ ] Quyết định có enforcement point, principal, resource, scope và policy semantics.
- [ ] Có trade-off về latency, availability, complexity, cost và vận hành.
- [ ] Rủi ro còn lại có owner, mức độ, mitigation và expiry khi cần.
- [ ] Không có ngoại lệ critical/high “tự phê duyệt” trái quy trình.

### D. Bằng chứng và vận hành

- [ ] Threat → invariant → control → test → evidence có thể lần theo.
- [ ] Negative/fault tests bao phủ revoke, timeout, replay và bypass.
- [ ] Evidence gắn build/policy/environment/principal hiện hành.
- [ ] Stale/skipped/unknown tests không bị đánh dấu pass.
- [ ] Audit/logging có provenance, retention và không chứa secrets/PII dư.
- [ ] Có rollout, canary, stop conditions, rollback và recovery gates.
- [ ] Có trigger review lại khi đổi topology/identity/data classification.
- [ ] Approval và lifecycle state phản ánh quyết định thật.

## 43. Mẫu xác nhận của reviewer: quyết định nào đã được chấp thuận?

Một biểu mẫu ghi nhận review tốt cần tách **nhận xét kỹ thuật, điều kiện và phê duyệt rủi ro**.

~~~yaml
review_record:
  sddr_id: "SDDR-EXPORT-008"
  reviewed_revision: "revision-under-review"
  system_environment_scope: "production + DR export-v2"
  security_review_outcome: "CHANGES_REQUIRED"
  findings:
    - id: "F-01"
      issue: "Revoke during Running not verified"
      severity: "high"
      owner: "Billing Platform"
      closure_evidence: "fault-injection test and storage check"
    - id: "F-02"
      issue: "Worker effective database grants not measured"
      severity: "high"
      owner: "Platform Security"
      closure_evidence: "runtime grants and negative query"
  risk_acceptance:
    requested: false
    authorized_approver: null
    expiry: null
  next_review_trigger: "findings closure + retest"
  approval_record: null
~~~

Đây là **review giả định chưa đạt**, không phải sự phê duyệt thực tế. Bản ghi cuối cùng có thể chuyển sang APPROVED/ACCEPTED chỉ khi có bằng chứng đóng findings và người có thẩm quyền thật xác nhận.

### Tách ba mốc thường bị nhầm

1. **Design accepted:** phương án có thể được triển khai với điều kiện cụ thể.
2. **Implementation verified:** phiên bản code/policy/runtime cụ thể đã qua các tests và gates.
3. **Production operationally accepted:** rollout có giám sát, runbooks và người chịu trách nhiệm; không có blocker thuộc phạm vi đã phê duyệt.

Một mốc không tự thay thế hai mốc còn lại. Nhất là design accepted không chứng minh mọi service đã cập nhật hoặc mọi tenant đã nhận đúng policy.

## 44. Đề bài nộp cuối: SDDR cho hệ thống bạn đang học

Để hoàn tất bài thực hành, hãy chọn **một** vấn đề trong hệ thống giả định hoặc bài tập của bạn:

1. Authorization cho một API export/download đa tenant.
2. Quản lý secret và audit việc đọc credential trong microservices.
3. Chính sách fail-secure khi Policy/KMS Service outage.
4. Phân quyền hỗ trợ vận hành (break-glass) và evidence.
5. Khôi phục một database với yêu cầu không làm sống lại dữ liệu đã xóa.

**Yêu cầu nộp:** một SDDR được tạo theo mẫu ở mục 31, có sơ đồ ranh giới tin cậy, ít nhất ba phương án, bảng threat–control mapping, tối thiểu sáu invariants test được, năm negative/fault tests, một residual risk register và rollout/recovery gates. Nếu có mục chưa biết, ghi **UNKNOWN + owner + kế hoạch xác minh**, không điền giả.

### Cách tự kiểm tra kết quả

Đặt mình vào vị trí một kỹ sư mới nhận hệ thống:

- Có hiểu vì sao lựa chọn này được đưa ra không?
- Có biết chỗ nào được phép truy cập và chỗ nào phải từ chối không?
- Có thể viết test để thử vượt quyền mà không đoán ý tác giả không?
- Có biết ai quyết định nếu một exception chưa xử lý không?
- Có biết phải dừng ở đâu nếu canary phát hiện false permit không?
- Có biết khi nào record hết hiệu lực và ai cập nhật không?

Nếu cả sáu câu hỏi có câu trả lời cụ thể và có bằng chứng/đường kiểm tra, record đã đạt mục tiêu **truyền đạt quyết định có thể kiểm chứng**.

## 45. Kết luận

**Viết Security Design Decision Record** là thực hành biến các nguyên tắc bảo mật thành **lựa chọn kiến trúc có trách nhiệm**. Một SDDR tốt không chỉ ghi “chọn B”: nó cho biết **mình bảo vệ tài sản nào, chống threat gì, tại trust boundary nào, vì sao B vượt A/C theo tiêu chí đã xác định, rủi ro nào còn lại và phải test gì trước khi đưa ra production**.

Trong ví dụ Northstar Ledger, bản ghi làm rõ quyền export phải được kiểm tra tại các thời điểm **enqueue, execute và download**; queue message không là nguồn cấp quyền; worker cần least-privilege data access; khi policy lỗi, xử lý phải fail secure; file private và audit phải có hợp đồng nhất quán; restore không được hồi sinh grants hoặc file đã thu hồi. Phương án được chọn chỉ có giá trị trong **phạm vi và giả định đã ghi**, còn việc được phê duyệt và triển khai đạt test là hai mốc khác nhau.

Hãy nhớ ba câu hỏi mỗi khi viết hoặc review một quyết định: **Lựa chọn này bảo vệ bất biến nào? Những phương án nào đã được cân nhắc và vì sao bị loại? Bằng chứng nào sẽ cho thấy quyết định vẫn đúng khi hệ thống, quyền hoặc dependency thay đổi?** Trả lời được bằng một record rõ ràng, có owner, tests và lifecycle chính là cách đưa **Secure Design Principles** từ khẩu hiệu vào kiến trúc vận hành.
