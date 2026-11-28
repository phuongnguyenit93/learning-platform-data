# Export authorization: kiểm kê và bảo vệ quyền xuất dữ liệu

**Export authorization** là quá trình xác định một principal có được phép trích xuất một tập dữ liệu cụ thể, ở định dạng và phạm vi nhất định, vào một thời điểm và đích nhận xác định hay không. Xuất dữ liệu có thể diễn ra qua API, giao diện quản trị, báo cáo định kỳ, bulk download, data warehouse, object storage, email, SFTP hoặc một job xử lý nền.

Trong quản lý bề mặt tấn công, **export authorization surface** gồm endpoint tạo export, truy vấn chọn dữ liệu, policy engine, identity của người yêu cầu và worker, bộ lọc tenant/object/field, hàng đợi job, file tạm, kho lưu trữ, signed URL, destination connector, webhook, audit và cơ chế xóa dữ liệu. Export thường tập hợp nhiều bản ghi vào một artifact có thể tải hoặc chia sẻ; một lỗi authorization có thể làm lộ dữ liệu hàng loạt dù từng màn hình đọc dữ liệu riêng lẻ đã được bảo vệ.

Không được xem export là một thao tác đọc thông thường. Export có thể tạo bản sao dữ liệu tồn tại ngoài hệ thống nguồn, vượt qua kiểm soát truy cập theo từng màn hình, được thực thi bất đồng bộ sau khi quyền của người yêu cầu thay đổi, hoặc được tải bởi một principal khác. Mỗi lần export cần được authorize theo subject, action, object, context, purpose, destination và thời điểm thực hiện; việc tạo file, lưu file và tải file đều là các điểm thực thi policy.

## 1. Export là một hành động truy cập dữ liệu có rủi ro cao

Export cho phép lấy một tập dữ liệu ra khỏi luồng xử lý thông thường. Tập dữ liệu có thể gồm một bản ghi, nhiều object, toàn bộ tenant, một khoảng thời gian, một báo cáo tổng hợp hoặc dữ liệu được join từ nhiều nguồn. Tác động phụ thuộc cả số lượng lẫn độ nhạy cảm: một file nhỏ có thể chứa dữ liệu định danh, thông tin tài chính hoặc credential; một file lớn có thể gây rò rỉ hàng triệu bản ghi.

Các trường hợp phổ biến:

- Người dùng tải CSV/XLSX/PDF từ trang báo cáo.
- Admin export danh sách thành viên, audit event hoặc cấu hình tenant.
- API tạo file JSON/CSV cho hệ thống tích hợp.
- Background worker tạo báo cáo định kỳ rồi gửi link tải.
- Data pipeline đẩy dữ liệu đã chọn sang warehouse hoặc đối tác.
- Support operator tải dữ liệu để điều tra ticket.
- Người dùng yêu cầu bản sao dữ liệu cá nhân hoặc hồ sơ theo quy trình được duyệt.
- Một dịch vụ nội bộ export snapshot để phục vụ migration hoặc reconciliation.

Export có thể tạo các rủi ro sau:

- **Broken Object Level Authorization (BOLA):** caller thay ID hoặc filter để lấy object không thuộc quyền.
- **Tenant escape:** query bỏ sót tenant predicate hoặc worker chạy dưới service identity quá rộng.
- **Excessive data exposure:** file chứa field mà người dùng không được xem trên UI/API thông thường.
- **Bulk exfiltration:** endpoint cho phép export quá nhiều bản ghi hoặc lặp job để vượt quota.
- **Privilege confusion:** job nền dùng quyền của service thay cho quyền đã được xác minh của requester.
- **Delivery leakage:** signed URL, email attachment hoặc destination có thể truy cập bởi người khác.
- **Stale authorization:** quyền bị thu hồi sau khi job được tạo nhưng file vẫn được tải.
- **Secondary copy risk:** file tạm, cache, backup hoặc bản sao ở bên thứ ba tồn tại quá lâu.

### 1.1. Phân biệt các bước trong vòng đời export

| Bước | Hành động | Câu hỏi authorization |
|---|---|---|
| Request | Tạo yêu cầu export | Ai được yêu cầu loại export này? |
| Selection | Chọn record, field, filter và khoảng thời gian | Caller được chọn những dữ liệu nào? |
| Execution | Truy vấn và tạo artifact | Quyền nào được dùng khi đọc từng object/field? |
| Storage | Lưu file hoặc snapshot | Ai được ghi/đọc file và file thuộc tenant nào? |
| Delivery | Tạo link, gửi email hoặc chuyển đến destination | Ai là recipient hợp lệ và đích nào được phép? |
| Download/access | Tải hoặc truy cập artifact | Quyền còn hiệu lực tại thời điểm tải không? |
| Expiry/deletion | Hết hạn, thu hồi hoặc xóa file | Bản sao và link có bị vô hiệu hóa không? |

Một quyết định “được phép export” tại bước request không tự động cấp quyền vô thời hạn cho mọi bước còn lại. Cần định nghĩa rõ quyền được kiểm tra ở thời điểm nào, có kiểm tra lại hay không và quyền đó áp dụng cho dữ liệu nào.

## 2. Mô hình authorization: subject, action, object và context

Một quyết định export cần xét ít nhất bốn thành phần:

- **Subject:** người dùng, service principal, workload hoặc operator thực hiện hành động.
- **Action:** loại export, ví dụ `customer.export`, `audit.download`, `report.generate` hoặc `tenant.backup`.
- **Object:** record, collection, report, tenant, dataset, field hoặc artifact được truy cập.
- **Context:** tenant, purpose, thời gian, môi trường, thiết bị, trạng thái consent, classification, destination, approval và các điều kiện nghiệp vụ.

Ví dụ, một nhân viên có role `report_viewer` có thể xem báo cáo tổng hợp nhưng không nhất thiết được export dữ liệu chi tiết. Một tenant admin có thể export dữ liệu trong tenant của mình nhưng không được chọn tenant khác. Một support engineer có thể xem metadata đã redacted trong ticket nhưng không được tải toàn bộ hồ sơ khách hàng. Quyết định phải dựa trên policy cụ thể thay vì chỉ kiểm tra role tổng quát.

### 2.1. RBAC, ABAC và relationship-based authorization

| Mô hình | Cách dùng trong export | Giới hạn cần lưu ý |
|---|---|---|
| RBAC | Role cho phép action như `report.export` | Role thường quá rộng nếu không gắn object/tenant/field scope |
| ABAC | Policy xét thuộc tính user, object, purpose, classification, time và destination | Attribute phải đến từ nguồn tin cậy và có semantics rõ |
| ReBAC | Quyền dựa trên quan hệ owner, team, project hoặc organization | Quan hệ cần được kiểm tra tại thời điểm truy cập |
| Policy combination | Kết hợp role, attribute, relationship và explicit deny | Cần quy tắc precedence và hành vi khi policy engine lỗi |

Trong hệ thống nhiều tenant, RBAC thường chỉ là lớp đầu. Cần thêm tenant binding và object-level authorization. Với dữ liệu nhạy cảm, ABAC có thể áp dụng purpose, classification, consent, geography hoặc retention condition. Không dùng một role `admin` chung làm đường tắt cho mọi loại export nếu quyền đó không thực sự cần.

### 2.2. Deny by default và explicit deny

Nếu policy không có rule cho action, object hoặc destination, mặc định từ chối. Explicit deny nên thắng allow khi dữ liệu đang bị legal hold, export bị khóa do incident, tenant có hạn chế hoặc destination nằm ngoài allowlist. Policy engine không phản hồi, context thiếu hoặc attribute không xác minh được cũng cần có hành vi được định nghĩa; với dữ liệu nhạy cảm, không được âm thầm chuyển sang allow.

## 3. Kiểm kê export authorization surface

Inventory cần nối được endpoint, export type, data source, policy, worker, artifact store và recipient. Cùng một giao diện có thể gọi nhiều backend; cùng một worker có thể xử lý export của nhiều tenant.

| Nhóm | Trường cần ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Export operation | ID, name, API/route, format, owner | Những thao tác export nào tồn tại? |
| Subject | User, service, admin, support, automation | Ai có thể khởi tạo? |
| Action | Export type, scope, purpose | Hành động được cấp quyền cụ thể là gì? |
| Object/data | Dataset, table, record, field, report | Dữ liệu nào có thể được lấy? |
| Tenant | Tenant ID, organization, project, region | Ranh giới dữ liệu được xác định ra sao? |
| Policy | RBAC/ABAC/ReBAC rule, deny, approval | Điều kiện allow/deny là gì? |
| Context | Purpose, consent, classification, time | Attribute đến từ nguồn nào? |
| Query | Filter, sort, join, pagination, snapshot | Có thể mở rộng phạm vi bằng input nào? |
| Worker | Queue, service identity, code version | Job chạy dưới quyền nào? |
| Artifact | File ID, format, digest, encryption, label | File được bảo vệ thế nào? |
| Storage | Bucket, path, region, retention | File nằm ở đâu và ai truy cập? |
| Delivery | Signed URL, email, SFTP, webhook, connector | Ai nhận và tải được? |
| Quota | Row count, size, frequency, concurrency | Có giới hạn lạm dụng không? |
| Audit | Requester, approver, dataset, outcome | Có truy vết được export không? |
| Lifecycle | Expiry, revoke, deletion, legal hold | File và link được xử lý khi nào? |

### 3.1. Nguồn phát hiện

Kết hợp API route inventory, OpenAPI, frontend action, report catalog, data warehouse job, queue/worker configuration, object storage policy, signed URL service, email/SFTP connector, IAM, policy engine, audit log và data catalog. Tìm cả export thủ công, scheduled export, admin export, self-service data download và endpoint nội bộ.

Không chỉ tìm route có từ `export`. Một endpoint report, backup, download, bulk search, archive hoặc “generate document” có thể tạo artifact chứa nhiều dữ liệu. Cần xác minh dữ liệu thực tế trong file, không chỉ dựa vào tên chức năng.

## 4. Ranh giới tenant, organization và object

Tenant isolation là điều kiện nền tảng của export authorization trong SaaS và hệ thống multi-tenant. Tenant ID phải được lấy từ principal đã xác minh hoặc quan hệ server-side, không được tin chỉ vì client gửi trong query parameter, request body, header hoặc tên file.

Các nguyên tắc:

- Ràng buộc principal với tenant từ session/token và membership đã xác minh.
- Kiểm tra tenant trên từng object, collection, report và artifact.
- Thực hiện tenant predicate ở tầng truy vấn hoặc data access layer đáng tin cậy.
- Không cho filter client ghi đè tenant boundary.
- Với join nhiều bảng, bảo đảm mọi nguồn dữ liệu đều áp dụng cùng tenant scope.
- Kiểm tra object ID thuộc tenant trước khi đưa vào export job.
- Artifact và storage path phải được gắn tenant metadata; không suy ra quyền từ path khó đoán.
- Worker phải nhận tenant context đã ký/xác minh hoặc tham chiếu đến request record được bảo vệ.

### 4.1. BOLA và IDOR trong export

Nếu endpoint nhận `record_id`, `report_id`, `job_id` hoặc `file_id`, server phải kiểm tra quyền trên object tương ứng. UUID khó đoán không phải authorization. Việc caller biết ID hoặc có thể xem object metadata cũng không chứng minh họ được export nội dung. Kiểm tra cả thao tác tạo job, xem trạng thái, lấy kết quả và tải file.

### 4.2. Export liên tenant và quản trị tập trung

Một số vai trò hỗ trợ, compliance hoặc platform administrator có lý do hợp lệ để xử lý nhiều tenant. Đây là quyền đặc biệt cần scope cụ thể, purpose, approval, logging và có thể yêu cầu dual control. Không cấp tenant-wide access mặc định cho mọi support/admin user. Dùng access elevation có thời hạn và ghi tenant/object được truy cập.

### 4.3. Tenant trong background job

Queue message không phải nguồn tin cậy chỉ vì được gửi nội bộ. Worker cần xác minh request ID, requester, tenant, policy version và export scope từ bản ghi server-side hoặc signed context. Không cho producer tự gửi một `tenant_id` tùy ý rồi worker dùng nó để truy vấn dữ liệu.

## 5. Authorization theo record, field và dữ liệu dẫn xuất

Quyền xem một record không đồng nghĩa được phép export mọi field của record. Một người có thể xem tên và trạng thái đơn hàng nhưng không được tải số định danh, thông tin thanh toán hoặc ghi chú nội bộ. Export thường bỏ qua giới hạn hiển thị của UI nếu serializer hoặc query được xây dựng riêng.

Kiểm soát theo lớp:

- **Dataset-level:** subject có được export loại dataset này không?
- **Record-level:** record nào thuộc phạm vi của subject?
- **Field-level:** field nào được phép đưa vào artifact?
- **Row-level:** query có áp dụng đúng tenant/ownership filter không?
- **Derived data:** dữ liệu join, aggregate hoặc calculated field có làm lộ thông tin nguồn không?
- **Metadata:** tên file, số lượng record, filter và timestamp có tiết lộ dữ liệu không?

### 5.1. Field allowlist

Ưu tiên định nghĩa field allowlist cho từng export type và role. Không serialize toàn bộ entity rồi loại một vài field nhạy cảm theo blacklist; field mới thêm vào model có thể vô tình xuất hiện trong file. Nếu cần dynamic field selection, server phải kiểm tra từng field với policy và classification.

### 5.2. Masking, redaction và pseudonymization

Masking có thể hiển thị một phần giá trị; redaction loại bỏ field; pseudonymization thay identifier bằng giá trị khác có thể được liên kết qua bảng riêng. Cần phân biệt các phương pháp này và xác định liệu dữ liệu còn được xem là nhạy cảm hay có thể tái nhận diện. Không gọi dữ liệu đã che một phần là anonymous nếu vẫn có thể suy ra danh tính.

### 5.3. Aggregate export

Báo cáo tổng hợp vẫn có thể tiết lộ thông tin khi cohort quá nhỏ hoặc có thể so sánh nhiều truy vấn để suy ra một cá nhân. Có thể cần minimum group size, suppression, noise hoặc giới hạn query theo privacy policy. Authorization cần kiểm soát cả khả năng tạo nhiều export có thể kết hợp để suy luận dữ liệu.

## 6. Purpose, classification và điều kiện dữ liệu

Export authorization nên xét mục đích sử dụng và mức phân loại dữ liệu. Một người có quyền export báo cáo vận hành không mặc nhiên được export dữ liệu cá nhân cho mục đích marketing hoặc gửi sang nhà cung cấp khác.

Các context attribute có thể gồm:

- Data classification: public, internal, confidential, restricted hoặc nhãn nội bộ tương đương.
- Purpose: operations, support, audit, legal request, analytics hoặc user data portability.
- Consent/permission state khi cơ sở xử lý yêu cầu điều đó.
- Region/residency và quy tắc chuyển dữ liệu xuyên biên giới.
- Retention, legal hold, deletion status và data minimization rule.
- Recipient/destination classification và vendor approval.
- Time window, business hours hoặc emergency state.

Attribute phải đến từ nguồn có thẩm quyền. Không nhận `purpose=legal` hoặc `classification=public` từ client như bằng chứng. Purpose cần được chọn từ danh mục cho phép, gắn với ticket/approval khi phù hợp và được lưu trong audit.

## 7. Authorization cho các loại export

Không nên dùng một policy chung cho mọi export. Mỗi loại có data scope, recipient, purpose và blast radius khác nhau.

| Export type | Ví dụ | Điều kiện thường cần xét |
|---|---|---|
| User self-service | Tải bản sao dữ liệu của chính user | Identity verification, ownership, data subject scope |
| Operational report | Báo cáo của team/project | Role, project membership, record/field scope |
| Tenant-wide export | Toàn bộ dữ liệu tenant | Tenant admin, purpose, approval, quota và audit |
| Audit/compliance export | Audit trail, access history | Compliance role, immutable evidence và restricted delivery |
| Support export | Dữ liệu để điều tra ticket | Ticket assignment, minimum fields, time-bound elevation |
| Scheduled export | Báo cáo định kỳ gửi recipient | Service identity, owner, schedule, recipient revalidation |
| Cross-tenant export | Tổng hợp nhiều tenant | Explicit platform policy, dual approval và strict logging |
| Data warehouse feed | Đồng bộ sang analytics | Service identity, dataset contract, destination approval |
| Backup/archive | Snapshot để phục hồi | Backup role, encryption, key control và retention |

Export type cần có policy ID/version, owner và người phê duyệt. Không để caller chọn một loại export quyền rộng hơn chỉ bằng cách thay tham số `format`, `report_type` hoặc `scope`.

## 8. Export API và request validation

API tạo export thường nhận dataset/report ID, filters, fields, date range, format, destination và delivery option. Mọi trường có thể mở rộng dữ liệu hoặc thay đổi recipient cần được validate và authorize.

Các kiểm soát:

- Xác thực caller và kiểm tra action permission trước khi tạo job.
- Validate filter theo schema; từ chối field, operator hoặc join không được hỗ trợ.
- Ràng buộc date range, row limit, sort và pagination.
- Không dùng raw SQL, expression hoặc path do client gửi.
- Kiểm tra object-level permission cho report/dataset và record ID.
- Chỉ cho phép format và destination trong allowlist.
- Không để `include_sensitive=true` hoặc `all_tenants=true` tự cấp quyền.
- Dùng idempotency key để tránh tạo job trùng ngoài ý muốn.
- Trả response tối thiểu; không tiết lộ record count nhạy cảm trước authorization.
- Rate limit theo principal, tenant, export type và resource cost.

### 8.1. Filter injection và query manipulation

Filter có thể được dùng để tạo query động. Dùng query builder/parameter binding, allowlist field/operator và giới hạn độ sâu biểu thức. Không ghép filter vào SQL hoặc NoSQL query bằng string concatenation. Authorization predicate phải được áp dụng độc lập với filter do caller cung cấp; caller không được xóa hoặc thay tenant/ownership predicate.

### 8.2. Mass assignment và field selection

Không bind request body trực tiếp vào export policy object. Các trường như `tenant_id`, `approved`, `classification`, `include_deleted`, `recipient_verified` hoặc `bypass_limit` phải do server xác định hoặc được policy kiểm tra. Field selection cần validate theo role và export type.

## 9. Authorization trong export bất đồng bộ

Export lớn thường được xử lý qua queue và background worker. Đây là điểm rủi ro quan trọng vì requester và worker là hai principal khác nhau, còn dữ liệu/quyền có thể thay đổi trong thời gian chờ.

Một flow an toàn cần:

1. API xác thực requester và authorize export request.
2. Server tạo export request record bất biến hoặc có version, chứa requester, tenant, purpose, scope, policy version và expiry.
3. Queue chỉ mang request ID và metadata tối thiểu; worker lấy chi tiết từ nguồn server-side đã xác minh.
4. Worker xác minh request còn hợp lệ và principal/tenant context không bị thay đổi.
5. Worker truy vấn dữ liệu qua data access layer áp dụng row/field policy.
6. Artifact được tạo trong vùng tạm riêng, mã hóa và gắn owner/tenant/expiry.
7. Trước khi publish file, hệ thống kiểm tra job state, approval và điều kiện thu hồi cần thiết.
8. Delivery endpoint kiểm tra lại quyền của người tải.
9. Job, artifact và log được dọn theo retention/expiry policy.

### 9.1. Không dùng service identity thay quyền requester

Worker thường có quyền đọc nhiều dữ liệu để thực hiện job. Nếu worker chỉ kiểm tra “service account có thể đọc database” mà không áp dụng quyền của requester, nó trở thành confused deputy. Gắn request với principal gốc và policy context đã xác minh; worker chỉ dùng service identity để thực hiện kỹ thuật, còn data scope vẫn bị giới hạn theo requester/approval.

### 9.2. Snapshot authorization hay re-check

Có thể cần lưu quyết định authorization tại thời điểm request để audit, nhưng không phải mọi quyền đều nên được giữ nguyên đến lúc tải file. Xác định rõ:

- Quyền nào được snapshot khi request được chấp thuận.
- Quyền nào phải kiểm tra lại khi worker bắt đầu.
- Quyền nào phải kiểm tra lại trước khi publish artifact.
- Quyền nào phải kiểm tra tại mỗi lần download.
- Sự kiện nào làm job bị hủy: membership revoked, account disabled, consent withdrawn, legal hold hoặc destination blocked.

Với dữ liệu nhạy cảm, nên re-check trạng thái quan trọng trước khi tạo/publish và kiểm tra recipient tại thời điểm tải. Nếu yêu cầu pháp lý hoặc nghiệp vụ cho phép hoàn tất export sau khi requester rời tổ chức, cần có policy và approval rõ ràng thay vì giữ quyền ngầm.

### 9.3. Job state machine

Job nên có trạng thái tường minh như `requested`, `authorized`, `queued`, `running`, `completed`, `rejected`, `cancelled`, `expired` và `failed`. Chuyển trạng thái phải được kiểm soát, idempotent và audit. Không cho client đổi job từ `cancelled` hoặc `expired` sang `completed` bằng cách gọi API cập nhật trạng thái.

## 10. Artifact storage và quyền truy cập file

File export là một bản sao dữ liệu cần được bảo vệ như dữ liệu nguồn, đôi khi còn cần kiểm soát chặt hơn vì nó tập trung nhiều record trong một object.

Kiểm soát storage:

- Dùng bucket/container private; chặn public access mặc định.
- Tách prefix/bucket hoặc access policy theo tenant và classification.
- Mã hóa at rest bằng key phù hợp; cân nhắc key tách theo tenant/data domain.
- Giới hạn quyền writer của worker và quyền reader của delivery service.
- Không dùng object path khó đoán làm cơ chế authorization.
- Gắn metadata owner, tenant, export request ID, classification, expiry và digest.
- Không lưu file export trong web root hoặc thư mục tĩnh public.
- Hạn chế backup/replication sang region hoặc account ngoài policy.
- Ghi audit cho create, read, copy, share, delete và permission change.
- Xóa file tạm và multipart upload dang dở.

### 10.1. Tên file và metadata

Tên file, object key, report title và metadata có thể chứa tenant name, email, account ID hoặc query filter. Dùng identifier ngẫu nhiên không chứa dữ liệu nhạy cảm; tránh đưa thông tin cá nhân vào URL hoặc log. Chuẩn hóa filename để ngăn path manipulation và header injection khi download.

### 10.2. File encryption và key access

Mã hóa storage không đủ nếu mọi worker hoặc operator đều có thể lấy key. Giới hạn decrypt permission theo service/tenant/purpose; quản lý key lifecycle, rotation và audit. Nếu file cần chia sẻ cho bên nhận cụ thể, cân nhắc encryption theo recipient hoặc cơ chế delivery có xác thực.

## 11. Download endpoint và signed URL

Signed URL thường cấp quyền tạm thời truy cập một object. Nó hoạt động như bearer capability: bất kỳ ai có URL hợp lệ đều có thể sử dụng trong thời gian và phạm vi được ký. Vì vậy, signed URL không tự xác minh danh tính người tải.

Các nguyên tắc:

- Chỉ tạo URL sau khi authorize requester và xác định artifact cụ thể.
- URL phải trỏ đến đúng object/version, method và operation được phép.
- TTL ngắn theo mức nhạy cảm và kích thước dữ liệu.
- Không cho URL quyền list bucket, ghi object hoặc truy cập prefix rộng.
- Không đưa URL vào analytics, referrer, public logs, support ticket hoặc chat không được bảo vệ.
- Dùng response headers phù hợp: `Content-Disposition: attachment`, `Cache-Control: no-store` và MIME type chính xác.
- Kiểm tra quyền lại tại download endpoint nếu cần revocation tức thì hoặc identity binding.
- Có khả năng revoke bằng cách xóa/đổi object, thay policy hoặc dùng proxy download có kiểm tra identity.
- Không log toàn bộ signed URL vì query có thể chứa signature/token.

Nếu yêu cầu người tải phải là đúng user, không gửi trực tiếp bearer URL rộng. Dùng authenticated download proxy hoặc token gắn với subject/session và kiểm tra authorization ở server. Nếu dùng signed URL, giải thích rõ đây là capability có thể chuyển tiếp; kiểm soát TTL và recipient channel tương ứng.

### 11.1. URL leakage và caching

URL có thể rò qua browser history, proxy log, referrer header, screenshot, email forwarding hoặc telemetry. Không dùng URL dài hạn; hạn chế `Referer` và cache; không nhúng signed URL vào trang có third-party resources. Với dữ liệu rất nhạy cảm, ưu tiên stream qua endpoint có authentication thay vì cấp URL bearer.

### 11.2. Range request và resume

HTTP range request có thể cho phép tải từng phần. Kiểm tra range chỉ áp dụng trên object đã được authorize, không cho range vượt kích thước hoặc truy cập object khác. Nếu link hết hạn giữa chừng, quy định cách resume và reauthorization; không tạo URL mới có scope rộng hơn để tiếp tục.

## 12. Recipient và destination authorization

Export đến email, SFTP, webhook, object storage bên ngoài hoặc data warehouse cần kiểm tra recipient/destination riêng. Người được phép tạo file không mặc nhiên được gửi file đến bất kỳ địa chỉ nào.

Các kiểm soát:

- Recipient được xác minh và thuộc allowlist hoặc directory đáng tin.
- Destination được đăng ký, có owner và được security/privacy review khi cần.
- OAuth/client credential của connector có scope tối thiểu.
- Domain, hostname, bucket, path, account và region được xác minh.
- Không cho client tự thay destination bằng URL tùy ý.
- Có kiểm soát egress, DNS/redirect và SSRF cho connector fetch/push.
- Xác nhận recipient khi dữ liệu có classification cao hoặc export bất thường.
- Mã hóa khi truyền và dùng kênh xác thực phù hợp.
- Ghi nhận delivery outcome, recipient identity và reference của credential.
- Revalidate destination khi schedule chạy, token rotate hoặc owner thay đổi.

### 12.1. Email delivery

Email dễ bị forward hoặc gửi nhầm. Với dữ liệu nhạy cảm, tránh attachment trực tiếp nếu có thể; gửi link đến portal có authentication, TTL và audit. Kiểm tra recipient bằng directory hoặc verified address, không chỉ dựa vào string do người dùng nhập. Cân nhắc domain allowlist, DLP, encryption và quy trình xác nhận người nhận.

### 12.2. SFTP, webhook và external storage

SFTP destination cần host key verification, account riêng, thư mục giới hạn và credential rotation. Webhook cần TLS, xác minh endpoint, ký payload hoặc cơ chế tương đương, retry an toàn và chống replay. External bucket cần account/tenant binding, private ACL, encryption và policy kiểm tra region. Không tắt host key/certificate verification để “khắc phục” lỗi kết nối.

### 12.3. Scheduled export

Schedule lưu recipient và destination trong thời gian dài. Khi job chạy, cần xác minh owner còn hoạt động, destination còn được duyệt, token còn hợp lệ, policy và membership còn hiệu lực. Không mặc định một approval ban đầu cho phép gửi dữ liệu vô thời hạn sau khi nhân sự, tenant hoặc vendor thay đổi.

## 13. Data minimization, masking và định dạng export

Export nên chỉ chứa dữ liệu cần cho purpose được duyệt. Giảm số field, record, thời gian và độ chính xác dữ liệu giúp hạn chế tác động nếu file bị lộ.

Các nguyên tắc:

- Chọn field allowlist theo export type và recipient.
- Áp dụng redaction/masking trước khi serialize.
- Giới hạn date range, row count, group size và granularity.
- Không đưa internal note, secret, token hoặc hidden field vào file mặc định.
- Dùng aggregation hoặc pseudonymization khi purpose không cần dữ liệu định danh.
- Phân loại file và gắn nhãn để recipient xử lý đúng.
- Tách export raw data khỏi report tổng hợp.
- Kiểm tra dữ liệu dẫn xuất và join để tránh suy luận thông tin nhạy cảm.

### 13.1. CSV/Excel formula injection

Giá trị do người dùng kiểm soát bắt đầu bằng ký tự như `=`, `+`, `-` hoặc `@` có thể bị spreadsheet diễn giải thành công thức khi mở CSV/XLSX. Tùy phần mềm và cách serialize, điều này có thể kích hoạt truy cập dữ liệu hoặc hành vi không mong muốn. Cần encode/escape theo định dạng và consumer, không chỉ thêm dấu nháy một cách tùy tiện; kiểm thử các ký tự đầu dòng, whitespace và control character. Không làm hỏng dữ liệu nghiệp vụ mà không ghi rõ quy tắc xử lý.

### 13.2. HTML, PDF và định dạng khác

Nếu export HTML/PDF từ nội dung do user cung cấp, encode nội dung, sanitize markup và kiểm soát resource loading. Tránh để renderer fetch URL tùy ý hoặc truy cập file local; giới hạn font/image/resource và network egress. PDF metadata, embedded attachment và hyperlink cũng cần được kiểm tra.

### 13.3. Archive và file size

ZIP/tar export cần giới hạn số file, kích thước giải nén, compression ratio, path và symlink. Không để archive chứa path tuyệt đối hoặc `../`; dùng tên entry an toàn. Giới hạn bộ nhớ, CPU và thời gian để tránh archive bomb hoặc export làm cạn tài nguyên.

## 14. Giới hạn khối lượng, tần suất và chống lạm dụng

Authorization đúng không loại bỏ nhu cầu kiểm soát abuse. Một user hợp lệ có thể export liên tục, chọn khoảng thời gian rộng hoặc tạo nhiều job song song để làm quá tải hệ thống hoặc thu thập dữ liệu theo từng phần.

Các biện pháp:

- Giới hạn record count, file size, date range và concurrency.
- Rate limit theo user, tenant, export type và destination.
- Áp dụng quota/ngân sách theo ngày hoặc tháng cho export lớn.
- Cảnh báo volume bất thường so với baseline của principal/tenant.
- Phát hiện truy vấn chồng lặp có thể tái dựng dataset lớn.
- Dùng queue priority và backpressure; không cho một tenant chiếm toàn bộ worker.
- Yêu cầu approval hoặc step-up authentication cho export vượt ngưỡng.
- Có cancellation và timeout; dọn tài nguyên khi job bị hủy.
- Idempotency để retry không tạo nhiều bản sao ngoài ý muốn.
- Theo dõi số lần tải và download từ địa điểm/thiết bị bất thường theo policy.

Không dùng quota thay authorization. Một caller có quota còn lại vẫn phải được kiểm tra record, field, tenant và destination cho từng export.

## 15. Approval, step-up và separation of duties

Một số export cần approval vì phạm vi rộng, dữ liệu nhạy cảm, mục đích đặc biệt hoặc destination bên ngoài. Approval phải gắn với request cụ thể và không thể tái sử dụng cho một export khác có scope lớn hơn.

Approval record nên chứa:

- Requester và principal đã xác minh.
- Export type, dataset, tenant, field/record scope và date range.
- Purpose, legal/business reference và classification.
- Destination, recipient và region.
- Số lượng/ước lượng dữ liệu và quota impact.
- Approver, thời điểm, quyết định và điều kiện.
- Policy version, request digest và expiry.

Với export nhạy cảm, tách requester khỏi approver. Step-up authentication có thể được yêu cầu trước khi tạo hoặc tải file. Nếu request, recipient, filter hoặc destination thay đổi sau approval, đánh giá lại policy và yêu cầu approve lại khi phạm vi thay đổi có ý nghĩa.

### 15.1. Break-glass export

Trong incident hoặc yêu cầu khẩn cấp, có thể cần export nhanh. Break-glass cần principal đặc biệt, reason bắt buộc, scope nhỏ, TTL, cảnh báo tức thì, audit độc lập và hậu kiểm. Không dùng quyền break-glass làm role support hàng ngày. Với dữ liệu restricted, cân nhắc dual control ngay cả trong tình huống khẩn cấp.

## 16. Revocation, cancellation và thay đổi quyền

Quyền có thể thay đổi sau khi export request được tạo: user bị khóa, membership bị thu hồi, consent rút lại, tenant chuyển trạng thái, legal hold xuất hiện hoặc destination bị chặn. Cần xác định những sự kiện nào hủy job, chặn publish, thu hồi link hoặc xóa artifact.

Các câu hỏi:

- Nếu requester bị disable khi job đang chạy, worker có tiếp tục không?
- Nếu approver thu hồi approval, artifact đã tạo có bị giữ lại không?
- Nếu user mất membership, signed URL đã phát hành có còn tải được không?
- Nếu destination bị block, scheduled export tiếp theo có dừng không?
- Nếu consent bị rút lại, export đang chờ hoặc file đã tạo được xử lý thế nào?
- Nếu export đã gửi đến bên thứ ba, có quy trình notification/deletion/containment không?

Revocation tức thì khó thực hiện với bearer signed URL đã phát hành. Có thể dùng download proxy, object policy thay đổi, xóa object hoặc TTL rất ngắn. Với file đã được recipient tải, hệ thống không thể đảm bảo thu hồi bản sao; cần kiểm soát contract, encryption, watermark, audit và incident process phù hợp.

## 17. Audit, evidence và monitoring

Export cần audit chi tiết vì đây là hành động tạo bản sao dữ liệu. Log phải giúp trả lời ai đã yêu cầu, dữ liệu nào được lấy, policy nào cho phép, ai phê duyệt, file được tạo ở đâu, ai tải và file được xóa khi nào.

Thông tin nên ghi nhận:

- Export request ID, actor/principal, role và authentication context.
- Tenant, dataset, object scope, field set và date range.
- Export type, purpose, classification và policy version.
- Filter/query đã chuẩn hóa hoặc digest; tránh lưu nội dung nhạy cảm không cần thiết.
- Decision allow/deny, reason code và policy attributes đã dùng.
- Approver, approval reference, step-up result và expiry.
- Worker identity, job ID, start/end time và execution result.
- Artifact ID, digest, size, record count theo policy, encryption/key reference.
- Storage location, recipient, destination và delivery result.
- Download actor, timestamp, source context và link issuance/revocation.
- Expiry, deletion, cancellation, legal hold và cleanup result.

Không log file content, secret, signed URL đầy đủ, access token hoặc dữ liệu cá nhân không cần thiết. Dùng request ID, digest và metadata tối thiểu để truy vết. Audit log cần được bảo vệ khỏi requester, worker và admin có thể sửa export; lưu tập trung với retention/access control phù hợp.

Cảnh báo hữu ích:

- Export volume tăng đột biến hoặc vượt baseline.
- User/tenant thử truy cập object hoặc field ngoài scope.
- Export cross-tenant hoặc export restricted không có approval.
- Destination mới, domain ngoài allowlist hoặc recipient thay đổi.
- Nhiều job tương tự được tạo để vượt quota.
- Worker xử lý request thiếu requester/tenant/policy reference.
- Signed URL TTL dài bất thường hoặc được phát hành nhiều lần.
- File được tải sau khi membership/approval đã bị thu hồi.
- Scheduled export tiếp tục sau khi owner hoặc destination bị disable.
- Artifact hết hạn nhưng chưa bị xóa; file tạm tồn tại quá retention.
- Audit gap giữa request, worker, storage và download event.

## 18. Kiểm thử export authorization có phạm vi

Kiểm thử cần xác định application, endpoint, export type, principal, tenant, dataset, artifact store, destination và môi trường thuộc phạm vi. Dùng tenant thử nghiệm và dữ liệu giả; không export dữ liệu production hoặc gửi file đến recipient thật nếu chưa được phê duyệt.

Các bước xác minh phù hợp:

1. Kiểm tra unauthenticated request và role không có export permission.
2. Thay object ID, report ID, job ID và file ID để kiểm tra BOLA/IDOR trong test tenant.
3. Thử tenant ID khác trong query/body/header và xác minh server bỏ qua hoặc từ chối context giả.
4. Kiểm tra row-level, field-level và object-level policy trên file output.
5. Thử field không được phép, hidden field, internal note và secret-like value.
6. Kiểm tra filter/operator/join không thể xóa tenant predicate hoặc mở rộng dataset ngoài policy.
7. Kiểm tra requester bị disable/membership bị thu hồi trong lúc job queued/running.
8. Xác minh worker không dùng service identity để vượt quyền requester.
9. Kiểm tra authorization lại trước publish và download theo policy.
10. Thử signed URL hết hạn, object version mismatch, method khác và replay.
11. Kiểm tra destination/recipient ngoài allowlist và thay đổi recipient sau approval.
12. Thử quota, concurrency, row limit, file size và retry/idempotency.
13. Kiểm tra CSV formula injection, archive path traversal, archive size và HTML/PDF resource loading.
14. Xác minh encryption, storage ACL, tenant prefix isolation và cleanup.
15. Kiểm tra audit từ request đến worker, artifact, delivery, download và deletion.

Không thử lấy dữ liệu tenant khác thật hoặc phát tán signed URL ra ngoài. Dùng test object, canary record, recipient sandbox và storage bucket thử nghiệm. Mọi test export lớn cần giới hạn tài nguyên và cleanup được xác nhận.

## 19. Attack path thường gặp

| Điểm bắt đầu | Điều kiện yếu | Đường tác động có thể xảy ra |
|---|---|---|
| User thay `tenant_id` hoặc object ID | Backend tin input client | Export record của tenant/object khác |
| UI ẩn field nhưng API không kiểm tra | Serializer trả toàn bộ entity | File chứa field nhạy cảm ngoài quyền |
| Background worker dùng service account rộng | Không giữ requester context | Confused deputy xuất dữ liệu ngoài scope |
| Authorization chỉ kiểm tra lúc request | Quyền bị thu hồi trước publish/download | File vẫn được tạo hoặc tải sau revoke |
| Signed URL TTL dài | URL là bearer capability | Người nhận chuyển tiếp link và dữ liệu bị lộ |
| Destination do client nhập | Không allowlist/verify recipient | Gửi file đến attacker-controlled endpoint |
| Query filter động | Không parameterize/allowlist | Injection hoặc bỏ tenant predicate |
| Export không có quota | Job lặp hoặc phạm vi lớn | Bulk exfiltration và resource exhaustion |
| Scheduled job không revalidate | Owner/destination thay đổi | Dữ liệu tiếp tục gửi sai nơi |
| File tạm không được dọn | Retention/storage ACL yếu | Bản sao dữ liệu tồn tại ngoài kiểm soát |
| CSV/PDF/ZIP không được sanitize | Nội dung hoặc archive không an toàn | Formula injection, SSRF hoặc path traversal |
| Audit thiếu download/delivery event | Không biết ai đã nhận file | Điều tra và containment không đầy đủ |

## 20. Ưu tiên phát hiện và hướng xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Chỉ kiểm tra role, không kiểm tra object/tenant | BOLA và cross-tenant export | Enforce object-level và tenant policy ở backend |
| Export serialize toàn bộ entity | Lộ field ngoài quyền | Field allowlist theo export type/role |
| Worker chỉ dùng service identity | Confused deputy | Giữ requester context và re-check policy trong worker |
| Không re-check trước download | File còn truy cập sau revoke | Authenticated download hoặc link TTL ngắn/revoke path |
| Signed URL dài hạn hoặc scope rộng | Link bị chuyển tiếp | Giới hạn object/method/TTL và không log URL |
| Recipient tùy ý | Data exfiltration qua email/SFTP/webhook | Destination registry, allowlist và approval |
| Không có row/size/rate limit | Bulk extraction và DoS | Quota, backpressure, alert và step-up |
| Scheduled export không revalidate | Gửi dữ liệu sau thay đổi quyền | Re-check owner, policy và destination mỗi lần chạy |
| File lưu trong public bucket/web root | Truy cập không cần authorization | Private storage, ACL tối thiểu và encryption |
| Không có expiry/cleanup | Bản sao dữ liệu tồn tại lâu | TTL enforce, lifecycle rule và deletion audit |
| Filter/query không được validate | Injection hoặc bypass scope | Query builder, allowlist và policy predicate độc lập |
| Approval không gắn request digest | Thay đổi scope/recipient sau approve | Immutable request snapshot và re-approval |
| Không audit download/delivery | Không truy vết recipient | Correlate request, artifact, delivery và access logs |

Ưu tiên cao với cross-tenant access, restricted data, worker quyền rộng, destination ngoài tổ chức, signed URL dài hạn và export hàng loạt. Export nhỏ vẫn có thể có tác động cao nếu chứa credential, financial data hoặc dữ liệu định danh nhạy cảm.

## 21. Ví dụ policy cho export

Ví dụ YAML dưới đây mô tả policy cho phép một project analyst export báo cáo tổng hợp trong project được giao. Các trường chỉ minh họa cấu trúc; policy engine thực tế có schema riêng.

```yaml
export_policy:
  id: project-summary-export
  action: report.export.summary
  owner: analytics-platform
  classification: internal
  subjects:
    allowed_roles:
      - project-analyst
    require_active_account: true
    require_project_membership: true
  resources:
    dataset: project-summary
    scope: subject-projects-only
    tenant_binding: verified-server-side
    row_filter: project-membership-policy
  fields:
    allowlist:
      - project_id
      - reporting_period
      - aggregate_count
      - aggregate_status
    deny_sensitive_by_default: true
  context:
    purpose: approved-analytics
    destination: authenticated-download-portal
    region_policy: organization-approved
  limits:
    max_rows: 50000
    max_file_bytes: 25000000
    max_jobs_per_hour: 5
  approval:
    required_for_cross_project: true
    required_for_restricted_data: true
  artifact:
    storage: private-export-bucket
    encryption: required
    ttl_minutes: 30
    download_reauthorization: required
  audit:
    request_and_decision: required
    artifact_and_download: required
```

Các metadata không tự thực thi quyền. Backend phải xác minh project membership, áp row/field policy khi truy vấn và khi serialize; storage policy phải private; download endpoint phải kiểm tra identity. Không để client gửi `scope: subject-projects-only` rồi server tin giá trị đó nếu policy chưa xác minh.

## 22. Ví dụ kiểm tra authorization trước khi tạo export

Pseudocode sau minh họa một API kiểm tra requester, tenant, purpose và field scope trước khi tạo job. Hàm cụ thể phụ thuộc framework và policy engine:

```python
def request_export(request, principal, policy_engine, export_store):
    if principal is None or not principal.is_active:
        raise PermissionError("authentication_required")

    tenant = resolve_verified_tenant(principal, request.resource_ref)
    export_type = load_export_type(request.export_type_id)
    if export_type is None:
        raise ValueError("unknown_export_type")

    fields = validate_requested_fields(
        request.fields,
        allowed_fields=export_type.field_allowlist,
    )
    filters = validate_filters(request.filters, export_type.filter_schema)
    destination = resolve_registered_destination(request.destination_id)

    decision = policy_engine.authorize(
        subject=principal,
        action="export",
        object=export_type,
        context={
            "tenant": tenant,
            "purpose": request.approved_purpose,
            "fields": fields,
            "destination": destination,
            "classification": export_type.classification,
        },
    )
    if not decision.allow:
        audit_export_denial(principal, export_type, decision.reason)
        raise PermissionError("export_not_allowed")

    snapshot = create_immutable_export_request(
        requester_id=principal.id,
        tenant_id=tenant.id,
        export_type_id=export_type.id,
        fields=fields,
        filters=filters,
        destination_id=destination.id,
        policy_version=decision.policy_version,
    )
    return export_store.enqueue(snapshot.id)
```

Đây là cấu trúc minh họa. Trong triển khai thật, `approved_purpose` phải đến từ danh mục và approval được xác minh; `tenant` phải được resolve server-side; filter và field phải được kiểm tra lại trong worker; snapshot phải có integrity/version control; và download cần một quyết định authorization riêng. Không dùng đoạn pseudocode này thay cho kiểm thử policy và data access layer.

## 23. Vòng đời và quản lý export

Export artifact là bản sao dữ liệu, vì vậy vòng đời cần bao gồm cả request, job, file, recipient và bản sao bên ngoài.

Một vòng đời tham khảo:

1. **Đăng ký:** xác định export type, owner, dataset, field và purpose.
2. **Phân loại:** đánh giá classification, tenant scope, volume và destination.
3. **Thiết kế policy:** xác định subject/action/object/context, row/field filter và deny rule.
4. **Thiết lập delivery:** đăng ký recipient, storage, encryption, TTL và download method.
5. **Yêu cầu:** xác thực principal, validate request và tạo immutable request record.
6. **Phê duyệt:** yêu cầu approval/step-up theo classification, scope và volume.
7. **Thực thi:** worker re-check policy, truy vấn có tenant/object scope và tạo artifact an toàn.
8. **Phân phối:** xác minh recipient, cấp download access có thời hạn và ghi audit.
9. **Giám sát:** theo dõi job, download, destination, volume và anomaly.
10. **Thu hồi/xóa:** cancel job, revoke link, xóa artifact và dọn file tạm khi hết hạn hoặc có yêu cầu.
11. **Rà soát:** kiểm tra export type, permission, schedule, destination và retention định kỳ.

Các thay đổi cần kích hoạt review gồm thêm field, dataset, export type, recipient, destination, region, worker identity, policy engine, file format, signed URL mechanism và scheduled job. Nếu vendor hoặc destination thay đổi owner, credential hoặc subprocessor, đánh giá lại trước lần export tiếp theo.

## 24. Checklist kiểm kê export authorization

- [ ] Đã lập inventory mọi export endpoint, report, bulk download, scheduled job và data feed.
- [ ] Mỗi export type có owner, purpose, classification và policy riêng.
- [ ] Quyết định xét subject, action, object và context đã xác minh.
- [ ] Authorization được kiểm tra server-side; UI visibility không được coi là bảo vệ.
- [ ] Tenant context đến từ identity/membership server-side, không tin input client.
- [ ] Có object-level/BOLA check cho record, report, job và artifact ID.
- [ ] Row-level và field-level policy được áp dụng khi query và serialize.
- [ ] Field allowlist được dùng cho export; hidden/internal/secret field bị loại mặc định.
- [ ] Purpose, classification, consent, region và legal hold được xét khi cần.
- [ ] Filter, sort, join, date range và format được validate; không có raw query từ client.
- [ ] Background worker giữ requester/tenant context và không dùng service identity để vượt quyền.
- [ ] Policy được re-check ở các thời điểm request, execution, publish và download theo threat model.
- [ ] Approval gắn với request scope, field, recipient, destination và policy version.
- [ ] Quota giới hạn row count, file size, concurrency, frequency và resource cost.
- [ ] Artifact nằm trong private storage, được mã hóa và gắn owner/tenant/expiry.
- [ ] Signed URL có scope hẹp, TTL ngắn và không bị log/chia sẻ ngoài ý muốn.
- [ ] Download endpoint kiểm tra identity/authorization khi cần revocation.
- [ ] Recipient và destination được đăng ký, xác minh và allowlist.
- [ ] Scheduled export revalidate owner, policy, token và destination mỗi lần chạy.
- [ ] CSV/XLSX/PDF/HTML/ZIP được xử lý an toàn theo định dạng.
- [ ] File tạm, cache, multipart upload và artifact hết hạn được xóa có kiểm chứng.
- [ ] Audit liên kết request, decision, worker, artifact, delivery, download và deletion.
- [ ] Có alert cho volume bất thường, cross-tenant attempt, destination mới và link quá hạn.
- [ ] Kiểm thử dùng tenant, principal, dataset, destination và storage thuộc scope được duyệt.

## Kết luận

Export authorization là kiểm soát quyền cho toàn bộ hành trình dữ liệu rời khỏi hệ thống: yêu cầu, chọn record/field, thực thi job, lưu artifact, phân phối và tải file. Bề mặt tấn công gồm API, policy engine, tenant/object boundary, worker identity, query, storage, signed URL, recipient, destination và bản sao tồn tại sau export. Cần kiểm tra quyền ở backend theo subject/action/object/context; áp row-level và field-level policy; giữ requester context trong background job; re-check ở các điểm quan trọng; giới hạn volume; xác minh destination; và bảo vệ file bằng private storage, encryption, expiry cùng download authorization. Audit phải liên kết quyết định với artifact và lần tải thực tế. Khi quyền, purpose, phạm vi dữ liệu và recipient được xác minh xuyên suốt vòng đời, export có thể phục vụ báo cáo và tích hợp mà không trở thành đường bulk exfiltration hoặc vượt tenant boundary.
