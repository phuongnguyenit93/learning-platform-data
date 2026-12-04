# Authorization server metadata và OIDC discovery

Một ứng dụng muốn đăng nhập bằng OpenID Connect (OIDC) hoặc xin access token qua OAuth 2.0 cần biết phải gửi yêu cầu đến đâu, dùng loại phản hồi nào, xác minh token bằng khóa nào và những phương thức xác thực client nào được máy chủ hỗ trợ. Các địa chỉ và khả năng này có thể được cấu hình thủ công, nhưng việc duy trì chúng theo từng nhà cung cấp rất dễ sai lệch. OAuth 2.0 Authorization Server Metadata và OpenID Connect Discovery cung cấp cách công bố thông tin cấu hình có cấu trúc để client tìm hiểu các endpoint và khả năng của nhà cung cấp.

Trong quản lý danh tính và truy cập, metadata giúp các ứng dụng web, mobile và dịch vụ tích hợp với nhà cung cấp danh tính theo một hợp đồng rõ ràng. Metadata không phải token, không tự xác thực người dùng và cũng không tự tạo ra niềm tin. Ứng dụng vẫn phải bắt đầu từ một issuer đáng tin cậy, kiểm tra metadata, xác minh token và giới hạn các endpoint được phép gọi.

## 1. Endpoint và metadata giải quyết vấn đề gì?

**Endpoint** là địa chỉ giao tiếp cho một chức năng của máy chủ, ví dụ nơi trình duyệt bắt đầu đăng nhập, nơi client đổi authorization code, nơi API tra cứu trạng thái token hoặc nơi client tải khóa công khai.

**Metadata** là tài liệu mô tả issuer, endpoint và các khả năng mà máy chủ hỗ trợ. Ví dụ, metadata có thể cho biết máy chủ chấp nhận Authorization Code Flow, hỗ trợ scope nào, dùng thuật toán nào để ký ID token và cung cấp JWKS ở địa chỉ nào.

**Discovery** là quy trình client tìm tài liệu metadata dựa trên issuer đã biết. OIDC Discovery chuẩn hóa cách tìm tài liệu cấu hình OIDC; OAuth 2.0 Authorization Server Metadata được mô tả trong RFC 8414. Hai chuẩn có liên quan và có nhiều trường tương tự, nhưng đường dẫn well-known và tập trường không hoàn toàn giống nhau.

Một luồng tích hợp thường có các bước:

1. Ứng dụng được cấu hình issuer của nhà cung cấp danh tính/ủy quyền mà tổ chức tin cậy.
2. Client tạo URL discovery tương ứng và lấy metadata qua HTTPS.
3. Client xác minh trường `issuer` trong tài liệu khớp chính xác với issuer đã cấu hình.
4. Client đọc các endpoint và khả năng được công bố, sau đó thực hiện luồng OAuth/OIDC phù hợp.
5. Khi cần xác minh chữ ký token, client hoặc API lấy khóa công khai từ `jwks_uri` đã được tin cậy.

Discovery làm giảm việc hard-code từng endpoint, nhưng không có nghĩa ứng dụng có thể nhận một issuer bất kỳ từ người dùng rồi tự động tin cậy mọi địa chỉ mà issuer đó trả về.

## 2. Những endpoint thường gặp

| Endpoint | Mục đích | Bên thường gọi |
|---|---|---|
| Authorization endpoint | Nhận yêu cầu đăng nhập/ủy quyền và tương tác với user agent để xác thực người dùng, chọn tài khoản hoặc consent. | Trình duyệt hoặc user agent được client điều hướng đến. |
| Token endpoint | Đổi authorization code, dùng refresh token hoặc grant phù hợp để nhận token. | Client gửi yêu cầu trực tiếp qua kênh bảo mật. |
| JWKS URI | Cung cấp bộ khóa công khai JSON để xác minh chữ ký token/assertion. | Client OIDC hoặc resource server cần xác minh token. |
| UserInfo endpoint | Trả các claim về người dùng khi client gửi access token hợp lệ theo OIDC. | OIDC client/Relying Party. |
| Introspection endpoint | Cho phép bên được ủy quyền hỏi trạng thái và thông tin của token, thường dùng với opaque token. | Resource server hoặc thành phần được cấp quyền. |
| Revocation endpoint | Nhận yêu cầu thu hồi token theo chính sách của Authorization Server. | Client. |
| Registration endpoint | Hỗ trợ đăng ký client động nếu nhà cung cấp cho phép. | Phần mềm đăng ký client hoặc quy trình quản trị. |
| Pushed Authorization Request (PAR) endpoint | Nhận trước nội dung yêu cầu ủy quyền qua kênh trực tiếp, rồi trả request URI để trình duyệt tham chiếu. | Client. |
| Device Authorization endpoint | Khởi tạo Device Authorization Flow cho thiết bị có giao diện nhập liệu hạn chế. | Thiết bị/client. |
| End-session endpoint | Bắt đầu quy trình logout do OP hỗ trợ theo OIDC RP-Initiated Logout. | OIDC client điều hướng user agent đến endpoint này. |

Không phải máy chủ nào cũng cung cấp mọi endpoint. Một trường có thể là tùy chọn hoặc chỉ xuất hiện khi nhà cung cấp hỗ trợ tính năng tương ứng. Client cần đọc metadata và áp dụng quy tắc của giao thức, thay vì tự ghép URL dựa trên tên nhà cung cấp hoặc giả định endpoint luôn tồn tại.

### Authorization endpoint và token endpoint

Authorization endpoint thường được truy cập qua trình duyệt. Client chuyển user agent đến endpoint này với các tham số như `client_id`, `redirect_uri`, `response_type`, `scope`, `state` và tham số PKCE. Khi dùng OIDC, scope có `openid` và yêu cầu thường có `nonce`. Người dùng xác thực tại nhà cung cấp; nếu yêu cầu hợp lệ, nhà cung cấp chuyển trình duyệt về redirect URI kèm authorization code.

Token endpoint được client gọi trực tiếp để đổi code cùng `code_verifier` thành token. Confidential client xác thực theo phương thức đã đăng ký. Public client không thể dựa vào một client secret nhúng trong ứng dụng và sử dụng PKCE cùng các ràng buộc phù hợp. Token endpoint cũng có thể nhận refresh token hoặc grant khác nếu client và máy chủ hỗ trợ.

Authorization endpoint và token endpoint có vai trò khác nhau. Authorization endpoint xử lý tương tác với người dùng; token endpoint xử lý việc cấp token cho client. Không gửi client secret hoặc refresh token qua trình duyệt khi không cần thiết, và không đưa token vào query string của URL.

### JWKS URI và vòng đời khóa

JWKS (JSON Web Key Set) là một tài liệu JSON chứa các khóa công khai. Khi metadata công bố `jwks_uri`, client hoặc resource server có thể lấy khóa từ địa chỉ này để xác minh chữ ký ID token hoặc access token JWT theo profile tương ứng.

Mỗi khóa có thể có `kid` (key ID) để bên xác minh chọn đúng khóa trong JWKS. Token có thể chứa `kid` trong header. Bên xác minh cần tìm khóa tương ứng trong tập khóa được tải từ `jwks_uri` tin cậy, kiểm tra thuật toán theo chính sách và xác minh chữ ký. Không lấy khóa tùy ý từ URL `jku`, `x5u` hoặc trường do token không tin cậy chỉ định.

Nhà cung cấp có thể luân chuyển khóa. Trong thời gian chuyển tiếp, JWKS có thể chứa cả khóa cũ và khóa mới để token đã phát hành vẫn được xác minh. Client nên cache JWKS theo chính sách hợp lý, tải lại khi gặp `kid` chưa biết và giới hạn việc tải lại để tránh bị lợi dụng gây quá tải. Nếu chữ ký vẫn không xác minh được sau khi cập nhật khóa tin cậy, token phải bị từ chối.

## 3. OAuth 2.0 Authorization Server Metadata theo RFC 8414

RFC 8414 định nghĩa tài liệu metadata cho OAuth 2.0 Authorization Server. Tài liệu này mô tả issuer, các endpoint và khả năng của AS để client biết cách tương tác mà không cần dò tìm từng địa chỉ.

Một số trường thường gặp:

| Trường metadata | Ý nghĩa |
|---|---|
| `issuer` | Định danh issuer của Authorization Server. Đây là trường bắt buộc và dùng để kiểm tra sự khớp với issuer đã cấu hình. |
| `authorization_endpoint` | Địa chỉ authorization endpoint nếu AS hỗ trợ luồng cần tương tác này. |
| `token_endpoint` | Địa chỉ token endpoint. |
| `jwks_uri` | Địa chỉ tài liệu JWKS để lấy khóa công khai. |
| `registration_endpoint` | Địa chỉ đăng ký client động nếu được hỗ trợ. |
| `scopes_supported` | Danh sách scope mà AS công bố hỗ trợ. |
| `response_types_supported` | Các loại response type được hỗ trợ, ví dụ `code`. |
| `grant_types_supported` | Các grant được hỗ trợ, ví dụ `authorization_code`, `refresh_token` hoặc `client_credentials`. |
| `token_endpoint_auth_methods_supported` | Các phương thức xác thực client tại token endpoint. |
| `token_endpoint_auth_signing_alg_values_supported` | Thuật toán ký được hỗ trợ cho phương thức xác thực client dùng chữ ký. |
| `code_challenge_methods_supported` | Phương thức PKCE được hỗ trợ, ví dụ `S256`. |
| `revocation_endpoint` | Địa chỉ thu hồi token nếu được hỗ trợ. |
| `introspection_endpoint` | Địa chỉ introspection nếu được hỗ trợ. |
| `service_documentation` | Địa chỉ tài liệu dịch vụ. |

Ví dụ rút gọn về một tài liệu OAuth Authorization Server Metadata (giá trị chỉ minh họa):

```json
{
  "issuer": "https://as.example.net",
  "authorization_endpoint": "https://as.example.net/authorize",
  "token_endpoint": "https://as.example.net/token",
  "jwks_uri": "https://as.example.net/keys",
  "scopes_supported": ["openid", "profile", "tasks.read"],
  "response_types_supported": ["code"],
  "grant_types_supported": ["authorization_code", "refresh_token", "client_credentials"],
  "token_endpoint_auth_methods_supported": ["client_secret_basic", "private_key_jwt"],
  "code_challenge_methods_supported": ["S256"],
  "revocation_endpoint": "https://as.example.net/revoke",
  "introspection_endpoint": "https://as.example.net/introspect"
}
```

Các giá trị trong tài liệu thật phải được lấy từ issuer tin cậy. Không suy ra rằng một scope có thể được cấp cho mọi client chỉ vì scope xuất hiện trong `scopes_supported`; quyền thực tế còn phụ thuộc đăng ký client, consent và chính sách của AS. Tương tự, việc công bố `client_credentials` không có nghĩa mọi client đều được phép dùng grant này.

### URL well-known của OAuth Authorization Server Metadata

Với RFC 8414, đường dẫn discovery được tạo từ issuer theo quy tắc riêng của chuẩn. Phần `/.well-known/oauth-authorization-server` được chèn sau phần authority (host và port) và trước path của issuer nếu issuer có path.

Ví dụ:

| Issuer đã cấu hình | URL metadata theo RFC 8414 |
|---|---|
| `https://as.example.net` | `https://as.example.net/.well-known/oauth-authorization-server` |
| `https://as.example.net/tenant-a` | `https://as.example.net/.well-known/oauth-authorization-server/tenant-a` |

Quy tắc này quan trọng với nhà cung cấp đa tenant hoặc issuer nằm dưới một path. Không tự áp dụng cách nối hậu tố của OIDC Discovery cho RFC 8414, vì hai chuẩn tạo URL well-known khác nhau.

## 4. OpenID Connect Discovery

OIDC Discovery định nghĩa cách Relying Party tìm cấu hình của OpenID Provider. Tài liệu discovery thường có tên `openid-configuration` và bao gồm các thông tin cần thiết để khởi tạo luồng đăng nhập, xác minh ID token và gọi UserInfo endpoint.

Các trường quan trọng thường gặp:

| Trường | Ý nghĩa |
|---|---|
| `issuer` | Issuer của OP; phải khớp chính xác với issuer mà RP tin cậy và với claim `iss` trong ID token. |
| `authorization_endpoint` | Nơi bắt đầu luồng đăng nhập/ủy quyền. |
| `token_endpoint` | Nơi đổi authorization code hoặc refresh token. |
| `userinfo_endpoint` | Nơi lấy thêm claim người dùng bằng access token. |
| `jwks_uri` | Nơi lấy khóa công khai xác minh ID token. |
| `registration_endpoint` | Nơi đăng ký client động nếu hỗ trợ. |
| `scopes_supported` | Scope được OP công bố, bao gồm `openid` và có thể có `profile`, `email` hoặc scope riêng. |
| `response_types_supported` | Response type được hỗ trợ, thường có `code`. |
| `response_modes_supported` | Cách trả response được hỗ trợ, chẳng hạn `query`, `fragment` hoặc `form_post`. |
| `subject_types_supported` | Các loại định danh subject được hỗ trợ, ví dụ `public` hoặc `pairwise`. |
| `id_token_signing_alg_values_supported` | Thuật toán ký ID token được OP hỗ trợ. |
| `token_endpoint_auth_methods_supported` | Phương thức xác thực client tại token endpoint. |
| `claims_supported` | Các claim mà OP có thể cung cấp. |
| `end_session_endpoint` | Endpoint logout nếu OP hỗ trợ RP-Initiated Logout. |
| `code_challenge_methods_supported` | Phương thức PKCE được công bố nếu metadata có trường này. |

Ví dụ rút gọn về OIDC Discovery (giá trị chỉ minh họa):

```json
{
  "issuer": "https://login.example.net",
  "authorization_endpoint": "https://login.example.net/authorize",
  "token_endpoint": "https://login.example.net/token",
  "userinfo_endpoint": "https://login.example.net/userinfo",
  "jwks_uri": "https://login.example.net/.well-known/jwks.json",
  "scopes_supported": ["openid", "profile", "email"],
  "response_types_supported": ["code"],
  "subject_types_supported": ["public", "pairwise"],
  "id_token_signing_alg_values_supported": ["RS256"],
  "token_endpoint_auth_methods_supported": ["client_secret_basic", "private_key_jwt"],
  "code_challenge_methods_supported": ["S256"],
  "end_session_endpoint": "https://login.example.net/logout"
}
```

Đây là tài liệu mô tả khả năng của OP. Ví dụ, `id_token_signing_alg_values_supported` nói những thuật toán OP có thể dùng để ký ID token; client vẫn cần áp dụng allowlist thuật toán của chính mình và xác minh chữ ký bằng khóa tin cậy. Metadata không cho phép token tự chọn một thuật toán bất kỳ.

### URL well-known của OIDC Discovery

Với OIDC Discovery, client nối `/.well-known/openid-configuration` vào issuer URL. Nếu issuer có path, phần well-known được nối sau path đó.

| Issuer đã cấu hình | URL OIDC Discovery |
|---|---|
| `https://login.example.net` | `https://login.example.net/.well-known/openid-configuration` |
| `https://login.example.net/tenant-a` | `https://login.example.net/tenant-a/.well-known/openid-configuration` |

Ví dụ issuer có path cho thấy cách dựng URL OIDC khác với RFC 8414. Client cần biết mình đang tìm OAuth AS Metadata hay OIDC Provider Configuration và áp dụng đúng quy tắc của chuẩn tương ứng. Issuer được công bố trong tài liệu vẫn phải khớp chính xác với issuer ban đầu, bao gồm scheme, host, path và quy tắc dấu gạch chéo theo định danh đã cấu hình.

## 5. Phân biệt OAuth AS Metadata và OIDC Discovery

Hai tài liệu có nhiều trường giống nhau vì OIDC được xây dựng trên OAuth 2.0, nhưng mục tiêu và tập trường có khác biệt:

| Tiêu chí | OAuth 2.0 AS Metadata (RFC 8414) | OIDC Discovery |
|---|---|---|
| Đối tượng mô tả | Authorization Server. | OpenID Provider. |
| Mục đích | Công bố endpoint và khả năng OAuth. | Công bố cấu hình xác thực OIDC cùng các endpoint OAuth liên quan. |
| URL well-known | `/.well-known/oauth-authorization-server` được chèn trước path của issuer. | `/.well-known/openid-configuration` được nối sau issuer URL. |
| Trường đặc trưng | Grant, response type, phương thức xác thực token endpoint, introspection và revocation. | Subject type, thuật toán ký ID token, UserInfo, claim và logout OIDC. |
| Trường chung | `issuer`, authorization/token endpoint, JWKS URI, scopes và một số khả năng client. | Có nhiều trường tương ứng và bổ sung thông tin riêng của OIDC. |

Một OP thường cung cấp OIDC Discovery vì client cần biết cách xác thực người dùng. Một AS chỉ hỗ trợ OAuth có thể cung cấp RFC 8414 metadata mà không phải là OP và không phát hành ID token. Không được suy luận rằng có OAuth metadata là có OIDC, hoặc mọi trường OIDC đều có trong OAuth AS Metadata.

## 6. Đọc và sử dụng metadata theo cách an toàn

Quy trình thực tế nên bắt đầu từ một issuer được cấu hình hoặc được xác minh qua quy trình quản trị. Sau đó, client tải metadata và kiểm tra các trường trước khi sử dụng endpoint.

1. **Xác định issuer đáng tin cậy.** Issuer thường được cấu hình bởi tổ chức, quản trị viên, quy trình đăng ký tenant hoặc một nguồn liên kết danh tính đã xác minh. Không lấy issuer từ tham số URL tùy ý mà không có kiểm tra.
2. **Tạo URL discovery đúng chuẩn.** Chọn OIDC Discovery hoặc RFC 8414 theo giao thức và áp dụng đúng quy tắc với issuer có path.
3. **Tải metadata qua HTTPS.** Xác minh chứng thư TLS, xử lý lỗi HTTP và kiểu nội dung, giới hạn kích thước phản hồi và tránh chuyển hướng sang miền không tin cậy.
4. **So khớp issuer.** Giá trị `issuer` trong metadata phải khớp chính xác với issuer đã cấu hình. Không tự bỏ path, đổi host, chuẩn hóa dấu gạch chéo hoặc chấp nhận issuer gần giống.
5. **Kiểm tra endpoint và khả năng.** Chỉ dùng các endpoint phù hợp với giao thức, client và luồng đã đăng ký. Kiểm tra scheme, host, chính sách mạng, response type, grant, scope, thuật toán và phương thức xác thực client.
6. **Lấy khóa từ JWKS URI đáng tin cậy.** Xác minh ID token/access token theo profile; kiểm tra issuer, audience, thời hạn, chữ ký và các claim cần thiết.
7. **Cache và cập nhật có kiểm soát.** Tôn trọng cache header hoặc chính sách TTL hợp lý, cập nhật khi metadata/khóa thay đổi và theo dõi thay đổi endpoint bất thường.

Metadata thường được công bố qua HTTPS nhưng bản thân tài liệu không mặc nhiên được ký bằng một chữ ký độc lập. TLS xác thực kết nối đến miền issuer theo hệ thống chứng thư được tin cậy. Trong môi trường liên kết danh tính có yêu cầu bảo đảm cao, tổ chức có thể cần thêm metadata ký số, trust framework, danh sách issuer cho phép hoặc xác minh ngoài băng theo chính sách của mình.

### Issuer phải khớp với token

Giả sử ứng dụng đã cấu hình issuer là `https://login.example.net/tenant-a`. Metadata được tải từ URL discovery tương ứng phải công bố chính xác issuer đó. Khi nhận ID token, claim `iss` cũng phải khớp chính xác. Nếu metadata trả về issuer `https://login.example.net/tenant-b` hoặc token có issuer khác, client phải từ chối phản hồi.

Kiểm tra issuer giúp chống nhầm lẫn giữa các nhà cung cấp hoặc tenant, bao gồm các kiểu tấn công issuer mix-up. Không dùng riêng tên hiển thị của nhà cung cấp, email người dùng hay hostname gần giống để quyết định token thuộc issuer nào.

### Kiểm tra endpoint và chống SSRF

Nếu ứng dụng cho người dùng nhập issuer hoặc quản trị viên thêm tenant từ một URL, chức năng discovery có thể bị lợi dụng để khiến máy chủ gửi yêu cầu đến địa chỉ nội bộ hoặc dịch vụ không được phép. Đây là nhóm rủi ro SSRF (Server-Side Request Forgery).

Các biện pháp kiểm soát gồm:

- Chỉ cho phép issuer từ danh sách đã đăng ký hoặc quy trình quản trị đã xác minh; nếu cần hỗ trợ tenant mới, xác thực quyền thêm tenant trước khi fetch.
- Bắt buộc HTTPS và kiểm tra chứng thư; áp dụng chính sách mạng chặn địa chỉ loopback, link-local, private hoặc vùng nhạy cảm nếu không nằm trong trust policy.
- Kiểm tra DNS và địa chỉ IP sau phân giải; xử lý cẩn thận thay đổi DNS và DNS rebinding.
- Hạn chế hoặc tắt redirect khi tải metadata/JWKS; nếu cho phép, phải kiểm tra lại scheme, host và địa chỉ đích ở từng bước.
- Giới hạn thời gian kết nối, kích thước phản hồi, số lần thử và tần suất cập nhật.
- Không chuyển tiếp cookie, header xác thực nội bộ hoặc thông tin bí mật của ứng dụng đến endpoint discovery.

Client không nên lấy URL JWKS từ header JWT không tin cậy. `jwks_uri` phải đến từ metadata đã xác minh của issuer. Nếu endpoint metadata thay đổi bất ngờ sang host khác, cần áp dụng chính sách xác minh và cảnh báo thay đổi thay vì tự động tin tưởng.

## 7. JWKS cache và luân chuyển khóa

Việc tải JWKS trong mọi yêu cầu API gây độ trễ và tăng tải cho OP. Vì vậy, client hoặc resource server thường cache tập khóa công khai trong một khoảng thời gian. Cách cache cần cân bằng giữa hiệu năng và khả năng cập nhật khóa khi nhà cung cấp luân chuyển.

Một chiến lược vận hành phổ biến:

1. Tải JWKS từ `jwks_uri` lấy từ metadata đáng tin cậy và cache theo HTTP cache header hoặc TTL được quản trị.
2. Khi xác minh token, chọn khóa phù hợp với `kid`, loại khóa, mục đích sử dụng và thuật toán được cho phép.
3. Khi `kid` chưa có trong cache, thực hiện một lần refresh có giới hạn rồi thử xác minh lại.
4. Hỗ trợ giai đoạn chồng lấn khóa cũ/mới để token đang còn hiệu lực không bị lỗi trong lúc luân chuyển.
5. Khi khóa bị thu hồi hoặc có sự cố, cập nhật cache theo chính sách khẩn cấp, vô hiệu hóa khóa bị ảnh hưởng và giám sát các token không còn xác minh được.

Không được chấp nhận token chỉ vì `kid` tồn tại. Bên xác minh vẫn phải kiểm tra chữ ký, thuật toán, issuer, audience, thời hạn và loại token. `kid` chỉ là gợi ý chọn khóa trong tập khóa đã tin cậy, không phải bằng chứng token hợp lệ.

## 8. Metadata hỗ trợ Authorization Code, PKCE và client authentication ra sao?

Metadata giúp client biết nhà cung cấp hỗ trợ những tham số và phương thức nào. Ví dụ:

- `response_types_supported` cho biết có hỗ trợ `code` hay không.
- `grant_types_supported` mô tả grant mà AS công bố.
- `code_challenge_methods_supported` có thể công bố `S256`, giúp client chọn phương thức PKCE được hỗ trợ.
- `token_endpoint_auth_methods_supported` công bố các cách xác thực client như `client_secret_basic` hoặc `private_key_jwt`.
- `id_token_signing_alg_values_supported` mô tả thuật toán ký ID token mà OP có thể sử dụng.

Client cần đối chiếu metadata với đăng ký của chính nó. Ví dụ, metadata công bố `private_key_jwt` không có nghĩa client có thể tự dùng phương thức đó nếu client chưa được đăng ký với khóa công khai tương ứng. Metadata nói khả năng chung của máy chủ; đăng ký client và chính sách mới xác định quyền cụ thể của từng ứng dụng.

Nếu metadata công bố `S256`, ứng dụng nên dùng phương thức này cho PKCE. Nếu trường không xuất hiện, client phải áp dụng quy tắc của chuẩn và chính sách triển khai; không được tự giả định một phương thức yếu hơn là an toàn hoặc được hỗ trợ. Với ứng dụng mới, Authorization Code với PKCE là lựa chọn phù hợp cho web, mobile và public client.

## 9. Ví dụ một ứng dụng tích hợp OIDC

Giả sử một tổ chức cấu hình issuer `https://login.example.net/tenant-a` cho ứng dụng quản lý công việc. Ứng dụng là confidential client vì có backend được kiểm soát. Backend nhận issuer từ cấu hình quản trị đã được xác minh, dựng URL OIDC Discovery:

```text
https://login.example.net/tenant-a/.well-known/openid-configuration
```

Ứng dụng tải tài liệu qua HTTPS, kiểm tra `issuer` đúng bằng `https://login.example.net/tenant-a`, rồi đọc `authorization_endpoint`, `token_endpoint` và `jwks_uri`. Ứng dụng kiểm tra metadata có hỗ trợ response type `code`, phương thức xác thực client mà backend đã đăng ký và PKCE `S256`.

Khi nhân viên đăng nhập, backend khởi tạo Authorization Code Flow, tạo state, nonce và PKCE challenge, rồi chuyển trình duyệt đến authorization endpoint. OP xác thực nhân viên và trả authorization code về callback. Backend kiểm tra state, gửi code cùng verifier đến token endpoint và xác thực client theo phương thức đã đăng ký. Sau khi nhận token, backend xác minh ID token bằng khóa từ JWKS, so khớp issuer, audience, thời hạn và nonce rồi tạo phiên ứng dụng.

Khi backend cần gọi API công việc, nó gửi access token đến API. API xác minh access token theo issuer và audience dành cho API, dùng khóa từ JWKS nếu token là JWT hoặc introspection nếu token là opaque. Nếu nhà cung cấp luân chuyển khóa, backend/API cập nhật JWKS theo chiến lược cache. Nếu issuer hoặc endpoint thay đổi ngoài dự kiến, hệ thống dừng sử dụng cấu hình mới cho đến khi thay đổi được xác minh.

Ví dụ này cho thấy discovery giúp ứng dụng tìm đúng endpoint và khóa, trong khi xác minh issuer và token duy trì ranh giới tin cậy trong suốt quá trình đăng nhập và gọi API.

## 10. Nguyên tắc cần ghi nhớ

1. Endpoint là địa chỉ cho một chức năng; metadata mô tả issuer, endpoint và khả năng của máy chủ; discovery là cách tìm metadata.
2. OAuth 2.0 Authorization Server Metadata theo RFC 8414 và OIDC Discovery có đường dẫn well-known khác nhau, đặc biệt khi issuer có path.
3. Bắt đầu từ issuer đã được xác minh; so khớp chính xác trường `issuer` trong metadata và claim `iss` trong token.
4. Dùng `authorization_endpoint` cho tương tác đăng nhập/ủy quyền, `token_endpoint` để đổi code/refresh token và `jwks_uri` để lấy khóa công khai xác minh token.
5. Metadata công bố khả năng chung của máy chủ, không tự cấp quyền cho từng client và không thay thế đăng ký client.
6. Cache metadata/JWKS có kiểm soát, hỗ trợ luân chuyển khóa và từ chối token không xác minh được.
7. Bảo vệ discovery khỏi issuer tùy ý, redirect độc hại, SSRF và endpoint không thuộc miền tin cậy.
8. Discovery không phải cơ chế tạo niềm tin: TLS, trust policy, issuer matching và xác minh token vẫn bắt buộc.

Khi tích hợp một nhà cung cấp OAuth/OIDC, hãy kiểm tra rõ issuer nào được tin cậy, tài liệu metadata nào được dùng, endpoint nào phục vụ từng bước, khóa được lấy từ đâu và điều kiện nào khiến ứng dụng từ chối cấu hình hoặc token. Những kiểm tra này giúp các ứng dụng web, mobile và dịch vụ sử dụng cùng một nhà cung cấp một cách nhất quán và an toàn.
