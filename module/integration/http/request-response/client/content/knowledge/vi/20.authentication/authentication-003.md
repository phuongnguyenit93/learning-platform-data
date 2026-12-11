# Bearer token và phân biệt access token với thông tin đăng nhập

Một dịch vụ tích hợp cần gọi API tồn kho của đối tác. Nhóm phát triển có thể nhận được **client ID**, **client secret**, một tài khoản dịch vụ và tài liệu yêu cầu gửi **Authorization: Bearer ...**. Nếu lấy client secret gắn thẳng vào header Bearer, coi ID token là access token hoặc lưu access token vào log để gỡ lỗi, hệ thống sẽ dễ thất bại và có thể lộ quyền truy cập. Một lỗi khác là lấy **401 Unauthorized** làm tín hiệu để liên tục đăng nhập lại và retry, gây bão yêu cầu lên máy chủ xác thực.

Bài học thuộc chương **Xác thực** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Phạm vi module là thiết kế HTTP client tin cậy cho tích hợp dịch vụ, từ URI, header, phương thức, phản hồi đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử những tình huống mạng bất thường. Trọng tâm của bài là **Bearer token**, **access token** và sự khác biệt giữa những giá trị dùng để **chứng minh danh tính hoặc xin cấp quyền** với giá trị dùng để **truy cập API được bảo vệ**.

Sau bài học, bạn có thể:

1. Giải thích Bearer authentication trên HTTP, cơ chế **Authorization: Bearer**, và vì sao người có token có thể sử dụng token theo phạm vi được cấp.
2. Phân biệt **username/password, client ID/client secret, access token, refresh token, ID token, API key, cookie phiên** và sender-constrained token.
3. Hiểu **OAuth 2.0 roles**, token endpoint, resource server, access token scopes/audience/expiry và hai mô hình cấp token thường gặp.
4. Phân biệt access token định dạng **opaque** với **JWT**, và trách nhiệm của HTTP client so với resource server.
5. Gắn Bearer token vào request đúng cách bằng **JDK HttpClient**, **Spring RestClient**, **WebClient** và **OkHttp** mà không làm rò token sang host khác.
6. Thiết kế token provider, cache, expiry skew, xử lý concurrency và refresh/reacquire an toàn.
7. Xử lý **401, 403, WWW-Authenticate** và retry có giới hạn, không biến lỗi quyền truy cập thành vòng lặp.
8. Kiểm thử header, scope isolation, token rotation, redirects, logs và các tình huống mạng lỗi bằng server giả lập.

> **Phiên bản ví dụ:** Java 17+, Spring Framework 6.x, Spring Security OAuth2 Client/Resource Server khi cần, Reactor Core và API phổ biến của OkHttp. Các tên package/bean và behavior tự động phụ thuộc phiên bản Spring Boot/Security/BOM; kiểm tra JavaDoc thực tế trước khi ghép vào dự án. Mọi token, client ID, secret và tên miền trong ví dụ đều là **giá trị giả**, không phải thông tin đăng nhập thực.

## 1. Bản chất của Bearer token: ai cầm token thì có thể dùng nó

Theo mô hình Bearer của OAuth 2.0, một client gửi **access token** cùng HTTP request tới **resource server**. Nếu token hợp lệ và được phép truy cập tài nguyên tương ứng, server xử lý request.

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer eyJ...example...not-a-real-token
~~~

**Authorization** là header HTTP chuẩn; **Bearer** là authentication scheme, được theo sau bởi token. Một số parser chấp nhận tên scheme không phân biệt hoa thường theo HTTP authentication semantics, nhưng để tương thích và dễ đọc, hãy gửi đúng dạng **Bearer** và **một dấu cách** giữa scheme và token.

Bearer có nghĩa là **việc sở hữu token hợp lệ có thể đủ để sử dụng quyền mà token cấp**, không cần chứng minh người gọi giữ khóa riêng khác. Vì vậy, một access token có hiệu lực thường phải được bảo vệ gần như mật khẩu trong suốt thời gian token còn hợp lệ.

### 1.1. Luồng hoạt động tối giản

~~~mermaid
sequenceDiagram
    participant App as HTTP client ứng dụng
    participant Auth as Authorization server
    participant API as Resource server
    App->>Auth: Yêu cầu cấp access token với grant và client authentication phù hợp
    Auth-->>App: access_token, token_type=Bearer, expires_in, scope...
    App->>API: GET /v1/inventory với Authorization: Bearer ACCESS_TOKEN
    API->>API: Kiểm tra token, issuer/audience/expiry/scope theo thiết kế
    API-->>App: 200 JSON hoặc HTTP challenge/error
~~~

Luồng trên có hai chặng riêng:

- **Lấy token**: client giao tiếp với **authorization server/token endpoint** theo OAuth grant phù hợp.
- **Dùng token**: client gửi **access token** tới **resource server/API endpoint**.

Không dùng cùng một header hoặc cùng một secret cho cả hai chặng chỉ vì chúng đều dùng HTTPS. Cách client xác thực với token endpoint có thể là **HTTP Basic**, **private_key_jwt**, **mTLS** hoặc cơ chế khác do server hỗ trợ; API thường đòi **Bearer access token**.

### 1.2. Bearer token chính là một loại credential

Cần hiểu chính xác câu “access token khác thông tin đăng nhập”:

- **Access token không phải username/password hay client secret** đã được dùng để xin token.
- Nhưng **access token cũng là thông tin xác thực/ủy quyền nhạy cảm (credential)** khi được gửi tới API; bất kỳ bên nào sở hữu một Bearer token còn hợp lệ có thể khai thác quyền tương ứng.
- Access token thường có **scope, audience và thời hạn**, nên không nhất thiết cho toàn bộ quyền của tài khoản.
- Client không cần và không nên gửi lại mật khẩu người dùng trong mỗi API request khi API đã yêu cầu Bearer token.

Do đó, đừng coi access token là “dữ liệu vô hại vì không phải mật khẩu”. Bảo vệ token trong bộ nhớ, HTTP headers, tracing, logs, crash dumps và test fixtures.

### 1.3. Authentication và authorization khác nhau

**Authentication (xác thực)** xác định hoặc kiểm tra thực thể đang tương tác theo một cơ chế tin cậy. **Authorization (phân quyền/ủy quyền)** xác định thực thể đó có thể thực hiện thao tác nào. OAuth chủ yếu là một **khung ủy quyền**. OIDC bổ sung lớp xác thực danh tính, trong đó **ID token** có vai trò khác access token.

Resource server nhận một Bearer token rồi quyết định cho hay từ chối truy cập dựa trên **issuer, audience, scope, thời gian, token state, policy tài nguyên**. Có token hợp lệ không có nghĩa người gọi được làm mọi việc.

## 2. Phân biệt các loại credential và token

| Loại giá trị | Mục đích chính | Gửi tới đâu? | Có dùng làm Bearer access token cho API không? |
| --- | --- | --- | --- |
| **Username + password** | Chứng minh bí mật của tài khoản theo hệ thống đăng nhập. | Giao diện/identity provider theo flow cho phép. | **Không** thay thế access token một cách tùy tiện. |
| **Client ID** | Định danh ứng dụng OAuth client; nhiều trường hợp là thông tin công khai. | Authorization/token endpoints. | **Không.** |
| **Client secret** | Bí mật xác thực **confidential client** với authorization server. | Token endpoint theo client authentication method. | **Không.** Không gửi secret cho resource API dưới tên Bearer. |
| **Access token** | Cấp khả năng truy cập tài nguyên/API trong phạm vi được ủy quyền. | Resource server đúng audience và contract. | **Có**, nếu token_type là Bearer và API yêu cầu Bearer. |
| **Refresh token** | Xin access token mới theo chính sách authorization server. | Token endpoint. | **Không.** Không gửi tới resource server. |
| **ID token (OIDC)** | Truyền thông tin về sự kiện xác thực/người dùng cho OIDC relying party/client. | OIDC client đúng audience. | **Không** dùng thay access token cho API. |
| **API key** | Định danh/kiểm soát quyền truy cập theo contract riêng của provider. | Header/query theo tài liệu API, ưu tiên header. | **Không mặc nhiên**; chỉ khi provider thật sự định nghĩa vậy. |
| **Session cookie** | Liên kết trình duyệt với phiên máy chủ. | Domain/path của phiên cookie, theo cookie policy. | Không đồng nghĩa OAuth Bearer token. |
| **mTLS client certificate/private key** | Chứng minh quyền sở hữu khóa trong TLS/client authentication. | TLS handshake/token endpoint/API tùy contract. | Không phải Bearer string; có thể ràng buộc token với certificate. |
| **DPoP-bound access token** | Access token có ràng buộc với khóa chứng minh quyền sở hữu. | Resource server với DPoP proof theo RFC. | Không sử dụng như Bearer thuần; dùng cơ chế DPoP phù hợp. |

### 2.1. Client ID không phải mật khẩu

Nhiều ứng dụng front-end hoặc mobile là **public clients**, không thể bảo đảm giữ bí mật client secret trong bản phân phối tới người dùng. **Client ID** thông thường chỉ dùng để định danh một client registration; lộ client ID **không tương đương** lộ client secret.

Ngược lại, một **client secret** đặt trong JavaScript bundle, mobile APK hoặc code repository không còn là bí mật đáng tin cậy. Với public client, dùng flow được thiết kế cho môi trường đó, phổ biến là **authorization code với PKCE**, không cố giấu một secret trong mã ứng dụng.

### 2.2. Refresh token không phải access token “sống lâu”

Refresh token thường có giá trị đổi lấy access token mới và có thể có chính sách rotation/revocation riêng. Nó **không được** gửi tới inventory API dưới dạng Authorization: Bearer chỉ vì cùng có vẻ là chuỗi ngẫu nhiên.

Refresh token thường đòi mức bảo vệ nghiêm ngặt hơn vì có thể giúp tiếp tục nhận tokens trong thời gian dài. Một số grant/client không được cấp refresh token, ví dụ **client credentials** thường chỉ nhận access token và xin lại token mới bằng client authentication khi hết hạn.

### 2.3. ID token không dùng để gọi resource API

OIDC ID token thường có **audience hướng tới OIDC client** và các claims chứng minh phiên xác thực người dùng. Một resource server cần **access token dành cho API**, được kiểm tra với audience, issuer, scope và các quy tắc riêng. Nếu API chấp nhận ID token chỉ vì cả hai là JWT có chữ ký, đó là lỗi nhầm loại token.

**JWT chỉ là định dạng**, không cho biết token đó là access token, ID token hay một loại assertion khác. Mục đích sử dụng phải được xác định theo **protocol, token type, issuer, audience và contract**.

### 2.4. API key và Bearer token đôi khi trông giống nhau

Một provider có thể yêu cầu:

~~~http
GET /v1/items HTTP/1.1
Host: api.example.com
X-API-Key: example-key-not-real
~~~

Provider khác yêu cầu:

~~~http
GET /v1/items HTTP/1.1
Host: api.example.com
Authorization: Bearer example-access-token-not-real
~~~

Không có quy tắc chung rằng “chuỗi dài” chắc chắn là Bearer access token. Đọc **security scheme** trong OpenAPI/tài liệu API và phân biệt **API key**, **HTTP Basic**, **OAuth 2.0**, **OpenID Connect** và cơ chế chữ ký request.

## 3. OAuth 2.0: ai cấp token, ai sử dụng token?

Các role OAuth 2.0 thường gồm:

| Vai trò | Trách nhiệm |
| --- | --- |
| **Resource owner** | Chủ thể có quyền trên tài nguyên; thường là người dùng nhưng không phải mọi flow đều có thao tác người dùng tương tác. |
| **Client** | Ứng dụng muốn truy cập tài nguyên được bảo vệ. |
| **Authorization server** | Xác thực/ủy quyền theo flow và cấp access token. |
| **Resource server** | API giữ dữ liệu và kiểm tra token khi có request. |

Trong tích hợp backend-to-backend, ứng dụng đặt hàng có thể là **OAuth client**, inventory API là **resource server**, identity provider là **authorization server**.

### 3.1. Client credentials grant cho machine-to-machine

Khi dịch vụ backend cần gọi API bằng quyền của chính ứng dụng, nhiều hệ thống dùng **client credentials grant**. Ví dụ minh họa chặng token request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic BASE64_OF_CLIENT_ID_COLON_SECRET

grant_type=client_credentials&scope=inventory.read
~~~

Đây là hình thức client authentication **theo HTTP Basic** mà token endpoint có thể hỗ trợ; một số provider yêu cầu cơ chế khác. **BASE64 không phải mã hóa bảo mật**, do đó toàn bộ chặng phải dùng TLS đúng chuẩn, và cặp ID/secret phải lấy từ secret store chứ không nhúng thẳng vào mã nguồn.

Ví dụ token response:

~~~json
{
  "access_token": "example-access-token-not-real",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "inventory.read"
}
~~~

Các trường có trong response tùy provider và OAuth contract. **expires_in** thường là thời lượng giây từ lúc cấp token; client có thể dùng nó cùng thời điểm nhận để tính expiry dự kiến. Đừng suy đoán rằng token chắc chắn là JWT, và đừng kỳ vọng luôn có refresh_token với client credentials.

Tiếp theo client dùng **access_token**:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer example-access-token-not-real
Accept: application/json
~~~

### 3.2. Authorization code + PKCE khi người dùng cấp quyền

Khi ứng dụng cần quyền truy cập API **nhân danh người dùng**, flow phổ biến là **authorization code với PKCE**:

1. Client chuyển hướng người dùng tới authorization endpoint, kèm **state** và **code_challenge**.
2. Người dùng xác thực/đồng ý theo hệ thống identity provider.
3. Authorization server trả authorization code qua redirect URI hợp lệ.
4. Client đổi code lấy token qua token endpoint, cung cấp **code_verifier** đã gắn với challenge.
5. Client dùng access token gọi API đúng audience/scope.

**PKCE** giúp giảm nguy cơ authorization code bị kẻ khác đổi lấy token khi bị đánh cắp. **State** giúp gắn kết authorization response với request gốc và chống tấn công CSRF trong ngữ cảnh thích hợp. PKCE không biến một authorization code thành token dùng gọi API, và không thay yêu cầu bảo vệ redirect URI, TLS hoặc client authentication khi áp dụng.

### 3.3. Không tự động dùng resource owner password grant

Một số tài liệu cũ có kiểu gửi **username/password người dùng** tới token endpoint để xin token. Mô hình này có nhược điểm bảo mật lớn, đi ngược các thực hành OAuth hiện đại và không nên được chọn cho thiết kế mới. Nếu gặp API cũ bắt buộc, hãy đánh giá rủi ro, kế hoạch chuyển đổi và policy của provider thay vì sao chép kiểu lưu mật khẩu người dùng trong HTTP client.

### 3.4. Không coi login token hoặc session là mọi access token

Một identity provider có thể trả nhiều artifact từ một phiên đăng nhập: ID token, access token, refresh token, session cookie hoặc token dành cho các API khác nhau. **Chỉ artifact được API/resource server chấp nhận** mới hợp lệ để gắn vào Authorization. Một access token dành cho Profile API không đương nhiên được phép gọi Payment API.

## 4. Header Authorization: Bearer và HTTP semantics

Bearer access token thường được truyền trong **Authorization header**:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer example-access-token-not-real
Accept: application/json
~~~

Trong OAuth Bearer, **Authorization header** là phương thức khuyến nghị khi có thể. RFC 6750 có mô tả một số cách truyền token khác, nhưng **không nên đưa access token vào URL query** vì query có thể bị lưu vào browser history, reverse-proxy access logs, referrer, metrics hoặc caches.

### 4.1. Hạn chế token trong URL

**Sai trong thiết kế mới:**

~~~http
GET /v1/orders/42?access_token=example-secret HTTP/1.1
Host: api.example.com
~~~

URL có thể xuất hiện trong monitoring, proxy logs, lỗi exception, link share hoặc tracking. Với Bearer credential, hãy dùng **Authorization header trên HTTPS** trừ khi một protocol cụ thể có ràng buộc khác không thể tránh và đã đánh giá rủi ro.

### 4.2. Header phải thuộc request tới đúng resource server

Không nên thêm token ở một **global HTTP client** được dùng để gọi nhiều host:

~~~text
RestClient dùng cho inventory API:
  Authorization: Bearer inventory-access-token

RestClient dùng cho payment API:
  Authorization: Bearer payment-access-token

Không dùng chung mặc định một token cho mọi host:
  https://api.example.com
  https://billing.example.net
  https://untrusted.example.org
~~~

Token thường bị giới hạn audience và scope; gửi nhầm token sang một host khác có thể **lộ credential**, ngay cả khi host đích chỉ trả 401. Cách an toàn là **client theo upstream**, base URL cố định, validation đích và giới hạn nơi header được áp.

### 4.3. HTTPS là bắt buộc trong vận hành thực

Bearer token không có bằng chứng sở hữu khóa đi kèm trong request thông thường. Nếu bị đánh cắp, người khác có thể gửi lại token tới API trong thời hạn còn hiệu lực. Bảo vệ bằng:

- HTTPS với kiểm tra chứng chỉ và hostname nghiêm ngặt.
- Không dùng trust-all SSL hoặc tắt hostname verification.
- Không gửi token qua plain HTTP tới dịch vụ Internet.
- Token ngắn hạn và quyền tối thiểu.
- Hạn chế redirect, proxy, logs và nơi giữ token.
- Cân nhắc sender-constrained token khi threat model yêu cầu giảm replay.

**http://127.0.0.1** trong unit/integration test có thể dùng để kiểm tra header và behavior, nhưng **không phải** một lý do cho phép gửi Bearer token qua HTTP ngoài môi trường test cô lập.

### 4.4. Authorization header không phải bằng chứng quyền truy cập

Resource server phải kiểm tra token; chỉ thấy header **Authorization: Bearer ...** không đủ để cấp quyền. Client có thể gửi token hết hạn, token bị thu hồi, token audience khác hoặc token bị sửa. Một API có thể trả:

- 200 khi token hợp lệ và quyền đủ.
- 401 khi không có hoặc không có credentials hợp lệ cho tài nguyên.
- 403 khi xác thực/credential được chấp nhận nhưng không có quyền cần thiết, tùy contract.

Ngoài status, xem **WWW-Authenticate** để phân tích đúng Bearer challenge thay vì đoán chỉ từ response body.

## 5. Access token opaque và JWT: định dạng không quyết định quyền

Access token có thể là:

- **Opaque token**: một chuỗi không mang cấu trúc công khai mà client nên hiểu; resource server kiểm tra thông qua dữ liệu nội bộ hoặc **token introspection** khi kiến trúc cho phép.
- **JWT access token**: một token có các phần header/payload/signature được biểu diễn dưới dạng compact JWT; resource server có thể xác minh chữ ký và claims theo contract.

Một JWT dễ đọc **không đồng nghĩa payload được giữ bí mật**. JWT payload thông thường chỉ được **encode**, không được encrypt. Đừng đưa thông tin nhạy cảm vào claims nếu không có cơ chế bảo vệ thích hợp.

### 5.1. Client thường không cần tự phân tích access token

Một HTTP client chỉ cần:

1. Lấy access token từ token provider tin cậy.
2. Biết token_type được dùng theo contract.
3. Gắn token tới đúng resource server.
4. Theo dõi expires_in/expiry metadata để xin token mới kịp thời.
5. Phân loại 401/403 và thực hiện refresh/reacquire có giới hạn nếu đúng flow.

Nếu provider trả opaque token, **không có dấu chấm ba phần** để decode. Việc client bắt buộc parse JWT sẽ khiến cùng một API thất bại khi provider đổi định dạng token dù token vẫn hợp lệ.

### 5.2. Ai chịu trách nhiệm validate JWT?

**Resource server** khi nhận JWT access token phải xác minh phù hợp với security contract:

| Kiểm tra | Vì sao cần? |
| --- | --- |
| **Chữ ký/thuật toán** | Tránh token bị sửa hoặc dùng thuật toán không được phép. |
| **Issuer (iss)** | Token phải được cấp bởi authorization server tin cậy. |
| **Audience (aud)** | Token phải dành cho API/resource server này. |
| **Expiration (exp)** | Không nhận token đã hết hạn. |
| **Not before (nbf), issued at (iat)** | Kiểm tra thời gian khi contract yêu cầu, có allowance cho clock skew phù hợp. |
| **Scope/permissions** | Quyền truy cập cần thiết cho operation cụ thể. |
| **Token type/profile** | Không nhận nhầm ID token hoặc JWT assertion khác làm access token. |
| **Key rotation, revocation/token state** | Theo mô hình kiểm tra token đã được triển khai. |

Không chọn thuật toán ký chỉ bằng giá trị **alg** do client không tin cậy tự khai báo mà không ràng buộc allowed algorithms. Không coi một JWT đã được decode thành JSON là đã **verify chữ ký**. Không tải JWKS từ URL tùy tiện do token tự cung cấp khi không có trust policy.

### 5.3. Scope không phải audience

Ví dụ một token có:

~~~json
{
  "iss": "https://auth.example.com",
  "aud": "inventory-api",
  "scope": "inventory.read",
  "exp": 1893456000
}
~~~

Các claims minh họa, không phải một JWT ký thực. **aud** cho biết token hướng tới resource/API nào; **scope** mô tả tập quyền mà token cấp theo contract; **exp** là mốc hết hạn dạng Unix time trong profile phù hợp. Một token có scope **inventory.read** nhưng audience **payment-api** vẫn không nên được inventory API chấp nhận.

Mặt khác, scope **inventory.read** không tự cho phép mọi bản ghi của mọi tenant. Resource server có thể còn kiểm tra **resource ownership, tenant, role, policy theo bản ghi**. OAuth scope là một lớp của authorization, không thay toàn bộ business authorization.

### 5.4. Opaque token, introspection và revocation

Một resource server dùng opaque token có thể gọi token introspection endpoint theo OAuth contract để biết token còn active và các thuộc tính được công bố. Resource server phải xác thực/ủy quyền thích hợp với introspection endpoint; HTTP client ứng dụng **không nên tự gọi introspection** chỉ vì không đọc được JWT.

Revocation có thể có độ trễ tùy cache, JWT tự xác minh và cách đồng bộ trạng thái. Đừng khẳng định mọi JWT đã cấp sẽ bị vô hiệu hóa tức thì khi người dùng logout. Hệ thống cần chọn trade-off giữa **token TTL, introspection, revocation, key rotation và cache invalidation** theo rủi ro.

## 6. JDK HttpClient: gắn Bearer token theo từng request

JDK **java.net.http.HttpClient** hỗ trợ tạo HTTP request với headers. Nếu đã có access token do một token provider cấp, client có thể gắn vào đúng request đích:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

String accessToken = tokenProvider.getAccessToken();

HttpClient httpClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/inventory/SKU-42"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .header("Authorization", "Bearer " + accessToken)
        .GET()
        .build();

HttpResponse<String> response = httpClient.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

**tokenProvider.getAccessToken()** là phương thức minh họa do ứng dụng cung cấp, không thuộc JDK. Access token phải được cấp hợp lệ theo OAuth/client authentication contract. Trong ví dụ, **Redirect.NEVER** tránh việc tự động đi theo Location tới một URL ngoài phạm vi đáng tin mà ứng dụng chưa kiểm tra.

### 6.1. Không nhúng token vào mã nguồn

**Không nên viết:**

~~~java
String accessToken = "eyJhbGciOi...real-production-token...";
~~~

Token thật không được lưu trong source code, README, pull request, unit test, CI output hoặc exception. Token nên đến từ một **TokenProvider** có trách nhiệm cấp mới, cache có giới hạn, che log và bảo vệ lifecycle.

### 6.2. Dùng đúng endpoint và kiểm tra origin

Một API client nên cố định base URI hoặc dùng cấu hình allowlist được kiểm soát:

~~~java
URI uri = URI.create("https://api.example.com/v1/inventory/SKU-42");

if (!"https".equalsIgnoreCase(uri.getScheme())
        || !"api.example.com".equalsIgnoreCase(uri.getHost())
        || uri.getPort() != -1) {
    throw new IllegalArgumentException("Untrusted resource origin");
}
~~~

Điều kiện trên là **ví dụ origin chính xác** cho HTTPS port mặc định, không phải bộ kiểm tra SSRF hoàn chỉnh. Nếu ứng dụng nhận URL do người dùng cung cấp hoặc follow redirects, còn cần chuẩn hóa hostname/IDN, kiểm soát DNS resolution và IP đích, proxy, redirect chain và chặn chuyển sang private/link-local/metadata endpoints theo threat model.

### 6.3. Chọn nơi gắn header

Gắn **Authorization header vào HttpRequest cụ thể** thường rõ ràng hơn thiết lập credential mặc định cho mọi nơi mà một HttpClient instance có thể truy cập. Khi dùng client chung với các hosts khác nhau, việc gắn token theo từng request và kiểm tra target giúp giảm rủi ro **cross-origin credential leakage**.

Không dùng JDK **Authenticator** dành cho HTTP Basic/Digest rồi giả định nó tự biết xin OAuth access token; OAuth token acquisition là một quy trình ứng dụng riêng trừ khi bạn đang dùng integration hỗ trợ.

## 7. Spring RestClient: setBearerAuth và token provider

Với Spring RestClient, **HttpHeaders#setBearerAuth(String)** xây dựng header Authorization theo Bearer scheme:

~~~java
import org.springframework.web.client.RestClient;

String token = tokenProvider.getAccessToken();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

ProductDto product = restClient.get()
        .uri("/v1/products/{id}", "SKU-42")
        .headers(headers -> headers.setBearerAuth(token))
        .retrieve()
        .body(ProductDto.class);
~~~

**ProductDto** là DTO nghiệp vụ minh họa; **tokenProvider** là dependency do ứng dụng cung cấp. Không tự đặt token trong một biến **static final** có giá trị cố định nếu access token có expiry. Khi gửi request khác sau nhiều phút, hãy lấy token còn hiệu lực từ provider.

### 7.1. Request-scoped header và default header

~~~java
RestClient scopedClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .defaultHeader("Accept", "application/json")
        .build();
~~~

**defaultHeader** phù hợp cho header ổn định của client. Nhưng Bearer token **thay đổi theo thời gian, audience, scope hoặc tenant**, nên thêm token đúng thời điểm gửi request thay vì capture một access token cũ lúc xây builder.

Một ứng dụng chỉ có một upstream có thể dùng request interceptor để lấy token cho mỗi exchange. Interceptor phải xác định chắc request target được phép nhận credential, không ghi token và không dùng chính HTTP client đó để xin token gây vòng lặp.

### 7.2. Ví dụ interceptor cho RestClient đồng bộ

~~~java
import java.io.IOException;
import java.net.URI;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.web.client.RestClient;

ClientHttpRequestInterceptor bearerInterceptor =
        (request, body, execution) -> {
            URI target = request.getURI();
            if (!"https".equalsIgnoreCase(target.getScheme())
                    || !"api.example.com".equalsIgnoreCase(target.getHost())
                    || target.getPort() != -1) {
                throw new IOException("Untrusted resource origin");
            }

            String token = tokenProvider.getAccessToken();
            request.getHeaders().setBearerAuth(token);
            return execution.execute(request, body);
        };

RestClient inventoryClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .requestInterceptor(bearerInterceptor)
        .build();
~~~

Một interceptor đồng bộ có thể chờ token endpoint hoặc cache. Nếu mỗi request chờ một lần xin token mới, throughput giảm và dễ gây **token endpoint stampede**. Dùng token provider có cache và cơ chế ngăn nhiều luồng refresh cùng lúc. **Không gọi token endpoint qua chính inventoryClient** đang gắn interceptor này: nó có thể đệ quy hoặc lộ token của resource API.

### 7.3. RestTemplate và HTTP Interface

RestTemplate cũng cho phép đặt Authorization bằng headers/HttpEntity hoặc interceptor phù hợp. HTTP Interface proxy tạo từ **RestClientAdapter** cũng thừa hưởng cấu hình authorization và transport của RestClient nền.

Tuy nhiên, **interface proxy không tự sửa scope, audience hay token expiry**. Nếu gắn token có audience sai vào RestClient, mọi method của HTTP Interface vẫn có thể nhận 401/403. Lỗi bảo mật đó phải được sửa tại token acquisition/client configuration, không phải bằng cách retry proxy method vô điều kiện.

### 7.4. Không log full request headers

Các logging interceptors hoặc diagnostics có thể vô tình ghi **Authorization: Bearer ...**. Nếu cần log, chỉ ghi:

~~~text
method=GET
route=/v1/products/{id}
upstream=inventory
auth_scheme=Bearer
token_present=true
credential_value=[REDACTED]
~~~

Đừng log prefix/token suffix để “dễ phân biệt”, trừ khi có cơ chế audit đặc biệt đã đánh giá kỹ; ngay cả token không hoàn chỉnh cũng có thể liên kết identities hoặc giúp phân tích bí mật.

## 8. Spring WebClient: Bearer token ở reactive pipeline

Với WebClient, mỗi request cũng có thể gắn token qua headers:

~~~java
import reactor.core.publisher.Mono;
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = WebClient.builder()
        .baseUrl("https://api.example.com")
        .build();

Mono<ProductDto> product = tokenProvider.getAccessTokenMono()
        .flatMap(token -> client.get()
                .uri("/v1/products/{id}", "SKU-42")
                .headers(headers -> headers.setBearerAuth(token))
                .retrieve()
                .bodyToMono(ProductDto.class));
~~~

**getAccessTokenMono()** là API bất đồng bộ minh họa của provider. Điểm chính: **không block()** trên Reactor Netty event loop để xin token. Nếu provider nội bộ gọi một thư viện đồng bộ, cần cô lập blocking I/O ra scheduler/worker phù hợp và vẫn phải đặt concurrency limit/timeout; tốt hơn là dùng OAuth client integration reactive thực sự khi có thể.

### 8.1. ExchangeFilterFunction đặt token trước HTTP exchange

Khi mọi request của một WebClient chuyên dụng đều dùng cùng security registration, có thể tạo filter:

~~~java
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;

ExchangeFilterFunction bearerFilter = (request, next) -> {
    if (!"https".equalsIgnoreCase(request.url().getScheme())
            || !"api.example.com".equalsIgnoreCase(request.url().getHost())
            || request.url().getPort() != -1) {
        return reactor.core.publisher.Mono.error(
                new SecurityException("Untrusted resource origin"));
    }

    return tokenProvider.getAccessTokenMono()
            .flatMap(token -> {
                ClientRequest authenticated =
                        ClientRequest.from(request)
                                .headers(headers ->
                                        headers.setBearerAuth(token))
                                .build();
                return next.exchange(authenticated);
            });
};

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .filter(bearerFilter)
        .build();
~~~

Giữ origin check **trước khi chèn Bearer header**. Nhưng filter chỉ nhìn **request URL hiện tại**; nếu underlying transport tự follow redirect, nó có thể phát thêm request tới origin mới. Tùy transport/phiên bản, cần **disable automatic redirects hoặc đặt redirect policy an toàn** ở connector; không chỉ kiểm tra request ban đầu.

### 8.2. Cold Publisher và token thời điểm subscribe

Nếu lấy token khi xây WebClient Mono rồi giữ nó hàng giờ, token có thể hết hạn trước khi request được subscribe. Với một provider reactive và filter, token thường được giải quyết tại thời điểm pipeline được subscribe/exchange thực thi.

Điều đó quan trọng khi:

- Caller tạo publisher nhưng đưa vào hàng đợi vài phút.
- Có **retryWhen** gây resubscribe.
- Nhiều subscribers cùng dùng một Mono.
- Token có thể bị rotate hoặc bị thu hồi.

Khi resubscribe, filter có thể lấy token mới từ provider, nhưng **không tự bảo đảm retry an toàn** cho POST hoặc request body không thể replay.

### 8.3. Không giữ token như một Reactor Context value không được bảo vệ

Reactor Context có thể mang metadata của request, nhưng không vì thế mà tự động là **secret vault**. Nếu đưa raw access token vào mọi context, rồi log toàn bộ context hoặc export tracing attributes, bạn vẫn có thể làm lộ credential.

Đối với multi-tenant applications, nên truyền **tenant/authorized client registration key** để provider chọn token phù hợp; tránh truyền raw token qua nhiều operator không cần biết bí mật.

## 9. OkHttp: Interceptor, header và redirect policy

OkHttp hỗ trợ interceptor để thêm Authorization header:

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.Interceptor;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

Interceptor bearerInterceptor = chain -> {
    Request original = chain.request();
    if (!"https".equalsIgnoreCase(original.url().scheme())
            || !"api.example.com".equalsIgnoreCase(original.url().host())
            || original.url().port() != 443) {
        throw new IOException("Untrusted resource origin");
    }

    Request authenticated = original.newBuilder()
            .header("Authorization",
                    "Bearer " + tokenProvider.getAccessToken())
            .build();
    return chain.proceed(authenticated);
};

OkHttpClient client = new OkHttpClient.Builder()
        .addInterceptor(bearerInterceptor)
        .followRedirects(false)
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(5, TimeUnit.SECONDS)
        .build();
~~~

OkHttp **HttpUrl.port()** thường trả port hiệu lực (443 với HTTPS mặc định), nên điều kiện kiểm tra ở đây khác ví dụ **URI.getPort() == -1** của JDK/Spring. Các điều kiện minh họa chỉ chấp nhận một origin cố định; nếu thật sự có nhiều origins, dùng allowlist và token mapping riêng, không mở rộng thành “mọi https host đều an toàn”.

### 9.1. Interceptor nào thực sự chạy khi retry/redirect?

OkHttp phân biệt application interceptors và network interceptors; số lần chạy có thể khác khi client thực hiện follow-up requests. Không dựa vào một interceptor để mặc định kiểm soát mọi redirect và retry nếu chưa xác minh bằng integration tests. Với credential nhạy cảm:

- Cấu hình redirect policy chặt chẽ hoặc tắt redirects.
- Đặt token theo đúng resource origin.
- Không sao chép Bearer header sang host của Location khi thiếu policy cho phép.
- Phân biệt retry do HTTP client nội bộ với retry nghiệp vụ.

### 9.2. OkHttp Authenticator không phải giải pháp refresh vô hạn

OkHttp có Authenticator để xử lý HTTP authentication challenges. Một implementation có thể dùng nó hỗ trợ token refresh khi nhận 401, nhưng **không được lặp vô hạn với cùng token**. Cần giới hạn một lần reacquire/replay theo policy, xác định token đã dùng, kiểm tra 401/WWW-Authenticate và kiểm soát body replayability.

Nếu nhiều requests đồng thời nhận 401 do một token bị thu hồi, không để tất cả cùng xin token mới riêng biệt. Dùng token provider có **single-flight refresh** hoặc khả năng invalidate có điều kiện để không xóa token mới do thread khác vừa cấp.

## 10. Token provider: tách bí mật và vòng đời token khỏi HTTP request

Một **TokenProvider** là thành phần tập trung chịu trách nhiệm:

1. Lựa chọn đúng **authorization server/registration**.
2. Xác thực client với token endpoint bằng phương thức phù hợp.
3. Xin access token có **audience/scope** đúng operation và tenant.
4. Lưu access token ngắn hạn trong bộ nhớ hoặc cơ chế lưu bí mật phù hợp.
5. Tính thời điểm **gần hết hạn** để chủ động xin token mới.
6. Đồng bộ giữa các lời gọi concurrent tránh hàng trăm lần refresh cùng lúc.
7. Không log token, secret, refresh token hoặc body token response.
8. Xử lý revoke/invalid_token có điều kiện, không retry vô hạn.

### 10.1. Cache key phải phản ánh quyền được cấp

Nếu client tích hợp nhiều upstream, người dùng hoặc tenants, không cache bằng một key quá chung như **"accessToken"**:

~~~text
Cache key hợp lý theo security context:
  authorization_server / issuer
  client_registration
  grant_type / principal hoặc service identity
  resource / audience
  requested scope set
  tenant / delegation context (nếu áp dụng)
~~~

Không nhất thiết dùng tất cả trường trong một chuỗi cache key, nhưng phải giữ được **sự tách biệt security context**. Nếu dùng token của tenant A để gọi API tenant B, bạn có thể bị 403 hoặc nghiêm trọng hơn là vi phạm phân quyền khi upstream có cấu hình sai.

### 10.2. Token expiry, expires_in và clock skew

Giả sử token endpoint trả **expires_in = 3600** giây. Nếu nhận token lúc 10:00:00, ứng dụng có thể tính thời hạn dự kiến 11:00:00. Nhưng mạng, đồng hồ hai hệ thống, thời điểm token được phát và lịch chạy threads có độ lệch. Thường nên **xin token mới trước expiry một biên an toàn**, ví dụ 30–60 giây tùy TTL và policy.

Một nguyên tắc:

\[
\text{reusable} =
(\text{now} + \text{refresh skew}) < \text{expiresAt}
\]

Ví dụ token hết hạn lúc 11:00, refresh skew 45 giây. Sau 10:59:15 token không còn được coi là đủ an toàn để khởi tạo một call mới; provider có thể xin token khác. Không dùng một skew cố định dài hơn gần hết TTL của các token ngắn hạn.

### 10.3. Token không có exp claim vẫn có thể có TTL

**Opaque token** có thể không chứa claim exp để client đọc; provider vẫn có thể nhận **expires_in** trong token response. Đừng bắt client decode JWT rồi mới xác định thời gian hết hạn. Nếu không có expiry metadata đáng tin hoặc token được cấp bởi API proprietary, cần chính sách cache/reauth dựa trên contract, không giả định token sống vô hạn.

### 10.4. Một ví dụ cache đơn giản chống stampede trong JVM

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.function.Supplier;

record IssuedAccessToken(String value, Instant expiresAt) {}

final class CachedTokenProvider {
    private final Supplier<IssuedAccessToken> tokenEndpoint;
    private final Clock clock;
    private final Duration skew = Duration.ofSeconds(45);
    private IssuedAccessToken current;

    CachedTokenProvider(
            Supplier<IssuedAccessToken> tokenEndpoint,
            Clock clock) {
        this.tokenEndpoint = Objects.requireNonNull(tokenEndpoint);
        this.clock = Objects.requireNonNull(clock);
    }

    synchronized String getAccessToken() {
        Instant now = clock.instant();
        if (current != null
                && now.plus(skew).isBefore(current.expiresAt())) {
            return current.value();
        }

        IssuedAccessToken fresh =
                Objects.requireNonNull(tokenEndpoint.get());
        if (fresh.value() == null || fresh.value().isBlank()
                || fresh.expiresAt() == null
                || !now.isBefore(fresh.expiresAt())) {
            throw new IllegalStateException("Invalid token response");
        }
        current = fresh;
        return fresh.value();
    }

    synchronized void invalidateIfCurrent(String usedToken) {
        if (current != null
                && Objects.equals(current.value(), usedToken)) {
            current = null;
        }
    }
}
~~~

Đây là **code giải thích cơ chế**, dành cho **một security registration** trong một JVM. **synchronized** khiến hai requests tới đồng thời không cùng xin token trong cùng một provider; các thread khác phải chờ khi fetch từ token endpoint. Nó **chưa phải** OAuth client hoàn chỉnh: thiếu error policy, rate limiter, backoff, cancellation, secret storage, token endpoint authentication, monitoring và multi-instance coordination. Không dùng một instance cache cho nhiều audience/tenants.

Đối với WebClient reactive, **không gọi method đồng bộ có thể block** này trực tiếp trên event loop; dùng giải pháp token provider bất đồng bộ/single-flight hoặc OAuth2 client integration reactive.

### 10.5. Tránh stale 401 xóa token mới

Giả sử hai requests A và B dùng token T1. A nhận 401 trước, xin T2 và cập nhật cache. Sau đó B cũng nhận 401 của **T1**. Nếu B đơn giản thực thi **cache.clear()** rồi xin T3, hệ thống tạo vòng refresh không cần thiết.

Sử dụng logic **invalidateIfCurrent(T1)**:

- Nếu cache vẫn chứa T1, bỏ T1 và xin lại.
- Nếu cache đã chứa T2, **không xóa T2** vì 401 của một request cũ.
- Chỉ retry request được phép, tối đa số lần được quy định.
- Nếu T2 vẫn bị 401, điều tra audience/scope/issuer/authorization; không refresh vô hạn.

Không gửi token T1/T2 tới logs để gỡ lỗi race. Có thể ghi **generation number**, registration ID hoặc mốc lastRefresh mà không ghi token bytes.

### 10.6. Token acquisition cũng có timeout và circuit policy

Token endpoint là một HTTP dependency:

~~~text
Business API client
  -> TokenProvider
      -> OAuth token endpoint HTTP client
  -> Resource API HTTP client
~~~

Nếu token endpoint ngừng phản hồi:

- Token provider phải có **connect/response/overall timeouts**.
- Không tạo retry storm với client credentials.
- Có thể dùng circuit breaker và rate limiter riêng cho token endpoint.
- Không tự động dùng access token đã hết hạn làm fallback.
- Nếu token cũ **vẫn còn hiệu lực** theo security contract, có thể sử dụng trong thời gian còn đủ hợp lệ tùy policy; không vượt expiry.
- Metrics phân biệt **token_acquisition_failure** với **resource_api_401**.

Không dùng cùng RestClient/WebClient có Bearer interceptor của resource API để gọi token endpoint, nhằm tránh đệ quy và **credential propagation sai đích**.

## 11. Spring Security OAuth2 Client: quản lý token thay vì tự ghép mọi thành phần

Khi ứng dụng đã dùng Spring Security OAuth2 Client, nên cân nhắc **OAuth2AuthorizedClientManager** hoặc **ReactiveOAuth2AuthorizedClientManager** thay vì tự triển khai đầy đủ mọi grant, token response parser, refresh và lưu trữ.

Trong mô hình Spring Security:

| Thành phần | Trách nhiệm |
| --- | --- |
| **ClientRegistration** | Định nghĩa client ID, token URI, grant type, scopes và provider metadata. |
| **ClientRegistrationRepository** | Tra cứu client registration theo registration ID. |
| **OAuth2AuthorizedClient** | Gắn registration/principal với access token và refresh token nếu có. |
| **OAuth2AuthorizedClientService / Repository** | Lưu và lấy authorized client theo scope bảo mật cụ thể. |
| **OAuth2AuthorizedClientManager** | Điều phối authorization/token acquisition/refresh theo provider được cấu hình. |
| **OAuth2AuthorizedClientProvider** | Hỗ trợ các grant như authorization_code, refresh_token, client_credentials theo policy. |
| **ReactiveOAuth2AuthorizedClientManager** | Tương ứng cho reactive context, tránh giả định synchronous manager tự non-blocking. |

### 11.1. ClientRegistration cho service-to-service

Ví dụ cấu hình **client credentials** bằng Java; giá trị clientSecret đi từ secret store/environment injection, không ghi secret thực vào file:

~~~java
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;

String clientId = secretConfig.inventoryClientId();
String clientSecret = secretConfig.inventoryClientSecret();

ClientRegistration inventoryRegistration =
        ClientRegistration.withRegistrationId("inventory-client")
                .clientId(clientId)
                .clientSecret(clientSecret)
                .clientAuthenticationMethod(
                        ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                .authorizationGrantType(
                        AuthorizationGrantType.CLIENT_CREDENTIALS)
                .tokenUri("https://auth.example.com/oauth2/token")
                .scope("inventory.read")
                .build();
~~~

**secretConfig** là dependency do ứng dụng cung cấp, không phải class của Spring Security. **CLIENT_SECRET_BASIC** là một lựa chọn chỉ khi authorization server hỗ trợ; nếu đối tác đòi mTLS, private_key_jwt hoặc phương thức khác, phải cấu hình tương ứng. Không suy rằng mọi token endpoint chấp nhận cùng client authentication method.

### 11.2. AuthorizedClientServiceOAuth2AuthorizedClientManager trong service app

Một backend không có HTTP servlet request trực tiếp thường sử dụng **AuthorizedClientServiceOAuth2AuthorizedClientManager**:

~~~java
import org.springframework.security.oauth2.client.AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;

OAuth2AuthorizedClientProvider provider =
        OAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build();

var manager = new AuthorizedClientServiceOAuth2AuthorizedClientManager(
        clientRegistrationRepository,
        authorizedClientService);
manager.setAuthorizedClientProvider(provider);

OAuth2AuthorizeRequest authorizeRequest =
        OAuth2AuthorizeRequest
                .withClientRegistrationId("inventory-client")
                .principal("inventory-integration-service")
                .build();

OAuth2AuthorizedClient authorizedClient =
        manager.authorize(authorizeRequest);

if (authorizedClient == null
        || authorizedClient.getAccessToken() == null) {
    throw new IllegalStateException(
            "Unable to authorize inventory client");
}

String tokenValue = authorizedClient.getAccessToken().getTokenValue();
~~~

Các biến **clientRegistrationRepository** và **authorizedClientService** là dependencies/beans được cấu hình riêng. Mẫu này phù hợp để hiểu cách manager lấy token theo registration + principal, không phải một lớp tích hợp hoàn chỉnh. Trong production, thay các bước manual bằng bean/service có lifecycle, test token acquisition và security context.

**Principal** trong manager là khóa định danh cho authorized client. Với **client credentials**, dùng service identity ổn định phù hợp. Nếu vô tình dùng mỗi incoming user làm principal của machine-to-machine grant, hệ thống có thể tạo nhiều cache entries/token acquisitions không cần thiết và trộn trách nhiệm giữa service identity với user delegation.

### 11.3. Servlet WebClient OAuth2 filter và môi trường reactive

Trong ứng dụng **servlet** có OAuth2AuthorizedClientManager, Spring Security cung cấp **ServletOAuth2AuthorizedClientExchangeFilterFunction** để tích hợp authorized client với WebClient. Ví dụ định hướng:

~~~java
import org.springframework.security.oauth2.client.web.reactive.function.client.ServletOAuth2AuthorizedClientExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

var oauth2Filter =
        new ServletOAuth2AuthorizedClientExchangeFilterFunction(
                authorizedClientManager);

WebClient inventoryWebClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .apply(oauth2Filter.oauth2Configuration())
        .build();

Mono<ProductDto> product = inventoryWebClient.get()
        .uri("/v1/products/{id}", "SKU-42")
        .attributes(
                ServletOAuth2AuthorizedClientExchangeFilterFunction
                        .clientRegistrationId("inventory-client"))
        .retrieve()
        .bodyToMono(ProductDto.class);
~~~

Đây là ví dụ dành cho ứng dụng **servlet** sử dụng WebClient. Với ứng dụng **reactive WebFlux đầy đủ**, dùng **ServerOAuth2AuthorizedClientExchangeFilterFunction** và **ReactiveOAuth2AuthorizedClientManager** phù hợp, không tùy tiện dùng manager blocking trên event loop.

### 11.4. Default authorized client có nguy cơ lộ token

Một số cách tích hợp hỗ trợ cấu hình **defaultClientRegistrationId** hoặc tự tìm **defaultOAuth2AuthorizedClient** từ security context. Chúng tiện dụng, nhưng nếu WebClient được dùng để gọi nhiều host, token có thể được áp vào request không mong muốn.

Với security-sensitive integrations, nên:

1. Tạo WebClient chuyên dụng cho **một upstream/nhóm origin được phép**.
2. Chỉ rõ **clientRegistrationId** cho operation cần token.
3. Không tự động dùng token của incoming user khi business flow yêu cầu service credential.
4. Có cơ chế kiểm tra redirect/host trước khi gửi credential.
5. Viết integration test chứng minh request sang host khác **không có Authorization**.

### 11.5. Client credentials không phải user delegation

Một token từ **client_credentials** thường đại diện cho quyền của ứng dụng theo chính sách identity provider. Nếu inventory API cần **quyền của từng user** hoặc audit người dùng cuối, dùng grant/delegation phù hợp với contract. Không gắn service-wide token vào mọi request rồi suy rằng upstream biết user đã thực hiện thao tác nào.

Đối với **on-behalf-of/token exchange**, authorization server có thể hỗ trợ flow đổi token có kiểm soát; không tự gửi incoming user token trực tiếp tới mọi downstream khi audience khác. Gắn đúng nguồn quyền và tenant trong cả logs lẫn token selection.

## 12. HTTP 401, 403 và WWW-Authenticate: phân loại trước khi xin token mới

Khi resource server từ chối một Bearer request, **HTTP status** và **WWW-Authenticate** là hai tín hiệu quan trọng. Không nên kết luận “Bearer token hết hạn” từ mọi 401 hoặc “token sai” từ mọi 403.

### 12.1. Không có token hoặc thông tin xác thực không hợp lệ

Server có thể trả:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="inventory"
Cache-Control: no-store
~~~

Một Bearer challenge không có tham số error thường có thể xuất hiện khi request **không có authentication credentials**. Client cần biết mình đã gửi token chưa, token đến từ registration nào và có đang gọi nhầm endpoint không.

### 12.2. Token không hợp lệ hoặc hết hạn

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="inventory", error="invalid_token"
Cache-Control: no-store
~~~

**invalid_token** có thể bao gồm token hết hạn, bị thu hồi, sai định dạng hoặc không hợp lệ theo security contract. Không suy rằng mọi invalid_token chỉ cần refresh là sửa xong. Nếu token có audience sai hoặc issuer không đúng, xin lại cùng cấu hình sai có thể tạo vòng 401 vô hạn.

### 12.3. Token hợp lệ nhưng quyền không đủ

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="inventory", error="insufficient_scope", scope="inventory.write"
~~~

Ví dụ client có access token chỉ mang **inventory.read** nhưng gọi endpoint yêu cầu **inventory.write**. Token chưa chắc hết hạn; nó thiếu quyền. Phản ứng đúng là xem **client registration, scopes được cấp và authorization policy**, không tự retry cùng token liên tục.

### 12.4. Một vài lỗi Bearer theo RFC 6750

| Tình huống | Status thường gặp trong Bearer protocol | WWW-Authenticate / error | Hành động |
| --- | --- | --- | --- |
| Không cung cấp credentials | **401** | Bearer challenge, thường không có error cụ thể. | Kiểm tra token attachment/registration. |
| Access token không hợp lệ | **401** | **invalid_token**. | Có thể invalidate/reacquire có giới hạn nếu contract cho phép. |
| Không đủ scope | **403** | **insufficient_scope**, có thể nêu scope cần. | Xin đúng quyền hoặc từ chối, không retry cùng token. |
| Request authentication malformed | **400** trong trường hợp thích hợp | **invalid_request**. | Sửa cách gửi token/header. |
| Authorization server từ chối client | Lỗi của **token endpoint** | **invalid_client** hoặc lỗi OAuth endpoint khác. | Sửa client authentication/secret, không gọi resource API bằng secret. |
| Grant không hợp lệ tại token endpoint | Theo OAuth token endpoint contract | **invalid_grant**. | Xem grant/refresh/code validity và security flow. |

Các status trong bảng mô tả hành vi **thường/được RFC quy định theo trường hợp**, nhưng một API độc quyền có thể dùng error body riêng. Không xây một parser chỉ dựa vào text message dễ thay đổi, trong khi bỏ qua status/header chính thức.

### 12.5. 401 và 403 không phải là cơ chế refresh tự động

Khi nhận 401:

1. Xác minh request đã gửi Bearer token đúng API, không phải host bị redirect hoặc URL nhầm.
2. Kiểm tra Bearer challenge; nếu là invalid_token và flow hỗ trợ thì cân nhắc xin token mới.
3. Invalidate **đúng token đã dùng**, không xóa token mới do request khác vừa refresh.
4. Xin token mới qua **token endpoint riêng**, có timeout và quota.
5. Chỉ replay operation khi an toàn, còn deadline và request body có thể replay.
6. Giới hạn **tối đa một lần reacquire/replay** theo policy trong tình huống token invalid, rồi báo lỗi có cấu trúc nếu tiếp tục 401.

Khi nhận **403 insufficient_scope**, xin lại token cùng scopes cũ thường vô ích. Nếu hệ thống muốn tăng scope, đó là thay đổi quyền ở authorization server/consent flow, **không phải retry network thông thường**.

### 12.6. Không mọi HTTP 401 đều là Bearer challenge

Server có thể yêu cầu **Basic**, **Digest** hoặc cơ chế nội bộ khác, hoặc trả 401 vì session cookie. Đừng gọi token endpoint chỉ vì thấy status 401 trong một WebClient chung. Mỗi **resource server origin và security scheme** phải có cấu hình riêng.

### 12.7. Không phản chiếu nguyên error_description vào public API/log

WWW-Authenticate có thể chứa **error_description** hoặc **error_uri**. Đây là dữ liệu do peer cung cấp và cần coi là không tin cậy khi đưa vào logs, dashboard hoặc error response công khai. Giữ status, error code được allowlist và correlation ID; không ghi nguyên response body hay header chứa dữ liệu nhạy cảm.

## 13. Retry, refresh và idempotency: tránh lặp lại request ghi

**Token refresh/reacquire** và **retry API request** là hai hoạt động khác nhau:

~~~mermaid
flowchart TD
    A["Chuẩn bị business request"] --> B["Lấy token còn hiệu lực"]
    B --> C["Gửi HTTP request với Bearer"]
    C --> D{"Response / error"}
    D -->|2xx| E["Decode và trả kết quả"]
    D -->|"401 invalid_token"| F{"Cho phép refresh/replay? Còn deadline?"}
    F -->|Có| G["Invalidate token đã dùng, lấy token khác"]
    G --> H["Replay đúng một lần theo policy"]
    H --> I["Trả response cuối, không refresh loop"]
    F -->|Không| J["Trả auth failure"]
    D -->|"403 insufficient_scope"| K["Trả authorization failure"]
    D -->|"429 / 503"| L["Retry business policy riêng nếu phù hợp"]
    D -->|"Timeout / mất response"| M["Đánh giá operation safety và kết quả chưa rõ"]
~~~

### 13.1. GET idempotent dễ replay hơn POST

Giả sử GET inventory nhận 401 invalid_token **trước khi business processing** tại API, việc lấy token mới rồi GET lại thường an toàn trong phạm vi contract. Nhưng với POST tạo đơn:

- Một 401 có thể xuất phát từ proxy/filter trước khi xử lý, nhưng ứng dụng không nên giả định mọi tầng luôn làm đúng contract.
- Nếu request body là streaming body chỉ đọc một lần, replay có thể không thể.
- Nếu response mất sau khi POST đã gửi, lỗi có thể không phải invalid_token, và upstream có thể đã commit.
- Nếu thực sự cần replay POST, hãy dùng idempotency key được **server hỗ trợ** và theo dõi kết quả.

**Không retry POST vì mọi 401** hoặc vì đơn giản thấy token sắp hết hạn.

### 13.2. Khi nào nên xin lại token trước request?

**Proactive reacquisition** thường đơn giản hơn retry sau 401:

~~~text
now = 10:00:00
token expiresAt = 10:02:00
refresh skew = 45s

GET lúc 10:00:20 -> dùng token hiện tại.
GET lúc 10:01:30 -> xin token mới trước khi gửi.
~~~

Ngay cả khi token chưa hết hạn, server vẫn có thể từ chối do revocation/scope/audience/policy khác. Vì vậy proactive refresh giảm tỷ lệ 401 do expiry, không xóa nhu cầu xử lý invalid_token có giới hạn.

### 13.3. Access token rotation và nhiều concurrent requests

~~~text
T0: Cache giữ T1.
T1: Request A và B đều đã lấy T1.
T2: A nhận 401 invalid_token -> provider xin T2.
T3: B nhận 401 của T1.
T4: Provider thấy cache hiện là T2, không xóa T2.
T5: B có thể replay an toàn với T2 theo policy.
~~~

Không giữ một global lock suốt cả đường HTTP business request; chỉ đồng bộ phần **quản lý cache/token acquisition**. Nếu provider có nhiều cache keys, đồng bộ theo key để tenant A không bị chặn bởi refresh tenant B.

### 13.4. Token endpoint rate limit và retry storm

Khi hàng nghìn requests cùng nhận 401 vì token vừa hết hạn, nếu mỗi request gọi token endpoint riêng, authorization server có thể bị quá tải và trả 429/503. Một provider tốt:

- Chỉ cho một refresh/acquire đang chạy mỗi cache key khi phù hợp.
- Các callers khác chờ kết quả đó có giới hạn.
- Có backoff và jitter nếu token endpoint lỗi tạm thời.
- Có timeout và overall deadline để không giữ request vô hạn.
- Không retry 400 invalid_client hoặc secret sai liên tục.
- Không ghi token response vào logs kể cả khi có exception.

### 13.5. Retry 429/503 không phải token refresh

Nếu resource API trả **429** hoặc **503** kèm Retry-After, có thể cần giảm tải, chờ đúng hint và đánh giá idempotency; **không mặc định xin access token mới**. Token mới không làm quota server biến mất và có thể còn khiến token endpoint bị dồn tải.

Một request có thể đồng thời gặp **authentication** và **resilience** policies: giới hạn concurrent calls, retries, bearer token cache, refresh logic và request deadline. Các policy phải phân loại rõ **token_acquisition_error**, **http_401_invalid_token**, **http_403_scope**, **http_429_rate_limited**, **http_503_transient**.

### 13.6. Tính deadline cho cả token acquisition và resource call

Ví dụ nghiệp vụ có SLA 2 giây:

~~~text
T0: bắt đầu getInventory.
  200ms: chờ token provider cache/refresh.
  100ms: pool acquire/connect.
  700ms: resource HTTP response.
  100ms: decode.
  Tổng 1.100ms, còn 900ms deadline.
~~~

Nếu token endpoint đang chậm 1,9 giây, đừng bắt đầu GET resource mất 2 giây rồi cho rằng mỗi chặng đều dưới timeout riêng của nó. Cần **remaining overall deadline** khi đi qua token acquisition, HTTP request, retry và decode.

### 13.7. Token type khác Bearer phải dùng protocol khác

Nếu token response chỉ ra một **token_type** không phải Bearer, đừng tự thêm header **Authorization: Bearer** rồi thử lại mãi. Một số hệ thống dùng **DPoP**, mTLS-bound tokens hoặc proprietary signed headers. Token provider và HTTP client phải hiểu contract; không được ép mọi token thành Bearer vì tiện dùng setBearerAuth.

## 14. Bảo vệ token trong TLS, redirect, proxy, logging và multi-tenant

Bearer token có thể bị lộ qua nhiều đường không liên quan tới việc authorization server có bị hack hay không. Một thiết kế HTTP client cần giảm **token exposure** trên toàn tuyến:

~~~mermaid
flowchart TD
    A["Secret store / OAuth token endpoint"] --> B["TokenProvider trong ứng dụng"]
    B --> C["HTTP client gắn Authorization đúng origin"]
    C --> D["TLS / proxy / service mesh"]
    D --> E["Resource server kiểm tra audience/scope"]
    C --> F{"Điểm rủi ro"}
    F --> G["Redirect sang host khác"]
    F --> H["Log raw headers / traces"]
    F --> I["Dump exception / debug dump"]
    F --> J["Shared cache sai tenant"]
    F --> K["Token quá hạn / leaked token"]
~~~

### 14.1. Mỗi token có phạm vi gửi cụ thể

Tại application boundary, hãy ràng buộc:

| Thuộc tính | Quy tắc |
| --- | --- |
| **Resource origin** | Token chỉ gửi tới scheme/host/port đã được phép theo registration. |
| **Audience** | Access token phải dành cho API đích, không dùng token Profile API để gọi Payment API. |
| **Scope** | Xin quyền tối thiểu cho operation; không dùng scope admin nếu chỉ cần inventory.read. |
| **Principal/subject** | Phân biệt token của người dùng và token của service account. |
| **Tenant** | Không dùng cache token tenant A cho tenant B. |
| **Expiry** | Không gửi token đã hết hạn, xử lý clock skew và revocation. |
| **Redirect/proxy** | Không tự động chuyển Authorization sang host không được allowlist. |

Một upstream có thể có nhiều subdomains cùng thuộc một tổ chức. **Tên miền gần giống nhau không đủ để chia sẻ token**. Cần xác định audience và origin contract chính xác, không cho phép mọi host có suffix nhìn giống nhau bằng kiểm tra string ngây thơ.

### 14.2. Redirect và credential forwarding

Ví dụ:

~~~http
HTTP/1.1 302 Found
Location: https://download.example-cdn.net/private-file
~~~

Nếu client ban đầu gọi **https://api.example.com** với Bearer token dành cho inventory API, việc tự sao chép **Authorization** sang download.example-cdn.net có thể lộ token cho một origin khác.

Chính sách an toàn:

1. Với request chứa Bearer, **tắt automatic redirect** nếu không cần thiết.
2. Khi cần follow redirect, kiểm tra lại **scheme/host/port, TLS, allowlist, DNS/IP và audience**.
3. Không forward Authorization sang origin mới trừ khi token được phép dùng tại đó và contract yêu cầu.
4. Không tự sao chép **Cookie, Proxy-Authorization hoặc X-API-Key** sang đích khác.
5. Có giới hạn số redirect hops; tránh vòng lặp hoặc chuyển HTTPS xuống HTTP.
6. Với SSRF-sensitive inputs, kiểm tra cả IP thực sau DNS resolution và các kết nối qua proxy.

Nhiều HTTP clients đã có logic giảm forwarding nhạy cảm trên cross-origin redirects, nhưng **không dựa vào mặc định không được kiểm chứng**. Phiên bản, request interceptor, follow-up policy hoặc tự viết redirect loop có thể đổi kết quả.

### 14.3. Reverse proxy và TLS termination

Một kết nối HTTPS tới reverse proxy có thể được giải mã tại proxy rồi được chuyển tiếp tới upstream theo kênh khác. Nếu tổ chức dùng TLS termination, cần xác định:

- Token có xuất hiện trong **proxy logs** không?
- Kênh proxy → resource server có dùng TLS/mTLS hoặc biện pháp bảo vệ phù hợp không?
- Proxy có lọc Authorization trước khi gọi service không cần token không?
- Có phân quyền người vận hành đọc traces/packet captures không?
- Service mesh có tự inject hoặc forward identity headers ngoài dự kiến không?

**HTTPS ở chặng đầu không có nghĩa toàn bộ đường đi bên trong đã an toàn tuyệt đối.** Cần threat model của từng hop, không chỉ bật cờ ssl=true.

### 14.4. Token trong memory, heap dump và crash report

Một Java String chứa access token có thể tồn tại trong heap cho tới khi GC; không có bảo đảm xóa ngay sau khi method kết thúc. Tránh tạo nhiều bản sao token vô ích qua logs, String concatenation hoặc request event objects. Hạn chế quyền truy cập **heap dumps**, crash reports và debugging memory snapshots.

Không lưu access token vào public configuration endpoint, actuator environment, metrics labels hoặc exception object được serializable rồi phát cho người dùng. Với refresh token/client secret, dùng secret store, rotation và access controls chặt hơn nữa.

### 14.5. Header logging phải redaction ở nhiều tầng

Ngay cả khi application logger đã redact Authorization, một số tầng khác có thể log:

- HTTP wire logs.
- Reverse proxy access/error logs.
- Network gateway/service mesh telemetry.
- APM instrumentation.
- Retry debug logs.
- Exception messages chứa request headers.
- Test failure dumps.

Thiết lập redaction **trước khi dữ liệu được ghi**, không chỉ che trong dashboard về sau. Khi định nghĩa custom filter, không log **request.headers()** toàn bộ một cách tùy tiện.

### 14.6. Tránh truyền client secret như Bearer

Một số tích hợp nhầm client ID/client secret với token có thể ghi:

~~~http
GET /v1/inventory HTTP/1.1
Host: api.example.com
Authorization: Bearer real-client-secret-wrong
~~~

Đây là cách gửi **sai credential tới sai endpoint**. Resource API có thể trả 401 nhưng rủi ro còn lớn hơn: client secret đã rời khỏi ranh giới token endpoint và có thể xuất hiện trong logs của resource server. Cần coi đây là **security incident**: đánh giá lộ bí mật, thu hồi/rotate secret và sửa code.

### 14.7. Proxy Authorization không giống Authorization

**Proxy-Authorization** dùng để xác thực với proxy theo cơ chế HTTP proxy authentication; **Authorization** dành cho origin server/request. Đừng vô tình dùng access token của resource server để xác thực proxy, hoặc gửi proxy credentials qua Authorization tới resource API.

Khi sử dụng corporate proxy, cần cấu hình proxy auth riêng, TLS/CONNECT và log redaction. Nếu proxy chấm dứt TLS hoặc can thiệp certificate, bảo đảm trust policy tuân theo yêu cầu bảo mật của tổ chức.

## 15. Sender-constrained tokens: khi Bearer thuần chưa đủ

Bearer token thường có tính chất **replayable**: nếu token còn hạn bị đánh cắp, một thực thể khác có thể thử dùng token. Có những cơ chế nhằm ràng buộc quyền sử dụng token với **bằng chứng sở hữu khóa**, giúp giảm tác hại của việc chỉ lộ token.

### 15.1. OAuth mTLS certificate-bound access tokens

Với certificate-bound access tokens theo RFC 8705, token có thể được gắn với danh tính của **client certificate**. Resource server phải kiểm tra bên gọi thực sự sử dụng private key/certificate phù hợp với binding được token chỉ ra. Nếu token bị copy sang một máy không giữ private key tương ứng, chỉ có chuỗi token có thể chưa đủ để sử dụng.

Điều kiện:

- Client certificate/private key được bảo vệ và rotation theo policy.
- TLS handshake và certificate validation đúng.
- Token endpoint và resource server cùng hiểu certificate binding.
- Không chỉ “bật HTTPS” rồi coi token đã được sender-constrained.

**Một số mTLS-bound access token vẫn được gửi qua Authorization theo Bearer scheme** nhưng resource server còn kiểm tra binding ở TLS. Do đó “Bearer” trong header không đủ để quyết định có hay không có một lớp sender constraint.

### 15.2. DPoP: proof-of-possession tại HTTP layer

**DPoP (Demonstrating Proof of Possession)** theo RFC 9449 sử dụng bằng chứng ký gắn với HTTP request và khóa của client. Một request DPoP-bound token có thể mang:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Authorization: DPoP example-access-token-not-real
DPoP: example-signed-proof-not-real
~~~

Đây là cấu trúc minh họa, **không phải proof hợp lệ**. DPoP proof thực cần các claims và chữ ký theo RFC, gắn phương thức HTTP, URI, thời điểm, token hash và nonce khi server yêu cầu. Không tự dựng JWT DPoP bằng string concatenation. Sử dụng thư viện đã hỗ trợ và kiểm tra replay window, key binding và rotation.

### 15.3. DPoP/mTLS không sửa mọi lỗi bảo mật

Sender constraint không tự bảo vệ:

- Secret đã lộ cùng private key.
- SSRF khiến HTTP client hợp lệ tự gửi request sai đích.
- Người dùng/service được cấp scope quá rộng.
- Logic resource server bỏ qua authorization policy.
- Application logs ghi PII hoặc token ở nơi không nên.
- Một request POST bị retry gây side effect trùng nếu upstream không hỗ trợ idempotency.

Vì vậy, vẫn cần **scope minimization, audience validation, TTL, token storage, redirect policy, secure logging và idempotency**.

### 15.4. Khi nào cân nhắc sender-constrained tokens?

| Ngữ cảnh | Cân nhắc |
| --- | --- |
| API dữ liệu ít nhạy cảm, token ngắn hạn, mạng bảo vệ tốt | Bearer qua HTTPS có thể đủ theo threat model. |
| API tài chính/quyền cao, nguy cơ token bị replay | Đánh giá mTLS-bound hoặc DPoP nếu cả hai bên hỗ trợ. |
| Hệ thống có proxy termination và nhiều hops | Xem binding proof có được xác minh tại resource server cuối hay không. |
| Mobile/public client | DPoP có thể giảm tác hại một số kiểu token theft nhưng key storage và threat model vẫn quan trọng. |
| Legacy partner chỉ hỗ trợ Bearer | Bảo vệ qua TLS, least privilege, short TTL, redaction, rotation và giám sát bất thường. |

Không tự bật DPoP ở client khi server chỉ hiểu Bearer; ngược lại, không hạ cấp DPoP/mTLS-bound token thành Bearer thuần để “làm cho API chạy”.

## 16. Phân tích tình huống tích hợp thực tế

Giả sử một ứng dụng đặt hàng có ba upstream:

~~~text
Auth Service:
  https://auth.example.com
  Token endpoint /oauth2/token

Inventory Service:
  https://inventory.example.com
  GET /v1/inventory/{sku}
  Scope: inventory.read

Billing Service:
  https://billing.example.com
  POST /v1/charges
  Scope: billing.charge
~~~

### 16.1. Không dùng một token chung cho mọi API

| Thành phần | Token registration | Audience/scope cần thiết |
| --- | --- | --- |
| Inventory gateway | inventory-client | inventory-api / inventory.read |
| Billing gateway | billing-client | billing-api / billing.charge |
| Token acquisition client | Xác thực tại auth server theo grant | Không dùng resource access token làm client secret |

Nếu authorization server có cơ chế **multi-audience** được thiết kế rõ, token có thể hợp lệ với nhiều API. Nhưng đừng suy từ việc hai API cùng dùng một issuer mà **access token của inventory tự động hợp lệ với billing**. Cần audience, scope và contract cụ thể.

### 16.2. Inventory GET bị 401 sau khi token rotate

Giả sử hàng trăm request đồng thời đã lấy token cũ T1 và gửi tới inventory. Một request nhận **401 invalid_token** vì T1 bị thu hồi:

1. Gateway phân loại 401 và Bearer challenge.
2. Provider kiểm tra token đã dùng có còn là token cache hiện tại không.
3. Một lời gọi xin token mới T2 được thực hiện; các requests khác dùng cùng kết quả khi hợp lý.
4. Retry tối đa một lần GET an toàn, nếu còn deadline.
5. Nếu T2 tiếp tục bị từ chối, không quay về refresh loop.
6. Metrics tách **token_refresh_count** và **resource_401_count**.

Nếu provider vẫn cấp T2 sai audience, vấn đề không nằm ở số retries mà nằm ở **registration/permission**.

### 16.3. Billing POST mất response sau khi đã commit

~~~mermaid
sequenceDiagram
    participant App as Billing HTTP client
    participant API as Billing resource server
    App->>API: POST /v1/charges + Bearer + Idempotency-Key
    API->>API: Xác thực, phân quyền, commit charge
    API--xApp: Response bị mất do reset/timeout
    App->>App: Ghi trạng thái UNKNOWN
    App->>API: Query charge status theo key/id
    API-->>App: Kết quả đã xác nhận
~~~

Một timeout/mất response **không chứng minh server chưa thực hiện giao dịch**. Dù token hợp lệ và retry policy đã áp, thao tác tài chính vẫn cần **idempotency key** được server thực sự hỗ trợ, lưu trạng thái kết quả chưa rõ và đối soát.

### 16.4. Worker dùng nhầm ID token làm Authorization Bearer

Giả sử một ứng dụng đăng nhập được người dùng và nhận ID token có audience là web-client. Developer lấy ID token đó gọi Inventory API, API trả 401:

- Không nên tắt audience validation của Inventory API để request thành công.
- Không tự thêm scope vào payload JWT bằng cách sửa JSON.
- Cần xin **access token đúng audience** cho Inventory API thông qua grant/delegation hợp lệ.
- Nếu API cần user context, phải dùng delegated access token chứ không mượn service credential tùy tiện.

### 16.5. Token endpoint 503 trong lúc resource token sắp hết hạn

Một tình huống khó:

~~~text
10:00:00 token T1 đang còn hạn 90 giây.
10:00:15 token provider bắt đầu refresh trước hạn.
10:00:16 authorization server trả 503.
10:00:17 business request cần gọi inventory.
~~~

Policy có thể chọn tiếp tục dùng T1 **nếu vẫn còn hiệu lực đủ dài cho request** theo contract, đồng thời báo refresh failure và retry token acquisition có giới hạn. Không nên coi T1 đã hết hạn chỉ vì một lần proactive refresh thất bại; ngược lại, **không dùng T1 sau expiry** để che lỗi authorization server.

Với một request có overall deadline 1 giây mà token sắp hết hạn ngay sau đó, không khởi động flow refresh mất 30 giây trên thread xử lý chính. Dùng timeout/budget và fail có cấu trúc khi không có token hợp lệ kịp thời.

### 16.6. Đối tác chuyển từ JWT sang opaque token

Nếu client chỉ **chuyển nguyên token string** và dùng expires_in theo token response, thay đổi định dạng thường không đòi thay đổi gateway. Nếu client **tự decode JWT để lấy scope/aud và tự quyết định permission**, việc chuyển sang opaque sẽ làm hỏng xử lý. Đó là dấu hiệu business logic đã gắn sai trách nhiệm.

Resource server vẫn phải validate token theo implementation được authorization server hỗ trợ. Đừng đổi từ JWT validation sang “tin mọi opaque string” chỉ để client đi qua.

## 17. Kiểm thử Bearer header và token lifecycle

Một unit test chỉ mock method của TokenProvider **không chứng minh Bearer header thật sự được gửi đúng**. Muốn kiểm tra HTTP request structure, hãy dùng server giả lập chạy qua socket như **OkHttp MockWebServer** hoặc **WireMock**. Muốn kiểm tra OAuth token acquisition đầy đủ, cần thêm token endpoint giả lập, provider đúng flow và các ca lỗi 401/403/429/503.

### 17.1. JUnit 5 + MockWebServer xác minh Authorization

Ví dụ dùng **MockWebServer 4.x**, HTTP qua loopback chỉ trong môi trường test:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class BearerHeaderIntegrationTest {
    private MockWebServer server;

    @BeforeEach
    void setUp() throws IOException {
        server = new MockWebServer();
        server.start();
    }

    @AfterEach
    void tearDown() throws IOException {
        server.shutdown();
    }

    @Test
    void sendsBearerTokenOnlyAsAuthorizationHeader()
            throws Exception {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setBody("{\"stock\":3}")
                .addHeader("Content-Type", "application/json"));

        String syntheticToken = "synthetic-test-token";
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(server.url("/v1/inventory/SKU-42").uri())
                .timeout(Duration.ofSeconds(3))
                .header("Authorization", "Bearer " + syntheticToken)
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        RecordedRequest received =
                server.takeRequest(2, TimeUnit.SECONDS);

        assertNotNull(received);
        assertEquals("Bearer synthetic-test-token",
                received.getHeader("Authorization"));
        assertFalse(received.getPath().contains("access_token"));
        assertEquals("GET", received.getMethod());
        assertEquals(200, response.statusCode());
        assertEquals(1, server.getRequestCount());
    }
}
~~~

**Đây là synthetic credential** chỉ dùng trong test. Việc viết chuỗi giả trực tiếp trong test khác với hard-code production access token. Không sử dụng token thật “đã che một phần” trong recorded requests hoặc fixtures: raw CI artifacts vẫn có thể lưu chúng.

**Test này chứng minh header đúng cấu trúc, không chứng minh token hợp lệ** trước authorization server thực. Resource server JWT/opaque phải có test riêng cho issuer, audience, scope, expiry và key validation.

### 17.2. Test redirect không làm lộ Bearer sang host khác

Ở mức client nên đặt một test bảo vệ origin. Ví dụ kiểm tra **JDK redirect policy NEVER**:

~~~java
@Test
void doesNotFollowCrossOriginRedirect() throws Exception {
    MockWebServer destination = new MockWebServer();
    destination.start();

    try {
        server.enqueue(new MockResponse()
                .setResponseCode(302)
                .addHeader("Location",
                        destination.url("/private").toString()));

        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(server.url("/redirect").uri())
                .header("Authorization", "Bearer synthetic-test-token")
                .GET()
                .build();

        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());

        assertEquals(302, response.statusCode());
        assertEquals(1, server.getRequestCount());
        assertEquals(0, destination.getRequestCount());
    } finally {
        destination.shutdown();
    }
}
~~~

Đặt method test này vào lớp **BearerHeaderIntegrationTest** ở trên, vì nó dùng field server đã được khởi tạo trong @BeforeEach. Test chứng minh **không follow redirect** nên đích không nhận Bearer token. Nó chưa chứng minh policy của client cấu hình follow redirect có chọn lọc; nếu ứng dụng cần follow thật, viết thêm test với **hai origins** và assert Authorization bị loại khỏi request tới origin không được phép.

### 17.3. Unit test cache token chống concurrent refresh

Dựa trên **CachedTokenProvider** và **IssuedAccessToken** ở mục 10:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

@Test
void concurrentCallsReuseOneFreshToken() throws Exception {
    Clock fixed = Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC);
    AtomicInteger tokenRequests = new AtomicInteger();

    CachedTokenProvider provider = new CachedTokenProvider(
            () -> {
                tokenRequests.incrementAndGet();
                return new IssuedAccessToken(
                        "synthetic-token",
                        fixed.instant().plusSeconds(3600));
            },
            fixed);

    ExecutorService executor = Executors.newFixedThreadPool(8);
    try {
        List<Future<String>> futures = new ArrayList<>();
        for (int i = 0; i < 32; i++) {
            futures.add(executor.submit(provider::getAccessToken));
        }

        for (Future<String> future : futures) {
            assertEquals("synthetic-token",
                    future.get(3, TimeUnit.SECONDS));
        }
        assertEquals(1, tokenRequests.get());
    } finally {
        executor.shutdownNow();
    }
}
~~~

Ví dụ kiểm tra **chung một cache key trong một JVM**. Nếu có nhiều application instances, mỗi instance có cache riêng nên tổng token requests có thể nhiều hơn một. Muốn distributed single-flight cần cơ chế chia sẻ/coordination riêng, và phải cân nhắc bảo vệ refresh token/secret trong shared storage.

### 17.4. Test invalid_token và insufficient_scope không giống nhau

Một token-aware gateway nên được kiểm thử với hai phản hồi:

~~~java
MockResponse invalidToken = new MockResponse()
        .setResponseCode(401)
        .addHeader("WWW-Authenticate",
                "Bearer realm=\"inventory\", error=\"invalid_token\"");

MockResponse insufficientScope = new MockResponse()
        .setResponseCode(403)
        .addHeader("WWW-Authenticate",
                "Bearer realm=\"inventory\", "
                        + "error=\"insufficient_scope\", "
                        + "scope=\"inventory.write\"");
~~~

Test nghiệp vụ nên khẳng định:

| Case | TokenProvider | HTTP attempts | Kết quả |
| --- | --- | --- | --- |
| GET nhận 401 invalid_token, token mới hợp lệ | Invalidate token đã dùng, reacquire một lần. | Tối đa 2 theo policy. | Trả GET result nếu replay an toàn. |
| GET nhận 401 lần thứ hai | Không refresh loop. | Không vượt 2. | Lỗi auth được phân loại. |
| POST body không replay được nhận 401 | Không mù quáng retry. | Theo contract, thường 1. | Báo auth failure hoặc kết quả không chắc khi đã gửi. |
| 403 insufficient_scope | Không reacquire cùng scopes vô hạn. | 1. | Authorization failure. |
| 429 quota exceeded | Không coi là token hết hạn. | Retry chỉ theo Retry-After/deadline. | Rate-limited outcome. |
| 503 service unavailable | Không xin token mới mặc định. | Backoff/attempts theo business policy. | Transient upstream error. |

**Không dùng cách kiểm tra chuỗi chứa chữ invalid_token** làm parser WWW-Authenticate production duy nhất: header có thể chứa nhiều challenges/parameters, quoting và escaping. Dùng thư viện/parser phù hợp RFC hoặc security integration đã xử lý đúng kiểu challenge.

### 17.5. Resource server tests khác client header tests

Một test có thể chứng minh HTTP client gửi **Bearer synthetic-token** đúng, nhưng token này không nhất thiết hợp lệ. Resource server cần test riêng:

1. Không có token → 401 Bearer challenge.
2. Token sai chữ ký hoặc không hỗ trợ algorithm → 401.
3. Token đã hết exp hoặc chưa tới nbf → từ chối.
4. Token **issuer** không tin cậy → từ chối.
5. Token **audience** hướng tới API khác → từ chối.
6. ID token có audience của OIDC client → không nhận như API access token.
7. Access token hợp lệ nhưng thiếu scope → 403.
8. Token có scope đúng nhưng tenant/resource ownership sai → 403 hoặc response được business contract quy định.
9. JWT key rotation/introspection thất bại → xử lý fail-closed hoặc policy đã phê duyệt.
10. mTLS/DPoP-bound token không có proof/binding đúng → từ chối.

Những phép thử này thuộc **resource server/auth integration**, không tự được bảo đảm bởi code setBearerAuth của HTTP client.

### 17.6. Kiểm thử token acquisition endpoint

Token endpoint giả lập nên cho phép test:

- **200** với Bearer token và expires_in đủ dài.
- **200** thiếu access_token hoặc token_type không hỗ trợ.
- **400 invalid_client** hoặc client authentication failure.
- **429 Retry-After** để chứng minh provider không retry ngay.
- **503** rồi phục hồi với backoff có giới hạn.
- Headers đến chậm; body trả một phần hoặc bị reset.
- Clock skew và expiry ngắn hơn thời gian một business call.
- Hai requests đồng thời xin token cùng một registration.
- Một 401 cũ không xóa token mới sau rotation.
- Response body/token không xuất hiện trong logs hay exceptions.

Sử dụng mock token endpoint **riêng với mock resource server**. Nếu cả hai nằm trên một mock host và dùng chung interceptor, test có thể bỏ sót việc token endpoint nhận nhầm Authorization của resource API. Để kiểm tra ranh giới, dùng **hai servers/ports** hoặc hai origins giả lập.

## 18. Ma trận kiểm thử Bearer và credential isolation

| # | Kịch bản | Điều cần chứng minh |
| --- | --- | --- |
| 1 | GET có access token Bearer hợp lệ | Authorization header đúng; response body được tiêu thụ. |
| 2 | Client ID điền thay access token | API từ chối; không coi client ID là token. |
| 3 | Client secret điền thay access token | API từ chối; test không dùng secret thật. |
| 4 | Refresh token gắn vào resource API | Bị từ chối theo contract; không dùng refresh token làm access token. |
| 5 | ID token dùng thay access token | Bị từ chối do token purpose/audience. |
| 6 | Access token opaque | Client không bắt buộc parse JWT; header hoạt động. |
| 7 | JWT sai issuer | Resource server từ chối. |
| 8 | JWT sai audience | Resource server từ chối, dù signature hợp lệ. |
| 9 | JWT hết hạn | Resource server từ chối; provider lấy token mới trước khi gửi nếu có thể. |
| 10 | Token scope chỉ read nhưng gọi write | 403 insufficient_scope; không retry cùng token vô hạn. |
| 11 | Không có Authorization | 401 Bearer challenge khi API yêu cầu token. |
| 12 | 401 invalid_token lần đầu | Reacquire có điều kiện, một lần replay nếu an toàn. |
| 13 | 401 vẫn tồn tại sau reacquire | Dừng refresh loop; báo lỗi phân loại. |
| 14 | 429 + Retry-After | Không coi là auth failure; kiểm soát rate và deadline. |
| 15 | 503 từ resource API | Retry/backoff riêng, không refresh token mặc định. |
| 16 | Token endpoint 503 | Token provider backoff/timeout và không bão refresh. |
| 17 | Nhiều callers cùng token sắp hết hạn | Single-flight refresh/cache theo key. |
| 18 | Request cũ T1 nhận 401 sau khi cache có T2 | Không xóa T2. |
| 19 | Multi-tenant A/B | Không dùng token A trong request B. |
| 20 | Cross-origin redirect | Token không tới redirect target không được phép. |
| 21 | HTTPS → HTTP redirect | Không downgrade credential sang plaintext HTTP. |
| 22 | Absolute URI override baseUrl | Origin check ngăn gửi token tới host lạ. |
| 23 | SSRF qua host được redirect/DNS | Policy xét đích kết nối và allowlist. |
| 24 | HTTP wire logging bật debug | Authorization được redact trước khi log. |
| 25 | Failed request exception | Không chứa token/secret/raw response nhạy cảm. |
| 26 | Proxy yêu cầu Proxy-Authorization | Không nhầm proxy credentials với resource Bearer. |
| 27 | Token endpoint nhận request | Không bị resource Bearer interceptor gắn token. |
| 28 | mTLS-bound token không có client cert phù hợp | Resource server từ chối theo binding. |
| 29 | DPoP token thiếu proof/sai HTTP URI | Resource server từ chối. |
| 30 | Caller cancel khi token acquisition | Không tiếp tục gửi business request sau deadline; tài nguyên được cleanup. |
| 31 | POST mất response sau khi đã commit | Không tạo side effect trùng, đối soát trạng thái. |
| 32 | Token refresh có expires_in cực ngắn | Provider không loop liên tục và xử lý TTL/skew hợp lý. |

### 18.1. Không cần 32 ca vào một unit test

Có thể chia thành:

- **Unit tests**: cache key, expiry, race, header construction, retry decision.
- **Integration tests**: JDK/RestClient/WebClient/OkHttp qua socket, redirect, status challenge và token endpoint giả.
- **Security tests**: resource server JWT/opaque validation, scope/tenant, sender constraint.
- **Load tests**: concurrent refresh, 401 storm, token endpoint 429/503, pool saturation.
- **Operational tests**: redaction trong logs/tracing/metrics, secret rotation và certificate renewal.

Chỉ mock một response 200 không đủ chứng minh access token thật có được authorization server cấp đúng scope; chỉ assert 401 không đủ để phân biệt **token invalid** với **token không đủ scope**.

## 19. Observability: đo authentication mà không làm lộ credential

Ứng dụng tích hợp thường có hai kênh network độc lập:

1. **Token acquisition** đến authorization server.
2. **Business API call** đến resource server.

Nếu cùng báo “HTTP 401” mà không phân biệt nguồn, đội vận hành có thể refresh access token mặc dù **client credentials đã hết hiệu lực**, hoặc sửa client secret khi vấn đề thật là **resource API thiếu scope**.

### 19.1. Những chỉ số nên có

| Metric | Phạm vi | Mục đích |
| --- | --- | --- |
| **token_acquire_success / failure** | Authorization server. | Theo dõi token endpoint và client authentication. |
| **token_acquire_latency** | Authorization server. | Phát hiện token endpoint chậm. |
| **token_cache_hit / miss** | Token provider. | Phân biệt vấn đề cache và request rate tới token endpoint. |
| **token_refresh_count** | Token provider. | Phát hiện stampede hoặc expiry config quá ngắn. |
| **token_refresh_failure** | Token provider. | Cảnh báo authentication dependency đang lỗi. |
| **resource_http_401** | Resource server. | Phát hiện Bearer invalid/missing hoặc challenge khác. |
| **resource_http_403** | Resource server. | Phát hiện scope/authorization policy sai. |
| **resource_http_429 / 503** | Resource server. | Phân biệt quota/overload với token expiry. |
| **replay_after_invalid_token** | Gateway. | Số lần xin lại token rồi replay an toàn. |
| **replay_exhausted** | Gateway. | Tránh vòng lặp 401 kéo dài. |
| **local_origin_rejection** | HTTP client. | Credential không được gửi tới host lạ. |
| **token_redaction_violation** | Security test/audit. | Cảnh báo raw credential xuất hiện trong logs/test. |

**Không đưa access token, client secret, refresh token, ID token, raw user ID hoặc token hash chưa được đánh giá** làm metric labels. Token hash có thể liên kết hoạt động giữa các sự kiện và cũng là dữ liệu nhạy cảm tùy threat model.

### 19.2. Một request trace đúng ngữ nghĩa

~~~text
operation = inventory.getSku
upstream = inventory
oauth_registration = inventory-client
auth_scheme = Bearer
token_cache = HIT
token_expiry_bucket = 5m_to_15m
http_status = 200
attempt_count = 1
total_latency = 180ms
credential_value = REDACTED
~~~

Khi token endpoint bị lỗi:

~~~text
operation = inventory.getSku
oauth_registration = inventory-client
token_cache = MISS
token_acquire_outcome = TIMEOUT
resource_request_sent = false
http_status = absent
failure_kind = token_acquisition_timeout
credential_value = REDACTED
~~~

Đây là hai trường hợp khác nhau. Nếu resource request **chưa gửi**, không gán “inventory HTTP 503” chỉ vì token endpoint trả 503. Tracing nên tạo spans/timing riêng cho token acquisition và business HTTP call.

### 19.3. Mẫu debug runbook khi 401 tăng

1. Kiểm tra **401 phát sinh từ resource API hay token endpoint**.
2. Xác định request có thực sự gắn Authorization Bearer không, **không in giá trị token**.
3. Xác định **client registration, tenant, audience và scope mong đợi**.
4. Xem **WWW-Authenticate** có invalid_token hoặc challenge khác không.
5. Kiểm tra thời gian token expiry, clock skew, issuer và key rotation tại resource server.
6. So sánh token cache hit/miss và số lần token endpoint cấp mới.
7. Kiểm tra có request redirect/host override khiến token không tới đích đúng không.
8. Nếu nhiều concurrent 401, xem stale-token invalidation race.
9. Nếu sau refresh vẫn 401, dừng loop và chuyển điều tra registration/authorization policy.
10. Không xuất token thật vào ticket, Slack/chat hoặc email; dùng trace ID và dữ liệu sanitized.

### 19.4. Khi 403 tăng, điều tra quyền thay vì expiry

Một 403 có thể xuất phát từ thiếu scope hoặc business authorization:

- Operation vừa đổi từ **inventory.read** sang yêu cầu **inventory.write**?
- Client registration có được cấp scope mới không?
- Resource server có kiểm tra tenant/owner đúng không?
- API đang từ chối vì policy/role/certificate binding khác scope?
- Có phải token thực ra dành cho audience khác và resource server ánh xạ status khác?

Không tự nâng scope sang **admin** chỉ để 403 biến mất. Quyền được cấp phải được kiểm soát ở authorization server và review theo least privilege.

### 19.5. Khi client secret bị lộ

Nếu credential bí mật vô tình được gửi sang resource API hoặc ghi vào logs:

1. Ghi nhận incident và loại dữ liệu bị lộ, không sao chép secret vào báo cáo.
2. Xác định phạm vi logs, CI artifacts, traces, heap dumps và hệ thống lưu trữ bị ảnh hưởng.
3. Thu hồi/rotate secret hoặc token theo quy trình tổ chức; kiểm tra tác động tới các dịch vụ đang dùng.
4. Sửa chính sách request headers/origin và redaction.
5. Kiểm tra mọi nơi đã sao chép credential và thông báo theo quy định.
6. Viết regression test để không tái diễn.

**Không coi việc xóa một dòng log khỏi dashboard là đã loại bỏ mọi bản sao secret**. Logs và traces có thể được gửi tới nhiều hệ thống lưu trữ khác nhau.

## 20. Những nhầm lẫn và anti-pattern phổ biến

| Nhầm lẫn | Rủi ro | Cách sửa |
| --- | --- | --- |
| **Access token không phải credential vì khác password.** | Lộ token vẫn cho phép người khác dùng quyền được cấp. | Bảo vệ Bearer như secret ngắn hạn. |
| **Client ID là client secret.** | Nhầm định danh công khai với bí mật. | Phân biệt registration metadata và authentication secret. |
| **Gắn client secret vào Bearer header của API.** | Lộ secret tới sai endpoint. | Dùng client secret chỉ cho token endpoint theo contract. |
| **Gửi refresh token cho resource API.** | Lộ credential dài hạn và request thất bại. | Chỉ dùng refresh token tại token endpoint. |
| **Gửi ID token để gọi API vì ID token cũng là JWT.** | Sai audience/token purpose. | Dùng access token dành cho resource API. |
| **JWT decode thành công nghĩa signature hợp lệ.** | Chấp nhận token giả hoặc bị sửa. | Resource server verify signature/issuer/audience/type. |
| **Mọi access token đều là JWT.** | Client hỏng khi provider phát opaque token. | Token string là opaque với HTTP client, dùng expiry metadata. |
| **Cùng issuer nghĩa cùng audience.** | Token API này bị gửi tới API khác. | Xin token đúng aud/scope. |
| **Scope read cho phép mọi tenant.** | Lộ dữ liệu đa tenant. | Resource-level authorization bổ sung scope. |
| **Nhúng token thật vào source/config công khai.** | Lộ credential qua repository/CI. | Secret store và token provider. |
| **Gắn token khi khởi tạo client rồi không cập nhật.** | Token hết hạn sau thời gian chạy lâu. | Provider có expiry/skew, lấy token khi gửi. |
| **Mọi 401 đều cần refresh vô hạn.** | Token endpoint storm, vòng lỗi kéo dài. | Kiểm tra challenge, giới hạn một lần reacquire/replay. |
| **403 là token hết hạn.** | Retry vô ích, che lỗi phân quyền. | Xem insufficient_scope và business policy. |
| **429/503 nghĩa cần xin token mới.** | Làm token endpoint quá tải, không giảm quota. | Retry/backoff/rate limiter theo status. |
| **401 cũ xóa cache token mới.** | Refresh stampede, race condition. | invalidateIfCurrent(usedToken). |
| **Cache một token toàn bộ tenants.** | Cross-tenant credential leakage. | Cache theo registration/audience/principal/tenant. |
| **WebClient filter lấy token bằng block() trên event loop.** | Chặn xử lý I/O reactive. | Dùng provider reactive hoặc isolate blocking đúng cách. |
| **Interceptor gọi token endpoint qua chính client đó.** | Đệ quy hoặc gửi Bearer nhầm host. | Token client riêng, credential riêng. |
| **Default OAuth client tự gắn token vào mọi request.** | Lộ token sang host không liên quan. | Client theo upstream, explicit registration, origin check. |
| **Bearer query parameter cho tiện debug.** | Query xuất hiện trong logs/history/referrer. | Dùng Authorization header qua HTTPS. |
| **Tin mặc định redirect sẽ luôn strip Authorization.** | Credential forwarding không phù hợp. | Tắt/kiểm soát redirects, kiểm thử hai origins. |
| **HTTPS ở client nghĩa mọi hop đều bảo vệ token.** | Proxy termination/logs có thể lộ secret. | Threat model các hops, redaction và TLS nội bộ. |
| **Bật trust-all certificate để chữa 401.** | Mất bảo vệ TLS, không sửa token. | Sửa certificate/trust đúng cách. |
| **Retry POST sau timeout nghĩa không có side effect.** | Tạo thanh toán/đơn hàng trùng. | Idempotency contract và reconciliation. |
| **Access token sống tới exp nên không cần expiry skew.** | Race về đồng hồ/độ trễ khiến 401 tăng. | Refresh sớm theo TTL phù hợp. |
| **Một 401 chứng minh token chắc chắn bị revoke.** | Có thể sai issuer/aud/scheme/URL. | Phân tích challenge và cấu hình. |
| **Một unit test mock header chứng minh OAuth security.** | Resource server chưa validate chữ ký/quyền. | Thêm security/integration tests. |
| **Bearer thuần có proof-of-possession.** | Token bị đánh cắp có thể replay. | Đánh giá mTLS/DPoP sender constraint nếu cần. |

## 21. Checklist triển khai HTTP client dùng Bearer token

1. **Xác định đúng security scheme** của API: OAuth 2.0 Bearer, API key, Basic, mTLS, DPoP hay proprietary.
2. **Phân biệt client ID, client secret, password, access token, refresh token và ID token** trong data model và logs.
3. **Chọn OAuth grant đúng ngữ cảnh**: client credentials cho service identity hoặc authorization code + PKCE cho user delegation phù hợp.
4. **Không sử dụng password grant cho thiết kế mới**; nếu hệ thống cũ buộc dùng, cần đánh giá và kế hoạch thay thế.
5. **Chỉ gửi client secret tới authorization server/token endpoint** theo client authentication method đã thỏa thuận.
6. **Chỉ gửi access token tới đúng resource server origin và audience**; validate absolute URL override và redirect target.
7. **Dùng HTTPS với hostname/certificate validation**; không trust-all trong production.
8. **Không đưa access token vào query string, logs, traces, metrics, heap dumps có quyền truy cập rộng hoặc source code**.
9. **Xin scope tối thiểu**, phân tách tokens theo operation và multi-tenant principal.
10. **Chọn token provider có lifecycle và cache key đúng**; không dùng cache global cho nhiều audiences.
11. **Dùng expires_in/expiry metadata và clock skew** để chủ động xin lại token trước khi hết hạn.
12. **Dùng single-flight acquisition khi nhiều callers đồng thời**; tránh token endpoint stampede.
13. **Invalidate token có điều kiện** để 401 cũ không làm mất token vừa được rotate.
14. **Tách token endpoint HTTP client khỏi resource HTTP client** để tránh interceptor recursion và credential leakage.
15. **Phân biệt 401 invalid_token với 403 insufficient_scope** và kiểm tra WWW-Authenticate phù hợp.
16. **Không refresh trên mọi 401**; giới hạn số reacquire/replay và dừng khi token mới vẫn bị từ chối.
17. **Không nhầm 429/503 với token hết hạn**; tôn trọng Retry-After, backoff, jitter và overall deadline.
18. **Không retry POST thiếu idempotency**; nếu kết quả không rõ, tra cứu/reconcile theo contract.
19. **Không block Netty event loop** trong reactive token provider/authorized client flow.
20. **Theo dõi token acquisition latency/cache/refresh và resource 401/403 riêng**, không có raw token values.
21. **Kiểm thử qua socket thật** cho Authorization header, redirects, response body, 401 challenge và token endpoint.
22. **Kiểm thử resource server** với issuer/aud/exp/scope, opaque/JWT, key rotation và các binding nếu áp dụng.
23. **Đặt timeout và quota cho token endpoint** cũng như resource API; không cho một dependency auth hỏng làm treo toàn service.
24. **Đánh giá mTLS-bound/DPoP** khi nguy cơ token replay lớn và cả client/server hỗ trợ.
25. **Thiết kế secret rotation/revocation và response incident** trước khi đưa lên production.

### Câu hỏi tự kiểm tra

1. Access token có phải là credential không? Nó khác password/client secret ở điểm nào?
2. Vì sao không dùng client secret làm Bearer token khi gọi resource API?
3. Nếu OAuth response có refresh_token, tại sao không gửi nó tới API inventory?
4. ID token và JWT access token cùng có ba phần encoded, vì sao không được hoán đổi?
5. Resource server cần kiểm tra khác nhau giữa **audience** và **scope** như thế nào?
6. Một token JWT đã decode được có đồng nghĩa chữ ký được xác minh chưa?
7. Nếu provider đổi từ JWT sang opaque token, HTTP client nên thay đổi gì?
8. Với client credentials, secret được dùng tại token endpoint theo cơ chế nào?
9. Khi nào nên dùng authorization code + PKCE thay vì client credentials?
10. Một WebClient filter gắn Bearer lên mọi HTTPS host có an toàn không? Vì sao?
11. Access token có expires_in 60 giây; refresh skew 45 giây có ảnh hưởng gì tới cache hit và token acquisition rate?
12. Hai callers cùng token T1 nhận 401, nhưng caller A đã refresh thành T2; caller B nên làm gì?
13. HTTP 401 invalid_token và 403 insufficient_scope khác nhau về policy thế nào?
14. Khi inventory API trả HTTP 429 kèm Retry-After, có nên xin access token mới ngay không?
15. Tại sao redirect từ inventory API tới CDN khác host có thể làm lộ Bearer token?
16. HTTPS có bảo đảm token không xuất hiện trong reverse proxy logs không?
17. DPoP hoặc mTLS certificate-bound token bổ sung điều gì so với Bearer token thuần?
18. Một POST mất response sau khi đã gửi Bearer token hợp lệ: có thể coi giao dịch chưa commit không?
19. Một test MockWebServer xác nhận Authorization header đã đủ chứng minh token hợp lệ chưa?
20. Những metrics nào cho biết 401 storm xuất phát từ token cache, registration sai hoặc resource authorization policy?

**Kết luận:** **Access token** khác **username/password, client secret, refresh token và ID token** về mục đích và nơi sử dụng, nhưng **Bearer access token vẫn là một credential nhạy cảm** vì bất kỳ ai có nó có thể sử dụng quyền được cấp trong thời gian hiệu lực. Thiết kế HTTP client tin cậy phải xin token bằng grant phù hợp, lưu/cache/token rotate có kiểm soát, gửi token chỉ tới đúng **origin/audience**, xử lý **401/403** theo ngữ nghĩa, không retry thao tác ghi thiếu idempotency, che token khỏi logs và kiểm thử cả **authentication** lẫn **authorization** trên đường HTTP thật.

### Tài liệu tham khảo

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — Bearer scheme, Authorization header, WWW-Authenticate và security considerations.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749) — OAuth roles, grants, access/refresh token và token endpoint.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700) — security guidance và thực hành hiện đại cho OAuth.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636) — PKCE và authorization code flow.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414) — token endpoint và provider metadata.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068) — JWT access token và các yêu cầu profile.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725) — JWT validation, algorithm, issuer/audience và tránh token confusion.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) — kiểm tra opaque/token state theo contract.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009) — thu hồi token.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705) — mTLS-bound token và client authentication.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449) — proof-of-possession ở tầng HTTP.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) — ID token, authentication và OIDC roles.
- [Spring Security — OAuth 2.0 Client (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html) — client registrations, authorized clients và OAuth2AuthorizedClientManager.
- [Spring Security — OAuth 2.0 Client (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/client/index.html) — reactive OAuth2 authorized client support.
- [Spring Security — OAuth 2.0 Resource Server (JWT)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html) — issuer/JWT validation tại resource server.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient và HTTP request configuration.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive request/response và filters.
- [Java SE 21 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html) — request headers, URI và timeout.
- [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/) — application/network interceptor behavior.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — HTTP integration testing qua socket.
