# Bearer token và sender-constrained token

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, access token là thông tin client dùng để yêu cầu resource server cung cấp tài nguyên được bảo vệ. Cách resource server chấp nhận token quyết định hậu quả khi token bị lộ. Với **bearer token**, bên nào nắm được token đều có thể trình token để truy cập trong phạm vi còn hiệu lực. Với **sender-constrained token**, token được ràng buộc với một khóa mật mã hoặc chứng thư; bên gọi API phải chứng minh đang nắm giữ khóa tương ứng.

Sự khác biệt này quan trọng khi thiết kế bảo vệ token cho ứng dụng web, SPA, mobile và dịch vụ. OAuth 2.0 cung cấp cơ chế ủy quyền; OpenID Connect (OIDC) bổ sung xác thực danh tính. Dù dùng loại token nào, ứng dụng vẫn phải xác minh issuer, audience, thời hạn, scope và quyền nghiệp vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java hoặc Spring Security.

## 1. Token được gửi đến resource server như thế nào?

Sau khi client hoàn tất một luồng OAuth hợp lệ, authorization server có thể cấp access token. Client gửi token đến resource server khi gọi API. Token thể hiện quyền truy cập theo policy và grant đã cấp; nó không tự động chứng minh mọi hành động của người giữ token đều được phép.

Access token có thể là:

- **Opaque token:** chuỗi định danh ngẫu nhiên hoặc không có cấu trúc công khai. Resource server thường kiểm tra trạng thái và metadata qua introspection hoặc cơ chế nội bộ của authorization server.
- **JWT access token:** token có cấu trúc claim và chữ ký. Resource server có thể xác minh cục bộ nếu profile, issuer và khóa được cấu hình tin cậy.

Định dạng token không quyết định token là bearer hay sender-constrained. Một access token dạng JWT vẫn có thể là bearer token; một token opaque cũng có thể được ràng buộc với chứng thư hoặc khóa. Cơ chế ràng buộc phải được authorization server và resource server hiểu, lưu và kiểm tra nhất quán.

Với bearer token, cách gửi thông dụng là HTTP Authorization header:

~~~http
GET /v1/calendar HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJhbGciOi...
~~~

Client nên gửi token trong header qua HTTPS. Không đặt access token trong query string hoặc URL vì URL có thể xuất hiện trong lịch sử trình duyệt, access log, hệ thống phân tích, ảnh chụp màn hình hoặc header Referer. TLS bảo vệ dữ liệu trên đường truyền, nhưng không ngăn token bị lộ từ log, bộ nhớ, mã phía client hoặc thiết bị đã bị xâm nhập.

## 2. Bearer token: quyền truy cập dựa trên việc sở hữu token

**Bearer token** là token mà resource server chấp nhận dựa trên việc bên gọi trình ra token hợp lệ. Resource server không yêu cầu bên gọi chứng minh đang nắm một khóa riêng gắn với token. Vì vậy, bất kỳ ai lấy được bản sao token đều có thể thử sử dụng token đó cho đến khi token hết hạn hoặc bị vô hiệu hóa, trong phạm vi audience, scope và policy cho phép.

Đặc tính này giúp bearer token đơn giản và tương thích rộng. Nhiều thư viện HTTP, API gateway và nền tảng dịch vụ hỗ trợ trực tiếp Authorization header với scheme Bearer. Client không cần ký một bằng chứng riêng cho từng request.

Tuy nhiên, token trở thành một loại thông tin xác thực có thể bị sao chép. Những nguồn rò rỉ thường gặp gồm:

- Log ứng dụng, reverse proxy, API gateway hoặc hệ thống quan sát ghi lại Authorization header.
- URL, query string, lịch sử trình duyệt hoặc dữ liệu telemetry chứa token.
- XSS đọc token từ vùng lưu trữ JavaScript truy cập được.
- Malware, thiết bị đã root/jailbreak hoặc tiến trình khác đọc được dữ liệu ứng dụng.
- File cấu hình, ảnh chụp, bản ghi lỗi, bản sao lưu hoặc pipeline CI/CD chứa token.
- Một dịch vụ nội bộ bị xâm nhập và làm lộ token đang được giữ trong bộ nhớ.

Ví dụ, một SPA nhận access token có scope đọc lịch. Nếu token bị sao chép từ bộ nhớ trình duyệt hoặc log debug, kẻ tấn công có thể gửi request tương tự từ máy khác. API không phân biệt được người gọi thật với người đang cầm bản sao token nếu cả hai cùng trình bearer token hợp lệ.

Bearer token không phải lúc nào cũng không an toàn. Với thời hạn ngắn, audience hẹp, scope tối thiểu, lưu trữ an toàn, TLS và quy trình thu hồi phù hợp, bearer token có thể đáp ứng nhiều hệ thống. Vấn đề là khi token bị đánh cắp, bản sao có thể được phát lại mà không cần thêm bằng chứng sở hữu.

## 3. Sender-constrained token: gắn token với một bên gọi cụ thể

**Sender-constrained token** là access token được ràng buộc với một khóa mật mã hoặc chứng thư của client. Khi gọi API, client phải cung cấp bằng chứng chứng minh đang kiểm soát khóa hoặc chứng thư đó. Chỉ có token thôi là chưa đủ.

Ý tưởng chính là tách hai yếu tố:

1. **Token:** cho biết quyền truy cập mà authorization server đã cấp.
2. **Proof of possession:** chứng minh bên gọi đang giữ khóa được gắn với token.

Nếu kẻ tấn công chỉ sao chép được token mà không lấy được khóa riêng tương ứng, resource server có thể từ chối request. Cơ chế này giảm nguy cơ token bị phát lại từ một thiết bị hoặc tiến trình khác.

Hai cách triển khai phổ biến trong OAuth là:

- **DPoP (Demonstrating Proof of Possession):** client ký một proof JWT ở tầng ứng dụng để chứng minh quyền kiểm soát khóa.
- **mTLS certificate-bound access token:** token được ràng buộc với chứng thư client dùng trong kết nối TLS; resource server kiểm tra chứng thư của kết nối khi nhận token.

| Đặc điểm | Bearer token | DPoP | mTLS certificate-bound token |
|---|---|---|---|
| Bằng chứng khi gọi API | Chỉ cần trình token | Token và DPoP proof được ký | Token và chứng thư client trong kết nối TLS |
| Ràng buộc với | Không ràng buộc khóa người gọi | Khóa công khai tương ứng khóa riêng của client | Chứng thư X.509 của client |
| Vị trí kiểm tra | Resource server kiểm tra token | Resource server kiểm tra token và proof | TLS endpoint/gateway và resource server kiểm tra binding |
| Khả năng phù hợp | Hệ thống tương thích rộng | SPA, mobile và client có thể quản lý khóa | Workload hoặc client có hạ tầng chứng thư |
| Hạn chế chính | Token bị sao chép có thể bị replay | Cần ký và xác minh proof cho request | Cần quản lý chứng thư và hỗ trợ mTLS xuyên suốt |

Sender-constrained token không chứng minh danh tính con người đang thao tác và cũng không tự giới hạn quyền nghiệp vụ. Nó ràng buộc việc sử dụng token với bên nắm khóa hoặc chứng thư. API vẫn phải kiểm tra token và quyền trên tài nguyên.

## 4. DPoP hoạt động như thế nào?

DPoP là cơ chế proof-of-possession ở tầng ứng dụng. Client tạo hoặc sử dụng một cặp khóa bất đối xứng; khóa riêng dùng để ký proof, còn khóa công khai được đưa vào proof header. Authorization server ràng buộc token với dấu vân tay của khóa công khai. Khi gọi API, client ký proof mới để chứng minh đang giữ khóa riêng tương ứng.

Luồng khái quát:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>C: Tạo hoặc lấy cặp khóa DPoP
    C->>AS: Authorization Code + PKCE và DPoP proof
    AS->>AS: Xác minh proof và ghi nhận khóa
    AS->>C: Access token ràng buộc khóa
    C->>API: Access token + DPoP proof mới
    API->>API: Xác minh token, proof và khóa ràng buộc
    API->>C: Trả dữ liệu nếu hợp lệ
~~~

Trong giao dịch thực tế, client gửi DPoP proof đến token endpoint theo yêu cầu của authorization server. Khi gọi resource server, client tạo proof mới cho request đó. Không được tái sử dụng một proof cũ cho các request khác nhau.

Một DPoP proof JWT thường có header và claim như sau:

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "public-key-coordinate-x",
    "y": "public-key-coordinate-y"
  }
}
~~~

~~~json
{
  "jti": "unique-proof-id",
  "htm": "GET",
  "htu": "https://api.example.com/v1/calendar",
  "iat": 1800000000,
  "ath": "base64url-access-token-hash"
}
~~~

Đây là ví dụ minh họa cấu trúc, không phải proof có thể sử dụng. Một số trường có ý nghĩa:

- **typ:** chỉ ra đây là DPoP proof JWT.
- **alg:** thuật toán chữ ký bất đối xứng được phép; server phải áp dụng danh sách thuật toán an toàn.
- **jwk:** khóa công khai dùng để xác minh chữ ký. Không đưa private key vào header.
- **jti:** mã định danh duy nhất của proof, hỗ trợ phát hiện phát lại.
- **htm:** HTTP method mà proof được tạo cho request, ví dụ GET hoặc POST.
- **htu:** URI đích của request theo quy tắc chuẩn hóa của DPoP.
- **iat:** thời điểm proof được tạo.
- **ath:** hash của access token, dùng để liên kết proof với token trong request đến resource server.

Trong authorization response hoặc token response, access token DPoP có thể được biểu diễn bằng claim confirmation **cnf** chứa dấu vân tay khóa, ví dụ **jkt**. Resource server so sánh khóa trong proof với khóa đã được token ràng buộc. Token response dùng token type DPoP để client biết cách gửi token theo profile này.

Khi gọi API, client gửi access token cùng proof:

~~~http
GET /v1/calendar HTTP/1.1
Host: api.example.com
Authorization: DPoP eyJhbGciOi...
DPoP: eyJ0eXAiOiJkcG9wK2p3dCIs...
~~~

Resource server cần kiểm tra chữ ký proof, khóa công khai, method, URI, thời điểm, mã jti và hash access token. Server cũng phải đối chiếu khóa proof với binding trong access token. Nếu authorization server hoặc resource server yêu cầu nonce, client phải lấy và sử dụng nonce hợp lệ theo quy trình của server.

DPoP proof gắn với request cụ thể. Nếu proof được ký cho GET đến một URI, không thể chuyển proof đó sang POST hoặc endpoint khác. ath liên kết proof với access token cụ thể. Cửa sổ thời gian hợp lệ phải ngắn; resource server nên lưu các jti đã thấy trong khoảng thời gian phù hợp để phát hiện replay.

DPoP không mã hóa request và không thay thế TLS. Nó bổ sung bằng chứng sở hữu khóa; HTTPS vẫn cần thiết để bảo vệ tính bí mật, toàn vẹn và chống sửa đổi dữ liệu trên đường truyền.

## 5. mTLS và certificate-bound access token

Mutual TLS (mTLS) là kết nối TLS trong đó cả server và client đều xác thực bằng chứng thư. Với certificate-bound access token, authorization server ràng buộc token với chứng thư client. Khi client gọi API, nó phải thiết lập kết nối mTLS bằng chứng thư có khóa riêng tương ứng.

Resource server kiểm tra chứng thư được trình trong kết nối và đối chiếu dấu vân tay chứng thư với binding của access token. Với JWT, binding thường được thể hiện trong claim confirmation **cnf**, chẳng hạn **x5t#S256** là dấu vân tay SHA-256 của chứng thư. Với opaque token, resource server có thể nhận thông tin binding qua introspection hoặc cơ chế được triển khai.

Luồng khái quát:

~~~mermaid
sequenceDiagram
    participant C as Client có chứng thư
    participant AS as Authorization Server
    participant API as Resource Server
    C->>AS: Kết nối mTLS và yêu cầu token
    AS->>AS: Xác minh client và chứng thư
    AS->>C: Token ràng buộc với chứng thư
    C->>API: Kết nối mTLS bằng chứng thư tương ứng
    C->>API: Gửi access token
    API->>API: Đối chiếu chứng thư kết nối với token binding
    API->>C: Trả dữ liệu nếu hợp lệ
~~~

Cần phân biệt hai mục đích của mTLS:

- **Client authentication:** chứng thư giúp client xác thực với authorization server tại token endpoint.
- **Certificate-bound token:** access token được gắn với chứng thư, và resource server cũng kiểm tra chứng thư khi client gọi API.

Một hệ thống có thể dùng mTLS để xác thực client nhưng vẫn phát hành bearer token không ràng buộc chứng thư. Khi đó, kẻ tấn công lấy được token vẫn có thể sử dụng token từ một kết nối khác nếu API chỉ kiểm tra bearer token. Muốn có sender constraint, authorization server phải phát hành token có binding và resource server phải xác minh binding đó.

mTLS phù hợp với dịch vụ máy chủ, workload trong mạng được quản lý hoặc môi trường có hạ tầng cấp phát chứng thư. Tổ chức cần quản lý vòng đời chứng thư gồm cấp phát, bảo vệ private key, gia hạn, rotation, thu hồi và phân phối CA tin cậy.

Nếu TLS kết thúc tại load balancer hoặc API gateway, hệ thống phải bảo đảm thông tin chứng thư client được chuyển đến thành phần xác minh qua một kênh nội bộ đáng tin cậy. Không tin một header chứa thông tin chứng thư nếu client bên ngoài có thể tự gửi hoặc giả mạo header đó. Gateway cần xóa header do bên ngoài cung cấp và tự thiết lập metadata đã xác minh.

## 6. Resource server xác minh sender-constrained token

Resource server phải xác minh cả quyền trong token lẫn bằng chứng sender constraint. Chỉ xác minh chữ ký JWT hoặc gọi introspection là chưa đủ nếu token được phát hành với yêu cầu DPoP hoặc mTLS binding.

Một quy trình kiểm tra có thể gồm:

1. **Xác minh token:** kiểm tra chữ ký hoặc introspection, issuer, audience, thời hạn, trạng thái và loại token.
2. **Kiểm tra quyền:** xác minh scope, client, subject và các claim cần thiết cho API.
3. **Xác định token type:** phân biệt bearer token với DPoP token hoặc token có certificate binding theo profile đã cấu hình.
4. **Xác minh proof hoặc chứng thư:** với DPoP, kiểm tra chữ ký, htm, htu, iat, jti, ath và nonce nếu được yêu cầu; với mTLS, kiểm tra chứng thư kết nối và dấu vân tay.
5. **Đối chiếu binding:** xác nhận khóa hoặc chứng thư đang được dùng đúng với khóa/chứng thư mà token tham chiếu.
6. **Chống replay:** từ chối proof trùng, quá hạn, sai request hoặc sai token; duy trì trạng thái replay trong khoảng cần thiết.
7. **Áp dụng policy nghiệp vụ:** kiểm tra quyền trên tài nguyên cụ thể trước khi trả dữ liệu.

Nếu token là JWT, resource server không được chỉ giải mã payload rồi tin claim. Phải xác minh chữ ký, thuật toán, issuer, audience và các điều kiện hiệu lực. Nếu token opaque, introspection cần được bảo vệ và kết quả cần được cache theo chính sách an toàn. Binding metadata phải được lấy từ token hoặc introspection response đã được xác minh, không lấy từ dữ liệu do client tự khai báo.

Khi xác minh thất bại, API nên trả lỗi phù hợp mà không tiết lộ thông tin nội bộ nhạy cảm. Log có thể ghi loại lỗi, client, request ID và kết quả policy, nhưng không ghi toàn bộ token hoặc proof có thể bị tái sử dụng.

## 7. Các kiểu tấn công và giới hạn của từng cơ chế

| Tình huống | Bearer token | Sender-constrained token |
|---|---|---|
| Chỉ access token bị sao chép | Có thể bị replay nếu còn hiệu lực | Thường bị chặn nếu không có khóa/chứng thư tương ứng |
| Token và private key cùng bị lộ | Có thể bị sử dụng | Có thể bị sử dụng; binding không còn bảo vệ |
| XSS chạy cùng origin | Có thể đọc token nếu token nằm trong vùng truy cập được | Có thể vẫn gọi thao tác ký bằng khóa dù khóa không xuất được, tùy môi trường |
| Thiết bị bị kiểm soát | Token có thể bị lấy hoặc sử dụng trực tiếp | Kẻ tấn công có thể sử dụng khóa trên thiết bị nếu kiểm soát được tiến trình |
| Proof bị phát lại | Không có proof riêng để kiểm tra | Cần jti, nonce, thời gian và replay detection |
| API không kiểm tra binding | Token bị đánh cắp vẫn có thể được chấp nhận | Token có thể bị đối xử như bearer nếu server bỏ qua binding |

Sender constraint giảm giá trị của một bản sao token đơn lẻ, nhưng không giải quyết mọi rủi ro:

- Nếu kẻ tấn công lấy được cả token và private key, họ có thể tạo proof hợp lệ.
- Nếu mã độc có thể yêu cầu thiết bị ký dữ liệu, private key không xuất được vẫn có thể bị lạm dụng.
- Nếu resource server không kiểm tra binding, sender constraint không có tác dụng tại API đó.
- Nếu proof không có chống replay hoặc cửa sổ thời gian quá rộng, kẻ tấn công có thể phát lại proof trong điều kiện phù hợp.
- Nếu API không kiểm tra audience và scope, token gắn khóa vẫn có thể được sử dụng vượt phạm vi dự kiến.
- Nếu log chứa token và proof, người vận hành có thể vô tình tạo ra dữ liệu nhạy cảm có thể bị tái sử dụng.

Do đó, sender-constrained token nên được kết hợp với thời hạn token hợp lý, quyền tối thiểu, TLS, bảo vệ khóa, giám sát và quy trình thu hồi.

## 8. Bảo vệ khóa DPoP và chứng thư mTLS

Khóa riêng là yếu tố quyết định hiệu quả của sender constraint. Nếu khóa bị sao chép hoặc bị lạm dụng, kẻ tấn công có thể chứng minh quyền sở hữu giống client hợp lệ.

Với DPoP:

- Tạo khóa cho đúng client hoặc phiên cài đặt theo thiết kế; tránh dùng một khóa toàn cục cho nhiều người dùng hoặc nhiều môi trường.
- Lưu khóa trong secure keystore của hệ điều hành hoặc phần cứng khi có thể.
- Không ghi private key vào log, file cấu hình, bản sao lưu không bảo vệ hoặc kho mã nguồn.
- Nếu khóa được đánh dấu không thể xuất, vẫn cần bảo vệ ứng dụng khỏi mã độc có thể gọi thao tác ký.
- Có chính sách xoay vòng, thay khóa khi mất thiết bị hoặc khi có dấu hiệu xâm nhập; token gắn khóa cũ phải được xử lý theo chính sách thu hồi.
- Tạo proof mới cho từng request và kiểm tra phản hồi nonce nếu authorization server hoặc resource server yêu cầu.

Với mTLS:

- Dùng chứng thư riêng cho từng workload hoặc ranh giới vận hành cần cô lập.
- Bảo vệ private key bằng secret manager, HSM hoặc cơ chế lưu trữ khóa phù hợp.
- Tự động hóa gia hạn và rotation trước khi chứng thư hết hạn.
- Có quy trình thu hồi chứng thư và cập nhật trust store.
- Giới hạn quyền của CA và quy tắc ánh xạ chứng thư đến client.
- Bảo đảm gateway không tin metadata chứng thư do request bên ngoài tự khai báo.

Không nên xem certificate hoặc public key là một loại mật khẩu. Public key và chứng thư có thể được công bố; private key mới là yếu tố cần bảo vệ. Việc ràng buộc token với public key chỉ hữu ích khi bên gọi phải chứng minh đang giữ private key tương ứng.

## 9. Lựa chọn cơ chế theo loại ứng dụng

Không có một lựa chọn duy nhất phù hợp cho mọi client. Cần đánh giá nơi ứng dụng chạy, khả năng quản lý khóa, hạ tầng TLS, mức độ nhạy cảm của API và chi phí vận hành.

| Loại ứng dụng | Phương án có thể cân nhắc | Điểm cần chú ý |
|---|---|---|
| Web backend | Bearer token trong backend được bảo vệ; DPoP hoặc mTLS khi rủi ro yêu cầu | Giữ token ở server, hạn chế đưa token xuống trình duyệt |
| SPA | Bearer token ngắn hạn hoặc DPoP nếu authorization server và API hỗ trợ | XSS vẫn có thể lạm dụng JavaScript; BFF có thể giảm token exposure |
| Mobile | DPoP với khóa được giữ trong secure keystore; hoặc bearer token với bảo vệ lưu trữ tốt | Dùng trình duyệt hệ thống cho OAuth; xử lý mất thiết bị và rotation |
| Service-to-service | mTLS certificate-bound token hoặc DPoP; bearer token khi có kiểm soát phù hợp | Quản lý danh tính workload, chứng thư, secret và thu hồi |
| API nội bộ nhạy cảm | Sender-constrained token kết hợp audience hẹp và policy ở gateway/API | Mọi điểm nhận token phải kiểm tra binding nhất quán |

Với SPA, DPoP có thể giảm nguy cơ một bản sao access token được dùng ở nơi khác, nhưng không phải lá chắn trước XSS. Mã độc chạy cùng origin có thể thực hiện request và yêu cầu khóa ký proof ngay cả khi private key không thể xuất. Vì vậy, vẫn cần phòng vệ XSS, CSP phù hợp, giảm phụ thuộc script và cân nhắc BFF.

Với mobile, khóa DPoP có thể được lưu trong keystore của hệ điều hành. Nếu ứng dụng bị gỡ, cài lại hoặc chuyển thiết bị, cần có quy trình đăng nhập và cấp khóa mới. Không nên coi khóa cũ là danh tính người dùng vĩnh viễn.

Với dịch vụ máy chủ, mTLS có thể tận dụng hạ tầng chứng thư workload. DPoP có thể phù hợp khi cần proof ở tầng ứng dụng hoặc môi trường không thuận tiện cho client certificate. Cần tính đến khả năng TLS termination, service mesh, gateway và cách truyền thông tin chứng thư đã xác minh.

## 10. Refresh token và thu hồi khi có sender constraint

Refresh token có thể có thời hạn dài hơn access token và cho phép client xin access token mới. Nếu refresh token bị đánh cắp, kẻ tấn công có thể tiếp tục lấy token mới theo quyền đã cấp. Vì vậy, authorization server có thể áp dụng rotation, phát hiện reuse, thu hồi token family và ràng buộc refresh token với client hoặc khóa khi profile hỗ trợ.

Với DPoP, client có thể phải cung cấp proof khi gửi refresh token đến token endpoint. Nếu refresh token được ràng buộc với khóa, việc chỉ sao chép refresh token không đủ để xin token mới. Với mTLS, authorization server có thể yêu cầu chứng thư đã gắn với client trong yêu cầu refresh. Khả năng cụ thể phụ thuộc cấu hình và hỗ trợ của nhà cung cấp.

Thu hồi access token cũng cần xét đến cách resource server xác minh token. JWT được kiểm tra cục bộ có thể tiếp tục hợp lệ đến khi hết hạn nếu không có cơ chế kiểm tra trạng thái. Opaque token có thể được kiểm tra qua introspection. Sender constraint không thay thế revocation; nó giảm khả năng sử dụng token bị sao chép nhưng token vẫn cần được hết hạn hoặc thu hồi khi quyền không còn hợp lệ.

Khi phát hiện khóa bị lộ, tổ chức cần xác định token nào gắn với khóa đó, thu hồi refresh token và grant liên quan, vô hiệu hóa hoặc chờ hết hạn access token theo chính sách, thay khóa/chứng thư và kiểm tra log sử dụng. Chỉ xoay khóa mà không xử lý token đã gắn khóa cũ có thể để lại cửa sổ truy cập không mong muốn.

## 11. Ví dụ: bảo vệ API lịch bằng DPoP

Một ứng dụng mobile cần đọc lịch của người dùng. Client đăng ký như public client và dùng Authorization Code + PKCE. Khi khởi tạo giao dịch, ứng dụng sử dụng một khóa DPoP được lưu trong vùng bảo mật của hệ điều hành. Authorization server xác minh yêu cầu và cấp access token gắn với dấu vân tay khóa công khai.

Khi gọi API, ứng dụng tạo proof mới cho đúng HTTP method và URI, liên kết proof với access token, rồi gửi cả hai qua HTTPS. API xác minh chữ ký proof, kiểm tra token, đối chiếu dấu vân tay khóa, kiểm tra thời gian và mã proof đã dùng. Sau đó API kiểm tra scope và quyền của người dùng đối với lịch cụ thể.

Nếu kẻ tấn công chỉ lấy được chuỗi access token từ log, họ không có khóa riêng để tạo proof hợp lệ. API từ chối request thiếu proof hoặc có proof được ký bằng khóa khác. Nếu thiết bị bị xâm nhập đến mức kẻ tấn công có thể sử dụng khóa để ký, sender constraint không còn đủ để ngăn lạm dụng; hệ thống cần thu hồi token, thay khóa và xử lý thiết bị.

Ví dụ này cho thấy DPoP bổ sung bằng chứng sở hữu khóa cho token. Nó không thay thế Authorization Code + PKCE, xác minh token, quyền nghiệp vụ hay bảo vệ thiết bị.

## 12. Checklist triển khai

Trước khi sử dụng bearer hoặc sender-constrained token, nhóm triển khai nên trả lời:

- [ ] Token được gửi qua HTTPS và chỉ qua Authorization header.
- [ ] Token không xuất hiện trong URL, log, telemetry hoặc thông báo lỗi.
- [ ] Access token có audience, scope và thời hạn phù hợp.
- [ ] Resource server phân biệt đúng bearer token và sender-constrained token.
- [ ] Nếu dùng DPoP, client và API xác minh proof, method, URI, token hash, thời gian, jti và nonce theo policy.
- [ ] Nếu dùng mTLS, token có certificate binding và API đối chiếu chứng thư kết nối với binding.
- [ ] Mọi gateway hoặc service trung gian giữ nguyên hoặc chuyển tiếp bằng chứng xác minh một cách đáng tin cậy.
- [ ] Private key và chứng thư được bảo vệ, rotation và thu hồi.
- [ ] Refresh token có chính sách bảo vệ, rotation, phát hiện reuse và thu hồi.
- [ ] Có log kiểm toán nhưng không lưu token hoặc proof có thể bị tái sử dụng.
- [ ] Có quy trình xử lý token hoặc khóa bị lộ, thiết bị mất và workload bị xâm nhập.

## 13. Những điểm cần ghi nhớ

- Bearer token có thể được sử dụng bởi bất kỳ bên nào nắm token; việc đánh cắp token tạo nguy cơ replay.
- Sender-constrained token gắn quyền sử dụng token với khóa hoặc chứng thư và yêu cầu proof-of-possession.
- DPoP dùng proof JWT ở tầng ứng dụng; mTLS certificate-bound token dựa vào chứng thư client trong kết nối TLS.
- Dùng mTLS để xác thực client không tự động có nghĩa access token đã được ràng buộc với chứng thư.
- Resource server phải kiểm tra token và binding; nếu bỏ qua proof hoặc chứng thư, token có thể bị xử lý như bearer.
- Sender constraint không bảo vệ khi cả token và khóa bị lộ, cũng không thay thế TLS, thời hạn token ngắn, scope tối thiểu, quản lý phiên và thu hồi.
- Lựa chọn cơ chế cần dựa trên loại ứng dụng, khả năng quản lý khóa và năng lực vận hành của hệ thống.

Khi thiết kế bảo vệ access token, hãy xác định hậu quả nếu token bị sao chép, nơi khóa riêng được giữ, thành phần nào xác minh proof và cách hệ thống thu hồi quyền khi khóa hoặc thiết bị bị xâm nhập. Các câu trả lời đó giúp quyết định bearer token có đủ hay cần sender constraint bằng DPoP hoặc mTLS.

