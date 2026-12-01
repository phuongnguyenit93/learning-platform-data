# Thay đổi email và xác minh địa chỉ mới

## Mục tiêu và phạm vi

Trong chương **Đăng ký và khôi phục**, thay đổi email là thao tác tác động trực tiếp đến danh tính và khả năng lấy lại tài khoản. Người dùng có thể cần đổi email vì chuyển công ty, mất quyền truy cập hộp thư cũ hoặc muốn dùng một địa chỉ cá nhân lâu dài. Kẻ tấn công cũng có thể dùng chính thao tác này để chuyển đường khôi phục tài khoản sang hộp thư do mình kiểm soát.

Bài học tập trung vào Keycloak như nền tảng quản lý danh tính tập trung: quản lý thuộc tính email, xác minh địa chỉ mới, lựa chọn luồng tự phục vụ hoặc quản trị, ảnh hưởng đến ứng dụng OIDC/SAML và các kiểm soát khi vận hành nhiều realm. Nội dung không phụ thuộc ngôn ngữ lập trình hay một framework ứng dụng cụ thể.

Sau bài học, người học có thể:

- Phân biệt đăng nhập thành công, quyền yêu cầu đổi email và bằng chứng kiểm soát hộp thư mới.
- Thiết kế quy trình đổi email tránh đánh dấu xác minh sai hoặc vô tình chiếm đoạt tài khoản.
- Phân biệt email đang được lưu với email đã được xác minh và email đang chờ xác nhận trong một quy trình tùy biến.
- Xử lý ảnh hưởng đến token, phiên, khôi phục mật khẩu, liên kết nhà cung cấp danh tính và ứng dụng nhận danh tính từ Keycloak.
- Xây dựng các tình huống kiểm thử và giám sát phù hợp cho môi trường thực tế.

## 1. Email là thuộc tính nhạy cảm, không phải mã định danh tài khoản

Trong Keycloak, một người dùng có định danh nội bộ riêng. Với OIDC, ứng dụng thường nhận `sub` làm định danh chủ thể trong ngữ cảnh issuer tương ứng. Địa chỉ email có thể thay đổi, có thể được tái cấp cho người khác và không tự chứng minh rằng người đang đăng nhập kiểm soát hộp thư.

Một ứng dụng nên liên kết tài khoản với cặp `(iss, sub)` theo hợp đồng định danh của mình. Đối với SAML, ứng dụng cần một `NameID` hoặc thuộc tính định danh ổn định được hai bên thỏa thuận. Dùng email làm khóa chính của dữ liệu nghiệp vụ khiến việc đổi email có thể tạo tài khoản mới, mất liên kết dữ liệu hoặc gộp nhầm hai người.

| Dữ liệu | Ý nghĩa | Điều không nên suy ra |
|---|---|---|
| ID người dùng của Keycloak | Định danh bản ghi trong realm | Có thể thay bằng email ở mọi hệ thống |
| `email` | Địa chỉ đang gắn vào hồ sơ | Người dùng đã chứng minh kiểm soát hộp thư |
| `emailVerified` | Trạng thái xác minh email trong mô hình người dùng của Keycloak | Hộp thư vẫn còn thuộc về người đó mãi mãi |
| `email_verified` | Claim OIDC khi được phát hành theo scope và cấu hình mapper | Mọi token đều chứa claim này hoặc claim luôn phản ánh dữ liệu vừa đổi |
| `username` | Tên dùng nhận diện/đăng nhập theo cấu hình realm | Luôn độc lập với email hoặc luôn phải bằng email |

`emailVerified` là tên thuộc tính quản trị; `email_verified` là tên claim theo OIDC. Nhầm hai tên này thường gây lỗi khi tích hợp API và khi đọc token.

**Ví dụ:** một người dùng có `sub = 7d6f...` đổi từ `lan.old@example.com` sang `lan.new@example.net`. Chủ thể vẫn là cùng người dùng. Đơn hàng, quyền truy cập và lịch sử hỗ trợ phải tiếp tục gắn với định danh ổn định; email chỉ thay đổi ở dữ liệu liên hệ và các bản chụp danh tính được phát hành sau đó.

## 2. Ba bằng chứng cần phân biệt

Một quy trình an toàn cần trả lời ba câu hỏi riêng:

1. **Ai đang yêu cầu?** Phiên đăng nhập hoặc lần xác thực gần đây gắn yêu cầu với một tài khoản.
2. **Người đó có được phép đổi email không?** Chính sách hồ sơ người dùng, nguồn danh tính và quy định quản trị quyết định quyền này.
3. **Người đó có kiểm soát địa chỉ mới không?** Liên kết xác minh gửi đến hộp thư mới cung cấp bằng chứng kiểm soát hộp thư tại thời điểm xác nhận.

Một phiên còn hiệu lực không nhất thiết đủ mạnh cho thao tác này. Máy tính có thể bị bỏ mở hoặc cookie phiên có thể bị đánh cắp. Với tài khoản nhạy cảm, cần xác thực lại và có thể yêu cầu MFA trước khi chấp nhận yêu cầu đổi email.

Ngược lại, nhấp được liên kết gửi tới email mới cũng không chứng minh quyền sở hữu tài khoản Keycloak ban đầu. Một liên kết xác minh phải gắn với đúng tài khoản, đúng mục đích và đúng yêu cầu; nó không thể là một mã chung cho bất kỳ người dùng nào đang đăng nhập.

Xác minh hộp thư cũ có thể là lớp bảo vệ bổ sung cho một số mô hình. Tuy nhiên, nếu đây là điều kiện bắt buộc duy nhất, người dùng đã mất hộp thư cũ sẽ không thể hoàn thành quy trình. Trường hợp đó cần một đường khôi phục có kiểm soát, chẳng hạn xác thực bằng yếu tố khác hoặc hỗ trợ quản trị có xác minh danh tính.

## 3. Những cấu hình Keycloak cần kiểm tra trước

Tên màn hình, trạng thái mặc định và chi tiết luồng có thể khác giữa các phiên bản Keycloak. Trước khi đưa vào sử dụng, ghi nhận phiên bản đang triển khai và thử trực tiếp luồng của phiên bản đó. Không suy ra rằng hai cách cập nhật email đều có cùng trình tự xác minh.

| Thành phần | Nội dung cần kiểm tra | Tác động |
|---|---|---|
| SMTP của realm | Máy chủ gửi, xác thực, TLS, địa chỉ người gửi và khả năng gửi thực tế | Người dùng phải nhận được thư chứa liên kết xác minh |
| Chính sách xác minh email | Thiết lập `Verify email` của realm và các required action có liên quan | Quyết định khi nào người dùng bị yêu cầu xác minh; không tự định nghĩa mọi chính sách đổi email |
| User Profile | Quyền xem/sửa thuộc tính email, bắt buộc nhập, bộ kiểm tra | Xác định người dùng hoặc quản trị viên nào được cập nhật |
| Required Actions | Tác vụ xác minh email và tác vụ cập nhật email nếu được phiên bản hỗ trợ, bật và cấu hình | Quyết định trang thao tác và điều kiện hoàn thành |
| Đăng nhập bằng email | Có cho dùng email để đăng nhập không | Đổi email có thể làm thay đổi thông tin đăng nhập |
| Email làm username | Username có được ràng buộc với email không | Cần kiểm tra tác động đến username, hệ thống ngoài và thông báo cho người dùng |
| Email trùng lặp | Chính sách cho phép hoặc từ chối cùng một địa chỉ trên nhiều người dùng | Ảnh hưởng việc tra cứu, đăng nhập và khôi phục |
| User federation/identity brokering | Email do Keycloak hay nguồn ngoài quản lý | Thay đổi cục bộ có thể bị từ chối hoặc bị đồng bộ đè |
| Client và mapper | Scope OIDC, claim email, thuộc tính SAML | Quyết định dữ liệu nào ứng dụng nhận được |
| Hostname/proxy | URL công khai, HTTPS và cấu hình reverse proxy | Liên kết gửi trong thư phải trỏ đúng miền tin cậy |

Bật `Verify email` không có nghĩa là mọi đường ghi email đều tự biến thành quy trình “xác minh địa chỉ mới trước, rồi mới thay địa chỉ hiện tại”. Account Console, required action chuyên biệt, Admin REST API, import và đồng bộ nguồn ngoài có thể đi qua các đường xử lý khác nhau. Cần xác nhận hành vi của đúng đường đang sử dụng.

Không cấp cho người dùng quyền quản trị rộng chỉ để họ sửa email. Luồng tự phục vụ phải chạy trong ngữ cảnh người dùng và theo chính sách của realm; quyền gọi Admin REST API thuộc về thành phần quản trị được kiểm soát riêng.

## 4. Hai mô hình chuyển trạng thái

Điểm quan trọng nhất là xác định **thời điểm địa chỉ mới trở thành email chính thức**.

### 4.1. Lưu địa chỉ mới rồi xác minh

Một số đường cập nhật ghi email mới vào hồ sơ trước, sau đó yêu cầu xác minh. Trong thời gian chờ, hồ sơ có thể mang trạng thái:

```text
email = lan.new@example.net
emailVerified = false
```

Mô hình này chỉ phù hợp nếu các thành phần sử dụng email hiểu được trạng thái chưa xác minh. Không được dùng email mới như một kênh khôi phục đáng tin cậy chỉ vì nó đã có trong bản ghi.

Cần kiểm tra riêng hành vi của luồng quên mật khẩu, đăng nhập bằng email, thông báo nghiệp vụ và đồng bộ ứng dụng. Không giả định rằng cờ xác minh tự chặn tất cả các đường sử dụng email. Quy trình khôi phục nào gửi thư đến email hiện tại cũng phải được đánh giá trong giai đoạn này.

### 4.2. Xác minh địa chỉ dự kiến rồi mới thay email chính thức

Mô hình này giữ email cũ làm địa chỉ hiện hành trong khi gửi yêu cầu xác nhận tới địa chỉ mới. Chỉ khi xác minh thành công mới chuyển địa chỉ mới thành email chính thức.

Với một phiên bản có luồng cập nhật email chuyên biệt, cần kiểm thử xem luồng đó có cung cấp đúng hành vi mong muốn hay không. Nếu hệ thống cần thêm quy trình tùy biến, phải thiết kế và vận hành trạng thái chờ riêng một cách có chủ đích; không mặc định Keycloak có sẵn thuộc tính `pendingEmail` với ngữ nghĩa bất biến cho mọi phiên bản.

| Giai đoạn | Email chính thức | Email dự kiến trong quy trình tùy biến | Ý nghĩa |
|---|---|---|---|
| Ban đầu | `lan.old@example.com` | Không có | Tài khoản hoạt động bình thường |
| Đã gửi yêu cầu | `lan.old@example.com` | `lan.new@example.net` | Chưa có bằng chứng kiểm soát địa chỉ mới |
| Xác minh thành công | `lan.new@example.net` | Đã kết thúc yêu cầu | Địa chỉ mới trở thành địa chỉ hiện hành |
| Hết hạn/hủy | `lan.old@example.com` | Không còn yêu cầu hợp lệ | Email hiện hành không đổi |

Bảng trên mô tả một **thiết kế trạng thái**, không phải danh sách field mặc định của Keycloak. Nếu xây dựng phần mở rộng, cơ chế lưu trạng thái, khóa đồng thời và xử lý token phải được thiết kế rõ ràng.

Không ghép tùy tiện hai mô hình. Chẳng hạn, không lưu email mới vào trường chính rồi vẫn thông báo với người dùng rằng “email cũ vẫn giữ nguyên cho đến khi xác minh”.

## 5. Luồng tự phục vụ nên được nhìn từ đầu đến cuối

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant K as Keycloak/luồng cập nhật
    participant M as Hộp thư mới
    participant A as Ứng dụng
    U->>K: Mở chức năng đổi email
    K->>U: Xác thực lại theo chính sách
    U->>K: Nhập địa chỉ mới
    K->>K: Kiểm tra quyền, định dạng, xung đột
    K->>M: Gửi liên kết xác minh có thời hạn
    M-->>U: Nhận thư
    U->>K: Mở liên kết xác minh
    K->>K: Kiểm tra tài khoản, mục đích, hạn và trạng thái yêu cầu
    K->>K: Hoàn tất đổi email theo mô hình đã chọn
    K-->>U: Thông báo kết quả
    U->>A: Tiếp tục sử dụng ứng dụng
    A->>A: Cập nhật hồ sơ từ nguồn danh tính hợp lệ
```

### Bước 1: Bắt đầu từ phiên phù hợp

Người dùng truy cập Account Console hoặc một điểm vào do ứng dụng cung cấp để chuyển sang luồng Keycloak hỗ trợ. Nếu ứng dụng sử dụng cơ chế khởi tạo required action, phải xác nhận tên action, tham số, client, redirect URI và hành vi xác thực lại theo phiên bản triển khai.

Không tự xây một form rồi gửi mật khẩu người dùng qua backend ứng dụng chỉ để thực hiện thao tác đổi email. Hãy để hệ thống định danh xử lý xác thực và các bước MFA theo chính sách đã cấu hình.

Với người dùng đăng nhập qua nhà cung cấp danh tính bên ngoài, “xác thực lại” cần được đánh giá theo chuỗi thực tế. Một lần chuyển hướng tới IdP có thể tái sử dụng phiên SSO còn sống. Việc có hiện màn hình đăng nhập hay không chưa đủ để kết luận người dùng vừa chứng minh lại danh tính ở mức yêu cầu.

### Bước 2: Kiểm tra địa chỉ mới

Kiểm tra định dạng ở phía máy chủ, giới hạn độ dài và chính sách miền nếu có. Xác minh qua thư mới là bước kiểm tra khả năng nhận thư; kiểm tra cú pháp không thay thế nó.

Chuẩn hóa địa chỉ phải thận trọng. Không tự loại dấu chấm hoặc phần `+tag` cho mọi nhà cung cấp, vì các quy tắc đó không phổ quát. Chính sách so khớp, xử lý chữ hoa/chữ thường và chống trùng phải nhất quán với Keycloak và kho người dùng đang sử dụng.

Nếu email đã tồn tại, phản hồi phải giúp người dùng xử lý nhưng tránh biến API thành công cụ dò tài khoản hàng loạt. Có thể dùng thông báo hạn chế chi tiết, hạn tốc độ và giám sát các mẫu thử nhiều địa chỉ.

### Bước 3: Gửi liên kết và hiển thị trạng thái chờ

Thư cần nói rõ đây là yêu cầu thay đổi địa chỉ của tài khoản, tên dịch vụ, thời hạn và cách xử lý nếu người nhận không yêu cầu. Tránh đưa token vào tiêu đề thư, log hoặc công cụ phân tích truy cập.

Màn hình chờ nên cho biết địa chỉ đích đã được che bớt, cách gửi lại thư và cách sửa địa chỉ gõ nhầm. Hạn chế tốc độ gửi lại để tránh spam hộp thư và lạm dụng hạ tầng SMTP. Không coi “SMTP đã nhận thư” là “người dùng đã nhận thư” hoặc “địa chỉ đã xác minh”.

Thời hạn token phải phù hợp trải nghiệm người dùng và mức rủi ro. Cấu hình thời hạn của action token cần được kiểm tra trong đúng luồng; không lấy thời hạn access token để suy ra thời hạn liên kết xác minh.

### Bước 4: Xác nhận và kết thúc yêu cầu

Khi người dùng mở liên kết, hệ thống phải kiểm tra tính hợp lệ trước khi cập nhật trạng thái. Các bất biến cần được kiểm thử gồm:

- Token áp dụng cho đúng tài khoản, realm, địa chỉ và mục đích.
- Token còn hạn và chưa bị vô hiệu hóa theo chính sách của yêu cầu.
- Liên kết cũ không xác nhận nhầm một địa chỉ mới được nhập sau đó.
- Yêu cầu không bị áp dụng chéo khi trình duyệt đang đăng nhập tài khoản khác.
- Hai thao tác xác nhận đồng thời không ghi đè kết quả không mong muốn.
- Điểm đến sau khi hoàn tất nằm trong cấu hình chuyển hướng được cho phép.

Nếu dùng luồng tích hợp sẵn của Keycloak, tận dụng cơ chế của luồng đó và kiểm thử các bất biến. Nếu tự phát triển luồng, các điều kiện này trở thành trách nhiệm triển khai; chỉ ký một chuỗi chứa email là chưa đủ.

Sau thành công, thông báo rõ địa chỉ mới đã có hiệu lực và hướng dẫn đăng nhập tiếp theo nếu email cũng là thông tin đăng nhập. Với tài khoản nhạy cảm, gửi thông báo thay đổi tới địa chỉ cũ khi có thể, đồng thời có đường báo cáo thay đổi trái phép. Thông báo tới địa chỉ cũ không nên tự chứa một liên kết khôi phục có thể bị lạm dụng để chiếm tài khoản.

## 6. Quản trị viên đổi email: hiểu đúng Admin REST API

Thao tác quản trị khác với người dùng tự chứng minh quyền kiểm soát hộp thư. Một quản trị viên có thể sửa hồ sơ, nhưng việc cập nhật thành công không đồng nghĩa chủ tài khoản đã xác minh email mới.

Ví dụ khái niệm sau minh họa việc đặt địa chỉ mới và yêu cầu giữ trạng thái chưa xác minh:

```http
PUT /admin/realms/{realm}/users/{user-id}
Authorization: Bearer {admin-access-token}
Content-Type: application/json

{
  "email": "lan.new@example.net",
  "emailVerified": false
}
```

Đây là thao tác có quyền quản trị và đã thay địa chỉ hiện hành. Nó không tự đại diện cho mô hình giữ email cũ đến khi xác nhận. Trong hệ thống thực tế, kiểm tra quyền của service account, hợp đồng cập nhật người dùng và kết quả trả về theo phiên bản.

Nếu chính sách yêu cầu gửi tác vụ xác minh cho email hiện tại, API gửi thư thực hiện action có thể được dùng theo cấu hình client và redirect được phép:

```http
PUT /admin/realms/{realm}/users/{user-id}/execute-actions-email
Authorization: Bearer {admin-access-token}
Content-Type: application/json

["VERIFY_EMAIL"]
```

Lời gọi thứ hai gửi tác vụ xác minh cho email đang gắn với tài khoản. Nó không tự khôi phục email cũ và không tạo ra một vùng lưu địa chỉ dự kiến độc lập. Một yêu cầu gửi email được chấp nhận cũng chưa phải bằng chứng rằng người dùng đã hoàn thành action.

Không dùng mẫu sau để “cho chạy được” sau khi nhân viên hỗ trợ nhập địa chỉ mới:

```json
{
  "email": "lan.new@example.net",
  "emailVerified": true
}
```

Đặt `emailVerified: true` là đưa ra một khẳng định về độ tin cậy của địa chỉ. Chỉ làm điều đó khi có một quy trình được phê duyệt cung cấp bằng chứng tương đương và có dấu vết kiểm toán, chẳng hạn dữ liệu từ một nguồn danh tính có thẩm quyền theo chính sách tổ chức. Một cuộc gọi yêu cầu đổi email chưa đủ để tự suy ra bằng chứng đó.

Quyền sửa email, quyền gửi action và quyền quản lý các thuộc tính khác cần theo nguyên tắc tối thiểu. Không để token quản trị trong frontend, đường dẫn email, log hoặc tài liệu hỗ trợ.

## 7. Tác động đến OIDC, SAML và phiên đăng nhập

Email thường xuất hiện trong ID token, UserInfo hoặc thuộc tính SAML khi scope và mapper tương ứng được cấu hình. Không phải ứng dụng nào cũng nhận cùng dữ liệu hoặc cập nhật cùng lúc.

Một JWT đã ký là bản chụp tại thời điểm phát hành. Đổi email trong Keycloak không sửa nội dung các token đã được phát hành. Ứng dụng có thể tiếp tục thấy email cũ đến khi nhận token mới hoặc lấy dữ liệu qua một nguồn thích hợp. Tương tự, một SAML assertion đã phát hành và phiên cục bộ của ứng dụng không tự đổi nội dung khi hồ sơ IdP thay đổi.

Các quyết định cần thống nhất giữa đội quản lý danh tính và đội ứng dụng:

| Câu hỏi | Hướng xử lý |
|---|---|
| Ứng dụng dùng khóa gì để liên kết người dùng? | Định danh ổn định theo giao thức và issuer, tránh dùng email làm khóa |
| Khi nào cập nhật email trong hồ sơ cục bộ? | Khi nhận dữ liệu danh tính hợp lệ theo luồng đồng bộ đã thống nhất |
| Có cho thực hiện nghiệp vụ khi email chưa xác minh không? | Kiểm tra dữ liệu xác minh theo chính sách nghiệp vụ; không chỉ kiểm tra email khác rỗng |
| Có cần kết thúc phiên sau khi đổi email không? | Quyết định theo mức rủi ro, khả năng bị chiếm tài khoản và trải nghiệm |
| Có cần thu hồi thông tin xác thực khác không? | Đánh giá riêng mật khẩu, MFA, liên kết IdP, refresh token và phiên liên quan |

Không giả định cập nhật email sẽ tự đăng xuất mọi ứng dụng. Ngay cả khi có thao tác kết thúc phiên, một access token tự chứa đã phát hành có thể tiếp tục được chấp nhận cho đến khi hết hạn nếu resource server chỉ kiểm chữ ký và thời hạn. Chính sách phiên và thời hạn token phải được thiết kế cùng nhau.

Cũng không nên cấp role chỉ dựa trên hậu tố email mà bỏ qua nguồn dữ liệu và trạng thái xác minh. Địa chỉ `user@company.example` không tự chứng minh người đó còn là nhân viên, thuộc group nào hoặc được phép truy cập dữ liệu nhạy cảm. Role và group cần đến từ quy trình phân quyền có thẩm quyền.

## 8. Federation, liên kết IdP và nhiều realm

### Email do nguồn ngoài quản lý

Nếu người dùng đến từ LDAP hoặc một kho liên kết khác, quyền sửa email tùy thuộc cấu hình provider và mapper. Nguồn có thể chỉ cho đọc, cho ghi về kho gốc hoặc đồng bộ theo một chính sách khác. Một thay đổi cục bộ có thể bị ghi đè khi đồng bộ tiếp theo.

Cần xác định một nơi có thẩm quyền cho thuộc tính email và nêu rõ người dùng phải đổi địa chỉ ở đâu. Nếu email phải được đổi tại hệ thống nhân sự hoặc thư mục doanh nghiệp, giao diện tự phục vụ nên giải thích điều đó thay vì hiển thị nút lưu không có hiệu lực lâu dài.

### Email nhận từ một IdP bên ngoài

Việc Keycloak có tin cậy trạng thái email do IdP cung cấp hay không phụ thuộc cấu hình và mức tin cậy của IdP. Không đánh đồng “nhận được claim email” với “claim đã được xác minh”. Đồng thời kiểm tra chính sách đồng bộ khi đăng nhập lại: email mới do IdP gửi có thể thay thế dữ liệu cục bộ tùy cấu hình.

Liên kết tài khoản phải dựa trên cơ chế liên kết danh tính an toàn. Không tự động gộp hai tài khoản chỉ vì chúng xuất hiện cùng một chuỗi email, nhất là khi một nguồn không bảo đảm quyền sở hữu địa chỉ.

### Tách tenant và realm

Các realm có miền cấu hình và dữ liệu người dùng riêng. Cùng một người có thể tồn tại ở nhiều realm với email khác nhau. Đổi email ở realm A không nên bị hiểu là đã đổi ở mọi realm hoặc mọi hệ thống thư mục.

Trong mô hình nhiều tenant, kiểm tra SMTP, hostname, template thư, client redirect, audit và chính sách đồng bộ theo từng realm. Một đường dẫn xác minh đúng người dùng nhưng sai realm vẫn là lỗi luồng cần xử lý. Mọi công cụ quản trị hàng loạt phải gắn rõ realm và ID người dùng trong thao tác.

## 9. Các tình huống lỗi thường gặp

| Hiện tượng | Nguyên nhân cần xét | Cách xử lý |
|---|---|---|
| Người dùng không nhận thư | Cấu hình SMTP, bộ lọc thư, địa chỉ gõ sai, hàng đợi hoặc hạn mức | Kiểm tra kết quả gửi, thử hộp thư kiểm soát và cho sửa địa chỉ/gửi lại có hạn tốc độ |
| Liên kết trỏ tới hostname nội bộ | Sai cấu hình URL công khai hoặc proxy | Sửa cấu hình URL và gửi yêu cầu mới |
| Email mới đã lưu nhưng vẫn chưa xác minh | Luồng cập nhật trước, xác minh sau; người dùng chưa hoàn thành action | Hiển thị trạng thái đúng, kiểm tra tác vụ xác minh và chính sách dùng email |
| Token của ứng dụng vẫn chứa email cũ | Token được phát hành trước thay đổi | Kiểm tra thời điểm phát hành, scope/mapper và cơ chế cập nhật hồ sơ |
| Email tự quay về giá trị cũ | Đồng bộ từ LDAP/IdP hoặc một hệ thống ghi khác | Xác định nguồn có thẩm quyền và sửa tại đúng nơi |
| Người dùng không đăng nhập được sau khi đổi | Email là username hoặc là phương thức đăng nhập | Kiểm tra cấu hình và hướng dẫn thông tin đăng nhập mới |
| Gõ email mới bị báo trùng | Chính sách chống trùng hoặc kho người dùng đã có địa chỉ | Xử lý theo quy trình, không gộp/xóa tài khoản tùy tiện |
| Liên kết mở ở tài khoản khác | Trình duyệt có sẵn phiên khác hoặc người dùng chuyển tài khoản | Từ chối áp dụng chéo và hướng dẫn quay lại đúng tài khoản theo luồng hỗ trợ |
| Quản trị viên đổi email rồi quên xác minh | Quy trình hỗ trợ thiếu bước xác nhận | Bổ sung trạng thái chưa xác minh, tác vụ xác minh và dấu vết xử lý |

Khi hỗ trợ, tránh yêu cầu người dùng gửi nguyên liên kết chứa token vào một kênh công khai. Mã tương quan, thời điểm gửi, realm và ID nội bộ thường đủ để tra cứu ban đầu. Địa chỉ email hiển thị trong công cụ hỗ trợ nên được che bớt khi không cần xem đầy đủ.

## 10. Kiểm thử theo bất biến bảo mật

Danh sách sau là hướng dẫn kiểm thử triển khai, không phải bằng chứng rằng mọi phiên bản Keycloak đều có sẵn cùng hành vi.

### Luồng thành công và tính nhất quán

- Đổi email bằng luồng đã chọn, xác nhận ở hộp thư mới, kiểm tra ID người dùng giữ nguyên.
- Kiểm tra thời điểm trường email thay đổi và thời điểm trạng thái xác minh thay đổi.
- Thử đăng nhập bằng username/email theo cấu hình realm sau khi hoàn tất.
- Kiểm tra token mới, UserInfo hoặc thuộc tính SAML khi hệ thống có sử dụng chúng.
- Kiểm tra role, group và dữ liệu nghiệp vụ không bị chuyển sang tài khoản khác.

### Liên kết, phiên và cạnh tranh

- Mở liên kết hết hạn, mở lại liên kết đã hoàn tất và mở liên kết sau khi đã đổi sang địa chỉ khác.
- Yêu cầu đổi từ A sang B, sau đó sang C; xác nhận liên kết gửi cho B không làm sai trạng thái của yêu cầu C.
- Mở liên kết ở trình duyệt khác, khi chưa đăng nhập và khi đang đăng nhập một tài khoản khác; ghi nhận hành vi theo thiết kế.
- Thử hai lần xác nhận hoặc hai yêu cầu đổi email gần như đồng thời.
- Kiểm tra thay đổi email với phiên cũ, phiên vừa xác thực và tài khoản có MFA.

### Đường quản trị và tích hợp

- Sửa email qua Admin REST API và kiểm tra trạng thái xác minh thực tế.
- Kiểm tra gửi `VERIFY_EMAIL` áp dụng cho địa chỉ nào tại thời điểm gửi và khi người dùng mở liên kết.
- Thử với người dùng LDAP chỉ đọc và người dùng đăng nhập qua IdP có đồng bộ email.
- Kiểm tra nhiều realm dùng SMTP hoặc hostname khác nhau.
- Thử lỗi gửi thư, gửi lại quá nhiều, địa chỉ trùng và redirect không được cho phép.
- Kiểm tra luồng quên mật khẩu trong giai đoạn địa chỉ mới chưa xác minh; ghi rõ địa chỉ nhận thư và điều kiện truy cập.

Mỗi kết quả nên gắn với phiên bản Keycloak, cấu hình realm, loại người dùng, đường cập nhật và kỳ vọng. Một lần thử thành công trong Account Console không thay thế kiểm thử cho đường Admin REST API hoặc nguồn liên kết.

## 11. Vận hành và ghi nhận sự kiện

Bật ghi nhận các sự kiện người dùng và sự kiện quản trị cần thiết theo chính sách. Kiểm tra sự kiện thực tế do phiên bản đang dùng phát sinh cho yêu cầu cập nhật, gửi thư, xác minh thành công và thất bại; không mặc định rằng mọi bước đều có một event riêng với tên giống nhau qua mọi phiên bản.

Các tín hiệu nên theo dõi gồm tỷ lệ gửi thư lỗi, tỷ lệ hoàn tất xác minh, số lần gửi lại, số yêu cầu đổi email trên một tài khoản và các chuỗi thao tác nhạy cảm gần nhau như đổi email rồi đặt lại mật khẩu. Một đợt tăng yêu cầu có thể là lỗi giao diện, lỗi SMTP hoặc hành vi lạm dụng; cần đối chiếu trước khi kết luận.

Log cần đủ để nối các bước bằng mã tương quan nhưng không chứa token, mật khẩu hoặc nội dung thư nhạy cảm. Email là dữ liệu cá nhân; chỉ ghi thông tin cần thiết, phân quyền truy cập và đặt thời hạn lưu phù hợp.

Trong cụm Keycloak có nhiều node, kiểm thử liên kết khi yêu cầu bắt đầu và xác nhận đi qua các node khác nhau. Đồng hồ, hostname công khai, cấu hình realm và trạng thái cần thiết phải hoạt động nhất quán. Một bộ cân bằng tải chuyển yêu cầu sang node khác không được làm người dùng mất khả năng hoàn thành thao tác hợp lệ.

## 12. Ví dụ thiết kế cho cổng học tập

Một cổng học tập dùng Keycloak cho đăng nhập OIDC. Người dùng muốn đổi email cá nhân nhưng vẫn giữ khóa học, kết quả và role hiện tại.

Thiết kế có thể được mô tả như sau:

1. Cổng học tập liên kết dữ liệu bằng `(iss, sub)` và mở luồng cập nhật email của Keycloak đã được kiểm chứng trên phiên bản triển khai.
2. Người dùng xác thực lại theo mức yêu cầu của tài khoản; tài khoản quản trị cần yếu tố mạnh hơn nếu chính sách quy định.
3. Keycloak/luồng đã chọn kiểm tra quyền sửa thuộc tính và gửi xác minh tới địa chỉ mới.
4. Trong giai đoạn chờ, cổng học tập không suy ra địa chỉ mới đã đáng tin chỉ từ việc trường email có giá trị.
5. Khi hoàn tất, ứng dụng nhận dữ liệu danh tính cập nhật theo cơ chế đã thống nhất, giữ nguyên liên kết người dùng và toàn bộ kết quả học tập.
6. Người dùng nhận thông báo hoàn tất; thông báo thay đổi được gửi tới địa chỉ cũ khi chính sách và khả năng gửi cho phép.
7. Nếu người dùng không kiểm soát được hộp thư mới hoặc nhập sai, yêu cầu được sửa/hủy theo cơ chế của luồng; nhân viên hỗ trợ không tự đánh dấu đã xác minh để bỏ qua bước này.

Thiết kế phải ghi rõ đang dùng mô hình “lưu rồi xác minh” hay “xác minh rồi thay”. Đây là quyết định ảnh hưởng trực tiếp đến đăng nhập và khôi phục, không chỉ là khác biệt giao diện.

## 13. Những nguyên tắc cần nhớ

- Đổi email giữ nguyên danh tính ổn định của người dùng; email không phải khóa liên kết tài khoản đáng tin cậy.
- Quyền yêu cầu thay đổi, xác thực lại và quyền kiểm soát hộp thư mới là ba vấn đề khác nhau.
- `email` có giá trị không đồng nghĩa `emailVerified` đúng; claim trong token cũ cũng không phải dữ liệu thời gian thực.
- Cấu hình xác minh email của realm cần được đánh giá cùng đúng đường cập nhật, luồng khôi phục và nguồn dữ liệu có thẩm quyền.
- Thao tác quản trị có thể thay email mà không có bằng chứng từ hộp thư; không đặt trạng thái xác minh thành công chỉ để bỏ qua lỗi quy trình.
- Luồng triển khai cần xử lý liên kết cũ, yêu cầu đồng thời, gửi lại thư, nguồn liên kết và thông báo thay đổi một cách nhất quán.