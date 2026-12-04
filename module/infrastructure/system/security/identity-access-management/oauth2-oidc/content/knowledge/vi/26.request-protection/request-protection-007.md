# Request URI, thời hạn và chống phát lại

Authorization request trong OAuth 2.0 và OpenID Connect (OIDC) mang các tham số quyết định client nào đang yêu cầu quyền, người dùng sẽ được xác thực ra sao, API nào nhận token và quyền nào được xin. Nếu request bị sửa, bị gửi lại hoặc được lấy từ một nguồn không tin cậy, attacker có thể thay đổi giao dịch đăng nhập, đánh cắp authorization code hoặc khiến Authorization Server (AS) xử lý một yêu cầu khác với ý định ban đầu. Vì vậy, request cần được ràng buộc về nguồn, tính toàn vẹn, thời hạn và số lần sử dụng.

`request_uri` là một cách tham chiếu đến Request Object hoặc authorization request đã được gửi trước, tùy cơ chế OIDC/OAuth đang dùng. Nó không phải `redirect_uri`, không phải URL API và cũng không phải access token. Hai cơ chế thường gặp là OIDC Request Object được tham chiếu qua `request_uri` và Pushed Authorization Requests (PAR), trong đó client gửi request đến AS trước rồi nhận một URI tham chiếu ngắn hạn. Cả hai cần được bảo vệ khỏi URI giả mạo, fetch ngoài ý muốn, hết hạn và phát lại.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, bài này kết nối request integrity với authorization code, PKCE, state, nonce, JWT Request Object, PAR, thời hạn token và replay detection. Những nguyên tắc này áp dụng cho ứng dụng web, mobile và dịch vụ nói chung; không phụ thuộc Java, Spring hay Spring Security.

## 1. Phân biệt các URI trong OAuth/OIDC

Một authorization flow có thể chứa nhiều URI với vai trò khác nhau. Nhầm lẫn chúng dễ dẫn đến open redirect, SSRF hoặc chấp nhận request sai đích.

| URI/tham số | Vai trò | Bên sử dụng |
|---|---|---|
| `authorization_endpoint` | Endpoint nhận authorization request | Browser/client chuyển hướng đến AS/OP |
| `token_endpoint` | Endpoint đổi authorization code hoặc grant lấy token | Client gửi request qua back-channel |
| `redirect_uri` | Địa chỉ AS trả authorization response về client | AS chuyển code/error về client đã đăng ký |
| `request_uri` (OIDC Request Object) | URI nơi OP có thể lấy Request Object chứa tham số xác thực/ủy quyền | OP truy xuất theo quy tắc OIDC và policy tin cậy |
| `request_uri` (PAR) | Handle do AS trả về sau khi lưu authorization request đã push | Browser gửi handle này đến authorization endpoint |
| `resource` | Định danh resource server mà client muốn xin token | AS dùng để áp dụng policy/audience |
| `jwks_uri` | Endpoint công bố JWK Set | Client/resource server lấy public key theo issuer đã tin cậy |

`redirect_uri` là nơi nhận kết quả. `request_uri` là tham chiếu đến nội dung request. Không dùng một giá trị thay cho giá trị kia. `request_uri` cũng không chứng minh người dùng đã đăng nhập hoặc đã cấp quyền; AS vẫn phải xác minh client, request, phiên, consent và policy.

## 2. Request Object và `request_uri` trong OIDC

OIDC cho phép client gửi một **Request Object** chứa các tham số authorization request dưới dạng JWT. Request Object có thể được gửi trực tiếp qua tham số `request`, hoặc được tham chiếu qua `request_uri` để OP truy xuất từ URI đã cung cấp.

Request Object hữu ích khi cần:

- Bảo vệ tính toàn vẹn của các tham số request bằng chữ ký.
- Gom các tham số nhạy cảm vào một đối tượng có cấu trúc.
- Giảm độ dài của URL authorization request.
- Dùng một profile request đã ký theo chính sách client/OP.
- Hỗ trợ các yêu cầu xác thực có mức assurance, `max_age`, `claims`, `nonce` hoặc scope cụ thể.

Ví dụ Request Object payload minh họa:

```json
{
  "iss": "mobile-client",
  "aud": "https://id.example.org",
  "client_id": "mobile-client",
  "response_type": "code",
  "redirect_uri": "com.example.app:/oauth2redirect",
  "scope": "openid profile orders.read",
  "state": "RANDOM_STATE",
  "nonce": "RANDOM_NONCE",
  "iat": 1796374800,
  "exp": 1796375100,
  "jti": "request-object-id-unique-91c2"
}
```

Đây là payload minh họa, không phải JWT đã ký. Request Object phải được đóng gói/ký theo profile được OP chấp nhận. Các claim, audience và quy tắc chữ ký phải khớp cấu hình OIDC và hợp đồng giữa client với OP. Không tự coi mọi claim trong ví dụ là bắt buộc cho mọi triển khai.

### Dùng `request_uri`

Thay vì gửi toàn bộ Request Object, client có thể gửi một URI tham chiếu:

```http
GET /authorize?
  client_id=mobile-client&
  request_uri=https%3A%2F%2Fclient.example.org%2Foidc%2Frequests%2Fopaque-handle HTTP/1.1
Host: id.example.org
```

OP lấy Request Object từ URI theo quy tắc OIDC và policy đã cấu hình. URI phải được bảo vệ bằng HTTPS và có nguồn gốc phù hợp với client registration. Không để request URI trỏ đến endpoint tùy ý do người dùng hoặc request không tin cậy cung cấp.

### Những điều cần kiểm tra khi OP lấy Request Object

- URI có dùng HTTPS và phù hợp với quy tắc đăng ký/client policy không.
- Host/domain có nằm trong nguồn được phép cho client đó không.
- Request Object có chữ ký hợp lệ bằng khóa của đúng client không, nếu profile yêu cầu ký.
- `iss`, `aud`, `client_id` và các tham số định danh có khớp client/request context không.
- `exp`, `iat`, `nbf` (nếu có) có hợp lệ theo thời gian và clock-skew policy không.
- `jti` có bị dùng trước đó trong khoảng chống replay không, nếu được profile yêu cầu.
- Các tham số trong Request Object có xung đột với tham số ngoài hay không; áp dụng quy tắc ưu tiên/loại bỏ theo OIDC thay vì tự trộn tùy ý.
- Kích thước response, redirect và số lần fetch có giới hạn không.

## 3. PAR: Pushed Authorization Requests

**Pushed Authorization Requests (PAR, RFC 9126)** cho phép client gửi authorization request trực tiếp đến PAR endpoint của AS qua back-channel. AS kiểm tra và lưu request, sau đó trả về `request_uri` cùng `expires_in`. Client chỉ cần đưa handle này vào browser authorization request.

PAR giúp giảm việc đưa các tham số nhạy cảm vào URL/front-channel, tránh URL quá dài và cho phép AS kiểm tra request trước khi browser được chuyển đến trang đăng nhập.

```mermaid
sequenceDiagram
    participant C as OAuth/OIDC Client
    participant AS as Authorization Server
    participant B as Browser
    C->>AS: POST PAR: client auth + authorization parameters
    AS->>AS: Validate client, redirect, scope, resource and policy
    AS->>AS: Store pushed request with expiry and client binding
    AS-->>C: request_uri + expires_in
    C->>B: Open /authorize?client_id=...&request_uri=...
    B->>AS: Authorization request with opaque handle
    AS->>AS: Resolve stored request and verify expiry/binding
    AS->>B: Login / consent if needed
    AS-->>C: Redirect response to registered redirect_uri
```

Ví dụ PAR request rút gọn:

```http
POST /par HTTP/1.1
Host: id.example.org
Authorization: Basic CLIENT_AUTHENTICATION
Content-Type: application/x-www-form-urlencoded

response_type=code&
client_id=web-portal&
redirect_uri=https%3A%2F%2Fapp.example.org%2Fcallback&
scope=openid%20profile%20orders.read&
state=RANDOM_STATE&
nonce=RANDOM_NONCE&
code_challenge=PKCE_CHALLENGE&
code_challenge_method=S256
```

Ví dụ response:

```json
{
  "request_uri": "urn:ietf:params:oauth:request_uri:opaque-random-handle",
  "expires_in": 90
}
```

`expires_in` ở đây là ví dụ. Client phải dùng thời hạn AS trả về, không hard-code giả định mọi server đều cấp 90 giây. `request_uri` là handle opaque: client không phân tích, không tự tạo và không thay đổi nội dung của nó.

### Ràng buộc `request_uri` PAR

AS cần ràng buộc handle với client đã khởi tạo request, làm cho handle khó đoán và từ chối handle hết hạn. AS cũng cần kiểm soát việc handle được sử dụng lại theo semantics và policy của PAR implementation. Client nên dùng handle cho đúng giao dịch, không chia sẻ giữa tab, người dùng hoặc client khác, và không tiếp tục dùng sau khi hết `expires_in`.

PAR không thay thế PKCE, state, nonce, redirect URI validation hay xác minh token. PAR bảo vệ việc đẩy và tham chiếu authorization request; các biện pháp còn lại bảo vệ những ranh giới khác của flow.

## 4. Thời hạn của Request Object và request handle

Một request cần có thời hạn để giới hạn cửa sổ mà request bị lộ hoặc bị phát lại còn có thể được chấp nhận. Thời hạn có thể được thể hiện qua `exp` của Request Object JWT hoặc `expires_in` của PAR response. AS cũng có thể áp dụng giới hạn nội bộ cho thời gian lưu request.

| Dữ liệu | Cách biểu diễn thời gian | Mục đích |
|---|---|---|
| Request Object | `iat`, `exp`, có thể `nbf` | Giới hạn thời điểm Request Object được chấp nhận |
| PAR handle | `expires_in` trong PAR response | Giới hạn thời gian `request_uri` còn sử dụng được |
| Authorization code | Thời hạn ngắn do AS đặt | Giới hạn cửa sổ đổi code lấy token |
| Access token JWT | `iat`, `nbf`, `exp` theo profile | Giới hạn thời gian API chấp nhận token |
| Refresh token | Expiry/idle/absolute lifetime theo policy | Giới hạn thời gian có thể xin access token mới |
| DPoP proof | `iat`, `jti` và nonce nếu áp dụng | Giới hạn thời gian proof và phát hiện phát lại |

Không dùng một thời hạn chung cho mọi loại credential. Request Object, PAR handle, authorization code, access token và refresh token có mục đích khác nhau, nên lifetime cần được lựa chọn riêng theo giao thức và rủi ro.

## 5. `iat`, `nbf`, `exp` và clock skew

Với JWT, các claim thời gian thường có ý nghĩa:

- `iat` (Issued At): thời điểm token/request được phát hành.
- `nbf` (Not Before): thời điểm trước đó token/request chưa được chấp nhận.
- `exp` (Expiration Time): thời điểm token/request không còn được chấp nhận.

Verifier phải áp dụng quy tắc thời gian của profile đang dùng. Ví dụ, không chấp nhận JWT khi `exp` đã qua; không chấp nhận trước `nbf`; kiểm tra `iat` không nằm quá xa trong tương lai hoặc quá cũ nếu policy đặt giới hạn tuổi. `iat` tự nó không làm token hết hạn nếu không có policy lifetime hoặc `exp` tương ứng.

### Clock skew

Các máy có thể lệch đồng hồ vài giây. Hệ thống thường cho phép clock skew nhỏ, có giới hạn, khi kiểm tra `exp`/`nbf`. Tuy nhiên, nới skew quá rộng sẽ kéo dài thời gian token/request còn được chấp nhận.

Thực hành:

- Đồng bộ thời gian server bằng nguồn thời gian tin cậy.
- Dùng một mức clock skew nhỏ, thống nhất và có tài liệu.
- Không chấp nhận token có `exp` quá xa chỉ vì clock skew.
- Dùng đồng hồ monotonic cho deadline/timeout trong tiến trình client, tránh thay đổi đồng hồ hệ thống làm timer chạy sai.
- Ghi nhận sai lệch đồng hồ và cảnh báo khi vượt ngưỡng.

## 6. Chống phát lại bằng `jti`

`jti` (JWT ID) là định danh duy nhất của một JWT. Với Request Object hoặc JWT assertion, issuer có thể sinh `jti` mới cho từng request. Verifier có thể lưu dấu vết `jti` đã chấp nhận trong khoảng thời gian token còn hợp lệ để phát hiện cùng một JWT bị gửi lại.

Một replay cache thường dùng khóa kết hợp issuer, client và `jti`, ví dụ:

```text
replay-key = issuer || client_id || token_purpose || jti
```

Khi nhận request:

1. Xác minh chữ ký và claim trước khi tin `iss`, `client_id` hoặc `jti`.
2. Kiểm tra thời hạn và audience.
3. Thử ghi replay key bằng thao tác nguyên tử “chỉ tạo nếu chưa tồn tại”.
4. Đặt TTL của key đến hết cửa sổ token có thể được chấp nhận, cộng clock-skew policy phù hợp.
5. Nếu key đã tồn tại, từ chối request như một replay theo profile/policy.

Replay cache phải hoạt động nhất quán giữa các instance của AS/OP. Nếu mỗi instance có cache cục bộ độc lập, cùng một JWT có thể được gửi đến instance khác và vượt qua phát hiện replay. Dùng shared store hoặc cơ chế phân vùng/định tuyến bảo đảm tính nhất quán.

Không lưu toàn bộ JWT hoặc token thô làm replay key. Dùng issuer, purpose và identifier đã xác minh; bảo vệ cache khỏi bị đọc/sửa và giới hạn số entry để tránh DoS bằng `jti` ngẫu nhiên.

### `jti` không tự chống replay

Chỉ có claim `jti` trong JWT không ngăn token bị gửi lại. Verifier phải thực sự kiểm tra uniqueness và lưu trạng thái đã dùng. Nếu không có replay cache hoặc cơ chế nonce tương đương, attacker có thể gửi lại cùng JWT trong suốt thời gian token còn hợp lệ.

## 7. Chống phát lại trong authorization code flow

Authorization code là credential ngắn hạn, dùng một lần và gắn với client/redirect URI theo AS. Client đổi code ở token endpoint; AS phải từ chối code đã dùng, hết hạn, sai client hoặc không khớp redirect URI theo quy tắc grant.

Các biện pháp phối hợp:

- Authorization code có entropy cao và lifetime ngắn.
- Code chỉ được đổi một lần; AS phải xử lý tiêu thụ code nguyên tử.
- Client dùng PKCE để ràng buộc code với `code_verifier`.
- Client kiểm tra `state` để liên kết callback với giao dịch đã khởi tạo.
- Với OIDC, client kiểm tra `nonce` trong ID token.
- AS xác minh redirect URI theo giá trị đã đăng ký và gắn với authorization request.
- Client không log code, verifier, state hoặc token.

PKCE ngăn kẻ chặn được code đổi code nếu không có verifier. Code one-time ngăn dùng lại code đã đổi. State chống callback bị gắn nhầm giao dịch. Nonce chống ID token bị phát lại/gắn nhầm request. Không một biện pháp nào thay thế toàn bộ các biện pháp còn lại.

## 8. Request Object replay và `jti`

Nếu Request Object là JWT ký, một bản sao JWT có thể được gửi lại trong thời gian nó còn hiệu lực. Với profile yêu cầu chống replay, client nên tạo `jti` duy nhất và OP cần theo dõi identifier đã sử dụng trong cửa sổ hợp lệ.

Ví dụ tình huống:

1. Client tạo Request Object `RO-1` có `jti=J1`, `iat` và `exp`.
2. OP xác minh chữ ký và chấp nhận request; ghi nhận `J1` đã sử dụng.
3. Attacker gửi lại cùng Request Object trong thời gian trước `exp`.
4. OP phát hiện `J1` đã tồn tại trong replay cache và từ chối theo policy.

Nếu OP không hỗ trợ replay detection cho Request Object, cần dựa vào thời hạn ngắn, request binding và các kiểm soát khác được profile/triển khai yêu cầu. Không tuyên bố `jti` tự động làm request one-time.

## 9. PAR handle và phát lại

PAR lưu authorization request ở AS và trả một `request_uri` opaque. Rủi ro khi handle bị lộ hoặc phát lại phụ thuộc vào việc AS ràng buộc handle với client, thời hạn và cách quản lý trạng thái.

AS cần:

- Sinh handle có entropy cao, khó đoán và không chứa dữ liệu nhạy cảm có thể suy ra.
- Ràng buộc handle với `client_id` đã xác thực/đã đăng ký.
- Gắn thời hạn rõ ràng và từ chối sau `expires_in`.
- Giới hạn số lần tra cứu và bảo vệ handle khỏi enumeration.
- Kiểm soát việc dùng lại cùng handle theo policy triển khai, tránh một handle được dùng trong giao dịch khác.
- Không cho client thay đổi tham số đã push bằng cách thêm tham số xung đột ở front-channel.
- Ghi audit sự kiện tạo, sử dụng, hết hạn và từ chối handle mà không log giá trị nhạy cảm đầy đủ.

Client cần:

- Giữ handle gắn với đúng giao dịch và client.
- Dùng ngay trong khoảng thời gian AS cho phép.
- Không chia sẻ handle qua analytics, URL log hoặc kênh không tin cậy.
- Khi hết hạn hoặc giao dịch bị hủy, tạo PAR request mới thay vì tái sử dụng handle cũ.

PAR handle là tham chiếu đến request được lưu tại AS; nó không phải secret thay thế client authentication, state, PKCE hoặc consent. Nếu AS hỗ trợ một lần dùng, client phải coi handle đã dùng là đã tiêu thụ và xin handle mới cho lần thử tiếp theo.

## 10. Bảo vệ nguồn `request_uri` khỏi SSRF

Khi OP phải fetch Request Object từ `request_uri`, đây là một hoạt động outbound network do dữ liệu trong authorization request có thể ảnh hưởng. Nếu OP truy cập URL tùy ý, attacker có thể lợi dụng OP làm SSRF proxy để dò mạng nội bộ hoặc truy cập metadata endpoint.

Các biện pháp:

- Chỉ chấp nhận `request_uri` theo quy tắc OIDC và client registration; ưu tiên URI đã đăng ký hoặc nguồn được allowlist.
- Bắt buộc HTTPS và xác minh chứng thư TLS.
- Không cho URL trỏ đến loopback, link-local, private management network hoặc cloud metadata endpoint trừ khi có cấu hình nội bộ rất cụ thể.
- Chặn redirect đến host khác hoặc áp dụng allowlist sau mỗi redirect; tốt nhất không theo redirect tùy ý.
- Chống DNS rebinding bằng cách kiểm tra địa chỉ phân giải và kiểm soát kết nối thực tế.
- Giới hạn thời gian kết nối, response size, số lần redirect và số lần fetch.
- Không gửi cookie, Authorization header hoặc credential nội bộ đến host được tham chiếu.
- Không để proxy/environment variables mở rộng route outbound ngoài policy.
- Cache/giới hạn fetch theo client và request; bảo vệ khỏi request storm.

Không lấy `jku`, `x5u` hoặc `request_uri` từ token/request chưa xác minh làm nguồn khóa hay nguồn dữ liệu tùy ý. Mỗi URI có một ngữ nghĩa và allowlist riêng; không dùng chung một bộ xử lý URL không giới hạn.

## 11. URI và dữ liệu nhạy cảm trong front-channel

Authorization request truyền qua browser có thể xuất hiện trong address bar, browser history, reverse proxy log, analytics, referrer hoặc ảnh chụp màn hình. Không đặt password, client secret, access token, refresh token hoặc dữ liệu cá nhân không cần thiết trong query string.

PAR giảm lượng authorization parameters phải xuất hiện ở front-channel vì browser chỉ mang `client_id` và `request_uri` theo profile. Tuy nhiên, `request_uri` cũng là handle cần bảo vệ và có thể xuất hiện trong URL/log; cần dùng giá trị opaque, thời hạn ngắn và redaction log.

Thực hành:

- Dùng PAR khi phù hợp và được AS hỗ trợ cho request phức tạp/nhạy cảm.
- Không đưa credential hoặc token vào `request_uri` query do client tự tạo.
- Không log full authorization URL hoặc PAR handle nếu không cần.
- Dùng HTTPS cho mọi endpoint và redirect.
- Đặt Referrer Policy phù hợp cho trang callback/ứng dụng.
- Làm sạch URL sau khi xử lý callback có authorization code.
- Không dùng URL shortener hoặc analytics redirect cho URI giao thức.

## 12. Chống replay cho DPoP proof và JWT assertion

Ngoài Request Object, OAuth có thể dùng JWT assertion để client authentication hoặc DPoP proof để chứng minh client đang giữ private key. Các JWT này cũng cần thời hạn và cơ chế chống replay.

### JWT client assertion

Với `private_key_jwt` theo RFC 7523, client ký assertion và gửi đến token endpoint. AS cần kiểm tra issuer/subject/audience, thời hạn ngắn, chữ ký và `jti` theo policy chống replay. Assertion đã dùng không nên được chấp nhận lại trong cửa sổ hợp lệ nếu profile yêu cầu one-time use.

### DPoP proof

DPoP proof theo RFC 9449 thường có `htm`, `htu`, `iat`, `jti` và có thể có `nonce`. Resource server/token endpoint kiểm tra proof gắn với HTTP method và URI, thời điểm tạo, key thumbprint và nonce theo policy. Replay detection cần ghi nhận `jti` trong một cửa sổ ngắn và từ chối proof đã dùng.

DPoP không thay thế access token validation. Resource server vẫn phải xác minh access token, audience, scope và binding claim `cnf` theo profile. Proof bị phát lại ở endpoint khác hoặc method khác phải thất bại khi `htu`/`htm` được kiểm tra đúng.

## 13. Thời hạn ngắn nhưng không phá vỡ trải nghiệm

Lifetime cần cân bằng giữa bảo mật, khả năng chịu lỗi và trải nghiệm. Request Object/PAR handle có thể chỉ cần tồn tại đủ lâu để browser bắt đầu authorization. Authorization code cần ngắn vì nó là credential đổi token. Access token thường ngắn hơn refresh token. Refresh token cần policy absolute lifetime, idle timeout và rotation/sender constraint theo loại client.

| Loại dữ liệu | Nguyên tắc lifetime | Khi hết hạn |
|---|---|---|
| Request Object | Đủ ngắn cho một authorization transaction | OP từ chối; client tạo request mới |
| PAR `request_uri` | Dùng `expires_in` AS trả về; không tự kéo dài | Client tạo PAR request mới |
| Authorization code | Ngắn và dùng một lần | Client khởi tạo authorization flow mới nếu cần |
| Access token | Giới hạn theo resource và rủi ro API | Xin token mới theo grant hợp lệ |
| Refresh token | Absolute/idle expiry và rotation hoặc sender constraint theo policy | Authorization mới hoặc quy trình cấp quyền lại |
| DPoP proof | Cửa sổ rất ngắn và chống replay | Tạo proof mới cho request mới |

Không dùng thời hạn dài để tránh xử lý lỗi hết hạn. Nếu user flow cần thêm thời gian, client có thể tạo authorization request mới sau khi kiểm tra trạng thái giao dịch; không kéo dài một credential đã hết hạn hoặc tái sử dụng code cũ.

## 14. Clock synchronization và kiểm tra deadline

Các node AS/OP/resource server cần đồng bộ thời gian. Lệch đồng hồ có thể làm token bị từ chối sớm hoặc được chấp nhận lâu hơn dự kiến.

Khuyến nghị:

- Đồng bộ máy chủ bằng NTP hoặc dịch vụ thời gian tin cậy của nền tảng.
- Theo dõi độ lệch giữa các node và cảnh báo khi vượt ngưỡng.
- Dùng clock skew nhỏ và nhất quán trong verifier.
- Không cho phép `exp` rất xa trong tương lai chỉ vì một hệ thống có clock sai.
- Dùng monotonic clock cho timeout nội bộ và deadline của polling/request.
- Tính deadline PAR ở client từ thời điểm nhận response và `expires_in`; không dựa vào đồng hồ wall-clock của browser để gia hạn.
- Xử lý timeout mạng độc lập với thời hạn giao thức; request timeout không có nghĩa credential tự động được gia hạn.

## 15. Replay cache trong môi trường phân tán

AS/OP có thể chạy nhiều instance sau load balancer. Nếu replay cache chỉ nằm trong memory của từng instance, attacker có thể gửi cùng JWT/request đến instance khác để vượt qua kiểm tra `jti`.

Replay cache phân tán cần:

- Key namespace theo issuer/client/purpose/`jti`.
- Thao tác ghi nguyên tử, ví dụ create-if-absent hoặc compare-and-set.
- TTL tương ứng với thời gian request/proof còn hợp lệ và clock skew.
- Tính nhất quán đủ mạnh để hai instance không đồng thời chấp nhận cùng identifier.
- Giới hạn số entry và rate để chống DoS.
- Không lưu token thô hoặc dữ liệu cá nhân không cần thiết.
- Có chiến lược khi cache unavailable: fail closed cho luồng yêu cầu replay protection bắt buộc, hoặc dùng cơ chế dự phòng đã được đánh giá; không âm thầm bỏ kiểm tra.

Ví dụ logic khái niệm:

```text
function acceptOnce(issuer, client, purpose, jti, ttl):
    key = issuer + ":" + client + ":" + purpose + ":" + jti
    inserted = replayStore.putIfAbsent(key, "seen", ttl)
    if inserted:
        return ACCEPT
    return REPLAY
```

Đây là pseudocode. Triển khai cần bảo đảm thao tác `putIfAbsent` nguyên tử trên kho dùng chung. Không thực hiện theo kiểu “đọc xem có chưa rồi ghi” bằng hai thao tác riêng vì hai request đồng thời có thể cùng thấy key chưa tồn tại.

## 16. Xử lý lỗi và retry

Khi `request_uri` hết hạn, Request Object hết hạn hoặc replay được phát hiện, client không nên retry nguyên request cũ vô hạn. Cần xác định trạng thái và tạo giao dịch mới nếu người dùng vẫn muốn tiếp tục.

| Tình huống | Hành vi AS/OP | Hành vi client |
|---|---|---|
| PAR handle hết hạn | Từ chối handle | Gửi PAR request mới với state/nonce/PKCE mới |
| Request Object hết hạn | Từ chối Request Object | Tạo Request Object mới, ký lại và phát hành URI mới nếu dùng `request_uri` |
| `jti` đã xuất hiện | Từ chối replay theo policy | Không gửi lại cùng assertion/request; tạo identifier mới cho giao dịch mới |
| Authorization code đã dùng | Từ chối token request | Không retry code cũ; bắt đầu authorization mới nếu cần |
| PKCE verifier không khớp | Từ chối đổi code | Hủy transaction; không thử verifier ngẫu nhiên |
| Clock skew vượt ngưỡng | Từ chối token/request theo policy | Kiểm tra đồng hồ và bắt đầu request mới sau khi khắc phục |
| Request URI fetch lỗi | OP từ chối hoặc báo lỗi phù hợp | Kiểm tra cấu hình/availability; không đổi sang URL tùy ý |
| Replay cache unavailable | Không bỏ kiểm tra bắt buộc | Client retry có kiểm soát sau khi dịch vụ phục hồi |

Retry chỉ phù hợp với lỗi tạm thời và phải có timeout/backoff. Không retry lỗi xác thực, replay, sai chữ ký, sai audience hoặc hết hạn bằng cùng credential.

## 17. Log và audit mà không làm lộ request

Log cần hỗ trợ điều tra request bị phát lại hoặc handle bị lạm dụng, nhưng không được trở thành nơi lưu credential.

Có thể ghi:

- Client ID đã xác định theo cấu hình.
- Issuer và endpoint xử lý.
- Correlation ID và transaction ID nội bộ.
- Thời điểm nhận, kết quả kiểm tra expiry và mã lỗi chuẩn hóa.
- Fingerprint/identifier đã bảo vệ của Request Object hoặc PAR handle nếu cần.
- Sự kiện `jti` duplicate, request URI expired, audience mismatch hoặc fetch policy violation.
- IP/metadata mạng theo chính sách riêng tư và retention của hệ thống.

Không ghi:

- Client secret, private key hoặc client assertion nguyên vẹn.
- Authorization code, access token, refresh token hoặc ID token.
- PKCE verifier, cookie phiên hoặc credential người dùng.
- Full `request_uri` có thể dùng lại như handle còn hiệu lực.
- Toàn bộ authorization URL nếu có tham số nhạy cảm.

Log cần được bảo vệ quyền truy cập, chống sửa đổi và giới hạn thời hạn lưu. Nếu cần tra cứu một handle, dùng hash/fingerprint một chiều thay vì giá trị gốc.

## 18. Ví dụ end-to-end: PAR, Request Object và replay protection

Một web client cần yêu cầu người dùng xác thực và xin `orders.read` cho API đơn hàng.

1. Client tạo state `S1`, nonce `N1`, PKCE verifier `V1` và challenge `C1`.
2. Client tạo authorization request với redirect URI đã đăng ký, `scope=openid orders.read`, resource API đơn hàng và PKCE challenge.
3. Client gửi request đến PAR endpoint qua TLS và xác thực theo client registration.
4. AS kiểm tra client, redirect URI, scope, resource và policy; lưu request gắn với client cùng deadline.
5. AS trả `request_uri=R1` và `expires_in`.
6. Client mở browser đến authorization endpoint với `client_id` và `request_uri=R1`.
7. AS tra cứu R1, xác minh client binding và expiry, rồi tiếp tục đăng nhập/consent.
8. AS trả authorization code về redirect URI.
9. Client kiểm tra state S1, đổi code bằng verifier V1.
10. AS xác minh code chưa dùng, PKCE verifier và redirect/client binding; cấp token.
11. Client xác minh ID token với nonce N1 và chỉ sau đó thiết lập phiên.
12. Nếu R1 được gửi lại sau khi đã hết hạn hoặc bị đánh dấu consumed theo policy, AS từ chối và yêu cầu client tạo PAR request mới.

```mermaid
flowchart TD
    A[Client tạo state, nonce, PKCE] --> B[POST authorization request đến PAR]
    B --> C[AS xác thực client và kiểm tra request]
    C --> D[AS lưu request, gắn client và expiry]
    D --> E[AS trả request_uri + expires_in]
    E --> F[Browser mở authorization endpoint với request_uri]
    F --> G{Handle còn hạn và đúng client?}
    G -- Không --> H[Từ chối, client tạo PAR request mới]
    G -- Có --> I[Đăng nhập và consent]
    I --> J[Callback với code + state]
    J --> K[Client kiểm tra state và đổi code + verifier]
    K --> L[AS kiểm tra code one-time và PKCE]
    L --> M[Token response]
    M --> N[Client xác minh ID token nonce và thiết lập phiên]
```

Ví dụ cho thấy nhiều lớp bảo vệ cùng tồn tại: PAR bảo vệ authorization request ở back-channel, request URI có client binding và expiry, state bảo vệ callback, PKCE bảo vệ code, nonce bảo vệ ID token, và code one-time ngăn đổi code lặp.

## 19. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Nhầm `request_uri` với `redirect_uri` | Cấu hình callback/fetch sai, có thể tạo redirect hoặc fetch không an toàn | Tách rõ vai trò và policy từng URI |
| Cho OP fetch URL tùy ý | SSRF, truy cập mạng nội bộ hoặc metadata endpoint | Allowlist, HTTPS, DNS/IP checks, redirect controls và egress policy |
| PAR handle không gắn với client | Client khác có thể dùng handle bị lộ | Bind handle với client ID đã xác thực |
| Handle khó đoán kém | Enumeration hoặc sử dụng request của client khác | Entropy cao, rate limit và không tiết lộ existence |
| Không kiểm tra `expires_in`/`exp` | Request cũ tiếp tục được chấp nhận | Lifetime ngắn, expiry validation và cleanup |
| Cho rằng `jti` tự chống replay | Cùng JWT vẫn có thể gửi lại nhiều lần | Replay cache nguyên tử và phân tán |
| Replay cache chỉ local | Replay qua instance khác có thể thành công | Shared store hoặc cơ chế nhất quán |
| Cho phép clock skew quá rộng | Kéo dài cửa sổ replay | Đồng bộ thời gian và skew nhỏ |
| Retry authorization code cũ | Dùng lại code đã tiêu thụ | Code one-time; tạo flow mới khi cần |
| Bỏ PKCE khi dùng PAR | PAR không bảo vệ code interception | Dùng PKCE độc lập với PAR |
| Log full request URI/authorization URL | Rò rỉ handle hoặc dữ liệu giao dịch | Redaction và fingerprint |
| Trộn tham số ngoài với Request Object không theo profile | Thay đổi ý nghĩa request hoặc xung đột policy | Áp dụng đúng quy tắc OIDC/JAR, từ chối xung đột |
| Dùng request URI tĩnh có nội dung nhạy cảm | Người không được phép có thể truy cập nội dung | Bảo vệ endpoint, tránh dữ liệu nhạy cảm trong URI và dùng handle ngắn hạn |
| Không giới hạn response fetch | DoS qua response lớn/chậm | Timeout, response-size cap và rate limit |

## 20. Danh sách kiểm tra triển khai

- Đã phân biệt `request_uri`, `redirect_uri`, `authorization_endpoint` và `token_endpoint` chưa?
- Nếu dùng Request Object, chữ ký, issuer/client, audience và thời hạn có được xác minh theo profile không?
- Nếu dùng `request_uri`, nguồn URI có được ràng buộc với client registration và HTTPS không?
- OP có chặn SSRF, redirect ngoài allowlist, DNS rebinding và truy cập mạng nội bộ không?
- Nếu dùng PAR, AS có bind handle với client ID, sinh handle khó đoán và trả `expires_in` không?
- Client có dùng đúng handle và dừng sử dụng sau expiry không?
- AS có kiểm soát replay/duplicate use của request handle theo policy không?
- `iat`, `nbf`, `exp` có được kiểm tra với clock skew nhỏ và đồng hồ được đồng bộ không?
- Request Object/assertion có `jti` duy nhất khi profile yêu cầu không?
- Replay cache có thao tác nguyên tử, shared consistency và TTL phù hợp không?
- Authorization code có lifetime ngắn, client/redirect binding và one-time use không?
- PKCE `S256`, state và OIDC nonce có được dùng độc lập đúng mục đích không?
- DPoP proof/client assertion có expiry và replay detection theo profile không?
- Retry có phân biệt lỗi tạm thời với replay, hết hạn và lỗi xác thực không?
- Log có loại bỏ code, token, verifier, secret và handle nhạy cảm không?
- Đã kiểm thử handle hết hạn, client mismatch, request replay, `jti` trùng, clock skew, SSRF và replay cache outage chưa?

## 21. Tài liệu chuẩn nên tham khảo

- **OpenID Connect Core 1.0:** Request Object, `request_uri`, authentication request và các quy tắc OIDC liên quan.
- **JWT-Secured Authorization Request (JAR) – RFC 9101:** authorization request được đóng gói và bảo vệ bằng JWT.
- **Pushed Authorization Requests (PAR) – RFC 9126:** gửi authorization request đến AS qua back-channel và nhận `request_uri` cùng thời hạn.
- **OAuth 2.0 – RFC 6749:** authorization request, authorization code và token endpoint.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** ràng buộc code với client khởi tạo request.
- **JSON Web Token (JWT) – RFC 7519:** claim thời gian `iat`, `nbf`, `exp` và `jti`.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo vệ authorization flow, token và chống replay.
- **OAuth 2.0 Demonstrating Proof of Possession (DPoP) – RFC 9449:** proof gắn với method/URI, thời gian, nonce và chống phát lại.
- **JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants – RFC 7523:** JWT assertion và client authentication.

Request URI và thời hạn tạo ra ranh giới cho việc tham chiếu và sử dụng authorization request. Request Object cần được xác minh theo nguồn và profile; PAR handle cần khó đoán, gắn với client và hết hạn đúng lúc; `jti` chỉ chống replay khi verifier lưu và kiểm tra trạng thái đã dùng. Kết hợp với code one-time, PKCE, state, nonce, clock synchronization và replay cache phân tán sẽ giúp bảo vệ giao dịch OAuth/OIDC qua browser và nhiều dịch vụ.
