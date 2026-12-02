# Cookie là gì: Set-Cookie ở phản hồi và Cookie ở yêu cầu

**Cookie là một mẩu dữ liệu nhỏ do user agent lưu và có thể gửi lại trong những HTTP request phù hợp.** Cơ chế cốt lõi gồm **hai header mang dữ liệu theo hai chiều ngược nhau**:

- **`Set-Cookie`** nằm trong **response** từ server để yêu cầu user agent lưu, cập nhật hoặc xóa cookie.
- **`Cookie`** nằm trong **request** từ client để gửi các cặp `name=value` đã được chọn theo URL, thời hạn, thuộc tính bảo mật và chính sách của user agent.

Ví dụ, server trả `Set-Cookie: theme=dark; Path=/; Max-Age=2592000`. Ở một GET phù hợp về sau, browser có thể gửi `Cookie: theme=dark`. **Server không cần gửi lại lệnh Set-Cookie trong từng response; browser cũng không gửi các thuộc tính Path, Max-Age hay HttpOnly trong Cookie request header.**

HTTP được tổ chức theo các trao đổi request–response và không tự định nghĩa một phiên đăng nhập kéo dài qua nhiều request. Cookie là một trong những cơ chế giúp ứng dụng ghi nhớ **ngữ cảnh** như sở thích giao diện, session ID hoặc tham chiếu tới một giỏ hàng. Tuy nhiên, **cookie không tự xác thực người dùng và không tự chứng minh quyền truy cập**: server phải xác minh session/token và authorization cho từng tài nguyên cần bảo vệ.

Bài thuộc chương **Cookie và trạng thái** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Trong phạm vi tìm hiểu hành trình HTTP request–response qua URL, method, status code, headers, body, HTTP/1.1–HTTP/3 và kết nối, bài sẽ thực hành đọc/ghi cookie, phân tích redirect, cache, content negotiation và lỗi truyền tải. Trọng tâm đặc biệt là đọc đúng **thông điệp Set-Cookie ở phản hồi** và **Cookie ở yêu cầu** thay vì lẫn hai chiều hoặc coi cookie là một phiên server hoàn chỉnh.

Sau bài học, bạn có thể:

1. Phân biệt rõ chiều truyền, cú pháp và trách nhiệm của `Set-Cookie` và `Cookie`.
2. Theo dõi vòng đời cookie qua login, redirect, request tiếp theo, hết hạn và logout.
3. Giải thích cách **Domain, Path, Secure, HttpOnly, SameSite, Expires, Max-Age**, cookie prefix và chính sách browser quyết định lúc nào cookie được gửi.
4. Tránh lỗi gộp nhiều `Set-Cookie`, gửi lại cookie attributes trong `Cookie`, tin cookie value mà không kiểm chứng hoặc dùng cookie làm authorization.
5. Phân biệt cookie preference, opaque session identifier, signed token và trạng thái nghiệp vụ nằm ở server.
6. Chẩn đoán cookie không được lưu, không được gửi, bị CORS/SameSite chặn, bị xóa sai scope hoặc bị cache/proxy làm sai.
7. Thực hành với thông điệp HTTP, cURL cookie jar và Java 11+ `HttpClient`/`CookieManager`.

## 1. Tại sao HTTP cần một cơ chế cookie?

Xét hai request độc lập:

```http
GET /shop HTTP/1.1
Host: shop.example.com
Accept: text/html

```

```http
GET /cart HTTP/1.1
Host: shop.example.com
Accept: application/json

```

Chỉ nhìn method, URI và các header trên, server **không có cơ chế phiên mặc định** để biết hai request thuộc cùng một khách hàng. IP có thể thay đổi; nhiều người dùng chung proxy/NAT; HTTP/2/HTTP/3 có thể multiplex nhiều stream. Kết nối TCP/TLS/QUIC **không phải** danh tính đăng nhập ứng dụng.

Cookie giải quyết một phần: server hoặc JavaScript (trong trường hợp cho phép) đặt một giá trị nhỏ ở user agent; user agent gửi lại giá trị đó khi URL và chính sách phù hợp. Server có thể dùng cookie để:

| Loại cookie | Ví dụ | Mục đích | Yêu cầu tin cậy |
|---|---|---|---|
| **Preference** | `locale=vi`, `theme=dark` | Ghi nhớ ngôn ngữ/giao diện | Kiểm tra giá trị cho phép; không dùng làm quyền |
| **Session ID** | `sid=opaque-random-id` | Tra phiên user trong session store | SID bí mật, khó đoán, xác thực và kiểm tra quyền |
| **Signed state token** | `auth=signed-token` | Mang thông tin được server xác minh chữ ký | Xác minh chữ ký, issuer, expiry, audience, revocation |
| **Anonymous cart reference** | `cartRef=opaque-id` | Xác định giỏ hàng khách chưa login | Kiểm tra owner/capability và thao tác được phép |
| **CSRF-related cookie** | `csrf=nonce` theo một số kiến trúc | Tham gia cơ chế chống CSRF | Phải triển khai pattern an toàn, không chỉ kiểm tra có cookie |

**Cookie không có ngữ nghĩa “login” cố định ở tầng HTTP.** `locale=vi` không xác nhận user; `sid=...` chỉ có giá trị bảo mật nếu server tạo, quản lý, xác minh và thu hồi nó đúng cách.

## 2. Nhìn toàn bộ hành trình Set-Cookie → Cookie

Ví dụ một ứng dụng tại `https://app.example.com`:

```mermaid
sequenceDiagram
    participant B as Browser / Cookie Jar
    participant S as Application Server
    participant R as Session Store
    B->>S: GET /account (chưa có cookie)
    S-->>B: 401 hoặc 303 tới /login
    B->>S: POST /login + thông tin xác thực
    S->>S: Kiểm tra credentials
    S->>R: Tạo session SID-42 cho user u42
    R-->>S: Session còn hiệu lực
    S-->>B: 303 + Set-Cookie: __Host-sid=...
    Note over B: Lưu cookie theo policy
    B->>S: GET /account + Cookie: __Host-sid=...
    S->>R: Xác minh SID và kiểm tra expiry
    R-->>S: user u42
    S->>S: Kiểm tra quyền đọc /account
    S-->>B: 200 OK + representation tài khoản
```

Sáu điều cần ghi nhớ:

1. `Set-Cookie` là **response header**, không phải request body.
2. Browser quyết định có **chấp nhận và lưu cookie** hay không theo Domain, Path, Secure, SameSite, expiry, privacy policy và các quy tắc khác.
3. Ở request kế tiếp, browser chọn các cookie phù hợp và gửi chúng qua **`Cookie` request header**.
4. Server xác minh **giá trị** cookie; browser đã gửi không đồng nghĩa cookie hợp lệ.
5. Một request không cần đi cùng TCP connection với request tạo cookie; cookie có thể được gửi sau khi mở connection mới.
6. Login và authorization là **quy tắc ứng dụng**, còn HTTP cookie là cơ chế vận chuyển state giữa các request.

**Không có quy tắc mọi cookie được Set-Cookie thành công sẽ xuất hiện trong mọi request về sau.** Scope, tuổi, bảo mật, chế độ gửi credentials và chính sách browser có thể chặn.

## 3. Cú pháp Set-Cookie và Cookie khác nhau thế nào?

### 3.1. Response Set-Cookie

Cú pháp khái quát:

```text
Set-Cookie: <name>=<value>; <attribute>[; <attribute>...]
```

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Set-Cookie: theme=dark; Path=/; Max-Age=2592000; SameSite=Lax
Cache-Control: private

<html><body>Đã ghi nhớ giao diện tối.</body></html>
```

Tại đây:

- `theme=dark` là **cookie-pair** gồm tên/giá trị.
- `Path=/` xác định request path được áp dụng.
- `Max-Age=2592000` xác định thời hạn tồn tại tính theo giây.
- `SameSite=Lax` giới hạn cách gửi cookie trong các ngữ cảnh cross-site.

Các attribute nằm sau dấu `;` **không trở thành các cặp cookie được gửi lại**.

### 3.2. Request Cookie

Một GET về sau có thể là:

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Accept: text/html
Cookie: theme=dark

```

Nếu có nhiều cookie phù hợp:

```http
Cookie: theme=dark; locale=vi; __Host-sid=opaque-session-id
```

**`Cookie` request header chứa các cặp `name=value`**; không gắn `Path=/`, `SameSite=Lax`, `HttpOnly`, `Secure` hoặc `Expires` vào danh sách cặp. Những attribute chỉ đi trong `Set-Cookie` ở response hoặc được user agent lưu làm metadata.

### 3.3. Bảng đối chiếu hướng truyền

| Thuộc tính | `Set-Cookie` | `Cookie` |
|---|---|---|
| Nằm ở | **Response** từ server | **Request** từ client |
| Ai chủ động tạo? | Server (hoặc script trong những giới hạn của browser) | User agent/chương trình client |
| Nội dung chính | Một cookie-pair kèm attributes | Một hoặc nhiều cookie-pairs |
| Có `Path`/`Domain`/`SameSite` không? | Có thể có | **Không gửi lại** dưới dạng attribute |
| Vai trò | Lưu/cập nhật/xóa cookie | Truyền cookie phù hợp để server xử lý |
| Là bằng chứng xác thực? | Không tự nó | Không; server phải xác minh |
| Có thể xuất hiện ở 3xx? | Có, user agent có thể xử lý | Cookie được gửi ở request follow redirect nếu hợp lệ |

**Header field names không phân biệt chữ hoa–thường** theo HTTP; `set-cookie` hay `Set-Cookie` là cùng field về mặt giao thức. Nhưng **cookie name và value** là dữ liệu theo định nghĩa riêng, không được tự đổi chữ hoa/thường hoặc normalize tùy ý.

## 4. Một response có thể tạo nhiều cookie: đừng gộp Set-Cookie bằng dấu phẩy

Muốn đặt session và locale, server gửi **nhiều trường `Set-Cookie`**:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-sid=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Lax
Cache-Control: private, no-store

```

Không viết:

```http
Set-Cookie: __Host-sid=opaque-random-id; Path=/, locale=vi; Path=/
```

để thay thế hai header độc lập. **`Set-Cookie` có cú pháp không thể gộp thành một comma-separated header thông thường**: đặc biệt `Expires` chứa dấu phẩy, dễ gây sai cookie parsing. HTTP/2/HTTP/3 cũng cần bảo toàn ngữ nghĩa các trường Set-Cookie riêng.

Nếu hai cookie cùng tồn tại và cùng phù hợp với request, client có thể gửi:

```http
Cookie: __Host-sid=opaque-random-id; locale=vi
```

**Không dựa vào thứ tự các cặp Cookie** để quyết định quyền, không giả định cookie có cùng tên không thể tồn tại ở các scope khác nhau. Server nên chọn chính xác cookie mong muốn và có chính sách chống cookie shadowing.

### 4.1. Set-Cookie không phải một “danh sách JSON”

Một response có thể có `Content-Type: application/json` và nhiều `Set-Cookie` mà body JSON chỉ trả trạng thái UI. Browser có thể xử lý Set-Cookie ngay cả khi body rỗng hoặc response là redirect. Cookie metadata nằm trong **HTTP header**, không phụ thuộc response body phải chứa thêm trường `cookies`.

### 4.2. Content-Length không tính header Set-Cookie

`Content-Length` của HTTP message mô tả số octet content ở trường hợp tương ứng, **không cộng số byte của headers**. Một server trả response `204 No Content` có thể có Set-Cookie theo quy tắc cookie mà vẫn **không có response body**. Không tự gán độ dài cookie vào Content-Length.

## 5. Cookie jar: browser lưu dữ liệu và chọn cookie để gửi

User agent duy trì một kho cookie (*cookie jar*) gồm name, value, domain/host-only, path, expiry, secure, httpOnly, sameSite và metadata khác. Khi server trả `Set-Cookie`, cookie jar kiểm tra quy tắc nhận; khi request được gửi, cookie jar kiểm tra quy tắc chọn.

```mermaid
flowchart TD
    A["Nhận response Set-Cookie"] --> B{"Cookie hợp lệ theo policy?"}
    B -->|Không| X["Không lưu hoặc chặn, có thể báo reason"]
    B -->|Có| C["Lưu/update cookie trong jar"]
    C --> D["Có request HTTP sau đó"]
    D --> E{"Host, Path, Secure, SameSite, expiry, policy phù hợp?"}
    E -->|Không| F["Không đính kèm cookie này"]
    E -->|Có| G["Gắn name=value vào Cookie request header"]
    G --> H["Server kiểm tra value và quyền truy cập"]
```

**Server không ra lệnh “chắc chắn phải gửi cookie ở mọi request”.** Server chỉ yêu cầu đặt cookie với attributes; user agent và policy có thể bỏ qua hoặc từ chối, người dùng có thể xóa cookie, và không phải HTTP client nào cũng tự có cookie jar.

### 5.1. Cookie được thay thế bởi thông tin nhận dạng phù hợp

Nếu response đặt lại cookie với cùng các thành phần định danh cookie theo quy tắc (thường name/domain/path và partition key nếu có), cookie jar có thể cập nhật cookie cũ. Nhưng một cookie **cùng name khác Path hoặc Domain** có thể là cookie khác và cùng tồn tại. Vì vậy **xóa cookie sai Path/Domain có thể để lại cookie cũ**.

### 5.2. Không phải tất cả cookie đều vĩnh viễn

Một cookie không có `Max-Age`/`Expires` thường là session cookie theo user agent; cookie có expiry được gọi là persistent cookie. Browser có thể khôi phục session sau restart, user có thể xóa cookies sớm và privacy policy có thể rút ngắn lifetime. **Max-Age dài không bảo đảm browser sẽ lưu cho tới đúng ngày cuối**.

## 6. Cookie name và value: dữ liệu nhỏ, không phải nơi cất tùy ý mọi thứ

Một cookie-pair có dạng `name=value`. Cookie name/value tuân theo quy tắc cú pháp và cách xử lý của browser; nhiều ký tự điều khiển, ký tự phân tách như dấu `;` hoặc dấu xuống dòng **không thể nhét tùy ý vào giá trị thô**.

Ví dụ tương đối dễ tương thích:

```http
Set-Cookie: locale=vi; Path=/; SameSite=Lax
Set-Cookie: cartRef=C-17; Path=/; Secure; SameSite=Lax
```

Nếu cần giá trị phức tạp, nên dùng một encoding phù hợp và **giải mã/validate ở server**. Trong thực tế có thể dùng percent-encoding hoặc base64url theo hợp đồng, nhưng **browser không tự percent-decode cookie value chỉ vì nó trông như URL encoding**.

Không nên lưu:

- Password, khóa bí mật, access token dài hạn không kiểm soát.
- Toàn bộ giỏ hàng/đơn hàng lớn hoặc các object cần transaction.
- Role/permission dạng plaintext rồi tin người dùng không sửa.
- Dữ liệu nhạy cảm có thể bị đọc bởi client, logs hoặc extension.

Cookie có **giới hạn kích thước/số lượng tùy user agent** (thường chỉ vài KiB mỗi cookie) và có thể được gửi qua nhiều request, gây overhead. Để giữ state nghiệp vụ bền vững, thường nên lưu server-side và để cookie mang một định danh opaque nhỏ.

### 6.1. Cookie value luôn là dữ liệu client có thể thay đổi

Nếu server nhận:

```http
Cookie: role=admin
```

thì **không thể kết luận caller là admin**. Client có thể tự tạo hoặc chỉnh header trong nhiều công cụ. Dùng server-side session đã xác minh hoặc token được kiểm chứng chữ ký, expiry và các điều kiện khác; **luôn kiểm tra authorization với resource cụ thể**.

### 6.2. Signed không đồng nghĩa encrypted

Một token có chữ ký (ví dụ JWT) có thể chứng minh tính toàn vẹn khi server xác minh đúng, nhưng payload **không tự được mã hóa**. Người giữ token vẫn có thể đọc nội dung nếu định dạng công khai và không mã hóa riêng. Không đặt dữ liệu cá nhân không cần thiết vào cookie chỉ vì “đã ký”.

## 7. Domain: cookie thuộc host nào?

Khi server `https://app.example.com` gửi:

```http
Set-Cookie: sid=opaque-a; Path=/; Secure; HttpOnly
```

không có `Domain`, cookie thường **host-only**: gắn với đúng host đã phát cookie, không tự gửi tới `api.example.com`.

Nếu server chủ ý đặt:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; SameSite=Lax
```

cookie có thể áp dụng cho `example.com` và các subdomain thích hợp. Browser chỉ chấp nhận Domain phù hợp với host phản hồi và các quy tắc bảo vệ public suffix; `app.example.com` không thể đặt cookie cho một domain không liên quan như `unrelated.net`.

| Response từ | Attribute | Request có thể nhận cookie (nếu các điều kiện khác thỏa) |
|---|---|---|
| `app.example.com` | Không có Domain | `app.example.com` |
| `app.example.com` | `Domain=example.com` | `example.com` và các subdomain phù hợp |
| `app.example.com` | `Domain=unrelated.net` | Không hợp lệ, bị từ chối |
| `api.example.com` | Không có Domain | `api.example.com` |
| `app.example.com` | `Domain=com` | Không được chấp nhận như public suffix |

### 7.1. Tại sao không mở Domain quá rộng?

Các subdomain có thể do các đội khác nhau vận hành hoặc có độ tin cậy khác nhau. Domain-scoped cookies làm tăng rủi ro **cookie injection/shadowing** từ một subdomain yếu. Với SID, thường ưu tiên **host-only** khi kiến trúc cho phép, kết hợp `Secure`, `HttpOnly` và prefix phù hợp.

### 7.2. Cookie không phân biệt port như origin

Cookie scope chủ yếu dựa trên host/domain/path, scheme-related rules và các attributes khác; **port không phải một thành phần phân biệt cookie giống cách origin phân biệt port**. Vì vậy không dùng hai port trên cùng host làm ranh giới bảo mật tuyệt đối cho cookies.

## 8. Path: quyết định request path nào đủ điều kiện

`Path` hạn chế request path mà cookie có thể đi kèm. Ví dụ:

```http
Set-Cookie: draft=abc; Path=/checkout; Secure; SameSite=Lax
```

Cookie có thể phù hợp với `/checkout` và `/checkout/step-2` theo path-match rules, nhưng thường không phù hợp `/profile` hoặc `/checkout-other`.

**Path không phải cơ chế bảo mật/phân quyền**. Một ứng dụng độc hại ở path khác trên cùng host có thể tận dụng nhiều đặc điểm chung của origin; server vẫn phải kiểm tra quyền.

### 8.1. Path mặc định khi không nêu Path

Nếu response ở `/account/settings` không có `Path`, user agent xác định default-path theo quy tắc cookie, thường là `/account` trong ví dụ. Không mặc định mọi cookie đều có Path `/` nếu server bỏ attribute này.

Nếu muốn session cookie áp dụng toàn bộ ứng dụng, nên chủ đích dùng `Path=/` hoặc prefix `__Host-` phù hợp.

### 8.2. Hai cookie cùng tên nhưng Path khác nhau

```http
Set-Cookie: theme=dark; Path=/; Secure
Set-Cookie: theme=light; Path=/settings; Secure
```

Khi GET `/settings`, browser có thể gửi **cả hai cặp cùng tên**. Server **không được dựa vào thứ tự xuất hiện** để quyết định user context hoặc quyền. Với session cookie, tránh trùng tên giữa các Path hoặc Domain gây mơ hồ.

## 9. Expires, Max-Age và xóa cookie

Có hai cách chỉ định lifetime:

```http
Set-Cookie: locale=vi; Path=/; Max-Age=3600
Set-Cookie: theme=dark; Path=/; Expires=Sun, 29 Nov 2026 12:00:00 GMT
```

- **`Max-Age=N`**: yêu cầu thời hạn tồn tại khoảng N giây; nếu đồng thời có Expires hợp lệ, Max-Age có ưu tiên trong các user agent tuân thủ quy tắc.
- **`Expires`**: thời điểm hết hạn tuyệt đối theo cú pháp thời gian phù hợp.
- **Không có cả hai**: session cookie theo chính sách user agent.
- **`Max-Age=0` hoặc số âm**: yêu cầu xóa/hết hạn cookie tương ứng.

### 9.1. Đặt và xóa phải cùng định danh cookie

Giả sử cookie được đặt:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Để yêu cầu xóa:

```http
Set-Cookie: __Host-sid=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

Phải dùng **đúng tên và scope** (đặc biệt Path/Domain) để xóa đúng cookie. Với `__Host-`, vẫn giữ `Secure`, `Path=/`, không dùng Domain; nếu không, user agent hỗ trợ prefix có thể từ chối Set-Cookie xóa.

**Xóa cookie khỏi browser chưa phải logout an toàn hoàn chỉnh**: nếu server còn chấp nhận SID cũ đã bị lộ, attacker vẫn có thể sử dụng. Cần invalidate session/token phía server hoặc cơ chế revocation phù hợp.

### 9.2. Expires có phải một cam kết tồn tại tới thời điểm chính xác?

Không. Browser có thể giới hạn lifetime, xóa theo privacy policy/user settings, hết dung lượng hoặc thực hiện session restore. Nhiều user agent còn có cơ chế điều chỉnh theo chênh lệch đồng hồ. **Không thiết kế security timeout chỉ dựa vào cookie expiration**: session store/token cũng cần expiry ở server.

## 10. Secure và HttpOnly: hai thuộc tính bảo vệ khác nhau

Một session cookie thường được đặt như:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

### 10.1. Secure

`Secure` hạn chế cookie chỉ được gửi qua kết nối bảo mật theo quy tắc user agent, thường là **HTTPS**. Điều này giúp ngăn gửi SID qua HTTP không mã hóa. Tuy nhiên:

- Secure **không tự mã hóa giá trị cookie khi lưu trên ổ đĩa**.
- Secure **không thay HTTPS/TLS** bảo vệ toàn bộ request/response.
- Browser có thể có ngoại lệ môi trường như localhost theo triển khai; không dựa vào ngoại lệ ấy cho production.
- Một số chính sách về tạo/ghi đè secure cookie qua context không bảo mật rất quan trọng, vì vậy phải cấu hình app trên HTTPS đúng từ đầu.

### 10.2. HttpOnly

`HttpOnly` hạn chế JavaScript đọc/sửa cookie qua `document.cookie`. **Cookie HttpOnly vẫn có thể được browser gửi trong HTTP requests phù hợp**, kể cả request phát từ JavaScript fetch khi các điều kiện cookie/credentials thỏa.

Nhưng `HttpOnly` **không tự ngăn XSS thực hiện các request được cấp quyền**. Script độc hại chạy trong origin có thể gửi hành động tới server, nên phải ngăn XSS và kiểm tra authorization/CSRF riêng.

### 10.3. Tại sao dùng cả hai cho session?

| Rủi ro | Secure giúp gì? | HttpOnly giúp gì? |
|---|---|---|
| SID bị gửi qua HTTP thông thường | Hạn chế gửi qua kênh không bảo mật | Không trực tiếp |
| JavaScript đọc SID từ document.cookie | Không trực tiếp | Hạn chế |
| Server có lỗ hổng authorization | Không thay thế | Không thay thế |
| XSS thực hiện thao tác có quyền | Không giải quyết | Không ngăn toàn bộ |
| CSRF trên endpoint ghi | Không trực tiếp | Không giải quyết |
| SID bị lộ từ log/database | Không trực tiếp | Không trực tiếp |

Kết luận: cookie attributes là **biện pháp giảm rủi ro từng phần**, không phải phép thay thế thiết kế session/bảo mật.

## 11. SameSite: khi nào cookie được gửi trong ngữ cảnh khác site?

`SameSite` áp dụng giới hạn theo **site context**. Site không hoàn toàn giống origin:

- **Origin** thông thường là scheme + host + port.
- **Site** trong browser hiện đại thường xét scheme và registrable domain, với các trường hợp đặc biệt.
- `https://app.example.com` và `https://api.example.com` **khác origin**, nhưng có thể **same-site**.
- `https://app.example.com` và `http://app.example.com` không mặc định same-site trong mô hình schemeful site.

| Giá trị | Ý nghĩa thực hành | Điều phải thận trọng |
|---|---|---|
| **`Strict`** | Chỉ gửi trong same-site contexts theo chính sách UA | Link từ trang ngoài vào ứng dụng có thể không kèm cookie |
| **`Lax`** | Cho phép same-site và một số cross-site top-level navigations dùng safe methods | Không làm GET có side effect trở thành an toàn |
| **`None; Secure`** | Cho phép xem xét gửi cookie trong cross-site contexts | Browser có thể chặn third-party cookies theo privacy policy |
| Không có SameSite | Browser áp dụng default policy của nó, nhiều browser dùng dạng Lax | Không nên dựa vào behavior mặc định cho ứng dụng nhạy cảm |

### 11.1. GET có side effect vẫn nguy hiểm với SameSite=Lax

Người dùng bấm một link từ website khác tới `https://app.example.com/account/delete` bằng GET. Trong một số trường hợp, browser có thể gửi Lax cookie do đây là **top-level navigation dùng safe method**. Nếu GET tự xóa tài khoản, lỗi nằm ở việc server đã đặt **hành động ghi sau GET**, không phải do browser gửi sai cookie.

**GET/HEAD phải được giữ safe về ý định nghiệp vụ**. Thao tác tạo/sửa/xóa cần method unsafe phù hợp, kiểm tra quyền, CSRF và các điều kiện an toàn khác.

### 11.2. Third-party cookies và privacy policy

`SameSite=None; Secure` chỉ giúp cookie có thể được xem xét trong ngữ cảnh cross-site. Browser, chế độ riêng tư, user settings, tracking prevention và cơ chế partitioning vẫn có thể chặn hoặc giới hạn cookie.

Không đưa ra một bảo đảm rằng một cookie third-party luôn được lưu/gửi trên mọi browser. Khi thiết kế cross-site login hay iframe, cần kiểm thử browser policy và lựa chọn kiến trúc xác thực phù hợp.

## 12. Prefix __Secure- và __Host-: thêm ràng buộc khi đặt cookie

Các browser hỗ trợ cookie prefixes có thể áp đặt các ràng buộc dựa trên **chữ đầu tên cookie**.

```http
Set-Cookie: __Secure-auth=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
Set-Cookie: __Host-sid=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
```

- **`__Secure-`**: yêu cầu cookie có `Secure` và được đặt từ ngữ cảnh bảo mật theo quy tắc.
- **`__Host-`**: ngoài `Secure` và secure origin, yêu cầu **`Path=/` và không có `Domain`**, giúp ràng buộc cookie với host đặt nó.

Ví dụ không hợp lệ đối với prefix `__Host-`:

```http
Set-Cookie: __Host-sid=abc; Domain=example.com; Path=/; Secure
```

User agent có hỗ trợ prefix sẽ từ chối cookie này vì `__Host-` không cho phép `Domain`.

Prefix không thay thế:

- SID được tạo ngẫu nhiên an toàn.
- Thu hồi/rotate session khi login/logout.
- CSRF token hoặc các kiểm soát phù hợp.
- Authorization ở server.
- Kiểm tra tài nguyên trong cookie không do client giả mạo.

**Cookie prefix cũng không biến giá trị cookie thành mã hóa hoặc chữ ký mật mã.**

### 12.1. Partitioned cookie: một thuộc tính có điều kiện hỗ trợ

Một số browser hỗ trợ partitioned cookies (thường gọi là CHIPS):

```http
Set-Cookie: widgetSession=opaque-id; Secure; SameSite=None; Path=/; Partitioned
```

Ý tưởng là browser phân vùng cookie theo ngữ cảnh top-level site cùng các điều kiện scope khác, giúp hạn chế chia sẻ trạng thái theo dõi giữa những website nhúng cùng một bên thứ ba. **Không coi thuộc tính Partitioned là được mọi browser/HTTP client hỗ trợ ngang nhau**; nó không bỏ qua CORS, quyền, expiry hay yêu cầu `Secure`.

Đối với bài học về hai header, điểm cần nhớ là **`Partitioned` là một Set-Cookie attribute**, không được gửi lại dưới dạng `Cookie: Partitioned`.

## 13. Một phiên đăng nhập mẫu: từ POST response đến GET request

### 13.1. POST credentials

```http
POST /login HTTP/1.1
Host: app.example.com
Content-Type: application/json
Accept: application/json
Content-Length: 54

{"email":"student@example.com","password":"demo-only"}
```

`Content-Length` là độ dài request **body** tính bằng byte, không tính request headers. Ví dụ body ASCII nên bằng số ký tự ASCII; với Unicode cần đo UTF-8 bytes, không đo số code points.

### 13.2. Response có Set-Cookie và redirect

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

Đây là mẫu **POST/Redirect/GET** hữu ích cho browser:

- `303 See Other` hướng user agent thực hiện GET ở resource kết quả.
- `Location` chỉ URI `/account`.
- `Set-Cookie` đề nghị lưu session ID ở browser.
- `no-store` phù hợp cho response chứa thông tin xác thực nhạy cảm.
- Không cần nhét SID vào query string hoặc response body để browser gửi lại cookie.

### 13.3. GET tiếp theo có Cookie

```http
GET /account HTTP/1.1
Host: app.example.com
Accept: application/json
Cookie: __Host-sid=opaque-session-id

```

Server xác thực SID, tra user ID, kiểm tra permission và trả representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Content-Length: 36

{"displayName":"Linh","locale":"vi"}
```

**Cookie có thể tồn tại nhưng server vẫn trả `401`** nếu SID sai, hết hạn hoặc đã revoke; server có thể trả `403` khi identity đã xác thực nhưng thiếu quyền. Việc Set-Cookie ở response trước **không tự bảo đảm** mọi GET về sau đều thành công.

### 13.4. Chọn status đúng thay vì gán cookie với login thành công

| Response | Cookie có thể được xử lý? | Kết luận nghiệp vụ |
|---|---|---|
| `200 OK` + `Set-Cookie` | Có, nếu user agent chấp nhận | Request thành công theo contract, không tự định nghĩa loại cookie |
| `303 See Other` + `Set-Cookie` | Có, kể cả khi follow redirect | Chuyển đến URI mới bằng request khác |
| `204 No Content` + `Set-Cookie` | Có; response không có body | Không tự nói session đã xác thực |
| `401 Unauthorized` + `Set-Cookie` | Về cơ chế có thể có cookie, tùy policy | Authentication chưa đạt với request hiện tại |
| `500` + `Set-Cookie` | Không phải mặc nhiên login thành công | Client phải đánh giá lỗi và chính sách |


## 14. JavaScript và trình duyệt: Set-Cookie không giống một header response thông thường

Trong browser, một ứng dụng có thể đọc hoặc đặt một số cookie không phải HttpOnly qua `document.cookie`:

```javascript
// Chỉ là preference; KHÔNG đặt session ID bí mật bằng JS.
document.cookie = "theme=dark; Path=/; Max-Age=2592000; SameSite=Lax";

// Chuỗi chỉ chứa những cookie không HttpOnly mà document được phép đọc.
console.log(document.cookie);
```

Có một số giới hạn quan trọng:

1. `document.cookie` không cho JavaScript đọc cookie **HttpOnly**.
2. Khi đặt `document.cookie`, script chỉ đặt/cập nhật **một cookie-pair** và attributes; không phải thay thế toàn bộ cookie jar bằng một chuỗi nhiều cookie-pair.
3. JavaScript thông thường không thể tự tạo một cookie với attribute `HttpOnly` qua document.cookie.
4. Trình duyệt kiểm soát `Cookie` request header; `fetch` từ web page **không được tự đặt header `Cookie` tùy ý** như một header HTTP thông thường.
5. Browser bảo vệ `Set-Cookie` như một **forbidden response-header name** đối với frontend JavaScript. Vì vậy `response.headers.get("Set-Cookie")` thường trả `null` dù browser có thể đã xử lý cookie từ response.
6. Không dùng `Access-Control-Expose-Headers: Set-Cookie` để cố làm frontend script đọc SID; header đó vẫn bị lọc khỏi các API web chuẩn.

Ví dụ:

```javascript
const response = await fetch("/account", {
  credentials: "same-origin"
});
console.log(response.status);
console.log(response.headers.get("Set-Cookie")); // null trong browser Fetch
```

Khi cần debug Set-Cookie, dùng **Network** và vùng **Cookies/Storage/Application** của browser devtools, chú ý cảnh báo cookie bị block. **Không sao chép SID thật vào console/log/chat**.

### 14.1. JavaScript không thấy Set-Cookie có nghĩa cookie không được lưu?

Không. Browser có thể chấp nhận `Set-Cookie` và lưu nó mà không cung cấp giá trị header cho frontend JavaScript. Phải kiểm tra cookie storage, cảnh báo blocked reason và request tiếp theo có gửi `Cookie` hay không.

Ngược lại, **thấy Set-Cookie trong Network panel chưa chắc cookie đã được lưu**: Domain không hợp lệ, Secure trên ngữ cảnh không phù hợp, SameSite=None thiếu Secure, privacy policy hoặc cookie prefix sai có thể khiến user agent bỏ qua.

## 15. Cross-origin fetch: credentials, CORS và SameSite phải cùng phù hợp

Giả sử frontend ở `https://app.example.com` muốn gọi API ở `https://api.example.com`. Hai URL **khác origin** vì hostname khác, dù có thể **same-site**.

Khi dùng JavaScript fetch cross-origin:

```javascript
const response = await fetch("https://api.example.com/account", {
  method: "GET",
  credentials: "include",
  headers: { Accept: "application/json" }
});

if (!response.ok) {
  throw new Error("Request failed: " + response.status);
}
const account = await response.json();
```

`credentials: "include"` yêu cầu browser cho phép sử dụng credentials trong fetch theo chính sách. Nhưng **nó không vô hiệu hóa cookie scope, SameSite, Secure, expiry hay third-party cookie restrictions**.

Nếu server muốn frontend origin khác đọc **credentialed response**, CORS cần cho phép một origin cụ thể và credentials:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42"}
```

**Không dùng `Access-Control-Allow-Origin: *` để cho phép đọc credentialed response theo CORS thông thường.** CORS còn cần xử lý preflight với các method/header không thuộc simple request, nhưng preflight thành công **không cấp quyền nghiệp vụ** cho POST/PATCH thật.

### 15.1. Same-origin và cross-origin khác nhau ở credentials mode

| Cách gọi browser | Behavior khái quát |
|---|---|
| `fetch("/account")` | Mặc định `credentials: "same-origin"`; gửi cookie phù hợp tới same-origin |
| `fetch("https://api.example.com/account")` | Khác origin; mặc định không gửi credentials theo mô hình fetch thông thường |
| `fetch(..., {credentials:"include"})` | Yêu cầu dùng credentials cho cả cross-origin, vẫn chịu cookie/CORS/privacy rules |
| `fetch(..., {credentials:"omit"})` | Không gửi credentials và không sử dụng response credentials theo mode |

**Một fetch báo lỗi CORS không chứng minh request POST ở origin chưa được xử lý.** Request thực có thể đã chạy và commit nhưng JS bị chặn đọc response. Với lệnh thanh toán/tạo đơn, phải đối soát trước retry.

### 15.2. Preflight không phải HTTP cache của response OPTIONS

Browser có thể gửi `OPTIONS` preflight trước PATCH/POST với custom headers. `Access-Control-Max-Age` liên quan **CORS preflight cache riêng**, không biến mọi `OPTIONS` response thành cacheable HTTP response. Không coi một preflight `204` là bằng chứng đã tạo session hoặc hoàn tất nghiệp vụ.

## 16. Cookie xác thực user như thế nào? Phân biệt cookie, SID và session store

Một thiết kế session phổ biến có:

```text
Browser cookie jar:
  __Host-sid = "a-random-opaque-id"

Server session store:
  "a-random-opaque-id" → {
    userId: "u42",
    authenticatedAt: ...,
    expiresAt: ...,
    revoked: false
  }

Business database:
  user u42, cart C-17, order O-99, workflow W-101
```

**Cookie chứa định danh phiên**, còn session state có thể ở Redis, database hoặc một cơ chế xác minh token. Một request có `Cookie: __Host-sid=...` không tự cấp quyền; server cần:

1. Tra/tái xác minh SID hoặc token; không tin một chuỗi do client tự khai.
2. Kiểm tra expiry, revocation và chính sách bảo mật.
3. Lấy identity đáng tin từ session/token đã xác minh.
4. Kiểm tra quyền trên resource cụ thể và tenant tương ứng.
5. Xử lý trạng thái nghiệp vụ bằng resource ID, precondition và transaction thích hợp.

### 16.1. Session cookie không phải user ID

Không nên lưu `Cookie: userId=u42` rồi coi bất kỳ ai gửi nó là u42. Client có thể sửa thành `u43`. Với opaque SID đúng cách, giá trị khó đoán và chỉ có ý nghĩa sau khi server tra session hợp lệ.

### 16.2. Cookie không đồng nhất với JWT hoặc Bearer token

| Khái niệm | Dữ liệu nằm đâu? | Được xác minh thế nào? |
|---|---|---|
| **Cookie** | Trình duyệt/client; gửi bằng Cookie header | Chỉ là cơ chế truyền, chưa có xác thực |
| **Opaque SID** | Cookie hoặc phương tiện phù hợp khác | Server tra session store |
| **JWT/signed token** | Có thể ở cookie hoặc Authorization header | Kiểm tra chữ ký và các claims phù hợp |
| **Bearer token** | Thường qua `Authorization: Bearer ...` | Ai sở hữu token hợp lệ có thể dùng theo policy |
| **Business resource ID** | URI/body/database | Chọn resource; vẫn cần authorization |

Đừng nhầm “cookie có JWT” với “cookie được mã hóa”; chữ ký JWT không tự che payload. Khi dùng token dài hạn, phải xem revocation, rotation và exposure risk.

### 16.3. Load balancer và session store chung

Nếu session chỉ lưu trong memory app instance A, request tiếp theo chuyển sang instance B có thể nhận `401`. Các giải pháp gồm shared store, session affinity với đánh đổi riêng, hoặc token có thể xác minh độc lập với chính sách thu hồi rõ ràng. **HTTP không yêu cầu request tiếp theo quay lại cùng instance**.

## 17. CSRF, XSS, session fixation và cookie shadowing

Cookie giúp liên kết request, nhưng có thể trở thành mục tiêu tấn công. Bốn nhóm lỗi cần phân biệt:

### 17.1. CSRF: browser gửi cookie khi user không chủ ý thực hiện giao dịch

Cookie là *ambient credential*: trình duyệt có thể gửi nó trong request phù hợp. Website độc hại có thể cố kích hoạt request mà không cần đọc response. Chống CSRF bằng:

- Giữ **GET/HEAD/OPTIONS/TRACE** safe: không xóa tài khoản hoặc thực hiện thanh toán bằng GET.
- Dùng CSRF token hoặc cơ chế phòng vệ thích hợp cho unsafe requests dựa vào cookie.
- Kiểm tra Origin/Referer thích hợp, SameSite hợp lý và authorization trên resource.
- Không coi CORS là bảo vệ CSRF đầy đủ: browser có thể tạo navigation/form request không được CORS dùng như một cơ chế chặn chung.

### 17.2. XSS và HttpOnly

`HttpOnly` giảm nguy cơ JS đọc SID qua document.cookie, nhưng một script XSS trên origin hợp lệ có thể thực hiện request cùng origin và gây tác động nghiệp vụ. Phải có output encoding, kiểm soát DOM/templating, CSP phù hợp và kiểm thử XSS.

### 17.3. Session fixation

Nếu user login bằng một SID mà attacker đã biết trước đó và server giữ nguyên SID sau login, attacker có thể cố chiếm phiên. Hướng giảm rủi ro là **rotate/regenerate session ID khi chuyển từ anonymous sang authenticated hoặc nâng quyền**, dùng cookie scope thích hợp và không tin SID do user tự đặt.

### 17.4. Cookie injection/shadowing

Nếu nhiều cookie cùng tên nhưng khác Domain/Path được gửi đến server, việc chọn “cặp đầu tiên là session” có thể dẫn đến nhầm giá trị. Tránh trùng tên session ở các scope, dùng cookie prefix/host-only khi có thể, xác minh SID và không phụ thuộc thứ tự cookie trong request.

**Cookie prefix không thay thế xác minh phiên hoặc quyền, cũng không làm subdomain không đáng tin thành đáng tin.**

## 18. Cache và cookie: response cá nhân có thể bị phục vụ nhầm

Một ứng dụng có thể nhận:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-session-id

```

Nếu shared CDN cache một response cá nhân ở khóa chỉ gồm URL rồi trả cho user khác, dữ liệu bị rò rỉ. Vì vậy response cá nhân thường cần chỉ dẫn phù hợp:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","plan":"standard"}
```

- **`private`** giới hạn response trong cache riêng, không cho shared cache lưu theo quy tắc.
- **`no-store`** yêu cầu cache không lưu request/response liên quan theo HTTP.
- **`Vary`** giúp phân biệt representation theo request headers, nhưng `Vary: Cookie` một mình không thay authorization hoặc bảo vệ mọi lỗi cấu hình CDN.
- **`ETag` và `304 Not Modified`** có thể hỗ trợ validation, nhưng chỉ đúng cho một representation mà client/cache được phép dùng.

### 18.1. Set-Cookie không tự cấm mọi caching

Một response có `Set-Cookie` **không tự bị RFC HTTP cache cấm lưu tuyệt đối chỉ vì có header đó**. Server cần đặt Cache-Control phù hợp cho login, logout và tài khoản cá nhân, cùng cấu hình reverse proxy/CDN. Đừng hy vọng “Set-Cookie xuất hiện” sẽ tự chữa toàn bộ sai cấu hình cache.

### 18.2. Request Cookie không tự cấm mọi caching

Một request có `Cookie` cũng không mặc nhiên khiến mọi HTTP cache luôn bỏ qua. Cần xem method, status, `Cache-Control`, `Vary`, `Authorization` và chính sách của cache. Với dữ liệu công khai có cookie preference, thiết kế biến thể/URI rõ ràng; với dữ liệu cá nhân, ưu tiên policy không chia sẻ.

### 18.3. Cookie và response body là hai phạm vi khác nhau

`Set-Cookie` có thể đặt cookie trong một response redirect không có body. Ngược lại, response JSON có thể hoàn toàn không đặt cookie. **Không dùng sự tồn tại `Set-Cookie` để suy body có nội dung hay status phải là `200`.**

## 19. Redirect và Cookie: Set-Cookie trên 3xx, Cookie ở request tiếp theo

Một response POST login:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

Browser có thể chấp nhận cookie từ **response 303**, rồi gửi:

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

Điều này không có nghĩa redirect “mang theo chuỗi cookie” sang mọi URL. Ở request mới, user agent **lại áp dụng quy tắc chọn cookie** theo URI đích, scheme, scope, SameSite và privacy policy.

| Redirect | Lưu ý method | Lưu ý cookie |
|---|---|---|
| `301 Moved Permanently` | Có quy tắc lịch sử với POST | Cookie được chọn lại cho URI mới |
| `302 Found` | Một số client đổi POST thành GET theo lịch sử | Không tự gửi cookie tới host ngoài scope |
| `303 See Other` | Thường dùng GET để xem kết quả POST | Set-Cookie trong 303 vẫn có thể được xử lý |
| `307 Temporary Redirect` | Không đổi method khi follow | Kiểm tra URI mới trước khi gửi lại body/credentials |
| `308 Permanent Redirect` | Không đổi method khi follow | Tương tự 307, nhưng chuyển lâu dài |

**Không đưa SID vào `Location: /dashboard?sid=...`.** URL có thể bị lưu trong logs, history và shared links; đó không phải cách truyền session credential an toàn.

## 20. Cookie, Accept-Language và content negotiation

Cookie có thể lưu preference `locale=vi`, trong khi request cũng có thể mang `Accept-Language`:

```http
GET /help HTTP/1.1
Host: docs.example.com
Accept: text/html
Accept-Language: vi, en;q=0.8
Cookie: locale=vi

```

Server có thể ưu tiên locale cookie, profile hoặc Accept-Language theo hợp đồng ứng dụng; chuẩn không tự buộc cookie luôn có ưu tiên hơn header.

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Hướng dẫn</body></html>
```

**`Vary`** giúp cache nhận biết các request headers ảnh hưởng representation. Với trang công khai đa ngôn ngữ, dùng URL như `/vi/help` đôi khi dễ cache hơn việc vary theo toàn bộ Cookie header. Với trang cá nhân, cần private/shared policy và authorization.

Không nhầm:

- Request **`Content-Type`**: media type của request body, nếu có.
- Request **`Accept`**: media type response client muốn nhận.
- Response **`Content-Type`**: media type của response body.
- Request **`Cookie`**: trạng thái client gửi, không xác định body là JSON hay HTML.
- Response **`Set-Cookie`**: yêu cầu client lưu state, không tự quyết định negotiation.

## 21. HTTP/1.1, HTTP/2 và HTTP/3: cùng ngữ nghĩa cookie, cách truyền khác nhau

Cơ chế Set-Cookie và Cookie không thay đổi chỉ vì HTTP chạy trên một phiên bản truyền tải khác:

| Phiên bản | Dạng thông điệp | Điều giữ nguyên |
|---|---|---|
| HTTP/1.1 | Request line, headers, body; kết nối có thể tái sử dụng | Set-Cookie đi response, Cookie đi request |
| HTTP/2 | Pseudo-headers và HEADERS/DATA frames trên nhiều streams TCP | Cookie semantics và cookie jar policy |
| HTTP/3 | HTTP streams trên QUIC | Cookie semantics và xác thực ứng dụng |

Ví dụ request ở dạng diễn giải pseudo-headers:

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /account
cookie = __Host-sid=opaque-id
```

HTTP/2 có quy định cho phép tách Cookie thành nhiều header fields khi truyền để tối ưu nén, với quy tắc ghép khi chuyển sang HTTP/1.1. **Không hiểu điều này như việc Set-Cookie response headers được phép tùy tiện gộp bằng dấu phẩy.**

### 21.1. Proxy và gateway phải xử lý header đúng

Các lỗi có thể gặp:

- Reverse proxy bỏ `Set-Cookie` nên browser không tạo phiên.
- Proxy/CDN cache response cá nhân và phục vụ nhầm user.
- Gateway chuyển hướng sang host không phù hợp scope cookie.
- Proxy làm sai cách ghép nhiều `Set-Cookie` hoặc sửa Domain/Path không đúng.
- Request headers quá lớn vì có quá nhiều cookie, khiến server/proxy từ chối (ví dụ `431 Request Header Fields Too Large` khi thích hợp).

### 21.2. Kết nối bền không bằng session đăng nhập

HTTP/2 hoặc HTTP/3 có thể multiplex nhiều stream trên một connection. **Không xác thực user bằng socket ID, connection ID hoặc thứ tự request.** Client có thể đổi connection trong khi cookie vẫn còn; ngược lại, một HTTP client không có cookie jar có thể gửi nhiều request trên một connection nhưng không có user session.

### 21.3. Lỗi kết nối khác HTTP status

Nếu DNS/TLS/TCP/QUIC lỗi trước khi nhận response, client không có status HTTP hợp lệ. Nếu gateway trả `502`/`504`, đó là response từ gateway; origin vẫn có thể đã thực hiện POST. Cookie có mặt không chứng minh việc xử lý nghiệp vụ đã commit hay rollback.

## 22. Thực hành cURL: đọc Set-Cookie và gửi Cookie từ cookie jar

Các host `app.example.com` chỉ minh họa cú pháp; endpoint không được bảo đảm tồn tại. **Chỉ thử trên hệ thống được cấp quyền**. Cookie jar có thể chứa SID, cần bảo vệ file và không commit lên Git.

### 22.1. Xem Set-Cookie trong response

```bash
curl -i 'https://app.example.com/login'
```

`-i` in response headers cùng body nếu có. GET /login có thể trả anonymous cookie/CSRF cookie, nhưng không phải server nào cũng đặt cookie trên GET. Kiểm tra `Set-Cookie`, `Cache-Control`, `Location` và status.

### 22.2. POST login và lưu cookie jar

```bash
# Chỉ dùng credentials giả định ở môi trường test.
curl -i \
  --cookie-jar cookies-demo.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"email":"student@example.com","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` thông thường khiến cURL gửi POST; `--cookie-jar` ghi các cookie được chấp nhận vào file sau request. Password thật trong command line có thể lộ trong **shell history hoặc process list**, vì vậy môi trường thật cần phương thức nhập secret an toàn.

### 22.3. Dùng cookie jar cho request sau

```bash
curl -i \
  --cookie cookies-demo.txt \
  'https://app.example.com/account'
```

`--cookie` khi nhận đường dẫn file giúp cURL đọc cookie jar và chọn cookie theo URL. Nếu muốn cập nhật jar sau request, có thể chỉ định cả `--cookie` và `--cookie-jar` với đường dẫn file phù hợp.

**Đừng viết `-H 'Cookie: ...'` chứa SID thật vào shell history chỉ để thử**, vì dễ lộ credential và bỏ qua các quy tắc chọn cookie.

### 22.4. Xem headers/redirect mà không lộ secret

```bash
curl -i --max-time 10 \
  --cookie cookies-demo.txt \
  'https://app.example.com/dashboard'
```

Có thể dùng `-v` để debug, nhưng verbose log có thể chứa Cookie, Set-Cookie và Authorization. **Không chia sẻ log thô khi có session thật**; che giá trị credential trước khi gửi cho người khác.

### 22.5. HEAD khác GET và cURL khác browser

```bash
curl -I \
  --cookie cookies-demo.txt \
  'https://app.example.com/account'
```

`curl -I` gửi HEAD và không nhận response body, nhưng vẫn có request headers, trong đó có thể có Cookie. `curl -i` chỉ in response headers và **không đổi GET thành HEAD**.

cURL **không áp dụng CORS như browser** và không nhất thiết mô phỏng tất cả chính sách SameSite, partitioned cookie và third-party blocking. Cookie jar cURL hoạt động không có nghĩa frontend cross-origin fetch chắc chắn thành công.

Trên Windows PowerShell 5.1, dùng `curl.exe` để tránh alias `curl`; dấu `\` nối dòng trong ví dụ là cú pháp shell Unix.

## 23. Java HttpClient (Java 11+): CookieManager quản lý cookie giữa request

Java `java.net.http.HttpClient` có thể dùng `CookieManager` để nhận `Set-Cookie` và gắn `Cookie` vào những request phù hợp. Ví dụ dùng domain và credentials giả định:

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

public class CookieHeadersExample {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        CookieManager manager =
                new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient client = HttpClient.newBuilder()
                .cookieHandler(manager)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest login = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/login"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"email\":\"student@example.com\","
                                + "\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResponse = client.send(
                login, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        int loginStatus = loginResponse.statusCode();
        System.out.println("Login status: " + loginStatus);
        // Tuyệt đối không in Set-Cookie, SID hay password ra log.

        if (loginStatus != 200 && loginStatus != 204
                && loginStatus != 303) {
            System.out.println("Đăng nhập không thành công theo hợp đồng.");
            return;
        }

        HttpRequest account = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/account"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> accountResponse = client.send(
                account, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.println("Account status: "
                + accountResponse.statusCode());

        if (accountResponse.statusCode() == 200) {
            System.out.println("Đã nhận representation tài khoản.");
        } else if (accountResponse.statusCode() == 401) {
            System.out.println("Cookie/session chưa hợp lệ hoặc hết hạn.");
        } else if (accountResponse.statusCode() == 403) {
            System.out.println("Thiếu quyền đối với resource.");
        }
    }
}
```

**Đọc ví dụ:**

1. `.cookieHandler(manager)` kết nối cookie jar của client với từng request/response.
2. Response đăng nhập có thể chứa `Set-Cookie`; cookie manager sẽ xét chính sách để lưu.
3. GET `/account` sử dụng cùng manager và có thể gửi cookie qua request `Cookie`.
4. `Redirect.NEVER` giúp tách response POST login khỏi GET tiếp theo khi học HTTP messages.
5. `401` không tự nói cookie đã thiếu từ browser; server có thể đã từ chối session value.
6. **Java CookieManager không phải trình duyệt**: không hứa tái hiện hoàn toàn SameSite, CORS, third-party blocking hoặc mọi cookie extension hiện đại.
7. Mã chỉ minh họa HTTP client, không gồm đầy đủ CSRF, token rotation, production credentials hay error-response parsing.

### 23.1. Vì sao không tự copy response Set-Cookie thành request Cookie?

Một code tự nối:

```text
Cookie: __Host-sid=abc; Path=/; Secure; HttpOnly
```

là sai vì Path/Secure/HttpOnly là **Set-Cookie attributes**, không phải cookie-pairs cần gửi. Java CookieManager và thư viện cookie jar phù hợp giúp tránh nhiều lỗi chọn sai cookie theo host/path/expiry.

## 24. Java Servlet: tạo cookie preference và quản lý session cookie

Trong một ứng dụng dùng Jakarta Servlet, server có thể tạo preference cookie:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletResponse;

public class CookieWriter {
    public static void saveLanguage(HttpServletResponse response) {
        Cookie cookie = new Cookie("locale", "vi");
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setMaxAge(2592000);
        // Với Jakarta Servlet 6.0+ có thể cấu hình SameSite:
        cookie.setAttribute("SameSite", "Lax");
        response.addCookie(cookie);
    }
}
```

**`response.addCookie(cookie)`** tạo một `Set-Cookie` response header theo container. Với framework/container cũ hơn, khả năng cấu hình SameSite có thể khác; không giả định ví dụ biên dịch nguyên vẹn trên mọi Servlet version.

Đối với **session cookie**, thường nên dùng cơ chế session management của container/framework thay vì tự chế SID và tự tạo cookie:

```java
// Phần minh họa sau khi authentication THÀNH CÔNG.
// request: HttpServletRequest; authenticatedUserId: identity đã xác minh.
HttpSession previous = request.getSession(false);
if (previous != null) {
    previous.invalidate(); // Chỉ khi đã quyết định chính sách chuyển state.
}

HttpSession current = request.getSession(true);
current.setAttribute("userId", authenticatedUserId);
current.setMaxInactiveInterval(1800);

// Cấu hình session cookie Secure/HttpOnly/SameSite/Path
// theo phiên bản servlet container/framework đang dùng.
```

Đừng đồng thời tạo một `JSESSIONID` thủ công xung đột với cơ chế container. Chuyển từ anonymous session sang authenticated có thể cần **rotate session ID** bằng API hỗ trợ (ví dụ `request.changeSessionId()` ở servlet version phù hợp) và migrate state an toàn.

### 24.1. Đọc request Cookie đúng lớp

`request.getCookies()` (Servlet API) có thể trả một mảng cookie hoặc `null`. Code ứng dụng cần xử lý không có cookie, cookie trùng tên/scope và session không hợp lệ. **Không chỉ chọn cookie tên `role` rồi tin giá trị `admin`.** Bảo mật phải dựa trên identity đã được xác thực và authorization.

## 25. Bảng lỗi thường gặp khi Set-Cookie không được gửi lại thành Cookie

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra/cách sửa |
|---|---|---|
| Response có Set-Cookie nhưng request sau không có Cookie | Domain/Path, Secure, SameSite, expiry hoặc browser policy | DevTools cookie blocked reason và URL đích |
| Cookie của `app.example.com` không gửi sang `api.example.com` | Host-only cookie | Xem kiến trúc host; không mở Domain nếu không cần |
| Cookie Secure không gửi từ HTTP | Secure policy | Dùng HTTPS, không tắt Secure trên production |
| `SameSite=None` bị browser từ chối | Thiếu Secure hoặc third-party policy | Thêm Secure và kiểm thử cookie policy |
| `__Host-sid` không được lưu | Có Domain, thiếu Path=/ hoặc Secure | Sửa đúng prefix constraints |
| Server gửi hai Set-Cookie trong một comma header | Header folding sai | Gửi mỗi cookie bằng một Set-Cookie field |
| Header Cookie chứa `Path=/`, `HttpOnly` | Copy nguyên Set-Cookie sang request | Chỉ gửi name/value phù hợp |
| JS không đọc được `Set-Cookie` qua fetch | Forbidden response header | Dùng DevTools; không cố expose SID |
| JS không thấy session cookie ở document.cookie | HttpOnly hoạt động | Giữ HttpOnly; xác minh request Cookie trong Network |
| Cookie còn nhưng API trả `401` | Session expiry/revoke hoặc SID sai | Kiểm tra server session store/token validation |
| API trả `403` dù có cookie | Caller không đủ quyền | Kiểm tra authorization của resource |
| Cookie bị xóa không hết | Name/Path/Domain/partition scope không khớp | Xóa cùng scope và prefix constraints |
| Login thành công nhưng chuyển sang host khác mất cookie | Redirect tới host ngoài scope | Kiểm tra URI, Domain, host-only, Secure |
| Hai cookie cùng tên làm session nhầm | Scope chồng lấn và parser chọn sai | Dùng tên/scope duy nhất; xác minh SID |
| Cookie bị bỏ vì quá lớn | Vượt giới hạn UA/proxy | Giảm payload, lưu state server-side |
| Proxy trả `431` | Request Cookie header quá lớn | Giảm số lượng/kích thước cookie |
| CDN trả dữ liệu tài khoản của người khác | Shared cache sai policy/key | `private`/`no-store`, authorization/CDN config |
| POST timeout rồi retry tạo hai giao dịch | Cookie không phải idempotency key | Đối soát operation, dùng chống trùng theo contract |
| CORS preflight thành công, POST thật bị `401` | Preflight không phải authentication | Kiểm tra actual request, credentials và quyền |
| Browser cross-origin không gửi cookie, cURL lại gửi được | CORS/SameSite/privacy khác cURL | Kiểm tra môi trường browser thật |
| Session lúc có lúc không sau load balancing | Store cục bộ từng instance | Dùng shared store hoặc giải pháp phân phối session |

### Checklist debug theo chiều truyền

1. **Xác định response đặt cookie**: URL, status, những Set-Cookie fields thực sự được gửi.
2. **Kiểm tra cú pháp**: name/value, mỗi cookie một header, Domain/Path/Expires/Max-Age hợp lệ.
3. **Đọc cảnh báo từ user agent**: cookie có được chấp nhận vào jar không, bị block vì sao?
4. **Kiểm tra request kế tiếp**: URL host/path/scheme, có Cookie header không?
5. **Nếu cross-origin**: fetch credentials, CORS, same-site vs same-origin và third-party policy.
6. **Nếu có redirect**: Cookie được chọn lại cho URI mới chưa? Có chuyển host không?
7. **Nếu có Cookie nhưng `401`**: session store/token signature, expiry, revocation, auth middleware.
8. **Nếu `403`**: quyền resource/tenant, không chỉ “đã login”.
9. **Nếu có dữ liệu cũ/lộ dữ liệu**: cache policy, cache key, Vary/Authorization và CDN.
10. **Nếu thao tác ghi bị trùng**: operation ID/idempotency key, không dùng SID như chống trùng.
11. **Nếu lỗi transport**: phân biệt không có HTTP status với `502`/`504` từ gateway.
12. **Không log SID thật**: chỉ log request ID, session hash/opaque correlation an toàn theo chính sách.

## 26. Bài tập tự kiểm tra

**Câu 1.** `Set-Cookie` nằm ở request hay response?

*Đáp án:* Response. Server dùng nó để yêu cầu user agent lưu, cập nhật hoặc xóa cookie.

**Câu 2.** `Cookie` nằm ở request hay response?

*Đáp án:* Request. User agent gửi lại các cặp name/value phù hợp với URL và chính sách.

**Câu 3.** Server trả `Set-Cookie: sid=abc; Path=/; Secure; HttpOnly`. Request sau có gửi `Path=/; Secure; HttpOnly` không?

*Đáp án:* Không. Request Cookie thường chứa cặp `sid=abc`, còn attributes được user agent dùng để quyết định lưu/gửi.

**Câu 4.** Hai cookie cần dùng một header `Set-Cookie: a=1, b=2` cho gọn không?

*Đáp án:* Không. Gửi hai Set-Cookie fields riêng; không gộp như header danh sách phân tách bằng dấu phẩy.

**Câu 5.** Browser nhận Set-Cookie có nghĩa cookie chắc chắn lưu được không?

*Đáp án:* Không. Cookie có thể bị từ chối vì Domain/Path/expiry/Secure/SameSite/prefix/privacy policy.

**Câu 6.** Cookie không có Domain được đặt bởi `app.example.com` có tự gửi tới `api.example.com` không?

*Đáp án:* Không theo host-only scope thông thường.

**Câu 7.** `Path=/admin` có bảo đảm chỉ admin được dùng cookie không?

*Đáp án:* Không. Path là điều kiện gửi cookie, không phải cơ chế authentication/authorization.

**Câu 8.** Nếu có cả `Max-Age` và `Expires` hợp lệ, cái nào thường ưu tiên?

*Đáp án:* Max-Age theo quy tắc user agent phù hợp.

**Câu 9.** Một cookie không có Max-Age/Expires có chắc bị xóa khi đóng một tab không?

*Đáp án:* Không. Session cookie theo browser policy; có thể chịu session restore.

**Câu 10.** `Secure` có mã hóa cookie khi lưu trên đĩa không?

*Đáp án:* Không. Nó hạn chế gửi trên kết nối không bảo mật; bảo vệ lưu trữ là cơ chế khác.

**Câu 11.** Cookie HttpOnly có thể được browser gửi trong request từ fetch không?

*Đáp án:* Có, khi request đáp ứng cookie/credentials policy. HttpOnly chủ yếu cấm JavaScript đọc cookie qua document.cookie.

**Câu 12.** SameSite=Lax bảo đảm cookie không có mặt trong mọi cross-site GET không?

*Đáp án:* Không. Một số top-level cross-site navigations dùng safe method vẫn có thể gửi Lax cookie.

**Câu 13.** `__Host-sid` được đặt kèm `Domain=example.com` có hợp lệ không?

*Đáp án:* Không với browser hỗ trợ prefix. __Host- yêu cầu Secure, Path=/ và không có Domain, cùng điều kiện secure origin.

**Câu 14.** `response.headers.get("Set-Cookie")` trong browser Fetch trả null. Cookie có thể vẫn đã được lưu không?

*Đáp án:* Có. Set-Cookie bị lọc khỏi frontend response headers; kiểm tra jar/devtools, không suy từ API JavaScript.

**Câu 15.** Client có Cookie `role=admin`. Có thể cho quyền admin ngay không?

*Đáp án:* Không. Cookie là dữ liệu client có thể sửa; server phải xác minh identity/role từ nguồn đáng tin.

**Câu 16.** Session ID và order ID có cần trùng nhau không?

*Đáp án:* Không. SID xác định phiên; order ID xác định resource nghiệp vụ với vòng đời khác.

**Câu 17.** Đã gửi `Set-Cookie: sid=; Max-Age=0` thì session server đã chắc bị thu hồi chưa?

*Đáp án:* Không. Cần invalidate/revoke credential ở server và xóa cookie với đúng name/scope.

**Câu 18.** CORS trả `Access-Control-Allow-Origin: *` có cho phép browser script đọc credentialed response thông thường không?

*Đáp án:* Không. Credentialed CORS cần origin cụ thể và các điều kiện liên quan, đồng thời cookie policy phải cho phép.

**Câu 19.** Một response 303 có Set-Cookie; browser có thể xử lý nó trước GET redirect không?

*Đáp án:* Có, nếu cookie hợp lệ theo user agent policy. GET sau redirect lựa chọn Cookie theo URI mới.

**Câu 20.** POST với cùng Cookie bị timeout rồi retry; có tự được chống tạo hai đơn không?

*Đáp án:* Không. Cookie gắn context caller, không tự nhận diện retry cùng operation. Cần idempotency key/đối soát theo API contract.

**Câu 21.** GET /account có Cookie nhưng CDN cache chung body user A và gửi cho B. HttpOnly có giải quyết lỗi đó không?

*Đáp án:* Không. Đó là lỗi shared cache/authorization; cần private/no-store và cache key/policy phù hợp.

**Câu 22.** HTTP/2 dùng pseudo-header và frame. Có làm Set-Cookie chuyển sang request header không?

*Đáp án:* Không. Set-Cookie vẫn là response header; Cookie vẫn là request header, dù framing khác.

**Câu 23.** Cookie có `Partitioned` thì client sẽ gửi `Cookie: Partitioned` ở request?

*Đáp án:* Không. Partitioned là Set-Cookie attribute do user agent dùng để quyết định lưu/chọn cookie, không phải cặp gửi lại.

**Câu 24.** Java CookieManager có đảm bảo mô phỏng đầy đủ chính sách third-party cookies của Chrome/Firefox/Safari không?

*Đáp án:* Không. Java HTTP client không phải browser, phải kiểm thử hành vi browser riêng.

## 27. Ghi nhớ để áp dụng

**`Set-Cookie` đi từ server đến client trong response; `Cookie` đi từ client đến server trong request.** Response Set-Cookie có một cookie-pair cùng các attributes về scope, lifetime và security; request Cookie chỉ mang các cặp name/value phù hợp. Không gộp nhiều Set-Cookie thành một header ngăn bởi dấu phẩy, không copy Path/Secure/HttpOnly/SameSite vào Cookie request, không đặt SID trong URL.

**Cookie không đồng nghĩa phiên đăng nhập.** Cookie có thể lưu preference, một SID opaque hoặc token. Server phải xác minh credential và kiểm tra quyền, không tin `userId`/`role` do client tự khai. `Secure`, `HttpOnly`, `SameSite` và prefix giúp hạn chế rủi ro nhưng không thay thế HTTPS, CSRF/XSS defense, authorization, session rotation/revocation và data isolation.

**Browser có quyền không lưu hoặc không gửi cookie** do Domain, Path, expiry, Secure, SameSite, credentials mode, CORS hoặc privacy policies. Browser JavaScript không được đọc Set-Cookie từ Fetch response và không đọc được cookie HttpOnly, nhưng browser có thể tự quản lý chúng. Các HTTP client như cURL/Java có cookie jar và chính sách khác browser, vì vậy cần kiểm tra đúng môi trường.

Để chẩn đoán trạng thái, theo dõi cả hành trình **URL + method + status + Set-Cookie response + Cookie request + body**, rồi xét redirect, cache, content negotiation và lỗi kết nối. HTTP/1.1, HTTP/2 và HTTP/3 không đổi chiều truyền cookie; session được liên kết bằng thông tin request và state ở ứng dụng, **không bằng bộ nhớ ngầm trong TCP connection**.

### Tài liệu chuẩn và nguồn tham khảo

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): Set-Cookie, Cookie, domain/path, expiration và user agent behavior.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): request-response, method, headers, redirect và HTTP authentication.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): response caching, private/no-store, validation và shared cache.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): attributes, prefix, SameSite và ví dụ.
- [MDN — Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cookie): request header và cookie-pairs.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): cookie jar, persistence, privacy, bảo mật và lifecycle.
- [Fetch Standard](https://fetch.spec.whatwg.org/): credentials mode, forbidden response headers, CORS và cross-origin behavior.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): bảo vệ SID, session fixation, rotation và expiry.
- [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF và cookie-based authentication.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): cùng ngữ nghĩa header qua các cách truyền khác nhau.
