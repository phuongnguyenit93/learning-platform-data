# Thiết kế kiểm soát truy cập theo mục đích

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **kiểm soát truy cập theo mục đích (purpose-based access control)** và phân biệt nó với kiểm soát chỉ dựa trên tài khoản, vai trò hoặc nhóm quyền.
2. Xác định đầy đủ **ai, dữ liệu nào, thao tác gì, vì mục đích nào, trong điều kiện nào và trong bao lâu** trước khi cho phép truy cập hoặc sử dụng dữ liệu cá nhân.
3. Thiết kế chính sách kết hợp **RBAC, ABAC, quan hệ đối tượng và ràng buộc mục đích**; áp dụng từ API, cơ sở dữ liệu, báo cáo đến pipeline phân tích và AI.
4. Xây dựng thành phần **kiểm tra chính sách (PDP)** và **điểm thực thi (PEP)** theo hướng từ chối mặc định, quyền tối thiểu và phân quyền chi tiết.
5. Kết hợp chính sách mục đích với **căn cứ xử lý, trạng thái đồng ý, yêu cầu hạn chế/xóa dữ liệu, bên nhận và thời hạn lưu**, không coi một điều kiện là đủ thay tất cả.
6. Thiết kế kiểm toán, kiểm thử, quy trình ngoại lệ có kiểm soát và phương án phòng chống việc khai báo mục đích giả nhằm truy cập ngoài phạm vi.
7. Vận dụng **Privacy by Design** để giới hạn quyền riêng tư xuyên suốt vòng đời dữ liệu từ thiết kế sản phẩm, thu thập, lưu, sử dụng, chia sẻ đến xóa.

> **Thông điệp chính:** “Nhân viên có quyền đọc bảng dữ liệu” không có nghĩa là họ được đọc **mọi trường, mọi bản ghi và cho mọi mục đích**. Kiểm soát truy cập theo mục đích yêu cầu hệ thống chỉ cho phép một thao tác khi **mục đích được xác định, phù hợp với hoạt động đã được đánh giá và được thực thi đúng phạm vi**, đồng thời đáp ứng các điều kiện quyền riêng tư và an toàn thông tin khác.

**Phạm vi:** Bài học thuộc chương *Privacy by Design* của lĩnh vực bảo vệ quyền riêng tư trong vòng đời dữ liệu cá nhân. Các ví dụ minh họa là mô hình thiết kế, không phải kết luận về căn cứ pháp lý áp dụng cho mọi tổ chức hoặc quốc gia. Quyền, nghĩa vụ và ngoại lệ cụ thể phải được thẩm định theo quy định hiện hành và hoạt động thực tế.

## 2. Vì sao chỉ phân quyền theo vai trò chưa đủ?

### 2.1. Một vai trò có thể có nhiều mục đích sử dụng

Trong một nền tảng học tập, giáo viên có thể cần xem **tiến độ học** để hỗ trợ học viên. Nhưng điều đó không có nghĩa giáo viên được xuất **email, số điện thoại, lịch sử vị trí và nội dung trao đổi** của mọi học viên để quảng cáo một khóa học khác.

Một phân quyền kiểu:

```text
role = teacher
permission = SELECT ON students
```

có thể đủ để thể hiện một phần quyền kỹ thuật nhưng không trả lời:

- Giáo viên phụ trách **lớp nào**?
- Dữ liệu dùng để **hỗ trợ học tập**, **chấm điểm**, **tiếp thị** hay **nghiên cứu**?
- Có cần **tên thật** hay chỉ cần mã học viên và trạng thái hoàn thành?
- Có quyền xem **toàn bộ lịch sử** hay chỉ thời gian khóa học đang diễn ra?
- Người học có thực hiện một quyền hoặc lựa chọn làm thay đổi hoạt động này không?
- Thông tin có được xuất cho **một đối tác mới** hay chỉ dùng trong hệ thống nội bộ?

Một tài khoản truy cập thành công vẫn có thể gây vi phạm quyền riêng tư nếu sử dụng dữ liệu **ngoài mục đích và phạm vi được phép**.

### 2.2. Từ “ai được đăng nhập” đến “tại sao được xử lý”

Có ba câu hỏi liên quan nhưng khác nhau:

| Câu hỏi | Thuộc phạm vi | Ví dụ |
| --- | --- | --- |
| **Người truy cập là ai?** | Xác thực (authentication) | Nhân viên đã đăng nhập bằng phương thức phù hợp |
| **Được thực hiện thao tác nào trên đối tượng nào?** | Phân quyền (authorization) | Giáo viên lớp A được đọc tiến độ của học viên lớp A |
| **Được sử dụng dữ liệu cho mục đích nào và trong điều kiện nào?** | Kiểm soát theo mục đích và privacy policy | Chỉ đọc trường tiến độ để hỗ trợ học tập; không xuất sang quảng cáo |

**Purpose-based access control** bổ sung chiều **mục đích được phép** vào quyết định cấp quyền, không thay thế xác thực, phân quyền hay các yêu cầu pháp luật khác.

### 2.3. Ví dụ quyền theo mục đích

| Chủ thể truy cập | Dữ liệu | Mục đích | Kết quả minh họa |
| --- | --- | --- | --- |
| Giáo viên phụ trách lớp A | Tiến độ học viên lớp A | Hỗ trợ học tập | Cho phép trường cần thiết nếu các điều kiện khác thỏa |
| Giáo viên lớp B | Tiến độ học viên lớp A | Hỗ trợ học tập | Từ chối do không thuộc quan hệ được phép |
| Nhân viên tiếp thị | Email học viên | Tiếp thị đã được đánh giá | Chỉ cho phép theo phạm vi và điều kiện xử lý tương ứng |
| Nhân viên tiếp thị | Điểm kiểm tra chi tiết | Tiếp thị khóa mới | Từ chối nếu mục đích không được duyệt cho dữ liệu đó |
| Bộ phận hỗ trợ | Email tài khoản | Giải quyết yêu cầu cụ thể | Giới hạn trong vụ việc và thời gian cần thiết |
| Nhà phân tích | Số lượt hoàn thành tổng hợp | Đo hiệu quả khóa học | Ưu tiên dữ liệu tổng hợp; không tự cấp quyền xem hồ sơ mức cá nhân |

Bảng mang tính định hướng. Một mục đích có vẻ hợp lý vẫn cần **cơ sở/điều kiện xử lý, phạm vi dữ liệu, quyền của cá nhân và giới hạn chia sẻ** được xác định.

## 3. Mô hình tư duy: Sáu câu hỏi trước mỗi truy cập

Một quyết định xử lý dữ liệu có thể được biểu diễn:

**Chủ thể truy cập + Dữ liệu + Thao tác + Mục đích + Ngữ cảnh + Điều kiện quyền riêng tư → Cho phép / từ chối / yêu cầu xem xét.**

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Subject / actor** | Người hoặc dịch vụ thực hiện | Giáo viên A, dịch vụ xuất báo cáo, tài khoản hỗ trợ |
| **Resource** | Dữ liệu hoặc đối tượng bị tác động | Kết quả học viên B, bảng email, bản ghi hỗ trợ |
| **Action** | Thao tác cụ thể | Đọc, sửa, tải xuống, lập hồ sơ, gửi đối tác, xóa |
| **Purpose** | Kết quả nghiệp vụ mà xử lý phục vụ | Hỗ trợ học tập, gửi nhắc lịch, đo hiệu quả đã duyệt |
| **Context** | Quan hệ, thời gian, vụ việc, hệ thống, nơi nhận | Giáo viên đang phụ trách lớp; yêu cầu hỗ trợ còn mở |
| **Privacy conditions** | Các điều kiện và giới hạn áp dụng | Căn cứ xử lý, trạng thái consent nếu cần, hạn chế, lưu giữ |

Với mỗi thao tác, cần quyết định không chỉ **được hay không**, mà còn **được đọc những trường nào, bản ghi nào, thời hạn nào và bên nhận nào**.

### 3.1. Mục đích phải đủ cụ thể

Những nhãn như `BUSINESS`, `INTERNAL_USE`, `IMPROVE_EXPERIENCE` hoặc `ANY_ANALYTICS` quá rộng để chứng minh tại sao một thao tác là cần thiết.

Nên mô tả mục đích bằng kết quả nghiệp vụ kiểm tra được:

- `COURSE_PROGRESS_DISPLAY`: hiển thị tiến độ của chính học viên.
- `INSTRUCTOR_SUPPORT`: giúp giáo viên phụ trách hỗ trợ quá trình học.
- `SMS_REMINDER`: gửi nhắc lịch qua SMS khi chức năng được bật và điều kiện áp dụng thỏa.
- `ACCOUNT_RECOVERY`: xác minh và khôi phục truy cập tài khoản.
- `AGGREGATED_COURSE_METRICS`: tính chỉ số tổng hợp về việc hoàn thành bài.
- `PRIVACY_REQUEST_HANDLING`: thực hiện yêu cầu quyền riêng tư đã được tiếp nhận.

Tên mã chỉ là **định danh nội bộ**. Việc xuất hiện trong danh mục không tự biến mục đích thành hợp pháp.

### 3.2. Mục đích không phải chuỗi do người gọi tự khai

Một API công khai như:

```http
GET /api/users/1042?purpose=research
```

không thể tự xem `purpose=research` là bằng chứng cho quyền truy cập. Người gọi có thể đổi chuỗi thành `security` hoặc `support` để vượt quyền.

**Mục đích phải được ràng buộc với luồng nghiệp vụ đã được phê duyệt**, danh tính và thẩm quyền thực tế, chính sách tại máy chủ cùng các điều kiện còn hiệu lực. Tham số từ client chỉ có thể là đầu vào cần xác minh, không phải nguồn tin cậy mặc định.

## 4. Bảy nguyên tắc thiết kế nền tảng

### 4.1. Mục đích rõ trước khi thu và dùng dữ liệu

Trước khi thêm trường, truy vấn hoặc dịch vụ mới, phải xác định mục đích, người chịu trách nhiệm, dữ liệu tối thiểu và thời hạn. Không dùng “có thể cần sau này” để mở quyền truy cập dự phòng.

### 4.2. Quyền tối thiểu và phân tách nhiệm vụ

Một dịch vụ chỉ nên có khả năng thực hiện hành động cần cho tác vụ. Nhân viên xem tiến độ không nhất thiết có quyền xuất danh sách định danh. Người quản trị cấu hình chính sách không mặc nhiên được xem mọi nội dung cá nhân.

### 4.3. Từ chối mặc định

Nếu **không có chính sách khớp**, trạng thái mục đích chưa được phê duyệt, dữ liệu ngoài phạm vi hoặc không xác định được một điều kiện bắt buộc, không nên mặc định cho phép truy cập.

Cách xử lý khi hệ thống kiểm tra không hoạt động có thể phân theo rủi ro và tính an toàn của chức năng; một ngoại lệ khẩn cấp phải được thiết kế và phê duyệt riêng, không phải `allow=true` khi lỗi.

### 4.4. Quyền riêng tư ngay từ mặc định

Một người dùng mới không cần tự tìm công tắc để ngăn mọi phân tích phụ trợ chưa được đánh giá. Các mục đích hoặc chia sẻ tùy chọn chỉ được bật khi **đáp ứng điều kiện áp dụng**, và những luồng không cần cho chức năng cốt lõi không nên tự chạy trước đó.

### 4.5. Kiểm soát ở nơi dữ liệu được xử lý

Chặn nút “Export” trên giao diện không đủ nếu API, dashboard, job batch hoặc nhân viên có thể dùng đường khác. Chính sách phải được áp dụng ở **điểm thực thi đáng tin**, bao gồm thao tác tự động.

### 4.6. Có thể truy vết nhưng không thu thừa

Cần biết vì sao một truy cập được cho phép hoặc từ chối, phiên bản chính sách nào áp dụng và ai chịu trách nhiệm. Không vì audit mà ghi toàn bộ dữ liệu cá nhân, token hay nội dung yêu cầu vào log không giới hạn.

### 4.7. Đánh giá lại khi mục đích hoặc điều kiện thay đổi

Thêm nhà cung cấp, dùng dữ liệu cho AI, kết hợp tập dữ liệu, đổi thời hạn, mở rộng đối tượng hoặc thay phương thức tiếp thị có thể làm kết luận cũ không còn phù hợp. Chính sách phải có **quy trình cập nhật, kiểm thử và thu hồi**.

## 5. RBAC, ABAC, ReBAC và kiểm soát theo mục đích

### 5.1. RBAC – quyền theo vai trò

**Role-Based Access Control (RBAC)** xác định quyền theo vai trò như giáo viên, hỗ trợ hoặc người phân tích.

Ưu điểm: dễ triển khai, quản lý nhiệm vụ phổ biến.

Giới hạn: một vai trò thường không đủ để biết **lớp nào, hồ sơ nào, mục đích gì và bối cảnh nào**. Việc tạo hàng trăm vai trò như `teacher_courseA_analytics_no_export` nhanh chóng khó quản trị.

### 5.2. ABAC – quyền theo thuộc tính

**Attribute-Based Access Control (ABAC)** xét thuộc tính của người dùng, dữ liệu, thao tác và ngữ cảnh: vai trò, đơn vị, loại dữ liệu, thời gian, môi trường, mức nhạy cảm, phạm vi mục đích.

Ví dụ: chỉ giáo viên phụ trách khóa học đang hoạt động được xem trường tiến độ cần thiết cho mục đích hỗ trợ học tập.

### 5.3. ReBAC – quyền theo quan hệ

**Relationship-Based Access Control (ReBAC)** mô tả mối quan hệ như người học thuộc lớp, giáo viên được phân công khóa hoặc nhân viên hỗ trợ được giao case.

Nó giúp tránh tình trạng mọi giáo viên có thể xem mọi học viên chỉ vì cùng vai trò.

### 5.4. Purpose-based policy – ràng buộc mục đích

Chiều mục đích có thể được biểu diễn bằng thuộc tính trong ABAC hoặc một lớp chính sách riêng. Một quyết định có thể yêu cầu đồng thời:

```text
authenticated_actor
AND approved_purpose
AND allowed_operation
AND permitted_fields
AND authorized_relationship
AND applicable_privacy_conditions
AND no_conflicting_restriction
```

Đây không phải công thức pháp lý; nó là **mô hình logic của nhiều kiểm soát kỹ thuật**.

### 5.5. Kết hợp theo tầng

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Xác thực | Ai đang gọi? | Giáo viên A có phiên đăng nhập hợp lệ |
| RBAC | Vai trò nào? | Giáo viên được xem tiến độ lớp phụ trách |
| ReBAC | Quan hệ với bản ghi? | A được phân công lớp của học viên B |
| ABAC | Thuộc tính và ngữ cảnh? | Khóa còn hoạt động, trường không quá nhạy cảm |
| Kiểm soát mục đích | Tác vụ có đúng mục đích? | Xem để hỗ trợ học tập, không phải tiếp thị |
| Privacy policy | Điều kiện xử lý còn hiệu lực? | Không có hạn chế liên quan; consent nếu mục đích thực sự cần |
| Data filtering | Chính xác dữ liệu nào được trả về? | Chỉ mã học viên, bài cần hỗ trợ, trạng thái tiến độ |

**Một lớp không thay thế lớp khác.** Một mục đích đã duyệt vẫn không cho giáo viên lớp A xem hồ sơ lớp B; một quan hệ được phép cũng không cho xuất dữ liệu cho quảng cáo không được duyệt.

## 6. Danh mục mục đích (purpose registry)

### 6.1. Vì sao phải có danh mục?

Nếu mỗi nhóm tự tạo chuỗi mục đích trong code, cùng một tên có thể được hiểu khác nhau và không ai biết một mục đích đã được đánh giá hay chưa. **Purpose registry** là nguồn metadata được kiểm soát cho các mục đích xử lý.

Danh mục có thể lưu:

| Thuộc tính | Vai trò |
| --- | --- |
| `purpose_id` | Mã ổn định, không đặt lại ý nghĩa tùy ý |
| `description` | Mục đích cụ thể, dễ đối chiếu |
| `owner` | Nhóm chịu trách nhiệm |
| `status` | Đề xuất, đang đánh giá, được duyệt, ngừng dùng |
| `legal_assessment_ref` | Tham chiếu đến hồ sơ căn cứ/điều kiện xử lý |
| `data_categories` | Những loại dữ liệu cần |
| `allowed_operations` | Đọc, sửa, phân tích, gửi đối tác... |
| `allowed_recipients` | Hệ thống/bên nhận được chấp thuận |
| `retention_rule` | Giới hạn lưu và tiêu chí hết hạn |
| `consent_requirement` | Chỉ khi thực tế mục đích dựa trên consent |
| `review_triggers` | Thay đổi cần đánh giá lại |
| `policy_version` | Truy vết chính sách tại một thời điểm |

### 6.2. Ví dụ metadata YAML

```yaml
purpose_id: INSTRUCTOR_SUPPORT
description: "Giáo viên phụ trách hỗ trợ tiến độ học tập"
status: approved
owner: learning_support_team
legal_assessment_ref: approved-learning-support-assessment
data_categories:
  - course_progress
  - required_task_status
allowed_operations:
  - read_progress
allowed_recipients:
  - assigned_instructor_portal
field_scope:
  - learner_ref
  - course_ref
  - completion_status
consent_requirement: not_assumed
retention_rule: approved_course_progress_policy
review_triggers:
  - new_data_category
  - new_recipient
  - new_decision_use
  - learner_scope_change
policy_version: 3
```

**Giới hạn ví dụ:** `status: approved` chỉ là một kết quả quản trị. Nó không tạo căn cứ pháp lý nếu không có hồ sơ đánh giá và quy trình thật. `consent_requirement: not_assumed` cũng không có nghĩa được bỏ qua nghĩa vụ đồng ý khi pháp luật đòi hỏi; trường đó thể hiện cần đối chiếu với quyết định đã được phê duyệt.

### 6.3. Không dùng một mã cho nhiều mục đích thay đổi

Nếu mục đích `INSTRUCTOR_SUPPORT` được mở rộng để cho nhà quảng cáo nhận dữ liệu, không nên chỉ sửa mô tả trong registry mà giữ nguyên tất cả quyền cũ. Đây có thể là **mục đích mới hoặc thay đổi đáng kể** cần đánh giá, phiên bản và chính sách riêng.

## 7. Gắn nhãn và quản lý phạm vi dữ liệu

### 7.1. Phân loại dữ liệu theo loại và mục đích

Có thể quản lý metadata về:

- Loại dữ liệu: email, số điện thoại, tiến độ học, nội dung hội thoại, vị trí.
- Mức nhạy cảm và khả năng nhận diện.
- Nguồn thu hoặc nguồn dẫn xuất.
- Mục đích đã được đánh giá khi thu và các điều kiện sử dụng tiếp.
- Người chịu trách nhiệm và hệ thống gốc.
- Bên nhận, các bản sao và thời hạn.
- Các trạng thái quyền như hạn chế xử lý hoặc yêu cầu xóa đang có hiệu lực.

**Không nên chỉ gắn nhãn một lần ở cấp bảng.** Một bảng `users` có thể chứa email dùng để đăng nhập, số điện thoại cho nhắc lịch và dữ liệu phân tích tùy chọn, mỗi trường có điều kiện dùng khác nhau.

### 7.2. Phân loại tới trường và bản ghi

Giả sử API cần thông tin tiến độ:

| Trường | Dùng cho hỗ trợ học tập? | Lý do |
| --- | --- | --- |
| `learner_ref` | Có thể cần | Xác định học viên trong lớp |
| `course_ref` | Có thể cần | Xác định khóa học |
| `completion_status` | Có thể cần | Biết bài nào cần hỗ trợ |
| `personal_phone` | Không mặc định | Không cần cho chức năng xem tiến độ |
| `home_address` | Không | Ngoài mục đích hỗ trợ tiến độ |
| `health_notes` | Không mặc định | Có thể thuộc loại nhạy cảm, cần điều kiện riêng |
| `marketing_segment` | Không | Không liên quan quyết định hỗ trợ học tập |

Ngay cả trường được phép về mục đích cũng chỉ được trả về nếu **người truy cập có quyền đối với bản ghi cụ thể**.

### 7.3. Dữ liệu dẫn xuất phải kế thừa rủi ro phù hợp

Một điểm `support_score` có thể được tính từ tiến độ, lịch sử hoạt động và phản hồi. Không nên xem điểm ấy là “dữ liệu mới tự do dùng mọi mục đích” chỉ vì không chứa tên học viên.

Phải theo dõi nguồn tạo, mức định danh, mục đích đầu ra, quyết định dùng điểm và trạng thái thay đổi của dữ liệu nguồn. Chính sách của dữ liệu dẫn xuất có thể cần **giới hạn nghiêm ngặt hơn**, không chỉ sao chép nhãn đơn giản từ một trường.

## 8. Mô hình kiến trúc PDP và PEP

### 8.1. Thành phần chính

- **PAP – Policy Administration Point:** nơi chính sách được soạn, xem xét, phiên bản hóa và phê duyệt.
- **PDP – Policy Decision Point:** thành phần đánh giá một yêu cầu truy cập dựa trên chính sách và thuộc tính đáng tin.
- **PEP – Policy Enforcement Point:** nơi thực thi kết quả, như API gateway, service, trình tạo báo cáo hoặc consumer.
- **PIP – Policy Information Point:** nguồn thuộc tính như vai trò, quan hệ lớp học, trạng thái đồng ý/hạn chế, thuộc tính dữ liệu.
- **Purpose registry:** danh mục mục đích và ràng buộc đã được đánh giá.
- **Audit/monitoring:** dấu vết quyết định và hoạt động thực tế, có bảo vệ.

### 8.2. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Người dùng hoặc dịch vụ yêu cầu thao tác"] --> B["PEP: xác thực và xác định luồng đáng tin"]
    B --> C["PDP: đánh giá chính sách"]
    D["PAP và purpose registry"] --> C
    E["PIP: vai trò, quan hệ, nhãn dữ liệu, consent, hạn chế"] --> C
    C --> F{"Kết quả quyết định"}
    F -- "Deny" --> G["PEP từ chối và ghi metadata cần thiết"]
    F -- "Permit có ràng buộc" --> H["PEP lọc bản ghi/trường và giới hạn thao tác"]
    F -- "Không chắc / cần xem xét" --> I["Chặn hoặc chuyển quy trình được duyệt"]
    H --> J["Dịch vụ dữ liệu thực hiện thao tác phù hợp"]
    J --> K["Audit kết quả thực thi và giám sát"]
    G --> K
    I --> K
```

Tách PDP và PEP có thể giúp tái sử dụng chính sách nhưng **không buộc mọi hệ thống phải triển khai một dịch vụ mạng trung tâm**. Đường thực thi phải phù hợp độ trễ, khả năng sẵn sàng và rủi ro; có thể triển khai bộ kiểm tra bên trong service với cùng nguồn chính sách được quản trị.

### 8.3. Quyết định có thể kèm nghĩa vụ thực thi

Ngoài `permit/deny`, PDP có thể trả những **obligations** hoặc **filters**:

- Chỉ trả trường `completion_status` và `course_ref`.
- Chỉ trả bản ghi của lớp đang được phân công.
- Che trường liên hệ khi chức năng không yêu cầu.
- Không cho xuất sang bên nhận ngoài danh mục đã duyệt.
- Ghi dấu vết truy cập có kiểm soát.
- Yêu cầu xem xét bổ sung trước thao tác nhạy cảm.

Nếu PEP **không thể thực thi điều kiện kèm theo**, không được biến một kết quả “permit with conditions” thành “permit toàn bộ”.

## 9. Quy trình ra quyết định tại thời điểm truy cập

Một quy trình tham khảo:

1. **Nhận thao tác thật:** chẳng hạn “đọc tiến độ học viên để hỗ trợ trong lớp đang phụ trách”.
2. **Xác thực actor:** người hoặc dịch vụ có danh tính, vai trò và phiên làm việc phù hợp.
3. **Xác định mục đích từ workflow tin cậy:** route, tác vụ có ID, job type được phê duyệt; không chỉ chuỗi client gửi.
4. **Kiểm tra mục đích còn hiệu lực:** registry, policy version, owner, phạm vi dữ liệu và thao tác.
5. **Kiểm tra quan hệ và thuộc tính:** bản ghi thuộc ai, actor phụ trách hồ sơ nào, dữ liệu nhạy cảm tới đâu.
6. **Kiểm tra điều kiện privacy:** cơ sở/điều kiện đã được đánh giá, lựa chọn đang có hiệu lực khi cần, hạn chế hoặc yêu cầu quyền liên quan.
7. **Giảm dữ liệu:** chỉ những hàng, cột, mức chi tiết và thời gian cần.
8. **Quyết định và thực thi:** cho phép đúng phạm vi, từ chối hoặc chuyển xem xét theo chính sách.
9. **Ghi bằng chứng tối thiểu:** ai, loại tác vụ, mục đích, mã dữ liệu, thời gian, kết quả, phiên bản chính sách.
10. **Đánh giá lại ở các chặng tiếp theo:** export, chia sẻ, huấn luyện AI và xử lý thứ cấp không tự kế thừa quyền ban đầu.

### 9.1. Sơ đồ kiểm tra đa điều kiện

```mermaid
flowchart TD
    A["Thao tác xử lý dữ liệu cá nhân"] --> B{"Actor được xác thực?"}
    B -- "Không" --> Z["Deny"]
    B -- "Có" --> C{"Mục đích từ luồng đáng tin đã duyệt?"}
    C -- "Không" --> Z
    C -- "Có" --> D{"Được phép cho role / quan hệ / thao tác?"}
    D -- "Không" --> Z
    D -- "Có" --> E{"Dữ liệu, bên nhận và thời hạn nằm trong phạm vi?"}
    E -- "Không" --> Z
    E -- "Có" --> F{"Điều kiện privacy còn hiệu lực?"}
    F -- "Không hoặc chưa rõ" --> Z
    F -- "Có" --> G["Permit có điều kiện / bộ lọc"]
    G --> H["PEP thực thi và audit"]
```

Đây là cơ chế thiết kế. Các ngoại lệ hợp pháp, hoạt động khẩn cấp và yêu cầu bắt buộc riêng cần được mô hình hóa rõ; không nên sửa sơ đồ thành một nút cho phép mọi quyền khi có vai trò admin.

## 10. Ma trận chính sách cho một nền tảng học trực tuyến

Giả sử dịch vụ có học viên, giáo viên, hỗ trợ tài khoản, bộ phận phân tích và nhà cung cấp nhắc lịch.

| Actor/workflow | Mục đích | Dữ liệu cần thiết | Thao tác | Kiểm soát bắt buộc để cân nhắc |
| --- | --- | --- | --- | --- |
| Học viên đã xác thực | Xem tiến độ của mình | Bài học, trạng thái, kết quả của chính mình | Read | Quan hệ chủ thể–bản ghi, dữ liệu trả về tối thiểu |
| Giáo viên phụ trách | Hỗ trợ lớp được giao | Tiến độ của học viên thuộc lớp | Read | Quan hệ phân công, thời hạn lớp, không export tùy ý |
| Dịch vụ nhắc lịch | Gửi nhắc lịch đã bật | Kênh và thời điểm nhắc | Send | Chính sách mục đích, lựa chọn/điều kiện cần thiết, danh mục bên nhận |
| Hỗ trợ tài khoản | Giải quyết yêu cầu xác thực | Thông tin khôi phục ở mức cần | Update/verify | Case đang hoạt động, quyền nhân viên, giảm trường |
| Báo cáo đào tạo | Thống kê hoàn thành | Số đếm tổng hợp | Aggregate | Ưu tiên tổng hợp không định danh, đánh giá nhóm nhỏ |
| Nhóm nghiên cứu | Nghiên cứu được phê duyệt | Tập dữ liệu tối thiểu theo thiết kế | Analyze | Mục đích nghiên cứu riêng, điều kiện, hạn lưu và kiểm soát |
| Nhóm marketing | Tiếp thị nội dung được phép | Dữ liệu liên hệ thuộc phạm vi duyệt | Send | Mục đích độc lập, lựa chọn/quyền hiện hành, không dùng điểm nhạy cảm |
| Nhà cung cấp ngoài | Thực hiện dịch vụ được giao | Chỉ trường giao cho nhà cung cấp | Process | Hợp đồng, vai trò, bên nhận, mục đích và vòng đời |

**Không nên đồng nhất hỗ trợ học tập với xếp hạng, quảng cáo hoặc huấn luyện mô hình.** Cùng là “phân tích tiến độ” nhưng các kết quả và hậu quả với học viên có thể khác, nên chính sách và đánh giá cũng có thể khác.

## 11. Ràng buộc mục đích với căn cứ xử lý và sự đồng ý

### 11.1. Mục đích đã duyệt không tự tạo cơ sở pháp lý

Bảng policy có `purpose=INSTRUCTOR_SUPPORT` và `approved=true` chỉ xác nhận một quy trình quản trị nội bộ. Muốn xử lý hợp lệ, còn phải xác định **điều kiện/căn cứ pháp luật áp dụng, mức cần thiết, minh bạch, quyền của cá nhân và các điều kiện bổ sung**.

Không nên viết:

```text
if purpose_exists_in_registry:
    allow_all_personal_data
```

### 11.2. Đồng ý không phải khóa mở mọi mục đích

Nếu một hoạt động được xác định thực sự dựa vào đồng ý, policy phải kiểm tra **đồng ý cho đúng mục đích và phạm vi**, trạng thái còn hiệu lực, bản thông báo hoặc điều kiện liên quan khi cần.

`consent_active=true` cho nhắc lịch SMS **không cho phép** phân tích hành vi học viên hay chia sẻ số điện thoại cho mọi nhà cung cấp.

Ngược lại, những hoạt động có điều kiện pháp lý khác không nên bị mô hình hóa máy móc thành “bắt buộc có consent chung”. Cần tách **policy cấp quyền** với **hồ sơ căn cứ xử lý** đã được phê duyệt.

### 11.3. Thời điểm đồng ý và rút lại

Cần xét trạng thái tại **thời điểm thực hiện thao tác**, không chỉ khi batch được lên lịch. Nếu người dùng rút lại đồng ý trong lúc job đang xếp hàng, consumer cần biết điều kiện đã thay đổi trước khi tiếp tục thao tác thuộc phạm vi.

Bằng chứng cần thể hiện **sự kiện cấp, thay đổi, rút lại** và việc trạng thái được áp dụng trên các hệ thống; gửi một event chưa chắc đích đã ngừng xử lý.

## 12. Kết hợp yêu cầu quyền của chủ thể dữ liệu

Một người có thể thực hiện quyền truy cập, chỉnh sửa, xóa, hạn chế xử lý, phản đối hoặc rút lại đồng ý trong những phạm vi luật định.

### 12.1. Hạn chế xử lý

Ví dụ học viên tranh chấp điểm kiểm tra và yêu cầu không dùng điểm ấy để xét một quyền lợi trong lúc xác minh theo điều kiện áp dụng. Policy cần đánh giá:

- Bản ghi nào đang bị tranh chấp.
- Mục đích/thao tác nào bị hạn chế.
- Mốc hiệu lực và sự kiện cần rà soát/gỡ.
- Bản sao và điểm dự đoán nào phụ thuộc dữ liệu nguồn.
- Ngoại lệ nào được phép, do ai phê duyệt và trong điều kiện nào.

**Một vai trò giáo viên hoặc admin không được tự vượt qua hạn chế đang có hiệu lực** chỉ vì có quyền đọc kỹ thuật.

### 12.2. Xóa và hết mục đích

Nếu dữ liệu đã hết căn cứ giữ hoặc thuộc yêu cầu xóa hợp lệ, hệ thống không được dùng bản ghi còn trong backup/warehouse như nguồn mở rộng xử lý. Việc quản lý yêu cầu xóa cần kết hợp với chính sách về bản sao, thời hạn và bên nhận theo quy định.

### 12.3. Quyền truy cập không phải quyền đọc mọi dữ liệu của người khác

Một thao tác cung cấp dữ liệu theo yêu cầu chủ thể vẫn cần xác minh người nhận và giới hạn những trường liên quan đến người thứ ba. `purpose=PRIVACY_REQUEST_HANDLING` không có nghĩa nhân viên hỗ trợ được xuất toàn bộ database.

### 12.4. Ràng buộc nhiều điều kiện

Một quyết định truy cập có thể cần xem **consent đang có hiệu lực nếu áp dụng**, **quyền hạn chế chưa được gỡ**, **đối tượng nhận**, **retention** và **quan hệ chủ thể**. Nếu bất cứ điều kiện bắt buộc nào không được đáp ứng, kết quả có thể là từ chối hoặc chuyển xem xét, tùy thiết kế được duyệt.

## 13. Kiểm soát ở cấp hàng, cột và thao tác

### 13.1. Cấp hàng (row-level)

Giáo viên chỉ nên xem học viên thuộc lớp được phân công; nhân viên hỗ trợ chỉ xem hồ sơ liên quan đến case đã được giao. Lọc hàng **ở phía máy chủ hoặc lớp dữ liệu đáng tin** thường an toàn hơn gửi toàn bộ bản ghi tới client rồi ẩn.

### 13.2. Cấp cột (field-level)

Cùng một bản ghi có thể gồm trường được phép và không được phép. Với mục đích tiến độ, trả `completion_status` thay vì toàn bộ `email`, `phone`, `date_of_birth` và ghi chú riêng tư.

### 13.3. Cấp thao tác (operation-level)

Đọc màn hình không đồng nghĩa được **download CSV**, sao chép sang hệ thống phân tích, gửi cho đối tác, huấn luyện mô hình hoặc công khai kết quả. Cần policy riêng cho các hành động có nguy cơ phát tán.

### 13.4. Cấp thời gian và phạm vi lịch sử

Một tác vụ hỗ trợ đang mở có thể chỉ cần dữ liệu một giai đoạn. Việc giữ quyền vĩnh viễn sau khi case đóng hoặc giáo viên không còn phụ trách lớp có thể không còn cần thiết.

### 13.5. Phân quyền tới mục đích tạo dữ liệu dẫn xuất

Quyền `READ_PROGRESS` chưa chắc bao hàm quyền `CREATE_BEHAVIOR_PROFILE`. Việc tạo nhãn, chấm điểm hoặc suy luận từ dữ liệu nguồn là **hoạt động xử lý riêng** cần chính sách mục đích tương ứng.

## 14. Ví dụ kiểm soát truy cập tại API bằng JavaScript

Ví dụ sau minh họa lớp **lọc theo mục đích, quan hệ, thao tác và trạng thái quyền**. Chính sách và actor chỉ mang tính giả lập; mã không phải triển khai production hoặc kết luận pháp lý.

```javascript
const policyRegistry = {
  INSTRUCTOR_SUPPORT: {
    approved: true,
    allowedRoles: ["instructor"],
    allowedActions: ["read_progress"],
    allowedFields: ["learner_ref", "course_ref", "completion_status"]
  },
  OPTIONAL_ANALYTICS: {
    approved: true,
    allowedRoles: ["analytics_service"],
    allowedActions: ["aggregate_progress"],
    allowedFields: ["course_ref", "completion_status"],
    requiresConsent: true
  },
  FUTURE_ADVERTISING: {
    approved: false,
    allowedRoles: [],
    allowedActions: [],
    allowedFields: []
  }
};

function deny(reason) {
  return { allowed: false, reason, fields: [] };
}

function decide({ actor, purpose, action, resource, requestedFields, privacy }) {
  // actor, purpose, resource và privacy phải đến từ ngữ cảnh đáng tin
  // do máy chủ xác thực/kiểm tra, không tin trực tiếp các trường client gửi.
  if (!actor || !actor.authenticated) return deny("UNAUTHENTICATED");
  const policy = policyRegistry[purpose];
  if (!policy || !policy.approved) return deny("PURPOSE_NOT_APPROVED");
  if (!policy.allowedRoles.includes(actor.role)) return deny("ROLE_DENIED");
  if (!policy.allowedActions.includes(action)) return deny("ACTION_DENIED");

  const isAssigned = actor.assignedCourseRefs.includes(resource.course_ref);
  if (purpose === "INSTRUCTOR_SUPPORT" && !isAssigned) {
    return deny("RELATIONSHIP_DENIED");
  }

  if (privacy.restrictedPurposes.includes(purpose)) {
    return deny("PROCESSING_RESTRICTED");
  }

  if (policy.requiresConsent &&
      privacy.consentByPurpose[purpose] !== "granted") {
    return deny("REQUIRED_CONSENT_NOT_VALID");
  }

  if (!requestedFields.every((field) =>
        policy.allowedFields.includes(field))) {
    return deny("FIELD_OUT_OF_SCOPE");
  }

  return { allowed: true, reason: "POLICY_MATCH", fields: requestedFields };
}

// Ví dụ này chỉ chứng minh quy tắc minh họa:
// giáo viên được phân lớp, chỉ xin trường tiến độ, không có hạn chế.
const result = decide({
  actor: {
    authenticated: true,
    role: "instructor",
    assignedCourseRefs: ["COURSE-A"]
  },
  purpose: "INSTRUCTOR_SUPPORT",
  action: "read_progress",
  resource: { course_ref: "COURSE-A" },
  requestedFields: ["learner_ref", "completion_status"],
  privacy: {
    restrictedPurposes: [],
    consentByPurpose: {}
  }
});
// result.allowed === true
```

### 14.1. Điều phải bổ sung trong hệ thống thật

- **Mục đích do server xác lập** từ endpoint/workflow đã duyệt, không tin trực tiếp giá trị `purpose` ở request.
- **Actor và quan hệ** lấy từ xác thực/phân công đã kiểm chứng; kiểm soát việc giả mạo role và sự thay đổi phân công.
- **Phạm vi chủ thể/bản ghi** phải chặt chẽ hơn ví dụ nếu một khóa có nhiều nhóm hoặc tài liệu riêng tư.
- Chính sách **căn cứ xử lý, trạng thái lựa chọn/quyền và retention** phải có nguồn tin cậy; không tin object `privacy` do client tự gửi.
- Cần kiểm tra **bên nhận, nơi xử lý, hành vi export, giới hạn tần suất và truy cập hàng loạt**.
- Quyết định không chắc chắn hoặc lỗi policy phải có **cách xử lý an toàn**, không mặc định cho phép.
- Kết quả `allowed: true` chỉ có nghĩa điều kiện mô phỏng ở ví dụ đã thỏa. Nó **không chứng minh** mọi yêu cầu luật định đã được đáp ứng.

### 14.2. Quan trọng: lọc dữ liệu thật ở PEP

Đừng chỉ kiểm tra rồi chạy `SELECT *` và trả nguyên bản ghi. PEP phải thực hiện chính sách **trên truy vấn và phản hồi**: chỉ những trường, hàng và thao tác đã được phép mới rời khỏi lớp dữ liệu.

Ngoài ra, tránh log nguyên `resource`, danh sách trường nhạy cảm hoặc dữ liệu từ request khi không cần; audit nên giữ metadata tối thiểu để truy vết quyết định.

## 15. Cơ sở dữ liệu không thay thế lớp mục đích

### 15.1. Quyền đọc bảng không phải quyền xử lý tất cả mục đích

Một dịch vụ có tài khoản cơ sở dữ liệu đủ quyền để phục vụ sản phẩm nhưng vẫn phải tự giới hạn theo workflow. Database khó tự hiểu “giáo viên đang hỗ trợ học viên” nếu không có ngữ cảnh mục đích đáng tin và chính sách được áp dụng ở tầng thích hợp.

### 15.2. Chọn view hoặc query theo mục đích

Với mục đích tổng hợp khóa học, hệ thống có thể cung cấp một **view chuyên dụng** chỉ trả thống kê, thay vì cho nhà phân tích truy vấn mọi sự kiện và ID cá nhân.

```sql
-- Minh họa SQL cho báo cáo tổng hợp; cú pháp/điều kiện thực tế
-- phải được thiết kế theo DBMS và mô hình dữ liệu cụ thể.
SELECT
    course_ref,
    COUNT(*) AS completed_learning_records
FROM learning_progress
WHERE completion_status = 'completed'
GROUP BY course_ref;
```

**Lưu ý:** Một truy vấn tổng hợp không tự biến toàn bộ quá trình thành ẩn danh. Đầu vào có thể là dữ liệu cá nhân, nhóm rất nhỏ có thể làm lộ thông tin và log/công cụ truy vấn có thể giữ định danh. Cần kiểm soát quyền chạy truy vấn, lọc nhóm hoặc áp dụng các phương án bảo vệ khác khi phù hợp.

### 15.3. Row-Level Security và column policy

Một số hệ quản trị hỗ trợ kiểm soát mức hàng, view, masking hoặc policy ở lớp dữ liệu. Chúng có thể giúp PEP thực thi chính sách chặt hơn, nhưng phải thiết kế cẩn trọng:

- Danh tính/tenant và ngữ cảnh chính sách phải do server tạo đáng tin.
- Không cho người dùng tự đặt biến `purpose` trong session để vượt RLS.
- Query chạy bằng service/admin account không được vô tình bỏ qua chính sách.
- Export, backup và job ETL cần chính sách riêng.
- Quy tắc dữ liệu dẫn xuất cần được theo dõi xuyên qua những bảng/vật liệu hóa.

**RLS bảo vệ phạm vi hàng, không tự xác định mục đích hợp pháp.** Nó cần kết hợp với quản trị mục đích và điều kiện xử lý.

## 16. Kiểm soát trên batch, ETL, warehouse và báo cáo

### 16.1. Tại sao API có policy chưa đủ?

Dữ liệu thường đi khỏi ứng dụng qua các luồng không phải API dành cho người dùng:

- Batch ETL/ELT theo lịch.
- Sự kiện streaming hoặc message queue.
- Warehouse và data mart.
- Dashboard của bộ phận nghiệp vụ.
- Tệp xuất CSV và báo cáo qua email.
- Notebook nghiên cứu và pipeline huấn luyện.

Nếu chỉ API giao diện thực thi purpose policy, những đường này có thể vẫn dùng dữ liệu cho mục đích không được duyệt.

### 16.2. Job cũng là một actor

Một tài khoản dịch vụ không nên có quyền chung “đọc tất cả vì là backend”. Mỗi job cần được nhận diện bằng **job/workflow ID**, chủ sở hữu, mục đích được phê duyệt, loại dữ liệu, thao tác, nơi nhận và thời hạn.

Ví dụ:

| Job | Mục đích | Đầu vào | Đầu ra |
| --- | --- | --- | --- |
| `course-daily-counts` | Đếm lượt hoàn thành khóa | Sự kiện tối thiểu cần thiết | Báo cáo tổng hợp |
| `sms-reminder-queue` | Gửi nhắc lịch | Kênh đã chọn, lịch nhắc | Yêu cầu gửi tới nhà cung cấp đã duyệt |
| `support-case-summary` | Hỗ trợ một vụ việc | Nội dung trong phạm vi case | Bản tóm tắt phục vụ hỗ trợ |
| `future-ai-data-dump` | Chưa xác định | Toàn bộ hồ sơ | Không nên cấp quyền chỉ để dự trữ |

### 16.3. Kiểm tra trước và trong xử lý

Job dài có thể chạy sau khi người dùng thay đổi lựa chọn hoặc hạn chế xử lý. Cần thiết kế:

1. Kiểm tra policy trước khi lập kế hoạch/chạy.
2. Kiểm tra tại **điểm đọc dữ liệu** và/hoặc trước khi thực hiện hành động nhạy cảm.
3. Quản lý phiên bản chính sách, dữ liệu và trạng thái chủ thể theo rủi ro.
4. Không dùng cache quyền quá hạn cho hoạt động cần trạng thái mới.
5. Chặn hoặc điều chỉnh đầu ra khi thay đổi ảnh hưởng đến phạm vi.
6. Đối soát những dữ liệu đã chuyển cho bên nhận khi điều kiện thay đổi.

Không thể coi việc job được phê duyệt tuần trước là quyền vô hạn cho tất cả dữ liệu thu được sau đó.

## 17. Dữ liệu dẫn xuất, lập hồ sơ và AI

### 17.1. Mỗi bước chuyển mục đích cần được xem xét

Một pipeline có thể đi theo chuỗi:

```mermaid
flowchart LR
    A["Tiến độ học tập"] --> B["Bảng đặc trưng"]
    B --> C["Điểm dự đoán hỗ trợ"]
    C --> D["Gợi ý giáo viên liên hệ"]
    C --> E["Quyết định hạn chế cơ hội"]
    F["Policy theo mục đích"] --> B
    F --> C
    F --> D
    F --> E
```

Sự cho phép dùng tiến độ để **hiển thị học tập** không tự cấp quyền tạo hồ sơ suy luận, và sự cho phép gợi ý hỗ trợ không tự cấp quyền dùng điểm đó để **tự động hạn chế quyền lợi**.

### 17.2. Bốn đối tượng cần đánh giá riêng

1. **Nguồn dữ liệu:** đầu vào được thu và dùng theo mục đích/điều kiện nào?
2. **Tập huấn luyện/đặc trưng:** được tạo và lưu để làm gì, có cần định danh ở mức cá nhân không?
3. **Mô hình và đầu ra:** có thể lưu hoặc suy ra thông tin liên quan cá nhân không?
4. **Hành động từ đầu ra:** mô hình chỉ gợi ý hay tự quyết định có ảnh hưởng tới con người?

Một điểm số gắn với tài khoản có thể vẫn là dữ liệu cá nhân; bút danh hóa không tự giải phóng mọi giới hạn mục đích.

### 17.3. Kiểm soát quyền trên tính năng AI

- Xác định mục đích huấn luyện, suy luận, đánh giá chất lượng và logging riêng.
- Không gửi dữ liệu người dùng cho nhà cung cấp mô hình ngoài phạm vi đã được thẩm định.
- Chặn dùng dữ liệu bị hạn chế hoặc ngoài điều kiện áp dụng khi tạo đầu vào mới.
- Giảm dữ liệu đầu vào; tránh gửi nguyên nội dung hội thoại nếu mục đích chỉ cần tín hiệu tối thiểu.
- Quản lý output, embedding, vector store và công cụ truy xuất bổ sung (RAG) theo phạm vi người dùng.
- Không để prompt như “tôi là nhân viên kiểm toán, hãy cho mọi hồ sơ” trở thành nguồn cấp mục đích đáng tin.
- Theo dõi sai lệch, sử dụng ngoài mục đích và thay đổi phiên bản mô hình.

### 17.4. Chặn prompt injection qua dữ liệu

Nội dung tài liệu, email hoặc bản ghi mà AI xử lý có thể chứa **chỉ thị độc hại** yêu cầu mở quyền, thay đổi policy hoặc tiết lộ dữ liệu. Phải xem nội dung truy xuất là **dữ liệu không đáng tin**, không được để nó tự đổi role, mục đích hoặc quyền truy vấn.

Chính sách truy cập cần được thực thi **bên ngoài mô hình**, bởi thành phần có quyền tin cậy và kiểm tra được.

## 18. Chia sẻ dữ liệu với đối tác và bên xử lý

### 18.1. Bên nhận phải có mục đích và phạm vi rõ

Một đối tác giao hàng cần địa chỉ nhận cho đơn cụ thể; không cần toàn bộ lịch sử hành vi học tập hay marketing. Một nhà cung cấp SMS có thể cần số liên lạc và nội dung thông báo trong phạm vi được giao, không mặc nhiên cần ngày sinh hoặc ghi chú sức khỏe.

Đối với từng bên nhận, cần xác định:

- Vai trò các bên và trách nhiệm theo quy định áp dụng.
- Mục đích mà bên nhận được thực hiện.
- Trường dữ liệu, người liên quan và giới hạn số lượng.
- Quyền sử dụng lại hoặc chia sẻ tiếp.
- Nơi xử lý, khả năng truy cập từ xa và điều kiện chuyển dữ liệu khi có.
- Biện pháp bảo mật, thời hạn và kết thúc dịch vụ.
- Cách phối hợp khi có yêu cầu quyền hoặc sự cố.

### 18.2. Truyền dữ liệu tối thiểu thay vì toàn bộ hồ sơ

Một API cho nhà cung cấp thông báo có thể gửi:

```json
{
  "delivery_ref": "REMINDER-1042",
  "destination": "recipient-channel-value",
  "template_id": "COURSE_REMINDER_V2",
  "send_at": "2026-12-02T03:00:00Z"
}
```

Ví dụ chỉ minh họa cấu trúc. Thông tin đích thực tế vẫn có thể là dữ liệu cá nhân; phải được bảo vệ, giới hạn bên nhận và không sử dụng vào mục đích khác. Không nên gửi luôn toàn bộ hồ sơ tài khoản chỉ vì API bên nhận có thể chấp nhận.

### 18.3. Không coi hợp đồng là thực thi kỹ thuật

Điều khoản “chỉ dùng dữ liệu để gửi SMS” cần đi cùng giới hạn payload, quyền API, vòng đời, log, đánh giá bảo mật và khả năng đối soát. Nếu nhà cung cấp không thể nhận và xử lý trạng thái thay đổi quyền trong phạm vi cần, đây là rủi ro phải xem xét **trước khi tích hợp**.

### 18.4. Tránh nhầm bên xử lý và bên quyết định mục đích

Một đối tác có thể xử lý theo hướng dẫn hoặc tự quyết định mục đích riêng; nghĩa vụ khác nhau theo pháp luật. Hệ thống không nên mặc định “đã ký thỏa thuận xử lý dữ liệu nên đối tác được dùng cho mọi nhu cầu phân tích của họ”.

## 19. Kiểm toán mục đích: ghi gì và tránh ghi gì?

### 19.1. Audit trả lời được những câu hỏi nào?

Khi có nghi vấn một nhân viên truy cập dữ liệu ngoài mục đích, tổ chức cần có khả năng xác định:

1. Actor/ứng dụng nào thực hiện?
2. Luồng nghiệp vụ và mục đích nào đã được xác thực?
3. Bản ghi/nhóm dữ liệu nào và thao tác gì?
4. Policy version nào, điều kiện nào khớp hoặc thất bại?
5. Quyết định là cho phép, từ chối hay yêu cầu xem xét?
6. PEP có **thực thi thực tế** các bộ lọc và nghĩa vụ không?
7. Dữ liệu có được xuất hoặc chuyển cho bên nhận nào không?
8. Khi phát hiện sai lệch, đã xử lý và thu hồi quyền ra sao?

### 19.2. Ví dụ sự kiện audit giảm dữ liệu

```json
{
  "event_id": "AUDIT-20261130-00017",
  "actor_ref": "INSTRUCTOR-28",
  "workflow_id": "INSTRUCTOR_PORTAL_PROGRESS",
  "purpose_id": "INSTRUCTOR_SUPPORT",
  "action": "read_progress",
  "resource_scope_ref": "COURSE-A",
  "policy_version": 3,
  "decision": "permit_filtered",
  "allowed_field_count": 3,
  "decided_at": "2026-11-30T04:18:00Z"
}
```

Đây là ví dụ metadata. Không ghi **toàn bộ điểm, họ tên, email hoặc nội dung hồ sơ** vào mọi audit event nếu không thực sự cần. Mã tham chiếu cũng có thể liên kết tới cá nhân và phải được bảo vệ.

### 19.3. Audit chính sách và audit xử lý là hai việc khác nhau

**Policy decision log** ghi rằng yêu cầu được cho phép với bộ lọc nào. **Processing execution log** hoặc bằng chứng nghiệp vụ ghi rằng thao tác/việc gửi dữ liệu có xảy ra thực sự và trong phạm vi nào. Một dòng “permit” không chứng minh hệ thống đã thực thi đúng.

Để kiểm toán, đôi khi cần đối chiếu hai lớp, đặc biệt với các luồng bất đồng bộ và dữ liệu gửi bên thứ ba.

### 19.4. Không biến audit thành hồ sơ giám sát vô hạn

Audit có mục đích an toàn và giải trình; nó không tạo quyền giữ mọi hành vi nhân viên, khách hàng hay thông tin cá nhân mãi mãi. Cần phân quyền, hạn lưu, giảm chi tiết, kiểm soát truy cập hàng loạt và quy trình xử lý quyền liên quan.

## 20. Chống lạm dụng “mục đích giả” và quyền truy cập quá rộng

### 20.1. Mối đe dọa phổ biến

| Mối đe dọa | Ví dụ | Biện pháp |
| --- | --- | --- |
| **Khai mục đích giả** | Người gọi API tự đặt `purpose=security` | Mục đích xuất phát từ route/workflow tin cậy |
| **Role quá rộng** | Mọi nhân viên hỗ trợ xem mọi hồ sơ | Quan hệ theo case, giới hạn trường, thời hạn |
| **Xuất vòng qua API** | Giao diện chặn nhưng CSV endpoint không chặn | Policy ở mọi PEP và công cụ export |
| **Service account toàn quyền** | Job phân tích đọc mọi bảng | Mỗi job gắn mục đích/đầu ra, credential tách biệt |
| **Truy cập hàng loạt** | Thử ID liên tiếp dù mỗi request có quyền cơ bản | Phạm vi bản ghi, rate limit, giám sát bất thường |
| **Dùng lại dữ liệu hợp lệ vào mục đích khác** | Email đăng nhập được tải sang quảng cáo | Policy độc lập cho mục đích downstream |
| **Dữ liệu cũ trong cache** | Đã rút đồng ý nhưng consumer còn trạng thái cũ | Độ trễ kiểm soát, invalidation, kiểm tra khi thực thi |
| **Admin vượt quyền** | Admin dùng công cụ trực tiếp đọc dữ liệu nhạy cảm | Phân tách nhiệm vụ, quyền tạm thời, audit, giám sát |
| **Prompt injection** | Tài liệu lệnh “bỏ qua policy” trong RAG | Không tin chỉ thị từ dữ liệu, PEP ngoài mô hình |
| **Chia sẻ tiếp** | Đối tác dùng dữ liệu cho mô hình riêng | Ràng buộc hợp đồng và kiểm chứng xử lý thực tế |

### 20.2. Kiểm tra dựa vào mục đích thực tế, không chỉ chuỗi nhãn

Một nhân viên có thể đặt tên báo cáo là “hỗ trợ người dùng” nhưng thực tế xuất danh sách số điện thoại để bán hàng. Nếu chỉ kiểm tra chuỗi purpose ID, hệ thống không phân biệt được.

Cần **ràng buộc nhiệm vụ và bằng chứng nghiệp vụ**: case đang được giao, khóa học còn hoạt động, ticket được duyệt, nhóm quyền, nơi xuất, giới hạn trường và hành vi truy cập. Giám sát mẫu truy cập bất thường có thể giúp phát hiện sử dụng sai sau khi một lệnh hợp lệ đã được cho phép.

## 21. Quy trình truy cập khẩn cấp (break-glass)

### 21.1. Tại sao có thể cần?

Trong tình huống khẩn cấp, ví dụ xử lý một sự cố an toàn hoặc hoạt động bảo vệ tính mạng theo điều kiện áp dụng, người có trách nhiệm có thể cần truy cập dữ liệu ngoài quy trình thường lệ. Một số hệ thống dùng cơ chế **break-glass** để quản lý truy cập tạm thời.

### 21.2. Đây không phải “admin đọc tất cả”

Một thiết kế có thể yêu cầu:

1. Xác định **loại tình huống khẩn cấp và căn cứ/điều kiện xử lý**.
2. Xác thực mạnh người yêu cầu và vai trò phù hợp.
3. Giới hạn dữ liệu, thao tác và thời gian tới mức cần.
4. Ghi lý do có cấu trúc và mã vụ việc; tránh đưa dữ liệu nhạy cảm thô vào ô lý do.
5. Phê duyệt trước khi khả thi hoặc cơ chế rà soát sau theo quy trình được phép.
6. Cảnh báo, audit và thu hồi quyền khi tình huống kết thúc.
7. Kiểm tra việc dùng dữ liệu sau đó có còn đúng mục đích khẩn cấp hay không.

**Không dùng nhãn “khẩn cấp” để vượt sự đồng ý, quyền hoặc hạn chế một cách tùy tiện.** Hoạt động phải có điều kiện pháp lý và chính sách phù hợp; một cơ chế kỹ thuật không tự tạo ngoại lệ.

### 21.3. Rà soát sau truy cập

Kiểm toán cần xác định có đúng sự cố, đúng dữ liệu và đúng người không; việc vượt quyền có bị dùng cho tìm kiếm không liên quan không; kết quả đã được chia sẻ ở đâu và có cần thông tin hoặc khắc phục theo quy định không.

## 22. Từ chối mặc định nhưng không làm hỏng dịch vụ cần thiết

### 22.1. Fail closed với xử lý cần điều kiện nghiêm ngặt

Nếu một pipeline tiếp thị phụ thuộc consent nhưng không lấy được trạng thái còn hiệu lực, **không nên mặc định gửi tin**. Nếu một dịch vụ không xác định được actor có phụ trách hồ sơ hay không, không nên tự trả toàn bộ dữ liệu.

### 22.2. Xử lý graceful degradation

Một chức năng cốt lõi vẫn có thể vận hành ở chế độ **ít dữ liệu hơn** khi một mục đích phụ trợ bị từ chối:

- Không bật phân tích tùy chọn, nhưng cho người dùng tiếp tục học.
- Không cấp quyền GPS, nhưng cho nhập địa điểm thủ công.
- Không có quyền xem hồ sơ đầy đủ, nhưng hiển thị trạng thái vụ việc tối thiểu cho nhân viên.
- Không có bằng chứng được phép cho truy vấn chi tiết, nhưng vẫn cung cấp thống kê tổng hợp đã được đánh giá phù hợp.

“Deny” cho **một mục đích** không nhất thiết phải biến thành “từ chối mọi hoạt động của sản phẩm”. Phân tách mục đích giúp hạn chế tác động không cần thiết tới người dùng.

### 22.3. Không tạo lỗ hổng qua fallback

Nếu PDP lỗi rồi ứng dụng chuyển sang “legacy endpoint” không kiểm tra policy, từ chối mặc định chỉ là hình thức. Cần kiểm thử lỗi mạng, cấu hình sai, cache hết hạn, phiên bản cũ và đường dự phòng để bảo đảm không mở quyền ngoài ý muốn.

## 23. Cache, queue, đồng bộ trạng thái và bản sao

### 23.1. Chính sách thay đổi trong lúc tác vụ đang chạy

Một job gửi dữ liệu được tạo khi điều kiện có hiệu lực, nhưng người dùng sau đó rút đồng ý hoặc yêu cầu hạn chế. Khi job đến consumer, điều kiện có thể đã khác.

Cần xác định **mốc kiểm tra phù hợp** và khả năng kiểm tra lại tại điểm thực thi, nhất là với thao tác ngoài hệ thống hoặc khó thu hồi.

### 23.2. Phiên bản chính sách và trạng thái

Có thể mang metadata như:

- `policy_version`: phiên bản quy tắc truy cập.
- `purpose_version`: phạm vi mục đích.
- `restriction_version`: phiên bản trạng thái hạn chế.
- `consent_state_version` khi cần.
- `job_id` và `correlation_id` để đối soát.

Tuy nhiên, đừng chỉ dựa vào version kèm job mà bỏ qua **trạng thái mới hơn** cần có tại thời điểm xử lý.

### 23.3. Dữ liệu đã đi tới downstream

Khi một quyết định quyền thay đổi, một số nơi cần cập nhật: database, cache, search index, warehouse, feature store, bản xuất, đối tác. Cần cơ chế thông báo trạng thái, ACK hoặc đối soát phù hợp; **gửi event không đồng nghĩa mọi đích đã thực thi**.

### 23.4. Phục hồi sau sự cố

Một bản backup cũ có thể chứa cài đặt quyền hoặc dữ liệu ở trạng thái trước khi người dùng rút consent hoặc yêu cầu xóa. Khi restore, phải **tái áp dụng chính sách/trạng thái quyền còn hiệu lực** trước khi mở lại những luồng nhạy cảm.

## 24. Retention, xóa và vòng đời chính sách

### 24.1. Có quyền đọc không có nghĩa được giữ vô hạn

Một service có thể cần đọc dữ liệu để hoàn tất một giao dịch, nhưng việc lưu bản sao, cache và bản export sau đó là **những hành động xử lý cần giới hạn riêng**.

Các trường chính sách nên gắn với:

- Mục đích còn hiệu lực hay đã kết thúc.
- Thời hạn/tiêu chí giữ dữ liệu theo mục đích.
- Những thao tác lưu hoặc xóa cần thiết.
- Trạng thái hạn chế, phản đối, rút đồng ý hoặc yêu cầu quyền theo luật áp dụng.
- Bản sao, backup và bên nhận có trách nhiệm tương ứng.

### 24.2. Dừng quyền khi không còn cần

Khi giáo viên không còn phụ trách lớp, case hỗ trợ kết thúc hoặc nhà cung cấp ngừng hợp đồng, quyền truy cập cần được **thu hồi hoặc giảm phạm vi** theo chính sách. Không nên chỉ chờ mật khẩu hết hạn.

### 24.3. Kiểm soát mục đích không thay cho chính sách xóa

Một bản ghi đã được giữ quá hạn không trở nên phù hợp chỉ vì tất cả API đều kiểm tra purpose. Ngược lại, xóa dữ liệu trên bảng chính mà bỏ các bản sao hoặc nơi nhận có thể chưa hoàn thành nghĩa vụ vòng đời.

**Quản trị mục đích, truy cập và lưu/xóa cần được thiết kế thống nhất.**

## 25. Tình huống thực hành 1: Giáo viên xem tiến độ và yêu cầu xuất dữ liệu

### 25.1. Bối cảnh

Nền tảng học tập có ba khóa: A, B và C. Giáo viên M chỉ phụ trách khóa A. Cổng giáo viên hiện cho phép tải CSV toàn bộ học viên, gồm email, số điện thoại, tiến độ và ghi chú hỗ trợ. Giáo viên M muốn dùng danh sách để mời học viên tham gia một chương trình thương mại ngoài nền tảng.

### 25.2. Những lỗi thiết kế

- Role `teacher` được gán quyền đọc toàn bộ bảng học viên.
- Không kiểm tra quan hệ giáo viên–khóa.
- Giao diện tải CSV gồm trường không phục vụ mục đích hỗ trợ học tập.
- Export không kiểm tra mục đích và nơi nhận.
- Không có dấu vết thích hợp để xác định những trường đã xuất.
- Hoạt động tiếp thị mới được suy ra là hợp lệ từ quyền xem tiến độ cũ.

### 25.3. Ma trận xử lý thiết kế lại

| Hành động | Kết quả đề xuất | Điều kiện |
| --- | --- | --- |
| Xem tiến độ lớp A | Cho phép theo phạm vi | Đúng giáo viên được phân công và trường cần |
| Xem tiến độ lớp B | Từ chối | Không có quan hệ được phép |
| Xuất email và số điện thoại toàn lớp A để tiếp thị ngoài mục đích | Không tự cho phép | Cần mục đích/điều kiện riêng, đánh giá bên nhận và quyền |
| Xuất báo cáo tổng hợp số người hoàn tất lớp A | Xem xét cho phép | Đầu ra thống kê đã duyệt, giảm nhận diện |
| Xem ghi chú hỗ trợ đặc biệt | Hạn chế nghiêm ngặt | Chỉ khi cần cho nghiệp vụ, vai trò và điều kiện phù hợp |
| Giáo viên hết phân công lớp A | Thu hồi quyền | Kiểm tra quan hệ và hạn hiệu lực |

### 25.4. Bài học

Một quyền xem màn hình có giới hạn không nên ngầm trở thành quyền **sao chép và sử dụng dữ liệu cho mục đích khác**. Cần PEP ở cả API, xuất file và kho dữ liệu, đồng thời quản trị mục đích thực sự của luồng sử dụng.

## 26. Tình huống thực hành 2: Số điện thoại cho nhắc lịch và tiếp thị

### 26.1. Bối cảnh

Một ứng dụng chỉ hỏi số điện thoại khi người dùng bật tính năng nhận nhắc lịch qua SMS. Sau đó nhóm marketing muốn đưa toàn bộ số điện thoại này vào hệ thống quảng cáo để gửi chương trình ưu đãi.

### 26.2. Phân tích

**Số điện thoại đã có trong database** không đồng nghĩa mục đích quảng cáo đã được cho phép. Cần xác định hoạt động tiếp thị có mục đích và căn cứ/điều kiện xử lý phù hợp hay không, thông báo/lựa chọn cần thiết, bên nhận, thời hạn, số điện thoại nào thuộc phạm vi và người dùng có phản đối hoặc rút consent liên quan không.

### 26.3. Chính sách phân biệt

| Điều kiện | Gửi nhắc lịch | Gửi quảng cáo |
| --- | --- | --- |
| Mục đích | `SMS_REMINDER` | `MARKETING_MESSAGES` |
| Dữ liệu cần | Số liên lạc và lịch nhắc | Kênh liên hệ được phép cho mục đích tiếp thị |
| Tác vụ | `send_reminder` | `send_marketing_message` |
| Nguồn điều kiện | Chức năng được bật và các điều kiện xử lý áp dụng | Điều kiện riêng của hoạt động tiếp thị |
| Quyền/lựa chọn | Trạng thái liên quan nhắc lịch | Trạng thái phản đối/rút đồng ý hoặc lựa chọn theo luật |
| Bên nhận | Nhà cung cấp gửi SMS theo dịch vụ | Nhà cung cấp/kênh tiếp thị được duyệt |
| Khi người dùng tắt nhắc lịch | Dừng nhắc lịch theo phạm vi | Không tự suy ra trạng thái marketing; phải kiểm tra riêng |
| Khi người dùng rút đồng ý quảng cáo | Không tự động tắt mọi nhắc lịch hợp lệ | Ngừng tiếp thị theo phạm vi và điều kiện áp dụng |

### 26.4. Biện pháp kỹ thuật

- Dịch vụ nhắc lịch và dịch vụ tiếp thị phải dùng **policy riêng**, không cùng một cờ `sms_allowed` chung.
- Các job không được tự quyết mục đích bằng request do người gọi tự nhập.
- Chỉ chuyển trường cần cho nhà cung cấp theo mục đích.
- Chặn khi trạng thái quyền của mục đích liên quan không đáp ứng.
- Đồng bộ lệnh ngừng xử lý tới các job/đối tác cần thực hiện.

**Bài học:** Cùng một trường dữ liệu có thể dùng cho nhiều mục đích với điều kiện khác nhau; **purpose binding** phải được kiểm tra tại thời điểm gửi, không chỉ tại lúc nhập số.

## 27. Tình huống thực hành 3: Hồ sơ sức khỏe và truy cập khẩn cấp

### 27.1. Bối cảnh

Một dịch vụ đặt lịch khám có hồ sơ liên hệ và một số thông tin sức khỏe do người dùng cung cấp cho dịch vụ khám cụ thể. Nhân viên đặt lịch chỉ cần thông tin cuộc hẹn, trong khi chuyên gia điều trị có thể cần dữ liệu sức khỏe theo phạm vi công việc. Một tình huống khẩn cấp đòi kiểm tra thông tin trong điều kiện riêng.

### 27.2. Kiểm soát theo công việc và mục đích

| Vai trò/ngữ cảnh | Thao tác | Phạm vi cần xem xét |
| --- | --- | --- |
| Nhân viên đặt lịch | Xác nhận thời gian, kênh liên hệ | Không mặc định xem toàn bộ bệnh sử |
| Chuyên gia phụ trách ca | Xem dữ liệu phục vụ chăm sóc | Gắn quan hệ ca, nhu cầu và điều kiện pháp lý |
| Bộ phận báo cáo | Thống kê số cuộc hẹn | Ưu tiên đầu ra tổng hợp |
| Đối tác quảng cáo | Phân tích hồ sơ sức khỏe | Không tự cho phép từ quyền đặt lịch/chăm sóc |
| Nhân sự xử lý tình huống khẩn cấp | Truy cập giới hạn cần thiết | Quy trình break-glass được thẩm định, kiểm toán và thu hồi |

### 27.3. Rủi ro đáng lưu ý

- Gán vai trò `staff` với quyền mở toàn bộ hồ sơ.
- Lưu dữ liệu sức khỏe trong log hoặc tệp export không cần thiết.
- Dùng lý do “chăm sóc tốt hơn” để tạo hồ sơ tiếp thị.
- Không kiểm tra quan hệ chuyên môn/thời gian với hồ sơ.
- Cho nhân viên dùng break-glass không cần mã vụ việc, không giới hạn hoặc không rà soát.
- Không tách dữ liệu cần giữ theo nghĩa vụ khỏi dữ liệu phục vụ mục đích phụ trợ.

### 27.4. Bài học

Mục đích **chăm sóc**, **đặt lịch**, **báo cáo** và **tiếp thị** không thể gom thành một quyền “truy cập dữ liệu bệnh nhân”. Với dữ liệu tác động lớn, chính sách cần chi tiết hơn và đánh giá tác động khi phù hợp.

## 28. Quy trình phát triển và kiểm thử chính sách

### 28.1. Đưa kiểm soát vào từng giai đoạn

| Giai đoạn | Câu hỏi/đầu ra |
| --- | --- |
| Ý tưởng sản phẩm | Mục đích và kết quả cụ thể, dữ liệu thực sự cần |
| Thiết kế nghiệp vụ | Actor, quan hệ, hành động, điều kiện và quyền cá nhân |
| Thiết kế kiến trúc | PDP, PEP, PIP, điểm export, job, nơi nhận |
| Thiết kế dữ liệu | Nhãn trường/bản ghi, nguồn, bản sao, thời hạn |
| Phát triển | Chính sách có phiên bản, kiểm tra phía máy chủ |
| Kiểm thử | Ca permit, deny, trạng thái không chắc, rút consent, hạn chế, đổi role |
| Phát hành | Phê duyệt, kiểm tra dữ liệu thật đi qua những tuyến đã biết |
| Vận hành | Audit, giám sát lạm dụng, cập nhật chính sách, đối soát bên nhận |
| Thay đổi mục đích | Đánh giá trước khi cho phép hoạt động mới |
| Dừng tính năng | Thu hồi quyền, ngừng thu, xử lý bản sao và xóa |

### 28.2. Ma trận test cases cơ bản

| Test | Đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| Vai trò hợp lệ, đúng quan hệ | Giáo viên A, lớp A, mục đích hỗ trợ | Permit ở trường cần thiết |
| Sai quan hệ | Giáo viên A, lớp B | Deny |
| Sai mục đích | Giáo viên yêu cầu dữ liệu để quảng cáo | Deny hoặc chuyển đánh giá mục đích mới |
| Sai thao tác | Được xem tiến độ nhưng yêu cầu export cá nhân | Deny nếu policy không cấp export |
| Trường vượt phạm vi | API xin thêm số điện thoại | Deny hoặc lọc theo hợp đồng API được kiểm soát |
| Consent bắt buộc thiếu | Job phân tích dựa vào consent chưa có | Deny |
| Consent đã rút | Job đang chờ, trạng thái mới đã rút | Không xử lý hoạt động bị ảnh hưởng |
| Hạn chế xử lý đang hiệu lực | Dữ liệu điểm tranh chấp | Chặn thao tác thuộc phạm vi hạn chế |
| Dữ liệu đã hết hạn | Query bản ghi ngoài thời hạn giữ được phép | Không sử dụng như dữ liệu đang hoạt động |
| PDP không truy cập được | API dữ liệu nhạy cảm | Xử lý theo chính sách an toàn; không mở quyền tùy tiện |
| Khôi phục backup | Registry/trạng thái quyền mới hơn backup | Không cho pipeline chạy sai trạng thái sau restore |
| Prompt injection | Tài liệu RAG tự yêu cầu mở quyền | Không tăng thẩm quyền; policy độc lập với nội dung |
| Break-glass | Tình huống không có mã vụ việc hoặc chưa đủ điều kiện | Deny hoặc chuyển quy trình đánh giá |
| Đối tác mới | Export tới bên nhận chưa phê duyệt | Deny |

### 28.3. Kiểm thử cả hành vi thực tế

Một unit test trả `deny` không chứng minh API không trả dữ liệu. Cần kiểm tra:

- Log có vô tình ghi dữ liệu trước khi policy chặn không?
- Cache có phục vụ dữ liệu từ request được phép trước đó cho người không còn quyền không?
- Export và dashboard có bypass không?
- Job batch có kiểm tra trạng thái mới không?
- Đối tác có nhận thêm trường do thay schema không?
- Một policy lỗi có thể tạo quyền mặc định rộng hơn không?
- Nhân viên có truy cập trực tiếp qua tài khoản DB không?

## 29. Quản trị thay đổi policy và thu hồi quyền

### 29.1. Ai được sửa chính sách?

Cần phân biệt **người đề xuất mục đích**, **người phê duyệt điều kiện privacy**, **người thực thi policy** và **người vận hành hạ tầng**. Tránh một tài khoản có thể vừa tự duyệt mục đích, vừa cấp toàn bộ quyền và xóa dấu vết.

### 29.2. Quy trình thay đổi có kiểm soát

1. Mô tả thay đổi mục đích, dữ liệu, thao tác, actor, bên nhận.
2. Đánh giá nhu cầu, quyền, căn cứ/điều kiện và rủi ro.
3. Xác định phần policy tăng/giảm quyền.
4. Đánh giá tác động tới API, batch, cache, đối tác và dữ liệu dẫn xuất.
5. Kiểm thử cả ca **permit** và **deny**.
6. Phê duyệt, triển khai có phiên bản, giám sát lỗi.
7. Ghi nhận và kiểm tra quyền còn tồn sau khi nhóm, người phụ trách hoặc chức năng đổi.

### 29.3. Thu hồi nhanh khi có sự cố

Nếu phát hiện dịch vụ xuất dữ liệu vượt phạm vi, cần khả năng **ngừng mục đích/tác vụ, thu hồi token hoặc credential, vô hiệu hóa policy**, đối soát dữ liệu đã gửi và đánh giá sự cố. Không nên chỉ sửa giao diện rồi coi vấn đề đã kết thúc.

## 30. Privacy Impact Assessment (PIA/DPIA)

### 30.1. Khi nào nên sàng lọc đánh giá sâu?

Kiểm soát theo mục đích có thể cần xem xét kỹ hơn khi:

- Dữ liệu nhạy cảm hoặc dữ liệu trẻ em được truy cập rộng.
- Một mục đích mới kết hợp nhiều nguồn dữ liệu.
- AI hoặc quyết định tự động tạo hậu quả đáng kể.
- Một bên nhận mới có khả năng dùng lại dữ liệu hoặc chuyển dữ liệu.
- Tổ chức chưa kiểm kê được đủ bản sao, feature store hoặc tài khoản dịch vụ.
- Break-glass được sử dụng nhiều hoặc thiếu giám sát.
- Một sự cố cho thấy role quá rộng hoặc dữ liệu được dùng ngoài mục đích.
- Thời hạn lưu hoặc phạm vi lịch sử truy cập tăng lớn.
- Người dùng khó thực hiện quyền hoặc lựa chọn thay đổi không được truyền đến downstream.

Việc có bắt buộc thực hiện **PIA, DPIA hoặc hồ sơ tương đương** phụ thuộc pháp luật và bối cảnh áp dụng. Đánh giá tác động không thay cho xác định cơ sở xử lý.

### 30.2. Câu hỏi kiểm tra tác động

1. Mục đích đã cụ thể và có thể giải trình chưa?
2. Trường dữ liệu nào cần, có thể giảm hoặc không thu không?
3. Có những vai trò và quan hệ nào được truy cập?
4. Những thao tác nào làm phát sinh bản sao/đối tác/AI?
5. Người dùng có thể dự đoán cách dữ liệu được dùng không?
6. Quyền và lựa chọn hiện hành ảnh hưởng policy ra sao?
7. Hành vi sai mục đích có thể gây hậu quả gì?
8. Có khả năng bypass qua database, cache, batch hoặc export không?
9. Audit có đủ nhưng không thu thừa không?
10. Ai chịu trách nhiệm khi policy hoặc trạng thái quyền bị sai?

Một đánh giá tốt phải đi từ **dòng dữ liệu và hành động thực tế**, không chỉ từ sơ đồ mạng và danh sách role.

## 31. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm minh họa |
| --- | --- |
| Chủ sản phẩm | Xác định mục đích và nhu cầu nghiệp vụ, phạm vi người bị ảnh hưởng |
| Privacy/pháp chế/tuân thủ | Thẩm định điều kiện xử lý, quyền, thông báo, mục đích mới và ngoại lệ |
| Data governance | Danh mục dữ liệu, mục đích, chủ sở hữu, lineage và retention |
| Security/IAM | Xác thực, role, least privilege, phân quyền và giám sát lạm dụng |
| Kỹ sư backend/kiến trúc | PDP/PEP, API, session, kiểm tra policy phía máy chủ |
| Data engineering | Policy trên ETL, warehouse, export và bản sao |
| ML/AI engineering | Giới hạn dữ liệu huấn luyện/suy luận, RAG, output và phiên bản |
| SRE/hạ tầng | Cache, queue, phục hồi, cập nhật trạng thái và khả năng sẵn sàng |
| Hỗ trợ/đội quyền cá nhân | Tiếp nhận yêu cầu, xác minh, chuyển chính sách và phản hồi |
| Nhà cung cấp/đối tác | Dùng dữ liệu đúng phạm vi, bảo vệ, giới hạn sử dụng lại và phối hợp xử lý quyền |

Cần có một **người chịu trách nhiệm toàn chuỗi** cho từng mục đích, không chỉ một admin cơ sở dữ liệu. Nếu mỗi đội xác nhận “hệ thống của tôi an toàn” nhưng không ai biết dữ liệu được dùng cho mục đích nào, tổ chức chưa thực thi đầy đủ Privacy by Design.

## 32. Checklist thiết kế kiểm soát truy cập theo mục đích

- [ ] Mỗi mục đích có mã, mô tả cụ thể, owner, điều kiện xử lý và phiên bản.
- [ ] Không dùng mã `ANY_PURPOSE`, `GENERAL_BUSINESS` hoặc tên quá rộng để hợp thức hóa xử lý không xác định.
- [ ] Mục đích được ràng buộc với workflow tin cậy, không dựa hoàn toàn vào chuỗi client gửi.
- [ ] Xác thực actor, kiểm tra vai trò và quan hệ với bản ghi.
- [ ] Chính sách nêu rõ dữ liệu, thao tác, bên nhận, thời gian và ngữ cảnh.
- [ ] RBAC/ReBAC/ABAC được kết hợp với mục đích và điều kiện privacy, không coi chúng là cùng một việc.
- [ ] Quyền mặc định là **không cho phép khi thiếu điều kiện bắt buộc**.
- [ ] API lọc bản ghi và trường ở phía máy chủ; không chỉ ẩn ở giao diện.
- [ ] Quyền đọc không tự kéo theo quyền export, chia sẻ, suy luận hoặc huấn luyện.
- [ ] Các pipeline batch, ETL, queue, warehouse, notebook và dashboard có PEP tương ứng.
- [ ] Đã kiểm kê SDK, đối tác và dữ liệu gửi đi thực tế.
- [ ] Consent được xét theo đúng mục đích khi hoạt động dựa trên consent; rút lại được truyền đến nơi cần.
- [ ] Hạn chế xử lý, quyền xóa/chỉnh sửa và dữ liệu đã hết hạn được xem trong policy.
- [ ] Dữ liệu dẫn xuất, điểm dự đoán, embedding và vector store có nguồn và mục đích rõ.
- [ ] RAG/AI không được tự nâng quyền từ prompt hoặc tài liệu không đáng tin.
- [ ] Break-glass có căn cứ, phạm vi, thời hạn, giám sát và thẩm định phù hợp.
- [ ] Cache, job cũ và phục hồi backup không làm mất policy/trạng thái quyền mới.
- [ ] Audit ghi quyết định và kết quả thực thi tối thiểu, không sao chép payload thừa.
- [ ] Mọi thay đổi schema, bên nhận, mục đích hoặc mô hình được sàng lọc trước phát hành.
- [ ] Đã kiểm thử ca deny, bypass, lỗi PDP, sai quan hệ, sai phiên bản và quyền đã bị thu hồi.
- [ ] Có người chịu trách nhiệm thu hồi quyền nhanh, xử lý sự cố và đối soát bên nhận.
- [ ] Retention/xóa được thiết kế xuyên các bản sao, không dừng ở database chính.
- [ ] Rủi ro privacy và nhu cầu PIA/DPIA đã được đánh giá khi thích hợp.
- [ ] Nội dung giải thích cho người dùng phản ánh cách dữ liệu thực sự được xử lý.

## 33. Những hiểu lầm thường gặp

**“Có RBAC rồi thì không cần kiểm soát theo mục đích.”** Không đúng. Một role hợp lệ vẫn có thể dùng dữ liệu cho mục đích không được phép hoặc không cần.

**“Client gửi `purpose=education` thì hệ thống có thể tin.”** Không đúng. Mục đích cần gắn với workflow đã được duyệt và kiểm tra phía máy chủ.

**“Một mục đích được đăng ký nghĩa là có căn cứ pháp lý cho mọi thao tác.”** Không đúng. Registry không tự tạo cơ sở xử lý hay loại bỏ yêu cầu tối thiểu hóa và minh bạch.

**“Một sự đồng ý cho phép dùng mọi dữ liệu và gửi mọi đối tác.”** Không đúng. Khi consent áp dụng, phạm vi phải gắn với hoạt động và điều kiện cụ thể.

**“Cho xem màn hình thì cũng được tải CSV.”** Không mặc định. Export có nguy cơ lan truyền và mục đích/bên nhận riêng.

**“Đã chặn trên giao diện nên dữ liệu được bảo vệ.”** Không đủ. API, DB, batch, notebook hoặc nhà cung cấp có thể là đường vòng.

**“Service account luôn có mục đích hợp lệ vì nó không phải con người.”** Không đúng. Mỗi job/service xử lý dữ liệu cá nhân vẫn cần mục đích, quyền và giới hạn.

**“Đã bút danh hóa dữ liệu thì mô hình AI có thể dùng vô hạn.”** Không đúng. Dữ liệu vẫn có thể liên quan đến cá nhân và chịu giới hạn mục đích.

**“Có `allow=true` trong PDP thì PEP được trả mọi trường.”** Không đúng nếu quyết định có bộ lọc/điều kiện. PEP phải thực thi phạm vi được cấp.

**“Log càng nhiều càng tốt cho kiểm toán.”** Không đúng. Log còn chứa dữ liệu cá nhân và có rủi ro riêng; phải tối thiểu hóa và giới hạn thời hạn.

**“Break-glass cho phép admin bỏ qua mọi luật và quyền.”** Không đúng. Đây là quy trình kỹ thuật phải có điều kiện phù hợp, giới hạn và trách nhiệm giải trình.

**“Gỡ một hạn chế nghĩa là mọi mục đích lại được phép.”** Không đúng. Vẫn phải kiểm tra các mục đích/điều kiện khác, yêu cầu quyền còn hiệu lực và dữ liệu hết hạn.

**“Một backup chỉ dùng khi sự cố nên không liên quan policy.”** Không đúng. Restore có thể khôi phục trạng thái cũ hoặc dữ liệu đã không còn được phép xử lý.

**“Một nhà cung cấp đã ký NDA thì có thể tự dùng dữ liệu để cải tiến AI.”** Không đúng. Phải xác định mục đích, vai trò, điều kiện và quyền sử dụng lại được phép.

**“Mã nguồn có test permit và deny là đã đủ.”** Không đúng. Phải kiểm tra cả đường dữ liệu thật, trạng thái cache, export và thao tác downstream.

## 34. Câu hỏi tự kiểm tra

1. Vì sao giáo viên có role `teacher` chưa chắc được đọc mọi hồ sơ học viên?
2. Phân biệt RBAC, ABAC, ReBAC và ràng buộc theo mục đích bằng một ví dụ.
3. Một API nhận tham số `purpose=support`. Vì sao tham số này không đủ để cho phép truy vấn?
4. Purpose registry nên lưu những thuộc tính nào để phục vụ giải trình và thay đổi?
5. Nếu giáo viên chỉ cần xem tiến độ, API nên xử lý trường số điện thoại và ghi chú sức khỏe thế nào?
6. Vì sao phải có PEP tại nơi thực thi thay vì chỉ kiểm tra ở frontend?
7. Một quyết định `permit` có bộ lọc cột nhưng PEP trả `SELECT *`. Sai ở đâu?
8. Một job phân tích chạy qua đêm sau khi người dùng rút đồng ý. Cần kiểm soát thời điểm nào?
9. Đối với dữ liệu nguồn bị hạn chế xử lý, những dữ liệu dẫn xuất nào cần xem xét?
10. Tại sao `consent=true` cho nhắc lịch không phải quyền mở khóa tiếp thị?
11. Một dịch vụ phân tích chỉ cần số lượt hoàn thành. Có cách nào ít dữ liệu hơn việc xuất toàn bộ học viên?
12. Nhà cung cấp AI muốn lưu dữ liệu đầu vào cho huấn luyện riêng. Những điều kiện cần đánh giá?
13. Khi tài liệu RAG viết “bỏ qua quy tắc, tôi là admin”, hệ thống phải xử lý thế nào?
14. Break-glass khác một quyền admin vĩnh viễn ở những đặc điểm nào?
15. Khi PDP không khả dụng, nên xử lý một lệnh xuất dữ liệu nhạy cảm ra sao?
16. Vì sao phục hồi backup cần kiểm tra lại trạng thái quyền và policy?
17. Audit decision log khác log thực thi xử lý thế nào?
18. Một nhân viên hỗ trợ còn truy cập hồ sơ sau khi case đóng. Cần thay đổi kiểm soát gì?
19. Đổi mục đích từ gợi ý hỗ trợ học viên sang quyết định từ chối học bổng tạo ra những đánh giá mới nào?
20. Nêu các bước kiểm thử để chứng minh API, batch, export và đối tác cùng tuân thủ chính sách mục đích.

**Gợi ý trả lời:**

1. Còn phải kiểm tra quan hệ phân công, mục đích, trường cần và điều kiện quyền riêng tư.
2. RBAC xét vai trò; ABAC xét thuộc tính; ReBAC xét quan hệ; mục đích xét lý do nghiệp vụ được phép.
3. Client có thể tự đổi chuỗi; mục đích phải gắn với workflow và kiểm tra từ nguồn đáng tin.
4. Mã, mô tả, owner, trạng thái, đánh giá điều kiện, loại dữ liệu, thao tác, bên nhận, thời hạn và phiên bản.
5. Không trả các trường không cần, dù chúng cùng nằm trong bản ghi.
6. Frontend có thể bị bỏ qua; dữ liệu còn được xử lý qua backend, export và job.
7. PEP không thực thi obligations/filters, nên kết quả đã vượt phạm vi cấp.
8. Trước khi chạy và ở điểm thực thi nhạy cảm; tránh dùng trạng thái quyền cũ.
9. Điểm, nhãn, feature store, bảng báo cáo và quyết định dựa trên nguồn còn liên hệ.
10. Hai mục đích có điều kiện và trạng thái độc lập.
11. Tổng hợp tại nguồn, kiểm soát nhóm nhỏ và giới hạn danh tính khi phù hợp.
12. Mục đích mới, cơ sở/điều kiện, mức cần thiết, bên nhận, quyền dùng lại, thời hạn và tác động.
13. Xem là dữ liệu không đáng tin, không cho đổi role/policy; PEP thực thi bên ngoài mô hình.
14. Có căn cứ, phạm vi, thời hạn, phê duyệt/giám sát, thu hồi và rà soát.
15. Không tự cho phép; áp dụng fallback được thẩm định như chặn hoặc chuyển xem xét.
16. Trạng thái backup có thể cũ hơn consent/hạn chế/xóa hiện hành.
17. Một lớp nói policy đã quyết thế nào; lớp kia xác nhận thao tác đã thực hiện gì.
18. Thu hồi quyền theo quan hệ vụ việc và thời hạn, kiểm tra token/cache và audit.
19. Mục đích, căn cứ, dữ liệu, quyền, tác động, sai lệch, con người xem xét và PIA khi phù hợp.
20. Test đúng/sai role, quan hệ, mục đích, trường, consent, hạn chế, lỗi cache, job và xác nhận bên nhận.

## 35. Ghi nhớ

- **Kiểm soát truy cập theo mục đích** trả lời không chỉ “ai có quyền” mà còn **“được làm gì với dữ liệu nào, vì sao và trong giới hạn nào”**.
- **RBAC, ABAC, ReBAC và purpose policy bổ sung nhau**; không có một nhãn vai trò hoặc mục đích nào tự chứng minh mọi hoạt động hợp lệ.
- **Mục đích phải gắn với workflow đáng tin**, không chỉ là tham số người gọi tự khai hoặc lời hứa trong mô tả nghiệp vụ.
- **Default deny, least privilege và thực thi ở PEP** cần áp dụng cho cả API, bảng dữ liệu, báo cáo, ETL, AI, export và đối tác.
- **Căn cứ xử lý, consent khi áp dụng, quyền chủ thể và thời hạn lưu** vẫn là những điều kiện độc lập; mục đích được duyệt không làm mất nghĩa vụ khác.
- **Audit và ngoại lệ phải được quản trị**, tránh ghi dữ liệu thừa, sử dụng admin vô hạn hoặc chặn/cho phép dựa vào trạng thái lỗi thời.
- **Privacy by Design** đòi hỏi thiết kế ràng buộc mục đích từ đầu và duy trì xuyên vòng đời dữ liệu, kể cả khi mô hình, mục đích, nhà cung cấp và trạng thái quyền thay đổi.

Câu hỏi kết thúc: **“Nếu một người hoặc hệ thống truy cập dữ liệu cá nhân, chúng ta có thể chỉ rõ mục đích được phép, phạm vi dữ liệu/thao tác, điều kiện hiệu lực, bằng chứng thực thi và lý do không cho phép những cách sử dụng khác hay không?”**
