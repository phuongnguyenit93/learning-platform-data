# Login endpoint

Login endpoint là điểm tiếp nhận yêu cầu xác thực để người dùng hoặc hệ thống thiết lập danh tính trước khi truy cập ứng dụng. Nó có thể là biểu mẫu đăng nhập bằng mật khẩu, API xác thực cho ứng dụng di động, điểm khởi tạo đăng nhập một lần (SSO), hoặc endpoint callback nhận kết quả từ nhà cung cấp danh tính. Vì đây thường là điểm vào công khai và xử lý thông tin xác thực, login endpoint là một phần có mức độ quan trọng cao trong bề mặt tấn công danh tính.

Một lỗi ở luồng đăng nhập có thể cho phép kẻ tấn công chiếm tài khoản, dò tìm người dùng, thử lại mật khẩu hàng loạt, vượt qua xác thực nhiều yếu tố hoặc tạo phiên đăng nhập không an toàn. Ngược lại, kiểm soát quá cứng như khóa tài khoản vô thời hạn có thể bị lợi dụng để làm gián đoạn quyền truy cập của người dùng hợp lệ. Do đó, thiết kế cần cân bằng khả năng chống lạm dụng, tính sẵn sàng, trải nghiệm người dùng và khả năng điều tra.

Bài học này hướng dẫn cách nhận diện login endpoint trong attack surface inventory, mô hình hóa luồng xác thực, bảo vệ mật khẩu và thông tin đăng nhập, áp dụng MFA, quản lý session, tích hợp SSO/OIDC, kiểm soát lưu lượng, ghi log và kiểm thử trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định các endpoint và thành phần tạo nên bề mặt đăng nhập của ứng dụng.
- Mô tả luồng xác thực từ client qua identity provider tới session hoặc token.
- Nhận diện rủi ro enumeration, brute force, credential stuffing, password spraying và MFA fatigue.
- Thiết kế phản hồi đăng nhập, rate limit và xác minh mật khẩu an toàn.
- Áp dụng MFA, passkey và quy trình khôi phục tài khoản phù hợp.
- Quản lý cookie, session, access token và refresh token sau đăng nhập.
- Kiểm tra cấu hình OAuth/OIDC và SSO tại điểm khởi tạo cùng callback.
- Xác định log, chỉ số và kịch bản kiểm thử giúp phát hiện hoặc ngăn chặn lạm dụng login endpoint.

## 1. Login endpoint trong bề mặt tấn công danh tính

Login endpoint là giao diện kỹ thuật mà client sử dụng để bắt đầu hoặc hoàn tất một luồng xác thực. Nó thường nằm trước các chức năng nghiệp vụ và có thể được gọi từ Internet, ứng dụng di động, SPA, thiết bị hoặc hệ thống tích hợp.

Một hệ thống có thể có nhiều điểm đăng nhập:

| Loại endpoint | Ví dụ | Vai trò |
|---|---|---|
| Đăng nhập bằng mật khẩu | POST /login hoặc POST /api/auth/session | Xác minh tên người dùng và mật khẩu |
| Khởi tạo SSO | /auth/oidc/start hoặc /sso/login | Chuyển người dùng tới Identity Provider |
| OIDC callback | /auth/oidc/callback | Nhận authorization code và hoàn tất đăng nhập |
| SAML Assertion Consumer Service | /saml/acs | Nhận SAML response từ Identity Provider |
| MFA challenge | /auth/mfa/verify | Xác minh yếu tố bổ sung |
| Passkey/WebAuthn | /auth/webauthn/assertion | Xác minh thông tin xác thực khóa công khai |
| Khôi phục tài khoản | /password/forgot và /password/reset | Khởi tạo hoặc hoàn tất quy trình đặt lại mật khẩu |
| Đổi hoặc xác minh danh tính | /auth/reauth hoặc /auth/verify | Xác thực lại trước thao tác nhạy cảm |

Không phải mọi endpoint trên đều trực tiếp nhận mật khẩu, nhưng chúng thuộc cùng bề mặt xác thực và cần được inventory cùng nhau. Nếu chỉ ghi nhận trang /login mà bỏ qua MFA, callback, reset password hoặc endpoint cấp session, tổ chức có thể bỏ sót những đường đi cho phép thiết lập danh tính.

### 1.1. Các thành phần và ranh giới tin cậy

| Thành phần | Trách nhiệm | Câu hỏi bảo mật |
|---|---|---|
| Browser/mobile client | Thu thập thông tin đăng nhập và gửi yêu cầu | Có truyền credential qua HTTPS và tránh lưu trữ không an toàn không? |
| Edge/WAF/API gateway | Chuyển tiếp, lọc và giới hạn lưu lượng | Có rate limit và nhận diện nguồn lạm dụng không? |
| Login service | Điều phối xác thực và chính sách đăng nhập | Có kiểm tra mọi điều kiện ở phía server không? |
| User directory | Lưu định danh và trạng thái tài khoản | Có bảo vệ dữ liệu và tránh tiết lộ tài khoản tồn tại không? |
| Password verifier | So khớp mật khẩu với password hash | Có dùng thuật toán băm mật khẩu phù hợp không? |
| MFA service | Xác minh yếu tố bổ sung | Có chống replay và ràng buộc challenge đúng phiên không? |
| Identity Provider | Xác thực người dùng trong SSO | Có xác minh issuer, audience, signature và nonce không? |
| Session/token service | Tạo và quản lý phiên | Có xoay vòng, hết hạn và thu hồi đúng cách không? |
| Audit/SIEM | Ghi nhận và phát hiện hành vi bất thường | Có ghi đủ ngữ cảnh mà không lưu credential không? |

Ranh giới quan trọng nằm giữa dữ liệu do client kiểm soát và dữ liệu được xác minh bởi server hoặc Identity Provider. Tên đăng nhập, tenant, vai trò, redirect URL và trạng thái xác thực gửi từ client đều cần được kiểm tra. Không được xem một trường trong request là bằng chứng danh tính chỉ vì nó có định dạng hợp lệ.

## 2. Kiểm kê login endpoint

Một inventory hữu ích phải mô tả endpoint, giao thức, môi trường, danh tính được chấp nhận và thành phần phụ thuộc. Cần rà soát từ API gateway, route của ứng dụng, cấu hình SSO, tài liệu API, repository, mobile app và log truy cập.

Các trường nên ghi nhận:

| Trường | Nội dung |
|---|---|
| Endpoint ID | Mã định danh ổn định |
| URL/route | Hostname, path và phiên bản API |
| Method | GET, POST hoặc phương thức được thiết kế |
| Authentication mode | Password, SSO, passkey, certificate hoặc service identity |
| Client type | Browser, SPA, mobile, desktop hoặc service |
| Identity provider | Hệ thống quản lý danh tính và issuer |
| Environment | Production, staging, development hoặc sandbox |
| Exposure | Public, partner, internal hoặc restricted |
| MFA policy | Bắt buộc, theo điều kiện hoặc không áp dụng |
| Session/token type | Cookie session, access token, refresh token |
| Rate-limit policy | Giới hạn theo tài khoản, IP, thiết bị hoặc tenant |
| Recovery flow | Endpoint reset, recovery code và hỗ trợ |
| Owner | Asset Owner, Identity Owner và nhóm vận hành |
| Dependencies | Directory, MFA provider, email/SMS, WAF, SIEM |
| Review date | Thời điểm rà soát gần nhất |

### 2.1. Phát hiện endpoint bị bỏ sót

Nguồn inventory có thể gồm:

- API gateway, ingress, reverse proxy và WAF route.
- Source code, route definition và OpenAPI document.
- Cấu hình OAuth/OIDC, SAML và Identity Provider.
- Cấu hình mobile app, deep link và universal link.
- DNS, certificate inventory và log truy cập.
- Hệ thống IAM, user directory, MFA và session store.
- Endpoint khôi phục tài khoản và xác minh lại danh tính.

Khi phát hiện endpoint mới, xác minh chủ sở hữu, môi trường và mục đích trước khi kiểm thử chủ động. Một endpoint có thể chỉ phục vụ callback hoặc health check; không suy đoán chức năng từ tên route.

## 3. Luồng đăng nhập tham chiếu

Một luồng password login thường có các bước:

1. Client mở trang đăng nhập qua HTTPS.
2. Người dùng nhập định danh và mật khẩu.
3. Client gửi credential trong request body qua kênh mã hóa.
4. Login service kiểm tra định dạng, giới hạn lưu lượng và trạng thái yêu cầu.
5. Server tìm tài khoản bằng định danh đã chuẩn hóa theo chính sách.
6. Password verifier so sánh mật khẩu với hash đã lưu.
7. Server kiểm tra trạng thái tài khoản, chính sách đăng nhập và yêu cầu MFA.
8. Nếu cần, server xác minh MFA challenge.
9. Server tạo session hoặc token mới, xoay vòng session ID và trả kết quả.
10. Audit service ghi nhận quyết định đăng nhập cùng thông tin cần thiết.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Browser/App
    participant E as Edge/WAF
    participant L as Login Service
    participant D as User Directory
    participant V as Password Verifier
    participant M as MFA Service
    participant S as Session Service
    U->>C: Nhập định danh và mật khẩu
    C->>E: POST login qua HTTPS
    E->>E: Kiểm tra lưu lượng và giới hạn
    E->>L: Chuyển yêu cầu hợp lệ
    L->>D: Tìm tài khoản
    D-->>L: Metadata tài khoản và password hash
    L->>V: Xác minh mật khẩu
    V-->>L: Kết quả xác minh
    alt Cần MFA
        L-->>C: Yêu cầu MFA challenge
        C->>M: Gửi mã hoặc assertion
        M-->>L: Kết quả MFA
    end
    alt Xác thực thành công
        L->>S: Tạo session mới
        S-->>L: Session ID
        L-->>C: Set-Cookie hoặc token
    else Xác thực thất bại
        L-->>C: Phản hồi lỗi chung
    end
~~~

SSO có thêm bước chuyển hướng tới Identity Provider và callback. Trong cả hai trường hợp, chỉ tạo session ứng dụng sau khi đã xác minh đầy đủ danh tính, trạng thái tài khoản và các chính sách cần áp dụng.

## 4. Các mối đe dọa thường gặp

Login endpoint thường bị tấn công tự động vì có thể tiếp cận từ xa và phản hồi trực tiếp về trạng thái xác thực.

| Mối đe dọa | Cách xảy ra | Rủi ro |
|---|---|---|
| Account enumeration | Phân biệt phản hồi khi tài khoản tồn tại và không tồn tại | Lập danh sách tài khoản hợp lệ |
| Brute force | Thử nhiều mật khẩu cho một tài khoản | Đoán được mật khẩu yếu |
| Credential stuffing | Thử cặp username/password bị lộ từ dịch vụ khác | Chiếm tài khoản do tái sử dụng mật khẩu |
| Password spraying | Thử một số mật khẩu phổ biến trên nhiều tài khoản | Né khóa tài khoản theo từng user |
| MFA fatigue | Gửi nhiều yêu cầu MFA để người dùng chấp thuận nhầm | Vượt qua yếu tố bổ sung |
| Session fixation | Ép nạn nhân dùng session ID do kẻ tấn công biết | Chiếm phiên sau khi đăng nhập |
| Login CSRF | Dẫn trình duyệt đăng nhập vào tài khoản do kẻ khác kiểm soát | Gắn nhầm phiên hoặc dữ liệu vào tài khoản |
| OAuth/OIDC flow abuse | State, nonce, redirect URI hoặc issuer được xác minh sai | Gắn nhầm danh tính hoặc chiếm phiên |
| Authentication bypass | Nhánh kiểm tra bị bỏ qua hoặc tin dữ liệu client | Truy cập không cần xác thực |
| Resource exhaustion | Tạo nhiều yêu cầu xác minh mật khẩu hoặc MFA | Tăng tải CPU, directory và dịch vụ |
| Credential leakage | Mật khẩu hoặc token xuất hiện trong log, URL hay telemetry | Lộ thông tin đăng nhập |

Mô hình đe dọa cần xem xét cả tấn công từ Internet và rủi ro nội bộ. Một tài khoản có quyền thấp vẫn có thể là bước đầu để mở rộng truy cập nếu session hoặc token được cấp quá rộng.

## 5. Chống account enumeration

Account enumeration xảy ra khi phản hồi của hệ thống giúp người gửi xác định một định danh có tồn tại hay không. Ví dụ, thông báo “không tìm thấy người dùng” khác với “mật khẩu sai” có thể tiết lộ danh sách tài khoản.

Các biện pháp:

- Dùng thông báo chung như “Thông tin đăng nhập không hợp lệ” cho các trường hợp không xác thực được.
- Giữ mã trạng thái và cấu trúc phản hồi nhất quán khi phù hợp.
- Tránh khác biệt thời gian xử lý quá rõ giữa tài khoản tồn tại và không tồn tại.
- Với tài khoản không tồn tại, có thể thực hiện phép xác minh hash giả có chi phí tương đương để giảm chênh lệch thời gian.
- Không tiết lộ trạng thái khóa, vô hiệu hóa hoặc chưa kích hoạt trong luồng công khai.
- Ghi nguyên nhân chi tiết trong audit log nội bộ có kiểm soát quyền truy cập.

Thông báo chung không có nghĩa bỏ qua thông tin cho người dùng. Có thể cung cấp hướng dẫn khôi phục an toàn mà không xác nhận tài khoản có tồn tại. Ví dụ, luồng quên mật khẩu có thể thông báo rằng nếu địa chỉ phù hợp với một tài khoản, hướng dẫn sẽ được gửi tới địa chỉ đó.

## 6. Chống brute force, credential stuffing và password spraying

Các kiểu tấn công này có mẫu lưu lượng khác nhau, vì vậy cần kết hợp nhiều tín hiệu thay vì chỉ đếm request từ một IP.

### 6.1. Rate limit nhiều chiều

Có thể áp dụng giới hạn theo:

- Tài khoản hoặc định danh đã chuẩn hóa.
- Địa chỉ IP và dải mạng nguồn.
- Thiết bị hoặc session trước xác thực nếu có tín hiệu đáng tin cậy.
- Tenant, ứng dụng client và endpoint.
- Số lần thất bại trong một cửa sổ thời gian.
- Tần suất yêu cầu MFA hoặc reset password.

Không chỉ giới hạn theo IP vì nhiều người dùng hợp lệ có thể dùng chung NAT, proxy hoặc mạng doanh nghiệp. Không chỉ giới hạn theo tài khoản vì password spraying phân tán yêu cầu trên nhiều tài khoản.

### 6.2. Progressive delay và step-up

Khi có dấu hiệu thử sai, hệ thống có thể tăng thời gian chờ, yêu cầu CAPTCHA phù hợp, xác minh bổ sung hoặc MFA theo rủi ro. Cần tránh tạo cơ chế khóa tài khoản vô thời hạn chỉ từ số lần nhập sai, vì kẻ tấn công có thể cố ý khóa tài khoản của người khác.

Một chính sách có thể gồm:

- Giới hạn tốc độ ban đầu ở edge.
- Tăng dần độ trễ sau các lần thất bại liên tiếp.
- Áp dụng thử thách bổ sung khi tín hiệu rủi ro tăng.
- Tạm hạn chế nguồn có hành vi tự động rõ ràng.
- Thông báo cho người dùng khi phát hiện đăng nhập đáng ngờ.
- Cung cấp quy trình mở khóa và hỗ trợ có xác minh danh tính.

CAPTCHA chỉ là một lớp chống tự động hóa. Nó không thay thế xác minh mật khẩu, MFA, rate limit hoặc phát hiện hành vi bất thường.

### 6.3. Phát hiện credential stuffing

Tín hiệu có thể gồm:

- Nhiều tài khoản khác nhau được thử từ một nguồn trong thời gian ngắn.
- Một tài khoản được thử từ nhiều nguồn hoặc vị trí bất thường.
- Nhiều cặp credential thất bại rồi một cặp thành công.
- Tỷ lệ thất bại tăng đột ngột sau khi xuất hiện dữ liệu rò rỉ công khai.
- Dấu hiệu tự động hóa trong header, thiết bị hoặc mẫu thời gian.
- Đăng nhập thành công tiếp theo là đổi mật khẩu, đổi MFA hoặc tải dữ liệu bất thường.

Tín hiệu IP hoặc vị trí địa lý không đủ để kết luận tài khoản bị xâm nhập. Cần kết hợp với thiết bị, lịch sử sử dụng, MFA và hoạt động sau đăng nhập.

## 7. Mật khẩu và lưu trữ thông tin xác thực

Nếu ứng dụng tự quản lý mật khẩu, cần lưu password hash bằng thuật toán chuyên dụng cho mật khẩu. Không lưu mật khẩu dạng rõ, không dùng mã hóa có thể giải ngược làm phương pháp lưu trữ chính và không dùng hash nhanh tổng quát như SHA-256 đơn lẻ.

### 7.1. Password hashing

Các lựa chọn thường dùng gồm:

- Argon2id: lựa chọn phù hợp cho hệ thống mới khi thư viện và môi trường hỗ trợ.
- scrypt: hàm dẫn xuất khóa có chi phí bộ nhớ.
- bcrypt: lựa chọn phổ biến trong nhiều hệ thống hiện hữu.
- PBKDF2: có thể phù hợp khi cần tương thích hoặc theo yêu cầu nền tảng.

Chọn tham số chi phí dựa trên năng lực máy chủ, tải đăng nhập và khuyến nghị bảo mật hiện hành. Đo kiểm trên hạ tầng thực tế để tránh cấu hình quá thấp hoặc làm login service dễ bị cạn tài nguyên.

Mỗi mật khẩu cần salt ngẫu nhiên, duy nhất. Nếu dùng pepper, lưu pepper trong secret manager hoặc HSM phù hợp và có quy trình xoay vòng. Không lưu pepper cùng cơ sở dữ liệu chứa password hash.

### 7.2. Chính sách mật khẩu

Chính sách nên khuyến khích mật khẩu dài, duy nhất và khó đoán. Có thể kiểm tra mật khẩu mới với danh sách mật khẩu phổ biến hoặc đã bị lộ theo cách bảo vệ quyền riêng tư. Không nên áp đặt quy tắc thành phần ký tự phức tạp mà không có căn cứ, buộc đổi định kỳ vô điều kiện hoặc âm thầm cắt ngắn mật khẩu.

Cần quy định giới hạn độ dài hợp lý và nhất quán giữa giao diện, API và thuật toán. Hỗ trợ Unicode theo cách xác định, không tự ý trim hoặc biến đổi mật khẩu ngoài chính sách đã công bố.

### 7.3. Bảo vệ credential trên đường truyền

- Chỉ gửi thông tin xác thực qua HTTPS với TLS được cấu hình phù hợp.
- Không gửi mật khẩu trong URL, query string hoặc fragment.
- Không ghi mật khẩu, OTP, recovery code, cookie hay token vào log.
- Không đưa credential vào analytics, crash report hoặc telemetry.
- Hạn chế quyền đọc password hash và audit mọi truy cập quản trị.
- Xóa credential khỏi bộ nhớ hoặc buffer khi framework cho phép và phù hợp.

## 8. MFA, passkey và xác minh bổ sung

MFA giảm nguy cơ chiếm tài khoản khi mật khẩu bị lộ. Mức bảo vệ phụ thuộc loại yếu tố, cách enrollment, quy trình recovery và khả năng chống phishing.

| Phương pháp | Đặc điểm | Lưu ý |
|---|---|---|
| TOTP authenticator | Mã dùng một lần dựa trên thời gian | Chống replay và giới hạn cửa sổ thời gian |
| Push notification | Xác nhận đăng nhập trên thiết bị | Chống MFA fatigue bằng number matching và thông tin ngữ cảnh |
| WebAuthn/passkey | Khóa công khai gắn với origin và thiết bị | Có khả năng chống phishing mạnh khi triển khai đúng |
| Security key | Thiết bị phần cứng xác thực | Phù hợp tài khoản đặc quyền và rủi ro cao |
| SMS OTP | Mã gửi qua mạng viễn thông | Dễ chịu rủi ro SIM swap và chuyển tiếp; không nên là lựa chọn mạnh nhất |

### 8.1. Bảo vệ MFA challenge

Challenge cần gắn với đúng phiên đăng nhập, principal, mục đích và thời hạn. Mã xác minh phải hết hạn, giới hạn số lần thử và chỉ được sử dụng một lần. Không chấp nhận OTP của một tài khoản cho challenge của tài khoản khác.

Với TOTP, cần chống việc sử dụng lại mã trong cùng cửa sổ hợp lệ khi chính sách yêu cầu. Với push, hiển thị thông tin thiết bị hoặc vị trí ở mức phù hợp và dùng number matching để người dùng xác nhận đúng yêu cầu.

### 8.2. Enrollment và recovery

Việc thêm, thay hoặc xóa yếu tố MFA là thao tác nhạy cảm. Cần xác minh lại danh tính, thông báo qua kênh đã đăng ký và ghi audit event. Recovery code cần có entropy đủ mạnh, chỉ hiển thị khi tạo, lưu dạng hash và vô hiệu hóa sau khi sử dụng.

Quy trình hỗ trợ không được bỏ qua MFA chỉ dựa trên thông tin dễ biết như tên, email hoặc ngày sinh. Thay đổi số điện thoại, email khôi phục hoặc thiết bị MFA cần kiểm tra danh tính phù hợp với mức rủi ro.

## 9. Session và token sau đăng nhập

Xác thực chỉ an toàn khi phiên được tạo và quản lý đúng. Sau khi đăng nhập thành công, session hoặc token trở thành thông tin có khả năng cho phép truy cập tài nguyên.

### 9.1. Session ID

- Tạo session ID mới sau khi xác thực thành công và sau khi nâng quyền.
- Không chấp nhận session ID do client tự chọn làm phiên đã xác thực.
- Dùng giá trị ngẫu nhiên có entropy cao.
- Hết hạn theo idle timeout và absolute lifetime.
- Thu hồi session khi logout, đổi mật khẩu, thay đổi MFA hoặc phát hiện rủi ro theo chính sách.
- Có khả năng kết thúc các phiên khác khi người dùng yêu cầu hoặc khi xảy ra sự cố.

### 9.2. Cookie bảo vệ session

Với browser session, cookie thường cần các thuộc tính:

- Secure: chỉ gửi qua HTTPS.
- HttpOnly: JavaScript phía client không đọc được cookie.
- SameSite: chọn Lax, Strict hoặc None theo luồng điều hướng và yêu cầu cross-site.
- Path và Domain: giới hạn phạm vi cookie ở mức cần thiết.
- Thời hạn: phù hợp với idle timeout và absolute lifetime của session.

SameSite không thay thế hoàn toàn CSRF protection. Với thao tác thay đổi trạng thái, cần token chống CSRF hoặc cơ chế tương đương phù hợp với kiến trúc.

### 9.3. Access token và refresh token

Nếu dùng token:

- Giới hạn audience, scope và thời hạn.
- Không đưa token vào URL.
- Lưu token phía client theo mô hình giảm nguy cơ XSS và truy cập trái phép.
- Dùng refresh token rotation và phát hiện reuse nếu nền tảng hỗ trợ.
- Có cơ chế thu hồi hoặc giảm thời gian hiệu lực khi tài khoản bị xâm nhập.
- Không nhầm ID token dùng cho đăng nhập với access token dùng để gọi API.

Với SPA, cần cân nhắc mô hình backend-for-frontend hoặc cookie session để giảm việc lưu token dài hạn trong JavaScript. Lựa chọn phụ thuộc kiến trúc, nhưng phải đánh giá XSS, CSRF và khả năng thu hồi.

## 10. Login CSRF và bảo vệ trình duyệt

Login CSRF xảy ra khi kẻ tấn công khiến trình duyệt của nạn nhân đăng nhập vào tài khoản do kẻ tấn công kiểm soát. Nạn nhân có thể tải lên hoặc lưu dữ liệu vào tài khoản đó mà không nhận ra, dẫn tới lộ dữ liệu hoặc nhầm lẫn danh tính.

Biện pháp phù hợp có thể gồm:

- Dùng CSRF token hoặc cơ chế chống request giả mạo cho luồng đăng nhập dựa trên cookie.
- Kiểm tra Origin hoặc Referer theo chính sách và khi có thể.
- Dùng SameSite cookie phù hợp.
- Không cho endpoint đăng nhập chấp nhận cross-origin credentialed request tùy tiện.
- Yêu cầu xác nhận rõ tài khoản khi chuyển đổi giữa các phiên hoặc tenant.
- Xóa hoặc thay session cũ khi bắt đầu luồng đăng nhập mới.

CORS không phải cơ chế xác thực và không thay thế CSRF protection. Chỉ cho phép origin cần thiết, đồng thời kiểm tra credentials và phương thức theo thiết kế.

## 11. OAuth, OpenID Connect và SSO

Đối với SSO, login endpoint thường khởi tạo authorization request và nhận callback từ Identity Provider. Sai cấu hình có thể cho phép gắn nhầm tài khoản, chấp nhận token sai issuer hoặc chuyển mã xác thực tới redirect URI không tin cậy.

### 11.1. Khởi tạo authorization request

- Dùng Authorization Code Flow với PKCE cho public client.
- Tạo state ngẫu nhiên, ràng buộc với browser session và kiểm tra khi callback.
- Dùng nonce khi áp dụng OIDC và xác minh nonce trong ID token.
- Dùng redirect URI đã đăng ký chính xác; tránh wildcard hoặc so khớp chuỗi lỏng lẻo.
- Chỉ yêu cầu scope cần thiết.
- Không đưa credential hoặc dữ liệu nhạy cảm vào state.
- Bảo vệ luồng khỏi open redirect và mix-up giữa các Identity Provider.

### 11.2. Xác minh callback và token

Khi nhận callback:

1. Xác minh state và liên kết với yêu cầu đăng nhập đã khởi tạo.
2. Trao đổi authorization code qua token endpoint đúng issuer.
3. Xác minh chữ ký ID token bằng khóa phù hợp.
4. Kiểm tra issuer, audience, thời hạn, nonce và các claim bắt buộc.
5. Ánh xạ danh tính bằng subject ổn định cùng issuer, không chỉ dựa vào email.
6. Áp dụng chính sách tài khoản, tenant và MFA của ứng dụng.
7. Tạo session mới sau khi mọi bước xác minh hoàn tất.

Không tin claim chỉ vì token được gửi tới callback. Không chấp nhận token từ issuer không được cấu hình hoặc token có audience không dành cho ứng dụng.

### 11.3. SAML và liên kết danh tính

Với SAML, xác minh chữ ký, issuer, audience, recipient, destination, thời hạn và điều kiện chống replay. Ánh xạ NameID hoặc thuộc tính theo cấu hình đã xác minh. Không chấp nhận assertion không được ký hoặc không ràng buộc đúng service provider theo chính sách.

Nếu ứng dụng hỗ trợ nhiều Identity Provider, cần xác định issuer được phép cho từng tenant và tránh để client tự chọn issuer tùy ý.

## 12. Khôi phục tài khoản và đặt lại mật khẩu

Password reset thường có thể thiết lập lại khả năng đăng nhập nên cần được bảo vệ tương đương login endpoint.

Một luồng an toàn nên:

- Trả phản hồi chung để không tiết lộ tài khoản có tồn tại.
- Tạo token ngẫu nhiên đủ mạnh, gắn với tài khoản và mục đích reset.
- Token chỉ dùng một lần, có thời hạn ngắn và được lưu an toàn.
- Gửi liên kết qua kênh đã đăng ký; không đưa token vào log hoặc analytics.
- Kiểm tra token ở server trước khi cho phép đặt mật khẩu mới.
- Thu hồi token reset sau khi sử dụng hoặc khi tạo token mới theo chính sách.
- Thu hồi hoặc đánh giá lại session và refresh token hiện có sau khi đổi mật khẩu.
- Thông báo cho người dùng về thay đổi đã hoàn tất.

Không tự động đăng nhập người dùng bằng một session có quyền cao ngay sau reset nếu không có thiết kế và kiểm soát rõ ràng. Quy trình recovery cho tài khoản đặc quyền cần xác minh mạnh hơn và có thể yêu cầu phê duyệt độc lập.

## 13. Log, giám sát và phát hiện hành vi bất thường

Login service cần ghi lại quyết định xác thực đủ để điều tra, nhưng không được ghi credential.

Một audit event có thể gồm:

- Thời điểm và request ID.
- Account identifier đã được chuẩn hóa hoặc mã tham chiếu bảo vệ quyền riêng tư.
- Kết quả: success, failure, MFA required, throttled hoặc blocked.
- Lý do nội bộ được phân loại, chẳng hạn invalid credential, disabled account hoặc risk policy.
- IP nguồn, user agent và device signal ở mức cần thiết.
- Identity Provider, issuer và client ID khi dùng SSO.
- MFA method và kết quả, không ghi OTP hoặc recovery code.
- Session ID dạng fingerprint hoặc mã tham chiếu, không ghi cookie/token.
- Tenant, ứng dụng và endpoint liên quan.

### 13.1. Dấu hiệu cần theo dõi

- Tỷ lệ đăng nhập thất bại tăng nhanh.
- Nhiều tài khoản bị thử từ một nguồn.
- Một tài khoản bị thử từ nhiều nguồn khác nhau.
- Đăng nhập thành công sau chuỗi thất bại bất thường.
- MFA push bị từ chối nhiều lần hoặc có yêu cầu lặp.
- Thay đổi email, số điện thoại hoặc yếu tố MFA ngay sau đăng nhập mới.
- Đăng nhập từ thiết bị mới kết hợp hành vi nhạy cảm.
- Refresh token reuse hoặc session hoạt động sau khi thu hồi.
- Callback OIDC/SAML có state, issuer hoặc audience không hợp lệ.

Cần xây dựng baseline theo loại người dùng và môi trường. Một địa chỉ IP dùng chung trong văn phòng có thể tạo nhiều lần đăng nhập hợp lệ; không nên tự động xem đó là tấn công chỉ từ số lượng tài khoản.

## 14. Kiểm thử login endpoint trong phạm vi được duyệt

Kiểm thử cần dùng tài khoản thử nghiệm, mật khẩu tổng hợp, tenant và môi trường đã được phê duyệt. Không thử credential thật bị rò rỉ, không thực hiện password spraying trên người dùng thật và không tạo tải vượt giới hạn.

### 14.1. Xác thực và phản hồi

- Thử đăng nhập với tài khoản thử nghiệm hợp lệ và mật khẩu sai.
- Thử định danh không tồn tại và so sánh nội dung phản hồi.
- Thử tài khoản bị vô hiệu hóa hoặc chưa kích hoạt theo kịch bản đã chuẩn bị.
- Kiểm tra không tiết lộ stack trace, password hash hoặc thông tin directory.
- Kiểm tra mật khẩu không xuất hiện trong URL, log hoặc telemetry.

### 14.2. Rate limit và chống tự động hóa

- Kiểm tra giới hạn theo tài khoản và nguồn trong môi trường thử nghiệm.
- Xác minh progressive delay hoặc step-up được áp dụng đúng chính sách.
- Kiểm tra một nguồn không thể thử hàng loạt tài khoản mà không bị phát hiện.
- Xác minh người dùng hợp lệ không bị khóa vô thời hạn bởi người khác.
- Kiểm tra CAPTCHA hoặc thử thách bổ sung không thể bỏ qua bằng cách gọi API trực tiếp.

### 14.3. MFA và recovery

- Thử mã MFA hết hạn, sai và đã sử dụng.
- Xác minh challenge gắn với đúng tài khoản và phiên.
- Kiểm tra số lần thử bị giới hạn.
- Kiểm tra recovery code chỉ dùng một lần.
- Xác minh thay đổi MFA yêu cầu xác thực lại và tạo audit event.

### 14.4. Session và SSO

- Xác minh session ID thay đổi sau đăng nhập.
- Kiểm tra cookie có Secure, HttpOnly và SameSite phù hợp.
- Xác minh logout và thu hồi session có hiệu lực.
- Thử state hoặc nonce không hợp lệ trong môi trường được duyệt.
- Kiểm tra redirect URI không cho phép chuyển hướng tới host ngoài danh sách.
- Xác minh issuer, audience, chữ ký và thời hạn token.
- Kiểm tra token không bị ghi vào log hoặc URL.

### 14.5. Điều kiện dừng

Dừng kiểm thử khi phát hiện tài khoản thật ngoài bộ dữ liệu, hệ thống tăng lỗi hoặc độ trễ vượt ngưỡng, MFA notification được gửi tới người dùng không tham gia, request đi tới Identity Provider ngoài scope hoặc xuất hiện dấu hiệu truy cập không được phép. Ghi lại thời điểm, trạng thái và thông báo đầu mối theo Rules of Engagement.

## 15. Ví dụ: login endpoint cho ứng dụng đa tenant

Một ứng dụng quản lý tài liệu phục vụ nhiều doanh nghiệp. Người dùng đăng nhập bằng email và mật khẩu; một số tenant dùng SSO. Sau khi xác thực, ứng dụng tạo session cookie và yêu cầu MFA cho tài khoản có quyền quản trị.

Các điểm cần xác định:

| Thành phần | Thiết kế tham chiếu |
|---|---|
| Password login | POST qua HTTPS, credential trong request body |
| Tenant selection | Xác định theo domain hoặc cấu hình đã đăng ký, xác minh phía server |
| Password verifier | Argon2id hoặc thuật toán phù hợp theo chính sách |
| Enumeration | Phản hồi công khai chung cho thông tin đăng nhập không hợp lệ |
| Rate limit | Kết hợp principal, IP, tenant và tín hiệu thiết bị |
| MFA | Bắt buộc với admin; step-up theo rủi ro cho tài khoản khác |
| SSO | OIDC Authorization Code + PKCE, state và nonce |
| Session | ID mới sau đăng nhập, cookie Secure/HttpOnly/SameSite |
| Recovery | Token một lần, thời hạn ngắn, audit và thu hồi session theo chính sách |
| Logging | Principal tham chiếu, kết quả, request ID; không lưu mật khẩu hoặc token |

Nếu người dùng nhập email thuộc tenant A nhưng cố thay tenant ID trong request thành tenant B, backend phải xác minh domain, issuer và membership theo cấu hình của tenant. Không chấp nhận tenant do client tự chọn nếu danh tính chưa được liên kết hợp lệ.

## 16. Mẫu hồ sơ kiểm soát login endpoint

Mẫu YAML sau minh họa cách mô tả một endpoint đăng nhập. Các giá trị cần được điều chỉnh theo kiến trúc, chính sách và nhà cung cấp danh tính thực tế.

~~~yaml
login_endpoint:
  id: customer-portal-login
  route:
    method: POST
    path: /api/auth/login
    environment: production
    exposure: public
  clients:
    - browser
    - mobile
  authentication:
    primary: password
    password_hashing: argon2id
    mfa:
      required_for:
        - privileged_roles
      risk_based_step_up: enabled
  identity:
    directory: customer_identity_provider
    tenant_resolution: server_verified
    account_enumeration_protection: enabled
  transport:
    https_required: true
    credentials_in_url: false
  abuse_controls:
    rate_limit_by:
      - account
      - source_ip
      - tenant
    progressive_delay: enabled
    permanent_lockout_from_failed_attempts: disabled
    suspicious_login_detection: enabled
  session:
    type: server_side_cookie
    rotate_after_login: true
    cookie:
      secure: true
      http_only: true
      same_site: Lax
    idle_timeout_minutes: 30
    absolute_lifetime_hours: 12
  recovery:
    reset_token_single_use: true
    reset_token_expiry_minutes: 20
    revoke_sessions_after_reset: true
  audit:
    log_result: true
    log_principal_reference: true
    log_password: false
    log_otp: false
    log_session_cookie: false
  ownership:
    asset_owner: customer_portal_team
    identity_owner: identity_platform_team
    review_date: "2026-11-28"
~~~

Các giá trị timeout và thời hạn reset trong ví dụ chỉ để minh họa cấu trúc. Cần chọn theo mức rủi ro, yêu cầu nghiệp vụ, chính sách session và khả năng của nền tảng. Không sao chép cấu hình ví dụ thành mặc định áp dụng cho mọi ứng dụng.

## 17. Chỉ số vận hành và chất lượng kiểm soát

Có thể theo dõi các chỉ số sau:

| Chỉ số | Ý nghĩa |
|---|---|
| Login success/failure rate | Tỷ lệ đăng nhập thành công và thất bại theo endpoint |
| Failed attempts per account | Số lần thử sai theo tài khoản trong cửa sổ thời gian |
| Distinct accounts per source | Số tài khoản được thử từ một nguồn |
| Credential stuffing signal rate | Số cụm hành vi có dấu hiệu sử dụng credential bị lộ |
| MFA challenge completion | Tỷ lệ challenge được hoàn tất và bị từ chối |
| MFA fatigue indicators | Số chuỗi push bị lặp hoặc bị từ chối |
| Account recovery volume | Số yêu cầu reset và thay đổi yếu tố khôi phục |
| Session revocation latency | Thời gian từ quyết định thu hồi tới khi session mất hiệu lực |
| Enumeration consistency | Mức nhất quán của phản hồi cho các trường hợp không xác thực được |
| Audit coverage | Tỷ lệ quyết định đăng nhập có log đầy đủ và an toàn |

Định nghĩa rõ mẫu số, cửa sổ thời gian và cách phân nhóm. Tỷ lệ thất bại cao có thể do người dùng quên mật khẩu, thay đổi thiết bị hoặc sự cố Identity Provider; cần kết hợp nhiều tín hiệu trước khi kết luận có tấn công.

## 18. Sai lầm thường gặp

**Chỉ bảo vệ trang đăng nhập.** API login, SSO callback, MFA và reset password cũng có thể tạo hoặc khôi phục danh tính. Kiểm kê toàn bộ luồng.

**Phân biệt tài khoản tồn tại trong thông báo.** Phản hồi khác nhau giúp kẻ tấn công xây dựng danh sách người dùng. Dùng phản hồi công khai nhất quán và log lý do nội bộ.

**Chỉ rate limit theo IP.** NAT và proxy có thể gom nhiều người dùng hợp lệ; password spraying có thể phân tán nguồn. Kết hợp nhiều tín hiệu.

**Khóa tài khoản vô thời hạn sau vài lần nhập sai.** Kẻ tấn công có thể làm gián đoạn tài khoản người khác. Dùng progressive delay, step-up và quy trình mở khóa có xác minh.

**Lưu mật khẩu bằng hash nhanh.** SHA-256 đơn lẻ không phù hợp để lưu mật khẩu. Dùng password hashing có salt và tham số chi phí phù hợp.

**MFA chỉ là một bước giao diện.** Nếu API challenge không ràng buộc phiên, tài khoản và thời hạn, yếu tố bổ sung có thể bị replay hoặc ghép nhầm.

**Không xoay session sau đăng nhập.** Session ID cũ có thể bị lợi dụng trong session fixation. Tạo session mới sau xác thực và nâng quyền.

**Tin email là định danh duy nhất trong SSO.** Email có thể thay đổi hoặc trùng giữa issuer. Dùng cặp issuer và subject ổn định theo cấu hình.

**Chấp nhận redirect URI quá rộng.** Wildcard hoặc so khớp lỏng có thể tạo open redirect và rò rỉ authorization code. Đăng ký URI chính xác.

**Ghi credential vào log.** Mật khẩu, OTP, cookie, token hoặc URL callback có thể trở thành dữ liệu chiếm tài khoản. Lọc và che thông tin nhạy cảm ở mọi lớp.

**Bỏ qua quy trình recovery.** Kẻ tấn công có thể bỏ qua MFA nếu reset password hoặc thay đổi yếu tố khôi phục yếu hơn đăng nhập chính. Bảo vệ recovery theo mức rủi ro tương đương.

## 19. Quy trình rà soát login endpoint

Một vòng rà soát có thể thực hiện theo trình tự:

1. Thu thập route đăng nhập, API, SSO initiation/callback, MFA, re-authentication và recovery.
2. Xác định client, hostname, môi trường, Identity Provider, tenant và Asset Owner.
3. Vẽ luồng từ client qua edge, login service, directory, MFA và session/token service.
4. Xác minh TLS, cách truyền credential, password hashing và quyền truy cập directory.
5. Kiểm tra account enumeration, rate limit, brute force, credential stuffing và password spraying.
6. Rà soát MFA enrollment, challenge, recovery code và quy trình khôi phục.
7. Kiểm tra session rotation, cookie flags, timeout, logout và thu hồi token.
8. Xác minh OAuth/OIDC state, nonce, issuer, audience, redirect URI và PKCE.
9. Kiểm tra log, cảnh báo, dữ liệu nhạy cảm và khả năng điều tra.
10. Thực hiện kiểm thử bằng tài khoản và dữ liệu đã được phê duyệt.
11. Ghi phát hiện, bằng chứng, Owner, mức ưu tiên và thời hạn khắc phục.
12. Kiểm tra lại sau khi sửa và cập nhật attack surface inventory.

Mỗi login endpoint nên có định danh, chủ sở hữu, môi trường, loại client, phương thức xác thực, chính sách MFA, cơ chế session, giới hạn lưu lượng, phụ thuộc Identity Provider và bằng chứng rà soát. Khi những thông tin này được duy trì cùng inventory, nhóm bảo mật có thể theo dõi điểm vào danh tính và phát hiện thay đổi có thể làm tăng rủi ro chiếm tài khoản.

## Kết luận

Login endpoint là cửa ngõ thiết lập danh tính và thường xuyên chịu các hình thức lạm dụng tự động. Bảo vệ endpoint cần bắt đầu từ inventory đầy đủ các luồng password, SSO, MFA và recovery; sau đó kết hợp xác minh mật khẩu an toàn, phản hồi chống enumeration, rate limit nhiều chiều, MFA chống phishing, session rotation và xác minh OAuth/OIDC chặt chẽ. Log phải đủ để phát hiện và điều tra nhưng không chứa credential. Khi kiểm soát được toàn bộ luồng từ yêu cầu đăng nhập tới session hoặc token, tổ chức có thể giảm nguy cơ chiếm tài khoản và duy trì khả năng truy cập hợp lệ.
