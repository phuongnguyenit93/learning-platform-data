# Rà soát quyền truy cập định kỳ: bảo vệ dữ liệu cá nhân bằng quyền tối thiểu và bằng chứng kiểm toán

> **Chương:** Đánh giá và audit  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trên toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích **rà soát quyền truy cập định kỳ (periodic access review/access recertification)** là gì, tại sao cần thực hiện riêng cho dữ liệu cá nhân và tại sao nó khác hoạt động ghi log đăng nhập.
2. Xác định **ai, bằng quyền nào, truy cập được dữ liệu gì, cho mục đích nào và trong bao lâu**, kể cả quyền gián tiếp từ nhóm, vai trò, API, token và tài khoản dịch vụ.
3. Thiết kế phạm vi và nhịp rà soát **dựa trên rủi ro**, ưu tiên dữ liệu nhạy cảm, dữ liệu trẻ em, quyền xuất dữ liệu và tài khoản đặc quyền.
4. Tổ chức các bước thu thập quyền hiệu lực, xác nhận nhu cầu bởi chủ dữ liệu, quyết định giữ/giảm/thu hồi và kiểm tra thay đổi đã được áp dụng.
5. Phát hiện tài khoản không còn chủ, người rời tổ chức, quyền tồn đọng, xung đột nhiệm vụ, chia sẻ bên ngoài và quyền khẩn cấp.
6. Lưu bằng chứng audit có thể kiểm chứng mà **không tạo thêm kho dữ liệu cá nhân không cần thiết**, và đo lường hiệu quả xử lý sau mỗi đợt.

## 2. Rà soát quyền truy cập định kỳ là gì?

Một người có thể được cấp quyền hợp lệ hôm nay nhưng không còn cần quyền đó sau khi đổi vị trí, hoàn thành dự án, kết thúc hợp đồng hoặc đổi mục đích xử lý dữ liệu.

**Rà soát quyền truy cập định kỳ** là quy trình có kế hoạch để kiểm tra lại những quyền đang tồn tại, so với nhiệm vụ hiện tại, mục đích xử lý, phân loại dữ liệu và chính sách; sau đó **ghi quyết định và xác minh quyền đã được sửa hoặc thu hồi thực sự**.

Nó cần trả lời năm câu hỏi:

- **Ai?** Người lao động, người hỗ trợ, nhà cung cấp, người dùng, service account, bot, ứng dụng tích hợp hay danh tính máy?
- **Được làm gì?** Đọc, sửa, tải xuống, xuất hàng loạt, chia sẻ, xóa, cấp quyền, giải mã, xem log hoặc chạy truy vấn.
- **Với dữ liệu nào?** Hồ sơ tài khoản, vị trí, sức khỏe, danh bạ, dữ liệu nhân sự, dữ liệu trẻ em, thông tin thanh toán, bản sao lưu hoặc dữ liệu giả danh.
- **Vì sao và đến bao giờ?** Nhiệm vụ nghiệp vụ cụ thể, mục đích phù hợp, người phê duyệt, thời hạn và điều kiện kết thúc.
- **Kiểm chứng thế nào?** Cấu hình quyền hiệu lực, kết quả thử quyền, bằng chứng phê duyệt, ticket xử lý và audit trail.

Rà soát không chỉ là gửi bảng danh sách cho quản lý rồi yêu cầu ký “đã xem”. Nếu quyền rộng vẫn còn trên hệ thống sau chữ ký, rủi ro chưa giảm.

### 2.1. Ý nghĩa đối với quyền riêng tư

Một nhân viên được phép mở toàn bộ hồ sơ khách hàng có thể không cần toàn bộ trường dữ liệu để giải quyết yêu cầu hỗ trợ. Một nhà cung cấp có quyền tải dữ liệu vị trí có thể đã hết hợp đồng. Một nhóm phân tích có thể đang xem dữ liệu cá nhân gốc trong khi chỉ cần số liệu tổng hợp.

Vì vậy, rà soát quyền truy cập là một biện pháp thực hành của **giới hạn mục đích, tối thiểu hóa dữ liệu, nguyên tắc cần biết (need-to-know), quyền tối thiểu (least privilege)** và trách nhiệm giải trình; nó cũng góp phần giảm thiểu hậu quả khi tài khoản bị chiếm quyền.

## 3. Phân biệt các hoạt động thường bị nhầm

| Hoạt động | Câu hỏi chính | Sản phẩm đầu ra |
|---|---|---|
| **Cấp quyền ban đầu** | Ai cần quyền nào để bắt đầu nhiệm vụ? | Yêu cầu, phê duyệt và quyền được cấp |
| **Rà soát quyền định kỳ** | Quyền hiện còn phù hợp với nhiệm vụ và rủi ro không? | Quyết định giữ/giảm/thu hồi, bằng chứng áp dụng |
| **Thu hồi theo sự kiện (JML)** | Khi người vào, chuyển hoặc rời tổ chức, phải thay đổi quyền nào ngay? | Quyền cập nhật kịp thời theo sự kiện |
| **Giám sát truy cập liên tục** | Có hành vi đáng ngờ, bất thường hay vượt ngưỡng không? | Alert, điều tra và xử lý |
| **Kiểm toán quyền truy cập** | Quy trình và kiểm soát có được thiết kế/thực thi hiệu quả không? | Phát hiện, kết luận, khuyến nghị và bằng chứng |
| **Rà soát mục đích và thời hạn dữ liệu** | Có cần tiếp tục thu thập hoặc giữ dữ liệu này không? | Giảm dữ liệu, thay đổi chính sách lưu giữ/xóa |
| **Đánh giá DPIA/PIA** | Hoạt động xử lý có rủi ro nào với cá nhân và biện pháp nào cần thiết? | Phân tích tác động, biện pháp và rủi ro còn lại |

**Một đợt rà soát theo quý không thể thay thế việc vô hiệu hóa quyền ngay khi người dùng nghỉ việc.** Ngược lại, cơ chế nghỉ việc hoạt động tốt cũng chưa chứng minh các quyền được tích lũy từ nhiều năm trước vẫn hợp lý.

## 4. Mở phạm vi theo dữ liệu, không chỉ theo tên hệ thống

Một cuộc rà soát chỉ kiểm tra quyền vào ứng dụng chính có thể bỏ sót dữ liệu trong kho phụ, công cụ hỗ trợ, bản xuất hoặc hệ thống nhà cung cấp.

### 4.1. Bản đồ dữ liệu và bề mặt quyền

| Bề mặt | Dữ liệu và quyền cần kiểm tra | Bẫy thường gặp |
|---|---|---|
| **Ứng dụng nghiệp vụ** | Vai trò hỗ trợ, quản trị, xem/sửa/xuất hồ sơ | Role `viewer` vẫn có endpoint export không được bảo vệ |
| **Database/data warehouse** | Quyền bảng, view, schema, truy vấn, quyền quản trị | Quyền kế thừa từ nhóm chung, view tiết lộ PII qua join |
| **Object storage và backup** | Đọc file, list, tạo link, tải snapshot, quyền phục hồi | Người không dùng ứng dụng vẫn tải được bản sao dữ liệu |
| **IAM/SSO và nhóm danh tính** | Nhóm trực tiếp/lồng nhau, vai trò tạm thời, chính sách điều kiện | Quản lý xác nhận nhóm cha nhưng bỏ sót quyền con |
| **Công cụ hỗ trợ/CRM** | Hồ sơ cá nhân, ghi âm, file đính kèm, export | Nhà thầu còn tài khoản sau hợp đồng |
| **Log, APM và hệ thống tìm kiếm** | Log chứa IP, token giả danh, dữ liệu nhạy cảm hoặc URL | Công cụ giám sát có phạm vi xem rộng hơn dữ liệu nghiệp vụ |
| **API, token, service account** | Đọc/ghi theo scope, bulk API, khóa dài hạn | Credential không có người chịu trách nhiệm hoặc không hết hạn |
| **SaaS và nhà cung cấp** | Người dùng bên ngoài, tài khoản hỗ trợ, quyền delegated admin | Không có khả năng nhìn đầy đủ quyền tại phía đối tác |
| **File chia sẻ và công cụ cộng tác** | Link công khai, thư mục nhóm, tệp xuất chứa PII | Quyền qua link hoặc khách mời bị quên |
| **Mô hình phân tích/AI** | Dữ liệu huấn luyện, feature store, prompt log, quyền truy vấn | Tập dữ liệu phái sinh có thể vẫn liên kết với cá nhân |

Không cần mở rộng tất cả phạm vi ngay trong một lần nếu tổ chức có nhiều hệ thống, nhưng phải **lập inventory và quản lý ngoại lệ/phần chưa bao phủ**. Một hệ thống không nằm trong danh sách rà soát không đồng nghĩa nó không chứa dữ liệu cá nhân.

### 4.2. Quyền hiệu lực khác quyền ghi trực tiếp

Quyền hiệu lực (*effective permission*) có thể đến từ:

- Nhóm lồng nhau: A thuộc nhóm B, nhóm B có quyền đọc tập dữ liệu C.
- Vai trò được kế thừa từ dự án, thư mục hoặc tenant.
- Quyền tại lớp ứng dụng cộng với quyền ở API/database.
- Chính sách theo thuộc tính (ABAC), thời gian, mạng, thiết bị, chủ thể hoặc trạng thái khách hàng.
- Khóa API, token OAuth, tài khoản máy và quyền ủy quyền cho ứng dụng.
- Quyền đặc quyền tạm thời và quyền được cấp khi khẩn cấp (*break-glass*).

Chỉ đọc cột `role_name` của bảng user không thể đảm bảo đã biết tất cả quyền đang thực thi. Rà soát phải xét **đường cấp quyền đến tài nguyên và chức năng nhạy cảm**.

## 5. Chọn tần suất rà soát theo rủi ro

Không có một chu kỳ duy nhất thích hợp cho mọi dữ liệu, mọi ngành và mọi hệ thống. Các yêu cầu cụ thể có thể xuất phát từ quy định pháp luật, hợp đồng, tiêu chuẩn, cam kết kiểm toán hoặc chính sách nội bộ. Khi chưa có yêu cầu cố định, hãy xây dựng lịch dựa trên khả năng và hậu quả của việc quyền không còn phù hợp.

| Phạm vi minh họa | Mức ưu tiên | Gợi ý triển khai |
|---|---|---|
| Tài khoản đặc quyền, khóa quản trị dữ liệu, quyền xuất hàng loạt | Rất cao | Giám sát sự kiện liên tục, rà soát định kỳ ngắn hơn và kiểm tra các lần kích hoạt quyền |
| Dữ liệu nhạy cảm, dữ liệu trẻ em, vị trí chính xác, dữ liệu sức khỏe | Cao | Rà soát thường xuyên hơn, phân quyền theo mục đích và người chịu trách nhiệm |
| Tài khoản nhà thầu và đối tác có hạn hợp đồng | Cao | Thu hồi theo ngày hết hạn; rà soát định kỳ để phát hiện trường hợp bị bỏ sót |
| Quyền thông thường với dữ liệu cá nhân cần thiết | Trung bình | Rà soát theo lịch phù hợp cùng sự kiện JML |
| Công cụ chứa thông tin công khai và ít quyền xử lý PII | Thấp hơn | Lịch dựa trên rủi ro và thay đổi cấu hình |

Ví dụ, tổ chức có thể chọn kiểm tra quyền đặc quyền hàng tháng và các quyền khác hằng quý hoặc nửa năm. **Các khoảng thời gian này chỉ để minh họa phương pháp**, không phải ngưỡng pháp lý hoặc chứng nhận đủ cho mọi tổ chức. Quyết định phải được ghi lý do và phê duyệt theo chính sách.

### 5.1. Trigger cần rà soát ngay, ngoài lịch định kỳ

- Người dùng chuyển phòng ban, ngừng tham gia dự án, nghỉ việc hoặc hết hợp đồng.
- Thay đổi người giám hộ, người chăm sóc hoặc quan hệ với khách hàng đối với dữ liệu trẻ em.
- Mở rộng dữ liệu sang loại nhạy cảm hoặc thêm mục đích xử lý mới.
- Bổ sung nhà cung cấp, API export, chức năng chia sẻ và phương thức truy cập từ xa.
- Phát hiện dữ liệu bị xem sai quyền, truy cập chéo tenant hoặc tài khoản bị chiếm.
- Kết quả DPIA/PIA yêu cầu thay đổi giới hạn quyền hoặc hiệu lực kiểm soát.
- Cấu hình IAM/SSO, nhóm hoặc mô hình vai trò thay đổi đáng kể.

Rà soát theo lịch là **lớp bổ sung** cho quản trị quyền theo sự kiện, không phải lý do trì hoãn việc thu hồi rõ ràng.

## 6. Chuẩn bị một đợt rà soát có phạm vi và trách nhiệm rõ

Trước khi yêu cầu các bộ phận xác nhận quyền, nhóm phụ trách cần thống nhất:

1. **Mã đợt và thời điểm chụp quyền** (*snapshot/as-of*), để có thể tái lập danh sách khi quyền thay đổi trong thời gian rà soát.
2. **Danh mục hệ thống và tài nguyên**, phân loại dữ liệu và mục đích xử lý.
3. **Nguồn dữ liệu quyền**, ví dụ IAM, ứng dụng, database, SaaS và danh sách token.
4. **Nguồn trạng thái con người**, như thông tin nhân sự, hợp đồng, nhiệm vụ, quan hệ đối tác hoặc người giám hộ hợp lệ.
5. **Reviewer độc lập phù hợp**: chủ dữ liệu, chủ ứng dụng hoặc quản lý có hiểu nhu cầu; không chỉ người sở hữu quyền tự xác nhận.
6. **Các lựa chọn quyết định và tiêu chí**: giữ, giảm, thu hồi, yêu cầu làm rõ hoặc ngoại lệ có hạn.
7. **Thời hạn xử lý và tuyến chuyển cấp** khi không phản hồi hoặc có rủi ro cao.
8. **Cổng kiểm chứng**: cách xác nhận quyền đã được thay đổi ở hệ thống thực tế.
9. **Nơi lưu bằng chứng và thời hạn**: tối thiểu dữ liệu cá nhân và bảo vệ tài liệu kiểm toán.

### 6.1. Ai chịu trách nhiệm?

| Vai trò | Trách nhiệm |
|---|---|
| **Data owner/chủ hoạt động xử lý** | Xác nhận mục đích và ai thực sự cần dữ liệu |
| **Application/system owner** | Diễn giải quyền thực tế, hỗ trợ sửa cấu hình và bằng chứng hiệu lực |
| **Line manager/quản lý trực tiếp** | Xác minh nhiệm vụ, vai trò, ngày kết thúc nhu cầu của nhân sự |
| **IAM/IT Operations** | Trích xuất entitlement, áp dụng thay đổi, vô hiệu hóa token/tài khoản |
| **Privacy/DPO hoặc chức năng tương đương** | Đánh giá quyền dữ liệu cá nhân, giới hạn mục đích, ngoại lệ và tác động |
| **Security** | Kiểm soát đặc quyền, cảnh báo, SoD, tài khoản phi con người, sự cố |
| **Audit/đánh giá độc lập** | Kiểm tra tính đầy đủ, mẫu bằng chứng và xử lý kết luận |

Tổ chức có thể gộp vai trò khi quy mô nhỏ, nhưng cần tránh việc **một người tự cấp, tự kiểm và tự chấp nhận toàn bộ quyền nhạy cảm của mình** mà không có kiểm soát bù trừ.

## 7. Thu thập danh sách quyền hiệu lực và trạng thái tài khoản

### 7.1. Cần những trường gì trong danh sách rà soát?

Một mẫu phục vụ reviewer có thể gồm:

| Trường | Mục đích |
|---|---|
| `review_id`, `snapshot_at` | Gắn quyền với đợt và thời điểm |
| `principal_ref` | Định danh nội bộ của tài khoản, không dùng email làm khóa chia sẻ rộng |
| `principal_type` | Nhân viên, nhà thầu, khách, dịch vụ, automation |
| `resource_ref` và `data_category` | Phạm vi dữ liệu, loại nhạy cảm |
| `effective_actions` | Đọc, xuất, cập nhật, xóa, cấp quyền |
| `grant_path` | Quyền trực tiếp, nhóm, vai trò, token, policy |
| `business_purpose` | Nhiệm vụ và mục đích được phê duyệt |
| `approver_ref`, `owner_ref` | Người xác nhận và người chịu trách nhiệm |
| `expires_at` hoặc trigger kết thúc | Giới hạn thời gian |
| `last_used_at` nếu đáng tin cậy | Tín hiệu tham khảo, không phải chứng cứ duy nhất |
| `decision`, `decision_reason` | Kết quả và lý do |
| `remediation_ref`, `verified_at` | Tham chiếu thay đổi và xác minh |

Chỉ trích xuất **những trường cần để quyết định**. Không cần mang số giấy tờ, địa chỉ nhà hoặc nội dung hồ sơ khách vào báo cáo quyền chỉ để biết tài khoản có được cấp quyền đọc hay không.

### 7.2. Phân biệt cấu hình quyền và quyền có thể thực hiện

Người dùng có thể thuộc nhóm `support_viewer` nhưng API export cho phép tải mọi hồ sơ; hoặc giao diện đã ẩn nút xuất nhưng token vẫn gọi được endpoint. Do đó cần kiểm tra cả:

- Quyền được cấp theo IAM.
- Chính sách RBAC/ABAC của ứng dụng.
- Quyền theo bản ghi/tenant, mục đích và bối cảnh.
- API, cơ sở dữ liệu, công cụ truy vấn và đường export.
- Quyền cao hơn thông qua vai trò quản trị, thao tác mạo danh (*impersonation*) hoặc chức năng hỗ trợ.
- Quyền truy cập ở bản sao, cache và hệ thống phụ.

**Không dùng quyền trên UI làm bằng chứng duy nhất** rằng dữ liệu không thể truy cập qua API.

### 7.3. Tài khoản không sử dụng chưa hẳn là không cần

`last_used_at` có thể thiếu log, bị lấy mẫu hoặc không phản ánh hoạt động qua token. Mặt khác, một tài khoản khẩn cấp có thể ít sử dụng nhưng vẫn cần theo kịch bản được phê duyệt. Cần đối chiếu nhiệm vụ, chủ sở hữu, phạm vi và mức rủi ro trước khi kết luận.

## 8. Đánh giá tính cần thiết theo mục đích và dữ liệu

Reviewer không nên chỉ hỏi “người này vẫn thuộc phòng ban X chứ?”. Hãy yêu cầu chứng minh nhu cầu **theo loại dữ liệu và hành động**.

### 8.1. Mẫu câu hỏi bắt buộc

- Tài khoản này có đang được sử dụng bởi **đúng người hoặc dịch vụ có trách nhiệm** không?
- Nhiệm vụ nào cần quyền này? Có còn hiệu lực đến cuối đợt rà soát không?
- Có cần **xem toàn bộ hồ sơ**, hay chỉ những hồ sơ được phân công?
- Có cần **trường dữ liệu gốc** (ví dụ số tài khoản đầy đủ), hay chỉ giá trị đã che?
- Có cần quyền **tải/export**, hay chỉ xem có kiểm soát trong ứng dụng?
- Có cần quyền **sửa/xóa/cấp quyền** hay chỉ đọc?
- Có thể giảm từ quyền dài hạn sang quyền **theo phiên, theo yêu cầu, theo thời hạn** không?
- Có đang dùng tài khoản chia sẻ hoặc credential không có chủ sở hữu?
- Quyền có phục vụ một mục đích mới chưa được đánh giá trong Privacy by Design/DPIA không?

### 8.2. Ví dụ quyết định theo quyền tối thiểu

Nhân viên chăm sóc khách hàng có thể cần xem trạng thái giao hàng, nhưng không cần nhìn số thẻ thanh toán hoặc lịch sử vị trí nhiều tháng. Quyết định phù hợp có thể là:

> Giữ quyền xem đơn hàng **được phân công** và trạng thái giao hàng; thu hồi export CSV toàn bộ khách hàng; che các trường không cần thiết; giới hạn quyền hỗ trợ nâng cao theo yêu cầu có ghi nhận.

Đó là quyết định **giảm quyền theo phạm vi**, không chỉ “giữ” hoặc “xóa” tài khoản.

## 9. Quy trình rà soát và xử lý từ đầu đến cuối

~~~mermaid
flowchart TD
    A["Lập phạm vi, dữ liệu và nhịp rà soát theo rủi ro"] --> B["Chụp quyền hiệu lực và trạng thái nhân sự/đối tác"]
    B --> C["Gán reviewer theo chủ dữ liệu và trách nhiệm"]
    C --> D{"Có đủ ngữ cảnh để quyết định?"}
    D -->|Chưa| E["Bổ sung mục đích, grant path và quyền thực tế"]
    E --> D
    D -->|Có| F{"Quyền vẫn cần và tương xứng?"}
    F -->|Giữ| G["Ghi lý do, thời hạn, người duyệt"]
    F -->|Giảm| H["Yêu cầu hạ mức quyền / giới hạn bản ghi"]
    F -->|Thu hồi| I["Vô hiệu hóa quyền, nhóm, token hoặc truy cập"]
    F -->|Ngoại lệ| J["Chuyển cấp, phê duyệt ngoại lệ có thời hạn"]
    H --> K["Thực hiện thay đổi trên hệ thống thật"]
    I --> K
    J --> K
    K --> L["Đo lại quyền hiệu lực và thử truy cập"]
    G --> M["Đối chiếu toàn bộ danh sách và ngoại lệ"]
    L --> M
    M --> N{"Còn quyền quá hạn/chưa xác minh?"}
    N -->|Có| O["Chuyển cấp và xử lý theo chính sách"]
    O --> L
    N -->|Không| P["Đóng đợt, lưu bằng chứng tối thiểu, theo dõi rủi ro"]
~~~

Quy trình đề xuất gồm **ba cổng riêng**: quyết định của người có trách nhiệm, thực hiện thay đổi, và kiểm chứng kỹ thuật. Một ticket ở trạng thái “Closed” không tự chứng minh quyền đã được thu hồi.

### 9.1. Thực hiện theo từng lô nhưng không bỏ sót

Với nhiều hệ thống, có thể chạy theo từng nhóm dữ liệu, ứng dụng hoặc đơn vị. Tuy nhiên mọi dòng quyền phải có một trạng thái cuối **có ý nghĩa**: đã chứng nhận, đã sửa và xác minh, ngoại lệ còn hạn hoặc chưa hoàn thành đã chuyển cấp. Không tự coi những dòng không được reviewer trả lời là được duy trì hợp lệ.

### 9.2. Quyền thay đổi trong khi đang rà soát

Danh sách chụp ngày đầu có thể lỗi thời khi người dùng đổi nhóm vào ngày thứ ba. Trước khi đóng đợt, đối chiếu **snapshot ban đầu với quyền hiệu lực mới nhất** và kiểm tra các quyền phát sinh trong thời gian rà soát. Quyền mới phát sinh đáng kể phải được đưa vào quy trình cấp quyền phù hợp, không bỏ qua vì “ngoài kỳ”.

## 10. Mẫu quyết định reviewer và kết quả xử lý

| Trạng thái | Ý nghĩa | Bằng chứng cần có |
|---|---|---|
| **Giữ nguyên (retain)** | Quyền cần thiết cho mục đích và nhiệm vụ hiện tại | Người duyệt, lý do, dữ liệu/phạm vi, thời điểm và hạn xem lại |
| **Giảm phạm vi (reduce)** | Chỉ một phần quyền còn cần | Entitlement cũ/mới, ticket, bằng chứng đã giảm quyền |
| **Thu hồi (revoke)** | Không còn mục đích hoặc không có người chịu trách nhiệm | Ticket hoặc hành động tự động, thời điểm vô hiệu hóa, xác minh |
| **Tạm đình chỉ (suspend)** | Cần chặn tạm vì rủi ro hoặc thiếu căn cứ | Phạm vi chặn, người quyết định, thời hạn xử lý tiếp |
| **Yêu cầu làm rõ (needs review)** | Thiếu thông tin về tài khoản, quyền, mục đích hoặc reviewer | Hạng mục thiếu, owner, hạn chót và hướng chuyển cấp |
| **Ngoại lệ có hạn (exception)** | Không đáp ứng tiêu chí thông thường nhưng có lý do được phê duyệt theo thẩm quyền | Đánh giá rủi ro, kiểm soát bù trừ, người phê duyệt, thời điểm hết hạn |

**Không được dùng trạng thái “giữ nguyên” cho quyền chưa xác định mục đích chỉ vì người quản lý không phản hồi.** Nếu một ràng buộc pháp luật bắt buộc hoặc chính sách cấm quyền đó, ngoại lệ nội bộ cũng không được coi là cho phép bỏ qua nghĩa vụ.

## 11. Tình huống đặc biệt: nghỉ việc, đổi vai trò và người dùng bên ngoài

### 11.1. Joiner–Mover–Leaver (JML)

- **Joiner:** Quyền mới phải bám theo vai trò, tài nguyên và mục đích có phê duyệt.
- **Mover:** Thu hồi quyền của nhiệm vụ cũ; không chỉ cộng thêm quyền mới vào quyền đã có.
- **Leaver:** Vô hiệu hóa truy cập theo thời điểm phù hợp quy trình an ninh, gồm SSO, phiên, VPN, SaaS, token, khóa API và quyền gián tiếp.

Một nhân viên không còn trong danh sách nhân sự nhưng vẫn có API token hoạt động là tình huống rà soát cần phát hiện và xử lý; không thể chỉ khóa tài khoản web rồi kết luận đã hoàn tất.

### 11.2. Nhà cung cấp và người dùng bên ngoài

Tài khoản nhà thầu, đối tác hoặc khách mời cần có **người bảo trợ nội bộ**, mục đích, dữ liệu được xem, hợp đồng hoặc trách nhiệm liên quan và ngày kết thúc. Trong đợt rà soát, kiểm tra:

- Tài khoản còn gắn với hợp đồng/dự án thực sự đang hiệu lực không?
- Bên nhận có cần dữ liệu gốc hay có thể giảm trường hoặc dùng môi trường dữ liệu giả?
- Người dùng bên ngoài có quyền export hoặc tạo thêm tài khoản không?
- Quyền từ shared link, delegated admin và danh tính liên kết với vendor có hết hạn đúng không?
- Có cơ chế thu hồi khi kết thúc hợp đồng và xác minh trên hệ thống phía nhà cung cấp không?

### 11.3. Dữ liệu trẻ em và quan hệ giám hộ

Quyền truy cập của một người đại diện tới dữ liệu trẻ cần căn cứ và **quan hệ hợp lệ theo bối cảnh**, không chỉ vai trò `guardian`. Khi quan hệ giám hộ hoặc quyền chăm sóc thay đổi, quyền xem vị trí/lịch học có thể phải thay đổi kịp thời. Quy trình cần tính tới tình huống bảo vệ trẻ khỏi người có hành vi gây hại; không tự động mở vị trí cho mọi người lớn trong một “nhóm gia đình”.

## 12. Tài khoản đặc quyền và quyền khẩn cấp

Tài khoản có thể **xuất toàn bộ dữ liệu**, cấp quyền cho người khác, giải mã hoặc đọc backup có mức tác động khác với người chỉ xem một hồ sơ. Vì thế, rà soát đặc quyền cần sâu hơn kiểm tra tên vai trò.

### 12.1. Kiểm tra quyền quản trị thực sự

- Ai có thể thêm người vào nhóm admin?
- Ai quản lý IAM, cấu hình lưu trữ, database, audit log và khóa mã hóa?
- Ai có thể giả danh người dùng, tắt chính sách, đổi TTL hoặc xuất dữ liệu hàng loạt?
- Quyền có được sử dụng qua tài khoản riêng, tạm thời và có truy vết không?
- Có cơ chế phân tách nhiệm vụ (*segregation of duties*, SoD) hoặc kiểm soát bù trừ khi một người vừa có quyền phê duyệt vừa có quyền thực thi không?
- Có tài khoản khẩn cấp dùng khi SSO lỗi? Nó có người quản lý, điều kiện kích hoạt và kiểm tra định kỳ không?

### 12.2. Quyền tạm thời và Just-in-Time

Đối với quyền nhạy cảm nhưng hiếm khi dùng, cân nhắc cấp theo tác vụ với thời hạn ngắn, phê duyệt riêng và tự động thu hồi. Mặc dù quyền tạm thời giảm thời gian phơi lộ, hệ thống vẫn phải kiểm tra **những quyền đã kích hoạt, ai kích hoạt và liệu việc thu hồi thực sự hoàn tất**.

### 12.3. Quyền khẩn cấp không được thành đường vòng thường trực

Một tài khoản break-glass có thể không bao giờ đăng nhập trong quý, nhưng điều này không đủ để xóa nó; đồng thời không phải lý do cho phép tài khoản luôn đăng nhập không kiểm soát. Cần có người chịu trách nhiệm, biện pháp bảo vệ mạnh, quy tắc kích hoạt, kiểm toán việc sử dụng và thủ tục thử khả năng phục hồi phù hợp.

## 13. Danh tính phi con người: service account, token và automation

Trong hệ thống hiện đại, quyền đọc dữ liệu cá nhân có thể được cấp cho **ứng dụng, workload, integration, job ETL và token máy**, không chỉ nhân viên.

| Loại | Ví dụ | Điều cần rà soát |
|---|---|---|
| **Service account** | Worker gửi thông báo | Chủ sở hữu, mục đích, scope API, quyền đọc trường, thời hạn |
| **API key lâu dài** | Tích hợp CRM hoặc hệ thống đối tác | Ai giữ khóa, quyền hiệu lực, vòng đời, bí mật có còn được dùng không? |
| **OAuth client/refresh token** | Ứng dụng được người dùng hoặc quản trị ủy quyền | Scope đã cấp, người dùng/tenant, thu hồi, quyền offline |
| **ETL/warehouse pipeline** | Job copy dữ liệu vào kho báo cáo | Có còn mục đích, dùng được dữ liệu giảm chi tiết hay không? |
| **CI/CD và automation** | Pipeline deploy có thể đọc secret hoặc database | Có đang được cấp quyền dữ liệu sản xuất vượt nhu cầu? |
| **Robot/AI agent có công cụ** | Công cụ tra cứu hồ sơ khách hàng | Người chịu trách nhiệm, giới hạn dữ liệu, phương thức cấp quyền theo tác vụ |

Một tài khoản dịch vụ không có người quản lý hoặc không xác định nhiệm vụ cần được xử lý như **quyền chưa rõ căn cứ**, không mặc nhiên giữ vì sợ ảnh hưởng hệ thống.

### 13.1. Thu hồi an toàn nhưng không trì hoãn vô hạn

Đối với tích hợp quan trọng, cần đánh giá ảnh hưởng vận hành, thay thế credential hoặc chuyển sang quyền hẹp hơn, kiểm thử và thu hồi theo kế hoạch kiểm soát rủi ro. Khi quyền đã rõ là nguy hiểm hoặc có sự cố đang diễn ra, quy trình ứng cứu có thể yêu cầu chặn khẩn cấp.

### 13.2. Luân chuyển khóa không tự loại bỏ quyền thừa

Thay API key định kỳ giảm một số rủi ro liên quan tới bí mật bị lộ, nhưng **không sửa được scope đọc tất cả dữ liệu khách hàng** nếu key mới vẫn có quyền quá rộng. Rà soát phải xem cả **đối tượng dữ liệu, hành động và người chịu trách nhiệm**.

## 14. Ví dụ SQL: phát hiện quyền thiếu chủ sở hữu hoặc quá hạn

Giả sử nhóm có bảng inventory **đã được cấp quyền truy vấn**:

- `access_grants(principal_id, resource_id, permission, granted_at, expires_at, active)`.
- `principals(principal_id, principal_type, lifecycle_state, business_owner_id)`.
- `resources(resource_id, data_classification, resource_owner_id)`.

Truy vấn sau minh họa cách **tìm ứng viên cần kiểm tra**; không đủ để kết luận chính xác mọi quyền hiệu lực khi có nhóm lồng nhau, chính sách ABAC hoặc quyền qua token. Chạy trên môi trường chỉ đọc và dữ liệu đã được phê duyệt.

~~~sql
-- PostgreSQL-style query minh họa, không thay thế engine IAM.
SELECT
    g.principal_id,
    p.principal_type,
    p.lifecycle_state,
    p.business_owner_id,
    g.resource_id,
    r.data_classification,
    g.permission,
    g.expires_at,
    CASE
      WHEN p.principal_id IS NULL THEN 'MISSING_PRINCIPAL'
      WHEN p.lifecycle_state IN ('left', 'disabled')
           THEN 'INACTIVE_PRINCIPAL'
      WHEN p.business_owner_id IS NULL
           THEN 'MISSING_OWNER'
      WHEN g.expires_at IS NOT NULL
           AND g.expires_at <= CURRENT_TIMESTAMP
           THEN 'EXPIRED_GRANT'
      ELSE 'REVIEW_REQUIRED'
    END AS review_reason
FROM access_grants AS g
LEFT JOIN principals AS p
  ON p.principal_id = g.principal_id
LEFT JOIN resources AS r
  ON r.resource_id = g.resource_id
WHERE g.active = TRUE
  AND (
      p.principal_id IS NULL
      OR p.lifecycle_state IN ('left', 'disabled')
      OR p.business_owner_id IS NULL
      OR (
        g.expires_at IS NOT NULL
        AND g.expires_at <= CURRENT_TIMESTAMP
      )
  );
~~~

**Cách sử dụng kết quả:**

- Quyền từ người đã nghỉ việc hay tài khoản thiếu owner cần điều tra và xử lý.
- Quyền hết hạn nhưng vẫn được đánh dấu active có thể là lỗi đồng bộ hoặc quy trình thu hồi.
- Truy vấn không tự chỉ ra **quyền nào là hợp lý**; reviewer vẫn cần nhiệm vụ nghiệp vụ và phạm vi dữ liệu.
- Không in toàn bộ dữ liệu chủ thể, email hoặc token vào terminal/log; chỉ xuất các trường cần cho đợt kiểm tra.
- Khi có nhiều tenant, cần giới hạn và xác minh ranh giới tenant trong mọi bước; không dùng một truy vấn hợp nhất rồi trao toàn bộ dữ liệu cho reviewer không được cấp quyền.

### 14.1. Từ danh sách quyền sang kiểm tra hiệu lực

Ví dụ: user A được ghi `read=FALSE` trong ứng dụng nhưng vẫn thuộc nhóm database `reporting_admin` có quyền `SELECT` mọi bảng. Đợt rà soát phải phát hiện qua nguồn entitlement database, giải thích đường cấp và kiểm tra bằng một truy vấn/thao tác thử được cho phép trong môi trường thích hợp.

Không phát triển script tự động **thu hồi hàng loạt** chỉ dựa trên một query mẫu mà chưa xác minh ảnh hưởng, owner và quy trình xử lý; một số quyền phục vụ khôi phục hoặc an ninh cần cơ chế giảm phạm vi riêng.

## 15. Quy trình kiểm chứng sau quyết định

Một đợt rà soát chỉ có giá trị khi các quyết định được **áp dụng và xác nhận**.

### 15.1. Ba tầng chứng cứ

| Tầng | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| **Quyết định** | Có ai đủ thẩm quyền xác định giữ/giảm/thu hồi không? | Bản ghi reviewer, lý do, timestamp, phạm vi |
| **Thực thi** | Hệ thống đã nhận lệnh thay đổi chưa? | Ticket, change log, API response, phiên bản cấu hình |
| **Hiệu lực** | Quyền không mong muốn có thực sự biến mất không? | Snapshot quyền mới, kiểm tra nhóm lồng, thử truy cập âm tính, token/phiên đã vô hiệu theo phạm vi |

### 15.2. Tại sao xóa khỏi nhóm chưa chắc đủ?

Một người bị xóa khỏi nhóm SSO nhưng vẫn có phiên đăng nhập hoạt động, token đã cấp, quyền database riêng hoặc API key cũ. Cần xác minh cơ chế **revoke session/token, TTL, đồng bộ SCIM, quyền trực tiếp và quyền nhóm khác** theo kiến trúc thực tế.

Tương tự, xóa quyền trên màn hình quản trị có thể chưa cập nhật tới SaaS vendor nếu webhook lỗi. Không coi yêu cầu đã gửi thành công là đã được đối tác thực thi.

### 15.3. Thử quyền không làm lộ dữ liệu thật

Khi có thể, sử dụng tài khoản thử và hồ sơ tổng hợp giả để kiểm tra **được phép đọc bản ghi hợp lệ / bị từ chối khi đọc ngoài phạm vi**. Không thử bằng cách tải tập hồ sơ thật với quyền nhân viên không liên quan để xem có chặn hay không. Nếu cần kiểm chứng trong production, phải có kế hoạch được phê duyệt, giới hạn và kiểm toán.

## 16. Bằng chứng kiểm toán và bảo vệ chính hồ sơ rà soát

Danh sách entitlement có thể tiết lộ cơ cấu tổ chức, vai trò đặc quyền, đối tác, lịch sử nhiệm vụ và cách truy cập dữ liệu cá nhân. Nó là **tập dữ liệu cần bảo vệ**, dù phần lớn dòng chỉ chứa ID và tên vai trò.

### 16.1. Mẫu bản ghi một quyết định

~~~yaml
review_id: ACCESS-REVIEW-DEMO-2026-Q4
snapshot_at_utc: "2026-11-30T00:00:00Z"
resource:
  reference: "customer-support:restricted-reports"
  data_classification: "personal-sensitive-context"
principal:
  reference: "internal-principal-042"
  type: "contractor"
  owner_role: "Support operations"
grant:
  actions: ["read", "export"]
  path: "sso-group:external-support-reporting"
  granted_at_utc: "2026-08-01T09:00:00Z"
  planned_end_at_utc: "2026-11-15T23:59:59Z"
review:
  reviewer_role: "Data owner"
  decision: "revoke"
  reason: "Project ended; export no longer required"
  decided_at_utc: "2026-11-30T10:00:00Z"
remediation:
  ticket_reference: "IAM-DEMO-601"
  command_result: "applied"
  verified_at_utc: "2026-11-30T11:00:00Z"
  verification: "effective export permission denied and token revoked"
exception: null
next_action: "Audit any unexpected post-contract access separately"
~~~

Đây là **dữ liệu giả để minh họa**, không phải kết quả một đợt rà soát có thật hoặc yêu cầu pháp lý bắt buộc.

### 16.2. Lưu những gì đủ để kiểm toán?

- Phạm vi, phương pháp lấy danh sách, mốc snapshot và hệ thống nguồn.
- Người được giao rà soát và bằng chứng họ đã xem xét, với quyền truy cập phù hợp.
- Quyết định, lý do, phiên bản chính sách liên quan.
- Thay đổi đã thực hiện, thời điểm, người/automation thực hiện.
- Bằng chứng xác minh quyền cuối cùng và các trường hợp không hoàn tất.
- Ngoại lệ, người phê duyệt, thời hạn hiệu lực và phương án kiểm soát bù trừ.

Không nhất thiết sao chép toàn bộ tập tên, email, số định danh nhân sự và dữ liệu khách hàng vào mọi báo cáo. Có thể lưu **tham chiếu đến hồ sơ được phân quyền** kèm bản tổng hợp không chứa PII cho báo cáo rộng.

### 16.3. Bảo vệ file export

Nếu cần xuất CSV, phải xác định người nhận, giới hạn trường, khu vực lưu, mã hóa, thời hạn lưu/xóa, nhật ký truy cập, việc chia sẻ lại và trách nhiệm của người nhận. Đừng đính kèm bản export đầy đủ vào ticket hoặc email nhóm lớn.

## 17. Đo lường hiệu quả và xử lý ngoại lệ

Một đợt có nhiều bản ghi “đã duyệt” chưa chắc hiệu quả nếu phần lớn reviewer chỉ bấm “Giữ tất cả”. Nên đo **độ bao phủ, chất lượng quyết định, thời gian xử lý và quyền thừa thực sự được giảm**.

| Chỉ số | Cách hiểu | Cạm bẫy |
|---|---|---|
| **Tỷ lệ bao phủ entitlement** | Số quyền đã vào phạm vi rà soát / tổng quyền dự kiến | Sai nếu inventory thiếu token, SaaS hoặc quyền nhóm |
| **Tỷ lệ hoàn tất** | Quyền có quyết định rõ ràng / quyền được đưa vào đợt | Không đồng nghĩa đã áp dụng thay đổi |
| **Tỷ lệ đã kiểm chứng** | Quyết định cần sửa có bằng chứng quyền hiệu lực đúng / tổng quyết định cần sửa | Ticket “Done” chưa chắc là bằng chứng |
| **Quyền thừa đã thu hồi/giảm** | Số quyền hoặc phạm vi dữ liệu thực tế giảm | Không nên chạy theo số lượng để cắt quyền có lý do |
| **Thời gian xử lý nguy cơ cao** | Từ phát hiện đến xác minh khắc phục | Cần ưu tiên tài khoản đặc quyền và dữ liệu nhạy cảm |
| **Ngoại lệ quá hạn** | Số ngoại lệ hết hạn vẫn còn quyền | Ngoại lệ lặp lại có thể che rủi ro hệ thống |
| **Tài khoản không còn chủ** | Số tài khoản/service identity không có owner hợp lệ | Cần phân biệt lỗi dữ liệu inventory với tài khoản thực sự mồ côi |
| **Tái xuất hiện quyền bị thu hồi** | Quyền được cấp lại ngoài quy trình sau khi đã bị thu hồi | Có thể cho thấy group sync hoặc policy tự động sai |

### 17.1. Công thức đơn giản

Một chỉ số xác minh khắc phục:

\[
\text{Tỷ lệ khắc phục đã xác minh}
=
\frac{\text{Số quyết định yêu cầu sửa đã xác minh hiệu lực}}
{\text{Tổng số quyết định yêu cầu sửa}}
\times 100\%
\]

Cần quy định **mốc chốt số liệu** và trạng thái các ticket chưa tới hạn, quá hạn hoặc bị hủy. Không dùng chỉ số cao để bỏ qua một quyền admin còn mở tới dữ liệu cực kỳ nhạy cảm.

### 17.2. Kế hoạch xử lý ngoại lệ

Ngoại lệ cần: ID, mô tả quyền, lý do chưa thể thu hồi, đánh giá tác động với cá nhân, người phê duyệt đúng thẩm quyền, kiểm soát bù trừ, thời hạn và trigger đánh giá lại. **Ngoại lệ không có hạn** hoặc tự động gia hạn vô thời hạn có thể trở thành cơ chế cho phép quyền thừa.

## 18. Tình huống thực tế: quyền báo cáo khách hàng còn sau dự án

**Bối cảnh giả định:** Công ty triển khai chiến dịch hỗ trợ khách hàng trong ba tháng. Nhóm dự án được cấp quyền xem và export các hồ sơ khách hàng liên quan. Sau chiến dịch, một số nhà thầu rời đi, một kỹ sư chuyển dự án; hệ thống có dashboard, database replica và một thư mục CSV được chia sẻ.

### 18.1. Rà soát ban đầu

Danh sách được trích từ ứng dụng cho biết:

- 15 nhân viên có vai trò `support_viewer`.
- 4 nhà thầu có vai trò `report_exporter`.
- 2 tài khoản dịch vụ thực hiện đồng bộ báo cáo.

Nếu reviewer chỉ kiểm tra bảng role, họ có thể bỏ qua bản sao và quyền ngoài ứng dụng. Nhóm mở rộng scope tới **SSO, API export, database replica, thư mục chia sẻ và service account**.

### 18.2. Phát hiện

| Phát hiện giả định | Rủi ro | Quyết định |
|---|---|---|
| 2 nhà thầu đã hết hợp đồng vẫn thuộc nhóm export | Quyền tải hàng loạt dữ liệu cá nhân | Thu hồi ngay theo quy trình, vô hiệu token, xác minh ở API và storage |
| Kỹ sư đã chuyển dự án còn quyền SELECT trên replica | Quyền tồn đọng ngoài nhiệm vụ mới | Gỡ quyền trực tiếp, kiểm tra quyền kế thừa |
| 1 service account không có owner rõ | Tài khoản máy có thể truy xuất dữ liệu ngoài kiểm soát | Tạm kiểm soát scope, tìm owner và xử lý thay thế/thu hồi |
| Thư mục CSV có link chia sẻ từ chiến dịch | Rủi ro bên ngoài ứng dụng chính | Thu hồi link không cần, kiểm tra đối tác và bản sao đã phát hành |
| Nhân viên hỗ trợ còn cần xem đơn hàng nhưng không cần số định danh đầy đủ | Thu thập/hiển thị vượt nhu cầu | Giữ quyền xem trong tenant, giảm trường và bỏ export |

### 18.3. Kiểm tra sau khắc phục

Nhóm vận hành đối chiếu danh sách mới, xác nhận nhà thầu không thể truy cập API/export, quyền database của kỹ sư đã bị xóa và link cũ không còn hiệu lực. Đối với service account, kết luận có thể vẫn **chưa hoàn tất** nếu chưa chứng minh job nào dùng nó; phải có owner, thời hạn xử lý và biện pháp giới hạn tạm thời.

### 18.4. Bài học

**Rà soát quyền phải đi đến hành động và kiểm chứng.** Sự tồn tại của dashboard quản lý quyền không chứng minh kho CSV, API và database replica đã được bảo vệ tương ứng. Cần xác định tất cả đường dữ liệu có thể truy cập.

## 19. Ma trận kiểm thử quy trình rà soát

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| AR-01 | Người dùng đã nghỉ việc nhưng phiên SaaS còn hoạt động | Phát hiện quyền hiệu lực, vô hiệu hóa và xác minh |
| AR-02 | Người chuyển nhóm giữ role cũ | Thu hồi quyền cũ không còn mục đích; không chỉ cộng thêm quyền mới |
| AR-03 | Nhóm SSO lồng nhau cấp export PII | Có thể lần theo grant path, reviewer thấy quyền export thực tế |
| AR-04 | UI chặn xem hồ sơ nhưng API vẫn trả dữ liệu | Rà soát/kiểm thử API phát hiện và khắc phục |
| AR-05 | Service account không có owner | Không tự phê duyệt giữ quyền; có người chịu trách nhiệm và thời hạn |
| AR-06 | Token OAuth còn scope đọc dữ liệu khi user bị gỡ nhóm | Kiểm tra thu hồi token/phiên và thời điểm hiệu lực |
| AR-07 | Reviewer không phản hồi | Không tự xác nhận giữ quyền; chuyển cấp và áp dụng chính sách |
| AR-08 | Một reviewer đang xác nhận chính quyền đặc quyền của mình | Có phân tách trách nhiệm hoặc kiểm soát bù trừ phù hợp |
| AR-09 | Vendor đã hết hợp đồng vẫn có tài khoản hoặc link chia sẻ | Quyền bên ngoài cũng được thu hồi/xác minh |
| AR-10 | Quyền đã thu hồi lại tự xuất hiện do sync | Phát hiện tái cấp ngoài ý muốn, sửa nguồn chính sách |
| AR-11 | Quyền break-glass hiếm dùng | Có owner, mục đích, bảo vệ, thử nghiệm và audit đúng chế độ |
| AR-12 | Đợt rà soát không có snapshot hoặc version | Bị đánh dấu thiếu chứng cứ; không tuyên bố hoàn tất |
| AR-13 | Hồ sơ export danh sách entitlement bị chia sẻ sai | Kiểm soát truy cập và hạn lưu bảo vệ chính bằng chứng |
| AR-14 | Tài khoản giám hộ không còn quan hệ hợp lệ với trẻ | Không tiếp tục xem vị trí/hồ sơ sau khi quan hệ hết hiệu lực |
| AR-15 | Quyền trên database replica khác quyền ứng dụng | Rà soát phát hiện quyền ở nơi chứa dữ liệu phụ |
| AR-16 | Ticket thu hồi đóng nhưng quyền vẫn còn | Kiểm tra hiệu lực FAIL, đợt rà soát chưa đạt cho quyền đó |

### 19.1. Dùng dữ liệu giả và quyền kiểm thử tách biệt

Để kiểm chứng quyền đọc hồ sơ, dùng dữ liệu tổng hợp trong tenant thử nghiệm; đặt các bản ghi giả có thể phân biệt vai trò hợp lệ và không hợp lệ. Không thử tải hồ sơ thật qua tài khoản không liên quan để “kiểm tra thử có đọc được không” nếu chưa có quy trình an toàn đã được cho phép.

### 19.2. Kiểm tra tính đầy đủ của inventory

So sánh số lượng tài khoản trong IAM/SSO với ứng dụng, SaaS, database, nhóm, token và danh tính máy. Những chênh lệch chưa giải thích là **khoảng trống cần xử lý**, không tự động coi là quyền hợp lệ hoặc vô hại.

## 20. Những hiểu nhầm phổ biến

- **“Rà soát quyền chỉ cần quản lý tick xác nhận.”** Sai: phải biết quyền hiệu lực, mục đích và kết quả đã áp dụng.
- **“Mỗi quý rà soát một lần nên có thể đợi quý sau để thu hồi người nghỉ việc.”** Sai: vòng đời JML và xử lý sự cố cần hoạt động theo sự kiện.
- **“Đã dùng SSO thì mọi quyền đã được quản lý ở một nơi.”** Sai: app, API, database, token và vendor có thể giữ quyền riêng.
- **“Role tên Viewer thì chỉ xem được dữ liệu.”** Sai: quyền thực tế có thể bao gồm export, truy vấn hoặc truy cập chéo tenant.
- **“Không sử dụng sáu tháng nghĩa là không cần quyền.”** Chưa chắc: cần xác minh nhiệm vụ, đặc biệt quyền khẩn cấp; nhưng quyền không dùng lâu là tín hiệu rà soát.
- **“Thay mật khẩu hoặc luân chuyển khóa đã xóa rủi ro quyền thừa.”** Sai: scope truy cập có thể vẫn quá rộng.
- **“Dữ liệu đã giả danh thì không cần rà soát người có quyền.”** Sai: dữ liệu có thể còn liên kết được hoặc đi cùng bảng ánh xạ.
- **“Đã xóa user khỏi nhóm nên chắc chắn token cũ mất hiệu lực.”** Sai: cần kiểm tra TTL và cách thu hồi của nền tảng.
- **“Ticket đã đóng tức quyền đã được sửa.”** Sai: cần bằng chứng hiệu lực.
- **“Ngoại lệ được duyệt rồi có thể giữ mãi.”** Sai: cần giới hạn, đánh giá rủi ro và hạn xem lại.
- **“Báo cáo quyền là dữ liệu kỹ thuật nên được gửi tự do.”** Sai: có thể chứa thông tin nhân sự, vai trò đặc quyền và đường truy cập dữ liệu.
- **“DPO, bảo mật hoặc quản lý một mình chịu trách nhiệm mọi quyết định.”** Sai: trách nhiệm giữa chủ dữ liệu, chủ hệ thống, reviewer, phê duyệt và chức năng tư vấn phải được phân định theo bối cảnh.

## 21. Bài tập thực hành

### Bài tập A — Quyền bị tích lũy khi chuyển vị trí

Một nhân viên được chuyển từ nhóm hỗ trợ sang đội nội dung. Quyền xem lịch sử mua hàng vẫn tồn tại; nhóm mới cấp thêm quyền biên tập.

**Yêu cầu:** Nêu hai sự kiện phải kích hoạt xử lý, xác định owner cần tham gia và thiết kế ba bằng chứng hoàn tất.

**Gợi ý:** Có trigger chuyển nhiệm vụ và kỳ rà soát tiếp theo; quản lý cũ/mới, data owner và IAM cần xác nhận. Bằng chứng gồm quyết định thu hồi, thay đổi cấp quyền và thử truy cập không còn hiệu lực trên app/API.

### Bài tập B — Tài khoản dịch vụ không có người sở hữu

Một job ETL có quyền đọc dữ liệu sức khỏe nhưng nhóm phát triển không nhớ ai tạo. Job không có dấu vết chạy gần đây.

**Yêu cầu:** Có được tự động xóa ngay? Có được giữ vô thời hạn? Nên làm gì?

**Gợi ý:** Không tự kết luận chỉ từ `last_used_at`. Giới hạn rủi ro trước mắt theo chính sách, xác định phụ thuộc vận hành, tìm owner, kiểm tra quyền tối thiểu và đặt hạn xử lý; nếu không có mục đích hợp lệ thì thu hồi, có bằng chứng kiểm tra.

### Bài tập C — Quyền qua nhóm lồng nhau

Một người thuộc nhóm `regional-reporters`. Nhóm này kế thừa `all-data-exporters`, nên người đó tải được báo cáo chứa dữ liệu khách hàng của nhiều vùng.

**Yêu cầu:** Rà soát vì sao chỉ nhìn tên nhóm trực tiếp không đủ? Cần đối chiếu những nguồn nào?

**Gợi ý:** Cần giải đường cấp quyền hiệu lực trong IAM, quyền ở hệ thống báo cáo, API và database; phân quyền theo vùng/tenant và kiểm thử hành động export.

### Bài tập D — Hoàn thành thật hay “đóng hồ sơ”?

Đợt rà soát có 300 quyền; reviewer quyết định thu hồi 20 quyền. IAM đã mở 20 ticket và đóng 19 ticket, nhưng kiểm tra lại phát hiện 3 token vẫn hoạt động.

**Yêu cầu:** Có thể báo 20/20 quyền đã khắc phục không? Đề xuất chỉ số và bước tiếp theo.

**Gợi ý:** Không. Chỉ đếm những quyền được **xác minh thực sự không còn hiệu lực**. Điều tra token, cơ chế revoke, quyền còn từ nguồn khác, ưu tiên rủi ro và ghi ngoại lệ/chưa hoàn tất theo bằng chứng.

## 22. Checklist trước khi đóng một đợt rà soát

- [ ] Phạm vi bao gồm hệ thống và nơi có dữ liệu cá nhân, kể cả bản sao, backup, log, API và vendor theo inventory.
- [ ] Có mốc snapshot quyền, nguồn trích xuất, người thực hiện và cách xử lý thay đổi trong kỳ.
- [ ] Reviewer hiểu nhiệm vụ nghiệp vụ, loại dữ liệu, hành động và mục đích xử lý.
- [ ] Đã xem quyền **hiệu lực**, bao gồm quyền kế thừa, nhóm lồng nhau, token và tài khoản máy.
- [ ] Có phân loại theo rủi ro: đặc quyền, dữ liệu nhạy cảm, trẻ em, export, vendor và mục đích mới.
- [ ] Không bỏ qua tài khoản nghỉ việc/chuyển nhiệm vụ, quyền đối tác hết hạn hoặc danh tính không có owner.
- [ ] Đã xem cả hành động đọc, sửa, xóa, export, giải mã, cấp quyền và impersonation.
- [ ] Quyết định giữ/giảm/thu hồi đều có người duyệt, lý do và phạm vi cụ thể.
- [ ] Quyền quá hạn hoặc reviewer không phản hồi không bị mặc định chấp thuận.
- [ ] Ngoại lệ có đánh giá rủi ro, kiểm soát bù trừ, người có thẩm quyền và hạn đánh giá lại.
- [ ] Đã áp dụng thay đổi trên hệ thống thực, không chỉ đóng ticket.
- [ ] Đã đối chiếu entitlement mới, token/phiên và thử truy cập trong phạm vi phù hợp.
- [ ] Đã theo dõi quyền bị cấp lại ngoài quy trình hoặc quyền phát sinh trong kỳ.
- [ ] Hồ sơ, log và file export của đợt audit được bảo vệ và lưu/xóa theo chính sách.
- [ ] Có các chỉ số phản ánh việc xử lý thực tế, không chỉ số lượng người đã tick.
- [ ] Rủi ro còn lại và phần chưa hoàn thành được chuyển cấp cho chủ dữ liệu/quyền riêng tư/an ninh.
- [ ] Lịch hoặc trigger rà soát tiếp theo đã xác định, cùng người chịu trách nhiệm.
- [ ] Không coi việc hoàn tất access review là thay thế nhiệm vụ minh bạch, xử lý quyền chủ thể, giảm dữ liệu và DPIA/PIA.

## 23. Tổng kết

**Rà soát quyền truy cập định kỳ là quá trình kiểm chứng liên tục rằng chỉ đúng người hoặc dịch vụ, vì đúng mục đích, được thực hiện đúng hành động trên đúng phạm vi dữ liệu và trong đúng thời gian.** Một quy trình hiệu quả phải bao quát quyền hiệu lực qua ứng dụng, API, cơ sở dữ liệu, SaaS, bản sao và token; có dữ liệu nghiệp vụ để đánh giá nhu cầu; ghi quyết định có trách nhiệm; thực hiện giảm/thu hồi; và xác minh rủi ro thực sự đã giảm.

Trong chương **Đánh giá và audit**, kết quả rà soát còn là bằng chứng cho Privacy by Design, tối thiểu hóa và giới hạn mục đích, quản trị chia sẻ với bên thứ ba, lưu giữ và xóa dữ liệu, quyền của chủ thể và đánh giá tác động quyền riêng tư. **Quyền được rà soát nhưng chưa sửa và chưa xác minh không nên được tính là đã hoàn tất.**

### Tài liệu tham khảo định hướng

- **NIST SP 800-53 Rev. 5 — Security and Privacy Controls for Information Systems and Organizations:** nhóm kiểm soát AC (Access Control) và các kiểm soát liên quan tới quản trị tài khoản, quyền truy cập và trách nhiệm giải trình. https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final
- **NIST SP 800-63 — Digital Identity Guidelines:** nguyên tắc quản lý danh tính số, xác thực và liên quan tới vòng đời danh tính. https://pages.nist.gov/800-63-4/
- **NIST Privacy Framework:** quản trị rủi ro quyền riêng tư và trách nhiệm của tổ chức. https://www.nist.gov/privacy-framework
- **GDPR — Quy định (EU) 2016/679:** Điều 5 (nguyên tắc), Điều 25 (bảo vệ dữ liệu theo thiết kế và mặc định), Điều 32 (an toàn xử lý) trong phạm vi áp dụng. https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **OWASP Authorization Cheat Sheet:** nguyên tắc kiểm tra quyền tại máy chủ, quyền tối thiểu và kiểm thử truy cập. https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- **ISO/IEC 27001 và ISO/IEC 27002:** bộ tiêu chuẩn quản lý an toàn thông tin và hướng dẫn kiểm soát; đối chiếu phiên bản/các điều khoản mà tổ chức sử dụng.

Các tài liệu trên phục vụ định hướng và thực hành. Không có một tần suất hoặc biểu mẫu rà soát phù hợp mọi pháp luật và lĩnh vực; cần đối chiếu nghĩa vụ đang có hiệu lực, loại dữ liệu, quy mô, mục đích và chính sách của tổ chức trước khi triển khai thực tế.
