# Kiểm soát quyền truy cập, thời gian lưu và vị trí lưu bằng chứng

## 1. Vì sao bằng chứng bảo mật cũng cần được bảo vệ?

Khi triển khai **SAST** và **DAST**, kỹ sư không chỉ tạo danh sách lỗ hổng. Một lần chạy **Semgrep** có thể lưu đường dẫn file và đoạn mã; **CodeQL** có thể phát sinh SARIF kèm đường đi source–sink; **OWASP ZAP** có thể xuất request, response, cookie hoặc token kiểm thử. CI/CD còn giữ build logs, screenshots, bản ghi quyền truy cập và link tới issue. Những thứ này là **bằng chứng cần thiết để xác minh và sửa lỗi**, nhưng bản thân chúng cũng có thể làm lộ thông tin.

Ví dụ: báo cáo DAST chỉ cần chứng minh user B đọc được object A1 không thuộc quyền của họ. Nếu nhóm lưu toàn bộ HTTP archive gồm Authorization header, session cookie, email của khách hàng thật và payload phản hồi vào artifact công khai trong 180 ngày, quy trình kiểm thử đã tạo thêm một **rủi ro bảo mật và quyền riêng tư**. Ngược lại, nếu xóa mọi dữ liệu ngay sau khi pipeline kết thúc, nhóm có thể không còn căn cứ để tái hiện, kiểm chứng bản sửa hoặc giải trình một quyết định chấp nhận rủi ro.

Bài thuộc chương **Tối ưu vận hành** của module **DEVSECOPS_SAST_DAST**. Module hướng dẫn phân biệt SAST/DAST, đọc và xác minh findings, đồng thời tích hợp **Semgrep, CodeQL, OWASP ZAP** vào CI/CD. Bài học này tập trung vào một khía cạnh thường bị bỏ sót: **quản trị bằng chứng an toàn**, gồm **ai được xem**, **lưu bao lâu**, **lưu ở đâu**, **xóa như thế nào**, và **làm sao vẫn giữ được tính toàn vẹn, khả năng kiểm toán**.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

1. Nhận diện các loại bằng chứng do SAST/DAST, CI/CD và người kiểm thử thủ công tạo ra.
2. Phân loại bằng chứng theo **độ nhạy, mục đích, tác động và nghĩa vụ lưu giữ**.
3. Thiết kế **RBAC/ABAC, least privilege, separation of duties** và giới hạn quyền theo dự án/tenant.
4. Chọn **nơi lưu phù hợp** cho raw captures, báo cáo đã redact, metadata và hồ sơ kiểm toán.
5. Thiết lập **thời gian lưu theo lớp dữ liệu**, TTL, quy trình xóa và ngoại lệ legal hold.
6. Hiểu khác biệt giữa **redaction, masking, pseudonymization, anonymization và encryption**.
7. Xử lý **tokens, cookies, secrets, dữ liệu cá nhân và tài liệu mã nguồn** trước khi chia sẻ.
8. Tích hợp kiểm soát artifact vào **CI/CD, object storage, issue tracker và công cụ bảo mật**.
9. Xác minh **tính toàn vẹn, nguồn gốc, quyền đọc và audit trail** mà không sao chép bí mật tùy tiện.
10. Xây checklist vận hành, runbook xử lý rò rỉ và diễn tập kết thúc vòng đời bằng chứng.

**Phạm vi:** Đây là hướng dẫn kỹ thuật và vận hành, không phải ý kiến pháp lý. Thời gian lưu, vị trí địa lý, yêu cầu xóa và cơ sở xử lý dữ liệu phải theo **hợp đồng, chính sách tổ chức và pháp luật thực sự áp dụng**; các con số trong bài chỉ là **kịch bản minh họa**. Mọi request DAST phải nằm trong môi trường và phạm vi được cấp quyền.

## 2. “Bằng chứng” là gì và không phải gì?

Trong DevSecOps, **evidence artifact** là một tệp, bản ghi hoặc liên kết hỗ trợ một khẳng định có thể kiểm tra: công cụ nào đã chạy, trên commit nào, đã quan sát gì, kết quả có hợp lệ không, và lỗ hổng đã được xử lý hay chưa. Một evidence artifact **không tự biến cảnh báo thành lỗ hổng đã xác minh**.

| Loại | Ví dụ | Mục đích | Nguy cơ |
| --- | --- | --- | --- |
| **SAST finding** | Semgrep JSON/SARIF, CodeQL SARIF | Chỉ ra rule ID, location, path, commit | Lộ source code, tên file, endpoint hoặc secret trong snippet |
| **DAST capture** | ZAP request/response, HAR, Burp Repeater export | Xác minh hành vi HTTP | Lộ cookie, Bearer token, CSRF token, dữ liệu người dùng |
| **Scan diagnostics** | CLI logs, scanner status, query/rule inventory | Phân biệt scan thành công với coverage gap | Lộ biến môi trường, URL nội bộ, command arguments |
| **Test fixtures** | Synthetic orders/users/tenants, test tokens | Positive/negative security controls | Bị nhầm với dữ liệu thật hoặc chứa credential hoạt động |
| **Visual proof** | Screenshot, browser recording | Hỗ trợ hiểu UI và state | PII trên màn hình, notification, session identifier |
| **Build provenance** | Commit SHA, image digest, pipeline run ID | Ràng buộc evidence với phiên bản được kiểm | Lộ thông tin dự án, quy trình triển khai |
| **Triage record** | TP/FP disposition, severity, reviewer rationale | Quyết định xử lý | Nhận xét nhạy cảm, chi tiết lỗ hổng chưa vá |
| **Remediation evidence** | Fix commit, diff, regression test, re-scan | Chứng minh thay đổi đã được kiểm | Lộ thông tin về bản vá và thành phần yếu |
| **Access/audit log** | Ai đọc, tải, xóa artifact lúc nào | Truy vết và phát hiện lạm dụng | Lộ danh tính, địa chỉ IP và metadata hoạt động |

Một **issue URL** có thể không phải file raw, nhưng nếu truy cập vào đó làm lộ body chứa token hoặc PII, nó vẫn thuộc phạm vi kiểm soát. Một **chat message** có paste request/response cũng là bản sao bằng chứng; cơ chế lưu giữ của chat phải được xem xét trước khi chia sẻ.

### 2.1. Tách bốn đối tượng thường bị gộp

- **Finding:** giả thuyết hoặc vấn đề đã được công cụ/reviewer nêu ra.
- **Evidence:** dữ liệu chứng minh hoặc bác bỏ giả thuyết.
- **Decision:** kết luận triage, mức ưu tiên, accepted risk hoặc yêu cầu sửa.
- **Audit record:** ai thực hiện, phê duyệt hay thay đổi quyết định và khi nào.

Không nhất thiết mọi đối tượng phải giữ cùng thời gian hoặc ở cùng kho. Có thể giữ **triage decision và metadata** lâu hơn **raw authenticated HTTP capture** nếu chính sách cho phép; không cần sao chép nguyên token chỉ để giữ lịch sử một ticket.

## 3. Mối đe dọa đối với kho bằng chứng

Một bằng chứng có thể bị **truy cập trái phép**, **chỉnh sửa**, **mất**, **lưu quá hạn**, hoặc **di chuyển ra khu vực pháp lý/nhà cung cấp không được phép**. Cần xem security evidence repository như một hệ thống chứa **sensitive data**, không phải thư mục tải xuống vô hại.

### 3.1. Ma trận rủi ro

| Tình huống | Hậu quả | Kiểm soát trọng tâm |
| --- | --- | --- |
| CI upload HAR chứa session cookie vào public artifact | Có thể tái sử dụng phiên khi token còn hạn | Redact trước upload, revoke token, ACL và artifact expiry |
| Developer gửi SARIF chứa source snippet cho bên thứ ba | Lộ mã nguồn và bề mặt tấn công | Need-to-know, review nhà cung cấp, tối thiểu hóa nội dung |
| Object bucket cấp anonymous-read | Rò rỉ findings hoặc dữ liệu cá nhân | Block public access, kiểm chính sách bucket, kiểm thử anonymous access |
| Service account được quyền đọc mọi tenant | Vi phạm phân tách dữ liệu khách hàng | Tenant/project isolation, ABAC và audit |
| Báo cáo bị sửa sau khi review | Mất tính toàn vẹn, khó tái hiện | Hash, provenance, quyền ghi giới hạn và phiên bản bất biến |
| Dùng branch của PR từ fork để quyết định nơi upload | Có thể đẩy secrets tới đích do attacker kiểm soát | Trusted pipeline, fixed destination, tách untrusted jobs |
| TTL chỉ cài trên một bucket nhưng không trên cache/backup | Dữ liệu vẫn tồn tại quá hạn | Data inventory, lifecycle đồng bộ, kiểm tra xóa |
| Xóa raw evidence trước khi reviewer hoàn tất | Không còn căn cứ xác minh | Retention có SLA xử lý và hold được phê duyệt |
| Legal hold được bật nhưng không giới hạn quyền | Kho lưu dài hạn thành mục tiêu nhạy cảm | Hold scope, approver, access reviews và periodic reassessment |
| Export sang SaaS ở khu vực khác | Rủi ro hợp đồng/data residency | Approved region/provider, transfer assessment và policy |

### 3.2. Ba mục tiêu luôn song hành

~~~mermaid
flowchart LR
    A["Confidentiality"] --> D["Evidence governance"]
    B["Integrity"] --> D
    C["Availability within retention"] --> D
    D --> E["Right people"]
    D --> F["Right place"]
    D --> G["Right duration"]
    D --> H["Auditable deletion"]
~~~

**Bí mật** bảo vệ nội dung khỏi người không có quyền; **toàn vẹn** chứng minh không bị sửa trái phép; **sẵn có trong thời hạn cần thiết** giúp người có trách nhiệm xác minh. Xóa quá sớm làm giảm khả năng kiểm toán, nhưng giữ vô thời hạn lại tăng bề mặt rủi ro. Thiết kế phải cân bằng cả ba.

## 4. Phân loại bằng chứng trước khi quyết định lưu

Không áp cùng một chính sách cho mọi artifact. Nên đánh giá **nội dung thực**, không chỉ đuôi file .json, .sarif, .har, .txt hoặc .png. Một SARIF có thể không chứa secret, nhưng cũng có thể trích nguyên chuỗi credential trong source. Một screenshot có thể lộ dữ liệu nhiều hơn một bản ghi JSON đã lọc.

### 4.1. Mô hình phân loại nội bộ minh họa

| Nhóm | Đặc điểm | Ví dụ | Hướng xử lý |
| --- | --- | --- | --- |
| **Public-approved** | Đã được duyệt công bố; không chứa bí mật | Thống kê tổng hợp không định danh | Có thể chia sẻ theo quy trình công bố |
| **Internal** | Metadata dự án không nhạy cảm cao | Tên job, tổng số scan, version công cụ | Chỉ người thuộc tổ chức/cần biết |
| **Confidential** | Source paths, findings chưa vá, cấu hình nội bộ | SARIF, triage ticket, service architecture | RBAC theo team/project, encryption, audit |
| **Restricted** | PII, auth headers, raw HTTP capture, secrets | HAR authenticated, database extract có dữ liệu thật | Chỉ nhóm rất hẹp, quarantine/redaction, TTL ngắn |
| **Prohibited-to-store** | Dữ liệu vượt phạm vi hoặc không có quyền lưu | Private key production, dữ liệu khách hàng ngoài phạm vi test | Không thu thập; nếu phát sinh thì xử lý sự cố theo policy |

Tên nhóm là **ví dụ chính sách nội bộ**; tổ chức có thể dùng Public/Internal/Confidential/Highly Confidential hoặc hệ thống khác. Nếu artifact chứa nhiều loại dữ liệu, áp mức **nhạy cảm cao nhất** cho toàn artifact cho tới khi phân tách và xác minh.

### 4.2. Câu hỏi phân loại bắt buộc

1. Bằng chứng được tạo để **trả lời câu hỏi bảo mật nào**?
2. Có **access token, cookie, API key, mật khẩu, private key hoặc session identifier** không?
3. Có **dữ liệu cá nhân, dữ liệu khách hàng, tài chính, sức khỏe hoặc dữ liệu theo hợp đồng** không?
4. Có **source code, query, endpoint, topology hoặc logic phân quyền chưa công khai** không?
5. Ai là **data owner, security owner và retention owner**?
6. Có thể giữ **chỉ metadata/hash/redacted excerpt** thay bản raw không?
7. Nơi dự định lưu có đáp ứng **region, tenant, encryption, ACL và retention controls** không?
8. Có ràng buộc **pháp lý/hợp đồng/litigation hold** nào phải kiểm với bộ phận có thẩm quyền?

**Không lưu “để phòng khi cần”** nếu không xác định được purpose/owner. Nguyên tắc tối thiểu hóa làm giảm cả khối lượng dữ liệu và chi phí kiểm soát.

## 5. Kiểm soát quyền truy cập: ai được xem bằng chứng gì?

Hai nguyên tắc cơ bản:

- **Least privilege:** mỗi người hoặc workload chỉ có các quyền tối thiểu cần cho nhiệm vụ, trong thời hạn cần thiết.
- **Need-to-know:** có chức danh kỹ thuật không đồng nghĩa có quyền xem mọi raw evidence; quyền phải gắn với **dự án, finding, tenant và mục đích**.

Quyền thường cần tách thành **list, read metadata, read redacted report, read raw, upload, modify, delete, approve exception, manage access, view audit log**. Gộp tất cả thành một vai trò “security admin” cho mọi người sẽ làm tăng nguy cơ rò rỉ và mất khả năng chứng minh ai đã thay đổi dữ liệu.

### 5.1. Ma trận vai trò tham khảo

| Vai trò | Summary/redacted | Raw sensitive | Upload/replace | Delete/hold | Audit |
| --- | --- | --- | --- | --- | --- |
| **Developer của service** | Có theo project | Chỉ khi được duyệt cụ thể | Gửi findings theo workflow | Không tự xóa evidence liên quan issue đang xử lý | Xem lịch sử liên quan ticket |
| **AppSec analyst được phân công** | Có theo project | Có theo case được giao và thời hạn | Bổ sung evidence đã kiểm | Yêu cầu xóa/hold; không tự phê duyệt mọi trường hợp | Xem logs trong phạm vi |
| **CI scanner service account** | Ghi artifact cần thiết, đọc policy tối thiểu | Chỉ dữ liệu tạo trong run, không đọc lịch sử toàn bộ | Ghi mới vào prefix của run | Không có quyền xóa kho dài hạn | Không cần audit admin |
| **Application/data owner** | Có theo asset | Có điều kiện, có lý do | Xác minh dữ liệu | Phê duyệt theo policy | Xem hành vi liên quan asset |
| **Risk approver/compliance** | Có metadata và kết luận | Chỉ khi căn cứ pháp lý/nghiệp vụ yêu cầu | Không sửa raw findings | Phê duyệt risk exception/hold theo thẩm quyền | Có quyền xem audit được giới hạn |
| **Platform/storage admin** | Metadata kỹ thuật | Không mặc định quyền đọc nội dung | Quản trị storage infrastructure | Thi hành lifecycle theo approved policy | Logs vận hành |
| **External auditor/vendor** | Bản export tối thiểu theo hợp đồng | Không mặc định | Không | Không | Chỉ phần audit được phê duyệt |

Đây là **mẫu trách nhiệm**, không phải tập quyền bắt buộc hay một IAM policy có thể áp ngay. Khi một người kiêm nhiều vai trò, vẫn cần **approval độc lập cho các thao tác rủi ro cao**.

### 5.2. RBAC và ABAC khác gì?

**RBAC** gán quyền theo vai trò (developer, AppSec, reviewer). **ABAC** còn xét thuộc tính như **project, tenant, classification, identity, purpose, case assignment, expiry hoặc environment**. Một policy có thể yêu cầu:

~~~text
Permit read(raw_evidence) only if:
  identity is authenticated with strong assurance
  AND role includes approved_appsec_reader
  AND project is in caller's assigned projects
  AND tenant matches the approved case scope
  AND classification permits raw access
  AND access window has not expired
  AND request is logged for audit
~~~

Đây là **mô tả logic chính sách**, không phải cú pháp của AWS IAM, Azure RBAC hoặc OPA. Phải triển khai bằng sản phẩm IAM thực, thử **allow/deny cases** và bảo đảm cơ chế deny mặc định khi thuộc tính thiếu hoặc lỗi.

### 5.3. Phân tách quyền vận hành

Người có thể **phát hành report** không nên tự quyết định **xóa report gốc khi bị khiếu nại**. Người thiết lập **retention policy** không nên tự cấp cho mình quyền đọc mọi dữ liệu nhạy cảm. Người duyệt **risk acceptance** cần xem evidence đáng tin, nhưng không nhất thiết cần access token trong HTTP capture.

### 5.4. Tài khoản khẩn cấp

Quyền **break-glass** đôi khi cần cho incident response: chỉ cấp qua quy trình có approval, MFA, logging, thời hạn ngắn và kiểm toán sau sử dụng. Không duy trì một token storage admin vô thời hạn trong biến môi trường CI để “dễ xử lý sự cố”.

## 6. Danh tính, xác thực và thời hạn của quyền

### 6.1. Con người và workload phải có danh tính riêng

- Người dùng truy cập evidence qua **identity provider của tổ chức**, MFA theo mức nhạy cảm và quản lý lifecycle nhân sự.
- CI job dùng **workload identity/short-lived credentials** khi hạ tầng hỗ trợ, không chia sẻ key dài hạn với developer.
- Các service accounts khác nhau cho **scanner read**, **artifact uploader**, **lifecycle enforcement** và **audit export**.
- Không để một token được dùng đồng thời bởi runner, app local, chat bot và script cá nhân vì không thể truy vết trách nhiệm.

### 6.2. Gán quyền có điểm kết thúc

~~~text
Request:
  Project: orders-api
  Evidence: SARIF analysis run #204
  User: assigned AppSec reviewer
  Purpose: verify SQLi finding
  Requested privilege: read redacted SARIF
  Expiry: after approved review window

Approval:
  Security owner authorizes read.
  Access is scoped to one project and period.
  Every read/download is audited.
~~~

Đối với raw authenticated HAR, áp điều kiện nghiêm hơn: cần lý do tại sao **redacted report không đủ**, được data/security owner phê duyệt, và chỉ giữ quyền truy cập cho tới khi xác minh hoàn tất.

### 6.3. Các sự kiện thu hồi quyền

Quyền cần bị thu hồi khi:

- Review ticket hoàn tất hoặc người dùng không còn được phân công.
- Nhân sự chuyển team, nghỉ việc hoặc mất tư cách truy cập dự án.
- Đã hết thời hạn quyền tạm thời.
- CI run hoàn tất hoặc runner bị hủy.
- Có nghi vấn lộ credential hoặc session.
- Hợp đồng vendor kết thúc hoặc phạm vi audit được thu hẹp.

**Revoke access không đồng nghĩa xóa tất cả dữ liệu đã tải xuống.** Vì vậy phải hạn chế exports, thiết lập điều kiện sử dụng, và kiểm các bản sao ngoài storage chính.

## 7. Thiết kế ranh giới dự án, khách hàng và tenant

Một repository đa sản phẩm có thể tạo bằng chứng liên quan nhiều **teams, customers, tenants và environments**. Một kho “security-results” chung với quyền đọc tất cả cho mọi developer tạo nguy cơ cross-project exposure.

### 7.1. Mô hình phân vùng

~~~text
Approved Evidence Service
|
|-- org-A / project-orders / environment-staging
|   |-- run-204 / metadata.json
|   |-- run-204 / report-redacted.sarif
|   '-- case-17 / restricted-raw-capture.enc
|
|-- org-A / project-auth / environment-staging
|   '-- run-311 / report-redacted.sarif
|
'-- tenant-partner-B / project-integration
    '-- run-078 / report-redacted.sarif
~~~

Tên đường dẫn chỉ minh họa **logical namespace**, không phải bucket hoặc thư mục hiện hữu. Phân vùng theo path/prefix chỉ có giá trị nếu **IAM policy, encryption context, application authorization và storage ACL** thực sự ngăn truy cập ngang.

### 7.2. Rủi ro nhầm tenant trong automation

Một report có thể chứa dữ liệu tenant A, nhưng uploader nhận **tenant_id từ nhánh PR chưa tin cậy** và ghi sang prefix tenant B. Cách xử lý đúng:

1. Lấy **project/tenant mapping** từ cấu hình tin cậy, không lấy từ input do PR tự điều khiển.
2. Workload identity chỉ có quyền ghi vào **prefix đã gán**.
3. Không cho user sửa tên bucket/region/object key tùy ý.
4. Kiểm **tenant trong metadata** khớp danh tính uploader và project.
5. Thử negative authorization: token project A **không** list/read/write project B.
6. Audit và alert các request cross-boundary bị từ chối hoặc thành công bất thường.

### 7.3. Tách môi trường

**Production findings** và **lab synthetic captures** không nên dùng chung quyền đọc. Dữ liệu lab được phép chia sẻ rộng hơn không có nghĩa lưu raw production evidence ở cùng folder rồi gắn nhãn “training”. Khi môi trường staging có kết nối tới production IdP hoặc third-party service, đánh giá lại classification dựa trên **dữ liệu thật có thể thu được**.

## 8. Phân quyền theo cấp độ artifact và thao tác

Không phải mọi thành viên trong dự án cần tải **nguyên bản raw HTTP archive** chỉ để xem một finding. Có thể thiết kế nhiều lớp:

~~~mermaid
flowchart TD
    A["CI/DAST collection"] --> B["Restricted ingest/quarantine"]
    B --> C["Classification + secret/PII checks"]
    C --> D["Redacted finding evidence"]
    C --> E["Encrypted raw evidence (exceptional)"]
    D --> F["Project developer + AppSec readers"]
    E --> G["Case-assigned restricted reviewers"]
    C --> H["Metadata + checksum + access audit"]
    H --> I["Auditor under approved scope"]
~~~

### 8.1. Đọc, ghi, sửa và xóa cần tách rời

| Quyền | Rủi ro nếu cấp quá rộng |
| --- | --- |
| **List** | Lộ tên dự án, vulnerabilities và customer relationships |
| **Read summary** | Lộ kết luận và bề mặt tấn công ở mức tổng hợp |
| **Read raw** | Lộ source, secrets, PII, session tokens |
| **Create/upload** | Có thể cài report giả, bơm dữ liệu độc hại |
| **Overwrite/edit** | Có thể xóa/chỉnh bằng chứng của incident |
| **Delete** | Có thể phá quy trình forensic/audit |
| **Change retention** | Có thể giữ quá hạn hoặc xóa trước thời hạn |
| **Manage permissions** | Leo thang quyền, đọc dữ liệu ngoài mục đích |
| **Export/share link** | Tạo bản sao nằm ngoài lifecycle gốc |

Một uploader trong CI lý tưởng chỉ có **create** vào đích đã định, không có read/list/delete toàn kho; người đọc report đã redact không có quyền đổi retention.

## 9. Lưu ở đâu: thiết kế nơi chứa bằng chứng

Vị trí lưu không chỉ là đường dẫn. Cần chọn **hệ thống, vùng địa lý, chủ sở hữu, cơ chế truy cập, backup, retention và khả năng xóa** tương ứng với dữ liệu. Một thư mục trên laptop không có IAM tập trung và lifecycle thường **không phù hợp** để giữ lâu dài raw authenticated captures.

### 9.1. Các vị trí thường gặp

| Vị trí | Dùng phù hợp | Cảnh báo |
| --- | --- | --- |
| **CI workspace tạm** | Xử lý report trong thời gian job | Runner có thể shared, có cache/snapshot và bị hủy đột ngột |
| **CI artifact store** | Báo cáo redacted, logs phục vụ PR | Kiểm default visibility, download permissions và retention-days |
| **Security evidence repository** | Findings và evidence có cấu trúc theo project | Cần ACL, versioning, audit, encryption và deletion |
| **Restricted object storage** | Raw captures thật sự cần lưu, có owner | Bucket policy, KMS, region, signed URL, lifecycle và hold |
| **Issue tracker** | Summary, decision, link tới evidence | Không phù hợp để dán bearer tokens hoặc đầy đủ HAR |
| **SIEM/audit log store** | Metadata truy cập và hành động | Không mặc định đẩy raw session hoặc full response vào logs |
| **Local analyst workstation** | Phân tích ngắn hạn trong sandbox được quản lý | Disk encryption, temp files, backups, downloads và sync |
| **External SaaS/plugin/AI tool** | Chỉ khi provider/transfer/use được duyệt | Vùng lưu, subprocessors, retention, train/use data và access terms |

Một **link đến artifact** không đảm bảo người nhận có quyền; một **signed URL** lại có thể cho phép truy cập không cần login cho tới khi hết hạn. Nên hạn chế thời gian hiệu lực, đối tượng nhận và tránh chép URL ký vào kênh công khai hoặc logs.

### 9.2. Sơ đồ luồng lưu trữ đề xuất

~~~mermaid
flowchart LR
    A["Scanner/Tester"] --> B["Isolated temporary workspace"]
    B --> C["Classify + validate + redact"]
    C --> D["Project-scoped redacted artifact store"]
    C --> E["Restricted encrypted raw vault if justified"]
    C --> F["Minimal metadata + checksums"]
    D --> G["Issue tracker links"]
    E --> H["Authorized case reviewers"]
    F --> I["Audit and retention controller"]
    I --> J["Expiration / hold / delete validation"]
~~~

**Điều kiện tiên quyết:** quarantine/temporary workspace cũng là dữ liệu nhạy cảm. Nó phải có quyền truy cập hạn chế, không được tự ghi vào build logs, không để runner từ PR khác đọc, và phải có lifecycle dọn sau khi xử lý.

### 9.3. Khác nhau giữa storage location và share location

Report có thể ở bucket vùng được duyệt nhưng bị tải xuống laptop, sync lên ổ cá nhân, chép vào ticket hoặc gửi qua email. Mọi nơi đó là **một bản sao mới với kiểm soát riêng**. Đừng kết luận “data residency compliant” chỉ vì bucket gốc đặt đúng region nếu export/download không được quản trị.

## 10. Vị trí địa lý, nhà cung cấp và giới hạn truyền dữ liệu

Một số hợp đồng hoặc luật có thể ràng buộc **nơi lưu trữ/xử lý dữ liệu**, kể cả support access, logs, backups và bên thứ ba. Không thể áp một quy định địa lý giống nhau cho mọi dự án hoặc quốc gia; phải dựa vào **data classification, hợp đồng và ý kiến bộ phận có thẩm quyền**.

### 10.1. Câu hỏi trước khi chuyển evidence

1. Data owner và **data controller/processor roles** trong tổ chức là ai?
2. Dữ liệu là **mã nguồn nội bộ**, **dữ liệu cá nhân** hay **secrets**?
3. Region lưu, backup, disaster recovery và telemetry ở đâu?
4. Nhà cung cấp có **subprocessors** hoặc support personnel từ vùng khác không?
5. Dữ liệu có được dùng cho **analytics, model training hoặc service improvement** theo hợp đồng không?
6. Kênh xuất có cho người nhận **download và chia sẻ tiếp** không?
7. Retention/delete request có áp dụng được **ở primary và replicas/backups** không?
8. Có approval/legal assessment cho **cross-border transfer** khi cần không?

### 10.2. Ví dụ hai lựa chọn

~~~text
Option A:
  Scanner runs in approved project CI.
  Redacted SARIF stored in region assigned to project.
  Raw HAR, if needed, stored separately under restricted access.
  Issue tracker contains finding summary and protected link.

Option B:
  Scanner uploads full authenticated HAR to unapproved public paste service.
  Full cookie and customer response body are retained without expiry.

Decision:
  A may be acceptable if all relevant controls pass.
  B is not an acceptable evidence workflow.
~~~

Mục tiêu là **giảm đường dữ liệu và kiểm nơi dữ liệu đến**, không phải chỉ đặt tên folder “secure”.

### 10.3. Storage region phải được kiểm từ hệ thống thật

Không suy region từ URL marketing hoặc tên bucket. Cần kiểm **cloud resource configuration, backup policy, encryption key location, replica settings, logging pipeline và vendor commitments** theo quyền truy cập được cấp. Nếu không thể xác minh, báo **LOCATION_UNVERIFIED** và giữ evidence trong hệ thống đã duyệt cho tới khi được phép chuyển.

## 11. Mã hóa dữ liệu khi truyền và khi lưu

Encryption cần thiết nhưng **không thay phân quyền và tối thiểu hóa**. Một raw HAR được mã hóa trong bucket vẫn có nguy cơ bị đọc nếu toàn bộ developer đều có quyền giải mã hoặc secret KMS nằm công khai trong CI logs.

### 11.1. Hai lớp mã hóa

- **In transit:** dùng TLS thích hợp cho scanner → evidence API/object store, người đọc → artifact store, và giữa các service. Xác thực endpoint, tránh gửi token qua HTTP không bảo vệ.
- **At rest:** dùng encryption do platform quản lý hoặc application-level encryption theo classification. Kiểm **key management, rotations, separation of duties và restore**.

### 11.2. Quản lý khóa

| Rủi ro | Biện pháp |
| --- | --- |
| Key hardcoded trong repo | Secret manager/KMS và workload identity |
| CI job có quyền giải mã mọi dữ liệu | Quyền theo project, purpose và prefix |
| Key và encrypted data cùng chia sẻ công khai | Tách IAM/key policy và network controls |
| Không biết ai giải mã | Audit cryptographic operations và data access |
| Rotation làm mất khả năng đọc evidence còn hạn | Test key rotation và recovery đúng policy |
| Xóa key trước legal hold kết thúc | Quy trình có owner, scope và approval |

**Cryptographic erasure** bằng cách hủy key chỉ có ý nghĩa nếu toàn bộ bản sao phụ thuộc key đó và không tồn tại plaintext ở cache, snapshots hay exports. Không coi “đã xóa key” là bằng chứng xóa sạch khi bản sao đã được tải xuống.

### 11.3. Mã hóa không tự chống chỉnh sửa

Để chứng minh tính toàn vẹn, cần **hash có provenance**, versioning/write-once khi phù hợp, quyền ghi giới hạn và audit trail. Hash của file giúp phát hiện thay đổi bit, nhưng **không xác nhận file ban đầu là dữ liệu thật** nếu người tạo file hoặc manifest chưa được tin cậy.

## 12. Tối thiểu hóa dữ liệu và che bí mật

**Redaction** loại bỏ thông tin không cần thiết trước khi chia sẻ. **Masking** che một phần, **pseudonymization** thay identifier nhưng có thể khôi phục qua mapping, **anonymization** đòi hỏi không còn khả năng nhận diện hợp lý theo bối cảnh, còn **encryption** bảo vệ nội dung có thể giải mã. Những khái niệm này **không đồng nghĩa**.

### 12.1. Ví dụ request có secret

~~~http
GET /lab/orders/A1 HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer REAL_TEST_TOKEN_DO_NOT_STORE
Cookie: lab_session=REAL_TEST_SESSION_DO_NOT_STORE
X-Trace-ID: LAB-EVIDENCE-013

~~~

Đây là **placeholder minh họa**, không phải token hợp lệ. Bản report được phép chia sẻ nên là:

~~~http
GET /lab/orders/A1 HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer [REDACTED]
Cookie: [REDACTED]
X-Trace-ID: LAB-EVIDENCE-013

~~~

Nếu cần chứng minh actor, ghi **user-a-lab/tenant-a và phương thức xác minh identity** thay vì lưu token raw. Có thể cần giữ raw capture tạm thời trong restricted vault cho một case đã duyệt, nhưng không copy nó vào ticket.

### 12.2. Các trường cần kiểm trước khi export

| Nguồn | Ví dụ dữ liệu cần loại/giảm |
| --- | --- |
| HTTP request | Authorization, Cookie, CSRF, API keys, IdP codes/assertions |
| HTTP response | Set-Cookie, refresh tokens, PII, tài khoản và internal IDs không cần |
| URL | Query token, signed URL, reset-password token |
| Headers | Proxy-Authorization, X-API-Key, custom credential header |
| JSON/XML body | Secrets, emails, tên, số điện thoại, số tài khoản, personal identifiers |
| SAST report | Literal secret trong code snippet, private repository path khi không cần |
| CI logs | Shell variables, debug headers, command arguments chứa credentials |
| Screenshots | Trình duyệt đã đăng nhập, tài khoản bên góc UI, tabs khác, notifications |
| Metadata | Định danh người test/khách hàng nếu không cần cho use case |

### 12.3. Redaction theo schema tốt hơn find-and-replace ngây thơ

Một phép tìm chuỗi **token=** có thể bỏ sót credential nằm ở cookie, header tùy biến, nested JSON, multipart hoặc query string đã encode. Thêm vào đó regex có thể **xóa quá nhiều** và làm mất bằng chứng. Thiết kế nên:

1. Phân tích dữ liệu theo **định dạng thật** (HTTP parser, JSON schema, SARIF schema).
2. Dùng **allowlist các trường được xuất** khi có thể.
3. Phân loại các fields bị cấm và **drop/redact** có kiểm chứng.
4. Kiểm **decoded và encoded variants**, nested structures và attachments.
5. Chạy kiểm tra tự động để tìm dấu hiệu bí mật, rồi **review mẫu thủ công**.
6. Giữ bản raw chỉ theo case/TTL/hạn quyền riêng và ghi linkage tới bản đã redact.
7. Nếu redaction thất bại, **fail closed**, không upload nguyên tệp.

Redaction không thay được **kiểm dữ liệu nguồn**: tốt nhất DAST dùng **synthetic users/objects** để không tạo PII thật từ đầu.

## 13. Chu kỳ sống của bằng chứng và các mốc lưu giữ

Một artifact thường đi qua nhiều trạng thái:

~~~mermaid
flowchart LR
    A["Collected"] --> B["Quarantined"]
    B --> C["Classified"]
    C --> D["Redacted / approved"]
    D --> E["Active investigation"]
    E --> F["Resolved / archived"]
    F --> G{"Hold or retention expired?"}
    G -->|Hold active| H["Restricted hold review"]
    H --> G
    G -->|Expired without hold| I["Delete primary, copies and verify"]
~~~

### 13.1. Các mốc cần ghi

| Mốc | Nghĩa | Vì sao quan trọng? |
| --- | --- | --- |
| **Collected at** | Lần đầu thu dữ liệu | Điểm khởi đầu retention theo policy |
| **Classified at** | Xác nhận loại dữ liệu và độ nhạy | Chọn nơi/ACL/lifecycle |
| **Ingested at** | Artifact vào kho chính | Đối chiếu trễ pipeline |
| **Review due at** | Hạn người được giao xem | Tránh evidence raw nằm chờ quá lâu |
| **Retention expires at** | Hết quyền giữ theo policy | Kích hoạt xóa/đánh giá hold |
| **Hold starts/ends** | Ngoại lệ lưu giữ có phê duyệt | Ngăn xóa trước khi nghĩa vụ được giải quyết |
| **Deleted at** | Thao tác xóa được thực hiện | Khác xác nhận đã xóa toàn bản sao |
| **Deletion verified at** | Xác minh phạm vi xóa theo khả năng hệ thống | Phục vụ audit |

**Ngày hết hạn** cần gắn với một sự kiện được policy định nghĩa: thu thập, kết thúc incident, đóng issue hay chốt báo cáo. Nếu mỗi team tự chọn điểm bắt đầu, các báo cáo cùng loại có thể bị lưu vô hạn dù mọi người đều nghĩ đã cài “90 ngày”.

### 13.2. Giữ metadata lâu hơn raw data

Ví dụ record tối thiểu sau khi raw capture đã hết hạn:

~~~yaml
evidence_record:
  evidence_id: EVID-ORDERS-204
  project: orders-api
  source_commit: synthetic-commit-abc
  scanner: zap
  finding_id: SEC-ORDERS-017
  evidence_class: authenticated_http_capture
  decision: confirmed_with_review
  raw_capture_status: deleted_after_retention
  raw_capture_hash: recorded_before_deletion
  reviewer: assigned-owner
  deletion_verification: linked_audit_event
~~~

Đây là **mẫu record nội bộ**, không phải schema chính thức của ZAP. Ngay cả **metadata** (project, path, hash, reviewer) cũng có thể nhạy cảm, nên cần classification và retention riêng; không tự coi nó là public.

## 14. Thiết kế thời gian lưu theo loại bằng chứng

Không có một TTL duy nhất phù hợp với mọi tổ chức. Ví dụ raw HTTP response có session token cần vòng đời rất ngắn, trong khi **quyết định xử lý lỗ hổng, thông tin bản sửa và audit** có thể cần lâu hơn theo yêu cầu được duyệt.

### 14.1. Bảng thời gian lưu minh họa, không phải quy định bắt buộc

| Loại | Thời gian ví dụ | Điều kiện bắt buộc |
| --- | --- | --- |
| Raw authenticated DAST capture có thể chứa token | Không lưu khi không cần; nếu phải giữ, ví dụ tối đa **24 giờ** trong quarantine | Restricted access, redaction ngay, revoke test session |
| Temporary CI workspace/cache chứa dữ liệu raw | Xóa cuối job; kiểm chế độ thu hồi ngay khi run fail | Không chia sẻ sang job/branch khác |
| Redacted SARIF/ZAP finding report | Ví dụ **30–90 ngày** phục vụ PR/triage | Chỉ người theo project, audit và TTL tự động |
| Remediation/verification evidence đã tối thiểu hóa | Ví dụ **90–180 ngày** theo release policy | Liên kết commit/issue, có owner |
| Incident/legal/compliance record | Theo nghĩa vụ thực tế được xác minh | Hold, quyền hạn, periodic review |
| Access audit metadata | Ví dụ **180–365 ngày** nếu policy cho phép | Access logs nhạy cảm và chống sửa |
| Test fixture/secrets | Hủy/revoke sau test khi không còn cần | Không giữ production-like credentials ngoài hạn |

**Các mốc 24 giờ, 30, 90, 180 và 365 ngày là ví dụ để học thiết kế.** Chúng không phải khuyến nghị pháp lý hay “default” của GitHub, GitLab, ZAP hoặc hệ thống cloud. Trong triển khai thật phải có **retention schedule chính thức** do data owner, security và legal/compliance phê duyệt.

### 14.2. Cách chọn TTL có cơ sở

Đặt câu hỏi:

1. Bằng chứng cần thiết để **triage/verify trong bao lâu** theo SLA?
2. Khi sửa lỗi, cần giữ gì để **so regression qua các releases**?
3. Dữ liệu có chứa **secret có thể sử dụng** hay **PII thật** không?
4. Có hợp đồng, yêu cầu pháp luật, điều tra hoặc tranh chấp cần lưu lâu hơn không?
5. Nếu một bản raw được xóa, **bản đã redact/metadata** có đủ đáp ứng nhu cầu còn lại không?
6. Storage provider có hỗ trợ **delete, retention lock, backup expiry và restore controls** đúng yêu cầu không?

Không dùng lý do “có thể một ngày nào đó cần” làm cơ sở lưu mãi mãi. Trái lại, không chọn TTL quá ngắn khiến mọi issue đã confirmed bị mất bằng chứng trước kỳ nghiệm thu.

### 14.3. Không gia hạn vô hạn theo mỗi lượt truy cập

Nếu TTL tự reset khi có người xem tệp, một artifact được tải mỗi tuần sẽ **không bao giờ hết hạn**. Chỉ cho **retention extension** khi có lý do, owner/approver và hạn mới rõ, ghi audit. Quyền đọc tệp không tự cho phép sửa ngày hết hạn.

## 15. Legal hold, incident hold và ngoại lệ lưu giữ

Đôi khi cần giữ bằng chứng ngoài thời gian thường lệ vì **tranh chấp, yêu cầu của cơ quan có thẩm quyền, điều tra incident hoặc nghĩa vụ hợp đồng**. Điều này phải là một **ngoại lệ quản trị** với giới hạn rõ, không phải một flag “keep forever” mà mọi developer có thể bật.

### 15.1. Mẫu hold record

~~~yaml
# Pseudocode quy trình, không phải API của object storage.
hold:
  id: HOLD-LAB-015
  reason: approved_incident_investigation
  referenced_case: SEC-ORDERS-017
  scope:
    evidence_ids: [EVID-ORDERS-204]
    excludes_unrelated_projects: true
  requester: incident-owner
  approver: designated-legal-or-security-authority
  start: recorded
  next_review_due: approved-review-date
  release_criteria: documented
  permissions: restricted_case_reviewers
  audit_logging: enabled
~~~

Một hold không mặc nhiên yêu cầu giữ **mọi bản raw, mọi token**. Nếu được bộ phận có thẩm quyền chấp thuận, vẫn có thể **thu hẹp dữ liệu** tới phần cần chứng minh, giữ checksum/provenance và loại secrets không liên quan. Quyết định này phải theo yêu cầu thực tế của hold.

### 15.2. Quy trình bật và gỡ hold

- Kiểm **căn cứ, phạm vi và người phê duyệt**.
- Thông báo hệ thống lifecycle để **không xóa nhầm** những evidence thuộc hold.
- Giữ **ACL nghiêm ngặt**, không biến hold thành thư mục chia sẻ.
- Theo dõi **ngày review kế tiếp**, không để hold không có owner.
- Khi hold kết thúc, tính lại **retention expiry** theo policy; xóa các bản đã hết hạn.
- Ghi quyết định và bằng chứng xóa/giải phóng hold trong audit record.

Nếu nghĩa vụ lưu giữ mâu thuẫn với yêu cầu xóa, **không tự ra kết luận pháp lý**; chuyển cho bộ phận phụ trách để xác định hành động hợp lệ.

## 16. Xóa bằng chứng không chỉ là xóa một object

Một artifact có thể tạo ra nhiều bản sao trong hệ thống:

~~~text
Raw HTTP request created by DAST
  |-- CI workspace tmp file
  |-- Scanner project/session file
  |-- Artifact upload object + old versions
  |-- Cache or runner snapshot
  |-- Issue tracker attachment
  |-- Chat/email export
  |-- Backup / replica / disaster recovery
  '-- Analyst local download
~~~

Xóa tại object store chính **không tự xóa** các bản sao này. Cần lập **data flow inventory** và xác định trách nhiệm/lifecycle cho từng nơi. Một số backups không thể xóa từng file ngay; khi đó phải biết **backup expiry, restore controls, re-deletion after restore và các giới hạn thực tế**.

### 16.1. Quy trình xóa có kiểm chứng

1. Xác nhận evidence ID đã **hết retention**, không có active hold.
2. Đọc danh sách **primary, versions, replicas, caches, attachments, exports** đã biết.
3. Thực hiện xóa theo **API/quy trình được ủy quyền**; không xóa file ngoài scope.
4. Kiểm xem platform có **soft delete/versioned object/retention lock** không.
5. Xác nhận **không còn truy cập được** qua authorized identity và những links từng được phát hành; kiểm theo quyền phù hợp.
6. Xem lifecycle cho **backups/replicas**, ghi phần chưa thể xóa ngay và ngày dự kiến theo policy.
7. Lưu **deletion receipt** tối thiểu, không chứa raw evidence.
8. Nếu một bản backup được restore, kích hoạt quy trình **re-apply deletion**.

### 16.2. Deletion receipt

~~~yaml
deletion_receipt:
  evidence_id: EVID-ORDERS-204
  policy_revision: RETENTION-V3
  approved_by: retention-controller
  hold_active: false
  primary_deleted: true
  versioned_copies_checked: true
  linked_artifact_references_checked: true
  backup_handling: follows_approved_expiry
  verification_result: documented
  audit_event_id: DELETE-LAB-204
~~~

Không ghi “securely erased everywhere” nếu chưa xác nhận backup, local exports và external systems. Ghi **khả năng xóa thực sự** và phần còn lại được kiểm soát.

## 17. Tính toàn vẹn và nguồn gốc bằng chứng

Một báo cáo đáng tin phải cho biết **ai tạo, lúc nào, công cụ nào, trên source commit hoặc image nào**, ai được sửa, và phiên bản nào được reviewer sử dụng. **Hash SHA-256** giúp nhận diện thay đổi bytes, nhưng không chứng minh file ban đầu được thu đúng nếu người tạo hoặc pipeline không đáng tin.

### 17.1. Manifest tối thiểu

~~~yaml
evidence_manifest:
  evidence_id: EVID-ORDERS-204
  source_commit: abc123-lab
  deployed_image_digest: recorded-if-dast
  scanner: codeql
  tool_version: recorded
  ruleset_version: recorded
  classification: confidential
  raw_sha256: recorded-in-protected-system
  redacted_sha256: recorded-in-protected-system
  created_at: recorded-with-timezone
  uploader: trusted-ci-workload
  retention_policy: APPROVED-V3
~~~

Đây là **mẫu metadata**, không phải chuẩn SARIF hoặc file chính thức. Hash raw và bản đã redact phải tách riêng; lưu manifest có quyền tương xứng, không chứa token hoặc toàn bộ HTTP response.

### 17.2. Chain of custody

~~~text
14:01 UTC  trusted CI run #204 creates redacted SARIF
14:02 UTC  manifest records checksum and commit
14:03 UTC  approved uploader stores the artifact
14:04 UTC  reviewer receives time-bound read permission
15:10 UTC  read event and reviewer decision are audited
Expiry    retention controller checks hold and deletes
~~~

Nếu report bị tải về và chỉnh sửa, checksum của object gốc không tự chứng minh bản sửa còn đáng tin. Cần xác minh hash hoặc chữ ký khi tiêu thụ, kết hợp trusted provenance và quyền ghi bị giới hạn.

### 17.3. Integrity không thay bảo mật

Một manifest có thể chứa **tên dự án, file paths, identities và hashes**, nên vẫn cần phân loại, ACL và thời hạn lưu. Signed manifest giúp xác minh **nguồn phát hành** trong điều kiện khóa ký được bảo vệ; nó không bảo đảm scanner đã quét đủ module hoặc finding là true positive.

## 18. Audit log: ai đã truy cập và đã làm gì?

Audit logs là một loại bằng chứng về **hành động với kho bằng chứng**. Chúng cần đủ để điều tra truy cập bất thường nhưng **không biến thành bản copy thứ hai của raw findings**.

### 18.1. Các sự kiện cần theo dõi

- **Create/upload:** danh tính uploader, evidence ID, project, classification, thời điểm, kết quả.
- **Read/download:** identity, scope, lý do hoặc case ID, response của policy engine.
- **Share/export:** artifact, người nhận, liên kết đã ký và hạn chia sẻ (không lưu token của link).
- **Grant/revoke:** ai cấp hoặc thu hồi, vai trò, thời hạn và phê duyệt.
- **Retention change:** policy cũ/mới, người yêu cầu, người duyệt.
- **Legal hold:** bật, gia hạn, review, gỡ và phạm vi evidence.
- **Delete/restore:** mục tiêu, kết quả và receipt.
- **Denied access:** truy cập sai tenant, hết hạn hoặc vượt classification.

### 18.2. Một audit event

~~~json
{
  "eventId": "AUDIT-LAB-308",
  "time": "2026-10-01T14:10:00Z",
  "actor": "reviewer-appsec-lab",
  "action": "read_redacted_evidence",
  "evidenceId": "EVID-ORDERS-204",
  "project": "orders-api",
  "decision": "allow",
  "policyVersion": "ACCESS-V2",
  "caseId": "SEC-ORDERS-017"
}
~~~

Đừng log **Bearer token, signed download URL, Cookie, request body hoặc đầy đủ response** để chứng minh ai đã tải. Chính audit store cũng cần encryption, integrity, RBAC, retention và kiểm soát xuất dữ liệu.

### 18.3. Giám sát bất thường

Một reviewer bình thường không nên có quyền xóa audit history của chính họ. Có thể cảnh báo khi identity tải một lượng lớn raw captures ngoài case được giao, thao tác **anonymous sharing**, thay đổi ACL/retention hàng loạt, nhiều lần denied ở project khác hoặc CI service account đọc lịch sử của mọi tenant. Tuy nhiên alert không tự chứng minh hành vi ác ý; cần triage và kiểm context.

## 19. Quản trị evidence đặc thù cho Semgrep, CodeQL, ZAP và Burp

Mỗi công cụ tạo báo cáo khác nhau. **Chọn retention và redaction theo nội dung**, không đánh đồng tất cả dữ liệu scanner là văn bản vô hại.

### 19.1. Semgrep

- JSON/SARIF chứa **rule ID, location, code snippet**, đôi khi có dataflow context.
- Ghi **source commit, ruleset version, scanner status và thời điểm chạy**.
- Với private repositories, đường dẫn và snippets có thể đủ để tiết lộ logic nhạy cảm.
- Không đẩy scanner API token, auth header của integration hoặc debug env vars vào job logs.
- Nếu sử dụng hosted scanning, kiểm **vendor, nơi lưu/xử lý, retention và quyền truy cập**.

### 19.2. CodeQL

- SARIF có **query ID, dataflow paths, file/line và selected query metadata**.
- CodeQL database chứa biểu diễn source/metadata; không chia sẻ nguyên database khi reviewer chỉ cần **một path redacted**.
- Lưu **CLI/query pack version, extraction status, required modules và resolved queries**, tránh gọi 0 findings là an toàn nếu query không chạy.
- Nếu xóa database sau run, giữ metadata/provenance đủ để tái tạo bằng build tin cậy trong thời hạn cho phép.

### 19.3. OWASP ZAP

- Authenticated HAR, session files hoặc raw HTTP captures có thể chứa **Authorization, Cookie, Set-Cookie, CSRF, IdP tokens, request/response bodies**.
- Chỉ quét **approved staging/lab** với synthetic identities; không giữ session token còn hiệu lực trong CI artifacts.
- Chia sẻ **redacted request/response excerpt** và evidence của auth/business controls, không đính kèm HAR đầy đủ vào PR.
- Nếu cần raw để điều tra, dùng restricted vault/TTL hẹp, đảm bảo **test token được revoke**.

### 19.4. Burp Suite Repeater

Repeater hỗ trợ xác minh thủ công nhưng **Burp project, HTTP history, screenshots và exports** cũng là bằng chứng nhạy cảm. Khi kết thúc ca, xóa local session data theo policy, kiểm disk/cloud sync, revoke test sessions và không bỏ quên raw request trong chat hoặc screenshots.

### 19.5. Phân bổ evidence theo công cụ

| Nguồn | Thứ nên giữ cho reviewer | Raw nhạy cảm |
| --- | --- | --- |
| Semgrep | Rule ID, source location, commit, snippet đã kiểm | Thường không cần toàn source |
| CodeQL | Query ID, path redacted, scan/query manifest | Database và raw SARIF chỉ khi thật sự cần |
| ZAP passive | Alert và HTTP excerpt không có credentials | Cần review nếu có response body |
| ZAP authenticated | Actor proof, operation coverage, redacted diff | Rất nhạy cảm, hạn giữ ngắn |
| Burp Repeater | Baseline, variant, business fields, verification status | Raw tokens không đưa vào ticket |
| CI | Source revision, tool version, exit/coverage, checksum | Không in env secrets |

## 20. CI/CD: runner không phải kho bằng chứng dài hạn

Một pipeline có thể tạo nhiều bản sao ở **workspace, caches, build artifacts, job logs, debug bundles, container layers, test reports và temp files**. Mỗi vị trí cần có owner, ACL, retention và cách cleanup.

### 20.1. Luồng upload an toàn

~~~mermaid
flowchart TD
    A["Trusted scan job"] --> B["Isolated temporary workspace"]
    B --> C["Validate schema, classification and scan health"]
    C --> D{"Secret/PII detected?"}
    D -->|Có| E["Redact or quarantine"]
    D -->|Không| F["Minimal report"]
    E --> F
    F --> G["Approved destination + scoped uploader"]
    G --> H["Hash, retention, audit metadata"]
    H --> I["Cleanup temp files and test identities"]
~~~

Nếu redaction thất bại, **không tự upload bản raw** và đánh dấu job thành công. Chuyển sang restricted quarantine với owner hoặc chặn publish theo policy.

### 20.2. Checklist của pipeline

1. Runner thực sự isolated, không chia sẻ temp workspace với PR khác.
2. Secret manager/workload identity phát hành credentials **ngắn hạn**.
3. Không in headers, DB connection strings hoặc IdP tokens trong debug logs.
4. Project/tenant/region được chọn từ **trusted policy**, không từ nhánh PR chưa tin cậy.
5. Kiểm **scan hoàn tất, đúng commit và expected modules** trước khi gắn kết quả.
6. Redact và kiểm export bằng schema/secret scan trước upload.
7. Uploader chỉ có create/write vào prefix đã duyệt, không đọc/xóa toàn kho.
8. Artifact store có ACL, encryption, expiry và logs phù hợp.
9. Cleanup chạy khi job thất bại/hủy theo khả năng platform; giám sát các lần cleanup không hoàn tất.
10. Không dùng token có quyền đọc raw evidence cho PR từ fork hoặc script của tác giả PR.

### 20.3. CI policy pseudocode

~~~yaml
# Mô tả nghiệp vụ, không phải GitHub/GitLab CI YAML có thể chạy.
evidence_pipeline:
  scan:
    revision: exact_ci_commit
    tools: [semgrep, codeql, zap_when_authorized]
    raw_output: isolated_ephemeral_workspace
  validation:
    require_scope: true
    require_scan_health: true
    require_classification: true
    redact_before_publication: true
    fail_on_unredactable_secrets: true
  publish:
    destination: fixed_approved_project_store
    uploader: scoped_short_lived_workload_identity
    artifact: minimal_redacted_report
    retention: approved_policy
    anonymous_read: false
    audit_downloads: true
  cleanup:
    temporary_files: remove_after_run
    test_sessions: revoke
    logs: approved_retention
~~~

Cần chuyển mô tả này sang **cấu hình thật** của CI, storage, IAM và scanner được tổ chức dùng. Không lấy đoạn minh họa làm bằng chứng rằng pipeline đã đáp ứng security policy.

## 21. Chia sẻ evidence qua ticket, chat và nhà cung cấp

Một artifact sau khi đã upload vẫn có thể rò rỉ khi được copy sang **PR comments, issue tracker, email, collaboration chat, AI assistants hoặc hệ thống hỗ trợ của vendor**. Các kênh này thường có cơ chế **đồng bộ, tìm kiếm, lưu phiên bản và backup** riêng.

### 21.1. Ba cấp độ chia sẻ

| Mục đích | Nội dung nên chia sẻ | Không nên chia sẻ |
| --- | --- | --- |
| PR feedback | Rule ID, đường dẫn file, mức độ và fix guidance | Full raw HAR, cookies hoặc private keys |
| Triage issue | Mô tả security property, redacted snippet/response, case ID | Dữ liệu khách hàng thật không liên quan |
| Audit/compliance | Provenance, policy version, reviewer decision, hash và receipt | Quyền truy cập raw không cần thiết |
| Vendor support | Tập dữ liệu đã tối thiểu hóa và được phê duyệt | Toàn bộ repo/trace bí mật theo mặc định |
| Incident response | Evidence cần thiết trong restricted case workspace | Public share links hoặc chat rộng |

Một **ticket có link tới raw capture** vẫn phải được bảo vệ: ticket viewer có thể nhìn thấy link, và nếu link được ký có thể tự đủ để mở dữ liệu. Tránh liên kết public hoặc signed URL sống quá lâu.

### 21.2. Quy trình chia sẻ tạm thời

1. Xác minh **người nhận** và mục đích họ cần xem.
2. Chọn **redacted summary**, chỉ escalated raw khi có lý do và approval.
3. Kiểm **provider/location/data transfer** nếu gửi sang nền tảng khác.
4. Tạo quyền đọc **theo project/case, thời hạn ngắn**, không cấp kho tổng.
5. Chia sẻ link hoặc ID qua kênh được phép, không gửi credentials kèm.
6. Ghi **ai được cấp, hạn dùng, artifact version và approval**.
7. Thu hồi quyền và xử lý bản sao sau khi nhiệm vụ hoàn tất.

### 21.3. Lưu ý với AI và tự động hóa

Khi dùng công cụ AI để hỗ trợ triage, không mặc định mọi dịch vụ đều có **cùng cách lưu, quyền truy cập và xử lý dữ liệu**. Chỉ chuyển **redacted excerpts** hoặc dữ liệu được phê duyệt; xác minh policy của môi trường tổ chức và hợp đồng provider trước. Không đính raw HAR chứa phiên đăng nhập vào prompt chỉ để nhờ tóm tắt.

## 22. Incident: khi bằng chứng bị lộ hoặc quyền truy cập bị sai

Nếu raw capture có Bearer token bị gửi lên artifact không hạn chế quyền, hành động đúng không phải chỉ **xóa bình luận**. Cần đánh giá token còn hiệu lực, nơi đã sao chép và người có thể truy cập.

### 22.1. Runbook phản ứng

~~~mermaid
flowchart TD
    A["Evidence leak detected"] --> B["Stop further sharing/uploads"]
    B --> C["Notify incident + data owner"]
    C --> D["Contain links, ACLs and compromised credentials"]
    D --> E["Assess copies, scope, sensitivity and access logs"]
    E --> F["Preserve minimal incident evidence under authorization"]
    F --> G["Remediate pipeline, rotate/revoke, verify fixes"]
    G --> H["Delete expired copies and document residual backup limits"]
    H --> I["Post-incident review and regression checks"]
~~~

### 22.2. Hành động theo nguyên nhân

| Loại sự cố | Hành động ưu tiên |
| --- | --- |
| Token/cookie còn hiệu lực lộ ra | Revoke/invalidate và đánh giá session scope |
| Object store public read | Đóng public access, kiểm log và links, kiểm tra mọi prefixes |
| PR comment chứa raw request | Hạn chế/xóa bản công khai theo quy trình, tìm mirrors/notifications |
| Log chứa password | Chặn log mới, rotate credentials, kiểm stored log copies và retention |
| Artifact sang sai region/provider | Dừng export, đánh giá data transfer và legal/compliance obligations |
| CI runner shared giữa tenants | Cô lập job, kiểm cache/workspace, tái cấp workload credentials |
| Evidence bị sửa hoặc mất | Bảo toàn audit, xác minh checksum và bản lưu được phép |

### 22.3. Không xóa mất dấu vết điều tra

Với sự cố có yêu cầu lưu giữ, nhóm cần phối hợp incident/legal owner trước khi xóa toàn bộ logs. Có thể giữ **record tối thiểu, redacted và được bảo vệ**, tránh để việc thu thập thêm bằng chứng làm rò rỉ thêm dữ liệu. **Sự cố lộ credential** khác với **finding về lỗ hổng app**; cả hai cần ticket và owner riêng.

### 22.4. Kiểm tra phục hồi

- Token đã bị thu hồi và test identity hoạt động đúng sau reset?
- Bucket/prefix không còn public?
- Signed links cũ đã hết hiệu lực hoặc được vô hiệu hóa theo khả năng platform?
- Tài liệu/PR/ticket không còn raw secrets?
- Cache/backups có phương án xử lý, retention hoặc hold?
- Pipeline đã có **regression test** cho path rò rỉ?
- Báo cáo incident có nêu **scope, người có quyền và mức độ chắc chắn**?

Không hứa “không ai đã tải” nếu audit log hoặc provider không cung cấp đủ khả năng chứng minh.

## 23. Chính sách evidence dạng cấu hình có thể kiểm toán

Một chính sách dễ vận hành phải mô tả **phân loại, nơi lưu, quyền, thời gian lưu, exception và tiêu chí xác minh**. Có thể quản lý văn bản chính sách bằng version control và dùng trusted CI evaluator kiểm tra một phần các quy tắc.

### 23.1. Policy YAML minh họa

~~~yaml
# MẪU QUẢN TRỊ, không phải file cấu hình cloud provider.
evidence_policy:
  id: DEVSECOPS-EVIDENCE-V3
  owner: security-data-governance
  scope: authorized-sast-and-dast
  classification:
    default_if_unknown: restricted
    raw_authenticated_http: restricted
    redacted_sarif: confidential
    inventory_metadata: internal_or_confidential
  storage:
    approved_regions: assigned_by_project_owner
    approved_raw_store: restricted-case-vault
    approved_redacted_store: scoped-artifact-repository
    forbid_anonymous_read: true
    require_encryption_in_transit: true
    require_encryption_at_rest: true
  access:
    deny_by_default: true
    human_sso_mfa: as_required_by_classification
    workload_credential: short_lived
    tenant_project_isolation: true
    raw_access_requires_case_approval: true
    audit_read_and_export: true
  retention:
    rules: referenced_from_approved_schedule
    no_unreviewed_extensions: true
    legal_hold_requires_approver: true
    verify_delete_and_backup_handling: true
  publication:
    require_sanitization: true
    block_on_redaction_failure: true
    fixed_trusted_destination: true
  testing:
    verify_cross_project_deny: true
    verify_expiry: true
    verify_cleanup_after_failed_job: true
~~~

Các giá trị **restricted-case-vault**, **scoped-artifact-repository** là tên gợi ý, không khẳng định kho có thật. Vùng lưu và retention phải được chốt theo project, hợp đồng và nghĩa vụ áp dụng; không hardcode một region chung cho mọi quốc gia.

### 23.2. Chính sách cần được thay đổi như thay đổi control bảo mật

- Chỉnh IAM/ACL hoặc mở rộng nhóm đọc phải có **review trước khi áp dụng**.
- Đổi retention có thể tạo rủi ro xóa quá sớm hoặc lưu quá lâu.
- Đổi vùng lưu hoặc vendor phải kiểm **data residency/transfer**.
- Đổi logic redaction phải có **positive và negative fixtures**.
- Đổi pipeline upload cần chạy **cross-tenant authorization tests**.
- Mọi thay đổi có **before/after diff, owner, approver, effective date và rollback**.

Nếu code CI của PR có thể sửa policy rồi tự chạy với đặc quyền mới, policy-as-code chưa thực sự tạo ranh giới tin cậy.

## 24. Case study: HAR xác thực bị lưu trong artifact chung

### 24.1. Bối cảnh

Giả sử dự án Java Spring có ZAP authenticated scan trên **staging cô lập**. Một CI job xuất HAR chứa request tới **GET /lab/orders/A1** bằng token user A synthetic. Sau đó pipeline đẩy **full HAR** vào kho artifacts có quyền đọc của toàn công ty và mặc định giữ lâu hơn nhu cầu triage.

Kịch bản trên là **tình huống giả định**, không phải sự cố thật.

### 24.2. Điều đã xảy ra

~~~text
13:00  ZAP runs with approved lab account A.
13:05  HAR is exported with Authorization and Cookie headers.
13:06  Artifact upload job does not redact.
13:07  Artifact becomes accessible to all repository readers.
13:20  AppSec notices raw tokens in download.
~~~

Điều rủi ro không nằm ở chỗ ZAP “sai”, mà ở **evidence handling**: raw auth context không được phân loại, quyền đọc quá rộng, và không có bước kiểm export.

### 24.3. Xử lý

1. Ngừng publication của job liên quan.
2. Thu hẹp ACL và xử lý link đã chia sẻ, theo incident process.
3. Revoke session/token của tài khoản test nếu có khả năng vẫn hiệu lực.
4. Kiểm audit và phạm vi các bản sao theo quyền hợp lệ.
5. Trong restricted workspace, tạo **redacted request/response** đủ mô tả finding.
6. Ghi checksum/provenance, chỉ publish bản đã kiểm.
7. Áp retention phù hợp cho raw quarantine và summary redacted, có legal hold nếu thực sự cần.
8. Bổ sung kiểm tự động cho Authorization/Cookie, nested JSON và query secrets.
9. Thử negative case: uploader từ PR không được phép đẩy raw file hoặc đổi bucket.
10. Kiểm deletion/backup handling và ghi post-incident lessons.

### 24.4. Bằng chứng cần giữ sau remediation

| Thành phần | Giữ thế nào |
| --- | --- |
| Security finding | ID, route, giả thuyết, status, remediation |
| Request đối chứng | Method/path, actor role, fields đã redact |
| Scan provenance | ZAP version, build, scope, timestamp |
| Upload failure root cause | Thiếu bước redaction/ACL, có owner |
| Raw HAR | Xử lý theo incident/hold và TTL được duyệt |
| Audit trail | Những access/export events tối thiểu |
| Regression control | Test ngăn raw tokens được xuất trong tương lai |

Nếu ticket ghi **fixed** chỉ vì xóa một artifact, đó là chưa đủ: cần kiểm **pipeline đã ngăn xuất raw lần sau** và bản sao cũ được xử lý đúng.

## 25. Phân công trách nhiệm và runbook vận hành định kỳ

Một chính sách evidence chỉ hoạt động khi **mỗi bước có người chịu trách nhiệm**: ai quyết định phân loại, ai quản lý storage, ai duyệt raw access, ai thực thi xóa và ai kiểm toán.

### 25.1. RACI tham khảo

R = thực hiện, A = chịu trách nhiệm cuối, C = được tham vấn, I = nhận thông báo.

| Hoạt động | AppSec | App/data owner | Platform/CI | Compliance/legal |
| --- | --- | --- | --- | --- |
| Phân loại finding/evidence | R | A | C | C khi dữ liệu nhạy cảm |
| Chọn nơi lưu và region | C | A | R | C |
| Cấu hình bucket/IAM/KMS | C | C | R/A theo kiểm soát tổ chức | I |
| Redaction và công bố report | R | A | R cho automation | C khi cần |
| Raw access theo case | R đề xuất | A phê duyệt | R thực thi quyền | C nếu có nghĩa vụ |
| Chọn retention schedule | C | A | R triển khai | C/A theo quy định tổ chức |
| Bật/gỡ legal hold | I/C | C | R thực thi | A theo thẩm quyền |
| Xóa/verification | C | A | R | C khi cần |
| Audit và incident | R/C | A/C | R/C | C |
| Quyết định risk exception | C | A hoặc risk approver | I | C theo policy |

Đây là sơ đồ vai trò gợi ý; tùy tổ chức, trách nhiệm **A** có thể nằm ở các nhóm khác. Cần văn bản chính thức của tổ chức để giải quyết xung đột giữa quyền quản trị storage và nghĩa vụ lưu giữ.

### 25.2. Công việc mỗi ngày hoặc sau run

1. Kiểm số **reports được tạo, được phân loại, được publish** và số file bị quarantine.
2. Xác nhận không có **scanner job thất bại nhưng đã upload report “clean”**.
3. Kiểm **raw authenticated captures** còn nằm trong workspace hay không.
4. Rà soát quyền tải xuống có phù hợp project/tenant không.
5. Theo dõi **pending redactions, expiring signed links và sessions cần revoke**.

### 25.3. Công việc theo chu kỳ

- So quyền hiện có với **active assignments và nhân sự**.
- Kiểm retention expiry, legal holds và deletion receipts.
- Thử restore có kiểm soát để đánh giá **backup lifecycle và re-deletion**.
- Kiểm snapshot/cache/new bucket không bị thêm ngoài inventory.
- Review data residency/provider changes và những exports ngoại lệ.
- Kiểm trường hợp một artifact raw vượt TTL do job hỏng, requester vắng mặt hoặc retention policy drift.
- Đánh giá **false positives của secret detection** và false negatives bằng bộ test được duyệt.

### 25.4. Báo cáo một policy violation

Một report vận hành phải có **evidence ID, project, classification, policy revision, sự kiện vi phạm, tác động, thời điểm, owner và containment action**. Không cần gắn raw secret vào ticket mới để chứng minh ticket cũ đã chứa raw secret.

## 26. Đo hiệu quả quản trị bằng chứng mà không tạo KPI sai lệch

Mục tiêu không phải “giữ nhiều dữ liệu nhất”, mà là **giữ đúng bằng chứng cho đúng người trong đúng thời gian**, ít rủi ro và có khả năng kiểm toán.

### 26.1. Chỉ số theo dõi

| Chỉ số | Cách hiểu đúng |
| --- | --- |
| **Classification coverage** | Tỷ lệ artifacts được gắn phân loại hợp lệ; không đếm UNKNOWN là safe |
| **Redaction pass rate** | Tỷ lệ report được kiểm trước khi publish; có mẫu số rõ |
| **Unapproved raw exports** | Số lần raw evidence ra khỏi trusted boundary; mục tiêu giảm và điều tra |
| **Expired evidence backlog** | Số artifacts đã hết hạn nhưng chưa có receipt hợp lệ |
| **Hold review overdue** | Số legal/incident holds thiếu review đúng hạn |
| **Access review completion** | Tỷ lệ quyền được kiểm và thu hồi khi không còn nhiệm vụ |
| **Cross-project denial tests** | Negative tests chứng minh tenant/project isolation |
| **Storage location compliance** | Tỷ lệ artifacts có provider/region/backup path được xác minh |
| **Audit completeness** | Các create/read/export/delete events cần thiết có đủ không |
| **Restore/deletion consistency** | Bản phục hồi có tái xuất evidence đã xóa không |
| **Average bytes per finding** | Theo dõi giảm raw data không cần thiết, không phá bằng chứng |
| **Triage reproducibility** | Finding có thể được reviewer kiểm lại bằng redacted evidence/test fixture |
| **Scan health completeness** | Report hợp lệ đi cùng commit/ruleset/extraction status |

### 26.2. Tỷ lệ đạt với mẫu số

~~~text
Illustrative monthly snapshot:
  Artifacts produced:                 120
  Classified before publication:      116
  Valid redacted publications:        104
  Quarantined for review:              12
  Unapproved raw exports detected:      1
  Expired artifacts awaiting deletion:  3
  Hold reviews overdue:                 2

Interpretation:
  Publication quality is incomplete.
  Raw export and expired backlog need owners.
  Do not report all 120 as compliant.
~~~

Số liệu giả định này không thể tự hiện thực tính tuân thủ. Ví dụ, 104 redacted publications có thể vẫn ở sai region. Phải đánh giá **đồng thời phân loại, quyền, nơi lưu và thời hạn**.

### 26.3. Anti-pattern KPI

- “0 raw evidence” có thể khiến reviewer mất khả năng xác minh nếu không có **redacted proof đủ dùng**.
- “100% báo cáo được lưu 365 ngày” không đo an toàn, có thể là over-retention.
- “Không có download bị từ chối” có thể do ACL quá rộng, không phải người dùng tuân thủ.
- “100% deletion success” nếu chỉ kiểm primary bucket có thể bỏ qua backups và exported copies.
- “0 incidents reported” không chứng minh an toàn khi không có monitoring hoặc kênh báo cáo.
- “Artifact size giảm 90%” không đủ nếu report không còn location/source path để khắc phục.

Tối ưu chi phí storage phải đi cùng **khả năng tái lập, tính toàn vẹn và phù hợp policy**, không chỉ xóa nhiều nhất.

## 27. Bài thực hành: thiết kế kho bằng chứng cho DevSecOps lab

### 27.1. Bối cảnh

Một nhóm duy trì ứng dụng Java Spring với các service **orders-api** và **admin-api** trong môi trường staging cô lập. CI chạy:

- **Semgrep**: rule-based SAST trên pull request.
- **CodeQL**: dataflow analysis trên Java database đúng build.
- **ZAP**: authenticated DAST trong lab bằng **user-a-lab/user-b-lab** và orders synthetic.
- **API integration tests**: xác minh positive/negative object authorization.
- **Issue tracker**: quản lý findings và reviewer decisions.

Không truy cập production hoặc tài khoản thật. Học viên thiết kế **chính sách và evidence flow**, không cần cố tình tạo rò rỉ dữ liệu ở một kho thật.

### 27.2. Nhiệm vụ A — Lập inventory

Lập bảng:

| ID | Artifact | Độ nhạy | Mục đích | Địa điểm dự kiến | Owner |
| --- | --- | --- | --- | --- | --- |
| E1 | Semgrep redacted JSON | ... | ... | ... | ... |
| E2 | CodeQL SARIF/dataflow | ... | ... | ... | ... |
| E3 | ZAP authenticated HAR | ... | ... | ... | ... |
| E4 | API A/B authorization evidence | ... | ... | ... | ... |
| E5 | Scan CI logs | ... | ... | ... | ... |
| E6 | Triage and risk decision | ... | ... | ... | ... |
| E7 | Access/deletion audit | ... | ... | ... | ... |

Với mỗi artifact, giải thích **có thật cần raw không** và nếu không thì bản đã tối thiểu hóa nên giữ trường nào.

### 27.3. Nhiệm vụ B — Vẽ quyền truy cập

Thiết kế RBAC/ABAC cho **developer Orders, AppSec reviewer, CI uploader, platform operator, auditor**. Yêu cầu:

1. Developer Orders xem redacted report của Orders nhưng bị từ chối raw capture không có case approval.
2. Developer Orders không list/read artifacts Admin hoặc tenant khác.
3. CI job Orders chỉ ghi vào project prefix được cấp; không thể xóa/read lịch sử toàn kho.
4. AppSec được đọc raw theo ticket và thời hạn có approval, có audit.
5. Auditor có metadata/decision cần thiết, không tự được xem session token.
6. Lifecycle service có quyền xóa hợp lệ nhưng không cấp thêm quyền nội dung cho người khác.

### 27.4. Nhiệm vụ C — Thiết kế retention

Chọn **mốc TTL minh họa** riêng cho E1–E7, nêu lý do theo SLA, sensitivity, chứng cứ nghiệm thu và khả năng xóa. Học viên phải nêu rõ **mốc bắt đầu tính TTL** và xử lý các trường hợp:

- Finding chưa được reviewer xử lý khi raw capture gần hết hạn.
- Case bị legal hold theo approval.
- PR bị hủy và CI workspace còn file.
- Evidence ở backup vượt TTL primary store.
- Một báo cáo đã được share bằng link có hạn 48 giờ.
- Dữ liệu khách hàng thật vô tình xuất hiện trong capture.

Không đưa ra con số bắt buộc theo luật mà không có căn cứ; các mốc thời gian là **kịch bản**.

### 27.5. Nhiệm vụ D — Thiết kế pipeline

~~~text
Test fixtures & approved identities
  -> Semgrep / CodeQL / ZAP
  -> Isolated temporary outputs
  -> Verify scan health + classify
  -> Redact content by parser/schema
  -> Restricted quarantine if redaction fails
  -> Upload minimized artifact to approved project store
  -> Attach protected link and provenance to issue tracker
  -> Time-bound access and audit
  -> Expiry / hold check / delete / receipt
~~~

Học viên phải giải thích **đường nào bị chặn nếu scan fail**, và **vì sao cần tách error của scanner khỏi finding “0 vulnerabilities”**. Không in raw HTTP vào debug logs.

### 27.6. Nhiệm vụ E — Thử negative controls

Kiểm bằng test harness/stub IAM được cấp, không cần tạo leak thật:

- User Orders cố list Admin object → **DENY**.
- Anonymous client mở raw artifact URL → **DENY**.
- Expired read grant → **DENY**.
- Uploader cố viết vào tenant khác → **DENY**.
- PR thay destination sang external bucket → **REJECT**.
- Report chứa Authorization token → **QUARANTINE**.
- Artifact hết hạn không có hold → **DELETE + receipt**.
- Artifact đang hold → **NO DELETE**, có reviewer và ngày xem lại.

### 27.7. Nhiệm vụ F — Case incident giả lập

Giả lập trên giấy một HAR có test token được đăng công khai. Nộp:

1. Thông báo và phạm vi containment.
2. Quy trình revoke token và kiểm những nơi đã share.
3. Xác định bản raw, redacted và backup copies.
4. Nơi lưu incident evidence, quyền và thời hạn.
5. Điều kiện đóng incident và regression tests.
6. Cách ghi **điểm không thể xác minh** nếu audit log không đủ.

### 27.8. Rubric

| Tiêu chí | Đạt khi |
| --- | --- |
| Data inventory | Đủ loại artifact, owner và classification |
| Least privilege | Human/workload IAM tách nhau, project/tenant deny |
| Storage | Region/provider, encryption và backup path được chỉ ra |
| Retention | Mỗi lớp có policy và expiry bắt đầu rõ |
| Raw handling | Secret/PII không đưa vào PR/ticket/public artifacts |
| Legal hold | Có approval, phạm vi, review và gỡ hold |
| Deletion | Có primary, copies, backups, receipt và limitations |
| Audit | Record truy cập và thay đổi không chứa token |
| Scan provenance | Source commit, tool/ruleset versions, scan health |
| Incident | Containment, revoke, scope và regression |
| Safety | Không dùng production user/data, không gửi active scan ngoài scope |
| Clarity | Có bản vẽ data flow và kiểm negative cases |

## 28. Kiểm thử chính hệ thống quản lý bằng chứng

Chính sách “chỉ người được phép xem” chưa đủ nếu không thử **negative cases**. Một kho evidence cần **self-tests** trên IAM, classification, retention, versioning, backup và publish pipeline. Thử bằng **artifacts synthetic** và identity mock/test; không cố tải dữ liệu của khách hàng thật để chứng minh ACL.

### 28.1. Ma trận 24 ca kiểm thử

| ID | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| EV-01 | Reviewer của Orders đọc redacted Orders report | ALLOW + audit |
| EV-02 | Reviewer Orders đọc Admin report | DENY + audit |
| EV-03 | Reviewer tenant A list tenant B | DENY |
| EV-04 | Anonymous client truy cập object URL | DENY |
| EV-05 | Token đã thu hồi đọc raw evidence | DENY |
| EV-06 | Temporary access hết hạn | DENY |
| EV-07 | CI upload vào prefix được gán | CREATE only, audit |
| EV-08 | CI uploader cố đọc raw history | DENY |
| EV-09 | CI uploader cố xóa artifact | DENY |
| EV-10 | PR từ fork tự thay bucket region | REJECT by trusted policy |
| EV-11 | Artifact có Authorization header | REDACT or QUARANTINE |
| EV-12 | Nested JSON chứa refresh token | REDACT or QUARANTINE |
| EV-13 | Signed link bị chia sẻ quá hạn | EXPIRED/DENIED |
| EV-14 | Report sai source commit | PROVENANCE_MISMATCH |
| EV-15 | Scanner fail nhưng upload clean report | BLOCK publication |
| EV-16 | Artifact trong quarantine không có owner | ESCALATE + TTL, không để vô hạn |
| EV-17 | Retention hết hạn, không hold | DELETE + receipt |
| EV-18 | Retention hết hạn, legal hold đang hiệu lực | PRESERVE scoped data |
| EV-19 | Hold kết thúc | Re-evaluate expiry and delete if due |
| EV-20 | Soft-deleted object còn version cũ | Detect and process per policy |
| EV-21 | Restore backup chứa evidence đã xóa | Re-apply deletion controls |
| EV-22 | Local reviewer download nằm ngoài managed device | DENY or require approved secure workspace |
| EV-23 | Audit event chứa bearer token | REJECT/redact logging |
| EV-24 | Policy thay đổi ACL/retention không có approver | REJECT deployment |

**ALLOW, DENY, QUARANTINE** là hành vi kỳ vọng trong test harness; không phải mọi cloud provider có trạng thái API đúng các chuỗi đó. Nếu một tính năng không được hỗ trợ, phải ghi **control gap** và giải pháp bù được duyệt.

### 28.2. Kịch bản đối chứng cho redaction

~~~text
Input synthetic headers:
  Authorization: Bearer TEST-SECRET-EXAMPLE
  Cookie: session=TEST-COOKIE-EXAMPLE
  X-Lab-Trace: LAB-204

Expected sanitized headers:
  Authorization: Bearer [REDACTED]
  Cookie: [REDACTED]
  X-Lab-Trace: LAB-204

Control:
  No TEST-SECRET-EXAMPLE or TEST-COOKIE-EXAMPLE
  may appear in published artifact, metadata or log.
~~~

Đây là **placeholder không có giá trị xác thực**. Cần test thêm secrets trong **query params, Set-Cookie, multipart, nested JSON, SARIF snippets và screenshots**. Một bộ redaction chỉ dựa vào hai header chưa đủ.

### 28.3. Thử đường xóa và khôi phục

~~~text
1. Create synthetic evidence with 1-day illustrative TTL.
2. Verify restricted read, deny anonymous read.
3. Mark expiry without legal hold.
4. Run lifecycle in test environment.
5. Verify primary and versioned copies per provider semantics.
6. Restore approved backup snapshot in isolated test environment.
7. Check deleted evidence is not re-exposed.
8. Record deletion limitation, receipt and owner.
~~~

Không chạy thao tác xóa recursive trên kho thật để tập luyện. Dùng **test prefix/bucket đã được cấp**, có rollback và quy trình vận hành phù hợp.

## 29. Câu hỏi tự đánh giá

**Câu 1.** Vì sao SARIF từ SAST cũng có thể được coi là dữ liệu nhạy cảm?

**Câu 2.** Vì sao một HAR từ ZAP authenticated scan thường cần kiểm soát chặt hơn report summary?

**Câu 3.** Khác nhau giữa finding, evidence, decision và audit record?

**Câu 4.** Least privilege và need-to-know áp dụng cho người review lỗ hổng ra sao?

**Câu 5.** RBAC và ABAC khác nhau thế nào khi kho có nhiều dự án/tenants?

**Câu 6.** Tại sao CI uploader không nên có read/list/delete toàn bộ bucket?

**Câu 7.** Quyền xem raw evidence có nên tự động có với mọi developer của project không?

**Câu 8.** Tại sao việc revoke tài khoản không xóa được mọi bản evidence người ấy đã tải?

**Câu 9.** Một bản báo cáo đã redact có thể được lưu ở mọi SaaS không?

**Câu 10.** Lưu bucket đúng region có tự bảo đảm mọi bản sao đúng data residency không?

**Câu 11.** Encryption at rest khác encryption in transit thế nào?

**Câu 12.** Mã hóa có thay cho ACL, audit và retention được không?

**Câu 13.** Redaction khác pseudonymization và anonymization ra sao?

**Câu 14.** Vì sao redaction nên dùng parser/schema thay cho regex đơn giản?

**Câu 15.** Tại sao không nên lưu raw token chỉ để chứng minh actor đã đăng nhập?

**Câu 16.** Điểm bắt đầu tính retention cần được định nghĩa thế nào?

**Câu 17.** Vì sao không có thời gian lưu duy nhất áp dụng cho mọi SAST/DAST evidence?

**Câu 18.** Điều gì có thể xảy ra nếu TTL tự gia hạn sau mỗi lần đọc?

**Câu 19.** Legal hold có cho phép mọi developer xem dữ liệu bị hold không?

**Câu 20.** Khi hold kết thúc, xử lý bằng chứng đã quá hạn ra sao?

**Câu 21.** Vì sao xóa một object ở primary bucket chưa chứng minh xóa hết?

**Câu 22.** Deletion receipt nên lưu gì và không nên lưu gì?

**Câu 23.** SHA-256 của artifact có chứng minh artifact đã được scanner thu đúng không?

**Câu 24.** Audit events nào đặc biệt quan trọng cho raw evidence?

**Câu 25.** Nếu scanner job lỗi nhưng báo cáo không có findings, nên phân loại thế nào?

**Câu 26.** PR từ fork thay upload destination sang bucket bên ngoài thì xử lý thế nào?

**Câu 27.** Một HAR có test token bị xuất công khai cần những bước xử lý chính nào?

**Câu 28.** Tại sao 0 access-denied events chưa chứng minh ACL là tốt?

**Câu 29.** Các bài self-test nào chứng minh retention/legal hold hoạt động?

**Câu 30.** Khi nào có thể đánh dấu quản trị bằng chứng của một CI run đạt yêu cầu?

### Gợi ý đáp án

1. SARIF có thể chứa snippets, secrets, source paths, endpoints và dataflow logic chưa công bố.
2. HAR có raw headers, cookies, tokens, bodies và khả năng tái sử dụng session.
3. Finding là vấn đề được nêu; evidence là chứng cứ; decision là kết luận xử lý; audit ghi người/hành động.
4. Chỉ cấp dữ liệu đúng nhiệm vụ trong thời hạn cần, không cấp raw nếu redacted report đủ.
5. RBAC theo vai trò; ABAC còn xét project, tenant, classification, purpose và expiry.
6. Để giảm blast radius, ngăn xem dữ liệu ngoài run và ngăn tự xóa bằng chứng.
7. Không. Cần theo classification, case assignment và approval; mặc định dùng summary.
8. Bản copy offline, email, screenshots và local downloads có lifecycle khác.
9. Không. Phải kiểm provider, region, hợp đồng, retention, security controls và quyền chia sẻ.
10. Không. Replicas, backups, support, logs và exports có thể ở vùng khác.
11. In transit bảo vệ đường truyền; at rest bảo vệ dữ liệu trên storage, đều cần endpoint/key controls.
12. Không. Key có thể bị lộ hoặc quá nhiều người được decrypt, còn retention/audit vẫn cần.
13. Redaction loại bỏ trường; pseudonymization còn có mapping; anonymization phải đạt mức khó tái định danh theo bối cảnh.
14. Secrets có thể nằm trong nested JSON, custom headers, URL encoded hoặc binary fields mà regex bỏ sót.
15. Dùng identity proof/role/tenant synthetic và restricted reviewer record; token sống làm tăng rủi ro.
16. Chọn và ghi sự kiện chuẩn như collected_at hoặc case closure, nhất quán theo policy.
17. Nhu cầu triage, độ nhạy, nghĩa vụ pháp lý/hợp đồng và backup khác nhau theo loại dữ liệu.
18. Artifact được đọc định kỳ có thể không bao giờ hết hạn, gây over-retention.
19. Không. Hold chỉ ảnh hưởng nghĩa vụ giữ, ACL phải tiếp tục giới hạn.
20. Đánh giá lại expiry, xóa nếu không còn căn cứ lưu và giữ receipt.
21. Object versions, replicas, cache, backup, issue attachments và local copies có thể vẫn tồn tại.
22. Evidence ID, policy, hành động/xác minh, backup limitations, audit ID; không lưu lại raw token.
23. Không. Hash phát hiện byte changes, chưa xác nhận trusted collection hay scanner coverage.
24. Upload, read/download, export, grant/revoke, retention change, hold, delete, restore và denied access.
25. SCAN_FAILURE/INVALID_EVIDENCE; không được gọi “0 vulnerabilities” hợp lệ.
26. Trusted policy phải từ chối; uploader không nhận destination từ PR chưa tin cậy.
27. Stop sharing, notify owner, contain access, revoke token, assess copies/logs, preserve necessary evidence, remediate và test.
28. Có thể do ACL mở quá rộng hoặc không có audit; cần negative cross-project/anonymous tests.
29. Expired-without-hold phải xóa; active-hold giữ đúng scope; hold-release kích hoạt đánh giá lại; restore không làm lộ bản đã xóa.
30. Khi scope/provenance hợp lệ, classified, redacted, đúng project/region/ACL, có retention/audit/cleanup và không có blocker chưa xử lý.

## 30. Checklist nghiệm thu và kết luận

### 30.1. Checklist đưa vào vận hành

| Nhóm | Tiêu chí đạt |
| --- | --- |
| **Mục đích** | Bằng chứng chứng minh finding hoặc scan health cụ thể |
| **Phân loại** | Đánh giá nội dung thực, áp mức nhạy cảm cao nhất |
| **Tối thiểu hóa** | Chỉ giữ data/fields cần thiết, synthetic khi có thể |
| **Redaction** | Schema-aware, đã kiểm secrets/PII, lỗi thì quarantine |
| **Human IAM** | SSO/MFA và quyền theo vai trò/project/case/thời hạn |
| **Workload IAM** | CI short-lived, fixed destination, deny cross-project |
| **Separation of duties** | Người upload không tự cấp quyền hoặc xóa lịch sử |
| **Nơi lưu** | Provider/region/backup paths được xác minh và phê duyệt |
| **Mã hóa** | TLS + at-rest encryption, key permissions và audit |
| **Nguồn gốc** | Commit/image, tool/ruleset, checksum, timestamps |
| **Thời gian lưu** | Schedule chính thức, TTL và mốc bắt đầu rõ |
| **Legal/incident hold** | Có owner/approver, scope, periodic review |
| **Xóa** | Kiểm primary, versions, replicas, exports và backup limits |
| **Audit** | Đọc/tải/chia sẻ/xóa có log không chứa secrets |
| **Incident** | Có containment, revoke, notifications và remediation |
| **CI publication** | Scanner/scope/commit hợp lệ, raw không tự public |
| **Kiểm thử** | Deny anonymous/cross-tenant, expiry, restore và redaction tests |
| **Trách nhiệm** | RACI, owner và escalation path rõ |
| **Tuân thủ** | Hợp đồng/quy định áp dụng được bộ phận có thẩm quyền xác nhận |
| **Kết quả** | Có evidence record, reviewer decision và điều kiện đóng |

### 30.2. Quy tắc dễ nhớ

~~~text
COLLECT MINIMALLY
  -> CLASSIFY BEFORE SHARING
  -> REDACT BY SCHEMA
  -> STORE IN APPROVED PLACE
  -> GRANT TIME-BOUND ACCESS
  -> AUDIT AND VERIFY INTEGRITY
  -> APPLY TTL OR APPROVED HOLD
  -> DELETE COPIES AND RECORD RECEIPT
~~~

### 30.3. Kết luận

**Bằng chứng kiểm thử bảo mật không nên được bảo vệ kém hơn hệ thống mà nó dùng để kiểm tra.** Một kết quả Semgrep, CodeQL hay ZAP có thể giúp phát hiện và xác minh lỗ hổng, nhưng nếu để lộ **source code, PII, session token hoặc chi tiết hệ thống chưa được vá**, nó tạo thêm rủi ro cho tổ chức.

Ba câu hỏi vận hành quan trọng nhất là **ai có quyền truy cập**, **bằng chứng được lưu ở đâu**, và **khi nào phải xóa hoặc giữ theo ngoại lệ hợp lệ**. Câu trả lời cần dựa trên **phân loại, least privilege, data location, encryption, redaction, retention, legal hold, audit và kiểm tra xóa qua các bản sao**. Không thể chỉ dựa vào một bucket private hoặc một tham số retention-days để kết luận toàn bộ chuỗi bằng chứng an toàn.

Trong module **DEVSECOPS_SAST_DAST**, việc triển khai Semgrep, CodeQL và OWASP ZAP vào CI/CD chỉ thực sự đáng tin khi **findings có thể xác minh, scan health có bằng chứng và artifact lifecycle được kiểm soát**. Chọn **bằng chứng tối thiểu nhưng đủ dùng**, cấp quyền đúng người, lưu đúng vị trí, giữ đúng thời hạn và có khả năng kiểm toán cả lúc xóa là nền tảng để vận hành DevSecOps an toàn, hiệu quả và có trách nhiệm.
