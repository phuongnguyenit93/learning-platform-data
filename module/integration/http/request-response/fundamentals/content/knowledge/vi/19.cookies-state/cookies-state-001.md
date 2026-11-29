# HTTP stateless và nhu cầu ghi nhớ người dùng hoặc tiến trình nghiệp vụ

HTTP là giao thức **request–response**: client gửi request gồm method, URI đích, headers và có thể có content; server xử lý rồi trả status, headers và có thể có response content. Theo mô hình cơ bản, **mỗi request HTTP độc lập về ngữ nghĩa**: HTTP không tự cung cấp một “bộ nhớ người dùng” để server ngầm hiểu rằng request hiện tại thuộc cùng người hay cùng quy trình với request trước. Đây là điều thường được gọi là **HTTP stateless**.

Thế nhưng các ứng dụng thực tế phải nhớ rất nhiều thứ: người dùng đã đăng nhập chưa, giỏ hàng chứa sản phẩm gì, hồ sơ đã qua những bước nào, token nào bị thu hồi, đơn hàng đã thanh toán chưa. Tính stateless của HTTP **không cấm lưu trạng thái trên server** và không cản việc liên kết các request. Ứng dụng có thể dùng **cookie, session ID, token, database, cache/session store và business resource ID** để mang ngữ cảnh qua các lần trao đổi.

Ví dụ, sau khi đăng nhập, server có thể trả `Set-Cookie: __Host-sid=...; Path=/; Secure; HttpOnly; SameSite=Lax`. Browser lưu cookie và gửi `Cookie: __Host-sid=...` trong request phù hợp. Server xác thực SID, tìm session và kiểm tra quyền. **HTTP vẫn stateless ở tầng giao thức**: request sau tự mang dữ liệu cần thiết để ứng dụng biết session nào, chứ không phụ thuộc vào TCP connection cũ.

Bài thuộc chương **Cookie và trạng thái** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Bài tập trung vào hành trình HTTP request-response qua URL, method, status code, header, body, các phiên bản và kết nối; đồng thời giải thích cache, redirect, content negotiation và lỗi truyền tải trong các tình huống duy trì user/workflow state.

Sau bài học, bạn có thể:

- Giải thích chính xác **HTTP stateless**, phân biệt với server không lưu dữ liệu, kết nối không được tái sử dụng hay ứng dụng không có phiên.
- Phân biệt **cookie**, **session identifier**, **server-side session**, **signed token**, **trạng thái nghiệp vụ** và **state của kết nối**.
- Đọc luồng `Set-Cookie`/`Cookie`, hiểu Domain, Path, Secure, HttpOnly, SameSite, Max-Age, Expires và cookie prefix.
- Thiết kế hành trình đăng nhập → gọi API có phiên → đăng xuất; giỏ hàng; workflow nhiều bước có version.
- Phân tích rủi ro CSRF, XSS, session fixation, duplicate POST, cache chứa dữ liệu cá nhân, nhiều server instance và third-party cookie policies.
- Thực hành cURL cookie jar, Java HttpClient CookieManager, lỗi `401`/`403`/`412` và các tình huống transport không có HTTP status.

## 1. “Stateless” nói về ngữ nghĩa request, không nói rằng server không được lưu gì

Giả sử server nhận hai request:

```http
GET /products/42 HTTP/1.1
Host: shop.example.com
Accept: application/json

```

```http
GET /cart HTTP/1.1
Host: shop.example.com
Accept: application/json

```

Chỉ từ hai request này, HTTP không cho server một bằng chứng mặc định rằng **cùng người dùng** đã gửi cả hai. Cùng địa chỉ IP có thể là nhiều người qua NAT; khác địa chỉ IP vẫn có thể là một người đổi mạng; hai request có thể đi qua proxy hoặc load balancer khác nhau.

| Phát biểu | Đánh giá | Lý do |
|---|---|---|
| “HTTP không tự tạo một user session bắt buộc xuyên request.” | **Đúng** | Ứng dụng phải tự xây cơ chế phiên |
| “HTTP stateless nên server không được dùng database.” | **Sai** | Server có thể lưu user, order, cart, audit và session |
| “HTTP stateless nên không thể có đăng nhập.” | **Sai** | Cookie/token/session cho phép xác thực liên request |
| “HTTP stateless tức là mỗi request mở TCP mới.” | **Sai** | Có HTTP/1.1 persistent connection, HTTP/2–3 multiplexing |
| “Cookie làm HTTP trở thành giao thức stateful bắt buộc.” | **Sai** | Cookie là cơ chế state management trên request/response |
| “GET sau login tự được quyền truy cập vì cùng socket.” | **Sai** | Phải xác minh credential và authorization của request ấy |
| “User session hết hạn thì order trong database cũng bị xóa.” | **Sai** | State đăng nhập khác state tài nguyên nghiệp vụ |

### 1.1. HTTP state khác TCP/TLS/QUIC connection state

HTTP/1.1 có keep-alive; HTTP/2 có nhiều stream trên một TCP connection; HTTP/3 dùng QUIC. Các kết nối này giữ thông tin tầng vận chuyển, **không tương đương danh tính user ứng dụng**.

```text
HTTP request 1 → App instance A → HTTP response 1
HTTP request 2 → App instance B → HTTP response 2
                         |
       Cùng user? Chỉ biết khi request 2 có credential
       và server B xác minh credential hợp lệ.
```

Một user có thể đổi Wi-Fi sang mạng di động, mở TCP connection mới và vẫn đăng nhập nhờ cookie hợp lệ. Ngược lại, HTTP proxy có thể tái sử dụng connection nhưng không được coi các request của hai user là cùng một danh tính.

### 1.2. Stateless không có nghĩa “không có lịch sử”

`GET /orders/42` có thể đọc một đơn hàng tạo từ hôm qua. Đó là **trạng thái tài nguyên** trong database. HTTP không tự ghi nhớ **ai** tạo đơn, **ai** đang đọc đơn, hay thao tác hiện tại là bước số mấy của một workflow, nếu ứng dụng không thiết kế identity và state phù hợp.

## 2. Năm loại state nên phân biệt ngay từ đầu

| Loại | Ví dụ | Nơi lưu thường gặp | Vòng đời |
|---|---|---|---|
| **Resource state** | Order đã `PAID`, số lượng kho `8` | Database/event store | Theo nghiệp vụ |
| **Authentication/session state** | User `u42` đã login, SID còn hiệu lực | Session store/token | Theo đăng nhập, timeout, logout |
| **UI preference state** | Theme tối, locale `vi` | Cookie, browser, profile DB | Theo thiết bị hoặc tài khoản |
| **Workflow state** | Draft → Reviewed → Submitted | Database/workflow engine | Theo tiến trình nghiệp vụ |
| **Connection state** | TLS keys, TCP socket, HTTP/2 stream | Client/proxy/transport | Theo kết nối/stream |

Ví dụ một user có thể có:

```text
User u42
  ├── Session S-A trên laptop
  ├── Session S-B trên điện thoại
  ├── Cart C-17 chưa đặt hàng
  ├── Workflow W-101 đang ở trạng thái REVIEWED
  └── Order O-99 đã thanh toán
```

**Session ID không phải cart ID, cart ID không phải order ID, và workflow ID không tự chứng minh quyền truy cập.** Các định danh liên quan nhau qua logic ứng dụng nhưng không nên đồng nhất.

## 3. Vì sao IP, User-Agent hoặc userId trong URL không đủ để nhớ user?

Những cách nhận diện thiếu tin cậy:

- **IP address:** nhiều người chung NAT, mobile IP có thể đổi, reverse proxy che IP thật.
- **User-Agent:** dễ trùng và giả mạo; mô tả phần mềm, không xác thực cá nhân.
- **Query `?userId=u42`:** client tự sửa thành `u43`; đó là dữ liệu đầu vào, không phải quyền.
- **URI `/users/u42`:** chọn resource, không chứng minh caller là u42.
- **Cùng TCP connection:** không có đảm bảo một connection = một user.
- **Session cookie chưa xác minh:** việc thấy cookie không chứng minh phiên còn tồn tại hay có quyền.

Phản ví dụ:

```http
GET /account?userId=u42 HTTP/1.1
Host: app.example.com

```

Nếu server trả dữ liệu cá nhân chỉ dựa vào query parameter, caller có thể cố đọc tài khoản khác. Hợp đồng đúng cần **xác thực danh tính từ credential hợp lệ** và **ủy quyền trên đúng resource**.

## 4. Cookie: cách truyền một mảnh thông tin giữa hai request

Cookie là cơ chế HTTP state management được mô tả trong RFC 6265 và các thực tiễn browser hiện đại. Server trả `Set-Cookie`; user agent có thể lưu và gửi lại `Cookie` ở request sau khi phù hợp scope và policy.

Ví dụ response:

```http
HTTP/1.1 200 OK
Content-Type: text/html
Set-Cookie: theme=dark; Path=/; Max-Age=2592000; SameSite=Lax
Cache-Control: private

<html><body>Preferences</body></html>
```

Một request tiếp theo:

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Cookie: theme=dark

```

Cookie `theme` chỉ là preference. **Cookie không mặc định là session, không tự được mã hóa hay ký, và không tự cấp quyền truy cập.**

### 4.1. Set-Cookie khác Cookie

| Header | Hướng | Chức năng |
|---|---|---|
| **`Set-Cookie`** | Response từ server | Đề nghị client lưu/cập nhật/xóa cookie |
| **`Cookie`** | Request từ client | Gửi các cặp `name=value` đủ điều kiện |
| **`Authorization`** | Request từ client | Credential theo HTTP auth/token; không phải Cookie |
| **`Cache-Control`** | Request/response | Chỉ dẫn caching, không tự quyết định session |
| **`Location`** | Response | URI redirect hoặc tài nguyên mới tùy status |

Ví dụ:

```http
Set-Cookie: __Host-sid=opaque-session-token; Path=/; Secure; HttpOnly; SameSite=Lax
```

Sau đó:

```http
Cookie: __Host-sid=opaque-session-token
```

Browser **không gửi lại** `Secure`, `HttpOnly`, `SameSite` trong request header Cookie; chúng là **thuộc tính lưu trữ/điều kiện gửi**.

### 4.2. Nhiều cookie cần Set-Cookie riêng

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Lax
```

**Không gộp các Set-Cookie thành một header ngăn cách bởi dấu phẩy** như một danh sách thông thường, vì cú pháp cookie có các quy tắc đặc biệt, đặc biệt đối với thời gian `Expires`. Một request có thể mang các cặp tương ứng:

```http
Cookie: __Host-sid=opaque-id; locale=vi
```

Không tự chép cookie từ JavaScript vào query string; session ID cần được bảo vệ như credential.

## 5. Những thuộc tính cookie cốt lõi

```http
Set-Cookie: name=value; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

| Thuộc tính | Vai trò | Điều dễ hiểu sai |
|---|---|---|
| `Path=/` | Giới hạn đường dẫn mà cookie đủ điều kiện được gửi | **Không phải ranh giới authorization** |
| `Domain=example.com` | Cho scope tới domain và subdomain thích hợp | Chia sẻ quá rộng làm tăng bề mặt tấn công |
| Không có Domain | Tạo cookie **host-only** theo host phát cookie | Không tự gửi tới subdomain khác |
| `Secure` | Chỉ gửi cookie qua kênh bảo mật theo user agent | Không tự mã hóa cookie khi lưu trên thiết bị |
| `HttpOnly` | Ngăn JS đọc/sửa cookie bằng `document.cookie` | Cookie vẫn được gửi ở request phù hợp |
| `SameSite=Strict` | Giới hạn cookie trong cross-site contexts | Có thể ảnh hưởng điều hướng từ link bên ngoài |
| `SameSite=Lax` | Cho phép một số cross-site top-level navigation an toàn | Không thay thế toàn bộ CSRF protection |
| `SameSite=None; Secure` | Cho phép xem xét cookie trong cross-site contexts | Browser privacy policy vẫn có thể chặn |
| `Max-Age=1800` | Thời hạn tồn tại tính bằng giây | Khác TTL của session store |
| `Expires=<date>` | Thời điểm hết hạn tuyệt đối | Phụ thuộc quy tắc browser/đồng hồ |
| Không có Max-Age/Expires | Session cookie theo policy user agent | Không đảm bảo đóng tab là cookie biến mất ngay |

### 5.1. Host-only và Domain

Nếu `app.example.com` trả:

```http
Set-Cookie: sid=opaque-a; Path=/; Secure; HttpOnly
```

cookie không có Domain sẽ gắn với host của response. Nó **không tự có scope trên `api.example.com`**. Nếu server chủ ý chia sẻ:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; SameSite=Lax
```

cookie có thể được gửi tới subdomain phù hợp. Server không thể dùng Domain tùy ý để đặt cookie cho domain không liên quan hoặc public suffix; browser áp dụng domain matching rules.

**Không mở rộng Domain cho SID chỉ để “cho tiện”** nếu các subdomain có mức tin cậy khác nhau. Cookie host-only kết hợp prefix phù hợp thường giúp giảm rủi ro bị tác động từ subdomain.

### 5.2. Path không phải tường bảo mật

`Path=/admin` chỉ giới hạn request path cookie đi kèm, **không** bảo đảm ứng dụng ở `/public` không bao giờ tác động đến dữ liệu `/admin`. Cần authentication, authorization và tổ chức trust boundaries rõ ràng.

### 5.3. Secure và HttpOnly khác nhau

- **Secure** hạn chế gửi cookie qua kết nối không bảo mật, thường dùng HTTPS.
- **HttpOnly** ngăn script thông thường đọc cookie qua `document.cookie`, giảm một hình thức lộ SID khi có XSS.

Cả hai **không ngăn mọi XSS**: script độc hại chạy trong origin vẫn có thể thực hiện request mang cookie phù hợp. Cả hai cũng **không thay CSRF protection hoặc server-side authorization**.

### 5.4. SameSite và các giới hạn

- **Strict:** hạn chế gửi cookie trong cross-site contexts.
- **Lax:** vẫn cho một số cross-site top-level navigations dùng phương thức safe; **GET có side effect nguy hiểm dù có Lax**.
- **None:** các browser hiện đại yêu cầu Secure khi đặt; third-party cookie controls vẫn có thể chặn.

SameSite dựa trên **site context**, không giống hệt origin. `https://app.example.com` và `https://api.example.com` khác origin nhưng có thể same-site nếu scheme/registrable domain phù hợp. CORS dùng origin, không thay SameSite.

### 5.5. Prefix __Host- và __Secure-

```http
Set-Cookie: __Secure-auth=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
Set-Cookie: __Host-sid=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
```

Browser hỗ trợ prefix sẽ yêu cầu `__Secure-` có `Secure` từ secure origin; `__Host-` còn yêu cầu `Path=/` và **không có `Domain`**. Đây là biện pháp tăng cường scope/integrity, **không thay thế SID khó đoán, rotation hay kiểm tra quyền**. Client không phải browser có thể áp dụng quy tắc khác.

## 6. Session ID, server-side session và cookie là ba khái niệm khác

Trong mô hình server-side session, cookie thường chỉ chứa **một định danh ngẫu nhiên khó đoán**:

```text
Request:
  Cookie: __Host-sid=opaque-random-token

Server-side store:
  opaque-random-token →
      userId: "u42"
      authenticatedAt: timestamp
      expiresAt: timestamp
      permissionsVersion: ...
```

- **Cookie**: vật chứa dữ liệu do client lưu và gửi.
- **SID**: mã định danh phiên (thường là bearer credential).
- **Session state**: thông tin tin cậy được quản lý ở server gắn với SID.
- **User account**: resource/danh tính lâu dài, khác vòng đời session.

Một cookie cũng có thể lưu `locale=vi` mà **không hề có server session**.

### 6.1. Vị trí lưu session

| Vị trí | Ưu điểm | Đánh đổi |
|---|---|---|
| Memory của một instance | Đơn giản, nhanh | Mất khi restart, không chia sẻ giữa instance |
| Redis/session cache chung | Nhiều instance tra được, TTL | Phụ thuộc HA, consistency/eviction, security |
| Database | Lưu bền, audit/revocation theo thiết kế | Tải đọc/ghi, cleanup và latency |
| Token tự xác minh | Có thể giảm lookup session mỗi request | Revocation, key rotation, claim stale, token size |

**Session store không bắt buộc là database quan hệ**. Quan trọng là tính đúng đắn của lifecycle, mức tin cậy và availability phù hợp với nhu cầu ứng dụng.

### 6.2. SID là credential, không chỉ một trường tiện ích

Ai chiếm được một SID còn hiệu lực có thể cố dùng nó như phiên của user. Vì thế SID cần:

1. Được tạo bằng nguồn ngẫu nhiên mật mã, không đoán được.
2. Không xuất hiện trong URL/query, logs, analytics hoặc source code.
3. Được truyền qua HTTPS và cookie attributes phù hợp.
4. Được rotate khi login/nâng quyền, thu hồi khi logout/sự kiện bảo mật.
5. Có timeout ở server; không tin riêng TTL cookie.
6. Được kiểm tra với authentication/authorization ở từng request cần bảo vệ.

Không tin `Cookie: sid=admin` do client tự khai là quyền admin; server phải tra và xác minh credential thật.

## 7. Hành trình đăng nhập: mỗi HTTP request độc lập nhưng nối bằng session

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as App
    participant S as Session Store
    B->>A: GET /account (chưa có sid)
    A-->>B: 401 hoặc redirect /login
    B->>A: POST /login + credentials
    A->>A: Xác minh credentials và chính sách
    A->>S: Tạo SID mới gắn user u42
    S-->>A: Session có expiry
    A-->>B: 303 + Location /account + Set-Cookie sid
    Note over B: Lưu cookie khi policy cho phép
    B->>A: GET /account + Cookie sid
    A->>S: Tra SID và kiểm tra expiry/revocation
    S-->>A: Session hợp lệ, user u42
    A->>A: Authorization tài nguyên
    A-->>B: 200 OK + account representation
```

### 7.1. POST login có request content

```http
POST /login HTTP/1.1
Host: app.example.com
Content-Type: application/json
Accept: application/json
Content-Length: 54

{"email":"learner@example.com","password":"demo-only"}
```

`POST` nộp dữ liệu để `/login` xử lý; body dùng JSON trong ví dụ, nhưng HTML form thường dùng `application/x-www-form-urlencoded`. `Content-Length` minh họa số byte ASCII; client library thực tế nên tự tính framing.

**Không log password thật, không đặt credentials trong URI**, không dùng ví dụ demo như secret production.

### 7.2. Response tạo session, redirect sang GET đọc trang

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-session-token; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

`303` hướng client dùng GET để xem kết quả, trong khi `Set-Cookie` có thể được browser lưu theo quy tắc ngay trên response redirect. Đây **không phải lựa chọn duy nhất**: API login có thể trả `200` theo contract. `Cache-Control: no-store` phù hợp với response xác thực nhạy cảm.

### 7.3. Request sau mang cookie

```http
GET /account HTTP/1.1
Host: app.example.com
Accept: application/json
Cookie: __Host-sid=opaque-session-token

```

Response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","displayName":"Linh"}
```

Server không được chỉ kiểm tra “có Cookie header” rồi cấp quyền. Nó phải **xác minh session tồn tại, còn hạn, chưa thu hồi và đúng user/tenant**, rồi kiểm tra quyền đọc tài nguyên.

### 7.4. HTTP vẫn stateless ở đây

Server biết user ở request GET sau vì request **có SID** và session store **có bản ghi**, không phải vì HTTP tự nhớ người đã gửi POST trước. Cùng luồng có thể hoạt động qua connection khác hoặc app instance khác, nếu session store được chia sẻ đúng.

## 8. Session fixation, rotation và logout: lifecycle không tự có

### 8.1. Session fixation

Nếu user được gán một SID anonymous trước login và ứng dụng **giữ nguyên SID đó khi tăng quyền thành authenticated**, kẻ biết/kiểm soát SID trước đó có thể cố dùng lại sau login. Cơ chế phòng ngừa phổ biến là **rotate/change session ID khi xác thực hoặc nâng quyền**, kiểm soát subdomain cookie scope và thu hồi phiên không an toàn.

### 8.2. Logout phải xóa browser cookie và thu hồi phía server

Ví dụ response sau `POST /logout`:

```http
HTTP/1.1 303 See Other
Location: /login
Set-Cookie: __Host-sid=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

`Max-Age=0` yêu cầu user agent xóa cookie thích hợp, với **tên và scope Path/Domain tương ứng**. Nhưng nếu server chỉ yêu cầu xóa cookie mà không invalidate session/token, một SID đã bị lộ có thể còn được dùng. **Logout cần xử lý session credential ở phía server hoặc cơ chế revocation tương ứng.**

### 8.3. Cookie lifetime khác server session lifetime

Cookie có thể còn tồn tại khi session đã hết hạn/đã bị thu hồi. Browser cũng có thể xóa cookie dù record session vẫn còn tạm thời. Cookie không có `Max-Age/Expires` là session cookie theo policy user agent, **không hứa đóng tab sẽ xóa ngay** vì browser có thể khôi phục session.

Với hệ thống nhạy cảm, cần idle timeout, absolute timeout, rotation/revocation và chính sách login nhiều thiết bị theo nhu cầu, không chỉ dựa vào `Expires` của cookie.

## 9. Giỏ hàng: nhiều request dùng cùng user/session state

Giỏ hàng minh họa nhu cầu state qua request:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Shop API
    participant D as Cart Store
    B->>A: GET /cart + Cookie sid
    A->>D: Tìm cart của user/session
    D-->>A: Cart C-17 còn trống
    A-->>B: 200 + cart representation
    B->>A: POST /cart/items + Cookie sid + body
    A->>A: Auth/CSRF/validation
    A->>D: Ghi item vào Cart C-17
    D-->>A: Cart mới
    A-->>B: 200/201 theo contract
    B->>A: GET /cart + Cookie sid
    A->>D: Đọc Cart C-17
    A-->>B: 200 + cart mới
```

Ví dụ request thêm item:

```http
POST /cart/items HTTP/1.1
Host: shop.example.com
Cookie: __Host-sid=opaque-session-token
Content-Type: application/json
Content-Length: 28

{"sku":"KB-01","quantity":1}
```

**GET /cart** phải đọc, không tự thêm item. **POST /cart/items** là yêu cầu thay đổi nghiệp vụ, không nên bị browser prefetch. Nếu response POST mất, gửi lại có thể thêm item lần hai; session cookie **không tự chống trùng**.

### 9.1. Giỏ hàng guest khác cart gắn user account

Guest cart có thể chỉ gắn với anonymous cookie/session trên một browser. Sau login, ứng dụng có thể merge cart vào user account theo quy tắc riêng. Nếu cart được lưu theo user ID, user có thể thấy trên nhiều thiết bị; nếu chỉ lưu trong session memory, cart dễ mất khi hết hạn hoặc đổi instance.

**Đừng đồng nhất cart ID với session ID**: cùng user có thể có cart cũ và nhiều phiên, còn cart nghiệp vụ có thể cần tồn tại lâu hơn session đăng nhập.

## 10. Workflow nhiều bước: cần định danh tiến trình bên cạnh cookie

Một user có thể mở hai tab cùng lúc để xử lý hai hồ sơ. Cookie chỉ cho server biết **caller**, không cho biết tự động request thuộc hồ sơ nào. Cần resource ID và state machine:

```text
Workflow W-101:
  ownerUserId = u42
  status = DRAFT
  version = 3
  draftData = ...

DRAFT → REVIEWED → SUBMITTED → APPROVED/REJECTED
```

Các request có thể là:

```text
GET   /workflows/W-101             → đọc draft
PATCH /workflows/W-101             → sửa thông tin
GET   /workflows/W-101             → xem phiên bản mới
POST  /workflows/W-101/submissions → nộp hồ sơ
GET   /workflows/W-101             → theo dõi trạng thái
```

Server phải kiểm tra **identity từ cookie/session**, **quyền truy cập W-101**, **transition trạng thái hợp lệ** và **transaction**. Không tin field `step=4` trong cookie hoặc query để tự bỏ qua bước review.

### 10.1. If-Match bảo vệ phiên bản tài nguyên, không thay session

```http
PATCH /workflows/W-101 HTTP/1.1
Host: api.example.com
Cookie: __Host-sid=opaque-session-token
If-Match: "workflow-v3"
Content-Type: application/merge-patch+json
Content-Length: 30

{"shippingAddress":"HCM City"}
```

Nếu W-101 đã được tab khác sửa lên v4, `If-Match: "workflow-v3"` có thể trả `412 Precondition Failed`. Cookie trả lời **ai đang sửa**, URI chọn **hồ sơ nào**, ETag/If-Match bảo vệ **phiên bản nào**, còn PATCH/body mô tả **sửa gì**.

### 10.2. Hai tab cùng session vẫn cạnh tranh

```mermaid
sequenceDiagram
    participant A as Tab A
    participant B as Tab B
    participant S as Server
    A->>S: GET W-101 + cookie sid
    S-->>A: ETag "v3"
    B->>S: GET W-101 + cùng cookie sid
    S-->>B: ETag "v3"
    A->>S: PATCH + If-Match "v3"
    S-->>A: 204, version thành v4
    B->>S: PATCH + If-Match "v3"
    S-->>B: 412 Precondition Failed
```

**Cùng session không bảo đảm thứ tự thực thi** của nhiều request. Với workflow quan trọng, cần versioning, concurrency control và transition logic phù hợp ở database/service.

## 11. Session cookie khác access token và preference cookie

Cookie là **cách truyền dữ liệu qua HTTP**, không bắt buộc là SID. Một hệ thống có thể dùng:

| Mô hình | Request client gửi | Server xác minh |
|---|---|---|
| Opaque session trong cookie | `Cookie: sid=opaque` | Tra session store và expiry |
| Signed token trong cookie | `Cookie: auth=signed-token` | Xác minh chữ ký/claims/revocation policy |
| Bearer token trong Authorization | `Authorization: Bearer ...` | Xác minh token và quyền |
| Preference cookie | `Cookie: locale=vi` | Validate giá trị theo allowlist, không dùng làm quyền |

**JWT là một định dạng token**, không phải đồng nghĩa với cookie hay session. JWT có thể được đặt trong cookie; opaque SID có thể được gửi qua một cơ chế authentication khác theo contract.

**Chữ ký không đồng nghĩa mã hóa**: payload token có chữ ký có thể đọc được nếu không có mã hóa riêng. Không đặt password, secret, số dư hay dữ liệu cá nhân không cần thiết trong cookie/token chỉ vì “đã ký”. Với bất kỳ token nào, server phải kiểm tra issuer/audience/expiry/signature và policy áp dụng.

### 11.1. Tránh lưu toàn bộ workflow trong cookie

Cookie có giới hạn kích thước và gửi qua mỗi request đủ điều kiện, nên không phù hợp để chứa những đối tượng lớn. Quan trọng hơn, client có thể sửa giá trị cookie không được bảo vệ. Trạng thái giao dịch cần tính toàn vẹn, audit và concurrency thường nên ở server/database, còn cookie mang định danh/context tối thiểu.

## 12. Stateless server instance vẫn có thể dùng state ở hệ thống chung

Một triển khai nhiều instance:

```mermaid
flowchart LR
    B[Browser có cookie sid] --> L[Load Balancer]
    L --> A[App instance A]
    L --> C[App instance B]
    A --> S[(Shared Session Store)]
    C --> S
    A --> D[(Business Database)]
    C --> D
```

Nếu session chỉ ở memory instance A, request sau được cân bằng sang B có thể bị xem là chưa đăng nhập. Các phương án:

- **Sticky sessions**: load balancer cố đưa cùng user tới một instance, nhưng khó failover, instance restart mất state.
- **Shared session store**: Redis/database chia sẻ session theo SID, cần TTL, HA, bảo mật, consistency.
- **Self-contained token**: mỗi instance xác minh token độc lập, nhưng revocation/claim stale/key rotation cần thiết kế.
- **Identity do gateway cung cấp**: chỉ tin header identity trong trust boundary an toàn; gateway phải loại bỏ header giả từ client.

Một service được gọi là “stateless instance” thường không lưu phiên user trong **memory cục bộ giữa request**, chứ không có nghĩa toàn hệ thống không lưu state.

### 12.1. Đừng tin X-User-Id của internet

```http
GET /account HTTP/1.1
Host: app.example.com
X-User-Id: admin
```

Nếu server nhận header tự khai từ client rồi coi như đã được gateway xác thực, đây là lỗi bảo mật. Chỉ sử dụng identity header do gateway đáng tin phát khi **header từ client đã bị strip**, channel được bảo vệ và authorization của app vẫn phù hợp.

## 13. Cookie có thể đi qua redirect, nhưng không phải mọi redirect đều nên theo

Sau POST login:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-session-token; Path=/; Secure; HttpOnly; SameSite=Lax

```

Browser có thể lưu cookie rồi GET `/account`. Đây là pattern POST/Redirect/GET (PRG), không phải yêu cầu của mọi login API.

| Status redirect | Ý nghĩa với method |
|---|---|
| `301 Moved Permanently` | URI mới lâu dài; có quy tắc tương thích cũ với POST ở một số client |
| `302 Found` | Redirect tạm; có lịch sử client chuyển POST thành GET |
| **`303 See Other`** | Hướng client truy xuất kết quả bằng GET |
| **`307 Temporary Redirect`** | **Giữ nguyên method** khi follow |
| **`308 Permanent Redirect`** | **Giữ nguyên method** khi follow |

Cookie chỉ được gửi khi host/path/scheme/SameSite/policy phù hợp. Redirect đến một host khác **không mang cookie host-only của host cũ đi theo mặc định**.

**Không đặt session ID trong `Location: /account?sid=...`**: URL có thể xuất hiện trong logs, history, analytics và shared links. Giữ credential trong cơ chế authentication thích hợp.

## 14. Same-site khác same-origin; CORS là cơ chế riêng

- **Origin** dựa trên scheme + host + port.
- **Site** trong các quy tắc hiện đại thường dựa trên scheme + registrable domain, cùng các trường hợp đặc biệt.
- `https://app.example.com` và `https://api.example.com` khác origin nhưng có thể same-site.
- `https://app.example.com` và `http://app.example.com` không mặc định same-site theo schemeful site rules.

### 14.1. Fetch có credentials

```javascript
const response = await fetch("https://api.example.com/account", {
  credentials: "include",
  headers: { Accept: "application/json" }
});
```

Đối với cross-origin credentialed fetch, server phải cung cấp CORS response đúng điều kiện, thường:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Không dùng `Access-Control-Allow-Origin: *` để cho phép browser script đọc credentialed response theo CORS thông thường. Tuy nhiên, **`credentials: "include"` không tự vượt SameSite, Domain, Path, Secure, browser privacy policy hay phân quyền server**.

### 14.2. CORS lỗi không đồng nghĩa POST chưa thực hiện

Nếu browser đã gửi POST nhưng response CORS sai, JavaScript có thể bị chặn đọc response **dù server đã commit**. Với giao dịch, phải tra cứu trạng thái operation trước khi retry. CORS kiểm soát hành vi trình duyệt, **không thay thế CSRF protection hoặc authentication**.


## 15. CSRF, XSS và session hijacking: cookie không tự bảo đảm an toàn

Cookie thường là **ambient credential**: user agent tự chọn gửi nó trong request phù hợp. Điều này thuận tiện, nhưng nếu server chỉ nhìn thấy cookie để cho phép thao tác thay đổi trạng thái mà không kiểm tra tính hợp lệ, ý định và quyền, rủi ro bảo mật rất lớn.

### 15.1. CSRF khi sử dụng cookie-based auth

Một website khác có thể cố khiến browser đã đăng nhập gửi request đến API, dù website đó **không được đọc response**. Đây là lý do thao tác unsafe cần kiểm soát CSRF tương ứng.

Một số biện pháp phối hợp:

1. **GET, HEAD, OPTIONS và TRACE giữ ngữ nghĩa safe**; đừng để GET hủy đơn, xóa tài khoản hay thanh toán.
2. Với thao tác unsafe dựa trên cookie, sử dụng **CSRF token** hoặc cơ chế chống CSRF phù hợp threat model.
3. Có thể kiểm tra `Origin`/`Referer` trong những tình huống thích hợp và dùng `SameSite` hợp lý.
4. Kiểm tra authentication và authorization cho từng resource/action; token CSRF không cấp quyền.
5. Không chỉ dựa vào CORS: HTML form hoặc top-level navigation có hành vi khác JavaScript fetch.
6. Với giao dịch nhạy cảm, có thể yêu cầu reauthentication hay xác nhận bổ sung.

**SameSite=Lax vẫn có thể gửi cookie theo top-level cross-site GET** trong những điều kiện nhất định. Vì vậy **không dùng GET như một lệnh ghi ngay cả khi đã cấu hình SameSite**.

### 15.2. XSS và HttpOnly

`HttpOnly` làm cho cookie không xuất hiện trong `document.cookie` thông thường. Nhưng nếu attacker chèn script vào origin hợp lệ, script vẫn có thể yêu cầu browser gửi các request có quyền, đọc nội dung mà script được phép truy cập hoặc thay đổi giao diện.

Do đó cần:

- Output encoding theo ngữ cảnh và tránh đưa input chưa tin cậy vào HTML/JS.
- Kiểm soát template/rendering, sanitization khi thực sự cần xử lý HTML.
- Content Security Policy (CSP) phù hợp, bảo vệ dependency và kiểm thử XSS.
- Authorization ở server; không tin nội dung script phía client để quyết định quyền.
- `HttpOnly`/`Secure` cho session cookie, cùng session rotation/revocation.

**HttpOnly giảm nguy cơ trộm SID qua JavaScript, không có nghĩa đã miễn nhiễm XSS.**

### 15.3. Session hijacking và fixation

SID cần khó đoán, được tạo bằng cryptographic RNG và không đặt trong URL. Nếu session trước login vẫn giữ nguyên ID sau login, kẻ biết session ID trước đó có thể cố chiếm phiên (**session fixation**). Thực hành an toàn là regenerate/rotate session ID khi login hoặc tăng quyền, áp dụng thời hạn, thu hồi khi logout và kiểm tra session ở mỗi protected request.

Không log giá trị Cookie/Set-Cookie của phiên, không gửi SID vào kênh chat/ticket và không dùng cookie thật làm dữ liệu test.

## 16. HTTP cache và dữ liệu cá nhân của session

Một response GET có thể cache theo HTTP Semantics, nhưng representation của `GET /account` phụ thuộc người gọi. Nếu shared CDN cache nhầm dữ liệu user A và trả cho user B, đó là lỗi bảo mật dù method GET vẫn safe.

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-session-token

```

Response cá nhân thường nên có policy tương ứng, chẳng hạn:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","plan":"standard"}
```

- `private` hạn chế lưu trong shared cache; private cache có quy tắc riêng.
- `no-store` yêu cầu không lưu response/request theo quy tắc HTTP.
- `Vary` mô tả request headers ảnh hưởng representation, nhưng **`Vary: Cookie` không phải giải pháp duy nhất cho phân quyền/cache của dữ liệu nhạy cảm**.
- `ETag` và `304 Not Modified` dùng để tái xác thực representation, không thay authentication.
- `Set-Cookie` trong response **không tự làm response hoàn toàn uncacheable** theo mọi điều kiện; server vẫn cần cache policy rõ ràng.

### 16.1. Cookie trong request không tự chặn mọi HTTP cache

Đừng suy “có `Cookie` thì mọi cache chuẩn chắc chắn không lưu”. Phải xét method, status, `Cache-Control`, `Vary`, cache key, header `Authorization` và các quy tắc phù hợp.

Với dữ liệu user-specific, nên ưu tiên thiết kế **không lưu trong shared cache** hoặc có policy được kiểm soát nghiêm. Một CDN cấu hình sai có thể làm rò rỉ response khi cùng target URI được dùng bởi nhiều user khác nhau.

### 16.2. CORS preflight cache là chuyện khác

Browser có cơ chế riêng để cache kết quả CORS preflight `OPTIONS` thông qua `Access-Control-Max-Age`. Nó **không biến OPTIONS response thông thường thành cacheable HTTP response**, cũng không cho phép bỏ qua authorization của request thực.

### 16.3. State mới nhưng response cũ

Sau `POST /cart/items`, client đọc `GET /cart` nhưng vẫn thấy nội dung cũ từ CDN hoặc browser cache. Có thể do TTL, cache key, invalidation hoặc replica consistency; **cookie vẫn hợp lệ không chứng minh representation lấy về đang mới nhất**. Server cần cache policy/invalidation đúng cho các URI phụ thuộc.

## 17. Cookie preference, Accept-Language và content negotiation

Ứng dụng có thể lưu ngôn ngữ:

```http
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Lax
```

Request sau có thể mang cả cookie và preference chuẩn HTTP:

```http
GET /help HTTP/1.1
Host: docs.example.com
Accept-Language: vi, en;q=0.8
Cookie: locale=vi

```

Server có thể quyết định ưu tiên cookie, profile đã lưu hoặc `Accept-Language` theo **API contract**. HTTP không bắt buộc cookie luôn ưu tiên header.

Response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Cache-Control: private, max-age=60
Vary: Accept-Language, Cookie

<html><body>Trợ giúp</body></html>
```

**`Vary`** hướng cache so khớp các biến thể. Ví dụ dùng `private` để tránh shared cache nhầm nội dung cá nhân; với tài liệu công khai, URI ngôn ngữ riêng như `/vi/help` có thể cache hiệu quả hơn.

Một số nhận diện thêm:

| Trường | Ý nghĩa |
|---|---|
| Request `Accept` | Client ưu tiên response media type, chẳng hạn JSON |
| Request `Accept-Language` | Ưu tiên ngôn ngữ |
| Request `Accept-Encoding` | Content coding có thể nhận |
| Request `Cookie: locale=vi` | Preference do client mang, có thể bị sửa |
| Response `Content-Type` | Media type thực tế |
| Response `Content-Language` | Ngôn ngữ representation |
| Response `Vary` | Headers ảnh hưởng chọn representation |

**Không dùng cookie locale để quyết định quyền, mức phí hay vai trò user**. Preference do client gửi cần validation và không tự được coi là đáng tin.

## 18. POST có cookie vẫn có thể tạo trùng khi mạng lỗi

Một SID xác thực user **không phải ID của một giao dịch**. Giả sử client gửi:

```http
POST /orders HTTP/1.1
Host: shop.example.com
Cookie: __Host-sid=opaque-session-token
Content-Type: application/json
Content-Length: 28

{"sku":"KB-01","quantity":1}
```

Server commit đơn, nhưng response bị mất:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Database
    C->>S: POST /orders + Cookie sid
    S->>D: Commit Order O-101
    D-->>S: Thành công
    S--xC: Response thất lạc
    Note over C: Không có HTTP status để tin rằng lệnh thất bại
    C->>S: Retry POST /orders + cùng Cookie sid
    S->>D: Có thể commit Order O-102
```

Cookie liên kết **người dùng**, không bảo đảm hai POST cùng payload là **cùng ý định**. Một user hoàn toàn có thể muốn mua cùng sản phẩm hai lần.

### 18.1. Idempotency key theo hợp đồng API

Một API có thể hỗ trợ:

```http
POST /orders HTTP/1.1
Host: shop.example.com
Cookie: __Host-sid=opaque-session-token
Idempotency-Key: checkout-opaque-operation-id
Content-Type: application/json
Content-Length: 28

{"sku":"KB-01","quantity":1}
```

Khi triển khai, server cần:

1. Xác định phạm vi key theo user/tenant/operation.
2. So khớp payload hoặc fingerprint để tránh dùng một key cho hai lệnh khác nhau.
3. Ghi nhận trạng thái/kết quả theo một cơ chế chống race nhất quán.
4. Trả kết quả cũ hoặc trạng thái operation theo hợp đồng khi retry cùng ý định.
5. Định nghĩa TTL, conflict và hành vi khi request trùng đồng thời.
6. Có cách đối soát giao dịch nếu response đã mất.

**Header Idempotency-Key không tự hoạt động nếu server không có hỗ trợ.** Nó không thay authentication, transaction hoặc quyền.

### 18.2. Conditional request không phải cookie

`If-Match`/`ETag` bảo vệ **phiên bản tài nguyên** khi PUT/PATCH/DELETE; cookie nhận diện user; idempotency key hỗ trợ **phân biệt retry của operation**. Ba cơ chế khác chức năng.

### 18.3. Retry sau lỗi truyền tải

| Tình huống | Diễn giải | Hướng xử lý |
|---|---|---|
| Timeout trước khi nhận response POST | Có thể server đã commit | Tra cứu operation trước retry |
| `504 Gateway Timeout` | Có HTTP response từ gateway | Origin có thể vẫn đã xử lý |
| `401 Unauthorized` | Session thiếu/hết hạn/không hợp lệ | Xem cookie và authentication |
| `403 Forbidden` | Caller không có quyền hoặc bị policy từ chối | Không lặp vô hạn |
| `409 Conflict` | Trạng thái resource không cho thao tác | Đọc business error và resource |
| `412 Precondition Failed` | Version/ETag không còn khớp | GET lại, giải quyết xung đột |
| `429 Too Many Requests` | Rate limiting | Tôn trọng `Retry-After` khi có, vẫn xét method |
| Lỗi DNS/TLS trước HTTP response | Không có HTTP status | Sửa tầng kết nối, đừng gán `500` |

## 19. HTTP/1.1, HTTP/2 và HTTP/3 không biến connection thành user session

Các phiên bản HTTP thay đổi framing/transport, không thay cơ chế nhận diện user dựa trên thông tin request.

| Phiên bản | Truyền thông điệp | Cookie/session |
|---|---|---|
| **HTTP/1.1** | Request line, headers, body; có connection reuse | `Cookie` request và `Set-Cookie` response |
| **HTTP/2** | Pseudo-headers và nhiều stream trên TCP | Cookie semantics giữ nguyên |
| **HTTP/3** | HTTP streams trên QUIC | Cookie semantics giữ nguyên |

Ví dụ field về mặt ý nghĩa ở HTTP/2/HTTP/3:

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /account
cookie = __Host-sid=opaque-session-token
```

Một connection HTTP/2 có thể có nhiều stream, proxy có thể tái sử dụng kết nối, client có thể mở connection mới sau lỗi mạng. **Không gán user ID cho socket rồi dùng như nguồn xác thực duy nhất**.

### 19.1. TLS session resumption cũng không phải app login

TLS có handshake, key và đôi khi cơ chế resumption để giảm chi phí kết nối. Điều này **không chứng minh** user đã đăng nhập vào web app hay có quyền đọc `/account`. TLS bảo vệ channel, còn application session/authorization cần kiểm tra riêng.

### 19.2. Transport retransmission khác HTTP retry

TCP/QUIC retransmission gửi lại dữ liệu bị mất ở tầng vận chuyển; không tự tương đương một POST HTTP mới. Khi client **chủ động gửi thêm HTTP request** sau timeout, phương thức, request body, transaction state và chống trùng mới quyết định hậu quả nghiệp vụ.

## 20. Phân biệt HTTP status với session state

Một số response thường gặp:

| Status | Ý nghĩa trong luồng có session | Không thể tự suy |
|---|---|---|
| `200 OK` | Request thành công theo method, có thể có representation | Cookie chắc chắn có hoặc phiên còn hạn mãi |
| `201 Created` | Đã tạo resource | Session và resource ID là một |
| `202 Accepted` | Đã nhận request nhưng xử lý chưa hoàn tất | Workflow chắc chắn thành công |
| `204 No Content` | Thành công, không có response content | Không có thay đổi server |
| `302/303` | Redirect tới trang khác | Đã xác thực và được quyền chỉ vì có Location |
| `304 Not Modified` | Conditional GET/HEAD, tái sử dụng representation lưu | Body mới tồn tại trong response |
| `400 Bad Request` | Request lỗi cú pháp/điều kiện | Đây luôn là lỗi session |
| `401 Unauthorized` | Yêu cầu authentication hoặc credential chưa hợp lệ | Không có Cookie header trong mọi trường hợp |
| `403 Forbidden` | Server hiểu nhưng từ chối theo quyền/policy | User chưa đăng nhập |
| `404 Not Found` | Resource không có hoặc không được tiết lộ | Session hết hạn |
| `409 Conflict` | Xung đột trạng thái nghiệp vụ | Retry cùng body tự khắc hết lỗi |
| `412 Precondition Failed` | Điều kiện như If-Match không đạt | Cookie không hợp lệ |
| `429 Too Many Requests` | Giới hạn tần suất | Token/phiên bị thu hồi |
| `502/504` | Lỗi gateway hoặc timeout upstream | Origin chưa commit |

**Status cần được hiểu cùng method, target, headers và body.** Một `401` sau login có thể do cookie bị chặn, session bị thu hồi hoặc server tra sai store; không phải lỗi HTTP stateless nói chung.

## 21. Thực hành cURL: lưu cookie jar và gửi qua nhiều request

Các domain `app.example.com`/`shop.example.com` chỉ minh họa cú pháp. **Chỉ thực hành với hệ thống được phép**, không đưa SID hay password thật vào log/chat/Git. Cookie jar có thể chứa credential, nên giới hạn quyền file và xóa sau khi thử nghiệm.

### 21.1. Xem response Set-Cookie

```bash
curl -i 'https://app.example.com/login'
```

GET trang login có thể trả một anonymous session hoặc CSRF cookie, nhưng **không có quy tắc mọi GET /login bắt buộc Set-Cookie**. Đọc status, `Set-Cookie`, `Location`, `Cache-Control` và content type.

### 21.2. POST login và lưu cookie vào jar

```bash
# Chỉ minh họa credentials trong môi trường lab.
curl -i \
  --cookie-jar cookies-test.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"email":"learner@example.com","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` thường khiến cURL gửi POST; `--cookie-jar` ghi những cookie được chấp nhận vào file. Password thật trong dòng lệnh có thể xuất hiện ở **shell history hoặc process list**, nên hệ thống thật cần quản lý bí mật phù hợp.

### 21.3. Gửi lại cookie jar

```bash
curl -i \
  --cookie cookies-test.txt \
  'https://app.example.com/account'
```

`--cookie` cho cURL dùng cookie jar theo URL và cookie rules của thư viện. Nếu muốn cập nhật jar sau request, chỉ định cả `--cookie` và `--cookie-jar` cùng file được bảo vệ.

Nếu nhận `401`, kiểm tra scope cookie, expiry, session store và xác thực, không vội chuyển cookie sang query string để “cho chạy”.

### 21.4. Debug redirect và status

```bash
curl -v -i --max-time 10 \
  --cookie cookies-test.txt \
  --cookie-jar cookies-test.txt \
  'https://app.example.com/account'
```

`-v` cung cấp thông tin kết nối/request-response nhưng có thể làm lộ headers và cookie; **không lưu/share verbose log chứa credential thật**. Dùng `-L` khi muốn follow redirect và đã xác minh method, URI đích và policy credentials.

cURL **không phải browser**: nó không áp dụng CORS như browser và không nhất thiết mô phỏng đầy đủ SameSite/third-party cookie blocking/partitioning. Một lệnh cURL thành công không chứng minh fetch từ browser cũng hoạt động.

Trong Windows PowerShell 5.1, gọi `curl.exe` nếu muốn dùng cURL thật thay vì alias `curl`; ký tự `\` nối dòng trong ví dụ phù hợp shell Unix.

## 22. Java 11+ HttpClient với CookieManager

`java.net.http.HttpClient` có thể dùng `CookieManager` để quản lý cookie nhận từ `Set-Cookie` và gửi chúng ở request sau, minh họa cách liên kết request mà không phụ thuộc cùng một kết nối.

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

public class CookieSessionExample {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        CookieManager cookieManager =
                new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient client = HttpClient.newBuilder()
                .cookieHandler(cookieManager)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest login = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/login"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"email\":\"learner@example.com\","
                                + "\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResponse = client.send(
                login,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("Login status: " + loginResponse.statusCode());
        // Không in cookie hoặc session token ra console/log.

        int loginStatus = loginResponse.statusCode();
        if (loginStatus != 200 && loginStatus != 204
                && loginStatus != 303) {
            System.out.println("Không thành công theo hợp đồng login.");
            return;
        }

        HttpRequest account = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/account"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> result = client.send(
                account,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("Account status: " + result.statusCode());

        if (result.statusCode() == 200) {
            System.out.println("Đã nhận representation tài khoản.");
            // Không log body nếu chứa dữ liệu cá nhân.
        } else if (result.statusCode() == 401) {
            System.out.println("Cookie/session chưa hợp lệ hoặc hết hạn.");
        } else if (result.statusCode() == 403) {
            System.out.println("Caller không có quyền xem tài nguyên.");
        }
    }
}
```

**Giải thích:**

1. `CookieManager` là cookie jar của Java client; ứng dụng không cần tự nối `Cookie` header thủ công.
2. POST login có thể nhận `Set-Cookie` theo hợp đồng, rồi GET tiếp theo dùng cùng cookie handler.
3. `Redirect.NEVER` giúp quan sát `303` và chủ động phát GET; không có giả định mọi login bắt buộc trả 303.
4. `401`/`403` phải được giải nghĩa theo authentication/authorization của server, không chỉ dựa vào việc cookie manager có lưu dữ liệu.
5. `IOException`/`InterruptedException` có thể xuất hiện trước khi nhận HTTP response, nên không có status hợp lệ để đọc.
6. `CookieManager` **không phải browser**: không mặc định tuân thủ đầy đủ SameSite, CORS, anti-tracking và các cookie extension mới.
7. Đoạn code chỉ minh họa với URI/credential giả định; ứng dụng thật cần secret management, CSRF, validation và error handling.

### 22.1. Đừng tự lấy Set-Cookie rồi gắn vào mọi request

Copy nguyên giá trị `Set-Cookie` sang `Cookie` là sai cấu trúc: attributes như Secure, HttpOnly, Path và Expires **không** được gửi lại như cookie-pairs. Cũng không gửi SID đến mọi host. Hãy dùng cookie jar đáng tin và tuân thủ domain/path/secure/expiry.

## 23. Java Servlet: ví dụ server tạo phiên sau khi xác thực

Trong servlet-based application, `HttpSession` là abstraction cho server-side session. Ví dụ tối giản sau chỉ minh họa tạo phiên **sau khi user đã được xác thực thành công**:

```java
// Đây là đoạn minh họa trong Servlet sau khi xác minh credentials.
// Biến request là HttpServletRequest và authenticatedUserId đã tin cậy.
HttpSession oldSession = request.getSession(false);
if (oldSession != null) {
    oldSession.invalidate(); // Chỉ làm sau khi đã chọn policy state migration.
}

HttpSession newSession = request.getSession(true);
newSession.setAttribute("userId", authenticatedUserId);
newSession.setMaxInactiveInterval(1800);

// Các thuộc tính Secure, HttpOnly, SameSite, Path của session cookie
// phải được cấu hình đúng trong container/framework.
// Không tự dùng user ID do client gửi làm identity đáng tin.
```

Đoạn này không bao gồm toàn bộ authentication, transaction, CSRF, expiry và rotation. Khi cần giữ thông tin anonymous session an toàn, Servlet container/framework phù hợp có thể hỗ trợ **rotate session ID** (`request.changeSessionId()` theo Servlet version) thay vì xóa toàn bộ state.

### 23.1. Đừng lưu mọi business resource trong HttpSession

Lưu `userId` và vài thông tin phiên có thể hợp lý, nhưng order, cart lâu dài hay hồ sơ duyệt quan trọng nên có resource ID, storage bền và transaction riêng. Nếu toàn bộ business workflow chỉ nằm trong memory session, việc logout/restart/TTL có thể làm mất tiến trình.

### 23.2. Logout và thu hồi

Server cần invalidate session thật, yêu cầu browser xóa cookie tương ứng với đúng name/scope và trả status/redirect phù hợp. **`Set-Cookie: sid=; Max-Age=0` mà thiếu Path/Domain khớp cookie cũ có thể không xóa đúng cookie**. Cookie có tên `__Host-` cần tuân thủ prefix attributes cả khi xóa.

## 24. Bảng chẩn đoán lỗi cookie/session/state

| Hiện tượng | Nguyên nhân khả dĩ | Kiểm tra |
|---|---|---|
| Login trả `200/303` nhưng GET tiếp `401` | Cookie không lưu/gửi, SID hết hạn hoặc session store sai | DevTools cookie blocked reason, Set-Cookie, Cookie, TTL |
| Cookie host app không gửi sang api subdomain | Host-only cookie, Domain không bao phủ | Scope Domain/Path và host request |
| Cookie Secure không gửi qua HTTP | Policy Secure hoạt động đúng | Dùng HTTPS, không tắt Secure để sửa |
| HttpOnly không thấy trong document.cookie | Bảo vệ JS access | Không bỏ HttpOnly vì muốn debug |
| Fetch cross-origin không gửi cookie | Credentials mode, CORS, SameSite, privacy policy | Kiểm tra Network request, browser policy |
| SameSite=None vẫn không có cookie | Third-party blocking/partitioning hoặc scope/expiry | Phân biệt site và origin |
| Session lúc hợp lệ lúc `401` | Nhiều instance không chia sẻ session | Shared store, load balancer, session TTL |
| Logout rồi SID cũ vẫn dùng được | Chỉ xóa browser cookie, chưa revoke server | Invalidate/revocation, test với credential cũ trong lab |
| Cookie xóa mãi không hết | Tên/Path/Domain khác bản gốc | Xóa cùng scope và đúng prefix rules |
| Hai tab ghi đè workflow | Thiếu version/precondition | ETag + If-Match, transaction |
| POST đơn hàng tạo trùng | Cookie xác thực user nhưng không có dedupe | Idempotency key/unique constraints/đối soát |
| Cart mất khi đổi thiết bị | Guest cart gắn cookie thiết bị | Xem lưu theo user hay anonymous session |
| CDN hiển thị tài khoản của user khác | Shared cache dùng sai key/policy | Authorization, private/no-store, purge |
| GET /account trả body cũ | Cache freshness/invalidation/replica | Cache-Control, ETag, Age, cache layers |
| `502/504` sau payment POST | Gateway timeout, origin có thể đã commit | Query operation trước retry |
| DNS/TLS lỗi không có status | Lỗi trước HTTP response | Chẩn đoán network/transport |
| Cookie quá lớn, bị browser bỏ qua | Vượt giới hạn kích thước/số lượng của UA | Giảm data trong cookie; lưu state ở server |
| Session ID trong URL bị lộ | Credentials truyền sai kênh | Bỏ query SID; reset/revoke session |
| CORS preflight `204` nhưng POST `401` | Preflight không phải authorization | Kiểm tra actual request credentials/quyền |

### 24.1. Checklist chẩn đoán theo đúng lớp

1. **URI và method:** host, scheme, path, GET/POST/PATCH, redirect?
2. **Response tạo cookie:** `Set-Cookie` và status có đúng không? Browser báo bị block vì sao?
3. **Cookie attributes:** Domain, Path, Secure, HttpOnly, SameSite, Max-Age/Expires, prefix?
4. **Request sau:** client thật sự gửi `Cookie` chưa? Tránh in SID thật trong log.
5. **Nếu cross-origin:** fetch credentials, CORS headers, site context, browser privacy.
6. **Server validation:** session record còn sống, đúng user, đúng tenant, chưa revoke?
7. **Authorization:** caller có quyền resource/action, không chỉ có session.
8. **Multi-instance:** session ở memory local, Redis/DB hay token? Có TTL/eviction?
9. **Business identity:** cart/workflow/order ID và trạng thái ở nơi nào, có bền không?
10. **Concurrency:** hai tab hoặc hai thiết bị có cùng version? `If-Match`/transaction?
11. **Retry:** response có bị mất sau commit không? Có operation ID/key để tra cứu?
12. **Cache:** response cá nhân có thể vào shared CDN không? `Vary` và policy có đúng?
13. **Transport:** đã có HTTP status chưa, hay chỉ TLS/DNS/TCP/QUIC exception?
14. **Bảo mật:** CSRF, XSS, session fixation/rotation, logout revocation, cookie scope?

## 25. Bài tập tự kiểm tra

**Câu 1.** Server có database đơn hàng và ghi access log. HTTP có còn stateless không?

*Đáp án:* Có. HTTP không tự gắn session giữa request; resource/operational state trong server không mâu thuẫn điều đó.

**Câu 2.** Hai request đến từ cùng IP. Có đủ xác thực rằng cùng user không?

*Đáp án:* Không. NAT/proxy/mạng di động khiến IP không phải credential đáng tin.

**Câu 3.** Vì sao `GET /users/u42` không chứng minh caller là u42?

*Đáp án:* URI chọn tài nguyên; server vẫn cần xác thực caller và kiểm tra quyền.

**Câu 4.** Response `Set-Cookie: sid=abc; Secure; HttpOnly` có nghĩa request sau gửi nguyên chuỗi này không?

*Đáp án:* Không. Request `Cookie` gửi các cặp name/value phù hợp; attributes chỉ điều khiển lưu/gửi.

**Câu 5.** `HttpOnly` có ngăn browser tự gửi cookie session trong request không?

*Đáp án:* Không. Nó chủ yếu ngăn JavaScript đọc cookie qua document.cookie.

**Câu 6.** `Secure` có mã hóa giá trị cookie trên ổ đĩa hoặc bảo vệ tuyệt đối khỏi XSS không?

*Đáp án:* Không. Secure giới hạn truyền qua kênh bảo mật; dữ liệu lưu và XSS cần biện pháp riêng.

**Câu 7.** Cookie không có Domain do `app.example.com` đặt có tự gửi tới `api.example.com` không?

*Đáp án:* Không theo host-only scope thông thường.

**Câu 8.** `SameSite=Lax` có bảo đảm cookie không được gửi theo mọi cross-site GET không?

*Đáp án:* Không. Một số top-level navigations an toàn có thể gửi cookie; GET không được thực hiện lệnh ghi.

**Câu 9.** Cookie session còn trong browser nhưng session record hết hạn ở server. Server có được cho quyền không?

*Đáp án:* Không. Phải xác thực phiên còn sống; sự hiện diện Cookie header không đủ.

**Câu 10.** Khi logout, chỉ xóa browser cookie có đảm bảo một SID cũ đã lộ không thể dùng không?

*Đáp án:* Không. Server cần invalidate/revoke session hoặc áp dụng cơ chế tương ứng.

**Câu 11.** Cart ID có nên luôn trùng SID không?

*Đáp án:* Không. Cart là resource nghiệp vụ có vòng đời riêng, có thể tiếp tục tồn tại khi session hết hạn.

**Câu 12.** Hai tab cùng session sửa workflow, vì sao cần ETag/If-Match?

*Đáp án:* Session chỉ nhận diện caller, không chống lost update; precondition bảo vệ version tài nguyên.

**Câu 13.** POST thanh toán retry với cùng Cookie có chắc chỉ tạo một giao dịch không?

*Đáp án:* Không. Cookie không phải idempotency key; cần chống trùng/đối soát theo hợp đồng.

**Câu 14.** Cross-origin fetch có `credentials: "include"` thì cookie chắc chắn gửi bất chấp SameSite/CORS/privacy?

*Đáp án:* Không. Các điều kiện cookie và browser policy vẫn áp dụng; server cần CORS phù hợp để script đọc response.

**Câu 15.** `Access-Control-Allow-Origin: *` có dùng để cho script đọc credentialed response thông thường không?

*Đáp án:* Không. CORS với credentials yêu cầu giá trị origin cụ thể và điều kiện liên quan.

**Câu 16.** Ứng dụng có nhiều instance, SID hợp lệ trên A nhưng bị `401` ở B. HTTP stateless có cấm Redis session store không?

*Đáp án:* Không. Shared store giúp mọi instance xác thực SID, không thay ngữ nghĩa request HTTP.

**Câu 17.** GET /account được CDN cache chung và trả dữ liệu user A cho B. Có thể khắc phục chỉ bằng HttpOnly không?

*Đáp án:* Không. Đây là lỗi caching/authorization; phải dùng private/no-store và cache policy/key phù hợp.

**Câu 18.** Response `303` có `Set-Cookie`; browser có cần đợi response `200` riêng mới được lưu không?

*Đáp án:* Không. User agent có thể xử lý Set-Cookie trên response redirect theo cookie policy.

**Câu 19.** HTTP/3 dùng QUIC, có tự nhớ user login trên mọi stream không?

*Đáp án:* Không. Kết nối/stream là transport state; authentication session được ứng dụng xác minh theo request.

**Câu 20.** Client bị TLS certificate error trước response. Có thể nói origin trả `401` không?

*Đáp án:* Không. Chưa có HTTP response thì không có status để đọc.

## 26. Ghi nhớ để áp dụng

**HTTP stateless không đồng nghĩa server không có database hoặc ứng dụng không có session.** Nó có nghĩa HTTP **không tự cung cấp một user session xuyên request**. Cookie/session/token/resource ID cho phép ứng dụng mang ngữ cảnh giữa nhiều request độc lập.

**`Set-Cookie`** đi từ server tới user agent; **`Cookie`** đi từ client tới server. Cookie có thể mang preference hoặc **SID nhạy cảm**. Một SID chỉ được tin sau khi xác minh với session store/token validation và kiểm tra quyền. Dùng `Secure`, `HttpOnly`, `SameSite`, host-only/`__Host-`, scope và expiry phù hợp; rotate khi login, thu hồi khi logout. **Cookie không tự mã hóa và không tự bảo vệ khỏi CSRF/XSS**.

**Session ID, cart ID, workflow ID và order ID là những thứ khác nhau.** State nghiệp vụ cần được lưu, kiểm soát version/transaction/authorization và truy xuất qua resource riêng. Cookie giúp nhận diện user, `If-Match` giúp tránh lost update, còn idempotency key theo hợp đồng giúp tránh retry một operation thành hai lần. Không đặt thao tác ghi sau GET chỉ vì browser có session cookie.

Khi phân tích lỗi, kiểm tra **URL + method + Set-Cookie/Cookie + status + headers + body**, cùng cache, redirect, content negotiation, CORS, TLS và request path qua proxy/load balancer. HTTP/1.1–HTTP/3 có cách truyền khác nhau, nhưng **không biến một connection thành phiên người dùng đáng tin**.

### Tài liệu chuẩn và nguồn tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): method, request-response, status, authentication, conditional requests.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): Cookie/Set-Cookie, scope, expiry, trạng thái qua HTTP.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): freshness, validation, private/shared caches.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): các cookie attributes và ví dụ browser.
- [Fetch Standard — credentials and CORS](https://fetch.spec.whatwg.org/): credentials mode, CORS preflight và cross-origin policies.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): SID, fixation, rotation, timeout và cookie security.
- [OWASP Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): bảo vệ request có cookie khỏi CSRF.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): các phiên bản truyền HTTP giữ ngữ nghĩa chung.
