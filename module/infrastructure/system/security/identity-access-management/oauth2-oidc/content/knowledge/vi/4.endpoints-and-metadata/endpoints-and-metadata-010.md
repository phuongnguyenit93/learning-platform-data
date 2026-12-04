# Khác biệt giữa chuẩn công khai với hành vi riêng của nhà cung cấp

OAuth 2.0 và OpenID Connect (OIDC) định nghĩa các giao thức để client làm việc với authorization server và OpenID Provider. Các chuẩn công khai mô tả ý nghĩa của endpoint, tham số, token, metadata và quy tắc trao đổi. Tuy nhiên, mỗi nhà cung cấp có thể triển khai những tập tính năng khác nhau, đặt endpoint ở địa chỉ riêng, áp dụng chính sách riêng hoặc bổ sung phần mở rộng. Vì vậy, tích hợp OAuth/OIDC cần hiểu rõ đâu là hợp đồng được chuẩn hóa, đâu là khả năng được công bố và đâu là hành vi riêng của một nhà cung cấp.

Một URL như `/authorize`, `/token` hay `/userinfo` không phải là đường dẫn cố định bắt buộc cho mọi hệ thống. Client cần biết issuer và khám phá hoặc nhận cấu hình endpoint đáng tin cậy. Tương tự, một tham số được một nhà cung cấp hỗ trợ chưa chắc là tham số chuẩn của OAuth; một trường metadata có tên giống nhau cũng chưa chắc có cùng ngữ nghĩa nếu không có đặc tả định nghĩa.

Trong phạm vi SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, việc phân biệt này giúp xây dựng tích hợp an toàn cho nhiều identity provider, không phụ thuộc vào một sản phẩm, ngôn ngữ lập trình hay framework cụ thể. OAuth 2.0 cung cấp cơ chế ủy quyền; OIDC bổ sung quy tắc xác thực danh tính. Chuẩn công khai tạo nền tảng tương tác, còn tài liệu nhà cung cấp mô tả cấu hình và chính sách của triển khai cụ thể.

## Chuẩn công khai, hồ sơ triển khai và phần mở rộng

**Chuẩn công khai** là đặc tả được công bố, có định danh và phiên bản rõ ràng, chẳng hạn RFC hoặc OpenID Connect Core/Discovery. Đặc tả định nghĩa các thành phần giao thức, tên tham số, kiểu dữ liệu, quy tắc xác minh và từ khóa yêu cầu như MUST, SHOULD, MAY. Khi hai hệ thống tuân thủ cùng một đặc tả và profile tương thích, chúng có cơ sở để trao đổi theo cùng một hợp đồng.

**Hồ sơ triển khai (profile)** chọn một tập con hoặc kết hợp nhiều chuẩn để đáp ứng nhu cầu cụ thể. Ví dụ, một tổ chức có thể yêu cầu mọi ứng dụng đăng nhập người dùng dùng OIDC Authorization Code Flow với PKCE, chỉ chấp nhận một số thuật toán ký, và yêu cầu access token có audience rõ ràng. Những quy tắc này có thể chặt hơn mức tối thiểu của giao thức. Profile có thể được tổ chức công bố hoặc được hai bên thống nhất trong hợp đồng tích hợp.

**Phần mở rộng (extension)** bổ sung chức năng mà chuẩn cơ sở chưa định nghĩa hoặc chưa mô tả đủ. Một phần mở rộng có thể có RFC riêng, ví dụ Pushed Authorization Requests (PAR), JWT-Secured Authorization Request (JAR), JWT-Secured Authorization Response Mode (JARM), Resource Indicators, DPoP hoặc OAuth mTLS. Khi phần mở rộng có đặc tả công khai, nó vẫn là một chuẩn có thể triển khai liên tác; client cần xác nhận cả hai phía hỗ trợ và thống nhất profile sử dụng.

**Hành vi riêng của nhà cung cấp** là cách một sản phẩm triển khai chuẩn, lựa chọn mặc định, chính sách quản trị, giao diện consent, claim riêng hoặc phần mở rộng chưa có đặc tả chung. Hành vi riêng có thể hợp lệ nếu vẫn tuân thủ các yêu cầu của chuẩn liên quan. Nếu một hành vi khác với yêu cầu MUST của chuẩn mà sản phẩm tuyên bố hỗ trợ, đó có thể là sai lệch tương thích và cần được đánh giá như một vấn đề triển khai.

| Lớp | Điều nó trả lời | Ví dụ |
| --- | --- | --- |
| Chuẩn công khai | Giao thức và ngữ nghĩa bắt buộc/khuyến nghị là gì? | RFC 6749, RFC 8414, OIDC Core, OIDC Discovery |
| Profile | Tổ chức chọn cách dùng chuẩn nào? | Chỉ cho phép Authorization Code + PKCE, yêu cầu audience cụ thể |
| Extension | Có cơ chế bổ sung nào được chuẩn hóa? | RFC 9126 PAR, RFC 9449 DPoP, RFC 8705 mTLS |
| Hành vi nhà cung cấp | Sản phẩm cụ thể cấu hình, mặc định và mở rộng ra sao? | Đường dẫn tenant, scope riêng, claim riêng, thời hạn token mặc định |

Không nên xem mọi khác biệt giữa các nhà cung cấp là lỗi chuẩn. Một nhà cung cấp có thể hỗ trợ ít grant type hơn, yêu cầu thêm xác thực client, hoặc áp dụng chính sách consent nghiêm ngặt hơn. Điều cần kiểm tra là khác biệt đó có được chuẩn cho phép, có được tài liệu hóa, và có phù hợp với profile mà ứng dụng dựa vào hay không.

## Những chuẩn nền tảng cần nhận diện

Các đặc tả sau thường xuất hiện trong một hệ thống OAuth/OIDC:

| Đặc tả | Phạm vi chính |
| --- | --- |
| OAuth 2.0 (RFC 6749) | Vai trò, authorization endpoint, token endpoint, grant và khung ủy quyền. |
| Bearer Token Usage (RFC 6750) | Cách gửi bearer access token và các lỗi liên quan. |
| OpenID Connect Core 1.0 | Xác thực trên OAuth 2.0, ID token, UserInfo và các quy tắc client/provider. |
| OAuth Authorization Server Metadata (RFC 8414) | Metadata để khám phá issuer, endpoint và khả năng của authorization server. |
| OpenID Connect Discovery 1.0 | Cách khám phá cấu hình OpenID Provider và UserInfo endpoint. |
| PKCE (RFC 7636) | Ràng buộc authorization code với client đã khởi tạo yêu cầu. |
| OAuth Token Revocation (RFC 7009) | Endpoint và quy tắc yêu cầu thu hồi token. |
| OAuth Token Introspection (RFC 7662) | Endpoint để resource server hỏi trạng thái và thuộc tính token. |
| Dynamic Client Registration (RFC 7591) | Đăng ký client qua registration endpoint. |
| OAuth 2.0 Security Best Current Practice (RFC 9700) | Các khuyến nghị bảo mật hiện đại cho triển khai OAuth. |

Các extension có thể được dùng khi kiến trúc cần chúng:

- **RFC 9126 – PAR:** gửi authorization request trực tiếp đến authorization server qua back-channel trước khi điều hướng trình duyệt.
- **RFC 9101 – JAR:** ký hoặc mã hóa authorization request trong Request Object.
- **RFC 9207 – Authorization Server Issuer Identification:** giúp client xác định issuer đã tạo authorization response, hỗ trợ phòng chống authorization server mix-up.
- **RFC 8707 – Resource Indicators:** chỉ rõ resource đích để authorization server cấp token phù hợp với API đó.
- **RFC 8705 – OAuth mTLS:** dùng mutual TLS cho xác thực client và/hoặc sender-constrained token.
- **RFC 9449 – DPoP:** ràng buộc token với khóa của client bằng bằng chứng ở tầng ứng dụng.

Việc một sản phẩm quảng bá hỗ trợ OAuth 2.0 hoặc OIDC không tự động có nghĩa nó hỗ trợ tất cả RFC và extension. Cần tra capability metadata và tài liệu phiên bản đang triển khai.

## Endpoint là địa chỉ được khám phá, không phải đường dẫn cố định

Một authorization server có thể cung cấp các endpoint ở nhiều host hoặc path khác nhau. Ví dụ, một dịch vụ có thể dùng `https://login.example.com/tenant-a/oauth2/authorize`, trong khi dịch vụ khác dùng `https://identity.example.net/connect/authorize`. Tên path chỉ là cách tổ chức của nhà cung cấp; ý nghĩa của endpoint đến từ chuẩn và metadata công bố.

Các endpoint thường gặp:

| Endpoint | Mục đích | Đặc tả liên quan |
| --- | --- | --- |
| Authorization endpoint | Nhận yêu cầu ủy quyền qua trình duyệt hoặc user agent. | OAuth 2.0, OIDC Core |
| Token endpoint | Đổi authorization code hoặc grant khác lấy token; xử lý refresh token. | OAuth 2.0 |
| JWKS URI | Cung cấp bộ khóa công khai để client/resource server xác minh chữ ký token theo profile. | JWK (RFC 7517), OIDC Discovery, RFC 8414 metadata |
| UserInfo endpoint | Trả thông tin người dùng theo access token hợp lệ trong OIDC. | OIDC Core |
| Registration endpoint | Nhận yêu cầu đăng ký client động. | RFC 7591 |
| Revocation endpoint | Nhận yêu cầu thu hồi token. | RFC 7009 |
| Introspection endpoint | Cho resource server kiểm tra trạng thái và thuộc tính token. | RFC 7662 |
| PAR endpoint | Nhận authorization request qua back-channel. | RFC 9126 |
| End-session endpoint | Xử lý yêu cầu đăng xuất theo profile logout OIDC được hỗ trợ. | OIDC RP-Initiated Logout |

Không phải mọi server đều triển khai mọi endpoint. Ví dụ, một authorization server có thể không hỗ trợ introspection nếu resource server chỉ dùng JWT access token tự xác minh; một provider có thể không bật dynamic registration. Endpoint cũng có thể yêu cầu xác thực riêng hoặc chỉ mở trong mạng nội bộ.

## Khám phá metadata OAuth và OIDC

Thay vì tự ghép đường dẫn endpoint, client có thể dùng metadata discovery. Hai cơ chế có liên quan nhưng có tên tài liệu và quy tắc URL khác nhau:

- **OAuth Authorization Server Metadata**, được định nghĩa trong RFC 8414, mô tả issuer, endpoint và capability của authorization server.
- **OpenID Connect Discovery**, thuộc bộ OIDC, mô tả cấu hình OpenID Provider, bao gồm các endpoint và khả năng xác thực.

Một số URL phổ biến thường có dạng `/.well-known/oauth-authorization-server` cho OAuth metadata hoặc `/.well-known/openid-configuration` cho OIDC discovery. Khi issuer có path, quy tắc tạo URL well-known của hai đặc tả không hoàn toàn giống nhau; client cần làm theo đúng đặc tả, không tự nối chuỗi theo phỏng đoán. Một số nhà cung cấp còn có cấu trúc tenant hoặc domain tùy chỉnh được mô tả trong tài liệu riêng.

Metadata thường là tài liệu JSON. Ví dụ rút gọn sau chỉ minh họa những trường hay gặp, không phải bộ trường bắt buộc đầy đủ cho mọi triển khai:

```json
{
  "issuer": "https://id.example.com/tenant-a",
  "authorization_endpoint": "https://id.example.com/tenant-a/authorize",
  "token_endpoint": "https://id.example.com/tenant-a/token",
  "jwks_uri": "https://id.example.com/tenant-a/keys",
  "userinfo_endpoint": "https://id.example.com/tenant-a/userinfo",
  "response_types_supported": ["code"],
  "grant_types_supported": ["authorization_code", "refresh_token"],
  "code_challenge_methods_supported": ["S256"],
  "token_endpoint_auth_methods_supported": ["client_secret_basic", "private_key_jwt"]
}
```

Một số trường mô tả khả năng có thể có trong server, không khẳng định mọi client đều được phép dùng. Ví dụ, `grant_types_supported` không chứng minh client cụ thể đã được bật grant đó; `scopes_supported` không đồng nghĩa người dùng đã consent; `token_endpoint_auth_methods_supported` không có nghĩa mọi phương thức đều phù hợp với loại client của ứng dụng.

Các trường quan trọng thường bao gồm:

| Trường metadata | Cách sử dụng |
| --- | --- |
| `issuer` | Định danh issuer. Client phải kiểm tra chính xác issuer trong metadata và đối chiếu với issuer đã cấu hình cũng như claim `iss` của ID token. |
| `authorization_endpoint` | Địa chỉ bắt đầu authorization request. |
| `token_endpoint` | Địa chỉ đổi code, refresh token hoặc grant khác. |
| `jwks_uri` | Địa chỉ tải khóa công khai để xác minh chữ ký. |
| `userinfo_endpoint` | Endpoint OIDC để lấy thêm claim người dùng. |
| `registration_endpoint` | Endpoint đăng ký client nếu được hỗ trợ. |
| `revocation_endpoint` | Endpoint thu hồi token nếu được hỗ trợ. |
| `introspection_endpoint` | Endpoint introspection nếu được hỗ trợ. |
| `response_types_supported` | Các response type server hỗ trợ. |
| `grant_types_supported` | Các grant type server hỗ trợ. |
| `scopes_supported` | Các scope server công bố; trường này có thể không xuất hiện. |
| `token_endpoint_auth_methods_supported` | Các phương thức xác thực client tại token endpoint. |
| `id_token_signing_alg_values_supported` | Các thuật toán ký ID token được provider công bố trong OIDC Discovery. |
| `code_challenge_methods_supported` | Các phương thức PKCE được công bố nếu metadata hỗ trợ trường này. |

Metadata có thể chứa các trường mở rộng với tên riêng hoặc tên đã được đăng ký trong một extension. Client chỉ nên hiểu trường khi có đặc tả hoặc tài liệu đáng tin cậy giải thích ngữ nghĩa. Trường không biết thường phải được bỏ qua theo quy tắc metadata, thay vì tự suy diễn nó là một tính năng chuẩn.

## Đối chiếu capability trước khi tích hợp

Client nên xác định tập tính năng tối thiểu cần dùng rồi so sánh với metadata và tài liệu của provider. Ví dụ:

1. Ứng dụng cần Authorization Code Flow; kiểm tra `response_types_supported` có `code` và grant phù hợp có được hỗ trợ.
2. Ứng dụng dùng PKCE; kiểm tra phương thức `S256` được hỗ trợ và yêu cầu chính sách của provider.
3. Client là confidential; chọn một phương thức token endpoint authentication được provider công bố và được client triển khai an toàn.
4. Client xác minh ID token; xác định thuật toán ký được provider hỗ trợ và giao với allowlist an toàn của ứng dụng.
5. API cần access token dành riêng cho resource; kiểm tra provider hỗ trợ audience/resource parameter hoặc cơ chế cấp token tương ứng.
6. Hệ thống cần logout, revocation, introspection hoặc refresh token rotation; xác nhận endpoint, hành vi và điều kiện áp dụng cụ thể.

Không chọn thuật toán bằng cách lấy phần tử đầu tiên trong mảng metadata. Client phải có allowlist thuật toán đã đánh giá, chọn thuật toán chung an toàn và kiểm tra chữ ký thực tế. Nếu không có giao nhau an toàn, tích hợp phải thất bại rõ ràng thay vì hạ cấp sang thuật toán không mong muốn.

Sơ đồ sau minh họa quá trình từ issuer đã được tin cậy đến quyết định sử dụng capability:

```mermaid
flowchart TD
    A[Issuer được cấu hình tin cậy] --> B[Khám phá metadata qua HTTPS]
    B --> C{Issuer trong metadata khớp chính xác?}
    C -- Không --> X[Từ chối cấu hình]
    C -- Có --> D[Kiểm tra endpoint và capability]
    D --> E[Đối chiếu với profile client và allowlist]
    E --> F{Có tập tính năng chung an toàn?}
    F -- Không --> Y[Dừng và yêu cầu cấu hình tương thích]
    F -- Có --> G[Lưu cấu hình và thực hiện luồng OAuth/OIDC]
```

## Những khác biệt nhà cung cấp thường gặp

Các nhà cung cấp có thể cùng hỗ trợ một chuẩn nhưng vẫn khác nhau ở cấu hình và chính sách. Cần phân biệt khác biệt về địa chỉ, capability, profile và quy trình vận hành.

**Issuer và tenant.** Một provider có thể cấp issuer riêng cho từng tenant, realm, tổ chức hoặc custom domain. Một issuer có thể có path; một tenant khác có thể dùng hostname khác. Không được bỏ path, đổi chữ hoa/thường, xóa dấu `/` cuối hoặc chuẩn hóa URL theo ý mình khi so khớp issuer. Hãy dùng đúng issuer được cấu hình và giá trị metadata công bố.

**Endpoint và discovery.** Có provider dùng chung host cho mọi endpoint, có provider tách domain cho authorization, token, keys và UserInfo. Một số triển khai có discovery đầy đủ; một số yêu cầu tenant-specific discovery hoặc cấu hình thủ công. Endpoint phải lấy từ metadata hoặc cấu hình tin cậy đã xác minh, không đoán từ path quen thuộc.

**Scope và audience.** Scope tiêu chuẩn OIDC như `openid`, `profile`, `email` có ngữ nghĩa được định nghĩa trong OIDC. Scope API như `orders.read` hoặc `api://orders/access` thường do provider/resource server đặt tên. Cách chỉ định audience có thể dùng tham số `resource` theo RFC 8707, tham số riêng của provider hoặc cấu hình client ở portal. Không giả định `scope` và `audience` có thể thay thế nhau.

**Access token và claim.** OAuth không bắt buộc access token phải là JWT. Token có thể opaque hoặc có cấu trúc theo profile như JWT Access Token Profile (RFC 9068). Một số provider phát hành JWT với claim riêng; provider khác chỉ cấp chuỗi opaque. Resource server phải theo hợp đồng token của issuer, kiểm tra audience và quyền, không giải mã mọi access token rồi dựa vào claim chưa được cam kết.

**Xác thực client.** Một provider có thể hỗ trợ `client_secret_basic`, `client_secret_post`, `private_key_jwt` hoặc mTLS; provider khác chỉ bật một tập con. Client nên ưu tiên phương thức phù hợp với mức bảo vệ khóa và chính sách tổ chức, tránh gửi secret trong body nếu không cần và không dùng phương thức mà metadata/tài liệu không xác nhận.

**Refresh token.** Chính sách có thể khác nhau về việc có cấp refresh token hay không, thời hạn, rotation, reuse detection, giới hạn phiên và điều kiện cấp lại. Việc nhận được refresh token trong một lần đăng nhập không đảm bảo lần sau cũng được cấp nếu consent, scope, client hoặc chính sách thay đổi. Client phải xử lý trường hợp refresh thất bại và yêu cầu người dùng xác thực lại.

**Consent và xác thực mạnh.** Giao diện consent, administrator consent, MFA, step-up authentication, session duration và claim `acr`/`amr` phụ thuộc provider và chính sách tổ chức. OIDC có cách truyền một số yêu cầu như `prompt`, `max_age`, `acr_values`, nhưng provider có thể hỗ trợ các giá trị và mức bảo đảm khác nhau. Client không được suy ra rằng chỉ vì gửi `acr_values` nên mức xác thực đó chắc chắn đã đạt; phải kiểm tra kết quả theo hợp đồng.

**Logout và revocation.** OIDC RP-Initiated Logout định nghĩa cách client khởi tạo logout, nhưng provider có thể hỗ trợ thêm hoặc giới hạn tham số. Việc logout khỏi provider, xóa phiên ứng dụng, thu hồi refresh token và làm mất hiệu lực access token là các hành động khác nhau. Cần xác nhận chính xác hành vi của từng endpoint.

**Lỗi và giới hạn vận hành.** Các mã lỗi chuẩn như `invalid_request`, `invalid_client`, `invalid_grant` hoặc `unauthorized_client` có ngữ nghĩa được quy định. Provider có thể bổ sung mã lỗi, correlation ID, giới hạn tốc độ, yêu cầu CAPTCHA hoặc quy trình khóa tài khoản. Client nên xử lý mã lỗi chuẩn trước, chỉ dùng extension khi tài liệu provider mô tả rõ và không hiển thị nội dung nhạy cảm cho người dùng.

## Những điều metadata không bảo đảm

Metadata rất hữu ích nhưng không phải lời hứa rằng mọi tính năng đều được bật cho mọi client. Một số giới hạn quan trọng:

- Metadata công bố khả năng ở cấp server; client registration và chính sách tenant có thể giới hạn khả năng của từng ứng dụng.
- `scopes_supported` không phải danh sách quyền mà mọi người dùng đã chấp thuận.
- `response_types_supported` và `grant_types_supported` không thay thế việc kiểm tra client cụ thể được phép dùng flow nào.
- `jwks_uri` cho biết nơi lấy khóa công khai; nó không tự chứng minh issuer là đáng tin. Niềm tin phải bắt đầu từ issuer được cấu hình qua kênh đáng tin cậy.
- `token_endpoint_auth_methods_supported` mô tả phương thức server hỗ trợ; client vẫn cần đăng ký đúng phương thức và có khả năng bảo vệ credential.
- Việc metadata có `revocation_endpoint` không đảm bảo mọi resource server lập tức từ chối access token đã bị thu hồi. Hiệu lực phụ thuộc cách token được kiểm tra.
- Việc metadata có endpoint logout không bảo đảm phiên của ứng dụng đã bị xóa hoặc mọi phiên ở các ứng dụng khác đều kết thúc.

Vì thế, metadata cần được đọc cùng tài liệu nhà cung cấp, cấu hình client và profile bảo mật của tổ chức.

## An toàn khi lấy và sử dụng metadata

Discovery là một bước trong chuỗi tin cậy. Nếu kẻ tấn công điều khiển issuer hoặc metadata URL, client có thể bị chuyển đến authorization endpoint giả, gửi code đến token endpoint sai hoặc tải khóa công khai do kẻ tấn công kiểm soát.

Các nguyên tắc nên áp dụng:

1. **Bắt đầu từ issuer tin cậy.** Issuer nên đến từ cấu hình quản trị, onboarding đã xác minh hoặc danh sách provider được phê duyệt. Không nhận một issuer tùy ý từ tham số người dùng rồi tự động fetch metadata.
2. **Dùng HTTPS và xác minh chứng thư.** Không tắt kiểm tra TLS để xử lý lỗi môi trường. Nếu dùng custom domain, xác minh domain và cấu hình chứng thư theo quy trình onboarding.
3. **So khớp issuer chính xác.** Giá trị `issuer` trong metadata phải khớp với issuer được cấu hình. Claim `iss` trong ID token phải khớp với issuer tin cậy theo quy tắc OIDC.
4. **Kiểm soát URL được tải.** Metadata có thể dẫn đến `jwks_uri` hoặc endpoint khác. Áp dụng chính sách mạng để ngăn SSRF, chặn địa chỉ nội bộ không được phép, giới hạn redirect và kiểm tra host đích.
5. **Xác minh token độc lập với discovery.** Dù metadata hợp lệ, client vẫn phải xác minh chữ ký, issuer, audience, thời hạn, nonce và các claim bắt buộc của ID token. Resource server phải xác minh access token theo profile của API.
6. **Cache có kiểm soát.** Cache metadata và JWKS để tránh gọi liên tục, nhưng tôn trọng cache header và có cơ chế refresh khi gặp `kid` mới hoặc lỗi xác minh do xoay khóa. Không cache vô thời hạn.
7. **Xử lý xoay khóa an toàn.** Provider có thể công bố nhiều khóa trong JWKS trong giai đoạn chuyển tiếp. Client nên chọn khóa theo `kid` và thuật toán được phép, cập nhật JWKS có kiểm soát, không tự tải khóa từ URL không tin cậy trong header token.
8. **Giữ cấu hình theo issuer.** Không dùng nhầm token, khóa hoặc endpoint của tenant này cho tenant khác. Mỗi issuer cần có cấu hình và cache tách biệt.

Nếu discovery thất bại, không nên âm thầm chuyển sang endpoint mặc định hoặc issuer gần giống. Hãy báo lỗi cấu hình, giữ trạng thái fail-closed và yêu cầu người quản trị xác minh lại issuer/metadata. Với provider không hỗ trợ discovery, có thể dùng cấu hình thủ công được phê duyệt, có kiểm tra phiên bản và quy trình cập nhật rõ ràng.

## Ví dụ tích hợp đa nhà cung cấp

Giả sử một nền tảng cần đăng nhập từ hai OpenID Provider. Provider A công bố OIDC Discovery đầy đủ, hỗ trợ Authorization Code, PKCE `S256`, JWKS và UserInfo. Provider B dùng issuer theo tenant, chỉ bật một số endpoint và yêu cầu `private_key_jwt` cho confidential client.

Một cách tích hợp vững chắc là:

1. Quản trị viên đăng ký chính xác issuer của từng provider và xác minh quyền kiểm soát/độ tin cậy của issuer.
2. Client tải discovery metadata qua HTTPS, kiểm tra issuer khớp chính xác và lưu endpoint cùng capability theo từng issuer.
3. Với Provider A, client chọn Authorization Code + PKCE và phương thức token endpoint auth phù hợp với loại client đã đăng ký.
4. Với Provider B, client đọc tài liệu và metadata để xác định cách xử lý tenant, cấu hình `private_key_jwt`, bảo vệ private key và đăng ký public key tương ứng.
5. Với cả hai provider, client chỉ dùng thuật toán nằm trong allowlist, xác minh ID token theo issuer và audience, kiểm tra nonce, rồi liên kết tài khoản bằng cặp issuer và subject.
6. Khi gọi API, client dùng access token đúng audience/resource. API xác minh token theo định dạng và profile do issuer công bố; không giả định hai provider phát cùng định dạng token.
7. Các khác biệt về refresh, logout, consent và claim mapping được đặt trong adapter/cấu hình riêng có tài liệu, còn phần xử lý giao thức chung vẫn tuân theo chuẩn công khai.

Tích hợp đa nhà cung cấp không có nghĩa phải viết một luồng tùy tiện cho mỗi sản phẩm. Có thể giữ phần lõi theo chuẩn chung và cấu hình các khác biệt đã xác minh ở ranh giới provider. Cách này giảm phụ thuộc vào hành vi ngầm và giúp thay đổi provider dễ đánh giá hơn.

## Bảng kiểm khi đọc tài liệu nhà cung cấp

Trước khi đưa một provider vào production, cần ghi nhận tối thiểu:

| Nhóm | Cần xác minh |
| --- | --- |
| Issuer và discovery | Issuer chính xác; URL discovery; quy tắc tenant/custom domain; giá trị issuer trong metadata. |
| Endpoint | Authorization, token, JWKS, UserInfo và các endpoint tùy chọn như revocation, introspection, registration, PAR, logout. |
| Flow và PKCE | Response type, grant type, `S256`, yêu cầu PKCE và các giới hạn client. |
| Client authentication | Loại public/confidential; token endpoint auth method; cách cấp và luân chuyển secret/chứng thư/khóa. |
| Token | Định dạng access token; audience/resource; thuật toán và claim ID token; thời hạn và clock skew. |
| Scope và consent | Scope chuẩn và scope riêng; admin consent; cách yêu cầu quyền tăng dần; giới hạn tenant. |
| Phiên và thu hồi | Refresh token, rotation/reuse detection, logout, revocation, introspection và độ trễ vô hiệu hóa. |
| Lỗi và vận hành | Mã lỗi, rate limit, retry/backoff, correlation ID, cache metadata/JWKS, key rotation và lịch thay đổi. |
| Phần mở rộng | RFC/extension cụ thể, phiên bản, capability metadata và điều kiện kích hoạt. |

Với mỗi khác biệt, nên lưu nguồn tài liệu, ngày kiểm tra, tenant/môi trường áp dụng và kiểm thử chứng minh hành vi. Nếu tài liệu không nói rõ, hãy coi hành vi đó là chưa được xác nhận và hỏi nhà cung cấp hoặc kiểm thử trong môi trường thử nghiệm trước khi dựa vào nó.

## Những lỗi tích hợp thường gặp

- **Hard-code endpoint theo tên quen thuộc.** Đường dẫn có thể khác theo issuer, tenant hoặc phiên bản. Dùng discovery hoặc cấu hình thủ công đã được phê duyệt.
- **Dùng OAuth metadata thay cho OIDC Discovery mà không kiểm tra profile.** Hai cơ chế liên quan nhưng không đồng nhất. Client cần metadata phù hợp với chức năng xác thực OIDC.
- **Chuẩn hóa issuer quá mức.** Không tự bỏ path, đổi host alias hoặc thêm/bỏ dấu `/` trước khi so khớp. Dùng giá trị issuer chính xác.
- **Coi mọi trường metadata là bắt buộc hoặc luôn có.** Kiểm tra yêu cầu REQUIRED/RECOMMENDED/OPTIONAL trong đúng đặc tả và xử lý trường tùy chọn vắng mặt.
- **Coi metadata là quyền đã được cấp.** Capability server, quyền client, consent người dùng và authorization của API là các lớp riêng.
- **Tin claim riêng của provider mà không có hợp đồng.** Chỉ dựa vào claim được chuẩn hóa hoặc được tài liệu hóa rõ, kiểm thử và quản lý phiên bản.
- **Giải mã access token để tự suy ra định dạng.** OAuth không yêu cầu access token là JWT. Resource server phải tuân theo profile token đã thỏa thuận.
- **Không kiểm tra thay đổi metadata/JWKS.** Endpoint hoặc khóa có thể đổi. Cache và refresh cần theo chính sách, đồng thời phải cảnh báo khi issuer hoặc endpoint thay đổi bất thường.
- **Dựa vào hành vi quan sát được nhưng không có tài liệu.** Một mặc định có thể đổi theo tenant hoặc phiên bản. Ghi nhận, kiểm thử và yêu cầu cam kết rõ ràng.

Khi đọc tài liệu provider, hãy tách ba câu hỏi: chuẩn nào định nghĩa hành vi, extension/profile nào đang được dùng, và chính sách riêng nào được cấu hình cho tenant/client. Nếu một khác biệt ảnh hưởng đến issuer, endpoint, token, quyền hoặc vòng đời phiên mà chưa được tài liệu hóa, đừng suy đoán. Xác minh nó bằng metadata, đặc tả và kiểm thử có kiểm soát trước khi đưa vào vận hành.
