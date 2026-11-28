# Ranh giới quản trị (Admin boundary)

Ranh giới quản trị xác định nơi bắt đầu và kết thúc quyền kiểm soát đặc quyền đối với một hệ thống. Nó cho biết ai có thể thay đổi cấu hình, cấp hoặc thu hồi quyền, triển khai phần mềm, truy cập dữ liệu nhạy cảm, khôi phục dịch vụ và thay đổi chính những cơ chế bảo vệ hệ thống. Đây là một phần trọng yếu của thiết kế bảo mật vì một tài khoản quản trị bị chiếm có thể cho phép tác nhân vượt qua nhiều kiểm soát vốn bảo vệ người dùng và ứng dụng.

Ranh giới quản trị không chỉ là trang quản trị hay mạng quản lý. Nó bao gồm danh tính có quyền cao, thiết bị dùng để quản trị, kênh truy cập, hệ thống cấp quyền, control plane, công cụ tự động hóa, quy trình phê duyệt, kho secret và hệ thống ghi nhận hoạt động. Một đường quản trị có thể đi qua nhiều tổ chức hoặc nhà cung cấp, ví dụ từ tài khoản nhân viên đến nhà cung cấp danh tính, nền tảng truy cập đặc quyền, cloud control plane và workload production.

Bài học này hướng dẫn cách xác định phạm vi quản trị, kiểm kê tài khoản và giao diện đặc quyền, phân tách quyền quản trị với quyền sử dụng thông thường, thiết kế truy cập an toàn, kiểm soát thay đổi, ghi nhận hoạt động và theo dõi các đường tấn công nhắm vào quyền quản trị.

## 1. Ranh giới quản trị là gì?

**Ranh giới quản trị (admin boundary)** là ranh giới bảo mật bao quanh các danh tính, giao diện, hệ thống và quy trình có khả năng thay đổi trạng thái bảo mật hoặc vận hành của tài sản. Các hành động nằm trong ranh giới này có thể bao gồm:

- Tạo, sửa, xóa hoặc cấu hình tài nguyên.
- Cấp, sửa, nâng cấp hoặc thu hồi quyền truy cập.
- Tạo tài khoản, thay đổi phương thức xác thực hoặc đặt lại thông tin đăng nhập.
- Triển khai mã, image, cấu hình và chính sách vào môi trường.
- Đọc hoặc xoay vòng secret, khóa mã hóa, chứng chỉ và token.
- Thay đổi mạng, DNS, firewall, endpoint hoặc chính sách truy cập.
- Khôi phục backup, xuất dữ liệu hoặc thay đổi chính sách lưu giữ.
- Tắt, sửa hoặc xóa log, cảnh báo và các biện pháp bảo vệ.
- Thực hiện thao tác khẩn cấp để khôi phục dịch vụ.

Một giao diện không có tên gọi "Admin" vẫn có thể thuộc ranh giới quản trị nếu nó cho phép thực hiện những hành động trên. Ví dụ, quyền sửa pipeline có thể cho phép phát hành mã vào production; quyền thay đổi DNS có thể chuyển hướng lưu lượng; quyền quản trị hệ thống danh tính có thể tạo tài khoản có đặc quyền cao.

Cần phân biệt bốn khái niệm liên quan:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Ranh giới ứng dụng | Hệ thống và phụ thuộc nào thuộc phạm vi cần bảo vệ? | Frontend, API, database, worker và dịch vụ bên ngoài |
| Ranh giới quản trị | Ai và hệ thống nào có thể thay đổi trạng thái hoặc quyền của tài sản? | Cloud IAM, console quản trị, pipeline phát hành, tài khoản DBA |
| Ranh giới mạng | Các thành phần nào có thể kết nối với nhau qua mạng? | Management subnet, VPN, bastion, private endpoint |
| Ranh giới dữ liệu | Dữ liệu nào được truy cập, xử lý hoặc chuyển giao theo quyền nào? | Database production, backup, kho secret và bản xuất dữ liệu |

Các ranh giới này có thể chồng lấn nhưng không thay thế nhau. Một console quản trị có thể truy cập qua Internet nhưng được bảo vệ bằng xác thực mạnh và chính sách thiết bị. Một máy chủ nằm trong mạng quản lý vẫn có thể bị xâm nhập nếu tài khoản quản trị dùng chung hoặc quyền của workload quá rộng.

## 2. Vì sao phải xác định riêng ranh giới quản trị?

Quyền quản trị có mức ảnh hưởng lớn hơn quyền sử dụng nghiệp vụ thông thường. Người dùng có thể tạo một đơn hàng hoặc xem dữ liệu của chính họ; quản trị viên có thể thay đổi quyền của nhiều người dùng, đọc dữ liệu của nhiều tenant hoặc thay đổi cách ứng dụng xác minh danh tính.

Nếu ranh giới quản trị không rõ, nhóm có thể bỏ sót các đường truy cập có tác động lớn:

- Tài khoản hỗ trợ có thể giả lập người dùng hoặc xem dữ liệu khách hàng.
- Quyền quản lý danh tính có thể tạo thêm quản trị viên.
- Pipeline có quyền triển khai có thể đưa mã tùy ý vào production.
- Tài khoản cloud có quyền sửa IAM có thể cấp thêm quyền cho chính nó.
- Quyền quản trị log có thể xóa dấu vết của một sự cố.
- Tài khoản nhà cung cấp có thể truy cập tenant hoặc hệ thống của tổ chức.
- Quyền khôi phục backup có thể thay thế dữ liệu hoặc đưa hệ thống về trạng thái không an toàn.

Xác định ranh giới giúp tổ chức biết nơi nào cần xác thực mạnh, phân quyền tối thiểu, phê duyệt độc lập, giám sát riêng và quy trình khẩn cấp. Nó cũng giúp giới hạn phạm vi kiểm thử: một nhóm được phép kiểm tra API nghiệp vụ chưa chắc được phép thay đổi IAM, xóa dữ liệu hoặc kiểm thử hệ thống quản trị của nhà cung cấp.

## 3. Nhận diện tài sản và hành động quản trị

Bắt đầu bằng cách liệt kê những hành động có thể thay đổi hệ thống, rồi lần ngược tới danh tính, giao diện và công cụ thực hiện chúng. Cách này phát hiện được quyền quản trị ẩn trong công cụ vận hành hoặc tự động hóa.

### 3.1. Nhóm tài sản cần kiểm kê

| Nhóm | Ví dụ | Rủi ro nếu bị kiểm soát |
|---|---|---|
| Hệ thống danh tính | IdP, directory, SSO, MFA, hệ thống provisioning | Tạo tài khoản, chiếm phiên hoặc cấp quyền đặc quyền |
| Cloud control plane | Cloud console, API quản lý, organization, account, subscription, project | Thay đổi tài nguyên, IAM, mạng và dữ liệu |
| Hạ tầng và nền tảng | Hypervisor, Kubernetes API, cluster manager, network controller | Thay đổi workload, node, policy và luồng mạng |
| Máy chủ và dữ liệu | SSH, RDP, bastion, database console, backup console | Thực thi lệnh, đọc hoặc thay đổi dữ liệu |
| Chuỗi cung ứng phần mềm | Source control, CI/CD, artifact registry, signing service | Thay đổi mã, pipeline, artifact và bản phát hành |
| Quản lý secret và khóa | Vault, KMS, HSM, certificate authority | Truy cập secret, giải mã dữ liệu hoặc giả mạo danh tính dịch vụ |
| Công cụ vận hành | ITSM, endpoint management, configuration management, RMM | Thay đổi thiết bị, phần mềm và cấu hình diện rộng |
| Ứng dụng SaaS | Admin console của CRM, email, HR, support, analytics | Truy cập dữ liệu tổ chức và thay đổi cấu hình tenant |
| Hệ thống giám sát | SIEM, log platform, alert manager, EDR console | Tắt cảnh báo, thay đổi chính sách hoặc xóa dấu vết |
| Quy trình khẩn cấp | Break-glass account, recovery key, emergency access | Vượt qua luồng cấp quyền thường lệ |

Không giới hạn kiểm kê ở giao diện có người dùng bấm trực tiếp. API quản trị, service account, script tự động, scheduled job và token của hệ thống tích hợp đều có thể thực hiện thao tác đặc quyền.

### 3.2. Lập danh mục hành động

Với mỗi tài sản, ghi rõ những hành động quản trị có thể thực hiện. Ví dụ:

| Tài sản | Hành động đặc quyền | Mức ảnh hưởng |
|---|---|---|
| IdP | Tạo quản trị viên, đặt lại MFA, thay đổi federation | Có thể chiếm quyền nhiều hệ thống |
| Cloud IAM | Sửa policy, gán role, tạo access key | Có thể mở rộng quyền trên cloud |
| Kubernetes control plane | Tạo workload, sửa RBAC, đọc secret | Có thể chiếm workload hoặc dữ liệu trong cluster |
| CI/CD | Sửa workflow, secret, runner hoặc approval rule | Có thể phát hành mã và cấu hình |
| Database production | Tạo user, cấp quyền, xuất dữ liệu, thay đổi schema | Có thể làm lộ hoặc phá hủy dữ liệu |
| Log platform | Sửa retention, xóa log, tắt alert | Có thể làm suy giảm khả năng phát hiện và điều tra |

Phân biệt quyền có thể thực hiện trực tiếp với quyền có thể đạt được gián tiếp. Một người không có quyền quản trị cloud vẫn có thể thay đổi production nếu họ sửa được pipeline đang dùng role triển khai rộng. Một tài khoản không đọc được secret có thể sửa workload để secret được gửi ra ngoài.

### 3.3. Ghi nhận chủ sở hữu và phạm vi

Mỗi tài sản quản trị cần có:

- Chủ sở hữu kỹ thuật và nhóm phê duyệt quyền.
- Tổ chức hoặc nhà cung cấp vận hành.
- Môi trường, account, tenant, region hoặc cluster liên quan.
- Danh sách danh tính và nhóm có quyền.
- Các thao tác đặc quyền được hỗ trợ.
- Cách truy cập, yêu cầu thiết bị và yếu tố xác thực.
- Nguồn log và thời gian lưu giữ.
- Quy trình cấp quyền, thu hồi và xử lý khẩn cấp.
- Ngày xác minh gần nhất và nguồn bằng chứng.

Nếu một tài sản không có chủ sở hữu, hãy coi đó là khoảng trống quản trị cần xử lý. Không tự suy ra người chịu trách nhiệm từ tên nhóm hoặc tên tài khoản.

## 4. Xác định các lớp trong đường quản trị

Một thao tác quản trị thường đi qua nhiều lớp. Mô tả chúng giúp phát hiện nơi quyền có thể bị nâng cấp hoặc bị chuyển tiếp mà không được kiểm tra.

| Lớp | Nội dung | Câu hỏi thiết kế |
|---|---|---|
| Người thực hiện | Nhân viên, nhà thầu, quản trị viên, người trực sự cố | Danh tính cá nhân có được xác minh và gắn với hành động không? |
| Thiết bị | Máy trạm quản trị, thiết bị đầu cuối, máy chủ nhảy | Thiết bị có được quản lý, cập nhật và kiểm tra trạng thái không? |
| Xác thực | SSO, MFA, chứng thư thiết bị, khóa bảo mật | Có chống phishing, chiếm phiên và tái sử dụng thông tin đăng nhập không? |
| Cấp quyền | IAM, RBAC, ABAC, PIM/PAM | Quyền có đúng người, đúng tài nguyên, đúng hành động và đúng thời gian không? |
| Kênh truy cập | VPN, ZTNA, bastion, private endpoint, API | Kết nối có được giới hạn và ghi nhận không? |
| Giao diện quản trị | Console, CLI, API, database client, portal | Mọi giao diện có áp dụng cùng chính sách và kiểm tra quyền không? |
| Tài sản đích | Cloud, máy chủ, database, ứng dụng, SaaS | Hệ thống đích có xác minh lại danh tính và quyền không? |
| Giám sát | Audit log, SIEM, cảnh báo, phê duyệt | Hành động có thể được truy vết và phát hiện bất thường không? |

Không nên dựa vào một lớp duy nhất. VPN không thay thế xác thực mạnh; MFA không thay thế phân quyền; bastion không đảm bảo lệnh trên máy đích là hợp lệ; phê duyệt ticket không chứng minh rằng quyền đã được thu hồi sau khi công việc kết thúc.

## 5. Phân loại danh tính và quyền quản trị

Phân loại danh tính giúp tránh cấp cùng một mức quyền cho mọi người cần hỗ trợ hệ thống.

### 5.1. Các loại danh tính

| Loại danh tính | Mục đích | Kiểm soát phù hợp |
|---|---|---|
| Tài khoản người dùng thường | Thực hiện công việc nghiệp vụ | Không có quyền quản trị mặc định |
| Tài khoản quản trị cá nhân | Thực hiện thao tác đặc quyền theo vai trò | Định danh cá nhân, MFA mạnh, cấp quyền có thời hạn và audit |
| Tài khoản dịch vụ | Ứng dụng hoặc job tự động gọi API | Workload identity, quyền hẹp, credential luân chuyển được |
| Tài khoản nhà cung cấp | Hỗ trợ hoặc vận hành theo hợp đồng | Phạm vi riêng, thời hạn, phê duyệt và giám sát |
| Tài khoản khẩn cấp | Khôi phục quyền truy cập khi luồng thường lệ hỏng | Lưu giữ an toàn, kích hoạt có kiểm soát, cảnh báo và kiểm tra định kỳ |
| Tài khoản dùng chung hoặc kế thừa | Hệ thống cũ chưa hỗ trợ định danh cá nhân | Hạn chế sử dụng, kiểm soát checkout, ghi nhận người nhận và kế hoạch loại bỏ |

Ưu tiên danh tính riêng cho từng người để mọi hành động có thể quy về một chủ thể. Nếu một hệ thống cũ buộc phải dùng tài khoản dùng chung, cần có cơ chế quản lý phiên hoặc checkout để biết ai đã sử dụng, vào thời điểm nào và cho mục đích gì.

### 5.2. Tách tài khoản thường và tài khoản đặc quyền

Một quản trị viên nên dùng tài khoản thông thường cho email, duyệt web và công việc hàng ngày; tài khoản đặc quyền chỉ dùng cho thao tác quản trị cần thiết. Tách biệt này giảm khả năng thông tin đăng nhập quản trị bị lộ qua hoạt động không liên quan.

Tài khoản đặc quyền cần:

- Gắn với một người và một vai trò cụ thể.
- Không dùng làm tài khoản email hoặc duyệt web hàng ngày.
- Có phương thức xác thực mạnh, ưu tiên MFA chống phishing.
- Không có quyền cao hơn nhu cầu thực tế.
- Có quy trình cấp, rà soát, thu hồi và xử lý khi nhân sự đổi vai trò.
- Được giám sát riêng và cảnh báo khi có hành động bất thường.

Không tạo tài khoản quản trị thường trực chỉ để tránh thao tác xin quyền. Nếu công việc chỉ cần quyền trong một khoảng thời gian, nên dùng cơ chế cấp quyền tạm thời.

### 5.3. RBAC, ABAC và quyền tối thiểu

RBAC (Role-Based Access Control) gán quyền thông qua vai trò. ABAC (Attribute-Based Access Control) quyết định quyền dựa trên thuộc tính như nhóm, môi trường, thiết bị, mức độ nhạy cảm hoặc thời gian.

Một ma trận quyền cần thể hiện vai trò, tài nguyên, hành động và điều kiện:

| Vai trò | Tài nguyên | Hành động | Điều kiện |
|---|---|---|---|
| Cloud operator | Tài nguyên ứng dụng | Xem trạng thái, khởi động lại dịch vụ | Chỉ account được phụ trách |
| IAM administrator | Danh tính và policy | Cấp hoặc thu hồi quyền | Phê duyệt độc lập cho quyền nhạy cảm |
| Database operator | Database production | Kiểm tra trạng thái, chạy tác vụ vận hành | Không mặc định đọc toàn bộ dữ liệu nghiệp vụ |
| Release manager | Quy trình phát hành | Phê duyệt release | Artifact đã qua kiểm tra |
| Security auditor | Cấu hình và audit log | Đọc và xuất bằng chứng | Không có quyền sửa hệ thống được kiểm toán |

Áp dụng quyền tối thiểu ở cả ba chiều: phạm vi tài nguyên, loại hành động và thời gian. Một role chỉ giới hạn vào đúng project nhưng có quyền tạo administrator vẫn có thể quá rộng.

## 6. Thiết kế truy cập đặc quyền

### 6.1. Xác thực mạnh

Tài khoản có thể thay đổi bảo mật hoặc cấp quyền cần được bảo vệ bằng phương thức xác thực mạnh. Ưu tiên passkey hoặc khóa bảo mật phần cứng hỗ trợ xác thực chống phishing. Nếu phải dùng phương thức khác, đánh giá rủi ro của SMS, mã dùng một lần, push approval và cơ chế khôi phục.

Các kiểm soát quan trọng:

- Yêu cầu MFA cho mọi tài khoản đặc quyền và phiên truy cập quản trị.
- Không cho phép hạ cấp xác thực âm thầm khi yếu tố mạnh không khả dụng.
- Bảo vệ quy trình đăng ký, thay thế và khôi phục yếu tố MFA.
- Ràng buộc phiên với danh tính và thiết bị theo khả năng nền tảng.
- Giới hạn thời lượng phiên và yêu cầu xác thực lại cho thao tác nhạy cảm.
- Thu hồi session, refresh token và credential khi phát hiện tài khoản bị xâm nhập.

MFA chỉ có tác dụng nếu quy trình khôi phục cũng được bảo vệ tương đương. Kẻ tấn công có thể nhắm vào helpdesk hoặc quy trình đặt lại MFA để vượt qua cơ chế xác thực mạnh.

### 6.2. Cấp quyền đúng lúc (JIT)

Just-In-Time (JIT) cấp quyền đặc quyền trong khoảng thời gian cần thiết thay vì duy trì quyền thường trực.

Một luồng JIT điển hình:

1. Người vận hành xác thực bằng danh tính cá nhân.
2. Chọn tài nguyên, vai trò, hành động và thời hạn cần thiết.
3. Nêu lý do hoặc liên kết ticket công việc.
4. Hệ thống kiểm tra điều kiện và yêu cầu phê duyệt nếu cần.
5. Quyền được cấp tự động với thời hạn ngắn.
6. Hoạt động quản trị được ghi log và liên kết với yêu cầu.
7. Quyền tự hết hạn hoặc được thu hồi khi hoàn tất.
8. Chủ sở hữu rà soát ngoại lệ và các phiên có dấu hiệu bất thường.

Thời hạn cần phù hợp với nhiệm vụ và rủi ro. Không dùng thời hạn dài chỉ vì tiện lợi; cũng không đặt thời hạn quá ngắn khiến người vận hành phải liên tục xin quyền hoặc tìm cách dùng credential ngoài quy trình.

### 6.3. Quản lý truy cập đặc quyền (PAM)

Privileged Access Management (PAM) tập trung kiểm soát tài khoản, credential và phiên đặc quyền. Tùy kiến trúc, PAM có thể cung cấp vault, cấp credential tạm thời, ghi phiên, phê duyệt và thu hồi quyền.

Khi thiết kế PAM, hãy xác định:

- Tài khoản và hệ thống nào được quản lý.
- Credential nào được lưu trong vault và ai có thể checkout.
- Cách xoay vòng mật khẩu, khóa, token và chứng chỉ.
- Phiên nào cần ghi hình hoặc ghi lệnh.
- Cách bảo vệ chính hệ thống PAM.
- Cách xử lý khi PAM hoặc IdP không khả dụng.
- Quy trình kiểm tra và thu hồi quyền khẩn cấp.

PAM trở thành mục tiêu có giá trị cao vì nó tập trung nhiều credential. Cần phân tách quyền quản trị vault, giám sát truy cập, sao lưu và phục hồi; người quản trị vault không mặc nhiên được xóa log của chính hoạt động đó.

### 6.4. Thiết bị và kênh quản trị

Quản trị hệ thống nhạy cảm nên thực hiện từ thiết bị được quản lý và có trạng thái bảo mật phù hợp. Có thể dùng máy trạm quản trị riêng, môi trường truy cập đặc quyền hoặc thiết bị chuyên dụng tùy mức độ rủi ro.

Các nguyên tắc:

- Giữ hệ điều hành, trình duyệt, agent bảo vệ và công cụ quản trị được cập nhật.
- Áp dụng mã hóa thiết bị, khóa màn hình và kiểm soát thực thi.
- Tách môi trường quản trị khỏi hoạt động email hoặc duyệt web không cần thiết.
- Dùng VPN hoặc ZTNA theo chính sách, không xem kết nối mạng là bằng chứng đủ về quyền.
- Hạn chế sao chép clipboard, tải tệp và chuyển dữ liệu qua phiên quản trị nếu không cần.
- Giới hạn SSH, RDP, database console và Kubernetes API theo danh tính và phạm vi tài nguyên.
- Ghi nhận nguồn thiết bị, thời gian và đích của phiên truy cập.

Không mở rộng mạng quản trị thành mạng tin cậy tuyệt đối. Hệ thống đích cần xác minh danh tính và quyền độc lập với vị trí mạng của máy khách.

## 7. Phân tách nhiệm vụ và phê duyệt độc lập

**Separation of Duties (SoD)** phân chia các bước nhạy cảm cho nhiều vai trò để một cá nhân không thể tự thực hiện toàn bộ chuỗi hành động có rủi ro cao. **Dual control** yêu cầu hai người hoặc hai cơ chế độc lập cùng tham gia một thao tác cụ thể.

Ví dụ:

| Hoạt động | Phân tách đề xuất |
|---|---|
| Cấp quyền quản trị IAM | Người yêu cầu khác người phê duyệt; thay đổi được ghi log |
| Phát hành production | Người tạo release khác người phê duyệt phát hành |
| Thay đổi chính sách bảo mật | Chủ sở hữu hệ thống và người rà soát độc lập |
| Khôi phục backup nhạy cảm | Người vận hành và người xác nhận phạm vi khôi phục |
| Truy cập dữ liệu khách hàng theo hỗ trợ | Phê duyệt theo ticket, giới hạn dữ liệu và thời hạn |
| Thay đổi hệ thống log | Người quản trị nền tảng khác người giám sát hoặc kiểm toán log |

Không phải mọi thao tác đều cần hai người. Hãy chọn theo mức tác động, khả năng đảo ngược và khả năng lạm dụng. Với thao tác khẩn cấp, quy trình có thể cho phép thực hiện trước để khôi phục dịch vụ, nhưng phải có cảnh báo tức thời và rà soát độc lập sau đó.

Phê duyệt cần gắn với nội dung cụ thể: người thực hiện, tài nguyên, hành động, môi trường, thời gian và lý do. Một ticket chung chung hoặc một phê duyệt không giới hạn không tạo ra kiểm soát có ý nghĩa.

## 8. Tài khoản khẩn cấp (Break-glass)

Break-glass là cơ chế truy cập đặc biệt dùng khi luồng quản trị bình thường không khả dụng, chẳng hạn IdP bị gián đoạn hoặc hệ thống PAM gặp sự cố. Đây là ngoại lệ có rủi ro cao, vì vậy cần được thiết kế trước và kiểm tra định kỳ.

Một cơ chế break-glass nên có:

- Số lượng tài khoản tối thiểu và mục đích rõ ràng.
- Credential được lưu giữ an toàn, tách khỏi hệ thống có thể đang gặp sự cố.
- Quyền đủ để khôi phục dịch vụ nhưng không rộng hơn cần thiết.
- Quy trình xác minh người kích hoạt và lý do sử dụng.
- Cảnh báo tức thời tới nhóm an ninh và vận hành.
- Ghi nhận thời điểm, tài sản, hành động và kết quả.
- Xoay vòng credential ngay sau khi sử dụng.
- Rà soát độc lập và đóng các quyền hoặc phiên còn tồn tại.
- Diễn tập định kỳ để xác nhận cơ chế hoạt động.

Không để break-glass trở thành tài khoản quản trị tiện dụng dùng hàng ngày. Nếu nó được dùng thường xuyên, cần tìm nguyên nhân khiến quy trình cấp quyền bình thường không đáp ứng nhu cầu.

## 9. Bảo vệ API và tự động hóa quản trị

Không phải mọi thao tác quản trị đều đi qua console. Công cụ IaC, CLI, SDK, pipeline và service account thường gọi trực tiếp API quản lý. Những đường này cần nằm trong bản đồ quản trị.

Với mỗi workload hoặc automation identity, ghi nhận:

- Chủ sở hữu và mục đích nghiệp vụ.
- API và tài nguyên được phép truy cập.
- Hành động có thể thực hiện.
- Nguồn chạy và điều kiện kích hoạt.
- Cách cấp, lưu và xoay vòng credential.
- Thời hạn token và cách thu hồi.
- Log của yêu cầu và kết quả.
- Quy trình thay đổi mã hoặc cấu hình điều khiển automation.

Ưu tiên workload identity hoặc cơ chế liên kết danh tính thay cho secret tĩnh. Nếu buộc phải dùng secret, lưu trong secret manager, giới hạn quyền đọc, đặt thời hạn, xoay vòng và tránh ghi vào source code, log hoặc artifact.

Pipeline có quyền triển khai production cần được xem như một thành phần quản trị. Bảo vệ repository, quyền sửa workflow, runner, secret, approval rule, artifact registry và danh tính triển khai. Việc một pipeline chỉ chạy khi merge không làm giảm rủi ro nếu người có quyền merge cũng có thể thay đổi bước kiểm tra hoặc bỏ qua phê duyệt.

## 10. Ranh giới quản trị trên các nền tảng phổ biến

### 10.1. Cloud

Cloud control plane thường có quyền tác động rộng. Xác định ranh giới theo organization, management group, account, subscription, project và từng dịch vụ. Không giả định quyền ở một account tự động tương đương quyền ở account khác; cần kiểm tra federation, cross-account role và quyền quản trị tập trung.

Các điểm cần xem xét:

- Quyền tạo và gán role.
- Quyền thay đổi organization policy và guardrail.
- Quyền quản lý network, key, secret và logging.
- Quyền tạo access key hoặc thay đổi trust relationship.
- Quyền truy cập console và API từ thiết bị hoặc mạng nào.
- Khả năng tạo tài nguyên có quyền cao hơn hoặc xóa dấu vết.

Dùng account riêng cho quản trị tập trung nếu nền tảng hỗ trợ; bảo vệ quyền root hoặc owner bằng quy trình đặc biệt, MFA mạnh và giám sát độc lập. Không dùng tài khoản root cho công việc hàng ngày.

### 10.2. Kubernetes và nền tảng container

Kubernetes API là giao diện quản trị có thể thay đổi workload, RBAC, secret và chính sách mạng. Cần kiểm kê cluster-admin, quyền tạo role binding, quyền truy cập secret, quyền tạo privileged pod và quyền điều khiển node.

Kiểm tra cả đường gián tiếp: một người có thể không có cluster-admin nhưng có quyền tạo workload chạy với service account mạnh; hoặc có quyền sửa admission policy, image hoặc pipeline triển khai. Phân quyền theo namespace khi phù hợp, giới hạn quyền service account và giám sát thay đổi RBAC.

### 10.3. Máy chủ, mạng và cơ sở dữ liệu

SSH, RDP, hypervisor console, network controller và database administration là các đường quản trị riêng. Xác định máy nào có thể truy cập, tài khoản nào có quyền sudo hoặc quyền tương đương, cách ghi nhận lệnh và cách xử lý credential.

Với database, tách quyền quản trị nền tảng khỏi quyền truy cập dữ liệu nghiệp vụ khi có thể. Quyền tạo user hoặc thay đổi role có thể quan trọng ngang quyền đọc dữ liệu. Với mạng, quyền thay đổi route, DNS, firewall hoặc certificate có thể làm thay đổi đường truy cập của toàn bộ ứng dụng.

### 10.4. SaaS và nhà cung cấp bên ngoài

Admin console của email, HR, CRM, support, analytics và IdP có thể chứa dữ liệu nhạy cảm hoặc tích hợp với hệ thống nội bộ. Mỗi tenant cần có chủ sở hữu, nhóm quản trị, danh tính liên kết, quyền API và quy trình thu hồi tài khoản nhà cung cấp.

Đối với nhà cung cấp:

- Xác định người dùng, nhóm và service account được cấp quyền.
- Giới hạn tenant, dữ liệu, API scope và thời hạn truy cập.
- Yêu cầu xác thực mạnh và tài khoản cá nhân.
- Ghi nhận hành động của nhà cung cấp nếu nền tảng hỗ trợ.
- Xác định quy trình thông báo, xử lý sự cố và chấm dứt truy cập.
- Rà soát quyền khi hợp đồng, nhân sự hoặc phạm vi dịch vụ thay đổi.

Không xem điều khoản hợp đồng là biện pháp kỹ thuật. Cần kiểm tra các cơ chế quyền và log thực tế mà dịch vụ cung cấp.

## 11. Ghi log, giám sát và phát hiện lạm dụng

Hoạt động quản trị cần được ghi nhận đủ chi tiết để xác định ai làm gì, ở đâu, khi nào, với quyền nào và kết quả ra sao. Log quản trị là nguồn bằng chứng quan trọng cho phát hiện, ứng phó và kiểm toán.

Một sự kiện quản trị nên có các trường phù hợp:

| Trường | Mục đích |
|---|---|
| Principal | Người hoặc workload thực hiện hành động |
| Vai trò và nguồn quyền | Quyền nào được dùng và được cấp qua đâu |
| Thời gian | Thời điểm bắt đầu, kết thúc và múi giờ |
| Nguồn truy cập | Thiết bị, IP, phiên hoặc kênh quản trị |
| Tài nguyên | Account, tenant, cluster, máy chủ hoặc đối tượng bị tác động |
| Hành động | API, lệnh hoặc thay đổi cấu hình |
| Kết quả | Thành công, thất bại, bị từ chối hoặc một phần |
| Ngữ cảnh | Ticket, lý do, phê duyệt và thời hạn quyền nếu có |
| Tương quan | Session ID, request ID hoặc correlation ID |

Tập trung log về nơi mà người quản trị hệ thống đích không thể tự ý xóa hoặc sửa mà không để lại dấu vết. Phân tách quyền quản trị log và quyền quản trị tài sản được ghi log. Bảo vệ tính toàn vẹn, thời gian hệ thống, retention và khả năng truy xuất.

Các hành vi nên có cảnh báo phù hợp:

- Tạo hoặc nâng cấp tài khoản đặc quyền.
- Thay đổi MFA, federation, recovery method hoặc trust policy.
- Cấp quyền diện rộng hoặc tạo credential dài hạn.
- Đăng nhập quản trị từ thiết bị, vị trí hoặc thời điểm bất thường.
- Dùng break-glass hoặc truy cập ngoài quy trình JIT.
- Tắt log, alert, EDR hoặc chính sách bảo vệ.
- Thay đổi pipeline, runner, artifact hoặc approval rule.
- Truy cập, xuất hoặc khôi phục dữ liệu nhạy cảm.
- Thử truy cập thất bại lặp lại hoặc sử dụng token bị thu hồi.

Cảnh báo cần gắn với quy trình phản hồi: ai nhận, cách xác minh, khi nào khóa phiên, cách bảo toàn bằng chứng và cách khôi phục quyền hợp lệ. Quá nhiều cảnh báo không có người xử lý sẽ làm giảm hiệu quả giám sát.

## 12. Phân tích đường tấn công nhắm vào quyền quản trị

Đường tấn công quản trị thường bắt đầu từ một tài khoản có quyền thấp hoặc một thành phần phụ thuộc, sau đó tận dụng các mối quan hệ tin cậy để đạt quyền cao hơn.

Ví dụ:

1. Tác nhân chiếm tài khoản nhân viên thông qua phishing hoặc token bị lộ.
2. Tài khoản có thể truy cập portal hỗ trợ hoặc quy trình khôi phục MFA.
3. Tác nhân chiếm phiên hoặc lợi dụng quy trình đặt lại yếu tố xác thực.
4. Danh tính bị chiếm có quyền yêu cầu cấp role quản trị hoặc sửa pipeline.
5. Quy trình phê duyệt không độc lập hoặc quyền thường trực cho phép thay đổi.
6. Tác nhân truy cập cloud control plane hoặc phát hành workload có quyền cao.
7. Secret hoặc dữ liệu production bị truy cập; log có thể bị thay đổi nếu cùng quyền quản trị.

Mô hình hóa đường đi bằng các nút và cạnh:

- **Nút:** người dùng, thiết bị, IdP, PAM, console, API, pipeline, tài nguyên và hệ thống log.
- **Cạnh:** đăng nhập, cấp quyền, phê duyệt, gọi API, triển khai, đọc secret hoặc thay đổi cấu hình.
- **Điểm bắt đầu:** tài khoản, thiết bị, token, endpoint hoặc phụ thuộc có thể bị xâm nhập.
- **Mục tiêu:** quyền quản trị, dữ liệu nhạy cảm, khả năng triển khai hoặc khả năng tắt kiểm soát.

Đánh giá mỗi đường theo khả năng tiếp cận, số bước, quyền trung gian, mức tác động, khả năng phát hiện và kiểm soát đang ngăn cản nó. Xác minh từng cạnh bằng policy, cấu hình, audit log hoặc thử nghiệm có phạm vi. Không kết luận một đường tấn công khả thi chỉ dựa vào sơ đồ hoặc tên role.

### Cách cắt đường tấn công

- Bảo vệ danh tính bằng MFA chống phishing và quy trình khôi phục mạnh.
- Tách tài khoản thường và tài khoản quản trị.
- Dùng JIT để giảm thời gian tồn tại của quyền.
- Loại bỏ quyền thường trực và credential không còn cần.
- Yêu cầu phê duyệt độc lập cho thao tác có tác động cao.
- Tách quyền sửa pipeline khỏi quyền phê duyệt và triển khai.
- Giới hạn quyền service account và workload identity.
- Tách quyền quản trị hệ thống khỏi quyền xóa log.
- Giám sát thay đổi IAM, MFA, trust policy và cơ chế bảo vệ.
- Diễn tập break-glass và thu hồi phiên bị xâm nhập.

Ưu tiên biện pháp có thể chặn nhiều đường tấn công hoặc giảm phạm vi ảnh hưởng. Ví dụ, bảo vệ IdP và quy trình khôi phục danh tính có thể làm giảm rủi ro cho nhiều hệ thống cùng lúc.

## 13. Xác định phạm vi kiểm thử quản trị

Kiểm thử ranh giới quản trị cần được khoanh vùng rõ vì thao tác đặc quyền có thể ảnh hưởng nhiều hệ thống hoặc làm gián đoạn dịch vụ.

Một kế hoạch kiểm thử nên ghi:

| Nội dung | Cần xác định |
|---|---|
| Hệ thống mục tiêu | IdP, cloud account, console, cluster, pipeline hoặc SaaS tenant cụ thể |
| Danh tính thử nghiệm | Tài khoản thường, tài khoản quản trị giả lập, service account hoặc role được cấp |
| Quyền và hành động | Các thao tác được phép thử và các thao tác bị cấm |
| Môi trường | Development, test, staging hay production |
| Phương pháp | Rà soát cấu hình, kiểm tra phân quyền, mô phỏng session, xác minh audit log |
| Giới hạn | Thời gian, tốc độ, tài nguyên và điều kiện dừng |
| Dữ liệu | Dữ liệu thử nghiệm, dữ liệu nhạy cảm và quy tắc bảo toàn |
| Phê duyệt | Chủ sở hữu tài sản, đội vận hành và nhà cung cấp liên quan |
| Ứng phó | Đầu mối liên hệ, quy trình dừng khẩn cấp và bảo toàn bằng chứng |

Các trường hợp kiểm thử có giá trị:

- Người dùng thường có thể tự cấp hoặc nâng cấp quyền không?
- Quản trị viên có thể thực hiện hành động ngoài phạm vi vai trò không?
- Quyền JIT có tự hết hạn và bị thu hồi không?
- Tài khoản bị vô hiệu hóa có còn session hoặc token hợp lệ không?
- Thay đổi MFA hoặc recovery method có tạo cảnh báo không?
- Nhà cung cấp có thể truy cập ngoài tenant hoặc thời hạn được cấp không?
- Pipeline có thể bỏ qua phê duyệt hoặc thay đổi kiểm tra bảo mật không?
- Người quản trị tài sản có thể sửa hoặc xóa log về hành động của họ không?
- Break-glass có hoạt động và tạo cảnh báo theo thiết kế không?

Không thử xóa dữ liệu, thay đổi production, làm gián đoạn hệ thống hoặc truy cập tài sản bên thứ ba nếu chưa được ghi rõ trong phạm vi cho phép. Khi phát hiện khả năng vượt phạm vi, dừng ở mức cần thiết để bảo toàn bằng chứng và báo đầu mối phụ trách.

## 14. Theo dõi thay đổi của ranh giới quản trị

Ranh giới quản trị thay đổi khi tổ chức tuyển dụng hoặc điều chuyển nhân sự, thêm nhà cung cấp, tạo tài khoản cloud, triển khai công cụ mới hoặc thay đổi kiến trúc. Cần gắn việc cập nhật bản đồ với các quy trình thay đổi thực tế.

Các sự kiện cần rà soát:

- Nhân sự gia nhập, rời tổ chức hoặc thay đổi vai trò.
- Thêm hoặc xóa nhóm quản trị và tài khoản dịch vụ.
- Thay đổi role, policy, trust relationship hoặc quyền federation.
- Thêm console, API quản trị, bastion, VPN hoặc private endpoint.
- Tạo pipeline, runner, automation hoặc credential mới.
- Thay đổi cơ chế MFA, PAM, JIT hoặc break-glass.
- Thay đổi quyền của nhà cung cấp và tích hợp SaaS.
- Thay đổi nơi lưu log, retention hoặc quyền quản trị log.
- Thay đổi quy trình backup, restore, key management hoặc recovery.

Nguồn dữ liệu có thể gồm IdP, IAM, cloud audit log, PAM, endpoint management, CMDB, repository, CI/CD, ticketing, network inventory và hợp đồng nhà cung cấp. Đối chiếu trạng thái thực tế với danh mục đã phê duyệt để phát hiện tài khoản mồ côi, quyền dư thừa, credential tồn tại lâu hoặc tài sản không có chủ sở hữu.

Một số chỉ số hữu ích:

- Tỷ lệ tài khoản đặc quyền gắn với cá nhân và chủ sở hữu rõ ràng.
- Tỷ lệ quyền đặc quyền được cấp theo JIT.
- Số tài khoản hoặc credential không sử dụng nhưng vẫn còn hiệu lực.
- Thời gian từ khi nhân sự rời tổ chức đến khi quyền bị thu hồi.
- Số phiên quản trị không có ticket hoặc lý do hợp lệ.
- Số thay đổi IAM nhạy cảm không có phê duyệt độc lập.
- Tỷ lệ tài sản quản trị gửi log về nơi lưu trữ tập trung.
- Thời gian phát hiện và xử lý hành động quản trị bất thường.
- Số lần dùng break-glass và kết quả rà soát sau sử dụng.

Không dùng một chỉ số đơn lẻ để kết luận ranh giới đã an toàn. Ví dụ, tỷ lệ MFA cao không chứng minh quyền được cấp đúng phạm vi; tỷ lệ JIT cao cũng không có ý nghĩa nếu vai trò được cấp quá rộng.

## 15. Ví dụ: ranh giới quản trị cho một nền tảng cloud

Giả sử một tổ chức vận hành ứng dụng khách hàng trên cloud. Nhân viên đăng nhập qua IdP; quản trị viên dùng máy trạm được quản lý và PAM để yêu cầu quyền JIT; cloud control plane quản lý mạng và workload; pipeline phát hành image; hệ thống audit log chuyển sự kiện sang kho log bảo vệ riêng.

~~~mermaid
flowchart LR
    ADMIN[Quản trị viên] -->|Thiết bị được quản lý| DEVICE[Máy trạm quản trị]
    DEVICE -->|MFA chống phishing| IDP[IdP]
    IDP -->|Danh tính xác thực| PAM[PAM / JIT]
    PAM -->|Quyền có thời hạn| CLOUD[Cloud control plane]
    CLOUD --> IAM[IAM và policy]
    CLOUD --> NET[Mạng và hạ tầng]
    CLOUD --> APP[Workload production]
    DEV[Nhà phát triển] --> REPO[Repository]
    REPO --> CI[CI/CD]
    CI -->|Artifact đã xác minh| REG[Image registry]
    REG --> APP
    CLOUD -->|Audit events| LOG[Kho log bảo vệ riêng]
    PAM -->|Session và approval log| LOG
    IDP -->|Đăng nhập và MFA log| LOG
    SEC[Đội an ninh] -->|Giám sát và điều tra| LOG
~~~

Trong thiết kế này, mỗi lớp có trách nhiệm riêng:

1. IdP xác minh danh tính và yếu tố xác thực.
2. Máy trạm quản trị cung cấp môi trường truy cập được kiểm soát.
3. PAM/JIT cấp quyền theo tài nguyên, hành động và thời hạn.
4. Cloud control plane thực thi quyền đối với IAM, mạng và workload.
5. CI/CD có danh tính triển khai riêng và chỉ phát hành artifact đã được kiểm tra.
6. Audit log được chuyển tới kho log mà quản trị viên cloud thông thường không thể tự ý xóa.

Một đường tấn công có thể bắt đầu từ tài khoản nhà phát triển bị chiếm. Nếu tài khoản này có quyền sửa workflow và pipeline có thể dùng role triển khai, tác nhân có thể thay đổi artifact. Biện pháp giảm thiểu gồm bảo vệ nhánh và workflow, tách quyền phê duyệt, runner cô lập, danh tính triển khai ngắn hạn và xác minh chữ ký artifact.

Một đường khác có thể bắt đầu từ tài khoản quản trị bị chiếm. Nếu người đó có thể tự cấp role IAM rộng và xóa log, tác động sẽ rất lớn. Cần phê duyệt độc lập cho thay đổi quyền nhạy cảm, log được lưu ở vùng quản trị riêng và cảnh báo tức thời khi policy hoặc cơ chế giám sát bị thay đổi.

Sơ đồ cần được điều chỉnh theo nền tảng thật. Nếu IdP, PAM, cloud và CI/CD do các nhóm hoặc nhà cung cấp khác nhau vận hành, phải ghi rõ nơi chuyển giao trách nhiệm, cách xác minh danh tính và nguồn bằng chứng ở mỗi điểm.

## 16. Checklist rà soát ranh giới quản trị

- [ ] Xác định đầy đủ hệ thống và hành động có thể thay đổi trạng thái bảo mật hoặc vận hành.
- [ ] Kiểm kê console, API, CLI, pipeline, script, service account và tài khoản nhà cung cấp.
- [ ] Gắn chủ sở hữu cho từng tài sản quản trị và nhóm phê duyệt quyền.
- [ ] Phân loại tài khoản thường, tài khoản quản trị, workload identity và break-glass.
- [ ] Tách tài khoản sử dụng hàng ngày khỏi tài khoản đặc quyền.
- [ ] Bảo vệ tài khoản đặc quyền bằng xác thực mạnh và quy trình khôi phục an toàn.
- [ ] Áp dụng quyền tối thiểu theo tài nguyên, hành động và thời gian.
- [ ] Dùng JIT/PAM khi phù hợp và xác minh quyền được thu hồi.
- [ ] Kiểm soát thiết bị, kênh truy cập và phiên quản trị.
- [ ] Phân tách nhiệm vụ cho thay đổi có tác động cao.
- [ ] Bảo vệ pipeline, automation identity, secret và artifact.
- [ ] Có quy trình break-glass được cảnh báo, ghi nhận và diễn tập.
- [ ] Ghi log quản trị về kho lưu trữ có tính toàn vẹn và quyền độc lập.
- [ ] Có cảnh báo cho thay đổi IAM, MFA, trust policy, pipeline và logging.
- [ ] Xác định phạm vi kiểm thử và quyền kiểm thử của nhà cung cấp.
- [ ] Rà soát quyền khi nhân sự, tài sản hoặc nhà cung cấp thay đổi.
- [ ] Có quy trình thu hồi session, token và credential khi xảy ra sự cố.

## 17. Sai lầm thường gặp

**Coi mọi quản trị viên là một nhóm giống nhau.** Quản trị IdP, database, cloud, mạng và pipeline có phạm vi ảnh hưởng khác nhau. Phân tách vai trò và quyền theo tài sản.

**Dùng tài khoản quản trị cho công việc hàng ngày.** Điều này làm tăng cơ hội lộ credential và khiến hoạt động không liên quan có thể sử dụng quyền cao. Tách tài khoản thường và đặc quyền.

**Chỉ bảo vệ console mà bỏ qua API.** CLI, SDK, script và pipeline có thể thực hiện cùng thao tác quản trị. Áp dụng chính sách thống nhất cho mọi giao diện.

**Coi VPN hoặc mạng nội bộ là đủ tin cậy.** Vị trí mạng không chứng minh danh tính hoặc quyền. Hệ thống đích cần xác minh độc lập.

**Duy trì quyền thường trực để tiện vận hành.** Quyền không cần thiết vẫn có thể bị lạm dụng. Dùng JIT và rà soát định kỳ.

**Để một người tự yêu cầu, tự phê duyệt và tự thực hiện thay đổi nhạy cảm.** Tách nhiệm vụ và dùng phê duyệt độc lập theo mức tác động.

**Quên tài khoản dịch vụ và pipeline.** Danh tính máy có thể có quyền rộng và hoạt động liên tục. Cần chủ sở hữu, phạm vi quyền, thời hạn credential và log.

**Đặt break-glass nhưng không diễn tập.** Credential có thể hết hạn hoặc không hoạt động đúng lúc cần. Kiểm tra định kỳ và rà soát sau mỗi lần sử dụng.

**Để quản trị viên tài sản kiểm soát cả log của chính họ.** Điều này làm suy yếu bằng chứng. Tách quyền quản trị log và lưu log ở vùng độc lập.

**Không thu hồi phiên sau khi nhân sự rời tổ chức hoặc xảy ra sự cố.** Vô hiệu hóa tài khoản chưa chắc đã thu hồi mọi session, token và credential. Cần có quy trình thu hồi toàn bộ đường truy cập.

## 18. Đầu ra cần có

Một hoạt động xác định ranh giới quản trị nên tạo ra các đầu ra có thể dùng trong thiết kế, vận hành và kiểm thử:

1. **Tuyên bố ranh giới:** hệ thống, tổ chức, môi trường và hành động đặc quyền thuộc phạm vi.
2. **Danh mục tài sản quản trị:** console, API, control plane, pipeline, vault, thiết bị và công cụ vận hành.
3. **Danh mục danh tính:** người dùng, role, service account, nhà cung cấp và break-glass.
4. **Ma trận quyền:** vai trò, tài nguyên, hành động, điều kiện, thời hạn và người phê duyệt.
5. **Sơ đồ đường quản trị:** danh tính, thiết bị, xác thực, cấp quyền, kênh truy cập và tài sản đích.
6. **Quy trình đặc quyền:** MFA, JIT/PAM, SoD, phê duyệt và thu hồi.
7. **Kế hoạch khẩn cấp:** break-glass, recovery, cảnh báo và rà soát sau sử dụng.
8. **Kế hoạch giám sát:** nguồn log, nơi lưu, cảnh báo và đầu mối phản ứng.
9. **Phạm vi kiểm thử:** mục tiêu, danh tính thử nghiệm, hành động được phép và giới hạn.
10. **Quy trình quản lý thay đổi:** sự kiện kích hoạt rà soát, chủ sở hữu và bằng chứng xác minh.

Các đầu ra cần liên kết với nhau. Một hành động đặc quyền phải truy được tới tài khoản và vai trò có thể thực hiện nó; tài khoản phải gắn với chủ sở hữu và cách xác thực; quyền phải gắn với tài sản, thời hạn và phê duyệt; hoạt động phải có log độc lập. Nhờ vậy, khi một tài khoản, công cụ hoặc nhà cung cấp thay đổi, nhóm có thể xác định tác động tới toàn bộ đường quản trị.

Ranh giới quản trị là một phần sống của kiến trúc bảo mật. Cần rà soát nó khi thêm tài sản, thay đổi vai trò, cập nhật pipeline, thay đổi nhà cung cấp hoặc điều chỉnh quy trình khẩn cấp. Khi biết rõ ai có thể thay đổi điều gì, thông qua đường nào và bằng chứng nào được lưu lại, tổ chức có thể giảm quyền không cần thiết, giới hạn tác động khi tài khoản bị xâm nhập và kiểm thử các cơ chế quản trị một cách có kiểm soát.

