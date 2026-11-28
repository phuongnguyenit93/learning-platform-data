# Public object storage

Public object storage (kho lưu trữ đối tượng công khai) là dịch vụ lưu trữ file và dữ liệu dưới dạng object, trong đó một phần hoặc toàn bộ object có thể được truy cập từ Internet mà không cần danh tính nội bộ. Các nền tảng cloud thường tổ chức dữ liệu theo bucket hoặc container; mỗi object có nội dung, key, metadata và các thuộc tính truy cập. Ví dụ phổ biến gồm object storage dùng cho ảnh, tài liệu tải xuống, bản build frontend, log xuất bản, bản sao lưu hoặc nội dung website tĩnh.

Trong file và resource attack surface, public object storage là một điểm phơi lộ dữ liệu đáng chú ý vì chỉ một thay đổi policy, ACL, cấu hình website hoặc quyền CDN cũng có thể khiến dữ liệu nội bộ trở thành tài nguyên công khai. Tác động không chỉ là đọc file. Nếu cho phép ghi hoặc xóa công khai, attacker có thể thay nội dung, lưu file độc hại, phá hoại dữ liệu hoặc sử dụng dung lượng của tổ chức.

Không phải mọi object storage đều cần private. Một số tài nguyên được thiết kế để công khai như ảnh sản phẩm, tài liệu hướng dẫn hoặc asset của website. Điều quan trọng là xác định rõ object nào được công khai, vì mục đích nào, ai phê duyệt, đường truy cập nào được dùng và cách thu hồi khi không còn cần thiết.

## 1. Mô hình object storage và các thành phần

Object storage lưu dữ liệu theo object thay vì cung cấp filesystem truyền thống. Một object thường gồm nội dung, key định danh, metadata và các thuộc tính liên quan tới phiên bản hoặc quyền truy cập.

Các thành phần thường gặp:

| Thành phần | Vai trò | Câu hỏi bảo mật |
|---|---|---|
| Account hoặc project | Ranh giới quản trị cloud | Ai có quyền quản lý tài nguyên và billing? |
| Bucket hoặc container | Vùng chứa object | Có được cấu hình public access không? |
| Object hoặc blob | Đơn vị dữ liệu được lưu | Nội dung có nhạy cảm hoặc có owner không? |
| Object key | Tên định danh trong bucket | Có để lộ thông tin cá nhân, ID nội bộ hoặc cấu trúc hệ thống không? |
| Bucket/container policy | Quy tắc truy cập ở cấp vùng chứa | Principal nào được đọc, ghi, liệt kê hoặc xóa? |
| ACL | Quyền gắn với bucket hoặc object tùy nền tảng | Có quyền cũ hoặc quyền riêng lẻ vượt policy không? |
| Identity và role | Danh tính ứng dụng hoặc người vận hành | Quyền có đúng phạm vi và thời hạn không? |
| Access point hoặc endpoint | Đường truy cập object | Endpoint nào public, private hoặc chỉ nội bộ? |
| CDN hoặc website hosting | Phân phối nội dung tới người dùng | Origin có bị truy cập vòng qua CDN không? |
| Encryption key | Khóa bảo vệ dữ liệu lưu trữ | Ai có thể dùng, xoay vòng hoặc thu hồi khóa? |
| Audit và access log | Ghi nhận hoạt động | Có thể xác định ai đã truy cập hoặc thay đổi policy không? |

Tên bucket hoặc container không phải ranh giới bảo mật duy nhất. Một object có thể được công khai qua policy cấp bucket, ACL riêng, access point, website endpoint, CDN origin hoặc một ứng dụng proxy. Inventory cần mô tả toàn bộ đường truy cập.

## 2. Public access có nghĩa là gì?

Một object được xem là public khi người dùng không có danh tính được tổ chức cấp vẫn có thể truy cập nó qua một endpoint công khai. Cần phân biệt các mức quyền:

- **Public read:** người dùng Internet có thể đọc object.
- **Public list:** người dùng có thể liệt kê object hoặc key trong bucket/container.
- **Public write hoặc upload:** người dùng có thể tạo hoặc ghi object.
- **Public overwrite:** người dùng có thể thay thế nội dung object hiện có.
- **Public delete:** người dùng có thể xóa object.
- **Public configuration change:** người dùng có thể thay đổi policy, ACL hoặc cấu hình liên quan.

Public read không đồng nghĩa public list. Một object có thể đọc được khi biết URL nhưng bucket không cho phép liệt kê nội dung. Ngược lại, nếu cho phép list, tên object và cấu trúc key có thể tiết lộ thông tin về hệ thống, khách hàng, dự án hoặc dữ liệu chưa được dự định công khai.

Public write và delete thường có rủi ro cao hơn nhiều so với public read. Cần đánh giá riêng quyền đọc, liệt kê, ghi, ghi đè, xóa và thay đổi cấu hình thay vì dùng một nhãn chung là public.

Một tài nguyên có thể không public ở bucket policy nhưng vẫn được chia sẻ qua signed URL, CDN hoặc ứng dụng trung gian. Vì vậy, đánh giá public exposure cần nhìn từ góc độ đường truy cập cuối cùng, không chỉ đọc một cấu hình riêng lẻ.

## 3. Khi nào public object storage là hợp lệ?

Public object storage có thể là lựa chọn phù hợp khi nội dung được thiết kế để phát hành rộng rãi và không chứa dữ liệu nhạy cảm. Ví dụ:

- Ảnh, biểu tượng và file tĩnh của website công khai.
- Tài liệu hướng dẫn hoặc báo cáo đã được phê duyệt phát hành.
- Tệp cài đặt hoặc artifact được phân phối công khai.
- Nội dung media công khai được phục vụ qua CDN.
- Dữ liệu mở đã được kiểm tra và cấp phép công bố.

Trước khi công khai, cần xác định:

- Owner nội dung và người phê duyệt phát hành.
- Phân loại dữ liệu và quyền sở hữu trí tuệ.
- Tập object chính xác được công khai.
- Có metadata, version, tên file hoặc nội dung nhúng nào cần loại bỏ không.
- Có yêu cầu về thời gian phát hành, cache, gỡ bỏ hoặc retention không.
- Có cơ chế xác minh rằng chỉ object đã duyệt mới được đưa vào vùng public không.

Không nên công khai toàn bộ bucket chỉ vì một vài object cần truy cập công khai. Tách bucket hoặc container public khỏi vùng private thường giúp giảm nguy cơ một file nội bộ vô tình thừa hưởng quyền đọc công khai.

## 4. Các nguyên nhân làm lộ object storage

Public exposure thường xuất hiện do kết hợp giữa quyền truy cập, cấu hình hạ tầng và quy trình phát hành.

Các nguyên nhân phổ biến:

- Policy cấp quyền đọc cho mọi principal hoặc anonymous user.
- ACL của bucket hoặc object còn quyền public từ cấu hình cũ.
- Tính năng chặn public access bị tắt hoặc không được áp dụng ở cấp account/project.
- Container anonymous access được bật để phục vụ một ứng dụng.
- Website hosting công khai cả prefix chứa file không dự định phát hành.
- CDN origin được cấu hình rộng và cho phép truy cập trực tiếp ngoài CDN.
- Signed URL có thời hạn quá dài hoặc được chia sẻ ngoài đối tượng dự kiến.
- Pipeline triển khai đồng bộ nhầm file cấu hình, backup hoặc source map.
- Vai trò CI/CD có quyền thay đổi policy và bị cấp quá rộng.
- Dữ liệu nhạy cảm được tải lên bucket public do nhầm môi trường.
- Quy trình dọn dẹp không thu hồi quyền hoặc URL sau khi chiến dịch kết thúc.

Cần rà soát cả cấu hình hiện tại lẫn lịch sử thay đổi. Một bucket có thể đã public trong thời gian ngắn rồi được khóa lại; việc không còn public hiện tại không chứng minh dữ liệu chưa từng bị truy cập.

## 5. Bucket policy, container policy và ACL

Các nền tảng object storage thường hỗ trợ policy ở nhiều cấp. Policy có thể gắn với bucket/container, identity, access point hoặc object. ACL là cơ chế quyền riêng lẻ tồn tại trên một số nền tảng hoặc cấu hình tương thích cũ.

Khi rà soát, cần xác định:

- Principal nào được phép truy cập.
- Action nào được cho phép: read, list, write, delete, tag hoặc thay đổi policy.
- Resource nào chịu ảnh hưởng: toàn bucket, một prefix hay một object.
- Điều kiện truy cập có giới hạn theo TLS, network, organization, identity hoặc thời gian không.
- Có policy khác ghi đè, bổ sung hoặc tạo quyền rộng hơn không.
- ACL có còn hiệu lực và có tương tác với policy hiện đại ra sao.
- Có quyền cross-account hoặc cross-project ngoài dự kiến không.

Nên ưu tiên một mô hình policy thống nhất, dễ audit và ít phụ thuộc ACL riêng lẻ. Nếu nền tảng hỗ trợ chặn public access ở cấp account hoặc project, hãy cân nhắc bật làm lớp bảo vệ mặc định, sau đó chỉ mở public cho các trường hợp đã được phê duyệt qua cơ chế riêng.

Không nên chỉ tìm chuỗi ký tự public trong policy rồi kết luận. Cần đánh giá ngữ nghĩa policy, principal, action, resource, condition, quyền kế thừa và cách nền tảng giải quyết xung đột allow/deny.

## 6. Nguyên tắc least privilege cho object storage

Quyền truy cập cần giới hạn theo tác vụ và phạm vi dữ liệu. Một ứng dụng chỉ cần tải ảnh lên một prefix không nên có quyền đọc, xóa hoặc thay đổi policy toàn bucket.

Các nguyên tắc:

- Tách quyền đọc, ghi, xóa, liệt kê và quản trị.
- Giới hạn resource theo bucket và prefix cần thiết.
- Dùng role hoặc workload identity thay vì credential tĩnh khi nền tảng hỗ trợ.
- Tách quyền của ứng dụng runtime khỏi quyền triển khai và quản trị.
- Không cấp quyền sửa bucket policy cho tài khoản chỉ cần upload object.
- Dùng điều kiện theo môi trường, network hoặc encryption khi phù hợp.
- Rà soát quyền cross-account và quyền của nhà cung cấp.
- Thu hồi identity và credential không còn sử dụng.
- Kiểm tra quyền thực tế bằng policy analyzer hoặc công cụ tương đương của nền tảng.

Prefix giống thư mục về mặt hiển thị nhưng thường chỉ là phần của object key. Không giả định prefix tự tạo ranh giới bảo mật nếu policy không giới hạn đúng resource ARN hoặc phạm vi tương ứng.

## 7. Signed URL và chia sẻ có thời hạn

Signed URL (URL ký số) là đường dẫn chứa chữ ký hoặc thông tin xác thực tạm thời, cho phép người có URL thực hiện một thao tác cụ thể trên object mà không cần đăng nhập vào hệ thống chính. Nó thường được dùng để tải file hoặc upload trực tiếp.

Signed URL là bearer capability: ai có URL còn hiệu lực có thể sử dụng nó trong phạm vi được cấp. Vì vậy, URL cần được bảo vệ như credential.

Thiết kế an toàn:

- Thời hạn ngắn, phù hợp với nhu cầu thực tế.
- Chỉ cho phép một object hoặc phạm vi tối thiểu.
- Giới hạn method, chẳng hạn chỉ GET để tải hoặc PUT để upload.
- Ràng buộc content type, kích thước hoặc checksum khi nền tảng hỗ trợ.
- Không ghi URL đầy đủ vào log, analytics, ticket hoặc chat.
- Không đặt signed URL trong trang công khai hoặc referrer có thể bị chuyển tiếp.
- Có quy trình thu hồi hoặc vô hiệu hóa quyền khi nghi ngờ bị lộ.
- Tránh tạo URL có thời hạn dài cho dữ liệu nhạy cảm.
- Không dùng URL upload để cho phép ghi đè object quan trọng nếu không cần.

Signed URL không làm object trở thành public vĩnh viễn, nhưng việc chia sẻ URL ra ngoài có thể mở quyền truy cập trong thời hạn của nó. Cần kiểm kê số lượng URL đang hoạt động nếu nền tảng hỗ trợ, và quản lý việc cấp phát như một hoạt động cấp quyền.

## 8. Public website, CDN và origin access

Object storage thường được dùng làm origin cho website tĩnh hoặc CDN. Trong kiến trúc này, cần xác định liệu object được public trực tiếp hay chỉ được CDN truy cập bằng một identity hoặc cơ chế origin access.

Một mô hình thường an toàn hơn là:

1. Bucket/container giữ nội dung private.
2. CDN dùng origin access identity hoặc cơ chế service-to-service tương đương.
3. Chỉ CDN được phép đọc object cần phân phối.
4. Người dùng Internet truy cập qua domain CDN.
5. Origin không cho phép truy cập trực tiếp từ Internet ngoài thiết kế.
6. Cache policy và invalidation được quản lý theo quy trình phát hành.

Nếu nội dung thực sự công khai và truy cập trực tiếp là một yêu cầu, có thể cho phép public read ở phạm vi object hoặc prefix đã duyệt. Dù vậy, không nên mở public list hoặc write nếu không có nhu cầu rõ ràng.

Cần rà soát cả hostname CDN, origin endpoint, alternate domain, website endpoint và cấu hình redirect. Chỉ khóa đường CDN mà để origin truy cập công khai vẫn có thể bỏ qua WAF, rate limit hoặc các kiểm soát tại edge.

## 9. Dữ liệu nhạy cảm và metadata của object

Không chỉ nội dung file mới có thể làm lộ thông tin. Object key và metadata có thể tiết lộ tên khách hàng, mã dự án, cấu trúc tổ chức, loại dữ liệu hoặc trạng thái nghiệp vụ.

Các loại dữ liệu cần chú ý:

- Thông tin cá nhân, hồ sơ khách hàng và tài liệu nhân sự.
- Hợp đồng, báo cáo tài chính và tài liệu nội bộ.
- Backup database, snapshot, dump và file export.
- Log chứa token, địa chỉ email, session ID hoặc thông tin định danh.
- Source code, source map, cấu hình và file build.
- Private key, certificate private material, secret hoặc file credential.
- Tệp tạm, bản nháp và tài liệu chưa được phê duyệt.
- Metadata như tag, custom header, object key và version label.

Trước khi phát hành, cần phân loại dữ liệu, quét secret và dữ liệu nhạy cảm, loại bỏ metadata không cần thiết và xác nhận owner. Không coi việc đổi tên file hoặc dùng object key khó đoán là biện pháp kiểm soát truy cập.

## 10. Upload vào vùng public và kiểm soát nội dung

Cho phép upload trực tiếp vào bucket public có thể tạo rủi ro lưu trữ nội dung độc hại, giả mạo hoặc vi phạm chính sách. Nếu nội dung được phục vụ từ cùng origin với ứng dụng, rủi ro có thể tăng do browser diễn giải file theo MIME type hoặc nội dung.

Một luồng upload an toàn nên:

- Nhận file vào vùng quarantine/private trước.
- Xác minh danh tính và quyền upload.
- Kiểm tra kích thước, loại file, magic bytes và nội dung theo nhu cầu.
- Quét malware hoặc nội dung độc hại theo chính sách.
- Tạo tên object do server kiểm soát, tránh ghi đè object khác.
- Chuẩn hóa Content-Type và Content-Disposition.
- Không thực thi hoặc render nội dung chưa được xác minh trong origin tin cậy.
- Chỉ chuyển object sang vùng public sau khi được duyệt.
- Lưu audit event và owner cho nội dung được phát hành.

Nếu cần phục vụ file do người dùng tải lên, cân nhắc domain riêng biệt cho nội dung không tin cậy, download attachment và header bảo vệ phù hợp. Không dựa vào phần mở rộng file hoặc Content-Type do client khai báo.

## 11. Encryption và quản lý khóa

Encryption at rest giúp bảo vệ dữ liệu khi lưu trữ, nhưng không ngăn người dùng được cấp quyền hoặc anonymous principal đọc object qua endpoint công khai. Nếu object được public read, mã hóa phía server thường được dịch vụ giải mã trước khi trả nội dung cho caller.

Cần phân biệt:

- **Encryption at rest:** bảo vệ dữ liệu trên hạ tầng lưu trữ.
- **Encryption in transit:** bảo vệ kết nối giữa client, CDN, service và object storage bằng TLS.
- **Client-side encryption:** dữ liệu được mã hóa trước khi upload; chỉ bên có khóa phù hợp mới giải mã được.

Quản lý khóa cần có owner, quyền sử dụng, rotation, backup, audit và quy trình thu hồi. Với dữ liệu nhạy cảm, cần đánh giá liệu encryption phía client hoặc mô hình envelope encryption có phù hợp không.

Không dùng encryption at rest như lý do để cho phép public access. Kiểm soát truy cập và mã hóa giải quyết các rủi ro khác nhau, cần được triển khai đồng thời.

## 12. Versioning, delete protection và lifecycle

Versioning có thể giữ nhiều phiên bản của object và hỗ trợ phục hồi khi bị ghi đè hoặc xóa. Tuy nhiên, versioning không ngăn public access; một object version cũ có thể chứa dữ liệu đã bị xóa khỏi phiên bản hiện tại nhưng vẫn có thể truy cập nếu quyền cho phép.

Cần xem xét:

- Versioning có bật cho bucket quan trọng không?
- Ai được đọc hoặc xóa phiên bản cũ?
- Có MFA delete, retention lock hoặc object lock phù hợp không?
- Lifecycle rule có xóa phiên bản cũ theo đúng chính sách không?
- Replication có sao chép cả policy hoặc metadata không?
- Object đã bị gỡ public có còn được phân phối từ CDN cache không?
- Backup và archive có cùng mức bảo vệ như dữ liệu gốc không?

Delete protection và immutable retention có thể giúp chống phá hoại hoặc ransomware, nhưng cần thiết kế theo nghĩa vụ lưu trữ và quyền xóa dữ liệu. Một bản sao lưu cũng có thể chứa dữ liệu nhạy cảm và không nên được công khai.

## 13. Phát hiện public exposure và kiểm kê định kỳ

Phát hiện cần kết hợp cấu hình control plane với kiểm tra khả năng truy cập từ góc nhìn bên ngoài. Chỉ nhìn policy có thể bỏ sót signed URL, CDN, website endpoint hoặc quyền được cấp qua một access point khác.

Nguồn dữ liệu nên kết hợp:

- Cloud asset inventory và resource graph.
- Bucket/container policy và ACL export.
- Public access block hoặc anonymous access settings.
- IAM role, service account và cross-account grant.
- Access log, audit log và data event.
- CDN distribution, origin configuration và website hosting.
- Signed URL hoặc cơ chế share link nếu có inventory.
- Data classification, DLP và secret scanning.
- Service catalog và owner registry.

Một hồ sơ inventory nên có:

| Trường | Ý nghĩa |
|---|---|
| Resource ID | Định danh bucket/container và account/project |
| Owner | Nhóm chịu trách nhiệm và người phê duyệt |
| Environment | Production, staging, development hoặc archive |
| Data classification | Public, internal, confidential hoặc restricted |
| Public access mode | Private, object public, prefix public, bucket public hoặc signed access |
| Permissions | Read, list, write, overwrite, delete và policy admin |
| Access paths | Direct endpoint, website, CDN, access point hoặc signed URL |
| Policy evidence | Policy, ACL, block setting và thời điểm thu thập |
| Last reviewed | Thời điểm xác minh gần nhất |
| Exposure status | Expected, unexpected, unknown hoặc remediating |
| Remediation owner | Người hoặc nhóm chịu trách nhiệm xử lý |

Nên phát hiện cả tài nguyên mới, policy drift và quyền public xuất hiện ngoài quy trình. Mỗi lần thay đổi policy nên có change record, người phê duyệt và lý do.

## 14. Phản ứng khi phát hiện bucket hoặc object bị lộ

Khi phát hiện dữ liệu có thể bị public ngoài dự kiến, cần xử lý nhanh nhưng vẫn giữ bằng chứng và xác định phạm vi ảnh hưởng.

Một quy trình tham khảo:

1. **Xác nhận:** xác định resource ID, account, endpoint, object/prefix và quyền đang mở.
2. **Đánh giá dữ liệu:** xác định loại dữ liệu, độ nhạy cảm, owner và thời gian có thể bị phơi lộ.
3. **Khoanh vùng:** chặn public access hoặc thu hẹp policy theo quy trình ứng phó đã phê duyệt.
4. **Bảo toàn bằng chứng:** lưu policy, ACL, audit log, access log và thời điểm thay đổi.
5. **Kiểm tra truy cập:** tìm request anonymous hoặc bất thường, download volume và nguồn truy cập nếu log có sẵn.
6. **Rà soát đường phụ:** CDN cache, website endpoint, signed URL, replica và bản sao.
7. **Xoay vòng credential:** nếu file chứa secret, token hoặc key, thu hồi và thay thế credential liên quan.
8. **Khôi phục dịch vụ:** xác nhận người dùng hợp lệ vẫn truy cập được qua đường đã duyệt.
9. **Thông báo và xử lý dữ liệu:** thực hiện theo quy trình incident, privacy và nghĩa vụ liên quan.
10. **Phòng ngừa tái diễn:** sửa pipeline, policy baseline, guardrail và cảnh báo drift.

Không nên chỉ xóa object bị lộ mà bỏ qua bản sao, version cũ, CDN cache hoặc signed URL đang còn hiệu lực. Cũng không nên xóa log trước khi hoàn tất việc bảo toàn bằng chứng.

## 15. Logging, giám sát và cảnh báo

Audit log cần ghi thay đổi policy, ACL, public access setting, lifecycle, encryption, replication và quyền identity. Data access log giúp xác định object nào đã được đọc hoặc ghi, nhưng có thể phát sinh chi phí và khối lượng dữ liệu lớn.

Các sự kiện cần theo dõi:

- Bucket/container chuyển từ private sang public.
- Public access block bị tắt hoặc thay đổi.
- ACL hoặc policy cấp quyền anonymous.
- Quyền list, write, overwrite hoặc delete được mở.
- Thay đổi origin hoặc CDN distribution.
- Tạo signed URL với thời hạn hoặc phạm vi bất thường.
- Upload file vào prefix public từ identity không thường lệ.
- Download volume tăng đột biến hoặc truy cập hàng loạt object.
- Tạo bucket mới không có owner hoặc data classification.
- Thay đổi encryption key, versioning hoặc retention lock.

Log không nên chứa signed URL đầy đủ, secret, nội dung object hoặc credential. Dùng resource ID, principal, action, source, timestamp và request ID để điều tra. Đặt cảnh báo cho thay đổi cấu hình có tác động cao và xác định nhóm tiếp nhận.

## 16. Ví dụ: website cần công khai ảnh sản phẩm

Một website cần công khai ảnh sản phẩm từ object storage. Bucket ban đầu chứa cả ảnh đã duyệt, bản nháp, hợp đồng nhà cung cấp và file export nội bộ. Nhóm phát triển mở public read toàn bucket để frontend tải ảnh.

Cách thiết kế lại:

1. Tách nội dung đã duyệt sang bucket hoặc prefix public riêng.
2. Giữ bucket nguồn và file làm việc ở chế độ private.
3. Pipeline chỉ sao chép object đã qua review và scan vào vùng public.
4. Public access chỉ áp dụng cho object hoặc prefix cần phân phối; không mở public list nếu không cần.
5. Dùng CDN với origin access nếu cần cache và bảo vệ origin.
6. Không cho frontend ghi trực tiếp vào vùng public.
7. Dùng signed upload tới vùng quarantine nếu có chức năng người dùng tải file.
8. Gắn owner, data classification và release metadata cho mỗi lần publish.
9. Kiểm thử anonymous access và xác nhận object nội bộ không đọc được.
10. Thiết lập cảnh báo khi policy hoặc ACL thay đổi.

Cách tổ chức này giúp nội dung công khai được phân phối mà không buộc toàn bộ dữ liệu làm việc phải chịu cùng một mức exposure.

## 17. Chỉ số theo dõi public object storage

Có thể sử dụng các chỉ số sau:

- **Số bucket/container public:** phân loại theo mục đích và data classification.
- **Tỷ lệ public resource có owner:** phản ánh khả năng chịu trách nhiệm.
- **Tỷ lệ public resource được phê duyệt:** phân biệt exposure dự kiến và ngoài dự kiến.
- **Số resource cho phép public list/write/delete:** theo dõi quyền có tác động cao.
- **Tỷ lệ bật public access block mặc định:** theo account/project phù hợp.
- **Số policy drift:** thay đổi public access ngoài baseline.
- **Thời gian phát hiện và khoanh vùng exposure:** từ thay đổi tới cảnh báo và xử lý.
- **Tỷ lệ object public đã được phân loại dữ liệu:** giúp tránh phát hành nhầm.
- **Số signed URL quá hạn policy:** thời hạn hoặc scope không phù hợp.
- **Tỷ lệ origin chỉ truy cập qua CDN:** nếu kiến trúc yêu cầu CDN là đường duy nhất.
- **Tỷ lệ finding tái diễn:** đo hiệu quả của guardrail và pipeline.

Không nên đặt mục tiêu bằng không cho mọi public object nếu tổ chức có website hoặc dữ liệu mở hợp lệ. Mục tiêu nên là mọi public access đều có mục đích, owner, phạm vi tối thiểu và bằng chứng phê duyệt.

## 18. Sai lầm thường gặp

- **Mở public toàn bucket để phục vụ vài file:** tăng phạm vi dữ liệu có thể bị lộ.
- **Nhầm public read với public list:** bỏ qua khả năng lộ tên object và cấu trúc key.
- **Chỉ kiểm tra bucket policy:** bỏ sót ACL, signed URL, CDN hoặc access point.
- **Tin tên object khó đoán:** URL khó đoán không phải kiểm soát truy cập.
- **Coi signed URL là private tuyệt đối:** ai có URL còn hiệu lực có thể dùng quyền được cấp.
- **Dùng encryption at rest thay cho access control:** dữ liệu public vẫn có thể được dịch vụ trả ra.
- **Cho upload trực tiếp vào vùng public:** có thể phát hành file độc hại hoặc dữ liệu chưa duyệt.
- **Quên CDN cache và object version:** dữ liệu có thể tiếp tục được phân phối sau khi đổi policy.
- **Cấp quyền quản trị bucket cho ứng dụng runtime:** làm tăng tác động khi credential bị lộ.
- **Không kiểm tra cross-account access:** tài nguyên có thể được chia sẻ ngoài tổ chức.
- **Không lưu audit log:** khó xác định thời gian và phạm vi exposure.
- **Không có owner hoặc quy trình sunset:** object public tồn tại lâu hơn mục đích ban đầu.

## 19. Checklist thực hành

Khi thiết kế hoặc rà soát public object storage, hãy kiểm tra:

- [ ] Mọi bucket/container có owner, account/project, environment và data classification chưa?
- [ ] Mục đích public access và danh sách object/prefix được phê duyệt đã rõ chưa?
- [ ] Public read, list, write, overwrite, delete và policy admin được đánh giá riêng chưa?
- [ ] Bucket/container policy, ACL, access point và quyền cross-account đã được rà soát chưa?
- [ ] Public access block hoặc anonymous access guardrail có được bật mặc định không?
- [ ] Identity runtime, CI/CD và quản trị có quyền tối thiểu không?
- [ ] Signed URL có thời hạn, object, method và phạm vi phù hợp không?
- [ ] CDN origin có bị truy cập vòng qua CDN ngoài thiết kế không?
- [ ] Object key, metadata và nội dung có chứa thông tin nhạy cảm hoặc secret không?
- [ ] Upload có đi qua quarantine, validation và scan trước khi public không?
- [ ] Content-Type, Content-Disposition và domain phân phối file có phù hợp không?
- [ ] Encryption, key management, versioning, retention và delete protection đáp ứng yêu cầu không?
- [ ] Có log cho policy change và data access quan trọng không?
- [ ] Có cảnh báo cho public access drift, anonymous write và download bất thường không?
- [ ] Khi xử lý exposure đã kiểm tra CDN cache, signed URL, replica và version cũ chưa?
- [ ] Có test anonymous access từ bên ngoài cho cả object được phép và object phải private không?
- [ ] Quy trình gỡ public, thu hồi link và cập nhật inventory có owner rõ ràng không?

Public object storage là một phần quan trọng của file và resource attack surface vì cấu hình quyền có thể làm dữ liệu sẵn sàng cho toàn Internet hoặc cho phép thay đổi nội dung được phân phối. Khi tách vùng public và private, giới hạn policy theo object/prefix, quản lý signed URL, bảo vệ origin/CDN, phân loại dữ liệu và giám sát thay đổi, tổ chức có thể công khai đúng nội dung cần thiết mà vẫn kiểm soát được phạm vi và tác động của exposure.
