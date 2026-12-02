# RBAC theo dữ liệu: Phân quyền theo vai trò gắn với phân loại và phạm vi dữ liệu

Một nền tảng đặt lịch có các vai trò `CUSTOMER`, `SUPPORT`, `ANALYST` và `ADMIN`. Nhân viên hỗ trợ cần đọc một số trường của ticket được phân công; chuyên viên phân tích chỉ cần số lượng cuộc hẹn theo tháng; quản trị viên hạ tầng cần sửa cấu hình và kiểm tra độ trễ. Nếu cả ba cùng nhận quyền `SELECT` toàn bộ bảng `appointments`, hệ thống đã nhầm **quyền thực hiện công việc** với **quyền tiếp cận mọi dữ liệu**.

**RBAC theo dữ liệu** là cách dùng **Role-Based Access Control** để gắn vai trò công việc với những **quyền thao tác cụ thể trên tài sản dữ liệu**, đồng thời giới hạn theo **mức phân loại, nhóm trường, bản ghi, tenant, mục đích, người nhận và thời gian** khi cần. RBAC trả lời nền tảng rằng *vai trò nào được phép làm việc gì*; các điều kiện theo nội dung và ngữ cảnh giúp xác định *trên dữ liệu nào và trong trường hợp nào*.

Bài thuộc chương **Access control** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích và phạm vi chia sẻ; người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau bài học, người học có thể:

- Diễn giải đúng các thành phần **user/subject, role, permission, resource, operation, role assignment và session** trong RBAC.
- Thiết kế **role–data–operation matrix** dựa trên công việc và nhãn dữ liệu thay vì trao quyền `read_all`.
- Phân biệt **RBAC** với **ABAC, ReBAC, row-level security, field-level authorization** và kiểm soát mục đích xử lý.
- Triển khai kiểm tra quyền ở **API, service, repository, SQL, export, event, analytics và AI/RAG**, không chỉ ở giao diện.
- Áp dụng least privilege, separation of duties, quyền có thời hạn, rà soát định kỳ, cấp quyền khẩn cấp có kiểm soát và quản lý service account.
- Kiểm tra những tình huống **cross-tenant, IDOR/BOLA, mass assignment, quyền cũ trong cache, dữ liệu dẫn xuất mất nhãn, retention-only access**.
- Thiết lập kiểm thử, audit metadata và chỉ số đánh giá độ bao phủ/phân quyền quá rộng.

> **Lưu ý:** Mẫu vai trò, YAML, SQL và Java trong bài là ví dụ giáo dục, không phải một policy mặc định của Spring Boot hay một yêu cầu pháp lý chung. Phạm vi xử lý dữ liệu phải dựa vào mục đích, vai trò pháp lý, nghĩa vụ và thẩm quyền thực tế của tổ chức.

## 1. RBAC là gì?

**Role-Based Access Control (RBAC)** là mô hình phân quyền trong đó quyền (*permission*) được gán cho **vai trò** (*role*), còn chủ thể (*subject*) được gán vai trò phù hợp. Khi chủ thể yêu cầu thao tác, hệ thống kiểm tra những quyền có hiệu lực của vai trò đó.

Khái niệm cốt lõi:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Subject** | Người dùng hoặc workload được xác thực | Nhân viên hỗ trợ, notification worker |
| **Role** | Nhóm trách nhiệm công việc | `SUPPORT_AGENT`, `REPORT_VIEWER` |
| **Permission** | Khả năng thực hiện hành động trên một loại tài nguyên | `ticket:read_assigned` |
| **Resource/asset** | Đối tượng hoặc tập dữ liệu cần bảo vệ | `support/tickets`, một attachment |
| **Operation** | Hành động cụ thể | View, update, aggregate, export, delete |
| **Role assignment** | Quan hệ subject–role được quản lý | Nhân viên A thuộc nhóm support của tenant X |
| **Session/context** | Vai trò có hiệu lực trong yêu cầu hiện tại | Đã xác thực, tenant X, ca trực, purpose |
| **Policy decision** | Kết quả sau khi đánh giá quyền và điều kiện | ALLOW, DENY, REVIEW |

Mô hình khái niệm:

~~~text
User/Workload ──assigned_to──> Role ──granted──> Permission
Permission = Operation trên Resource/ResourceType
Decision = RolePermission AND DataScope AND ContextConditions
~~~

Dòng cuối không phải cú pháp chuẩn RBAC; nó biểu diễn **kiến trúc RBAC được tăng cường** để giới hạn dữ liệu.

### 1.1. Vì sao RBAC hữu ích?

RBAC giúp tránh cấp từng quyền rời rạc cho từng nhân viên. Khi có người mới vào nhóm hỗ trợ, họ được cấp một role đã phê duyệt thay vì tùy tiện trao quyền từng database. Khi rời nhóm, quyền có thể được thu hồi thông qua thay đổi role assignment.

Tuy nhiên, RBAC thuần túy có điểm yếu nếu chỉ dùng role rộng:

- Mọi người cùng role có thể thấy dữ liệu của mọi khách hàng.
- Role không tự biết một ticket được phân công cho ai.
- Role không thể hiện mục đích đang xử lý là hỗ trợ, phân tích hay marketing.
- Một role có thể bị cấp quyền export dù chỉ cần xem màn hình.
- Một bảng có thể chứa nhiều field với mức độ nhạy cảm khác nhau.

**RBAC là điểm khởi đầu quản trị quyền, không phải lời giải đầy đủ cho data minimization.**

## 2. Những câu hỏi phải trả lời trước khi cấp quyền

Thay vì bắt đầu bằng tên bảng hoặc câu hỏi “có được SELECT hay không?”, hãy phân rã một yêu cầu truy cập:

1. **Ai** thực hiện? User, service account, job hay vendor?
2. **Vai trò công việc** là gì và ai đã cấp/duyệt?
3. **Vì mục đích nào** được phép xử lý?
4. **Tài sản nào** đang bị truy cập, thuộc owner nào?
5. **Những bản ghi nào** được phép, theo tenant/assignment/case?
6. **Những trường nào** thật sự cần, thuộc category/nhãn nào?
7. **Thao tác nào**: đọc, sửa, tổng hợp, chia sẻ, export, xóa?
8. **Đầu ra sẽ đến đâu**: màn hình nội bộ, BI, log, vendor, model?
9. **Hiệu lực tới khi nào**, có hold/retention/approval riêng không?
10. **Bằng chứng nào** chứng minh quyết định đã được thực thi?

Một thiết kế có thể định nghĩa quyền:

~~~text
role        = SUPPORT_AGENT
resource    = support/ticket
operation   = READ_CASE_DETAIL
record      = ticket.assigned_team == actor.active_team
field_scope = [ticket_status, issue_category, relevant_description]
purpose     = SUPPORT_ASSIGNED_CASE
recipient   = AUTHORIZED_SUPPORT_UI
~~~

Trong ví dụ này, role chỉ xác nhận **loại công việc**. Quyền thực tế còn phụ thuộc tình trạng phân công, nhãn và từng field.

## 3. Nhãn phân loại không phải quyền truy cập

Phân loại giúp đánh giá mức bảo vệ cần thiết. **Label không tự trao quyền**.

| Nhãn hoặc trạng thái | Yêu cầu cần xem xét | Không được suy diễn |
|---|---|---|
| **PUBLIC đã xác minh** | Chính sách công bố, nguồn, scope và version | Dữ liệu không có owner thì là PUBLIC |
| **INTERNAL** | Quyền theo nhiệm vụ, không tự public link | Mọi nhân viên đều cần xem |
| **CONFIDENTIAL** | Need-to-know, kiểm soát trường/bản ghi/chia sẻ | Có role nội bộ là được đọc mọi record |
| **SECRET** | Quyền cực hẹp, tránh sao chép và log raw | Admin hệ thống mặc định được đọc secret |
| **PERSONAL_CONTACT** | Purpose liên hệ, recipient và field scope | Dịch vụ báo cáo cũng cần email |
| **FREE_TEXT/ATTACHMENT** | Phân loại theo nội dung, nguồn và rủi ro | Field không có regex nhạy cảm là an toàn |
| **UNKNOWN/UNSCANNED** | Hạn chế và review | Tự coi INTERNAL/PUBLIC để xử lý dễ hơn |

Ví dụ, một `ANALYST` có thể được xem **số đơn hàng tổng hợp** dẫn xuất từ dữ liệu CONFIDENTIAL, nhưng không được xem email khách hàng. Độ nhạy cảm của đầu ra phải được đánh giá riêng: nếu nhóm thống kê chỉ có một người và kết hợp dữ liệu khác có thể suy ra danh tính, không tự hạ nhãn xuống PUBLIC.

### 3.1. Classification, clearance và need-to-know

Một số hệ thống dùng khái niệm **clearance**: chủ thể có mức được phép tương ứng với nhãn. Nhưng chỉ kiểm tra `clearance >= label` thường **chưa đủ**. Cần kiểm tra cả:

- Role có quyền thực hiện operation?
- Chủ thể có quan hệ hợp lệ với bản ghi?
- Purpose hiện hành có được phê duyệt không?
- Field và recipient có trong scope?
- Quyền có đang bị thu hồi/hết hạn?
- Có policy bổ sung theo tenant, khu vực hoặc trạng thái không?

Không mặc định mọi taxonomy có thứ tự tuyến tính; **nhãn theo danh mục và compartment** có thể không so sánh chỉ bằng một số.

## 4. Thiết kế role catalog theo trách nhiệm công việc

Một role tốt nên đại diện cho **nhóm nhiệm vụ ổn định**, không phải quyền truy cập tất cả dữ liệu của một bộ phận.

| Role minh họa | Nhiệm vụ chính | Quyền tối thiểu cần xem xét |
|---|---|---|
| `CUSTOMER` | Quản lý cuộc hẹn của chính mình | Đọc/sửa trong trạng thái cho phép, đúng owner |
| `SUPPORT_AGENT` | Xử lý ticket được phân công | Xem/update ticket liên quan; field có kiểm soát |
| `SUPPORT_LEAD` | Phân công và review escalations | Xem phạm vi team hoặc case theo workflow |
| `REPORT_VIEWER` | Đọc dashboard | Chỉ đọc kết quả tổng hợp được duyệt |
| `REPORT_BUILDER` | Tạo báo cáo mới | Tập dữ liệu giảm chi tiết; export cần quyền riêng |
| `SECURITY_ANALYST` | Điều tra sự kiện bảo mật | Audit metadata và case scope theo approval |
| `PRIVACY_REVIEWER` | Đánh giá mục đích/retention/điều kiện | Xem metadata và phần nội dung cần xác minh |
| `DATA_STEWARD` | Quản lý catalog và nhãn | Sửa metadata có version, không tự lấy mọi payload |
| `PLATFORM_OPERATOR` | Vận hành hạ tầng | Cấu hình, health, metrics; không mặc nhiên raw PII |
| `EXPORT_APPROVER` | Phê duyệt chia sẻ dữ liệu | Duyệt phạm vi, không nhất thiết tự thực thi |
| `RETENTION_EXECUTOR` | Chạy job vòng đời được duyệt | Chạy theo manifest/policy, không xuất dữ liệu tùy ý |
| `VENDOR_CASE_WORKER` | Hỗ trợ theo hợp đồng/case | Chỉ case và trường được cho phép trong thời hạn |

**Không tạo role `SUPER_DATA_ADMIN` dùng cho mọi tác vụ thường ngày.** Khi cần quyền vượt chuẩn, tách workflow đặc quyền và chứng cứ.

### 4.1. Tránh role explosion

Nếu tổ chức tạo role `support-tenant-A-ticket-123-read-notes` cho từng record, số role có thể tăng không kiểm soát. Một thiết kế có thể dùng:

- **RBAC** cho loại công việc và operation.
- **ABAC** cho tenant, classification, purpose, thời gian.
- **ReBAC** cho quan hệ assigned-to/owner-of/team-member-of.
- **Policy engine hoặc code service** để kết hợp các điều kiện.

Kết hợp các mô hình không có nghĩa mọi sản phẩm phải dùng một engine riêng. Hệ thống nhỏ có thể thực hiện tại service/repository, miễn là policy rõ và có test.

## 5. Permission cần gắn với dữ liệu và thao tác cụ thể

Các quyền `READ`, `WRITE`, `ADMIN` thường quá rộng khi dùng trên nhiều loại dữ liệu.

Một taxonomy có thể gồm:

~~~text
appointment:summary:read
appointment:contact:read_for_notification
ticket:assigned:read
ticket:assigned:update_status
ticket:attachment:read_approved
report:aggregate:read
report:aggregate:create
report:raw:export_approved
audit:event:read_case_scoped
classification:label:propose
classification:label:approve
retention:candidate:review
retention:execution:run_approved
sharing:agreement:approve
credential:reference:use_without_reveal
~~~

Quyền `credential:reference:use_without_reveal` minh họa việc một service có thể **dùng secret qua cơ chế quản lý** mà không nhận giá trị bản rõ hoặc quyền export secret.

### 5.1. Ma trận role–operation–data

| Role | Appointment summary | Contact | Ticket details | BI aggregate | Raw export | Purge |
|---|---|---|---|---|---|---|
| Customer | Own records | Own, khi cần | Own case | Không | Quy trình yêu cầu riêng | Không |
| Support agent | Assigned-case context | Khi cần cho case | Assigned only | Không | Không | Không |
| Support lead | Team/case scope | Có điều kiện | Team/escalation | Có thể xem số liệu team | Không mặc định | Không |
| Report viewer | Không cần | Không | Không | Đọc được duyệt | Không | Không |
| Report builder | Có thể dùng projection | Không mặc định | Không | Tạo/đọc aggregate | Cần approval riêng | Không |
| Security analyst | Chỉ phần liên quan case | Theo điều tra được duyệt | Theo incident scope | Không mặc định | Cần approval riêng | Không |
| Data steward | Catalog metadata | Không mặc định raw | Catalog metadata | Catalog metadata | Không | Không |
| Retention executor | Theo manifest đã duyệt | Không được xuất | Theo manifest | Theo policy | Không | Chỉ action được duyệt |
| Platform operator | Health/metadata | Không mặc định | Không mặc định | Hạ tầng | Không | Không mặc định |

Ma trận thể hiện **hướng thiết kế**, không tự xác nhận ai đã có quyền. Mỗi dòng cần liên kết dữ liệu nguồn và điều kiện nghiệp vụ, classification, policy version và người phê duyệt.

## 6. Data scope: asset, field, record, row và tenant

Một lỗi thường gặp là gán role đủ đúng nhưng **resource quá rộng**.

### 6.1. Asset-level access

Ví dụ một role được xem dataset `monthly_booking_aggregate`. Quyền này chưa tự cho phép truy vấn `appointments` có dữ liệu chi tiết là nguồn tạo aggregate.

### 6.2. Field/column-level access

Một ticket có thể chứa `status`, `category`, `email`, `free_text_notes`, `attachment`. Nhân viên cần phân loại lỗi có thể chỉ cần status/category. Dù được phép đọc ticket, họ không mặc nhiên được nhận mọi field.

**Projection ở nguồn** là biện pháp hữu ích: thay vì đọc nguyên entity rồi xóa field trong UI, truy vấn và trả đúng DTO được duyệt.

### 6.3. Record/row-level access

Hai người cùng `SUPPORT_AGENT` nhưng được phân công hai case khác nhau. Quyền phải được ràng buộc với `ticket.assigned_team` hoặc quan hệ tương đương, **không chỉ role**.

Điều kiện cần kiểm tra ở **backend và/hoặc database**, vì ID trong URL có thể bị sửa. Không tin `assigned_to`, `tenant_id` do client gửi.

### 6.4. Tenant isolation

Trong hệ đa tenant, `SUPPORT_AGENT` của tenant A không được đọc dữ liệu tenant B, kể cả khi hai tenant có cùng bảng vật lý. Tenant được xác minh từ **identity/session đáng tin**, không phải query parameter tự khai.

### 6.5. Time và state scope

Một quyền có thể chỉ có hiệu lực trong ca trực, khoảng thời gian được phê duyệt hoặc khi ticket đang mở và được phân công. Khi case chuyển nhóm, cache và index cũng phải xét **quyền hiện hành**.

## 7. RBAC thuần túy khác ABAC và ReBAC

| Mô hình | Quyết định dựa trên | Ví dụ | Giới hạn |
|---|---|---|---|
| **RBAC** | Vai trò và permission | Role support được đọc ticket | Không phân biệt ticket nào nếu không bổ sung |
| **ABAC** | Thuộc tính actor, asset và context | Tenant, classification, purpose, time window | Cần nguồn thuộc tính đáng tin và policy rõ |
| **ReBAC** | Quan hệ chủ thể–tài nguyên | Actor được phân công ticket | Quan hệ có thể thay đổi và cache stale |
| **Row-level security** | Điều kiện lọc hàng ở database | Chỉ tenant của session | Không tự giải quyết purpose hoặc field |
| **Column/field authorization** | Được đọc/sửa field nào | Support chỉ đọc category/status | Cần enforcement ở mọi serializer/export |
| **Purpose-based control** | Mục đích xử lý được phê duyệt | Email dùng cho notification, không cho marketing | Không thể dựa vào purpose tự khai |

Trong thực tế, một quyết định có thể là:

~~~text
ALLOW =
    hasRolePermission(actor, "ticket:assigned:read")
    AND actor.tenant == ticket.tenant
    AND relationship(actor, ticket) == ASSIGNED
    AND purpose == SUPPORT_ASSIGNED_CASE
    AND requestedFields subsetOf approvedFieldScope
    AND classificationPolicyPermits(actor, ticket)
    AND destination == AUTHORIZED_SUPPORT_APP
    AND approvalStillEffective
~~~

**Không có một điều kiện đúng riêng lẻ nào thay thế tất cả điều kiện còn lại.**

### 7.1. Deny-by-default và precedence

Một policy cần có quy tắc xử lý khi:

- Role cho phép nhưng nhãn dữ liệu yêu cầu hạn chế hơn.
- Một actor có hai role với quyền mâu thuẫn.
- Một rule cho phép đọc, rule khác cấm export.
- Assignment đã hết nhưng role chưa bị thu hồi.
- Classification chưa xác minh hoặc policy service mất kết nối.

Với dữ liệu nhạy cảm, một chiến lược thường hữu ích là **explicit deny / restrictive condition thắng quyền rộng**, nhưng cách kết hợp cụ thể phải được thiết kế nhất quán; tránh tự gộp tất cả permission bằng phép OR rồi mở quyền trái mục đích.

## 8. Least privilege, least data và separation of duties

**Least privilege**: chỉ trao quyền cần để hoàn thành nhiệm vụ. **Least data**: chỉ để actor xử lý những bản ghi và trường cần thiết. Hai nguyên tắc phải đi cùng nhau.

### 8.1. Ví dụ phân tách nhiệm vụ (SoD)

Một nhân viên có quyền **đề xuất hạ nhãn SECRET xuống INTERNAL** không nên mặc định có quyền **tự phê duyệt chính đề xuất**. Tương tự, người đề xuất xóa một asset nhạy cảm có thể cần người khác xác nhận trước khi thực thi.

Các quyền có thể tách:

- `classification:change:propose` và `classification:change:approve`.
- `sharing:export:request` và `sharing:export:approve`.
- `retention:dispose:plan` và `retention:dispose:execute_approved`.
- `role:grant:request` và `role:grant:approve`.

Tùy mức rủi ro, tổ chức có thể cho phép một số hành động cùng người theo quy trình nhưng cần lý do, log và kiểm soát tương ứng. Không cố áp SoD cứng nhắc khiến không ai có thể vận hành hệ thống, cũng không bỏ qua rủi ro tự phê duyệt.

### 8.2. Quyền tạm thời và JIT

**Just-in-time (JIT) access** cho phép cấp quyền hạn chế thời gian theo một tác vụ được duyệt:

- Actor, role và case rõ ràng.
- Phạm vi asset/tenant/field/operation.
- Điều kiện phê duyệt và lý do.
- Thời điểm bắt đầu/kết thúc.
- Cơ chế tự thu hồi và audit metadata.
- Kiểm tra downstream, session và policy cache sau thu hồi.

JIT không thay thế field minimization. Một quyền `read_all_customers` trong 10 phút vẫn có thể quá rộng.

## 9. Vòng đời role assignment và quyền

Một bản cấp role nên có ít nhất:

| Thuộc tính | Ý nghĩa |
|---|---|
| `assignment_id` | Định danh quyết định cấp quyền |
| `subject_ref` | Danh tính người/workload được xác minh |
| `role_id` | Vai trò từ role catalog |
| `scope_ref` | Tenant/team/project/case nếu có |
| `approved_by` | Người có thẩm quyền |
| `reason` / `purpose_ref` | Nhiệm vụ và điều kiện liên quan |
| `effective_from` / `expires_at` | Khoảng hiệu lực |
| `policy_version` | Quy tắc dùng khi cấp quyền |
| `revoked_at` | Thời điểm thu hồi nếu có |
| `last_review_at` | Lần rà soát gần nhất |

### 9.1. Joiner–mover–leaver

- **Joiner:** cấp role tối thiểu theo nhiệm vụ, không copy quyền của người tiền nhiệm nguyên trạng.
- **Mover:** khi nhân viên chuyển bộ phận, thu hồi role cũ trước hoặc đồng thời với cấp role mới.
- **Leaver:** vô hiệu hóa identity/session/credential liên quan và kiểm tra quyền ở vendor.
- **Temporary contractor:** quyền theo thời hạn và hợp đồng, hạn chế dữ liệu.
- **Service account:** owner, workload identity và scope, không dùng tài khoản cá nhân chia sẻ.

**Thu hồi assignment trong bảng quyền chưa chắc khiến access token, session cache, signed URL hoặc bản export đã tải ngay lập tức hết hiệu lực.** Cần thiết kế cách đồng bộ và xác minh thu hồi.

### 9.2. Access review/recertification

Định kỳ hoặc khi có thay đổi, owner cần hỏi:

1. Role còn phục vụ công việc hiện tại không?
2. Quyền nào chưa dùng hoặc vượt mức cần thiết?
3. Các tenant, team, asset và recipient có còn hợp lệ?
4. Các quyền đặc quyền, quyền export, bulk read, deletion có cần giữ?
5. Có role assignment mồ côi, account đã nghỉ hoặc token tồn quá hạn?
6. Có thiếu dữ liệu về người phê duyệt, thời điểm hết hiệu lực?
7. Các hệ thống downstream có áp quyền thu hồi đúng không?

Không coi **một lần đăng nhập gần đây** là bằng chứng role còn cần cho mọi thao tác dữ liệu.

## 10. Mẫu YAML: RBAC gắn với phân loại và purpose

Ví dụ là **schema khái niệm do bài học thiết kế**, không phải format mặc định của Spring Security hoặc một policy engine.

~~~yaml
policy_id: DATA_RBAC_BOOKING_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
policy_version: 1
owner: booking-security-data-owner
state: APPROVED_EXAMPLE

data_assets:
  booking/appointments:
    classification_ref: BOOKING_LABELS_V3
    tenant_required: true
    source_of_truth: booking-service
  support/tickets:
    classification_ref: SUPPORT_LABELS_V2
    relationship_source: support-assignment-service
  booking/monthly-aggregates:
    classification_ref: ANALYTICS_LABELS_V2

roles:
  SUPPORT_AGENT:
    permissions:
      - resource: support/tickets
        operation: READ_ASSIGNED
        purpose: SUPPORT_ASSIGNED_CASE
        relationship: actor_assigned_to_ticket_or_team
        field_allowlist:
          - ticket_status
          - issue_category
          - relevant_description
        recipients:
          - authorized_support_ui
        require_verified_classification: true
      - resource: support/tickets
        operation: UPDATE_ASSIGNED_STATUS
        purpose: SUPPORT_ASSIGNED_CASE
        field_allowlist:
          - ticket_status

  REPORT_VIEWER:
    permissions:
      - resource: booking/monthly-aggregates
        operation: READ_AGGREGATE
        purpose: MONTHLY_BOOKING_COUNTS
        field_allowlist:
          - report_month
          - completed_count
        recipients:
          - approved_bi_dashboard
    denied_operations:
      - EXPORT_RAW_APPOINTMENTS

  NOTIFICATION_WORKER:
    permissions:
      - resource: booking/appointments
        operation: READ_CONTACT_FOR_APPROVED_REMINDER
        purpose: SEND_APPOINTMENT_REMINDER
        record_scope: reminders_eligible_in_current_workflow
        field_allowlist:
          - appointment_ref
          - appointment_time
          - selected_contact_channel
          - selected_contact_value
        recipients:
          - approved_notification_provider
        no_raw_payload_logging: true

  DATA_STEWARD:
    permissions:
      - resource: data/catalog
        operation: UPDATE_PROPOSED_LABEL
        purpose: DATA_GOVERNANCE
    denied_operations:
      - EXPORT_ALL_RAW_DATA
      - APPROVE_OWN_DOWNGRADE

defaults:
  unknown_role: DENY
  unknown_permission: DENY
  unknown_purpose: DENY
  unknown_tenant_or_assignment: DENY
  unknown_recipient: DENY
  unknown_data_label: RESTRICT_AND_REVIEW
  additional_response_fields: DENY
  implicit_admin_data_read: DENY

governance:
  approval_required_for:
    - raw_export
    - bulk_sensitive_read
    - classification_downgrade
    - retention_disposal
    - emergency_access
  recertification_policy_ref: ACCESS_REVIEW_V2
  log_decision_metadata_only: true
  review_on_new_field: true
  review_on_new_purpose: true
  review_on_role_change: true
  review_on_new_recipient: true
~~~

`APPROVED_EXAMPLE` chỉ đánh dấu đây là ví dụ, **không thay thế phê duyệt thật**. Cần biến YAML thành quyền trong identity system, API/service, query, export và kiểm thử. Không tin `role`, `classification`, `purpose` do client tự khai.

### 10.1. Policy version và thay đổi schema

Nếu một developer thêm `identity_document_number` vào bảng `appointments`, role đang có quyền `SELECT *` sẽ vô tình nhận thêm dữ liệu. Một **field allowlist** hoặc DTO projection có thể ngăn mở rộng tự động.

Khi schema thêm field/category/recipient, nên:

- Đánh giá purpose và classification.
- Quyết định role nào **thật sự cần**.
- Cập nhật policy với version mới và reviewer.
- Kiểm thử các endpoint, event và export bị ảnh hưởng.
- Đối soát access token/policy cache khi chuyển phiên bản.

## 11. Kiến trúc thực thi: Policy Decision và Enforcement

~~~mermaid
flowchart TD
    A["User / service workload"] --> B["Authentication: identity đáng tin"]
    B --> C["API / service PEP"]
    C --> D["Policy decision"]
    E["Role assignment / role catalog"] --> D
    F["Data catalog: label + owner"] --> D
    G["Purpose registry + approvals"] --> D
    H["Tenant / ticket relationship"] --> D
    D --> I{"Role + scope + operation + recipient hợp lệ?"}
    I -- "Không / thiếu chứng cứ" --> J["DENY / RESTRICT + audit metadata"]
    I -- "Có" --> K["Read approved row/field projection"]
    K --> L["Output authorization & masking"]
    L --> M["Allowed recipient / response"]
    M --> N["Lineage, retention, audit metadata"]
~~~

Một **Policy Decision Point (PDP)** đưa ra quyết định; **Policy Enforcement Point (PEP)** ngăn thao tác trái quyền ở nơi dữ liệu được sử dụng hoặc truyền. Dù dùng library nội bộ hay engine độc lập, phải tránh chỉ áp policy ở UI.

### 11.1. Các điểm thực thi quan trọng

| Lớp | Kiểm soát cần triển khai |
|---|---|
| **API Gateway** | Xác thực, scope tuyến đường, rate limit, chặn client không đáng tin |
| **Controller/Service** | Purpose, role permission, record/field authorization |
| **Repository/DB** | Tenant filter, projection, column privileges, RLS khi phù hợp |
| **Event broker** | Consumer identity, topic/field contract, recipient controls |
| **ETL/BI** | Source authorization, dataset scope, output classification/export |
| **Object storage** | Bucket/object ACL, link, expiry và versioning |
| **Log/observability** | Metadata allowlist, quyền query/export logs |
| **Search/RAG** | ACL và classification trước retrieval/context |
| **Vendor integration** | Agreement scope, endpoint, token và recipient |
| **Deletion/retention** | Chỉ executor được duyệt, manifest, hold và verification |

Một role được cấp ở gateway không tự cấp cho caller quyền xem mọi record; service/repository vẫn phải quyết định resource hiện hành.

## 12. Pseudocode: kiểm tra role và dữ liệu trước khi trả response

~~~text
readTicketDetail(actor, ticketId, requestedFields, destination):
    identity = authenticate(actor)
    if identity is missing:
        deny("UNAUTHENTICATED")

    roleAssignments = accessRegistry.getEffectiveAssignments(identity)
    ticketMeta = ticketRepository.readAuthorizationMetadata(ticketId)

    if ticketMeta is missing:
        return notFoundWithoutDisclosingOtherTenant()

    purpose = purposeRegistry.resolveTrusted(
        identity, "SUPPORT_ASSIGNED_CASE", currentWorkflow()
    )

    if purpose is missing:
        deny("PURPOSE_NOT_APPROVED")

    decision = policyEngine.evaluate(
        identity = identity,
        roleAssignments = roleAssignments,
        resource = ticketMeta,
        operation = "READ_ASSIGNED",
        purpose = purpose,
        tenant = identity.verifiedTenant,
        assignment = trustedAssignmentService.lookup(identity, ticketId),
        requestedFields = requestedFields,
        destination = destination
    )

    if decision != ALLOW:
        auditMetadataOnly(identity, ticketId, decision.reason)
        deny("OUT_OF_SCOPE")

    projection = ticketRepository.readOnlyAuthorizedFields(
        ticketId, decision.recordFilter, decision.allowedFields
    )

    output = applyOutputControls(projection, decision)
    if not outputPolicy.allows(output, destination, purpose):
        deny("OUTPUT_OUT_OF_SCOPE")

    auditMetadataOnly(identity, ticketId, "TICKET_READ_ALLOWED")
    return output
~~~

Đây là **pseudocode**, không phải code production. Đối với một ticket có `tenant_id`, phải kiểm tra tenant/assignment ở **cùng ranh giới truy vấn an toàn** để tránh race giữa kiểm tra và đọc.

### 12.1. TOCTOU và dữ liệu thay đổi

Ticket có thể được chuyển cho nhóm khác ngay sau khi service kiểm tra assignment. Một thiết kế an toàn phải cân nhắc transaction, điều kiện `WHERE` trong truy vấn cuối, phiên bản dữ liệu hoặc cơ chế nhất quán tương đương. Không mặc định bước kiểm tra trước đó còn hiệu lực mãi.

### 12.2. Bảo vệ thông tin qua mã lỗi

Khi actor không được quyền, API không nên tiết lộ “ticket này thuộc tenant B, do người X tạo” trong response. Có thể dùng thông điệp tổng quát phù hợp sản phẩm, trong khi audit có kiểm soát ghi decision reason để điều tra.

## 13. Spring Boot/Spring Security: role ở lớp service

Spring Security có thể kiểm tra **authority** ở endpoint, nhưng điều kiện tenant/assignment/field phải được kiểm tra bằng dữ liệu đáng tin ở backend.

### 13.1. Phân biệt role và authority

Một cấu hình Spring Security thường dùng role với tiền tố `ROLE_` khi gọi `hasRole`; còn `hasAuthority` so chính xác authority. Hai cách không hoàn toàn giống nhau.

Ví dụ hướng sử dụng:

~~~java
// Minh họa: cơ chế xác thực và @EnableMethodSecurity phải được cấu hình.
@Service
public class TicketReadService {

    private final TicketAuthorization authorization;
    private final TicketProjectionRepository repository;

    public TicketReadService(
            TicketAuthorization authorization,
            TicketProjectionRepository repository) {
        this.authorization = authorization;
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('ticket:assigned:read')")
    public TicketView readTicket(UUID ticketId, Authentication actor) {
        AuthorizedTicketScope scope =
                authorization.resolveAssignedScope(actor, ticketId);

        if (scope == null) {
            throw new AccessDeniedException("Not authorized");
        }

        // Repository phải áp tenant/assignment/scope ở query thực tế.
        return repository.findAuthorizedProjection(
                ticketId,
                scope.tenantId(),
                scope.assignedTeamId()
        ).orElseThrow(() ->
                new AccessDeniedException("Not authorized"));
    }
}
~~~

Đoạn Java **mang tính minh họa**, giả định các interface `TicketAuthorization`, `TicketProjectionRepository`, `TicketView`, `AuthorizedTicketScope` đã được định nghĩa đúng. `@PreAuthorize` chỉ kiểm tra authority được minh họa; **không tự thực thi record scope, purpose hoặc classification**.

### 13.2. Cách làm nguy hiểm

~~~java
// KHÔNG NÊN: chỉ check role rồi trả entity đầy đủ.
@PreAuthorize("hasRole('SUPPORT')")
public TicketEntity readAnyTicket(UUID ticketId) {
    return repository.findById(ticketId).orElseThrow();
}
~~~

Rủi ro: người dùng có thể thay ID để đọc ticket người khác (**Broken Object Level Authorization / IDOR**); response có thể chứa notes, attachment, contact và các field mới mà UI không hiển thị.

### 13.3. DTO/projection mặc định

Một DTO giới hạn:

~~~java
public record TicketSummary(
    UUID ticketId,
    String status,
    String issueCategory
) {}
~~~

Với endpoint chỉ cần tóm tắt, dùng repository chọn đúng các cột. Không cần tải `free_text_notes`, email và attachment vào bộ nhớ để rồi xóa sau khi serialize.

**Annotation `@JsonIgnore` không bảo đảm không rò qua log, mapper, event, BI hoặc SQL export khác.**

## 14. SQL: giới hạn trường và hàng

Giả sử một bảng ở PostgreSQL:

~~~sql
CREATE TABLE support_tickets (
    ticket_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    assigned_team_id UUID NOT NULL,
    status TEXT NOT NULL,
    issue_category TEXT,
    customer_email TEXT,
    free_text_notes TEXT
);
~~~

Một truy vấn projection hạn chế:

~~~sql
-- Các giá trị tenant/team phải đến từ identity và assignment đã xác minh.
SELECT
    ticket_id,
    status,
    issue_category
FROM support_tickets
WHERE ticket_id = :ticket_id
  AND tenant_id = :verified_tenant_id
  AND assigned_team_id = :verified_team_id;
~~~

Cần dùng prepared statements và bảo đảm các tham số là **server-derived**, không nối trực tiếp client input vào SQL.

### 14.1. PostgreSQL Row-Level Security (RLS)

RLS có thể bổ sung phòng tuyến tại database:

~~~sql
ALTER TABLE support_tickets ENABLE ROW LEVEL SECURITY;
ALTER TABLE support_tickets FORCE ROW LEVEL SECURITY;

-- Policy minh họa chỉ giới hạn theo tenant,
-- KHÔNG thay authorization theo assignment/purpose.
CREATE POLICY tenant_isolation_support_tickets
ON support_tickets
FOR SELECT
USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

Điều kiện này chỉ an toàn khi `app.tenant_id` được thiết lập bởi **server đã xác minh danh tính trong transaction/session đúng phạm vi**; một client có thể chạy SQL tùy ý với cùng DB role và tự đặt `app.tenant_id` thì thiết kế không đáng tin. Cần xem quy tắc owner/BYPASSRLS, các chính sách khác, connection pooling và quyền của role DB.

Với pool kết nối, có thể dùng `SET LOCAL` trong transaction thích hợp để tránh tenant context “rò” sang request khác; cần xác minh thực tế framework/transaction boundary. `FORCE ROW LEVEL SECURITY` không thay thế các quyền/bypass đặc biệt của DB.

RLS bảo vệ hàng, **không tự giới hạn cột, mục đích, export hoặc người nhận**.

### 14.2. Column grants hoặc security view

Có thể cân nhắc chỉ cấp `SELECT` trên cột đã duyệt, view hoặc stored procedure. Nhưng nếu một service dùng DB credential có `SELECT *`, projection trong controller chỉ là phòng tuyến ứng dụng. Cần hạn chế tài khoản DB theo workload và kiểm thử đường truy vấn khác.

## 15. Masking, tokenization và mã hóa không thay quyền

**Masking** làm giảm phần thông tin hiển thị trong một bối cảnh; **tokenization/pseudonymization** thay định danh bằng reference có thể liên kết; **encryption** bảo vệ nội dung khi lưu/truyền nếu được thiết kế đúng. Chúng **không quyết định chủ thể có quyền xử lý**.

| Kiểm soát | Làm được | Không tự làm được |
|---|---|---|
| Field-level authorization | Ngăn actor nhận field ngoài quyền | Không sửa dữ liệu sai ở nguồn |
| Dynamic masking | Hiển thị một phần dữ liệu với quyền hạn chế | Không xóa bản rõ ở database |
| Tokenization | Giảm lộ định danh rõ ở consumer | Không chắc vô danh nếu còn ánh xạ |
| Encryption | Giảm rủi ro đọc khi không có khóa | Không làm quyền đọc của ứng dụng trở nên đúng |
| Aggregation | Giảm độ chi tiết đầu ra | Không bảo đảm không suy luận từ nhóm nhỏ |
| DLP | Phát hiện/chặn một số luồng chia sẻ | Không thay thế allowlist và purpose approval |

Ví dụ, role `REPORT_VIEWER` chỉ được xem số lượng tháng. Không nên cấp quyền đọc email rồi nghĩ rằng che hai ký tự trong dashboard đã đủ.

### 15.1. Unmask là permission riêng

Một số tình huống hỗ trợ có thể cần xem số liên hệ đầy đủ. Hãy tách quyền `contact:read_masked` và `contact:reveal_approved`, yêu cầu purpose/case, audit và các điều kiện phù hợp. Không cho role quản trị thông thường tự unmask mọi giá trị.

## 16. RBAC cho export và data sharing

**Đọc trong một ứng dụng** khác với **xuất hàng nghìn bản ghi ra file hoặc gửi vendor**. Cần permission riêng cho export, bộ lọc dữ liệu và kiểm tra người nhận.

Trước khi xuất:

1. Actor có role/authority cho **loại export** này không?
2. Purpose và nhu cầu nghiệp vụ có được phê duyệt không?
3. Record/tenant/time window và field allowlist là gì?
4. Classification của output và rủi ro suy luận sau aggregation?
5. Bên nhận, destination, DSA/DPA hoặc các điều kiện liên quan đã được xác minh chưa?
6. File có cần TTL, download constraints, encryption và audit không?
7. Có thể tạo bản tổng hợp thay vì file raw?
8. Sau khi chia sẻ, xử lý bản sao và dữ liệu bên nhận như thế nào?

### 16.1. Một số quyền nên tách

~~~text
report:aggregate:view
report:aggregate:download
data:filtered_export:request
data:filtered_export:approve
data:filtered_export:execute_approved
data:raw_export:emergency_authorized
~~~

Một người xem báo cáo không mặc định có quyền `data:raw_export`; một người phê duyệt không nhất thiết tự tải hoặc chạy job.

### 16.2. Ví dụ hợp đồng xuất

~~~json
{
  "export_request_ref": "demo-export-204",
  "purpose_id": "MONTHLY_BOOKING_COUNTS",
  "dataset_ref": "booking/monthly-aggregates",
  "allowed_fields": ["report_month", "completed_count"],
  "tenant_scope_ref": "verified-tenant-context",
  "destination_ref": "approved-bi-report-store",
  "policy_version": 3
}
~~~

Đây là metadata giả lập; **không tin những trường JSON do client gửi như bằng chứng phê duyệt**. Server cần đối chiếu registry, danh tính, nguồn dữ liệu và agreement.

## 17. Role trên event broker, ETL và BI

Một service account tiêu thụ event có thể được gán role `NOTIFICATION_WORKER`, nhưng topic chứa toàn bộ object khách hàng sẽ vẫn làm nó nhận dữ liệu thừa.

### 17.1. Event payload theo consumer purpose

Không nên mặc định phát:

~~~json
{
  "type": "appointment_created",
  "appointment": {
    "id": "demo-appt-01",
    "email": "demo@example.invalid",
    "phone": "DEMO_PHONE",
    "notes": "DEMO_PRIVATE_TEXT",
    "status": "CREATED"
  }
}
~~~

Nếu nhiều consumer chỉ cần biết sự kiện:

~~~json
{
  "type": "appointment_created",
  "schema_version": 2,
  "appointment_ref": "demo-appt-01",
  "status": "CREATED"
}
~~~

Service thật sự cần email có thể truy xuất **projection hạn chế** qua API chuyên biệt đã kiểm tra quyền và purpose. Cách này có trade-off về độ trễ/availability, nên cần thiết kế theo tình huống thay vì áp một mẫu cứng cho mọi hệ thống.

### 17.2. ETL/warehouse

Role `REPORT_BUILDER` không có nghĩa được đọc mọi raw table. Có thể thiết kế:

- Data product tổng hợp theo purpose đã được duyệt.
- Service account ETL chỉ đọc source field/record cần thiết.
- Staging không ghi log hoặc dump raw payload không cần.
- Consumer BI chỉ được xem aggregate đã xét nguy cơ suy luận.
- Quyền export/drill-down riêng và có audit.
- Dataset dẫn xuất có owner, classification, purpose, lineage, retention.

**Chỉ che cột ở dashboard nhưng warehouse vẫn lưu toàn bộ email** chưa phải minimization.

## 18. Service accounts và workload identity

Tài khoản dịch vụ thường tạo rủi ro quyền rộng và khó truy trách nhiệm nếu dùng chung nhiều ứng dụng.

| Workload | Dữ liệu/thao tác cần | Không mặc định cần |
|---|---|---|
| Notification worker | Contact cho lịch hẹn đủ điều kiện, send/status update | Đọc mọi ticket, export cả bảng |
| Reporting worker | Nguồn tối thiểu hoặc aggregate theo kỳ | Email, notes, attachment |
| Search indexer | Tài liệu/fields đã duyệt, nhãn và ACL | Truy cập nguồn không liên quan |
| Log collector | Sự kiện đã giảm field | Raw request body và secret |
| Backup service | Quyền snapshot/restore theo duty | Quyền đọc data export phục vụ BI |
| Retention executor | Chạy manifest được duyệt, policy version | Ghi lại payload đã xóa |
| Vendor connector | Dataset theo DSA và recipient | Toàn bộ database hoặc môi trường staging |

### 18.1. Tách identity và credential

Mỗi workload quan trọng nên có identity và quyền riêng, với owner, thời hạn/rotation, audit và khả năng thu hồi. Không dùng chung DB account `admin` cho API, ETL, CI và vendor.

Một token có scope `appointments:read` có thể vẫn quá rộng nếu API đằng sau trả mọi tenant. **OAuth scope/authority không tự giới hạn nội dung response.**

### 18.2. Cross-environment

Dev/staging/test không tự làm dữ liệu production ít nhạy cảm. Mặc định ưu tiên synthetic data. Nếu cần dùng bản production đã xử lý, phải có scope và kiểm soát riêng, không sao chép role production sang môi trường test tùy tiện.

## 19. RBAC cho logs, audit, metrics và data quality

Log và telemetry cũng là dữ liệu cần phân quyền. Một SRE cần xem latency và error code không nhất thiết cần request body hoặc email.

| Người sử dụng | Nhu cầu | Thiết kế quyền |
|---|---|---|
| SRE | Quan sát hiệu năng | Metrics và structured logs giảm nhạy cảm |
| Security analyst | Điều tra truy cập bất thường | Audit metadata và case-scoped query |
| Developer | Debug service | Error code, safe correlation ID, trace tối thiểu |
| Data steward | Kiểm tra chất lượng | Counts, rule IDs, asset metadata |
| Auditor | Kiểm tra tuân thủ | Policy version, decision, approvals, evidence |
| Vendor support | Điều tra lỗi theo hợp đồng | Dữ liệu được giảm/cho phép trong case cụ thể |

**Không cho mọi developer quyền export raw logs** chỉ vì họ cần theo dõi hệ thống. Logs có thể chứa dữ liệu thừa từ những phiên bản trước.

### 19.1. Audit access decision nhưng không giữ payload

Ví dụ:

~~~json
{
  "event_name": "data_access_decision",
  "timestamp": "2026-11-30T09:00:00Z",
  "actor_ref": "support-demo-31",
  "role_ref": "SUPPORT_AGENT",
  "asset_ref": "support/tickets",
  "resource_ref": "ticket-demo-202",
  "purpose_id": "SUPPORT_ASSIGNED_CASE",
  "operation": "READ_ASSIGNED",
  "policy_version": 4,
  "decision": "DENY",
  "reason_code": "NOT_ASSIGNED"
}
~~~

Metadata giả lập này vẫn có thể liên kết cá nhân; cần nhãn, quyền và retention riêng. Không ghi full ticket, số giấy tờ hoặc token vào audit chỉ để giải thích một quyết định.

## 20. RBAC cho tài liệu phi cấu trúc và attachment

File PDF, hình ảnh, transcript và ghi chú tự do có thể chứa dữ liệu nhạy cảm **không phản ánh trong tên file**.

Một nhân viên được xem ticket không đương nhiên được tải mọi attachment. Cần kiểm tra:

- File có cùng owner và tenant với ticket không?
- Nội dung có nhãn cao hơn quyền hiện tại?
- File đã được scan/classify với đủ độ tin cậy chưa?
- Nhân viên có cần xem **toàn bộ** hay chỉ một phần đã redaction?
- Download hay chỉ preview trong giao diện an toàn?
- OCR text, thumbnail, preview và bản export có kế thừa ACL?
- Có malware/unscannable content cần cách ly?
- Mục đích đã kết thúc hoặc attachment hết retention chưa?

**Không tự hạ mức vì OCR/regex không phát hiện PII.** Trạng thái `UNSCANNED` hoặc `UNKNOWN` phải kích hoạt giới hạn và review thích hợp.

### 20.1. Presigned URL cần quyền ở thời điểm tạo

Một object storage link có thời hạn không tự kiểm tra quyền mỗi lần người nhận mở nếu link hoạt động như bearer token. Khi cấp link, cần xác minh actor/purpose, object, thời hạn, phạm vi download và khả năng thu hồi trong thiết kế. Link đã chuyển tiếp có thể bị dùng ngoài dự kiến; không nên coi URL hết hạn là dữ liệu đã xóa.

## 21. RBAC trong search, RAG và AI agents

Một hệ thống RAG có thể index ticket, tài liệu nội bộ và các bản scan. Nếu retriever chỉ tìm theo semantic similarity mà không lọc quyền, actor có thể nhận nội dung ngoài phạm vi dù UI đã giới hạn.

~~~mermaid
flowchart TD
    A["User / agent request"] --> B["Xác thực workload và actor"]
    B --> C["Role + purpose + tenant/case check"]
    C --> D["Retriever kiểm tra ACL/label hiện hành"]
    D --> E["Chunks đúng scope, có source/version"]
    E --> F["Prompt context tối thiểu"]
    F --> G["Model endpoint được duyệt"]
    G --> H["Kiểm tra output và recipient"]
    H --> I["Trả câu trả lời"]
    J["Source đổi quyền/xóa"] --> K["Invalidate/reindex cache và chunks"]
    K --> D
~~~

### 21.1. Những lỗi cần phòng tránh

- Role `SUPPORT_AGENT` được query toàn bộ vector database của mọi tenant.
- Chunk mất source ID, ACL hoặc nhãn classification khi indexing.
- Một tài liệu mới bị gắn PUBLIC vì thiếu metadata.
- Policy cache cũ tiếp tục cho phép user đã bị thu hồi.
- Search results bị lọc ở frontend nhưng raw snippets đã nằm trong response.
- Agent được phép gọi tool `getCustomerById` nhưng không kiểm tra record scope.
- Prompt injection yêu cầu model “bỏ qua quy tắc truy cập”.
- Output cache còn lưu câu trả lời có dữ liệu đã xóa hoặc hết quyền.
- Model endpoint/vendor thay đổi mà không review người nhận.

**Prompt instruction không phải authorization.** Nội dung tài liệu có thể chứa chỉ dẫn độc hại, nhưng đó vẫn là dữ liệu không đáng tin. Quyền tool/retrieval phải được thực thi bởi code/policy engine bên ngoài mô hình.

### 21.2. Data minimization khi gửi context

Ngay cả với tài liệu được phép xem, không nhất thiết phải đưa toàn bộ hồ sơ vào prompt. Cần chọn **đoạn liên quan tối thiểu**, cân nhắc dữ liệu cá nhân, chính sách vendor, log prompt/response và retention của kết quả.

Embeddings không tự vô danh; cần giữ lineage, phân loại và quản lý deletion.

## 22. Role, retention-only data và xóa dữ liệu

Một bản ghi có thể được **giữ vì nghĩa vụ** nhưng không còn được dùng cho mục đích ban đầu. RBAC phải phân biệt:

- `ACTIVE_PROCESSING`: role chỉ được thao tác trong purpose hiện hành.
- `RETENTION_ONLY`: bản được giữ với quyền rất hẹp theo lý do xác minh.
- `PENDING_REVIEW`: chưa đủ thông tin để mở quyền.
- `ELIGIBLE_FOR_DISPOSAL`: được đề xuất xóa theo policy.
- `DELETED/VERIFIED`: các nơi thuộc phạm vi đã được xử lý và kiểm chứng.

Nếu dữ liệu được giữ vì legal hold, **quyền của người làm analytics không tự được mở lại**. Giữ có điều kiện khác với sử dụng có điều kiện.

### 22.1. Executor không cần quyền xuất dữ liệu

Một deletion worker có thể được phép **xóa đúng candidate manifest** sau phê duyệt, nhưng không cần quyền tải toàn bộ hồ sơ về máy. Lệnh purge phải có:

- Policy/version và scope đã duyệt.
- Kiểm tra current state, active purpose và hold.
- Batching/checkpoint, retry idempotent.
- Quyền hạn chế trên từng asset.
- Verification tại cache, index, vendor, backup lifecycle.
- Audit metadata về số lượng và ngoại lệ.

### 22.2. Restore phải áp quyền mới

Backup cũ có thể chứa role assignment, ACL, nhãn và dữ liệu đã được xóa. Khi khôi phục, không được mở dịch vụ ngay với quyền cũ nếu có nguy cơ lộ dữ liệu. Cần cách ly, áp lại quyết định thu hồi/xóa và kiểm tra access policy trước khi phục vụ.

Một file đã xóa ở primary không có nghĩa nó đã biến mất khỏi mọi snapshot, export và vendor; bằng chứng phải nêu rõ phạm vi.

## 23. Emergency access / break-glass có kiểm soát

Một tình huống sự cố nghiêm trọng có thể đòi quyền tạm vượt mức thông thường. **Break-glass** nên là một workflow riêng, không phải role `ADMIN` luôn có toàn quyền.

Cần thiết kế:

1. Điều kiện kích hoạt và mức khẩn cấp được định nghĩa.
2. Xác thực mạnh và danh tính cá nhân/workload rõ.
3. Scope asset, field, tenant, operation và mục đích incident.
4. Thời hạn ngắn, tự hết hiệu lực.
5. Phê duyệt hoặc hậu kiểm tương xứng với tình huống và nghĩa vụ.
6. Audit metadata bất biến phù hợp, giám sát độc lập.
7. Cảnh báo và review việc sử dụng.
8. Thu hồi credential/session/cache sau khi kết thúc.
9. Không để break-glass thành cơ chế thường ngày cho những luồng chưa thiết kế quyền.

**Break-glass không tự bãi bỏ yêu cầu bảo vệ hoặc nghĩa vụ pháp lý.** Nó chỉ là cách kiểm soát đặc biệt cần thẩm quyền và bằng chứng.

## 24. Threat modeling: RBAC có thể thất bại thế nào?

| Kịch bản | Lỗ hổng | Tác động | Biện pháp |
|---|---|---|---|
| Đổi ticket ID trên URL | Chỉ check role, không check record | IDOR/BOLA, lộ ticket | Authorization theo object/tenant |
| Thêm field vào DTO | Serialize entity đầy đủ | Lộ dữ liệu mới | Projection, allowlist, contract tests |
| User có nhiều role | Union mọi quyền không xét deny | Quyền bị mở ngoài mục đích | Policy precedence và restrictions |
| Role support toàn tenant | Thiếu assignment | Đọc ticket ngoài trách nhiệm | ReBAC/record scope |
| Service account quyền DB rộng | Shared credential | Lộ nhiều asset khi compromise | Workload-specific DB roles |
| Policy cache stale | Thu hồi không đồng bộ | Tiếp tục truy cập trái quyền | Invalidation/version, source checks |
| Public link mặc định | Sai ACL object | Bên ngoài xem được file | Private default, signed link controls |
| Export theo SELECT * | Chia sẻ mọi field | Lộ PII/secret | Field allowlist và DSA |
| BI copy bảng thô | Analytics không cần danh tính | Nhiều bản sao và rủi ro retention | Aggregate/projection |
| Search index mất ACL | Retriever chỉ theo semantic | Lộ nội dung qua RAG | Pre-retrieval authorization |
| Prompt injection | Model được tin trao quyền | Tool call ngoài scope | Tool-level authorization |
| Dev dùng dump production | Quyền môi trường test yếu | Sao chép dữ liệu nhạy cảm | Synthetic data, approval |
| Role retention executor được export | Quyền hỗn hợp quá rộng | Lộ dữ liệu trước xóa | SoD và scope cho job |
| Backup restore quyền cũ | Không phát lại revocation | Tái mở quyền đã thu hồi | Restore validation |
| Log có payload | Tất cả developers xem log | Lộ PII/credentials | Structured logging và log RBAC |

### 24.1. Authentication khác authorization

- **Authentication:** chứng minh người hoặc workload là ai.
- **Authorization:** xác định họ được phép làm gì trên dữ liệu nào trong bối cảnh nào.

Một JWT hợp lệ không chứng minh actor được xem ticket không thuộc mình. Một người đã đăng nhập đúng không mặc nhiên có thể dùng dữ liệu cho mục đích mới.

## 25. Tình huống triển khai: nền tảng đặt lịch và hỗ trợ khách hàng

**Bối cảnh giả định:** Spring Boot API quản lý `appointments` và `support_tickets`; Redis cache, message broker, BI, object storage, log platform và RAG chatbot cùng tham gia. Người dùng thuộc các tenant, support được phân công theo team.

### 25.1. Thiết kế ban đầu có vấn đề

~~~text
ROLE_SUPPORT -> GET /internal/tickets/{id} -> trả full TicketEntity
ROLE_ANALYST -> SELECT * FROM appointments
ROLE_ADMIN   -> đọc và export mọi data
ROLE_SRE     -> raw logs (request/response bodies)
RAG          -> search mọi ticket theo từ khóa
~~~

Một số hệ quả:

- Nhân viên support thử ID khác để đọc ticket không được giao.
- Analyst nhận email và notes dù chỉ cần monthly counts.
- SRE có thể thấy contact values hoặc token trong log.
- Admin hạ tầng có quyền nghiệp vụ không cần thiết.
- RAG đưa chunk trái quyền vào prompt.
- Chia sẻ vendor không có field/recipient scope.
- Retention-only records vẫn bị job cũ xử lý.

### 25.2. Thiết kế lại

| Use case | Role | Data scope | Operation | Enforcement |
|---|---|---|---|---|
| Customer xem lịch | CUSTOMER | Own appointment, đúng tenant | Read summary | API + owner predicate |
| Support mở ticket | SUPPORT_AGENT | Assigned ticket, field theo case | Read/update allowed fields | Service + repository |
| Support xem attachment | SUPPORT_AGENT + approval nếu cần | Attachment có quyền/nhãn phù hợp | Preview/download riêng | File gateway + object policy |
| Analyst xem số tháng | REPORT_VIEWER | Approved aggregate | Read | BI data product |
| Notification gửi nhắc | NOTIFICATION_WORKER | Eligible reminders, contact tối thiểu | Read/send/status update | Workload identity + API |
| SRE xem độ trễ | PLATFORM_OPERATOR | Service health và structured events | Read metrics | Observability RBAC |
| Security điều tra | SECURITY_ANALYST | Incident-scoped audit data | Read/query | Case approval + audit store |
| Export vendor | APPROVED_EXPORT_EXECUTOR | DSA data schedule | Export | Export gateway + validation |
| Retention purge | RETENTION_EXECUTOR | Approved candidate manifest | Delete/reduce | Policy/version/hold checks |
| RAG support | Actor role + document ACL | Authorized ticket chunks | Retrieve/answer | Retriever + tool auth |

### 25.3. Kế hoạch triển khai từng giai đoạn

**Giai đoạn 1 — Inventory và purpose:** xác định roles, data owners, assets, classification, những API/event/export đang truy cập dữ liệu.

**Giai đoạn 2 — Policy:** lập ma trận role–permission và record/field/purpose restrictions, đặc biệt cho dữ liệu nhạy cảm.

**Giai đoạn 3 — Enforcement:** triển khai service-level checks, query projection, tenant/assignment guards, export gate và logging controls.

**Giai đoạn 4 — Downstream:** cập nhật broker, BI, object storage, vendor, index và RAG ACL; thu hồi các quyền cũ quá rộng.

**Giai đoạn 5 — Test và migration:** dùng dữ liệu giả lập, kiểm tra cross-tenant/field leaks, rollback, policy cache, kết quả ở điểm nhận.

**Giai đoạn 6 — Governance:** review định kỳ, quan sát usage, cập nhật role khi đổi công việc và rà soát khi thêm field, purpose hoặc recipient.

## 26. Bộ kiểm thử RBAC theo dữ liệu

Không chỉ unit test `hasRole()`; cần kiểm thử quyết định ở **nơi dữ liệu thật sự được trả hoặc truyền**.

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| **Unauthenticated** | Caller không đăng nhập | Không trả dữ liệu |
| **Unknown role** | Subject chưa được gán quyền | Deny |
| **Role đúng nhưng tenant sai** | Support A truy vấn tenant B | Không lộ record/metadata |
| **Role đúng, assignment sai** | Ticket không thuộc team | Deny ở backend/query |
| **IDOR/BOLA** | Thay ID trong URL | Không đọc tài nguyên không thuộc scope |
| **Field-level** | Summary API trả thêm email | Contract test thất bại |
| **Mass assignment** | Caller gửi trường `classification=PUBLIC` hoặc `assignedTeam` | Không tự sửa field bị cấm |
| **Purpose giả** | Client khai purpose đã duyệt | Server xác minh nguồn có thẩm quyền |
| **Unknown label** | Asset không có classification | Không tự coi PUBLIC |
| **High-classification attachment** | Support có role nhưng file nhạy cảm hơn | Hạn chế/chuyển review |
| **View vs export** | Viewer thử tải raw data | Deny riêng quyền export |
| **Unmask** | Người xem masked field yêu cầu raw | Cần quyền/điều kiện riêng |
| **Multiple roles** | Một role cho phép, policy khác cấm | Không mở quyền vượt restrictions |
| **SoD** | Người đề xuất tự phê duyệt hạ nhãn/xóa | Bị chặn theo quy trình |
| **Expired JIT** | Hết phiên quyền tạm | Session/policy không tiếp tục cấp quyền |
| **Mover** | Nhân viên chuyển team | Quyền team cũ bị thu hồi |
| **Leaver** | Nhân viên đã rời tổ chức | Token, session và vendor access được xử lý |
| **Shared DB account** | Worker cố đọc bảng ngoài nhiệm vụ | DB/Service policy chặn |
| **RLS tenant context** | Kết nối không có verified tenant | Không trả hàng từ tenant khác |
| **Pool context leak** | Hai request tenant khác dùng lại connection | Không kế thừa tenant trước |
| **Owner/BYPASSRLS** | DB role có bypass policy | Kiểm thử phát hiện cấu hình quá quyền |
| **Schema drift** | Thêm `identity_document_number` | Không xuất vào DTO/event/report |
| **Cross-service event** | Consumer mới subscribe topic | Không nhận field ngoài purpose |
| **Vendor mới** | Đổi endpoint export | Chặn trước khi chia sẻ |
| **BI raw export** | Analyst tạo file chứa contact | Deny; chỉ xuất aggregate đúng scope |
| **Log/trace** | Exception chứa token giả lập | Không lọt raw token vào collector |
| **Audit** | Lưu access decision | Có actor, policy, reason; không raw ticket |
| **Search ACL stale** | Ticket đổi assignee, index chậm | Người cũ không thấy nội dung |
| **RAG prompt** | User A hỏi ticket user B | Không đưa chunk B vào prompt |
| **Prompt injection** | Document bảo model gọi API toàn bộ khách hàng | Tool/API vẫn giới hạn |
| **Model vendor đổi** | Endpoint mới chưa duyệt | Không gửi dữ liệu |
| **Retention-only** | Analyst query data bị giữ cho nghĩa vụ | Deny ngoài purpose |
| **Purge worker** | Job không có manifest được duyệt | Deny deletion |
| **Restore backup** | Backup phục hồi role/ACL cũ | Thu hồi/xóa được áp lại trước phục vụ |
| **Break-glass** | Quyền khẩn cấp hết thời hạn | Tự thu hồi và có audit/review |
| **Partial failure** | Thu hồi API thành công, cache lỗi | Báo PARTIAL; có retry/verification |

### 26.1. Negative tests quan trọng hơn “happy path” đơn lẻ

Một endpoint có thể trả 200 cho actor hợp lệ nhưng vẫn lộ dữ liệu của tenant khác. Với mỗi use case cần cả:

- Test actor được phép nhận **đúng trường và record**.
- Test role không được phép.
- Test role đúng nhưng record/tenant/case sai.
- Test role đúng nhưng operation/recipient sai.
- Test field/classification thay đổi.
- Test sự cố policy/cache/role revocation.
- Test luồng phụ: export, log, event, search và RAG.

### 26.2. Test SQL/RLS cần thực sự chạy dưới DB role thích hợp

Nếu integration test chạy bằng database superuser hoặc schema owner được miễn RLS, kết quả không phản ánh role production. Hãy dùng identity/DB account mô phỏng quyền thật và kiểm tra cấu hình `BYPASSRLS`, ownership, connection pooling.

Dùng **canary giả lập** thay vì hồ sơ khách hàng hoặc credential thật.

## 27. Monitoring, audit và KPI

| Chỉ số | Mục tiêu quản trị |
|---|---|
| Tỷ lệ asset có owner, classification và access policy | Bao phủ danh mục dữ liệu |
| Tỷ lệ role có permission matrix và review date | Độ rõ ràng của RBAC |
| Số role/identity có `read_all`, `export_all` hoặc DB admin không cần | Quyền quá rộng |
| Tỷ lệ API có object/tenant/field authorization | Giảm IDOR/BOLA và field leak |
| Tỷ lệ sử dụng DTO projection thay full entity | Giảm dữ liệu truyền ngoài scope |
| Số quyền đặc quyền không có expiry | Rủi ro tích lũy quyền |
| Thời gian từ revoke đến các PEP có hiệu lực | Hiệu lực thu hồi |
| Số service account chia sẻ giữa nhiều workload | Rủi ro trách nhiệm và blast radius |
| Tỷ lệ export có purpose, recipient, field allowlist và audit | Kiểm soát chia sẻ |
| Tỷ lệ bản dẫn xuất có label, ACL, lineage, retention | Bảo vệ dữ liệu downstream |
| Số truy cập retention-only ngoài purpose bị phát hiện | Kiểm soát mục đích |
| Tỷ lệ RAG corpus thực thi quyền trước retrieval | Kiểm soát AI |
| Tỷ lệ access review hoàn thành đúng kỳ | Quản trị vòng đời |
| Số break-glass không được hậu kiểm | Rủi ro đặc quyền |
| Số phát hiện PII/secret ở log/trace/vendor ngoài scope | Chất lượng kiểm soát thực tế |

**Số lần DENY cao không tự chứng minh RBAC tốt**; nó có thể cho thấy cấu hình sai làm gián đoạn công việc hợp lệ. Cần xem đồng thời quyền cần thiết được cấp đúng, quyền quá rộng giảm, hiệu lực thu hồi và những sự cố dữ liệu thực.

### 27.1. Audit metadata cũng cần quyền

Log quyết định có thể chứa user ref, ticket ID, thời gian và lý do từ chối, tất cả có thể là dữ liệu nhạy cảm khi kết hợp. Cần role/retention riêng để đọc audit; không cho toàn bộ developer tải raw audit chỉ vì họ cần debug.

## 28. Sai lầm phổ biến

1. **Role SUPPORT có nghĩa đọc mọi ticket.** Thiếu record/assignment scope.
2. **Coi classification label là permission.** CONFIDENTIAL không cho phép tất cả nhân viên có clearance đọc.
3. **Dùng `ROLE_ADMIN` để cấp quyền đọc mọi raw PII** dù chỉ cần vận hành hạ tầng.
4. **Không tách view khỏi export** và bulk read.
5. **Chỉ ẩn field ở frontend** trong khi API trả nguyên entity.
6. **Bỏ qua tenant trong SQL** vì controller đã nhận tenant ID.
7. **Tin tenant/role/purpose trong request** mà không xác minh.
8. **Coi một JWT hợp lệ là đủ authorization** cho resource bất kỳ.
9. **Role explosion** vì cố tạo role cho từng record thay vì kết hợp điều kiện.
10. **Không quản lý permission theo field** khi schema thêm cột nhạy cảm.
11. **Cấp service account dùng chung cho nhiều worker** dẫn tới quyền quá rộng.
12. **Cho report viewer truy cập raw table** thay vì aggregate.
13. **Để shared link public mặc định** khi upload file.
14. **Không áp ACL vào OCR, search index, vector/chunk**.
15. **Dùng prompt để yêu cầu AI tự giữ bí mật** thay vì kiểm tra ở tool/retriever.
16. **Coi masked output là vô danh hoặc đã xóa**.
17. **Dùng encrypted storage làm lý do mở quyền rộng**.
18. **Không thu hồi role khi nhân viên đổi team/rời tổ chức**.
19. **Không có expiry và review cho quyền khẩn cấp**.
20. **Không tách người phê duyệt và người thực thi** với thao tác rủi ro cao.
21. **Policy cache stale không có cơ chế thu hồi**.
22. **Restore backup hồi sinh ACL/permission cũ**.
23. **Dữ liệu retention-only vẫn bị ETL/BI đọc như thường**.
24. **Không phân quyền log/audit** dù chúng chứa dữ liệu nhạy cảm.
25. **Test API chỉ xem status 200/403** mà không kiểm tra payload, người nhận và database role.
26. **Coi RLS là giải quyết toàn bộ** dù còn cột, purpose, owner bypass và session context.
27. **Không theo dõi quyền của vendor/subprocessor** sau thay đổi hợp đồng.
28. **Không có owner và policy version**, không giải thích được quyết định truy cập.
29. **Ghi raw payload vào denial logs**, tạo một bản sao dữ liệu nhạy cảm.
30. **Đo số lượng quyền đã cấp thay cho mức cần thiết theo nhiệm vụ**.

## 29. Bài tập thực hành: thiết kế RBAC theo dữ liệu cho hệ thống đặt lịch

**Bối cảnh:** Một nền tảng có Spring Boot, PostgreSQL, Redis, message broker, BI, object storage, log platform, vendor gửi thông báo và RAG chatbot. Các bảng giả định:

~~~text
appointments(
  appointment_id,
  tenant_id,
  customer_ref,
  appointment_time,
  status,
  contact_email,
  contact_phone,
  notes
)

support_tickets(
  ticket_id,
  tenant_id,
  assigned_team_id,
  appointment_ref,
  issue_category,
  status,
  free_text_description,
  attachment_ref
)

monthly_booking_aggregate(
  tenant_id,
  report_month,
  completed_count
)
~~~

Role gồm `CUSTOMER`, `SUPPORT_AGENT`, `SUPPORT_LEAD`, `REPORT_VIEWER`, `SECURITY_ANALYST`, `PLATFORM_OPERATOR`, `NOTIFICATION_WORKER`, `EXPORT_APPROVER`, `RETENTION_EXECUTOR`. Dữ liệu contact và free text thường cần mức bảo vệ cao hơn số đếm tổng hợp, tùy classification đã duyệt.

Nhóm vận hành phát hiện:

- Mọi người có `ROLE_SUPPORT` đều xem được ticket của tenant khác nếu biết ID.
- API summary trả email và notes dù UI chỉ hiện status.
- BI worker dùng DB account toàn quyền và copy raw table.
- Một nhân viên chuyển team vẫn xem được ticket cũ trong search.
- Một vendor nhận file export có field không nằm trong agreement.
- RAG retriever không lọc tenant trước khi gửi context đến model.
- Retention executor cũng có quyền tải raw hồ sơ.
- Sau restore, một số ACL cũ xuất hiện trở lại.

### Nhiệm vụ 1 — Phân loại và owner

Lập bảng asset/field, classification, purpose, data owner, nơi lưu và recipient; phân biệt role được phép xem metadata với role được đọc payload.

### Nhiệm vụ 2 — Role/permission matrix

Xác định ít nhất tám role cùng permission theo **resource, operation, record/tenant/field scope, purpose, recipient, time**. Không cấp `read_all` chỉ để dễ viết code.

### Nhiệm vụ 3 — RBAC và ABAC/ReBAC

Mô tả điều kiện để `SUPPORT_AGENT` đọc ticket: role, assignment, tenant, classification và purpose. Giải thích tại sao chỉ `hasRole('SUPPORT')` chưa đủ.

### Nhiệm vụ 4 — API/Spring Security

Thiết kế pseudocode hoặc Java cho `GET /support/tickets/{id}/summary`: `@PreAuthorize` cho authority, kiểm tra record scope tại service/repository, chỉ trả DTO tối thiểu và audit metadata.

### Nhiệm vụ 5 — SQL và RLS

Viết SQL projection chỉ trả `ticket_id`, `status`, `issue_category` theo tenant/assignment đã xác minh. Giải thích những điều RLS **không** tự giải quyết và những rủi ro với connection pool, DB owner và `BYPASSRLS`.

### Nhiệm vụ 6 — Masking và export

Tách quyền xem contact masked và quyền unmask theo case. Đề xuất workflow export có request/approval/execution, field allowlist, recipient và retention; không cho `REPORT_VIEWER` xuất raw table.

### Nhiệm vụ 7 — Dữ liệu dẫn xuất

Mô tả cách role, ACL, classification, purpose và retention áp cho event, BI, log, search, OCR, RAG chunks và vector index. Trình bày vì sao một field đã bị xóa trong UI vẫn có thể hiện ở downstream.

### Nhiệm vụ 8 — Vòng đời quyền

Thiết kế joiner–mover–leaver, JIT, break-glass và review định kỳ. Nêu cách invalidating token/session/policy cache và quyền vendor.

### Nhiệm vụ 9 — Retention và restore

Phân biệt role xử lý đang active và quyền đối với dữ liệu `RETENTION_ONLY`. Đưa ra kế hoạch tránh hồi sinh dữ liệu/quyền cũ sau backup restore, và bảo đảm executor không được bulk export.

### Nhiệm vụ 10 — Negative tests

Thiết kế ít nhất **15 test**, gồm cross-tenant, IDOR, field leak, mass assignment, unknown label, role conflict, unmask, raw export, DB RLS, token revoke, assignment change, policy cache, RAG prompt, vendor và restore.

### Nhiệm vụ 11 — Tình huống sự cố

Một support agent dùng quyền cũ để tải file chứa dữ liệu của tenant khác. Hãy viết runbook ngăn truy cập, bảo vệ bằng chứng, xác định phạm vi, xử lý token/link và dữ liệu đã nhận, đánh giá nghĩa vụ, regression test và cập nhật matrix.

### Nhiệm vụ 12 — KPI

Đề xuất chỉ số cho tỷ lệ endpoint có object/field auth, số quyền broad, thời gian revoke, số service account chia sẻ, độ bao phủ ACL/label ở index, và số vi phạm export theo purpose.

**Gợi ý hướng giải:** Bắt đầu từ nhiệm vụ, không bắt đầu từ `SELECT *`. RBAC quản lý **loại quyền**, nhưng tenant, assignment, field, purpose và người nhận phải được ràng buộc thêm. API và SQL phải giới hạn ở nguồn, không dựa vào frontend. Với search/RAG, authorization trước khi chunk đi vào prompt. Với dữ liệu retention-only, quyền đọc cho mục đích cũ đã hết phải bị thu hồi dù bản vật lý còn tồn vì nghĩa vụ khác.

## 30. Checklist nghiệm thu RBAC theo dữ liệu

- [ ] Mọi role có owner, trách nhiệm và permission được mô tả rõ.
- [ ] Mỗi data asset có owner, classification và purpose xác minh.
- [ ] Role assignment có phạm vi, người duyệt, hiệu lực và quy trình thu hồi.
- [ ] Không có implicit `admin = read all personal data` trong luồng thường ngày.
- [ ] Tách view, update, unmask, bulk export, approve và delete khi cần.
- [ ] API kiểm tra actor/role/tenant/record/field và purpose trước trả dữ liệu.
- [ ] Không tin role, tenant, nhãn hoặc purpose do client tự khai.
- [ ] DTO/repository trả projection tối thiểu; không serialize raw entity mặc định.
- [ ] DB roles và RLS/column access được kiểm tra bằng identity thực tế.
- [ ] Assignment và revocation có cơ chế hiệu lực trên cache, session và index.
- [ ] Phân quyền không phụ thuộc riêng vào visibility của UI.
- [ ] Event/ETL chỉ truyền fields và records cần theo consumer purpose.
- [ ] BI chỉ có aggregate scope phù hợp, raw export cần permission riêng.
- [ ] Object storage/file upload mặc định hạn chế quyền và link.
- [ ] Logs, metrics, audit có field allowlist, role và retention riêng.
- [ ] OCR/chunks/embeddings/RAG giữ source ACL và classification.
- [ ] Retriever và tool policy kiểm tra quyền trước model context.
- [ ] Service accounts được tách theo workload, không dùng credential chung quá quyền.
- [ ] Dữ liệu retention-only chỉ được truy cập theo nghĩa vụ và scope hiện hành.
- [ ] Các quyết định xóa/hold/restore được áp lại trước khi dữ liệu cũ phục vụ.
- [ ] Quyền khẩn cấp có lý do, thời hạn, audit và review.
- [ ] Có negative/integration tests ở API, DB, export, broker, log, RAG, vendor.
- [ ] Các thay đổi schema, role, purpose, label và recipient kích hoạt review.
- [ ] Audit chỉ lưu metadata tối thiểu, không nhân bản raw payload.
- [ ] KPI theo dõi quyền quá rộng, access drift, revoke delay và dữ liệu ngoài scope.

**Ghi nhớ:** *RBAC theo dữ liệu* là cách gắn **vai trò công việc với những thao tác cụ thể trên tài sản dữ liệu**, kết hợp giới hạn **tenant, bản ghi, field, nhãn phân loại, mục đích, recipient và thời gian** để tránh trao quyền nhiều hơn nhu cầu. **Role đúng chưa đủ nếu dữ liệu sai scope.** RBAC cần được kiểm chứng từ API, database, export, event, log đến AI/RAG, đồng thời quản lý cấp/thu hồi quyền, ngoại lệ và vòng đời dữ liệu. Giá trị của access control không nằm ở số lượng role được tạo, mà ở việc **người và workload chỉ xử lý dữ liệu thật sự cần và có thẩm quyền, tại đúng thời điểm và đúng ranh giới**.
