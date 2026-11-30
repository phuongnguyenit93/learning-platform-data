# Kiểm tra định dạng và chất lượng đầu vào

**Chương:** Thu thập dữ liệu  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến thông báo minh bạch và quyền của chủ thể dữ liệu; áp dụng Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Một người học nhập email vào biểu mẫu tạo tài khoản: `HocVien+KhoaA@Example.ORG`. Giao diện báo “email không hợp lệ” vì chỉ cho phép chữ thường. Người học phải đổi địa chỉ liên hệ, còn hệ thống vẫn gửi nguyên chuỗi nhập sai vào log analytics. Ở quy trình B2B, một file nhập danh sách học viên có ngày tháng `03/04/2026` không nêu định dạng; máy chủ hiểu ngày 4 tháng 3 trong khi người gửi muốn ngày 3 tháng 4. Kết quả là lịch nhắc học sai, nhiều người nhận thông báo không đúng thời điểm và dữ liệu tiến độ được liên kết sai chương trình.

Các sự cố này có điểm chung: **kiểm tra đầu vào không chỉ là tìm lỗi cú pháp**. Dữ liệu cần **đúng cấu trúc, đủ và không vượt mục đích, có ý nghĩa rõ ràng, gắn đúng người, giữ được nguồn gốc, và được xử lý an toàn khi không hợp lệ**. Nếu thiếu kiểm soát, lỗi chất lượng dữ liệu có thể trở thành lỗi quyền riêng tư: thu thập thừa, gửi nhầm thông tin, gán hồ sơ sai, đưa ra suy luận sai hoặc làm người dùng khó thực hiện quyền.

**Kiểm tra định dạng và chất lượng đầu vào** là việc xác định và thực thi **hợp đồng dữ liệu (data contract)** cho thông tin được thu từ người dùng, API, đối tác, SDK, biểu mẫu, tệp nhập và sự kiện: dữ liệu thuộc loại gì, cấu trúc ra sao, ý nghĩa nào được chấp nhận, cách xác minh nguồn/định danh thế nào, khi nào được phép tiếp nhận hoặc từ chối, và làm sao bảo vệ dữ liệu kể cả khi lỗi xảy ra.

> **Giới hạn:** Đầu vào “hợp lệ về định dạng” chưa chứng minh **đúng sự thật**, người gửi có thẩm quyền, hoạt động xử lý có căn cứ hợp pháp, hoặc dữ liệu đủ điều kiện chia sẻ. Các ví dụ ngày, định dạng ID, trạng thái và mục đích chỉ minh họa; không phải cấu hình bắt buộc theo luật. Nghĩa vụ pháp lý, yêu cầu đối với trẻ em, dữ liệu nhạy cảm, thời hạn lưu và quyền của chủ thể phải được xác định theo bối cảnh và quy định áp dụng. Kiểm tra chất lượng bổ trợ chứ không thay thế Privacy by Design, security review hoặc PIA/DPIA khi cần.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **format validation, schema validation, semantic validation, business rules, source/identity verification và privacy checks**.
2. Chỉ định trường nào **thật sự cần thu**, bắt buộc hay tùy chọn, rồi xác lập hợp đồng dữ liệu có giới hạn kiểu, độ dài, cấu trúc, giá trị và đơn vị.
3. Kiểm tra các đầu vào phổ biến như **email, số điện thoại, ngày giờ, Unicode, mã định danh, dữ liệu nhiều dòng, tệp tải lên, JSON và CSV** mà không tùy tiện loại bỏ dữ liệu hợp lệ.
4. Nhận diện và giảm nguy cơ **lộ thông tin cá nhân** qua lỗi xác thực, log, telemetry, dữ liệu thử nghiệm và hàng đợi lỗi.
5. Thiết kế kiểm tra nhiều lớp từ **client → API → xử lý nghiệp vụ → database/event → downstream**, trong đó máy chủ là điểm quyết định tin cậy.
6. Kiểm soát việc nối dữ liệu với **đúng người/tenant/chương trình**, chống ghi đè hoặc chia sẻ dữ liệu do đầu vào sai.
7. Xây dựng **bộ test, chỉ số chất lượng, quy trình xử lý lỗi và Owner** có thể kiểm chứng, không chỉ “đã thêm regex”.

## 2. Tại sao chất lượng đầu vào là một vấn đề quyền riêng tư?

Quyền riêng tư bị ảnh hưởng khi **cách thu và diễn giải dữ liệu** làm thay đổi thông tin hoặc quan hệ với chủ thể.

| Lỗi đầu vào | Hệ quả sản phẩm | Tác hại quyền riêng tư có thể xảy ra |
|---|---|---|
| Email sai hoặc được nối nhầm tài khoản. | Gửi thông báo sai địa chỉ. | Lộ trạng thái học, thông tin khóa hoặc dữ liệu riêng của người khác. |
| Mã tenant lấy trực tiếp từ client. | Gắn sự kiện học vào chương trình sai. | Doanh nghiệp khác xem được tiến độ hoặc lịch sử học cá nhân. |
| Ngày sinh bắt buộc dù không dùng. | Form nhiều trường hơn cần. | Thu thập quá mức và tăng nguy cơ lộ/giữ sai mục đích. |
| Ngày hoàn thành bị parse sai múi giờ. | Báo cáo tiến độ không chính xác. | Nhãn “chưa hoàn thành” sai có thể ảnh hưởng cơ hội đào tạo. |
| Chuỗi tự do được ghi nguyên vào application log. | Dễ debug trước mắt. | Lộ thông tin sức khỏe, định danh hoặc nội dung hỗ trợ vào công cụ log rộng quyền. |
| Một file nhập dùng tiêu đề cột không xác định. | Bản ghi bị ánh xạ sai. | Gộp dữ liệu nhân viên/học viên không đúng người hoặc mục đích. |
| Trường mới không nằm trong schema nhưng được lưu. | Phát sinh dữ liệu ngoài thiết kế. | Mục đích, thông báo, quyền và retention chưa bao phủ dữ liệu mới. |
| Dữ liệu rủi ro AI bị gán nhãn như dữ liệu gốc. | Người nhận tưởng đó là sự thật. | Đánh giá bất lợi, mất cơ hội hoặc không thể sửa kết quả suy luận sai. |

**Không kết luận “dữ liệu không chính xác nên phải thu thêm mọi trường để xác minh”.** Thu thập bổ sung chỉ hợp lý khi có nhu cầu xác minh **cụ thể, tương xứng và đủ điều kiện xử lý**. Nhiều lỗi có thể giải bằng thiết kế tốt hơn, ví dụ chuẩn hóa định dạng ngày bằng lựa chọn lịch thay vì yêu cầu ảnh giấy tờ.

## 3. Sáu lớp kiểm tra cần phân biệt

| Lớp | Câu hỏi kiểm tra | Ví dụ | Điều lớp này chưa chứng minh |
|---|---|---|---|
| **Định dạng (format)** | Chuỗi có đúng dạng cần đọc? | `2026-11-30` theo ISO date. | Ngày có đúng sự kiện thật không. |
| **Schema/kiểu** | Trường, kiểu dữ liệu, kích thước, cấu trúc có phù hợp? | `completion_percent` là số trong miền cho phép. | Giá trị thuộc đúng người. |
| **Ngữ nghĩa (semantic)** | Ý nghĩa, đơn vị, thứ tự và quan hệ có hợp lý? | `course_end_at` không sớm hơn ngày bắt đầu khi quy tắc yêu cầu. | Mục đích xử lý được cho phép. |
| **Nghiệp vụ (business)** | Giá trị có hợp lệ với trạng thái và chức năng? | Chỉ ghi hoàn thành khi có sự kiện kết quả phù hợp. | Người gửi được phép sửa bản ghi. |
| **Nguồn và danh tính (provenance/identity)** | Ai gửi, nguồn nào đáng tin, bản ghi thuộc ai? | Tenant lấy từ quyền xác thực, không từ body. | Dữ liệu có thật trên đời không. |
| **Privacy và điều kiện xử lý** | Có cần thu, có đúng mục đích, phạm vi, người nhận, thời hạn và quyền? | Không nhận trường GPS cho tính năng tiếp tục bài. | Không có rủi ro hệ thống khác. |

Cùng một đầu vào có thể **qua được năm lớp đầu nhưng trượt lớp privacy**: một số điện thoại đúng chuẩn, đã xác minh thuộc người dùng, nhưng **không cần** cho tính năng lưu vị trí bài học. Ngược lại, một dữ liệu hợp lệ và cần thiết vẫn phải bảo vệ **truy cập, log, chia sẻ, retention**.

## 4. Bắt đầu bằng mục đích và danh sách trường tối thiểu

Trước khi viết validation, nhóm cần trả lời: **vì sao trường này tồn tại?**. Nếu chưa có mục đích, đừng tạo thêm một regex để hợp thức hóa việc thu.

### Ma trận LearnHub: tính năng tiếp tục bài học

| Trường đề xuất | Có thật sự cần? | Quy tắc đầu vào | Quy tắc privacy |
|---|---|---|---|
| `course_ref` | Cần để xác định khóa học. | Mã định danh hợp lệ và tồn tại trong phạm vi truy cập. | Không cho client chọn khóa của người khác. |
| `lesson_ref` | Cần xác định vị trí bài. | Thuộc khóa được nêu; không nhận chuỗi tùy ý quá dài. | Không xuất lịch sử bài của người khác. |
| `completion_state` | Có thể cần. | Enum được định nghĩa, cập nhật qua luồng đáng tin. | Phân biệt dữ liệu tự khai với dữ liệu hệ thống xác nhận. |
| Email | Không cần trong payload lưu tiến độ nếu đã xác thực phiên. | Không thu thêm chỉ để gắn bản ghi. | Dùng subject ID được xác thực phía server. |
| Số điện thoại | Không cần cho tình huống này. | Không tạo trường nhập. | Tránh thu quá mức. |
| GPS | Không cần. | Không gọi quyền truy cập vị trí/SDK cho mục đích này. | Tránh theo dõi ngoài mục đích. |
| Lịch gõ phím/click chi tiết | Không cần. | Không ghi events chỉ để nhớ bài gần nhất. | Giảm hồ sơ hành vi dài hạn. |
| Dữ liệu hỗ trợ riêng tư | Không liên quan. | Không dùng làm nguồn dữ liệu lưu tiến độ. | Tránh trộn mục đích. |

**Nguyên tắc:** `required` chỉ áp dụng cho trường **bắt buộc vì nghiệp vụ cụ thể**; `optional` không có nghĩa được thu tùy ý. Trường tùy chọn vẫn cần mục đích, thông báo và điều kiện tương ứng.

## 5. Hợp đồng đầu vào (input contract) cần mô tả gì?

Một input contract nên gắn với **API, sự kiện hoặc biểu mẫu cụ thể**, không chỉ tên bảng trong database.

| Thuộc tính | Mô tả nên có | Ví dụ |
|---|---|---|
| **Field name** | Tên nhất quán và phiên bản. | `lesson_ref`. |
| **Purpose** | Lý do cần dữ liệu. | Lưu bài để tiếp tục học. |
| **Type và nullability** | String/integer/boolean/date; thiếu, rỗng và null có nghĩa gì? | Bắt buộc có mã bài, không nhận `null`. |
| **Format và phạm vi** | Dạng, độ dài, miền giá trị, đơn vị. | Mã bài không vượt độ dài đã phê duyệt. |
| **Nguồn/tính tin cậy** | Client, phiên đăng nhập, hệ thống nội bộ hoặc partner. | Subject ID phải được xác định phía server. |
| **Quan hệ với trường khác** | Ràng buộc ngữ nghĩa. | Bài phải thuộc khóa đang học. |
| **Allowed consumer/recipient** | Ai được nhận và để làm gì? | Learning Progress Service. |
| **Classification** | Mức nhận diện, nhạy cảm và giới hạn truy cập. | Dữ liệu cá nhân gián tiếp. |
| **Retention và rights** | Mốc, chính sách lưu, sửa/xóa và downstream. | Tham chiếu rule đã phê duyệt. |
| **Error behavior** | Phản hồi từ chối/làm rõ ra sao? | Mã lỗi theo trường, không echo giá trị riêng tư. |
| **Review triggers** | Khi nào phải xem lại? | Thêm trường, đổi mục đích, bên nhận hoặc AI feature. |

Không có metadata `purpose_id` hay `retention_policy_ref` **không tự chứng minh** hoạt động xử lý hợp pháp; những giá trị phải được xác nhận trong quy trình phù hợp.

## 6. Ví dụ hợp đồng dữ liệu YAML

Mẫu dưới chỉ minh họa nguyên tắc, **chưa phải cấu hình triển khai**:

~~~yaml
contract_id: LEARN-PROGRESS-INPUT-V1
service_name: SECURITY_DATA_PROTECTION_PRIVACY
status: DRAFT_REQUIRES_REVIEW
purpose:
  id: RESUME_ASSIGNED_LEARNING
  description: save_last_lesson_for_authorized_learner
legal_basis_review: PENDING_APPLICABLE_LAW_REVIEW
data_subject_group: registered_learners
source: authenticated_learning_app
fields:
  course_ref:
    type: string
    required: true
    max_length: 64
    ownership_check: course_access_for_current_subject
  lesson_ref:
    type: string
    required: true
    max_length: 64
    relationship_check: lesson_belongs_to_course
  progress_state:
    type: string
    required: false
    enum: [STARTED, RESUMED]
excluded_fields:
  - email
  - phone
  - birth_date
  - precise_location
  - raw_keystrokes
subject_reference_source: authenticated_server_context
tenant_scope_source: trusted_authorization_context
allowed_consumer:
  - learning_progress_service
record_access_policy: subject_and_course_scoped
retention_policy_ref: TO_BE_APPROVED
rights_workflow_ref: PRIVACY_REQUESTS
error_handling:
  echo_raw_input: false
  log_sensitive_values: false
review_triggers:
  - add_field
  - new_recipient
  - purpose_change
  - new_data_source
  - retention_change
~~~

`DRAFT_REQUIRES_REVIEW`, `PENDING_APPLICABLE_LAW_REVIEW` và `TO_BE_APPROVED` là **blocker cần giải quyết**, không phải mặc định đã phê duyệt. Giá trị `course_ref` hoặc `lesson_ref` vẫn có thể là dữ liệu cá nhân gián tiếp khi liên kết với tài khoản.

## 7. Những trạng thái đầu vào dễ bị đánh đồng

Một dữ liệu có thể **thiếu hẳn, hiện diện nhưng null, chuỗi rỗng, chỉ có khoảng trắng hoặc là giá trị hợp lệ**. Phải định nghĩa ý nghĩa cho từng trường.

| Đầu vào JSON | Cách hiểu có thể | Quyết định cần nêu rõ |
|---|---|---|
| Không có khóa `display_name` | Người dùng không cung cấp; có thể giữ giá trị cũ trong PATCH. | Có cho phép thiếu hay không? |
| `"display_name": null` | Yêu cầu xóa giá trị hoặc chưa có dữ liệu. | Null có nghĩa gì; trường có cho xóa không? |
| `"display_name": ""` | Chuỗi rỗng. | Có chấp nhận tên hiển thị rỗng không? |
| `"display_name": "   "` | Chỉ ký tự trắng. | Có chuẩn hóa/trả lỗi không? |
| `"display_name": "  Nguyễn A  "` | Dữ liệu có khoảng trắng biên. | Có được trim mà không làm mất ý nghĩa không? |
| `"completion_percent": 0` | Giá trị 0 hợp lệ trong nhiều mô hình. | Không dùng điều kiện “falsy = thiếu”. |
| `"newsletter_opt_in": false` | Đã chọn không tham gia, khác với chưa được hỏi. | Không ghi đè thành true khi merge. |

Không áp dụng chung “nếu rỗng thì thay bằng giá trị mặc định” cho tất cả trường: **mặc định đồng ý, trạng thái hoàn thành, giới tính, ngày sinh hoặc quốc gia** có thể tạo dữ liệu sai và xâm phạm quyền riêng tư.

## 8. Chuẩn hóa không được phá hủy ý nghĩa

**Normalization/canonicalization** giúp giảm lỗi khác định dạng, nhưng có thể làm mất dữ liệu cần thiết nếu áp dụng sai.

- Có thể xử lý khoảng trắng ở biên một số trường nếu **ý nghĩa được xác định** và người dùng không bị mất dữ liệu hợp lệ.
- Tên cá nhân có dấu, dấu cách, dấu gạch nối, dấu nháy hoặc chữ viết từ nhiều hệ ngôn ngữ: **không dùng regex chỉ cho ASCII chữ cái**.
- Email có quy tắc cú pháp riêng và có phần mà **cách viết hoa/thường có thể có ý nghĩa theo tiêu chuẩn**; không tùy tiện sửa toàn bộ địa chỉ, bỏ dấu cộng hoặc dấu chấm để “gộp người dùng”.
- Số điện thoại cần ngữ cảnh quốc gia, có thể có mã vùng, số 0 đầu, dấu +; **không lưu dạng số nguyên** khiến mất chữ số đầu.
- Ngày giờ cần tách `date` với `timestamp`, có timezone, DST hoặc chính sách quy đổi nếu liên quan; không tự hiểu `03/04/2026` mà không định nghĩa format.
- Unicode có thể có ký tự tổ hợp, khoảng trắng đặc biệt; hệ thống cần **bảo toàn ký tự hợp lệ** và chống biến đổi không mong muốn.
- Không dùng “loại mọi ký tự đặc biệt” làm biện pháp chống SQL injection; cần parameterized query và encoding đúng bối cảnh đầu ra.

### Một lỗi có hậu quả riêng tư

Giả sử một hệ thống tự loại dấu `+tag` khỏi email trước khi xác thực hoặc định tuyến thông báo. Việc biến đổi có thể khiến hệ thống **gộp nhầm hai luồng tài khoản, gửi thư sai hoặc làm hỏng cơ chế người dùng phân biệt mục đích nhận email**. Cần chứng minh quy tắc canonicalization đúng với chức năng và kiểm soát định danh, thay vì tự đoán.

## 9. Kiểm tra email: cú pháp không bằng sở hữu hay khả năng nhận thư

Email là dữ liệu phổ biến nhưng rất dễ bị kiểm tra quá mức hoặc quá đơn giản.

| Phép kiểm | Làm được gì? | Không thể kết luận |
|---|---|---|
| **Kiểm tra cấu trúc ở mức hợp lý** | Phát hiện chuỗi không thể dùng theo định dạng đã được định nghĩa. | Địa chỉ tồn tại hoặc thuộc về người gửi. |
| **Kiểm tra độ dài và ký tự phù hợp** | Hạn chế dữ liệu vượt kích thước, tránh parser lỗi. | Địa chỉ sẽ giao thư thành công. |
| **Xác minh qua kênh đã chọn** | Kiểm tra quyền kiểm soát một hộp thư tại thời điểm xác minh. | Người dùng có quyền đại diện cho mọi tài khoản gắn hộp thư đó. |
| **Xử lý email không gửi được** | Phát hiện tình trạng giao thư. | Có thể tự chuyển thông tin sang địa chỉ khác. |
| **Dedup có kiểm soát** | Giảm tạo hồ sơ trùng trong bối cảnh phù hợp. | Hai email na ná luôn thuộc một người. |

**Không triển khai regex email quá hẹp** (chỉ cho `.com`, chỉ một loại TLD hoặc cấm `+`) rồi buộc người dùng khai một email khác. Với hệ thống phải hỗ trợ địa chỉ quốc tế hóa, cần đánh giá bộ thư viện, encoding và chuỗi xử lý email phù hợp thay vì tự viết một biểu thức phức tạp không được kiểm thử.

### Tránh lộ tài khoản qua lỗi validation

Thông báo “Email này thuộc học viên Nguyễn A, đã học khóa X” có thể gây **account enumeration** và tiết lộ dữ liệu. Các luồng như khôi phục mật khẩu cần thông điệp **không tiết lộ sự tồn tại tài khoản quá mức**, đi cùng rate limit và theo dõi lạm dụng. Không dùng cách che thông điệp để phủ nhận quyền truy cập hợp lệ của chính người dùng; thiết kế đường xác minh an toàn.

## 10. Số điện thoại, địa chỉ và thông tin liên hệ

Các trường này có nhiều dạng hợp lệ trong thực tế, dễ bị “làm sạch” quá mức.

### Số điện thoại

- Chỉ yêu cầu khi có **mục đích và căn cứ phù hợp**; không bắt số điện thoại cho tính năng chỉ cần email.
- Dùng **chuỗi**, giữ mã quốc gia và chữ số đầu, tránh ép kiểu số.
- Phân biệt **chuỗi có thể là số điện thoại** với **số thực sự liên hệ được/thuộc người gửi**.
- Nếu cần xác minh, chọn biện pháp tương xứng; không hỏi OTP trong chat hỗ trợ hoặc log mã xác minh.
- Không suy ra quốc tịch, nơi cư trú hoặc quốc gia pháp lý **chỉ từ đầu số**.

### Địa chỉ

- Địa chỉ thực có thể nhiều dòng, khác trật tự thành phần, dùng nhiều ngôn ngữ. Không ép mọi người vào cấu trúc dành cho một quốc gia nếu dịch vụ phục vụ nhiều nơi.
- Nếu chỉ cần tính phí theo vùng, xem có thể dùng **mã vùng/địa bàn ít chi tiết** thay vì địa chỉ đầy đủ.
- Không suy ra vị trí liên tục từ địa chỉ giao dịch; mục đích thanh toán khác mục đích theo dõi hành vi.
- Địa chỉ được cung cấp cho hỗ trợ một vụ việc không tự được dùng để gửi quảng cáo.

**Privacy by Design:** một trường chỉ cần khi thực sự cần cho dịch vụ đã xác định, không phải vì bộ UI component có sẵn.

## 11. Ngày, giờ, thời lượng và múi giờ

Các loại dữ liệu thời gian rất dễ tạo sai lệch, nhất là trong lịch học, thời hạn đào tạo và báo cáo.

| Dữ liệu | Định dạng nên định nghĩa | Rủi ro nếu không |
|---|---|---|
| Ngày lịch (`date`) | `YYYY-MM-DD`, không tự áp timezone vào ngày thuần. | Ngày bị lệch một ngày khi chuyển vùng. |
| Timestamp chính xác | ISO 8601 có offset hoặc UTC rõ. | Nhầm mốc nhận yêu cầu, sự kiện học hoặc hạn. |
| Giờ địa phương người dùng | Giờ + timezone/offset + quy tắc lịch theo chức năng. | Gửi nhắc hoặc tính hoàn thành sai thời điểm. |
| Thời lượng | Đơn vị được nêu rõ (`seconds`, `minutes`). | Nhân sai 60 lần gây báo cáo không chính xác. |
| Ngày tháng nhập file | Một định dạng công bố, không tự đoán `03/04`. | Suy luận nhầm hạn chương trình. |

### Ví dụ kiểm tra thời gian

~~~json
{
  "course_due_date": "2026-12-15",
  "learner_timezone": "Asia/Ho_Chi_Minh",
  "course_due_local_time": "23:59:00",
  "reminder_offset_days": 3
}
~~~

Đây là cấu trúc giả định. Nếu chức năng chỉ cần **ngày hạn**, không nhất thiết phải thu vị trí GPS hoặc toàn bộ lịch sử di chuyển để xác định múi giờ. Có thể dùng cấu hình timezone được cung cấp cho mục đích đã đánh giá. Nếu deadline phụ thuộc múi giờ của chương trình/doanh nghiệp, phải ghi rõ **quy tắc nghiệp vụ** để tránh dữ liệu sai.

## 12. Số, miền giá trị, độ chính xác và đơn vị

Kiểu số không tự chứng minh ý nghĩa.

| Trường | Kiểm tra cấu trúc | Kiểm tra nghiệp vụ/chất lượng |
|---|---|---|
| `completion_percent` | Số hữu hạn trong miền xác định, không nhận NaN/Infinity. | Nguồn tính và trạng thái cập nhật có đáng tin? |
| `course_score` | Số với thang điểm và precision được công bố. | Có thể so sánh hai bài thi có thang khác nhau không? |
| `age` hoặc ngày sinh | Kiểm tra kiểu, khoảng và điều kiện pháp lý nếu cần thu. | Không suy đoán từ một giá trị lỗi, tránh yêu cầu quá mức. |
| `learning_minutes` | Đơn vị phút hoặc giây được định nghĩa, giá trị không âm nếu phù hợp. | Có chồng giờ hoặc đếm thời gian idle quá mức? |
| `risk_score` của AI | Số trong miền model đã công bố, version. | Có độ tin cậy, ý nghĩa và tác động được giải thích, không dùng như sự thật? |

**Đừng “chỉnh lỗi” bằng cách im lặng clamp mọi số sai vào biên**. Ví dụ 150% bị tự đổi thành 100% có thể che bug nguồn và tạo đánh giá sai. Nếu có quy tắc giới hạn hợp lệ cần thể hiện rõ, ghi nhận và kiểm thử. Tương tự, không tự làm tròn điểm AI theo cách làm thay đổi ngưỡng quyết định mà không xem hậu quả.

## 13. Danh mục giá trị (enum), mã trạng thái và dữ liệu thiếu

Enum giúp ngăn các biến thể nhập sai, nhưng cũng có rủi ro nếu **ép mọi trường hợp vào những danh mục không phù hợp**.

Ví dụ trạng thái tiến độ:

~~~json
{
  "course_ref": "COURSE-PRIVACY-01",
  "progress_state": "IN_PROGRESS",
  "completion_percent": 45
}
~~~

Nếu trạng thái có `NOT_STARTED`, `IN_PROGRESS`, `COMPLETED`, nhóm phải định nghĩa cách xử lý `UNKNOWN` hoặc khi sự kiện chưa đồng bộ. Không chuyển `UNKNOWN` thành `NOT_STARTED` chỉ vì chưa có dữ liệu: việc đó có thể khiến báo cáo B2B kết luận học viên không tham gia dù dữ liệu bị lỗi.

### Phân biệt lỗi và sự kiện thật

- **Không thấy nộp bài** có thể là chưa nộp hoặc sự kiện chưa đồng bộ.
- **Không có kết quả kiểm tra** có thể là chưa làm, chưa chấm hoặc không có quyền nhìn thấy.
- **Không có email** có thể vì chức năng không thu hoặc dữ liệu bị mất, không có nghĩa chủ thể không tồn tại.
- **Không có trạng thái đồng ý** khác với trạng thái đã từ chối hoặc đã rút lại.

Data contract cần mô tả **nguồn, quy tắc thiếu dữ liệu, độ tin cậy và thời gian cập nhật**, nhất là khi quyết định có tác động tới cá nhân.

## 14. Unicode, tiếng Việt và dữ liệu đa ngôn ngữ

Kiểm tra đầu vào phải hỗ trợ tên và nội dung hợp lệ của nhiều người dùng, không biến sự khác biệt ngôn ngữ thành lỗi dữ liệu.

### Các vấn đề cần kiểm tra

1. **UTF-8 xuyên suốt** từ form, API, queue tới database và export.
2. Ký tự **tổ hợp dấu** và dạng Unicode biểu diễn khác nhau; khi chuẩn hóa cần kiểm soát ảnh hưởng tới so khớp và nội dung gốc.
3. Độ dài nên phân biệt **bytes, code points và ký tự người dùng cảm nhận (grapheme clusters)**; không cắt giữa chuỗi Unicode.
4. Tên hợp lệ có thể có **dấu cách, dấu gạch nối, dấu nháy hoặc ký tự phi Latin**.
5. Giữ nguyên tên hiển thị theo ý người dùng; không tự chuyển bỏ dấu để làm “tên chuẩn” cho mọi nơi.
6. Khi tìm kiếm, có thể hỗ trợ so khớp không dấu trong phạm vi phù hợp, nhưng **không thay thế dữ liệu gốc** bằng phiên bản đã bỏ dấu.
7. Không đưa nội dung tên/địa chỉ nhạy cảm vào error message hoặc telemetry chỉ để chẩn đoán lỗi ký tự.

**Ví dụ:** “Nguyễn Thị Ánh” và “Nguyen Thi Anh” không phải bằng chứng chắc chắn về **cùng một người**. Gộp hai tài khoản theo bản không dấu có thể gửi báo cáo hoặc bản xuất cho sai chủ thể.

## 15. Kiểm tra cấu trúc JSON, schema và trường ngoài thiết kế

API đầu vào cần kiểm soát không chỉ giá trị từng trường mà còn **cấu trúc toàn bộ object**.

### Một body có trường dư

~~~json
{
  "course_ref": "COURSE-PRIVACY-01",
  "lesson_ref": "LESSON-04",
  "progress_state": "STARTED",
  "email": "learner@example.org",
  "admin_override": true,
  "tenant_id": "ENTERPRISE-B"
}
~~~

Nếu mục đích chỉ là lưu vị trí học, các trường `email`, `admin_override` và `tenant_id` không thuộc contract. Hệ thống không nên **vô tình lưu hoặc tin** những giá trị này vì serializer/ORM nhận mọi thuộc tính.

### Các nguyên tắc

- **Allowlist trường**, không bind nguyên body vào model có thuộc tính nhạy cảm (mass assignment).
- Từ chối hoặc xử lý rõ trường ngoài schema, có phiên bản và thông báo lỗi phù hợp.
- **Giới hạn số phần tử và độ sâu object**, không chỉ giới hạn tổng kích thước.
- Không dùng `null` hoặc trường vắng để ghi đè những trạng thái đang có khi đó không phải ý định hợp lệ.
- Phân biệt `POST` tạo mới và `PATCH` cập nhật một phần, định nghĩa rõ semantics.
- Áp dụng validation phía **server** ngay cả khi frontend đã kiểm tra.
- Xác định **subject, tenant, quyền và scope** từ phiên xác thực/nguồn đáng tin, không tin client tự khai.

## 16. Xác minh nguồn và quyền: dữ liệu đúng định dạng vẫn có thể sai người

Rủi ro đáng kể trong LearnHub là gắn một bản ghi đúng định dạng **cho sai người hoặc doanh nghiệp**.

### B2B và B2C không tự gộp theo email

Một học viên có thể đồng thời:

- Tự mua một khóa B2C.
- Được doanh nghiệp A phân công một khóa.
- Có tài khoản tại doanh nghiệp B trước đó.

**Cùng email không cho phép** báo cáo toàn bộ lịch sử học cho tất cả doanh nghiệp liên quan. Nguồn `tenant_id` trong body chỉ là **claim của client**, không đủ cho authorization.

### Ranh giới phải kiểm tra

| Điều kiện | Câu hỏi kiểm tra |
|---|---|
| **Authenticated subject** | Phiên hiện tại thuộc ai và mức tin cậy nào? |
| **Record ownership** | Người này có quyền đọc/sửa bản ghi hay không? |
| **Tenant scope** | Bản ghi thuộc đúng tenant và quan hệ hiện hành không? |
| **Program membership** | Người này có được phân công chương trình liên quan không? |
| **Field-level authorization** | Quyền sửa tiến độ có đồng nghĩa được sửa điểm/đánh giá không? |
| **Purpose-bound recipient** | Người nhận sẽ dùng dữ liệu trong phạm vi nào? |
| **Source integrity** | Dữ liệu do client tự khai hay hệ thống đánh giá chính thức xác nhận? |

**Một mã khóa hợp lệ vẫn có thể bị dùng để truy cập khóa người khác.** Validation và authorization là hai tầng khác nhau; hệ thống phải thực thi cả hai.

## 17. Frontend, backend và downstream: kiểm tra ở đâu?

Validation nên đặt ở nhiều điểm, nhưng **không mọi điểm có cùng độ tin cậy**.

~~~mermaid
flowchart TD
    A["Người dùng / đối tác / SDK / file import"] --> B["Client UX: gợi ý định dạng, giảm lỗi nhập"]
    B --> C["Gateway: auth, giới hạn kích thước và tốc độ"]
    C --> D["Server: schema + semantic + quyền + purpose"]
    D --> E{"Hợp lệ và thuộc phạm vi xử lý?"}
    E -->|"Không"| F["Lỗi an toàn hoặc từ chối; không log payload nhạy cảm"]
    E -->|"Có"| G["Ghi nguồn sự thật với metadata phù hợp"]
    G --> H["Event/outbox được kiểm soát"]
    H --> I["BI / cache / vendor: xác minh contract downstream"]
    I --> J["Giám sát chất lượng, retention và quyền"]
    F --> K["Thống kê lỗi tối thiểu, review rủi ro khi cần"]
~~~

### Vai trò từng lớp

- **Client:** cải thiện trải nghiệm, giúp người dùng sửa ngay; không là nguồn sự thật về quyền.
- **Gateway:** xác thực, giới hạn yêu cầu, bảo vệ hạ tầng, không tiết lộ dữ liệu qua lỗi.
- **Server/domain:** schema, ngữ nghĩa, mục đích, authorization, quy tắc nghiệp vụ và trạng thái xử lý.
- **Database:** constraint, transaction, liên kết và tính toàn vẹn; không thay được kiểm tra quyền.
- **Event/queue:** schema version, idempotency, đối soát, không gửi toàn bộ entity.
- **Downstream:** xác nhận dữ liệu đến đúng nơi, field allowlist, không tự tái sử dụng ngoài mục đích.

**Không dừng ở “giao diện đã hiện lỗi đỏ”.** Dữ liệu có thể đến từ API ngoài UI, import hàng loạt, background job và đối tác; những điểm vào ấy phải có contract và cơ chế bảo vệ tương ứng.

## 18. Lỗi validation phải rõ nhưng không tiết lộ dữ liệu riêng tư

Thông báo lỗi cần đủ để người nhập biết sửa, nhưng **không được trở thành kênh rò rỉ thông tin**.

| Mẫu lỗi kém | Rủi ro | Mẫu phản hồi tốt hơn |
|---|---|---|
| “Email này thuộc Nguyễn A, nhân viên công ty B.” | Tiết lộ người có tài khoản hoặc quan hệ B2B. | Thông báo chung theo luồng, đưa cách xác minh/khôi phục an toàn. |
| “Đã tìm thấy hồ sơ số CCCD X trong bảng Y.” | Lộ dữ liệu định danh và cấu trúc backend. | Lỗi trường hoặc hướng dẫn liên hệ kênh an toàn, không echo số. |
| Trả nguyên SQL exception và request body. | Lộ token, dữ liệu và cấu trúc hệ thống. | Mã lỗi, request correlation không định danh và hướng dẫn phù hợp. |
| “Bạn thuộc nhóm rủi ro bỏ học rất cao” khi import lỗi. | Tiết lộ dữ liệu suy luận ngoài mục đích. | Giải thích điều kiện/sự kiện lỗi, không phơi bày nhãn AI. |
| “Người học ID khác tồn tại nhưng bạn không có quyền.” | Có thể lộ sự tồn tại hồ sơ ngoài quyền. | Phản hồi có kiểm soát theo bối cảnh authorization. |

### JSON lỗi an toàn mẫu

~~~json
{
  "error_code": "INPUT_VALIDATION_FAILED",
  "message": "Một số trường cần được kiểm tra lại.",
  "fields": [
    {
      "field": "course_due_date",
      "reason": "Sử dụng định dạng YYYY-MM-DD."
    }
  ],
  "request_ref": "REQ-7AB4"
}
~~~

Không phản chiếu nguyên `course_due_date` hoặc email nếu không cần. `request_ref` nên là mã theo dõi không cho phép suy đoán danh tính. Đội Support có thể dùng mã ấy tra log **đã giảm dữ liệu và phân quyền**, không cần nhận toàn bộ request body.

## 19. Input validation không thay thế phòng chống injection và lạm dụng

Không thể ngăn SQL injection, XSS hoặc command injection bằng cách xóa mọi ký tự lạ khỏi tên hay nội dung người dùng.

**Các lớp kiểm soát khác cần có:**

- SQL: **parameterized queries** và quyền database phù hợp.
- HTML/UI: **encoding/escaping đúng ngữ cảnh hiển thị**, quy định nội dung rich text khi hỗ trợ; không tin nội dung người dùng là HTML an toàn.
- Tệp: kiểm tra loại, nội dung, kích thước và pipeline bảo vệ; không thực thi nội dung được tải lên.
- API: rate limit, auth, CSRF controls theo bối cảnh và phân quyền đối tượng.
- Parser: giới hạn kích thước/độ sâu/số phần tử, timeout hợp lý.
- Log: không ghi token, mật khẩu, mã xác minh, tài liệu định danh hoặc thông tin nhạy cảm vào dòng lỗi.
- Thao tác quan trọng: idempotency và transaction để retry không ghi sai nhiều lần.

Một bộ kiểm tra chỉ nhận chữ số cho tên học viên là **không đúng mục đích**; bảo mật cần được xử lý đúng ở lớp đầu ra và hệ thống, tránh gây loại trừ người dùng có dữ liệu hợp lệ.

## 20. Kiểm tra file upload, CSV và import hàng loạt

Hệ thống thường nhận dữ liệu không qua form trực tiếp, ví dụ file danh sách học viên B2B hoặc tài liệu hỗ trợ. Đây là nơi lỗi **định dạng, định danh và giới hạn người nhận** dễ kết hợp với nhau.

### Rủi ro upload

| Yếu tố | Cần kiểm tra | Vì sao quan trọng |
|---|---|---|
| **Kích thước, số tệp, độ sâu và tỷ lệ nén** | Giới hạn chống file rất lớn, zip bomb, parser quá tải. | Tránh gián đoạn, dữ liệu lỗi và lạm dụng. |
| **Định dạng và nội dung thực** | Không tin hoàn toàn MIME/đuôi file do client khai. | Ngăn tải tệp giả dạng hoặc nội dung nguy hiểm. |
| **Tài liệu cá nhân bên trong** | Có dữ liệu nhạy cảm, người thứ ba, metadata ảnh/file không? | Không đưa sang kênh rộng hoặc log. |
| **Tên tệp** | Không tin đường dẫn, ký tự đặc biệt, tên trùng. | Tránh path traversal, ghi đè và lộ metadata. |
| **Kiểm soát truy cập** | Ai có thể tải lên, xem, tải xuống, xóa? | File hỗ trợ có thể chứa dữ liệu cá nhân nhiều người. |
| **Chống mã độc và kiểm tra nội dung** | Pipeline kiểm soát trước khi công bố/xử lý theo rủi ro. | Không thực thi nội dung không tin cậy. |
| **Retention** | Tệp gốc và bản trích xuất giữ bao lâu? | Không giữ mãi file import sau khi đã hoàn tất mục đích. |

### CSV đặc biệt cần chú ý

- **Encoding:** UTF-8, có/không BOM, dấu tiếng Việt và ký tự tổ hợp.
- **Delimiter:** dấu phẩy/chấm phẩy/tab; phải quy định hoặc phát hiện có kiểm soát.
- **Header:** tên cột, phiên bản schema, cột lạ hoặc thiếu; không ánh xạ theo thứ tự mù.
- **Giá trị ngày:** không tự hiểu `03/04/2026`.
- **Số điện thoại/ID:** đọc dưới dạng **chuỗi** để tránh mất số 0 đầu, làm tròn khoa học hoặc đổi định dạng bởi bảng tính.
- **Dòng trùng và khoảng trắng:** cần chính sách dedup; không tự gộp theo tên.
- **CSV formula injection:** giá trị có thể bắt đầu `=`, `+`, `-`, `@`; khi xuất cho công cụ bảng tính phải kiểm soát để dữ liệu không bị diễn giải là công thức.
- **Dòng lỗi:** phản hồi theo số dòng/mã bản ghi, hạn chế echo toàn bộ dữ liệu cá nhân.

**Ví dụ:** file học viên ghi `001234` ở mã nhân viên; công cụ spreadsheet tự đổi thành `1234`. Mã này có thể trỏ đến người khác hoặc không tìm thấy dữ liệu. Đội nhập liệu cần định nghĩa kiểu và định dạng **trước khi nhập**, không “sửa bằng cách đoán tên gần nhất”.

## 21. Lỗi một phần khi import: quarantine và xử lý an toàn

Nhập 10.000 dòng không nên chỉ có hai trạng thái “thành công hết” hoặc “thất bại hết” nếu hệ thống cần xử lý lỗi có kiểm soát. Nhưng **partial success** cũng không nên tạo dữ liệu sai âm thầm.

### Một quy trình có kiểm soát

1. Nhận tệp vào khu vực **cách ly quyền phù hợp**, xác nhận nguồn và mục đích.
2. Kiểm tra encoding, header, schema version, kích thước và nội dung độc hại.
3. Kiểm tra từng dòng về cấu trúc/kiểu/ngữ nghĩa và các liên kết quan trọng.
4. Đối chiếu **tenant/chương trình/người gửi có thẩm quyền** trước khi tạo bản ghi.
5. Báo số lượng hợp lệ/lỗi, mã lỗi và vị trí dòng, không tiết lộ giá trị nhạy cảm không cần.
6. Quyết định **all-or-nothing** hoặc **partial import** theo tính nhất quán nghiệp vụ đã định nghĩa.
7. Với dòng bị lỗi, lưu **lý do tối thiểu** và thời hạn xử lý; không giữ bản sao vô thời hạn.
8. Hỗ trợ sửa và nhập lại bằng **idempotency/correlation**, không nhân đôi hồ sơ.
9. Ghi bằng chứng kết quả và xử lý file gốc/bản tạm theo lịch.
10. Đối soát downstream và gửi thông tin phù hợp nếu có ảnh hưởng tới người học.

**Không tự động gán học viên vào tài khoản “gần giống nhất”** khi trùng tên hoặc sai email. Khi không đủ tin cậy, cần trạng thái chờ kiểm tra và bảo vệ tránh tiết lộ nhầm.

## 22. Định dạng và chất lượng dữ liệu sự kiện, SDK, webhook

Dữ liệu từ event bus hay bên thứ ba thường được xem là “máy tạo nên chắc chắn đúng”. Điều đó không chính xác.

### Ví dụ event tiến độ

~~~json
{
  "event_id": "EVT-9AC2",
  "schema_version": 2,
  "event_type": "LESSON_COMPLETED",
  "subject_ref": "SERVER_SIDE_LEARNER_REF",
  "course_ref": "COURSE-PRIVACY-01",
  "lesson_ref": "LESSON-04",
  "occurred_at": "2026-11-30T04:15:00Z",
  "source": "trusted_learning_service"
}
~~~

Đây là minh họa. Các trường `subject_ref` hoặc `event_id` có thể là dữ liệu cá nhân khi có đường liên kết; không tự xem vô danh.

### Những điểm kiểm tra

- **Schema version** và khả năng tương thích khi producer/consumer thay đổi.
- **Nguồn tin cậy/chữ ký** cho webhook khi phù hợp; không chấp nhận một field `source` tự khai là xác thực.
- **Timestamp nguồn và thời điểm nhận**, xử lý sự kiện tới muộn hoặc sai thứ tự.
- **Idempotency** cho event lặp, tránh hai lần hoàn thành hoặc gửi nhiều email.
- **Quan hệ subject–course–tenant** được kiểm chứng ở hệ thống có thẩm quyền.
- **Dữ liệu ngoài mục đích** không tự lan sang mọi consumer mới.
- **Phân biệt trạng thái gốc và suy luận**, không ghi dự đoán của model thành sự kiện người dùng xác nhận.
- **Dead-letter queue** có quyền, retention và dữ liệu tối thiểu; không trở thành kho payload có thông tin cá nhân không hạn.

## 23. Dữ liệu cá nhân nhạy cảm trong trường văn bản tự do

Trường `support_message`, `feedback` hoặc file đính kèm có thể chứa những thông tin người dùng không được yêu cầu khai: sức khỏe, hoàn cảnh gia đình, dữ liệu người thứ ba, mật khẩu, thông tin tài chính.

### Nguyên tắc xử lý

- **Giải thích tại điểm thu** loại thông tin cần cho hỗ trợ, không yêu cầu người dùng gửi giấy tờ hoặc thông tin nhạy cảm ngoài nhu cầu.
- **Giới hạn độ dài, loại tệp và quyền**, nhưng đừng dùng “lọc từ nhạy cảm” làm điều kiện đủ để bảo vệ.
- Có quy trình **phát hiện/redact thông tin bí mật** khi phù hợp, kiểm tra false positive/negative và không tự đưa dữ liệu gốc vào hệ thống phân tích rộng.
- **Không dùng ticket hỗ trợ làm dữ liệu training AI hoặc marketing mặc định** chỉ vì văn bản có sẵn.
- Nhân viên Support có quyền tối thiểu; khi cần chuyển Security/Privacy, chỉ chia sẻ thông tin thực sự cần.
- Retention của tài liệu hỗ trợ cần bao gồm **đính kèm, bản sao, log và vendor**.
- Nếu xuất hiện thông tin của người thứ ba, xem trách nhiệm bảo vệ trước khi chuyển hoặc trả lời yêu cầu quyền.

**Đầu vào có đúng định dạng không phải là câu hỏi quan trọng nhất khi người dùng vô tình gửi số thẻ hoặc mã xác thực vào chat.** Cần thiết kế cách giảm thu, xử lý sự cố, không nhân bản và xóa theo điều kiện áp dụng.

## 24. Dữ liệu đúng định dạng nhưng không chính xác: kiểm soát chất lượng nghiệp vụ

Một dữ liệu có thể qua schema và authorization nhưng vẫn sai thực tế. Ví dụ mã trạng thái `COMPLETED` được ghi từ một event trễ chưa đối soát, hoặc thông tin hồ sơ do bên thứ ba cung cấp đã lỗi thời.

### Các chiều chất lượng thường dùng

| Chiều | Ý nghĩa | Kiểm tra minh họa |
|---|---|---|
| **Validity** | Đúng kiểu, định dạng và quy tắc. | Timestamp có offset, enum hợp lệ. |
| **Completeness** | Đủ trường cần thiết **cho mục đích**, không phải đủ mọi trường có thể thu. | Có mã khóa, bài và trạng thái cần dùng. |
| **Accuracy** | Khớp trạng thái/sự kiện thật ở nguồn tin cậy. | Trạng thái nộp bài trùng kết quả hệ thống chấm. |
| **Consistency** | Không mâu thuẫn giữa hệ thống hoặc trường. | Khóa và bài thuộc cùng chương trình. |
| **Timeliness/Freshness** | Dữ liệu đủ mới cho quyết định. | Báo cáo ghi trạng thái cập nhật lúc nào. |
| **Uniqueness** | Không trùng không mong muốn theo quy tắc hợp lệ. | Event retry không tạo hai lần hoàn thành. |
| **Lineage/Provenance** | Biết nguồn, biến đổi, version và Owner. | Điểm AI gắn model version và nguồn đặc trưng. |
| **Appropriateness** | Dữ liệu được thu và dùng trong phạm vi cần, phù hợp điều kiện. | Không có GPS trong payload tiến độ. |

**Không nhầm accuracy với “model dự đoán đúng 100%”.** Dữ liệu suy luận có bất định và không được diễn đạt như sự thật về động cơ, năng lực hoặc hành vi người dùng.

## 25. Chất lượng dữ liệu và quyền sửa sai

Người dùng có thể chịu tác hại khi dữ liệu sai ảnh hưởng **chứng nhận học, cơ hội đào tạo hoặc đánh giá của doanh nghiệp**. Vì vậy, chất lượng đầu vào cần nối với quyền của chủ thể theo luật áp dụng.

### Ví dụ: tiến độ bị gán sai

1. Event nộp bài mang đúng schema nhưng `subject_ref` trỏ sang tài khoản khác.
2. Hệ thống ghi người A chưa hoàn thành, người B đã hoàn thành.
3. Báo cáo doanh nghiệp phản ánh kết quả sai.
4. Người A muốn sửa, nhưng Support chỉ có thể thay UI chứ không sửa kho BI.
5. Sự sai lệch tiếp tục lan sang dữ liệu suy luận/nhắc học.

### Kiểm soát cần có

- Đảm bảo **subject association** từ nguồn đáng tin và quan hệ record-level.
- Gắn **nguồn, thời điểm và version** để tìm dữ liệu cần sửa.
- Không overwrite âm thầm; có sự kiện sửa/đối soát tương ứng.
- Tìm **bản sao và kết quả dẫn xuất** cần cập nhật, hạn chế dùng kết quả lỗi thời.
- Thiết kế kênh **tiếp nhận privacy request**, xác minh tương xứng và phản hồi trạng thái thật.
- Đánh giá ngoại lệ hoặc yêu cầu lưu trữ theo luật; không giả định mọi dữ liệu đều xóa/đổi tự do.

**Điều quan trọng:** sửa dữ liệu không đồng nghĩa giả mạo lịch sử. Nếu có lý do giữ bằng chứng nguồn, cần tách **hồ sơ lịch sử có quyền hạn** khỏi **trạng thái đang sử dụng cho quyết định** theo quy định phù hợp.

## 26. Privacy-safe logging và xử lý lỗi

Lỗi validation thường phát sinh trong các hệ thống có **mức log cao**. Khi phát hiện payload sai, đội kỹ thuật có thể muốn ghi lại nguyên văn để debug; đây có thể là điểm thu thập dữ liệu vượt mục đích và tạo bản sao không kiểm soát.

### Ghi gì là đủ?

| Thông tin | Nên cân nhắc | Cần hạn chế |
|---|---|---|
| Mã request không suy đoán được | Giúp liên kết lỗi theo quyền. | Không nhúng email/ID giấy tờ. |
| Mã lỗi và tên trường | Hữu ích để phân tích bug. | Không echo giá trị gốc. |
| Phiên bản schema và nguồn dịch vụ | Phát hiện lỗi khi deploy. | Không ghi token xác thực. |
| Loại lỗi (format/type/range) | Đủ để tổng hợp chất lượng. | Không ghi full request body. |
| Thời gian/latency | Cần cho vận hành. | Hạn chế khả năng dựng hồ sơ hành vi không cần. |
| Stack trace có kiểm soát | Có ích trong kênh nội bộ. | Không để email/định danh/secret trong trace phát tán. |

### Lưu ý về dead-letter queue

Một event bị từ chối có thể nằm trong **DLQ** với payload đầy đủ, trong khi dữ liệu gốc đã hết hạn. Phải thiết kế **quyền đọc, mã hóa, giới hạn payload, thời hạn xử lý và thủ tục xóa/khắc phục** cho DLQ như một nơi chứa dữ liệu cá nhân tiềm năng; không coi nó là vùng “ngoài production nên bỏ qua privacy”.

## 27. Mẫu giả mã kiểm tra phía máy chủ

Giả mã minh họa thứ tự kiểm tra, **không phải production code** và không thay thế phân tích luật.

~~~text
function updateResumePosition(request, authContext):
    if not isAuthenticated(authContext):
        return safeError("AUTH_REQUIRED")

    if exceedsSizeOrRateLimit(request):
        return safeError("REQUEST_LIMIT")

    parsed = parseStrictly(request.body)
    if parsed.error:
        return safeError("INVALID_PAYLOAD")

    input = validateSchema(
        parsed.value,
        allowedFields=["course_ref", "lesson_ref", "progress_state"],
        maxDepth=2,
        rejectUnknownFields=true
    )
    if input.error:
        return safeFieldErrors(input.errorCodes)

    subject = trustedSubjectFromSession(authContext)
    scope = trustedProgramAndTenantScope(authContext)

    if not isAuthorizedForCourse(subject, scope, input.course_ref):
        return safeError("RESOURCE_UNAVAILABLE")

    if not lessonBelongsToCourse(input.lesson_ref, input.course_ref):
        return safeError("INVALID_RELATIONSHIP")

    if not processingPurposeApproved("RESUME_LEARNING"):
        return safeError("PROCESSING_NOT_AVAILABLE")

    result = persistIdempotently(
        subjectRef=subject,
        courseRef=input.course_ref,
        lessonRef=input.lesson_ref,
        state=input.progress_state,
        retentionPolicy=approvedRetentionPolicy("RESUME_LEARNING")
    )
    emitMinimumNecessaryEvent(result)
    auditWithoutRawPayload(result.correlationRef, "RESUME_UPDATED")
    return safeSuccess(result.publicFields)
~~~

### Ba điều cần nhớ

1. **Quyền của người học/tenant lấy từ phiên và chính sách ở server**, không từ chuỗi client gửi.
2. **Schema strict và allowlist** ngăn lưu trường thừa; logic phải kiểm tra quan hệ thật giữa khóa và bài.
3. **Không log nguyên payload hoặc phản chiếu dữ liệu** khi từ chối yêu cầu. Cần xem tiếp mục đích/căn cứ, retention, event downstream và quyền cá nhân của hoạt động thực tế.

## 28. Ma trận test: định dạng, ngữ nghĩa, quyền và privacy

Chỉ test “email đúng/sai” là chưa đủ cho một hệ thống có dữ liệu cá nhân.

| Test ID | Đầu vào/tình huống | Kết quả cần xác minh |
|---|---|---|
| **IN-01** | Email có dấu `+` và tên miền khác `.com`. | Không từ chối chỉ vì regex tùy tiện. |
| **IN-02** | Email có định dạng đúng nhưng chưa xác minh. | Không xem là đã chứng minh sở hữu hộp thư. |
| **IN-03** | Tên tiếng Việt với dấu và khoảng trắng hợp lệ. | Không mất dấu, không gộp nhầm danh tính. |
| **IN-04** | Số điện thoại có số 0 đầu và mã quốc gia. | Được giữ như chuỗi, không đổi giá trị do ép số. |
| **IN-05** | Ngày `03/04/2026` trong file import. | Không tự đoán; yêu cầu định dạng xác định hoặc mapping rõ. |
| **IN-06** | Timestamp không có offset khi contract yêu cầu. | Từ chối hoặc hướng dẫn sửa, không suy múi giờ từ IP. |
| **IN-07** | `completion_percent=0`. | Không bị coi là missing/falsy. |
| **IN-08** | `completion_percent=NaN` hoặc 150%. | Phát hiện giá trị không hợp lệ, không im lặng clamp. |
| **IN-09** | Body có `admin_override` hoặc `phone` ngoài allowlist. | Không lưu hoặc tin trường thừa; báo lỗi an toàn. |
| **IN-10** | Client sửa `tenant_id` sang B. | Backend chặn truy cập ngoài quyền. |
| **IN-11** | Cùng email có khóa B2C và khóa B2B. | Không gộp báo cáo doanh nghiệp ngoài phạm vi chương trình. |
| **IN-12** | Event lặp sau retry. | Không ghi hai lần/điều kiện gửi lặp không mong muốn. |
| **IN-13** | Event tới muộn/không theo thứ tự. | Không làm trạng thái mới bị ghi đè bằng dữ liệu cũ sai. |
| **IN-14** | CSV có cột lạ và ID `00123`. | Báo schema/cột lạ; giữ ID dạng chuỗi nếu hợp lệ. |
| **IN-15** | CSV chứa chuỗi bắt đầu ký tự công thức. | Export/import được xử lý an toàn theo bối cảnh spreadsheet. |
| **IN-16** | File upload vượt giới hạn hoặc giả mạo MIME. | Không đưa vào xử lý công khai; lỗi an toàn, log tối thiểu. |
| **IN-17** | Ticket chứa token và dữ liệu nhạy cảm. | Không phát tán vào log/analytics; hạn chế truy cập và retention. |
| **IN-18** | Validator trả lỗi cho email không có tài khoản. | Không lộ danh tính hay thông tin tài khoản khác. |
| **IN-19** | Đội Product thêm GPS vào payload tiến độ. | Change review yêu cầu mục đích; không tự chấp nhận vì format đúng. |
| **IN-20** | Một event bị lỗi nằm trong DLQ. | Có Owner, hạn lưu, phân quyền và cơ chế xử lý dữ liệu nhạy cảm. |
| **IN-21** | Người dùng sửa tiến độ sai. | Đồng bộ dữ liệu gốc và các hệ thống phụ theo phạm vi phù hợp. |
| **IN-22** | API cũ/SDK mới dùng schema version khác. | Có tương thích rõ hoặc từ chối an toàn, không bỏ trường riêng tư tùy tiện. |
| **IN-23** | Người nhập yêu cầu xóa nhưng form chỉ nhận account đang đăng nhập. | Có kênh an toàn thay thế cho người không đăng nhập được. |
| **IN-24** | Dữ liệu đầu vào hợp lệ về format nhưng thiếu căn cứ/mục đích. | Không đưa vào xử lý chưa được phê duyệt. |

Tất cả test nên ưu tiên **dữ liệu giả/tổng hợp**, không dùng hồ sơ người dùng thật chỉ để thử sai định dạng. Kết quả test cần có version schema và Owner.

## 29. Case study: LearnHub nhập học viên doanh nghiệp

**Bối cảnh giả định:** doanh nghiệp A gửi một tệp CSV để phân công khóa học cho 2.000 nhân viên. Tệp có `employee_id`, email, khóa học, ngày hạn, quốc gia và một cột “ghi chú quản lý”. Một số dòng có ID mất số 0, một số ngày không rõ định dạng, cột ghi chú có thông tin sức khỏe và dữ liệu tài khoản B2C trùng email.

### 29.1. Từ yêu cầu nghiệp vụ tới contract

Mục đích là **phân công khóa và thông báo hạn hoàn thành**, không phải lập hồ sơ nhân sự toàn diện. Cần xác định:

- Bộ trường nào thật sự bắt buộc để **phân công đúng người, đúng khóa và hạn**.
- Có cần cột “ghi chú quản lý” không? Nếu không, **không nhập** và không để nó đi vào log.
- `employee_id` thuộc namespace doanh nghiệp nào và có phải định danh duy nhất thực sự không?
- Email sẽ dùng cho lời mời như thế nào, khi nào cần xác minh liên kết tài khoản?
- Hạn khóa là ngày hay timestamp, do **múi giờ chương trình** hay người học quyết định?
- Dữ liệu cá nhân tự mua có được **giữ tách khỏi** chương trình doanh nghiệp không?
- Vai trò tổ chức, phạm vi và điều kiện xử lý cần được Privacy/Legal đánh giá ra sao?

### 29.2. Phân loại lỗi trước khi xử lý

| Dòng/tình huống | Loại lỗi | Tác động | Cách xử lý |
|---|---|---|---|
| `employee_id=00123` thành `123`. | Parse/format integrity. | Gắn sai người nếu tìm kiếm gần đúng. | Chặn/gắn lỗi, không tự ghép dựa trên tên. |
| Hạn `03/04/2026`. | Mơ hồ về format. | Lời nhắc và báo cáo sai hạn. | Yêu cầu dùng format chuẩn được công bố. |
| Email có ký tự `+`. | Có thể bị validator quá chặt. | Loại nhầm người hợp lệ. | Kiểm tra theo thư viện và requirement phù hợp. |
| Ghi chú quản lý chứa thông tin sức khỏe. | Dữ liệu ngoài purpose, có thể nhạy cảm. | Chia sẻ/giữ nội dung riêng tư không cần. | Không nhập cột dư; xử lý tệp nguồn đúng chính sách. |
| Cùng email đã có khóa B2C. | Sai phạm vi identity/tenant. | Lộ lịch sử cá nhân cho doanh nghiệp. | Tách context, chỉ liên kết chương trình theo quyền/điều kiện. |
| Dòng lặp khi upload lần hai. | Idempotency/duplicate. | Gửi nhiều lời mời hoặc tạo trùng hồ sơ. | Correlation và quy tắc xử lý trùng có kiểm soát. |
| Tệp import nằm ở thư mục chung. | Rủi ro xử lý/bảo mật. | Người không có quyền tải danh sách. | Khu vực tiếp nhận giới hạn quyền và retention. |

### 29.3. Quy trình đề xuất

~~~mermaid
flowchart TD
    A["B2B admin gửi file qua kênh phù hợp"] --> B["Xác minh quyền quản trị và tenant"]
    B --> C["Kiểm tra file, encoding, header và schema version"]
    C --> D["Kiểm tra từng dòng và quan hệ program/course"]
    D --> E["Chặn cột ngoài mục đích và dữ liệu không hợp lệ"]
    E --> F{"Dữ liệu đủ tin cậy để gắn người?"}
    F -->|"Chưa"| G["Quarantine tối thiểu + báo lỗi theo dòng"]
    F -->|"Có"| H["Nhập theo scope và transaction/idempotency"]
    H --> I["Gửi lời mời với payload tối thiểu"]
    I --> J["Đối soát kết quả, xử lý bản sao và hạn lưu"]
    G --> K["Người có quyền sửa và import lại"]
    K --> C
~~~

### 29.4. Cách phản hồi lỗi có trách nhiệm

Thay vì gửi lại toàn bộ file với nội dung sức khỏe nhạy cảm, có thể trả:

> “Có 23 dòng cần sửa: 9 lỗi định dạng ngày, 8 mã nhân viên không khớp phạm vi chương trình, 6 dòng trùng. Vui lòng tải tệp báo lỗi **đã giảm thông tin** qua cổng quản trị an toàn.”

Nếu cần chỉ rõ dòng nào để sửa, báo cáo lỗi cần **chỉ hiện trường tối thiểu** và bảo vệ người có quyền xem. Không gửi dữ liệu người học khác tới người đã nhập sai tenant.

### 29.5. Đánh giá kết quả

Không chỉ hỏi “Có nhập được 2.000 dòng không?”. Cần xác minh **không mất số 0, không gộp người sai, không nhận cột dư, không leak log, không lẫn B2C/B2B, không gửi lời mời sai**, và có bằng chứng về dữ liệu lỗi/bản sao sẽ được xử lý khi mục đích kết thúc.

## 30. Chỉ số chất lượng và khả năng quan sát an toàn

Đo lường để tìm lỗi cần sửa, không biến hệ thống kiểm thử thành kho dữ liệu hành vi mới.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| **Tỷ lệ request sai schema** | Client/SDK dùng sai version hoặc contract. | Đếm mã lỗi, không log nguyên payload. |
| **Tỷ lệ trường dư** | Có thay đổi không được phê duyệt hoặc SDK thu quá mức. | Phân loại theo purpose, Owner và mức tác động. |
| **Tỷ lệ parse ngày thất bại** | Format/múi giờ người dùng hoặc đối tác không thống nhất. | Không suy đoán ngày để giảm tỷ lệ lỗi. |
| **Tỷ lệ dữ liệu không khớp identity/tenant** | Có nguy cơ gán nhầm hoặc vượt quyền. | Ưu tiên điều tra theo rủi ro riêng tư; không tự gộp. |
| **Số sự kiện trùng/đến muộn** | Pipeline thiếu idempotency/thứ tự. | Đánh giá ảnh hưởng đến trạng thái và báo cáo người dùng. |
| **Quy mô DLQ và tuổi tồn** | Dữ liệu lỗi chưa được xử lý hoặc giữ quá lâu. | Phải có retention và quyền truy cập. |
| **Tỷ lệ sửa thành công dữ liệu sai** | Chất lượng workflow sửa và đồng bộ. | Chỉ “đã cập nhật UI” chưa chứng minh downstream đúng. |
| **Sai lệch API–contract** | Trường thực tế và schema phê duyệt khác nhau. | Có thể cần chặn release khi thêm trường mới. |
| **Lỗi phản hồi tiết lộ dữ liệu** | Error message/stack trace có thông tin cá nhân hoặc bí mật. | Một lỗi ít gặp vẫn có thể rất nghiêm trọng. |
| **Lỗi dữ liệu theo nhóm thiết bị/ngôn ngữ** | Validator loại trừ nhóm người dùng hợp lệ. | Không suy luận đặc điểm nhạy cảm chỉ từ thống kê lỗi. |

**Không tối ưu chỉ số bằng cách bỏ validation** hoặc ép mọi đầu vào bất thường thành một giá trị mặc định. Cần giảm lỗi qua **thiết kế trải nghiệm, data contract, khả năng nhập và hướng dẫn**.

## 31. Khi nào cần tăng mức đánh giá rủi ro hoặc PIA/DPIA?

Những dấu hiệu có thể yêu cầu review chuyên sâu theo quy trình và pháp luật áp dụng:

- Thu thêm **dữ liệu nhạy cảm hoặc nhóm dữ liệu được bảo vệ tăng cường**.
- Đổi nguồn từ **người dùng tự khai** sang **dữ liệu đối tác/quan sát/suy luận**.
- Liên kết **B2C, B2B, HR, tài khoản và các nguồn khác** để xây hồ sơ mới.
- Xác minh danh tính bằng **ảnh giấy tờ, sinh trắc hoặc phương thức xâm phạm hơn**.
- Dùng lỗi đầu vào hoặc dữ liệu suy luận để **ra quyết định ảnh hưởng tới cơ hội cá nhân**.
- Theo dõi hành vi quy mô lớn hoặc giữ raw events lâu.
- Thêm bên nhận, SDK, vendor hoặc **chuyển dữ liệu** với điều kiện mới.
- Tạo quy trình đối chiếu/ghép dữ liệu mà sai sót có thể gây **lộ dữ liệu người khác**.
- Thay đổi luồng xóa/sửa dữ liệu hoặc thời hạn để xử lý lỗi chất lượng.

**PIA** giúp đánh giá tác động riêng tư; **DPIA** có điều kiện và nghĩa vụ riêng trong một số khung pháp luật. Không tự kết luận có/không phải DPIA dựa trên số dòng code hay một bảng chấm điểm nội bộ. Product cần cung cấp bối cảnh, Privacy/Legal đánh giá điều kiện và các biện pháp phải được kiểm thử thực tế.

## 32. RACI: ai chịu trách nhiệm với chất lượng đầu vào?

RACI sau là ví dụ phân vai vận hành; trách nhiệm pháp lý của tổ chức và thẩm quyền cụ thể phải được xác định riêng.

| Công việc | Product | Engineering | Data/Analytics | Privacy/Legal | Security/Ops |
|---|---|---|---|---|---|
| Xác định mục đích, loại trường cần thu và phần loại bỏ. | **A/R** về yêu cầu | C | C | C về điều kiện | C |
| Thiết kế schema, validation, API response và kiểm soát quyền. | C | **A/R** | C | C | C |
| Đánh giá căn cứ, minh bạch, quyền và nhu cầu PIA/DPIA. | C | C | C | **A/R** trong phạm vi thẩm quyền | C |
| Định nghĩa độ tin cậy, nguồn dữ liệu và chất lượng pipeline. | C | R | **A/R** trong domain dữ liệu | C | C |
| Xử lý tệp upload, log, lạm dụng, lỗi hệ thống. | C | **R** | C | C | **A/R** theo chức năng |
| Quy trình sửa sai, DSAR và đối soát hệ thống liên quan. | C/R về UX | R theo hệ thống | R theo dữ liệu | C và đánh giá quyền | R về điều phối khi được giao |
| Kiểm thử và release gate. | **A** trong thẩm quyền sản phẩm | **R** kỹ thuật | R chất lượng | C về điều kiện bắt buộc | C/R |
| Review khi thêm trường, nguồn, người nhận hoặc model. | **R** khởi tạo | R về tác động | R về lineage | **R** review pháp lý | C |

**Không nên để một trường dữ liệu không có Owner**: khi có lỗi định danh, ai chịu trách nhiệm xác định nguồn đúng, sửa downstream và phản hồi ảnh hưởng đến cá nhân? Quy trình không hoàn tất chỉ vì “đã tạo bug”.

## 33. Anti-pattern thường gặp

1. **“Regex qua thì dữ liệu đúng.”** Định dạng không chứng minh nguồn, tính thật hoặc điều kiện xử lý.
2. **“Frontend đã validate nên backend không cần.”** API, SDK và import có thể bỏ qua UI.
3. **“Càng nhiều trường càng dễ kiểm tra danh tính.”** Có thể thu quá mức và tạo rủi ro mới.
4. **“Email giống nhau nghĩa là cùng một người trong mọi tenant.”** Có nguy cơ ghép dữ liệu B2C/B2B sai.
5. **“Số điện thoại là number.”** Dễ mất 0 đầu và dấu +.
6. **“Ngày tháng có thể đoán theo locale máy chủ.”** Có thể đảo ngày/tháng hoặc lệch timezone.
7. **“Tên người chỉ gồm A–Z.”** Loại trừ tên tiếng Việt và người dùng quốc tế.
8. **“Không có giá trị tức là bằng 0.”** Gây sai trạng thái học và báo cáo.
9. **“Dữ liệu mô hình là kết quả chính xác.”** Suy luận luôn có phạm vi và bất định.
10. **“Thêm field mới vào JSON không ảnh hưởng privacy.”** Có thể tạo mục đích/luồng/retention mới.
11. **“Ghi raw request khi validation fail cho dễ debug.”** Dữ liệu không hợp lệ vẫn cần được bảo vệ.
12. **“DLQ là chỗ dữ liệu lỗi, không cần thời hạn.”** Vẫn có dữ liệu cá nhân và bản sao.
13. **“Nén file là đủ ngăn tấn công upload.”** Cần giới hạn và kiểm soát parser/nội dung.
14. **“Nếu parse được CSV thì dữ liệu đúng.”** Có thể mất ID, sai cột, mơ hồ ngày và công thức.
15. **“Import lỗi thì gán người gần giống nhất.”** Có thể lộ và làm sai hồ sơ.
16. **“Mã tenant trong body là bằng chứng quyền.”** Phải kiểm tra backend authorization.
17. **“Giấu thông tin trên UI là không còn dữ liệu.”** API/log/event vẫn có thể chứa trường thừa.
18. **“Mọi lỗi đều trả nguyên giá trị để user sửa.”** Có thể lộ dữ liệu khác và tăng diện tấn công.
19. **“Trạng thái đồng ý missing = true.”** Có thể làm sai quyền lựa chọn.
20. **“Validation càng chặt càng tốt.”** Quá chặt, sai ngữ cảnh có thể loại trừ người dùng hoặc ép cung cấp thông tin khác.
21. **“Dữ liệu hết hạn tự biến mất ở mọi nơi.”** Cần đối soát nguồn, cache, BI, vendor và backup.
22. **“Chất lượng dữ liệu chỉ là KPI của Data.”** Product, Support, Privacy và Engineering đều có trách nhiệm với hậu quả cho cá nhân.

## 34. Bài tập có lời giải

### Bài 1 — Email hợp lệ bị từ chối

**Tình huống:** validator từ chối mọi email có `+` hoặc tên miền không phải `.com`.

**Gợi ý:** Đây là kiểm tra cú pháp quá hẹp. Xem thư viện/tiêu chuẩn và phạm vi hỗ trợ địa chỉ của hệ thống, phân biệt cú pháp với khả năng nhận thư và xác minh sở hữu; không ép người dùng tạo email khác chỉ vì regex tiện dụng.

### Bài 2 — Thu số điện thoại để giảm hồ sơ trùng

**Tình huống:** Product yêu cầu số điện thoại bắt buộc cho tính năng học lại bài để “xác định tài khoản chắc chắn”.

**Gợi ý:** Trước tiên dùng phiên xác thực/subject ID và điều kiện bảo mật phù hợp. Đánh giá liệu số điện thoại có thật cần thiết; không thu thêm mặc định vì có thể giảm nhầm lẫn bằng phương án ít dữ liệu hơn.

### Bài 3 — Dữ liệu hợp lệ nhưng sai tenant

**Tình huống:** request nhập đúng `learner_ref` và `course_ref` nhưng gán sang doanh nghiệp B vì body khai `tenant_id=B`.

**Gợi ý:** Schema valid không đủ. Kiểm tra quyền từ server, mối quan hệ học viên–chương trình–tenant và không tin claim client; không tự ghi dữ liệu sang tenant khác.

### Bài 4 — Date import gây báo cáo sai

**Tình huống:** `03/04/2026` được đọc là ngày 4/3 thay vì 3/4, học viên bị báo quá hạn.

**Gợi ý:** Xác định định dạng ngày duy nhất trong data contract, hỗ trợ preview và lỗi rõ, không tự đoán. Với dữ liệu sai đã lan truyền, xem sửa trạng thái và báo cáo downstream theo phạm vi phù hợp.

### Bài 5 — API trả dữ liệu thừa

**Tình huống:** UI chỉ hiển thị bài gần nhất nhưng API trả email, điểm chi tiết và ticket hỗ trợ.

**Gợi ý:** Data minimization phải thực thi ở response, không chỉ ở UI. Thiết kế DTO/allowlist, authorization, snapshot tests và kiểm tra log/cache liên quan.

### Bài 6 — Validation error có PII

**Tình huống:** log ghi “Không hợp lệ: email X, số giấy tờ Y, nội dung hỗ trợ Z”, được gửi vào APM dùng chung.

**Gợi ý:** Giảm log thành mã lỗi, field và correlation ID; giới hạn quyền và retention, bảo vệ dữ liệu lỗi. Cần đánh giá dữ liệu đã gửi vào APM và xử lý theo quy trình, không chỉ sửa dòng code mới.

### Bài 7 — Event đến muộn

**Tình huống:** sự kiện “bài chưa hoàn thành” đến sau sự kiện “đã hoàn thành”, ghi đè trạng thái rồi gửi thông báo nhắc sai.

**Gợi ý:** Dùng version, thứ tự nguồn, timestamp đáng tin và quy tắc reconciliation; tránh cập nhật mù. Đánh giá ảnh hưởng đến người học và bên nhận báo cáo, có đường sửa dữ liệu khi cần.

### Bài 8 — Tệp B2B có ghi chú nhạy cảm

**Tình huống:** doanh nghiệp A tải file phân công có cột thông tin sức khỏe của nhân viên dù LearnHub chỉ cần mã, email và khóa.

**Gợi ý:** Thiết kế contract loại cột dư, tiếp nhận tệp an toàn, tránh log thông tin nhạy cảm, thông báo lỗi phù hợp và xử lý/xóa tệp nguồn theo điều kiện áp dụng. Không thu dữ liệu thêm vì file đã gửi.

### Bài 9 — Điểm AI chưa kiểm chứng

**Tình huống:** một học viên bị gán nguy cơ bỏ khóa cao do event lỗi, quản trị viên doanh nghiệp dùng nhãn này đánh giá nhân viên.

**Gợi ý:** Cần phân biệt dữ liệu suy luận với sự thật, đánh giá mục đích và người nhận, chất lượng đầu vào, hậu quả với cá nhân, khả năng sửa sai và PIA/DPIA nếu phù hợp. Không chỉ chỉnh số cho về miền 0–1.

### Bài 10 — Trạng thái đồng ý bị mặc định sai

**Tình huống:** trường `consent_state` thiếu được server biến thành `GRANTED` để giữ chức năng hoạt động.

**Gợi ý:** Không được tự biến thiếu dữ liệu thành đồng ý. Xác định hoạt động nào thực sự dựa trên sự đồng ý, ý nghĩa trạng thái chưa hỏi/từ chối/rút, kiểm tra điều kiện luật và chặn luồng phụ thuộc khi chưa đáp ứng.

## 35. Checklist triển khai

- [ ] Có **mục đích cụ thể** và căn cứ/điều kiện xử lý được xem xét cho từng nhóm dữ liệu?
- [ ] Đã loại các trường **không cần** trước khi xây validation, gồm dữ liệu phụ do SDK/telemetry tạo ra?
- [ ] Input contract ghi **tên, type, nullable, format, length, enum, đơn vị, semantic rule và source**?
- [ ] Đã định nghĩa rõ **missing, null, empty, whitespace, zero, false** cho từng trường?
- [ ] **Unicode, tên tiếng Việt, email, số điện thoại, date/timestamp/timezone** được kiểm thử với trường hợp hợp lệ đa dạng?
- [ ] Client có thể hướng dẫn người nhập nhưng **server vẫn kiểm tra độc lập**?
- [ ] Có **allowlist field**, giới hạn kích thước/độ sâu, chống mass assignment và dữ liệu ngoài schema?
- [ ] **Subject/tenant/program/record ownership** được xác định từ nguồn đáng tin và kiểm tra ở backend?
- [ ] **Dữ liệu B2B/B2C** không bị tự ghép theo email hoặc tên?
- [ ] Giá trị đầu vào có **quan hệ ngữ nghĩa** phù hợp với các trường/hệ thống khác?
- [ ] Quy tắc **source of truth, freshness, idempotency, event ordering** đã được xác định?
- [ ] CSV/upload có kiểm soát **encoding, header, cột thừa, ID số 0 đầu, ngày, công thức, file độc hại và metadata**?
- [ ] File import lỗi có **quarantine, quyền, retention, Owner** và cách sửa không tiết lộ dữ liệu khác?
- [ ] Lỗi validation và log **không echo PII/secret/raw payload** ngoài điều cần thiết?
- [ ] Hệ thống có kiểm soát **account enumeration, injection, rate limit, parser abuse và file upload** phù hợp?
- [ ] SDK/event/API downstream có **schema version, allowed consumer, purpose** và đường kiểm soát thay đổi?
- [ ] Dữ liệu **suy luận/AI** được phân biệt với sự thật, có mô tả độ bất định, nguồn và người nhận?
- [ ] Chất lượng dữ liệu có gắn với **quyền truy cập, sửa, xóa và xử lý sai lệch downstream** theo luật áp dụng?
- [ ] Có **retention** cho cả raw input, staging, DLQ, log, BI, cache, export và vendor?
- [ ] Bộ test dùng dữ liệu giả, có **negative tests, boundary tests, authorization và privacy regression**?
- [ ] Metrics theo dõi **lỗi định dạng, lệch contract, sai tenant, lỗi sửa đồng bộ** và không thu quá mức để đo?
- [ ] Khi thêm trường, nguồn, model, bên nhận hoặc mục đích, có **review Privacy/Security/Data Owner** đúng mức?
- [ ] Với hoạt động có tác động đáng kể, đã xem nhu cầu **privacy risk assessment/PIA/DPIA** theo điều kiện áp dụng?
- [ ] Release có **Owner và bằng chứng** cho các kiểm soát quan trọng, không chỉ “regex unit test pass”?

## 36. Ghi nhớ

**Kiểm tra định dạng và chất lượng đầu vào** không chỉ là chấp nhận một chuỗi theo regex hoặc parse được JSON. Kiểm tra tốt phải đảm bảo **dữ liệu cần thiết cho mục đích, cấu trúc và ngữ nghĩa rõ ràng, nguồn/định danh đáng tin, quyền truy cập đúng người, không tạo bản sao hoặc lỗi làm lộ thông tin**, và có cơ chế sửa khi dữ liệu sai lan qua các hệ thống.

Hãy đi theo chuỗi: **Mục đích → trường tối thiểu → hợp đồng dữ liệu → kiểm tra cấu trúc/ngữ nghĩa → xác minh nguồn và quyền → xử lý lỗi an toàn → bảo vệ downstream → retention và quyền của cá nhân → giám sát và sửa sai**.

**Thông điệp cuối:** Validation là một phần của **Privacy by Design** chỉ khi nó giúp hệ thống **thu đúng dữ liệu, gắn đúng người, dùng đúng mục đích, không chia sẻ ngoài phạm vi và sửa/xóa có thể kiểm chứng** — chứ không chỉ vì biểu mẫu không còn báo lỗi.
