# Phương thức, URI, thời gian và chống phát lại DPoP proof

OAuth 2.0 thường dùng bearer access token: bên nào nắm được token có thể sử dụng token trong phạm vi quyền và thời hạn của nó. Nếu token bị sao chép khỏi log, bộ nhớ, thiết bị hoặc proxy, kẻ lấy được token có thể gọi API mà không cần chứng minh mình là client đã nhận token ban đầu. Demonstrating Proof of Possession (DPoP) bổ sung một bằng chứng được ký bằng khóa riêng của client để ràng buộc việc sử dụng access token với khóa đó.

DPoP không chỉ kiểm tra chữ ký của access token. Mỗi HTTP request được bảo vệ phải kèm một DPoP proof riêng, trong đó mô tả phương thức HTTP, URI đích, thời điểm tạo, định danh proof và thông tin ràng buộc với access token. Resource Server (RS) xác minh proof, đối chiếu khóa công khai trong proof với khóa đã ràng buộc trong token, rồi kiểm tra các điều kiện chống phát lại. Những claim htm, htu, iat, jti, nonce và ath phối hợp để chứng minh proof được tạo cho request cụ thể và trong khoảng thời gian hợp lệ.

## 1. DPoP proof là gì?

DPoP được định nghĩa trong RFC 9449. Client tạo một cặp khóa bất đối xứng và giữ private key trong phạm vi bảo vệ của ứng dụng hoặc thiết bị. Khi yêu cầu token hoặc gọi protected resource, client tạo một JWT proof và ký nó bằng private key. JWT này có header typ là dpop+jwt, thuật toán ký bất đối xứng được cho phép và trường jwk chứa public key tương ứng.

DPoP proof là bằng chứng sở hữu khóa cho một request. Nó không phải access token, không chứa quyền API để thay thế access token và cũng không chứng minh người dùng là ai. Access token vẫn xác định quyền; proof chứng minh request được tạo bởi bên giữ private key đã dùng để ràng buộc token.

| Thành phần | Vai trò |
|---|---|
| Access token | Credential chứa hoặc tham chiếu quyền truy cập resource. |
| Private key | Bí mật mà client dùng ký DPoP proof. |
| Public JWK | Khóa công khai được nhúng trong header proof để RS/AS xác minh chữ ký. |
| DPoP proof | JWT ngắn hạn gắn với HTTP method, URI và thời điểm của một request. |
| cnf.jkt | Claim trong access token cho biết thumbprint của public key được ràng buộc với token. |

Nếu kẻ tấn công chỉ lấy được access token nhưng không lấy được private key, họ không thể tự tạo proof hợp lệ cho request. Nếu cả token lẫn private key hoặc quyền sử dụng khóa đều bị chiếm, DPoP không còn bảo vệ được ranh giới đó.

## 2. DPoP proof có cấu trúc thế nào?

DPoP proof là signed JWT. Header và payload có các trường quan trọng sau:

| Vị trí | Trường | Ý nghĩa |
|---|---|---|
| JOSE header | typ | Phải xác định loại proof là dpop+jwt. |
| JOSE header | alg | Thuật toán ký bất đối xứng được AS/RS chấp nhận; không dùng none hoặc thuật toán MAC đối xứng. |
| JOSE header | jwk | Public JWK tương ứng với private key đã ký proof; không chứa private key. |
| JWT claim | jti | Định danh duy nhất của proof, hỗ trợ phát hiện phát lại. |
| JWT claim | htm | HTTP method của request, ví dụ GET, POST hoặc DELETE. |
| JWT claim | htu | HTTP URI đích đã chuẩn hóa, không bao gồm query và fragment. |
| JWT claim | iat | Thời điểm tạo proof dưới dạng NumericDate. |
| JWT claim | nonce | Nonce do AS hoặc RS cung cấp khi yêu cầu proof gắn với challenge mới. |
| JWT claim | ath | Hash của access token; bắt buộc khi proof được gửi cùng access token tới protected resource. |

Ví dụ minh họa header:

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<public-x>",
    "y": "<public-y>"
  }
}
~~~

Ví dụ payload khi gọi resource:

~~~json
{
  "jti": "proof-unique-id-91c2",
  "htm": "POST",
  "htu": "https://api.example.net/orders",
  "iat": 1796385600,
  "ath": "<base64url-sha256-of-access-token>",
  "nonce": "<server-issued-nonce>"
}
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc. jti phải mới cho mỗi proof; iat phải phản ánh thời điểm thực tế; htm và htu phải khớp request; ath phải được tính từ đúng access token; nonce chỉ xuất hiện khi cơ chế nonce được sử dụng hoặc server yêu cầu.

## 3. htm: ràng buộc với HTTP method

Claim htm ghi phương thức HTTP viết hoa mà proof được tạo cho request, ví dụ GET, POST, PUT hoặc DELETE. Giá trị phải khớp phương thức request mà server nhận được.

Ví dụ:

~~~http
POST /orders HTTP/1.1
Host: api.example.net
Authorization: DPoP <access-token>
DPoP: <proof-with-htm-POST>
Content-Type: application/json
~~~

Proof có htm là POST không được tái sử dụng cho request DELETE. Nếu kẻ tấn công chặn được proof của một request đọc dữ liệu rồi gửi lại cùng proof để thử một thao tác ghi, kiểm tra htm sẽ phát hiện phương thức không khớp.

Client phải lấy method từ request thực tế sau khi đã xác định request sẽ gửi. Không tạo proof trước rồi dùng chung cho nhiều request khác method. RS cần so sánh method theo quy tắc giao thức và không tự chuyển đổi một method khác thành method đã ký.

## 4. htu: ràng buộc với URI đích

Claim htu chứa HTTP URI của request theo dạng chuẩn hóa được RFC 9449 quy định. URI trong proof không bao gồm query string hoặc fragment. Client và RS phải áp dụng cùng quy tắc chuẩn hóa URI để tránh một request hợp lệ bị từ chối hoặc một proof bị dùng sai endpoint.

Ví dụ request:

~~~http
GET https://api.example.net/orders/42?expand=items#details
~~~

Giá trị htu tương ứng chỉ chứa phần URI đã chuẩn hóa, không chứa ?expand=items và không chứa #details:

~~~text
https://api.example.net/orders/42
~~~

Việc loại query và fragment có nghĩa DPoP htu không ràng buộc từng query parameter. Nếu query parameter ảnh hưởng đến quyền hoặc nội dung thao tác, RS vẫn phải kiểm tra chúng theo authorization policy, chữ ký ứng dụng hoặc cơ chế nghiệp vụ thích hợp. Không được xem htu là bằng chứng rằng query string đã được ký.

### Chuẩn hóa URI

Client và RS cần tuân thủ quy tắc URI normalization của DPoP, gồm xử lý scheme, host, port và path theo chuẩn được tham chiếu. Những khác biệt như chữ hoa/thường của host, default port hoặc cách biểu diễn path có thể gây mismatch nếu proxy và ứng dụng chuẩn hóa không nhất quán.

Đặc biệt với reverse proxy hoặc API gateway:

- Xác định URI public mà client thực sự gọi.
- Chỉ tin Forwarded, X-Forwarded-Host hoặc header tương tự khi chúng đến từ proxy tin cậy đã xóa header do client tự gửi.
- Không dựng htu từ Host header tùy ý do Internet client kiểm soát.
- Đảm bảo thành phần xác minh DPoP biết URI public đã được xác thực, không chỉ URI nội bộ sau proxy rewrite.

Nếu client tạo proof cho https://api.example.net/orders nhưng server xác minh request như http://orders-service.internal/orders, proof có thể bị từ chối. Hệ thống cần thống nhất điểm xác minh và URI chuẩn hóa trước khi triển khai.

## 5. iat: giới hạn thời gian của proof

Claim iat ghi thời điểm tạo proof dưới dạng NumericDate, thường là số giây tính từ Unix epoch. RS/AS kiểm tra proof có đủ mới theo khoảng thời gian chấp nhận hay không.

Ví dụ:

~~~json
{
  "iat": 1796385600
}
~~~

Nếu proof quá cũ hoặc có thời điểm ở tương lai vượt clock skew cho phép, server từ chối. Cửa sổ thời gian ngắn làm giảm khoảng thời gian proof bị chặn có thể được tái sử dụng.

iat không tự ngăn replay. Kẻ tấn công có thể gửi lại proof trong khoảng thời gian nó vẫn được xem là mới. Vì vậy, cần kết hợp jti và replay detection, hoặc nonce theo policy của AS/RS. Đồng hồ client và server cũng cần đồng bộ; cửa sổ chấp nhận quá rộng làm giảm hiệu quả chống phát lại.

## 6. jti: định danh riêng cho từng proof

jti là định danh duy nhất của DPoP proof. Client tạo một giá trị mới cho mỗi proof, không tái sử dụng cùng jti cho request tiếp theo, kể cả khi request có cùng method và URI.

RS có thể lưu dấu vết proof đã xử lý trong một replay cache có thời hạn tương ứng với cửa sổ iat. Khi nhận proof:

1. Xác minh chữ ký và các claim cơ bản.
2. Tạo khóa tra cứu replay cache từ ngữ cảnh issuer/client hoặc public key thumbprint cùng jti.
3. Kiểm tra jti đã xuất hiện trong cửa sổ còn hiệu lực chưa.
4. Nếu đã tồn tại, từ chối proof như một lần phát lại.
5. Nếu chưa tồn tại, ghi nhận jti một cách nguyên tử rồi tiếp tục xử lý.

Replay cache phải dùng thao tác atomic để hai request đồng thời không cùng vượt qua kiểm tra. Trong hệ thống nhiều instance, cache cần được chia sẻ hoặc có cơ chế phân vùng nhất quán đủ để cùng một proof không được chấp nhận ở hai node khác nhau.

Không nên dùng jti một mình làm bằng chứng xác thực. Kẻ tấn công có thể tự tạo jti mới; server phải xác minh chữ ký, method, URI, thời gian, key binding và access token trước khi chấp nhận.

## 7. nonce: challenge do server cấp

AS hoặc RS có thể gửi nonce trong response header DPoP-Nonce. Client phải đưa nonce phù hợp vào claim nonce của proof tiếp theo. Cơ chế này buộc proof được tạo sau khi client nhận challenge, làm giảm khả năng kẻ tấn công thu thập proof trước rồi phát lại sau.

Ví dụ response:

~~~http
HTTP/1.1 401 Unauthorized
DPoP-Nonce: nonce-from-resource-server-7b
WWW-Authenticate: DPoP error="use_dpop_nonce"
~~~

Client tạo proof mới:

~~~json
{
  "jti": "new-proof-id-92",
  "htm": "GET",
  "htu": "https://api.example.net/orders",
  "iat": 1796385605,
  "ath": "<base64url-sha256-of-access-token>",
  "nonce": "nonce-from-resource-server-7b"
}
~~~

Các điểm cần nhớ:

- Nonce do server cấp, client không tự đoán hoặc tự tạo giá trị thay thế.
- Khi server yêu cầu nonce và client gửi thiếu hoặc sai, server có thể trả use_dpop_nonce cùng nonce mới.
- Client cần tạo proof mới với jti mới; không sửa payload của JWT cũ rồi tái sử dụng chữ ký.
- Nonce cần được quản lý theo server/endpoint và ngữ cảnh giao thức; không dùng nonce nhận từ một origin tùy ý cho server khác.
- Nonce có thể được xoay vòng; client cần cập nhật theo response mới nhất và xử lý retry có giới hạn.

Nonce không phải secret dùng thay access token và không chứng minh danh tính người dùng. Nó là challenge để ràng buộc thời điểm tạo proof với server.

## 8. ath: gắn proof với đúng access token

Khi DPoP proof được gửi cùng access token tới protected resource, claim ath là bắt buộc. Giá trị là Base64url encoding của SHA-256 hash trên biểu diễn ASCII của access token.

Quy trình:

1. Client có access token sẽ gửi trong Authorization header.
2. Client tính SHA-256 trên chuỗi ASCII của token.
3. Client mã hóa digest theo Base64url không padding.
4. Client đưa kết quả vào claim ath của proof.
5. RS tính lại giá trị từ access token nhận được và so sánh với ath.

ath ràng buộc proof với đúng access token. Nếu kẻ tấn công thay access token khác nhưng giữ nguyên proof, giá trị hash không khớp và request bị từ chối.

Ví dụ:

~~~text
access_token = <token-A>
ath = BASE64URL(SHA-256(ASCII(<token-A>)))
~~~

Không hash JSON đã decode, không hash payload JWT riêng lẻ và không hash chuỗi Authorization header có tiền tố DPoP. Giá trị được tính từ chính chuỗi access token được gửi trong request.

Ở token endpoint, proof dùng để chứng minh client đang giữ khóa khi yêu cầu token; không có access token được gửi tới resource để ràng buộc bằng ath. Khi gọi protected resource với access token, RS phải kiểm tra ath.

## 9. Ràng buộc access token với khóa: cnf.jkt

Khi AS phát hành DPoP-bound access token, token được ràng buộc với public key mà client đã dùng trong DPoP proof tại token endpoint. Với JWT access token, thông tin này thường được thể hiện trong claim cnf với thuộc tính jkt, là JWK thumbprint của public key.

Ví dụ payload rút gọn:

~~~json
{
  "iss": "https://identity.example.net",
  "aud": "orders-api",
  "scope": "orders.read",
  "cnf": {
    "jkt": "<thumbprint-of-client-public-key>"
  }
}
~~~

Khi RS nhận access token và proof:

1. Xác minh access token theo profile của issuer.
2. Lấy public JWK từ header DPoP proof và xác minh chữ ký proof.
3. Tính thumbprint của public JWK theo quy tắc chuẩn.
4. So sánh thumbprint với cnf.jkt trong access token.
5. Từ chối nếu public key trong proof không khớp khóa được ràng buộc với token.

Với opaque token, RS có thể nhận thông tin confirmation tương ứng qua introspection nếu AS hỗ trợ. RS không được bỏ qua key binding chỉ vì token là opaque.

cnf.jkt là bằng chứng token gắn với khóa, không thay thế kiểm tra htm, htu, iat, jti, nonce hoặc ath. Tất cả các kiểm tra phù hợp đều cần được thực hiện.

## 10. DPoP ở token endpoint

Client có thể gửi DPoP proof tới token endpoint khi yêu cầu access token. AS xác minh proof, lấy public key và ràng buộc access token được phát hành với key đó.

Request minh họa:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.net
Content-Type: application/x-www-form-urlencoded
DPoP: <signed-dpop-proof>

grant_type=authorization_code
&code=<authorization-code>
&redirect_uri=https%3A%2F%2Fapp.example.net%2Fcallback
&client_id=native-client
&code_verifier=<pkce-verifier>
~~~

DPoP proof ở token endpoint cần ràng buộc với method và URI của token endpoint. AS kiểm tra chữ ký, typ, alg, jwk, htm, htu, iat và nonce nếu AS yêu cầu. AS có thể trả DPoP-Nonce để client dùng trong proof tiếp theo.

Nếu AS cấp DPoP-bound access token, response có token_type là DPoP và token được gắn với public key tương ứng. Client phải giữ private key tương ứng để tạo proof cho các request tới RS.

Khi refresh token được dùng trong một flow có DPoP binding, client phải tuân theo yêu cầu proof của AS. Nếu refresh token được ràng buộc với key, đổi key hoặc mất private key có thể khiến client không thể tiếp tục refresh; cần có luồng đăng nhập lại hoặc reauthorization.

## 11. DPoP khi gọi protected resource

Khi gọi RS, client gửi access token theo scheme DPoP và một proof mới trong header DPoP:

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.net
Authorization: DPoP <dpop-bound-access-token>
DPoP: <fresh-proof-signed-by-bound-key>
~~~

RS phải xác minh cả token lẫn proof. Chỉ có access token hợp lệ là chưa đủ; chỉ có proof hợp lệ cũng chưa đủ nếu token thiếu quyền hoặc không dành cho API.

Quy trình xác minh điển hình:

1. Đọc access token và DPoP proof từ request.
2. Xác minh access token: chữ ký hoặc introspection, issuer, audience, thời hạn, scope và token profile.
3. Xác minh DPoP JWT: typ=dpop+jwt, thuật toán được cho phép, public JWK hợp lệ và chữ ký đúng.
4. Tính thumbprint của public JWK và so sánh với cnf.jkt.
5. So sánh htm với HTTP method nhận được.
6. Chuẩn hóa URI request và so sánh với htu.
7. Kiểm tra iat nằm trong cửa sổ thời gian chấp nhận.
8. Kiểm tra jti chưa được dùng trong replay cache.
9. Nếu server yêu cầu nonce, xác minh nonce.
10. Tính lại ath từ access token và so sánh.
11. Tiếp tục kiểm tra scope, subject, tenant và quyền trên resource cụ thể.

Nếu bất kỳ bước bắt buộc nào thất bại, RS từ chối request. Không được fallback sang Bearer chỉ vì client thiếu DPoP proof hoặc proof không hợp lệ; điều đó làm mất tác dụng sender constraint.

## 12. Chống phát lại: kết hợp nhiều lớp

DPoP dùng nhiều thành phần vì mỗi thành phần giải quyết một phần rủi ro:

| Thành phần | Rủi ro được giảm thiểu |
|---|---|
| htm | Proof bị dùng lại cho HTTP method khác. |
| htu | Proof bị chuyển sang endpoint/URI khác. |
| iat | Proof cũ bị sử dụng ngoài cửa sổ thời gian cho phép. |
| jti + replay cache | Cùng một proof bị gửi lại trong cửa sổ còn mới. |
| nonce | Proof phải được tạo sau challenge mới của server, giảm khả năng pre-generation/replay. |
| ath | Proof bị ghép với access token khác. |
| cnf.jkt | Access token bị dùng bởi bên không giữ private key đã ràng buộc. |

Không thành phần nào nên được coi là thay thế tất cả thành phần còn lại. Ví dụ, iat ngắn không ngăn replay trong vài giây; jti không có replay cache thì server không biết một proof đã được dùng; ath không chứng minh request gửi đến đúng URI; cnf.jkt không ràng buộc method.

### Replay cache

Replay cache lưu jti đã được chấp nhận trong khoảng thời gian proof có thể còn hợp lệ. TTL của cache phải bao phủ toàn bộ cửa sổ chấp nhận iat và clock skew. Nếu hệ thống có nhiều RS instance, việc phát hiện replay phải nhất quán trên phạm vi mà một proof có thể được gửi tới.

Key replay cache nên gắn với ngữ cảnh proof như issuer, public key thumbprint và jti, thay vì chỉ dùng jti toàn cục mà không có namespace. Thao tác check-and-insert phải atomic. Khi phát hiện trùng, từ chối request và ghi sự kiện bảo mật mà không ghi token hoặc proof đầy đủ.

### Nonce và retry

Khi RS trả use_dpop_nonce, client phải tạo một proof mới. Không gửi lại nguyên request có proof cũ. Nếu request có body hoặc thao tác không idempotent, client cần xử lý retry cẩn thận để không thực hiện nghiệp vụ hai lần. DPoP chống replay proof không tự bảo đảm request nghiệp vụ không bị lặp; API vẫn cần idempotency key hoặc cơ chế transaction phù hợp.

## 13. Thời gian, clock skew và cửa sổ chấp nhận

Client và server có thể lệch đồng hồ. Nếu cửa sổ quá ngắn, request hợp lệ có thể bị từ chối; nếu quá dài, proof bị chặn có thêm thời gian để phát lại.

Thiết kế cần:

- Đồng bộ đồng hồ server bằng nguồn thời gian đáng tin.
- Chọn cửa sổ iat ngắn phù hợp độ trễ mạng và đặc điểm client.
- Cho phép clock skew có giới hạn, không chấp nhận proof ở tương lai quá xa.
- Dùng jti replay cache trong toàn bộ cửa sổ chấp nhận.
- Có nonce cho endpoint hoặc giao dịch có rủi ro cao nếu AS/RS hỗ trợ.
- Theo dõi tỷ lệ lỗi do proof quá cũ hoặc lệch thời gian để điều chỉnh cấu hình.

Không đưa một giá trị thời gian cố định vào mọi hệ thống. Thời hạn proof, clock skew và TTL replay cache phải được cấu hình nhất quán và kiểm thử dưới điều kiện mạng thực tế.

## 14. Quản lý khóa DPoP ở client

Private key DPoP là căn cứ chứng minh client giữ khóa đã ràng buộc với token. Nếu private key bị sao chép, kẻ tấn công có thể tạo proof hợp lệ cùng access token bị đánh cắp.

Nguyên tắc quản lý:

- Tạo key pair bằng thư viện mật mã hoặc secure key API của nền tảng.
- Ưu tiên private key không export được khi thiết bị hỗ trợ và threat model yêu cầu.
- Lưu key handle/reference thay vì serialize private key ra file.
- Không ghi private key hoặc DPoP proof đầy đủ vào log.
- Gắn key với tài khoản, client và môi trường phù hợp; không dùng chung một key vô hạn cho mọi danh tính.
- Có quy trình rotate key và xử lý token cũ đã bind với key cũ.
- Khi key bị mất hoặc nghi ngờ bị lộ, yêu cầu reauthorization và thu hồi token liên quan theo khả năng AS.

DPoP key rotation không đơn giản là thay private key tại client. Access token cũ có cnf.jkt trỏ đến thumbprint key cũ; proof bằng key mới sẽ không khớp. Client cần lấy token mới được ràng buộc với key mới hoặc dùng quy trình được AS hỗ trợ.

## 15. DPoP không loại bỏ mọi rủi ro token

DPoP giảm nguy cơ sử dụng access token bị đánh cắp riêng lẻ, nhưng không phải giải pháp chống mọi kiểu chiếm đoạt:

- Nếu malware kiểm soát tiến trình ứng dụng, nó có thể yêu cầu ứng dụng ký proof hoặc lấy token khi token ở dạng plaintext.
- Nếu attacker kiểm soát thiết bị hoặc môi trường chạy, secure storage không bảo đảm request hợp lệ không bị lợi dụng.
- DPoP proof không mã hóa access token; token vẫn phải được bảo vệ qua TLS và không ghi log.
- DPoP không tự kiểm tra quyền trên resource; RS vẫn cần authorization.
- DPoP không chứng minh người dùng đã xác thực hoặc vừa đồng ý một giao dịch.
- DPoP không tự thay thế refresh token rotation, revocation, session management hoặc phát hiện hành vi bất thường.

Với các API cần ràng buộc ở tầng TLS và hệ thống có client certificate phù hợp, mTLS-bound access token là một lựa chọn sender-constrained khác. DPoP hoạt động ở tầng ứng dụng HTTP bằng proof JWT; hai cơ chế có cách triển khai và điều kiện vận hành khác nhau.

## 16. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng chung một DPoP proof cho nhiều request | Proof không còn ràng buộc duy nhất với method/URI/thời gian. | Tạo proof mới cho từng request. |
| Bỏ qua htm | Proof có thể bị dùng cho method khác. | So khớp method với request thực tế. |
| Chuẩn hóa htu không đúng quy tắc | Client và RS có thể xác minh khác nhau hoặc URI bị ràng buộc sai. | Chuẩn hóa URI theo RFC 9449; nhớ htu không chứa query/fragment. |
| Dựng htu từ forwarded header không tin cậy | Attacker có thể tác động URI mà server dùng để xác minh. | Chỉ tin proxy đã xác thực và chuẩn hóa public URI. |
| Cửa sổ iat quá rộng | Tăng thời gian proof bị chặn có thể replay. | Cửa sổ ngắn và clock skew có giới hạn. |
| Không kiểm tra jti đã dùng | Cùng proof có thể được gửi lại trong cửa sổ thời gian. | Replay cache với check-and-insert atomic. |
| Bỏ qua nonce khi server yêu cầu | Client có thể dùng proof không gắn với challenge mới. | Xử lý DPoP-Nonce và tạo proof mới. |
| Không kiểm tra ath | Proof có thể bị ghép với access token khác. | Tính SHA-256/Base64url từ đúng access token và so sánh. |
| Không đối chiếu cnf.jkt | Token có thể bị dùng với key không phải key đã bind. | So thumbprint public JWK trong proof với token confirmation. |
| Chấp nhận alg=none hoặc thuật toán đối xứng | Bỏ qua hoặc làm yếu xác minh chữ ký proof. | Chỉ cho phép thuật toán ký bất đối xứng đã cấu hình. |
| Fallback Bearer khi DPoP proof lỗi | Token sender-constrained bị hạ cấp thành bearer. | Từ chối request; không tự động bỏ ràng buộc. |
| Không chia sẻ replay cache giữa các node cần thiết | Một proof có thể được chấp nhận ở nhiều instance. | Dùng cache nhất quán hoặc định tuyến theo key/issuer phù hợp. |
| Ghi proof/token vào log | Credential và dữ liệu liên kết bị lộ. | Redact header, token, nonce và proof trong log/trace. |

## 17. Checklist xác minh DPoP proof

Trước khi chấp nhận request, RS/AS cần xác nhận:

- Header typ là dpop+jwt.
- alg là thuật toán bất đối xứng nằm trong allowlist.
- Header jwk chỉ chứa public key hợp lệ, không có private material.
- Chữ ký proof xác minh thành công bằng public JWK.
- Public key thumbprint khớp cnf.jkt của access token nếu request dùng DPoP-bound token.
- htm khớp method thực tế.
- htu khớp URI đã chuẩn hóa theo RFC 9449 và không chứa query/fragment.
- iat nằm trong cửa sổ thời gian cho phép.
- jti chưa xuất hiện trong replay cache và được ghi nhận atomic.
- nonce hợp lệ nếu server yêu cầu.
- ath có mặt khi proof đi cùng access token tới protected resource và khớp hash của token đó.
- Access token có issuer, audience, expiry, token type và scope hợp lệ.
- Không fallback sang Bearer nếu proof không hợp lệ.
- Có log sự kiện xác minh mà không ghi credential hoặc proof đầy đủ.

## 18. Nguyên tắc cần ghi nhớ

1. DPoP proof là JWT được ký bằng private key của client để chứng minh possession cho một HTTP request.
2. htm ràng buộc method; htu ràng buộc URI chuẩn hóa và không chứa query/fragment.
3. iat giới hạn tuổi proof; jti nhận diện proof riêng; cả hai cần phối hợp để chống replay.
4. nonce do server cấp giúp buộc client tạo proof sau challenge mới.
5. ath là Base64url(SHA-256(ASCII(access_token))) và bắt buộc khi proof được gửi cùng access token tới protected resource.
6. cnf.jkt trong access token ràng buộc token với thumbprint của public key DPoP.
7. RS phải xác minh token và proof; chữ ký proof hợp lệ không thay thế kiểm tra audience, scope và quyền resource.
8. Replay cache cần atomic và nhất quán trên các instance có thể nhận cùng proof.
9. Private key phải được bảo vệ; nếu key bị chiếm, sender constraint không còn ngăn được kẻ tấn công dùng token.
10. Không fallback sang Bearer khi proof lỗi; làm vậy sẽ phá vỡ chính sách sender-constrained.

DPoP bảo vệ access token bằng cách yêu cầu client chứng minh đang giữ khóa đã gắn với token và tạo proof riêng cho từng request. htm, htu, iat, jti, nonce và ath xác định request nào được chứng minh, vào thời điểm nào và với token nào. Cơ chế chỉ có hiệu quả khi AS ràng buộc token với đúng key, RS kiểm tra đầy đủ mọi claim và hệ thống có replay protection cùng quản lý khóa phù hợp.
