# Phiên phía máy chủ (server-side session) và mã định danh lưu trong cookie

HTTP vận hành qua những lần **request–response** riêng biệt. Trong một hệ thống web có đăng nhập, máy chủ cần nhận biết những request khác nhau có thuộc về **một phiên xác thực đã được cấp** hay không. Một kiến trúc rất phổ biến là **lưu trạng thái phiên trên server** (*server-side session*) và chỉ đặt vào cookie của browser **một mã định danh phiên khó đoán** (*session ID*, viết tắt **SID**). Khi browser gửi cookie ở request kế tiếp, server tra SID trong session store, kiểm tra phiên còn hiệu lực và sau đó xác minh quyền của người gọi.

Ví dụ:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-random-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

Request sau đó có thể là:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-random-session-id

```

Server tìm một bản ghi tương ứng trong kho lưu trữ:

```text
SID: opaque-random-session-id
  -> userId: u42
     authenticatedAt: ...
     lastActivityAt: ...
     absoluteExpiresAt: ...
     revoked: false
     authenticationLevel: ...
```

**SID trong cookie không phải là toàn bộ session record.** Nó là một *handle* để tham chiếu tới trạng thái mà server kiểm soát. Browser có thể giữ một SID đã hết hạn hoặc gửi SID giả; **sự hiện diện của `Cookie` không chứng minh đã đăng nhập, không chứng minh được quyền và không làm server bắt buộc chấp nhận request**.

Bài thuộc chương **Cookie và trạng thái** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu module là hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để giao tiếp client–server đúng ngữ nghĩa. Chủ đề trực tiếp ở đây là **lưu mã định danh ở cookie và quản lý trạng thái phiên tại server**, bao gồm bảo mật và các tác động ở tầng HTTP.

Sau bài học, bạn có thể:

1. Phân biệt `session cookie`, `session ID` và `server-side session`, tránh nhầm cookie expiration với session expiration.
2. Mô tả trọn luồng **login → Set-Cookie → Cookie → session lookup → authorization → logout**.
3. Giải thích cách sinh SID có **entropy cao**, tại sao nó thường cần là giá trị opaque và vì sao không nên chứa user ID/role.
4. Đặt `Secure`, `HttpOnly`, `SameSite`, `Path`/`Domain`, `Max-Age`/`Expires` đúng mục đích.
5. Phân biệt **session fixation**, **session hijacking**, **CSRF**, **XSS** và biện pháp giảm thiểu tương ứng.
6. Thiết kế idle/absolute timeouts, session rotation, revocation, nhiều thiết bị và logout an toàn.
7. Hiểu lưu session vào bộ nhớ process, Redis/database, sticky sessions và vấn đề đồng thời khi mở rộng nhiều server.
8. Chẩn đoán `401`, `403`, CORS, redirect, cache/CDN và lỗi mạng mà không tự cho rằng nguyên nhân nằm ở cookie.
9. Quan sát bằng browser DevTools, cURL và Java `HttpClient`/Jakarta Servlet mà không làm lộ SID.
10. Đối chiếu mô hình server-side session với token/JWT và các kiểu đăng nhập lâu dài.

## 1. Stateless HTTP và khái niệm trạng thái phiên

HTTP xác định semantics của một request và response, nhưng **không tự cung cấp một user login session bắt buộc**. Server có thể trả về trang công khai chỉ từ URL, hoặc yêu cầu một credential để truy cập tài nguyên riêng.

Một số loại state thường xuất hiện:

| Loại state | Ví dụ | Nơi quản lý chủ yếu |
|---|---|---|
| **Cookie jar** | `sid=opaque-id`, `locale=vi` | Browser/HTTP client |
| **Server-side authentication session** | User ID, thời điểm login, expiry, revoke flag | Server/session store |
| **Business state** | Đơn hàng, hồ sơ, giỏ hàng, workflow | Cơ sở dữ liệu nghiệp vụ |
| **HTTP cache entry** | Response GET còn hạn | Browser cache, proxy, CDN |
| **TLS/QUIC connection state** | Keys, connection IDs | Transport endpoints |
| **UI state** | Tab đang chọn, dữ liệu form chưa gửi | Frontend/UI layer |

**Những state này độc lập.** Có cookie không đồng nghĩa đã có user session; có HTTP/2 connection mở cũng không chứng minh một user còn đăng nhập.

### 1.1. Tại sao dùng session phía máy chủ?

Giả sử người dùng truy cập trang tài khoản, rồi tạo một đơn hàng:

```text
GET /account
POST /orders
GET /orders/42
POST /logout
```

Ứng dụng cần xác định caller là ai trong từng request. Nếu lưu SID trong cookie và session record ở server, backend có thể:

- Thu hồi một phiên ngay từ phía server.
- Chỉnh chính sách timeout hoặc yêu cầu xác thực lại.
- Theo dõi thời điểm đăng nhập, mức xác thực hoặc thiết bị theo policy.
- Liên kết một credential với identity đã xác minh.
- Không phải đưa toàn bộ thông tin identity/quyền vào cookie.
- Quản lý các phiên độc lập giữa nhiều thiết bị.

Nhược điểm là mỗi request đã xác thực thường cần truy cập session store hoặc một cơ chế cache/kiểm chứng state đáng tin.

### 1.2. Session phía server không đồng nghĩa “mọi request cùng process”

Một session có thể được lưu trong RAM của một process, trong một distributed cache, database hoặc service session tập trung. **Địa điểm lưu không quyết định bản chất**: server-side session nghĩa là **server kiểm soát trạng thái dùng để xác minh phiên** thay vì chỉ dựa vào một giá trị plaintext mà client tự khai.

## 2. SID là một opaque handle, không phải user ID hay quyền

Một SID nên là **chuỗi khó đoán được tạo bằng nguồn ngẫu nhiên mật mã**, đủ độ dài và entropy theo thiết kế bảo mật. Nó không nên lộ cấu trúc dễ dự đoán như số tài khoản, địa chỉ email hoặc timestamp ghép bộ đếm.

Ví dụ minh họa:

```text
ĐÚNG VỀ TƯ DUY:
  sid = random(128+ bits)
  store[hash(sid)] -> SessionRecord(userId, expiry, revocation, ...)

SAI:
  sid = "user-" + userId
  sid = "admin-" + timestamp
  sid = sequentialCounter
```

Dấu `random(128+ bits)` chỉ nêu yêu cầu về entropy; mã sản xuất phải dùng **CSPRNG** của nền tảng và encoding phù hợp với cú pháp cookie. Với giá trị ngẫu nhiên **128 bit** có thể dùng khoảng **22 ký tự Base64url không padding**; với 256 bit khoảng **43 ký tự**. Encoding không tự tạo entropy; entropy đến từ số byte ngẫu nhiên ban đầu.

### 2.1. SID thường mang ngữ nghĩa bearer credential

Với nhiều hệ thống, **ai sở hữu SID hợp lệ có thể gửi nó và yêu cầu quyền tương ứng** cho đến khi phiên hết hạn/thu hồi, tùy kiểm tra bảo mật bổ sung. Vì vậy SID phải được đối xử như **secret**, không phải một mã công khai vô hại.

### 2.2. Không nhúng role hoặc password vào SID

Sai:

```http
Set-Cookie: sid=user42-admin-password123; Path=/
```

Ngay cả khi có `HttpOnly` và `Secure`, cookie vẫn có thể hiện trong logs hoặc bị client/thiết bị kiểm soát. `HttpOnly` không mã hóa giá trị, `Secure` không mã hóa cookie trên ổ đĩa. **Giữ SID opaque, lưu dữ liệu danh tính/phân quyền ở server** hoặc tham chiếu tới nguồn quyền được xác minh.

### 2.3. Có cần hash SID trong session store?

Một hệ thống có thể lưu khóa tra cứu là **hash mật mã của SID** để giảm tác hại nếu dữ liệu store bị đọc trái phép. Nếu SID có entropy cao, một hash thích hợp giúp tránh lưu bản rõ credential tại nơi có thể lộ. Tuy nhiên cách này có trade-off về lookup, rotation và vận hành; **không thay quyền truy cập database, mã hóa kết nối và revocation**.

```text
Browser cookie: sid = R (secret, random)
Server lookup: hash(R) -> sessionRecord
```

Không dùng một hàm hash đơn giản để “làm SID khó đoán” nếu nguồn đầu vào có entropy thấp; hãy sinh SID khó đoán **ngay từ đầu**.

## 3. Hai nơi lưu trữ và hai hướng header

Trong kiến trúc cơ bản:

```mermaid
flowchart LR
    B["Browser cookie jar: sid=R"] -->|"HTTPS GET /account + Cookie: sid=R"| A["Application server"]
    A -->|"lookup hash(R) hoặc R"| S["Session store"]
    S -->|"userId, expiry, revoked"| A
    A -->|"Xác minh identity và resource quyền"| D["Domain data"]
    A -->|"HTTP response"| B
```

**`Set-Cookie`** được server gửi trong **response** để yêu cầu user agent tạo/cập nhật/xóa cookie. **`Cookie`** nằm trong **request**, chứa các cặp name/value được user agent chọn theo URL và chính sách của nó.

### 3.1. Response đặt cookie

```http
HTTP/1.1 200 OK
Content-Type: application/json
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

{"authenticated":true}
```

### 3.2. Request gửi lại cookie

```http
GET /api/me HTTP/1.1
Host: app.example.com
Accept: application/json
Cookie: __Host-sid=opaque-id

```

**Request `Cookie` không chứa `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path` hoặc `Expires` như những thuộc tính.** Browser dùng các metadata đó để chọn cookie trước khi gửi. Một HTTP client tự viết có thể gửi một SID không hợp lệ, nên server không được tin vào sự có mặt của header.

### 3.3. Vì sao không gộp nhiều Set-Cookie?

Đúng:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Secure; Max-Age=2592000; SameSite=Lax
```

Đừng gộp thành một response field phân cách dấu phẩy. `Set-Cookie` khác HTTP list headers thông thường; `Expires` còn có dấu phẩy trong cú pháp ngày.

## 4. Luồng login đầy đủ: request, tạo session và redirect

Giả sử người dùng mở website qua HTTPS.

### 4.1. Gửi credentials để xác thực

```http
POST /login HTTP/1.1
Host: app.example.com
Content-Type: application/json
Accept: application/json

{"username":"student","password":"demo-only"}
```

Đây là **dữ liệu giả** để minh họa, không phải khuyến nghị lưu password trong ví dụ source code thật. Trên hệ thống thực cần TLS, chống brute force, MFA theo mức rủi ro và quản lý secrets.

### 4.2. Server xác minh và tạo phiên

Sau khi kiểm tra credentials, server thực hiện đại ý:

```text
1. Xác minh danh tính.
2. Ngăn session fixation (invalidate/rotate SID cũ).
3. Sinh SID khó đoán bằng CSPRNG.
4. Lưu session record với user ID, thời điểm tạo, idle/absolute expiry.
5. Phát Set-Cookie Secure + HttpOnly + SameSite + scope phù hợp.
6. Trả response thành công; có thể redirect tới /account.
```

Response ví dụ:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

`303 See Other` phù hợp với mẫu **Post/Redirect/Get**: sau POST, client có thể điều hướng GET tới trang kết quả. Cookie cũng có thể được user agent xử lý trên **response 3xx**, không phải đợi response 200.

### 4.3. Browser gửi cookie ở request tiếp theo

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id
Accept: text/html

```

Backend:

1. Parse `Cookie` cẩn trọng.
2. Tra SID/session store.
3. Kiểm tra phiên tồn tại, chưa hết hạn và chưa revoke.
4. Xác minh quyền đọc `/account` của identity.
5. Trả response phù hợp.

Nếu phiên hợp lệ và đủ quyền:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: private, no-store

<html><body>Tài khoản của bạn</body></html>
```

### 4.4. Tại sao frontend không cần đọc SID?

Cookie `HttpOnly` được browser tự đính kèm cho request đủ điều kiện. JavaScript có thể gọi `GET /api/me` và nhận **profile đã kiểm chứng**. Không cần phản chiếu SID vào JSON hay đặt nó vào `localStorage` chỉ để fetch hoạt động.

## 5. Phân biệt cookie lifetime và session record lifetime

Hai đồng hồ thường độc lập:

| Khái niệm | Nơi áp dụng | Ví dụ |
|---|---|---|
| **Session cookie** | Browser không có expiry persistent hữu hiệu | `Set-Cookie: sid=R; Path=/` |
| **Persistent cookie** | Browser có `Max-Age`/`Expires` | `Max-Age=604800`, khoảng 7 ngày |
| **Server idle timeout** | Session store | Hết hạn sau 30 phút không hoạt động |
| **Server absolute timeout** | Session store | Hết hạn 12 giờ sau đăng nhập |
| **Explicit revocation** | Server | Logout, reset password, security incident |
| **Authentication level/step-up expiry** | Server | MFA đã quá hạn cho giao dịch nhạy cảm |

### 5.1. Cookie không hết nhưng session đã hết

Ví dụ:

```http
Set-Cookie: sid=R; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=604800
```

Browser yêu cầu giữ cookie khoảng 7 ngày. Nhưng backend có thể áp dụng idle timeout 30 phút. Sau 2 ngày, browser vẫn có thể gửi `Cookie: sid=R`, song server tra store không thấy session hợp lệ nên trả `401` hoặc redirect login.

**Không lấy `Max-Age` làm nguồn xác thực hạn phiên.**

### 5.2. Session store còn nhưng cookie đã bị xóa

Nếu browser xóa site data hoặc cookie hết hạn sớm, server có thể vẫn còn session record. Browser không còn gửi SID đó nên request thiếu credential và thường phải login lại. Server nên có cleanup/TTL phù hợp để tránh giữ record không cần thiết.

### 5.3. Cookie phiên có thể được browser khôi phục

Cookie không có `Max-Age`/`Expires` hữu hiệu là **session cookie**, nhưng browser có thể khôi phục nó khi bật session restore. Không dựa vào “đóng một tab/trình duyệt” để kết thúc server-side session. Cần timeout và revocation server-side.

## 6. Tính an toàn của SID: độ ngẫu nhiên, bí mật và vòng đời

Một SID mạnh cần:

- Sinh bằng **CSPRNG** ở server; không dự đoán được từ user ID, timestamp hoặc sequence.
- Đủ entropy phù hợp threat model, thường nên hướng tới **ít nhất 128 bit entropy ngẫu nhiên** cho SID mới trong các thiết kế hiện đại.
- Encoding an toàn với cú pháp cookie, ví dụ Base64url không padding hoặc hex; **encoding không làm tăng entropy**.
- Tồn tại trong một giới hạn thời gian hợp lý; có thể thu hồi và rotate.
- Không đặt trong URL query, referrer, HTML public hoặc log không được bảo vệ.
- Không trả SID cho một endpoint JSON chỉ để frontend script có thể đọc lại.
- Áp dụng rate limits/monitoring/step-up authentication phù hợp.
- Xác minh session ở **mỗi request bảo vệ**, không tin một cookie `authenticated=true` do client tự gửi.

### 6.1. Base64url, hex và entropy

| Nguồn | Encoding tham khảo | Độ khó đoán |
|---|---|---|
| 16 byte random từ CSPRNG | 32 ký tự hex hoặc ~22 ký tự Base64url | 128 bit entropy |
| 32 byte random từ CSPRNG | 64 ký tự hex hoặc ~43 ký tự Base64url | 256 bit entropy |
| `user42-2026-11-29` | Chuỗi dễ nhìn | Không đủ bí mật |
| Timestamp + counter | Dễ suy ra | Không phù hợp cho SID |

Kích thước cookie còn bị giới hạn bởi user agent và giới hạn HTTP headers; SID thường **ngắn, opaque**, không chứa full session state.

### 6.2. Cookie scope hẹp là phòng vệ bổ sung

Với `__Host-sid`, browser hỗ trợ prefix yêu cầu **Secure, `Path=/`, không có Domain** và nguồn đặt từ secure origin. Điều này giúp tránh chia SID cho các sibling subdomains không cần thiết. Nhưng **prefix không tạo chữ ký** và không thay server validation.

## 7. Session fixation: attacker cố định SID trước khi user login

**Session fixation** xảy ra khi attacker khiến nạn nhân sử dụng một SID đã biết trước, rồi sau khi nạn nhân login hệ thống **tiếp tục gắn SID ấy với phiên đã xác thực** mà không rotate. Attacker có thể thử dùng SID đó để chiếm quyền.

Ví dụ luồng lỗi:

```text
1. Attacker khiến browser nạn nhân mang SID=A.
2. Nạn nhân login.
3. Server giữ nguyên SID=A và chuyển session A thành authenticated.
4. Attacker dùng lại A vì đã biết SID từ trước.
```

**Biện pháp chính: rotate/regenerate SID khi login**, sau khi nâng quyền hoặc thay mức xác thực khi policy yêu cầu.

### 7.1. Không “nâng cấp” anonymous SID không đổi

Sai về tư duy:

```text
session = lookup(request.cookie.sid)
if passwordCorrect:
    session.userId = u42
    // GIỮ NGUYÊN SID nếu nó đã có trước login.
```

Tốt hơn:

```text
if passwordCorrect:
    invalidateOrRotateOldSession()
    newSid = secureRandom()
    store[newSid] = authenticatedSession(u42, ...)
    Set-Cookie: sid=newSid; Secure; HttpOnly; SameSite=Lax; Path=/
```

Với framework, dùng API thay session ID chuyên dụng, tránh tự phát thêm cookie SID không đồng bộ với session store.

### 7.2. Không chỉ rotate khi logout

Rotate lúc login là kiểm soát quan trọng **trước khi phiên có đặc quyền**. Chỉ đổi cookie sau logout là quá muộn để chặn một SID bị cố định trong quá trình login.

## 8. Session hijacking: attacker chiếm một SID hợp lệ

Khác fixation, **session hijacking** có thể xảy ra khi attacker lấy được SID hợp lệ sau khi phiên đã xác thực, ví dụ từ log, website/cookie scope bị sai, thiết bị bị chiếm, một XSS có thể đọc cookie không HttpOnly hoặc kênh HTTP không có TLS.

### 8.1. Các lớp giảm thiểu

1. `Secure` và HTTPS/TLS có certificate validation.
2. `HttpOnly` giảm rủi ro script đọc trực tiếp SID.
3. `SameSite=Lax` hoặc `Strict` tùy flow, kết hợp CSRF controls.
4. Cookie host-only, tránh `Domain` quá rộng; `__Host-` nếu phù hợp.
5. Không log Cookie/Set-Cookie/Authorization; kiểm soát telemetry/HAR.
6. SID entropy cao, rotate/revoke khi cần, session expiry.
7. Reauthentication/step-up MFA cho tác vụ nhạy cảm.
8. Hạn chế side effects và quyền thao tác theo từng resource.

**Không có thuộc tính cookie nào khiến SID đã bị lộ trở nên vô dụng.** Một attacker sở hữu SID có thể thử gửi thủ công tới endpoint HTTPS; server phải có cơ chế expiry/revocation/detection khác.

### 8.2. Đánh đổi khi buộc SID theo IP hoặc User-Agent

Binding cứng một phiên vào IP/UA có thể giảm một số dạng reuse nhưng dễ gây logout sai cho người dùng di động, sau NAT/proxy, đổi mạng hoặc cập nhật browser; đồng thời IP/UA không phải bí mật. Chỉ dùng các dấu hiệu thiết bị/rủi ro như một phần **risk-based policy**, không thay SID random hoặc login validation.

## 9. Cookie flags cho server-side session

Cookie session nên được cấu hình theo bối cảnh:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

| Attribute | Mục đích | Không làm được |
|---|---|---|
| `Secure` | Ngăn browser tuân thủ gửi cookie qua HTTP không bảo mật thông thường | Không mã hóa cookie trên ổ đĩa |
| `HttpOnly` | Hạn chế JavaScript `document.cookie`/Cookie Store API đọc SID | Không ngăn XSS gọi API cùng origin |
| `SameSite=Lax` | Hạn chế một số cross-site requests, cho phép top-level safe navigations | Không thay CSRF token |
| `SameSite=Strict` | Giới hạn mạnh hơn cross-site navigation | Không chống mọi same-site sibling subdomain |
| `SameSite=None; Secure` | Có thể cần cho cross-site embedding | Third-party blocking vẫn có thể chặn |
| Không có `Domain` | Host-only cookie | Không thay authorization |
| `Path=/` | Scope rộng theo path trên host đó; bắt buộc cho `__Host-` | Không là security boundary |
| `Max-Age`/`Expires` | Browser cookie lifetime | Không thay session TTL ở backend |
| Prefix `__Host-` | Yêu cầu Secure, Path=/, không Domain ở browser hỗ trợ | Không tự yêu cầu HttpOnly hoặc xác minh SID |

### 9.1. Session ID cần được phát từ server

`document.cookie` không phải nơi thích hợp để tạo SID HttpOnly: script không thể dùng cookie API phi-HTTP để gắn HttpOnly theo chuẩn. Server hoặc framework nên phát `Set-Cookie`, còn script dùng API như `GET /api/me` để nhận thông tin người dùng đã xác minh.

### 9.2. Secure và localhost

Một số browser có ngoại lệ cho localhost khi thử các quy tắc Secure/secure context. Không dựa vào ngoại lệ đó để thiết kế production. Dùng hostname HTTPS/certificate hợp lệ ở môi trường tích hợp và tránh bỏ Secure để “chữa” lỗi triển khai.

## 10. Domain và Path ảnh hưởng nơi SID được gửi, không ảnh hưởng identity

Nếu response từ `https://app.example.com` đặt:

```http
Set-Cookie: sid=R; Path=/account; Secure; HttpOnly; SameSite=Lax
```

cookie này host-only vì **thiếu Domain**, và có thể chỉ được gửi cho các đường dẫn `/account`, `/account/profile` theo path-match; không tự gửi tới `/cart`, `/api/me` hoặc `api.example.com`.

### 10.1. Cookie session có thể không gửi sang API sibling

`https://app.example.com` và `https://api.example.com` thường **same-site nhưng cross-origin**. Same-site **không vượt qua host-only matching**. Muốn API nhận cookie, API có thể phát cookie host-only riêng, hoặc dùng BFF/SSO; không bắt buộc dùng Domain chung.

### 10.2. Domain=example.com làm SID đến nhiều server

```http
Set-Cookie: sid=R; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Strict
```

cookie này có thể được gửi tới `docs.example.com` hoặc `preview.example.com` khi đủ điều kiện. **HttpOnly không giấu SID khỏi server nhận Cookie**, và Strict vẫn có thể gửi trong same-site requests. Tránh chia session credential rộng nếu các subdomains có mức tin cậy khác nhau.

### 10.3. Port không là ranh giới cookie

`https://app.example.com:443` và `https://app.example.com:8443` là hai origins khác port nhưng **cookie không tách theo port giống origin**. Một cookie host-only có thể được chọn cho HTTPS trên cả hai ports nếu các điều kiện khác thỏa. Đừng dùng port riêng làm cơ chế cách ly SID.

### 10.4. Path không tự là authorization boundary

`Path=/admin` không đảm bảo một client tự viết không thể gửi `Cookie: sid=R` đến `/public`, hoặc giả một Cookie header trong HTTP. Backend vẫn kiểm tra identity và quyền thao tác trên từng resource.


## 11. Idle timeout, absolute timeout và renewal timeout

Vì trạng thái nằm trên server, ứng dụng có thể quản lý nhiều loại thời hạn:

- **Idle timeout**: phiên hết hạn sau khoảng không hoạt động được chính sách tính đến.
- **Absolute timeout**: phiên hết hạn sau khoảng thời gian cố định từ khi tạo/xác thực, dù user liên tục có hoạt động.
- **Renewal/rotation policy**: sau một khoảng, server có thể cấp SID mới hoặc yêu cầu xác thực lại.
- **Revocation**: phiên bị vô hiệu hóa trước hạn theo lệnh logout hoặc phát hiện sự cố.

Đây là **server-side rules**, không phải các thuộc tính mà browser phải gửi trong header `Cookie`.

### 11.1. Dòng thời gian ví dụ

```text
09:00  User login. Server tạo SID=R1.
       idle deadline = 09:30
       absolute deadline = 21:00

09:20  GET /account được xác minh.
       Nếu chính sách sliding idle, idle deadline có thể thành 09:50.

09:55  GET /account.
       Nếu không có hoạt động hợp lệ khác, session đã idle-expired.
       Browser có thể vẫn gửi Cookie sid=R1 nhưng backend từ chối.

20:59  User hoạt động.
       Idle deadline có thể được gia hạn, nhưng không vượt 21:00.

21:01  Session không còn hợp lệ do absolute deadline.
       Cần login/reauthentication theo chính sách.
```

Một ứng dụng có thể chọn timeout khác theo rủi ro. Không có con số cố định 30 phút/12 giờ do HTTP bắt buộc cho mọi hệ thống.

### 11.2. “Hoạt động” phải được định nghĩa

Nếu website tự poll `GET /notifications` mỗi 10 giây, việc tính mọi poll là user activity có thể khiến idle timeout không bao giờ hết. Một số hệ thống chỉ gia hạn khi có tương tác đủ ý nghĩa, hoặc dùng một idle deadline cho trình duyệt nhưng có absolute cap.

**Không dựa vào `Cookie` request header xuất hiện để kết luận người dùng đang chủ động thao tác.**

### 11.3. Server TTL và cookie Max-Age không tự đồng bộ

```http
Set-Cookie: sid=R1; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=3600
```

Cookie yêu cầu giữ khoảng một giờ, nhưng record trong Redis có thể có TTL 30 phút. Refresh một bên không tự refresh bên kia:

| Browser cookie | Server session | Kết quả |
|---|---|---|
| Còn | Còn, đủ quyền | Request có thể thành công |
| Còn | Hết TTL | Backend từ chối |
| Hết hạn/xóa | Còn record | Request thường thiếu SID |
| Còn | Đã revoke | Backend từ chối |
| Có nhưng request URL sai Path/Domain | Còn | Không gửi SID vào request đó |

### 11.4. Clock và time source

Server store có thể áp dụng TTL dựa trên clock/đồng hồ của hạ tầng; ứng dụng có thể lưu deadline tuyệt đối. Với nhiều nodes, **clock skew** có thể làm validation khác nhau nếu không có nguồn thời gian và quy tắc nhất quán. Hãy chọn chính sách rõ và đồng bộ thời gian vận hành; tránh dựa duy nhất vào `Expires` do client xử lý để xác định deadline backend.

## 12. Gia hạn phiên khác làm mới cookie và khác thay SID

Cần tách **ba thao tác**:

1. **Gia hạn server-side session TTL**: cập nhật deadline trong Redis/DB/session store.
2. **Gia hạn browser cookie lifetime**: phát response `Set-Cookie` mới với `Max-Age`/`Expires` thích hợp.
3. **Rotate SID**: sinh credential R2, thay R1 và điều chỉnh session mapping/revocation.

Ví dụ:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as App
    participant S as Store
    B->>A: GET /api/me + Cookie sid=R1
    A->>S: Lookup R1, kiểm tra idle/absolute expiry
    S-->>A: Valid
    A->>S: Extend idle TTL theo policy
    opt Cookie persistent và muốn gia hạn browser
        A-->>B: Set-Cookie sid=R1; Max-Age=1800
    end
    A-->>B: 200 JSON profile
```

### 12.1. Gia hạn bằng Set-Cookie cần được thiết kế chủ động

Nếu response `GET /api/me` chỉ trả `200` mà không có `Set-Cookie` mới, browser không tự đặt lại Max-Age theo mỗi request. Backend có thể kéo dài TTL store nhưng browser vẫn hết cookie theo thời hạn cũ.

### 12.2. Rotation và request đang bay

Giả sử tab A nhận SID mới R2 còn tab B đang gửi request với R1. Nếu server thu hồi R1 ngay, tab B có thể nhận `401` dù người dùng vừa hoạt động. Một hệ thống cần chính sách xử lý request đồng thời:

- Kiểm soát thời điểm rotate và client nhận Set-Cookie.
- Không cho phép R1 và R2 cùng mở rộng quyền vô hạn.
- Cân nhắc một **grace interval rất giới hạn** hoặc kiểm tra trạng thái transition nếu threat model cho phép.
- Tránh để response cũ ghi đè cookie mới vì các responses đến không theo thứ tự.
- Với giao dịch nhạy cảm, ưu tiên tính đúng bảo mật và auth flow rõ ràng hơn “che mọi 401”.

Không có quy tắc HTTP bảo đảm các response từ nhiều tab đến theo đúng thứ tự nghiệp vụ.

### 12.3. Refresh lặp vô điều kiện có tác hại

Phát `Set-Cookie` và kéo dài session TTL ở mọi background poll làm tăng tải, giảm ý nghĩa idle timeout, tạo race và ảnh hưởng cache/proxy. Hãy phân định hoạt động hợp lệ và điều kiện refresh (ví dụ gần deadline, sau tương tác, theo mức tin cậy).

## 13. Logout: xóa cookie và thu hồi phiên là hai việc riêng

Một logout đúng cần thực hiện **server-side invalidation** và yêu cầu client bỏ cookie.

Request ví dụ:

```http
POST /logout HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=R1
Origin: https://app.example.com

```

Server:

1. Xác minh/định vị SID nếu có, thực hiện revoke hoặc invalidate record tương ứng.
2. Đặt trạng thái phiên không còn hợp lệ ở mọi node cần thiết.
3. Phát `Set-Cookie` xóa đúng name/Path/Domain/partition context và prefix rules.
4. Trả response phù hợp, có thể `204 No Content` hoặc `303 See Other` tới login.

Ví dụ:

```http
HTTP/1.1 303 See Other
Location: /login
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store

```

### 13.1. Vì sao chỉ xóa cookie là chưa đủ?

Nếu SID R1 đã bị copy sang client khác, việc browser chính xóa R1 không làm client kia ngừng dùng nó. **Server phải đánh dấu/loại bỏ session record**, hoặc kiểm tra revocation theo kiến trúc đã chọn.

### 13.2. Vì sao chỉ xóa session record là chưa đủ về UX?

Nếu browser vẫn lưu cookie R1, nó tiếp tục gửi SID chết tới server, gây `401` liên tục. Lệnh xóa cookie giúp client không gửi credential cũ; ngoài ra cần xử lý frontend auth state và dữ liệu nhạy cảm đã hiển thị/cache.

### 13.3. Xóa sai scope không xóa đúng cookie

Nếu trước đó cookie có `Path=/app`, lệnh xóa chỉ dùng `Path=/` có thể tác động đến cookie khác, không xóa cookie cũ. Nếu dùng `Domain=example.com`, phải xác định đúng domain scope. Với `__Host-`, lệnh xóa vẫn cần `Secure`, `Path=/` và **không có Domain**.

### 13.4. Logout cũng cần xem CSRF

Một endpoint logout có thể thay đổi state. Việc trang ngoài cố kích hoạt logout có thể tạo **logout CSRF** hoặc làm gián đoạn trải nghiệm. Dùng method, Origin/CSRF protections phù hợp; đừng đặt thao tác nhạy cảm trên GET chỉ vì dễ click.

## 14. Nhiều thiết bị, nhiều tab và “đăng xuất tất cả”

Một user có thể có nhiều server-side sessions:

```text
user u42
  session R1 -> laptop Chrome  (valid)
  session R2 -> mobile Safari  (valid)
  session R3 -> tablet browser (revoked)
```

**Cookie mỗi browser/profile lưu SID riêng** theo flow. User ID là một thực thể; SID là credential cụ thể của một phiên/thiết bị/trình duyệt.

### 14.1. Logout phiên hiện tại vs logout mọi phiên

- **Logout hiện tại:** revoke đúng SID đang dùng, xóa cookie browser hiện tại.
- **Logout mọi thiết bị:** revoke tất cả active sessions liên kết user theo policy, có thể trừ phiên quản trị chuyên dụng nếu được quy định rõ.
- **Đổi mật khẩu/MFA:** quyết định có revoke tất cả, một số hay không theo rủi ro/hợp đồng.
- **Khoá tài khoản:** backend phải kiểm tra account status hoặc áp dụng revocation hiệu lực, không tin vì SID còn.

### 14.2. “Đăng xuất tất cả” cần có khả năng tra theo user

Nếu chỉ lưu `SID -> record` mà không có index `userId -> active session IDs` hoặc version/timestamp revocation, hệ thống khó xóa nhanh tất cả phiên. Một số kiến trúc lưu một **session generation** hoặc **not-before timestamp** theo user, rồi từ chối các phiên được cấp trước mốc. Cần đảm bảo nhất quán và chi phí truy vấn.

### 14.3. Session list không được tin metadata không xác minh

Tên thiết bị, IP gần nhất hoặc User-Agent có thể hữu ích cho màn hình “Thiết bị đang đăng nhập”, nhưng các trường này là **dữ liệu quan sát**, không phải bảo chứng danh tính người dùng. Tránh phơi bày IP/device data không cần thiết, bảo vệ quyền xem danh sách session.

## 15. Session store: process memory, Redis hoặc database

Một server-side session có thể được cất ở nhiều nơi:

| Nơi lưu | Ưu điểm | Rủi ro/lưu ý |
|---|---|---|
| **RAM của một application process** | Đơn giản, truy cập nhanh | Restart mất session; nhiều instances không chia state |
| **Distributed cache như Redis** | TTL và chia sẻ giữa instances | Availability, replication consistency, eviction, network latency |
| **Relational database** | Durability, transactional controls | Read/write overhead, cleanup/TTL logic, indexes |
| **Centralized session/auth service** | Quản lý policy tập trung | Phụ thuộc service và network; latency/failure mode |
| **Framework-managed session abstraction** | Giảm lỗi tự xây | Cần hiểu store/serializer/config/security của framework |

Không có quy định HTTP yêu cầu phải dùng Redis. Chọn store theo quy mô, yêu cầu thu hồi phiên, availability và mô hình đe dọa.

### 15.1. Một instance duy nhất

```mermaid
flowchart LR
    B["Browser sid=R"] --> A["App instance 1"]
    A --> M["Local in-memory sessions"]
```

Dễ phát triển nhưng khi instance restart, session mất; nếu load balancer gửi request sang instance khác, nó không thấy record. Browser vẫn có cookie nhưng có thể nhận `401`.

### 15.2. Nhiều instances dùng chung store

```mermaid
flowchart LR
    B["Browser sid=R"] --> L["Load balancer"]
    L --> A1["App 1"]
    L --> A2["App 2"]
    A1 --> S["Shared session store"]
    A2 --> S
```

Cả hai instances tra cùng session ID và phải kiểm tra cùng expiry/revocation/authorization policy. Như vậy các requests có thể đi đến nodes khác nhau mà không mất login vì local process state.

### 15.3. Sticky sessions là phương án có trade-off

Một load balancer có thể dùng **session affinity/sticky routing** để những request của browser thường về cùng backend. Điều này giúp dùng process-local sessions trong vài kiến trúc nhưng tạo vấn đề khi node chết, scaling và deploy rolling. **Sticky routing cookie cũng là cookie có semantics riêng**, không nhất thiết chính là application SID.

Nếu cần revocation và failover rõ, shared store thường phù hợp hơn, nhưng vẫn phải xét replication/consistency.

### 15.4. Không để session store thành nguồn rò rỉ SID

Bảo vệ truy cập store, TLS/mTLS khi phù hợp, encrypt secrets/dữ liệu nhạy cảm nếu cần, audit, backup và hạn chế logs. Tránh serialize một object lớn gồm password, full card data hoặc dữ liệu không cần thiết vào session record.

## 16. Vấn đề đồng thời và nhất quán của session store

Hai request song song từ một user có thể diễn ra:

```text
Tab A: GET /account         -> đọc session R1
Tab B: POST /logout         -> revoke R1
Tab A: tiếp tục xử lý      -> còn được phép trả dữ liệu không?
```

**Không có một thứ tự đơn giản do HTTP bảo đảm**. Nếu authorization check xảy ra trước revoke, một request đang chạy có thể hoàn thành sau logout. Hệ thống cần định nghĩa mức nhất quán mong muốn; với giao dịch nhạy cảm, có thể cần check lại hoặc quản lý transaction/authorization sát thời điểm commit.

### 16.1. Race giữa refresh và revoke

```mermaid
sequenceDiagram
    participant A as Request refresh
    participant S as Session Store
    participant B as Logout
    A->>S: Read SID=R1 (valid)
    B->>S: Revoke/delete R1
    S-->>B: Revoke complete
    A->>S: Write extended TTL cho R1?
    Note over S: Không được vô tình hồi sinh phiên đã revoke
```

Nếu refresh logic đọc rồi ghi mà không có atomic checks, nó có thể **tái tạo hoặc gia hạn một phiên đã logout**. Cần atomic compare-and-update hoặc mô hình revocation monotonic phù hợp:

- Với Redis, dùng primitive/transaction/script thích hợp cho **kiểm tra trạng thái và gia hạn đồng bộ**.
- Không cho “cache write” của request cũ hồi sinh SID đã revoke.
- Ghi rõ thứ tự expiry/rotate khi nhiều requests đến cùng lúc.
- Ứng dụng khác nhau có thể chọn nhất quán mạnh/yếu khác nhau, nhưng giao dịch nhạy cảm phải được bảo vệ.

### 16.2. Eviction không bằng idle timeout

Một Redis key có thể bị xóa vì eviction do memory pressure, restart hoặc cache failover, không phải vì user hết idle timeout. Khi session record mất, backend có thể yêu cầu login lại. Cần monitoring store health, memory policy, persistence và failover phù hợp.

### 16.3. Đừng dùng session để thay transaction nghiệp vụ

Các thao tác như tạo đơn, trừ tồn kho hoặc thanh toán cần **database transactions**, idempotency/unique constraints và domain authorization. Session xác định caller và context, không bảo đảm commit nguyên tử hoặc exactly-once operation.

## 17. SPA frontend và API khác origin: cookie thuộc host nào?

Ví dụ:

```text
Frontend: https://app.example.com
API:      https://api.example.com
```

Nếu API tự xác thực session, một flow hợp lệ có thể để **API phát host-only cookie của chính API host**:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-apiSid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
Cache-Control: no-store

{"authenticated":true}
```

Response này phải được gửi từ `https://api.example.com` trong hoàn cảnh user agent chấp nhận cookie. Khi frontend gọi API:

```javascript
const response = await fetch("https://api.example.com/me", {
  credentials: "include",
  headers: { Accept: "application/json" }
});

if (response.status === 401) {
  // Không có hoặc phiên không được API công nhận.
} else if (response.ok) {
  const me = await response.json();
  console.log(me.displayName);
}
```

### 17.1. Same-site khác same-origin

Hai HTTPS subdomains cùng registrable domain thường **same-site nhưng cross-origin**. Cookie `SameSite=Lax` có thể được gửi vì request được phân loại same-site, nhưng `fetch` default credentials `same-origin` không cho phép credential cross-origin như trường hợp này. `credentials: "include"` là cần thiết **khi muốn browser xét gửi cookie cross-origin**.

### 17.2. API cần CORS để frontend đọc response

Ví dụ response cho phép một origin cụ thể:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Không dùng `Access-Control-Allow-Origin: *` để script đọc credentialed response theo CORS thông thường. **CORS thành công không chứng minh SID hợp lệ hoặc caller có quyền**; API vẫn kiểm tra session và authorization.

### 17.3. SameSite, Secure và policy vẫn quyết định gửi

`credentials: "include"` không bỏ qua host-only/Domain, Path, Secure, SameSite, expiry, partition hoặc third-party cookie blocking. Nếu SID chỉ thuộc `app.example.com`, nó không tự đi tới `api.example.com` vì same-site. Đừng đổi mọi cookie sang `Domain=example.com` chỉ để “sửa” một lỗi CORS.

### 17.4. Preflight không được xem là phiên đăng nhập

`OPTIONS` CORS preflight thành công có thể cho phép actual request, nhưng **không chứng minh login session tồn tại hoặc phép PATCH/POST đã được cấp quyền**. Preflight cache `Access-Control-Max-Age` khác với cookie `Max-Age` và server-side session TTL.

## 18. CSRF: session cookie là ambient credential

Browser có thể tự gắn SID cookie vào một request phù hợp. Kẻ tấn công không cần đọc SID nếu có thể khiến browser phát request tới endpoint nhạy cảm; đó là cốt lõi của **CSRF**.

### 18.1. SameSite giúp giảm một số tình huống, không thay CSRF protection

Cookie `SameSite=Lax`/`Strict` có thể hạn chế cross-site requests, nhưng:

- Lax có thể được gửi trên **top-level cross-site GET navigation**; GET phải safe.
- Cookie không khai báo SameSite có thể chịu default behavior/nới lỏng tương thích ở một số browser.
- Một subdomain cùng site nhưng kém tin cậy có thể tạo **same-site requests**.
- Một số flow cần `SameSite=None`.
- XSS cùng origin có thể vượt qua nhiều lớp chỉ dựa trên origin.

### 18.2. Bảo vệ unsafe methods

- Dùng **CSRF token** hoặc biện pháp tương đương phù hợp với authentication model.
- Kiểm tra `Origin`, `Referer` hoặc Fetch Metadata khi hợp lý.
- Không dùng GET để đổi email, hủy đơn hoặc thay trạng thái có side effect không an toàn.
- Kiểm tra quyền của user với từng resource, tránh chỉ dựa vào “có SID”.
- Không xem CORS là defense tổng quát chống CSRF.

### 18.3. CSRF token không phải SID

Một ứng dụng có thể giữ SID trong cookie HttpOnly, còn CSRF token được cấp từ HTML/JSON hoặc một kênh an toàn phù hợp để JS dùng trên unsafe requests. **Không cần bỏ HttpOnly của SID để frontend đọc và gửi CSRF token**.

## 19. XSS: HttpOnly giảm đọc trực tiếp SID, nhưng không ngăn session riding

Nếu session cookie không HttpOnly, XSS có thể đọc `document.cookie` rồi tìm cách lấy SID. `HttpOnly` làm mã trang không đọc được SID qua những cookie APIs thông thường.

Tuy nhiên, XSS **vẫn có thể gọi `fetch("/api/me")` hoặc một API thay đổi trạng thái**, và browser tự đính kèm HttpOnly SID khi request đủ điều kiện. Script độc hại chạy cùng origin còn có thể đọc những response mà web security model cho phép. Do đó:

1. Phòng XSS bằng output encoding/escaping theo context và kiểm soát DOM injection.
2. Dùng CSP và Trusted Types khi phù hợp như defense in depth.
3. Kiểm tra server authorization, giới hạn quyền theo nguyên tắc tối thiểu.
4. Tránh trả SID hoặc token nhạy cảm trong response JSON không cần thiết.
5. Hạn chế action nhạy cảm và dùng reauthentication/MFA khi cần.
6. Không dùng `HttpOnly` như tuyên bố “mọi dữ liệu trong session đều an toàn”.

### 19.1. Server-side session record không được đem ra trình duyệt nguyên vẹn

Nếu session object chứa metadata nội bộ, access tokens downstream hoặc flags nghiệp vụ, backend nên trả **representation tối thiểu** qua các API được kiểm chứng, không serialize cả `SessionRecord` ra JSON.

## 20. Redirect, SSO và BFF trong kiến trúc server-side session

### 20.1. Login redirect

Một response login có thể là:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=R1; Path=/; Secure; HttpOnly; SameSite=Lax

```

Browser xử lý `Set-Cookie` ở 303 theo chính sách rồi follow GET tới `/account`; request mới chọn cookie theo URL/context. Không giả định cookie chỉ lưu ở status `200`.

### 20.2. SSO không phải chia một SID cho mọi host

Một Identity Provider ở `auth.example.com` có thể có session cookie host-only riêng, còn `app.example.com` cần tạo **application session** riêng sau khi hoàn tất một auth flow được kiểm chứng như OIDC authorization code theo cấu hình. Cookie host-only của IdP **không tự đi sang app**, dù same-site.

Một callback OAuth/OIDC vẫn phải xác minh `state`, PKCE/nonce khi cần, redirect URI, token validation và các ràng buộc khác. `SameSite=Lax` có thể phù hợp với top-level GET callback; cross-site POST callback cần thiết kế correlation/CSRF riêng.

### 20.3. Backend for Frontend

BFF ở cùng host frontend có thể nhận HttpOnly SID trong browser requests, tra session ở server và gọi API nội bộ bằng token server-to-server. Browser không cần trực tiếp giữ downstream service tokens.

```mermaid
flowchart LR
    B["Browser: app.example.com + HttpOnly SID"] -->|"Same-origin HTTPS request"| F["BFF app.example.com"]
    F -->|"Validate session R1"| S["Session store"]
    F -->|"Server-to-server authorized request"| A["Backend APIs"]
    A --> F
    F -->|"JSON đã lọc quyền"| B
```

BFF giúp tránh một số phức tạp CORS và token exposure ở frontend, nhưng **không tự loại bỏ XSS/CSRF, không thay backend authorization và không miễn kiểm soát cache**.

### 20.4. 307/308 redirect và credentials

`307`/`308` bảo toàn method/body khi client follow; nếu POST login mang password nhận redirect sang URL không tin cậy hoặc HTTP downgrade, client tự follow có thể **gửi lại dữ liệu nhạy cảm**. Không dựa vào HttpOnly cookie để bảo vệ POST body khỏi một redirect nguy hiểm. Kiểm tra URI đích và redirect policy của client.


## 21. Java SecureRandom: sinh SID khó đoán khi tự xây session manager

**Nếu framework đã sinh session ID an toàn, ưu tiên dùng cơ chế sẵn có và không tự phát thêm SID trùng tên.** Ví dụ sau minh họa phép sinh random byte cho **một session manager tự thiết kế**:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class SessionIdGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    private SessionIdGenerator() {}

    public static String newId() {
        byte[] bytes = new byte[32]; // 256 bit ngẫu nhiên.
        RANDOM.nextBytes(bytes);

        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }

    public static void main(String[] args) {
        String id = newId();

        // KHÔNG in SID thật trong production log.
        System.out.println("Length: " + id.length()); // Thường 43.
    }
}
```

### 21.1. Vì sao không dùng Random hoặc thời gian?

`java.util.Random` không được thiết kế cho bí mật xác thực. Timestamp, thread ID, địa chỉ IP hay sequence không có đủ entropy bí mật. `SecureRandom` sinh bytes khó đoán theo cơ chế của nền tảng; Base64url chỉ mã hóa bytes cho phù hợp cookie value.

### 21.2. Không đặt SID vào URL

Không tạo links như:

```text
https://app.example.com/account?sid=secret-session-id
```

SID trong URL có thể lộ qua browser history, logs, analytics, referrer trong những trường hợp, screenshot và chia sẻ links. Dùng cookie bảo mật hoặc auth mechanism thích hợp; không đưa SID vào query chỉ để debug.

### 21.3. Cách ghi store an toàn

Sau khi sinh SID:

```text
sid = secureRandom()
record = {userId, createdAt, idleExpiresAt, absoluteExpiresAt, revoked=false}
store[H(sid)] = record, with appropriate TTL
Set-Cookie: __Host-sid=sid; Path=/; Secure; HttpOnly; SameSite=Lax
```

Đây là **pseudocode**, không phải Redis command thực tế. `H` là hàm hash mật mã được chọn phù hợp; việc lưu hash SID là lựa chọn kiến trúc. Server phải xử lý collision cực hiếm, lỗi store, write durability, expiry, atomic invalidation và key management nếu cần.

## 22. Jakarta Servlet: dùng HttpSession thay vì tự nối Cookie thủ công

Với Jakarta Servlet, API `HttpSession` cung cấp một abstraction server-side session, thường gắn cookie `JSESSIONID` do container quản lý. Ví dụ helper sau **chỉ minh họa sau khi credentials đã được auth service xác minh thành công**, không phải servlet login production hoàn chỉnh:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

public final class ServletSessionLifecycle {
    private ServletSessionLifecycle() {}

    // Gọi chỉ SAU KHI auth service đã xác minh identity.
    public static void onLoginSuccess(
            HttpServletRequest request,
            HttpServletResponse response,
            String verifiedUserId) {

        // Tránh nâng một anonymous/pre-login SID thành authenticated SID.
        HttpSession oldSession = request.getSession(false);
        if (oldSession != null) {
            oldSession.invalidate();
        }

        // Tạo session mới; container quản lý session ID/cookie.
        HttpSession session = request.getSession(true);
        session.setAttribute("authenticatedUserId", verifiedUserId);
        session.setMaxInactiveInterval(1800); // Giây: idle 30 phút.

        response.setHeader("Cache-Control", "no-store");
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }

    public static void writeProfile(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        // false: không tạo phiên mới khi người dùng chưa đăng nhập.
        HttpSession session = request.getSession(false);

        if (session == null) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        Object id = session.getAttribute("authenticatedUserId");

        if (!(id instanceof String)) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        // Còn phải kiểm tra quyền trước khi trả dữ liệu cụ thể.
        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write("Authenticated user available");
    }

    public static void onLogout(
            HttpServletRequest request,
            HttpServletResponse response) {

        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate(); // Thu hồi session trong container/store.
        }

        // Việc xóa JSESSIONID browser phụ thuộc cookie config của container.
        response.setHeader("Cache-Control", "no-store");
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }
}
```

### 22.1. Tại sao getSession(false) trong protected endpoint?

`request.getSession(true)` có thể tạo một session mới nếu chưa có. Nếu chỉ muốn **kiểm tra phiên hiện tại**, `getSession(false)` tránh tạo hàng loạt anonymous session records khi bot/user chưa login truy cập API. Sau đó phải kiểm tra identity/role trong session và quyền tài nguyên.

### 22.2. Tránh fixation khi chuyển sang authenticated

Trong ví dụ, session cũ bị invalidate và tạo session mới. Một hướng khác ở Servlet 3.1+ là dùng `request.changeSessionId()` đối với một existing session cần giữ state hợp lệ, sau khi loại dữ liệu pre-auth không đáng tin. **Không giữ nguyên session ID đã bị attacker kiểm soát sau login.**

### 22.3. Cấu hình cookie JSESSIONID ở container

Ví dụ cấu hình web application bằng `web.xml` (cú pháp minh họa session config của Servlet):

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

`session-timeout` ở đây thường là **phút**, còn `HttpSession.setMaxInactiveInterval(int)` dùng **giây**. Cookie Path=/ có thể cần điều chỉnh nếu cùng host có nhiều apps không cùng trust level. `SameSite` thường được cấu hình bằng tính năng container/framework hoặc API tương ứng; không giả định mọi Servlet container/version hỗ trợ cùng cấu hình.

**Không tự thêm một `JSESSIONID` thủ công** song song với cookie container nếu không nắm rõ session manager và path. Sau `invalidate()`, một số container có thể cần response xóa cookie theo cấu hình thực tế; không giả định invalidate sẽ luôn xóa giá trị cookie khỏi browser ở mọi deployment.

### 22.4. Phân quyền vẫn là một bước khác

Trong `writeProfile`, ví dụ chỉ kiểm tra có identity trong session, **không chứng minh người đó được phép đọc một hóa đơn cụ thể**. Với endpoint `GET /invoices/42`, phải kiểm tra tenant/ownership/role/rules theo resource. Session chỉ giúp xác định caller, không thay authorization.

### 22.5. Framework session store có thể là local hoặc distributed

`HttpSession` không bắt buộc lưu trên một process. Nếu cần nhiều instances, chọn khả năng clustering/distributed session store phù hợp của framework/container; kiểm thử failover, serialization, timeout và invalidation. Đừng cho rằng một session cookie tự đồng bộ state giữa các backend instances.

## 23. Java 11+ HttpClient: CookieManager không phải session server

Một Java client có thể dùng `CookieManager` để nhận và gửi cookie, nhưng đây là **cookie jar ở client** — không phải server-side session store.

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

public final class ServerSessionHttpClientDemo {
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

        HttpResponse<String> loginResponse = client.send(
                login,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("Login status: " + loginResponse.statusCode());
        // Không in Set-Cookie hoặc session ID ra log.

        if (loginResponse.statusCode() != 200
                && loginResponse.statusCode() != 204
                && loginResponse.statusCode() != 303) {
            return;
        }

        HttpRequest account = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/account"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> accountResponse = client.send(
                account,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("Account status: " + accountResponse.statusCode());

        if (accountResponse.statusCode() == 401) {
            System.out.println("SID thiếu, hết hạn hoặc không được công nhận.");
        } else if (accountResponse.statusCode() == 403) {
            System.out.println("Không đủ quyền đối với resource.");
        }
    }
}
```

Ví dụ dùng URL giả định, không khẳng định endpoint thực sự tồn tại. `HttpClient` có thể gửi `Cookie` tự động theo jar và URI, nhưng **session validation nằm ở server**. Cũng không được cho rằng `CookieManager` triển khai mọi browser SameSite/third-party cookie/partition rule; Java HTTP client không phải Chrome/Safari/Firefox.

### 23.1. Redirect.NEVER có ý nghĩa gì?

Nếu login trả `303`, client ở ví dụ **không tự follow** `Location`. Bạn có thể quan sát status/response, rồi tạo GET tới một URI đã kiểm tra tin cậy. Với credentialed POST, việc auto-follow 307/308 sang host mới không tin cậy có thể làm lộ body, dù SID có HttpOnly.

### 23.2. Java không làm HttpOnly biến credential thành bí mật tuyệt đối

`HttpOnly` được định nghĩa cho việc hạn chế API phi-HTTP từ mã trang. Một chương trình Java nắm tham chiếu tới cookie object hoặc jar có thể đọc cấu trúc của nó theo quyền truy cập chương trình. **Không suy Java client có cùng security boundary như browser script**.

## 24. Thực hành cURL: cookie jar và server-session lookup

Các host `https://app.example.com` là ví dụ minh họa cú pháp; endpoint có thể không tồn tại. Chỉ thử trên **lab được phép** với credential test. File jar có thể chứa SID, cần bảo vệ và xóa an toàn.

### 24.1. Quan sát response sau login

```bash
curl -i 'https://app.example.com/login'
```

`-i` cho status, headers và body nếu có. Xem `Set-Cookie`, `Cache-Control`, `Location`. Không phải GET /login nào cũng phát SID.

### 24.2. Gửi login và lưu jar

```bash
# Lab only: username và password là dữ liệu giả.
curl -i \
  --cookie-jar session-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"student","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` thường gửi POST; `--cookie-jar` lưu cookie được cURL chấp nhận. **Không dùng password thật trực tiếp trên command line trong production**, vì có thể lộ qua shell history/process list.

### 24.3. Gửi lại session cookie qua jar

```bash
curl -i \
  --cookie session-lab.txt \
  'https://app.example.com/account'
```

Client chọn cookie dựa trên URI và những rule cURL hỗ trợ; server tra record. Nếu cURL gửi SID mà response `401`, session có thể hết hạn/revoked, không có record ở backend instance, hoặc invalid.

### 24.4. Quan sát gia hạn cookie

```bash
curl -i \
  --cookie session-lab.txt \
  --cookie-jar session-lab.txt \
  'https://app.example.com/account'
```

Khi server gửi Set-Cookie refresh, `--cookie-jar` giúp file phản ánh state mới sau response. Nếu server chỉ refresh Redis TTL và không gửi Set-Cookie, cookie file có thể không thay đổi; **đó không tự là lỗi**.

### 24.5. Logout và kiểm tra phiên cũ không còn quyền

```bash
curl -i \
  --cookie session-lab.txt \
  --cookie-jar session-lab.txt \
  -X POST \
  'https://app.example.com/logout'
```

`-X POST` chỉ thay method; trong ứng dụng thật endpoint có thể yêu cầu CSRF token, Origin, headers/body cụ thể. Lệnh này không bảo đảm logout thành công nếu không thỏa hợp đồng API.

Sau đó:

```bash
curl -i \
  --cookie session-lab.txt \
  'https://app.example.com/account'
```

Nếu server đã revoke session và browser/client xóa cookie đúng cách, protected endpoint nên từ chối truy cập chưa xác thực. **Chỉ thấy lệnh xóa cookie không chứng minh server đã revoke**; cần kiểm tra backend session state theo công cụ được phép.

### 24.6. Verbose log và cURL khác browser

`curl -v` có thể in `Cookie`, `Set-Cookie`, `Authorization` và secrets. Không chia sẻ raw logs, chỉ ghi cookie name/flags và request ID đã redact. cURL không thực thi CORS như browser và không nhất thiết mô phỏng SameSite, session restore, third-party restrictions hoặc partitioning. Một request cURL thành công không chứng minh frontend browser ở iframe cũng gửi cookie.

Trong Windows PowerShell 5.1, dùng `curl.exe` nếu `curl` là alias; dấu `\` nối dòng ở ví dụ là cú pháp shell Unix.

## 25. Browser DevTools: đọc Set-Cookie, Cookie và trạng thái phiên

Tên tab khác nhau theo browser/version nhưng thường có **Network** và **Application/Storage → Cookies**.

1. Mở Network trước khi login, giữ log qua redirects nếu cần.
2. Chọn `POST /login` và xem status, response `Set-Cookie`, `Location`, `Cache-Control`.
3. Xác nhận browser **có nhận/lưu cookie**; xem blocked reason nếu bị từ chối vì Secure, SameSite, prefix hoặc privacy policy.
4. Kiểm tra cookie name, Domain/host-only, Path, expiry, Secure, HttpOnly, SameSite.
5. Chọn request `GET /account` sau redirect, xem **request Cookie** có name của SID không (không copy giá trị thật).
6. Nếu request không có SID, kiểm tra host/path/scheme/SameSite/expiry/partition/credentials.
7. Nếu request **đã có SID** nhưng `401`, kiểm tra server-side session validation, TTL, revoke, routing, store availability và rotation.
8. Nếu có SID nhưng `403`, kiểm tra quyền tài nguyên/tenant và policy nghiệp vụ.
9. Nếu frontend JS không thấy SID trong `document.cookie`, xác minh `HttpOnly`; đây có thể là hành vi bảo mật đúng.
10. Nếu `response.headers.get("Set-Cookie")` là `null` trong browser Fetch, nhớ Set-Cookie là forbidden response-header name cho script; không có nghĩa browser không lưu cookie.
11. Nếu logout, xem server có trả Set-Cookie xóa đúng scope không và protected API còn chấp nhận SID không.
12. Nếu có nhiều tab/thành phần, kiểm tra SID rotation và response về không đúng thứ tự.
13. Nếu load balancer, kiểm tra backend nào xử lý request qua correlation IDs đã redact.
14. Không chụp/ghi SID thật vào ticket/chat; chỉ ghi metadata cần thiết, mask mọi secret.

### 25.1. Một thử nghiệm lab không cần secret thật

Server lab đặt:

```http
Set-Cookie: labSid=synthetic-not-authorized; Path=/; Secure; HttpOnly; SameSite=Lax
```

`document.cookie` không được hiển thị `labSid`; nhưng browser có thể gửi `Cookie: labSid=synthetic-not-authorized` tới endpoint cùng host/path/HTTPS phù hợp. Protected endpoint vẫn phải trả `401` nếu giá trị đó **không đại diện một session hợp lệ**.

### 25.2. Đừng đoán session server từ biểu tượng cookie browser

Browser DevTools cho biết client cookie state, **không trực tiếp cho biết Redis/DB session đã bị revoke hay không**. Muốn xác nhận, cần server logs/metrics đã redact hoặc công cụ admin được cấp quyền, và kết quả từ protected endpoint.

## 26. Cache, content negotiation và server-side session

### 26.1. Response cá nhân không nên bị chia sẻ qua CDN

Request:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Accept: application/json
Cookie: __Host-sid=R1

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","displayName":"Student"}
```

`private` hạn chế shared cache; `no-store` yêu cầu cache không lưu response/request liên quan. **Cookie session không tự làm một response tuyệt đối uncacheable**; cache key/policy của CDN vẫn cần cấu hình đúng để tránh dữ liệu user A bị trả cho user B.

### 26.2. Cookie Max-Age và HTTP Cache-Control max-age

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
Set-Cookie: locale=vi; Path=/; Max-Age=2592000

```

`Cache-Control: max-age=60` mô tả freshness của response, còn `Set-Cookie: Max-Age=2592000` yêu cầu browser lưu cookie khoảng 30 ngày. Cả hai khác **session store TTL**. Đừng dùng một con số `max-age` cho cả ba mục đích vì tên tương tự.

### 26.3. Content negotiation có thể dựa vào preference, không dựa vào SID

Một request:

```http
GET /help HTTP/1.1
Host: app.example.com
Accept: text/html
Accept-Language: en-US,en;q=0.8
Cookie: locale=vi; __Host-sid=R1

```

Server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Hướng dẫn tiếng Việt</body></html>
```

Việc chọn tiếng Việt từ `locale=vi` là **quyết định ứng dụng**; HTTP không bắt buộc cookie luôn ưu tiên `Accept-Language`. `Vary: Cookie` có thể gây cache fragmentation khi Cookie chứa SID riêng cho từng user; cân nhắc URI theo ngôn ngữ hoặc cache key tối ưu cho nội dung công khai.

### 26.4. Session object không thay business data store

Không dùng một SessionRecord lưu toàn bộ danh sách hàng hóa hoặc lịch sử tài khoản như nguồn sự thật lâu dài. Session nên chứa thông tin vừa đủ để nhận diện caller và context ngắn hạn; dữ liệu nghiệp vụ nên nằm trong database với kiểm soát quyền phù hợp.

## 27. HTTP/1.1, HTTP/2, HTTP/3 và lỗi truyền tải

| Giao thức | Truyền thông điệp | Liên quan session |
|---|---|---|
| **HTTP/1.1** | Start-line, headers, body; có thể giữ TCP connection | SID được gửi qua Cookie theo request |
| **HTTP/2** | Pseudo-headers, HEADERS/DATA frames, multiplex streams | SID không gắn với một stream hoặc TCP connection |
| **HTTP/3** | HTTP semantics qua QUIC streams | QUIC connection ID không phải session login |
| HTTPS/TLS | Bảo mật kênh vận chuyển | Secure cookie chỉ hạn chế kênh, không xác minh SID |

Một diễn giải HTTP/2:

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /api/me
cookie = __Host-sid=R1
```

Session store không nên suy identity từ việc hai HTTP/2 requests dùng cùng stream group, cùng socket hoặc cùng QUIC connection. **Mỗi protected request cần xác thực credential và kiểm tra quyền**.

### 27.1. HTTP status và transport exception

| Hiện tượng | Đọc thế nào? |
|---|---|
| `401 Unauthorized` | Request thiếu/sai/hết phiên hoặc cần xác thực |
| `403 Forbidden` | Caller không được phép truy cập tài nguyên/operation |
| `400 Bad Request` | Request contract/cookie syntax có thể không hợp lệ |
| `431 Request Header Fields Too Large` | Header quá lớn, có thể do nhiều cookies |
| `502 Bad Gateway` | Gateway/upstream không đáp ứng đúng |
| `504 Gateway Timeout` | Gateway timeout; origin có thể đã xử lý |
| CORS error trong browser | Có thể script không được đọc response dù server đã xử lý |
| DNS/TLS/TCP/QUIC failure trước response | **Không có HTTP status để đọc** |

**Không gán `401` chỉ vì SameSite hoặc session timeout khi chưa xem request Cookie và server validator.** Một `504` sau POST cũng không chứng minh transaction chưa commit.

### 27.2. Retry POST không được bảo vệ bởi session ID

```mermaid
sequenceDiagram
    participant C as Client
    participant S as App
    participant D as Database
    C->>S: POST /orders + Cookie sid=R1
    S->>D: Commit order O-101
    D-->>S: Thành công
    S--xC: Response timeout/mất
    C->>S: Retry POST + cùng Cookie sid=R1
    S->>D: Có thể tạo thêm order O-102
```

SID xác định caller/session, **không phải operation ID hoặc idempotency key**. Khi response bị mất, client không biết request đầu đã commit chưa; với POST có side effects, cần đối soát operation và `Idempotency-Key` nếu API hỗ trợ, kết hợp transaction/unique constraints ở server.

### 27.3. Redirect và retry không tự gia hạn session

Một redirect qua 302/303 hoặc một retry do gateway không đồng nghĩa server đã refresh idle TTL, cookie Max-Age hoặc rotate SID. Những hành vi đó chỉ xảy ra khi server/framework có logic tương ứng và request được xử lý hợp lệ.


## 28. Server-side session so với token tự chứa như JWT

Không phải mọi hệ thống có cookie đều dùng server-side session. Có thể lưu **opaque SID** tra store, hoặc chứa một **token tự mang claims** (ví dụ JWT có chữ ký) trong cookie/header. Đây là hai hướng thiết kế khác nhau.

| Tiêu chí | Opaque SID + server-side session | Signed JWT/access token tự chứa |
|---|---|---|
| Credential browser gửi | Mã ngẫu nhiên opaque | Token có cấu trúc, claims và chữ ký |
| Nơi giữ user session state chủ yếu | Store do server kiểm soát | Token có claims, server xác minh chữ ký và các điều kiện |
| Kiểm tra hết hạn | Server record TTL/deadline và revocation | `exp`/`nbf` và validation policy; có thể thêm revoke store |
| Thu hồi tức thì | Thường dễ hơn: revoke/delete record | Cần bổ sung state như denylist/version hoặc hạn token ngắn |
| Quy mô | Thường cần session lookup hoặc cache | Có thể tránh lookup mỗi request, nhưng vẫn cần key/authorization checks |
| Metadata/PII trên client | Chỉ cần SID opaque | Claims có thể đọc được; **signed không đồng nghĩa encrypted** |
| Cookie attributes | Secure/HttpOnly/SameSite nếu chứa SID | Cũng cần nếu JWT nằm trong cookie |
| CSRF | Có nếu browser tự đính kèm cookie | Có nếu browser tự đính kèm JWT qua cookie |
| XSS | HttpOnly hạn chế đọc SID, không ngăn script gọi API | Cùng rủi ro nếu JWT ở cookie; JS storage có trade-off khác |

### 28.1. JWT trong cookie vẫn cần server validation

Nếu cookie còn `Max-Age=604800` nhưng JWT trong nó có `exp` hết sau 15 phút, browser có thể gửi JWT đã hết hạn nhiều lần; backend phải **từ chối theo token validation**. Ngược lại token còn hạn mà browser xóa cookie thì request không còn token từ cookie ấy.

### 28.2. Không coi “stateless” nghĩa là không có state nào ở server

Một ứng dụng vẫn phải kiểm tra quyền tài nguyên, trạng thái account, khóa ký, refresh-token rotation, revocation hoặc dấu hiệu rủi ro. Token tự chứa có thể giảm lookup của một phần xác thực, nhưng **không thay domain authorization**.

### 28.3. Session store cũng có thể dùng token có cấu trúc làm lookup key

Không có một ranh giới cứng “cookie = session” và “Authorization header = JWT”. Vị trí truyền credential, hình thức credential và mô hình xác minh server là **ba trục thiết kế khác nhau**.

### 28.4. “Remember me” cần thiết kế credential riêng nếu dùng lâu dài

Nếu user cần được nhận diện lại sau khi session ngắn hạn hết, có thể dùng **remember-me/refresh credential riêng**, lifetime/rotation/revocation chặt, để cấp session mới. Không đơn giản tăng Max-Age SID lên một năm rồi bỏ server-side absolute timeout. Với ứng dụng nhạy cảm, cần reauthentication/MFA cho một số thao tác dù remember-me credential vẫn hợp lệ.

## 29. Chẩn đoán lỗi phiên phía máy chủ theo từng lớp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Login trả `200`/`303` nhưng request sau thiếu Cookie | Set-Cookie bị chặn hoặc scope sai | DevTools blocked reason, Domain/Path/Secure/SameSite |
| Cookie SID có nhưng `401` | Session record hết hạn/revoked/không tồn tại | Kiểm tra store, TTL, rotation và validator |
| Cookie SID có nhưng `403` | Caller thiếu quyền resource | Kiểm tra authorization/tenant/role |
| GET /account tạo một session mới mỗi lần | Code dùng `getSession(true)` ở đường đọc | Dùng `getSession(false)` khi chỉ muốn kiểm tra |
| Login xong attacker vẫn dùng SID anonymous cũ | Không regenerate/rotate SID | Chống session fixation lúc login |
| Logout ở một tab, tab khác vẫn được phép | Backend chưa revoke hoặc validation cache stale | Revoke session nhất quán, kiểm tra race |
| Logout xong browser vẫn gửi SID cũ | Xóa cookie sai Path/Domain hoặc container không clear | Xóa scope thực và session store |
| Logout rồi “tự đăng nhập lại” | Remember-me/refresh token chưa revoke | Kiểm tra tất cả credential lifecycles |
| Browser có cookie 7 ngày nhưng `401` sau 30 phút | Server idle timeout | Đọc backend TTL thay vì Max-Age |
| Cookie mất khi browser restart | Cookie/session storage policy | Thiết kế login flow, không trông cậy restore |
| Request chuyển node B rồi `401` | Store ở RAM node A, thiếu shared store/sticky config | Dùng shared store hoặc routing hợp lý |
| Restart deployment làm mọi user logout | Process-local session state bị mất | Chọn persistence/distributed store |
| Redis eviction làm user logout bất ngờ | Store capacity/eviction policy | Monitoring memory, persistence/failover |
| Refresh sau logout làm session sống lại | Race read–modify–write | Atomic validation/refresh và revocation monotonic |
| Session chết sớm ở một node | Clock skew, config TTL khác nhau | Đồng bộ time source/config, shared policy |
| Background polling giữ user login vô hạn | Mọi request đều kéo idle TTL | Chỉ đếm hoạt động hợp lệ, absolute timeout |
| Multi-tab thay SID gây `401` ngẫu nhiên | Rotation race, response cũ ghi cookie | Cơ chế transition và kiểm tra response order |
| Header Cookie quá lớn, `431` | Quá nhiều cookies hoặc SID chứa dữ liệu lớn | Giảm cookie size/count, opaque SID |
| SID lộ qua server/proxy log | Logging Cookie/Set-Cookie chưa redact | Mask secrets, bảo vệ telemetry |
| SID bị gửi tới docs subdomain | Cookie Domain quá rộng | Host-only/`__Host-`, tách trust boundary |
| Session bị đọc từ JavaScript | Cookie thiếu HttpOnly | Server phát HttpOnly cookie; sửa XSS |
| Cookie gửi trên HTTP production | Thiếu Secure/HSTS/HTTPS policy | Bắt buộc HTTPS và Secure, kiểm tra proxy |
| SameSite Strict vẫn chịu request từ preview subdomain | Request same-site | CSRF token, Origin checks, subdomain trust |
| SPA gọi API sibling mà thiếu Cookie | Host-only sai host, thiếu credentials include | API-owned cookie/BFF, Fetch credentials |
| SPA request đến API nhưng JS CORS error | ACAO/ACAC/cross-origin policy sai | Cấu hình CORS, xem request thực |
| OIDC callback POST không có correlation cookie | Explicit Lax không gửi ở cross-site POST | Điều chỉnh flow/state, không hạ toàn bộ SID xuống None |
| CDN trả account của user khác | Shared cache key/policy sai | `private`/`no-store`, cache key và authorization |
| `502`/`504` sau giao dịch | Gateway/upstream failure; origin có thể đã commit | Đối soát operation trước retry |
| Java client khác browser về SameSite | Java CookieManager không mô phỏng browser | Test user agent thật theo context |
| TLS certificate fail | Kết nối bị chặn trước HTTP response | Sửa certificate/trust store, không disable validation |
| Session record chứa quá nhiều dữ liệu | Session bị dùng thay business DB | Chỉ lưu authentication context tối thiểu |

### 29.1. Quy trình 16 bước

1. **Chọn request thực tế** có lỗi, ghi URL scheme/host/port/path và method.
2. Ghi source context: top-level site, iframe, SPA fetch, redirect hay form.
3. Trong response login, đọc **Set-Cookie** thật và status/`Location`.
4. Kiểm tra browser đã chấp nhận cookie, thời hạn và blocked reason.
5. Kiểm tra **cookie host-only/Domain**, `Path` và `Secure`.
6. Kiểm tra `HttpOnly`, `SameSite`, partition/privacy và Fetch credentials.
7. Trong **request Cookie**, xem name SID có được gửi không, **không log value thật**.
8. Nếu thiếu SID, xác định browser/proxy/client đã bỏ ở đâu.
9. Nếu có SID, backend có parse đúng cookie (kể cả duplicate names) không?
10. Session record có tồn tại trong store của backend instance đó không?
11. Kiểm tra idle/absolute deadline, account disabled, revoke/rotation state.
12. Kiểm tra authorization của resource/tenant; phân biệt `401` và `403`.
13. Nếu nhiều nodes/tabs, kiểm tra race, affinity, store consistency và correlation IDs.
14. Nếu redirect/SSO, kiểm tra host sở hữu cookie, callback method và state validation.
15. Nếu cache/proxy, kiểm tra `Cache-Control`, cache key, HSTS/TLS trust và log redaction.
16. Nếu có timeout/CORS error sau POST, **đối soát operation trước retry**; không kết luận giao dịch thất bại từ việc không nhận response.

## 30. Câu hỏi tự kiểm tra

**Câu 1.** Server-side session và session cookie có phải cùng một thứ không?

*Đáp án:* Không. Session cookie là cách browser giữ cookie theo browsing session; server-side session là record xác thực do backend quản lý.

**Câu 2.** SID trong cookie có phải nguyên object session không?

*Đáp án:* Trong mô hình này không. Nó là opaque handle giúp server tìm record; session data ở server.

**Câu 3.** Có `Cookie: sid=R` thì người dùng chắc chắn đã đăng nhập không?

*Đáp án:* Không. Server phải kiểm tra R tồn tại, chưa hết hạn/revoke và quyền của caller.

**Câu 4.** Vì sao SID nên có entropy cao?

*Đáp án:* Để attacker khó đoán SID hợp lệ; SID thường là bearer credential.

**Câu 5.** Có nên làm SID bằng `userId + timestamp` không?

*Đáp án:* Không. Dễ dự đoán và không phù hợp làm secret.

**Câu 6.** Java nên dùng API nào để sinh byte ngẫu nhiên bí mật cho SID?

*Đáp án:* `java.security.SecureRandom`; encoding có thể dùng Base64url.

**Câu 7.** Base64url có tự tạo entropy không?

*Đáp án:* Không. Nó chỉ mã hóa byte đầu vào; entropy đến từ CSPRNG.

**Câu 8.** Có cần đưa role/admin vào cookie SID không?

*Đáp án:* Không. SID nên opaque; quyền phải do backend xác minh từ nguồn đáng tin.

**Câu 9.** Một response nào dùng để đặt cookie?

*Đáp án:* Response `Set-Cookie`; request dùng `Cookie` để gửi lại name/value.

**Câu 10.** Request `Cookie` có gửi thêm `HttpOnly` và `Secure` không?

*Đáp án:* Không. Browser áp dụng flags trước khi chọn cookie.

**Câu 11.** Vì sao rotate SID khi user login?

*Đáp án:* Để ngăn session fixation, tránh dùng lại SID attacker có thể đã biết trước khi xác thực.

**Câu 12.** Session fixation khác hijacking thế nào?

*Đáp án:* Fixation là khiến victim login trên SID đã biết; hijacking là chiếm/lợi dụng SID phiên hợp lệ.

**Câu 13.** `HttpOnly` có khiến XSS không thể gọi API không?

*Đáp án:* Không. Nó ngăn script đọc SID qua cookie API, nhưng browser vẫn có thể gửi cookie vào request do script khởi tạo.

**Câu 14.** `Secure` có thay thế HTTPS certificate validation không?

*Đáp án:* Không. Secure giới hạn gửi cookie; TLS/certificate validation bảo vệ và xác thực kênh.

**Câu 15.** `SameSite=Lax` có thay CSRF token không?

*Đáp án:* Không. Lax có ngoại lệ top-level safe navigation và không ngăn mọi same-site sibling attacks.

**Câu 16.** Cookie host-only của app có tự gửi sang API sibling không?

*Đáp án:* Không. Host matching độc lập với site/origin context.

**Câu 17.** Hai HTTPS subdomains là same-site nhưng khác origin, frontend fetch muốn gửi API cookie cần gì?

*Đáp án:* Cookie phải thuộc API/scope phù hợp, Fetch credentials include và các cookie/CORS policies thích hợp.

**Câu 18.** Server nhận Cookie từ client có thể tin cookie ấy từng được đặt HttpOnly không?

*Đáp án:* Không từ riêng request Cookie; client tự viết có thể tạo header.

**Câu 19.** Cookie Max-Age 7 ngày có bảo đảm session server còn 7 ngày không?

*Đáp án:* Không. Backend áp dụng TTL/revocation độc lập.

**Câu 20.** Idle timeout khác absolute timeout thế nào?

*Đáp án:* Idle tính theo hoạt động được policy công nhận; absolute cap tính từ thời điểm cố định dù liên tục hoạt động.

**Câu 21.** Một GET mang cookie có tự gia hạn Redis TTL không?

*Đáp án:* Không. Backend phải thực hiện refresh theo logic, không do HTTP Cookie header.

**Câu 22.** Refresh server TTL có tự gia hạn browser cookie Max-Age không?

*Đáp án:* Không. Cần response Set-Cookie mới nếu muốn renew cookie.

**Câu 23.** Rotate SID có giống gia hạn TTL không?

*Đáp án:* Không. Rotate thay credential/ID; gia hạn TTL thay deadline của record hoặc cookie.

**Câu 24.** Tại sao logout phải revoke SID ở backend?

*Đáp án:* Để SID cũ không còn được chấp nhận, kể cả khi đã bị copy sang client khác.

**Câu 25.** `Set-Cookie: sid=; Max-Age=0` có chắc xóa mọi cookie tên sid không?

*Đáp án:* Không. Cần đúng name, Domain/host-only, Path và partition context nếu có.

**Câu 26.** Logout ở một thiết bị có tự đăng xuất mọi thiết bị không?

*Đáp án:* Không mặc định. Mỗi thiết bị có thể có SID riêng; cần policy revoke all.

**Câu 27.** User thay password có bắt buộc từ góc độ HTTP mọi session đều tự hết hạn không?

*Đáp án:* Không do HTTP; ứng dụng phải chủ động thực thi security policy.

**Câu 28.** Khi có 3 application instances dùng memory riêng, một SID có luôn hoạt động trên mọi instance không?

*Đáp án:* Không. Cần shared session store/replication hoặc routing affinity phù hợp.

**Câu 29.** Sticky session có đảm bảo failover không mất login không?

*Đáp án:* Không. Nếu state chỉ ở RAM node cũ, node chết vẫn có thể mất session.

**Câu 30.** Vì sao refresh và logout cần atomic coordination?

*Đáp án:* Tránh một request refresh cũ vô tình hồi sinh session đã revoke.

**Câu 31.** `request.getSession(false)` trong Servlet có lợi gì khi check login?

*Đáp án:* Nó không tạo session mới nếu chưa có, phù hợp để kiểm tra protected endpoint.

**Câu 32.** `HttpSession.setMaxInactiveInterval(1800)` dùng phút hay giây?

*Đáp án:* Giây — 1.800 giây là 30 phút.

**Câu 33.** `session-timeout` trong cấu hình web.xml thường tính bằng gì?

*Đáp án:* Phút theo Servlet configuration; cần phân biệt API setMaxInactiveInterval.

**Câu 34.** Java CookieManager có phải server session store không?

*Đáp án:* Không. Nó là client-side cookie jar, không xác minh người dùng ở backend.

**Câu 35.** cURL gửi SID thành công có chứng minh browser cross-site iframe cũng gửi không?

*Đáp án:* Không. CORS/SameSite/third-party cookie policies của browser khác cURL.

**Câu 36.** Cookie có ở request nhưng backend trả `403`, nên kiểm tra gì?

*Đáp án:* Quyền đối với resource/tenant/operation; không chỉ cookie scope.

**Câu 37.** Cookie có ở request nhưng backend trả `401`, nên kiểm tra gì?

*Đáp án:* SID validation, session expiry, revocation, store/routing, rotation hoặc account status.

**Câu 38.** Session cookie có tự làm response profile uncacheable không?

*Đáp án:* Không. Cần Cache-Control/cache key/authorization phù hợp.

**Câu 39.** Có thể xem QUIC connection ID là user session ID không?

*Đáp án:* Không. Transport connection khác application authentication session.

**Câu 40.** POST tạo đơn bị `504` rồi client retry cùng SID, có chắc không trùng đơn không?

*Đáp án:* Không. SID không phải idempotency key; cần đối soát operation và xử lý retry theo API contract.

## 31. Ghi nhớ để áp dụng

**Server-side session = trạng thái xác thực được backend kiểm soát; SID trong cookie = mã tham chiếu opaque để tìm trạng thái đó.** Browser gửi `Cookie: sid=...` theo URL và policy, nhưng server **luôn phải kiểm tra record còn hiệu lực, chưa revoke và caller có quyền**. Cookie, request headers, host names và port đều không tự chứng minh authentication.

**SID là bearer credential nhạy cảm.** Hãy sinh đủ entropy bằng CSPRNG, không dùng user ID/timestamp làm SID; giữ secret trong cookie `Secure`, `HttpOnly`, `SameSite` phù hợp, ưu tiên host-only/`__Host-`, HTTPS và log redaction. **Rotate SID khi login** để chống fixation; quản lý expiry, revoke/logout, đa thiết bị và reauthentication ở server.

**Đừng trộn ba vòng đời:** cookie expiration ở browser, idle/absolute TTL ở server và token/credential rotation. Gia hạn một vòng đời không tự gia hạn vòng đời khác. Khi chạy nhiều backend instances, cần thiết kế store/replication hoặc routing nhất quán; xử lý race giữa logout và refresh để không hồi sinh phiên đã thu hồi.

**Phân biệt đúng lỗi và tầng xử lý.** `401` thường liên quan xác thực, `403` liên quan quyền, CORS liên quan browser response visibility, `502/504` liên quan gateway, DNS/TLS/QUIC có thể chưa tạo HTTP response. SID không biến POST thành idempotent và không bảo đảm thanh toán exactly once. Với profile/response cá nhân, cấu hình cache để tránh lộ dữ liệu qua CDN.

Khi debug, lần theo **request URL/method → response Set-Cookie → browser cookie jar → request Cookie → session lookup/expiry/revoke → authorization → status/body/redirect/cache**, ghi lại request ID và metadata đã **redact**. Hãy kiểm thử ở browser thật với credentials và domain scope phù hợp; đừng chỉ dựa vào kết quả cURL/Java.

### Tài liệu chuẩn và nguồn tham khảo

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): `Set-Cookie`/`Cookie`, lưu/chọn cookie, các thuộc tính Secure/HttpOnly/Domain/Path/expiry.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): method, status, authentication semantics và redirect.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Cache-Control, shared cache, Vary và private/no-store.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): signed token claims, `exp`/`nbf` và định dạng JWT.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): session/persistent cookie và cơ chế browser.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Secure, HttpOnly, SameSite, prefix, Max-Age và Expires.
- [MDN — HTTP response status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status): phân biệt các nhóm status HTTP.
- [Fetch Standard](https://fetch.spec.whatwg.org/): browser credentials mode, CORS và cookie restrictions.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): `HttpSession`, timeout và session cookie configuration.
- [Java SE — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): tạo số ngẫu nhiên bảo mật.
- [Java SE — CookieManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/CookieManager.html): quản lý cookies của Java HTTP client.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): SID entropy, rotation, fixation, timeout và revocation.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication policies và reauthentication.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF defense.
- [OWASP — Cross-Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): XSS defense bổ trợ HttpOnly.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): các phiên bản HTTP truyền cùng semantics cookie.
