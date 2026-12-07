# Thuộc tính Secure, HttpOnly và SameSite của cookie

Trong ứng dụng web, cookie thường giúp trình duyệt nhớ phiên đăng nhập, trạng thái giao diện hoặc một định danh phục vụ chức năng của ứng dụng. Đối với **cookie mang thông tin xác thực**, ba thuộc tính **`Secure`**, **`HttpOnly`** và **`SameSite`** là những biện pháp quan trọng để kiểm soát **kênh truyền**, **khả năng truy cập từ JavaScript** và **bối cảnh cross-site mà trình duyệt có thể tự gửi cookie**.

Tuy nhiên, ba thuộc tính **không thay thế authentication, authorization, CSRF token, kiểm soát XSS hoặc quản lý phiên ở server**. Một ứng dụng có thể thiết lập đủ cả ba nhưng vẫn có BOLA/IDOR, session fixation, lộ token qua log hoặc API không kiểm quyền theo đối tượng.

Bài học thuộc chương **Bảo mật trình duyệt** của module **DEVSECOPS_SAST_DAST**. Mục tiêu của module là phân biệt **SAST** (kiểm tra mã và cấu hình) với **DAST** (quan sát ứng dụng đang chạy), đọc và xác minh findings, xử lý cảnh báo sai, và tích hợp kiểm tra vào CI/CD với **Semgrep**, **CodeQL**, **OWASP ZAP**. Bài này dùng cookie phiên làm ví dụ xuyên suốt để giải thích vì sao kiểm tra source code và quan sát trình duyệt/HTTP response cần bổ sung cho nhau.

> **Nguyên tắc nền tảng:** `Secure` hạn chế truyền cookie qua HTTP không an toàn; `HttpOnly` hạn chế JavaScript phía trang đọc cookie; `SameSite` hạn chế một số bối cảnh cross-site gửi cookie. **Cả ba có phạm vi bảo vệ khác nhau**, và cookie phải được kiểm trên **response thực sự của bản triển khai**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cách header `Set-Cookie` tạo cookie và header `Cookie` gửi lại cookie; xác định nơi thiết lập và nơi trình duyệt áp dụng ba thuộc tính.
2. Phân tích chính xác `Secure`, `HttpOnly` và `SameSite=Strict|Lax|None`, nêu điều chúng bảo vệ **và không bảo vệ**.
3. Phân biệt **origin** với **site**, hiểu vì sao hai subdomain có thể **cross-origin nhưng same-site**.
4. Đọc ma trận gửi cookie trong các tình huống điều hướng, form, fetch, image, iframe và chuyển hướng.
5. Nhận diện mối liên hệ giữa cookie, **CSRF**, **XSS**, **CORS**, session lifecycle và tenant/object authorization.
6. Kiểm tra cookie bằng browser DevTools, ZAP và kiểm thử tích hợp; tránh nhầm các kết quả 401, 403, 302, thiếu phiên hoặc proxy rewrite.
7. Viết cấu hình mẫu cho **Spring Boot/Spring Security** và **Express/express-session**, sau đó xác minh `Set-Cookie` thật thay vì suy từ một file cấu hình.
8. Triage findings về cookie trong Semgrep, CodeQL hoặc ZAP và xây regression test an toàn trong CI/CD.

## 1. Cookie hoạt động như thế nào?

Cookie là cơ chế trạng thái HTTP. Máy chủ có thể gửi `Set-Cookie`, còn trình duyệt lưu cookie theo các điều kiện tương ứng và gửi `Cookie` ở những request phù hợp.

```mermaid
sequenceDiagram
    autonumber
    actor U as User / Browser
    participant A as HTTPS application
    participant S as Session store
    U->>A: POST /login, credential qua HTTPS
    A->>S: Xác thực và tạo phiên
    S-->>A: Session ID ngẫu nhiên
    A-->>U: Set-Cookie: __Host-session=...; Secure; HttpOnly; SameSite=Lax; Path=/
    U->>A: GET /account + Cookie: __Host-session=...
    A->>S: Tra phiên và quyền của principal
    S-->>A: Đúng user/role/tenant
    A-->>U: Trang tài khoản phù hợp quyền
```

Ví dụ header phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax

{"authenticated":true}
```

Với request tiếp theo, trình duyệt gửi:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<redacted>
Accept: text/html
```

**Lưu ý rất quan trọng:** request `Cookie` chỉ gửi **tên và giá trị**; nó không lặp lại `Secure`, `HttpOnly` hay `SameSite`. Những thuộc tính đó được định nghĩa trong `Set-Cookie` khi cookie được cấp/cập nhật, và **trình duyệt** dùng chúng để quyết định hành vi.

Không nên báo “cookie không có HttpOnly” chỉ vì không thấy chữ `HttpOnly` trong request `Cookie`. Cần xem **`Set-Cookie` của response cấp cookie**, loại cookie và ngữ cảnh trình duyệt.

### 1.1. Session cookie không nhất thiết chứa toàn bộ danh tính

Một session cookie thường chỉ mang **mã phiên ngẫu nhiên khó đoán**; server giữ trạng thái tương ứng trong session store. Một số ứng dụng dùng cookie có giá trị được ký hoặc mã hóa; các tính chất thu hồi/timeout sẽ khác. Trong mọi trường hợp, **cookie mang phiên đăng nhập là thông tin nhạy cảm**.

Cookie cũng có thể dùng cho:
- Chọn ngôn ngữ.
- Ghi nhớ giao diện sáng/tối.
- Thống kê hoặc tùy chọn không nhạy cảm.
- CSRF token theo một số thiết kế.
- Trạng thái giỏ hàng.

Không nên áp kết luận bảo mật giống nhau cho **session cookie** và **cookie preference**. Cần xác định cookie nào **được server chấp nhận như credential** hoặc chứa dữ liệu nhạy cảm.

### 1.2. Nguồn tạo cookie có thể nằm ở nhiều tầng

`Set-Cookie` có thể đến từ:
- Ứng dụng Spring Boot/Express/Django.
- Authentication gateway, SSO hoặc BFF.
- Reverse proxy/CDN hoặc một middleware.
- Framework quản lý session.
- Một route đặt thêm cookie khác trùng tên/khác `Path`.

Vì vậy **SAST thấy cấu hình trong source chưa chắc phản ánh response runtime**. DAST qua HTTPS trên staging đúng artifact giúp xác minh kết quả thực tế.

## 2. Tóm tắt ba thuộc tính trong một bảng

| Thuộc tính | Quy tắc chính mà trình duyệt áp dụng | Rủi ro giảm bớt | Điều **không** giải quyết |
| --- | --- | --- | --- |
| **`Secure`** | Chỉ gửi cookie trên kết nối được xem là an toàn, thông thường **HTTPS** | Truyền cookie qua HTTP không mã hóa | XSS, CSRF, người đọc cookie tại máy client, rò log |
| **`HttpOnly`** | Không cho JavaScript của trang truy cập cookie qua các API như `document.cookie` | Một số cách đánh cắp cookie qua XSS | XSS nói chung, request do script XSS gửi, CSRF |
| **`SameSite=Strict`** | Hạn chế cookie trong request bắt nguồn từ **cross-site**, kể cả nhiều điều hướng | Nhiều dạng CSRF dựa vào cookie tự động gửi | XSS, request same-site, mọi kiểu điều hướng và logic quyền |
| **`SameSite=Lax`** | Cho gửi trong ngữ cảnh same-site và một số điều hướng top-level cross-site theo **safe method** | Nhiều cross-site subrequest/form POST thông thường | Cross-site top-level GET, same-site attackers, một số cơ chế trình duyệt |
| **`SameSite=None`** | Cho phép gửi trong ngữ cảnh cross-site nếu các điều kiện khác cho phép | Không chủ đích giảm CSRF bằng SameSite | Cần `Secure`; phải có kiểm soát CSRF/session khác |

Đây là mô tả hành vi **trình duyệt hiện đại**, không bảo đảm mọi browser/HTTP library có cùng chính sách. Kết quả thực tế còn phụ thuộc `Domain`, `Path`, expiry, browser privacy settings, third-party cookie restrictions và phương thức gửi request.

## 3. `Secure`: bảo vệ kênh truyền cookie

Thuộc tính `Secure` đánh dấu cookie chỉ được trình duyệt gửi khi giao thức/kết nối phù hợp yêu cầu bảo mật, thường là HTTPS.

### 3.1. Ví dụ đúng

```http
Set-Cookie: SESSION=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Kỳ vọng trong một browser thông thường:
- `https://app.example.test/account`: có thể gửi cookie, nếu các điều kiện khác như Path/SameSite/expiry phù hợp.
- `http://app.example.test/account`: **không gửi** Secure cookie trên kết nối HTTP không an toàn.
- `https://api.example.test/account`: chỉ gửi nếu cookie nằm trong domain scope phù hợp, **không vì cùng HTTPS mà tự được gửi**.

Một số trình duyệt có xử lý ngoại lệ phát triển riêng cho `localhost`. **Không dựa vào ngoại lệ đó khi xác minh staging hoặc production**; mục tiêu triển khai nên dùng HTTPS thực với chứng chỉ tin cậy.

### 3.2. Điều `Secure` không làm

`Secure`:
- Không mã hóa **giá trị cookie ở phía máy client** hoặc trong log/proxy history.
- Không chống JavaScript đọc cookie; đó là mục tiêu của `HttpOnly`.
- Không ngăn browser tự gửi cookie trong request cross-site nếu `SameSite` và chính sách khác cho phép.
- Không chứng minh mã phiên có đủ entropy, không có session fixation hoặc session được thu hồi đúng.
- Không thay kiểm tra server-side authorization đối với từng route/object.
- Không tự bảo vệ khỏi XSS, malware/extension tại client hoặc quyền truy cập hệ điều hành.

**HTTPS cần được thực thi nhất quán**, gồm redirect HTTP→HTTPS, TLS configuration, host chính xác và các endpoint tải tài nguyên liên quan. HSTS có thể giúp trình duyệt duy trì HTTPS cho host phù hợp, nhưng **HSTS không thay `Secure`**.

### 3.3. Khi HTTPS kết thúc ở reverse proxy

```mermaid
flowchart LR
    B["Browser HTTPS"] --> P["TLS-terminating proxy"]
    P --> A["Application nội bộ"]
    A --> P
    P --> B
```

Ứng dụng phía sau proxy có thể nhận HTTP nội bộ, mặc dù browser kết nối tới proxy bằng HTTPS. Một số framework quyết định có đặt `Secure` hay không dựa trên thông tin scheme/request mà ứng dụng nhìn thấy.

Cần:
1. Xác nhận TLS ở phía client hoạt động đúng.
2. Cấu hình forwarding headers hoặc scheme nhận biết proxy bằng **danh sách proxy đáng tin**, không tin tùy ý `X-Forwarded-Proto` từ Internet.
3. Với cookie xác thực của production, cấu hình `Secure` một cách tường minh khi thích hợp.
4. Dùng DAST/browser đọc **`Set-Cookie` trên response thực qua gateway**, không chỉ xem config ứng dụng local.
5. Kiểm các route login, refresh, logout, đổi tài khoản và cả error/redirect response có thể cập nhật cookie.

Nếu source ghi `secure=true` mà response thực vẫn thiếu, đó là khoảng cách **source ↔ runtime** cần điều tra.

## 4. `HttpOnly`: giới hạn truy cập từ JavaScript

Thuộc tính `HttpOnly` yêu cầu trình duyệt **không phơi bày cookie qua các API script như `document.cookie`**.

```http
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Một đoạn JavaScript chạy trên trang:

```javascript
// Chỉ để giải thích cơ chế: không đọc được giá trị HttpOnly cookie.
console.log(document.cookie);
```

sẽ không thấy cookie được đánh dấu `HttpOnly` trong danh sách mà API `document.cookie` cung cấp. Điều đó **không có nghĩa cookie không tồn tại**, cũng không có nghĩa browser không gửi nó trong request HTTP hợp lệ.

### 4.1. `HttpOnly` không chặn gửi cookie trong `fetch()`

Giả sử trang same-origin đã đăng nhập. JavaScript hợp lệ trên trang:

```javascript
// Request same-origin minh họa.
const response = await fetch("/api/me", {
  credentials: "same-origin",
});
const profile = await response.json();
```

Browser **vẫn có thể tự gắn HttpOnly session cookie** nếu request phù hợp các điều kiện cookie. Script không đọc được **giá trị cookie**, nhưng nó có thể **yêu cầu browser gửi request**.

Nếu có XSS trong chính origin đã đăng nhập, script độc hại có thể:
- Gửi request thay mặt user.
- Đọc response same-origin mà script được phép đọc.
- Gây thay đổi trạng thái nếu server không có kiểm soát phù hợp.
- Lấy dữ liệu từ DOM hoặc endpoint mà user có quyền.

Do đó **`HttpOnly` giảm một lớp rủi ro đánh cắp cookie qua JavaScript, không loại bỏ tác hại của XSS**.

### 4.2. Script được phép đọc những cookie nào?

Một ứng dụng có thể cần JavaScript đọc cookie chứa **thông tin không nhạy cảm**, ví dụ theme, một số cơ chế CSRF token hoặc tùy chọn giao diện. Không phải mọi cookie đều bắt buộc `HttpOnly`.

Một số thiết kế chống CSRF (ví dụ một dạng double-submit cookie) cố ý cho JavaScript lấy token từ cookie rồi gửi token trong header. Trong trường hợp đó cần phân biệt:
- **Session cookie**: nên `HttpOnly`.
- **CSRF token cookie**: có thể cần script đọc, tùy kiến trúc.
- **Giá trị token** không tự là session credential nhưng vẫn phải được bảo vệ theo threat model.

Rule DAST báo “cookie không HttpOnly” có thể **đúng ở mặt cấu hình** nhưng mức rủi ro phụ thuộc loại cookie. Không tắt chung quy tắc; hãy xác định cookie cụ thể.

### 4.3. Kiểm tra `HttpOnly` bằng browser

Trong DevTools, tab cookie/storage có thể hiển thị **metadata và đôi khi giá trị cookie** với quyền dành cho người kiểm thử. **DevTools không hoạt động dưới cùng hạn chế như JavaScript trên trang**. Việc DevTools thấy cookie không chứng minh `HttpOnly` vô hiệu.

Khi thử:
1. Kiểm `Set-Cookie` có `HttpOnly`.
2. Kiểm browser đã chấp nhận cookie hay từ chối vì lý do khác.
3. Kiểm từ `document.cookie` chỉ trên tài khoản/ứng dụng test.
4. Xác nhận trình duyệt vẫn gửi cookie đúng request.
5. Tránh sao chép cookie thật vào ảnh chụp, issue hoặc console log.

## 5. `SameSite`: xác định bối cảnh cross-site

`SameSite` là thuộc tính cookie giúp trình duyệt quyết định có gửi cookie trong các request phát sinh từ **ngữ cảnh cùng site (same-site)** hay **khác site (cross-site)**.

Ba giá trị cần nắm:
- **`Strict`**: hạn chế mạnh nhất trong các lựa chọn thông thường; không gửi cookie ở nhiều request bắt nguồn cross-site, kể cả điều hướng từ trang khác.
- **`Lax`**: cho phép request same-site và một số điều hướng top-level cross-site dùng **safe HTTP method** như GET.
- **`None`**: không áp hạn chế same-site ở thuộc tính này; các trình duyệt hiện đại yêu cầu đi kèm `Secure`, nhưng có thể có **chính sách chặn third-party cookie** độc lập.

### 5.1. Vì sao `SameSite` liên quan CSRF?

Trong nhiều ứng dụng dùng cookie session, browser tự gửi cookie mà không hỏi JavaScript của site nguồn có thực sự được user ủy quyền hay không. Một trang ở site khác có thể khiến browser thực hiện một số request tới ứng dụng mục tiêu bằng liên kết, form hoặc tài nguyên nhúng.

Nếu cookie được gửi tự động và server **không kiểm yêu cầu thay đổi trạng thái đúng cách**, có thể xuất hiện CSRF. `SameSite` giảm khả năng cookie đi kèm một số request cross-site, nhưng **không thay anti-CSRF token, Origin validation hoặc permission checks** khi các cơ chế ấy cần thiết.

### 5.2. Ví dụ cụ thể

```http
Set-Cookie: SESSION=<redacted>; Path=/; Secure; HttpOnly; SameSite=Strict
```

```http
Set-Cookie: SESSION=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

```http
Set-Cookie: SESSION=<redacted>; Path=/; Secure; HttpOnly; SameSite=None
```

Server nên chọn dựa trên **luồng người dùng và mô hình đe dọa**. Không áp `Strict` một cách mù quáng nếu luồng đăng nhập/chuyển từ ứng dụng khác hợp lệ cần cookie ở thời điểm điều hướng cross-site. Không dùng `None` chỉ để “sửa lỗi đăng nhập” khi chưa hiểu nhu cầu thực tế.

## 6. Origin và site là hai khái niệm khác nhau

Đây là phần dễ bị nhầm nhất khi thiết kế và kiểm `SameSite`.

**Origin** thường được xác định bởi **scheme + host + port**.

**Site** trong ngữ cảnh cookie hiện đại thường dựa trên **scheme + registrable domain** (tên miền đăng ký được dựa trên Public Suffix List), có những trường hợp đặc biệt cho IP/localhost. `SameSite` áp theo khái niệm **site**, không phải luôn theo origin.

### 6.1. Bảng so sánh

Giả sử trang đang mở là `https://app.example.test`:

| Đích | Same-origin? | Same-site? | Vì sao |
| --- | --- | --- | --- |
| `https://app.example.test/account` | Có, khi cùng port mặc định | Có | Cùng scheme, host, port |
| `https://api.example.test/orders` | Không | Có theo site dựa trên domain tương ứng | Khác host nhưng cùng registrable domain và HTTPS |
| `https://app.example.test:8443` | Không | Có | Port khác ảnh hưởng origin, không tạo site khác |
| `http://app.example.test` | Không | Trong cách tính **schemeful same-site**: khác site | Scheme HTTPS→HTTP khác |
| `https://unrelated.example.org` | Không | Không | Khác registrable domain |
| `https://example.test` | Không | Thường cùng site với subdomain tương ứng | Cần xét Public Suffix List và scheme |

Đây là các tình huống minh họa cho browser hiện đại; **registrable domain** phải được xác định đúng, không chỉ cắt một cách đơn giản hai nhãn cuối của hostname. Ví dụ các public suffix nhiều thành phần sẽ làm cách cắt chuỗi đơn giản sai.

### 6.2. Same-site không nhất thiết same-origin

Một request từ `https://app.example.test` tới `https://api.example.test` có thể **same-site nhưng cross-origin**:
- `SameSite=Strict` hoặc `Lax` có thể **không chặn vì SameSite**, nếu các điều kiện cookie khác phù hợp.
- Nhưng JavaScript `fetch` cross-origin vẫn chịu **CORS**.
- Cookie chỉ được gửi nếu có **Domain/Path scope phù hợp**, browser credential mode và chính sách privacy.
- Server vẫn phải kiểm **CSRF và authorization** theo thiết kế, không dựa vào việc chỉ các subdomain cùng tổ chức có thể tạo request.

**Một subdomain bị chiếm quyền hoặc chứa nội dung không đáng tin có thể tạo nguy cơ same-site request.** `SameSite` không phải ranh giới đáng tin giữa tất cả các subdomain.

### 6.3. Cookie `Domain` không tự là quyền truy cập API

Cookie host-only cấp ở `api.example.test` có thể **không được gửi** sang `app.example.test`, dù hai host là same-site. Ngược lại, nếu server cấp `Domain=example.test`, cookie có thể được gửi tới nhiều subdomain theo quy tắc trình duyệt.

`Domain` quyết định **phạm vi host**, còn `SameSite` quyết định **bối cảnh site** của request. Hai cơ chế được kết hợp; không dùng một cơ chế để thay cơ chế còn lại.

## 7. Ma trận gửi cookie theo `SameSite`

Bảng sau mô tả **quy tắc chung trong browser hiện đại** khi cookie đã được lưu, chưa hết hạn, request là HTTPS, Domain/Path phù hợp và không có chặn third-party cookie bổ sung.

| Bối cảnh request | `Strict` | `Lax` | `None; Secure` |
| --- | --- | --- | --- |
| Điều hướng/link từ cùng site, GET | Thường gửi | Thường gửi | Có thể gửi |
| JavaScript `fetch` same-site, đúng cookie scope/credentials | Có thể gửi | Có thể gửi | Có thể gửi |
| Người dùng nhấn link trên **site khác** để mở trang đích top-level bằng GET | Thường **không** gửi | Thường **gửi** | Có thể gửi |
| Form từ site khác gửi POST top-level | Thường không gửi | Thông thường **không** gửi với `Lax` khai báo rõ | Có thể gửi |
| Ảnh/script/iframe dưới trang của site khác | Thường không gửi | Thường không gửi | Có thể gửi, tùy chính sách third-party |
| Cross-site `fetch` tới API | Thường không gửi | Thường không gửi | Có thể gửi nếu credential/CORS/cookie policy phù hợp |
| Request HTTP không an toàn cho cookie `Secure` | Không gửi cookie `Secure` | Không gửi cookie `Secure` | Không gửi cookie `Secure` |

**Chú ý về mặc định:** Khi **không khai báo `SameSite`**, nhiều browser hiện đại áp một mặc định tương tự `Lax`; một số có cơ chế nới lỏng tạm thời cho cookie mới được đặt trong vài tình huống POST top-level. Đó là **hành vi phụ thuộc browser/phiên bản**, không phải cam kết của `SameSite=Lax` được khai báo rõ. Đừng dựa vào “mặc định Lax” để thiết kế chính sách bảo mật.

### 7.1. `Strict` và luồng điều hướng hợp lệ

Nếu user nhấn link từ trang email/web bên ngoài sang trang tài khoản, cookie `Strict` có thể không được gửi trên **request điều hướng cross-site đầu tiên**. Ứng dụng có thể phải xử lý trạng thái “chưa có phiên” cho request đầu rồi phục hồi trải nghiệm sau khi đã vào site, tùy thiết kế.

Đó không phải lý do tự động đổi cookie sang `None`. Cần xem flow đăng nhập, redirect, deep link và yêu cầu bảo mật trước khi chọn.

### 7.2. `Lax` và GET có tác dụng phụ

Vì `Lax` thường cho phép cookie trên **cross-site top-level navigation dùng safe method**, một ứng dụng có endpoint:

```http
GET /account/delete?confirm=yes HTTP/1.1
Host: app.example.test
```

mà thực sự xóa tài khoản bằng GET là thiết kế nguy hiểm. Một liên kết điều hướng từ site khác có thể mang cookie trong bối cảnh `Lax`. Cần:
- Giữ GET/HEAD cho thao tác **an toàn theo semantics**.
- Dùng POST/DELETE hoặc operation phù hợp cho thay đổi trạng thái.
- Kiểm CSRF, quyền và xác nhận lại đối với hành động nhạy cảm.
- Không xem `SameSite=Lax` là “chống CSRF hoàn toàn”.

### 7.3. `None` không bảo đảm cookie third-party luôn hoạt động

`SameSite=None; Secure` cho phép cookie trong bối cảnh cross-site theo **quy tắc SameSite**, nhưng browser có thể:
- Chặn third-party cookies theo chính sách bảo vệ riêng tư.
- Áp giới hạn theo chế độ duyệt riêng tư, cấu hình người dùng hoặc cơ chế theo dõi.
- Phân vùng cookie theo top-level site trong những kiến trúc hỗ trợ.
- Yêu cầu điều kiện bổ sung đối với storage hoặc embedded content.

Vì vậy không suy rằng `None` chắc chắn hoạt động với iframe hoặc widget bên thứ ba. Luồng SSO/embedded app phải được kiểm trên browser thực sự được hỗ trợ.

## 8. `SameSite` không thay thế CSRF token

Trong ứng dụng **dùng session cookie** cho authentication, server cần một chiến lược chống CSRF thích hợp đối với hành động thay đổi trạng thái.

```mermaid
flowchart LR
    A["Trang site khác"] --> B["Browser tạo request tới ứng dụng"]
    B --> C{"Cookie có được gửi theo SameSite/Domain/Path?"}
    C -- "Không" --> D["Có thể bị chặn vì thiếu phiên"]
    C -- "Có" --> E{"Server kiểm CSRF/Origin và quyền?"}
    E -- "Không" --> F["Nguy cơ thao tác ngoài ý muốn"]
    E -- "Có" --> G["Chỉ thực hiện theo policy hợp lệ"]
```

Những lớp thường phối hợp:
- **CSRF token:** chứng minh request thay đổi trạng thái có tín hiệu hợp lệ theo cơ chế server.
- **Origin/Referer validation:** kiểm nguồn request theo policy, với xử lý fallback phù hợp.
- **Fetch Metadata headers:** như `Sec-Fetch-Site`, có thể hỗ trợ hạn chế request không mong muốn; phải triển khai theo ngữ cảnh, không giả định mọi client đều có.
- **SameSite:** làm giảm một số trường hợp browser tự gắn session cookie cross-site.
- **Authorization:** bảo đảm principal có quyền thực hiện operation và truy cập object.
- **Idempotency/business state:** tránh một request lặp gây side effect ngoài chính sách.

### 8.1. Sai lầm: “Có Lax nên không cần kiểm CSRF”

Sai vì:
1. Một số request **top-level GET** cross-site vẫn có thể kèm cookie.
2. Same-site requests từ các subdomain không đáng tin không bị chặn chỉ bởi SameSite.
3. Browser/phiên bản, redirect và cookie mặc định có các chi tiết cần kiểm.
4. Có thể có XSS ngay tại origin ứng dụng.
5. Các request qua client ngoài browser không nhất thiết tuân SameSite như browser.
6. Các lỗi thiết kế GET gây side effect và thiếu permission vẫn tồn tại.

### 8.2. Sai lầm: “Bị 403 là BOLA/BFLA đã được kiểm”

Một request POST thiếu CSRF token có thể bị `403` **trước khi authorization theo chức năng hoặc đối tượng chạy**. Để test BFLA/BOLA đúng:
- **Positive control:** tài khoản đúng quyền gửi POST với token CSRF hợp lệ, thao tác trên dữ liệu giả thành công.
- **Negative control:** tài khoản thiếu quyền gửi cùng loại request với CSRF/session hợp lệ; server từ chối và không có side effect.
- **CSRF negative test:** thiếu/sai CSRF token và kỳ vọng server từ chối **vì CSRF**.

Đây là **ba bài test khác nhau**.

## 9. `HttpOnly` và XSS: giảm hậu quả, không xóa nguyên nhân

Có `HttpOnly` trên cookie phiên giúp giảm nguy cơ script XSS đọc trực tiếp mã phiên bằng `document.cookie`. Nhưng XSS vẫn có thể:
- Gọi API cùng origin dưới phiên của user.
- Đọc dữ liệu được trả về mà script same-origin có quyền xem.
- Thay đổi DOM, lừa user, gửi form hoặc kích hoạt thao tác.
- Lấy token nếu ứng dụng còn lưu token trong nơi script truy cập được (ví dụ biến JS hoặc storage).

Vì vậy phòng vệ vẫn cần:
- Output encoding đúng **ngữ cảnh HTML, attribute, URL, JavaScript**.
- Tránh đưa input không tin cậy vào sink như `innerHTML` mà không xử lý đúng.
- Content Security Policy (CSP) phù hợp như lớp bổ sung.
- Kiểm soát quyền và xác nhận lại những thao tác quan trọng.
- SAST (Semgrep/CodeQL hoặc JS/TS rule phù hợp) để tìm sink rủi ro.
- DAST/browser testing để quan sát phần render và request thực.

**Kết luận:** `HttpOnly` là biện pháp **giới hạn cách truy cập cookie**, không phải bằng chứng ứng dụng không có XSS.

## 10. Cookie scope: `Domain`, `Path` và tên cookie

Ba thuộc tính chính của bài học phải được đọc trong bối cảnh các thuộc tính khác.

### 10.1. Host-only cookie so với cookie có `Domain`

```http
Set-Cookie: sessionA=<redacted>; Secure; HttpOnly; SameSite=Lax; Path=/
```

Không có `Domain`: cookie thường là **host-only**, gắn với hostname đã cấp.

```http
Set-Cookie: sessionB=<redacted>; Domain=example.test; Secure; HttpOnly; SameSite=Lax; Path=/
```

Có `Domain=example.test`: scope có thể bao gồm những subdomain phù hợp. Mở rộng scope làm tăng nơi cookie được gửi và khả năng tương tác với các subdomain; chỉ dùng khi có lý do kiến trúc rõ ràng.

Một dấu chấm đầu `Domain=.example.test` thường không tạo khác biệt bảo mật quan trọng theo cách xử lý cookie hiện đại; **không dùng dấu chấm để “an toàn hơn”**.

### 10.2. `Path` không phải ranh giới quyền đáng tin cậy

```http
Set-Cookie: SESSION=<redacted>; Path=/app; Secure; HttpOnly; SameSite=Lax
```

`Path` ảnh hưởng request nào nhận cookie, nhưng **không được coi là cơ chế cách ly bảo mật** giữa hai ứng dụng cùng host. Đừng dựa vào `Path=/admin` để thay authentication/authorization.

### 10.3. Port không phải phạm vi giới hạn cookie

Cookie không có thuộc tính `Port` thông thường để cô lập hai ứng dụng. Hai dịch vụ ở cùng hostname nhưng khác port có thể tương tác cookie theo các điều kiện khác. Trong lab dùng `localhost` trên nhiều cổng, cần đặt tên cookie và phương án cách ly phiên cẩn thận.

### 10.4. Cookie cùng tên nhưng khác `Domain`/`Path`

Một response có thể đặt cookie `SESSION` ở `Path=/`, response khác đặt `SESSION` ở `Path=/api`. Trình duyệt có thể giữ nhiều cookie cùng tên với scope khác và gửi chúng theo quy tắc tương ứng.

Khi triage:
- Xem **tất cả `Set-Cookie` liên quan**, không chỉ dòng đầu tiên.
- Kiểm tên, domain, path, expiry và thứ tự xử lý.
- Xác định cookie nào server thật sự dùng để xác thực.
- Tránh suy từ một tên cookie duy nhất rằng tất cả request có cùng session.

## 11. Prefix `__Secure-` và `__Host-` để giảm lỗi cấu hình

Một số browser có quy tắc đối với **tên cookie có prefix đặc biệt**.

### 11.1. `__Secure-`

Cookie tên bắt đầu `__Secure-` yêu cầu `Secure` và được đặt từ ngữ cảnh an toàn theo cơ chế hỗ trợ của browser.

```http
Set-Cookie: __Secure-session=<redacted>; Secure; HttpOnly; SameSite=Lax; Path=/
```

Prefix giúp browser có thể từ chối một số cấu hình không đáp ứng điều kiện. Tuy nhiên prefix **không tự bổ sung `HttpOnly` hoặc `SameSite`**, và không thay thế xác thực phía server.

### 11.2. `__Host-`

Cookie tên bắt đầu `__Host-` theo quy tắc hỗ trợ thông thường phải:
- Có `Secure`.
- Có `Path=/`.
- **Không có `Domain`** (host-only).
- Được đặt trong ngữ cảnh an toàn.

```http
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Điều này giảm rủi ro mở rộng cookie ra subdomain ngoài ý muốn hoặc ghi cookie với Path không phù hợp. Nhưng nếu ứng dụng có yêu cầu chia sẻ cookie đa subdomain, `__Host-` không phù hợp với mục tiêu đó; cần thiết kế auth/BFF/SSO khác thay vì ép `Domain` vào tên `__Host-`.

**Ghi nhớ:** prefix là cơ chế browser enforcement trên những client hỗ trợ. HTTP client thuần có thể không thực thi tất cả quy tắc browser. DAST cần kiểm **browser thực tế**, không chỉ đọc header text.

## 12. Vòng đời cookie và phiên: expiry, logout, rotation

Một cookie an toàn còn cần quản lý vòng đời.

### 12.1. `Expires` và `Max-Age`

```http
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

`Max-Age` biểu thị tuổi thọ cookie ở client bằng giây; `Expires` là thời điểm hết hạn. Khi cả hai có mặt, `Max-Age` thường được browser ưu tiên. **Cookie hết hạn ở client** và **session hết hạn ở server** là hai kiểm soát khác nhau.

### 12.2. Idle timeout và absolute timeout

Server có thể:
- Hủy phiên sau thời gian không hoạt động.
- Áp giới hạn tối đa kể cả user còn hoạt động.
- Yêu cầu xác thực lại cho thao tác nhạy cảm.
- Xoay session ID sau đăng nhập hoặc thay đổi mức quyền.
- Thu hồi phiên sau logout hoặc khi tài khoản bị khóa.

`Secure`, `HttpOnly`, `SameSite` **không cung cấp các chức năng này**.

### 12.3. Logout và xóa cookie

Để xóa cookie, server thường gửi `Set-Cookie` với tên và scope phù hợp và `Max-Age=0` hoặc expiry ở quá khứ.

```http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

Nhưng **xóa cookie phía client chưa chắc đã thu hồi session server-side** nếu còn bản sao mã phiên. Hệ thống cần chính sách vô hiệu hóa phiên hoặc token phù hợp. Nếu xóa sai Path/Domain, một cookie khác cùng tên có thể vẫn tồn tại.

### 12.4. Session fixation

Sau đăng nhập, ứng dụng thường cần cơ chế ngăn **session fixation**, chẳng hạn thay session identifier khi nâng từ anonymous lên authenticated trong các thiết kế dựa trên session. `HttpOnly` hoặc `SameSite` không tự xử lý fixation. Kiểm bằng Spring Security hoặc session middleware theo chính sách framework/ứng dụng.

## 13. Chọn `SameSite` cho các luồng ứng dụng khác nhau

Không có một giá trị tối ưu tuyệt đối cho mọi tình huống.

| Tình huống | Cân nhắc chính | Hướng đánh giá |
| --- | --- | --- |
| App đăng nhập truyền thống, chủ yếu same-site | CSRF, login redirects, deep links | `Lax` thường là lựa chọn cân bằng, cần test nghiệp vụ |
| Khu vực nhạy cảm ít cần điều hướng từ site khác | Độ chặt của cross-site navigation | `Strict` có thể phù hợp nếu không phá luồng hợp lệ |
| Widget được nhúng cross-site có phiên | Browser third-party cookie policies, CSRF, privacy | `None; Secure` có thể cần cho một số kiến trúc nhưng chưa chắc hoạt động trên mọi browser |
| OAuth/OIDC login/callback | Điều hướng qua identity provider, request method của callback | Kiểm riêng redirect/callback, không chọn theo phỏng đoán |
| SPA và API khác subdomain nhưng same-site | CORS và credential mode dù SameSite không chặn | Không nhất thiết cần `None` chỉ vì cross-origin |
| Cookie theme không nhạy cảm | JavaScript có cần đọc? | Không áp kết luận giống session cookie |
| Multi-tenant ở nhiều subdomain | Cookie scope, tenant isolation, shared auth | Cân nhắc host-only/BFF/SSO, không mở Domain rộng vô cớ |

### 13.1. OAuth/OIDC và SameSite

Một luồng login có thể chuyển user từ app sang identity provider (IdP) rồi quay lại app. Tùy việc callback là điều hướng GET hay form POST và cấu hình login, cookie chứa trạng thái/phiên có thể **không được gửi nếu SameSite quá nghiêm ngặt**.

Cách xử lý đúng:
1. Xác định request/redirect/callback thực tế và các cookie nào phải có.
2. Phân biệt cookie session chính với cookie dùng tạm cho trạng thái/nonce.
3. Dùng state, nonce, PKCE và chính sách OAuth/OIDC phù hợp, không bỏ kiểm để “fix” đăng nhập.
4. Chỉ điều chỉnh SameSite/scope cho cookie cần thiết, với threat model rõ ràng.
5. Kiểm trên các browser được hỗ trợ và HTTPS staging.
6. Không sửa bằng cách đặt mọi cookie thành `SameSite=None` và bỏ CSRF.

### 13.2. Deep link từ email hoặc ứng dụng khác

User mở một deep link từ website/email bên ngoài tới app:
- Với `Strict`, cookie có thể không đi kèm lần điều hướng đầu tiên.
- Với `Lax`, nếu là top-level GET an toàn, cookie thường được gửi.
- Với `None`, thuộc tính SameSite không hạn chế, nhưng cookie policies khác vẫn áp dụng.

Hệ thống cần chấp nhận rằng **chọn chính sách cookie cũng ảnh hưởng trải nghiệm**, nhưng không đánh đổi bảo mật bằng GET gây thay đổi trạng thái.

## 14. Cross-origin `fetch` và CORS khi dùng cookie

Ví dụ frontend chạy `https://app.example.test`, API ở `https://api.example.test`. Hai địa chỉ có thể **same-site nhưng cross-origin**.

Một request JavaScript:

```javascript
// Chỉ minh họa API cross-origin trong môi trường được phép.
const response = await fetch("https://api.example.test/api/me", {
  method: "GET",
  credentials: "include",
});
```

`credentials: "include"` cho phép trình duyệt cân nhắc gửi credential tới cross-origin đích, **nếu cookie thực sự phù hợp domain/path/SameSite/Secure/privacy settings**.

Máy chủ API còn cần CORS policy phù hợp để browser cho phép script đọc response, ví dụ khi dùng credential:
- `Access-Control-Allow-Origin` phải chỉ ra origin được phép; không thể dùng wildcard `*` cho response credentialed theo cơ chế CORS đó.
- `Access-Control-Allow-Credentials: true` khi cần theo chính sách.
- Cần xử lý preflight cho những phương thức/header yêu cầu preflight.
- Không phản chiếu tùy ý mọi Origin khi API chứa dữ liệu nhạy cảm.
- CORS không thay phân quyền server-side.

### 14.1. Có `SameSite=None` nhưng vẫn không hoạt động

Có thể vì:
- Cookie thiếu `Secure` nên browser từ chối.
- `Domain` hoặc `Path` không khớp host/path.
- Request JavaScript không dùng credential mode thích hợp.
- CORS response không cho phép script đọc kết quả.
- Third-party cookie bị chặn/partitioned.
- Cookie hết hạn, session server bị thu hồi, browser từ chối Set-Cookie hoặc route bị redirect.
- API yêu cầu CSRF token hoặc auth scheme khác.

**Không sửa ngẫu nhiên nhiều thuộc tính một lúc.** Điều tra tầng nào loại cookie, request hay response.

### 14.2. Browser restriction khác HTTP client thư viện

Một client như Python `requests` có thể gửi header `Cookie` thủ công hoặc dùng cookie jar, nhưng **không bắt buộc mô phỏng đầy đủ SameSite, CORS và JavaScript execution của browser**. Vì vậy:
- Dùng HTTP client để kiểm response/header, auth và server policy.
- Dùng browser thật/Playwright/Selenium khi câu hỏi phụ thuộc **SameSite, document.cookie hoặc CORS**.
- Không dùng “requests vẫn gửi cookie cross-site” làm chứng cứ rằng Chrome/Firefox/Safari cũng làm vậy.

## 15. Cấu hình cookie phiên trong Spring Boot

Ví dụ cấu hình cho **Spring Boot Servlet application** sử dụng session cookie được quản lý theo các thuộc tính tương ứng:

```properties
# Ví dụ tham khảo cho Spring Boot Servlet Session.
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.same-site=lax
server.servlet.session.cookie.path=/
```

Các property trên áp dụng khi đúng cơ chế/phiên bản Spring Boot hỗ trợ chúng và **server session cookie được framework quản lý theo cấu hình này**. Nếu ứng dụng dùng **Spring Session**, cookie serializer tùy biến, gateway hay SSO/BFF phát cookie riêng, phải kiểm điểm cấu hình thật. **Không giả định mọi `Set-Cookie` sẽ được điều khiển bởi các property này**.

### 15.1. Kiểm cấu hình runtime, không chỉ property

Một route đăng nhập có thể tạo `JSESSIONID`; nếu dùng Spring Session hoặc tùy biến, cookie có thể tên khác. Cần:
1. Xác định cơ chế session của đúng bản triển khai.
2. Gọi luồng login trên HTTPS staging với tài khoản test.
3. Đọc `Set-Cookie` thực tế, tên cookie và ba thuộc tính.
4. Kiểm cookie lưu và được gửi trong browser.
5. Kiểm qua reverse proxy/TLS termination.
6. Kiểm logout, refresh/renewal và những response khác cấp cookie.
7. Xác định cookie nào mang session; không nhầm cookie CSRF/UI.

### 15.2. Ví dụ Spring Security không bỏ qua CSRF

```java
@Configuration
@EnableWebSecurity
class BrowserSecurityConfig {

    @Bean
    SecurityFilterChain browserChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .requestMatchers("/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated()
        );

        http.formLogin(form -> form
            .loginPage("/login")
            .permitAll()
        );

        // Giữ CSRF protection cho ứng dụng dùng session cookie
        // theo chính sách mặc định hoặc cấu hình rõ ràng phù hợp.
        return http.build();
    }
}
```

Đây là đoạn minh họa các lớp policy, không phải cấu hình dự án hoàn chỉnh. Cần có login page thực, authentication provider, exception handling, session fixation/timeout và CSRF handling theo ứng dụng. **SecurityFilterChain không tự định nghĩa đủ `Secure`, `HttpOnly` và `SameSite` cho mọi cookie** nếu cookie được cấp bởi lớp khác.

### 15.3. Vì sao không tắt `Secure` để test ở local HTTP?

Một nhóm phát triển có thể chạy local HTTP và không thấy cookie khi `Secure=true`. Cần:
- Dùng HTTPS local/staging hoặc cấu hình dev **riêng biệt** không được tái sử dụng ở production.
- Kiểm tránh commit cấu hình dev với `secure=false` vào môi trường phát hành.
- Test pipeline đọc cấu hình runtime với profile production/staging.
- Xác minh browser thực, không xem cảnh báo local là lý do giảm bảo mật production.

## 16. Express/Node.js: ví dụ `express-session`

Một ví dụ đơn giản cho Express có session middleware, nhưng **chỉ minh họa thuộc tính cookie**, không phải hệ thống production đầy đủ.

```javascript
import express from "express";
import session from "express-session";

const app = express();

app.use(session({
  name: "__Host-session",
  secret: process.env.SESSION_SECRET,
  resave: false,
  saveUninitialized: false,
  cookie: {
    secure: true,
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    maxAge: 30 * 60 * 1000
  }
}));
```

Điều kiện và caveat:
- `SESSION_SECRET` phải được cấp từ secret manager/runtime, đủ mạnh và được quản lý vòng đời. Không hardcode.
- `express-session` **MemoryStore mặc định không phù hợp production**; cần session store được quản lý thích hợp.
- Khi app sau TLS-terminating proxy, cấu hình nhận biết proxy/scheme phải **chỉ tin những proxy thực sự được kiểm soát**, không tự tin header forwarding từ Internet.
- `secure: true` yêu cầu request tới browser qua HTTPS theo cơ chế liên quan.
- `__Host-` phù hợp khi không đặt `Domain` và `Path=/`; cần kiểm browser có chấp nhận cookie thật.
- `saveUninitialized: false` có thể dẫn tới **chưa có Set-Cookie** nếu không có session được tạo/thay đổi; không tự gọi đó là lỗi.
- Lựa chọn `sameSite: "lax"` là ví dụ, không phải chính sách bắt buộc mọi ứng dụng.
- `HttpOnly` không bảo đảm các dữ liệu render ở HTML được escape đúng cách.

### 16.1. Đừng tin `X-Forwarded-Proto` tùy ý

Nếu Express cần cấu hình `trust proxy` để nhận đúng scheme qua reverse proxy, phải định nghĩa **topology và danh sách hop/địa chỉ proxy tin cậy**. Một cấu hình quá rộng có thể cho client không tin cậy điều khiển thông tin về scheme/IP.

**Kết luận:** kiểm source và cấu hình proxy, sau đó xác minh `Set-Cookie` qua trình duyệt trong đúng môi trường phát hành.

## 17. Ví dụ đọc HTTP response và kiểm cookie

### 17.1. Response phát cookie an toàn

```http
HTTP/1.1 302 Found
Location: /account
Cache-Control: no-store
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Ở đây:
- `Secure` kiểm kênh.
- `HttpOnly` kiểm API script.
- `SameSite=Lax` kiểm một số bối cảnh cross-site.
- `Path=/` và không có `Domain` phù hợp `__Host-`.

Response `302` cũng có thể cấp cookie; nếu chỉ quét response `200` sẽ bỏ sót.

### 17.2. Response đáng cảnh báo

```http
HTTP/1.1 200 OK
Set-Cookie: SESSION=<redacted>; Path=/
```

Nếu đây là cookie phiên nhạy cảm được cấp bởi ứng dụng HTTPS production, thiếu `Secure`, `HttpOnly` và `SameSite` tường minh là dấu hiệu cần xem xét. **Không tự kết luận severity cuối cùng** khi chưa biết cookie có mang authentication hay không, browser defaults, config và thực tế triển khai.

### 17.3. `SameSite=None` thiếu `Secure`

```http
Set-Cookie: SESSION=<redacted>; Path=/; HttpOnly; SameSite=None
```

Trong nhiều browser hiện đại, cookie với `SameSite=None` nhưng không `Secure` có thể **bị từ chối**. Hệ quả thường là **mất phiên hoặc login loop**, ngoài ra còn là sai chính sách bảo mật nếu cookie nhạy cảm.

Cần xem **DevTools cookie blocked/rejection reason** và response, không chỉ suy từ một dòng log server.

### 17.4. Cookie có `HttpOnly` nhưng JavaScript vẫn gây thay đổi trạng thái

Một ứng dụng có thể đặt đủ flags nhưng endpoint `POST /api/orders/cancel` chỉ cần cookie, không có CSRF protection và kiểm quyền phù hợp. Browser có thể gửi cookie theo các điều kiện SameSite; nếu có XSS same-origin, script có thể gửi request với cookie dù không đọc được giá trị.

**Không dùng pass của cookie flags để đóng findings CSRF, XSS hoặc BFLA/BOLA**.

## 18. Kiểm thử trong browser DevTools

Một quy trình kiểm thủ công trong **trình duyệt test được phép**:

1. Mở HTTPS staging, bảo đảm đúng user test và deployment revision.
2. Mở tab Network và thực hiện đăng nhập.
3. Xem response đăng nhập/redirect để tìm **mọi `Set-Cookie`**.
4. Xác định cookie nào là **session/authentication**, cookie nào chỉ là preference/CSRF.
5. Xem `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, expiry và prefix.
6. Mở bảng Cookies/Storage để xác nhận browser **đã nhận** cookie và nếu có, lý do cookie bị chặn.
7. Chạy thao tác same-site hợp lệ: cookie được gửi trong request theo scope.
8. Với `HttpOnly`, kiểm từ môi trường JavaScript trang test rằng cookie không lộ qua `document.cookie`.
9. Với `SameSite`, thử **cross-site navigation hoặc subresource** trong một lab có hai site riêng được phê duyệt.
10. Ghi kết quả, nhưng **che giá trị cookie** và không xuất thô toàn bộ proxy/browser history.

### 18.1. Vì sao cần hai origin/site trong bài test SameSite?

Nếu chỉ mở một trang rồi gọi API cùng origin, `Strict`, `Lax` và `None` có thể **đều gửi cookie như nhau**. Để quan sát khác biệt phải thiết kế:
- Trang A trên site thứ nhất.
- Trang B trên site khác.
- Cookie được cấp cho một host đích có HTTPS.
- Những thao tác đủ phân biệt top-level navigation, POST, iframe hoặc subresource.
- Test đúng browser và không dùng cookie/tài khoản của người thật.

Đừng kết luận `SameSite=Strict` hoạt động chỉ vì một request cùng site đã gửi cookie.

### 18.2. Không chụp ảnh hoặc log giá trị cookie thật

`Set-Cookie` và `Cookie` có thể chứa mã phiên đủ để đăng nhập. Khi lưu bằng chứng:
- Che giá trị bằng `<redacted>` ngay lúc ghi.
- Chỉ giữ tên cookie, các thuộc tính, URL/host, status và thao tác.
- Không upload HAR đầy đủ chưa redaction.
- Giới hạn thời gian lưu và quyền truy cập artifacts.
- Thu hồi phiên test khi kết thúc nếu có cơ chế.

## 19. Kiểm thử tự động trong browser: Playwright

Đối với câu hỏi về **`HttpOnly` và `SameSite`**, sử dụng **browser automation** có ý nghĩa hơn chỉ dùng HTTP client.

Ví dụ minh họa cho ứng dụng staging có login fixture riêng. Giả định test runner đã tạo context, có helper đăng nhập test và cài Playwright Test:

```javascript
import { test, expect } from "@playwright/test";

test("session cookie uses expected flags", async ({ page, context }) => {
  // Helper của dự án: đăng nhập vào đúng staging bằng test account.
  // await loginAsTestUser(page);

  await page.goto("https://staging.example.test/login");

  // Trong bài test thật: thực hiện login và kiểm /api/me trước.
  // Sau khi phiên được tạo, lấy metadata từ browser context:
  const cookies = await context.cookies(
    "https://staging.example.test"
  );
  const session = cookies.find(
    (cookie) => cookie.name === "__Host-session"
  );

  // Assertion chỉ có ý nghĩa khi đã thực hiện login thật.
  expect(session).toBeDefined();
  expect(session.secure).toBe(true);
  expect(session.httpOnly).toBe(true);
  expect(session.sameSite).toBe("Lax");
});
```

**Đây là bộ khung minh họa**, chưa hoàn chỉnh để chạy vì bước đăng nhập phụ thuộc ứng dụng và đã được ghi chú. Không biến bước `page.goto("/login")` thành bằng chứng cookie sẽ được cấp ở mọi ứng dụng. Khi dùng thật:
- Thực hiện login fixture được phép và kiểm `/api/me`.
- Có cơ chế tự dọn session/credential.
- Test cả response `Set-Cookie` và hành vi browser nếu cần.
- Dùng các browser được hỗ trợ của sản phẩm; có thể khác nhau về third-party cookie.
- Đừng coi `context.cookies()` đọc được giá trị là XSS; automation API điều khiển browser có quyền khác JavaScript trang.

### 19.1. Test `HttpOnly` qua JavaScript trang

Một ví dụ nguyên lý:

```javascript
const visibleCookies = await page.evaluate(() => document.cookie);
expect(visibleCookies).not.toContain("__Host-session=");
```

Test này chỉ có ý nghĩa nếu **cookie đã tồn tại trong browser** và tên cookie không trùng gây nhiễu. Cần kết hợp assertion đọc metadata cookie ở bước trước. Nó không chứng minh XSS không tồn tại.

### 19.2. Test `SameSite` phải tạo bối cảnh

Để test Strict/Lax/None:
- Chuẩn bị **hai site test thực sự khác site**, không chỉ hai port hoặc hai subdomain same-site.
- Giới hạn mọi host trong scope được phê duyệt.
- Ghi browser version, chính sách cookie/privacy và thao tác.
- Từ site A, điều hướng hoặc tạo request tới site B.
- Xem cookie có được gửi trên request đích hay không, không chỉ nhìn status sau redirect.
- Nếu dùng iframe/third-party flow, phân biệt **SameSite restriction** với **third-party cookie blocking**.

Đừng mô phỏng “cross-site” bằng cách thay mỗi port; site thường không phụ thuộc port.

## 20. ZAP: DAST kiểm tra cookie flags như thế nào?

**OWASP ZAP** có thể đóng vai trò HTTP proxy và passive scanner, quan sát `Set-Cookie` trong traffic của ứng dụng đang chạy. Tùy version/add-ons, các rule passive có thể cảnh báo cookie thiếu `Secure`, `HttpOnly` hoặc thuộc tính khác.

### 20.1. Những gì passive scan có thể làm tốt

- Đọc header `Set-Cookie` từ những response scanner thực sự quan sát.
- Ghi vị trí/URL phát cookie.
- Phát hiện một số dấu hiệu thiếu flags.
- Hỗ trợ đối chiếu source/config và kết quả runtime.
- Tạo danh sách cookie cần triage theo mức nhạy cảm.

### 20.2. Những điều passive scan không tự chứng minh

- Cookie nào **thực sự được browser lưu** nếu có các chính sách từ chối.
- `SameSite=Strict` có chặn đúng mọi trường hợp cross-site mà ứng dụng quan tâm không.
- `HttpOnly` có đủ chống XSS không (không đủ).
- API có CSRF protection đúng không.
- Session được rotate/invalidate đúng hay không.
- Principal có quyền đọc object/tenant đúng không.
- Các cookie ở luồng SSO, refresh, 401, error hoặc admin đã được quan sát chưa.

**Mức hỗ trợ cụ thể** của rule phải được xác minh theo ZAP version/scan policy, không giả định một rule mặc định kiểm mọi phương diện cookie.

### 20.3. Ví dụ baseline trên staging được cấp phép

```bash
# Chỉ chạy trên môi trường thuộc phạm vi được phép.
zap-baseline.py \
  -t https://staging.example.test \
  -J zap-cookie-baseline.json
```

Đây là ví dụ baseline/passive-oriented; nó **không tương đương** với test đầy đủ của browser và session. Nếu scanner chỉ nhìn trang login công khai, có thể chưa quan sát cookie cấp **sau khi đăng nhập**. Cần thiết lập authentication/session handling và xác minh principal khi muốn kiểm cookie phiên.

### 20.4. Cách triage một alert ZAP

Giả sử có finding:

```text
Alert: Cookie without HttpOnly flag
URL: https://staging.example.test/login
Cookie name: user-theme
Evidence: Set-Cookie header (value redacted)
```

Không tự viết “critical session hijacking”. Hãy hỏi:
1. `user-theme` có thực sự mang authentication hay dữ liệu nhạy cảm không?
2. JavaScript có cần đọc nó cho chức năng hợp lệ không?
3. Có cookie **session** khác (`__Host-session` hoặc `SESSION`) với flags đúng không?
4. Alert liên quan bản triển khai nào?
5. Có response khác cấp lại cookie này bằng thuộc tính khác không?
6. Rủi ro còn lại có được policy chấp nhận không?

Một **non-HttpOnly theme cookie** có thể là cảnh báo mức thấp hoặc false positive cho **luận điểm lộ mã phiên**, dù rule phản ánh chính xác header thiếu flag. Phải phân biệt **phát hiện về cấu hình** với **khả năng gây tổn hại**.

## 21. SAST: những dấu hiệu Semgrep/CodeQL có thể hỗ trợ review

SAST đọc mã/cấu hình nên có thể bắt gặp những nơi cấp cookie mà DAST chưa đi qua.

### 21.1. Những nơi nên rà soát

- Spring Boot application properties và custom cookie serializer.
- Servlet `Cookie`, `HttpServletResponse.addCookie` hoặc `ResponseCookie`.
- Express `res.cookie` hoặc `express-session` config.
- Framework khác: Django settings, Flask response, reverse proxy configuration.
- Những route login, refresh, logout và nâng quyền.
- Mã tự phát hành `Set-Cookie` thủ công.
- Các tình huống server đọc cookie và sử dụng như credential.
- Những nơi ghi request/response headers vào log hoặc tracing.

Một rule tìm `secure:false` rất hữu ích nếu là config runtime của **session cookie** nhưng không tự biết môi trường đang chạy là localhost test hay production. Cần triage theo **profile và đường thực thi**.

### 21.2. Rule Semgrep heuristic cho Node/Express

Ví dụ định hướng: tìm những chỗ **chủ động khai báo `httpOnly: false`** trên API `res.cookie`. Quy tắc cần được **test với đúng Semgrep version và cú pháp JS/TS** trước khi đưa vào pipeline:

```yaml
rules:
  - id: training.express.review-httponly-false
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Cookie được thiết lập với httpOnly:false.
      Xác định cookie này có mang session hoặc dữ liệu nhạy cảm không.
    metadata:
      category: security
      cwe:
        - "CWE-1004"
      confidence: LOW
    pattern: res.cookie($NAME, $VALUE, {httpOnly: false, ...})
```

Đây chỉ là **rule heuristic**:
- Nó không tìm mọi lời gọi thông qua wrapper hoặc cấu hình ở file khác.
- Nó không tự báo thiếu thuộc tính `httpOnly` khi cấu hình kế thừa default.
- Một cookie theme/CSRF dùng cho JavaScript có thể cố ý `httpOnly:false`.
- `res` có thể được đặt tên khác, object literal được ghép động hoặc method gọi qua alias.
- Quyền truy cập cookie thực còn tùy browser và `Set-Cookie` runtime.

Lệnh minh họa khi rule đã lưu tại đường tương ứng:

```bash
semgrep scan \
  --config security/express-cookie-review.yml \
  --json --output semgrep-cookie.json .
```

### 21.3. CodeQL và dataflow

CodeQL có thể hỗ trợ phân tích ngôn ngữ/framework về:
- Vị trí gọi API cấp cookie.
- Đường dữ liệu từ configuration đến response.
- Nơi cookie/token bị ghi vào log.
- Tác động của wrappers và nhánh condition.
- Những lỗi liên quan authentication hoặc input/output có query phù hợp.

Nhưng không mặc định bộ query có sẵn **rule kiểm đủ Secure/HttpOnly/SameSite cho mọi framework/gateway**. Một ví dụ CLI tham khảo cho Java:

```bash
codeql database create ./codeql-java-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-java-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-cookie-review.sarif
```

Lệnh yêu cầu CodeQL CLI và build project phù hợp; **SARIF rỗng không chứng minh cookie an toàn** nếu query pack không có kiểm tra tương ứng hoặc code/config chưa được extract. Với config runtime ở reverse proxy, cần kiểm tầng deploy riêng.

## 22. Cách triage false positive, false negative và khoảng trống

### 22.1. False positive hoặc cảnh báo cần giảm mức

| Finding | Bằng chứng cần tìm | Kết luận có thể |
| --- | --- | --- |
| “Cookie without HttpOnly” | Cookie chỉ là theme và JavaScript cần đọc | Không tương đương lỗi lộ session; ghi lý do |
| “Cookie without Secure” | Cookie phát ở dev HTTP độc lập, không dùng ở staging/prod | Phân loại theo môi trường; không bỏ qua config prod |
| “No SameSite” | Browser đang áp default Lax | Vẫn nên cân nhắc khai báo tường minh; không gọi default là bảo vệ tuyệt đối |
| “SameSite=None” | Ứng dụng nhúng cross-site hợp lệ, có CSRF controls và browser tests | Có thể đúng theo use case; cần review chứ không tự là lỗ hổng |
| “HttpOnly present” | Header có `HttpOnly` | Chỉ chứng minh thuộc tính, **không** chứng minh không có XSS |
| “Secure in source” | Runtime response qua proxy thiếu `Secure` | Cảnh báo runtime có thể đúng; cần sửa tầng triển khai |

Một alert có thể **đúng cú pháp nhưng rủi ro thấp**. Đừng coi mọi trường hợp đó là false positive; cần viết rõ **rule đang phát hiện điều gì** và **phát biểu tác động có còn đúng không**.

### 22.2. False negative

DAST có thể bỏ sót cookie thiếu flags nếu:
- Chỉ crawl trang public, chưa login.
- Không quan sát response `302`/refresh hoặc logout cấp lại cookie.
- Session hết hạn khiến scanner chỉ thấy 401.
- Filter trong proxy không ghi một số response.
- Cookie được cấp ở subdomain/path khác.
- Tool/rule disabled hoặc version không hỗ trợ kiểm trường cần.
- Browser từ chối cookie trước khi tester kiểm hành vi nhưng scanner vẫn chỉ đọc header.

SAST có thể bỏ sót nếu:
- Cookie do CDN/gateway cấp.
- Runtime environment override source property.
- Cookie settings đến từ dynamic config.
- Rule không theo được wrapper hoặc source root sai.
- Source scan và bản deployment khác revision.

### 22.3. Các trạng thái kết luận nên phân biệt

- **Confirmed configuration weakness:** cookie nhạy cảm thực sự được cấp thiếu thuộc tính cần thiết theo policy trong bản triển khai.
- **Observed secure behavior in tested scenario:** browser thực thi hành vi mong đợi trong các điều kiện đã thử.
- **False positive with evidence:** rule/giả định về tính nhạy cảm hoặc đường code sai, có bằng chứng.
- **Inconclusive:** chưa biết cookie nào là session, thiếu login, policy hoặc browser test.
- **Not tested:** chưa chạy tình huống.
- **Coverage gap:** scanner không đến đúng response, role, browser hoặc deployment.

Không viết “cookie hoàn toàn an toàn” chỉ vì một lần đọc header không thấy cảnh báo.

## 23. Bài test mẫu cho cookie phiên trong staging

Giả sử:
- `https://staging.example.test` có login dùng cookie `__Host-session`.
- API `/api/me` trả identity test.
- Tài khoản `buyer-a-test` chỉ được truy cập tài nguyên của chính mình.
- Một route khác phát cookie `user-theme` không mang credential.

### 23.1. Ma trận kiểm tra

| Case | Thao tác | Kỳ vọng | Loại bằng chứng |
| --- | --- | --- | --- |
| C1 | Login HTTPS | `__Host-session` có `Secure` | `Set-Cookie` đã che |
| C2 | Login HTTPS | `__Host-session` có `HttpOnly` | Header/browser metadata |
| C3 | Login HTTPS | `__Host-session` có `SameSite=Lax` theo policy | Header + browser context |
| C4 | Script trang thử đọc `document.cookie` | Không có mã `__Host-session` | Browser test sau login |
| C5 | Same-origin `GET /api/me` | Cookie được gửi, identity đúng | Request + response đã lọc |
| C6 | Cross-site top-level GET trên browser test | Theo hành vi `Lax` và các điều kiện khác | Network tab, không chỉ UI |
| C7 | Cross-site POST từ site lab khác | Không tự gửi cookie explicit `Lax` theo quy tắc tương ứng | Browser request và CSRF policy |
| C8 | HTTP không an toàn tới host tương ứng | Không gửi Secure cookie | Browser request trong lab; không tắt HTTPS production |
| C9 | Logout theo API contract | Cookie/session được vô hiệu hóa đúng | `Set-Cookie` và server auth test |
| C10 | Login lại hoặc session renewal | Cookie mới vẫn có flags đúng | Header ở response cấp lại |
| C11 | Cookie `user-theme` không HttpOnly | Đánh giá theo mục đích dữ liệu, không tự gọi session leak | Triaged finding |
| C12 | Alice đọc object ngoài quyền | Bị chặn theo authorization | Test BOLA độc lập với cookie flags |

Các test C6–C8 phải được thực hiện **trong browser test và hai site được phép**; không dùng script HTTP tự gắn Cookie rồi suy ra browser gửi cùng cách. C12 là test phân quyền; cookie flags đúng không thay thế nó.

### 23.2. Những điều kiện có thể làm test thất bại mà không phải lỗ hổng

- Mã phiên đã hết hạn trước khi thử.
- Cookie chưa được set vì login chưa thành công.
- Browser không tin chứng chỉ HTTPS của staging.
- Feature flag hoặc proxy cấp cookie tên khác.
- DevTools đang lọc sai hostname/path.
- Cookie bị chặn theo chính sách third-party độc lập với SameSite.
- Test “cross-site” thực ra chỉ khác port hoặc subdomain same-site.
- API trả 403 do CSRF hoặc role, không phải vì cookie không được gửi.

Cần ghi **nguyên nhân** thay vì tự đổi expected result.

## 24. Đưa kiểm tra cookie vào CI/CD

Trong pipeline DevSecOps, nên kết hợp ba cấp:

1. **SAST/config checks trên PR:** phát hiện cấu hình rõ ràng không phù hợp, secret hardcoded, wrapper cấp cookie sai.
2. **Integration/browser tests:** xác nhận ứng dụng cấp cookie với flags đúng sau login/refresh/logout và JS không đọc được session cookie.
3. **DAST trên staging:** quan sát response thực qua proxy/gateway, kiểm cookie tại những route scanner thực sự tiếp cận, và triage findings.

```mermaid
flowchart TD
    P["Pull request / config change"] --> S["SAST: Semgrep/CodeQL + config review"]
    S --> I["Unit/integration: session cookie settings"]
    I --> B["Deploy HTTPS staging đúng revision"]
    B --> T["Browser test: Secure / HttpOnly / SameSite"]
    T --> Z["ZAP passive: Set-Cookie trên traffic đã thu"]
    Z --> R["Triage theo loại cookie và risk"]
    R --> F["Fix + re-test + evidence + coverage"]
```

### 24.1. Những failure phải được báo đúng

| Tình huống | Không được kết luận | Cách xử lý |
| --- | --- | --- |
| Scanner không login được | “Không có cookie issue” | **Auth coverage gap** |
| Test chạy trên HTTP local | “Prod Secure cookie không dùng được” | Kiểm HTTPS staging |
| Rule Semgrep không nạp | “Source code không có lỗi” | **Analysis incomplete** |
| Browser test thiếu site cross-site | “SameSite Strict được xác minh đầy đủ” | Bổ sung lab browser đúng site |
| ZAP có 0 alerts | “Không có CSRF/XSS” | Test riêng đúng lớp rủi ro |
| Cookie flags pass, BOLA test fail | “Ứng dụng an toàn vì cookie đúng” | Fix authorization độc lập |
| Staging chạy image cũ | “Bản sửa đã được xác minh” | Đồng bộ commit/image digest và test lại |

### 24.2. Policy CI mang tính mô tả

```yaml
# Pseudocode: KHÔNG phải schema thực thi của ZAP/GitHub Actions.
browser_cookie_security:
  pull_request:
    run:
      - sast_cookie_configuration_review
      - integration_tests_for_session_cookie
    require:
      - scanner_completed_expected_scope
      - cookie_contract_tests_pass

  staging:
    preconditions:
      - approved_https_host
      - correct_deployment_revision
      - test_accounts_only
      - browser_with_known_cookie_policy
    tests:
      - session_cookie_secure
      - session_cookie_httponly
      - session_cookie_explicit_samesite
      - login_refresh_logout_cookie_coverage
      - cross_site_scenario_if_applicable
      - authorized_session_healthcheck
    dast:
      mode: approved_passive_checks
      require_redacted_set_cookie_evidence: true
    always:
      - remove_session_artifacts
      - revoke_test_sessions_where_supported
      - clear_test_browser_context

  triage:
    distinguish:
      - confirmed_configuration_issue
      - harmless_non_session_cookie
      - false_positive_with_evidence
      - inconclusive_or_untested
```

Các tên trường là **yêu cầu thiết kế**, không phải option có sẵn trong ZAP. Cần chuyển thành những job, browser tests và scanner policies thực tế, xác minh rằng cleanup và giới hạn được thi hành.

### 24.3. Artifact và bí mật

Không upload raw HAR, ZAP session file hoặc log chứa `Cookie`/`Set-Cookie` chưa che. Chỉ nên lưu:
- Tên cookie và thuộc tính (không có giá trị).
- Host/path, HTTPS và thời điểm thực thi.
- Browser/phiên bản, trạng thái third-party cookie nếu liên quan.
- Principal alias, không ghi mã phiên.
- Source commit/deployment image digest và ZAP/scan policy.
- Kết quả expected/actual và giới hạn kiểm thử.
- Liên kết tới test fixture/an toàn, không chứa credential.

## 25. Tình huống tự luyện

### Tình huống A — Session cookie có HttpOnly nhưng XSS vẫn gọi API

Một trang có XSS trong cùng origin. Cookie phiên có `HttpOnly` nhưng script vẫn gọi `fetch("/api/me")` và nhận dữ liệu.

**Phân tích:** Không mâu thuẫn. `HttpOnly` ngăn script đọc **giá trị cookie** qua API cookie nhưng browser vẫn có thể gửi cookie cùng request. Sửa XSS và kiểm phân quyền; không hạ cờ `HttpOnly`.

### Tình huống B — DAST báo session thiếu Secure sau reverse proxy

File cấu hình source đặt `secure=true`; response login thật qua gateway thiếu `Secure`.

**Phân tích:** Cần xác định lớp phát cookie, TLS termination, forwarding header và cookie bị ghi đè ở proxy. DAST runtime có bằng chứng đáng xem; không đóng false positive chỉ vì source đúng.

### Tình huống C — SPA khác subdomain, developer đổi SameSite=None

Frontend `app.example.test` gọi API `api.example.test`. Developer cho rằng cross-origin luôn là cross-site và đổi session sang `None`.

**Phân tích:** Hai host HTTPS có thể **same-site nhưng cross-origin**. Kiểm CORS, `credentials`, `Domain`/`Path` và policy API trước; không vội mở rộng SameSite khi không cần.

### Tình huống D — Cookie `SameSite=Lax` nhưng GET xóa dữ liệu

User nhấp link từ site khác tới `GET /delete-account`, server xử lý xóa.

**Phân tích:** `Lax` có thể gửi cookie trong top-level cross-site GET. Thiết kế GET có side effect không phù hợp; sửa phương thức/CSRF/business authorization.

### Tình huống E — Dấu `Strict` làm deep link từ email đăng nhập lại

Người dùng đã có session, nhấn link từ email bên ngoài và thấy trang login ở lần điều hướng đầu.

**Phân tích:** Cần kiểm `SameSite=Strict` có chặn cookie trong cross-site navigation không, và workflow app xử lý ra sao. Lựa chọn Strict/Lax theo threat model và user flow, không đổi toàn bộ sang None.

### Tình huống F — `SameSite=None` bị browser từ chối

`Set-Cookie` có `SameSite=None` mà thiếu `Secure`.

**Phân tích:** Nhiều browser hiện đại từ chối cookie kiểu này. Cần dùng HTTPS và `Secure` khi thật sự cần None; xét thêm third-party cookie restrictions.

### Tình huống G — Cookie Path=/api được coi là ranh giới bảo mật

Hai ứng dụng cùng host dựa vào Path khác nhau để tách phiên.

**Phân tích:** `Path` chỉ là scope gửi cookie, không phải biện pháp cô lập tin cậy. Cần tách ứng dụng/host, bảo vệ session và kiểm quyền server-side.

### Tình huống H — ZAP cảnh báo cookie giao diện không HttpOnly

Cookie `theme=dark` được JavaScript đọc theo thiết kế, không mang phiên.

**Phân tích:** Xác minh loại cookie. Alert về cờ có thể đúng nhưng không có nghĩa lộ session. Ghi mức rủi ro theo dữ liệu, không tắt toàn bộ rule.

### Tình huống I — Cookie có tên __Host-session nhưng Domain=example.test

Response có `Set-Cookie: __Host-session=...; Domain=example.test; Path=/; Secure`.

**Phân tích:** Sai quy tắc `__Host-` trên những browser hỗ trợ prefix; cookie có thể bị từ chối. Bỏ Domain hoặc chọn cách đặt tên/kiến trúc khác; kiểm browser thật.

### Tình huống J — Browser DevTools thấy mã phiên

Tester thấy cookie HttpOnly trong DevTools và kết luận HttpOnly không hoạt động.

**Phân tích:** DevTools có quyền khác với JavaScript trang. Kiểm `Set-Cookie` và `document.cookie` trong site test; đừng đăng mã phiên vào issue.

### Tình huống K — Session logout nhưng cookie cũ vẫn dùng được

Ứng dụng xóa cookie ở browser nhưng session server chưa bị vô hiệu hóa, request với mã phiên cũ vẫn được chấp nhận.

**Phân tích:** Vấn đề session lifecycle/revocation; Secure/HttpOnly/SameSite không tự sửa. Cần server invalidation và test sau logout.

### Tình huống L — DAST dùng Python requests để “kiểm SameSite”

Script gửi header Cookie thủ công trên request cross-site giả định và thấy API nhận.

**Phân tích:** HTTP client thư viện có thể không áp SameSite như browser. Muốn kiểm SameSite phải dùng browser và site context thật; API nhận cookie do client gửi không chứng minh browser sẽ tự gửi trong tình huống đó.

### Tình huống M — GET admin qua subdomain bị xem là cross-site

App và subdomain quản trị dùng cùng registrable domain và HTTPS; nhóm test tin `SameSite=Strict` sẽ ngăn mọi request giữa chúng.

**Phân tích:** Chúng có thể **same-site** dù cross-origin. Cần phân quyền, CSRF/Origin policy và host isolation phù hợp. SameSite không tự phân tách các subdomain tin cậy và không tin cậy.

### Tình huống N — Login POST thất bại khi chuyển từ IdP về app

SSO callback nhận POST từ site khác, cookie trạng thái có `Lax` hoặc `Strict` và không được gửi như dự kiến.

**Phân tích:** Xác định protocol flow, callback method, cookie cần dùng và chống CSRF/OIDC state/nonce. Điều chỉnh cookie **cụ thể** và test browser; không tắt toàn bộ xác minh OAuth.

### Tình huống O — SameSite không khai báo nhưng scan “sạch”

Một browser hiện đại mặc định Lax, nhưng Set-Cookie không có `SameSite` tường minh.

**Phân tích:** Mặc định phụ thuộc browser/phiên bản và có thể có ngoại lệ. Nếu policy yêu cầu khai báo rõ, đây vẫn là cấu hình cần sửa. Không dùng default để chứng minh hành vi trên mọi client.

## 26. Checklist kiểm thử và khắc phục

### Nhận diện cookie

- [ ] Xác định cookie nào mang **session/token xác thực**; phân biệt cookie theme/CSRF/analytics.
- [ ] Tìm mọi nơi tạo hoặc cập nhật cookie: login, refresh, logout, redirect, SSO, gateway.
- [ ] Ghi tên cookie, `Domain`, `Path`, expiry và quy tắc prefix.
- [ ] Bảo đảm kiểm tra đúng staging HTTPS, đúng artifact/commit và browser được hỗ trợ.
- [ ] Không lưu giá trị cookie thật trong report, HAR hoặc ticket.

### `Secure`

- [ ] Session cookie được cấp với `Secure` trên HTTPS runtime.
- [ ] Browser không gửi Secure cookie qua HTTP không an toàn trong môi trường lab.
- [ ] TLS termination và forwarding headers được cấu hình chỉ tin proxy phù hợp.
- [ ] Không để dev HTTP config làm yếu production.
- [ ] Có HTTPS/HSTS policy thích hợp nhưng không xem HSTS thay Secure.

### `HttpOnly`

- [ ] Session cookie có `HttpOnly`.
- [ ] JavaScript trang test không đọc được cookie đó qua `document.cookie`.
- [ ] Hiểu rằng browser vẫn có thể gửi HttpOnly cookie trong request hợp lệ.
- [ ] Có phòng vệ XSS riêng, không dựa vào HttpOnly để kết luận hết XSS.
- [ ] Cookie do JS cần đọc được đánh giá theo dữ liệu và chính sách.

### `SameSite`

- [ ] Có quyết định rõ giữa `Strict`, `Lax` và `None` theo luồng thực.
- [ ] Nếu dùng `None`, có `Secure` và kiểm third-party cookie behavior.
- [ ] Test phân biệt **same-site** và **same-origin**; không dùng khác port làm khác site.
- [ ] Có browser test top-level GET/POST hoặc subresource phù hợp scope.
- [ ] Không dựa vào browser default Lax mà thiếu chính sách tường minh.
- [ ] Không xem SameSite thay CSRF, Origin check hoặc authorization.
- [ ] Kiểm SSO/OIDC, deep link và embedded app nếu thuộc luồng sản phẩm.

### SAST, DAST và CI/CD

- [ ] Semgrep/CodeQL tìm được chỗ cấp cookie và config đáng review trong code phù hợp.
- [ ] ZAP quan sát được **`Set-Cookie` sau đăng nhập** trên đúng response, không chỉ trang public.
- [ ] Không đồng nhất “0 alerts” với session/CSRF/XSS/BOLA an toàn.
- [ ] Findings được triage theo độ nhạy cảm của cookie và bằng chứng runtime.
- [ ] Có regression tests cho login/renewal/logout và browser cookie flags.
- [ ] Có trạng thái **confirmed, false positive, inconclusive, not tested** và ghi coverage gaps.
- [ ] Có redaction, giới hạn quyền xem và xóa artifacts/credentials sau kiểm thử.
- [ ] Kết quả SAST và DAST được đối chiếu đúng phiên bản mã và deployment.

### Ghi nhớ

- **`Secure`**: giới hạn cookie trên kết nối an toàn; **không mã hóa cookie trong storage/log** và không thay authentication.
- **`HttpOnly`**: ngăn JavaScript của trang đọc giá trị cookie; **không ngăn JavaScript gửi request có cookie**.
- **`SameSite=Strict`** hạn chế mạnh cross-site; **`Lax`** cho một số điều hướng top-level safe method; **`None`** cho phép bối cảnh cross-site theo thuộc tính này nhưng cần `Secure` và còn phụ thuộc chính sách browser.
- **Same-site không đồng nghĩa same-origin**. Hai subdomain có thể same-site dù cross-origin và còn chịu CORS/Domain/Path.
- **CSRF, XSS, session lifecycle và authorization** là các vấn đề riêng, không được đánh dấu “đã giải quyết” chỉ vì cookie có đủ ba cờ.
- **SAST** giúp tìm mã/config cấp cookie; **DAST/ZAP và browser tests** cho bằng chứng header/runtime và hành vi trong ngữ cảnh thật.
- **Kiểm thử đáng tin** phải xác định cookie nhạy cảm, dùng staging được phép, không lộ mã phiên, kiểm đúng browser và ghi rõ giới hạn kết luận.
