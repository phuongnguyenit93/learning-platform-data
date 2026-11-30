# Đặc quyền tối thiểu, cách ly và giới hạn phạm vi ảnh hưởng

## 1. Vì sao một quyền “cho tiện” có thể trở thành sự cố lớn?

Một nền tảng học tập có thể có nhiều thành phần: API đăng nhập, dịch vụ xem bài học, worker chấm bài, hệ thống gửi email, cơ sở dữ liệu điểm số, kho lưu bài nộp và dịch vụ cấp chứng chỉ. Nếu **mọi thành phần** đều dùng một tài khoản quản trị chung, thì một lỗ hổng nhỏ ở một thành phần có thể mở đường tới toàn bộ dữ liệu.

Giả sử worker gửi email chỉ cần nhận một địa chỉ email và mẫu thông báo. Nếu nó đồng thời có quyền:

- Đọc tất cả bảng điểm và hồ sơ người học.
- Sửa/xóa các khóa học.
- Quản trị tài khoản DB.
- Đọc khóa ký chứng chỉ.
- Truy cập bản sao lưu toàn hệ thống.

thì kẻ tấn công chiếm được worker email có thể không dừng ở việc làm gián đoạn email. **Phạm vi thiệt hại tiềm năng** tăng lên theo những quyền không cần thiết mà worker được cấp.

Ba ý tưởng của bài học giải quyết những mặt khác nhau:

1. **Đặc quyền tối thiểu (principle of least privilege, PoLP):** chủ thể chỉ nhận những quyền cần thiết cho công việc được phép, đúng phạm vi và thời điểm.
2. **Cách ly (isolation):** đặt các ranh giới kỹ thuật và tổ chức để một chủ thể/thành phần không dễ can thiệp hoặc quan sát trạng thái của thành phần khác ngoài hợp đồng.
3. **Giới hạn phạm vi ảnh hưởng (blast radius reduction/containment):** thiết kế để khi một thành phần lỗi, bị chiếm quyền hoặc quá tải, hậu quả không lan rộng hơn mức cần thiết.

**Ba nguyên tắc bổ sung nhau, không thay thế nhau.** Một worker bị giới hạn quyền DB nhưng có thể ăn hết CPU của cả máy vẫn gây sự cố. Một container được cách ly tốt nhưng giữ khóa giải mã tất cả dữ liệu vẫn có phạm vi thiệt hại lớn nếu chính container bị xâm nhập.

Bài thuộc chương **An toàn thông tin** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung nối tư duy tính toán, logic và biểu diễn quyền với cách chương trình vận hành qua process, hệ điều hành, mạng, cơ sở dữ liệu và dịch vụ phân tán.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

- Giải thích **đặc quyền tối thiểu**, nguyên tắc **mặc định từ chối**, tách biệt nhiệm vụ và giảm blast radius.
- Phân biệt **danh tính, xác thực, phân quyền, quyền, vai trò, tài nguyên, hành động, phạm vi và thời hạn**.
- Đọc và thiết kế **ma trận truy cập** cho nhiều service.
- So sánh **DAC, MAC, RBAC, ABAC, ReBAC và capability-based access** ở mức nhập môn.
- Nhận biết **trust boundary**, chuỗi phụ thuộc và đường leo thang đặc quyền.
- Phân tích các lớp cách ly: người dùng/process, filesystem, container, VM, network, DB, tenant và KMS.
- Biết vì sao container, TLS, mã hóa và service account **không tự bảo đảm** quyền tối thiểu.
- Thiết kế mẫu quyền đọc/ghi cho API bài học, worker chấm bài và worker email.
- Đề xuất **resource quota, rate limit, bulkhead và segmentation** để ngăn lỗi lan truyền.
- Xây dựng phương án cấp quyền tạm thời, thu hồi, rotation, audit, rà soát và ứng phó sự cố.
- Kiểm tra cả trường hợp **được phép** và **bị cấm** bằng các tình huống thử nghiệm.

### 1.2. Phạm vi và giới hạn

Ví dụ mã Linux, SQL/PostgreSQL, Kubernetes và pseudo-code trong bài mang tính **giáo dục và minh họa**, chưa được chạy thử ở môi trường cụ thể. Hành vi chính xác phụ thuộc hệ điều hành, phiên bản DBMS, cloud provider, runtime, cấu hình và chính sách tổ chức.

Bài không trình bày những thao tác khai thác, vượt qua cách ly hoặc chiếm quyền. Trọng tâm là **thiết kế phòng vệ, phân quyền đúng, cô lập lỗi và xác minh**. Chưa thực hiện vòng kiểm định học thuật chuyên sâu; đó là một bước riêng của quy trình xuất bản.

## 2. Ba trục bảo vệ: quyền, ranh giới và hậu quả

~~~text
                         Yêu cầu công việc
                                |
                                v
                     [Kiểm tra danh tính]
                                |
                                v
                     [Quyết định được phép?]
                                |
                    +-----------+------------+
                    |                        |
                  DENY                     ALLOW
                                             |
                                             v
                                [Ranh giới cách ly thực thi]
                                             |
                                    +--------+--------+
                                    |                 |
                             Tài nguyên cần     Các tài nguyên khác
                             thiết/được phép    không được can thiệp
                                    |
                                    v
                         [Giới hạn tải, thời gian,
                          dữ liệu, vùng ảnh hưởng]
~~~

Ba câu hỏi khác nhau:

| Trục | Câu hỏi thiết kế | Ví dụ |
| --- | --- | --- |
| Quyền (privilege) | **Ai được thực hiện hành động nào lên tài nguyên nào?** | Worker email chỉ gửi qua API email và đọc dữ liệu tối thiểu cần thiết |
| Cách ly (isolation) | **Nếu code có lỗi, nó có thể chạm/ảnh hưởng gì?** | Process không có quyền đọc thư mục khóa ký, container bị giới hạn syscall |
| Phạm vi ảnh hưởng (blast radius) | **Nếu một thành phần bị chiếm hoặc quá tải, bao nhiêu dữ liệu/chức năng bị tác động?** | Mỗi tenant có định danh/quota riêng; email pool không làm nghẽn progress API |

### 2.1. Ví dụ cùng một service dưới ba góc

Một worker chấm điểm cần chấm **bài được giao**.

- Theo PoLP: chỉ đọc bài nộp được giao và ghi kết quả vào endpoint/DB table cho phép.
- Theo isolation: chạy bằng identity không phải root; chỉ mount những volume cần thiết; network egress tới những dịch vụ cần.
- Theo blast radius: giới hạn số job đồng thời, số byte đọc, thời gian thực thi; tách pool tài nguyên và khóa theo phạm vi nếu phù hợp.

### 2.2. Phòng vệ theo chiều sâu

Một lớp có thể thất bại. Ví dụ một route API quên kiểm tra quyền, nhưng DB row-level policy vẫn có thể ngăn đọc sai tenant nếu được cấu hình và kiểm thử đúng. Hoặc DB role bị lộ nhưng network segmentation ngăn nguồn không đáng tin truy cập port DB.

Không có lớp nào là “bảo vệ tuyệt đối”; nên ưu tiên những lớp **độc lập về cơ chế và điểm lỗi** để một bug không đồng thời vô hiệu hóa toàn bộ phòng tuyến.

## 3. Mô hình quyền truy cập: chủ thể, đối tượng, hành động và ngữ cảnh

Một quyết định quyền có thể được biểu diễn:

\[
Allow(s,o,a,c)\in\{true,false\}.
\]

Trong đó:

- `s` — **subject/principal**: người dùng, service identity, process, workload hoặc vai trò được xác thực.
- `o` — **object/resource**: bản ghi, file, API, bucket, khóa KMS, secret hoặc chức năng quản trị.
- `a` — **action**: đọc, tạo, sửa, xóa, liệt kê, ký, giải mã, triển khai, cấp quyền...
- `c` — **context**: tenant, owner, thời điểm, session, môi trường, trạng thái MFA, network boundary và những điều kiện đáng tin khác.

Trong một hệ có nhiều chính sách, công thức này chỉ là **mô hình khái niệm**. Quy tắc đánh giá thực tế (thừa kế, explicit deny, priority, policy order, default) thay đổi theo engine/provider.

### 3.1. Danh tính không phải quyền

Một request có JWT được ký hợp lệ hoặc mTLS certificate hợp lệ có thể xác minh được **ai đang gọi**. Nó chưa chứng minh caller có quyền đổi điểm của học viên khác.

- **Authentication (AuthN):** chủ thể là ai?
- **Authorization (AuthZ):** chủ thể ấy được làm gì lên tài nguyên cụ thể, trong ngữ cảnh nào?
- **Accounting/Audit:** sự kiện đã xảy ra và được ghi nhận ra sao?

### 3.2. Tài nguyên cần đủ chi tiết

`can_read_grades=true` có thể quá rộng. Câu hỏi chính xác là:

> Giáo viên X có được đọc **điểm của lớp L**, trong **tenant T**, tại **học kỳ H** không?

Cùng action `read` nhưng đối tượng/tenant/học kỳ khác có thể đổi kết quả.

### 3.3. Phạm vi quyền (scope)

Scope có thể giới hạn theo:

- Một bản ghi: `submission_id=123`.
- Một khóa học: `course_id=CS101`.
- Một tenant: `school_id=A`.
- Một collection/bucket prefix.
- Một khoảng thời gian/phiên làm việc.
- Một dịch vụ hoặc môi trường `staging` thay vì `production`.

**Scope càng rộng, ảnh hưởng tiềm năng khi credential bị lộ thường càng lớn**. Nhưng scope quá hẹp mà không có cơ chế cấp mới hợp lý cũng có thể gây gián đoạn; cần cân bằng khả năng vận hành và rủi ro.

## 4. Đặc quyền tối thiểu: đủ để hoàn thành công việc, không dư thừa

**Principle of least privilege (PoLP)** yêu cầu mỗi chủ thể có **tập quyền ít nhất đủ để thực thi những nhiệm vụ đã được phép**, với phạm vi tài nguyên và thời hạn thích hợp.

### 4.1. Quyền tối thiểu không nhất thiết là “không có quyền”

Một worker không đọc được bài nộp sẽ không chấm bài. Mục tiêu không phải chặn mọi thao tác, mà là **đúng những thao tác hợp lệ**.

Ví dụ:

| Vai trò | Quyền cần | Quyền không cần |
| --- | --- | --- |
| Người học | Xem bài được cấp; đọc tiến độ của mình | Xem bài nộp của người khác; sửa điểm |
| Giáo viên | Xem/chấm bài trong lớp được phân công | Quản trị DB; đổi vai trò tổ chức |
| Progress API | Ghi/đọc tiến độ theo policy | Ký chứng chỉ; đọc mật khẩu người dùng |
| Grading worker | Đọc bài được giao và gửi kết quả chấm | Xóa khóa học; quản trị service account |
| Notification worker | Lấy thông báo đã được chuẩn bị và gửi | `SELECT *` toàn bộ bảng điểm |
| Certificate signer | Ký chứng chỉ đã được phê duyệt theo policy | Toàn quyền sửa bảng tiến độ; quản trị các secret khác |
| Backup service | Ghi bản sao theo kế hoạch và retention | Tự thay dữ liệu nghiệp vụ live |
| Auditor | Xem log/audit đã giới hạn | Tự sửa/xóa audit trail |

### 4.2. Quyền tối thiểu có nhiều chiều

Một permission có thể hẹp theo hành động nhưng rộng theo dữ liệu. Ví dụ cho `SELECT` toàn bộ DB là **chỉ đọc** nhưng vẫn có thể lộ tất cả thông tin.

Ngược lại, quyền `UPDATE` chỉ một cột trạng thái trên một số hàng có thể hẹp hơn trong một số khía cạnh, nhưng vẫn là quyền có **side effect** nên cần kiểm tra toàn vẹn.

Không nên xếp mọi quyền theo một trật tự “read luôn an toàn hơn write”; **tác hại phụ thuộc tài sản và nghiệp vụ**.

### 4.3. Cấp quyền theo nhiệm vụ, không theo sự tiện lợi

Một cách sai phổ biến là thấy `permission denied` rồi cấp `admin` để chương trình “chạy nhanh”. Cách đúng:

1. Xác định thao tác đã bị từ chối.
2. Kiểm tra identity thực tế và tài nguyên đích.
3. Xác minh đó là thao tác nghiệp vụ hợp lệ.
4. Cấp permission nhỏ nhất đáp ứng thao tác.
5. Thử ca được phép và ca phải bị cấm.
6. Ghi nhận lý do, owner và vòng đời quyền.

### 4.4. Quyền cần được giảm khi công việc kết thúc

Nếu một service chỉ cần quyền ghi trong bước import một lần, không nên giữ quyền ấy vĩnh viễn. Với con người, quyền quản trị production đặc biệt nên được xem xét **cấp tạm thời theo nhiệm vụ**, nếu hạ tầng hỗ trợ.

## 5. Mặc định từ chối, kiểm tra rõ ràng và fail closed

Một nguyên tắc mạnh là **deny by default**: nếu không có quy tắc rõ ràng cho phép thao tác, hệ thống nên từ chối theo chính sách.

~~~text
request = (subject, resource, action, context)

if không xác thực được subject:
    DENY
else if thiếu bằng chứng cho phép resource + action + context:
    DENY
else:
    ALLOW
~~~

### 5.1. Allowlist khác blacklist

- **Allowlist:** chỉ cho những hành động/tài nguyên khớp danh sách/rule được cho phép.
- **Blocklist:** mặc định cho phép, chỉ chặn những gì nằm trong danh sách bị cấm.

Trong nhiều điểm kiểm soát nhạy cảm, allowlist dễ suy luận hơn vì tài nguyên mới không tự “lọt” vào quyền của mọi chủ thể. Tuy nhiên mọi quyết định phải xét **cách engine kết hợp các policy** và các quyền mặc định thực tế.

### 5.2. Explicit deny có thắng allow không?

Nhiều nền tảng IAM có khái niệm explicit deny được ưu tiên hơn allow, nhưng **không có một quy tắc ưu tiên phổ quát cho mọi ACL/RBAC/ABAC/policy engine**. Khi thiết kế phải kiểm tra tài liệu của hệ thống cụ thể, không suy từ một cloud provider sang DBMS hoặc ứng dụng khác.

### 5.3. Fail closed không đồng nghĩa luôn trả lỗi vô hạn

Nếu không thể kiểm chứng quyền cấp chứng chỉ, thao tác ký nên bị từ chối hoặc giữ `PENDING` theo hợp đồng, không tự cho phép. Nhưng một số chức năng công khai, không nhạy cảm có thể phục vụ từ cache khi dependency phụ hỏng.

**Hành vi khi thất bại cần được xác định theo mức rủi ro của thao tác**, không biến mọi lỗi mạng thành “mở toàn quyền” để tăng khả dụng.

### 5.4. Tránh phụ thuộc vào UI để cấm

Ẩn nút “Xóa khóa học” khỏi màn hình của học viên **không phải authorization**. Người dùng vẫn có thể gửi HTTP request tới API nếu endpoint tồn tại. Quyết định quyền cần được thực thi ở **server và/hoặc lớp bảo vệ dữ liệu** đáng tin.

## 6. Ma trận truy cập: biến lời nói thành chính sách có thể kiểm tra

Xét ba vai trò và ba tài nguyên đơn giản:

| Subject | `lesson_content` | `submissions` | `grades` | `certificate_key` |
| --- | --- | --- | --- | --- |
| Student | Read theo enrollment | Create/read của mình | Read của mình | Không |
| Teacher | Read theo lớp được giao | Read theo lớp | Write/Read theo lớp | Không |
| Grading worker | Read nội dung cần chấm | Read job được giao | Write qua API/DB role giới hạn | Không |
| Certificate worker | Read trạng thái đã xác nhận | Không | Chỉ đọc kết quả cần chứng nhận | Sign qua KMS theo policy |
| Email worker | Read template công khai/đã chuẩn bị | Không | Không | Không |
| Platform admin | Quản trị hệ thống theo nhiệm vụ | Không tự mặc định xem nội dung nhạy cảm | Không tự mặc định sửa điểm | Không tự mặc định export khóa |

### 6.1. Mỗi ô nên có phạm vi

Ô “Teacher: Read grades” chưa đủ. Phải nêu **lớp/tenant/học kỳ** và điều kiện liên quan, ví dụ:

~~~text
allow teacher.read_grade when
    teacher.active == true
    AND teacher.tenant_id == grade.tenant_id
    AND teacher is assigned_to grade.course_offering
~~~

Đây là pseudo-policy, không phải cú pháp thực thi của một policy engine.

### 6.2. Quyền còn phụ thuộc trạng thái nghiệp vụ

Giáo viên có thể cập nhật điểm trong thời gian chấm nhưng không sau khi bảng điểm đã khóa sổ; một admin có thể phê duyệt sửa điểm nhưng không tự sửa mà không tạo audit. Vì vậy access control có thể cần **thuộc tính tài nguyên và trạng thái workflow**, không chỉ role tĩnh.

### 6.3. Đúng quyết định, đúng chỗ kiểm tra

Một hệ thống thường có:

- **PAP (Policy Administration Point):** nơi định nghĩa/quản lý chính sách.
- **PDP (Policy Decision Point):** nơi đánh giá request có được phép không.
- **PEP (Policy Enforcement Point):** nơi thực thi cho phép hoặc từ chối ở API, gateway, DB, storage...

Tên này là mô hình kiến trúc. Không phải sản phẩm nào cũng tách thành ba service riêng. Điều quan trọng là **không có đường ghi/đọc lách qua PEP**.

## 7. Các mô hình kiểm soát truy cập: DAC, MAC, RBAC, ABAC, ReBAC, capability

### 7.1. DAC — Discretionary Access Control

Ở **DAC**, chủ sở hữu tài nguyên hoặc chủ thể được trao quyền có thể quyết định cấp một số quyền trên tài nguyên, theo quy tắc của hệ điều hành/ứng dụng.

Ví dụ owner của file có thể dùng quyền filesystem để chia sẻ file cho nhóm. DAC tiện cho hợp tác, nhưng cũng có rủi ro nếu một process bị chiếm có thể dùng quyền của owner để chia sẻ dữ liệu ngoài ý muốn.

### 7.2. MAC — Mandatory Access Control

**MAC** áp đặt chính sách có tính hệ thống mà chủ thể thường không thể tự ý bỏ qua. Ví dụ các chính sách nhãn an ninh hoặc cơ chế như SELinux/AppArmor tùy nền tảng.

MAC khác với **message authentication code** cũng được viết tắt là MAC trong mật mã học. Luôn nêu đúng ngữ cảnh.

### 7.3. RBAC — Role-Based Access Control

Quyền gắn với **vai trò**, người dùng/workload được gán role:

~~~text
User A ------> teacher_role -----> grade:read (assigned courses)
User B ------> student_role -----> own_progress:read
Worker X ----> grading_role -----> submission:read, grade:submit
~~~

RBAC giúp quản trị nhiều danh tính theo nhóm nhiệm vụ, nhưng role quá rộng như `platform_admin_everything` làm hỏng nguyên tắc đặc quyền tối thiểu.

### 7.4. ABAC — Attribute-Based Access Control

Quyết định dựa vào thuộc tính của subject/resource/action/context:

~~~text
allow read_grade if
    subject.role == "teacher"
    AND subject.tenant == grade.tenant
    AND subject.assigned_courses contains grade.course_id
    AND grade.published == true
~~~

ABAC phù hợp khi có nhiều điều kiện động; đổi lại phải bảo đảm nguồn thuộc tính **đáng tin, cập nhật đúng, không bị client tự sửa**.

### 7.5. ReBAC — Relationship-Based Access Control

**ReBAC** xét quan hệ: “A là giáo viên của lớp L”, “B thuộc tổ chức T”, “C được chia sẻ tài liệu D”. Nó hữu ích cho những hệ có đồ thị chia sẻ/quan hệ sâu, nhưng cần kiểm soát quan hệ vòng, quyền thừa kế và thu hồi.

### 7.6. Capability-based access

Trong mô hình capability, quyền được biểu diễn bằng một **capability không thể tự giả mạo** (ví dụ handle/token) cho phép thao tác trên tài nguyên cụ thể. Ai nắm capability hợp lệ có thể sử dụng quyền theo điều kiện.

Một capability được ràng buộc tới object/action và thời hạn có thể hỗ trợ cấp quyền hẹp. Nhưng nếu capability là bearer token bị đánh cắp, attacker có thể dùng trong phạm vi quyền của token. Cần bảo vệ token, audience/scope, expiry, revocation và ngữ cảnh.

### 7.7. Chọn mô hình nào?

| Mô hình | Phù hợp khi | Rủi ro/câu hỏi |
| --- | --- | --- |
| DAC | Chủ sở hữu cần chia sẻ tài nguyên | Chủ thể bị chiếm có thể chia sẻ ngoài mong muốn |
| MAC | Chính sách bắt buộc cấp hệ thống | Độ phức tạp chính sách, tương thích ứng dụng |
| RBAC | Nhiệm vụ/vai trò tương đối ổn định | Role explosion, role quá rộng |
| ABAC | Quyền phụ thuộc thuộc tính và ngữ cảnh | Thuộc tính bị giả/không đồng bộ, khó debug |
| ReBAC | Chia sẻ/ủy quyền dựa trên quan hệ | Cạnh quan hệ cũ, đồ thị và việc thu hồi |
| Capability | Quyền giới hạn theo object/handle/token | Rò token, lifetime, khả năng thu hồi |

Hệ thống thực có thể **kết hợp** RBAC với ABAC, DB RLS, ACL và capability; không cần ép tất cả vấn đề vào một mô hình duy nhất.

## 8. Phân chia nhiệm vụ và tránh một chủ thể nắm toàn bộ chuỗi quyền

**Separation of duties (SoD)** giới hạn việc một cá nhân/service có thể tự thực hiện trọn một quy trình nhạy cảm mà không có kiểm tra độc lập.

Ví dụ sửa điểm:

~~~text
Teacher đề xuất sửa điểm
          |
          v
Academic reviewer phê duyệt
          |
          v
Grade service ghi thay đổi
          |
          v
Audit log bất biến/giới hạn quyền xóa
~~~

### 8.1. SoD khác PoLP nhưng bổ sung nhau

Một teacher có thể đúng là cần quyền **đề xuất** sửa điểm, nhưng không cần quyền **tự phê duyệt** yêu cầu của mình. PoLP giới hạn tập quyền; SoD còn kiểm soát **tổ hợp quyền có thể gây rủi ro**.

### 8.2. Mâu thuẫn quyền

Nếu cùng một principal có thể:

1. Tạo chứng chỉ,
2. Duyệt chứng chỉ,
3. Sửa audit trail,
4. Xuất private signing key,

thì toàn bộ chuỗi xác nhận có thể bị giả mạo dễ hơn khi tài khoản ấy bị chiếm.

### 8.3. Số role không phải thước đo an toàn

Tạo hàng trăm role khác tên nhưng cùng được gán quyền quản trị toàn bộ không giúp giảm rủi ro. Cần kiểm tra **permissions hiệu lực (effective permissions)** sau các quan hệ thừa kế/nhóm, không chỉ danh sách role hiển thị.

## 9. Quyền theo thời gian: Just-in-Time, cấp tạm và thu hồi

PoLP không chỉ giới hạn **quyền nào**, mà còn **khi nào** quyền tồn tại.

### 9.1. Standing privilege

Một quyền quản trị production được cấp vĩnh viễn dù chỉ sử dụng mỗi tháng một lần tạo **cửa sổ rủi ro dài** khi credential bị lộ.

### 9.2. Just-in-Time (JIT) access

Một mô hình:

~~~text
Nhân viên yêu cầu thực hiện bảo trì
                 |
         Phê duyệt/kiểm tra
                 |
      Cấp quyền phù hợp trong 30 phút
                 |
         Thực hiện nhiệm vụ
                 |
   Hết hạn hoặc bị thu hồi trước hạn
                 |
          Rà soát audit
~~~

Quyền chỉ được cấp trong khoảng cần thiết. Cần có kiểm tra vai trò, identity, lý do, thời hạn và phương án thu hồi.

### 9.3. Just-Enough Administration (JEA)

Một nhân viên hỗ trợ chỉ cần **reset phiên đăng nhập** không cần toàn quyền thay email, xóa tài khoản và xuất lịch sử điểm. JEA giúp xác định đúng những thao tác quản trị cần thiết theo nhiệm vụ.

### 9.4. Break-glass và tình huống khẩn cấp

Quyền khẩn cấp có thể cần để phục hồi hệ thống, nhưng nên:

- Có lý do và người được ủy quyền rõ.
- Giới hạn phạm vi/thời hạn khi khả thi.
- Bật MFA/strong authentication theo policy.
- Ghi audit độc lập, thông báo và review sau sự cố.
- Thu hồi/rotate credential sau khi sử dụng theo quy trình.

Đừng thiết kế một tài khoản `root/root` dự phòng không giám sát rồi gọi đó là “khả năng phục hồi”.

### 9.5. Thu hồi không phải lúc nào cũng tức thì

Một access token còn hiệu lực có thể được cache ở nhiều service. Nếu thu hồi role trong DB nhưng access token chứa claim cũ còn sống, một số endpoint có thể tiếp tục chấp nhận tới khi token hết hạn hoặc có cơ chế revocation/introspection.

Khi định nghĩa SLA thu hồi quyền, cần xét **token lifetime, cache TTL, session invalidation và cách các PEP nhận chính sách mới**.

## 10. Đặc quyền ở hệ điều hành: tài khoản, process, file và syscall

Một hệ điều hành thường thực thi quyền dựa vào danh tính process và các chính sách liên quan. Trên Linux/Unix, process có các khái niệm như **UID/GID**, nhóm bổ sung, permission của filesystem và cơ chế tăng cường như Linux capabilities, seccomp, namespaces hoặc MAC policy.

### 10.1. User và process không phải chỉ là nhãn

Một chương trình chạy bằng user `grading-worker` khác với chương trình chạy bằng `root`:

- User không đặc quyền có thể bị hạn chế truy cập file và thao tác quản trị.
- Process root hoặc process có capability nguy hiểm có thể thực hiện nhiều thao tác hơn trong phạm vi kernel/namespace liên quan.
- Nếu kẻ tấn công chiếm code worker, các quyền **hiệu lực của process** là một phần khả năng mà họ có thể lạm dụng.

Không nên chạy một service thông thường bằng root chỉ để tránh sửa ownership/permission của thư mục dữ liệu.

### 10.2. Quyền file kiểu POSIX

Một mô hình đơn giản:

~~~text
-rw-r----- owner group other
           6     4     0

owner: read + write
group: read
other: không có quyền
~~~

Ví dụ lệnh minh họa (không thực thi trong bài):

~~~bash
# Minh họa, yêu cầu quyền quản trị và owner phù hợp.
chmod 0640 /srv/learning/config.ini

# Một file chứa khóa bí mật thường cần quyền hẹp hơn.
chmod 0600 /srv/learning/private-key.pem
~~~

Lưu ý:

- Permission số dựa trên bit cho owner/group/other.
- ACL, mount option, MAC policy, process capability và những quyền cao hơn có thể thay đổi khả năng truy cập thực tế.
- `chmod 0600` không ngăn người dùng sở hữu file hoặc những chủ thể có quyền phù hợp xem file.
- File chứa khóa vẫn có thể bị lộ qua **backup, log, crash dump hoặc code bị chiếm**.

### 10.3. Vì sao `chmod 777` là phản mẫu?

`777` cấp quyền đọc/ghi/thực thi (theo vai trò của bit và loại đối tượng) rộng cho cả “other”. Với thư mục, bit execute liên quan khả năng duyệt đường dẫn. Dùng `777` chỉ để chữa “permission denied” có thể mở quyền sửa file hoặc đặt nội dung độc hại cho những process khác.

Nên tìm owner/group cần thiết và cấp **permission chính xác**, không dùng mode mở rộng một cách vô điều kiện.

### 10.4. File permission không phải user authorization trong ứng dụng

Nếu web server chạy dưới một Unix user duy nhất, OS thấy mọi request đến API đều là cùng process identity. Quy tắc “học viên A không được đọc điểm của học viên B” vẫn phải được thực thi **trong ứng dụng/DB**, không thể chỉ dựa vào quyền file của process.

### 10.5. System account riêng theo service

Một máy có nhiều daemon có thể cấp user riêng cho từng service:

~~~text
lesson-api        -> chỉ đọc config lesson, truy cập endpoint cần thiết
grading-worker    -> chỉ đọc bài nộp được giao, gửi điểm qua API
notification      -> chỉ đọc message template/queue gửi email
certificate       -> chỉ dùng signing service theo policy
~~~

Nếu tất cả chạy dưới cùng một user có quyền đọc mọi secret, việc tách thành bốn process **không tạo ranh giới quyền file** hiệu quả.

## 11. Linux capabilities, seccomp và MAC: giảm quyền ở mức kernel

Trong mô hình Linux, “có phải root hay không” chưa phản ánh tất cả khả năng. Kernel hỗ trợ nhiều cơ chế kiểm soát khác nhau.

### 11.1. Linux capabilities

**Capabilities** chia một số quyền truyền thống của superuser thành những quyền nhỏ hơn, như capability để bind cổng mạng đặc quyền trong trường hợp cần. Ý tưởng là cấp đúng khả năng hẹp thay vì trao toàn bộ quyền quản trị.

Nhưng cần phân biệt:

- Một capability không tự giới hạn quyền truy cập dữ liệu của API.
- Một capability mạnh như `CAP_SYS_ADMIN` bao phủ nhiều thao tác nhạy cảm; không nên cấp chỉ để “ứng dụng chạy được”.
- Quyền hiệu lực phụ thuộc user namespace, runtime, process credential và cấu hình container/host.

### 11.2. seccomp

**seccomp** hạn chế những system calls mà process có thể thực hiện theo policy. Ví dụ một process chỉ xử lý request web thường không cần mọi syscall quản trị hệ thống.

seccomp giúp giảm **diện tích bề mặt kernel API** mà code bị chiếm có thể gọi, nhưng không quyết định một API có quyền đọc dữ liệu học viên nào.

### 11.3. SELinux/AppArmor và chính sách bắt buộc

SELinux hoặc AppArmor có thể áp thêm ràng buộc truy cập dựa trên label/profile, ngay cả khi Unix permission thuần có vẻ cho phép.

Ví dụ một process được phép ghi log ở thư mục được định nghĩa, nhưng chính sách bắt buộc có thể chặn nó truy cập một đường dẫn khác dù cùng user/group.

### 11.4. Không coi các cơ chế này là tương đương

| Cơ chế | Thường giới hạn thứ gì? |
| --- | --- |
| User/group/ACL | Chủ thể nào truy cập file/đối tượng OS |
| Capabilities | Một số đặc quyền kernel cụ thể |
| seccomp | Những system call/process behavior được phép |
| SELinux/AppArmor | Chính sách truy cập bắt buộc theo profile/label |
| Namespaces | Những đối tượng hệ thống mà process có thể nhìn thấy |
| cgroups | Mức tài nguyên CPU/memory/I/O... theo cấu hình |
| App authorization | Những bản ghi/đối tượng nghiệp vụ người dùng được phép thao tác |

Một thiết kế an toàn thường kết hợp nhiều lớp. **Dùng cgroups không tự chống đọc file trái quyền**, và seccomp không tự giới hạn một câu `SELECT` rộng trong DB.

## 12. Process, container và máy ảo: các mức cách ly khác nhau

### 12.1. Process isolation

Hai process thường có **không gian địa chỉ ảo riêng**; process A không tự đọc trực tiếp memory của B như đọc một biến cùng process. OS kiểm soát truy cập qua cơ chế memory protection và quyền hệ thống.

Nhưng chúng có thể chia sẻ filesystem, socket, user credentials, kernel và những tài nguyên chung. Một process bị chiếm vẫn có thể truy cập những tài nguyên mà OS/policy của nó cho phép.

### 12.2. Container isolation

Một container Linux thường tận dụng **namespaces** (PID, mount, network, user... tùy cấu hình), **cgroups** và các cơ chế sandbox khác. Nó có thể thấy một filesystem/process namespace riêng, đồng thời **chia sẻ kernel host** trong nhiều mô hình triển khai.

~~~text
                  Host Linux kernel
                     /       \
           Container A       Container B
         process/fs view   process/fs view
         caps/seccomp      caps/seccomp
         cgroup limits     cgroup limits
~~~

**Container không mặc định là một ranh giới bảo mật tương đương VM**. Nếu container được cấp `privileged`, mount host filesystem nhạy cảm hoặc socket quản trị container runtime, độ cách ly có thể bị giảm rất nhiều.

### 12.3. Máy ảo (VM)

Một VM thường có guest OS/kernel riêng trên hypervisor và có lớp cách ly khác so với hai container chia sẻ kernel host. Nhưng VM vẫn phụ thuộc hypervisor, thiết bị ảo, network và quản trị cloud.

VM không làm biến mất mọi nguy cơ: cấu hình sai, secret lộ, IAM quá rộng hoặc lỗi hypervisor vẫn có thể gây thiệt hại.

### 12.4. Chọn ranh giới theo mức tin cậy

| Workload | Cân nhắc cách ly |
| --- | --- |
| API tin cậy thuộc cùng sản phẩm | Process/container với sandbox, IAM, network policy phù hợp |
| Worker thực thi mã do học viên nộp | Ranh giới mạnh hơn, ví dụ sandbox chuyên dụng/VM/microVM tùy rủi ro |
| Dữ liệu nhiều tenant có yêu cầu cách ly cao | Kiến trúc tách dữ liệu/khóa/tài nguyên tương xứng |
| Thành phần xử lý khóa ký nhạy cảm | KMS/HSM hoặc dịch vụ có quyền hẹp, audit và cô lập riêng |
| Batch analytics nặng | Quota/cgroup/bulkhead để không làm nghẽn API thời gian thực |

### 12.5. Chạy code không tin cậy là bài toán riêng

Nếu nền tảng cho phép học viên gửi code để chạy:

- Không chạy trực tiếp trên máy đang giữ database credentials.
- Không cho truy cập metadata service/host sockets hoặc filesystem bí mật.
- Giới hạn CPU, RAM, thời gian, process count, network egress và output bytes.
- Sử dụng sandbox được thiết kế cho **untrusted code**, phù hợp threat model.
- Làm sạch/mới môi trường thực thi để tránh dữ liệu còn lại giữa hai lượt chấm.

Việc “chạy trong Docker” **chưa đủ** nếu chưa xác minh security context, network, mounts, kernel boundary và quyền workload.

## 13. Filesystem, volume và đường dẫn: quyền nhìn thấy chưa đủ để bảo vệ

Một worker có thể được chạy với user không đặc quyền, nhưng nếu mount toàn bộ thư mục lưu secrets của host vào container, rủi ro vẫn tăng.

### 13.1. Chỉ mount dữ liệu cần thiết

~~~text
Worker chấm bài
  /app                    -> image ứng dụng
  /work/submission-123    -> chỉ bài được giao
  /tmp                    -> scratch giới hạn
  /secrets                -> không mount nếu worker không cần
  /host                   -> không mount
~~~

Nếu một worker chỉ cần đọc đề bài và ghi kết quả ra API, không nên mount toàn bộ bảng điểm hoặc thư mục key của certificate signer.

### 13.2. Read-only filesystem

Một root filesystem chỉ đọc có thể làm giảm khả năng sửa binary/config trong container, nhưng service có thể vẫn cần thư mục tạm hoặc nơi ghi cache. Nếu cần, mount **scratch volume riêng có quota** thay vì bỏ toàn bộ bảo vệ.

Read-only filesystem **không** ngăn process gửi dữ liệu ra mạng hay ghi vào DB nếu nó có credential và đường mạng cho phép.

### 13.3. Volume chia sẻ tạo shared fate

Hai container có thể tách PID/network namespace nhưng cùng mount một volume đọc/ghi. Khi ấy một container bị chiếm có thể ảnh hưởng dữ liệu của container kia qua mount chung.

Quyền của volume cần xét:

- Read-only hay read-write?
- Owner/group/mode/ACL?
- Có mount secret hoặc socket quản trị không?
- Volume có chứa dữ liệu của nhiều tenant không?
- Có quota và cơ chế xóa dữ liệu tạm an toàn không?

### 13.4. Đường dẫn và symlink

Ứng dụng nhận filename từ người dùng cần kiểm tra chống **path traversal**, symlink và những chặng truy cập bất ngờ. Nếu chỉ ghép chuỗi `"/uploads/" + user_filename` rồi mở file, attacker có thể cố chọn đường dẫn vượt khỏi thư mục dự định.

Dùng API filesystem an toàn, xác minh đường dẫn theo ranh giới tin cậy và tránh race giữa kiểm tra–sử dụng theo nền tảng. **Chroot/path prefix đơn giản không phải sandbox tổng quát.**

## 14. Cách ly mạng: segmentation và mặc định không mở mọi kết nối

Một service có quyền mạng tới mọi địa chỉ có thể tạo rủi ro **lateral movement**: kẻ tấn công chiếm service A dùng A làm điểm xuất phát để dò hoặc gọi service B, DB hay quản trị hệ thống.

### 14.1. Phân đoạn theo luồng cần thiết

~~~text
Internet
   |
   v
Public Gateway
   |
   +---> Lesson API ---------> Lesson DB
   |
   +---> Grade API ----------> Grade DB
   |
   +---> Notification -------> Mail provider

Grading sandbox
   |
   +---> Result ingress API (một endpoint đã giới hạn)
   |
   X không được gọi DB, KMS, metadata service
~~~

Một topology tốt không chỉ giới hạn **inbound (ingress)** mà còn kiểm soát **outbound (egress)** theo nhu cầu và môi trường.

### 14.2. Network allowlist

Ví dụ chính sách khái niệm:

~~~text
allow: grade-api -> grade-db:5432
allow: notification-worker -> mail-provider:443
deny: notification-worker -> certificate-kms
deny: grading-sandbox -> internal-admin-network
default: deny unless explicitly allowed
~~~

Port 5432 ở đây là cổng PostgreSQL thông dụng trong ví dụ, không phải chứng minh rằng mọi DB thực tế dùng đúng cổng này.

### 14.3. TLS/mTLS và network policy khác mục tiêu

- **Network policy/firewall:** điều khiển đường kết nối nào được mở.
- **TLS:** bảo vệ dữ liệu truyền và xác thực endpoint theo cấu hình.
- **mTLS:** có thể xác thực hai peer ở tầng kênh.
- **Application authorization:** quyết định peer đã xác thực được thao tác trên tài nguyên nghiệp vụ nào.

Một service nội bộ có TLS hợp lệ vẫn phải bị từ chối nếu không có quyền `grade:update` cho lớp cần sửa.

### 14.4. Zero Trust ở mức thực dụng

“Zero Trust” không nên hiểu là “không tin ai và không dùng mạng”. Nó nhấn mạnh không cấp quyền chỉ vì **vị trí mạng**; xác minh identity, policy và ngữ cảnh cho những đường truy cập theo kiến trúc.

Hệ thống có thể dùng service identities ngắn hạn, policy hẹp, kiểm tra authorization và quan sát liên tục. Không có một sản phẩm gắn nhãn “Zero Trust” bảo đảm mọi vấn đề tự giải quyết.

### 14.5. SSRF và quyền mạng

Nếu API có chức năng tải URL do người dùng cung cấp, cần cân nhắc **Server-Side Request Forgery (SSRF)**. Một service có quyền mạng rộng có thể bị lợi dụng để gửi request tới endpoint nội bộ hoặc nguồn metadata nhạy cảm.

Các biện pháp phòng vệ liên quan:

- Chỉ cho phép những destination cần thiết theo danh sách/logic chặt.
- Kiểm soát DNS resolution, redirects và IP ranges theo nền tảng.
- Chặn đường mạng tới metadata/admin services nếu không cần.
- Giới hạn timeout, kích thước response và nội dung được đọc.
- Không truyền credential có đặc quyền qua các request tới URL không đáng tin.

Việc chỉ kiểm tra chuỗi URL ban đầu **không đủ** nếu redirect/DNS thay đổi sau bước kiểm tra.

## 15. Workload identity và service account: đừng cho mọi service dùng một khóa chung

Một người dùng đăng nhập bằng tài khoản riêng; tương tự, mỗi service/workload nên có **identity riêng** để DB, broker và KMS phân biệt nó.

### 15.1. Hai service, hai identity

~~~text
lesson-api identity:
  can read published lessons
  can update own progress according to policy

grading-worker identity:
  can read assigned submissions
  can submit grade results to grade API

notification identity:
  can read notification jobs
  can send email through approved provider
~~~

Nếu cả ba dùng một API key quyền admin toàn nền tảng, không thể phân biệt hành động theo identity và rất khó thu hồi một service mà không làm hỏng các service khác.

### 15.2. Long-lived secret và short-lived credentials

Một secret tĩnh tồn tại nhiều năm tạo rủi ro bị sao chép, khó rotate và khó biết bao nhiêu nơi đang dùng.

Các nền tảng có thể cung cấp **workload identity federation/short-lived credentials** để workload chứng minh danh tính qua cơ chế nền tảng và nhận token ngắn hạn với audience/scope xác định. Không nên hard-code cloud access key vào image/container.

### 15.3. Service account không nhất thiết cần token của orchestrator

Một pod Kubernetes không gọi Kubernetes API có thể không cần mount service-account token tự động. Giảm dữ liệu xác thực trong container sẽ giảm những gì attacker lấy được nếu process bị chiếm.

Nhưng **không mount token** chỉ là một lớp; network, DB credentials và volume khác vẫn có thể tạo quyền rộng.

### 15.4. Audience, issuer và expiry của token

Một token access chỉ có giá trị cho một resource server/ứng dụng trong phạm vi `audience` và quy tắc được định nghĩa. API nên xác minh issuer, audience, signature, expiry và các điều kiện liên quan. Không coi “JWT giải mã base64 thành công” là đã xác minh token.

### 15.5. Secret rotation và kết nối cũ

Thu hồi password/token có thể không tự đóng mọi connection đã xác thực hoặc invalidate mọi cache. Cần biết:

- Token/session expiry và revocation.
- Cách thay credential không gián đoạn dịch vụ.
- Connection pool và transaction đang mở.
- Log/audit của việc sử dụng khóa.
- Khả năng rollback khi rotation gặp sự cố.

## 16. Cấp quyền trong cơ sở dữ liệu: giới hạn schema, bảng, cột và hàng

Một DB chứa thông tin nhạy cảm nên có **DB roles** riêng cho từng ứng dụng, thay vì mọi service đăng nhập bằng superuser.

### 16.1. Role chỉ đọc khác role ghi điểm

Một phương án tối thiểu:

| DB role | Quyền cần | Quyền không cần |
| --- | --- | --- |
| `lesson_reader` | SELECT bài học đã công bố qua bảng/view phù hợp | DELETE và DDL |
| `progress_writer` | Đọc/ghi tiến độ theo hàng và điều kiện được phép | Đọc mật khẩu/khóa KMS |
| `grade_submitter` | Ghi điểm theo giao diện/transaction được kiểm soát | GRANT ROLE, DROP TABLE |
| `analytics_reader` | Đọc view tổng hợp đã ẩn danh/giới hạn | Đọc toàn bộ thông tin cá nhân |
| `migration_role` | DDL cần thiết trong cửa sổ migration | Sử dụng làm credential runtime |

### 16.2. Ví dụ GRANT/REVOKE PostgreSQL

Giả sử có schema `learning` và bảng `learning.grade_reports` được thiết kế riêng:

~~~sql
-- Các lệnh chỉ minh họa việc cấp quyền; không chạy nguyên văn
-- lên production khi chưa kiểm tra quyền, owner và role thừa kế.
CREATE ROLE grade_report_reader NOLOGIN;

GRANT USAGE ON SCHEMA learning TO grade_report_reader;

GRANT SELECT (tenant_id, student_id, final_score)
ON learning.grade_reports
TO grade_report_reader;
~~~

Role `grade_report_reader` là nhóm quyền không đăng nhập. Sau đó có thể gán role này cho principal runtime đã được cấp đúng danh tính, tùy chính sách PostgreSQL.

**Giới hạn quan trọng:** `GRANT SELECT(column...)` chỉ kiểm soát quyền trên cột trong những trường hợp được hỗ trợ; nó **không tự lọc các hàng theo tenant**. Muốn kiểm soát từng hàng cần thêm RLS/view/policy/đường API thích hợp. Kiểm tra role memberships và các quyền khác: một role còn có thể nhận quyền rộng qua thừa kế hay `PUBLIC`.

### 16.3. Row-Level Security (RLS)

RLS của PostgreSQL có thể đặt chính sách lọc hàng theo role và biểu thức. Ví dụ **khái niệm** với schema đã có `tenant_id`:

~~~sql
ALTER TABLE learning.grade_reports ENABLE ROW LEVEL SECURITY;

-- Giá trị app.tenant_id giả định được ứng dụng đáng tin
-- thiết lập trước khi chạy truy vấn trong transaction.
CREATE POLICY grade_read_same_tenant
ON learning.grade_reports
FOR SELECT
TO grade_report_reader
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::bigint
);
~~~

**Cảnh báo quan trọng:** `current_setting('app.tenant_id')` là một **session setting có thể bị thao tác bởi code/SQL có đủ khả năng**. Nó **không phải** nguồn định danh chống lại attacker được phép chạy SQL tùy ý dưới cùng DB role. Muốn dùng mô hình này, ứng dụng phải xác minh tenant từ identity đáng tin, kiểm soát toàn bộ SQL có thể thực thi, đặt/reset session context đúng transaction/connection pool, dùng truy vấn tham số và thiết kế bảo vệ mạnh hơn khi threat model có SQL injection.

### 16.4. RLS cũng có quyền đặc biệt

Trong PostgreSQL, **table owner** thường có thể bypass RLS, trừ khi bật `FORCE ROW LEVEL SECURITY` theo hành vi hệ; superuser và role có `BYPASSRLS` có thể bỏ qua policy. Ngoài ra view/security definer và role membership có thể làm kết quả khác kỳ vọng. Vì thế:

- Runtime account không nên là owner của bảng nhạy cảm.
- Không chạy ứng dụng bằng superuser/role bypass.
- Kiểm thử dưới **identity runtime thật**, không chỉ bằng tài khoản quản trị.
- Rà soát quyền và policy khi tạo view/function.

### 16.5. Data privilege khác migration privilege

Ứng dụng đọc tiến độ không cần quyền `ALTER TABLE`. Migration cần quyền DDL nhưng nên được dùng theo pipeline/vòng đời riêng, không để API production giữ credential migration vĩnh viễn.

### 16.6. Tham số hóa truy vấn không thay authorization

Parameter binding giúp phòng một số SQL injection, nhưng một câu truy vấn đã tham số hóa vẫn có thể đọc nhầm tenant nếu không có điều kiện/policy đúng. Ngược lại, RLS không có nghĩa được phép bỏ mọi kiểm tra input hoặc quyền ở API.

## 17. Quyền theo đối tượng trong ứng dụng: lỗi IDOR/BOLA và TOCTOU

### 17.1. Đổi ID không được đổi quyền

Xét API:

~~~text
GET /api/students/101/grades
GET /api/students/102/grades
~~~

Nếu học viên 101 đăng nhập rồi chỉ cần đổi URL thành 102 để đọc điểm người khác, đây là lỗi phân quyền theo đối tượng, thường được mô tả là **IDOR/BOLA**.

Kiểm soát đúng phải bảo đảm:

~~~text
authenticate(request)
identify_target_grade(grade_id)
authorize(subject, "grade:read", target_grade)
return only authorized data
~~~

`grade_id` hay `student_id` nằm trong URL không phải bằng chứng người gọi sở hữu đối tượng đó.

### 17.2. Quyền nên áp ở tầng đủ gần dữ liệu

Nếu API A kiểm tra tenant nhưng service B nhận `student_id` từ queue mà không có identity/context đáng tin, service B có thể vô tình xử lý tác vụ sai tenant. Thiết kế cần định nghĩa những claim nào được tin, cách truyền context và nơi **thực thi quyết định cuối**.

### 17.3. TOCTOU — kiểm tra trước rồi trạng thái thay đổi

**Time-of-check to time-of-use** xảy ra khi quyền hoặc trạng thái tài nguyên đổi giữa lúc kiểm tra và lúc thao tác.

~~~text
t1: API thấy teacher X được phân công lớp A.
t2: Admin thu hồi phân công đó.
t3: API dùng kết quả check cũ để sửa điểm lớp A.
~~~

Nếu nghiệp vụ cần chặn tuyệt đối sau khi thu hồi, phải thiết kế transaction/lock/version/revalidation phù hợp; chỉ cache kết quả authorization lâu dài có thể không đủ.

### 17.4. Quan hệ nghiệp vụ có thể thay đổi

Teacher chuyển lớp, student rời khóa, file được chuyển owner và certificate bị thu hồi đều làm quyền biến đổi. RLS/ABAC/ReBAC phải có cơ chế **đồng bộ trạng thái quan hệ** và chính sách thu hồi, không chỉ gắn role tĩnh.

### 17.5. Permission theo hành động cụ thể

“Có quyền đọc bài nộp” không đồng nghĩa:

- Có quyền sửa bài nộp.
- Có quyền chấm điểm.
- Có quyền xuất hàng loạt.
- Có quyền chia sẻ liên kết công khai.
- Có quyền giải mã bản sao lưu.

Tách action cụ thể giúp giảm quyền thừa và tăng khả năng audit.

## 18. Khóa và secret: cách ly dữ liệu thôi chưa đủ nếu khóa quá rộng

Một hệ thống mã hóa điểm bằng AEAD nhưng đưa **cùng key giải mã mọi tenant** cho mọi API instance vẫn có rủi ro blast radius cao nếu một instance bị chiếm.

### 18.1. Key scope

Có thể tách:

- Khóa dữ liệu của mỗi tenant.
- Khóa theo object/nhóm dữ liệu.
- Khóa ký chứng chỉ riêng với khóa giải mã dữ liệu.
- Khóa production khác staging/dev.
- Khóa ngắn hạn cho session và key data-at-rest dài hạn.

Cách chia phải theo threat model và chi phí vận hành; không nhất thiết mỗi hàng đều cần một key riêng.

### 18.2. KMS/HSM: cấp quyền sử dụng, không xuất toàn bộ khóa

Một dịch vụ chứng chỉ có thể được cấp quyền **Sign** đối với một signing key qua KMS/HSM, thay vì được cấp quyền export private key ra filesystem. Dịch vụ khác có thể chỉ được **Verify** bằng public key.

Nhưng nếu certificate worker bị chiếm và có quyền gọi `Sign`, attacker vẫn có thể cố tạo chữ ký trong phạm vi permission. Cần thêm **giới hạn nghiệp vụ, approval, audit, quota và key-use policy**.

### 18.3. Envelope encryption và quyền unwrap

Mô hình:

~~~text
KMS giữ KEK
    |
    v
Wrap/unwrap DEK theo quyền
    |
    v
Ứng dụng AEAD encrypt/decrypt dữ liệu
~~~

Nếu một service chỉ cần đọc bảng mô tả khóa học, nó không cần quyền `Decrypt` các DEK của điểm học viên. Nếu một worker chỉ cần xử lý school-A, không nên cấp quyền unwrap DEK của mọi trường.

### 18.4. Secret injection

Secret có thể được cung cấp qua secret manager, volume hoặc một cơ chế identity đã xác thực. Những rủi ro thực tế:

- Secret bị in ra logs/traces.
- Environment variable bị chụp trong diagnostic process dump hoặc môi trường điều hành.
- Secret volume có permission quá rộng.
- Backup container/file chứa secret.
- Credential cùng tồn tại trên nhiều môi trường.
- Rotation không cập nhật kết nối đang giữ credential cũ.

Tối thiểu hóa **ai có thể đọc secret**, **thời hạn sống** và **phạm vi sử dụng**, không chỉ chọn nơi cất.

### 18.5. Key compromise không được “sửa” chỉ bằng đổi tên key

Đổi `key_id` trong metadata không thu hồi bí mật đã lộ. Cần rotation thực sự, revoke quyền, rewrap/re-encrypt nếu cần, phân tích dữ liệu nào đã có thể bị giải mã, và đối soát audit theo quy trình sự cố.

## 19. Multi-tenant isolation: không để một trường học xem dữ liệu trường khác

Một nền tảng có thể phục vụ nhiều **tenant**, mỗi tenant là một trường hoặc tổ chức có tập học viên, khóa học và nhân sự riêng.

### 19.1. Những kiểu phân tách dữ liệu

| Thiết kế | Mô tả | Lợi ích và đánh đổi |
| --- | --- | --- |
| Shared DB, shared tables | Mọi tenant chung bảng, có `tenant_id` | Tiết kiệm tài nguyên; yêu cầu row policy rất chặt |
| Shared DB, separate schema | Mỗi tenant có schema riêng | Ranh giới tên rõ hơn; vẫn dùng DB server chung |
| Separate databases | Mỗi tenant có DB riêng | Cô lập quản trị/backup tốt hơn trong một số trường hợp; tăng vận hành |
| Separate accounts/projects/clusters | Tách cả compute, IAM, mạng và storage | Ranh giới mạnh hơn nhưng chi phí/cấu hình phức tạp |

Không có lựa chọn luôn tối ưu. Đánh giá dữ liệu, quy định, tenant size, nhu cầu truy vấn liên tenant, khả năng scale, quyền admin và fault domain.

### 19.2. Tenant ID phải được bảo vệ

Một API nhận JSON:

~~~json
{
  "tenant_id": "school-B",
  "student_id": 101
}
~~~

không nên lấy `tenant_id` do client gửi làm bằng chứng quyền. API cần xác định tenant từ identity/context đã xác thực và đối chiếu với target resource. Tenant ID trong URL/body có thể là **tham số chọn đối tượng**, không phải bằng chứng sở hữu đối tượng.

### 19.3. Lỗi “quên điều kiện tenant”

Một truy vấn:

~~~sql
SELECT student_id, final_score
FROM grade_reports
WHERE course_id = $1;
~~~

có thể trả dữ liệu từ nhiều tenant nếu `course_id` không phải định danh toàn cục duy nhất. Phải có policy/điều kiện tin cậy như:

~~~sql
SELECT student_id, final_score
FROM grade_reports
WHERE tenant_id = $1
  AND course_id = $2;
~~~

`$1` phải đến từ context đã xác thực, không chỉ do client tự khai; và **RLS/DB role** có thể tăng cường lớp bảo vệ nếu được thiết kế đúng.

### 19.4. Cách ly dữ liệu khác cách ly tài nguyên

Tenant A có thể không đọc được dữ liệu tenant B nhưng vẫn có thể gửi 100.000 request/giây, làm chung DB connection pool cạn và khiến B không dùng được sản phẩm.

Do đó cần xem cả:

- Row/column/data access isolation.
- CPU, memory, disk, queue và DB connection quotas.
- Rate limit theo tenant và fairness.
- Key/secret scope.
- Backup/restore và khả năng xóa dữ liệu theo tenant.
- Audit, logging và observability không làm lộ thông tin liên tenant.

### 19.5. Nhân viên hỗ trợ có cần xem mọi tenant?

Một bộ phận support có thể cần khả năng hỗ trợ nhiều trường, nhưng không nên mặc định có quyền tải toàn bộ điểm số. Có thể dùng workflow:

~~~text
Support agent được phân công ticket cụ thể
        |
        v
Kiểm tra tenant/tài nguyên liên quan
        |
        v
Cấp quyền JIT chỉ đọc trong thời gian ticket
        |
        v
Audit và tự thu hồi
~~~

Tách quyền hỗ trợ thông thường khỏi quyền điều tra an ninh hoặc phục hồi cấp cao.

## 20. Cloud IAM: tránh quyền wildcard và phạm vi tài nguyên không cần thiết

Hạ tầng cloud thường có cơ chế quản lý danh tính và quyền (IAM) ở mức API, tài nguyên, project/account hoặc tổ chức.

Một policy có thể chứa:

- **Principal:** workload identity hoặc người dùng.
- **Action:** đọc object, ghi object, tạo máy, chỉnh IAM...
- **Resource:** bucket, object prefix, key, database hay namespace.
- **Condition:** môi trường, tag, thời điểm hoặc ngữ cảnh được provider hỗ trợ.
- **Effect:** cho phép hoặc từ chối theo cách policy engine đánh giá.

### 20.1. Wildcard là tín hiệu cần rà soát

Một policy tương đương ý tưởng:

~~~text
principal = notification-worker
actions = "*"
resources = "*"
~~~

sẽ rộng hơn nhiều so với:

~~~text
principal = notification-worker
actions = ["read-queued-notification", "send-email"]
resources = ["school-notifications/queue", "approved-mail-provider"]
conditions = ["production", "valid-workload-identity"]
~~~

Các action/resource ở ví dụ trên là **ký hiệu khái niệm, không phải tên action chính thức của AWS, Azure hay GCP**.

### 20.2. Scope theo object/prefix cũng có giới hạn

Cho phép đọc mọi object trong một prefix có thể vẫn quá rộng nếu prefix ấy chứa file của nhiều tenant. Cần thiết kế data layout, resource tags và IAM policy sao cho phạm vi **quyền thực tế** khớp yêu cầu nghiệp vụ.

### 20.3. Quyền quản trị IAM có thể kéo theo quyền gián tiếp

Một principal không trực tiếp có quyền đọc DB nhưng có quyền **tạo service account có quyền đọc DB**, **thay policy** hoặc **triển khai code thay thế vào workload có quyền DB** có thể đạt quyền tương đương theo con đường gián tiếp.

Vì vậy cần xét **permission escalation paths**, không chỉ bảng action đang được gán trực tiếp.

### 20.4. Quy tắc hợp nhất policy phụ thuộc provider

Một cloud provider có thể có nhiều lớp policy: identity policy, resource policy, organization guardrails, permission boundaries, deny policy, role assumption và điều kiện trust.

Đừng tuyên bố “deny luôn thắng” hoặc “allow ở một nơi là đủ” mà không kiểm tra **ngữ nghĩa kết hợp policy chính xác của nền tảng**.

### 20.5. Ký danh và phân chia môi trường

Khóa/role dành cho `development` không nên có quyền sửa `production`. Một pipeline build thử nghiệm không cần đọc secret production. Tách account/project/role và áp điều kiện môi trường giúp giảm hậu quả của lỗi hoặc rò credential ở môi trường ít tin cậy hơn.

## 21. Kubernetes: security context và network policy chỉ là các lớp bổ sung

Nếu hệ thống triển khai bằng Kubernetes, có thể áp nhiều cơ chế ở cấp workload và cluster.

### 21.1. Ví dụ security context cho một API chỉ đọc

Một đoạn manifest minh họa:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lesson-reader
  namespace: learning
spec:
  replicas: 2
  selector:
    matchLabels:
      app: lesson-reader
  template:
    metadata:
      labels:
        app: lesson-reader
    spec:
      serviceAccountName: lesson-reader
      automountServiceAccountToken: false
      securityContext:
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: reader
          image: registry.example.edu/lesson-reader:v1.2.3
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
~~~

Giải thích:

- `runAsNonRoot` và `runAsUser` yêu cầu image/app tương thích với identity không đặc quyền.
- `allowPrivilegeEscalation: false` giới hạn một số đường tăng đặc quyền theo cơ chế Linux/container runtime.
- `readOnlyRootFilesystem` có thể đòi **mount scratch** cho file tạm khi ứng dụng cần.
- `capabilities.drop: [ALL]` giảm capability Linux, nhưng có thể cần điều chỉnh nếu app hợp lệ yêu cầu một khả năng đặc biệt.
- `seccompProfile: RuntimeDefault` yêu cầu runtime dùng profile mặc định phù hợp, **không phải lời hứa tuyệt đối về mọi syscall nguy hiểm**.
- `requests/limits` hỗ trợ lập lịch và kiểm soát tài nguyên theo khả năng runtime, không thay quyền truy cập dữ liệu.
- `automountServiceAccountToken: false` tránh tự cấp token Kubernetes API cho một pod không cần API ấy.

**Chú ý:** image tag `v1.2.3` ở đây chỉ minh họa; triển khai nghiêm ngặt có thể cần pin image digest và xác minh provenance. Manifest không bao gồm toàn bộ Pod Security Standards, probes, secret mounts hay network policy. Không chạy thẳng trên production mà chưa kiểm tra tương thích/version.

### 21.2. Default-deny NetworkPolicy

Ví dụ giới hạn tất cả pod trong namespace `learning` ở cả ingress và egress, trước khi tạo rule cho đường cần thiết:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: learning
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Ý nghĩa: các pod được policy chọn bị isolate cho hai hướng theo **NetworkPolicy semantics**. Cần bổ sung policy allow cho DNS, API, DB, metrics và những đường hợp lệ. Không phải tự có một policy deny là ứng dụng vẫn hoạt động.

### 21.3. Cần CNI hỗ trợ thực thi

Kubernetes NetworkPolicy chỉ được thực thi khi network plugin/CNI hỗ trợ. Nó cũng không có cùng hành vi đối với mọi loại traffic, node networking, `hostNetwork` hoặc phiên bản runtime. Phải **thử kết nối thật** dưới cấu hình cụ thể.

### 21.4. RBAC của Kubernetes khác quyền trong ứng dụng

Kubernetes RBAC điều khiển ai gọi **Kubernetes API** (đọc pod, sửa deployment, xem secret...). Nó không tự giới hạn học viên nào xem được điểm của ai trong API của sản phẩm.

Một pod không có quyền đọc Kubernetes Secret **vẫn có thể** lấy database password từ biến môi trường hoặc secret mount được cấp sẵn. Cần rà soát cả RBAC lẫn dữ liệu/volume được đưa vào workload.

### 21.5. Tránh privileged/host mounts khi không cần

Các cấu hình cần đặc biệt xem xét:

- `privileged: true`.
- Mount `/var/run/docker.sock` hoặc socket quản trị runtime.
- Mount thư mục nhạy cảm của host ở chế độ ghi.
- `hostPID`, `hostNetwork` hoặc device access không cần thiết.
- Chạy pod bằng identity cloud có quyền toàn cluster.

Một policy “worker chỉ đọc file nộp” không có tác dụng nếu container ấy đồng thời có socket quản trị host cho phép điều khiển các workload khác.

## 22. CI/CD và supply chain: tài khoản build không nên được toàn quyền production

**Pipeline build/test/deploy** là một nguồn rủi ro lớn vì nó có thể tạo code chạy trong production.

### 22.1. Các quyền cần tách

| Thành phần | Quyền thường cần | Quyền nên tránh |
| --- | --- | --- |
| Pull-request test job | Đọc code, chạy test ở sandbox | Đọc production secrets, deploy production |
| Build job | Đọc source/registry, push artifact đã kiểm chứng | Thay policy IAM production |
| Release manager/deployment job | Triển khai artifact được duyệt vào môi trường xác định | Đọc toàn bộ dữ liệu học viên |
| Migration job | DDL cho schema xác định trong cửa sổ kiểm soát | Dùng làm credential runtime lâu dài |
| Signing job | Yêu cầu ký artifact hợp lệ theo policy | Export signing private key |
| Runtime service | Gọi API/DB theo nghiệp vụ | Tạo role cloud, sửa pipeline |

### 22.2. Pull request không tin cậy

Một pipeline thực thi code từ pull request chưa được duyệt không nên được cấp secret production chỉ để kiểm tra test tích hợp. Những file/script trong PR có thể làm nhiều việc nếu pipeline cho phép thực thi.

Tách luồng **untrusted code** khỏi luồng có credential mạnh; giới hạn trigger, người phê duyệt, môi trường và token scope.

### 22.3. Artifact provenance

Cần biết:

- Code nào đã được build?
- Job/identity nào tạo artifact?
- Dependency/base image nào được sử dụng?
- Artifact có bị sửa sau build không?
- Ai/điều kiện nào cho phép triển khai?

Có thể dùng artifact signing, digest pinning, provenance/attestation, dependency review và policy kiểm chứng. Nhưng **artifact ký hợp lệ** không có nghĩa code không có lỗi; nó chỉ hỗ trợ bảo đảm nguồn/tính toàn vẹn trong phạm vi xác minh.

### 22.4. Quyền deploy là quyền gián tiếp rất mạnh

Một principal chỉ có quyền `deploy:update` đối với progress API vẫn có thể tạo rủi ro lớn: nếu nó thay được container image và workload runtime có quyền DB, code mới có thể dùng **quyền runtime**.

Vì vậy quyền sửa deployment/config, quyền đọc secret runtime và quyền phê duyệt release phải được phân tích như **đường dẫn leo thang đặc quyền**.

### 22.5. Test và production phải khác fault domain

Không nên cho test job ghi trực tiếp vào production DB vì dễ phá dữ liệu. Tách environment, DB role, key, network, service identity và dữ liệu mẫu giúp một lỗi test không thành sự cố dữ liệu thật.

## 23. Cách ly tài nguyên: CPU, RAM, hàng đợi, kết nối và quota

Quyền tối thiểu về dữ liệu không ngăn một service chiếm hết tài nguyên chung nếu thiếu giới hạn.

### 23.1. Một lỗi chậm có thể lan toàn cụm

~~~text
Notification provider bắt đầu chậm
              |
              v
Notification worker giữ 100 DB connections
              |
              v
DB connection pool chung cạn
              |
              v
Progress API cũng timeout
              |
              v
Người học không thể lưu tiến độ
~~~

Worker email có thể không có quyền đọc bảng điểm, nhưng vẫn gây **availability blast radius** thông qua tài nguyên chung.

### 23.2. Bounded queues

Một queue nên có giới hạn phù hợp về:

- Số job chờ.
- Số byte payload.
- Thời hạn giữ job.
- Số lần retry.
- Số consumer/worker đồng thời.
- Kích thước kết quả hoặc dead-letter queue.

Nếu queue không bounded, producer có thể tạo backlog lớn hơn RAM/disk, kéo thời gian chờ của mọi job lên cao.

### 23.3. Bulkhead isolation

**Bulkhead** chia capacity:

~~~text
Global DB limit = 100 connections
   |
   +-- Progress API: 50 (giới hạn riêng)
   +-- Grading jobs: 25
   +-- Notification: 10
   +-- Headroom/ops/other: 15
~~~

Các con số chỉ minh họa ngân sách tổng. Trên thực tế phải tính connection thực của **mọi instance**, pooler, DB overhead và nhu cầu burst; phân chia tĩnh có thể lãng phí capacity, còn dynamic fairness phức tạp hơn.

### 23.4. Rate limit khác concurrency limit

- **Rate limit:** số yêu cầu tối đa trong một đơn vị thời gian, ví dụ 20 request/giây.
- **Concurrency limit:** số yêu cầu đang thực thi đồng thời, ví dụ 5 request.
- **Queue limit:** số yêu cầu được phép chờ, ví dụ 50 job.

Ba chỉ số phục vụ các mục đích khác nhau. Một rate limit không tự bảo đảm memory bounded nếu task mỗi lần kéo dài rất lâu.

### 23.5. Cgroups/quotas không tự bảo đảm latency

Một container có memory limit có thể bị kill khi vượt ngưỡng. CPU limit có thể throttle task. Đây là lớp ngăn nó chiếm hết tài nguyên nhưng **không phải bộ tăng tốc** và cũng không bảo đảm p99 dưới tải cao.

### 23.6. Hạn mức theo tenant

Nếu school-A gửi lượng request gấp 100 lần bình thường, không nên mặc định school-B mất toàn bộ khả năng ghi tiến độ. Có thể dùng quota, fair queues, tenant-specific pools, phân vùng DB và overload policy theo mục tiêu sản phẩm.

## 24. Blast radius: định nghĩa phạm vi ảnh hưởng có thể bị tổn thất

**Blast radius** là tập những đối tượng, dữ liệu, hệ thống hoặc chức năng có thể bị ảnh hưởng bởi **một lỗi, lộ credential, triển khai sai hoặc hành động không được phép**.

### 24.1. Định nghĩa bằng tập hợp

Gọi:

- `R(c)`: tập tài nguyên mà credential `c` có thể truy cập trực tiếp/gián tiếp theo policy.
- `D(r)`: tập dữ liệu hoặc chức năng phụ thuộc vào tài nguyên `r`.
- `B(c)`: phạm vi có thể bị ảnh hưởng khi `c` bị lạm dụng theo mô hình đã chọn.

Một mô hình trực giác:

\[
B(c)\subseteq\bigcup_{r\in R(c)} D(r)
\]

nếu ta chỉ xét những đường tác động đã liệt kê. Trong thực tế, lỗi mới, phụ thuộc ngoài mô hình hoặc đường leo thang có thể làm `R` lớn hơn dự đoán. Công thức **không phải bảo đảm mật mã hay xác suất**.

### 24.2. Ví dụ chia phạm vi 100.000 bản ghi

Giả sử có 10 tenant, mỗi tenant có 10.000 bản ghi điểm:

- Một service account có quyền đọc **mọi tenant** có phạm vi phơi lộ tiềm năng tới 100.000 bản ghi.
- Nếu từng worker tenant chỉ có quyền đọc **một tenant** và không thể vượt ranh giới, phạm vi trực tiếp theo quyền có thể thu hẹp xuống 10.000 bản ghi.

**Đây chỉ là mô hình upper bound theo permissions**, không chứng minh số bản ghi thực đã lộ và không xét lỗi chéo tenant hay đường leo thang. Việc tách account chỉ có ích nếu identity, KMS, DB, network và policy thực sự thực thi ranh giới.

### 24.3. Blast radius không chỉ là số byte

Một key ký chứng chỉ có thể chỉ vài chục byte nhưng nếu bị lộ có thể làm kẻ tấn công **giả mạo số lượng lớn chứng chỉ**. Tác hại của một quyền còn nằm ở **mục đích và quyền lực đối với người khác**, không chỉ kích thước tài nguyên.

### 24.4. Bốn chiều đánh giá

| Chiều | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Dữ liệu | Bao nhiêu bản ghi/tenant bị truy cập? | Mọi hồ sơ hay chỉ lớp được giao |
| Quyền điều khiển | Có thể sửa/triển khai/cấp quyền cho ai? | Update điểm hay thay IAM role |
| Sẵn sàng | Bao nhiêu chức năng chịu ảnh hưởng tải/lỗi? | Worker email làm nghẽn DB chung |
| Thời gian | Quyền tồn tại/lỗi kéo dài bao lâu? | Token 5 phút hay key tĩnh 5 năm |

### 24.5. Giảm rủi ro mà không giả tạo xác suất

Số replica nhiều hơn hoặc quyền nhỏ hơn có thể giảm tác hại trong một số kịch bản, nhưng không nên tự nhân xác suất độc lập nếu thực tế có common-mode failure.

Một đánh giá cần chỉ rõ **threat scenario, assumed controls, asset impact và uncertainty**. Đừng tuyên bố “giảm 90% rủi ro” chỉ vì số resource trong một role giảm 90%.

## 25. Đường tấn công và leo thang đặc quyền: xem quyền gián tiếp

Một policy audit sơ sài có thể nhìn:

~~~text
notification-worker: NO direct grade_db:SELECT
~~~

rồi kết luận worker không thể đọc bảng điểm. Nhưng nếu nó có quyền **sửa deployment của grade-api**, nó có thể làm API có quyền đọc DB thực thi code khác, tùy hệ thống.

### 25.1. Phân tích như đồ thị

~~~text
Attacker kiểm soát notification-worker
          |
          v
Có quyền sửa CI/deployment grade-api?
          |
          v
Code mới chạy dưới grade-api identity
          |
          v
grade-api đọc DB/KMS theo quyền runtime
          |
          v
Dữ liệu có thể bị lộ
~~~

Đây là **đường quyền gián tiếp**; quyền deploy/write config/assume-role đôi khi có ảnh hưởng lớn hơn permission đọc trực tiếp.

### 25.2. Một số loại đường cần rà soát

- Quyền cấp role/quyền policy cho chính mình hoặc workload khác.
- Quyền thay code/image của service có secret mạnh.
- Quyền đọc secret qua CI logs, diagnostics hoặc config store.
- Quyền mount host socket/volume nhạy cảm.
- Quyền chuyển queue job sang worker có đặc quyền cao hơn.
- Quyền yêu cầu KMS ký/giải mã dữ liệu ngoài mục đích.
- Quyền đặt token/claim tenant tùy ý cho một PEP không xác minh.
- Quyền tắt audit hoặc sửa bản ghi kiểm toán.
- Quyền tạo access key lâu hạn từ quyền tạm thời.

### 25.3. Các ranh giới cần giữ

Một chủ thể không nên tự hoàn tất chuỗi “tạo quyền → phê duyệt → sử dụng → xóa dấu vết” cho một thao tác nhạy cảm.

Có thể dùng separation of duties, approval, short-lived credentials, immutable/audited logs, policy-as-code kiểm thử và role boundary.

### 25.4. Tăng đặc quyền chỉ là một loại failure

Ngay cả khi không thể leo thang, attacker chiếm một principal có quyền hợp lệ vẫn có thể **lạm dụng quyền đã cấp** (ví dụ tải dữ liệu trong phạm vi). Đó là lý do PoLP, rate/quota và monitoring đều cần thiết, không chỉ chống privilege escalation.

## 26. Defense in depth: các lớp phải có giả định độc lập

Một kiến trúc nhiều lớp:

~~~text
Internet
   |
   v
Gateway/WAF/Rate limit
   |
   v
Authentication and authorization
   |
   v
Workload identity + NetworkPolicy
   |
   v
Container/VM sandbox + OS permissions
   |
   v
DB roles + RLS/constraints
   |
   v
KMS/IAM/key policy + audit
   |
   v
Backups/restore and incident response
~~~

### 26.1. Một lớp hỏng thì điều gì còn?

- API quên tenant check → RLS có thể chặn nếu runtime role và session identity tin cậy.
- DB credential bị lộ → network policy có thể hạn chế ai kết nối DB, nhưng cũng cần revoke.
- Container bị chiếm → OS isolation, secret scope và KMS IAM có thể giảm hậu quả.
- Worker email bị chậm → bulkhead/quota bảo vệ progress API.
- Operator xóa dữ liệu hợp lệ nhưng sai → backup/restore và audit hỗ trợ phục hồi.

### 26.2. Lớp lặp lại không luôn là lớp độc lập

Nếu API và DB RLS đều tin cùng một `tenant_id` do client tự gửi, attacker đổi tenant ID có thể đi qua **cả hai lớp**. Muốn defense in depth hiệu quả, phải kiểm tra **nguồn tin và điểm lỗi chung**.

### 26.3. Mã hóa không thay cho least privilege

Một worker có quyền gọi KMS decrypt mọi dữ liệu có thể đọc plaintext dù DB lưu ciphertext. Đó vẫn là đặc quyền quá rộng, chỉ là được biểu diễn thành quyền dùng khóa thay vì quyền đọc cột.

### 26.4. Không biến nhiều lớp thành không thể vận hành

Nếu không ai biết role nào cấp quyền gì, debug khó, người vận hành có thể mở rộng quyền bằng cách dùng root. Chính sách cần **dễ kiểm tra, có owner, có tests và quy trình thay đổi**. Security hiệu quả phải đủ vận hành để người dùng hợp lệ hoàn thành công việc.

## 27. Vòng đời danh tính: vào tổ chức, chuyển vai trò, rời tổ chức

PoLP phải được duy trì theo thời gian; quyền từng đúng hôm qua có thể thừa hôm nay.

### 27.1. Joiner

Khi nhân viên/học viên mới tham gia:

- Tạo identity riêng.
- Gán vai trò mặc định hẹp theo nhiệm vụ.
- Dùng MFA với các chức năng cần.
- Cấp tài nguyên theo enrollment/assignment, không “xem toàn bộ cho tiện”.
- Ghi nhận owner và hệ thống cấp quyền.

### 27.2. Mover

Khi giáo viên từ lớp A chuyển sang lớp B, hệ thống phải:

1. Bổ sung quyền phù hợp cho lớp B.
2. Thu hồi quyền lớp A nếu không còn nhiệm vụ.
3. Xử lý sessions/tokens cũ theo SLA thu hồi.
4. Kiểm tra dữ liệu đã tải xuống hoặc các quyền chia sẻ còn tồn tại.

**Chỉ cấp quyền mới mà quên thu hồi quyền cũ** là một nguồn “privilege creep”.

### 27.3. Leaver

Khi người dùng/nhân viên rời tổ chức:

- Vô hiệu hóa identity theo chính sách.
- Thu hồi session, token, credential, service keys cá nhân liên quan.
- Chuyển ownership những tài nguyên cần duy trì.
- Giữ audit/retention theo yêu cầu.
- Kiểm tra quyền gián tiếp, nhóm chia sẻ và public links đã cấp.

### 27.4. Shared accounts khó quy trách nhiệm

Nếu nhiều người cùng dùng tài khoản `admin`, audit khó biết ai thực hiện hành động. Tốt hơn dùng identity cá nhân, elevation tạm thời và centralized audit. Nếu có tình huống break-glass phải được kiểm soát riêng.

### 27.5. Access review theo định kỳ

Rà soát:

- Role nào không còn sử dụng?
- Credential nào không hoạt động nhưng vẫn tồn tại?
- Principal nào có quyền wildcard hoặc khả năng assume role rộng?
- Có service account dùng trên nhiều môi trường không?
- Quyền nào được cấp tạm nhưng chưa thu hồi?
- Có policy mới khiến quyền thừa kế mở rộng không?

Rà soát nên nhìn **effective permissions và usage logs**, không chỉ tên quyền.

## 28. Observability: phát hiện quyền bị lạm dụng trước khi quá muộn

Quyền hạn chế có ích khi bị lộ, nhưng cần thêm quan sát để nhận ra bất thường và ứng phó.

### 28.1. Những tín hiệu đáng quan sát

| Nhóm | Ví dụ |
| --- | --- |
| AuthN | Nhiều lần đăng nhập thất bại, token hết hạn, MFA challenges |
| AuthZ | Số lần bị DENY theo action/resource/tenant |
| Data access | Export nhiều dữ liệu bất thường, số hàng trả về |
| IAM | Thay role, cấp quyền admin, tạo credential mới |
| KMS | Unwrap/decrypt/sign tăng bất thường theo key/identity |
| Network | Service gọi endpoint chưa từng được phép |
| Deployment | Image/config thay đổi không qua pipeline được kiểm soát |
| Workload | Container privileged, pod mới có host mount, runtime capability tăng |
| Availability | Queue age, DB pool saturation, CPU/memory throttling |
| Audit integrity | Log agent tắt, retention đổi, khoảng trống event |

### 28.2. Audit log cần những trường nào?

Một bản ghi quyết định quyền có thể gồm:

~~~json
{
  "request_id": "req-123",
  "principal_id": "teacher-42",
  "action": "grade:update",
  "resource_type": "course_offering",
  "resource_id": "offering-7",
  "tenant_id": "school-A",
  "decision": "DENY",
  "policy_version": "v9",
  "reason_code": "NOT_ASSIGNED"
}
~~~

**Không log** token, password, private key hoặc dữ liệu bài nộp nguyên vẹn nếu không cần. Các trường định danh vẫn có thể là dữ liệu nhạy cảm, phải áp retention và quyền đọc audit phù hợp.

### 28.3. Deny rate tăng chưa chắc là attack

Một rollout sai có thể khiến API mới thiếu role hợp lệ, tạo hàng nghìn DENY; kẻ tấn công cũng có thể dò resource ID. Cần kết hợp log, deploy events, traffic pattern và context trước khi kết luận.

### 28.4. Theo dõi cả quyền đã cấp mà ít dùng

Một role hiếm khi dùng `DELETE ALL` không thể được coi an toàn chỉ vì hiện chưa có cảnh báo. Access review có thể tìm permission thừa **trước khi** bị lạm dụng.

### 28.5. Audit phải khó sửa bởi chính chủ thể bị giám sát

Nếu một admin/worker có thể tự sửa hoặc xóa log ghi hành vi của họ, điều tra trở nên khó tin cậy. Có thể tách pipeline audit, quyền ghi append-only theo cơ chế phù hợp và storage/retention độc lập.

## 29. Ứng phó sự cố: cô lập, giảm quyền, khôi phục và đối soát

Xét tình huống credential của notification worker bị lộ.

### 29.1. Contain trước khi lan

Những hành động có thể cần theo playbook:

1. Xác định credential/identity và phạm vi quyền.
2. Tạm chặn/revoke credential liên quan.
3. Cô lập workload hoặc chặn egress bất thường.
4. Giữ bằng chứng/log theo quy trình điều tra.
5. Kiểm tra những API/secret mà principal có thể đã dùng.
6. Rotate/đổi credential liên quan và bảo đảm service hợp lệ có đường phục hồi.

Việc cụ thể và trình tự phụ thuộc mức độ nghiêm trọng; không nên xóa hết log hoặc “restart mọi server” rồi mất dấu vết trước khi đánh giá.

### 29.2. Credential leakage khác exploit code

Một secret bị lộ có thể được dùng từ nhiều nguồn, không chỉ instance đang chạy. Restart một pod **không vô hiệu hóa secret** nếu secret vẫn còn hiệu lực ở DB/KMS/API.

### 29.3. Phạm vi ảnh hưởng phải dựa trên quyền hiệu lực và bằng chứng

Đánh giá:

- Credential có quyền đọc những object nào?
- Có quyền tự cấp thêm role không?
- Network paths nào đã khả dụng?
- Có log những lần decrypt/export bất thường không?
- Key có dùng chung nhiều tenant không?
- Có bằng chứng dữ liệu bị đọc/đổi không?

Không nói “chỉ một pod bị lỗi nên chỉ một bản ghi có thể lộ” nếu pod giữ credential rộng.

### 29.4. Khôi phục chức năng không được mở lại toàn quyền

Sau khi rotate credential và sửa chính sách, service có thể được đưa trở lại với **identity/permissions mới đã kiểm tra**, không khôi phục wildcard admin chỉ để tránh downtime.

### 29.5. Bài học sau sự cố

Rà soát:

- Tại sao quyền thừa tồn tại?
- Vì sao đường lateral movement mở?
- Có lớp cách ly nào không hiệu lực thực tế?
- Có thể giảm ảnh hưởng bằng tenant-specific key/role/quota không?
- Thời gian phát hiện/thu hồi/khôi phục là bao lâu?
- Test nào có thể bắt lỗi này trước production?

## 30. Chính sách như mã nguồn: review, test và kiểm soát thay đổi

**Policy as code** giúp biểu diễn quyền thành cấu hình có version, review và kiểm thử, thay vì chỉ thao tác thủ công qua giao diện.

### 30.1. Một quy trình

~~~text
Business requirement
        |
        v
Policy draft (review)
        |
        v
Positive/negative tests
        |
        v
Approved change
        |
        v
Controlled rollout
        |
        v
Observe DENY/ALLOW and errors
        |
        v
Reconcile actual vs intended permissions
~~~

### 30.2. Có thể kiểm thử gì?

- Student A đọc tiến độ của A → ALLOW.
- Student A đọc tiến độ của B → DENY.
- Teacher T đọc điểm lớp được phân công → ALLOW.
- Teacher T sửa điểm lớp khác → DENY.
- Email worker gọi KMS sign → DENY.
- Grading worker thực thi truy vấn DDL → DENY.
- Token hết hạn → DENY.
- Principal không có tenant context đáng tin → DENY.
- Service version cũ không còn quyền → DENY.
- Quá tải quota tenant → từ chối/chờ theo policy, không làm nghẽn tenant khác.

### 30.3. Không chỉ kiểm thử “happy path”

Nhiều test suite chỉ chứng minh người dùng hợp lệ thao tác thành công; nhưng **PoLP đòi chứng minh người dùng không hợp lệ bị chặn**. Negative tests nên là phần bắt buộc của review quyền.

### 30.4. Effective permissions và drift

Một policy file đúng trong Git không có nghĩa quyền đang chạy đã khớp: có thể có role grants thủ công, secret cũ, resource policies hoặc inheritance khác.

Cần kiểm tra **deployed policy**, memberships, IAM trust relationships và quyền runtime thật. Drift detection nên cung cấp kết quả có thể xử lý.

### 30.5. Test bằng danh tính runtime, không bằng superuser

Nếu chạy integration test DB bằng superuser, RLS/column grants có thể bị bypass và test báo xanh sai. Test phải dùng principal/thông số thực như production, và cần test riêng cho owner/BYPASSRLS nếu chúng xuất hiện trong thiết kế.

### 30.6. Đo quyền được dùng, nhưng không tối ưu mù

Có thể dùng access logs để đề xuất thu quyền không sử dụng. Tuy nhiên quyền backup/incident vốn hiếm dùng nhưng vẫn cần theo nhiệm vụ. Hãy xác minh **hợp đồng business, chu kỳ hoạt động và trường hợp khẩn cấp** trước khi xóa.

## 31. Ca thiết kế xuyên suốt: nền tảng học tập có nhiều trường và worker chấm bài

Giả sử hệ thống phục vụ hai tenant `school-A` và `school-B`. Mỗi tenant có học viên, giáo viên, khóa học, bài nộp và điểm số riêng. Người học có thể gửi code để máy chấm. Hệ thống còn có worker email và dịch vụ ký chứng chỉ.

### 31.1. Những bất biến bảo mật

1. Học viên chỉ đọc/ghi thông tin đúng quyền của mình.
2. Giáo viên chỉ chấm và cập nhật điểm của lớp được phân công.
3. Worker chấm bài chỉ nhận input của job được giao và trả kết quả qua API hẹp.
4. Code do học viên nộp là **untrusted code**, không giữ DB/KMS credentials.
5. Worker email không được đọc mọi bảng điểm hoặc ký chứng chỉ.
6. Signing worker chỉ được yêu cầu ký dữ liệu đã hợp lệ theo policy.
7. school-A không thể truy cập dữ liệu school-B.
8. Tải đột biến một tenant không chiếm toàn bộ quota hệ thống.
9. Thay điểm production và sử dụng khóa ký có audit/approval theo policy.
10. Một worker bị chiếm không tự có quyền quản trị cluster.

### 31.2. Ranh giới kiến trúc

~~~text
                           Internet
                               |
                         [TLS Gateway]
                               |
                         [AuthN / AuthZ]
                               |
                +--------------+--------------+
                |                             |
         [Lesson API]                    [Grade API]
          lesson role                    grade role
                |                             |
          [Lesson DB]                    [Grade DB]
                                            |
                               RLS/constraints/audit
                                            ^
                                            |
                                   [Result Intake API]
                                            ^
                                            |
                                    [Grader Orchestrator]
                                            ^
                                            |
                                    [Sandbox / microVM]
                                     untrusted code
                                     NO DB or KMS secret

        [Notification Worker] ----------> [Mail provider]
        [Certificate Worker] -----------> [KMS signing key]
~~~

Sơ đồ chỉ là mô hình: tính an toàn thực tế cần được xác nhận bằng policy, isolation, credential, network và kiểm thử. Một nhãn “sandbox” không tự làm code không tin cậy trở nên an toàn.

### 31.3. Phân tách runner và orchestrator

Một learner có thể nộp chương trình vòng lặp vô hạn, ghi file tạm quá lớn hoặc cố truy cập mạng ngoài phạm vi. Thiết kế nên tách:

- **Trusted orchestrator:** xác thực job, lên lịch, áp thời hạn.
- **Runner:** xử lý input được giới hạn, không có secret mạnh, được cách ly theo threat model.
- **Result intake:** kiểm tra job ID, output schema, kích thước và kết quả.
- **Grade service:** xác thực state transition và ghi điểm theo transaction/audit.

Runner chỉ được xem **bài được giao** và những file cần để test. Nó không nên có host socket, DB password, secret khác tenant hay network egress không cần thiết.

### 31.4. Ma trận quyền áp dụng

| Principal | Cho phép đúng nhiệm vụ | Không cho |
| --- | --- | --- |
| Student A | Đọc/nộp bài của mình ở school-A | Đọc school-B, sửa điểm |
| Teacher A | Chấm lớp được phân công ở school-A | Sửa lớp khác |
| Lesson API | Đọc nội dung đã công bố theo tenant | Đọc private key |
| Grade API | Ghi điểm có validation, audit | Quản trị IAM |
| Grader orchestrator | Nhận job và kiểm tra result | Tự sửa policy sản phẩm |
| Runner | Chạy input trong sandbox có quota | DB/KMS/host socket |
| Notification | Đọc message cần gửi, gọi mail API | Đọc bảng điểm |
| Certificate worker | Ký chứng chỉ hợp lệ qua KMS | Export signing private key |
| Migration job | DDL theo release đã duyệt | Login runtime dài hạn |
| Auditor | Đọc audit theo policy | Xóa/sửa audit |

### 31.5. Một lượt chấm bài

1. Client gửi bài qua TLS; API xác thực learner.
2. API xác nhận quyền, lớp và thời hạn nộp.
3. Submission được lưu dưới tenant ID và khóa nghiệp vụ.
4. Orchestrator chỉ lấy job nó được phép xử lý.
5. Runner tách khỏi DB/KMS và chỉ có thư mục/code input được giao.
6. CPU/RAM/wall-time/process-count/output-byte/network được giới hạn.
7. Result intake không tin mọi trường do runner trả; đối chiếu job/identity/tenant.
8. Grade API xác minh trạng thái hợp lệ trước khi cập nhật điểm.
9. DB role/RLS giới hạn hàng/cột và audit thay đổi.
10. Notification chỉ nhận thông tin đủ để gửi, tránh mang plaintext không cần thiết.

### 31.6. Kịch bản: runner bị chiếm

Mục tiêu của thiết kế là code độc hại **không** có sẵn DB/KMS secret, không thấy volume của người khác, không gọi được internal admin/DB và không giữ job vô hạn. Kết quả runner gửi lên vẫn phải được kiểm tra, vì sandbox bảo vệ hạ tầng **không chứng minh kết quả chấm là đúng**.

### 31.7. Kịch bản: token email bị lộ

Nếu notification token chỉ được đọc queue gửi mail và gọi mail provider, phạm vi ảnh hưởng có thể được giới hạn theo queue/tenant/quota. Thu hồi/rotate token, kiểm tra event và tiếp tục hoạt động các API không phụ thuộc token ấy.

Tuy nhiên vẫn phải điều tra các email trong phạm vi worker có thể đã truy cập. Không được tuyên bố “không lộ gì” chỉ từ role hẹp.

### 31.8. Kịch bản: đổi tenant ID trong request

Learner school-A gọi `GET /schools/school-B/students/101/grades`. API phải từ chối nếu không có quyền. RLS có thể là lớp bổ sung nếu tenant context là nguồn đáng tin; không dùng body/URL tenant ID do client tự đặt làm căn cứ ủy quyền.

### 31.9. Kịch bản: một tenant quá tải

Một trường gửi quá nhiều submission có thể làm runner queue tăng và ăn hết CPU/DB connections. Dùng quota/độ ưu tiên/queue limit theo tenant, bounded retries, per-service bulkheads và cơ chế reject/queue-later rõ ràng để giảm ảnh hưởng tới trường còn lại.

### 31.10. Kịch bản: sửa điểm production khẩn cấp

Một quy trình có thể gồm: tạo ticket, chỉ rõ bản ghi/lý do, hai người có vai trò phù hợp phê duyệt, cấp quyền JIT, cập nhật qua grade service có transaction, ghi audit, tự thu hồi quyền. Break-glass cần giám sát và review sau khi dùng.

### 31.11. Metrics

- `authz_denied_total` theo action/tenant.
- `privileged_role_grants_total`.
- `kms_sign_calls_total` theo workload.
- `sandbox_limit_exceeded_total`.
- `queue_oldest_age_seconds`.
- `tenant_rate_limited_total`.
- `db_pool_wait_seconds`.
- `policy_drift_detected_total`.
- `revocation_propagation_delay_seconds`.

Không đưa private keys, access tokens, bài nộp hoặc toàn bộ điểm số vào nhãn metric/log; telemetry có thể là một kênh rò dữ liệu.

### 31.12. Tiêu chí đánh giá thành công

Thiết kế giảm blast radius khi **thử thực tế** thấy:

- Runner không gọi được DB hoặc host socket.
- Worker email không đọc được điểm hoặc gọi được KMS signing key.
- Request xuyên tenant bị từ chối ở mọi đường API.
- RLS test bằng runtime role đúng, không bị owner/superuser bypass trong đường ứng dụng.
- Email worker lỗi không làm cạn connection pool dành cho tiến độ.
- Quyền khẩn cấp hết hạn và có audit độc lập.

## 32. Ma trận kiểm thử quyền, cách ly và lỗi từng phần

### 32.1. Positive và negative access cases

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| A1 | Student A đọc tiến độ của mình | ALLOW |
| A2 | Student A sửa điểm của mình | DENY |
| A3 | Student A đọc tiến độ student B | DENY |
| A4 | Teacher A đọc điểm lớp được phân công | ALLOW |
| A5 | Teacher A sửa điểm lớp khác | DENY |
| A6 | Notification worker đọc toàn bộ `grades` | DENY |
| A7 | Notification worker gọi mail provider theo quota | ALLOW |
| A8 | Certificate signer ký dữ liệu đã duyệt bằng key phù hợp | ALLOW |
| A9 | Certificate signer export private key | DENY |
| A10 | Runtime API chạy `DROP TABLE` | DENY |
| A11 | Migration role thực hiện DDL trong cửa sổ hợp lệ | ALLOW |
| A12 | Token hết hạn/sai audience | DENY |
| A13 | Support JIT hết hạn vẫn sửa điểm | DENY |
| A14 | Learner tự đặt tenant ID thành tenant khác | DENY |

### 32.2. Isolation và quota cases

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| I1 | Runner cố đọc secret không mount | Không truy cập được |
| I2 | Runner kết nối DB nội bộ không cho phép | Network policy thực thi DENY |
| I3 | Runner yêu cầu capability không được cấp | Không được runtime cấp |
| I4 | Runner vượt memory limit | Runtime giới hạn theo policy |
| I5 | Runner tạo output vô hạn | Output/deadline/quota áp dụng |
| I6 | Email queue backlog kéo dài | Backpressure và giới hạn chờ hoạt động |
| I7 | Tenant vượt quota liên tục | Không lấy hết capacity tenant khác theo policy |
| I8 | Rotation secret khi service đang chạy | Credential cũ bị thu hồi đúng SLA |
| I9 | Policy engine không phản hồi | Không fail-open cho thao tác nhạy cảm |
| I10 | Audit storage lỗi | Hành vi đáp ứng yêu cầu audit, không bỏ qua âm thầm |

### 32.3. Ca quyền gián tiếp

Cần thử cả những đường **không có quyền đọc dữ liệu trực tiếp nhưng có quyền kiểm soát công cụ có quyền đọc**:

- Service có thể sửa deployment của API quyền mạnh không?
- Role có được quyền tự assume/assign sang role mạnh hơn không?
- CI job chạy PR chưa tin cậy có nhận secret production không?
- Pod có thể mount container runtime socket/host paths không?
- Principal có thể xóa audit về chính hoạt động của nó không?
- Một người có thể tạo, phê duyệt và thực thi cùng yêu cầu thay điểm không?

### 32.4. Kiểm thử database

1. Kết nối bằng role runtime, không dùng superuser để test RLS.
2. SELECT bảng được phép, kiểm tra đúng hàng/cột.
3. SELECT bảng không được phép, kiểm tra DENY.
4. Truy vấn school-A và school-B; thử thay tenant ID.
5. Kiểm tra session context không rò qua connection pool.
6. Kiểm tra owner, `BYPASSRLS` và view/`SECURITY DEFINER` không làm policy mất tác dụng.
7. Thử quyền ghi, DDL, transaction và query parameterization.
8. Xem cả hành vi khi policy engine/context không có giá trị.

### 32.5. Thu hồi và fault injection

- Thu hồi teacher assignment khi request đang chạy; đo hành vi/sai lệch trong phạm vi consistency của thiết kế.
- Đổi role nhưng token cũ còn sống; kiểm tra hạn và cách revoke.
- Lộ credential; rotate rồi kiểm tra kết nối cũ/mới.
- KMS không khả dụng; service không tự viết plaintext vào nơi cần mã hóa.
- Certificate hết hạn; client không tắt xác thực TLS.
- Một tenant tạo burst lớn; DB pool/queue giới hạn.
- Network partition; hệ thống không tự cấp quyền quản trị để “tự chữa”.
- Khôi phục backup; kiểm tra key, quyền, data consistency và audit theo quy trình.

### 32.6. Đọc kết quả kiểm thử cho đúng

Một HTTP 403 đúng **không chứng minh** hệ thống an toàn nếu cùng dữ liệu vẫn xuất hiện trong log hoặc backup không bảo vệ. Một NetworkPolicy chặn DB **không đủ** nếu container có volume chứa toàn bộ DB dump. Một service account thiếu quyền IAM trực tiếp **không đủ** nếu được sửa deployment của một service có quyền mạnh.

Test phải xét **mọi đường đến tài sản và các quyền hiệu lực**, không chỉ một endpoint hoặc một policy file.

## 33. Bài tập thực hành có đáp án và giải thích

Các bài tập giả định một nền tảng học tập có tenant, học viên, giáo viên, worker và DB như đã giới thiệu. Mỗi lời giải nêu **quy tắc phòng vệ**, không phải một lệnh chạy trực tiếp lên production.

### Bài 1. Đặc quyền tối thiểu là gì?

**Đề:** Worker gửi email chỉ cần gọi API gửi mail. Nó có cần quyền đọc toàn bộ bảng điểm và ký chứng chỉ không?

**Lời giải:** **Không.** PoLP yêu cầu quyền khớp nhiệm vụ. Worker chỉ nên có access tới message/template cần gửi và mail provider, không cần DB grade hoặc KMS signing key. Nếu bị chiếm, quyền dư có thể làm tăng blast radius.

### Bài 2. Xác thực có thay phân quyền không?

**Đề:** Học viên A đăng nhập thành công bằng MFA. A có tự được quyền đọc bài nộp của mọi học viên không?

**Lời giải:** **Không.** MFA/AuthN xác thực A là ai; **AuthZ** kiểm tra A có quyền đọc đúng object hay không. Tăng độ mạnh đăng nhập không thay quyền trên tài nguyên.

### Bài 3. Bốn thành phần của quyết định quyền

**Đề:** Xác định subject, object, action và context của yêu cầu “giáo viên T sửa điểm bài nộp S của lớp L ở school-A trong giai đoạn chấm”.

**Lời giải:** Subject = teacher T; object = submission/grade S; action = `grade:update`; context = tenant school-A, class L, assignment của T và trạng thái giai đoạn chấm. Thiếu context có thể cấp quyền quá rộng.

### Bài 4. Quyền chỉ đọc có thể gây hậu quả lớn không?

**Đề:** Một role chỉ có `SELECT` trên toàn bộ DB điểm. Có thể xem là an toàn vì không sửa dữ liệu không?

**Lời giải:** Không. Nó có **read blast radius rất lớn** và có thể rò thông tin cá nhân. Read-only là đặc tính về action, không phải chứng minh scope đủ hẹp.

### Bài 5. Mặc định từ chối

**Đề:** Một API mới ra đời, chưa có rule cho role `student`. Theo chính sách deny by default, API nên làm gì?

**Lời giải:** **Từ chối** cho tới khi có rule ALLOW hợp lệ. Tránh việc tài nguyên mới tự mở cho role rộng do bỏ sót policy.

### Bài 6. RBAC

**Đề:** Ba mươi giáo viên có cùng nhiệm vụ đọc điểm của lớp được phân công. RBAC giúp quản lý gì?

**Lời giải:** Gắn quyền nền với một **teacher role** thay vì cấu hình 30 tập permission thủ công. Nhưng rule vẫn cần giới hạn **lớp/tenant** bằng thuộc tính/quan hệ để không cho mọi giáo viên đọc mọi lớp.

### Bài 7. ABAC

**Đề:** Quyết định quyền phụ thuộc `teacher.tenant_id == grade.tenant_id`, `is_assigned` và trạng thái `grading_open`. Đây gần với mô hình nào?

**Lời giải:** **ABAC** vì quyết định dùng thuộc tính subject, resource và context. Phải bảo vệ nguồn các thuộc tính để client không tự đặt giá trị tùy ý.

### Bài 8. ReBAC

**Đề:** Quyền đọc điểm phụ thuộc quan hệ “T là giáo viên của lớp L”, được biểu diễn như cạnh trong đồ thị. Đây là mô hình gì?

**Lời giải:** **Relationship-Based Access Control (ReBAC)**. Quyền phát sinh từ một quan hệ; khi teacher ngừng phụ trách lớp, quan hệ/phép đánh giá phải được cập nhật.

### Bài 9. Capability

**Đề:** Một link có token không thể giả mạo cho phép tải đúng file `submission-123` trong 5 phút. Nó gần với khái niệm gì? Rủi ro nào vẫn còn?

**Lời giải:** Đây gần với **capability** có scope và lifetime hẹp. Nếu bearer token bị lộ trong 5 phút ấy, chủ thể khác có thể dùng trong phạm vi token; cần bảo vệ cách phân phối, expiry, audience và revocation.

### Bài 10. DAC và MAC

**Đề:** Một owner chia sẻ file cho nhóm theo ý mình; đồng thời hệ điều hành có policy bắt buộc chặn process mở một số đường dẫn. Phần nào là DAC, phần nào là MAC?

**Lời giải:** Owner tự cấp quyền chia sẻ thường theo mô hình **DAC**; policy bắt buộc do hệ thống áp đặt là **Mandatory Access Control**. Đừng nhầm MAC này với message authentication code.

### Bài 11. Separation of duties

**Đề:** Một giáo viên được vừa đề xuất vừa tự phê duyệt việc đổi điểm và xóa audit. Vì sao nguy hiểm?

**Lời giải:** Một chủ thể nắm trọn đường tạo–phê duyệt–thực thi–xóa dấu vết. Cần **tách nhiệm vụ**, hạn chế quyền sửa audit và ghi nhận lý do/người phê duyệt.

### Bài 12. JIT

**Đề:** Nhân viên chỉ cần quyền admin 20 phút mỗi tháng. Quyền admin vĩnh viễn có cần thiết không?

**Lời giải:** Thường **không**. Có thể dùng quyền **Just-in-Time** trong cửa sổ được duyệt, theo scope phù hợp và auto-expire; sau đó audit/review.

### Bài 13. Thu hồi role và token

**Đề:** Teacher T bị thu hồi quyền ở DB nhưng một JWT còn hiệu lực 1 giờ. Có chắc mọi API từ chối ngay không?

**Lời giải:** Không. Tùy PEP và cơ chế token, claim cũ có thể được chấp nhận tới expiry hoặc có introspection/revocation. Cần định nghĩa **SLA thu hồi**, short TTL/cache invalidation phù hợp.

### Bài 14. Quyền file `0600`

**Đề:** Một file key được đặt mode `0600` theo mô hình POSIX thông thường. Ai có quyền theo ba nhóm owner/group/other?

**Lời giải:** Owner có **read/write**; group và other không có quyền từ mode bits. Nhưng cần xét ACL, root/capability, mount, backup và quyền của process thực tế; mode này không bảo vệ trước mọi đường đọc.

### Bài 15. `chmod 777`

**Đề:** Service báo permission denied khi ghi thư mục. Có nên mở `777` ngay để sửa lỗi?

**Lời giải:** Không nên. Cần xác định UID/GID, ownership, mount/ACL và quyền cần. `777` mở rộng khả năng đọc/ghi/thực thi cho nhiều chủ thể, làm tăng rủi ro sửa dữ liệu và cấy file.

### Bài 16. cgroups và seccomp

**Đề:** Một container có memory limit 256 MiB. Nó có tự bị cấm gọi syscall không phù hợp không?

**Lời giải:** **Không** chỉ vì memory limit. cgroups giới hạn tài nguyên; **seccomp**/security policy kiểm soát một số syscall. Hai lớp giải quyết mục tiêu khác nhau.

### Bài 17. Container và VM

**Đề:** Hai container chạy trên cùng một Linux host có thường chia sẻ kernel không? Điều này có liên quan đến isolation không?

**Lời giải:** **Có** trong mô hình container Linux thông dụng. Container thường chia sẻ kernel host, còn VM thường có guest kernel riêng. Vì vậy cần đánh giá ranh giới phù hợp, nhất là khi xử lý code không tin cậy.

### Bài 18. Untrusted code runner

**Đề:** Worker chấm bài chạy code do học viên nộp. Nên mount toàn bộ thư mục chứa DB password để “dễ kết nối” không?

**Lời giải:** Không. Runner không cần quyền DB/KMS; nên dùng sandbox mạnh theo threat model, input/output hẹp, giới hạn CPU/RAM/time/network/filesystem, và trusted result intake.

### Bài 19. Read-only filesystem

**Đề:** Một container có `readOnlyRootFilesystem: true` nhưng vẫn giữ một cloud credential đủ đọc mọi bucket. Đã đạt PoLP chưa?

**Lời giải:** Chưa. Root FS read-only giảm một số rủi ro sửa file, nhưng credential quá rộng vẫn có thể bị dùng để đọc tài nguyên từ xa.

### Bài 20. Network egress

**Đề:** API chỉ cần gọi một DB, nhưng có quyền kết nối mọi IP trên Internet và mạng nội bộ. Vì sao nên giới hạn egress?

**Lời giải:** Một process bị chiếm có thể bị lợi dụng để giao tiếp với endpoint không cần thiết, kể cả dịch vụ quản trị hoặc nơi nhận dữ liệu. **Egress allowlist/segmentation** giảm khả năng lateral movement và exfiltration theo phạm vi thiết kế.

### Bài 21. TLS và authorization

**Đề:** Hai service gọi nhau qua mTLS hợp lệ. Có cần kiểm tra service A được phép truy cập dữ liệu tenant B không?

**Lời giải:** **Có.** mTLS xác thực peer ở tầng kênh, không tự cấp quyền thao tác mọi tài nguyên. Phải có application/IAM/DB authorization đúng.

### Bài 22. Workload identity

**Đề:** Ba service dùng chung một API key admin. Nếu chỉ một service bị chiếm, phải thu hồi thế nào?

**Lời giải:** Shared key làm khó cách ly: revoke có thể làm cả ba hỏng; giữ key khiến attacker vẫn có quyền rộng. Nên dùng **identity/credential riêng theo service**, short-lived token và role có scope tương ứng.

### Bài 23. Audience của token

**Đề:** Một access token được cấp cho API thông báo, nhưng được gửi tới grade API. Grade API có nên chấp nhận chỉ vì signature hợp lệ không?

**Lời giải:** **Không.** Cần kiểm tra `issuer`, `audience`, scope, expiry và các điều kiện của grade API. Một token ký đúng chưa đủ để dùng ở một resource server khác.

### Bài 24. PostgreSQL GRANT

**Đề:** `GRANT SELECT (student_id, final_score) ON learning.grade_reports TO report_reader` có tự lọc chỉ những hàng thuộc school-A không?

**Lời giải:** **Không.** Đó là giới hạn **cột**; cần row-level policy/view/đường query phù hợp để giới hạn hàng/tenant.

### Bài 25. RLS và table owner

**Đề:** Test RLS bằng owner của bảng rồi thấy đọc mọi tenant. Có thể kết luận RLS không bảo vệ role runtime không?

**Lời giải:** Chưa. Owner thường có thể bypass RLS theo mặc định ở PostgreSQL; cần kiểm tra `FORCE ROW LEVEL SECURITY` và các điều kiện khác. Quan trọng nhất là test **bằng role runtime thật**, không superuser/`BYPASSRLS`.

### Bài 26. RLS dùng tenant ID tùy ý

**Đề:** Một policy RLS đọc `current_setting('app.tenant_id')`, còn API chấp nhận SQL tùy ý do caller gửi. Đây có phải ranh giới tenant đủ an toàn không?

**Lời giải:** **Không.** Caller có thể cố thay session setting nếu được thực thi SQL tùy ý dưới role ấy. Cần nguồn identity/context tin cậy, giới hạn SQL, DB role riêng và defense-in-depth; không coi một GUC tự do là trust anchor.

### Bài 27. IDOR/BOLA

**Đề:** Student 101 đổi URL từ `/students/101/grades` thành `/students/102/grades` và xem được kết quả. Lỗi là gì?

**Lời giải:** **Broken Object-Level Authorization/IDOR**: server chỉ dựa vào ID đích mà không kiểm tra chủ thể có quyền đối với tài nguyên ấy. Phải kiểm tra theo object/tenant/relationship.

### Bài 28. TOCTOU

**Đề:** Teacher T được phân công lớp lúc API kiểm tra; trước khi API ghi, phân công đã bị thu hồi. Vì sao cần chú ý transaction/version?

**Lời giải:** Quyền thay đổi giữa **time of check** và **time of use**. Tùy yêu cầu, cần revalidation, transaction/lock/version hoặc SLA thu hồi chấp nhận rõ để tránh ghi dựa trên quyền cũ.

### Bài 29. Quyền KMS

**Đề:** Certificate worker cần tạo chữ ký nhưng không cần private key ở dạng byte. Nên cấp quyền export private key hay `Sign` theo policy?

**Lời giải:** Thường chỉ cấp **quyền yêu cầu ký** trên key phù hợp qua KMS/HSM. Vẫn cần validation dữ liệu được ký, quota, audit và hạn chế phạm vi; quyền `Sign` có thể bị lạm dụng nếu quá rộng.

### Bài 30. KEK và DEK

**Đề:** Một DEK dữ liệu của school-A bị lộ, nhưng DEK school-B khác và không thể truy cập từ A. Điều gì có thể kết luận?

**Lời giải:** Phạm vi giải mã **trực tiếp theo khóa bị lộ** có thể giới hạn ở dữ liệu dùng DEK ấy trong giả định. Không thể khẳng định tuyệt đối an toàn của B nếu attacker còn có đường leo thang, access khác hoặc KEK chung bị lộ.

### Bài 31. Multi-tenant

**Đề:** Một bảng `grades` chung có cột `tenant_id` nhưng API lấy tenant ID trực tiếp từ body client và dùng để lọc. Có đủ an toàn không?

**Lời giải:** Không. Client có thể đặt tenant ID của trường khác; server cần suy tenant từ identity/assignment tin cậy, kiểm tra target resource và bảo vệ bằng DB policy phù hợp.

### Bài 32. Kubernetes token

**Đề:** Một pod chỉ xử lý web không cần gọi Kubernetes API. Vì sao cân nhắc `automountServiceAccountToken: false`?

**Lời giải:** Giảm khả năng process bị chiếm lấy token Kubernetes API không cần thiết. Nhưng vẫn phải kiểm tra DB secrets, cloud identities, network và quyền khác trong pod.

### Bài 33. Kubernetes NetworkPolicy

**Đề:** Tạo NetworkPolicy default deny egress nhưng CNI không hỗ trợ NetworkPolicy. Có chắc traffic bị chặn không?

**Lời giải:** **Không.** Cần plugin/runtime thực thi policy, rồi test kết nối thực. NetworkPolicy YAML một mình không tạo bảo đảm nếu lớp thực thi vắng mặt hoặc traffic nằm ngoài phạm vi.

### Bài 34. CI/CD privilege

**Đề:** PR chưa duyệt chạy unit tests. Job ấy có cần production DB password và quyền deploy production không?

**Lời giải:** Không. Tách untrusted PR tests khỏi pipeline có credentials mạnh, bảo vệ artifact/deploy approval và chỉ cấp quyền theo từng giai đoạn.

### Bài 35. Quyền gián tiếp

**Đề:** Notification role không có quyền DB `SELECT` nhưng có thể sửa image của grade API vốn có quyền `SELECT`. Có thể coi notification role không thể ảnh hưởng DB không?

**Lời giải:** Không. Quyền deploy/update code là **đường leo thang gián tiếp**. Phải xét trust graph và effective permissions, không chỉ một action direct trên DB.

### Bài 36. Rate và concurrency limit

**Đề:** Giới hạn 30 request/giây có tự bảo đảm chỉ có tối đa 30 request đang chạy nếu một request mất 10 giây không?

**Lời giải:** **Không.** Rate limit đếm request theo thời gian; in-flight concurrency có thể tích lũy. Cần concurrency limit, bounded queue/deadline và quản lý retry riêng.

### Bài 37. Blast radius theo số bản ghi

**Đề:** Có 10 tenant, mỗi tenant 10.000 bản ghi. Credential C được phép đọc tất cả; credential D chỉ school-A. Trong mô hình chỉ xét quyền trực tiếp, phạm vi đọc tối đa lần lượt bao nhiêu?

**Lời giải:** C: **100.000 bản ghi**; D: **10.000 bản ghi**. Đây là upper bound **giả định các ranh giới được thực thi**, không phải ước lượng số bản ghi thực bị lộ hay tỉ lệ giảm rủi ro tổng thể.

### Bài 38. Audit

**Đề:** Một admin có thể sửa điểm và xóa audit log về chính hành động đó. Bảo đảm nào đang yếu?

**Lời giải:** **Separation of duties và audit integrity**. Cần giới hạn quyền sửa/xóa log, phân tách audit storage/owner và quy trình kiểm tra độc lập.

### Bài 39. Incident response

**Đề:** Cloud access key bị lộ nhưng bạn chỉ restart pod, không revoke key. Đã containment đủ chưa?

**Lời giải:** Không. Attacker có thể dùng key từ nơi khác khi nó còn hiệu lực. Cần revoke/rotate credential, điều tra phạm vi quyền và log, khôi phục service bằng identity mới theo playbook.

### Bài 40. Defense in depth

**Đề:** API có tenant check, nhưng DB runtime là superuser và network từ runner tới DB mở toàn bộ. Có thể tuyên bố đã có nhiều ranh giới độc lập không?

**Lời giải:** Không. API check là một lớp, còn DB và mạng đang quá rộng. Nên giảm DB role, áp RLS nếu phù hợp, chặn network không cần, tách runner không tin cậy và kiểm thử các đường trực tiếp/gián tiếp. **Defense in depth đòi ranh giới thực thi**, không phải nhiều nhãn trong sơ đồ.

## 34. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Đăng nhập được nghĩa là có quyền đọc mọi dữ liệu.” | Authentication khác authorization theo resource/action/context. |
| “Có MFA là đủ, không cần phân quyền.” | MFA bảo vệ đăng nhập, không tự kiểm tra quyền dữ liệu. |
| “Ẩn nút Xóa trên UI là chặn được API xóa.” | Server phải kiểm tra permission tại điểm thực thi. |
| “Chỉ SELECT thì không thể gây thiệt hại.” | Đọc dữ liệu nhạy cảm có thể tạo rò rỉ lớn. |
| “Cấp admin cho nhanh rồi thu hồi sau cũng là PoLP.” | Quyền phải đúng nhiệm vụ và thời điểm; quyền admin quá rộng tạo rủi ro trong cửa sổ ấy. |
| “Tạo thật nhiều role là tự an toàn.” | Cần effective permissions, scope và inheritance; role quá rộng vẫn nguy hiểm. |
| “RBAC tự giải quyết tenant scoping.” | RBAC cần kết hợp thuộc tính/quan hệ hoặc policy phù hợp để phân biệt tenant. |
| “Role và principal là cùng khái niệm.” | Principal là danh tính; role là nhóm quyền/chức năng được gán. |
| “Không có rule thì nên cho phép để tăng availability.” | Với thao tác nhạy cảm, nên deny by default/fail closed theo policy. |
| “Explicit deny luôn thắng mọi allow ở mọi sản phẩm.” | Quy tắc đánh giá policy tùy engine/provider; phải kiểm tra tài liệu. |
| “Một quyền có scope hẹp không cần kiểm tra lại.” | Scope có thể thay đổi theo tenant, owner, state, thời gian và assignment. |
| “Quyền đã được kiểm tra một lần là hợp lệ mãi.” | Role/quan hệ có thể đổi; xét token expiry, TOCTOU và revocation. |
| “Chỉ một người có role teacher là xem được mọi lớp.” | Phải giới hạn theo assignment và tenant. |
| “Đưa role vào JWT nghĩa mọi API đều phải tin không cần xác minh.” | Cần signature/issuer/audience/expiry và policy tại resource server. |
| “Một token bearer bị lộ vẫn an toàn vì không có password.” | Ai nắm bearer token hợp lệ có thể dùng quyền token trong phạm vi. |
| “Một tài khoản admin chung giúp audit rõ hơn.” | Shared account làm khó quy trách nhiệm, nên dùng identity riêng và elevation. |
| “Cấp quyền JIT thì không cần audit.” | JIT giảm thời gian quyền tồn tại, vẫn cần approval/log/review. |
| “Thu hồi một role là mọi cached token ngay lập tức vô hiệu.” | Cần cơ chế và SLA thu hồi token/session/cache. |
| “`chmod 777` là cách chuẩn sửa mọi permission denied.” | Nó cấp quyền rộng; sửa ownership/group/ACL đúng nguyên nhân. |
| “Chạy process không-root nghĩa không thể làm gì nguy hiểm.” | Process vẫn có các quyền dữ liệu, network và secret được cấp. |
| “seccomp là rate limit.” | seccomp giới hạn syscall; quota/cgroup quản lý tài nguyên. |
| “Cgroups ngăn đọc file ngoài quyền.” | Cgroups chủ yếu quản lý tài nguyên, không thay filesystem access control. |
| “Container là VM nên tuyệt đối không có shared-kernel risk.” | Container Linux thường chia sẻ kernel host; boundary tùy runtime/config. |
| “Container `privileged` vẫn cách ly tương đương container hạn chế.” | Privileged và host mounts có thể làm yếu ranh giới rất nhiều. |
| “Read-only root filesystem cấm mọi cách làm lộ dữ liệu.” | Nó không chặn network/API/DB khi process có quyền. |
| “Chỉ cần chroot hoặc prefix path là sandbox hoàn chỉnh.” | Cần xử lý symlink, race và ranh giới OS/VM phù hợp. |
| “Mở ingress ít cổng là đủ, không cần xét egress.” | Egress rộng có thể hỗ trợ lateral movement hoặc data exfiltration. |
| “Chỉ service nội bộ mới gọi được nên không cần AuthZ.” | Vị trí mạng không thay quyền nghiệp vụ; internal service cũng có thể bị chiếm. |
| “mTLS nghĩa service được đọc mọi bản ghi.” | mTLS xác thực kênh/peer, không quyết định quyền theo object. |
| “Một service account cho toàn cụm giúp dễ vận hành và không thêm rủi ro.” | Shared credential mở blast radius, khó rotation và audit. |
| “Short-lived credential không cần giới hạn scope.” | Trong thời hạn ngắn, token vẫn có thể gây hại lớn nếu quyền rộng. |
| “Role trong Kubernetes giới hạn user API của sản phẩm.” | Kubernetes RBAC chỉ điều khiển Kubernetes API, không tự phân quyền học viên. |
| “Tạo NetworkPolicy là chắc chắn mạng đã bị chặn.” | Cần CNI hỗ trợ và test dưới đường traffic cụ thể. |
| “`automountServiceAccountToken: false` ngăn mọi quyền cloud.” | Nó chỉ giảm một loại token mount; secret/IAM/network vẫn cần đánh giá. |
| “DB role có `SELECT` một số cột tự lọc đúng tenant.” | Column grant không tự là row-level authorization. |
| “RLS test bằng superuser xanh nghĩa policy cho runtime đúng.” | Superuser/owner/BYPASSRLS có thể bypass; test runtime principal. |
| “RLS dựa trên tenant setting do client tự điền là boundary đáng tin.” | Context có thể bị giả/thao tác; cần identity/policy tin cậy. |
| “Tham số hóa SQL thay luôn kiểm tra quyền.” | Parameter binding giúp chống injection, không tự giới hạn tenant/object. |
| “Một URL có ID bí mật là đủ bảo vệ điểm số.” | Resource ID không phải proof of authorization; cần object-level check. |
| “Nếu kiểm tra quyền đúng rồi thì thay đổi trạng thái sau đó không sao.” | TOCTOU/revocation có thể làm kết quả check cũ không hợp lệ. |
| “Chữ ký số và mã hóa giúp một service không cần IAM.” | Crypto bảo vệ các mục tiêu khác; quyền Sign/Decrypt vẫn phải giới hạn. |
| “Rewrap DEK giải quyết mọi trường hợp key compromise.” | Nếu DEK đã lộ, dữ liệu mã hóa bởi DEK ấy vẫn có nguy cơ. |
| “Dùng cùng key cho mọi tenant không ảnh hưởng blast radius.” | Một key bị lộ có thể ảnh hưởng nhiều tenant; key scope rất quan trọng. |
| “Mã hóa DB nghĩa admin DB không thể truy cập dữ liệu đã giải mã.” | Tùy lớp at-rest/field-level và quyền khóa/DB, admin vẫn có thể thấy plaintext. |
| “CI job chạy PR nào cũng cần prod credentials để kiểm thử sát thực.” | Untrusted PR code nên tách khỏi môi trường và secret production. |
| “Không có quyền SELECT trực tiếp là không thể làm lộ DB.” | Quyền sửa code/role/secret của service mạnh có thể tạo đường gián tiếp. |
| “Một tài khoản có quyền sửa policy của chính nó vẫn đạt PoLP.” | Quyền cấp lại đặc quyền có thể vượt ràng buộc trên action ban đầu. |
| “Rate limit giải quyết hết overload.” | Còn concurrency, queue, bytes, DB pool và retry storm. |
| “Nhiều replica nghĩa lỗi worker email không ảnh hưởng API khác.” | Có thể chung CPU, DB, queue, mạng hoặc dependency. |
| “10 tenant mỗi tenant 10.000 record, giới hạn quyền từ 100.000 xuống 10.000 nghĩa tổng rủi ro giảm đúng 90%.” | Chỉ là thay đổi upper bound theo một mô hình; probability/impact khác cần đánh giá riêng. |
| “Audit log ai cũng xóa được vẫn đáng tin.” | Audit integrity cần tách quyền và cơ chế bảo vệ. |
| “Restart pod bị lộ credential là đã thu hồi khóa.” | Secret còn hiệu lực có thể bị dùng từ nơi khác. |
| “Policy trong Git đúng thì production chắc chắn đúng.” | Cần kiểm tra drift, role inheritance và deployed effective permissions. |
| “Chỉ test thao tác ALLOW là đủ kiểm thử authorization.” | Cần negative tests cho đối tượng, tenant, action và context bị cấm. |
| “Nhiều lớp có cùng một nguồn tenant ID không tin cậy là defense in depth tốt.” | Cùng một sai lầm nguồn tin có thể xuyên qua tất cả lớp. |
| “Cách ly mạnh nghĩa có thể bỏ backup và incident response.” | Cần phòng vệ, phát hiện, containment, khôi phục và kiểm tra phục hồi. |

## 35. Checklist review quyền và giới hạn phạm vi ảnh hưởng

Checklist này phù hợp khi review một service, role hoặc thiết kế multi-tenant:

1. **Tài sản nhạy cảm nào nằm trong phạm vi?** Dữ liệu, khóa, chứng chỉ, tài nguyên compute?
2. **Principal được định danh cụ thể là ai?** Người dùng, process, service, CI job?
3. **Quyền nào thật sự cần cho nhiệm vụ hiện tại?**
4. **Action đã được tách nhỏ đủ chưa?** Read, write, export, sign, decrypt, grant, deploy?
5. **Resource scope đã giới hạn theo tenant/object/prefix/môi trường chưa?**
6. **Context và trạng thái nghiệp vụ ảnh hưởng quyết định thế nào?**
7. **AuthN/AuthZ có được thực hiện ở server, không chỉ UI không?**
8. **Có mặc định DENY khi thiếu quyền hoặc context không?**
9. **Đã kiểm tra policy combination/explicit deny của engine thực chưa?**
10. **Có ai đang giữ role admin/root/superuser khi không cần không?**
11. **Có role thừa kế hoặc group membership tạo quyền không mong muốn không?**
12. **Có SoD cho hành động nhạy cảm không?**
13. **Quyền hỗ trợ/bảo trì có thể cấp theo JIT và tự hết hạn không?**
14. **Break-glass có MFA, audit và quy trình review không?**
15. **Có phương án thu hồi token/credential/session đủ nhanh không?**
16. **Có tách user/service identities thay vì shared keys không?**
17. **Có tránh long-lived credentials trong source, image và CI logs không?**
18. **Token có issuer/audience/expiry/scope đúng không?**
19. **Process có chạy bằng UID/GID không đặc quyền phù hợp không?**
20. **Filesystem/volume có permission, mount mode và owner đúng không?**
21. **Có host mount, runtime socket hoặc privileged container không cần thiết không?**
22. **Linux capabilities có được giảm theo nhiệm vụ không?**
23. **seccomp/MAC sandbox có được áp và thử đúng runtime không?**
24. **Cgroups/quotas CPU, RAM, file, process count có phù hợp không?**
25. **Code không tin cậy có chạy trong sandbox đủ mạnh theo threat model không?**
26. **Runner có giữ DB/KMS credentials hoặc secret tenant khác không?**
27. **Network ingress có chỉ mở từ nguồn cần thiết không?**
28. **Network egress có chỉ cho tới destination cần thiết không?**
29. **CNI/firewall/NetworkPolicy có thực thi thật không?**
30. **Nội bộ có kiểm tra service identity và AuthZ, không chỉ tin vị trí mạng không?**
31. **SSRF/redirect/DNS/metadata path có được đánh giá không?**
32. **DB runtime role có tránh owner/superuser/DDL không?**
33. **Column/table grants có đúng mục đích không?**
34. **RLS hoặc logic tenant scoping có nguồn identity đáng tin không?**
35. **Đã thử RLS bằng role runtime thật và các trường hợp owner/bypass chưa?**
36. **Có kiểm tra quyền theo từng object để tránh IDOR/BOLA không?**
37. **Có xem xét TOCTOU sau khi thay role/assignment không?**
38. **Các API nhận tenant ID từ client có xác minh lại ownership không?**
39. **KMS/HSM chỉ cấp Sign/Decrypt/Unwrap đúng key/purpose không?**
40. **Có tách DEK/KEK và key scope nếu dữ liệu cần mã hóa không?**
41. **Có tránh một key dùng cho mọi tenant khi blast radius không chấp nhận được không?**
42. **Key rotation/backup/thu hồi/audit có kế hoạch không?**
43. **Có quyền gián tiếp để assume role, sửa IAM, deploy code mạnh không?**
44. **CI PR/untrusted code có bị tách khỏi production secrets/deploy không?**
45. **Artifacts có provenance, quyền ký và approval phù hợp không?**
46. **Queue, concurrency, rate, connection pool và retry có được giới hạn không?**
47. **Có quota/fairness theo tenant hoặc workload ưu tiên không?**
48. **Blast radius đã được phân tích theo dữ liệu, quyền, availability và thời gian chưa?**
49. **Có điểm lỗi chung khiến nhiều lớp/replica cùng mất tác dụng không?**
50. **Một lớp hỏng có lớp độc lập khác thật sự ngăn tác hại không?**
51. **Audit records có đủ subject, action, resource, decision và policy version không?**
52. **Có tránh log token, password, private key, plaintext nhạy cảm không?**
53. **Log/audit có quyền độc lập, retention và khả năng điều tra không?**
54. **Có metrics cho denied access, KMS calls, policy drift, quota và latency không?**
55. **Có access review định kỳ dựa trên effective permissions không?**
56. **Quy trình joiner–mover–leaver có thu hồi quyền cũ không?**
57. **Có playbook cho sự cố lộ credential hoặc xâm nhập workload không?**
58. **Restart có được phân biệt với revoke/rotate thật không?**
59. **Có phương án backup/restore để khôi phục dữ liệu hợp lệ không?**
60. **Có negative tests và fault injection xác nhận DENY/isolation đúng thực tế không?**

## 36. Bảng thuật ngữ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Principle of Least Privilege (PoLP)** | Chủ thể chỉ có quyền tối thiểu cần thiết cho công việc được phép |
| **Privilege** | Khả năng thực hiện thao tác được hệ thống kiểm soát |
| **Permission** | Quyền thao tác trên một tài nguyên/hành động được định nghĩa |
| **Principal/Subject** | Danh tính người dùng, process hoặc service được đánh giá quyền |
| **Resource/Object** | Dữ liệu, file, API, key, bucket hoặc tài nguyên được truy cập |
| **Action** | Read, write, delete, execute, sign, decrypt, deploy... |
| **Context** | Tenant, thời gian, owner, relationship, môi trường và điều kiện khác |
| **Scope** | Phạm vi tài nguyên, hành động, đối tượng hoặc thời gian mà quyền áp dụng |
| **AuthN/Authentication** | Xác minh danh tính chủ thể |
| **AuthZ/Authorization** | Kiểm tra chủ thể được phép làm gì trên tài nguyên nào |
| **Accounting/Audit** | Ghi nhận/đối soát hành động và quyết định quyền |
| **Default deny** | Từ chối khi chưa có quyền cho phép phù hợp |
| **Fail closed** | Không tự mở quyền khi không thể bảo đảm điều kiện an toàn |
| **Effective permissions** | Tập quyền thực tế sau khi kết hợp role, policy, group, inheritance... |
| **Role** | Nhóm nhiệm vụ/quyền có thể gán cho principal |
| **RBAC** | Role-Based Access Control |
| **ABAC** | Attribute-Based Access Control |
| **ReBAC** | Relationship-Based Access Control |
| **DAC** | Discretionary Access Control: cấp quyền theo người sở hữu/thẩm quyền được trao |
| **MAC (access control)** | Mandatory Access Control: chính sách bắt buộc của hệ thống |
| **Capability** | Bằng chứng/handle/token cấp quyền truy cập theo object/operation |
| **Bearer token** | Token người giữ có thể dùng theo phạm vi nếu đủ điều kiện |
| **Policy** | Quy tắc đánh giá cho phép/từ chối theo ngữ cảnh |
| **PAP** | Policy Administration Point, nơi quản lý chính sách |
| **PDP** | Policy Decision Point, nơi đánh giá quyết định |
| **PEP** | Policy Enforcement Point, nơi thực thi quyết định |
| **Separation of Duties (SoD)** | Phân chia những nhiệm vụ/quyền nhạy cảm giữa các chủ thể |
| **JIT access** | Cấp quyền tạm trong thời gian công việc cần |
| **JEA** | Just-Enough Administration: chỉ đủ thao tác quản trị được giao |
| **Standing privilege** | Quyền được cấp tồn tại thường xuyên |
| **Break-glass** | Cơ chế truy cập khẩn cấp có điều kiện và giám sát |
| **Privilege creep** | Quyền tích lũy theo thời gian khi đổi vai trò mà không thu hồi |
| **Privilege escalation** | Tăng quyền vượt mức vốn có qua đường hợp lệ/bị lạm dụng/lỗ hổng |
| **Lateral movement** | Di chuyển từ một thành phần đã xâm nhập sang thành phần khác |
| **Trust boundary** | Ranh giới mà identity, policy hoặc quyền truy cập phải được đánh giá |
| **Attack surface** | Tập điểm/hành vi có thể bị tương tác để gây tổn hại |
| **Attack path** | Chuỗi các quyền/phụ thuộc có thể dẫn tới tài sản mục tiêu |
| **Blast radius** | Phạm vi hậu quả tiềm năng của một lỗi/sự cố/xâm nhập |
| **Containment** | Hạn chế sự cố không lan thêm, thu hẹp phạm vi ảnh hưởng |
| **Defense in depth** | Nhiều lớp phòng vệ bổ sung để không phụ thuộc một điểm kiểm soát |
| **Isolation** | Cách ly tài nguyên/trạng thái/hành vi giữa các chủ thể hoặc workload |
| **Process** | Đơn vị thực thi có không gian địa chỉ và trạng thái OS riêng theo mô hình |
| **UID/GID** | Định danh user/group trong hệ Unix-like |
| **ACL** | Access Control List, danh sách/quy tắc quyền theo chủ thể |
| **POSIX mode bits** | Các bit quyền file theo owner/group/other |
| **Linux capability** | Một loại đặc quyền kernel được phân tách từ quyền superuser truyền thống |
| **seccomp** | Cơ chế giới hạn syscalls được process phép sử dụng |
| **SELinux/AppArmor** | Ví dụ cơ chế/chính sách MAC ở Linux |
| **Namespace** | Phân tách một số góc nhìn đối tượng OS giữa process |
| **cgroup** | Nhóm cơ chế kiểm soát và đo tài nguyên ở Linux |
| **Container** | Môi trường workload thường dùng namespaces/cgroups và runtime isolation |
| **Virtual Machine (VM)** | Môi trường ảo hóa thường có guest OS/kernel riêng trên hypervisor |
| **Sandbox** | Môi trường thực thi bị giới hạn bởi policy phù hợp threat model |
| **Host mount** | Gắn đường dẫn/tài nguyên host vào container/workload |
| **Read-only root filesystem** | Không cho ghi lên phần root filesystem của container theo cơ chế |
| **Network segmentation** | Phân tách/kiểm soát luồng kết nối giữa các vùng dịch vụ |
| **Ingress** | Lưu lượng đi vào một workload/network boundary |
| **Egress** | Lưu lượng đi ra khỏi workload/network boundary |
| **SSRF** | Server-Side Request Forgery, lạm dụng server để gọi nguồn không chủ ý |
| **Zero Trust** | Triết lý xác minh danh tính/quyền theo ranh giới, không chỉ dựa vị trí mạng |
| **mTLS** | Mutual TLS, cơ chế xác thực các peer ở tầng TLS khi cấu hình phù hợp |
| **Service account** | Danh tính được cấp cho workload/service để gọi hệ khác |
| **Workload identity** | Cơ chế định danh workload và cấp quyền/credential tương ứng |
| **IAM** | Identity and Access Management |
| **Role assumption** | Một principal nhận quyền của role khác theo trust/policy |
| **Kubernetes RBAC** | Quyền gọi Kubernetes API theo role/binding |
| **SecurityContext** | Trường cấu hình những lựa chọn bảo mật process/container/pod Kubernetes |
| **NetworkPolicy** | API Kubernetes định nghĩa ingress/egress được cho phép với pod theo selector |
| **CNI** | Cơ chế/plugin mạng container; khả năng thực thi NetworkPolicy tùy triển khai |
| **RLS** | Row-Level Security, policy giới hạn hàng truy cập trong DB |
| **BYPASSRLS** | Thuộc tính role PostgreSQL có thể bỏ qua row-level security |
| **IDOR/BOLA** | Lỗi kiểm tra quyền theo từng đối tượng/tài nguyên |
| **TOCTOU** | Time-of-check to time-of-use, trạng thái đổi sau kiểm tra trước sử dụng |
| **Multi-tenancy** | Một nền tảng phục vụ nhiều khách hàng/nhóm tenant |
| **Tenant isolation** | Ranh giới quyền và tài nguyên giữa các tenant |
| **KMS** | Key Management Service, quản lý/quy định sử dụng khóa |
| **HSM** | Hardware Security Module, thiết bị/phạm vi bảo vệ thao tác khóa phù hợp |
| **DEK** | Data Encryption Key, khóa mã hóa dữ liệu |
| **KEK** | Key Encryption Key, khóa bảo vệ DEK |
| **Secret** | Thông tin nhạy cảm như token/password/key cần bảo vệ |
| **Credential rotation** | Thay thông tin xác thực/khóa và chuyển hệ dùng theo policy |
| **Credential revocation** | Vô hiệu hóa credential/quyền theo phạm vi có thể |
| **CI/CD** | Tích hợp và phân phối/triển khai liên tục theo pipeline |
| **Supply-chain security** | Bảo vệ nguồn code, dependency, build, artifact và deployment |
| **Artifact provenance** | Thông tin về nguồn/quá trình tạo artifact |
| **Policy as code** | Biểu diễn chính sách thành cấu hình có version/review/test |
| **Configuration drift** | Khác biệt giữa policy/cấu hình dự định và đang chạy |
| **Resource quota** | Hạn mức tài nguyên cho workload/tenant |
| **Rate limit** | Giới hạn request trên đơn vị thời gian |
| **Concurrency limit** | Giới hạn số việc đang hoạt động đồng thời |
| **Bounded queue** | Hàng đợi giới hạn backlog theo số lượng/byte/retention |
| **Backpressure** | Điều hòa nguồn phát khi nơi xử lý không theo kịp |
| **Bulkhead isolation** | Chia capacity để hạn chế lỗi một nhóm việc lan sang nhóm khác |
| **Common-mode failure** | Một nguyên nhân chung làm nhiều thành phần bị ảnh hưởng |
| **Audit integrity** | Đảm bảo bản ghi kiểm toán không bị tùy tiện sửa/xóa theo policy |
| **Positive test** | Thử trường hợp được phép để xác nhận ALLOW đúng |
| **Negative test** | Thử trường hợp không được phép để xác nhận DENY đúng |
| **Fault injection** | Chủ động tạo lỗi có kiểm soát để kiểm thử hành vi hệ thống |
| **Incident response** | Quy trình phát hiện, cô lập, điều tra, phục hồi và rút kinh nghiệm |

## 37. Tổng kết: giới hạn quyền, tạo ranh giới, giảm thiệt hại

Một hệ thống bảo mật tốt không chỉ dựa vào việc “không ai biết mật khẩu”. Nó thừa nhận **code có thể có lỗi, credential có thể bị lộ, một worker có thể bị chiếm và một thành phần có thể quá tải**.

**Đặc quyền tối thiểu** đòi mỗi identity chỉ có quyền đúng chức năng, đúng resource, đúng tenant và thời điểm. Cấp một role `admin` rộng chỉ để tránh thông báo permission denied làm tăng những gì kẻ tấn công có thể làm nếu role ấy bị lộ.

**Cách ly** dựng những ranh giới ở nhiều tầng: process/user, filesystem, seccomp/capabilities, container/VM, network, DB roles/RLS, service identities và quản lý khóa. Các tầng giải quyết những vấn đề khác nhau; container không thay DB authorization, TLS không thay object-level authorization, và cgroup không thay filesystem permission.

**Giới hạn blast radius** nhìn cả ảnh hưởng về **dữ liệu, quyền điều khiển, khả năng phục vụ và thời gian**. Một worker email không cần biết khóa ký chứng chỉ; một runner chấm code không cần được mở mạng tới DB; một trường học không cần được cấp quyền đọc điểm của trường khác. Khi có sự cố, quyền hẹp, segmentation, quota, audit và khả năng thu hồi giúp cô lập rồi phục hồi.

Các nguyên tắc vận hành then chốt:

- Mặc định **từ chối** khi không có quyền được xác nhận.
- Cấp quyền theo **tài nguyên và nghiệp vụ**, không chỉ theo tên role.
- Tách **đường trực tiếp** và **đường leo thang gián tiếp**, nhất là quyền deploy, assume role, đọc secret và thay policy.
- Áp **defense in depth** bằng những lớp có giả định/nguồn tin thực sự độc lập.
- Dùng **JIT, rotation, review, audit và kiểm thử phủ định** để quyền không tích lũy vĩnh viễn.
- Giới hạn **tài nguyên và overload** cùng lúc với quyền đọc/ghi dữ liệu.
- Khi incident xảy ra, **thu hồi credential và containment thật** quan trọng hơn chỉ restart process.

Bốn câu hỏi cuối cùng khi thiết kế một thành phần:

1. **Thành phần này thật sự cần làm việc gì, lên dữ liệu nào và trong bao lâu?**
2. **Nếu code/credential của nó bị chiếm, attacker có thể làm gì trực tiếp và gián tiếp?**
3. **Ranh giới OS, network, DB, tenant và KMS nào vẫn ngăn được tác hại ấy?**
4. **Khi lỗi đã xảy ra, có giới hạn ảnh hưởng, phát hiện, thu hồi và khôi phục được không?**

**Nguyên tắc kết thúc:** “Chỉ cấp quyền cần thiết, thực thi trong ranh giới phù hợp và thiết kế sao cho một sự cố cục bộ không tự trở thành sự cố toàn hệ thống.”
