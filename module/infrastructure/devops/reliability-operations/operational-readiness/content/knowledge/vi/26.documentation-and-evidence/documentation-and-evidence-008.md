# Bảo vệ dữ liệu nhạy cảm trong hồ sơ đánh giá

Hồ sơ đánh giá mức sẵn sàng vận hành thường chứa nhiều bằng chứng có giá trị: ảnh chụp dashboard, log, trace, cấu hình, sơ đồ kiến trúc, kết quả kiểm thử khôi phục, danh sách quyền, biên bản diễn tập và quyết định của Operational Readiness Review (ORR). Những bằng chứng này giúp người đánh giá xác nhận dịch vụ có thể được vận hành an toàn. Tuy nhiên, chúng cũng có thể chứa thông tin nhạy cảm như email, định danh khách hàng, dữ liệu giao dịch, token, API key, hostname nội bộ, địa chỉ IP quản trị, cấu trúc mạng, lỗ hổng chưa khắc phục hoặc thông tin về quyền truy cập.

Nếu hồ sơ được lưu ở nơi quá rộng, chia sẻ qua link không kiểm soát hoặc giữ lâu hơn nhu cầu, chính quá trình chứng minh readiness có thể tạo ra rủi ro bảo mật và quyền riêng tư. Một ảnh dashboard tưởng như vô hại có thể để lộ tên tenant; một log đính kèm có thể chứa bearer token; một runbook có thể vô tình ghi lại lệnh truy cập production; một bản export dữ liệu có thể tồn tại trong thư mục tải xuống sau khi ORR kết thúc.

Bảo vệ dữ liệu nhạy cảm trong hồ sơ đánh giá là việc xác định dữ liệu nào thực sự cần thiết, giảm thiểu hoặc che thông tin không cần thiết, lưu bằng chứng trong nơi được phê duyệt, giới hạn người truy cập, kiểm soát chia sẻ và lưu giữ theo thời hạn. Mục tiêu là giữ đủ bằng chứng để người đánh giá kiểm tra kết luận, đồng thời tránh tạo thêm bản sao dữ liệu hoặc tiết lộ thông tin vượt quá mục đích đánh giá.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, hồ sơ và bằng chứng là cơ sở để quyết định triển khai, bàn giao và ứng phó sự cố. Module học đánh giá mức sẵn sàng vận hành từ ownership, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và xử lý sự cố. Vì vậy, việc bảo vệ evidence phải được tích hợp vào cách chuẩn bị ORR, thu thập telemetry, ghi incident, thực hiện recovery drill và bàn giao dịch vụ. Một hồ sơ tốt cần vừa có thể kiểm chứng vừa có thể truy cập an toàn theo đúng vai trò.

## 1. Nhận diện dữ liệu nhạy cảm trong hồ sơ đánh giá

### 1.1. Dữ liệu có thể xuất hiện trong evidence

Hồ sơ đánh giá không chỉ có tài liệu viết. Dữ liệu nhạy cảm có thể nằm trong nhiều loại tệp và định dạng:

| Loại evidence | Dữ liệu có thể lộ | Ví dụ cần kiểm tra |
|---|---|---|
| Logs | Email, user ID, token, session ID, request body | Dòng lỗi có header `Authorization` hoặc payload người dùng |
| Traces | URL, query parameter, tenant ID, database statement | Span attribute chứa thông tin định danh hoặc tham số bí mật |
| Metrics/dashboard | Tenant label, hostname, internal IP, quota | Screenshot hiển thị tên khách hàng hoặc resource nhạy cảm |
| Configuration | Secret reference, endpoint, certificate path, network rule | File cấu hình có giá trị secret trực tiếp hoặc quyền quá rộng |
| Access review | Username, group, role, privileged access | Danh sách người dùng và quyền production chi tiết |
| Recovery evidence | Backup location, database identifier, data sample | Export chứa bản ghi thật hoặc thông tin phục hồi nhạy cảm |
| Incident record | Timeline, customer impact, security finding | Ticket đính kèm raw logs hoặc thông tin chưa công bố |
| Architecture/runbook | Trust boundary, network topology, break-glass path | Sơ đồ lộ điểm quản trị hoặc đường truy cập nội bộ |
| Test report | Test account, fixture, request/response | Dữ liệu thử nghiệm sao chép từ production |
| Screenshots/video | Tab trình duyệt, notification, clipboard, terminal | Ảnh chụp lộ email, secret, ticket khác hoặc thông tin cá nhân |

Không chỉ kiểm tra phần nội dung chính. Tên file, metadata, comment, hidden sheet, log đính kèm, ảnh thu nhỏ và lịch sử phiên bản cũng có thể chứa thông tin nhạy cảm.

### 1.2. Phân loại theo mức độ nhạy cảm

Tổ chức cần dùng hệ thống phân loại dữ liệu hiện hành của mình. Nếu chưa có nhãn cụ thể cho hồ sơ ORR, có thể dùng mô hình tham khảo sau và ánh xạ sang policy nội bộ:

- **Public:** thông tin đã được phép công bố rộng rãi.
- **Internal:** thông tin vận hành nội bộ, chỉ chia sẻ trong phạm vi tổ chức.
- **Confidential:** thông tin khách hàng, nhân sự, kinh doanh hoặc kỹ thuật nhạy cảm cần giới hạn theo nhu cầu công việc.
- **Restricted:** secret, credential, dữ liệu cá nhân đặc biệt nhạy cảm, thông tin thanh toán hoặc evidence bảo mật có thể gây tác động nghiêm trọng nếu lộ.

Nhãn chính thức phải theo policy của tổ chức; ví dụ trên chỉ giúp nhận diện mức độ khi chuẩn bị hồ sơ. Nếu một tài liệu chứa nhiều loại dữ liệu, áp dụng mức bảo vệ phù hợp với phần nhạy cảm nhất hoặc tách nội dung thành các tài liệu có phạm vi truy cập khác nhau.

### 1.3. Phân biệt dữ liệu nhạy cảm và dữ liệu có thể liên kết

Một giá trị có thể không trực tiếp định danh cá nhân nhưng vẫn trở nên nhạy cảm khi kết hợp với dữ liệu khác. Ví dụ, một timestamp chính xác, tenant code và transaction amount có thể giúp suy ra khách hàng hoặc giao dịch cụ thể. Hostname nội bộ kết hợp với sơ đồ mạng có thể tiết lộ cấu trúc hạ tầng.

Đánh giá rủi ro cần xem xét khả năng liên kết (linkability), không chỉ tìm các trường như tên hoặc email. Khi không chắc một trường có thể định danh hoặc tiết lộ thông tin không, giảm độ chi tiết hoặc hỏi data owner/privacy/security owner theo quy trình.

### 1.4. Phân loại evidence trước khi thu thập

Trước khi export log, chụp dashboard hoặc đính kèm report, xác định:

- Mục đích đánh giá và câu hỏi cần chứng minh.
- Loại dữ liệu có thể xuất hiện.
- Nhãn phân loại và owner của dữ liệu.
- Người đánh giá cần truy cập tới mức chi tiết nào.
- Nơi lưu trữ và thời hạn giữ evidence.
- Có cần redaction, masking, aggregation hoặc pseudonymization không.

Việc phân loại trước giúp tránh thu thập cả tập dữ liệu production rồi mới tìm cách làm sạch.

## 2. Nguyên tắc tối thiểu hóa dữ liệu

### 2.1. Chỉ thu thập phần cần để chứng minh

Data minimization nghĩa là chỉ lấy dữ liệu đủ để trả lời câu hỏi đánh giá. Nếu cần chứng minh alert hoạt động, thường chỉ cần alert rule, timestamp, trạng thái firing/resolved và evidence notification đã nhận; không cần export toàn bộ log người dùng. Nếu cần chứng minh backup restore, có thể dùng restore report, checksum, record counts và kết quả invariant trên dữ liệu thử đã được phê duyệt thay vì đính kèm bản dump production.

Trước khi tạo evidence, hãy hỏi: “Người đánh giá cần thấy điều gì để xác minh kết luận?” Sau đó chọn dạng dữ liệu ít nhạy cảm nhất đáp ứng được yêu cầu.

### 2.2. Ưu tiên số liệu tổng hợp và dữ liệu thử

Khi phù hợp, dùng:

- Aggregated metrics thay cho raw event.
- Test tenant hoặc synthetic transaction thay cho customer record.
- Masked sample thay cho toàn bộ bảng.
- Screenshot đã crop/redact thay cho ảnh chụp toàn màn hình.
- Query result count/checksum thay cho row payload.
- Reference tới dashboard có kiểm soát thay cho file export.
- Kết quả kiểm thử và report đã được ký/xác nhận thay cho secret hoặc cấu hình đầy đủ.

Dữ liệu tổng hợp vẫn cần kiểm tra nếu nhóm nhỏ có thể bị nhận diện. Ví dụ, thống kê chỉ có một giao dịch ở một tenant trong một khoảng thời gian hẹp có thể tiết lộ hoạt động của tenant đó.

### 2.3. Không sao chép production data nếu không cần

Không dùng dữ liệu production làm fixture, ví dụ minh họa hoặc file đính kèm chỉ vì thuận tiện. Nếu test cần dữ liệu đại diện, dùng synthetic data hoặc bản sao đã được phê duyệt và xử lý theo quy trình masking. Xác định rõ dữ liệu có được phép rời khỏi môi trường production hay không.

Nếu cần giữ một mẫu production để điều tra, phải có mục đích, owner, quyền truy cập, nơi lưu, thời hạn và quy trình xóa rõ ràng. Không tạo thêm bản sao ngoài quy trình đã được phê duyệt.

### 2.4. Giữ khả năng kiểm chứng

Minimization không được làm mất thông tin cần để xác minh. Nếu che transaction ID, có thể thay bằng reference nhất quán như `TX-001` trong toàn bộ evidence set. Nếu làm mờ hostname, giữ mapping ở kho riêng có quyền hạn chế khi reviewer cần truy vết. Nếu aggregate dữ liệu, giữ query, time range, filter và nguồn để người đánh giá có thể tái hiện kết quả.

Hồ sơ nên giải thích phần nào đã được redacted và vì sao. Không thay đổi evidence theo cách làm sai lệch kết luận hoặc che giấu lỗi.

## 3. Redaction, masking và pseudonymization

### 3.1. Chọn kỹ thuật phù hợp

| Kỹ thuật | Cách hoạt động | Khi phù hợp | Lưu ý |
|---|---|---|---|
| Redaction | Loại bỏ hoặc che hẳn giá trị nhạy cảm khỏi bản chia sẻ | Screenshot, report, log excerpt gửi cho reviewer | Bản đã redacted không nên còn lớp ẩn chứa dữ liệu gốc |
| Masking | Hiển thị một phần hoặc thay bằng ký tự che | Hiển thị vài ký tự cuối của reference nếu policy cho phép | Một phần giá trị vẫn có thể nhận diện khi kết hợp dữ liệu khác |
| Pseudonymization | Thay định danh bằng mã thay thế có thể liên kết qua mapping riêng | Theo dõi cùng một entity qua nhiều evidence | Mapping phải lưu riêng và kiểm soát chặt |
| Anonymization | Biến đổi để không thể hợp lý tái nhận diện theo tiêu chuẩn áp dụng | Thống kê/chia sẻ rộng hơn khi đủ điều kiện | Khó bảo đảm tuyệt đối; cần đánh giá khả năng tái nhận diện |
| Aggregation | Gộp dữ liệu thành số liệu/tổng hợp | SLI, trend, error distribution | Nhóm nhỏ hoặc khoảng thời gian hẹp vẫn có thể lộ thông tin |

### 3.2. Redact secret và credential

Các giá trị sau không nên xuất hiện trong hồ sơ ORR thông thường:

- Password, API key, access token, refresh token và session cookie.
- Private key, recovery code, seed phrase và certificate secret.
- Connection string có username/password.
- Authorization header hoặc signed URL còn hiệu lực.
- Secret value từ environment variable, vault export hoặc CI/CD log.

Nếu phát hiện secret trong evidence, không chỉ che trên bản sao rồi bỏ qua bản gốc. Xử lý theo quy trình secret exposure: hạn chế truy cập, xác định secret còn hiệu lực hay không, rotate/revoke nếu cần, kiểm tra access log và lưu evidence đã làm sạch. Không sao chép secret sang ticket để hỏi người khác xử lý.

### 3.3. Redact log và trace

Khi trích log/trace:

1. Giới hạn time range và service/component.
2. Chọn đúng error/event cần chứng minh.
3. Loại bỏ header, cookie, query parameter hoặc payload không cần thiết.
4. Thay định danh bằng reference giả ổn định nếu cần nối nhiều sự kiện.
5. Giữ timestamp, severity, service/version và error category cần thiết.
6. Ghi truy vấn/bộ lọc và nguồn dữ liệu.
7. Kiểm tra lại bản export trước khi đính kèm.

Không dùng regex đơn giản làm bảo đảm duy nhất nếu log có nhiều định dạng hoặc dữ liệu lồng nhau. Dùng chức năng redaction đã được kiểm thử hoặc quy trình review thủ công phù hợp với độ nhạy cảm.

### 3.4. Redact screenshot, video và tài liệu văn phòng

Trước khi chia sẻ screenshot:

- Crop phần không liên quan như tab, bookmark, notification, email và cửa sổ khác.
- Che dữ liệu nhạy cảm bằng công cụ tạo ảnh phẳng (flatten) khi phù hợp.
- Kiểm tra ảnh đã export, không chỉ xem lớp annotation trong editor.
- Xóa metadata nếu policy yêu cầu.
- Xem lại thumbnail/preview và các trang khác trong cùng tài liệu.

Với PDF, spreadsheet hoặc presentation, kiểm tra hidden sheet/slide, speaker notes, comments, revision history, embedded objects và metadata. Một ô bị phủ màu trắng có thể vẫn giữ giá trị bên dưới; cần dùng thao tác xóa/redact thực sự và kiểm tra file đầu ra.

### 3.5. Pseudonymization và mapping

Nếu cần liên kết cùng một customer/transaction qua nhiều evidence, dùng mã giả ổn định được sinh theo quy trình được phê duyệt. Mapping giữa mã giả và định danh thật phải lưu riêng, có owner và quyền truy cập hạn chế. Không dùng hash đơn giản của email hoặc số điện thoại làm pseudonym nếu không có cơ chế bảo vệ phù hợp; giá trị dễ đoán có thể bị dò ngược.

Khi reviewer không cần tái nhận diện, không chia sẻ mapping. Nếu cần tái nhận diện để xử lý ngoại lệ, yêu cầu người có quyền thực hiện theo quy trình và ghi lại lý do.

### 3.6. Kiểm tra chất lượng redaction

Redaction chỉ đạt khi:

- Giá trị nhạy cảm không còn trong nội dung hiển thị hoặc lớp dữ liệu ẩn.
- Không thể khôi phục bằng copy/paste, search, layer toggle hoặc metadata thông thường.
- Các trường cần thiết cho kết luận vẫn còn.
- Bản đã xử lý được kiểm tra bởi người phù hợp với mức nhạy cảm.
- Có ghi nhận loại dữ liệu đã loại bỏ và phương pháp xử lý.

Với Restricted evidence, dùng quy trình review độc lập hoặc công cụ được tổ chức phê duyệt; không dựa vào một lượt nhìn bằng mắt.

## 4. Thu thập và tạo evidence an toàn

### 4.1. Xác định câu hỏi và evidence reference

Mỗi evidence nên gắn với một câu hỏi cụ thể, ví dụ:

- Alert có được gửi tới primary/secondary không?
- Runbook có được người trực khác thực hiện thành công không?
- Backup có restore được trong RTO và đạt RPO không?
- Quyền production có giới hạn theo role và được audit không?
- Journey completion có đạt mục tiêu sau failover không?

Ghi evidence ID, nguồn, thời điểm, người thu thập, phạm vi, phương pháp và kết luận được hỗ trợ. Tránh đính kèm file chỉ vì “có sẵn”.

### 4.2. Ưu tiên reference thay vì export

Nếu reviewer có quyền xem dashboard hoặc ticket nguồn, cung cấp link tới nguồn có access control và ghi time range/filter. Không tạo bản export mới nếu link đủ để kiểm tra. Nếu cần snapshot để bảo toàn trạng thái tại thời điểm ORR, lưu trong evidence repository có kiểm soát và ghi hash/version nếu phù hợp.

Link phải có quyền truy cập phù hợp, thời hạn và owner. Tránh link công khai hoặc link “anyone with the link” cho evidence nội bộ/nhạy cảm.

### 4.3. Thu thập theo nguyên tắc read-only

Ưu tiên truy vấn read-only và export đã được phê duyệt. Không sửa production để tạo bằng chứng, không tắt redaction và không dùng quyền admin nếu quyền đọc giới hạn đã đủ. Nếu cần chạy test transaction, dùng test account/tenant và xác định cleanup trước khi bắt đầu.

### 4.4. Bảo toàn nguồn gốc (provenance)

Evidence cần có khả năng trả lời:

- Ai tạo hoặc thu thập?
- Thu thập lúc nào, theo timezone nào?
- Từ hệ thống/URL/dashboard/query nào?
- Môi trường, region, service/version và time range nào?
- Có biến đổi, redaction hoặc aggregation không?
- Ai review và xác nhận?
- Bản gốc được lưu ở đâu và ai có quyền?

Với evidence quan trọng, có thể ghi hash/checksum của artifact để phát hiện thay đổi sau khi thu thập. Hash không chứng minh nội dung đúng, nhưng hỗ trợ xác minh file không bị thay đổi ngoài quy trình.

### 4.5. Không chỉnh sửa bằng chứng gốc

Giữ bản gốc ở nguồn được bảo vệ nếu policy yêu cầu. Tạo bản dẫn xuất đã redacted để chia sẻ. Ghi rõ bản nào là original, bản nào là sanitized copy và quan hệ giữa chúng. Không thay số liệu, xóa event bất lợi hoặc cắt ngữ cảnh khiến kết luận bị sai lệch.

Nếu cần sửa một báo cáo do sai sót, tạo version mới với lịch sử thay đổi và lý do; không âm thầm ghi đè bản đã được reviewer sử dụng.

## 5. Lưu trữ evidence và kiểm soát truy cập

### 5.1. Dùng kho lưu trữ được phê duyệt

Lưu hồ sơ trong hệ thống tài liệu/evidence repository được tổ chức phê duyệt, có authentication, authorization, encryption, audit và retention controls phù hợp. Không dùng personal drive, thư mục desktop, USB hoặc dịch vụ chia sẻ file cá nhân làm nơi lưu chính thức nếu chưa được cho phép.

Mỗi hồ sơ cần có owner, classification label, review scope và nơi lưu canonical. Tránh tạo nhiều bản sao ở chat, email, ticket và thư mục cá nhân.

### 5.2. Least privilege và need-to-know

Chỉ cấp quyền cho người cần thực hiện hoặc đánh giá nhiệm vụ. Tách quyền:

- Contributor: tạo hoặc tải evidence lên phạm vi được giao.
- Reviewer: đọc và ghi nhận kết quả đánh giá.
- Approver: xem bằng chứng cần thiết và chấp thuận quyết định.
- Evidence custodian: quản lý phân loại, retention, access và export.
- Administrator: quản trị nền tảng; quyền này cần giới hạn và audit.

Không mặc định mọi người trong dự án đều cần xem raw evidence. Reviewer có thể chỉ cần bản đã redacted hoặc dashboard link giới hạn theo service.

### 5.3. Access review

Trước ORR, xác nhận người tham gia có đúng quyền và không có người không còn liên quan. Sau khi review kết thúc, thu hồi quyền tạm, guest access và link chia sẻ không còn cần thiết. Với hồ sơ có nhiều vòng review, kiểm tra lại quyền khi thay đổi nhân sự hoặc scope.

### 5.4. Encryption và key management

Evidence nhạy cảm cần được bảo vệ khi truyền và khi lưu theo chuẩn của tổ chức. Quản lý key tách biệt với dữ liệu; giới hạn người có thể giải mã hoặc export. Backup của evidence repository cũng cần cùng mức bảo vệ, vì bản sao lưu có thể chứa dữ liệu đã được đánh dấu Restricted.

Không tự tạo cơ chế mã hóa riêng hoặc gửi file kèm password qua cùng kênh nếu tổ chức đã có giải pháp quản lý key/chia sẻ an toàn.

### 5.5. Tách vùng dữ liệu theo độ nhạy cảm

Nếu ORR có cả tài liệu Internal và Restricted, có thể lưu ở các vùng hoặc thư mục khác nhau với quyền khác nhau. Hồ sơ tổng hợp chỉ tham chiếu tới evidence nhạy cảm bằng ID/link có kiểm soát. Không nhúng nội dung Restricted vào tài liệu tổng hợp có phạm vi chia sẻ rộng hơn.

### 5.6. Audit truy cập và export

Khi nền tảng hỗ trợ, bật audit cho việc xem, tải, chia sẻ, thay đổi quyền và xóa evidence. Theo dõi hoạt động bất thường như tải hàng loạt, tạo public link hoặc truy cập từ tài khoản không thuộc review. Audit log cũng cần được bảo vệ khỏi chỉnh sửa trái phép.

## 6. Chia sẻ và chuyển giao evidence

### 6.1. Chia sẻ nội bộ

Trước khi chia sẻ, xác nhận người nhận, mục đích, classification, quyền và thời hạn. Ưu tiên link tới kho chính thức thay vì gửi file đính kèm. Nếu buộc phải gửi file, dùng kênh được phê duyệt, mã hóa theo policy và ghi người nhận.

Không gửi evidence nhạy cảm vào channel chat rộng, mailing list lớn hoặc ticket mà nhiều nhóm bên ngoài scope có thể xem. Không paste raw logs hoặc customer data vào nội dung chat để nhờ hỗ trợ.

### 6.2. Chia sẻ cho vendor hoặc bên thứ ba

Trước khi gửi evidence ra ngoài tổ chức:

- Xác định mục đích và phạm vi thông tin tối thiểu.
- Xác nhận hợp đồng, NDA, data processing terms hoặc cơ sở chia sẻ theo policy.
- Có approval từ data owner/security/privacy/legal khi cần.
- Redact customer identifiers, credentials, internal topology và dữ liệu không liên quan.
- Dùng portal/kênh truyền được phê duyệt, có access expiry.
- Ghi lại gói evidence, người nhận, thời điểm và mục đích.
- Xác nhận cách bên nhận lưu, dùng và xóa dữ liệu theo thỏa thuận.

Không mặc định provider support có quyền nhận toàn bộ log hoặc database sample. Gửi đúng phần cần để họ chẩn đoán và giữ reference cho phần evidence còn lại trong hệ thống nội bộ.

### 6.3. Link, expiry và quyền tải xuống

Nếu dùng link chia sẻ, giới hạn người nhận cụ thể, thời hạn, quyền download và khả năng forward. Tắt anonymous access nếu không được phép. Kiểm tra link sau khi phát hành và thu hồi khi review hoàn tất.

Một link hết hạn không bảo đảm file đã bị xóa khỏi thiết bị người nhận. Với dữ liệu nhạy cảm, cần policy về local copy, download và disposal.

### 6.4. Chuyển evidence qua môi trường khác

Nếu cần đưa evidence từ production sang staging, sandbox hoặc môi trường phân tích, xác định dữ liệu nào được phép chuyển, có cần masking và nơi lưu đích. Không copy production dump sang môi trường ít kiểm soát hơn. Ưu tiên synthetic dataset hoặc export đã được làm sạch.

### 6.5. Không dùng kênh không được phê duyệt

Tránh dùng email cá nhân, public paste site, personal cloud storage, messaging cá nhân hoặc công cụ upload không rõ quyền lưu trữ để chuyển evidence. Nếu nền tảng chính không khả dụng, dùng phương án dự phòng được policy chấp nhận và ghi nhận ngoại lệ.

## 7. Retention, versioning và xóa an toàn

### 7.1. Xác định retention theo mục đích

Thời hạn lưu evidence cần dựa trên policy, nghĩa vụ hợp đồng/pháp lý, yêu cầu audit và vòng đời dịch vụ. Không giữ vô thời hạn chỉ vì có thể hữu ích sau này. Cũng không tự xóa evidence khi còn incident, audit, legal hold hoặc yêu cầu điều tra.

Mỗi loại hồ sơ nên có:

- Owner chịu trách nhiệm retention.
- Ngày tạo và ngày review.
- Retention class hoặc policy reference.
- Ngày hết hạn dự kiến.
- Điều kiện legal hold/incident hold.
- Cách xóa bản chính, bản sao và bản export.

### 7.2. Versioning và change history

Hồ sơ ORR thường được cập nhật qua nhiều vòng. Dùng versioning để biết reviewer đã xem bản nào, thay đổi gì và ai thực hiện. Ghi rõ status, decision, open finding và evidence reference theo từng vòng.

Không ghi đè bằng chứng gốc đã được dùng cho quyết định nếu thay đổi làm mất khả năng truy vết. Tạo bản mới hoặc amendment và giữ lịch sử theo policy.

### 7.3. Xóa an toàn

Khi hết retention và không có hold, xóa theo cơ chế của kho lưu trữ và policy áp dụng. Xem xét:

- Bản chính và version history.
- File export/download và temporary workspace.
- Attachment trong ticket/chat/email.
- Backup và replica theo lịch purge.
- Link chia sẻ và guest access.
- Mapping pseudonymization và key liên quan.

Nếu không thể xóa ngay khỏi backup, ghi rõ thời gian purge theo policy và bảo đảm bản backup không được phục hồi cho mục đích sử dụng thông thường ngoài quy trình.

### 7.4. Legal hold và incident hold

Khi có yêu cầu bảo toàn evidence, áp dụng hold theo chỉ dẫn của legal/security/incident owner. Tạm dừng xóa tự động đối với phạm vi liên quan, ghi ai áp dụng hold, phạm vi và thời điểm review lại. Chỉ gỡ hold bởi vai trò có thẩm quyền.

Không tự quyết định rằng một file không còn cần thiết nếu nó có thể liên quan tới incident, audit hoặc nghĩa vụ lưu trữ.

## 8. Bảo vệ evidence trong incident và recovery drill

### 8.1. Thu thập theo nguyên tắc bảo toàn

Trong incident, evidence có thể cần cho điều tra nguyên nhân, đánh giá tác động hoặc xác minh security. Ghi nguồn, timestamp/timezone, người thu thập, phạm vi và phương pháp. Giữ bản gốc trong hệ thống có quyền hạn chế nếu policy yêu cầu; tạo bản redacted để chia sẻ rộng hơn.

### 8.2. Chain of custody khi cần

Với evidence có khả năng dùng cho điều tra bảo mật hoặc quy trình pháp lý, thực hiện chain of custody theo policy:

1. Ghi evidence ID và mô tả không tiết lộ nội dung nhạy cảm.
2. Ghi nguồn, thời điểm và người thu thập.
3. Ghi hash/checksum nếu quy trình yêu cầu.
4. Ghi nơi lưu và người có quyền truy cập.
5. Ghi mọi lần chuyển giao, export hoặc tạo bản dẫn xuất.
6. Ghi phương pháp redaction và reviewer.
7. Giữ audit log và bảo vệ khỏi chỉnh sửa trái phép.

Không phải mọi screenshot ORR đều cần chain of custody hình thức. Áp dụng theo loại evidence, mức độ incident và policy.

### 8.3. Phân biệt evidence vận hành và evidence điều tra

Evidence vận hành thường dùng để xác nhận dashboard, runbook, backup hoặc alert hoạt động. Evidence điều tra có thể cần giữ chi tiết và nguồn gốc chặt hơn. Không tự ý làm sạch hoặc ghi đè bản điều tra gốc; hãy tạo bản chia sẻ đã redacted và tham khảo security/incident owner.

### 8.4. Dữ liệu từ recovery drill

Restore/failover drill có thể sử dụng dữ liệu production-like. Xác định trước dữ liệu được dùng, có masking không, endpoint provider là sandbox hay production và có side effect thật không. Sau diễn tập, kiểm tra test data, temporary credential, export và resource đã được cleanup.

### 8.5. Evidence về quyền và secret

Để chứng minh secret management hoặc access control, không đính kèm secret value. Dùng evidence như secret inventory reference, rotation event, policy result, access audit và xác nhận của owner. Nếu cần chứng minh một secret tồn tại, chỉ hiển thị metadata an toàn như secret identifier đã được làm mờ, version và rotation timestamp.

## 9. Xử lý khi phát hiện dữ liệu nhạy cảm bị lộ

### 9.1. Không tiếp tục lan truyền

Khi phát hiện token, password, dữ liệu khách hàng hoặc thông tin Restricted trong hồ sơ:

1. Dừng chia sẻ hoặc export tiếp.
2. Hạn chế quyền truy cập vào bản chứa dữ liệu nếu có thể làm an toàn.
3. Ghi nhận vị trí, loại dữ liệu và phạm vi người nhận mà không sao chép giá trị nhạy cảm.
4. Thông báo security/data owner/privacy owner theo quy trình.
5. Đánh giá secret có cần revoke/rotate và session có cần invalidate không.
6. Xác định các bản sao, link, attachment và cache liên quan.
7. Thực hiện containment/removal theo hướng dẫn có thẩm quyền.
8. Lưu evidence điều tra theo retention/hold policy.

Không chỉ xóa tin nhắn hoặc file mà bỏ qua việc credential có thể vẫn còn hiệu lực. Với secret exposure, rotation/revocation có thể quan trọng hơn việc xóa bản hiển thị.

### 9.2. Đánh giá phạm vi

Xác định ai đã xem/tải/chia sẻ, link có public không, dữ liệu có được forward không và thời gian tồn tại. Dùng audit log của repository, cloud storage, ticketing và identity platform. Không phỏng đoán phạm vi chỉ từ danh sách người được mời.

### 9.3. Ghi incident và bảo toàn bằng chứng

Tạo incident/security record theo policy, ghi loại dữ liệu, nguồn, thời gian, containment, owner và quyết định. Tránh đưa raw secret hoặc dữ liệu cá nhân vào incident summary. Nếu cần giữ bản gốc để điều tra, giới hạn quyền và áp dụng hold.

### 9.4. Khắc phục nguyên nhân gốc

Sau containment, xác định vì sao dữ liệu xuất hiện: log redaction thiếu, template có secret, quyền repository quá rộng, link anonymous, retention không rõ hay người dùng tải xuống thiết bị cá nhân. Cập nhật pipeline, template, policy, training và alert để giảm tái diễn.

## 10. Thiết kế hồ sơ ORR an toàn

### 10.1. Tách executive summary và evidence detail

Executive summary nên chứa kết luận, mức readiness, finding, owner và reference. Chi tiết kỹ thuật nhạy cảm nằm trong evidence repository với quyền hạn chế. Người phê duyệt có thể xem kết luận và mở evidence cụ thể khi cần.

### 10.2. Mỗi finding chỉ tham chiếu phần cần thiết

Finding nên mô tả vấn đề, tác động, tiêu chí chưa đạt, evidence ID, owner và thời hạn. Không paste raw log hoặc customer record vào phần mô tả. Dùng reference có quyền truy cập phù hợp.

### 10.3. Gắn classification vào hồ sơ

Hồ sơ cần hiển thị nhãn phân loại, owner, ngày tạo, review scope và retention reference. Nếu tài liệu được phép chia sẻ cho nhiều đối tượng, kiểm tra nội dung và attachment cùng mức bảo vệ.

### 10.4. Template evidence register

```yaml
evidence:
  id: <evidence-id>
  title: <short-purpose-based-title>
  question: <readiness-question-this-proves>
  service: <service-name>
  owner: <evidence-owner>
  classification: <organization-approved-label>
  source: <approved-system-or-repository-reference>
  collected_at: <timestamp-with-timezone>
  collected_by: <role-or-approved-identity-reference>
  scope:
    environment: <environment>
    region: <region-or-not-applicable>
    time_range: <bounded-time-range>
  transformation:
    type: <none-redaction-masking-aggregation-pseudonymization>
    method_reference: <approved-method>
    reviewer: <reviewer-reference>
  storage:
    canonical_location: <restricted-repository-reference>
    access_group: <approved-group>
    retention_policy: <policy-reference>
    expiry_date: <date-or-hold-reference>
  integrity:
    version: <version>
    checksum: <optional-approved-checksum>
  review:
    status: <pending-accepted-rejected>
    reviewer: <reviewer-reference>
    reviewed_at: <timestamp>
```

Mẫu là cấu trúc tham khảo; dùng nhãn phân loại và trường metadata theo policy nội bộ. Không ghi secret, raw personal data hoặc mapping key vào evidence register.

### 10.5. Mẫu checklist trước khi chia sẻ

```text
Evidence ID: <id>
Purpose: <question-to-prove>
Classification: <approved-label>
Recipient: <named-person-or-approved-group>
Need-to-know confirmed: yes/no
Sensitive fields reviewed: yes/no
Redaction/masking checked: yes/no/not-needed
Hidden metadata/attachments checked: yes/no/not-applicable
Canonical location: <restricted-link>
Access expiry: <date-or-policy>
Owner/approver: <role-reference>
```

## 11. Ví dụ thực tế: chuẩn bị evidence ORR cho Order API

Giả sử ORR cần xác minh Order API có alert, runbook, backup/restore, access control và khả năng phục hồi hành trình đặt hàng. Các nguồn evidence gồm dashboard SLI, log/trace, access review, restore report và kết quả synthetic transaction.

### 11.1. Xác định câu hỏi đánh giá

Nhóm đánh giá cần chứng minh:

- Alert 5xx và latency gửi đúng on-call primary/secondary.
- Người trực có thể mở runbook và tìm request trace.
- Backup database có thể restore trong RTO/RPO.
- Quyền production được giới hạn theo role và có audit.
- Sau failover, người dùng có thể hoàn tất journey đặt hàng.

### 11.2. Chọn evidence tối thiểu

- Alert: export alert event với timestamp, rule ID, recipient role và acknowledgement; loại bỏ email/phone cá nhân nếu không cần.
- Dashboard: screenshot đã crop, chỉ hiển thị service, time range, metric và kết quả; ẩn tenant/customer labels.
- Logs/traces: chọn một request synthetic có reference giả; loại bỏ Authorization header, cookie, payload và query chứa dữ liệu cá nhân.
- Access review: cung cấp role matrix và kết quả effective permission; thay username bằng role/reference khi tên cá nhân không cần thiết.
- Restore: cung cấp restore duration, recovery point, checksum/aggregate và invariant test trên dataset thử; không đính kèm database dump.
- Business journey: cung cấp synthetic order ID và kết quả trạng thái qua từng bước; không dùng customer order thật.

### 11.3. Lưu trữ và quyền

Executive summary lưu trong ORR workspace nội bộ. Raw access audit và evidence có dữ liệu hạn chế lưu trong vùng Restricted; summary chỉ tham chiếu bằng evidence ID. Reviewer được cấp quyền đọc theo thời hạn review. Không tạo link anonymous hoặc gửi file raw qua chat.

### 11.4. Xác minh redaction

Người tạo evidence kiểm tra file export, search nội dung và metadata; reviewer thứ hai xác nhận không còn token, email hoặc customer payload. Mapping từ synthetic reference tới test fixture nằm trong test environment và không được đưa vào hồ sơ tổng hợp.

### 11.5. Đóng ORR và thu hồi quyền

Sau quyết định, thu hồi quyền reviewer tạm thời, link chia sẻ và bản export không còn cần. Evidence canonical giữ theo retention policy; các bản test/local được xóa theo quy trình. Nếu có finding liên quan secret exposure, chuyển sang security incident process thay vì chỉ đánh dấu hồ sơ đã redacted.

Ví dụ cho thấy cùng một câu hỏi readiness có thể được chứng minh bằng số liệu, event và xác nhận có kiểm soát mà không cần sao chép dữ liệu khách hàng hoặc secret vào báo cáo.

## 12. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Data classification | Nhãn dữ liệu, owner và rule áp dụng cho ORR | Review mẫu evidence theo từng loại dữ liệu |
| Data minimization | Mục đích, phạm vi và lý do chọn evidence | So sánh câu hỏi đánh giá với dữ liệu thực sự thu thập |
| Redaction | Quy trình, công cụ và bản sanitized sample | Kiểm tra nội dung hiển thị, hidden layer và metadata |
| Secret handling | Log redaction, secret inventory reference và rotation process | Xác nhận hồ sơ không chứa secret value |
| Repository/access | Canonical location, access group, encryption và audit | Kiểm tra effective access và export log |
| Sharing | Recipient, purpose, approval, link expiry và transfer channel | Diễn tập chia sẻ cho reviewer/vendor giả lập |
| Retention | Retention class, expiry, legal/incident hold và deletion process | Kiểm tra lifecycle của một evidence sample |
| Provenance | Source, timestamp, collector, transformation và checksum nếu cần | Tái dựng nguồn gốc của evidence |
| Incident evidence | Evidence handling, chain of custody và escalation | Tabletop phát hiện secret/PII trong attachment |
| ORR record | Executive summary, finding, evidence ID và decision history | Reviewer truy vết kết luận mà không cần raw data rộng rãi |
| Cleanup | Thu hồi link/quyền, xóa local export và temporary data | Kiểm tra sau khi kết thúc review |

### 12.1. Tiêu chí sẵn sàng

Quy trình bảo vệ dữ liệu trong hồ sơ đánh giá có thể được xem là sẵn sàng khi:

- Có phân loại dữ liệu và owner theo policy của tổ chức.
- Mỗi evidence gắn với câu hỏi đánh giá và thu thập ở mức tối thiểu.
- Secret, credential và dữ liệu cá nhân được loại bỏ hoặc bảo vệ theo yêu cầu.
- Redaction được kiểm tra cả nội dung hiển thị lẫn metadata/lớp ẩn.
- Evidence gốc và bản dẫn xuất được phân biệt, có provenance và version.
- Kho lưu trữ có authentication, least privilege, encryption và audit.
- Link chia sẻ có người nhận, mục đích, thời hạn và quyền phù hợp.
- Chia sẻ cho vendor/bên thứ ba có approval và kênh được phê duyệt.
- Retention, legal hold, incident hold và deletion được định nghĩa.
- Có quy trình xử lý khi phát hiện secret hoặc dữ liệu nhạy cảm bị lộ.
- Quyền tạm và bản export được thu hồi/xóa sau review theo policy.
- Reviewer có thể xác minh kết luận bằng reference mà không cần truy cập dữ liệu vượt nhu cầu.

Nếu hồ sơ chứa secret đang hiệu lực, customer data không cần thiết hoặc link chia sẻ không kiểm soát, không nên coi evidence handling đã đạt chỉ vì nội dung báo cáo có nhãn Confidential.

## 13. Checklist trước khi thu thập và chia sẻ

### Trước khi thu thập

- [ ] Câu hỏi readiness và mục đích evidence đã rõ.
- [ ] Data owner và classification đã xác định.
- [ ] Nguồn, time range, environment và scope được giới hạn.
- [ ] Có thể dùng synthetic/aggregate/reference thay raw data không?
- [ ] Secret, personal data, customer data và topology nhạy cảm đã được xem xét.
- [ ] Nơi lưu canonical và retention class đã xác định.

### Trước khi lưu

- [ ] Bản export đã được review và redacted khi cần.
- [ ] Hidden metadata, comments, attachments và version history đã kiểm tra.
- [ ] Original và sanitized copy được phân biệt.
- [ ] Evidence ID, source, timestamp, collector và transformation được ghi.
- [ ] Kho lưu trữ được phê duyệt và có access control/encryption.
- [ ] Không lưu thêm bản sao local không cần thiết.

### Trước khi chia sẻ

- [ ] Người nhận và need-to-know đã xác minh.
- [ ] Approval cho external sharing đã có khi cần.
- [ ] Link không anonymous, có expiry và scope phù hợp.
- [ ] Kênh chuyển giao được tổ chức phê duyệt.
- [ ] Nội dung không chứa secret, raw payload hoặc dữ liệu ngoài mục đích.
- [ ] Audit/reference chia sẻ được ghi nhận.

### Sau khi review

- [ ] Quyền reviewer/guest tạm thời đã thu hồi.
- [ ] Link chia sẻ và access token tạm đã đóng.
- [ ] Local export và temporary workspace được xử lý theo retention policy.
- [ ] Legal/incident hold được giữ nếu có.
- [ ] Evidence canonical, version và decision record được lưu đúng nơi.
- [ ] Findings và action items có owner/deadline.

## 14. Những sai lầm thường gặp

**Đính kèm toàn bộ log để chứng minh một alert.** Log có thể chứa token, payload và định danh. Trích đúng khoảng thời gian/sự kiện cần thiết và redaction trước khi chia sẻ.

**Che dữ liệu trên screenshot nhưng quên metadata.** Hidden layer, comment, sheet hoặc speaker notes vẫn có thể giữ giá trị gốc. Kiểm tra file đầu ra sau khi flatten/redact.

**Dùng link “anyone with the link”.** Link có thể bị forward ra ngoài scope. Chỉ chia sẻ cho người/nhóm cụ thể, có expiry và audit.

**Dùng production dump làm test evidence.** Điều này tạo thêm bản sao dữ liệu nhạy cảm. Dùng synthetic data, masked sample hoặc aggregate.

**Hash email/định danh rồi coi là anonymous.** Giá trị dễ đoán có thể bị dò ngược. Dùng pseudonymization được phê duyệt và giữ mapping riêng.

**Để secret trong runbook hoặc ticket.** Secret có thể tồn tại trong lịch sử version và notification. Không ghi secret value; nếu đã lộ, xử lý theo secret exposure process.

**Lưu evidence ở personal drive hoặc desktop.** Không có owner, audit hoặc retention rõ. Dùng kho chính thức và hạn chế bản sao.

**Giữ evidence vô thời hạn.** Tăng rủi ro khi tài khoản hoặc kho bị xâm nhập. Áp dụng retention theo mục đích và hold policy.

**Xóa file nhưng quên attachment và backup.** Bản sao vẫn có thể tồn tại ở ticket, chat, email hoặc backup. Xác định lifecycle toàn bộ bản sao.

**Làm sạch evidence quá mức.** Redaction có thể xóa timestamp, scope hoặc ngữ cảnh cần để xác minh. Giữ các trường cần thiết và ghi rõ transformation.

**Coi việc có quyền truy cập là được phép chia sẻ.** Quyền đọc nội bộ không đồng nghĩa quyền gửi cho vendor hoặc nhóm khác. Kiểm tra mục đích, approval và recipient.

## 15. Duy trì bảo vệ dữ liệu trong vòng đời hồ sơ

Phạm vi và độ nhạy cảm của hồ sơ thay đổi khi dịch vụ thêm tenant, region, provider, loại dữ liệu hoặc quy trình vận hành. Template ORR, dashboard, log pipeline và evidence repository cần được rà soát khi có thay đổi về classification, retention, access policy hoặc công cụ chia sẻ. Mỗi service owner nên biết evidence nào được phép đưa vào báo cáo tổng hợp và evidence nào phải ở vùng hạn chế.

Định kỳ kiểm tra một số hồ sơ đã hoàn tất: quyền truy cập còn đúng không, link đã hết hạn chưa, local export có còn không, retention có được áp dụng không và bản redacted có thực sự loại bỏ dữ liệu nhạy cảm không. Thử quy trình xử lý secret exposure bằng tabletop để người trực biết dừng chia sẻ, báo security owner, rotate credential khi cần và bảo toàn evidence điều tra.

Khi phát hiện dữ liệu nhạy cảm trong log, trace hoặc screenshot, khắc phục cả nguồn phát sinh nếu có thể. Ví dụ, sửa log pipeline để không ghi authorization header, sửa dashboard để aggregate tenant label, cập nhật template để không yêu cầu secret value và thêm kiểm tra redaction trước khi upload. Chỉ xử lý từng file sẽ không ngăn được vấn đề lặp lại.

Service owner chịu trách nhiệm xác định nhu cầu evidence cho readiness; data owner/privacy owner xác nhận cách dùng dữ liệu; security owner quản lý secret và incident handling; evidence custodian quản lý repository, classification, access và retention; reviewer chỉ truy cập phần cần cho đánh giá; ORR lead bảo đảm finding/decision có thể truy vết. Các vai trò cần có người thay thế và escalation path.

Hồ sơ đánh giá an toàn không phải hồ sơ thiếu bằng chứng. Đó là hồ sơ có đúng bằng chứng, đúng mức chi tiết, đúng người được xem và đúng thời hạn lưu giữ. Khi data minimization, redaction, access control, provenance, retention và incident handling được tích hợp vào quy trình ORR, tổ chức có thể kiểm chứng readiness mà không biến chính kho bằng chứng thành một nguồn rủi ro mới.
