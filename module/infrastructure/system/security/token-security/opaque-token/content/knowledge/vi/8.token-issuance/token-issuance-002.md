# Token endpoint trong quy trình cấp opaque access token

> **Chương:** Token issuance  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu bài học:** Hiểu chức năng **token endpoint** của Authorization Server trong OAuth 2.0, cách Client yêu cầu access token và cách server xác minh grant trước khi phát hành **opaque access token**. Sau bài này, người học có thể giải thích request/response, xử lý lỗi, ràng buộc scope/audience/thời hạn, quan hệ với introspection, thu hồi và caching, đồng thời nhận diện các điểm cần bảo vệ khi thiết kế hệ thống.

## 1. Token endpoint là gì?

**Token endpoint** là giao diện của **Authorization Server (AS)** mà OAuth Client gọi để xin access token dựa trên một **authorization grant** hợp lệ hoặc dựa trên thông tin xác thực Client đối với một grant cho phép. Đây là điểm AS đưa quyết định cấp quyền thành một access token có thể sử dụng tại Resource Server (RS).

Theo [RFC 6749, mục 3.2](https://www.rfc-editor.org/rfc/rfc6749#section-3.2), token endpoint được sử dụng để lấy access token và có thể được sử dụng để lấy refresh token. Trong OAuth 2.0, Client gửi yêu cầu token bằng **HTTP POST**. Các tham số thông thường được mã hóa theo **application/x-www-form-urlencoded** trong request body; một số extension grant có thêm tham số riêng.

Ví dụ ở mức khái niệm:

~~~text
Client --(POST grant + Client authentication nếu cần)--> Token endpoint / AS
Client <--(access_token, token_type, expires_in, scope...)-- Token endpoint / AS

Client --(Authorization: Bearer opaque-token)--> Resource API / RS
RS --(introspection nếu cần)--> Authorization Server
~~~

Ba trách nhiệm khác nhau cần phân biệt:

| Vai trò | Công việc |
|---|---|
| **Client** | Chứng minh quyền xin token, nhận token và dùng token trong phạm vi được cấp |
| **Token endpoint / AS** | Xác minh Client, grant và chính sách; sinh token; lưu trạng thái; trả phản hồi cấp token |
| **Resource Server** | Xác minh token khi nhận request API, kiểm tra scope/audience và quyền trên tài nguyên |

**Không gửi access token đến token endpoint để yêu cầu RS phục vụ tài nguyên.** Access token dùng để gọi Resource API; token endpoint giải quyết **việc cấp hoặc thay thế token** theo grant tương ứng. Token endpoint cũng **không phải introspection endpoint**: introspection phục vụ bên được phép kiểm tra trạng thái token, thường là RS.

### 1.1. Vì sao token endpoint đặc biệt quan trọng với opaque token?

Opaque access token là giá trị mà RS không được tự đọc cấu trúc bên trong để biết hiệu lực hoặc quyền. Token endpoint tại AS phải bảo đảm rằng sau khi phát hành:

- Giá trị token đủ khó đoán và được bảo vệ như một credential.
- Quyền đã cấp (scope), API đích (audience), Client/chủ thể liên quan và thời hạn được ghi nhận nhất quán.
- AS có nguồn trạng thái đáng tin cậy để **introspection** có thể xác minh token.
- Sự kiện thu hồi hoặc hết hạn có thể khiến token bị từ chối theo chính sách.
- RS không nhận quyền rộng hơn quyền mà AS đã phát hành, kể cả khi caching hay khi AS gặp lỗi.

Nếu token endpoint trả thành công nhưng AS chưa lưu được trạng thái token, RS có thể không xác minh được access token vừa cấp. Vì vậy, quyết định cấp token, lưu trạng thái và khả năng tra cứu sau cấp phải được thiết kế cùng nhau.

## 2. Token endpoint trong luồng OAuth 2.0

Tùy grant, Client có thể trải qua luồng authorization endpoint trước khi gọi token endpoint. Một ví dụ điển hình với **Authorization Code + PKCE**:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as OAuth Client
    participant A as Authorization Server
    participant R as Resource Server

    U->>C: Yêu cầu truy cập chức năng
    C->>A: Authorization request (scope, resource, PKCE challenge)
    A->>U: Xác thực và lấy ủy quyền khi cần
    U-->>A: Cho phép theo chính sách
    A-->>C: Authorization code qua redirect đã đăng ký
    C->>A: POST token endpoint: code + code_verifier
    A->>A: Xác minh Client, code, PKCE, policy
    A-->>C: Opaque access token và thông tin cấp token
    C->>R: API request + Bearer access token
    R->>A: Introspection (cache miss)
    A-->>R: active, scope, audience, exp...
    R->>R: Xác minh token và quyền tài nguyên
    R-->>C: Dữ liệu hoặc lỗi phù hợp
~~~

Ở luồng **client_credentials**, Client có thể gọi thẳng token endpoint mà không có authorization code và không có bước người dùng đồng ý trong từng lần cấp. Với **refresh_token**, Client dùng refresh token do AS cấp trước đó để yêu cầu access token mới.

**Token endpoint không tự xác thực người dùng trong mọi grant.** Cách Client có quyền xin token phụ thuộc vào cơ chế ủy quyền cụ thể; chẳng hạn authorization code phản ánh một quy trình xác thực/ủy quyền trước đó, còn client_credentials dựa vào danh tính và quyền của ứng dụng.

## 3. Địa chỉ endpoint, phương thức HTTP và định dạng

### 3.1. Tìm token endpoint bằng cấu hình tin cậy

Một AS có thể công bố metadata thông qua **OAuth 2.0 Authorization Server Metadata** theo [RFC 8414](https://www.rfc-editor.org/rfc/rfc8414). Ví dụ các trường minh họa:

~~~json
{
  "issuer": "https://auth.example.vn",
  "authorization_endpoint": "https://auth.example.vn/oauth2/authorize",
  "token_endpoint": "https://auth.example.vn/oauth2/token",
  "introspection_endpoint": "https://auth.example.vn/oauth2/introspect",
  "revocation_endpoint": "https://auth.example.vn/oauth2/revoke",
  "grant_types_supported": [
    "authorization_code",
    "refresh_token",
    "client_credentials"
  ],
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "private_key_jwt"
  ]
}
~~~

Đây chỉ là ví dụ; các phương thức được hỗ trợ phụ thuộc AS. Client phải biết và tin cậy **issuer** cũng như cách lấy metadata. **Không chọn token endpoint từ URL do một request không đáng tin tùy ý chỉ định**, vì có thể dẫn đến gửi authorization code, refresh token hoặc Client secret tới một máy chủ của kẻ tấn công.

Thông thường endpoint được triển khai dưới HTTPS. **TLS** rất quan trọng vì token endpoint xử lý dữ liệu có thể bị lợi dụng trực tiếp: authorization code, refresh token, thông tin xác thực Client và access token mới.

### 3.2. Cấu trúc một yêu cầu token

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders%3Aread
~~~

Đây là ví dụ rút gọn nhằm chỉ rõ cách gửi body; một Client **confidential** thực tế phải xác thực với AS theo phương thức được đăng ký, ví dụ Basic, private_key_jwt hoặc mTLS. Không được triển khai client_credentials chỉ với một client_id không được xác thực.

Các lưu ý về HTTP:

- Dùng **POST**, không đưa grant, code hoặc refresh token vào query string.
- Với grant chuẩn, body thường là **application/x-www-form-urlencoded** theo yêu cầu giao thức.
- Xác thực Client bằng cơ chế đã đăng ký; tránh đưa Client secret trong body khi có phương thức an toàn hơn và AS hỗ trợ.
- Giới hạn kích thước request, thời gian xử lý và số lần thử.
- Dùng JSON ở phản hồi token thành công theo OAuth 2.0; không yêu cầu Resource Server giải mã token opaque để hiểu dữ liệu này.
- Bảo vệ phản hồi token khỏi lưu cache ngoài ý muốn và khỏi log chứa credential.

### 3.3. Các tham số cốt lõi

| Tham số | Ý nghĩa | Lưu ý |
|---|---|---|
| **grant_type** | Xác định grant đang sử dụng | Giá trị phải được AS hỗ trợ và Client được phép sử dụng |
| **code** | Authorization code của authorization_code grant | Code phải chưa hết hạn, chưa dùng và gắn đúng Client |
| **redirect_uri** | Redirect URI liên quan authorization code | Phải đáp ứng các ràng buộc khớp với request cấp code khi áp dụng |
| **code_verifier** | Bí mật PKCE dùng ở bước đổi code | AS phải xác minh so với code_challenge đã ghi nhận |
| **refresh_token** | Credential xin access token mới | Chỉ dùng ở refresh_token grant; ràng buộc đúng Client/grant |
| **scope** | Scope đề nghị hoặc giới hạn quyền xin cấp | Không được tự mở rộng quyền đã ủy quyền |
| **resource** | Đích tài nguyên trong phần mở rộng RFC 8707 | AS phải xác minh resource được Client và grant cho phép |
| **Client authentication** | Bằng chứng xác thực Client | Tùy loại Client và phương thức đã đăng ký |

Không phải mọi grant dùng mọi tham số. Ví dụ client_credentials không có **code** hoặc **code_verifier**, trong khi refresh_token không dùng authorization code cũ.

## 4. Authorization Code + PKCE tại token endpoint

Authorization Code thường dùng với ứng dụng có người dùng tương tác. **PKCE** theo [RFC 7636](https://www.rfc-editor.org/rfc/rfc7636) bảo vệ authorization code khỏi việc bị đổi token bởi bên không có **code_verifier** tương ứng.

### 4.1. Trước khi gọi token endpoint

Client đã bắt đầu authorization request và gửi **code_challenge** cùng phương thức (thường **S256**) đến authorization endpoint. AS xác thực/ủy quyền theo chính sách rồi trả authorization code qua redirect URI hợp lệ.

Authorization code **không phải access token**. Nó là credential ngắn hạn, gắn với Client, redirect URI, PKCE và ngữ cảnh ủy quyền. Code phải có thời hạn ngắn và chỉ được dùng một lần.

### 4.2. Yêu cầu đổi code

Ví dụ Client public gửi request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_EXAMPLE_ONCE&
redirect_uri=https%3A%2F%2Fapp.example.vn%2Fcallback&
client_id=order-web&
code_verifier=VERIFIER_EXAMPLE_NOT_A_REAL_SECRET
~~~

Các dòng được ngắt chỉ để đọc dễ hơn; body thực tế là chuỗi form encoding hợp lệ. **code_verifier** trong ví dụ chỉ là placeholder, không đáp ứng mô tả chiều dài và entropy PKCE để chạy thật.

Nếu Client là **confidential**, nó phải thực hiện Client authentication theo phương thức đã đăng ký. **PKCE không tự thay thế việc xác thực Client** khi Client bắt buộc phải xác thực.

### 4.3. Các kiểm tra phải diễn ra tại AS

1. **Grant được cho phép:** Client đăng ký authorization_code, không bị khóa.
2. **Code hợp lệ:** code được phát hành bởi AS, chưa hết hạn, chưa sử dụng và gắn đúng Client.
3. **Redirect URI:** đáp ứng các ràng buộc cần kiểm tra theo authorization request và registration.
4. **PKCE:** AS tính và so sánh giá trị từ code_verifier với code_challenge ban đầu, theo phương thức được phép.
5. **Consent và quyền:** code phản ánh quyền đã được cho phép; không cấp scope hoặc audience vượt ngữ cảnh ủy quyền.
6. **Trạng thái chính sách:** người dùng/Client/grant không bị vô hiệu hóa trong thời gian chuyển bước.
7. **Tính một lần:** đổi code thành công làm code không còn có thể dùng lại; xử lý đồng thời phải bảo vệ điều này.

Ví dụ: attacker chiếm được authorization code nhưng không có code_verifier đúng. Token endpoint phải từ chối yêu cầu đổi code, thay vì coi code có vẻ hợp lệ là đủ.

**Không tái sử dụng code** khi request trước đó đã đổi thành công. Nếu Client timeout sau khi server thực hiện đổi code, không được thiết kế cơ chế “thử lại luôn thành công” làm mất bảo đảm single-use.

## 5. Client Credentials tại token endpoint

**Client Credentials grant** thích hợp khi ứng dụng hoặc service truy cập API bằng danh tính và quyền của chính nó. Không giả định có người dùng cuối trong mỗi request.

Ví dụ một **reporting-service** được quyền đọc dữ liệu tổng hợp của **orders-api**:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <registered-confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread%3Aaggregate&resource=https%3A%2F%2Fapi.example.vn%2Forders
~~~

Ở đây:

- Client phải là loại đủ điều kiện dùng client_credentials và **được xác thực**.
- AS xác định Client có được yêu cầu **orders:read:aggregate** và resource **orders-api** hay không.
- Token có thể gắn **client_id** tương ứng; không phải lúc nào cũng có **sub** là một user ID.
- Thời hạn được đặt theo policy, ví dụ 5 phút; Client có thể xin token mới bằng client_credentials khi cần.
- Trong grant này, AS thường **không cấp refresh token**; RFC 6749 khuyến nghị không đưa refresh_token vào phản hồi client_credentials.

Nếu Client xin **payments:execute** trong khi registry chỉ cho phép đọc báo cáo, AS phải từ chối hoặc cấp tập quyền phù hợp theo chính sách, **không tự nâng quyền dựa trên input**.

Không nên cấp một token với audience toàn hệ thống chỉ để service dễ gọi nhiều API. Với nhiều RS, phát hành token riêng theo resource/scope giúp giới hạn thiệt hại khi token bị lộ.

## 6. Refresh Token grant tại token endpoint

Access token có thời hạn sử dụng. Nếu Client được AS cấp **refresh token**, nó có thể dùng refresh token để xin access token mới mà không cần lặp lại toàn bộ bước ủy quyền có tương tác, trong phạm vi policy cho phép.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=REFRESH_TOKEN_PLACEHOLDER&
client_id=order-web
~~~

Các dòng ngắt phục vụ trình bày; yêu cầu thực phải tuân thủ cách gửi và Client authentication đã đăng ký. **Client ID trong request không thay thế Client authentication** đối với confidential Client.

AS phải kiểm tra:

- Refresh token có tồn tại, còn hiệu lực, chưa bị thu hồi và được phép dùng tại token endpoint.
- Refresh token được phát hành cho **đúng Client** và không thể dùng chéo Client.
- Grant/subject/session và những ràng buộc security vẫn đáp ứng policy.
- Scope/audience của token mới **không vượt quá quyền đã được ủy quyền trước đó**; các yêu cầu hạn chế thêm phải hợp lệ.
- Nếu áp dụng **refresh token rotation**, token cũ được vô hiệu hóa theo quy tắc và token mới được phát hành nhất quán.
- Với token ràng buộc người gửi, bằng chứng ràng buộc phải được kiểm tra theo cơ chế tương ứng.

Một phản hồi có thể gồm cả access token mới và refresh token mới:

~~~json
{
  "access_token": "n5Q9v1D8r6L3w2A7p4E",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "NEW_REFRESH_TOKEN_IF_ISSUED"
}
~~~

**Không phải mọi lần refresh đều trả refresh_token mới**; điều đó phụ thuộc AS và chính sách. Nếu có rotation, Client phải lưu giá trị mới an toàn và không sử dụng lại refresh token cũ.

Trong ứng dụng có nhiều request đồng thời, nên dùng **single-flight/lock khi refresh**: nếu 20 request đều phát hiện access token sắp hết hạn, chỉ một luồng xin token mới, các luồng còn lại dùng kết quả được chia sẻ hợp lệ. Điều này giúp tránh race với cơ chế phát hiện tái sử dụng refresh token.

**Refresh token không được gửi tới Resource API** trong vai trò access token. Nó là credential cấp lại token, thường có yêu cầu bảo vệ và vòng đời khác access token.

## 7. Một phản hồi token thành công gồm những gì?

Phản hồi mẫu cho opaque access token:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json;charset=UTF-8
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "R7x9mQ3p2V6aT4wK8sN5",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

Theo [RFC 6749, mục 5.1](https://www.rfc-editor.org/rfc/rfc6749#section-5.1):

| Trường | Ý nghĩa |
|---|---|
| **access_token** | Credential mà Client dùng để truy cập Resource Server; bắt buộc trong phản hồi cấp thành công |
| **token_type** | Loại token để biết cách trình token; bắt buộc, ví dụ Bearer |
| **expires_in** | Số giây tồn tại dự kiến của access token; được khuyến nghị |
| **refresh_token** | Credential xin token mới khi AS quyết định cấp; tùy chọn và không phải grant nào cũng có |
| **scope** | Phạm vi được cấp; bắt buộc trả trong tình huống phạm vi cấp khác phạm vi đã đề nghị theo chuẩn OAuth 2.0 |

**Bearer** là cách Client sử dụng token theo [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750), không phải lời khẳng định token là JWT. Chuỗi **access_token** có thể là opaque reference token.

Phần phản hồi **không phải** nơi Resource Server lấy metadata trực tiếp: Client có thể nhìn thấy expires_in hoặc scope, nhưng Resource Server phải xác minh token qua nguồn đáng tin cậy, ví dụ introspection. Không tin dữ liệu thời hạn/scope do Client gửi kèm API request.

Với **sender-constrained token**, loại token và cách trình token có thể khác. Chẳng hạn profile DPoP theo [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449) sử dụng token type **DPoP** đối với DPoP-bound access token. Không nên hardcode rằng mọi token đều được trình dưới dạng Bearer khi AS đã bật cơ chế ràng buộc này.

### 7.1. Phạm vi được cấp có thể nhỏ hơn phạm vi yêu cầu

Client có thể đề nghị **orders:read orders:write**, nhưng AS chỉ cho phép **orders:read**. Khi chính sách cho phép cấp một tập quyền nhỏ hơn, phản hồi phải cho Client biết **scope thực được cấp**. Client không được suy rằng scope trong request đã tự động được cấp.

Tương tự, tham số **resource** chỉ là yêu cầu về nơi token sẽ được dùng. AS phải kiểm tra và ràng buộc audience dựa trên quyền Client/grant; không được cấp token cho tất cả API chỉ vì Client yêu cầu.

### 7.2. Vì sao không cache phản hồi token?

Phản hồi chứa access token và có thể chứa refresh token, đều là credential có thể bị lạm dụng nếu bị lộ. RFC 6749 yêu cầu phản hồi có chứa token và thông tin nhạy cảm mang **Cache-Control: no-store**, cùng **Pragma: no-cache** để bảo vệ qua các cơ chế cache tương thích.

Cần ngăn reverse proxy, API gateway, browser log, APM, error reporting và hệ thống giám sát ghi lại raw token, Client secret hoặc refresh token. Có thể log **request ID, Client ID được xác minh, grant_type, loại lỗi và thời gian xử lý**, nhưng không log giá trị token.

## 8. Token endpoint phát hành opaque token như thế nào?

Định dạng **opaque** không bắt buộc một cấu trúc byte duy nhất. Thiết kế phổ biến là **reference token ngẫu nhiên**: AS sinh một chuỗi khó đoán, lưu thông tin trạng thái trong kho tin cậy, rồi trả chuỗi này cho Client.

### 8.1. Luồng ra quyết định bên trong AS

~~~mermaid
flowchart TB
    A["POST /token"] --> B["Xác thực Client khi yêu cầu"]
    B --> C{"Grant hợp lệ, được phép?"}
    C -->|"Không"| E["Trả lỗi OAuth"]
    C -->|"Có"| D["Kiểm tra subject/consent/grant policy"]
    D --> F{"Scope và audience được phép?"}
    F -->|"Không"| E
    F -->|"Có"| G["Chọn TTL và sender-binding nếu cần"]
    G --> H["Sinh opaque token khó đoán"]
    H --> I["Lưu trạng thái nhất quán, chống cấp trùng"]
    I --> J{"Lưu thành công?"}
    J -->|"Không"| E
    J -->|"Có"| K["200 + access_token + token_type + expires_in"]
~~~

AS cần đảm bảo **phát hành và lưu trạng thái** phù hợp. Nếu token đã trả cho Client nhưng RS không thể xác minh vì dữ liệu chưa được ghi, hệ thống sẽ tạo lỗi khó chẩn đoán.

### 8.2. Sinh chuỗi opaque an toàn

Đối với token tham chiếu ngẫu nhiên:

- Dùng **CSPRNG** (bộ sinh ngẫu nhiên an toàn về mật mã), tránh ID tuần tự/timestamp làm token.
- Chọn entropy đủ mạnh theo mô hình rủi ro; mốc **128 bit** là mức thiết kế thường được cân nhắc cho token ngẫu nhiên, nhiều hệ thống dùng **256 bit**.
- Bảo đảm không ghi đè bản ghi khi có va chạm giá trị token/lookup key.
- Không để lộ token gốc trong log, URL, metadata hoặc cache key công khai.
- Bảo vệ kho trạng thái và xem xét lưu giá trị tra cứu được dẫn xuất bằng **hash/HMAC** thay vì plaintext token khi phù hợp.

Một token có hình dạng ngẫu nhiên chưa chứng minh nó có entropy tốt; điều quan trọng là **nguồn sinh token và cách quản lý**.

### 8.3. Bản ghi trạng thái minh họa

~~~yaml
token_record:
  lookup_key: "<protected-token-lookup-key>"
  issuer: "https://auth.example.vn"
  client_id: "order-web"
  subject: "user-42"
  audiences: ["orders-api"]
  scopes: ["orders:read"]
  issued_at: "2030-01-01T09:00:00Z"
  expires_at: "2030-01-01T09:15:00Z"
  status: "active"
  grant_reference: "<grant-id>"
  policy_version: "orders-v3"
~~~

Đây là **schema minh họa**, không phải schema chuẩn OAuth. AS có thể lưu dữ liệu theo cách khác, nhưng vẫn phải có cơ chế tin cậy để RS xác minh.

AS cần xử lý thời gian hết hạn, trạng thái thu hồi và thay đổi policy nhất quán; khi token hết hạn hoặc bị thu hồi, introspection mới phải cho kết quả không còn hoạt động theo hợp đồng.

## 9. Scope, audience, thời hạn và binding được quyết định ở token endpoint

Để cấp token theo **nguyên tắc ít quyền nhất**, AS cần xét nhiều nguồn ràng buộc, không chỉ đọc các tham số Client gửi.

| Thuộc tính | Điều kiện cấp | RS kiểm tra khi sử dụng |
|---|---|---|
| **Client** | Đã đăng ký, đang hoạt động và dùng grant được phép | Khi cần, nhận client_id đáng tin cậy từ introspection |
| **Subject** | Đến từ grant hoặc danh tính được xác minh | Dùng principal phù hợp để áp policy tài nguyên |
| **Audience/resource** | Nằm trong tập RS Client/grant được phép sử dụng | Token dành đúng API đang nhận request |
| **Scope** | Không vượt yêu cầu được phê duyệt, giới hạn Client và RS | Scope có đủ cho HTTP method/operation không |
| **TTL** | Được chọn theo rủi ro, grant, Client và bảo vệ token | Không nhận token đã hết hạn |
| **Binding** | Nếu dùng mTLS/DPoP, bằng chứng và cấu hình hợp lệ | Xác minh bên trình token thực sự sở hữu khóa/chứng thư phù hợp |
| **Trạng thái** | AS ghi active khi cấp đúng và lưu thành công | Introspection hoặc nguồn tin cậy xác nhận hiệu lực hiện tại |

### 9.1. Ví dụ giới hạn quyền

Client **order-web** xin:

~~~text
requested_scope = "orders:read orders:write payments:execute"
requested_resource = "payments-api"
~~~

Nhưng registry và ủy quyền chỉ cho phép:

~~~text
client_allowed_scopes = ["orders:read", "orders:write"]
grant_authorized_scopes = ["orders:read"]
client_allowed_resources = ["orders-api"]
~~~

AS **không được cấp payments:execute** hoặc token dành cho **payments-api**. Với request resource sai phạm vi, AS nên từ chối theo quy tắc thích hợp; nếu có scope ngoài quyền, AS cũng phải không mở rộng quyền. Khi chỉ scope là vấn đề, tùy chuẩn và chính sách có thể từ chối hoặc cấp tập scope hẹp hơn và thông báo chính xác.

### 9.2. TTL là một quyết định của AS

Một token có **expires_in = 900** được Client hiểu là có thời hạn khoảng 900 giây khi cấp, **không phải đảm bảo nó chắc chắn còn hợp lệ trong mọi thời điểm trước đó**. AS có thể thu hồi token sớm hơn vì lộ credential, thay đổi quyền hoặc sự kiện bảo mật.

Không có TTL bắt buộc duy nhất cho mọi access token. Hệ thống có thể dùng thời hạn ngắn hơn cho thao tác thanh toán nhạy cảm, nhưng cần đo ảnh hưởng đến tần suất cấp lại, tải token endpoint và trải nghiệm Client.

## 10. Token endpoint khác introspection và revocation thế nào?

Ba endpoint đều có thể thuộc AS, nhưng phục vụ các mục đích khác nhau:

| Endpoint | Tác nhân thường gọi | Mục đích | Dữ liệu điển hình |
|---|---|---|---|
| **Token** | OAuth Client | Xin access token mới từ grant phù hợp | grant_type, code, refresh_token, Client authentication |
| **Introspection** | Resource Server hoặc bên được AS cho phép | Hỏi trạng thái token và metadata để xác minh | token; phản hồi active, scope, aud, exp... nếu có |
| **Revocation** | Client hoặc bên được phép theo policy | Yêu cầu vô hiệu hóa token | token cần thu hồi, Client authentication khi yêu cầu |

Ví dụ introspection theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=R7x9mQ3p2V6aT4wK8sN5&token_type_hint=access_token
~~~

AS có thể trả:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

**active** là trường bắt buộc của phản hồi RFC 7662; các trường như **aud, scope, exp** có thể là tùy chọn. RS vẫn phải kiểm tra audience/scope/quyền tài nguyên theo policy, và phải có hợp đồng tin cậy nếu trường cần thiết không được trả về.

**Token endpoint không cấp quyền để bỏ qua kiểm tra tại RS.** Token được cấp hợp lệ vẫn có thể không đủ scope, sai audience hoặc không có quyền trên một đơn hàng cụ thể.

### 10.1. Vai trò của caching introspection

RS có thể cache kết quả introspection để giảm độ trễ mạng. Nhưng cache **active = true** có thể giữ trạng thái cũ khi AS thu hồi token. Vì vậy, token issuance và Resource Server cần thống nhất **TTL cache tối đa, thời hạn token và mục tiêu phát hiện thu hồi**.

Nguyên tắc khi introspection cung cấp **exp** đáng tin cậy:

~~~text
positive_cache_ttl <= min(
    max_cache_ttl_by_policy,
    time_remaining_until_exp
)
~~~

Cần trừ biên đồng hồ phù hợp và kiểm tra **exp** khi ra quyết định. Nếu AS không trả exp, RS không được suy token sống mãi; phải áp TTL và chính sách tin cậy đã thỏa thuận.

**Lỗi introspection timeout không có nghĩa token đã hết hạn.** RS phải fail closed khi không có kết quả còn hiệu lực, với lỗi hạ tầng thích hợp thay vì tự cấp quyền.

## 11. Lỗi từ token endpoint: hiểu đúng để xử lý đúng

Khi request không hợp lệ hoặc không đáp ứng grant/policy, AS trả phản hồi lỗi theo OAuth 2.0. Ví dụ:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json;charset=UTF-8
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
~~~

Những mã lỗi OAuth 2.0 thường gặp:

| Lỗi | Ý nghĩa điển hình | Ví dụ |
|---|---|---|
| **invalid_request** | Thiếu/sai tham số hoặc request không đúng cấu trúc | Thiếu grant_type, lặp tham số không hợp lệ |
| **invalid_client** | Client authentication thất bại hoặc Client không được nhận biết | Sai Client secret, assertion không hợp lệ |
| **invalid_grant** | Grant không hợp lệ, hết hạn, đã dùng hoặc không phù hợp Client | Code đã dùng, refresh token bị thu hồi |
| **unauthorized_client** | Client không được phép sử dụng grant | Public Client xin client_credentials khi không được phép |
| **unsupported_grant_type** | AS không hỗ trợ grant_type | Một extension grant chưa bật |
| **invalid_scope** | Scope đề nghị sai, không xác định, không phù hợp hoặc vượt phạm vi được phép | Xin scope ngoài policy |
| **invalid_target** | Resource/audience được yêu cầu không hợp lệ theo phần mở rộng liên quan | Xin access token cho một resource bị cấm |

**invalid_target** gắn với phần mở rộng như [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707), không nằm trong danh sách lỗi cơ bản của RFC 6749. Các triển khai cụ thể có thể có lỗi mở rộng, nhưng cần giữ đúng ý nghĩa và hợp đồng.

### 11.1. HTTP 400 và 401

Nhiều lỗi token endpoint là **400 Bad Request**. Với **invalid_client**, AS có thể trả **401 Unauthorized** và phải kèm **WWW-Authenticate** phù hợp khi Client đã thử xác thực qua HTTP Authorization header theo yêu cầu chuẩn. Không nên mặc định mọi lỗi OAuth là 401 hoặc coi 401 ở token endpoint giống 401 khi RS nhận access token hết hạn.

**Sai grant không phải lỗi của Resource API**. Client cần sửa request, làm lại luồng ủy quyền, hoặc xử lý trạng thái credential theo nguyên nhân cụ thể. Retry vô hạn một authorization code đã dùng hoặc một refresh token bị thu hồi vừa không hiệu quả vừa tạo tải lên AS.

### 11.2. Phân biệt lỗi xác minh với từ chối cấp token

Nếu **policy store, token store hoặc dữ liệu cần để xác minh grant không sẵn sàng**, AS không được phỏng đoán quyền rồi cấp token. Hệ thống nên từ chối cấp theo nguyên tắc **fail closed**, trả lỗi giao thức/hạ tầng thích hợp và ghi nhận trong vận hành mà không làm lộ thông tin nhạy cảm.

Không nên trả chi tiết như “user-X đã bị khóa” hoặc “refresh token chính xác nhưng gắn với tenant-Y” cho Client không có quyền biết. Metadata giám sát có thể chi tiết hơn nhưng phải được bảo vệ.

## 12. Bảo vệ token endpoint khỏi lạm dụng

Token endpoint có khả năng tạo ra credential mới, nên cần kiểm soát cả **giao thức**, **chính sách** và **vận hành**.

### 12.1. Các rủi ro điển hình

| Rủi ro | Tình huống | Phòng vệ |
|---|---|---|
| **Đoán Client secret** | Thử nhiều credential tại token endpoint | Xác thực mạnh, rate limit, giám sát, luân chuyển secret |
| **Đánh cắp authorization code** | Kẻ khác thử đổi code đã lấy được | PKCE, code ngắn hạn, single-use, Client/redirect binding |
| **Dùng lại refresh token** | Token cũ bị phát lại sau rotation | Ràng buộc Client, rotation/replay detection hoặc sender-constraint |
| **Phát hành quyền quá rộng** | Client tự điền scope admin/resource khác | Kiểm tra scope/audience dựa trên registry và grant |
| **Token đoán được** | Sinh token từ timestamp/ID | CSPRNG, entropy đủ mạnh, chống trùng |
| **Rò rỉ phản hồi** | Proxy/log lưu access hoặc refresh token | TLS, no-store, redaction, kiểm soát telemetry |
| **Grant replay giữa các node** | Hai request đồng thời đổi một code | Lưu và consume code atomically |
| **AS cấp token khi chưa lưu trạng thái** | Client nhận token nhưng RS introspect thấy inactive | Transaction/lưu bền vững trước phản hồi thành công |
| **AS quá tải** | Client hàng loạt refresh cùng lúc | Rate limit, autoscaling theo nhu cầu, jitter, backoff |
| **Lỗi policy store** | Không biết Client được quyền gì | Fail closed; không phát hành mặc định quyền rộng |

### 12.2. Client authentication và PKCE phục vụ mục đích khác nhau

**Client authentication** chứng minh danh tính Client theo phương thức AS yêu cầu; ví dụ secret, private_key_jwt hoặc mTLS. **PKCE** ràng buộc authorization code với bên đã bắt đầu authorization request, giúp chống đánh cắp code.

PKCE đặc biệt quan trọng với public Client, nơi không thể dựa vào Client secret làm bằng chứng bí mật. Nhưng một confidential Client vẫn phải làm Client authentication khi AS yêu cầu; không nên coi PKCE là lý do bỏ qua kiểm tra đó.

### 12.3. Token bị ràng buộc với người gửi

Khi threat model có rủi ro bearer token replay cao, AS có thể cấp access token ràng buộc với người gửi:

- **mTLS** theo [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705): token có thể gắn với chứng thư Client.
- **DPoP** theo [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449): token gắn với khóa của Client và yêu cầu bằng chứng sở hữu khóa.

Resource Server **phải kiểm tra proof/binding tương ứng khi token được dùng**. Việc token endpoint chỉ ghi metadata ràng buộc mà RS không xác minh bằng chứng không ngăn được replay.

## 13. Mã giả cho một token endpoint phát hành opaque token

Đoạn mã mô tả luồng xử lý ở mức chính sách. Nó **không phải mã dùng trực tiếp trong production** và không thay thế thư viện OAuth 2.0 đáng tin cậy, giao dịch dữ liệu hay cơ chế xác thực grant chuẩn.

~~~python
def handle_token_request(req, now):
    # 1. Kiểm tra HTTP/form và xác định Client trong ngữ cảnh tin cậy.
    if req.method != "POST" or not valid_form_request(req):
        return oauth_error("invalid_request")

    client = authenticate_or_identify_client_as_required(req)
    if client is None or not client.active:
        return oauth_error("invalid_client")

    grant_type = req.form.get("grant_type")
    if not grant_type:
        return oauth_error("invalid_request")
    if grant_type not in client.allowed_grants:
        return oauth_error("unauthorized_client")

    # 2. Áp các kiểm tra chuẩn riêng cho từng grant.
    # authorization_code: code, redirect binding, PKCE, single-use
    # refresh_token: ràng buộc Client, expiry, rotation và quyền còn hiệu lực
    # client_credentials: Client auth và quyền của service
    grant_context = validate_grant_atomically(
        grant_type, req, client, now
    )
    if grant_context is None:
        return oauth_error("invalid_grant")

    # 3. Chỉ cấp resource và scope trong chính sách được chứng minh.
    audience = select_allowed_resource(
        requested_resource=req.form.get("resource"),
        client=client,
        grant=grant_context
    )
    if audience is None:
        return oauth_error("invalid_target")  # Khi hỗ trợ RFC 8707.

    scopes = compute_authorized_scopes(
        requested=req.form.get("scope"),
        client=client,
        grant=grant_context,
        audience=audience
    )
    if scopes is None:
        return oauth_error("invalid_scope")

    # 4. Thời hạn và sender-binding theo mức rủi ro.
    ttl = select_access_token_ttl(
        client=client, grant=grant_context,
        audience=audience, scopes=scopes
    )
    if ttl <= 0:
        return oauth_error("invalid_grant")

    binding = enforce_sender_constraint_if_required(
        client, req, grant_context
    )

    # 5. Sinh một opaque reference token khó đoán.
    raw_token = secure_random_token(entropy_bits=256)
    lookup_key = protected_lookup_key(raw_token)

    # 6. Lưu metadata trong giao dịch nhất quán.
    record = {
        "lookup_key": lookup_key,
        "client_id": client.id,
        "subject": grant_context.subject_if_any,
        "audience": audience,
        "scope": scopes,
        "issued_at": now,
        "expires_at": now + ttl,
        "status": "active",
        "sender_constraint": binding
    }

    persist_token_and_grant_updates_atomically(record, grant_context)

    # 7. Chỉ phản hồi khi trạng thái token đã được lưu thành công.
    return oauth_token_success(
        access_token=raw_token,
        token_type=token_type_for_binding(binding),
        expires_in=ttl,
        scope=serialize_scope(scopes),
        cache_control="no-store",
        pragma="no-cache"
    )
~~~

**Cần phân biệt điều đã đơn giản hóa:** xác thực Client có thể xảy ra trước khi xác định grant; code/refresh token thường được quản lý bằng giao dịch với các quy tắc khác nhau; nếu lưu trạng thái thất bại, không thể trả 200 rồi tự giả định rằng token hợp lệ. Khi hỗ trợ refresh token rotation, giao dịch phải bảo vệ việc vô hiệu hóa token cũ và cấp token mới. Xác minh mTLS/DPoP cần kiểm tra cryptographic proof đúng chuẩn, không chỉ một biến Boolean.

## 14. Vận hành token endpoint ở tải lớn và nhiều vùng

Một token endpoint có thể trở thành điểm nghẽn nếu hàng nghìn Client cùng xin token hoặc refresh token vào một thời điểm. Các câu hỏi quan trọng khi vận hành:

1. **Thông lượng:** AS xử lý được bao nhiêu request/giây theo từng grant?
2. **Độ trễ:** thời gian p50/p95/p99 của token request và tỷ lệ lỗi hạ tầng là bao nhiêu?
3. **Tần suất cấp lại:** TTL token ngắn có khiến quá nhiều Client cùng refresh không?
4. **Tính nhất quán:** token vừa cấp có thể được introspect ngay ở node/vùng khác không?
5. **Dữ liệu nhạy cảm:** log, proxy và trace có lọc code, refresh token, Client secret và access token không?
6. **Cấp trùng:** cùng authorization code hay refresh token đã luân chuyển có bị sử dụng lại giữa các node không?
7. **Policy version:** các node AS có dùng cùng registry và giới hạn scope/audience không?
8. **Sự cố kho lưu trữ:** AS có dừng phát hành an toàn nếu không thể ghi token record không?

Giảm tải bằng cách để Client **chủ động thay token trước hạn với jitter**, tránh refresh đồng thời và dùng token hợp lệ trong phạm vi đã cấp. Đồng thời bảo vệ token endpoint bằng timeout, rate limit, circuit breaker đối với dependency, khả năng mở rộng và giám sát.

**Không tăng vô hạn TTL access token chỉ để giảm số token request**, vì thời hạn dài hơn làm tăng cửa sổ token bị đánh cắp có thể bị dùng. Cần cân bằng tuổi thọ token, khả năng thu hồi, caching introspection và nhu cầu truy cập hợp pháp.

### 14.1. Những tín hiệu vận hành nên đo

- Số request/s, số token cấp thành công, số request bị từ chối theo **grant_type** và Client.
- Phân bố **invalid_client**, **invalid_grant**, **unauthorized_client**, **invalid_scope** và lỗi resource/audience.
- Độ trễ token endpoint, policy lookup, token state store và cryptographic operation.
- Tỷ lệ refresh token rotation/reuse detection, tần suất authorization code replay.
- Số token đang active, phân bố TTL, scope và audience đã cấp.
- Độ trễ giữa lúc cấp token đến lúc RS introspection xác minh được.
- Độ trễ giữa lúc thu hồi token đến lúc mọi RS từ chối theo mục tiêu.
- Lỗi cấu hình TLS, Client authentication, khóa ký assertion hoặc DPoP proof.

Log nên chứa **Client ID đã xác minh, mã lỗi, grant_type, audience được phép, request ID và thời gian xử lý** ở mức dữ liệu cần thiết. Không ghi nguyên raw token, authorization code, refresh token hoặc secret.

## 15. Ví dụ trọn vẹn: Client xin token rồi gọi Resource API

Giả sử **reporting-service** đã đăng ký với AS dùng grant **client_credentials**, chỉ được gọi **orders-api** và đọc dữ liệu tổng hợp.

**Bước 1 — Xin token:**

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <reporting-service-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread%3Aaggregate&resource=https%3A%2F%2Fapi.example.vn%2Forders
~~~

**Bước 2 — AS kiểm tra:** Client authentication hợp lệ; Client được dùng client_credentials; scope và resource thuộc tập cho phép. AS sinh token tham chiếu ngẫu nhiên, lưu metadata và thời hạn.

**Bước 3 — AS phản hồi:**

~~~json
{
  "access_token": "g9Z3v6K2m8Q4s5T1p7X",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders:read:aggregate"
}
~~~

**Bước 4 — Client gọi API:**

~~~http
GET /reports/orders/summary HTTP/1.1
Host: api.example.vn
Authorization: Bearer g9Z3v6K2m8Q4s5T1p7X
~~~

**Bước 5 — RS xác minh:** orders-api gọi introspection hoặc dùng cache metadata còn hiệu lực, sau đó kiểm tra token active, chưa hết hạn, đúng audience, đủ scope và policy trên dữ liệu báo cáo. RS không tin **scope** mà Client tự đính kèm trong API request.

**Bước 6 — Kết quả:** nếu mọi điều kiện phù hợp, API trả dữ liệu tổng hợp. Nếu token thiếu scope hoặc audience sai, RS từ chối bằng phản hồi xác thực/phân quyền thích hợp theo [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750).

Kịch bản này thể hiện quan hệ: **token endpoint quyết định cấp quyền**, còn **Resource API quyết định chấp nhận và thực thi quyền trên một request cụ thể**.

## 16. Bảng kiểm thử token endpoint

| Kịch bản | Kết quả kỳ vọng |
|---|---|
| Request dùng GET thay POST | Không xử lý như token grant hợp lệ |
| Thiếu grant_type | Lỗi **invalid_request** |
| grant_type không được AS hỗ trợ | **unsupported_grant_type** |
| Client không được phép dùng grant | **unauthorized_client** |
| Confidential Client xác thực sai | **invalid_client**, HTTP/challenge đúng chuẩn |
| Authorization code không tồn tại/đã dùng/hết hạn | **invalid_grant** |
| PKCE code_verifier không khớp | Từ chối đổi code |
| Authorization code dùng đồng thời ở hai node | Chỉ một lần sử dụng hợp lệ theo policy |
| Redirect binding không phù hợp | Từ chối đổi code |
| Refresh token gắn với Client khác | Từ chối |
| Refresh token rotation bị phát lại | Xử lý reuse detection theo chính sách |
| Scope xin vượt quyền đã cấp/Client được phép | Không cấp scope vượt quyền |
| Audience/resource ngoài phạm vi Client | Không cấp token cho resource đó |
| Client Credentials không có user | Không tự gán user subject giả |
| Phát hành token với TTL xác định | expires_in và bản ghi expiry nhất quán |
| Token vừa cấp introspect ngay | AS trả trạng thái tin cậy phù hợp |
| CSPRNG sinh token trùng lookup key | Không ghi đè bản ghi, xử lý trùng an toàn |
| Kho trạng thái token không ghi được | Không trả token thành công |
| Client dùng token tại RS sai audience | RS từ chối |
| Token bị thu hồi sớm | Introspection mới không xác nhận active |
| AS/RS cache còn trạng thái cũ | Nằm trong ngân sách TTL/thu hồi đã thiết kế |
| Token endpoint phản hồi chứa credential | Có no-store, telemetry đã redaction |
| Public Client không có bí mật lưu an toàn | AS áp cơ chế Client/grant thích hợp, PKCE khi liên quan |
| DPoP/mTLS binding không được chứng minh | Từ chối theo policy; RS cũng phải xác minh binding khi sử dụng |

Kiểm thử cần bao gồm concurrency, nhiều region, thay đổi policy và thời điểm biên của code/refresh token/expiry, vì lỗi quyền thường chỉ bộc lộ khi trạng thái thay đổi đồng thời.

## 17. Checklist thiết kế và triển khai

- [ ] Token endpoint có địa chỉ HTTPS được Client lấy từ cấu hình/metadata issuer tin cậy.
- [ ] Chỉ xử lý grant qua HTTP POST với định dạng body phù hợp.
- [ ] Client được nhận diện và xác thực theo loại Client/phương thức đã đăng ký.
- [ ] Mỗi grant có validator riêng: authorization code, PKCE, refresh token, client_credentials.
- [ ] Authorization code ngắn hạn, dùng một lần và ràng buộc đúng Client/redirect/PKCE.
- [ ] Refresh token được ràng buộc với Client/grant, có rotation hoặc cơ chế bảo vệ theo policy.
- [ ] Scope được cấp không vượt quyền Client, subject/grant và resource.
- [ ] Audience được chọn theo resource và policy, không cấp token dùng mọi API mặc định.
- [ ] TTL access token phù hợp mức rủi ro, có giới hạn rõ và không do Client tự tăng.
- [ ] Opaque token tham chiếu được sinh bằng CSPRNG với entropy đủ mạnh, có bảo vệ tra cứu/lưu trữ.
- [ ] Trạng thái token được lưu nhất quán trước khi phản hồi thành công, introspection có thể xác minh ngay theo hợp đồng.
- [ ] Phản hồi token nêu đúng access_token, token_type, expires_in, scope khi cần, và bảo vệ khỏi cache/log.
- [ ] Token binding mTLS/DPoP, nếu được bật, được kiểm tra ở cả lúc cấp và lúc dùng token.
- [ ] Lỗi invalid_client/invalid_grant/invalid_scope và lỗi hạ tầng được phân biệt đúng.
- [ ] Không cấp token khi không thể xác minh grant hoặc không thể ghi bền vững dữ liệu trạng thái.
- [ ] Có rate limiting, giám sát lỗi, chống replay, chính sách retry và phát hiện cấp token bất thường.
- [ ] RS áp introspection, audience, scope, expiry, revocation và quyền trên tài nguyên đúng theo hợp đồng.
- [ ] Có kiểm thử token cấp mới, refresh, revoke, cache và tình huống AS lỗi đầu cuối.

## 18. Câu hỏi củng cố

1. Token endpoint khác authorization endpoint, introspection endpoint và revocation endpoint ở đâu?
2. Vì sao một request POST hợp cú pháp chưa đủ để AS cấp token?
3. Authorization Code + PKCE yêu cầu AS kiểm tra những ràng buộc nào khi đổi code?
4. Client Credentials có nhất thiết đại diện cho người dùng đăng nhập không? Vì sao?
5. Refresh token được dùng ở endpoint nào, có được đưa cho Resource API không?
6. Vì sao token endpoint không được cấp scope hoặc audience chỉ vì Client đã đưa chúng vào request?
7. Những trường nào thuộc phản hồi thành công OAuth 2.0 và trường nào chỉ xuất hiện trong điều kiện cụ thể?
8. Opaque access token mới cấp cần được AS lưu trạng thái như thế nào để RS introspection được?
9. Vì sao không thể chỉ dựa vào active=true để cho phép API truy cập mọi tài nguyên?
10. Khi token endpoint không thể ghi token record, liệu trả access token trước rồi lưu sau có an toàn không?
11. Lỗi invalid_grant khác invalid_client và lỗi 503 do AS không sẵn sàng ra sao?
12. Token đang active nhưng bị thu hồi tại AS: caching introspection ảnh hưởng gì đến Resource Server?

**Điểm cần nhớ:** **Token endpoint** là nơi Authorization Server biến **bằng chứng ủy quyền và chính sách** thành một access token với **Client, chủ thể, scope, audience, thời hạn và trạng thái đã được ràng buộc**. Khi phát hành **opaque access token**, AS còn phải bảo vệ giá trị token và duy trì nguồn trạng thái đáng tin cậy để **Resource Server introspect và từ chối token không còn hợp lệ**. Đảm bảo an toàn cần nối liền **phát hành đúng**, **xác minh đúng** và **thực thi quyền đúng trên từng tài nguyên**.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, grant, response và lỗi.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE và code_verifier/code_challenge.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): khám phá endpoint và metadata AS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): xác minh trạng thái opaque token tại RS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): ràng buộc token theo resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS và access token ràng buộc chứng thư.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): token ràng buộc DPoP.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer access token tại RS.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các khuyến nghị bảo mật OAuth hiện hành.
