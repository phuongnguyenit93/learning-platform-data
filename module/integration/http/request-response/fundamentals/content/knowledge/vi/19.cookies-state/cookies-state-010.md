# Tạo mới, hết hạn, đăng xuất và vô hiệu hóa phiên

Khi người dùng đăng nhập vào ứng dụng, browser không “mang cả phiên” tới server. Trong mô hình **server-side session**, browser thường chỉ giữ một **session identifier (SID)** khó đoán ở cookie; server giữ trạng thái xác thực và quyết định **khi nào tạo, gia hạn, hết hạn hoặc thu hồi** phiên đó. Đây là một vòng đời có nhiều trạng thái, không chỉ là thao tác thêm/xóa một dòng `Set-Cookie`.

Ví dụ một đăng nhập thành công qua HTTPS:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

Browser có thể gửi lại trên request phù hợp:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-random-id

```

Backend **không được kết luận người dùng đã đăng nhập chỉ vì thấy cookie**. Nó phải tra SID, xác minh bản ghi còn tồn tại, chưa hết hạn hay bị thu hồi, gắn đúng identity và kiểm tra quyền truy cập `/account`. Khi logout, server phải **vô hiệu hóa credential**, rồi yêu cầu browser xóa cookie có scope tương ứng. Chỉ xóa cookie ở một browser không khiến SID bị đánh cắp trên thiết bị khác tự mất hiệu lực.

Bài thuộc chương **Cookie và trạng thái**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Trong phạm vi module, ta liên hệ vòng đời session với hành trình HTTP request–response: URL, method, status code, header, body, phiên bản giao thức và kết nối; cache, redirect, content negotiation và lỗi truyền tải. Các trường hợp thao tác đăng nhập/đăng xuất được xét như **những HTTP operations có side effects** cần phân biệt với các GET an toàn.

Sau bài học, bạn có thể:

1. Mô hình hóa trạng thái **chưa có phiên → phiên vô danh → đã xác thực → yêu cầu xác thực lại → hết hạn/thu hồi**.
2. Giải thích lúc nào cần tạo session, tại sao cần **regenerate/rotate SID sau login hoặc nâng quyền** và cách ngăn session fixation.
3. Phân biệt **idle timeout**, **absolute timeout**, **expiry ở browser cookie**, **expiry của token** và **revocation ở backend**.
4. Thiết kế logout phiên hiện tại, logout toàn bộ thiết bị, đổi mật khẩu hoặc hủy phiên khi phát hiện rủi ro.
5. Xóa cookie đúng **name, Domain/host-only, Path và partition context**, đồng thời thu hồi record tại server.
6. Xử lý requests đồng thời, rotation race, refresh–logout race và nhiều application instances chia sẻ session store.
7. Đọc `401`/`403`, `303`, `204`, lỗi CORS, gateway timeout và lỗi transport mà không nhầm với session expiry.
8. Thực hành bằng DevTools, cURL, Java `HttpSession` và `HttpClient`, kết hợp các bài test lifecycle.

## 1. Phân biệt session, SID và cookie ngay từ đầu

| Khái niệm | Ý nghĩa | Nơi quyết định |
|---|---|---|
| **Session record** | Trạng thái phía server: identity, thời gian, mức xác thực, revoke flag… | Server/session store |
| **SID** | Credential/handle khó đoán tham chiếu session record | Server cấp, client giữ và gửi |
| **Session cookie** | Cookie không có persistent expiry hữu hiệu, sống theo browsing-session policy | User agent/browser |
| **Persistent cookie** | Cookie có `Max-Age`/`Expires` hữu hiệu | Browser quản lý tuổi cookie |
| **Server idle timeout** | Hết phiên sau thời gian không có hoạt động được công nhận | Server |
| **Server absolute timeout** | Giới hạn tuổi phiên tối đa, dù vẫn hoạt động | Server |
| **Revocation** | Từ chối một SID/session trước thời hạn tự nhiên | Server |
| **Cookie deletion** | Yêu cầu browser bỏ một cookie đã lưu | Response `Set-Cookie` hoặc user agent |
| **Business state** | Đơn hàng, hồ sơ, giỏ hàng, lịch sử giao dịch | Domain database, không phải SID |

**Tên “session cookie” không có nghĩa server-side session đang hợp lệ.** Browser có thể khôi phục cookie sau khi đóng trình duyệt, còn server đã xóa session record từ lâu.

### 1.1. Hai hướng của cookie trong HTTP

Server phát:

```http
Set-Cookie: __Host-sid=R1; Path=/; Secure; HttpOnly; SameSite=Lax
```

Browser gửi:

```http
Cookie: __Host-sid=R1
```

Request `Cookie` **không mang lại** các attributes như `HttpOnly`, `Secure`, `SameSite`, `Path`, `Domain` hoặc expiry. Server không thể nhìn một cặp name/value rồi biết client thực sự là browser tuân thủ cookie policy; HTTP client tự viết có thể gửi chuỗi bất kỳ.

### 1.2. SID là bearer credential, không phải định danh công khai

Nếu một SID đủ quyền bị lộ, người nắm nó có thể thử dùng lại qua HTTPS. Vì thế SID phải được coi là **secret** tương tự một credential. Không tạo SID bằng user ID, timestamp, số đếm tuần tự hay role; không chứa password/PII cần tránh.

### 1.3. HTTP connection không phải session người dùng

Một TCP keep-alive connection, HTTP/2 multiplexed connection hay HTTP/3 QUIC connection có thể phục vụ nhiều requests, thậm chí qua proxy. **Không gắn user identity với một socket/connection ID**; cần xác minh session riêng trên mỗi protected request.

## 2. Máy trạng thái vòng đời phiên

Một biểu diễn hữu ích:

```mermaid
stateDiagram-v2
    [*] --> NoSession
    NoSession --> Anonymous: Tạo phiên vô danh nếu thực sự cần
    NoSession --> Authenticated: Login hợp lệ + SID mới
    Anonymous --> Authenticated: Login hợp lệ + rotate SID
    Authenticated --> Authenticated: Request hợp lệ / gia hạn theo policy
    Authenticated --> ReauthRequired: Mất mức xác thực hoặc cần step-up
    ReauthRequired --> Authenticated: Reauthenticate hợp lệ + rotate theo policy
    Authenticated --> Expired: Idle/absolute deadline tới
    ReauthRequired --> Expired: Deadline tới
    Authenticated --> Revoked: Logout/admin/security event
    ReauthRequired --> Revoked: Logout/admin/security event
    Expired --> NoSession: Xóa credential / đăng nhập lại
    Revoked --> NoSession: Xóa credential / đăng nhập lại
```

Các nhánh là **mẫu thiết kế**, không phải một state machine được HTTP bắt buộc. Một hệ thống có thể không tạo anonymous session hoặc có nhiều mức authenticated/step-up. Nhưng **Expired** và **Revoked** phải được xem là **không còn được chấp nhận**, kể cả browser vẫn giữ SID.

### 2.1. Những bất biến bảo mật

1. Server chỉ coi phiên *authenticated* sau khi **xác minh credentials** theo chính sách.
2. Mọi protected request phải xác minh SID và quyền resource/operation.
3. SID cũ đã bị revoke không được “hồi sinh” bằng một refresh đến muộn.
4. Session không được vượt absolute deadline chỉ do có request định kỳ.
5. Đăng nhập/nâng đặc quyền không giữ nguyên một SID không đáng tin đã tồn tại trước đó.
6. Logout không chỉ làm ẩn nút “Đăng xuất” ở frontend.
7. Khi session store mất record, server **fail closed** cho việc xác thực thay vì coi SID còn hiệu lực.

## 3. Tạo phiên vô danh có cần thiết không?

Ứng dụng có thể cấp một anonymous session trước login cho các mục đích như CSRF token, tạm lưu một quy trình hoặc các tùy chọn ngắn hạn. Nhưng **không phải mọi GET công khai đều cần tạo một server-side session record**.

Ví dụ một lần xem trang chủ:

```http
GET / HTTP/1.1
Host: app.example.com
Accept: text/html

```

Nếu không cần state, server có thể trả `200` **không có Set-Cookie**. Điều này giảm session store overhead, cookie header và tác động cache/privacy.

### 3.1. Một anonymous session không được phép trở thành authenticated bằng SID cũ

Giả sử browser đang có SID `A` cho trạng thái vô danh:

```text
A -> {anonymous: true, csrfState: ..., createdAt: ...}
```

Sau khi login hợp lệ, tránh chỉ cập nhật:

```text
A -> {anonymous: false, userId: "u42"}
```

mà **giữ nguyên SID=A**. Nếu A đã bị attacker đặt hoặc biết trước, đây là đường dẫn tới **session fixation**. Hãy invalidate/rotate ID và chỉ chuyển sang session mới các state vô danh đã được kiểm tra, cần thiết và an toàn.

### 3.2. Tránh tạo session với mọi bot/invalid request

Trong Servlet, `request.getSession(true)` sẽ tạo session nếu chưa có. Với endpoint chỉ cần kiểm tra phiên, `request.getSession(false)` tránh tạo anonymous records không cần thiết. Tạo session có chủ đích theo auth flow hoặc nghiệp vụ, không phải “mặc định mỗi lần đọc trang”.

## 4. Đăng nhập: từ request credentials tới session authenticated

### 4.1. HTTP request và kết quả xác thực

Ví dụ JSON login:

```http
POST /login HTTP/1.1
Host: app.example.com
Content-Type: application/json
Accept: application/json
Origin: https://app.example.com

{"username":"student","password":"demo-only"}
```

Đây là dữ liệu test; production cần HTTPS, bảo vệ chống credential stuffing/brute force, MFA khi cần, kiểm soát rate limit và xử lý secrets phù hợp.

Sau khi xác minh thành công, server thực hiện đại ý:

```text
verifyCredentials(request)
invalidateOrRotatePreAuthSessionId()
sid = CSPRNG_opaque_session_id()
record = {
  userId,
  authenticatedAt,
  lastQualifiedActivityAt,
  idleDeadline,
  absoluteDeadline,
  authLevel,
  revoked: false
}
persistAtomically(sid, record)
emit Set-Cookie for sid
```

Đừng phát một SID đã được chấp nhận trước khi trạng thái tương ứng được tạo thành công tại store. Nếu store thất bại, **không trả “login thành công” giả** trong khi client cầm credential không có record.

### 4.2. 200 hay 303?

Hai thiết kế đều có thể hợp lệ theo API contract:

**Trả JSON cho SPA:**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Set-Cookie: __Host-sid=R2; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

{"authenticated":true}
```

**Post/Redirect/Get cho trang web:**

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=R2; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

Browser có thể xử lý Set-Cookie ngay trên **response 303**, rồi điều hướng GET sang `/account`. Không có quy tắc rằng chỉ `200` mới đặt được cookie.

### 4.3. Login lỗi không được vô tình tạo authenticated session

Khi sai credentials, trả response phù hợp như `401` hoặc form error theo hợp đồng, có rate limiting. **Không gắn user identity vào phiên đã có và không phát authenticated SID**. Tránh phân biệt người dùng tồn tại/không tồn tại qua thông báo quá chi tiết.

### 4.4. Response 303 không làm POST tự “idempotent”

PRG giúp tránh một số tình huống browser submit lại biểu mẫu khi refresh trang kết quả, nhưng **không bảo đảm một POST login/thanh toán không được xử lý hai lần** nếu retry sau timeout. Mọi state-changing operation cần quy tắc retry và xử lý đồng thời riêng.

## 5. Cấp SID mới, rotation và chống session fixation

**Session fixation** là việc attacker có thể khiến nạn nhân dùng một SID attacker đã biết trước, sau đó hệ thống nâng SID đó thành phiên authenticated mà không thay ID.

Mô tả lỗi:

```text
Attacker biết SID=A
Nạn nhân được dẫn đến một context có SID=A
Nạn nhân đăng nhập
Server tiếp tục dùng A và gắn userId=u42
Attacker thử dùng A để truy cập phiên mới
```

**Biện pháp chính:** sinh hoặc đổi sang SID **mới, khó đoán** sau login và các thay đổi mức đặc quyền quan trọng.

### 5.1. Entropy của SID

Một hướng an toàn là dùng tối thiểu 128 bit entropy ngẫu nhiên từ **CSPRNG** (hoặc mức cao hơn theo chính sách), không dựa vào số đoán được.

```text
16 random bytes -> 128 bit entropy -> 32 hex chars
32 random bytes -> 256 bit entropy -> 64 hex chars
32 random bytes -> Base64url không padding -> thường 43 chars
```

Encoding không tạo thêm entropy. Không đưa SID vào URL query, JavaScript-accessible storage khi không cần, response JSON hay logs.

### 5.2. Rotation phải xử lý record cũ

Một mô hình:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as App
    participant S as Session Store
    B->>A: POST /login + anonymous SID=A
    A->>A: Verify login
    A->>S: Invalidate anonymous SID A
    A->>S: Create authenticated SID R2
    S-->>A: Persisted
    A-->>B: 303 + Set-Cookie sid=R2; Secure; HttpOnly
    B->>A: GET /account + sid=R2
    A->>S: Validate R2, expiry, identity, rights
    A-->>B: 200
```

Trong hệ thống nhiều requests đồng thời, thứ tự invalidation/creation cần được thiết kế theo threat model để tránh vừa mở cửa dùng lại ID cũ vừa gây lỗi cho request hợp lệ đang bay.

### 5.3. Đổi SID khi nâng quyền hoặc reauthentication

Ngoài login, cân nhắc rotate khi bật quyền admin, hoàn tất MFA/step-up authentication, chuyển ngữ cảnh tài khoản nhạy cảm hoặc phát hiện nghi ngờ session hijacking. Không xoay SID ở mọi GET một cách không kiểm soát; việc đó có thể gây race giữa nhiều tabs.

## 6. Cookie attributes của một session mới

Ví dụ SID host-only và giới hạn bảo mật:

```http
Set-Cookie: __Host-sid=R2; Path=/; Secure; HttpOnly; SameSite=Lax
```

| Thuộc tính | Mục đích | Không thay thế |
|---|---|---|
| `Secure` | Browser chỉ gửi qua kênh được coi an toàn, thường HTTPS | Không tự mã hóa at-rest |
| `HttpOnly` | Mã trang không đọc SID qua `document.cookie`/Cookie Store API | Không chặn XSS khởi tạo request |
| `SameSite=Lax` | Giới hạn một số cross-site requests và cho một số top-level safe navigations | Không thay CSRF defense |
| `SameSite=Strict` | Hạn chế cross-site mạnh hơn | Không chặn mọi same-site sibling subdomain |
| `SameSite=None; Secure` | Có thể hỗ trợ cross-site embedding | Không vượt third-party cookie blocking |
| Không có `Domain` | Host-only cookie | Không tự kiểm soát quyền ở server |
| `Path=/` | Gửi cho các request paths phù hợp; yêu cầu của `__Host-` | Không là authorization boundary |
| `Max-Age`/`Expires` | Cookie lifetime phía browser nếu có | Không định server TTL |
| Prefix `__Host-` | Yêu cầu Secure, Path=/ và không Domain ở browser hỗ trợ | Không chứng minh SID tồn tại/hợp lệ |

### 6.1. Set-Cookie khác Cookie

Response:

```http
Set-Cookie: __Host-sid=R2; Path=/; Secure; HttpOnly; SameSite=Lax
```

Request:

```http
Cookie: __Host-sid=R2
```

Các attributes không được lặp lại trong `Cookie` request header. Một client tự viết có thể tự gửi SID bất kể flags; **server phải xác minh**.

### 6.2. Cookie host-only không tự chuyển sang API sibling

`https://app.example.com` và `https://api.example.com` có thể same-site nhưng khác origin. SID do app phát **không tự được gửi tới API** khi là host-only. Nếu API cần session, dùng API-owned cookie hoặc mô hình BFF/SSO thích hợp; không mở rộng `Domain=example.com` chỉ để tránh sửa CORS.

### 6.3. Secure và HttpOnly là hai lớp khác nhau

Một cookie chỉ có HttpOnly vẫn có thể bị browser gửi qua HTTP không an toàn nếu thiếu Secure. Một cookie chỉ có Secure vẫn có thể bị JavaScript đọc nếu thiếu HttpOnly. Với authentication SID, thông thường cần **cả hai**, cộng HTTPS, SameSite/CSRF và backend validation.

## 7. Lưu session record và định nghĩa “còn hiệu lực”

Một session record phía server có thể có:

```text
lookupKey: H(SID)
userId: u42
createdAt: 2026-11-29T09:00:00Z
authenticatedAt: 2026-11-29T09:00:00Z
lastQualifiedActivityAt: 2026-11-29T09:20:00Z
idleExpiresAt: 2026-11-29T09:50:00Z
absoluteExpiresAt: 2026-11-29T21:00:00Z
revoked: false
authLevel: password+mfa
rotationVersion: 3
```

Đây là ví dụ cấu trúc logic, không phải một schema bắt buộc. Có thể lưu **hash mật mã của SID** làm lookup key để giảm việc lưu bản rõ credential trong store, với điều kiện SID được sinh có entropy cao. Cần bảo vệ store, logs, backups và kết nối.

### 7.1. Một phép kiểm tra hiệu lực có nhiều điều kiện

Pseudocode:

```text
record = lookupSession(request.cookie.sid)

if record == null:
    rejectUnauthenticated()

if record.revoked:
    rejectUnauthenticated()

if now >= record.idleExpiresAt:
    rejectUnauthenticated()

if now >= record.absoluteExpiresAt:
    rejectUnauthenticated()

if accountDisabled(record.userId):
    rejectUnauthenticatedOrForbiddenByPolicy()

authorize(record.userId, requestedResource, operation)
```

**Tránh nhầm “còn session record” với “đủ quyền”.** Server có thể công nhận identity nhưng vẫn trả `403` nếu không cho truy cập một resource cụ thể.

### 7.2. Nguồn giờ và độ nhất quán

Hệ thống nhiều instances cần quản lý thời gian nhất quán, tránh clock skew và config timeout lệch. Store TTL chỉ là một lớp; với hệ thống nhạy cảm, có thể cần explicit deadline/revocation kiểm tra độc lập để xử lý replication lag hoặc eviction.

## 8. Hết hạn do không hoạt động và tuổi phiên tuyệt đối

Hai quy tắc chính:

- **Idle timeout**: nếu không có hoạt động hợp lệ trong một khoảng, phiên hết hạn.
- **Absolute timeout**: dù user vẫn hoạt động, phiên phải hết hạn hoặc yêu cầu xác thực lại sau một mốc tối đa.

Ví dụ minh họa (không phải thời hạn HTTP bắt buộc):

```text
09:00  Login R2
       idle deadline     = 09:30
       absolute deadline = 21:00

09:20  GET /account thành công, được tính là user activity
       idle deadline -> 09:50

09:55  GET /account với cookie R2
       idle deadline đã qua -> 401/reauth flow

20:55  Giả định phiên vẫn còn và user hoạt động hợp lệ
       idle deadline có thể dời, absolute deadline vẫn = 21:00

21:01  Yêu cầu sau absolute deadline
       server từ chối hoặc yêu cầu reauth theo chính sách
```

### 8.1. Polling không nhất thiết là hoạt động người dùng

Ứng dụng có thể tự động gọi `GET /notifications` mỗi 15 giây. Nếu refresh idle TTL ở mọi request, một tab để mở có thể giữ phiên sống vô hạn. Cần định nghĩa **qualified activity** hoặc cơ chế nhận biết user presence theo threat model; đồng thời dùng absolute cap.

### 8.2. Hết hạn phải được thực thi phía server

Cookie `Max-Age` không tự bắt server xóa record; JavaScript đồng hồ đếm ngược không phải kiểm soát bảo mật. Server phải kiểm tra deadline/revocation khi có request và từ chối session đã hết hạn.

## 9. Cookie expiration, session expiration và token expiration là ba đồng hồ

Giả sử server trả:

```http
Set-Cookie: __Host-sid=R2; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=604800
```

Browser có thể cố lưu cookie khoảng **7 ngày**, nhưng session store có thể áp dụng idle timeout **30 phút**, absolute timeout **12 giờ**. Browser vẫn có thể gửi SID sau 2 ngày, và server từ chối vì record đã hết hạn.

| Browser cookie | Server record/token | Hành vi đúng |
|---|---|---|
| Còn | Valid, đủ quyền | Có thể phục vụ request |
| Còn | Idle-expired | Từ chối, yêu cầu login/reauth |
| Còn | Absolute-expired | Từ chối, dù user đã poll liên tục |
| Còn | Revoked | Từ chối |
| Đã bị xóa/hết hạn | Record vẫn còn | Request thường thiếu SID |
| Còn | JWT được dùng có `exp` hết hạn | Từ chối theo token validation |
| Host/Path/SameSite không khớp | Record hợp lệ | Browser có thể không gửi SID |

### 9.1. Session cookie không phải “logout ngay khi đóng tab”

Nếu thiếu persistent expiry hữu hiệu, cookie là **session cookie** theo browser. Một số browser khôi phục session cookies sau restart/session restore; đóng tab cũng không nhất thiết kết thúc browsing session. **Không dựa vào đóng tab để thu hồi server session**.

### 9.2. Max-Age và Expires

Cookie `Max-Age` thường được tính theo **giây tương đối**; `Expires` là thời điểm tuyệt đối dạng HTTP-date GMT. Khi cả hai có mặt và Max-Age hợp lệ, **Max-Age ưu tiên** theo quy tắc cookie. `Max-Age=0` yêu cầu xóa ngay, nhưng **không revoke record tại server**.

### 9.3. Token exp nằm trong credential, không phải cookie attribute

Nếu một JWT được đặt trong cookie, token có thể có `exp` riêng. Cookie còn 7 ngày nhưng JWT hết hạn sau 15 phút thì backend phải từ chối JWT đã hết hạn. Signed JWT thường **không mã hóa payload**; đừng đưa secret/PII không cần thiết vào claims.


## 10. Gia hạn phiên: refresh TTL, refresh cookie và rotate SID là ba việc

Giả sử user đang dùng session R2 còn hợp lệ. Một request hoạt động có thể dẫn đến ba kiểu cập nhật:

1. **Refresh server idle deadline:** kéo dài thời điểm mà backend chấp nhận record.
2. **Refresh cookie expiry:** trả `Set-Cookie` mới để browser tính lại `Max-Age`/`Expires`.
3. **Rotate SID:** cấp R3 thay R2; cập nhật record và cookie, thu hồi hoặc kết thúc R2 theo policy.

Ba thao tác có thể xảy ra độc lập. Một request `Cookie: sid=R2` **không tự** thực hiện bất cứ thao tác nào ở trên theo giao thức HTTP.

### 10.1. Ví dụ sliding idle session

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as App
    participant S as Session Store
    B->>A: GET /api/me + Cookie sid=R2
    A->>S: Lookup R2; check idle/absolute/revoke
    S-->>A: Valid
    A->>S: Atomic update idle deadline theo policy
    S-->>A: Updated
    A-->>B: 200 JSON profile
    Note over B: Không có Set-Cookie mới trong response
```

Trong ví dụ này **server TTL có thể thay đổi nhưng cookie chưa được gia hạn**. Nếu cookie là persistent cookie có thời hạn ngắn hơn session, browser có thể ngừng gửi SID trước deadline của server.

### 10.2. Làm mới cookie

Nếu ứng dụng muốn làm mới cookie persistent:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Set-Cookie: __Host-sid=R2; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
Cache-Control: no-store

{"authenticated":true}
```

`Max-Age=1800` yêu cầu browser lưu cookie khoảng 30 phút tính từ lần nhận response mới. **Server vẫn phải quản lý own deadlines**. Không phụ thuộc `Max-Age` để định session authorization.

### 10.3. Đừng gia hạn vì mọi polling request

Background requests như notification refresh, analytics hoặc heartbeat có thể giữ idle session sống vô hạn nếu mọi GET đều refresh. Hãy có tiêu chí qualified activity và absolute deadline, cân nhắc ngưỡng làm mới để giảm ghi store/Set-Cookie trên mọi response.

### 10.4. Rotate SID an toàn trong nhiều tab

Browser có thể mở tab A và B cùng lúc:

```text
Tab A GET /profile gửi R2
Tab B GET /settings gửi R2
Server xử lý A, rotate R2 -> R3
Tab B vẫn đang bay với R2
Response B có thể đến SAU response A
```

Cần chiến lược khi rotate:

- Kiểm tra trạng thái transition/rotated-to và expiry.
- Có thể cho một grace window **rất ngắn, có kiểm soát** đối với request cũ nếu threat model cho phép; không chấp nhận R2 vô hạn.
- Không gửi response Set-Cookie cũ ghi đè SID mới.
- Với thao tác nhạy cảm, không bỏ authorization/revocation checks chỉ vì mong tránh `401`.
- Không xoay SID liên tục ở mọi GET nếu không có lý do.

**Không có bảo đảm HTTP rằng responses từ nhiều tabs luôn đến theo thứ tự logic.**

## 11. Hết hạn phiên: server phát hiện khi nào và phản hồi ra sao?

Có ít nhất hai cách session record hết hiệu lực:

1. **Store-driven expiry**: TTL key hết trong Redis/cache, backend lookup không còn record.
2. **Application-driven expiry**: record vẫn còn nhưng `now >= idleDeadline` hoặc `now >= absoluteDeadline`; backend chủ động từ chối.

Một số hệ thống kết hợp cả hai để dọn record và thực thi deadline. **Không chỉ kiểm tra sự tồn tại của key** nếu có revocation/absolute deadline cần được xác minh.

### 11.1. Một protected GET sau khi hết hạn

```http
GET /api/me HTTP/1.1
Host: app.example.com
Accept: application/json
Cookie: __Host-sid=R2

```

Một response API phù hợp:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Authentication required","status":401}
```

`401` ở đây nghĩa là request chưa có credentials hợp lệ theo authentication scheme/application contract. **RFC 9110 yêu cầu response `401` có trường `WWW-Authenticate` với challenge phù hợp.** Ví dụ dùng `Bearer` **chỉ khi API thực sự hỗ trợ Bearer authentication song song với session cookie**; một cookie SID không tự trở thành Bearer token. Với endpoint chỉ có login bằng cookie, cần thiết kế authentication challenge hoặc redirect/login contract thích hợp, không tự khai Bearer để đối phó cho đủ header. Không coi mọi response `401` là “cookie chắc chắn hết hạn”: session bị revoke, SID sai, không gửi cookie hoặc token validation lỗi cũng có thể dẫn đến `401`.

### 11.2. 401 khác 403

| HTTP status | Tình huống điển hình | Ứng xử client |
|---|---|---|
| **`401 Unauthorized`** | Không có identity hợp lệ hoặc cần xác thực lại | Chuyển login/reauth theo hợp đồng |
| **`403 Forbidden`** | Có identity nhưng không được thực hiện hành động trên resource | Không tự retry login vô hạn; hiển thị thiếu quyền |
| **`404 Not Found`** | Resource không tồn tại hoặc server ẩn sự tồn tại theo policy | Không suy status này nghĩa session hợp lệ |
| **`429 Too Many Requests`** | Rate limit ở login/session endpoints | Tôn trọng `Retry-After` nếu có |
| **`500/502/503/504`** | Lỗi server/gateway/availability | Không tự kết luận phiên hết hạn hoặc logout thành công |

Status là **kết quả request**, không thay điều tra cookie jar, session store và authorization.

### 11.3. Web page redirect login và API JSON

Một ứng dụng HTML có thể chọn:

```http
HTTP/1.1 303 See Other
Location: /login?next=%2Faccount
Cache-Control: no-store

```

Trong khi API thường trả `401` với body JSON/problem. Không giả định mọi browser Fetch sẽ tự phân biệt “redirect tới trang login” là lỗi xác thực: `fetch` có thể follow redirect và trả **`200` HTML login page**, khiến frontend cố parse JSON rồi lỗi. Xây API contract rõ ràng.

### 11.4. Server có nên xóa cookie đã hết phiên?

Có thể trả thêm:

```http
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

để browser ngừng gửi SID chết. Nhưng đây là **cleanup client**, không thay kiểm tra session hết hạn. Với request mang SID vô danh/không tồn tại, cần tránh logic ghi đè cookie của phiên mới do response cũ đến muộn; xử lý rotation/concurrency theo policy.

## 12. Đăng xuất: endpoint có side effect và cần thu hồi trên server

Một thao tác logout phải làm cho **SID hiện tại không còn được server chấp nhận**, đồng thời yêu cầu browser xóa credential đúng scope.

Request minh họa:

```http
POST /logout HTTP/1.1
Host: app.example.com
Origin: https://app.example.com
Cookie: __Host-sid=R2
Content-Length: 0

```

Khi xử lý, server:

1. Xác định SID hiện tại và context request.
2. Thực thi CSRF/Origin checks theo chính sách cho các session-bound actions.
3. Vô hiệu hóa session record ở backend, đảm bảo race refresh không hồi sinh.
4. Phát Set-Cookie hết hạn với cùng cookie identity/scope.
5. Trả response thích hợp và cấm cache nhạy cảm.
6. Frontend bỏ cached auth UI state, ngừng dùng session dữ liệu và chuyển sang màn hình phù hợp.

### 12.1. Response 204 cho SPA

```http
HTTP/1.1 204 No Content
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store

```

`204` không chứa response body. Frontend có thể đọc status rồi chuyển UI sang trạng thái chưa đăng nhập. **Không trả body JSON sau 204**.

### 12.2. Response 303 cho web form

```http
HTTP/1.1 303 See Other
Location: /login
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store

```

Browser có thể xử lý Set-Cookie rồi GET trang login. Redirect không tự bảo đảm session đã revoke: điều đó do server thực hiện.

### 12.3. Vì sao không GET /logout?

GET được định nghĩa là **safe method** theo HTTP semantics: không nên dùng để biểu thị hành động có tác động mà caller yêu cầu, như revoke session. Một URL `GET /logout` dễ bị kích hoạt bởi link preview, prefetch, crawler, image load hoặc trang khác, dẫn đến **logout CSRF**. Dùng POST hoặc method thay đổi trạng thái phù hợp và bảo vệ CSRF/Origin theo threat model.

### 12.4. Logout lặp lại và tính lũy đẳng nghiệp vụ

Server có thể thiết kế `POST /logout` sao cho gọi lại không khiến credential được phục hồi: **đã thu hồi vẫn là đã thu hồi**. API có thể trả `204` trong lần gọi lại hoặc `401` khi không còn phiên, theo contract. Không vì thế kết luận mọi POST đều idempotent theo mặc định.

### 12.5. Xóa UI state khác revoke server session

Một nút logout chỉ xóa `localStorage` hoặc biến `loggedIn=false` không đủ nếu backend vẫn chấp nhận SID. Tương tự, server revoke thành công nhưng browser tiếp tục giữ cookie chết có thể khiến nhiều `401` sau đó; nên kết hợp revoke và cookie deletion.

## 13. Xóa cookie đúng cách: Max-Age=0, name, Path và Domain

Để yêu cầu browser xóa cookie:

```http
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

Không chỉ gửi `Set-Cookie: sid=; Path=/` rồi nghĩ “cookie rỗng là đã xóa”: đó có thể là một cookie vẫn tồn tại với value rỗng.

### 13.1. Xóa đúng Path

Cookie ban đầu:

```http
Set-Cookie: sid=R2; Path=/app; Secure; HttpOnly
```

Lệnh xóa `Path=/` có thể **không xóa** cookie `Path=/app`:

```http
Set-Cookie: sid=; Path=/; Secure; HttpOnly; Max-Age=0
```

Phải phát lệnh cùng scope phù hợp:

```http
Set-Cookie: sid=; Path=/app; Secure; HttpOnly; Max-Age=0
```

### 13.2. Xóa đúng Domain/host-only

Cookie host-only của `app.example.com` không có Domain. Cookie có `Domain=example.com` có phạm vi khác. Hệ thống cần nhớ cấu hình đã dùng khi đặt cookie; không lấy “cứ thêm Domain=example.com” làm lệnh xóa mặc định.

### 13.3. Prefix __Host- khi xóa

Cookie tên `__Host-sid` phải tuân ràng buộc prefix ở browser hỗ trợ: **Secure, `Path=/`, không có Domain**, kể cả lệnh xóa. Nếu không, Set-Cookie xóa có thể bị browser từ chối.

### 13.4. Partitioned cookies có ngữ cảnh riêng

Với cookie `Partitioned` ở browser có hỗ trợ, partition key/context có thể ảnh hưởng cookie nào được thay/xóa. Một lệnh xóa tại một top-level site không mặc nhiên xóa những partitions khác; cần xem chính sách của client và flow cụ thể.

### 13.5. Clear-Site-Data không là nút logout “mọi thứ”

Một số browser hỗ trợ `Clear-Site-Data` để xóa loại dữ liệu được chỉ định trong phạm vi áp dụng, nhưng phạm vi xóa cookies/storage có thể **rộng hơn một SID** và hỗ trợ khác nhau. Không dùng nó thay mặc định cho revoke session + Set-Cookie đúng scope; cân nhắc tác động tới preferences/các ứng dụng cùng site nếu triển khai.

### 13.6. Javascript không được dùng để xóa SID HttpOnly

Frontend có thể gọi `POST /logout`, nhưng `document.cookie` không được xem là cách đáng tin cậy để sửa/xóa một cookie HttpOnly hiện có qua API phi-HTTP. Server phải phát `Set-Cookie` xóa, backend phải revoke.

## 14. Logout hiện tại và logout toàn bộ thiết bị

Một người dùng có thể sở hữu nhiều sessions:

```text
User u42
  R2: Laptop Chrome, created 09:00, valid
  R3: Mobile Safari, created yesterday, valid
  R4: Tablet, revoked after password reset
```

**Session ID là credential của một phiên**, không phải định danh vĩnh viễn của người dùng. Logout ở laptop không tự làm mobile logout, trừ khi ứng dụng có chính sách revoke-all.

### 14.1. Logout current session

```text
POST /logout
  -> revoke R2
  -> Set-Cookie xóa R2 trên browser hiện tại
  -> R3 không đổi, nếu policy cho phép
```

### 14.2. Logout all sessions

```text
POST /sessions/revoke-all
  -> authorize caller + reauthenticate nếu cần
  -> revoke tất cả sessions đang hiệu lực của user u42
  -> xóa cookie ở browser hiện tại
  -> các browser khác bị từ chối ở request tiếp theo
```

**Server không thể từ một response trên laptop tự điều khiển mọi cookie jar của thiết bị khác.** Nhưng nếu backend đã revoke record toàn cục, những SID kia mất khả năng được chấp nhận khi sử dụng.

### 14.3. Làm sao thu hồi mọi SID?

Có nhiều mô hình:

- Store index `userId -> active session IDs`, revoke/delete từng record.
- Dùng **session generation/version** theo user; mỗi record giữ version lúc cấp, validator từ chối nếu version cũ.
- Dùng **not-before timestamp** cho phiên sau đổi mật khẩu; các session có authenticatedAt trước mốc bị từ chối.
- Kết hợp database/account status và centralized auth checks.

Mỗi cách có trade-off về lookup, replication, clock, race và cách xóa/cập nhật. Cần đảm bảo **kết quả revoke-all nhất quán**, nhất là ở nhiều regions hoặc replicated caches.

### 14.4. Session list UI không phải nguồn xác thực tuyệt đối

Trang “Các thiết bị đang đăng nhập” có thể hiển thị User-Agent, IP gần nhất, thời điểm hoạt động, nhưng chúng là metadata quan sát được, có thể sai hoặc thay đổi. Tránh coi IP/device name là secret hoặc bằng chứng identity; bảo vệ quyền xem và thu hồi sessions.

## 15. Sự kiện bảo mật phải tác động đến phiên thế nào?

Ngoài logout do user, server có thể phải revoke hoặc yêu cầu reauth khi:

1. Password thay đổi hoặc được reset.
2. MFA được bật/tắt, khôi phục hoặc thay đổi yếu tố xác thực.
3. Phát hiện nghi ngờ chiếm tài khoản hoặc SID bị lộ.
4. Account bị khóa, quyền cao bị thu hồi, user bị xóa khỏi tenant.
5. Admin thu hồi session của nhân viên hoặc thiết bị thất lạc.
6. Refresh/remember-me credential bị phát hiện reuse ngoài policy.
7. Quy định bảo mật yêu cầu absolute session lifetime hoặc step-up.

**HTTP không tự revoke bất kỳ session nào khi password đổi.** Ứng dụng phải quyết định chính sách, thực thi ở session/token validator và thông báo thích hợp cho người dùng.

### 15.1. Đổi quyền không nên chỉ chờ session hết TTL

Nếu role/tenant permissions được snapshot trong session record, một quyền bị revoke có thể vẫn tồn tại cho đến khi session hết hạn nếu server không invalidate/recheck. Với tài nguyên quan trọng, dùng nguồn quyền đáng tin và chiến lược cập nhật/invalidate caches để giảm cửa sổ stale authorization.

### 15.2. Reauthentication không chỉ là kéo dài cookie

Một thao tác như chuyển tiền lớn có thể yêu cầu MFA mới dù session login còn hiệu lực. Backend có thể nâng `authLevel`/`authTime` sau khi xác minh và rotate SID theo chính sách. **Không tăng Max-Age một mình** rồi coi đó là reauthentication.

### 15.3. Không log SID khi điều tra sự cố

Sử dụng session correlation ID không phải secret, bản hash/tóm tắt an toàn theo chính sách hoặc request ID; tránh đưa SID, Set-Cookie, Authorization hoặc refresh token nguyên văn vào tickets/tracing.

## 16. Thu hồi phiên trong hệ thống nhiều máy chủ

Kiến trúc phổ biến:

```mermaid
flowchart LR
    B["Browser + sid=R2"] --> E["HTTPS gateway / LB"]
    E --> A1["App instance A"]
    E --> A2["App instance B"]
    A1 --> S["Shared session store / Redis"]
    A2 --> S
    S --> D["User and authorization data"]
```

Nếu session chỉ ở RAM instance A, request kế tiếp được gateway gửi tới B có thể nhận `401` dù browser vẫn mang cookie. **Sticky sessions** có thể giảm chuyển node, nhưng không tự giải quyết node failure, rolling deploy hay revocation toàn cụm.

### 16.1. Các yêu cầu tối thiểu cho store dùng chung

- Availability và failover theo mức rủi ro.
- TTL/expiry hợp lệ và có thể theo dõi.
- Atomicity cho create/rotate/revoke/refresh.
- Replication/read consistency đủ để revoke có hiệu lực.
- Bảo vệ đường truyền, secrets, dữ liệu record và logs.
- Chặn fallback “accept all sessions” khi store outage.
- Cleanup và kiểm soát capacity/eviction.

### 16.2. Redis TTL là cơ chế cleanup, không phải toàn bộ policy

Một key có thể có TTL. Nhưng nếu absolute deadline luôn phải được tuân thủ, một refresh TTL không được vượt mốc đó; và nếu account bị khóa, validator phải từ chối dù TTL còn.

Pseudocode:

```text
if session.revoked or now >= session.absoluteDeadline:
    reject
else if now >= session.idleDeadline:
    reject
else:
    if isQualifiedActivity(request):
        newIdle = min(now + idleWindow, session.absoluteDeadline)
        atomicUpdateIfStillValid(session, newIdle)
```

**Không chạy lệnh gia hạn vô điều kiện rồi mới kiểm tra revoke**; race có thể tạo lại/gia hạn session đã vô hiệu hóa.

### 16.3. Redis eviction không đồng nghĩa idle timeout

Một store có thể mất key do memory eviction, reboot, failover hoặc lỗi replication. Server khi đó **không thấy phiên hợp lệ** và thường phải yêu cầu login lại. Giám sát store health, eviction policy và latency; không báo sai “user đã idle quá lâu” khi nguyên nhân là hạ tầng.

## 17. Race giữa refresh, logout và các requests đang xử lý

Giả sử:

```text
T1: Request A tra R2, thấy valid
T2: Request B logout, revoke R2
T3: Request A cố gia hạn R2 hoặc ghi Set-Cookie R2
T4: Browser nhận responses không theo thứ tự
```

Nếu backend refresh bằng mô hình **đọc cũ → ghi lại** không kiểm tra phiên vẫn hợp lệ, nó có thể **hồi sinh R2 sau logout**. Ngoài ra một response cũ chứa Set-Cookie có thể đặt lại cookie đã bị xóa ở response logout.

### 17.1. Atomic compare-and-update

Với session store, refresh cần hành vi tương đương:

```text
atomically:
    record = load(SID)
    if record is missing/revoked/expired:
        return INVALID
    newIdleDeadline = min(now + idleWindow, record.absoluteDeadline)
    update only if version/status still matches
    return VALID
```

Các công cụ như Redis transactions/Lua scripts/conditional writes hoặc database CAS/transactions có thể hỗ trợ, tùy kiến trúc. **Không xem ví dụ pseudocode là câu lệnh Redis chạy được**; phải thiết kế locking/versioning thực tế.

### 17.2. Revocation nên có tính một chiều

Một khi SID đã revoke, request refresh cũ không được đưa trạng thái về valid. Có thể dùng tombstones/version để đảm bảo tính **monotonic** của revoke khi cần. TTL cleanup không được xóa bằng chứng revocation quá sớm nếu còn validators/caches có thể chấp nhận dữ liệu cũ.

### 17.3. Logout và request đang bay

Logout không thể quay ngược một giao dịch đã commit trước thời điểm revoke. Nếu một request nhạy cảm bắt đầu trước logout và đến bước commit sau logout, hệ thống cần xác định **consistency guarantee**: có cần recheck authorization/revoke sát commit, transaction boundary hoặc cancellation hay không.

### 17.4. Browser cookie race

Một tab có thể nhận `Set-Cookie: sid=R3` trong khi response cũ về sau lại đặt `sid=R2`. Đừng để hai phiên cùng có quyền vô hạn vì muốn xử lý race. Cần protocol rotation rõ, giới hạn grace window và test nhiều tabs/requests song song.


## 18. Login CSRF, logout CSRF và các request dùng session cookie

Cookie session thường là **ambient credential**: khi request đáp ứng URL/scope/policy, browser tự gắn SID. Một trang khác có thể cố gây ra HTTP request mà không cần đọc trực tiếp SID. Vì vậy các **endpoints thay đổi trạng thái xác thực** cũng cần threat model.

### 18.1. CSRF không chỉ là chuyển tiền

- **Login CSRF:** attacker có thể cố ép browser nạn nhân đăng nhập vào một tài khoản attacker kiểm soát, dẫn đến thao tác và dữ liệu bị trộn danh tính.
- **Logout CSRF:** attacker khiến một người bị đăng xuất ngoài ý muốn, ví dụ qua một GET endpoint có side effect.
- **Session management CSRF:** attacker cố kích hoạt thay đổi thiết bị, revoke token, cập nhật recovery options hoặc thao tác tương đương.

Dù một logout action có vẻ “chỉ giảm quyền”, nó vẫn có thể ảnh hưởng usability, quy trình làm việc và bảo mật.

### 18.2. SameSite không thay CSRF defense

Cookie `SameSite=Lax` hạn chế một số cross-site requests, nhưng:

- Lax có thể đi theo **top-level cross-site GET**; GET phải safe.
- Một sibling subdomain cùng schemeful site có thể kém tin cậy nhưng request của nó vẫn **same-site**.
- Một số browser có chính sách khác nhau với cookie **thiếu SameSite**.
- Một số flow cần `SameSite=None; Secure`.
- XSS tại cùng origin có thể gọi APIs và vượt nhiều lớp chỉ dựa vào origin.

Với unsafe methods, dùng **CSRF token** hoặc kiểm soát tương ứng theo kiến trúc, kết hợp `Origin`/`Referer`/Fetch Metadata khi thích hợp, tránh coi CORS là thay thế CSRF.

### 18.3. CSRF token và SID là hai loại giá trị

SID có thể nằm trong **HttpOnly cookie**, trong khi CSRF token được đưa tới frontend bằng HTML/JSON phù hợp để gửi lại trong header/body ở unsafe requests. Không cần bỏ HttpOnly của SID để JavaScript đọc nó.

### 18.4. Không dùng GET làm logout

Sai:

```http
GET /logout HTTP/1.1
Host: app.example.com

```

Nếu server invalidate phiên, GET này có side effect do request của user và vi phạm safe method semantics. Link preview/crawler/prefetch có thể gây logout bất ngờ. Dùng POST/endpoint có hợp đồng rõ, xử lý CSRF và xem response/status.

## 19. XSS, session hijacking và bảo vệ credential khi thu hồi

`HttpOnly` giảm khả năng script trang đọc SID trực tiếp qua `document.cookie`. Tuy nhiên một script XSS chạy cùng origin vẫn có thể khởi tạo requests có cookie được browser tự gắn và đọc những response mà origin đó được phép.

### 19.1. Không nhầm HttpOnly với bảo vệ chống mọi XSS

- Phòng DOM injection bằng escape/encoding đúng context, tránh nội dung HTML không tin cậy.
- Xem xét CSP/Trusted Types như defense in depth.
- Giới hạn API side effects, thực thi authorization server-side.
- Reauthentication/MFA cho tác vụ đặc biệt nhạy cảm.
- Rotate/revoke SID khi nghi bị lộ, nhưng không coi rotation thay việc vá XSS.

### 19.2. URL và logs không phải nơi đặt SID

Tránh:

```text
https://app.example.com/account?sid=real-session-secret
```

SID trong query có nguy cơ xuất hiện trong browser history, analytics, access logs, screenshots, browser extensions và referrers tùy chính sách. Mã phiên trong Cookie header cũng cần masking ở reverse proxy, CDN, APM và logging.

### 19.3. Cookie deletion không ngăn người đã sao chép SID

Nếu attacker có R2 trước logout, chỉ gửi `Set-Cookie: sid=; Max-Age=0` tới browser nạn nhân không buộc attacker xóa bản sao. **Server revoke hoặc validator đổi chính sách chấp nhận R2** mới thực sự vô hiệu credential trong mọi client.

### 19.4. Session binding với IP và User-Agent

IP/UA có thể là tín hiệu rủi ro, nhưng hard-binding SID vào IP dễ làm user di động bị logout khi đổi mạng, NAT/VPN hoặc load balancer. Không xem IP/UA là secret/chứng cứ identity; nếu dùng, cần chính sách risk-based và fallback hợp lệ.

## 20. SPA và API khác origin: login/logout qua Fetch + CORS

Giả sử:

```text
Frontend: https://app.example.com
API:      https://api.example.com
```

Hai host có thể **same-site nhưng cross-origin**. Một API tự quản lý session có thể đặt **host-only cookie của API** trên response HTTPS:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-apiSid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
Cache-Control: no-store
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin

{"authenticated":true}
```

### 20.1. Fetch cần credentials mode đúng

```javascript
const loginResponse = await fetch("https://api.example.com/login", {
  method: "POST",
  credentials: "include",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ username: "student", password: "demo-only" })
});

if (!loginResponse.ok) {
  throw new Error("Login chưa thành công theo API contract");
}

// Không đọc SID; hỏi server sau login.
const meResponse = await fetch("https://api.example.com/me", {
  credentials: "include",
  headers: { Accept: "application/json" }
});

if (meResponse.status === 401) {
  console.log("Phiên không hợp lệ hoặc chưa được browser gửi");
}
```

`credentials: "include"` cho phép browser xem xét credentials cross-origin. Nó **không bỏ qua** Domain/Path, Secure, SameSite, expiry, partition, privacy/third-party restrictions.

### 20.2. Browser không cho script đọc Set-Cookie response header

Trong browser Fetch:

```javascript
console.log(loginResponse.headers.get("Set-Cookie")); // thường null
```

`Set-Cookie` là **forbidden response-header name** đối với frontend script. `null` không chứng minh cookie không được xử lý; xem Network/Storage DevTools. `document.cookie` cũng không cho script đọc SID HttpOnly.

### 20.3. CORS với credentialed response

API thường cần trả `Access-Control-Allow-Origin` chính xác, không phải wildcard `*` với credentialed CORS response, và `Access-Control-Allow-Credentials: true`. CORS kiểm soát việc frontend script có thể đọc response theo web policy; **không là bằng chứng session hợp lệ, không tự chống CSRF**.

Preflight `OPTIONS` có thể cần cho JSON POST/custom headers, và thường **không mang credentials**. Thành công preflight không chứng minh actual POST đã được cho phép về quyền nghiệp vụ.

### 20.4. Logout cũng phải gửi credentials đúng

```javascript
const logoutResponse = await fetch("https://api.example.com/logout", {
  method: "POST",
  credentials: "include",
  headers: { "Content-Type": "application/json" },
  body: "{}"
});

if (logoutResponse.status === 204 || logoutResponse.ok) {
  // Xóa UI auth state; server phải revoke SID theo contract.
}
```

Nếu logout request **không mang cookie** vì credentials mode/host scope/policy, server có thể không biết session cần revoke. Response `204` chỉ đáng tin khi API contract xác định logout đã hoàn tất và backend đã thực thi; không khẳng định thành công chỉ vì frontend tự xóa UI state.

### 20.5. CORS error sau POST không chứng minh server chưa xử lý

Browser có thể gửi login/logout POST tới origin và sau đó chặn frontend đọc response vì CORS. Với logout, client có thể không biết server đã revoke chưa; với thanh toán còn nghiêm trọng hơn. Thiết kế **operation idempotency/reconciliation** và retry policy theo từng endpoint, không tự động tạo phiên mới nếu kết quả login chưa rõ.

## 21. Redirect, SSO/OIDC và phiên ứng dụng

### 21.1. Login redirect và cookie scope

Một app trả:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=R2; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

Browser có thể xử lý cookie trên 303, rồi GET `/account`. Khi follow redirect, cookie được **chọn lại cho URL đích**; không sao chép nguyên mọi Cookie header giữa các hosts.

### 21.2. Session tại identity provider khác session tại app

Một IdP như `auth.example.com` có thể giữ SID riêng, còn `app.example.com` tạo ứng dụng session sau flow OIDC/OAuth đã được xác minh. Cookie host-only của IdP **không tự gửi sang app** dù hai host cùng registrable domain.

App phải kiểm chứng `state`, PKCE/nonce khi áp dụng, redirect URI và tokens; **không chỉ dựa vào một cookie đã xuất hiện sau redirect**.

### 21.3. SameSite=Lax GET callback và POST callback

- **Cross-site top-level GET callback**: cookie `SameSite=Lax` có thể được gửi, nếu scope/policy cho phép.
- **Cross-site form POST callback**: cookie có `SameSite=Lax` tường minh thường **không đi theo**, cần flow/correlation policy phù hợp.
- **SameSite=None; Secure**: có thể dùng khi thật sự cần cross-site contexts, nhưng third-party blocking/CSRF exposure cần đánh giá.

Không dùng ngoại lệ mặc định “Lax-allowing-unsafe” ở một số browser để bảo đảm mọi OAuth POST callback.

### 21.4. Redirect method bảo vệ body credentials

`301/302` có hành vi tương thích lịch sử khi follow POST; `303` thường chuyển sang GET lấy tài nguyên kết quả; `307/308` **giữ method/body**. Một client auto-follow POST login có password tới host không tin cậy hoặc HTTP downgrade có thể làm lộ body, dù cookie có Secure/HttpOnly. Kiểm tra URI và redirect policy.

### 21.5. Logout app chưa chắc logout SSO IdP

Nếu app revoke application session nhưng IdP vẫn có SSO cookie, user có thể quay lại và đăng nhập nhanh qua IdP. **Application logout**, **IdP logout**, **federated logout** và **revoke refresh tokens** là các hành động khác nhau, phải định nghĩa theo sản phẩm/protocol.

## 22. Cache, back button và dữ liệu sau logout

Ngay cả khi server revoke session, browser có thể vẫn đang hiển thị DOM đã render trước logout hoặc dữ liệu lưu trong application state. Session revocation **không tự xóa mọi bản sao dữ liệu đã được gửi cho client**.

### 22.1. Response cá nhân cần cache policy

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","displayName":"Student"}
```

`private` ngăn shared caches lưu theo quy tắc; `no-store` chỉ thị cache không lưu response/request liên quan. Một request có `Cookie` hoặc response có `Set-Cookie` **không tự làm mọi response tuyệt đối uncacheable**.

### 22.2. Back button khác việc server cho phép truy cập lại

Sau logout, user nhấn Back có thể vẫn nhìn thấy nội dung cũ do browser history/UI/back-forward cache tùy browser và chính sách. Đây **không chứng minh session còn hợp lệ**. Bảo vệ nội dung và UX bằng cache policy phù hợp, xóa sensitive in-memory state khi logout, revalidate khi trang được khôi phục nếu cần, và luôn xác minh server ở những request mới.

### 22.3. CDN shared cache là một threat riêng

Không để CDN trả representation tài khoản của user A cho user B chỉ vì cache key dựa trên `/account`. Cần xem `Cache-Control`, `Vary`, `Authorization`, Cookie-dependent response và cấu hình CDN cụ thể; server authorization vẫn là bắt buộc.

### 22.4. Cookie Max-Age không là Cache-Control max-age

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
Set-Cookie: locale=vi; Path=/; Max-Age=2592000

```

`Cache-Control: max-age=60` mô tả freshness của HTTP response khoảng 1 phút; `Set-Cookie: Max-Age=2592000` mô tả tuổi cookie khoảng 30 ngày. Chúng **không làm mới TTL của server-side session**.

## 23. Content negotiation và cookies không nhạy cảm

Một website có thể dùng preference cookie `locale=vi` và `Accept-Language` để chọn representation:

```http
GET /help HTTP/1.1
Host: app.example.com
Accept-Language: en-US,en;q=0.8
Cookie: locale=vi; __Host-sid=R2

```

Một response ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Hướng dẫn tiếng Việt</body></html>
```

Server có thể ưu tiên locale cookie theo contract, **HTTP không bắt buộc thứ tự ưu tiên chung**. Cookie preference không phải SID; có thể không HttpOnly nếu frontend cần sửa nó. `Vary: Cookie` có thể gây nhiều cache variants nếu mỗi user có SID khác nhau; cân nhắc URI theo ngôn ngữ hoặc cache key riêng cho dữ liệu công khai.

## 24. HTTP/1.1, HTTP/2, HTTP/3 không quy định thời hạn session app

| Giao thức | Cơ chế vận chuyển | Quan hệ với session |
|---|---|---|
| **HTTP/1.1** | Start-line, headers, body; TCP connection có thể tái sử dụng | SID được gửi theo request Cookie |
| **HTTP/2** | Frames/streams, multiplexing trên TCP trong triển khai web HTTPS | Không gắn user auth vào một stream |
| **HTTP/3** | HTTP messages trên QUIC | QUIC connection ID không là SID |
| **HTTPS/TLS** | Mã hóa/xác thực kết nối thích hợp | Bảo vệ transport, không quyết định server session expiry |

Mô tả request HTTP/2:

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /api/me
cookie = __Host-sid=R2
```

Browser có thể mở connection mới mà vẫn giữ cookie jar; hoặc connection cũ vẫn mở nhưng cookie đã hết hạn/revoke. **Không giữ user logged in chỉ vì socket còn sống**, cũng không coi socket reset là logout.

### 24.1. Status HTTP và lỗi transport

| Hiện tượng | Có status HTTP? | Điều cần kiểm tra |
|---|---|---|
| `401` | Có | Credential thiếu/sai/hết hiệu lực hoặc cần xác thực |
| `403` | Có | User đã xác định nhưng thiếu quyền |
| `400` | Có | Request/cookie syntax hoặc contract lỗi |
| `429` | Có | Rate limit login/session endpoints |
| `431` | Có | Header quá lớn, có thể do quá nhiều cookies |
| `502`/`503`/`504` | Có | Gateway/server/store availability; origin có thể đã xử lý |
| DNS failure | Không | Host resolution |
| TLS certificate/handshake failure | Thường chưa có HTTP response tin cậy | Certificate/trust/connection |
| TCP reset hoặc QUIC transport error | Có thể không | Transport timeout/reset, không suy status |
| Browser CORS error | Có thể server đã trả HTTP response | Kiểm tra Network, credentials, CORS headers |

### 24.2. Retry session operations và không chắc chắn kết quả

Nếu `POST /logout` timeout **sau khi** server đã revoke, browser không biết revoke đã xảy ra chưa. Server nên thiết kế logout có hiệu ứng an toàn khi lặp lại và client có thể kiểm tra trạng thái bằng một protected GET phù hợp, nhưng **không gửi SID thật ra telemetry để đối soát**.

### 24.3. SID không là idempotency key cho nghiệp vụ

```mermaid
sequenceDiagram
    participant C as Client
    participant A as App
    participant D as Database
    C->>A: POST /orders + sid=R2
    A->>D: Commit order O-101
    D-->>A: Thành công
    A--xC: Response bị mất
    C->>A: Retry POST cùng sid=R2
    A->>D: Có thể tạo order O-102
```

SID xác định caller, không xác định một operation duy nhất. Cần contract `Idempotency-Key` nếu có, unique constraints và đối soát kết quả trước retry unsafe operations.

## 25. Jakarta Servlet: tạo, kiểm tra và invalidate HttpSession

Với Jakarta Servlet, `HttpSession` cho phép framework/container quản lý server-side session và thường tự phát session cookie như `JSESSIONID`. Mẫu dưới đây **chỉ gọi afterVerifiedLogin sau khi credential đã được xác minh bởi authentication service**; không tự thực hiện password check hay authorization production.

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

public final class SessionLifecycle {
    private SessionLifecycle() {}

    public static void afterVerifiedLogin(
            HttpServletRequest request,
            HttpServletResponse response,
            String verifiedUserId) {
        // Không nâng cấp SID vô danh cũ thành authenticated SID.
        HttpSession previous = request.getSession(false);
        if (previous != null) {
            previous.invalidate();
        }

        HttpSession session = request.getSession(true);
        session.setAttribute("userId", verifiedUserId);
        session.setAttribute(
                "absoluteExpiresAtMillis",
                System.currentTimeMillis() + 12L * 60 * 60 * 1000);
        session.setMaxInactiveInterval(30 * 60); // Giây, 30 phút.

        response.setHeader("Cache-Control", "no-store");
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }

    public static void protectedGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(false);

        if (session == null
                || !(session.getAttribute("userId") instanceof String)) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        Long absoluteDeadline =
                (Long) session.getAttribute("absoluteExpiresAtMillis");

        if (absoluteDeadline == null
                || System.currentTimeMillis() >= absoluteDeadline) {
            session.invalidate();
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        // Bổ sung tenant/resource-level authorization tại đây.
        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write("Authenticated request accepted");
    }

    public static void logout(
            HttpServletRequest request,
            HttpServletResponse response) {
        // Caller phải vượt CSRF/Origin controls phù hợp trước khi vào đây.
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }

        // Xóa cookie JSESSIONID theo path/domain container thật đang dùng.
        // invalidate() KHÔNG được giả định luôn xóa cookie ở mọi container.
        response.setHeader("Cache-Control", "no-store");
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }
}
```

### 25.1. Đọc code đúng phạm vi

- `getSession(false)` **không tạo** session mới khi chỉ muốn kiểm tra.
- `getSession(true)` tạo session nếu chưa tồn tại, sau khi login được xác minh.
- `previous.invalidate()` giúp ngăn dùng anonymous/pre-login session ID cũ.
- `setMaxInactiveInterval(int)` dùng **giây**.
- Ví dụ lưu absolute deadline thủ công vì idle timeout của container **không tự thay** absolute timeout.
- `sendError(401)` là minh họa phổ biến của cookie-session app; nếu tuân thủ HTTP authentication challenge, cần `WWW-Authenticate` thích hợp theo scheme. Không coi đây là implementation hoàn chỉnh của auth protocol.
- Logout cần bảo vệ CSRF và xóa browser cookie theo cấu hình container, không chỉ `invalidate()`.
- Đoạn code **chưa có authorization chi tiết**, input validation, rate limiting, distributed store hoặc xử lý session race; đây là helper bài học, không phải production-ready.

### 25.2. Một hướng khác: changeSessionId()

Servlet cung cấp `request.changeSessionId()` để đổi session ID của session hiện hữu khi cần, tránh fixation. Nếu giữ state từ phiên vô danh, phải kiểm tra không giữ thông tin pre-auth không đáng tin rồi mới chuyển trạng thái. Không dùng cả invalidate và changeSessionId trên cùng một invalidated session.

### 25.3. Cấu hình session cookie qua container

Ví dụ phần `session-config` trong `web.xml`:

```xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
        <path>/</path>
    </cookie-config>
</session-config>
```

`session-timeout` trong cấu hình này tính **phút**; `setMaxInactiveInterval` tính giây. `SameSite`, cookie name/Path, reverse-proxy scheme và distributed-store integration phụ thuộc container/framework. **Không tự phát thêm cookie `JSESSIONID` trùng với container**.

### 25.4. Xóa cookie container phải xét context path

Một app triển khai dưới `/portal` có thể được container đặt session cookie với `Path=/portal`. Lệnh xóa `Path=/` có thể không xóa bản đó. Để logout chuẩn, lấy chính sách cookie của container làm nguồn tham chiếu; thu hồi session ở store trước khi phát Set-Cookie xóa đúng Path/Domain.


## 26. Java 11+ HttpClient: cookie jar ở client không phải session store

Một HTTP client Java có thể nhận `Set-Cookie` và gửi `Cookie` với `CookieManager`. Nhưng **trạng thái phiên và quyết định đăng xuất vẫn ở server**; client cookie jar không xác minh identity.

```java
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class SessionLifecycleClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        CookieManager jar = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient client = HttpClient.newBuilder()
                .cookieHandler(jar)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest login = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/login"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"username\":\"student\",\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResult = client.send(
                login,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("Login status: " + loginResult.statusCode());
        // Không in Set-Cookie hoặc SID thật.

        if (loginResult.statusCode() != 200
                && loginResult.statusCode() != 204
                && loginResult.statusCode() != 303) {
            return;
        }

        HttpRequest profile = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/api/me"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<String> profileResult = client.send(
                profile,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        System.out.println("Profile status: " + profileResult.statusCode());

        HttpRequest logout = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/logout"))
                .timeout(Duration.ofSeconds(10))
                .POST(HttpRequest.BodyPublishers.noBody())
                .build();

        // Chỉ chạy logout khi endpoint lab cho phép và đã đáp ứng CSRF policy.
        HttpResponse<Void> logoutResult = client.send(
                logout, HttpResponse.BodyHandlers.discarding());
        System.out.println("Logout status: " + logoutResult.statusCode());

        HttpResponse<Void> afterLogout = client.send(
                profile, HttpResponse.BodyHandlers.discarding());
        System.out.println("After logout: " + afterLogout.statusCode());
    }
}
```

### 26.1. Phạm vi của ví dụ

- `https://app.example.com` chỉ là URL cú pháp; **không khẳng định endpoints tồn tại**.
- `CookieManager` là **client-side** cookie jar, không phải server session record.
- Java HTTP client **không mô phỏng toàn bộ** SameSite/third-party blocking/partitioning của browser.
- `Redirect.NEVER` giúp quan sát response `303` thay vì tự follow.
- `IOException` có thể xảy ra trước HTTP response, khi đó **không có status**.
- Lệnh logout trong ví dụ chỉ phù hợp **lab đã cho phép** và API có CSRF/authentication contract đáp ứng. Không bỏ CSRF checks chỉ để thử nhanh.
- `401` sau logout là một kết quả hợp lý cho protected endpoint; một số app redirect login hoặc có contract khác.
- Nếu login chưa được server persist, client vẫn có thể nhận Set-Cookie nhưng protected request fail; phải phân biệt lỗi store và cookie.

### 26.2. Java SecureRandom cho session IDs

Nếu **tự xây** session manager thay vì dùng container/framework, nguồn SID có thể là:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class SidGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    public static String newSid() {
        byte[] raw = new byte[32]; // 256 bit nguồn ngẫu nhiên.
        RANDOM.nextBytes(raw);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(raw);
    }
}
```

**Không log giá trị SID** và không tự xây session management production nếu thư viện/framework đáng tin đã cung cấp chức năng tương đương. Cần thêm lưu store, expiry, revoke, collision handling, rotation, locking và authorization, chứ không chỉ sinh chuỗi ngẫu nhiên.

## 27. Thực hành cURL: quan sát tạo phiên, gửi lại và logout

Các URL dưới đây minh họa cú pháp trên **lab được cấp quyền**. Không dùng SID hoặc password thật trong dòng lệnh/log/tệp jar chia sẻ.

### 27.1. Đọc response headers

```bash
curl -i 'https://app.example.com/login'
```

`-i` in status/headers/body; kiểm tra `Set-Cookie`, `Location`, `Cache-Control` và status. GET login **không nhất thiết** tạo một phiên.

### 27.2. Đăng nhập và lưu cookie jar

```bash
curl -i \
  --cookie-jar lifecycle-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"student","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` thường dùng POST. `--cookie-jar` ghi các cookies được cURL chấp nhận. **Credential thật trên command line có thể lộ qua history/process list**; chỉ dùng dữ liệu demo.

### 27.3. Kiểm tra protected resource

```bash
curl -i \
  --cookie lifecycle-lab.txt \
  'https://app.example.com/api/me'
```

Nếu request mang cookie mà server trả `401`, nguyên nhân có thể là session store không có record, expiry/revocation, parser hoặc backend routing; **không tự kết luận cURL không gửi cookie**.

### 27.4. Cho cookie jar nhận cập nhật mới

```bash
curl -i \
  --cookie lifecycle-lab.txt \
  --cookie-jar lifecycle-lab.txt \
  'https://app.example.com/api/me'
```

Nếu server phát `Set-Cookie` refresh/rotate, jar output giúp cập nhật state. Nếu chỉ kéo dài TTL session store và **không** có Set-Cookie, file jar có thể không đổi.

### 27.5. Gửi logout

```bash
curl -i \
  --cookie lifecycle-lab.txt \
  --cookie-jar lifecycle-lab.txt \
  -X POST \
  'https://app.example.com/logout'
```

API thực có thể yêu cầu body/CSRF token/Origin headers. `-X POST` tự nó **không** chứng minh request đủ điều kiện hoặc server đã revoke. Hãy kiểm tra status và backend state bằng công cụ được cấp quyền.

### 27.6. Xác minh sau logout

```bash
curl -i \
  --cookie lifecycle-lab.txt \
  'https://app.example.com/api/me'
```

Protected endpoint không nên tiếp tục cho phép credential đã revoke. Nếu vẫn thành công, kiểm tra **server store invalidation**, remember-me/token auto-login hoặc môi trường lab, không chỉ kiểm tra jar đã xóa tên cookie chưa.

### 27.7. Giới hạn của cURL

cURL không có cùng browser top-level site/iframe/Fetch credentials model và không áp dụng CORS như browser. Nó không nhất thiết tái hiện SameSite, cookie partition, browser session restore hoặc third-party blocking. Không dùng `curl -v` raw output để chia sẻ lỗi vì có thể in Cookie/Set-Cookie/Authorization.

Trên Windows PowerShell 5.1, `curl` có thể là alias; dùng `curl.exe` khi cần cURL thật. Dấu `\` nối dòng trong ví dụ là cú pháp shell Unix.

## 28. Browser DevTools: quan sát đúng hai nơi trạng thái

Browser chỉ cho thấy **cookie của client** và HTTP traffic; nó không tự cho thấy đầy đủ session record trong Redis/DB.

### 28.1. Quy trình 12 bước

1. Mở **Network** trước login; giữ log qua redirect nếu cần.
2. Chọn `POST /login`, đọc status và response `Set-Cookie`.
3. Kiểm tra cookie có `Secure`, `HttpOnly`, `SameSite`, Domain/Path, Max-Age/Expires không.
4. Xem browser **đã chấp nhận** Set-Cookie chưa; blocked reason ở Network/Issues.
5. Mở **Application/Storage → Cookies** để xem cookie jar và scope.
6. Chọn `GET /api/me`/`GET /account`, kiểm tra **request Cookie** có tên SID hay không.
7. Nếu thiếu Cookie, xem URL scheme/host/path, SameSite/partition, expiry và Fetch credentials.
8. Nếu Cookie có nhưng `401`, kiểm tra backend store/TTL/revoke/session rotation bằng công cụ được phép.
9. Nếu `403`, xác minh quyền với resource, không sửa cookie để “vượt quyền”.
10. Khi logout, quan sát response `Set-Cookie` xóa và request tiếp theo có được backend từ chối không.
11. Kiểm tra nhiều tabs/redirects để phát hiện response cũ đặt lại SID đã bị xóa.
12. Che SID, password/token trong HAR, screenshot, logs và bug reports.

### 28.2. document.cookie không phải phép kiểm tra session

`HttpOnly` khiến JavaScript không đọc được SID bằng `document.cookie`, nhưng browser vẫn có thể gửi Cookie request. `response.headers.get("Set-Cookie")` trong browser Fetch thường là `null` vì response header bị lọc khỏi script. **Đừng bỏ HttpOnly hoặc expose SID qua JSON chỉ để debug**.

### 28.3. Cookie còn nhưng session đã revoke

Ví dụ browser Storage vẫn hiển thị `__Host-sid` và request vẫn gửi nó, nhưng backend trả `401`. Đây có thể là dấu hiệu **revocation hoạt động đúng**; lỗi còn lại là cleanup cookie/UX. Không nhầm “cookie tồn tại” với “session còn valid”.

## 29. Ma trận kiểm thử vòng đời phiên

Dùng **account giả và SID không có quyền trên hệ thống thật**, mô phỏng thời gian ngắn trong môi trường lab có thể cấu hình timeout. Mỗi test cần xác định rõ **HTTP outcome và backend session state**.

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| T1 | GET công khai khi chưa login | Không tự tạo authenticated session |
| T2 | Login sai password | Không tạo authenticated SID |
| T3 | Login thành công | Tạo record + cấp SID mới |
| T4 | Trước login có anonymous SID A | Sau login dùng SID khác A |
| T5 | Request protected với SID hợp lệ | Server xác minh và trả nội dung đúng quyền |
| T6 | Request protected thiếu SID | `401` hoặc auth flow theo contract |
| T7 | Client gửi SID tự tạo | Server từ chối |
| T8 | Cookie hết hạn nhưng backend record vẫn còn | Browser thường không gửi cookie |
| T9 | Cookie còn nhưng server idle timeout | Server từ chối |
| T10 | User hoạt động gần idle deadline | TTL chỉ gia hạn nếu qualified activity |
| T11 | Background poll liên tục | Không tự vượt absolute deadline |
| T12 | Absolute deadline đã qua | Server từ chối dù cookie còn |
| T13 | Logout hiện tại | R2 bị revoke và cookie xóa đúng scope |
| T14 | Lặp lại logout | Không hồi sinh phiên |
| T15 | Dùng SID cũ ở client khác sau logout | Bị từ chối |
| T16 | Logout-all với R2/R3 nhiều thiết bị | Mọi SID bị revoke theo policy |
| T17 | Đổi password | Thu hồi/step-up theo security policy đã định |
| T18 | Refresh chạy song song logout | Session không bị hồi sinh |
| T19 | Hai tab cùng được rotate SID | Không giữ vô hạn hai SID và không ghi đè sai |
| T20 | Node A/B sau login | Cùng validate session store nếu dùng shared store |
| T21 | Session store outage | Fail closed, không chấp nhận SID tùy tiện |
| T22 | Same-site API cross-origin | Credentials/CORS và cookie host đúng |
| T23 | POST logout bị CSRF | Request trái phép bị chặn theo policy |
| T24 | Sau logout, bấm Back | Không dùng nội dung cũ làm quyền truy cập server |
| T25 | POST giao dịch có `504` | Đối soát trước retry, không tạo trùng |
| T26 | Request sau revoke trả `403` cho resource khác | Phân biệt authn và authz, kiểm tra contract |

### 29.1. Thí nghiệm timeout an toàn

Trong lab, đặt idle timeout ngắn, ví dụ 30 giây và absolute cap 90 giây. Tạo session test, kiểm tra hoạt động ở giây 20, sau đó thử lại ở giây 35 và giây 95. Kết quả cụ thể phụ thuộc quy tắc **qualified activity**, clock và session store; không dùng bài test như một khẳng định mọi app phải có các con số này.

### 29.2. Đo hiệu quả logout đúng cách

Không chỉ nhìn browser đã xóa cookie. Hãy thử dùng **một SID giả lập đã được cấp trong lab** từ một HTTP client khác sau server-side revoke, xem protected endpoint có từ chối không. Không thực hiện điều này trên account/credential thật ngoài phạm vi cấp quyền.

### 29.3. Race test không dùng production credentials

Tạo concurrent refresh/logout requests trong lab có trace IDs đã redact. Mục tiêu là chứng minh rằng **một khi revoke đã commit, refresh đến muộn không thể cấp lại quyền**. Hạn chế logging của SID.

## 30. Bảng chẩn đoán lỗi tạo, hết hạn, logout và revoke

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Login thành công nhưng request sau `401` | Cookie không lưu/gửi hoặc record chưa persist | Network Set-Cookie/Cookie, store write |
| Login sai nhưng vẫn authenticated | Giữ session cũ hoặc auth failure flow sai | Kiểm tra transition/rotation |
| User login bằng SID cũ attacker biết | Session fixation | Rotate SID khi login/nâng quyền |
| SID dễ đoán | Timestamp/counter/Random | Dùng CSPRNG, đủ entropy |
| Cookie có nhưng `401` sau 30 phút | Server idle timeout | Session TTL và qualified activity |
| Cookie còn 7 ngày nhưng session hết sau 12 giờ | Absolute expiry server | Đây có thể là chính sách đúng |
| Tab mở cả ngày không hết session | Background polling refresh TTL | Absolute cap và activity policy |
| Browser mất cookie nhưng Redis record còn | Hai lifetime độc lập | Cleanup/store TTL |
| Session bị mất khi deploy | Process RAM store | Shared/durable store hoặc auth flow |
| Một node chấp nhận, node kia từ chối | Session store chưa chia sẻ/config lệch | Shared store, clock và routing |
| Redis memory pressure làm logout hàng loạt | Session keys bị eviction | Capacity/eviction monitoring |
| Logout xong API vẫn `200` | Revoke chưa hiệu lực, caching hoặc re-login | Validator, revoke propagation, cache |
| Cookie vẫn được gửi sau logout | Xóa sai Path/Domain, browser chưa nhận response | Set-Cookie scope, blocked reason |
| JavaScript xóa SID HttpOnly thất bại | Cookie API phi-HTTP không được sửa HttpOnly | Server logout response |
| Login ngay lại sau logout | Remember-me/IdP refresh credential còn | Phân biệt app logout và federated logout |
| Logout mọi thiết bị không hiệu lực trên mobile | Thiếu revoke-all/global version | Session index/generation |
| Request refresh làm SID hợp lệ lại | Race refresh/revoke không atomic | CAS/transaction/tombstone |
| Đổi role mà quyền cũ vẫn dùng | Session chứa quyền stale | Authorization source, invalidation |
| Authenticated user nhận `403` | Thiếu quyền resource/tenant | Kiểm tra authorization |
| Anonymous user nhận `401` | Thiếu credential | Auth flow phù hợp |
| Login POST nhận CORS error | CORS response không đọc được; server có thể đã xử lý | Network, credentials, origin |
| Cross-origin API thiếu SID | Host-only scope hoặc credentials mode | API-owned cookie/BFF, include |
| `SameSite=Lax` callback POST không có cookie | Cross-site POST không thuộc Lax exception | Flow/correlation state |
| CDN cho thấy profile user khác | Shared cache policy/key sai | Private/no-store, authz |
| Bấm Back vẫn thấy trang cũ | DOM/history/BFCache | Revalidate khi cần, server authz |
| `504` sau POST rồi retry tạo hai đơn | SID không là operation key | Idempotency/reconciliation |
| Browser JS không đọc được SID | HttpOnly hoạt động | Không gỡ HttpOnly |
| Browser JS không đọc Set-Cookie | Forbidden response header | DevTools Network/Storage |
| Cookie `__Host-sid` bị từ chối khi xóa | Lệnh xóa thiếu Secure/Path=/ hoặc có Domain | Giữ prefix constraints |
| User luôn `401` ở môi trường staging | Cookie Secure bị chặn trên HTTP | HTTPS/TLS/certificate và proxy |
| Proxy mất Secure flag khi TLS termination | Backend suy scheme từ hop HTTP | Secure config/trusted proxy headers |
| Client timeout không có status | DNS/TLS/TCP/QUIC error | Điều tra transport, không gán `500` |

### 30.1. Checklist root-cause theo đúng chuỗi

1. **Method/URL nào** đã tạo, gia hạn, logout hoặc dùng session?
2. Response Set-Cookie được nhận từ host/scheme nào?
3. Browser đã lưu cookie chưa; scope, expiry, flags đúng không?
4. Request kế tiếp có Cookie không; nếu thiếu, điều kiện nào chặn?
5. Nếu có Cookie, backend đã chọn đúng name/value và parse đúng duplicate names chưa?
6. Store record có tồn tại không và có trên instance hiện tại không?
7. Record còn idle/absolute deadline, authLevel và account status không?
8. Có revoke flag, session version, global not-before timestamp hay rotation state không?
9. Backend có kiểm tra quyền với resource không?
10. Nếu logout, revoke được commit trước response thành công chưa?
11. Nếu nhiều tabs/nodes, có stale read hoặc refresh đến muộn hồi sinh phiên không?
12. Cookie deletion có đúng name/Domain/Path/prefix/partition không?
13. Nếu SSO/remember-me, có credential khác tự đăng nhập lại không?
14. Nếu response cá nhân, cache policy/Cache-Control/Vary/CDN có đúng không?
15. Nếu request cross-origin, credentials/CORS/SameSite có phù hợp không?
16. Nếu gateway/transport lỗi, có HTTP status không; operation đã commit chưa?
17. Chỉ lưu **metadata và correlation ID đã redact**, không log SID/token thật.

## 31. Câu hỏi tự kiểm tra

**Câu 1.** Cookie session và server-side session có phải cùng thứ không?

*Đáp án:* Không. Một cái là thời hạn lưu cookie theo browser, một cái là record xác thực backend quản lý.

**Câu 2.** Có `Cookie: sid=R2` là đã xác thực chưa?

*Đáp án:* Chưa chắc. Server phải lookup, kiểm tra expiry/revocation/identity và quyền.

**Câu 3.** Vì sao không tạo SID từ user ID + timestamp?

*Đáp án:* Dễ đoán và thiếu entropy; SID thường là bearer credential cần CSPRNG.

**Câu 4.** Có nên tạo server session ở mọi GET public không?

*Đáp án:* Không mặc định; tạo khi nghiệp vụ cần và tránh tăng store/cookie vô ích.

**Câu 5.** SID vô danh có nên giữ nguyên sau login không?

*Đáp án:* Không. Nên regenerate/rotate để ngăn session fixation.

**Câu 6.** Authentication success và authorization success có giống nhau không?

*Đáp án:* Không. Có identity vẫn cần kiểm tra quyền từng resource/operation.

**Câu 7.** Cookie Max-Age=604800 làm server phải chấp nhận SID 7 ngày không?

*Đáp án:* Không. Backend TTL/absolute deadline/revocation độc lập.

**Câu 8.** Session cookie có chắc xóa khi đóng một tab không?

*Đáp án:* Không. Browsing session/session restore phụ thuộc browser.

**Câu 9.** Idle timeout và absolute timeout khác nhau thế nào?

*Đáp án:* Idle dựa trên hoạt động được công nhận; absolute là mốc tối đa dù tiếp tục hoạt động.

**Câu 10.** Một GET mang SID có tự kéo dài server session không?

*Đáp án:* Không. Backend phải thực hiện refresh theo policy.

**Câu 11.** Refresh Redis TTL có tự gia hạn cookie Max-Age không?

*Đáp án:* Không; cần response Set-Cookie mới nếu muốn renew cookie persistent.

**Câu 12.** Rotate SID có giống refresh TTL không?

*Đáp án:* Không. Rotate thay credential; refresh thay deadline.

**Câu 13.** Vì sao background polling có thể làm idle timeout vô dụng?

*Đáp án:* Nếu mọi poll được tính là activity, phiên không bao giờ idle; cần qualified activity/absolute cap.

**Câu 14.** Tại sao logout phải revoke trên server?

*Đáp án:* Để SID không còn hợp lệ dù đã bị sao chép ở client khác.

**Câu 15.** Chỉ xóa cookie trên browser có logout mọi thiết bị không?

*Đáp án:* Không. Cần backend revoke-all theo user.

**Câu 16.** `Set-Cookie: sid=; Path=/` chắc xóa cookie không?

*Đáp án:* Không. Giá trị rỗng chưa phải expiry; cần `Max-Age=0`/Expires quá khứ và đúng scope.

**Câu 17.** Xóa `Path=/` có chắc xóa cookie `Path=/app` không?

*Đáp án:* Không. Scope Path cần khớp cookie đã lưu.

**Câu 18.** Prefix `__Host-` yêu cầu gì khi xóa?

*Đáp án:* Có Secure, Path=/, không Domain trên Set-Cookie ở browser hỗ trợ.

**Câu 19.** Frontend có thể xóa SID HttpOnly bằng document.cookie tin cậy không?

*Đáp án:* Không. Nên gọi endpoint logout và để server phát Set-Cookie xóa.

**Câu 20.** Vì sao không dùng GET /logout?

*Đáp án:* Logout là state-changing action; GET cần safe, dễ bị link preview/prefetch/logout CSRF kích hoạt.

**Câu 21.** Logout gọi lại có nên làm phiên sống trở lại không?

*Đáp án:* Không. Revoke phải một chiều; repeated logout không hồi sinh credential.

**Câu 22.** Nếu logout trả 204, response có body JSON không?

*Đáp án:* Không. `204 No Content` không có response body.

**Câu 23.** Logout tại app có tự logout IdP OIDC không?

*Đáp án:* Không. Application logout, IdP logout và federated logout là các flows riêng.

**Câu 24.** Password reset có tự revoke sessions do HTTP không?

*Đáp án:* Không. App phải thực hiện security policy và validator tương ứng.

**Câu 25.** Khi dùng nhiều instances lưu local RAM, vì sao request sang node khác `401`?

*Đáp án:* Node khác không có record; cần shared store/replication hoặc routing phù hợp.

**Câu 26.** Sticky routing có bảo đảm không mất session khi node chết không?

*Đáp án:* Không. State local process vẫn có thể mất khi failover.

**Câu 27.** Tại sao refresh và logout cần coordination?

*Đáp án:* Tránh request refresh đọc record cũ rồi ghi lại thành valid sau revoke.

**Câu 28.** Logout có tự hủy một database transaction đã commit trước đó không?

*Đáp án:* Không. Cần xác định consistency/transaction checks cho operations đang bay.

**Câu 29.** Cookie Secure và HttpOnly có đủ chống CSRF không?

*Đáp án:* Không. Browser vẫn có thể tự gửi credentials; cần SameSite/CSRF/Origin controls phù hợp.

**Câu 30.** Script XSS có thể phát request dù không đọc được SID HttpOnly không?

*Đáp án:* Có. Browser có thể tự gắn cookie vào request do script khởi tạo.

**Câu 31.** SPA gọi API sibling khác origin muốn browser gửi API cookie cần gì?

*Đáp án:* Cookie thuộc đúng API host/scope, Fetch credentials include và các cookie/security policies cho phép.

**Câu 32.** CORS error sau logout POST có chứng minh backend không revoke không?

*Đáp án:* Không. Server có thể đã xử lý nhưng browser không được đọc response.

**Câu 33.** `401` và `403` khác gì trong vòng đời phiên?

*Đáp án:* 401 thường là chưa có credential hợp lệ; 403 là đã xác định caller nhưng không có quyền.

**Câu 34.** Session store outage có nên cho phép SID hợp lệ theo cache đoán không?

*Đáp án:* Không tùy tiện. Thiết kế fail-closed và rõ consistency/threat model.

**Câu 35.** Java `request.getSession(false)` có tạo session mới không?

*Đáp án:* Không. Nó trả null nếu không có session hiện hữu.

**Câu 36.** `setMaxInactiveInterval(1800)` dùng đơn vị nào?

*Đáp án:* Giây; 1.800 giây = 30 phút.

**Câu 37.** Cookie có trong browser Storage nhưng backend `401`, có thể là hành vi đúng không?

*Đáp án:* Có. SID đã expired/revoked hoặc không tồn tại; cookie tồn tại không chứng minh auth.

**Câu 38.** QUIC connection ID có thể dùng thay SID login không?

*Đáp án:* Không. Session identity thuộc ứng dụng, không thuộc connection ID.

**Câu 39.** Cookie Max-Age có phải Cache-Control max-age không?

*Đáp án:* Không. Cookie storage, HTTP response freshness và server session TTL khác nhau.

**Câu 40.** POST tạo đơn timeout rồi retry với cùng SID có bảo đảm không trùng đơn không?

*Đáp án:* Không. Cần idempotency key/operation reconciliation và constraints.

## 32. Ghi nhớ để áp dụng

**Tạo session** chỉ sau khi có nghiệp vụ cần state; **tạo authenticated session** sau khi credentials được xác minh và SID đã được sinh/rotate an toàn. Browser chỉ giữ opaque SID trong cookie phù hợp; backend sở hữu record, expiry, revocation và authorization. Một request Cookie có SID không bao giờ đủ để cấp quyền mà không kiểm tra server.

**Hết hạn** có nhiều lớp: cookie Max-Age/Expires ở browser, idle/absolute deadline ở server, token `exp` và security revocation. Các vòng đời không tự gia hạn hay xóa lẫn nhau. Với session quan trọng, cần absolute cap, qualified activity và policy xử lý nhiều tabs/request races.

**Logout** là state-changing operation: dùng method thích hợp (thường POST), bảo vệ CSRF, **revoke SID ở backend**, phát `Set-Cookie` hết hạn với đúng name/Path/Domain/partition/prefix và dọn auth UI state. Logout current session khác revoke-all, khác IdP/federated logout. Revoke phải không bị request refresh đến muộn hồi sinh.

**Ở hệ thống phân tán**, cần session store/replication/atomicity và thiết kế fail-closed; không tin sticky routing là bảo đảm. Trong mọi request, xác minh phiên và quyền; trên lỗi `401`/`403`, CORS/`502`/`504` hay DNS/TLS, phân loại theo tầng, không đoán tất cả là cookie expired. SID không là idempotency key của POST nghiệp vụ.

Quy trình debug hữu ích nhất là **request method/URL → Set-Cookie response → browser jar/blocked reason → Cookie request → session lookup → idle/absolute/revoke → authorization → status/body/redirect/cache**; chỉ ghi metadata đã redact, không log SID thật. Từ đây có thể phân tích một hệ thống đăng nhập/đăng xuất như toàn bộ hành trình HTTP request–response, thay vì chỉ nhìn thấy hoặc không thấy cookie.

### Tài liệu chuẩn và nguồn tham khảo

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): Set-Cookie/Cookie, Domain/Path, Max-Age/Expires, Secure/HttpOnly.
- [HTTPbis — draft-ietf-httpbis-rfc6265bis](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/): cập nhật thuật toán cookie/SameSite; kiểm tra phiên bản hiện hành khi áp dụng.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, safe/idempotent semantics, authentication/status và redirects.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Cache-Control, private/no-store, shared caches.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): token `exp`/`nbf` và claims.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): session/persistent cookies, browser lifecycle.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): flags, cookie deletion, prefixes, expiry và SameSite.
- [Fetch Standard](https://fetch.spec.whatwg.org/): credentials mode, CORS, forbidden response headers.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): HttpSession, invalidation và cookie/session config.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): Java 11+ HTTP client.
- [Java SE — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): nguồn sinh SID bảo mật.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle, fixation, rotation, timeout và logout.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, login security và logout policies.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF trên login/logout và unsafe operations.
- [OWASP — XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): bảo vệ XSS bổ sung cho HttpOnly.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP semantics độc lập với connection/session.
