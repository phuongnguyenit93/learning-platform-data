# Access request

Nhân viên mới cần quyền sử dụng hệ thống nhân sự, kế toán hoặc quản lý khách hàng. Một kỹ sư cần quyền truy cập môi trường sản xuất để xử lý lỗi. Nhà cung cấp cần truy cập từ xa trong một khoảng thời gian để bảo trì. Mỗi trường hợp đều có nhu cầu hợp lệ, nhưng nếu quyền được cấp không đúng người, quá rộng, thiếu phê duyệt hoặc không được thu hồi khi hết nhu cầu, tổ chức có thể đối mặt với truy cập trái phép, gian lận, rò rỉ dữ liệu và vi phạm nghĩa vụ.

**Access request (yêu cầu truy cập)** là yêu cầu có thể truy vết về việc cấp mới, thay đổi, mở rộng, tạm cấp hoặc thu hồi quyền truy cập đối với một danh tính, tài khoản, ứng dụng, hệ thống, dữ liệu hoặc tài nguyên. Quy trình access request xác định ai cần quyền, cần quyền gì, vì mục đích nào, trong bao lâu, ai có thẩm quyền phê duyệt, cách cấp quyền và cách xác minh kết quả.

Trong SECURITY_GOVERNANCE_RISK, access request là một kiểm soát quan trọng của quản trị danh tính và truy cập (Identity and Access Management – IAM). Quy trình cần bảo đảm quyền phù hợp với nhiệm vụ, rủi ro, khẩu vị và nghĩa vụ của tổ chức; đồng thời tạo bằng chứng để giải trình, rà soát và kiểm toán.

## 1. Access request là gì?

Access request là điểm khởi đầu có kiểm soát cho một thay đổi về quyền. Yêu cầu có thể do chính người cần quyền, quản lý, chủ sở hữu hệ thống, bộ phận nhân sự hoặc người đại diện được ủy quyền tạo ra. Người gửi yêu cầu không mặc nhiên có quyền phê duyệt hoặc tự cấp quyền.

Một yêu cầu truy cập cần trả lời:

- Danh tính nào cần truy cập?
- Tài nguyên, ứng dụng, dữ liệu hoặc môi trường nào được yêu cầu?
- Vai trò, nhóm quyền hoặc thao tác nào cần thiết?
- Mục đích nghiệp vụ và nhiệm vụ liên quan là gì?
- Quyền cần có từ khi nào và đến khi nào?
- Quyền này có nhạy cảm, đặc quyền hoặc xung đột nhiệm vụ không?
- Ai sở hữu tài nguyên và ai có thẩm quyền phê duyệt?
- Điều kiện bảo mật nào phải đáp ứng trước khi cấp?
- Ai thực hiện cấp quyền và ai xác minh kết quả?
- Khi nào quyền phải được rà soát hoặc thu hồi?

Access request là một phần của vòng đời quyền truy cập. Nó cần liên kết với quản lý nhân sự, quản lý nhà cung cấp, quản lý tài sản, quản lý thay đổi, quản lý rủi ro và quy trình ứng phó sự cố.

### Yêu cầu truy cập không phải là quyền truy cập

Yêu cầu chỉ ghi nhận nhu cầu và xin quyết định. Quyền thực tế chỉ được tạo sau khi các điều kiện phê duyệt được đáp ứng và thao tác cấp quyền được thực hiện. Việc yêu cầu được đánh dấu “Approved” không chứng minh quyền đã được cấp đúng; tương tự, trạng thái “Completed” trong ticket không chứng minh cấu hình hệ thống đã đúng nếu chưa có xác minh.

### Access request khác với xác thực

- **Identity:** danh tính của người hoặc thực thể cần truy cập.
- **Authentication:** xác minh danh tính, ví dụ mật khẩu, MFA hoặc chứng thư.
- **Authorization:** quyết định danh tính được phép thực hiện hành động nào trên tài nguyên.
- **Entitlement:** quyền hoặc tập quyền được gán cho danh tính.
- **Access request:** quy trình yêu cầu và phê duyệt thay đổi entitlement.

Xác thực thành công không có nghĩa người dùng được phép truy cập mọi tài nguyên. Quyền cần được xác định và kiểm soát riêng.

## 2. Mục tiêu quản trị access request

Một quy trình tốt cần cân bằng nhu cầu làm việc với yêu cầu bảo vệ tài sản và dữ liệu.

- **Đúng người:** xác minh danh tính và quan hệ của người yêu cầu với tổ chức.
- **Đúng quyền:** chỉ cấp quyền cần thiết cho nhiệm vụ được giao.
- **Đúng mục đích:** yêu cầu phải gắn với nhu cầu nghiệp vụ hợp lệ.
- **Đúng thẩm quyền:** quyết định do chủ sở hữu tài nguyên hoặc người được ủy quyền phê duyệt.
- **Đúng thời hạn:** quyền tạm thời phải có ngày hết hạn và được thu hồi.
- **Đúng điều kiện:** áp dụng MFA, thiết bị tin cậy, PAM hoặc điều kiện bảo mật phù hợp.
- **Có thể truy vết:** lưu yêu cầu, phê duyệt, cấp quyền, thay đổi và thu hồi.
- **Có thể rà soát:** quyền đã cấp được đối chiếu với vai trò và nhu cầu hiện tại.
- **Có thể thu hồi:** quyền không còn cần thiết được loại bỏ kịp thời.

Access request cũng hỗ trợ phân tách nhiệm vụ, ngăn gian lận và giảm rủi ro do tài khoản có quyền vượt quá trách nhiệm.

## 3. Các loại yêu cầu truy cập

Tổ chức cần phân loại yêu cầu để áp dụng đúng luồng xử lý và mức phê duyệt.

| Loại yêu cầu | Mục đích | Ví dụ |
|---|---|---|
| Cấp mới (new access) | Cấp quyền lần đầu cho danh tính | Nhân viên mới cần tài khoản ERP |
| Thay đổi quyền (access change) | Thêm, sửa hoặc bỏ một phần quyền | Nhân viên chuyển sang nhóm nghiệp vụ khác |
| Nâng quyền (privilege elevation) | Cấp quyền nhạy cảm hoặc quản trị | Kỹ sư cần quyền quản trị máy chủ |
| Truy cập tạm thời (temporary access) | Cấp quyền trong thời hạn giới hạn | Chuyên gia hỗ trợ trong hai ngày |
| Truy cập khẩn cấp (emergency access) | Cho phép xử lý sự cố khẩn theo cơ chế đặc biệt | Tài khoản break-glass để khôi phục dịch vụ |
| Truy cập bên thứ ba | Cấp quyền cho nhà cung cấp hoặc đối tác | Kỹ thuật viên bảo trì nền tảng |
| Truy cập dữ liệu | Cho phép xem, xuất, sửa hoặc chia sẻ dữ liệu | Chuyên viên phân tích cần dữ liệu đã phân loại |
| Truy cập phi con người | Cấp quyền cho ứng dụng, dịch vụ hoặc workload | Service account gọi API |
| Thu hồi (access removal) | Loại bỏ quyền không còn cần thiết | Nhân viên nghỉ việc hoặc hợp đồng kết thúc |

Không nên dùng cùng một biểu mẫu và mức phê duyệt cho quyền đọc tài liệu thông thường và quyền quản trị cơ sở dữ liệu sản xuất.

## 4. Danh tính và đối tượng được yêu cầu quyền

Trước khi cấp quyền, tổ chức cần xác định danh tính và loại đối tượng. Đối tượng truy cập không chỉ là nhân viên.

### Danh tính con người

- Nhân viên chính thức.
- Nhân viên thời vụ hoặc thực tập.
- Quản lý và lãnh đạo.
- Chuyên gia tư vấn.
- Nhân sự nhà thầu hoặc nhà cung cấp.
- Đối tác được cấp quyền truy cập có giới hạn.

### Danh tính phi con người

- Tài khoản dịch vụ (service account).
- Workload hoặc ứng dụng.
- Máy ảo, container hoặc workload trên cloud.
- Tác vụ tự động và pipeline triển khai.
- API client hoặc integration identity.
- Thiết bị hoặc hệ thống cần xác thực lẫn nhau.

Danh tính phi con người cần có chủ sở hữu, mục đích, phạm vi quyền, cơ chế xác thực, nơi lưu bí mật, thời hạn hoặc điều kiện vòng đời và quy trình thu hồi. Không nên gắn tài khoản dịch vụ với một cá nhân duy nhất mà không có cơ chế chuyển giao trách nhiệm.

### Xác minh danh tính

Mức xác minh cần tương xứng với độ nhạy cảm của quyền. Với quyền thông thường, nguồn nhân sự và quy trình onboarding có thể là căn cứ. Với quyền đặc quyền hoặc dữ liệu rất nhạy cảm, có thể cần xác minh bổ sung, phê duyệt nhiều cấp hoặc xác thực mạnh trước khi kích hoạt.

Tổ chức cần tránh tạo tài khoản trùng lặp, tài khoản dùng chung không kiểm soát hoặc cấp quyền cho danh tính chưa được xác nhận.

## 5. Nội dung tối thiểu của một access request

Biểu mẫu hoặc workflow nên thu thập đủ thông tin để người phê duyệt hiểu nhu cầu và rủi ro.

| Trường | Nội dung |
|---|---|
| Request ID | Mã yêu cầu duy nhất |
| Request type | Cấp mới, thay đổi, nâng quyền, tạm thời, khẩn cấp hoặc thu hồi |
| Requester | Người tạo yêu cầu |
| Beneficiary/identity | Danh tính thực sự cần quyền |
| Manager | Quản lý trực tiếp hoặc người xác nhận nhiệm vụ |
| Resource | Ứng dụng, hệ thống, dữ liệu hoặc môi trường |
| Role/entitlement | Vai trò, nhóm quyền hoặc thao tác được yêu cầu |
| Business justification | Nhiệm vụ và lý do cần quyền |
| Scope | Phạm vi dữ liệu, chức năng, đơn vị hoặc môi trường |
| Start date | Thời điểm quyền có hiệu lực |
| End date | Thời điểm hết hạn nếu quyền có thời hạn |
| Risk classification | Mức nhạy cảm hoặc rủi ro của quyền |
| Approver(s) | Người phê duyệt theo thẩm quyền |
| Conditions | MFA, thiết bị, PAM, mạng hoặc điều kiện khác |
| Fulfillment owner | Người hoặc nhóm thực hiện cấp quyền |
| Verification | Người và phương pháp xác minh kết quả |
| Evidence | Liên kết ticket, quyết định, log và bằng chứng |

### Lý do nghiệp vụ phải cụ thể

Các mô tả như “cần quyền để làm việc” hoặc “quản lý yêu cầu” không đủ để đánh giá. Một lý do tốt nêu nhiệm vụ, dữ liệu hoặc chức năng cần dùng, thời hạn và kết quả mong muốn.

Ví dụ:

“Cấp quyền chỉ đọc báo cáo đối soát tháng cho chuyên viên tài chính trong nhóm thanh toán, phục vụ đối chiếu giao dịch từ ngày 01 đến ngày 10; không cần quyền sửa dữ liệu hoặc quản trị.”

Mô tả cụ thể giúp chọn đúng vai trò và giảm việc cấp quyền rộng để thuận tiện.

## 6. Nguyên tắc thiết kế quyền

Access request phải dựa trên các nguyên tắc quản trị quyền đã được tổ chức xác định.

### Least privilege – quyền tối thiểu

Chỉ cấp tập quyền nhỏ nhất đủ để hoàn thành nhiệm vụ. Nếu người dùng chỉ cần đọc báo cáo, không cấp quyền sửa hoặc xóa dữ liệu. Nếu cần quản trị một máy chủ, không mặc nhiên cấp quyền quản trị toàn bộ môi trường.

### Need to know – cần biết

Quyền truy cập dữ liệu được giới hạn theo nhu cầu công việc và phạm vi thông tin cần biết. Chức danh cao không tự động tạo quyền xem mọi dữ liệu.

### Separation of duties – phân tách nhiệm vụ

Không để một cá nhân kiểm soát toàn bộ các bước có thể tạo cơ hội gian lận hoặc che giấu sai phạm. Ví dụ, người tạo giao dịch không đồng thời phê duyệt và đối soát giao dịch đó nếu rủi ro yêu cầu tách vai trò.

### Default deny – mặc định từ chối

Nếu không có quyền được cấp rõ ràng, truy cập bị từ chối. Người dùng không được tự động thừa hưởng quyền chỉ vì đã đăng nhập thành công.

### Time-bound access – quyền có thời hạn

Quyền tạm thời cần ngày hết hạn, cơ chế thu hồi tự động hoặc tác vụ xác minh khi hết hạn. Không nên cấp quyền tạm thời vô thời hạn.

### Accountability – trách nhiệm cá nhân

Hoạt động cần gắn với danh tính có thể xác định. Tài khoản dùng chung làm giảm khả năng quy trách nhiệm và cần được hạn chế, kiểm soát đặc biệt nếu chưa thể loại bỏ.

## 7. Mô hình phân quyền

Mô hình phân quyền giúp chuẩn hóa cách gán quyền và giảm xử lý thủ công.

### Role-Based Access Control (RBAC)

RBAC gán quyền cho vai trò, sau đó gán vai trò cho danh tính. Ví dụ, vai trò “Chuyên viên đối soát” có thể bao gồm quyền đọc báo cáo và xuất dữ liệu đối soát trong phạm vi được phép.

Ưu điểm:

- Dễ chuẩn hóa theo chức năng công việc.
- Hỗ trợ onboarding và thay đổi vai trò.
- Dễ rà soát quyền theo vai trò.
- Có thể giảm số quyết định cấp quyền riêng lẻ.

Rủi ro:

- Vai trò có thể tích lũy quá nhiều quyền.
- Vai trò có thể không phản ánh nhiệm vụ thực tế.
- Người dùng có thể giữ vai trò cũ sau khi chuyển vị trí.
- Vai trò quá chi tiết làm tăng chi phí quản trị.

### Attribute-Based Access Control (ABAC)

ABAC quyết định quyền dựa trên thuộc tính của người dùng, tài nguyên, hành động và ngữ cảnh. Ví dụ, nhân viên thuộc phòng tài chính được đọc báo cáo của đơn vị mình trong giờ làm việc từ thiết bị đáp ứng điều kiện bảo mật.

Thuộc tính có thể gồm:

- Đơn vị, chức danh, loại hợp đồng và trạng thái nhân sự.
- Mức phân loại dữ liệu.
- Chủ sở hữu tài nguyên.
- Địa điểm, thiết bị, mạng và thời gian.
- Mức rủi ro phiên hoặc điều kiện xác thực.

ABAC linh hoạt nhưng phụ thuộc vào chất lượng thuộc tính, chính sách và nguồn dữ liệu. Thuộc tính lỗi thời có thể dẫn đến quyết định sai.

### ACL và quyền trực tiếp

Access Control List (ACL) gắn quyền trực tiếp với người dùng hoặc nhóm trên tài nguyên. Cách này hữu ích trong một số hệ thống nhưng có thể khó quản lý khi số lượng tài nguyên và danh tính tăng. Cần rà soát quyền trực tiếp, quyền kế thừa và quyền thông qua nhóm.

### Kết hợp mô hình

Tổ chức có thể dùng RBAC làm nền tảng, ABAC để áp dụng điều kiện ngữ cảnh và ACL cho trường hợp đặc thù. Dù dùng mô hình nào, yêu cầu vẫn cần mục đích, chủ sở hữu, phê duyệt và khả năng rà soát.

## 8. Luồng phê duyệt access request

Phê duyệt phải dựa trên thẩm quyền và mức rủi ro, không chỉ dựa trên việc người quản lý bấm nút đồng ý.

### Các bên có thể tham gia

- Quản lý trực tiếp xác nhận nhiệm vụ và nhu cầu.
- Chủ sở hữu ứng dụng hoặc dữ liệu xác nhận phạm vi quyền.
- Chủ sở hữu rủi ro đánh giá rủi ro còn lại nếu cần.
- An toàn thông tin xem xét quyền đặc quyền hoặc điều kiện bảo mật.
- Pháp chế/tuân thủ xem xét nghĩa vụ hoặc hạn chế chia sẻ.
- Bộ phận IAM thực hiện cấp quyền theo quyết định đã phê duyệt.

### Nguyên tắc phê duyệt

- Người phê duyệt phải có thẩm quyền đối với tài nguyên hoặc quyền được yêu cầu.
- Người gửi yêu cầu không tự phê duyệt yêu cầu của mình.
- Người thực hiện cấp quyền không tự thay thế quyết định của chủ sở hữu.
- Quyền nhạy cảm cần cấp phê duyệt phù hợp và có thể cần nhiều bên.
- Phê duyệt phải thể hiện đúng vai trò, phạm vi và thời hạn.
- Thay đổi nội dung sau phê duyệt phải được đánh giá hoặc phê duyệt lại.

### Phê duyệt theo mức rủi ro

| Mức quyền | Ví dụ | Luồng phê duyệt tham khảo |
|---|---|---|
| Thông thường | Đọc tài liệu nội bộ không nhạy cảm | Quản lý hoặc chủ sở hữu nhóm quyền |
| Nhạy cảm | Truy cập dữ liệu khách hàng hoặc tài chính | Quản lý và chủ sở hữu dữ liệu/ứng dụng |
| Đặc quyền | Quản trị hệ thống, cơ sở dữ liệu, cloud | Chủ sở hữu hệ thống, quản lý có thẩm quyền và rà soát an toàn thông tin |
| Xung đột nhiệm vụ | Vừa tạo vừa phê duyệt giao dịch | Chủ sở hữu quy trình, kiểm soát nội bộ hoặc cấp có thẩm quyền |
| Khẩn cấp | Quyền break-glass để xử lý sự cố | Cơ chế khẩn được ủy quyền, hậu kiểm bắt buộc |

Bảng trên là mô hình tham khảo. Tổ chức phải xác định ma trận phê duyệt, hạn mức và người thay thế trong quy chế nội bộ.

## 9. Separation of duties và kiểm tra xung đột quyền

Một access request có thể hợp lệ về mặt nhiệm vụ nhưng vẫn tạo xung đột với quyền đã có.

### Ví dụ xung đột

- Tạo nhà cung cấp và phê duyệt thanh toán cho nhà cung cấp đó.
- Tạo giao dịch và phê duyệt giao dịch.
- Phát hành phần mềm và tự phê duyệt triển khai production.
- Quản trị dữ liệu và tự xóa log hoạt động.
- Quản lý quyền và tự phê duyệt quyền quản trị của chính mình.

### Kiểm tra xung đột

Trước khi cấp quyền, hệ thống hoặc người rà soát cần đối chiếu quyền mới với:

- Vai trò và entitlement hiện có.
- Ma trận SoD của quy trình nghiệp vụ.
- Nhóm quyền nhạy cảm hoặc quyền quản trị.
- Quyền gián tiếp qua nhóm, vai trò hoặc kế thừa.
- Quyền trên hệ thống liên kết.

### Xử lý xung đột

Ưu tiên loại bỏ xung đột bằng cách từ chối hoặc điều chỉnh quyền. Nếu nghiệp vụ có lý do chính đáng và tổ chức cho phép ngoại lệ, cần đánh giá rủi ro, biện pháp giám sát bù trừ, người phê duyệt, thời hạn và cơ chế rà soát. Ngoại lệ không nên trở thành quyền vĩnh viễn.

## 10. Quy trình cấp quyền (provisioning)

Sau khi phê duyệt, quyền được cấp theo đúng quyết định. Đây là bước kỹ thuật và vận hành cần có kiểm soát.

### Các bước thực hiện

1. Xác minh yêu cầu đã được phê duyệt đầy đủ.
2. Xác minh danh tính và trạng thái tài khoản.
3. Đối chiếu tài nguyên, vai trò, phạm vi và thời hạn.
4. Kiểm tra xung đột quyền và điều kiện bảo mật.
5. Cấp quyền qua workflow hoặc công cụ được phê duyệt.
6. Ghi nhận người thực hiện, thời điểm và hệ thống.
7. Xác minh quyền thực tế khớp với yêu cầu.
8. Thông báo kết quả cho người dùng và chủ sở hữu.
9. Lưu bằng chứng và đặt lịch rà soát/hết hạn.

### Cấp quyền tự động

Tự động hóa có thể giảm lỗi và rút ngắn thời gian xử lý khi:

- Vai trò và quyền đã được chuẩn hóa.
- Nguồn danh tính đáng tin cậy.
- Quy tắc phê duyệt rõ ràng.
- Có kiểm tra SoD và điều kiện bảo mật.
- Workflow ghi log đầy đủ.
- Có đối soát giữa yêu cầu và quyền thực tế.

Không nên tự động cấp quyền nhạy cảm chỉ dựa trên một thuộc tính không được xác minh hoặc một yêu cầu tự khai.

### Xác minh sau cấp

Người thực hiện hoặc hệ thống kiểm soát cần xác minh:

- Quyền được cấp đúng tài khoản.
- Quyền đúng vai trò và phạm vi.
- Không có quyền bổ sung ngoài yêu cầu.
- Ngày hết hạn được thiết lập nếu cần.
- MFA/PAM và điều kiện truy cập đã có hiệu lực.
- Bằng chứng được lưu và liên kết với request ID.

## 11. Thay đổi quyền khi người dùng chuyển vai trò

Khi nhân viên chuyển phòng ban, thay đổi chức năng hoặc được giao nhiệm vụ mới, quyền cũ cần được đánh giá lại. Chỉ cộng quyền mới mà không loại bỏ quyền cũ có thể tạo ra quyền tích lũy (privilege creep).

### Quy trình mover

- Nhận sự kiện thay đổi từ hệ thống nhân sự hoặc chủ sở hữu.
- Xác định ngày hiệu lực và nhiệm vụ mới.
- Đối chiếu quyền hiện có với vai trò mới.
- Loại bỏ quyền không còn cần thiết.
- Yêu cầu và phê duyệt quyền bổ sung.
- Kiểm tra xung đột SoD.
- Xác minh quyền sau thay đổi.
- Cập nhật hồ sơ và lịch rà soát.

### Không giả định chuyển vai trò chỉ cần thêm quyền

Nếu người dùng chuyển từ tài chính sang mua sắm, việc thêm quyền mua sắm mà vẫn giữ quyền phê duyệt thanh toán cũ có thể tạo xung đột. Quy trình mover cần xem xét đồng thời việc cấp và thu hồi.

## 12. Quyền tạm thời và Just-in-Time access

Temporary access là quyền có thời hạn xác định. Just-in-Time (JIT) access là mô hình cấp quyền khi có nhu cầu và trong khoảng thời gian ngắn nhất cần thiết, thay vì duy trì quyền đặc quyền thường trực.

### Khi nên dùng

- Hỗ trợ kỹ thuật theo phiên.
- Bảo trì hệ thống.
- Điều tra sự cố.
- Triển khai thay đổi có thời hạn.
- Truy cập dữ liệu phục vụ một nhiệm vụ cụ thể.

### Điều kiện kiểm soát

- Có người yêu cầu và lý do cụ thể.
- Xác định tài nguyên, thao tác và phạm vi.
- Phê duyệt trước khi kích hoạt, trừ cơ chế khẩn.
- Đặt thời hạn và tự động hết hiệu lực.
- Áp dụng MFA hoặc xác thực tăng cường.
- Dùng PAM hoặc ghi nhận phiên khi phù hợp.
- Theo dõi hoạt động trong thời gian quyền có hiệu lực.
- Thu hồi ngay khi nhiệm vụ kết thúc.
- Lưu bằng chứng và rà soát ngoại lệ.

### JIT và quyền thường trực

Quyền thường trực có thể cần thiết cho một số nhiệm vụ vận hành, nhưng quyền nhạy cảm nên được giảm thời gian tồn tại khi có thể. JIT giảm cửa sổ phơi lộ nhưng cần quy trình cấp quyền nhanh, nguồn danh tính tin cậy và cơ chế xử lý khi hệ thống cấp quyền gặp lỗi.

## 13. Quản trị quyền đặc quyền

Quyền đặc quyền có thể thay đổi cấu hình, dữ liệu, danh tính hoặc hoạt động của nhiều người dùng. Một lỗi hoặc hành vi lạm dụng có thể tạo tác động lớn.

### Ví dụ quyền đặc quyền

- Domain administrator hoặc cloud organization administrator.
- Quản trị cơ sở dữ liệu.
- Quản trị hệ thống và nền tảng ảo hóa.
- Quản trị IAM, PAM và khóa mã hóa.
- Quyền thay đổi chính sách bảo mật hoặc firewall.
- Quyền triển khai mã vào production.
- Quyền truy cập dữ liệu nhạy cảm ở quy mô lớn.

### Yêu cầu đối với access request đặc quyền

- Nêu rõ nhiệm vụ và hệ thống cụ thể.
- Chứng minh quyền thông thường không đủ.
- Giới hạn thao tác và phạm vi.
- Có phê duyệt theo ma trận đặc quyền.
- Dùng tài khoản quản trị riêng khi phù hợp.
- Áp dụng MFA và PAM.
- Giới hạn thời gian hoặc dùng JIT.
- Ghi log và giám sát phiên.
- Có hậu kiểm hoặc rà soát độc lập.

### Tài khoản quản trị riêng

Người dùng có thể có tài khoản làm việc thông thường và tài khoản quản trị. Tài khoản quản trị chỉ dùng cho nhiệm vụ cần đặc quyền, không dùng cho email hoặc hoạt động duyệt web thông thường. Điều này giảm nguy cơ lộ thông tin xác thực và giới hạn phạm vi tác động.

## 14. Emergency access và break-glass

Break-glass access là cơ chế truy cập khẩn cấp để duy trì hoặc khôi phục dịch vụ khi quy trình thông thường không thể đáp ứng kịp thời. Đây là ngoại lệ được kiểm soát, không phải lối tắt cho công việc thường ngày.

### Điều kiện sử dụng

- Có sự cố hoặc tình huống khẩn được định nghĩa.
- Người sử dụng có thẩm quyền theo quy trình.
- Phạm vi quyền tối thiểu để xử lý.
- Thời hạn ngắn và cơ chế thu hồi.
- Ghi nhận lý do, thời điểm và người sử dụng.
- Có giám sát hoặc thông báo độc lập khi khả thi.
- Thực hiện hậu kiểm sau khi kết thúc.

### Bảo vệ tài khoản break-glass

- Lưu trữ thông tin xác thực trong cơ chế kiểm soát đặc biệt.
- Giới hạn người được phép lấy thông tin.
- Kiểm tra khả năng sử dụng theo lịch mà không làm lộ bí mật.
- Ghi nhận mọi lần truy cập và thay đổi.
- Thay đổi bí mật sau khi sử dụng nếu phù hợp.
- Rà soát việc sử dụng và xác minh hành động.

### Hậu kiểm

Sau khi sử dụng, cần ghi nhận sự kiện, hành động, tài nguyên đã truy cập, thay đổi đã thực hiện, lý do không dùng quy trình chuẩn và kết quả. Nếu phát hiện sử dụng sai mục đích, phải chuyển xử lý theo quy trình liên quan.

## 15. Truy cập của nhà cung cấp và bên thứ ba

Nhà cung cấp thường cần quyền hỗ trợ, bảo trì hoặc tích hợp. Quyền của họ phải gắn với hợp đồng, dịch vụ, người chịu trách nhiệm và thời hạn.

### Thông tin cần xác định

- Pháp nhân và nhà cung cấp.
- Danh tính cá nhân hoặc workload cần truy cập.
- Hợp đồng, ticket hoặc yêu cầu dịch vụ liên quan.
- Hệ thống, dữ liệu và môi trường được phép.
- Mục đích, thao tác và thời gian.
- Người bảo trợ nội bộ (sponsor).
- Người phê duyệt và chủ sở hữu hệ thống.
- Phương thức truy cập, MFA, VPN, PAM và logging.
- Ngày hết hạn hoặc sự kiện kết thúc.

### Nguyên tắc

- Dùng danh tính riêng cho từng người, hạn chế tài khoản dùng chung.
- Cấp quyền theo từng nhiệm vụ và thời hạn.
- Không cho phép nhà cung cấp tự phê duyệt quyền của mình.
- Ghi log phiên truy cập và thao tác nhạy cảm.
- Rà soát quyền khi thay đổi nhân sự nhà cung cấp.
- Thu hồi quyền khi hợp đồng hoặc nhiệm vụ kết thúc.
- Xác minh tài khoản, token và khóa truy cập đã bị thu hồi.

### Ví dụ

Một kỹ sư nhà cung cấp cần truy cập máy chủ ứng dụng trong hai giờ để xử lý lỗi. Yêu cầu phải gắn với ticket sự cố, máy chủ cụ thể, người bảo trợ nội bộ, thao tác dự kiến và thời hạn. Sau phê duyệt, quyền được cấp qua PAM, phiên được ghi nhận và quyền tự hết hạn. Chủ sở hữu hệ thống xác minh kết quả sau phiên.

## 16. Tài khoản dịch vụ và danh tính phi con người

Tài khoản dịch vụ thường chạy tác vụ tự động hoặc cho phép ứng dụng giao tiếp. Chúng có thể tồn tại lâu, ít được chú ý và sở hữu quyền rộng.

### Yêu cầu trong access request

- Tên workload hoặc ứng dụng và chủ sở hữu.
- Mục đích kỹ thuật và luồng nghiệp vụ.
- Hệ thống, API và dữ liệu cần truy cập.
- Hành động được phép.
- Môi trường và phạm vi mạng.
- Cơ chế xác thực như chứng thư, workload identity hoặc secret.
- Nơi lưu và quy trình xoay vòng bí mật.
- Thời hạn, điều kiện hết hiệu lực và người chịu trách nhiệm.
- Log, cảnh báo và quy trình xử lý khi bị lộ.

### Nguyên tắc quản trị

- Không dùng tài khoản cá nhân làm danh tính chạy dịch vụ.
- Không chia sẻ secret trong mã nguồn hoặc tài liệu không bảo vệ.
- Tránh quyền quản trị rộng khi chỉ cần quyền gọi một API.
- Dùng danh tính workload hoặc cơ chế ngắn hạn khi nền tảng hỗ trợ.
- Theo dõi quyền và hoạt động bất thường.
- Rà soát tài khoản không còn chủ sở hữu hoặc ứng dụng đã ngừng.
- Thu hồi credential khi thay đổi kiến trúc hoặc kết thúc dịch vụ.

### Tài khoản không có hoạt động

Tài khoản dịch vụ không hoạt động có thể vẫn giữ quyền. Cần xác minh chủ sở hữu và phụ thuộc trước khi vô hiệu hóa, vì việc xóa nhầm có thể làm gián đoạn hệ thống. Nếu không xác định được chủ sở hữu, chuyển cấp để đánh giá và xử lý theo quy trình.

## 17. Từ chối, trả lại và yêu cầu bổ sung

Không phải mọi yêu cầu đều phải được chấp thuận. Quy trình cần có trạng thái từ chối hoặc trả lại rõ ràng.

### Lý do từ chối

- Không có mục đích nghiệp vụ hợp lệ.
- Người yêu cầu hoặc danh tính không được xác minh.
- Quyền vượt quá nhu cầu.
- Có xung đột SoD chưa được xử lý.
- Người phê duyệt không có thẩm quyền.
- Điều kiện bảo mật chưa đáp ứng.
- Nghĩa vụ hoặc hợp đồng không cho phép.
- Rủi ro còn lại vượt khẩu vị hoặc thẩm quyền chấp nhận.
- Tài nguyên không có chủ sở hữu hoặc chưa được phân loại.

### Trả lại để bổ sung

Nếu thiếu thông tin, yêu cầu có thể được trả lại với nội dung cụ thể: cần bổ sung nhiệm vụ, phạm vi dữ liệu, thời hạn, người bảo trợ hoặc phê duyệt. Không nên để yêu cầu ở trạng thái chờ mà không có người chịu trách nhiệm và thời hạn xử lý.

### Ghi nhận quyết định

Từ chối cần có lý do và người quyết định. Người yêu cầu có thể gửi lại khi nhu cầu hoặc điều kiện thay đổi; yêu cầu mới phải được đánh giá theo thông tin hiện tại.

## 18. Thay đổi, gia hạn và thu hồi quyền

Access request không kết thúc khi quyền được cấp. Tổ chức cần quản lý quyền trong suốt vòng đời.

### Gia hạn

Quyền tạm thời chỉ được gia hạn khi nhu cầu vẫn tồn tại và người có thẩm quyền phê duyệt lại. Cần ghi lý do, thời hạn mới và đánh giá xem có nên chuyển sang vai trò chuẩn hay không.

### Điều chỉnh

Khi thay đổi phạm vi hoặc mức quyền, cần tạo yêu cầu điều chỉnh hoặc cập nhật workflow hiện có. Không sửa trực tiếp entitlement mà không có quyết định và dấu vết.

### Thu hồi

Thu hồi có thể được kích hoạt bởi:

- Nhân viên nghỉ việc hoặc kết thúc hợp đồng.
- Chuyển vai trò hoặc đơn vị.
- Nhiệm vụ tạm thời hoàn tất.
- Nhà cung cấp thay nhân sự hoặc kết thúc dịch vụ.
- Quyền không còn cần thiết.
- Vi phạm chính sách hoặc sự cố.
- Chủ sở hữu tài nguyên yêu cầu.

### Xác minh thu hồi

Kiểm tra quyền đã bị loại bỏ ở tất cả lớp liên quan: ứng dụng, nhóm, hệ thống, API, VPN, tài khoản đặc quyền, token và quyền kế thừa. Vô hiệu hóa tài khoản ở một hệ thống không đảm bảo mọi quyền ở hệ thống khác đã bị thu hồi.

## 19. Liên kết với Joiner–Mover–Leaver

Joiner–Mover–Leaver (JML) là mô hình quản lý vòng đời danh tính theo các sự kiện nhân sự.

| Sự kiện | Hành động IAM | Rủi ro cần kiểm soát |
|---|---|---|
| Joiner – vào tổ chức | Tạo danh tính, tài khoản và cấp vai trò theo nhiệm vụ | Cấp nhầm người, cấp trước ngày hiệu lực hoặc cấp quá quyền |
| Mover – đổi vai trò | Rà soát quyền cũ, thu hồi và cấp quyền mới | Privilege creep và xung đột SoD |
| Leaver – rời tổ chức | Vô hiệu hóa danh tính, thu hồi quyền và credential | Tài khoản tồn tại sau khi hết quan hệ |

### Nguồn sự kiện

Hệ thống nhân sự, quản lý hợp đồng hoặc workflow nhà cung cấp có thể tạo sự kiện JML. Cần xác minh nguồn dữ liệu, thời điểm hiệu lực và xử lý các trường hợp thay đổi khẩn.

### Quyền khẩn khi leaver

Với trường hợp chấm dứt quan hệ có rủi ro cao, tổ chức có thể cần thu hồi quyền theo thời điểm đã xác định và phối hợp với an toàn thông tin, nhân sự, pháp chế. Việc thực hiện cần bảo đảm thẩm quyền và ghi nhận bằng chứng.

## 20. Kiểm soát truy cập dựa trên ngữ cảnh

Một số quyền cần được quyết định theo điều kiện tại thời điểm truy cập, không chỉ dựa trên vai trò tĩnh.

### Điều kiện có thể áp dụng

- Mức độ tin cậy của thiết bị.
- Vị trí hoặc mạng truy cập.
- Thời gian và lịch làm việc.
- Mức nhạy cảm của tài nguyên.
- Trạng thái MFA hoặc xác thực tăng cường.
- Tình trạng rủi ro của phiên.
- Loại dữ liệu và hành động được yêu cầu.
- Trạng thái nhân sự hoặc hợp đồng.

### Conditional access

Conditional access có thể yêu cầu MFA, giới hạn thiết bị, chặn vị trí rủi ro hoặc yêu cầu xác thực lại trước thao tác nhạy cảm. Điều kiện phải minh bạch, kiểm thử và có cơ chế xử lý ngoại lệ phù hợp.

### Chính sách động không thay thế quản trị quyền

Một chính sách truy cập theo ngữ cảnh có thể giảm rủi ro phiên, nhưng không thay thế việc xác định người dùng có entitlement hợp lệ. Người dùng không có quyền vẫn phải bị từ chối dù thiết bị và vị trí đáng tin cậy.

## 21. Quy trình access request tổng thể

Một quy trình tham khảo có thể triển khai qua mười hai bước.

### Bước 1: Khởi tạo yêu cầu

Người yêu cầu hoặc workflow JML tạo request với danh tính, tài nguyên, quyền, mục đích và thời hạn.

### Bước 2: Xác minh danh tính và trạng thái

Đối chiếu nguồn nhân sự, hợp đồng hoặc hệ thống danh tính; xác định người thụ hưởng và sponsor nếu là bên thứ ba.

### Bước 3: Xác định phạm vi quyền

Chọn role hoặc entitlement cụ thể; giới hạn dữ liệu, môi trường, thao tác và thời gian.

### Bước 4: Đánh giá rủi ro

Xem xét mức nhạy cảm, đặc quyền, SoD, nghĩa vụ và quyền hiện có.

### Bước 5: Xác định luồng phê duyệt

Chọn người phê duyệt theo chủ sở hữu tài nguyên, mức rủi ro và ma trận thẩm quyền.

### Bước 6: Phê duyệt hoặc từ chối

Người có thẩm quyền xem xét nhu cầu, rủi ro, điều kiện và thời hạn; ghi quyết định.

### Bước 7: Kiểm tra điều kiện trước cấp

Xác minh MFA, thiết bị, PAM, đào tạo, thỏa thuận bảo mật hoặc điều kiện khác nếu áp dụng.

### Bước 8: Cấp quyền

IAM hoặc chủ sở hữu kỹ thuật thực hiện provisioning theo đúng quyết định.

### Bước 9: Xác minh kết quả

Đối chiếu quyền thực tế với request; kiểm tra phạm vi và thời hạn.

### Bước 10: Thông báo và lưu bằng chứng

Thông báo kết quả cho người liên quan, lưu phê duyệt, log và liên kết request ID.

### Bước 11: Rà soát và hết hạn

Đưa quyền vào chu kỳ access review; tự động thu hồi quyền tạm thời khi hết hạn.

### Bước 12: Điều chỉnh hoặc thu hồi

Khi nhiệm vụ thay đổi hoặc kết thúc, thực hiện mover/leaver và xác minh quyền đã được loại bỏ.

### Luồng xử lý

~~~text
Khởi tạo access request
          |
          v
Xác minh danh tính và mục đích
          |
          v
Xác định entitlement và phạm vi
          |
          v
Đánh giá rủi ro / SoD / thời hạn
          |
          v
Phê duyệt đúng thẩm quyền
          |
          v
Kiểm tra điều kiện bảo mật
          |
          v
Provisioning và xác minh
          |
          v
Lưu bằng chứng, rà soát, hết hạn
          |
          v
Điều chỉnh hoặc thu hồi
~~~

## 22. Bằng chứng và khả năng truy vết

Access request là một kiểm soát chỉ có thể kiểm toán hiệu quả khi hồ sơ thể hiện toàn bộ quyết định và thao tác.

### Bằng chứng cần lưu

- Nội dung yêu cầu và request ID.
- Danh tính người yêu cầu và người thụ hưởng.
- Mục đích nghiệp vụ và phạm vi.
- Vai trò hoặc quyền được yêu cầu.
- Kết quả kiểm tra xung đột và rủi ro.
- Phê duyệt, từ chối hoặc điều kiện.
- Người cấp quyền và thời điểm.
- Log hoặc báo cáo quyền thực tế.
- Kết quả xác minh.
- Ngày hết hạn và bằng chứng thu hồi.
- Ngoại lệ, gia hạn và quyết định liên quan.

### Tính toàn vẹn và lưu giữ

Bằng chứng cần có nguồn, thời điểm và người thực hiện. Quyền sửa hoặc xóa hồ sơ phải được giới hạn. Thời hạn lưu giữ được xác định theo chính sách, nghĩa vụ và nhu cầu kiểm toán; không mặc định giữ mọi dữ liệu vô thời hạn.

### Không chỉ lưu ảnh chụp màn hình

Ảnh chụp có thể hỗ trợ minh họa nhưng thường không đủ để chứng minh nguồn, lịch sử hoặc toàn bộ phạm vi. Nên giữ ticket, log hệ thống, dữ liệu entitlement và bản ghi phê duyệt có thể truy vết.

## 23. Access review và chứng nhận quyền

Access review là hoạt động rà soát quyền đã cấp để xác định chúng còn phù hợp hay không. Đây là kiểm soát phát hiện bổ sung cho access request.

### Mục tiêu

- Xác minh quyền còn phù hợp với nhiệm vụ.
- Phát hiện quyền dư thừa hoặc không sử dụng.
- Xác định tài khoản không có chủ sở hữu.
- Phát hiện xung đột SoD.
- Kiểm tra quyền tạm thời quá hạn.
- Xác minh quyền của nhà cung cấp và tài khoản dịch vụ.

### Vai trò người rà soát

Quản lý xác nhận nhu cầu của nhân viên; chủ sở hữu ứng dụng hoặc dữ liệu xác nhận quyền trên tài nguyên; bộ phận IAM cung cấp dữ liệu; an toàn thông tin hoặc kiểm soát nội bộ hỗ trợ với quyền nhạy cảm.

### Rà soát phải có hành động

Nếu người rà soát đánh dấu “không còn cần”, cần tạo tác vụ thu hồi, theo dõi thời hạn và xác minh quyền thực tế đã bị loại bỏ. Việc chỉ ghi nhận quyết định mà không thực hiện thu hồi không hoàn thành kiểm soát.

## 24. Ngoại lệ và chấp nhận rủi ro

Một số nhu cầu có thể không phù hợp hoàn toàn với vai trò chuẩn. Ngoại lệ cần được xem xét có kiểm soát.

### Hồ sơ ngoại lệ

- Yêu cầu hoặc quyền không đáp ứng chuẩn.
- Lý do và nhu cầu nghiệp vụ.
- Phạm vi và thời hạn.
- Rủi ro và xung đột phát sinh.
- Biện pháp bù trừ.
- Chủ sở hữu rủi ro.
- Người phê duyệt theo thẩm quyền.
- Ngày rà soát và điều kiện kết thúc.

### Nguyên tắc

- Ưu tiên thay đổi thiết kế quyền để tránh ngoại lệ.
- Không chấp nhận ngoại lệ vượt thẩm quyền.
- Không dùng acceptance để miễn nghĩa vụ pháp lý hoặc hợp đồng.
- Giới hạn thời hạn và rà soát định kỳ.
- Thu hồi ngoại lệ khi nhu cầu kết thúc.
- Theo dõi số lượng và xu hướng ngoại lệ.

### Biện pháp bù trừ

Có thể gồm giám sát phiên, rà soát độc lập, giới hạn giao dịch, yêu cầu xác nhận kép, cảnh báo bất thường hoặc tách quyền ở bước khác. Biện pháp phải thực sự giảm rủi ro và có bằng chứng vận hành.

## 25. Chỉ số hiệu quả access request

Chỉ số cần phản ánh tốc độ, chất lượng, mức độ kiểm soát và rủi ro.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Thời gian xử lý trung bình | Hiệu quả workflow | Phân tích theo loại quyền và mức rủi ro |
| Tỷ lệ yêu cầu đủ thông tin ngay lần đầu | Chất lượng biểu mẫu và hướng dẫn | Không khuyến khích phê duyệt thiếu kiểm tra |
| Tỷ lệ yêu cầu có phê duyệt hợp lệ | Mức tuân thủ quy trình | Kiểm tra thẩm quyền và thời điểm |
| Tỷ lệ quyền cấp đúng yêu cầu | Chất lượng provisioning | Đối chiếu entitlement thực tế |
| Tỷ lệ quyền tạm thời được thu hồi đúng hạn | Hiệu quả quản lý thời hạn | Kiểm tra cả quyền kế thừa |
| Số quyền đặc quyền thường trực | Mức phơi lộ đặc quyền | Phân tích nhu cầu và khả năng dùng JIT |
| Số xung đột SoD chưa xử lý | Rủi ro phân tách nhiệm vụ | Theo dõi thời gian tồn đọng |
| Tỷ lệ yêu cầu bị từ chối | Chất lượng yêu cầu hoặc kiểm soát | Phân tích nguyên nhân, không tối ưu để giảm bằng mọi giá |
| Tỷ lệ tài khoản không có owner | Chất lượng quản trị danh tính | Ưu tiên xác minh và xử lý |
| Thời gian thu hồi sau sự kiện leaver | Khả năng giảm quyền kịp thời | Đo theo mốc hiệu lực và nghĩa vụ |
| Tỷ lệ access review hoàn thành | Mức bao phủ rà soát | Cần theo dõi hành động thu hồi sau review |
| Số thay đổi quyền ngoài workflow | Mức thay đổi không kiểm soát | Đối chiếu log hệ thống và ticket |

### Leading và lagging indicators

Leading indicators có thể gồm yêu cầu thiếu thời hạn, tài khoản sắp hết hợp đồng chưa có kế hoạch thu hồi hoặc quyền đặc quyền chưa được rà soát. Lagging indicators có thể gồm truy cập trái phép, xung đột quyền đã xảy ra hoặc phát hiện kiểm toán do cấp quyền sai.

Không nên chỉ tối ưu thời gian xử lý. Một workflow rất nhanh nhưng cấp quyền sai hoặc thiếu phê duyệt sẽ làm tăng rủi ro.

## 26. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Requester | Tạo yêu cầu và cung cấp lý do, phạm vi, thời hạn |
| Beneficiary | Sử dụng quyền đúng mục đích và bảo vệ thông tin xác thực |
| Line manager | Xác nhận nhiệm vụ và nhu cầu của nhân sự |
| Resource/data owner | Quyết định quyền truy cập vào tài nguyên hoặc dữ liệu thuộc phạm vi |
| IAM team | Vận hành workflow, provisioning, reconciliation và lưu bằng chứng |
| CISO/ATTT | Xác định yêu cầu bảo mật, rà soát quyền nhạy cảm và giám sát |
| Risk owner | Đánh giá và chịu trách nhiệm về rủi ro còn lại theo thẩm quyền |
| HR/vendor manager | Cung cấp sự kiện nhân sự, hợp đồng và trạng thái quan hệ |
| Application/system owner | Duy trì role, entitlement và quyền kỹ thuật |
| Internal audit | Đánh giá độc lập thiết kế và hiệu quả kiểm soát |

### RACI minh họa

RACI gồm Responsible (thực hiện), Accountable (chịu trách nhiệm cuối cùng), Consulted (được tham vấn) và Informed (được thông báo).

| Hoạt động | Requester/Manager | Resource owner | IAM team | ATTT/Risk | HR/Vendor manager |
|---|---|---|---|---|---|
| Tạo yêu cầu | R | I | C | I | C |
| Xác nhận nhu cầu | A/R | C | I | I | C |
| Phê duyệt quyền tài nguyên | C | A/R | I | C | I |
| Rà soát rủi ro/SoD | C | C | R | A/C | I |
| Cấp quyền | I | C | A/R | C | I |
| Xác minh sau cấp | C | A/C | R | C | I |
| Thu hồi khi leaver | I | C | R | C | A/R |
| Rà soát định kỳ | R | A/R | C | C | C |

Ma trận phải được điều chỉnh theo cơ cấu tổ chức và ma trận thẩm quyền. Với quyền nhạy cảm, có thể cần nhiều vai trò phê duyệt độc lập.

## 27. Ví dụ thực tế: cấp quyền truy cập ERP

### Bối cảnh

Một nhân viên mới gia nhập bộ phận tài chính và cần sử dụng ERP để xem báo cáo công nợ. Hệ thống có các vai trò riêng cho đọc báo cáo, tạo giao dịch, phê duyệt thanh toán và quản trị.

### Khởi tạo

Quản lý gửi yêu cầu cho nhân viên, nêu nhiệm vụ, báo cáo cần truy cập, đơn vị dữ liệu và ngày bắt đầu. Yêu cầu chọn vai trò chỉ đọc báo cáo công nợ, không yêu cầu quyền tạo hoặc phê duyệt giao dịch.

### Đánh giá

Chủ sở hữu ERP kiểm tra role có đúng phạm vi không. IAM kiểm tra người dùng đã có quyền nào và có xung đột SoD không. Quản lý xác nhận nhu cầu; chủ sở hữu dữ liệu phê duyệt phạm vi truy cập.

### Cấp quyền và xác minh

IAM cấp vai trò đã duyệt, kiểm tra tài khoản và xác minh người dùng chỉ xem được dữ liệu thuộc đơn vị được phép. Ticket ghi người cấp, thời điểm và quyền thực tế.

### Rà soát

Khi nhân viên chuyển sang bộ phận khác, sự kiện mover kích hoạt rà soát. Quyền đọc công nợ cũ được thu hồi nếu không còn cần; quyền mới được yêu cầu theo nhiệm vụ mới.

Ví dụ cho thấy access request cần xác định đúng vai trò và phạm vi dữ liệu, đồng thời xem xét quyền hiện có để tránh tích lũy quyền.

## 28. Ví dụ thực tế: quyền quản trị khẩn cấp

### Bối cảnh

Một sự cố làm dịch vụ xác thực bị gián đoạn. Nhóm vận hành cần quyền quản trị để khôi phục dịch vụ, trong khi tài khoản quản trị thông thường không thể sử dụng.

### Kích hoạt

Trưởng ca xác nhận tình huống thuộc điều kiện break-glass, tạo hồ sơ khẩn cấp và xin phê duyệt theo cơ chế được ủy quyền. Yêu cầu xác định hệ thống, phạm vi thao tác và thời gian dự kiến.

### Sử dụng

Người được phép lấy thông tin xác thực qua kho bảo mật, xác thực mạnh nếu có thể và thực hiện thao tác trong phiên được giám sát. Hoạt động được ghi log và thông báo cho người chịu trách nhiệm.

### Hậu kiểm

Sau khi dịch vụ phục hồi, quyền được thu hồi hoặc tài khoản được khóa lại, bí mật được thay đổi theo quy trình. Nhóm rà soát log, xác minh thay đổi, ghi nhận lý do và bài học. Nếu quyền được sử dụng ngoài phạm vi, chuyển xử lý theo quy trình sự cố hoặc điều tra.

## 29. Tích hợp access request với các hệ thống quản trị

Workflow IAM cần nhận và gửi dữ liệu từ các hệ thống liên quan để bảo đảm thông tin cập nhật.

### HRIS và quản lý hợp đồng

Nhận sự kiện joiner, mover, leaver và trạng thái nhà cung cấp. Cần kiểm tra nguồn dữ liệu và ngày hiệu lực để tránh cấp hoặc thu hồi sai thời điểm.

### ITSM và change management

Liên kết yêu cầu quyền với ticket dịch vụ hoặc thay đổi. Quyền phục vụ triển khai cần có phạm vi, thời hạn và xác minh sau khi thay đổi kết thúc.

### CMDB và inventory

Xác định chủ sở hữu, mức trọng yếu và môi trường của tài nguyên. Tài nguyên không có owner cần được xử lý trước khi cấp quyền nhạy cảm.

### GRC và risk register

Liên kết yêu cầu với rủi ro, SoD, ngoại lệ, acceptance và hành động khắc phục. Quyền vượt khẩu vị cần được chuyển cấp.

### SIEM, PAM và công cụ giám sát

Gửi log về yêu cầu, phê duyệt, cấp quyền, phiên đặc quyền và thu hồi. Cảnh báo khi có thay đổi ngoài workflow hoặc hoạt động bất thường.

### Quản lý nhà cung cấp

Liên kết quyền bên thứ ba với hợp đồng, sponsor, dịch vụ và ngày kết thúc. Khi hợp đồng hoặc nhân sự thay đổi, workflow cần kích hoạt rà soát quyền.

## 30. Sai lầm thường gặp

- **Yêu cầu quá chung chung:** không xác định nhiệm vụ, tài nguyên hoặc phạm vi.
- **Người yêu cầu tự phê duyệt:** làm mất kiểm soát độc lập.
- **Quản lý phê duyệt mọi thứ:** người phê duyệt không hiểu quyền hoặc không sở hữu tài nguyên.
- **Cấp quyền rộng để thuận tiện:** vi phạm least privilege.
- **Chỉ kiểm tra quyền mới:** bỏ qua xung đột với quyền hiện có.
- **Chỉ thêm quyền khi mover:** tạo privilege creep.
- **Quyền tạm thời không có hạn:** quyền tồn tại sau khi nhiệm vụ kết thúc.
- **Không xác minh provisioning:** ticket đóng nhưng quyền thực tế sai.
- **Dùng tài khoản chung:** không truy vết được người thực hiện.
- **Tài khoản dịch vụ không có owner:** quyền tồn tại mà không ai chịu trách nhiệm.
- **Không quản lý quyền nhà cung cấp:** tài khoản vẫn hoạt động sau khi hết hợp đồng.
- **Break-glass không hậu kiểm:** ngoại lệ khẩn trở thành điểm mù.
- **Access review chỉ xác nhận:** không thực hiện thu hồi quyền không phù hợp.
- **Tự động hóa dựa trên dữ liệu lỗi thời:** cấp quyền theo thuộc tính không còn đúng.
- **Không lưu bằng chứng:** không thể giải trình ai yêu cầu, ai duyệt và ai cấp.
- **Chỉ đo tốc độ:** khuyến khích xử lý nhanh nhưng bỏ qua chất lượng và rủi ro.

## 31. Danh sách kiểm tra access request

Trước khi phê duyệt hoặc cấp quyền, có thể xác nhận:

- Danh tính và người thụ hưởng đã được xác minh.
- Mục đích nghiệp vụ và nhiệm vụ được mô tả cụ thể.
- Tài nguyên và phạm vi dữ liệu được xác định.
- Vai trò hoặc entitlement đáp ứng least privilege.
- Quyền hiện có đã được kiểm tra.
- Xung đột SoD đã được đánh giá.
- Người phê duyệt có thẩm quyền.
- Quyền đặc quyền có luồng phê duyệt và điều kiện riêng.
- Quyền tạm thời có ngày hết hạn.
- MFA, PAM và điều kiện bảo mật đã được áp dụng khi cần.
- Người thực hiện cấp quyền được xác định.
- Quyền thực tế đã được xác minh sau provisioning.
- Bằng chứng và log được lưu liên kết với request ID.
- Quyền được đưa vào lịch rà soát.
- Có quy trình thay đổi và thu hồi khi nhu cầu kết thúc.

## 32. Kết luận

Access request là cơ chế quản trị yêu cầu thay đổi quyền truy cập theo danh tính, nhiệm vụ, tài nguyên, rủi ro và thẩm quyền. Một quy trình hiệu quả xác minh người thụ hưởng, làm rõ mục đích và phạm vi, chọn quyền tối thiểu, kiểm tra xung đột, phê duyệt đúng thẩm quyền, cấp quyền có kiểm soát và xác minh kết quả.

Quyền cần được quản lý xuyên suốt vòng đời: cấp mới, thay đổi khi chuyển vai trò, cấp tạm thời hoặc khẩn cấp, rà soát và thu hồi khi hết nhu cầu. Quyền đặc quyền, tài khoản dịch vụ và truy cập bên thứ ba cần kiểm soát tăng cường, thời hạn và khả năng truy vết. Khi access request được tích hợp với JML, quản lý rủi ro, quản lý nhà cung cấp và hệ thống giám sát, tổ chức có thể giảm quyền dư thừa, hạn chế truy cập trái phép và tạo bằng chứng đáng tin cậy cho quản trị IAM.
