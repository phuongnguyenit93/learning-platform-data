# Minimize public metadata

Public metadata là thông tin mà ứng dụng, máy chủ, hạ tầng hoặc tài liệu vô tình hay có chủ đích để lộ cho người truy cập bên ngoài. Metadata thường không phải nội dung nghiệp vụ chính, nhưng có thể giúp người khác nhận diện công nghệ, phiên bản, cấu trúc hệ thống, nhà cung cấp, môi trường, tài khoản, đường dẫn nội bộ hoặc quy trình vận hành.

Trong thiết kế bề mặt tấn công, metadata công khai có thể giúp kẻ tấn công lập bản đồ mục tiêu, chọn lỗ hổng phù hợp, phát hiện thành phần chưa cập nhật, tìm endpoint ít được bảo vệ hoặc suy luận quan hệ giữa các hệ thống. Một banner tiết lộ phiên bản web server, một stack trace chứa đường dẫn tuyệt đối, một source map công khai, một file PDF giữ tên người tạo hay một DNS record nội bộ đều có thể cung cấp manh mối hữu ích khi kết hợp với thông tin khác.

Mục tiêu của việc giảm metadata công khai là chỉ tiết lộ thông tin cần thiết cho chức năng, minh bạch và vận hành hợp lệ; giới hạn chi tiết kỹ thuật có thể giúp lập kế hoạch tấn công; và bảo đảm mọi thông tin được công bố đều có chủ sở hữu, mục đích, thời hạn và quy trình rà soát. Việc giảm metadata không thay thế xác thực, phân quyền, vá lỗi hay phân đoạn mạng. Một endpoint có thể không tiết lộ phiên bản nhưng vẫn phải được bảo vệ đúng cách.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích metadata công khai và cách nó làm tăng khả năng trinh sát mục tiêu.
- Kiểm kê metadata từ HTTP, DNS, TLS, tài liệu, artifact, cloud, API và hệ thống hỗ trợ.
- Phân biệt thông tin cần công khai với thông tin nội bộ hoặc nhạy cảm.
- Giảm banner, header, stack trace, source map, directory listing và metadata trong file.
- Quản lý tài liệu API, schema, endpoint và thông tin vận hành được công bố.
- Thiết kế quy trình kiểm duyệt trước khi phát hành website, ứng dụng, package và tài liệu.
- Kiểm thử từ góc nhìn người dùng không xác thực và phát hiện metadata bị lộ.
- Theo dõi thay đổi, xử lý phát hiện và duy trì mức công bố phù hợp theo thời gian.

## 1. Metadata công khai là gì?

Metadata mô tả một tài nguyên, hệ thống, tệp hoặc giao dịch. Một phần metadata được công bố để hỗ trợ trình duyệt, công cụ tìm kiếm, khả năng tương thích, khả năng truy cập, kiểm toán hoặc tích hợp. Phần khác chỉ xuất hiện do mặc định của framework, máy chủ, công cụ build hay quy trình triển khai.

Ví dụ metadata có thể nhìn thấy từ bên ngoài:

- HTTP response header như Server, X-Powered-By, Via, X-AspNet-Version hoặc header tùy biến.
- Cookie attribute, tên cookie, cache header, ETag, Last-Modified và request identifier.
- Trang lỗi, stack trace, exception name, framework path, hostname và tên file.
- DNS record, tên subdomain, MX, TXT, CAA, certificate transparency và thông tin đăng ký tên miền.
- TLS certificate subject, SAN, issuer, expiry và tên máy chủ.
- Trang tài liệu API, OpenAPI schema, GraphQL introspection, endpoint list và ví dụ request.
- robots.txt, sitemap.xml, security.txt, favicon, manifest và HTML metadata.
- Comment trong HTML, JavaScript bundle, source map, file cấu hình và tên biến build.
- Metadata trong PDF, Word, ảnh, video, archive và tài liệu xuất.
- Package manifest, container label, SBOM, build provenance, version tag và release note.
- Cloud object metadata, bucket name, storage path, region, account alias và public ACL.
- Thông báo hỗ trợ, trang status, trang đăng nhập, thông tin liên hệ và mô tả kiến trúc.

Không phải mọi metadata đều cần ẩn. Ví dụ security.txt có thể giúp nhà nghiên cứu báo cáo lỗ hổng; header bảo mật có thể giúp trình duyệt thực thi chính sách; version hoặc build identifier có thể cần cho hỗ trợ. Quyết định công bố cần dựa trên mục đích và tác động, không phải xóa mọi thông tin có thể nhìn thấy.

## 2. Vì sao metadata làm tăng bề mặt tấn công?

Metadata thường giúp giảm chi phí trinh sát. Kẻ tấn công có thể dùng một manh mối nhỏ để quyết định công cụ, payload hoặc đường tiếp cận tiếp theo.

Một số ví dụ:

| Metadata bị lộ | Manh mối có thể suy ra | Rủi ro |
|---|---|---|
| Server banner kèm phiên bản | Sản phẩm và phiên bản máy chủ | Tìm kiếm lỗ hổng đã công bố hoặc cấu hình mặc định. |
| X-Powered-By | Framework hoặc runtime | Chọn payload phù hợp với stack. |
| Stack trace | Tên package, đường dẫn, class, query | Tìm lỗi logic, thư viện hoặc cấu trúc nội bộ. |
| Source map | Tên source file, comment, route và logic phía client | Hiểu chức năng ẩn hoặc phát hiện endpoint không dự kiến. |
| DNS subdomain | Hệ thống staging, admin, legacy hoặc vendor | Tìm endpoint ít được bảo vệ. |
| Certificate SAN | Tên host và dịch vụ | Mở rộng danh sách mục tiêu. |
| API schema | Endpoint, field, role, enum và luồng nghiệp vụ | Tập trung kiểm thử vào chức năng nhạy cảm. |
| PDF author/path | Người tạo, máy trạm hoặc thư mục nội bộ | Suy luận tổ chức, tài khoản và môi trường. |
| Cloud object metadata | Bucket, key prefix, tenant hoặc hệ thống tạo file | Lộ cấu trúc lưu trữ hoặc quan hệ tài nguyên. |
| Release artifact | Commit, build job, dependency hoặc môi trường | Suy luận quy trình triển khai và thành phần lỗi thời. |

Metadata hiếm khi tự nó tạo ra quyền truy cập trái phép. Rủi ro tăng khi metadata kết hợp với một điểm yếu khác, chẳng hạn phiên bản cũ có lỗ hổng, endpoint quản trị không yêu cầu MFA, bucket cấu hình sai hoặc API kiểm tra quyền không đầy đủ.

Do đó, đánh giá cần ghi nhận cả giá trị thông tin, khả năng kết hợp với dữ liệu công khai khác và tác động nếu bị khai thác. Không nên đánh giá metadata chỉ bằng câu hỏi “có bí mật không”; một thông tin không phải secret vẫn có thể giúp định vị tài sản hoặc chọn đường tấn công.

## 3. Xác định ranh giới công khai và phân loại thông tin

Trước khi loại bỏ metadata, cần xác định đối tượng được phép xem và mục đích công bố. Một website marketing, API đối tác, cổng quản trị và trang nội bộ có yêu cầu công khai khác nhau.

Có thể phân loại theo bốn mức:

| Mức | Mô tả | Ví dụ |
|---|---|---|
| Công khai có chủ đích | Được duyệt để mọi người truy cập. | Tên sản phẩm, hướng dẫn người dùng, security contact. |
| Công khai có điều kiện | Chỉ cung cấp cho đối tác hoặc người dùng đã xác thực. | API schema, tài liệu tích hợp, trạng thái giao dịch. |
| Nội bộ | Dành cho nhân viên hoặc hệ thống nội bộ theo quyền. | Sơ đồ service, tên môi trường, runbook. |
| Nhạy cảm | Có thể gây tác động đáng kể nếu bị lộ. | Token, private key, thông tin đăng nhập, cấu hình bảo mật chi tiết. |

Một số metadata vốn được công bố theo thiết kế của giao thức. DNS công khai và certificate transparency có thể khiến tên host xuất hiện ngoài ý muốn; không thể dựa vào việc xóa một trang web để làm thông tin đã được công bố biến mất khỏi các nguồn lưu trữ độc lập. Cần thiết kế tên host không chứa thông tin nhạy cảm và tránh đưa hostname nội bộ hoặc tên khách hàng vào chứng thư công khai nếu không cần.

Quyết định phân loại nên do owner của hệ thống và dữ liệu xác nhận. Nhóm bảo mật hỗ trợ đánh giá rủi ro, nhưng không tự suy đoán rằng mọi thông tin kỹ thuật đều cần ẩn hoặc mọi thông tin được công bố đều an toàn.

## 4. Lập inventory metadata

Kiểm kê cần bao gồm những gì người dùng ẩn danh, công cụ tìm kiếm, đối tác, nhà cung cấp và người dùng đã xác thực có thể nhìn thấy. Hãy thu thập từ nhiều điểm quan sát, bởi CDN, reverse proxy, load balancer, application và storage có thể thêm metadata khác nhau.

### 4.1. Nguồn cần kiểm tra

- Trang chủ, trang đăng nhập, trang lỗi và mọi route công khai.
- HTTP response header, cookie, redirect và cache behavior.
- API endpoint, schema, tài liệu, sandbox và trang developer portal.
- DNS zone công khai, certificate và thông tin đăng ký domain.
- JavaScript, CSS, source map, image, font, manifest và static asset.
- PDF, Office document, ảnh, video, archive và file tải xuống.
- Container image, package, release archive và build artifact được công bố.
- Cloud storage, CDN, public bucket, object tag và URL tải file.
- Trang status, support portal, help center, forum và nội dung tuyển dụng.
- robots.txt, sitemap.xml, security.txt và các file well-known.
- Nội dung trên kho mã nguồn, issue, release note và tài liệu công khai.

### 4.2. Trường inventory

| Trường | Mô tả |
|---|---|
| Asset | Website, API, domain, file, artifact hoặc dịch vụ. |
| Metadata | Header, field, banner, comment, version hoặc thuộc tính được quan sát. |
| Vị trí | URL, endpoint, response, file path hoặc nguồn công bố. |
| Audience | Ẩn danh, người dùng, đối tác, nhân viên hoặc nhà cung cấp. |
| Purpose | Vì sao metadata được hiển thị. |
| Classification | Công khai, có điều kiện, nội bộ hoặc nhạy cảm. |
| Owner | Nhóm chịu trách nhiệm. |
| Risk | Khả năng trinh sát, lộ dữ liệu hoặc hỗ trợ khai thác. |
| Decision | Giữ, giảm chi tiết, chuyển sang xác thực hoặc loại bỏ. |
| Evidence | Request/response, file mẫu, screenshot hoặc scan result. |
| Review date | Ngày kiểm tra gần nhất và lịch kiểm tra tiếp theo. |

Không đưa token, password hoặc dữ liệu bí mật vào inventory. Bằng chứng cần được redaction và lưu trong kho có kiểm soát truy cập.

## 5. Kiểm soát HTTP response header và banner

Máy chủ, framework, proxy và CDN có thể tự thêm header. Cần xác định thành phần nào tạo ra từng header để sửa đúng tầng. Nếu chỉ sửa application, reverse proxy có thể tiếp tục thêm banner; nếu chỉ sửa proxy, framework có thể thêm header khác ở một số response.

Một số header có thể tiết lộ stack hoặc cấu hình:

- Server.
- X-Powered-By.
- X-AspNet-Version.
- X-AspNetMvc-Version.
- Via hoặc header chứa tên proxy.
- Header tùy biến có build number, hostname hoặc tên cluster.
- Header debug và tracing không dành cho người dùng công khai.

Có thể loại bỏ hoặc giảm chi tiết banner nếu không phục vụ chức năng. Tuy nhiên, không xóa các header bảo mật chỉ vì chúng tiết lộ công nghệ. Các header như Strict-Transport-Security, Content-Security-Policy, X-Content-Type-Options, Referrer-Policy và các chính sách liên quan có vai trò bảo vệ trình duyệt. Cần kiểm tra tác dụng trước khi thay đổi.

### 5.1. Ví dụ response

Response trước khi giảm metadata:

~~~http
HTTP/1.1 200 OK
Server: ExampleServer/4.2.1
X-Powered-By: FrameworkName/7.3
X-AspNet-Version: 4.0.30319
X-Internal-Cluster: prod-web-03
X-Debug-Mode: false
Content-Type: application/json
~~~

Response đã được rà soát:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Cache-Control: no-store
~~~

Đây chỉ là ví dụ minh họa. Không nên sao chép nguyên response thứ hai cho mọi endpoint: cache policy, CORS, CSP, HSTS và các header khác phải phù hợp với chức năng, loại dữ liệu và kiến trúc thực tế.

### 5.2. Quy trình kiểm soát

1. Thu thập response từ nhiều route, cả thành công và lỗi.
2. Xác định header được thêm bởi CDN, proxy, web server hay framework.
3. Phân loại header theo chức năng và mức tiết lộ.
4. Xóa banner hoặc giá trị chi tiết không cần thiết ở tầng tạo ra chúng.
5. Giữ nguyên hoặc cải thiện header bảo mật.
6. Kiểm tra redirect, response 4xx/5xx, static asset và API.
7. Kiểm tra header sau CDN vì cache hoặc proxy có thể tạo response khác.
8. Lưu baseline để phát hiện khi nâng cấp framework làm header xuất hiện trở lại.

Không thay banner bằng một giá trị giả nhằm đánh lừa người dùng. Thông tin giả có thể làm hỏng chẩn đoán, gây nhầm lẫn cho đội vận hành và không giải quyết được điểm yếu thực tế.

## 6. Xử lý lỗi và thông báo ngoại lệ

Trang lỗi thường là nguồn rò rỉ metadata lớn. Stack trace có thể chứa đường dẫn tuyệt đối, tên class, phiên bản thư viện, câu lệnh SQL, hostname, tên bucket, internal IP hoặc biến môi trường.

Ở phía người dùng công khai, phản hồi nên nêu vấn đề ở mức cần thiết và cung cấp mã tham chiếu để hỗ trợ. Chi tiết kỹ thuật cần được ghi vào log nội bộ có kiểm soát.

Ví dụ không an toàn:

~~~text
Unhandled exception at /srv/apps/customer-api/src/controllers/PaymentController.cs
Database connection failed: db-prod-03.internal:5432
NpgsqlException: relation payments_archive does not exist
Framework version: 8.0.x
Correlation token: eyJhbGciOi...
~~~

Ví dụ phản hồi phù hợp hơn:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Đã xảy ra lỗi khi xử lý yêu cầu",
  "status": 500,
  "detail": "Vui lòng thử lại sau hoặc liên hệ bộ phận hỗ trợ.",
  "request_id": "req-7f31a2"
}
~~~

Request ID phải là mã tham chiếu không mang secret hoặc dữ liệu cá nhân. Không dùng session ID, access token hay ID có thể đoán để làm correlation ID.

### 6.1. Log nội bộ

Log nội bộ có thể lưu stack trace và chi tiết phục vụ điều tra nếu:

- Có quyền truy cập theo vai trò và mục đích.
- Secret, password, token và dữ liệu cá nhân được redaction.
- Log được bảo vệ khỏi sửa đổi trái phép.
- Có retention phù hợp và quy trình xóa.
- Request ID không cho phép truy cập log trực tiếp.
- Nội dung lỗi không bị phản hồi nguyên văn ra API công khai.

Không thay lỗi chi tiết bằng lỗi chung trong log nội bộ; điều đó làm giảm khả năng phát hiện và xử lý sự cố. Cần phân biệt nội dung cho client và nội dung cho người vận hành.

## 7. Giảm metadata trong HTML, JavaScript và static asset

Các tài nguyên frontend có thể chứa comment, source map, tên route, cấu hình build, endpoint không dùng, feature flag hoặc chuỗi debug. Những thông tin này có thể được trích xuất ngay cả khi giao diện không hiển thị.

Rà soát:

- HTML comment có chứa tên người phát triển, ticket, môi trường hoặc đường dẫn.
- Meta tag và generator tag tiết lộ CMS/framework/version.
- JavaScript source map trỏ tới source tree hoặc file nội bộ.
- Bundle có debug symbol, console message hoặc source code không cần phân phối.
- Biến môi trường build, URL staging, hostname nội bộ và API base URL.
- Feature flag, route quản trị hoặc chức năng thử nghiệm.
- File manifest, service worker, web app manifest và asset naming.
- Static directory listing hoặc endpoint cho phép liệt kê file.

Source map giúp gỡ lỗi nhưng cũng có thể công khai source code, comment và tên module. Có thể giữ source map trong hệ thống giám sát lỗi riêng và giới hạn truy cập bằng cơ chế phù hợp. Nếu cần công khai source map cho sản phẩm open source hoặc debug có chủ đích, phải review nội dung trước khi phát hành.

Không đưa secret vào frontend bundle. Bất kỳ giá trị nào được gửi tới trình duyệt đều có thể được người dùng đọc, kể cả khi tên biến hoặc file bị minify.

### 7.1. Build pipeline

- Tách cấu hình dev, staging và production.
- Tắt debug mode và debug endpoint trong production.
- Không đưa source map nội bộ vào public artifact.
- Kiểm tra bundle bằng secret scanner và pattern scan.
- Kiểm tra comment, hostname và route trước khi upload CDN.
- Lưu artifact đã được duyệt và gắn build provenance.
- Kiểm tra cache CDN sau khi thay asset.

## 8. Tài liệu API và schema

Tài liệu API có thể công khai có chủ đích, nhưng cần kiểm tra xem nó có chứa endpoint nội bộ, field nhạy cảm, role quản trị, sample token hoặc cấu trúc dữ liệu chưa được phép tiết lộ hay không.

Các nguồn thường gặp:

- OpenAPI/Swagger UI.
- GraphQL schema và introspection.
- gRPC reflection.
- API collection, Postman workspace và sample request.
- Developer portal, SDK và code sample.
- Endpoint health, metrics, debug và admin.
- Error response và validation message.

### 8.1. Phân loại API documentation

Tài liệu công khai nên chỉ mô tả API được hỗ trợ cho audience công khai. Tài liệu dành cho đối tác có thể cần xác thực hoặc quyền truy cập theo tổ chức. Tài liệu nội bộ phải được bảo vệ bằng identity và authorization, không dựa vào URL khó đoán.

Nếu tắt introspection hoặc ẩn tài liệu trong production, hãy nhớ rằng điều đó không phải biện pháp kiểm soát truy cập. API vẫn cần xác thực và phân quyền tại endpoint. Người dùng có thể suy ra endpoint từ ứng dụng client, SDK, log hoặc traffic hợp lệ.

### 8.2. Kiểm tra schema

Rà soát:

- Endpoint quản trị hoặc endpoint thử nghiệm.
- Field nội bộ chỉ dành cho service-to-service.
- Enum hoặc trạng thái nghiệp vụ tiết lộ quy trình nội bộ.
- Sample request chứa token, email, customer ID hoặc dữ liệu thật.
- Server URL trỏ tới staging, private hostname hoặc địa chỉ quản trị.
- Comment mô tả cách bypass hoặc giới hạn bảo mật.
- Field debug, stack, internal error hoặc thông tin triển khai.

Giữ tài liệu cần thiết cho developer và đối tác. Dùng schema riêng theo audience nếu sản phẩm có nhiều mức công bố.

## 9. DNS, subdomain và certificate metadata

DNS và certificate là nguồn dữ liệu công khai quan trọng. Việc giảm metadata ở đây cần thực tế: một số thông tin được thiết kế để phân giải công khai hoặc xác minh TLS.

Rà soát:

- Subdomain cũ, staging, dev, test, admin, legacy và endpoint không còn dùng.
- DNS record trỏ tới dịch vụ đã ngừng hoặc nhà cung cấp không còn sở hữu.
- TXT record có token xác minh cũ, thông tin hệ thống hoặc giá trị không còn cần.
- MX, SPF, DKIM, DMARC và CAA được cấu hình đúng mục đích.
- Certificate SAN có hostname không cần công bố.
- Certificate hết hạn, certificate không còn sử dụng hoặc wildcard quá rộng.
- Tên host chứa tên khách hàng, dự án nhạy cảm hoặc thông tin môi trường.

Certificate Transparency giúp phát hiện chứng thư được cấp và làm tên host có thể xuất hiện trong log công khai. Không thể coi CT log là nơi có thể xóa thông tin theo yêu cầu thông thường. Vì vậy, cần đặt tên host không nhúng bí mật và kiểm tra SAN trước khi yêu cầu cấp chứng thư.

Không xóa các DNS record cần cho email, xác minh domain, TLS hoặc dịch vụ hợp lệ. Việc thay đổi DNS có thể gây gián đoạn và cần kiểm tra TTL, dependency và kế hoạch rollback.

### 9.1. DNS hygiene

- Duy trì owner cho từng zone và record.
- Xóa record không còn cần sau khi xác nhận dependency.
- Kiểm tra dangling CNAME và nguy cơ subdomain takeover.
- Không công bố private IP hoặc hostname nội bộ trong public zone nếu không có mục đích.
- Hạn chế quyền thay đổi zone và bật audit.
- Rà soát định kỳ các subdomain xuất hiện trong certificate và nguồn công khai.

## 10. Metadata trong tài liệu và file tải xuống

File do ứng dụng tạo hoặc nhân viên tải lên có thể giữ metadata không hiển thị trong nội dung. Ví dụ PDF có author, creator application, title, subject, timestamp và đường dẫn; ảnh có EXIF chứa thiết bị, tọa độ hoặc thời gian; Office document có tên người sửa và lịch sử revision.

Các loại metadata cần xem xét:

| Loại file | Metadata có thể lộ |
|---|---|
| PDF | Author, creator, producer, title, subject, file path, XMP. |
| Word/Excel/PowerPoint | Người tạo, người sửa, company, template path, comment, revision. |
| JPEG/HEIC | EXIF, GPS, camera model, timestamp, software. |
| PNG/SVG | Comment, software, embedded metadata, hidden layer hoặc resource. |
| Video/audio | Device, location, recording time, encoder, project name. |
| ZIP/archive | File path, username trong path, comment, cấu trúc build. |
| Log/export | Hostname, username, IP, tenant, internal ID và query. |

### 10.1. Quy trình làm sạch file

1. Xác định file có được công bố ra bên ngoài hay không.
2. Xác định metadata cần giữ cho khả năng truy cập, pháp lý, provenance hoặc bản quyền.
3. Dùng công cụ phù hợp để xem metadata của file mẫu.
4. Xóa hoặc chuẩn hóa các trường không cần công bố.
5. Kiểm tra comment, revision, hidden sheet/layer và embedded object.
6. Xuất lại file từ nguồn đã được duyệt.
7. Mở file bằng công cụ độc lập và xác minh metadata sau khi xuất.
8. Lưu bản gốc trong kho nội bộ có kiểm soát nếu cần cho kiểm toán.

Không xóa metadata có giá trị pháp lý, kiểm toán hoặc provenance khi chưa có quyết định của owner. Làm sạch cần theo policy và loại tài liệu, không chạy một lệnh xóa chung cho mọi định dạng.

### 10.2. Ảnh và vị trí

Ảnh chụp từ thiết bị di động có thể chứa GPS. Trước khi công bố ảnh liên quan đến nhân viên, khách hàng, cơ sở vật chất hoặc sự kiện nội bộ, kiểm tra EXIF và các dấu hiệu nhận diện vị trí. Không chỉ dựa vào giao diện xem ảnh vì nhiều viewer không hiển thị toàn bộ metadata.

## 11. robots.txt, sitemap và file well-known

robots.txt là chỉ dẫn cho crawler hợp tác, không phải cơ chế kiểm soát truy cập. Đưa đường dẫn quản trị hoặc tên file nhạy cảm vào robots.txt có thể vô tình tạo danh sách mục tiêu cho người khác. Nếu một tài nguyên không được phép truy cập công khai, phải dùng authentication, authorization và cấu hình mạng phù hợp.

sitemap.xml giúp công cụ tìm kiếm phát hiện nội dung. Cần đảm bảo nó chỉ liệt kê URL dự kiến được index và không chứa hostname nội bộ, tham số nhạy cảm hoặc đường dẫn thử nghiệm.

Các file well-known có thể phục vụ mục đích hợp lệ:

- security.txt cung cấp kênh báo cáo lỗ hổng.
- assetlinks hoặc apple-app-site-association hỗ trợ xác minh liên kết ứng dụng.
- Các file xác minh domain hoặc cấu hình giao thức.
- Mục tiêu ACME challenge hoặc cơ chế cấp chứng thư.

Trước khi công bố, kiểm tra nội dung, owner, thời hạn và quyền truy cập. Không xóa file well-known cần thiết để giảm metadata nếu việc đó làm hỏng xác minh hoặc kênh báo cáo bảo mật.

## 12. Cloud, storage và metadata của hạ tầng

Cloud provider có thể cung cấp metadata về bucket, object, account, region, resource tag, endpoint, service role hoặc cấu hình public access. Một số trường là công khai theo thiết kế; một số chỉ lộ do quyền hoặc cấu hình sai.

Kiểm tra:

- Tên bucket, container, object prefix và URL công khai.
- Object metadata như content-disposition, custom header, user metadata và tag.
- Public listing, directory index, ACL và policy.
- Account alias, project ID, tenant identifier và region.
- Cloud resource tag chứa owner email, hostname, ticket hoặc tên dự án nhạy cảm.
- Snapshot, image, backup và artifact được chia sẻ công khai.
- Endpoint quản trị, metadata service và control plane.
- Public dashboard, metrics, trace và health endpoint.

Không công bố account identifier hoặc tên tài nguyên có thể tạo rủi ro nếu không cần. Tuy nhiên, một số identifier có thể xuất hiện công khai trong URL hoặc policy và không phải secret. Không thay thế kiểm soát IAM bằng cách đổi tên bucket hoặc làm tên khó đoán.

### 12.1. Kiểm soát object metadata

Khi upload file, chuẩn hóa metadata do người dùng gửi. Không để user-controlled filename, content type hoặc custom metadata tạo header injection, lộ tên nội bộ hoặc ghi đè thuộc tính bảo mật. Đặt Content-Type và Content-Disposition theo nội dung đã xác minh, đồng thời tránh phản chiếu trực tiếp dữ liệu đầu vào vào response header.

## 13. Package, container image và build artifact

Artifact có thể tiết lộ source path, commit hash, branch name, build server, dependency version, internal registry, user name hoặc thông tin CI. Một số metadata cần cho provenance và kiểm toán; một số không cần công khai.

Rà soát:

- Container labels và environment defaults.
- Image history và layer metadata.
- Package manifest, repository URL và build path.
- Debug symbol, source map và test fixture.
- Git remote, commit author, branch name và internal issue reference.
- Release archive có file cấu hình hoặc secret.
- SBOM và provenance statement.
- Version tag có lộ lịch phát hành hoặc cấu trúc môi trường.

SBOM và provenance có giá trị bảo mật chuỗi cung ứng. Không nên xóa chúng một cách máy móc. Hãy quyết định audience và nơi công bố; có thể cung cấp bản đầy đủ cho khách hàng/đối tác theo cơ chế phù hợp và bản công khai đã được rà soát.

### 13.1. Kiểm tra trước phát hành

- Quét secret trong artifact và mọi layer.
- Kiểm tra source map, debug file, test data và file cấu hình.
- Kiểm tra label, path và tên môi trường.
- Xác minh SBOM không chứa dữ liệu nhạy cảm ngoài mục đích.
- Kiểm tra quyền truy cập registry và release storage.
- Gắn artifact digest và provenance để tránh thay đổi sau khi duyệt.
- Lưu bằng chứng phê duyệt và kết quả scan.

## 14. Metadata trong thông báo và kênh hỗ trợ

Thông tin công khai còn xuất hiện trong email, trang status, help center, forum, thông báo lỗi và tài liệu tuyển dụng. Nội dung này có thể tiết lộ nhà cung cấp, hệ thống đang dùng, thời gian bảo trì, tên môi trường, quy trình vận hành hoặc cấu trúc tổ chức.

Cần rà soát:

- Email header và attachment metadata.
- Tên máy chủ, địa chỉ nội bộ và đường dẫn trong hướng dẫn hỗ trợ.
- Screenshot chứa tab trình duyệt, username, tenant, ticket ID hoặc dashboard.
- Trang status tiết lộ chi tiết hạ tầng hoặc tên dịch vụ nội bộ.
- Thông báo lỗi hiển thị stack, vendor account hoặc internal reference.
- Nội dung tuyển dụng tiết lộ chi tiết bảo mật, hệ thống chưa công bố hoặc kiến trúc nhạy cảm.
- Forum và issue tracker có log hoặc file cấu hình đính kèm.

Không loại bỏ thông tin cần thiết để người dùng hiểu tình trạng dịch vụ. Trang status có thể công bố tác động và thời gian khôi phục ở mức phù hợp mà không tiết lộ cấu trúc mạng hoặc chi tiết bảo vệ nội bộ.

## 15. Giữ lại metadata cần thiết cho bảo mật và vận hành

Một sai lầm phổ biến là xóa quá nhiều header hoặc thông tin vận hành vì cho rằng càng ít metadata càng an toàn. Điều này có thể làm suy yếu bảo mật, khả năng chẩn đoán, hỗ trợ người dùng hoặc tuân thủ.

Ví dụ metadata nên giữ khi có mục đích:

- HSTS, CSP, X-Content-Type-Options và các header bảo vệ trình duyệt.
- Request ID không chứa secret để hỗ trợ tra cứu sự cố.
- Cache-Control phù hợp để tránh cache dữ liệu nhạy cảm.
- Security.txt để tiếp nhận báo cáo lỗ hổng.
- Build identifier không nhạy cảm để hỗ trợ tương quan release.
- SBOM và provenance được cung cấp cho audience phù hợp.
- Thông tin pháp lý, quyền riêng tư, bản quyền và liên hệ cần công bố.
- Thông tin accessibility và mô tả nội dung cần thiết cho người dùng.

Hãy dùng nguyên tắc “công bố có mục đích”: mỗi trường metadata cần có lý do, audience, owner và thời hạn review. Nếu không xác định được mục đích hoặc owner, cần đánh giá để giảm, loại bỏ hoặc chuyển sang kênh có kiểm soát.

## 16. Quy trình phê duyệt metadata trước phát hành

Metadata có thể được thêm trở lại khi nâng cấp framework, đổi CDN, thêm plugin, xuất file hoặc thay đổi pipeline. Vì vậy, cần biến kiểm tra metadata thành một phần của release process.

Quy trình tham chiếu:

~~~mermaid
flowchart TD
    A[Build website, API or artifact] --> B[Collect public-facing outputs]
    B --> C[Scan headers, files, DNS and schemas]
    C --> D[Classify observed metadata]
    D --> E{Approved purpose and audience?}
    E -->|Yes| F[Verify no secret or internal detail]
    E -->|No| G[Remove, reduce or restrict access]
    F --> H[Security and owner review]
    G --> H
    H --> I{Checks pass?}
    I -->|No| J[Fix and rebuild]
    J --> B
    I -->|Yes| K[Publish approved artifact]
    K --> L[Post-release external verification]
    L --> M[Record evidence and review date]
~~~

Các bước thực hiện:

1. Thu thập artifact và response đúng với cấu hình production.
2. Quét metadata tự động và kiểm tra thủ công các trường rủi ro cao.
3. So sánh với baseline đã được phê duyệt.
4. Xác định trường mới, thay đổi giá trị hoặc metadata xuất hiện ngoài dự kiến.
5. Phân loại theo audience và mục đích.
6. Yêu cầu owner phê duyệt ngoại lệ cần thiết.
7. Sửa cấu hình hoặc pipeline ở nguồn tạo metadata.
8. Chạy lại scan và negative test.
9. Phát hành đúng artifact đã duyệt.
10. Kiểm tra từ bên ngoài sau phát hành và lưu bằng chứng.

Không chỉ scan source code. Metadata công khai có thể được thêm bởi reverse proxy, CDN, API gateway, storage hoặc công cụ chuyển đổi tài liệu ở giai đoạn cuối.

## 17. Kiểm thử metadata từ góc nhìn bên ngoài

Kiểm thử nên dùng tài khoản và quyền đại diện cho từng audience. Với người dùng ẩn danh, cần xác định những gì có thể lấy mà không đăng nhập. Với đối tác, kiểm tra tài liệu và API được cấp. Với nhân viên, xác minh tài liệu nội bộ không bị đưa nhầm vào public portal.

Các kiểm tra phù hợp:

| Nhóm | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| HTTP | Thu thập header ở route chính, route lỗi và static asset. | Không lộ banner, hostname hoặc debug value không cần thiết. |
| Error | Gửi input sai trong test environment. | Phản hồi không chứa stack trace, SQL hoặc path nội bộ. |
| Frontend | Kiểm tra bundle, source map và comment. | Không có secret hoặc source nội bộ ngoài chủ đích. |
| API | Kiểm tra schema và endpoint theo audience. | Chỉ công bố API đã duyệt; endpoint vẫn enforce auth. |
| DNS | Rà soát zone công khai và subdomain cũ. | Không có record không owner hoặc dangling record. |
| TLS | Kiểm tra certificate SAN và metadata. | Hostname được duyệt, không chứa thông tin nhạy cảm. |
| Documents | Trích xuất metadata file mẫu. | Không lộ author, path, GPS hoặc comment ngoài mục đích. |
| Cloud | Kiểm tra public listing và object metadata. | Chỉ tài nguyên được duyệt mới công khai. |
| Artifact | Quét image, package và release archive. | Không chứa secret, file debug hoặc cấu hình nội bộ. |
| Well-known | Kiểm tra robots, sitemap và security.txt. | Nội dung đúng mục đích, không dùng thay access control. |

Khi phát hiện metadata nhạy cảm, ghi lại vị trí, loại dữ liệu, audience, thời gian quan sát, owner và tác động. Redact giá trị nhạy cảm trong báo cáo; không phát tán lại nội dung lộ ra ngoài nhóm xử lý.

## 18. Theo dõi thay đổi và phát hiện metadata mới

Metadata có thể thay đổi ngoài release chính thức. CDN có thể thêm header, certificate tự động được cấp, plugin mới tạo endpoint, hoặc công cụ xuất file thêm metadata.

Nên theo dõi:

- Header mới hoặc banner xuất hiện sau deploy.
- Hostname hoặc SAN mới trong certificate.
- DNS record và subdomain mới.
- Public endpoint hoặc API schema thay đổi.
- Source map, debug file hoặc directory listing mới.
- File công khai có author, path hoặc GPS.
- Object storage thay đổi ACL hoặc metadata.
- Package/image label và build provenance thay đổi.
- Trang status hoặc support portal công bố nội dung mới.
- Lỗi 4xx/5xx bắt đầu trả chi tiết hơn sau nâng cấp framework.

Thiết lập baseline theo asset và audience. Alert cần tập trung vào thay đổi có ý nghĩa, tránh cảnh báo mọi thay đổi hợp lệ. Mỗi finding cần owner, mức độ, quyết định xử lý, hạn hoàn thành và bằng chứng sau remediation.

## 19. Xử lý khi metadata nhạy cảm đã bị công bố

Khi phát hiện thông tin nội bộ hoặc bí mật đã công khai, cần đánh giá nội dung, thời gian tồn tại và khả năng bị thu thập bởi crawler, cache hoặc bên thứ ba.

Trình tự xử lý:

1. Xác định metadata, URL/file, audience và thời điểm bắt đầu công bố.
2. Xác định owner và hệ thống tạo ra metadata.
3. Đánh giá liệu nội dung có chứa secret, credential, personal data hoặc chi tiết hỗ trợ tấn công hay không.
4. Nếu có secret hoặc credential, coi là đã lộ và revoke/rotate theo incident process.
5. Gỡ hoặc giảm metadata tại nguồn tạo ra nó.
6. Purge cache/CDN khi phù hợp và kiểm tra bản sao trong storage.
7. Đánh giá crawler, search index, archive và cache bên ngoài; yêu cầu xử lý theo quy trình của nhà cung cấp nếu cần.
8. Kiểm tra log truy cập và dấu hiệu sử dụng dữ liệu bị lộ.
9. Cập nhật baseline, scanner và release gate để ngăn tái diễn.
10. Lưu bằng chứng, owner, thời điểm và kết quả xử lý.

Xóa nội dung khỏi website không đảm bảo bản sao đã biến mất khỏi search engine, archive, mirror hoặc người đã tải file. Nếu giá trị lộ là token, password hoặc private key, cần thay thế ngay cả khi trang đã được gỡ.

Nếu metadata chỉ là một hostname hoặc version, đánh giá khả năng khai thác kết hợp với lỗ hổng khác. Không tự động coi mọi metadata là sự cố nghiêm trọng; phân loại theo tác động thực tế và khả năng lạm dụng.

## 20. Ví dụ: giảm metadata trên một cổng API

Một công ty vận hành cổng API cho khách hàng. Khi truy cập ẩn danh, response tiết lộ web server và framework version. Trang lỗi trả stack trace cùng đường dẫn nội bộ. OpenAPI UI công khai cả endpoint admin và URL staging. Source map của frontend chứa comment và tên file trong repository.

### 20.1. Phát hiện

Nhóm kiểm tra ghi nhận:

- Banner server và framework version ở mọi response.
- Lỗi 500 trả tên class, query và hostname database.
- API documentation liệt kê endpoint quản trị.
- Server URL trong schema trỏ tới staging.
- Source map được phục vụ công khai.
- Một file PDF hướng dẫn có author và đường dẫn build nội bộ.

### 20.2. Khắc phục

- Cấu hình web server, proxy và framework loại bỏ banner không cần thiết.
- Trả lỗi chung cho client; lưu stack trace trong log nội bộ đã redaction.
- Tách schema công khai và schema dành cho đội vận hành; bảo vệ tài liệu nội bộ bằng xác thực.
- Xóa URL staging khỏi schema phát hành.
- Lưu source map trong hệ thống theo dõi lỗi có kiểm soát truy cập.
- Làm sạch metadata PDF theo policy tài liệu.
- Giữ nguyên header bảo mật và request ID phục vụ hỗ trợ.
- Thêm scan vào pipeline và kiểm tra lại response qua CDN.

### 20.3. Xác minh

Kiểm tra từ trình duyệt không đăng nhập và công cụ HTTP trong môi trường được duyệt:

- Không còn banner kỹ thuật không cần thiết.
- Response lỗi không chứa stack trace hoặc hostname.
- Tài liệu công khai chỉ mô tả API được phép công bố.
- Endpoint admin vẫn yêu cầu identity và authorization ngay cả khi không xuất hiện trong tài liệu.
- Source map không thể tải từ public origin.
- PDF đã xuất không còn metadata nội bộ ngoài mục đích.
- Header bảo mật vẫn tồn tại và có giá trị đúng.
- Log nội bộ vẫn đủ chi tiết để đội vận hành điều tra.

Việc giảm metadata không thay đổi quyền của API. Nhóm vẫn phải kiểm thử authorization trực tiếp trên endpoint, bởi ẩn endpoint khỏi tài liệu không ngăn được người dùng tìm thấy hoặc gọi nó.

## 21. Những sai lầm thường gặp

**Xóa mọi header.** Có thể vô tình xóa HSTS, CSP hoặc header bảo vệ trình duyệt. Phân loại theo mục đích trước khi sửa.

**Dựa vào robots.txt để giấu endpoint.** robots.txt công khai và không chặn truy cập. Dùng authentication, authorization và network policy.

**Chỉ sửa application.** Proxy, CDN hoặc framework có thể tiếp tục thêm metadata. Kiểm tra response cuối cùng từ bên ngoài.

**Ẩn phiên bản nhưng không vá lỗi.** Việc không công bố version không loại bỏ lỗ hổng. Duy trì dependency inventory, patch và kiểm thử.

**Xóa tài liệu API mà không bảo vệ endpoint.** Endpoint vẫn có thể được tìm ra từ client hoặc traffic. Enforce quyền tại API.

**Xóa source map nhưng để secret trong bundle.** Minify không bảo vệ secret. Không đưa secret vào frontend ngay từ đầu.

**Làm sạch file mà không kiểm tra bản xuất.** Công cụ có thể giữ metadata trong XMP, hidden layer hoặc embedded object. Mở lại file và xác minh sau khi xuất.

**Xóa DNS record không đánh giá dependency.** Có thể làm hỏng email, TLS hoặc tích hợp. Xác định owner, TTL và kế hoạch rollback.

**Giả mạo banner.** Thông tin sai làm hỏng chẩn đoán và không cải thiện kiểm soát bảo mật. Loại bỏ phần không cần thiết ở nguồn tạo ra nó.

**Không theo dõi sau release.** Framework, plugin hoặc CDN có thể thêm metadata trở lại. Dùng baseline và post-release verification.

## 22. Quy trình rà soát Minimize public metadata

Có thể áp dụng quy trình sau cho một website, API hoặc sản phẩm:

1. Xác định audience: ẩn danh, người dùng, đối tác, nhân viên và nhà cung cấp.
2. Liệt kê domain, endpoint, file, artifact, tài liệu và dịch vụ công khai.
3. Thu thập header, error response, DNS, certificate, schema và metadata file.
4. Phân loại từng trường theo mức công khai và mục đích.
5. Xác định metadata hỗ trợ trinh sát, lộ thông tin nội bộ hoặc bí mật.
6. Giữ metadata cần thiết cho bảo mật, accessibility, pháp lý và vận hành.
7. Giảm banner, debug detail, source map và thông tin build không cần công khai.
8. Tách tài liệu theo audience và bảo vệ nội dung nội bộ.
9. Kiểm tra DNS, certificate, cloud storage và artifact.
10. Làm sạch tài liệu và file tải xuống theo từng định dạng.
11. Thêm scan và release gate vào pipeline.
12. Kiểm thử từ góc nhìn bên ngoài sau khi deploy.
13. Theo dõi baseline và phát hiện metadata mới.
14. Ghi owner, exception, evidence và lịch review.
15. Khi phát hiện secret, revoke/rotate và xử lý như credential exposure.

### Bảng bằng chứng hoàn thành

| Hạng mục | Câu hỏi | Bằng chứng |
|---|---|---|
| Audience | Ai có thể xem metadata? | Ma trận audience và quyền truy cập. |
| HTTP | Header và lỗi có tiết lộ chi tiết không cần thiết không? | Response capture từ nhiều route. |
| Frontend | Bundle/source map có nội dung nội bộ không? | Build scan và kiểm tra asset. |
| API | Schema công khai có đúng phạm vi không? | Schema đã duyệt và auth test. |
| DNS/TLS | Hostname và certificate có được duyệt không? | DNS inventory và certificate report. |
| Documents | File tải xuống có metadata nhạy cảm không? | Metadata inspection sau export. |
| Cloud | Bucket/object có lộ metadata hoặc listing không? | Storage policy và external access test. |
| Artifact | Package/image có secret hoặc build path không? | Secret scan, image scan, provenance review. |
| Headers | Header bảo mật có được giữ đúng không? | Header baseline và browser test. |
| Monitoring | Metadata mới có được phát hiện không? | Baseline diff, alert và owner record. |
| Incident | Có thể gỡ, purge và rotate khi lộ không? | Incident procedure và evidence. |

## 23. Tiêu chí hoàn thành

Một hệ thống giảm metadata công khai tốt khi có thể chứng minh:

- Metadata của website, API, DNS, TLS, file, artifact và cloud đã được kiểm kê.
- Mỗi trường công khai có audience, mục đích và owner.
- Banner, version và debug detail không cần thiết đã được giảm tại nguồn tạo ra chúng.
- Error response không tiết lộ stack trace, query, đường dẫn hoặc secret.
- Source map, comment, build configuration và file debug được kiểm soát.
- API schema và tài liệu được phân phối đúng audience.
- robots.txt và sitemap không bị dùng như cơ chế access control.
- DNS, certificate SAN và subdomain được quản lý có owner.
- Tài liệu, ảnh và file tải xuống được kiểm tra metadata trước công bố.
- Cloud object, package và artifact không lộ thông tin nội bộ ngoài mục đích.
- Header bảo mật và metadata cần cho người dùng vẫn hoạt động đúng.
- Pipeline có kiểm tra trước phát hành và xác minh sau phát hành.
- Có baseline, owner, exception và quy trình xử lý khi metadata nhạy cảm bị lộ.

Nếu không biết một trường metadata xuất hiện từ đâu, ai sở hữu nó hoặc vì sao cần công khai, cần đưa nó vào inventory và làm rõ trước khi tiếp tục phát hành.

## Thuật ngữ cần nhớ

- **Public metadata:** thông tin mô tả tài nguyên hoặc hệ thống có thể quan sát từ bên ngoài.
- **Banner:** thông tin server hoặc ứng dụng tự công bố trong response.
- **Source map:** tệp ánh xạ mã JavaScript/CSS đã build về source ban đầu.
- **Stack trace:** chuỗi lời gọi hàm được ghi khi xảy ra lỗi.
- **Certificate Transparency:** hệ thống log chứng thư TLS được cấp để hỗ trợ giám sát việc cấp chứng thư.
- **SAN:** Subject Alternative Name trong certificate, chứa tên hoặc danh tính được chứng thư xác nhận.
- **Directory listing:** chức năng liệt kê nội dung thư mục qua HTTP.
- **Artifact:** sản phẩm build như package, container image hoặc release archive.
- **SBOM:** danh mục thành phần phần mềm trong một sản phẩm.
- **Provenance:** bằng chứng về nguồn gốc và quy trình tạo artifact.
- **Redaction:** loại bỏ hoặc che thông tin nhạy cảm khỏi nội dung được hiển thị.
- **Baseline:** trạng thái chuẩn đã được duyệt dùng để so sánh thay đổi.
- **Release gate:** bước kiểm tra bắt buộc trước khi phát hành.
- **Dangling DNS record:** record còn tồn tại nhưng đích tham chiếu không còn được kiểm soát.
- **Crypto/credential rotation:** thay khóa hoặc credential theo lịch hoặc khi có sự kiện bảo mật.

