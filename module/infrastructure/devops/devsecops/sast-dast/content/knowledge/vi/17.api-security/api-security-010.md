# Kiểm thử upload, xử lý bất đồng bộ và trạng thái tác vụ

## 1. Vì sao upload không chỉ là một request HTTP?

Một API nhận tệp có thể trả `202 Accepted` rất nhanh nhưng quá trình thực sự vẫn đang tiếp diễn: dịch vụ lưu tệp tạm, phát một công việc vào hàng đợi, worker kiểm tra loại nội dung, quét mã độc, giải nén hoặc phân tích tài liệu, tạo dữ liệu kết quả rồi mới cho người dùng truy cập. Trong khoảng thời gian đó, hệ thống có thể bị lỗi, retry, hủy tác vụ, thay đổi quyền hoặc xử lý cùng tệp hai lần.

Do vậy, việc **HTTP upload trả thành công** chưa chứng minh tệp an toàn, tác vụ đã hoàn thành, kết quả thuộc đúng người dùng hoặc trạng thái cuối nhất quán. Một báo cáo DAST chỉ nhìn thấy request/response ban đầu thường không quan sát được toàn bộ queue, object storage, worker hay trạng thái cơ sở dữ liệu.

Bài **“Kiểm thử upload, xử lý bất đồng bộ và trạng thái tác vụ”** thuộc chương **Bảo mật API** của module `DEVSECOPS_SAST_DAST`. Nội dung giúp lựa chọn **SAST** bằng Semgrep/CodeQL để rà đường dữ liệu trong mã nguồn, **DAST** với OWASP ZAP để kiểm thử ứng dụng đang chạy, và bổ sung API/integration test để xác minh tác vụ bất đồng bộ, phân quyền và hậu điều kiện. Mục tiêu là phát hiện rủi ro thật, phân biệt cảnh báo sai và xây dựng các phép kiểm tra đáng tin trong CI/CD.

### Sau bài này, bạn có thể

1. Phân tích các ranh giới tin cậy của upload multipart, tải trực tiếp lên object storage và các bước xử lý nền.
2. Thiết kế kiểm soát kích thước, tên tệp, loại nội dung, lưu trữ cách ly, scanning và công bố kết quả.
3. Đọc trạng thái tác vụ `STAGED → QUEUED → SCANNING → PROCESSING → COMPLETED/FAILED` và nhận diện chuyển trạng thái không hợp lệ.
4. Kiểm thử quyền theo **chủ sở hữu, tenant, loại hành động và trạng thái**, không chỉ ở endpoint nhận tệp.
5. Xác minh retry, idempotency, cancel, timeout và các lỗi cạnh tranh trong hệ thống có queue/worker.
6. Viết test Java/Spring, xây ma trận API/DAST và triage các finding của Semgrep, CodeQL, ZAP.
7. Đưa test upload và async workflow vào CI/CD theo bằng chứng, không lấy số alert hoặc HTTP `202` làm chứng nhận an toàn.

## 2. Mô hình hệ thống: từ client đến kết quả cuối

Ví dụ nền tảng học tập cho học viên nộp tệp bài tập và yêu cầu worker kiểm tra định dạng trước khi gửi cho giảng viên:

```mermaid
flowchart TD
    U["Học viên / client<br/>đã xác thực"] --> A["POST /api/uploads<br/>multipart hoặc khởi tạo upload"]
    A --> V["Kiểm tra authz,<br/>quota, giới hạn request"]
    V --> Q["Kho riêng cách ly<br/>quarantine / staging"]
    Q --> M["Metadata + trạng thái tác vụ<br/>DB và outbox"]
    M --> B["Queue / event broker"]
    B --> W["Worker kiểm tra loại nội dung,<br/>scanner, parser sandbox"]
    W --> D{"Kết quả kiểm tra?"}
    D -->|"Hợp lệ"| R["Kho kết quả riêng<br/>AVAILABLE sau policy"]
    D -->|"Từ chối"| E["REJECTED / không công bố"]
    D -->|"Lỗi kỹ thuật"| F["FAILED / retry có kiểm soát"]
    U --> S["GET /api/uploads/{id}<br/>đọc trạng thái đúng chủ"]
    S --> M
    U --> G["GET /api/files/{id}<br/>tải khi đã được phép"]
    G --> R
```

**Ranh giới tin cậy** không dừng ở HTTPS. Những thành phần cần xem xét gồm:

| Thành phần | Dữ liệu không tin cậy đi vào | Rủi ro chính | Kiểm soát trọng tâm |
| --- | --- | --- | --- |
| Client và API gateway | Credential, header, kích thước, multipart body | Giả mạo danh tính, vượt quota, tải lớn | Authn, rate limit, byte limit, timeout |
| Controller | Tên tệp, loại MIME do client khai, ID tài nguyên | Tin metadata, bind nhầm owner/tenant | DTO/schema, nguồn danh tính đáng tin |
| Kho tệp tạm | Bytes tệp, đường dẫn object | Tệp nguy hiểm được phục vụ sớm, ghi đè | Key ngẫu nhiên, private storage, quarantine |
| Queue và outbox | Job ID, object key, metadata | Job trùng, mất job, event giả | Phân quyền producer, schema, idempotency |
| Worker | Tệp ngoài tin cậy, file nén, tài liệu/phương tiện | Parser bug, tài nguyên cạn, xử lý sai loại | Sandbox, giới hạn CPU/RAM/time, validation, scanning |
| DB trạng thái | Chủ sở hữu, tenant, trạng thái, phiên bản | Trạng thái giả, race, lộ cross-tenant | Atomic transition, scoped query, audit |
| API status/download | Job ID, file ID, session | BOLA/IDOR, đọc tệp chưa duyệt | Kiểm quyền mỗi lần truy cập, trạng thái terminal |
| Callback/webhook | URL, event ID, chữ ký | SSRF, replay, mất xác minh nguồn | Allowlist host, signature, replay window, egress policy |

Không phải hệ thống nào cũng dùng tất cả thành phần. Một API chỉ nhận file nhỏ đồng bộ có threat model đơn giản hơn; tuy nhiên **tệp đã được ghi** và **tệp được công bố là an toàn** vẫn là hai sự kiện cần phân biệt.

## 3. Kiểm kê các kiểu upload trước khi kiểm thử

### 3.1. Multipart upload qua ứng dụng

```http
POST /api/uploads HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-A-test-token>
Content-Type: multipart/form-data; boundary=example-boundary

--example-boundary
Content-Disposition: form-data; name="file"; filename="exercise.pdf"
Content-Type: application/pdf

<bytes-of-harmless-test-pdf>
--example-boundary--
```

Ở đây `filename` và `Content-Type` của từng phần multipart là **thông tin do client cung cấp**, không phải bằng chứng tệp thực sự là PDF. Backend có thể đọc `MultipartFile.getOriginalFilename()` và `getContentType()` để cung cấp metadata, nhưng không được xem chúng là nguồn đáng tin khi quyết định đường dẫn lưu hoặc cho phép xử lý.

### 3.2. Upload trực tiếp đến object storage

Một mô hình khác:

1. Client gọi `POST /api/uploads/init` để xin một **upload session** sau khi xác thực và kiểm tra quyền/quota.
2. API cấp thông tin tải tệp tạm có thời hạn, ví dụ pre-signed PUT URL hoặc POST policy tới object storage.
3. Client gửi bytes tới storage **không đi qua ứng dụng**.
4. Client gọi `POST /api/uploads/{id}/complete` hoặc backend nhận object event.
5. Backend **tự kiểm tra object thực tế**, sau đó mới đưa job vào queue và cuối cùng công bố.

Đường truyền không qua Controller giúp giảm tải ứng dụng, nhưng cũng có nghĩa giới hạn `spring.servlet.multipart.*` **không bảo vệ bytes được gửi trực tiếp đến storage**. Cần policy storage, kiểm tra size/hash/object metadata sau upload, không cấp object key do client tự chọn ngoài namespace được phép.

### 3.3. Multipart, resumable, chunked và import theo URL

| Kiểu | Đặc điểm | Cần kiểm thử thêm |
| --- | --- | --- |
| Multipart qua app | Một request chứa file và fields | Parser multipart, size, fields trùng, timeout, temp-file cleanup |
| Direct-to-storage | Client dùng URL/credential có hạn | TTL, scope object, finalize, scan trước publish, quyền đọc |
| Resumable/chunked | Các phần upload nhiều lần, có thể đảo thứ tự | Offset, part ID, tổng dung lượng, chunk mismatch, complete một lần |
| Upload nhiều tệp | Một request chứa danh sách file | Giới hạn số tệp/tổng bytes, xử lý lỗi từng file, atomicity nghiệp vụ |
| Import từ remote URL | Server tự tải tệp từ URL do user cung cấp | SSRF/egress/redirect/DNS rebinding; ưu tiên tắt nếu không cần |
| Webhook tạo job | Bên ngoài thông báo đã có object | Xác minh chữ ký, event ownership, chống replay và giả mạo |

**Không tự thử SSRF hay quét host nội bộ của hệ thống không được phép.** Nếu cần xác minh chức năng import từ URL, dùng server giả lập do nhóm kiểm soát và test chính sách egress/redirect trong môi trường cô lập.

## 4. Các rủi ro upload theo từng bước

### 4.1. Tên tệp và đường dẫn lưu

Tên tệp gốc có thể chứa dấu phân cách thư mục, ký tự điều khiển, Unicode gây nhầm lẫn, phần mở rộng kép hoặc đường dẫn từ môi trường khác. Những tình huống đó là dữ liệu **không đáng tin**, ngay cả khi client là người dùng đã đăng nhập.

**Anti-pattern minh họa (không triển khai):**

```java
Path target = Paths.get(uploadDirectory,
                        file.getOriginalFilename());
Files.copy(file.getInputStream(), target);
```

Nếu dùng tên tệp client như thành phần đường dẫn lưu, ứng dụng phải gánh rủi ro **path traversal**, ghi đè, tên trùng và khác biệt chuẩn hóa. Việc chỉ xóa chuỗi `../` bằng replace đơn giản không đảm bảo an toàn qua mọi hệ điều hành/encoding.

**Phương án ưu tiên:**

```java
String objectKey = "quarantine/" + UUID.randomUUID();
// PrivateObjectStore chịu trách nhiệm lưu bytes vào đúng vùng cách ly.
privateStore.put(objectKey, file.getInputStream(), file.getSize());

// Original filename chỉ là metadata để hiển thị sau khi xử lý phù hợp.
String displayName = normalizeDisplayName(file.getOriginalFilename());
```

Đoạn code minh họa yêu cầu `privateStore`, `normalizeDisplayName` và chính sách giới hạn stream do dự án triển khai. Tên hiển thị đã chuẩn hóa **không được dùng làm khóa bảo mật hoặc đường dẫn lưu**. Key thực tế nên do server sinh, gắn namespace của tenant hoặc ID hợp lệ do server quyết định, và tránh phân phát trực tiếp URL public trước khi kiểm duyệt.

### 4.2. Extension, Content-Type và chữ ký tệp

| Tín hiệu | Nguồn | Có thể dùng để làm gì? | Không chứng minh điều gì? |
| --- | --- | --- | --- |
| Extension `.pdf` | Tên file client | Chọn loại được phép theo hợp đồng | File chắc chắn là PDF |
| `Content-Type: application/pdf` | Client gửi trong multipart | Hỗ trợ giao thức và UI | Bytes đúng định dạng, không nguy hiểm |
| Magic bytes / signature | Kiểm tra nội dung thực | Phát hiện khác biệt kiểu tệp rõ ràng | Mọi file khớp signature đều an toàn |
| File parser có kiểm soát | Thư viện đọc định dạng | Kiểm tra cấu trúc và xử lý nội dung cần thiết | Parser không có lỗ hổng hoặc không tốn tài nguyên |
| Antivirus/CDR | Công cụ chuyên dụng theo loại file | Tăng khả năng phát hiện/loại bỏ nội dung rủi ro | 100% file vô hại; scan âm tính vẫn có giới hạn |

**Chính sách phòng vệ nhiều lớp:** allowlist loại cần thiết, giới hạn bytes và số lượng, kiểm tra MIME/signature ở server, dùng parser/sandbox phù hợp, quét nội dung nếu chính sách yêu cầu, chỉ công bố **sau** khi các điều kiện hoàn tất. Không xem phép kiểm tra magic bytes là lớp bảo vệ duy nhất.

### 4.3. Tài nguyên và tệp nén

Các trường hợp không được bỏ qua:

- File vượt giới hạn kích thước request và giới hạn **sau giải nén**.
- Số phần multipart/chunk quá lớn so với chính sách.
- Tệp nén chứa nhiều file hoặc tỷ lệ giải nén lớn, gây **archive/decompression bomb**.
- Entry trong archive chứa đường dẫn hoặc liên kết làm file bị ghi ra ngoài thư mục dự kiến (**Zip Slip**).
- Ảnh/tài liệu có kích thước khai báo không tương xứng với tài nguyên giải mã.
- Worker bị treo, parser tốn CPU/RAM hoặc job không có deadline.

Đặt giới hạn **compressed size, expanded size, số entry, độ sâu lồng, tổng pixel hoặc số trang khi phù hợp**, cộng với CPU/RAM/time budget của worker. Test bằng fixture **nhỏ, vô hại và được tạo có kiểm soát**; không cần dựng file phá hoại hoặc đưa mẫu mã độc thật lên production.

### 4.4. Sau upload: lưu trữ và phục vụ tệp

Một tệp HTML/SVG hoặc nội dung có thể thực thi script không nên được phục vụ **inline dưới origin xác thực chính** chỉ vì hệ thống đã lưu thành công. Khi cho tải:

- Áp **authorization theo file ID và owner/tenant** trước khi tạo URL tải.
- Ưu tiên private storage; chỉ tạo signed download URL ngắn hạn sau kiểm tra quyền.
- Cấu hình `Content-Disposition: attachment` khi nội dung không cần render inline, tên tải về phải escape/encode đúng.
- Đặt `X-Content-Type-Options: nosniff` và Content-Type phù hợp, tránh để trình duyệt đoán kiểu nguy hiểm.
- Với nội dung cần hiển thị, cân nhắc domain cô lập không mang session cookie của ứng dụng chính và sandbox phù hợp.
- Áp cache header tương ứng độ nhạy; không lưu dữ liệu riêng ở cache dùng chung.
- Không cho tải object ở `QUARANTINED/STAGED/SCANNING` chỉ vì người dùng biết storage key.

**Bảo vệ upload không kết thúc tại byte validation**: đường download, preview, export và retention policy đều là phần của cùng bề mặt API.

## 5. State machine: định nghĩa tác vụ được phép chuyển thế nào

Một quy trình upload bất đồng bộ thường có nhiều trạng thái hơn `pending` và `done`. Ví dụ:

```mermaid
stateDiagram-v2
    [*] --> CREATED: Khởi tạo upload
    CREATED --> RECEIVING: Nhận bytes
    RECEIVING --> STAGED: Tệp đã lưu cách ly
    STAGED --> QUEUED: Outbox/event được phát
    QUEUED --> SCANNING: Worker nhận công việc
    SCANNING --> REJECTED: Không đạt chính sách file
    SCANNING --> PROCESSING: Được phép xử lý
    PROCESSING --> COMPLETED: Lưu kết quả, cập nhật trạng thái
    SCANNING --> RETRY_WAIT: Lỗi tạm
    PROCESSING --> RETRY_WAIT: Lỗi tạm
    RETRY_WAIT --> QUEUED: Retry được phép
    RETRY_WAIT --> FAILED: Hết ngân sách retry
    CREATED --> EXPIRED: Không upload đúng hạn
    STAGED --> CANCEL_REQUESTED: Người dùng hủy
    QUEUED --> CANCEL_REQUESTED: Người dùng hủy
    PROCESSING --> CANCEL_REQUESTED: Nếu hỗ trợ hủy
    CANCEL_REQUESTED --> CANCELED: Hủy có hiệu lực
    COMPLETED --> [*]
    REJECTED --> [*]
    FAILED --> [*]
    CANCELED --> [*]
    EXPIRED --> [*]
```

Đây là **state machine minh họa**. Một ứng dụng khác có thể gộp `CREATED/RECEIVING` hoặc dùng `VALIDATING` thay `SCANNING`. Điều quan trọng là **có hợp đồng rõ cho mỗi trạng thái và chuyển trạng thái**, không phải tên enum.

### 5.1. Phân biệt trạng thái tạm và terminal

| Trạng thái | Ý nghĩa | Có cho tải kết quả? | Có thể chuyển tiếp? |
| --- | --- | --- | --- |
| `CREATED` / `RECEIVING` | Đang chuẩn bị hoặc truyền bytes | Không | Có |
| `STAGED` | Bytes đã nằm trong kho cách ly, chưa an toàn | Không | Có |
| `QUEUED` | Có công việc chờ thực thi theo cơ chế queue/outbox | Không | Có |
| `SCANNING` | Đang kiểm tra loại file/chính sách | Không | Có |
| `PROCESSING` | Xử lý định dạng, tạo bản xem trước hoặc trích dữ liệu | Không | Có |
| `RETRY_WAIT` | Đang chờ retry trong ngân sách | Không | Có |
| `CANCEL_REQUESTED` | Hệ thống nhận yêu cầu hủy nhưng chưa kết luận | Không theo chính sách ví dụ | Có |
| `COMPLETED` | Có kết quả đáp ứng các điều kiện công bố | Có, **nếu vẫn đủ quyền** | Terminal theo hợp đồng |
| `REJECTED` | File không đạt chính sách | Không | Terminal |
| `FAILED` | Lỗi sau khi không thể/không nên retry thêm | Không | Terminal |
| `CANCELED` | Hủy đã có hiệu lực | Không | Terminal |
| `EXPIRED` | Quá thời hạn hoàn tất upload/job | Không | Terminal |

**Invariant quan trọng:** `COMPLETED` phải có nghĩa **artifact cuối đã được lưu và có thể phục vụ theo chính sách**, không phải chỉ “worker đã bắt đầu làm”. Bất kỳ endpoint nào trả URL tệp trước `COMPLETED` phải có lý do riêng (ví dụ download tạm cho admin kiểm duyệt) và authorization chặt tương ứng.

### 5.2. Những chuyển trạng thái bất hợp lệ

- `REJECTED → COMPLETED` chỉ vì một event retry cũ đến muộn.
- `CANCELED → PROCESSING` vì worker không kiểm tra cờ hủy.
- `FAILED → COMPLETED` do callback từ job cũ ghi đè trạng thái terminal.
- `COMPLETED` khi chưa tồn tại tệp kết quả hoặc scanner chưa có verdict.
- Hai worker cùng nhận một job và cả hai tạo artifact/sự kiện trùng.
- Job thay `ownerId`/`tenantId` thông qua request cập nhật status.

Cần **kiểm tra transition ở phía server** bằng transaction, optimistic locking/version, conditional update hoặc các cơ chế nhất quán phù hợp hạ tầng. Không giao trách nhiệm quyết định state cho client chỉ vì client gửi `status=COMPLETED`.

## 6. HTTP API contract: 202 không phải “xử lý thành công”

### 6.1. Phân biệt HTTP status và job status

| HTTP status | Tình huống hợp lý | Không được suy ra |
| --- | --- | --- |
| `201 Created` | Đã tạo tài nguyên và có URI tương ứng | Mọi xử lý nền của tệp đã hoàn tất |
| `202 Accepted` | Đã tiếp nhận yêu cầu để xử lý bất đồng bộ | Worker chắc chắn sẽ hoàn thành thành công |
| `200 OK` | Đọc trạng thái hoặc kết quả thành công | Trạng thái job nhất thiết `COMPLETED` |
| `400 Bad Request` | Multipart hoặc metadata sai hợp đồng | Mọi trường hợp quá size đều dùng 400 |
| `401 Unauthorized` | Thiếu hoặc không có xác thực hợp lệ | Đối tượng không tồn tại |
| `403 Forbidden` | Không được phép thực hiện hành động | Chắc chắn không có side effect nếu xử lý sai |
| `404 Not Found` | Không tồn tại hoặc cố tình che tài nguyên trái quyền | Không có job nào trong DB |
| `409 Conflict` | State transition/idempotency key mâu thuẫn | Worker không thể lỗi ở bước khác |
| `413 Content Too Large` | Request vượt giới hạn kích thước | Size được kiểm tra đầy đủ ở từng lớp |
| `415 Unsupported Media Type` | Loại media request không được hỗ trợ | File bytes thực tế đã được kiểm duyệt |
| `422 Unprocessable Content` | Request hợp lệ về cú pháp nhưng không xử lý được theo một contract | Mọi file bị scanner từ chối phải trả 422 ở request ban đầu |
| `429 Too Many Requests` | Vượt ngưỡng rate-limit | Tự đảm bảo quota lưu trữ và worker |
| `503 Service Unavailable` | Dịch vụ tạm không sẵn sàng | Job chắc chắn đã vào queue |

Các mã trên là **ví dụ áp dụng theo hợp đồng API**, không phải bảng quy đổi cứng. Với upload được tiếp nhận rồi bị từ chối ở worker, HTTP request ban đầu có thể đã trả `202` hợp lệ; kết quả cuối cần phản ánh bằng **job status `REJECTED`** hoặc một cơ chế thông báo được thiết kế rõ ràng.

### 6.2. Ví dụ tạo job

```http
POST /api/uploads HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <test-token>
Content-Type: multipart/form-data; boundary=example-boundary

--example-boundary
Content-Disposition: form-data; name="file"; filename="lesson-notes.pdf"
Content-Type: application/pdf

<harmless-test-file-bytes>
--example-boundary--
```

Phản hồi minh họa:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/uploads/job-501
Retry-After: 3

{"jobId":"job-501","state":"STAGED","resultUrl":null}
```

`202` thông báo đã **tiếp nhận**, `Location` gợi ý endpoint đọc trạng thái theo thiết kế của API, còn `Retry-After` cung cấp gợi ý chờ trước khi hỏi lại; **không bảo đảm job sẽ thành công**. Với backend chưa durably stage tệp hoặc chưa ghi metadata/outbox, không nên trả “accepted” rồi âm thầm mất job. Cần định nghĩa rõ mức cam kết mà ứng dụng đưa ra khi đáp ứng request.

### 6.3. Đọc trạng thái và tải kết quả

```http
GET /api/uploads/job-501 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <test-token>
```

Trả về trong khi xử lý:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-501","state":"SCANNING","resultUrl":null}
```

Sau khi hoàn thành:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-501","state":"COMPLETED","fileId":"file-901"}
```

Client tiếp tục gọi `GET /api/files/file-901` để truy cập **qua kiểm tra quyền hiện thời**. Không trả object key riêng, log scanner nội bộ hoặc full path storage trong response status. Đối với lỗi, có thể trả mã lỗi nghiệp vụ ổn định như `UNSUPPORTED_FILE_TYPE` mà không tiết lộ thông tin hạ tầng nhạy cảm.

### 6.4. Polling có giới hạn

Một client tốt không gọi status trong vòng lặp không giới hạn:

```text
start = monotonic_clock()
attempt = 0
while elapsed(start) < client_deadline:
    response = GET /api/uploads/{jobId} with test user session
    if response says COMPLETED:
        show_result_if_authorized()
        stop
    if response says REJECTED, FAILED, CANCELED or EXPIRED:
        show_controlled_failure()
        stop
    if response is 401 or 403:
        stop_and_reauthenticate_or_report()
    sleep(exponential_backoff_with_jitter(attempt, server_hint))
    attempt += 1
show_pending_status_without_claiming_success()
```

Hạn chế request polling, dùng backoff/jitter và deadline theo sản phẩm. `Retry-After` là gợi ý của server khi được hỗ trợ, không biến nó thành cam kết hoàn thành sau đúng thời gian đó. Nếu dùng Server-Sent Events/WebSocket/webhook, vẫn phải kiểm tra quyền và trạng thái tương ứng.

## 7. Phân quyền từ upload đến download: một chặng không đủ

### 7.1. Ma trận quyền theo đối tượng

| Thao tác | Student A, job của A | Student A, job của B | Guest | Teacher đúng lớp |
| --- | --- | --- | --- | --- |
| Tạo upload mới | Allow nếu đủ quota/policy | Không áp dụng | Deny | Theo chức năng |
| Xem status job | Allow | **Deny** | Deny | Theo quan hệ lớp đã định |
| Hủy job | Allow trước điểm không thể hủy | **Deny** | Deny | Theo vai trò/quy trình |
| Xem file đã hoàn tất | Allow khi có quyền | **Deny** | Deny | Chỉ file thuộc lớp phụ trách |
| Xem file chưa qua scanner | Deny | Deny | Deny | Chỉ vai trò kiểm duyệt riêng nếu có |
| Thay owner/tenant/status | Deny qua API người dùng | Deny | Deny | Chỉ cơ chế quản trị được bảo vệ |

Một **job ID khó đoán** không thay được kiểm tra quyền. Dù sử dụng UUID, status và download endpoint vẫn cần lọc theo người dùng/tenant/quan hệ mà **máy chủ tin cậy**.

### 7.2. BOLA/IDOR trên status và cancel

Nhiều hệ thống kiểm tra owner lúc `POST /api/uploads` nhưng quên ở:

- `GET /api/uploads/{jobId}`: lộ tên file, loại tài liệu, tiến độ hoặc kết quả.
- `GET /api/files/{fileId}`: tải tệp khác người dùng hoặc tenant.
- `DELETE /api/uploads/{jobId}`: hủy tác vụ của người khác.
- `POST /api/uploads/{jobId}/retry`: gây xử lý lại file của người khác.
- `GET /api/uploads?state=COMPLETED`: danh sách job lẫn tenant khác.
- `POST /api/uploads/{jobId}/complete`: kết thúc một upload session không thuộc người gọi.

Test A/B phải biết rõ **job nào do ai sở hữu**, không thử ID ngẫu nhiên của dữ liệu thật. Nếu hệ thống dùng `404` để che sự tồn tại đối tượng trái quyền, đó là hợp đồng có thể chấp nhận; điều quan trọng là **không lộ dữ liệu hay tạo side effect**.

### 7.3. Quyền thay đổi khi worker đang chạy

Giả sử học viên A tải một bài thuộc khóa C7 rồi rời khóa trước khi worker hoàn tất. Cần quyết định **quyền tại thời điểm tiếp nhận** hay **quyền tại thời điểm công bố/tải kết quả** mới có ý nghĩa. Đây là chính sách nghiệp vụ phải được chủ sản phẩm phê duyệt:

- Với việc **chấp nhận** upload, kiểm quyền/quota tại thời điểm tạo.
- Với việc **phát hành** tài nguyên hoặc gửi dữ liệu sang hệ thống khác, có thể cần xác minh lại quan hệ/quyền theo chính sách.
- Với **mọi lần download/status**, kiểm quyền hiện hành trên đối tượng theo hợp đồng.
- Worker không được coi `userId` hoặc `tenantId` do client gắn vào payload là nguồn quyền; cần đối chiếu metadata đã được backend xác thực và ràng buộc.

Không có quy tắc chung rằng mọi job phải bị hủy khi người dùng đổi role; nhưng **các quyết định quyền và thời điểm kiểm tra phải được xác định, lưu bằng chứng và test**.

## 8. Direct upload và presigned URL: URL không tự nói lên quyền nghiệp vụ

### 8.1. Quy trình mẫu

```mermaid
sequenceDiagram
    participant C as Client
    participant API as API xác thực
    participant O as Private object storage
    participant W as Worker
    C->>API: POST /uploads/init (metadata, quota)
    API-->>C: uploadId + URL có hạn/scope
    C->>O: PUT object qua URL tạm
    O-->>C: Upload response
    C->>API: POST /uploads/{id}/complete
    API->>O: HEAD / verify object key,size,metadata
    API-->>C: 202 Accepted + jobId
    API->>W: Outbox / queue job
    W->>O: Read quarantined object
    W->>W: Validate, scan, process
    W-->>API: Persist final state
    C->>API: GET /uploads/{id}
    API-->>C: State với authz
```

Khi client upload thẳng lên storage:

1. URL hoặc quyền tạm chỉ được cấp **sau authn/authz/quota**.
2. Object key do server chọn, bị giới hạn vào **một upload session cụ thể** và thời gian ngắn.
3. Nếu nền tảng hỗ trợ POST policy/content-length-range hoặc các điều kiện checksum/content-type, dùng theo hợp đồng; **không tin tên file/MIME client**.
4. Khi complete, backend phải kiểm tra object **đang tồn tại**, kích thước, định danh upload/owner và các điều kiện ràng buộc; không tin mỗi lời nhắn “done” từ client.
5. Không cho client thay `ownerId`/`tenantId` bằng body của complete.
6. Một object upload xong vẫn ở **quarantine/private**, không chuyển thành public chỉ vì sự kiện lưu trữ thành công.
7. Chỉ phát download URL sau scanner, xử lý và kiểm tra quyền. URL signed có thể được sử dụng như bearer credential trong thời hạn; phải giảm TTL, không log/chia sẻ và thiết kế revocation/caching phù hợp.

**Khác biệt quan trọng:** một pre-signed PUT URL có thể ký một số header hoặc giới hạn thao tác tùy nhà cung cấp, nhưng **không tự chứng minh nội dung file an toàn**, không thay BOLA check và không bảo đảm loại nội dung thực tế đúng nhãn MIME.

### 8.2. Những case cần thử

| Case | Mục tiêu kiểm thử | Kỳ vọng theo policy |
| --- | --- | --- |
| URL upload đã hết hạn | Không dùng được sau TTL | Storage từ chối hoặc không chấp nhận theo hợp đồng |
| Upload khác object key được chỉ định | Không ghi object ngoài namespace | Request bị từ chối |
| User A gọi complete của upload B | BOLA ở finalize endpoint | Từ chối, không phát job cho B |
| Gọi complete hai lần | Không tạo hai job/dữ liệu trùng | Idempotent hoặc `409` có chủ đích |
| Upload đối tượng lớn hơn quota | Không vượt giới hạn | Bị chặn và dọn dữ liệu tạm |
| Object bị thay sau khi complete | Ngăn TOCTOU/đọc sai phiên bản | Dùng object version/ETag hoặc snapshot phù hợp |
| Signed download URL bị lộ | Giảm khả năng dùng ngoài scope/thời hạn | TTL ngắn, quyền phát URL chặt và chính sách audit |

Không dùng URL thực chứa secret trong báo cáo CI; chỉ lưu ID giả hoặc tham chiếu đã bảo vệ.

## 9. Java/Spring: đặt các kiểm soát ở đúng tầng

### 9.1. Controller nhận file và trả trạng thái công việc

Ví dụ cấu trúc Spring MVC (minh họa, không phải ứng dụng hoàn chỉnh):

```java
@RestController
@RequestMapping("/api/uploads")
class UploadController {
    private final UploadService uploadService;

    UploadController(UploadService uploadService) {
        this.uploadService = uploadService;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<UploadReceipt> create(
            @RequestPart("file") MultipartFile file,
            Authentication authentication) throws IOException {

        // Service chịu trách nhiệm: authz/quota, limits,
        // lưu private quarantine, metadata + outbox.
        UploadReceipt receipt = uploadService.accept(file, authentication);

        URI statusUri = URI.create("/api/uploads/" + receipt.jobId());
        return ResponseEntity.accepted()
                .location(statusUri)
                .body(receipt);
    }

    @GetMapping("/{jobId}")
    UploadStatus status(@PathVariable UUID jobId,
                        Authentication authentication) {
        // Không dùng query tìm job theo ID toàn cục rồi trả ngay.
        return uploadService.getStatusForActor(jobId, authentication);
    }
}

record UploadReceipt(UUID jobId, String state) {}
record UploadStatus(UUID jobId, String state,
                    String fileId, String publicErrorCode) {}
```

**Giả định:** Spring Security đã yêu cầu xác thực đúng cách cho route, `Authentication` đến từ security context đáng tin, backend tạo `jobId`. DTO status chỉ trả trường đã được phép công khai. Việc upload/quarantine/queue thực sự nằm trong `UploadService` và phải được triển khai có kiểm tra lỗi; code chưa đầy đủ không được dùng thay hệ thống production.

### 9.2. Cấu hình giới hạn multipart

Ví dụ cấu hình **chỉ cho môi trường thực hành**, cần hiệu chỉnh theo loại tệp:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
```

Giới hạn ở Spring **không thay** giới hạn reverse proxy/gateway, temp disk, streaming quota, số request/user và CPU của worker. Với direct-to-storage, cần giới hạn tương ứng ở **storage policy hoặc bước xác minh object**. Cần xử lý thông báo lỗi `413` theo contract và kiểm tra không còn object tạm bị giữ vô hạn.

### 9.3. Quy tắc service theo luồng dữ liệu

```text
UploadService.accept(file, authenticatedActor):
  1. Xác nhận actor, tenant, quyền nộp bài, hạn/quota.
  2. Kiểm tra số file, kích thước request + giới hạn đọc thực.
  3. Kiểm tra extension allowlist/metadata bước đầu;
     KHÔNG coi Content-Type hoặc original filename là đáng tin.
  4. Sinh uploadId, object key private do server kiểm soát.
  5. Stream bytes vào quarantine; rollback/cleanup nếu lỗi.
  6. Lưu metadata: actor, tenant, object version/hash nếu phù hợp,
     trạng thái STAGED, nguồn chính sách, thời hạn giữ tệp.
  7. Persist outbox event để job được phát bền vững;
     có quy trình khôi phục khi DB/queue không đồng bộ.
  8. Trả 202 + jobId khi mức cam kết được thiết kế đã đạt.
```

**Không đặt transaction DB bao phủ một luồng upload dài một cách thiếu cân nhắc.** File storage và database thường không tham gia cùng một transaction ACID; cần staged state, outbox/saga/cleanup và retry có kiểm soát để tránh tệp mồ côi hoặc job mất.

### 9.4. Phân quyền status qua Repository

Nếu policy chỉ cho chủ sở hữu xem job, một repository có thể truy vấn:

```java
interface UploadJobRepository extends JpaRepository<UploadJob, UUID> {
    Optional<UploadJob> findByIdAndOwnerUsernameAndTenantId(
        UUID id, String ownerUsername, UUID tenantId
    );
}
```

Ở Service, `ownerUsername`/`tenantId` phải lấy từ **authenticated principal và server-side tenant context được kiểm chứng**. Không nhận tenant từ `?tenantId=...` rồi coi như đúng quyền. Với giảng viên xem bài của lớp, cần policy khác kiểm tra quan hệ giảng viên–lớp và trạng thái tài liệu; không bỏ điều kiện owner chỉ vì có role `TEACHER`.

### 9.5. Cách trả lỗi và tránh enumeration

Khi user A hỏi status của job B, API có thể dùng `404` để không tiết lộ sự tồn tại hoặc `403` theo hợp đồng. Nhưng cần bảo đảm:

- Không trả tên tệp, dung lượng, kết quả scan, URL tải hoặc lỗi nội bộ trước khi kiểm quyền.
- Không cập nhật trạng thái, hủy hoặc retry job B vì request của A.
- Không để timing/response có khác biệt dễ khai thác giữa ID không tồn tại và ID trái quyền nếu policy yêu cầu che.
- Dữ liệu lỗi công khai dùng code ổn định; stack trace/đường dẫn private chỉ có trong log có kiểm soát.

## 10. Worker: idempotency, retry, dead-letter và chuyển trạng thái

### 10.1. “At least once” đồng nghĩa có thể xử lý lại

Nhiều message broker hỗ trợ delivery **at-least-once**: khi worker xử lý xong nhưng chưa xác nhận message, hệ thống có thể giao lại cùng job. Vì vậy **một message không đồng nghĩa một lần xử lý**.

Ví dụ sai:

```text
on upload.completed:
    parse file
    insert result row (không có unique key)
    publish notification
```

Nếu nhận cùng event hai lần, có thể có hai bản ghi hoặc thông báo trùng. Cần **idempotency** và định nghĩa hiệu ứng nào được phép lặp:

```text
on upload.completed(event):
    authenticate/validate internal event source and schema
    look up job by server-issued ID and object version
    if terminal state already persisted:
        acknowledge duplicate safely
        return
    claim work with atomic state transition / lease
    scan and process private object with resource limits
    persist exactly one logical result using unique job/result key
    transition status atomically based on current version
    emit downstream event through outbox (deduplicate by event ID)
```

Đây là **pseudocode thiết kế**, không bảo đảm exactly-once trên mọi hạ tầng. **Idempotent outcome** thường thực tế hơn: dù message đến nhiều lần, tác dụng nghiệp vụ cuối không bị nhân bản.

### 10.2. Outbox và khoảng trống giữa DB với queue

Nếu API:

1. ghi record upload `STAGED` vào DB;
2. gọi broker để phát job;
3. broker lỗi hoặc ứng dụng crash;

thì tệp đã được tiếp nhận nhưng không có worker xử lý. **Transactional outbox** lưu event trong cùng transaction với metadata; một publisher riêng đưa event ra broker và retry khi cần. Nó giảm nguy cơ mất công việc nhưng vẫn cần xử lý **event trùng**, xử lý lỗi và dọn dữ liệu tạm.

Ngược lại, nếu API phát event trước khi metadata commit, worker có thể đến sớm và không tìm được job. Test các thứ tự lỗi/race bằng môi trường integration, không chỉ test đường thành công.

### 10.3. Retry phải có phân loại lỗi

| Lỗi | Phân loại ví dụ | Cách xử lý phù hợp |
| --- | --- | --- |
| Dịch vụ scanner tạm không sẵn sàng | Transient | Retry có backoff, ngân sách, giám sát |
| Timeout object storage ngắn hạn | Transient nếu xác minh được | Retry có idempotency và deadline |
| File không thuộc allowlist | Permanent policy rejection | `REJECTED`, không retry mãi |
| Bytes tệp không hợp lệ | Permanent invalid content | `REJECTED` hoặc `FAILED` theo contract |
| Parser bị lỗi trên input, vượt CPU/RAM quota | Permanent/needs investigation | Cách ly, giới hạn số retry, cảnh báo vận hành |
| Job bị người có quyền hủy | Cancel | Không phát retry sau hủy có hiệu lực |
| Object thay đổi phiên bản sau upload | Integrity conflict | Từ chối object lệch version; không dùng bytes mới âm thầm |

**Dead-letter queue (DLQ)** có thể lưu event không thể xử lý sau ngân sách retry để điều tra. DLQ phải bảo vệ metadata/token và có retention policy; **không tự công bố tệp** khi job vào DLQ.

### 10.4. Chống race khi hai worker nhận cùng một job

Đặt điều kiện chuyển trạng thái:

```sql
-- Minh họa conditional update / compare-and-set:
UPDATE upload_jobs
SET state = 'PROCESSING',
    version = version + 1
WHERE id = :job_id
  AND state = 'SCANNING'
  AND version = :expected_version;
```

Worker chỉ được tiếp tục nếu **số dòng được cập nhật đúng như dự kiến**; nếu không, cần đọc lại trạng thái và xử lý như duplicate/stale event theo policy. Trên hệ thống thực, thêm giới hạn tenant, lease ownership/expiry, transaction, kiểm tra timeout và chuyển trạng thái an toàn; đoạn SQL không phải giải pháp hoàn chỉnh.

### 10.5. Cancel khi job đã bắt đầu

Cancel là một **yêu cầu**, không phải lúc nào cũng đảo ngược thao tác đã xảy ra. Trường hợp job đang chuyển `PROCESSING → COMPLETED` cùng lúc với người dùng nhấn hủy cần xác định:

- Nếu cancel đã được chấp nhận trước điểm commit, worker phải thấy và dừng/không publish theo chính sách.
- Nếu job đã hoàn thành trước cancel, API có thể từ chối hủy bằng `409` hoặc trả trạng thái cuối hiện có.
- Nếu chỉ có `CANCEL_REQUESTED`, không được báo `CANCELED` khi worker vẫn chưa xác nhận.
- Nếu file kết quả đã xuất ra dịch vụ khác, cần quy trình bù trừ/thu hồi riêng thay vì hứa “hủy là xóa mọi tác động”.

Thiết kế nên chọn một **điểm tuyến tính hóa** cho quyết định hoàn thành/hủy và dùng transition atomic. Không cho retry cũ ghi đè state terminal.

## 11. Ma trận kiểm thử upload: dữ liệu hợp lệ và giới hạn

Tập ca dưới đây áp dụng cho hệ thống staging cô lập với **tài khoản và tệp mẫu do nhóm sở hữu**. Các giới hạn phải lấy từ hợp đồng API thật; những giá trị minh họa không phải ngưỡng bắt buộc.

| ID | Kịch bản | Kỳ vọng | Bằng chứng cần có |
| --- | --- | --- | --- |
| **UP-01** | Tệp PDF mẫu đúng định dạng, đúng quota | `202`/`STAGED` theo hợp đồng, rồi job chạy | Receipt, status, kết quả sau scan |
| **UP-02** | Không có trường `file` | `400`, không tạo job/tệp | Response, DB/object store không đổi |
| **UP-03** | Tệp rỗng khi contract yêu cầu có dữ liệu | Từ chối, dọn tệp tạm | Không có job công bố |
| **UP-04** | Tệp ngay dưới giới hạn | Chấp nhận nếu hợp lệ | Kiểm tra bytes và metadata |
| **UP-05** | Tệp vượt giới hạn request | `413` hoặc lỗi theo hợp đồng, không lưu mồ côi | Storage/quota/temp cleanup |
| **UP-06** | Phần mở rộng không thuộc allowlist | Từ chối đúng policy | Không enqueue xử lý nguy hiểm |
| **UP-07** | Extension PDF nhưng bytes là text vô hại | Phát hiện khác biệt type theo chính sách | Quarantine, reject/failed có căn cứ |
| **UP-08** | MIME client không khớp bytes/extension | Không tin client MIME | Hành vi theo validator thực tế |
| **UP-09** | Tên tệp chứa dấu phân cách/đường dẫn bất thường | Không ghi ngoài storage key do server chọn | Key thật, không có overwrite |
| **UP-10** | Hai người cùng upload tên file giống nhau | Không va chạm khóa object | Hai job/object riêng |
| **UP-11** | File chứa Unicode và tên hiển thị dài | Xử lý tên an toàn, không hỏng đường dẫn | Display name, content disposition |
| **UP-12** | Nhiều file vượt số lượng cho phép | Từ chối trước tài nguyên lớn | Request quota, cleanup |
| **UP-13** | Tệp nén fixture nhỏ có nested entry | Giới hạn entry/depth/size được thực thi | Worker log an toàn, outcome |
| **UP-14** | Upload cạnh tranh vượt quota của một user test | Quota không bị race vượt giới hạn | Atomic counter/reservation |
| **UP-15** | Cùng upload request lặp do client timeout | Không tạo hiệu ứng trùng trái policy | Job ID, idempotency outcome |
| **UP-16** | Tệp được upload nhưng scanner chưa xong | Download bị từ chối | Authz + state gate |
| **UP-17** | Tệp đã `REJECTED` | Không được xem như ready | Status và không có signed download |
| **UP-18** | File hợp lệ từ user B | User A không thấy file/job B | BOLA tests |

### 11.1. Đảm bảo case âm không tự tạo rủi ro

Không cần mẫu mã độc thật để xác minh luồng từ chối. Có thể dùng **PDF mẫu vô hại**, tệp text bị đặt nhãn PDF, tên tệp chứa ký tự đặc biệt không gây phá hoại, và mock scanner trả verdict `REJECTED` trong test. Nếu cần test tích hợp với engine quét, dùng **cơ chế fixture/test signature đã được engine và chủ hệ thống cho phép** trong môi trường cô lập; không tự phát tán payload nguy hiểm.

### 11.2. Response bị từ chối chưa chứng minh không có side effect

Một upload `UP-05` có thể trả `413` nhưng vẫn để lại tệp tạm trên đĩa/object storage. Một upload `UP-06` có thể trả `415` sau khi đã phát job. Khi test, cần kiểm tra **số object mới, metadata record, outbox entry, quota reservation và hành vi cleanup** tương ứng. Một response lỗi đúng mã mà hậu điều kiện sai vẫn là phát hiện cần sửa.

## 12. Ma trận kiểm thử bất đồng bộ, trạng thái và phân quyền

| ID | Tiền điều kiện | Thao tác | Kỳ vọng / bất biến |
| --- | --- | --- | --- |
| **JOB-01** | Tệp `STAGED` và outbox hợp lệ | Publisher phát event | Job vào `QUEUED` không mất |
| **JOB-02** | Job `QUEUED` | Worker bắt đầu | Chuyển đúng `SCANNING`, không công bố |
| **JOB-03** | Scanner verdict pass | Worker xử lý | `PROCESSING → COMPLETED` sau khi artifact bền vững |
| **JOB-04** | Scanner verdict reject | Worker xử lý | `REJECTED`, không có URL download |
| **JOB-05** | Scanner tạm unavailable | Worker retry | Backoff, giới hạn, không duplicate side effect |
| **JOB-06** | Hết ngân sách retry | Worker kết thúc | `FAILED`/DLQ, không loop vô hạn |
| **JOB-07** | Event cùng ID được giao lại | Worker xử lý duplicate | Một logical result và thông báo theo policy |
| **JOB-08** | Hai worker xử lý cùng job | Claim đồng thời | Chỉ một transition hợp lệ |
| **JOB-09** | User A có job A | GET status A | Đúng state, không lộ đường dẫn private |
| **JOB-10** | User A biết job B | GET status B | Từ chối theo policy, không lộ metadata |
| **JOB-11** | User A biết job B | DELETE/cancel B | Không đổi trạng thái B |
| **JOB-12** | Job đang xử lý | Owner yêu cầu cancel | Tuân `CANCEL_REQUESTED` và điểm hủy |
| **JOB-13** | Job đã hoàn thành | Gửi cancel | Kết quả theo contract, không hồi sinh tác vụ |
| **JOB-14** | Job đã bị hủy | Event hoàn thành cũ đến muộn | Không chuyển sang `COMPLETED` trái policy |
| **JOB-15** | Job `REJECTED`/`FAILED` | GET download | Bị từ chối, không tạo signed URL |
| **JOB-16** | Owner rời tenant/lớp | GET status/download | Quyền hiện hành được áp theo chính sách |
| **JOB-17** | Client gửi `state=COMPLETED` | PATCH/complete bất hợp lệ | Không cho client tự chọn state |
| **JOB-18** | Job chạy quá deadline | Timeout/watchdog | State và cleanup nhất quán |
| **JOB-19** | Queue down sau khi stage file | Outbox recovery | Không báo thành công giả, không mất job |
| **JOB-20** | Artifact đã hoàn thành ở storage | DB update gặp lỗi | Không public tệp khi DB chưa `COMPLETED` |

### 12.1. Tách “đã chạy request” khỏi “đã chứng minh kết quả”

Một test gửi `GET /api/uploads/job-501` và nhận `200` mới chứng minh **endpoint reachable**. Để kiểm chứng `JOB-03` phải xác nhận scanner verdict, file kết quả, trạng thái DB, quyền tải và việc job không bị tạo lại khi nhận duplicate event.

Với các trạng thái không đạt được từ UI bình thường, dùng **fixture/test hook đã được phê duyệt**, queue giả lập hoặc unit/integration test. Không đẩy một file giả dạng nguy hiểm vào production chỉ để ép worker đi qua nhánh lỗi.

### 12.2. Đo độ bao phủ theo luồng

Một chương trình kiểm tra có thể ghi:

| Mức độ | Điều kiện | Ví dụ bằng chứng |
| --- | --- | --- |
| `discovered` | Biết route hoặc worker operation | API spec/route inventory |
| `reachable` | Request hợp lệ tới được endpoint bằng role đã định | Authenticated HTTP response |
| `exercised` | Đã thực hiện scenario với precondition | Request, fixture và run ID |
| `asserted` | Có kiểm tra response **và** hậu điều kiện | Test assertion, state DB/object |
| `verified` | Kết luận có bằng chứng và reviewer/tiêu chí | Kết quả tái hiện, artifact link đã khử nhạy cảm |

Đừng tính job chỉ ở `QUEUED` là đã kiểm tra an toàn của worker; và đừng tính worker không phải HTTP như đã được ZAP spider phủ.

## 13. Ví dụ kiểm thử Spring MockMvc và integration test

### 13.1. Upload tệp mẫu

Ví dụ Spring Boot/Spring Security Test với những dependency/import/fixture phù hợp dự án:

```java
@SpringBootTest
@AutoConfigureMockMvc
class UploadSecurityTests {

    @Autowired MockMvc mockMvc;

    @Test
    @WithMockUser(username = "studentA", roles = "STUDENT")
    void acceptsHarmlessFileIntoPrivateProcessingFlow()
            throws Exception {
        MockMultipartFile file = new MockMultipartFile(
            "file", "notes.txt", "text/plain",
            "Test material only".getBytes(StandardCharsets.UTF_8));

        mockMvc.perform(multipart("/api/uploads")
                .file(file)
                .with(csrf()))
            .andExpect(status().isAccepted())
            .andExpect(jsonPath("$.jobId").exists())
            .andExpect(jsonPath("$.state").value("STAGED"));
    }
}
```

Ví dụ giả định contract cho phép `text/plain` và Spring Security dùng CSRF khi phù hợp với mô hình cookie. Nếu API stateless dùng bearer token, cách thiết lập `Authentication` và CSRF trong test cần khớp kiến trúc. **MockMvc không tự chứng minh bytes đã được lưu an toàn ở object storage hoặc worker đã xử lý.** Phải có test cấp Service/Storage/Queue và kịch bản status.

### 13.2. Loại tệp, tên và đường dẫn không tin cậy

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void rejectsMismatchedFileType() throws Exception {
    MockMultipartFile file = new MockMultipartFile(
        "file", "fake.pdf", "application/pdf",
        "Plain text, not a PDF".getBytes(StandardCharsets.UTF_8));

    mockMvc.perform(multipart("/api/uploads")
            .file(file).with(csrf()))
        .andExpect(status().isAccepted());

    // Với xử lý async, test riêng phải giả lập scanner chạy
    // rồi xác minh job chuyển REJECTED; không mong controller
    // tự nhận biết toàn bộ nội dung ngay tại HTTP request.
}
```

**Kỳ vọng `202` ở đây phụ thuộc contract “kiểm tra nội dung bất đồng bộ”**. Nếu hệ thống đã có bước kiểm tra chữ ký tệp đồng bộ trước khi stage, test có thể phải mong `415`/`422` thay thế. Điều quan trọng là **không có con đường dẫn đến `COMPLETED` với file không đạt policy**.

### 13.3. Phân quyền status

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void studentCannotReadAnotherStudentsJob() throws Exception {
    // Fixture: jobBId thuộc studentB và đúng tenant.
    mockMvc.perform(get("/api/uploads/{id}", jobBId))
        .andExpect(status().isNotFound());
}
```

`404` là lựa chọn policy mẫu; có thể dùng `403` nếu đó là hợp đồng ứng dụng. Test cần xác minh không lộ tên tệp, owner, scan verdict hay object key của B. Không viết test bằng ID tài nguyên thật ngoài scope.

### 13.4. Test worker bằng fake scanner và queue

```text
Given job J thuộc A, state SCANNING, object version V:
  fake scanner verdict = REJECTED
When worker.handle(event(J,V)) is invoked:
  assert state(J) == REJECTED
  assert no public artifact exists
  assert no download URL can be issued

Given worker.handle(event(J,V)) is called twice:
  assert only one logical state transition/result is persisted
  assert no duplicate notification beyond policy

Given job J is CANCELED before late event arrives:
  invoke worker.handle(late_success_event(J,V))
  assert state(J) stays CANCELED
```

Tùy broker và test framework, dùng testcontainers, message broker giả lập hoặc contract tests có khả năng tái hiện. Giả lập scanner để kiểm tra logic bảo mật; dành test integration với scanner thực cho môi trường cô lập và **fixture do nhà cung cấp công cụ/nhóm bảo mật cho phép**.

### 13.5. Đồng bộ trạng thái và fake clock

Kiểm thử timeout/retry không cần chờ hàng giờ. Có thể inject `Clock` vào Service, dùng thời gian giả lập để ép `RETRY_WAIT → FAILED` hay `CREATED → EXPIRED`. Kết hợp kiểm tra đồng thời để xác minh atomic transitions và lease. Unit test của một method đơn lẻ không thay test phân tán khi DB, queue và object store có lỗi độc lập.

## 14. DAST/ZAP: khám phá endpoint nhưng phải nhìn tới hậu điều kiện

### 14.1. ZAP hỗ trợ tốt ở đâu?

| Hoạt động | Giá trị của ZAP | Giới hạn cần bổ sung |
| --- | --- | --- |
| Spider/API import | Tìm upload/status/download routes | Không tự tìm mọi method, role và worker event |
| Passive scan | Header, cookie, MIME, response disclosure | Không tự quét nội dung file cách ly hoặc trạng thái queue |
| Request Editor/API testing | Tạo request multipart, thay metadata và ID test | Cần fixture/expected để kết luận authz hoặc async |
| Authenticated context | Truy cập endpoint cần session/role | Cấu hình sai có thể khiến mọi request thấy login page |
| Active scan được phép | Một số lỗi runtime ở input/HTTP | Có thể gây side effect, tạo nhiều file/job và tốn tài nguyên |
| Triage alert | Xem request/response đã quan sát | Không đủ để biết parser, queue, scanner hoặc storage xử lý gì |

**Không bật active scan vô hạn** vào endpoint upload. Scanner có thể tạo tệp/job thật, làm đầy storage, chặn queue và gây ảnh hưởng người dùng. Dùng staging, scope được phê duyệt, file nhỏ, số request giới hạn và cleanup sau test.

### 14.2. Kịch bản DAST an toàn

1. Xác nhận target là staging được cấp phép, hostname và API version đúng.
2. Cấu hình hai tài khoản test A/B với scope, role và dữ liệu fixture.
3. Import OpenAPI hoặc danh sách operation `POST /uploads`, `GET /uploads/{id}`, `GET /files/{id}`, cancel/complete nếu có.
4. Kiểm tra login/token và `GET /api/me` **thật sự trả danh tính test**, không bị redirect.
5. Dùng request mẫu **không nguy hiểm** để upload; ghi job ID.
6. Poll trạng thái có thời hạn; xác minh terminal state và quyền tải qua API hoặc test hook.
7. Lặp với A đọc/cancel job B, với file sai loại được mô phỏng an toàn và trạng thái chưa complete.
8. Ghi cả response và kết quả hậu điều kiện; dọn tệp, job, artifact sau test.
9. Chỉ mở rộng fuzzing/active scan khi có phê duyệt về tác động, ngưỡng và cách khôi phục.

### 14.3. Vì sao 202 hoặc 200 không đủ?

Ví dụ một request upload trả `202` và worker sau đó `FAILED` vì không có quyền đọc object. Nếu scanner chỉ lưu `202`, nó bỏ lỡ lỗi tích hợp. Hoặc `GET /api/uploads/jobB` trả `200` cho user A và chỉ có `state=PROCESSING`; riêng việc lộ tiến độ của B có thể là **BOLA về metadata** nếu policy không cho A biết job B tồn tại.

DAST cần kịch bản **nhiều request và nhiều trạng thái**. Với lỗi worker, công cụ thuần HTTP không trực tiếp thấy xử lý nội bộ; cần API/integration test, trace/audit đã khử nhạy cảm hoặc review mã có quyền.

## 15. SAST với Semgrep, CodeQL và code review

### 15.1. Các nguồn–sink đáng xem

| Dữ liệu từ client | Đi qua đâu? | Sink/hành động nhạy cảm | Nguy cơ |
| --- | --- | --- | --- |
| `MultipartFile.getOriginalFilename()` | Controller → Service | `Paths.get`, `File`, cloud object key | Path traversal, ghi đè hoặc sai namespace |
| `MultipartFile.getContentType()` | Metadata → policy | Quyết định chấp nhận/công bố | Tin MIME client dẫn tới bypass loại tệp |
| Job ID/file ID từ path | Controller → Repository | Status/download/cancel | BOLA nếu thiếu owner/tenant |
| URL import do client nhập | Service → HTTP client | Truy cập URL bên ngoài | SSRF/egress khi không allowlist |
| Object key từ client | Complete API → storage | Đọc/ghi object | Gắn object không thuộc upload session |
| Event/metadata queue | Consumer → parser/DB | Parse file, thay trạng thái | Message giả, stale event, retry và quyền |
| Tên hiển thị của file | Template/Content-Disposition | HTML/header | XSS/header formatting nếu encode sai |
| Kích thước/số part | Gateway → temp storage/worker | Disk, memory, CPU | Resource exhaustion |

**SAST tìm dấu hiệu trong mã nguồn**, nhưng không tự biết toàn bộ object storage policy, cấu hình gateway, thời hạn signed URL hoặc worker có thực sự chạy trên build đang triển khai. Cần đối chiếu config/runtime.

### 15.2. Semgrep: rule tìm điểm dùng filename vào path

Ví dụ **rule review hẹp** cho Java:

```yaml
rules:
  - id: java.multipart-original-filename-in-path-review
    languages: [java]
    severity: WARNING
    message: >-
      Review whether the client-controlled original filename
      is used in a filesystem path. Prefer server-generated keys
      and a dedicated private storage area.
    metadata:
      category: security
      technology: [java, spring]
    pattern: Paths.get($BASE, $FILE.getOriginalFilename())
```

Rule trên chỉ nhận diện **một cách viết cụ thể**. Nó không tự chứng minh file thực sự được ghi ngoài thư mục, có thể báo nhầm khi code đã ràng buộc đường dẫn chặt ở bước khác, và **bỏ sót** `new File`, `resolve`, các helper hoặc object storage SDK. Trước khi dùng vào gate, cần kiểm tra rule bằng ví dụ dương/âm, nâng cấp pattern/taint model phù hợp và xác minh sink theo code path.

Ví dụ lệnh chạy **khi người học đã lưu rule trong repo của mình**:

```bash
semgrep scan --config rules/java-upload-review.yml \
  --json --output semgrep-upload-review.json .
```

Tên `rules/java-upload-review.yml` là đường dẫn minh họa. Bài học này **không yêu cầu thực thi công cụ hay tạo file rule** ngoài Markdown của nhiệm vụ viết tài liệu.

### 15.3. CodeQL và luồng dữ liệu

CodeQL hỗ trợ phân tích Java/Kotlin khi database được tạo/build đúng và query suite liên quan được chạy. Những câu hỏi có thể đặt:

- Dữ liệu không tin cậy từ `getOriginalFilename()` có đi tới API ghi file/đường dẫn không?
- URL hoặc tham số được client điều khiển có tới HTTP client nội bộ không?
- Input file sau parse có đi tới HTML/response không được encode?
- ID do client chọn có được dùng trong truy vấn mà thiếu policy cấp đối tượng không?
- Có chỗ dùng deserialization/parser nguy hiểm phù hợp query đang hỗ trợ không?

Tuy nhiên, **CodeQL không tự suy ra job đã được xử lý đúng một lần trên broker** hay quyền trong object storage thực tế. Đối với những thuộc tính đó cần unit/integration test, concurrency test, đối chiếu config và observability.

### 15.4. Mối quan hệ SAST ↔ DAST ↔ integration test

```mermaid
flowchart LR
    A["SAST<br/>source → sink trong Java/Spring"] --> T["Triage theo đường code<br/>và quyền thực tế"]
    B["DAST / ZAP<br/>HTTP, authn/authz, header"] --> T
    C["Integration tests<br/>DB + queue + storage + scanner"] --> T
    T --> R["Sửa nguyên nhân<br/>và thêm regression test"]
    R --> D["CI/CD gate<br/>execution + coverage + findings"]
```

Không sử dụng kết quả của một lớp để **bỏ qua** kết quả từ lớp khác mà không có bằng chứng: CodeQL tìm ra đường path có rủi ro nhưng DAST không gọi được worker thì không chứng minh SAST sai; DAST xác nhận BOLA trên status nhưng SAST không báo thì vẫn là lỗi thật nếu policy bị vi phạm.

## 16. Triage false positive, false negative và coverage gap

| Tình huống | Nhận định đúng bước đầu | Cần xác minh |
| --- | --- | --- |
| Semgrep thấy `getOriginalFilename` đưa vào path, nhưng service thực sự dùng key do server sinh và chỉ dùng filename làm label | Ứng viên **false positive** của rule cụ thể | Đường dữ liệu và storage sink thực |
| ZAP cảnh báo thiếu kiểm soát MIME chỉ từ response header | **Suspected/configuration issue** | Contract upload, bytes, validator và hậu điều kiện |
| API trả `202` cho file giả dạng PDF vô hại | Không tự là lỗi | Worker có đưa job `REJECTED` đúng không? |
| File đã `REJECTED` vẫn có signed download URL dùng được | **Finding đáng xác minh** | Quyền tải, trạng thái, object access |
| Student A xem status/download job B thành công trái policy | **True positive nếu chứng minh quyền** | Fixture owner/tenant và phản hồi |
| Worker không được ZAP gọi tới | **Coverage gap**, không phải false negative tự động | Integration test, SAST, event audit |
| Scanner không báo lỗi path traversal nhưng rule không có loại kiểm tra này | **Not-covered** | Rule suite/scan coverage, không đếm là TN |
| Event duplicate tạo hai bản ghi nhưng chỉ xảy ra sau retry | **Lỗi nghiệp vụ/runtime** | Message replay test, idempotency key và DB |
| ZAP chỉ thấy `302` về login trên upload route | **Authentication blocked** | Context, session, endpoint reachable |
| Integration test lỗi vì object store test không chạy | **Tool/environment failure** | Sửa hạ tầng, không kết luận bảo mật |

**False positive** cần bằng chứng alert mô tả sai nguy cơ; **false negative** chỉ quy cho một rule/phương pháp **được kỳ vọng phát hiện lỗi trong đúng scope đã chạy**. Nếu lỗi nằm ở luồng queue mà chưa có kiểm thử worker, đó trước tiên là **khoảng trống coverage**.

### 16.1. Quy trình triage một upload finding

1. Xác định build/commit, môi trường, endpoint, user/role và loại upload.
2. Đọc contract: file type, quota, retention, đường công bố và state machine.
3. Xác minh request **đi tới chức năng hay chỉ nhận login/error/timeout**.
4. Thu request/response đã khử nhạy cảm và job ID mẫu.
5. Kiểm tra bytes/object ở quarantine, state DB/outbox, event/worker, hậu điều kiện.
6. Nếu là quyền, đối chiếu owner/tenant/relationship; nếu là file type, đối chiếu verdict scanner/validator.
7. Kết luận `confirmed`, `suspected`, `false_positive`, `coverage_gap` hay `fixed_and_retested` cùng owner.
8. Sau sửa, tạo regression test cho cả **đường thành công và đường từ chối**; kiểm chứng trên build tương ứng.

Không đưa raw file nguy hiểm, credential, signed URL còn hiệu lực, đường dẫn storage nhạy cảm hay hồ sơ học viên vào ticket công khai.

## 17. CI/CD: quality gate phải xét cả job health và hậu điều kiện

### 17.1. Phân tầng kiểm tra

| Giai đoạn | Kiểm tra | Mục tiêu |
| --- | --- | --- |
| **Pull request** | SAST Semgrep/CodeQL; unit test filename/path, MIME policy, authz, transitions | Bắt lỗi code và bất biến trước khi deploy |
| **Build/integration** | Test DB, outbox, broker, object store, fake scanner, fake clock, retry/idempotency | Kiểm tra trạng thái cuối, tính nhất quán và lỗi hạ tầng |
| **Sau deploy staging** | ZAP baseline/passive, API contract và upload/status/download test bằng A/B | Kiểm tra đúng đường HTTP qua gateway/proxy |
| **Theo lịch** | Test điều kiện cạnh tranh, expiry, cancel, DLQ và quota; active scan nếu được phê duyệt | Phát hiện vấn đề hiếm nhưng quan trọng |
| **Sau sửa finding** | Chạy lại ca có lỗi trên bản sửa, kiểm tra cleanup và regression | Chứng minh không còn tác động trái chính sách |

### 17.2. Gate phải phân biệt ba chiều

| Trục | Câu hỏi cần kiểm tra | Không được nhầm với |
| --- | --- | --- |
| **Execution health** | Tool/test đã chạy đủ, không cancel/timeout hay mất hạ tầng? | “0 alerts” là đã an toàn |
| **Coverage** | Test các loại file, role, state/transition và worker scenarios quan trọng chưa? | Spider đã thấy endpoint |
| **Security result** | Có finding đã xác minh vượt policy hay không? | Test failure do DB/storage chưa khởi động |

Ví dụ nếu ZAP upload thành công nhưng **không chờ trạng thái worker**, coverage phải ghi `partial` đối với async processing. Nếu test worker bị skipped vì không có broker, pipeline không được tính nó là passed. Nếu một finding đã xác minh có mức độ rủi ro vượt quality gate, phải báo security failure **ngay cả khi mọi scan hoàn tất kỹ thuật**.

### 17.3. Mẫu báo cáo có thể truy vết

```yaml
assessment_id: "UPLOAD-SEC-STAGING-EXAMPLE-001"
service: "learning-upload-example"
environment: "staging"
build: "commit-under-test"
scope:
  approved_origin: "staging.learning.example.test"
  test_personas: ["student-A", "student-B"]
  active_scan_permitted: false
execution:
  status: "completed"
  authenticated_access: "verified"
coverage:
  upload_type_validation: "verified"
  status_bola: "verified"
  download_before_scan: "verified"
  worker_retry_idempotency: "partial"
  cancel_race: "not-tested"
example_job:
  id: "job-501"
  owner: "student-A-test"
  initial_state: "STAGED"
  final_state: "COMPLETED"
  public_result_link_in_report: false
findings:
  confirmed: 0
  suspected: 1
  unverified_outside_coverage: true
release_decision:
  status: "coverage_incomplete"
  owner: "application-security-team"
  follow_up: "complete worker retry and cancel tests"
```

Đây là **dữ liệu giả định**, không phải kết quả quét thật. Trạng thái `execution=completed` trong một run không tự thay thế việc `coverage=partial`: báo cáo cần cho thấy hai chiều khác nhau. Giữ artifact metadata, log scanner, request trace đã khử nhạy cảm và test results được phân quyền, có retention policy.

### 17.4. Chỉ số nên theo dõi

- **Upload endpoint coverage:** số route–method đã kiểm thử với role/data đúng, không chỉ route đã crawl.
- **File validation coverage:** các loại được phép/từ chối, boundary size, multipart fields và direct upload.
- **State transition coverage:** các chuyển trạng thái hợp lệ/không hợp lệ đã có assertion.
- **Terminal outcome coverage:** `COMPLETED, REJECTED, FAILED, CANCELED, EXPIRED` được kiểm chứng tới hậu điều kiện.
- **Authz coverage:** upload/status/download/cancel/complete qua A/B, tenant và vai trò phù hợp.
- **Reliability/security interaction:** retry, duplicate, queue outage, outbox recovery, timeout, atomic state.
- **Artifact publication safety:** tỷ lệ case có kiểm tra quyền tải và chặn file chưa được duyệt.
- **Scan health:** tool errors, auth failures, fixture failures và test bị skip.

Không tối ưu số lượng case thấp rủi ro để che các ca trạng thái/tenant quan trọng chưa thực thi. Công bố **mẫu số, build, môi trường và phạm vi** cho mọi tỷ lệ.

## 18. Case study: bài nộp đã upload nhưng công bố sai trạng thái

### 18.1. Bối cảnh

Hệ thống giả định cho học viên A/B nộp bài:

- `POST /api/uploads` nhận file và trả `202`.
- Worker quét loại nội dung, chuyển đổi PDF và cập nhật job.
- `GET /api/uploads/{id}` trả state; `GET /api/files/{id}` tải kết quả.
- Một service khác phát thông báo cho giảng viên khi job `COMPLETED`.

Trong một lần kiểm thử staging, tệp có phần mở rộng `.pdf` nhưng bytes là text vô hại được chấp nhận ở API. Worker dự kiến sẽ **REJECT**; tuy nhiên endpoint download đã sẵn sàng trước khi scanner đưa verdict. Cùng lúc, khi message `upload.completed` bị broker giao lại, có hai thông báo giống nhau.

### 18.2. Đặt giả thuyết có bằng chứng

| Quan sát | Giả thuyết | Bằng chứng phải bổ sung |
| --- | --- | --- |
| HTTP `202` cho file mislabeled | Có thể bình thường nếu scan async | State sau khi worker xử lý |
| Download URL xuất hiện khi `SCANNING` | Có thể **publish-before-validation** | Quyền URL và khả năng tải object thực |
| Hai thông báo cho một job | Có thể thiếu idempotency | Event ID, consumer retry, outbox/notification keys |
| User A xem được status job B | Có thể BOLA | Owner/tenant và response đã khử nhạy cảm |
| Cancel thành công nhưng job vẫn `COMPLETED` | Có thể race semantics chưa nhất quán | Timeline atomic transition và policy hủy |

### 18.3. Quy trình sửa và kiểm chứng

1. Quy định rõ `COMPLETED` chỉ khi **scanner pass, parser thành công, artifact bền vững và DB state cho phép công bố**.
2. Tất cả download/status endpoints kiểm quyền theo job/file/tenant từ dữ liệu đáng tin.
3. Quarantine/private bucket không được công khai trực tiếp; signed URL chỉ được tạo khi state và quyền hợp lệ.
4. Worker có conditional transition, dedup event và unique logical result; outbox bảo vệ thông báo.
5. Bổ sung test với **file text mislabeled PDF**, fake scanner verdict reject, event duplicate và cancel race.
6. Test bằng Spring/integration trước; sau đó DAST/API test trên staging xác minh response, state và hậu điều kiện.
7. Ghi finding theo tác động thật: publish-before-scan, duplicate notification và BOLA là **những nguyên nhân khác nhau**, không gộp thành “upload lỗi”.

## 19. Câu hỏi tự đánh giá

**Câu 1.** API trả `202 Accepted` cho upload có nghĩa file đã an toàn chưa?

**Đáp án:** Không. `202` chỉ xác nhận yêu cầu được tiếp nhận để xử lý theo hợp đồng; cần verdict cuối của scanner, xử lý và kiểm tra quyền tải.

**Câu 2.** Tại sao không dùng `MultipartFile.getOriginalFilename()` làm đường dẫn lưu?

**Đáp án:** Đó là metadata do client cung cấp, có thể gây traversal, ghi đè hoặc xung đột tên. Sinh object key từ server, lưu private/quarantine và xử lý tên gốc chỉ như metadata hiển thị.

**Câu 3.** Nếu người dùng A không biết ID job B thì có cần authorization ở `GET /uploads/{id}` không?

**Đáp án:** Có. Độ khó đoán ID không thay được chính sách truy cập cấp đối tượng, tenant và trạng thái.

**Câu 4.** Vì sao một worker có thể gửi hai thông báo dù broker chỉ có “một job”?

**Đáp án:** Một event có thể bị giao lại do at-least-once delivery hoặc retry; cần idempotent outcome và dedup theo job/event.

**Câu 5.** Nếu cancel và complete diễn ra đồng thời, có thể luôn trả `CANCELED` không?

**Đáp án:** Không. Phải định nghĩa điểm có hiệu lực của cancel/complete và thực thi bằng transition atomic, kể cả trường hợp job đã hoàn thành trước khi hủy.

**Câu 6.** Vì sao ZAP không phát hiện worker xử lý tệp sai khi endpoint upload đã trả `202`?

**Đáp án:** DAST nhìn bề mặt HTTP; muốn kết luận worker cần status polling, hậu điều kiện và integration/observability đã được cấp quyền. Không có finding không có nghĩa đã test worker.

**Câu 7.** File có extension và MIME hợp lệ đã đủ để phục vụ inline chưa?

**Đáp án:** Chưa. Metadata client không đáng tin; cần kiểm tra nội dung, trạng thái scanner, quyền tải và cách browser render, ví dụ tệp HTML/SVG có thể chứa nội dung hoạt động.

**Câu 8.** Nếu Semgrep cảnh báo dùng tên tệp vào path nhưng mã đã tạo UUID riêng và không thực thi đường dẫn client, cần xử lý gì?

**Đáp án:** Xác minh đường dữ liệu và sink thực; có thể là false positive của rule review. Lưu bằng chứng và test, không tắt rule rộng trên toàn repo.

## 20. Checklist trước khi ký nhận kiểm thử upload và async API

- [ ] Scope, môi trường staging, hostname, tài khoản A/B và dữ liệu mẫu đã được phê duyệt.
- [ ] Đã phân biệt multipart qua app, direct-to-storage, resumable/chunked, webhook và URL import.
- [ ] Size, số file, số part, tổng quota và giới hạn xử lý được định nghĩa cho từng đường upload.
- [ ] Không dùng original filename làm đường dẫn/object key; dữ liệu được lưu private/quarantine.
- [ ] Không tin `Content-Type` hoặc extension của client làm bằng chứng file an toàn.
- [ ] Nội dung được kiểm tra theo allowlist, signature, parser/scanner và giới hạn giải nén thích hợp.
- [ ] Không cho public/download file trước verdict và state được phê duyệt.
- [ ] Download/preview có authorization, cache, MIME và Content-Disposition phù hợp.
- [ ] Direct upload có scope object, TTL, quota, kiểm tra object thực và finalize đúng owner.
- [ ] State machine có điều kiện transition rõ, terminal states không bị stale event ghi đè.
- [ ] API phân biệt HTTP `202` với trạng thái job, trả status URL và lỗi không tiết lộ hạ tầng.
- [ ] Polling có timeout/backoff, không tạo tải vô hạn.
- [ ] BOLA test bao phủ create, status, download, retry, cancel và complete qua user A/B/tenant.
- [ ] Worker sử dụng event/schema đáng tin, giới hạn tài nguyên và quyền truy cập storage tối thiểu.
- [ ] Outbox, retry, idempotency, dedup, DLQ và quota có test cho failure modes.
- [ ] Cancel/complete race, timeout và object version/TOCTOU có chính sách, test tương ứng.
- [ ] Các test âm kiểm tra hậu điều kiện DB, object store, event và cleanup, không chỉ HTTP status.
- [ ] MockMvc, integration test và DAST/ZAP được dùng đúng lớp, không tính worker là đã được HTTP spider quét.
- [ ] Semgrep/CodeQL rà đúng module/source–sink và finding được xác minh với code path/runtime.
- [ ] Phân biệt false positive, false negative của rule và coverage gap; không gọi “0 alerts” là an toàn.
- [ ] CI/CD tách execution health, coverage và confirmed findings; tool/test bị skipped phải hiển thị rõ.
- [ ] Report gắn đúng build/commit, role, job ID mẫu, state, bằng chứng đã khử nhạy cảm và owner.

**Ghi nhớ:** Upload là **một quy trình nhiều ranh giới tin cậy**, không chỉ một request `POST`. Bảo mật API phải giữ bất biến từ lúc nhận bytes, lưu cách ly, đưa vào queue, xử lý tại worker, chuyển trạng thái đến khi công bố và tải file. DAST/ZAP cho thấy hành vi HTTP, SAST/Semgrep/CodeQL làm rõ luồng mã, còn test tích hợp và hậu điều kiện mới chứng minh idempotency, quyền và trạng thái của công việc bất đồng bộ. Chỉ khi phối hợp đủ các nguồn bằng chứng này, quality gate CI/CD mới không nhầm một lượt upload được tiếp nhận với một tác vụ đã hoàn thành an toàn.
