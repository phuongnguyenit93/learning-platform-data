# File upload

Chức năng tải tệp lên cho phép người dùng, ứng dụng hoặc hệ thống đối tác đưa nội dung từ bên ngoài vào môi trường do tổ chức quản lý. Tệp có thể là ảnh đại diện, hợp đồng, hóa đơn, hồ sơ, bản sao lưu, dữ liệu nhập hàng loạt hoặc package phục vụ triển khai. Sau khi nhận, hệ thống thường lưu tệp, quét, phân tích, chuyển đổi, lập chỉ mục hoặc chia sẻ cho người dùng khác. Mỗi bước tạo ra một điểm tương tác và một ranh giới tin cậy cần được kiểm soát.

**File upload** là quy trình tiếp nhận nội dung tệp từ client hoặc hệ thống khác, xác định danh tính và quyền của bên gửi, xác minh dữ liệu, lưu trữ và chuyển tệp sang trạng thái có thể sử dụng theo chính sách. Bề mặt tấn công của upload bao gồm endpoint, giao thức truyền, metadata, vùng lưu tạm, object storage, worker xử lý, cơ chế quét, quyền truy cập và các luồng tải xuống tiếp theo.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, kiểm kê file upload giúp trả lời ai có thể tải loại tệp nào, vào phạm vi dữ liệu nào, qua endpoint hoặc URL nào, tệp được xác minh ra sao, worker xử lý bằng quyền gì và khi nào tệp được công bố hoặc xóa. Mục tiêu là giảm nguy cơ upload trái phép, ghi đè dữ liệu, thực thi nội dung độc hại, cạn tài nguyên, truy cập chéo tenant và rò rỉ dữ liệu.

## 1. File upload là một bề mặt tấn công như thế nào?

Một upload flow thường bắt đầu từ trình duyệt hoặc ứng dụng di động, đi qua API hoặc URL ký sẵn, được lưu vào storage rồi chuyển cho scanner hay worker. Tệp có thể vượt qua nhiều ranh giới: từ thiết bị cá nhân vào mạng ứng dụng, từ API sang object storage, từ vùng quarantine sang vùng chính thức và từ worker sang dịch vụ nghiệp vụ.

Các điểm tương tác phổ biến:

- Form upload trong ứng dụng web hoặc mobile.
- REST endpoint nhận multipart/form-data hoặc binary request body.
- API tạo upload session hoặc cấp URL ký sẵn.
- Endpoint hoàn tất upload nhiều phần (multipart/chunked).
- Callback hoặc webhook báo upload đã hoàn tất.
- Object storage event kích hoạt scanner hoặc worker.
- Dịch vụ import nhận tệp từ đối tác hoặc hệ thống nội bộ.
- SFTP, file transfer gateway hoặc thư mục đồng bộ.
- Công cụ quản trị cho phép tải tệp cấu hình, package hoặc dữ liệu.

Tệp được nhận thành công chưa có nghĩa là tệp an toàn. Upload cần có trạng thái và policy để phân biệt nội dung vừa nhận, nội dung đang quét, nội dung được chấp nhận và nội dung bị từ chối. Nếu một thành phần downstream có thể đọc tệp trước khi kiểm tra hoàn tất, ranh giới quarantine không có tác dụng.

## 2. Phân loại upload theo mục đích và rủi ro

Chính sách upload nên được xác định theo chức năng. Không dùng cùng một allowlist, giới hạn dung lượng hoặc quy trình xử lý cho mọi loại tệp.

| Loại upload | Ví dụ | Kiểm soát cần chú ý |
|---|---|---|
| Ảnh người dùng | Ảnh đại diện, ảnh hồ sơ | Định dạng ảnh, decode an toàn, kích thước pixel, metadata |
| Tài liệu nghiệp vụ | Hợp đồng, hóa đơn, chứng từ | Quyền theo hồ sơ, malware scan, retention, tính riêng tư |
| Import dữ liệu | CSV, XLSX, JSON, XML | Schema, số bản ghi, công thức, quyền trên từng record |
| Media | Âm thanh, video | Codec, thời lượng, dung lượng sau decode, worker isolation |
| Archive | ZIP, TAR và định dạng nén | Số entry, đường dẫn, kích thước sau giải nén, archive nesting |
| Package hoặc artifact | Plugin, image, installer | Nguồn phát hành, chữ ký, provenance, scan và phê duyệt |
| Tệp cấu hình | YAML, JSON, XML | Schema, secret exposure, quyền thay đổi cấu hình |
| Tệp do đối tác gửi | Feed, báo cáo, chứng từ | Xác thực đối tác, integrity, chống gửi lặp, quy trình quarantine |
| Tệp đính kèm hỗ trợ | Ảnh lỗi, log, tài liệu | Dữ liệu cá nhân, secret trong log, quyền truy cập support |

Với mỗi chức năng, xác định định dạng thực sự cần thiết và các hành động downstream. Ví dụ, nếu người dùng chỉ cần tải ảnh JPEG hoặc PNG để làm ảnh đại diện, không có lý do cho phép HTML, SVG, script hoặc package thực thi.

## 3. Xác định upload flow và ranh giới tin cậy

Sơ đồ dưới đây minh họa một quy trình upload có vùng cách ly và kiểm tra trước khi công bố:

~~~~mermaid
flowchart LR
    C["Browser / Mobile / Partner"] --> A["Upload API"]
    A --> I["Identity và authorization"]
    I --> U["Upload session / quota"]
    U --> Q["Quarantine storage"]
    Q --> S["File validation và malware scan"]
    S --> W["Isolated processing worker"]
    W --> F["Approved storage"]
    F --> D["Download / preview service"]
    S -. "Reject / suspicious" .-> R["Reject hoặc incident workflow"]
    classDef external fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef internal fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class C external
    class A,I,U,Q,S,W,F,D,R internal
~~~~

Sơ đồ là mô hình tham khảo. Khi lập bản đồ hệ thống thật, ghi rõ API, bucket/container, queue, scanner, worker, danh tính và mạng thực tế. Với upload trực tiếp lên object storage, client có thể gửi nội dung sau khi API cấp URL; khi đó cần thể hiện rõ quyền và giới hạn của URL ký sẵn.

Tại mỗi ranh giới, hãy xác định:

1. Danh tính nào khởi tạo upload?
2. Server kiểm tra user, tenant, hồ sơ hoặc resource nào?
3. Tệp được gửi qua ứng dụng hay trực tiếp tới storage?
4. Thành phần nào có thể đọc object trước khi scan?
5. Tệp được chuyển từ quarantine sang vùng approved bằng thao tác nào?
6. Worker sử dụng service identity và quyền gì?
7. Dịch vụ nào có thể tạo preview, thumbnail hoặc bản chuyển đổi?
8. Ai có quyền tải, chia sẻ, thay thế hoặc xóa tệp?
9. Upload lỗi hoặc bị bỏ dở được dọn dẹp ra sao?

## 4. Thiết kế upload endpoint

Một endpoint upload cần có hợp đồng rõ về method, content type, giới hạn, xác thực, phân quyền và kết quả.

Ví dụ request multipart:

~~~~http
POST /api/v1/cases/case-204/attachments HTTP/1.1
Host: app.example.test
Authorization: Bearer <access-token>
Content-Type: multipart/form-data; boundary=----upload-boundary

------upload-boundary
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

<file bytes>
------upload-boundary--
~~~~

Ví dụ chỉ minh họa cấu trúc multipart. Tên tệp và Content-Type do client gửi là dữ liệu không tin cậy; server phải tự kiểm tra nội dung, giới hạn và quyền trước khi công bố.

### Các thuộc tính cần định nghĩa

| Thuộc tính | Câu hỏi |
|---|---|
| Endpoint ID | Mã định danh ổn định trong inventory là gì? |
| Host/path/method | Endpoint thuộc host và môi trường nào? |
| Authentication | Cookie session, bearer token, mTLS hay cơ chế khác? |
| Authorization | Caller có quyền upload vào resource và tenant cụ thể không? |
| Content type | Chấp nhận multipart, binary hay upload session? |
| File count | Một request được gửi bao nhiêu tệp? |
| Size limit | Giới hạn mỗi tệp và tổng request là bao nhiêu? |
| Format policy | Định dạng nào được chấp nhận cho chức năng này? |
| Storage target | Tệp được lưu vào vùng tạm hoặc bucket nào? |
| Processing | Scan, OCR, decode, import hoặc chuyển đổi nào được kích hoạt? |
| Response | Trả upload ID, trạng thái pending hay kết quả hoàn tất? |
| Idempotency | Retry có tạo object hoặc tác vụ trùng không? |
| Owner/evidence | Nhóm nào sở hữu và bằng chứng xác minh ở đâu? |

Không dùng endpoint upload tổng quát cho mọi loại tài liệu nếu mỗi loại có yêu cầu quyền, định dạng và vòng đời khác nhau. Tách chức năng theo mục đích giúp áp dụng policy rõ ràng và giảm hậu quả khi một loại parser có lỗ hổng.

## 5. Xác thực và phân quyền upload

Upload có thể tiêu tốn storage, bandwidth và năng lực xử lý, đồng thời tạo dữ liệu mà người khác sẽ truy cập. Vì vậy, authentication và authorization phải được thực hiện trước khi cấp quyền ghi.

### Authentication

- Xác định người dùng, ứng dụng hoặc đối tác gửi tệp.
- Với tích hợp máy-máy, dùng identity riêng và credential có thời hạn, scope phù hợp.
- Không coi IP nội bộ hoặc mạng VPN là bằng chứng duy nhất về danh tính.
- Xác minh token, issuer, audience, expiration và scope theo thiết kế.
- Với cookie session, áp dụng bảo vệ CSRF cho upload request.

### Authorization

Kiểm tra ít nhất:

- Caller có quyền sử dụng chức năng upload không?
- Caller có quyền ghi vào hồ sơ, ticket, thư mục hoặc resource được chỉ định không?
- Resource có thuộc tenant của caller không?
- Loại tệp và dung lượng có nằm trong policy của tenant/gói dịch vụ không?
- Caller có quyền thay thế tệp đã tồn tại hay chỉ được thêm tệp mới?
- Có yêu cầu phê duyệt hoặc xác thực tăng cường cho loại tài liệu nhạy cảm không?

Không tin user ID, tenant ID, owner ID hoặc folder ID do client gửi như bằng chứng quyền. Server phải xác định danh tính từ credential đã xác thực và kiểm tra quan hệ với resource ở phía máy chủ.

### Object-level authorization

Nếu endpoint có dạng /cases/{caseId}/attachments, việc đoán hoặc thay caseId không được cho phép tải tệp lên hồ sơ của người khác. Tương tự, upload session ID phải gắn với caller, tenant, resource và object key đã được server tạo. Người dùng không thể hoàn tất upload session thuộc tài khoản khác chỉ bằng cách biết ID.

## 6. Chống CSRF và lạm dụng upload từ trình duyệt

Ứng dụng web dùng cookie tự động gửi kèm request có thể gặp CSRF nếu endpoint upload không kiểm tra nguồn yêu cầu. Một trang ngoài có thể cố khiến trình duyệt của người dùng gửi request tới ứng dụng đang đăng nhập.

Biện pháp phù hợp tùy kiến trúc:

- Dùng CSRF token cho request thay đổi trạng thái.
- Cấu hình SameSite cookie theo luồng ứng dụng và SSO.
- Kiểm tra Origin hoặc Referer khi phù hợp.
- Không dùng GET để tạo upload hoặc hoàn tất upload.
- Không dựa riêng vào CORS để chống CSRF.
- Giới hạn quyền upload theo session và resource hiện tại.
- Yêu cầu xác thực lại hoặc step-up cho upload có tác động cao.

Với upload trực tiếp qua URL ký sẵn, URL là credential dạng bearer trong thời hạn hiệu lực. Không đưa URL đầy đủ vào log, analytics hoặc nội dung có thể chia sẻ công khai; giới hạn method, object key, content length và thời gian sử dụng.

## 7. Multipart, binary và upload nhiều phần

### Multipart/form-data

Multipart cho phép gửi nhiều phần trong một request. Mỗi phần có thể có tên field, filename và Content-Type. Các giá trị metadata này do client cung cấp và không nên được tin cậy để xác định định dạng hoặc đường dẫn lưu trữ.

Server cần:

- Giới hạn tổng request body và kích thước từng phần.
- Giới hạn số phần và số tệp.
- Xử lý boundary và parser theo thư viện được hỗ trợ.
- Từ chối phần trùng hoặc field không nằm trong hợp đồng nếu không cần.
- Tránh giữ toàn bộ request trong memory khi có thể stream an toàn.
- Xác định rõ hành vi khi client ngắt kết nối giữa chừng.

### Binary upload

API có thể nhận trực tiếp binary body với Content-Type xác định. Cần kiểm tra method, content length nếu có, giới hạn stream và checksum theo hợp đồng. Không giả định Content-Length luôn tồn tại hoặc đáng tin; proxy và server cần giới hạn body ở các lớp phù hợp.

### Chunked hoặc resumable upload

Tệp lớn có thể được chia thành nhiều phần để truyền lại khi lỗi. Cách này cần quản lý trạng thái upload session:

- Tạo upload ID ngẫu nhiên do server cấp.
- Gắn session với user, tenant, resource, object key và thời hạn.
- Giới hạn số chunk, kích thước chunk và tổng kích thước.
- Xác minh số thứ tự, offset hoặc part identifier.
- Từ chối chunk ngoài session hoặc chunk được gửi sau khi session hết hạn.
- Kiểm tra tính toàn vẹn từng phần và toàn bộ object khi hoàn tất.
- Chỉ cho phép một lần finalize hợp lệ hoặc xử lý idempotent.
- Dọn dẹp chunk mồ côi sau timeout hoặc khi bị hủy.

Không coi việc từng chunk được nhận thành công là bằng chứng tệp cuối cùng hợp lệ. Sau khi ghép, vẫn cần xác minh kích thước, checksum, định dạng và scan toàn bộ object.

## 8. Upload trực tiếp lên object storage

Để giảm tải cho application server, hệ thống có thể cấp pre-signed URL hoặc cơ chế upload token để client gửi trực tiếp tới object storage.

Luồng điển hình:

1. Client gọi API xin quyền upload.
2. Server xác thực danh tính và quyền trên resource.
3. Server tạo object key do mình kiểm soát và upload session có thời hạn.
4. Server cấp URL ký sẵn với method, object và giới hạn cụ thể.
5. Client upload tới storage.
6. Client gọi API hoàn tất hoặc storage phát event.
7. Server xác minh object thực tế rồi đưa vào quarantine để scan.
8. Chỉ sau khi policy đạt yêu cầu, object mới được chuyển sang vùng approved.

### Kiểm soát URL ký sẵn

- Chỉ cấp cho một object key hoặc prefix hẹp đã được server tạo.
- Chỉ cho phép method cần thiết, thường là PUT hoặc thao tác multipart cụ thể.
- Đặt thời hạn ngắn theo thời gian upload dự kiến.
- Ràng buộc content length, checksum hoặc header nếu nền tảng hỗ trợ.
- Không cho client chọn bucket, account hoặc key tùy ý.
- Không tái sử dụng URL upload như quyền download.
- Không công khai chữ ký trong log, ticket hoặc URL referrer.
- Xác minh quyền và trạng thái session khi finalize.
- Thu hồi hoặc vô hiệu hóa quyền khi session bị hủy nếu nền tảng hỗ trợ.

URL ký sẵn không tự chứng minh tệp sạch. Storage event hoặc callback chỉ cho biết object đã được ghi; bước validation và scan vẫn cần được thực hiện trước khi sử dụng.

## 9. Kiểm tra định dạng và nội dung

Phần mở rộng, MIME type và tên tệp do client gửi có thể bị giả mạo. Không dùng một tín hiệu duy nhất để chấp nhận tệp.

### Kiểm tra nhiều lớp

1. Allowlist extension theo mục đích.
2. Kiểm tra Content-Type nhưng xem đây là metadata không tin cậy.
3. Nhận diện file signature hoặc magic bytes phía server.
4. Parse cấu trúc bằng thư viện phù hợp và được cập nhật.
5. Kiểm tra schema, số trang, sheet, record hoặc codec theo chức năng.
6. Quét malware và xử lý nội dung chủ động khi cần.
7. Xác minh nguồn hoặc chữ ký số với package/artifact cần tính toàn vẹn.

Một tệp có signature đúng vẫn có thể chứa cấu trúc lỗi hoặc khai thác parser. Một tệp qua antivirus cũng không tự động được phép thực thi hoặc render trong origin của ứng dụng.

### Định dạng và policy

| Định dạng | Kiểm tra đặc thù |
|---|---|
| JPEG/PNG/WebP | Decode, kích thước pixel, metadata, profile màu và nội dung bất thường |
| PDF | Cấu trúc, JavaScript/action, file nhúng, liên kết và parser version |
| Office document | Macro, embedded object, external link, công thức và nội dung nhúng |
| CSV | Encoding, delimiter, số cột, số hàng và formula injection khi xuất lại |
| ZIP/TAR | Số entry, path, kích thước giải nén, nesting và symlink |
| JSON/XML | Schema, độ sâu, số node, external entity và kích thước |
| Audio/video | Container, codec, thời lượng, frame và resource cost |
| Package/artifact | Chữ ký, provenance, dependency, hash và nguồn phát hành |

Chỉ bật parser hoặc tính năng mà nghiệp vụ cần. Nếu không cần preview PDF hoặc giải nén archive, không nên mở rộng worker để thực hiện các thao tác đó.

## 10. Tên tệp, metadata và object key

Tên tệp gốc có thể chứa ký tự điều khiển, Unicode khó chuẩn hóa, dấu phân cách đường dẫn hoặc tên gây nhầm lẫn. Không dùng trực tiếp tên này làm đường dẫn vật lý hay object key.

Nguyên tắc:

- Tạo object key ngẫu nhiên hoặc định danh nội bộ do server quản lý.
- Lưu tên gốc như metadata đã chuẩn hóa, nếu cần hiển thị.
- Loại bỏ ký tự điều khiển và giới hạn độ dài tên hiển thị.
- Không ghép filename vào shell command hoặc đường dẫn filesystem.
- Không cho phép upload ghi đè object của user/tenant khác.
- Không dùng extension hoặc tên file để quyết định quyền truy cập.
- Giữ metadata tối thiểu, tránh lưu thông tin cá nhân không cần thiết.
- Kiểm tra metadata có thể chứa GPS, author, comment, device identifier hoặc thông tin nội bộ.

Với tệp ảnh, tài liệu hoặc media, cân nhắc loại bỏ metadata không cần trước khi chia sẻ ra ngoài. Tuy nhiên, nếu nghiệp vụ cần giữ metadata gốc để kiểm chứng hoặc tuân thủ, phải xác định quyền truy cập và retention riêng.

## 11. Giới hạn kích thước và chống cạn tài nguyên

Upload có thể gây cạn bandwidth, memory, disk, CPU, worker hoặc chi phí cloud. Giới hạn cần áp dụng ở nhiều lớp, không chỉ trong giao diện.

Các giới hạn nên xác định:

- Kích thước tối đa mỗi tệp.
- Tổng kích thước mỗi request hoặc mỗi upload session.
- Số tệp trong một request và số upload đồng thời.
- Số chunk và kích thước mỗi chunk.
- Số upload đang mở trên mỗi user, tenant hoặc client.
- Tốc độ truyền và thời gian tối đa.
- Dung lượng quota theo tenant và chu kỳ.
- Số trang, pixel, record, archive entry hoặc media duration.
- Kích thước sau giải nén và độ sâu archive.
- CPU, memory, disk và thời gian xử lý của worker.

### Chống upload abuse

- Rate limit việc tạo upload session và hoàn tất upload.
- Áp dụng quota tổng theo tenant và user.
- Giới hạn số object pending/quarantine.
- Hủy upload session không hoạt động sau TTL.
- Dọn chunk và object tạm bị bỏ dở.
- Theo dõi chi phí storage, scan và egress.
- Có cảnh báo khi dung lượng hoặc số lượng tăng bất thường.
- Không cho phép một user chiếm hết worker hoặc queue dùng chung.

Không chỉ giới hạn theo IP. Nhiều người dùng có thể chia sẻ NAT, trong khi một attacker có thể phân tán nguồn. Kết hợp giới hạn theo identity, tenant, client và tín hiệu mạng phù hợp.

## 12. Quarantine, scan và trạng thái tệp

Tệp mới nhận nên được coi là không tin cậy cho tới khi vượt qua các kiểm tra bắt buộc. Vùng quarantine giúp ngăn tệp chưa xác minh được phục vụ, preview hoặc xử lý ngoài ý muốn.

| Trạng thái | Ý nghĩa | Hành động được phép |
|---|---|---|
| Created | Upload session đã được tạo | Chỉ caller được gắn với session mới tiếp tục |
| Uploading | Nội dung đang được truyền | Ghi đúng object và giới hạn session |
| Uploaded | Storage đã nhận đủ nội dung | Chờ xác minh và scan |
| Quarantined | Tệp được giữ trong vùng cách ly | Chỉ scanner/worker có quyền cần thiết đọc |
| Scanning | Đang kiểm tra định dạng và malware | Chưa được công bố |
| Approved | Đã vượt qua policy bắt buộc | Có thể chuyển sang vùng sử dụng |
| Rejected | Không đáp ứng policy hoặc có dấu hiệu độc hại | Không phục vụ; xử lý theo quy trình |
| Processing | Đang OCR, decode, convert hoặc import | Worker giới hạn quyền và tài nguyên |
| Failed | Không thể xác minh hoặc xử lý | Không tự động coi là approved |
| Expired | Session hoặc object tạm hết hạn | Dọn dẹp theo lifecycle |
| Deleted | Đã xóa theo chính sách | Xác minh bản sao và URL liên quan |

### Fail-safe khi scanner lỗi

Nếu scanner timeout, không khả dụng hoặc trả kết quả không xác định, không nên tự động coi tệp là sạch. Tùy yêu cầu sẵn sàng, giữ quarantine, từ chối upload hoặc đưa vào hàng đợi xử lý lại có kiểm soát. Ngoại lệ phải có owner, lý do, thời hạn và biện pháp bù trừ.

### Malware scan và CDR

Antivirus, sandbox hoặc Content Disarm and Reconstruction có thể được dùng tùy loại tệp. CDR tạo bản đã loại bỏ nội dung chủ động cho một số định dạng, nhưng có thể làm thay đổi tài liệu. Ghi lại quan hệ giữa bản gốc và bản xử lý; không làm mất khả năng truy nguyên nếu nghiệp vụ cần chứng cứ.

## 13. Worker xử lý tệp và sandbox

Parser, OCR, thumbnail generator, document converter, archive extractor và scanner đều xử lý dữ liệu không tin cậy. Lỗ hổng trong một thư viện có thể cho phép tác động tới worker và các tài nguyên mà worker truy cập.

Biện pháp:

- Chạy worker bằng identity riêng, không dùng quyền của application admin.
- Cấp quyền đọc đúng object và ghi đúng output prefix.
- Cô lập process/container hoặc sandbox theo mức rủi ro.
- Hạn chế filesystem mount và không gắn secrets không cần thiết.
- Chặn network egress không cần thiết.
- Đặt CPU, memory, disk, process, concurrency và timeout limit.
- Cập nhật parser, codec, antivirus engine và thư viện được hỗ trợ.
- Không thực thi macro, script hoặc nội dung nhúng ngoài mục đích.
- Dùng đường dẫn do server tạo; không đưa filename vào shell command.
- Dọn thư mục tạm và process con sau thành công, lỗi hoặc timeout.

Worker không nên có quyền đọc toàn bộ bucket hoặc truy cập control plane chỉ vì cần xử lý một tệp. Tách worker theo loại nhiệm vụ nếu quyền và rủi ro khác nhau đáng kể.

## 14. Lưu trữ và mã hóa

Tệp có thể chứa dữ liệu cá nhân, tài chính, thông tin xác thực hoặc bí mật doanh nghiệp. Storage cần được thiết kế theo classification và vòng đời dữ liệu.

### Kiểm soát storage

- Dùng bucket/container private mặc định.
- Tách quarantine và approved storage.
- Tách môi trường production, staging và development.
- Dùng IAM policy theo object prefix hoặc resource cần thiết.
- Mã hóa khi truyền và khi lưu theo policy.
- Quản lý encryption key và quyền sử dụng key riêng biệt.
- Bật versioning hoặc object lock khi nghiệp vụ cần chống ghi đè/xóa.
- Không cho phép public listing nếu không có yêu cầu.
- Áp dụng lifecycle và retention policy cho object tạm, bản gốc và bản chuyển đổi.

### Integrity

Hash/checksum giúp phát hiện lỗi truyền hoặc thay đổi ngoài dự kiến. Với multipart upload, xác minh checksum từng phần và toàn bộ object theo khả năng của nền tảng. Với package hoặc artifact cần xác minh nguồn, dùng chữ ký và provenance; hash đơn lẻ chỉ xác nhận nội dung khớp với một giá trị tham chiếu, không chứng minh nguồn phát hành đáng tin.

## 15. Hoàn tất upload và xử lý race condition

Upload nhiều phần hoặc upload trực tiếp thường có bước finalize/complete. Đây là điểm nhạy cảm vì ứng dụng phải xác minh object đã tồn tại, đúng kích thước, đúng key và thuộc session hiện tại.

Các lỗi cần phòng tránh:

- Client gọi finalize trước khi mọi chunk được ghi xong.
- Event storage đến trễ hoặc lặp lại.
- Hai request finalize chạy đồng thời và tạo hai job xử lý.
- Object bị thay thế giữa lúc scan và lúc chuyển sang approved.
- Metadata trong database không khớp object thực tế.
- Upload session hết hạn nhưng URL cũ vẫn còn hiệu lực.
- Worker xử lý object khác với object đã được scan.

Biện pháp:

- Dùng trạng thái chuyển đổi có kiểm soát và thao tác cập nhật nguyên tử khi phù hợp.
- Gắn object version, generation hoặc checksum vào bản ghi upload.
- Chỉ tạo một processing job cho cùng object/version.
- Xác minh lại object identity trước khi publish.
- Không chỉ dựa vào tên key nếu object có thể bị ghi đè.
- Làm cho event consumer và finalize handler idempotent.
- Xóa hoặc vô hiệu hóa URL/session khi upload bị hủy hoặc hết hạn theo khả năng nền tảng.

Đây là vấn đề về tính nhất quán giữa storage, database và queue. Một tệp đã được scan không nên bị thay thế bằng nội dung khác rồi vẫn giữ trạng thái Approved.

## 16. Download, preview và chia sẻ sau upload

Quyền upload không đồng nghĩa với quyền tải xuống. Mọi thao tác đọc cần kiểm tra quyền trên object và resource nghiệp vụ.

Kiểm tra:

- Tệp thuộc user, tenant, hồ sơ hoặc dự án nào?
- Ai được xem metadata, preview và bản gốc?
- Link chia sẻ có người nhận, phạm vi và thời hạn rõ không?
- URL ký sẵn có bị dùng lại sau khi thu hồi quyền không?
- Thumbnail, OCR output và bản chuyển đổi có cùng authorization với bản gốc không?
- Tệp đã bị cách ly hoặc xóa thì download endpoint có từ chối không?
- Có thể đoán ID hoặc object key để truy cập tệp của tenant khác không?

### Phục vụ tệp an toàn

- Dùng Content-Type đã xác minh, không tin header do client gửi.
- Dùng Content-Disposition phù hợp; cân nhắc attachment cho nội dung không tin cậy.
- Thêm X-Content-Type-Options: nosniff khi phù hợp.
- Phục vụ nội dung chủ động từ origin tách biệt nếu cần preview.
- Không render HTML/SVG hoặc tài liệu không tin cậy trực tiếp trong origin có session nhạy cảm nếu chưa có sandbox phù hợp.
- Đặt Cache-Control phù hợp cho dữ liệu riêng tư.
- Tạo URL download có thời hạn và scope hẹp nếu dùng signed URL.

## 17. Upload vào hệ thống import dữ liệu

Import tệp có thể thay đổi hàng nghìn bản ghi. Rủi ro không chỉ nằm ở parser mà còn ở quyền và tính toàn vẹn nghiệp vụ.

Quy trình nên có:

1. Xác minh người tải và phạm vi dữ liệu được phép thay đổi.
2. Kiểm tra định dạng, schema và phiên bản file contract.
3. Giới hạn số dòng, cột, sheet, node và kích thước.
4. Parse trong worker giới hạn tài nguyên.
5. Kiểm tra authorization cho từng record hoặc tập dữ liệu.
6. Tạo preview và báo số lượng bản ghi thêm/sửa/xóa.
7. Hỗ trợ dry-run khi phù hợp.
8. Yêu cầu xác nhận hoặc phê duyệt cho thay đổi có tác động lớn.
9. Commit theo batch có transaction hoặc khả năng rollback phù hợp.
10. Ghi kết quả và lỗi theo record mà không lộ dữ liệu nhạy cảm.

Với CSV/spreadsheet, chú ý formula injection khi dữ liệu được xuất lại cho người khác mở. Với XML, tắt external entity và tính năng parser không cần thiết. Với JSON, giới hạn độ sâu và số phần tử.

## 18. Quản lý retention và xóa tệp

Mỗi loại upload cần thời hạn lưu và quy trình xóa phù hợp. Tệp có thể tồn tại dưới nhiều dạng: bản gốc, chunk, object tạm, thumbnail, preview, OCR output, bản chuyển đổi, cache và backup.

Chính sách cần xác định:

- Mục đích và thời hạn lưu.
- Thời gian giữ object quarantine và upload session dở dang.
- Thời gian giữ bản gốc và bản đã xử lý.
- Xóa mềm hay xóa thực.
- Thu hồi URL ký sẵn và quyền chia sẻ.
- Xóa metadata, cache, thumbnail và output worker.
- Cách xử lý versioning, backup và legal hold.
- Bằng chứng xóa và người chịu trách nhiệm.

Không giả định xóa record trong database đồng nghĩa object storage đã bị xóa. Cần có quy trình đồng bộ, retry và đối chiếu object mồ côi.

## 19. Logging, monitoring và cảnh báo

Upload cần được theo dõi xuyên suốt từ tạo session tới finalize, scan, publish và delete.

Các trường log hữu ích:

- Upload ID và object ID nội bộ.
- Identity ID, tenant ID và resource nghiệp vụ.
- Endpoint, client và môi trường.
- Kích thước, định dạng đã xác minh và checksum nếu phù hợp.
- Thời điểm bắt đầu, hoàn tất, scan, processing và publish.
- Scanner/parser version và trạng thái.
- Worker/job ID, thời gian và tài nguyên tiêu thụ.
- Policy decision, lý do từ chối và correlation ID.
- Người phê duyệt ngoại lệ hoặc hành động quản trị.

Không ghi nội dung tệp, token, cookie hoặc URL ký sẵn đầy đủ vào log thông thường. Metadata có thể chứa thông tin cá nhân; cần giới hạn trường, quyền truy cập và retention.

### Cảnh báo

- Upload tăng đột biến theo user, tenant, client hoặc IP.
- Số object pending/quarantine tăng liên tục.
- Scanner lỗi, timeout hoặc tỷ lệ suspicious tăng.
- Worker tiêu thụ CPU, memory hoặc disk bất thường.
- Upload session hết hạn nhưng vẫn có request finalize.
- Một object được thay đổi sau scan hoặc checksum không khớp.
- Tệp bị download trước khi approved.
- Một tenant tiêu thụ gần hết quota hoặc queue.
- URL ký sẵn được sử dụng ngoài thời hạn hoặc phạm vi.
- Object tạm hoặc chunk mồ côi không được dọn dẹp.

## 20. Rà soát và kiểm thử upload có kiểm soát

Kiểm thử chỉ thực hiện trên endpoint, tenant, tài khoản, loại tệp và môi trường đã được phê duyệt. Dùng tệp mẫu vô hại, dữ liệu giả lập và giới hạn tải được thống nhất. Không đưa malware thật hoặc dữ liệu của người khác lên production.

Các bước:

1. Đối chiếu upload endpoint và storage flow với inventory.
2. Xác minh authentication, object authorization và tenant binding.
3. Kiểm tra giới hạn file count, size, content type và upload concurrency.
4. Xác minh extension, MIME và signature được kiểm tra phía server.
5. Kiểm tra upload session và URL ký sẵn chỉ cho phép object/method đã cấp.
6. Kiểm tra chunk order, finalize, checksum và xử lý retry.
7. Xác minh tệp ở quarantine cho tới khi scan hoàn tất.
8. Kiểm tra scanner timeout/failure không tự chuyển sang Approved.
9. Xác minh worker có quyền và tài nguyên giới hạn.
10. Kiểm tra download/preview giữa hai tài khoản hoặc tenant thử.
11. Kiểm tra cleanup của upload dở dang, chunk mồ côi và object bị từ chối.
12. Đối chiếu audit log, alert, retention và trạng thái cuối.

### Tiêu chí hoàn tất

- Mọi upload entry point có owner, purpose và policy.
- Quyền ghi được xác minh trên user, tenant và resource.
- Giới hạn được thực thi phía server và storage.
- Tệp chưa xác minh không thể được công bố hoặc xử lý ngoài policy.
- Worker không có quyền rộng hơn nhiệm vụ.
- Finalize và event xử lý nhất quán, idempotent.
- Download và preview kiểm tra quyền theo object.
- Có thể truy nguyên upload, scan, publish và delete mà không lộ secret.

## 21. Lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Biện pháp |
|---|---|---|
| Tin extension hoặc Content-Type do client gửi | Tệp giả định dạng được chấp nhận | Kiểm tra signature và parse cấu trúc phía server |
| Chỉ kiểm tra quyền ở giao diện | Caller có thể gọi API trực tiếp | Authorization tại server trên từng resource |
| Dùng filename làm object key/path | Ghi đè, path traversal hoặc xung đột | Key do server tạo, filename chỉ là metadata |
| Upload trực tiếp vào bucket public | Tệp chưa quét có thể bị truy cập | Private quarantine và publish sau kiểm tra |
| URL ký sẵn có quyền quá rộng hoặc thời hạn dài | URL bị lộ có thể dùng để ghi/đọc nhiều object | Scope object/method/size và TTL ngắn |
| Scanner lỗi nhưng upload vẫn được duyệt | Nội dung chưa xác minh được sử dụng | Quarantine, retry hoặc reject theo policy |
| Worker dùng quyền quản trị chung | Tệp độc hại có thể tác động nhiều tài nguyên | Workload identity riêng và least privilege |
| Không giới hạn giải nén hoặc xử lý | Cạn tài nguyên | Giới hạn size, entry, pixel, thời gian và concurrency |
| Finalize không idempotent | Object/job bị tạo trùng hoặc trạng thái sai | Atomic state transition và idempotency |
| Không kiểm tra tenant khi download | Truy cập chéo dữ liệu | Object-level authorization |
| Không dọn upload dở dang | Tốn storage và tăng bề mặt lưu trữ | TTL, lifecycle và orphan cleanup |
| Xóa database record nhưng giữ object | Dữ liệu tồn tại ngoài inventory | Reconciliation và deletion workflow |

## 22. Ưu tiên giảm rủi ro

Ưu tiên theo khả năng tiếp cận, loại nội dung, quyền worker, dữ liệu và mức độ phơi bày.

| Tình huống | Tác động tiềm tàng | Ưu tiên |
|---|---|---|
| Upload không xác thực hoặc không kiểm tra resource owner | Ghi tệp vào hồ sơ hoặc tenant khác | Cao |
| Tệp được công bố ngay sau khi upload | Nội dung độc hại có thể được phục vụ hoặc xử lý | Cao |
| Worker có quyền đọc toàn bộ storage và truy cập mạng rộng | Lỗ hổng parser có thể lan sang tài nguyên khác | Cao |
| Signed URL cho phép ghi object tùy ý và sống lâu | Credential bearer có phạm vi quá rộng | Cao |
| Không giới hạn archive hoặc media decode | Có thể gây cạn tài nguyên | Cao |
| Download dựa vào object ID mà không kiểm tra quyền | Rò rỉ tệp giữa user/tenant | Cao |
| Quarantine có TTL và cleanup rõ ràng | Rủi ro lưu giữ được giới hạn | Theo dõi |
| Upload chỉ cho định dạng đơn giản, context hẹp | Bề mặt parser nhỏ hơn | Rà soát định kỳ |

Không xếp hạng chỉ dựa trên việc endpoint có public hay không. Một upload endpoint nội bộ nhưng được gọi bởi nhiều workload có quyền rộng vẫn có thể là điểm rủi ro đáng kể.

## 23. Quản lý vòng đời và thay đổi

Upload flow thay đổi khi thêm định dạng, tăng giới hạn, chuyển sang direct-to-storage, thay scanner, nâng parser hoặc thay policy bucket. Mỗi thay đổi cần được review và cập nhật inventory.

| Giai đoạn | Việc cần làm |
|---|---|
| Thiết kế | Xác định mục đích, caller, định dạng, quota và storage |
| Review | Đánh giá quyền, parser, scan, worker, download và retention |
| Triển khai | Cập nhật endpoint catalog, bucket policy, identity và alert |
| Vận hành | Theo dõi upload, scan, processing, quota và lỗi |
| Thay đổi | Đánh giá định dạng mới, giới hạn, worker và luồng trực tiếp |
| Thu hồi | Tắt endpoint/URL, xóa credential và dọn object theo policy |

Ngoại lệ như cho phép định dạng đặc biệt hoặc tăng quota phải có owner, lý do, phạm vi, biện pháp bù trừ và thời hạn. Không để cấu hình tạm thời trong bucket, API gateway hoặc worker tồn tại vô thời hạn.

## 24. Ví dụ áp dụng: upload hóa đơn cho hệ thống mua hàng

Một ứng dụng mua hàng cho phép nhân viên tải hóa đơn PDF hoặc ảnh lên hồ sơ đề nghị thanh toán. Hệ thống sử dụng API để tạo upload session, cấp URL ký sẵn cho object storage, sau đó nhận sự kiện hoàn tất và đưa tệp vào quy trình scan/OCR.

Nhóm xác định các bước:

| Thành phần | Trách nhiệm | Kiểm soát |
|---|---|---|
| Upload API | Xác minh user và hồ sơ đề nghị thanh toán | Object authorization, tenant binding, quota |
| Upload session | Gắn caller với object key và TTL | ID ngẫu nhiên, scope hẹp, expiry |
| Object storage | Nhận nội dung trực tiếp | Private bucket, size/checksum constraint |
| Quarantine | Giữ tệp chưa xác minh | Không public, chỉ scanner được đọc |
| Scanner | Kiểm tra định dạng và malware | Fail-safe, timeout và trạng thái rõ |
| OCR worker | Trích xuất số hóa đơn và tổng tiền | Identity riêng, sandbox, CPU/memory limit |
| Approved storage | Lưu bản được chấp nhận | Encryption, retention và quyền theo hồ sơ |
| Download API | Cho phép xem/tải | Kiểm tra owner/tenant, URL ngắn hạn |

Trong rà soát, nhóm phát hiện URL ký sẵn có thời hạn quá dài và cho phép ghi vào prefix rộng. Họ chuyển sang object key do server tạo, giới hạn method và thời hạn, đồng thời yêu cầu finalize xác minh đúng object version và checksum. Nhóm cũng giữ tệp trong quarantine cho tới khi scan hoàn tất, tách quyền OCR worker khỏi quyền quản trị storage và giới hạn số trang PDF.

Kiểm thử staging dùng hai tenant và tệp mẫu vô hại. Nhóm xác minh tenant A không thể hoàn tất session của tenant B, URL hết hạn không thể tiếp tục upload, object thay đổi sau scan không được publish và download API từ chối hồ sơ ngoài quyền. Upload dở dang được dọn theo TTL; audit ghi lại session, scan, publish và delete mà không lưu URL ký sẵn đầy đủ.

Ví dụ cho thấy upload an toàn là một chuỗi trạng thái có kiểm soát. Chỉ xác minh request đầu tiên không đủ nếu URL storage, finalize, worker và download vẫn có quyền rộng.

## 25. Danh sách tự kiểm tra

Trước khi coi file upload đã được quản lý, hãy kiểm tra:

1. Đã liệt kê web, mobile, API, multipart, direct-to-storage, SFTP và partner upload chưa?
2. Mỗi upload có purpose, owner, environment và loại dữ liệu rõ ràng không?
3. Authentication và authorization có kiểm tra user, tenant và resource ở server không?
4. Multipart, binary và chunked upload có giới hạn request, file count và session không?
5. Upload session có gắn caller, object key, TTL và quota không?
6. URL ký sẵn có scope hẹp theo object, method, size và thời hạn không?
7. Extension, MIME, signature và cấu trúc có được xác minh nhiều lớp không?
8. Filename có được tách khỏi storage key và đường dẫn vật lý không?
9. Size, archive entry, decoded pixel, duration và processing time có giới hạn không?
10. Tệp mới upload có ở quarantine cho tới khi scan hoàn tất không?
11. Scanner lỗi hoặc timeout có bị ngăn chuyển tệp sang Approved không?
12. Worker có identity riêng, quyền tối thiểu, sandbox và egress control không?
13. Finalize, storage event và worker job có idempotent và chống race condition không?
14. Download, preview và share có object-level authorization và tenant isolation không?
15. Retention, orphan cleanup, log, alert và bằng chứng xóa có được quản lý không?

Nếu chưa thể trả lời, hãy ghi rõ endpoint, storage, worker, trạng thái tệp và người chịu trách nhiệm xác minh. Một file upload flow được quản lý tốt phải chứng minh ai có quyền ghi tệp vào đâu, nội dung được kiểm tra như thế nào, khi nào tệp được công bố, ai có thể đọc và cách hệ thống thu hồi hoặc xóa toàn bộ bản sao khi không còn nhu cầu.
