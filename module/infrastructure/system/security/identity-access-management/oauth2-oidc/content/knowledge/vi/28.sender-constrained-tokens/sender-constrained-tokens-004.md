# Confirmation claim và kiểm tra khóa gắn với token

Access token dạng bearer có một đặc điểm quan trọng: bất kỳ bên nào nắm được token đều có thể sử dụng token trong thời hạn và phạm vi quyền của nó. Nếu token bị lộ qua log, thiết bị, proxy hoặc một ứng dụng khác, kẻ tấn công có thể phát lại token từ một nơi khác.

Sender-constrained token giảm rủi ro này bằng cách ràng buộc token với một khóa hoặc chứng thư cụ thể. Khi sử dụng token, client phải chứng minh mình đang sở hữu khóa riêng tương ứng. Resource server xác minh cả access token lẫn bằng chứng sở hữu khóa trước khi xử lý yêu cầu.

Trong các chuẩn OAuth 2.0, **confirmation claim** có tên là \`cnf\`. Claim này mô tả thông tin xác nhận mà resource server dùng để biết token được ràng buộc với khóa nào. Hai cơ chế phổ biến là:

- **Mutual TLS (mTLS):** token được ràng buộc với chứng thư client; resource server kiểm tra chứng thư được trình bày trong TLS handshake.
- **Demonstrating Proof of Possession (DPoP):** client ký một proof JWT bằng khóa riêng; resource server kiểm tra chữ ký và đối chiếu khóa công khai với \`cnf\` trong token.

Bài học giải thích ý nghĩa của \`cnf\`, cách kiểm tra khóa gắn với access token, luồng phát hành và sử dụng token, cùng các yêu cầu vận hành để tránh biến sender constraint thành một kiểm tra hình thức.

Sau bài học, người học có thể:

- Giải thích vì sao bearer token có thể bị phát lại khi bị đánh cắp.
- Mô tả vai trò của confirmation claim \`cnf\` trong access token.
- Phân biệt thumbprint chứng thư mTLS với thumbprint JWK của DPoP.
- Trình bày cách authorization server ràng buộc token và resource server xác minh bằng chứng sở hữu khóa.
- Liệt kê các kiểm tra cần thiết đối với DPoP proof và chứng thư client.
- Thiết kế lưu trữ, xoay vòng và thu hồi khóa theo vòng đời thiết bị hoặc phiên.
- Nhận diện các lỗi như bỏ qua \`cnf\`, fallback về bearer hoặc tin header chứng thư do client tự gửi.

## 1. Vì sao cần ràng buộc token với người gửi?

Bearer access token được sử dụng theo nguyên tắc ai sở hữu token thì có thể trình token. Với request thông thường, client gửi:

~~~http
GET /api/accounts/4821 HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJhbGciOi...
~~~

API xác minh token, kiểm tra audience, thời hạn, scope và quyền trên tài nguyên. Nếu token hợp lệ, API có thể chấp nhận request. Nhưng token không tự chứng minh request đến từ thiết bị hoặc ứng dụng ban đầu.

Kẻ tấn công có thể lấy token qua một số con đường:

- Log ứng dụng hoặc log proxy vô tình ghi lại Authorization header.
- Mã độc hoặc ứng dụng khác đọc được vùng lưu trữ token.
- Token bị lộ trong công cụ chẩn đoán, crash report hoặc bản sao lưu.
- Một hệ thống trung gian bị xâm nhập và làm lộ token.
- Người dùng sao chép token vào môi trường không an toàn.

Nếu chỉ cần token, kẻ tấn công có thể phát lại nó từ một máy khác cho tới khi token hết hạn hoặc bị thu hồi. Ràng buộc người gửi bổ sung một điều kiện: bên gọi phải có khóa riêng hoặc chứng thư tương ứng với thông tin xác nhận được gắn vào token.

### 1.1. Bearer token và sender-constrained token

| Đặc điểm | Bearer token | Sender-constrained token |
|---|---|---|
| Điều kiện sử dụng | Có token hợp lệ | Có token hợp lệ và chứng minh sở hữu khóa được ràng buộc |
| Khi token bị đánh cắp | Có thể bị phát lại từ nơi khác | Token đơn lẻ thường không đủ để sử dụng |
| Bằng chứng bổ sung | Không yêu cầu | mTLS certificate hoặc DPoP proof |
| Yêu cầu với resource server | Xác minh token và quyền | Xác minh token, quyền và binding/proof |
| Rủi ro còn lại | Token bị sao chép và phát lại | Khóa riêng bị lộ, thiết bị bị chiếm quyền hoặc kiểm tra proof sai |

Sender constraint không biến token thành vô hại nếu bị lộ. Nếu kẻ tấn công chiếm được cả token lẫn khóa riêng, hoặc có thể yêu cầu ứng dụng bị xâm nhập ký proof thay mình, họ vẫn có thể sử dụng token. Mục tiêu là khiến việc đánh cắp riêng access token không đủ để truy cập.

## 2. Confirmation claim cnf

RFC 7800 định nghĩa confirmation claim \`cnf\` để biểu diễn thông tin xác nhận khóa hoặc chứng thư gắn với một JWT. Trong OAuth, claim này có thể xuất hiện trong access token JWT. Với opaque access token, resource server có thể nhận thông tin tương ứng từ introspection response đã được xác thực.

Một ví dụ token payload có binding DPoP:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-184",
  "aud": "accounts-api",
  "scope": "accounts:read",
  "exp": 1796400000,
  "cnf": {
    "jkt": "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
  }
}
~~~

Trong ví dụ này, \`cnf.jkt\` là JWK thumbprint của khóa công khai dùng cho DPoP. Resource server cần kiểm tra proof được ký bởi đúng khóa có thumbprint đó.

Một ví dụ khác cho mTLS certificate-bound access token:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "service-42",
  "aud": "payments-api",
  "scope": "payments:create",
  "exp": 1796400000,
  "cnf": {
    "x5t#S256": "W8n3k7xYqP0mV4aC2dE6fG9hJ1lN5rT8uB0cD3eF6gA"
  }
}
~~~

Trong trường hợp này, \`cnf.x5t#S256\` chứa thumbprint SHA-256 của chứng thư X.509 được gắn với token. Resource server so sánh giá trị này với thumbprint của chứng thư client được trình bày trong kết nối TLS.

Hai ví dụ trên minh họa hai phương thức confirmation khác nhau. Không được coi \`jkt\` và \`x5t#S256\` là hai tên khác nhau cho cùng một dữ liệu:

- \`jkt\`: thumbprint của một JSON Web Key, thường dùng trong DPoP.
- \`x5t#S256\`: thumbprint SHA-256 của chứng thư X.509, dùng trong certificate-bound token.

### 2.1. cnf không phải bằng chứng sở hữu khóa

\`cnf\` chỉ cho biết token được ràng buộc với khóa hoặc chứng thư nào. Nó không tự chứng minh bên gửi request hiện tại đang giữ khóa riêng.

Bằng chứng sở hữu được tạo ra khi request được gửi:

- Với mTLS, client thực hiện TLS handshake và chứng minh có khóa riêng tương ứng với chứng thư.
- Với DPoP, client tạo proof JWT và ký bằng khóa riêng; server xác minh chữ ký bằng khóa công khai.

Vì vậy, quy trình kiểm tra có hai phần:

1. Xác minh access token hoặc introspection result để tin cậy claim \`cnf\`.
2. Xác minh bằng chứng sở hữu khóa trong request và đối chiếu nó với thông tin trong \`cnf\`.

Nếu token thiếu \`cnf\` trong một endpoint yêu cầu sender constraint, hoặc proof không khớp, resource server phải từ chối. Không được tự suy ra khóa từ request body hay header do client tự khai báo.

### 2.2. Nguồn dữ liệu cnf phải đáng tin cậy

Resource server chỉ sử dụng \`cnf\` sau khi:

- Xác minh chữ ký access token JWT bằng khóa của issuer tin cậy, hoặc
- Gọi introspection endpoint đã cấu hình, xác thực kết nối và kiểm tra response theo hợp đồng.

Không tin claim \`cnf\` trong một JWT chỉ mới giải mã. Không tin một trường \`cnf\` do client gửi riêng trong JSON hoặc header. Nếu dùng gateway để kiểm tra token, việc chuyển tiếp kết quả xác minh xuống API phải qua kênh nội bộ được bảo vệ và chỉ chấp nhận thông tin do gateway tin cậy tạo ra.

## 3. Hai cách ràng buộc khóa phổ biến

### 3.1. mTLS certificate-bound access token

Với mTLS, client có chứng thư X.509 và khóa riêng tương ứng. Khi thiết lập kết nối TLS tới authorization server hoặc resource server, client trình bày chứng thư. Trong handshake, client chứng minh quyền sở hữu khóa riêng tương ứng.

Authorization server có thể gắn access token với thumbprint chứng thư. Resource server yêu cầu client trình bày chứng thư tương ứng khi sử dụng token.

Thông tin xác nhận thường có dạng:

~~~json
{
  "cnf": {
    "x5t#S256": "<base64url-encoded-sha256-certificate-thumbprint>"
  }
}
~~~

Quy trình kiểm tra tại resource server:

1. Nhận kết nối TLS có client certificate.
2. Xác minh chứng thư theo trust store và chính sách PKI: chuỗi chứng thư, thời hạn, mục đích sử dụng và trạng thái thu hồi theo yêu cầu.
3. Xác minh access token.
4. Lấy giá trị \`cnf.x5t#S256\` từ token đã xác minh hoặc introspection response.
5. Tính SHA-256 trên DER encoding của chứng thư được trình bày, rồi mã hóa kết quả bằng Base64URL không padding theo quy tắc thumbprint.
6. So sánh chính xác thumbprint tính được với giá trị trong \`cnf\`.
7. Chỉ tiếp tục kiểm tra scope, audience và quyền nghiệp vụ khi binding hợp lệ.

Chứng thư có thể hợp lệ về PKI nhưng không phải chứng thư đã được gắn với token. Ngược lại, một giá trị thumbprint trùng khớp cũng không thay thế việc kiểm tra chứng thư có được tin cậy, còn hạn và được phép dùng cho mục đích phù hợp hay không.

Với certificate-bound token, request HTTP thường vẫn dùng:

~~~http
Authorization: Bearer <access-token>
~~~

Bằng chứng sở hữu khóa được cung cấp ở tầng TLS thông qua client certificate. Điều này khác với DPoP, nơi client gửi một proof JWT ở tầng HTTP.

### 3.2. DPoP-bound access token

DPoP là cơ chế ở tầng ứng dụng được định nghĩa trong RFC 9449. Client tạo một cặp khóa bất đối xứng và giữ khóa riêng. Khi yêu cầu token hoặc gọi API, client tạo một DPoP proof JWT được ký bằng khóa riêng.

Authorization server ràng buộc access token với khóa công khai bằng cách đưa JWK thumbprint vào \`cnf.jkt\`. Khi resource server nhận token, nó kiểm tra proof và xác nhận khóa trong proof có thumbprint khớp với \`cnf.jkt\`.

Ví dụ payload của access token:

~~~json
{
  "iss": "https://identity.example.com",
  "aud": "orders-api",
  "scope": "orders:read",
  "cnf": {
    "jkt": "<thumbprint-of-dpop-public-jwk>"
  }
}
~~~

DPoP proof là một JWT riêng, không phải access token. Proof có header và claim riêng:

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<public-key-x>",
    "y": "<public-key-y>"
  }
}
~~~

Các claim trong proof thường gồm:

| Claim | Ý nghĩa |
|---|---|
| \`jti\` | Định danh duy nhất của proof, giúp phát hiện phát lại |
| \`htm\` | HTTP method của request, ví dụ GET hoặc POST |
| \`htu\` | HTTP URI đích theo quy tắc DPoP |
| \`iat\` | Thời điểm proof được tạo |
| \`ath\` | Hash của access token khi proof được gửi cùng token tới resource server |
| \`nonce\` | Giá trị nonce do server cung cấp nếu server yêu cầu |

Header \`jwk\` chứa khóa công khai, không chứa khóa riêng. Thuật toán phải là thuật toán chữ ký bất đối xứng được cho phép; server không được tin một thuật toán yếu hoặc thuật toán do token tự chọn ngoài allowlist.

Một request tới resource server có thể có dạng:

~~~http
GET /api/orders/42 HTTP/1.1
Host: api.example.com
Authorization: DPoP <access-token>
DPoP: <signed-dpop-proof-jwt>
~~~

Với access token ràng buộc DPoP, client dùng scheme \`DPoP\` trong Authorization header và gửi proof trong header \`DPoP\`. Không đổi sang scheme Bearer để bỏ qua việc gửi proof.

## 4. Resource server kiểm tra DPoP proof

Khi nhận request DPoP-bound, resource server phải kiểm tra đồng thời access token và proof. Chỉ kiểm tra một trong hai là không đủ.

### 4.1. Kiểm tra cấu trúc và chữ ký proof

Các bước cơ bản:

1. Đọc DPoP proof từ header \`DPoP\`.
2. Kiểm tra JWT header có \`typ=dpop+jwt\`.
3. Kiểm tra \`alg\` thuộc danh sách thuật toán bất đối xứng được cho phép.
4. Lấy public JWK từ header \`jwk\`, kiểm tra cấu trúc và không chấp nhận private key parameter.
5. Xác minh chữ ký proof bằng public JWK đó.
6. Tính JWK thumbprint theo RFC 7638.
7. So sánh thumbprint với \`cnf.jkt\` trong access token đã xác minh.

Nếu thumbprint không khớp, proof không chứng minh quyền sở hữu khóa đã ràng buộc với token. Resource server phải từ chối request.

### 4.2. Kiểm tra request được proof ràng buộc

Sau khi xác minh chữ ký, server kiểm tra các claim:

- \`htm\` phải khớp HTTP method thực tế.
- \`htu\` phải khớp URI đích theo quy tắc chuẩn hóa của DPoP, bao gồm scheme, host, port và path; không đưa query hoặc fragment vào phép so khớp theo quy tắc của chuẩn.
- \`iat\` phải nằm trong cửa sổ thời gian chấp nhận được.
- \`jti\` phải là định danh proof duy nhất; server cần lưu dấu proof đã dùng trong cửa sổ chống replay.
- \`ath\` phải khớp hash của access token đang được gửi khi proof được dùng tại resource server.
- \`nonce\`, nếu server yêu cầu, phải khớp nonce còn hiệu lực mà server đã cấp.

\`ath\` ràng buộc proof với chính access token đang dùng. Nếu không kiểm tra \`ath\`, proof hợp lệ có thể bị ghép với token khác trong một số tình huống. \`htm\` và \`htu\` ràng buộc proof với phương thức và URI đích; chúng không ký toàn bộ nội dung body của request.

### 4.3. Chống replay

DPoP proof có thể bị đánh cắp hoặc phát lại nếu hệ thống không kiểm soát thời gian và \`jti\`. Resource server nên:

- Giới hạn độ lệch thời gian cho \`iat\`.
- Từ chối proof quá cũ hoặc có thời điểm bất hợp lý trong tương lai.
- Duy trì cache chống replay cho các \`jti\` đã thấy trong cửa sổ chấp nhận.
- Ràng buộc cache theo khóa hoặc thumbprint và thời gian hợp lệ.
- Dùng nonce server khi mô hình rủi ro yêu cầu thêm khả năng chống replay.

Nonce giúp server yêu cầu proof mới gắn với một giá trị do server phát hành. Client cần xử lý nonce challenge và tạo proof mới. Nonce không thay thế việc kiểm tra chữ ký, \`jti\`, \`iat\`, \`htm\`, \`htu\` và \`ath\`.

### 4.4. Khi có proxy hoặc gateway

DPoP kiểm tra URI đích. Nếu request đi qua reverse proxy, gateway hoặc load balancer, resource server phải biết URI công khai mà client thực sự gọi. Không lấy tùy tiện \`X-Forwarded-Host\`, \`X-Forwarded-Proto\` từ request không tin cậy để tạo URI so sánh.

Chỉ sử dụng forwarded header khi chúng được proxy tin cậy ghi đè và đường truyền tới proxy được bảo vệ. Cấu hình canonical URI phải nhất quán giữa client, gateway và resource server; nếu không, proof hợp lệ có thể bị từ chối hoặc URI giả mạo có thể được chấp nhận.

## 5. Resource server kiểm tra mTLS binding

Với mTLS-bound token, client certificate xuất hiện trong TLS connection. Resource server kiểm tra chứng thư và đối chiếu thumbprint.

Một luồng đơn giản:

~~~mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization server
    participant RS as Resource server

    C->>AS: Token request qua mTLS + client certificate
    AS->>AS: Xác minh chứng thư và cấp token gắn thumbprint
    AS-->>C: Access token có cnf.x5t#S256
    C->>RS: HTTPS/mTLS + Authorization: Bearer token
    RS->>RS: Xác minh client certificate
    RS->>RS: Xác minh access token
    RS->>RS: So sánh certificate thumbprint với cnf
    RS->>RS: Kiểm tra audience, scope và quyền tài nguyên
    RS-->>C: Response API
~~~

Các bước kiểm tra cần phân biệt:

- **Xác minh TLS certificate:** chứng thư có chuỗi tin cậy, còn hạn, đúng mục đích và đáp ứng chính sách PKI không?
- **Xác minh possession:** TLS handshake có chứng minh bên kia giữ khóa riêng tương ứng không?
- **Xác minh token:** access token có chữ ký hoặc trạng thái hợp lệ, đúng issuer, audience và thời hạn không?
- **Xác minh binding:** thumbprint chứng thư trong TLS connection có khớp \`cnf.x5t#S256\` không?
- **Authorization:** token có scope và quyền trên tài nguyên được yêu cầu không?

Nếu TLS bị kết thúc tại load balancer, backend có thể không nhìn thấy client certificate trực tiếp. Khi đó cần thiết kế một ranh giới tin cậy rõ ràng:

- Gateway thực hiện mTLS và xác minh certificate.
- Gateway loại bỏ mọi header certificate do client bên ngoài tự gửi.
- Gateway chuyển kết quả xác minh qua kênh nội bộ được bảo vệ, hoặc tái thiết lập mTLS tới backend.
- Backend chỉ tin dữ liệu định danh chứng thư do gateway đã xác thực cung cấp.

Không được để client tự gửi header như \`X-Client-Cert\` rồi coi đó là bằng chứng mTLS. Nếu kẻ tấn công có thể đặt header này, toàn bộ binding có thể bị giả mạo.

## 6. Authorization server ràng buộc token như thế nào?

Sender constraint cần được thực hiện ngay trong quá trình cấp token. Nếu authorization server chỉ phát access token bearer thông thường rồi resource server tự yêu cầu thêm một khóa không được gắn với token, hai bên sẽ không có cách đáng tin để xác định khóa nào được phép sử dụng.

### 6.1. Với DPoP

1. Client tạo cặp khóa và giữ private key.
2. Client gửi authorization code hoặc refresh token tới token endpoint cùng DPoP proof.
3. Authorization server xác minh proof và lấy public JWK.
4. Authorization server tính JWK thumbprint và gắn giá trị đó vào \`cnf.jkt\` của access token.
5. Client dùng cùng private key để ký proof khi gọi resource server.

Nếu token endpoint trả access token DPoP-bound, response thường chỉ rõ token type là \`DPoP\`. Client phải giữ đúng private key tương ứng trong suốt thời gian sử dụng token.

### 6.2. Với mTLS

1. Client kết nối token endpoint bằng TLS có client certificate.
2. Authorization server xác minh chứng thư theo cấu hình tin cậy.
3. Khi cấp token certificate-bound, authorization server tính thumbprint của chứng thư và đưa vào \`cnf.x5t#S256\`.
4. Client gọi resource server qua TLS và trình bày chứng thư tương ứng.
5. Resource server so sánh thumbprint với claim trong token.

Việc xác thực OAuth client tại token endpoint và việc ràng buộc access token với chứng thư là hai khía cạnh có liên quan nhưng không nên tự động coi là một. Hệ thống cần cấu hình rõ chứng thư nào dùng để xác thực client, chứng thư nào được gắn vào token và chứng thư nào resource server phải yêu cầu.

### 6.3. Với opaque access token

Resource server không thể tự đọc claim từ opaque token. Nó gọi introspection endpoint bằng thông tin xác thực của resource server và kiểm tra response. Nếu authorization server trả \`cnf\`, resource server dùng dữ liệu đó để xác minh binding.

Introspection response cũng phải được bảo vệ. Không gọi endpoint do client tùy ý cung cấp, không tin response không xác thực và không cache lâu hơn chính sách cho phép. Nếu cache trạng thái token hoặc \`cnf\`, cần cân nhắc thời gian thu hồi và xoay vòng khóa.

## 7. Quản lý khóa và vòng đời thiết bị

Sender-constrained token chỉ có giá trị khi private key được bảo vệ tốt. Khóa nên được tạo riêng cho ứng dụng, thiết bị hoặc phiên theo kiến trúc; tránh dùng chung một khóa riêng cho nhiều người dùng hoặc nhiều cài đặt.

### 7.1. Lưu khóa riêng

Đối với DPoP trên thiết bị:

- Ưu tiên tạo khóa trong secure hardware hoặc keystore do hệ điều hành bảo vệ nếu nền tảng hỗ trợ.
- Đánh dấu khóa không thể xuất nếu có thể và phù hợp với yêu cầu.
- Giới hạn quyền truy cập khóa cho tiến trình hoặc ứng dụng cần dùng.
- Tránh xuất private key thành file hoặc lưu trong cấu hình, log hay backup thông thường.
- Đánh giá khả năng dùng khóa sau khi thiết bị khóa, khởi động lại hoặc thay đổi trạng thái sinh trắc học.

Đối với mTLS, private key của client certificate cũng cần được bảo vệ tương tự. Việc triển khai certificate provisioning, gia hạn và thu hồi cần có quy trình quản trị khóa và PKI.

Secure hardware làm tăng khả năng bảo vệ khóa nhưng không bảo đảm tuyệt đối. Nếu ứng dụng hoặc thiết bị bị kiểm soát, kẻ tấn công có thể cố gọi chức năng ký thay ứng dụng mà không cần trích xuất khóa.

### 7.2. Xoay vòng và thay thế khóa

Khi khóa bị xoay vòng, token đã ràng buộc với khóa cũ không tự động chuyển sang khóa mới. Cần thực hiện quy trình phù hợp:

1. Tạo khóa mới và xác minh khả năng sử dụng.
2. Yêu cầu authorization server cấp token mới gắn với khóa mới theo cơ chế hỗ trợ.
3. Chuyển ứng dụng sang token mới.
4. Thu hồi token hoặc binding cũ khi không còn cần thiết.
5. Xóa khóa cũ theo chính sách và giữ audit event cần thiết.

Nếu chứng thư mTLS được gia hạn, cần bảo đảm token mới được gắn với thumbprint chứng thư mới. Token cũ có thể tiếp tục yêu cầu chứng thư cũ cho tới khi hết hạn hoặc bị thu hồi. Không tự thay thế chứng thư ở phía client rồi kỳ vọng token cũ vẫn hợp lệ.

### 7.3. Mất thiết bị hoặc nghi ngờ khóa bị lộ

Khi thiết bị mất hoặc khóa có dấu hiệu bị chiếm quyền:

- Thu hồi refresh token, grant hoặc phiên liên quan ở authorization server.
- Thu hồi chứng thư nếu dùng PKI và có cơ chế phù hợp.
- Ngừng cấp token mới gắn với khóa bị nghi ngờ.
- Xem xét thu hồi access token hoặc giảm thời hạn token.
- Xóa credential cục bộ khi ứng dụng còn có thể thực hiện.
- Yêu cầu xác thực lại và tạo binding mới trên thiết bị tin cậy.

Không chỉ xóa token khỏi thiết bị rồi cho rằng khóa hoặc token đã bị sao chép ở nơi khác cũng biến mất. Thu hồi phía server và quản lý vòng đời chứng thư/khóa là phần thiết yếu.

## 8. Những giới hạn và rủi ro còn lại

Sender constraint giảm khả năng dùng token bị đánh cắp riêng lẻ, nhưng không thay thế các lớp bảo mật khác.

**Thiết bị bị chiếm quyền:** Malware có thể đọc token, gọi ứng dụng ký DPoP proof hoặc điều khiển tiến trình đang dùng khóa. Secure hardware giảm khả năng trích xuất khóa nhưng không ngăn mọi hình thức lạm dụng chức năng ký.

**Khóa và token cùng bị lộ:** Nếu attacker lấy được cả hai, binding không còn ngăn được việc sử dụng. Cần phát hiện hành vi bất thường, giới hạn thời hạn và thu hồi.

**Kiểm tra proof thiếu:** Nếu server chỉ kiểm tra chữ ký DPoP nhưng bỏ qua thumbprint, \`ath\`, URI hoặc replay cache, proof có thể bị dùng sai ngữ cảnh.

**Fallback về bearer:** Nếu endpoint chấp nhận token ràng buộc khóa mà không cần proof hoặc certificate, attacker có thể bỏ qua lớp bảo vệ. Không được âm thầm chuyển sang Bearer khi proof không hợp lệ.

**Proxy không đáng tin:** Header chuyển tiếp chứng thư hoặc URI do client tự đặt có thể làm sai kết quả xác minh. Ranh giới tin cậy và cấu hình proxy phải được kiểm soát.

**Sai khác đồng hồ:** DPoP kiểm tra \`iat\` nên đồng hồ lệch có thể làm request hợp lệ bị từ chối hoặc cửa sổ replay quá rộng. Cần đồng bộ thời gian và đặt clock skew có giới hạn.

**TLS không được bảo vệ:** DPoP không thay thế TLS. Token, proof và dữ liệu request vẫn cần được bảo vệ trên đường truyền.

**Authorization sai:** Binding đúng chỉ chứng minh người gửi có khóa tương ứng. API vẫn phải kiểm tra issuer, audience, scope, tenant và quyền trên từng tài nguyên.

## 9. So sánh mTLS và DPoP

| Tiêu chí | mTLS certificate-bound token | DPoP-bound token |
|---|---|---|
| Bằng chứng sở hữu | Client certificate trong TLS handshake | JWT proof được ký bằng private key |
| Thông tin binding | \`cnf.x5t#S256\` | \`cnf.jkt\` |
| Định danh được so sánh | SHA-256 thumbprint của chứng thư X.509 | JWK thumbprint của public key |
| Tầng hoạt động | TLS transport | HTTP/application |
| Header khi gọi API | Thường dùng \`Authorization: Bearer\` và mTLS | \`Authorization: DPoP\` cùng header \`DPoP\` |
| Vận hành | Cần PKI, cấp phát và quản lý certificate | Cần quản lý key, proof, nonce và replay cache |
| Hạ tầng | Phù hợp khi hệ thống kiểm soát được TLS client authentication | Hữu ích cho public client và môi trường không dễ triển khai mTLS |
| Rủi ro chính | Lộ private key/certificate hoặc cấu hình proxy sai | Lộ private key, proof replay hoặc xác minh proof thiếu |

Lựa chọn phụ thuộc vào client và hạ tầng:

- Dịch vụ backend hoặc môi trường doanh nghiệp kiểm soát PKI và TLS có thể phù hợp với mTLS.
- Ứng dụng native hoặc public client có thể dùng DPoP nếu có khả năng giữ private key và ký proof an toàn.
- Hệ thống có nhiều loại client có thể hỗ trợ cả hai, nhưng cần quy định rõ token được ràng buộc theo phương thức nào và resource server phải kiểm tra ra sao.

Không được suy ra rằng DPoP luôn an toàn hơn mTLS hoặc ngược lại. Chất lượng triển khai, bảo vệ khóa, kiểm soát replay và cấu hình hạ tầng mới quyết định hiệu quả thực tế.

## 10. Những lỗi triển khai thường gặp

### Chỉ giải mã token để đọc cnf

**Lỗi:** API giải mã JWT, đọc \`cnf.jkt\` rồi tin khóa được chỉ định.

**Rủi ro:** Attacker có thể sửa payload hoặc thay token để đưa vào khóa do họ kiểm soát.

**Cách sửa:** Xác minh chữ ký JWT và các claim chuẩn trước khi sử dụng \`cnf\`; với opaque token, dùng introspection đã xác thực.

### Kiểm tra proof nhưng không so sánh thumbprint

**Lỗi:** DPoP proof có chữ ký hợp lệ nên API chấp nhận mà không so sánh public key với \`cnf.jkt\`.

**Rủi ro:** Một khóa bất kỳ có thể tạo proof hợp lệ cho token không thuộc khóa đó.

**Cách sửa:** Tính JWK thumbprint của public key trong proof và so sánh chính xác với \`cnf.jkt\`.

### Không kiểm tra ath hoặc URI

**Lỗi:** API xác minh chữ ký proof nhưng bỏ qua \`ath\`, \`htm\` hoặc \`htu\`.

**Rủi ro:** Proof có thể bị ghép với access token khác hoặc dùng trong request khác.

**Cách sửa:** Kiểm tra hash access token, method và URI theo quy tắc DPoP; đồng thời kiểm tra thời gian, jti và nonce khi áp dụng.

### Không lưu dấu jti đã dùng

**Lỗi:** Server chỉ kiểm tra \`iat\` nhưng không có replay cache.

**Rủi ro:** Kẻ tấn công có thể phát lại proof trong cửa sổ thời gian còn hợp lệ.

**Cách sửa:** Dùng \`jti\` duy nhất và lưu dấu proof đã sử dụng trong cửa sổ chấp nhận, có phối hợp giữa các instance resource server.

### Chỉ kiểm tra chứng thư có thumbprint khớp

**Lỗi:** API so sánh thumbprint nhưng không xác minh chain, thời hạn hoặc trạng thái chứng thư.

**Rủi ro:** Chứng thư không được tin cậy hoặc đã hết hạn có thể được chấp nhận nếu dữ liệu binding bị xử lý sai.

**Cách sửa:** Thực hiện xác minh PKI và TLS client authentication đầy đủ, sau đó mới so sánh \`cnf.x5t#S256\`.

### Tin header certificate từ client

**Lỗi:** Backend nhận \`X-Client-Cert\` từ mọi request và coi đó là chứng thư đã xác minh.

**Rủi ro:** Client có thể tự tạo header để giả mạo danh tính chứng thư.

**Cách sửa:** Chỉ tin thông tin do gateway mTLS đáng tin cậy tạo, sau khi gateway loại bỏ header cùng tên từ phía ngoài và truyền qua kênh nội bộ bảo vệ.

### Chấp nhận bearer khi proof thất bại

**Lỗi:** Nếu DPoP proof bị thiếu hoặc sai, API thử lại cùng token như Bearer.

**Rủi ro:** Kẻ tấn công chỉ cần lấy token là bỏ qua sender constraint.

**Cách sửa:** Token đã ràng buộc DPoP phải yêu cầu proof hợp lệ. Token mTLS phải yêu cầu certificate tương ứng. Không downgrade cơ chế.

### Dùng chung khóa cho nhiều thiết bị

**Lỗi:** Một private key DPoP hoặc certificate được cài trên tất cả thiết bị.

**Rủi ro:** Một thiết bị bị xâm nhập có thể làm lộ khóa của toàn bộ người dùng và khiến thu hồi theo thiết bị khó khăn.

**Cách sửa:** Tạo khóa riêng theo thiết bị, cài đặt hoặc phiên theo mô hình quản trị; quản lý thu hồi và xoay vòng độc lập.

## 11. Checklist kiểm tra sender-constrained token

| Khu vực | Câu hỏi kiểm tra |
|---|---|
| Token validation | Token đã được xác minh chữ ký hoặc introspection trước khi đọc cnf chưa? |
| Binding type | Hệ thống biết token dùng DPoP hay mTLS và không nhầm jkt với x5t#S256 chứ? |
| DPoP signature | Proof có typ, alg và chữ ký hợp lệ không? |
| DPoP binding | Thumbprint public JWK có khớp cnf.jkt không? |
| DPoP request | htm, htu, iat, jti, ath và nonce có được kiểm tra theo yêu cầu không? |
| Replay | Có replay cache chia sẻ giữa các instance cần thiết không? |
| mTLS certificate | Certificate chain, thời hạn, usage và trạng thái thu hồi có được xác minh không? |
| mTLS binding | Thumbprint certificate có khớp cnf.x5t#S256 không? |
| Proxy | Header chuyển tiếp certificate và URI chỉ được tin từ proxy đã xác thực không? |
| Key storage | Private key có được bảo vệ bằng keystore hoặc HSM phù hợp không? |
| Lifecycle | Có quy trình rotate, revoke và xử lý mất thiết bị không? |
| Failure handling | Thiếu hoặc sai proof/binding có bị từ chối mà không fallback về bearer không? |
| Authorization | Sau binding, API vẫn kiểm tra audience, scope và quyền trên tài nguyên không? |
| Observability | Log có loại bỏ token, private key, proof nhạy cảm và certificate material không? |

Các kiểm thử bảo mật nên gồm:

1. Access token bị sửa claim \`cnf\` hoặc chữ ký không hợp lệ.
2. DPoP proof ký bằng khóa khác với \`cnf.jkt\`.
3. DPoP proof có \`htm\` hoặc \`htu\` không khớp request.
4. \`ath\` không khớp access token đang gửi.
5. \`jti\` đã được dùng trước đó hoặc \`iat\` nằm ngoài cửa sổ cho phép.
6. Nonce sai, thiếu hoặc đã hết hiệu lực khi server yêu cầu nonce.
7. mTLS certificate khác thumbprint trong \`cnf.x5t#S256\`.
8. Chứng thư hết hạn, không tin cậy hoặc bị thu hồi.
9. Gateway nhận header certificate giả từ client bên ngoài.
10. Token sender-constrained bị gửi không có proof/certificate và không được fallback sang Bearer.
11. Khóa được xoay vòng nhưng token cũ vẫn gắn với khóa cũ.
12. Resource server chạy nhiều instance nhưng replay cache không nhất quán.

## 12. Tình huống thực tế

Một ứng dụng quản lý đơn hàng dùng access token bearer để gọi API. Trong một lần xử lý sự cố, nhóm phát hiện Authorization header xuất hiện trong log của một proxy. Token vẫn còn hạn và có scope đọc dữ liệu khách hàng. Người có được log có thể thử dùng token từ máy khác.

Nhóm chuyển sang DPoP-bound access token. Ứng dụng tạo một cặp khóa riêng trên thiết bị, gửi proof tới token endpoint và nhận access token có \`cnf.jkt\` tương ứng. Mỗi lần gọi API, ứng dụng tạo DPoP proof mới, ràng buộc với method, URI và access token.

Resource server xác minh access token, kiểm tra chữ ký proof, tính thumbprint của JWK và đối chiếu với \`cnf.jkt\`. Server cũng kiểm tra \`htm\`, \`htu\`, \`iat\`, \`jti\`, \`ath\` và nonce theo chính sách. Khi nhóm thử gửi token đã đánh cắp mà không có private key, request bị từ chối. Khi proof bị phát lại, replay cache phát hiện \`jti\` đã dùng.

Trong một hệ thống backend khác, nhóm dùng mTLS certificate-bound token. Token được gắn với thumbprint của client certificate. API chỉ chấp nhận token khi TLS connection trình bày đúng chứng thư đã được xác minh. Một token bị sao chép sang máy không có private key tương ứng không thể được sử dụng thành công.

Hai cơ chế giải quyết cùng mục tiêu bằng hai loại bằng chứng khác nhau. Nhóm vẫn giữ thời hạn token hợp lý, bảo vệ khóa, quản lý thu hồi và kiểm tra quyền nghiệp vụ ở API. Sender constraint bổ sung bằng chứng sở hữu khóa vào quá trình sử dụng token; nó không thay thế các quyết định authorization.

## 13. Tự kiểm tra

**Tình huống 1:** Access token có \`cnf.jkt\` nghĩa là resource server có thể chấp nhận request mà không cần DPoP proof không?

Không. \`cnf.jkt\` chỉ xác định khóa công khai được gắn với token. Client vẫn phải chứng minh sở hữu khóa riêng bằng proof hợp lệ, và resource server phải đối chiếu thumbprint.

**Tình huống 2:** DPoP proof có chữ ký hợp lệ nhưng được ký bằng khóa khác với khóa trong \`cnf.jkt\`. Có chấp nhận request không?

Không. Proof chứng minh sở hữu một khóa, nhưng đó không phải khóa đã ràng buộc với access token. Resource server phải từ chối.

**Tình huống 3:** Một mTLS certificate có thumbprint trùng với \`cnf.x5t#S256\`, nhưng certificate chain không được tin cậy. Có chấp nhận không?

Không. Binding thumbprint không thay thế xác minh PKI. Chứng thư phải được xác minh theo trust store, thời hạn, mục đích và chính sách thu hồi.

**Tình huống 4:** Một DPoP proof được ký đúng, có \`iat\` hợp lệ nhưng \`jti\` đã xuất hiện trong replay cache. Server nên làm gì?

Từ chối proof vì nó đã được sử dụng. Mỗi proof cần có định danh duy nhất và server phải chống phát lại trong cửa sổ thời gian chấp nhận.

**Tình huống 5:** Một API nhận token DPoP-bound nhưng header DPoP bị thiếu. Có thể thử xác thực token như Bearer để tăng khả năng tương thích không?

Không. Làm vậy sẽ vô hiệu hóa sender constraint. API phải từ chối request thiếu bằng chứng sở hữu khóa theo cơ chế mà token yêu cầu.

## 14. Nguyên tắc cần ghi nhớ

- \`cnf\` cho biết khóa hoặc chứng thư được ràng buộc với token; nó không tự chứng minh quyền sở hữu khóa.
- Resource server phải xác minh token trước khi tin \`cnf\`.
- Với DPoP, \`cnf.jkt\` phải khớp JWK thumbprint của public key trong proof đã xác minh.
- Với mTLS, \`cnf.x5t#S256\` phải khớp thumbprint của client certificate được xác minh trong TLS.
- DPoP cần kiểm tra chữ ký, method, URI, thời gian, jti, ath và nonce khi áp dụng.
- mTLS cần xác minh certificate chain, mục đích, thời hạn, trạng thái và bằng chứng sở hữu private key.
- Không fallback sender-constrained token về Bearer khi proof hoặc certificate không hợp lệ.
- Bảo vệ private key, quản lý xoay vòng và thu hồi, rồi tiếp tục kiểm tra audience, scope và quyền nghiệp vụ ở API.

