# Upload endpoint

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao endpoint tải tệp lên là một điểm vào quan trọng của web attack surface.
- Xác định tài sản, dữ liệu, actor, trust boundary và các đường đi có thể phát sinh từ một luồng upload.
- Thiết kế kiểm soát xác thực, phân quyền, loại tệp, nội dung, tên tệp, dung lượng và tần suất.
- Tổ chức lưu trữ cách ly, quét an toàn, xử lý bất đồng bộ và chỉ công bố tệp sau khi hoàn tất kiểm tra.
- Giảm rủi ro path traversal, thực thi nội dung, malware, archive bomb, SSRF và cạn kiệt tài nguyên.
- Kiểm thử endpoint theo phạm vi được phê duyệt, theo dõi thay đổi và xử lý sự cố liên quan tới tệp.

## 1. Upload endpoint trong web attack surface

**Upload endpoint** là giao diện HTTP hoặc API cho phép người dùng hay hệ thống gửi tệp tới ứng dụng. Tệp có thể là ảnh đại diện, tài liệu, báo cáo, tệp đính kèm, dữ liệu nhập hàng loạt, gói cấu hình hoặc nội dung do đối tác gửi tới.

Một luồng upload thường đi qua nhiều thành phần: trình duyệt hoặc ứng dụng, reverse proxy, API gateway, web application, dịch vụ xác thực, hàng đợi, object storage, bộ quét malware, parser và dịch vụ tải xuống. Mỗi thành phần tạo thêm giao diện, quyền và ranh giới tin cậy cần quản lý.

Upload endpoint có rủi ro đặc thù vì hệ thống nhận dữ liệu có cấu trúc và nội dung do bên gửi kiểm soát. Tệp có thể chứa dữ liệu sai định dạng, dữ liệu quá lớn, nội dung chủ động, cấu trúc nén bất thường hoặc thông tin nhạy cảm. Tệp cũng có thể được lưu lại, xử lý bằng parser, chia sẻ với người dùng khác hoặc phục vụ qua web server. Một lỗi ở bước tiếp nhận có thể ảnh hưởng tới nhiều bước sau.

Bề mặt tấn công của upload không chỉ là URL nhận multipart request. Nó bao gồm:

- Cơ chế đăng nhập và phân quyền người được upload.
- API tạo upload session, endpoint nhận nội dung và API hoàn tất upload.
- Cách kiểm tra tên, phần mở rộng, MIME type, chữ ký định dạng và nội dung.
- Bộ nhớ tạm, thư mục tạm, object storage, bucket và quyền truy cập.
- Bộ quét virus, dịch vụ chuyển đổi tài liệu, image processor và parser.
- Hàng đợi, worker, callback và webhook dùng để xử lý bất đồng bộ.
- Endpoint tải xuống, preview, export hoặc chia sẻ tệp.
- Log, metadata, backup, retention và quy trình xóa.

Một thiết kế an toàn phải kiểm soát toàn bộ vòng đời tệp từ lúc yêu cầu upload được tạo cho tới khi tệp được xóa hoặc hết thời hạn lưu.

## 2. Xác định tài sản, actor và trust boundary

Trước khi thiết kế kiểm soát, hãy mô tả ai gửi tệp, tệp được dùng cho mục đích gì và hệ thống sẽ xử lý nó ở đâu.

### 2.1. Actor và nguồn dữ liệu

Các actor thường gặp:

| Actor | Mục đích | Rủi ro cần xem xét |
|---|---|---|
| Người dùng đã đăng nhập | Gửi ảnh, tài liệu hoặc tệp đính kèm | Lạm dụng quyền, gửi nội dung không phù hợp, vượt quota |
| Người dùng ẩn danh | Gửi biểu mẫu hoặc tài liệu công khai | Spam, tự động hóa, cạn kiệt tài nguyên |
| Nhân viên hoặc quản trị viên | Nhập dữ liệu, tải tài liệu nội bộ | Quyền quá rộng, thao tác nhầm, tài khoản bị chiếm |
| Hệ thống tích hợp | Gửi tệp từ đối tác hoặc dịch vụ khác | Credential bị lộ, dữ liệu không đáng tin, retry trùng |
| Worker nội bộ | Xử lý, chuyển đổi hoặc quét tệp | Parser bị khai thác, quyền lưu trữ quá rộng |

Không coi tệp do nhân viên hoặc hệ thống nội bộ gửi là đáng tin mặc định. Tài khoản hợp lệ có thể bị chiếm quyền và hệ thống tích hợp có thể gửi dữ liệu lỗi hoặc bị thao túng.

### 2.2. Tài sản cần bảo vệ

- Tệp gốc và tệp đã xử lý.
- Dữ liệu người dùng, dữ liệu khách hàng và metadata đi kèm.
- Storage account, bucket, filesystem, database và khóa mã hóa.
- Máy chủ ứng dụng, worker, parser và scanner.
- Danh tính, token, service account và quyền ghi/đọc/xóa.
- Tính sẵn sàng của endpoint, storage và dịch vụ xử lý.
- Tính toàn vẹn của trạng thái upload và kết quả quét.
- Log, audit trail và bằng chứng phục vụ điều tra.

### 2.3. Ranh giới tin cậy trong luồng upload

Một luồng điển hình có các ranh giới:

1. Từ thiết bị hoặc hệ thống bên gửi vào reverse proxy/API gateway.
2. Từ HTTP request vào ứng dụng và vùng xử lý dữ liệu chưa tin cậy.
3. Từ ứng dụng vào storage hoặc hàng đợi.
4. Từ vùng quarantine sang worker xử lý.
5. Từ worker sang kho đã được xác minh.
6. Từ kho tệp sang người dùng hoặc dịch vụ tải xuống.
7. Từ ứng dụng sang nhà cung cấp quét hoặc chuyển đổi tài liệu.

Tại mỗi ranh giới, xác định danh tính, quyền, dữ liệu đi qua, cách kiểm tra và cách ghi nhận. Một API gateway có xác thực không có nghĩa nội dung tệp đã an toàn. Một worker nằm trong mạng riêng cũng không nên được phép thực thi mọi tệp nhận được.

### 2.4. Sơ đồ luồng cơ bản

~~~text
Người dùng / hệ thống tích hợp
             |
             v
      Upload API / Gateway
             |
       AuthN + AuthZ
             |
             v
      Upload validation
             |
             v
       Quarantine storage
             |
             v
        Scan / parse
             |
       +-----+------+
       |            |
       v            v
   Rejected      Accepted
                    |
                    v
             Private storage
                    |
                    v
          Authorized download
~~~

Tệp đi vào quarantine trước khi được công bố. Chỉ trạng thái được xác minh mới cho phép bước tiếp theo. Cách triển khai cụ thể có thể khác nhau, nhưng ranh giới giữa nội dung chưa tin cậy và nội dung đã được chấp nhận phải rõ ràng.

## 3. Threat model cho upload endpoint

Hãy bắt đầu bằng các câu hỏi:

- Ai có thể gọi endpoint và họ được phép gắn tệp vào đối tượng nào?
- Người gửi có thể kiểm soát những trường nào: tên tệp, MIME type, kích thước, metadata, nội dung, số phần hoặc callback?
- Tệp được lưu ở đâu, ai có thể đọc hoặc ghi, và nó có thể được truy cập qua URL công khai không?
- Những thành phần nào phân tích hoặc thực thi nội dung tệp?
- Tệp có được chia sẻ giữa tenant hoặc người dùng không?
- Điều gì xảy ra khi scanner chậm, lỗi, timeout hoặc trả kết quả không xác định?
- Có thể ghi đè tệp đã được quét bằng nội dung khác không?
- Có giới hạn dung lượng, số lượng, thời gian và chi phí không?

### 3.1. Các nhóm đe dọa

| Nhóm | Ví dụ | Tác động có thể có |
|---|---|---|
| Authentication / authorization failure | Người chưa đăng nhập upload được; người dùng gắn tệp vào hồ sơ của người khác | Lộ dữ liệu, sửa dữ liệu trái phép |
| File type confusion | Phần mở rộng hoặc MIME không phản ánh nội dung thật | Parser xử lý sai, nội dung chủ động được phục vụ |
| Path / name handling | Tên chứa đường dẫn, ký tự điều khiển hoặc tên trùng | Ghi đè, lưu sai vị trí, lỗi hiển thị |
| Malicious content | Tài liệu hoặc ảnh được tạo có chủ đích để kích hoạt lỗi parser | Thực thi mã trong worker, chiếm quyền dịch vụ |
| Active content serving | HTML hoặc SVG được phục vụ cùng origin ứng dụng | Script chạy trong ngữ cảnh tin cậy |
| Resource exhaustion | Tệp lớn, nhiều upload đồng thời, archive bomb | Cạn bộ nhớ, CPU, disk, quota hoặc chi phí |
| Cross-tenant access | Tệp của tenant này được đọc bởi tenant khác | Rò rỉ dữ liệu |
| State / race condition | Tệp được tải xuống trước khi quét xong hoặc bị thay sau khi quét | Nội dung chưa xác minh được sử dụng |
| Storage exposure | Bucket hoặc object ACL công khai ngoài ý muốn | Truy cập dữ liệu ngoài phạm vi |
| SSRF through import | Tính năng nhập tệp từ URL truy cập đích nội bộ | Truy cập dịch vụ nội bộ hoặc metadata endpoint |

Threat model nên gắn mỗi rủi ro với tài sản, điểm vào, trust boundary, điều kiện khai thác, tác động và kiểm soát hiện có. Tránh chỉ liệt kê tên lỗ hổng mà không chỉ ra đường đi tới tài sản.

## 4. Xác thực, phân quyền và chống giả mạo yêu cầu

### 4.1. Authentication

Nếu upload dành cho người dùng đã đăng nhập, endpoint cần xác minh phiên hoặc token theo cơ chế của ứng dụng. Với API tích hợp, dùng credential riêng cho từng client hoặc workload, có phạm vi quyền và khả năng thu hồi rõ ràng.

Endpoint upload công khai cần có biện pháp chống lạm dụng phù hợp như CAPTCHA hoặc challenge theo rủi ro, giới hạn tần suất, quota, xác minh email hoặc cơ chế kiểm duyệt. CAPTCHA không thay thế rate limit hay kiểm soát chi phí.

### 4.2. Authorization theo đối tượng

Xác thực người dùng chỉ trả lời “ai đang gọi?”. Ứng dụng còn phải kiểm tra “người này có quyền upload vào đối tượng nào?”.

Ví dụ, người dùng có thể được phép tải tệp lên hồ sơ của chính họ nhưng không được phép gắn tệp vào hồ sơ của tenant khác. Server phải lấy tenant và quyền từ context đã xác minh, không tin giá trị `tenant_id`, `owner_id` hoặc `user_id` do client tự gửi mà không kiểm tra.

Kiểm tra phân quyền ở phía server cho từng thao tác:

- Tạo upload session.
- Gửi từng phần hoặc hoàn tất upload.
- Hủy upload.
- Xem trạng thái quét.
- Đọc hoặc tải xuống tệp.
- Chia sẻ, đổi chủ sở hữu hoặc xóa tệp.

Mỗi lần truy cập tệp phải kiểm tra quyền trên object và quan hệ với nghiệp vụ. ID khó đoán không thay thế authorization.

### 4.3. CSRF và CORS

Nếu ứng dụng dùng cookie để xác thực, request upload có thể chịu rủi ro Cross-Site Request Forgery (CSRF). Áp dụng CSRF token hoặc cơ chế chống CSRF phù hợp; cân nhắc SameSite cookie và kiểm tra Origin/Referer theo chính sách.

CORS kiểm soát việc trình duyệt cho phép JavaScript từ origin khác đọc phản hồi. CORS không phải cơ chế xác thực hoặc phân quyền và không ngăn client ngoài trình duyệt gọi API. Không dùng cấu hình CORS như lớp bảo vệ duy nhất.

### 4.4. Token và upload session

Upload session giúp ràng buộc một lần upload với người dùng, đối tượng nghiệp vụ, loại tệp, quota và thời hạn. Session cần:

- Được tạo sau khi kiểm tra quyền.
- Có ID khó đoán và thời hạn ngắn phù hợp.
- Gắn với owner, tenant và mục đích cụ thể.
- Giới hạn số phần, tổng dung lượng và loại thao tác.
- Không cho phép tái sử dụng để ghi đè một object khác.
- Có trạng thái rõ ràng và cơ chế hủy.

Không dùng một token upload dài hạn hoặc dùng chung cho nhiều người dùng.

## 5. Kiểm tra loại tệp và nội dung

### 5.1. Không tin metadata do client khai báo

Client có thể tự đặt:

- Tên tệp.
- Phần mở rộng.
- HTTP Content-Type.
- Kích thước được khai báo.
- Metadata trong multipart form.
- Nội dung thực tế.

Content-Type từ request và phần mở rộng không chứng minh định dạng thật. Kẻ gửi có thể khai báo một loại nhưng gửi nội dung thuộc loại khác. Vì vậy cần kết hợp nhiều lớp kiểm tra ở phía server.

### 5.2. Dùng allowlist theo nghiệp vụ

Xác định loại tệp thực sự cần cho từng chức năng. Ví dụ, chức năng ảnh đại diện có thể chỉ chấp nhận một số định dạng ảnh raster đã được hỗ trợ; chức năng nhập dữ liệu có thể chỉ chấp nhận CSV theo schema cụ thể.

Không dùng một danh sách cho phép quá rộng cho toàn ứng dụng. Endpoint nhận tài liệu kế toán có thể cần loại tệp khác endpoint nhận ảnh. Nếu không cần SVG, HTML, XML hoặc định dạng có nội dung chủ động thì không nên mở hỗ trợ chỉ vì tiện lợi.

Allowlist nên bao gồm:

- Phần mở rộng được phép.
- MIME type mong đợi.
- Định dạng thực tế được nhận diện từ nội dung.
- Phiên bản parser và giới hạn tính năng.
- Kích thước tối đa và giới hạn cấu trúc.
- Chính sách xử lý tệp có macro, script, embedded object hoặc external reference.

### 5.3. Kiểm tra chữ ký định dạng

File signature hoặc magic bytes có thể giúp nhận diện định dạng thực tế. Tuy nhiên, chữ ký không đủ để chứng minh toàn bộ nội dung an toàn: một tệp có thể chứa dữ liệu thừa, cấu trúc lỗi, polyglot hoặc nội dung khai thác parser.

Quy trình nên kiểm tra phần mở rộng, MIME type, chữ ký, cấu trúc và khả năng parse bằng thư viện được cập nhật. Khi có mâu thuẫn giữa các tín hiệu, từ chối hoặc đưa vào hàng chờ xem xét thay vì tự chọn loại có vẻ thuận tiện.

### 5.4. Xác thực cấu trúc theo loại

Với từng định dạng, xác định kiểm tra phù hợp:

- Ảnh: kích thước pixel, số frame, profile màu và khả năng decode.
- PDF: cấu trúc, embedded file, JavaScript, action và external reference theo nhu cầu.
- Office document: macro, embedded object, liên kết ngoài và nội dung nhúng.
- CSV: encoding, delimiter, số cột, schema, số dòng và nguy cơ công thức khi xuất sang spreadsheet.
- Archive: số entry, độ sâu thư mục, kích thước sau giải nén, tỷ lệ nén và đường dẫn bên trong.
- Audio/video: codec, thời lượng, kích thước frame, metadata và thời gian xử lý.

Chỉ hỗ trợ những tính năng cần thiết. Parser nên chạy trong môi trường được cô lập, có giới hạn CPU, memory, disk, thời gian và quyền mạng.

### 5.5. Tên tệp an toàn

Tên tệp từ client chỉ nên được lưu như metadata đã chuẩn hóa và hiển thị an toàn. Không nối trực tiếp tên do người dùng gửi vào đường dẫn filesystem hoặc object key.

Khuyến nghị:

- Tạo object key hoặc tên lưu trữ ngẫu nhiên do server sinh.
- Giữ tên gốc riêng để hiển thị hoặc phục vụ download.
- Loại bỏ hoặc mã hóa ký tự điều khiển và ký tự gây nhầm lẫn.
- Xử lý Unicode normalization nhất quán.
- Không cho phép dấu phân cách đường dẫn hoặc thành phần `..` ảnh hưởng vị trí lưu.
- Escape tên khi hiển thị trong HTML và bảo vệ header Content-Disposition.
- Không dùng tên tệp làm căn cứ authorization.

Tên hiển thị có thể trùng; định danh lưu trữ cần duy nhất và không phụ thuộc tên người dùng.

## 6. Lưu trữ cách ly và công bố tệp

### 6.1. Quarantine trước khi tin cậy

Tệp mới nhận phải được coi là chưa tin cậy. Lưu vào vùng quarantine hoặc staging riêng, không phục vụ trực tiếp cho người dùng và không cho ứng dụng nghiệp vụ xử lý trước khi hoàn tất kiểm tra.

Vùng quarantine nên có:

- Bucket hoặc container private.
- Quyền ghi chỉ cho upload service hoặc identity chuyên dụng.
- Quyền đọc chỉ cho scanner và worker cần thiết.
- Không có public access hoặc anonymous listing.
- Mã hóa khi lưu và quản lý khóa theo chính sách.
- Lifecycle rule để xóa tệp bị từ chối hoặc session hết hạn.
- Log thao tác ghi, đọc, xóa và thay đổi policy.

### 6.2. Tách kho quarantine và kho đã chấp nhận

Có thể dùng hai bucket, hai prefix có policy riêng hoặc hai storage service tùy kiến trúc. Điều quan trọng là quyền và trạng thái phải ngăn người dùng truy cập tệp trước khi nó được chấp nhận.

Khi chuyển tệp sang vùng accepted, cần gắn kết quả kiểm tra với đúng object version hoặc checksum. Không chỉ dựa vào tên object: nếu nội dung bị thay sau khi quét, trạng thái “clean” cũ không còn giá trị.

### 6.3. Không lưu trong web root

Nếu ứng dụng lưu tệp trên filesystem, tránh đặt nội dung upload trong thư mục web server tự động phục vụ hoặc có thể thực thi. Dùng vùng lưu trữ tách biệt, quyền filesystem tối thiểu và đường truy cập thông qua download handler đã kiểm tra authorization.

Đối với object storage, tắt public access mặc định và không cấp ACL công khai theo dữ liệu client. Không cho phép tệp upload tạo bucket policy hoặc object policy.

### 6.4. Tên object không chứa thông tin nhạy cảm

Dùng ID ngẫu nhiên hoặc định danh nội bộ không thể suy ra email, mã khách hàng hay số hồ sơ. Không đưa token hoặc dữ liệu cá nhân vào object key, URL hoặc log. Metadata nghiệp vụ nên lưu riêng và được kiểm soát truy cập.

## 7. Quét malware và xử lý nội dung

### 7.1. Vai trò của antivirus và scanner

Scanner có thể phát hiện một số malware, mẫu tệp độc hại và hành vi đáng ngờ. Nó là một lớp kiểm soát, không phải bằng chứng tuyệt đối rằng tệp an toàn.

Tùy loại tệp, quy trình có thể kết hợp:

- Antivirus hoặc malware scanning.
- Content Disarm and Reconstruction (CDR) cho định dạng tài liệu phù hợp.
- Decode và encode lại ảnh sang định dạng được hỗ trợ.
- Parser validation trong sandbox.
- Kiểm tra macro, embedded object và external reference.
- Kiểm tra policy nội dung và DLP nếu có yêu cầu.

Không mở tệp trực tiếp trên máy trạm của analyst chỉ để kiểm tra. Dùng môi trường phân tích cô lập theo quy trình.

### 7.2. Xử lý khi scanner lỗi

Cần phân biệt rõ các trạng thái:

- Clean: scanner hoàn tất và không phát hiện vấn đề theo chính sách.
- Malicious: scanner phát hiện nội dung bị cấm hoặc có dấu hiệu độc hại.
- Error: scanner không thể hoàn tất.
- Timeout: quá thời gian xử lý.
- Unsupported: định dạng hoặc tính năng không được hỗ trợ.
- Manual review: cần người có trách nhiệm đánh giá thêm.

Không chuyển Error hoặc Timeout thành Clean. Với dữ liệu nhạy cảm hoặc chức năng quan trọng, nên giữ tệp ở trạng thái quarantine cho tới khi có kết quả hợp lệ hoặc quyết định xử lý theo chính sách.

### 7.3. Quét bất đồng bộ

Tệp lớn hoặc parser phức tạp nên được xử lý qua queue và worker. API nhận upload có thể trả về trạng thái pending cùng upload ID. Người dùng chỉ được truy cập tệp sau khi backend xác nhận trạng thái accepted.

Worker nên có:

- Identity riêng với quyền tối thiểu.
- Queue có xác thực và kiểm soát producer/consumer.
- Giới hạn CPU, memory, disk và thời gian.
- Mạng egress hạn chế theo nhu cầu.
- Logging và tracing theo upload ID.
- Retry có giới hạn và dead-letter queue.
- Cơ chế chống xử lý trùng và cập nhật trạng thái nguyên tử.

### 7.4. Tránh race condition

Một rủi ro quan trọng là tệp được quét rồi bị thay thế trước khi công bố. Cần ràng buộc scan verdict với object version, checksum hoặc immutable identifier. Chỉ publish đúng nội dung đã được kiểm tra.

State transition cần được kiểm soát ở server. Client không được tự gửi `status=clean` hoặc gọi endpoint để bỏ qua bước scan. API hoàn tất upload phải xác minh session, object, kích thước, checksum và trạng thái xử lý.

## 8. Kiểm soát dung lượng và tài nguyên

Upload có thể gây cạn tài nguyên ngay cả khi nội dung không chứa malware. Giới hạn cần được áp dụng ở nhiều lớp: CDN, reverse proxy, API gateway, application server, storage và worker.

### 8.1. Giới hạn kích thước

Xác định max size theo chức năng. Kiểm tra Content-Length nếu có, nhưng vẫn phải đếm byte thực tế khi stream vì client có thể không cung cấp hoặc khai báo sai.

Không đọc toàn bộ tệp vào RAM nếu không cần. Dùng streaming hoặc multipart upload có giới hạn để giảm memory pressure. Giới hạn cả tổng dung lượng sau giải nén và số lượng entry.

### 8.2. Giới hạn số lượng và tốc độ

Áp dụng quota theo user, tenant, IP hoặc client tùy mô hình xác thực. Theo dõi:

- Số upload đang chạy đồng thời.
- Tổng dung lượng trong một khoảng thời gian.
- Số upload session chưa hoàn tất.
- Số request tạo session và số phần upload.
- Số lần retry và tốc độ gửi dữ liệu.
- Dung lượng lưu trữ và chi phí xử lý.

Rate limit cần tính tới người dùng hợp lệ có thể upload nhiều tệp trong một phiên. Có thể dùng quota theo gói dịch vụ và giới hạn burst.

### 8.3. Timeout và upload bị bỏ dở

Đặt timeout cho request, từng phần và toàn bộ session. Multipart upload bị bỏ dở cần được abort hoặc xóa theo lifecycle rule. Hạn chế số phần, kích thước mỗi phần và thời gian tồn tại của session.

Không giữ kết nối hoặc worker chiếm tài nguyên vô thời hạn khi client ngừng gửi dữ liệu.

### 8.4. Archive bomb và tài liệu phức tạp

Tệp nén có thể mở rộng thành dung lượng lớn, chứa nhiều entry hoặc cấu trúc lồng nhau sâu. Khi giải nén:

- Giới hạn tổng kích thước sau giải nén.
- Giới hạn tỷ lệ nén, số entry và độ sâu lồng nhau.
- Giới hạn CPU, memory và thời gian.
- Không ghi entry ra ngoài thư mục làm việc được chỉ định.
- Từ chối đường dẫn tuyệt đối, path traversal và symlink không được phép.
- Không giải nén đệ quy vô hạn hoặc xử lý archive lồng nhau không giới hạn.

Không chỉ dựa vào kích thước file nén để đánh giá chi phí xử lý.

## 9. Thiết kế upload API và trạng thái vòng đời

### 9.1. Một luồng API tham khảo

Có thể tách upload thành ba giai đoạn:

1. Tạo upload session sau khi xác thực và phân quyền.
2. Gửi nội dung tới vùng quarantine.
3. Hoàn tất upload, xác minh object và đưa vào queue để kiểm tra.

Ví dụ endpoint theo thiết kế minh họa:

| Endpoint | Mục đích | Kiểm soát |
|---|---|---|
| `POST /api/uploads` | Tạo session | AuthN, object-level AuthZ, quota, allowlist, giới hạn size |
| `PUT /api/uploads/{id}/content` | Gửi nội dung | Session owner, expiry, byte limit, checksum, rate limit |
| `POST /api/uploads/{id}/complete` | Hoàn tất upload | Xác minh object/version, size, checksum và trạng thái |
| `GET /api/uploads/{id}` | Xem trạng thái | Kiểm tra quyền sở hữu và tenant |
| `DELETE /api/uploads/{id}` | Hủy hoặc xóa | Authorization, cleanup và audit |
| `GET /api/files/{id}` | Tải tệp đã chấp nhận | Object-level authorization và download policy |

Không phải ứng dụng nào cũng cần đủ endpoint này. Mục tiêu là tách rõ quyền tạo, gửi, hoàn tất, kiểm tra trạng thái và truy cập tệp.

### 9.2. State machine

Một state machine có thể gồm:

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
SCANNING
   |       \
   v        v
ACCEPTED  REJECTED
             |
             v
          DELETED

Các trạng thái ERROR / EXPIRED cần có chính sách xử lý riêng.
~~~

Chỉ backend được quyền chuyển trạng thái. Các chuyển đổi cần idempotent để retry không tạo ra hai bản ghi hoặc hai lần publish. Từ trạng thái rejected hoặc expired không được tự động quay lại accepted nếu chưa có quy trình kiểm tra lại.

### 9.3. Idempotency và retry

Client hoặc gateway có thể gửi lại request khi timeout. Dùng idempotency key hoặc upload session ID được ràng buộc với principal và payload phù hợp. Một lần retry không được tạo thêm tài nguyên hoặc ghi đè nội dung đã được chấp nhận.

Queue consumer cũng cần xử lý thông điệp trùng. Trạng thái xử lý phải được cập nhật an toàn khi nhiều worker nhận cùng một job.

### 9.4. Direct-to-object-storage upload

Với tệp lớn, backend có thể tạo pre-signed URL hoặc credential tạm thời để client upload trực tiếp tới object storage. Mô hình này giảm tải cho application server nhưng đưa thêm một giao diện cần kiểm soát.

Pre-signed URL nên:

- Có thời hạn ngắn và chỉ cho một object key/session cụ thể.
- Giới hạn method và phạm vi thao tác.
- Không cấp quyền list bucket, đọc object khác hoặc xóa tài nguyên không liên quan.
- Ràng buộc content length, checksum hoặc header nếu nền tảng hỗ trợ.
- Không cho phép ghi đè object đã tồn tại khi không cần.
- Chỉ ghi vào quarantine location.
- Không được xem là bằng chứng file đã sạch.

Sau khi upload trực tiếp, client gọi API hoàn tất. Backend xác minh object thực tế trong storage, version, size và checksum trước khi đưa vào scanner. Không tin client báo “upload thành công” hoặc “đã quét xong”.

## 10. Phục vụ và tải xuống tệp an toàn

Tải tệp xuống cũng là một phần của attack surface. Một file được upload an toàn vẫn có thể gây rủi ro nếu phục vụ sai origin, MIME type hoặc quyền truy cập.

- Kiểm tra authorization mỗi lần tải xuống.
- Không dùng URL object công khai lâu dài cho dữ liệu riêng tư.
- Dùng URL ký có thời hạn ngắn khi cần chia sẻ; ràng buộc đúng object và quyền.
- Phục vụ tệp chủ động như HTML hoặc SVG từ origin tách biệt, hoặc buộc tải xuống theo policy.
- Thiết lập Content-Disposition phù hợp, thường là attachment cho tài liệu không cần render inline.
- Thiết lập Content-Type từ kết quả xác minh server-side; cân nhắc `X-Content-Type-Options: nosniff`.
- Không phản chiếu tên tệp chưa escape vào HTML hoặc HTTP header.
- Không cho phép tệp upload chạy script trong origin có cookie hoặc quyền của ứng dụng chính.
- Kiểm tra quyền tenant và quan hệ nghiệp vụ trước khi trả metadata hoặc nội dung.

Nếu chức năng preview cần render PDF, ảnh hoặc tài liệu, hãy xác định parser và sandbox riêng. Không giả định preview an toàn chỉ vì tệp đã qua antivirus.

## 11. SSRF và tính năng nhập tệp từ URL

Một số sản phẩm hỗ trợ “import from URL” hoặc cho phép server tải tệp từ một địa chỉ do người dùng cung cấp. Đây là một luồng khác với browser upload và có thể tạo rủi ro Server-Side Request Forgery (SSRF).

Nếu cần tính năng này:

- Ưu tiên allowlist domain hoặc nhà cung cấp được hỗ trợ.
- Chỉ cho phép giao thức cần thiết, thường là HTTPS.
- Kiểm tra DNS và địa chỉ IP sau phân giải; chặn loopback, link-local, private network và địa chỉ metadata theo kiến trúc.
- Xử lý redirect một cách an toàn; xác minh lại đích ở mỗi lần chuyển hướng.
- Giới hạn kích thước, thời gian, số lần redirect và loại nội dung.
- Không gửi credential nội bộ hoặc cookie của ứng dụng tới URL bên ngoài.
- Dùng egress proxy hoặc network policy để giới hạn đích.
- Lưu kết quả vào quarantine và áp dụng cùng quy trình xác minh, quét như upload thông thường.

Không dùng server để tải tùy ý mọi URL mà không có giới hạn. Nếu sản phẩm không cần chức năng import URL, không thêm nó vào endpoint upload.

## 12. Logging, monitoring và incident response

### 12.1. Sự kiện cần ghi nhận

Mỗi upload nên có một định danh theo dõi xuyên suốt. Log có thể ghi:

- Upload ID, file ID và request/correlation ID.
- Actor hoặc client ID đã xác minh.
- Tenant và đối tượng nghiệp vụ liên quan.
- Thời điểm tạo session, nhận byte, hoàn tất và xử lý.
- Kích thước, định dạng nhận diện và checksum.
- Kết quả kiểm tra, scanner version và trạng thái.
- Quyết định accepted, rejected, expired hoặc deleted.
- Owner, policy version và change/ticket reference nếu có.

Không ghi nội dung tệp, mật khẩu, token, pre-signed URL hoặc dữ liệu cá nhân không cần thiết vào log. Nếu cần lưu hash hoặc metadata nhạy cảm, áp dụng chính sách truy cập và retention phù hợp.

### 12.2. Cảnh báo

Các dấu hiệu đáng theo dõi:

- Upload vượt quota hoặc tăng đột biến theo user, tenant hoặc IP.
- Nhiều lần gửi loại tệp bị từ chối.
- Scanner phát hiện malware hoặc nhiều lỗi parse.
- Upload session tồn tại quá lâu hoặc có retry bất thường.
- Tệp được truy cập trước khi accepted.
- Có hành vi ghi đè object hoặc trạng thái thay đổi không hợp lệ.
- Bucket hoặc object policy chuyển sang public.
- Worker tạo kết nối mạng ngoài dự kiến hoặc tiêu thụ tài nguyên bất thường.
- Tệp được tải bởi principal hoặc tenant không có quan hệ hợp lệ.

### 12.3. Ứng phó sự cố

Khi phát hiện tệp độc hại hoặc rò rỉ:

1. Giữ log, checksum, object version, scanner verdict và thời điểm.
2. Cô lập tệp hoặc vùng lưu trữ liên quan; ngăn tải xuống và xử lý tiếp.
3. Xác định actor, tenant, upload session và các đối tượng đã nhận tệp.
4. Kiểm tra worker, parser, service account và kết nối mạng có bị ảnh hưởng không.
5. Thu hồi credential nếu có dấu hiệu lộ hoặc lạm dụng.
6. Đánh giá phạm vi dữ liệu bị đọc, sửa, tải xuống hoặc chia sẻ.
7. Khôi phục từ nguồn sạch, vá parser hoặc cấu hình liên quan.
8. Cập nhật rule, inventory và quy trình phát hiện; xác minh việc khắc phục.

Không xóa log hoặc bằng chứng trước khi hoàn tất yêu cầu điều tra và retention.

## 13. Kiểm thử upload endpoint có phạm vi

Kiểm thử phải xác định rõ endpoint, môi trường, account, tenant, loại tài khoản, loại tệp và giới hạn tài nguyên được phép. Không thử upload vào hệ thống của bên thứ ba hoặc dữ liệu thật ngoài phạm vi được phê duyệt.

### 13.1. Ma trận kiểm thử

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Authentication | Gọi endpoint không có phiên hoặc token | Bị từ chối theo policy |
| Authorization | Người dùng gắn tệp vào hồ sơ hoặc tenant không thuộc quyền | Bị từ chối và có audit event |
| CSRF | Request dựa trên cookie từ origin không được phép | Không thể tạo upload trái phép |
| File allowlist | Định dạng không được hỗ trợ hoặc metadata không khớp nội dung | Bị từ chối hoặc chuyển review |
| Content validation | Tệp lỗi cấu trúc, parser không hỗ trợ hoặc có active content ngoài policy | Không được publish |
| Filename | Tên chứa ký tự điều khiển, dấu phân cách hoặc Unicode bất thường | Được chuẩn hóa/escape; không ảnh hưởng đường dẫn |
| Size and quota | Tệp vượt giới hạn hoặc vượt quota | Bị từ chối có kiểm soát |
| Archive | Archive có nhiều entry, lồng sâu hoặc kích thước mở rộng lớn | Bị giới hạn hoặc từ chối an toàn |
| Malware scan | Scanner báo malicious, error hoặc timeout | Không được đánh dấu clean |
| Race condition | Object thay đổi sau khi scan hoặc complete gọi lặp | Chỉ đúng version đã xác minh được chấp nhận |
| Storage | Bucket/object policy và public access | Không có truy cập ngoài ý muốn |
| Download | Người dùng khác tenant tải file | Bị từ chối |
| Direct upload | URL ký hết hạn, sai key hoặc dùng sai method | Không thể ghi/đọc object ngoài session |
| Resource exhaustion | Upload đồng thời, session bỏ dở và retry | Giới hạn tài nguyên, cleanup hoạt động |
| Logging | Upload, scan, reject, publish và download | Có sự kiện truy vết mà không lộ secret |

### 13.2. Kiểm thử sau thay đổi

Khi thay đổi upload endpoint, cần xem xét lại:

- Thêm định dạng tệp hoặc parser mới.
- Thay đổi storage provider, bucket policy hoặc encryption key.
- Chuyển từ proxy upload sang direct upload.
- Thêm worker, queue, scanner hoặc dịch vụ chuyển đổi.
- Thay đổi quyền service account hoặc network egress.
- Mở tính năng chia sẻ, preview hoặc import URL.
- Thay đổi quota, max size, retention hoặc quy trình xóa.

Phát hiện cần liên kết với code version, cấu hình, owner và bằng chứng xác minh lại.

## 14. Ví dụ thiết kế: upload tài liệu vào hồ sơ khách hàng

Giả sử một ứng dụng cho phép người dùng đã đăng nhập đính kèm PDF hoặc ảnh vào hồ sơ của chính họ.

Luồng đề xuất:

1. Client yêu cầu tạo upload session cho hồ sơ.
2. API xác thực phiên, kiểm tra quyền trên hồ sơ, allowlist định dạng, quota và max size.
3. Backend tạo upload ID và object key ngẫu nhiên; session gắn với user, tenant, hồ sơ và thời hạn.
4. Client gửi tệp vào quarantine qua API hoặc pre-signed URL có giới hạn.
5. Backend xác minh object tồn tại, size và checksum rồi đánh dấu quarantined.
6. Worker nhận job, kiểm tra định dạng, scan và parse trong sandbox.
7. Nếu đạt policy, backend gắn verdict với đúng object version và chuyển sang accepted storage.
8. Download API kiểm tra quyền theo user/tenant/hồ sơ trước khi trả nội dung.
9. Log lưu các trạng thái, checksum, scanner verdict và actor.
10. Session hết hạn, tệp rejected hoặc dữ liệu quá retention được dọn theo lifecycle.

### 14.1. Kiểm soát theo từng lớp

| Lớp | Kiểm soát |
|---|---|
| API | Authentication, object-level authorization, CSRF, quota, rate limit |
| Upload session | Owner, tenant, object binding, expiry, idempotency |
| Content | Allowlist, signature, parser validation, malware scan |
| Storage | Quarantine private, random key, encryption, least privilege |
| Worker | Identity riêng, sandbox, resource limit, egress restriction |
| State | Server-side state machine, object version/checksum binding |
| Download | Authorization, private access, safe headers, origin isolation |
| Operations | Audit log, alert, retention, cleanup và incident response |

### 14.2. Các quyết định cần ghi lại

Thiết kế nên có hồ sơ trả lời:

- Tại sao chỉ hỗ trợ PDF và các định dạng ảnh đã chọn?
- Dung lượng tối đa dựa trên nhu cầu nghiệp vụ nào?
- Ai được phép đính kèm vào loại hồ sơ nào?
- Tệp được giữ bao lâu và ai có thể xóa?
- Scanner lỗi thì upload ở trạng thái nào?
- Ai được phép tải xuống hoặc chia sẻ?
- Worker có cần truy cập Internet hay chỉ cần gọi scanner nội bộ?
- Cách phát hiện tệp được thay sau khi quét?
- Khi bucket policy thay đổi hoặc scanner mất khả dụng, hệ thống xử lý ra sao?

Các quyết định này giúp reviewer đánh giá ranh giới và kiểm soát thay vì chỉ xem endpoint có trả HTTP 200 hay không.

## 15. Sai lầm thường gặp

- **Chỉ kiểm tra phần mở rộng:** bỏ qua MIME type, signature và cấu trúc thực tế.
- **Tin Content-Type từ client:** cho phép metadata giả quyết định cách server xử lý.
- **Lưu tệp ngay vào web root:** có thể khiến nội dung được thực thi hoặc phục vụ cùng origin tin cậy.
- **Dùng tên người gửi làm đường dẫn:** tạo rủi ro path traversal, ghi đè và lỗi xử lý Unicode.
- **Quét sau khi đã công bố:** người dùng có thể truy cập tệp trước khi scanner hoàn tất.
- **Coi scanner error là clean:** cho phép tệp chưa được kiểm tra đi tiếp.
- **Quét một object rồi phục vụ object khác:** thiếu ràng buộc version hoặc checksum, dẫn tới race condition.
- **Dùng bucket public cho tiện:** làm lộ tệp riêng tư hoặc tạo URL khó thu hồi.
- **Không kiểm tra quyền theo object:** người dùng đã đăng nhập vẫn có thể truy cập tệp của tenant khác.
- **Không giới hạn archive:** để parser tiêu thụ tài nguyên quá mức hoặc ghi tệp ra ngoài vùng dự kiến.
- **Dùng credential lưu trữ quá rộng:** worker hoặc upload service bị chiếm quyền có thể ảnh hưởng nhiều dữ liệu.
- **Không dọn session bỏ dở:** storage và multipart upload tích tụ, tăng chi phí.
- **Không theo dõi download:** không biết ai đã truy cập tệp sau khi publish.

## 16. Checklist rà soát upload endpoint

- [ ] Endpoint có owner, mục đích và danh sách định dạng được phép.
- [ ] Authentication và authorization được kiểm tra phía server.
- [ ] Quyền upload và download được kiểm tra theo user, tenant và object.
- [ ] CSRF được xử lý nếu sử dụng cookie authentication.
- [ ] CORS không được dùng thay cho authentication hoặc authorization.
- [ ] Tên, phần mở rộng, MIME và nội dung được xác minh theo allowlist.
- [ ] Tệp được lưu bằng object key do server tạo, ngoài web root và không có quyền thực thi.
- [ ] Vùng quarantine private được tách khỏi kho accepted.
- [ ] Scanner/parser chạy với quyền và tài nguyên giới hạn.
- [ ] Error, timeout và unsupported không bị chuyển thành trạng thái clean.
- [ ] Kết quả scan gắn với đúng object version hoặc checksum.
- [ ] Có giới hạn size, quota, rate, concurrency, timeout và archive expansion.
- [ ] Upload session có owner, expiry, idempotency và cleanup.
- [ ] Pre-signed URL bị giới hạn theo key, method, thời gian và quyền.
- [ ] Download handler kiểm tra authorization và dùng header an toàn.
- [ ] Import từ URL có kiểm soát SSRF và egress riêng nếu được hỗ trợ.
- [ ] Log có upload ID, actor, tenant, checksum, verdict và state transition.
- [ ] Có cảnh báo cho hành vi bất thường, lỗi scanner và public storage.
- [ ] Có quy trình quarantine, thu hồi credential, điều tra và khôi phục.
- [ ] Thay đổi parser, storage, worker, policy và quota đều được đánh giá lại.

## Kết luận

Upload endpoint là một điểm vào có thể nối dữ liệu không đáng tin với storage, parser, worker và người dùng khác. Bảo vệ endpoint cần kết hợp xác thực, phân quyền theo đối tượng, kiểm tra nội dung, giới hạn tài nguyên, lưu trữ cách ly, quét trong môi trường hạn chế và phục vụ tệp theo quyền. Trạng thái của tệp phải được quản lý ở phía server và gắn với đúng nội dung đã kiểm tra. Khi toàn bộ vòng đời upload được đưa vào inventory, threat model, logging và kiểm thử có phạm vi, tổ chức có thể giảm rủi ro từ nội dung độc hại, lộ dữ liệu và cạn kiệt tài nguyên trong web attack surface.

