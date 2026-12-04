# Client secret basic và client secret post

## Mục tiêu bài học

Sau bài học, người học có thể phân biệt hai phương thức xác thực client bằng shared secret trong OAuth 2.0: `client_secret_basic` và `client_secret_post`; biết cách gửi thông tin xác thực đúng định dạng tại token endpoint; hiểu yêu cầu bảo mật của từng phương thức; lựa chọn phương thức phù hợp với confidential client; và xử lý an toàn việc lưu trữ, luân chuyển, thu hồi client secret.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## Client authentication trong OAuth 2.0

OAuth 2.0 phân biệt client với resource owner. Client là ứng dụng yêu cầu quyền truy cập tài nguyên; authorization server cấp token sau khi kiểm tra grant, client và các điều kiện liên quan. Với **confidential client**, authorization server có thể yêu cầu client tự xác thực tại token endpoint bằng thông tin xác thực riêng.

Một phương thức phổ biến là client authentication bằng shared secret. Authorization server cấp `client_id` để nhận diện client và `client_secret` làm credential bí mật. Client phải giữ secret ở nơi mà người dùng cuối hoặc ứng dụng không tin cậy không thể đọc được.

Hai cách truyền secret được OAuth 2.0 định nghĩa:

- `client_secret_basic`: gửi `client_id` và `client_secret` trong HTTP Basic Authorization header.
- `client_secret_post`: gửi `client_id` và `client_secret` trong phần thân request dạng `application/x-www-form-urlencoded`.

Cả hai phương thức đều dùng cùng một loại credential; điểm khác nhau chính là vị trí và cách mã hóa thông tin xác thực trong HTTP request. Đây là phương thức xác thực client tại authorization server, không phải cách xác thực người dùng và không phải access token.

## Confidential client và public client

Trước khi chọn phương thức, cần xác định client có thực sự giữ bí mật được hay không.

| Loại client | Đặc điểm | Có thể giữ `client_secret` an toàn? |
|---|---|---|
| Confidential client | Có môi trường thực thi được kiểm soát, ví dụ backend web, dịch vụ server-to-server hoặc workload có kho bí mật được bảo vệ. | Có thể, nếu lưu trữ và vận hành đúng cách. |
| Public client | Mã chạy trên thiết bị hoặc môi trường người dùng kiểm soát, ví dụ ứng dụng native mobile, desktop hoặc SPA thuần trình duyệt. | Không thể bảo vệ shared secret lâu dài trước người dùng hoặc kẻ tấn công có quyền kiểm soát thiết bị/trình duyệt. |

Không nhúng `client_secret` vào ứng dụng mobile, desktop hoặc JavaScript chạy trong trình duyệt rồi xem đó là bí mật. Người dùng có thể trích xuất secret từ binary, bộ nhớ, bundle hoặc network trace. Một secret dùng chung cho mọi bản cài đặt sẽ nhanh chóng mất tính bí mật khi một bản bị phân tích.

Public client thường dùng Authorization Code Flow với PKCE và không xác thực bằng shared secret. PKCE bảo vệ authorization code khỏi bị đánh cắp và sử dụng trái phép; nó không biến public client thành confidential client.

## `client_secret_basic` hoạt động như thế nào?

Với `client_secret_basic`, client gửi thông tin xác thực trong header:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_ENCODED_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=AUTHORIZATION_CODE&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
```

Giá trị sau `Basic` được tạo theo quy tắc HTTP Basic Authentication mà OAuth 2.0 quy định:

1. Mã hóa `client_id` bằng quy tắc `application/x-www-form-urlencoded`.
2. Mã hóa `client_secret` bằng cùng quy tắc.
3. Ghép hai giá trị đã mã hóa bằng một dấu hai chấm `:`.
4. Mã hóa chuỗi kết quả bằng Base64.
5. Gửi kết quả trong header `Authorization: Basic ...`.

Ví dụ minh họa với credential giả định:

```text
client_id     = billing-service
client_secret = s3cr3t-value

form-encode từng giá trị:
  billing-service:s3cr3t-value

Basic credential:
  Base64("billing-service:s3cr3t-value")
```

Ví dụ này không phải giá trị Base64 hoàn chỉnh cần sao chép. Trong triển khai, phải dùng thư viện HTTP/OAuth đáng tin cậy để xử lý form encoding và Basic header, tránh tự ghép chuỗi sai quy tắc. Nếu credential chứa ký tự đặc biệt như dấu hai chấm, dấu cách hoặc ký tự Unicode, bước form encoding từng giá trị trước khi ghép là quan trọng.

### Đặc điểm của Basic

- Credential nằm trong header `Authorization`, không nằm trong body của token request.
- HTTP Basic chỉ là Base64 encoding, không phải mã hóa bảo mật. Bất kỳ ai lấy được header đều có thể khôi phục credential.
- Vì vậy, bắt buộc bảo vệ request bằng TLS và tránh ghi header này vào log hoặc trace.
- Proxy, API gateway, APM agent và hệ thống ghi log phải che hoặc loại bỏ header `Authorization`.

## `client_secret_post` hoạt động như thế nào?

Với `client_secret_post`, client gửi thông tin xác thực trong body của token request dưới dạng form URL-encoded:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=billing-service&client_secret=s3cr3t-value&scope=invoices.read
```

Trong ví dụ, `client_id` và `client_secret` là các tham số của body cùng với các tham số grant. Body phải được mã hóa theo `application/x-www-form-urlencoded`; giá trị minh họa ở trên đã đơn giản hóa để dễ đọc.

### Đặc điểm của Post

- Credential nằm trong phần thân request thay vì header Basic.
- Body cũng không được mã hóa chỉ vì nó nằm trong POST. TLS vẫn bắt buộc để bảo vệ credential khi truyền.
- Web server, reverse proxy, API gateway, WAF hoặc APM có thể ghi body để chẩn đoán; do đó phải che `client_secret` ở mọi lớp quan sát.
- Không đặt secret trong query string. URL dễ bị lưu trong access log, browser history, proxy log và hệ thống giám sát.

OAuth 2.0 quy định `client_secret_post` để hỗ trợ các client không thể sử dụng HTTP Basic trong một số môi trường. Tuy nhiên, nếu client có thể dùng `client_secret_basic`, nên ưu tiên Basic; `client_secret_post` không phải lựa chọn mặc định chỉ vì body trông có vẻ kín đáo hơn.

## So sánh `client_secret_basic` và `client_secret_post`

| Tiêu chí | `client_secret_basic` | `client_secret_post` |
|---|---|---|
| Vị trí credential | Header `Authorization`. | Body form URL-encoded. |
| Định dạng | HTTP Basic với Base64 sau khi form-encode từng credential. | Các tham số `client_id` và `client_secret` trong body. |
| Content-Type | Token request thường dùng `application/x-www-form-urlencoded` cho grant parameters. | `application/x-www-form-urlencoded` cho cả grant và client credentials. |
| TLS | Bắt buộc để bảo vệ credential. | Bắt buộc để bảo vệ credential. |
| Nguy cơ lộ qua log | Header có thể bị log ở proxy/APM. | Body có thể bị log ở web server/APM. |
| Lựa chọn thông thường | Phương thức ưu tiên khi dùng shared secret. | Dùng khi có lý do tương thích cụ thể và authorization server hỗ trợ. |

Không có phương thức nào an toàn nếu secret bị lưu trong mã nguồn, gửi qua HTTP không mã hóa, ghi vào log hoặc dùng chung trong một môi trường không kiểm soát. Khác biệt về header/body không thay đổi yêu cầu bảo vệ credential.

## Dùng đúng tại token endpoint

Client authentication bằng `client_secret_basic` hoặc `client_secret_post` thường được thực hiện tại token endpoint khi client đổi authorization code, sử dụng refresh token hoặc yêu cầu token bằng client credentials grant.

Ví dụ client credentials grant với Basic:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_ENCODED_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
```

Ví dụ authorization code grant với Post:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=ONE_TIME_CODE&redirect_uri=https%3A%2F%2Fportal.example.com%2Fcallback&client_id=portal-backend&client_secret=EXAMPLE_SECRET
```

Các request chỉ minh họa vị trí credential. Client phải tuân theo phương thức authentication đã đăng ký với authorization server. Nếu client đã xác thực bằng Basic thì không đồng thời gửi thêm `client_secret` trong body. Không gửi cùng credential bằng nhiều phương thức trong một request vì server có thể từ chối request hoặc cách diễn giải có thể không nhất quán.

Client authentication không thay thế các kiểm tra khác của token endpoint:

- Authorization code phải thuộc đúng client, còn hiệu lực và chưa được dùng.
- `redirect_uri` phải khớp với URI đã ràng buộc trong authorization request theo quy tắc OAuth.
- Với PKCE, client gửi `code_verifier` tương ứng.
- Refresh token phải thuộc client/grant được phép sử dụng.
- Grant type, scope và resource phải được authorization server cho phép.

## Không gửi client secret ở authorization endpoint

Authorization endpoint thường được gọi qua trình duyệt của người dùng. Không đưa `client_secret` vào query string, fragment, form hoặc bất kỳ tham số nào của authorization request. Trình duyệt, lịch sử, extension, proxy và Referer có thể làm lộ thông tin.

Trong Authorization Code Flow, confidential client xác thực với authorization server tại token endpoint khi đổi code. Trình duyệt chỉ mang authorization request/response cần thiết; shared secret ở lại môi trường server của client.

## Quản lý client secret an toàn

Shared secret là credential dài hạn hoặc bán dài hạn của client. Nếu bị lộ, kẻ tấn công có thể giả mạo client tại token endpoint trong phạm vi client được cấp. Các biện pháp quan trọng:

### Lưu trữ

- Lưu secret trong secret manager hoặc kho bí mật được kiểm soát truy cập.
- Không commit secret vào Git, file cấu hình công khai, image container, script triển khai hoặc tài liệu.
- Hạn chế quyền đọc secret theo nguyên tắc least privilege; chỉ workload cần dùng mới được truy cập.
- Tách secret theo môi trường development, staging và production; không dùng chung một secret giữa các ứng dụng hoặc môi trường.
- Ưu tiên cấp secret riêng cho từng client instance/workload khi kiến trúc cho phép.

### Truyền và quan sát

- Chỉ gọi token endpoint qua TLS với xác minh chứng thư máy chủ.
- Che `Authorization` header nếu dùng Basic.
- Che trường `client_secret` trong body nếu dùng Post.
- Không ghi request/response token endpoint đầy đủ vào log.
- Không đưa secret vào exception, metric label, trace attribute hoặc ticket hỗ trợ.
- Kiểm soát redirect và không chuyển tiếp credential đến host khác.

### Luân chuyển và thu hồi

- Có lịch hoặc quy trình rotation theo chính sách rủi ro.
- Khi rotation, tạo secret mới, cập nhật workload, xác nhận hoạt động rồi thu hồi secret cũ theo quy trình có kiểm soát.
- Nếu nghi ngờ secret bị lộ, thu hồi ngay và phát hành credential mới; rà soát log để xác định phạm vi ảnh hưởng.
- Có thể hỗ trợ giai đoạn chuyển tiếp với hai secret đang hoạt động nếu authorization server cho phép, nhưng cần thời hạn kết thúc rõ ràng.
- Theo dõi lần sử dụng, client, môi trường và thời điểm thay đổi credential mà không ghi giá trị secret.

## Xử lý lỗi xác thực client

Nếu authorization server không xác thực được client, token endpoint có thể trả lỗi OAuth như `invalid_client`. Tùy giao thức và cách server triển khai, phản hồi có thể dùng HTTP 400 hoặc 401. Client không nên dựa vào một status code duy nhất để xác định nguyên nhân.

Các nguyên nhân thường gặp:

- Sai `client_id` hoặc `client_secret`.
- Secret đã hết hạn, bị thu hồi hoặc chưa được kích hoạt.
- Client gửi Basic nhưng server đăng ký phương thức Post, hoặc ngược lại.
- Form encoding sai, đặc biệt với ký tự đặc biệt.
- Gửi credential ở cả header và body.
- Client gọi nhầm token endpoint hoặc môi trường.
- Proxy loại bỏ header `Authorization` hoặc làm thay đổi body.
- Đồng hồ, TLS hoặc cấu hình trust của client/server gặp vấn đề.

Quy trình xử lý:

1. Kiểm tra `client_id`, phương thức xác thực đã đăng ký và endpoint đúng môi trường.
2. Kiểm tra secret được lấy từ đúng secret manager/version, nhưng không in giá trị secret ra console.
3. Kiểm tra request có đúng định dạng và chỉ dùng một phương thức xác thực không.
4. Kiểm tra proxy/gateway có chuyển tiếp header hoặc body theo cấu hình không.
5. Kiểm tra trạng thái credential tại authorization server và rotation gần nhất.
6. Ghi mã lỗi, client reference và correlation ID an toàn; không ghi secret hoặc Basic header.

Không thử lặp nhiều secret hoặc brute-force credential để “tìm” cấu hình đúng. Sau một số lần lỗi bất thường, cần áp dụng giới hạn tốc độ và cảnh báo vận hành.

## Ví dụ lựa chọn theo loại ứng dụng

| Ứng dụng | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Backend của cổng nhân viên | `client_secret_basic` nếu dùng shared secret và provider hỗ trợ. | Backend có thể giữ secret trong secret manager; Basic là phương thức thông thường. |
| Dịch vụ xử lý hóa đơn gọi token endpoint | `client_secret_basic` hoặc phương thức client authentication mạnh hơn theo chính sách. | Workload server có thể quản lý credential. |
| Tích hợp cũ chỉ hỗ trợ gửi credential trong form body | `client_secret_post` nếu authorization server đăng ký và cho phép. | Tương thích giao thức; cần che body trong log. |
| Ứng dụng native mobile | Không nhúng `client_secret_basic` hoặc `client_secret_post`. | Ứng dụng là public client, không thể giữ shared secret. Dùng Authorization Code Flow với PKCE. |
| SPA thuần trình duyệt | Không nhúng client secret vào JavaScript hoặc bundle. | Mã và runtime do người dùng kiểm soát; dùng PKCE và cơ chế phù hợp public client. |

Với workload có yêu cầu bảo mật cao hoặc cần xác thực không dựa trên shared secret, có thể xem xét các phương thức như `private_key_jwt` hoặc mutual TLS nếu authorization server hỗ trợ. Các phương thức này có mô hình khóa và vận hành khác, không phải biến thể của `client_secret_basic`/`post`.

## Checklist triển khai

- Client đã được phân loại là confidential hay public chưa?
- Client có thực sự kiểm soát được nơi lưu secret không?
- Authorization server đã đăng ký đúng `token_endpoint_auth_method` chưa?
- Request dùng đúng một phương thức xác thực client chưa?
- Với Basic, từng credential có được form-encode trước khi ghép và Base64 không?
- Với Post, body có `application/x-www-form-urlencoded` và secret được mã hóa đúng không?
- Token endpoint có được gọi qua HTTPS và xác minh chứng thư không?
- Secret có được lưu trong secret manager, phân quyền tối thiểu và tách theo môi trường không?
- Header/body có được che trong log, trace, APM và proxy không?
- Có quy trình rotation, thu hồi và xử lý secret bị lộ không?
- Ứng dụng mobile/SPA có tránh nhúng shared secret không?
- Các kiểm tra code, redirect URI, PKCE, grant type và scope vẫn được thực hiện độc lập với client authentication không?

## Tự kiểm tra

1. `client_secret_basic` và `client_secret_post` khác nhau ở vị trí truyền credential như thế nào?
2. Vì sao Basic header dùng Base64 không có nghĩa credential đã được mã hóa bảo mật?
3. Tại sao OAuth 2.0 yêu cầu form-encode riêng `client_id` và `client_secret` trước khi tạo Basic credential?
4. Khi nào nên dùng `client_secret_post` và vì sao Basic thường được ưu tiên?
5. Vì sao public client như mobile app hoặc SPA không thể bảo vệ shared secret?
6. Client authentication tại token endpoint khác xác thực người dùng bằng OIDC như thế nào?
7. Vì sao không được gửi secret đồng thời trong header Basic và body?
8. Hãy mô tả quy trình rotation và thu hồi secret khi nghi ngờ credential bị lộ.

Khi cấu hình client authentication bằng shared secret, hãy xác định client có thể giữ bí mật hay không, đăng ký đúng phương thức với authorization server, gửi credential đúng định dạng tại token endpoint qua TLS và bảo vệ secret khỏi mã nguồn, log, proxy cùng hệ thống quan sát. `client_secret_basic` là lựa chọn thông thường; chỉ dùng `client_secret_post` khi có yêu cầu tương thích rõ ràng, và không dùng shared secret cho public client.
