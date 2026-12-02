# Phân quyền theo vai trò

**Chương:** Truy cập và ủy quyền  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích và giảm thu thập đến minh bạch, thực hiện quyền, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

Một hệ thống học tập phục vụ người học cá nhân (B2C) và chương trình doanh nghiệp (B2B). Product yêu cầu quản trị viên doanh nghiệp xem báo cáo tiến độ học viên, đội Support hỗ trợ tài khoản, đội Finance xem giao dịch và đội Data đo tỷ lệ hoàn thành khóa. Kỹ thuật tạo bốn vai trò: `LEARNER`, `B2B_ADMIN`, `SUPPORT` và `ANALYST`. Để đơn giản, mỗi vai trò được quyền đọc bảng `learners` với các mức chức năng khác nhau.

Một ngày, quản trị viên doanh nghiệp A truy cập được lịch sử khóa tự mua của nhân viên; Support nhìn thấy điểm đánh giá AI không liên quan ticket; một analyst xuất toàn bộ email cùng các sự kiện học để tính tỷ lệ hoàn thành. Tất cả người truy cập đều có **vai trò hợp lệ**. Vậy hệ thống đã “phân quyền theo vai trò” đúng chưa?

**Chưa đủ.** Phân quyền theo vai trò — **Role-Based Access Control (RBAC)** — xác định một chủ thể có quyền thực hiện **hành động nào** dựa trên **vai trò được cấp hợp lệ**. Nhưng để bảo vệ dữ liệu cá nhân, RBAC phải được thiết kế cùng **least privilege, need-to-know, ranh giới mục đích, phân quyền theo bản ghi/tenant, giới hạn trường, kiểm soát export, thời hạn quyền và kiểm thử thực tế**. Có role đúng không có nghĩa được đọc mọi dữ liệu cùng loại.

> **Giới hạn pháp lý:** Vai trò kỹ thuật trong hệ thống không phải tư cách **controller/processor**, DPO hay căn cứ pháp luật. Một chính sách RBAC được thực thi đúng không tự làm cho việc thu, dùng, chia sẻ hay giữ dữ liệu trở thành hợp pháp. Nghĩa vụ về dữ liệu cá nhân, nhóm cần bảo vệ tăng cường, căn cứ xử lý, thông báo, quyền của chủ thể và PIA/DPIA phải được xác định theo hoạt động, vai trò tổ chức và pháp luật áp dụng. Các cấp quyền, thời hạn và tình huống LearnHub dưới đây là ví dụ học tập, không phải chuẩn bắt buộc.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả chính xác **người dùng, vai trò, quyền, tài nguyên, hành động, phiên làm việc và quan hệ gán quyền** trong RBAC.
2. Phân biệt **RBAC với ACL, ABAC, ReBAC**, và hiểu khi nào cần kết hợp chính sách thay vì tạo thêm vô hạn vai trò.
3. Thiết kế **role catalog và permission catalog** từ nhiệm vụ thực tế, không chỉ tên chức danh.
4. Thực thi **least privilege**, giới hạn nhiệm vụ (**need-to-know**), phân tách nhiệm vụ (**Separation of Duties — SoD**) và các ràng buộc quyền.
5. Nhận diện **role explosion**, kế thừa quyền không mong muốn, cấp quyền sai trong B2B/B2C và lỗi phân quyền API như BOLA/IDOR.
6. Xây chính sách đủ hẹp theo **tenant, chương trình, bản ghi, trường, action, mục đích và thời gian**.
7. Thiết kế vòng đời quyền **cấp → phê duyệt → sử dụng → rà soát → thu hồi**, gồm JIT và truy cập khẩn cấp.
8. Viết được **data/permission contract, giả mã kiểm tra ủy quyền, ma trận test và checklist phát hành** phù hợp Privacy by Design.

## 2. RBAC là gì?

RBAC quản lý quyền bằng cách **gán quyền cho vai trò**, rồi **gán vai trò cho chủ thể**. Chủ thể không nhất thiết là con người: có thể là nhân viên, người học, tài khoản dịch vụ hoặc thành phần máy được xác thực.

Thay vì cấp trực tiếp từng quyền cho mỗi nhân viên, ta định nghĩa:

- Vai trò `SUPPORT_AGENT` có quyền `ticket.read_summary` và `enrollment.read_status`.
- Nhân viên A được gán vai trò `SUPPORT_AGENT` theo công việc.
- Khi A thực hiện thao tác, hệ thống kiểm tra role có chứa **quyền cần thiết** hay không.

Tuy nhiên, trong hệ thống nhiều khách hàng, còn phải kiểm tra: **A có được phân công ticket này không? Bản ghi có thuộc đúng chương trình hoặc người yêu cầu không? Trường trả về có thật cần cho công việc không?**

### Mô hình khái niệm

~~~mermaid
flowchart LR
    U["Chủ thể / Users"] --> UA["Gán vai trò / User-Role Assignment"]
    UA --> R["Vai trò / Roles"]
    R --> PA["Gán quyền / Role-Permission Assignment"]
    PA --> P["Quyền / Permissions"]
    P --> A["Hành động / Action"]
    P --> O["Tài nguyên / Object"]
    U --> S["Phiên làm việc / Session"]
    S --> AR["Vai trò đang kích hoạt"]
    AR --> R
    O --> C["Ràng buộc tenant, bản ghi, mục đích, thời hạn"]
    C --> X["Quyết định truy cập có kiểm chứng"]
    A --> X
~~~

Trong các mô hình RBAC thông dụng, **user-role assignment**, **permission-role assignment** và **session/active roles** là các khái niệm nền tảng. Các ràng buộc và hierarchy có thể bổ sung. Không phải hệ thống nào cũng phải triển khai đúng một thư viện hay một biểu diễn dữ liệu; quan trọng là **quyết định có nhất quán, kiểm chứng và không vượt phạm vi**.

## 3. Sáu khái niệm cần nắm trước khi thiết kế

| Khái niệm | Nghĩa | Ví dụ LearnHub | Câu hỏi phải làm rõ |
|---|---|---|---|
| **User/Subject** | Chủ thể yêu cầu truy cập, có thể là người hoặc service. | Nhân viên Support, admin doanh nghiệp, service gửi nhắc học. | Danh tính có được xác thực và còn hiệu lực không? |
| **Role** | Tập quyền tương ứng nhiệm vụ. | `SUPPORT_AGENT`, `COURSE_INSTRUCTOR`, `BILLING_VIEWER`. | Ai cấp, cho nhiệm vụ nào, thuộc phạm vi nào? |
| **Permission** | Quyền thực hiện action trên resource. | `enrollment.read_status`, `report.export_assigned`. | Quyền có quá thô, bao gồm trường/bản ghi dư không? |
| **Object/Resource** | Tài nguyên được bảo vệ. | Ticket, học viên, chương trình, giao dịch, file export. | Bản ghi thuộc ai, tenant nào, phân loại gì? |
| **Session/Active role** | Phiên với các vai trò được kích hoạt cho tác vụ. | Support kích hoạt vai trò xử lý ticket. | Có cần tất cả role cùng lúc; role nhạy cảm có hết hạn không? |
| **Constraint** | Ràng buộc ngăn gán/kích hoạt/quyền sai. | Không tự phê duyệt quyền của chính mình; không xem tenant khác. | Ai quản trị, kiểm tra và thu hồi ràng buộc? |

### Permission không phải một nhãn tùy ý

Tên quyền `CAN_VIEW_DATA` quá rộng để thể hiện nhu cầu. Thường rõ hơn khi đặt theo **hành động và đối tượng**: `learner.read_self_profile`, `ticket.read_assigned_summary`, `program_report.read_completion`, `program_report.export_approved_fields`.

Tuy vậy, tên quyền dài và cụ thể **chưa bảo đảm an toàn** nếu backend không áp dụng scope. `ticket.read_assigned_summary` phải thật sự kiểm tra **ticket được gán** và **trường summary**.

## 4. Xác thực khác với ủy quyền

**Authentication (xác thực)** trả lời “Ai đang thực hiện yêu cầu?”.  
**Authorization (ủy quyền/phân quyền)** trả lời “Chủ thể đó có được thực hiện thao tác này trên tài nguyên cụ thể, trong bối cảnh này không?”.

| Kiểm tra | Ví dụ | Không được suy ra |
|---|---|---|
| Người dùng đăng nhập thành công. | Session hợp lệ. | Người dùng được xem mọi hồ sơ. |
| Tài khoản thuộc doanh nghiệp A. | Membership được xác minh. | Xem mọi khóa B2C hoặc mọi nhân viên của A. |
| Có role `SUPPORT_AGENT`. | Được dùng chức năng hỗ trợ theo nhiệm vụ. | Đọc mọi ticket hoặc sửa điểm thi. |
| MFA đã xác minh. | Tăng mức tin cậy danh tính. | Có căn cứ dùng dữ liệu cho mục đích mới. |
| Token có claim `role=ADMIN`. | Claim cần được kiểm tra tính tin cậy và phạm vi. | Quyền còn hiệu lực sau khi nhân viên bị thu hồi hoặc chuyển tenant. |

**Một token hợp lệ nhưng quyền đã bị thu hồi** vẫn có thể gây rủi ro nếu hệ thống dùng quyền cũ quá lâu. Cần thiết kế thời gian token, kiểm tra trạng thái quyền, session revocation và đánh đổi vận hành tương xứng rủi ro.

## 5. Least privilege: quyền tối thiểu cần thiết

RBAC không tự bảo đảm **least privilege**. Có thể định nghĩa một role `EVERY_EMPLOYEE` đọc mọi bảng; hệ thống vẫn là RBAC nhưng quyền rất rộng.

**Least privilege** giới hạn hành động mà người/dịch vụ được phép làm. **Need-to-know** giới hạn dữ liệu được tiếp cận theo nhiệm vụ. Cả hai phải được phối hợp:

| Nhiệm vụ | Quyền tối thiểu | Dữ liệu tối thiểu | Quyền không nên mặc định |
|---|---|---|---|
| Khôi phục quyền truy cập khóa. | `enrollment.read_status`. | Trạng thái ghi danh, mã lỗi thuộc khóa liên quan. | Xuất toàn bộ hồ sơ, xem câu trả lời, đọc ticket khác. |
| Đối soát giao dịch. | `payment.read_transaction_status`. | Giao dịch liên quan và trạng thái. | Xem điểm học, log học viên hoặc dữ liệu AI. |
| Tính tỷ lệ hoàn thành. | `report.read_aggregated_completion`. | Tổng hợp theo chương trình/kỳ đủ mục đích. | Xem bảng ánh xạ danh tính nếu không cần. |
| Điều tra bất thường đăng nhập. | Quyền log theo sự cố. | Mốc thời gian, tín hiệu an toàn và bản ghi liên quan. | Dùng log để đánh giá năng suất hoặc marketing. |
| Quản lý lớp học. | `course.manage_assigned`. | Khóa và học viên thuộc lớp có quyền. | Chỉnh quyền hệ thống hoặc xem dữ liệu doanh nghiệp khác. |

**Một role “chỉ đọc” có thể vẫn rất nguy hiểm** nếu nó cho phép đọc hàng triệu hồ sơ, trường nhạy cảm hoặc tạo bản xuất không thể thu hồi.

## 6. Nhu cầu xử lý phải gắn với mục đích

Trong bảo vệ quyền riêng tư, RBAC là **cổng truy cập kỹ thuật**, không phải toàn bộ quyết định xử lý dữ liệu.

Ví dụ cùng một bảng email có thể phục vụ:
- Đăng nhập và khôi phục tài khoản.
- Thông báo liên quan hoạt động dịch vụ.
- Gửi bản tin tiếp thị tùy chọn theo điều kiện phù hợp.
- Xuất cho khách hàng doanh nghiệp trong phạm vi được đánh giá.

Các mục đích này có thể có **điều kiện pháp lý, người nhận và trạng thái lựa chọn khác nhau**. Không nên định nghĩa role `EMAIL_READER` rồi coi người có role được dùng danh sách email cho tất cả.

### Hai cổng quyết định

1. **Processing gate:** mục đích, căn cứ, điều kiện xử lý và người nhận đã được xác định theo luật/quan hệ liên quan?
2. **Authorization gate:** chủ thể, role, action, tenant, bản ghi, trường và ngữ cảnh có nằm trong phạm vi truy cập không?

Cả hai cần được đáp ứng khi áp dụng; việc có một metadata `purpose_id` không chứng minh processing gate đã được đánh giá.

## 7. Thiết kế role bắt đầu từ nhiệm vụ, không từ sơ đồ tổ chức

Một sai lầm là dùng duy nhất chức danh nhân sự: `ENGINEER`, `MANAGER`, `HR`, `ADMIN`. Mỗi chức danh có thể thực hiện nhiều nhiệm vụ, mức truy cập khác nhau theo dự án.

### Quy trình role engineering

1. **Liệt kê use cases thực:** hỗ trợ truy cập khóa, duyệt nội dung, xuất báo cáo đào tạo, đối soát thanh toán, điều tra lỗi.
2. **Xác định actor và người bị ảnh hưởng:** học viên, khách hàng doanh nghiệp, nhân viên, nhà cung cấp.
3. **Liệt kê actions:** read, create, update, delete, approve, export, share, manage roles.
4. **Tách resource types và field groups:** hồ sơ, tiến độ, điểm bài thi, ticket, giao dịch, log, AI output.
5. **Xác định scope:** tenant, chương trình, bản ghi, người sở hữu, nhiệm vụ, thời gian.
6. **Nhóm quyền theo nhiệm vụ thật sự ổn định**, tránh role “god mode”.
7. **Kiểm tra xung đột nhiệm vụ**, khả năng tự cấp quyền/tự phê duyệt và quyền đặc biệt.
8. **Chỉ định Owner, approver, thời hạn/review trigger** cho từng role/permission.
9. **Viết test và quan sát hành vi thực**, sửa role khi thiếu/quá rộng.
10. **Rà soát định kỳ và khi thay đổi sản phẩm**, không giữ catalog bất biến.

### Ví dụ role catalog sơ bộ

| Role | Nhiệm vụ | Quyền đề xuất | Điều kiện đi kèm |
|---|---|---|---|
| `LEARNER` | Học và quản lý thông tin của mình. | Xem/chỉnh các trường bản thân được phép; truy cập khóa có quyền. | Subject tự thân, quyền khóa, điều kiện hoạt động. |
| `COURSE_INSTRUCTOR` | Quản lý lớp được giao. | Đọc tiến độ lớp và chấm nội dung theo nhiệm vụ. | Chỉ chương trình/lớp và trường cần thiết. |
| `B2B_PROGRAM_ADMIN` | Theo dõi chương trình doanh nghiệp. | Báo cáo tiến độ đã được đánh giá. | Tenant + program + allowlist; export tách quyền. |
| `SUPPORT_AGENT` | Giải quyết ticket được giao. | Đọc summary/trạng thái; chuyển cấp. | Ticket đang hoạt động, trường theo loại yêu cầu. |
| `BILLING_SPECIALIST` | Đối soát/hoàn tiền. | Xem trạng thái giao dịch được phân công. | Không tự mở lịch học, điểm AI. |
| `DATA_ANALYST` | Phân tích theo mục đích. | Truy cập tập tổng hợp/đã được duyệt. | Purpose, dữ liệu nguồn và hạn sử dụng rõ. |
| `PRIVACY_REQUEST_OPERATOR` | Xử lý yêu cầu quyền của chủ thể. | Truy xuất/điều phối dữ liệu liên quan. | Case scope, xác minh phù hợp, audit và quyền tạm. |
| `SECURITY_RESPONDER` | Điều tra/khôi phục sự cố. | Log và quyền phản ứng theo vụ việc. | Incident scope, JIT/break-glass và hậu kiểm. |
| `ROLE_ADMIN` | Quản lý gán vai trò. | Gán/thu hồi một số role theo phạm vi. | Không tự duyệt quyền nhạy cảm của chính mình. |

**Role chỉ là điểm khởi đầu.** Không mặc định `DATA_ANALYST` được xem mọi dữ liệu raw, hay `ROLE_ADMIN` được đọc nội dung tài khoản học viên.

## 8. Permission granularity: quyền quá thô gây rò rỉ

Ví dụ role có permission `learner.read`. Endpoint `GET /learners/{id}` trả một đối tượng gồm email, số điện thoại, điểm học, ticket, lịch sử thanh toán và điểm AI. Support chỉ cần kiểm tra trạng thái đăng ký nhưng nhận toàn bộ object.

### Phân tách hợp lý

- `learner.read_account_status` — trạng thái tài khoản.
- `enrollment.read_assigned_status` — trạng thái theo khóa đã được phân công và scope.
- `assessment.read_result` — kết quả đánh giá theo chức năng đã xem xét.
- `ticket.read_assigned_summary` — phần ticket có liên quan.
- `billing.read_transaction_status` — giao dịch thuộc quy trình thanh toán.
- `analytics.read_aggregated` — số liệu tổng hợp.
- `export.create_program_report` — quyền tạo bản xuất, có điều kiện riêng.

Tách permission không có nghĩa tạo một permission cho từng ký tự. Chọn **mức chi tiết hỗ trợ nhiệm vụ, phân quyền, test và quản trị**; trường hợp quá biến thiên có thể dùng thuộc tính thay vì tạo vô số role.

### Phân biệt các action

| Action | Tác hại đặc thù cần xét |
|---|---|
| `READ` | Tiết lộ thông tin riêng tư, suy luận hoặc dùng ngoài mục đích. |
| `UPDATE` | Làm sai hồ sơ, điểm học hoặc dữ liệu người khác. |
| `DELETE` | Mất dữ liệu hợp lệ, ảnh hưởng quyền và nghĩa vụ lưu. |
| `EXPORT` | Tạo bản sao ngoài phạm vi truy cập/retention của ứng dụng. |
| `SHARE` | Thay đổi người nhận, có thể cần review riêng. |
| `APPROVE` | Tạo điều kiện cho truy cập hoặc quyết định ảnh hưởng người khác. |
| `MANAGE_ROLES` | Có thể mở rộng quyền của bản thân/người khác, cần kiểm soát xung đột. |

## 9. Phân quyền theo bản ghi, tenant và chương trình

Một vai trò `B2B_PROGRAM_ADMIN` là **loại quyền**; không tự quyết định **admin này quản lý chương trình nào**.

### Mô hình điển hình

- Người A thuộc doanh nghiệp **Tenant A**, được ủy quyền quản lý **Program P1**.
- Người B thuộc doanh nghiệp **Tenant B**, được ủy quyền quản lý **Program P2**.
- Học viên H có khóa được doanh nghiệp A phân công và khóa cá nhân tự mua.
- Báo cáo của admin A chỉ được dùng **bản ghi thuộc P1/Tenant A** theo điều kiện xử lý đã được đánh giá.

~~~mermaid
flowchart TD
    A["Authenticated B2B admin"] --> B{"Có role B2B_PROGRAM_ADMIN?"}
    B -->|"Không"| DENY["Từ chối"]
    B -->|"Có"| C["Lấy tenant/program scope từ nguồn đáng tin"]
    C --> D{"Request thuộc scope đã ủy quyền?"}
    D -->|"Không"| DENY
    D -->|"Có"| E["Lọc bản ghi theo program/tenant tại backend"]
    E --> F["Áp allowlist trường theo mục đích báo cáo"]
    F --> G{"Action là export?"}
    G -->|"Có"| H["Kiểm tra permission + nghĩa vụ export riêng"]
    G -->|"Không"| I["Trả kết quả tối thiểu"]
    H --> I
~~~

**Kiểm soát scope phải được thực thi trên backend và trong query/authorization**, không chỉ dựa vào client ẩn menu. Một URL có `tenant_id=A` do client gửi không chứng minh quyền với Tenant A.

## 10. Field-level authorization và response allowlist

Dữ liệu cá nhân có thể thuộc nhiều mức bảo vệ ngay trong cùng một bản ghi. Người được xem tên khóa không nhất thiết có quyền xem nội dung ticket hoặc giấy tờ xác minh.

| Field group | Ví dụ | Nhóm có thể cần khi hoạt động phù hợp |
|---|---|---|
| Public course content. | Tên, mô tả khóa đã được công bố. | Người học/khách truy cập theo phạm vi công bố. |
| Account status. | Trạng thái tài khoản, quyền vào khóa. | Chính người học, Support theo ticket. |
| Assigned learning progress. | Khóa được phân công, trạng thái hoàn thành. | Người học, giảng viên và B2B admin theo chương trình có quyền. |
| Assessment details. | Câu trả lời, điểm chi tiết. | Các vai trò đánh giá được giao, khi cần và được phép. |
| Billing data. | Thông tin giao dịch và trạng thái thanh toán. | Billing/Finance theo nghiệp vụ. |
| Sensitive support text. | Nội dung yêu cầu, tệp đính kèm riêng tư. | Support theo case, đầu mối chuyên trách phù hợp. |
| Authentication/security data. | Token, log an toàn, cảnh báo. | Dịch vụ/nhân sự an toàn theo chức năng; token bí mật không trả ra tùy ý. |
| AI-derived profile. | Điểm nguy cơ bỏ khóa, nhãn suy luận. | Chỉ hoạt động/bên nhận đã đánh giá, không tự chuyển sang HR. |

**Không serialize full entity rồi giấu cột ở giao diện.** API nên dùng DTO/allowlist theo nhiệm vụ và kiểm tra authorization trước khi lấy dữ liệu hoặc trả kết quả.

## 11. Role hierarchy: kế thừa quyền phải có chủ đích

Một số mô hình RBAC hỗ trợ **hierarchy**: vai trò cấp cao có thể kế thừa quyền của vai trò khác. Ví dụ `LEARNING_MANAGER` kế thừa các quyền quản lý khóa của `COURSE_INSTRUCTOR`.

Điểm tốt: giảm trùng lặp cấu hình. Điểm nguy hiểm: một role “cấp trên” **vô tình kế thừa quyền nhạy cảm** không cần cho nhiệm vụ.

| Cấu hình | Rủi ro | Hướng thiết kế |
|---|---|---|
| `ADMIN` kế thừa tất cả role nghiệp vụ. | Quyền đọc tài khoản, điểm, thanh toán, log và dữ liệu nhạy cảm cùng lúc. | Tách role quản trị hệ thống với quyền xem nội dung. |
| `B2B_MANAGER` kế thừa `B2C_SUPPORT`. | Trộn phạm vi doanh nghiệp và hồ sơ cá nhân. | Không cho kế thừa xuyên mục đích/tenant khi không cần. |
| `SECURITY_RESPONDER` kế thừa `DATA_ANALYST`. | Dùng log sự cố để phân tích hành vi ngoài mục đích. | Role riêng; JIT cho quyền ngoại lệ. |
| Role quản lý team kế thừa quyền của mọi thành viên. | Người quản lý xem dữ liệu ngoài phạm vi nhiệm vụ của họ. | Quyền quản lý nhân sự khác quyền đọc tất cả hồ sơ. |

**Không giả định chức danh càng cao thì được biết tất cả.** Hierarchy phải được xem như **cơ chế kế thừa kỹ thuật**, có Owner, kiểm thử và giới hạn bối cảnh.

## 12. Separation of Duties (SoD): phân tách nhiệm vụ xung đột

**Separation of Duties** ngăn một người hoặc một phiên vừa tạo yêu cầu vừa tự phê duyệt và thực thi những thao tác nhạy cảm mà không có kiểm soát độc lập.

### Hai dạng minh họa

- **Static SoD:** hai role xung đột **không được cùng gán cho một chủ thể** trong bối cảnh áp dụng. Ví dụ người có `PAYMENT_REQUESTER` không đồng thời sở hữu `PAYMENT_APPROVER` cho cùng quy trình nếu chính sách yêu cầu tách.
- **Dynamic SoD:** một chủ thể có thể có nhiều role nhưng **không được đồng thời kích hoạt hoặc thực hiện hai bước xung đột trong cùng giao dịch/phiên**. Ví dụ người được phép xử lý nhiều vai trò nhưng không thể tự phê duyệt giao dịch do mình tạo.

| Quy trình | Xung đột cần ngăn |
|---|---|
| Cấp quyền dữ liệu nhạy cảm. | Một cá nhân tự yêu cầu, tự phê duyệt và tự cấp quyền khi quy trình yêu cầu độc lập. |
| Thanh toán/hoàn tiền. | Một người tạo và phê duyệt hoàn tiền của chính yêu cầu mình. |
| Thay đổi policy. | Người viết chính sách có thể tự bỏ mọi ràng buộc truy cập mà không review. |
| Khôi phục sau sự cố. | Một người có thể chỉnh hồ sơ audit để che thao tác của mình. |
| Truy xuất dữ liệu theo yêu cầu quyền. | Người xử lý không được tùy tiện trả dữ liệu người thứ ba ngoài phạm vi. |

**SoD không có nghĩa mọi thao tác cần hai người duyệt.** Mức phân tách phụ thuộc hậu quả, hệ thống, quy định và hiệu quả vận hành. SoD quá cứng có thể làm chậm xử lý sự cố hoặc quyền chủ thể; cần cơ chế khẩn cấp có kiểm soát.

## 13. Role explosion và cách khắc phục

Nếu cứ tạo role cho mọi tổ hợp **chức danh × tenant × chương trình × trường × khu vực × mục đích**, số role tăng quá nhanh: khó hiểu, khó review và dễ gán nhầm.

Ví dụ:
- `B2B_ADMIN_A_PROGRAM1`
- `B2B_ADMIN_A_PROGRAM2`
- `B2B_ADMIN_B_PROGRAM1`
- `SUPPORT_TENANT_A_TICKET_204`
- `SUPPORT_TENANT_A_TICKET_205`

### Hướng thiết kế ổn định hơn

Giữ role ở mức **nhiệm vụ/hành động**; áp **thuộc tính và quan hệ** để giới hạn phạm vi:

> `role=B2B_PROGRAM_ADMIN` + `tenant=A` + `authorized_programs=[P1,P2]` + `action=report.read_completion` + `data_fields=approved_allowlist`.

**Không thay permission checks bằng convention đặt tên role**; phải có nguồn đáng tin cho thuộc tính, chính sách giải quyết xung đột và test.

### Khi nào vai trò chi tiết vẫn hợp lý?

Một vai trò chuyên biệt như `IDENTITY_VERIFICATION_OPERATOR` có thể có ý nghĩa nếu nhiệm vụ ổn định, rủi ro cao và kiểm soát riêng. Nhưng role cho từng ticket hay từng bản ghi thường không dễ quản trị bằng catalog tĩnh; khi đó cần **scope hoặc relationship**.

## 14. Kết hợp RBAC với ABAC và ReBAC

RBAC trả lời **tập hành động theo vai trò**. Nhiều hệ thống còn cần:

- **ABAC (Attribute-Based Access Control):** xét thuộc tính của actor, resource, action, environment — ví dụ tenant, cấp phân loại, tình trạng quyền, purpose hoặc thời điểm.
- **ReBAC (Relationship-Based Access Control):** xét quan hệ giữa actor và resource — ví dụ được phân công ticket, được ủy quyền chương trình, là chủ sở hữu tài liệu.
- **ACL (Access Control List):** danh sách actor/group có quyền đối với một resource cụ thể — phù hợp một số tình huống chia sẻ tài liệu.

| Yêu cầu | RBAC đơn thuần | Kết hợp thực hành |
|---|---|---|
| Support chỉ xem ticket mình phụ trách. | `SUPPORT_AGENT` cho phép xem ticket nói chung. | Role + quan hệ `assigned_agent` + trạng thái ticket. |
| B2B admin chỉ xem chương trình được ủy quyền. | `B2B_PROGRAM_ADMIN` cho quyền báo cáo. | Role + tenant/program authorization + lọc row. |
| Analyst xem bảng tổng hợp không định danh. | `DATA_ANALYST` được quyền chạy báo cáo. | Role + approved dataset/purpose + giới hạn trường. |
| Kỹ sư chỉ được xem log trong sự cố. | `INCIDENT_RESPONDER` cho chức năng an toàn. | Role + incident scope + JIT/expiry + audit. |
| Một người chia sẻ tài liệu riêng. | Role `USER` có thể chia sẻ. | ACL/ReBAC trên tài liệu + chính sách privacy và quyền tổ chức. |

**Không có một phương pháp duy nhất cho mọi hệ thống.** Độ phức tạp của mô hình phân quyền phải tương xứng với nhu cầu, rủi ro và khả năng kiểm chứng. Mô hình hỗn hợp có thể mạnh hơn nhưng cũng dễ cấu hình sai; cần test cả ranh giới nghiệp vụ.

## 15. Quyền theo phiên: kích hoạt đúng role khi cần

Một nhân viên có thể được gán nhiều role do kiêm nhiệm nhưng không cần dùng tất cả cùng lúc.

### Ví dụ

Nhân viên E vừa có vai trò `DATA_ANALYST` phục vụ báo cáo, vừa tham gia trực sự cố với vai trò `SECURITY_RESPONDER`. Một thiết kế có thể yêu cầu E **kích hoạt quyền trực sự cố** cho incident xác định, thay vì mọi truy vấn BI mặc định có cả quyền an toàn.

Lợi ích:
- Giảm tác động khi tài khoản bị chiếm quyền.
- Tránh dùng nhầm quyền khi thao tác thường ngày.
- Tạo dấu vết **mục đích/ca trực** phù hợp.
- Kết hợp JIT và SoD khi có rủi ro.

**Cần phân biệt**: chỉ đổi role trong giao diện không đủ nếu token/API/session vẫn dùng toàn bộ quyền cũ; phải xem nơi quyết định ủy quyền thực sự và đồng bộ thay đổi.

## 16. Vòng đời cấp quyền: Joiner, Mover, Leaver

Role được gán có thể đúng hôm nay và không còn phù hợp sau khi nhân viên đổi việc hoặc dự án.

~~~mermaid
flowchart TD
    A["Joiner: định danh + vai trò nhiệm vụ"] --> B["Yêu cầu quyền với scope/Owner"]
    B --> C["Phê duyệt theo thẩm quyền và SoD"]
    C --> D["Gán role + điều kiện + thời hạn"]
    D --> E["Sử dụng có kiểm soát, audit tối thiểu"]
    E --> F{"Thay đổi nhiệm vụ hoặc rủi ro?"}
    F -->|"Không"| G["Rà soát quyền định kỳ"]
    G --> E
    F -->|"Mover"| H["Thu hồi quyền cũ, cấp quyền mới"]
    H --> C
    F -->|"Leaver hoặc kết thúc nhu cầu"| I["Thu hồi role, token, session, delegated access"]
    I --> J["Xác minh hệ thống/BI/vendor đã phản ánh quyền"]
~~~

### Các tình huống cần review

- Nhân viên chuyển từ Billing sang Support nhưng vẫn giữ quyền export giao dịch.
- Quản trị viên B2B đổi chương trình hoặc rời doanh nghiệp.
- Kỹ sư kết thúc dự án nhưng service token thử nghiệm còn quyền production.
- DPO/Privacy request operator tạm xử lý một vụ việc rồi giữ quyền đọc dữ liệu ngoài vụ việc.
- Nhân viên bị đình chỉ quyền nhưng cache hoặc token dài hạn vẫn có thể gọi API.

**Không chỉ xóa role khỏi màn hình IAM**: phải kiểm tra token, nhóm lồng nhau, quyền cấp trực tiếp, phiên, dữ liệu đã export và dịch vụ phụ nếu liên quan.

## 17. Access request và phê duyệt có trách nhiệm

Một quy trình cấp role không nên chỉ có nút “manager approve”. Quyền với dữ liệu cá nhân cần **mục đích, phạm vi, thời hạn và thẩm quyền**.

| Trường trong yêu cầu | Tại sao cần? |
|---|---|
| `requester` | Xác định người/tài khoản yêu cầu. |
| `business_task` | Nhiệm vụ và giá trị thật sự. |
| `role_and_permissions` | Vai trò/hành động cụ thể, tránh “admin access”. |
| `resource_scope` | Tenant, chương trình, bản ghi/nhóm dữ liệu. |
| `data_categories` | Mức nhận diện/nhạy cảm và rủi ro. |
| `purpose_or_case_ref` | Liên kết với mục đích/ticket/incident được xác minh. |
| `duration_and_expiry` | Quyền cần trong bao lâu, trigger thu hồi. |
| `approver_and_data_owner` | Ai có thẩm quyền xem nhu cầu và điều kiện. |
| `privacy_security_review` | Cần review thêm không khi mục đích/người nhận mới. |
| `audit_and_recertification` | Cách giám sát và rà soát sau cấp. |

**Một phê duyệt quyền không tự thay thế đánh giá căn cứ xử lý.** Nếu dữ liệu chưa được phép dùng cho mục đích này, không thể “chữa” bằng chữ ký của quản lý và gán role.

## 18. Just-in-time (JIT): quyền chỉ tồn tại khi cần

**Just-in-time access** cấp quyền nhạy cảm trong thời gian có nhiệm vụ, thay vì mở quyền thường trực. Trong một vụ việc hỗ trợ hoặc sự cố, nhu cầu có thể được chứng minh bằng ticket/incident và sự phê duyệt hợp lệ.

### Luồng JIT minh họa

1. Actor xác thực, khai nhiệm vụ, tài nguyên và lý do.
2. Nguồn thẩm quyền xác minh người đó đang được giao nhiệm vụ và mục đích có điều kiện phù hợp.
3. Data Owner/Security hoặc quy trình được ủy quyền đánh giá rủi ro, giới hạn phạm vi và xung đột.
4. Hệ thống cấp **vai trò/hành động tạm** gắn tenant, ticket, thời hạn và điều kiện khác.
5. Actor dùng quyền trong môi trường được kiểm soát; các thao tác nhạy cảm được ghi nhận ở mức đủ.
6. Khi hết thời gian, ticket đóng hoặc nhiệm vụ kết thúc, quyền được thu hồi và hậu kiểm.
7. Kiểm tra session/token/cache để quyền cũ không tiếp tục được dùng ngoài giới hạn.

### Một ví dụ

Một kỹ sư hỗ trợ xử lý sự cố khóa học cần xem **mã lỗi và trạng thái một khóa của một học viên trong 20 phút**, không cần quyền đọc tất cả bản ghi trong một ngày. Có thể dùng JIT theo resource scope và kết thúc sớm khi vụ việc được giải quyết.

**Thời gian 20 phút chỉ là minh họa**, không phải yêu cầu chung. Quyết định phải tính đến tính khả dụng và nhu cầu thực, đồng thời kiểm tra những đường thực thi ngoài IAM (ví dụ BI, công cụ hỗ trợ).

## 19. Break-glass: quyền khẩn cấp có ranh giới

**Break-glass** là luồng truy cập tăng quyền được chuẩn bị cho tình huống khẩn cấp khi kiểm soát thông thường có thể cản trở việc bảo vệ hệ thống hoặc con người. Nó không phải role `SUPER_ADMIN` luôn bật cho mọi nhân viên.

| Biện pháp | Ví dụ kiểm soát |
|---|---|
| Điều kiện kích hoạt | Chỉ sự cố được xác định, có incident reference. |
| Chủ thể | Danh tính đáng tin, xác thực phù hợp, giới hạn người có thể kích hoạt. |
| Quyền được cấp | Phần hệ thống/bản ghi cần cho xử lý, tránh đọc hồ sơ ngoài phạm vi. |
| Thời gian | Quyền có TTL/điều kiện chấm dứt, không giữ vĩnh viễn. |
| Chức năng ghi nhận | Ghi actor, lý do, hành động, đối tượng, kết quả, không nhân bản payload riêng tư. |
| Thông báo | Báo đầu mối Security/Owner và hậu kiểm theo quy trình. |
| Thủ tục dự phòng | Có hướng xử lý khi hệ thống IAM bị sự cố, vẫn phải bảo vệ bằng chứng. |
| Sau sự cố | Rà soát hợp lệ của việc dùng quyền, thu hồi và xử lý bản export tạm. |

**Tình huống khẩn cấp không mặc nhiên cho phép dùng dữ liệu cho mục đích không liên quan**. Nếu việc xử lý xung đột điều kiện pháp lý bắt buộc, phải chuyển đầu mối có thẩm quyền và cân nhắc phương án ít xâm phạm hơn.

## 20. Service accounts, API keys và workload identities

RBAC không chỉ áp dụng cho nhân viên. Một job, API service, notebook hoặc hệ thống tích hợp cũng có thể có **principal**, role và permission riêng.

### Những anti-pattern dễ thấy

- Mọi microservice cùng dùng một service account có `db_admin`.
- Analytics job có quyền đọc hồ sơ tài khoản, ticket, token và điểm thi để tính một KPI tổng hợp.
- Export worker dùng token không hết hạn và có quyền xuyên tenant.
- Một API key của vendor dùng chung giữa môi trường staging và production.
- Service token chứa quyền rộng nhưng không có Owner hoặc review khi nhóm thay đổi.

### Hướng quản trị

1. Gán **danh tính riêng theo workload và môi trường**, tránh thông tin đăng nhập chung.
2. Thiết kế **permission theo action và dataset** cần cho công việc.
3. Dùng credential ngắn hạn/được quản lý an toàn khi phù hợp; xoay vòng và thu hồi.
4. Tách **service-to-service authorization** với quyền của người dùng; khi hoạt động thay mặt người dùng, phải giữ/kiểm tra phạm vi được ủy quyền.
5. Chặn hành vi **confused deputy**: một dịch vụ có quyền mạnh không được thực hiện yêu cầu ngoài scope chỉ do client cung cấp ID.
6. Theo dõi **owner, mục đích, dữ liệu được truy cập, thời hạn và consumer** trong inventory.
7. Kiểm thử quyền khi service chuyển môi trường, thêm event hoặc tích hợp vendor.
8. Không ghi token/secret vào request log hoặc tài liệu dùng chung.

**Token dịch vụ đúng chữ ký không chứng minh request thay mặt người dùng là hợp lệ**; phải xác minh actor/người được đại diện, tenant và quyền trên resource theo bối cảnh.

## 21. API authorization: RBAC phải đi tới từng request

Giao diện ẩn nút “Export” khi người dùng thiếu role có thể cải thiện UX, nhưng **không bảo vệ API khỏi request trực tiếp**.

Một quyết định ở backend nên dựa trên:
- Danh tính và nguồn role đáng tin.
- Action cụ thể.
- Resource thực được yêu cầu, không chỉ loại resource.
- Quan hệ tenant/program/ownership/task với actor.
- Giới hạn field/response, loại dữ liệu và mục đích.
- Thời hạn, policy version, tình trạng quyền và trạng thái resource.
- Trường hợp cần review/hạn chế bổ sung.

### Lỗi BOLA/IDOR

Một học viên gửi:

~~~text
GET /api/learners/1001/progress
~~~

rồi sửa `1001` thành `1002`. Nếu API chỉ kiểm tra role `LEARNER` mà không kiểm tra **người học sở hữu bản ghi** thì có thể lộ dữ liệu. Đây là ví dụ về lỗi ủy quyền cấp đối tượng, thường được mô tả là **Broken Object Level Authorization (BOLA)** hoặc dạng **Insecure Direct Object Reference (IDOR)**.

### Lỗi chức năng

Một admin B2B có quyền `report.read` nhưng gọi:

~~~text
POST /api/reports/export-all
~~~

Nếu hệ thống chỉ kiểm tra `role=B2B_ADMIN` mà không phân biệt **read vs export**, có thể tạo file dữ liệu toàn tổ chức. Quyền chức năng và quyền trên đối tượng đều cần được thiết kế, kiểm tra.

### Lỗi cấp thuộc tính

Một endpoint trả đúng bản ghi nhưng cả `support_message` và `identity_document` dù admin chỉ cần `completion_state`. Cần **field-level filtering**, schema cho từng use case và test response, không chỉ row-level authorization.

## 22. Thứ tự kiểm tra có an toàn và dễ giải thích

Một luồng API có thể có các bước:

~~~mermaid
flowchart TD
    REQ["HTTP/API request"] --> AUTHN{"Session/Token hợp lệ?"}
    AUTHN -->|"Không"| DENY["Từ chối an toàn"]
    AUTHN -->|"Có"| ACL["Lấy actor, role, grant từ nguồn đáng tin"]
    ACL --> ACTION{"Permission cho action?"}
    ACTION -->|"Không"| DENY
    ACTION -->|"Có"| SCOPE{"Tenant, program, subject, relationship hợp lệ?"}
    SCOPE -->|"Không"| DENY
    SCOPE -->|"Có"| PURPOSE{"Mục đích, điều kiện xử lý và thời hạn phù hợp?"}
    PURPOSE -->|"Không/chưa rõ"| REVIEW["Dừng hoạt động chưa được phê duyệt / chuyển review"]
    PURPOSE -->|"Có"| DATA["Truy vấn bằng scope hẹp"]
    DATA --> FIELDS["Áp allowlist trường và nghĩa vụ"]
    FIELDS --> AUDIT["Audit tối thiểu, trả kết quả an toàn"]
~~~

**Thứ tự trong sơ đồ là cách tư duy**, không quy định rằng mọi hệ thống luôn phải gọi cùng dịch vụ theo thứ tự này. Ví dụ có thể cần tính quyền ở lớp query hoặc dùng cache chính sách, miễn kết quả không tạo “khoảng thời gian truy cập sai” và có thể kiểm chứng. Không tin `purpose`, `tenant`, `role` do client tự khai khi chúng chưa được xác minh.

### Fail closed và tính khả dụng

Nếu policy service lỗi, dữ liệu nhạy cảm không nên tự mở toàn bộ vì “để hệ thống chạy”. Thiết kế nên có **cách từ chối an toàn, giám sát, giải thích phù hợp và đường khôi phục/khẩn cấp được kiểm soát**, nhất là với công việc có tính thiết yếu.

## 23. Mẫu policy YAML: RBAC kết hợp scope

Mẫu dưới đây là **data contract/chính sách minh họa**, không phải cấu hình đã được phê duyệt. Các trường chưa xác nhận phải giữ trạng thái cần review.

~~~yaml
policy_id: LEARNHUB_B2B_REPORT_ACCESS_V1
service_name: SECURITY_DATA_PROTECTION_PRIVACY
governance_status: DRAFT_REQUIRES_REVIEW
policy_owner: learning_data_owner
privacy_legal_review: PENDING_CONTEXTUAL_REVIEW
processing_purpose:
  id: ASSIGNED_PROGRAM_REPORTING
  description: report_progress_for_authorized_training_program
subjects:
  - role: B2B_PROGRAM_ADMIN
    issuer: trusted_identity_provider
    membership_source: approved_enterprise_admin_directory
permissions:
  - action: report.read_completion
    resource: assigned_training_program
  - action: report.export_completion
    resource: assigned_training_program
    extra_review: REQUIRED_BY_EXPORT_POLICY
scope:
  tenant_from: server_verified_membership
  programs_from: server_verified_delegation
  learners_from: verified_program_assignments
  never_trust_client_scope_alone: true
allowed_fields:
  - program_learner_reference
  - assigned_course_reference
  - completion_state
excluded_fields:
  - personal_b2c_purchase_history
  - support_ticket_content
  - raw_login_events
  - exam_answers
  - dropout_risk_score
access_obligations:
  - restrict_row_level_to_authorized_program
  - apply_field_allowlist_before_response
  - audit_decision_without_raw_personal_payload
  - respect_access_expiry_and_revocation
export_policy:
  approved_channel: REVIEW_REQUIRED
  file_retention_ref: TO_BE_APPROVED
data_retention_policy_ref: TO_BE_APPROVED
rights_workflow_ref: PRIVACY_REQUESTS
change_triggers:
  - new_data_field
  - new_recipient
  - new_role
  - tenant_scope_change
  - purpose_change
  - ai_output_added
  - retention_change
~~~

### Những điều cần nhớ khi đọc YAML

- `B2B_PROGRAM_ADMIN` là role **cho phép hành động theo chính sách**, không cấp quyền toàn bộ tài khoản người học.
- `server_verified_membership`/`server_verified_delegation` yêu cầu một nguồn có thẩm quyền cho tenant/chương trình.
- `allowed_fields` kiểm soát cả API/CSV, không chỉ cột đang hiện trong UI.
- `REVIEW_REQUIRED`, `PENDING_CONTEXTUAL_REVIEW` và `TO_BE_APPROVED` là **trạng thái chưa hoàn tất**; không đổi thành approved chỉ vì YAML được parse thành công.
- `processing_purpose` giúp kiểm tra scope nghiệp vụ nhưng **không tự tạo căn cứ xử lý** theo luật.
- Policy phải được thực thi ở các điểm gọi thực tế và **đánh giá lại** khi mục đích, bên nhận hoặc schema thay đổi.

## 24. Mẫu JSON quyền của một chủ thể

Một quyền runtime có thể gắn role với tenant, chương trình và thời hạn. Dưới đây là payload giả định:

~~~json
{
  "principal_ref": "ACTOR-ADMIN-204",
  "grant_version": 17,
  "role": "B2B_PROGRAM_ADMIN",
  "allowed_actions": [
    "report.read_completion"
  ],
  "tenant_scope": "TENANT-A",
  "program_scopes": [
    "PROGRAM-PRIVACY-01"
  ],
  "expires_at": "2026-12-01T06:00:00Z",
  "issuer": "trusted_policy_service",
  "status": "ACTIVE"
}
~~~

**Không dựa vào sự hiện diện của `issuer` trong một JSON do client gửi.** Quyền phải được cấp/đọc từ nguồn đáng tin, xác minh chữ ký, thời gian, audience và trạng thái thu hồi phù hợp kiến trúc. Có thể không cần đưa tất cả trường quyền vào JWT; nhiều hệ thống tra policy từ backend để tránh token stale.

### Khi quyền thay đổi

Nếu admin bị thu hồi khỏi chương trình, hệ thống phải xử lý **phiên/token/cache và query quyền** theo chính sách để tránh tiếp tục dùng quyền cũ. Một giá trị `expires_at` ở tương lai không có nghĩa mọi quyền vẫn hợp lệ nếu đã bị thu hồi.

## 25. Giả mã API authorization và field filtering

~~~text
function getProgramCompletion(actorContext, requestedProgramRef):
    actor = verifyTrustedIdentity(actorContext)
    if actor is null:
        return safeDeny("UNAUTHENTICATED")

    grant = activeGrantFromAuthority(actor.id)
    if grant is null or grant.isRevoked or grant.isExpired:
        return safeDeny("NO_ACTIVE_GRANT")

    if not grant.hasRole("B2B_PROGRAM_ADMIN"):
        return safeDeny("ROLE_NOT_ALLOWED")

    if not grant.allowsAction("report.read_completion"):
        return safeDeny("ACTION_NOT_ALLOWED")

    if not approvedProcessingPurpose("ASSIGNED_PROGRAM_REPORTING"):
        return safeReview("PROCESSING_NOT_APPROVED")

    program = trustedProgramService.get(requestedProgramRef)
    if program is null:
        return safeDeny("RESOURCE_UNAVAILABLE")

    if not serverVerifiedMembership(actor, program.tenantRef):
        return safeDeny("RESOURCE_UNAVAILABLE")

    if not serverVerifiedProgramDelegation(actor, program.ref):
        return safeDeny("RESOURCE_UNAVAILABLE")

    records = progressRepository.query(
        tenantRef=program.tenantRef,
        programRef=program.ref,
        onlyAssignedLearners=true
    )

    rows = records.map(
        fieldAllowlist=[
            "program_learner_reference",
            "assigned_course_reference",
            "completion_state"
        ]
    )

    minimizedAudit(
        actorRef=actor.auditRef,
        action="report.read_completion",
        resourceScope=program.ref,
        policyVersion=grant.version,
        outcome="ALLOW"
    )

    return safeResponse(rows)
~~~

**Giả mã không phải mã sản xuất**. Hệ thống thật còn phải quản lý access decision caching, transactions, lỗi giữa các nguồn dữ liệu, pagination, batch authorization, response không lộ sự tồn tại hồ sơ người khác, query injection, kiểm soát export và bảo vệ log. Điều cần giữ là **deny by default, xác minh scope, field minimization và nguồn quyền đáng tin**.

### Không phải mọi truy vấn đều cần tải full object

Trong trường hợp thông tin nhạy cảm, nên đẩy **scope vào query** và chỉ lấy cột được phép, thay vì truy xuất toàn bộ rồi lọc ở client. Khi có batching/caching, cần bảo đảm mỗi bản ghi trong kết quả đều thỏa scope; không chỉ kiểm tra bản ghi đầu tiên.

## 26. Authorization trong data warehouse, BI và notebook

RBAC của ứng dụng không tự bảo vệ dữ liệu đã được sao chép sang warehouse. Một analyst có quyền trong BI có thể truy vấn bảng gốc, nối với dữ liệu thanh toán hoặc xuất file định danh.

### Các lớp cần xem

| Lớp | Quyết định quyền | Câu hỏi riêng tư |
|---|---|---|
| Tập dữ liệu được duyệt | Analyst được phép dùng dataset nào? | Có mục đích phân tích được xác định và mức dữ liệu cần thiết không? |
| Row/tenant scope | Chỉ nhóm chương trình hoặc tenant được phép? | Có thể nối dữ liệu chéo B2B/B2C không phù hợp không? |
| Column masking | Cột nào cần/không cần hiển thị? | Có cần email, IP, điểm chi tiết không? |
| Mapping identity | Ai được nối mã giả với danh tính? | Có thể tái nhận diện người dùng ngoài mục đích không? |
| Export/notebook | Có thể tải/copy dữ liệu ra đâu? | Có phát sinh bản sao/nhà cung cấp và retention khác không? |
| Query history | Audit có ghi raw SQL chứa PII hoặc kết quả không? | Log truy vấn có thành kho mới chứa thông tin riêng tư? |

**Cơ chế masking và tokenization không tự biến dữ liệu thành ẩn danh**. Phải đánh giá khả năng liên kết, nhóm nhỏ và nguồn ngoài; khi đủ cho mục đích nên ưu tiên dữ liệu tổng hợp.

### Ví dụ

Để đo tỉ lệ hoàn thành chương trình, analyst có thể dùng `program_ref`, số học viên được phân công và số hoàn thành. Quyền đọc toàn bộ `support_message` hoặc `identity_document` **không xuất phát từ nhu cầu tính KPI này**.

## 27. Export, chia sẻ và quyền truy cập dữ liệu dẫn xuất

Một vai trò có thể cần **xem** báo cáo nhưng không được **mang dữ liệu ra khỏi hệ thống**. Export, in, copy, chia sẻ link và truyền dữ liệu sang vendor tạo ra những đường xử lý mới.

### Tách read với export

- `report.read_completion`: xem báo cáo với phân quyền record/field.
- `report.export_completion`: tải file, có đánh giá riêng về mục đích và người nhận.
- `report.share_external`: thêm bên nhận, có thể cần hợp đồng/căn cứ/điều kiện bổ sung.
- `report.admin_manage_shares`: quản lý quyền chia sẻ, không tự có quyền đọc mọi dữ liệu gốc.

### Checklist tại điểm export

1. Quyền của actor **với action export** còn hiệu lực?
2. Có đúng tenant/chương trình/bản ghi và các **field được phê duyệt** không?
3. Có thể xuất dữ liệu **tổng hợp hoặc ít cột hơn**?
4. Kênh truyền và nơi nhận có được quản lý không?
5. Có thông tin cá nhân trong **filename, header, comment, metadata** không?
6. File có thể bị mở trong phần mềm spreadsheet và diễn giải chuỗi như công thức không?
7. Có **retention rule, Owner, bản sao và đường thu hồi/xóa** khi cần không?
8. Quyền cá nhân hoặc bản sửa dữ liệu có thể ảnh hưởng file đã phát hành thế nào?

**Một file đã tải xuống không tự biến mất khi role bị thu hồi.** Cần thiết kế quyền export và vòng đời bản sao từ trước, không chỉ kiểm soát truy cập tới dashboard.

## 28. Quản trị dữ liệu trong Support và quyền theo ticket

Hệ thống Support thường là nơi dễ **lộ dữ liệu qua nội dung tự do**. Role `SUPPORT_AGENT` chỉ nên là một phần của điều kiện.

### Một mô hình ticket-scoped access

| Bước | Câu hỏi |
|---|---|
| Người dùng cần hỗ trợ gì? | Tài khoản, thanh toán, tiến độ hay quyền riêng tư? |
| Agent nào được phân công? | Quan hệ gán ticket còn hiệu lực? |
| Dữ liệu nào cần? | Trạng thái tài khoản, mã lỗi, sự kiện tiến độ hay giao dịch? |
| Có cần xem trường nhạy cảm không? | Nếu cần, có thể chuyển nhóm chuyên trách/JIT? |
| Agent được làm gì? | Đọc summary, yêu cầu sửa nguồn, hay tự chỉnh dữ liệu? |
| Khi ticket đóng? | Quyền/URL/token và bản export tạm có hết hiệu lực không? |

### Progressive disclosure

Giao diện có thể mặc định hiện `course_ref` và `enrollment_status`, còn dữ liệu bổ sung đòi **lý do/nhiệm vụ có thể kiểm chứng**, không chỉ nút “Show all”. Những trường đặc biệt có thể cần đầu mối hỗ trợ khác; tránh tình trạng agent có quyền đọc mọi bản ghi vì “có thể gặp trường hợp hiếm”.

**Đừng ép người dùng tải giấy tờ cá nhân cho câu hỏi thông thường** chỉ để tạo ticket đủ “độ tin cậy”. Mức xác minh danh tính phải tương xứng với hành động và rủi ro.

## 29. Dữ liệu AI: role đọc kết quả khác role huấn luyện

Trong nền tảng học, đội Data/AI có thể dùng dữ liệu tiến độ để phát triển tính năng gợi ý khóa, nhưng bản thân **đầu ra suy luận** cũng có thể là thông tin cá nhân khi gắn với học viên.

### Tách các quyền

- `ai_dataset.read_approved_features` — truy cập tập đặc trưng cho mục đích đã duyệt.
- `ai_model.train_approved` — huấn luyện trong phạm vi kiểm soát.
- `ai_model.read_evaluation_metrics` — xem chỉ số chất lượng, có thể ở dạng tổng hợp.
- `ai_result.read_for_support` — đọc kết quả liên quan người học khi nhiệm vụ yêu cầu.
- `ai_result.export_individual` — quyền riêng có tác động lớn, không mặc định mở.
- `ai_model.manage_versions` — quản lý model/version, không nhất thiết được đọc danh tính từng học viên.

### Các rủi ro cần xét

| Cách dùng | Tác hại có thể xảy ra | Điều kiện review |
|---|---|---|
| Hỗ trợ người học nguy cơ bỏ khóa. | Gợi ý sai, không minh bạch hoặc gây khó chịu. | Mục đích, dữ liệu cần, khả năng phản hồi. |
| Điểm AI được xuất cho HR. | Gán nhãn sai, mất cơ hội và quan hệ quyền lực. | Mục đích/bên nhận mới, căn cứ, tác hại và PIA/DPIA khi cần. |
| Notebook có thể nối embedding với danh tính. | Hồ sơ hành vi và tái nhận diện. | Tách quyền identity mapping, truy cập theo mục đích. |
| Dataset training dùng ticket hỗ trợ. | Lộ thông tin bất ngờ, ngoài mục đích ban đầu. | Đánh giá nguồn dữ liệu và mục đích huấn luyện riêng. |
| Kết quả lỗi thời vẫn nằm trong BI. | Quyết định dựa trên dữ liệu sai. | Retention, sửa sai, lineage, giới hạn người nhận. |

**Một role `ML_ENGINEER` không tự cấp quyền pháp lý dùng toàn bộ dữ liệu cho AI.** RBAC cần được gắn vào data governance, đánh giá tác động, quyền cá nhân và thiết kế output.

## 30. Quyền của chủ thể dữ liệu và RBAC

Người có dữ liệu có thể thực hiện quyền thông tin, truy cập, sửa, xóa, hạn chế, phản đối, rút đồng ý hoặc quyền khác **tùy luật áp dụng**. Nhóm thực thi yêu cầu quyền có thể cần truy cập nhiều hệ thống, nhưng không vì vậy được cấp role `READ_ALL_DATA` vĩnh viễn.

### Một quy trình xử lý có phân quyền

1. **Tiếp nhận và xác minh tương xứng:** người gửi yêu cầu có quyền đối với dữ liệu liên quan không? Không bắt giấy tờ nhạy cảm cho mọi hỏi đáp.
2. **Xác định case và phạm vi:** tài khoản/hoạt động/nhóm dữ liệu, xử lý quyền nào, thời hạn nào theo luật.
3. **Gán role và task access:** operator xem phần dữ liệu phù hợp; dữ liệu đặc biệt có đường chuyển cấp.
4. **Thu thập/đối soát có kiểm soát:** truy vết DB, BI, cache, exports, model output và vendor trong phạm vi liên quan.
5. **Quyết định ngoại lệ:** Privacy/Legal đánh giá phần cần giữ và điều kiện thích hợp; role operator không tự quyết mọi ngoại lệ.
6. **Thực thi:** cấp lệnh sửa/xóa/hạn chế hoặc tạo bản sao được bảo vệ theo quyền.
7. **Phản hồi đúng trạng thái:** giải thích phần đã xử lý, chưa xong hoặc giữ hợp lệ; không tuyên bố hoàn tất chỉ vì một job thành công.
8. **Thu hồi quyền tạm:** kết thúc case, quản lý bản export và chứng cứ theo lịch.

### Điểm cân bằng

RBAC không nên **cản trở quyền hợp lệ** của cá nhân vì “không ai có role xem được dữ liệu RESTRICTED”. Thay vào đó cần **đường phê duyệt/chuyên trách và kiểm soát hẹp** cho nhiệm vụ thực sự cần. Ngược lại, nhóm xử lý quyền không được tự xem dữ liệu người khác ngoài phạm vi case.

## 31. Privacy harm: phân quyền để tránh tác hại nào?

RBAC thường được trình bày như chống truy cập trái phép. Trong privacy, cần xem **hậu quả với con người**, gồm cả khi một actor có quyền kỹ thuật nhưng sử dụng ngoài nhiệm vụ.

| Kịch bản | Tác hại có thể xảy ra | Thiết kế quyền cần xem |
|---|---|---|
| Support đọc ticket riêng tư không liên quan. | Lộ đời sống, xấu hổ, lo lắng, giảm lòng tin. | Ticket assignment, field-level, access review. |
| B2B admin xem khóa cá nhân B2C. | Lộ mối quan tâm, học liệu nhạy cảm, bị đánh giá ngoài ngữ cảnh. | Tenant/program/record separation. |
| HR nhận điểm AI nguy cơ bỏ học. | Gán nhãn sai, mất cơ hội đào tạo hoặc đánh giá bất lợi. | Mục đích mới, hạn chế recipient/export, review tác động. |
| Analyst nối nhiều bảng để tái nhận diện. | Hồ sơ hành vi ngoài kỳ vọng, mất quyền tự chủ. | Tách identity mapping, dataset/purpose scope. |
| Kỹ sư có quyền production thường trực. | Tăng diện lộ dữ liệu và khả năng dùng ngoài nhiệm vụ. | JIT, least privilege, review, audit. |
| Account bị chiếm quyền có nhiều role. | Kẻ tấn công tiếp cận phạm vi rộng, tạo hậu quả lớn. | Hạn chế role đồng thời, xác thực, revoke, SoD. |
| Lỗi cấp quyền xóa dữ liệu người khác. | Mất chứng nhận/hồ sơ, khó khắc phục và thực hiện quyền. | Action-level, record-level, approval và test. |

**Tác hại không tỷ lệ thuận với số bản ghi**. Một ticket đặc biệt nhạy cảm bị xem sai người có thể nghiêm trọng, dù chỉ một hồ sơ. Một báo cáo số liệu tổng hợp có thể cần kiểm tra nguy cơ suy ra cá nhân khi nhóm quá nhỏ.

### PIA/DPIA

Khi mở quyền đọc hoặc dùng dữ liệu cho mục đích mới, đặc biệt với dữ liệu nhạy cảm theo luật, AI profiling, giám sát quy mô lớn hoặc quan hệ lao động, cần xem **đánh giá rủi ro quyền riêng tư, PIA/DPIA theo điều kiện thực sự áp dụng**. RBAC là **một biện pháp giảm rủi ro**, không thay thế việc xác định tính cần thiết, căn cứ, tác hại và quyền.

## 32. Audit và access review: kiểm chứng không tạo giám sát quá mức

Quyết định phân quyền cần có bằng chứng để điều tra, rà soát và chứng minh hoạt động đúng phạm vi. Nhưng **audit log cũng có thể là dữ liệu cá nhân của nhân viên và người học**.

### Nội dung audit tham khảo

| Trường | Mục tiêu | Cách giảm dữ liệu |
|---|---|---|
| Actor reference, principal type. | Truy trách nhiệm có kiểm soát. | Dùng tham chiếu phù hợp, hạn chế bảng ánh xạ. |
| Role/grant/policy version. | Biết quy tắc đang có hiệu lực. | Không lưu credential/token. |
| Action và kết quả allow/deny/review. | Kiểm chứng quyết định. | Không ghi nguyên dữ liệu đã đọc. |
| Resource type và scope. | Điều tra cross-tenant hoặc truy cập sai tài nguyên. | Tránh tên/hồ sơ chi tiết khi không cần. |
| Mục đích/ticket/incident reference. | Đối chiếu nhiệm vụ và quyền. | Không nhúng nội dung ticket nhạy cảm. |
| Thời gian, thời hạn quyền. | Kiểm tra JIT, revocation và truy cập bất thường. | Retention có căn cứ, quyền xem log hẹp. |
| Export event. | Phát hiện bản sao và phạm vi chia sẻ. | Không ghi chính file vào log. |

### Access recertification

Theo lịch và khi thay đổi nhiệm vụ, Data Owner/nhóm có thẩm quyền nên xem:
- Người nào còn role nhưng **không có nhiệm vụ**?
- Quyền có vượt **tenant, chương trình hoặc loại dữ liệu** cần dùng?
- Role hierarchy tạo quyền không mong muốn?
- Quyền tạo export, cập nhật điểm, xóa, quản lý vai trò có được giám sát riêng?
- Service account/credential và quyền từ vendor còn Owner và mục đích?
- Quyền đã bị thu hồi trên **BI, cache, token và nhóm lồng nhau** hay chưa?
- Những ngoại lệ/JIT nào quá hạn hoặc không có hậu kiểm?

**Không kết luận một nhân viên vi phạm chỉ vì truy cập ngoài giờ**; có thể có ca trực, công tác theo múi giờ hoặc nhiệm vụ được giao. Điều tra cần căn cứ, quy trình, giới hạn người nhận và tôn trọng quyền riêng tư của nhân viên.

## 33. RACI: trách nhiệm thiết kế và vận hành RBAC

**RACI** là ma trận trách nhiệm nội bộ: R = trực tiếp làm, A = chịu trách nhiệm kết quả/phê duyệt theo phân công, C = tham vấn, I = được thông báo. Ví dụ sau **không thiết lập vai trò pháp lý controller/processor hay DPO**.

| Công việc | Product/Business | Data Owner | Privacy/Legal | Engineering/IAM | Security/Ops |
|---|---|---|---|---|---|
| Xác định use case và mục đích xử lý. | **A/R** | C | C | C | I |
| Phân loại dữ liệu, người nhận và phạm vi cần biết. | R | **A/R** | C | C | C |
| Xem căn cứ, thông báo, quyền và điều kiện theo luật. | C | C | **A/R** trong phạm vi chuyên môn | C | C |
| Định nghĩa role/permission catalog, SoD và scope. | C | **A** về nhu cầu dữ liệu | C | **R** kỹ thuật | R/C |
| Triển khai API authorization, field filtering. | C | C | C | **A/R** | C |
| Triển khai IAM/JML/JIT và session revocation. | I | C | C | **R** | **A/R** theo vận hành |
| Cấp quyền cho một actor cụ thể. | C | **A** theo phạm vi dữ liệu | C nếu nhạy cảm/cần review | R thực thi | R kiểm soát |
| Test cross-tenant/IDOR/field/export. | **A** readiness sản phẩm | C | C | **R** | R/C |
| Xử lý sự cố quyền và điều tra. | C | C | C về nghĩa vụ | R khắc phục | **A/R** điều phối |
| Rà soát quyền cũ và ngoại lệ. | C | **A/R** nhu cầu | C | R kỹ thuật | R giám sát |
| Xử lý privacy request. | C | C | C/A theo quy trình | R trong hệ thống | R điều phối |

Với hoạt động lớn có nhiều nhóm chịu trách nhiệm, cần tách thành quyết định con để **có một người/đơn vị A rõ ràng**. RACI không cho phép một người tự phê duyệt xử lý trái luật và không tự giải quyết SoD.

## 34. Case study: thiết kế lại RBAC cho LearnHub B2B/B2C

**Bối cảnh giả định:** LearnHub cho phép người học đăng ký khóa cá nhân và học chương trình do doanh nghiệp phân công. Một doanh nghiệp A muốn nhận báo cáo tiến độ; Support xử lý lỗi ghi danh; Data đo tỷ lệ hoàn thành. Hệ thống ban đầu có role `B2B_ADMIN` với `learner.read_all` và `report.export_all`; role `SUPPORT` có `learner.update_all`.

### 34.1. Xác định rủi ro từ thiết kế ban đầu

- Admin A có thể đọc khóa B2C tự mua và các khóa doanh nghiệp khác nếu truy vấn theo email.
- Support có thể đổi điểm thi hoặc trạng thái của học viên ngoài ticket.
- Export tạo bản sao có thể bị chia sẻ không kiểm soát.
- Analyst có thể nối danh tính với log và điểm AI ngoài mục đích tính KPI.
- Hệ thống không có Owner rõ cho role, khó thu hồi quyền khi nhân viên đổi vai trò.

### 34.2. Tách use cases

| Use case | Role tối thiểu | Permission | Scope bắt buộc |
|---|---|---|---|
| Học viên xem tiến độ bản thân. | `LEARNER` | `progress.read_self` | Subject đã xác thực và khóa được quyền. |
| Admin doanh nghiệp xem hoàn thành. | `B2B_PROGRAM_ADMIN` | `report.read_completion` | Tenant/chương trình được ủy quyền, cột đã duyệt. |
| Admin tải báo cáo. | `B2B_PROGRAM_ADMIN` + quyền export riêng. | `report.export_completion` | Cùng scope và điều kiện export/bản sao. |
| Support xử lý không vào được khóa. | `SUPPORT_AGENT` | `ticket.read_assigned_summary`, `enrollment.read_assigned_status` | Ticket mở, agent được phân công, khóa liên quan. |
| Billing giải quyết hoàn tiền. | `BILLING_SPECIALIST` | `payment.read_assigned_transaction` | Giao dịch/case liên quan, không dữ liệu học. |
| Analyst tính tỷ lệ hoàn thành. | `DATA_ANALYST` | `analytics.read_approved_aggregate` | Dataset/purpose và mức tổng hợp đã duyệt. |
| Security điều tra sự cố. | `SECURITY_RESPONDER` | Quyền log theo incident. | Incident/JIT và hậu kiểm. |

### 34.3. Định nghĩa cổng dữ liệu riêng cho báo cáo B2B

Trước khi trả báo cáo, backend cần kiểm tra:
1. Actor là admin được xác thực.
2. Actor có quyền `report.read_completion` còn hiệu lực.
3. Actor được ủy quyền theo **tenant và chương trình** từ nguồn đáng tin.
4. Người học và khóa trong kết quả thực sự thuộc chương trình được phân công.
5. Chỉ trả **các trường cần cho mục đích đã đánh giá**.
6. Không đưa lịch sử mua B2C, ticket, log và điểm AI vào báo cáo.
7. Nếu tải CSV, thực hiện **kiểm tra export và vòng đời bản sao riêng**.
8. Có audit quyết định mà không nhân bản nguyên dữ liệu cá nhân.

### 34.4. Thiết kế Support theo ticket

Support chỉ mở được trạng thái ghi danh của khóa tương ứng ticket. Khi cần sửa tiến độ sai, agent không được tự thay điểm ngoài quyền; họ chuyển tới đầu mối có nhiệm vụ xác minh dữ liệu và sửa nguồn, rồi đối soát báo cáo.

**Một hạn chế quan trọng:** thiết kế cần bảo đảm nhân viên Support không thể **tự tạo ticket giả rồi tự nhận ticket** để xem hồ sơ tùy ý. Nguồn ticket/quan hệ assignment và quyền tạo/gán phải có kiểm soát chống lạm dụng.

### 34.5. Kiểm thử mẫu

| Mã | Thao tác | Kết quả mong đợi |
|---|---|---|
| LH-RBAC-01 | Admin A gửi `tenant=B` trong request. | Backend từ chối/không trả dữ liệu B. |
| LH-RBAC-02 | Học viên có một khóa cá nhân và một khóa được A phân công. | Báo cáo A chỉ chứa dữ liệu được phép của chương trình. |
| LH-RBAC-03 | API báo cáo trả trường `support_message` ngoài UI. | Contract test phát hiện và chặn trường thừa. |
| LH-RBAC-04 | Admin có read nhưng gọi export. | Export bị từ chối nếu không có permission/điều kiện riêng. |
| LH-RBAC-05 | Support mở ticket không được phân công. | Từ chối truy cập. |
| LH-RBAC-06 | Support gửi `update_grade=true`. | Backend không cho hành động ngoài quyền. |
| LH-RBAC-07 | Ticket đóng, agent mở lại URL cũ. | Quyền theo ticket hết hiệu lực. |
| LH-RBAC-08 | Analyst thử nối bảng email với dữ liệu hành vi. | Kiểm soát dataset/mapping và purpose được áp. |
| LH-RBAC-09 | Admin A bị thu hồi ủy quyền. | Session/token/cache không tiếp tục cho đọc quá giới hạn. |
| LH-RBAC-10 | Role mới có thể export điểm AI. | Kích hoạt review mục đích, dữ liệu và rủi ro trước khi cấp. |

### 34.6. Quyết định release

Có thể ra mắt chức năng **báo cáo hoàn thành tối thiểu** sau khi điều kiện xử lý, scope và test đạt. Không mở `report.export_all` hoặc `ai_result.read_individual` chỉ vì khách hàng yêu cầu “có càng nhiều dữ liệu càng tốt”. Tính năng cần dữ liệu rộng hơn phải có **phương án, điều kiện, Owner và đánh giá tác động riêng**.

## 35. Ma trận test RBAC để đưa vào CI và review

Bộ kiểm thử dưới đây là **mẫu tham khảo**. Mỗi test cần dữ liệu giả, actor giả lập hợp lệ, scope và expected outcome rõ ràng.

| Test ID | Tình huống | Kết quả |
|---|---|---|
| **RBAC-01** | Anonymous gọi API học viên. | Từ chối an toàn. |
| **RBAC-02** | Authenticated learner đọc hồ sơ người khác. | Từ chối tại backend. |
| **RBAC-03** | Role thiếu permission nhưng UI hiện nút. | API vẫn từ chối. |
| **RBAC-04** | Role có permission read nhưng gọi update. | Từ chối action khác. |
| **RBAC-05** | Role read gọi export. | Không tự cho export. |
| **RBAC-06** | B2B admin sửa tenant/program trong URL. | Không trả dữ liệu ngoài ủy quyền. |
| **RBAC-07** | Một email có dữ liệu B2C và B2B. | Không tự trộn bản ghi. |
| **RBAC-08** | Người dùng thử đoán ID bản ghi khác. | Không truy cập nhờ IDOR/BOLA. |
| **RBAC-09** | Endpoint trả đúng row nhưng dư cột nhạy cảm. | Field allowlist chặn. |
| **RBAC-10** | Mở role bằng cách sửa client-side token không tin cậy. | Xác minh chữ ký/nguồn quyền, từ chối claim giả. |
| **RBAC-11** | Role thay đổi sau khi token cấp. | Revocation có hiệu lực trong giới hạn được thiết kế. |
| **RBAC-12** | Admin bị gỡ khỏi chương trình nhưng còn session. | Không tiếp tục đọc dữ liệu chương trình. |
| **RBAC-13** | Agent tự tạo/gán ticket để xem người lạ. | Assignment/SoD ngăn lạm dụng. |
| **RBAC-14** | Ticket hỗ trợ đóng. | Quyền theo ticket được thu hồi/không còn dùng. |
| **RBAC-15** | Nhân viên đổi nhóm, quyền cũ còn. | Access review phát hiện/thu hồi. |
| **RBAC-16** | Tài khoản dịch vụ không có Owner gọi dataset nhạy cảm. | Không duy trì quyền không rõ mục đích; chuyển review. |
| **RBAC-17** | Kích hoạt JIT khi chưa có nhiệm vụ. | Không cấp quyền. |
| **RBAC-18** | Quyền JIT hết hạn. | Không cho truy cập mới, kể cả API phụ. |
| **RBAC-19** | Break-glass được kích hoạt. | Xác thực/giới hạn/audit/hậu kiểm theo quy trình. |
| **RBAC-20** | Role kế thừa quyền không mong muốn. | Role hierarchy test phát hiện xung đột. |
| **RBAC-21** | Một người tự xin và tự duyệt quyền nhạy cảm. | SoD ngăn khi quy trình yêu cầu phân tách. |
| **RBAC-22** | Analyst truy bảng ánh xạ định danh khi chỉ cần aggregate. | Từ chối hoặc review mục đích khác. |
| **RBAC-23** | AI job dùng dataset ngoài purpose. | Không mặc định cấp quyền huấn luyện. |
| **RBAC-24** | Export file qua lối API không có UI. | Kiểm tra action, scope, field, retention. |
| **RBAC-25** | Quyền bị thu hồi nhưng BI/cache vẫn còn. | Đối soát mọi đường truy cập phụ. |
| **RBAC-26** | Privacy request operator truy hồ sơ ngoài case. | Phân quyền case/hệ thống ngăn. |
| **RBAC-27** | Ngoại lệ quyền kéo dài quá hạn. | Bị thu hồi hoặc chuyển review có căn cứ. |
| **RBAC-28** | Lỗi policy service, hệ thống định mở tất cả. | Fail-safe theo rủi ro, không tự cấp quyền rộng. |
| **RBAC-29** | Audit log chứa nguyên request body nhạy cảm. | Test phát hiện vi phạm dữ liệu log. |
| **RBAC-30** | New feature thêm trường điểm AI vào response chung. | Regression test chặn field leakage, yêu cầu review. |

### Nhóm test cần ưu tiên

- **Negative test:** người không có role, sai tenant, sai bản ghi, sai action, sai field.
- **Boundary test:** hết hạn token, đổi vai trò, ticket vừa đóng, record mới chuyển tenant.
- **Workflow test:** cấp và thu hồi JIT, phê duyệt SoD, export/bản sao.
- **Privacy regression:** thêm trường, dữ liệu suy luận, vendor/SDK, quyền chủ thể.
- **Observability:** audit có đủ bằng chứng nhưng không lộ dữ liệu nhạy cảm.

**Đừng đưa hồ sơ cá nhân thật vào test khi có thể dùng dữ liệu giả**. Một test pass trên endpoint chính chưa chứng minh các API phụ, BI, cache, batch jobs và export đều kiểm tra cùng policy.

## 36. Chỉ số đo hiệu lực RBAC

Đo chất lượng phân quyền nên hướng đến **quyền thừa, sai phạm vi và khả năng khắc phục**, không chỉ số role đã tạo.

| Chỉ số | Câu hỏi | Giới hạn |
|---|---|---|
| Role không có Owner hoặc tài liệu nhiệm vụ. | Ai chịu trách nhiệm cấp/xóa quyền? | Một role có tên hay chưa không chứng minh đủ quyền tối thiểu. |
| Quyền trực tiếp ngoài role catalog. | Có đường cấp quyền bị bỏ qua governance? | Một ngoại lệ có thể hợp lệ, cần xem bối cảnh. |
| Quyền cấp quá lâu không sử dụng. | Có khả năng tích lũy đặc quyền? | Không tự kết luận nhân viên cố ý làm sai. |
| Quyền cũ còn sau khi nhân sự chuyển nhóm. | JML hoạt động đúng không? | Phải xem token, group nesting, BI và service accounts. |
| Test BOLA/cross-tenant thất bại. | Có rò rỉ bản ghi ngoài quyền? | Một lỗi nghiêm trọng cần ưu tiên hơn số lượng lỗi nhỏ. |
| Tỷ lệ API có field allowlist được test. | Có bảo vệ dữ liệu tối thiểu ngay backend? | Allowlist không thay việc đánh giá mục đích. |
| Export không rõ Owner, recipient, retention. | Bản sao có mất kiểm soát? | Không phải mọi export đều phải cấm, cần điều kiện. |
| JIT/break-glass chưa hậu kiểm. | Đặc quyền tạm có trở thành quyền thường trực? | Số ít trường hợp không chứng minh an toàn nếu quyền quá rộng. |
| Quyền service account không gắn mục đích. | Có “shadow access” từ workload? | Cần nhìn cả secret rotation và pipeline downstream. |
| Chênh lệch policy với access log. | Thực thi có đúng quyết định thiết kế? | Audit không có toàn bộ payload là chủ ý privacy, không phải thiếu chất lượng. |
| Khiếu nại về chia sẻ dữ liệu sai người. | Quyền và scope có gây tác hại? | Không có khiếu nại không có nghĩa không có lỗi. |
| Nhóm người dùng có khó thực hiện quyền không? | Phân quyền có cản trở DSAR hoặc sửa sai? | Không tối ưu deny rate mà bỏ hỗ trợ người dùng. |

**Audit hành vi nhân viên cũng là xử lý dữ liệu cá nhân.** Không dùng chỉ số RBAC để giám sát lao động vô hạn hoặc chuyển sang mục đích HR chưa được đánh giá.

## 37. Những sai lầm thường gặp

1. **“RBAC là thêm cột role vào bảng user.”** Thiếu permission catalog, scope, constraints, lifecycle và test.
2. **“Đăng nhập thành công là được xem dữ liệu.”** Authentication không phải authorization.
3. **“Role ADMIN có quyền xem tất cả.”** Quản trị hệ thống không tự có nhu cầu đọc mọi dữ liệu cá nhân.
4. **“Read-only thì không gây rủi ro.”** Truy vấn rộng và export có thể gây lộ thông tin nghiêm trọng.
5. **“Có quyền vào database là được dùng dữ liệu cho mọi mục đích.”** Trái nguyên tắc mục đích khi không có đánh giá.
6. **“Chỉ kiểm tra role ở frontend.”** API trực tiếp, batch và job vẫn hoạt động.
7. **“Cùng email thì mọi khóa B2C/B2B thuộc quyền admin doanh nghiệp.”** Gây trộn dữ liệu ngoài chương trình.
8. **“Chỉ RBAC global là đủ cho multi-tenant.”** Thiếu record/tenant/program authorization.
9. **“Đã lọc row thì không cần lọc field.”** Dữ liệu nhạy cảm trong một row vẫn có thể lộ.
10. **“Tạo một role riêng cho từng ticket.”** Dễ role explosion; nên xem quan hệ và scope.
11. **“Vai trò cấp cao kế thừa mọi quyền cấp thấp.”** Có thể mở quyền ngoài nhiệm vụ.
12. **“Một người có thể tự phê duyệt quyền của mình.”** Có nguy cơ xung đột nếu quy trình cần SoD.
13. **“Token còn hạn thì role phải còn.”** Quyền có thể đã bị thu hồi.
14. **“Service account là máy nên không cần governance.”** Workload vẫn xử lý dữ liệu cá nhân.
15. **“JIT có nghĩa mọi mục đích đều hợp lệ.”** JIT chỉ giới hạn quyền theo thời gian.
16. **“Break-glass là quyền vĩnh viễn không audit.”** Đây phải là cơ chế khẩn cấp có điều kiện.
17. **“Export giống read.”** Export tạo bản sao và người nhận/vòng đời mới.
18. **“Ẩn nút tải CSV là an toàn.”** API export vẫn phải có kiểm tra riêng.
19. **“Dataset đã giảm định danh là vô danh tuyệt đối.”** Vẫn có khả năng tái liên kết.
20. **“ML engineer xem dữ liệu nào cũng được để tăng accuracy.”** Mục đích huấn luyện và rủi ro riêng cần review.
21. **“Support xem mọi ticket vì có thể cần hỗ trợ.”** Nên gắn ticket/nhiệm vụ và progressive disclosure.
22. **“Privacy operator cần role đọc toàn bộ tài khoản mãi mãi.”** Có thể dùng case-scoped access.
23. **“Có audit nên không cần chặn truy cập.”** Audit thường phát hiện sau sự kiện.
24. **“Ghi toàn bộ payload vào log để tiện điều tra.”** Tạo kho thông tin cá nhân mới.
25. **“Role đã phê duyệt rồi khỏi xem lại.”** Nhiệm vụ và quan hệ thay đổi.
26. **“DPIA/PIA đã có nên role nào cũng được.”** Tài liệu không thay biện pháp thực thi.
27. **“Quyền dữ liệu chỉ liên quan Security.”** Product, Data, Privacy/Legal và vận hành đều có trách nhiệm.
28. **“Không ai khiếu nại nên phân quyền đúng.”** Người dùng có thể không biết truy cập nội bộ.
29. **“Deny tất cả là an toàn nhất.”** Có thể cản trở nghiệp vụ cần thiết và quyền chủ thể hợp lệ.
30. **“Gắn tên permission rất cụ thể là đủ.”** Cần chứng minh kiểm tra đúng bản ghi, field và policy thực sự chạy.

## 38. Bài tập có lời giải

### Bài 1 — Role hợp lệ nhưng sai người

**Tình huống:** học viên có role `LEARNER` và đổi ID trong URL để xem điểm của người khác.

**Gợi ý:** Role chỉ cho biết loại thao tác. Phải kiểm tra subject–record relationship ở backend; đây là vấn đề BOLA/IDOR, không giải quyết bằng cách giấu URL.

### Bài 2 — Quản trị viên B2B xem khóa cá nhân

**Tình huống:** admin doanh nghiệp A nhận mọi khóa của học viên có email miền công ty.

**Gợi ý:** Giới hạn tenant và chương trình được ủy quyền; tách B2C, xác định người nhận và purpose. Thêm negative tests với người học tham gia nhiều ngữ cảnh.

### Bài 3 — Role Support quá rộng

**Tình huống:** để giải quyết lỗi đăng nhập, Support được quyền xem điểm thi, lịch sử thanh toán và ticket cũ.

**Gợi ý:** Tách permission và field allowlist, dùng ticket-scoped access. Nếu cần tra cứu đặc biệt, có đường chuyển cấp, JIT và bằng chứng thay vì mở full profile.

### Bài 4 — Hierarchy sai

**Tình huống:** `TEAM_MANAGER` kế thừa `BILLING_SPECIALIST` và `SECURITY_RESPONDER` vì quản lý “cần biết mọi việc”.

**Gợi ý:** Xem lại quyền theo nhiệm vụ, không theo thứ bậc chức danh. Tách quản lý công việc với quyền đọc giao dịch/log; role hierarchy phải được test kế thừa.

### Bài 5 — SoD cấp quyền

**Tình huống:** nhân viên tự yêu cầu, tự duyệt và tự cấp `EXPORT_RESTRICTED_DATA`.

**Gợi ý:** Phân tách yêu cầu/phê duyệt/thực thi khi rủi ro yêu cầu. Ghi Owner, scope, thời hạn, review; ngoại lệ phải theo thẩm quyền.

### Bài 6 — Role explosion

**Tình huống:** hệ thống tạo 500 role cho 10 tenant, 10 chương trình và 5 nhóm nhân viên.

**Gợi ý:** Giữ role theo nhiệm vụ/hành động, dùng tenant/program attributes hoặc relationships để scope. Cần quản trị thuộc tính từ nguồn đáng tin và test policy.

### Bài 7 — Export khi chỉ có quyền xem

**Tình huống:** admin được xem dashboard, nhưng có thể gọi API tải CSV toàn bộ học viên.

**Gợi ý:** Tách `read` và `export`, áp field/row scope cả ở export; kiểm tra nơi nhận, bản sao và retention.

### Bài 8 — Token cũ vẫn có quyền

**Tình huống:** người quản trị bị thu hồi khỏi chương trình nhưng token vẫn cho gọi API tới hết ngày.

**Gợi ý:** Xem token revocation, cache, policy query, session và thời hạn; lựa chọn thiết kế tương xứng rủi ro, không chỉ gỡ role trên UI.

### Bài 9 — Dữ liệu AI bị dùng ngoài purpose

**Tình huống:** role `DATA_ANALYST` được đọc điểm nguy cơ bỏ học, HR muốn dùng điểm chọn nhân viên.

**Gợi ý:** Đây có thể là mục đích/người nhận khác; cần đánh giá pháp lý, tác hại, độ tin cậy, quyền và PIA/DPIA khi thích hợp. Không kết luận hợp lệ chỉ từ role đã cấp.

### Bài 10 — Privacy request bị chặn do role

**Tình huống:** operator không thể tìm dữ liệu ở BI để thực hiện yêu cầu sửa sai hợp lệ.

**Gợi ý:** Thiết kế quyền theo case và đường chuyển cấp có kiểm soát, đủ dữ liệu để thực hiện quyền nhưng không mở toàn kho vĩnh viễn. Đối soát trạng thái sửa ở downstream.

### Bài 11 — Break-glass không hạn

**Tình huống:** một tài khoản khẩn cấp luôn có quyền production với mật khẩu dùng chung.

**Gợi ý:** Cần xác thực danh tính, quyền tạm/hẹp, audit, lý do, thông báo và hậu kiểm; tài khoản dùng chung làm yếu khả năng truy trách nhiệm.

### Bài 12 — Nhật ký kiểm soát thành dữ liệu HR

**Tình huống:** đội HR dùng số lần agent truy vấn hồ sơ trong audit log để xếp hạng năng suất.

**Gợi ý:** Xử lý log cho mục đích an toàn không tự cho phép mục đích nhân sự. Cần đánh giá mục đích mới, tính chính xác, tác hại, quyền và biện pháp ít xâm phạm hơn.

## 39. Checklist trước khi phát hành phân quyền RBAC

- [ ] **Actor, resource, action:** đã mô tả rõ những chủ thể, thao tác và tài nguyên liên quan?
- [ ] **Mục đích và pháp luật:** role không bị nhầm thành căn cứ xử lý hoặc quyền tái sử dụng dữ liệu?
- [ ] **Permission catalog:** tên quyền rõ hành động/đối tượng, không chỉ `CAN_ACCESS_ALL`?
- [ ] **Least privilege:** không cấp thêm read/update/delete/export/manage-role ngoài nhiệm vụ?
- [ ] **Need-to-know:** chỉ hiện trường và bản ghi thực sự cần cho tác vụ?
- [ ] **Role Owner:** role có chủ sở hữu, người phê duyệt và trách nhiệm review?
- [ ] **Role hierarchy:** đã kiểm tra quyền kế thừa, đặc biệt quyền đặc biệt và xuyên mục đích?
- [ ] **SoD:** đã xác định hành động xung đột và cách tránh tự yêu cầu/tự phê duyệt khi cần?
- [ ] **Multi-tenant:** quyền ràng buộc tenant/program/subject/record ở backend?
- [ ] **B2B/B2C:** không tự trộn báo cáo doanh nghiệp và lịch sử cá nhân theo email?
- [ ] **Field-level:** API dùng allowlist thay vì serialize full entity?
- [ ] **Action-level:** read, export, share, update, delete, approve và manage roles được tách?
- [ ] **Trusted inputs:** không tin role, tenant, purpose, actor ID do client tự khai?
- [ ] **Token/session:** đã xem expiry, revoke, cache và nhóm lồng nhau khi thay quyền?
- [ ] **JML:** có cấp, rà soát, chuyển vai trò và thu hồi quyền khi rời nhiệm vụ?
- [ ] **JIT:** quyền nhạy cảm có scope, thời hạn và người duyệt phù hợp?
- [ ] **Break-glass:** quy tắc khẩn cấp có lý do, giới hạn, audit và hậu kiểm?
- [ ] **Service principals:** workload/API keys có danh tính, Owner và permission tối thiểu?
- [ ] **Support:** truy cập theo ticket/quan hệ, không mở mọi hồ sơ?
- [ ] **Warehouse/BI:** có quyền theo dataset, cột, tenant, identity mapping, export?
- [ ] **AI:** role huấn luyện và role đọc kết quả được tách, mục đích mới được review?
- [ ] **Vendor:** người nhận ngoài tổ chức, vai trò, hợp đồng và điều kiện chia sẻ được đánh giá?
- [ ] **Export:** phạm vi, người nhận, kênh, bản sao và retention đã có chính sách?
- [ ] **Data lifecycle:** dữ liệu tại cache, BI, vendor, backup và file xuất có Owner/quy tắc?
- [ ] **Rights:** operator có đường đủ để xử lý quyền chủ thể mà không đọc thừa hồ sơ?
- [ ] **Audit:** ghi quyết định/vai trò/phạm vi tối thiểu, không chứa raw PII/secret?
- [ ] **Employee privacy:** giám sát phân quyền không tự được dùng chấm năng suất?
- [ ] **Risk/PIA/DPIA:** đã xem rủi ro mới khi mở nhóm quyền, xuất dữ liệu hoặc thêm AI?
- [ ] **Negative tests:** đã thử BOLA/IDOR, cross-tenant, stale token, sai field/action và API phụ?
- [ ] **Change review:** thêm role, trường dữ liệu, mục đích, bên nhận, model hoặc vendor có kích hoạt rà soát lại?
- [ ] **Release evidence:** có kết quả kiểm thử và Owner xử lý các blocker, không chỉ policy trên giấy?

## 40. Ghi nhớ và ứng dụng

**Phân quyền theo vai trò (RBAC)** quản lý việc **gán permission cho role và role cho chủ thể**, có thể bổ sung session, kế thừa role và các ràng buộc. Nó giúp tiêu chuẩn hóa quyền, hỗ trợ kiểm toán và giảm cấp quyền trực tiếp tùy tiện. Nhưng RBAC **không tự bảo đảm quyền riêng tư** nếu một role còn cho đọc mọi bản ghi, mọi trường, mọi tenant và xuất mọi dữ liệu.

Hãy áp dụng chuỗi quyết định:

**Mục đích xử lý đã được đánh giá → nhiệm vụ có need-to-know → chủ thể xác thực → role/permission hợp lệ → tenant/program/record relationship → field/action scope → thời hạn và nghĩa vụ bảo vệ → audit tối thiểu → thu hồi/rà soát → kiểm thử các đường truy cập phụ.**

**Thông điệp cuối:** Thành công của RBAC không nằm ở số lượng role hoặc bảng quyền đẹp, mà ở việc **đúng người, đúng nhiệm vụ, đúng dữ liệu, đúng hành động, đúng phạm vi, đúng thời điểm và có bằng chứng hệ thống thực sự tuân thủ**. Khi kết hợp với Privacy by Design, data minimization, purpose limitation, minh bạch và quyền của chủ thể, RBAC trở thành một kiểm soát thiết thực trong toàn bộ vòng đời dữ liệu cá nhân.
