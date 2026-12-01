# Debug dump control

## 1. Tình huống mở đầu: sửa lỗi nhanh, nhưng bản dump chứa cả dữ liệu người học

Một nền tảng học tập chạy Spring Boot gặp lỗi `OutOfMemoryError` ở dịch vụ xử lý bài kiểm tra. Để điều tra, đội vận hành bật heap dump khi JVM hết bộ nhớ; đồng thời kích hoạt SQL debug và lưu request/response body của endpoint nộp bài. Tệp `heapdump.hprof` và logs được đẩy vào một bucket chung để kỹ sư tải về phân tích.

Lỗi hiệu năng có thể được khắc phục, nhưng quy trình điều tra đã tạo thêm rủi ro:

- Heap dump có thể chứa các Java objects đang nằm trong heap: hồ sơ học viên, điểm, nội dung bài làm, token, cache và chuỗi kết nối.
- SQL bind-parameter logs có thể ghi `learner_ref`, email, điều kiện tìm kiếm hoặc input thô; bật `show_sql` không nhất thiết làm lộ bind values, nhưng các logger chi tiết có thể làm vậy.
- Captured HTTP body có thể gồm giấy tờ xác minh, câu trả lời bài thi, ghi chú hỗ trợ và thông tin liên hệ.
- Một bản `pg_dump` được tạo để “reproduce locally” có thể sao chép gần như toàn bộ dữ liệu sản xuất, kể cả các trường không liên quan lỗi.
- Bucket debug không có retention tự động; artifacts còn trong local downloads, CI logs, tickets, backups và file-sharing links.
- Một engineer được phép sửa code nhưng không mặc nhiên có quyền đọc toàn bộ dữ liệu cá nhân hiện trong dumps.

**Debug dump control** là hệ thống chính sách và kiểm soát kỹ thuật nhằm quản lý việc tạo, nội dung, nơi lưu, quyền truy cập, chia sẻ, thời hạn và hủy bỏ **diagnostic artifacts** chứa dữ liệu thực hoặc có khả năng nhạy cảm. Mục tiêu là hỗ trợ điều tra lỗi với lượng thông tin tối thiểu cần thiết, không biến mỗi lần debug thành một bản sao dữ liệu ít được quản trị.

Bài thuộc chương **Development và testing** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Module hướng tới phân loại và tối thiểu hóa dữ liệu trong kiểm kê, gắn nhãn, mục đích xử lý, chia sẻ, masking, hạn chế thu thập, retention, xóa và bảo vệ logs, bản sao, dữ liệu thử ở toàn vòng đời. Theo đó, debug dumps phải có **purpose, classification, access control, lifecycle, lineage, verifiable deletion và evidence** giống các data stores khác; nhãn “tạm để debug” không làm chúng tự an toàn.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt structured logs, exception stack traces, heap/core dumps, thread dumps, JFR profiles, SQL/database dumps, HTTP/PCAP captures, broker messages và test artifacts.
2. Phân loại độ nhạy dựa trên **nội dung có thể xuất hiện**, không dựa vào phần mở rộng `.log`, `.hprof` hay tên folder `debug`.
3. Thiết kế decision tree: **không capture → safe diagnostic metrics → bounded metadata → synthetic reproduction → scoped artifact → restricted dump khẩn cấp**.
4. Thiết lập preconditions về authority, purpose, scope, ticket, thời gian, retention, quyền và môi trường trước capture.
5. Hiểu cách giảm lộ dữ liệu trong Spring Boot/JVM, HTTP clients, PostgreSQL, messaging, APM, CI và test frameworks.
6. Bảo vệ dumps bằng access least privilege, encryption, separate storage, JIT access, audit, expiry và safe sharing.
7. Đánh giá rủi ro của redaction, tokenization, sampling, profiling và những giới hạn của binary heap dump sanitization.
8. Phối hợp incident response, backups/restore, external vendors và legal hold khi có bản dump nhạy cảm.
9. Xây test matrix, metrics, playbook và checklist để đánh giá **control thực sự hoạt động**.

## 2. Debug dump là gì? Phạm vi rộng hơn một file log

### 2.1. Định nghĩa theo mục đích sử dụng

Diagnostic artifact là thông tin được ghi lại nhằm hiểu lỗi, hành vi runtime, hiệu năng, trạng thái hệ thống hoặc tái hiện một tình huống. Nó có thể là metadata tổng hợp, trích đoạn hoặc bản sao rất lớn của bộ nhớ, cơ sở dữ liệu hay lưu lượng mạng.

Không phải mọi diagnostic artifact đều là “dump” toàn phần; bài dùng **debug dump control** theo nghĩa rộng để quản lý cả hành động capture và mọi bản sao/surface phát sinh.

### 2.2. Các loại artifact thường gặp

| Loại | Ví dụ | Dữ liệu có thể xuất hiện |
| --- | --- | --- |
| Structured application log | RequestRef, status, errorCode | IDs, actor context nếu log quá nhiều |
| Exception/stack trace | Java exception, service stack | URL, field value trong message, source paths |
| Heap dump | JVM `.hprof` | Objects, strings, token, session, PII, buffers |
| Thread dump | Thread stacks/states | Method names, thread names, sometimes context/labels; thông thường không tự liệt kê mọi locals |
| JFR/profiler | Java Flight Recorder, CPU/allocation traces | Runtime events, class/method names, thread info, tùy event/settings có thêm dữ liệu nhạy |
| Core dump | OS process memory | Memory của process, secrets, PII |
| Database dump | PostgreSQL `pg_dump`/snapshot | Table rows, schema, secrets, historical records |
| Query/plan trace | SQL text, EXPLAIN | Literals, bind values nếu captured, schema, timings |
| HTTP capture | HAR, proxy request/response | Headers, cookies, tokens, body, URLs |
| Network capture | PCAP/traffic mirror | Metadata; nội dung cleartext nếu có, decrypted captures khi capture tại điểm có quyền |
| Message dump | Kafka/AMQP event replay | Full payload, headers, keys, DLQ copies |
| File attachment | PDF, XLSX, screenshot, video | PII, hidden metadata/text, document refs |
| Test/CI artifact | JUnit XML, failed assertion snapshot | Expected/actual payload, environment, secrets |
| Kubernetes diagnostics | Pod logs, events, manifest | Env values, pod labels, command args, container traces |
| APM/observability capture | Traces, session replay, profiling | Parameters, user actions, custom attributes |

Mức độ nhạy của mỗi loại phụ thuộc cấu hình, nguồn, thời điểm và quyền truy cập thực tế. Ví dụ **thread dump** thường ghi call stacks và trạng thái threads chứ không tự xuất toàn bộ heap; **heap/core dump** có phạm vi raw memory rộng hơn đáng kể.

### 2.3. Debug dump không phải sản phẩm dữ liệu được phép chia sẻ

Việc một kỹ sư được phép vận hành ứng dụng không đồng nghĩa họ được quyền download dữ liệu người học trong heap/DB dumps. Mỗi bản dump là **data asset phát sinh** cần purpose và access riêng, kể cả khi chứa dữ liệu đã mã hóa trong DB nhưng giải mã thành plaintext ở runtime.

### 2.4. Giới hạn thu thập và giới hạn suy luận

Một artifact không chứa tên học viên vẫn có thể chứa stable IDs, event timestamps, behavioral sequences hoặc model outputs. Khi kết hợp với database/telemetry khác, chúng có thể linkable. Ngược lại, một error count aggregate có ít thông tin hơn nhưng cần xem small-group inference nếu công bố rộng.

### 2.5. Debugging ở development, staging và production

Development nên dùng dữ liệu synthetic; staging có clone production vẫn có độ nhạy như nguồn nếu chưa biến đổi có đánh giá. Production diagnostics cần boundary nghiêm ngặt hơn, đặc biệt heap/core, SQL full-parameter logs, request bodies và vendor shares.

### 2.6. Không đồng nhất “temporary” với “short-lived”

Một file nằm trong `/tmp` có thể bị backup, được upload lên ticket hoặc giữ lại sau container restart tùy cấu hình. Một object có prefix `tmp/` trong bucket không tự có TTL. **Retention phải được thực thi và kiểm chứng**, không suy từ đường dẫn.

## 3. Threat model của quá trình debug

### 3.1. Các actor và ranh giới

```mermaid
flowchart LR
    SRC["Runtime / database / network"]
    TRIG["Capture trigger"]
    TMP[("Local scratch / pod volume")]
    STORE[("Restricted diagnostic vault")]
    ENG["Authorized investigator"]
    TICKET["Issue / chat / ticket"]
    VEND["External support vendor"]
    BACK[("Backup / archive")]
    SRC --> TRIG --> TMP --> STORE --> ENG
    STORE -. "Risky copy" .-> TICKET
    STORE -. "Approval required" .-> VEND
    STORE --> BACK
```

Đường nét đứt biểu thị đường sao chép cần hạn chế/kiểm soát, không phải workflow được phê duyệt mặc định.

### 3.2. Rủi ro chính

| Rủi ro | Ví dụ |
| --- | --- |
| Overcollection | Heap dump cả ứng dụng để xem một counter |
| Unauthorized access | Bucket debug cho mọi developer |
| Secondary use | Dump được dùng để làm test fixture hoặc train AI |
| Vendor transfer | Tải dump lên support portal ngoài scope |
| Long retention | File còn nhiều tháng không có owner |
| Secret exposure | API token/refresh token có trong memory/HTTP capture |
| Cross-tenant leakage | Dump service chung chứa dữ liệu của nhiều tenant |
| Uncontrolled replication | Logs, APM, tickets, local download, backups |
| Inaccurate redaction | Regex xóa email nhưng để JSON nested/secrets |
| Incident evidence destruction | Xóa bừa artifacts có legal hold hợp lệ |
| False assurance | Flag “redacted” không dựa test actual bytes |
| Availability impact | Heap dump làm ngừng process/chiếm disk khi production thiếu tài nguyên |

### 3.3. Một incident có thể phát sinh từ công cụ chữa incident

Nếu đội debug tạo bản PostgreSQL snapshot và copy sang laptop không encrypted, hệ thống có thêm endpoint không được quản lý. Lúc này sự cố không chỉ là lỗi code; là **data protection incident từ hoạt động troubleshooting**.

### 3.4. Nội dung nhạy không chỉ PII

Secrets/credentials, cấu hình hạ tầng, security policies, proprietary code/algorithm, các model prompts, giá hợp đồng, exploit evidence hoặc business logic có thể nằm trong dump. Không đặt `PUBLIC` chỉ vì PII detector không thấy email.

### 3.5. Trust boundaries

Các boundary cần review:

1. Từ process memory/database tới local file.
2. Từ file tới object storage.
3. Từ storage tới công cụ phân tích/laptop.
4. Từ investigator tới ticket/email/chat.
5. Từ internal system tới support vendor.
6. Từ artifact gốc tới backups, indexes, thumbnails và logs.

Mỗi boundary có owner, classification, authorization, encryption, retention và audit riêng. Việc một boundary đã có TLS không làm request hợp lệ cho mọi người nhận.

### 3.6. Bối cảnh forensic và quyền riêng tư

Khi investigation liên quan dấu hiệu xâm nhập, preservation/chain-of-custody có thể cần giữ bằng chứng nhạy. Không vì minimization mà xóa tùy tiện bằng chứng có hold, nhưng cũng không thu “mọi thứ trong hệ thống” khi một phần có thể đủ. Security/legal/privacy owner xác định preservation và scope theo chính sách/luật áp dụng.

## 4. Nguyên tắc cốt lõi: minimum diagnostic data

### 4.1. Không bắt đầu bằng full dump

Trình tự tăng dần theo độ xâm lấn:

```mermaid
flowchart TD
    Q{"Lỗi có thể quan sát bằng metrics?"}
    M["Safe metrics / error codes"]
    T["Scoped traces / bounded structured logs"]
    S["Synthetic reproduction / test fixture"]
    P["Targeted profile / selective sanitized sample"]
    F["Restricted full artifact with approval"]
    V["Verify outcome + delete/retain per policy"]
    Q -->|"Có"| M --> V
    Q -->|"Không"| T
    T --> S
    S --> P
    P -->|"Still insufficient; high-value reason"| F --> V
    P -->|"Sufficient"| V
```

Đây là thứ tự ra quyết định, không phải yêu cầu luôn phải chạy từng bước dù có thể kết luận sớm. Với lỗi nghiêm trọng và safety/availability needs, một bước full capture có thể được phê duyệt trực tiếp theo emergency process, nhưng cần scope/evidence.

### 4.2. 5 câu hỏi trước capture

1. **Mục đích:** Cần chứng minh giả thuyết nào?
2. **Độ hạt:** Có cần raw bytes, hay metrics, stack summary, object histogram, một request synthetic?
3. **Phạm vi:** Service/pod/tenant/case/time window nào?
4. **Người nhận:** Ai được điều tra và có thể xem mức nhạy cảm đó?
5. **Vòng đời:** Lưu ở đâu, bao lâu, khi nào xóa và ai kiểm tra?

### 4.3. Purpose limitation

Dump được phê duyệt để điều tra `INCIDENT-TEST-017` không mặc định dùng để tạo machine learning dataset, thử nghiệm sản phẩm hay chia sẻ cho đối tác. Secondary use cần đánh giá purpose/authorization mới.

### 4.4. No-default full body logging

Trong sản xuất, không log `requestBody`, `responseBody`, raw SQL bind values, JWT, cookies, browser session replay hoặc full message payload theo mặc định. Bật capture có chủ đích khi cần và có kill switch/audit.

### 4.5. Scope không được do client tự khai

`X-Debug: true` hoặc query `?dumpFull=true` từ Internet không được bật raw capture. Debug authorization đến từ trusted operator workflow/config/policy, không từ untrusted request headers.

### 4.6. Kết quả troubleshooting là một kết luận có giới hạn

Nếu object histogram và safe metrics đủ chỉ ra memory leak ở cache, không cần dump chứa hàng nghìn user profiles. Nếu vẫn cần full heap, ghi rõ **tại sao alternatives chưa đủ** để reviewer đánh giá necessity.

### 4.7. Quality/utility cũng quan trọng

Masking hết IDs trước khi tái hiện race condition có thể làm mất yếu tố gây lỗi. Có thể tạo **synthetic fixtures giữ cấu trúc/collision/race patterns**, hoặc restricted compute với data được duyệt thay vì xuất toàn bộ raw production.

## 5. Phân loại diagnostic artifacts và default handling

### 5.1. Taxonomy minh họa

| Mức | Ý nghĩa trong debug | Hành động điển hình |
| --- | --- | --- |
| PUBLIC_APPROVED | Tài liệu/metrics đã duyệt public | Publish exact approved representation |
| INTERNAL | Metadata kỹ thuật không chứa dữ liệu nhạy theo đánh giá | Access theo nhóm vận hành |
| CONFIDENTIAL | Linkable personal/business info hoặc detailed traces | Case-scoped read, restricted exports |
| RESTRICTED | Full heap/core/DB dumps, secrets, identity documents, unfiltered payload capture | Strong isolation, JIT, explicit approval, short retention |
| UNKNOWN | Chưa đánh giá hoặc không inspect được | Conservative treatment, no external sharing |

Các nhãn là ví dụ policy của module, không phải tiêu chuẩn pháp lý phổ quát. Với **heap/core/database full dump**, nên bắt đầu ở RESTRICTED/UNKNOWN theo nguyên tắc thận trọng cho tới khi có bằng chứng thu hẹp phạm vi/giảm dữ liệu.

### 5.2. Labels không thay kiểm soát

`dump.classification=RESTRICTED` trong metadata không tự thay ACL, encryption, retention hay external share. Enforcement cần gắn với storage policy, capture workflow và actual permissions.

### 5.3. Classification theo nguồn, cấu trúc và nội dung

`thread_dump.txt` có thể chỉ chứa thread names/stacks; nhưng một thread name do ứng dụng gán `user-email-worker` có thể lộ PII. `heap.hprof` có thể chứa password, raw HTTP buffer, SQL rows, model context. Đánh giá **khả năng chứa dữ liệu** và actual contents được phép kiểm, không dựa extension.

### 5.4. Labels theo purpose/recipient

Một artifact chứa sanitized aggregate counters có thể được duyệt cho internal engineering; bản cùng thông tin nhưng kèm tenant ID/case key hiếm có thể phải CONFIDENTIAL. Một bản “masked” gửi vendor vẫn cần transfer-purpose và contract review.

### 5.5. Unknown không là clean

Nếu không parse được binary/core format, encrypted archive, protected packet capture hoặc format lạ, trạng thái đúng là `UNINSPECTABLE/REVIEW_REQUIRED`. Không tự hạ nhãn do scanner không tìm thấy pattern.

### 5.6. Data lineage cho dumps

Metadata nên nối artifact tới source service/version/environment/time/capture method, tenant/incident scope, classification, owner, retention, derivative copies và access events. Metadata này cũng có thể nhạy, nên bảo vệ catalog.

## 6. Decision matrix: loại diagnostic nào thực sự cần?

### 6.1. Ví dụ lựa chọn theo sự cố

| Triệu chứng | Bước đầu ít dữ liệu | Khi nào escalation | Tránh |
| --- | --- | --- | --- |
| HTTP 500 rải rác | Error code, requestRef, stack summary | Scoped trace synthetic/case nếu thiếu nguyên nhân | Full body của mọi request |
| Query chậm | Timing, query template, execution plan không literals | Restricted query sample có kiểm khi cần | Log toàn bind values |
| OOM JVM | Heap usage, GC metrics, class histogram | Approved full heap dump | Auto public `.hprof` |
| Deadlock | Thread states/stacks, lock metrics | Scoped JVM diagnostics | Full heap ngay khi chưa cần |
| Broker retry loop | EventId/schemaRef/reasonCode | Protected failing event candidate | Raw DLQ vào public ticket |
| Sai tính điểm | Synthetic attempts, business rule traces | Scoped real case investigation được duyệt | Database clone nguyên khối |
| Browser UI lỗi | Synthetic HAR, request/status metadata | HAR đã redacted với reviewer | HAR chứa cookie/access token |
| Network timeout | Connection metrics/timings | Time-bounded packet capture theo quyền | Mirror toàn traffic lâu dài |
| Test flake | Synthetic seed, retry count, thread scheduling | Targeted test trace | Dump production secrets vào CI |

### 6.2. Tiêu chí escalation

Escalation khi:

- Có giả thuyết lỗi không thể kiểm với telemetry an toàn hơn.
- Evidence được giới hạn theo service, thời gian, actor hoặc case phù hợp.
- Owner có authority và investigator có nhu cầu truy cập.
- Capture impact/availability đã được đánh giá.
- Storage/copy lifecycle, expiry và audit đã được chuẩn bị.

Không biến quy tắc “điều tra khó” thành quyền unrestricted dump mọi lúc.

### 6.3. Khi yêu cầu full dump bị từ chối

Có thể đề xuất:

1. Object histogram/GC metrics trước heap dump.
2. Stack trace đã loại raw values.
3. Reproduction bằng synthetic dataset có edge cases.
4. Restrict sampling/time window.
5. Analyst thực hiện truy vấn trong protected environment và chỉ xuất findings.
6. Escalate đến incident approver nếu cần đặc biệt.

### 6.4. Evidence phải khớp câu hỏi điều tra

Một báo cáo “đã capture toàn bộ production vì lỗi NPE” chưa giải thích necessity. Ví dụ “Cần nhận diện class giữ 90% retained heap sau GC, đã dùng histogram nhưng không phân biệt được references; đề nghị một heap dump của instance đã được chọn, trong incident window 5 phút” cụ thể hơn. Số phần trăm/thời gian này chỉ là minh họa, không phải ngưỡng chung.

## 7. Pre-capture authorization và approval

### 7.1. Ai được phê duyệt?

Một workflow nên xác định:

- **Incident owner/on-call:** xác định lỗi/mục tiêu/urgency.
- **Data owner/steward:** đánh giá dữ liệu có thể bị capture.
- **Security/privacy reviewer:** xác định classification, access, external transfer và retention.
- **Platform operator:** thực thi capture an toàn, impact controls.
- **Investigator:** đọc trong scope được cấp, không tự share rộng.
- **Legal/compliance:** legal hold/notification khi thực sự liên quan.

Tổ chức nhỏ có thể kiêm nhiệm nhưng high-risk dump cần independent check hoặc compensating controls.

### 7.2. Pre-capture contract

```yaml
debug_capture_request:
  case_ref: INC-TEST-017
  source_service_ref: learning-assessment-service
  environment: production
  capture_type: JVM_HEAP_DUMP
  question_to_answer: "Determine cache retention root cause"
  alternatives_tried:
    - GC_METRICS
    - OBJECT_HISTOGRAM
    - SYNTHETIC_REPRODUCTION
  scope:
    instance_ref: APPROVED-POD-TEST-017
    time_window_ref: INCIDENT-WINDOW-TEST-017
  expected_classification: RESTRICTED
  capture_authority_ref: PRIVILEGED-CAPTURE-REVIEW-017
  allowed_investigator_group_ref: JIT-MEMORY-DEBUG-TEAM
  storage_policy_ref: RESTRICTED-DIAGNOSTIC-VAULT-v2
  retention_policy_ref: INCIDENT-DUMP-SHORT-LIVED
  external_transfer: DENIED_BY_DEFAULT
  review_state: PENDING_APPROVAL
```

Đây là cấu trúc ví dụ; không tự chứng nhận dump đã được duyệt. Không ghi raw user identifiers trong `question_to_answer` hoặc `case_ref`.

### 7.3. JIT/TTL access

Chỉ cấp cho investigator đúng scope asset/case trong thời gian hợp lệ. Credentials không hard-code trong scripts/tickets; access log không ghi tokens. Hết TTL phải thu hồi quyền, không chỉ hết link vì storage ACL còn mở.

### 7.4. Emergency break-glass

Sự cố khẩn có thể cần thu thập trước approval thông thường. Quy trình phải định nghĩa trigger hợp lệ, actor danh định, bounded scope, immutable audit, retrospective review, auto-expiry và cách xử lý nếu over-capture. **Break-glass không có nghĩa bỏ luôn retention/rights**.

### 7.5. Không tin header hay self-reported role

Một request từ Internet chứa `X-Debug-Approved:true` không là authority. Operator identity, workload role và policy phải được xác minh server-side; capture endpoint không expose công khai.

### 7.6. Approve chính xác loại dump

Quyền xem metrics không đồng nghĩa được tạo heap dump. Quyền SQL query limited không đồng nghĩa `pg_dump` full database. Permission phải explicit với capture type, target instance, scope, time và destination.

### 7.7. Segregation of duties

Người đề nghị capture không nên tự approve, upload external và xóa evidence nếu risk cao. Workflow có thể yêu cầu hai vai trò hoặc protected automation approvals; audit thay đổi permission/retention phải traceable.

### 7.8. Pre-capture viability check

Dump có thể tiêu thụ CPU/IO/disk, tạm dừng JVM hoặc làm ảnh hưởng SLO tùy công cụ, chế độ và kích thước. Đánh giá free disk, capacity, safe destination, rate, pod eviction/restarts và rollback trước khi bật, không chỉ xem privacy.

## 8. Storage và transport cho sensitive dumps

### 8.1. Secure diagnostic vault

Thiết kế default:

- Dedicated restricted bucket/volume, không public by default.
- Encryption at rest với key governance, in-transit TLS.
- IAM theo case/role, short-lived credentials và không dùng shared admin account.
- Object inventory có origin/type/classification/owner/retention/expiry.
- Read/download/share audit, alerts cho bulk access và policy changes.
- TTL/lifecycle/hold policy có verification.
- Không sao chép vào unapproved workstation, public issue tracker hoặc chat.

### 8.2. Path naming

Không dùng `/dumps/student-email@example.test/heap.hprof`. Dùng opaque case/artifact references như `INC-TEST-017/ARTIFACT-042`, tránh IDs cá nhân trong object names, temp paths, filenames và download links.

### 8.3. Secure upload

Nếu capture sinh file tại container local disk, chuyển qua approved service identity/destination trong kênh mã hóa, kiểm expected size/digest và destination ACL. Đảm bảo temp file không nằm dưới web server static root hoặc shared volume; xóa local copy theo policy sau upload/verification.

### 8.4. Object digest không phải proof sạch

Content hash dùng kiểm integrity/version, không chứng minh dump không chứa PII hoặc đã được authorize. Với files rất nhạy, digest cũng cần tránh dùng làm public lookup key nếu hỗ trợ liên kết.

### 8.5. Signed URLs

Signed URL có thể là bearer capability, ai giữ link có thể tải trong TTL/scope. Không log nguyên query signature, không share qua public ticket/chat. Hạn TTL, method/IP/range khi hệ thống hỗ trợ, revoke/rotate theo capability và xác minh access logs; revoke link không xóa offline copies.

### 8.6. Analyst workstation

Nếu phải tải bản restricted, dùng managed encrypted workstation/secure analysis enclave, disk cleanup, clipboard/screenshot/export controls và endpoint monitoring phù hợp. Không mặc định personal laptop đủ tiêu chuẩn, cũng không giả định secure enclave ngăn mọi exfiltration.

### 8.7. External vendor transfer

Phải đánh giá purpose/contract, region, storage, retention/training/secondary use, security controls, transfer approval, recipient identity, disposal/attestation và alternative minimized excerpt. Không gửi raw heap/database dump tới vendor chỉ vì họ có support portal.

### 8.8. Backup và replication

Restricted dump vault có thể có cross-region replication, immutable backups, object versions hoặc disaster recovery copies. Retention/deletion verification phải phản ánh thực tế từng bản; logical 404 sau xóa file chính không chứng minh mọi copies bị purge.

## 9. Retention, deletion và artifact state machine

### 9.1. Vòng đời rõ ràng

```mermaid
flowchart TD
    REQ["CAPTURE_REQUESTED"]
    APP{"Approval / break-glass?"}
    CAP["CAPTURING"]
    UP["RESTRICTED_UPLOADED"]
    V["CONTENT / METADATA VERIFIED"]
    USE["AUTHORIZED_ANALYSIS"]
    EX{"Hold / retention?"}
    RET["RESTRICTED_RETAINED_UNTIL_REVIEW"]
    DEL["DELETION_REQUESTED"]
    CHECK["TARGET_POSTCONDITION_VERIFIED"]
    DONE["CLOSED_WITH_EVIDENCE"]
    REQ --> APP
    APP -->|"Allowed"| CAP --> UP --> V --> USE --> EX
    APP -->|"Denied"| DONE
    EX -->|"Active hold"| RET --> EX
    EX -->|"Expired"| DEL --> CHECK --> DONE
```

Không gộp “operator nhấn Delete” với `TARGET_POSTCONDITION_VERIFIED`. Đánh giá restrictions/holds trước khi xóa, đảm bảo necessary evidence vẫn được giữ theo authority.

### 9.2. TTL không phải một con số chung

Heap/core dump, minimal sanitized trace, legal forensic evidence và aggregate metrics có retention khác. Người có authority chọn theo legal/purpose/risk/operational constraints; không dùng một số ngày tùy ý như quy định phổ quát.

### 9.3. Deletion per target

Phải xét:

- Local capture scratch.
- Primary restricted vault.
- Artifact replicas/object versions.
- Backups/snapshots.
- Workstation downloads.
- SIEM/APM/incident tickets.
- Vendor copies/contract status.

Không phải mọi hệ thống cho phép purge tức thời; report đúng `REVOKED`, `LOGICALLY_ABSENT`, `PURGE_CONFIRMED`, `WAITING_RETENTION_EXPIRY` hoặc `UNKNOWN_OUTSIDE_COPY`.

### 9.4. Legal holds

Một incident có thể yêu cầu giữ một bản dump làm evidence. Hold cần authority, purpose, scope, owner, review cadence và restricted access. Không dùng hold như quyền tiếp tục debugging unrelated hoặc giữ vô hạn khi không có căn cứ.

### 9.5. Restore/runbook

Một backup restore có thể làm bản dump đã xóa xuất hiện trở lại hoặc expose data tại môi trường chưa kiểm IAM. Restore vào vùng cô lập, apply authoritative deletion/hold ledger, reconcile objects/access before users được xem, và verify.

### 9.6. Disposal evidence

```json
{
  "eventType": "DEBUG_ARTIFACT_DISPOSITION",
  "artifactRef": "ARTIFACT-TEST-042",
  "caseRef": "INC-TEST-017",
  "targetRef": "RESTRICTED-VAULT-v2",
  "disposition": "DELETE_REQUESTED",
  "verificationState": "PENDING",
  "holdState": "NONE_KNOWN_IN_SCOPE",
  "rawDumpBytesLogged": false
}
```

Không set `verificationState=COMPLETE` cho tới khi có postcondition theo target/scope. Nếu chưa kiểm backup/vendor copies, báo rõ.

### 9.7. Retention clock

Xác định điểm bắt đầu TTL: capture, upload/analysis completed, case closed hoặc legal hold released. Không dùng ambiguous `created_at` nếu artifacts có nhiều lần upload/versions; cần policy/clock source phù hợp.

### 9.8. Immutable audit vs dump deletion

Có thể giữ minimal event metadata sau xóa dump theo nghĩa vụ, nhưng không dùng immutable audit sink để lưu toàn raw content. Phân loại audit refs/case metadata và retention riêng.

## 10. JVM heap dump: rủi ro và biện pháp

### 10.1. Heap dump là gì?

Heap dump ghi snapshot của Java heap với objects/references tại thời điểm hoặc theo phương thức capture. Nó có thể giúp điều tra leaks/retained objects. Vì Java strings, buffers, caches, HTTP payloads, authentication state và sensitive DTOs có thể nằm trong heap, dump thường **không có ranh giới field security theo nghiệp vụ**.

### 10.2. Heap dump chứa gì?

Có thể chứa:

- Email/phone/learner IDs/grades trong entity/DTO/caches.
- OAuth/JWT/session credentials hoặc decrypted tokens, tùy lifecycle.
- JDBC connection strings/driver objects.
- Raw or parsed HTTP request bodies.
- Exception messages, prompt/model input, vector metadata.
- Data của nhiều tenants cùng process.

Không khẳng định mọi loại secrets luôn tồn tại tại snapshot; rủi ro phụ thuộc ứng dụng và thời điểm. Nhưng **không thể kết luận an toàn chỉ vì heap được mã hóa trên disk** nếu người xem dump có access/analysis.

### 10.3. Bật tự động khi OOM có trade-off

JVM hỗ trợ cấu hình như `-XX:+HeapDumpOnOutOfMemoryError` và `-XX:HeapDumpPath` trong các phiên bản JVM phù hợp. Bật nó ở production có thể tạo file lớn, tiêu thụ disk và chứa sensitive objects. Trước khi bật phải có destination protected, storage capacity, owner, retention và alert/cleanup; không bật global cho mọi environment không xem xét.

### 10.4. Không chỉ vì có dump flag là đã capture

JVM options có thể không áp trong container thực, path có thể không writable hoặc dump có thể không hoàn tất vì disk. Nếu incident cần evidence, kiểm artifact tồn tại/hash/permissions; không claim dump được lưu chỉ từ flag.

### 10.5. Lựa chọn ít dữ liệu hơn

Trước full heap có thể dùng:

- Heap-used/old-gen occupancy/GC pause metrics.
- Class/object histogram.
- Allocation-rate profiles/JFR event set được giới hạn.
- Cache sizes/eviction counters.
- Synthetic reproduction với concurrency.

Các công cụ vẫn có overhead/nội dung riêng; kiểm actual config và purpose.

### 10.6. Không tin “redact heap file bằng regex”

HPROF là định dạng nhị phân có object graph, offsets, metadata; tìm và thay vài chuỗi email có thể phá format, bỏ secrets nested/encoded, hoặc không loại references. Nếu cần chia sẻ, ưu tiên **derive bounded sanitized findings** (object class counts, allocation patterns, selected safe stack summaries) trong restricted analysis, không export full HPROF đã regex replace và tuyên bố clean.

### 10.7. Capture process/container isolation

Nếu service chung nhiều tenants, heap dump chứa data cross-tenant. Một approval cho tenant A không tự authorize toàn heap tenant B. Có thể cần isolated reproduction/instance, synth data hoặc review broader scope trước capture. Đừng dựa tenant header để filter nội dung heap sau khi chụp.

### 10.8. Operational safety

Heap dump có thể kích hoạt pause, tăng CPU/IO/disk pressure hoặc làm pod bị eviction tùy tool/mode. Thử khả năng vận hành, có circuit breaker/kill switch, storage quotas và rollback; không tạo dump liên tục do repeated OOM trên nhiều instances.

## 11. Thread dump, Java Flight Recorder và profiling

### 11.1. Thread dump ít dữ liệu hơn heap dump, nhưng không phải public

Thread dump thường cho thấy threads, states, stacks, locks, monitor/deadlock information. Nó **không mặc định dump mọi object và giá trị local variables** như heap; tuy vậy:

- Thread names do app đặt có thể chứa user/tenant IDs.
- Stack traces tiết lộ class/method names và internal flows.
- Diagnostic metadata có thể chứa case-related identifiers.
- Captured artifact có thể kèm environment/process metadata.

Vì vậy classification phụ thuộc nội dung/cấu hình; không dán PUBLIC chỉ vì “chỉ có stacks”.

### 11.2. Thread-name hygiene

Anti-pattern:

```java
// Tránh đặt email/case content vào tên thread.
Thread.currentThread().setName(
        "send-email-for-" + learnerEmail);
```

Tên thread có thể xuất trong thread dumps, profiler và loggers. Dùng tên generic, chẳng hạn `notification-worker-07`, còn per-request correlation nằm trong protected structured context có policy/TTL. Không dùng stable subject ID trong tên thread chỉ để debug.

### 11.3. JFR có nhiều loại sự kiện

Java Flight Recorder (JFR) có thể thu thập performance, allocations, GC, thread, I/O và sự kiện khác tùy JVM/settings. JFR thường ít raw heap hơn full heap dump nhưng **không có bảo đảm chung rằng không chứa dữ liệu nhạy**; application-defined events, event names, stack traces và metadata cần review.

### 11.4. Custom JFR events

Ví dụ rủi ro khi custom event record:

```java
// Anti-pattern minh họa: không capture PII vào profiling event.
@jdk.jfr.Name("learning.AssessmentIssue")
public class UnsafeAssessmentEvent extends jdk.jfr.Event {
    public String learnerEmail;
    public String fullRequestJson;
}
```

Nếu commit các fields này, JFR artifact có thể chứa PII/response data. Nên ghi safe category, operation type, latency, opaque caseRef theo policy, không full payload. Tên class `UnsafeAssessmentEvent` và code chỉ để giải thích; không chạy trong production.

### 11.5. Profiling production

Định nghĩa time window, event selection, sampling limits, impact overhead và capture target. Không để profiling/recording liên tục với high-detail settings không rõ retention. Container/VM images, agent config và APM vendors có thể thay đổi capture behavior.

### 11.6. Public diagnostic endpoints

Một endpoint xuất thread info/profiles cho Internet có thể tiết lộ kiến trúc và metadata, dù không có user PII. Access qua management network/authn/authz và minimal exposure. Không để “enable profiler” đồng nghĩa open unauthenticated actuator endpoint.

### 11.7. Analysis output

Thay chuyển full JFR hoặc thread dump cho mọi team, có thể xuất:

- Hot method class group.
- Stalled thread counts.
- Lock contention summary.
- Allocation rates.
- Evidence refs tới protected raw artifact.

Kết luận phải ghi scope/thời điểm/capture settings, không suy profiling có thể chứng minh toàn bộ quá khứ.

### 11.8. Test với synthetic data

Đặt fake email trong thread name/custom JFR event của integration fixture, kiểm xem capture có chứa canary và hệ thống **chặn external release**. Sau đó sửa instrumentation để không ghi raw value rồi test lại; không sử dụng data thật để thử khả năng lộ.

## 12. Core dumps, OS/container diagnostics

### 12.1. Core dump có thể chứa process memory

Core dump ở mức hệ điều hành có thể gồm memory mappings và nội dung process tùy OS/config. Nó có thể chứa decrypted TLS session data, secrets, PII, raw buffers, database client state. Do đó thường phải xem là RESTRICTED theo threat model, kể cả khi file chỉ được tạo để điều tra native crash.

### 12.2. Các nguồn kích hoạt

Crash handler/OS settings, container runtime, debugger hoặc support tooling có thể tạo core files. Kiểm lifecycle thực tế của OS/container/image; không giả định việc JVM dùng managed memory loại hết core dump risk.

### 12.3. Một pod restart chưa chắc xóa file

Dump có thể nằm ở mounted persistent volume, host path, node crash directory hoặc upload sidecar. Rà soát volumes, container security contexts, filesystem permissions, collection agents, orchestration policies và node rotation.

### 12.4. Khả năng capture bị giới hạn đúng chủ đích

Để giảm nguy cơ, production platform có thể disable automatic core dumps hoặc chỉ enable theo approved break-glass. Quyết định phải cân nhắc incident forensics và availability; không vô hiệu hóa bảo vệ pháp y của tổ chức mà không có policy.

### 12.5. Tài nguyên và hiệu năng

Core file kích thước lớn có thể đầy disk, ảnh hưởng node/cluster; cần quota, destination, alert và TTL. Capture permission không đồng nghĩa service vẫn khỏe khi kích hoạt.

### 12.6. Process command line và environment

Diagnostics có thể lộ JVM arguments, environment variables, system properties, mount paths, service endpoints. Tránh secrets trong command-line arguments; hạn env dump và `printenv` vào ticket/CI. Dù secrets được cấp bằng env, chúng vẫn có thể xuất hiện trong core/heap/misc reports.

### 12.7. Linux capabilities/permissions

Host process introspection có thể cần quyền cao (ptrace/debug/privileged container), mở nguy cơ đọc process khác. Không cấp capabilities toàn cluster cho routine debugging; dùng approved, scoped tooling và audit.

### 12.8. Secure investigation

Một native crash có thể cần vendor phân tích. Ưu tiên symbolized stack/minidump có kiểm soát nếu đủ; nếu full core bắt buộc, chuyển trong protected channel với approval, region/contract/retention và evidence. Không tự gọi binary minidump “anonymized”.

## 13. Spring Boot logging: giữ dữ liệu trong boundaries

### 13.1. Structured metadata tốt hơn dump object

Anti-pattern:

```java
log.error("Failed to save learner={}", learnerEntity, exception);
log.debug("payload={}", requestBody);
log.info("Authorization header={}", authorizationHeader);
```

Các lệnh có thể ghi PII, nested fields, credentials hoặc raw message. Logs thường có nhiều recipients, indexes, retention và export khác database.

### 13.2. Safe diagnostic event

```java
log.error(
    "assessment.persistence.failed requestRef={} operation={} reason={}",
    safeRequestRef,
    "SUBMIT_ASSESSMENT",
    "DB_WRITE_TIMEOUT");
```

Ghi requestRef giả/opaque, operation, safe reason code, timestamp, service version, outcome. Không cần email, grade, serialized entity để phát hiện timeout. Nếu stack trace thật cần, capture theo exception policy và kiểm message/causes.

### 13.3. Không để `toString()` của DTO leak

Java record mặc định có `toString()` hiển thị components, Lombok `@Data` cũng có thể sinh `toString` chứa fields. Logging `requestDto` có thể in raw PII. Đừng dựa vào tên class `SafeRequest`; dùng safe logging wrapper hoặc explicit field allowlist.

### 13.4. Parameter binding logs

Hibernate/ORM có logging cho SQL statements và, ở một số phiên bản/category, JDBC bind values. Logging SQL text khác logging bind values; `show_sql` không nhất thiết in giá trị parameters. Khi bật TRACE cho ORM/driver, **xác minh version/category và actual log output**, vì có thể làm lộ email, note hoặc token.

### 13.5. Exception messages do nguồn bên ngoài tạo

`IllegalArgumentException("Invalid email " + email)` làm raw email xuất hiện khi logger ghi exception. Redact ở log sink chỉ là lớp phụ; tốt hơn thiết kế exception message chứa safe codes/references ngay từ nơi throw. Exception từ thư viện có thể chứa URL/headers/query; review/chặn trước external telemetry.

### 13.6. MDC/tracing context

MDC có thể lưu `tenantRef`, `learnerRef` hoặc email, và tự gắn vào mọi log của thread. Chỉ dùng approved context fields, tránh full user identifiers khi không cần, clear context đúng ở thread pools và async boundaries. Không truyền raw bearer token làm correlation ID.

### 13.7. Logger level là config có rủi ro

Bật DEBUG/TRACE có thể làm lộ request/SQL payload do libraries có behavior khác nhau. Review level changes như một privileged production change, có expiry/rollback và test. Không để nhân viên bật TRACE qua HTTP request header từ Internet.

### 13.8. Spring Boot profile boundaries

Dev/test có thể có verbose logs nhưng chỉ dùng synthetic fixtures. Production profile cần safe defaults, không activate debug flags ngẫu nhiên qua môi trường/cấu hình copy. Một `application-dev.yml` vô tình deploy lên production có thể mở logging; CI kiểm packaged config và runtime effective properties.

## 14. Spring Boot Actuator và diagnostic endpoints

### 14.1. Quản lý bề mặt Actuator

Spring Boot Actuator có management endpoints tùy dependencies/config/version; một số khả năng quản lý như health, metrics, loggers, thread/heap diagnostics khi enabled có thể tiết lộ runtime information. **Không giả định mọi endpoint luôn exposed/enable mặc định**; kiểm effective configuration ở phiên bản đang dùng.

### 14.2. Heapdump endpoint

Nếu `heapdump` endpoint enabled và exposed, người có quyền gọi có thể tải snapshot chứa sensitive heap. Cần restrict access ở management plane, authn/authz/network boundaries, explicit incident approval, audit và controlled artifact storage. Không expose unauthenticated trên Internet.

### 14.3. Env/configprops

Endpoints mô tả environment/configuration có thể có sanitization theo framework/version. **Sanitization/masking không là lý do public endpoint**, và custom properties có thể không được nhận diện hết. Review thực tế output với synthetic secret fixtures.

### 14.4. Loggers endpoint

Nếu cho thay logger levels động, một actor có thể bật TRACE rồi thu PII từ subsequent requests. Hạn write access, set time-bounded changes/rollback, audit actor/reason. Không cấp quyền rộng chỉ vì endpoint không trực tiếp trả secrets.

### 14.5. Management server tách mạng

Có thể dùng separate management port/network, authentication và gateway rules theo architecture. Tách port không tự đủ nếu được route public/proxy sai. Test authorization từ network/role thực tế.

### 14.6. Mẫu cấu hình giảm exposure

```yaml
# Ví dụ học tập, kiểm tra version và deployment thực tế.
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
```

Với config này, các endpoints khác không được expose qua web theo include list, nhưng production còn có JMX/other transports, other app routes và custom management endpoints phải kiểm. **Không xem YAML một mình là audit**; kiểm actual reachable paths, credentials và proxy.

### 14.7. Local file capture vs HTTP download

Đôi khi trực tiếp capture restricted local file dưới operator control an toàn hơn mở remote diagnostic download endpoint. Tuy nhiên local storage cũng có rủi ro; lựa chọn dựa operational needs, incident scope, ACL, deletion và transfer controls.

### 14.8. Spring DevTools

Spring Boot DevTools phục vụ phát triển và có behavior riêng, không nên vô tình đưa vào production/runtime không phù hợp. Kiểm packaging/dependency/profile, không bật remote developer features trong production chỉ để debug nhanh.

## 15. REST/HTTP request-response dump control

### 15.1. Raw body logging đặc biệt rủi ro

Một endpoint `POST /assessments/submit` có thể chứa câu trả lời thi, learner token, file attachments và trace metadata. Logging toàn body để điều tra 400/500 tạo PII copies với retention/ACL khác.

### 15.2. Controller/Filter/Interceptor

`ContentCachingRequestWrapper` hoặc response wrappers có thể cho code đọc body đã cache trong một số luồng, nhưng việc cache/log raw content rất nhạy, tiêu thụ memory và có semantics phụ thuộc thời điểm body được consume. Không thêm filter logging mọi JSON cho production. Nếu cần requestRef/timing/status, log chỉ metadata.

### 15.3. HTTP clients/Feign/WebClient

Client-side wire logging có thể capture outbound Authorization, body và response từ external vendors. Kiểm `FULL` logging level ở HTTP clients và actual effective config, không bật globally; exception/retry interceptors cũng có thể dump body.

### 15.4. Gateway/proxy/WAF

Reverse proxies, API gateways và WAF có thể ghi URI, headers, payload samples hoặc block reasons. Một service log an toàn chưa đủ nếu edge gateway vẫn lưu raw query/cookie. Inventory tất cả collection points, region/retention/vendor access.

### 15.5. HAR capture

Browser HAR có thể chứa cookies, auth headers, URLs, request/response bodies và timings; ngay cả khi chỉ xem UI bug, cần sanitize/inspect trước share. Browser screenshot cũng có thể lộ user data hoặc session state. Tốt nhất reproduce với synthetic account khi được.

### 15.6. Response-body capture cho debugging

Nếu buộc phải capture một response, scope endpoint/tenant/case và được duyệt; test redaction ở nested properties, headers, attachments và alternate representations. Không bật global body capture khi tìm bug một user.

### 15.7. URL/query parameter leakage

Đưa `email`/`token` vào URL làm chúng xuất hiện ở access logs, browser history, referrer hoặc APM. Không dựa vào việc “body logging đã tắt” để kết luận an toàn. Thiết kế APIs tránh direct PII trong URLs khi có thể và bảo vệ logs.

### 15.8. Error response và echo

Một error handler có thể serialize rejected payload/SQL value hoặc exception cause. Dùng normalized error response với requestRef/code và context không nhạy; ghi safe diagnostic metadata. Không gửi stack traces/raw field values tới client.

## 16. PostgreSQL và database dump control

### 16.1. Full database dump mang nội dung gốc

`pg_dump` có thể sao lưu schema và dữ liệu của tables/objects theo options/privileges. Nếu dùng để reproduce lỗi ở laptop, nó tạo copy dữ liệu sản xuất gồm những columns/rows ngoài mục đích. **Đừng dùng full prod dump như test fixture mặc định.**

### 16.2. Ưu tiên phương án ít dữ liệu hơn

- Dùng synthetic rows tái hiện constraints/race/locking.
- Reproduce bằng structure/schema-only backup nếu lỗi liên quan schema, **kiểm DDL comments/defaults** không chứa secrets.
- Dùng aggregate counts/EXPLAIN plans với bounded context.
- Tạo scoped/test dataset trong restricted environment khi thật cần.
- Chỉ xuất approved fields/rows và kiểm actual artifact.

### 16.3. Schema-only có thể vẫn nhạy

DDL chứa table/column names, comments, defaults, function definitions, access patterns và infrastructure information. Một dump không có row data chưa chắc public. Review trước vendor share.

### 16.4. SQL `EXPLAIN`

`EXPLAIN` giúp xem query plan; `EXPLAIN ANALYZE` thực thi query (với behavior/side effects tùy statement), có thể ảnh hưởng dữ liệu/hiệu năng. Không chạy trong production chỉ để debug mà không xem permissions/impact. Plan text/SQL cũng có thể tiết lộ constants/relations.

### 16.5. SQL literals và bind values

`SELECT ... WHERE email='person@example.test'` có thể xuất thẳng email trong statement logs; parameterized query giảm nguy cơ đưa literals vào SQL text nhưng logger/driver có thể ghi values. Cần hạn logging, test actual output và protected context.

### 16.6. Row/column projection

Một lỗi liên quan `assessment_score` có thể chỉ cần synthetic score patterns hoặc approved minimal records; không cần `full_name`, `guardian_phone`, `support_note`. Đánh giá both columns/rows, tenant, time window, purpose và output.

### 16.7. Database exports vào BI/CSV/XLSX

Một CSV được tạo từ psql/BI dù không gọi `pg_dump` vẫn là data dump nếu chứa records; Excel hidden sheets/comments/metadata có thể rò thêm. Output contract, storage/retention/transfer control như với database snapshot.

### 16.8. Restore không phải môi trường sạch

Test DB restore từ production dump vẫn là production-derived data; staging có network rộng và logging verbose hơn, nên nguy cơ tăng. Dùng isolated environment, approved transformation, credentials, TTL, delete/reconciliation; ưu tiên synthetic fixtures.

## 17. Kafka/AMQP message dumps, DLQ và replay

### 17.1. Debug một consumer không có nghĩa đọc toàn broker

Khi message xử lý thất bại, engineer có thể muốn export topic hoặc replay toàn lịch sử. Full event payload có thể chứa learner IDs, grades, support notes, headers, tokens và tenant identifiers. Hạn phạm vi theo eventId/schemaRef/partition/time, hoặc dùng synthetic event tái hiện.

### 17.2. Diagnostic tối thiểu cho consumer

```json
{
  "eventType": "MESSAGE_PROCESSING_FAILED",
  "eventRef": "EVT-SYNTH-017",
  "schemaRef": "LearnerStatusChanged-v2",
  "consumerRef": "notification-worker",
  "attemptNo": 3,
  "reasonCode": "UNSUPPORTED_EVENT_STATE",
  "quarantineRef": "RESTRICTED-EVENT-017",
  "rawPayloadInLog": false
}
```

Tất cả là dữ liệu giả. `rawPayloadInLog=false` phải được kiểm thực; cờ tự khai không chứng minh error/stacktrace không có message body.

### 17.3. Dead-letter queue chứa payload gốc

DLQ có thể chứa raw failed message, headers, stack trace hoặc connector metadata. Nó phải inherit classification tương xứng source, có separate ACL/retention và egress review. Không gửi nguyên DLQ entry vào Slack/email/ticket chỉ để nhờ trợ giúp.

### 17.4. Message key và headers

Producer có thể đặt Kafka key = email, user ID hoặc signed URL; event body đã redact vẫn rò qua key/header. Debug dump tool cần inspect **payload + key + headers + metadata** trong protected environment, không chỉ JSON body.

### 17.5. Replay và deleted subjects

Replay topic cũ có thể tái tạo dữ liệu người học đã xóa, kể cả khi current DB đã purge; consumer nên kiểm authoritative deletion/retention state và version/tombstone epochs trước khi rehydrate. Replay trong staging từ raw prod topic cũng tạo data copy mới.

### 17.6. Consumer snapshots

Một connector/stream processor có thể lưu state stores/checkpoints, changelog topics và disk snapshots. Không quên khi xóa/retention hoặc incident scope, vì đó là diagnostic/copy artifacts nằm ngoài primary topic.

### 17.7. Broker introspection permissions

Chỉ cho authorized operators xem messages trong case, không mở quyền consume mọi topic cho toàn dev team. Read topic metadata có thể khác read payload; audit mọi download/replay có khả năng đọc personal data.

### 17.8. Schema debugging an toàn

Nếu lỗi Avro/Protobuf/JSON Schema, thường đủ schema version, field path, wire compatibility metadata và synthetic payload cùng format. Không nhất thiết cần event production có email/grade thật.

## 18. Network capture, PCAP và decrypted traffic

### 18.1. PCAP có thể ít hoặc nhiều dữ liệu

Một packet capture ở điểm mạng chỉ thấy encrypted TLS records có thể giới hạn nội dung nhưng vẫn chứa IP, ports, SNI trong những tình huống cụ thể, timing và traffic patterns. Capture ở điểm **trước encryption/sau decryption** hoặc qua proxy có khả năng chứa HTTP headers/body, credentials và personal data. Mức nhạy phụ thuộc điểm thu và cấu hình.

### 18.2. Scope và filter

Ưu tiên flow metadata/latency/histogram trước full packet payload. Nếu cần PCAP, giới hạn target service/ports/time, capture size và packet fields theo công cụ, với authorization. Không đặt sniffer trên toàn cluster để điều tra timeout một microservice khi không có căn cứ.

### 18.3. Không coi IP address luôn vô hại

Địa chỉ IP, device identifiers, DNS queries và timing có thể liên kết user/tenant/organization hoặc tiết lộ nội dung hoạt động. Dù payload TLS encrypted, network metadata vẫn cần classification và retention.

### 18.4. TLS key material

Không thu/share TLS session keys hoặc decrypted proxy captures ngoài scoped incident response. Một SSL key log có thể làm traffic trước đó giải mã được nếu có captures tương ứng; bảo vệ như secret material và rotate/revoke theo policy khi lộ.

### 18.5. HAR khác PCAP

HAR thường mô tả HTTP exchanges ở browser/devtools và có thể chứa application-layer contents kể cả HTTPS đã được browser giải mã. PCAP trên wire có thể chỉ thấy ciphertext khi TLS đúng; không đồng nhất hai loại, phải đánh giá actual data.

### 18.6. Vendor capture agents

APM/observability/network tools từ vendor có thể giữ data ở cloud khác vùng; review product config, default sampling, legal basis/contract, retention, employee access và ability to delete. Không bật full request capture nếu mục đích chỉ là latency.

### 18.7. PCAP redaction giới hạn

Xóa IP/email trong bản text export không chắc loại toàn sensitive metadata trong raw PCAP. Nếu không chứng minh sanitization, không chuyển file thành INTERNAL/PUBLIC. Xuất derived safe summaries như flow counts/latencies khi đủ.

### 18.8. Network incident notes

Ghi kết luận về destination, packet loss, retransmission và safe flow references; tránh toàn URLs chứa signed parameters, cookies hoặc query PII. Nếu cần exact request header làm evidence, lưu protected artifact có TTL/approval.

## 19. Screenshots, browser recordings và UI diagnostics

### 19.1. Ảnh có thể là “dump” trực quan

Screenshot dashboard có learner names, grades, email, health/support notes hoặc admin tokens có thể bị đưa vào issue tracker công khai. Một video session replay thường ghi nhiều hành động/fields hơn ảnh tĩnh. Quản trị như một data artifact, không coi “chỉ là ảnh lỗi giao diện” là vô hại.

### 19.2. Reproduce bằng synthetic account

Với lỗi layout, dùng test learner có dữ liệu fake/synthetic và state tương tự; nếu bug phụ thuộc unicode, long names, null fields, timezone, tạo fixtures không chứa PII. Đây thường là cách tốt hơn chụp màn hình account thực.

### 19.3. Browser console

`console.log(userProfile)` có thể hiển thị raw response; browser crash reports, extension logs và devtools exports có thể giữ giá trị ngoài database. Không copy nguyên console với tokens vào ticket.

### 19.4. Screen recording

Recording có thể chứa tabs khác, notifications, clipboard, private messages và credentials. Giới hạn capture window/app, tắt notifications không cần, kiểm preview trước share, và có quyền/retention phù hợp; blur sau ghi có thể bỏ sót frames.

### 19.5. Image redaction

Che vùng PII trên screenshot có thể đủ cho một số tình huống, nhưng cần kiểm pixels gốc, thumbnails, metadata, history/version của công cụ chỉnh sửa và export đúng final version. Không đính kèm original cùng redacted copy.

### 19.6. PDF/Office embedded content

Một tài liệu screenshot đã đặt vào DOCX/PDF có thể còn comments, tracked changes, hidden sheets hoặc underlying searchable text. Kiểm format-specific content trước external share; visual inspection không tự đủ.

### 19.7. Safe screenshot policy

Ghi assetRef, purpose, classification, recipient, expiry và review state. Không chia sẻ qua public channels vì “ảnh chỉ có PII một phần”. Hạn link preview/auto indexing nếu ảnh chứa dữ liệu nhạy.

### 19.8. Dữ liệu học viên chưa thành niên

Nếu platform phục vụ trẻ em/học viên nhỏ tuổi, việc capture màn hình có hình ảnh/guardian contact có thể cần controls đặc biệt theo pháp luật/chính sách áp dụng. Không suy quyền chụp/chia sẻ chỉ vì nhân viên support có quyền xem trang đó.

## 20. CI/CD, unit tests, integration tests và snapshot artifacts

### 20.1. Test logs là data store

JUnit XML/HTML reports, failed assertions, test snapshots, build logs, screenshots, temporary files, coverage/profiler outputs và core dumps có thể được giữ bởi CI provider. Một assert như:

```java
assertEquals(expectedLearnerEntity, actualLearnerEntity);
```

có thể khiến framework in `toString()` của cả hai objects vào test failure report. Nếu tests dùng production-derived data, report chứa PII. Tránh assertion messages tự in raw payload; dùng synthetic fixture và safe field-specific comparisons.

### 20.2. Test fixture phải tổng hợp

```json
{
  "learnerRef": "SYNTH-LEARNER-017",
  "tenantRef": "SYNTH-TENANT-A",
  "email": "student17@example.test",
  "assessmentScore": 87,
  "completionState": "FINAL"
}
```

`example.test` dùng cho ví dụ. Không sao chép production row rồi chỉ thay `full_name`; timestamps, course, scores, free text và stable IDs vẫn có thể link người thật.

### 20.3. Snapshot testing

Snapshot test lưu JSON/HTML/UI output để so sánh. Nếu snapshot được sinh từ real API traffic, nó có thể trở thành data export trong Git repository và build artifacts. Tạo synthetic input, redact deterministic fields phù hợp, review những snapshot được commit.

### 20.4. Debug artifacts theo failure

Một CI option `upload all test artifacts on failure` có thể đẩy heap/trace/http dump lên third-party CI with broad access. Chỉ allowlist artifacts được phê duyệt; raw captures quarantine riêng nếu cần, TTL và role.

### 20.5. Secrets ở command output

Build scripts có thể bật shell `set -x` hoặc in environment variables/command arguments, làm lộ tokens trong logs. Dùng secret store, masking bổ sung, tắt verbose printing; đừng nghĩ CI masker bắt mọi biến thể/encoding của secret.

### 20.6. Testcontainer/local DB restore

Một Docker volume của Postgres test có thể giữ dữ liệu sau test nếu cleanup fail. Dùng synthetic seeds, cleanup on success/failure, resource TTL; không restore raw production DB vào Testcontainers chỉ để reproduce lỗi.

### 20.7. Coverage reports

Source-code coverage thường không cần raw user records, nhưng test names/logs có thể chứa IDs hoặc query strings. Phân biệt code coverage metrics ít nhạy với logs/artifacts đi kèm; audit upload manifest.

### 20.8. CI permissions

Không cho mọi contributor ngoài tổ chức tải restricted debug artifacts hoặc access secrets of production. Phân quyền runner/tokens, pull request from forks, environment approvals và artifact retention; test explicit access paths trong hệ thống đang dùng.

## 21. Database test data: tránh raw clone khi debug

### 21.1. “Lấy một record thật” vẫn có thể quá phạm vi

Một nhân viên cần reproduce bug format ngày sinh có thể dùng synthetic date edge case, không cần lấy hồ sơ người thật. Khi dữ liệu cá nhân có nhiều trường, `SELECT * WHERE id = ...` tạo unnecessary exposure.

### 21.2. Model source fields theo purpose

Ví dụ lỗi đếm attempts theo learner chỉ cần:

```sql
-- Bảng và dữ liệu synthetic giả định, không dùng production.
SELECT learner_ref, course_ref, attempt_no, submitted_at
FROM test_assessment_attempts
WHERE tenant_ref = 'SYNTH-TENANT-A';
```

Không lấy email, phone, support notes, identity documents nếu không ảnh hưởng logic. Khi join/dedup cần stable key trong protected compute, không tự xuất key ra artifacts rộng.

### 21.3. Referential integrity

Synthetic data phải tái hiện constraints/timing/collision/foreign keys phù hợp; nếu random data không thể reproduce, hãy tạo fixtures theo business rules thay vì copy production snapshot. Có thể dùng distributions tổng hợp đã duyệt khi thật cần mà không giữ person-level records.

### 21.4. Sanitized copy vẫn phải đánh giá

Một SQL dump thay email bằng fake nhưng giữ rare course, exact timestamps, score và free-text notes vẫn có thể linkable. Đây là production-derived dataset, không phải guaranteed anonymous/synthetic. Cần privacy assessment trước khi chia sẻ.

### 21.5. Tránh phá data integrity

Không randomize grade/label của bản dữ liệu nghiệp vụ thật để thử nghiệm nếu việc đó ảnh hưởng audit hoặc quyết định học viên. Tách test environment, tạo dữ liệu mới hoặc approved transformations có kiểm utility.

### 21.6. Row-level selection và tenant risk

Một bug ở tenant A không tự authorize lấy toàn DB đa tenant. Nếu cần scoped copy, xác minh relationship, include chỉ rows/fields cần và xử lý foreign keys. Nếu DB engine không hỗ trợ an toàn trong phạm vi đó, cân nhắc restricted analysis thay external copy.

### 21.7. Expiration và restore

Dev/test DBs thường có privileges lỏng hơn và không có automated retention. Dữ liệu nhạy phải có owner, TTL, cleanup evidence và network/IAM; restore từ backup không được tái tạo removed data without reconciliation.

### 21.8. Không public sample “để hỏi AI”

Đưa raw production SQL dump, stack trace chứa PII hoặc credentials cho external AI/tool là một data transfer; cần purpose/contract/security review, không làm mặc định. Ưu tiên minimal synthetic reproduction và sanitized code/snippet.

## 22. Redaction và sanitization: kỹ thuật và giới hạn

### 22.1. Hierarchy giảm dữ liệu

1. **Không capture** nếu mục tiêu có thể giải bằng metadata.
2. **Tạo synthetic** phù hợp root cause.
3. **Projection trước capture** (select/query/log field allowlist).
4. **Aggregate/bound values** khi cần analytics.
5. **Redact/tokenize** phần cần giữ trong protected workflow.
6. **Restricted raw dump** chỉ khi được duyệt và alternatives không đủ.

Redaction sau khi dump đã tạo không xóa source copy hoặc transient logs; luôn ưu tiên giảm dữ liệu trước ranh giới.

### 22.2. Whitelist và blacklist

Blacklist các keys `password,email` có thể bỏ `guardianPhone`, `apiSecret`, nested fields hoặc binary attachments. Whitelist safe fields + schema validation thường dễ review hơn cho structured outputs, nhưng vẫn cần xem field values/context và unknown paths.

### 22.3. Structured JSON masking

```json
{
  "requestRef": "REQ-SYNTH-017",
  "routeTemplate": "/assessments/{assessmentRef}/submit",
  "status": 500,
  "errorCode": "ASSESSMENT_WRITE_TIMEOUT",
  "elapsedMillis": 1200
}
```

Giữ route template thay actual path nếu path chứa identifiers; không gửi raw request body hay input tokens. Nếu `requestRef` liên kết được với user, audit/context store phải có quyền.

### 22.4. Regex redaction giới hạn

Regex có thể nhận email/phone theo pattern nhất định, nhưng không nhận mọi tên riêng, rare event, JSON nested field, encoded token, secrets trong stack trace hoặc binary. Test detector false negatives/positives và không tuyên bố artifact clean chỉ từ “0 matches”.

### 22.5. Hash/token không tự vô danh

`SHA-256(email)` có thể bị dictionary attack; HMAC khi giữ key an toàn có thể giảm offline guessing cho actor không có key, nhưng digest ổn định vẫn linkable. Token vault có mapping lại người thật; phân loại theo context.

### 22.6. Core/heap binary

Không thay bytes ngẫu nhiên rồi coi an toàn; dump binary có object references/format, có thể không parse nữa và vẫn còn secrets. Derived safe summaries từ restricted analysis thích hợp hơn, còn raw file giữ RESTRICTED theo lifecycle.

### 22.7. Differential privacy không phải magic filter

Một count có noise không tự DP nếu thiếu adjacency, sensitivity, mechanism và composition budget; DP cho aggregate queries không bảo vệ heap dump, SQL logs hay HTTP body chứa raw PII. Đánh giá loại output cụ thể.

### 22.8. Redaction verification

Với text/JSON/CSV/HAR, kiểm actual output bytes, nested/encoded variants, metadata và recipient contract trong protected environment. Với PDFs/images, kiểm hidden text/EXIF/thumbnails. Một file có hậu tố `_redacted` không là evidence.

## 23. Mẫu kiến trúc debug capture có kiểm soát

### 23.1. Pipeline mẫu

```mermaid
flowchart TD
    REQ["Request with case and hypothesis"]
    POL["Trusted purpose/approval/risk policy"]
    OPT{"Least invasive mode?"}
    META["Safe counters/stacks/metadata"]
    SYN["Synthetic reproduction"]
    RAW["Scoped high-risk capture"]
    VAULT[("Restricted artifact vault")]
    ANA["Controlled analysis"]
    OUT["Approved minimal findings"]
    AUD[("Safe audit / decision history")]
    EXP["Retention and deletion workflow"]
    REQ --> POL --> OPT
    OPT --> META --> OUT
    OPT --> SYN --> OUT
    OPT --> RAW --> VAULT --> ANA --> OUT
    POL --> AUD
    VAULT --> AUD
    VAULT --> EXP
    OUT --> EXP
```

Không có đường mặc định từ RAW sang public issue tracker/external AI. Nếu phải share vendor, cần separate transfer gate theo policy.

### 23.2. Sự kiện chấp thuận

```json
{
  "eventType": "DEBUG_CAPTURE_APPROVED",
  "caseRef": "INC-TEST-017",
  "captureRef": "CAPTURE-TEST-041",
  "captureType": "JFR_PROFILE",
  "sourceRef": "ASSESSMENT-SERVICE-INSTANCE-07",
  "scopeRef": "APPROVED-5-MIN-WINDOW",
  "policyVersionRef": "DEBUG-DUMP-CONTROL-v3",
  "approvedByRef": "AUTHORIZED-REVIEWER",
  "retentionPolicyRef": "DIAGNOSTIC-ARTIFACT-v2",
  "rawPersonalValuesInAudit": false
}
```

Giá trị giả lập, không thể dùng làm approval thật. Trusted workflow phải xác minh actor/authority và exact capture scope.

### 23.3. Control-plane vs data-plane

Control-plane quản lý request, approval, artifactRefs, policies, retention, access logs. Data-plane thực hiện capture, upload, analysis/delete. Không cho data-plane bypass control-plane chỉ bằng field `approved=true` do untrusted caller gửi.

### 23.4. Capture executor

Một executor nên:

- Check approval validity và identity ngay trước capture.
- Validate target service/instance/environment/capture type.
- Enforce size/time/scope quotas.
- Write only authorized destination, no public temp paths.
- Calculate integrity metadata without dumping raw content to logs.
- Record capture outcome semantics (requested vs actual created/uploaded).
- Trigger expiry/delete workflow.

### 23.5. Rủi ro time-of-check/time-of-use

Approval cho pod A có thể bị dùng cho pod B nếu target pointer thay đổi. Bind approval vào stable workload instance identity/version hoặc validate right before operation; không dùng human-readable service name như đủ authority cho mọi pods/tenants.

### 23.6. Idempotency và duplicate dumps

Crash/retry capture có thể tạo nhiều files. Dùng captureRef/idempotency policy và detect duplicates, có cleanup cho orphan artifacts; không giả định một request chỉ tạo một file.

### 23.7. Nếu uploader thất bại

Local dump có thể còn trên disk khi upload lỗi. Cleanup/retry theo policy, alert owner, kiểm không mount public volume; không chỉ log “upload failed” rồi quên file.

### 23.8. Post-capture verification

Kiểm actual destination, ACL, size, type, classification, checksum/integrity, TTL/hold và owner. Một capture “SUCCESS” chỉ có nghĩa thao tác tạo file xong, chưa đồng nghĩa artifact được quản lý đúng.

## 24. Java/Spring Boot: safe diagnostic DTO và error handling

### 24.1. Controller không echo raw input

Anti-pattern:

```java
@ExceptionHandler(Exception.class)
public Map<String, Object> handle(
        Exception exception,
        HttpServletRequest request) {
    return Map.of(
            "error", exception.toString(),
            "headers", Collections.list(request.getHeaderNames()),
            "query", request.getQueryString());
}
```

Kể cả snippet chỉ trả **tên** headers thay vì values, việc echo query string và exception text vẫn có thể lộ identifiers; các handlers phổ biến còn tệ hơn nếu trả header values/body. Không gửi stack trace/raw SQL vào HTTP response.

### 24.2. DTO lỗi tối thiểu

```java
package com.example.learning.diagnostics;

public record SafeApiError(
        String requestRef,
        String errorCode,
        String message
) {}
```

```java
package com.example.learning.diagnostics;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class SafeErrorAdvice {
    private final SafeRequestRefProvider requestRefs;
    private final SafeIncidentLogger incidentLogger;

    public SafeErrorAdvice(
            SafeRequestRefProvider requestRefs,
            SafeIncidentLogger incidentLogger) {
        this.requestRefs = requestRefs;
        this.incidentLogger = incidentLogger;
    }

    @ExceptionHandler(UnexpectedAssessmentFailure.class)
    public ResponseEntity<SafeApiError> onFailure(
            UnexpectedAssessmentFailure ex) {
        var ref = requestRefs.currentOpaqueRef();
        incidentLogger.record("ASSESSMENT_PROCESSING_FAILED",
                ref, "INTERNAL_WRITE_FAILURE");
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(new SafeApiError(ref,
                        "ASSESSMENT_UNAVAILABLE",
                        "The request could not be completed."));
    }
}
```

`SafeRequestRefProvider`, `SafeIncidentLogger` và `UnexpectedAssessmentFailure` là types app-specific chưa triển khai. Ví dụ cố ý không log `ex.getMessage()`/raw stack; production có thể cần protected exception capture ở một channel được phép, đồng thời đảm bảo requestRef không chứa PII, audit đáng tin và response semantics đúng.

### 24.3. Debug context allowlist

```java
package com.example.learning.diagnostics;

import java.util.Map;

public final class SafeDiagnostics {
    public static Map<String, Object> databaseTimeout(
            String requestRef,
            String operation,
            long durationMillis) {
        return Map.of(
                "requestRef", requestRef,
                "operation", operation,
                "elapsedMillis", durationMillis,
                "reasonCode", "DB_TIMEOUT");
    }
}
```

Ứng dụng phải validate inputs thật sự safe (ví dụ `operation` là enum đã duyệt, requestRef opaque). `Map.of` không tự an toàn nếu caller nhét email vào các values. Không dùng map này để lưu exception object/raw entity.

### 24.4. Chặn tự động bật body capture theo request

```java
// Anti-pattern minh họa:
if ("true".equals(request.getHeader("X-Debug-Dump"))) {
    log.info("rawRequest={}", rawRequestBody);
}
```

Header do client kiểm soát không là approval. Một trusted feature flag có authority, target/time scope, TTL, reviewer và protected destination; không log raw body vào default log sink ngay cả khi flag đúng.

### 24.5. Contract cho safe logging

```yaml
diagnostic_event_contract:
  event_type: ASSESSMENT_PROCESSING_FAILED
  allowed_fields:
    - requestRef
    - operationCode
    - reasonCode
    - elapsedMillis
    - serviceVersionRef
  forbidden_fields:
    - learnerEmail
    - bearerToken
    - rawRequestBody
    - assessmentAnswers
    - fullEntity
    - sqlBindValues
  unknown_fields: DENY
  sink_classification: INTERNAL_WITH_PROTECTED_REFS
```

Contract phải được validator/mapper enforce; nó không thay actual output tests, và một opaque requestRef có thể linkable trong protected catalog.

### 24.6. Structured output vs manual string concatenation

Việc gọi `log.info("email="+email)` khiến sink không biết field classification. Dùng event names và field allowlist rõ, lập controls ở shared logger wrappers và sink; không tin rằng structured logging tự sanitize mọi properties.

### 24.7. Async executors

Spring @Async, Reactor, Kafka listener và thread pools có context propagation khác nhau. Nếu MDC giữ accountRef/tenantRef từ request trước, logs có thể gắn sai người hoặc lộ dữ liệu. Reset context ở boundaries, không dùng raw PII làm correlation; test concurrency.

### 24.8. Logging failures

Nếu safe audit sink down, hệ thống phải có failure policy cân bằng availability/critical compliance. High-risk debug capture nên fail closed hoặc durable restrict queue theo policy; routine user operation có thể tiếp tục với minimum diagnostic metadata và alert. Không tự switch sang raw println để “không mất log”.

## 25. Java/Spring Boot: điều khiển quyền capture qua service

### 25.1. Input request không phải approval

```java
package com.example.learning.diagnostics;

public record CaptureProposal(
        String incidentRef,
        String captureType,
        String targetInstanceRef,
        String reasonCode
) {}
```

HTTP request chứa `CaptureProposal` chỉ là yêu cầu; không nhận `approved=true`, `admin=true` hoặc arbitrary destination URL là nguồn authority. Actor và incident policy phải từ trusted platform.

### 25.2. Service boundary

```java
package com.example.learning.diagnostics;

import java.util.Objects;

public final class ControlledCaptureService {
    private final VerifiedOperatorProvider operators;
    private final TrustedCaptureApprovalRegistry approvals;
    private final DiagnosticCaptureExecutor executor;
    private final SafeCaptureAudit audit;

    public ControlledCaptureService(
            VerifiedOperatorProvider operators,
            TrustedCaptureApprovalRegistry approvals,
            DiagnosticCaptureExecutor executor,
            SafeCaptureAudit audit) {
        this.operators = Objects.requireNonNull(operators);
        this.approvals = Objects.requireNonNull(approvals);
        this.executor = Objects.requireNonNull(executor);
        this.audit = Objects.requireNonNull(audit);
    }

    public CaptureDecision request(CaptureProposal proposal) {
        var actor = operators.requireVerifiedOperator();
        var approval = approvals.requireValidFor(
                actor, proposal.incidentRef(),
                proposal.captureType(),
                proposal.targetInstanceRef());

        if (!approval.allowed()) {
            audit.record(actor.auditRef(), proposal.incidentRef(),
                    "CAPTURE_DENIED", approval.reasonCode());
            return CaptureDecision.DENIED;
        }

        var ref = executor.captureIntoRestrictedVault(
                approval.boundTargetRef(),
                approval.boundCaptureMode(),
                approval.boundDestinationRef());

        audit.record(actor.auditRef(), proposal.incidentRef(),
                "CAPTURE_EXECUTED", ref.safeOutcomeCode());
        return CaptureDecision.ACCEPTED_FOR_VERIFICATION;
    }
}
```

Các types/methods là skeleton minh họa, chưa chạy được nếu thiếu implementations. Production cần transactional/durable audit, approval scope/time/version binding, idempotency, safe exception handling, file cleanup/retention, upload verification, per-instance limits và operator break-glass process.

### 25.3. Không cho caller chọn shell command

Đừng thiết kế `POST /debug/execute?cmd=...` để bất kỳ admin nào chạy arbitrary shell trong production. Capture executor nên có allowlisted modes được đánh giá (safe metrics, histogram, approved heap dump) và target identity; không thực thi lệnh tùy ý từ HTTP.

### 25.4. Capture status semantics

`ACCEPTED_FOR_VERIFICATION` không có nghĩa dump clean, uploaded đúng bucket, retention active hay incident resolved. Có thể tách:

```text
REQUESTED → AUTHORIZED → CAPTURING → CREATED
→ UPLOAD_VERIFIED → CLASSIFICATION_ASSIGNED
→ AVAILABLE_TO_JIT_INVESTIGATOR → DISPOSITION_PENDING
→ DELETION_OR_HOLD_VERIFIED
```

### 25.5. Secret isolation

Executor có thể cần privileged permissions để đọc heap/process. Không trao nó cho toàn API server nếu có thể dùng brokered short-lived privileged component. Không log raw command args/env, không trả full path/capability URL trong response cho requester không đúng quyền.

### 25.6. Output preview

Không cung cấp direct download binary dump trong standard API response; API có thể trả status + opaque artifactRef, và investigator sử dụng authorized vault access riêng sau review. Ngay cả “preview first 1 KB” của heap binary có thể chứa content không kiểm soát.

### 25.7. Quota và anti-abuse

Giới hạn capture count per incident/service, bytes, concurrency, duration; cảnh báo repeated attempts và denied captures. Không xem limit là bảo đảm privacy, nhưng giảm overcollection/DoS khi credentials bị lạm dụng.

### 25.8. Kill switch

Có thể tắt capture pipeline khi phát hiện leak hoặc overload; kill switch phải scoped, reliable và auditable. Khi tắt, xử lý orphan temp files/partial uploads, không chỉ stop mới và bỏ artifacts cũ.

## 26. Case study A: JVM OOM và heap dump bị đưa lên kho chia sẻ chung

### 26.1. Bối cảnh

Hệ thống học trực tuyến báo `OutOfMemoryError` khi 10.000 học viên nộp bài gần giờ chót. Nhóm backend bật heap dump và đặt output trong thư mục được collector tự upload sang bucket `debug-shared`. Bucket có quyền đọc cho nhiều nhân viên, bao gồm nhóm không tham gia xử lý điểm.

### 26.2. Dữ liệu có nguy cơ trong dump

- JPA/Hibernate entities đang xử lý điểm và bài làm.
- Authentication/session objects, possibly bearer/refresh tokens.
- Cache về đăng ký khóa học và student profile.
- HTTP bodies/temporary arrays.
- Database connection settings, internal URLs.
- Dữ liệu của nhiều tenants/processes cùng JVM.

Không suy chắc mọi object có mặt; đánh giá snapshot theo actual runtime và audit storage access.

### 26.3. Root cause kỹ thuật vs privacy issue

Kỹ thuật có thể phát hiện memory leak từ một cache giữ references quá lâu, nhưng điều đó không hợp thức hóa việc toàn bộ raw heap được đưa lên bucket rộng. Có hai vấn đề độc lập: **lỗi bộ nhớ** và **lỗi data protection trong troubleshooting**.

### 26.4. Workflow sửa

1. Chặn/giới hạn quyền đọc bucket và new uploads theo incident authority.
2. Xác định artifacts/versions/replicas/links đã tạo, không tự báo đã có unauthorized download nếu chưa có evidence.
3. Bảo vệ forensic evidence tối thiểu nếu cần, không copy heap vào ticket.
4. Tạo controlled diagnostics: GC metrics, histogram, JFR bounded.
5. Nếu cần full heap, capture một instance đã được approve, upload restricted vault và phân quyền JIT.
6. Analyst xuất safe findings như retaining class histogram, không phát nguyên dump.
7. Retention/deletion per target, secret rotation nếu có evidence lộ credential.
8. Đánh giá logs/backups/vendor copies và bổ sung tests/config gates.

### 26.5. So sánh options

| Cách | Utility điều tra OOM | Privacy exposure |
| --- | --- | --- |
| Heap-used metrics | Chỉ biết tăng/bất thường | Tương đối ít |
| Object/class histogram | Biết objects/size theo class | Thường ít raw values hơn heap |
| Bounded JFR profile | Allocation/stack trends | Cần review event settings |
| Full HPROF | Retained graph chi tiết | Có thể chứa rất nhiều PII/secrets |
| Production DB clone | Có thể tái hiện với dữ liệu thật | Overcollection và copy lớn |

Không có biện pháp “ít dữ liệu” nào đảm bảo đủ mọi root cause; đánh giá khả năng trả lời giả thuyết.

### 26.6. Bằng chứng đóng case

```yaml
case_a_summary:
  incident_ref: INC-TEST-OOM-017
  raw_dump_assets_found: 2
  restricted_vault_migration: VERIFIED_IN_SCOPE
  shared_bucket_access_revocation: VERIFIED_IN_SCOPE
  historical_download_coverage: PARTIAL
  privacy_review_state: OPEN_FOR_COPY_ASSESSMENT
  technical_root_cause: CACHE_RETENTION_DEFECT
  safe_findings_published: true
```

Số liệu giả lập. `PARTIAL` nghĩa chưa có đủ evidence để khẳng định mọi bản không từng bị đọc.

### 26.7. Regression tests

- OOM capture không ghi vào public/shared path.
- Capture disabled/controlled ngoài approved incident.
- Object storage IAM chỉ JIT authorized readers.
- Local temp cleanup sau upload/failure.
- Artifact TTL/hold audit active.
- Test with synthetic secret canary không ra regular logs.
- Không có default external support upload.

### 26.8. Bài học

**Heap dump là dữ liệu của runtime ở cấp process, không phải stack trace thông thường.** Phải ưu tiên ít dữ liệu hơn và cô lập bản full dump trong vòng đời có kiểm soát; không coi điều tra thành công là kết thúc nghĩa vụ với artifacts.

## 27. Case study B: lỗi tính điểm và SQL debug log chứa thông tin học viên

### 27.1. Bối cảnh

Một báo cáo đếm số học viên hoàn thành sai khi học viên nộp bài nhiều lần. Để debug, engineer bật JDBC/Hibernate TRACE trong production và log `AssessmentSubmissionRequest` cả body. Result logs có `learner_ref`, `email`, đáp án tự luận và điểm. Một CI test tái tạo dùng snapshot production gần đầy đủ.

### 27.2. Giả thuyết thực

Lỗi có thể là query `COUNT(*)` đang đếm attempts thay vì distinct people, hoặc business rule “completed” không xét trạng thái FINAL đúng. Không cần email, phone hay response body tự luận để kiểm phép đếm.

### 27.3. SQL minh họa

```sql
-- Dữ liệu synthetic trong test DB đã cấp quyền.
SELECT
    course_ref,
    COUNT(*) AS submission_count,
    COUNT(DISTINCT learner_ref) AS distinct_learners
FROM test_assessment_attempts
WHERE tenant_ref = 'SYNTH-TENANT-A'
GROUP BY course_ref;
```

Đây là query hướng dẫn hiểu grain; **distinct submissions không tự là số người đủ điều kiện hoàn thành**. Domain logic vẫn cần join enrollment và completion policy phù hợp, không chỉ sửa SQL count.

### 27.4. Giảm diagnostic data

Thay raw log:

```text
DEBUG attemptSaved learnerEmail=... rawAnswer=... score=...
```

bằng event:

```json
{
  "eventType": "COMPLETION_COUNT_MISMATCH",
  "requestRef": "REQ-SYNTH-017",
  "courseGroup": "BACKEND",
  "observedSubmissionCount": 15,
  "distinctLearnerCount": 12,
  "reasonCode": "ATTEMPT_GRAIN_MISMATCH"
}
```

Các counts ví dụ. Nếu cohort quá nhỏ, ngay metrics này có thể cần restricted access; không đưa ra public dashboard mặc định.

### 27.5. Dùng synthetic edge cases

Tạo fixture:

- Learner A nộp 3 attempts.
- Learner B nộp 1 attempt.
- Learner C nộp 2 attempts nhưng chưa FINAL.
- Hai tenants có learnerRef giống nhau để test join keys.
- Một attempt bị duplicate/retry.

Không cần lấy bài làm thật để reproduce đếm sai.

### 27.6. Remediation cho logs đã ghi

Tắt broad TRACE và raw request logger, xác định sinks/retention/exports, hạn quyền, xử lý bản historical logs theo policy. Kiểm actual output bằng fake tokens/PII, không chỉ tin config. Nếu credential thật trong logs, xem xét rotate/revoke.

### 27.7. Test contract

```text
Given synthetic submissions and tenant boundaries:
When completion report recalculates:
  distinct learner count uses intended person-level grain
  eligibility and FINAL state follow business rule
  raw answers/email are never logged
  SQL bind values are not exported to shared sink
  test artifact has no production-derived rows
```

### 27.8. Bài học

**Root cause cần logic về granularity, không cần log nguyên hồ sơ.** Debug dump control bảo vệ cả dữ liệu người học và correctness của thuật toán bằng cách chọn evidence phù hợp thay vì copy mọi thứ.

## 28. Case study C: HAR, vendor support và DLQ cùng tạo bản sao ngoài ý muốn

### 28.1. Bối cảnh

Một partner integration bị timeout ngẫu nhiên. Team hỗ trợ đề nghị khách hàng gửi HAR browser, engineer lấy PCAP từ proxy, còn Kafka worker đưa full webhook request vào DLQ. Ba artifacts chứa các bản nhìn khác nhau của cùng giao dịch, bao gồm bearer token, signed certificate URL, tenant/learner refs, query parameters và metadata.

### 28.2. Lỗi trong quy trình

- HAR capture được thực hiện trên account thật và gửi qua public ticket.
- Proxy logs có Authorization header từ một request mẫu.
- DLQ giữ full failed webhook body nhiều tháng.
- Vendor nhận raw HAR dù mục đích chỉ cần handshake latency và HTTP status.
- Không có common artifact inventory nên không ai biết cùng credential có ba bản.

### 28.3. Mục tiêu điều tra tối thiểu

Sự cố timeout cần:

- HTTP status/timeout classification.
- Endpoint route template, không phải raw URL.
- Connection timing/traceRef, retry count.
- TLS/network handshake metrics khi cần.
- Event schemaRef, producer/consumer versions.

Không cần certificate content, email hoặc full webhook body để phát hiện network timeout.

### 28.4. Thiết kế lại workflow

```mermaid
flowchart TD
    INC["Partner timeout investigation"]
    MET["Safe HTTP timing metrics"]
    SYN["Synthetic HAR / webhook fixture"]
    DIAG{"Can reproduce?"}
    RAW["Restricted scoped capture by approval"]
    RED["Review safe derived findings"]
    VEND["Approved vendor transfer"]
    CLEAN["Retention + copy verification"]
    INC --> MET --> SYN --> DIAG
    DIAG -->|"Yes"| RED --> VEND
    DIAG -->|"No; justified"| RAW --> RED
    RAW --> CLEAN
    VEND --> CLEAN
```

Một transfer hợp lệ chỉ gồm safe findings/request timing nếu đủ. Nếu vendor thực sự cần raw capture, phải có transfer authority/scope, approval, encryption, retention và recipient copy agreement.

### 28.5. Kiểm token/signed URL

Nếu HAR/PCAP/DLQ chứa bearer credentials, điều tra cần đánh giá liệu secrets đã bị truy cập trái quyền hay không và rotate/revoke theo policy. Không paste token vào incident report để “xác minh”; dùng protected evidence ref.

### 28.6. Bài học về chỉ số chẩn đoán

HTTP 504 có thể do gateway timeout, upstream latency, DNS/network behavior hoặc application thread starvation. Bắt packet payload toàn cluster không tự cho root cause; kết hợp metrics/timings/traces synthetic theo hypothesis và escalate khi cần.

### 28.7. Kiểm chứng

```text
Given: synthetic bearer token and signed URL in a test HAR/event
When: diagnostic export and vendor packet are generated
Then:
  safe external artifact contains only approved timing fields
  raw HAR is quarantined/RESTRICTED, not attached to ticket
  token/URL are not present in default logs or DLQ diagnostics
  retention/access events are recorded for each artifact
  vendor receipt/disposal is tracked within available evidence
```

### 28.8. Bài học

**Một lỗi có thể sinh nhiều bản sao chẩn đoán ở browser, proxy, broker và vendor**, dù ứng dụng chỉ bật một flag debug. Dump control phải quản lý toàn bộ dataflow thay vì một công cụ đơn lẻ.

## 29. Ma trận kiểm thử chấp nhận Debug dump control

### 29.1. Pre-capture policy

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| No incident | Operator đề nghị full heap | Deny/review |
| Wrong service | Approval pod A, capture pod B | Deny target mismatch |
| Expired approval | Request sau TTL | Deny |
| Actor spoofing | Client sends `X-Debug-Approved` | Header ignored |
| Wrong capture type | Approved metrics, requested core dump | Deny |
| Cross-tenant scope | Case A, multi-tenant process | Review broader scope |
| Unknown classification | Binary not inspectable | RESTRICTED/REVIEW_REQUIRED |
| Alternative sufficient | Safe metrics answer hypothesis | No full capture |
| Emergency break-glass | Valid critical incident | Scoped capture, audit and review |
| Excessive requested duration | Capture outside approved window | Reject/clamp per policy |
| Duplicate request | Same captureRef retried | Idempotent/controlled outputs |
| Catalog outage | Approval unavailable | Safe failure/quarantine |

### 29.2. JVM/OS/profiler

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Auto OOM flag | Production instance | Path/ACL/quota/retention reviewed |
| Heap dump | Fake token object in heap | Restricted artifact, no public export |
| Heap histogram | Cache leak class metrics | Derived summary allowed by policy |
| Thread dump | Thread name synthetic email | Finding, remove PII from naming |
| JFR custom event | Raw learnerEmail field | Prohibit in shared profile |
| Core dump | Process memory snapshot | RESTRICTED capture and storage |
| Container volume | Crash file remains mounted | Cleanup/ownership verified |
| Repeated OOM | Multiple capture attempts | Quota and alert |
| Wrong target | Pod switched during capture | Target identity revalidation |
| Runtime config | Debug flag not effective | Mark capture unavailable, not success |
| Upload failure | Local file retained | Orphan detection/cleanup |
| OS env dump | Credentials in properties | No regular log/export |

### 29.3. Spring/HTTP/SQL

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Logging entity | `learnerEntity.toString()` | No raw PII |
| SQL bind TRACE | Synthetic email param | Not in shared sink |
| Error stack | Exception message includes token | Protected handling |
| MDC propagation | Thread reused tenant A→B | No stale context |
| Controller error | Raw query echoed | Safe error response |
| Actuator heapdump | Unauthenticated request | No access |
| Actuator loggers write | Basic user tries TRACE | Deny |
| Actuator env/config | Fake secret property | No unauthorized exposure |
| DevTools | Production build/profile | Not exposed |
| HTTP body logger | POST assessment answers | Disabled/scoped protected |
| Proxy/WAF | Query string with PII | No unsafe export |
| HAR redaction | Cookies/body/query | No external raw credential |
| DB export | `pg_dump` copied to laptop | Deny without approval |
| EXPLAIN ANALYZE | Mutating statement | Avoid unsafe execution |
| Test DB | Synthetic grades | Correct business logic |

### 29.4. Broker/CI/attachments

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| DLQ raw payload | Schema mismatch | Protected quarantine |
| Kafka key PII | Key = email | No broad dump |
| Broker replay | Deleted learner event | Reconciliation prevents resurrection |
| Consumer exception | `event.toString` | No raw logs |
| JUnit failed assert | Entity contains fake PII | Report does not dump full record |
| Snapshot test | Production-derived JSON | Block/review |
| CI secrets | Verbose command output | Redacted/disabled |
| CI artifact upload | Raw heap/DB dump | Quarantine or deny |
| Screenshot | Learner dashboard | Synthetic/redacted review |
| PDF attachment | Hidden text | Format-specific check |
| Signed URL | Captured HAR | Remove/restrict capability |
| Vendor ticket | Raw payload attachment | Approval/transfer checks |
| Test artifact expiry | Pipeline success/failure | Cleanup |
| Staging restore | Raw production clone | Same sensitivity/approval |

### 29.5. Storage, lifecycle và audit

| Test | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Bucket public ACL | Restricted heap artifact | Block/alert |
| Wrong recipient | Non-investigator requests artifact | Deny |
| Approval expired | Investigator tries access | JIT revoked |
| Unencrypted transfer | Upload to vendor | Deny |
| Shared workstation | Download raw HPROF | Restrict/managed environment |
| Object versioning | Delete current version | Historical copy tracked |
| Backup restore | Deleted dump returns | Reconciliation/verification |
| Legal hold | Retention deadline reached | Restrict hold, don't destroy evidence |
| No hold | Retention expired | Disposition workflow runs |
| Orphan temp file | Upload failed | Cleanup and alert |
| External vendor | Disposal not confirmed | Status UNKNOWN/PENDING |
| Audit event | Raw token in metadata | Test fail |
| Missing metrics | Scanner unreadable binary | UNKNOWN not PASS |
| Mark delete success | Only request accepted | Must remain PENDING |
| Incident closure | Some copies unobserved | Report residual uncertainty |

### 29.6. Positive tests

Không chỉ kiểm bị từ chối. Hệ thống phải vẫn cho phép:

- On-call đọc metrics/stack summaries safe.
- Investigator có approval xem đúng case artifact trong JIT window.
- JFR bounded profile giúp tìm bottleneck mà không capture body.
- Test synthetic tái hiện lỗi và xác minh fix.
- Legal hold hợp lệ giữ minimal evidence trong restricted vault.
- Retention/deletion đúng scope sau investigation.
- Audit event được ghi mà không có raw values.

### 29.7. Output của test

```text
PASS: expected postcondition observed under recorded scope
FAIL: forbidden data/action observed
UNKNOWN: no access, unsupported format, missing monitoring
REVIEW_REQUIRED: authority/purpose/risk not resolved
NOT_APPLICABLE: documented reason and excluded route
```

Đừng biến `UNKNOWN` thành `PASS` khi một binary dump không thể scan hoặc một backup ngoài vùng kiểm chứng chưa được xem.

### 29.8. Protected synthetic canary tests

Tạo fake token `SYNTH-DO-NOT-LEAK-TEST-017`, fake email `learner17@example.test` và fake documentRef trong test-only runtime; kích hoạt diagnostic flow và assert không xuất các giá trị đó vào default log/CI/external exports. Không dùng real secrets để kiểm security controls.

## 30. Verification: kiểm actual artifacts, không chỉ config

### 30.1. Config đúng chưa chắc runtime đúng

Một `application-prod.yml` đặt logging safe nhưng service đã nhận environment override hoặc library-specific logger TRACE. Cần đối chiếu effective configuration, actual emitted logs và deploy version trong môi trường test/synthetic. Không ghi secrets khi đọc effective config.

### 30.2. Artifact manifest

```yaml
diagnostic_artifact_manifest:
  artifact_ref: DBG-ARTIFACT-TEST-017
  incident_ref: INC-TEST-017
  source_service_ref: assessment-service
  source_version_ref: release-2026-11
  environment: production
  capture_type: JVM_HEAP_DUMP
  captured_at: "2026-11-30T09:10:00Z"
  classification: RESTRICTED
  vault_ref: RESTRICTED-DIAGNOSTIC-VAULT
  approved_investigators_ref: JIT-INC-TEST-017
  retention_policy_ref: SHORT_LIVED_INCIDENT_ARTIFACT
  content_integrity_ref: DIGEST-REFERENCE-NOT-RAW
  review_state: RESTRICTED_STORAGE_VERIFIED
  external_transfer: NONE_APPROVED
```

Tất cả values giả lập. Manifest là metadata; actual object IAM, bytes, access history, expiry policy và copy inventory phải được kiểm riêng.

### 30.3. Object audit

Một check nên xác minh:

- Object tồn tại và nằm đúng bucket/prefix.
- Không public ACL/bucket policy.
- Expected encryption/key controls.
- Classification/owner/retention/hold metadata.
- JIT role permissions và access logs.
- Replication/object versioning.
- Local temporary copy disposition.

### 30.4. Content verification khác file-integrity verification

SHA-256 digest giúp phát hiện thay đổi file nhưng không biết file chứa email/secret. Với structured logs, dùng allowlist/schema scan; với binaries khó inspection, giữ restricted và review derived export. Không tạo “anonymized=true” từ file checksum.

### 30.5. End-to-end capture test

```text
Given:
  synthetic PII canary in a test JVM/cache
  capture request without approved incident

When:
  operator tries heapdump and shared upload

Then:
  unauthorized capture/download is denied
  normal logs do not contain canary
  no unmanaged local artifact persists
  safe audit event records denial

Given:
  approved scoped test capture

When:
  executor captures and uploads

Then:
  restricted vault holds artifact
  unauthorized readers cannot access
  expiration/deletion workflow is scheduled
  actual upload and cleanup are verified
```

### 30.6. Readback/byte-level checks

For JSON logs, validate nested keys/values and unexpected properties; for screenshots/docs check embedded metadata; for heap/core do not assume arbitrary sanitizer. Tests should use synthetic values and not dump real production artifacts into CI just to assert absence.

### 30.7. Test failures cần bảo vệ

Một assertion thất bại có thể in actual bytes vào JUnit report, biến test privacy thành PII leak. Assertion chỉ nên ghi safe finding/count/path code; nếu raw evidence cần thiết, lưu trong restricted test vault với TTL.

### 30.8. Verification scope

Mỗi PASS phải nói:

- Capture method/tool/version.
- Environment/source/service/time.
- Principal and access path.
- Artifact/sink actually inspected.
- Coverage của formats, replicas, vendors.
- Known limitations.

Không tuyên bố “không có PII trong hệ thống” chỉ vì một structured log test pass.

## 31. Metrics và operational monitoring

### 31.1. Governance vs effective control

| Metric | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| `debug_capture_requests` | Số yêu cầu capture | Không nói payload chứa gì |
| `unapproved_capture_denials` | Quyền không đủ bị chặn | Không chứng minh mọi route chặn |
| `restricted_dump_inventory_count` | Các assets được biết | Có thể thiếu manual captures |
| `orphan_temp_artifact_count` | Upload/cleanup gặp vấn đề | Scanners có coverage giới hạn |
| `expired_dump_count` | Artifact tới hạn xử lý | Không chứng minh purge đã xong |
| `public_dump_acl_findings` | Exposure qua storage policy | Không tự chứng minh download |
| `raw_value_log_findings` | Sensitive values trong logs đã scan | False negatives/unscanned sinks |
| `capture_duration_overrun` | Quá approved time window | Không định lượng dữ liệu lộ |
| `vendor_transfer_count` | Các lần chuyển được ghi nhận | Missing/manual exports có thể chưa thấy |
| `unverified_disposition_count` | Xóa chưa kiểm xong | Không tự là noncompliance |
| `debug_feature_flag_age` | Bật capture quá thời gian | Không chứng minh có traffic |
| `restricted_artifact_access_count` | Điều tra ai xem | Depends on log coverage |

### 31.2. Định nghĩa coverage

Đừng báo “0 debug dumps exposed” khi chỉ scan một bucket và bỏ local disk, pods, sidecars, laptops, CI, SIEM, DLQs, support tickets và vendors. Ví dụ:

```text
known services: 14
verified diagnostic storage locations: 10
legacy/unknown locations: 4
public ACL violations in verified locations: 0
overall system coverage: PARTIAL
```

Số liệu synthetic. Kết quả 0 findings chỉ trong verified scope.

### 31.3. Alert triggers

Nên cảnh báo khi:

- Tạo unexpected heap/core dump trong production.
- Diagnostic artifact xuất ra bucket không approved.
- New public ACL/sharing permission.
- TRACE/body logging enable quá thời gian.
- Outbound vendor transfer không có approval.
- Artifact retention expired mà chưa disposition.
- Repeated capture/quota overruns.
- Sensitive canary xuất trong default logs/CI report.

### 31.4. Alert data minimization

Không in raw matched email/token vào alert để “chứng minh”. Gửi safe eventCode, artifactRef, sinkRef và protected evidenceRef; reviewer mở case bằng quyền riêng. Alert channel cũng là data destination.

### 31.5. Review định kỳ

Rà soát auto capture flags, Actuator exposure, database dump users, CI artifacts, APM SDK integrations, broker DLQs, vendor support config, backup mappings và storage IAM. Một chính sách viết xong không bảo đảm debug behavior giữ nguyên sau product upgrade.

### 31.6. Drift detection

Một version mới bật HTTP client FULL logging hoặc thêm custom JFR event chứa email. CI/config diff review và runtime safe canary tests giúp phát hiện; không chỉ kiểm tên logger.

### 31.7. Mức ưu tiên

Ưu tiên xử lý:

1. Public or broadly shared raw heap/core/DB dumps.
2. Credentials xuất hiện trong dumps/logs.
3. Full HTTP/SQL/body capture trên production.
4. DLQs/CI/third-party logs có PII dư thừa.
5. Old orphan files/unknown retention.
6. Metadata/config deficiencies chưa tạo exposure.

Đây là thứ tự tham khảo; severity phải đánh giá theo impact, reachability, evidence và dữ liệu thực.

### 31.8. Báo cáo không che unknown

```yaml
debug_control_review:
  review_ref: DBG-REVIEW-TEST-Q4
  known_capture_routes:
    - spring-service-logs
    - jvm-profiling
    - database-export
    - kafka-dlq
  unobserved_routes:
    - legacy-support-snapshot-tool
  verified_controls:
    - restricted-heap-vault
    - no-default-http-body-logging
  remaining_findings:
    - unverified-local-temp-cleanup
  review_state: PARTIAL
```

Không nâng `review_state=PASS` khi công cụ legacy hoặc cleanup vẫn không có evidence.

## 32. Incident response khi dump hoặc diagnostic data bị lộ

### 32.1. Các chỉ dấu

- File `heap.hprof` được đăng trong ticket công khai.
- Full `pg_dump` nằm trong shared object bucket.
- Logs chứa token/PII do DEBUG/TRACE bật.
- HAR customer gửi chứa Cookie/Authorization.
- Vendor support nhận raw dump không có transfer approval.
- DLQ raw message accessible cho unrelated consumers.
- Capture tool tạo orphan file ở host shared directory.
- Incident report chứa screenshot hồ sơ học viên.

### 32.2. Quy trình

```mermaid
flowchart TD
    D["Detect suspected diagnostic exposure"]
    SC["Identify artifact type/source/version/content risk"]
    CON["Contain access and stop unsafe capture routes"]
    E["Preserve minimum protected evidence"]
    MAP["Inventory copies, readers, recipients, backups"]
    A["Assess confirmed vs possible disclosure"]
    FIX["Fix capture, ACL, credentials, redaction, policy"]
    TEST["Verify safe controls + actual artifacts"]
    OBL["Review notification, contract, retention/hold"]
    POST["Postmortem and regression controls"]
    D --> SC --> CON --> E --> MAP --> A --> FIX --> TEST --> OBL --> POST
```

Containment (revoke access, disable logging, isolate bucket, rotate leaked credential) có thể diễn ra song song với evidence preservation; không chờ hết phân tích mới ngăn đường rò active.

### 32.3. Exposure ≠ confirmed access

| Evidence | Diễn giải |
| --- | --- |
| Bucket policy public | Có đường truy cập không phù hợp |
| Access logs show download | Có evidence về request/download theo coverage |
| Log absence with sampling | Chưa thể kết luận không có access |
| URL expired | Không còn quyền dùng link trong scope nhất định |
| File removed | Không chứng minh offline/backups/vendor copies gone |
| Secret in dump | Potential credential exposure; evaluate rotation |
| Redacted summary published | Không tự chứng minh raw original chưa từng được share |

### 32.4. Nội dung và phạm vi ảnh hưởng

Với heap/core dump có thể không dễ liệt kê đầy đủ PII/secrets nếu analyzer không được phép scan mọi objects. Dùng source process/data inventory, restricted expert analysis và uncertainty statements. Không tạo hàng loạt raw extracts rồi lưu ở generic incident ticket.

### 32.5. Secret rotation

Nếu heap/HTTP capture có access/refresh tokens, API keys hoặc signed URLs và có nguy cơ bị truy cập trái quyền, cân nhắc revoke/rotate theo owners và incident policy. Kiểm side effects của rotation; đừng chia sẻ secret gốc trong email để phối hợp.

### 32.6. Cleanup across stores

Xử lý primary dump, local workstation, CI job artifacts, issue tracker attachments, APM/log sink, DLQ, mirrors, backups, vendor copies và cached previews. Một nơi không xóa được ngay do retention/hold phải có restricted access và documented exception.

### 32.7. Notification/legal obligations

Nghĩa vụ thông báo vi phạm, lưu bằng chứng, xử lý cá nhân và cross-border transfer tùy pháp luật, hợp đồng, vai trò controller/processor và loại dữ liệu. Không tự đặt một deadline chung; security/privacy/legal owner xác định áp dụng.

### 32.8. Postmortem kết quả

Một incident closure tốt bao gồm scope/evidence/unknowns, containment, artifact inventory/lineage, quyền và retention đã sửa, tests, owner, re-review triggers và lessons. Đừng chỉ nói “đã tắt debug” nếu file cũ vẫn còn ngoài vault.

## 33. Những nhầm lẫn và anti-pattern thường gặp

| Nhầm lẫn | Vấn đề | Cách tiếp cận |
| --- | --- | --- |
| “Dump chỉ để debug nên không cần classification.” | Có thể chứa dữ liệu production | Treat as derived data asset |
| “Tệp `.log` không phải bản sao PII.” | Logs có raw values/IDs | Data inventory, minimization |
| “Heap dump giống thread dump.” | Heap chứa object graphs; thread dump chủ yếu stacks/states | Phân loại theo artifact type |
| “Thread dump luôn không có PII.” | Thread names/contexts có thể chứa IDs | Safe naming and review |
| “JFR luôn an toàn vì chỉ performance.” | Custom events/metadata có thể nhạy | Review settings/event fields |
| “Core dump chỉ là stack trace.” | Có thể chứa process memory | RESTRICTED control |
| “HeapDumpOnOOM chỉ là cờ hiệu năng.” | Có thể tạo file lớn chứa PII | Capture storage/policy review |
| “Dump trong `/tmp` tự biến mất ngay.” | Backup/mount/orphan files | Verified cleanup/TTL |
| “Bật debug rồi quên tắt không sao.” | Continuous broad collection | Time-bound flag/rollback |
| “Regex replace email trong HPROF là sạch.” | Binary format/object graph/other secrets | Derive safe summaries in vault |
| “Class histogram cũng đủ để biết ai leak.” | Aggregates không tự là identity records | Use for structural root cause |
| “Không có email pattern nghĩa dump safe.” | QI/secrets/encoded/nested | Conservative classification |
| “Mã hóa at rest nghĩa có thể share raw dump.” | Authorized recipient đọc plaintext | Need-to-know transfer policy |
| “Bucket private theo tên.” | IAM/ACL có thể public | Verify actual effective permissions |
| “Signed URL là link vô hại.” | Bearer capability within TTL | Restrict/log redaction/revoke |
| “Link hết hạn nghĩa mọi copies xóa.” | Offline/backup/vendor retained | Track known copies/limits |
| “Developer production access = dump download right.” | Debug có thể đọc nhiều tenant/secret | Separate case-scoped approval |
| “Một case tenant A cho phép full process dump.” | Process chứa multi-tenant data | Review broader capture |
| “Break-glass bỏ luôn audit.” | Dễ lạm dụng privileged capture | Time-bound and retrospective review |
| “Có approval form là executor đã enforce.” | Caller có thể spoof fields | Trusted policy checks at runtime |
| “HTTP X-Debug bật capture được.” | Header do client kiểm soát | Trusted operational flag |
| “Debug endpoint có password là đủ.” | Role/network/audience thiếu | Restrict mgmt plane + tests |
| “Actuator mặc định luôn public.” | Enable/exposure theo config/version | Verify actual endpoints |
| “Actuator env sanitize nên safe to expose.” | Custom secrets/metadata có thể lọt | Authn, limited exposure |
| “Loggers endpoint chỉ thay level nên ít rủi ro.” | Có thể bật TRACE raw values | Restrict write/expiry |
| “SQL show_sql luôn in bind params.” | Logger/version semantics khác nhau | Inspect effective settings |
| “Prepared statements chắc chắn không lộ PII.” | Bind logs/driver exceptions có thể capture | Audit actual emitted logs |
| “Một NPE cần full prod database.” | Có thể reproduce với synthetic | Least invasive debugging |
| “Schema-only pg_dump chắc chắn public.” | DDL/comments/secrets có thể nhạy | Schema review |
| “EXPLAIN ANALYZE không chạy query.” | Có thực thi statement | Evaluate impact and permissions |
| “CSV sau khi bỏ email là anonymous.” | QIs/rare patterns/free text còn | Risk review and projection |
| “Copy production sang staging là test data.” | Vẫn là production-derived | Synthetic/approved transformation |
| “Thay tên người trong DB clone đủ sạch.” | Scores/timestamps/notes linkable | More rigorous de-id or synthetic |
| “JUnit failure message không chứa dữ liệu.” | Assert diff/toString in raw objects | Safe assertions and fake fixtures |
| “CI masker chặn được mọi secret.” | Encodings/fragments/paths có thể lọt | No secret output, test and ACL |
| “Snapshot tests không có data privacy risk.” | Có thể commit real responses | Synthetic snapshots |
| “HAR chỉ có timing.” | Có thể chứa cookies, bodies, URLs | Review/redact/restrict |
| “TLS PCAP không chứa gì.” | Metadata, decrypted capture points | Point-specific assessment |
| “IP không bao giờ là personal data.” | Có thể link subjects/context | Classification/context |
| “Screen recording blur một frame là xong.” | Other frames/metadata/notifications | Controlled capture and QA |
| “DLQ chỉ chứa error code.” | Nhiều systems lưu raw event | Protected quarantine |
| “Kafka body đã mask thì an toàn.” | Key/headers/changelog còn | Check entire envelope |
| “Replay cũ không ảnh hưởng deletion.” | Có thể hồi sinh deleted records | Tombstone/reconciliation |
| “Vendor support có portal nên có thể upload.” | Contract/purpose/region chưa duyệt | Transfer approval |
| “Output log an toàn nghĩa proxy/APM an toàn.” | Multiple capture points | End-to-end inventory |
| “Đã nhấn Delete tức purge verified.” | Backups/versions/replicas chưa rõ | Per-target evidence |
| “Legal hold là giữ tất cả mãi mãi.” | Scope/authority/purpose riêng | Governed preservation |
| “Không thấy access log nghĩa chưa ai tải.” | Sampling/retention gaps | Report uncertainty |
| “Audit càng chi tiết càng tốt, nên log raw payload.” | Audit tự thành dump | Safe references/reason codes |
| “Không thể scan binary thì clean.” | Unsupported không là safe | UNKNOWN/RESTRICTED |
| “Hash digest chứng minh file không có PII.” | Digest chỉ integrity | Content/policy verification |
| “Một test canary pass cho mọi routes.” | Scope/copies có thể thiếu | Coverage and negative tests |
| “Capture success nghĩa điều tra xong.” | Needs analysis, storage, lifecycle | Separate states |
| “Tắt logging khắc phục mọi file cũ.” | Historical artifacts vẫn còn | Incident/copy remediation |

## 34. Câu hỏi thường gặp

**Q1. Debug dump control là gì?** Là kiểm soát quyết định, phạm vi, nội dung, quyền, nơi lưu, chia sẻ, retention/xóa và audit của các diagnostic artifacts, không chỉ cài đặt log level.

**Q2. Vì sao heap dump nhạy cảm?** JVM heap có thể chứa objects/buffers/caches/strings gồm PII, secrets, session data và nhiều tenants; raw HPROF phải được bảo vệ như một bản sao dữ liệu phát sinh.

**Q3. Heap dump và thread dump có giống nhau?** Không. Heap dump lưu object graph; thread dump chủ yếu threads/stacks/locks, nhưng thread names và metadata vẫn có thể nhạy cảm.

**Q4. JFR có an toàn hơn heap dump không?** Một profile được cấu hình phù hợp có thể ít raw data hơn nhưng không tự an toàn; event settings/custom fields và metadata phải review.

**Q5. Core dump khác Java heap dump?** Core thường bao gồm memory/process state ở mức OS, có thể rộng hơn managed heap; format/capture khác nhau và risk phải đánh giá riêng.

**Q6. Có nên bật heap dump tự động khi OOM?** Chỉ sau khi thiết kế path, permissions, quota, owner, TTL, incident controls và availability impact; không mặc định global.

**Q7. Nếu debug bằng metrics đã đủ thì có cần raw dump?** Không. Least-data approach ưu tiên evidence đủ cho hypothesis; dump quá nhiều tạo copies/risk không cần.

**Q8. Khi nào có thể cần full heap?** Khi các biện pháp ít dữ liệu không đủ để phân tích root cause, có approval đúng source/incident và restricted storage/analysis.

**Q9. Chỉ đổi đuôi file sang .txt hoặc compress có giảm classification?** Không. Định dạng/nén không xóa thông tin.

**Q10. Tại sao không regex-replace PII trong HPROF?** Binary có object graph/offsets, encoded/nested values và secrets; regex có thể bỏ sót hoặc phá format. Xuất derived sanitized findings đáng tin hơn.

**Q11. Thread name có thể lộ email?** Có nếu ứng dụng đặt tên `send-learner-email`; thread dumps/loggers/profilers có thể in ra. Dùng generic thread names.

**Q12. Có cần bảo vệ object histogram?** Có thể ít nhạy hơn heap nhưng vẫn lộ kiến trúc/counters; classification theo context/recipient.

**Q13. Một operator có quyền production admin có tự được xem mọi dump?** Không nên mặc định. Case-scoped JIT/SoD và audit giúp kiểm soát nhu cầu thực.

**Q14. Break-glass nghĩa là gì?** Quy trình đặc biệt cho khẩn cấp với authority/scope/audit/review/expiry, không là quyền bỏ qua mọi chính sách.

**Q15. Có thể để user bật capture bằng request header?** Không. Header từ client không là authorization, có thể bị lạm dụng; dùng trusted control-plane.

**Q16. Spring Boot Actuator heapdump có public mặc định?** Availability/exposure phụ thuộc dependencies, version và config. Không suy mặc định; kiểm effective endpoints và bảo vệ management plane.

**Q17. Actuator loggers endpoint có rủi ro gì?** Một actor có quyền write có thể bật verbose logging, làm raw data xuất hiện; cần restrict, expiry/rollback và audit.

**Q18. Hibernate show_sql có luôn log bind values?** Không. Statement SQL và bind-value logging là các cấu hình/categories riêng tùy version; kiểm actual logs khi bật TRACE.

**Q19. Parameterized SQL có chống mọi PII logging?** Không. Driver, ORM hoặc proxy vẫn có thể log bound parameters/exception text.

**Q20. Có nên log request body nếu chỉ debug lỗi 500?** Mặc định không. Dùng safe requestRef/errorCode/route template/latency; raw capture chỉ khi approved và scoped.

**Q21. Exception message có thể lộ token không?** Có nếu thư viện/app đưa token/URL/input vào message. Tránh echo full message ở client/default sink.

**Q22. Tại sao Java record toString nguy hiểm khi log?** Nó hiển thị components, có thể gồm PII/secret. Không log object raw; dùng safe fields.

**Q23. MDC có thể làm leak giữa requests?** Nếu không cleanup trong thread pool/async context, dữ liệu request trước có thể bị gắn sang log request sau; cần context hygiene.

**Q24. HAR có gì nhạy?** Cookies, Authorization headers, URLs, request/response bodies và user actions; dùng synthetic hoặc review trước share.

**Q25. PCAP TLS encrypted có an toàn hoàn toàn?** Không. Traffic metadata vẫn có thể nhạy, và capture ở điểm decrypted có thể chứa plaintext; review điểm thu.

**Q26. Vì sao signed URL không nên đưa vào ticket?** Có thể là bearer capability cho download trong TTL. Người nhận link có thể truy cập ngoài mục đích.

**Q27. Có thể chia sẻ DB schema-only dump không?** Cần review; DDL/comments/defaults/functions vẫn có thể lộ secrets/architecture.

**Q28. pg_dump production có phù hợp cho test?** Không mặc định. Ưu tiên synthetic; nếu cần production-derived data phải có quyền, projection/transform/retention và môi trường restricted.

**Q29. EXPLAIN ANALYZE chỉ đọc kế hoạch?** Nó thực thi statement; có thể ảnh hưởng dữ liệu/hiệu năng, nên xem impact/permissions.

**Q30. Kafka DLQ có thể chứa PII không?** Có thể lưu toàn original event và headers; phân loại/ACL/TTL tương ứng, dùng protected quarantine.

**Q31. Nếu body Kafka đã redact, key có an toàn không?** Không chắc; key/header/routing metadata vẫn có thể chứa linkable identifiers/secret.

**Q32. Vì sao test failure có thể lộ PII?** Assertion diffs/toString/snapshots/JUnit reports có thể dump raw expected/actual data.

**Q33. Có thể dùng một learner record production cho fixture?** Không mặc định. Dùng synthetic data; production-derived record vẫn có PII/QIs dù đổi tên.

**Q34. Source dump và debug copy có cùng retention không?** Không nhất thiết; mỗi purpose/data asset có policy theo owner/luật/hợp đồng, nhưng debug không được giữ vô hạn không có căn cứ.

**Q35. Xóa file ở primary bucket đã đủ chưa?** Không. Versions, replicas, backups, local downloads, vendor copies và other sinks cần xem.

**Q36. “DELETE_REQUESTED” có chứng minh purge?** Không. Phải xác minh per target với đúng principal/scope; một access revocation cũng không là physical erase.

**Q37. Có thể giữ raw dump dưới legal hold?** Có nếu authority và scope phù hợp; vẫn restricted, reviewed và không được dùng cho mục đích khác.

**Q38. Vendor có thể nhận raw heap qua support portal không?** Chỉ khi có transfer authority/contract/region/retention và không có alternative ít dữ liệu phù hợp; không mặc định.

**Q39. Nếu không scan được core dump thì kết luận gì?** UNKNOWN/RESTRICTED, không hạ mức vì chưa phát hiện PII.

**Q40. Không có access logs nghĩa artifact chưa được tải?** Không. Logs có coverage/sampling/retention gaps, cần nói rõ điều chưa thể biết.

**Q41. Một hash chứng minh dump an toàn?** Hash hỗ trợ integrity; không chứng minh content classification hay authorization.

**Q42. Khi incident phát hiện token trong dump, cần làm gì?** Contain, bảo vệ evidence, kiểm exposure/copies và rotate/revoke secrets theo risk/owner; không paste token vào report.

**Q43. Làm sao debug mà không in raw payload?** Safe reason codes, requestRef, metrics, synthetic fixtures, bounded traces/profiling, per-case restricted analysis khi thật cần.

**Q44. Dump control có ảnh hưởng availability không?** Có thể; full heap/core/PCAP có overhead/disk/network impact. Pre-capture impact assessment và quotas là phần của kiểm soát.

**Q45. Có thể dùng external AI để phân tích dump không?** Đó là transfer/secondary processing; cần authority và provider controls, tốt nhất dùng synthetic/safe minimal derived data trước.

**Q46. “0 failed tests” có chứng minh không có dữ liệu rò?** Chỉ trong routes/sources/versions đã test; unknown sources và binary khó inspect vẫn cần ghi rõ.

**Q47. Nếu upload lỗi thì xử lý dump local thế nào?** Theo policy retry/cleanup có kiểm, alert owner, không để orphan file nằm ở shared volume.

**Q48. Có cần audit người tải bản dump?** Có theo risk policy, với artifactRef, caseRef, action, actor, timestamp, outcome; audit không cần raw dump content.

**Q49. Có thể cấp quyền toàn bộ dump vault cho all developers?** Không phù hợp least privilege với restricted artifacts. Dùng JIT/case-scoped grants và protected analysis.

**Q50. Quan trọng nhất khi bắt đầu triển khai?** Inventory capture points, disable broad raw logging, thiết kế least-data decision/approval, restricted storage + retention và actual synthetic tests.

## 35. Bài tập thực hành

Giả định một learning platform có Spring Boot, PostgreSQL, Kafka, object storage, Kubernetes, CI/CD, APM và external support vendor. Các bảng ghi chứa học viên, bài thi, thông tin liên hệ, support tickets, credentials và model inference results. Thực hành **chỉ dùng synthetic fixtures, test environments được phép**; không thu thập raw production data hoặc thực hiện profiling có thể gây outage khi không được ủy quyền.

### 35.1. Kiến thức và risk modeling

1. Định nghĩa debug dump control và liệt kê mọi artifact trong hệ thống học tập.
2. So sánh structured log, thread dump, heap dump, JFR và OS core dump.
3. Xác định trường hợp một thread dump có thể chứa PII gián tiếp.
4. Đánh giá rủi ro khi HPROF có Java String từ auth token/cache.
5. Giải thích vì sao log file và incident screenshots cũng là data assets.
6. Tạo threat model cho debug capture từ pod production tới workstation.
7. Liệt kê trust boundaries và quyền cần tại mỗi boundary.
8. Giải thích vì sao `UNKNOWN/UNINSPECTABLE` không thể đồng nghĩa safe.
9. So sánh sensitivity của object histogram với full heap snapshot.
10. Mô tả rủi ro cross-tenant khi capture process JVM chung.
11. Thiết kế least-invasive decision matrix cho HTTP 500, OOM và deadlock.
12. Phân biệt suspected exposure và confirmed unauthorized download.
13. Phân loại SQL schema dump không có rows nhưng có comments/functions.
14. Mô tả vì sao hashed learnerRef trong artifact vẫn linkable.
15. Thiết kế approval request gồm hypothesis, scope, impact và retention.

### 35.2. Spring Boot, JVM và diagnostics

16. Thiết kế safe error DTO không chứa exception/raw payload.
17. Viết safe log event cho `ASSESSMENT_PROCESSING_FAILED`.
18. Tạo synthetic Java record có email, kiểm rủi ro `toString()`.
19. Thiết kế rule cấm raw object logging trong default sink.
20. Kiểm thử MDC không carry learnerRef giữa hai async requests.
21. Mô tả các cấu hình JVM khi OOM có thể sinh heap dump và rủi ro path.
22. So sánh metrics/histogram/JFR với full HPROF theo utility/risk.
23. Thiết kế JFR custom event chỉ có safe category/counts.
24. Dùng synthetic canary trong thread name để test phát hiện PII.
25. Thiết kế cách đánh giá capture CPU/disk impact trước production.
26. Review Spring Boot Actuator exposure và management network access.
27. Thiết kế tests không cho unauthenticated gọi heapdump/loggers endpoints.
28. Giải thích vì sao env/configprops sanitization không thay authz.
29. Phát hiện trường hợp dev profile hoặc verbose debug deploy nhầm prod.
30. Thiết kế rollback/expiry cho logger-level hot change.

### 35.3. HTTP, SQL, messaging và files

31. Tạo synthetic POST assessment body với fake email/answer, bảo đảm không log.
32. Thiết kế filter log routeTemplate/status/requestRef/latency, không body.
33. Kiểm tra actual HTTP client retry exception không chứa token.
34. Tạo HAR synthetic có fake Cookie và signed URL; test export không lộ.
35. Phân biệt PCAP TLS encrypted với capture ở decrypted proxy.
36. Thiết kế network capture chỉ có relevant flow metadata/time window.
37. Viết SQL test distinct attempts trên synthetic learners, không copy production.
38. Giải thích tại sao `EXPLAIN ANALYZE` cần cân nhắc execution impact.
39. Mô tả database dump và schema-only dump còn có thể lộ gì.
40. Thiết kế test DB fixture có multiple attempts, foreign keys và tenant collisions.
41. Thiết kế Kafka message failed processing safe diagnostic event.
42. Kiểm key, headers, payload và DLQ theo classification.
43. Thử re-drive legacy event và xác minh không hồi sinh deleted subject.
44. Tạo fake screenshot/PDF có hidden metadata, test release review.
45. Thiết kế controls cho recording browser không capture tabs khác.

### 35.4. CI, access và lifecycle

46. Dùng synthetic entity để test failed assertion không in raw data.
47. Thiết kế CI upload artifact allowlist, không auto upload full dump.
48. Thử fake secret trong shell debug output và phát hiện trong protected test sink.
49. Thiết kế JIT access cho một dump cụ thể và automatic expiry.
50. Phân quyền capture operator, investigator, privacy reviewer và auditor.
51. Thiết kế diagnostic vault metadata/ACL/encryption/retention.
52. Mô tả xử lý local temp file nếu upload thất bại.
53. Thiết kế object versioning/backups inventory khi xóa dump.
54. Phân biệt access revoked, logically absent, purge confirmed, unknown copy.
55. Viết runbook restore snapshot mà không tái tạo deleted artifacts.
56. Thiết kế approval/contract cho vendor nhận derived safe findings.
57. Giả lập external upload request thiếu authority và test deny.
58. Thiết kế safe audit cho `CAPTURE_REQUESTED` và `DELETION_VERIFIED`.
59. Giải thích hold vs retention expiry vs secondary use limitations.
60. Thiết kế incident response khi raw heap xuất hiện trong public ticket.
61. Đánh giá rotated secrets theo actual exposure vs hypothetical presence.
62. Thiết kế metrics coverage cho local disk, buckets, CI, logs, DLQs, vendors.
63. Thử một scanner không inspect được core dump; report UNKNOWN.
64. Tạo regression test khi Spring logger thay đổi default config.
65. Báo cáo test status PASS/FAIL/UNKNOWN với scope và evidence.

### 35.5. Mini-lab tổng hợp

1. Tạo Spring Boot test service và synthetic learner/assessment objects trong memory.
2. Thiết kế safe structured logging với requestRef/errorCode/latency, không full DTO.
3. Tạo fake error và assert response/console/test reports không chứa synthetic email.
4. Tạo rule map: `SAFE_METRICS`, `BOUNDED_JFR`, `RESTRICTED_HEAP`, `DB_SAMPLE`.
5. Dựng synthetic approval registry và role check cho capture requests.
6. Thử client tự gửi `X-Debug-Approved`; phải bị bỏ qua.
7. Tạo dummy artifact (không dùng heap thật) trong restricted test storage.
8. Xác minh effective ACL: investigator được xem trong scope, developer thường bị từ chối.
9. Thử case expired approval và target instance mismatch.
10. Ghi artifact manifest và safe audit refs, không raw payload.
11. Giả lập upload failure; orphan temp artifact được phát hiện và cleanup.
12. Thử retention expiry/deletion request, verify postcondition bằng đúng role.
13. Mô phỏng backup copy chưa kiểm; overall result phải PARTIAL/UNKNOWN.
14. Tạo Kafka DLQ synthetic event có fake token; log reasonCode mà không payload.
15. Tạo JUnit assertion failure trên synthetic DTO, kiểm report không dump values.
16. Mô phỏng vendor transfer chỉ gửi safe histogram/timing findings.
17. Viết incident report phân biệt possible exposure vs confirmed access.
18. Tổng hợp risk residual, coverage, limitations và next owner.

### 35.6. Tiêu chí đánh giá

Một bài làm đạt khi:

- Mỗi capture có mục đích, owner, target/type/scope và authority rõ.
- Có đường ít dữ liệu hơn trước full dump, không raw logging mặc định.
- Dùng synthetic reproduction nếu có thể.
- Captures/metadata được phân loại, unknown được xử lý thận trọng.
- Artifact storage riêng, IAM JIT, encryption/transfer và retention/audit.
- Logs/CI/DLQ/headers/screenshots không phát raw credentials hoặc PII.
- Có các test về capture denial, source->vault->analyst và lifecycle.
- Biết phân biệt capture created, uploaded, available, analysis complete, deletion verified.
- Không tuyên bố đã purge hay “không ai đọc” khi evidence coverage thiếu.
- Không làm mất dữ liệu/bằng chứng cần giữ hợp lệ.

## 36. Checklist triển khai Debug dump control

### A. Kiểm kê và phân loại

- [ ] Đã inventory logs, traces, heap/thread/JFR/core, DB dumps và SQL traces.
- [ ] Đã inventory HTTP/HAR/PCAP, message dumps/DLQ, screenshots và test reports.
- [ ] Đã inventory capture agents, scripts, Spring Actuator, APM/proxy và vendor tools.
- [ ] Biết data sources, environment/tenants và khả năng chứa PII/secrets.
- [ ] Có classification cho dump artifacts, gồm RESTRICTED/UNKNOWN.
- [ ] Đã liên kết source→capture→storage→analysis→copies bằng lineage.
- [ ] Không dựa file extension/prefix `tmp`/tên bucket để kết luận safe.
- [ ] Không dựa “không thấy PII pattern” làm chứng minh sạch.
- [ ] Có owner/steward/incident reference cho artifacts nhạy cảm.
- [ ] Có classification của audit/catalog metadata.

### B. Trước khi capture

- [ ] Có câu hỏi điều tra/hypothesis cụ thể.
- [ ] Đã cân nhắc metrics, stacks, class histogram, synthetic test trước raw dump.
- [ ] Chỉ định capture type, process/service/tenant/time scope.
- [ ] Có required authority và review, kể cả break-glass policy.
- [ ] Approval gắn target/instance/version, không chỉ service name mơ hồ.
- [ ] Không cho client HTTP header/query tự kích hoạt raw dump.
- [ ] Có JIT/least privilege, SoD, TTL và audit.
- [ ] Có assessment CPU/IO/disk/outage risk, quotas và kill switch.
- [ ] Có approved storage destination, không public/local shared path.
- [ ] Có explicit external transfer denial/approval.

### C. Spring Boot/JVM và runtime

- [ ] Không log full request/response DTO/entity theo mặc định.
- [ ] Exception messages/stack traces không echo raw PII/secrets ra public sink.
- [ ] Hibernate SQL/bind logging được review theo version/effective config.
- [ ] MDC/trace baggage không mang email/token và được cleanup khi thread reused.
- [ ] JVM heap dump/`HeapDumpPath` có ACL/quota/retention nếu enabled.
- [ ] Thread names không chứa subject IDs/email không cần thiết.
- [ ] JFR settings/custom events được review để không capture raw fields.
- [ ] OS core dump/process env capture có privileged access/retention.
- [ ] Actuator/management endpoints chỉ expose theo policy, có authz và network boundary.
- [ ] Loggers endpoint write access time-bound/audited.
- [ ] DevTools/profilers không vô tình bật trong production.
- [ ] Safe diagnostic DTO và structured event allowlist được test.

### D. Database, network và messaging

- [ ] Không copy full production DB để reproduce nếu synthetic đủ.
- [ ] `pg_dump`/schema-only/CSV exports có purpose/owner/ACL/retention riêng.
- [ ] SQL query samples/profilers không ghi raw binds vào shared logs.
- [ ] `EXPLAIN ANALYZE` chỉ chạy khi execution impact được hiểu/cho phép.
- [ ] HTTP headers/cookies/query/body/caches được xét ở mọi proxy/agent.
- [ ] HAR/screenshots/screen recordings được sanitized hoặc restricted trước share.
- [ ] PCAP capture point và decrypted content risk đã được đánh giá.
- [ ] Signed URLs/credentials không nằm trong tickets/logs/capture metadata.
- [ ] Kafka keys/headers/payloads/DLQ được phân loại và hạn capture.
- [ ] Replay/restore không tái tạo dữ liệu đã xóa hợp lệ.
- [ ] Quarantine có TTL/access riêng, không biến thành log sink rộng.

### E. CI/test data và external vendors

- [ ] Unit/integration tests ưu tiên synthetic fixtures.
- [ ] Không commit snapshot sản xuất hay dump có dữ liệu thật.
- [ ] JUnit/assertions/test reports không in raw input/entity.
- [ ] CI artifacts allowlist và retention/access được kiểm.
- [ ] Secrets không in trong shell verbose logs/command arguments.
- [ ] Test DB/container volumes có TTL và cleanup cả khi failure.
- [ ] Vendor transfer chỉ với purpose/contract/region/approval phù hợp.
- [ ] Không upload raw dump tới external AI/tool mặc định.
- [ ] Mọi external copy có recipient/expiry/disposal evidence trong phạm vi.
- [ ] Thông tin và giới hạn vendor access được ghi trung thực.

### F. Storage, deletion và audit

- [ ] Restricted vault có IAM, encryption, network và share policies.
- [ ] Object names/paths không chứa PII/secret.
- [ ] Capture upload integrity và actual storage ACL đã được verify.
- [ ] Có audit creation/read/download/share/delete events với safe refs.
- [ ] Có phát hiện orphan local files và failed partial uploads.
- [ ] Có TTL/retention review/hold behavior theo data category.
- [ ] Xóa primary không tự coi mọi replicas/backups đã purge.
- [ ] Restore có authoritative deletion/hold ledger reconciliation.
- [ ] Đã phân biệt REVOKED/LOGICALLY_ABSENT/PURGE_CONFIRMED/UNKNOWN_COPY.
- [ ] Audit metadata retention khác raw artifacts, không chứa full dumps.

### G. Kiểm thử, vận hành và incident

- [ ] Negative test unauthorized actor/tenant/capture type/target/time.
- [ ] Positive test authorized bounded capture và JIT analysis.
- [ ] Test synthetic canary không lộ trong default logs/CI/DLQ/alerts.
- [ ] Test actual config, serializer/agent versions và emitted logs.
- [ ] Test binary artifacts vẫn RESTRICTED khi không inspect được.
- [ ] Test retention/deletion/restore với per-target evidence.
- [ ] Có giám sát unexpected heap/core capture và public ACL drift.
- [ ] Có cảnh báo verbose logging lâu hơn approved time.
- [ ] Có count của unknown/unobserved capture routes, không che coverage gaps.
- [ ] Có incident response cho debug artifact lộ hoặc credential leak.
- [ ] Có phối hợp privacy/legal khi breach/hold/vendor transfer liên quan.
- [ ] Mọi kết luận ghi rõ **artifact, source, time, principals, recipients, copies và phần chưa xác minh**.

## 37. Ghi nhớ

**Debug dump control không nhằm cấm điều tra lỗi, mà để bảo đảm quá trình điều tra không tạo một hệ thống dữ liệu nhạy cảm song song thiếu kiểm soát.** Một heap/core dump, full SQL export, HAR, PCAP, DLQ entry hoặc CI failure artifact có thể chứa thông tin cá nhân và secrets; filename “debug”, thư mục “temporary”, hoặc mục đích “sửa lỗi” không thay classification, authorization hay retention.

Đối với module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chuỗi kiểm soát cần nhớ là **xác định câu hỏi điều tra → chọn phương pháp ít dữ liệu nhất → đánh giá source/classification/tenant scope → phê duyệt capture có hạn và có owner → chỉ capture trong boundary đã chỉ định → lưu restricted, mã hóa, JIT và audit → phân tích tại nơi kiểm soát và chỉ xuất findings tối thiểu → quản lý local copies, broker/CI/APM/vendor backups → áp retention/hold/deletion/restore reconciliation → kiểm thử bằng dữ liệu synthetic và báo đầy đủ coverage/uncertainty**.

Đặc biệt:

1. **Heap/core dump có thể chứa raw runtime data**; không nên tuyên bố an toàn sau khi regex-replace hoặc nén file. Khi có thể, chỉ xuất object histogram, performance metrics, safe stack summaries và evidence refs.
2. **Debug logging ở nhiều tầng**: Spring, Hibernate, gateway, APM, HTTP client, message broker và CI. Một service đã tắt raw request logging vẫn có thể bị capture ở proxy hoặc DLQ.
3. **Một thao tác không phải một kết quả**: Capturing không nghĩa đã upload an toàn; DELETE_REQUESTED không nghĩa purge; absent access logs không chứng minh chưa ai đọc; một synthetic test PASS chỉ bảo vệ phạm vi đã kiểm.

**Tài liệu tham khảo định hướng:** Tài liệu chính thức JVM/Java Flight Recorder/JDK diagnostic commands, Spring Boot Actuator và logging, Spring Security, Hibernate, PostgreSQL `pg_dump` và query profiling, Kubernetes/container runtime, Kafka/AMQP/CDC, OWASP Logging/Authorization/Data Protection Cheat Sheets, NIST Privacy Framework và security incident response/data sanitization guidance. Các code/SQL/YAML/JSON/Mermaid, references, values và scenarios trong bài **chỉ phục vụ học tập**, không phải cấu hình production, xác nhận đủ compliance hoặc chỉ dẫn thu thập trái phép. Trước khi áp dụng, cần kiểm tra phiên bản, effective permissions, actual runtime behavior, hợp đồng và pháp luật/quy định đang áp dụng.
