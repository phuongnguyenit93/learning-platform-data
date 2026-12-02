# Invalid redirect URI, sai client hoặc sai client secret

## 1. Mục tiêu chẩn đoán

Ba nhóm lỗi này thường xuất hiện khi một ứng dụng bắt đầu tích hợp Keycloak, chuyển môi trường, đổi domain hoặc xoay credentials. Chúng có thể tạo ra cùng một biểu hiện bên ngoài là “không đăng nhập được”, nhưng xảy ra ở những bước khác nhau và cần cách kiểm tra khác nhau.

Bài học tập trung vào ứng dụng OAuth 2.0/OpenID Connect dùng Keycloak làm hệ thống danh tính tập trung. Phương pháp áp dụng cho website, ứng dụng desktop, mobile, API client và dịch vụ nền, không phụ thuộc ngôn ngữ lập trình hay framework.

Sau bài học, người học có thể:

- Xác định lỗi nằm ở authorization request, token request hay callback của ứng dụng.
- Đối chiếu `redirect_uri` với client chính xác trong realm chính xác.
- Phân biệt Client ID, tên hiển thị, ID nội bộ và credentials của client.
- Kiểm tra public/confidential client, phương thức xác thực và secret đang được ứng dụng sử dụng.
- Sửa cấu hình theo bằng chứng mà vẫn giữ giới hạn redirect và bảo mật credentials.

Tên tab, chính sách xác thực và nội dung lỗi có thể khác giữa các phiên bản Keycloak. Khi xử lý sự cố, dùng tài liệu tương ứng với bản đang chạy và ghi lại cả HTTP status, mã lỗi OAuth, endpoint và sự kiện phía server. Một thông báo trên giao diện không đủ để kết luận nguyên nhân.

## 2. Đặt lỗi vào đúng bước của luồng

Với Authorization Code, ứng dụng đưa trình duyệt tới Keycloak, nhận authorization code tại callback rồi đổi code lấy token. Người dùng và client được xác thực ở các bước khác nhau.

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant A as Ứng dụng
    participant K as Keycloak
    B->>A: Bắt đầu đăng nhập
    A-->>B: Điều hướng tới authorization endpoint
    B->>K: client_id + redirect_uri + PKCE + state
    K->>K: Kiểm tra realm, client, flow và redirect
    Note over K: Lỗi client/redirect có thể xuất hiện ở đây
    K-->>B: Trang đăng nhập và MFA theo chính sách
    B->>K: Hoàn tất xác thực người dùng
    K-->>B: Redirect tới callback với authorization code
    B->>A: Callback của ứng dụng
    A->>K: Token request + code + redirect_uri + PKCE
    Note over A,K: Confidential client còn phải xác thực client
    K-->>A: Token hoặc lỗi OAuth
```

Sơ đồ mô tả ứng dụng có backend. Với public client, phần đổi code có thể nằm trong ứng dụng desktop, mobile hoặc mã phía trình duyệt theo thiết kế phù hợp. Việc giữ được secret là yếu tố quyết định mô hình client; không phải cứ có màn hình đăng nhập là cần client secret.

| Điểm quan sát | Dấu hiệu thường gặp | Nhánh kiểm tra đầu tiên |
| --- | --- | --- |
| Authorization endpoint, chưa tới trang đăng nhập | Invalid redirect URI, client không tìm thấy hoặc bị vô hiệu hóa | Realm, `client_id`, `redirect_uri`, loại client và flow |
| Token endpoint sau callback | JSON có `invalid_client` | Nhận diện client, phương thức xác thực, credentials |
| Token endpoint sau callback | JSON có `invalid_grant` | Code, redirect của giao dịch, PKCE, thời hạn hoặc việc code đã được dùng |
| Token endpoint khi dùng client credentials | Không cấp token | Xác thực client và quyền dùng grant của dịch vụ |
| Callback ứng dụng trả 404 | Keycloak đã redirect nhưng ứng dụng không có route phù hợp | Route, ingress và public path của ứng dụng |
| Trình duyệt báo CORS | JavaScript không đọc được phản hồi | Origin, CORS và request thực tế; chưa thể kết luận secret sai |

RFC 6749 phân biệt `invalid_client`, `invalid_grant`, `unauthorized_client` và `invalid_request`. Một lỗi xác thực client có thể bắt nguồn từ client không tồn tại, thiếu credentials, credentials sai hoặc cơ chế xác thực không được hỗ trợ; không đồng nhất `invalid_client` với “chắc chắn sai secret”. [Các lỗi tại token endpoint trong RFC 6749](https://datatracker.ietf.org/doc/html/rfc6749#section-5.2)

## 3. Chuẩn bị một bộ dữ liệu đối chiếu

Giả sử hệ thống cần cấu hình như sau:

| Thuộc tính | Giá trị mẫu |
| --- | --- |
| Môi trường | Staging |
| Realm | `workforce` |
| Issuer | `https://sso.staging.example.com/realms/workforce` |
| Client ID | `employee-portal` |
| Client protocol | OpenID Connect |
| Callback của ứng dụng | `https://portal.staging.example.com/oidc/callback` |
| Mô hình ứng dụng | Website có backend giữ credentials |
| Luồng | Authorization Code với PKCE |
| Xác thực client | Cơ chế đã đăng ký cho confidential client |

Dữ liệu mẫu không phải cấu hình mặc định của Keycloak. Khi chẩn đoán, tạo bảng tương tự từ ba nơi:

1. **Cấu hình dự kiến:** tài liệu triển khai hoặc cấu hình được quản lý của môi trường.
2. **Cấu hình Keycloak:** realm và client hiện đang được sử dụng.
3. **Cấu hình hiệu lực của ứng dụng:** giá trị tiến trình thực sự đọc sau khi render biến môi trường, secret reference và cấu hình runtime.

Sau đó đối chiếu với request thực tế. Một file cấu hình đã sửa nhưng chưa được tiến trình nạp lại chưa phải là cấu hình hiệu lực. Một secret trong vault mới cũng chưa chứng minh mọi replica của ứng dụng đang dùng nó.

Không thu thập secret, authorization code, access token hay refresh token vào bảng chẩn đoán. Chỉ ghi tên secret reference, phiên bản secret, thời điểm cập nhật và kết quả kiểm tra. Nếu chia sẻ HAR hoặc ảnh Network, phải loại bỏ các dữ liệu nhạy cảm trước khi gửi.

## 4. Chẩn đoán Invalid redirect URI

### 4.1. Lấy đúng giá trị Keycloak nhận được

Mở công cụ Network của trình duyệt và tìm request tới authorization endpoint của Keycloak. Không chỉ nhìn URL trang ứng dụng hoặc callback đã dự kiến trong tài liệu.

Ví dụ request trước khi URL-encode để dễ đọc:

```text
GET https://sso.staging.example.com/realms/workforce/protocol/openid-connect/auth

client_id=employee-portal
response_type=code
scope=openid
redirect_uri=https://portal.staging.example.com/oidc/callback
state=<giá-trị-của-giao-dịch>
code_challenge=<giá-trị-PKCE>
code_challenge_method=S256
```

Trong request thực, `redirect_uri` được encode để nằm trong query string. Công cụ Network thường có chế độ hiển thị cả dạng raw và dạng đã phân tích. Đối chiếu giá trị tham số đã được parser giải mã đúng một lần; không tự decode lặp lại tới khi URL trông giống mong muốn.

Ví dụ:

```text
redirect_uri=https%3A%2F%2Fportal.staging.example.com%2Foidc%2Fcallback
```

Nếu sau một lần giải mã vẫn nhận `https%3A%2F%2F...`, ứng dụng có thể đã encode hai lần. Nếu tham số chứa query riêng, dấu `&` bên trong callback cũng phải được encode đúng để không biến thành tham số khác của authorization request.

### 4.2. Kiểm tra đúng client trong đúng realm

Trong Admin Console, chọn realm `workforce`, mở client có **Client ID** `employee-portal`, rồi kiểm tra danh sách **Valid Redirect URIs**. Không kiểm tra một client cùng tên ở realm khác hoặc tab Admin Console của một môi trường khác.

Keycloak so sánh redirect URI theo quy tắc đăng ký; tài liệu mô tả so khớp chuỗi chính xác có phân biệt chữ hoa/thường và khả năng dùng wildcard ở cuối mẫu URL. Đăng ký callback đầy đủ giúp giảm sự mơ hồ và giới hạn nơi được nhận authorization code. [Cấu hình redirect URI của OIDC client](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/clients/oidc/con-basic-settings.adoc)

Với callback mẫu đã đăng ký, kiểm tra từng phần:

| URI ứng dụng gửi | Điểm khác cần xem xét |
| --- | --- |
| `http://portal.staging.example.com/oidc/callback` | Scheme là HTTP thay vì HTTPS |
| `https://portal.example.com/oidc/callback` | Domain production thay vì staging |
| `https://portal.staging.example.com:8443/oidc/callback` | Port khác hợp đồng callback |
| `https://portal.staging.example.com/OIDC/callback` | Khác chữ hoa/thường trong path |
| `https://portal.staging.example.com/oidc/callback/` | Thừa dấu `/` cuối |
| `https://portal.staging.example.com/app/oidc/callback` | Thừa hoặc thiếu prefix ứng dụng |
| `https://portal.staging.example.com/oidc/callback?tenant=a` | Có thêm query trong callback |
| `http://localhost:3000/oidc/callback` | Callback local bị dùng trong staging |

Bảng chỉ ra khác biệt để chẩn đoán; không phải mọi biến thể đều phải được thêm vào danh sách cho phép. Chọn một callback chuẩn cho từng ứng dụng và môi trường, rồi làm cho request phát ra tuân theo hợp đồng đó.

Không giả định những chuỗi URL khác nhau sẽ được Keycloak chuẩn hóa thành cùng một URI. Đặc biệt, `localhost`, `127.0.0.1`, tên máy, port động và path khác nhau không nên bị coi là tương đương chỉ vì cùng chạy trên một máy. Ứng dụng native dùng loopback hoặc cơ chế redirect riêng phải theo quy tắc tương ứng với loại ứng dụng và phiên bản triển khai.

### 4.3. Đừng sửa nhầm trường

| Trường cấu hình | Chức năng | Quan hệ với lỗi hiện tại |
| --- | --- | --- |
| Valid Redirect URIs | Giới hạn callback trong luồng đăng nhập | Là nơi đối chiếu `redirect_uri` của authorization request |
| Web Origins | Chính sách CORS cho request từ trình duyệt | Thêm origin không thay cho việc đăng ký callback |
| Home URL | URL về ứng dụng trong những tình huống liên quan | Không mặc nhiên cho phép mọi callback nằm bên dưới URL đó |
| Root URL | Cơ sở cho những URL tương đối theo cấu hình client | Không thay thế kiểm tra callback đã được resolve thực tế |
| Valid post logout redirect URIs | Giới hạn đích điều hướng sau đăng xuất | Dành cho `post_logout_redirect_uri`, không phải callback đăng nhập |

Một lỗi chỉ xảy ra khi đăng xuất cần được điều tra ở luồng logout, không mở rộng callback đăng nhập để thử. Tương tự, trang callback 404 sau khi Keycloak đã redirect không được giải quyết bằng cách thêm một wildcard rộng vào Keycloak.

### 4.4. Query, fragment và trang đích sau đăng nhập

Không dùng callback khác nhau cho từng trang nghiệp vụ nếu ứng dụng có thể dùng một callback ổn định. Ví dụ, callback có thể luôn là `/oidc/callback`; ứng dụng lưu trang đích của giao dịch ở phía server hoặc qua `state` được bảo vệ và kiểm tra.

`state` phải được gắn với giao dịch đăng nhập và xác minh khi trở về. Nếu chứa thông tin điều hướng, ứng dụng vẫn cần giới hạn trang đích hợp lệ để không tạo open redirect ở chính callback.

Không dùng fragment `#...` như một phần URI redirect được đăng ký. Các bản nâng cấp Keycloak đã có thay đổi liên quan so khớp query và wildcard, vì vậy hành vi đã chạy trên một phiên bản cũ không thay thế việc đọc migration guide. [Thay đổi kiểm tra redirect URI khi nâng cấp](https://www.keycloak.org/docs/latest/upgrading/index.html)

### 4.5. Cách sửa có phạm vi rõ ràng

- Nếu request gửi sai callback do cấu hình ứng dụng, sửa cấu hình ứng dụng và kiểm tra giá trị phát ra sau khi triển khai.
- Nếu callback mới là thay đổi sản phẩm đã chủ định, đăng ký chính xác callback đó vào đúng client của đúng môi trường.
- Nếu proxy khiến ứng dụng tự dựng callback từ URL nội bộ, sửa cấu hình external URL và cách ứng dụng tin cậy proxy.
- Nếu một callback cũ không còn được sử dụng, loại bỏ sau khi kiểm tra các bản ứng dụng còn hoạt động.

Không đặt `*` để “xem có chạy không” trên client đang phục vụ người dùng. Sự biến mất của thông báo lỗi khi mở mọi redirect chỉ chứng minh rào chắn đã được nới lỏng; nó không chỉ ra ứng dụng đã dựng URL đúng.

## 5. Callback sai khi có reverse proxy

Có hai hệ thống URL cần phân biệt:

```text
URL công khai của Keycloak
    https://sso.staging.example.com

URL công khai của ứng dụng
    https://portal.staging.example.com

Địa chỉ nội bộ có thể khác
    http://keycloak:8080
    http://portal-backend:8080
```

Keycloak dùng hostname cấu hình để công bố URL của chính nó. Ứng dụng dùng external URL hoặc thông tin proxy đáng tin cậy để dựng callback của ứng dụng. Sửa `KC_HOSTNAME` không tự sửa mọi callback sai mà ứng dụng gửi trong `redirect_uri`.

Hostname của Keycloak ảnh hưởng các URL được công bố như discovery và endpoint. Cấu hình hostname đầy đủ có thể cố định scheme, host, port và path công khai; nó không thay đổi cổng mà tiến trình lắng nghe. [Cấu hình hostname của Keycloak](https://www.keycloak.org/server/hostname)

Các câu hỏi hữu ích:

1. TLS kết thúc tại proxy hay tại ứng dụng/Keycloak?
2. Proxy có gửi thông tin scheme và host công khai đúng không?
3. Thành phần nhận có tin đúng proxy và đúng loại header không?
4. Prefix như `/sso` hoặc `/portal` được giữ hay loại bỏ ở chặng chuyển tiếp nào?
5. Request có thể đi thẳng vào backend để giả mạo forwarded headers không?

Với Keycloak, chọn `forwarded` hoặc `xforwarded` theo cấu hình proxy thực tế. Proxy phải ghi đè các header đó thay vì chuyển tiếp tùy ý giá trị do bên ngoài cung cấp. Hành vi context path cũng cần thống nhất giữa proxy và server. [Hướng dẫn reverse proxy của Keycloak](https://www.keycloak.org/server/reverseproxy)

Ví dụ nguyên nhân:

```text
Người dùng mở:
https://portal.staging.example.com

Backend thấy request từ proxy qua HTTP và dựng:
http://portal-backend:8080/oidc/callback

Keycloak nhận callback nội bộ này và từ chối.
```

Trong trường hợp đó, thêm địa chỉ nội bộ vào Valid Redirect URIs không làm trình duyệt của người dùng truy cập được backend và còn làm cấu hình lệch hợp đồng công khai. Cần sửa cách ứng dụng xác định URL bên ngoài.

## 6. Chẩn đoán sai client

### 6.1. Phân biệt bốn định danh

| Định danh | Ví dụ | Dùng ở đâu |
| --- | --- | --- |
| Realm | `workforce` | Đường dẫn issuer và endpoint theo realm |
| Client ID | `employee-portal` | Tham số OAuth `client_id` |
| Tên hiển thị | `Cổng thông tin nhân viên` | Giao diện quản trị hoặc màn hình cho người dùng |
| ID nội bộ của client | Một UUID trong Admin REST API | Định danh quản trị tài nguyên client |

Authorization request không dùng tên hiển thị hoặc UUID quản trị thay cho Client ID. Một client cùng Client ID ở hai realm vẫn là hai cấu hình khác nhau.

### 6.2. Kiểm tra theo thứ tự

1. Xác nhận issuer đúng môi trường.
2. Xác nhận endpoint thuộc realm đúng.
3. Đối chiếu `client_id` thực tế, kể cả chữ hoa/thường, khoảng trắng và giá trị biến môi trường chưa được thay thế.
4. Kiểm tra client đang enabled và dùng protocol OpenID Connect cho luồng đang thử.
5. Kiểm tra client được phép dùng flow/grant mong muốn.
6. Xác nhận authorization request và token request đang dùng cùng client.

Các lỗi cấu hình thường gặp:

```text
client_id=${OIDC_CLIENT_ID}
```

Giá trị trên có thể bị gửi nguyên văn nếu hệ thống cấu hình không hỗ trợ cách nội suy đã dùng. Hoặc ứng dụng lấy client staging trong bước điều hướng nhưng backend lại lấy client production khi đổi code.

Một cặp request minh họa lỗi:

```text
Authorization request:
realm=workforce
client_id=employee-portal

Token request:
realm=workforce
client_id=employee-portal-api
```

Authorization code thuộc giao dịch và client đã được cấp. Đổi code bằng một client khác không trở thành hợp lệ chỉ vì client thứ hai có secret đúng.

### 6.3. Dùng discovery để giảm nhầm endpoint

Keycloak cung cấp metadata tại:

```text
https://sso.staging.example.com/realms/workforce/.well-known/openid-configuration
```

Đối chiếu `issuer`, `authorization_endpoint`, `token_endpoint` và cơ chế token endpoint được công bố. Đừng dựng token endpoint bằng cách nối chuỗi một base URL chưa kiểm tra, hoặc mặc định mọi hệ thống đều có prefix `/auth`. [Các endpoint OIDC của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers)

Discovery là bằng chứng về endpoint của issuer được cấu hình, không phải lý do để tin một issuer bất kỳ do request bên ngoài cung cấp. Ứng dụng cần có hợp đồng issuer rõ ràng, nhất là khi nhiều tenant dùng nhiều realm.

## 7. Chẩn đoán sai client secret

### 7.1. Trước hết xác định client có cần secret hay không

| Loại ứng dụng | Khả năng giữ bí mật | Mô hình thường dùng |
| --- | --- | --- |
| Website có backend kiểm soát được | Có thể giữ credentials phía server | Confidential client với cơ chế xác thực đã đăng ký |
| Dịch vụ nền | Có thể dùng secret manager hoặc khóa riêng | Confidential client theo luồng được cho phép |
| SPA chạy hoàn toàn trong trình duyệt | Không giữ được secret chung khỏi người dùng | Public client với luồng phù hợp, thường là Code + PKCE |
| Ứng dụng desktop/mobile phân phối cho người dùng | Secret nhúng có thể bị trích xuất | Public client với Code + PKCE và callback phù hợp |

Không sửa một backend confidential thành public chỉ để làm cho token request không cần secret nữa. Đây là thay đổi mô hình bảo mật, không phải phép thử vô hại trên cấu hình production. Ngược lại, không nhúng secret vào JavaScript để đáp ứng một client đã bị cấu hình nhầm là confidential.

Trong Keycloak, khi **Client authentication** bật, xem **Credentials** và **Client Authenticator** của client. Với lựa chọn Client ID and Secret, cần kiểm tra cả secret lẫn cơ chế gửi secret được chấp nhận; một secret đúng gửi bằng phương thức bị cấm vẫn có thể thất bại. [Thông tin xác thực confidential client](https://www.keycloak.org/docs/latest/server_admin/index.html#_client-credentials)

Nếu client dùng signed JWT, certificate hoặc cơ chế khác, việc thêm `client_secret` không phải cách sửa mặc định. Cần chẩn đoán đúng loại credentials đã đăng ký.

### 7.2. Phân biệt các bí mật và token

Client secret dùng để xác thực ứng dụng với Keycloak. Nó khác với:

- Mật khẩu của người dùng.
- Access token hoặc refresh token.
- Authorization code của một lần đăng nhập.
- Registration access token dùng cho quản trị đăng ký client.
- Bí mật của một client khác hoặc của realm/môi trường khác.

MFA và việc người dùng vừa đăng nhập thành công không chứng minh client secret hợp lệ. Nếu trình duyệt đã nhận code nhưng backend báo `invalid_client`, tập trung kiểm tra xác thực client tại token endpoint trước khi thay đổi luồng MFA của người dùng.

### 7.3. Kiểm tra nguồn secret đang có hiệu lực

Tạo bảng kiểm tra bằng metadata của secret:

| Vị trí | Dữ liệu có thể ghi vào hồ sơ sự cố |
| --- | --- |
| Keycloak | Client, phương thức xác thực, thời điểm đổi credentials |
| Secret manager | Tên reference, version được chọn và thời điểm cập nhật |
| Cấu hình triển khai | Reference mà ứng dụng sử dụng |
| Tiến trình đang chạy | Thời điểm khởi động hoặc reload và version secret đã nạp nếu hệ thống có theo dõi |
| Các replica | Replica nào thành công, replica nào thất bại |

Những lỗi hay gặp là secret cũ còn trong biến môi trường, file mount chưa được ứng dụng đọc lại, pipeline ghi nhầm namespace hoặc một phần replica chưa triển khai. Không in toàn bộ biến môi trường hay đọc secret vào log để tìm lỗi.

Kiểm tra tại nơi đọc secret xem có newline, khoảng trắng, dấu nháy được giữ nguyên hoặc giá trị bị encode hai lần không. Đừng tự `trim` mọi secret như một quy tắc sửa lỗi: nếu ký tự đó thuộc bí mật thực, việc xóa nó làm thay đổi credentials. Sửa công đoạn lưu/đọc dữ liệu theo định dạng đã định.

### 7.4. Kiểm tra HTTP request và cách encode

Hai phương thức phổ biến dùng secret có tên metadata là `client_secret_basic` và `client_secret_post`. Hệ thống phải dùng phương thức client được phép sử dụng.

Ví dụ khung request với HTTP Basic; không có secret thật trong ví dụ:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.staging.example.com
Authorization: Basic <CLIENT_CREDENTIALS_ENCODED>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<NEW_CODE>&redirect_uri=https%3A%2F%2Fportal.staging.example.com%2Foidc%2Fcallback&code_verifier=<VERIFIER>
```

Ví dụ với client secret trong form body:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.staging.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=employee-portal&client_secret=<SECRET_FORM_ENCODED>&code=<NEW_CODE>&redirect_uri=https%3A%2F%2Fportal.staging.example.com%2Foidc%2Fcallback&code_verifier=<VERIFIER>
```

Đây là các khung request để đọc cấu trúc, không phải thông điệp có thể gửi nguyên văn. Các placeholder phải được thư viện thay và encode đúng.

Các điểm cần đối chiếu:

- Chọn một cơ chế xác thực client phù hợp; không gửi nhiều bộ credentials xung đột trong cùng request.
- Token endpoint nhận form URL-encoded cho các request mẫu; JSON tùy ý không tương đương form body.
- Với form, các ký tự như `+`, `&`, `=` và `%` trong secret cần được xử lý bởi bộ encode đúng, không nối chuỗi thủ công.
- Với Basic, dùng thư viện OAuth phù hợp để xử lý quy tắc encoding credentials của OAuth trước khi tạo header; Base64 không phải mã hóa bảo mật.
- Không đặt client secret trong query string hoặc URL điều hướng trình duyệt.

Nếu proxy đứng giữa ứng dụng và Keycloak, kiểm tra nó có giữ đúng header xác thực và body hay không bằng dữ liệu đã che bí mật. Không sao chép một header Basic chứa credentials thật vào ticket; chỉ che phần secret trong body nhưng giữ nguyên Basic header vẫn làm lộ bí mật.

### 7.5. Xoay secret và lỗi không liên tục

Sau khi regenerate hoặc xoay credentials, cần xác nhận secret mới đã tới mọi instance sử dụng. Nếu có cơ chế cho phép secret cũ và mới cùng tồn tại trong một thời gian, phải đọc đúng chính sách của phiên bản triển khai. Không giả định secret cũ luôn hợp lệ hoặc luôn bị hủy ngay lập tức.

Quy trình vận hành nên có các mốc quan sát được:

```text
Credentials mới được tạo theo chính sách
    -> cập nhật secret reference/version
        -> ứng dụng nạp credentials mới
            -> mọi replica xác thực thành công
                -> kết thúc giai đoạn chuyển tiếp theo chính sách
```

Nếu chỉ một số request thất bại sau lần triển khai, nhóm instance có cấu hình khác nhau là một giả thuyết mạnh. Đối chiếu phiên bản triển khai và secret reference theo replica trước khi regenerate thêm lần nữa. Regenerate liên tục có thể khiến cả những instance vừa được sửa lại dùng credentials cũ.

## 8. Khi secret đúng nhưng token request vẫn thất bại

### 8.1. `invalid_grant` sau khi nhận authorization code

Một request có thể xác thực client thành công rồi vẫn bị từ chối ở bước kiểm tra grant. Xem lần lượt:

- Code có thuộc cùng realm và client không?
- Code có còn hiệu lực và chưa được dùng không?
- `redirect_uri` trong token request có khớp giá trị đã dùng cho giao dịch không?
- PKCE verifier có thuộc đúng lần bắt đầu đăng nhập không?
- Có callback bị xử lý hai lần hoặc retry đổi code sau một phản hồi không rõ ràng không?

Không dùng lại một authorization code cũ để thử hàng loạt biến thể credentials. Mỗi lần thử đầy đủ cần bắt đầu giao dịch mới và lấy code mới. Nếu một lần đổi code đã thành công nhưng ứng dụng mất phản hồi, request lặp lại có thể thất bại vì code đã được tiêu thụ.

### 8.2. `unauthorized_client` hoặc flow bị tắt

Đối chiếu luồng ứng dụng cần với khả năng được bật cho client. Authorization Code, client credentials và các grant khác không thay thế nhau. Một client được phép đăng nhập người dùng chưa chắc được phép lấy token cho service account.

Không bật thêm Direct Access Grants hay Service Accounts chỉ để tìm một đường lấy token cho mọi tình huống. Nếu dùng client credentials để kiểm tra một dịch vụ vốn đã được thiết kế cho grant đó, kết quả chỉ chứng minh nhánh xác thực ứng dụng tương ứng; nó không kiểm chứng callback, PKCE hay đăng nhập người dùng.

### 8.3. Lỗi của người dùng

Mật khẩu người dùng sai, tài khoản bị khóa, OTP sai hoặc chính sách đăng nhập chặn là nhánh xác thực người dùng. Chúng khác lỗi client secret. Luôn giữ hai câu hỏi riêng:

```text
Người dùng này có xác thực thành công không?
Ứng dụng này có xác thực đúng và được phép dùng grant này không?
```

Điều này giúp tránh sửa credentials của ứng dụng khi vấn đề thuộc người dùng, hoặc nới chính sách người dùng khi vấn đề là secret backend sai.

## 9. Thu thập bằng chứng phía Keycloak

Tìm sự kiện cùng khoảng thời gian với request, đúng realm và client. Hồ sơ sự cố nên chứa:

| Trường | Mục đích |
| --- | --- |
| Thời điểm kèm timezone | Liên kết log giữa ứng dụng, proxy và Keycloak |
| Môi trường, realm, Client ID | Loại nhầm cấu hình |
| Endpoint và phương thức HTTP | Xác định giai đoạn giao thức |
| HTTP status và mã lỗi OAuth | Phân loại phản hồi |
| Correlation/request ID nếu có | Theo dấu một lần thử |
| Replica hoặc node | Tìm sai lệch cấu hình |
| Redirect URI đã loại bỏ dữ liệu nhạy cảm | Đối chiếu callback |
| Loại sự kiện và mã lỗi phía server | Bổ sung ngữ cảnh chẩn đoán |

Keycloak có thể lưu user events khi bật Save events và chọn các loại sự kiện cần lưu, cùng thời gian lưu giữ. Chọn có chủ đích thay vì lưu không giới hạn; sự kiện chỉ xuất hiện khi cấu hình thu thập phù hợp. [Cấu hình audit events](https://www.keycloak.org/docs/latest/server_admin/index.html#_events)

Tên sự kiện cụ thể và chi tiết log có thể khác theo phiên bản hoặc đường xử lý. Dùng event để xác nhận giả thuyết, không giả định một dòng log luôn chứa nguyên nhân gốc. Ví dụ, lỗi credentials có thể cố ý không phân biệt quá chi tiết để tránh lộ thông tin client.

Nếu cần tăng log, giới hạn phạm vi, thời gian và người truy cập. Tắt mức log bổ sung sau khi có chứng cứ. Không yêu cầu người dùng gửi nguyên URL callback có code hoặc toàn bộ header Authorization.

## 10. Quy trình xử lý một sự cố từ đầu tới cuối

### Bước 1: Tái hiện một lần có kiểm soát

Ghi thời điểm, ứng dụng, môi trường, user thử nghiệm và thao tác khởi tạo. Dùng một luồng mới thay vì refresh trang lỗi hoặc phát lại code cũ.

### Bước 2: Xác định request đầu tiên thất bại

Nếu Keycloak chưa cho tới bước đăng nhập, xem authorization request. Nếu callback đã tới ứng dụng, xem lần gọi token endpoint. Nếu token đã được cấp nhưng ứng dụng vẫn báo lỗi, mở nhánh session hoặc xác minh token của ứng dụng; không tiếp tục xoay secret theo quán tính.

### Bước 3: Đối chiếu định danh

Kiểm tra issuer, realm, Client ID, protocol và môi trường giữa trình duyệt, backend và Admin Console.

### Bước 4: Kiểm tra dữ liệu theo nhánh

- Nhánh redirect: giá trị request, danh sách cho phép, callback công khai và proxy.
- Nhánh client: trạng thái, flow, định danh và sự nhất quán giữa các bước.
- Nhánh secret: loại client, authenticator, phương thức HTTP, secret version và replica.

### Bước 5: Thay đổi một nguyên nhân đã có bằng chứng

Sửa cấu hình hoặc công đoạn triển khai cụ thể; tránh đồng thời thay URL, regenerate secret và bật thêm grant vì sẽ mất khả năng xác định thay đổi nào giải quyết lỗi.

### Bước 6: Kiểm tra lại luồng đầy đủ

Tạo giao dịch đăng nhập mới, xác nhận callback, đổi code, tạo phiên ứng dụng và hành vi đăng xuất nếu thay đổi có liên quan. Kiểm tra cả các replica và client khác chịu ảnh hưởng của cùng cấu hình.

### Bước 7: Ghi nguyên nhân và điều kiện phòng ngừa

Ví dụ kết luận tốt:

> Backend của staging nạp secret version cũ vì tiến trình chỉ đọc biến môi trường lúc khởi động. Sau khi triển khai lại toàn bộ replica với secret reference đúng, các lần đổi code mới đều thành công.

Kết luận “đã regenerate secret nên chạy” chưa giải thích vì sao lỗi xảy ra, vì sao thay đổi có hiệu lực và nguy cơ còn sót instance nào.

## 11. Ba tình huống minh họa

### Tình huống A: Login lỗi sau khi chuyển ứng dụng vào prefix `/portal`

Ứng dụng công khai ở `https://apps.example.com/portal`, callback đúng là `/portal/oidc/callback`. Backend vẫn dựng callback `/oidc/callback` vì chưa được cập nhật external path.

Cách xác định: so sánh `redirect_uri` trong request với hợp đồng triển khai và route thực tế. Cách sửa: thống nhất external URL của ứng dụng và đăng ký callback chủ định. Sau đó kiểm tra request mới và việc callback có tới đúng route hay không.

Bổ sung cả hai path vào danh sách cho phép có thể làm mất thông báo đầu tiên nhưng vẫn đưa người dùng tới route không tồn tại. Bằng chứng cần theo tới cuối luồng.

### Tình huống B: Client ID đúng nhưng realm sai

Ứng dụng gửi `client_id=employee-portal` tới realm `customers`. Nhóm vận hành nhìn thấy client `employee-portal` trong realm `workforce` và kết luận client tồn tại.

Cách xác định: đọc đầy đủ URL issuer và endpoint thực tế. Cách sửa: sửa cấu hình realm/issuer của ứng dụng; lấy discovery của realm đúng và thử một giao dịch mới. Không tạo một client bản sao trong realm sai chỉ để che nhầm lẫn của cấu hình.

### Tình huống C: Lỗi `invalid_client` chỉ xuất hiện một phần

Hai trong sáu replica của backend vẫn giữ secret cũ. Load balancer khiến người dùng gặp lỗi tùy request, còn một lần thử trên máy quản trị luôn thành công.

Cách xác định: liên kết thời điểm lỗi với replica xử lý, secret reference và thời điểm nạp cấu hình. Cách sửa: hoàn tất triển khai hoặc reload được hỗ trợ trên các replica còn lại, rồi theo dõi các giao dịch mới qua toàn bộ nhóm instance. Một lần thử thành công không đủ chứng minh mọi replica đã đồng nhất.

## 12. Kiểm thử sau sửa và phòng ngừa tái diễn

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Callback đã đăng ký chính xác | Luồng đăng nhập hoàn tất |
| Callback ngoài danh sách cho phép | Bị từ chối, không gửi code tới địa chỉ lạ |
| Client ID không tồn tại trong realm thử nghiệm | Không cấp code/token cho client đó |
| Secret sai trên confidential client thử nghiệm | Xác thực client thất bại |
| Secret đúng, phương thức được cho phép | Nhánh xác thực client thành công |
| Authorization code mới, client và redirect đúng | Đổi code theo luồng dự kiến |
| Code đã được dùng | Không thể dùng lại để lấy thêm token |
| Đăng nhập qua domain công khai sau proxy | Không xuất hiện callback hoặc issuer nội bộ |
| Các replica sau cập nhật credentials | Hành vi thống nhất |
| Frontend bundle và log | Không chứa client secret hoặc token nhạy cảm |

Các phép thử cố ý sai credentials hoặc callback nên dùng client và dữ liệu thử nghiệm trong phạm vi kiểm soát, tránh tạo tải hoặc làm nhiễu cảnh báo của hệ thống đang phục vụ người dùng.

Biện pháp phòng ngừa hữu ích:

- Quản lý callback theo môi trường cùng cấu hình triển khai, thay vì sửa thủ công không có hồ sơ.
- Kiểm tra issuer, Client ID và public callback khi khởi động hoặc qua công cụ cấu hình, với giá trị nhạy cảm được che.
- Có kế hoạch phân phối và nạp lại credentials trước khi xoay secret.
- Đưa các kiểm thử từ chối cơ bản vào kiểm tra tích hợp, thay vì chỉ thử đăng nhập thành công.
- Đối chiếu migration guide khi nâng cấp, nhất là những thay đổi liên quan URI, proxy và chính sách client.

## 13. Bài thực hành

Cho hệ thống dự kiến dùng realm `workforce`, Client ID `employee-portal`, callback `https://portal.staging.example.com/oidc/callback` và confidential client với Authorization Code + PKCE.

Phân tích ba dấu hiệu độc lập:

1. Authorization request có callback `http://portal-backend:8080/oidc/callback`.
2. Sau khi callback được sửa, backend nhận `invalid_client` ở token endpoint; một replica khác lại thành công.
3. Sau khi credentials được đồng nhất, lần thử phát lại token request cũ trả `invalid_grant`.

Với mỗi dấu hiệu, hãy ghi:

- Bước giao thức đang thất bại.
- Hai bằng chứng cần lấy trước khi thay cấu hình.
- Một giả thuyết có thể kiểm chứng.
- Cách sửa có phạm vi rõ ràng và phép thử mới để xác nhận.

Đáp án định hướng là kiểm tra external URL/proxy ở tình huống đầu, secret và cấu hình hiệu lực theo replica ở tình huống thứ hai, rồi bắt đầu giao dịch mới và kiểm tra vòng đời code ở tình huống cuối. Không có một thay đổi duy nhất như mở rộng redirect hoặc regenerate secret có thể giải quyết đúng cả ba loại nguyên nhân.
