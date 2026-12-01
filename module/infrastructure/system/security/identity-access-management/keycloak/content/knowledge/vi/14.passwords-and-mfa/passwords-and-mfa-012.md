# Xác thực bằng chứng thư máy khách hoặc Kerberos theo bối cảnh

Keycloak có thể xác thực người dùng bằng chứng thư X.509 của phía máy khách hoặc bằng Kerberos/SPNEGO. Hai phương thức này hữu ích khi tổ chức đã có hạ tầng quản lý thiết bị, PKI hoặc danh tính doanh nghiệp, nhưng chúng có yêu cầu và ranh giới tin cậy khác nhau.

Chứng thư gắn việc xác thực với private key và chính sách cấp chứng thư. Kerberos dựa vào ticket do hạ tầng Kerberos cấp, thường phục vụ đăng nhập tích hợp trên máy doanh nghiệp. Cả hai vẫn cần ánh xạ đúng danh tính về user Keycloak và không tự thay thế việc kiểm tra quyền ở ứng dụng.

Bài học tập trung vào kiến trúc, cấu hình quản trị và điều kiện triển khai chung, không đi vào mã tích hợp riêng của Java hay Spring.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt chứng thư TLS của server, chứng thư phía máy khách và xác thực OAuth client.
- Chọn bối cảnh phù hợp cho X.509 hoặc Kerberos mà không nhầm chúng là cùng một cơ chế.
- Giải thích trust, validation và ánh xạ user trong đăng nhập bằng chứng thư.
- Mô tả các thành phần KDC, principal, SPN, keytab và browser SPNEGO.
- Thiết kế chính sách fallback, MFA và mức xác thực phù hợp.
- Kiểm thử qua reverse proxy, cụm nhiều node và vòng đời credential.

## 2. Chọn theo môi trường đang có

| Bối cảnh | Cơ chế có thể phù hợp | Điều kiện chính |
| --- | --- | --- |
| Tổ chức có PKI, smart card hoặc credential chứng thư được quản lý | X.509 client certificate user authentication | Quản lý cấp/thu hồi chứng thư, private key, TLS và user mapping |
| Máy nhân viên dùng domain/Kerberos và cần SSO tích hợp | Kerberos/SPNEGO | KDC, ticket của user, service principal, keytab và browser policy |
| Dịch vụ gọi token endpoint bằng danh tính ứng dụng | OAuth client authentication bằng mTLS hoặc cơ chế khác | Cấu hình client và credential của ứng dụng |
| Người dùng công khai trên thiết bị không được quản lý | Cần đánh giá phương thức khác hoặc fallback phù hợp | Không thể giả định có cert, ticket hoặc cấu hình browser doanh nghiệp |

Bảng không có nghĩa mọi tổ chức nên triển khai cả hai. Hạ tầng cấp và quản lý credential là một phần đáng kể của phương án, không chỉ một execution cần bật trong Browser flow.

### 2.1. Định nghĩa chính sách trước khi bật

Cần trả lời:

```text
Đang xác thực con người, thiết bị hay ứng dụng?
Ai cấp credential và ai chịu trách nhiệm thu hồi?
Danh tính nào được ánh xạ về user nào?
Có bắt buộc phương thức này hay cho phép fallback?
Yêu cầu MFA, mức xác thực và độ mới là gì?
Nếu hạ tầng phụ trợ không sẵn sàng thì xử lý thế nào?
```

Một chứng thư máy dùng chung không tự chứng minh cá nhân đang ngồi trước máy. Một ticket Kerberos hợp lệ cũng không tự chứng minh user vừa thực hiện MFA trong thời gian gần đây.

## 3. Phân biệt ba vai trò của chứng thư

| Loại/vai trò | Ai trình bày | Ai được xác thực |
| --- | --- | --- |
| Server TLS certificate | Keycloak hoặc reverse proxy tới browser | Endpoint server mà browser đang kết nối |
| Client TLS certificate cho đăng nhập user | Browser/thiết bị/authenticator tới bên kết thúc TLS | Danh tính theo chứng thư cần được ánh xạ thành user |
| Certificate cho OAuth client authentication | Ứng dụng tới endpoint Keycloak phù hợp | Client/application, có thể là service account |

Bật **Client authentication** trên một OIDC client không đồng nghĩa đã bật đăng nhập user bằng chứng thư. Ngược lại, thêm X509 authenticator vào Browser flow không tự biến mọi access token thành token ràng buộc với chứng thư.

Token được ràng buộc mTLS và xác thực user bằng X.509 là các khả năng cần thiết kế riêng. Không coi việc đã dùng cert lúc đăng nhập là bằng chứng mọi API request sau đó đều cần cùng cert.

## 4. Luồng X.509 user authentication

Một luồng khái niệm:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Browser và kho khóa
    participant TLS as Điểm kết thúc TLS tin cậy
    participant KC as Keycloak
    participant US as User storage
    U->>B: Mở yêu cầu đăng nhập
    B->>TLS: TLS handshake và client certificate nếu được yêu cầu
    TLS->>TLS: Kiểm tra chứng thư và bằng chứng giữ private key
    TLS->>KC: Request cùng thông tin chứng thư đáng tin cậy
    KC->>KC: Kiểm tra chính sách X.509 áp dụng
    KC->>US: Ánh xạ danh tính từ chứng thư
    US-->>KC: User phù hợp
    KC-->>B: Tiếp tục flow và trả kết quả giao thức
```

Nếu TLS kết thúc trực tiếp tại Keycloak, Keycloak nhận thông tin client certificate từ kết nối đó. Nếu TLS kết thúc ở proxy, cần một cơ chế truyền thông tin chứng thư được bảo vệ đúng.

Một bản sao public certificate tự nó không chứng minh người gửi có private key. Bằng chứng sở hữu trong TLS và ranh giới tin cậy truyền thông tin là phần thiết yếu của thiết kế.

## 5. Điều kiện của chứng thư và private key

### 5.1. Phía người dùng

Browser hoặc nền tảng cần truy cập được credential chứa chứng thư và private key phù hợp, ví dụ qua kho chứng thư hệ điều hành hoặc smart card có middleware được hỗ trợ.

Cần kiểm tra:

- Browser có nhìn thấy credential dùng cho client authentication không.
- User có thể mở khóa private key bằng cơ chế được quản lý không.
- Chuỗi chứng thư cần thiết có sẵn không.
- Chứng thư còn hiệu lực và đúng mục đích sử dụng không.
- Policy thiết bị/browser có cho phép lựa chọn chứng thư đúng không.

Không gửi file private key hoặc gói xuất có khóa bí mật vào ticket hỗ trợ để “kiểm tra kết nối”. Public certificate cũng có thể chứa dữ liệu cá nhân cần giới hạn chia sẻ, nhưng nó không thay thế private key.

### 5.2. Phía tin cậy và kiểm tra

Các kiểm tra cần được thiết kế theo chính sách:

| Nhóm | Ví dụ |
| --- | --- |
| Chuỗi tin cậy | Chứng thư nối tới CA/trust anchor được phép |
| Thời gian | Not Before, Not After và thời gian hệ thống |
| Mục đích | Key Usage, Extended Key Usage và certificate policy phù hợp |
| Thu hồi | CRL hoặc OCSP theo khả năng cấu hình |
| Phạm vi CA | Không chấp nhận mọi chứng thư của mọi CA trong một truststore quá rộng |
| Mapping | Danh tính trong chứng thư tìm được đúng một user được phép |

Keycloak hỗ trợ X.509 user authentication và những kiểm tra bổ sung như trạng thái thu hồi, key usage hoặc extended key usage theo cấu hình. Cần đọc khả năng và mặc định của phiên bản thay vì coi mọi kiểm tra tự bật. [Hướng dẫn X.509 user authentication của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_x509).

### 5.3. Thu hồi và tính sẵn sàng

Nếu CRL/OCSP không truy cập được, hệ thống cần một chính sách thất bại rõ ràng. Cho qua khi không xác minh được và từ chối mọi đăng nhập đều có tác động khác nhau.

Chọn theo yêu cầu bảo mật, độ sẵn sàng của PKI và khả năng cache được hỗ trợ. Không chữa một sự cố OCSP bằng việc tắt kiểm tra thu hồi lâu dài mà vẫn giữ tuyên bố bảo vệ cũ.

Thu hồi chứng thư cũng không tự chứng minh mọi phiên/token được tạo từ trước đã bị vô hiệu hóa. Khi xử lý mất private key hoặc smart card, cần xem vòng đời phiên riêng.

## 6. Yêu cầu client certificate tại tầng TLS

Keycloak có tùy chọn `https-client-auth` với các giá trị được tài liệu hóa:

| Giá trị | Ý nghĩa khái quát |
| --- | --- |
| `none` | Không yêu cầu chứng thư client tại tầng TLS này |
| `request` | Có thể chấp nhận kết nối không có cert; nếu cert được cung cấp thì áp dụng kiểm tra liên quan |
| `required` | Yêu cầu cert; kết nối không có cert không được chấp nhận |

Ví dụ phần cấu hình minh họa:

```text
https-client-auth=request
```

Đây chưa phải cấu hình hoàn chỉnh. Còn cần HTTPS server certificate, truststore/mTLS trust và các thiết lập triển khai phù hợp. [Tài liệu mTLS của Keycloak](https://www.keycloak.org/server/mutual-tls).

### 6.1. TLS requirement và flow requirement là hai lớp

`request` ở TLS không có nghĩa X.509 là tùy chọn cho mọi user. Browser flow vẫn có thể yêu cầu X.509 trong phạm vi được thiết kế.

Ngược lại, `required` ở listener TLS có thể chặn request trước khi chúng tới bất kỳ Browser flow nào. Đổi sang một realm khác không tự biến listener đó thành không cần cert.

Trong môi trường có cả đăng nhập cert và user công khai, phải thiết kế điểm truy cập/phạm vi TLS đúng khả năng được hỗ trợ. Không coi một tùy chọn listener là thuộc tính riêng của một realm.

### 6.2. Cert sai có thể thất bại trước flow

Vắng cert và trình bày cert không hợp lệ không nhất thiết có cùng hành vi. Một lỗi handshake có thể xảy ra trước khi Keycloak có cơ hội chuyển sang form mật khẩu.

Khi thử fallback, cần thử cả không có cert và cert hết hạn/sai CA, thay vì giả định mọi trường hợp đều quay về một màn hình.

## 7. Ánh xạ chứng thư thành user

Sau khi xác minh chứng thư theo chính sách, Keycloak cần tìm user tương ứng. Các nguồn định danh và phương thức mapping có thể dựa vào subject, email, thuộc tính hoặc thông tin cert được hỗ trợ.

Một ánh xạ an toàn cần:

1. Định danh được CA cấp theo quy trình đáng tin cậy.
2. Quy tắc trích xuất rõ ràng, không phụ thuộc một regex quá rộng.
3. Kết quả tìm được một user đúng, không tùy ý chọn bản ghi đầu tiên.
4. Những thuộc tính dùng cho mapping không được user tự sửa để giả danh người khác.
5. Có kế hoạch xử lý khi gia hạn, đổi issuer hoặc đổi thông tin định danh.

### 7.1. Không dùng CN như một khóa toàn cục mặc định

Tên hiển thị có thể không duy nhất. Email cũng có thể thay đổi hoặc trùng theo quy tắc realm. Cần chọn trường phù hợp với chính sách cấp cert và quản lý user.

Nếu dùng serial number, phải xem cùng issuer theo ý nghĩa cấu hình. Serial không phải định danh toàn cục của mọi CA. Nếu dùng thumbprint, việc gia hạn/cấp lại cert thường làm thay đổi giá trị đó.

### 7.2. Kiểm tra CA và ranh giới realm

Một truststore được chia sẻ cho nhiều mục đích có thể chứa nhiều CA. Chấp nhận chuỗi TLS tới một CA chưa đủ để cho phép chứng thư đó đăng nhập vào mọi realm.

Cần cấu hình các ràng buộc CA/issuer/policy và mapping tương ứng. Không ánh xạ một chứng thư từ CA không thuộc phạm vi sang user chỉ vì có cùng chuỗi email.

### 7.3. Identity confirmation không phải một yếu tố độc lập

Một màn hình yêu cầu user xác nhận danh tính tìm được có thể giúp UX, nhưng việc bấm xác nhận không tự chứng minh thêm một credential. Các tùy chọn bỏ qua xác nhận danh tính cần được đánh giá theo mapping và chính sách thực, không gọi đó là bật/tắt MFA.

## 8. X.509 sau reverse proxy

Có hai mô hình quan trọng:

| Mô hình | Chứng thư client tới Keycloak theo cách nào |
| --- | --- |
| TLS passthrough | Keycloak trực tiếp xử lý TLS từ phía client |
| TLS kết thúc ở proxy | Proxy cần truyền thông tin cert theo cơ chế lookup được cấu hình |

Nếu dùng header truyền cert, header đó là một phần của ranh giới tin cậy. Không thể chỉ cấu hình Keycloak đọc một header rồi cho Internet truy cập trực tiếp backend.

Cần bảo đảm:

- Chỉ proxy tin cậy có thể đưa request tới đường backend liên quan.
- Proxy xóa/ghi đè header từ client, không giữ một giá trị do client tự khai.
- Chứng thư được gắn vào header chỉ sau quy trình TLS/kiểm tra phù hợp.
- Keycloak dùng đúng cert lookup provider, encoding và chiều dài chain.
- Khi tin kết quả xác minh của proxy, proxy thực sự thực hiện kiểm tra được yêu cầu.

Keycloak cảnh báo việc tin kết quả proxy mà proxy không xác minh client certificate có thể cho phép chứng thư giả được sử dụng để xác thực. Tài liệu cũng mô tả passthrough là cách tránh phải truyền cert qua header trong trường hợp phù hợp. [Hướng dẫn reverse proxy và X.509 của Keycloak](https://www.keycloak.org/server/reverseproxy).

Một kết nối TLS từ proxy tới Keycloak tự nó chỉ chứng minh kênh backend theo cấu hình, không tự chứng minh người dùng ngoài Internet đã trình bày cert nào. Hai chặng cần được nối bằng cơ chế tin cậy đúng.

## 9. Kerberos/SPNEGO trong đăng nhập tích hợp

### 9.1. Các thành phần

| Thành phần | Vai trò |
| --- | --- |
| Kerberos realm | Miền principal và chính sách của hệ thống Kerberos |
| KDC | Cấp ticket theo giao thức và chính sách Kerberos |
| User principal | Danh tính của user, ví dụ `linh@CORP.EXAMPLE.TEST` |
| Service principal | Danh tính dịch vụ nhận ticket, ví dụ HTTP cho hostname Keycloak |
| Keytab | Tệp chứa khóa dịch vụ để phía server xử lý Kerberos theo cấu hình |
| SPNEGO/HTTP Negotiate | Cơ chế browser và server thương lượng xác thực tích hợp qua HTTP |
| User federation | Cách Keycloak tìm và ánh xạ thông tin user liên quan |

**Kerberos realm** không phải **Keycloak realm**. Chúng có thể có quy ước tên liên quan, nhưng là hai khái niệm quản trị khác nhau.

### 9.2. Ví dụ danh tính dịch vụ

```text
Keycloak realm: training
Public Keycloak host: sso.corp.example.test
Kerberos realm: CORP.EXAMPLE.TEST
HTTP service principal: HTTP/sso.corp.example.test@CORP.EXAMPLE.TEST
```

Principal phải phù hợp với hostname và hạ tầng Kerberos thực tế. Không thay hostname công khai bằng IP của container hoặc tên node nội bộ rồi kỳ vọng browser xin cùng service ticket.

## 10. Luồng Kerberos khái niệm

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant OS as Máy có Kerberos client
    participant KDC as KDC
    participant B as Browser
    participant KC as Keycloak
    participant LDAP as User storage
    U->>OS: Đăng nhập môi trường doanh nghiệp
    OS->>KDC: Lấy ngữ cảnh/ticket phù hợp
    B->>KC: Yêu cầu đăng nhập
    KC-->>B: HTTP Negotiate challenge
    B->>OS: Yêu cầu credential dịch vụ
    OS->>KDC: Xin ticket cho HTTP/sso.corp.example.test
    KDC-->>OS: Service ticket
    B->>KC: Authorization: Negotiate [token]
    KC->>KC: Kiểm tra token bằng credential dịch vụ
    KC->>LDAP: Tìm user tương ứng nếu dùng LDAP federation
    LDAP-->>KC: Thông tin user
    KC-->>B: Tiếp tục flow và trả OIDC/SAML result
```

Sơ đồ đã giản lược các thông điệp và trường hợp cache ticket. Keycloak không cần nhận mật khẩu domain của user để xác thực một service ticket theo đường này, và browser không gửi TGT như thể đó là mật khẩu cho website.

Thông điệp HTTP minh họa:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Negotiate
```

Sau đó có thể có request chứa:

```http
Authorization: Negotiate TOKEN_DA_CHE
```

Không chép token thật vào báo cáo. Chỉ nhìn header `Negotiate` cũng chưa đủ để chứng minh mọi bước ánh xạ user và xác thực Kerberos đã thành công.

## 11. Chuẩn bị Kerberos ở ba phía

### 11.1. KDC và service principal

Nhóm quản trị danh tính cần chuẩn bị user principal và service principal HTTP cho endpoint Keycloak công khai. Với Active Directory, cần quản lý SPN và tài khoản dịch vụ đúng quy tắc của hạ tầng; với hệ khác, dùng công cụ và tài liệu của KDC tương ứng.

SPN sai hoặc trùng có thể làm ticket không dành cho đúng service/key. Không sửa bằng cách tùy tiện tắt kiểm tra hoặc hạ các chính sách mã hóa.

### 11.2. Keycloak và keytab

Keycloak cần cấu hình realm Kerberos, service principal, vị trí keytab và các phụ thuộc tên miền/ticket phù hợp.

Keytab là bí mật dịch vụ. Cần:

- Giới hạn quyền đọc cho tiến trình cần dùng.
- Không đưa keytab vào source control, image công khai hoặc ticket.
- Phân phối tới các node được phép theo cơ chế quản lý bí mật.
- Lập kế hoạch xoay khóa, key version và sự nhất quán giữa KDC với các node.
- Giữ thời gian hệ thống và DNS phù hợp.

Keycloak mô tả việc tạo HTTP service principal, cấu hình Kerberos và cấp quyền đọc keytab cho tiến trình server. [Hướng dẫn Kerberos của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_kerberos).

### 11.3. Máy người dùng và browser

Máy cần có ngữ cảnh Kerberos hợp lệ, lấy được service ticket khi cần và browser cho phép gửi credential tích hợp tới đúng endpoint.

Một máy thuộc môi trường doanh nghiệp thường có các chính sách quản trị hỗ trợ, nhưng không nên giả định mọi browser, chế độ riêng tư, thiết bị BYOD hoặc máy ngoài mạng đều hoạt động như nhau.

Cần giới hạn danh sách server được tin cậy cho integrated authentication theo hostname/domain cần thiết. Không mở rộng thành mọi website chỉ để làm một ca đăng nhập thành công.

Các nền tảng có công cụ xem ticket như `klist`. Khi chẩn đoán, nhóm vận hành có thể xác minh ticket dịch vụ cần thiết có tồn tại và còn hiệu lực, nhưng không thu thập hoặc chia sẻ credential/ticket nhạy cảm ngoài phạm vi hỗ trợ.

## 12. Bật Kerberos trong Keycloak và ánh xạ user

### 12.1. Browser flow

Bật execution **Kerberos** trong flow đang có hiệu lực theo chính sách. Tài liệu Keycloak mô tả việc chuyển từ Disabled sang Alternative cho trường hợp tùy chọn hoặc cấu hình bắt buộc theo bối cảnh phù hợp.

Khi có phương thức dự phòng, cần thử browser không gửi ticket. Khi Kerberos là điều kiện bắt buộc, cần chứng minh đường dự phòng không cho user vượt qua yêu cầu đó.

Không chỉ đổi một execution trong flow chưa bind rồi kết luận tính năng đã hoạt động.

### 12.2. Federation phù hợp

Keycloak có các cách tích hợp Kerberos cùng LDAP hoặc provider Kerberos theo khả năng cấu hình.

- Với LDAP federation có hỗ trợ Kerberos, user profile và ánh xạ liên quan được quản lý cùng nguồn LDAP.
- Với provider Kerberos không dùng LDAP theo mô hình tương ứng, không nên kỳ vọng đầy đủ first name, last name hoặc email sẽ tự được cấp như một thư mục người dùng đầy đủ.

Cần kiểm tra principal tìm đúng user, nhất là khi có nhiều Kerberos realm hoặc nhiều namespace trùng tên.

### 12.3. Không cắt realm suffix một cách thiếu kiểm soát

Hai principal như:

```text
linh@REALM-A.EXAMPLE
linh@REALM-B.EXAMPLE
```

không tự là cùng một người chỉ vì cùng phần trước `@`. Cross-realm trust và cấu hình lookup phải giữ được ranh giới danh tính cần thiết.

Nếu mapping hoặc nguồn user làm mất thông tin realm, cần đánh giá va chạm và khả năng ánh xạ sai tài khoản trước khi cho phép nhiều nguồn đăng nhập.

### 12.4. Delegation là yêu cầu khác SSO vào Keycloak

Đăng nhập Kerberos vào Keycloak không đồng nghĩa ứng dụng cần nhận ticket của user để gọi một dịch vụ khác. Credential delegation mở rộng nơi có thể sử dụng credential và có yêu cầu quản trị riêng.

Không bật delegation hoặc nhét credential Kerberos vào token chỉ để đạt SSO thông thường. Tài liệu Keycloak hiện hành cũng nêu các giới hạn và tình trạng deprecation của khả năng delegation; cần kiểm tra trước mọi thiết kế phụ thuộc vào nó.

## 13. MFA, step-up và fallback theo bối cảnh

### 13.1. Không tự gán MFA từ tên phương thức

Chứng thư có private key bảo vệ bằng PIN/smart card có mô hình khác với file private key được nạp tự động trên máy dùng chung. Kerberos từ một phiên đăng nhập domain cũng có thể được tạo bằng các cách khác nhau.

Muốn gán mức ACR/LoA, phải quy định chính xác bằng chứng và chính sách đáp ứng mức đó. Không gán mức mạnh giống nhau cho mọi cert hoặc mọi principal chỉ vì chúng không dùng form mật khẩu tại Keycloak.

### 13.2. Fallback là một đường xác thực đầy đủ

Nếu cert/Kerberos chỉ là phương án tiện lợi, fallback sang mật khẩu và MFA theo chính sách có thể hợp lệ.

Nếu chính sách bắt buộc thiết bị/chứng thư doanh nghiệp, một đường password-only không được trở thành phương án tự động khi người dùng không gửi cert hoặc ticket.

Các tình huống cần quyết định:

| Tình huống | Điều cần xác định |
| --- | --- |
| Không có client cert | Có được fallback không? |
| Client cert sai hoặc bị thu hồi | Từ chối ở TLS/flow thế nào? |
| Không lấy được Kerberos ticket | Đây là thiết bị ngoài phạm vi hay sự cố hạ tầng? |
| Mapping không tìm thấy user | Từ chối, provision có kiểm soát hay chuyển quy trình khác? |
| CA/OCSP/KDC/LDAP không sẵn sàng | Hành vi lỗi nào đáp ứng chính sách? |

Không dùng Allow Access để che một lỗi hạ tầng khi phương thức xác thực đó là yêu cầu bảo vệ.

### 13.3. SSO có thể che bước đang thử

Cookie SSO còn hiệu lực có thể làm người dùng vào ứng dụng mà không chạy lại cert/Kerberos. Thử trong ngữ cảnh sạch để kiểm tra đường xác thực mới, rồi thử riêng việc tái sử dụng phiên.

Nếu hành động cần độ mới hoặc mức cao hơn, cần step-up và kiểm tra tại tài nguyên. Token hết hạn, credential bị thu hồi và phiên SSO hết hạn là các sự kiện khác nhau.

## 14. Chẩn đoán theo tầng

| Hiện tượng | Tầng cần kiểm tra trước |
| --- | --- |
| Browser không hỏi cert | TLS request/required, credential khả dụng, policy chọn cert |
| TLS thất bại trước trang đăng nhập | CA/trust chain, hiệu lực, mục đích cert và cấu hình listener |
| Cert hợp lệ nhưng không đăng nhập đúng user | Identity source, mapping, thuộc tính và phạm vi CA |
| Cert chỉ lỗi khi đi qua proxy | Cert lookup provider, header, encoding, chain và ranh giới backend |
| Không thấy Negotiate challenge | Flow hiệu lực, execution Kerberos và đường request |
| Có challenge nhưng browser không gửi ticket | Ticket client, browser allowlist, hostname và kết nối KDC |
| Có token Negotiate nhưng server từ chối | SPN/service principal, keytab, key version, thuật toán và thời gian |
| Kerberos xác thực được nhưng user/profile sai | Federation, principal lookup và namespace |
| Chỉ một node thành công | Truststore/keytab/provider config và trạng thái rollout giữa các node |
| Logout xong tự vào lại | Cookie cũ hoặc credential OS/cert cho phép một lần SSO mới theo chính sách |

Không mở debug sâu vô thời hạn trong production. Log và gói chẩn đoán có thể chứa principal, dữ liệu cert hoặc token; cần giới hạn thu thập, quyền truy cập và thời gian lưu.

## 15. Ma trận kiểm thử

| Ca | Mục tiêu kiểm chứng |
| --- | --- |
| Cert đúng CA, còn hạn, mapping đúng | Đăng nhập đúng user và đúng client |
| Không có cert | Fallback/từ chối đúng chính sách |
| Cert hết hạn, sai CA hoặc bị thu hồi | Không vượt qua yêu cầu xác thực |
| Cert của thiết bị thay vì cá nhân | Không bị gán nhầm user dựa trên giả định |
| Hai cert có định danh trùng | Không tự chọn sai user |
| Request tự đưa header cert không qua proxy tin cậy | Không được dùng làm bằng chứng xác thực |
| Gia hạn cert hoặc đổi CA | Mapping và trust cập nhật theo kế hoạch |
| Ticket đúng service principal | Kerberos login đúng user |
| Hostname/SPN sai hoặc keytab cũ | Lỗi được phát hiện, không mở đường yếu ngoài chính sách |
| Browser ngoài danh sách tin cậy | Hành vi dự kiến và không gửi credential tới host ngoài phạm vi |
| Hai realm Kerberos có tên user trùng | Namespace không bị hợp nhất sai |
| Provider/PKI phụ trợ lỗi | Fail behavior phù hợp chính sách và quan sát được |
| Đổi node/failover | Kết quả nhất quán trong cụm |
| Tài khoản bị vô hiệu hóa | Phương thức thay thế không làm user vượt trạng thái quản trị |
| Phiên SSO/token đã có trước thu hồi | Hiểu và xử lý đúng vòng đời riêng |

Dùng môi trường thử nghiệm và chứng thư/keytab/ticket thuộc phạm vi quản lý. Báo cáo ghi định danh đã che và kết quả theo tầng, không chứa private key, keytab hoặc token thật.

## 16. Bài thực hành theo hai bối cảnh

### Bối cảnh A: đăng nhập bằng chứng thư

1. Chuẩn bị PKI thử và user thử có mapping rõ ràng.
2. Cấu hình TLS cùng trust phù hợp tại điểm kết thúc TLS.
3. Tạo bản Browser flow tùy chỉnh có X.509 execution theo chính sách.
4. Cấu hình validation và mapping.
5. Thử cert hợp lệ, vắng cert, cert không hợp lệ và cert không ánh xạ được.
6. Nếu có proxy, thử cả ranh giới không tin header tự khai.
7. Thử thay/thu hồi cert và đánh giá phiên đã tồn tại.

### Bối cảnh B: đăng nhập tích hợp Kerberos

1. Ghi hostname Keycloak công khai, Kerberos realm và HTTP principal.
2. Chuẩn bị KDC, keytab và cấu hình client/browser thử nghiệm.
3. Cấu hình federation và Kerberos execution trên flow hiệu lực.
4. Thử lấy service ticket và đăng nhập đúng user.
5. Thử máy không có ticket, principal không map được và node có keytab không phù hợp trong môi trường kiểm thử.
6. Kiểm tra fallback, MFA/mức xác thực và vòng đời phiên.

Một phương án phù hợp cần khớp cả credential, hạ tầng tin cậy, ánh xạ danh tính và cách ứng dụng sử dụng kết quả. Việc bật execution chỉ là một phần; kết quả cần được chứng minh ở các tình huống hợp lệ, từ chối và sự cố của từng tầng.