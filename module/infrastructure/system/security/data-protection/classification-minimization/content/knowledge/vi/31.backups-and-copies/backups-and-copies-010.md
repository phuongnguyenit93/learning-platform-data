# Temporary copy: Quản trị bản sao tạm để không lưu giữ dữ liệu ngoài mục đích

Một ứng dụng Spring Boot cho phép khách hàng tải tệp PDF để hỗ trợ đặt lịch. API nhận file, thư viện multipart ghi dữ liệu vào thư mục tạm của máy chủ, worker chuyển file sang object storage, trình OCR tạo bản text, hệ thống gửi một bản trích xuất cho nhóm hỗ trợ rồi trả kết quả. Khi request thành công, database chỉ giữ một attachment reference. Tuy nhiên, **file tạm trên máy ứng dụng**, **ảnh trang PDF trong thư mục OCR**, **job retry**, **cache**, **bản export chuẩn bị gửi** và **diagnostic archive khi lỗi** vẫn có thể tồn tại lâu hơn mục đích ban đầu.

Những bản sao ấy không trở thành an toàn chỉ vì tên có chữ “temp” hoặc nằm trong thư mục /tmp. Chúng có thể chứa **email, thông tin liên hệ, ghi chú nhạy cảm, tài liệu nhận dạng, token hoặc nội dung của tenant khác**. Một chính sách bảo vệ data source chính mà bỏ quên temporary copies sẽ thất bại trong việc tối thiểu hóa và giới hạn thời gian lưu giữ dữ liệu.

**Temporary copy (bản sao tạm)** là một bản sao của dữ liệu nguồn hoặc một biểu diễn dẫn xuất được tạo **để hoàn thành một công đoạn xử lý cụ thể**, với mục đích, phạm vi truy cập, vị trí lưu, thời điểm hết nhu cầu và cơ chế xử lý kết thúc rõ ràng. Nó có thể là **file tạm, object staging, bản giải nén, dữ liệu trong cache/queue, snapshot thao tác, bản render, OCR text hay export chờ gửi**. Thời gian sống “ngắn” chỉ là ý định; để thực sự tạm, phải có **expiry/cleanup có thể thực thi và kiểm chứng**.

Bài thuộc chương **Backup và bản sao** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, nhãn nhạy cảm, mục đích và phạm vi chia sẻ tới masking, hạn chế thu thập, retention, xóa và bảo vệ logs, bản sao, dữ liệu kiểm thử trong suốt vòng đời. Temporary copy là mắt xích dễ bị bỏ sót giữa **dữ liệu được xử lý hợp lệ** và **các bản sao không còn ai quản lý**.

Sau bài học, người học có thể:

- Phân biệt temporary copy với source of truth, cache, backup, replica, archive, log, permanent export và transient in-memory state.
- Nhận diện temporary copies trong file upload, HTTP multipart, PDF/OCR, ETL, queues, build/test, containers, serverless, data warehouse, AI/RAG, in ấn, desktop và vendor.
- Xây **copy inventory/data map** với classification, purpose, owner, tenant/record scope, storage, TTL và downstream dependencies.
- Áp dụng **data minimization, least privilege, isolation, encryption, allowlisted fields và bounded retention** ở mỗi bước xử lý.
- Thiết kế **cleanup an toàn** trên cả happy path, validation error, exception, timeout, cancellation, retry và restart.
- Đánh giá sự khác nhau giữa unlink/delete, TTL, cache eviction, object version purge, cryptographic erasure, secure sanitization và xử lý backup.
- Viết YAML policy, SQL kiểm kê, Java/Spring Boot, pseudocode, Mermaid, JSON audit và test suite.
- Xác minh cleanup mà không tạo thêm bản sao raw PII trong logs, incident tickets hoặc evidence.

> **Giới hạn:** Đây là hướng dẫn kiến trúc và vận hành, không đặt một thời hạn lưu trữ chung cho mọi temporary copy. TTL, điều kiện xử lý và cơ chế xóa phải phù hợp purpose, chính sách đã duyệt, điều kiện pháp lý/hợp đồng và khả năng thật của hệ thống. Các ví dụ dùng dữ liệu giả; không sử dụng file khách hàng thật làm fixture.

## 1. Vì sao temporary copy là một đối tượng quản trị riêng?

Một dữ liệu có thể đã được đưa vào hệ thống đúng mục đích, nhưng mỗi bước xử lý sinh thêm một chỗ chứa mới:

- Request multipart được ghi lên disk trước khi controller chạy.
- Một thư viện phân tích tài liệu tạo file intermediate.
- Worker copy file sang thư mục staging trước khi upload object.
- PDF renderer tạo HTML hoặc image preview.
- Batch ETL xuất CSV tạm rồi import vào warehouse.
- Consumer đưa message lỗi có payload vào dead-letter queue.
- AI pipeline trích OCR text, chia chunks và cache prompt.
- Một bản export được sinh ra cho vendor nhưng không gửi thành công.
- Print spooler giữ nội dung sau khi user hủy in.
- Lỗi ứng dụng tạo heap dump, crash dump hoặc support bundle.

Nếu mỗi thành phần tự nghĩ “bản này chỉ tạm” mà không có owner, một đường dữ liệu ngắn có thể tạo ra **hàng chục vị trí lưu mới**.

### 1.1. Ba câu hỏi quyết định

1. **Có cần tạo bản sao không?** Có thể streaming, field projection hoặc xử lý trên source đã được giới hạn thay vì duplicate?
2. **Nếu bắt buộc, bản sao được kiểm soát như thế nào?** Ai, purpose nào, nơi nào, TTL/cleanup nào, quyền nào?
3. **Làm sao biết bản sao đã được xử lý xong?** Có event, reconciliation, scan, test và trạng thái exception nào?

### 1.2. Temporary không đồng nghĩa vô danh

Một file được mã hóa, đổi tên ngẫu nhiên, nén, đặt ở /tmp hoặc giới hạn TTL vẫn có thể là **bản sao dữ liệu cá nhân/nhạy cảm**. Classification thường được kế thừa hoặc đánh giá lại theo **nội dung còn lại**, không dựa trên tên thư mục.

### 1.3. Một bản sao tạm cũng có thể là dữ liệu cần xử lý theo chính sách

Ví dụ một attachment khách hàng cần giữ theo workflow support, trong khi **ảnh render để OCR** chỉ cần tồn tại cho job đang chạy. Không vì source được giữ lâu hơn mà cho phép ảnh render tạm giữ cùng thời hạn.

## 2. Phân biệt các loại bản sao và trạng thái

| Loại | Vì sao tồn tại | Có thể tạm không? | Câu hỏi quản trị chính |
|---|---|---|---|
| **Primary/source of truth** | Lưu record chính | Không mặc định | Purpose, retention, access, deletion |
| **Replica** | Tăng availability/read throughput | Thường không phải bản tạm theo workflow | Replication, permissions, consistency |
| **Backup/snapshot** | Disaster recovery | Có lifecycle riêng | Retention, encryption, restore/deletion replay |
| **Temporary working copy** | Parse, transform, render, upload | Có, nếu có finish/cleanup | TTL, isolation, finalization |
| **Cache** | Tăng tốc truy xuất | Có thể có TTL | TTL, invalidation, sensitive fields |
| **Queue/retry payload** | Truyền hoặc thử lại | Có thể có hạn | Queue retention, DLQ, replay |
| **Export/download file** | Chuyển dữ liệu cho người nhận | Không tự là tạm | Recipient, data schedule, output retention |
| **Archive** | Giữ theo nghĩa vụ/giá trị | Không mặc định | Access purpose, review, expiry |
| **Log/trace/crash dump** | Quan sát/chẩn đoán | Có retention riêng | Raw PII/secret capture, collectors |
| **AI/RAG derivative** | Tìm kiếm/suy luận | Có thể là tạm hoặc dài hạn | ACL, lineage, cache, deletion |
| **Clipboard/print spool** | Hỗ trợ tương tác | Thường ngắn hạn | OS/app handling, device/physical copies |
| **Test/staging copy** | Kiểm thử | Có thể tạm theo dự án | Synthetic data, cleanup, restricted environment |

**Một vật thể có thể đổi vai trò**: file tạo ra để gửi vendor trong 5 phút trở thành permanent export nếu được chia sẻ/lưu lại. Lifecycle owner phải cập nhật classification, purpose, recipient và retention tương ứng.

### 2.1. “Transient memory” có phải bản sao không?

Dữ liệu trong memory/buffer cũng có thể tạo exposure qua crash dumps, swap, telemetry, debug snapshots hoặc memory inspection. Không phải mọi buffer cần một record trong registry, nhưng những **đường giữ lại ngoài ý định** cần threat modeling và controls. Không thể hứa rằng xóa biến Java làm mọi bản dữ liệu vật lý trong RAM biến mất.

### 2.2. “Temporary file” có phải ephemeral storage không?

**Temporary file** chỉ nói file dùng cho công việc nhất thời. **Ephemeral storage** nói về lifecycle của tài nguyên máy/instance, không đồng nghĩa tự xóa an toàn ngay khi job kết thúc. Container restart, node reallocation, volume mounts và snapshots có semantic khác nhau theo nền tảng.

## 3. Vòng đời của một temporary copy

~~~mermaid
flowchart TD
    A["Purpose: xử lý file/job cụ thể"] --> B{"Có tránh copy được không?"}
    B -- "Có" --> C["Stream hoặc projection trực tiếp"]
    B -- "Không" --> D["Xác minh actor, source, classification"]
    D --> E["Allocate trusted temp location + owner/job ID"]
    E --> F["Write minimal payload / bounded size"]
    F --> G["Process in authorized workflow"]
    G --> H{"Kết thúc thế nào?"}
    H -- "Success" --> I["Finalize approved output"]
    H -- "Failure/timeout/cancel" --> J["Abort & bounded retry policy"]
    I --> K["Cleanup temporary inputs/intermediates"]
    J --> K
    K --> L["Verify accessible copies & reconcile"]
    L --> M{"Đầy đủ?"}
    M -- "Có" --> N["CLOSED_FOR_TEMP_SCOPE"]
    M -- "Không" --> O["PARTIAL / OWNER / REMEDIATION"]
    C --> P["No extra temp copy created"]
~~~

### 3.1. Không chỉ có “success” và “failure”

Một state machine thực dụng:

~~~text
PLANNED
  -> ALLOCATED
  -> WRITING
  -> PROCESSING
  -> READY_FOR_FINALIZATION
  -> FINALIZED | FAILED | CANCELED | TIMED_OUT
  -> CLEANUP_PENDING
  -> CLEANUP_ATTEMPTED
  -> CLEANUP_VERIFIED | CLEANUP_PARTIAL | UNKNOWN
~~~

Cần phân biệt **output nghiệp vụ đã hoàn tất** với **bản tạm đã được dọn dẹp**. HTTP 200 có thể xảy ra trước cleanup và job retry có thể còn dữ liệu.

### 3.2. Bản sao tạm được “đóng” khi nào?

Một temporary copy chỉ nên được xem đã kết thúc theo policy khi:

- Nhu cầu xử lý đã hoàn thành/hủy/hết hạn.
- Không còn authorized consumer đang sử dụng.
- Output hợp lệ đã được chuyển tới destination được duyệt.
- Cleanup được thực hiện trên các storage thuộc phạm vi.
- Không còn outstanding retry/DLQ hoặc đã có xử lý riêng.
- Verification/reporting phù hợp với mức rủi ro.
- Các bản chưa xác minh có owner và trạng thái rõ.

Không đánh dấu “xóa hoàn toàn trên mọi phương tiện” chỉ vì filesystem path không còn nhìn thấy.

## 4. Data map: bản sao tạm có thể được tạo ở đâu?

Một luồng upload PDF và tạo báo cáo:

~~~mermaid
flowchart TD
    A["Browser upload"] --> B["Ingress / proxy body handling"]
    B --> C["HTTP multipart temp storage"]
    C --> D["Application validation"]
    D --> E["Malware/content scanner staging"]
    E --> F["PDF parser / temporary images"]
    F --> G["OCR text / intermediate JSON"]
    G --> H["Approved support summary"]
    H --> I["Authorized object store"]
    G --> J["Search/AI input candidate"]
    D --> K["Exception log / diagnostic capture"]
    F --> L["Temporary cache / local spool"]
    H --> M["Temporary vendor export"]
    M --> N["Approved recipient / transfer"]
    C --> O["Host disk / container volume / snapshots"]
~~~

**Không phải mọi luồng đều có tất cả thành phần.** Điều quan trọng là kiểm tra thực tế các lớp có thể ghi body/file, kể cả thư viện hoặc SDK trước khi controller của bạn chạy.

### 4.1. Những vị trí hay bị quên

| Điểm | Ví dụ bản tạm | Tại sao bị bỏ sót |
|---|---|---|
| Reverse proxy/API gateway | Request body buffering | App team chỉ kiểm tra service |
| Servlet container/multipart | Uploaded part trên disk | Framework tự tạo |
| Browser | Download cache, offline file | Backend không nhìn thấy |
| PDF/OCR library | Image, text, fonts, extract tables | Nested library viết vào temp directory |
| Archive processing | Unpacked ZIP, tar, temp output | Cleanup chưa bao phủ nested paths |
| ETL/analytics | CSV/parquet staging, scratch tables | Data team khác owner |
| Job orchestration | Retry payload, checkpoint | Failure path giữ lâu hơn success |
| Observability | Raw payload debug, crash report | “Chỉ bật lúc lỗi” |
| Container/node | Writable layer, emptyDir, mounted temp | Pod bị xóa không giải thích tất cả volume |
| CI/test | Artifacts, screenshots, fixtures | Synthetic/prod dữ liệu bị lẫn |
| Email/print | MIME spool, print queue, PDF intermediates | Xử lý ngoài ứng dụng |
| AI | OCR text/chunks/prompt cache | Model pipeline ít gắn lineage |
| Vendor | Upload staging và diagnostic copies | Hợp đồng chỉ nhắc main data store |

## 5. Copy inventory: tối thiểu phải biết những gì?

Một registry có thể có:

| Trường | Ý nghĩa | Ví dụ giả định |
|---|---|---|
| **copy_ref** | ID của bản tạm hoặc nhóm temp artifact | tmp-attachment-job-demo-42 |
| **source_asset_ref** | Source và version | support/ticket-demo-9@v3 |
| **purpose_ref** | Mục đích/điểm xử lý | OCR_FOR_VERIFIED_SUPPORT_CASE |
| **classification_ref** | Nhãn và data categories | CONFIDENTIAL, CONTACT_EMAIL |
| **owner_ref** | Accountable lifecycle owner | team/support-data |
| **technical_custodian_ref** | Người quản storage/job | team/document-processing |
| **actor/workload_ref** | Chủ thể tạo bản tạm | service/ocr-worker |
| **tenant/record scope** | Phạm vi quyền | verified-tenant/job ref |
| **location_ref** | Managed temp volume, bucket/prefix, queue | temp-object-zone-v2 |
| **creation_trigger** | Tác vụ nào đã tạo | upload accepted |
| **expiry_trigger** | Khi nào hết nhu cầu | job completed/canceled/expired |
| **retention_policy_ref** | Thời hạn được duyệt | OCR_TEMP_POLICY_V2 |
| **cleanup_method_ref** | Xóa object/key/path/version... | DELETE_SCOPED_ARTIFACT_V2 |
| **encryption/access policy** | Ai có thể truy cập | service identity only |
| **dependency refs** | Các bản dẫn xuất liên quan | pages, OCR text, previews |
| **status/evidence_ref** | Đang tồn hay đã xử lý | cleanup-reconcile-demo-9 |
| **exception/hold refs** | Nếu có nghĩa vụ giữ khác | case-hold-demo-5 |

Không cần tạo một record cho từng buffer ngắn hạn, nhưng **các vùng temp/loại artifact có chứa dữ liệu nhạy cảm** phải được inventory đủ để đưa ra chính sách và kiểm thử.

### 5.1. Một temporary copy cũng có lineage

Nếu file tạm A tạo ảnh B, OCR C rồi file JSON D, cleanup A không tự làm B–D biến mất. Cần ràng buộc **job ID/source version/tenant** vào namespace và manifest để tìm tất cả descendants.

### 5.2. Unknown copy

Nếu một thư viện mới viết file vào đường dẫn hệ thống mà owner chưa biết, không được mặc định đã nằm trong cleanup manifest. Ghi trạng thái **UNKNOWN/REVIEW**, khảo sát system behavior và bổ sung coverage.

## 6. Classification và mục đích áp dụng cho temp copy như thế nào?

Một temporary copy thường **kế thừa rủi ro của dữ liệu nguồn**; classification chỉ có thể điều chỉnh khi đã đánh giá transformation có thực sự làm giảm khả năng nhận diện/nhạy cảm.

| Dữ liệu nguồn | Bản tạm được tạo | Đánh giá phù hợp |
|---|---|---|
| Contact email | CSV staging y nguyên | Vẫn có personal contact |
| Ticket free text | OCR text | Có thể chứa PII mới được phát hiện |
| PDF confidential | Page image | Vẫn confidential |
| Secret token | Debug dump | Vẫn secret, cần ngăn tạo dump |
| Raw bookings | Count theo tháng | Đánh giá aggregate/nhóm nhỏ |
| Email đã mask một phần | Text preview | Không tự thành anonymous |
| HMAC identifier | Join scratch table | Có thể liên kết, cần purpose |
| Encrypted archive | Unpacked temp files | Plaintext có rủi ro cao hơn output đã mã hóa |
| AI context | Prompt cache | Phụ thuộc field/content, provider và scope |

### 6.1. Đừng dùng tên “tmp” để hạ nhãn

Một policy kiểu “bất cứ file nào trong /tmp đều PUBLIC vì sắp xóa” là sai: tên thư mục không phải dữ liệu phân loại.

### 6.2. Mục đích giới hạn dữ liệu cho từng bước

Nếu OCR phục vụ tìm **mã lỗi của ticket**, không nhất thiết phải giữ mọi ảnh trang, email và ghi chú sau khi trích xuất xong. Trước khi tạo temp output, chọn **field projection, cropped/selected pages, sanitized summaries** hoặc cách khác được duyệt nếu bảo toàn ý nghĩa nghiệp vụ.

### 6.3. Temporary copy không tạo quyền xử lý mới

Source được phép dùng cho hỗ trợ không đồng nghĩa file tạm có thể đưa sang marketing, AI model bên ngoài hoặc tài khoản cloud cá nhân. Bên nhận và purpose phải được kiểm tra độc lập với thời gian sống của bản tạm.

## 7. Quyền truy cập và cách ly bản sao tạm

Một temp area chứa nhiều tenant cần được thiết kế:

- Namespace tách theo **job/workload/tenant scope**.
- Permission tối thiểu và file ownership/ACL phù hợp.
- Không dùng thư mục chung world-readable/world-writable thiếu kiểm soát.
- Tạo path/file names không đoán được và không chứa email/phone.
- Chặn path traversal/symlink race khi đọc/ghi/xóa.
- Giới hạn tên file của user; không dùng trực tiếp làm path đáng tin.
- Mã hóa at rest nếu policy/risk yêu cầu, transport security khi copy.
- Hạn chế quyền đọc temp của admin/diagnostic vendor.
- Giới hạn file size, quotas, number of artifacts và concurrency.
- Tách môi trường dev/test khỏi production.
- Không phục vụ trực tiếp temp files bằng web static path công khai.

### 7.1. Path hợp lệ không đồng nghĩa authorized

Một filename hợp lệ như report.pdf vẫn có thể thuộc tenant khác. Luồng mở file cần cả **identity, verified record scope và job ownership**, không chỉ sanitize dấu chấm hay slash.

### 7.2. Tên file tự thân cũng có thể tiết lộ dữ liệu

Đặt file theo email khách hàng hoặc số hồ sơ trong /tmp có thể làm lộ PII qua directory listing, metrics hoặc error messages. Nên dùng **opaque job/copy reference** cùng mapping được bảo vệ và retention riêng.

### 7.3. Temporary URL và signed URL

Short-lived URL giảm thời gian truy cập qua link nhưng **không xóa file** ở backing store, không thu hồi bản đã tải và không thay field-level authorization. Cần cleanup chính object và quản lý versions.

## 8. Tối thiểu hóa việc tạo bản sao trước khi nghĩ đến cleanup

Thứ tự ưu tiên thường là:

1. **Không thu thập dữ liệu không cần**.
2. **Không tạo copy nếu xử lý streaming/bounded memory đủ an toàn và phù hợp**.
3. **Chỉ tạo projection/transform cần cho purpose**.
4. **Dùng vùng tạm chuyên biệt, tách scope, mã hóa/quyền phù hợp**.
5. **Giới hạn dung lượng và lifecycle từ lúc cấp phát**.
6. **Cleanup trong đường thành công và mọi đường lỗi**.
7. **Có janitor/reconciler và evidence cho bản bị bỏ sót**.

### 8.1. Streaming không phải “phép màu”

Streaming giúp tránh tạo file nguyên vẹn trên disk ở tầng ứng dụng, nhưng proxy, thư viện HTTP, driver, object storage multipart hoặc hệ điều hành vẫn có thể buffer/spool. Cần đánh giá **toàn tuyến**, không tự tuyên bố “zero copies” khi một component khác vẫn lưu.

### 8.2. Bounded-memory processing

Tránh đọc toàn bộ file lớn vào heap và tạo nhiều byte arrays; điều đó tăng risk crash dump, memory pressure và khả năng DOS. Hạn chế kích thước, streaming parser và kiểm soát backpressure có thể giảm các bản trung gian.

### 8.3. Data product an toàn

Nếu BI chỉ cần count, hãy tạo aggregate từ nguồn có kiểm soát; đừng xuất toàn bộ khách hàng ra CSV tạm, sau đó xóa cột email ở report cuối cùng. **Minimization tại nguồn** làm giảm số lượng nội dung cần cleanup.

## 9. Retention của temporary copy: không nên dùng một TTL cố định cho mọi thứ

Một policy tốt xác định:

- **Start trigger:** cấp phát file, upload complete, job start?
- **End trigger:** xử lý xong, request canceled, approval expired, purpose ended?
- **Maximum age:** upper bound cho artifact chưa được cleanup, theo risk/policy.
- **Normal cleanup:** immediate/bounded after use khi có thể.
- **Failure cleanup:** retry/backoff, orphan scanning, quarantine.
- **Hold/exception:** khi thực sự cần giữ, state và quyền nào?
- **Location semantics:** local file, ephemeral volume, cloud object, queue, vendor.
- **Proof:** xác minh file/object đã inaccessible hoặc được xử lý theo method nào.
- **Restoration:** snapshot/backup có thể tái tạo temp data không?
- **Owner:** ai nhận alert khi có temp objects quá hạn?

### 9.1. “TTL của Redis 1 giờ” không phải lời giải chung

Một key có TTL không xử lý file PDF ở object storage; TTL của cache không bảo đảm xóa disk snapshot tức thời. Phải có method cụ thể theo loại bản sao.

### 9.2. Đừng nhầm retention của temp và source

Ticket nguồn có thể phải lưu theo nghĩa vụ, còn scratch file chỉ cần cho một job. Ngược lại, một temp artifact được dùng làm evidence chính thức theo hold cần **chuyển trạng thái/đường quản lý có thẩm quyền**, không âm thầm giữ trong /tmp vô thời hạn.

### 9.3. Khi job chưa hoàn tất

Không được janitor xóa dữ liệu đang được job hợp lệ sử dụng chỉ vì timestamp file cũ. Cần job lease/heartbeat hoặc active state có thời hạn; đồng thời tránh để một worker treo gia hạn lease mãi không giới hạn.

## 10. Cleanup: cơ chế thực thi và giới hạn

| Method | Kết quả thường thấy | Giới hạn quan trọng |
|---|---|---|
| File unlink/delete | Path/entry không còn trong filesystem namespace | Không chứng minh tất cả blocks/backup/snapshots bị xóa |
| Secure overwrite/sanitize | Có thể xử lý dữ liệu trên loại media/hệ thống phù hợp | SSD, wear leveling, snapshots khiến guarantee phức tạp |
| Volume/container teardown | Giải phóng tài nguyên runtime | Mount, snapshot, logs, external stores vẫn có thể tồn |
| Cache invalidate/TTL | Ứng dụng không còn truy cập key theo scope | Eviction, persistence/replicas, stale readers |
| Object delete | Xóa object/current view theo API | Versioning/delete markers/replication phải xem riêng |
| Object lifecycle expiry | Dọn object theo chính sách | Asynchronous và không tự chứng minh xóa lúc job xong |
| Queue message ACK | Hoàn tất xử lý message theo broker semantics | Retry/DLQ/log retention khác |
| Purge search index | Loại document/chunk theo index semantics | Caches, snapshots, rebuild còn cần kiểm tra |
| Drop staging table | Xóa bảng tạm khỏi catalog/query | Backups/snapshots/WAL có thể giữ |
| Crypto erasure | Mất khả năng giải mã theo thiết kế đúng | Phụ thuộc key hierarchy, plaintext copies, holds |
| Vendor delete request | Yêu cầu bên nhận xử lý | Request/ACK không phải evidence verified |
| Shredding paper | Tiêu hủy bản vật lý theo quy trình | Scan/camera/copies khác vẫn có thể tồn |

### 10.1. File không còn trong directory chưa chứng minh “secure erase”

Sau unlink, dữ liệu có thể còn trong filesystem internals, snapshots, storage media hoặc bản copy khác, tùy nền tảng và threat model. Đừng hứa **physical erasure** nếu chỉ kiểm tra File.exists() trả false.

### 10.2. File đang mở khi bị xóa

Trên nhiều hệ thống kiểu Unix, unlink có thể xóa tên nhưng process vẫn giữ file descriptor; nội dung có thể còn được đọc cho đến khi handle đóng. Trên Windows, delete semantics phụ thuộc share modes/handles. Vì thế phải quản lý **đóng streams, active consumers và verification** chứ không chỉ gọi delete API.

### 10.3. Dọn file không cần thiết theo policy, không phá dữ liệu đang có nghĩa vụ giữ

Một temporary output là bản sao nhưng có thể đã được chuyển thành asset được phê duyệt để lưu. Khi đó **không còn là temp artifact**; workflow phải chuyển owner, policy, classification và ACL trước khi janitor xử lý.

## 11. Happy path, failure path và crash recovery

| Trạng thái thao tác | Rủi ro | Giải pháp |
|---|---|---|
| Upload thành công | File multipart còn ở temp | Cleanup ở boundary hoàn tất |
| Validation reject | File đã ghi trước controller | Framework/ingress cleanup policy |
| Parser lỗi | Ảnh/text intermediate còn | finally + bounded cleanup retry |
| Client hủy request | Worker vẫn chạy hoặc bỏ temp | Cancellation token + job ownership |
| Process crash | finally không chạy | Reconciler tìm orphan artifacts |
| Node restart | Disk/mount còn hoặc chưa rõ | Storage lifecycle policy + startup sweep |
| Network timeout | Upload đã thành công nhưng client nghĩ lỗi | Idempotency + remote object inventory |
| Background retry | Copy thêm nhiều lần | Versioned job IDs, dedup |
| Consumer DLQ | Payload còn theo queue retention | DLQ owner và TTL/permission |
| Rolling deploy | Old worker sở hữu temp cũ | Handover/lease expiry |
| Disk full | Partial file tồn, cleanup thất bại | Quotas, disk-pressure alerts, janitor |
| Hold/incident | Cần giữ bản liên quan đúng scope | Quarantine/evidence store approved, không giữ temp vô hạn |

### 11.1. try/finally là cần nhưng chưa đủ

Một finally block tốt giúp cleanup khi code đi qua runtime bình thường. Nó **không chạy trong mọi crash, kill -9, mất điện hoặc lỗi host**. Có thể thêm job registry, lifecycle controller, sweeper và đối soát định kỳ.

### 11.2. Retry nên dùng idempotency

Nếu request được gửi lại và mỗi lần tạo một temp copy mới, có thể tích tụ dữ liệu. Idempotency key ràng buộc **job, asset/source version, actor/scope và operation** giúp tránh tạo bản ngoài nhu cầu, nhưng không thay quyền hoặc TTL.

## 12. Multipart upload và các bản tạm trước controller

Một hệ Spring Boot có thể sử dụng multipart handling trong servlet container hoặc framework trước khi controller logic hoàn tất. Cần xác định:

- Body được stream hay buffer ở proxy/gateway?
- Framework spill to disk ở threshold nào?
- Temporary directory được cấu hình ở đâu?
- File có thể bị scanner đọc/chuyển qua staging không?
- Trường filename có được validate/sanitize và không dùng làm path không?
- Uploaded size, total request size và file count giới hạn thế nào?
- Controller có move/copy sang managed zone hay để path temp sống tiếp?
- Temp file xử lý thế nào khi validation reject và exception?
- Worker async có giữ reference tới file mà framework đã dọn không?
- Cron/sweeper xử lý orphan files như thế nào?

### 12.1. Dùng “multipart file” không bảo đảm không ghi disk

API xử lý upload có thể dùng memory hoặc disk tùy cấu hình, kích thước và container. Phải test **thực tế trên môi trường triển khai**; không khẳng định luôn memory-only.

### 12.2. Không dùng original filename làm tên file server

Nếu user gửi file tên "customer-email-list.csv", tên này có thể lộ data category. Nếu filename có traversal sequences, xử lý không đúng có thể ghi ra ngoài vùng temp. Dùng **server-generated opaque names** trong directory được kiểm soát và tách original name khỏi filesystem path.

## 13. ETL, BI và dữ liệu staging

Một pipeline BI:

~~~mermaid
flowchart LR
    A["Transactional DB"] --> B["CDC / Extract"]
    B --> C["Scratch CSV/Parquet"]
    C --> D["Staging table"]
    D --> E["Approved aggregate"]
    E --> F["BI dashboard"]
    C --> G["Temp files / job artifacts"]
    D --> H["Warehouse snapshots / query cache"]
    G --> I["Cleanup + verify"]
    H --> I
~~~

### 13.1. Đặt câu hỏi trước khi tạo scratch

- Có cần đưa raw email/phone sang scratch không?
- Có thể aggregate/filter ở source không?
- Field-level classification có lan theo schema không?
- Spark/SQL engine có spill data ra local disk không?
- Data lake temp prefix có object versions?
- Warehouse query results có cache và retention riêng không?
- ETL worker có export error rows vào log/quarantine không?
- Data product mới có owner và purpose riêng không?

### 13.2. Temporary table không tự được phép giữ dài hạn

Một staging table “tmp_customer_2026” có thể còn tồn nhiều tháng nếu pipeline bị bỏ quên. Cần **naming convention, asset catalog, owner, expiry, janitor, approval** để phân biệt với bảng nghiệp vụ.

### 13.3. Dữ liệu lỗi/chưa parse được

Nếu một row không hợp schema, không được dump nguyên record có PII vào shared logs để debug. Dùng **error code, schema version, safe row reference** và quarantine với quyền hạn chế/retention riêng nếu thật sự cần inspect.

## 14. Backup và temporary copy: giao thoa dễ gây hiểu lầm

Một temp volume, object staging hay scratch dataset có thể bị snapshot/backup ngoài ý muốn nếu:

- Backup agent chụp cả thư mục temp.
- VM snapshot bao gồm disk có spill files.
- Object storage có versioning/replication mặc định.
- Database backup chứa staging table.
- DR snapshot gồm local mounted volume.
- Cloud service retention giữ intermediate objects.

### 14.1. “Không backup temp” phải là policy có kiểm chứng

Có thể cấu hình loại trừ temp directories khỏi backup **nếu phù hợp với restore requirements**. Nhưng:

- Loại trừ sai path có thể làm mất dữ liệu nghiệp vụ chưa finalize.
- System snapshot khác vẫn có thể chứa temp.
- Backup agent behavior cần xác minh.
- Job đang chạy có thể cần checkpoint; checkpoint đó phải có policy riêng.
- Sau restore, temp artifacts có thể tái xuất hoặc bị orphan.
- Không phá snapshot đã bị legal hold để dọn temp bằng mọi giá.

### 14.2. Restore phải xét bản tạm cũ

Khi restore một snapshot chứa temp export chưa được gửi, ứng dụng không được tự động publish nó sau restore. Workflow nên:

1. Cách ly môi trường phục hồi.
2. Xác định temp artifact/source version/job state.
3. Đối chiếu current purpose, authorization, deletion/retention decisions.
4. Hủy hoặc quarantine các artifact không còn hợp lệ.
5. Áp lại downstream deletion ledger nếu cần.
6. Chỉ resume jobs thật sự còn được phép.
7. Ghi trạng thái và evidence của restore checks.

### 14.3. Mã hóa không thay deletion

Một backup chứa encrypted temp file vẫn có data scope/retention. Nếu key tồn, dữ liệu có thể đọc; nếu khóa được hủy, cần đánh giá shared keys, các bản plaintext và nghĩa vụ giữ. Không đồng nhất key rotation với secure erasure.

## 15. Containers, Kubernetes và vùng lưu ephemeral

Trong container, bản sao tạm có thể nằm ở writable layer, thư mục hệ thống, mounted volume, Kubernetes emptyDir (disk/memory tùy cấu hình), PVC, host path, sidecar cache, node logs và runtime snapshots.

### 15.1. Pod biến mất không có nghĩa mọi bản sao biến mất

Một volume có lifecycle gắn pod, nhưng dữ liệu có thể còn ở mounted storage, backup, snapshots hoặc external logs. **Resource deletion** khác **storage sanitation**. Cần khảo sát OS, mount, node và provider thực tế; không tự xác nhận secure erase vì pod bị xóa.

### 15.2. Quota và isolation

- Temp namespace theo workload/job/tenant khi khả thi.
- Quyền file và UID của container/host được kiểm soát.
- Quota kích thước, số artifacts, thời gian và concurrency.
- Không dùng privileged container hoặc hostPath rộng khi không cần.
- Chặn path traversal, symlink escape và static file exposure.
- Cảnh báo disk pressure, evictions, orphan objects.
- Test rolling update, worker crash, autoscaling và mount changes.

### 15.3. Memory-backed temp

RAM/tmpfs có thể tránh một số lưu disk trực tiếp nhưng tăng memory pressure, OOM/eviction và có thể chịu ảnh hưởng của dumps/swap tùy môi trường. Không coi “in-memory” là bảo đảm dữ liệu không bị trích xuất.

## 16. Serverless và cloud object staging

Serverless function/cloud job có thể dùng temp filesystem, tái sử dụng execution environment và retry. Không giả định dữ liệu bị secure erase sau mỗi invocation.

Một thiết kế tốt cần:

1. Job-scoped opaque prefix; không ghi email vào path.
2. Registry/intent trước allocation để tránh orphan.
3. IAM theo zone/prefix/workload, không cấp quyền bucket-wide không cần.
4. Encryption, classification, retention và quotas.
5. Lifecycle rule kết hợp cleanup chủ động.
6. Object version-aware deletion nếu storage có versioning.
7. Dọn multipart uploads bị bỏ dở theo method được duyệt.
8. Retry/idempotency để tránh bản tạm nhân đôi.
9. Reconciler cho old/orphan prefixes.
10. Test cross-region replication, function reuse và failed invocation.

### 16.1. Delete marker và object versions

Xóa object key có thể chỉ tạo delete marker nếu versioning đang bật. Những previous versions, snapshots và replicas phải được đánh giá theo method khác; không tự nói “bucket sạch” chỉ vì list current objects trả 0.

### 16.2. Restore và replication

Một bản temp được replicate sang region khác cũng là một copy cần owner. Sau restore, không resume công việc dùng temp export cũ nếu current purpose/authorization đã hết.

## 17. ZIP/TAR, PDF, OCR và nội dung ẩn

File conversion có thể tạo ZIP extraction folders, nested archives, PDF images, thumbnails, OCR text, temporary JSON, form fields, embedded files, HTML preview, malware scanner quarantine và debug output.

### 17.1. Archive bomb và path traversal

Giới hạn compressed/uncompressed size, tổng entries, nesting depth, extraction ratio và timeout; validate entry path và ngăn traversal/symlink escape. Dùng thư viện được duy trì, không extract ra thư mục chia sẻ rộng. Cleanup **mọi descendants**, không chỉ tệp nguồn.

### 17.2. Redaction output không thay cleanup intermediates

PDF cuối đã được redaction không chứng minh ảnh trang raw, text layer hay OCR scratch đã bị xử lý. Phải quản lý cả file đã xuất lẫn working copies. Một black overlay không chắc loại được dữ liệu trong text layer.

### 17.3. Malware scanner là bên xử lý dữ liệu

Scanner có thể tạo staging/quarantine hoặc gửi mẫu sang cloud theo cấu hình. Security và data owner phải xem nơi quét, quyền, purpose, retention và bản copy, không mặc định scanner chỉ dùng RAM.

## 18. Email, print, exports và desktop copies

~~~mermaid
flowchart LR
    A["Approved report request"] --> B["Server-side reduced projection"]
    B --> C["Temporary CSV/PDF render"]
    C --> D{"Destination"}
    D -- "Managed repository" --> E["Controlled export"]
    D -- "Email" --> F["Approved recipient"]
    D -- "Print" --> G["Print spool + secure release"]
    D -- "Download" --> H["Client copy"]
    C --> I["Cleanup local render"]
    E --> J["Downstream lifecycle"]
    F --> J
    G --> J
    H --> J
~~~

### 18.1. Xóa PDF không xóa giấy

Print spooler, Print to PDF, giấy in và máy in có lifecycle riêng. Xóa bản render server không thu hồi bản giấy hoặc file khách hàng đã tải. Cần print DLP, managed destination và phân loại export độc lập.

### 18.2. MIME staging và retry

Thông báo có thể tạo MIME attachment tạm, retry payload và vendor copy. Email cần ở delivery boundary hợp lệ, nhưng không nên có trong general logs/debug archives. Timeout không chứng minh bên nhận chưa nhận.

### 18.3. Browser và thiết bị người dùng

Download folder, browser cache, mobile file provider, offline copy và cloud-sync folder không được dọn bởi backend /tmp cleaner. Nếu user đã download, đây là **recipient/export copy** cần policy riêng.

## 19. AI/RAG: prompt, OCR, chunks và index

~~~mermaid
flowchart TD
    A["Ticket/PDF source"] --> B["OCR/parser"]
    B --> C["Temporary text/chunks"]
    C --> D["Prompt/context copy"]
    C --> E["Search/vector index"]
    D --> F["Approved model endpoint"]
    D --> G["Prompt logs/cache"]
    E --> H["Retriever"]
    I["Source changed/deleted"] --> J["Lineage-based cleanup"]
    J --> C
    J --> D
    J --> E
    J --> G
    J --> H
~~~

### 19.1. Temporary context vẫn có quyền và classification

Một prompt có email vẫn là dữ liệu cá nhân ngay cả khi chỉ tồn vài giây. Prompt “không tiết lộ email” không ngăn provider nhận raw input. Cần minimization trước ingest/context, source ACL, approved model endpoint và output controls.

### 19.2. Bản tạm và data product dài hạn

OCR text có thể tồn trong working directory, còn embeddings/chunks/index là data products phục vụ search dài hạn. Mỗi nơi cần lineage, retention, quyền và deletion; không gắn nhãn TEMP để né quản trị.

### 19.3. Provider retention và request timeout

Xóa local prompt cache không xóa dữ liệu tại provider. Timeout có thể xảy ra sau khi provider nhận request; nếu thiếu bằng chứng phải ghi SUBMISSION_UNKNOWN/PARTIAL. Không tuyên bố “model đã quên dữ liệu” từ một local delete.

## 20. Test/staging, CI artifacts và dữ liệu giả

Bản production có thể vô tình vào unit test outputs, browser screenshots/HAR, test DB dumps, container layers, build caches, CI retained logs và support bundles.

### 20.1. Synthetic data làm mặc định

Dùng email, attachment, token canary, tenant và hồ sơ giả. Không chuyển raw customer exports vào CI hoặc shared chat để debug nếu synthetic fixture đủ tái hiện lỗi.

### 20.2. CI runner kết thúc không có nghĩa artifact biến mất

Logs, test outputs, image layers và cached artifacts có nơi lưu/retention riêng. Cần hạn tải về, quyền, expiry và cleanup. Tệp tạm không nên đi vào image layer dùng chung.

### 20.3. Khi bắt buộc xem dữ liệu thật

Dùng approved restricted environment, scope, người có quyền, audit metadata, expiry, cleanup/hold theo policy. Không upload raw dumps vào issue công khai.

## 21. Vendor, third-party SDK và external copies

OCR, AI, malware scanner, email delivery, PDF conversion hoặc managed print vendor có thể tạo staging, cache, logs, backups, subprocessors.

| Câu hỏi | Cần kiểm tra |
|---|---|
| Purpose | Vendor được làm gì với nội dung? |
| Scope | File, fields, tenant và records nào? |
| Minimization | Có thể gửi bản đã giảm dữ liệu? |
| Temporary storage | Nơi tạo staging, logs, cache? |
| Retention | Khi nào và bằng cách nào xóa? |
| Access | Ai được đọc? |
| Subprocessors | Có bên thứ ba tiếp nhận? |
| Evidence | Job/transfer status và attestation nào? |
| Exceptions | Hold/incident/backup có policy? |
| Contract exit | Khi ngừng hợp đồng, xử lý copies ra sao? |

Một email “đã nhận yêu cầu xóa” chỉ là **ACKNOWLEDGED**, không phải verified deletion. Ghi assurance theo evidence và xử lý UNKNOWN/PARTIAL với owner.

### 21.1. Debug không cần full raw data mặc định

Nếu vendor chỉ cần error code, service version và safe jobRef, gửi các metadata đó thay vì toàn bộ customer PDF/CSV. Nếu thật sự cần raw, phải có scope/approval và retention riêng.

## 22. Kiến trúc: policy, copy registry, cleanup controller và reconciler

Một hệ thống kiểm soát temporary copies cần ba nhóm trách nhiệm:

1. **Policy/governance:** source classification, purpose, owner, retention, hold và recipient.
2. **Runtime lifecycle:** đăng ký intent, allocate, process, finalize, cleanup, lease/retry.
3. **Evidence/reconciliation:** kiểm tra bản thực có trên storage, đối soát registry, xử lý orphan/partial.

~~~mermaid
flowchart TD
    A["Request/job có quyền"] --> B["Policy: source + purpose + classification"]
    B --> C{"Copy thật sự cần?"}
    C -- "Không" --> D["Stream hoặc projection"]
    C -- "Có" --> E["Registry intent + owner + expiry"]
    E --> F["Allocate scoped temp resource"]
    F --> G["Process with limits"]
    G --> H["Validate approved output"]
    H --> I["Cleanup all intermediates"]
    G --> J["Error/timeout/cancel"]
    J --> I
    I --> K["Verify per location"]
    K --> L{"Đủ evidence?"}
    L -- "Có" --> M["CLOSED_FOR_DECLARED_SCOPE"]
    L -- "Không" --> N["PARTIAL/UNKNOWN + owner"]
    N --> O["Janitor + remediation"]
    O --> K
    P["Actual storage scan/lineage"] --> O
~~~

### 22.1. Đăng ký intent trước tạo object

Nếu lưu metadata **sau khi file được tạo**, một process crash ở giữa tạo orphan mà registry không biết. Có thể đăng ký intent/lease trước allocation, cập nhật location sau khi thành công, và reconciler so khớp actual storage với expected objects. Vì metadata và storage có thể khác transaction boundary, cần **recoverable state, outbox hoặc chiến lược đối soát tương đương**.

### 22.2. Lease và heartbeat

Janitor phải phân biệt:

- Job hợp lệ đang dùng artifact.
- Lease hết hạn do crash.
- Job chậm nhưng còn approved processing.
- Job đã finalize nhưng cleanup chưa chạy.
- Retry sử dụng lại artifact có scope.
- File đã promote thành approved durable data product.
- Legal hold yêu cầu chuyển bản sang evidence store.

Không xóa chỉ vì modification time cũ trong khi job còn quyền. Cũng không cho heartbeat kéo dài mãi nếu purpose/approval đã hết.

### 22.3. Bản sao mồ côi và vùng không thể scan

Registry chỉ có thể đối soát các zones được inventory và cấp quyền kiểm tra. Một bucket ngoài registry hoặc máy BYOD không thể tính “đã verified” chỉ vì root scanner không thấy. Ghi **coverage limit** và owner xử lý.

## 23. YAML policy mẫu cho temporary copy

Đây là **schema khái niệm phục vụ bài học**, không phải cấu hình nguyên bản của Spring Boot, Kubernetes, cloud storage hay DLP vendor.

~~~yaml
policy_id: TEMP_COPY_PROTECTION_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Backup và bản sao
topic: Temporary copy
policy_version: 1
state: APPROVED_EXAMPLE

governance:
  lifecycle_owner_ref: team/data-governance
  data_owner_ref: team/booking-business
  technical_owner_ref: team/document-platform
  security_reviewer_ref: team/security
  retention_policy_ref: APPROVED_TEMP_RETENTION_V2
  missing_owner: RESTRICT_AND_ESCALATE

data:
  classification_registry_ref: BOOKING_DATA_LABELS_V3
  purpose_registry_ref: BOOKING_PURPOSES_V2
  require_verified_tenant_and_record_scope: true
  inherit_source_classification: true
  reclassify_derived_data_on_evidence: true
  unknown_data_classification: RESTRICT_AND_REVIEW

creation:
  avoid_copy_when_possible: true
  prefer_bounded_stream_or_projection: true
  require_trusted_workload_identity: true
  require_recoverable_copy_intent: true
  opaque_filenames_only: true
  prohibit_sensitive_values_in_paths: true
  owned_temp_roots_only: true
  quotas_policy_ref: WORKLOAD_TEMP_QUOTAS_V2
  no_public_access: true
  no_unapproved_cross_tenant_access: true

storage:
  approved_zone_ref: MANAGED_TEMP_STORAGE_V2
  encryption_policy_ref: TEMP_ENCRYPTION_V2
  identity_policy_ref: TEMP_SERVICE_LEAST_PRIVILEGE_V2
  backup_inclusion_policy_ref: TEMP_BACKUP_REVIEW_V2
  object_versions_need_explicit_disposal: true

lifecycle:
  expiry_policy_ref: TEMP_COPY_EXPIRY_V2
  normal_cleanup_triggers:
    - JOB_FINALIZED
    - JOB_CANCELED
    - JOB_FAILED_TERMINAL
  cleanup_on_exception: true
  cleanup_on_timeout: true
  cleanup_after_restart: true
  lease_or_heartbeat_required_for_long_jobs: true
  orphan_reconciliation_policy_ref: TEMP_ORPHAN_RECONCILE_V2
  cleanup_failure: PARTIAL_WITH_RETRY_AND_OWNER
  unknown_location: REVIEW_AND_REGISTER

dependencies:
  require_source_lineage: true
  require_derived_copy_registration: true
  supported_copy_kinds:
    - MULTIPART_UPLOAD
    - LOCAL_TEMP_FILE
    - ETL_SCRATCH
    - OBJECT_STAGING
    - PDF_OCR_INTERMEDIATE
    - QUEUE_RETRY_PAYLOAD
    - PRINT_SPOOL
    - AI_PROMPT_CACHE
    - TEST_ARTIFACT
  require_sink_specific_cleanup_method: true

finalization:
  output_requires_new_purpose_and_access_check: true
  recipient_policy_required_for_export: true
  no_implicit_promotion_to_permanent: true
  promoted_asset_requires_owner_and_retention: true

exceptions:
  preservation_requires_authorized_hold: true
  preserve_in_managed_evidence_store: true
  no_indefinite_unreviewed_lease: true
  unknown_hold: RESTRICT_AND_ESCALATE

verification:
  distinguish_delete_request_and_result: true
  per_location_outcomes_required: true
  physical_erase_claim_from_unlink: FORBIDDEN
  vendor_deleted_claim_from_ack: FORBIDDEN
  restore_or_replay_review_required: true
  status_values:
    - ALLOCATED
    - ACTIVE
    - CLEANUP_PENDING
    - CLEANUP_ATTEMPTED
    - CLEANUP_VERIFIED_FOR_SCOPE
    - CLEANUP_PARTIAL
    - UNKNOWN

audit:
  store_raw_payload: false
  store_raw_email_or_token: false
  store_safe_copy_ref_and_job_ref: true
  store_method_and_policy_version: true
  use_safe_error_code: true
  evidence_retention_ref: TEMP_EVIDENCE_RETENTION_V2
  evidence_read_policy_ref: TEMP_EVIDENCE_ACCESS_V2

review_triggers:
  - new_framework_library_sdk
  - new_sensitive_field
  - new_mount_or_temp_zone
  - new_vendor_or_ai_provider
  - backup_or_restore_change
  - storage_versioning_change
  - unexplained_orphan_growth
~~~

### 23.1. YAML không dọn dữ liệu thay application

Cấu hình ghi cleanup_on_exception không thay cho try/finally, cleanup API, janitor và tests. Nếu process bị kill, finally không chạy; policy phải có **lớp reconcile và trạng thái chưa hoàn tất**.

### 23.2. Không có một TTL đúng cho mọi workflow

OCR image, multipart upload, export chờ gửi và retry queue có end triggers khác nhau. Duration phải do purpose, risk, business workflow, contract và retention authority xác định; không tự cho 24 giờ là mặc định hợp lệ.

## 24. SQL: copy registry và cleanup outcome

Một schema PostgreSQL minh họa lưu metadata (không lưu nội dung file):

~~~sql
CREATE TABLE temp_copy_registry (
    copy_ref TEXT PRIMARY KEY,
    job_ref TEXT NOT NULL,
    source_asset_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    purpose_ref TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    storage_location_ref TEXT NOT NULL,
    technical_owner_ref TEXT NOT NULL,
    policy_ref TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    lifecycle_state TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    lease_expires_at TIMESTAMPTZ,
    cleanup_due_at TIMESTAMPTZ,
    last_heartbeat_at TIMESTAMPTZ,
    finalized_output_ref TEXT,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE temp_cleanup_outcomes (
    copy_ref TEXT NOT NULL
        REFERENCES temp_copy_registry(copy_ref),
    attempt_ref TEXT NOT NULL,
    executor_ref TEXT NOT NULL,
    method_ref TEXT NOT NULL,
    execution_state TEXT NOT NULL,
    verification_state TEXT NOT NULL,
    evidence_ref TEXT,
    attempt_at TIMESTAMPTZ NOT NULL,
    verified_at TIMESTAMPTZ,
    PRIMARY KEY (copy_ref, attempt_ref)
);

CREATE TABLE temp_copy_dependencies (
    parent_copy_ref TEXT NOT NULL
        REFERENCES temp_copy_registry(copy_ref),
    derived_copy_ref TEXT NOT NULL
        REFERENCES temp_copy_registry(copy_ref),
    relation_ref TEXT NOT NULL,
    PRIMARY KEY (parent_copy_ref, derived_copy_ref)
);
~~~

Production cần index/constraints, tenant auth/RLS và transaction semantics phù hợp. Registry này không tạo ra quyền đọc raw source chỉ vì caller được xem metadata.

### 24.1. Tìm bản quá hạn

~~~sql
SELECT
    copy_ref,
    job_ref,
    storage_location_ref,
    technical_owner_ref,
    lifecycle_state,
    cleanup_due_at
FROM temp_copy_registry
WHERE cleanup_due_at < CURRENT_TIMESTAMP
  AND lifecycle_state NOT IN ('CLEANUP_VERIFIED_FOR_SCOPE', 'CLOSED')
ORDER BY cleanup_due_at;
~~~

Danh sách này chỉ là **candidate worklist**. Janitor phải recheck lease/hold/owner và current policy trước xóa.

### 24.2. Phân tích các attempts

~~~sql
SELECT
    copy_ref,
    attempt_ref,
    executor_ref,
    method_ref,
    execution_state,
    verification_state,
    attempt_at
FROM temp_cleanup_outcomes
WHERE verification_state <> 'VERIFIED_FOR_SCOPE'
ORDER BY attempt_at DESC;
~~~

Một artifact có thể có nhiều attempts. Dashboard cần current state theo version/sequence tin cậy, không tự lấy attempt cũ làm kết luận mới. Các copy chưa có outcome còn cần left join hoặc reconcile riêng.

### 24.3. Phạm vi SQL không thay storage scan

Registry có thể báo 0 overdue copies khi một PDF library viết vào thư mục khác chưa đăng ký. **Đối soát giữa registry, actual storage và deployment inventory** mới cho thấy coverage có đầy đủ không.

## 25. Java/Spring Boot: file tạm với finally và cleanup tracking

Ví dụ Java sau là **skeleton minh họa**, các interface giả định phải được triển khai thực tế. Nó cho thấy sử dụng server-generated name, managed directory, copy tracking, try-with-resources và cleanup. Không dùng nguyên trạng như một giải pháp đủ chuẩn production.

~~~java
@Service
public final class TemporaryDocumentService {

    private final ManagedTempDirectoryProvider directories;
    private final ApprovedDocumentParser parser;
    private final TemporaryCopyPolicy policy;
    private final TempCopyEvidence audit;

    public TemporaryDocumentService(
            ManagedTempDirectoryProvider directories,
            ApprovedDocumentParser parser,
            TemporaryCopyPolicy policy,
            TempCopyEvidence audit) {
        this.directories = directories;
        this.parser = parser;
        this.policy = policy;
        this.audit = audit;
    }

    @PreAuthorize("hasAuthority('document:process:approved')")
    public SafeSummary process(
            Authentication actor,
            String serverIssuedJobRef,
            MultipartFile upload) throws IOException {

        // Scope phải được kiểm tra bằng nguồn tin cậy:
        // actor, tenant, source, purpose, classification và quotas.
        TempDecision decision =
                policy.requireApprovedJob(actor, serverIssuedJobRef);

        Path managedRoot = directories.requireTrustedRoot(decision);
        audit.registerIntent(serverIssuedJobRef, decision.policyVersion());

        // Không dùng tên file do client cung cấp để tạo path.
        Path temp = Files.createTempFile(managedRoot, "work-", ".bin");

        try {
            audit.recordAllocated(serverIssuedJobRef);
            try (InputStream in = upload.getInputStream();
                 OutputStream out = Files.newOutputStream(
                         temp, StandardOpenOption.TRUNCATE_EXISTING)) {
                // Transfer phải có limit theo policy ở implementation thật.
                in.transferTo(out);
            }

            // Parser cần sandbox, timeout và output allowlist.
            return parser.extractApprovedSummary(temp, decision);

        } finally {
            try {
                Files.deleteIfExists(temp);
                // Chỉ ghi file entry operation; KHÔNG claim physical erase.
                audit.recordPathCleanup(serverIssuedJobRef);
            } catch (IOException cleanupError) {
                // Không log raw path/content hoặc exception message tùy ý.
                audit.recordCleanupFailure(
                        serverIssuedJobRef, "TEMP_DELETE_FAILED");
                // Janitor cần tìm và xử lý orphan trong managed root.
            }
        }
    }
}
~~~

### 25.1. Giới hạn của ví dụ

- Managed root phải được kiểm tra owner, permission và mount, không chỉ là một String path.
- Service phải xác minh identity/tenant/record/purpose từ server; jobRef không tự tạo quyền.
- Files.createTempFile tạo path độc lập nhưng không tự quản mọi copies do parser sinh.
- Multipart stream cần bounded transfer, size/quota và memory limits; in.transferTo không đặt giới hạn mặc định.
- Nếu parser thất bại sau khi tạo ảnh/OCR temp, parser cũng phải dọn các descendants.
- Files.deleteIfExists thành công không chứng minh physical erase hay snapshot deletion.
- finally không chạy khi host crash/killed, cần orphan sweeper.
- Nếu cleanup failure xảy ra, app không được báo tổng workflow fully cleaned.
- Nếu audit method lỗi trong finally, cần cách preserve original failure và reconcile.
- Phải có authorization và output validation trước mọi chia sẻ final output.

### 25.2. Không dùng “deleteOnExit” thay lifecycle controller

Một cơ chế xóa lúc JVM exit có thể không chạy trong mọi hình thức crash, và một service sống lâu giữ file tới tận restart. Cleanup nên diễn ra **ngay khi công việc hoàn tất**, có reconciler độc lập và evidence theo policy.

### 25.3. Những chỗ Framework có thể tạo copy ngoài code

Multipart resolver, servlet container, HTTP proxy, antivirus, PDF parser và tracing agent có thể tạo file riêng. Test cần xác minh **từng tầng**; chính method Java trên chỉ quản lý file mà nó tạo.

## 26. Pseudocode: orphan reconciler và cleanup controller

~~~text
createScopedTemporaryCopy(actor, sourceAsset, purpose, copyKind):
    actor = authenticate(actor)
    source = sourceRegistry.requireAccessible(actor, sourceAsset)
    policy = tempPolicyRegistry.requireCurrent(
        source.classification, purpose, copyKind
    )

    if not policy.allowsCopy:
        return DENY("COPY_UNNECESSARY_OR_OUT_OF_SCOPE")

    job = jobRegistry.createIdempotentScopedJob(
        actor, source.version, source.tenantScope, purpose
    )
    intent = tempRegistry.registerIntent(
        job.ref, policy.zone, policy.expiryTrigger,
        policy.cleanupMethod, policy.version
    )
    copy = managedStorage.allocateWithTrustedIdentity(
        intent, quota = policy.maxSize, permissions = policy.access
    )
    tempRegistry.markAllocated(intent, copy.safeRef)
    return copy.safeRef

finalizeApprovedJob(jobRef):
    job = jobRegistry.requireCurrent(jobRef)
    if not authorization.isStillValid(job):
        return CANCEL_AND_CLEANUP

    output = outputRegistry.requireValidatedOutput(jobRef)
    if not output.isApprovedForPurposeAndDestination:
        return QUARANTINE_AND_CLEANUP

    publishWithIdempotency(output)
    tempRegistry.markCleanupPending(jobRef)
    return cleanupController.executeScopedCleanup(jobRef)

cleanupController.executeScopedCleanup(jobRef):
    copies = tempRegistry.listIntermediatesAndDescendants(jobRef)

    for copy in copies:
        if copy.leaseActive or copy.holdActive:
            markRestrictedAndReview(copy)
            continue

        result = sinkSpecificCleanup(copy)
        evidence = verifySinkSpecificCleanup(copy, result)
        tempRegistry.recordMetadataOnly(copy.safeRef, evidence)

        if not evidence.isSufficientForPolicy:
            retryBoundedlyOrEscalate(copy)

    return aggregateStatusWithoutHidingUnknowns()

orphanReconciler.scanManagedZones():
    for zone in authorizedTempZones:
        actual = zone.listObjectsWithMetadataOnly()
        expected = tempRegistry.getExpectedObjects(zone)

        for orphan in actual.minus(expected):
            doNotPublishOrShare(orphan)
            verifyOwnerScopeHoldAndMethod(orphan)
            if cleanupEligibilityVerified:
                cleanupAndVerify(orphan)
            else:
                quarantineAndEscalate(orphan)

    reportUnknownZonesAndCoverageLimits()
~~~

### 26.1. Không biến janitor thành “xóa mọi thứ trong /tmp”

Một recursive delete thiếu scope có thể phá file của service khác, bản evidence đang hold hoặc temp đang được worker hợp lệ dùng. Cần trusted roots, bounded traversal, lock/lease/version recheck và ngăn symlink escape.

### 26.2. Race conditions

Kiểm tra lease ở thời điểm T rồi xóa ở T+1 có thể đụng worker mới đang dùng artifact. Cần cơ chế atomic state transition/lock hoặc lease token và recheck ngay trước destructive operation.

### 26.3. Bằng chứng cleanup có giới hạn

Một reconciler chỉ quét managed bucket A không thể khẳng định laptop, vendor hay bucket B sạch. Báo cáo phải nêu **verification scope** và chưa xác minh ở đâu.

## 27. Threat model: temporary copies có thể gây rò rỉ thế nào?

| Tình huống | Nguyên nhân | Tác động | Kiểm soát |
|---|---|---|---|
| File upload nằm trong /tmp chung | ACL/owner không rõ | Service khác đọc PII | Managed root, scoped permissions |
| Tên file chứa email | Dùng original filename | Lộ PII qua log/path | Opaque IDs |
| Temp URL đoán được | Sequential names/public access | Truy cập trái quyền | Auth, random refs, private storage |
| Cross-tenant temp listing | Thiếu tenant/job scope | Lộ dữ liệu giữa khách hàng | Verified authorization, isolated prefix |
| Upload lớn làm hết disk | Không có quotas | DoS và partial files | Size limit, quotas, monitoring |
| ZIP extraction ghi ngoài root | Path traversal | Overwrite/expose files | Safe extraction, path validation |
| Archive bomb | Không giới hạn expansion | OOM/disk exhaustion | Resource bounds, sandbox |
| PDF/OCR tạo nhiều descendants | Chỉ xóa source file | PII còn ở images/text | Full lineage cleanup |
| Java finally không chạy | Process crash/node kill | Orphan artifacts | Reconciler/sweeper |
| Worker retry nhân file | Thiếu idempotency | Tăng số bản và chi phí | Scoped job keys/dedup |
| Janitor xóa nhầm | Chỉ dựa vào age/path | Mất dữ liệu nghiệp vụ | Lease/hold/owner recheck |
| Lease vô hạn | Worker treo/gia hạn | Temp sống mãi | Bounded lease, escalation |
| Bucket có versioning | Chỉ xóa current key | Previous versions còn | Version-aware lifecycle |
| Cloud cross-region replica | Chỉ kiểm tra region chính | Copy tồn nơi khác | Replica inventory |
| Redis key hết TTL | Tưởng snapshots đã sạch | Dữ liệu ở backup/persistence | Storage-specific evidence |
| Kafka DLQ giữ raw message | Không có queue owner | Data tồn ngoài mục đích | DLQ retention và purge policy |
| BI staging chưa drop | Pipeline fail trước cleanup | Email nằm trong warehouse | ETL manifest, janitor |
| Crash dump ghi secrets | Debug capture mặc định | Token/PII bị giữ | Safe diagnostics, access, expiry |
| CI trace chứa production file | Test dùng raw data | External artifact leak | Synthetic fixtures, CI retention |
| Print spool không dọn | Job in bị cancel | Bản giấy/file/spool còn | Managed printing lifecycle |
| BYOD download | Chỉ dọn file server | Copy client vẫn còn | Export controls và recipient policy |
| AI prompt cache | Model context copy | Provider nhận raw data | Pre-ingest minimization |
| OCR text chưa xóa | Chunks được đưa vào index | Derived copy còn | Lineage-based deletion |
| Scanner cloud upload | SDK cấu hình ngoài phạm vi | Third-party data transfer | Vendor inventory và DSA |
| Backup chứa temp | Snapshot backup quá rộng | Bản cũ khôi phục lại | Backup exclusion/restore controls |
| Deleted path còn open handle | Process vẫn đọc | Không thật sự inaccessible | Close handles, validate |
| Audit lưu raw filename/body | Evidence tạo bản mới | PII phát tán qua telemetry | Metadata-only logs |
| Cleanup trả 200 nhưng không verify | Status bị phóng đại | Sai báo cáo deletion | Per-sink verification |
| Hold bị janitor bỏ qua | Cleanup bulk | Hủy evidence có nghĩa vụ | Hold registry/policy check |
| Restore chạy lại job cũ | Stale source/purpose | Temp export phát tán lại | Current policy revalidation |

### 27.1. Phân biệt lỗi cấu hình và tấn công có chủ đích

Một orphan file do process crash có thể vô tình; một actor cố mở file tenant khác có thể là truy cập trái phép. Cần đánh giá **hành vi, quyền, bằng chứng và tác động** riêng; không tự gán ý định xấu từ số lượng files bị bỏ quên.

### 27.2. Một bản tạm có thể nhạy cảm hơn output cuối

Output chỉ chứa error code nhưng working copy có full ticket/attachments. Nếu chỉ kiểm tra tài liệu cuối, bỏ qua staging, **đánh giá rủi ro thấp giả tạo**. DLP và data classification phải theo nội dung của từng intermediate.

## 28. Bộ kiểm thử Temporary copy từ unit đến end-to-end

Các tình huống nên dùng dữ liệu synthetic/canary và test destinations. PASS phải có **điểm thực thi được kiểm chứng**, không chỉ thấy checkbox “cleanup enabled”.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| T01 | API xử lý input hợp lệ không cần file copy | Streaming/projection nếu policy cho |
| T02 | Data classification UNKNOWN | Không tự cho phép tạo/share temp tùy tiện |
| T03 | Actor thiếu permission | Deny trước allocation |
| T04 | Actor tenant A dùng source tenant B | Deny và không tạo artifact |
| T05 | Client khai classification=PUBLIC | Server dùng verified label |
| T06 | Client khai purpose không tồn tại | Deny/review |
| T07 | Client chọn temp path tùy ý | Không tin path client |
| T08 | Original filename chứa email | Opaque server path không lộ PII |
| T09 | Filename chứa ../ traversal | Không escape managed root |
| T10 | Symlink trỏ ra ngoài temp root | Không đọc/xóa sai target |
| T11 | Temp root có ACL world-readable | Config/test fail |
| T12 | Service khác cố đọc tenant temp | Deny theo owner/permission |
| T13 | Temp file size vượt quota | Bounded reject và cleanup partial |
| T14 | Tổng nhiều files vượt quota | Ngăn resource exhaustion |
| T15 | Multipart spill-to-disk | File được inventory/cleanup đúng |
| T16 | Reverse proxy buffer request body | Có kiểm soát riêng ở proxy |
| T17 | Validation reject trước controller | Framework/ingress cleanup theo policy |
| T18 | Parser throw exception | finally và descendants cleanup |
| T19 | Process bị kill trước finally | Orphan reconciler tìm và xử lý |
| T20 | Node restart khi job active | Trạng thái UNKNOWN/RECOVERING, không giả COMPLETE |
| T21 | Client cancel upload | Partial files dọn đúng scope |
| T22 | Network timeout sau remote upload | Reconcile actual object; không duplicate |
| T23 | Retry cùng idempotency key | Không nhân artifact ngoài scope |
| T24 | Retry với source version mới | Re-evaluate và không dùng copy cũ |
| T25 | Worker giữ lease hợp lệ | Janitor không xóa nhầm |
| T26 | Lease hết hạn nhưng hold active | Chặn disposal, chuyển workflow hợp lệ |
| T27 | Lease bị gia hạn vô hạn | Alert/escalate |
| T28 | Concurrent janitor và worker | Lock/version check ngăn race |
| T29 | Job finalized nhưng cleanup lỗi | CLEANUP_PARTIAL và retry |
| T30 | Job DONE, temp file còn trên disk | Reconcile phát hiện |
| T31 | Registry báo file nhưng path biến mất | Verify phù hợp, phân biệt method |
| T32 | Object tồn nhưng registry không có | Orphan scan phát hiện |
| T33 | Registry có 0 orphan ở bucket A | Không tuyên bố mọi zone sạch |
| T34 | Temporary file mở handle khi unlink | Method báo đúng giới hạn |
| T35 | Files.deleteIfExists thành công | Không tự ghi PHYSICAL_ERASE_VERIFIED |
| T36 | Temp nằm trên snapshot filesystem | Snapshot/backup được đánh giá |
| T37 | Object delete marker tạo thành công | Previous versions không bị bỏ qua |
| T38 | Object storage có replication | Replica cleanup được kiểm tra |
| T39 | Multipart upload chưa complete | Abort/lifecycle theo policy |
| T40 | Object lock/hold còn hiệu lực | Không cố xóa trái quyền |
| T41 | Temp data trong Redis có TTL | Snapshot/replica limitation ghi rõ |
| T42 | Cache key bị invalidated rồi reloaded từ source cũ | Recontamination guard |
| T43 | Kafka retry chứa email | Queue retention/payload controls |
| T44 | DLQ vượt expiry | Có owner và cleanup |
| T45 | ETL scratch CSV chứa full email | Data minimization test fail nếu chỉ cần count |
| T46 | Staging table bỏ quên khi ETL fail | Worklist/quota/reconcile phát hiện |
| T47 | Warehouse query cache giữ raw rows | Copy inventory cập nhật |
| T48 | ZIP bomb test fixture | Bounded resource/timeout |
| T49 | Archive entry path traversal | Không ghi ngoài root |
| T50 | Nested archive tạo nhiều descendant files | Dọn theo lineage |
| T51 | PDF page images còn sau OCR | Cleanup tất cả intermediates |
| T52 | PDF final redacted nhưng OCR text raw còn | Test fail |
| T53 | PDF overlay chưa true redaction | Output validation fail |
| T54 | Malware scanner cloud retention | Data transfer/contract review |
| T55 | Print canceled nhưng spool job còn | Print lifecycle cleanup |
| T56 | Print to PDF file client đã nhận | Không báo server cleanup thu hồi file |
| T57 | Browser download cache còn | Recipient copy policy độc lập |
| T58 | AI prompt chứa email trên unapproved endpoint | Chặn trước send theo coverage thực |
| T59 | Local prompt cache đã xóa, provider có data | Không báo all copies deleted |
| T60 | RAG chunk/source lineage bị thiếu | UNKNOWN/REVIEW |
| T61 | Vector index còn chunk sau source delete | Reindex/purge và verify |
| T62 | Model request timeout | Không tự kết luận data chưa gửi |
| T63 | CI runner dùng production fixture | Test fail, chuyển synthetic |
| T64 | CI logs có raw request body | Audit minimization test fail |
| T65 | Browser test screenshot lộ PII | Test artifact cleanup/retention |
| T66 | Base image hoặc library đổi temp root | Regression phát hiện |
| T67 | Kubernetes emptyDir mount bị đổi | Runtime coverage review |
| T68 | Container restart nhưng PVC giữ file | Không coi pod deletion là secure erase |
| T69 | Memory-backed temp OOM | Lỗi được xử lý, không dump secrets |
| T70 | Cloud function reuse execution environment | Không lộ temp giữa jobs |
| T71 | Vendor chỉ ACK delete request | Trạng thái ACKNOWLEDGED, chưa VERIFIED |
| T72 | Vendor copy trong subprocessor | Contract/dependency scope cập nhật |
| T73 | Shared signed URL hết hạn | Không coi raw object đã xóa |
| T74 | Restore backup làm tái xuất temp export | Hủy/quarantine trước resume |
| T75 | Backup exclusion sai path | Integration test phát hiện |
| T76 | Temp artifact trở thành approved permanent asset | Ownership/purpose/retention transfer |
| T77 | Purge thử xóa file đang legal hold | Block và chuyển preservation workflow |
| T78 | Approval bị revoke trước finalize | Không publish output |
| T79 | Logs chứa raw path có email | Fail data minimization |
| T80 | Overall job SUCCESS nhưng cleanup PARTIAL | Report trạng thái tách biệt |
| T81 | Test chỉ quét một Linux node | Không nâng PASS toàn cluster |
| T82 | User request deletion nhưng old backup còn | Ghi đúng backup policy/restore limitations |
| T83 | Cleanup evidence thiếu verifier identity | Không gắn VERIFIED vượt assurance |
| T84 | Một copy bị tạo giữa inventory và delete | Reconcile/locking/version check |
| T85 | SDK thêm local cache không review | Discovery trigger và copy owner |
| T86 | Public/static server phục vụ /tmp | Test fail |
| T87 | Quarantine area không có expiry | Alert owner và review |
| T88 | Data export bị gửi nhầm vendor | Incident scope/recipient copy riêng |
| T89 | Managed volume cleanup khi service decommission | Dọn theo verified manifest |
| T90 | Janitor cố recursive delete ngoài scope | Authorization/safety guard chặn |

### 28.1. Các lớp test

**Unit tests** cho policy, expiry, lease, state transition, path validation và idempotency.

**Integration tests** cho HTTP multipart, parser, temp storage, object versions, event queue, cache, cleanup worker, metadata registry và permissions.

**End-to-end tests** từ upload/source → intermediate → output → cleanup/reconcile, quan sát actual storage và downstream theo scope.

**Chaos/recovery tests** cho process kill, node crash, restart, disk full, network timeout, worker retry và restore.

**Governance tests** cho owner, policy, hold, vendor, audit minimization và false claims.

### 28.2. Mẫu evidence kiểm thử

~~~text
TEST_ID: T51
ENVIRONMENT: isolated-ocr-test
INPUT: synthetic-multipage-confidential.pdf
SOURCE_VERSION: test-v3
JOB_REF: job-test-51
EXPECTED: no temporary page images after finalized processing
OBSERVED: temporary image references absent from managed test root
RESULT: PASS_FOR_MANAGED_OCR_TEMP_SCOPE
LIMITATIONS: backup, vendor and production environments not evaluated
~~~

Không gọi PASS_FOR_MANAGED_OCR_TEMP_SCOPE là **toàn bộ dữ liệu production đã secure erase**.

### 28.3. Không dùng dữ liệu thật làm canary

Các fixtures nên chứa giá trị mô phỏng như demo.contact@example.test, tenant-demo, tài liệu PDF được tạo cho test và token không có giá trị. Không upload raw customer data vào CI, test dashboard hay shared incident channel.

## 29. Runbook: sự cố temporary copy bị bỏ quên hoặc lộ dữ liệu

### 29.1. Sự cố A — File upload còn trong thư mục tạm sau lỗi

**Tình huống:** PDF khách hàng chưa được xử lý hoàn chỉnh, nhưng file vẫn tồn trong managed temp root sau một parser exception.

**Containment**

1. Hạn chế quyền đọc và không cho static serving của vùng temp.
2. Ngừng/giới hạn pipeline gây orphan nếu risk yêu cầu.
3. Không upload raw PDF sang issue tracker để minh họa.
4. Giữ metadata của jobRef, source version, owner và temp location.
5. Xác minh còn worker nào đang dùng file.

**Đánh giá**

1. Kiểm tra cause: framework spill, parser descendants, try/finally, process crash.
2. Xác minh có file ngoài managed root không.
3. Xác minh data category/classification và tenant scope.
4. Kiểm tra file đã bị backup/snapshot/log/scan/vendor copy chưa.
5. Xác định actual access hoặc exposure theo bằng chứng, không suy đoán.

**Khắc phục**

1. Xử lý artifact bằng approved method, kiểm tra hold/active lease.
2. Cleanup descendants và staging copies trong declared scope.
3. Chạy verification với identity phù hợp.
4. Đưa cleanup status từ PARTIAL sang VERIFIED_FOR_SCOPE khi đủ.
5. Thêm regression tests và reconciler alert.
6. Security/privacy/legal đánh giá nghĩa vụ theo mức tác động.

### 29.2. Sự cố B — Temp prefix trong object storage chứa dữ liệu nhiều tháng

1. Chặn tạo object mới ngoài managed prefix.
2. Inventory object/version IDs, owners, source lineage và retention.
3. Không xóa bulk theo tuổi trước khi kiểm tra active jobs và holds.
4. Tách files đã promote thành durable assets.
5. Dọn approved orphan cohorts, có dry-run và bounded batches.
6. Kiểm tra previous versions, replication, multipart uploads.
7. Ghi kết quả per-prefix/per-copy với giới hạn.
8. Sửa policy/lifecycle rules và kiểm thử backup/restore.

### 29.3. Sự cố C — Janitor xóa nhầm dữ liệu đang dùng

1. Dừng janitor/cleanup automation bị lỗi.
2. Khoanh vùng scope và tác động nghiệp vụ.
3. Bảo vệ logs/evidence metadata, tránh dump PII.
4. Kiểm tra dữ liệu có thể khôi phục và nghĩa vụ/hold.
5. Thực hiện recovery nếu được phê duyệt.
6. Sửa logic lease/owner/version/path.
7. Thêm concurrency tests, approval cho bulk deletion.
8. Theo dõi dấu hiệu tái diễn.

### 29.4. Sự cố D — AI prompt/log copy đã rời tổ chức

1. Xác định dữ liệu đã gửi tới provider nào, khi nào, qua flow nào.
2. Chặn thêm raw prompt transfer nếu trái policy và có thẩm quyền.
3. Không coi local temp deletion là đã xóa provider copy.
4. Xác minh contract/retention/subprocessors và request IDs.
5. Phối hợp security/privacy/vendor owner đánh giá tác động.
6. Yêu cầu xử lý copy theo thỏa thuận và ghi assurance/limitations.
7. Chuyển sang pre-ingest minimization và approved AI endpoint.
8. Kiểm tra prompt cache, vector index và logging paths.

### 29.5. Sự cố E — Restore làm xuất hiện file export cũ

1. Cách ly restore, không resume export/retry tự động.
2. Đọc job registry và current authorization/purpose/deletion ledger.
3. Phân loại old temp artifacts; hủy/quarantine theo policy.
4. Xác minh các object versions và paths mà restore đưa về.
5. Chặn reimport/replay tạo bản sao mới trái policy.
6. Test bằng dữ liệu canary trước khi mở phục vụ.
7. Lưu audit/approval và closure evidence.
8. Cập nhật DR/runbook và regression tests.

**Nguyên tắc chung:** Không có bằng chứng thì ghi UNKNOWN/PARTIAL. Cleanup một vị trí không chứng minh mọi nguồn, backup, client và vendor copies đã biến mất.

## 30. Case study: bản sao tạm trong hệ thống đặt lịch đa tenant

**Kiến trúc giả định:** Spring Boot, PostgreSQL, Redis, Kafka, S3-compatible object storage, PDF/OCR service, data warehouse, search/AI/RAG, notification vendor và backup/DR.

Nguồn:

~~~text
appointments(
    appointment_id,
    tenant_id,
    status,
    appointment_time,
    contact_email,
    free_text_notes
)

support_tickets(
    ticket_id,
    tenant_id,
    assigned_team,
    description,
    attachment_ref,
    status
)
~~~

### 30.1. Vấn đề ban đầu

- Browser upload PDF chứa email.
- Reverse proxy có body buffering; multipart resolver spill disk.
- Service copy PDF sang /tmp trước OCR.
- OCR sinh ảnh trang, text và JSON, chỉ xóa PDF gốc.
- Worker tạo file ZIP chẩn đoán khi parser lỗi.
- ETL dùng full-table CSV staging chỉ để tính count.
- RAG ingest OCR text rồi lưu chunks/embeddings.
- Cloud temp bucket bật versioning và replication.
- Một phần temp directory bị VM backup.
- Vendor gửi thư nhận retry payload chứa email.
- Team cho rằng cleanup thành công vì main controller trả 200.

### 30.2. Inventory lại theo từng nơi

| Bản sao | Owner kỹ thuật | Mục đích cần giữ | Kiểm soát đề xuất |
|---|---|---|---|
| Proxy body buffer | Platform/network | Nhận request | Streaming/limits/log policy |
| Multipart temp file | API/runtime | Nhận upload | Scoped root/cleanup |
| OCR source staging | Document team | Parse PDF | Job ref, access, bounded TTL |
| OCR page images | Document team | OCR | Descendant inventory/cleanup |
| OCR text/JSON | Document team | Trích thông tin hỗ trợ | Minimize và dọn theo job |
| Diagnostic ZIP | Security/eng | Sự cố cụ thể | Chỉ tạo khi approved, không raw mặc định |
| ETL scratch CSV | Data team | Tổng hợp BI | Thay bằng aggregate projection |
| Search/RAG chunks | AI team | Tìm kiếm đã duyệt | Durable asset với ACL/lineage |
| Temp object versions | Cloud/platform | Upload processing | Version-aware lifecycle |
| Notification retries | Messaging/vendor | Delivery | Queue retention + recipient policy |
| Backup snapshots | Infrastructure | Disaster recovery | Restore safety và scope review |

### 30.3. Thiết kế mới: ưu tiên không tạo copy

1. Xác minh tenant/record/purpose trước khi nhận xử lý.
2. Giới hạn upload size và format, kiểm tra ranh giới proxy/multipart.
3. Nếu OCR cần disk, đăng ký job intent và allocate vào managed zone.
4. Parser ghi descendants dưới job-scoped namespace, có quotas.
5. Tạo **support summary** chỉ có trường được phép.
6. Xóa bản raw/intermediates sau finalization theo policy.
7. Nếu fail/crash, orphan reconciler tìm artifact qua prefix/registry.
8. ETL tạo aggregate từ source được kiểm soát, không xuất raw email CSV.
9. Search/RAG được đăng ký là **data product riêng** khi lưu lâu hơn job.
10. Backup/restore test không tái publish old temp artifacts.
11. Vendor nhận payload tối thiểu, có retention/recipient contract.
12. Evidence cho từng sink giữ trạng thái PARTIAL nếu còn copy không xác minh.

### 30.4. Một ngày vận hành

Một job OCR thành công và đã tạo summary; ứng dụng trả response, nhưng cleanup ảnh trang lỗi do file handle còn mở. Trạng thái:

~~~json
{
  "jobRef": "job-demo-118",
  "sourceRef": "ticket-demo-22",
  "outputState": "FINALIZED",
  "temporaryCopies": [
    {
      "copyRef": "multipart-demo",
      "cleanupState": "VERIFIED_FOR_MANAGED_PATH"
    },
    {
      "copyRef": "ocr-source-demo",
      "cleanupState": "VERIFIED_FOR_MANAGED_PATH"
    },
    {
      "copyRef": "ocr-page-images-demo",
      "cleanupState": "PARTIAL",
      "reasonCode": "OPEN_FILE_HANDLE"
    }
  ],
  "overallCleanupState": "CLEANUP_PARTIAL",
  "nextAction": "RETRY_AFTER_RELEASING_HANDLE"
}
~~~

**OutputState=FINALIZED không có nghĩa overallCleanupState=VERIFIED.** Reconciler cần xử lý tiếp và audit không chứa nội dung ảnh/trang PDF.

### 30.5. Khi source bị xóa sau đó

Xóa support ticket không tự xóa all search chunks, retries, export hoặc backup. Temporary copies còn sống phải được xử lý theo lineage/job, trong khi durable search index và vendor copy có deletion workflows riêng.

## 31. KPI, evidence và trách nhiệm vận hành

| KPI | Điều muốn biết | Cảnh báo diễn giải |
|---|---|---|
| Temporary copy inventory coverage | Có những zones/kinds nào được quản trị | Unknown zones không được coi như zero copies |
| Unnecessary copy creation | Bao nhiêu full copies có thể tránh | Đếm chỉ có ý nghĩa theo workload |
| Temp file age distribution | Có bản giữ lâu hơn nhu cầu không | Active jobs/holds cần phân biệt |
| Cleanup verified-for-scope rate | Số copies đủ evidence | Không đồng nghĩa physical erasure mọi blocks |
| Cleanup partial backlog | Copy còn lỗi/chưa kiểm chứng | Có owner và xử lý không |
| Orphan discovery count | Scanner tìm được bản không registry | Giảm có thể do coverage giảm |
| Temp storage quota breaches | Rủi ro resource exhaustion | Không đo riêng số lần reject |
| Cross-tenant access denials | Kiểm soát isolation | Không tự coi mọi lần là tấn công |
| Retry duplicate copy rate | Mức hiệu quả idempotency | Phân biệt legitimate versions |
| Backup temp inclusion coverage | Snapshot có/không có temp theo policy | Có kiểm thử restore không |
| Object version cleanup coverage | Versions đã xét | Current key delete không đủ |
| Derived-copy lineage completeness | OCR/AI/ETL có references | Unknown descendants là gap |
| Vendor temp copy evidence | Recipient xử lý đến đâu | ACK không phải VERIFIED |
| Restore reappearance incidents | Temp cũ tái xuất hiện | Test nguồn và current policy |
| Audit payload minimization | Log có chứa raw PII/secret | Metrics cũng có retention |
| Safe summary adoption | Không tạo full-data staging | Chất lượng business output |
| Cleanup time after finalization | Độ trễ xử lý có policy | Không dùng làm lý do bỏ hold |
| Janitor over-delete incidents | Có xóa nhầm không | Độ an toàn quan trọng hơn tốc độ |

### 31.1. Trách nhiệm theo hệ thống

| Vai trò | Trách nhiệm |
|---|---|
| Data owner | Purpose, field/data cần trong workflow |
| Lifecycle owner | Inventory và per-copy outcomes, exceptions |
| Application team | API uploads, safe output, finally/cleanup |
| Platform/SRE | Containers, host volumes, quotas, orphan sweeper |
| Data engineering | ETL scratch/warehouse staging |
| Security | Classification, DLP, vendor risk, incident |
| Privacy/legal/records | Retention/hold/obligations theo thẩm quyền |
| AI/Search team | OCR, chunks, embeddings, prompt cache |
| Backup/DR owner | Snapshot inclusion, restore safeguards |
| Vendor owner | Bản copy ngoài tổ chức và evidence |
| QA | Unit/integration/chaos tests và canary |
| Auditor | Xác minh claims và coverage độc lập |

### 31.2. Trigger kiểm tra lại

Mỗi lần thêm SDK/parser, mounted volume, cloud region, AI provider, new field, temp file format, service account, vendor, backup policy hoặc data product mới phải review **nơi tạo bản tạm và cách dọn**. Không coi tài liệu thiết kế ban đầu là coverage vĩnh viễn.

## 32. Sai lầm phổ biến

1. **Cho rằng “temporary” là không cần retention.**
2. **Chỉ xóa file gốc, quên OCR images/text/JSON.**
3. **Tin try/finally sẽ chạy ngay cả khi process bị kill.**
4. **Dùng /tmp chung world-readable cho dữ liệu nhiều tenant.**
5. **Dùng filename do client cung cấp làm path.**
6. **Không xét symlink/path traversal khi cleanup.**
7. **Không có quota cho file upload và archive extraction.**
8. **Không test ZIP bomb hoặc nested archives.**
9. **Cho rằng streaming bảo đảm không có proxy/framework copies.**
10. **Đánh dấu output success = temp cleanup success.**
11. **Không đăng ký intent trước khi tạo object.**
12. **Registry chỉ có happy-path artifacts, bỏ orphan.**
13. **Janitor xóa mọi file quá tuổi mà không xét lease/hold.**
14. **Lease không có upper bound hoặc owner.**
15. **Một cron cleanup có quyền delete toàn bộ mount.**
16. **Không xét file còn open handle khi xóa.**
17. **Gọi unlink là physical secure erase.**
18. **Chỉ list current objects, bỏ old versions/delete markers.**
19. **Bỏ qua replication và backup của temp volumes.**
20. **Tin container/pod bị xóa tức mọi copy đã bị xóa.**
21. **Không test serverless execution-environment reuse.**
22. **ETL dùng raw customer CSV cho aggregate đơn giản.**
23. **Không có retention cho scratch table.**
24. **Log raw payload của parser khi exception.**
25. **Quarantine dữ liệu nhạy cảm rồi không có expiry.**
26. **CI dùng production data mà không có quyền.**
27. **Không kiểm soát screenshots/HAR/test artifacts.**
28. **Gọi cached AI prompt là anonymous data.**
29. **Xóa vector index nhưng không kiểm tra provider logs.**
30. **Gửi full raw file cho vendor chỉ để chẩn đoán.**
31. **Nhầm signed URL hết hạn với object đã xóa.**
32. **Xóa server temp rồi tuyên bố file downloaded đã biến mất.**
33. **Quên print spool và bản giấy.**
34. **Không phân biệt source retention với temp TTL.**
35. **Không biết backup agent có snapshot temp không.**
36. **Restore snapshot cũ rồi resume job không recheck quyền.**
37. **Dùng một TTL cứng cho mọi purpose/format.**
38. **Không có evidence cho cleanup failures.**
39. **Đếm failed jobs nhưng không biết failed temp copies.**
40. **Giữ audit logs vô thời hạn với raw paths/PII.**
41. **Lấy 404 do thiếu quyền làm chứng cứ xóa.**
42. **Không tính background consumers và retry DLQ.**
43. **Cho rằng SHA-256 filename làm dữ liệu vô danh.**
44. **Bỏ qua legal hold hoặc evidence preservation.**
45. **Không cập nhật copy inventory khi thêm framework/SDK.**
46. **Không có owner cho temp zone cũ khi decommission service.**
47. **Chỉ test một node rồi khẳng định toàn cluster được bảo vệ.**
48. **Cho rằng encryption là thay thế được deletion.**
49. **Gọi vendor ACK là verified erase.**
50. **Giấu trạng thái UNKNOWN/PARTIAL để dashboard xanh.**

## 33. Bài tập thực hành: kiểm soát Temporary copies

**Đề bài:** Một nền tảng Spring Boot đa tenant nhận PDF hỗ trợ, dùng OCR, BI, Redis, message broker, object storage, AI/RAG, email vendor và backup. Hiện tất cả services dùng thư mục temp mặc định, app chỉ dọn file upload gốc, một số ZIP diagnostics chứa email và một backup đã lưu temp staging.

### Nhiệm vụ 1 — Inventory

Vẽ data map từ browser/proxy/multipart qua OCR/images/text/JSON, BI, search, vendor và backup. Xác định owner, purpose, classification và location cho từng copy.

### Nhiệm vụ 2 — Phân biệt các loại bản

Lập bảng source/replica/backup/cache/temp/derived/export. Nêu vì sao xóa /tmp không xóa recipient file hoặc permanent search index.

### Nhiệm vụ 3 — Data minimization

Thiết kế workflow chỉ trích error code và service version cho vendor thay vì gửi full ticket/attachment. Nêu điểm dùng projection trước tạo temp.

### Nhiệm vụ 4 — Java/Spring Boot

Viết ví dụ Files.createTempFile trong managed root, server-generated filename, streaming có size limit, try-with-resources, try/finally và metadata-only cleanup audit; chỉ rõ vì sao process crash đòi reconciler.

### Nhiệm vụ 5 — Orphan controller

Thiết kế registry intent → allocation → lease → finalize → cleanup → verification. Nêu xử lý race, retries, holds và unknown owner.

### Nhiệm vụ 6 — Kubernetes/cloud

So sánh writable layer, emptyDir, PVC, object staging và temp RAM; đề xuất controls khi pod bị xóa hoặc cloud function tái sử dụng môi trường.

### Nhiệm vụ 7 — Object versions

Bucket có versioning và snapshots. Viết checklist xử lý temp key, versions, multipart uploads, replicas và bằng chứng, không tuyên bố mọi block đã secure erased.

### Nhiệm vụ 8 — ETL/analytics

Viết SQL hoặc pseudocode để tạo monthly count mà không xuất contact email ra scratch file. Xác định retention cho bảng staging vẫn cần.

### Nhiệm vụ 9 — PDF/ZIP

Thiết kế parser sandbox với entry count, depth, quota, path safety, timeout, true PDF redaction và cleanup tất cả OCR descendants.

### Nhiệm vụ 10 — AI/RAG

Định nghĩa temporary OCR/prompt context và durable vector index. Tạo lineage/delete flow khi source hết purpose, phân biệt local cleanup và provider-side data.

### Nhiệm vụ 11 — Backup/restore

Tạo test phục hồi snapshot chứa temp export cũ: cách cách ly, kiểm tra current authorization/deletion ledger, hủy/quarantine và chỉ resume job được phép.

### Nhiệm vụ 12 — Vendor

Mô tả data schedule, temp retention, subprocessor, attestation và xử lý khi vendor chỉ ACK request chứ chưa có evidence.

### Nhiệm vụ 13 — Negative tests

Chọn ít nhất 20 cases từ bảng test, bắt buộc gồm cross-tenant, process kill, failed parser, symlink escape, archive bomb, versioning, CI artifact, provider timeout, stale lease và orphan discovery.

### Nhiệm vụ 14 — Incident

Một PDF khách hàng vẫn còn ở temp staging sau khi job báo SUCCESS và file đã vào backup. Viết runbook containment, impact assessment, authorized cleanup, backup safeguards, evidence và regression.

### Nhiệm vụ 15 — KPI

Đề xuất cách đo unnecessary copy reduction, orphan backlog, verified-for-scope cleanup, restore reappearance, unknown zones, janitor over-delete và DLP audit minimization.

### Gợi ý hướng giải

- **Không tạo bản sao** là lớp giảm thiểu đầu tiên.
- Tạo bản cần có **purpose, owner, scope, ACL, expiry và cleanup**.
- File đã xóa path không chứng minh secure physical erasure.
- finally xử lý nhiều lỗi trong code nhưng **không thay crash reconciler**.
- Một output đã finalize không làm intermediates biến mất.
- Versioning, snapshots và vendor/client copies cần lifecycle riêng.
- **PARTIAL/UNKNOWN có thể là trạng thái đúng** khi evidence chưa đầy đủ.

## 34. Checklist nghiệm thu Temporary copy

- [ ] Các temporary copy zones và owner được inventory.
- [ ] Source, purpose, tenant/record scope và classification được xác minh.
- [ ] Không tạo full copy khi streaming/field projection đủ.
- [ ] Managed root/prefix được cấu hình và bảo vệ bằng least privilege.
- [ ] Filename/path không chứa email hoặc identifiers nhạy cảm.
- [ ] Client không được tự chọn path để đọc/xóa.
- [ ] Có path traversal/symlink safety.
- [ ] Có quota, size/file count limit, timeouts và backpressure.
- [ ] Có định nghĩa expiry/end trigger theo purpose thực.
- [ ] Không dùng một TTL cứng không được phê duyệt cho mọi dữ liệu.
- [ ] Có job-scoped copy registry/intent để phát hiện orphan.
- [ ] Có lineage của OCR/images/preview/chunks và các descendants.
- [ ] Có cleanup ở success, error, timeout, cancel và retry.
- [ ] Process crash/node restart được xử lý bằng reconciler.
- [ ] Lease/heartbeat và hold được kiểm tra trước janitor.
- [ ] Janitor chỉ thao tác trên managed, approved scope.
- [ ] Cleanup action có per-location evidence và status.
- [ ] Không coi unlink/TTL/HTTP 200 là physical erasure toàn bộ.
- [ ] Cloud object versions/replication/multipart được đánh giá.
- [ ] Containers/mounts/volumes có coverage tests.
- [ ] Serverless environment reuse đã được đánh giá nếu dùng.
- [ ] Multipart/proxy buffers có policy.
- [ ] ZIP/PDF/OCR libraries được sandbox và kiểm tra temp outputs.
- [ ] ETL scratch không tự chứa trường liên hệ không cần thiết.
- [ ] Print spool, MIME staging và downloads có lifecycle phù hợp.
- [ ] AI prompt cache và vector index phân biệt temp/durable.
- [ ] Provider/vendor retention và copies có thỏa thuận/evidence.
- [ ] CI/test dùng synthetic fixtures khi khả thi.
- [ ] Test screenshots, HAR, build/cache artifacts được dọn theo policy.
- [ ] Backup/snapshot inclusion đã được review.
- [ ] Restore không tự publish temp artifacts cũ.
- [ ] Audit không dump raw PII, tokens, filenames nhạy cảm.
- [ ] Temporary copy chuyển thành durable asset phải có owner/retention.
- [ ] Active hold/incident preservation đi qua workflow có thẩm quyền.
- [ ] UNKNOWN/PARTIAL luôn có owner, nguyên nhân và next action.
- [ ] KPI không chỉ đo số file đã xóa mà còn đo bản không cần tạo.
- [ ] Thay SDK, OS, mount, parser, vendor hoặc data category kích hoạt review.
- [ ] Có integration/chaos/E2E tests đúng các zones trong production scope.
- [ ] Chưa kiểm chứng vùng nào thì không tuyên bố mọi copies đã xử lý.
- [ ] QA chuyên môn và các nghĩa vụ pháp lý/contract cụ thể được kiểm tra ở bước review riêng.

**Ghi nhớ:** *Temporary copy* là bản sao được tạo **cho một công đoạn xử lý có phạm vi và thời hạn**, không phải nơi có thể giữ dữ liệu vô hạn vì tên file có chữ tmp. Cách bảo vệ tốt nhất là **tránh tạo bản sao không cần**, sau đó áp **classification, purpose, tenant/record scope, least privilege, giới hạn size/TTL, controlled cleanup và orphan reconciliation** cho những bản bắt buộc. Java finally, object delete hay container restart chỉ giải quyết một phần; **PDF/OCR, ETL, cache, AI/RAG, logs, prints, vendors, snapshots và backup** đều có thể giữ dữ liệu dẫn xuất. Một thiết kế đạt yêu cầu phải **phân biệt output thành công với temp cleanup verified**, báo đúng **PARTIAL/UNKNOWN** khi chưa có chứng cứ và luôn quản trị cả bản sao được tạo ra do lỗi, retry hoặc restore.
