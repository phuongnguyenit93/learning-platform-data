# Least privilege là gì?

## 1. Tại sao “chỉ cấp quyền cần thiết” lại là quyết định thiết kế?

Một nền tảng học tập có ba nhóm người dùng: học viên, giảng viên và quản trị viên. Để triển khai nhanh chức năng xem điểm, nhóm phát triển cho mọi tài khoản đã đăng nhập quyền đọc bảng `grades`. Giao diện chỉ hiển thị điểm của người dùng hiện tại nên kiểm thử chức năng cơ bản đều thành công.

Nhưng nếu học viên gọi trực tiếp API với `studentId` của người khác, họ có thể nhận điểm ngoài phạm vi được phép. Nếu dịch vụ gửi thông báo cũng dùng tài khoản cơ sở dữ liệu có quyền đọc và sửa toàn bộ bảng điểm, khi dịch vụ này bị xâm nhập, kẻ tấn công có thể gây tác động lớn hơn hẳn nhiệm vụ gửi thông báo.

Hai trường hợp khác nhau nhưng có một nguyên nhân chung: **quyền được cấp rộng hơn nhu cầu thực tế**.

**Least privilege (nguyên tắc đặc quyền tối thiểu)** yêu cầu mỗi danh tính hoặc thành phần chỉ có **những quyền cần thiết**, trên **đúng tài nguyên**, để thực hiện **các hành động được giao**, trong **bối cảnh và khoảng thời gian phù hợp**. Mặc định không có quyền, và quyền bổ sung phải có lý do rõ ràng.

Đây là một nguyên tắc của **secure design**: giới hạn đường mà người dùng hoặc thành phần có thể đi tới tài sản, giảm hậu quả khi tài khoản bị lộ, phần mềm gặp lỗi hoặc một thành phần bị chiếm quyền. Bài học nằm trong chương **Least privilege**, thuộc module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, cùng các nguyên tắc liên quan như **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, **ranh giới tin cậy** và **giảm bề mặt tấn công**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích least privilege, phân biệt với xác thực, phân quyền, phân tách nhiệm vụ và “chỉ cần đăng nhập”.
2. Phân tích quyền theo **ai – làm gì – trên tài nguyên nào – trong phạm vi nào – khi nào**.
3. Nhận biết quyền dư thừa ở người dùng, API, danh tính dịch vụ, cơ sở dữ liệu, hạ tầng và pipeline.
4. Thiết kế cấp quyền tối thiểu với RBAC, ABAC, kiểm tra quyền theo đối tượng, quyền tạm thời và mặc định từ chối.
5. Đề xuất cách kiểm thử, giám sát và rà soát để tránh quyền mở rộng theo thời gian.

## 2. Định nghĩa chính xác: tối thiểu về quyền, phạm vi và thời gian

Một phát biểu ngắn gọn là:

> Một tác nhân chỉ được thực hiện những thao tác cần thiết cho công việc được phê duyệt, trên đúng đối tượng, trong đúng phạm vi và trong khoảng thời gian cần thiết.

Thực tế có ít nhất năm chiều cần giới hạn:

| Chiều | Câu hỏi thiết kế | Ví dụ |
| --- | --- | --- |
| **Chủ thể (subject/principal)** | Ai hoặc thành phần nào sử dụng quyền? | Giảng viên A; worker xuất báo cáo; tài khoản triển khai |
| **Hành động (action)** | Được đọc, tạo, cập nhật, xóa, cấp quyền hay quản trị? | `grades:read` nhưng không có `grades:write` |
| **Tài nguyên (resource)** | Được thao tác trên đối tượng nào? | Chỉ lớp X, không phải toàn bộ lớp học |
| **Điều kiện/phạm vi (context/scope)** | Thuộc tenant, tổ chức, môi trường, trạng thái nghiệp vụ nào? | Chỉ dữ liệu trường A, trong lớp đang phụ trách |
| **Thời gian (time)** | Quyền có hiệu lực trong bao lâu và thu hồi khi nào? | Quyền xuất báo cáo trong thời gian giảng viên được phân công |

Một quyết định quyền có thể biểu diễn về mặt khái niệm:

```text
ALLOW nếu và chỉ nếu:
  subject được xác thực
  AND action nằm trong quyền được cấp
  AND resource thuộc phạm vi được phép
  AND các điều kiện nghiệp vụ/bối cảnh thỏa mãn
  AND quyền còn hiệu lực
Ngược lại: DENY
```

Đây là cách diễn giải yêu cầu; hiện thực thực tế còn phải xử lý tình huống không xác minh được quyền, chính sách thay đổi và phụ thuộc bị lỗi. Với thao tác nhạy cảm, **không xác minh được quyền không tương đương với `ALLOW`**.

### “Tối thiểu” không có nghĩa “càng ít càng tốt bằng mọi giá”

Nếu tài khoản giảng viên không thể xem điểm lớp mình phụ trách, hệ thống không đáp ứng nhiệm vụ. Least privilege là cấp **đủ quyền để hoàn thành công việc hợp lệ**, đồng thời loại bỏ phần thừa. Quyền quá hẹp có thể khiến nhân sự tìm đường vòng (ví dụ dùng chung tài khoản quản trị), tạo ra rủi ro mới.

Vì vậy cần bắt đầu từ **nhu cầu nghiệp vụ đã được xác định**, rồi thiết kế quyền cụ thể, có cơ chế yêu cầu quyền bổ sung khi thực sự cần.

## 3. Least privilege giải quyết những rủi ro nào?

### 3.1. Giảm phạm vi tác động khi một danh tính bị lộ

Giả sử token của dịch vụ gửi email bị lộ. Nếu token chỉ cho phép gửi email theo mẫu và đọc hàng đợi thông báo, tác nhân trái phép không thể dùng token đó để cập nhật điểm hoặc xóa người dùng. Nếu token có quyền quản trị toàn hệ thống, cùng một sự cố ban đầu có thể kéo theo thiệt hại lớn.

Phạm vi hậu quả của một thành phần bị xâm nhập thường được gọi là **blast radius**. Least privilege không bảo đảm ngăn được xâm nhập ban đầu nhưng giúp giới hạn những gì kẻ tấn công có thể làm sau đó.

### 3.2. Giảm truy cập trái phép do lỗi ứng dụng

Một lỗi bỏ kiểm tra quyền ở API có thể làm lộ dữ liệu. Nếu lớp dữ liệu và danh tính dịch vụ được ràng buộc phạm vi phù hợp, tác động của lỗi có thể bị thu hẹp. Đây là một ứng dụng của **phòng vệ chiều sâu**, dù kiểm soát ở cơ sở dữ liệu không thay thế kiểm tra quyền nghiệp vụ tại API.

### 3.3. Ngăn đặc quyền tăng dần theo thời gian

Quyền thường được cấp để giải quyết một nhu cầu ngắn hạn nhưng không được thu hồi sau đó. Sau vài tháng, tài khoản có thể tích lũy quyền vào dự án cũ, môi trường khác hoặc dữ liệu không còn liên quan. Hiện tượng này được gọi là **privilege creep**. Least privilege phải được duy trì qua việc rà soát và thu hồi định kỳ, không chỉ áp dụng ở lúc tạo tài khoản.

### 3.4. Hạn chế thao tác nhầm và thay đổi ngoài ý muốn

Quyền dư thừa không chỉ hữu ích cho kẻ tấn công. Một kỹ sư định xem log nhưng có quyền xóa dữ liệu production có thể vô tình gây gián đoạn. Tách quyền đọc, ghi, triển khai, phê duyệt và quản trị giúp giảm lỗi vận hành.

### 3.5. Bảo vệ ranh giới giữa các tổ chức

Trong nền tảng nhiều tenant, tài khoản hợp lệ thuộc trường A không được mặc định đọc tài nguyên trường B. Dù các tenant dùng chung API và cơ sở dữ liệu, quyền vẫn phải gắn với phạm vi sở hữu thực tế.

| Rủi ro | Quyền cấp quá rộng | Cách giới hạn |
| --- | --- | --- |
| Học viên xem điểm người khác | Mọi người đăng nhập đều có `grades:read_all` | Quyền xem điểm của chính mình, sau khi công bố |
| Giảng viên xuất điểm lớp khác | `exportGrades` trên mọi `courseId` | Chỉ lớp còn được phân công và trong đúng tenant |
| Worker lỗi làm thay đổi điểm | Worker có cả quyền đọc và sửa điểm | Chỉ quyền đọc dữ liệu cần xuất và ghi báo cáo |
| Token CI bị lộ | Token có quyền quản trị toàn bộ cloud | Danh tính triển khai theo môi trường, tài nguyên và tác vụ |
| Nhân sự nghỉ dự án vẫn xem dữ liệu | Quyền tĩnh không có hạn hoặc không được thu hồi | Thu hồi khi thay đổi vai trò và rà soát định kỳ |

## 4. Phân biệt xác thực, phân quyền và đặc quyền tối thiểu

Ba khái niệm liên quan nhưng trả lời những câu hỏi khác nhau:

- **Authentication (xác thực):** Ai đang đưa ra yêu cầu? Ví dụ kiểm tra phiên, mật khẩu, MFA hoặc token.
- **Authorization (ủy quyền/phân quyền):** Danh tính đó có được thực hiện hành động trên tài nguyên cụ thể không?
- **Least privilege:** Những quyền nào nên được cấp và thực thi để đủ đáp ứng nhu cầu với phạm vi nhỏ nhất phù hợp?

Ví dụ, xác thực xác định người gọi là giảng viên A. Phân quyền kiểm tra A có quyền `exportGrades` trên lớp X. Least privilege yêu cầu A chỉ được cấp quyền này khi còn phụ trách X, không tự động áp dụng cho lớp Y và không bao gồm quyền sửa điểm.

**MFA không thay thế least privilege.** MFA làm giảm một số rủi ro chiếm tài khoản; tài khoản đã xác thực mạnh nhưng có quyền quá rộng vẫn có thể gây thiệt hại lớn nếu bị lạm dụng hoặc thao tác nhầm.

**RBAC không tự động bảo đảm least privilege.** Một vai trò tên `teacher` nhưng có quyền `read_all_grades` trên mọi tenant vẫn vượt quá nhu cầu. Cần xem **nội dung, đối tượng và phạm vi** của quyền, không chỉ tên vai trò.

## 5. Thiết kế quyền cho người dùng: từ vai trò tới đối tượng

### 5.1. Lập ma trận quyền trước khi viết API

Giả sử hệ thống có các hành động `viewOwnGrade`, `viewClassGrades`, `exportClassGrades` và `editGrades`.

| Chủ thể | Điểm cá nhân | Xem điểm cả lớp | Xuất bảng điểm | Sửa điểm |
| --- | --- | --- | --- | --- |
| Học viên | Điểm **của mình** khi được công bố | Không | Không | Không |
| Giảng viên | Theo phạm vi lớp phụ trách | Lớp đang được phân công | Lớp đang được phân công | Chỉ khi nghiệp vụ cho phép, trong phạm vi được cấp |
| Quản lý đào tạo | Trong đơn vị quản lý | Lớp thuộc đơn vị được cấp | Theo nhiệm vụ được phê duyệt | Không mặc định |
| Dịch vụ gửi thông báo | Dữ liệu tối thiểu để gửi thông báo | Không | Không | Không |

Một ô ghi “có” là chưa đủ. Phải giải thích **có đối với tài nguyên nào**, dựa trên quan hệ nào và khi nào quyền hết hiệu lực. Ma trận giúp nêu yêu cầu nhưng API vẫn cần thực thi điều kiện theo từng tài nguyên.

### 5.2. RBAC, ABAC và quyền theo quan hệ

Các mô hình có thể bổ trợ nhau:

| Mô hình | Cách ra quyết định | Điểm mạnh | Điểm cần chú ý |
| --- | --- | --- | --- |
| **RBAC** (Role-Based Access Control) | Vai trò được gán tập quyền | Dễ biểu đạt quyền theo nhiệm vụ như `teacher`, `student` | Vai trò quá rộng hoặc quá nhiều vai trò có thể gây khó quản lý |
| **ABAC** (Attribute-Based Access Control) | Xét thuộc tính người dùng, đối tượng và bối cảnh | Diễn đạt tenant, trạng thái, tổ chức, thời gian và điều kiện chi tiết | Cần bảo đảm thuộc tính lấy từ nguồn tin cậy và chính sách dễ kiểm chứng |
| **Quyền dựa trên quan hệ** | Quyền phụ thuộc quan hệ giữa người dùng và đối tượng | Phù hợp với “giảng viên đang phụ trách lớp X” | Phải duy trì quan hệ chính xác khi phân công thay đổi |

Ví dụ, kết hợp vai trò và quan hệ:

```text
Cho phép exportGrades(actor, course) khi:
  actor.role = TEACHER
  AND actor.tenantId = course.tenantId
  AND actor đang được phân công giảng dạy course
  AND trạng thái phân công còn hiệu lực
```

Người gọi gửi lên `courseId` chỉ để định danh tài nguyên. Vai trò, tenant và phân công phải được xác minh từ ngữ cảnh và dữ liệu máy chủ có thẩm quyền; không tin giá trị `role=teacher` hay `tenantId=A` tự khai trong request.

### 5.3. Phân biệt leo thang quyền theo chiều dọc và chiều ngang

- **Vertical privilege escalation:** học viên thực hiện thao tác dành cho quản trị viên, chẳng hạn tạo tài khoản hoặc sửa chính sách quyền.
- **Horizontal privilege escalation:** học viên xem dữ liệu học viên khác, hoặc giảng viên xem dữ liệu lớp khác dù cùng loại vai trò.

Chặn leo thang chiều dọc bằng kiểm tra vai trò mà bỏ qua điều kiện tài nguyên vẫn để lại lỗi chiều ngang. Least privilege phải bao phủ cả hai.

## 6. Từ nguyên tắc tới thực thi tại API

### 6.1. Ví dụ dễ sai

```ts
// PHẢN VÍ DỤ — kiểm tra đăng nhập chưa đủ.
app.get("/api/courses/:courseId/grades", requireLogin, async (req, res) => {
  const grades = await gradeRepo.findByCourseId(req.params.courseId);
  return res.json(grades);
});
```

API này không xác minh người gọi có quyền đọc điểm lớp tương ứng. Nếu client đổi `courseId`, quyền truy cập có thể vượt phạm vi.

### 6.2. Ví dụ thiết kế với quyền theo tài nguyên

```ts
// Pseudocode minh họa; hàm, kiểu và xử lý lỗi phụ thuộc ứng dụng thực.
app.get("/api/courses/:courseId/grades", requireLogin, async (req, res) => {
  const actor = req.authenticatedPrincipal;

  // Tenant lấy từ danh tính đã được xác thực, không lấy từ query/body.
  const course = await courseRepo.findInTenant(
    req.params.courseId,
    actor.tenantId
  );
  if (!course) return res.sendStatus(404);

  const decision = await policy.evaluate({
    actor,
    action: "viewClassGrades",
    resource: course
  });

  if (decision === "DENY") return res.sendStatus(403);
  if (decision !== "ALLOW") return res.sendStatus(503);

  const grades = await gradeRepo.findForAuthorizedScope({
    tenantId: actor.tenantId,
    courseId: course.id,
    viewerId: actor.id,
    action: "viewClassGrades"
  });
  return res.json(grades);
});
```

Điều quan trọng là:

1. Danh tính phải được xác thực **trước** khi lấy thuộc tính để ra quyết định.
2. Tài nguyên được tìm trong đúng tenant; một ID hợp lệ không tự chứng minh quyền.
3. Policy xét hành động trên **tài nguyên cụ thể**, không chỉ vai trò toàn cục.
4. Truy vấn dữ liệu tiếp tục giới hạn phạm vi như một lớp bảo vệ bổ sung.
5. Khi không xác minh được quyền, API **không** tự chuyển thành `ALLOW`.

Ví dụ chỉ mô tả một endpoint. Đường tải CSV, API tìm kiếm, tác vụ nền và endpoint quản trị truy cập cùng dữ liệu phải áp dụng kiểm soát tương ứng. Một kiểm tra ở giao diện không bảo vệ được người dùng gọi API trực tiếp.

### 6.3. Quyền nhỏ cần được đặt tên rõ

Thay vì cấp `grades:*` cho mọi giảng viên, có thể xác định các quyền:

```text
grades:view-own
grades:view-class
grades:export-class
grades:edit-class
grades:approve-change
grades:manage-policy
```

Tên quyền là ví dụ khái niệm. Mỗi quyền cần quy định đối tượng, điều kiện và nơi kiểm tra. `grades:view-class` chưa đủ an toàn nếu không xác định **lớp nào**.

## 7. Đặc quyền tối thiểu cho dịch vụ, cơ sở dữ liệu và hạ tầng

Các service account, workload và pipeline cũng là chủ thể có thể bị chiếm quyền. Chúng thường hoạt động tự động nên quyền dư thừa có thể gây tác động rộng mà không cần tương tác người dùng.

### 7.1. Service-to-service: mỗi thành phần có danh tính và quyền riêng

Giả sử nền tảng có dịch vụ thông báo, dịch vụ xuất báo cáo, dịch vụ chấm điểm và dịch vụ quản lý người dùng. Không nên cho tất cả dùng chung một tài khoản quản trị.

```mermaid
flowchart LR
    API["API: kiểm tra quyền người dùng"] -->|"Job đúng tenant/lớp"| Q[("Hàng đợi export")]
    Q --> W["Export worker"]
    W -->|"Đọc dữ liệu được giới hạn"| G[("Nguồn dữ liệu điểm")]
    W -->|"Ghi báo cáo vào vùng riêng tư"| O[("Kho đối tượng")]
    N["Notification worker"] -->|"Đọc dữ liệu thông báo tối thiểu"| M[("Hàng đợi thông báo")]
    N -.->|"Không có quyền sửa điểm"| G
```

Một dịch vụ chỉ nên có quyền gọi những API, đọc những hàng đợi và truy cập những tài nguyên cần thiết. **Xác thực giữa dịch vụ** xác định workload đang gọi; **ủy quyền giữa dịch vụ** xác định workload được làm gì. Dùng kết nối nội bộ hoặc mTLS không tự động thay thế kiểm tra quyền.

### 7.2. Phân quyền trong cơ sở dữ liệu

Một tài khoản chỉ đọc báo cáo không cần quyền tạo bảng, xóa dữ liệu, thay đổi schema hoặc cấp quyền cho người khác. Tách các danh tính cho **migration**, **đọc báo cáo**, **cập nhật điểm** và **quản trị** nếu mô hình vận hành yêu cầu.

Ví dụ minh họa với một cơ sở dữ liệu quan hệ:

```sql
-- Ví dụ SQL mang tính khái niệm; cần đối chiếu hệ quản trị
-- và chính sách dữ liệu thực tế trước khi dùng.
GRANT SELECT ON reporting.approved_grade_view TO export_reader;
```

Lệnh `GRANT SELECT` này **chỉ giới hạn loại thao tác**, chưa bảo đảm dữ liệu giữa các tenant được cách ly. `approved_grade_view` và kết nối thực tế phải thực thi ràng buộc tenant/lớp phù hợp. Có thể cân nhắc row-level security hoặc một cơ chế kiểm soát ở lớp dữ liệu, nhưng cần kiểm tra cách lấy ngữ cảnh tenant, pooling kết nối và quyền bỏ qua chính sách. Không cấp quyền rộng rồi chỉ dựa vào quy ước “worker sẽ không truy vấn nhầm”.

### 7.3. Danh tính hạ tầng và quyền cloud

Một danh tính dùng để ghi báo cáo chỉ cần thao tác trên bucket và prefix phù hợp; nó không cần quyền tạo IAM user, sửa chính sách mạng hay đọc mọi bucket. Với tài nguyên cloud:

- Chỉ định hành động cần thiết thay vì wildcard rộng.
- Giới hạn `Resource`, môi trường, nhãn và điều kiện nếu nền tảng hỗ trợ.
- Tách danh tính workload khỏi tài khoản điều hành.
- Ưu tiên thông tin xác thực ngắn hạn/cấp theo workload khi phù hợp, thay vì khóa cố định dùng chung.
- Kiểm soát cả quyền **cấp tiếp quyền** hoặc **đóng vai danh tính khác**, vì những quyền này có thể làm mất tác dụng của chính sách hẹp ban đầu.

Ví dụ về **ý định chính sách** (không phải JSON IAM có thể áp dụng trực tiếp):

```yaml
principal: report-export-worker
allow:
  - action: grades.read-for-authorized-job
    resource: authorized-course-scope
  - action: object.write
    resource: private-report-prefix
deny-by-absence:
  - grades.edit
  - identity.manage
  - object.public-read
```

Chính sách của từng nền tảng có cú pháp và ngữ nghĩa riêng. Khi triển khai phải kiểm tra quyền hiệu lực thực tế, kế thừa quyền, điều kiện deny và khả năng assume role; một file mô tả ý định không tự tạo giới hạn bảo mật.

### 7.4. CI/CD, container và runtime

Pipeline xây dựng cần quyền đọc mã và tạo artifact; bước triển khai production chỉ cần quyền cập nhật đúng tài nguyên mục tiêu. Không nên phát cho mọi job quyền thay đổi môi trường production, truy cập bí mật hoặc quản lý toàn bộ cloud.

Container và tiến trình cũng nên chạy với quyền hệ điều hành phù hợp: tránh chạy dưới tài khoản đặc quyền khi không cần thiết, hạn chế filesystem ghi được, capability và truy cập thiết bị. Điều này giúp giới hạn tác động của lỗi thực thi trong ứng dụng, nhưng phải được kiểm chứng trên môi trường chạy thực tế.

## 8. Quyền theo thời gian: just-in-time và thu hồi

Least privilege không chỉ giới hạn **được làm gì**, mà cả **khi nào được làm**.

### 8.1. Quyền thường trực và quyền tạm thời

Một kỹ sư thường xuyên cần xem metric production nhưng chỉ thỉnh thoảng mới phải thay đổi cấu hình nhạy cảm. Cấp quyền quản trị thường trực cho kỹ sư đó làm tăng thời gian quyền có thể bị lạm dụng.

Một phương án là **just-in-time (JIT) access**: khi có nhu cầu hợp lệ, người dùng yêu cầu nâng quyền theo nhiệm vụ, có xác thực và phê duyệt phù hợp, quyền tự hết hạn và hoạt động được ghi nhận. Không nên thiết kế JIT để tự cấp quyền qua một nút không có kiểm soát tương ứng.

### 8.2. Những thời điểm cần thu hồi

- Người dùng rời tổ chức hoặc đổi bộ phận.
- Giảng viên không còn phụ trách lớp.
- Một dự án, hợp đồng hoặc giai đoạn vận hành kết thúc.
- Job nền đã hoàn thành và không còn cần quyền truy cập.
- Một khóa, token hoặc danh tính có dấu hiệu bị lộ.
- Vai trò hoặc phạm vi dữ liệu được thay đổi theo chính sách.

Quyền được rút khỏi nguồn quản lý chưa chắc mất hiệu lực ngay trên mọi token hoặc cache. Chính sách thu hồi phải xét **thời hạn token, cache quyết định quyền, phiên hiện tại và hệ thống phụ thuộc**. Nếu nghiệp vụ yêu cầu thu hồi tức thời, không được mặc định chấp nhận kết quả `ALLOW` cũ trong thời gian dài.

### 8.3. Break-glass và quyền đặc biệt

Hệ thống có thể cần một cơ chế truy cập khẩn cấp khi xử lý sự cố. Cơ chế này vẫn cần danh tính riêng, phạm vi được xác định, thời hạn, kiểm toán, cảnh báo và quy trình đánh giá sau sử dụng. **Break-glass không phải một tài khoản root dùng chung và có hiệu lực vĩnh viễn**.

## 9. Áp dụng least privilege cùng các nguyên tắc thiết kế khác

Least privilege đặc biệt hiệu quả khi đi cùng các nguyên tắc bổ trợ:

| Nguyên tắc | Vai trò đối với least privilege | Ví dụ |
| --- | --- | --- |
| **Secure defaults** | Ban đầu không có quyền, chỉ cấp khi đủ điều kiện | Nhân sự mới không tự có quyền xem dữ liệu production |
| **Complete mediation** | Mỗi đường truy cập tài nguyên phải kiểm tra quyền thích hợp | Xem trên UI, tải CSV và gọi API đều kiểm tra phân quyền |
| **Defense in depth** | Thêm các lớp giới hạn độc lập để giảm hậu quả khi một lớp lỗi | API kiểm tra quyền; worker có quyền đọc hẹp; dữ liệu được cách ly |
| **Fail securely** | Khi không xác minh được quyền, không tự động mở phạm vi | Policy service timeout thì không trả dữ liệu nhạy cảm |
| **Minimize attack surface** | Giảm số điểm vào và năng lực có thể bị khai thác | Tắt API quản trị thừa; không mở cổng debug cho workload |
| **Separation of duties** | Tránh một danh tính tự thực hiện toàn bộ chuỗi thao tác nhạy cảm | Người đề xuất thay đổi điểm khác người phê duyệt, nếu nghiệp vụ yêu cầu |

**Least privilege và separation of duties khác nhau.** Least privilege hỏi một danh tính cần những quyền gì để làm nhiệm vụ; separation of duties hỏi một hành động rủi ro có cần được chia cho nhiều người hoặc thành phần độc lập không. Có thể dùng cả hai khi thiết kế quy trình phê duyệt nhạy cảm.

## 10. Quy trình thiết kế quyền tối thiểu trước khi triển khai

Một quy trình thực tế cho kiến trúc mới:

1. **Xác định tài sản và hành động.** Liệt kê dữ liệu cần bảo vệ, API, job nền, kết nối, kho tệp và thao tác quản trị.
2. **Liệt kê mọi principal.** Bao gồm người dùng, service account, job tạm thời, hệ thống tích hợp và tài khoản CI/CD.
3. **Ghi nhu cầu hợp lệ.** Với mỗi principal, mô tả công việc và những hành động thật sự cần.
4. **Thu hẹp quyền theo tài nguyên, tenant và môi trường.** Tránh quyền toàn cục nếu chỉ cần một lớp, bucket hoặc dự án.
5. **Quy định thời hạn và thu hồi.** Định nghĩa lúc quyền được cấp, hết hạn, bị thu hồi và cách cập nhật cache/token.
6. **Chọn điểm thực thi tại ranh giới tin cậy.** API, policy engine, cơ sở dữ liệu, IAM, queue, kho tệp và chính sách mạng.
7. **Thiết kế trạng thái lỗi.** Thiếu thuộc tính, chính sách lỗi hoặc không xác minh được quyền thì xử lý theo hướng bảo vệ tài sản.
8. **Viết kiểm thử trước khi triển khai.** Thử cả trường hợp hợp lệ, truy cập trái phép, chéo tenant, đặc quyền vượt phạm vi và lỗi phụ thuộc.
9. **Đặt người chịu trách nhiệm duy trì.** Rà soát sau thay đổi vai trò, thêm tài nguyên, triển khai mới hoặc phát hiện quyền dư thừa.

### Mẫu mô tả một quyền

```text
Permission ID: GRADES_EXPORT_CLASS
Principal: giảng viên được phân công lớp
Action: exportGrades
Resource: lớp đang phụ trách thuộc đúng tenant
Conditions: phân công còn hiệu lực; dữ liệu được phép xuất
Enforcement: API tạo job và API tải; giới hạn dữ liệu ở worker/DB
Expiry/revocation: cập nhật khi phân công thay đổi
Failure behavior: không cấp quyền nếu thiếu bằng chứng phù hợp
Owner: nhóm phụ trách quản lý lớp và bảo mật ứng dụng
Verification: test chéo lớp, chéo tenant, thu hồi và lỗi policy
```

Mẫu này có thể gắn vào quyết định kiến trúc (ADR), policy-as-code hoặc tiêu chí chấp nhận của tính năng.

## 11. Case study: giới hạn quyền của hệ thống xuất báo cáo

### 11.1. Kiến trúc ban đầu

Một hệ thống có API tạo báo cáo, queue, worker xử lý và kho lưu trữ. Cả API và worker sử dụng chung một tài khoản CSDL có quyền `SELECT`, `UPDATE`, `DELETE` trên dữ liệu điểm của mọi tenant. Bucket báo cáo do worker quản lý cũng có quyền công bố tệp.

Khi có lỗi ở worker hoặc khóa dịch vụ bị lộ, tác nhân có thể đọc, sửa hoặc xóa nhiều dữ liệu ngoài nhu cầu xuất báo cáo.

### 11.2. Thiết kế lại theo least privilege

| Thành phần | Quyền thực sự cần | Quyền loại bỏ/không cấp | Điều cần xác minh |
| --- | --- | --- | --- |
| **Giảng viên** | Yêu cầu xuất lớp đang được phân công; tải báo cáo còn được phép | Xuất mọi lớp, sửa quyền, xem tenant khác | Thử đổi `courseId`, `jobId`, thu hồi phân công |
| **API tạo job** | Xác thực, kiểm tra quyền, tạo job theo tenant/lớp | Trực tiếp sửa bảng điểm, cấp quyền IAM | Test policy và giới hạn truy vấn |
| **Export worker** | Đọc dữ liệu cần thiết cho job, ghi tệp riêng tư, cập nhật trạng thái | Sửa/xóa điểm, quản trị người dùng, công khai bucket | Kiểm thử quyền thực tế ở DB/kho tệp |
| **API tải báo cáo** | Kiểm tra quyền hiện hành và đọc đúng tệp của job | Liệt kê toàn bộ bucket, cấp quyền công khai | Test đường tải với job khác tenant |
| **CI/CD** | Triển khai thành phần được chỉ định với danh tính riêng | Quyền quản trị chung trên mọi môi trường | Rà soát quyền theo pipeline và môi trường |
| **Nhân sự vận hành** | Metric và log cần thiết để xử lý sự cố | Mặc định đọc toàn bộ điểm hoặc lấy khóa nhạy cảm | Thử truy cập qua vai trò vận hành |

**Lưu ý quan trọng:** worker nhận job đã được kiểm tra quyền không có nghĩa worker được tin mọi dữ liệu trong payload. Phải kiểm tra job từ nguồn có thẩm quyền, giới hạn tenant và phạm vi dữ liệu; nếu quyền có thể bị thay đổi trong lúc job chờ, cần xác định chính sách tái xác minh trước khi xử lý. Danh tính worker cũng không nên có khả năng tự nâng cấp quyền bằng thao tác IAM hoặc dùng thông tin xác thực khác.

### 11.3. Đánh giá rủi ro trước và sau

| Rủi ro | Trước khi giảm quyền | Sau khi áp dụng kiểm soát |
| --- | --- | --- |
| Worker bị chiếm | Có thể sửa hoặc xóa dữ liệu điểm diện rộng | Không có quyền sửa điểm; phạm vi đọc được thu hẹp theo thiết kế |
| Người dùng đổi lớp | Có thể lộ dữ liệu nếu API chỉ kiểm tra đăng nhập | API yêu cầu quyền trên lớp; dữ liệu được ràng buộc theo tenant |
| Tệp bị lấy qua URL | Bucket công khai hoặc quá nhiều thành phần có quyền đọc | Tệp mặc định riêng tư; đường tải kiểm tra quyền |
| Tài khoản vận hành bị lộ | Có thể truy cập dữ liệu học viên ngoài nhiệm vụ | Quyền xem tình trạng dịch vụ, không mặc định xem dữ liệu nghiệp vụ |

Mức rủi ro còn lại **không bằng không**. Tài khoản giảng viên có quyền thật vẫn có thể bị chiếm; một lỗi ở chính sách phân quyền vẫn có thể gây lộ dữ liệu; worker vẫn cần đọc một phần dữ liệu để làm việc. Vì vậy cần bổ sung xác thực phù hợp, kiểm soát truy cập nhất quán, giám sát và đánh giá lại khi phạm vi nghiệp vụ thay đổi.

## 12. Kiểm chứng: làm sao biết quyền đã đủ hẹp?

### 12.1. Kiểm thử đường cho phép và đường từ chối

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Giảng viên A xuất điểm lớp X đang phụ trách | Được phép |
| Giảng viên A xuất điểm lớp Y không phụ trách | Bị từ chối |
| Học viên gọi trực tiếp API xuất bảng điểm | Bị từ chối |
| Tài khoản tenant A yêu cầu tài nguyên tenant B | Không nhận được dữ liệu tenant B |
| Giảng viên A tải báo cáo sau khi mất quyền | Bị từ chối theo chính sách quyền hiện hành |
| Worker thử gọi thao tác sửa điểm | Bị từ chối bởi quyền dịch vụ/CSDL |
| Notification worker thử đọc tất cả bảng điểm | Bị từ chối |
| Pipeline staging thử thay đổi tài nguyên production | Bị từ chối |
| Policy service không phản hồi | API không mặc định cho phép thao tác nhạy cảm |

Với các đường nhạy cảm, kiểm thử tích hợp giúp chứng minh quyền được thực thi trong API, worker và dữ liệu. Unit test của hàm `canExport()` không chứng minh rằng mọi endpoint thực tế đều gọi hàm ấy.

### 12.2. Rà soát quyền hiệu lực thay vì chỉ đọc file cấu hình

Một file policy trông hẹp chưa chắc bảo đảm quyền thực tế hẹp. Cần xét quyền đến từ **vai trò kế thừa, nhóm, resource policy, trust relationship, khả năng assume role và các quyền quản trị phụ trợ**. Với hệ thống dữ liệu, xem tài khoản kết nối, view, stored procedure và cơ chế bỏ qua chính sách. Với tài khoản người dùng, xem vai trò cũ và quyền ngoại lệ.

Nếu có cơ chế mô phỏng quyền, có thể kiểm tra các cặp principal/action/resource; tuy nhiên cần đối chiếu với thử nghiệm thực tế ở môi trường phù hợp vì bộ mô phỏng có thể không bao quát tất cả điều kiện.

### 12.3. Theo dõi quyền không dùng và quyền bất thường

Log truy cập được thiết kế an toàn có thể giúp xác định:

- Một quyền quản trị chưa bao giờ được dùng trong thời gian đánh giá.
- Danh tính dịch vụ truy cập loại tài nguyên không thuộc nhiệm vụ.
- Một tài khoản yêu cầu dữ liệu từ nhiều tenant hoặc vượt phạm vi thường thấy.
- Quyền được cấp tạm nhưng chưa được thu hồi đúng hạn.

Việc một quyền “ít dùng” không tự chứng minh nó dư thừa; có quyền chỉ dùng khi khôi phục sự cố. Cần xác nhận với chủ sở hữu nghiệp vụ và kế hoạch ứng cứu trước khi thu hồi, đồng thời tránh ghi dữ liệu nhạy cảm vào log.

## 13. Những nhầm lẫn thường gặp

**“Đã giới hạn theo vai trò thì đã là least privilege.”** Vai trò `teacher` có thể vẫn được cấp quyền trên mọi lớp. Cần kiểm tra đến đối tượng và phạm vi.

**“Chạy trong mạng nội bộ nên dịch vụ có thể dùng chung tài khoản quản trị.”** Ranh giới mạng không loại bỏ nguy cơ mã lỗi, tài khoản bị lộ hoặc dịch vụ bị chiếm. Mỗi workload nên có danh tính và quyền phù hợp.

**“Chỉ có quyền đọc nên không gây hại.”** Đọc điểm số hoặc thông tin cá nhân của người khác có thể gây hậu quả nghiêm trọng. Quyền đọc cũng phải được thu hẹp.

**“Nếu thiếu quyền thì cấp `admin` tạm rồi sửa sau.”** Một quyền quá rộng dễ tồn tại lâu dài và che giấu quyền thực sự cần. Nên xác định hành động thiếu và cấp đúng phạm vi, thời hạn.

**“Một quyền IAM hẹp là đủ.”** Quyền cloud, phân quyền nghiệp vụ và điều kiện tenant nằm ở các lớp khác nhau. Một lớp bảo vệ không tự động thay thế các lớp còn lại.

**“Không có quyền sửa bảng dữ liệu nghĩa là không thể gây thiệt hại.”** Danh tính vẫn có thể liệt kê dữ liệu, xuất file, tạo lượng truy vấn lớn hoặc công khai tệp nếu được cấp các quyền ấy. Cần xem toàn bộ năng lực thực tế.

**“Thu hồi vai trò là quyền mất ngay ở mọi nơi.”** Token còn hạn, cache và job nền có thể tiếp tục sử dụng quyền cũ. Phải xác định chính sách thu hồi và kiểm tra những đường xử lý chậm.

## 14. Bài tập thực hành: sửa ma trận quyền quá rộng

Một ứng dụng có ba tài khoản dịch vụ:

| Tài khoản | Nhiệm vụ chính | Quyền đang có |
| --- | --- | --- |
| `notification-service` | Gửi email thông báo kết quả | Đọc và sửa điểm toàn bộ tenant; quản trị tài khoản |
| `grade-export-worker` | Tạo CSV cho lớp được cấp quyền | Đọc và sửa bảng điểm; quản trị bucket; đọc tất cả tenant |
| `deployment-bot` | Triển khai dịch vụ notification lên staging | Quyền quản trị mọi môi trường và quản lý danh tính |

**Yêu cầu:** Với mỗi tài khoản, hãy mô tả (1) quyền cần giữ, (2) quyền cần thu hồi, (3) phạm vi tài nguyên và thời gian, (4) kiểm thử chứng minh đã giới hạn quyền, (5) rủi ro còn lại.

### Gợi ý lời giải

**`notification-service`:** Chỉ nhận thông tin thông báo tối thiểu từ nguồn được phép và gửi email; không đọc/ghi trực tiếp toàn bộ điểm nếu không có nhu cầu hợp lệ. Kiểm thử danh tính này không cập nhật điểm, không quản lý tài khoản và không truy xuất dữ liệu lớp khác.

**`grade-export-worker`:** Chỉ đọc dữ liệu cần cho job đã được xác minh, ghi tệp vào vùng riêng tư và cập nhật trạng thái xử lý. Thu hồi quyền sửa điểm, công khai bucket và quản trị danh tính. Kiểm thử job sai tenant, nỗ lực cập nhật điểm và truy cập tệp ngoài phạm vi bị từ chối.

**`deployment-bot`:** Chỉ có quyền triển khai những thành phần staging được phê duyệt; tách danh tính cho production với điều kiện kiểm soát riêng. Không cấp quyền quản lý danh tính toàn cloud nếu quy trình triển khai không cần. Kiểm thử bot staging không thể thay đổi production hay tự cấp thêm quyền.

**Rủi ro còn lại:** dịch vụ vẫn có thể bị xâm nhập trong phạm vi quyền hợp lệ, cấu hình có thể sai theo thời gian và dữ liệu có thể bị lộ qua một đường không được kiểm soát. Cần theo dõi quyền hiệu lực, rà soát sau thay đổi và thử nghiệm các đường truy cập mới.

## 15. Checklist khi review kiến trúc

- [ ] Đã liệt kê **mọi principal** gồm con người, service, worker, CI/CD và tích hợp bên ngoài?
- [ ] Mỗi principal có công việc và hành động hợp lệ được mô tả?
- [ ] Quyền được giới hạn theo **action, resource, tenant/context, environment** và thời hạn?
- [ ] Có phân biệt quyền đọc, ghi, xóa, cấp quyền và quản trị?
- [ ] Có kiểm tra quyền trên từng đối tượng và mọi đường truy cập nhạy cảm?
- [ ] Mặc định từ chối khi chưa có quyết định cho phép hợp lệ?
- [ ] Danh tính service/worker có quyền hẹp ở CSDL, hàng đợi, kho tệp và hạ tầng?
- [ ] Một principal có thể tự tăng quyền hoặc đóng vai tài khoản mạnh hơn không?
- [ ] Có cách cấp quyền tạm thời và thu hồi khi vai trò hoặc nhiệm vụ thay đổi?
- [ ] Đã thử truy cập trái phép theo chiều ngang, chiều dọc và giữa các tenant?
- [ ] Tình huống policy service lỗi, token/cache cũ và job chạy chậm đã được xem xét?
- [ ] Quyền kế thừa, tài khoản dùng chung và quyền ngoại lệ có được rà soát?
- [ ] Có bằng chứng từ kiểm thử và quyền hiệu lực thực tế, cùng người chịu trách nhiệm duy trì?

## 16. Điểm cần ghi nhớ

**Least privilege** là thiết kế để một người dùng hoặc thành phần **chỉ có đúng khả năng cần thiết** cho công việc hợp lệ, trên đúng đối tượng và trong đúng thời gian. Muốn áp dụng hiệu quả, phải xác định tài sản, danh tính, hành động, phạm vi và vòng đời quyền; thực thi ở ranh giới tin cậy; kiểm thử cả đường cho phép lẫn từ chối; rà soát quyền hiệu lực khi hệ thống thay đổi. Nguyên tắc này giảm phạm vi tác động của lỗi và sự cố, đồng thời tạo nền tảng cho mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống.
