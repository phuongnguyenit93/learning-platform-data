# Bí mật SMTP, LDAP và nhà cung cấp danh tính

## Mục tiêu và phạm vi

Keycloak cần giao tiếp với các hệ thống bên ngoài để gửi email, tìm người dùng trong thư mục và chuyển tiếp đăng nhập tới nhà cung cấp danh tính. Những kết nối đó thường dùng thông tin xác thực của chính hệ thống Keycloak. Nếu quản lý không tốt, một mật khẩu SMTP hoặc LDAP bị lộ có thể mở rộng sự cố từ đăng nhập sang email doanh nghiệp và dữ liệu danh tính.

Trong chương **Khóa và bí mật**, bài học này giúp bạn:

- Xác định đúng bí mật của SMTP, LDAP và nhà cung cấp danh tính, cùng phạm vi quyền mà mỗi bí mật trao cho Keycloak.
- Tách giá trị bí mật khỏi cấu hình có thể đưa vào Git, bản xuất realm và quy trình triển khai.
- Sử dụng tham chiếu Vault tại các trường Keycloak hỗ trợ, bảo vệ đường cung cấp bí mật tới từng node.
- Xoay, thu hồi và kiểm chứng bí mật mà không nhầm thành công của phiên cũ với thành công của thông tin xác thực mới.

Các ví dụ dùng một realm `learning`, kết nối SMTP gửi email cho học viên, LDAP doanh nghiệp và một IdP OIDC bên ngoài. Nội dung áp dụng cho hạ tầng bảo mật chung, độc lập ngôn ngữ lập trình và framework ứng dụng. Các giá trị tên người dùng, domain, đường dẫn và phiên bản bí mật trong bài đều là dữ liệu minh họa.

## 1. Ba kết nối, ba loại quyền khác nhau

### 1.1. Keycloak không chỉ là nơi phát hành token

Khi đóng vai trò máy chủ danh tính, Keycloak phát hành token cho ứng dụng. Khi kết nối ra ngoài, Keycloak lại đóng vai trò **bên sử dụng dịch vụ** và phải chứng minh danh tính với hệ thống đích.

```mermaid
flowchart LR
    S[Kho quản lý bí mật] -->|Cấp đúng bí mật cho workload| K[Keycloak]
    K -->|Tài khoản hoặc credential gửi thư| M[SMTP]
    K -->|Bind DN và bind credential| L[LDAP]
    K -->|Client ID và client secret| I[IdP OIDC bên ngoài]
    I -->|Kết quả xác thực theo giao thức| K
    K -->|Phiên và token của realm| A[Ứng dụng]
```

Không dùng một mật khẩu chung cho cả ba kết nối. Mỗi hệ thống đích cần một danh tính kỹ thuật riêng, phạm vi quyền phù hợp và lịch thu hồi độc lập.

| Kết nối | Danh tính thường gặp | Bí mật thường gặp | Quyền cần giới hạn |
|---|---|---|---|
| SMTP dùng xác thực bằng mật khẩu | Tài khoản gửi thư hoặc username SMTP | Mật khẩu dịch vụ, app password hoặc SMTP credential | Gửi từ các địa chỉ được cho phép, giới hạn đích/tần suất nếu dịch vụ hỗ trợ |
| SMTP dùng cơ chế token | OAuth client được máy chủ mail chấp nhận | Client credential để lấy token, cùng access token ngắn hạn lúc chạy | Quyền gửi thư đúng tài khoản hoặc phạm vi ứng dụng cần thiết |
| LDAP simple bind | Bind DN của tài khoản kỹ thuật | Bind credential | Đọc/tìm kiếm thuộc tính và nhánh thư mục cần thiết; chỉ cấp quyền ghi khi có yêu cầu |
| IdP OIDC bên ngoài | Client được đăng ký tại IdP ngoài cho Keycloak | Client secret khi chọn phương thức xác thực dùng shared secret | Chỉ phục vụ tích hợp, redirect URI và scope đã xác định |

Một username, Bind DN hay client ID thường là định danh cấu hình, không có tính bí mật tương đương mật khẩu. Tuy vậy, chúng vẫn là dữ liệu hạ tầng cần được quản lý, tránh công bố cùng chi tiết mạng và tài khoản không cần thiết.

### 1.2. Những bí mật dễ bị nhầm lẫn

**Mật khẩu bind LDAP khác mật khẩu của người dùng LDAP.** Tài khoản bind giúp Keycloak thực hiện các thao tác được cấp quyền trong thư mục. Việc đổi mật khẩu bind không phải thao tác đổi mật khẩu toàn bộ nhân viên.

**Client secret của IdP bên ngoài khác client secret của ứng dụng đăng ký trong Keycloak.** Trong tích hợp broker OIDC, Keycloak là client tại máy chủ IdP ngoài. Bí mật phải khớp với bản đăng ký ở máy chủ đó. Đổi secret của một client ứng dụng phía Keycloak không tự cập nhật kết nối tới IdP ngoài.

**Chứng thư công khai không phải shared secret.** Với SAML hoặc phương thức xác thực bằng chữ ký, cần quản lý khóa riêng và tập chứng thư tin cậy theo cơ chế tương ứng. Không tự điền một client secret OIDC vào tích hợp SAML vì hai bên đều được gọi là nhà cung cấp danh tính.

**Khóa ký realm khác credential kết nối ra ngoài.** Thay mật khẩu SMTP không xoay khóa ký access token. Thay client secret của IdP ngoài cũng không tự vô hiệu hóa mọi token mà Keycloak đã phát hành cho các ứng dụng.

## 2. Bí mật có thể lộ ở đâu?

Một trường có dấu chấm che mật khẩu trong Admin Console chỉ giảm việc nhìn thấy trên màn hình. Nó không chứng minh giá trị được mã hóa trong mọi nơi lưu trữ, không chứng minh mọi API đều che giống nhau và không ngăn người có quyền thực thi trong tiến trình đọc bí mật lúc sử dụng.

Các điểm cần xét trong mô hình đe dọa:

| Điểm tiếp xúc | Tình huống rò rỉ | Kiểm soát cần có |
|---|---|---|
| Git và file cấu hình | Commit mật khẩu, kể cả xóa ở commit sau | Chỉ lưu tham chiếu; phát hiện bí mật và thu hồi giá trị đã lộ |
| Admin API, bản xuất realm, công cụ quản trị | Lưu response, request body hoặc dữ liệu xuất vào thư mục chia sẻ | Giới hạn quyền, xem đầu ra là dữ liệu nhạy cảm cho đến khi xác minh |
| CI/CD | In biến, chạy chế độ shell tracing, lưu toàn bộ artifact triển khai | Truyền bí mật qua cơ chế được quản lý, che log và hạn chế người đọc artifact |
| Container hoặc máy chủ | Nhúng secret vào image, file quyền rộng, mount chung quá nhiều | Cấp quyền tối thiểu cho workload và giới hạn đường cung cấp |
| Log và tracing | Ghi mật khẩu bind, header Authorization, token hoặc URL có credential | Ghi mã lỗi và metadata cần thiết; lọc dữ liệu trước khi gửi hệ thống log |
| Bản sao lưu và bộ nhớ chẩn đoán | Database backup, snapshot, crash dump chứa dữ liệu nhạy cảm | Mã hóa, phân quyền, thời hạn lưu và quy trình tiêu hủy phù hợp |
| Đầu kết nối được cấu hình | Đổi SMTP host hoặc token endpoint sang máy chủ do kẻ tấn công kiểm soát | Bảo vệ quyền sửa cấu hình, kiểm soát egress, xác minh endpoint và TLS |

Đặc biệt, quyền **thay đổi nơi Keycloak gửi thông tin xác thực** là quyền nhạy cảm. Một endpoint do kẻ tấn công quản lý có thể có chứng thư TLS hợp lệ. TLS không tự xác nhận rằng đó là hệ thống mà tổ chức cho phép nhận bí mật.

Các nguyên tắc chung về vòng đời, phân quyền, kiểm toán và phân phối bí mật được trình bày trong [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html). Phần tiếp theo áp dụng chúng vào ba luồng cụ thể của Keycloak.

## 3. Tách cấu hình khỏi giá trị bí mật

### 3.1. Hai mặt phẳng cần quản lý

Có thể tách thành:

- **Cấu hình tích hợp:** realm, alias của provider, hostname, port, Bind DN, client ID, TLS, scope và tên tham chiếu bí mật.
- **Giá trị bí mật:** mật khẩu hoặc client secret thật, phiên bản, thời điểm hết hạn, quyền truy cập và trạng thái thu hồi.

Ví dụ bản ghi triển khai được phép đưa vào kho cấu hình nội bộ:

```yaml
# Mô tả ý định triển khai, không phải schema import realm của Keycloak.
realm: learning
connections:
  smtp:
    host: smtp.example.org
    username: keycloak-learning
    secretRef: learning/smtp-password
  ldap:
    bindDn: cn=keycloak-reader,ou=service,dc=example,dc=org
    secretRef: learning/ldap-bind-password
  externalOidc:
    alias: corporate-idp
    clientId: keycloak-learning-broker
    secretRef: learning/corporate-idp-secret
```

`secretRef` ở ví dụ là tên tham chiếu trong quy trình triển khai, không phải một trường chuẩn mà Keycloak tự hiểu ở mọi cấu hình. Pipeline hoặc cơ chế Vault phải ánh xạ nó sang đúng cách tiêu thụ được hỗ trợ.

Bản ghi quản lý bí mật có thể chứa metadata sau mà không cần chứa giá trị:

| Thuộc tính | Ví dụ |
|---|---|
| Mục đích | LDAP bind của realm learning |
| Chủ sở hữu | Nhóm quản lý danh tính |
| Hệ thống đích | ldap.example.org |
| Tài khoản hoặc client | keycloak-reader |
| Tham chiếu kho | learning/ldap-bind-password |
| Phiên bản đang dùng | v12 |
| Thời hạn/đợt xoay kế tiếp | Theo chính sách và hạn của hệ thống đích |
| Nơi tiêu thụ | Các node Keycloak của production |
| Cách xác minh | Tạo kết nối bind mới và thử truy vấn hợp lệ |
| Cách thu hồi | Đổi mật khẩu hoặc vô hiệu hóa tài khoản tại LDAP |

Không dùng hash thô của mật khẩu ngắn làm mã phiên bản hiển thị công khai: nó có thể hỗ trợ dò đoán ngoại tuyến. Nên dùng định danh phiên bản không suy ra giá trị do kho quản lý bí mật cung cấp.

### 3.2. Cất ở Vault không tự giải quyết mọi vấn đề

Một kho quản lý bí mật giúp tập trung cấp quyền, phiên bản và kiểm toán. Đường từ kho đến Keycloak vẫn phải được bảo vệ:

```text
Kho bí mật -> bộ phân phối/agent/volume -> file hoặc provider -> Keycloak -> hệ thống đích
```

Ở mỗi chặng cần biết:

1. Ai được đọc giá trị?
2. Giá trị được ghi ra ổ đĩa hoặc log ở đâu?
3. Cập nhật mất bao lâu và có nguyên tử không?
4. Node nào còn giữ phiên bản cũ?
5. Khi kho tạm không khả dụng, hành vi là gì?

Tài khoản workload dùng để lấy secret cũng là một phần của chuỗi tin cậy. Nếu nó được đọc toàn bộ kho sản xuất, việc tách ba mật khẩu không còn giới hạn được phạm vi truy cập khi workload bị xâm phạm.

## 4. Tham chiếu Vault trong Keycloak

### 4.1. Chỉ dùng tại trường được hỗ trợ

Keycloak hỗ trợ sử dụng Vault cho các trường liên quan trong bài này, gồm mật khẩu SMTP, LDAP Bind Credential và Client Secret của IdP OIDC. Cú pháp tham chiếu có dạng:

```text
${vault.<ten-bi-mat>}
```

Ví dụ các giá trị điền vào trường tương ứng của realm `learning`:

| Trường cấu hình | Giá trị tham chiếu minh họa |
|---|---|
| Mật khẩu SMTP | `${vault.smtpPassword}` |
| LDAP Bind Credential | `${vault.ldapBindPassword}` |
| OIDC IdP Client Secret | `${vault.corporateIdpSecret}` |

Không suy rộng rằng mọi trường chứa chữ `password` hay `secret` đều tự xử lý biểu thức này. Khả năng trường, provider, resolver và tùy chọn bật Vault cần đối chiếu với phiên bản triển khai. Xem [Keycloak: Using a vault](https://www.keycloak.org/server/vault).

Biểu thức trên là giá trị cấu hình nguyên văn. Nếu đi qua shell, template engine hoặc công cụ nội suy biến, cần bảo đảm công cụ đó không thay `${vault...}` trước khi Keycloak nhận được.

### 4.2. Ví dụ với file-based vault

File-based vault cho phép Keycloak đọc giá trị từ các file trong thư mục được cấu hình. Nó phù hợp khi hạ tầng đã có cơ chế cung cấp secret dưới dạng file. Đây vẫn là file chứa văn bản bí mật, không phải mã hóa tự động nhờ đổi tên thư mục thành `vault`.

Với resolver mặc định kết hợp realm và tên khóa, tên file minh họa là:

```text
Realm:       learning
Tham chiếu:  ${vault.ldapBindPassword}
File:        learning_ldapBindPassword
Nội dung:    giá trị bind credential thật, chỉ cấp qua kênh bí mật
```

Tên realm và tên khóa có dấu gạch dưới cần tuân thủ quy tắc escaping của resolver. Ví dụ `sso_realm` và `ldap_credential` tương ứng tên file `sso__realm_ldap__credential` khi dùng `REALM_UNDERSCORE_KEY`. Không tự nối chuỗi theo quy tắc khác rồi sửa tham chiếu ngẫu nhiên khi không tìm thấy file. Các quy tắc này được mô tả trong [hướng dẫn Vault của Keycloak](https://www.keycloak.org/server/vault).

Khi vận hành bằng file, cần thiết kế:

- File chỉ được workload và thành phần phân phối được cấp quyền đọc; workload không cần quyền sửa kho nguồn.
- Dữ liệu không nằm trong image, thư mục mã nguồn, log build hay gói hỗ trợ chẩn đoán chung.
- Đường mount và quyền file nhất quán trên mọi node; không mở quyền đọc toàn hệ thống để xử lý lỗi tạm thời.
- Cập nhật giữ nguyên tính toàn vẹn giá trị; tránh để tiến trình đọc đúng lúc file đang bị ghi dở.
- Kiểm tra cách công cụ tạo file xử lý ký tự xuống dòng cuối file, encoding và ký tự đặc biệt. Không mặc định mọi provider tự cắt khoảng trắng.

Tên theo realm giúp ánh xạ secret, nhưng không phải biên cách ly hệ điều hành. Nếu một tiến trình có thể đọc toàn bộ thư mục mount của nhiều realm, một sự cố trong tiến trình có thể làm lộ các giá trị đó. Đánh giá cách ly tenant ở cấp workload và quyền kho, bên cạnh cách đặt tên.

### 4.3. Nếu dùng Kubernetes hoặc một hệ thống phân phối tương tự

Kubernetes Secret là cơ chế cung cấp cấu hình nhạy cảm, nhưng base64 không phải mã hóa. Cần cấu hình bảo vệ dữ liệu lưu trữ, RBAC và quyền tạo workload có thể mount Secret. Secret được đưa vào biến môi trường không tự cập nhật trong tiến trình đang chạy; volume có cơ chế cập nhật riêng và mount bằng `subPath` không nhận cập nhật tự động. Xem [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Ngay cả khi file đã đổi, còn phải xác minh Keycloak và kết nối đang dùng giá trị nào. Không đồng nhất ba mốc sau:

```text
Giá trị mới đã có trong kho
    != giá trị mới đã tới mọi node
    != mọi kết nối mới đã xác thực bằng giá trị mới
```

Nếu phiên bản hoặc provider yêu cầu restart để áp dụng theo cách triển khai đang dùng, đưa restart có kiểm soát vào kế hoạch. Không khẳng định có hot reload chỉ vì nền tảng đã cập nhật nội dung volume.

## 5. SMTP: bảo vệ quyền gửi email

### 5.1. Chọn tài khoản đúng mục đích

Email từ Keycloak có thể phục vụ xác minh địa chỉ và khôi phục tài khoản. Mất quyền gửi email có thể làm người dùng không hoàn tất đăng ký hoặc đặt lại mật khẩu; lộ credential có thể bị lợi dụng gửi thư giả mạo trong phạm vi tài khoản được cấp.

Nên tạo tài khoản hoặc credential dành riêng cho Keycloak và môi trường. Không dùng hộp thư cá nhân của quản trị viên, tài khoản quản trị mail hay cùng credential cho staging và production.

Tại **Realm settings → Email**, các phiên bản hiện hành cung cấp cấu hình máy chủ và xác thực. Nếu sử dụng kiểu mật khẩu, Password là bí mật cần quản lý. Nếu triển khai hỗ trợ xác thực bằng token, cần quản lý cả client credential lấy token, URL và scope phù hợp dịch vụ mail. Khả năng của nhà cung cấp mail phải được xác minh riêng; không suy ra từ việc giao diện có một lựa chọn. Tham khảo [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

Phạm vi ví dụ bên dưới dùng **SMTP xác thực bằng mật khẩu** để thể hiện quy trình xoay. Nếu dùng token, thay điểm cấp credential bằng nhà cung cấp OAuth tương ứng và thử cả việc lấy token mới, không chỉ gửi bằng một access token đã cache.

### 5.2. TLS và mật khẩu giải quyết hai lớp khác nhau

Cấu hình cơ chế TLS theo dịch vụ đích: TLS ngay khi kết nối hoặc STARTTLS. Xác minh tên máy chủ và chuỗi tin cậy của chứng thư; không tắt xác minh để vượt lỗi. Không bật mọi lựa chọn TLS cùng lúc chỉ vì nghĩ càng nhiều càng an toàn.

Mật khẩu đúng không bảo vệ được nếu nó được gửi tới một máy chủ giả mà bạn đã cấu hình tin cậy. Ngược lại, TLS đúng không sửa được quyền gửi quá rộng của một tài khoản SMTP.

Không nhúng username/password vào URL hoặc lệnh kiểm tra để rồi lưu trong lịch sử shell. Với công cụ chẩn đoán, dùng cách nhập tương tác hoặc nguồn bí mật được bảo vệ, và tắt chế độ ghi lại dữ liệu xác thực.

### 5.3. Kiểm tra SMTP phải đi đến kết quả gửi

Sau khi cập nhật bí mật:

1. Tạo một phiên SMTP mới từ node đang kiểm tra.
2. Xác minh kết nối và xác thực thành công với phiên bản credential mới.
3. Gửi thư thử đến hộp thư kiểm soát được.
4. Kiểm tra dịch vụ mail đã nhận và thư đến nơi phù hợp, không chỉ một thao tác lưu cấu hình thành công.
5. Chạy một luồng email đại diện của realm bằng tài khoản thử, với giới hạn tần suất hợp lý.

Không gửi liên kết khôi phục hoặc mã xác minh thật tới địa chỉ của người vận hành để tiện quan sát. Dùng tài khoản thử và hộp thư thử được kiểm soát.

Nếu SMTP hỗ trợ nhiều credential hoạt động đồng thời, tạo credential mới trước, chuyển Keycloak, kiểm chứng rồi thu hồi credential cũ. Nếu không hỗ trợ, cần cửa sổ phối hợp để đổi tại máy chủ mail và cập nhật mọi node trong khoảng gián đoạn đã chấp nhận.

## 6. LDAP: giới hạn quyền của tài khoản bind

### 6.1. Cấp quyền theo nhu cầu federation

Với nhu cầu tìm và đọc người dùng, bind account chỉ nên được đọc những nhánh và thuộc tính cần thiết. Không cấp quyền quản trị domain hoặc ghi toàn bộ thư mục chỉ để việc kiểm tra kết nối dễ thành công.

Nếu yêu cầu thực tế bao gồm ghi thuộc tính hoặc cập nhật mật khẩu, phải cấp đúng quyền cho các thao tác đó, thử riêng và ghi rõ lý do. Chế độ chỉnh sửa trong Keycloak không thay thế ACL ở LDAP. Một tài khoản có quyền ghi rộng vẫn có thể bị lạm dụng bên ngoài Keycloak nếu credential bị lộ.

Tại **User federation → provider LDAP**, Bind DN xác định tài khoản và Bind Credential là bí mật tương ứng. Kết nối LDAP qua TLS cần cấu hình tin cậy chứng thư ở phía máy chủ Keycloak. Cách cấu hình federation và TLS được mô tả trong [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

Không coi simple bind qua kết nối không được bảo vệ là chấp nhận được chỉ vì LDAP nằm trong mạng nội bộ. Với LDAPS hoặc STARTTLS, thử lỗi chứng thư, tên máy chủ và trường hợp không thiết lập được bảo vệ đường truyền theo chính sách đã chọn.

### 6.2. Test connection khác test authentication

Có thể kết nối được TCP tới LDAP nhưng bind thất bại vì mật khẩu sai. Có thể bind thành công nhưng không tìm được người dùng vì ACL hoặc base DN sai. Vì vậy, phân tách kết quả:

| Kiểm tra | Chứng minh được gì? | Chưa chứng minh được gì? |
|---|---|---|
| DNS/TCP/TLS | Tìm được máy chủ, thiết lập kết nối và tin cậy đường truyền | Bind credential đúng |
| Bind mới bằng tài khoản dịch vụ | Credential được LDAP chấp nhận tại endpoint đó | Đủ quyền tìm kiếm hoặc ghi |
| Truy vấn người dùng thử | Base DN, bộ lọc và quyền đọc phù hợp cho trường hợp thử | Toàn bộ nhánh thư mục đều hoạt động |
| Đăng nhập bằng người dùng thử | Luồng federation cần thiết hoạt động | Mọi node đều đã dùng credential mới |
| Đồng bộ có phạm vi kiểm soát | Tác vụ đồng bộ vẫn thực hiện được | Không có lỗi ở những nhóm chưa thử |

Dùng chức năng kiểm tra kết nối/xác thực của provider nếu phiên bản có hỗ trợ, nhưng vẫn thử một hành vi nghiệp vụ đại diện. Người dùng đã có phiên SSO hoặc dữ liệu cache có thể tiếp tục hoạt động khi bind credential mới đang sai, nên việc họ mở được trang ứng dụng không đủ làm bằng chứng.

### 6.3. Chú ý connection pool và bản sao thư mục

Một kết nối đã bind trước khi đổi mật khẩu có thể tiếp tục tồn tại tùy hành vi của máy chủ và pool. Nếu chỉ thử trên kết nối cũ, bạn có thể bỏ sót việc mọi kết nối mới đều thất bại.

Kế hoạch xác minh cần tạo kết nối mới, áp dụng phương án làm mới pool hoặc restart có kiểm soát nếu cần, rồi thử trên các node. Nếu có nhiều máy chủ LDAP, xem xét thời gian sao chép thay đổi credential và cách failover chọn endpoint. Credential hợp lệ tại máy chủ A chưa chứng minh đã hợp lệ tại máy chủ B.

Nếu thư mục chỉ cho một mật khẩu hoạt động cho tài khoản hiện tại, một phương án chuyển tiếp là dùng tài khoản bind kỹ thuật thứ hai với quyền tương đương đã được duyệt, khi chính sách cho phép. Cần cập nhật **cả Bind DN lẫn Bind Credential** đúng cặp. Không tạo tài khoản mới với quyền cao hơn để rút ngắn việc kiểm tra ACL.

## 7. IdP bên ngoài: xoay bí mật của client broker

### 7.1. Xác định nơi sở hữu bí mật

Trong tích hợp OIDC:

```text
Người dùng -> Keycloak -> IdP bên ngoài
                         -> trả kết quả tới callback của Keycloak
Keycloak -> token endpoint của IdP, dùng client authentication theo cấu hình
Keycloak -> tạo hoặc tiếp tục phiên của realm theo chính sách broker
```

Client ID và secret phải thuộc bản đăng ký của Keycloak tại IdP ngoài. Chủ sở hữu IdP ngoài cấp hoặc thu hồi credential; Keycloak là nơi tiêu thụ. Phân công rõ hai bên trước lần xoay, tránh tình trạng một bên chỉ thay giá trị trong giao diện mà bên còn lại chưa tạo credential tương ứng.

Với phương thức client authentication bằng secret, tham chiếu Vault được đặt tại trường **Client Secret** của provider OIDC. Với phương thức dùng khóa/chữ ký, cần quy trình quản lý khóa tương ứng; không tự suy diễn rằng thay Client Secret sẽ thay mọi phương thức xác thực khác.

### 7.2. Một lần đăng nhập thành công có thể chưa dùng secret mới

Nếu người dùng đang có phiên SSO ở Keycloak, quay lại ứng dụng có thể không đi qua IdP ngoài. Ngay cả khi trình duyệt vẫn có phiên tại IdP ngoài, luồng phải thực sự đi qua các bước broker và xác thực client cần kiểm chứng.

Sau cập nhật:

1. Dùng tài khoản thử, khởi tạo luồng đăng nhập qua đúng alias của IdP ngoài.
2. Bảo đảm thực hiện callback và bước trao đổi cần client authentication theo flow đang dùng.
3. Quan sát kết quả ở Keycloak và nhật ký phía IdP ngoài bằng mã tương quan an toàn.
4. Xác nhận đúng bản đăng ký client, endpoint, phương thức xác thực và credential/version mới nếu nhà cung cấp có thông tin đó.
5. Thử trên các node hoặc vùng triển khai đại diện, sau đó thu hồi credential cũ.

Không ghi authorization code, client secret, upstream access token hoặc ID token đầy đủ vào log chỉ để đối chiếu. Khi cần debug tăng mức log, phải biết trường nào có thể xuất hiện và giới hạn thời gian cũng như người truy cập.

### 7.3. Thu hồi credential không đồng nghĩa kết thúc mọi phiên

Thu hồi client secret tại IdP ngoài chặn việc sử dụng credential đó theo chính sách nhà cung cấp, nhưng không mặc nhiên xóa:

- Phiên Keycloak đã tạo trước đó.
- Token mà Keycloak đã phát hành cho ứng dụng.
- Token hoặc phiên phía IdP ngoài được cấp trước khi thu hồi.

Khi xử lý sự cố, xác định riêng có cần kết thúc phiên, thu hồi token hoặc xử lý tài khoản liên kết hay không. Không chọn một hành động chỉ vì tên gọi đều chứa từ “secret” hoặc “token”.

Nếu nhà cung cấp hỗ trợ nhiều secret cùng hoạt động cho cùng client, ưu tiên cửa sổ chuyển tiếp ngắn: thêm mới, cập nhật mọi node, xác minh, rồi thu hồi cũ. Nếu chỉ có một secret, lập lịch phối hợp và dự kiến ảnh hưởng đến đăng nhập mới qua provider đó. Những phiên đang tồn tại không phải bằng chứng không có gián đoạn.

## 8. Runbook xoay bí mật cho cả ba loại kết nối

### Bước 1: Chuẩn bị

Xác định mục đích lần xoay: định kỳ, sắp hết hạn, thay đổi chủ sở hữu hay nghi ngờ rò rỉ. Kiểm kê realm, tài khoản/client, phiên bản đang dùng, node tiêu thụ và hệ thống đích.

Trước khi thay đổi, làm rõ:

- Hệ thống đích có chấp nhận đồng thời hai credential hoặc hai tài khoản tương đương không?
- Giá trị mới được phân phối bằng cách nào và mất tối đa bao lâu?
- Keycloak/provider cần tạo kết nối mới, làm mới cấu hình hay restart không?
- Có tài khoản quản trị khẩn cấp và đường truy cập quản trị không phụ thuộc chính kết nối đang thay đổi không?
- Điều kiện dừng, rollback và thời điểm thu hồi cũ là gì?

Tài khoản khẩn cấp phải được bảo vệ chặt, kiểm toán và thử theo lịch, không biến thành một tài khoản dùng hằng ngày để né IdP doanh nghiệp.

### Bước 2: Cấp giá trị mới ở nguồn sở hữu

Tạo credential bằng cơ chế được nhà cung cấp hỗ trợ. Chọn entropy, thời hạn và phạm vi theo chính sách; không tự đặt một mật khẩu dễ nhớ để gửi qua chat cho người triển khai.

Nếu dùng cơ chế chồng lấn, giữ credential cũ trong khoảng được phê duyệt. Nếu nguồn chỉ có một credential, việc thay đổi bắt đầu cửa sổ có khả năng gián đoạn; cần đồng bộ thời điểm với bên vận hành Keycloak.

### Bước 3: Cập nhật kho và phân phối

Tạo phiên bản mới trong kho, giữ metadata tham chiếu thay đổi và cấp quyền đọc đúng workload. Cập nhật ánh xạ hoặc alias nếu quy trình dùng bí mật có phiên bản bất biến.

Theo dõi từng node đã nhận phiên bản nào bằng metadata của bộ phân phối, không bằng cách in giá trị bí mật. Nếu cần thay thế cặp định danh/credential, bảo đảm hai trường chuyển nhất quán. Một node dùng username mới với mật khẩu cũ có thể tạo ra lỗi và khóa tài khoản ngoài ý muốn.

### Bước 4: Kiểm chứng bằng kết nối và luồng mới

| Loại kết nối | Phép thử tối thiểu có ý nghĩa |
|---|---|
| SMTP | Phiên xác thực mới, gửi thư thử và xác nhận nhận thư |
| SMTP lấy token | Lấy access token mới bằng credential mới rồi gửi thư |
| LDAP | Bind trên kết nối mới, truy vấn được người dùng thử, đăng nhập hoặc tác vụ federation đại diện |
| IdP OIDC | Luồng broker mới có trao đổi token và client authentication đúng cấu hình |

Kiểm tra thêm khởi động lại một node đại diện nếu phù hợp môi trường. Một tiến trình đang giữ credential cũ trong bộ nhớ có thể hoạt động, trong khi node được tạo mới không đọc được file hoặc tham chiếu.

### Bước 5: Thu hồi cũ rồi xác minh lại

Khi mọi nơi tiêu thụ đã chuyển và phép thử đạt, thu hồi credential cũ tại **hệ thống cấp credential**. Xóa bản sao khỏi kho tiêu thụ không tự vô hiệu hóa mật khẩu vẫn được SMTP, LDAP hoặc IdP ngoài chấp nhận.

Sau thu hồi, thực hiện lại phép thử bằng kết nối mới. Nếu có cách kiểm thử an toàn, xác nhận credential cũ không còn được nguồn chấp nhận. Không lặp lại thử mật khẩu sai nhiều lần đến mức kích hoạt khóa tài khoản hoặc cảnh báo tràn ngập.

Cập nhật tồn kho, hạn tiếp theo và bằng chứng đóng thay đổi. Xử lý phiên bản cũ trong backup theo chính sách giữ dữ liệu; không khẳng định bí mật đã biến mất khỏi mọi bản sao chỉ vì đã xóa một entry trong kho.

## 9. Rollback, sự cố rò rỉ và phục hồi

### 9.1. Rollback phải khớp trạng thái ở hai phía

Quay lại cấu hình Keycloak cũ chỉ có tác dụng nếu hệ thống đích còn chấp nhận credential cũ. Nếu nó đã bị thu hồi hoặc mật khẩu nguồn đã đổi, khôi phục file cũ sẽ làm lỗi kéo dài.

Với xoay định kỳ dùng hai credential, rollback có thể quay về giá trị cũ còn an toàn trong cửa sổ đã định. Với mô hình một credential, thường cần phối hợp đặt lại ở nguồn hoặc cấp một giá trị mới khác. Ghi rõ hành động tại kho và tại nhà cung cấp; không mô tả rollback bằng một câu chung “restore config”.

### 9.2. Bí mật đã lộ cần được thu hồi, không chỉ xóa dấu vết

Nếu một secret bị commit vào Git hoặc xuất hiện trong log:

1. Xác định credential, môi trường, quyền và thời gian có thể bị sử dụng.
2. Thu hồi hoặc thay thế tại hệ thống đích, phân phối giá trị mới và kiểm chứng các luồng cần thiết.
3. Điều tra hành vi sử dụng bất thường tại SMTP, LDAP hoặc IdP ngoài.
4. Xử lý các bản sao trong Git, artifact, log hoặc kênh chia sẻ theo chính sách tổ chức.
5. Sửa nguyên nhân rò rỉ để lần xoay tiếp theo không lặp lại.

Xóa dòng khỏi nhánh Git hiện tại không làm credential mất hiệu lực. Khi credential cũ có khả năng bị kẻ khác sử dụng, không kéo dài cửa sổ chồng lấn chỉ để tránh một chút gián đoạn. Đồng thời, không rollback về giá trị đã bị lộ.

Hậu quả cần đánh giá theo từng quyền: SMTP có thể bị lạm dụng gửi thư; LDAP có thể bị đọc hoặc thay đổi dữ liệu trong phạm vi ACL; client secret của IdP có thể bị dùng ở những flow và điều kiện mà bản đăng ký client cho phép. Không khẳng định lộ bất kỳ một secret nào cũng tự động cho phép đăng nhập thành mọi người dùng.

### 9.3. Sao lưu realm chưa đủ để khôi phục kết nối

Một bản sao cấu hình chỉ giữ `${vault.ldapBindPassword}` cần kho ngoài và mapping tương ứng mới hoạt động. Ngược lại, bản sao có giá trị cũ có thể không dùng được vì hệ thống đích đã thu hồi nó.

Kịch bản phục hồi phải kiểm tra:

- Quyền workload lấy secret ở môi trường phục hồi.
- Tên realm, resolver, alias và đường mount còn khớp nhau.
- Hệ thống đích chấp nhận đúng credential được khôi phục hoặc cấp lại.
- Truststore/chứng thư và DNS/egress vẫn đúng.
- Không hồi sinh một giá trị đã bị thu hồi vì sự cố.

Thử phục hồi bằng một luồng mới của từng kết nối. Trạng thái tiến trình “running” không chứng minh gửi email, bind LDAP và đăng nhập broker đã hoạt động.

## 10. Quan sát và phân quyền vận hành

### 10.1. Thu thập kết quả, không thu thập bí mật

Những dữ liệu quan sát hữu ích gồm:

- Kết quả kết nối theo loại provider, realm và vùng/node.
- Mã lỗi hoặc nhóm lỗi: DNS, TLS, timeout, xác thực, thiếu quyền, bị giới hạn tần suất.
- Phiên bản bí mật theo metadata được quản lý.
- Thời điểm đổi cấu hình, người hoặc workload thực hiện, tham chiếu thay đổi.
- Số lần gửi email lỗi, bind mới lỗi và đăng nhập broker lỗi sau thay đổi.

Tránh dùng user email, token hoặc secret làm nhãn metrics; ngoài rò rỉ dữ liệu, cách đó còn có thể tạo số lượng nhãn quá lớn. Một dashboard xanh cho CPU và health endpoint không thay thế kiểm tra các phụ thuộc xác thực này.

### 10.2. Tách các quyền có tác động khác nhau

| Vai trò vận hành | Quyền cần cân nhắc | Giới hạn cần có |
|---|---|---|
| Quản trị cấu hình realm | Sửa endpoint, provider, tham chiếu | Không mặc định có quyền đọc toàn bộ kho secret |
| Quản trị kho bí mật | Cấp phiên bản và quyền tiêu thụ | Không mặc định có quyền thay flow đăng nhập hoặc client |
| Workload Keycloak | Đọc các secret cần dùng | Không được ghi hoặc đọc mọi môi trường |
| Pipeline triển khai | Phân phối tham chiếu/cấu hình | Hạn chế khả năng xuất giá trị thật vào log và artifact |
| Người ứng cứu | Thao tác khẩn cấp theo phạm vi sự cố | Có kiểm toán và thời hạn quyền phù hợp |

Sự tách biệt này giảm thao tác nhầm và phạm vi lộ lọt. Nó không tạo cách ly tuyệt đối nếu một người vẫn có quyền điều khiển tiến trình Keycloak hoặc thay endpoint tùy ý. Đánh giá quyền hiệu lực, không chỉ tên role trong giao diện.

## 11. Bài tập tình huống

Realm `learning` có ba node Keycloak. SMTP cho phép hai app password hoạt động đồng thời. LDAP chỉ cho một mật khẩu hiện hành của tài khoản bind. IdP ngoài cho phép hai client secret với hạn dùng riêng.

Đội vận hành cập nhật file secret trên hai node, nhưng node thứ ba không nhận bản mới. Dashboard hệ thống vẫn xanh. Đăng nhập của quản trị viên vẫn thành công vì đã có phiên SSO.

**Cần giải quyết:**

1. Vì sao các dấu hiệu đang quan sát chưa đủ để đóng lần xoay?
2. Cần thử gì cho từng kết nối?
3. Xử lý LDAP thế nào nếu không có cửa sổ chấp nhận mật khẩu cũ và mới?
4. Khi nào được thu hồi credential SMTP và IdP cũ?

**Hướng phân tích:**

- Health của tiến trình và phiên SSO hiện hữu không chứng minh credential mới được dùng. Node thứ ba có thể tiếp tục dùng giá trị cũ, hoặc sẽ lỗi khi phải tạo kết nối mới.
- Với SMTP, thử một phiên xác thực và gửi thư mới trên các node. Với LDAP, tạo bind mới và truy vấn phù hợp. Với IdP, thực hiện luồng broker thật tới bước client authentication cần kiểm chứng.
- Với LDAP, có thể phối hợp cửa sổ ngắn để đổi đồng thời hoặc dùng bind account thứ hai có quyền đúng phạm vi nếu chính sách cho phép. Phải cập nhật đúng cặp Bind DN/credential và kiểm tra các LDAP replica.
- Chỉ thu hồi SMTP và IdP cũ khi các node đã nhận phiên bản mới và các luồng mới đạt. Sau thu hồi phải thử lại, vì giai đoạn chồng lấn có thể che việc một node vẫn dùng giá trị cũ.

Mẫu biên bản hoàn thành có thể chỉ chứa metadata:

```text
Realm và tích hợp: learning / loại kết nối
Credential identity: tài khoản hoặc client ID
Kho/alias và phiên bản mới: tham chiếu, không có giá trị
Các node đã nhận: danh sách và thời điểm
Phép thử kết nối mới: kết quả, mã tương quan
Phép thử nghiệp vụ: gửi thư / federation / broker
Thu hồi credential cũ: thời điểm và hệ thống thực hiện
Kiểm chứng sau thu hồi: kết quả
Hạn tiếp theo, chủ sở hữu, tham chiếu thay đổi: theo quy trình
```

Quản lý tốt bí mật tích hợp đòi hỏi theo dõi cả **nơi cấp**, **nơi lưu**, **nơi phân phối**, **nơi dùng** và **nơi thu hồi**. Chỉ khi một kết nối mới được xác thực đúng bằng phiên bản mới và giá trị cũ đã mất quyền tại hệ thống đích, lần xoay mới có bằng chứng hoàn thành phù hợp.