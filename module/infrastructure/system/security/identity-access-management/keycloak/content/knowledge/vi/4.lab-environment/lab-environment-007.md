# Khám phá discovery document cùng các endpoint

Một ứng dụng OIDC cần biết gửi người dùng đến đâu để đăng nhập, đổi authorization code ở đâu và lấy khóa công khai ở đâu để xác minh phản hồi. Thay vì cấu hình riêng từng URL bằng cách đoán đường dẫn, ứng dụng có thể đọc **discovery document** của một issuer đã được tin cậy.

Bài học thuộc chương **Môi trường thực hành**, sử dụng request HTTP và PowerShell để quan sát discovery, JWKS và vai trò của các endpoint Keycloak. Phần thực hành chính chỉ đọc metadata công khai, không cần mật khẩu quản trị, client secret hoặc access token. Những bước phụ thuộc client đã đăng ký được chỉ rõ riêng.

## 1. Mục tiêu thực hành

Sau bài học, người học có thể:

- Tạo URL discovery từ issuer của một realm Keycloak đã biết.
- Đọc và kiểm tra các trường quan trọng trong JSON metadata.
- Phân biệt endpoint công khai để lấy metadata với endpoint cần token hoặc xác thực client.
- Lấy JWKS và giải thích các thuộc tính khóa công khai thường gặp.
- Phân biệt thông tin server quảng bá với khả năng được phép của một client cụ thể.
- Khoanh vùng lỗi hostname, HTTPS, base path và realm qua discovery.
- Giải thích vì sao tải được metadata chưa chứng minh một vòng đăng nhập đã đúng.

Các nguyên tắc được trình bày độc lập với ngôn ngữ lập trình của ứng dụng. Trong tích hợp thật, nên dùng thư viện OIDC phù hợp để xử lý discovery, kiểm tra phản hồi và quản lý khóa theo giao thức.

## 2. Discovery document trả lời câu hỏi gì?

Discovery document là JSON mô tả nhà cung cấp OIDC: định danh issuer, địa chỉ endpoint và các khả năng giao thức được quảng bá.

Nó trả lời những câu hỏi như:

```text
Ai phát hành kết quả xác thực?       → issuer
Người dùng bắt đầu đăng nhập ở đâu?  → authorization_endpoint
Client đổi code ở đâu?              → token_endpoint
Lấy bộ khóa công khai ở đâu?        → jwks_uri
Những thuật toán nào được quảng bá? → các danh sách *_supported
```

Nó không phải:

- Danh sách user hoặc client của realm.
- Token chứng minh một người dùng đã đăng nhập.
- Toàn bộ chính sách phân quyền nghiệp vụ.
- Bản cấu hình đầy đủ cho một client cụ thể.
- Endpoint quản trị để sửa realm.

OIDC Discovery định nghĩa metadata và cách lấy cấu hình nhà cung cấp từ issuer. [Đặc tả OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html).

Một cách đọc hữu ích là coi discovery như bản đồ giao thức được server công bố. Bản đồ chỉ đáng tin trong ngữ cảnh issuer và kênh truyền đã được xác định đúng; nó không tự chọn thay ứng dụng một nhà cung cấp đáng tin.

## 3. Chuẩn bị issuer và môi trường

Giả sử lab có:

```text
URL gốc Keycloak: http://localhost:8080
Realm đã tồn tại: acme-lab
Issuer dự kiến: http://localhost:8080/realms/acme-lab
Discovery URL: http://localhost:8080/realms/acme-lab/.well-known/openid-configuration
```

HTTP chỉ được dùng ở đây cho lab cục bộ. Với môi trường truy cập qua mạng, sử dụng HTTPS và hostname đã cấu hình, chẳng hạn:

```text
https://sso.example.com/realms/acme
```

Không cần đổi sang `master` chỉ để tìm một realm trả được JSON. Nếu realm lab chưa tồn tại, hoàn tất bước cấp phát realm bằng quy trình quản trị của môi trường trước; bài học này không tạo realm thay người vận hành.

### 3.1. Issuer không phải URL gốc của máy chủ

Trong ví dụ:

```text
http://localhost:8080                  URL gốc
http://localhost:8080/realms/acme-lab  Issuer của realm
```

Đưa URL gốc vào chỗ thư viện yêu cầu issuer có thể làm thư viện tạo sai đường discovery hoặc so sánh sai `iss`.

Hai realm trên cùng hostname thường có issuer khác nhau vì phần đường dẫn realm khác nhau. Không lấy việc “cùng máy Keycloak” làm lý do để API tin token của mọi realm trên máy đó.

### 3.2. Base path là một phần URL

Nếu hệ thống công bố Keycloak dưới `/identity`, issuer có thể là:

```text
https://sso.example.com/identity/realms/acme
```

Discovery tương ứng nằm tại:

```text
https://sso.example.com/identity/realms/acme/.well-known/openid-configuration
```

Không tự thêm `/auth` từ một hướng dẫn cũ. Đường dẫn cần theo cấu hình thật, không theo trí nhớ về phiên bản khác.

## 4. Bước 1 — Gửi request discovery không có credential

Request HTTP minh họa:

```http
GET /realms/acme-lab/.well-known/openid-configuration HTTP/1.1
Host: localhost:8080
Accept: application/json
```

Với PowerShell:

```powershell
$issuer = 'http://localhost:8080/realms/acme-lab'
$discoveryUrl = "$issuer/.well-known/openid-configuration"
$discovery = Invoke-RestMethod -Uri $discoveryUrl -Method Get

$discovery | Select-Object `
    issuer, authorization_endpoint, token_endpoint, `
    userinfo_endpoint, jwks_uri, end_session_endpoint
```

Nếu muốn xem cả status code và header bằng curl trên Windows:

```powershell
curl.exe --include --header "Accept: application/json" $discoveryUrl
```

Dùng `curl.exe` để gọi chương trình curl trên Windows; một số phiên PowerShell có alias `curl` với hành vi khác. Trên hệ điều hành khác có curl, dùng tên lệnh tương ứng.

### 4.1. Kết quả mong đợi

Phản hồi thành công thường có status `200` và nội dung JSON. Ví dụ rút gọn, không phải toàn bộ phản hồi:

```json
{
  "issuer": "http://localhost:8080/realms/acme-lab",
  "authorization_endpoint": "http://localhost:8080/realms/acme-lab/protocol/openid-connect/auth",
  "token_endpoint": "http://localhost:8080/realms/acme-lab/protocol/openid-connect/token",
  "userinfo_endpoint": "http://localhost:8080/realms/acme-lab/protocol/openid-connect/userinfo",
  "jwks_uri": "http://localhost:8080/realms/acme-lab/protocol/openid-connect/certs",
  "end_session_endpoint": "http://localhost:8080/realms/acme-lab/protocol/openid-connect/logout"
}
```

Keycloak công bố discovery theo đường `/realms/{realm-name}/.well-known/openid-configuration`; từ đó client có thể tìm các endpoint liên quan thay vì tự ghép từng URL. [Discovery và endpoint OIDC của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers).

Không yêu cầu mọi phản hồi phải có đúng số trường hoặc thứ tự như ví dụ. JSON có thể chứa nhiều trường bổ sung theo phiên bản và cấu hình.

### 4.2. Nếu trả về HTML

Một status `200` với HTML chưa phải kết quả discovery hợp lệ. Có thể request đã đến trang của reverse proxy, một trang đăng nhập trung gian hoặc giao diện ứng dụng khác.

Kiểm tra:

1. URL cuối cùng và các lần chuyển hướng.
2. `Content-Type` và cấu trúc nội dung.
3. Realm, base path và hostname có đúng không.
4. Proxy có đưa request vào đúng backend không.

Không coi việc trình duyệt hiển thị một trang có logo Keycloak là bằng chứng request metadata đã đúng.

## 5. Bước 2 — Kiểm tra issuer trước khi dùng endpoint

Theo OIDC Discovery, giá trị `issuer` trong metadata phải khớp issuer dùng để lấy cấu hình và phù hợp với `iss` của ID token được phát hành từ nguồn đó. Sự trùng khớp này là một kiểm tra giao thức, không phải so sánh “hai URL có trỏ về cùng máy không”. [Quy tắc xác minh cấu hình OIDC](https://openid.net/specs/openid-connect-discovery-1_0.html#ProviderConfigurationValidation).

Ví dụ kiểm tra chính xác chuỗi trong lab:

```powershell
$issuerMatches = [string]::Equals(
    [string]$discovery.issuer,
    $issuer,
    [System.StringComparison]::Ordinal
)

if (-not $issuerMatches) {
    throw 'Issuer trong discovery khong khop issuer du kien'
}
```

Đừng tự xóa path, đổi HTTP thành HTTPS hoặc bỏ dấu `/` cuối chỉ để kết quả so sánh thành công. Trước hết phải biết cấu hình chuẩn của issuer là gì và sửa sai lệch ở nơi tạo ra nó.

### 5.1. Những cặp URL cần phân biệt

```text
https://sso.example.com/realms/acme
https://sso.example.com/realms/partners
```

Hai realm khác nhau.

```text
https://sso.example.com/realms/acme
http://keycloak-internal:8080/realms/acme
```

Hai giá trị issuer khác nhau, dù mạng có thể đưa đến cùng cụm.

```text
https://sso.example.com/identity/realms/acme
https://sso.example.com/realms/acme
```

Khác base path.

Trong production, nếu discovery quảng bá hostname nội bộ hoặc scheme không đúng, cần kiểm tra cấu hình hostname và proxy. Không chữa bằng cách bỏ kiểm tra issuer trong thư viện ứng dụng.

### 5.2. Tin issuer từ nguồn nào?

Issuer nên đến từ cấu hình triển khai đáng tin, danh sách provider được phép hoặc quy trình đăng ký tenant có kiểm soát. Không nhận URL tùy ý từ query string rồi cho backend tải discovery và tin mọi endpoint mà URL đó trả về.

Ngoài việc tin nhầm danh tính, cơ chế tải URL tùy ý có thể khiến backend truy cập các đích mạng ngoài dự kiến. Một trình xử lý đa tenant phải kiểm soát nguồn issuer và chính sách kết nối, thay vì chỉ kiểm tra JSON có trường `issuer`.

## 6. Bước 3 — Đọc nhóm trường có ý nghĩa khác nhau

### 6.1. Địa chỉ endpoint

| Trường | Câu hỏi được trả lời |
|---|---|
| `authorization_endpoint` | Trình duyệt bắt đầu luồng đăng nhập ở đâu? |
| `token_endpoint` | Client gửi yêu cầu đổi code hoặc refresh ở đâu? |
| `userinfo_endpoint` | Lấy thông tin người dùng theo giao thức ở đâu? |
| `jwks_uri` | Bộ khóa công khai được công bố ở đâu? |
| `end_session_endpoint` | Điểm tham gia đăng xuất do bên ứng dụng khởi tạo ở đâu? |
| `introspection_endpoint` | Kiểm tra trạng thái token qua server ở đâu, nếu được công bố? |
| `revocation_endpoint` | Gửi yêu cầu thu hồi token ở đâu, nếu được công bố? |

Những trường không bắt buộc có thể vắng mặt. Không xây script yêu cầu mọi nhà cung cấp OIDC đều phải có toàn bộ các trường trong bảng.

### 6.2. Khả năng được quảng bá

Quan sát các danh sách:

```powershell
$discovery.response_types_supported
$discovery.grant_types_supported
$discovery.code_challenge_methods_supported
$discovery.token_endpoint_auth_methods_supported
$discovery.id_token_signing_alg_values_supported
$discovery.scopes_supported
```

Chúng có thể giúp trả lời:

- Server có quảng bá `code` cho response type không?
- Server có quảng bá PKCE `S256` không?
- Những cách xác thực client nào được quảng bá ở token endpoint?
- Những thuật toán ký ID token nào có trong metadata?
- Những scope nào được server công bố?

Một trường không xuất hiện cần được diễn giải theo đặc tả và khả năng của nhà cung cấp. Không mặc định mọi trường vắng mặt có nghĩa toàn bộ tính năng đã tắt hoặc toàn bộ tính năng đều được phép.

### 6.3. Metadata server không phải quyền client

Giả sử metadata có một grant type trong danh sách. Điều đó không chứng minh `learning-web` được phép dùng grant type đó. Client còn có cấu hình riêng, thông tin xác thực, chính sách và khả năng giao thức tương ứng.

Tương tự:

- Scope có trong `scopes_supported` không chứng minh token nào cũng sẽ chứa claim mong muốn.
- Thuật toán được hỗ trợ không có nghĩa ứng dụng nên chấp nhận mọi thuật toán tùy theo token gửi đến.
- Endpoint đăng ký client, nếu có, không chứng minh mọi người được đăng ký client vô điều kiện.
- Discovery truy cập được không chứng minh tài khoản quản trị đã được phân quyền đúng.

Một bản báo cáo tốt viết “server quảng bá X” khi chỉ quan sát metadata, và chỉ viết “client Y sử dụng được X” khi đã có kiểm thử client phù hợp.

## 7. Bước 4 — Lập bản đồ endpoint theo chủ thể gọi

```mermaid
flowchart LR
    APP[Ứng dụng / thư viện OIDC] --> D[Discovery]
    D --> A[Authorization endpoint]
    D --> T[Token endpoint]
    D --> J[JWKS]
    D --> U[UserInfo]
    D --> L[Logout]
    B[Trình duyệt] --> A
    C[Client xử lý giao thức] --> T
    V[Bên xác minh token] --> J
    C --> U
    B --> L
```

Sơ đồ chỉ thể hiện vai trò thường gặp. Vị trí chạy client có thể ở backend, ứng dụng di động hoặc trình duyệt tùy kiến trúc.

| Endpoint thường gặp của Keycloak | Cách gọi điển hình | Có cần thông tin xác thực gì? |
|---|---|---|
| `/.well-known/openid-configuration` dưới issuer | `GET` | Thông thường không cần phiên người dùng |
| `/protocol/openid-connect/certs` dưới issuer | `GET` | Thông thường không cần token |
| `/protocol/openid-connect/auth` dưới issuer | Điều hướng trình duyệt với tham số giao thức | Cần request đúng client; có thể yêu cầu người dùng xác thực |
| `/protocol/openid-connect/token` dưới issuer | `POST` | Phụ thuộc grant và loại client |
| `/protocol/openid-connect/userinfo` dưới issuer | `GET` hoặc `POST` theo hỗ trợ giao thức | Access token phù hợp |
| `/protocol/openid-connect/token/introspect` dưới issuer | `POST` | Xác thực client và token cần kiểm tra theo chính sách |
| `/protocol/openid-connect/revoke` dưới issuer | `POST` | Tham số token và yêu cầu xác thực liên quan |
| `/protocol/openid-connect/logout` dưới issuer | Yêu cầu logout theo luồng được hỗ trợ | Các tham số và ngữ cảnh phiên phù hợp |

Tài liệu Keycloak mô tả vai trò các endpoint này, bao gồm việc UserInfo dùng bearer token và introspection được gọi bởi confidential client. [Tham chiếu endpoint Keycloak](https://www.keycloak.org/securing-apps/oidc-layers).

Không hiểu “endpoint truy cập được từ Internet” thành “endpoint cho phép thao tác không cần xác thực”. Với endpoint được bảo vệ, một phản hồi từ chối đúng chính sách có thể là kết quả mong đợi.

## 8. Bước 5 — Đọc JWKS

Sau khi issuer và nguồn metadata đã được xác nhận trong lab, lấy URL từ `jwks_uri`:

```powershell
if ([string]::IsNullOrWhiteSpace([string]$discovery.jwks_uri)) {
    throw 'Discovery khong co jwks_uri'
}

$jwks = Invoke-RestMethod -Uri $discovery.jwks_uri -Method Get
$jwks.keys | Select-Object kid, kty, use, alg
```

Ví dụ cấu trúc rút gọn, các chuỗi khóa là placeholder:

```json
{
  "keys": [
    {
      "kid": "key-id-minh-hoa",
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "n": "<public-modulus>",
      "e": "AQAB"
    }
  ]
}
```

### 8.1. Đọc các thuộc tính

| Thuộc tính | Ý nghĩa định hướng |
|---|---|
| `kid` | Định danh giúp lựa chọn khóa phù hợp trong ngữ cảnh bộ khóa |
| `kty` | Loại khóa, ví dụ RSA hoặc EC |
| `use` | Mục đích sử dụng, ví dụ ký hoặc mã hóa nếu được công bố |
| `alg` | Thuật toán gắn với khóa nếu được công bố |
| Các trường vật liệu khóa | Thành phần công khai theo loại khóa |

Một realm có thể công bố nhiều khóa. Không chọn khóa đầu tiên chỉ vì ví dụ lab chỉ có một dòng. Cũng không giả định mọi khóa đều dùng để xác minh cùng loại token theo cùng chính sách.

Định dạng JWK/JWKS được chuẩn hóa; các trường thay đổi theo loại khóa và mục đích. [RFC 7517 về JSON Web Key](https://www.rfc-editor.org/rfc/rfc7517).

### 8.2. Public key không phải private key

JWKS công khai hỗ trợ các bên nhận xác minh chữ ký. Nó không cung cấp quyền ký token thay Keycloak.

Phân biệt:

```text
Khóa công khai → có thể công bố cho bên xác minh
Khóa riêng    → phải được bảo vệ ở bên có quyền ký
```

Việc lấy được JWKS không phải lỗ hổng tự thân. Cần kiểm tra nó đúng issuer và không chứa vật liệu bí mật không được phép công bố.

### 8.3. Tải được khóa chưa phải xác minh token

Đọc JWKS mới hoàn thành việc lấy đầu vào cho một phần kiểm tra. Một bên xác minh token còn phải áp dụng chính sách thuật toán, chữ ký, issuer, audience, thời gian và các ràng buộc của loại token được xử lý.

Giải mã Base64URL của JWT để nhìn thấy JSON cũng chưa thực hiện các kiểm tra đó. Không dùng thao tác “đọc được payload” làm tiêu chí token hợp lệ.

`kid` trong header là dữ liệu cần xử lý trong ngữ cảnh tin cậy, không phải một URL hoặc quyền tự chọn bất kỳ khóa nào từ Internet. Việc chọn khóa và thuật toán nên do thư viện phù hợp thực hiện với cấu hình được kiểm soát.

### 8.4. Key rotation và cache

Khi khóa ký thay đổi, bộ khóa có thể chứa nhiều khóa để hỗ trợ các token đang trong vòng đời. Ứng dụng cần có chính sách cache và cập nhật phù hợp với thư viện và metadata; không giữ một khóa chép tay trong cấu hình vô thời hạn.

Cũng không tải lại toàn bộ discovery và JWKS một cách không kiểm soát ở mỗi request chỉ để tránh cache. Kiến trúc phải cân bằng độ mới, tải mạng và khả năng tiếp tục xác minh trong các tình huống gián đoạn theo chính sách đã chọn.

## 9. Bước 6 — Quan sát endpoint được bảo vệ mà không gửi secret

Có thể gửi request không có token tới UserInfo của chính môi trường lab để nhận biết ranh giới xác thực:

```powershell
curl.exe --include $discovery.userinfo_endpoint
```

Kết quả thông thường là một phản hồi từ chối, chẳng hạn `401`, vì request không có bearer token. Mã và nội dung chính xác còn phụ thuộc đường proxy và implementation; cần ghi lại quan sát thật, không sửa báo cáo cho giống ví dụ.

Điều có thể kết luận khi quan sát được phản hồi từ chối đúng nguồn:

```text
Request đã tới đường endpoint này và đang bị từ chối theo điều kiện quan sát.
```

Điều chưa thể kết luận:

```text
Một access token hợp lệ chắc chắn sẽ trả mọi claim ứng dụng mong muốn.
Toàn bộ phân quyền nghiệp vụ đã đúng.
Mọi luồng đăng nhập hoặc logout đều đã thành công.
```

Không gửi password quản trị đến UserInfo hoặc token endpoint để “thử kết nối”. Credential quản trị không phải phép kiểm tra mạng dùng chung.

Bài thực hành chính cũng không cần gọi introspection hoặc revocation bằng token thật. Đây là các thao tác phụ thuộc client và chính sách; revocation còn có thể làm thay đổi khả năng sử dụng token được gửi vào.

## 10. Bước mở rộng — Gắn endpoint vào một luồng client đã đăng ký

Chỉ thực hiện khi lab đã có client thử nghiệm, callback hợp lệ và thư viện OIDC phù hợp.

Một Authorization Code Flow sẽ nối các điểm như sau:

```mermaid
sequenceDiagram
    participant C as Client ứng dụng
    participant B as Trình duyệt
    participant K as Keycloak
    C->>K: GET discovery từ issuer tin cậy
    K-->>C: Metadata
    C-->>B: Điều hướng đến authorization_endpoint
    B->>K: Request code flow có ngữ cảnh bảo vệ
    K-->>B: Xác thực / tái sử dụng phiên theo chính sách
    K-->>B: Redirect về callback ứng dụng với code
    B->>C: Callback
    C->>K: POST token_endpoint, đổi code theo cấu hình client
    K-->>C: Token response
    C->>K: Lấy JWKS khi cần theo chính sách cache
    C->>C: Kiểm tra phản hồi OIDC
```

Trong sơ đồ này, callback là URL do ứng dụng sở hữu. Discovery không thay thế việc đăng ký callback và không tự cung cấp một endpoint callback cho ứng dụng.

Nếu client là public client, không nhúng client secret vào mã phát cho người dùng. Nếu client là confidential client, việc xác thực client được thực hiện ở vị trí có khả năng giữ credential theo kiến trúc. Những quyết định đó phải phù hợp luồng và thư viện đang dùng.

Mục tiêu của bước mở rộng là gắn mỗi request vào đúng endpoint, không tự viết một bộ xử lý giao thức đầy đủ từ các URL đã đọc được.

## 11. Những endpoint ngoài phạm vi discovery OIDC

Keycloak còn có các giao diện và endpoint khác:

```text
/admin/...                         Giao diện và API quản trị theo đường tương ứng
/realms/acme/account/               Account Console
/realms/acme/protocol/saml/...       Giao thức và metadata SAML theo chức năng
Management interface               Health và metrics khi được cấu hình
```

OIDC discovery không phải mục lục đầy đủ của toàn bộ server. Không suy ra rằng một chức năng không có trong discovery thì Keycloak không có chức năng đó.

SAML dùng metadata và hợp đồng khác với OIDC. Account Console là giao diện tự phục vụ. Admin REST API là giao diện quản trị có phân quyền. Health/metrics thuộc vận hành, không phải endpoint dùng để phát hành token cho ứng dụng.

Cũng cần phân biệt OIDC discovery với các vị trí metadata OAuth khác. RFC 8414 quy định metadata authorization server và quy tắc tạo URL riêng; không tự thay `openid-configuration` bằng một suffix khác rồi giả định mọi quy tắc đường dẫn vẫn giống nhau. [RFC 8414 về authorization server metadata](https://www.rfc-editor.org/info/rfc8414/).

## 12. Chẩn đoán qua discovery và request HTTP

| Hiện tượng | Giả thuyết cần kiểm tra | Hành động phù hợp |
|---|---|---|
| Không kết nối được | Server chưa chạy, cổng sai, DNS hoặc firewall | Kiểm tra đúng đường mạng từ chủ thể gọi |
| `404` | Realm hoặc base path sai | Đối chiếu URL chuẩn, không tự đổi realm tùy ý |
| `200` nhưng là HTML | Request đi nhầm dịch vụ hoặc bị chuyển hướng | Xem header, URL cuối và rule proxy |
| Issuer khác cấu hình ứng dụng | Scheme, hostname, path hoặc realm sai | Sửa nguồn cấu hình/hostname tương ứng |
| Metadata có hostname nội bộ | Cấu hình công bố URL chưa đúng | Đối chiếu hostname và proxy header |
| JWKS không tải được | `jwks_uri` sai, mạng backend hoặc TLS lỗi | Kiểm tra từ chính môi trường ứng dụng |
| UserInfo từ chối request không token | Endpoint đang yêu cầu xác thực | Ghi nhận đúng, không mở quyền để đổi thành `200` |
| Token endpoint không hoạt động khi mở trong trình duyệt | Dùng sai method hoặc thiếu tham số | Dùng client/thư viện và request đúng giao thức |
| Tải metadata được nhưng đăng nhập lỗi | Client, callback, flow hoặc chính sách | Điều tra request đăng nhập riêng |
| Ứng dụng báo khóa không tìm thấy | Cache cũ, issuer sai hoặc rotation | Đối chiếu `kid`, bộ khóa đúng nguồn và hành vi thư viện |

Phân biệt vị trí thực hiện request. `localhost` bên trong container ứng dụng là chính container đó, không phải máy chạy Keycloak ở bên ngoài. Một URL hoạt động trong trình duyệt trên host chưa chắc hoạt động từ backend, Pod hoặc thiết bị di động.

Nếu cần URL nội bộ cho đường backend, thiết kế phải giữ nhất quán issuer và các endpoint được hỗ trợ. Không thay hàng loạt chuỗi URL trong metadata rồi bỏ qua ràng buộc giao thức.

## 13. Mẫu ghi kết quả thực hành

Ghi lại những giá trị quan sát được, không điền password hoặc token:

```text
Phiên bản Keycloak:
Ngày kiểm tra:
Môi trường thực hiện request:
Issuer dự kiến:
Discovery URL:
HTTP status và Content-Type:
Issuer trả về có khớp chính xác không:
Authorization endpoint:
Token endpoint:
JWKS URI:
Số khóa quan sát được:
Các loại khóa / thuật toán công bố:
PKCE method được quảng bá:
Kết quả request UserInfo không token:
Các sai lệch hoặc điều chưa kiểm chứng:
```

Nếu chỉ thực hiện discovery và JWKS, ghi rõ chưa kiểm thử vòng code flow, refresh, logout hoặc quyền truy cập API. Báo cáo đúng phạm vi giúp người đọc không nhầm kiểm tra kết nối thành kiểm chứng bảo mật đầy đủ.

Không cần đưa toàn bộ payload khóa hoặc toàn bộ response vào báo cáo nếu một bảng trường đã đủ thể hiện kết luận. Nếu response có dữ liệu ngoài mong đợi, xác định và làm sạch trước khi chia sẻ.

## 14. Tiêu chí hoàn thành

Bài thực hành hoàn tất khi người học:

1. Tải được JSON discovery từ issuer lab đã biết và xác nhận nguồn.
2. Kiểm tra được `issuer` khớp chính xác với giá trị dự kiến.
3. Chỉ ra ít nhất authorization, token và JWKS endpoint trong phản hồi.
4. Phân loại được endpoint nào có thể đọc không credential và endpoint nào cần ngữ cảnh bảo vệ.
5. Tải JWKS và giải thích được `kid`, `kty` cùng mục đích của khóa công khai.
6. Giải thích được giới hạn của danh sách khả năng server quảng bá.
7. Ghi kết quả thực tế và các bước chưa kiểm chứng mà không lộ secret.

## 15. Câu hỏi tự kiểm tra

1. Issuer của realm khác URL gốc máy chủ như thế nào?
2. Vì sao `200 OK` chưa đủ chứng minh bạn đã nhận discovery hợp lệ?
3. Hai URL trỏ về cùng cụm máy chủ có thể được xem là cùng issuer tùy ý không?
4. Có `authorization_code` trong metadata đã đủ chứng minh một client được phép dùng flow đó chưa?
5. Lấy được JWKS còn thiếu những kiểm tra nào trước khi chấp nhận một token?
6. Vì sao không thể dùng khóa đầu tiên trong mảng `keys` cho mọi token?
7. Request UserInfo không token bị từ chối cho biết điều gì và chưa cho biết điều gì?
8. Nếu discovery đúng trong trình duyệt nhưng backend không tải được, cần xem khác biệt môi trường mạng nào?
9. Tại sao discovery OIDC không thể thay thế tài liệu Admin REST API hoặc metadata SAML?

Discovery giúp biến một tập URL rời rạc thành hợp đồng có cấu trúc. Giá trị thực hành nằm ở việc biết nguồn nào được tin, trường nào mô tả khả năng và kiểm chứng nào vẫn phải thực hiện ở bước tích hợp tiếp theo.