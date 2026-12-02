# Quên mật khẩu và gửi liên kết đặt lại

Quy trình quên mật khẩu cho phép người dùng đặt một mật khẩu mới khi không còn biết mật khẩu hiện tại. Với Keycloak, đường tự phục vụ thường bắt đầu từ liên kết **Forgot Password?**, gửi một email chứa quyền thực hiện hành động khôi phục và tiếp tục trong flow được cấu hình.

Một hệ thống hỗ trợ cũng có thể yêu cầu Keycloak gửi email để user thực hiện **Update Password**. Hai đường có những điểm chọn flow, quyền gọi và thời hạn liên quan khác nhau. Cần phân biệt chúng để tránh gửi sai tài khoản, tạo redirect không mong muốn hoặc tưởng rằng email đã gửi đồng nghĩa mật khẩu đã đổi.

Bài học tập trung vào quản trị và tích hợp HTTP chung, không phụ thuộc Java, Spring hoặc framework ứng dụng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Bật và kiểm tra đường quên mật khẩu tự phục vụ của realm.
- Chuẩn bị email, hostname công khai và Reset credentials flow.
- Gửi email Update Password bằng Admin Console hoặc Admin REST API.
- Thiết kế thời hạn, địa chỉ quay về và thông báo chống dò tài khoản.
- Kiểm tra tác động lên MFA, phiên và user từ nguồn bên ngoài.
- Kiểm thử liên kết hết hạn, sử dụng lại, gửi nhiều lần và lỗi chuyển phát.

## 2. Phân biệt các thao tác liên quan mật khẩu

| Thao tác | Ai khởi động | Điều xảy ra |
| --- | --- | --- |
| Forgot password | Người dùng chưa đăng nhập | Đi vào quy trình Reset credentials tự phục vụ |
| Email chứa Update Password action | Quản trị viên hoặc backend có quyền | Gửi quyền thực hiện các action được chọn tới email của user |
| Gán required action Update Password | Quản trị viên/chính sách | User phải thực hiện action trong một ngữ cảnh phù hợp; không đồng nghĩa email tự được gửi |
| Đặt/reset mật khẩu trực tiếp | Tác nhân quản trị có quyền | Ghi mật khẩu mới theo API/giao diện tương ứng |
| Đổi mật khẩu khi còn đăng nhập | Người dùng đang quản lý tài khoản | Cập nhật credential theo chính sách tái xác thực và quản lý tài khoản |

Trong phạm vi bài này, mục tiêu là **gửi liên kết để chính user đặt mật khẩu mới**. Không cần nhân viên hỗ trợ biết mật khẩu mới hoặc gửi một mật khẩu tạm qua chat chỉ để giải quyết trường hợp có thể dùng action email phù hợp.

Việc tắt Forgot password điều khiển đường tự phục vụ tương ứng. Nó không tự thay thế phân quyền cho mọi API quản trị có thể gửi action email hoặc sửa credential.

## 3. Luồng quên mật khẩu tự phục vụ

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Browser
    participant KC as Keycloak
    participant M as Hệ thống email
    U->>B: Chọn Quên mật khẩu
    B->>KC: Bắt đầu Reset credentials
    U->>KC: Nhập username/email theo giao diện
    KC->>KC: Xác định tài khoản và chính sách
    KC->>M: Gửi email tới địa chỉ tài khoản nếu đủ điều kiện
    KC-->>B: Thông báo phù hợp, không tiết lộ không cần thiết
    M-->>U: Email chứa liên kết có thời hạn
    U->>KC: Mở liên kết
    KC->>KC: Kiểm tra quyền hành động và ngữ cảnh
    KC-->>U: Yêu cầu mật khẩu mới và bước liên quan
    U->>KC: Gửi mật khẩu mới
    KC->>KC: Kiểm tra chính sách, cập nhật credential
    KC-->>B: Kết quả và hành vi tiếp theo theo cấu hình
```

Có nhiều mốc khác nhau:

```text
Yêu cầu reset được tiếp nhận
Email được hệ thống gửi chấp nhận
Email tới hộp thư
User mở liên kết
Credential được cập nhật thành công
User đăng nhập lại hoặc tiếp tục theo chính sách
```

Không gộp các mốc này thành một trạng thái “đã reset” ngay khi gửi email.

## 4. Bật Forgot password và chuẩn bị realm

Trong Admin Console, đường cấu hình thường là:

```text
Realm settings → Login → Forgot password → On
```

Sau đó liên kết quên mật khẩu xuất hiện trong giao diện đăng nhập hỗ trợ. Cần kiểm tra theme tùy chỉnh có hiển thị đúng chức năng.

Tiếp tục xác nhận:

- Realm được chọn là realm thật sự phục vụ user/client mục tiêu.
- Reset credentials binding trỏ tới flow đúng.
- Required action Update Password đang được bật khi quy trình cần sử dụng.
- Chính sách mật khẩu phù hợp và có thể đáp ứng.
- User có email và loại nguồn user cho phép quy trình đã thiết kế.
- Email của realm đã hoạt động.

Keycloak mô tả việc bật Forgot password, cấu hình email và sử dụng username/email để bắt đầu khôi phục. [Hướng dẫn Forgot password của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#enabling-forgot-password).

### 4.1. Binding khác bật tính năng

Tạo một flow `reset-credentials-training-v1` chưa làm nó được sử dụng. Cần gắn vào **Reset credentials flow** của realm theo cấu hình được hỗ trợ.

Ngược lại, bật Forgot password chưa chứng minh flow tùy chỉnh đúng. Nếu flow bỏ bước chứng minh quyền kiểm soát tài khoản, một liên kết có thể dẫn tới quy trình yếu hơn mục tiêu bảo mật.

### 4.2. Kiểm tra các loại tài khoản

User nội bộ, user LDAP và user chỉ đăng nhập qua IdP có thể không có cùng khả năng cập nhật mật khẩu tại Keycloak.

Không tạo một mật khẩu local ngoài chính sách chỉ để làm flow thành công cho user được quản lý hoàn toàn ở nguồn khác. Cần xác định credential thuộc hệ thống nào và nơi nào được phép thay đổi nó.

## 5. Chuẩn bị chuyển phát email và địa chỉ công khai

### 5.1. Email của realm

Trong khu vực Email của Realm settings, cấu hình các thông tin theo dịch vụ chuyển phát:

| Nhóm | Nội dung cần kiểm tra |
| --- | --- |
| Địa chỉ gửi | From, tên hiển thị và các địa chỉ liên quan nếu sử dụng |
| Máy chủ | Host, port và cơ chế bảo mật kết nối |
| Xác thực | Tài khoản/credential gửi email được bảo vệ |
| Kết nối | DNS, firewall và khả năng truy cập từ môi trường chạy Keycloak |
| Nhận thư | Spam/quarantine, chính sách domain và địa chỉ người dùng |

Không đưa mật khẩu SMTP vào source control, ảnh chụp màn hình hoặc ví dụ tài liệu thật. Một email thử gửi được giúp xác nhận kết nối, nhưng vẫn cần thử email reset đầy đủ với user thử nghiệm.

### 5.2. Public hostname ảnh hưởng liên kết

Email cần chứa địa chỉ Keycloak mà user truy cập được, với HTTPS và hostname đúng. Không để link trỏ tới hostname container, cổng nội bộ hoặc một host do request tùy ý đưa vào.

Cấu hình hostname và proxy phải nhất quán để Keycloak tạo endpoint công khai phù hợp. Đây cũng là biện pháp quan trọng trước nguy cơ tạo liên kết khôi phục sai domain. [Tài liệu hostname của Keycloak](https://www.keycloak.org/server/hostname).

### 5.3. Email là một kênh khôi phục có giá trị bảo mật

Một liên kết reset có thể cho phép thay credential. Ai kiểm soát email hoặc bản sao liên kết có thể sử dụng quyền đó trong phạm vi token/flow cho phép.

Cần xem việc thay email, xác minh email và quyền truy cập mailbox là một phần của mô hình bảo vệ tài khoản. Không xem email reset như một thông báo vô hại có thể chuyển tiếp cho bất kỳ ai.

## 6. Trải nghiệm người dùng khi quên mật khẩu

Một thông báo công khai phù hợp có thể là:

```text
Nếu thông tin khớp với tài khoản đủ điều kiện,
chúng tôi sẽ gửi hướng dẫn khôi phục tới địa chỉ đã đăng ký.
```

Thông báo không nên xác nhận trực tiếp một email tồn tại, tài khoản bị vô hiệu hóa hay user chỉ dùng một IdP cụ thể khi điều đó làm lộ thông tin không cần thiết.

Sau khi nhận email, user cần:

1. Kiểm tra domain gửi và địa chỉ liên kết phù hợp với hệ thống.
2. Mở link trong thời hạn.
3. Nhập mật khẩu mới trên trang Keycloak thật.
4. Hoàn tất những bước khác mà flow thực sự yêu cầu.
5. Đăng nhập lại hoặc tiếp tục theo hành vi được cấu hình.

Nhân viên hỗ trợ không cần yêu cầu user gửi mật khẩu mới hoặc chuyển tiếp nguyên liên kết reset để chứng minh đã nhận email.

### 6.1. Mở trực tiếp từ ứng dụng

Ngoài liên kết trên trang đăng nhập, Keycloak có đường bắt đầu Reset credentials được tài liệu hóa cho tích hợp OIDC, sử dụng phần cuối `forgot-credentials` thay cho `auth` trong ngữ cảnh yêu cầu phù hợp.

Ví dụ đường endpoint:

```text
/realms/training/protocol/openid-connect/forgot-credentials
```

Cần giữ các tham số và ràng buộc của request đăng nhập theo client/thư viện. Không chép một URL dưới `login-actions` từ email hoặc một phiên cũ làm endpoint cố định để ứng dụng gọi lại.

## 7. Quản trị viên gửi email yêu cầu đổi mật khẩu

### 7.1. Dùng Admin Console

Quy trình thường gồm:

1. Chọn đúng realm.
2. Tìm user và kiểm tra định danh tài khoản cùng địa chỉ email.
3. Mở phần Credentials/Credential Reset theo phiên bản giao diện.
4. Chọn **Update Password** trong danh sách action.
5. Chọn thời hạn phù hợp nếu có tùy chọn.
6. Gửi email và ghi nhận hành động hỗ trợ.

Không dùng tên hiển thị làm căn cứ duy nhất khi có các user giống tên hoặc nhiều tenant.

### 7.2. Dùng Admin REST API

Endpoint dùng để gửi action email:

```http
PUT /admin/realms/training/users/USER_ID/execute-actions-email?lifespan=600 HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Content-Type: application/json

["UPDATE_PASSWORD"]
```

Trong ví dụ, `lifespan=600` là 600 giây cho token được cấp. Đây là số minh họa, không phải thời hạn phù hợp cho mọi hệ thống.

`USER_ID` là ID nội bộ của user trong realm, không phải username/email. Body là mảng tên required action, không phải một đối tượng chứa mật khẩu mới.

Tài liệu API mô tả endpoint execute-actions-email và các tham số `client_id`, `redirect_uri`, `lifespan`. Endpoint cũ `reset-password-email` đã được đánh dấu deprecated; thiết kế mới nên dùng execute-actions-email với Update Password. [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

### 7.3. Thêm địa chỉ tiếp tục sau khi hoàn tất

Ví dụ có client và địa chỉ quay về cố định đã đăng ký:

```http
PUT /admin/realms/training/users/USER_ID/execute-actions-email?lifespan=600&client_id=learning-web&redirect_uri=https%3A%2F%2Flearn.example.test%2Fauth%2Fpassword-updated HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Content-Type: application/json

["UPDATE_PASSWORD"]
```

Địa chỉ này phải hợp lệ cho client được chỉ định theo cấu hình redirect tương ứng. Không sửa **Valid Post Logout Redirect URIs** để chữa lỗi ở action email: đó là danh sách phục vụ mục đích khác.

Nếu không cung cấp redirect, API tài liệu hóa việc không có đường quay về được chỉ định sau khi actions hoàn tất. Đừng coi việc không tự trở lại ứng dụng là mật khẩu chưa được đổi.

### 7.4. Quyền gọi phải ở backend/công cụ quản trị

Token quản trị không được nhúng trong frontend công khai. Backend có quyền gửi email cũng cần kiểm tra quyền nghiệp vụ của người yêu cầu, realm và user mục tiêu.

Không cho client tùy ý đưa `realm`, `USER_ID`, danh sách actions, email đích hoặc redirect rồi backend thực hiện nguyên xi bằng quyền quản trị.

## 8. Thời hạn của liên kết và các loại timeout

| Loại | Ý nghĩa |
| --- | --- |
| User-Initiated Action Lifespan | Giá trị liên quan hành động do user khởi động theo cấu hình realm |
| Default Admin-Initiated Action Lifespan | Giá trị mặc định cho action được quản trị khởi động |
| Timeout riêng theo action | Có thể có cấu hình cho Forgot password, Execute actions hoặc nhóm tương ứng theo phiên bản |
| `lifespan` của execute-actions-email | Thời hạn rõ ràng khi cấp token qua yêu cầu quản trị này |
| Login/authentication session timeout | Vòng đời trạng thái đang chạy của quy trình đăng nhập, không đồng nghĩa mọi email token có cùng hạn |

Cần đọc giá trị hiệu lực trong phiên bản triển khai. Đừng suy ra mọi liên kết reset có cùng thời hạn hoặc chỉ thay Access Token Lifespan để làm email sống lâu hơn.

### 8.1. Cân bằng thời hạn và chuyển phát

Thời hạn quá dài làm quyền trong link tồn tại lâu nếu email hoặc URL bị lộ. Thời hạn quá ngắn có thể khiến link hết hạn trước khi user nhận được hoặc thao tác xong.

Cần đo độ trễ chuyển phát và thời gian sử dụng thật, phân biệt reset tự phục vụ với email quản trị gửi cho user chưa online. Không dùng một thời hạn rất dài để che lỗi chuyển phát đang tồn tại.

### 8.2. Gửi lại không đồng nghĩa mọi link cũ tự mất hiệu lực

Không giả định “chỉ email mới nhất dùng được” nếu chưa kiểm thử cơ chế token và cấu hình tương ứng. Hai email được phát hành có thể có quyền và thời hạn riêng.

Cần kiểm tra việc dùng link cũ, link mới, link đã hoàn tất và tác động sau khi credential đã thay đổi. Nếu nghiệp vụ yêu cầu chỉ giữ một yêu cầu reset đang hoạt động, đó phải là thuộc tính được xác minh hoặc được triển khai bằng khả năng được hỗ trợ.

### 8.3. Replay và link hết hạn

Kết quả reset đã hoàn tất không được cho phép dùng lại token ngoài semantics của action. Khi liên kết không hợp lệ/hết hạn, hướng người dùng bắt đầu lại theo đường được hỗ trợ, không bỏ kiểm tra để “tiếp tục giúp”.

Không tự gia hạn bằng cách sửa timestamp trong URL hoặc tạo một liên kết nội bộ khác ở frontend.

## 9. Bảo vệ token và địa chỉ quay về

### 9.1. Xem link như credential tạm thời

Liên kết có thể chứa action token hoặc dữ liệu cho phép tiếp tục quy trình nhạy cảm. Tránh để URL đầy đủ xuất hiện trong:

- Access log không được lọc.
- Công cụ phân tích truy cập và ghi hình phiên.
- Ticket hỗ trợ hoặc ảnh chụp.
- Dịch vụ rút gọn/theo dõi link không được đánh giá.
- Các trang ngoài được tải từ màn hình reset làm rò dữ liệu qua referrer theo hành vi triển khai.

Không coi việc token có chữ ký hoặc được mã hóa là lý do để công khai nó. Người giữ chuỗi hợp lệ vẫn có thể trình bày chuỗi đó trong phạm vi được cho phép.

### 9.2. Đích redirect cần cố định và hẹp

Cổng hỗ trợ nên chọn redirect từ cấu hình được quản lý. Không lấy nguyên `next=https://...` do người gửi request đưa vào rồi dùng làm đích action email.

Trang kết thúc của ứng dụng cũng không nên tiếp tục chuyển hướng tới một URL tùy ý. Một đích đã được allowlist nhưng có open redirect bên trong vẫn có thể gây vấn đề.

### 9.3. Nội dung email không cần chứa dữ liệu nhạy cảm dư thừa

Email cần giải thích mục đích, thời hạn và cách xử lý khi user không yêu cầu thay đổi. Không gửi mật khẩu mới, OTP secret hoặc bộ recovery codes kèm email reset.

Template phải được kiểm tra trên HTML và dạng văn bản phù hợp, đặc biệt khi đổi theme hoặc localization. Một link bị cắt hoặc bị thay bằng domain sai là lỗi vận hành có thể làm quy trình không dùng được.

## 10. Chống dò tài khoản và lạm dụng gửi email

OWASP khuyến nghị thông báo nhất quán, hạn chế lạm dụng và bảo vệ token trong quy trình quên mật khẩu. Việc nhận yêu cầu không nên tự thay credential hoặc khóa tài khoản. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

### 10.1. Không chỉ đồng nhất câu chữ

Nếu xây cổng quên mật khẩu riêng, cần xem status code, body, thời gian phản hồi và hành vi lỗi. Một message giống nhau nhưng response rất khác giữa user tồn tại/không tồn tại vẫn có thể lộ thông tin.

Không phơi trực tiếp kết quả tra cứu user hoặc lỗi Admin REST cho người chưa xác thực. Chi tiết cần cho vận hành có thể được ghi theo quyền phù hợp mà không chứa token hoặc mật khẩu.

### 10.2. Giới hạn theo nhiều chiều

Một nguồn có thể gửi yêu cầu cho nhiều user; nhiều nguồn cũng có thể nhắm một user để gây spam mailbox. Chính sách nên xét nguồn, user mục tiêu và tổng lưu lượng theo khả năng triển khai.

Cần cân bằng cooldown để người dùng thật không bị tước quyền khôi phục chỉ vì người khác liên tục gửi yêu cầu cho họ. Không dùng khóa tài khoản vĩnh viễn làm phản ứng mặc định cho việc ai đó bấm Quên mật khẩu nhiều lần.

### 10.3. Chỉ gửi tới địa chỉ đã gắn với tài khoản

Nếu backend nhận email nhập vào để tìm user, không dùng một trường email khác trong request làm địa chỉ nhận quyền reset của user đó.

Không tự hợp nhất hai tài khoản có email/tên gần giống hoặc suy ra realm từ dữ liệu không đáng tin mà không có quy tắc tenant rõ ràng.

### 10.4. Pseudocode cho cổng riêng

```text
requestPasswordHelp(request):
    realm = trustedTenantContext(request)
    applyAbuseControls(request, realm)

    target = resolveEligibleAccountUsingConfiguredRules(realm, request.identifier)
    if target exists and sendingIsAllowed(target):
        scheduleOrSendKeycloakActionEmail(
            realm,
            target.internalUserId,
            actions = [UPDATE_PASSWORD],
            redirect = configuredReturnUrlForTenant(realm)
        )

    return genericPublicAcknowledgement()
```

Đây là mô hình thiết kế, không phải endpoint có sẵn của Keycloak. Hệ thống còn cần xử lý hàng đợi/lỗi và quan sát chuyển phát theo kiến trúc của mình. Nếu dùng trực tiếp giao diện Keycloak, không cần tạo thêm một API công khai chỉ để chuyển tiếp quyền quản trị.

## 11. Mật khẩu mới, MFA và phiên sau reset

### 11.1. Chính sách mật khẩu vẫn được kiểm tra

User phải chọn mật khẩu đáp ứng chính sách realm và khả năng của nguồn credential. Một email link hợp lệ không có nghĩa được bỏ giới hạn về mật khẩu mới.

Không cắt ngắn, chuẩn hóa hoặc biến đổi mật khẩu ở frontend theo một quy tắc không được hệ thống xác thực thỏa thuận. Dùng HTTPS và không ghi nội dung form vào log.

### 11.2. Reset credentials flow có thể tác động MFA

Trong các cấu hình mặc định được tài liệu hóa, reset credentials có thể bao gồm nhánh xử lý OTP. Nếu mục tiêu nghiệp vụ chỉ là đổi mật khẩu, cần xem chính xác các execution và requirement thay vì giả định OTP luôn giữ nguyên.

Ngược lại, action email có body chỉ `UPDATE_PASSWORD` là yêu cầu thực hiện action đó, không tự đồng nghĩa đã chạy mọi nhánh của Reset credentials flow tự phục vụ.

Đường khôi phục cần được đánh giá cùng MFA và recovery codes để tránh việc kiểm soát email đơn lẻ làm yếu một chính sách mà tổ chức kỳ vọng mạnh hơn.

### 11.3. Hành vi đăng nhập lại có cấu hình riêng

Keycloak có cấu hình **Force login after reset** trên Send Reset Email ở các phiên bản tương ứng. Các lựa chọn có thể phân biệt buộc đăng nhập lại, tiếp tục trong điều kiện cùng browser hoặc xử lý riêng user federated.

Không coi việc user còn ở trạng thái đăng nhập sau reset là lỗi nếu đó là cấu hình được chọn; cũng không coi nó là đúng cho mọi chính sách. Cần kiểm thử cả user local, federated và việc mở link cùng/khác browser. [Ghi chú Keycloak về Force login after reset](https://www.keycloak.org/docs/latest/release_notes/index.html).

### 11.4. Không đồng nhất đổi mật khẩu với thu hồi toàn bộ phiên

Phải xác định chính sách cho:

```text
Phiên đang dùng để reset
Các phiên khác của cùng user
Refresh token và offline access
Access token đã cấp cho API
Phiên upstream nếu dùng IdP
```

Một tùy chọn buộc login lại trong quy trình hiện tại không tự chứng minh mọi thiết bị khác đã bị đăng xuất. Nếu nghi mật khẩu bị lộ, cần phối hợp thu hồi phiên và xử lý credential theo phạm vi sự cố.

## 12. Chẩn đoán email không tới hoặc link không dùng được

| Hiện tượng | Điều nên kiểm tra |
| --- | --- |
| Không có liên kết Quên mật khẩu | Realm Login setting, theme và realm thực tế |
| Có form nhưng không nhận email | Tài khoản đủ điều kiện, email, SMTP, spam/quarantine và rate controls |
| Admin API báo lỗi | Quyền, user ID, action được bật, lifespan và redirect/client |
| API gửi thành công nhưng user chưa nhận | Chấp nhận gửi chưa đồng nghĩa đã tới mailbox; xem chuyển phát |
| Link trỏ host nội bộ | Hostname công khai và proxy configuration |
| Link hết hạn quá nhanh | Loại action, timeout riêng, lifespan và độ trễ email |
| Đổi mật khẩu không thành công | Password policy hoặc nguồn user chỉ đọc/không hỗ trợ cập nhật |
| Password đổi nhưng không về ứng dụng | Redirect không được gửi/chọn hoặc trang kết thúc cần tiếp tục thủ công |
| OTP bị yêu cầu thiết lập lại | Reset credentials subflow và chính sách OTP |
| Vẫn có truy cập trên thiết bị khác | Chính sách phiên/token chưa được xử lý theo mục tiêu |

Dịch vụ kiểm tra link, email security gateway hoặc browser preview có thể truy cập liên kết trước user. Khi có vấn đề, kiểm tra các lần truy cập và hành vi token/flow; không suy ra chỉ từ một request GET rằng mật khẩu đã đổi hay token chắc chắn đã được tiêu thụ.

Nếu cần user gửi bằng chứng, dùng ảnh/thông tin đã che token và dữ liệu cá nhân. Không yêu cầu chuyển tiếp nguyên URL action vào một kênh nhiều người đọc.

## 13. Quan sát mà không thu thập bí mật

Các mốc quan sát hữu ích:

```text
Yêu cầu khôi phục được tiếp nhận
Email action được yêu cầu gửi
Kết quả chuyển phát nếu hạ tầng cung cấp
Action được bắt đầu và hoàn tất
Lỗi token hoặc chính sách
Credential thay đổi
Hành động hỗ trợ và thu hồi phiên liên quan
```

Danh sách trên là nhu cầu nghiệp vụ; cần đối chiếu event/log mà bản Keycloak và hạ tầng email thực sự cung cấp.

Một bản ghi hỗ trợ có thể gồm:

```json
{
  "action": "REQUEST_PASSWORD_ACTION_EMAIL",
  "realm": "training",
  "targetUserId": "USER_ID",
  "requestedBy": "support-operator-08",
  "actionNames": ["UPDATE_PASSWORD"],
  "lifespanSeconds": 600,
  "result": "SEND_REQUEST_ACCEPTED"
}
```

Không đặt trạng thái `PASSWORD_CHANGED` chỉ vì execute-actions-email trả thành công. Không ghi link, token hoặc mật khẩu mới trong log/audit.

## 14. Ma trận kiểm thử

| Ca | Điều cần kiểm chứng |
| --- | --- |
| User nội bộ có email hợp lệ | Nhận link và cập nhật credential đúng |
| Identifier không tồn tại | Public response không tiết lộ không cần thiết |
| User thiếu email hoặc không đủ điều kiện | Không gửi quyền reset tới địa chỉ tùy ý |
| User LDAP/IdP/nguồn chỉ đọc | Hành vi phù hợp nơi quản lý credential |
| Gửi nhiều lần | Cooldown và hiệu lực các link được hiểu rõ |
| Link hết hạn | Không thực hiện cập nhật, có đường bắt đầu lại phù hợp |
| Link đã hoàn tất | Không replay ngoài semantics được cho phép |
| Link bị sửa hoặc tới sai realm | Không đổi credential của tài khoản khác |
| Redirect ngoài phạm vi | Bị từ chối thay vì chuyển tới domain tùy ý |
| Mật khẩu mới không đạt policy | Không cập nhật và hiển thị hướng dẫn đúng |
| User có OTP/passkey/recovery | Tác động lên từng credential khớp chính sách |
| Mở cùng và khác browser | Hành vi force-login/session đúng cấu hình |
| Có phiên trên thiết bị thứ hai | Kiểm tra riêng kết thúc phiên/token theo yêu cầu |
| SMTP lỗi hoặc chuyển phát chậm | Phân biệt gửi lỗi, gửi được và user đã nhận |
| Proxy/hostname thay đổi | Link HTTPS công khai vẫn đúng |
| User đổi email trước khi dùng link | Không có cập nhật ngoài ngữ cảnh tài khoản được chấp nhận |

Khi kiểm thử, dùng realm và mailbox thử nghiệm. Các credential và liên kết thật không xuất hiện trong báo cáo.

## 15. Bài thực hành hoàn chỉnh

1. Ghi phiên bản, public URL, realm và Reset credentials binding.
2. Bật Forgot password và kiểm tra Update Password action.
3. Cấu hình email, thử chuyển phát và kiểm tra hostname trong link.
4. Thực hiện reset tự phục vụ cho user thử nghiệm.
5. Kiểm tra mật khẩu cũ/mới và các yếu tố MFA liên quan.
6. Gửi action email bằng Admin Console hoặc execute-actions-email với thời hạn rõ ràng.
7. Thử redirect hợp lệ và redirect không được cho phép.
8. Thử token hết hạn, gửi lại và sử dụng lại sau khi hoàn tất.
9. Kiểm tra phiên thứ hai và user từ nguồn ngoài nếu thuộc phạm vi.
10. Xác minh log phân biệt gửi email với đổi mật khẩu và không lưu bí mật.

Một quy trình quên mật khẩu hoàn chỉnh phải đưa đúng quyền hành động tới đúng người, trong thời gian và ngữ cảnh được kiểm soát. Kết quả cần được xác minh tới bước credential đã thay đổi và chính sách phiên/MFA đã được thực hiện, thay vì dừng ở thông báo email đã gửi.