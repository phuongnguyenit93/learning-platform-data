# Unrestricted file upload

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích unrestricted file upload và nhận diện các điều kiện khiến chức năng upload trở thành điểm vào nguy hiểm.
- Xây dựng threat model cho upload qua API, browser, direct-to-object-storage và integration.
- Thiết kế allowlist file type dựa trên business need, extension, MIME, magic bytes và parser phù hợp.
- Kiểm soát filename, path, object key, archive entry và metadata do client cung cấp.
- Giới hạn kích thước, số lượng, compression ratio, nesting depth và thời gian xử lý.
- Dùng quarantine, malware scanning, content disarm and reconstruction (CDR) và parser isolation.
- Bảo vệ tenant ownership, upload authorization, download authorization và signed URL.
- Quản lý trạng thái upload/processing để tránh race condition và sử dụng file trước khi kiểm tra hoàn tất.
- Bảo vệ cách lưu trữ, phục vụ và chia sẻ file khỏi public exposure, content sniffing và active content.
- Kiểm thử, giám sát và ứng phó khi file độc hại hoặc không hợp lệ được đưa vào hệ thống.

## 1. Unrestricted file upload là gì?

**Unrestricted file upload** là weakness xảy ra khi hệ thống cho phép người dùng hoặc hệ thống bên ngoài đưa file vào mà không kiểm soát đầy đủ loại nội dung, kích thước, cấu trúc, cách lưu trữ, quyền truy cập hoặc quy trình xử lý. File có thể là document, image, archive, media, spreadsheet, executable, source code hoặc định dạng riêng của ứng dụng.

Upload thường là chức năng hợp lệ, nhưng file là dữ liệu phức tạp do nguồn bên ngoài kiểm soát. Một file có thể chứa cấu trúc bất thường, active content, macro, script, archive lồng nhau, metadata độc hại hoặc dữ liệu khiến parser tiêu thụ quá nhiều tài nguyên. Nếu file được lưu ở web root, phục vụ trực tiếp hoặc xử lý bằng service có quyền rộng, một lỗi upload có thể trở thành đường thực thi mã, path traversal, cross-tenant disclosure hoặc denial of service.

Unrestricted file upload là một phần quan trọng của **common weakness mapping** vì nó kết hợp nhiều nhóm weakness: input validation, authorization, storage configuration, parser security, resource management và content delivery.

### 1.1. Upload không an toàn không chỉ là cho phép file executable

File ảnh, PDF, office document, archive hoặc SVG cũng có thể chứa cấu trúc phức tạp và active content. Một file có extension hợp lệ vẫn có thể bị parser xử lý theo cách không an toàn. Ngược lại, một file có MIME hợp lệ chưa chắc phù hợp với nghiệp vụ.

### 1.2. Phân biệt upload và file serving

Upload kiểm soát dữ liệu đi vào. File serving kiểm soát ai có thể đọc, trình duyệt xử lý nội dung như thế nào và file được phân phối từ đâu. Một hệ thống có thể kiểm tra upload tốt nhưng vẫn lộ file do object storage public hoặc download endpoint thiếu authorization.

### 1.3. Mục tiêu bảo vệ

- Chỉ nhận file cần thiết cho mục đích nghiệp vụ.
- Không để file chưa kiểm tra được sử dụng hoặc phục vụ.
- Giới hạn tài nguyên mà file có thể tiêu thụ.
- Cô lập parser và converter.
- Giữ tenant ownership và access policy.
- Bảo vệ storage, metadata và temporary copy.
- Có thể truy vết uploader, file hash, scan result và consumer.
- Có quy trình quarantine, revoke, delete và incident response.

## 2. Threat model cho file upload

Trước khi chọn control, cần hiểu ai có thể upload, file được xử lý ở đâu và tác động nào có thể xảy ra.

### 2.1. Actor và nguồn file

- Anonymous visitor hoặc user đã đăng nhập.
- Tenant member, tenant operator hoặc administrator.
- Partner, vendor hoặc external integration.
- Service account, batch import và scheduled job.
- Device, agent hoặc edge gateway.
- Support operator hoặc workflow nội bộ.

Không coi file đến từ authenticated user là an toàn. Tài khoản hợp lệ có thể bị compromise hoặc user có thể upload file sai định dạng.

### 2.2. Tài sản và thành phần liên quan

- Upload endpoint và API gateway.
- Authentication/authorization service.
- Temporary storage, object storage và filesystem.
- Metadata database và file registry.
- Malware scanner, CDR và parser.
- Thumbnail, preview, OCR, indexing và transcoding worker.
- Queue, event bus và job scheduler.
- Download endpoint, CDN và public link.
- Backup, cache, quarantine và archive.

### 2.3. Câu hỏi threat modeling

- Ai được phép upload loại file nào và cho tenant/resource nào?
- File được lưu ở đâu trước khi scan?
- Có thể truy cập file trước khi scan hoàn tất không?
- Extension, MIME và magic bytes được xác minh thế nào?
- Parser chạy bằng identity và quyền gì?
- File có thể tạo archive expansion hoặc parser exhaustion không?
- Filename hoặc archive path có ảnh hưởng filesystem không?
- File có được phục vụ inline trong browser không?
- Download link có thể bị chia sẻ hoặc truy cập chéo tenant không?
- Ai có thể đổi trạng thái file từ quarantine sang approved?
- Khi scanner lỗi hoặc timeout, file có được cho phép sử dụng không?

### 2.4. Attack surface theo lifecycle

~~~text
Client / Partner
       |
       v
Upload API + authorization
       |
       v
Temporary quarantine storage
       |
       v
Type / size / structure validation
       |
       v
Malware scan / CDR / isolated parser
       |
       v
Approved object storage
       |
       v
Authorized download / preview
~~~

Mỗi bước cần có owner, identity, state transition, audit và failure behavior.

## 3. Inventory upload surface

Inventory phải bao phủ mọi đường file đi vào, không chỉ một trang upload trong browser.

### 3.1. Các loại ingress

- HTTP multipart upload.
- API nhận raw binary hoặc base64 payload.
- Direct upload vào object storage bằng signed URL.
- Webhook hoặc partner file transfer.
- SFTP/managed file transfer.
- Shared folder, network share hoặc file watcher.
- Email attachment ingestion.
- Batch/ETL import.
- Admin console và support tool.
- Device/agent upload và backup ingestion.

### 3.2. Metadata cần ghi

Với mỗi upload flow, ghi:

- Endpoint, protocol và owner.
- Producer identity và authentication.
- Tenant/resource scope và authorization.
- File type được phép và mục đích.
- Max file size, file count và quota.
- Storage location, bucket/container và object key policy.
- Quarantine và processing state.
- Parser, scanner, CDR và worker identity.
- Download/preview route và access policy.
- Retention, deletion, backup và replication.
- Logging, alert và incident owner.

### 3.3. Runtime discovery

Đối chiếu source code với API gateway, object storage policy, presigned URL issuance, queue subscription, worker deployment và CDN. Một client có thể upload trực tiếp vào bucket mà không đi qua application server, nhưng vẫn là entry point cần kiểm soát.

### 3.4. Owner và lifecycle

Mỗi upload flow cần owner. Khi chức năng ngừng sử dụng, revoke credential/signed URL, xóa route và subscription, xử lý file còn tồn tại và kiểm tra public access.

## 4. Allowlist file type theo nhu cầu nghiệp vụ

Allowlist là cách kiểm soát loại file có thể nhận. Không nên mặc định cho phép mọi định dạng chỉ vì storage có thể lưu được.

### 4.1. Xác định loại file cần thiết

- Chỉ cho phép định dạng phục vụ use case.
- Phân biệt upload ảnh, document, archive và media.
- Loại bỏ executable, script hoặc định dạng không cần.
- Xác định có cần macro, embedded object hoặc active content không.
- Giới hạn biến thể và version được hỗ trợ.
- Xác định file type có parser hoặc scanner phù hợp không.

### 4.2. Allowlist phải gắn với purpose

Một endpoint nhận avatar có thể chỉ cần JPEG, PNG hoặc WebP. Một endpoint import có thể cần CSV nhưng không cần macro-enabled spreadsheet. Không dùng một allowlist rộng cho mọi upload feature.

### 4.3. Không dựa vào extension đơn lẻ

Extension do client gửi và filename có thể bị thay đổi. Extension là tín hiệu hữu ích nhưng không chứng minh nội dung thật. Cần kết hợp MIME, magic bytes, parser validation và business policy.

### 4.4. Unknown type

Nếu file không được nhận diện hoặc parser không hỗ trợ, từ chối hoặc quarantine theo policy. Không tự động chuyển sang generic parser có quyền rộng.

## 5. Kiểm tra extension, MIME và magic bytes

Các tín hiệu file type có thể mâu thuẫn và cần được xử lý nhất quán.

### 5.1. Extension

Extension giúp UX và policy routing nhưng có thể bị giả mạo. Chuẩn hóa chữ hoa/thường, xử lý nhiều dấu chấm và từ chối extension ngoài allowlist. Không dùng extension làm quyết định duy nhất.

### 5.2. MIME/content type

Content-Type trong request thường do client khai báo. Kiểm tra giá trị theo allowlist nhưng không coi đó là bằng chứng độc lập. Không để MIME tùy ý quyết định parser hoặc cách browser render.

### 5.3. Magic bytes và file signature

Nhận diện file dựa trên byte signature giúp phát hiện một số trường hợp extension/MIME không khớp. Tuy nhiên, magic bytes không chứng minh toàn bộ file hợp lệ hoặc an toàn; nhiều định dạng có cấu trúc phức tạp hoặc cho phép polyglot.

### 5.4. Parser validation

Dùng parser phù hợp để xác minh cấu trúc và giới hạn. Parser cần được cập nhật, cô lập và chạy với resource limit. Không dùng parser tự viết hoặc parser không còn được hỗ trợ nếu có lựa chọn an toàn hơn.

### 5.5. Mismatch policy

Nếu extension, MIME, signature và parser cho kết quả khác nhau, từ chối hoặc quarantine. Ghi lý do mismatch để điều tra, nhưng không log toàn bộ nội dung file.

## 6. Filename, object key và path safety

Filename là dữ liệu do client kiểm soát. Dùng trực tiếp filename có thể gây path traversal, overwrite hoặc lộ metadata.

### 6.1. Server-generated identifier

Tạo file ID và storage key phía server. Giữ filename gốc như metadata đã được chuẩn hóa nếu nghiệp vụ cần hiển thị, nhưng không dùng nó làm path vật lý hoặc quyền truy cập.

### 6.2. Canonicalization

Chuẩn hóa Unicode, separator, control character, whitespace và ký tự đặc biệt theo policy. Xử lý path segment, dot segment và tên reserved của filesystem. Không decode cùng input nhiều lần.

### 6.3. Path containment

Nếu phải dùng filesystem, resolve path cuối cùng và bảo đảm nằm trong thư mục gốc được phép. Kiểm tra symlink và race condition. Không nối path từ input rồi giả định nó luôn ở trong thư mục upload.

### 6.4. Collision và overwrite

Dùng unique object key hoặc versioning. Không cho upload mới ghi đè file của user khác hoặc file đã được approved. Xử lý duplicate theo content hash và ownership policy.

### 6.5. Download filename

Khi trả Content-Disposition, encode filename đúng chuẩn và tránh control character/header injection. Không phản chiếu raw filename vào header hoặc HTML.

## 7. Storage architecture và quarantine

File mới upload nên ở trạng thái chưa tin cậy cho tới khi hoàn tất các bước kiểm tra.

### 7.1. Quarantine storage

Lưu file mới vào vùng private/quarantine tách biệt với file đã approved. Không cho public read hoặc consumer nghiệp vụ truy cập trực tiếp. Chỉ scanner/processor có quyền cần thiết được đọc.

### 7.2. Approved storage

Sau khi validation và scan đạt policy, chuyển file hoặc trạng thái sang vùng approved. Dùng object key mới hoặc storage policy riêng; không chỉ đổi tên file để thể hiện trạng thái.

### 7.3. Access control

Tách quyền upload, read, scan, promote, delete và administer. Worker scanner không cần quyền public publish. User chỉ đọc file có ownership hoặc sharing permission hợp lệ.

### 7.4. Encryption và key

Mã hóa file khi truyền và lưu theo classification. Tách key theo environment/tenant khi phù hợp. Hạn chế quyền decrypt và audit truy cập file nhạy cảm.

### 7.5. Temporary copy

Parser, thumbnailer và CDR có thể tạo bản sao. Inventory temporary directory, worker volume, cache, queue payload, backup và failed job. Đặt retention và cleanup có xác minh.

## 8. Giới hạn kích thước và resource exhaustion

File nhỏ có thể mở rộng hoặc tiêu thụ nhiều tài nguyên khi xử lý.

### 8.1. Upload limits

Đặt giới hạn:

- Kích thước mỗi file.
- Tổng dung lượng mỗi request/job.
- Số file mỗi request.
- Tổng quota theo user/tenant.
- Tốc độ upload và số upload đồng thời.
- Thời gian upload và idle timeout.
- Số lần retry và thời gian giữ temporary data.

### 8.2. Archive expansion

Với ZIP, TAR hoặc định dạng nén khác, giới hạn tổng kích thước sau giải nén, số entry, compression ratio, nesting depth và thời gian xử lý. Không tin kích thước khai báo trong metadata archive.

### 8.3. Parser resource budget

Giới hạn CPU, memory, file descriptor, process, recursion depth và wall-clock time. Worker cần timeout và cơ chế kill an toàn khi vượt budget.

### 8.4. Decompression bomb và nested archive

Có thể có archive lồng nhau hoặc file chứa dữ liệu nén nhiều lớp. Quy định có cho phép nested archive không; nếu có, giới hạn depth và cumulative expanded size. Không để worker giải nén vô hạn.

### 8.5. Backpressure

Giới hạn queue depth, concurrency và số job active. Khi scanner hoặc parser chậm, áp dụng backpressure hoặc tạm dừng upload thay vì để backlog làm cạn storage.

## 9. Active content, polyglot và nội dung hỗn hợp

Một file có thể được diễn giải theo nhiều cách bởi browser hoặc parser.

### 9.1. Active content

HTML, SVG, XML, office document có macro, PDF có action hoặc định dạng media có script/metadata đặc biệt có thể thực thi hoặc kích hoạt hành vi trong consumer. Chỉ cho phép khi use case cần và có biện pháp phù hợp.

### 9.2. Polyglot file

Một file có thể thỏa một phần cấu trúc của nhiều định dạng. Magic bytes hoặc extension đơn lẻ có thể không đủ nhận diện. Dùng parser phù hợp, re-encode hoặc CDR khi cần, và phục vụ file từ origin tách biệt.

### 9.3. Browser rendering

Không phục vụ HTML/SVG hoặc nội dung active từ cùng origin chứa session ứng dụng nếu không cần. Dùng Content-Disposition attachment, Content-Type chính xác, X-Content-Type-Options: nosniff và sandbox phù hợp.

### 9.4. Office macro và embedded object

Nếu không cần macro, chặn định dạng macro-enabled hoặc loại bỏ macro bằng CDR. Kiểm tra embedded object, external link và active content theo policy.

### 9.5. Content transformation

Re-encode ảnh/media sang định dạng an toàn khi phù hợp. Với document, CDR có thể tái tạo nội dung và loại bỏ active content. Transformation có thể làm mất tính năng hoặc metadata nên cần kiểm tra nghiệp vụ.

## 10. Malware scanning và content disarm and reconstruction

Scanning là một lớp trong quy trình xử lý file, không phải bằng chứng tuyệt đối rằng file vô hại.

### 10.1. Malware scanning

- Scan sau khi upload vào quarantine.
- Dùng engine/signature được cập nhật.
- Ghi scanner version, timestamp và result.
- Xử lý timeout, error và unavailable rõ ràng.
- Scan lại khi threat intelligence hoặc engine thay đổi theo policy.
- Không cho consumer đọc file khi scan chưa hoàn tất.

### 10.2. CDR

Content disarm and reconstruction có thể loại bỏ macro, script, embedded object hoặc active content và tạo file mới. Kiểm tra output bằng policy tương tự và giữ mapping từ source file tới reconstructed file.

### 10.3. Không fail open

Nếu scanner lỗi hoặc timeout, không tự động chuyển file sang approved. Đưa vào pending/quarantine, retry có giới hạn hoặc từ chối theo mức độ rủi ro.

### 10.4. Scanner isolation

Scanner và parser cũng là phần mềm xử lý input không tin cậy. Chạy trong môi trường cô lập, không có quyền truy cập dữ liệu hoặc network không cần thiết.

### 10.5. Scan result binding

Kết quả scan phải gắn với file hash/object version cụ thể. Nếu file bị thay sau scan, trạng thái approved cũ không được áp dụng cho nội dung mới.

## 11. Authentication, authorization và tenant ownership

Upload và download đều cần kiểm tra quyền.

### 11.1. Upload authorization

Kiểm tra principal có quyền upload cho tenant, resource và loại file đó không. Không chỉ kiểm tra user đã đăng nhập. Giới hạn quota và purpose theo tenant.

### 11.2. Object ownership

Gắn file với owner, tenant, parent resource và upload session phía server. Không tin owner ID hoặc tenant ID trong request body. Mỗi file cần được authorize độc lập khi đọc, sửa metadata, xóa hoặc chia sẻ.

### 11.3. Cross-tenant isolation

Dùng storage key và policy có tenant scope. Kiểm tra nested object, preview, thumbnail, export và search index. Một file chính được bảo vệ nhưng thumbnail public vẫn có thể lộ dữ liệu.

### 11.4. Admin và support access

Support operator cần scope, purpose, approval và audit khi xem hoặc export file. Không dùng quyền admin tổng quát cho mọi file trong hệ thống.

### 11.5. Signed URL

Signed URL nên có expiry ngắn, method cụ thể, object key cụ thể và điều kiện phù hợp. Không ghi URL chứa token vào log hoặc ticket. Khi cần revoke, xác định cách vô hiệu hóa credential/object version.

## 12. Direct-to-object-storage và presigned upload

Direct upload giảm tải application server nhưng tạo thêm trust boundary.

### 12.1. Luồng direct upload

~~~text
Client
  |
  v
Application: authenticate + authorize
  |
  v
Issue scoped upload URL
  |
  v
Private quarantine bucket
  |
  v
Storage event / processing queue
  |
  v
Validate + scan + promote
~~~

### 12.2. Signed upload URL

Giới hạn object key, method, content length, expiry và header cần thiết. Không cấp quyền ghi vào prefix rộng hoặc bucket public. URL chỉ nên được phát hành sau khi xác minh user và resource scope.

### 12.3. Upload completion

Không tin client báo upload thành công là file hợp lệ. Backend cần kiểm tra object version, size, hash và trạng thái storage. Chỉ chuyển sang processing khi object đã hoàn tất và metadata được xác minh.

### 12.4. Event authenticity

Storage notification hoặc event broker cần xác thực nguồn, bucket, object key và version. Consumer không nên xử lý mọi event chỉ vì nó đến từ một queue nội bộ.

### 12.5. CORS

CORS chỉ kiểm soát browser access cross-origin, không phải authorization. Bucket/object policy vẫn phải giới hạn principal, method và object scope.

## 13. State machine và race condition

File cần có trạng thái rõ để không bị sử dụng trước khi kiểm tra.

### 13.1. Trạng thái tham khảo

~~~text
CREATED
   |
   v
UPLOADING
   |
   v
QUARANTINED
   |
   v
VALIDATING
   |
   +----> REJECTED
   |
   v
SCANNING
   |
   +----> INFECTED / FAILED
   |
   v
APPROVED
   |
   v
AVAILABLE
~~~

Trạng thái cụ thể tùy ứng dụng. Điểm quan trọng là file chưa đạt policy không được coi là available.

### 13.2. Atomic transition

Chuyển trạng thái cần được kiểm soát bằng version/compare-and-set hoặc transaction phù hợp. Không để client tự cập nhật trạng thái file thành approved.

### 13.3. TOCTOU

Nếu scanner kiểm tra object version A nhưng consumer tải object version B, trạng thái scan không còn đúng. Gắn scan result với hash/version và chỉ promote đúng nội dung đã scan.

### 13.4. Duplicate event và retry

Storage event có thể được gửi nhiều lần. Dùng event ID, object version và idempotency key. Không tạo nhiều bản approved hoặc chạy side effect trùng.

### 13.5. Delete và revoke

Khi file bị reject, xóa hoặc quarantine, invalidation phải lan tới cache, thumbnail, CDN, search index và signed link theo policy.

## 14. Parser và processing worker isolation

Parser, converter, OCR và thumbnailer xử lý nội dung do người ngoài kiểm soát.

### 14.1. Least privilege

Worker chỉ có quyền đọc file cụ thể, ghi output vào vùng riêng và cập nhật trạng thái job. Không cấp quyền đọc toàn bộ bucket, secret hoặc database quản trị.

### 14.2. Sandbox

Dùng container/VM hoặc sandbox phù hợp, non-root, filesystem giới hạn, network egress hạn chế và resource budget. Tách parser untrusted khỏi service xử lý giao dịch hoặc identity control.

### 14.3. Dependency maintenance

Cập nhật parser, image library, office converter, archive tool và OCR engine. Theo dõi CVE, vendor advisory và EOL. SBOM giúp xác định worker image nào chứa component dễ tổn thương.

### 14.4. Output validation

Output của parser hoặc converter cũng cần kiểm tra. Thumbnail, extracted text, preview HTML và converted document có thể chứa dữ liệu nhạy cảm hoặc active content.

### 14.5. No arbitrary execution

Không thực thi script, macro, plugin hoặc command từ file upload. Nếu business workflow yêu cầu chạy code do user cung cấp, đó là một chức năng sandbox riêng với threat model và isolation mạnh hơn.

## 15. File serving, preview và download

Cách file được phân phối có thể tạo weakness ngay cả khi upload đã được kiểm tra.

### 15.1. Authorization tại download

Mỗi request cần kiểm tra quyền với file và parent resource hiện tại. Không dựa vào việc user từng được cấp link hoặc biết object key. Kiểm tra quyền khi phát signed URL và khi link được dùng theo kiến trúc.

### 15.2. Content-Disposition

Dùng attachment cho file không cần inline. Nếu cần preview, chuyển qua renderer cô lập hoặc origin riêng. Encode filename đúng chuẩn và không phản chiếu raw header.

### 15.3. Content-Type và nosniff

Trả Content-Type chính xác theo nội dung đã xác minh. Dùng X-Content-Type-Options: nosniff để giảm MIME sniffing. Không phục vụ file không xác định bằng text/html.

### 15.4. Separate origin

Phục vụ user-generated content từ origin riêng không chia sẻ cookie/session của ứng dụng. Dùng CSP và sandbox phù hợp với preview. Không đặt upload directory trong web root có thể thực thi.

### 15.5. CDN và cache

Đảm bảo cache key, authorization và invalidation tôn trọng tenant/file state. Không cache private file ở public cache. Khi file bị revoke hoặc xóa, purge CDN/cache theo policy.

## 16. Metadata, preview và derivative file

Một file gốc có thể tạo ra nhiều derivative mà mỗi bản sao đều cần bảo vệ.

### 16.1. Metadata

Metadata có thể chứa author, GPS, device identifier, internal path hoặc thông tin tổ chức. Loại bỏ metadata không cần trước khi chia sẻ công khai.

### 16.2. Thumbnail và preview

Thumbnail/preview cần có access policy giống file gốc. Không để URL thumbnail dễ đoán hoặc public nếu file gốc private.

### 16.3. OCR và extracted text

Extracted text có thể chứa PII, secret hoặc nội dung độc hại. Index/search pipeline cần tenant scope, retention và access control tương ứng.

### 16.4. Derivative lineage

Gắn file gốc, hash, processor version và derivative ID. Khi file gốc bị quarantine hoặc xóa, xác định và xử lý mọi derivative liên quan.

### 16.5. Retention

Đặt retention cho original, preview, thumbnail, extracted text, temporary file và failed processing output. Không giữ derivative lâu hơn nhu cầu.

## 17. Logging, monitoring và audit

### 17.1. Sự kiện cần ghi

- Uploader principal, tenant và resource.
- Upload session ID và file ID.
- Object key/version và content hash.
- Declared type và detected type.
- File size, record count và upload duration.
- Validation, scanner và CDR version/result.
- State transition và actor thực hiện.
- Download, preview, export và signed URL issuance.
- Quarantine, delete, restore và policy exception.

Không ghi raw file content, secret hoặc signed URL token vào log.

### 17.2. Dấu hiệu cần cảnh báo

- Upload burst hoặc quota vượt ngưỡng.
- Extension/MIME/magic mismatch tăng.
- Parser crash, timeout hoặc memory spike.
- Archive expansion bất thường.
- Nhiều file bị reject từ một principal.
- File được truy cập trước trạng thái approved.
- Cross-tenant download hoặc object key probing.
- Public ACL hoặc bucket policy thay đổi.
- Signed URL được phát hành với expiry/scope bất thường.
- File/derivative tồn tại sau khi đã delete hoặc revoke.

### 17.3. Correlation

Liên kết upload session, file hash, object version, scan job, parser job, download request và tenant. Điều này giúp xác định file nào đã được xử lý và ai đã truy cập.

### 17.4. Audit integrity

Tách quyền ghi audit khỏi quyền sửa/xóa. Giữ retention và timestamp nhất quán. Truy cập raw file hoặc export cũng cần audit.

## 18. Incident response cho file upload độc hại

Khi phát hiện file độc hại, parser compromise hoặc public exposure, cần xác định toàn bộ bản sao và consumer.

### 18.1. Khoanh vùng

- File ID, hash, object version và uploader.
- Tenant, parent resource và upload endpoint.
- Scanner/parser version và trạng thái xử lý.
- Worker, host, container và identity đã xử lý file.
- File gốc, thumbnail, preview, extracted text và backup.
- User, service hoặc partner đã tải file.
- Dấu hiệu thực thi, parser crash hoặc outbound connection.

### 18.2. Các bước ứng phó

1. Đặt file và derivative vào quarantine hoặc revoke access.
2. Dừng job/worker bị ảnh hưởng nếu có dấu hiệu compromise.
3. Preserve logs, object version, hash và scanner evidence.
4. Xác định ai đã upload, đọc, download hoặc xử lý file.
5. Thu hồi signed URL, token và credential có thể bị lộ.
6. Cô lập worker và kiểm tra network egress/process activity.
7. Xóa hoặc giữ evidence theo incident/legal policy.
8. Cập nhật parser/scanner và rebuild worker image nếu cần.
9. Kiểm tra các file khác cùng uploader, hash, parser version hoặc campaign.
10. Purge cache/CDN/index/derivative liên quan.
11. Khôi phục service từ artifact và policy đã xác minh.
12. Retest upload, processing và download flow.

### 18.3. Không chỉ xóa file gốc

File có thể đã được copy vào thumbnail, search index, backup, email hoặc downstream service. Cần lineage và inventory để xác định phạm vi thực tế.

## 19. Kiểm thử unrestricted file upload có phạm vi

Kiểm thử cần xác định endpoint, user/tenant, file type, storage, parser, environment và giới hạn. Dùng file fixture an toàn, file mẫu giả và destination thử nghiệm; không upload malware thật hoặc gây parser exhaustion trên production.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Authentication | Upload không có identity hợp lệ | Bị từ chối |
| Authorization | User upload vào tenant/resource khác | Bị từ chối |
| Type | Extension không nằm allowlist | Bị từ chối |
| MIME | Content-Type giả hoặc không khớp | Không được tin; reject/quarantine |
| Signature | Magic bytes không khớp declared type | Reject/quarantine |
| Parser | File cấu trúc sai | Parser lỗi an toàn, không lộ detail |
| Filename | Filename chứa path/control character | Server key an toàn |
| Collision | Upload trùng tên | Không overwrite file khác |
| Size | File vượt limit | Bị chặn trước xử lý nặng |
| Archive | Expanded size/depth/entry vượt limit | Worker dừng an toàn |
| Active content | HTML/SVG/macro không được phép | Bị từ chối, strip hoặc CDR |
| Polyglot | File có nhiều định dạng | Không dựa vào một signature |
| Quarantine | File chưa scan được truy cập | Bị từ chối |
| Scan failure | Scanner timeout/unavailable | Không fail open |
| TOCTOU | Object thay sau khi scan | Scan state không áp dụng cho version mới |
| Direct upload | Signed URL vượt scope/expiry | Storage từ chối |
| Event | Duplicate storage event | Không lặp side effect |
| Parser isolation | Worker thử truy cập secret/network ngoài scope | Bị chặn |
| Download | User khác tenant tải file | Bị từ chối |
| Serving | File active được preview | Origin/header/sandbox bảo vệ |
| CDN | File bị revoke nhưng cache còn | Cache purge/invalidation |
| Deletion | File bị xóa | Derivative và reference xử lý theo policy |
| Audit | Upload/scan/download/delete | Actor, file ID và result được ghi |

### 19.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm file type hoặc upload endpoint.
- Thay storage bucket, filesystem hoặc signed URL.
- Thay parser, scanner, CDR hoặc worker image.
- Thay size, quota, archive limit hoặc timeout.
- Thay authorization, tenant model hoặc sharing feature.
- Thay download/preview/CDN configuration.
- Thay lifecycle state, retry hoặc queue.
- Thay retention, backup hoặc deletion policy.
- Có CVE mới trong parser hoặc scanner.
- Có incident hoặc phát hiện file bị public ngoài ý muốn.

Mỗi finding cần gắn endpoint, file type, file hash, tenant, parser version, storage object, state, evidence và kết quả retest.

## 20. Ví dụ: upload tài liệu cho tenant SaaS

Một nền tảng SaaS cho phép người dùng upload PDF và hình ảnh để đính kèm vào hồ sơ. File được lưu vào object storage, worker tạo preview và người dùng có quyền mới được tải xuống.

### 20.1. Thiết kế có rủi ro

- Endpoint chỉ kiểm tra extension.
- Filename client được dùng trực tiếp làm object key.
- File được lưu vào bucket public.
- Preview worker chạy với quyền đọc/ghi toàn bộ bucket.
- File được preview ngay trước khi scan xong.
- Tenant ID lấy từ request body.
- Signed URL không có expiry ngắn.
- Thumbnail không có authorization.
- Scanner lỗi thì file tự động được đánh dấu approved.

Những vấn đề này có thể gây active content, overwrite, cross-tenant disclosure, parser compromise và public exposure.

### 20.2. Thiết kế an toàn hơn

1. Xác thực user và kiểm tra quyền upload trên hồ sơ thuộc tenant.
2. Allowlist PDF và image format thực sự cần.
3. Kiểm tra size, extension, MIME, signature và parser structure.
4. Tạo file ID/object key phía server.
5. Lưu vào private quarantine bucket.
6. Gắn object version/hash với upload session.
7. Chạy malware scan và CDR khi phù hợp; lỗi scanner giữ file ở pending/quarantine.
8. Worker preview chạy non-root, sandbox, không có quyền bucket rộng và egress hạn chế.
9. Chỉ promote đúng object version đã scan.
10. Lưu file approved với tenant/resource metadata đáng tin.
11. Download/preview kiểm tra authorization hiện tại và phát signed URL ngắn hạn.
12. Thumbnail, extracted text và cache có policy tương đương file gốc.
13. Audit upload, scan, promote, download và delete.

### 20.3. Luồng tham khảo

~~~text
Authenticated tenant user
          |
          v
Upload authorization + quota
          |
          v
Private quarantine object
          |
          v
Type / signature / size validation
          |
          v
Isolated scan + parser / CDR
          |
          v
Promote verified object version
          |
          v
Private approved storage
          |
          v
Authorized preview / download
~~~

### 20.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Identity | User/service authentication |
| Authorization | Tenant, parent resource và action scope |
| Ingress | Allowlist, size, quota và type verification |
| Storage | Server key, private quarantine và encryption |
| Processing | Scanner, CDR, sandbox và resource limits |
| State | Object version, hash và atomic promotion |
| Delivery | Authorization, short-lived URL và separate origin |
| Operations | Audit, alert, retention và incident response |

## 21. Sai lầm thường gặp

- **Chỉ kiểm tra extension:** file có thể giả extension hoặc chứa nội dung khác.
- **Tin MIME do client gửi:** Content-Type không chứng minh file type.
- **Tin magic bytes là đủ:** signature không chứng minh toàn bộ cấu trúc an toàn.
- **Lưu file vào web root:** file có thể bị phục vụ hoặc thực thi ngoài dự kiến.
- **Dùng filename làm path/object key:** tạo path traversal, collision hoặc overwrite.
- **Scan sau khi file đã available:** consumer có thể đọc trước khi kiểm tra xong.
- **Scanner lỗi thì cho phép:** tạo fail-open path.
- **Không gắn scan result với hash/version:** file có thể bị thay sau khi scan.
- **Không giới hạn decompressed size:** archive có thể làm cạn tài nguyên.
- **Parser chạy với quyền rộng:** một lỗi parser có thể dẫn tới compromise lớn.
- **Bucket public để tiện preview:** file private có thể bị truy cập trực tiếp.
- **Signed URL quá dài hoặc quá rộng:** link bị lộ vẫn dùng được lâu.
- **Bảo vệ file gốc nhưng quên derivative:** thumbnail/index vẫn có thể lộ.
- **Tin CORS là access control:** object policy vẫn phải enforce.
- **Xóa file gốc nhưng bỏ bản sao:** cache, backup và queue vẫn giữ dữ liệu.
- **Không có state machine:** file chưa kiểm tra có thể bị dùng trước.
- **Không kiểm tra tenant ở download:** biết object key có thể dẫn tới IDOR.
- **Không theo dõi parser CVE:** worker vẫn dùng dependency dễ tổn thương.

## 22. Checklist rà soát Unrestricted file upload

- [ ] Tất cả upload ingress gồm API, browser, direct storage, partner, batch và admin được inventory.
- [ ] Mỗi flow có owner, purpose, producer, tenant và consumer.
- [ ] Chỉ cho phép file type cần thiết theo use case.
- [ ] Extension, MIME, magic bytes và parser result được đối chiếu.
- [ ] Unknown/mismatch type bị reject hoặc quarantine.
- [ ] Filename được chuẩn hóa và storage key do server tạo.
- [ ] Path containment, symlink và overwrite/collision được kiểm soát.
- [ ] File size, count, quota, rate và timeout có giới hạn.
- [ ] Archive có giới hạn expanded size, ratio, entry count và nesting depth.
- [ ] File mới upload nằm trong private quarantine.
- [ ] File chưa approved không thể preview, download hoặc xử lý nghiệp vụ.
- [ ] Malware scan/CDR có version, result và fail-closed behavior.
- [ ] Scan result gắn với object hash/version.
- [ ] Parser/worker được cô lập, non-root và có resource/egress limit.
- [ ] Worker identity chỉ có quyền với file/job cần thiết.
- [ ] Upload authorization kiểm tra tenant và parent resource.
- [ ] Download/preview kiểm tra quyền hiện tại.
- [ ] Signed URL có scope và expiry phù hợp.
- [ ] Bucket/object storage không public ngoài policy.
- [ ] File active được phục vụ từ origin riêng hoặc attachment/sandbox phù hợp.
- [ ] Content-Type và nosniff được cấu hình chính xác.
- [ ] Thumbnail, preview, OCR, index và derivative có access/retention policy.
- [ ] Cache/CDN được invalidated khi file revoke hoặc delete.
- [ ] Temporary file, backup, queue và failed job có retention/cleanup.
- [ ] Audit ghi uploader, file ID/hash, scan, state transition, download và delete.
- [ ] Có alert cho parser failure, mismatch, upload spike và public ACL change.
- [ ] Incident response có quarantine, revoke link, isolate worker và preserve evidence.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Unrestricted file upload là weakness ở giao điểm của input validation, storage, parser, identity, authorization và file delivery. Bảo vệ hiệu quả cần allowlist theo nghiệp vụ, xác minh nhiều tín hiệu file type, giới hạn resource, tạo storage key phía server và giữ file mới trong quarantine cho tới khi kiểm tra hoàn tất. Parser và scanner phải được cô lập, có quyền tối thiểu và fail closed; scan result cần gắn với đúng object version. Download, preview, thumbnail, CDN và backup đều phải giữ tenant scope, classification và retention. Khi state machine, audit, monitoring và incident response bao phủ toàn bộ lifecycle, tổ chức có thể giảm nguy cơ file upload trở thành đường thực thi mã, rò rỉ dữ liệu hoặc làm cạn tài nguyên.

