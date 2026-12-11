# Thiết lập thời hạn lưu và quyền tải test artifact

Test artifact là bằng chứng được tạo ra trong quá trình kiểm thử: log, report, trace, screenshot, video, request/response đã làm sạch dữ liệu, coverage, dump chẩn đoán, package kiểm thử và manifest của lần chạy. Những artifact này giúp tái hiện failure, phân tích defect, chứng minh điều kiện release và truy vết thay đổi. Tuy nhiên, chúng cũng có thể chứa dữ liệu cá nhân, token, thông tin nội bộ, payload nhạy cảm hoặc file thực thi. Lưu vô thời hạn làm tăng chi phí và rủi ro; cho phép tải quá rộng có thể làm lộ dữ liệu ngoài phạm vi công việc.

Một chính sách tốt phải xác định **artifact nào được lưu, lưu trong bao lâu, ai được xem metadata, ai được tải nội dung, cách ghi nhận truy cập và cách xóa khi hết hạn**. Thời hạn cần dựa trên mục đích sử dụng, mức độ nhạy cảm, vòng đời release, yêu cầu audit và nghĩa vụ pháp lý của tổ chức. Quyền tải phải được kiểm tra ở thời điểm tải, không chỉ ở thời điểm người dùng mở trang kết quả.

Bài viết trình bày cách phân loại artifact, thiết kế retention policy, quản lý vòng đời lưu trữ, phân quyền theo vai trò và phạm vi, bảo vệ link tải, mã hóa, kiểm tra tính toàn vẹn, bảo vệ dữ liệu nhạy cảm, audit download và tích hợp các quy tắc vào CI/CD.

## 1. Vì sao cần quản lý retention và quyền tải?

Artifact hỗ trợ nhiều công việc khác nhau. Developer có thể cần log để debug một test vừa fail; QA cần report để xác minh regression; release manager cần evidence của release; security hoặc auditor có thể cần hồ sơ trong thời gian dài hơn. Không phải mọi artifact đều có cùng giá trị hoặc cần cùng quyền truy cập.

Nếu không có chính sách rõ ràng, thường xuất hiện các vấn đề:

- Log và screenshot tích lũy vô hạn, tăng chi phí lưu trữ.
- Artifact quan trọng bị xóa quá sớm, không còn evidence khi defect được phát hiện muộn.
- Link tải được chia sẻ rộng hoặc không hết hạn.
- Người chỉ cần xem trạng thái run lại có quyền tải toàn bộ payload.
- Artifact từ môi trường test chứa token hoặc dữ liệu thật.
- Không biết ai đã tải hoặc xuất dữ liệu.
- File bị thay thế hoặc hỏng nhưng không có checksum để phát hiện.
- Bản sao trong backup, cache hoặc object replica vẫn còn sau khi xóa bản chính.

Retention và access control cần được thiết kế cùng nhau. Lưu lâu hơn không tự động làm evidence đáng tin hơn; chỉ người có mục đích hợp lệ mới nên truy cập, và nội dung phải có nguồn gốc, integrity và thời hạn rõ ràng.

## 2. Xác định test artifact và mục đích sử dụng

Trước khi đặt thời hạn, lập danh mục các loại artifact mà hệ thống tạo ra. Cùng một test run có thể tạo nhiều file có mức nhạy cảm và giá trị khác nhau.

| Nhóm artifact | Ví dụ | Mục đích chính |
|---|---|---|
| Execution summary | Kết quả suite, pass/fail, duration | Theo dõi run và release gate. |
| Test report | JUnit XML, HTML report, coverage report | Phân tích kết quả và xu hướng. |
| Diagnostic log | Runner log, application log, stack trace | Điều tra failure. |
| UI evidence | Screenshot, video, DOM snapshot | Tái hiện lỗi giao diện. |
| API evidence | Request/response, headers, trace | Điều tra contract và service behavior. |
| Event evidence | Message payload, offset, consumer trace | Phân tích xử lý bất đồng bộ. |
| Test data evidence | Fixture manifest, seed, generated input | Tái lập precondition. |
| Build/test package | Binary, container image, test bundle | Tái chạy hoặc xác minh artifact. |
| Security evidence | Scan report, access test result | Chứng minh kiểm soát bảo mật. |
| Run manifest | Commit, environment, versions, checksums | Truy vết nguồn gốc và cấu hình. |

### 2.1. Artifact gốc và metadata

Metadata thường ít nhạy cảm và nhỏ hơn nội dung artifact, nhưng vẫn có thể tiết lộ tên service, branch, ticket hoặc cấu trúc hệ thống. Phân loại riêng metadata và binary/log body để cấp quyền phù hợp.

### 2.2. Artifact cần tái lập và artifact chỉ phục vụ chẩn đoán

Run manifest, test version và release evidence có thể cần lưu lâu để giải thích kết quả lịch sử. Screenshot tạm thời hoặc verbose debug log có thể chỉ hữu ích trong thời gian triage. Đừng áp một thời hạn duy nhất cho mọi file.

### 2.3. Artifact có thể chứa executable content

Test package, script, browser recording hoặc archive có thể chứa nội dung thực thi. Kiểm soát tải và quét file phù hợp trước khi phân phối; không coi mọi artifact là tài liệu vô hại.

## 3. Phân loại mức độ nhạy cảm

Retention policy cần xét loại dữ liệu bên trong artifact, không chỉ tên file.

### 3.1. Phân loại gợi ý

- **Public:** tài liệu được phép công khai, không chứa thông tin nội bộ.
- **Internal:** log hoặc report chỉ dành cho nhân viên/nhóm có liên quan.
- **Confidential:** dữ liệu kiến trúc, payload nghiệp vụ, thông tin khách hàng đã được bảo vệ hoặc chi tiết security.
- **Restricted:** credential, token, khóa, dữ liệu cá nhân nhạy cảm hoặc nội dung có yêu cầu truy cập đặc biệt.

Tên cấp phân loại phải khớp taxonomy bảo mật của tổ chức. Bảng trên chỉ là cách diễn đạt khái niệm, không thay thế chính sách nội bộ.

### 3.2. Phân loại theo nguồn tạo

Ghi artifact được tạo từ môi trường nào: local, CI, staging, pre-production hay production-like. Một screenshot từ test tenant tổng hợp có thể có mức nhạy cảm thấp hơn trace chứa dữ liệu được sao chép từ hệ thống thật.

### 3.3. Phân loại theo nội dung thực tế

Một file test.log có thể chứa Authorization header hoặc SQL bind values. Không thể suy mức nhạy cảm chỉ từ extension hoặc folder. Dùng secret scanning, pattern detection và quy tắc redaction trước khi upload.

### 3.4. Không hạ cấp phân loại chỉ vì đã nén

ZIP, HAR, video, trace bundle hoặc database dump vẫn giữ nguyên mức nhạy cảm của nội dung bên trong. Archive cần được phân loại theo nội dung có mức nhạy cảm cao nhất hoặc theo policy tổng hợp đã định nghĩa.

## 4. Thiết kế retention policy theo mục đích

Retention là khoảng thời gian artifact được giữ và có thể truy xuất theo chính sách. Mỗi loại artifact cần có mục đích, owner, thời hạn và hành động khi hết hạn.

### 4.1. Những câu hỏi phải trả lời

- Artifact phục vụ debug, regression, release evidence hay audit?
- Failure có thể được báo cáo muộn sau bao lâu?
- Release có support/warranty window nào?
- Có yêu cầu lưu trữ theo hợp đồng hoặc pháp luật không?
- Artifact có chứa dữ liệu nhạy cảm không?
- Có bản thay thế hoặc bản tổng hợp đủ dùng không?
- Khi hết hạn, xóa ngay hay chuyển sang archive?
- Có legal hold hoặc incident investigation đang áp dụng không?

### 4.2. Không dùng một con số cho toàn bộ artifact

Log verbose, screenshot, report tổng hợp và release manifest có giá trị khác nhau. Đặt retention theo nhóm, rồi có thể tinh chỉnh theo môi trường, độ nhạy cảm và criticality.

### 4.3. Ví dụ bảng retention

Các khoảng dưới đây chỉ là ví dụ để minh họa cách cấu hình; tổ chức phải thay bằng thời hạn đã được Security, Legal, QA và owner dữ liệu phê duyệt.

| Loại | Ví dụ thời hạn | Hành động sau hạn |
|---|---:|---|
| Log debug của PR | 14 ngày | Xóa tự động. |
| Screenshot/video chẩn đoán | 30 ngày | Xóa, trừ khi gắn với defect đang mở. |
| Nightly test report | 90 ngày | Xóa artifact chi tiết, giữ metric tổng hợp nếu cần. |
| Release evidence và manifest | Theo vòng đời hỗ trợ/audit đã duyệt | Chuyển archive hoặc giữ theo policy. |
| Security investigation evidence | Theo case và legal/security hold | Chỉ xóa sau khi owner xác nhận. |

Không sao chép các con số này vào production policy nếu chưa được phê duyệt. Thời hạn có thể khác theo jurisdiction, hợp đồng, sản phẩm và loại dữ liệu.

### 4.4. Retention tối thiểu và tối đa

Một policy có thể quy định thời hạn tối thiểu để bảo đảm điều tra, đồng thời đặt thời hạn tối đa để tránh lưu quá lâu. Nếu hai nghĩa vụ xung đột, áp dụng quy trình exception/legal hold có owner, không tự chọn thời hạn tùy ý.

### 4.5. Retention theo môi trường và loại run

PR, nightly, release candidate, production verification và security test có thể cần retention khác nhau. Một run được dùng làm release evidence không nên bị xóa theo lịch ngắn của PR debug log.

## 5. Xác định thời điểm bắt đầu tính retention

Cần quy định rõ đồng hồ retention bắt đầu từ thời điểm nào.

### 5.1. Các mốc thường dùng

- Artifact creation time: thời điểm file được tạo.
- Upload completion time: thời điểm file được lưu thành công.
- Run completion time: thời điểm test run kết thúc.
- Release publication time: thời điểm release được phát hành.
- Case closure time: thời điểm defect/security case đóng.

Với log theo attempt, thời điểm upload có thể khác thời điểm tạo. Với release evidence, ngày phát hành hoặc ngày kết thúc support có thể phù hợp hơn.

### 5.2. Dùng timestamp chuẩn

Lưu timestamp UTC, giữ timezone/offset nguồn nếu cần hiển thị. Đồng bộ clock của runner và storage để tránh artifact bị xóa sớm do thời gian sai.

### 5.3. Không reset retention khi tải xuống

Một lượt download không nên tự động kéo dài retention nếu policy không quy định. Nếu cần gia hạn, tạo retention extension có lý do, người duyệt và ngày hết hạn mới.

### 5.4. Artifact được tạo lại

Rerun tạo artifact mới với run/attempt identity mới. Không ghi đè file của attempt trước; nếu artifact được thay thế, giữ quan hệ giữa bản cũ và bản mới theo retention policy.

## 6. Quản lý vòng đời lưu trữ

Artifact thường đi qua các trạng thái từ tạo, upload, sử dụng, archive đến xóa.

### 6.1. Lifecycle cơ bản

~~~text
Created
   |
   v
Scanned and classified
   |
   v
Uploaded with manifest/checksum
   |
   v
Available under access policy
   |
   +------> Active investigation / legal hold
   |                    |
   |                    v
   |               Retention review
   v
Retention deadline reached
   |
   v
Expired / download disabled
   |
   v
Deletion from primary storage and replicas
   |
   v
Deletion recorded in audit log
~~~

### 6.2. Trạng thái artifact

Có thể dùng các trạng thái như UPLOADING, AVAILABLE, QUARANTINED, ARCHIVED, EXPIRED, DELETION_PENDING và DELETED. Trạng thái phải phản ánh khả năng truy cập thực tế.

### 6.3. Upload chưa hoàn tất

Không công bố artifact khi upload chưa hoàn tất hoặc checksum chưa xác minh. File dở dang nên ở vùng staging với quyền hạn chế và được dọn theo timeout riêng.

### 6.4. Archive

Archive dành cho evidence cần giữ lâu nhưng ít truy cập. Cần ghi rõ thời gian phục hồi, chi phí retrieval và ai có quyền yêu cầu restore. Không dùng archive như một cách né retention deadline.

### 6.5. Xóa khỏi mọi bản sao

Xóa bản chính chưa chắc đã xóa cache, replica, backup hoặc export. Lifecycle policy cần xác định thời gian tồn tại của từng bản sao và cách xử lý khi backup được phục hồi.

## 7. Thiết kế quyền xem và tải artifact

Quyền truy cập nên được phân tách theo hành động. Người xem trạng thái run không nhất thiết cần tải log hoặc payload.

### 7.1. Tách các quyền

- View run metadata.
- View test summary/report.
- Download diagnostic log.
- Download screenshot/video.
- Download raw request/response hoặc payload.
- Export release evidence bundle.
- Manage retention/hold.
- Delete hoặc restore artifact.
- Grant/revoke access.

Mỗi quyền có thể được cấp cho vai trò khác nhau. Không dùng một quyền artifact_access bao trùm mọi hành động nếu dữ liệu có mức nhạy cảm khác nhau.

### 7.2. RBAC và ABAC

RBAC gán quyền theo vai trò như developer, QA, release manager, security investigator hoặc storage administrator. ABAC bổ sung điều kiện theo project, repository, environment, classification, run ownership và case assignment.

Ví dụ: QA của project A có thể tải screenshot của run thuộc project A nhưng không được tải raw payload restricted của project B.

### 7.3. Least privilege và default deny

Mặc định từ chối nếu không có rule cho phép. Cấp quyền tối thiểu theo project/run/artifact và thời hạn cần thiết. Tránh cấp quyền bucket-wide hoặc organization-wide chỉ để giải quyết một yêu cầu tải file.

### 7.4. Tách owner và administrator

Artifact owner chịu trách nhiệm mục đích, phân loại và retention. Storage administrator vận hành nền tảng nhưng không mặc nhiên có quyền đọc mọi nội dung. Truy cập quản trị cần được giới hạn và audit.

### 7.5. Quyền nhóm và quyền cá nhân

Ưu tiên group/role được quản lý tập trung để dễ thu hồi khi nhân sự đổi nhóm. Quyền cấp trực tiếp cho cá nhân cần có lý do và ngày hết hạn.

## 8. Kiểm tra quyền tại thời điểm download

Việc người dùng nhìn thấy nút tải không chứng minh họ còn quyền tải. Server phải xác minh quyền khi yêu cầu nội dung.

### 8.1. Authorization ở server

Khi nhận download request, kiểm tra:

- Người dùng đã xác thực.
- Người dùng có quyền với project/run/artifact.
- Artifact còn AVAILABLE và chưa hết hạn.
- Classification cho phép vai trò đó tải.
- Không có legal/security hold hoặc access restriction chặn tải.
- Request không vượt quota hoặc policy export.

Không dựa vào kiểm tra JavaScript hoặc ẩn nút trên giao diện.

### 8.2. Tách metadata khỏi nội dung

Có thể cho phép nhiều vai trò xem tên artifact, thời điểm, test ID và trạng thái, nhưng chỉ nhóm hẹp hơn được tải raw payload. Metadata cũng cần được giới hạn nếu nó tiết lộ cấu trúc nội bộ.

### 8.3. Thu hồi quyền

Nếu người dùng rời project hoặc case được đóng, quyền cần bị thu hồi theo policy. Download endpoint phải kiểm tra trạng thái quyền mới thay vì dựa vào session cũ quá lâu.

### 8.4. Chia sẻ giữa nhóm

Nếu cần chia sẻ evidence với một nhóm khác, cấp quyền có phạm vi và thời hạn rõ ràng. Không chuyển file sang public share hoặc gửi link không kiểm soát chỉ để tránh quy trình access request.

## 9. Bảo vệ signed URL và link tải tạm thời

Signed URL thường dùng để tải file từ object storage mà không phải proxy toàn bộ bytes qua ứng dụng. Đây là một capability URL: ai có URL hợp lệ có thể thực hiện hành động được ký trong thời hạn cho phép.

### 9.1. Chỉ cấp URL sau khi authorization

Backend xác thực user và kiểm tra quyền trước, sau đó mới ký URL cho đúng object. Không tạo URL rộng cho toàn bucket hoặc prefix.

### 9.2. Giới hạn URL

Signed URL nên:

- Chỉ áp dụng cho một object hoặc một hành động cụ thể.
- Có thời hạn ngắn theo nhu cầu download.
- Chỉ cho phép HTTP method cần thiết.
- Không cho phép ghi/xóa nếu chỉ cần đọc.
- Dùng content disposition phù hợp.
- Không vượt qua trạng thái expired hoặc access revocation nếu kiến trúc cho phép kiểm tra lại.

Thời hạn cụ thể phải dựa trên kích thước file, tốc độ tải và policy. Link càng dài càng tăng thời gian có thể bị sử dụng trái phép.

### 9.3. URL là bearer secret

Không ghi toàn bộ signed URL vào application log, analytics, ticket hoặc chat. Tránh đưa URL vào referrer hoặc trang có third-party script. Khi cần audit, ghi object ID và grant ID thay vì token chữ ký.

### 9.4. Hạn chế chia sẻ và tái sử dụng

Nếu nền tảng hỗ trợ, ràng buộc URL với method, object, content disposition và điều kiện mạng phù hợp. Với dữ liệu restricted, cân nhắc download proxy có xác thực liên tục thay vì URL bearer.

### 9.5. Thu hồi và hết hạn

Một số signed URL không thể thu hồi riêng sau khi phát hành; khi đó phải dùng expiry ngắn, rotate/revoke credential hoặc cơ chế download gateway có kiểm tra quyền mỗi lần. Đừng hứa rằng xóa quyền người dùng sẽ lập tức vô hiệu hóa URL đã phát hành nếu storage không hỗ trợ.

## 10. Bảo vệ nội dung khi lưu và truyền

Quyền tải là một lớp; mã hóa và phân vùng lưu trữ là các lớp bảo vệ khác.

### 10.1. Encryption in transit

Dùng TLS cho upload, download và giao tiếp giữa service với object storage. Không tắt certificate validation để khắc phục lỗi kết nối.

### 10.2. Encryption at rest

Mã hóa object, metadata store và backup. Dùng key management tập trung, giới hạn quyền sử dụng key và có quy trình rotation.

### 10.3. Tách vùng lưu trữ

Phân vùng theo môi trường, project hoặc classification khi cần. Artifact restricted không nên dùng chung access policy với log public/internal thông thường.

### 10.4. Tenant isolation

Đảm bảo object key, namespace và authorization không cho phép đoán ID để truy cập artifact của tenant/project khác. Kiểm tra cả API list, preview, download và export.

### 10.5. Quản lý key và credential

Không đặt storage key hoặc service credential trong test artifact. Dùng workload identity/short-lived credential cho runner và service. Key rotation cần bảo đảm artifact cũ vẫn đọc được trong thời hạn hợp lệ.

## 11. Bảo vệ dữ liệu nhạy cảm trong artifact

Test environment có thể chứa dữ liệu giống production, vì vậy log và screenshot phải được xử lý như dữ liệu có thể nhạy cảm.

### 11.1. Redact trước khi upload

Che token, password, cookie, Authorization header, private key, email/phone và identifier cá nhân theo policy. Ưu tiên redaction ở nguồn tạo log để secret không đi vào storage ngay từ đầu.

### 11.2. Không tin rằng test data luôn giả

Staging có thể được refresh từ production hoặc dùng account thật. Phân loại theo nội dung và nguồn dữ liệu, không chỉ theo tên môi trường.

### 11.3. Raw payload và bản đã làm sạch

Nếu cần giữ raw payload để điều tra, lưu trong vùng restricted với quyền và retention riêng. Tạo bản redacted để chia sẻ rộng hơn. Hai bản cần có liên kết và checksum riêng.

### 11.4. Secret scanning

Quét artifact và archive trước khi chuyển sang trạng thái AVAILABLE. Nếu phát hiện credential, giữ file trong vùng cách ly, hạn chế tải, tạo incident và rotate/revoke secret theo quy trình.

### 11.5. Screenshot và video

UI artifact có thể hiển thị tên, địa chỉ, account, email, session token hoặc nội dung clipboard. Cần mask field nhạy cảm, giới hạn viewport và kiểm tra trước khi upload.

### 11.6. Không redaction bằng cách chỉ che tên file

Đổi tên file không xóa dữ liệu bên trong. Redaction phải thay đổi nội dung và được xác minh bằng scan hoặc review phù hợp.

## 12. Kiểm tra tính toàn vẹn và nguồn gốc artifact

Một artifact chỉ có giá trị làm evidence nếu biết nó được tạo từ run nào và không bị thay đổi ngoài ý muốn.

### 12.1. Checksum

Tính SHA-256 hoặc thuật toán được tổ chức chấp nhận khi upload. Lưu checksum trong manifest và xác minh sau download hoặc restore.

### 12.2. Manifest

Manifest nên chứa:

- Artifact ID và object key.
- Run ID, test ID và attempt ID.
- Repository, commit và build digest.
- Environment và runner image.
- Test suite/config/data revision.
- Created/uploaded timestamp.
- File size, media type và checksum.
- Classification, retention policy và expiry.
- Upload/scanning status.

### 12.3. Provenance

Ghi nguồn tạo và actor/service identity. Artifact cần liên kết với test execution thực tế; không chỉ dựa vào tên file có thể bị trùng.

### 12.4. Immutable release evidence

Với release evidence, có thể dùng storage retention lock hoặc immutable object versioning theo policy. Nếu cần correction, tạo artifact revision mới và giữ liên kết với bản trước; không âm thầm thay nội dung.

### 12.5. Integrity khi download

Client hoặc gateway có thể xác minh checksum sau khi tải. Nếu không khớp, đánh dấu download integrity failure, không sử dụng file như evidence và tạo incident kỹ thuật.

## 13. Audit log cho xem, tải, chia sẻ và xóa

Cần biết ai đã truy cập artifact, hành động nào được thực hiện và trong ngữ cảnh nào.

### 13.1. Sự kiện cần ghi

- View metadata.
- Preview hoặc stream.
- Download bắt đầu/kết thúc.
- Export bundle.
- Signed URL được cấp.
- Access denied.
- Permission grant/revoke.
- Retention extension hoặc legal hold.
- Archive, restore và delete.

### 13.2. Trường audit

Ghi user/service identity, action, artifact/run ID, project, timestamp, outcome, grant ID, source context và policy revision. Không ghi secret, signed URL đầy đủ hoặc payload nhạy cảm vào audit event.

### 13.3. Audit phải được bảo vệ

Người dùng có quyền tải artifact không nên có quyền sửa/xóa audit log tương ứng. Dùng append-only hoặc cơ chế chống sửa đổi theo yêu cầu của tổ chức.

### 13.4. Theo dõi hành vi bất thường

Cảnh báo khi có download hàng loạt, tải ngoài giờ bất thường, access denied lặp lại, export restricted artifact hoặc signed URL được sử dụng từ ngữ cảnh bất thường.

### 13.5. Audit retention riêng

Audit log có thể cần thời hạn lưu khác artifact. Xác định riêng policy cho log truy cập và log nội dung; xóa artifact không có nghĩa xóa audit record cần thiết để chứng minh việc xóa.

## 14. Legal hold, defect investigation và ngoại lệ retention

Một artifact đã đến hạn có thể cần giữ lại nếu đang liên quan đến incident, defect nghiêm trọng, audit hoặc yêu cầu pháp lý.

### 14.1. Legal/security hold

Hold phải gắn với case ID, phạm vi object, người phê duyệt, lý do, thời điểm bắt đầu và điều kiện kết thúc. Chỉ giữ những artifact cần thiết cho case.

### 14.2. Defect đang mở

Nếu artifact hỗ trợ defect chưa đóng, có thể gia hạn theo policy. Gia hạn cần owner và ngày review; không để mọi failure tự động giữ artifact vô hạn.

### 14.3. Hold không mở rộng quyền tải

Việc giữ artifact lâu hơn không có nghĩa nhiều người được truy cập hơn. Access policy vẫn áp dụng và có thể cần hạn chế chặt hơn trong điều tra.

### 14.4. Release và audit evidence

Nếu release evidence phải lưu theo support/audit window, liên kết retention với release record. Khi release được supersede, không tự động xóa evidence cũ nếu nghĩa vụ lưu trữ vẫn còn.

### 14.5. Kết thúc hold

Khi case đóng, owner xác nhận hold có thể được gỡ. Artifact trở lại retention schedule ban đầu hoặc được xóa nếu thời hạn đã qua và không còn căn cứ lưu.

## 15. Xóa artifact an toàn khi hết hạn

Expiration phải là một quy trình có thể kiểm chứng, không chỉ là việc ẩn file khỏi giao diện.

### 15.1. Disable download trước khi xóa

Khi artifact hết hạn, chuyển sang EXPIRED và từ chối download mới. Sau đó chạy deletion workflow theo policy, trừ trường hợp hold.

### 15.2. Xóa object và bản sao

Xác định cách xóa ở primary storage, replica, cache, CDN, export, backup và archive. Backup có thể có chu kỳ hết hạn riêng; policy phải nói rõ thời gian cuối cùng dữ liệu biến mất.

### 15.3. Xóa idempotent

Deletion job có thể chạy lại sau lỗi. Nó cần xử lý object đã xóa, retry có giới hạn và ghi trạng thái từng bước để không tạo kết quả sai.

### 15.4. Tombstone và audit

Sau khi xóa nội dung, có thể giữ tombstone/metadata tối thiểu như artifact ID, deletion time, policy và checksum nếu quy định cho phép. Tombstone không được chứa lại payload nhạy cảm.

### 15.5. Xác minh xóa

Kiểm tra object không còn truy cập được qua API, direct URL, replica và export path. Report deletion completion và exception còn tồn tại.

### 15.6. Xóa nhầm

Nếu artifact cần phục hồi và backup còn trong thời hạn, thực hiện restore có phê duyệt, audit và kiểm tra quyền trước khi mở lại download.

## 16. Tích hợp retention và access control vào CI/CD

Không nên phụ thuộc vào người upload nhớ đặt expiry hoặc tự chọn quyền đúng. Pipeline cần áp policy mặc định.

### 16.1. Upload pipeline

1. Runner tạo artifact và manifest.
2. Redaction/secret scan chạy trước upload hoặc trước khi publish.
3. Artifact được upload vào staging/quarantine area.
4. Checksum, file size và media type được xác minh.
5. Classification và retention policy được áp dụng.
6. Chỉ artifact đạt kiểm tra mới chuyển sang AVAILABLE.
7. Access policy được gắn theo project/run/classification.

### 16.2. Quyền của CI runner

Runner chỉ có quyền upload vào prefix của run/project được cấp. Nó không nên có quyền đọc toàn bộ artifact, thay đổi retention lock hoặc xóa evidence của run khác.

### 16.3. Artifact từ pull request không tin cậy

Code trong pull request có thể tạo file độc hại hoặc chứa secret. Tách credential của job untrusted, giới hạn quyền upload, scan archive và không tự động thực thi nội dung artifact khi người khác tải.

### 16.4. Release evidence

Release pipeline có thể tạo bundle gồm report, manifest, checksums và approval record. Bundle cần retention policy riêng và quyền tải cho release/audit roles.

### 16.5. Job lifecycle

CI job nên truyền run ID, commit, project, environment, artifact type và classification. Nếu thiếu metadata bắt buộc, không publish artifact vào vùng có quyền truy cập rộng.

### 16.6. Không dùng artifact storage làm kênh chia sẻ tùy tiện

Artifact store phục vụ evidence và test workflow. File chia sẻ ngoài mục đích cần qua hệ thống được phê duyệt với policy dữ liệu tương ứng.

## 17. Ví dụ cấu hình retention và access policy

Đoạn YAML dưới đây minh họa cách biểu diễn policy. Đây không phải schema chuẩn của một sản phẩm cụ thể; cần chuyển sang format và role thực tế của nền tảng.

~~~yaml
artifactPolicies:
  pr-diagnostics:
    classification: INTERNAL
    retention:
      startFrom: upload_completed_at
      duration: 14d
      onExpiry: DELETE
    access:
      metadata:
        - project_member
      download:
        - project_developer
        - project_qa
      default: DENY

  release-evidence:
    classification: CONFIDENTIAL
    retention:
      startFrom: release_published_at
      duration: approved_release_evidence_period
      onExpiry: ARCHIVE_OR_DELETE
    access:
      metadata:
        - project_member
        - release_manager
      download:
        - release_manager
        - approved_auditor
      default: DENY

download:
  signedUrl:
    enabled: true
    maxTtl: short_lived
    scope: single_object
    methods:
      - GET
  audit:
    recordGrant: true
    recordDownload: true
    redactSignedUrl: true
~~~

### 17.1. Vì sao tách policy theo loại?

PR diagnostics và release evidence có mục đích, thời hạn và audience khác nhau. Nếu cùng dùng một bucket policy rộng, rất khó bảo đảm least privilege và xóa đúng hạn.

### 17.2. Không hardcode role theo tên hiển thị

Role trong ví dụ cần ánh xạ tới identity provider hoặc authorization service. Kiểm tra group membership và project scope ở server.

### 17.3. Policy phải có version

Lưu policy revision áp dụng cho artifact. Khi thời hạn hoặc quyền thay đổi, biết artifact cũ được tạo theo quy tắc nào và có cần migration hay không.

## 18. Điều tra lỗi truy cập và tải artifact

Một download failure có thể do quyền, retention, signed URL, storage hoặc integrity. Report cần phân biệt các nguyên nhân.

| Tình huống | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| 401 Unauthorized | Session hết hạn hoặc chưa xác thực | Xác thực lại và kiểm tra identity. |
| 403 Forbidden | Không có quyền project/artifact hoặc classification không cho phép | Kiểm tra role, scope và policy decision. |
| 404 Not Found | ID sai, artifact đã xóa hoặc hệ thống che existence | Kiểm tra run manifest và lifecycle state theo quyền. |
| 410 Gone | Artifact hết hạn theo policy | Xem expiry và archive/restore eligibility. |
| 403/expired signature | Signed URL hết hạn hoặc method/object không khớp | Yêu cầu backend cấp link mới sau authorization. |
| 5xx/storage timeout | Storage hoặc network lỗi | Kiểm tra service health và retry có giới hạn. |
| Checksum mismatch | File hỏng hoặc thay đổi | Cách ly file, không sử dụng và điều tra integrity. |

Không nên trả lỗi chi tiết làm lộ sự tồn tại của artifact restricted cho người không có quyền. Logging nội bộ có thể giữ reason code chi tiết hơn response bên ngoài.

## 19. Metrics và review chính sách

Retention và access policy cần được theo dõi để biết chúng có hoạt động như thiết kế hay không.

### 19.1. Storage metrics

- Dung lượng theo project, artifact type và classification.
- Tỷ lệ artifact hết hạn đúng lịch.
- Số object quá hạn chưa xóa.
- Chi phí archive/restore.
- Số upload thất bại hoặc artifact orphan.
- Thời gian hoàn tất deletion workflow.

### 19.2. Access metrics

- Download theo vai trò/project/classification.
- Access denied và signed URL expired.
- Số grant tạm thời và grant quá hạn.
- Download hàng loạt hoặc export bất thường.
- Tỷ lệ artifact có audit record đầy đủ.

### 19.3. Data protection metrics

- Secret scan findings.
- Artifact bị quarantine.
- Số lần phát hiện PII cần redaction.
- Checksum mismatch.
- Số exception/legal hold và thời gian tồn tại.

### 19.4. Review định kỳ

Owner dữ liệu, QA, Security và Storage Platform cần review policy theo lịch hoặc khi có thay đổi pháp lý, hợp đồng, sản phẩm và kiến trúc. Kiểm tra sample artifact để xác minh thời hạn, quyền và xóa thực tế.

### 19.5. Không tối ưu storage bằng cách xóa evidence cần thiết

Giảm dung lượng là mục tiêu vận hành, nhưng không được xóa release evidence hoặc incident evidence khi còn nghĩa vụ lưu. Có thể giữ report tổng hợp và manifest lâu hơn log verbose nếu policy cho phép.

## 20. Checklist triển khai

### 20.1. Trước khi bật policy

- [ ] Inventory artifact type và nguồn tạo đã có.
- [ ] Classification dựa trên nội dung và môi trường.
- [ ] Mục đích, owner và retention start event được xác định.
- [ ] Thời hạn đã được QA, Security và owner liên quan phê duyệt.
- [ ] Legal hold và exception flow được định nghĩa.
- [ ] Metadata và download permission được tách.
- [ ] RBAC/ABAC dùng least privilege và default deny.
- [ ] Signed URL có scope và expiry phù hợp.
- [ ] Encryption và key management được cấu hình.
- [ ] Secret/PII scan và redaction được kiểm tra.

### 20.2. Trong quá trình lưu và tải

- [ ] Artifact có manifest, run/test/attempt identity.
- [ ] Checksum được tạo và xác minh.
- [ ] Artifact chỉ AVAILABLE sau scan và upload hoàn tất.
- [ ] Server kiểm tra quyền tại thời điểm download.
- [ ] URL chữ ký không bị ghi vào log.
- [ ] Download/export/access denied được audit.
- [ ] Artifact restricted không bị chia sẻ qua link công khai.
- [ ] File thực thi/archive được xử lý theo policy an toàn.

### 20.3. Khi hết hạn

- [ ] Download bị chặn khi artifact EXPIRED.
- [ ] Legal/security hold được kiểm tra.
- [ ] Primary, replica, cache và backup có lifecycle rõ.
- [ ] Deletion job idempotent và có retry.
- [ ] Deletion completion được xác minh.
- [ ] Tombstone/audit không giữ lại payload nhạy cảm.
- [ ] Exception và object orphan được báo cáo.

## Kết luận

Thiết lập thời hạn lưu và quyền tải test artifact cần bắt đầu từ mục đích sử dụng, loại nội dung và mức độ nhạy cảm. Mỗi nhóm artifact phải có retention start event, thời hạn được phê duyệt, owner, hành động khi hết hạn và quy trình legal/security hold. Metadata, report và raw payload có thể cần quyền khác nhau; download luôn phải được server xác thực theo project, run, classification và trạng thái hiện tại.

Signed URL cần ngắn hạn, giới hạn đúng object và được xử lý như bearer secret. Artifact phải được quét, redaction, mã hóa, gắn manifest/checksum và audit. Khi hết hạn, hệ thống cần chặn tải, xóa các bản sao theo lifecycle và lưu bằng chứng xóa phù hợp. Tích hợp các quy tắc này vào CI/CD giúp artifact vừa hữu ích cho tái hiện và audit, vừa không trở thành kho dữ liệu nhạy cảm không được kiểm soát.
