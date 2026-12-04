# Invalid_client và lỗi phương thức xác thực client

Khi client gọi token endpoint của OAuth 2.0, authorization server cần xác định client nào đang gửi yêu cầu và kiểm tra client có chứng minh được danh tính theo phương thức đã đăng ký hay không. Nếu thông tin xác thực không hợp lệ, phương thức gửi không khớp cấu hình hoặc client không thể được nhận diện, server có thể trả lỗi `invalid_client`.

Lỗi này thường xuất hiện sau khi cấu hình client, xoay secret, chuyển môi trường hoặc thay đổi chứng thư. Tuy nhiên, `invalid_client` không nhất thiết có nghĩa mật khẩu client sai: nguyên nhân có thể nằm ở client ID, phương thức xác thực, cách mã hóa HTTP Basic, header bị proxy loại bỏ, JWT assertion hoặc TLS certificate. Bài học này trình bày cách hiểu lỗi và chẩn đoán theo từng phương thức xác thực, đồng thời phân biệt `invalid_client` với các lỗi OAuth gần giống.

## 1. Client authentication là gì?

Client authentication là bước client chứng minh danh tính của chính ứng dụng hoặc workload với authorization server. Nó thường diễn ra tại token endpoint khi client đổi authorization code, dùng refresh token hoặc thực hiện grant cần xác thực client.

Client authentication khác với xác thực người dùng. Người dùng có thể đăng nhập thành công tại trang của OpenID Provider nhưng client vẫn có thể bị từ chối tại token endpoint vì secret sai hoặc chứng thư không hợp lệ. Ngược lại, client xác thực thành công không có nghĩa người dùng đã đăng nhập hay client được phép truy cập mọi API.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Client authentication | Ứng dụng nào đang gửi yêu cầu? | `orders-backend` chứng minh danh tính bằng secret hoặc private key |
| User authentication | Người dùng là ai? | Người dùng đăng nhập qua OpenID Provider |
| Client authorization | Client được phép dùng grant hoặc tài nguyên nào? | Client được phép dùng Authorization Code nhưng không được dùng Client Credentials |
| Resource authorization | Principal có quyền thực hiện thao tác API không? | Token có scope `orders:read` và người dùng được đọc đơn hàng đó |

Không dùng client secret để thay thế mật khẩu người dùng. Không dùng access token của người dùng làm client credential, trừ khi một profile cụ thể định nghĩa rõ một cơ chế khác.

## 2. `invalid_client` có nghĩa gì?

`invalid_client` là mã lỗi OAuth 2.0 dùng khi client authentication thất bại. Authorization server không thể xác thực client bằng thông tin hoặc phương thức được cung cấp. Tùy cấu hình và chính sách, các tình huống có thể dẫn đến lỗi gồm:

- `client_id` không tồn tại, sai môi trường hoặc không được gửi đúng cách.
- Client gửi secret sai, secret đã hết hạn, bị thu hồi hoặc thuộc client khác.
- Client sử dụng phương thức xác thực khác với phương thức đã đăng ký.
- Thông tin Basic Authentication bị mã hóa sai hoặc header `Authorization` bị mất trên đường truyền.
- JWT client assertion sai chữ ký, sai audience, hết hạn hoặc dùng `kid` không được đăng ký.
- TLS client certificate không hợp lệ, không được tin cậy hoặc không ánh xạ đến client đã đăng ký.
- Client bị vô hiệu hóa hoặc bị khóa theo chính sách của authorization server.

Thông báo lỗi thường không tiết lộ chi tiết credential sai để tránh tạo oracle cho kẻ dò đoán. Vì vậy, client có thể chỉ nhận `invalid_client` dù nguyên nhân thực tế nằm ở cấu hình registration hoặc hạ tầng mạng.

Ví dụ response OAuth:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
WWW-Authenticate: Basic realm="token"

{
  "error": "invalid_client",
  "error_description": "Client authentication failed"
}
```

Nếu client đã cố xác thực bằng HTTP Authorization request header, RFC 6749 yêu cầu authorization server trả HTTP 401 và có `WWW-Authenticate` phù hợp khi xác thực thất bại. Với phương thức khác, status code có thể khác theo giao thức và cách triển khai. Không dựa riêng vào HTTP status để suy đoán credential nào sai; hãy đọc mã lỗi OAuth và đối chiếu cấu hình an toàn ở hai phía.

## 3. Phân biệt các phương thức xác thực client

Phương thức xác thực được cấu hình khi đăng ký client. Authorization server và client phải thống nhất phương thức; gửi credential đúng nhưng theo một phương thức khác vẫn có thể bị từ chối.

| Phương thức | Cách client chứng minh danh tính | Trường hợp thường dùng | Điểm cần kiểm tra |
|---|---|---|---|
| `client_secret_basic` | Client ID và secret trong HTTP Basic Authorization header | Confidential web client hoặc workload có secret | Header có đến token endpoint không; encoding và secret có đúng không |
| `client_secret_post` | Client ID và secret trong form body | Một số hệ thống cũ hoặc client không dùng được Basic | Body có đúng form encoding không; server có cho phép method này không |
| `private_key_jwt` | JWT assertion được ký bằng private key đã đăng ký | Workload hoặc confidential client có quản lý khóa | Chữ ký, `kid`, `iss`, `sub`, `aud`, `exp`, `jti` và thuật toán |
| `tls_client_auth` | Chứng thư client được CA tin cậy ký và xác minh qua mTLS | Service-to-service có hạ tầng PKI | TLS handshake, chain, thời hạn, trust anchor và ánh xạ certificate-to-client |
| `self_signed_tls_client_auth` | Chứng thư tự ký đã đăng ký cho client được trình bày qua mTLS | Workload quản lý khóa/chứng thư riêng | Thumbprint hoặc chứng thư có khớp registration không |
| `none` | Không có client authentication tại token endpoint | Public client như SPA hoặc native app | Không gửi secret giả; dùng PKCE và các kiểm soát dành cho public client |

Không phải authorization server nào cũng hỗ trợ tất cả phương thức. Hãy kiểm tra metadata hoặc tài liệu cấu hình của nhà cung cấp và giá trị `token_endpoint_auth_method` trong registration. Không tự chuyển phương thức chỉ vì một phương thức khác có vẻ dễ dùng hơn.

## 4. `client_secret_basic`

Với `client_secret_basic`, client gửi thông tin xác thực trong HTTP Basic Authorization header. Về khái niệm, header mang cặp username/password là client ID và client secret:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_ENCODED_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read
```

Theo RFC 6749, client ID và client secret được mã hóa theo quy tắc `application/x-www-form-urlencoded` trước khi tạo chuỗi username/password cho HTTP Basic rồi Base64 encode. Không đơn giản nối hai giá trị thô nếu chúng chứa ký tự đặc biệt. Dấu `:` phân cách username và password trong Basic cũng cần được xử lý theo quy tắc encoding.

Các nguyên nhân thường gặp:

- Client ID hoặc secret được lấy từ nhầm môi trường (development thay vì production).
- Secret mới đã được tạo nhưng ứng dụng vẫn dùng secret cũ.
- Secret có ký tự đặc biệt nhưng bị encode hoặc decode hai lần.
- Secret có newline, khoảng trắng đầu/cuối hoặc bị cắt khi đưa vào biến môi trường/secret store.
- Proxy hoặc gateway xóa, ghi đè hay không chuyển tiếp header `Authorization`.
- Ứng dụng gửi đồng thời Basic header và credential trong body, khiến server từ chối vì có nhiều phương thức xác thực.
- Client gửi Basic header đến nhầm token endpoint hoặc nhầm issuer.

Không log header Basic để debug. Base64 không phải mã hóa bảo mật; bất kỳ ai có header đều có thể giải mã cặp client ID/secret. Chỉ kiểm tra sự hiện diện và tuyến chuyển tiếp header bằng công cụ được kiểm soát, không in giá trị credential ra console hoặc ticket.

## 5. `client_secret_post`

Với `client_secret_post`, client gửi `client_id` và `client_secret` trong body form của token request:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=orders-backend&
client_secret=REDACTED_SECRET&
scope=orders.read
```

Phương thức này chỉ nên dùng khi authorization server đã đăng ký và cho phép. RFC 6749 khuyến nghị không dùng client credentials trong request body nếu có thể sử dụng HTTP Basic, vì body dễ bị thu thập bởi middleware ghi request, debug log hoặc hệ thống giám sát.

Nếu `client_secret_post` bị từ chối, kiểm tra:

- Registration có khai báo đúng `client_secret_post` không.
- Content-Type có phải `application/x-www-form-urlencoded` không.
- `client_id` và `client_secret` có xuất hiện đúng một lần và được form-encode đúng không.
- Gateway, WAF hoặc middleware có thay đổi body, loại bỏ trường hoặc giới hạn kích thước không.
- Ứng dụng có vô tình gửi thêm Basic header cùng lúc không.

Không chuyển sang `client_secret_post` để né lỗi Basic nếu authorization server chưa cho phép. Không gửi secret trong query string; URL có thể xuất hiện trong lịch sử, proxy log và telemetry.

## 6. `private_key_jwt`

Với `private_key_jwt`, client tạo một JWT client assertion và ký bằng private key tương ứng với public key đã đăng ký tại authorization server. Client gửi assertion đến token endpoint cùng loại assertion đã khai báo.

Ví dụ các trường request:

```text
client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
client_assertion=<SIGNED_CLIENT_ASSERTION_JWT>
```

JWT assertion thường có các claim:

| Claim | Ý nghĩa | Điều cần kiểm tra |
|---|---|---|
| `iss` | Client phát hành assertion | Thường phải bằng `client_id` đã đăng ký |
| `sub` | Client được xác thực | Thường phải bằng `client_id` |
| `aud` | Authorization server nhận assertion | Phải khớp audience được server quy định, thường là token endpoint hoặc issuer identifier theo cấu hình |
| `exp` | Thời điểm assertion hết hạn | Phải còn hiệu lực; cửa sổ sống nên ngắn |
| `iat` | Thời điểm assertion được tạo | Kiểm tra lệch đồng hồ và chính sách thời gian |
| `jti` | ID duy nhất của assertion | Nên duy nhất để chống phát lại; server có thể lưu dấu đã dùng |

Header JWT thường có `kid` để chọn khóa đã đăng ký. Thuật toán ký phải thuộc allowlist và khớp loại khóa. Authorization server xác minh chữ ký bằng public key tin cậy; không tải khóa từ URL tùy ý do JWT header chỉ định.

Các nguyên nhân thường gặp của `invalid_client` với `private_key_jwt`:

- Private key không khớp public key đã đăng ký hoặc key rotation chưa đồng bộ.
- `kid` sai, không có trong JWKS của client hoặc trỏ đến khóa cũ đã gỡ.
- Thuật toán không được server chấp nhận hoặc không tương thích với loại khóa.
- `aud` không khớp giá trị server yêu cầu; dùng nhầm issuer URL và token endpoint URL.
- `iss` hoặc `sub` không bằng client ID theo profile đăng ký.
- Assertion đã hết hạn, `iat` nằm ngoài cửa sổ cho phép hoặc đồng hồ client lệch.
- `jti` bị tái sử dụng và server phát hiện replay.
- Assertion được ký bằng khóa của môi trường khác hoặc credential đã bị thu hồi.

Không giải quyết lỗi bằng cách kéo dài `exp` quá mức hoặc tắt kiểm tra audience. Hãy xác minh giá trị kỳ vọng trong registration/metadata, đồng bộ đồng hồ và triển khai rotation có giai đoạn chuyển tiếp.

## 7. mTLS client authentication

Với `tls_client_auth`, client trình bày chứng thư X.509 trong TLS handshake. Authorization server xác minh chuỗi chứng thư theo trust anchor đã cấu hình, kiểm tra thời hạn và chính sách sử dụng, sau đó ánh xạ chứng thư với client registration.

Với `self_signed_tls_client_auth`, client có thể dùng chứng thư tự ký đã đăng ký. Server phải kiểm tra chứng thư được trình bày khớp chính xác với thông tin đã đăng ký, chẳng hạn thumbprint, thay vì tin mọi chứng thư tự ký.

Các nguyên nhân thường gặp:

- Client không gửi certificate vì TLS client authentication chưa được bật ở HTTP client.
- Certificate hết hạn, chưa có hiệu lực hoặc chain thiếu intermediate certificate.
- Certificate không được CA/trust store của authorization server tin cậy.
- Certificate được cấp cho client khác hoặc không khớp registration.
- Load balancer kết thúc TLS trước authorization server nhưng không chuyển tiếp danh tính chứng thư theo một cơ chế tin cậy.
- Certificate mới đã được cài trên workload nhưng registration hoặc gateway vẫn chỉ tin certificate cũ.
- Private key không khớp certificate hoặc workload không thể truy cập khóa.

Nếu TLS kết thúc tại reverse proxy, phải xác định rõ thành phần nào xác minh client certificate và cách chuyển metadata đã xác thực đến authorization server. Không tin một header certificate do client tự gửi. Proxy phải xóa header cùng tên từ request bên ngoài, tạo metadata mới sau khi xác minh và bảo vệ kênh đến backend.

Client authentication bằng mTLS và certificate-bound access token là hai chức năng khác nhau. Xác thực client tại token endpoint không tự động có nghĩa access token được ràng buộc với certificate. Nếu hệ thống yêu cầu sender-constrained token, hợp đồng phải cấu hình và xác minh thêm certificate binding theo RFC 8705.

## 8. Public client và phương thức `none`

SPA chạy trong trình duyệt và ứng dụng native thường là public client vì không thể giữ client secret dùng chung an toàn. Với các client này, authorization server có thể đăng ký `token_endpoint_auth_method=none` để thể hiện rằng client không thực hiện client authentication bằng secret hoặc private key tại token endpoint.

`none` không có nghĩa là token endpoint bỏ qua mọi kiểm soát. Với Authorization Code Flow, public client cần dùng PKCE, redirect URI chính xác, state và các kiểm tra OIDC cần thiết. Authorization server vẫn kiểm tra authorization code, client ID, redirect URI, code verifier, thời hạn và trạng thái code.

Không nhúng client secret vào JavaScript, ứng dụng mobile hoặc file cấu hình được phân phối đến người dùng. Một secret có trong gói cài đặt có thể bị trích xuất và không còn là bí mật. Nếu public client gửi secret giả do copy cấu hình từ confidential client, server có thể trả `invalid_client` vì phương thức xác thực không khớp.

## 9. Không trộn nhiều phương thức xác thực trong một request

OAuth 2.0 quy định client không được sử dụng nhiều phương thức xác thực trong cùng một request. Ví dụ, không gửi đồng thời:

- `Authorization: Basic ...` và `client_secret` trong body;
- `private_key_jwt` cùng `client_secret_basic`;
- mTLS client authentication cùng một phương thức client authentication khác nếu server xem đó là hai phương thức trong cùng request.

Một số nền tảng có thể dùng nhiều lớp bảo vệ kết nối, nhưng cần phân biệt lớp TLS transport với phương thức OAuth client authentication đã đăng ký. Hợp đồng của authorization server phải chỉ rõ cấu hình được hỗ trợ. Khi chẩn đoán, hãy kiểm tra request thực tế để bảo đảm chỉ có một phương thức xác thực client đúng với registration.

## 10. Quy trình chẩn đoán `invalid_client`

Thực hiện kiểm tra theo thứ tự để khoanh vùng lỗi mà không làm lộ credential:

### Bước 1: Xác nhận đúng issuer và môi trường

- Kiểm tra token endpoint lấy từ issuer metadata hoặc cấu hình tin cậy.
- Đối chiếu môi trường development, staging và production.
- Xác nhận client ID thuộc đúng issuer và đúng môi trường.
- Kiểm tra DNS, hostname TLS và proxy route có chuyển đến đúng authorization server.

### Bước 2: Đối chiếu client registration

- Xác nhận client đang active và không bị disable/locked.
- Đọc `token_endpoint_auth_method` đã đăng ký.
- Kiểm tra grant type đang dùng được cho phép.
- Xác nhận client type là public hay confidential.
- Đối chiếu certificate/public key/JWKS và các credential version đang được server tin cậy.

### Bước 3: Xác minh phương thức request

- `client_secret_basic`: kiểm tra header Basic được tạo đúng, form-encoding đúng và được chuyển tiếp.
- `client_secret_post`: kiểm tra Content-Type, form field, encoding và việc không gửi thêm phương thức khác.
- `private_key_jwt`: kiểm tra assertion type, chữ ký, `kid`, `iss`, `sub`, `aud`, `exp`, `iat`, `jti`.
- `tls_client_auth`: kiểm tra TLS handshake, certificate chain, thời hạn, trust và mapping đến client.
- `none`: xác nhận client là public client và không gửi secret; kiểm tra PKCE trong luồng Authorization Code.

### Bước 4: Kiểm tra đường truyền

- Xác minh proxy không loại bỏ `Authorization` header hoặc làm thay đổi request body.
- Kiểm tra WAF/API gateway có chặn header, certificate hoặc content type không.
- Nếu TLS termination xảy ra ở proxy, kiểm tra cơ chế chuyển tiếp certificate identity.
- So sánh request ở client và server bằng metadata đã redact, không lưu credential thô.

### Bước 5: Kiểm tra thời gian và vòng đời credential

- Xác nhận secret, certificate và key còn hiệu lực.
- Đồng bộ đồng hồ giữa client, proxy và authorization server.
- Kiểm tra credential mới đã được triển khai đến tất cả instance chưa.
- Xác nhận không có instance cũ tiếp tục dùng secret/certificate đã bị thu hồi.

### Bước 6: Kiểm thử bằng môi trường an toàn

- Dùng staging client và credential thử nghiệm.
- Tái hiện request với đúng một phương thức authentication.
- Thay đổi từng yếu tố một để xác định điểm sai.
- Dùng correlation ID để nhờ nhóm vận hành tra cứu server-side event.
- Sau khi sửa, xác minh cả luồng thành công và việc credential cũ bị từ chối theo chính sách.

## 11. Bảng triệu chứng và hướng kiểm tra

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra đầu tiên |
|---|---|---|
| Chỉ production trả `invalid_client` | Sai client ID/secret hoặc registration khác môi trường | So sánh alias, method và version credential; không copy secret ra ticket |
| Hoạt động sau deploy rồi thất bại | Rotation hoặc instance cũ còn dùng secret cũ | Kiểm tra rollout, secret version và thời điểm revoke |
| Basic hoạt động trực tiếp nhưng lỗi qua gateway | Header `Authorization` bị strip/overwrite | Kiểm tra proxy policy và upstream header forwarding |
| `client_secret_post` trả lỗi | Server không đăng ký method hoặc body encoding sai | Kiểm tra registration, Content-Type và form parser |
| `private_key_jwt` lỗi sau rotation | `kid` hoặc public key chưa đồng bộ | Kiểm tra JWKS/registration, `kid`, signature và overlap |
| Lỗi xuất hiện ngẫu nhiên theo instance | Secret/certificate khác nhau giữa instance hoặc clock skew | Kiểm tra cấu hình từng instance và đồng bộ thời gian |
| mTLS thành công ở môi trường này nhưng không ở môi trường khác | Trust store, chain hoặc TLS termination khác nhau | Kiểm tra certificate chain, CA và proxy topology |
| Public SPA nhận `invalid_client` | Đang gửi secret hoặc registration không phải `none` | Xác nhận public client registration và PKCE; bỏ secret nhúng |

## 12. Phân biệt `invalid_client` với các lỗi OAuth khác

Không phải mọi lỗi tại token endpoint đều là lỗi xác thực client. Xác định đúng mã lỗi giúp tránh thay secret khi vấn đề thật sự nằm ở authorization code, grant hoặc scope.

| Mã lỗi | Ý nghĩa | Hướng xử lý |
|---|---|---|
| `invalid_client` | Client authentication thất bại hoặc client không được nhận diện theo phương thức cung cấp | Kiểm tra client ID, method, secret/key/certificate và registration |
| `unauthorized_client` | Client đã được xác thực nhưng không được phép dùng grant type hoặc phương thức yêu cầu | Kiểm tra grant type được bật và policy client |
| `invalid_grant` | Authorization grant hoặc refresh token không hợp lệ, hết hạn, bị thu hồi hoặc không khớp client/redirect/PKCE | Kiểm tra code, redirect URI, verifier, refresh rotation và thời hạn |
| `invalid_request` | Request thiếu tham số, trùng tham số hoặc sai định dạng | Kiểm tra form body, Content-Type và cấu trúc request |
| `invalid_scope` | Scope yêu cầu không hợp lệ hoặc vượt chính sách | Đối chiếu danh sách scope được cấp cho client/resource |
| `unsupported_grant_type` | Authorization server không hỗ trợ grant type gửi đến | Kiểm tra endpoint và cấu hình grant |
| `invalid_token` | Resource server không chấp nhận access token | Kiểm tra chữ ký/active, issuer, audience, thời hạn và sender binding |

Ví dụ: client xác thực thành công nhưng gửi `grant_type` chưa được bật có thể nhận `unauthorized_client`. Client xác thực thành công nhưng gửi authorization code đã dùng có thể nhận `invalid_grant`. Thay secret trong hai trường hợp này sẽ không giải quyết nguyên nhân.

## 13. Xoay và khôi phục client credential

Khi secret, private key hoặc certificate hết hạn hay bị lộ, cần thực hiện rotation có kiểm soát:

1. Xác định client, môi trường, credential version và workload đang sử dụng.
2. Tạo credential mới bằng quy trình quản lý secret/key/certificate được phê duyệt.
3. Cập nhật authorization server registration hoặc trust configuration.
4. Triển khai credential mới đến workload qua secret manager hoặc hệ thống phân phối khóa an toàn.
5. Kiểm thử một instance và xác nhận authentication thành công.
6. Triển khai đến toàn bộ instance, theo dõi lỗi và xác nhận không còn workload dùng credential cũ.
7. Thu hồi credential cũ theo thời điểm đã thống nhất; nếu có dấu hiệu compromise, ưu tiên containment và thu hồi khẩn cấp.
8. Rà soát log/audit để xác định có sử dụng trái phép hay không.

Không gửi secret qua email, chat, issue tracker hoặc biến môi trường hiển thị trong log. Không hard-code secret trong mã nguồn hay image container. Với `private_key_jwt` và mTLS, ưu tiên bảo vệ private key bằng HSM hoặc cơ chế lưu khóa an toàn phù hợp với nền tảng.

Trong thời gian chuyển tiếp, nếu server hỗ trợ nhiều credential đang hoạt động, hãy quy định rõ thời gian overlap và ngày loại bỏ credential cũ. Không duy trì secret cũ vô thời hạn chỉ để tránh cập nhật một workload chưa được quản lý.

## 14. Logging và quan sát an toàn khi chẩn đoán

Chẩn đoán `invalid_client` cần đủ dữ liệu để xác định phương thức và vị trí lỗi, nhưng tuyệt đối không cần ghi credential nguyên văn.

Thông tin có thể ghi:

- client alias hoặc client ID nếu chính sách cho phép;
- issuer/environment alias;
- phương thức xác thực dự kiến, ví dụ `client_secret_basic` hoặc `private_key_jwt`;
- grant type, endpoint alias, HTTP status và OAuth error code;
- correlation ID, timestamp, instance ID và thời gian xử lý;
- nhóm nguyên nhân chuẩn hóa như `method_mismatch`, `assertion_expired`, `certificate_untrusted`.

Không ghi:

- client secret hoặc header Basic;
- `client_assertion` JWT nguyên vẹn;
- private key, certificate private material hoặc secret manager payload;
- access token, refresh token, authorization code, cookie hoặc toàn bộ request body;
- URL chứa credential hoặc dữ liệu tài khoản không cần thiết.

Với mTLS, có thể ghi thumbprint hoặc certificate serial theo chính sách nếu thực sự cần đối soát, nhưng cần xem chúng là metadata có thể liên kết và giới hạn retention/access. Không ghi private key. Với `private_key_jwt`, ghi `kid` và assertion validation category có thể hữu ích; không ghi assertion đầy đủ.

## 15. Checklist xử lý `invalid_client`

- [ ] Đã xác nhận đúng issuer, token endpoint và môi trường.
- [ ] `client_id` thuộc đúng registration và client còn active.
- [ ] `token_endpoint_auth_method` của registration khớp phương thức request thực tế.
- [ ] Request chỉ dùng một phương thức client authentication.
- [ ] Với Basic, header được tạo đúng encoding và không bị proxy loại bỏ.
- [ ] Với `client_secret_post`, body dùng đúng form encoding và server cho phép method.
- [ ] Với `private_key_jwt`, kiểm tra `client_assertion_type`, chữ ký, `kid`, `iss`, `sub`, `aud`, `exp`, `iat` và `jti`.
- [ ] Với mTLS, certificate chain, thời hạn, trust, private key và mapping đến client đều hợp lệ.
- [ ] Với public client `none`, không gửi secret và luồng Authorization Code dùng PKCE.
- [ ] Secret/key/certificate đã được triển khai đồng nhất đến mọi instance và đồng hồ được đồng bộ.
- [ ] Proxy, gateway và WAF không làm mất header, body hoặc certificate identity.
- [ ] Đã phân biệt `invalid_client` với `unauthorized_client`, `invalid_grant`, `invalid_request` và `invalid_scope`.
- [ ] Chẩn đoán dùng correlation ID và log đã redact; không ghi credential thô.
- [ ] Có kế hoạch rotation, thu hồi và kiểm tra sau khi thay credential.

`invalid_client` là tín hiệu cho biết authorization server không xác thực được client theo cấu hình hiện tại. Cách xử lý hiệu quả là đối chiếu registration với phương thức request, lần lượt kiểm tra credential, encoding, assertion, certificate và đường truyền, đồng thời giữ bí mật mọi giá trị xác thực trong quá trình chẩn đoán.
