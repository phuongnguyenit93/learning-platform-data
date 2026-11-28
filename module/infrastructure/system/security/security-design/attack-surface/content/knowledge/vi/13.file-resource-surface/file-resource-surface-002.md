# File download

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xác định endpoint, luồng nghiệp vụ và thành phần hạ tầng cung cấp file download.
- Lập bản đồ từ danh tính người yêu cầu tới tài nguyên, storage key, file stream và browser.
- Thiết kế authorization theo user, tenant, object và hành động tải xuống.
- Phân biệt file ID, filename, filesystem path, object key và signed URL.
- Cấu hình HTTP response, MIME type, Content-Disposition, cache và range request phù hợp.
- Nhận diện rủi ro IDOR, path traversal, lộ file nhạy cảm, active content, cache leakage và lạm dụng tài nguyên.
- Quản lý quyền truy cập tạm thời, thu hồi, audit và vòng đời file.
- Kiểm thử chức năng tải file trong phạm vi được phê duyệt và ghi nhận bằng chứng an toàn.

## 1. File download là gì?

**File download (tải tệp xuống)** là chức năng cho phép người dùng hoặc hệ thống lấy nội dung của một file từ ứng dụng, API, máy chủ hoặc object storage. File có thể là tài liệu, ảnh, video, báo cáo, bản export, bản sao lưu, log, gói cài đặt hoặc file đính kèm.

Một luồng download điển hình gồm:

1. Người dùng chọn tài nguyên hoặc mở liên kết tải.
2. Client gửi request tới ứng dụng hoặc storage endpoint.
3. Hệ thống xác thực danh tính và kiểm tra quyền truy cập.
4. Backend tra cứu metadata và vị trí lưu trữ.
5. Storage service mở file hoặc tạo luồng dữ liệu.
6. HTTP layer trả body cùng các response header.
7. Browser hoặc ứng dụng nhận, lưu hoặc hiển thị file.

File download là một phần của output và file-resource attack surface. Chỉ cần một bước kiểm tra quyền hoặc cấu hình response sai, hệ thống có thể làm lộ dữ liệu, cung cấp nội dung chủ động nguy hiểm hoặc gây quá tải tài nguyên.

Một file được lưu an toàn không có nghĩa là đường tải file cũng an toàn. Mỗi lần tải cần được kiểm tra danh tính, quyền, phạm vi tài nguyên và cách nội dung được gửi tới client.

## 2. Bề mặt tấn công của chức năng download

Điểm vào có thể nằm ở:

- Link tải trên web hoặc mobile app.
- API download theo file ID hoặc document ID.
- Endpoint export báo cáo.
- URL chia sẻ file.
- Signed URL do object storage hoặc CDN phát hành.
- Download link trong email hoặc notification.
- Chức năng tải hàng loạt hoặc tạo archive.
- Endpoint preview hoặc thumbnail.
- API nội bộ phục vụ service-to-service.
- Tác vụ nền tạo file rồi cung cấp kết quả.

Các thành phần tham gia có thể gồm identity provider, API gateway, authorization service, database metadata, object storage, CDN, reverse proxy, antivirus scanner, export worker và browser.

~~~mermaid
flowchart TD
    A[User / Client] --> B[Download endpoint]
    B --> C[Authentication]
    C --> D[Authorization: user, tenant, file]
    D --> E[File metadata lookup]
    E --> F[Storage adapter]
    F --> G[(Private object storage)]
    G --> H[File stream]
    H --> I[HTTP response headers]
    I --> J[Browser / client]
    B --> K[Audit event]
    F --> L[CDN or signed URL, if approved]
~~~

Sơ đồ mô tả một kiến trúc tham khảo. Hệ thống thực tế có thể để CDN hoặc object storage phục vụ trực tiếp sau khi backend cấp quyền tạm thời. Khi đó, cần kiểm soát cả bước cấp URL lẫn bước storage xác minh URL.

### 2.1. Câu hỏi lập bản đồ

- Ai có thể yêu cầu tải file?
- File thuộc user, tenant, project hay nhóm nào?
- Quyền được kiểm tra ở endpoint, storage hay cả hai?
- Client gửi file ID, filename hay đường dẫn?
- File được lấy từ local filesystem, object storage hay CDN?
- File có thể được chia sẻ bằng URL dài hạn không?
- Response được browser tải xuống hay render trực tiếp?
- Cache, proxy và log có thể lưu URL hoặc nội dung không?
- File có thể bị thu hồi, xóa hoặc thay đổi trong khi link còn hiệu lực không?
- Có audit được người tải, thời điểm và tài nguyên không?

## 3. Phân biệt định danh file, tên file và vị trí lưu trữ

Các giá trị này có mục đích khác nhau và không nên dùng thay thế cho nhau.

| Giá trị | Ý nghĩa | Cách sử dụng an toàn |
|---|---|---|
| File ID / document ID | Định danh logic của tài nguyên | Client gửi ID; server tra cứu và kiểm tra quyền |
| Filename | Tên hiển thị cho người dùng | Dùng metadata đã xác thực, encode khi đưa vào header hoặc UI |
| Filesystem path | Đường dẫn trong filesystem | Chỉ do server quản lý và kiểm tra containment |
| Object key | Khóa định vị object trong storage | Lưu trong metadata server-side, không coi là quyền truy cập |
| Signed URL | URL mang quyền truy cập tạm thời | Xem như bearer capability, giới hạn và bảo vệ nghiêm ngặt |
| Storage bucket/container | Vùng lưu trữ vật lý hoặc logic | Quyền truy cập chỉ cấp cho service và principal cần thiết |

### 3.1. Client nên gửi định danh logic

API nên nhận document ID hoặc attachment ID. Backend tra cứu metadata, xác minh quyền rồi lấy storage key do server quản lý.

Không nên cho client chỉ định một đường dẫn filesystem hoặc object key tùy ý rồi mở trực tiếp. Việc biết tên file hoặc object key không chứng minh người gọi được phép tải file.

### 3.2. Filename chỉ là metadata hiển thị

Filename gốc có thể chứa ký tự điều khiển, dấu phân cách hoặc ký tự gây nhầm lẫn. Không dùng filename do client gửi để tạo đường dẫn lưu trữ hoặc ghép trực tiếp vào HTTP header.

Nếu cần giữ tên gốc, lưu riêng như metadata, áp dụng chính sách ký tự và encode theo đúng ngữ cảnh hiển thị.

### 3.3. Storage key không phải authorization

Object key khó đoán có thể giảm việc dò tìm nhưng không thay thế kiểm tra quyền. Backend và storage policy cần giới hạn principal, bucket, prefix, method và object phù hợp.

## 4. Authentication và authorization cho download

### 4.1. Xác thực người gọi

Endpoint cần xác định danh tính người dùng hoặc service bằng session, access token, mutual TLS hoặc cơ chế được hệ thống phê duyệt.

Không tin user ID, tenant ID hoặc role do client tự khai báo trong query hay body. Các giá trị này cần được lấy từ danh tính đã xác thực hoặc xác minh với nguồn dữ liệu tin cậy.

### 4.2. Kiểm tra quyền theo tài nguyên

Người dùng có quyền đăng nhập hoặc gọi API không có nghĩa họ được tải mọi file. Backend cần kiểm tra:

- File có tồn tại và đang ở trạng thái được phép tải không?
- File thuộc user, tenant, project hoặc conversation nào?
- Người gọi có vai trò hoặc quan hệ cần thiết với tài nguyên không?
- Hành động download có được phép trong trạng thái hiện tại không?
- File có bị cách ly, khóa, thu hồi hoặc chờ duyệt không?

### 4.3. Kiểm tra quyền mỗi lần tải

Không chỉ kiểm tra quyền khi tạo link hoặc khi file được upload. Quyền có thể thay đổi sau đó: user bị xóa khỏi project, tenant bị khóa, tài liệu bị thu hồi hoặc chia sẻ bị hủy.

Nếu dùng URL trực tiếp hoặc signed URL, cần xác định rõ quyền được đánh giá tại thời điểm cấp link hay mỗi lần truy cập. Đây là một quyết định kiến trúc có ảnh hưởng tới khả năng thu hồi.

### 4.4. Tenant isolation

Tìm file theo ID phải luôn ràng buộc với tenant hoặc principal phù hợp. Không dùng truy vấn chỉ theo file ID nếu ID có thể được đoán, lấy từ log hoặc xuất hiện trong tài liệu khác.

### 4.5. Quyền ở cấp trường và phiên bản

Một user có thể được tải bản PDF đã phát hành nhưng không được tải bản nháp, bản nội bộ hoặc file đính kèm quản trị. Authorization cần xét loại file, trạng thái, version và mục đích nghiệp vụ.

## 5. IDOR và truy cập file trái phép

**Insecure Direct Object Reference (IDOR)** xảy ra khi ứng dụng sử dụng định danh tài nguyên do client cung cấp nhưng không kiểm tra người gọi có quyền truy cập đối tượng đó hay không.

Ví dụ một API có dạng:

~~~http
GET /v1/documents/doc-8472/download
Authorization: Bearer [redacted]
~~~

Việc thay ID tài liệu bằng một ID khác không được phép làm người dùng truy cập file của người khác. Backend phải kiểm tra quyền trên document được tra cứu, không chỉ kiểm tra token hợp lệ.

Biện pháp:

- Kiểm tra ownership, tenant và quan hệ chia sẻ.
- Áp dụng policy ở mọi endpoint download, preview và export.
- Không dựa vào ID khó đoán như biện pháp authorization.
- Kiểm tra quyền trước khi trả metadata nhạy cảm hoặc nội dung file.
- Dùng test hai user và hai tenant để xác nhận cách ly dữ liệu.
- Cân nhắc phản hồi lỗi không tiết lộ file của tenant khác có tồn tại hay không.

Không nên giả định UUID hoặc ID ngẫu nhiên tự loại bỏ IDOR. ID khó đoán chỉ làm giảm khả năng dò tìm; quyền vẫn phải được kiểm tra.

## 6. File visibility và trạng thái tài nguyên

Không phải file nào có trong storage cũng được phép tải.

Một file có thể ở các trạng thái:

- Uploading: chưa hoàn tất ghi file.
- Quarantined: đang cách ly hoặc chờ quét.
- Pending review: chờ phê duyệt.
- Active: được phép truy cập theo policy.
- Restricted: chỉ một số vai trò được tải.
- Revoked: quyền chia sẻ hoặc phát hành đã bị thu hồi.
- Deleted: đã xóa logic hoặc đang chờ xóa vật lý.
- Expired: hết thời gian lưu hoặc quyền truy cập.

Backend cần kiểm tra trạng thái trước khi mở file. Không để endpoint download bỏ qua workflow moderation, scanning hoặc approval.

### 6.1. File chưa được kiểm tra

Không cung cấp file upload chưa hoàn tất hoặc chưa qua quy trình kiểm tra nếu policy yêu cầu cách ly. Có thể lưu file ở bucket hoặc vùng private riêng rồi chỉ chuyển sang vùng phục vụ sau khi xác minh.

### 6.2. File bị thu hồi

Nếu tài liệu bị thu hồi, URL cũ hoặc cache không nên tiếp tục cung cấp nội dung trái với quyết định mới. Cần thiết kế khả năng vô hiệu hóa quyền, purge cache hoặc dùng URL có thời hạn phù hợp.

## 7. HTTP response headers cho file download

Response header quyết định browser hoặc client xử lý nội dung như thế nào. Header cần được tạo từ metadata tin cậy và phù hợp với loại file.

Ví dụ response tải xuống:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
Content-Length: 48210
~~~

Đây là ví dụ minh họa. Giá trị thực tế phụ thuộc phân loại dữ liệu, loại file, cache policy và framework.

### 7.1. Content-Type

Content-Type cần phản ánh loại nội dung thực tế theo metadata hoặc kết quả kiểm tra tin cậy. Không chỉ dựa vào phần mở rộng filename hoặc Content-Type do client gửi lúc upload.

Ví dụ:

- application/pdf cho PDF.
- image/png cho PNG.
- text/csv cho CSV.
- application/octet-stream cho nội dung tải xuống tổng quát khi không xác định hoặc không muốn browser render.

Không dùng một MIME type tùy tiện để che giấu nội dung. Nếu file không tin cậy, cần quyết định rõ tải xuống, preview trong môi trường cách ly hoặc từ chối.

### 7.2. Content-Disposition

attachment thường hướng browser tải file thay vì hiển thị inline. inline có thể yêu cầu browser render nội dung nếu định dạng được hỗ trợ.

Header có thể chứa filename và filename* để hỗ trợ tên Unicode theo chuẩn. Dùng thư viện framework để tạo header đúng chuẩn; không ghép trực tiếp filename không tin cậy vào header.

### 7.3. X-Content-Type-Options

X-Content-Type-Options: nosniff giúp giảm việc browser tự suy đoán MIME type trong các ngữ cảnh được hỗ trợ. Nó không thay thế MIME type chính xác, Content-Disposition hoặc cách ly nội dung chủ động.

### 7.4. Content-Length

Nếu biết chính xác kích thước file, Content-Length giúp client hiển thị tiến trình và kiểm tra truyền tải. Không tính hoặc khai báo sai kích thước. Với stream động, framework có thể bỏ header này hoặc dùng cơ chế truyền phù hợp.

### 7.5. Header khác

Tùy kiến trúc, có thể cần:

- Cache-Control để xác định chính sách lưu cache.
- ETag hoặc Last-Modified cho conditional request.
- Accept-Ranges khi hỗ trợ tải từng phần.
- Content-Range trong response 206.
- Vary khi response thay đổi theo request header hoặc origin.
- Content-Security-Policy cho nội dung được render trong browser, nếu phù hợp.

## 8. Inline preview và attachment download

### 8.1. Khác biệt hành vi

Content-Disposition: inline cho phép browser thử hiển thị nội dung. Content-Disposition: attachment hướng browser tải nội dung xuống. Hành vi cụ thể còn phụ thuộc MIME type, browser, cài đặt và chính sách thiết bị.

Không coi attachment là ranh giới bảo mật duy nhất. File có thể được mở sau khi tải, được xem trước bởi hệ điều hành hoặc được chuyển sang ứng dụng khác.

### 8.2. Nội dung chủ động

HTML, SVG, XML có stylesheet, PDF có tính năng tương tác và một số định dạng khác có thể mang nội dung được diễn giải. Nếu render trực tiếp trên origin ứng dụng, nội dung không tin cậy có thể tương tác với browser trong một ngữ cảnh có quyền liên quan tới origin đó.

Biện pháp:

- Ưu tiên tải xuống với nội dung không cần preview.
- Dùng origin riêng cho file do người dùng tải lên hoặc nội dung không tin cậy.
- Không chia sẻ cookie phiên của ứng dụng chính với origin phục vụ file.
- Nếu preview cần thiết, dùng sandbox và policy browser phù hợp.
- Không cho phép file không tin cậy tự nạp script, stylesheet hoặc tài nguyên ngoài không cần thiết.
- Kiểm thử trên các browser và loại file thực tế được hỗ trợ.

### 8.3. Preview service

Nếu ứng dụng tạo thumbnail hoặc preview, service cần chạy với quyền tối thiểu, giới hạn tài nguyên, parser được cập nhật và vùng lưu trữ tạm cách ly. Không để preview worker có quyền truy cập toàn bộ filesystem hoặc secret không cần thiết.

## 9. Filename và header injection

Filename có thể chứa dấu nháy, dấu phân cách, ký tự xuống dòng hoặc ký tự Unicode gây nhầm lẫn. Nếu nối trực tiếp filename vào Content-Disposition hoặc header khác, có thể tạo header không hợp lệ hoặc header injection.

Nguyên tắc:

- Lấy filename từ metadata server-side đã kiểm tra.
- Dùng API/framework xây dựng Content-Disposition.
- Hỗ trợ filename* theo chuẩn khi cần Unicode.
- Loại bỏ hoặc xử lý ký tự điều khiển theo chính sách.
- Không dùng filename làm đường dẫn lưu trữ.
- Đặt tên fallback an toàn khi filename không hợp lệ.
- Encode filename riêng cho HTML, URL và HTTP header.

Không nên tự viết hàm escaping header bằng cách thay một vài ký tự. Cần dùng thư viện chuẩn và kiểm thử tên Unicode, dấu nháy, dấu chấm và ký tự biên.

## 10. Cache, CDN và nguy cơ lộ file

File download có thể được cache ở browser, reverse proxy, CDN hoặc object storage gateway. Nếu cache key và policy không phù hợp, nội dung riêng tư có thể được phục vụ cho người dùng khác.

### 10.1. Cache-Control theo phân loại dữ liệu

Với file riêng tư hoặc chứa dữ liệu nhạy cảm, cân nhắc:

~~~http
Cache-Control: private, no-store
~~~

no-store ngăn cache lưu response theo quy tắc HTTP tương ứng. private giới hạn cache dùng riêng của client. Chính sách thực tế cần dựa trên yêu cầu dữ liệu và hệ thống cache.

Với file công khai, có thể dùng cache dài hạn nếu URL gắn với phiên bản bất biến và không chứa dữ liệu cá nhân.

### 10.2. Shared cache

Không để CDN cache response theo URL chung trong khi nội dung phụ thuộc user hoặc cookie mà cache key không phân biệt. Nếu CDN cần phục vụ file private, dùng cơ chế xác thực ở edge hoặc signed URL/cookie với policy được thiết kế rõ.

### 10.3. Purge và thu hồi

Khi file bị thu hồi hoặc xóa, cần xem xét cache, replica, preview, thumbnail và URL đã phát hành. Xóa object gốc không đảm bảo bản cache biến mất ngay.

### 10.4. ETag và conditional request

ETag hỗ trợ xác định phiên bản nội dung và giảm truyền tải. Tuy nhiên, server vẫn phải kiểm tra quyền trước khi trả 304 Not Modified. Không để conditional request trở thành đường bỏ qua authorization.

## 11. Signed URL và link chia sẻ

Signed URL là URL chứa chữ ký hoặc thông tin xác thực tạm thời để cấp quyền truy cập tới một tài nguyên. Đây là một dạng bearer capability: ai có URL và đáp ứng điều kiện của nó có thể dùng quyền được cấp.

### 11.1. Khi nào nên dùng?

Signed URL hữu ích khi:

- File lớn cần tải trực tiếp từ object storage.
- Backend muốn tránh proxy toàn bộ byte file.
- Cần chia sẻ file trong thời gian giới hạn.
- CDN cần xác minh quyền tại edge.
- Client hoặc đối tác cần tải file theo một quyền cụ thể.

### 11.2. Giới hạn quyền

Signed URL nên giới hạn:

- Một object hoặc phạm vi nhỏ.
- HTTP method cần thiết.
- Thời gian hiệu lực ngắn theo nhu cầu.
- Content type hoặc response disposition khi nền tảng hỗ trợ ràng buộc.
- Kích thước hoặc điều kiện khác nếu nghiệp vụ cần.
- Số lần sử dụng nếu nền tảng có hỗ trợ và yêu cầu thực tế.

Không cấp URL có quyền đọc toàn bucket hoặc nhiều file khi client chỉ cần một file.

### 11.3. Bảo vệ URL

Signed URL có thể bị lộ trong browser history, proxy log, analytics, email, chat, ticket hoặc Referer tùy cách sử dụng. Vì vậy:

- Không ghi đầy đủ URL vào log.
- Tránh đặt URL trong trang có tài nguyên bên thứ ba không cần thiết.
- Giới hạn thời hạn và quyền.
- Dùng HTTPS.
- Không dùng URL thay thế cho quản lý danh tính dài hạn.
- Có cơ chế phát hành lại và xử lý thu hồi phù hợp.

### 11.4. Thu hồi signed URL

Nhiều signed URL không thể thu hồi riêng lẻ trước khi hết hạn nếu cơ chế ký không có trạng thái. Khi cần thu hồi nhanh, có thể dùng thời hạn ngắn, thay đổi key/policy theo phạm vi, xóa hoặc khóa object, hoặc đưa xác thực qua gateway có trạng thái.

Cần cân nhắc tác động của việc xoay signing key vì có thể vô hiệu hóa nhiều URL đang hoạt động.

## 12. Tải file qua backend và tải trực tiếp từ storage

| Mô hình | Cách hoạt động | Điểm cần kiểm soát |
|---|---|---|
| Backend proxy | Backend kiểm tra quyền rồi stream file cho client | Bộ nhớ, băng thông, timeout và quyền storage |
| Direct object storage | Backend cấp URL tạm; client tải từ storage | Signed URL, expiry, method, object scope và log |
| CDN edge authorization | CDN xác minh token/cookie rồi phục vụ file | Cache key, policy edge, purge và quyền |
| Public static file | File công khai qua URL ổn định | Phân loại công khai, integrity và versioning |

### 12.1. Backend proxy

Ưu điểm là backend có thể kiểm tra quyền mỗi lần tải và kiểm soát response. Cần stream theo luồng để tránh nạp toàn bộ file lớn vào memory. Thiết kế timeout, cancellation và xử lý client disconnect.

### 12.2. Direct storage

Backend xác minh quyền trước khi ký URL. Storage policy chỉ cho phép object và hành động cần thiết. URL phải hết hạn phù hợp và không bị phát tán qua log hoặc trang khác.

### 12.3. CDN

CDN có thể giảm tải và cải thiện hiệu năng, nhưng cần bảo đảm edge không phục vụ nhầm file private. Kiểm thử cache hit/miss, origin authorization, signed cookie/URL và purge.

## 13. Range request và tải từng phần

HTTP Range cho phép client yêu cầu một phần của file. Browser hoặc download manager có thể dùng để tiếp tục tải hoặc lấy một vùng byte.

Ví dụ:

~~~http
GET /v1/documents/doc-8472/download HTTP/1.1
Range: bytes=0-1023
~~~

Server có thể trả:

~~~http
HTTP/1.1 206 Partial Content
Accept-Ranges: bytes
Content-Range: bytes 0-1023/48210
Content-Length: 1024
~~~

### 13.1. Authorization không thay đổi

Mỗi request range vẫn phải áp dụng quyền phù hợp. Không cho phép client lấy các phần của file nếu không có quyền tải toàn bộ tài nguyên theo policy.

### 13.2. Kiểm tra range

Xử lý range không hợp lệ, ngoài kích thước, trùng lặp hoặc quá nhiều range theo chuẩn và khả năng của framework. Có thể từ chối nhiều range nếu không cần hỗ trợ.

### 13.3. Resource exhaustion

Request range phức tạp hoặc lặp nhiều lần có thể tăng tải CPU, I/O và số kết nối. Đặt giới hạn số range, kích thước phản hồi, tần suất và thời gian xử lý.

### 13.4. Resume và thay đổi file

Nếu file thay đổi giữa các lần tải, client có thể ghép các phần từ nhiều phiên bản. Dùng ETag hoặc validator phù hợp để xác định phiên bản và xử lý If-Range theo đúng semantics.

## 14. Tải file lớn, stream và xử lý lỗi

### 14.1. Stream thay vì nạp toàn bộ file

Với file lớn, backend nên stream từ storage tới response thay vì đọc toàn bộ vào memory. Điều này giảm memory pressure nhưng vẫn cần giới hạn số stream đồng thời và băng thông.

### 14.2. Timeout và cancellation

Thiết lập timeout phù hợp, xử lý client disconnect và hủy thao tác storage khi không còn cần thiết. Tránh để request bị ngắt nhưng backend tiếp tục đọc file không giới hạn.

### 14.3. Kiểm tra kích thước và trạng thái

Xác minh file tồn tại, trạng thái cho phép tải và kích thước nằm trong policy. Nếu file được tạo động, kiểm soát thời gian tạo, dung lượng và cleanup.

### 14.4. Xử lý lỗi nhất quán

Không gửi một phần file rồi đổi response thành trang lỗi HTML trong cùng stream. Khi lỗi xảy ra trước khi bắt đầu response, trả mã lỗi và format nhất quán. Khi stream đã bắt đầu, đóng kết nối an toàn và ghi nhận lỗi nội bộ.

### 14.5. Temporary file

Nếu cần tạo file tạm, dùng tên do server tạo, thư mục riêng, quyền tối thiểu và cleanup có kiểm soát. Không đặt file tạm trong thư mục công khai trước khi hoàn tất và xác minh.

## 15. Bảo vệ file export và download hàng loạt

Export thường tổng hợp dữ liệu từ nhiều bản ghi và có thể tạo file CSV, XLSX, PDF, XML hoặc ZIP.

Cần kiểm soát:

- Quyền trên từng bản ghi được đưa vào export.
- Phạm vi tenant và bộ lọc phía server.
- Quyền tạo export và tải kết quả.
- Kích thước, thời gian và số lượng record.
- File tạm và thời hạn lưu.
- Người nhận và link tải.
- Nội dung nhạy cảm trong báo cáo.
- Audit về ai tạo, ai tải và dữ liệu thuộc phạm vi nào.

### 15.1. CSV và spreadsheet formula

CSV hoặc spreadsheet export có thể chứa nội dung bắt đầu bằng ký tự được spreadsheet diễn giải thành công thức. Nếu dữ liệu do người dùng kiểm soát được export, cần có quy tắc xử lý formula injection phù hợp với công cụ mở file và yêu cầu nghiệp vụ.

Không chỉ dựa vào phần mở rộng CSV hoặc XLSX để kết luận file an toàn.

### 15.2. Archive export

ZIP chứa nhiều file cần kiểm tra quyền của từng file trước khi đóng gói. Tên entry cần được tạo an toàn; không dùng đường dẫn tùy ý do client gửi. Giới hạn số lượng, tổng kích thước và thời gian tạo archive.

### 15.3. Export bất đồng bộ

Job export cần gắn với user/service identity đã được xác thực. Khi job hoàn tất, kiểm tra quyền tải ở thời điểm người dùng lấy kết quả hoặc áp dụng rõ ràng chính sách quyền tại thời điểm tạo. Không để job ID dễ đoán trở thành quyền truy cập file.

## 16. Browser, origin và nội dung file không tin cậy

### 16.1. Same-origin risk

Nếu file HTML hoặc SVG không tin cậy được phục vụ từ cùng origin với ứng dụng, browser có thể xử lý nội dung trong một ngữ cảnh có quyền truy cập liên quan tới origin đó.

### 16.2. Tách origin phục vụ file

Có thể dùng domain hoặc subdomain riêng cho nội dung do người dùng tải lên. Không chia sẻ cookie phiên của ứng dụng chính với origin này. Cấu hình DNS, TLS, cookie domain và CORS để duy trì ranh giới.

### 16.3. Sandbox và CSP

Nếu cần preview HTML hoặc nội dung chủ động, dùng sandbox iframe và Content Security Policy phù hợp. Chỉ cấp quyền cần thiết; tránh cho nội dung không tin cậy truy cập top-level navigation, script hoặc tài nguyên ngoài không cần thiết.

### 16.4. Download không loại bỏ mọi rủi ro

File được tải xuống vẫn có thể được mở bằng browser, Office, PDF reader hoặc ứng dụng khác. Người dùng cần biết nguồn và loại file; hệ thống cần bảo đảm nội dung được kiểm tra theo chính sách trước khi cung cấp.

## 17. CORS, CSRF và download link

### 17.1. CORS

CORS kiểm soát việc JavaScript từ origin khác có thể đọc response hay không. CORS không thay thế authorization và không ngăn mọi cách người dùng tải URL trực tiếp.

Nếu endpoint dùng cookie credential cross-origin, chỉ cho phép origin cụ thể và cấu hình credentials theo đúng policy.

### 17.2. CSRF

Nếu download endpoint dùng session cookie, request có thể được gửi tự động trong một số ngữ cảnh browser. Tác động có thể gồm rò rỉ dữ liệu qua các luồng tích hợp hoặc làm lộ thông tin qua response mà attacker có thể quan sát trong điều kiện cụ thể.

Đánh giá CSRF dựa trên cách endpoint xác thực, SameSite cookie, CORS, loại request và khả năng đọc response. Dùng CSRF protection cho các hành động thay đổi trạng thái; với download nhạy cảm, kiểm tra origin và chính sách session phù hợp.

### 17.3. Link trong email và notification

Không đưa signed URL có quyền rộng hoặc thời hạn dài vào nội dung dễ bị chuyển tiếp. Tránh link chứa token trong nơi bị ghi log hoặc thu thập analytics. Nếu email cần link, dùng luồng xác thực và cấp quyền có thời hạn phù hợp.

## 18. Malware scanning, quarantine và kiểm soát nội dung

File có thể được lưu từ upload, import hoặc hệ thống bên ngoài trước khi được tải xuống.

Các kiểm soát có thể gồm:

- Quarantine trước khi phát hành.
- Malware scanning theo loại file và rủi ro.
- Kiểm tra định dạng thực tế.
- Cập nhật engine và signature.
- Giới hạn file lớn hoặc định dạng không hỗ trợ.
- Kiểm tra kết quả scan và thời điểm scan.
- Cách ly khi scan lỗi hoặc không xác định.
- Quy trình xử lý file được phát hiện độc hại.

Không coi antivirus là bảo đảm tuyệt đối. File có thể chứa nội dung nguy hiểm chưa được phát hiện hoặc khai thác parser của ứng dụng preview. Kết hợp sandbox, least privilege, cập nhật thư viện và giới hạn xử lý.

## 19. Logging, audit và phát hiện bất thường

Download là một sự kiện truy cập dữ liệu. Audit cần đủ thông tin để trả lời ai đã tải gì, khi nào, từ đâu và kết quả ra sao.

### 19.1. Metadata nên ghi

- Request ID và thời điểm.
- User ID hoặc service identity đã xác thực.
- Tenant/project và file ID.
- Loại thao tác: download, preview, export hoặc range.
- Kết quả authorization.
- Kích thước file hoặc số byte được truyền nếu phù hợp.
- Client/application và endpoint.
- Storage/CDN route hoặc signed URL issuance event.
- Policy/version và correlation ID.

Không ghi token, cookie, signed URL đầy đủ hoặc nội dung file vào log. Với signed URL, có thể ghi credential ID hoặc fingerprint an toàn thay vì giá trị URL.

### 19.2. Tín hiệu cần cảnh báo

- Một tài khoản tải số lượng file lớn bất thường.
- Một client truy cập nhiều tenant hoặc nhiều loại tài liệu.
- Nhiều request download bị từ chối liên tiếp.
- Signed URL được sử dụng sau thời gian hoặc từ ngữ cảnh không mong đợi.
- File bị thu hồi nhưng vẫn có request truy cập.
- Export lớn được tạo hoặc tải ngoài quy trình.
- CDN trả cache hit cho tài nguyên private không đúng policy.
- Một service tải file ngoài quan hệ phụ thuộc đã biết.

Một lượt tải lớn có thể hợp lệ theo nghiệp vụ. Kết hợp identity, scope, tần suất, dữ liệu, thời điểm và approval trước khi kết luận bất thường.

## 20. Quy trình kiểm thử file download có kiểm soát

### Bước 1: Xác nhận phạm vi

Ghi ứng dụng, endpoint, môi trường, tenant, tài khoản thử, file fixture và loại thao tác được phép. Không tải file thật của người khác hoặc dữ liệu ngoài phạm vi.

### Bước 2: Thu thập kiến trúc

Xác định backend proxy hay direct storage, CDN, bucket, metadata store, authorization policy, link issuance và cache.

### Bước 3: Kiểm tra trường hợp hợp lệ

Dùng file giả được tạo cho kiểm thử. Xác nhận người có quyền tải đúng file, kích thước và nội dung khớp, response header phù hợp.

### Bước 4: Kiểm tra authorization

Dùng hai tài khoản và hai tenant fixture. Xác nhận tài khoản A không tải được file của B bằng cách thay ID, URL hoặc reference. Kiểm tra cả download, preview, export và range request.

### Bước 5: Kiểm tra trạng thái file

Xác nhận file pending, quarantined, revoked, expired hoặc deleted không được tải theo policy. Kiểm tra link cũ sau khi quyền chia sẻ bị thu hồi.

### Bước 6: Kiểm tra HTTP headers

Xác minh Content-Type, Content-Disposition, filename, nosniff, cache policy, Content-Length và range behavior. Dùng tên file giả có Unicode và ký tự biên để kiểm tra header handling.

### Bước 7: Kiểm tra browser

Xác nhận file không tin cậy không được render trong origin nhạy cảm. Nếu có preview, kiểm tra origin riêng, sandbox, CSP và nội dung sau transform.

### Bước 8: Kiểm tra cache và CDN

Kiểm tra cache hit/miss giữa hai user, hai tenant và sau khi thu hồi quyền. Xác nhận purge hoặc expiration theo policy.

### Bước 9: Kiểm tra signed URL

Xác nhận URL giới hạn object, method và thời hạn; URL hết hạn bị từ chối; URL không xuất hiện trong log. Thử nghiệm chỉ trên object fixture.

### Bước 10: Kiểm tra tải từng phần và file lớn

Dùng file test có kích thước được phê duyệt để kiểm tra range, resume, timeout, cancellation và giới hạn đồng thời. Không tạo tải quá mức trên production.

### Bước 11: Ghi bằng chứng và hồi quy

Ghi request ID, file fixture ID, user test, response status, header và kết quả. Không đưa token hoặc nội dung nhạy cảm vào báo cáo.

## 21. Ví dụ thực tế: tải hợp đồng từ private object storage

Một ứng dụng quản lý hợp đồng lưu file trong private object storage. Người dùng mở trang hợp đồng và chọn tải PDF. Backend có thể proxy file hoặc phát hành signed URL ngắn hạn.

Quy trình thiết kế và đánh giá:

1. **Lập bản đồ:** xác định web app, API, identity provider, database metadata, storage và CDN.
2. **Xác thực:** xác minh session hoặc access token của người dùng.
3. **Tra cứu:** lấy document ID, tenant, owner, trạng thái và object key từ database.
4. **Phân quyền:** kiểm tra người dùng có quyền xem và tải đúng hợp đồng.
5. **Kiểm tra trạng thái:** chỉ cấp file ở trạng thái active và đã qua quy trình kiểm tra.
6. **Chọn phương thức:** proxy stream nếu cần kiểm soát từng request; hoặc ký URL giới hạn một object và thời gian ngắn nếu tải trực tiếp phù hợp.
7. **Tạo response:** đặt application/pdf, Content-Disposition attachment, nosniff và cache policy riêng tư.
8. **Ghi audit:** lưu user, tenant, document ID, request ID, thời điểm và kết quả; không lưu signed URL.
9. **Thu hồi:** khi hợp đồng bị thu hồi, vô hiệu hóa quyền cấp link mới và xử lý cache/URL đang tồn tại theo thiết kế.
10. **Kiểm thử:** dùng hai tenant fixture để xác nhận không thể truy cập chéo và URL hết hạn không còn được chấp nhận.

Kết quả mong muốn là file chỉ được cấp cho người có quyền, URL không mang quyền rộng hoặc kéo dài không cần thiết, và mọi lần truy cập có thể được truy vết.

## 22. Mẫu inventory cho file download

| Trường | Nội dung |
|---|---|
| Download ID | Mã định danh luồng tải |
| Application/endpoint | Ứng dụng và route |
| File class | Tài liệu, ảnh, export, media hoặc archive |
| Data classification | Mức nhạy cảm |
| Identity | User, service hoặc client |
| Authorization policy | Quyền user, tenant, object và action |
| Storage backend | Filesystem, object storage hoặc CDN |
| Storage key source | Metadata server-side |
| Delivery model | Proxy, signed URL, CDN hoặc public |
| MIME policy | Cách xác định Content-Type |
| Disposition | Attachment hoặc inline |
| Cache policy | Private/no-store hoặc public immutable |
| Range policy | Có hỗ trợ và giới hạn |
| URL expiry/revocation | Thời hạn và cách thu hồi |
| Browser isolation | Origin, sandbox và CSP nếu cần |
| Audit | Sự kiện và trường log |
| Owner/review | Nhóm và ngày rà soát |

Ví dụ metadata minh họa:

~~~yaml
download_id: CONTRACT-PDF-021
endpoint: GET /v1/documents/{documentId}/download
file_class: confidential_document
identity: authenticated_user
authorization:
  tenant_scoped: true
  document_permission: download
storage:
  backend: private_object_storage
  key_source: server_side_metadata
delivery:
  model: short_lived_signed_url
  method: GET
  object_scope: single_object
  expiry: 5m
http:
  content_type: application/pdf
  content_disposition: attachment
  nosniff: true
  cache_control: private_no_store
range:
  enabled: true
  limits: enforced
audit:
  record_download: true
  store_signed_url: false
owner: document-platform
review_date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Policy thực tế cần được owner xác nhận theo loại dữ liệu, storage provider và yêu cầu thu hồi.

## 23. Những sai lầm thường gặp

**Chỉ kiểm tra người dùng đã đăng nhập:** phải kiểm tra quyền trên từng file, tenant và hành động.

**Dùng file ID khó đoán thay cho authorization:** ID ngẫu nhiên không ngăn IDOR nếu backend thiếu kiểm tra quyền.

**Dùng filename làm storage path:** filename là metadata hiển thị, không phải đường dẫn hoặc object key đáng tin cậy.

**Cho rằng signed URL là bí mật tuyệt đối:** URL có thể bị sao chép, ghi log hoặc chuyển tiếp. Hãy giới hạn quyền và thời hạn.

**Dùng URL dài hạn cho file riêng tư:** quyền có thể thay đổi trước khi URL hết hạn. Cần có kế hoạch thu hồi hoặc xác thực ở mỗi request.

**Trả file private qua shared cache:** cache key không đúng có thể làm lộ dữ liệu giữa user hoặc tenant.

**Chỉ đặt Content-Disposition attachment:** file vẫn có thể được mở bởi ứng dụng khác; cần phân loại nội dung và kiểm soát browser origin.

**Tin phần mở rộng file:** MIME type phải dựa trên metadata hoặc kiểm tra tin cậy, không chỉ filename.

**Bỏ qua range request:** mỗi request byte range vẫn cần authorization và giới hạn tài nguyên.

**Không kiểm tra quyền trước 304:** conditional request vẫn phải tuân thủ authorization.

**Ghi signed URL vào log:** URL có thể mang quyền truy cập như bearer credential.

**Xóa file gốc nhưng quên cache:** bản sao trong CDN, preview hoặc replica có thể vẫn tồn tại.

**Không audit lượt tải:** thiếu bằng chứng khiến việc điều tra rò rỉ dữ liệu khó khăn.

## 24. Checklist rà soát file download

- [ ] Đã kiểm kê mọi endpoint, link, export và luồng tải trực tiếp.
- [ ] Client gửi file ID hoặc document ID thay vì đường dẫn tùy ý.
- [ ] Filename, filesystem path và object key được tách biệt.
- [ ] Danh tính người gọi được xác minh.
- [ ] Authorization kiểm tra user, tenant, object, trạng thái và action.
- [ ] Quyền được kiểm tra tại thời điểm tải theo policy.
- [ ] File quarantined, revoked, expired hoặc deleted được xử lý đúng.
- [ ] Storage bucket và object chỉ cấp quyền cho principal cần thiết.
- [ ] Content-Type dựa trên metadata hoặc xác định tin cậy.
- [ ] Content-Disposition và filename được tạo bằng thư viện an toàn.
- [ ] X-Content-Type-Options được cấu hình phù hợp.
- [ ] Nội dung chủ động được tải xuống hoặc phục vụ qua origin cách ly.
- [ ] Preview dùng sandbox/CSP khi cần.
- [ ] Cache-Control và CDN cache key không làm lộ file private.
- [ ] Signed URL giới hạn object, method và thời hạn.
- [ ] Signed URL không bị ghi đầy đủ vào log hoặc analytics.
- [ ] Cơ chế thu hồi và purge cache được xác định.
- [ ] Range request và conditional request vẫn kiểm tra quyền.
- [ ] File lớn được stream với timeout và giới hạn đồng thời.
- [ ] Export kiểm tra quyền trên từng record và file kết quả.
- [ ] Malware scan/quarantine có trạng thái rõ ràng.
- [ ] Audit ghi người tải, tài nguyên, thời điểm và kết quả.
- [ ] Kiểm thử IDOR, tenant isolation, headers, cache, signed URL và browser.
- [ ] Owner, bằng chứng và lịch rà soát được ghi nhận.

## 25. Kết luận

File download là một đường truy cập dữ liệu có giá trị cao vì nó chuyển nội dung từ vùng lưu trữ tới người dùng hoặc hệ thống khác. Rủi ro không chỉ nằm ở URL mà còn ở authorization, tenant isolation, storage mapping, trạng thái file, signed URL, HTTP headers, browser rendering, cache, range request và audit.

Thiết kế an toàn nên dùng định danh logic, tra cứu storage key phía server, kiểm tra quyền theo tài nguyên ở thời điểm phù hợp, giới hạn signed URL, stream file có kiểm soát và cấu hình response theo loại nội dung. Cần cách ly nội dung chủ động, bảo vệ cache/CDN, xử lý thu hồi và ghi audit mà không làm lộ credential. Kiểm thử bằng fixture và nhiều principal giúp xác nhận file chỉ tới đúng người nhận trong toàn bộ vòng đời.

## Thuật ngữ cần nhớ

- **File download:** chức năng truyền file từ hệ thống tới client hoặc consumer.
- **IDOR:** lỗi truy cập đối tượng trực tiếp khi thiếu kiểm tra quyền.
- **Object key:** định danh vị trí object trong storage.
- **Signed URL:** URL có chữ ký hoặc token cấp quyền truy cập trong điều kiện giới hạn.
- **Bearer capability:** giá trị mà người nắm giữ có thể sử dụng để thực hiện quyền được cấp.
- **Content-Type:** HTTP header khai báo định dạng nội dung.
- **Content-Disposition:** HTTP header hướng dẫn browser hiển thị inline hoặc tải attachment.
- **Range request:** request lấy một phần byte của tài nguyên.
- **ETag:** validator nhận diện phiên bản biểu diễn của tài nguyên.
- **CDN:** mạng phân phối nội dung qua các điểm phục vụ phân tán.
- **Cache leakage:** rò rỉ dữ liệu do cache phục vụ response sai người hoặc sai ngữ cảnh.
- **Tenant isolation:** bảo đảm dữ liệu và tài nguyên của tenant không bị truy cập chéo.
- **Quarantine:** vùng cách ly file chưa được xác minh hoặc phê duyệt.
- **Data minimization:** chỉ cung cấp dữ liệu cần thiết cho mục đích và quyền của caller.

