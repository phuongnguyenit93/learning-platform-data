# Lưu đường dẫn, thời hạn và quyền truy cập bằng chứng

Bằng chứng kiểm thử chỉ có giá trị khi nhóm có thể tìm đúng artifact, xác định artifact thuộc lần chạy nào, kiểm tra nó có bị thay đổi hay không và truy cập được trong thời gian cần thiết. Một report ghi “screenshot đã lưu” nhưng không có đường dẫn ổn định, hoặc một log bị xóa trước khi defect được điều tra, sẽ làm mất khả năng tái hiện và truy vết. Ngược lại, giữ mọi file vô thời hạn và cho toàn đội quyền đọc cũng tạo rủi ro về dữ liệu nhạy cảm, chi phí lưu trữ và truy cập ngoài mục đích.

Quản lý bằng chứng cần kết hợp ba quyết định: **lưu ở đâu và định danh thế nào, giữ trong bao lâu, ai được xem hoặc tải xuống**. Ba quyết định này phải gắn với loại bằng chứng, mức độ nhạy cảm, mục đích kiểm thử, yêu cầu audit và chính sách của tổ chức. Đường dẫn cần ổn định và có thể phân giải; retention cần có thời điểm bắt đầu, thời điểm hết hạn và ngoại lệ; quyền truy cập cần theo nguyên tắc tối thiểu và có audit trail.

Bài viết trình bày cách thiết kế kho bằng chứng cho hoạt động kiểm thử, tổ chức đường dẫn và manifest, đặt thời hạn lưu giữ, phân quyền, bảo vệ dữ liệu, kiểm tra tính toàn vẹn, tích hợp CI/CD và xử lý yêu cầu điều tra hoặc legal hold.

## 1. Bằng chứng thực thi là gì?

Bằng chứng thực thi là dữ liệu được tạo ra hoặc thu thập trong quá trình chuẩn bị, chạy, xác minh và phân tích một lần kiểm thử. Nó giúp chứng minh điều gì đã xảy ra, trong môi trường nào, với phiên bản nào và kết quả được xác định dựa trên dữ liệu nào.

### 1.1. Các loại bằng chứng thường gặp

| Loại | Ví dụ | Mục đích |
|---|---|---|
| Test result | JUnit XML, test report, pass/fail summary | Ghi trạng thái từng test và assertion. |
| Log | Application log, test runner log, browser console | Điều tra trình tự và lỗi. |
| Trace | Distributed trace, span, correlation record | Nối request qua nhiều service. |
| Screenshot/video | Ảnh màn hình, video UI test | Quan sát trạng thái giao diện. |
| File artifact | Download, upload output, export, generated report | Xác minh nội dung file và side effect. |
| Environment manifest | Build ID, browser, runtime, config revision | Tái tạo môi trường chạy. |
| Test data evidence | Fixture version, seed, dataset identifier | Xác định dữ liệu đầu vào. |
| Network evidence | Request/response metadata, HAR đã redaction | Điều tra giao tiếp client/server. |
| Security evidence | Scan report, access decision, policy result | Xác minh security control. |
| Approval/audit record | Release gate, sign-off, waiver | Chứng minh quyết định vận hành. |

Không phải mọi test đều cần mọi loại bằng chứng. Chọn artifact theo mục tiêu kiểm thử và rủi ro; thu thập dư thừa có thể làm tăng chi phí và lưu cả dữ liệu không cần thiết.

### 1.2. Phân biệt kết quả và bằng chứng

Test result tóm tắt outcome như PASS hoặc FAIL. Evidence artifact cung cấp chi tiết hỗ trợ kết quả đó. Một report có thể tham chiếu screenshot, log và trace; mỗi artifact cần có identity và metadata riêng.

Không nên xem screenshot đơn lẻ là bằng chứng đầy đủ cho một workflow backend. Với lỗi dữ liệu, cần thêm operation ID, response, database state hoặc trace phù hợp.

### 1.3. Evidence phải có ngữ cảnh

Artifact cần trả lời được:

- Thuộc run, test, execution unit và attempt nào?
- Được tạo bởi worker hoặc service nào?
- Tương ứng commit/build và environment nào?
- Được tạo lúc nào và theo clock nào?
- Có dữ liệu nhạy cảm hoặc hạn chế truy cập không?
- Ai có quyền đọc, tải, chia sẻ hoặc xóa?
- Khi nào hết hạn và chính sách nào áp dụng?

Một file không có ngữ cảnh có thể tồn tại nhưng không còn hữu ích cho điều tra.

## 2. Xác định mục đích và mức độ nhạy cảm

Trước khi chọn storage hoặc retention, phân loại bằng chứng theo mục đích và dữ liệu chứa bên trong.

### 2.1. Nhóm theo mục đích

Có thể chia thành:

- **Operational:** cần cho vận hành pipeline và xử lý lỗi ngắn hạn.
- **Diagnostic:** cần để tái hiện defect, flaky test hoặc incident.
- **Compliance/audit:** cần chứng minh một kiểm soát, quy trình hoặc quyết định đã diễn ra.
- **Release evidence:** dùng để chứng minh điều kiện release đã đạt.
- **Security evidence:** chứa kết quả scan hoặc dấu vết security cần giới hạn quyền.
- **Research/debug:** artifact tạm thời phục vụ phân tích kỹ thuật.

Mục đích khác nhau có thể có thời hạn và người được truy cập khác nhau. Không áp một retention duy nhất cho toàn bộ bucket hoặc workspace.

### 2.2. Phân loại dữ liệu

Một taxonomy đơn giản:

| Mức | Đặc điểm | Ví dụ |
|---|---|---|
| Public/internal | Không chứa dữ liệu nhạy cảm, có thể chia sẻ trong tổ chức. | Test summary đã loại thông tin nội bộ nhạy cảm. |
| Confidential | Có thông tin hệ thống, cấu hình hoặc dữ liệu nghiệp vụ nội bộ. | Trace, endpoint nội bộ, stack trace. |
| Restricted | Có thể chứa dữ liệu cá nhân, credential hoặc thông tin bảo mật. | HAR chưa redaction, token, dữ liệu khách hàng. |
| Regulated/held | Bị ràng buộc bởi chính sách pháp lý, hợp đồng hoặc yêu cầu giữ lại. | Evidence thuộc audit hoặc legal hold. |

Tên mức phân loại cần khớp chính sách dữ liệu thực tế của tổ chức. Không đưa dữ liệu nhạy cảm vào artifact chỉ vì công cụ tự động thu thập được.

### 2.3. Phân loại trước khi upload

Pipeline nên biết loại artifact và classification trước khi upload. Nếu chưa xác định được mức nhạy cảm, dùng vùng cách ly với quyền hạn chế và không tự động công bố cho toàn đội.

## 3. Thiết kế đường dẫn và định danh artifact

Đường dẫn cần giúp người vận hành tìm artifact mà không phải đoán tên file hoặc mở từng thư mục.

### 3.1. Cấu trúc theo run và execution

Một cấu trúc tham khảo:

~~~text
evidence/
  project/
    service/
      environment/
        run-<run-id>/
          manifest.json
          test-<test-id>/
            execution-<execution-id>/
              attempt-1/
                result.xml
                test.log
                trace.zip
                screenshot.png
              attempt-2/
                result.xml
                test.log
          summary/
            run-report.html
            reconciliation.json
~~~

Cấu trúc này tách run, test, execution và attempt. Khi retry, artifact của attempt mới không ghi đè bằng chứng của attempt trước.

### 3.2. Dùng identifier ổn định

Nên dùng identifier không chứa dữ liệu cá nhân hoặc bí mật:

- Project/service ID.
- Environment ID.
- Run ID.
- Test ID.
- Execution ID.
- Attempt ID.
- Artifact ID.

Tên người dùng, email, access token hoặc payload nghiệp vụ không nên xuất hiện trong path. Path thường xuất hiện trong log, URL và report nên cần được xem là metadata có thể bị lộ.

### 3.3. Tránh tên file dễ va chạm

Không dùng một tên chung như screenshot.png hoặc report.xml trong một thư mục chia sẻ cho nhiều worker. Thêm execution/attempt ID hoặc lưu vào prefix riêng.

Nếu framework chỉ sinh tên cố định, worker cần chuyển artifact vào thư mục riêng trước khi upload.

### 3.4. Path không phải identity duy nhất

File có thể được di chuyển, đổi tên hoặc copy. Dùng Artifact ID và manifest để tham chiếu logic; path là vị trí lưu hiện tại. Khi storage hỗ trợ versioning hoặc immutable object ID, lưu cả object version/generation.

### 3.5. Chuẩn hóa path

Quy tắc chuẩn hóa cần xác định:

- Separator và encoding.
- Chữ hoa/thường nếu storage phân biệt.
- Ký tự Unicode.
- Quy tắc escape khoảng trắng và ký tự đặc biệt.
- Giới hạn độ dài path/key.
- Không cho phép path traversal.
- Không cho phép user input trực tiếp tạo prefix tùy ý.

Khi nhận path từ test metadata, chuẩn hóa và xác minh path cuối nằm trong root/prefix được cấp.

## 4. Dùng URI và evidence manifest

Path filesystem hoặc object key giúp lưu file; URI hoặc Artifact ID giúp hệ thống khác tham chiếu đến artifact.

### 4.1. Phân biệt các loại đường dẫn

| Loại | Ví dụ | Phạm vi |
|---|---|---|
| Local path | artifacts/run-42/test-a/log.txt | Chỉ tồn tại trên worker hoặc workspace. |
| Object key | ci-evidence/project-a/run-42/test-a/log.txt | Key trong bucket/container. |
| Internal URI | evidence://project-a/run-42/artifact-123 | Định danh qua dịch vụ evidence. |
| Signed URL | URL có chữ ký và expiry | Truy cập tạm thời, có thời hạn. |
| UI link | Link tới trang artifact trong CI | Cần đăng nhập và policy của ứng dụng. |

Không đưa local path của worker vào report như thể mọi người đều truy cập được. Sau khi upload, report cần tham chiếu đến URI hoặc Artifact ID có thể phân giải trong hệ thống.

### 4.2. Manifest mô tả artifact

Manifest nên chứa metadata đủ để xác định và kiểm tra file:

~~~json
{
  "runId": "ci-8421",
  "executionId": "orders-create-jdk21",
  "attemptId": "attempt-1",
  "artifacts": [
    {
      "artifactId": "art-7f21",
      "kind": "test-log",
      "uri": "evidence://orders/ci-8421/art-7f21",
      "mediaType": "text/plain",
      "sizeBytes": 18342,
      "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
      "classification": "confidential",
      "createdAt": "2026-12-11T05:00:00Z",
      "retentionClass": "diagnostic-30d",
      "expiresAt": "2027-01-10T05:00:00Z"
    }
  ]
}
~~~

Đây là cấu trúc minh họa. Schema manifest cần được version hóa, validate và tránh chứa token hoặc dữ liệu nhạy cảm.

### 4.3. Manifest phải gắn với run identity

Manifest cần tham chiếu run ID, commit SHA, build ID, environment revision, test suite revision và execution/attempt ID. Nếu artifact được tạo sau khi test kết thúc, manifest có thể được cập nhật theo revision hoặc có index riêng; không sửa âm thầm metadata cũ.

### 4.4. Lưu index để tìm kiếm

Khi số artifact lớn, cần index theo run ID, test ID, defect ID, service, environment, thời gian, classification và retention class. Index không thay thế object storage; nó giúp tìm artifact mà không phải duyệt path thủ công.

## 5. Tách workspace tạm và kho bằng chứng lâu dài

Workspace của CI worker thường bị xóa khi job kết thúc. Vì vậy không nên coi thư mục local là kho lưu bằng chứng.

### 5.1. Local workspace

Dùng để tạo và xử lý artifact trong lúc chạy. Có thể lưu file tạm, report trung gian hoặc trace. Workspace cần cleanup sau job và không được dùng làm đường dẫn chia sẻ giữa các pipeline.

### 5.2. Durable evidence store

Sau khi tạo, artifact cần được upload vào kho có retention, access control, encryption, audit và backup phù hợp. Upload cần hoàn tất trước khi worker bị hủy hoặc workspace bị dọn.

### 5.3. Upload phải được xác nhận

Không chỉ kiểm tra lệnh upload đã chạy. Xác minh:

- Object hoặc artifact record đã tồn tại.
- Kích thước khớp.
- Checksum khớp.
- Metadata và classification được lưu.
- Quyền truy cập được áp dụng.
- Manifest tham chiếu đúng URI/version.

Nếu upload thất bại, report cần ghi artifact missing và lý do; không phát hành link giả hoặc đánh dấu evidence complete.

### 5.4. Upload song song và retry

Upload có thể retry nếu operation an toàn. Dùng object key hoặc Artifact ID ổn định cho cùng artifact; kiểm tra checksum để tránh ghi đè bằng nội dung khác. Nếu dùng multipart upload, cleanup incomplete upload theo lifecycle policy.

## 6. Đặt retention theo loại bằng chứng

Retention là khoảng thời gian artifact được giữ để phục vụ mục đích đã xác định. Không có một con số phù hợp cho mọi loại evidence.

### 6.1. Retention class

Ví dụ minh họa:

| Retention class | Loại bằng chứng | Thời hạn ví dụ |
|---|---|---|
| Ephemeral | Log debug tạm, screenshot của test Pass | 7 ngày |
| Diagnostic | Log, trace, screenshot của test Fail | 30 ngày |
| Release | Release report, manifest và sign-off | 180 ngày |
| Audit | Bằng chứng kiểm soát theo yêu cầu audit | Theo chính sách áp dụng |
| Legal hold | Artifact nằm trong yêu cầu bảo toàn | Cho đến khi hold được gỡ |

Các thời hạn trên chỉ là ví dụ thiết kế, không phải quy định pháp lý hay mặc định của tổ chức. Retention thực tế phải được phê duyệt theo mục đích, hợp đồng, luật và chính sách dữ liệu.

### 6.2. Retention class phải được gán khi tạo

Gán class dựa trên artifact kind, outcome, project policy và classification. Không chờ đến khi hết hạn mới đoán file thuộc loại nào.

Một log failure có thể cần retention dài hơn log Pass. Một report release có thể phải giữ cùng manifest và artifact digest để chứng minh chính xác binary nào đã được kiểm tra.

### 6.3. Xác định thời điểm bắt đầu

Thời điểm bắt đầu retention có thể là:

- Artifact createdAt.
- Run completedAt.
- Release publishedAt.
- Defect closedAt.
- Audit period end.
- Hold release date.

Chọn một trigger rõ ràng cho mỗi retention class. Không dùng file modification time làm nguồn duy nhất vì copy hoặc re-upload có thể thay đổi timestamp mà không thay đổi mục đích lưu giữ.

### 6.4. Expiration date cần được tính và lưu

Lưu retention class, policy version, retention start và expiresAt. Nếu policy thay đổi, cần xác định thay đổi có áp dụng cho artifact đã tồn tại hay chỉ artifact mới; ghi lại policy revision dùng để quyết định.

## 7. Lifecycle của bằng chứng

Artifact thường đi qua nhiều trạng thái từ lúc tạo đến lúc xóa.

### 7.1. Các trạng thái tham khảo

~~~text
CREATED
   |
   v
UPLOADED
   |
   v
VALIDATED
   |
   v
AVAILABLE -----> EXPIRY_PENDING -----> DELETED
   |
   v
 HELD
   |
   +---- release hold and re-evaluate retention ----> AVAILABLE or EXPIRY_PENDING
~~~

Có thể có trạng thái QUARANTINED khi classification hoặc integrity check chưa đạt. Trạng thái HELD tạm dừng xóa theo yêu cầu được phê duyệt.

### 7.2. Tách availability khỏi retention

Artifact có thể vẫn được giữ nhưng không còn hiển thị qua UI thông thường. Ngược lại, link có thể hết hạn trong khi object vẫn được lưu. Report cần phân biệt object retention với signed URL expiry.

### 7.3. Không gia hạn vô hạn vì có lần truy cập

Truy cập hoặc tải artifact không nên tự động reset retention trừ khi policy quy định rõ. Nếu không, một file được xem thường xuyên có thể tồn tại vô hạn mà không có quyết định lưu giữ.

### 7.4. Xóa cần có audit

Khi xóa, lưu artifact ID, policy, thời điểm, actor/system job và kết quả. Không nhất thiết giữ nội dung file sau khi hết hạn, nhưng cần metadata tối thiểu để chứng minh lifecycle đã hoàn tất theo policy.

## 8. Legal hold và ngoại lệ retention

Một defect nghiêm trọng, incident, audit hoặc yêu cầu điều tra có thể yêu cầu bảo toàn artifact lâu hơn retention thông thường.

### 8.1. Legal hold hoặc investigation hold

Hold cần có:

- Hold ID và lý do.
- Phạm vi artifact/run/defect.
- Người hoặc bộ phận phê duyệt.
- Thời điểm bắt đầu.
- Người chịu trách nhiệm.
- Điều kiện và người có quyền gỡ hold.
- Audit record cho mọi thay đổi.

Không để worker hoặc pipeline tự tạo hold vô thời hạn. Quy trình hold cần có owner và review định kỳ.

### 8.2. Hold phải chặn lifecycle deletion

Retention job cần kiểm tra hold trước khi xóa. Nếu artifact nằm trong nhiều hold, chỉ được giải phóng khi tất cả hold áp dụng đã được gỡ hợp lệ và retention thông thường cũng đã hết.

### 8.3. Hold release

Khi hold được gỡ, tính lại trạng thái retention theo policy ban đầu. Nếu expiresAt đã qua, artifact có thể chuyển sang expiry pending; không tự động xóa ngay nếu cần thời gian review hoặc grace period.

### 8.4. Ghi lại ngoại lệ

Mọi exemption hoặc extension cần reason, approver và thời hạn xem xét. Không sửa expiresAt thủ công mà không có audit.

## 9. Quyền truy cập theo vai trò và mục đích

Không phải mọi người có quyền xem test report đều cần quyền tải HAR, database dump hoặc file chứa dữ liệu nhạy cảm.

### 9.1. Least privilege

Cấp quyền tối thiểu để hoàn thành nhiệm vụ:

- Developer có thể xem report và log của project mình.
- Test engineer có thể xem trace/screenshot của suite được giao.
- Incident responder có quyền tạm thời truy cập evidence liên quan incident.
- Auditor có quyền đọc evidence trong phạm vi audit.
- Service account chỉ upload hoặc đọc prefix cần thiết.
- Retention service chỉ xóa artifact đã đủ điều kiện theo policy.

Vai trò cụ thể phải theo cơ cấu và IAM của tổ chức.

### 9.2. RBAC và ABAC

RBAC cấp quyền theo role. ABAC bổ sung điều kiện dựa trên thuộc tính như project, environment, classification, owner, tenant, defect ID hoặc thời hạn.

Ví dụ: người có role QA chỉ được đọc artifact của project được phân công và classification không vượt quá mức quyền của họ. Một user có role chung không nên tự động đọc được mọi evidence của mọi tenant.

### 9.3. Tách quyền upload, read, download và delete

Đây là các hành động khác nhau. Một worker có thể cần upload artifact nhưng không cần đọc artifact của worker khác hoặc xóa file sau upload.

Tách quyền giúp hạn chế tác động nếu service account hoặc job token bị lộ.

### 9.4. Quyền tạm thời

Điều tra incident có thể cần cấp quyền đọc restricted evidence trong một khoảng ngắn. Dùng access grant có expiry, ticket/incident reference và audit log. Sau khi hết hạn, quyền cần tự thu hồi.

## 10. Bảo vệ đường dẫn và link truy cập

Một đường dẫn hợp lệ không có nghĩa người nhận được quyền truy cập.

### 10.1. Signed URL

Signed URL thường cho phép truy cập object trong thời gian ngắn. Cần:

- Expiry ngắn phù hợp với mục đích.
- Scope đúng object và hành động.
- Không cấp quyền list bucket nếu chỉ cần đọc một file.
- Không ghi URL đầy đủ vào log hoặc ticket công khai.
- Có cách thu hồi hoặc rotate credential theo khả năng của storage.

Signed URL là bearer capability: ai có URL có thể sử dụng trong thời hạn và phạm vi được ký. Hãy xử lý nó như secret.

### 10.2. UI link có xác thực

Link qua portal nội bộ nên kiểm tra quyền ở server cho mỗi lần truy cập. Không dựa vào việc URL khó đoán như một cơ chế authorization.

### 10.3. Path traversal và object key

Không cho client truyền object key tùy ý. Server cần xác minh Artifact ID thuộc project/run mà user được phép truy cập. Chuẩn hóa path và chặn ../, slash/backslash hoặc ký tự tương tự.

### 10.4. Không nhúng secret vào query string

Token hoặc signed URL có thể bị lưu trong browser history, proxy log, referrer hoặc ticket. Dùng thời hạn ngắn, redaction và cơ chế truyền an toàn theo nền tảng.

## 11. Mã hóa và bảo vệ dữ liệu

Evidence có thể chứa cấu trúc hệ thống, dữ liệu test gần production hoặc thông tin xác thực. Bảo vệ ở cả lúc truyền và lúc lưu.

### 11.1. Encryption in transit

Dùng TLS cho upload, download và API truy cập evidence. Kiểm tra certificate và endpoint đúng; không tắt verification để xử lý lỗi CI.

### 11.2. Encryption at rest

Dùng mã hóa storage theo policy. Với dữ liệu restricted, có thể cần key riêng hoặc key scope theo project/tenant. Quản lý key rotation và quyền sử dụng key tách khỏi quyền đọc object khi nền tảng hỗ trợ.

### 11.3. Backup và replica cũng là bản sao dữ liệu

Retention và deletion policy cần xem xét backup, replica, cache và archive. Xóa object chính không nhất thiết xóa bản sao ngay lập tức. Ghi rõ thời gian backup retention và quy tắc expiration của từng lớp.

### 11.4. Không dùng encryption thay cho authorization

Người có quyền truy cập hợp lệ vào key và object vẫn có thể đọc dữ liệu. Cần kết hợp encryption, IAM, audit và data minimization.

## 12. Redaction và giảm thiểu dữ liệu nhạy cảm

Tốt nhất là không thu thập secret hoặc dữ liệu thật nếu test không cần chúng.

### 12.1. Các nguồn có thể làm lộ dữ liệu

- Authorization header và cookie.
- Query parameter chứa token.
- Request/response body.
- Database dump và SQL bind parameter.
- Screenshot có email, địa chỉ hoặc thông tin cá nhân.
- Browser storage và HAR.
- Environment variable hoặc command line.
- Stack trace có connection string.

### 12.2. Redact trước khi lưu bền vững

Ưu tiên redaction tại nguồn hoặc trước bước upload. Giữ raw artifact trong vùng cách ly rất hạn chế chỉ khi có mục đích và policy cho phép. Không upload raw secret vào bucket rộng rồi hy vọng filter UI sẽ che nó.

### 12.3. Dùng dữ liệu tổng hợp hoặc giả lập

Test data nên là synthetic hoặc đã được phê duyệt. Nếu cần production-like data, áp dụng masking/tokenization và giới hạn quyền. Không sao chép database production vào evidence artifact chỉ để tiện debug.

### 12.4. Redaction cần có thể kiểm tra

Ghi redaction policy/version, loại field đã xử lý và kết quả scan. Có thể kiểm tra artifact sau redaction để tìm pattern token, credential hoặc dữ liệu cá nhân. Redaction không được làm mất field cần thiết để điều tra; cần cân bằng giữa bảo vệ dữ liệu và giá trị evidence.

## 13. Tính toàn vẹn và chuỗi truy vết

Evidence cần chứng minh file không bị thay đổi ngoài ý muốn sau khi tạo.

### 13.1. Checksum

Tính checksum như SHA-256 khi tạo artifact và kiểm tra lại sau upload/download. Checksum giúp phát hiện corruption hoặc nội dung bị thay đổi.

Checksum không chứng minh ai đã tạo file hoặc file có đúng nội dung nghiệp vụ. Nó chỉ giúp xác minh byte sequence khớp với giá trị đã ghi nhận.

### 13.2. Immutable storage và object versioning

Với release/audit evidence, cân nhắc object lock, retention lock hoặc versioning theo khả năng của storage. Artifact đã công bố không nên bị ghi đè bằng cùng key.

Nếu cần bổ sung thông tin, tạo metadata revision hoặc artifact mới và liên kết với artifact trước.

### 13.3. Chain of custody

Ghi nhận các bước:

- Ai hoặc service nào tạo artifact.
- Thời điểm tạo và upload.
- Checksum lúc tạo và lúc nhận.
- Classification và retention policy.
- Ai truy cập/tải xuống.
- Có copy, export, redaction hoặc transformation nào.
- Ai phê duyệt deletion hoặc hold release.

Với evidence phục vụ audit hoặc điều tra chính thức, chain of custody cần theo quy trình tổ chức và yêu cầu áp dụng; log thông thường có thể chưa đủ.

### 13.4. Ký manifest khi cần

Có thể ký manifest bằng key được quản lý để xác minh nguồn và nội dung metadata. Quy trình signing cần xác định key owner, rotation, verification và cách xử lý key compromise.

Không xem chữ ký manifest là bằng chứng rằng nội dung test đúng; nó chứng minh manifest không bị thay đổi kể từ lúc ký theo key tương ứng.

## 14. Audit log cho truy cập và thao tác quản trị

Mọi thao tác nhạy cảm với evidence cần có audit record.

### 14.1. Sự kiện cần ghi

- Artifact created/uploaded.
- Metadata/classification changed.
- Read/download/export.
- Access denied.
- Permission granted/revoked.
- Signed URL issued.
- Retention extended.
- Hold created/released.
- Artifact deleted.
- Integrity verification failed.

### 14.2. Field trong audit event

Ghi actor/service identity, action, artifact ID, project/run scope, timestamp, source IP hoặc workload identity khi policy cho phép, decision, reason/ticket ID và correlation ID.

Không ghi token hoặc nội dung artifact vào audit log.

### 14.3. Bảo vệ audit log

Audit log cần quyền ghi hạn chế, khả năng phát hiện sửa/xóa và retention phù hợp. Người có quyền đọc artifact không nhất thiết có quyền xóa audit record.

### 14.4. Review truy cập bất thường

Theo dõi tải hàng loạt, truy cập ngoài giờ bất thường, signed URL được cấp quá rộng, access denied tăng đột biến hoặc service account đọc ngoài prefix được giao.

## 15. Tích hợp lưu bằng chứng vào CI/CD

CI/CD cần tạo, upload và publish evidence theo một quy trình nhất quán.

### 15.1. Artifact flow

~~~text
Test runner
    |
    v
Local artifact directory
    |
    v
Redaction and classification
    |
    v
Checksum and manifest
    |
    v
Upload to evidence store
    |
    v
Verify object and metadata
    |
    v
Publish report with Artifact IDs/URIs
    |
    v
Apply retention and access policy
~~~

Nếu redaction hoặc upload validation thất bại, report cần thể hiện evidence incomplete và lý do. Không đánh dấu đầy đủ chỉ vì test result đã được tạo.

### 15.2. Upload khi test fail và pass

Có thể giữ summary cho mọi run, còn trace/video chi tiết chỉ giữ cho failure hoặc sample theo policy. Điều này giảm chi phí mà vẫn giữ bằng chứng cần thiết.

Với release gate, giữ manifest, test report, artifact digest và sign-off theo retention class của release.

### 15.3. Worker bị hủy

Dùng post-job hook hoặc sidecar/collector phù hợp để upload artifact trước khi workspace bị xóa. Đặt timeout upload riêng và bảo đảm cancellation không giết collector quá sớm.

Nếu worker bị mất đột ngột trước khi upload, ghi trạng thái evidence missing; không giả định artifact đã được lưu vì file từng tồn tại trên disk.

### 15.4. Không phụ thuộc link của job tạm thời

Một số CI system tạo link artifact gắn với thời hạn của job hoặc workspace. Nếu cần lưu lâu hơn, copy vào durable evidence store và cập nhật manifest bằng URI lâu dài.

### 15.5. Secret của upload worker

Service account chỉ nên có quyền upload vào prefix của run được cấp. Dùng credential ngắn hạn hoặc workload identity khi có thể. Không đặt key dài hạn trong test source hoặc artifact.

## 16. Tìm kiếm, truy cập và chia sẻ bằng chứng

Evidence chỉ hữu ích khi người có quyền có thể tìm và mở nó.

### 16.1. Evidence index

Một index có thể tìm theo:

- Run ID hoặc build ID.
- Test ID, execution ID và attempt.
- Service/project/environment.
- Defect/incident ID.
- Provider/consumer version.
- Artifact kind và classification.
- CreatedAt, expiresAt và retention class.
- Outcome và failure category.

Index nên trả Artifact ID hoặc internal URI; quyền truy cập vẫn phải được kiểm tra khi người dùng mở artifact.

### 16.2. Chia sẻ trong defect hoặc incident

Ticket nên chứa Artifact ID hoặc link nội bộ đã xác thực, kèm mô tả ngắn về loại evidence và attempt liên quan. Không copy file restricted vào nơi có quyền rộng hơn.

Nếu cần chia sẻ với vendor hoặc bên ngoài, tạo bản export đã redaction, có expiry và approval riêng. Ghi recipient, mục đích, thời hạn và checksum của bản được chia sẻ.

### 16.3. Link hết hạn

Khi signed URL hết hạn, người dùng có quyền có thể yêu cầu hệ thống cấp link mới sau khi kiểm tra authorization. Không kéo dài URL cũ vô hạn hoặc lưu signed URL trong tài liệu dùng chung.

### 16.4. Access denied phải có thông tin hữu ích

Thông báo nên cho biết user không có quyền hoặc artifact đã hết hạn, nhưng không tiết lộ tên object nhạy cảm hoặc metadata của project khác. Log nội bộ có thể ghi reason code để người quản trị xử lý.

## 17. Khôi phục, kiểm tra retention và xử lý lỗi kho lưu trữ

Kho evidence là một phần của quy trình vận hành; cần kiểm tra khả năng đọc lại và xử lý sự cố.

### 17.1. Kiểm tra khả năng truy xuất

Định kỳ lấy mẫu artifact còn hạn, kiểm tra:

- URI/Artifact ID phân giải được.
- User/service account đúng policy có thể đọc.
- Checksum khớp.
- Manifest và metadata còn nguyên.
- Link UI hoạt động.
- Object version đúng.

Không chỉ kiểm tra upload success; cần kiểm tra read-back trong thời hạn lưu giữ.

### 17.2. Backup và restore

Xác định dữ liệu nào cần backup, RPO/RTO và quy trình restore theo mức quan trọng. Backup phải giữ metadata, manifest, object version và policy reference đủ để artifact vẫn truy vết được sau restore.

Kiểm tra restore định kỳ, không chỉ kiểm tra job backup hoàn tất.

### 17.3. Retention job

Retention worker nên:

1. Chọn artifact đã tới expiresAt.
2. Kiểm tra hold và exemption.
3. Kiểm tra classification/policy revision.
4. Thực hiện deletion theo storage lifecycle.
5. Xác minh object không còn khả dụng theo policy.
6. Ghi audit event và trạng thái cuối.
7. Xử lý retry an toàn nếu deletion hoặc metadata update thất bại.

Job cần idempotent để chạy lại không gây lỗi hoặc xóa nhầm artifact mới.

### 17.4. Orphan và dangling reference

Orphan là object không có manifest/index tham chiếu. Dangling reference là manifest trỏ tới object đã mất hoặc hết hạn ngoài policy. Quét định kỳ để tìm cả hai, rồi xử lý theo quy trình có owner; không xóa tự động khi chưa xác định artifact có thuộc hold hay không.

### 17.5. Storage quota và cost

Theo dõi dung lượng theo project, artifact kind, retention class và tuổi. Khi vượt quota, ưu tiên policy cleanup đã phê duyệt; không xóa tùy tiện release/audit evidence để giải phóng dung lượng.

## 18. Checklist vận hành

### Trước khi thu thập

- [ ] Artifact kind và mục đích được xác định.
- [ ] Classification và retention class được gán.
- [ ] Path/Artifact ID không chứa secret hoặc dữ liệu cá nhân.
- [ ] Run, test, execution và attempt identity được ghi.
- [ ] Workspace tạm tách khỏi durable evidence store.
- [ ] Redaction policy được áp dụng trước upload.
- [ ] Service account chỉ có quyền cần thiết.

### Khi upload và công bố

- [ ] Upload được xác nhận bằng object/record tồn tại.
- [ ] Size và checksum được xác minh.
- [ ] Manifest có URI, media type, classification và expiresAt.
- [ ] Artifact ID không bị ghi đè bởi attempt khác.
- [ ] Report liên kết đúng run/test/attempt.
- [ ] Link yêu cầu authorization hoặc signed URL có expiry.
- [ ] Audit log ghi upload và thay đổi metadata.

### Trong thời gian lưu giữ

- [ ] Access control được review định kỳ.
- [ ] Download/export được audit.
- [ ] Legal/investigation hold chặn deletion.
- [ ] Backup và restore được kiểm tra.
- [ ] Retention job xử lý idempotent và có audit.
- [ ] Orphan/dangling reference được phát hiện.
- [ ] Storage quota và chi phí được theo dõi.

### Khi hết hạn hoặc chia sẻ

- [ ] ExpiresAt và policy revision được xác minh.
- [ ] Hold/exemption đã được kiểm tra.
- [ ] Deletion được ghi audit và xác minh.
- [ ] External export có redaction và approval.
- [ ] Link chia sẻ có scope và expiry.
- [ ] Manifest và release evidence được giữ theo policy tương ứng.

## Kết luận

Bằng chứng thực thi cần được quản lý như một tài sản có identity, owner, classification, vị trí lưu trữ và vòng đời rõ ràng. Đường dẫn local chỉ phục vụ worker; report lâu dài cần tham chiếu Artifact ID hoặc URI có thể phân giải. Manifest gắn artifact với run, test, attempt, build và environment, còn checksum và audit trail hỗ trợ xác minh tính toàn vẹn và lịch sử truy cập.

Retention phải được gán theo mục đích và loại bằng chứng, có thời điểm bắt đầu, expiresAt và cơ chế legal hold. Quyền đọc, tải, upload và xóa cần được tách biệt theo least privilege; signed URL phải có scope và thời hạn; dữ liệu nhạy cảm cần được giảm thiểu, redaction và mã hóa. Khi CI/CD xác nhận upload, kiểm tra read-back, duy trì manifest và thực thi retention có audit, nhóm có thể truy xuất đúng bằng chứng khi điều tra mà vẫn kiểm soát rủi ro dữ liệu và chi phí lưu trữ.
