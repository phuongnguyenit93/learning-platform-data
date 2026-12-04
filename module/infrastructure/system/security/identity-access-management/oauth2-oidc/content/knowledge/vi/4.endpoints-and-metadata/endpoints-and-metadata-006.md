# Các khả năng được công bố: grant, response, scope và auth method

Authorization server (AS) và OpenID Provider (OP) có thể công bố metadata để ứng dụng biết endpoint nào được cung cấp và những khả năng giao thức nào được hỗ trợ. Trong OpenID Connect (OIDC), client thường lấy tài liệu discovery tại `/.well-known/openid-configuration` của issuer. Với OAuth 2.0, Authorization Server Metadata được định nghĩa trong RFC 8414. Tài liệu metadata giúp client cấu hình luồng làm việc mà không phải đoán endpoint hoặc phương thức xác thực.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, bốn nhóm khả năng quan trọng là grant type, response type, scope và phương thức xác thực client tại token endpoint. Hiểu đúng ý nghĩa của từng trường giúp ứng dụng web, mobile và dịch vụ chọn luồng phù hợp, xác minh cấu hình và tránh nhầm lẫn giữa khả năng của máy chủ với quyền được cấp cho một client cụ thể. Nội dung áp dụng chung cho mọi nền tảng và ngôn ngữ lập trình.

## 1. Metadata mô tả khả năng của authorization server

Một tài liệu OIDC Discovery thường có các trường định danh và endpoint, ví dụ:

```json
{
  "issuer": "https://identity.example.com",
  "authorization_endpoint": "https://identity.example.com/authorize",
  "token_endpoint": "https://identity.example.com/token",
  "userinfo_endpoint": "https://identity.example.com/userinfo",
  "jwks_uri": "https://identity.example.com/.well-known/jwks.json",
  "response_types_supported": ["code"],
  "grant_types_supported": ["authorization_code", "refresh_token", "client_credentials"],
  "scopes_supported": ["openid", "profile", "email", "offline_access", "orders.read"],
  "token_endpoint_auth_methods_supported": ["client_secret_basic", "private_key_jwt", "none"],
  "code_challenge_methods_supported": ["S256"]
}
```

Đây là ví dụ minh họa cho một nhà cung cấp giả định. Một số trường trong metadata là bắt buộc, một số được khuyến nghị hoặc tùy chọn; không phải máy chủ nào cũng công bố cùng một tập giá trị. Bốn trường chính có ý nghĩa như sau:

| Trường metadata | Mô tả |
| --- | --- |
| `grant_types_supported` | Những loại grant mà token endpoint có thể xử lý. |
| `response_types_supported` | Những giá trị `response_type` mà authorization endpoint hỗ trợ. |
| `scopes_supported` | Những scope mà AS/OP khai báo hỗ trợ. |
| `token_endpoint_auth_methods_supported` | Những phương thức client authentication được hỗ trợ tại token endpoint. |

Client lấy metadata qua HTTPS từ issuer đã cấu hình và cần kiểm tra giá trị `issuer` khớp chính xác với issuer mà ứng dụng mong đợi. Không nên nhận một URL metadata tùy ý từ đầu vào người dùng rồi tin các endpoint hoặc khóa mà tài liệu đó công bố. Tài liệu discovery là dữ liệu cấu hình có ảnh hưởng trực tiếp đến nơi client gửi authorization request, token request và nơi lấy khóa xác minh.

## 2. Grant type: cách client nhận token

`grant_types_supported` cho biết AS hỗ trợ những loại grant nào tại token endpoint. Grant type mô tả căn cứ hoặc quy trình mà client dùng để yêu cầu token. Nó trả lời câu hỏi: **client đổi thông tin gì để nhận token?**

| Grant type | Mục đích | Trường hợp sử dụng thường gặp |
| --- | --- | --- |
| `authorization_code` | Đổi authorization code nhận được sau bước authorize thành token. | Ứng dụng web, SPA và ứng dụng native dùng Authorization Code; public client kết hợp PKCE. |
| `refresh_token` | Dùng refresh token hợp lệ để xin access token mới. | Duy trì phiên truy cập mà không yêu cầu người dùng đăng nhập lại mỗi lần access token hết hạn. |
| `client_credentials` | Client xác thực chính nó để nhận token đại diện cho chính ứng dụng/dịch vụ. | Giao tiếp service-to-service không đại diện cho người dùng cuối. |
| `urn:ietf:params:oauth:grant-type:device_code` | Hoàn tất luồng Device Authorization Grant bằng device code. | Thiết bị có giao diện nhập liệu hạn chế hoặc không có trình duyệt thuận tiện. |
| `urn:ietf:params:oauth:grant-type:token-exchange` | Đổi một token hiện có lấy token khác theo chính sách của AS. | Dịch vụ trung gian cần token có audience hoặc đặc tính phù hợp với dịch vụ tiếp theo. |

Không phải AS nào cũng hỗ trợ tất cả các grant trên. Client cần chọn loại grant được công bố và được cho phép trong cấu hình đăng ký của chính client đó. Việc metadata nói máy chủ hỗ trợ `client_credentials` không có nghĩa mọi client đều được phép sử dụng grant này.

### Grant type khác response type

Hai khái niệm này thường bị nhầm vì đều xuất hiện trong các luồng OAuth:

- `response_type` nằm trong authorization request gửi đến authorization endpoint. Nó cho biết loại phản hồi client mong đợi từ bước authorize.
- `grant_type` nằm trong token request gửi đến token endpoint. Nó cho biết client đang dùng cơ chế nào để yêu cầu token.

Ví dụ với Authorization Code Flow:

```http
GET /authorize?response_type=code&client_id=shop-web&redirect_uri=https%3A%2F%2Fshop.example.com%2Foauth%2Fcallback&scope=openid%20orders.read&state=s-123&code_challenge=...&code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

Sau khi người dùng hoàn tất bước authorize, client nhận authorization code. Ví dụ token request dưới đây giả định client là public client, nên gửi `client_id` và `code_verifier` mà không nhúng client secret. Confidential client phải xác thực theo phương thức đã đăng ký. Client đổi code tại token endpoint:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=...&redirect_uri=https%3A%2F%2Fshop.example.com%2Foauth%2Fcallback&client_id=shop-web&code_verifier=...
```

Ở đây `response_type=code` mô tả phản hồi tại authorization endpoint; `grant_type=authorization_code` mô tả yêu cầu đổi code tại token endpoint. Hai giá trị liên quan trong cùng một quy trình nhưng không thể thay thế nhau.

### Chọn grant theo loại client và mục đích

- Ứng dụng web có backend có thể dùng Authorization Code Flow và xác thực client tại token endpoint bằng phương thức phù hợp.
- SPA và ứng dụng native là public client, không thể giữ client secret lâu dài. Nên dùng Authorization Code + PKCE với `S256`; không nhúng secret vào mã frontend hoặc gói cài đặt mobile.
- Dịch vụ backend gọi API bằng danh tính của chính dịch vụ có thể dùng Client Credentials khi AS và API hỗ trợ mô hình này. Grant này không tạo phiên đăng nhập người dùng.
- Refresh Token Grant chỉ nên dùng khi client được cấp refresh token và có thể lưu giữ token an toàn. Với public client, cần áp dụng biện pháp bảo vệ phù hợp như refresh token rotation hoặc sender-constrained token theo khả năng của hệ thống.

Implicit Grant và Resource Owner Password Credentials Grant là các cơ chế cũ có rủi ro cao hơn trong nhiều tình huống. Với ứng dụng mới, nên ưu tiên Authorization Code + PKCE; không chọn một grant chỉ vì nó xuất hiện trong metadata hoặc vì nó từng được dùng trong hệ thống cũ. Metadata công bố khả năng, còn lựa chọn luồng phải theo hướng dẫn bảo mật hiện hành và yêu cầu của ứng dụng.

Nếu `grant_types_supported` bị lược khỏi metadata, các chuẩn metadata có quy định giá trị mặc định để duy trì tương thích; ví dụ OIDC Discovery định nghĩa mặc định `authorization_code` và `implicit`. Vì vậy, việc trường không xuất hiện không đồng nghĩa với một danh sách rỗng. Khi cần cấu hình rõ ràng, hãy xem xét tài liệu nhà cung cấp và hành vi thực tế thay vì tự diễn giải sự vắng mặt thành “không hỗ trợ grant nào”.

## 3. Response type: phản hồi từ authorization endpoint

`response_types_supported` liệt kê các giá trị `response_type` mà authorization endpoint hỗ trợ. Trong OIDC, trường này là bắt buộc trong OpenID Provider Metadata. Response type mô tả dữ liệu được trả về ở authorization response, không mô tả loại grant dùng tại token endpoint.

Các giá trị OIDC thường gặp gồm:

| `response_type` | Kết quả mong đợi ở authorization response | Ghi chú |
| --- | --- | --- |
| `code` | Authorization code | Authorization Code Flow; phù hợp với khuyến nghị hiện đại khi kết hợp PKCE. |
| `token` | Access token | Implicit flow; access token được trả qua front channel. |
| `id_token` | ID Token | Implicit flow; token được trả qua front channel. |
| `id_token token` | ID Token và access token | Implicit response; cần cân nhắc rủi ro lộ token qua front channel. |
| `code id_token` | Authorization code và ID Token | Hybrid Flow. |
| `code token` | Authorization code và access token | Hybrid Flow. |
| `code id_token token` | Code, ID Token và access token | Hybrid Flow. |

Các response type có chứa `token` hoặc trả ID Token trực tiếp qua front channel thuộc các mô hình implicit/hybrid cũ hơn. Không nên mặc định rằng chúng là lựa chọn tốt chỉ vì server công bố hỗ trợ. Với phần lớn ứng dụng web và native mới, `response_type=code` kết hợp PKCE là lựa chọn nên ưu tiên. Trong OIDC Authorization Code Flow, ID Token có thể được trả về trong token response sau khi client đổi code; vì thế không cần đưa ID Token qua front channel.

`response_type` cũng không phải `response_mode`. Response mode quy định cách authorization response được chuyển về, chẳng hạn query hoặc form_post; nếu nhà cung cấp công bố `response_modes_supported`, đó là một khả năng riêng. Client không nên suy ra response mode chỉ từ danh sách response type.

`response_types_supported` cho biết khả năng chung của OP. Một client vẫn có thể bị giới hạn theo cấu hình đăng ký, chính sách tenant, loại client hoặc yêu cầu bảo mật. Client chỉ nên gửi response type vừa được máy chủ hỗ trợ vừa được cho phép đối với client đó.

## 4. Scope: phạm vi quyền được yêu cầu

`scopes_supported` là danh sách scope mà AS/OP công bố hỗ trợ; OIDC Discovery khuyến nghị nhà cung cấp công bố trường này. Scope là các chuỗi phân tách bằng dấu cách trong tham số `scope` của authorization request hoặc token request, tùy grant và giao thức. Scope biểu thị nhóm quyền mà client muốn được cấp, chẳng hạn đọc hồ sơ hoặc xem đơn hàng.

Một số scope OIDC tiêu chuẩn:

| Scope | Ý nghĩa chính |
| --- | --- |
| `openid` | Bắt buộc để một yêu cầu được xem là yêu cầu xác thực OIDC. |
| `profile` | Yêu cầu các claim hồ sơ chuẩn, tùy thông tin OP cung cấp. |
| `email` | Yêu cầu các claim email như `email` và `email_verified`, nếu có và được phép. |
| `address` | Yêu cầu claim địa chỉ. |
| `phone` | Yêu cầu claim số điện thoại. |
| `offline_access` | Yêu cầu khả năng truy cập khi người dùng không hiện diện; OP có thể cấp refresh token theo chính sách và điều kiện consent. |

API cũng có thể định nghĩa scope riêng, ví dụ `orders.read`, `orders.write` hoặc `inventory.manage`. Các tên này là quy ước do hệ thống API và AS thống nhất, không phải scope OIDC tiêu chuẩn.

Ví dụ yêu cầu:

```text
scope=openid profile email orders.read
```

Yêu cầu trên xin xác thực OIDC, một số thông tin hồ sơ và quyền đọc đơn hàng. AS có thể cấp toàn bộ hoặc một tập con được chính sách cho phép. Client phải căn cứ vào scope thực tế được cấp trong token hoặc phản hồi liên quan, không giả định mọi scope đã yêu cầu đều được chấp thuận.

Scope không phải toàn bộ chính sách phân quyền. Ví dụ `orders.read` cho phép một nhóm thao tác đọc, nhưng resource server vẫn phải kiểm tra người dùng có quyền xem đúng đơn hàng, tenant hoặc bản ghi đó hay không. Scope rộng cũng không đồng nghĩa với việc bỏ qua kiểm tra quyền sở hữu tài nguyên.

Nếu `scopes_supported` không xuất hiện trong metadata, điều đó có thể chỉ có nghĩa OP không công bố danh sách scope. Không nên suy luận rằng chỉ có scope `openid` hoặc không có scope nào được hỗ trợ. Client cần tham khảo tài liệu nhà cung cấp hoặc cấu hình đăng ký đã được phê duyệt. Metadata cũng không cam kết mọi scope đều được cấp cho mọi client hay mọi người dùng.

## 5. Token endpoint authentication method: client xác thực với AS ra sao?

`token_endpoint_auth_methods_supported` liệt kê các phương thức mà client có thể dùng để xác thực tại token endpoint. Đây là bước xác thực **client**, thường áp dụng cho client bí mật hoặc client có khóa/chứng thư. Nó không phải phương thức xác thực người dùng cuối và cũng không phải cách resource server xác minh access token.

Các phương thức thường gặp:

| Phương thức | Cách hoạt động | Lưu ý |
| --- | --- | --- |
| `client_secret_basic` | Gửi `client_id` và `client_secret` qua HTTP Basic Authentication. | Phổ biến cho confidential client; luôn dùng TLS và bảo vệ secret. |
| `client_secret_post` | Gửi `client_id` và `client_secret` trong body của token request. | Có thể được hỗ trợ vì tương thích; tránh để body chứa secret lọt vào log và chỉ dùng khi cần theo cấu hình nhà cung cấp. |
| `client_secret_jwt` | Client tạo JWT assertion và ký bằng shared secret; AS xác minh chữ ký. | Cần quản lý secret, thời hạn assertion và chống phát lại. |
| `private_key_jwt` | Client ký JWT assertion bằng private key; AS xác minh bằng public key đã đăng ký hoặc được công bố phù hợp. | Tránh chia sẻ secret đối xứng; cần quản lý khóa, `kid`, thời hạn và luân chuyển khóa. |
| `tls_client_auth` | Client xác thực bằng chứng thư TLS do CA tin cậy cấp trong mutual TLS. | Phù hợp với môi trường có quản lý chứng thư và hạ tầng PKI. |
| `self_signed_tls_client_auth` | Client dùng chứng thư TLS tự ký đã được đăng ký để xác thực. | AS phải ràng buộc chứng thư với đúng client và quản lý thay đổi chứng thư. |
| `none` | Không dùng client secret hoặc phương thức xác thực client tại token endpoint. | Dành cho public client; cần PKCE và các kiểm soát phù hợp khác. |

Một public client như SPA hoặc mobile app không thể giữ một secret chung trong mã nguồn hoặc gói cài đặt. Gắn `client_secret_basic` vào frontend không biến client thành confidential client; secret có thể bị trích xuất. Các client này thường đăng ký phương thức `none` và dùng Authorization Code + PKCE. Ngược lại, backend có thể giữ secret trong kho bí mật hoặc dùng private key/chứng thư nếu nhà cung cấp hỗ trợ.

Nếu `token_endpoint_auth_methods_supported` không xuất hiện, OIDC Discovery quy định mặc định là `client_secret_basic`. Tuy vậy, client cần kiểm tra phương thức đã đăng ký cho chính mình và hướng dẫn của nhà cung cấp. Không tự chuyển sang phương thức khác khi xác thực thất bại; thay đổi auth method cần được cấu hình và đăng ký nhất quán ở cả hai phía.

### Phân biệt ba lớp bảo mật

- **Client authentication tại token endpoint:** chứng minh ứng dụng/dịch vụ đang gọi token endpoint là client nào, ví dụ bằng secret, private key hoặc chứng thư.
- **User authentication tại OP:** xác minh người dùng, ví dụ qua mật khẩu, passkey hoặc yếu tố xác thực khác. Đây là quy trình đăng nhập của OP.
- **Access token validation tại resource server:** kiểm tra token được phát hành bởi issuer tin cậy, dành cho API và còn hiệu lực; sau đó áp dụng scope và chính sách trên tài nguyên.

Ba lớp này có thể cùng xuất hiện trong một luồng nhưng trả lời ba câu hỏi khác nhau. `token_endpoint_auth_methods_supported` chỉ mô tả lớp thứ nhất.

## 6. Metadata máy chủ, cấu hình client và yêu cầu runtime

Để tránh nhầm lẫn, cần tách ba thời điểm:

| Thời điểm | Ví dụ trường | Ý nghĩa |
| --- | --- | --- |
| AS/OP công bố metadata | `grant_types_supported`, `response_types_supported`, `scopes_supported`, `token_endpoint_auth_methods_supported` | Khả năng mà máy chủ tuyên bố hỗ trợ. |
| Client đăng ký với AS | `grant_types`, `response_types`, `scope`, `token_endpoint_auth_method`, `redirect_uris` | Phạm vi cấu hình được chấp nhận cho một client cụ thể. |
| Client gửi yêu cầu runtime | `grant_type`, `response_type`, `scope`, `redirect_uri`, `code_challenge` | Luồng và quyền mà client đang yêu cầu trong một giao dịch cụ thể. |

Ví dụ, metadata có thể công bố `client_credentials`, nhưng client `shop-mobile` chỉ được đăng ký `authorization_code` và `refresh_token`. Client mobile không được tự ý dùng Client Credentials chỉ vì thấy grant đó trong metadata. Tương tự, máy chủ có thể hỗ trợ `private_key_jwt`, nhưng client chỉ được dùng nếu phương thức này đã được cấu hình và khóa tương ứng đã được đăng ký.

## 7. Quy trình đọc metadata và chọn cấu hình

Một quy trình kiểm tra thực tế có thể thực hiện theo thứ tự sau:

1. **Xác định issuer tin cậy:** lấy issuer từ cấu hình ứng dụng hoặc nguồn quản trị đã được phê duyệt. Truy cập metadata qua HTTPS và xác nhận trường `issuer` trùng khớp chính xác.
2. **Đọc endpoint cần thiết:** xác định `authorization_endpoint`, `token_endpoint` và `jwks_uri`; dùng đúng endpoint do issuer công bố thay vì tự ghép URL.
3. **Kiểm tra grant và response:** chọn `authorization_code` cùng `response_type=code` cho luồng Authorization Code; xác nhận cả hai được hỗ trợ và client được phép dùng.
4. **Kiểm tra scope:** chỉ yêu cầu scope cần thiết cho tính năng. Với OIDC, thêm `openid`; xác nhận scope API và `offline_access` theo chính sách cấp quyền.
5. **Chọn auth method:** public client thường dùng `none` kết hợp PKCE; confidential client chọn một phương thức được công bố và đã đăng ký, đồng thời bảo vệ secret hoặc khóa.
6. **Kiểm tra PKCE:** nếu máy chủ công bố `code_challenge_methods_supported`, ưu tiên `S256`; không dùng `plain` khi có thể dùng `S256`.
7. **Kiểm thử theo client thực tế:** xác minh yêu cầu hợp lệ được chấp nhận, yêu cầu dùng grant/response/scope/auth method không được phép bị từ chối, và token được phát hành đúng audience cùng quyền mong muốn.

Metadata có thể thay đổi khi nhà cung cấp bật/tắt tính năng, thay endpoint hoặc luân chuyển khóa. Ứng dụng nên có quy trình cập nhật và kiểm tra metadata phù hợp, xử lý cache theo chính sách và không tiếp tục tin một cấu hình cũ sau khi issuer hoặc nguồn tin cậy đã thay đổi ngoài dự kiến.

## 8. Những nhầm lẫn thường gặp

- **Coi grant type và response type là một:** `response_type=code` xuất hiện ở authorization endpoint; `grant_type=authorization_code` xuất hiện ở token endpoint.
- **Cho rằng metadata hỗ trợ đồng nghĩa client nào cũng được dùng:** khả năng máy chủ còn bị giới hạn bởi đăng ký client, tenant, consent và chính sách.
- **Cho rằng scope yêu cầu chắc chắn được cấp:** AS có thể cấp ít hơn hoặc từ chối; client phải kiểm tra quyền thực tế.
- **Dùng ID Token hoặc access token thay cho client authentication:** token được phát hành và client credential phục vụ các mục đích khác nhau.
- **Nhúng client secret vào SPA/mobile:** secret trong ứng dụng phân phối cho người dùng không thể được giữ bí mật. Dùng public client với PKCE.
- **Chọn implicit chỉ vì metadata liệt kê:** hỗ trợ kỹ thuật không đồng nghĩa với khuyến nghị bảo mật. Ưu tiên Authorization Code + PKCE cho ứng dụng mới.
- **Hiểu `none` là bỏ qua mọi bảo vệ:** `none` chỉ nói không có phương thức client authentication tại token endpoint; client vẫn phải dùng luồng phù hợp, PKCE và kiểm tra state/nonce khi áp dụng.
- **Hiểu thiếu một trường là không hỗ trợ:** một số trường metadata có giá trị mặc định theo chuẩn hoặc chỉ được khuyến nghị công bố. Cần đọc quy tắc của metadata trước khi kết luận.

## 9. Tự kiểm tra một cấu hình

Với metadata ví dụ ở đầu bài, giả sử ứng dụng mobile `shop-mobile` cần đăng nhập người dùng và đọc đơn hàng. Hãy kiểm tra:

1. Có thể chọn `response_type=code` và `grant_type=authorization_code` hay không?
2. Scope nào cần có để đăng nhập OIDC và đọc đơn hàng?
3. Vì sao ứng dụng mobile không nên dùng `client_secret_basic` với một secret nhúng trong gói cài đặt?
4. Nếu client chỉ được đăng ký `authorization_code` và `refresh_token`, nó có thể gọi `client_credentials` chỉ vì metadata máy chủ liệt kê grant đó không?
5. Nếu metadata không có `scopes_supported`, cần làm gì trước khi kết luận `orders.read` không được hỗ trợ?

Một cấu hình hợp lý cho tình huống này là Authorization Code + PKCE với `response_type=code`, scope tối thiểu như `openid orders.read`, và phương thức client authentication `none` nếu OP cho phép public client. AS vẫn phải xác minh client, redirect URI, PKCE và consent theo chính sách; resource server tiếp tục xác minh access token và quyền truy cập từng đơn hàng.
