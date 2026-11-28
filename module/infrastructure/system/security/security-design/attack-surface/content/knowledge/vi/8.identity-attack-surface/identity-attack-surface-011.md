# Privileged account

Một tài khoản có quyền quản trị có thể thay đổi cấu hình, cấp quyền cho người khác, truy cập dữ liệu nhạy cảm, triển khai mã hoặc điều khiển hạ tầng. Nếu tài khoản này bị chiếm quyền, tác động thường vượt xa phạm vi của một người dùng thông thường. Tài khoản đặc quyền vì vậy là một phần quan trọng của bề mặt tấn công danh tính (identity attack surface), cần được kiểm kê, giới hạn, giám sát và thu hồi theo vòng đời rõ ràng.

**Privileged account** là tài khoản hoặc danh tính được cấp quyền thực hiện các thao tác có ảnh hưởng lớn tới hệ thống, dữ liệu, cấu hình, danh tính khác hoặc hoạt động nghiệp vụ. Tài khoản có thể thuộc về con người, dịch vụ, ứng dụng, workload hoặc nhà cung cấp. Đặc quyền không chỉ xuất hiện ở tài khoản có tên “admin”; một tài khoản kỹ thuật có thể có quyền đọc toàn bộ dữ liệu, tạo token, thay đổi policy hoặc triển khai lên production mà không mang nhãn quản trị.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, quản lý privileged account giúp nhận diện những danh tính có thể tạo đường tấn công tới tài sản quan trọng. Mục tiêu là biết danh tính nào có quyền gì, quyền được dùng ở đâu, ai chịu trách nhiệm, cách nâng quyền và phê duyệt ra sao, hoạt động được ghi nhận thế nào và cách thu hồi khi không còn nhu cầu.

## 1. Tài khoản đặc quyền là gì?

Đặc quyền là quyền vượt quá quyền sử dụng thông thường, cho phép thực hiện hành động có tác động lớn hơn đối với hệ thống hoặc dữ liệu. Ví dụ gồm:

- Tạo, sửa, khóa hoặc xóa tài khoản và nhóm người dùng.
- Gán role, policy, quyền truy cập hoặc credential cho danh tính khác.
- Thay đổi cấu hình mạng, firewall, DNS, hệ điều hành hoặc cloud resource.
- Đọc, xuất, sửa hoặc xóa dữ liệu nhạy cảm trên phạm vi rộng.
- Truy cập secrets, private key, token hoặc hệ thống quản lý khóa.
- Triển khai mã, thay đổi pipeline, ký artifact hoặc phát hành phiên bản production.
- Tạo, xóa hoặc khôi phục workload, database, backup và snapshot.
- Thay đổi audit log, hệ thống giám sát hoặc chính sách bảo mật.

Một tài khoản có thể không có quyền quản trị toàn hệ thống nhưng vẫn là tài khoản đặc quyền trong phạm vi cụ thể. Ví dụ, quản trị viên một tenant SaaS có thể quản lý người dùng và dữ liệu của tenant đó; tài khoản DBA có thể quản lý database nhưng không quản lý danh tính cloud; service account của pipeline có thể triển khai ứng dụng nhưng không đăng nhập tương tác.

Do đó, phải đánh giá quyền thực tế và phạm vi tác động thay vì chỉ dựa vào tên role, chức danh hoặc nhóm tài khoản.

## 2. Các loại privileged account thường gặp

| Loại danh tính | Ví dụ | Rủi ro cần quản lý |
|---|---|---|
| Quản trị viên hệ thống | Domain admin, local administrator, root | Kiểm soát máy chủ, tài khoản, policy và nhiều tài sản |
| Quản trị cloud | Organization/account admin, subscription owner, IAM admin | Thay đổi tài nguyên, quyền, mạng, khóa và cấu hình cloud |
| Quản trị danh tính | Identity provider admin, directory admin, federation admin | Cấp quyền, thay đổi xác thực, reset MFA và chiếm quyền danh tính khác |
| Quản trị ứng dụng/SaaS | Tenant admin, application owner, CRM admin | Truy cập dữ liệu, cấu hình tích hợp và quản lý người dùng |
| Quản trị dữ liệu | DBA, database owner, storage administrator | Đọc, sửa, xuất hoặc xóa dữ liệu quy mô lớn |
| Quản trị mạng và bảo mật | Firewall admin, VPN admin, security platform admin | Mở đường truy cập, thay đổi policy hoặc làm suy giảm giám sát |
| Quản trị máy trạm/endpoint | Endpoint management admin, EDR admin | Thay đổi bảo vệ thiết bị, triển khai phần mềm và truy cập endpoint |
| Tài khoản triển khai | CI/CD deployer, release manager, signing identity | Đưa mã hoặc artifact vào môi trường quan trọng |
| Service account/workload identity | Backup service, automation account, Kubernetes service account | Quyền máy-máy, secrets và truy cập tự động |
| Tài khoản hỗ trợ bên thứ ba | Vendor support, managed service operator | Truy cập từ ngoài tổ chức và phụ thuộc vào quy trình nhà cung cấp |
| Tài khoản khẩn cấp | Break-glass account | Quyền rộng để khôi phục hoặc xử lý sự cố khi cơ chế thường không dùng được |

Không phải mọi tài khoản kỹ thuật đều có đặc quyền. Cần kiểm tra role, policy, group membership, quyền trên resource và khả năng thực hiện hành động. Ngược lại, tài khoản người dùng thông thường có thể tích lũy quyền qua nhóm, quyền kế thừa hoặc quyền sở hữu tài nguyên và trở thành tài khoản đặc quyền ngoài dự kiến.

## 3. Vì sao privileged account là mục tiêu quan trọng?

Kẻ tấn công thường tìm cách lấy được danh tính có quyền cao vì một credential hoặc phiên quản trị có thể mở nhiều tài nguyên cùng lúc. Một tài khoản đặc quyền bị lộ có thể tạo ra các đường tấn công như:

- Từ tài khoản nhân viên sang quyền quản trị directory hoặc identity provider.
- Từ quyền quản trị cloud sang secrets, workload và dữ liệu production.
- Từ tài khoản CI/CD sang quyền triển khai mã hoặc thay đổi artifact.
- Từ máy chủ bị xâm nhập sang service account có quyền truy cập database.
- Từ tài khoản nhà cung cấp sang hệ thống hỗ trợ hoặc tenant của tổ chức.
- Từ quyền quản lý EDR hoặc logging sang khả năng làm suy giảm phát hiện và phản ứng.

Các nguyên nhân phổ biến khiến rủi ro tăng:

- Quyền được cấp rộng hơn nhu cầu và tồn tại lâu dài.
- Dùng cùng một tài khoản cho công việc thường ngày và quản trị.
- Chia sẻ tài khoản giữa nhiều người hoặc nhiều hệ thống.
- MFA không được bật hoặc có thể bị bỏ qua qua một luồng đăng nhập khác.
- Secrets được lưu trong script, repository, file cấu hình hoặc log.
- Tài khoản cũ, tài khoản nhà thầu hoặc service account không có owner.
- Quyền kế thừa và nhóm lồng nhau khó quan sát.
- Hoạt động đặc quyền không được ghi log hoặc không có cảnh báo.
- Tài khoản khẩn cấp không được kiểm tra, hoặc được dùng như tài khoản thường.

Quản lý privileged account giúp thu hẹp khả năng truy cập ban đầu, giới hạn mức độ lan rộng và giữ lại bằng chứng khi quyền bị lạm dụng.

## 4. Kiểm kê privileged account

Không thể bảo vệ một danh tính đặc quyền nếu tổ chức không biết nó tồn tại. Inventory cần bao phủ tài khoản con người và tài khoản phi con người trên các nền tảng thuộc phạm vi.

### 4.1. Các trường thông tin cần ghi

| Trường | Nội dung cần có |
|---|---|
| Privileged identity ID | Mã định danh ổn định trong hệ thống kiểm kê |
| Account/principal | Tên tài khoản, UPN, service principal, role hoặc workload identity |
| Identity type | Human, service, application, workload, vendor hoặc emergency |
| Platform | Directory, cloud, SaaS, database, network, endpoint hoặc CI/CD |
| Owner | Người hoặc nhóm chịu trách nhiệm nghiệp vụ và kỹ thuật |
| Business purpose | Lý do tài khoản cần quyền đặc quyền |
| Roles/groups/policies | Role trực tiếp, nhóm, policy và quyền kế thừa |
| Scope | Organization, tenant, subscription, project, resource, host hoặc database |
| Authentication | MFA, certificate, key, token, federation hoặc cơ chế khác |
| Credential location | Hệ thống quản lý secrets hoặc PAM; không lưu secret thật vào inventory |
| Access path | Console, bastion, VPN, API, pipeline hoặc workload federation |
| Privilege model | Permanent, just-in-time, just-enough hoặc emergency |
| Approval | Người phê duyệt, thời hạn và điều kiện cấp quyền |
| Monitoring | Audit log, session recording, alert và người nhận cảnh báo |
| Last used/verified | Lần sử dụng và xác minh gần nhất |
| Lifecycle status | Active, pending, suspended, expired hoặc retired |
| Evidence/source | Nguồn dữ liệu, thời điểm thu thập và bằng chứng xác minh |

Không lưu password, API secret, private key, recovery code hoặc token nguyên bản trong inventory. Chỉ ghi nơi lưu trữ có kiểm soát, loại credential, owner, ngày xoay vòng và quy trình thu hồi.

### 4.2. Phân biệt owner và người sử dụng

Với tài khoản con người, người sử dụng thường cũng là owner chịu trách nhiệm cho hoạt động của mình. Với service account hoặc workload identity, cần có một nhóm sở hữu chịu trách nhiệm cho mục đích, mã nguồn, quyền và vòng đời. Không để trường owner chỉ chứa tên một cá nhân đã chuyển nhóm hoặc không còn trực.

Một tài khoản nhà cung cấp cần có owner nội bộ chịu trách nhiệm cho quan hệ, phạm vi truy cập, thời hạn và việc thu hồi. Nhà cung cấp có thể quản lý nhân sự của họ, nhưng tổ chức vẫn cần biết ai phê duyệt quyền truy cập vào tài sản của mình.

### 4.3. Khám phá từ nhiều nguồn

Kết hợp các nguồn để phát hiện cả quyền được cấp trực tiếp lẫn quyền kế thừa:

- Directory và identity provider: người dùng, nhóm, role, federation, MFA và trạng thái tài khoản.
- Cloud IAM: role assignment, policy, service principal, access key và workload identity.
- SaaS admin console: tenant admin, ứng dụng OAuth, integration user và quyền chia sẻ.
- PAM và password vault: tài khoản được quản lý, phiên truy cập và quy trình checkout.
- Endpoint management/EDR: local administrator, tài khoản dịch vụ và quyền trên thiết bị.
- Database: login, role, grant, owner và quyền xuất dữ liệu.
- CI/CD và repository: deploy key, runner identity, secret scope, signing identity và quyền release.
- Network/security platform: firewall admin, VPN operator và tài khoản quản trị thiết bị.
- Audit log: danh tính đã thực hiện hành động đặc quyền và lần sử dụng gần nhất.

Đối chiếu dữ liệu cấp phát với quyền thực tế. Một tài khoản có thể không nằm trong danh sách “admin” nhưng vẫn có policy cho phép gán role hoặc truy cập secrets. Một nhóm có thể chứa nhóm con, khiến quyền được kế thừa mà inventory đơn giản không thể hiện.

## 5. Đánh giá mức đặc quyền và phạm vi tác động

Không nên xếp hạng tài khoản chỉ theo tên role. Hãy đánh giá những hành động nó có thể thực hiện và tài sản mà hành động đó ảnh hưởng.

### Các chiều đánh giá

- **Quyền quản trị danh tính:** có thể tạo người dùng, thay đổi role, reset MFA hoặc thay đổi federation không?
- **Quyền dữ liệu:** có thể đọc, sửa, xuất hoặc xóa dữ liệu nào?
- **Quyền hạ tầng:** có thể tạo máy, mở mạng, thay đổi firewall hoặc truy cập control plane không?
- **Quyền triển khai:** có thể thay đổi mã, pipeline, artifact hoặc production release không?
- **Quyền bảo mật:** có thể tắt EDR, thay đổi logging, sửa policy hoặc xóa audit trail không?
- **Phạm vi kế thừa:** quyền được áp dụng ở một resource hay kế thừa xuống nhiều project, subscription, tenant hoặc host?
- **Khả năng leo thang:** tài khoản có thể cấp quyền cao hơn cho chính nó hoặc danh tính khác không?
- **Mức phơi bày:** tài khoản có thể đăng nhập từ Internet, thiết bị cá nhân, VPN, bastion hay chỉ qua workload?

Có thể phân loại định tính:

| Mức | Đặc điểm | Ví dụ |
|---|---|---|
| Rất cao | Điều khiển danh tính gốc, tổ chức hoặc nhiều môi trường; có thể thay đổi kiểm soát bảo mật | Global/organization admin, root cloud, domain-level admin |
| Cao | Quản trị một nền tảng, tenant hoặc hệ thống trọng yếu | Production database admin, identity admin, firewall admin |
| Trung bình | Có quyền quản trị giới hạn theo ứng dụng, nhóm hoặc tài nguyên | Project admin, application owner, service operator |
| Đặc quyền chuyên biệt | Có thể thực hiện một hành động nhạy cảm nhưng không quản trị toàn hệ thống | Quyền đọc secrets, ký artifact, triển khai một workload |

Mức đặc quyền cần gắn với bằng chứng và phạm vi cụ thể. Một service account chỉ có quyền đọc một bucket nhạy cảm có thể không phải admin toàn cloud, nhưng vẫn có rủi ro cao do dữ liệu mà nó truy cập.

## 6. Nguyên tắc cấp quyền đặc quyền

### Least privilege

Chỉ cấp những quyền cần thiết cho nhiệm vụ, tài nguyên và thời gian cụ thể. Ưu tiên role có phạm vi nhỏ thay vì quyền quản trị toàn tổ chức. Tách quyền đọc, ghi, xóa, quản trị danh tính và triển khai khi nghiệp vụ cho phép.

### Just enough administration

Cấp đúng tập thao tác cần thiết. Ví dụ, người vận hành có thể khởi động lại một dịch vụ hoặc xem log mà không cần quyền sửa IAM, xóa database hoặc thay đổi firewall.

### Just-in-time access

Quyền đặc quyền được cấp khi có nhu cầu, trong thời gian giới hạn và tự động hết hạn. Người dùng thường làm việc bằng tài khoản chuẩn; khi cần quản trị, họ yêu cầu quyền, nêu lý do, được phê duyệt và nhận role trong một cửa sổ thời gian.

### Separation of duties

Tách các nhiệm vụ có thể tạo xung đột lợi ích hoặc cho phép một người tự kiểm soát toàn bộ quy trình. Ví dụ, người tạo yêu cầu thanh toán không đồng thời là người phê duyệt và thực hiện thanh toán; người viết mã không tự phê duyệt mọi thay đổi production nếu chính sách yêu cầu kiểm tra độc lập.

### Tách tài khoản thường và tài khoản quản trị

Quản trị viên nên dùng tài khoản thường cho email, duyệt web và công việc hàng ngày; dùng danh tính riêng cho thao tác đặc quyền. Tài khoản quản trị không nên được dùng để mở file đính kèm, duyệt trang web không tin cậy hoặc đăng nhập vào ứng dụng không cần quyền cao.

### Không dùng chung tài khoản

Mỗi người cần danh tính riêng để hành động có thể truy nguyên. Nếu một ứng dụng cần tài khoản kỹ thuật, tạo danh tính riêng cho workload và gắn owner. Tài khoản dùng chung làm giảm khả năng xác định ai đã thực hiện thao tác và gây khó khăn khi thu hồi quyền cho một người cụ thể.

## 7. Quản lý xác thực cho tài khoản đặc quyền

Tài khoản có quyền cao cần cơ chế xác thực mạnh hơn và đường đăng nhập được kiểm soát.

### MFA và xác thực chống phishing

- Bắt buộc MFA cho truy cập quản trị và các hành động nhạy cảm.
- Ưu tiên phương thức chống phishing như passkey hoặc security key khi nền tảng hỗ trợ.
- Không dựa vào SMS hoặc mã một lần như lớp bảo vệ duy nhất cho tài khoản có tác động rất cao nếu có lựa chọn mạnh hơn.
- Bảo vệ quy trình đăng ký, thay thiết bị, khôi phục và reset MFA tương đương với bảo vệ đăng nhập.
- Cảnh báo khi MFA bị tắt, phương thức mới được đăng ký hoặc recovery method thay đổi.

MFA không bù đắp cho quyền quá rộng hoặc thiết bị đã bị xâm nhập. Cần kết hợp thiết bị được quản lý, chính sách truy cập theo ngữ cảnh, phân quyền và giám sát phiên.

### Credential và secrets

- Lưu password, API key, private key và certificate trong vault hoặc secrets manager được phê duyệt.
- Tránh nhúng secrets vào mã nguồn, image, script, file cấu hình hoặc biến môi trường có phạm vi đọc rộng.
- Dùng credential riêng cho từng dịch vụ và môi trường.
- Ưu tiên token hoặc credential ngắn hạn, workload federation và cơ chế cấp quyền theo phiên.
- Xoay vòng hoặc thu hồi credential khi nghi ngờ bị lộ, đổi owner hoặc kết thúc quan hệ.
- Không ghi secrets vào log, ticket, chat hoặc tài liệu kiểm kê.

### Thiết bị và đường truy cập

- Chỉ cho phép tài khoản quản trị truy cập từ thiết bị được quản lý và đáp ứng baseline.
- Dùng bastion, privileged access workstation hoặc giải pháp quản trị tập trung khi phù hợp.
- Hạn chế đăng nhập trực tiếp từ Internet vào host quản trị.
- Tách mạng quản trị khỏi mạng người dùng và workload.
- Giới hạn session duration, idle timeout và khả năng tải dữ liệu xuống.
- Ghi log phiên và thao tác quan trọng theo chính sách.

## 8. Privileged Access Management (PAM)

Privileged Access Management (PAM) là tập hợp quy trình và công cụ quản lý vòng đời, sử dụng và giám sát quyền đặc quyền. PAM có thể quản lý credential, cấp quyền theo yêu cầu, ghi lại phiên, kiểm soát phê duyệt và hỗ trợ thu hồi.

Các năng lực thường gặp:

- Vault để lưu trữ và kiểm soát truy cập credential.
- Password/key rotation theo lịch hoặc sau khi sử dụng.
- Just-in-time elevation và phê duyệt theo yêu cầu.
- Session proxy hoặc session recording cho truy cập quản trị.
- Quản lý tài khoản đặc quyền trên host, database, network và cloud.
- Discovery tài khoản đặc quyền và phát hiện tài khoản không được quản lý.
- Kiểm soát truy cập nhà cung cấp và phiên hỗ trợ từ xa.
- Audit trail cho checkout, elevation, command và thay đổi quyền.

PAM không tự động làm cho tài khoản an toàn. Nếu policy PAM quá rộng, vault bị xâm nhập hoặc tài khoản có thể truy cập trực tiếp ngoài PAM, rủi ro vẫn tồn tại. Cần kiểm tra mức bao phủ, đường truy cập bỏ qua, quyền của quản trị viên PAM và khả năng khôi phục khi nền tảng PAM gặp sự cố.

## 9. Tài khoản phi con người và workload identity

Service account, application identity, robot account và workload identity thường chạy tự động. Chúng có thể tồn tại lâu hơn nhân viên và hoạt động liên tục, nên cần owner và vòng đời rõ ràng.

### Những trường cần xác minh

- Workload hoặc ứng dụng nào sử dụng danh tính?
- Mã nguồn, pipeline hoặc nhóm nào sở hữu?
- Danh tính chạy ở môi trường nào và được khởi tạo bởi nền tảng nào?
- Quyền nào được cấp trực tiếp hoặc kế thừa?
- Credential là static key, certificate, token hay federation?
- Token có audience, scope và thời hạn phù hợp không?
- Danh tính có thể đăng nhập tương tác hoặc được dùng từ host khác không?
- Khi workload bị xóa, danh tính và quyền có được thu hồi không?

### Biện pháp giảm rủi ro

- Tạo danh tính riêng cho từng ứng dụng, workload và môi trường.
- Dùng workload identity hoặc federation để tránh lưu khóa dài hạn.
- Giới hạn quyền theo resource và action cần thiết.
- Không dùng một service account toàn quyền cho nhiều pipeline hoặc dịch vụ.
- Gắn owner, purpose, repository/service ID và ngày rà soát.
- Theo dõi lần sử dụng, phát hiện danh tính không hoạt động và quyền không còn cần.
- Thu hồi credential và role khi workload ngừng hoặc chuyển owner.

Tài khoản phi con người không nên được miễn MFA theo nghĩa chung; thay vào đó, dùng cơ chế xác thực máy-máy phù hợp như workload federation, certificate hoặc token ngắn hạn. Không cho phép đăng nhập tương tác nếu mục đích của danh tính chỉ là chạy workload.

## 10. Tài khoản khẩn cấp (break-glass)

Break-glass account được giữ để khôi phục quyền quản trị khi identity provider, MFA, PAM hoặc cơ chế thường dùng gặp sự cố. Đây là tài khoản có tác động rất cao và có thể trở thành đường tấn công nếu được bảo vệ hoặc giám sát kém.

Yêu cầu quản lý:

- Chỉ giữ số lượng tài khoản tối thiểu cần thiết.
- Ghi rõ mục đích, owner, người được phép sử dụng và điều kiện kích hoạt.
- Bảo vệ credential bằng cơ chế lưu trữ tách biệt, kiểm soát truy cập và quy trình kiểm kê.
- Dùng cơ chế xác thực mạnh phù hợp với kịch bản khẩn cấp; nếu có ngoại lệ MFA, phải có biện pháp bù trừ và giám sát.
- Cảnh báo ngay khi tài khoản được đăng nhập hoặc credential được truy cập.
- Ghi lại lý do, người phê duyệt, thời gian, thao tác và kết quả.
- Sau khi sử dụng, đổi credential, rà soát phiên, thu hồi quyền tạm thời và xác minh trạng thái.
- Kiểm tra khả năng sử dụng định kỳ theo quy trình có kiểm soát, tránh thử nghiệm gây khóa hoặc gián đoạn.

Không dùng break-glass như tài khoản quản trị tiện lợi hàng ngày. Nếu tài khoản được dùng thường xuyên, cần xem lại thiết kế quyền và đường truy cập thông thường.

## 11. Giám sát hoạt động đặc quyền

Tài khoản có quyền cao cần tạo ra dấu vết đủ để xác định ai đã làm gì, trên tài sản nào, vào lúc nào và qua đường truy cập nào.

### Sự kiện cần theo dõi

- Đăng nhập thành công/thất bại và thay đổi vị trí, thiết bị hoặc ngữ cảnh bất thường.
- Thêm, xóa hoặc thay đổi thành viên nhóm đặc quyền.
- Gán hoặc thu hồi role, policy, scope và quyền quản trị.
- Tạo service principal, access key, token, certificate hoặc credential mới.
- Thay đổi MFA, recovery method, federation hoặc conditional access.
- Truy cập secrets, key vault, backup, snapshot hoặc dữ liệu nhạy cảm quy mô lớn.
- Thay đổi firewall, network route, logging, EDR hoặc chính sách bảo mật.
- Triển khai mã, thay đổi pipeline, artifact hoặc cấu hình production.
- Xóa log, thay đổi retention hoặc tắt hệ thống giám sát.
- Sử dụng break-glass hoặc quyền tạm thời ngoài cửa sổ đã phê duyệt.

### Nội dung log cần có

- Identity ID và loại tài khoản.
- Hành động, kết quả và resource/scope bị ảnh hưởng.
- Thời điểm đồng bộ và request/session/correlation ID.
- Nguồn truy cập, thiết bị hoặc workload nếu có.
- Role đang sử dụng và cách quyền được cấp.
- Approval/ticket/change ID nếu thao tác cần phê duyệt.
- Thông tin về session hoặc công cụ quản trị.

Không ghi password, private key, token nguyên bản hoặc nội dung bí mật vào audit log. Log cần được bảo vệ khỏi sửa/xóa trái phép và được chuyển tới nơi mà tài khoản đang được giám sát không thể tự ý vô hiệu hóa.

### Cảnh báo có giá trị

- Tài khoản đặc quyền đăng nhập từ thiết bị hoặc nguồn chưa được quản lý.
- Tài khoản thông thường bất ngờ được gán role quản trị.
- Service account tạo credential mới hoặc sử dụng từ môi trường lạ.
- Quyền cao được cấp ngoài quy trình hoặc không có ticket.
- Tài khoản break-glass được sử dụng.
- Quản trị viên tắt MFA, logging hoặc EDR.
- Tài khoản truy cập lượng lớn dữ liệu hoặc nhiều resource trong thời gian ngắn.
- Tài khoản không hoạt động lâu ngày bất ngờ xuất hiện.

Một cảnh báo cần gắn với owner, quy trình triage và khả năng thu hồi hoặc cô lập. Không nên chỉ tạo cảnh báo mà không có người chịu trách nhiệm xử lý.

## 12. Quản lý vòng đời và rà soát quyền

Quyền đặc quyền phải được quản lý từ lúc yêu cầu tới khi thu hồi.

| Giai đoạn | Việc cần làm | Bằng chứng |
|---|---|---|
| Yêu cầu | Nêu nhiệm vụ, tài nguyên, thao tác và thời gian cần quyền | Request/ticket và business justification |
| Phê duyệt | Owner và người có thẩm quyền xem xét quyền tối thiểu | Approval record |
| Cấp quyền | Gán role hoặc phiên JIT, cấu hình MFA và đường truy cập | IAM/PAM event và policy |
| Sử dụng | Dùng danh tính riêng, session có giới hạn và log đầy đủ | Session/audit log |
| Rà soát | Xác nhận quyền còn cần, owner còn hợp lệ và hoạt động phù hợp | Access review |
| Thay đổi | Điều chỉnh khi đổi vai trò, nhiệm vụ, hệ thống hoặc vendor | Change record |
| Thu hồi | Gỡ role, group, token, key, session và quyền kế thừa | Revocation evidence |

Rà soát quyền nên diễn ra theo lịch dựa trên mức rủi ro và khi có sự kiện như chuyển nhóm, nghỉ việc, thay đổi hợp đồng, ngừng ứng dụng hoặc phát hiện bất thường. Quyền quản trị rất cao cần được xem xét thường xuyên hơn quyền chuyên biệt có phạm vi nhỏ.

Khi thu hồi, không chỉ xóa tài khoản khỏi một nhóm. Cần kiểm tra quyền trực tiếp, nhóm lồng nhau, role assignment ở nhiều nền tảng, access key, OAuth grant, certificate, token, session đang mở, quyền sở hữu resource và credential được lưu trong vault hoặc pipeline.

## 13. Phát hiện và xử lý privileged account rủi ro

Các dấu hiệu cần điều tra:

- Tài khoản đặc quyền không có owner hoặc mục đích sử dụng.
- Người dùng có quyền quản trị thường trực dù chỉ cần quyền ngắn hạn.
- Một danh tính có quyền trên nhiều môi trường không liên quan.
- Service account có interactive login hoặc key không hết hạn.
- Tài khoản nhà cung cấp không có ngày hết hạn.
- Quyền được kế thừa từ nhóm rộng hoặc policy wildcard.
- Tài khoản có thể cấp role cao hơn cho chính nó.
- Credential hoặc session được dùng từ nhiều nguồn không phù hợp.
- Tài khoản không hoạt động nhưng vẫn có quyền nhạy cảm.
- Quyền quản trị logging/EDR cho phép làm suy giảm kiểm soát phát hiện.

Khi phát hiện:

1. Xác minh danh tính, owner, nguồn dữ liệu và quyền thực tế.
2. Xác định tài sản, dữ liệu và đường truy cập mà tài khoản có thể tác động.
3. Đánh giá khả năng bị lạm dụng và mức độ cấp thiết.
4. Nếu có dấu hiệu xâm nhập, phối hợp quy trình incident response để bảo toàn bằng chứng và cô lập phù hợp.
5. Thu hẹp hoặc thu hồi quyền theo quy trình thay đổi, tránh làm gián đoạn dịch vụ hợp lệ.
6. Xoay vòng credential hoặc chấm dứt session nếu có nguy cơ lộ.
7. Xác minh lại quyền sau xử lý và cập nhật inventory.

Không tự động xóa một service account chỉ vì nó không hoạt động trong thời gian ngắn. Có thể đó là tài khoản phục hồi, tác vụ theo quý hoặc quy trình khẩn cấp. Owner cần xác nhận trước khi thu hồi, trừ khi quy trình ứng phó sự cố yêu cầu hành động khẩn cấp.

## 14. Ưu tiên giảm rủi ro

Ưu tiên nên dựa trên mức đặc quyền, khả năng tiếp cận, tài sản phía sau, trạng thái xác thực, mức độ giám sát và khả năng leo thang.

| Tình huống | Rủi ro | Hành động ưu tiên |
|---|---|---|
| Global admin dùng hàng ngày trên laptop duyệt web | Phiên quản trị có thể bị lộ qua hoạt động thường ngày | Tách tài khoản, dùng thiết bị quản trị chuyên dụng và JIT |
| Service account có quyền Owner toàn subscription | Workload bị xâm nhập có thể điều khiển nhiều tài nguyên | Thu hẹp scope, tách danh tính theo workload và môi trường |
| Vendor account không có ngày hết hạn | Quyền bên ngoài tồn tại sau khi nhu cầu kết thúc | Xác nhận owner, giới hạn thời hạn và thu hồi quyền dư |
| Break-glass không có cảnh báo | Sử dụng trái phép có thể không được phát hiện | Cảnh báo tức thời, kiểm tra credential và ghi nhận phiên |
| CI/CD identity có thể sửa IAM và triển khai production | Một thay đổi pipeline có thể mở rộng quyền và đưa mã vào production | Tách quyền build/deploy, phê duyệt và giới hạn tài nguyên |
| DBA có thể xóa backup và database | Sự cố có thể ảnh hưởng cả dữ liệu lẫn khả năng phục hồi | Tách quyền backup, deletion approval và immutable backup |
| Tài khoản admin thiếu MFA chống phishing | Rủi ro chiếm quyền qua phishing hoặc lừa đảo phiên | Bật phương thức mạnh, bảo vệ recovery và kiểm tra session |

Nếu chưa thể loại bỏ quyền ngay, dùng biện pháp bù trừ có thời hạn như yêu cầu truy cập qua bastion, phê duyệt hai người, giám sát phiên tăng cường hoặc giới hạn nguồn. Mỗi ngoại lệ phải có owner, lý do, thời hạn và điều kiện đóng.

## 15. Liên kết privileged account với attack path

Một tài khoản đặc quyền cần được đặt trong bản đồ tài sản và luồng truy cập. Hãy nối danh tính với nguồn xác thực, thiết bị, đường quản trị, role, resource và dữ liệu mà nó có thể tác động.

Ví dụ, một máy chủ ứng dụng bị xâm nhập có thể sử dụng service account để đọc secrets; secrets đó cho phép truy cập cloud API; cloud role có thể tạo VM hoặc truy cập storage. Nếu inventory chỉ ghi service account mà không liên kết host, secrets và cloud role, nhóm sẽ bỏ sót đường tấn công.

~~~~mermaid
flowchart LR
    A["Tài khoản nhân viên bị chiếm"] --> B["Thiết bị / phiên đăng nhập"]
    B --> C["Directory hoặc SSO"]
    C --> D["Quyền nhóm đặc quyền"]
    D --> E["Cloud / hệ thống quản trị"]
    E --> F["Secrets và dữ liệu quan trọng"]
    G["Workload bị xâm nhập"] --> H["Service account"]
    H --> I["Cloud role / API"]
    I --> F
    classDef identity fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef resource fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class A,B,C,D,H identity
    class E,F,G,I resource
~~~~

Đây là sơ đồ khái niệm. Khi áp dụng, thay bằng danh tính, role, host, hệ thống và đường truy cập đã xác minh. Cần đánh dấu ranh giới tin cậy, kiểm soát xác thực, quyền kế thừa và nơi có thể chặn hoặc phát hiện từng bước.

## 16. Ví dụ áp dụng: rà soát tài khoản quản trị cloud

Một tổ chức có ba nhóm tài khoản: nhân viên cloud platform, service account của pipeline và tài khoản hỗ trợ nhà cung cấp. Inventory ban đầu chỉ liệt kê hai người có role Administrator. Khi rà soát IAM, nhóm phát hiện:

| Danh tính | Quyền quan sát | Vấn đề cần xác minh |
|---|---|---|
| Nhân viên A | Organization Administrator thường trực | Có cần quyền toàn tổ chức hay chỉ quyền project? |
| Nhân viên B | Security Administrator | Có dùng tài khoản riêng và MFA chống phishing không? |
| Pipeline deployer | Owner trên subscription production | Có thể thu hẹp vào resource group và thao tác triển khai không? |
| Vendor support | Contributor trên nhiều project, không hết hạn | Owner nội bộ và thời hạn hợp đồng ở đâu? |
| Backup service | Đọc storage và xóa snapshot | Có cần quyền xóa hay nên tách vai trò backup/retention? |

Nhóm đối chiếu role assignment với log và cấu hình workload. Họ xác nhận pipeline chỉ cần triển khai một số resource group, vendor chỉ cần truy cập trong cửa sổ hỗ trợ và backup service không cần quyền xóa bản sao lưu bất biến. Nhóm tạo role hẹp hơn, chuyển quyền nhân viên sang JIT, đặt thời hạn cho vendor và tách quyền xóa backup sang một quy trình độc lập.

Sau thay đổi, nhóm xác minh pipeline vẫn triển khai được, vendor chỉ truy cập trong thời gian được phê duyệt, tài khoản nhân viên không còn quyền thường trực không cần thiết và thao tác đặc quyền được ghi nhận. Inventory được cập nhật với owner, scope, phương thức xác thực, bằng chứng và ngày rà soát tiếp theo.

## 17. Chỉ số quản lý privileged account

Các chỉ số nên phản ánh độ bao phủ và chất lượng kiểm soát:

- Số lượng privileged account theo nền tảng và loại danh tính.
- Tỷ lệ tài khoản có owner và mục đích được xác nhận.
- Tỷ lệ tài khoản con người có MFA phù hợp.
- Tỷ lệ quyền đặc quyền được cấp JIT hoặc có thời hạn.
- Số tài khoản có quyền rộng hoặc quyền kế thừa chưa được giải thích.
- Số service account không hoạt động hoặc không có owner.
- Số tài khoản vendor quá hạn.
- Tỷ lệ tài khoản đặc quyền được quản lý qua PAM.
- Số lần sử dụng break-glass và thời gian hoàn tất rà soát sau sử dụng.
- Thời gian từ khi yêu cầu thu hồi đến khi mọi quyền và credential được gỡ.
- Số sự kiện đặc quyền không có ticket hoặc approval tương ứng.

Định nghĩa rõ mẫu số và phạm vi. Ví dụ, tỷ lệ MFA cần tính trên các tài khoản tương tác mà chính sách yêu cầu MFA; workload identity có thể dùng cơ chế xác thực máy-máy thay vì MFA tương tác. Không dùng một chỉ số đơn lẻ để kết luận toàn bộ chương trình quản lý đặc quyền hiệu quả.

## 18. Danh sách tự kiểm tra

Trước khi coi privileged account đã được quản lý, hãy kiểm tra:

1. Đã kiểm kê cả tài khoản con người, service account, workload, ứng dụng, vendor và break-glass chưa?
2. Mỗi danh tính có owner, mục đích, nền tảng, scope và trạng thái vòng đời rõ ràng không?
3. Đã đánh giá quyền thực tế, quyền kế thừa và khả năng leo thang chưa?
4. Quyền có tuân theo least privilege, just-enough và just-in-time không?
5. Tài khoản thường và tài khoản quản trị có được tách biệt không?
6. MFA, credential vault, token lifetime và thiết bị truy cập có phù hợp mức rủi ro không?
7. Service account có owner, credential riêng và quyền giới hạn theo workload không?
8. Break-glass có quy trình bảo vệ, cảnh báo và rà soát sau sử dụng không?
9. Hoạt động đặc quyền có audit log, cảnh báo và người chịu trách nhiệm xử lý không?
10. Quyền có được rà soát khi đổi vai trò, kết thúc hợp đồng hoặc ngừng workload không?
11. Thu hồi đã bao gồm role, group, token, key, certificate, session và quyền kế thừa chưa?
12. Các đường truy cập và tài sản mà danh tính có thể tác động đã được đưa vào attack path map chưa?

Nếu chưa thể trả lời, hãy ghi rõ danh tính, quyền hoặc nguồn cần xác minh và người chịu trách nhiệm. Một inventory privileged account hữu ích phải cho biết ai hoặc workload nào có thể thực hiện hành động đặc quyền, trên tài sản nào, trong điều kiện nào và bằng chứng nào chứng minh quyền đang được kiểm soát.
