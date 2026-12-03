# Isolated worker

**Isolated worker** là một mẫu kiến trúc bảo mật trong đó những công việc có mức rủi ro cao, đầu vào không tin cậy hoặc quyền truy cập nhạy cảm được chuyển sang **môi trường thực thi có ranh giới cô lập rõ ràng**, thay vì chạy trực tiếp trong tiến trình phục vụ request hoặc cùng miền quyền với các thành phần quan trọng khác. Worker có thể xử lý tệp tải lên, giải mã media, tạo bản xem trước tài liệu, chạy tác vụ tính toán, trích xuất thông tin, kiểm tra mã nguồn hoặc giao tiếp với một công cụ bên thứ ba.

Giá trị của mẫu này không nằm ở việc “đưa tác vụ vào background” để hệ thống nhanh hơn. Điểm cốt lõi là **giảm đặc quyền và giới hạn tác động khi đầu vào, thư viện xử lý hoặc chính worker bị khai thác**. Một worker cô lập đúng nghĩa chỉ được nhận dữ liệu cần thiết, thực hiện hành động đã được phê duyệt, tiêu thụ lượng tài nguyên có giới hạn và xuất kết quả qua một kênh được kiểm soát.

Trong chương **Secure architecture patterns** của module **Secure Design Principles**, isolated worker hiện thực hóa các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, ranh giới tin cậy, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ hệ thống**. Cần xem worker là một miền có thể thất bại hoặc bị chiếm quyền; an toàn của nền tảng không được phụ thuộc vào giả định rằng code đang chạy trong worker luôn lành tính.

> **Nguyên tắc trung tâm:** cô lập có ý nghĩa khi một worker bị kiểm soát vẫn **không tự mở được quyền truy cập secret, dữ liệu tenant khác, control plane hoặc hệ thống nội bộ**, và không thể gây cạn tài nguyên chung vượt quá giới hạn đã đặt.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích isolated worker khác gì với **background job, thread pool, container thông thường và sandbox**.
2. Xây dựng threat model cho xử lý input không tin cậy, phân biệt mức độ rủi ro của dữ liệu, thư viện và code do bên ngoài cung cấp.
3. Thiết kế ranh giới **queue → dispatcher → sandbox/worker → output**, bao gồm xác thực nguồn, phân quyền trên job và tenant isolation.
4. Áp dụng phòng vệ nhiều lớp: process/container/VM isolation, filesystem, network egress, identity, secret, resource quota và runtime hardening.
5. Thiết kế **job capability** giới hạn phạm vi, thời hạn và quyền; tránh truyền raw credential hoặc tài khoản service có quyền rộng cho worker.
6. Ngăn **SSRF, đọc file trái phép, exfiltration, resource exhaustion, replay, poisoned output, stale authorization và dữ liệu còn sót**.
7. Xây dựng runbook, kiểm thử thoát sandbox, kiểm thử lỗi và tiêu chí đánh giá kiến trúc trước production.

## 1. Khi nào cần isolated worker?

Xét một hệ thống SaaS cho phép khách hàng tải lên tệp PDF để tạo bản xem trước. Một thư viện xử lý tài liệu phải đọc dữ liệu do khách hàng kiểm soát, có thể gặp tệp hỏng, chứa liên kết ngoài hoặc khai thác lỗ hổng parser. Nếu tác vụ này chạy **trong cùng tiến trình API** với token kết nối database, secret của nền tảng và quyền truy cập mạng nội bộ, việc khai thác parser có thể vượt xa phạm vi một tài liệu.

Phương án tách thành isolated worker:

1. API xác thực người dùng, kiểm tra tenant, loại hành động, quota và kích thước tải lên.
2. Tệp được lưu vào vùng **quarantine**, chưa được công bố như tài liệu đáng tin.
3. API ghi một job có phạm vi xác định: tenant, tệp đầu vào, loại xử lý, thời hạn và định dạng output cho phép.
4. Scheduler/dispatcher đưa job vào môi trường cô lập với **quyền đọc đúng tệp đó** và quyền ghi đúng vùng output tạm.
5. Worker xử lý trong giới hạn CPU, RAM, thời gian, filesystem và network; không có đặc quyền quản trị nền tảng.
6. Thành phần ngoài sandbox kiểm tra kết quả, cập nhật trạng thái job và chỉ công bố output sau khi vượt các điều kiện cần thiết.
7. Môi trường thực thi và dữ liệu tạm được hủy hoặc làm sạch theo quy trình, còn bằng chứng vận hành/audit cần thiết được giữ tại miền bảo vệ.

Nếu worker bị khai thác, mục tiêu không phải “bảo đảm tuyệt đối không có chuyện gì xảy ra”, mà là **giữ blast radius đủ nhỏ và có khả năng phát hiện, chặn, thu hồi và phục hồi**.

### 1.1. Những trường hợp sử dụng điển hình

| Tác vụ | Nguồn nguy cơ | Vì sao cần cô lập? |
|---|---|---|
| Chuyển đổi PDF/Office, render ảnh hoặc video | File không tin cậy, parser phức tạp | Lỗ hổng thực thi mã, tệp chứa payload bất thường, tiêu thụ tài nguyên lớn |
| Giải nén và quét archive | Archive lồng, đường dẫn và metadata không tin cậy | Zip bomb, path traversal, disk exhaustion |
| Thực thi code do người dùng cung cấp | Code là đối tượng không tin cậy | Tấn công trực tiếp syscall, filesystem, network và runtime |
| Xử lý webhook hoặc artifact từ đối tác | Input và thông tin đích ngoài kiểm soát | Payload độc hại, SSRF và dữ liệu vượt scope |
| Tạo báo cáo hoặc export khối lượng lớn | Query đắt tiền, dữ liệu nhạy cảm | Giới hạn tài nguyên, quyền DB, phạm vi tenant và egress |
| Tự động phân tích source/package | Repository hoặc dependency chưa kiểm chứng | Script build/plugin có thể chạy code tùy ý |
| Chạy plugin hoặc extension | Nhà phát triển bên ngoài | Plugin có thể cố đọc dữ liệu chủ hoặc truy cập API nội bộ |
| Xử lý nội dung email/web | HTML, attachment, link ngoài | Fetch ngoài ý muốn, parser vulnerability, exfiltration |

**Lưu ý:** không phải mọi background job đều cần VM riêng. Mức cô lập phải được lựa chọn dựa trên **threat model và hậu quả nếu worker bị chiếm**, nhưng một công việc chạy nền thông thường cũng không mặc nhiên an toàn vì đã rời request thread.

## 2. Phân biệt background worker, sandbox và isolated worker

| Kiểu thực thi | Tính chất chính | Điểm yếu nếu không có lớp bảo vệ |
|---|---|---|
| **Thread trong API process** | Chạy bất đồng bộ cùng process | Chung memory, credential, filesystem, network, blast radius lớn |
| **Process riêng cùng host** | Có PID/address space riêng | Có thể vẫn dùng cùng user, secret, mount và network; lỗ hổng OS ảnh hưởng chung |
| **Container riêng** | Namespaces/cgroups và cấu hình filesystem, capability | Thường chia sẻ host kernel; cấu hình đặc quyền hoặc mount rộng có thể phá cô lập |
| **Sandboxed container** | Container với syscall filter, no-root, network/FS policy mạnh hơn | Không tự chống mọi kernel escape hoặc thông tin qua tài nguyên chung |
| **VM hoặc microVM tạm thời** | Cô lập bằng hypervisor, kernel guest riêng tùy công nghệ | Vẫn cần bảo vệ host, device, network, image, attestation, lifecycle và quyền API |
| **Execution service riêng có policy** | Kết hợp scheduler, sandbox, identity, isolation, audit | Nếu cấp token/egress rộng vẫn có thể bị lợi dụng |

**Container không đồng nghĩa với security boundary đủ mạnh cho mọi loại code đối địch.** Nếu hệ thống nhận **mã tùy ý do người dùng không tin cậy cung cấp**, cần đánh giá VM/microVM hoặc sandbox có giả định cô lập mạnh hơn, máy chủ/cluster tách biệt, và những biện pháp bổ sung tùy rủi ro. Việc lựa chọn phụ thuộc hệ điều hành, runtime, cấu hình, threat model và khả năng vận hành.

**Isolated worker là mẫu kiến trúc tổng thể**, còn container, VM, seccomp hoặc queue chỉ là những công cụ để thực hiện mẫu đó. Tạo một Pod mới nhưng mount host filesystem, nhận cluster-admin token và có egress vô hạn **không đạt mục tiêu cô lập**.

## 3. Xác định tài sản và ranh giới tin cậy

Trước khi chọn runtime, hãy liệt kê những gì worker **có thể bị khai thác để đạt tới**:

- **Dữ liệu:** file đầu vào, tài liệu của tenant khác, kết quả xử lý, cache và backup.
- **Danh tính:** service account, credentials cloud, API key, token, certificate, session.
- **Control plane:** API Kubernetes, hệ thống deploy, cấu hình IAM, secret manager.
- **Mạng:** metadata service, database nội bộ, admin endpoint, cloud APIs, Internet.
- **Tài nguyên:** CPU, RAM, disk, file descriptor, process/PID, network bandwidth.
- **Kênh kết quả:** output file, metadata, error message, log, trace, audit.
- **Những workload khác:** process cùng node, tenant khác, worker cùng pool, pipeline xử lý tiếp.

### 3.1. Kiến trúc tham khảo

```mermaid
flowchart TD
    U["Client / người dùng"] --> API["Public API: Authn + Authz + Quota"]
    API --> QIN[("Quarantine Object Store")]
    API --> JOB[("Job DB + Audit/Outbox")]
    JOB --> B["Authenticated Queue"]
    B --> D["Dispatcher / Scheduler"]
    D --> CTRL["Trusted Worker Control Plane"]
    CTRL --> W["Ephemeral Isolated Worker"]
    W --> IN["Scoped Read: input artifact"]
    W --> OUT["Scoped Write: temporary output"]
    QIN --> IN
    OUT --> VAL["Independent Output Validator"]
    VAL --> PUB[("Approved Result Store")]
    VAL --> JOB
    JOB --> API
    API --> U
```

**Cảnh báo về trust boundary:** dispatcher/scheduler, hệ thống IAM và bộ kiểm tra output thuộc miền có độ tin cậy cao hơn worker đang xử lý dữ liệu độc hại. Worker không được có quyền **tự sửa định nghĩa job, cấp thêm capability, tạo Pod đặc quyền hoặc tự công bố output**.

### 3.2. Bản đồ ranh giới

| Ranh giới | Dữ liệu đi qua | Quyết định cần xác minh |
|---|---|---|
| Client → API | File, hành động, tùy chọn | User có quyền, input hợp lệ, tenant/quota |
| API → Quarantine | File chưa được tin cậy | Storage private, kích thước, checksum, phân loại |
| API → Job DB/queue | Job metadata | Actor/scope từ server, không tin client tự khai |
| Queue → Dispatcher | Job ID hoặc event | Producer identity, event type, schema, idempotency |
| Dispatcher → Worker | Tệp, profile runtime và capability | Đúng job, tenant, thời hạn, loại xử lý, image |
| Worker → Storage/network | Read input, write output | Least privilege, egress allowlist hoặc no egress |
| Worker → Validator | Artifact/output chưa tin cậy | Content validation, size, filename, schema, scanning theo yêu cầu |
| Validator → Public result | Kết quả đã kiểm tra | Không vượt tenant, đúng loại output và policy |
| Telemetry → Monitoring | Log/trace và trạng thái | Không raw token, hạn chế dữ liệu, audit kết quả |

## 4. Threat model: giả sử worker bị chiếm

Một isolated worker cần được review với giả định **code trong worker có thể thực thi hành động tùy ý trong phạm vi các quyền đã cấp**. Điều đó mô hình hóa được nhiều trường hợp parser bị khai thác hoặc plugin/code đối địch.

| Mối đe dọa | Cách khai thác có thể xảy ra | Hậu quả | Kiểm soát ưu tiên |
|---|---|---|---|
| **Privilege escalation** | Container có quyền cao, mount host, kernel vulnerability | Chiếm node hoặc control plane | Sandbox profile, non-root, không privileged, runtime/host patch |
| **Credential theft** | Worker đọc token từ env, file, metadata | Gọi API ngoài phạm vi job | Không cấp secret không cần, capability TTL/scope, chặn metadata |
| **Cross-tenant data leak** | Worker đọc shared bucket, DB hoặc cache rộng | Lộ dữ liệu tenant khác | Job-level storage capability, tenant isolation, validate output |
| **Network exfiltration/SSRF** | Tệp làm parser fetch URL nội bộ/Internet | Gửi dữ liệu ra ngoài hoặc quét mạng | Egress deny/allowlist, DNS controls, không tin URL tùy ý |
| **Resource exhaustion** | Archive bomb, vòng lặp, fork, allocation | Cạn CPU/RAM/disk/PID, ảnh hưởng worker khác | Resource limit, timeout, quotas, concurrency và cleanup |
| **Output poisoning** | Worker trả HTML/script hoặc file sai nội dung | XSS, thực thi mã downstream hoặc phát tán dữ liệu | Output schema, sanitizer/validator, content disposition |
| **Log/telemetry leak** | Dump body, stack, env hoặc token | Credential/PII xuất hiện trong observability | Structured allowlist, scrub, quyền truy cập hẹp |
| **Message replay/forgery** | Job bị gửi lặp hoặc sửa metadata | Thực thi thêm hoặc trái scope | Producer authn, signed/bound job reference, idempotency |
| **Persistence** | Cài mã vào image, volume hoặc cache | Ảnh hưởng những job về sau | Ephemeral instance, immutable image, scrub volume, provenance |
| **Lateral movement** | Worker gọi service nội bộ hoặc socket runtime | Chiếm các service khác | Namespace/network/IAM isolation, không mount container socket |

### 4.1. Điểm mấu chốt của threat model

Không chỉ hỏi “worker có bị hack không?” mà phải hỏi **sau khi bị hack nó có thể làm được gì**, *và hệ thống có kiểm tra lại những lời khai của nó không?* Với code adversarial, không thể dùng lời hứa “plugin chỉ dùng API được cung cấp” thay cho biện pháp giới hạn syscall, storage, network và credential thực tế.

## 5. Giới hạn quyền: job capability thay vì service account toàn quyền

Đặc quyền tối thiểu trong isolated worker là **quyền đúng việc, đúng dữ liệu, đúng thời hạn**. Nên phân biệt:

1. **User authorization:** người dùng có quyền yêu cầu chuyển đổi tệp hoặc xuất dữ liệu.
2. **Dispatcher authorization:** thành phần điều phối được phép cấp một môi trường xử lý với policy nhất định.
3. **Worker authorization:** worker được phép đọc artifact A, ghi artifact B và hoàn tất **job J**, không có quyền tự chọn job hoặc tenant khác.
4. **Result publication authorization:** chỉ thành phần tin cậy được phép công bố file sau khi xác minh.

Một worker có thể được cấp **capability giới hạn phạm vi** như token nội bộ, signed URL đúng object, identity có điều kiện hoặc một cơ chế truy cập qua proxy đã xác thực. **Capability không mặc định vô hại**: nếu là bearer credential, ai lấy được nó có thể dùng quyền trong hạn, nên vẫn cần bảo vệ kênh, TTL, scope và chống lạm dụng.

### 5.1. Job envelope minh họa

```json
{
  "schema_version": 1,
  "job_id": "job-7c3d",
  "job_type": "pdf.render.preview",
  "tenant_id": "tenant-alpha",
  "submitted_by": "user:17",
  "input_object_id": "quarantine/artifact-108",
  "output_object_id": "temp/job-7c3d/result",
  "input_digest": "sha256:<digest>",
  "policy_profile": "untrusted-document-v3",
  "expires_at": "2026-12-03T05:30:00Z",
  "max_output_bytes": 10485760,
  "correlation_id": "corr-82a1",
  "attempt": 1
}
```

**Đây là ví dụ hợp đồng dữ liệu, không phải chứng cứ xác thực.** Một trường `tenant_id` hoặc `submitted_by` trong JSON không tự có authority. Dispatcher cần nạp job từ kho tin cậy, xác thực producer, kiểm tra job state/owner và chỉ cấp quyền sau khi policy phù hợp.

### 5.2. Những quyền không nên đưa vào worker xử lý input đối địch

- Token quản trị Kubernetes, cluster-admin hoặc quyền tạo Pod tùy ý.
- Credential dài hạn có quyền đọc toàn bộ bucket/tài khoản cloud.
- Quyền truy cập production database nếu đầu việc chỉ cần một file.
- Token truy cập hệ thống CI/CD, secret manager hoặc IAM không liên quan.
- Docker/containerd socket, hostPID, hostPath, quyền mount filesystem tùy ý.
- Network egress rộng, nhất là tới metadata service, control plane và mạng quản trị.
- Quyền ghi trực tiếp vào vùng public artifact hoặc audit store.

Nếu worker bắt buộc cần một quyền nhạy cảm, hãy giới hạn bằng **service trung gian chuyên biệt có chính sách** hoặc một workflow điều phối tin cậy, thay vì đưa credential toàn quyền xuống sandbox.

## 6. Cô lập tiến trình, kernel và hệ điều hành

Isolated worker có thể dùng process, container, sandbox chuyên biệt, VM hoặc microVM. Quyết định phải phù hợp với mức độ tin cậy của code thực thi.

### 6.1. Mức cô lập theo rủi ro

| Đầu vào/workload | Rủi ro đáng chú ý | Hướng cô lập cần đánh giá |
|---|---|---|
| Job nội bộ từ mã ứng dụng đã kiểm thử | Lỗi logic, DoS do dữ liệu | Process/container riêng + quota + IAM tối thiểu |
| Parser xử lý file khách hàng | Parser exploit, file bomb, URL fetch | Sandbox/container hardened; giới hạn filesystem/network; xem xét node riêng |
| Plugin của đối tác đã ký nhưng chưa đủ tin | Code bên thứ ba, supply chain | Sandbox có profile mạnh; đánh giá VM/microVM, egress, token giới hạn |
| Code do người dùng tùy ý cung cấp | Hành vi cố ý đối địch, kernel attack, side channel | VM/microVM hoặc giải pháp isolation mạnh theo threat model; node/tenant separation |
| Dữ liệu cực nhạy cảm và yêu cầu cô lập cao | Cross-tenant leak, host compromise | Môi trường dedicated/isolated theo rủi ro, kiểm soát mật mã và kiểm chứng độc lập |

**Không có bảng trên bảo đảm tuyệt đối.** Ví dụ microVM giảm một số rủi ro chia sẻ kernel với host nhưng vẫn có hypervisor, device emulation, shared service, image và control plane cần bảo vệ. Các giả định về cô lập phải được kiểm thử và cập nhật theo nền tảng thực tế.

### 6.2. Các biện pháp OS/runtime

- Chạy **non-root** và không cho tự leo đặc quyền (khi runtime hỗ trợ).
- Hạn chế Linux capabilities theo mức thực tế; thường khởi đầu từ **drop all**.
- Dùng **seccomp** để hạn chế tập syscall; cân nhắc AppArmor/SELinux hoặc sandbox cơ chế tương đương.
- Không cấp `privileged`; không mount host filesystem, container runtime socket hoặc device nếu không được phê duyệt.
- Tách PID/user/mount/network namespaces theo khả năng runtime; không dùng hostNetwork/hostPID tùy tiện.
- Chỉ cho phép filesystem đọc/ghi ở vùng tạm cần thiết, áp quota.
- Dùng image tối giản, phiên bản cố định và quy trình cập nhật/kiểm tra nguồn.
- Xóa instance sau job hoặc sau số lần xử lý đã quy định; không để môi trường chạy vô hạn với trạng thái tồn đọng.

**Chạy non-root không phải sandbox hoàn chỉnh.** Một process không có root vẫn có thể đọc mọi file mà UID của nó có quyền, sử dụng credential được cấp hoặc gửi dữ liệu qua network egress cho phép.

## 7. Filesystem: input chỉ đọc, output có kiểm soát, temp hữu hạn

Một worker chuyển đổi tài liệu thường không cần thấy toàn bộ thư mục ứng dụng hoặc toàn bộ bucket của tenant. Mô hình tối thiểu:

```text
/input/
  document.bin            # chỉ đọc, checksum đã ghi trong job
/work/
  ...                     # writable tạm, giới hạn dung lượng
/output/
  result.bin              # writable đúng một vùng output

Không mount:
  host filesystem
  ~/.aws, kubeconfig, service account token không cần thiết
  thư mục dữ liệu tenant khác
  logs và secret của control plane
```

### 7.1. Những đường tấn công qua file

| Nguy cơ | Cách kiểm soát |
|---|---|
| Path traversal: `../../...` | Không dùng tên file client làm absolute path; canonicalize và giới hạn directory, chặn symlink escape |
| Archive có symlink/hardlink | Kiểm tra entry path và link target trước extract; không ghi ngoài workspace |
| Zip bomb/decompression bomb | Giới hạn dung lượng giải nén, số file, độ sâu, tỷ lệ nén và thời gian |
| Tệp với magic bytes khác extension | Kiểm tra nội dung/định dạng phù hợp; không tin extension hoặc MIME từ client |
| Ghi file executable thay cho preview | Output validator, loại/extension/Content-Type/Content-Disposition theo policy |
| Filesystem đầy | Ephemeral storage quota, inode/file count và cleanup |
| Dữ liệu còn sót giữa job | Ephemeral workspace, cách ly volume, xóa theo lifecycle đã xác minh |
| Thay input trong lúc xử lý | Immutable object version, digest hoặc snapshot đúng job |

Nếu worker sử dụng công cụ dòng lệnh bên thứ ba, không ghép input vào shell command tùy ý. Dùng API thực thi với danh sách argument, giới hạn môi trường và không cho phép parser điều khiển đường dẫn output ngoài phạm vi.

### 7.2. Chuẩn hóa danh tính artifact

Một file nên có ID nội bộ hoặc object version được tạo ở phía server, không trực tiếp dựa vào `filename` của người dùng. Input từ quarantine được tham chiếu tới **một object đã được xác thực chủ sở hữu, kích thước, digest và tenant**. Nếu cần signed URL, nên giới hạn object, operation, TTL và kênh truyền; không ghi URL chứa credential vào log.

## 8. Network: mặc định deny egress khi có thể

Worker xử lý PDF có thể không cần outbound Internet. Khi network egress được mở rộng, một parser có lỗ hổng hoặc code đối địch có thể:

- Gửi dữ liệu tới endpoint bên ngoài.
- Truy cập service nội bộ, control plane hoặc cloud metadata endpoint.
- Thực hiện SSRF thông qua URL trong tài liệu.
- Dò mạng hoặc sử dụng kênh DNS để truyền dữ liệu.
- Liên hệ kho update/plugin không được phê duyệt.

**Mặc định an toàn:** nếu tác vụ không cần network, **không cấp network**. Nếu cần, giới hạn đến endpoint/port/protocol được duyệt, qua egress proxy có xác thực và chính sách khi phù hợp.

### 8.1. Những điểm cần kiểm tra

1. Worker có thể gọi `localhost`, node IP, metadata service hoặc mạng nội bộ không?
2. Các URL chứa redirect có bị chuyển sang IP/private range khác sau khi kiểm tra không?
3. DNS resolution, CNAME và rebind có thể thay đổi đích thực tế không?
4. Có cho outbound DNS trực tiếp không, và có khả năng exfiltration qua DNS không?
5. Có kết nối tới vendor cần thiết mà không cấp egress toàn Internet được không?
6. Network isolation có được **thực thi bởi hạ tầng** hay chỉ là quy ước “worker không nên gọi URL đó”?
7. Khi egress proxy lỗi, worker có đường fallback không kiểm soát không?

Đừng đặt toàn bộ phòng vệ SSRF vào một regex chặn chuỗi `127.0.0.1`. Cần bảo vệ theo **địa chỉ đích thực tế, chuyển hướng, DNS và network policy**, đặc biệt khi workload được phép xử lý URL do user cung cấp.

### 8.2. Hạn chế của NetworkPolicy

Trong Kubernetes, `NetworkPolicy` tiêu chuẩn chủ yếu mô tả chính sách kết nối ở mức L3/L4 (IP/port) và phụ thuộc CNI hỗ trợ thực thi. Nó **không tự là giải pháp kiểm soát HTTP URL, DNS rebind hay toàn bộ egress**. Cần kiểm chứng CNI, chính sách DNS, node/metadata access, network path thực tế, service mesh/egress gateway và các cơ chế bên ngoài khi phù hợp.

## 9. Kiểm soát tài nguyên: isolated worker cũng là ranh giới Availability

Một tệp nhỏ có thể yêu cầu giải nén hàng gigabyte, tạo vô số đối tượng hoặc khiến parser lặp. Cần giới hạn:

| Tài nguyên | Chính sách |
|---|---|
| CPU | CPU limit/quota, thời gian CPU hoặc deadline theo job |
| Memory | Hard limit, giám sát OOM, cleanup khi vượt |
| Wall-clock time | Job deadline, hủy worker và đánh dấu trạng thái lỗi |
| Process/thread/PID | PID limit, không cho fork bomb ảnh hưởng host |
| File descriptor | Giới hạn socket, handle và file mở |
| Ephemeral storage | Limit dung lượng, inode, số file, kích thước output |
| Network | Không egress hoặc giới hạn endpoint, băng thông và request rate |
| Queue | Hạn mức job theo tenant, độ sâu hàng đợi và concurrency |
| Output | Số file/kích thước/định dạng đầu ra, tránh phản hồi quá lớn |

### 9.1. Quota theo tenant và theo loại job

Một worker bị lạm dụng không nên làm cạn cả pool:

- Giới hạn số job đang chạy/đang chờ của mỗi tenant hoặc principal.
- Tách pool cho job không tin cậy với pool của control plane/critical workloads.
- Áp dụng backpressure khi queue đầy, không tạo lượng lớn sandbox instance không giới hạn.
- Có retry budget và exponential backoff; **không retry vô hạn** các file hỏng luôn gây crash.
- Theo dõi CPU, memory, OOM, timeout, disk và queue lag theo loại job nhưng tránh metric label có cardinality vô hạn.

Nếu không thể thực thi resource limit ở một nền tảng, không ghi trong kiến trúc rằng giới hạn ấy đã được bảo đảm; cần test thật và dùng thêm cấp giới hạn khác.

## 10. Cấu hình Kubernetes minh họa cho worker

Một Pod có thể được harden ở nhiều lớp. Ví dụ sau trình bày **ý tưởng cấu hình**, không phải cấu hình hoàn chỉnh đủ để triển khai production:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: isolated-render-job-demo
  namespace: document-worker
spec:
  ttlSecondsAfterFinished: 1800
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      # serviceAccountName đặt riêng với quyền tối thiểu nếu cần.
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: renderer
          image: registry.example.invalid/renderer@sha256:REPLACE_WITH_REAL_DIGEST
          imagePullPolicy: IfNotPresent
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
              ephemeral-storage: "128Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
              ephemeral-storage: "512Mi"
          volumeMounts:
            - name: work
              mountPath: /work
      volumes:
        - name: work
          emptyDir:
            sizeLimit: "512Mi"
```

**Lưu ý quan trọng về ví dụ:**

- Image digest chỉ là chỗ giữ, phải thay bằng artifact tin cậy có provenance được kiểm tra; bảo đảm application có thể ghi những thư mục cần thiết khi root filesystem chỉ đọc.
- Job manifest **không tự tạo network isolation**; cần NetworkPolicy/CNI/egress control đã được xác minh, namespace và quyền scheduler phù hợp.
- `automountServiceAccountToken: false` giảm nguy cơ token mount mặc định, nhưng không chặn mọi đường tới metadata service hoặc credential được cấp bằng cách khác.
- Ví dụ không tự triển khai permission cho input/output, không có kiểm tra tenant/job capability, không bảo đảm chống container escape và không có giới hạn PID trên mọi nền tảng.
- `emptyDir` có giới hạn dung lượng theo cấu hình nhưng vẫn phải đánh giá áp lực ephemeral storage/node và vòng đời dọn dữ liệu.
- `ttlSecondsAfterFinished` là cơ chế dọn Job object theo controller, không chứng minh dữ liệu ở mọi kho lưu, log hoặc backup đã được xóa.
- Với code đối địch hoặc tenant có yêu cầu cô lập cao, **Pod hardening đơn thuần có thể chưa đủ**; cân nhắc sandbox runtime/VM, worker node riêng và các lớp hạ tầng khác.

### 10.1. Phân tách giữa worker và hệ điều phối

**Dispatcher** mới là thành phần có quyền yêu cầu scheduler tạo worker, cấp scope/tài nguyên và thay trạng thái job. Worker không cần token có quyền tạo Deployment/Pod hoặc sửa NetworkPolicy. Nếu phải dùng Kubernetes API cho một bước nghiệp vụ, nên dùng service trung gian có kiểm soát, không mount token cluster rộng xuống code xử lý input đối địch.

## 11. Queue, job lifecycle và tính xác thực của lệnh

Một worker được cô lập tốt nhưng nhận job giả vẫn có thể tạo tác động trái phép trong phạm vi quyền được cấp. Vì thế, luồng queue cần:

1. **Producer authentication:** service nào được phát loại job này?
2. **Authorization:** user thực sự có quyền trên input/resource nào?
3. **Durable job state:** job ID, tenant, loại xử lý, version, TTL, trạng thái.
4. **Schema validation:** không tin mọi field từ message, đặc biệt đường file, network URL, output location.
5. **Idempotency:** một lệnh không bị xử lý nhiều lần ngoài hợp đồng.
6. **Lease/claim:** nhiều worker không đồng thời xử lý cùng job nếu không được thiết kế.
7. **Outcome/audit:** nhận lệnh, bắt đầu, hoàn tất, thất bại, bị hủy và công bố kết quả phải được phân biệt.

### 11.1. State machine

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> VALIDATED: Authn/Authz + Quota
    SUBMITTED --> REJECTED: Invalid / Denied
    VALIDATED --> QUEUED: Durable job recorded
    QUEUED --> RUNNING: Scoped lease issued
    RUNNING --> VALIDATING_OUTPUT: Worker completed processing
    RUNNING --> FAILED: Timeout / Crash / Policy failure
    RUNNING --> CANCEL_PENDING: Cancel requested
    CANCEL_PENDING --> CANCELLED: Worker stopped + state reconciled
    VALIDATING_OUTPUT --> COMPLETED: Validator accepts
    VALIDATING_OUTPUT --> REJECTED_OUTPUT: Unsafe / Invalid artifact
    FAILED --> QUEUED: Retry within policy
    COMPLETED --> [*]
    REJECTED --> [*]
    REJECTED_OUTPUT --> [*]
    CANCELLED --> [*]
```

Sơ đồ **minh họa**, không thay thế state machine nghiệp vụ cụ thể. Đặc biệt, `worker exits with code 0` chưa chứng minh output đáng tin hoặc đã công bố đúng tenant.

### 11.2. Retry và xử lý lặp

Queue có thể giao cùng message nhiều lần; worker có thể hoàn tất ghi artifact nhưng crash trước khi ack. Cần:

- Idempotency theo **job ID + operation + input digest/version**, gắn đúng tenant và thông số.
- Output location hoặc publication record được cấp bởi dispatcher, không cho worker tự ghi đè artifact của job khác.
- Conditional update theo job version/lease epoch để ngăn worker cũ ghi trạng thái sau khi lease đã bị thu hồi.
- Retry budget và phân loại lỗi tạm thời/lỗi dữ liệu cố định.
- Không sử dụng `event_id` đơn lẻ để suy rằng không có tác động lặp nếu cùng command có thể tạo event ID mới.

## 12. Authorization không được bị đóng băng vô hạn sau khi job được nhận

Job có thể chờ nhiều phút hoặc nhiều giờ. Trong khoảng đó, người dùng có thể bị khóa, role bị thu hồi, input bị xóa hoặc policy thay đổi. Cần định nghĩa:

| Loại job | Khả năng giữ grant ban đầu | Điều kiện cần cân nhắc |
|---|---|---|
| Resize ảnh công khai, dữ liệu rủi ro thấp | Có thể tiếp tục theo grant có TTL | Input/output và quota đã được kiểm chứng |
| Render tài liệu nhạy cảm | Cần đánh giá quyền truy cập và thời hạn trước khi công bố | Tenant, tài liệu bị thu hồi, chia sẻ đã hết hạn |
| Xuất dữ liệu cá nhân hàng loạt | Thường cần kiểm tra quyền và data policy hiện hành tại điểm thực thi/công bố | Scope, volume, purpose, retention, audit |
| Chạy code bên ngoài | Không nên kế thừa quyền user rộng | Sandbox độc lập, không cấp raw credential |
| Job xóa hoặc thay đổi tiền/quyền | Yêu cầu trạng thái và quyền còn hợp lệ theo chính sách | Không commit sau revoke hoặc transition sai |

Không có quy tắc “mọi job luôn reauthorize ở mọi dòng code”. Nhưng **phạm vi và hạn của quyết định phải được ghi rõ**, các thao tác nhạy cảm phải dùng nguồn thẩm quyền đủ mới và worker không được tự chọn coi grant cũ là vĩnh viễn.

## 13. Mã giả: API tạo job và Dispatcher phát capability

Ví dụ sau trình bày **hai vai trò tin cậy tách biệt**. API sở hữu authorization người dùng; dispatcher có quyền cấp một worker có phạm vi cụ thể. Worker chỉ nhận đầu vào đã được lựa chọn.

### 13.1. Nhận yêu cầu và lưu job an toàn

```typescript
// Pseudocode: các hàm domain/identity/storage cần được triển khai.
async function submitPreview(
  principal: VerifiedPrincipal,
  input: { artifactId: string; idempotencyKey: string }
) {
  const artifact = await artifactStore.findByTenant({
    artifactId: input.artifactId,
    tenantId: principal.tenantId
  });
  if (!artifact) return forbidden();

  const decision = await policy.evaluate({
    subject: principal,
    action: "document.preview.create",
    resource: artifact
  });
  if (decision.effect !== "Permit") {
    return decision.effect === "Deny"
      ? forbidden()
      : serviceUnavailable();
  }

  const validated = validateUntrustedArtifactMetadata(artifact);
  const commandKey = scopedIdempotencyKey(
    principal, validated, input.idempotencyKey
  );

  const job = await jobDb.transaction(async (tx) => {
    const previous = await tx.jobs.findByCommandKey(commandKey);
    if (previous) return previous;

    const created = await tx.jobs.insert({
      tenantId: principal.tenantId,
      actorId: principal.id,
      operation: "document.preview.create",
      inputObjectId: validated.objectId,
      inputVersion: validated.version,
      inputDigest: validated.digest,
      policyProfile: "untrusted-document-v3",
      state: "QUEUED",
      expiresAt: computeLimitedExpiry()
    });
    await tx.outbox.insert({
      eventType: "document.preview.queued",
      jobId: created.id,
      tenantId: principal.tenantId
    });
    return created;
  });

  return accepted({ jobId: job.id, state: "QUEUED" });
}
```

**Đây là mã giả không chạy độc lập**. Trong triển khai thật, cần unique constraint và transaction isolation cho idempotency, validation kích thước/digest và quota, authorization theo trạng thái, audit và chống request giả mạo. Tên file/tenant/client-supplied ID không được trở thành nơi cấp quyền nếu chưa kiểm chứng ở nguồn có thẩm quyền.

### 13.2. Cấp quyền theo job, không đưa token API vào worker

```typescript
async function dispatchJob(
  dispatcher: TrustedDispatcher,
  jobId: string
) {
  const job = await jobDb.claimQueuedJobWithLease(jobId);
  if (!job) return;

  await requireDispatcherCanRun(dispatcher, job.policyProfile);
  await requireJobStillEligible(job);  // TTL, quota, revocation khi cần

  const readGrant = await storage.issueScopedReadGrant({
    objectId: job.inputObjectId,
    objectVersion: job.inputVersion,
    tenantId: job.tenantId,
    expiresAt: shortExpiry()
  });
  const writeGrant = await storage.issueScopedWriteGrant({
    objectId: approvedTempOutputPath(job.id),
    tenantId: job.tenantId,
    maxBytes: maxOutputFor(job.policyProfile),
    expiresAt: shortExpiry()
  });

  await runtime.launchIsolatedInstance({
    imageDigest: trustedImageFor(job.policyProfile),
    profile: job.policyProfile,
    jobId: job.id,
    leaseEpoch: job.leaseEpoch,
    inputGrant: readGrant,
    outputGrant: writeGrant,
    noGeneralCloudCredentials: true
  });
}
```

Cấp read/write grant theo object cụ thể không thay thế việc cấu hình runtime và network. Nếu capability là bearer token hoặc presigned URL, cần tránh đưa nó vào log, error report, environment được sao chép không kiểm soát; cân nhắc đưa qua kênh một lần hoặc sidecar/proxy theo threat model.

### 13.3. Nguyên tắc xử lý kết quả

```typescript
async function completePreview(
  trustedValidator: TrustedValidator,
  jobId: string,
  workerReport: UntrustedWorkerReport
) {
  const job = await jobDb.load(jobId);
  requireValidLeaseAndProducer(job, workerReport);
  const output = await tempStore.readForJob(job.id);

  // Đọc lại nguồn tin cậy và kiểm tra output trước publish.
  await validateOutputAgainstContract(output, {
    expectedType: "image/png",
    maxBytes: 10_485_760,
    maxFiles: 1
  });
  await ensurePublicationStillAuthorized(job);

  await publishThroughTrustedService({
    tenantId: job.tenantId,
    jobId: job.id,
    artifact: output
  });
  await recordVerifiedCompletion(job);
}
```

Worker report là **lời khai**, không phải kết quả đã xác thực. Từng thao tác publish, state transition và audit cần thiết phải được thiết kế idempotent, xử lý partial failure và race; ví dụ trên chỉ minh họa ranh giới kiểm soát.

## 14. Output từ sandbox vẫn là dữ liệu không tin cậy

Một lỗi kiến trúc thường gặp là tin output của worker vì “nó được tạo bởi code của chúng ta”. Nếu worker xử lý nội dung độc hại và có thể bị khai thác, output có thể cố gắng:

- Ghi file ngoài đường dẫn đã cấp.
- Trả HTML/JS khi hệ thống mong chờ ảnh, tạo nguy cơ XSS.
- Chèn đường dẫn hoặc metadata kích hoạt SSRF ở bước sau.
- Gửi nội dung thuộc tenant khác nếu quyền đọc đã bị lạm dụng.
- Đưa dữ liệu nhạy cảm vào tên file, exception hoặc thumbnail.
- Ghi byte stream cực lớn làm nghẽn validator và storage.

### 14.1. Các lớp xác minh output

| Lớp | Kiểm tra |
|---|---|
| Identity/provenance | Output gắn đúng job, lease và nguồn runtime |
| Kích thước/số lượng | Không vượt max bytes, số file, độ phân giải, số trang |
| Format | Magic bytes, decoder an toàn, MIME thực tế, schema |
| Nội dung | Loại bỏ metadata nhạy cảm nếu cần, quét theo policy, không cho active content |
| Storage | Đường dẫn private, tenant scope, không ghi đè object khác |
| Publication | Reauthorization khi policy yêu cầu, Content-Type và Content-Disposition đúng |
| Audit | Ghi published/failed, không dùng exit code 0 như bằng chứng duy nhất |

Tùy mục tiêu, có thể dùng **validator riêng trong miền quyền khác** hoặc một quy trình tái mã hóa output (*decode → transform → encode*) bằng công cụ được kiểm tra. Nhưng validator cũng xử lý dữ liệu không tin cậy: nó cần resource limit và defense in depth riêng.

## 15. Dữ liệu tạm và tính riêng tư giữa các job

Worker chạy một job rồi nhận job khác có thể để lại:

- File tạm, cache parser, font/cache browser, thumbnail, artifact ẩn.
- Mảnh dữ liệu trong memory và swap; key/token chưa bị làm sạch.
- Log và crash dump chứa dữ liệu đã giải mã.
- Queue message, environment hoặc trạng thái global.
- Socket hoặc process con tiếp tục sống sau job.

Vì vậy, với dữ liệu nhạy cảm hoặc code đối địch, **ephemeral worker per job** thường dễ xây dựng ranh giới hơn việc tái sử dụng process lâu dài. Nếu dùng pool, cần chứng minh state reset và tenant isolation đủ mạnh.

**Việc xóa workspace không mặc nhiên là secure deletion trên mọi loại storage.** Volume snapshot, backup, log, overlay filesystem và nhà cung cấp cloud có thể giữ bản sao; cần lifecycle/retention, mã hóa và điều kiện xóa phù hợp với phân loại dữ liệu.

### 15.1. Chiến lược isolation theo tenant

| Chiến lược | Ưu điểm | Rủi ro cần kiểm chứng |
|---|---|---|
| Một worker cho mỗi job | Giảm trạng thái tồn dư, dễ giới hạn quyền | Chi phí startup, quản trị số lượng job |
| Pool worker chung xử lý tuần tự | Tối ưu tài nguyên | Cross-tenant state leak, credential còn sót |
| Pool hoặc node riêng theo tenant | Cô lập tài nguyên tốt hơn | Vẫn cần sandbox/resource/policy và vận hành phức tạp |
| VM/microVM riêng theo job/tenant | Ranh giới cô lập mạnh hơn với code rủi ro cao | Chi phí, kiểm soát image/hypervisor/network vẫn bắt buộc |

Không dùng một câu như “tách namespace là đủ cách ly tenant đối địch” mà thiếu mô hình đe dọa về host kernel, control plane và shared services.

## 16. Bảo mật control plane, scheduler và worker image

Worker runtime có thể bị hạn chế rất tốt nhưng control plane điều phối sai vẫn tạo rủi ro nghiêm trọng.

### 16.1. Điều phối đáng tin

- Chỉ dispatcher được phép tạo job runtime, chọn profile và gán quyền storage.
- Caller không được tự đặt `privileged=true`, chọn service account hoặc mount hostPath qua payload.
- Mapping `job_type → trusted image digest + policy profile` được quản lý có version.
- Mỗi thay đổi image, sandbox profile, egress và IAM được review/audit.
- Có giới hạn số instance được tạo theo tenant/loại job.
- Runtime xóa/hủy môi trường khi deadline hết hoặc phát hiện policy violation.
- Audit riêng các thao tác thay profile hoặc tắt bảo vệ sandbox.

### 16.2. Supply chain của worker image

Worker thường sử dụng thư viện parser phức tạp, có tần suất lỗi bảo mật cao. Cần:

1. Pin phiên bản image/dependency và xác minh nguồn/provenance phù hợp.
2. Build tối giản, không đóng gói compiler/debug tool khi không cần.
3. Quét và cập nhật lỗ hổng; tránh chạy mã cũ vô thời hạn vì job còn tồn.
4. Chặn việc worker tự tải plugin/binary ngoài vùng cho phép.
5. Kiểm soát repository, CI quyền tối thiểu và đường promotion vào production.
6. Diễn tập nâng cấp image với đầu vào cũ, output validation và chính sách sandbox.

Một image “đã được ký” chỉ chứng minh một nguồn ký đã chấp thuận artifact theo quy trình; nó **không bảo đảm code không có lỗ hổng**. Cần giới hạn quyền runtime dù image tin cậy.

## 17. Audit và observability mà không tạo data leak

Khi worker xử lý file hoặc mã không tin cậy, việc ghi toàn bộ input/output hoặc exception vào telemetry có thể tạo **đường exfiltration thứ hai**, ngay cả nếu network egress đã bị chặn.

### 17.1. Event tối thiểu

```json
{
  "event_name": "isolated_worker.job.finished",
  "job_id": "job-7c3d",
  "tenant_ref": "tenant-alpha",
  "worker_profile": "untrusted-document-v3",
  "image_version": "renderer-v5",
  "attempt": 1,
  "outcome": "VALIDATION_FAILED",
  "duration_bucket": "10-30s",
  "input_size_bucket": "1-5MiB",
  "error_code": "OUTPUT_FORMAT_MISMATCH",
  "correlation_id": "corr-82a1"
}
```

Event minh họa không chứa raw tệp, URL có bearer secret, stack trace nhúng dữ liệu người dùng hoặc nội dung tài liệu. Tùy mục đích, actor/tenant có thể thuộc stream audit được phân quyền hẹp hơn telemetry vận hành.

### 17.2. Các tín hiệu quan trọng

| Signal | Giá trị điều tra |
|---|---|
| Job accept/deny/rate limit | Ai yêu cầu, trên artifact nào, dựa trên policy gì |
| Launch/sandbox profile | Job dùng profile/image/lease nào |
| Resource limit hit | OOM, CPU timeout, disk quota, PID exhaustion |
| Egress denial | Worker cố gọi đích chưa được cho phép |
| Output validation failure | Artifact sai contract hoặc có dấu hiệu nguy hiểm |
| Retry/duplicate/lease conflict | Có xử lý lặp hoặc worker stale |
| Job state mismatch | Worker báo hoàn thành nhưng state/lease không phù hợp |
| Policy/config change | Ai thay sandbox, capability scope hoặc quota |
| Cleanup failure | Có runtime/volume/artifact chưa dọn sau job |

Không dùng raw user ID, job ID hoặc tên file làm metric label nếu tạo cardinality vô hạn; có thể giữ chúng trong log/audit được bảo vệ và dùng nhãn tổng hợp cho metric.

## 18. Hành vi lỗi: ưu tiên an toàn, không báo thành công giả

Isolated worker còn là mẫu **resilience** vì tách crash của parser khỏi API. Nhưng nếu failover/retry sai, nó có thể gây hậu quả bảo mật mới.

| Lỗi | Không nên | Hướng xử lý |
|---|---|---|
| Worker crash | API báo “đã tạo bản xem trước” | Ghi trạng thái FAILED/RETRYABLE và cho truy vấn |
| Sandbox timeout | Tự tăng deadline vô hạn | Dừng process, thu hồi lease, cleanup và quota |
| Queue redelivery | Chạy thêm job gây side effect lặp | Idempotency và claim theo version/lease |
| Input bị xóa sau khi enqueue | Worker dùng bản sao tùy ý không kiểm tra | Revalidate input/version và policy |
| Output validator lỗi | Công bố file không kiểm tra | Không publish; giữ trạng thái chờ/lỗi |
| Storage capability hết hạn | Cấp lại grant rộng vô thời hạn | Xác minh job còn hợp lệ, cấp grant mới giới hạn |
| Dispatcher mất liên lạc | Worker tự tăng quyền/đổi tenant | Giữ phạm vi; fail safely khi không có authority |
| Network egress bị chặn | Tắt NetworkPolicy để “cho chạy” | Xác định dependency thật, phê duyệt egress nhỏ nhất |
| Cleanup lỗi | Tái sử dụng workspace nhạy cảm | Quarantine instance, alert, không cấp job mới |
| Control plane lỗi | Bật Pod đặc quyền làm fallback | Tạm dừng loại job rủi ro cao, phục hồi hạ tầng tin cậy |

### 18.1. Phân biệt các outcome

- `SUBMITTED`: client đã gửi yêu cầu; chưa chắc đạt policy.
- `QUEUED`: job đã được ghi bền vững, chờ chạy.
- `RUNNING`: dispatcher đã cấp lease và runtime bắt đầu.
- `PROCESSED`: worker tạo output; chưa chắc output an toàn.
- `VALIDATED`: output qua kiểm tra contract.
- `PUBLISHED`: artifact đã công bố trong đúng phạm vi.
- `FAILED/CANCELLED/EXPIRED`: có lỗi, hủy hoặc quá hạn; cần xác minh có side effect tạm nào đã xảy ra.

**HTTP 202 Accepted không phải bằng chứng xử lý thành công**. Người dùng và đội điều tra cần nhìn được trạng thái thực, nhất là với job có dữ liệu nhạy cảm hoặc tác động khó đảo ngược.

## 19. Tình huống thực hành: dịch vụ tạo thumbnail cho nhiều tenant

**Bối cảnh:** một ứng dụng quản lý hồ sơ tuyển dụng cho các công ty khác nhau nhận PDF và ảnh do ứng viên tải lên. API tạo thumbnail/preview bằng thư viện bên thứ ba. Nhóm phát triển muốn scale nhanh bằng worker pool chung. Worker hiện đang chạy với service account có quyền đọc toàn bộ bucket, dùng network mặc định, có mount shared temp volume và trả kết quả trực tiếp vào bucket public.

### 19.1. Đánh giá kiến trúc ban đầu

| Vấn đề | Tác động |
|---|---|
| Đọc toàn bộ bucket | Worker bị chiếm có thể đọc hồ sơ tenant khác |
| Shared temp volume | Dữ liệu còn sót giữa job và tenant |
| Mạng outbound không giới hạn | Parser có thể exfiltrate hoặc dùng SSRF |
| Public output bucket trực tiếp | Worker bị chiếm có thể công bố file tùy ý |
| Không giới hạn kích thước giải nén | Tệp nhỏ có thể gây disk/memory exhaustion |
| Truyền raw token/user metadata | Tăng nguy cơ lộ credential và confused identity |
| Không có output validator | Tệp giả thumbnail chứa active content được công bố |
| Không có job lease/idempotency | Retry tạo artifact trùng hoặc worker cũ ghi đè |
| Log raw exception | Dữ liệu nhạy cảm có thể vào dashboard/alert |

### 19.2. Thiết kế đề xuất

```mermaid
flowchart LR
    C["Client"] --> A["API: authn/authz/quota"]
    A --> Q[("Private quarantine")]
    A --> J[("Job + Audit DB")]
    J --> MQ["Verified Queue"]
    MQ --> D["Trusted Dispatcher"]
    D --> W["Ephemeral Worker / Tight Sandbox"]
    Q --> RO["Read-only one-artifact grant"]
    RO --> W
    W --> TMP[("Temporary private output")]
    TMP --> V["Independent Validator"]
    V --> PUB[("Tenant-scoped private results")]
    PUB --> DL["Authorized Download API"]
    DL --> C
```

Các yêu cầu cụ thể:

1. API xác thực người dùng và quyền xử lý artifact thuộc tenant hợp lệ; không tin `tenant_id` do client tự gửi.
2. Input được lưu private với object ID/version/digest; không có URL công khai.
3. Dispatcher chọn policy `untrusted-document-v3` từ cấu hình tin cậy, không từ field do caller tự chọn.
4. Mỗi sandbox được cấp đúng quyền đọc artifact và ghi output tạm, có thời hạn ngắn.
5. Egress bị chặn trừ dependency đã phê duyệt; không có cloud admin token, container socket, host mount.
6. CPU/memory/disk/PID/deadline có giới hạn, quota tenant ngăn flood.
7. Worker không có quyền publish; validator xác minh output và service tin cậy mới công bố.
8. Ghi audit actor, job, tenant, input/output reference, trạng thái và reason code an toàn.
9. Dọn runtime/volume khi kết thúc, theo dõi cleanup failure và không tái sử dụng vùng còn dữ liệu.
10. Với nguy cơ code đối địch hoặc dữ liệu có mức nhạy cảm cao, đánh giá tách pool/node hoặc VM/microVM.

### 19.3. Lựa chọn mức cô lập phải được ghi thành quyết định

Một ADR (*Architecture Decision Record*) có thể nêu:

```text
Decision: Render untrusted documents in ephemeral isolated workers.

Assets:
  - Private applicant documents
  - Tenant isolation
  - Platform secrets and control plane

Threat model:
  - Malformed file exploits parser
  - File/resource bomb
  - Network exfiltration and SSRF
  - Stale job replay or poisoned output

Security invariants:
  - Worker can read exactly the authorized input artifact.
  - Worker cannot read tenant B or platform secrets.
  - Worker cannot reach control plane or unrestricted Internet.
  - Worker cannot publish result without validation.
  - Resource use bounded per job and tenant.

Chosen controls:
  - Ephemeral sandbox profile and least privilege
  - Private scoped object access
  - No-general-egress network policy
  - Resource quota and deadline
  - Independent output validation
  - Job state/idempotency/audit

Evidence:
  - Negative network and storage tests
  - Resource exhaustion tests
  - Retry/lease/cleanup tests
  - Tenant isolation tests

Residual risks:
  - Runtime/kernel/hypervisor vulnerabilities
  - Supply-chain compromise of renderer image
  - Side channels and incorrect policy configuration

Review owner: Security + Platform + Document team
```

Các quyết định thực tế cần chỉ rõ **phiên bản runtime/CNI, policy, tenant profile, resource limit và trách nhiệm vận hành**, đồng thời cập nhật khi thay thư viện parser hoặc thay cách phân phối credential.

## 20. Ma trận kiểm thử trước triển khai

| Ca kiểm thử | Điều kiện | Kết quả mong đợi |
|---|---|---|
| User hợp lệ | Tenant A yêu cầu preview file A | Job chạy, kết quả hợp lệ chỉ A đọc được |
| Thiếu quyền | User không có quyền preview artifact | Job không được tạo/chạy |
| Giả tenant | Client gửi `tenant_id=B` trong payload | Không thay tenant từ principal đã xác minh |
| Cross-tenant input | Job A trỏ object B | Dispatcher/worker storage deny |
| Cross-tenant output | Worker cố ghi vào result path B | Storage/validator deny |
| Capability hết hạn | Worker dùng grant quá TTL | Truy cập bị từ chối |
| Capability scope | Grant đọc A thử đọc B | Bị từ chối |
| Service account token | Worker thử đọc K8s service account token | Không có mount token ngoài chính sách |
| Metadata endpoint | Worker kết nối cloud metadata IP | Bị chặn bằng network/IAM theo thiết kế |
| Egress Internet | Worker thử kết nối endpoint ngoài allowlist | Deny, có signal phù hợp |
| SSRF redirect | Tệp yêu cầu fetch URL chuyển sang mạng nội bộ | Không truy cập được mạng nội bộ |
| DNS abuse | URL/hostname thay đổi resolution | Kiểm soát đích thực, không dùng DNS làm đường exfil |
| Host path | Worker thử đọc host FS hoặc runtime socket | Không mount/không có quyền |
| Privilege escalation | Thử tăng UID/capability | Runtime policy chặn |
| Kernel isolation | Kiểm tra profile/patch/runtime và diễn tập phù hợp | Không có lỗ hổng cấu hình đã biết; rủi ro còn lại được ghi nhận |
| Resource CPU | File tạo vòng xử lý lâu | Job timeout, không ảnh hưởng control plane |
| Memory | Parser cấp phát vượt limit | Worker bị giới hạn/dừng, không làm cạn node |
| Disk | Archive nở vượt quota | Extraction bị dừng an toàn |
| PID/fork | Input hoặc plugin tạo nhiều process | PID/cgroup quota được thực thi |
| File count | Archive tạo số lượng file quá lớn | Bị chặn trước khi hết inode |
| Path traversal | Archive chứa đường dẫn ra ngoài /work | Không ghi/đọc ngoài workspace |
| Symlink escape | Archive tạo link tới vùng bí mật | Không truy xuất ngoài sandbox policy |
| Output type | Worker trả HTML thay vì PNG | Validator từ chối, không publish |
| Output size | Worker trả file quá lớn | Không công bố, dọn artifact |
| Job replay | Broker giao message hai lần | Không chạy effect trái hợp đồng hoặc publish trùng |
| Worker stale | Lease hết rồi worker cũ báo hoàn thành | State update bị từ chối theo epoch/version |
| Queue outage | Dispatcher không nhận job | Job ở trạng thái bền vững, retry trong giới hạn |
| Worker crash | Runtime lỗi sau khi ghi output tạm | Không báo hoàn tất giả, cleanup/reconcile |
| Validator outage | Output chưa được kiểm tra | Không publish, trạng thái đúng |
| Job cancel | Người dùng hủy giữa khi chạy | Thu hồi lease/hủy worker theo policy, outcome chính xác |
| Role revoked | Quyền bị gỡ khi job còn chờ | Xử lý theo reauthorization policy đã định |
| Multi-tenant pool | Job A rồi B trên cùng worker pool | Không còn file/secret của A cho B |
| Secret in logs | Marker token giả trong input/error | Không xuất hiện ở log, trace hoặc alert ngoài phạm vi |
| Audit | Worker hoàn tất job nhạy cảm | Event có actor/job/tenant/outcome và bằng chứng publish |
| Image integrity | Image digest/supply chain không hợp lệ | Scheduler không chạy image chưa phê duyệt |
| Policy drift | Sandbox profile bị sửa rộng quyền | Review/CI/policy guard phát hiện |
| Burst load | Một tenant gửi nhiều job lớn | Quota/backpressure giữ tài nguyên cho tenant khác |
| Recovery | Sandbox/node lỗi, job được phát lại | Không phục sinh quyền, không double publish, trạng thái đối soát |

### 20.1. Kiểm thử dựa trên nguồn bằng chứng thật

Một câu trả lời HTTP 403 **không chứng minh** worker không đã đọc file trước đó. Khi kiểm thử, kiểm tra cả:

- Storage access log và quyền truy cập object thật.
- Network deny/capture ở môi trường thử phù hợp, không chỉ lời khai của worker.
- Cgroup/resource metrics, thời gian dừng và tình trạng node.
- Job DB version/lease và trạng thái artifact.
- Kết quả validator, quyền public/private và object metadata.
- Audit event và cleanup evidence.

Với thử nghiệm có thể gây tải, dùng **môi trường cô lập, dữ liệu giả và giới hạn rõ ràng**; không chạy payload gây cạn tài nguyên lên production chỉ để chứng minh quota.

## 21. Khi nào isolated worker chưa đủ?

Không nên mô tả một giải pháp là “sandbox an toàn tuyệt đối” khi tồn tại các giới hạn:

- **Container escape / kernel exploit:** nếu code đối địch chia sẻ kernel, một lỗ hổng kernel/runtime có thể vượt sandbox.
- **Side channel:** timing, shared CPU/cache, trạng thái pool và tài nguyên chung có thể làm lộ thông tin trong một số mô hình.
- **Thông tin đã được cấp:** nếu worker được phép đọc một file nhạy cảm, nó vẫn có thể làm lộ file đó qua các kênh output/telemetry được cấp sai.
- **Control plane compromise:** attacker điều khiển dispatcher/IAM có thể cấp quyền và image khác, vượt các profile worker.
- **Supply chain:** image hoặc dependency bị cấy mã độc trước khi job chạy.
- **Business authorization:** worker không thay được việc kiểm tra quyền người dùng và trạng thái nghiệp vụ tại API.
- **Sai cấu hình hạ tầng:** NetworkPolicy không được CNI thực thi, hostPath bị mount hoặc token vô tình được đưa qua env.
- **Data residency/privacy:** dữ liệu được gửi sang vùng/vendor không phù hợp dù sandbox runtime an toàn.

Trong trường hợp đầu vào là **mã do attacker tùy ý cung cấp**, dữ liệu cực nhạy cảm hoặc nguy cơ cross-tenant có hậu quả lớn, hãy cân nhắc **tách host/node/pool, VM/microVM, egress proxy, resource guard ở nhiều tầng và review độc lập**. Mức bảo vệ cần đi theo threat model và bằng chứng thực tế, không theo tên sản phẩm.

## 22. Checklist kiến trúc trước khi triển khai

- [ ] Có threat model giả định worker/parser/plugin có thể bị chiếm, xác định tài sản, attacker và blast radius.
- [ ] Phân loại workload: job nội bộ, input không tin cậy, plugin bên thứ ba hay code tùy ý; mức runtime phù hợp.
- [ ] Đã vẽ ranh giới Client → API → Queue/Dispatcher → Worker → Validator → Public result.
- [ ] Mỗi job có actor, tenant, input object/version/digest, operation, policy profile, TTL và output contract đã kiểm chứng.
- [ ] API xác thực user, giới hạn action/resource/tenant/quota; không tin scope do client tự khai.
- [ ] Dispatcher là thành phần tin cậy, chỉ cấp job lease/capability giới hạn và image/policy được phê duyệt.
- [ ] Worker không có cluster-admin, container runtime socket, host filesystem, long-lived secret hoặc DB quyền rộng.
- [ ] Runtime non-root/no privilege escalation, capabilities tối thiểu, syscall profile và filesystem policy theo platform.
- [ ] Input chỉ đọc, output ở vùng tạm có giới hạn, đường dẫn không do client tự chọn tùy ý.
- [ ] Network egress mặc định deny nếu không cần; đã kiểm tra DNS, redirect, metadata, CNI và service mesh thực tế.
- [ ] CPU, memory, disk, PID, số file, wall-clock deadline và concurrency có hard limit/monitoring.
- [ ] Queue có producer authentication, schema, idempotency, lease/version, retry budget và backpressure.
- [ ] Quyền bị thu hồi, input bị xóa và policy thay đổi trong khi job chờ có cách xử lý được định nghĩa rõ.
- [ ] Worker không được tự công bố output; có validator và kiểm tra quyền của publication/download.
- [ ] Có kiểm tra file format, active content, size, count, metadata và output location.
- [ ] Worker/job/volume lifecycle có cleanup, phát hiện tồn dư và không tái sử dụng vùng không sạch.
- [ ] Image/dependency có provenance, pin version, cập nhật lỗ hổng và chặn tự tải plugin ngoài chính sách.
- [ ] Audit, log, trace và alert không ghi credential hoặc toàn bộ dữ liệu nhạy cảm.
- [ ] Đã kiểm thử malicious input, chéo tenant, escape cấu hình, network/SSRF, resource bomb và replay.
- [ ] Khi dispatcher/worker/validator/collector lỗi, hệ thống không tự tăng quyền hoặc báo thành công giả.
- [ ] Có owner, policy version, giới hạn còn lại, runbook và tiêu chí Go/No-Go đã được phê duyệt.

## Ghi nhớ

**Isolated worker** giúp xử lý những tác vụ rủi ro trong một miền được giới hạn, nhưng **cô lập không thể chỉ là tách thread hoặc tạo container**. Thiết kế an toàn yêu cầu liên kết quyền người dùng với job, cấp capability tối thiểu, giới hạn filesystem/network/CPU/RAM/thời gian, bảo vệ queue và runtime, kiểm tra output như dữ liệu chưa tin cậy, đồng thời giữ audit và trạng thái đúng khi retry hoặc lỗi. Khi một worker bị khai thác, hệ thống phải **hạn chế khả năng lan rộng, rò dữ liệu, chiếm quyền và cạn tài nguyên**, thay vì hy vọng parser, plugin hoặc dữ liệu bên ngoài luôn lành tính.
