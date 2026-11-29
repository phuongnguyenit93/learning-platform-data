# Hết hạn thông tin truy cập và giới hạn việc gửi lại yêu cầu

Một ứng dụng đang gọi Orders API thì nhận được **`401 Unauthorized`** vì access token đã hết hạn. Ứng dụng có thể xin token mới rồi gửi lại request — nhưng **có nên gửi lại mọi loại request không? Bao nhiêu lần? Nếu request là `POST` thanh toán, đã timeout sau khi server xử lý thì sao?**

Đây là hai vấn đề khác nhau nhưng thường được triển khai trong cùng một HTTP client:

1. **Credential lifecycle:** token, session cookie hoặc API key có còn hợp lệ không, có được làm mới/thu hồi theo một cơ chế được phép không?
2. **Request retry:** request HTTP có thực sự cần gửi lại không, có an toàn khi gửi lại không, sau bao lâu và tối đa bao nhiêu lần?

Ví dụ một GET đã bị từ chối với Bearer token hết hạn:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <EXPIRED_ACCESS_TOKEN>
Accept: application/json

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-access-token",
  "title": "Invalid access token",
  "status": 401
}
```

Với HTTP response hoàn chỉnh như trên, client **có status và challenge để phân loại vấn đề**. Còn nếu client gửi `POST /v1/payments` rồi mất kết nối **trước khi có response**, client có thể **không biết server đã thực hiện thao tác hay chưa**. Lấy token mới không giải quyết được sự không chắc chắn đó.

Bài **“Hết hạn thông tin truy cập và giới hạn việc gửi lại yêu cầu”** thuộc chương **Xác thực và phân quyền**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Bài sử dụng toàn bộ ngữ cảnh HTTP request–response gồm **URL, method, status code, headers, body, phiên bản giao thức và kết nối**, đồng thời thực hành đọc lỗi, giới hạn retry, cache, redirect, content negotiation và lỗi truyền tải.

Các tên miền `example.test`, token, khóa và dữ liệu trong bài chỉ là **ví dụ giả định**, không phải credential/endpoint thật.

> **Nguyên tắc:** **Làm mới credential** và **gửi lại HTTP request** là hai quyết định tách biệt. Chỉ làm mới qua cơ chế được phép; chỉ retry khi biết **nguyên nhân**, **tính an toàn của method/body** và **giới hạn retry**. Không bao giờ coi “đã đổi token” là bằng chứng thao tác cũ chưa xảy ra.

## 1. Hiểu “hết hạn” và “không được chấp nhận” khác nhau

Một credential có thể bị từ chối vì nhiều lý do. **Hết hạn** là một nguyên nhân, không phải lời giải thích cho mọi `401` hoặc `403`.

| Trạng thái credential / request | Ví dụ | Phản ứng phù hợp |
|---|---|---|
| **Chưa cung cấp credential** | Request không có Bearer token | Nhận diện authentication challenge; lấy credential nếu được phép |
| **Hết hạn** | JWT `exp` đã qua; session idle timeout | Có thể thực hiện flow cấp mới/đăng nhập lại theo contract |
| **Bị thu hồi** | Refresh token đã bị revoke; session đã logout | Dừng dùng credential; không cố dùng lại vô hạn |
| **Sai audience / issuer / purpose** | ID token dùng thay access token của Orders API | Sửa thiết kế/cấu hình cấp token; không chỉ refresh mãi |
| **Sai chữ ký hoặc định dạng** | Access token bị sửa | Từ chối; điều tra nguồn cấp token |
| **Credential đúng nhưng thiếu scope** | `orders:read` dùng để PATCH | Authorization failure; có thể `403` |
| **Credential đúng nhưng khác tenant** | Alice muốn xem order của Bob | Object-level authorization failure; `403` hoặc masked `404` |
| **Vượt rate limit** | Key/token hợp lệ nhưng API quota hết | Có thể `429`; backoff, không đổi identity để lách quota |
| **Lỗi mạng** | TLS handshake fail hoặc timeout | Xử lý transport, chưa thể kết luận token sai |

### 1.1. Thời hạn là điều kiện cần, không phải điều kiện đủ

Một access token chưa hết hạn **vẫn có thể không được chấp nhận** vì:

- Token bị thu hồi hoặc principal bị vô hiệu hóa.
- Issuer không thuộc danh sách tin cậy của resource server.
- Audience không dành cho API đang được gọi.
- Token purpose/type sai (ví dụ refresh token hoặc OIDC ID token đưa tới API).
- Chữ ký, thuật toán, hoặc nguồn khóa xác minh không hợp lệ.
- Quyền/tenant hiện tại không còn cho phép thao tác.

Ngược lại, một access token đã hết hạn **không tự cho biết** request HTTP đã được server áp dụng hay chưa nếu response không tới được client.

### 1.2. Các thành phần liên quan trong hệ thống

```text
Client / Browser
    |
    | Credential:
    |   Authorization: Bearer ...
    |   Cookie: session=...
    |   X-API-Key: ...
    v
Gateway / API Front Door
    |
    | Có thể kiểm tra credential/quota trước origin
    v
Resource Server / Application
    |
    | Xác thực principal, scope, owner, tenant và policy
    v
Data Store / Downstream

Authorization Server / Session Store / Key Registry
    ^
    | Quản lý cấp, expiry, refresh, revoke tùy cơ chế
```

Không mặc định mọi gateway có quyền cấp mới token hoặc mọi resource server có thể refresh token. **Issuer/authorization server** và **resource server** thường có nhiệm vụ khác nhau.

## 2. Access token: expiry, nbf, exp, expires_in và clock skew

### 2.1. JWT access token có thể mang thông tin thời gian

Ví dụ một **payload JWT chỉ để minh họa**:

```json
{
  "iss": "https://identity.example.test/",
  "aud": "orders-api",
  "sub": "alice",
  "scope": "orders:read",
  "iat": 1796060000,
  "nbf": 1796060000,
  "exp": 1796060900
}
```

| Claim | Ý nghĩa | Lưu ý |
|---|---|---|
| **`iat`** | *Issued at*: thời điểm phát hành | Không mặc nhiên là thời điểm server chấp nhận mọi request |
| **`nbf`** | *Not before*: thời điểm trước đó token không được chấp nhận | Có thể có leeway giới hạn theo policy |
| **`exp`** | *Expiration time*: thời điểm token hết hiệu lực | Verifier phải từ chối khi không còn hiệu lực, theo quy tắc/profile |
| **`iss`** | Issuer | Phải khớp nguồn đã tin |
| **`aud`** | Audience | Phải phù hợp chính API nhận token |
| **`scope`** | Quyền yêu cầu/cấp theo issuer contract | Không thay object-level authorization |

JWT NumericDate là **số giây kể từ Unix epoch** (theo định nghĩa JWT), không phải milliseconds của JavaScript `Date.now()`. Các con số trên chỉ minh họa, **không phải token đang được xác minh**.

**Quan trọng:** decode Base64URL payload **không xác minh** issuer, signature, algorithm hoặc token purpose. Client có thể dùng thời gian đã biết để **dự tính thời điểm làm mới**, nhưng **resource server phải xác minh credential một cách độc lập**. Không dùng `exp` chưa verify làm bằng chứng xác thực.

### 2.2. `expires_in` không giống `exp`

OAuth token endpoint có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

`expires_in=900` là **thời gian sống tính bằng giây** được token response công bố cho client, ví dụ 15 phút. `exp` (nếu access token là JWT) là **thời điểm hết hạn tuyệt đối** trong claims theo profile. Không mặc nhiên lấy ngày hiện tại rồi suy ra mọi token đều có cả hai trường hoặc chúng luôn khớp từng giây.

Client có thể lấy thời điểm nhận response cùng lifetime để tính **thời điểm làm mới sớm hơn một khoảng đệm**. Thời gian được cấp thực tế phụ thuộc issuer, network latency và chính sách. Dùng deadline từ nguồn thời gian ổn định khi lập lịch/timeout trong tiến trình, không phụ thuộc duy nhất đồng hồ thiết bị có thể bị chỉnh.

### 2.3. Không đặt margin cực lớn hoặc tự bỏ expiry

Ví dụ token dự kiến hết hạn sau 15 phút, client có thể chủ động xin token mới **trước khi hết hạn một khoảng nhỏ** để tránh vừa gửi xong thì token hết hạn giữa đường.

Nhưng:

- Refresh quá sớm cho mọi request gây tải lên authorization server.
- Refresh theo cùng một mốc tại hàng nghìn instances có thể gây **thundering herd**.
- Margin quá lớn làm lãng phí lifetime hoặc tạo vòng refresh.
- Leeway khi verify không được quá rộng để âm thầm chấp nhận token hết hạn trong thời gian dài.

Cần phân biệt **proactive refresh ở client** với **clock-skew tolerance ở server**. Client làm mới sớm không được dùng để yêu cầu server bỏ kiểm tra `exp`.

### 2.4. Opaque token không cho client đọc expiry từ payload

Một **opaque access token** có thể chỉ là chuỗi khó đoán. Resource server xác minh qua token store hoặc introspection theo issuer contract. Client không nên tự tách dấu chấm, giải mã hoặc đoán thời hạn của opaque token. Dựa vào **`expires_in`/metadata do issuer cấp**, hoặc contract/lỗi từ server.

### 2.5. Thời điểm cấp quyền thay đổi trước khi token hết hạn

Giả sử Alice được cấp token `orders:write` lúc 10:00, nhưng admin thu hồi quyền lúc 10:05. Nếu Orders API chỉ xác minh JWT cục bộ mà không tra trạng thái mới, token có thể tiếp tục được chấp nhận tới `exp`.

Thiết kế phải xác định **độ trễ thu hồi quyền chấp nhận được**, dùng lifetime ngắn, revocation/introspection, denylist, policy lookup hoặc cơ chế khác nếu cần. **Token chưa hết hạn không chứng minh quyền hiện tại vẫn còn**.

## 3. Session cookie và API key cũng có vòng đời

Access token OAuth không phải kiểu credential duy nhất có expiry.

### 3.1. Cookie hết hạn ở browser và session hết hạn ở server

Ví dụ server đặt cookie phiên:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
Cache-Control: no-store
Content-Length: 0

```

`Max-Age=1800` hướng dẫn browser về thời gian lưu cookie. Ở server, session có thể còn:

- **Idle timeout:** hết hạn sau khoảng không hoạt động.
- **Absolute timeout:** hết hạn sau một tổng thời gian dù có hoạt động.
- **Revocation/logout:** bị hủy chủ động.
- **Security reauthentication:** yêu cầu login/MFA mới cho một action nhạy cảm.

**Cookie còn tồn tại ở browser không bảo đảm session còn hợp lệ ở server.** Ngược lại, server session vẫn còn nhưng browser đã xóa cookie thì browser không còn định danh phiên đó.

### 3.2. Xóa cookie không thay việc thu hồi session

```http
HTTP/1.1 204 No Content
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store

```

Khi logout, server nên vô hiệu hóa session tương ứng theo cơ chế thiết kế **và** xóa cookie đúng name/scope. Nếu chỉ xóa cookie mà session ID bị sao chép từ trước vẫn hoạt động tại server, attacker có thể sử dụng phiên đó.

Session ID cần khó đoán; sau login/nâng mức xác thực có thể cần rotate ID để chống session fixation. Browser còn phải xét Secure/HttpOnly/SameSite và CSRF policy.

### 3.3. API key hết hạn hoặc bị rotate

Một key của service-to-service có thể bị:

1. **Đặt expiration date** theo key registry.
2. **Thu hồi** vì có dấu hiệu rò rỉ.
3. **Thay thế qua rotation** — key mới và key cũ có thể tồn tại song song ngắn hạn theo rollout policy.
4. **Giới hạn theo project, scope, network hoặc quota**.

API key **không có refresh token mặc định** như OAuth access token. Nếu một API key hết hạn, service cần **provision/rotate theo quy trình quản trị key** được phép, không gửi key cũ tới `/token` ngẫu nhiên để tìm credential mạnh hơn.

Header `X-API-Key` chỉ là ví dụ theo contract; nó **không phải HTTP authentication scheme chuẩn hóa chung**. Status lỗi khóa thiếu/sai/hết hạn có thể khác nhau giữa providers; client phải dựa trên tài liệu API cụ thể.

### 3.4. So sánh thời hạn các loại credential

| Loại | Bên kiểm soát expiry chính | Cơ chế cấp lại phổ biến | Điều không nên làm |
|---|---|---|---|
| OAuth access token | Authorization server + resource token validation | Refresh/authorization flow nếu được cấp và hỗ trợ | Dùng refresh token gọi API nghiệp vụ |
| Refresh token | Authorization server | Rotation hoặc reauthorization theo policy | Replay token cũ sau rotation |
| Session cookie | Browser cookie policy + server session state | Login/session renewal hợp lệ | Tự retry POST nhạy cảm sau redirect login |
| API key | API/key management platform | Provision/rotation theo contract | Hard-code khóa mới vào frontend hoặc log |
| OIDC ID token | OpenID Provider + OIDC client validation | OIDC authentication flow | Dùng ID token làm access token |

## 4. HTTP 401: credential sai/hết hạn và challenge

### 4.1. Chưa có Bearer token

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

Theo HTTP semantics (RFC 9110), response `401` của HTTP authentication framework phải có **ít nhất một `WWW-Authenticate` challenge phù hợp**. Khi client không gửi token, server thường không công bố `invalid_token` vì chưa có token để xác minh.

### 4.2. Token đã gửi nhưng không hợp lệ

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <EXPIRED_TOKEN>

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
```

Trong **OAuth 2.0 Bearer Token Usage (RFC 6750)**, `invalid_token` là mã lỗi theo Bearer scheme, có thể do hết hạn, bị thu hồi, token không được chấp nhận hoặc vấn đề xác minh khác.

Không suy ra **chắc chắn `exp` đã qua** chỉ vì thấy `invalid_token`. Khi một cấu hình issuer/audience sai, việc refresh liên tục có thể tạo token mới nhưng vẫn bị từ chối.

### 4.3. `WWW-Authenticate` khác body lỗi

`WWW-Authenticate` là **response header** chứa authentication challenge. `Content-Type: application/problem+json` mô tả **body** theo RFC 9457; body có thể rỗng hoặc HTML do gateway sinh.

Client phải đọc:

1. **HTTP status thực nhận**.
2. **WWW-Authenticate** nếu phù hợp, theo parser/contract của scheme.
3. **Content-Type** trước khi parse body.
4. **Thông tin chẩn đoán ổn định** được API công bố, tránh phụ thuộc vào chuỗi `detail` có thể bản địa hóa.

Một header như:

```http
WWW-Authenticate: Bearer realm="orders", error="invalid_token", error_description="Expired"
```

có **một challenge với nhiều auth-params**. Không tự tách mọi dấu phẩy bằng `split(",")`, vì HTTP authentication grammar còn cho phép danh sách nhiều challenges và quoted strings.

### 4.4. Nhận 401 có phải lúc nào cũng refresh không?

**Không.** Client nên kiểm tra liệu:

- Endpoint này có thực sự dùng Bearer access token?
- Credential đã gửi là access token đúng issuer/audience/purpose?
- Có flow cấp lại được phép hay không?
- Response này đến từ resource server/gateway hay từ proxy/login endpoint?
- Request có thể replay an toàn không?
- Retry trước đó đã dùng **token mới** nhưng vẫn 401 chưa?

Nếu nguyên nhân là **không có quyền**, **sai audience cố định** hoặc cấu hình issuer, refresh vô hạn không sửa được. Một chính sách thực dụng là **tối đa một lần thay token và replay có kiểm soát** cho một request đủ điều kiện, sau đó trả lỗi lên caller.

## 5. Phân loại status trước khi quyết định retry

Một HTTP client tốt không có một quy tắc “mọi status lớn hơn hoặc bằng 400 đều retry”. **Status nói những điều khác nhau** về authentication, authorization, giới hạn tải, điều kiện ghi và trạng thái hạ tầng.

| Quan sát | Ý nghĩa chính | Retry tự động? |
|---|---|---|
| **`200`, `201`, `204`** | Thành công theo ngữ nghĩa endpoint | Không gửi lại vì “chưa thấy JSON”; 204 không có body |
| **`301`/`302`/`303`/`307`/`308`** | Redirect | Phụ thuộc method/body và policy **chuyển credentials**; không coi là token expiry |
| **`400 Bad Request`** | Request không hợp lệ theo contract | Thường sửa request, không lặp nguyên request |
| **`401 Unauthorized`** | Không có credential hợp lệ cho protected resource | Có thể lấy credential mới theo flow và retry **có giới hạn** |
| **`403 Forbidden`** | Server hiểu nhưng từ chối thực hiện | Thường không retry cùng credential |
| **`404 Not Found`** | Resource vắng hoặc bị che giấu | Không đoán là token hết hạn |
| **`408 Request Timeout`** | Server không nhận đủ request trong thời gian chờ theo semantics | Có thể retry theo contract và tính an toàn của operation |
| **`409 Conflict`** | Xung đột trạng thái tài nguyên | Cần giải quyết conflict, không tự lặp mù |
| **`412 Precondition Failed`** | Điều kiện như `If-Match` không thỏa | Cần cập nhật dữ liệu/ETag và xử lý xung đột |
| **`425 Too Early`** | Server không muốn xử lý request có nguy cơ bị replay khi dùng early data | Tôn trọng cơ chế early-data policy; không ép replay tùy ý |
| **`429 Too Many Requests`** | Rate limit/quota | Có thể retry theo `Retry-After`/backoff và budget |
| **`500 Internal Server Error`** | Lỗi server | Chỉ retry nếu operation cho phép, không mặc định mãi |
| **`502 Bad Gateway`** | Gateway nhận lỗi upstream | Có thể retry có giới hạn; chú ý thao tác đã tới origin chưa |
| **`503 Service Unavailable`** | Dịch vụ tạm không sẵn sàng | Có thể retry theo `Retry-After` và budget |
| **`504 Gateway Timeout`** | Gateway không nhận upstream kịp | **Kết quả thao tác ghi có thể chưa rõ**, cần idempotency/tra trạng thái |
| **DNS/TLS/connect timeout** | Lỗi truyền tải trước hoặc trong request | **Có thể chưa có HTTP status**; điều kiện retry phụ thuộc mức đã gửi và idempotency |

### 5.1. 403 insufficient_scope không phải token hết hạn

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
Content-Length: 0

```

Token có thể **hợp lệ** nhưng không có `orders:write`. Refresh lại token với scope cũ không tự tạo quyền. Nếu ứng dụng cần quyền bổ sung, phải thực hiện **ủy quyền/cấp quyền theo policy**, không chuyển sang tài khoản admin hoặc thử credential của người khác để lách `403`.

Không phải mọi `403` đều liên quan Bearer token: WAF, IP policy, CSRF failure và resource-level policy cũng có thể trả 403. Client nên giữ thông tin tầng tạo lỗi, không tự kích hoạt token refresh chỉ vì thấy body chứa chữ “forbidden”.

### 5.2. 404 có thể được dùng để che giấu tài nguyên

Ví dụ user Alice có token hợp lệ nhưng order 913 thuộc tenant khác. Server có thể trả:

```http
HTTP/1.1 404 Not Found
Cache-Control: no-store
Content-Type: application/problem+json

{"type":"about:blank","title":"Not Found","status":404}
```

Điều này không cho phép client tự thử các ID khác hoặc refresh liên tục. HTTP cho phép origin che giấu sự tồn tại của tài nguyên bị cấm bằng 404. **Object-level authorization vẫn phải được thực thi**.

### 5.3. 429 không giải quyết bằng việc đổi token

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Too Many Requests","status":429}
```

`429` thông báo giới hạn tần suất. Nếu API key/access token còn hợp lệ nhưng quota theo tài khoản/project đã đầy, việc **liên tục làm mới token** hoặc chuyển qua nhiều tài khoản để vượt giới hạn không phải retry hợp lý.

Giảm tải, tuân thủ `Retry-After`/rate policy, áp dụng backoff và giới hạn thử lại.

### 5.4. 503 và Retry-After

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Cache-Control: no-store
Content-Length: 0

```

`503` là tình huống dịch vụ tạm không sẵn sàng, **không phải** chứng cứ token sai. `Retry-After: 120` là gợi ý đợi 120 giây trước khi thử tiếp theo semantics của trường; ứng dụng vẫn phải xét deadline/budget và liệu thao tác có thể replay an toàn.

### 5.5. 407 là credential của proxy, không phải access token của API

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-proxy"
Content-Length: 0

```

Forward proxy dùng `Proxy-Authenticate`/`Proxy-Authorization`, tách biệt với origin `WWW-Authenticate`/`Authorization`. **Không gửi refresh token/access token cho proxy** chỉ vì thấy HTTP 407.

## 6. Phân biệt “gửi lại có an toàn?” theo HTTP method

HTTP định nghĩa **safe methods** và **idempotent methods** — hai khái niệm liên quan nhưng không đồng nhất.

### 6.1. Safe và idempotent nghĩa là gì?

**Safe:** method được định nghĩa với ngữ nghĩa chủ yếu là **đọc**, không yêu cầu một thay đổi trạng thái được client mong đợi.

**Idempotent:** tác động dự định của **nhiều request giống hệt nhau** trên server có cùng ngữ nghĩa cuối cùng như một request (theo method semantics). Điều này **không đồng nghĩa không có log/billing/side effects phụ**, không bảo đảm response của lần 1 và 2 giống nhau, và cũng không miễn trừ authorization.

| Method | Safe theo HTTP semantics? | Idempotent theo HTTP semantics? | Nhận xét khi retry |
|---|---|---|---|
| **GET** | Có | Có | Thường phù hợp retry nếu server đúng semantics, request không biến GET thành thao tác ghi |
| **HEAD** | Có | Có | Giống GET về ý nghĩa kiểm tra representation, không có response content |
| **OPTIONS** | Có | Có | Có thể retry theo policy; preflight CORS không tự xác thực user |
| **PUT** | Không | Có | Thường đặt lại representation; retry chỉ khi request/body có thể phát lại và contract an toàn |
| **DELETE** | Không | Có | Xóa lặp theo semantics idempotent; status lần sau có thể khác (204 rồi 404) |
| **POST** | Không | Không được bảo đảm | Cần contract/idempotency key/kiểm tra trạng thái nếu có rủi ro lặp thao tác |
| **PATCH** | Không | Không được bảo đảm | Có thể được thiết kế idempotent trong trường hợp cụ thể, nhưng không mặc định |

**HTTP idempotency là định nghĩa về hiệu ứng dự định của method**, không phải cam kết mọi backend triển khai đúng. Một endpoint đặt tên `GET /charge` nhưng thực hiện thanh toán là **thiết kế sai semantics** và không an toàn để tự retry.

### 6.2. PUT idempotent nhưng chưa chắc replay không gây vấn đề

```http
PUT /v1/profile/preferences HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Content-Type: application/json
If-Match: "prefs-v7"

{"theme":"dark"}
```

Với PUT, gửi hai lần cùng representation về mặt ngữ nghĩa có thể cho kết quả trạng thái cuối tương tự. Nhưng:

- Nếu request có `If-Match`, lần thứ hai có thể bị `412 Precondition Failed` vì ETag đã đổi.
- Nếu credential hết hạn giữa hai lần, lần thứ hai có thể bị `401`.
- Server vẫn có thể ghi audit events hoặc metric cho từng request.
- Body có thể cần được dựng lại nếu HTTP client dùng một streaming publisher chỉ đọc được một lần.

Vì thế **method idempotent không đủ để cho phép retry vô hạn**.

### 6.3. DELETE có thể có status khác ở lần lặp

```text
DELETE /v1/items/42 -> 204 No Content
DELETE /v1/items/42 -> 404 Not Found
```

Nếu tài nguyên đã bị xóa ở lần đầu, lần thứ hai trả 404 vẫn có thể phù hợp với **trạng thái cuối cùng idempotent**. Đừng tự phân loại lần lặp là lỗi token. Khi cần kết luận **hành động trước đã thành công hay chưa**, dựa vào contract/idempotency của endpoint và việc đọc trạng thái.

### 6.4. POST có thể tạo hai đối tượng

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Content-Type: application/json

{"orderId":812,"amount":250000,"currency":"VND"}
```

Nếu client timeout sau khi gửi request, origin có thể đã tạo payment đầu tiên. Gửi lại cùng POST mà không có bảo vệ có thể tạo **hai payments**.

Không coi:

- “Request body giống nhau” là đủ để server tự deduplicate.
- “Client chưa thấy 200” là bằng chứng server chưa xử lý.
- “Đã refresh token” là bảo đảm thao tác trước chưa xảy ra.

### 6.5. PATCH có thể được thiết kế idempotent, nhưng không mặc định

Ví dụ PATCH “đặt trạng thái là DRAFT” có thể idempotent nếu contract định nghĩa rõ. Nhưng PATCH “tăng số lượng thêm 1” **không idempotent**:

```json
{"operation":"incrementQuantity","amount":1}
```

Nếu lặp hai lần, quantity có thể tăng 2. Retry policy phải dựa trên **ngữ nghĩa operation**, không chỉ tên method hoặc status từ lần gọi trước.

## 7. Idempotency key: bảo vệ thao tác ghi khỏi retry trùng

Đối với các thao tác POST/PATCH tạo side effect, API có thể hỗ trợ **idempotency key** theo contract để nhận diện một **ý định nghiệp vụ** cần thực hiện **một lần**, kể cả khi client gửi lại HTTP request.

### 7.1. Request có idempotency key

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <VALID_ACCESS_TOKEN>
Idempotency-Key: "pay-req-812-random-7c9d"
Content-Type: application/json
Accept: application/json

{"orderId":812,"amount":250000,"currency":"VND"}
```

Header và cách biểu diễn giá trị trên đây chỉ là **ví dụ theo API contract**. Khi một provider sử dụng trường `Idempotency-Key` theo chuẩn/profile cụ thể, cần tuân thủ **cú pháp và yêu cầu của provider** (ví dụ kiểu giá trị, tính duy nhất, TTL và response cho request trùng). Không mặc định mọi API hỗ trợ header này.

### 7.2. Ý định nghiệp vụ mới phải có key mới

Quy tắc thực hành:

- **Cùng một logical operation, khi retry:** dùng **cùng key**.
- **Một thao tác mới**, dù số tiền giống hệt: tạo **key mới**.
- **Cùng key nhưng payload khác:** server phải ngăn việc trộn hai ý định, thường báo lỗi theo contract.
- **Key phải khó đoán, đủ duy nhất trong phạm vi được định nghĩa**, ví dụ UUID v4 được sinh bằng nguồn ngẫu nhiên an toàn.
- **TTL của key** phải phù hợp với thời gian có khả năng retry, nhưng server/provider quyết định chính sách lưu.

Nếu client **tạo key khác mỗi lần retry**, nó đã phá vỡ ý nghĩa deduplication. Nếu dùng một key cho tất cả payments của một khách hàng, nó cũng có thể từ chối nhầm các payment độc lập.

### 7.3. Server cần deduplicate trước side effect

Luồng khái niệm:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant P as Payments API
    participant DB as Transaction Store
    C->>G: POST payment + Idempotency-Key K
    G->>P: Forward request K
    P->>DB: Atomic reserve/check K + operation fingerprint
    DB-->>P: Chưa có K: cho phép thực hiện một lần
    P->>DB: Tạo payment + ghi kết quả của K
    Note over C,P: Response lần đầu có thể bị mất trên đường về
    C->>G: Retry POST cùng K và payload
    G->>P: Forward request K
    P->>DB: Tra kết quả của K
    DB-->>P: K đã xử lý: kết quả đã biết
    P-->>C: Trả lại kết quả theo contract, không tạo payment mới
```

Một server đúng cần xét **concurrent requests cùng key**, **fingerprint payload**, transaction/atomicity, lỗi giữa “reserve” và “commit”, thời hạn retention và kết quả đã hoàn thành/chưa hoàn thành.

Chỉ ghi một key vào cache sau khi side effect đã xảy ra **có thể quá muộn** nếu hai requests chạy đồng thời. Cần một cơ chế đồng bộ/atomic lưu kết quả theo contract, không tự xây dedup bằng một biến map không bền vững trong một instance khi hệ thống chạy nhiều replicas.

### 7.4. Không hứa “exactly-once” xuyên mọi hệ thống chỉ vì có header

Idempotency key giúp **giảm nguy cơ thực hiện trùng một logical operation**, nhưng toàn bộ chuỗi payment → event → webhook → downstream có thể có retries và lỗi riêng. Muốn xử lý end-to-end cần:

- Idempotent business operations/unique constraints.
- Transactional state management hoặc outbox khi phù hợp.
- Dedupe ở consumer/downstream.
- Reconciliation và cách tra trạng thái sau timeout.
- Rõ ràng phạm vi key: per-user/per-tenant/per-endpoint/operation fingerprint.

Không gửi key chứa password, API token hoặc dữ liệu cá nhân thô. Một UUID ngẫu nhiên độc lập thường dễ quản lý hơn là ghép email/số thẻ vào key.

### 7.5. Khi endpoint không có idempotency support

Không có key/contract đáng tin thì client nên:

1. Không tự retry thao tác ghi khi kết quả chưa xác định.
2. Tra trạng thái qua API business identifier nếu có.
3. Chờ xác nhận từ server qua response/webhook/reconciliation thích hợp.
4. Báo “trạng thái chưa xác định” thay vì khẳng định thất bại.
5. Khi cần, thiết kế lại API với idempotency support trước khi bật retry.

Đặc biệt, **một 504 từ gateway sau POST không chứng minh origin chưa tạo payment**.

## 8. Retry budget: giới hạn số lần, thời gian và tải

Một retry policy phải có **điểm dừng rõ ràng**. Việc giới hạn chỉ bằng “tối đa 3 lần” đôi khi chưa đủ, bởi một request đơn lẻ có thể timeout lâu, hoặc các tầng client → gateway → service đều tự retry làm nhân số request lên rất lớn.

### 8.1. Những giới hạn cần định nghĩa

| Giới hạn | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| **Max attempts** | Tổng số lần gửi HTTP request, **kể cả lần đầu** | 3 attempts = 1 lần gốc + tối đa 2 retries |
| **Max refresh attempts** | Số lần lấy credential mới do authentication failure | Tối đa 1 lần cho một logical GET |
| **Per-attempt timeout** | Thời gian chờ từng request | Ví dụ 4 giây tùy API |
| **Overall deadline** | Thời hạn chung cho toàn bộ logical operation | Ví dụ 10 giây kể cả backoff/refresh |
| **Retryable status/exception** | Phân loại lỗi được retry | 429/503 cho GET, một số lỗi transport có điều kiện |
| **Backoff** | Khoảng đợi tăng dần giữa các lần thử | Exponential backoff |
| **Jitter** | Thêm độ ngẫu nhiên để các clients không retry cùng lúc | Randomized delay |
| **Retry-After** | Thời điểm/thời gian server yêu cầu chờ | Ưu tiên khi hợp lệ, nhưng vẫn chịu deadline |
| **Concurrency cap** | Số retries/refresh đang chạy song song | Không mở hàng trăm connections mới |
| **Retry budget toàn hệ thống** | Tỷ lệ retries trên request thực | Ngăn retry storm trong sự cố lớn |

Các con số trong bảng **không phải giá trị chuẩn** cho mọi hệ thống; chúng là ví dụ. Endpoint thanh toán, GET dữ liệu tĩnh và hệ thống thời gian thực có nhu cầu khác nhau.

### 8.2. Sơ đồ quyết định retry

```mermaid
flowchart TD
    A["Một HTTP attempt hoàn tất hoặc thất bại"] --> B{"Có nhận HTTP status?"}
    B -- "Không" --> C["Phân loại transport và request đã được gửi tới đâu"]
    B -- "Có" --> D{"Status / challenge?"}
    D -- "401" --> E{"Flow cấp mới hợp lệ, chưa refresh, replay an toàn?"}
    E -- "Có" --> F["Lấy credential mới và thử một lần có giới hạn"]
    E -- "Không" --> G["Dừng, báo cần authentication/không rõ"]
    D -- "403/404/409/412" --> H["Không retry mù, xử lý policy/contract"]
    D -- "429/503 hoặc lỗi retryable" --> I["Đọc Retry-After, backoff và jitter"]
    D -- "2xx" --> J["Hoàn tất theo response/contract"]
    D -- "Khác" --> K["Phân loại theo status và endpoint semantics"]
    C --> L{"Có thể replay an toàn, đủ attempts/deadline?"}
    I --> L
    L -- "Không" --> M["Dừng, giữ trạng thái/điều tra"]
    L -- "Có" --> N["Chờ, gửi lại theo policy"]
    F --> O["Một HTTP attempt mới"]
    N --> O
```

Sơ đồ giả định biết rõ **method, body replayability và idempotency contract**. Không có policy toàn cầu an toàn cho mọi request HTTP.

### 8.3. Exponential backoff và jitter

Một công thức minh họa:

```text
base = 200 milliseconds
cap  = 5000 milliseconds
attemptIndex = 0, 1, 2, ...

maximumDelay = min(cap, base * 2^attemptIndex)
actualDelay  = random(0, maximumDelay)  // full jitter
```

Với full jitter, nhiều clients sẽ không đồng loạt retry đúng cùng giây. Tuy nhiên:

- Cần giới hạn overflow nếu attemptIndex lớn.
- Nếu server có `Retry-After` hợp lệ, không được dùng jitter để **retry sớm hơn thời gian được yêu cầu**.
- Khi deadline sắp hết, có thể **bỏ retry** thay vì chờ rồi gửi request quá hạn.
- Không để client retry tự động thành một vòng lặp vô hạn khi 503 liên tục.
- Đặt **rate/concurrency limits** chung, vì hàng nghìn clients có retry riêng vẫn có thể tạo tải cực lớn.

### 8.4. Retry ở nhiều tầng có thể khuếch đại tải

```text
SDK (3 attempts)
  -> Gateway (3 attempts)
     -> Microservice (3 attempts)

Worst-case chain: 3 × 3 × 3 = 27 lần gọi downstream
cho một logical request ở tầng SDK
```

Con số là minh họa cấu hình retry nhân lên giữa các tầng, không phải mặc định của mọi gateway. Cần quyết định **tầng nào sở hữu retry** và cách chuyển deadline/budget qua các service, tránh mỗi tầng đều “tự cứu” bằng retry nhiều lần.

### 8.5. Circuit breaker và bulkhead

Khi upstream liên tục lỗi, retry liên tục có thể làm trầm trọng sự cố. Những cơ chế có thể kết hợp:

- **Circuit breaker:** tạm ngừng gửi request tới upstream có tỷ lệ lỗi cao; probe lại theo policy.
- **Bulkhead/concurrency limit:** tránh một downstream chậm chiếm hết threads/connections.
- **Timeout và cancellation:** dừng request vượt deadline, không giữ tài nguyên mãi.
- **Queue/backpressure:** không tiếp tục nhận khối lượng work vượt khả năng xử lý.

Đây là kiểm soát **độ tin cậy**, không thay thế authentication/authorization hay idempotency.

## 9. Retry-After: đọc đúng giá trị từ response

Header **`Retry-After`** có hai dạng chính theo HTTP semantics:

1. **`delay-seconds`:** số nguyên không âm, tính bằng giây.
2. **`HTTP-date`:** thời điểm HTTP-date mà client nên đợi tới.

### 9.1. Dạng delay-seconds

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

```

Client được hướng dẫn không nên retry trước khoảng 30 giây. Điều này **không buộc** client phải retry; nếu user đã hủy thao tác hoặc deadline nhỏ hơn 30 giây, **dừng** là phù hợp.

### 9.2. Dạng HTTP-date

```http
HTTP/1.1 503 Service Unavailable
Date: Sun, 29 Nov 2026 10:00:00 GMT
Retry-After: Sun, 29 Nov 2026 10:01:00 GMT
Content-Length: 0

```

Đây là một ví dụ với timestamp giả định. Giá trị Retry-After là **ngày HTTP**, không phải số milliseconds Unix. Client cần parser HTTP-date phù hợp, xét thời gian hiện tại và clock skew theo policy.

Không dùng cách tách dấu phẩy rồi parse một phần của ngày; một HTTP-date có thể chứa dấu phẩy như `Sun, ...`.

### 9.3. Retry-After còn xuất hiện trong redirect

`Retry-After` cũng có ý nghĩa đối với một số response **3xx**, diễn đạt khoảng thời gian chờ tối thiểu trước khi thực hiện request được redirect. Vì vậy **không mặc định header chỉ dùng trong 429 và 503**; đọc status và context trước khi xử lý.

### 9.4. Nếu header không hợp lệ hoặc quá lớn?

Client có thể:

- Bỏ qua Retry-After không hợp lệ theo contract và dùng backoff mặc định.
- Áp **cap** phù hợp, hoặc quyết định **không retry** nếu thời gian chờ vượt deadline.
- Tránh lập lịch vô hạn khi server gửi giá trị hàng ngày/năm hoặc header không thể parse.
- Không biến số âm, số thực hoặc chuỗi tùy ý thành `delay-seconds` bằng cách làm tròn ngẫu nhiên.

Header do server gửi là dữ liệu để xử lý có kiểm soát; **không giao quyền khóa ứng dụng vô hạn** chỉ vì một giá trị lạ.

### 9.5. Retry-After và rate-limit headers khác nhau

Một API có thể có thêm các trường như quota còn lại, reset time hoặc chính sách rate limit. Ý nghĩa/cú pháp của chúng phụ thuộc chuẩn/profile/provider và không thay thế HTTP status.

Ví dụ `429` với `Retry-After: 30` khác `401 invalid_token`: **lấy token mới không nhất thiết giải quyết quota**, còn chờ 30 giây không làm token sai audience thành hợp lệ.

## 10. Chủ động làm mới token và làm mới sau 401

Có hai chiến lược bổ sung nhau, nhưng cả hai đều cần giới hạn.

### 10.1. Proactive refresh: trước khi hết hạn

Client đã biết lifetime của token từ token endpoint có thể làm mới sớm để giảm request bị 401:

```text
T0: token được cấp, expires_in=900
T1: client tính renewal threshold có safety margin
T2: client xin token mới qua flow đã được cấp phép
T3: thay token đang dùng sau khi nhận response thành công
T4: các HTTP requests mới dùng token mới
```

Ưu điểm: ít request bị 401. Nhược điểm: tạo tải lên issuer và cần xử lý expiry của refresh token/clock skew/concurrency.

### 10.2. Reactive refresh: chỉ khi bị 401

Client gửi request, nhận 401, sau đó **nếu** có refresh flow hợp lệ thì:

1. Nhận diện đây là **resource API 401**, không phải token endpoint error hoặc CORS failure.
2. Xác minh request đã dùng **access token** được cấp cho đúng API.
3. Kiểm tra đã thử refresh cho logical operation này chưa.
4. Gọi **authorization server/token endpoint**, không gửi refresh token tới resource API.
5. Nếu có token mới hợp lệ, **đánh giá lại khả năng replay request**.
6. Retry **tối đa một số nhỏ lần**, dưới deadline/budget.
7. Nếu vẫn 401, **dừng**, không lặp vòng refresh → 401.

Reactive refresh không phù hợp khi API luôn trả 401 do client cấu hình sai issuer hoặc gửi OIDC ID token thay access token.

### 10.3. Refresh token là credential đặc biệt

Một refresh token, nếu OAuth flow cấp, được dùng ở **token endpoint**, không được gửi trong:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <REFRESH_TOKEN>

```

Resource API phải kiểm tra token purpose/audience để từ chối token dùng sai mục đích. Refresh token thường nhạy cảm vì có thể xin access token mới; cần bảo vệ lưu trữ, rotation, expiration và revocation theo issuer.

### 10.4. Ví dụ refresh token request

Ví dụ form-urlencoded tại token endpoint:

```http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>&client_id=orders-client
```

Đây là request **minh họa**, không mô tả toàn bộ client authentication. **Confidential client** còn có thể cần xác thực theo contract (ví dụ client authentication phương thức được issuer hỗ trợ). Không đưa `client_secret` trong public browser bundle.

Một response thành công có thể:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<NEW_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "<ROTATED_REFRESH_TOKEN>"
}
```

Token response có thể **cấp refresh token mới** tùy policy. Client phải xử lý rotation và việc thay thế refresh token cũ đúng protocol; không tự giả định mọi lần refresh đều có trường `refresh_token` hoặc luôn thay đổi.

### 10.5. Refresh thất bại

Authorization server có thể trả:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

`invalid_grant` ở token endpoint có thể phản ánh refresh token đã hết hạn, bị thu hồi, không hợp lệ hoặc không phù hợp client/grant. Đó **không phải** Bearer `invalid_token` của resource server.

Khi refresh credential không còn hợp lệ, client thường phải **dừng refresh tự động**, xóa hoặc cách ly token state theo chính sách và yêu cầu user reauthentication hoặc vận hành xử lý service credential theo flow được phép.

### 10.6. Token refresh không tăng permission tự động

Nếu user bị thiếu `orders:write` và Orders API trả `403 insufficient_scope`, một refresh token exchange thông thường **không thể tự tăng quyền vượt những gì issuer đã cấp**. Có thể cần authorization/consent hoặc quy trình cấp quyền riêng.

Không dùng refresh để lách 403, không gửi lại cùng request tới mọi endpoint chỉ để tìm endpoint ít kiểm tra quyền hơn.

## 11. Refresh storm và single-flight coordination

Một ứng dụng có 100 request đồng thời nhận `401` với token cũ. Nếu **mỗi request** đều gọi `POST /token`, authorization server có thể bị quá tải; tệ hơn, nếu dùng **refresh token rotation**, nhiều requests đồng thời có thể **dùng lại refresh token đã bị xoay**, kích hoạt reuse detection hoặc làm mất phiên.

### 11.1. Ý tưởng single-flight

```mermaid
sequenceDiagram
    participant R1 as Request A
    participant R2 as Request B
    participant TM as Token Manager
    participant AS as Authorization Server
    R1->>TM: Token T cũ bị 401
    R2->>TM: Token T cũ bị 401
    Note over TM: Một refresh đang chạy cho credential identity này
    TM->>AS: POST /token (một lần)
    AS-->>TM: Token T2 (refresh rotation nếu có)
    TM-->>R1: T2
    TM-->>R2: T2
    Note over R1,R2: Mỗi request quyết định retry an toàn hay không
```

**Single-flight** nghĩa là nhiều yêu cầu cùng cần refresh một credential có thể **chia sẻ một refresh operation**. Đây là pattern triển khai, không phải tính năng bắt buộc có sẵn trong mọi HTTP client.

### 11.2. Ranh giới phối hợp

Điều phối refresh cần tính:

- **Per-principal/client/token family:** không dùng token của Alice cho Bob.
- **Process/thread:** các requests trong một JVM có thể dùng một in-flight future.
- **Multi-instance:** có thể cần distributed coordination hoặc storage với compare-and-swap, tùy kiến trúc.
- **Refresh token rotation:** cập nhật token state **atomic**, tránh refresh song song bằng token cũ.
- **Failure:** nếu refresh lỗi, các callers đều nhận trạng thái failure đúng, không mỗi caller tự bắt đầu lại vô hạn.
- **Cancellation:** một HTTP request bị user hủy không nhất thiết phải hủy refresh mà nhiều requests khác đang dùng; lifecycle cần thiết kế rõ.

### 11.3. Không đánh đồng single-flight refresh với retry request

Một lần refresh thành công **không chứng minh 100 request đều có thể replay**. Mỗi request vẫn phải tự xét method, body, idempotency key, deadline và trạng thái đã gửi.

Ví dụ một GET có thể được retry sau refresh với giới hạn. Một POST thanh toán bị mất response **không nên tự phát lại** chỉ vì token manager đã có access token mới.

### 11.4. Tránh “logout rồi request cũ refresh phiên trở lại”

Nếu người dùng logout trong lúc một refresh đang chạy, cần kiểm tra **session/token generation** trước khi lưu token mới. Nếu không, refresh response đến muộn có thể tái đặt credential sau khi user đã đăng xuất.

Một thiết kế có thể gắn **generation/version** với token store; kết quả refresh chỉ được commit nếu phiên/chủ thể vẫn còn hợp lệ và generation chưa thay đổi. Không xem refresh response “thành công” là quyền hồi sinh một session đã bị thu hồi.

## 12. Thuật toán tổng quát: phân loại lỗi trước, replay sau

Đây là **mã giả** cho một client gọi resource API có thể làm mới OAuth access token. Không phải mọi loại credential đều hỗ trợ `refreshAccessToken()`.

```text
executeWithLimitedRetry(requestSpec, tokenContext, policy):
    require requestSpec.endpoint belongs to approved resource origins
    require requestSpec.method/body/idempotency recognized by policy

    attempts = 0
    refreshAttempts = 0
    overallDeadline = start + policy.maxDuration
    tokenUsed = tokenContext.currentAccessToken()

    while attempts < policy.maxAttempts:
        if deadline exceeded or user cancelled:
            return stopped("deadline/cancelled")

        attempts += 1
        attemptRequest = rebuildRequestWithTokenAndStableOperationKey(
            requestSpec, tokenUsed)

        outcome = sendAttempt(attemptRequest, policy.perAttemptTimeout)
        releaseOrCloseResponseResources(outcome)

        if outcome.hasHttpResponse:
            status = outcome.status

            if status is 2xx:
                return successResponse(outcome)

            if status == 401
                    and requestSpec.usesOAuthAccessToken
                    and policy.allowsAuthenticationRetry
                    and refreshAttempts == 0
                    and isReplaySafe(requestSpec, outcome):
                refreshAttempts += 1
                tokenUsed = coordinatedRefreshOrNewerToken(tokenContext)
                if tokenUsed unavailable:
                    return authenticationRequired
                continue

            if status == 403 or status == 404
                    or status == 409 or status == 412:
                return responseWithoutBlindRetry(outcome)

            if status is retryable under contract
                    and isReplaySafe(requestSpec, outcome):
                delay = honorRetryAfterOrBackoff(outcome, attempts)
                if no budget/deadline for delay:
                    return stoppedWithLastResponse
                wait(delay) unless cancelled
                continue

            return response(outcome)

        else:
            # Timeout/TLS/DNS may give no HTTP status.
            if not isReplaySafeAfterTransportUncertainty(requestSpec):
                return outcomeUncertain
            if no retry budget:
                return transportError
            wait(boundedBackoffWithJitter())
            continue

    return exhaustedAttempts
```

Các hàm trên đòi hỏi **API contract**, không tự suy ra khả năng replay chỉ từ status. Đặc biệt, khi `POST` có side effect và client không nhận response, một token mới **không** là điều kiện đủ để phát lại.

### 12.1. Tách hai bộ đếm

Giả sử chính sách là:

```text
maxAttempts = 3             # bao gồm lần đầu
maxAuthenticationRefresh = 1
retryableStatuses = 429, 503  # áp dụng cho GET theo contract
overallDeadline = 10s
```

Nếu lần đầu nhận `401`, refresh token một lần và request thứ hai nhận `503`, lần thứ ba có thể được thử theo backoff nếu còn deadline và GET an toàn. **Không phát sinh thêm vòng refresh** nếu lần thứ ba lại 401.

### 12.2. Tại sao phải tách request spec khỏi attempts?

Một logical request nên lưu những thông tin không thay đổi giữa retries:

- Method, URI được phép, body hoặc cách dựng lại body.
- Content-Type/Accept và các request conditions.
- **Stable idempotency key** cho cùng business operation.
- Correlation ID với hệ thống giám sát theo contract.
- Deadline tổng, số attempts/refresh đã dùng.
- Principal/tenant/audience dự kiến.

Nếu ở mỗi attempt client tạo **một idempotency key mới**, nó đã biến một retry thành **operation mới**. Nếu làm thay principal/tenant khi refresh, request cũng có thể không còn thuộc cùng logical operation nữa.

### 12.3. Tránh retry một response đã bị xử lý một phần

Một HTTP response có thể có:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 20000

<JSON_BODY_DA_NHAN_MOT_PHAN>
```

rồi connection bị ngắt. Client đã nhận status 200 nhưng **body chưa hoàn chỉnh**. Với GET, retry để lấy lại toàn bộ representation có thể hợp lý theo cache/ETag policy. Với streaming GET phát sự kiện hoặc tác vụ có side effect, không tự giả định restart không gây trùng.

Với `POST`, response body bị ngắt **không chứng minh operation chưa commit**. Idempotency/reconciliation vẫn cần.

### 12.4. Nếu không thể xác định replayability?

**Mặc định không tự retry**. Báo trạng thái chưa xác định và để caller hoặc workflow nghiệp vụ chọn hành động, đặc biệt với payment, transfer, order creation và email gửi ra bên ngoài.

## 13. Java 11+: retry tối đa một GET sau khi có access token mới

Ví dụ dưới đây dùng **`java.net.http.HttpClient`** để gửi **GET** bằng Bearer token, đọc status 401 và, khi đã được **cấu hình cho phép** và có **token mới lấy từ cơ chế hợp lệ bên ngoài ví dụ**, gửi lại **đúng một lần**.

Điều này có chủ ý: bài không đưa refresh token vào resource API, không dạy hard-code client secret, và không giả lập một OAuth provider đầy đủ.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

public final class LimitedBearerGetRetry {
    private static final URI ORDERS_API =
            URI.create("https://api.example.test/v1/orders/812");

    private static HttpRequest buildGet(String accessToken) {
        return HttpRequest.newBuilder()
                .uri(ORDERS_API)
                .timeout(Duration.ofSeconds(8))
                .header("Authorization", "Bearer " + accessToken)
                .header("Accept",
                        "application/json, application/problem+json")
                .GET()
                .build();
    }

    private static HttpResponse<Void> sendGet(
            HttpClient client, String accessToken)
            throws IOException, InterruptedException {
        return client.send(
                buildGet(accessToken),
                HttpResponse.BodyHandlers.discarding());
    }

    public static void main(String[] args) {
        String firstToken = System.getenv("ACCESS_TOKEN");
        if (firstToken == null || firstToken.isBlank()) {
            System.err.println("Thiếu ACCESS_TOKEN của môi trường thử nghiệm.");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        try {
            // Một request GET ban đầu.
            HttpResponse<Void> first = sendGet(client, firstToken);
            System.out.println("Attempt 1 HTTP: " + first.statusCode());

            if (first.statusCode() != 401) {
                printMeaning(first.statusCode());
                return;
            }

            List<String> challenges = first.headers()
                    .allValues("WWW-Authenticate");
            System.out.println("401; số giá trị challenge: "
                    + challenges.size());

            // Cờ vận hành cho phép mô phỏng một retry.
            // Chỉ bật khi contract endpoint đã xác nhận Bearer và
            // một hệ thống cấp token hợp lệ cung cấp token mới.
            boolean allowOneRetry = "true".equalsIgnoreCase(
                    System.getenv("ALLOW_ONE_AUTH_RETRY"));
            String renewedToken = System.getenv("RENEWED_ACCESS_TOKEN");

            if (!allowOneRetry
                    || renewedToken == null
                    || renewedToken.isBlank()
                    || renewedToken.equals(firstToken)) {
                System.out.println(
                        "Dừng: không có token mới/không được phép retry.");
                return;
            }

            // GET theo HTTP semantics an toàn/idempotent; không copy
            // Authorization qua redirect khác origin.
            HttpResponse<Void> second = sendGet(client, renewedToken);
            System.out.println("Attempt 2 HTTP: " + second.statusCode());
            printMeaning(second.statusCode());

            // Không có attempt 3; không refresh vô hạn.
        } catch (IOException e) {
            System.err.println("Lỗi mạng/I-O; có thể không có status: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Bị ngắt; không tiếp tục retry.");
        }
    }

    private static void printMeaning(int status) {
        if (status == 401) {
            System.out.println("Credential vẫn không được chấp nhận.");
        } else if (status == 403) {
            System.out.println("Principal/token không đủ quyền.");
        } else if (status == 404) {
            System.out.println("Resource không có hoặc bị che giấu.");
        } else if (status == 429 || status == 503) {
            System.out.println("Rate limit/tạm ngừng; cần backoff policy.");
        } else if (status >= 300 && status < 400) {
            System.out.println("Redirect; kiểm tra Location trước.");
        } else if (status >= 200 && status < 300) {
            System.out.println("HTTP success.");
        } else {
            System.out.println("Xử lý theo API contract.");
        }
    }
}
```

### 13.1. Điều gì làm ví dụ này có giới hạn rõ?

1. Chỉ minh họa **GET**, không gửi lại payment POST/PATCH có side effect.
2. Có cờ **`ALLOW_ONE_AUTH_RETRY`**, mặc định không thử lại.
3. Yêu cầu **token mới khác token cũ**; token mới do bên ngoài cấp đúng flow.
4. **Một retry duy nhất** sau HTTP 401; kết thúc sau attempt thứ hai dù vẫn 401.
5. `Redirect.NEVER`: có cơ hội đọc response 3xx thay vì tự chuyển credential.
6. `BodyHandlers.discarding()` tiêu thụ body response hữu hạn rồi bỏ; không giữ stream chưa đóng.
7. Không ghi nguyên credential ra console, không tắt xác minh TLS.
8. Phân biệt `IOException`/`InterruptedException` với HTTP status 401/403.

**Giới hạn:** ví dụ này **không triển khai refresh token**, không có shared refresh single-flight, tổng deadline xuyên nhiều attempts hay backoff cho 429/503. Production client cần bổ sung các thành phần đó theo contract và thư viện được sử dụng; không coi đây là một SDK tổng quát.

### 13.2. Vì sao không parse Bearer challenge bằng dấu phẩy?

```http
WWW-Authenticate: Bearer realm="orders", error="invalid_token", error_description="Expired"
```

Đây là một challenge có nhiều auth-params. HTTP authentication có thể có **nhiều challenges** và quoted strings. Vì thế mã chỉ kiểm tra status, in **số giá trị challenge** để chẩn đoán; nếu muốn quyết định theo `error`, dùng **parser tuân thủ HTTP authentication grammar**, không dùng `split(",")`.

### 13.3. Nếu cần response body để chẩn đoán

Một response 401/403 có thể trả `application/problem+json`. Với Java, có thể dùng `BodyHandlers.ofString()` cho **body nhỏ và giới hạn**, kiểm tra `Content-Type`, parse JSON theo contract rồi xử lý `type`/`status`/`code`.

Tuy nhiên `status` trong Problem Details là **advisory**, không được thay HTTP status thực. Không log nguyên body nếu nó chứa dữ liệu nhạy cảm. Với streaming body handlers, cần **đóng/tiêu thụ hoặc hủy stream** trong mọi nhánh lỗi.

## 14. JavaScript fetch: retry GET có phối hợp refresh

Đoạn JavaScript dưới đây tập trung vào **hai trách nhiệm tách biệt**: phối hợp một lần gọi cấp token mới và **chỉ replay GET** đúng một lần nếu token đã thay. Client thực phải cung cấp hàm refresh đúng OAuth flow hoặc BFF contract và giữ token an toàn.

### 14.1. Single-flight trong một JavaScript execution context

```javascript
function createRefreshCoordinator(refreshAccessToken) {
  let inFlight = null;

  return async function refreshOnce() {
    if (inFlight === null) {
      inFlight = Promise.resolve()
        .then(() => refreshAccessToken())
        .finally(() => {
          inFlight = null;
        });
    }
    return inFlight;
  };
}
```

Nếu 20 requests đồng thời gọi `refreshOnce()` trong cùng execution context, chúng có thể cùng nhận **một Promise** thay vì gọi token endpoint 20 lần. Nhưng:

- Đây **không phải** distributed lock giữa nhiều browser tabs, workers hoặc backend replicas.
- Cần key theo **principal/client/token family** khi ứng dụng quản lý nhiều sessions.
- `refreshAccessToken()` phải tuân thủ rotation/expiry và bảo vệ credential.
- Khi refresh lỗi, application phải kết thúc/đăng nhập lại theo contract; không retry vòng vô hạn.

### 14.2. Gửi GET hai lần tối đa

```javascript
async function getOrderWithOneAuthRetry({
  orderId,
  readCurrentAccessToken,
  refreshOnce
}) {
  const url = "/v1/orders/" + encodeURIComponent(orderId);

  const send = (accessToken) => fetch(url, {
    method: "GET",
    headers: {
      "Authorization": "Bearer " + accessToken,
      "Accept": "application/json, application/problem+json"
    },
    redirect: "error"
  });

  const tokenUsed = await readCurrentAccessToken();
  let response = await send(tokenUsed); // Attempt 1

  if (response.status === 401) {
    // Giải phóng body trước khi bỏ response của attempt 1.
    if (response.body) await response.body.cancel();

    // Nếu request khác đã refresh thì dùng token mới đó.
    const current = await readCurrentAccessToken();
    const newToken = current !== tokenUsed
      ? current
      : await refreshOnce();

    if (!newToken || newToken === tokenUsed) {
      throw new Error("Không lấy được access token mới hợp lệ");
    }
    response = await send(newToken);  // Attempt 2: chỉ GET
  }

  if (response.status === 401) {
    throw new Error("Authentication vẫn thất bại; dừng retry");
  }
  if (response.status === 403) {
    throw new Error("Không đủ quyền trên order này");
  }
  if (response.status === 404) {
    throw new Error("Không tìm thấy hoặc không được thấy order");
  }
  if (response.status === 204) return null;
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const contentType = (response.headers.get("content-type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();
  if (contentType !== "application/json") {
    throw new Error("Body không phải JSON theo contract");
  }
  return await response.json();
}
```

Ví dụ này chỉ phù hợp nếu **GET endpoint dùng Bearer token và cho phép reactive refresh khi nhận 401 theo contract**. Nếu response 401 là do sai audience/issuer, token refresh liên tục vô ích; đoạn code chỉ thử một lần, nhưng production cần thêm phân loại challenge, cancellation, timeout và telemetry.

**Với fetch, HTTP 401/403 thường tạo một `Response` chứ không khiến Promise tự reject.** DNS/TLS/network/CORS/redirect bị chặn có thể khiến fetch reject mà script **không đọc được HTTP status**. Đừng nhầm lỗi fetch với một 401 đã xác nhận.

### 14.3. Không dùng hàm này cho POST thanh toán

Hàm trên chủ động dùng `method: "GET"`. Không thay thành `POST` với body payment rồi giữ cùng nhánh retry trừ khi API hỗ trợ **idempotency/replay semantics rõ ràng**, và client có thể dựng lại body cũng như xác định request cũ đã xảy ra hay chưa.

Nếu muốn retry POST, thiết kế **logical operation key**, lưu idempotency key ổn định và tích hợp tra trạng thái/reconciliation theo contract. **Token refresh và operation deduplication là hai cơ chế tách biệt.**

### 14.4. Browser CORS và WWW-Authenticate

Nếu frontend gọi cross-origin API, JavaScript có thể không đọc được `WWW-Authenticate` trừ khi response có CORS policy và:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin

```

Không viết logic refresh chỉ dựa vào một header browser **không được expose**. CORS preflight là cơ chế browser kiểm tra chính sách cross-origin, **không xác thực user** và không cấp quyền trên order.

## 15. Cache, gateway, redirect, browser và giới hạn của response

Một credential còn hạn hay hết hạn có thể không phải nguyên nhân duy nhất gây lỗi. **HTTP intermediaries** có thể sinh/cached response, điều hướng request hoặc thay representation mà client nhận được.

### 15.1. Gateway có thể tạo 401 trước khi ứng dụng nhìn thấy request

```text
Client
   |
   v
CDN / WAF / API Gateway
   |--- 401 invalid_token do token verification ở gateway
   |--- 403 do WAF/IP/network/security policy
   |--- 429 do quota/rate limiting
   |--- 503/504 do upstream unavailable/timeout
   v
Orders API / Resource Server
   |--- 401 khi credential chưa được chấp nhận
   |--- 403/404 khi không được quyền object
   v
Database / Policy Engine
```

**Cùng một status có thể do các tầng khác nhau tạo.** Nếu client nhận 401 nhưng controller Java không có access log, request có thể đã bị gateway chặn từ trước. Điều tra bằng request ID/trace và log từng chặng, không mặc định “JWT trong origin hết hạn”.

Gateway xác minh Bearer token cần:

- Chọn đúng issuer/audience/token purpose.
- Loại bỏ hoặc ghi đè trusted identity headers do Internet client tự gửi.
- Chuyển principal/claims qua trust boundary đã bảo vệ.
- Không coi việc token đã qua gateway là đủ để bỏ object-level authorization ở origin.
- Không lưu bearer token nguyên văn trong logs.

### 15.2. Cache một phản hồi riêng tư có thể gây lỗi khó hiểu

Một response liên quan credential người dùng nên có cache policy phù hợp:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
```

`no-store` là ví dụ bảo vệ response không muốn lưu; không phải mọi `401` theo HTTP bắt buộc có directive này. Nhưng nếu một proxy được cấu hình **cache lỗi theo URL** mà không xét authentication/cache key, client có thể tiếp tục thấy **401 cũ** dù đã gửi token mới.

Đối với request có `Authorization`, **RFC 9111** định nghĩa các hạn chế về shared cache và những điều kiện có thể cho phép tái sử dụng. Không mặc định “có Authorization là CDN luôn an toàn” hoặc “đưa `Vary: Authorization` là đã đủ”.

Đối với session cookie/custom API key headers, không tự tin chúng kích hoạt y hệt các quy tắc dành cho `Authorization`. Thiết kế cache controls, key/isolation và invalidation rõ ràng.

### 15.3. Expiry và 304 Not Modified

Client có cache của một order và gửi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
If-None-Match: "order-812-v4"

```

Một `304 Not Modified` **không có response content** và không phải token cấp quyền. Nếu access token hết hạn/bị thu hồi hoặc principal mất quyền, **không dùng ETag khớp để bỏ qua authentication/authorization** rồi phục vụ body riêng tư đã cache sai người.

Credential expiry, response freshness và resource validator **là ba điều kiện khác nhau**.

### 15.4. Redirect có thể làm mất hoặc lộ credential

Giả sử client gửi GET với access token:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

Đích `other.example.test` là **origin khác**. Không chuyển bearer token/API key tới host mới chỉ vì có `Location`. Một số HTTP clients tự loại bỏ Authorization khi redirect khác origin, nhưng ứng dụng nhạy cảm nên kiểm tra chính sách/library.

Đối với `POST`:

- `301`/`302` có thể liên quan thay đổi method ở một số clients theo ngữ nghĩa lịch sử.
- `303` hướng client tới retrieval request, thường GET.
- `307`/`308` bảo toàn method/body theo semantics của chúng.

Không tự phát lại **refresh token request** hoặc payment POST sau redirect chưa được tin. Với SDK, **tắt auto-redirect** để quan sát từng hop và đánh giá origin/scheme/method/body là một lựa chọn an toàn.

### 15.5. Redirect tới login page khác 401

Một ứng dụng cookie-based có thể dùng:

```http
HTTP/1.1 302 Found
Location: /login
Content-Length: 0

```

cho navigation chưa đăng nhập. Nếu SDK tự follow, cuối cùng nó có thể nhận **200 HTML login page**. Điều này không có nghĩa business API trả JSON thành công. Client phải quan sát **redirect chain và Content-Type**, không cứ 200 là parse JSON.

Nếu request POST đã gửi trước login redirect, **không tự gửi lại payload cũ sau khi user đăng nhập** trừ khi có thiết kế replay/idempotency phù hợp. Việc user đăng nhập lại không chứng minh POST trước chưa chạy.

### 15.6. Content negotiation không đổi authentication

Client gửi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <EXPIRED_TOKEN>
Accept: application/json
Accept-Language: vi

```

Server vẫn có thể trả `401`, không phải `200`, dù `Accept` yêu cầu JSON. Body lỗi có thể là:

- `application/problem+json` theo RFC 9457.
- JSON riêng của API.
- HTML do gateway/WAF tạo.
- Không có body.

`Accept`/`Accept-Language` chỉ ảnh hưởng representation theo contract, **không gia hạn token hay nâng quyền**. Client cần đọc **status + Content-Type thực nhận** trước khi parse, không dựa vào chuỗi chữ “expired” trong body như một protocol field bất biến.

### 15.7. Browser CORS/preflight và token hết hạn

Nếu browser muốn gửi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <TOKEN>

```

thường có CORS preflight:

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

Preflight **không phải GET đã xác thực**. Một gateway yêu cầu Bearer cho mọi OPTIONS có thể chặn preflight, khiến JavaScript chỉ thấy lỗi CORS **trước khi GET thực được gửi**.

Một response preflight phù hợp có thể:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin

```

Ngay cả khi preflight thành công, GET thực vẫn cần token hợp lệ và quyền trên order. **CORS không phải authorization**, vì cURL và server-side clients không bị chính sách CORS của browser chi phối.

### 15.8. Fetch có thể không đọc được 401 dù gateway đã trả

Nếu gateway gửi 401 nhưng **thiếu Access-Control-Allow-Origin** cho origin được phép, browser có thể không expose status/body cho JS. Frontend có thể thấy `TypeError: Failed to fetch` thay vì `response.status === 401`.

Đừng tự refresh token khi gặp mọi CORS/network error. Kiểm tra CORS headers **cả trên response lỗi**, gateway logs và request ID.

### 15.9. Session cookie và CSRF khi gửi lại request

Cookie session có thể được browser tự gửi theo domain/path/SameSite/credentials mode. Với request ghi dựa trên cookie, cần CSRF controls như token và Origin checks theo thiết kế.

`HttpOnly` ngăn script đọc cookie trực tiếp qua `document.cookie` nhưng **không ngăn browser gửi cookie tự động**. `SameSite` hỗ trợ hạn chế một số cross-site requests nhưng không thay thế mọi kiểm soát CSRF.

Nếu session hết hạn, user đăng nhập lại rồi client tự phát lại POST trước đó, cần bảo đảm không tạo side effect ngoài ý muốn. Bảo mật session và idempotency đều phải đúng.

### 15.10. HTTP/1.1, HTTP/2 và HTTP/3 không đổi retry semantics

| Đặc điểm | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Bearer credential | `Authorization: Bearer ...` | `authorization: Bearer ...` trong header block | Cùng ngữ nghĩa trên QUIC |
| 401/403 status | Status line, ví dụ `HTTP/1.1 401 Unauthorized` | `:status: 401` / `:status: 403` | `:status: 401` / `:status: 403` |
| Body framing | Content-Length/chunked/close theo trường hợp | DATA frames/stream completion | QUIC stream completion |
| Retry sau timeout | Phụ thuộc method/idempotency/đã gửi | **Vẫn** cần xét operation, stream reset | **Vẫn** cần xét operation và replay risk |
| Một request có thể bị xử lý dù client mất response? | Có | Có | Có |

HTTP/2/3 không dùng HTTP/1.1 reason phrase trên wire. Việc HTTP/3 dựa trên QUIC không biến một POST chưa có response thành thao tác an toàn để tự phát lại.

### 15.11. Early data và nguy cơ replay

TLS early data (0-RTT) có thể bị replay trong các điều kiện nhất định; status **`425 Too Early`** cho phép server cho biết nó không muốn xử lý request có nguy cơ được phát trong early data.

Với request có side effect, client và server phải tuân thủ chính sách 0-RTT/early-data theo protocol. Không giải quyết 425 bằng cách **gửi lặp y hệt POST qua mọi connection**; retry, nếu phù hợp, phải tránh early data/replay rủi ro và tuân thủ idempotency contract.

## 16. Bảo mật credential và dấu vết retry

### 16.1. Điều tuyệt đối không log

Tránh ghi nguyên:

```http
Authorization: Bearer <ACCESS_TOKEN>
Cookie: __Host-session=<SESSION_ID>
X-API-Key: <API_KEY>
Proxy-Authorization: Basic <PROXY_CREDENTIAL>
```

hoặc body `POST /token` chứa refresh token/client secret. Access token và refresh token là **bearer credentials có thể bị tái sử dụng** khi còn hiệu lực; retry loops có thể làm secret xuất hiện lặp đi lặp lại trong logs/traces.

Các trường audit hữu ích nhưng ít nhạy cảm hơn:

```text
requestId=...
logicalOperationId=...
attempt=2
maxAttempts=3
retryReason=HTTP_401
refreshAttemptCount=1
status=401
issuerId=trusted-issuer
resourceRoute=/v1/orders/{id}
principalId=internal-safe-id (theo policy)
durationMs=...
```

Không log nguyên Authorization, Cookie, API key, refresh token, OAuth code, code_verifier, password hoặc ID token. Nếu log có principal/tenant, kiểm soát quyền truy cập và retention.

### 16.2. Giữ token đúng origin/audience

Một token của Orders API không được gửi sang:

- Payment API có audience khác.
- Host xuất hiện trong redirect chưa được xác minh.
- Forward proxy chỉ đang đòi `Proxy-Authorization`.
- Endpoint thu thập logs/analytics.

Không tắt TLS certificate/hostname verification để “khắc phục” lỗi 401. Lỗi TLS phải được chẩn đoán ở tầng kết nối, không phải bằng cách hạ bảo mật.

### 16.3. Retry amplification là một rủi ro bảo mật và ổn định

Một attacker có thể cố gây 401/429/503 liên tục khiến client tự gửi lại nhiều lần, tiêu thụ tài nguyên và làm lộ thêm request metadata. Giới hạn attempts, overall deadlines, retry budget, concurrency cap và backoff sẽ giảm nguy cơ.

Với credential refresh, cần rate-limit/monitoring phù hợp ở authorization server, xử lý token rotation và ngăn replay. Không để người dùng chưa xác thực làm hệ thống phát refresh requests vô hạn.

### 16.4. Không biến 401 thành “đăng nhập bằng tài khoản mạnh hơn”

Nếu service nhận 403 hoặc 401, một fallback kiểu:

```text
try user token
if forbidden: retry with global admin token
```

là **bypass authorization nguy hiểm** trừ khi có một delegation/impersonation policy chính thức, audit đầy đủ và quyền được giới hạn. Đừng dùng token admin để che lỗi thiếu quyền người dùng.

### 16.5. Không tự lưu refresh token trong browser một cách tùy tiện

Web app phải chọn mô hình lưu credential theo threat model: BFF/session cookies, browser flow phù hợp, token in-memory hoặc phương án khác có kiểm soát. **LocalStorage không bảo vệ secret khỏi script cùng origin bị XSS**. HttpOnly cookie giảm khả năng JS đọc cookie, nhưng cookie session cần CSRF/session protections.

Không có một lựa chọn lưu token an toàn cho mọi sản phẩm; điều quan trọng là hạn chế bên có thể đọc token, hạn chế thời gian sống và có cơ chế revoke.

## 17. Thực hành cURL: quan sát lỗi, không vô tình replay thao tác ghi

Các URL `example.test` chỉ là **placeholder**. Thử với API sandbox/tài khoản được cấp phép, tuyệt đối không dùng payment POST trên dữ liệu production để “test retry”.

### 17.1. Quan sát 401 không có token

```bash
curl --http1.1 -i \
  https://api.example.test/v1/orders/812
```

Kỳ vọng phụ thuộc contract: protected resource có thể trả `401` và `WWW-Authenticate: Bearer realm="orders"`. Đây là request **GET**, không có credential; không phải token đã hết hạn.

### 17.2. Gửi token thử nghiệm

```bash
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  https://api.example.test/v1/orders/812
```

Đọc status và challenge:

- `200`: GET thành công ở cấp HTTP theo contract.
- `401 invalid_token`: token không được chấp nhận; hết hạn chỉ là **một khả năng**.
- `403 insufficient_scope`: token có thể hợp lệ nhưng thiếu quyền.
- `404`: không có hoặc bị che giấu object.
- `429`: quota/rate limit.
- Lỗi cURL/TLS/DNS: có thể không có response status.

### 17.3. Xem status mà không in nội dung dữ liệu cá nhân

```bash
curl --http1.1 -sS \
  -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812
```

`-o /dev/null` bỏ nội dung sau khi nhận; **không giống method HEAD**. Với lỗi kết nối, cURL có thể in `HTTP=000` theo cơ chế write-out, nhưng `000` **không phải HTTP status code do server gửi**. Hãy xem exit code/lỗi kết nối của cURL.

### 17.4. HEAD không có response body

```bash
curl --http1.1 -I \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812
```

`-I` gửi **HEAD**. Server có thể trả `401`/`403` tùy quyền, nhưng **không có response content** vì method là HEAD. Không retry chỉ vì không thấy JSON body.

### 17.5. Có thể thử retry GET theo hạn mức của curl

Ví dụ minh họa chỉ áp dụng cho **GET**:

```bash
curl --http1.1 -sS -i \
  --retry 2 \
  --retry-delay 2 \
  --retry-max-time 15 \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812
```

**Cảnh báo:** các tùy chọn `--retry` của cURL có chính sách riêng cho **những lỗi tạm thời được hỗ trợ** (phụ thuộc phiên bản cURL), **không có nghĩa tự lấy OAuth token mới sau mọi HTTP 401**. Một số tùy chọn ảnh hưởng thời gian chờ/retry, nhưng **không thay thế** retry budget ở cấp business operation.

Không đem lệnh này áp dụng máy móc cho **POST payment**. Kiểm tra bản cURL và API contract trước khi bật auto retry; client phải biết operation có được bảo vệ bằng idempotency key hay không.

### 17.6. Idempotency key cho POST chỉ khi API hỗ trợ

```bash
# Chạy một lần trong sandbox có hỗ trợ Idempotency-Key.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: "sandbox-payment-uuid-example"' \
  --data '{"orderId":812,"amount":250000,"currency":"VND"}' \
  https://api.example.test/v1/payments
```

Đây là **minh họa cấu trúc HTTP**, không phải đề nghị dùng một key hard-coded cố định cho các payments thật. Với operation mới, cần sinh key duy nhất và khó đoán theo policy; **khi retry cùng logical operation phải giữ key và payload nhất quán**.

Không tự bật `--retry-all-errors` cho request này; mỗi retry phải được xét theo contract của API và khả năng outcome trước đã xảy ra.

### 17.7. Quan sát redirect mà không tự chuyển token

```bash
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/legacy-orders/812
```

Nếu nhận `301`/`302`/`307`/`308` với `Location`, kiểm tra **host/scheme/port** trước khi follow. Đừng thêm `-L` chỉ vì muốn lấy 200 rồi vô tình phát request tới một origin ngoài phạm vi.

### 17.8. Không chia sẻ trace/log thô có credential

`curl -v` và trace có thể chứa `Authorization`, `Cookie`, token hoặc query string. Chỉ sử dụng khi thật sự cần, **redact secrets** trước khi chia sẻ, và không dùng `-k`/`--insecure` để tắt TLS certificate verification.

Biến môi trường `$ACCESS_TOKEN`/`/dev/null` là cú pháp shell Unix; trên PowerShell cần dùng `$env:ACCESS_TOKEN` và đường dẫn thiết bị rỗng tương ứng. Các biến môi trường và command arguments vẫn có thể bị lộ qua process diagnostics tùy hệ thống; sử dụng cơ chế secret management phù hợp cho production.

## 18. Kiểm thử retry và expiry theo ma trận

Không chỉ test “token hết hạn thì lấy token mới”. Cần kiểm tra **số lần, timing, concurrent requests, status, side effects, cancellation, cache và transport uncertainty**.

| Ca kiểm thử | Expected behavior |
|---|---|
| Không có token trên protected GET | 401 + challenge theo HTTP auth contract |
| Token expired nhận 401 invalid_token | Có thể refresh theo flow, **tối đa số lần đã định** |
| Access token sai audience | Dừng/điều tra config; không refresh vô hạn |
| Refresh token đã bị revoke | Token endpoint có thể `invalid_grant`; không tiếp tục refresh loop |
| Token hợp lệ thiếu scope | 403; không refresh chỉ để tăng quyền |
| Token hợp lệ nhưng khác tenant | 403/404; không truy cập object |
| Token còn hạn nhưng user bị disable | Không tự tin vào `exp`; policy phải ngăn truy cập |
| Session cookie còn trong browser, server session expired | Reauthentication theo contract, không replay POST tùy tiện |
| API key bị rotate | Key cũ ngừng được chấp nhận theo rollout policy |
| GET gặp 429 Retry-After hợp lệ | Chờ đúng giới hạn, tôn trọng deadline, không đổi identity |
| GET gặp 503 rồi thành công | Backoff/jitter có số attempts hữu hạn |
| Retry-After HTTP-date | Parse thời điểm đúng, không tách dấu phẩy sai |
| Retry-After quá lớn so với deadline | Bỏ retry; không giữ operation vô hạn |
| 100 GET cùng token nhận 401 | Single-flight refresh, giới hạn request lại |
| Refresh token rotation với nhiều workers | Không dùng lại refresh token cũ song song |
| Logout xảy ra khi refresh đang chạy | Refresh muộn không hồi sinh phiên đã logout |
| GET response bị cắt giữa body | Xử lý incomplete representation; retry nếu an toàn |
| POST payment timeout sau gửi | Không tự tạo payment thứ hai; dùng idempotency/reconciliation |
| Retry POST với cùng idempotency key/payload | Không có duplicate side effect theo contract |
| Retry POST cùng key nhưng body khác | Bị từ chối/được xử lý rõ theo contract, không trộn operation |
| Hai POST đồng thời cùng idempotency key | Server atomic dedup, không hai payments |
| 504 sau POST đã commit | Client không đánh dấu “chưa thanh toán” chỉ vì 504 |
| 401 do gateway, origin không thấy request | Có request ID/trace phân tầng, không đoán origin bug |
| 403 do WAF, token hợp lệ | Không tự refresh token; điều tra policy phù hợp |
| Redirect cross-origin sau Authorization | Không forward token/key ra origin mới |
| Browser preflight 401/CORS | GET thực có thể chưa được gửi; không tự refresh user token |
| Shared cache trả 401 cũ sau token mới | Phát hiện cache key/policy sai |
| Conditional GET ETag khớp, token hết hạn | Không dùng 304 để bypass authentication |
| TLS certificate lỗi trước headers | Không có HTTP status; không tắt TLS verification |
| HEAD nhận 401 không body | Client không parse body không tồn tại |
| Client bị cancel trong backoff | Dừng chờ, không gửi attempt mới |
| Deadline tổng đã hết | Dừng, không cho các retry tầng dưới tiếp tục vô hạn |

### 18.1. Test giới hạn số lần refresh

Ví dụ:

```text
Attempt 1 -> HTTP 401 invalid_token
Refresh access token -> SUCCESS
Attempt 2 -> HTTP 401 invalid_token
Expected:
  no Attempt 3
  no Refresh 2
  surface authentication failure
```

Một retry policy có thể còn các tình huống khác, nhưng trường hợp này cần test để chống **infinite loop** khi issuer/audience cấu hình sai.

### 18.2. Test budget khi status xen kẽ

```text
Configured:
  maxAttempts=3
  maxAuthRefresh=1

Attempt 1 -> 401
Refresh -> token new
Attempt 2 -> 503 Retry-After: 2
Wait if deadline allows
Attempt 3 -> 503
Expected:
  stop (maxAttempts reached)
```

Client không được reset `maxAttempts` sau mỗi token refresh hoặc sau response 503.

### 18.3. Test mất kết nối trước khi nhận response

Một test có thể điều khiển test server:

```text
Client -> POST create payment + Idempotency-Key K
Server -> commit payment K
Test network -> drop response before client receives HTTP status
Client -> retry POST with same K (if API contract allows)
Expected -> 1 business payment, known result after reconciliation
```

Test thành công không chỉ kiểm tra status lần retry. Cần xác minh **database/event/outbox/downstream không có duplicate side effects**.

### 18.4. Test lỗi nhiều chặng

Khi gateway tự retry upstream:

```text
Logical request from SDK: 1
SDK attempts: 2
Gateway upstream attempts per SDK attempt: 3
Total origin attempts could reach: 6
```

Cần kiểm tra **tầng nào có quyền retry**, tổng deadline/traces và bảo vệ idempotency; nếu gateway thử lại POST không có policy, một SDK chỉ gửi một request vẫn có thể gây duplicate operations.

### 18.5. Test body/replayability của client

Với HTTP client nhận body từ file/input stream:

- Lần thử thứ nhất đã tiêu thụ stream chưa?
- Có thể mở stream mới và phát lại chính xác cùng body không?
- Content-Length/Transfer-Encoding có phù hợp với attempt mới không?
- Request có chữ ký/HMAC timestamp/nonce cần sinh lại theo protocol không?
- Nếu dùng idempotency key, operation fingerprint có còn nhất quán không?

Đừng nhầm “method có thể retry” với “body publisher được phép và có khả năng phát lại”.

## 19. Bài tập tình huống

### A — GET hết hạn access token

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <EXPIRED_TOKEN>

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0

```

**Hỏi:** Có thể xin access token mới rồi retry GET không? Có nên lặp vô hạn nếu GET mới vẫn 401?

### B — Hết hạn hay sai audience?

```text
JWT có exp ở tương lai và chữ ký hợp lệ.
aud = payments-api.
Client dùng token gọi orders-api và nhận 401 invalid_token.
```

**Hỏi:** Đây có nhất thiết là lỗi hết hạn? Refresh nhiều lần với audience cũ có giúp không?

### C — Bearer scope không đủ

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

**Hỏi:** Client nên xử lý như `401 expired token` hay thiếu quyền?

### D — Cookie còn nhưng server session đã hết hạn

```http
GET /v1/account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<SESSION_ID_STALE>

```

**Hỏi:** Việc browser vẫn gửi cookie có chứng minh user đang còn session không?

### E — Xóa cookie nhưng server không revoke

```text
Browser logout và xóa cookie.
Session ID bị copy trước logout vẫn hợp lệ tại session store.
```

**Hỏi:** Logout đã hoàn chỉnh về mặt bảo mật chưa?

### F — API key hết hạn

```text
Service dùng X-API-Key cho Reports API.
Key hết hạn theo registry.
Service gọi POST /token với giá trị key như refresh token.
```

**Hỏi:** Vì sao cách làm này không đúng mặc định?

### G — Refresh token rotation

```text
100 requests cùng access token T nhận 401.
Mỗi request gọi refresh endpoint bằng cùng refresh token R.
AS rotate R sau request đầu tiên.
```

**Hỏi:** Rủi ro là gì? Pattern nào giúp điều phối?

### H — Single-flight và request payment

```text
Token manager refresh thành công token T2.
Một GET và một POST payment trước đó đều bị lỗi mạng.
Hệ thống tự phát lại cả hai.
```

**Hỏi:** Token T2 có làm POST payment an toàn để retry không?

### I — HTTP 429 với Retry-After

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 45
Content-Length: 0

```

**Hỏi:** Có nên đổi token để tăng số lượt gọi ngay không? Client có bắt buộc giữ request chờ 45 giây dù user đã cancel không?

### J — HTTP-date Retry-After

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Sun, 29 Nov 2026 10:01:00 GMT
Content-Length: 0

```

**Hỏi:** Vì sao `split(",")` không phải cách parser thích hợp? Nếu deadline chỉ còn 5 giây nhưng ngày retry ở tương lai xa thì sao?

### K — Retry qua ba tầng

```text
SDK retry tối đa 3 attempts.
Gateway retry tối đa 3 attempts per inbound request.
Downstream HTTP client retry tối đa 3 attempts.
```

**Hỏi:** Worst-case downstream call count có thể đạt bao nhiêu? Nên xử lý thế nào?

### L — PUT lặp hai lần, ETag đã đổi

```text
PUT /prefs với If-Match: "v7" thành công.
Client mất response và phát lại cùng request.
Server trả 412 vì version đã là "v8".
```

**Hỏi:** Vì sao 412 lần hai không chứng minh lần đầu thất bại? PUT idempotent có nghĩa response luôn giống nhau không?

### M — DELETE lần thứ hai trả 404

```text
DELETE /items/42 -> 204
DELETE /items/42 -> 404
```

**Hỏi:** Điều này có nhất thiết mâu thuẫn với idempotency của DELETE không?

### N — POST thanh toán mất response

```text
Client POST /payments với token hợp lệ.
Origin đã commit payment.
Gateway timeout và trả 504.
Client lấy access token mới rồi POST lại.
```

**Hỏi:** Rủi ro gì xảy ra? Cần cơ chế nào để retry an toàn?

### O — Đổi Idempotency-Key ở mỗi lần retry

```text
POST payment attempt 1: Idempotency-Key K1.
POST payment attempt 2: Idempotency-Key K2.
Payload giống nhau.
```

**Hỏi:** K2 có giúp server nhận diện đây là một logical operation cũ không?

### P — Cùng key, body khác

```text
Attempt 1: key K, amount=250000.
Attempt 2: key K, amount=500000.
```

**Hỏi:** Server nên im lặng tạo payment lần hai hay phát hiện key reuse với payload không nhất quán?

### Q — Refresh token gửi đến Orders API

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <REFRESH_TOKEN>

```

**Hỏi:** Vì sao resource server không được dùng token này như access token?

### R — Token endpoint trả invalid_grant

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"invalid_grant"}
```

**Hỏi:** Có nên tự refresh lần nữa bằng cùng refresh token mãi không? Đây có phải HTTP 403 của Orders API không?

### S — Logout khi refresh chưa xong

```text
User logout và hủy session.
Refresh operation khởi động trước đó trả về access token T3.
Token manager lưu T3 trở lại session của user.
```

**Hỏi:** Lỗi thiết kế là gì? Cơ chế version/generation có thể giúp gì?

### T — Gateway trả 401, origin không thấy request

```text
SDK nhận 401 invalid_token.
Orders API controller không có log request.
Gateway chịu trách nhiệm JWT verification.
```

**Hỏi:** Nên điều tra ở đâu? Có thể giả định Orders API đã đánh giá scope/tenant không?

### U — Cached 401 sau khi đã có token mới

```text
GET /orders/812 với token cũ -> 401.
SDK refresh và gửi token mới.
CDN trả lại bản 401 đã lưu theo URL.
```

**Hỏi:** Refresh thêm nhiều lần có phải giải pháp đúng không?

### V — ETag khớp nhưng token đã bị revoke

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <REVOKED_TOKEN>
If-None-Match: "order-812-v4"

```

**Hỏi:** Có được trả 304 và dùng cache body chỉ vì ETag khớp không?

### W — Browser CORS preflight thất bại

```text
Frontend gọi cross-origin API với Authorization header.
Gateway trả 401 trên OPTIONS preflight vì không có access token.
Browser không gửi GET thực và báo CORS error.
```

**Hỏi:** Có nên refresh token của GET ngay không? Cần điều tra gì?

### X — 401 và body HTML

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="portal"
Content-Type: text/html

<html><body>Login required</body></html>
```

**Hỏi:** SDK Bearer của Orders API có nên parse HTML như Problem Details, rồi gọi OAuth refresh token không?

### Y — Fetch bị TLS failure

```text
fetch() reject với TypeError: Failed to fetch.
Không có Response để đọc status.
Browser báo certificate verification failure.
```

**Hỏi:** Có thể gọi đây là HTTP 401 do access token hết hạn không? Có nên tắt TLS verification?

### Z — GET endpoint thực hiện side effect

```text
GET /v1/payments/charge-now tạo một payment mới.
HTTP client thấy method GET nên auto retry.
```

**Hỏi:** Lỗi nằm ở HTTP client hay API semantics? Vì sao GET không nên có side effect được client yêu cầu?

### AA — 425 Too Early và POST

```http
HTTP/1.1 425 Too Early
Content-Length: 0

```

**Hỏi:** Vì sao status này liên quan nguy cơ replay? Có nên ép gửi lại POST trong early data?

### AB — HEAD bị 401 nhưng không có body

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

**Hỏi:** Client có nên coi response là lỗi “JSON thiếu body” rồi retry không?

### AC — Deadline đã hết

```text
GET attempt 1 -> 429 Retry-After: 120.
Overall deadline của logical request còn 10 giây.
```

**Hỏi:** Nên giữ request trong 120 giây hay dừng? Có thể ghi nhận gì để caller biết lý do?

### AD — 200 rồi body bị cắt

```text
GET /orders/812 trả HTTP 200 và Content-Length: 30000.
Client mới nhận 5000 bytes thì connection reset.
```

**Hỏi:** Response đã hoàn chỉnh chưa? Có được coi JSON một phần là dữ liệu hợp lệ không? Khi nào có thể retry?

### Đáp án và diễn giải

1. **A:** Có thể refresh theo flow được cấp phép và retry **GET** có giới hạn khi API contract cho phép. Nếu request mới vẫn 401, **dừng**, không refresh loop.
2. **B:** Không nhất thiết hết hạn; **audience sai**. Phải dùng token được cấp cho orders-api, không refresh vô hạn một token vẫn sai `aud`.
3. **C:** Đây là **authorization failure 403 insufficient_scope**, không phải `401 invalid_token`. Muốn quyền cao hơn phải qua flow cấp quyền chính thức.
4. **D:** Không. Cookie còn ở browser không chứng minh server session còn hợp lệ; server phải kiểm tra idle/absolute expiry và revocation.
5. **E:** Chưa. Cần invalidate session ở server; xóa cookie client không làm session ID bị sao chép trở nên vô hiệu.
6. **F:** API key không mặc định có OAuth refresh token/grant. Phải rotation/provision key theo contract/key registry.
7. **G:** Có thể gây **refresh storm, rotation race, reuse detection** và mất phiên. Dùng **single-flight/atomic token state** theo principal/token family.
8. **H:** Không. Token mới chỉ phục vụ authentication; POST payment vẫn cần **idempotency/reconciliation** nếu outcome trước không rõ.
9. **I:** 429 là rate limit; không đổi token để lách quota. `Retry-After: 45` là chỉ dẫn chờ, nhưng client có thể **dừng** nếu user cancel/deadline hết.
10. **J:** HTTP-date chứa dấu phẩy nên parser phải hiểu đúng định dạng. Nếu deadline không đủ, **không retry**.
11. **K:** Có thể tới **27 attempts** xuống downstream (3×3×3). Cần một retry owner/budget xuyên các tầng và idempotency khi có side effect.
12. **L:** `412` có thể vì ETag đã thay đổi sau lần PUT đầu. Idempotency không bảo đảm status/body của các attempts giống nhau.
13. **M:** Không nhất thiết. State cuối cùng “đã xóa” là idempotent; response lần sau có thể 404.
14. **N:** Payment có thể bị tạo **hai lần**. Cần stable idempotency key, atomic dedup và/hoặc tra trạng thái trước khi retry.
15. **O:** Không. K2 có thể được server hiểu là **operation mới**; retry cùng logical operation cần giữ K1 theo contract.
16. **P:** Phải phát hiện **key reuse với request khác** và xử lý theo contract; không silently tạo hai payments dựa trên cùng key.
17. **Q:** Refresh token được dùng tại authorization server/token endpoint; resource server phải kiểm tra token purpose/audience và từ chối token sai.
18. **R:** `invalid_grant` từ token endpoint có thể nói refresh token không hợp lệ/hết hạn/thu hồi. Dừng refresh loop và xử lý reauthentication theo contract; không phải API 403.
19. **S:** Refresh muộn không được **hồi sinh session đã logout**. Dùng session/token generation và chỉ commit refresh result nếu trạng thái phiên vẫn hợp lệ.
20. **T:** Kiểm tra gateway JWT validation logs/request ID; origin có thể **chưa từng nhận request**, không thể suy nó đã kiểm tra object.
21. **U:** Điều tra **cache key, Cache-Control, Authorization forwarding, freshness và gateway error cache**; refresh liên tục không sửa cache sai policy.
22. **V:** Không. ETag không thay authentication/authorization; token bị thu hồi không được bypass bằng 304.
23. **W:** GET thực có thể chưa gửi. Kiểm tra **CORS/preflight gateway policy**, không gán CORS failure thành credential expiry.
24. **X:** Không. Đây là Basic challenge và HTML body; client phải dựa vào status/challenge/Content-Type và contract của endpoint, không mặc định OAuth refresh.
25. **Y:** Chưa có HTTP Response nên không thể nói là 401. Không tắt TLS verification; sửa certificate/hostname/trust chain.
26. **Z:** API đang vi phạm safe semantics của GET nếu client gọi GET để tạo payment. Cần thiết kế POST có idempotency và chính sách retry rõ.
27. **AA:** `425` liên quan early-data replay risk. Không phát lại POST qua early data thiếu bảo vệ; tuân thủ protocol và idempotency contract.
28. **AB:** HEAD không có response content, kể cả khi status 401. Đọc `WWW-Authenticate`, không đòi JSON body để “hoàn tất” response.
29. **AC:** Dừng vì `Retry-After` vượt deadline, báo caller giới hạn đã hết và status/retry hint phù hợp, không giữ operation vô hạn.
30. **AD:** Body chưa hoàn chỉnh, không parse JSON một phần như representation tin cậy. Với GET đúng semantics có thể retry có giới hạn hoặc revalidate, theo cache/deadline policy.

## 20. Checklist thiết kế credential expiry và HTTP retry

### Nhận diện credential và nguyên nhân lỗi

1. **Biết loại credential:** Bearer access token, refresh token, API key hay session cookie.
2. **Không suy mọi 401 là token hết hạn:** kiểm tra credential đã gửi, issuer, audience, purpose, revocation và challenge.
3. **Phân biệt 401/403/404:** authentication failure khác authorization denial; 404 có thể che giấu object.
4. **Không refresh để lách permission:** `403 insufficient_scope` đòi quyền hợp lệ, không phải retry cùng token.
5. **Tách token endpoint khỏi resource API:** `invalid_grant` khác `invalid_token` hoặc `insufficient_scope`.
6. **Dùng đúng thời gian:** `exp` NumericDate, `nbf`, `iat` và `expires_in` tính theo định nghĩa tương ứng.
7. **Leeway/clock skew có giới hạn:** không mở rộng hiệu lực token tùy tiện.
8. **Theo dõi revocation và quyền hiện tại:** token chưa hết hạn không tự bảo đảm principal còn được phép.
9. **Không dùng ID token/refresh token gọi business API:** kiểm tra đúng audience/purpose.
10. **Session logout vô hiệu hóa phía server:** xóa cookie client chưa đủ.
11. **API key cần rotation/provisioning:** không giả định có OAuth refresh flow.

### Giới hạn request retry

12. **Tách làm mới credential và replay HTTP request:** một bước thành công không tự cho phép bước kia.
13. **Phân biệt safe và idempotent methods:** GET/HEAD khác POST/PATCH, PUT/DELETE cần xét semantics và body.
14. **Với POST/PATCH có side effect:** chỉ retry nếu có idempotency hoặc bằng chứng kết quả theo contract.
15. **Giữ stable idempotency key cho cùng logical operation:** không sinh key mới ở từng attempt.
16. **Key dùng lại với payload khác phải được xử lý rõ:** không trộn hai ý định nghiệp vụ.
17. **Dedupe phải atomic tại server:** chống hai requests cùng key thực hiện song song.
18. **Không suy chưa nhận response nghĩa chưa commit:** timeout/504 sau POST có thể có side effect.
19. **Giới hạn số attempts:** tính cả lần đầu, không reset budget sau refresh.
20. **Giới hạn số lần refresh do 401:** dừng sau số nhỏ lần theo contract.
21. **Có per-attempt timeout và overall deadline:** không giữ caller chờ mãi.
22. **Có backoff + jitter và concurrency cap:** giảm retry storm.
23. **Đọc Retry-After đúng cú pháp:** delay-seconds hoặc HTTP-date; không tách HTTP-date theo dấu phẩy.
24. **Tôn trọng thời gian tối thiểu được yêu cầu:** nếu không đủ deadline thì dừng, không retry sớm.
25. **Đặt retry owner/budget xuyên nhiều tầng:** SDK × gateway × service có thể nhân tải lớn.
26. **Chỉ retry những status/exceptions cho phép:** 429/503 khác 401/403, 409/412; transport fault không phải một HTTP status.
27. **Cancellation phải dừng retry/backoff:** không tự tiếp tục work sau user cancel.
28. **Kiểm tra replayability của body:** streaming body có thể đã bị tiêu thụ và không thể gửi lại nguyên vẹn.

### Làm mới token, bảo mật và vận hành

29. **Refresh qua authorization server** theo flow được cấp, không đưa refresh token tới resource API.
30. **Single-flight refresh cùng credential family:** tránh hàng trăm refresh requests đồng thời.
31. **Refresh token rotation phải atomic:** không tái dùng token cũ song song và gây reuse detection.
32. **Không hồi sinh session sau logout:** refresh result phải kiểm tra session/token generation.
33. **Không gửi secret qua URL hoặc redirect lạ:** kiểm tra scheme/host/port, audience và trust boundary.
34. **Không tắt TLS verification:** certificate failure khác expired token.
35. **Không log credentials:** Authorization, Cookie, API key, refresh token, code hoặc client secret.
36. **Kiểm tra gateway/WAF/proxy:** 401/403/429/504 có thể do tầng khác origin tạo ra.
37. **Dùng cache controls phù hợp:** cached 401 hoặc body riêng tư không được phục vụ sai principal.
38. **ETag/304 không thay authorization:** conditional response phải chịu quyền truy cập hiện tại.
39. **CORS preflight không xác thực người dùng:** browser lỗi CORS không tự chứng minh token hết hạn.
40. **Đọc status, Content-Type và body theo quy tắc:** `HEAD`/`204`/`304` không có response content.
41. **Giải phóng response stream:** đọc hết/đóng/hủy để không làm cạn connection pool trong retry loop.
42. **Audit theo logical operation:** request ID, attempt, retry reason, deadline, trạng thái token đã redact, kết quả side effects.
43. **Kiểm thử rate limit và tải cao:** 429, 503, Retry-After, jitter, concurrent refresh, retries nhiều tầng.
44. **Kiểm thử lỗi ghi không rõ kết quả:** timeout/504 sau commit, stable key, reconcile và không tạo hai payments.

### 20.1. Quy tắc nhớ nhanh

```text
401 + invalid_token:
    credential có thể thiếu/sai/hết hạn
    -> xin token mới chỉ khi được phép, retry có giới hạn

403 + insufficient_scope:
    credential có thể hợp lệ nhưng thiếu quyền
    -> không refresh vô hạn, không lách authorization

429 / 503 + Retry-After:
    rate limit hoặc service unavailable
    -> backoff + budget/deadline, xét method replayability

Timeout / 504 sau POST:
    operation outcome có thể không xác định
    -> idempotency key hoặc tra trạng thái, không lặp mù

Refresh thành công:
    chỉ có credential mới
    -> vẫn phải quyết định request cũ có thể retry an toàn không
```

**Kết luận:** **Hết hạn thông tin truy cập** là vấn đề về **vòng đời và sự chấp nhận credential**; **gửi lại yêu cầu HTTP** là vấn đề về **ngữ nghĩa method, trạng thái response, khả năng replay và tính idempotent của thao tác nghiệp vụ**. Khi một Bearer access token hết hạn, client có thể làm mới theo flow được cấp phép và retry **có giới hạn** một request đủ điều kiện. Nhưng `403` không tự biến thành `401`, `429/503` cần chính sách chờ và ngân sách retry, còn **POST/PATCH bị timeout sau khi gửi có thể đã được xử lý**. Thiết kế an toàn phải phối hợp **authentication, authorization, token/session/key lifecycle, single-flight refresh, max attempts, overall deadline, backoff/jitter, Retry-After, stable idempotency key, gateway/cache/redirect/CORS và chẩn đoán transport** — không bao giờ lấy “token mới” làm lý do để lặp vô hạn hoặc nhân đôi một giao dịch.
