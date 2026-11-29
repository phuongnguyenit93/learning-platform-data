# Kiểm thử cookie, xác thực và quyền truy cập

Một HTTP request có thể gửi đúng URL, method, header và body nhưng vẫn phải bị từ chối nếu người gọi chưa đăng nhập, thông tin xác thực hết hạn hoặc người gọi không có quyền đối với tài nguyên. Ngược lại, một response đăng nhập có thể trả `200 OK` mà chưa thực sự thiết lập được phiên, ví dụ cookie thiếu thuộc tính cần thiết, cookie không được gửi ở request kế tiếp hoặc ứng dụng chấp nhận một session ID đã bị vô hiệu hóa.

Bài học thuộc chương **Kiểm thử giao tiếp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Phạm vi module là hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để giao tiếp client–server đúng ngữ nghĩa. Tại đây, trọng tâm là kiểm thử **cookie**, **authentication (xác thực danh tính)** và **authorization (phân quyền)** từ góc nhìn cả client, server và trình duyệt.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Set-Cookie` trong response với `Cookie` trong request; đọc và kiểm tra các thuộc tính `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, `Max-Age` và `Expires`.
2. Kiểm thử luồng đăng nhập, dùng lại session, hết hạn, logout và thu hồi thông tin xác thực.
3. Phân biệt **chưa xác thực** với **đã xác thực nhưng không đủ quyền**, cùng ngữ nghĩa `401`, `403`, `404` và header `WWW-Authenticate`.
4. Thiết kế test cho quyền truy cập theo vai trò (role), tài nguyên (object ownership) và thao tác HTTP.
5. Kiểm tra tác động của CORS, CSRF, redirect, cache và cookie scope đến hành vi trao đổi client–server.
6. Dùng `curl`, Java `HttpClient`/JUnit 5 và kiểm thử trình duyệt để quan sát đúng tầng giao thức.

## 2. Mô hình tổng thể: ba câu hỏi khác nhau

**Authentication** trả lời: *Ai đang gửi request?* Ví dụ, server xác minh session cookie hoặc bearer token.

**Authorization** trả lời: *Danh tính đó có được thực hiện hành động này với tài nguyên này không?* Ví dụ, người dùng A có thể đọc hồ sơ của A nhưng không được sửa hồ sơ của B.

**Cookie** là cơ chế trình duyệt và client lưu/gửi các cặp tên–giá trị theo phạm vi; cookie **không tự chứng minh** một danh tính có quyền. Server phải xác minh session hoặc token mà cookie tham chiếu.

~~~mermaid
sequenceDiagram
    participant B as Browser / Client
    participant A as API
    participant S as Session store
    B->>A: POST /sessions (thông tin đăng nhập)
    A->>S: Tạo phiên sau khi xác thực
    S-->>A: Session ID và hạn sử dụng
    A-->>B: 200 + Set-Cookie: sid=...; Secure; HttpOnly; SameSite=Lax
    Note over B: Cookie được lưu nếu hợp lệ theo chính sách client
    B->>A: GET /me + Cookie: sid=...
    A->>S: Tra và xác minh phiên
    S-->>A: User A, phiên còn hiệu lực
    A-->>B: 200 + dữ liệu của A
    B->>A: GET /users/B + Cookie: sid=...
    A->>S: Xác minh phiên và quyền trên users/B
    A-->>B: 403 hoặc 404 theo hợp đồng
~~~

Kịch bản trên chỉ là một kiểu xác thực. API còn có thể dùng `Authorization: Bearer ...`, Basic, mTLS hoặc cơ chế khác. Trong mọi trường hợp, bài test cần chứng minh **server thực sự kiểm tra quyền trên mỗi request liên quan**, không chỉ kiểm tra sự tồn tại của một cookie/header.

## 3. Phân biệt Cookie và Set-Cookie

Server thiết lập cookie trong response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: __Host-sid=opaque-session-value; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800

{"userId":101,"displayName":"An"}
~~~

Ở request tiếp theo đủ điều kiện phạm vi, client gửi lại:

~~~http
GET /me HTTP/1.1
Host: app.example.test
Cookie: __Host-sid=opaque-session-value
Accept: application/json
~~~

Điểm đọc thông điệp:

- `Set-Cookie` là **response header**. Trình duyệt xử lý các thuộc tính để quyết định lưu cookie và gửi nó ở đâu.
- `Cookie` là **request header**, thường chỉ gồm các cặp `name=value`; các thuộc tính như `HttpOnly` và `SameSite` **không được lặp lại** trong `Cookie` của request.
- Có thể có **nhiều header `Set-Cookie` trong cùng một response**. Khi parse, không gộp máy móc chúng thành một chuỗi phân cách dấu phẩy; `Expires` có thể chứa dấu phẩy.
- Giá trị `sid` trong ví dụ là một opaque session identifier, không phải chuỗi `userId` được client tự chọn. Server phải kiểm tra phiên đang tồn tại, chưa hết hạn, chưa bị thu hồi và gắn với principal phù hợp.
- Có cookie được gửi tới server chưa đủ chứng minh request đã được xác thực: cookie có thể giả, sai chữ ký, bị thu hồi hoặc trỏ tới phiên đã hết hạn.

### 3.1. Các thuộc tính cookie cần kiểm thử

| Thuộc tính | Ý nghĩa | Kiểm thử quan trọng |
| --- | --- | --- |
| `Secure` | Chỉ gửi cookie qua kết nối an toàn theo quy tắc user agent | Cookie phiên dùng HTTPS; không rò qua HTTP thông thường |
| `HttpOnly` | Không cho JavaScript đọc cookie qua API thông thường như `document.cookie` | JS không đọc được session cookie; browser vẫn có thể gửi nó trong HTTP request |
| `SameSite=Strict` | Hạn chế gửi cookie trong các ngữ cảnh cross-site | Kiểm tra điều hướng/request từ website khác không kèm cookie trong các trường hợp bị hạn chế |
| `SameSite=Lax` | Cho phép một số điều hướng top-level dùng safe method; hạn chế nhiều request cross-site khác | Test GET điều hướng top-level và POST cross-site riêng biệt |
| `SameSite=None` | Cho phép dùng trong ngữ cảnh cross-site theo chính sách browser | Với browser hiện đại phải đi cùng `Secure`; vẫn có thể bị chính sách chặn third-party cookie |
| `Domain` | Mở rộng phạm vi host phù hợp, có thể gồm subdomain | Không gửi sang domain không khớp; từ chối cookie đặt cho public suffix |
| `Path` | Chỉ định phạm vi path để browser gửi cookie | Không gửi ngoài phạm vi path; không xem Path là ranh giới bảo mật tuyệt đối |
| `Max-Age` | Tuổi thọ tính bằng giây; có ưu tiên hơn `Expires` nếu cùng xuất hiện | Cookie hết hạn hoặc bị xóa tại ngưỡng đã quy định |
| `Expires` | Thời điểm hết hạn tuyệt đối theo cú pháp cookie | Định dạng ngày, thời gian và đồng hồ trong môi trường test |
| Không có `Max-Age`/`Expires` | Thường là session cookie phía browser | Test với vòng đời browser thực; không suy ra chắc chắn bị xóa ở mọi lần đóng browser |

**Host-only cookie:** nếu không có `Domain`, cookie được giới hạn ở host đã đặt (với các quy tắc browser áp dụng). Nếu có `Domain=example.test`, cookie có thể được gửi tới các subdomain phù hợp. `Domain` không được dùng để đặt cookie tùy tiện cho host không liên quan hoặc public suffix. **Port không nằm trong cơ chế phạm vi của cookie**: hai ứng dụng trên cùng host nhưng khác port có thể liên quan đến cùng tập cookie.

Các tiền tố thường gặp:

- `__Secure-`: cookie phải có `Secure` và được đặt từ ngữ cảnh bảo mật phù hợp.
- `__Host-`: ngoài `Secure` còn yêu cầu `Path=/` và **không có `Domain`**, giúp giới hạn cookie vào host đặt nó; ví dụ `__Host-sid` ở trên.

Không đánh đồng các tiền tố hoặc `HttpOnly` với một cơ chế phân quyền: server vẫn phải xác minh session và quyền truy cập cho mỗi request.

### 3.2. Một số lỗi cookie thường gặp

- Login trả `Set-Cookie` nhưng request kế tiếp thiếu `Cookie` vì domain/path/scheme hoặc `SameSite` không phù hợp.
- Cookie phiên thiếu `Secure` trong production HTTPS hoặc thiếu `HttpOnly` khiến JavaScript có thể đọc giá trị.
- Server dùng `Domain` quá rộng, làm tăng bề mặt ảnh hưởng giữa các subdomain.
- Server trả hai `Set-Cookie` cùng tên nhưng khác `Path`/`Domain`; client có thể gửi nhiều cookie cùng tên và backend chọn nhầm giá trị.
- Client/library chỉ đọc header `Set-Cookie` đầu tiên, bỏ các cookie còn lại.
- Logout chỉ xóa cookie ở client nhưng phiên cũ vẫn dùng được nếu kẻ khác giữ session ID.
- Cookie có `Max-Age=0` nhưng xóa sai `Path` hoặc `Domain`, dẫn đến cookie cũ còn tồn tại.

## 4. Kiểm thử xác thực: session, bearer token và Basic

| Cơ chế | Cách gửi credential | Test cốt lõi |
| --- | --- | --- |
| Session cookie | `Cookie: sid=...` | Tạo phiên, gửi lại, hết hạn, thu hồi, cookie scope |
| Bearer token | `Authorization: Bearer <token>` | Token thiếu/sai/hết hạn, issuer/audience/scope khi áp dụng |
| HTTP Basic | `Authorization: Basic <base64(user:password)>` | Challenge, kiểm tra credential, chỉ dùng qua TLS |
| Xác thực qua proxy | `Proxy-Authorization` | Phân biệt 407 của proxy với 401 của origin |

`Basic` dùng Base64 cho username và password; **Base64 không mã hóa bảo mật**, vì vậy không truyền thông tin đăng nhập qua HTTP không được bảo vệ. Bearer token cũng cần TLS, vì ai sở hữu token hợp lệ có thể dùng nó theo quyền mà token cấp. Với token kiểu JWT, server cần xác minh chữ ký/thuật toán được phép, thời gian hiệu lực, issuer/audience và các claim phù hợp; không chỉ decode JSON payload rồi tin dữ liệu.

### 4.1. Status code liên quan đến xác thực/phân quyền

| Status | Ý nghĩa | Ví dụ đúng |
| --- | --- | --- |
| **401 Unauthorized** | Request thiếu thông tin xác thực hợp lệ cho tài nguyên được bảo vệ | Không có token, token sai/hết hạn; response 401 chứa challenge phù hợp trong `WWW-Authenticate` |
| **403 Forbidden** | Server hiểu request nhưng từ chối cho phép thao tác | User đã đăng nhập nhưng không có quyền admin |
| **404 Not Found** | Không tìm thấy resource; cũng có thể dùng để giấu sự tồn tại của resource bị cấm | API chọn không tiết lộ resource của user khác |
| **407 Proxy Authentication Required** | Proxy yêu cầu xác thực | Response có `Proxy-Authenticate`; khác với 401 của origin |
| **429 Too Many Requests** | Client vượt giới hạn rate limiting theo policy | Quá nhiều lần thử đăng nhập; không thay 401/403 một cách tùy tiện |

Một response 401 phải mang ít nhất một challenge `WWW-Authenticate` áp dụng cho resource đang yêu cầu. Ví dụ:

~~~http
GET /me HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Unauthorized","status":401}
~~~

Khi user hợp lệ nhưng thiếu quyền:

~~~http
GET /admin/reports HTTP/1.1
Host: api.example.test
Authorization: Bearer user-token

HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Forbidden","status":403}
~~~

Phân biệt thực dụng: **401** thường yêu cầu xác thực lại hoặc cung cấp credential hợp lệ; **403** có nghĩa credentials hiện có không đủ hoặc server từ chối truy cập theo policy. Một số API cố tình trả **404** để tránh tiết lộ sự tồn tại của tài nguyên của người khác. Test phải bám vào hợp đồng đã chọn, không ép mọi resource bị cấm phải trả 403.

### 4.2. Đừng coi HTTP 200 là bằng chứng xác thực đúng

Nếu client không có cookie/token mà `GET /me` trả 200 chứa thông tin user trước đó do cache lỗi, đó là lỗ hổng. Ngược lại, test gửi token giả và nhận 401 chỉ chứng minh một đường xử lý từ chối; cần thêm các ca token **hợp lệ của user khác**, token đã hết hạn, credential bị thu hồi và request đến tài nguyên sở hữu bởi principal khác.

Trong môi trường có nhiều cơ chế xác thực, phải xác định policy nếu request đồng thời mang `Cookie` và `Authorization`. Server nên áp thứ tự ưu tiên rõ ràng hoặc từ chối trường hợp mâu thuẫn; test không được giả định API sẽ chọn principal nào nếu hợp đồng chưa định nghĩa.

## 5. Authorization: quyền truy cập phải gắn với resource và thao tác

Một lỗi phổ biến là endpoint kiểm tra “đã đăng nhập” nhưng không kiểm tra resource được yêu cầu **thuộc về ai**. Ví dụ:

~~~http
GET /users/101/invoices/9001 HTTP/1.1
Host: api.example.test
Authorization: Bearer token-of-user-101
~~~

Request trên có thể hợp lệ. Nhưng nếu chỉ đổi URL:

~~~http
GET /users/102/invoices/9002 HTTP/1.1
Host: api.example.test
Authorization: Bearer token-of-user-101
~~~

server phải xét quan hệ giữa principal 101, resource 9002 và action **read invoice**. Nếu user 101 không có quyền, request phải bị từ chối hoặc che giấu bằng 404 theo chính sách, **không trả invoice của 102**. Đây là lỗi kiểm soát truy cập theo đối tượng (thường được gọi là broken object-level authorization/IDOR).

### 5.1. Kiểm thử theo bốn chiều

| Chiều | Ví dụ | Câu hỏi kiểm thử |
| --- | --- | --- |
| **Principal** | Anonymous, user A, user B, admin, service account | Ai đang thực sự được server xác thực? |
| **Resource** | `/users/A`, `/users/B`, tài nguyên public/private | Tài nguyên này thuộc ai? |
| **Action** | GET, POST, PUT, PATCH, DELETE | Principal có quyền thực hiện đúng hành động này? |
| **Context** | Tài nguyên đã khóa, tenant khác, token hết hạn, quyền thay đổi | Quyền có còn hợp lệ tại thời điểm request? |

Không chỉ dùng GET để chứng minh authorization đúng. Người dùng có thể được **xem** tài nguyên nhưng không được **sửa/xóa** nó. Ngoài method, backend cần kiểm tra từng operation thực tế: ví dụ endpoint PATCH có thể cho đổi display name nhưng không cho đổi role, owner ID, balance hoặc tenant ID.

### 5.2. Role và quyền trên trường dữ liệu

Giả sử:

- User thường được GET hồ sơ của chính mình và PATCH display name.
- Manager xem dữ liệu thuộc cùng tenant.
- Admin quản lý user trong phạm vi được ủy quyền.

Các bài test cần có:

1. User A GET/PATCH của A thành công theo hợp đồng.
2. User A GET/PATCH của B bị chặn; response không tiết lộ dữ liệu của B.
3. User A gửi `{"role":"admin"}` hoặc `{"ownerId":"B"}` qua PATCH bị từ chối hoặc bị bỏ qua theo hợp đồng; **không** cập nhật trường nhạy cảm.
4. User A dùng một HTTP method hoặc endpoint phụ không được phép để thực hiện cùng thay đổi cũng bị chặn.
5. Manager tenant X không đọc/sửa resource tenant Y dù ID tồn tại và biết đường dẫn.
6. Sau khi thu hồi quyền/role, request mới dùng token/session cũ không tiếp tục có quyền vượt quá policy.

Kiểm tra cả **trạng thái phía server sau request bị từ chối**. Một response 403 với body đúng vẫn là test thất bại nếu database đã bị sửa trước khi trả lỗi.

## 6. Vòng đời phiên: login, rotation, expiration và logout

Một bài kiểm thử session đầy đủ nên đi theo đường:

~~~text
Chưa đăng nhập
   -> POST /sessions (credential đúng)
   -> Nhận Set-Cookie / session mới
   -> GET /me thành công
   -> Session hết hạn hoặc bị revoke
   -> GET /me bị từ chối
   -> Đăng nhập lại, session mới
   -> POST /logout
   -> Cookie/session cũ không còn dùng được
~~~

### 6.1. Login và session fixation

Nếu ứng dụng dùng session ID cả trước và sau đăng nhập, cần **đổi/rotate ID khi chuyển sang trạng thái đã xác thực** để tránh session fixation. Test có thể lưu cookie trước login, đăng nhập rồi so sánh ID nếu hệ thống cung cấp cookie phù hợp; quan trọng hơn, kiểm tra ID cũ không được dùng làm phiên đã đăng nhập.

Response login thành công nên kiểm tra status theo hợp đồng, `Set-Cookie`, `Cache-Control` và phạm vi cookie. **Không ghi giá trị session ID/token thật vào log CI hoặc output báo cáo test.** Nếu dùng `HttpOnly`, không đọc cookie qua JavaScript để xác minh; kiểm tra response header trong test HTTP hoặc cookie storage của browser automation có quyền phù hợp.

### 6.2. Hết hạn và thu hồi

Có hai loại thời hạn khác nhau:

- **Cookie lifetime** do `Max-Age`/`Expires` và chính sách user agent quyết định client còn giữ/gửi cookie hay không.
- **Server session/token lifetime** do server kiểm tra; không được chấp nhận ID/token chỉ vì browser vẫn gửi cookie.

Test cần chủ động kiểm soát thời gian hoặc tạo fixture hết hạn thay vì ngủ nhiều phút. Khi logout, server nên làm phiên không còn hợp lệ, đồng thời trả `Set-Cookie` để browser xóa cookie đúng **name, Domain và Path**.

Ví dụ:

~~~http
HTTP/1.1 204 No Content
Cache-Control: no-store
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0

~~~

`Max-Age=0` yêu cầu xóa cookie trong phạm vi tương ứng; nhưng nếu **server không vô hiệu hóa session**, một bên còn giữ session ID có thể tiếp tục dùng nó. Với token tự chứa, chiến lược logout/thu hồi phụ thuộc thiết kế (danh sách revoke, thời hạn ngắn, rotate refresh token...), nên test cần làm rõ kỳ vọng thay vì giả định mọi token lập tức không còn hiệu lực.

### 6.3. Thay đổi mật khẩu và sự kiện nhạy cảm

Khi đổi mật khẩu, khóa tài khoản hoặc admin thu hồi quyền, có thể có chính sách thu hồi các session đang tồn tại. Bài test cần xác minh đúng policy: còn bao nhiêu session được giữ, session nào bị thu hồi, refresh token có được rotate, và request mới sau thay đổi quyền nhận status nào.

## 7. CSRF và CORS liên quan nhưng giải quyết vấn đề khác nhau

**CSRF (Cross-Site Request Forgery)** xảy ra khi một trang bên ngoài khiến browser của người dùng gửi request sử dụng **cookie xác thực được gửi tự động** tới ứng dụng đích. Nếu server chỉ dựa vào cookie để cho phép thay đổi trạng thái, một request ngoài ý muốn có thể được thực hiện.

**CORS (Cross-Origin Resource Sharing)** là cơ chế browser quyết định liệu JavaScript ở một origin có được đọc response hoặc gửi một số request cross-origin hay không. **CORS không thay thế xác thực, phân quyền hoặc phòng chống CSRF.** Một server bị cấu hình CORS nghiêm ngặt vẫn có thể xử lý một request trạng thái do browser gửi đến; việc script không được đọc response không đảm bảo dữ liệu không bị thay đổi.

### 7.1. Kiểm thử SameSite, CSRF token và Origin

Các biện pháp CSRF thường gồm:

- `SameSite=Lax` hoặc `Strict` khi phù hợp với UX, giúp giới hạn các tình huống cookie được tự động gửi cross-site.
- Token chống CSRF gắn với phiên hoặc request trong các thao tác thay đổi trạng thái.
- Kiểm tra `Origin` và, khi phù hợp, `Referer` hoặc Fetch Metadata như `Sec-Fetch-Site`.
- Không để các hành động thay đổi trạng thái xảy ra qua GET nếu có thể tránh; GET được định nghĩa là safe method.

Không giả định `SameSite=Lax` chặn **mọi** cross-site request: các điều hướng top-level bằng safe method có ngoại lệ; hành vi mặc định khi thiếu `SameSite` cũng có thể phụ thuộc browser. Một test CSRF đúng cần mô phỏng **browser thực** hoặc môi trường test có cùng chính sách cookie, thử từ origin/site khác, và xác nhận rằng request bị chặn **trước khi tạo side effect**.

### 7.2. Kiểm thử CORS có cookie

Ví dụ browser gửi request cross-origin đến API dùng cookie. Để JavaScript được đọc response có credential theo policy CORS, origin phải được chấp nhận phù hợp:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json

{"status":"ok"}
~~~

Những điểm cần test:

- Không dùng `Access-Control-Allow-Origin: *` để cho phép JavaScript đọc response của credentialed request; browser chặn tổ hợp wildcard với credentials.
- Nếu server phản hồi `Access-Control-Allow-Origin` động dựa trên `Origin`, cần kiểm tra giá trị được phép và header `Vary: Origin` nếu response được cache.
- Browser JavaScript thường cần cấu hình `credentials: "include"` khi muốn gửi cookie trong request cross-origin theo Fetch API; ngay cả vậy, cookie vẫn chịu `SameSite`, `Secure` và chính sách third-party cookie.
- Preflight `OPTIONS` và response `Access-Control-Allow-Methods`/`Access-Control-Allow-Headers` là cơ chế kiểm soát của browser, không phải bằng chứng người gọi có quyền đối với tài nguyên.
- `Set-Cookie` là response header đặc biệt mà JavaScript thông thường không được đọc qua Fetch, kể cả khi đưa tên này vào `Access-Control-Expose-Headers`.

Cookie là cơ chế thuộc phạm vi **site/domain/path**, còn CORS làm việc với **origin** (scheme, host, port). Hai khái niệm này khác nhau: một request có thể cross-origin nhưng same-site, hoặc cross-site và cross-origin. Test nên ghi rõ scheme/host/port của hai bên.

## 8. Redirect, cache và credential: các lỗi giao tiếp gián tiếp

### 8.1. Redirect từ endpoint được bảo vệ

Ví dụ client gửi `GET /private`, server trả `302 Location: /login`. Một browser có thể tự đi theo redirect và nhận trang đăng nhập 200. Nếu test chỉ nhìn status cuối cùng, nó có thể hiểu nhầm dữ liệu riêng tư đã được truy cập thành công.

Đối với API, cần quy định rõ khi nào trả `401` trực tiếp và khi nào redirect về trang login. Kiểm tra **response trung gian** bằng chế độ không tự follow; sau đó test chế độ follow để xem URL đích, method và policy credential.

Khi redirect đổi **origin**, không chuyển `Authorization` hoặc cookie bằng cách copy mọi header tùy tiện. Browser cookie jar áp domain/path/secure policy; HTTP client cần có policy bảo vệ credential. Nếu client backend follow URL do nguồn không tin cậy cung cấp, cần kiểm thử việc chặn đích nội bộ/không được phép để tránh SSRF.

### 8.2. Shared cache và nội dung có xác thực

`Cache-Control: private` giúp ngăn shared cache lưu response riêng; `no-store` cấm lưu response theo quy tắc HTTP caching. Đối với response cho request có `Authorization`, shared cache còn chịu các hạn chế riêng và chỉ có thể lưu/tái sử dụng trong những trường hợp được chuẩn hoặc directive phù hợp cho phép.

**`Set-Cookie` xuất hiện không tự động có nghĩa response bị cấm cache.** Test phải xem toàn bộ cache policy. Tương tự, `Vary: Cookie` hay `Vary: Authorization` không thay thế bảo vệ dữ liệu theo principal, giới hạn shared cache và kiểm tra quyền.

Các test cần thực hiện với hai người dùng A/B qua cùng proxy/CDN: A xem `/me` rồi B xem `/me`; không bao giờ dùng body riêng của A để trả cho B. Test cũng cần kiểm tra sau logout, refresh, redirect và 304/revalidation để phát hiện dữ liệu riêng được sử dụng lại ngoài policy.

## 9. Ma trận kiểm thử đề xuất

Giả sử fixture có:

- `POST /sessions` nhận credential thử nghiệm và tạo session cookie.
- `DELETE /sessions/current` logout, vô hiệu hóa session và xóa cookie.
- `GET /me` yêu cầu một session hoặc bearer token hợp lệ.
- `GET /admin/reports` yêu cầu role admin.
- `GET /users/{id}` và `PATCH /users/{id}` chỉ cho đúng owner hoặc role có quyền.
- `POST /transfers` là thao tác thay đổi trạng thái cần bảo vệ CSRF nếu dùng cookie từ browser.

Các status chính xác là **hợp đồng fixture**, không phải kết quả bắt buộc cho mọi ứng dụng. Mỗi ca nên kiểm tra **cả status/body lẫn trạng thái server sau request** nếu có side effect.

| ID | Tình huống | Kỳ vọng theo fixture | Lỗi phát hiện |
| --- | --- | --- | --- |
| AU01 | `GET /me` không credential | 401 và `WWW-Authenticate` phù hợp | Endpoint riêng tư bị public |
| AU02 | Bearer token giả/sai chữ ký | 401, không trả dữ liệu | Tin token chưa xác minh |
| AU03 | Bearer token hết hạn | 401, không trả dữ liệu | Không kiểm tra expiry |
| AU04 | Bearer token hợp lệ của A | 200, chỉ dữ liệu của A | Gắn nhầm principal |
| AU05 | A dùng token của A gọi `/admin/reports` | 403 | Bỏ qua kiểm tra role |
| AU06 | Admin gọi `/admin/reports` | 200 theo hợp đồng | Từ chối nhầm quyền hợp lệ |
| AU07 | A GET `/users/B` | 403/404 theo policy, không lộ dữ liệu B | Broken object-level authorization |
| AU08 | A PATCH `/users/B` | Bị chặn; dữ liệu B không đổi | Ghi trước rồi mới trả lỗi |
| AU09 | A PATCH `role=admin` trên hồ sơ A | Không nâng quyền | Mass assignment |
| AU10 | User tenant X đọc object tenant Y | Bị chặn dù biết object ID | Truy cập chéo tenant |
| AU11 | Login đúng | Set-Cookie đúng, request sau xác thực được | Login 200 nhưng không tạo phiên |
| AU12 | Login sai | Status lỗi theo hợp đồng, không tạo authenticated session | Phát hành cookie đăng nhập sai |
| AU13 | Login khi có session ID cũ | Session mới/rotated theo policy; ID cũ không leo thang | Session fixation |
| AU14 | Cookie thiếu/sai Domain hoặc Path | Client gửi hoặc không gửi đúng phạm vi | Cookie scope quá rộng hoặc không hoạt động |
| AU15 | Session cookie thiếu Secure/HttpOnly | Test policy production thất bại | Rò cookie qua HTTP hoặc JS |
| AU16 | Cookie `SameSite=None` thiếu Secure | Browser hiện đại từ chối theo policy | Dùng cross-site cookie sai |
| AU17 | Nhiều `Set-Cookie` trong một response | Parser giữ từng cookie đúng | Gộp header sai |
| AU18 | Session hết hạn ở server | 401 hoặc policy đã định, dù client gửi cookie | Tin cookie cũ |
| AU19 | Logout rồi gửi lại session ID cũ | Không được xác thực | Chỉ xóa cookie mà không revoke server |
| AU20 | Xóa cookie đúng name/Path/Domain | Cookie không còn được gửi | Cookie cũ vẫn sống vì scope sai |
| AU21 | Đổi mật khẩu/thu hồi role | Session/token cập nhật quyền theo policy | Dùng đặc quyền đã bị thu hồi |
| AU22 | Cross-site POST với session cookie | Bị chặn bằng CSRF policy, không side effect | CSRF |
| AU23 | Cross-site top-level GET với Lax cookie | Hành vi phù hợp browser và contract; không thay đổi trạng thái | Dùng GET để thực hiện ghi |
| AU24 | Credentialed CORS với wildcard origin | Browser không cho JS đọc response | Cấu hình CORS nguy hiểm/sai |
| AU25 | Origin được phép, credentialed CORS | ACAO cụ thể và ACAC đúng, khi thích hợp có Vary | Không dùng được cross-origin session |
| AU26 | Origin không được phép | Browser chặn truy cập response; server vẫn tự kiểm tra auth | Nhầm CORS với authorization |
| AU27 | GET private qua shared cache với A/B | Không trả dữ liệu A cho B | Rò dữ liệu cache |
| AU28 | Redirect cross-origin có bearer/cookie | Credential không bị chuyển tùy tiện | Lộ token qua redirect |
| AU29 | 302 tới trang login khi chưa xác thực | Test quan sát cả 302 và trang cuối | Nhầm final 200 với quyền truy cập |
| AU30 | Request có cả cookie A và bearer B | Áp precedence/từ chối theo policy | Identity confusion |
| AU31 | Basic authentication không được bảo vệ TLS | Bị chặn theo policy của môi trường | Lộ credential được Base64 |
| AU32 | Quá ngưỡng login attempts | Áp rate limit, có thể 429 theo policy | Thiếu giới hạn thử credential |
| AU33 | Proxy yêu cầu credential | 407 và Proxy-Authenticate phù hợp | Nhầm 407 với 401 |
| AU34 | HEAD/GET cùng tài nguyên bị cấm | Quyền nhất quán, HEAD không có response content | Bypass bằng method HEAD |

Ngoài các happy path, nên có **chuỗi yêu cầu liên tiếp**: login → dùng session → đổi quyền → gọi lại → logout → thử tái sử dụng session cũ. Các lỗi xác thực và quyền thường chỉ hiện ra khi state thay đổi qua nhiều request.

## 10. Thực hành bằng curl

Giả sử một fixture ở `https://localhost:8443` có TLS và chứng chỉ đã được máy kiểm thử tin cậy. Endpoint `POST /sessions` trong ví dụ nhận JSON; tài khoản và token dưới đây chỉ là **giá trị giả của môi trường test**. Không tắt xác minh TLS bằng tùy chọn `-k` khi thử hành vi bảo mật.

~~~bash
BASE=https://localhost:8443

# 1. Gửi request chưa đăng nhập để quan sát 401/challenge.
curl -i "$BASE/me"

# 2. Login, lưu cookie vào file chỉ dùng cho test.
curl -i "$BASE/sessions" \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"demo","password":"test-only"}' \
  --cookie-jar test-cookies.txt

# 3. Gửi cookie đã lưu cho request kế tiếp.
curl -i "$BASE/me" --cookie test-cookies.txt

# 4. Dùng token test để truy cập tài nguyên đủ quyền.
curl -i "$BASE/me" \
  -H 'Authorization: Bearer token-user-a-test-only'

# 5. Token của user không có quyền admin phải bị chặn.
curl -i "$BASE/admin/reports" \
  -H 'Authorization: Bearer token-user-a-test-only'

# 6. Thử quyền trên object của user B.
curl -i "$BASE/users/B" \
  -H 'Authorization: Bearer token-user-a-test-only'

# 7. Không tự follow để thấy redirect trung gian, nếu có.
curl -i "$BASE/private"

# 8. Logout (method theo hợp đồng fixture).
curl -i -X DELETE "$BASE/sessions/current" \
  --cookie test-cookies.txt \
  --cookie-jar test-cookies.txt

# 9. Thử lại sau logout: session cũ không được xác thực.
curl -i "$BASE/me" --cookie test-cookies.txt
~~~

**Lưu ý về curl:** `--cookie-jar` lưu cookie để dùng ở các lệnh sau, còn `--cookie` nạp chúng cho request. File cookie có thể chứa session ID thật của môi trường thử nghiệm: chỉ dùng trong khu vực test an toàn, giới hạn quyền truy cập và xóa khi hoàn tất. Khi muốn chứng minh **server đã thu hồi** session, lưu lại giá trị ID trước logout trong một công cụ test bảo mật, rồi thử gửi lại ID cũ có chủ đích; nếu chỉ dùng cookie jar đã xóa cookie, test mới xác nhận phía client không gửi cookie nữa.

`curl` không mô phỏng toàn bộ hành vi cookie và CORS của browser. Đặc biệt, kiểm thử `SameSite`, khả năng JavaScript đọc cookie và việc Fetch bị browser chặn phải thực hiện trong **trình duyệt thực hoặc browser automation**. Response header `Set-Cookie` xuất hiện trên `curl -i` không chứng minh browser đã chấp nhận cookie.

## 11. Ví dụ integration test Java HttpClient và JUnit 5

Đoạn mã sử dụng JDK 17+ và JUnit Jupiter 5. Fixture giả định:

- `GET /me` không credential → 401, có `WWW-Authenticate: Bearer ...`.
- Bearer `token-user-a-test-only` → 200, body chứa đúng user A.
- `GET /admin/reports` với token user A → 403.
- `GET /users/B` với token A → 404 theo policy giấu resource, không rò thông tin.
- `POST /sessions` với credential thử nghiệm đúng → 200, phát cookie `__Host-sid` có `Secure`, `HttpOnly`, `Path=/` và `SameSite=Lax`.

Để kiểm tra các header credentialed response trực tiếp, dùng `BodyHandlers.ofString`; môi trường fixture có thể là HTTP trên localhost cho test bearer, nhưng **test cookie Secure phải được chạy trên HTTPS với trust certificate phù hợp**.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Locale;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AuthenticationAuthorizationTest {
    private static final URI BASE = URI.create("https://localhost:8443/");
    private static final String USER_A_TOKEN = "token-user-a-test-only";

    private final HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    private HttpResponse<String> send(HttpRequest req) throws Exception {
        return client.send(req, HttpResponse.BodyHandlers.ofString());
    }

    private static HttpRequest.Builder request(String path) {
        return HttpRequest.newBuilder(BASE.resolve(path))
                .timeout(Duration.ofSeconds(5));
    }

    @Test
    void anonymousCallerGets401AndChallenge() throws Exception {
        var response = send(request("me").GET().build());

        assertEquals(401, response.statusCode());
        assertFalse(response.headers()
                .allValues("WWW-Authenticate").isEmpty());
    }

    @Test
    void authenticatedUserCanReadOwnProfile() throws Exception {
        var response = send(request("me")
                .header("Authorization", "Bearer " + USER_A_TOKEN)
                .GET().build());

        assertEquals(200, response.statusCode());
        assertTrue(response.body().contains("\"userId\":\"A\""));
    }

    @Test
    void normalUserCannotAccessAdminEndpoint() throws Exception {
        var response = send(request("admin/reports")
                .header("Authorization", "Bearer " + USER_A_TOKEN)
                .GET().build());

        assertEquals(403, response.statusCode());
    }

    @Test
    void normalUserCannotReadAnotherUsersObject() throws Exception {
        var response = send(request("users/B")
                .header("Authorization", "Bearer " + USER_A_TOKEN)
                .GET().build());

        // Fixture che sự tồn tại của resource bằng 404.
        assertEquals(404, response.statusCode());
        assertFalse(response.body().contains("private-user-b-data"));
    }

    @Test
    void loginReturnsScopedSessionCookie() throws Exception {
        var response = send(request("sessions")
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"username\":\"demo\",\"password\":\"test-only\"}",
                        StandardCharsets.UTF_8))
                .build());

        assertEquals(200, response.statusCode());
        List<String> cookies = response.headers().allValues("Set-Cookie");
        assertFalse(cookies.isEmpty());

        boolean validSessionCookie = cookies.stream().anyMatch(header -> {
            String value = header.toLowerCase(Locale.ROOT);
            return value.startsWith("__host-sid=")
                    && value.contains("; path=/")
                    && value.contains("; secure")
                    && value.contains("; httponly")
                    && value.contains("; samesite=lax")
                    && !value.contains("; domain=");
        });
        assertTrue(validSessionCookie);
    }
}
~~~

Điều chỉnh khi áp dụng:

- Test `loginReturnsScopedSessionCookie` kiểm tra **header đã phát ra**, chưa chứng minh browser sẽ chấp nhận hoặc tự gửi cookie. Bổ sung bài test browser thật, qua HTTPS.
- `String.contains` dùng ở đây để diễn giải fixture tối giản; assertion nghiệp vụ nên parse JSON và kiểm tra trường/giá trị cụ thể theo schema.
- Không đưa token hoặc mật khẩu thật vào source/test report; dùng secret fixture hoặc token cấp riêng cho môi trường test.
- Các test thay đổi session hoặc role phải có tài nguyên và principal riêng, dọn sạch sau chạy để tránh ảnh hưởng chéo.
- Nếu API cố ý trả 403 thay cho 404 với object của B, đổi kỳ vọng theo hợp đồng và vẫn kiểm tra **không có dữ liệu B và không có side effect**.
- Với `HttpClient`, cookie tự động cần `CookieHandler`/`CookieManager` được cấu hình. Một client không có cookie jar không thể dùng để kết luận browser không lưu cookie.

## 12. Kiểm thử trình duyệt: bổ sung cho HTTP integration test

Một số quy tắc cookie chỉ có ý nghĩa khi được kiểm tra trong browser. Nên thiết lập hai test origin/site độc lập, HTTPS hợp lệ và fixture có endpoint đọc/ghi có kiểm soát.

**Ca A: HttpOnly.** Login ở `app.example.test`; kiểm tra cookie xuất hiện trong browser cookie storage, gửi được tới `GET /me` và **không thấy qua `document.cookie`**. Đồng thời bảo đảm cookie khác không có HttpOnly (nếu fixture có) vẫn có thể quan sát, để xác nhận môi trường test đang chạy đúng.

**Ca B: Secure và Domain/Path.** Từ trang HTTPS, xác nhận cookie hợp lệ được gửi tới URL trùng scope; khi request sang host/path không khớp, cookie không được gửi. Với kịch bản HTTP, browser không được lộ cookie Secure ra kết nối không an toàn theo policy áp dụng.

**Ca C: SameSite và CSRF.** Trang ở một site khác cố thực hiện POST thay đổi trạng thái tới API dùng cookie. Kiểm tra cookie có được đính kèm theo rule SameSite hay không; kể cả khi được đính kèm, server vẫn phải bảo vệ thao tác bằng CSRF token/Origin check nếu policy yêu cầu. Sau request, kiểm tra database **không thay đổi** nếu phép thử bị từ chối.

**Ca D: credentialed CORS.** Dùng Fetch từ origin khác với `credentials: "include"`; xác nhận response có `Access-Control-Allow-Origin` đúng origin cho phép và `Access-Control-Allow-Credentials: true`. Kiểm tra browser chặn đọc response khi server dùng wildcard origin với credentials, đồng thời không suy rằng việc chặn đọc đó tự chặn side effect.

**Ca E: logout và session revocation.** Login → xác nhận `/me` hoạt động → logout → thử lại trong browser; sau đó thử phát lại cookie cũ ở môi trường test bằng HTTP client. Cả cookie phía browser lẫn session phía server đều cần đạt policy thu hồi.

Khi tạo các test này, phân biệt rõ **site** với **origin**: CORS phân biệt cả scheme, hostname và port; SameSite xét khái niệm site có quy tắc riêng. Việc dựng hai port trên cùng hostname có thể tạo cross-origin mà không tạo cross-site; cần chọn domain thử nghiệm phù hợp với mục tiêu.

## 13. Các sai lầm dễ gặp và hướng chẩn đoán

| Hiện tượng | Nguyên nhân phổ biến | Hướng xử lý |
| --- | --- | --- |
| Login 200 nhưng `GET /me` luôn 401 | Browser không lưu/gửi cookie do SameSite, Secure, Domain, Path hoặc credentials mode | Xem Set-Cookie, cookie jar và Cookie ở request sau |
| Cookie hiện trong header nhưng JavaScript không đọc được | `HttpOnly` đang hoạt động đúng | Kiểm tra bằng HTTP/browser storage phù hợp, không đòi `document.cookie` |
| User thường đọc được ID của người khác | Backend chỉ kiểm tra đã login | Kiểm tra quyền theo object/tenant/action ở server |
| 403 nhưng resource vẫn bị thay đổi | Side effect xảy ra trước authorization | Đặt kiểm tra quyền trước ghi và assert trạng thái sau |
| Token sai vẫn được tin | Chỉ decode JWT, bỏ signature/claim validation | Xác minh chữ ký, issuer/audience/expiry theo policy |
| Logout rồi cookie cũ vẫn truy cập được | Chỉ xóa client cookie, chưa revoke server session | Vô hiệu hóa session, kiểm tra replay ID cũ |
| Xóa cookie không thành công | Không khớp name/Domain/Path | Gửi cookie hết hạn đúng scope |
| A nhận dữ liệu B từ CDN | Shared cache lưu response riêng sai | Kiểm tra Cache-Control và phân tách principal |
| Trình duyệt báo CORS nhưng API đã sửa dữ liệu | Server xử lý request, browser chỉ chặn script đọc response | Bổ sung CSRF và authorization phía server |
| API trả 200 trang login thay cho JSON riêng | Client tự follow 302 tới login | Tắt auto-follow để thấy response trung gian |
| Cookie không được gửi sang app khác dù cùng công ty | Domain/Path/SameSite hoặc site khác | Kiểm tra scope bằng browser, không copy Cookie header thủ công |
| Thêm `Vary: Cookie` nhưng vẫn rò dữ liệu | Vary không thay kiểm soát private/shared và auth | Chỉnh cache policy và kiểm tra tách user |

## 14. Checklist trước khi chấp nhận triển khai

- [ ] Có hợp đồng rõ cho credential, auth challenge, status chưa xác thực/thiếu quyền và trường hợp che sự tồn tại bằng 404.
- [ ] Session cookie dùng `Secure`, `HttpOnly`, `SameSite`, `Domain` và `Path` phù hợp môi trường production.
- [ ] Test kiểm tra `Set-Cookie` ở response và `Cookie` ở request sau, không chỉ status login.
- [ ] Có test session hết hạn, logout, thu hồi, rotation sau login và phát lại session cũ.
- [ ] Bearer token được kiểm tra chữ ký/claim/expiry và không bị gửi tùy tiện sang origin khác.
- [ ] Mỗi tài nguyên và hành động kiểm tra ownership/role/tenant, kể cả PATCH/DELETE và thay đổi trường nhạy cảm.
- [ ] Response bị từ chối không làm thay đổi dữ liệu hoặc tiết lộ field riêng.
- [ ] Phân biệt `401`, `403`, `404`, `407` và có `WWW-Authenticate` khi trả 401.
- [ ] Các endpoint dùng cookie cho thao tác thay đổi trạng thái có phòng chống CSRF phù hợp.
- [ ] CORS credentialed được kiểm thử trong browser; không coi CORS thay thế auth/CSRF.
- [ ] Redirect và cache không làm rò `Authorization`, cookie hoặc dữ liệu giữa hai user.
- [ ] Có cả test ở tầng HTTP và test browser cho `SameSite`, `Secure`, `HttpOnly`.
- [ ] Dữ liệu test, cookie jar, token và trace được bảo vệ, không ghi bí mật vào log.

## 15. Câu hỏi tự kiểm tra

1. `Set-Cookie` và `Cookie` khác nhau thế nào? **Set-Cookie** do server gửi trong response để thiết lập/cập nhật cookie; **Cookie** do client gửi trong request khi phù hợp scope.
2. Cookie có `HttpOnly` có được gửi trong request HTTP không? **Có**, nếu đủ điều kiện phạm vi; nó chỉ hạn chế truy cập bằng JavaScript.
3. User đã login nhưng không có quyền admin nên nhận 401 hay 403? **Thường là 403** theo chính sách từ chối quyền; 401 dành cho trường hợp thiếu credential hợp lệ.
4. Có thể trả 404 khi user A cố đọc tài nguyên riêng của B không? **Có**, nếu API chọn che giấu sự tồn tại của tài nguyên đó.
5. Vì sao xóa cookie khi logout chưa đủ? **Vì session ID cũ có thể vẫn hợp lệ ở server** nếu chưa bị thu hồi.
6. `SameSite=Lax` có thay thế toàn bộ cơ chế chống CSRF không? **Không**; vẫn cần đánh giá từng request và chính sách CSRF phù hợp.
7. Browser chặn JavaScript đọc response do CORS, có nghĩa server chắc chắn chưa thực hiện POST không? **Không**. CORS không phải cơ chế kiểm tra phân quyền hoặc chống CSRF phía server.
8. `Vary: Cookie` có đủ ngăn shared cache trả hồ sơ A cho B không? **Không**; cần chính sách cache riêng/an toàn và kiểm tra phân quyền.
9. Nếu chỉ gửi token của A đến `/users/B` và nhận 403 thì test đã đủ chưa? **Chưa**. Cần xác minh dữ liệu B không xuất hiện và không có side effect, đồng thời test các method/role khác.
10. Vì sao cần dùng browser thật để test SameSite? **Vì curl/Java HttpClient không thực thi đầy đủ chính sách cookie, site và CORS giống trình duyệt.**

**Tài liệu chuẩn tham khảo:** [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) (authentication, authorization, 401/403/404/407, redirect); [RFC 6265 – HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html) (cookie và phạm vi); [MDN – Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies) (thuộc tính cookie và hành vi trình duyệt); [MDN – Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS); [OWASP – Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html); [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html) (shared cache và thông tin xác thực).
