# Data export

Ứng dụng và nền tảng dữ liệu thường cho phép người dùng xuất báo cáo, danh sách giao dịch, dữ liệu khách hàng, lịch sử hoạt động hoặc bản sao dữ liệu để phân tích. Chức năng này có thể trả về một vài bản ghi qua API hoặc tạo tệp lớn bằng worker bất đồng bộ rồi lưu vào object storage. Dù hình thức khác nhau, mỗi lần export đều tạo ra một đường đưa dữ liệu ra khỏi kho lưu trữ và có thể vượt qua ranh giới ứng dụng, tenant, tổ chức hoặc nhà cung cấp.

**Data export (xuất dữ liệu)** là quá trình chọn, trích xuất, chuyển đổi và cung cấp dữ liệu từ một hệ thống hoặc data store tới người dùng, ứng dụng hay đích lưu trữ khác. Bề mặt tấn công gồm endpoint export, truy vấn dữ liệu, bộ lọc và quyền truy cập, hàng đợi job, worker, file tạm, object storage, liên kết tải xuống, định dạng đầu ra, kênh chia sẻ và bản sao sau khi xuất.

Một lỗi authorization nhỏ có thể biến chức năng báo cáo thành đường đọc dữ liệu của tenant khác. Một export job có quyền quá rộng có thể trích xuất nhiều dữ liệu hơn người yêu cầu được phép xem. Một file CSV có thể thực thi công thức khi mở trong spreadsheet; một URL tải xuống có thể bị chia sẻ hoặc lưu lại lâu hơn dự kiến. Vì vậy, cần bảo vệ toàn bộ vòng đời export, từ lúc yêu cầu tới khi file hết hạn và bị xóa.

## 1. Vì sao data export tạo ra attack surface?

Export thường gom dữ liệu từ nhiều bảng, service hoặc nguồn khác nhau vào một artifact dễ tải, dễ sao chép và dễ chia sẻ. Điều này tạo ra một số thay đổi về rủi ro:

- Dữ liệu phân tán trong hệ thống được tập trung vào một file.
- Quyền đọc ở nhiều nguồn có thể bị gộp vào một worker.
- Một file có thể chứa nhiều tenant, nhiều loại dữ liệu hoặc nhiều cấp nhạy cảm.
- Dữ liệu rời khỏi cơ chế kiểm soát truy cập trực tuyến của ứng dụng.
- File có thể được lưu trên thiết bị cá nhân, email, ổ đĩa chia sẻ hoặc dịch vụ bên ngoài.
- Bản export có thể tồn tại sau khi quyền truy cập trong ứng dụng đã bị thu hồi.
- Tệp có thể được mở bởi phần mềm khác và diễn giải dữ liệu theo cách không dự kiến.

Một endpoint chỉ trả về một trang dữ liệu cũng là export nếu người dùng có thể phân trang để thu thập toàn bộ dataset. Không nên chỉ xem các chức năng tải CSV hoặc export all là bề mặt export; API list, report, backup, replication và data sharing cũng có thể tạo đường đưa dữ liệu ra ngoài.

### 1.1. Mục tiêu bảo mật

Thiết kế export cần bảo vệ:

- **Confidentiality:** chỉ người và hệ thống được phép mới nhận dữ liệu.
- **Integrity:** file được tạo từ dữ liệu đúng, không bị thay đổi trái phép và có thể xác minh nguồn gốc.
- **Availability:** export không làm cạn database, queue, worker, CPU, memory hoặc storage.
- **Privacy:** chỉ xuất dữ liệu cần thiết, đúng mục đích và thời hạn.
- **Tenant isolation:** dữ liệu của tenant này không xuất hiện trong file của tenant khác.
- **Accountability:** có thể xác định ai yêu cầu, ai phê duyệt, worker nào xử lý và ai tải file.

## 2. Vòng đời của một export

Một luồng export phổ biến:

~~~mermaid
flowchart LR
  requester["User / API client"] --> request["Export request"]
  request --> authz["Authentication and authorization"]
  authz --> scope["Scope, filters and data minimization"]
  scope --> queue["Export job queue"]
  queue --> worker["Isolated export worker"]
  worker --> source["Approved data stores"]
  worker --> temp["Temporary artifact storage"]
  temp --> validate["Validate, classify and encrypt"]
  validate --> publish["Approved download location"]
  publish --> download["Authorized download"]
  download --> expire["Expiry and deletion"]
  authz --> deny["Reject / audit"]
  validate --> deny
~~~

Mỗi giai đoạn cần có trạng thái, owner, quyền và giới hạn tài nguyên rõ ràng. Không nên cho phép một request đã xác thực tạo file từ bất kỳ query hoặc data source nào mà client chỉ định.

### 2.1. Các trạng thái export job

Một job có thể dùng các trạng thái:

- Requested: đã nhận yêu cầu.
- Authorized: đã xác minh actor, tenant, mục đích và phạm vi.
- Queued: đang chờ worker.
- Processing: đang đọc và chuyển đổi dữ liệu.
- Validating: đang kiểm tra schema, số lượng bản ghi và chính sách đầu ra.
- Ready: file đã được phát hành để tải.
- Failed: xử lý lỗi kỹ thuật.
- Rejected: yêu cầu không đáp ứng chính sách.
- Expired: hết thời hạn tải.
- Deleted: artifact và bản sao thuộc phạm vi đã được xóa theo policy.

Trạng thái phải do server quản lý. Client không được tự đặt job thành Ready hoặc đổi owner, tenant, object key và download location.

### 2.2. Đồng bộ và bất đồng bộ

Export nhỏ có thể trả dữ liệu ngay trong response. Export lớn nên chạy bất đồng bộ để tránh giữ request lâu, làm quá tải web process hoặc tạo timeout khó kiểm soát.

Với export bất đồng bộ, cần bảo đảm authorization ở cả hai thời điểm:

1. Khi tạo job: xác minh người yêu cầu được phép xuất tập dữ liệu đã chọn.
2. Khi tải file: xác minh người tải vẫn được phép nhận artifact, job thuộc đúng tenant và file chưa hết hạn.

Nếu quyền của người dùng bị thu hồi trong lúc job đang chạy, hệ thống cần có policy rõ: hủy job, tiếp tục nhưng chặn download, hoặc yêu cầu phê duyệt lại. Không nên mặc định quyền tại thời điểm tạo job luôn còn hiệu lực mãi mãi.

## 3. Điểm vào và loại hình export

| Điểm vào | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Web UI | Nút tải CSV/XLSX | IDOR, lọc thiếu, chia sẻ file |
| REST/GraphQL API | Endpoint report hoặc bulk export | Authorization, pagination và query abuse |
| Admin console | Xuất dữ liệu toàn tổ chức | Quyền đặc quyền và phê duyệt |
| Scheduled report | Báo cáo gửi theo lịch | Người nhận cũ, quyền đã thay đổi |
| Data warehouse | Extract từ bảng hoặc view | Quyền rộng và dữ liệu nhiều nguồn |
| Partner integration | Export sang hệ thống đối tác | Trust, hợp đồng và đích nhận |
| Backup/restore | Dump database hoặc snapshot | Toàn bộ dữ liệu và metadata nhạy cảm |
| Support tool | Tải dữ liệu để xử lý ticket | Quyền hỗ trợ và truy cập chéo tenant |
| CLI/automation | Script tải dữ liệu qua API | Credential và lưu trữ cục bộ |

### 3.1. Export theo bản ghi

Một endpoint xuất một bản ghi hoặc một trang vẫn cần kiểm tra quyền ở cấp đối tượng. Không được dựa vào việc client biết ID hoặc UUID của record để suy ra quyền truy cập.

### 3.2. Bulk export

Bulk export có thể truy cập hàng nghìn hoặc hàng triệu bản ghi. Cần giới hạn số lượng, thời gian, tần suất, phạm vi tenant và loại dữ liệu. Quyền export hàng loạt nên được cấp riêng nếu rủi ro cao hơn quyền xem từng bản ghi.

### 3.3. Scheduled export

Báo cáo định kỳ có thể tiếp tục gửi dữ liệu sau khi nhân viên đổi nhóm, nghỉ việc hoặc đối tác chấm dứt hợp đồng. Cần review recipient, destination, owner, purpose và quyền truy cập theo chu kỳ; thay đổi membership phải cập nhật lịch gửi.

## 4. Authentication và authorization

Export cần xác minh cả người yêu cầu, đối tượng dữ liệu và đích nhận. Một user có quyền truy cập trang báo cáo không mặc nhiên có quyền xuất toàn bộ dữ liệu hoặc tải file đã được tạo bởi người khác.

### 4.1. Kiểm tra actor và tenant

Với mỗi yêu cầu, xác định:

- Actor là user, service principal hay workload identity nào?
- Actor thuộc tenant hoặc organization nào?
- Actor có quyền export loại dữ liệu này không?
- Actor có quyền trên các record cụ thể không?
- Có điều kiện MFA, approval hoặc ticket không?
- Export có được phép gửi tới destination được yêu cầu không?

Tenant context phải được lấy từ danh tính đã xác thực và membership đã kiểm tra, không tin tenant ID do client tự gửi. Nếu request có tenant ID, server phải xác minh actor được phép hoạt động trong tenant đó.

### 4.2. Row-level authorization

Một truy vấn export cần áp dụng cùng điều kiện row-level access như chức năng xem dữ liệu trực tuyến. Nếu người dùng chỉ được xem hồ sơ của team hoặc customer được gán, file export cũng phải giữ đúng giới hạn đó.

Không nên:

- Chạy query bằng database account có quyền toàn bộ tenant rồi chỉ lọc một phần ở frontend.
- Dùng filter do client gửi làm cơ chế authorization duy nhất.
- Bỏ qua điều kiện owner, membership hoặc record status khi chuyển sang export path.
- Cho phép thay đổi tenant hoặc scope qua query parameter mà không xác minh.

### 4.3. Column-level authorization

Người dùng có thể được xem tên và trạng thái nhưng không được xuất số định danh, thông tin tài chính hoặc dữ liệu cá nhân. Cần xác định field nào được phép export theo role, mục đích và phân loại dữ liệu.

Dùng allowlist field ở server. Tránh lấy toàn bộ object rồi loại một số field nhạy cảm bằng logic frontend, vì dữ liệu vẫn có thể nằm trong response hoặc artifact.

### 4.4. Authorization tại thời điểm tải

Download endpoint cần xác minh:

- Job ID thuộc actor hoặc tenant nào.
- Người tải có quyền nhận file không.
- File có trạng thái Ready không.
- File còn hạn và chưa bị thu hồi không.
- Artifact key có được lấy từ server-side job record không.

Không để client tự truyền storage path hoặc object key tùy ý. Kiểm tra quyền trước khi phát hành signed URL hoặc stream dữ liệu.

### 4.5. IDOR và enumeration

Nếu download endpoint dùng ID tuần tự hoặc ID dễ đoán, attacker có thể thử ID của job khác. UUID khó đoán có thể giảm enumeration nhưng không thay thế authorization.

Dùng ID không thể đoán là một lớp bổ sung. Server vẫn phải kiểm tra quyền sở hữu, tenant, trạng thái và thời hạn ở mỗi lần truy cập.

## 5. Data minimization và phân loại dữ liệu

Export thường có xu hướng lấy mọi trường để phòng khi cần. Cách này làm tăng lượng dữ liệu rời hệ thống và tăng tác động nếu file bị lộ.

### 5.1. Chỉ xuất dữ liệu cần thiết

Trước khi tạo export, xác định:

- Mục đích cụ thể.
- Người hoặc hệ thống nhận.
- Loại dữ liệu cần thiết.
- Khoảng thời gian và phạm vi record.
- Field bắt buộc và field có thể loại bỏ.
- Định dạng và mức chi tiết cần thiết.
- Thời hạn sử dụng và thời hạn lưu.

Không xuất password hash, access token, session secret, API key, private key hoặc dữ liệu nội bộ không liên quan. Không xuất toàn bộ bảng chỉ vì query đã có quyền đọc.

### 5.2. Phân loại dữ liệu

Phân loại theo policy của tổ chức, ví dụ:

- Public: được phép công bố.
- Internal: chỉ dùng trong nội bộ.
- Confidential: dữ liệu khách hàng, kinh doanh hoặc vận hành cần hạn chế.
- Restricted: dữ liệu đặc biệt nhạy cảm như định danh, tài chính, credential hoặc dữ liệu có yêu cầu kiểm soát nghiêm ngặt.

Mỗi cấp cần quy định ai được export, ai được nhận, kênh truyền, encryption, watermarking, approval, retention và cách xử lý sau khi tải.

### 5.3. Masking và pseudonymization

Nếu người nhận chỉ cần phân tích xu hướng, có thể xuất dữ liệu đã masking hoặc pseudonymization thay vì dữ liệu định danh trực tiếp.

Ví dụ:

- Chỉ xuất tháng thay vì ngày sinh đầy đủ.
- Chỉ xuất bốn ký tự cuối của mã tài khoản khi phù hợp.
- Thay customer ID bằng mã phân tích không thể suy ra trực tiếp.
- Gộp dữ liệu theo nhóm hoặc khoảng thời gian.
- Loại bỏ free-text có thể chứa thông tin cá nhân.

Pseudonymization không đồng nghĩa anonymization. Nếu có bảng ánh xạ hoặc dữ liệu bổ trợ, cá nhân vẫn có thể được nhận diện. Cần đánh giá khả năng tái định danh và quyền truy cập vào mapping.

### 5.4. Aggregation và ngưỡng nhóm

Report tổng hợp có thể giảm rủi ro nhưng vẫn có thể tiết lộ dữ liệu nếu nhóm quá nhỏ hoặc nhiều bộ lọc kết hợp cho phép suy ra một cá nhân. Đặt ngưỡng số lượng tối thiểu, giới hạn truy vấn lặp và xem xét khả năng differencing giữa các báo cáo.

## 6. Query design và kiểm soát tài nguyên

Export có thể tạo truy vấn lớn hoặc phức tạp, làm ảnh hưởng database và các workload khác.

### 6.1. Parameterized query

Không nối trực tiếp input client vào SQL hoặc query expression. Dùng parameterized query hoặc query builder an toàn; allowlist tên cột, thứ tự sắp xếp và filter operator.

Tên bảng, cột hoặc sort direction thường không thể parameterize giống giá trị. Với các phần này, dùng mapping cố định ở server thay vì đưa chuỗi tùy ý vào query.

### 6.2. Scope và filter

Server phải áp dụng tenant scope và authorization filter trước khi truy vấn dữ liệu. Filter do client cung cấp chỉ được thu hẹp tập dữ liệu trong phạm vi được phép; không được mở rộng quyền.

Các điều kiện cần xác minh:

- Tenant hoặc organization.
- Owner/team membership.
- Record visibility và status.
- Date range.
- Data classification.
- Field selection.
- Export purpose.

### 6.3. Pagination và snapshot

Export lớn nên đọc theo batch hoặc cursor thay vì tải toàn bộ dữ liệu vào memory. Cần giới hạn page size và bảo đảm thứ tự ổn định để không bỏ sót hoặc lặp record khi dữ liệu thay đổi.

Với dữ liệu cần tính nhất quán, xác định snapshot time hoặc transaction isolation phù hợp. Nếu export chạy lâu, ghi rõ thời điểm dữ liệu được chụp để người nhận hiểu file phản ánh trạng thái nào.

### 6.4. Quota và rate limit

Giới hạn:

- Số export đồng thời theo user, tenant và hệ thống.
- Số bản ghi hoặc dung lượng tối đa.
- Khoảng thời gian được truy vấn.
- CPU, memory, database connection và thời gian worker.
- Tần suất tạo report và thời gian chờ queue.
- Chi phí truy vấn hoặc scan dữ liệu lớn.

Không retry vô hạn khi query lỗi hoặc job vượt quota. Có backoff, giới hạn retry và trạng thái thất bại rõ ràng.

## 7. Export job bất đồng bộ

Job bất đồng bộ giúp tách request khỏi công việc nặng, nhưng cũng tạo một ranh giới tin cậy giữa API, queue, worker và storage.

### 7.1. Job payload tối thiểu

Queue message nên chứa job ID và reference tới cấu hình server-side đã được kiểm tra. Tránh gửi query tùy ý, SQL thô, credential hoặc toàn bộ dữ liệu nhạy cảm qua queue.

Worker cần đọc job record từ nguồn đáng tin cậy và xác minh:

- Job đang ở trạng thái hợp lệ.
- Job chưa bị hủy hoặc hết hạn.
- Tenant và owner không bị thay đổi.
- Data scope và field allowlist đã được phê duyệt.
- Worker identity được phép đọc nguồn và ghi đúng destination.

### 7.2. Worker identity

Worker không nên dùng database admin account hoặc storage credential dùng chung cho mọi export. Tạo workload identity riêng, chỉ có quyền đọc data source cần thiết và ghi vào vùng staging của job.

Nếu export chứa dữ liệu nhiều cấp nhạy cảm, có thể tách worker hoặc queue theo trust level để giảm nguy cơ một job ít tin cậy sử dụng quyền của job đặc quyền.

### 7.3. Idempotency và duplicate job

Client có thể gửi lại request do timeout hoặc retry. Dùng idempotency key hoặc cơ chế chống tạo job trùng theo actor, scope và khoảng thời gian. Không để retry tạo nhiều bản sao file nhạy cảm hoặc gửi nhiều email có link tải.

### 7.4. Hủy và thu hồi job

Hỗ trợ hủy job khi người yêu cầu thu hồi request, quyền bị thay đổi hoặc phát hiện rủi ro. Worker phải kiểm tra trạng thái hủy tại các checkpoint; file tạm phải được dọn theo quy trình.

## 8. Temporary storage và object storage

Export thường tạo file tạm trước khi phát hành. Khu vực này phải được bảo vệ như data store nhạy cảm vì có thể chứa toàn bộ nội dung đã trích xuất.

### 8.1. Vùng staging riêng

- Dùng bucket/container private.
- Tách prefix hoặc object theo job và tenant.
- Không đặt file trong web root hoặc public directory.
- Dùng object key ngẫu nhiên do server tạo.
- Không cho client chọn path hoặc tên object.
- Chỉ worker được ghi và dịch vụ download được đọc theo quyền.
- Bật encryption at rest theo policy.
- Giới hạn lifecycle và cleanup.

### 8.2. Temporary file trên worker

Nếu worker ghi file vào local disk:

- Dùng thư mục riêng cho từng job.
- Đặt permission tối thiểu.
- Giới hạn dung lượng và số file.
- Không dùng tên file do client kiểm soát làm path.
- Dọn file khi thành công, thất bại, timeout và worker restart.
- Tránh lưu trên persistent volume dùng chung nếu không cần.
- Bảo đảm swap, snapshot và backup không tạo bản sao ngoài policy.

Xóa file ở ứng dụng không đảm bảo dữ liệu biến mất khỏi SSD, snapshot hoặc object version. Cần dùng cơ chế storage lifecycle và retention phù hợp với nền tảng.

### 8.3. Encryption

Mã hóa khi truyền và khi lưu. Với dữ liệu nhạy cảm, cân nhắc envelope encryption và key riêng theo tenant hoặc nhóm dữ liệu nếu kiến trúc hỗ trợ.

Quản lý:

- Key owner và quyền sử dụng key.
- Rotation và revocation.
- Key policy và audit.
- Backup/restore của key.
- Khả năng xóa hoặc vô hiệu key khi cần.

Encryption at rest không ngăn người có quyền download hợp lệ hoặc worker có quyền đọc dữ liệu. Authorization và kiểm soát key vẫn cần thiết.

## 9. Download URL và chia sẻ file

Một số hệ thống dùng signed URL hoặc pre-signed URL để cho phép tải object trực tiếp từ storage.

### 9.1. Signed URL là bearer credential

Ai sở hữu URL hợp lệ có thể dùng nó trong thời hạn và phạm vi mà URL cho phép. Vì vậy, URL cần được xem như credential:

- Thời hạn ngắn phù hợp với nhu cầu.
- Chỉ trỏ tới một object cụ thể.
- Chỉ cho phép method cần thiết.
- Không cấp quyền list bucket hoặc đọc object khác.
- Không ghi URL đầy đủ vào log, analytics hoặc ticket.
- Không gửi qua kênh không được phép.
- Có cơ chế thu hồi hoặc xóa object nếu link bị lộ.

Một số storage provider không hỗ trợ thu hồi từng signed URL trước hạn theo cách trực tiếp. Khi đó, có thể xóa/đổi object, thay key, thay policy hoặc dùng proxy download có authorization để thu hồi quyền. Cần hiểu semantics của provider.

### 9.2. Kiểm tra trước khi phát hành link

Trước khi tạo URL, xác minh job, actor, tenant, trạng thái, expiry và download policy. Không phát hành URL chỉ vì client biết job ID.

Nếu link được gửi qua email, xác minh địa chỉ người nhận và quyền tại thời điểm phát hành. Với dữ liệu nhạy cảm, cân nhắc yêu cầu người dùng đăng nhập lại hoặc đi qua download gateway để kiểm tra quyền mới nhất.

### 9.3. Link có thể bị lộ

URL có thể xuất hiện trong browser history, proxy log, referrer, chat, email forwarding hoặc screenshot. Tránh đặt thông tin cá nhân hoặc tenant name trong URL path/query. Dùng HTTPS, hạn chế referrer và không ghi query string chứa token.

### 9.4. Download gateway

Download gateway có thể xác minh danh tính và quyền mỗi lần tải, ghi audit, áp dụng rate limit và stream dữ liệu. Nó tăng khả năng kiểm soát nhưng cũng tiêu thụ băng thông và tài nguyên ứng dụng. Cần thiết kế quota và timeout phù hợp.

## 10. Định dạng export và rủi ro đầu ra

Định dạng file quyết định cách phần mềm nhận file diễn giải nội dung. Dữ liệu được xem là text trong database có thể bị diễn giải thành công thức, HTML hoặc cấu trúc điều khiển khi mở trong ứng dụng khác.

### 10.1. CSV và spreadsheet formula injection

CSV thường được mở bằng spreadsheet software. Một ô bắt đầu bằng các ký tự =, +, - hoặc @ có thể bị diễn giải thành công thức. Ký tự tab, carriage return, line feed hoặc khoảng trắng đứng trước cũng có thể ảnh hưởng cách một số phần mềm nhận diện công thức.

Biện pháp:

- Xác định cột nào chứa dữ liệu do người dùng kiểm soát.
- Escape hoặc chuyển các giá trị nguy hiểm thành text theo quy tắc của phần mềm đích.
- Kiểm tra cả ký tự đầu sau whitespace/control character.
- Dùng thư viện CSV được duy trì và xử lý quoting đúng chuẩn.
- Không nối chuỗi CSV thủ công.
- Thử mở file bằng các spreadsheet software mà tổ chức hỗ trợ.
- Ghi rõ dữ liệu nào đã được biến đổi để chống formula injection.

Thêm dấu nháy đơn ở đầu ô là một biện pháp tương thích với một số spreadsheet, nhưng không phải giải pháp phổ quát cho mọi phần mềm hoặc mọi cách import. Nếu tạo XLSX, ưu tiên ghi giá trị không tin cậy dưới kiểu cell text rõ ràng và không tạo formula cell từ dữ liệu đầu vào.

### 10.2. XLSX

XLSX là gói OOXML có thể chứa công thức, external link, hidden sheet, metadata và object nhúng. Khi tạo file:

- Ghi dữ liệu không tin cậy vào cell kiểu text.
- Không tạo công thức từ dữ liệu người dùng.
- Không bật external link hoặc macro nếu không cần.
- Kiểm tra hidden sheet, defined names và metadata.
- Không để template chứa công thức hoặc kết nối ngoài ngoài ý muốn.
- Dùng thư viện được duy trì và cập nhật.

### 10.3. JSON và XML

JSON/XML cần serializer chuẩn thay vì nối chuỗi. Xác định schema, encoding và giới hạn kích thước. Không đưa secret hoặc field nội bộ vào chỉ vì serializer xuất toàn bộ object.

Nếu XML được xử lý tiếp bởi hệ thống khác, cần lưu ý external entity và parser configuration ở phía nhận. Export service không nên tự thêm DTD hoặc external reference nếu nghiệp vụ không yêu cầu.

### 10.4. HTML

HTML export có thể chứa nội dung người dùng nhập. Nếu file được mở trong trình duyệt hoặc nhúng vào portal, cần encode/sanitize theo ngữ cảnh, CSP phù hợp và origin riêng khi cần. Không giả định file tải về sẽ luôn được mở như text thuần.

### 10.5. PDF

PDF export có thể chứa metadata, link, form, attachment hoặc nội dung ẩn. Cần kiểm soát thông tin tác giả, comment, dữ liệu bị che và attachment. Che dữ liệu bằng hình chữ nhật phủ lên nội dung không tương đương redaction thật; cần loại bỏ nội dung gốc khỏi file trước khi phát hành.

### 10.6. Parquet, database dump và định dạng phân tích

Parquet hoặc định dạng columnar có thể giữ schema, metadata, partition và thống kê. Database dump có thể chứa schema, view, trigger, stored procedure, user, grant, comment hoặc dữ liệu hệ thống.

Không xem dump kỹ thuật là file export thông thường. Giới hạn người nhận, encryption, quyền truy cập, retention và quy trình restore. Loại bỏ credential, grant hoặc metadata không cần trước khi chia sẻ.

## 11. Data leakage qua log, email và kênh phụ

Export không chỉ rò rỉ qua file chính. Dữ liệu có thể bị lộ qua:

- Log query, exception hoặc worker debug.
- Queue message và dead-letter queue.
- Email notification chứa file đính kèm hoặc link.
- Monitoring event và tracing payload.
- Temporary file, crash dump và cache.
- Browser download history.
- Support ticket và chat.
- Backup hoặc snapshot của staging storage.
- Analytics event chứa tên file, tenant hoặc query parameter.

Log chỉ nên lưu metadata cần cho audit như job ID, actor, tenant, record count, digest, trạng thái và thời điểm. Không ghi toàn bộ row, token hoặc URL bearer vào log.

## 12. Audit và accountability

Mỗi export cần có lịch sử đủ để trả lời ai yêu cầu, dữ liệu nào được xuất, ai nhận, file ở đâu và khi nào bị xóa.

### 12.1. Sự kiện cần ghi

- Export requested, approved, rejected và cancelled.
- Actor, tenant, purpose và destination.
- Data scope, filter version và field allowlist.
- Query/template version hoặc report definition.
- Job ID, worker identity và processing time.
- Record count, output size và artifact digest.
- Classification, masking và encryption status.
- File ready, link issued, download attempted và download completed.
- Expiry, revocation và deletion.
- Approval, exception và policy version.

### 12.2. Bảo vệ audit log

Audit log cần được tập trung, có access control, retention và khả năng chống sửa/xóa trái phép. Không đưa dữ liệu nhạy cảm đầy đủ vào log chỉ để tiện điều tra.

Nếu có yêu cầu chứng minh file không bị thay đổi, lưu hash của artifact và metadata gắn với job. Hash chỉ chứng minh tính toàn vẹn so với giá trị đã ghi; cần bảo vệ nơi lưu hash và record audit.

### 12.3. Theo dõi download

Ghi số lần tải, thời điểm, actor, tenant và kết quả. Với signed URL trực tiếp tới object storage, log tải có thể nằm ở storage provider; cần liên kết log đó với job ID và người nhận khi khả thi.

Không coi URL đã phát hành là bằng chứng người nhận đã tải. Phân biệt link issued, download started và download completed nếu hệ thống có thể quan sát.

## 13. Retention, expiry và deletion

Export tạo ra bản sao dữ liệu. Bản sao phải có thời hạn lưu và chính sách xóa riêng, không mặc nhiên theo retention của database nguồn.

### 13.1. Đặt expiry

- Xác định thời gian file được tải.
- Hết hạn tự động sau khoảng thời gian phù hợp.
- Xóa object và bản sao tạm theo lifecycle policy.
- Thu hồi job hoặc link khi phát hiện rủi ro.
- Không để file Ready tồn tại vô thời hạn.

### 13.2. Deletion thực tế

Xóa object có thể không xóa version, replica, backup hoặc cache. Cần xác định các bản sao và semantics của storage. Nếu dùng versioning hoặc immutable retention, cần hiểu giới hạn xóa và nghĩa vụ lưu giữ.

### 13.3. Legal hold và yêu cầu lưu trữ

Một số export có thể là bằng chứng hoặc hồ sơ phải lưu theo quy định. Cần phân biệt file phát hành cho người dùng với bản evidence nội bộ. Legal hold cần owner, lý do, phạm vi và quy trình kết thúc; không dùng legal hold như cách lưu file vô thời hạn mặc định.

### 13.4. Quyền thu hồi sau khi tải

Khi người dùng đã tải file về thiết bị, hệ thống thường không thể bảo đảm thu hồi bản sao đó. Vì vậy, cần giảm dữ liệu trước khi xuất, xác minh người nhận, watermark hoặc gắn nhãn khi phù hợp, quy định cách lưu và chia sẻ, và ghi nhận trách nhiệm của người nhận.

## 14. Export tới bên thứ ba

Export có thể gửi dữ liệu sang SaaS, đối tác, data warehouse, SFTP hoặc cloud account khác. Đây là trust boundary giữa các tổ chức.

Trước khi thiết lập:

- Xác minh mục đích và cơ sở cho việc chia sẻ.
- Xác định dữ liệu và trường được phép gửi.
- Xác minh endpoint, account và người nhận.
- Dùng credential riêng cho integration.
- Mã hóa đường truyền và file nếu cần.
- Giới hạn quyền ở destination.
- Có hợp đồng, data processing terms hoặc thỏa thuận phù hợp.
- Xác định retention, deletion và subprocessor.
- Có quy trình thu hồi integration.

Không cho client tùy ý chỉ định URL, bucket hoặc email để worker gửi export. Nếu hỗ trợ destination do người dùng cấu hình, cần allowlist, xác minh ownership, chống SSRF, kiểm soát redirect và phê duyệt theo mức nhạy cảm.

### 14.1. SFTP và file transfer

Với SFTP hoặc file transfer:

- Xác minh host key hoặc cơ chế xác thực máy chủ.
- Dùng credential riêng và quyền chỉ ghi vào thư mục đích.
- Tránh ghi password trong URL hoặc log.
- Dùng tên file không chứa thông tin nhạy cảm.
- Có checksum và xác nhận giao nhận.
- Dọn file theo retention và quy trình đối tác.

### 14.2. Email delivery

Email không phải kênh phù hợp cho mọi loại dữ liệu. Nếu gửi link, dùng link có thời hạn và yêu cầu xác thực phù hợp. Xác minh recipient; tránh CC/BCC sai; không để subject hoặc attachment name tiết lộ dữ liệu nhạy cảm. Với dữ liệu restricted, dùng portal tải xuống được kiểm soát.

## 15. Data export inventory

Inventory giúp tổ chức biết dữ liệu nào có thể rời data store, qua chức năng nào, tới ai và dưới quyền nào.

### 15.1. Trường thông tin nên có

| Trường | Mục đích |
|---|---|
| Export ID / feature | Định danh chức năng hoặc loại export |
| Entry point | UI, API, scheduled job, admin hoặc integration |
| Owner | Nhóm chịu trách nhiệm |
| Business purpose | Mục đích nghiệp vụ |
| Source data stores | Database, warehouse, object store hoặc service |
| Data classification | Mức nhạy cảm |
| Tenant scope | Phạm vi tenant/organization |
| Row filters | Điều kiện record-level authorization |
| Field allowlist | Các cột được phép xuất |
| Formats | CSV, XLSX, JSON, PDF, Parquet hoặc dump |
| Recipients | User, role, group hoặc external party |
| Destination | Download gateway, bucket, SFTP, email hoặc SaaS |
| Worker identity | Principal xử lý export |
| Storage location | Staging và final object store |
| Encryption | In transit, at rest và key reference |
| Expiry/retention | Thời hạn và quy tắc xóa |
| Approval | Điều kiện phê duyệt hoặc exception |
| Audit | Sự kiện và nơi lưu |
| Limits | Record count, size, rate và concurrency |
| Last reviewed | Ngày xác minh gần nhất |

### 15.2. Ví dụ inventory rút gọn

| Export | Nguồn | Phạm vi | Đích | Kiểm soát chính |
|---|---|---|---|---|
| Customer profile CSV | Customer DB | Tenant hiện tại, field allowlist | Download gateway | Row/column authorization, formula-safe CSV |
| Finance report XLSX | Billing DB | Finance role, kỳ đã chọn | Private object storage | Approval, encryption, short-lived link |
| Audit event JSON | Audit store | Security team, date range | Restricted bucket | Immutable audit, retention |
| Partner feed | Warehouse view | Dataset theo hợp đồng | SFTP đối tác | Destination allowlist, encryption, delivery audit |
| Full database dump | Production DB | DBA/incident response | Encrypted evidence vault | Dual approval, break-glass, strict retention |

### 15.3. Đối chiếu inventory với thực tế

Định kỳ so sánh inventory với:

- API routes và GraphQL schema.
- UI export controls và report definitions.
- Scheduled jobs và queue consumers.
- Database query logs và data warehouse jobs.
- Object storage access logs và lifecycle rules.
- Email/SFTP/integration configuration.
- IAM/RBAC và workload identity.
- Audit events và download telemetry.

Một chức năng export cũ có thể vẫn hoạt động dù không còn xuất hiện trên UI. Cần tìm cả API, automation và service-to-service path.

## 16. Quy trình thiết kế export an toàn

### Bước 1: Xác định mục đích và người nhận

Ghi rõ vì sao cần export, ai sẽ sử dụng, có thể dùng report tổng hợp hoặc dữ liệu đã masking thay cho raw data không.

### Bước 2: Phân loại dữ liệu

Xác định source, tenant, row, field và classification. Loại bỏ dữ liệu không cần thiết trước khi query.

### Bước 3: Thiết kế authorization

Xác minh actor, tenant membership, role, row-level và column-level permission. Quy định approval cho export nhạy cảm hoặc bulk.

### Bước 4: Thiết kế query và quota

Dùng parameterized query, allowlist filter, pagination/snapshot và resource budget. Giới hạn concurrency và retry.

### Bước 5: Thiết kế job và worker

Tạo job record phía server, dùng queue payload tối thiểu và worker identity riêng. Có cancellation, idempotency và trạng thái rõ.

### Bước 6: Bảo vệ artifact

Ghi vào private staging storage, mã hóa, kiểm tra output và tạo artifact digest. Không phát hành trước khi validation thành công.

### Bước 7: Phát hành download

Xác minh quyền tại thời điểm tải. Dùng gateway hoặc signed URL có thời hạn, scope object và method tối thiểu.

### Bước 8: Audit và cleanup

Ghi request, approval, job, file, download và deletion events. Áp dụng expiry, retention và xử lý bản sao.

### Bước 9: Review và kiểm thử

Kiểm thử allow/deny, tenant isolation, formula injection, IDOR, quota, storage access và cleanup trước khi release.

## 17. Kiểm thử bảo mật data export

Chỉ kiểm thử tài khoản, tenant, data store và destination được phê duyệt. Dùng dữ liệu tổng hợp hoặc dữ liệu thử nghiệm; không dùng dữ liệu cá nhân thật nếu không cần thiết.

### 17.1. Ma trận kiểm thử

| Hạng mục | Tình huống | Kết quả mong đợi |
|---|---|---|
| Authentication | Request không có danh tính hợp lệ | Bị từ chối |
| Tenant isolation | User tenant A yêu cầu dữ liệu tenant B | Không trả dữ liệu B |
| Row authorization | User yêu cầu record ngoài quyền | Record bị loại hoặc request bị từ chối theo policy |
| Column authorization | User không được xem field restricted | Field không xuất hiện trong artifact |
| IDOR | User đổi job ID hoặc file ID | Không truy cập được job của người khác |
| Filter tampering | Client sửa tenant, owner hoặc scope | Server giữ scope đã xác minh |
| Query injection | Filter/sort chứa input độc hại | Query an toàn, không thay đổi cấu trúc |
| Bulk limits | Yêu cầu vượt record/size quota | Bị giới hạn hoặc từ chối |
| Concurrency | Tạo nhiều export cùng lúc | Rate limit và queue bảo vệ hệ thống |
| Async authorization | Quyền bị thu hồi khi job đang chạy | Job/download tuân theo policy đã định |
| Worker identity | Worker truy cập data store ngoài nhiệm vụ | Bị từ chối |
| Storage privacy | Truy cập staging object trực tiếp | Không public; cần quyền hợp lệ |
| Signed URL | URL hết hạn hoặc object khác | Không tải được |
| URL leakage | Link xuất hiện trong log/referrer | Token không bị ghi lộ |
| CSV formula | Cell chứa công thức hoặc ký tự điều khiển | Được xuất dưới dạng text an toàn |
| XLSX | Input chứa chuỗi công thức | Không tạo formula cell ngoài ý muốn |
| HTML/PDF | Nội dung có markup hoặc dữ liệu bị che | Output được sanitize/redact thật |
| Encryption | File và transfer | Được mã hóa theo policy |
| Audit | Request, approval, download, delete | Có thể truy vết đầy đủ |
| Retention | File hết hạn | Object và bản sao xử lý theo lifecycle |
| Cancellation | Job bị hủy khi đang chạy | Worker dừng và file tạm được dọn |
| External destination | Client chỉ định host không được phép | Không gửi dữ liệu tới host đó |

### 17.2. Kiểm thử tenant isolation

Tạo hai tenant thử nghiệm với record và marker riêng. Dùng actor của tenant A gọi mọi endpoint, filter, report và download path của tenant B. Kiểm tra cả response trực tiếp, file bất đồng bộ, cache, queue, object storage và link chia sẻ.

### 17.3. Kiểm thử quyền theo thời gian

Tạo job hợp lệ, sau đó thu hồi quyền hoặc membership trước khi job hoàn tất hoặc trước khi download. Xác minh hành vi theo policy: hủy, chặn download hoặc yêu cầu phê duyệt lại. Không để quyền cũ được giữ vô thời hạn chỉ vì job đã được tạo.

### 17.4. Kiểm thử file output

Dùng fixture có chuỗi công thức, HTML, Unicode, dấu phân cách, newline, dữ liệu nhúng và metadata. Mở bằng phần mềm đích được hỗ trợ để xác minh nội dung hiển thị đúng và không thực thi hành vi ngoài ý muốn.

## 18. Giám sát và ứng phó sự cố export

### 18.1. Tín hiệu bất thường

- User tạo nhiều export hoặc yêu cầu toàn bộ dữ liệu ngoài baseline.
- Một account xuất nhiều tenant hoặc phạm vi dữ liệu không phù hợp.
- Record count hoặc file size tăng đột biến.
- Export được yêu cầu từ IP, thiết bị hoặc thời điểm bất thường.
- Job worker truy cập data store ngoài phạm vi.
- File được tải nhiều lần hoặc từ nguồn không mong đợi.
- Signed URL được dùng sau khi actor bị thu hồi quyền.
- Destination mới hoặc email recipient ngoài allowlist.
- Export job đọc dữ liệu restricted nhưng không có approval.
- File tạm hoặc artifact tồn tại sau expiry.

### 18.2. Khi nghi ngờ dữ liệu bị xuất trái phép

1. Xác định export ID, actor, tenant, job, worker và artifact digest.
2. Dừng job hoặc chặn download link còn hiệu lực theo khả năng hệ thống.
3. Xác định source data, row/field scope và classification.
4. Xác định người nhận, số lần tải, destination và bản sao đã tạo.
5. Bảo toàn audit log, query metadata, storage log và approval record.
6. Thu hồi credential hoặc integration có liên quan.
7. Xác định file có chứa dữ liệu của tenant khác hoặc field ngoài policy không.
8. Xóa hoặc cách ly artifact và bản sao thuộc quyền kiểm soát.
9. Thực hiện quy trình thông báo sự cố dữ liệu theo policy và nghĩa vụ áp dụng.
10. Sửa authorization, query, worker permission hoặc destination control.
11. Kiểm thử lại đường export và xác nhận cleanup.
12. Cập nhật inventory, risk register và owner.

Không chỉ xóa file trong bucket rồi kết luận dữ liệu đã được thu hồi. Người nhận có thể đã tải file xuống thiết bị hoặc chuyển tiếp; cần xác định phạm vi thực tế và xử lý theo quy trình sự cố dữ liệu.

## 19. Những sai lầm thường gặp

- **Chỉ kiểm tra quyền ở UI:** API hoặc download endpoint có thể bị gọi trực tiếp.
- **Tin tenant ID do client gửi:** tạo cơ hội truy xuất dữ liệu chéo tenant.
- **Dùng quyền database quá rộng cho worker:** một job có thể đọc dữ liệu ngoài phạm vi.
- **Không kiểm tra quyền lúc download:** quyền cũ tiếp tục tồn tại sau khi user bị thu hồi.
- **Dùng signed URL dài hạn:** link bị chia sẻ có thể tiếp tục hoạt động.
- **Đặt file export public:** người biết URL hoặc object key có thể tải dữ liệu.
- **Xuất toàn bộ field:** vô tình đưa secret, PII hoặc metadata nội bộ vào file.
- **Không giới hạn bulk export:** một tài khoản có thể trích xuất lượng dữ liệu lớn.
- **Nối SQL từ input:** tạo SQL injection hoặc query scope ngoài dự kiến.
- **Tạo CSV thủ công:** dữ liệu có thể phá cấu trúc hoặc kích hoạt formula.
- **Che PDF bằng lớp phủ:** nội dung gốc vẫn có thể được trích xuất.
- **Không dọn file tạm:** dữ liệu nhạy cảm tồn tại ngoài thời hạn.
- **Không audit download:** không biết ai thực sự nhận file.
- **Tin xóa object là xóa hết bản sao:** version, replica, backup hoặc file tải về vẫn có thể tồn tại.
- **Không review scheduled export:** recipient hoặc destination đã lỗi thời vẫn nhận dữ liệu.

## 20. Checklist thiết kế và vận hành

Trước khi phát hành chức năng export, hãy kiểm tra:

- [ ] Mục đích, owner, actor và recipient được xác định.
- [ ] Data classification và tenant scope được xác minh.
- [ ] Row-level và column-level authorization được áp dụng phía server.
- [ ] Client không thể mở rộng scope bằng tenant ID, filter hoặc object key.
- [ ] Bulk export có quota, rate limit và approval theo rủi ro.
- [ ] Query dùng parameterized values và allowlist cho identifier/sort.
- [ ] Export lớn dùng job bất đồng bộ với worker identity riêng.
- [ ] Job payload không chứa query tùy ý hoặc secret.
- [ ] Quyền được kiểm tra khi tạo job và khi download.
- [ ] Có cancellation, idempotency, timeout và retry limit.
- [ ] Temporary storage và object storage là private, có encryption.
- [ ] Download link có scope hẹp và thời hạn phù hợp.
- [ ] CSV/XLSX được bảo vệ khỏi formula injection.
- [ ] HTML/PDF được encode, sanitize hoặc redact đúng cách.
- [ ] Log không chứa payload, secret hoặc bearer URL.
- [ ] Audit ghi request, approval, job, download và deletion.
- [ ] File có expiry, retention và cleanup policy.
- [ ] Export tới bên thứ ba có destination allowlist và owner.
- [ ] Scheduled recipient và integration được review định kỳ.
- [ ] Inventory bao gồm endpoint, source, worker, destination và data fields.
- [ ] Có kiểm thử IDOR, tenant isolation, quota, file format và cleanup.
- [ ] Có quy trình ứng phó khi dữ liệu bị xuất trái phép.

## 21. Ví dụ thực hành: xuất báo cáo khách hàng dạng CSV

Giả sử ứng dụng SaaS cho phép quản trị viên tenant xuất danh sách khách hàng để đối soát. File gồm customer ID, tên hiển thị, trạng thái, ngày tạo và một phần mã tham chiếu.

### 21.1. Xác định scope

1. Actor phải đăng nhập và có quyền customer.export trong tenant.
2. Tenant được lấy từ membership đã xác minh.
3. Chỉ record thuộc tenant đó và thỏa điều kiện visibility được truy vấn.
4. Field allowlist chỉ gồm các trường phục vụ đối soát.
5. Không xuất email đầy đủ, số định danh, token, password hash hoặc free-text không cần thiết.
6. Date range và số record có giới hạn.

### 21.2. Xử lý job

1. API tạo job record với actor, tenant, purpose và filter version.
2. Queue chỉ mang job ID.
3. Worker có identity riêng, chỉ đọc view dữ liệu đã giới hạn.
4. Worker ghi file vào private staging object theo key ngẫu nhiên.
5. CSV serializer xử lý quoting và formula-safe text.
6. Validator kiểm tra số cột, số record, encoding, size và classification.
7. Artifact được mã hóa và gắn hash với job.

### 21.3. Download

1. Người dùng truy cập download endpoint bằng session hợp lệ.
2. Server kiểm tra job thuộc tenant, quyền hiện tại, trạng thái Ready và expiry.
3. Server phát signed URL ngắn hạn cho đúng object hoặc stream qua gateway.
4. Download event được ghi mà không lưu bearer URL.
5. File tự hết hạn và object lifecycle xóa artifact cùng bản sao tạm.

### 21.4. Kiểm thử

- User tenant A không thể xuất record tenant B.
- Thay job ID không cho tải file của người khác.
- Thu hồi customer.export trước download thì file không còn được phát hành theo policy.
- Dữ liệu bắt đầu bằng dấu bằng được xuất thành text, không tạo công thức.
- URL hết hạn không tải được.
- Worker không đọc được bảng hoặc bucket ngoài phạm vi.
- Audit có actor, tenant, job, record count, digest và download result.

Ví dụ này cho thấy export an toàn không chỉ là tạo một file đúng định dạng. Cần duy trì authorization và tenant scope từ truy vấn nguồn đến lúc người nhận tải artifact.

## 22. Tự kiểm tra

1. Vì sao quyền xem dữ liệu không mặc nhiên đồng nghĩa quyền bulk export?
2. Vì sao phải xác minh quyền ở cả lúc tạo job và lúc tải file?
3. Row-level và column-level authorization bảo vệ những gì?
4. Signed URL cần được xem như credential vì lý do nào?
5. CSV formula injection xảy ra khi nào và cách giảm thiểu ra sao?
6. Vì sao worker export không nên dùng database admin credential?
7. Xóa object có bảo đảm mọi bản sao export biến mất không?
8. Cần ghi những sự kiện nào để truy vết một lần export?
9. Làm thế nào để phát hiện và ngăn export chéo tenant?

Data export là đường đưa dữ liệu ra khỏi các kiểm soát truy cập thông thường của data store. Thiết kế an toàn cần xác minh actor, tenant, row và field; giảm dữ liệu theo mục đích; giới hạn query và worker; bảo vệ staging storage và download link; xử lý an toàn định dạng đầu ra; đồng thời audit, expiry và xóa bản sao. Khi inventory kết nối endpoint, nguồn dữ liệu, worker, recipient và destination, tổ chức có thể nhìn thấy toàn bộ đường đi của dữ liệu và phát hiện export vượt phạm vi trước khi trở thành sự cố rò rỉ.
