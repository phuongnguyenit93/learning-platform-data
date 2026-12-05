# Luồng cấp quyền trong OAuth 2.0 với opaque access token

## 1. Luồng cấp quyền giải quyết vấn đề gì?

Giả sử một ứng dụng quản lý công việc muốn gọi API `https://api.example.com/v1/tasks` thay mặt người dùng. API cần biết **yêu cầu này được cấp quyền truy cập hay chưa**, nhưng ứng dụng không nên thu thập và gửi mật khẩu người dùng đến API. **OAuth 2.0** cung cấp cơ chế để ứng dụng (Client) nhận **access token** từ **Authorization Server (AS)** rồi xuất trình token cho **Resource Server (RS)**.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, ta quan tâm đến trường hợp AS phát hành **opaque access token**: chuỗi token không được RS diễn giải trực tiếp để suy ra danh tính hoặc quyền hạn. RS có thể dùng **token introspection** hỏi AS về trạng thái và metadata, sau đó tự quyết định cho phép hoặc từ chối truy cập API dựa trên **scope, audience, thời hạn và chính sách nghiệp vụ**.

Cần tách hai quá trình:

1. **Cấp quyền và phát hành token (authorization/grant flow):** Client đi qua một luồng OAuth để xin token tại AS.
2. **Sử dụng và xác minh token (resource access):** Client gửi access token tới RS; RS xác minh token và kiểm tra chính sách quyền truy cập.

Định dạng **opaque hay JWT** là lựa chọn biểu diễn và cách xác minh access token, **không phải một loại authorization grant**. Cùng một luồng Authorization Code có thể phát hành opaque access token hoặc JWT access token tùy cấu hình AS.

> OAuth 2.0 chủ yếu là framework **ủy quyền truy cập**. Nếu ứng dụng cũng cần xác thực người dùng và nhận thông tin đăng nhập theo chuẩn, đó là nhu cầu thường được giải quyết bằng **OpenID Connect (OIDC)**; **ID token** của OIDC không thay thế access token khi gọi API.

## 2. Vai trò, endpoint và dữ liệu đi qua luồng

| Khái niệm | Vai trò trong luồng | Ví dụ |
|---|---|---|
| **Resource Owner** | Chủ thể có quyền cho phép truy cập tài nguyên; thường là người dùng trong luồng có tương tác. | Người dùng sở hữu công việc. |
| **Client** | Ứng dụng xin quyền, nhận access token và gọi API. | `tasks-web` hoặc dịch vụ backend. |
| **User Agent** | Trình duyệt/hệ thống tương tác mà người dùng dùng để đi qua bước ủy quyền. | Trình duyệt mở trang đăng nhập của AS. |
| **Authorization Server (AS)** | Xác nhận điều kiện cấp quyền, phát hành token và có thể cung cấp introspection/revocation. | `https://auth.example.com`. |
| **Resource Server (RS)** | Cung cấp tài nguyên được bảo vệ và quyết định có phục vụ request hay không. | `https://api.example.com`. |
| **Authorization Endpoint** | Nơi user agent được chuyển tới để khởi tạo bước cấp quyền của luồng tương tác. | `GET /oauth2/authorize`. |
| **Token Endpoint** | Nơi Client đổi authorization code hoặc grant hợp lệ để nhận access token. | `POST /oauth2/token`. |
| **Introspection Endpoint** | Nơi RS được ủy quyền yêu cầu xác minh trạng thái/metadata của token. | `POST /oauth2/introspect`. |
| **Revocation Endpoint** | Nơi client được phép yêu cầu AS thu hồi token theo chính sách của AS. | `POST /oauth2/revoke`. |

Tên đường dẫn trên chỉ minh họa; hệ thống thực tế phải lấy endpoint chính xác từ cấu hình hoặc metadata của AS.

### Những giá trị cần phân biệt

- **Authorization grant:** bằng chứng/cơ chế Client dùng để xin access token, ví dụ authorization code hoặc `client_credentials`. Nó không phải access token để gửi tới RS.
- **Authorization code:** mã sống ngắn, dùng một lần, được Client trao đổi tại token endpoint. Code không phải access token và không được đưa vào header `Authorization: Bearer` của API.
- **Access token:** thông tin ủy quyền để Client gọi RS. Ví dụ opaque token `opq_M7T9V3_example` chỉ là chuỗi minh họa; không được đọc quyền hạn từ các ký tự của nó.
- **Refresh token:** thông tin để Client xin access token mới tại **AS**, khi được cấp. Không dùng refresh token để gọi RS.
- **Scope:** phạm vi quyền, ví dụ `tasks:read` hoặc `tasks:write`; không tự động đồng nghĩa với quyền truy cập mọi bản ghi.
- **Audience (aud):** API/tài nguyên đích mà token được phép dùng. Scope mô tả *loại quyền*; audience mô tả *nơi token được sử dụng*.
- **Client authentication:** việc AS xác thực client bí mật (confidential client), chẳng hạn qua mTLS hoặc credential client; khác với việc người dùng đăng nhập.
- **Token lifetime/expiration:** thời gian hiệu lực được AS áp dụng; token cũng có thể bị thu hồi trước hạn.

## 3. Chọn luồng cấp quyền phù hợp

| Luồng (grant) | Tình huống phù hợp | Có tương tác người dùng? | Ghi chú bảo mật |
|---|---|---|---|
| **Authorization Code + PKCE** | Ứng dụng web, mobile, desktop đăng nhập qua trình duyệt và xin quyền theo người dùng. | Thường có, trừ khi AS đã có phiên hoặc cơ chế cho phép sẵn. | Ưu tiên PKCE với `S256`; kiểm tra `state`/liên kết phiên; tránh lộ code và token. |
| **Client Credentials** | Dịch vụ backend gọi API bằng quyền của chính ứng dụng, không đại diện một người dùng cụ thể. | Không. | Dùng client có cơ chế xác thực an toàn; không đặt client secret trong JavaScript/trình duyệt. |
| **Device Authorization Grant** (RFC 8628) | TV, CLI hoặc thiết bị nhập liệu hạn chế; người dùng cấp quyền qua thiết bị khác. | Có trên thiết bị khác. | Dùng `device_code`/`user_code`, polling đúng khoảng thời gian quy định; không nhầm chúng với access token. |
| **Refresh Token Grant** | Đổi refresh token hợp lệ lấy access token mới mà không yêu cầu cấp quyền lại ngay. | Thường không. | Chỉ khả dụng khi AS phát refresh token; kiểm soát lưu trữ và rotation theo loại client. |

**Tránh dùng hai cách cũ cho ứng dụng mới:**

- **Implicit Grant:** trả access token qua front channel (trình duyệt); OAuth 2.0 Security Best Current Practice khuyến nghị không sử dụng.
- **Resource Owner Password Credentials Grant:** Client trực tiếp nhận mật khẩu người dùng; OAuth 2.0 Security Best Current Practice yêu cầu không sử dụng.

Trong một hệ thống thực tế, AS có thể hỗ trợ nhiều grant; Client phải được cấu hình đúng loại luồng được phép, redirect URI, scope và tài nguyên đích.

## 4. Luồng Authorization Code + PKCE: từng bước

Đây là luồng điển hình khi người dùng cho phép một ứng dụng truy cập API. Ví dụ giả định:

- AS: `https://auth.example.com`.
- Client: ứng dụng `tasks-web` tại `https://app.example.com`.
- Redirect URI đã đăng ký: `https://app.example.com/callback`.
- RS: `https://api.example.com`.
- Quyền xin cấp: `tasks:read`.

### 4.1. Sơ đồ toàn bộ luồng

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Trình duyệt
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Yêu cầu kết nối dữ liệu công việc
    C->>C: Tạo state, code_verifier, code_challenge
    C-->>B: Chuyển hướng đến authorization endpoint
    B->>AS: response_type=code, scope, state, code_challenge
    AS->>U: Xác thực và xin chấp thuận nếu cần
    U-->>AS: Hoàn tất bước cấp quyền
    AS-->>B: Redirect với authorization code và state
    B->>C: Gọi redirect_uri kèm code, state
    C->>C: Kiểm tra state, lấy code_verifier đã lưu
    C->>AS: Đổi code + code_verifier tại token endpoint
    AS-->>C: Opaque access token (có thể có refresh token)
    C->>RS: GET /v1/tasks với Bearer access token
    RS->>AS: Introspection (RS xác thực)
    AS-->>RS: active, scope, aud, exp, ...
    RS->>RS: Kiểm tra quyền API và tài nguyên
    RS-->>C: Trả kết quả hoặc lỗi truy cập
```

**Front channel** là phần request/redirect đi qua user agent; **back channel** là trao đổi trực tiếp, được bảo vệ giữa Client và token endpoint, hoặc giữa RS và introspection endpoint. Không gửi client secret hay `code_verifier` trong URL chuyển hướng.

### 4.2. Chuẩn bị PKCE và state

Trước khi chuyển hướng, Client tạo dữ liệu riêng cho **mỗi phiên xin cấp quyền**:

1. Sinh `code_verifier` ngẫu nhiên, đủ entropy; chỉ lưu tạm ở Client và gắn với lần yêu cầu đang chờ.
2. Tạo `code_challenge = BASE64URL(SHA256(code_verifier))`, chọn `code_challenge_method=S256`.
3. Sinh `state` khó đoán và gắn với ngữ cảnh của browser/session để đối chiếu khi quay về. Cơ chế chống CSRF cụ thể còn phụ thuộc thiết kế ứng dụng.
4. Chọn scope đúng nhu cầu tối thiểu và tài nguyên đích. Nếu AS hỗ trợ **Resource Indicators** (RFC 8707), Client có thể gửi `resource` để chỉ định API mục tiêu.

PKCE ngăn kẻ chặn được **authorization code** đổi code lấy token nếu không có `code_verifier` tương ứng. PKCE **không thay** việc xác thực/kiểm tra response và quản lý phiên an toàn.

### 4.3. Chuyển hướng đến Authorization Endpoint

Client tạo một authorization request như sau (giá trị đã rút gọn để dễ đọc):

```http
GET /oauth2/authorize?response_type=code&client_id=tasks-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&scope=tasks%3Aread&state=st_9hZ_example&code_challenge=ch_QwExample&code_challenge_method=S256&resource=https%3A%2F%2Fapi.example.com HTTP/1.1
Host: auth.example.com
```

Ở đây `code_challenge=ch_QwExample` chỉ là placeholder minh họa, **không phải kết quả SHA-256 hợp lệ**. Trong code thật phải tính đúng từ `code_verifier`. Tham số `resource` mang tính tùy chọn, chỉ gửi khi AS hỗ trợ; còn `redirect_uri` cần khớp đăng ký và chính sách kiểm tra của AS.

AS nhận yêu cầu, xác định Client, kiểm tra redirect URI và chính sách scope, sau đó xác thực người dùng và lấy chấp thuận nếu cần. Không phải mọi lần gọi đều hiện màn hình đăng nhập hoặc đồng ý: AS có thể đã có phiên xác thực hay quyền đã được chấp thuận từ trước.

### 4.4. AS trả Authorization Code qua redirect

Nếu cấp quyền thành công, AS chuyển user agent về redirect URI đã đăng ký:

```http
HTTP/1.1 302 Found
Location: https://app.example.com/callback?code=ac_H2k_example&state=st_9hZ_example
```

Client **phải đối chiếu `state`** với giá trị ứng với lần yêu cầu đã tạo và xử lý trường hợp lỗi/không khớp. Authorization code có thời hạn ngắn, chỉ dùng một lần, được AS ràng buộc với Client và redirect URI theo yêu cầu giao thức. Không lưu code trong log, analytics hay URL truy cập công khai không kiểm soát.

### 4.5. Đổi code lấy opaque access token

Client gửi yêu cầu qua HTTPS đến token endpoint:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=ac_H2k_example&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&client_id=tasks-web&code_verifier=cv_original_example
```

Ví dụ giả định Client là **public client** nên không dùng client secret cố định. **Confidential client** phải xác thực tại token endpoint bằng phương thức AS yêu cầu, ngoài các tham số cần thiết cho grant. Giá trị `code_verifier` là chuỗi gốc đã tạo ở bước 4.2, không phải challenge.

AS kiểm tra tính hợp lệ và một lần sử dụng của code, client binding, redirect URI, kết quả PKCE và các điều kiện khác. Nếu hợp lệ, AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_M7T9V3_example",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "tasks:read",
  "refresh_token": "rt_B8p_example"
}
```

`access_token` là **opaque token**: Client không dựa vào nội dung của chuỗi để xác định quyền. `expires_in=300` chỉ thời gian hiệu lực được thông báo tính bằng **giây**; `refresh_token` là tùy chọn và có thể không được AS cấp. Nếu AS chỉ cho phép `tasks:read`, Client không được tự cho rằng mình có `tasks:write`.

### 4.6. Client gọi API và RS introspect token

Client gọi API:

```http
GET /v1/tasks HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_M7T9V3_example
```

Với mô hình xác minh opaque token qua introspection, RS gửi token đến endpoint AS tin cậy; RS sử dụng phương thức xác thực phù hợp:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <thong-tin-xac-thuc-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_M7T9V3_example&token_type_hint=access_token
```

AS có thể trả metadata như:

```json
{
  "active": true,
  "scope": "tasks:read",
  "client_id": "tasks-web",
  "sub": "user-42",
  "aud": "https://api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "iat": 1893455700,
  "token_type": "Bearer"
}
```

Trong phản hồi này, `exp` và `iat` là **Unix timestamp theo giây**, được dùng làm giá trị ví dụ độc lập. Những trường ngoài `active` có thể tùy chọn theo AS và chính sách chia sẻ metadata; RS không được giả định tất cả AS trả đúng các trường hoặc kiểu giá trị như trong ví dụ.

RS cần thực hiện **kiểm tra phân quyền** trước khi trả dữ liệu:

1. Chỉ chấp nhận kết quả từ AS tin cậy, qua kết nối và cơ chế xác thực bảo mật; `active` phải là Boolean `true`.
2. Kiểm tra **audience** có bao gồm API của mình; với AS cung cấp issuer thì đối chiếu issuer với cấu hình tin cậy. Nếu hợp đồng yêu cầu trường mà AS không cung cấp, cần coi đây là lỗi tích hợp/chính sách chứ không lặng lẽ bỏ qua.
3. Kiểm tra thời hạn và giới hạn thời gian cache; xác minh scope chứa `tasks:read`.
4. Kiểm tra người dùng/chủ thể có quyền truy cập **công việc cụ thể** theo chính sách ứng dụng.

Khi `active=false`, token không được chấp nhận; RS không thể suy ra chắc nguyên nhân từ giá trị này (token không biết, đã hết hạn, bị thu hồi hoặc không được phép biết thông tin). `active=true` cũng không đồng nghĩa Client được gọi **mọi** API.

## 5. Luồng Client Credentials: cấp quyền cho dịch vụ

Đối với tác vụ hệ thống, chẳng hạn `scheduler-service` cần gọi `GET /v1/system-jobs`, không có người dùng cuối tham gia. AS có thể phát token dựa trên danh tính và quyền được cấp cho **chính client**.

```mermaid
sequenceDiagram
    participant C as Backend client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: POST /oauth2/token (client_credentials + client auth)
    AS->>AS: Xác thực client và xác định scope
    AS-->>C: Opaque access token
    C->>RS: Gọi API với Bearer token
    RS->>AS: Introspect access token
    AS-->>RS: active, client_id, scope, aud, exp
    RS->>RS: Kiểm tra quyền dành cho service
    RS-->>C: Kết quả hoặc lỗi phân quyền
```

Ví dụ request đến token endpoint bằng **HTTP Basic client authentication** (chuỗi trong header chỉ minh họa):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64-client-id-va-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=system-jobs%3Aread
```

Phản hồi có thể là:

```json
{
  "access_token": "opq_SVC71_example",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "system-jobs:read"
}
```

**Lưu ý:**

- `client_credentials` chỉ dành cho client có cách xác thực phù hợp (thường là **confidential client**); tuyệt đối không nhúng client secret vào frontend công khai.
- Token đại diện quyền của **ứng dụng/dịch vụ**. Không mặc định `sub` là người dùng hoặc cho phép tác vụ yêu cầu quyền sở hữu dữ liệu của người dùng.
- Thông thường không cần refresh token trong Client Credentials flow: client có thể xác thực và xin access token mới khi hết hạn; RFC 6749 khuyến nghị **không phát refresh token** trong grant này.
- Opaque access token phát ra vẫn được RS xác minh và kiểm tra **scope, audience, thời hạn** tương tự luồng có người dùng.

## 6. Device Authorization và Refresh Token: hai luồng liên quan

### 6.1. Device Authorization Grant

Với thiết bị không thuận tiện nhập mật khẩu (TV, CLI), **Device Authorization Grant** (RFC 8628) tách nơi khởi tạo đăng nhập và nơi người dùng xác nhận:

1. Client trên thiết bị yêu cầu cấp `device_code` và `user_code` từ **device authorization endpoint**.
2. Thiết bị hiển thị địa chỉ xác nhận (`verification_uri`) và `user_code` để người dùng mở trên điện thoại/máy tính.
3. Người dùng xác thực và chấp thuận tại AS trên thiết bị phụ.
4. Client ban đầu **poll** token endpoint theo `interval`, xử lý các phản hồi như `authorization_pending` hoặc `slow_down` theo chuẩn.
5. Khi được cấp quyền, Client nhận access token; nếu là opaque token, RS vẫn xác minh qua introspection theo chính sách.

`device_code` và `user_code` **không phải access token**. Thiết kế phải tránh phishing bằng cách hiển thị đúng domain của AS và bảo vệ quá trình xác nhận.

### 6.2. Refresh Token Grant

Khi access token hết hạn, Client có thể dùng refresh token **nếu AS đã cấp**:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_B8p_example&client_id=tasks-web
```

Ví dụ giả định một public client theo cơ chế AS hỗ trợ. Confidential client vẫn phải xác thực phù hợp, và AS có thể yêu cầu bổ sung hoặc thay đổi các tham số.

AS sẽ kiểm tra refresh token, client binding, quyền và chính sách hiện hành; AS có thể trả opaque access token mới và **refresh token mới** nếu áp dụng rotation. Refresh token có quyền lực lớn vì có thể xin token mới: cần bảo vệ theo loại client (lưu trữ an toàn, thời hạn hợp lý, token rotation hoặc ràng buộc người gửi theo quy định áp dụng). **Không gửi refresh token đến RS**.

## 7. Scope, audience và quyền truy cập thực tế

Giả sử Client xin hai quyền: `tasks:read` và `tasks:write`; AS có thể chỉ chấp thuận `tasks:read`. Token cuối cùng cần được kiểm tra theo **quyền thực sự được cấp**, không dựa vào danh sách Client đã yêu cầu ban đầu.

| Kiểm tra ở RS | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Trạng thái** | AS có xác nhận token hoạt động không? | `active=true`. |
| **Nguồn cấp** | Metadata có đến từ AS tin cậy không? | `iss=https://auth.example.com` (nếu được cung cấp và yêu cầu). |
| **Audience** | Token có dành cho API này không? | `aud=https://api.example.com`. |
| **Scope** | Token có đủ quyền cho thao tác không? | `tasks:read` cho `GET /v1/tasks`. |
| **Chủ thể** | Client/người dùng/dịch vụ nào đứng sau yêu cầu? | `client_id`, `sub` theo loại grant. |
| **Thời hạn** | Token có còn trong thời gian được chấp nhận không? | `exp` còn hiệu lực. |
| **Quyền nghiệp vụ** | Chủ thể có quyền trên đối tượng cụ thể không? | Chỉ đọc task thuộc dự án được phép. |

AS có thể dùng **Resource Indicators** (RFC 8707) để Client nêu rõ tài nguyên đích khi xin token; nếu AS biểu diễn audience trong introspection, RS kiểm tra đối chiếu với tài nguyên của mình. Không có quy tắc chung rằng chỉ cần một tên scope trùng nhau thì token được dùng ở mọi API.

Phân biệt thêm:

- **Authentication**: biết/chứng minh danh tính của người dùng hoặc client trong một bước của giao thức.
- **Authorization**: xác định một Client/chủ thể được làm gì trên tài nguyên nào.
- **Consent**: sự đồng ý của người dùng khi AS yêu cầu; không thay thế các chính sách truy cập dữ liệu nội bộ của RS.

## 8. Điểm gặp nhau giữa luồng cấp quyền và vòng đời opaque token

### 8.1. Expiration, revocation và introspection

Opaque token có thể được AS lưu dưới dạng **reference token** gắn với bản ghi server-side (một cách triển khai phổ biến). Khi RS introspect, AS đánh giá trạng thái hiện tại của token: còn hạn, có bị thu hồi không, có hợp chính sách không. Tuy nhiên, không phải mọi opaque token đều bắt buộc triển khai bằng một bản ghi database.

Token có thể hết hạn theo `expires_in`/`exp` hoặc **bị thu hồi trước hạn** (theo cơ chế AS hỗ trợ, ví dụ RFC 7009). **Thu hồi thành công phía AS không nhất thiết khiến RS lập tức biết** nếu RS vẫn giữ kết quả introspection đã cache.

### 8.2. Caching introspection: hiệu năng đổi lấy độ tươi của trạng thái

Mỗi request đều gọi introspection làm tăng độ trễ và tạo phụ thuộc vào AS. RS có thể cache kết quả theo chính sách:

```text
TTL_cache = min(TTL_toi_da_theo_chinh_sach, exp - now)
```

Công thức là minh họa khi `exp` hợp lệ. Nếu `exp` không được AS cung cấp, RS cần chính sách cache thận trọng khác. Không được cache vô hạn; cache key phải cách ly đúng AS/tenant và token để tránh nhầm ngữ cảnh, đồng thời tránh ghi lộ token thô trong log hoặc công cụ quan sát. Cân nhắc thời gian cache cho `active=false` riêng biệt.

**Ví dụ:** AS thu hồi token lúc 10:02; RS từng cache `active=true` đến 10:05. Trong khoảng đó, RS có thể vẫn chấp nhận token nếu không có cơ chế vô hiệu hóa cache sớm. Chính sách TTL phải phản ánh mức chấp nhận độ trễ thu hồi.

### 8.3. Khi introspection không khả dụng

RS cần timeout, giới hạn retry, circuit breaker hoặc dự phòng hạ tầng tùy thiết kế. **Không biến lỗi timeout/5xx của AS thành `active=true`.** Nếu không có kết quả cache còn tin cậy, cách xử lý an toàn là từ chối yêu cầu tài nguyên được bảo vệ (fail closed), thường có thể phản hồi lỗi dịch vụ tạm thời như `503`. Không được nhầm lỗi hạ tầng với AS trả `active=false`.

Các kết quả API thường gặp:

- **`401 Unauthorized`**: không có access token hợp lệ hoặc token bị từ chối; theo Bearer có thể kèm `WWW-Authenticate: Bearer error="invalid_token"` khi thích hợp.
- **`403 Forbidden`**: token đã được chấp nhận nhưng scope/quyền không đủ; có thể dùng lỗi `insufficient_scope` theo RFC 6750.
- **`503 Service Unavailable`**: RS tạm thời không xác minh được trạng thái do lỗi dịch vụ; lựa chọn mã lỗi cụ thể tùy hợp đồng API.

### 8.4. Rủi ro của Bearer token

Opaque token **không được mặc định an toàn khi bị đánh cắp**: nếu là bearer token, người nắm giữ nó có thể thử sử dụng trong thời gian token còn hiệu lực. Nên áp dụng HTTPS, bảo vệ chặt nơi lưu token, không đưa token vào query string, log, URL referrer, sử dụng scope/audience tối thiểu và token sống ngắn. Khi cần chống replay mạnh hơn, có thể xem xét **sender-constrained access token** (ví dụ mTLS hoặc DPoP) nếu hạ tầng hỗ trợ.

## 9. Opaque token và JWT trong cùng một luồng

| Khía cạnh | Opaque access token | JWT access token |
|---|---|---|
| **Luồng cấp quyền** | Có thể được phát từ Authorization Code + PKCE hoặc Client Credentials. | Có thể được phát từ chính các grant đó. |
| **Nội dung đối với Client/RS** | Không được diễn giải theo cấu trúc nội bộ của token. | Có định dạng claims; với JWT ký (JWS), RS có thể đọc payload nhưng phải **xác minh chữ ký và claims** trước khi tin. |
| **Xác minh ở RS** | Thường hỏi AS qua introspection, có thể cache có kiểm soát. | Có thể xác minh cục bộ nếu cấu hình tin cậy và chính sách cho phép; vẫn có thể cần kiểm tra trạng thái bổ sung. |
| **Thu hồi trước hạn** | AS có thể phản ánh `active=false` ở introspection mới; cache RS vẫn tạo trễ. | Nếu kiểm tra JWT thuần cục bộ, cần cơ chế bổ sung để phản ánh thu hồi tức thời. |
| **Phụ thuộc hạ tầng** | Độ sẵn sàng/độ trễ introspection là một phần thiết kế RS. | Cần quản lý khóa, issuer, audience, thời hạn, thuật toán và chính sách xác minh. |

JWT có thể bị lộ dữ liệu qua phần payload nếu chỉ ký mà không mã hóa; opaque token không tự bảo đảm quyền truy cập hẹp hay cơ chế chống đánh cắp. Cả hai phải được cấp và kiểm tra theo cùng nguyên tắc **ít quyền nhất, giới hạn audience và thời hạn**.

## 10. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Gửi code tới API như access token. | API không có bằng chứng ủy quyền hợp lệ. | Đổi code tại token endpoint trước, rồi sử dụng `access_token`. |
| Giữ client secret trong frontend. | Bất kỳ ai đọc bundle/thiết bị đều có thể lấy secret. | Phân loại public/confidential client và dùng phương thức xác thực phù hợp. |
| Không liên kết `state` và PKCE với phiên xin quyền. | Tăng nguy cơ CSRF, code injection hoặc nhầm response giữa các phiên. | Sinh giá trị mới mỗi yêu cầu, đối chiếu redirect và sử dụng đúng `code_verifier`. |
| Tin rằng `active=true` là đủ. | Token dành cho API khác hoặc thiếu quyền vẫn được chấp nhận. | Kiểm tra audience, scope, issuer và quyền nghiệp vụ. |
| Dùng ID token hoặc refresh token để gọi RS. | Sai mục đích giao thức và có thể lộ token nhạy cảm. | Gửi access token theo cơ chế RS hỗ trợ. |
| Chỉ kiểm tra scope lúc xin quyền. | Quyền thực cấp có thể ít hơn quyền Client đề nghị. | Kiểm tra scope ở token/introspection và tại từng API. |
| Cache introspection quá lâu. | Chậm phát hiện thu hồi hoặc thay đổi quyền. | TTL ngắn theo mức rủi ro, giới hạn bởi expiration, hỗ trợ vô hiệu hóa cache khi cần. |
| Cho request đi qua khi AS timeout. | Không xác minh được token vẫn truy cập tài nguyên. | Fail closed và trả lỗi dịch vụ phù hợp; có thể dùng cache còn hiệu lực theo chính sách. |

## 11. Tình huống áp dụng và tự kiểm tra

**Tình huống 1.** Một SPA cần cho người dùng đăng nhập và đồng ý cấp quyền đọc task. Nên dùng grant nào?  
**Gợi ý:** Authorization Code + PKCE; kiểm tra `state`, redirect URI, code exchange và không lưu client secret trong trình duyệt. Nếu hệ thống có Backend-for-Frontend (BFF), có thể giữ token trên backend theo thiết kế bảo mật phù hợp.

**Tình huống 2.** Một service chạy hàng đêm gọi API mà không có người dùng đăng nhập. Nên dùng grant nào?  
**Gợi ý:** Client Credentials cùng xác thực client; AS cấp token theo quyền của chính service. RS không được suy diễn token này đại diện người dùng cuối.

**Tình huống 3.** Client xin `tasks:read tasks:write` nhưng phản hồi AS chỉ cấp `tasks:read`. Client gọi `POST /v1/tasks` thì sao?  
**Gợi ý:** API kiểm tra scope/quyền thực cấp; nếu `tasks:write` là quyền bắt buộc, trả lỗi thiếu quyền (thường `403`).

**Tình huống 4.** Token được AS introspect là `active=true` và có `tasks:read` nhưng `aud` chỉ hướng đến `https://billing.example.com`. API task có được chấp nhận?  
**Gợi ý:** Không, khi API task yêu cầu audience `https://api.example.com`.

**Tình huống 5.** Token vừa bị thu hồi và AS đã phản ánh `active=false`, nhưng RS vẫn cache kết quả `active=true`. Vì sao API có thể còn cho truy cập?  
**Gợi ý:** RS đang sử dụng dữ liệu kiểm tra cũ; thiết kế phải cân bằng TTL, độ trễ thu hồi, khả năng vô hiệu hóa cache và yêu cầu hiệu năng.

**Tình huống 6.** RS chưa cache token, AS introspection trả timeout. Có thể coi token hợp lệ để duy trì dịch vụ không?  
**Gợi ý:** Không. Đây là lỗi không xác minh được trạng thái; xử lý theo fail-closed, có thể trả lỗi tạm thời thay vì trả dữ liệu.

## 12. Tài liệu chuẩn và hướng đọc tiếp

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò, Authorization Code, Client Credentials, Refresh Token.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): `code_verifier`, `code_challenge`, `S256`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các thực hành an toàn hiện đại và những grant không nên dùng.
- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628): thiết bị giới hạn khả năng nhập liệu.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): chỉ định tài nguyên đích khi xin quyền.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): mang bearer token, xử lý lỗi API.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): xác minh `active` và metadata tại AS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token.

**Ghi nhớ:** Grant flow quyết định **Client được cấp access token bằng cách nào**; opaque token quyết định **RS cần xác minh token thế nào**; còn **scope, audience, thời hạn, thu hồi và quyền trên tài nguyên** quyết định **một request API cụ thể có được phép hay không**.
