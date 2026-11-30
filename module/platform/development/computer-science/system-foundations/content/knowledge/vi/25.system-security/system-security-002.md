# Xác thực, phân quyền và ghi nhận truy cập

Một hệ thống cần biết **ai đang yêu cầu sử dụng tài nguyên**, **người đó được phép làm gì** và **điều gì đã xảy ra trong quá trình sử dụng**. Ba câu hỏi này tương ứng với xác thực (*authentication*), phân quyền (*authorization*) và ghi nhận/kiểm toán truy cập (*auditing* hoặc *accounting*). Chúng phối hợp để bảo vệ tài khoản, dữ liệu, thiết bị và dịch vụ trong một máy tính hoặc trong hệ thống phân tán.

Bài học thuộc chương **Bảo vệ hệ thống** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Các cơ chế này dựa trên tiến trình, luồng, bộ nhớ, hệ điều hành, mạng và lưu trữ: kernel kiểm tra quyền của tiến trình, dịch vụ xác minh danh tính, API áp dụng chính sách truy cập, còn hệ thống log ghi lại sự kiện để điều tra và vận hành. Hiểu chúng giúp thiết kế dịch vụ an toàn, giới hạn tác động của lỗi hoặc tài khoản bị chiếm và truy vết sự cố đáng tin cậy.

Sau bài này, bạn có thể:

- Phân biệt xác thực danh tính, phân quyền hành động và ghi nhận sự kiện.
- Mô tả principal, subject, resource, action, credential và policy.
- Giải thích mật khẩu, xác thực đa yếu tố, session và token ở mức hệ thống.
- So sánh RBAC, ABAC, ACL, DAC và MAC; áp dụng nguyên tắc đặc quyền tối thiểu.
- Mô tả cách hệ điều hành và ứng dụng kiểm tra quyền truy cập.
- Thiết kế bản ghi audit có ích cho điều tra nhưng hạn chế dữ liệu nhạy cảm.
- Lần theo một yêu cầu từ đăng nhập đến khi được cho phép hoặc từ chối và được ghi nhận.

## 1. Ba câu hỏi bảo vệ một tài nguyên

Hãy xét một nhân viên mở hồ sơ khách hàng trên một dịch vụ nội bộ. Hệ thống cần thực hiện ba việc:

1. **Xác thực:** kiểm tra người gửi yêu cầu có thực sự là tài khoản đã khai báo hay không, ví dụ xác minh mật khẩu và yếu tố thứ hai.
2. **Phân quyền:** kiểm tra tài khoản đó có được phép đọc hồ sơ cụ thể trong ngữ cảnh hiện tại hay không.
3. **Ghi nhận:** lưu sự kiện đăng nhập, quyết định cho phép/từ chối và thao tác quan trọng để có thể giám sát hoặc điều tra sau này.

Ba khái niệm có quan hệ nhưng không thay thế nhau:

| Khái niệm | Câu hỏi | Kết quả điển hình |
| --- | --- | --- |
| Xác thực (*authentication*) | Bạn là ai? Bằng chứng có hợp lệ không? | Danh tính đã xác minh hoặc đăng nhập thất bại |
| Phân quyền (*authorization*) | Danh tính này được làm gì với tài nguyên nào? | Allow, deny hoặc quyết định theo chính sách |
| Ghi nhận/kiểm toán (*auditing/accounting*) | Ai đã làm gì, khi nào, ở đâu và kết quả ra sao? | Bản ghi sự kiện có thể tra cứu và đối chiếu |

Một người dùng đã đăng nhập thành công **không mặc nhiên được quyền làm mọi việc**. Ngược lại, một quyết định cho phép hợp lệ vẫn cần được ghi nhận nếu thao tác thuộc nhóm quan trọng. Log cũng không tự ngăn một yêu cầu trái phép; nó hỗ trợ phát hiện, điều tra và chứng minh điều đã xảy ra.

### 1.1. Các thành phần trong mô hình truy cập

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Principal | Thực thể có danh tính trong hệ thống | Người dùng, dịch vụ, máy hoặc workload |
| Subject | Principal đang thực hiện một yêu cầu | Tiến trình chạy dưới tài khoản `app-user` |
| Credential | Bằng chứng được dùng để xác thực | Mật khẩu, khóa riêng, passkey, chứng thư |
| Resource / object | Tài nguyên cần bảo vệ | Tệp, bảng dữ liệu, API, thiết bị |
| Action / operation | Thao tác được yêu cầu | Đọc, ghi, xóa, phê duyệt, cấu hình |
| Policy | Quy tắc quyết định quyền | Chỉ quản lý nhóm mới được duyệt yêu cầu |
| Context | Thông tin môi trường ảnh hưởng quyết định | Thời gian, thiết bị, vị trí mạng, mức rủi ro |
| Audit event | Bản ghi về một sự kiện có ý nghĩa | Người dùng bị từ chối khi đọc tài liệu |

Trong mô hình đơn giản, một quyết định có thể viết:

```text
Decision = Policy(subject, action, resource, context)
```

Ví dụ: subject `employee-42` yêu cầu action `read` trên resource `customer-17`. Chính sách có thể cho phép nếu người dùng thuộc nhóm hỗ trợ khách hàng, hồ sơ thuộc phạm vi được giao và phiên làm việc còn hợp lệ. Kết quả không chỉ phụ thuộc tên tài khoản mà còn phụ thuộc tài nguyên và ngữ cảnh.

## 2. Xác thực: kiểm tra danh tính bằng chứng

Xác thực là quá trình kiểm tra một principal kiểm soát hoặc sở hữu một hay nhiều bằng chứng được gắn với danh tính. Hệ thống cần biết **bằng chứng nào được chấp nhận**, **cách xác minh** và **cách xử lý khi bằng chứng bị mất hoặc bị lộ**.

### 2.1. Các nhóm yếu tố xác thực

Các yếu tố thường được chia thành:

- **Thứ bạn biết:** mật khẩu, PIN hoặc câu bí mật.
- **Thứ bạn có:** thiết bị bảo mật, token phần cứng, điện thoại hoặc khóa riêng được giữ an toàn.
- **Thứ thuộc về bạn:** đặc điểm sinh trắc học như vân tay hoặc khuôn mặt.

Hai bước xác minh không tự động là xác thực đa yếu tố. Nếu cả hai bước đều là mật khẩu và câu hỏi bí mật, chúng vẫn thuộc cùng nhóm “thứ bạn biết”. **MFA (Multi-Factor Authentication)** yêu cầu kết hợp ít nhất hai nhóm yếu tố độc lập.

| Phương pháp | Yếu tố chính | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| Mật khẩu | Thứ bạn biết | Phổ biến, dễ triển khai | Dễ bị đoán, tái sử dụng, phishing hoặc rò rỉ |
| TOTP qua ứng dụng xác thực | Thứ bạn có (thiết bị sinh mã) | Không cần mạng di động tại thời điểm sinh mã | Mã có thời hạn ngắn nhưng vẫn có thể bị phishing/relay |
| SMS OTP | Quyền nhận tin nhắn/thiết bị | Dễ tiếp cận | Rủi ro SIM swap, chuyển tiếp và phụ thuộc nhà mạng |
| Khóa bảo mật FIDO2/WebAuthn | Thứ bạn có, thường kết hợp PIN/biometric cục bộ | Có khả năng chống phishing theo ràng buộc origin | Cần hỗ trợ nền tảng và quy trình khôi phục |
| Sinh trắc học | Thứ thuộc về bạn | Thuận tiện trên thiết bị cá nhân | Không phải bí mật có thể thay mới dễ dàng; thường cần yếu tố/thiết bị bảo vệ đi kèm |

Sinh trắc học thường được dùng để mở khóa một credential trên thiết bị, thay vì gửi mẫu vân tay/khuôn mặt thô tới mọi dịch vụ. Thiết kế tốt giảm việc tập trung dữ liệu sinh trắc học và cung cấp phương án khôi phục khi cảm biến không hoạt động.

### 2.2. Mật khẩu cần được lưu như thế nào?

Máy chủ không nên lưu mật khẩu người dùng dưới dạng văn bản thuần hoặc mã hóa có thể giải ngược để lấy lại mật khẩu. Thay vào đó, hệ thống lưu **password hash** được tạo bằng hàm băm chuyên dụng cho mật khẩu, có salt riêng cho từng bản ghi.

Một quy trình khái quát:

```text
Khi đăng ký/đổi mật khẩu:
  password + salt + cost parameters
      -> password hashing function
      -> lưu algorithm, parameters, salt, derived hash

Khi đăng nhập:
  password người dùng nhập
      + salt/parameters đã lưu
      -> tính lại hash
      -> so sánh an toàn với hash đã lưu
```

Các lựa chọn phổ biến gồm **Argon2id**, **scrypt**, **bcrypt** và **PBKDF2** khi được cấu hình phù hợp. Đây là các hàm có chủ đích tốn tài nguyên để làm việc đoán mật khẩu hàng loạt đắt hơn. Không dùng MD5, SHA-1 hoặc SHA-256 đơn thuần làm password hash: chúng quá nhanh đối với mục đích này. Salt không cần bí mật; nó giúp mỗi mật khẩu có đầu ra riêng và làm giảm hiệu quả của bảng tra cứu dựng sẵn.

Các tham số cost cần được điều chỉnh theo khả năng máy chủ và kiểm tra định kỳ. Hệ thống cũng cần giới hạn thử đăng nhập, phát hiện hành vi bất thường, hỗ trợ mật khẩu dài và tránh quy tắc thành phần quá cứng khiến người dùng chọn mật khẩu dễ đoán.

**Không ghi mật khẩu, mã OTP, khóa riêng, access token hoặc session cookie vào log.** Log lỗi đăng nhập chỉ nên ghi những thông tin cần thiết để giám sát, ví dụ tài khoản được thử, thời điểm, nguồn kết nối ở mức chính sách cho phép và mã kết quả.

### 2.3. MFA, passkey và chống phishing

MFA làm giảm nguy cơ một mật khẩu bị lộ dẫn đến chiếm tài khoản, nhưng không phải mọi MFA có sức chống phishing như nhau:

- Mã OTP nhập thủ công có thể bị trang giả mạo thu thập rồi chuyển tiếp trong thời gian còn hiệu lực.
- Thông báo push có thể bị lạm dụng bằng cách gửi liên tục để người dùng chấp thuận nhầm.
- FIDO2/WebAuthn gắn thông tin xác thực với origin của website; trình duyệt và authenticator không ký cho một origin giả mạo khác theo cùng cách. Đây là cơ chế chống phishing mạnh hơn OTP nhập tay.

Hệ thống nên cung cấp phương án khôi phục an toàn: mã dự phòng được lưu có kiểm soát, thiết bị dự phòng hoặc quy trình xác minh danh tính phù hợp. Quy trình khôi phục yếu có thể trở thành đường vòng bỏ qua MFA.

### 2.4. Đăng nhập, session và token

Sau khi xác thực thành công, dịch vụ thường tạo **session** hoặc cấp **token** để người dùng không phải gửi lại mật khẩu ở mọi yêu cầu.

- **Session:** trạng thái đăng nhập được quản lý phía máy chủ; trình duyệt thường giữ một session identifier trong cookie.
- **Access token:** credential có thời hạn và phạm vi quyền nhất định, được client gửi tới API.
- **Refresh token:** credential dùng để lấy access token mới; cần được bảo vệ chặt chẽ và có cơ chế thu hồi/rotation phù hợp.

Một cookie session an toàn cho ứng dụng web thường cân nhắc các thuộc tính `Secure`, `HttpOnly` và `SameSite`, thời hạn hợp lý, xoay session sau khi đăng nhập/nâng quyền và thu hồi khi đăng xuất hoặc có dấu hiệu bị chiếm. Token cần được giới hạn audience, scope, thời hạn và khả năng thu hồi theo thiết kế. Không nên lưu token dài hạn ở nơi dễ bị JavaScript hoặc ứng dụng khác đọc nếu có phương án an toàn hơn.

**Đăng nhập không phải quyết định quyền vĩnh viễn.** Quyền có thể thay đổi, tài khoản có thể bị khóa, session có thể hết hạn và một yêu cầu nhạy cảm có thể cần xác thực lại (*step-up authentication*).

### 2.5. Danh tính liên kết và đăng nhập một lần

Trong tổ chức, một hệ thống định danh có thể xác thực người dùng rồi cung cấp thông tin danh tính cho nhiều ứng dụng:

- **SAML 2.0** thường dùng assertion để hỗ trợ đăng nhập liên kết trong môi trường doanh nghiệp.
- **OpenID Connect (OIDC)** bổ sung lớp định danh trên OAuth 2.0, dùng ID token để truyền thông tin xác thực người dùng tới client.
- **OAuth 2.0** chủ yếu là framework ủy quyền cho client truy cập tài nguyên; bản thân OAuth 2.0 không phải giao thức đăng nhập người dùng.

Ứng dụng nhận assertion/token cần xác minh chữ ký, issuer, audience, thời hạn và các điều kiện giao thức. Chỉ giải mã một JWT không có nghĩa token hợp lệ; việc xác minh phải kiểm tra chữ ký và claim theo cấu hình tin cậy. Ứng dụng cũng cần ánh xạ danh tính bên ngoài sang tài khoản/role nội bộ có kiểm soát.

## 3. Phân quyền: quyết định ai được làm gì

Sau xác thực, hệ thống cần quyết định một subject có thể thực hiện action nào trên resource nào. **Phân quyền** là kiểm tra chính sách tại thời điểm yêu cầu, dựa trên danh tính đã xác minh và các thuộc tính liên quan.

### 3.1. Nguyên tắc đặc quyền tối thiểu

**Least privilege** yêu cầu mỗi người dùng, tiến trình và dịch vụ chỉ có quyền cần thiết để hoàn thành nhiệm vụ trong khoảng thời gian cần thiết.

Ví dụ:

- Dịch vụ báo cáo chỉ cần quyền đọc bảng dữ liệu đã tổng hợp; không cần quyền quản trị cơ sở dữ liệu.
- Tiến trình web không cần chạy dưới tài khoản root nếu chỉ phục vụ HTTP.
- Nhân viên hỗ trợ có thể xem hồ sơ được giao nhưng không tự phê duyệt hoàn tiền vượt hạn mức.
- Một tác vụ triển khai chỉ cần quyền cập nhật dịch vụ được giao trong cửa sổ triển khai.

Nguyên tắc liên quan:

- **Default deny:** mặc định từ chối nếu không có quy tắc cho phép rõ ràng.
- **Need to know:** chỉ cấp quyền xem dữ liệu cần cho nhiệm vụ.
- **Separation of duties:** tách các bước nhạy cảm giữa nhiều vai trò để giảm nguy cơ một người tự thực hiện toàn bộ quy trình.
- **Just-in-time access:** cấp quyền nâng cao trong thời gian ngắn khi có lý do và phê duyệt phù hợp.
- **Periodic review:** rà soát và thu hồi quyền không còn cần thiết.

Đặc quyền tối thiểu giảm phạm vi thiệt hại khi tài khoản bị chiếm hoặc phần mềm có lỗ hổng. Nó cũng giảm lỗi vận hành do một tiến trình có quá nhiều quyền.

### 3.2. RBAC: phân quyền theo vai trò

**Role-Based Access Control (RBAC)** gán quyền cho vai trò, sau đó gán người dùng hoặc workload vào vai trò. Người dùng nhận quyền thông qua vai trò thay vì phải gán từng quyền trực tiếp.

Ví dụ:

| Vai trò | Quyền |
| --- | --- |
| `viewer` | Đọc báo cáo |
| `analyst` | Đọc dữ liệu phân tích, tạo báo cáo |
| `approver` | Phê duyệt yêu cầu trong hạn mức |
| `admin` | Quản lý cấu hình và tài khoản theo phạm vi quản trị |

Một người có thể mang nhiều vai trò nếu tổ chức cho phép. RBAC dễ quản lý khi tổ chức có nhiệm vụ tương đối ổn định, nhưng có thể sinh quá nhiều vai trò nếu mọi khác biệt nhỏ đều được mã hóa thành một role riêng (*role explosion*).

### 3.3. ABAC: phân quyền theo thuộc tính

**Attribute-Based Access Control (ABAC)** quyết định dựa trên thuộc tính của subject, resource, action và environment/context.

Ví dụ chính sách:

```text
ALLOW read customer_record
IF subject.department == resource.owner_department
AND subject.account_status == "active"
AND context.device_trust == "managed"
```

ABAC diễn đạt được các điều kiện theo dữ liệu và ngữ cảnh linh hoạt hơn RBAC. Đổi lại, policy có thể phức tạp, khó kiểm tra hết mọi tổ hợp và phụ thuộc chất lượng thuộc tính. Cần có nguồn dữ liệu đáng tin cậy, quy tắc ưu tiên khi các policy xung đột và log giải thích quyết định.

RBAC và ABAC có thể kết hợp: role xác định nhóm quyền cơ bản, thuộc tính giới hạn tài nguyên và điều kiện cụ thể.

### 3.4. DAC, MAC, ACL và capability

Một số mô hình khác thường gặp:

| Mô hình/cơ chế | Cách quyết định | Ví dụ |
| --- | --- | --- |
| DAC (Discretionary Access Control) | Chủ sở hữu tài nguyên có thể cấp quyền theo quy tắc hệ thống | Owner cấp quyền đọc tệp cho group |
| MAC (Mandatory Access Control) | Chính sách trung tâm và nhãn bảo mật chi phối quyền; người dùng không tùy ý nới lỏng | Nhãn phân loại dữ liệu và clearance |
| ACL (Access Control List) | Danh sách principal/group và quyền gắn với tài nguyên | ACL của tệp hoặc bucket |
| Capability | Quyền được biểu diễn bằng một tham chiếu/token có khả năng truy cập đối tượng | File descriptor đã mở hoặc capability trong hệ thống |

ACL là cách biểu diễn/quản lý quyền gắn với đối tượng; DAC/MAC mô tả mô hình kiểm soát rộng hơn. Một file descriptor trên Unix có thể được xem như một capability hạn chế: tiến trình được trao một handle tới đối tượng đã mở, với các quyền mà kernel đã kiểm tra lúc mở và các ràng buộc tiếp theo.

### 3.5. Quyết định allow/deny và thứ tự đánh giá

Một bộ kiểm tra quyền cần xác định:

1. Danh tính subject đã xác minh có còn hiệu lực không?
2. Resource được yêu cầu là đối tượng nào và thuộc tenant/phạm vi nào?
3. Action được yêu cầu là gì?
4. Policy nào áp dụng? Có điều kiện về role, thuộc tính, thời gian hoặc thiết bị không?
5. Có quy tắc từ chối, hạn chế hoặc yêu cầu phê duyệt nào ưu tiên hơn không?
6. Kết quả được thực thi ở đâu và có được ghi nhận không?

Một mô hình đơn giản:

```text
if identity_is_valid(subject)
   and resource_is_in_scope(subject, resource)
   and policy_allows(subject, action, resource, context):
       ALLOW
else:
       DENY
```

Trong hệ thống thật, chính sách có thể có deny override, explicit deny, kế thừa quyền, điều kiện ràng buộc và quyết định từ nhiều dịch vụ. Cần định nghĩa rõ quy tắc xung đột thay vì để kết quả phụ thuộc thứ tự xử lý ngẫu nhiên.

## 4. Quyền truy cập ở cấp hệ điều hành

Hệ điều hành cung cấp cơ chế thực thi quyền cho tiến trình. Trong Unix/Linux, tiến trình có user ID (UID), group ID (GID), effective IDs và các capability; file system lưu mode bits và có thể có ACL. Kernel kiểm tra các thuộc tính này khi tiến trình thực hiện thao tác.

### 4.1. Owner, group và permission bits

Quyền cơ bản của một tệp Unix/Linux thường có ba nhóm:

- **Owner:** người sở hữu tệp.
- **Group:** nhóm sở hữu tệp.
- **Others:** các người dùng còn lại.

Mỗi nhóm có quyền đọc (`r`), ghi (`w`) và thực thi (`x`). Ví dụ:

```text
-rwxr-x--- 1 alice developers 4096 report.sh
```

Diễn giải:

| Nhóm | Quyền | Ý nghĩa với file thông thường |
| --- | --- | --- |
| Owner (`alice`) | `rwx` | Đọc, ghi, thực thi |
| Group (`developers`) | `r-x` | Đọc và thực thi |
| Others | `---` | Không có quyền |

Với thư mục, `x` có nghĩa là quyền *search/traverse* (đi qua/tra cứu tên bên trong), `r` cho phép liệt kê tên mục khi kết hợp với quyền phù hợp, còn `w` cho phép thay đổi mục trong thư mục khi có `x`. Vì vậy, quyền thư mục không hoàn toàn giống quyền file.

### 4.2. UID, GID và quyền hiệu lực của tiến trình

Khi tiến trình truy cập tệp, kernel dùng credentials của tiến trình (như real/effective UID, group list và capability) cùng quyền của đối tượng để ra quyết định. Chương trình có thể chạy với UID hiệu lực khác UID thực trong một số trường hợp được cấu hình đặc biệt; đây là lý do cần kiểm soát chặt chương trình setuid và quyền nâng cao.

`root` có quyền rộng trong mô hình Unix truyền thống, nhưng Linux chia một số quyền quản trị thành **capabilities** để có thể cấp một tập quyền hẹp hơn. Ví dụ, một tiến trình có thể cần quyền bind vào cổng đặc quyền hoặc quản lý một namespace mà không cần toàn bộ quyền root. Capabilities cần được cấp tối thiểu và đánh giá cùng các cơ chế sandbox khác.

### 4.3. Ví dụ quan sát quyền trên Linux

Các lệnh sau chỉ đọc thông tin hiện có:

```bash
# Danh tính và nhóm của shell hiện tại
id

# Quyền, owner và group của tệp
ls -l /etc/hosts

# ACL mở rộng nếu công cụ và filesystem hỗ trợ
getfacl /etc/hosts

# Thông tin capability của tiến trình hiện tại (nếu procfs cung cấp)
grep '^Cap' /proc/self/status
```

`ls -l` chỉ hiển thị mode bits cơ bản; ACL mở rộng có thể bổ sung quyền cho người dùng/nhóm cụ thể. Nếu ACL có mặt, một dấu `+` thường xuất hiện sau chuỗi quyền trong nhiều cách hiển thị. Cần xem ACL thực tế để hiểu kết quả truy cập.

### 4.4. Kiểm tra quyền không chỉ diễn ra khi đăng nhập

Kernel kiểm tra quyền tại thao tác cần bảo vệ, ví dụ mở tệp, ghi socket, thay đổi thuộc tính hoặc gọi một syscall quản trị. Ứng dụng cũng phải kiểm tra quyền ở lớp nghiệp vụ: người dùng có thể mở được kết nối tới API nhưng vẫn không được sửa một hồ sơ cụ thể.

Không nên chỉ ẩn nút giao diện để bảo vệ thao tác. Client có thể bị sửa đổi hoặc gọi API trực tiếp. **Server phải kiểm tra quyền trên mỗi yêu cầu nhạy cảm**, và cần kiểm tra quyền ở phạm vi đối tượng (object-level authorization) để tránh lỗi truy cập dữ liệu của người khác.

## 5. Xác thực và phân quyền trong ứng dụng mạng

Một dịch vụ web thường xử lý yêu cầu qua nhiều bước:

1. Client gửi credential hoặc token qua kênh bảo vệ như TLS.
2. Thành phần xác thực kiểm tra credential, chữ ký token, thời hạn và issuer/audience theo loại cơ chế.
3. Dịch vụ tạo principal/context đã xác minh cho yêu cầu.
4. Middleware hoặc lớp nghiệp vụ kiểm tra quyền đối với action và resource cụ thể.
5. Dịch vụ thực hiện thao tác nếu được phép; nếu không, trả lỗi phù hợp.
6. Hệ thống ghi nhận sự kiện bảo mật và kết quả theo chính sách audit.

Ví dụ, token có claim `role=analyst` không có nghĩa người dùng được đọc mọi bảng trong mọi tenant. API cần kiểm tra tenant, quyền trên resource và điều kiện dữ liệu. Nếu client gửi một ID hồ sơ khác, server phải xác minh người dùng có quyền trên chính hồ sơ đó.

### 5.1. Authentication và authorization phải được kiểm tra riêng

Một luồng API khái quát:

```text
Request + credential/token
          |
          v
Xác minh danh tính và hiệu lực credential
          |
       thất bại -----------------> 401 Unauthorized
          |
        thành công
          v
Kiểm tra action + resource + policy
          |
       bị từ chối ---------------> 403 Forbidden
          |
        được phép
          v
Thực thi thao tác và ghi audit event
```

Trong HTTP, `401` thường báo thiếu hoặc không có credential xác thực hợp lệ (kèm cơ chế challenge thích hợp); `403` thường báo máy chủ hiểu yêu cầu nhưng từ chối thực hiện do quyền. Một ứng dụng có thể cố tình dùng phản hồi khác để tránh tiết lộ tài nguyên có tồn tại hay không. Quyết định mã phản hồi cần cân bằng khả năng sử dụng và chống dò tìm thông tin.

### 5.2. Tránh lỗi confused deputy và kiểm tra phạm vi đối tượng

**Confused deputy** xảy ra khi một thành phần có quyền cao bị người gọi lợi dụng để thực hiện thao tác mà người gọi không được phép. Ví dụ, dịch vụ có quyền đọc mọi tệp nhưng nhận đường dẫn tùy ý từ người dùng rồi trả nội dung mà không kiểm tra phạm vi. Tương tự, API có thể dùng quyền service account rộng để truy vấn hồ sơ chỉ dựa trên ID do client gửi.

Biện pháp thiết kế:

- Gắn danh tính người gọi và phạm vi ủy quyền vào context của yêu cầu.
- Kiểm tra quyền trên đúng đối tượng và tenant ở phía server.
- Không tin ID, role hoặc owner do client tự khai báo.
- Tách service account theo nhiệm vụ và giới hạn quyền của chúng.
- Truyền ngữ cảnh ủy quyền rõ ràng giữa các dịch vụ; không để một token nội bộ rộng thay thế quyền của người dùng cuối.

## 6. Ghi nhận truy cập và audit trail

**Ghi log** thu thập sự kiện phục vụ vận hành, gỡ lỗi và giám sát. **Audit trail** tập trung vào những hành động quan trọng liên quan danh tính, quyền, dữ liệu và thay đổi cấu hình, với khả năng truy vết và bảo vệ tính toàn vẹn tốt hơn. Hai loại có thể dùng chung hạ tầng nhưng mục tiêu, chính sách lưu trữ và yêu cầu kiểm soát khác nhau.

Một hệ thống có thể ghi nhận:

- Đăng nhập thành công/thất bại, đăng xuất, khóa hoặc khôi phục tài khoản.
- Thay đổi mật khẩu, MFA, credential hoặc thông tin xác thực.
- Cấp, sửa, thu hồi role và quyền.
- Truy cập dữ liệu nhạy cảm, tải xuống hoặc xuất dữ liệu.
- Thay đổi cấu hình, policy, firewall hoặc khóa mã hóa.
- Thao tác quản trị, phê duyệt, xóa dữ liệu hoặc hành động bị từ chối.

Không phải mọi lần đọc một tài nguyên đều cần audit ở cùng mức chi tiết. Cần xác định mục tiêu kiểm soát, mức rủi ro, khối lượng sự kiện và nghĩa vụ lưu trữ để tránh tạo log quá nhiều hoặc thu thập dữ liệu không cần thiết.

### 6.1. Một audit event cần có gì?

Một bản ghi hữu ích thường chứa:

| Trường | Mục đích |
| --- | --- |
| `event_id` | Định danh duy nhất để tra cứu và chống xử lý trùng |
| `timestamp` | Thời điểm xảy ra, kèm múi giờ/định dạng thống nhất |
| `actor` | Principal thực hiện hành động |
| `subject` / `target` | Người hoặc tài nguyên bị tác động nếu khác actor |
| `action` | Hành động cụ thể, ví dụ `document.read` |
| `resource` | Loại và định danh tài nguyên trong phạm vi phù hợp |
| `decision` | Allow/deny hoặc trạng thái thực thi |
| `reason_code` | Mã lý do chuẩn hóa, không chứa bí mật |
| `source` | Dịch vụ, host, client hoặc nguồn yêu cầu |
| `request_id` | Liên kết log giữa các thành phần của một yêu cầu |
| `auth_context` | Cơ chế xác thực hoặc mức assurance cần thiết |

Ví dụ một sự kiện từ chối:

```json
{
  "event_id": "evt-8f31",
  "timestamp": "2026-11-29T10:15:30.412Z",
  "actor": {
    "type": "user",
    "id": "user-42"
  },
  "action": "customer_record.export",
  "resource": {
    "type": "customer_record",
    "id": "record-17"
  },
  "decision": "deny",
  "reason_code": "MISSING_EXPORT_PERMISSION",
  "source": {
    "service": "customer-api"
  },
  "request_id": "req-a7d2"
}
```

Đây là dữ liệu minh họa. Trong hệ thống thật, định danh resource có thể được băm, thay thế hoặc giảm chi tiết nếu tên/ID trực tiếp có thể tiết lộ dữ liệu nhạy cảm.

### 6.2. Ghi nhận cả thành công và thất bại

Chỉ ghi các thao tác thành công sẽ bỏ sót tín hiệu tấn công như đoán mật khẩu, dò quyền hoặc truy cập dữ liệu trái phép. Chỉ ghi thất bại cũng không giúp điều tra các thay đổi hợp lệ nhưng đáng chú ý.

Tùy mức rủi ro, nên ghi:

- Quyết định allow/deny với action và resource ở mức cần thiết.
- Thay đổi trạng thái tài khoản, credential, role, policy.
- Thao tác quản trị và phê duyệt nhạy cảm.
- Lỗi xác minh token/chữ ký hoặc session hết hạn bằng reason code, tránh log token.
- Các lần export, download hoặc truy cập khối lượng lớn theo ngưỡng giám sát.

Log ứng dụng, log hệ điều hành, log identity provider, log database và log mạng có thể bổ sung nhau. `request_id`, `trace_id` hoặc một correlation identifier giúp nối sự kiện qua nhiều dịch vụ, nhưng không nên dùng chúng làm bằng chứng danh tính.

### 6.3. Thời gian và thứ tự sự kiện

Các máy trong hệ phân tán có thể lệch đồng hồ. Dùng timestamp chuẩn hóa theo UTC và đồng bộ thời gian bằng cơ chế được quản lý (ví dụ NTP) giúp đối chiếu sự kiện giữa máy. Khi cần thứ tự chính xác trong một tiến trình, có thể bổ sung sequence number hoặc monotonic time vì đồng hồ hệ thống có thể được điều chỉnh.

Timestamp đơn lẻ không luôn chứng minh thứ tự nhân quả giữa các máy. Với thao tác qua nhiều dịch vụ, correlation ID, span/trace và quan hệ sự kiện (request/response) giúp tái dựng luồng tốt hơn.

### 6.4. Bảo vệ tính toàn vẹn và tính sẵn sàng của log

Nếu kẻ tấn công có thể xóa hoặc sửa log sau khi chiếm máy, log không còn là nguồn bằng chứng đáng tin cậy. Một số biện pháp:

- Gửi log tới hệ thống tập trung qua kênh bảo vệ, tách khỏi quyền quản trị của ứng dụng ghi log.
- Dùng quyền ghi một chiều hoặc mô hình append-only khi phù hợp; hạn chế ai có thể xóa, sửa hoặc đổi chính sách lưu trữ.
- Bảo vệ kho log bằng mã hóa, kiểm soát truy cập, sao lưu và giám sát thao tác quản trị.
- Với yêu cầu cao, dùng lưu trữ bất biến/WORM, chữ ký hoặc chuỗi hash để phát hiện sửa đổi; cần quản lý khóa và quy trình xác minh.
- Theo dõi mất log, độ trễ chuyển log, dung lượng, lỗi agent và thay đổi cấu hình pipeline.

Hash chain có thể giúp phát hiện việc sửa/xóa bản ghi nếu thiết kế và khóa được bảo vệ đúng, nhưng không tự bảo vệ log nếu kẻ tấn công kiểm soát cả nguồn, khóa ký và hệ thống lưu trữ. Cần phân tách quyền và sao chép sự kiện ra miền quản trị độc lập.

### 6.5. Bảo vệ quyền riêng tư và dữ liệu nhạy cảm

Audit cần đủ chi tiết để điều tra nhưng không nên trở thành kho dữ liệu nhạy cảm thứ hai. Tránh ghi:

- Mật khẩu, mã OTP, private key, access/refresh token, session cookie.
- Nội dung đầy đủ của hồ sơ, tài liệu hoặc thông điệp nếu chỉ cần ghi loại thao tác và ID tham chiếu.
- Dữ liệu cá nhân vượt quá mục tiêu kiểm soát.
- Thông tin bí mật trong query string, exception hoặc header tùy tiện.

Nên có chính sách phân loại log, quyền đọc log, thời hạn lưu, xóa/ẩn danh theo yêu cầu pháp lý và mục đích sử dụng. Log cũng có thể chứa dữ liệu do người dùng kiểm soát; cần chuẩn hóa hoặc escape ký tự để tránh log injection và giả mạo dòng sự kiện.

## 7. Luồng hoàn chỉnh: từ đăng nhập đến ghi audit

Xét một người dùng truy cập API để xem báo cáo:

1. Người dùng gửi thông tin đăng nhập qua TLS.
2. Identity service kiểm tra mật khẩu bằng password hash và xác minh yếu tố MFA.
3. Dịch vụ tạo session hoặc cấp token với subject, thời hạn và scope phù hợp.
4. Client gửi yêu cầu `report.read` kèm session/token.
5. API xác minh session/token, kiểm tra trạng thái tài khoản và tạo security context.
6. Policy engine kiểm tra role/attribute, phạm vi tenant và quyền trên báo cáo cụ thể.
7. Nếu được phép, API truy xuất dữ liệu; nếu bị từ chối, API không trả nội dung.
8. Hệ thống ghi audit event chứa actor, action, resource, decision, timestamp và request ID.
9. Log được chuyển tới nơi tập trung để giám sát, cảnh báo và lưu trữ theo chính sách.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant I as Identity service
    participant A as API
    participant P as Policy engine
    participant D as Database
    participant L as Audit pipeline
    U->>I: Credential + MFA
    I->>I: Xác minh danh tính
    I-->>U: Session / token
    U->>A: report.read + session/token
    A->>A: Xác minh session/token
    A->>P: Subject + action + resource + context
    P-->>A: Allow / deny
    alt Allow
        A->>D: Đọc báo cáo trong phạm vi quyền
        D-->>A: Dữ liệu được phép
        A-->>U: Kết quả
    else Deny
        A-->>U: Từ chối
    end
    A->>L: Audit event + decision
```

Trong triển khai thực tế, sự kiện xác thực có thể được ghi bởi identity service, quyết định phân quyền bởi API/policy engine và thao tác dữ liệu bởi dịch vụ dữ liệu. Chúng cần chung correlation ID hoặc thông tin liên kết để điều tra, nhưng mỗi thành phần chỉ nên ghi những dữ liệu mà nó biết và được phép lưu.

## 8. Ví dụ thực hành: kiểm tra quyền trên tệp

Giả sử một tiến trình chạy dưới tài khoản `reporter` cần đọc `/srv/reports/monthly.csv`. Kernel đánh giá credentials của tiến trình và quyền trên từng thành phần đường dẫn, gồm quyền traverse của thư mục và quyền đọc tệp. Một ví dụ quyền:

```text
drwxr-x--- root report-team /srv/reports
-rw-r----- root report-team monthly.csv
```

Tài khoản `reporter` chỉ đọc được nếu thuộc nhóm `report-team` (hoặc có ACL/capability/cơ chế khác cho phép) và có quyền traverse trên các thư mục cha. Nếu chỉ có quyền đọc tệp nhưng không có quyền `x` trên thư mục, tiến trình vẫn không thể đi tới tệp theo đường dẫn.

Có thể quan sát thông tin bằng:

```bash
id reporter
namei -l /srv/reports/monthly.csv
ls -l /srv/reports/monthly.csv
getfacl /srv/reports/monthly.csv
```

Các lệnh trên chỉ đọc thông tin. Kết quả thực tế còn phụ thuộc namespace, mount options, ACL, SELinux/AppArmor, capabilities và chính sách của hệ thống. Quyền Unix truyền thống không phải lớp kiểm soát duy nhất trên Linux.

### 8.1. Mandatory Access Control: SELinux và AppArmor

Các hệ thống Linux có thể bổ sung MAC bằng module bảo mật:

- **SELinux** áp dụng nhãn và policy để kiểm soát tương tác giữa process domain và object type.
- **AppArmor** dùng profile gắn với chương trình để giới hạn đường dẫn, capability và các thao tác được phép.

Một tệp có mode bits cho phép đọc vẫn có thể bị SELinux/AppArmor từ chối. Khi điều tra, cần xem log audit hoặc log bảo mật của hệ thống để xác định lớp policy nào đưa ra quyết định.

## 9. Rủi ro thường gặp và biện pháp giảm thiểu

| Rủi ro | Điều gì có thể xảy ra? | Kiểm soát phù hợp |
| --- | --- | --- |
| Credential stuffing | Kẻ tấn công thử mật khẩu rò rỉ từ dịch vụ khác | MFA, phát hiện đăng nhập bất thường, giới hạn tốc độ, mật khẩu không tái sử dụng |
| Phishing | Người dùng nhập credential vào trang giả | Passkey/WebAuthn, đào tạo, kiểm tra domain và quy trình báo cáo |
| Session theft | Cookie/token bị lấy cắp và tái sử dụng | TLS, cookie flags, thời hạn ngắn hợp lý, rotation, thu hồi và phát hiện bất thường |
| Privilege creep | Người dùng giữ quyền cũ sau khi đổi nhiệm vụ | Rà soát định kỳ, quy trình joiner/mover/leaver, JIT access |
| Broken object-level authorization | Người dùng đổi ID để đọc/sửa tài nguyên của người khác | Kiểm tra quyền ở server trên từng resource và tenant |
| Service account quá rộng | Một dịch vụ bị xâm nhập có thể truy cập nhiều hệ thống | Danh tính riêng theo workload, scope hẹp, secret rotation |
| Audit log bị sửa/xóa | Mất bằng chứng và khó phát hiện xâm nhập | Log tập trung, quyền tách biệt, immutable storage và giám sát pipeline |
| Log chứa bí mật | Token/password bị lộ qua hệ thống log | Redaction, schema allowlist, kiểm tra log và giới hạn người đọc |
| Quy trình khôi phục yếu | Kẻ tấn công bỏ qua MFA qua kênh recovery | Xác minh mạnh, thông báo thay đổi, thu hồi session và audit |

### 9.1. Kiểm soát không chỉ nằm ở mật khẩu

An toàn tài khoản là một vòng đời:

1. **Cấp danh tính:** xác minh người hoặc workload, cấp định danh duy nhất.
2. **Cấp credential:** tạo và đăng ký credential theo quy trình an toàn.
3. **Xác thực:** kiểm tra credential, MFA và rủi ro phiên.
4. **Cấp quyền:** gán role/attribute cần thiết và phê duyệt quyền nhạy cảm.
5. **Giám sát:** ghi nhận sự kiện, phát hiện hành vi bất thường.
6. **Thay đổi/thu hồi:** cập nhật quyền khi đổi vai trò, thu hồi credential/session khi có sự cố hoặc nghỉ việc.

Nếu một tài khoản nhân viên đã nghỉ việc nhưng token còn hiệu lực dài ngày, việc vô hiệu hóa mật khẩu có thể chưa đủ. Hệ thống cần cơ chế thu hồi session/token, kiểm soát refresh token và đồng bộ trạng thái tài khoản giữa các dịch vụ.

## 10. Thiết kế chính sách và quy trình audit có thể vận hành

Khi xây dựng hệ thống xác thực, phân quyền và audit, có thể đi theo các bước:

1. **Liệt kê tài nguyên và mức nhạy cảm:** dữ liệu cá nhân, bí mật kinh doanh, cấu hình, tài khoản quản trị, thiết bị.
2. **Xác định principal:** người dùng, nhóm, dịch vụ, workload, máy và danh tính bên ngoài.
3. **Liệt kê action:** read, create, update, delete, export, approve, administer.
4. **Chọn mô hình quyền:** RBAC cho vai trò ổn định; ABAC khi cần thuộc tính/ngữ cảnh; ACL hoặc capability cho quyền gắn với đối tượng.
5. **Đặt mặc định từ chối và quyền tối thiểu:** định nghĩa rõ trường hợp allow, deny và xử lý xung đột.
6. **Chọn assurance xác thực:** yêu cầu MFA/passkey hoặc xác thực lại cho thao tác nhạy cảm.
7. **Xác định sự kiện audit:** những lần đăng nhập, thay đổi quyền, truy cập dữ liệu và thao tác quản trị cần ghi.
8. **Bảo vệ log:** tập trung, phân quyền, đồng bộ thời gian, giữ tính toàn vẹn và thời hạn lưu phù hợp.
9. **Kiểm thử và rà soát:** thử cả trường hợp được phép và bị từ chối, kiểm tra quyền theo object/tenant, đánh giá log có đủ để tái dựng sự kiện.

Một chính sách tốt phải trả lời được: ai có quyền, trên loại tài nguyên nào, thực hiện thao tác gì, trong điều kiện nào, ai phê duyệt và làm thế nào thu hồi. Nếu không giải thích được quyết định allow/deny, chính sách sẽ khó vận hành và khó kiểm toán.

## 11. Những nhầm lẫn phổ biến

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Đăng nhập thành công nghĩa là có quyền truy cập mọi dữ liệu.” | Xác thực xác minh danh tính; phân quyền vẫn phải kiểm tra theo action và resource. |
| “Hai bước đăng nhập luôn là MFA.” | Hai bước cùng thuộc một nhóm yếu tố vẫn chưa phải đa yếu tố. |
| “Hash mật khẩu bằng SHA-256 là đủ.” | Cần password hashing function chuyên dụng có salt và cost phù hợp. |
| “JWT giải mã được là token hợp lệ.” | Phải xác minh chữ ký, issuer, audience, thời hạn và các claim cần thiết. |
| “Ẩn nút Delete trên giao diện là đủ bảo vệ.” | Server phải kiểm tra quyền cho mọi yêu cầu nhạy cảm, kể cả khi client gọi trực tiếp API. |
| “RBAC và ACL là cùng một thứ.” | RBAC gán quyền qua vai trò; ACL là danh sách quyền gắn với đối tượng. |
| “Log có nghĩa là hệ thống đã ngăn hành động trái phép.” | Log ghi nhận sự kiện; cơ chế authorization mới quyết định allow/deny. |
| “Ghi càng nhiều dữ liệu vào log càng tốt.” | Thu thập quá mức làm tăng rủi ro riêng tư, rò rỉ bí mật và chi phí; cần dữ liệu tối thiểu có mục đích. |
| “Có log trên máy chủ là đủ chống sửa đổi.” | Kẻ chiếm máy có thể xóa log cục bộ; cần sao chép và bảo vệ độc lập. |

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Một người dùng đã xác thực thành công nhưng yêu cầu xóa hồ sơ bị từ chối. Hệ thống đang thực hiện cơ chế nào?

**Trả lời:** Phân quyền. Danh tính đã được xác minh, nhưng policy không cho phép action `delete` trên resource đó trong ngữ cảnh hiện tại.

**Câu 2.** Vì sao lưu password hash cần salt riêng cho từng tài khoản?

**Trả lời:** Salt làm cho cùng một mật khẩu ở hai tài khoản tạo đầu ra khác nhau và làm giảm hiệu quả của bảng hash dựng sẵn. Salt không thay thế hàm băm mật khẩu chậm/có cost.

**Câu 3.** Một token JWT có chữ ký hợp lệ nhưng `audience` không phải API đang nhận. API có nên chấp nhận không?

**Trả lời:** Không. Token phải được cấp cho đúng audience và đáp ứng các claim/thời hạn theo cấu hình tin cậy; chữ ký hợp lệ riêng lẻ chưa đủ.

**Câu 4.** Vì sao một dịch vụ có quyền đọc mọi hồ sơ không nên nhận ID hồ sơ tùy ý từ client rồi trả dữ liệu?

**Trả lời:** Dịch vụ có thể trở thành confused deputy, dùng quyền của chính nó để vượt qua quyền của người gọi. Cần kiểm tra quyền người dùng cuối trên đúng hồ sơ và tenant.

**Câu 5.** Một audit event ghi `decision=deny` nhưng không có actor, action hoặc resource. Hạn chế là gì?

**Trả lời:** Khó xác định ai đã yêu cầu thao tác nào trên tài nguyên nào, khiến sự kiện ít giá trị điều tra. Schema cần đủ trường định danh và liên kết nhưng tránh chứa bí mật.

**Câu 6.** Vì sao log cần được chuyển tới hệ thống độc lập?

**Trả lời:** Nếu chỉ lưu cục bộ, kẻ tấn công kiểm soát máy có thể sửa hoặc xóa bằng chứng. Lưu tập trung với quyền tách biệt và kiểm soát tính toàn vẹn giúp tăng độ tin cậy.

## Ghi nhớ

**Xác thực** kiểm tra danh tính bằng credential; **phân quyền** quyết định principal được thực hiện action nào trên resource nào; **audit** ghi lại các sự kiện quan trọng để giám sát và điều tra. Xác thực mạnh cần quản lý credential, MFA, session và token an toàn. Phân quyền cần đặc quyền tối thiểu, mặc định từ chối và kiểm tra ở phía server theo đúng đối tượng. Audit cần schema rõ, thời gian có thể đối chiếu, tính toàn vẹn, quyền truy cập và thời hạn lưu hợp lý.

Ba cơ chế tạo thành vòng kiểm soát liên tục trong hệ điều hành và dịch vụ phân tán: xác minh người gọi, giới hạn quyền thực thi, rồi ghi nhận kết quả. Khi thiết kế hoặc điều tra sự cố, hãy kiểm tra riêng danh tính, policy, nơi thực thi quyền và đường đi của log; điều đó giúp xác định chính xác một yêu cầu đã được cho phép, bị từ chối hay vượt qua ranh giới bảo vệ.
