# Kiểm thử luồng xác thực, MFA, khôi phục và đăng xuất

## 1. Mục tiêu kiểm thử

Một luồng đăng nhập không được coi là đúng chỉ vì trình duyệt chuyển tới trang chủ. Hệ thống còn phải xác định đúng người dùng, thực thi đúng bước MFA, xử lý khôi phục mà không tạo đường vượt chính sách và kết thúc phiên trong phạm vi logout đã cam kết.

Trong kiến trúc dùng Keycloak làm nền tảng danh tính tập trung, các kết quả này phụ thuộc đồng thời vào realm, client, authentication flow, required actions, nguồn người dùng và cách ứng dụng quản lý phiên. Bài học hướng dẫn thiết kế kiểm thử chức năng và liên thông cho toàn bộ vòng đời đó, độc lập với ngôn ngữ hoặc framework của ứng dụng.

Sau bài học, người học có thể:

- Chuyển yêu cầu xác thực thành điều kiện kiểm thử quan sát được.
- Thiết kế bộ dữ liệu bao phủ tài khoản, MFA, recovery, phiên và tenant.
- Kiểm tra cả luồng thành công, từ chối, hủy và thử lại.
- Phân biệt khôi phục mật khẩu, thay thế yếu tố MFA và recovery codes.
- Kiểm chứng logout ở ứng dụng, Keycloak, các client khác và dịch vụ sử dụng token.
- Tự động hóa các phần phù hợp mà vẫn giữ một tập kiểm thử trình duyệt thực tế.

Các ví dụ dùng OIDC Authorization Code với PKCE làm luồng chính. Nếu hệ thống có SAML, LDAP hoặc identity brokering, mở rộng ma trận theo các quan hệ đang triển khai. Không coi một lần kiểm thử OIDC thành công là bằng chứng cho mọi protocol và nguồn danh tính.

## 2. Viết hợp đồng hành vi trước khi chạy test

Một yêu cầu như “bật MFA” hoặc “logout tất cả” có thể được hiểu theo nhiều cách. Trước khi viết testcase, làm rõ:

| Quyết định | Ví dụ cần chốt |
| --- | --- |
| Ai phải MFA? | Mọi nhân viên, chỉ nhóm quản trị hay chỉ thao tác nhạy cảm? |
| Khi nào phải MFA lại? | Mỗi phiên mới, sau khoảng thời gian hay khi cần nâng mức xác thực? |
| User chưa đăng ký yếu tố thứ hai | Bắt buộc enrollment, từ chối hay có nhánh onboarding? |
| Mất thiết bị | Recovery codes, quy trình hỗ trợ hay phương án đã được phê duyệt khác? |
| Quên mật khẩu | Có đồng thời reset OTP không? Sau reset có bắt đăng nhập lại không? |
| Logout từ ứng dụng A | Chỉ A hay cả phiên SSO đang gắn với các ứng dụng? |
| Logout mọi thiết bị | Những phiên nào, gồm hay không gồm offline sessions? |
| Token cũ sau logout | Được chấp nhận tới khi hết hạn hay phải bị chặn nhanh hơn? |
| Nguồn danh tính bên ngoài | Phiên ở nhà cung cấp bên ngoài có thuộc phạm vi logout không? |

Ghi cấu hình phiên bản cụ thể làm baseline: Keycloak, client library, flow bindings, client overrides, required actions, OTP policy, timeout, SMTP và logout URLs. Tên tùy chọn hoặc mặc định có thể thay đổi theo phiên bản.

Nếu chưa có hợp đồng cho một hành vi, kết quả quan sát được là dữ liệu cần quyết định, không tự động là PASS. Ví dụ, ứng dụng A xóa cookie nhưng Keycloak còn SSO có thể đúng với “logout riêng A”, nhưng không đáp ứng yêu cầu “kết thúc SSO”.

## 3. Nhìn vòng đời theo trạng thái

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> PrimaryAccepted: Yếu tố đầu hợp lệ
    PrimaryAccepted --> MFARequired: Chính sách yêu cầu MFA
    MFARequired --> Authenticated: Yếu tố bổ sung hợp lệ
    PrimaryAccepted --> Authenticated: Chính sách cho phép hoàn tất
    MFARequired --> Anonymous: Hủy hoặc hết hạn giao dịch
    Authenticated --> Recovery: Quy trình khôi phục được phép
    Anonymous --> Recovery: Quên credentials
    Recovery --> Anonymous: Yêu cầu đăng nhập lại
    Recovery --> Authenticated: Chính sách cho phép tiếp tục
    Authenticated --> LoggedOut: Logout trong phạm vi đã chọn
    LoggedOut --> Anonymous
```

Đây là mô hình kiểm thử, không phải sơ đồ thực thi nội bộ của Keycloak. Điểm quan trọng là mỗi chuyển trạng thái phải có điều kiện. Một test cần kiểm chứng không thể đi từ “mật khẩu đúng” tới “phiên ứng dụng hợp lệ” khi MFA còn bắt buộc chưa hoàn tất.

Các lớp phiên cần được quan sát riêng:

```text
Phiên ứng dụng A
Phiên ứng dụng B
Phiên SSO của Keycloak
Phiên của identity provider bên ngoài nếu có
Access token, refresh token và offline token đã phát hành nếu có
```

Những lớp này liên quan nhưng không phải một đối tượng duy nhất. Việc giao diện A hiện “đã đăng xuất” không tự chứng minh các lớp còn lại đã kết thúc.

## 4. Chuẩn bị môi trường và dữ liệu

### 4.1. Môi trường đại diện

Dùng realm hoặc môi trường thử nghiệm có cấu hình được quản lý, không có dữ liệu người dùng sản xuất. Có thể tạo bản sao cấu hình đã làm sạch, nhưng không mang theo mật khẩu, MFA seed, client secret hoặc phiên thật.

Các thành phần cần có tùy phạm vi:

- Hai ứng dụng mẫu A và B để kiểm tra SSO và logout propagation.
- Một API để kiểm tra hành vi của token cũ và token mới.
- Hộp thư kiểm thử/SMTP sink để nhận liên kết reset và verify email.
- Directory hoặc identity provider thử nghiệm nếu có federation/brokering.
- Kho phiên ứng dụng và cấu hình nhiều replica tương tự môi trường cần bảo đảm.
- Đồng hồ được đồng bộ trên các node liên quan.

Kiểm tra đúng flow đang được bind cho realm và các override tại client. Một flow đã chỉnh nhưng chưa được sử dụng không tạo ra tác động mong đợi. Keycloak cho phép sao chép rồi sửa flow; quản lý flow thử nghiệm có tên và phiên bản rõ ràng để biết đang kiểm tra cấu hình nào. [Authentication flows của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html)

### 4.2. Ma trận tài khoản

| User thử nghiệm | Trạng thái | Mục đích |
| --- | --- | --- |
| `password-only` | Có mật khẩu, chưa có MFA | Kiểm tra yêu cầu enrollment hoặc chính sách miễn MFA |
| `otp-user` | Có TOTP và mật khẩu | Login MFA và lỗi OTP |
| `recovery-user` | Có MFA và recovery codes theo cấu hình | Mất thiết bị, dùng và tái tạo codes |
| `webauthn-user` | Có credential WebAuthn/passkey nếu được hỗ trợ | Login bằng thiết bị và lựa chọn yếu tố |
| `disabled-user` | Bị vô hiệu hóa | Từ chối đăng nhập |
| `locked-user` | Có trạng thái khóa theo chính sách thử nghiệm | Kiểm tra lockout và phục hồi |
| `unverified-user` | Email chưa được xác minh | Required action và luồng email |
| `federated-user` | Đến từ LDAP hoặc broker thử nghiệm | Khác biệt nguồn credentials và reset |
| `tenant-a-user` | Thuộc tenant A | Cách ly danh tính/ứng dụng giữa tenant |

Không cần mọi user cùng có mọi credential. Tài khoản chuyên biệt làm cho điều kiện ban đầu của testcase rõ ràng và giảm xung đột giữa các lần chạy.

### 4.3. Cô lập browser và giao dịch

Dùng browser context mới khi kiểm tra “đăng nhập mới chưa có SSO”. Dùng cùng context có chủ đích khi kiểm tra SSO. Không để cookie từ test trước làm cho một testcase MFA bỏ qua màn hình mà người viết đang chờ.

Nếu testcase tiêu thụ recovery code, đổi mật khẩu hoặc khóa user, phải có cách tạo lại điều kiện ban đầu. Test song song không được cùng sửa một tài khoản, cùng dùng một code hoặc cùng xóa phiên của nhau.

## 5. Kiểm thử luồng xác thực cơ bản

### 5.1. Luồng thành công

Với user hợp lệ và chính sách đã biết, kiểm tra:

1. Ứng dụng bắt đầu authorization request tới issuer đúng.
2. Client ID, redirect URI, PKCE và các tham số liên quan phù hợp cấu hình.
3. Người dùng hoàn tất đúng bước xác thực và required actions.
4. Callback được liên kết với đúng giao dịch; ứng dụng không chấp nhận phản hồi lạ.
5. Code được đổi ở token endpoint của issuer đã cấu hình.
6. ID token được xác minh và ánh xạ đúng danh tính.
7. Phiên ứng dụng và quyền ban đầu đúng với user, client và tenant.

Discovery của Keycloak cung cấp các endpoint OIDC theo realm. Dùng metadata và cấu hình client đã được tin cậy để đối chiếu, thay vì cố định URL từ môi trường cũ. [Các endpoint OIDC của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers)

Kết quả cần gồm định danh chủ thể đã được xác minh, không chỉ tên hiển thị trên trang. Hai tài khoản có thể có cùng tên hiển thị.

### 5.2. Luồng từ chối và gián đoạn

| Trường hợp | Điều cần chứng minh |
| --- | --- |
| Mật khẩu sai | Không tạo phiên ứng dụng đã xác thực |
| User không tồn tại | Không cấp quyền truy cập; thông báo tuân thủ chính sách tránh lộ danh tính |
| User disabled | Không đi qua nhánh đăng nhập mới như user enabled |
| Client/redirect không hợp lệ | Không cấp code tới địa chỉ ngoài hợp đồng |
| State hoặc PKCE sai | Không hoàn tất giao dịch |
| Người dùng hủy | Không để phiên ứng dụng ở trạng thái đã xác thực một phần |
| Giao dịch hết hạn | Không tiếp tục dùng dữ liệu giao dịch cũ |
| Callback bị xử lý lại | Không dùng lại code như một giao dịch mới |
| Chuyển realm/tenant ngoài quyền | Không nhầm danh tính hoặc cấp quyền chéo |

Lockout cần kiểm tra bằng tài khoản và ngưỡng thử nghiệm được kiểm soát. Ghi số lần thử để không vô tình làm cho testcase sau thất bại do tài khoản đã bị khóa từ testcase trước.

### 5.3. Required actions

Kiểm tra các bước như cập nhật mật khẩu tạm thời, xác minh email hoặc đăng ký OTP nếu cấu hình yêu cầu. Xác nhận ứng dụng chưa được coi là hoàn tất đăng nhập trước khi những bước bắt buộc hoàn tất.

Thử hủy, nhập dữ liệu không hợp lệ, hết hạn link và mở link bằng ngữ cảnh khác theo chính sách. Required action là một phần của hành vi xác thực, không chỉ màn hình phụ cần tự động bấm qua.

## 6. Kiểm thử MFA và enrollment

### 6.1. Tách enrollment khỏi login

| Nhóm kiểm thử | Điều kiện đầu | Kết quả chính |
| --- | --- | --- |
| Enrollment | Chưa có yếu tố yêu cầu | Đăng ký và xác minh credential đúng trước khi hoàn tất |
| Login bằng MFA đã có | Có credential hợp lệ | Yếu tố bổ sung được yêu cầu và kiểm tra đúng |
| Thay thế/xóa yếu tố | Có phiên hoặc credential hiện tại | Thực thi chính sách xác minh lại và quyền quản trị |
| Mất yếu tố | Không dùng được thiết bị chính | Chỉ đi qua recovery path được phép |

Test user chưa có OTP trong flow conditional cần đặc biệt cẩn thận. Một điều kiện “user đã có credential” có thể dẫn tới hành vi khác với “mọi user phải đăng ký MFA”. Kiểm tra yêu cầu nghiệp vụ bằng cả user đã đăng ký và user chưa đăng ký.

### 6.2. TOTP

TOTP phụ thuộc shared secret, thời gian và tham số thuật toán. Test generator phải dùng cùng thuật toán, số chữ số, period và cửa sổ chấp nhận đã được cấu hình; kiểm soát sai lệch đồng hồ trước khi quy lỗi cho flow. [TOTP, RFC 6238](https://www.rfc-editor.org/rfc/rfc6238.html)

| Tình huống TOTP | Kỳ vọng cần xác định |
| --- | --- |
| Mã hợp lệ trong cửa sổ chấp nhận | Hoàn tất bước OTP |
| Mã sai | Không vượt qua MFA |
| Mã ngoài cửa sổ cho phép | Bị từ chối |
| Nhập thiếu/thừa ký tự | Xử lý lỗi có kiểm soát |
| Hủy ở bước OTP | Không tạo phiên ứng dụng đầy đủ |
| Thử trực tiếp callback khi chưa OTP | Không nhận quyền như đã hoàn tất MFA |
| Dùng lại mã đã thành công | Theo đúng chính sách Reusable code của phiên bản/cấu hình |
| Mất kết nối hoặc reload | Không để trạng thái xác thực bị trộn giữa giao dịch |

Keycloak có tùy chọn Reusable code trong OTP policy ở các phiên bản tài liệu hiện hành. Do đó cần đọc cấu hình và thử hành vi thực tế, không chỉ dựa vào tên “one-time password” để đặt kỳ vọng cho mọi bản triển khai. [OTP policy của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html)

Trong tự động hóa, có thể dùng thư viện TOTP được duy trì với seed của tài khoản thử nghiệm. Không ghi seed hoặc ảnh QR enrollment vào log và screenshot chung. Tránh tạo mã ở sát ranh giới period rồi để giao diện xử lý quá lâu; nếu cần thử ranh giới thời gian, đó phải là một testcase riêng có điều kiện rõ ràng.

### 6.3. WebAuthn và passkey nếu có

Kiểm tra ít nhất credential hợp lệ, người dùng hủy, credential không tồn tại, yêu cầu user verification và hành vi thiết bị không đáp ứng chính sách. Origin/RP ID cần khớp môi trường thực tế, nhất là khi chạy qua domain hoặc proxy khác.

Authenticator ảo giúp chạy hồi quy tự động nhưng không thay thế toàn bộ kiểm thử thiết bị thực. Các hành vi mở khóa thiết bị, đồng bộ passkey và giao diện chọn credential có thể khác nhau giữa nền tảng.

Không suy rằng mọi cách đăng nhập passwordless đều đạt cùng mức xác thực với mọi cấu hình MFA. Nếu ứng dụng yêu cầu một mức cụ thể, kiểm chứng chính sách flow và claim/mức xác thực theo hợp đồng đã thiết kế.

### 6.4. SSO và nâng mức xác thực

Đăng nhập A với một mức xác thực, sau đó mở B trong cùng browser context. Kiểm tra B có được dùng SSO hay phải yêu cầu thêm bước theo chính sách.

Nếu ứng dụng có thao tác nhạy cảm cần xác thực lại, kiểm tra cả phiên đã đủ mới và phiên không còn đủ mới. Đừng chỉ xác nhận có màn hình OTP; xác nhận thao tác nhạy cảm bị chặn trước khi yêu cầu bổ sung hoàn tất và kết quả xác thực mới được ứng dụng kiểm chứng.

## 7. Kiểm thử khôi phục credentials

### 7.1. Khôi phục mật khẩu qua email

Một chuỗi kiểm thử đầy đủ gồm:

1. Bắt đầu từ đúng luồng ứng dụng/Keycloak được hỗ trợ.
2. Yêu cầu khôi phục bằng tài khoản thử nghiệm.
3. Kiểm tra email được gửi tới địa chỉ đúng, với domain và scheme công khai đúng.
4. Mở liên kết của đúng lần yêu cầu.
5. Đặt mật khẩu theo password policy.
6. Xác minh mật khẩu mới và hành vi của mật khẩu cũ trên lần đăng nhập mới.
7. Kiểm tra required actions, OTP và trạng thái phiên sau reset theo baseline.

Không chỉ test email được tạo. Domain nội bộ trong link, chứng chỉ lỗi hoặc đường dẫn đi qua proxy sai có thể khiến người dùng không hoàn tất recovery dù SMTP đã gửi thành công.

### 7.2. Các trường hợp từ chối

| Trường hợp | Điều cần kiểm chứng |
| --- | --- |
| User/email không tồn tại | Phản hồi phù hợp chính sách không làm lộ thông tin ngoài mức được phép |
| Link bị sửa | Không thực hiện reset |
| Link hết hạn | Không thay đổi credentials; người dùng có đường yêu cầu mới |
| Link đã được dùng | Không dùng lại để thực hiện thêm reset ngoài vòng đời cho phép |
| Link của user A mở khi đang có phiên B | Không đổi nhầm tài khoản hoặc âm thầm nhập hai ngữ cảnh |
| Nhiều yêu cầu reset | Xác định link nào còn dùng được theo chính sách, không giả định tất cả bị hủy tự động |
| Mật khẩu mới không đạt policy | Không hoàn tất cập nhật |
| SMTP không khả dụng | Không báo sai rằng credentials đã được đổi |
| User LDAP/broker | Thực hiện đúng khả năng và nguồn có thẩm quyền của nguồn danh tính |

Timing và nội dung phản hồi liên quan user enumeration cần được đánh giá theo chính sách sản phẩm. Không kết luận “không lộ user” chỉ vì hai thông báo trông giống nhau trong một lần thử; đường gửi email và phản hồi có thể khác nhau.

### 7.3. Reset password có thể ảnh hưởng OTP và phiên

Reset Credentials flow và cấu hình Send Reset Email của Keycloak có thể điều khiển việc yêu cầu cấu hình lại OTP và việc đăng nhập lại sau reset. Hành vi có thể khác giữa user nội bộ, user federated, cùng browser và browser khác. Phải đưa những lựa chọn đó vào testcase thay vì giả định reset chỉ đổi một mật khẩu. [Reset Credentials flow của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html)

Kiểm tra riêng:

- Credentials nào đã thay đổi hoặc bị yêu cầu cấu hình lại?
- Phiên đang có của user còn hoạt động tới mức nào?
- Người dùng có cần xác thực lại trước khi quay về ứng dụng không?
- Quyền của user có giữ đúng, không tăng ngoài dự kiến không?
- Một link recovery có tạo đường bỏ qua yêu cầu MFA mà tổ chức không chấp nhận không?

Không coi “đổi mật khẩu thành công” là bằng chứng mọi phiên và token cũ đã bị thu hồi. Đó là yêu cầu cần được thiết kế và kiểm thử riêng.

### 7.4. Recovery codes và mất thiết bị

Recovery codes là một cơ chế dự phòng cho yếu tố MFA theo flow được cấu hình; chúng khác email reset password. Tài liệu Keycloak mô tả các code có thứ tự và sử dụng một lần. Khi kiểm thử, chọn code theo quy tắc mà phiên bản yêu cầu, không giả định mọi code chưa dùng đều được chấp nhận ở mọi thời điểm. [Recovery Codes của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html)

Các testcase cần có:

- Enrollment recovery codes hoàn tất và người dùng xác nhận đã lưu theo flow.
- Code hợp lệ cho phép đi qua nhánh dự phòng được chỉ định.
- Code đã tiêu thụ không được dùng lại.
- Code sai, sai thứ tự nếu áp dụng, hoặc không thuộc user không được chấp nhận.
- Tái tạo bộ code mới làm bộ cũ được xử lý theo đúng chính sách.
- Hết code hoặc mất toàn bộ phương án dự phòng đưa người dùng tới quy trình hỗ trợ đã định.

Không đưa danh sách recovery codes vào artifact kiểm thử chung. Hệ thống test chỉ nên biết code nào đã được tạo/tiêu thụ trong kho dữ liệu thử nghiệm được bảo vệ.

Nếu quy trình hỗ trợ xóa hoặc thay thế yếu tố, kiểm tra danh tính người yêu cầu, quyền của nhân viên hỗ trợ, audit và yêu cầu enrollment lại. Một thao tác quản trị thành công về kỹ thuật chưa chứng minh quy trình phục hồi danh tính đủ chặt chẽ.

## 8. Kiểm thử đăng xuất theo từng phạm vi

### 8.1. Bắt đầu từ hai ứng dụng và hai thiết bị

Chuẩn bị:

```text
Browser context 1:
    Ứng dụng A có phiên
    Ứng dụng B có phiên SSO liên quan

Browser context 2:
    User có một phiên độc lập khác

API client thử nghiệm:
    Đang giữ access token trước logout
```

Cách bố trí này giúp phân biệt logout một phiên SSO với logout mọi thiết bị. Nếu chỉ mở một tab, khó phát hiện ứng dụng B vẫn giữ phiên cục bộ.

### 8.2. Local logout của ứng dụng

Kiểm tra cookie/phiên cục bộ của A đã được vô hiệu hóa ở phía server theo thiết kế, các route được bảo vệ yêu cầu xác thực và API của A không chỉ dựa vào giao diện đã ẩn.

Thử mở lại A khi SSO Keycloak vẫn còn. Nếu tự đăng nhập lại là hành vi dự kiến của local logout, ghi rõ điều đó. Nếu sản phẩm yêu cầu đăng nhập lại bằng credentials, local logout đơn thuần chưa đáp ứng.

Nút Back có thể hiển thị trang từ browser cache mà không tạo request mới. Tách việc nhìn thấy ảnh trang cũ với khả năng thực hiện request được bảo vệ; dữ liệu nhạy cảm trong cache cũng cần kiểm tra theo chính sách sản phẩm.

### 8.3. RP-Initiated Logout của OIDC

OIDC định nghĩa cách ứng dụng yêu cầu nhà cung cấp danh tính kết thúc phiên. Các tham số như `id_token_hint`, `post_logout_redirect_uri` và `state` phục vụ những mục đích khác nhau; URI sau logout phải thuộc hợp đồng đã đăng ký. [OIDC RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html)

Mẫu tham số minh họa trước URL-encode:

```text
end_session_endpoint = giá trị từ discovery của issuer tin cậy
id_token_hint = <ID_TOKEN_PHU_HOP_VOI_PHIEN>
post_logout_redirect_uri = https://portal.example.com/signed-out
state = <GIA_TRI_LIEN_KET_GIAO_DICH_LOGOUT>
```

Không thay ID token hint bằng access token. Không tái sử dụng dữ liệu giao dịch login một cách tùy ý cho logout. Thư viện cần xử lý đúng dữ liệu liên kết và cấu hình phiên bản.

Kiểm tra:

- Request tới endpoint đúng realm và đúng phiên cần kết thúc.
- Post-logout redirect hợp lệ được xử lý theo cấu hình.
- Redirect không được phép không trở thành open redirect.
- Hành vi có/không có hint hoặc có trang xác nhận phù hợp baseline của phiên bản.
- Sau khi logout, một lần xác thực lại phản ánh đúng trạng thái SSO.
- Ứng dụng không tiếp tục giữ phiên cục bộ đã bị yêu cầu kết thúc.

### 8.4. Back-channel logout

Back-channel logout dùng thông điệp từ nhà cung cấp danh tính tới endpoint của ứng dụng, giúp kết thúc phiên cục bộ mà không chỉ phụ thuộc việc trình duyệt tải các trang logout. Ứng dụng phải xác minh logout token và xác định đúng phiên/subject cần kết thúc. [OIDC Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html)

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Logout token hợp lệ cho phiên đang có | Phiên đích tại ứng dụng bị vô hiệu hóa |
| Chữ ký, issuer hoặc audience không hợp lệ | Không xóa phiên dựa trên thông điệp giả |
| Dữ liệu phiên/subject không khớp | Không đăng xuất nhầm user |
| Thông điệp lặp hoặc phát lại | Xử lý theo yêu cầu chống replay và tính lặp an toàn của ứng dụng |
| Endpoint tạm lỗi hoặc timeout | Có bằng chứng quan sát và hành vi phục hồi theo thiết kế |
| Ứng dụng nhiều replica | Mọi request tới phiên đã kết thúc đều bị chặn theo cam kết |

Không chỉ assert Keycloak gửi HTTP request; assert phiên của B thực sự bị vô hiệu hóa. Ngược lại, một log “logout received” trong B chưa chứng minh kho phiên chia sẻ đã cập nhật.

### 8.5. Front-channel logout

Front-channel logout phụ thuộc trình duyệt và khả năng tải tài nguyên/endpoint liên quan. Kiểm tra trên các trình duyệt được hỗ trợ và chính sách cookie thực tế; thử trường hợp không tải được một ứng dụng hoặc bị chặn trong ngữ cảnh nhúng. [OIDC Front-Channel Logout](https://openid.net/specs/openid-connect-frontchannel-1_0.html)

Không dùng một lần chạy trên trình duyệt cho phép mọi cookie để chứng minh mọi người dùng đều nhận logout đồng bộ. Cần ghi rõ những giới hạn do cơ chế và môi trường hỗ trợ.

### 8.6. Access token, refresh token và offline sessions

Kiểm tra từng loại credentials sau logout:

| Đối tượng | Câu hỏi kiểm thử |
| --- | --- |
| Phiên ứng dụng | Request mới dùng cookie cũ còn được chấp nhận không? |
| Phiên SSO | Có thể đăng nhập lại mà không xác thực theo yêu cầu không? |
| Refresh token gắn phiên online | Còn đổi lấy token mới được không khi phiên liên quan đã kết thúc? |
| Access token đã phát hành | API xác minh cục bộ còn chấp nhận tới khi hết hạn hay có cơ chế thu hồi bổ sung? |
| Offline token/session | Phạm vi logout đang kiểm thử có tác động tới nó không? |

JWT access token được resource server xác minh cục bộ có thể còn dùng được tới khi hết hạn nếu không có cơ chế kiểm tra trạng thái/thu hồi bổ sung. Vì vậy phải viết tiêu chí theo thiết kế. Nếu yêu cầu là thu hồi truy cập tức thời, chỉ chứng minh SSO session biến mất là chưa đủ.

Offline sessions có vòng đời riêng; không mặc định logout thông thường đã thu hồi chúng. Đưa thao tác thu hồi và trường hợp offline access vào bộ test nếu sản phẩm sử dụng khả năng đó.

## 9. Mở rộng cho SAML và identity brokering

### 9.1. SAML

Nếu có client SAML, kiểm tra đăng nhập, xác minh assertion, SessionIndex/NameID theo hợp đồng, các binding được dùng và Single Logout. Phản hồi logout cần được kiểm chứng cùng cấu hình chữ ký, issuer, destination và quan hệ request/response phù hợp. [SAML Profiles 2.0, Single Logout](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf)

Không coi endpoint OIDC logout là bài kiểm thử đủ cho SAML SLO. Một hệ thống có thể hỗ trợ đăng nhập SAML nhưng chưa phối hợp kết thúc phiên ứng dụng đúng.

### 9.2. Nhà cung cấp danh tính bên ngoài

Khi Keycloak broker tới một IdP khác, kiểm tra hai quan hệ: ứng dụng–Keycloak và Keycloak–IdP. Tại mỗi bước, xác định bên nào thực thi MFA và phiên nào được sử dụng lại.

Sau logout Keycloak, IdP bên ngoài có thể vẫn có phiên và cho phép đăng nhập lại nhanh. Đó có thể là hành vi đúng hoặc không đạt yêu cầu, tùy phạm vi logout đã chốt. Không khẳng định người dùng đã bị buộc nhập lại credentials chỉ từ việc màn hình Keycloak hiện thông báo logout.

Với user LDAP, recovery mật khẩu hoặc yếu tố có thể phụ thuộc quyền ghi và chế độ federation. Kiểm tra bằng user của đúng nguồn; testcase chỉ dùng user cục bộ không bao phủ những khác biệt này.

## 10. Thiết kế testcase có điều kiện đầu và hậu điều kiện

Một testcase nên có cấu trúc:

```text
ID: MFA-LOGIN-REQUIRED
Mục tiêu: Không hoàn tất login trước yếu tố thứ hai bắt buộc
Baseline: Flow/version/config tham chiếu được xác định
Điều kiện đầu:
    user đã có OTP
    chính sách yêu cầu MFA cho client đang thử
    browser context không có SSO
Thao tác:
    bắt đầu login, nhập mật khẩu đúng
    quan sát trạng thái trước OTP
    nhập OTP hợp lệ
Kỳ vọng:
    trước OTP chưa có phiên ứng dụng đủ quyền
    sau OTP tạo đúng phiên và đúng danh tính
Bằng chứng:
    các mốc giao dịch và kết quả đã làm sạch dữ liệu nhạy cảm
Dọn dữ liệu:
    kết thúc phiên do testcase tạo
```

Ví dụ Gherkin độc lập với công cụ:

```gherkin
Scenario: Không cấp truy cập khi người dùng hủy MFA bắt buộc
  Given người dùng thử nghiệm đã có yếu tố OTP
  And client yêu cầu MFA trong một phiên đăng nhập mới
  And trình duyệt chưa có phiên SSO
  When người dùng nhập đúng mật khẩu
  And hủy bước xác minh OTP
  Then ứng dụng không tạo phiên đã xác thực đầy đủ
  And yêu cầu tới chức năng được bảo vệ vẫn bị từ chối
```

Kỳ vọng phải đo bằng trạng thái và hành vi được bảo vệ. Không chỉ assert một chuỗi chữ trong giao diện vì theme, ngôn ngữ hoặc cách diễn đạt có thể thay đổi mà chính sách không đổi.

## 11. Tự động hóa và quản lý tính ổn định

### 11.1. Kết hợp nhiều lớp kiểm thử

| Lớp | Phù hợp để kiểm tra |
| --- | --- |
| Kiểm tra cấu hình | Flow binding, required actions, redirect và chính sách MFA/logout dự kiến |
| Kiểm thử giao thức/API | Token validation, lỗi tham số, logout token và quản lý phiên phía ứng dụng |
| Kiểm thử trình duyệt | Cookie, redirect, nhập credentials, MFA UI, email và logout qua browser |
| Kiểm thử thiết bị thực | WebAuthn/passkey và hành vi nền tảng không được mô phỏng đầy đủ |
| Kiểm thử liên thông | Nhiều ứng dụng, nhiều replica, LDAP/broker và sự cố phụ thuộc |

Lấy token bằng client credentials hoặc một grant khác không chứng minh Browser flow và MFA đã chạy. Admin API có thể chuẩn bị dữ liệu thử nghiệm; không dùng nó để bỏ qua chính hành vi đăng nhập cần kiểm chứng.

### 11.2. Tránh testcase chập chờn

- Tạo browser context và tài khoản riêng khi cần cô lập.
- Chờ theo điều kiện quan sát được với timeout hữu hạn, thay vì sleep cố định dài.
- Với email, dùng ID/ngữ cảnh của lần yêu cầu, không chọn bừa email mới nhất trong hộp thư chung.
- Với TOTP, kiểm soát period và trường hợp reuse, không cho test song song tiêu thụ cùng điều kiện một cách ngẫu nhiên.
- Với recovery codes, theo dõi dữ liệu dùng một lần của từng testcase.
- Với logout propagation, đo thời gian tới khi phiên bị chặn và so với cam kết đã định.
- Dọn phiên và dữ liệu do lần chạy tạo, trong đúng phạm vi môi trường thử nghiệm.

Khi cần thử timeout hoặc link hết hạn, dùng cấu hình thời hạn thử nghiệm phù hợp và một bài test dành riêng. Không thay clock cả cluster hoặc tắt xác minh thời hạn chỉ để rút ngắn test.

### 11.3. Artifact không làm lộ credentials

Trình duyệt, video và trace có thể ghi lại mật khẩu, code, email link, QR OTP hoặc recovery codes. Cấu hình che dữ liệu và giới hạn lưu trữ ngay từ đầu. Đừng đợi tới khi test lỗi mới phát hiện các artifact đã được tải lên nơi chia sẻ rộng.

Báo cáo nên giữ ID testcase, version, điều kiện đầu, mốc thời gian, kết quả và correlation ID không nhạy cảm. Không cần lưu token thật để chứng minh token request thành công.

## 12. Kiểm thử lỗi phụ thuộc và khả năng phục hồi

Trên môi trường thử nghiệm, bổ sung các tình huống có phạm vi:

| Sự cố | Điều cần quan sát |
| --- | --- |
| SMTP không gửi được | Recovery không bị báo hoàn tất sai; có log/sự kiện phù hợp |
| LDAP/IdP bên ngoài không khả dụng | Thất bại theo chính sách, không đăng nhập nhầm nguồn danh tính |
| Replica ứng dụng thay đổi giữa redirect và callback | Giao dịch vẫn được đối chiếu đúng hoặc bị từ chối có kiểm soát |
| Một node khởi động lại | Không tạo phiên thiếu MFA hoặc dùng lại giao dịch không hợp lệ |
| Backchannel endpoint lỗi | Logout propagation có tín hiệu lỗi và hành vi phù hợp thiết kế |
| Token endpoint timeout | Không retry mù authorization code một lần để che lỗi |
| Sai lệch thời gian | TOTP/token được xử lý theo chính sách; không tăng cửa sổ vô hạn |

Không cần gây mọi sự cố trong mỗi lần CI. Chọn tập nhỏ cho hồi quy thường xuyên và tập rộng hơn cho nâng cấp hoặc thay đổi flow, thời hạn, federation, logout hay topology triển khai.

## 13. Báo cáo và tiêu chí chấp nhận

Mỗi kết quả cần phân biệt:

- **PASS:** điều kiện đầu đúng và các kỳ vọng đã được chứng minh.
- **FAIL:** hành vi quan sát không đạt một kỳ vọng đã định nghĩa.
- **BLOCKED:** phụ thuộc hoặc dữ liệu thiếu khiến chưa kiểm chứng được.
- **NOT APPLICABLE:** khả năng không nằm trong phạm vi triển khai đã ghi rõ.

Không chuyển BLOCKED thành PASS vì trang đăng nhập xuất hiện được. Không đánh dấu NOT APPLICABLE cho một nhánh recovery mà người dùng thực tế có thể truy cập.

Một báo cáo chấp nhận nên chỉ ra cấu hình và phiên bản đã kiểm tra, các luồng quan trọng đạt yêu cầu, lỗi còn tồn tại và giới hạn. Ví dụ: “Logout SSO và back-channel tới A/B đạt trong ngưỡng đã định; offline sessions chưa nằm trong lần kiểm thử” cụ thể hơn “logout hoạt động”.

Các điều kiện tối thiểu nên bao gồm đúng danh tính/tenant, không vượt MFA bắt buộc, recovery không chấp nhận dữ liệu hết hiệu lực, không open redirect sau logout và các phiên/token được xử lý đúng phạm vi cam kết.

## 14. Bài thực hành

Thiết kế một realm thử nghiệm với hai client A/B, một user có OTP, một user chưa có OTP và một user có recovery codes. Chốt trước hợp đồng MFA, reset và logout của môi trường.

Thực hiện:

1. Login mới bằng user có OTP; chứng minh chưa được truy cập trước khi OTP hoàn tất.
2. Login bằng user chưa có OTP; đối chiếu enrollment với chính sách thực sự yêu cầu.
3. Thử OTP sai và hủy bước MFA; xác nhận không tạo phiên đầy đủ.
4. Khôi phục mật khẩu qua email thử nghiệm, dùng lại link và kiểm tra hành vi OTP/phiên sau reset.
5. Dùng recovery code phù hợp rồi thử dùng lại code đó.
6. Mở A/B trong cùng SSO context, thêm một context độc lập rồi thực hiện logout trong phạm vi đã chọn.
7. Kiểm tra cookie/phiên ứng dụng, SSO, refresh và access token cũ riêng biệt.
8. Ghi kết quả theo PASS/FAIL/BLOCKED với bằng chứng đã làm sạch credentials.

Bài thực hành đạt yêu cầu khi người học giải thích được chính sách nào đã được thực thi ở mỗi bước, trạng thái nào còn tồn tại sau recovery/logout và phần nào chưa được kiểm chứng. Đây là cơ sở để thay đổi flow hoặc nâng cấp Keycloak mà vẫn biết hệ thống giữ đúng cam kết với người dùng.
