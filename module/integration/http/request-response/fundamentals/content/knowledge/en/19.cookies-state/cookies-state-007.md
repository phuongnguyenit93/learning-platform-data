# HttpOnly và phạm vi hạn chế truy cập từ mã trình duyệt

Ứng dụng web thường dùng một cookie chứa **session identifier (SID)** để nhận diện phiên đăng nhập. Nếu mã JavaScript chạy trong trang đọc được SID, một lỗ hổng XSS có thể khiến giá trị này bị lấy ra và tái sử dụng ở nơi khác. Thuộc tính **`HttpOnly`** trong response `Set-Cookie` giúp giảm rủi ro đó: trình duyệt được yêu cầu **không cung cấp cookie này cho các API truy cập cookie bằng mã phía trang**, điển hình là `document.cookie`.

Tuy nhiên, **HttpOnly không có nghĩa browser ngừng gửi cookie trong HTTP requests**. Khi người dùng thực hiện một request đủ điều kiện, browser vẫn có thể đính kèm `Cookie: __Host-sid=...`, kể cả khi request xuất phát từ `fetch()` hoặc `XMLHttpRequest`. Đây chính là cách backend tiếp tục nhận diện người dùng mà không cần frontend JavaScript biết SID.

Ví dụ khi server xử lý thành công việc đăng nhập:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-random-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

Khi browser gọi trang account qua HTTPS, request có thể mang:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-random-session-id

```

Ở cùng trang, việc chạy `document.cookie` **không được trả về `__Host-sid` này**, nhưng browser vẫn có thể gửi nó qua network. Server phải kiểm chứng SID với session store hoặc token validation, sau đó xác định caller có quyền truy cập tài nguyên. **Không có cách viết `HttpOnly` nào tự biến cookie thành credential hợp lệ, mã hóa cookie trên ổ đĩa hoặc sửa lỗi XSS.**

Bài thuộc chương **Cookie và trạng thái** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Theo phạm vi module, ta đọc trọn hành trình HTTP request–response qua URL, method, status code, headers, body, các phiên bản giao thức và kết nối; đồng thời phân tích cache, redirect, content negotiation và lỗi truyền tải. Trọng tâm riêng ở đây là **HttpOnly chặn những kiểu truy cập nào từ mã chạy trong trình duyệt, không chặn những kiểu nào và cách kết hợp nó với các cơ chế bảo mật khác**.

Sau khi học, bạn có thể:

1. Phân biệt `Set-Cookie: ...; HttpOnly` ở **response** với `Cookie: name=value` ở **request**.
2. Giải thích tại sao `document.cookie` và các API cookie phía trang không hiển thị cookie HttpOnly, trong khi browser vẫn gửi nó qua HTTP request phù hợp.
3. Phân biệt **HttpOnly, Secure, SameSite, Domain, Path, Max-Age/Expires, prefix `__Host-`** và chính sách CORS/Fetch credentials.
4. Nhận ra ranh giới bảo vệ của HttpOnly đối với XSS: **hạn chế đọc SID trực tiếp**, không tự ngăn script độc hại gửi request hoặc đọc response cùng origin.
5. Thiết kế luồng login/logout với cookie được server phát, rotation/revocation và xác minh quyền phía backend.
6. Xử lý trường hợp SPA gọi API khác origin, CORS, redirect/SSO, proxy/cache và third-party cookie policy.
7. Thực hành kiểm tra cookie trong DevTools, cURL, Java 11+ `HttpClient` và Jakarta Servlet.
8. Chẩn đoán các lỗi “cookie không thấy trong JavaScript”, “cookie không đi theo fetch”, `401`/`403` hoặc sự cố transport mà không đánh đồng nguyên nhân.

## 1. HttpOnly là cookie attribute của Set-Cookie

Server gửi:

```http
Set-Cookie: sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Trong chuỗi này:

| Phần | Vai trò |
|---|---|
| `sid=opaque-id` | Cặp **name=value** của cookie |
| `Path=/` | Phạm vi request path đủ điều kiện |
| `Secure` | Giới hạn gửi trên kênh mà user agent coi an toàn |
| **`HttpOnly`** | Yêu cầu user agent không tiết lộ cookie qua các API truy cập cookie phi-HTTP từ mã trang |
| `SameSite=Lax` | Hạn chế theo site context của request |

`HttpOnly` là một **flag**: cú pháp chuẩn dùng **`HttpOnly`** chứ không phải một trường JSON boolean. Ví dụ `HttpOnly=false` **không phải cách chuẩn để tắt flag**; một số parser vẫn xem thuộc tính có mặt là HttpOnly. Muốn tạo cookie không HttpOnly, server không đưa attribute này vào Set-Cookie, nhưng **không làm vậy với session credential chỉ vì frontend muốn đọc nó**.

### 1.1. HttpOnly không xuất hiện trong Cookie request

Request:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: sid=opaque-id

```

Browser **không gửi `HttpOnly`, `Secure`, `Path`, `Domain` hoặc `SameSite`** như thuộc tính trong request Cookie header. Những thông tin này được dùng ở cookie jar trước khi tạo request.

Server nhìn thấy `Cookie: sid=opaque-id` **không thể biết chỉ từ header ấy cookie có HttpOnly hay không**. Nó cần xác minh SID bằng logic server và cấu hình cookie do chính ứng dụng quản lý.

### 1.2. Không gộp nhiều Set-Cookie fields

Đúng:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Lax
```

Không dùng:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; HttpOnly, locale=vi; Path=/
```

`Set-Cookie` không phải một header danh sách được phép gộp tùy ý bằng dấu phẩy. Thuộc tính `Expires=Wed, 09 Jun 2027 10:18:14 GMT` còn có dấu phẩy trong ngày.

## 2. Browser cookie jar và phạm vi “mã trình duyệt”

Để hiểu HttpOnly, cần tách ba vai trò:

- **User agent/browser cookie jar**: lưu name/value cùng Domain, Path, expiry, Secure, HttpOnly, SameSite và các thông tin liên quan.
- **Mã JavaScript phía trang**: chạy trong ngữ cảnh origin, có thể đọc cookie **không HttpOnly** qua API được phép, nhưng không được đọc cookie HttpOnly qua các API cookie thông thường.
- **HTTP network stack/server**: browser tự chọn cookie phù hợp cho request; server nhận `Cookie` và xác minh credential.

```mermaid
flowchart TD
    S["Response Set-Cookie: sid=...; HttpOnly"] --> J["Cookie jar của browser"]
    J --> R{"API truy cập cookie từ script?"}
    R -->|"document.cookie / Cookie Store API"| X["Không cung cấp sid HttpOnly"]
    J --> Q{"HTTP request đủ điều kiện?"}
    Q -->|Có| H["Gửi Cookie: sid=... tới server"]
    Q -->|Không| N["Không gửi cookie"]
    H --> V["Server xác minh SID và quyền"]
```

**HttpOnly hạn chế cách đọc/ghi cookie từ API phi-HTTP, không cấm user agent sử dụng cookie trong HTTP requests.** Khi một request `fetch("/account")` được gọi từ script cùng origin, browser vẫn có thể đính kèm session cookie HttpOnly theo credentials mode và các chính sách khác.

### 2.1. “Mã trình duyệt” là mã ở đâu?

Trong bài này, “mã trình duyệt” chủ yếu là JavaScript chạy trong **document/window/worker** theo web platform APIs như `document.cookie` hoặc Cookie Store API khi có hỗ trợ. HttpOnly **không phải cơ chế bảo vệ bí mật tuyệt đối khỏi mọi phần mềm trên máy**:

- **DevTools** của người dùng có thể hiển thị thông tin cookie để debug (cần bảo vệ màn hình/log).
- **Browser extensions có quyền phù hợp**, các công cụ kiểm thử hoặc phần mềm độc hại trên thiết bị có thể có năng lực khác với script trang.
- **Server, CDN hoặc reverse proxy nhận HTTP request** có thể thấy Cookie header sau khi kết nối TLS được giải mã tại endpoint của họ.
- **Client phi trình duyệt**, như cURL hoặc chương trình Java, không nhất thiết áp dụng y hệt chính sách HttpOnly.

Không mô tả HttpOnly là “cookie hoàn toàn không ai xem được” hoặc “đã mã hóa trong browser”.

## 3. document.cookie: chỉ thấy cookie có thể truy cập từ script

Giả sử browser lưu hai cookie ở cùng host/path:

```http
Set-Cookie: theme=dark; Path=/; Secure; SameSite=Lax
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

JavaScript trên một trang hợp lệ có thể thực hiện:

```javascript
console.log(document.cookie);
// Có thể thấy "theme=dark"
// Không được thấy "__Host-sid=opaque-id" do HttpOnly.
```

Điểm cần nhớ:

1. `document.cookie` thường trả **chuỗi các cặp name=value** mà script được phép thấy, không trả một object chứa Domain/Path/expiry.
2. Nếu có nhiều cookie không HttpOnly cùng scope, chuỗi có thể chứa nhiều cặp; không dựa vào thứ tự để xác thực.
3. Script **không thấy cookie HttpOnly** không đồng nghĩa browser không lưu cookie.
4. Kết quả còn phụ thuộc **document host/path, sandbox, browser privacy policy và permission**; không có quy tắc rằng `document.cookie` luôn thấy mọi cookie không HttpOnly trong toàn domain.
5. `document.cookie` là API **đồng bộ**; đọc/ghi lặp nhiều lần có chi phí, không nên lạm dụng trong ứng dụng lớn.

### 3.1. document.cookie không phải công cụ debug session cookie

Một lỗi rất thường gặp là:

```javascript
const hasSession = document.cookie.includes("sid=");
if (!hasSession) {
  console.log("Chưa login");
}
```

Logic này sai cho session cookie **HttpOnly**: frontend không thấy SID ngay cả khi người dùng đã xác thực. Chưa kể chỉ có một chuỗi cookie `sid=...` cũng không chứng minh session server hợp lệ.

**Thiết kế đúng hơn:** frontend gọi endpoint đã xác thực như `GET /api/me`, backend xác minh session, trả `200` kèm dữ liệu tối thiểu hoặc `401` nếu cần đăng nhập. Frontend lấy **trạng thái ứng dụng từ response được kiểm chứng**, không đọc trực tiếp credential.

### 3.2. Giá trị cookie không HttpOnly vẫn không được tin cậy

Ví dụ `theme=dark` hoặc `locale=vi` có thể cho JavaScript xem/sửa nếu phù hợp. Backend vẫn phải validate dữ liệu, không dùng `Cookie: role=admin` làm căn cứ cấp quyền. HttpOnly là lớp bảo vệ bí mật đối với credential; không phải một hệ thống type-safety hay trust model cho mọi cookie.

## 4. JavaScript có thể đặt cookie không HttpOnly, không thể tự tạo HttpOnly bằng document.cookie

Một preference không nhạy cảm có thể được script đặt:

```javascript
document.cookie = "theme=dark; Path=/; Secure; SameSite=Lax";
console.log(document.cookie);
```

Nhưng ví dụ sau **không phải phương thức tin cậy để tạo cookie HttpOnly**:

```javascript
document.cookie =
  "__Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax";
```

Browser tuân thủ không cho API phi-HTTP của script **thiết lập thuộc tính HttpOnly**. Tùy quy tắc và những thuộc tính khác, thao tác có thể bị bỏ qua hoặc không tạo được cookie như mong muốn. **Đừng dùng `document.cookie` để phát SID đăng nhập hoặc lách việc đặt HttpOnly.**

### 4.1. Muốn HttpOnly: để server phát Set-Cookie

Ví dụ sau khi backend xác thực thông tin đăng nhập:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-sid=random-session-reference; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"authenticated":true}
```

Frontend có thể đọc body `{"authenticated":true}` và tiến hành giao diện, **không cần biết giá trị SID**. Backend trả trạng thái phù hợp, nhưng frontend vẫn phải xử lý mất phiên hoặc hết quyền ở các request sau.

### 4.2. Script cũng không được xóa HttpOnly cookie tùy ý qua cookie API

Việc gán `document.cookie = "sid=; Max-Age=0; Path=/"` **không được xem là cơ chế logout đáng tin cậy cho một SID HttpOnly**. Theo quy tắc cookie store, thao tác từ API phi-HTTP bị hạn chế đối với HttpOnly cookie hiện có. Cách đúng là gọi endpoint logout; server thu hồi session và phát **Set-Cookie hết hạn** với scope phù hợp.

Một script có thể tạo **cookie khác cùng tên ở Path/Domain khác** nếu chính sách cho phép, gây ambiguity; vì vậy backend không được dựa vào thứ tự các cặp trùng tên để chọn SID.

## 5. Cookie Store API và Service Worker có vượt được HttpOnly không?

Một số trình duyệt hỗ trợ **Cookie Store API** với các thao tác không đồng bộ như `cookieStore.get()` hoặc `cookieStore.getAll()` trong những ngữ cảnh được phép. API này không phải “đường tắt” để đọc HttpOnly credentials:

```javascript
// Chỉ để minh họa browser có hỗ trợ Cookie Store API.
if ("cookieStore" in self) {
  const c = await cookieStore.get("theme");
  console.log(c?.value); // Preference có thể đọc được.

  const sid = await cookieStore.get("__Host-sid");
  console.log(sid); // Không tiết lộ cookie HttpOnly.
}
```

Những đặc tính quan trọng:

- Cookie Store API vẫn phải tôn trọng **HttpOnly** và origin/scope restrictions.
- Khả năng hỗ trợ và API availability khác nhau theo browser/version và ngữ cảnh bảo mật; không dùng code trên để phán đoán mọi trình duyệt.
- **Service Worker** không tự được phép đọc HttpOnly qua cookie APIs chỉ vì nó intercept fetch.
- Worker có thể khởi tạo HTTP requests; browser vẫn có thể gắn cookie HttpOnly theo chính sách fetch credentials/URL.
- Một script/worker chạy trong origin có thể đọc response của một endpoint cùng origin theo web security model; **HttpOnly không tự ngăn việc truy cập dữ liệu qua API có quyền**.

### 5.1. Kiểm thử API phải dựa trên capability detection

Đừng giả định `cookieStore` có mặt trên mọi browser. Mục tiêu phổ biến của ứng dụng session vẫn là **để backend sở hữu SID và cung cấp API trạng thái xác thực**, thay vì phụ thuộc vào khả năng đọc cookie ở frontend.

## 6. HttpOnly vẫn đi theo fetch và XMLHttpRequest phù hợp

Một trang `https://app.example.com` có thể gọi:

```javascript
const response = await fetch("/api/me", {
  method: "GET",
  credentials: "same-origin",
  headers: { Accept: "application/json" }
});

if (response.status === 401) {
  // Chuyển sang đăng nhập hoặc refresh auth state theo hợp đồng.
} else if (response.ok) {
  const me = await response.json();
  console.log(me.displayName);
}
```

Nếu cookie host/path/scheme/site/policy đều phù hợp, browser **có thể gửi HttpOnly cookie** trong request:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Accept: application/json
Cookie: __Host-sid=opaque-id

```

`HttpOnly` không chặn gửi request có cookie này. Nó chỉ ngăn script **đọc trực tiếp SID từ cookie store**.

### 6.1. Fetch credentials modes có ý nghĩa gì?

| `fetch` mode | Ý nghĩa thực hành |
|---|---|
| `credentials: "same-origin"` | Mặc định thông thường: credentials cho requests same-origin |
| `credentials: "include"` | Xem xét credentials cả trong requests cross-origin |
| `credentials: "omit"` | Không dùng credentials theo mode; không xử lý response credentials theo quy tắc tương ứng |

Khi frontend gọi API khác origin, ví dụ `https://api.example.com`, default mode `same-origin` có thể khiến cookie **không được gửi** dù nó tồn tại và có HttpOnly. Nếu đặt `credentials: "include"`, browser **vẫn kiểm tra** Domain/Path, Secure, SameSite, expiry, partition, third-party policy, không bỏ qua bất kỳ điều kiện nào.

### 6.2. XMLHttpRequest

Với `XMLHttpRequest`, request cùng origin có thể mang cookie phù hợp. Đối với cross-origin XHR, thường phải đặt `xhr.withCredentials = true` **trước khi gửi** và server phải cấu hình CORS phù hợp.

`HttpOnly` không phân biệt request do nút bấm trình duyệt hay do fetch/XHR tạo ra nếu chúng có cùng điều kiện gửi credential.

## 7. Set-Cookie là forbidden response-header name trong browser Fetch

Một frontend developer có thể thử:

```javascript
const response = await fetch("/api/me", {
  credentials: "same-origin"
});

console.log(response.headers.get("Set-Cookie"));
// Trong browser Fetch thường là null.
```

`Set-Cookie` được **lọc khỏi Response.headers cung cấp cho frontend script** theo Fetch. Đây là cơ chế bảo vệ độc lập với việc cookie có HttpOnly hay không.

**Rất quan trọng:** `null` **không chứng minh response không có Set-Cookie hoặc browser chưa xử lý cookie**. Trình duyệt có thể nhận Set-Cookie từ response, cập nhật cookie jar và gửi cookie ở request tiếp theo mà JS không đọc được response header này.

### 7.1. Hai hạn chế khác nhau

| Hạn chế | Nội dung không thể đọc trực tiếp từ script |
|---|---|
| **HttpOnly cookie flag** | **Giá trị cookie** qua `document.cookie`/Cookie Store API |
| **Fetch forbidden response-header name** | **Response Set-Cookie header** qua `Response.headers.get`, kể cả cookie không có HttpOnly |

Đừng nhầm `HttpOnly` chính là lý do duy nhất khiến `response.headers.get("Set-Cookie")` trả null. Nó bị lọc vì **tên response header**.

### 7.2. Không tự đặt Cookie request header trong browser Fetch

Trong browser, `Cookie` là forbidden request-header name do user agent quản lý. Mã frontend thông thường không thể đáng tin cậy làm:

```javascript
// Không phải cách đúng để gửi session cookie qua browser Fetch:
fetch("/api/me", {
  headers: { Cookie: "__Host-sid=opaque-id" }
});
```

Cách đúng là để cookie jar và `credentials` mode điều khiển Cookie header, đồng thời server giữ credential trong HttpOnly cookie nếu phù hợp.

## 8. Minh họa toàn bộ vòng đời login với HttpOnly

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Browser (JS + cookie jar)
    participant A as Backend app.example.com
    participant D as Session store
    U->>B: Nhập thông tin đăng nhập
    B->>A: POST /login với credentials
    A->>D: Xác thực và tạo SID ngẫu nhiên
    D-->>A: Session hợp lệ
    A-->>B: 303 Set-Cookie: sid=...; HttpOnly; Secure
    Note over B: JS không đọc SID bằng document.cookie
    B->>A: GET /account + Cookie sid nếu đủ điều kiện
    A->>D: Tra SID + xác minh quyền
    D-->>A: Identity và session state
    A-->>B: 200 Account page
    B->>A: fetch GET /api/me + Cookie sid
    A->>D: Kiểm tra SID và quyền
    A-->>B: 200 JSON profile
    Note over B: JS đọc JSON được phép, không đọc trực tiếp SID
```

Trong mô hình này, backend nên:

1. Sinh SID khó đoán với bộ sinh ngẫu nhiên mật mã.
2. Phát Set-Cookie có `HttpOnly`, `Secure`, `SameSite` và scope phù hợp.
3. Rotate/regenerate SID sau login hoặc chuyển đặc quyền.
4. Quản lý idle/absolute timeout, revocation/logout.
5. Xác minh SID và authorization trên mỗi protected request.
6. Không log giá trị Cookie/Set-Cookie chứa credential.
7. Không cung cấp endpoint JSON chỉ trả lại SID “để frontend dùng cho tiện”; như vậy sẽ đánh bại mục đích hạn chế lộ token.

## 9. HttpOnly có ích với XSS, nhưng không chữa được XSS

Một lỗ hổng **Cross-Site Scripting (XSS)** cho phép mã không đáng tin chạy trong origin của ứng dụng. Nếu SID nằm trong cookie **không HttpOnly**, script độc hại có thể cố đọc qua `document.cookie` rồi gửi giá trị ra ngoài.

Khi cookie có HttpOnly, việc đọc SID trực tiếp bằng các cookie API của script bị ngăn theo browser policy. Đây là **biện pháp giảm thiểu hậu quả** của một số kiểu tấn công, không phải loại bỏ lỗ hổng XSS.

### 9.1. XSS vẫn có thể sử dụng ambient credentials

Nếu script độc hại đang chạy cùng origin:

- Nó có thể gọi `fetch("/api/me")` hoặc một endpoint thay đổi trạng thái.
- Browser có thể tự đính kèm HttpOnly SID vào request.
- Script có thể đọc **response body** của cùng-origin API nếu web security model cho phép.
- Nó có thể tác động lên DOM, đọc dữ liệu hiển thị, gửi yêu cầu giả mạo và làm hỏng nghiệp vụ.

**HttpOnly ngăn lấy SID theo một đường trực tiếp, không ngăn “session riding” qua các API được browser gọi thay mặt user.**

### 9.2. XSS có thể lấy thông tin nhạy cảm mà không cần SID

Ví dụ ứng dụng có API:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"userId":"u42","email":"demo@example.com"}
```

Nếu XSS chạy trong origin và API cho phép caller đọc response, script có thể đọc nội dung JSON. HttpOnly không tự bảo vệ dữ liệu trả về qua API. Vì vậy còn cần **output encoding, sanitization theo context, CSP, tránh DOM injection và kiểm soát quyền**.

### 9.3. HttpOnly không làm browser extension hay malware biến mất

Một extension có quyền cookie đặc biệt, malware trên host hoặc server bị chiếm có thể có kênh tiếp cận dữ liệu khác; đừng biến HttpOnly thành lời hứa “không thể đánh cắp session”. Kết hợp quản lý credential vòng đời ngắn, rotate/revoke, HTTPS và theo dõi hành vi bất thường.

## 10. HttpOnly không ngăn CSRF hoặc bảo đảm ý định người dùng

**Cross-Site Request Forgery (CSRF)** dựa trên việc browser có thể tự gửi credentials được lưu khi một request phù hợp xuất hiện. Kẻ tấn công **không nhất thiết phải biết SID**. Vì vậy HttpOnly **không phải CSRF token**.

Các lớp phòng vệ:

- Giữ các method safe như **GET/HEAD** không thực hiện thao tác ghi do người dùng yêu cầu.
- Dùng **CSRF token** hoặc kiểm soát tương đương theo threat model khi sử dụng cookie-based authentication.
- Chọn `SameSite=Lax`/`Strict`/`None` đúng cho từng flow; không coi SameSite thay toàn bộ CSRF defense.
- Kiểm tra `Origin`/`Referer` và Fetch Metadata headers (`Sec-Fetch-Site`...) khi phù hợp.
- Xác minh authorization với từng resource và operation.
- Phòng XSS vì một script đã chạy cùng origin có thể phá nhiều lớp chống CSRF dựa trên origin.

### 10.1. GET không được hủy đơn chỉ vì có cookie HttpOnly

Anti-pattern:

```http
GET /orders/42/cancel HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

Nếu GET này thực sự hủy đơn, thao tác đã vi phạm **safe semantics** của GET. Một số top-level cross-site navigations có thể mang cookie `SameSite=Lax`. HttpOnly không kiểm tra request có được user cố ý kích hoạt không.

### 10.2. CORS không thay CSRF

CORS chủ yếu chi phối việc mã ở một origin được phép đọc response/có thể thực hiện những cross-origin requests theo Fetch như thế nào. Nó **không phải một hệ thống phân quyền user** và không loại bỏ mọi khả năng gây cross-site request. Với các thao tác dùng cookie, vẫn cần CSRF/authz controls.


## 11. HttpOnly, Secure, SameSite và các thuộc tính khác là những trục độc lập

Cấu hình session cookie thường gặp:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Mỗi attribute giải quyết một câu hỏi khác nhau:

| Cơ chế/thuộc tính | Câu hỏi chính | Không tự giải quyết |
|---|---|---|
| **`HttpOnly`** | Script phía trang có đọc cookie qua cookie APIs được không? | Không ngăn script gửi request hay đọc response same-origin |
| **`Secure`** | User agent có gửi cookie qua kết nối không an toàn không? | Không hạn chế JavaScript nếu thiếu HttpOnly |
| **`SameSite=Strict`** | Giới hạn cookie theo site context nghiêm ngặt? | Không xác thực user hoặc thay CSRF token |
| **`SameSite=Lax`** | Có cho phép một số top-level cross-site navigations? | Không ngăn tất cả cross-site GET |
| **`SameSite=None; Secure`** | Có thể xét gửi trong cross-site contexts? | Browser privacy/third-party policies vẫn có thể chặn |
| **`Domain`/host-only** | Host nào đủ điều kiện nhận cookie? | Không thay trust/authorization |
| **`Path`** | Request path nào khớp? | Không là security boundary giữa endpoint |
| **`Max-Age`/`Expires`** | Cookie tồn tại bao lâu trong jar? | Không thay server session timeout/revocation |
| **`Partitioned`** | Cookie có thêm khóa phân vùng theo top-level site? | Không bỏ Domain/Path hoặc CORS |
| **`__Host-` prefix** | Có yêu cầu Secure, Path=/, không có Domain? | Không bắt buộc HttpOnly nếu tên chỉ dùng __Host- |
| **HTTPS/TLS** | Dữ liệu trên kết nối có được mã hóa/xác thực endpoint? | Không tự quyết định cookie HttpOnly hoặc quyền |
| **CORS/Fetch credentials** | Browser xử lý credentials/response cross-origin như thế nào? | Không tự chuyển host-only cookie sang host khác |

### 11.1. Một cookie Secure nhưng không HttpOnly

```http
Set-Cookie: auth=opaque-id; Path=/; Secure; SameSite=Lax
```

Cookie này không được gửi qua HTTP không bảo mật thông thường, **nhưng JavaScript cùng scope vẫn có thể đọc nó** vì không có HttpOnly. `Secure` không thay `HttpOnly`.

### 11.2. Một cookie HttpOnly nhưng không Secure

```http
Set-Cookie: sid=opaque-id; Path=/; HttpOnly; SameSite=Lax
```

Script không được đọc qua `document.cookie`, nhưng cookie có thể bị gửi qua HTTP thông thường nếu browser/policy cho phép. Với SID production, **phải kết hợp Secure và HTTPS**.

### 11.3. HttpOnly không tự làm cookie “private to same-site”

Một cookie `Domain=example.com; HttpOnly` có thể được gửi tới nhiều subdomains khớp domain và path dù JavaScript không đọc được. Việc một server docs/status nhận được SID không phụ thuộc vào khả năng đọc của JavaScript; nên tránh mở rộng Domain cho credential không cần thiết.

## 12. Cookie prefix và yêu cầu bổ sung cho HttpOnly

Một session cookie thường nên dùng:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Trong các browser hỗ trợ prefix rules:

- **`__Secure-`**: cookie cần được đặt từ ngữ cảnh bảo mật với `Secure`.
- **`__Host-`**: cookie cần được đặt từ ngữ cảnh bảo mật, có `Secure`, có `Path=/` và **không có `Domain`**, để giữ host-only scope.
- Chỉ riêng tên **`__Host-` không bắt buộc HttpOnly**; thêm `HttpOnly` khi cookie chứa SID không nên đọc được bởi script.

Sai với `__Host-`:

```http
Set-Cookie: __Host-sid=opaque-id; Domain=example.com; Path=/; Secure
Set-Cookie: __Host-sid=opaque-id; Path=/admin; Secure
Set-Cookie: __Host-sid=opaque-id; Path=/; HttpOnly
```

### 12.1. Prefix liên quan đến HttpOnly ở một số browser mới

Một số browser/triển khai hỗ trợ prefix như **`__Http-`** và **`__Host-Http-`**, yêu cầu thuộc tính **Secure + HttpOnly**, và với `__Host-Http-` còn yêu cầu host-only/Path=/. Mục đích là hạn chế việc giả lập cookie qua một API chỉ có JavaScript.

Ví dụ theo cách triển khai có hỗ trợ:

```http
Set-Cookie: __Http-token=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: __Host-Http-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

**Lưu ý tương thích:** hỗ trợ các prefix mở rộng này có thể khác nhau theo browser/version và HTTP client, vì vậy không được dựa vào chúng như cơ chế bảo mật duy nhất hoặc tự cho rằng mọi browser đều từ chối Set-Cookie sai prefix. Các ràng buộc `Secure`, `HttpOnly`, scope và session validation vẫn cần được thực thi độc lập.

### 12.2. Prefix không chứng minh quyền

Ngay cả cookie tên `__Host-Http-sid`, server vẫn nhận một cặp `name=value` từ request. Caller phi trình duyệt có thể tự phát header này; backend phải kiểm chứng session/token và authorization. **Prefix không phải MAC/chữ ký mật mã của giá trị cookie**.

## 13. Domain, Path, port và HttpOnly: phạm vi gửi không đổi

Giả sử response từ `https://app.example.com/login` đặt:

```http
Set-Cookie: sid=opaque-id; Path=/account; Secure; HttpOnly; SameSite=Lax
```

Cookie này là **host-only** (vì thiếu Domain) với Path `/account`. HttpOnly **không thay đổi các phép chọn scope**:

| Request | Cookie có thể đi theo? | Giải thích |
|---|---|---|
| `https://app.example.com/account` | Có | Host/path/secure khớp |
| `https://app.example.com/account/profile` | Có | Path-match theo ranh giới dấu slash |
| `https://app.example.com/accounts` | Không | `Path=/account` không khớp `/accounts` |
| `https://app.example.com/cart` | Không | Path khác |
| `https://api.example.com/account` | Không | Host-only khác host |
| `https://app.example.com:8443/account` | Có thể | Cookie không tách theo port như origin |
| `http://app.example.com/account` | Không trong HTTP thông thường | Secure yêu cầu kênh an toàn |

Giả định cookie còn hạn và các policy SameSite/partition/credentials khác cho phép. **Không thấy SID trong `document.cookie` là do HttpOnly; không có SID trong request có thể vì bất kỳ điều kiện scope/policy nào**.

### 13.1. Domain cookie vẫn HttpOnly nhưng được gửi rộng hơn

```http
Set-Cookie: sid=opaque-shared; Domain=example.com; Path=/; Secure; HttpOnly
```

Cookie này có thể được gửi tới `app.example.com`, `api.example.com` và `docs.example.com` khi đủ điều kiện. Mọi server nhận request đều có thể đọc header Cookie; **HttpOnly chỉ bảo vệ khỏi cookie-reading script chứ không ngăn server nhận dữ liệu**. Với SID, đây là trade-off bảo mật đáng cân nhắc.

### 13.2. Hai cookie cùng tên khác scope

Một browser có thể lưu nhiều cookie `sid` ở những Path/Domain khác nhau. Một request phù hợp có thể chứa:

```http
Cookie: sid=old-value; sid=new-value
```

Request Cookie **không mang Domain/Path gốc** của từng cặp. Một server chọn “cặp đầu tiên luôn đúng” hoặc “cặp cuối luôn đúng” dễ gây lỗi shadowing. Nếu dùng SID, tránh duplicate name, kiểm soát migration và xác minh session theo quy tắc nhất quán.

### 13.3. JavaScript và ghi đè cookie HttpOnly

Các API phi-HTTP như `document.cookie` không được trực tiếp ghi đè một HttpOnly cookie đang có cùng bộ khóa theo quy tắc user agent. Nhưng việc script có thể gây ra **cookie khác cùng tên ở scope khác** vẫn tạo rủi ro ambiguity trên server. Không thiết kế bảo mật dựa trên giả định “nếu tên cookie xuất hiện thì chắc chắn nó là bản HttpOnly ban đầu”.

## 14. Login, logout, session rotation: backend sở hữu vòng đời

### 14.1. Đăng nhập

Một luồng cơ bản:

```http
POST /login HTTP/1.1
Host: app.example.com
Content-Type: application/json

{"username":"student","password":"demo-only"}
```

Response thành công giả định:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

Browser xử lý Set-Cookie trên response 303 theo policy rồi có thể GET `/account` với SID. Frontend không cần lấy SID từ `Response.headers` hoặc `document.cookie`.

### 14.2. SID chỉ có giá trị khi server xác minh

Backend cần:

1. Sinh SID ngẫu nhiên với đủ entropy, tránh session ID tuần tự/có thể đoán.
2. Map SID tới identity, expiry, trạng thái revoke và các thuộc tính phiên cần thiết.
3. Rotate/regenerate SID khi chuyển anonymous sang authenticated và khi nâng quyền.
4. Thực thi idle timeout và absolute timeout theo policy; cookie lifetime có thể khác server lifetime.
5. Kiểm tra authorization theo user/tenant/resource cho mọi protected operation.
6. Không cho cookie `role=admin` do client tự đặt quyết định quyền.
7. Redact Cookie/Set-Cookie trong access logs, tracing và error reports.

### 14.3. Logout đúng cả server và browser

Một request có side effect:

```http
POST /logout HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

Backend thu hồi SID rồi trả:

```http
HTTP/1.1 303 See Other
Location: /login
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store

```

**Không yêu cầu frontend làm `document.cookie = "__Host-sid=; Max-Age=0"` để xóa SID HttpOnly**. Script không có quyền xử lý trực tiếp cookie đó như server response.

### 14.4. Xóa đúng scope và prefix

Một cookie `Path=/account` có thể không bị xóa nếu server chỉ phát lệnh xóa `Path=/`; tương tự với Domain và partition key liên quan. `__Host-` cần giữ **Secure, Path=/, không có Domain** trên Set-Cookie xóa. Xóa browser cookie **không tự làm SID bị lộ mất hiệu lực ở client khác**; server-side revoke mới giải quyết phần đó.

### 14.5. Session cookie không đồng nghĩa server-side session TTL

Nếu Set-Cookie không có `Max-Age`/`Expires` hữu hiệu, cookie là session cookie theo browser policy; browser có thể khôi phục nó qua session restore. Backend vẫn phải kiểm tra thời hạn riêng. Cookie có `Max-Age=7 ngày` không bảo đảm user được login suốt 7 ngày, và HttpOnly không thay expiry.

## 15. SPA frontend và API khác origin: HttpOnly vẫn có thể dùng

Giả sử:

```text
Frontend: https://app.example.com
API:      https://api.example.com
```

API xử lý login và đặt **host-only cookie của API**:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-api_sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
Cache-Control: no-store

{"authenticated":true}
```

Nếu response này từ `https://api.example.com/login`, cookie `__Host-api_sid` thuộc host **api.example.com**, không phải frontend host. Frontend có thể gọi:

```javascript
const response = await fetch("https://api.example.com/me", {
  method: "GET",
  credentials: "include",
  headers: { Accept: "application/json" }
});

if (response.status === 401) {
  // API không công nhận phiên hoặc request không mang credential phù hợp.
} else if (response.ok) {
  const profile = await response.json();
  console.log(profile.displayName);
}
```

Browser có thể gửi HttpOnly SID tới API theo cookie policy mà **không cho frontend đọc SID**. Hai HTTPS subdomains khác origin nhưng có thể cùng site; `SameSite=Lax` có thể phù hợp với same-site request. Không mặc định phải dùng `SameSite=None` cho mọi cross-origin request.

### 15.1. CORS cho credentialed response

Nếu script ở frontend cần đọc response của API, API thường phải trả:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Không dùng `Access-Control-Allow-Origin: *` để script đọc một **credentialed CORS response** theo quy tắc chung. API vẫn phải **xác thực SID, kiểm tra quyền và bảo vệ CSRF**; CORS không thay những bước này.

### 15.2. include không bỏ qua cookie scope hay privacy policy

`credentials: "include"` chỉ cho phép browser xem xét credentials cross-origin. Cookie vẫn cần:

- Còn hạn và được chấp nhận trong cookie jar.
- Request host khớp host-only/Domain; request path khớp `Path`.
- Kênh truyền thỏa `Secure`.
- Site context phù hợp `SameSite`.
- Các quy tắc partition/third-party blocking/user preferences cho phép.

Nếu frontend đặt cookie host-only từ `app.example.com`, tên `__Host-api_sid` **không làm nó trở thành cookie của `api.example.com`**. **Host phát response, không phải tên cookie, quyết định host-only scope.**

### 15.3. Preflight OPTIONS không chứng minh có session

Một cross-origin PATCH với custom headers có thể tạo `OPTIONS` preflight. Response `204` cho preflight chỉ nói đến capability/CORS policy; nó không chứng minh request PATCH thật được gửi, SID hợp lệ hoặc người dùng đủ quyền.

## 16. Redirect, BFF và SSO không cần tiết lộ SID cho JavaScript

### 16.1. Backend for Frontend

Một **BFF** ở `app.example.com` có thể giữ session cookie HttpOnly host-only trên chính app host, còn BFF gọi API nội bộ bằng kênh xác thực server-to-server. Browser chỉ gọi same-origin endpoints:

```mermaid
sequenceDiagram
    participant B as Browser + JS
    participant F as BFF app.example.com
    participant A as Backend API
    B->>F: GET /api/account + HttpOnly cookie tự đính kèm
    F->>F: Validate session và authorize
    F->>A: Server-to-server request
    A-->>F: Account representation
    F-->>B: 200 JSON response
    Note over B: JS đọc JSON, không đọc cookie SID
```

Ưu điểm là **không phải đưa session token vào browser JavaScript** và có thể giảm phức tạp CORS/credentialed cross-origin fetch. BFF vẫn chịu trách nhiệm chống CSRF/XSS, session management, caching và authorization; đây là mẫu kiến trúc, không phải yêu cầu của HTTP.

### 16.2. SSO giữa nhiều subdomains

Ví dụ identity provider `auth.example.com` và web app `app.example.com`:

1. User truy cập app; app redirect sang auth khi cần xác thực.
2. Auth dùng cookie HttpOnly host-only của chính `auth.example.com` để nhận diện phiên tại IdP.
3. Sau một flow chuẩn như OIDC authorization code với state/nonce/PKCE theo thiết kế, app nhận kết quả xác thực được kiểm chứng.
4. App tạo **session HttpOnly host-only riêng** ở `app.example.com`.
5. Các app khác có thể tạo phiên riêng sau khi hoàn thành flow với IdP.

Một cookie HttpOnly của `auth.example.com` **không tự đi sang `app.example.com`** chỉ vì hai host dùng HTTPS và cùng site. Không chia SID bằng `Domain=example.com` thiếu threat model rồi coi đó là SSO hoàn chỉnh.

### 16.3. Redirect status và cookie

Set-Cookie có thể xuất hiện trên response `303` hoặc các 3xx khác và được browser xử lý theo policy. Khi follow `Location`, cookie được **chọn lại theo URL đích**; nó không tự chuyển từ host auth sang host app.

| Status | Lưu ý |
|---|---|
| `301`/`302` | Có hành vi tương thích lịch sử liên quan POST ở một số clients |
| `303 See Other` | Dùng GET xem tài nguyên kết quả sau POST |
| `307 Temporary Redirect` | Giữ method khi follow |
| `308 Permanent Redirect` | Giữ method, redirect lâu dài |

Không cho client auto-follow một POST chứa password tới host mới không tin cậy hoặc HTTP downgrade. **HttpOnly không bảo vệ body POST khỏi sai lầm redirect**.

## 17. Proxy, CDN và logging: HttpOnly không giấu Cookie khỏi server nhận request

Một request HTTPS qua reverse proxy:

```mermaid
flowchart LR
    B["Browser + JS (không đọc HttpOnly SID)"] -->|"HTTPS Cookie: sid=..."| E["CDN / TLS Edge"]
    E -->|"Header Cookie được forward"| A["Backend App"]
    A --> D["Session Store"]
```

TLS bảo vệ kết nối browser–edge. Khi TLS kết thúc tại edge, proxy **có thể đọc `Cookie`** rồi forward tới backend. Vì vậy:

- `HttpOnly` không giấu SID khỏi **server hợp lệ hoặc proxy** nhận request.
- `Secure` không bảo đảm hop edge–backend tự được mã hóa; cần đánh giá TLS/mTLS/trust boundary riêng.
- Không log giá trị `Cookie`/`Set-Cookie`/`Authorization` chứa credential.
- Redact secrets trong APM, error tracking, tracing, HAR files và screenshots.
- Không gửi SID thật qua chat hoặc ticket khi báo lỗi.

### 17.1. X-Forwarded-Proto và session cookie Secure

Nếu browser dùng HTTPS tới edge nhưng edge forward HTTP nội bộ, backend có thể suy scheme sai và phát session cookie thiếu `Secure`. Cấu hình production nên phát Secure cookie nhất quán và chỉ tin `X-Forwarded-Proto` do **proxy đáng tin** đặt, với quy tắc chặn header spoofing từ client.

### 17.2. Cùng server nhận cookie không có nghĩa cùng mức quyền

Tại backend, `Cookie: sid=...` là dữ liệu client gửi, không chứng minh giá trị đó từng được đặt HttpOnly. Dùng session store hoặc token validation, rồi phân quyền từng endpoint. Không tin một field `role=admin` do client khai.

## 18. HttpOnly và HTTP caching: tránh rò rỉ data qua response

Một endpoint có cookie session HttpOnly có thể trả dữ liệu cá nhân:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","displayName":"Student"}
```

**HttpOnly không quyết định response có được HTTP cache lưu hay không**. Nếu CDN/cache chia sẻ trả data user A cho user B, HttpOnly không giúp sửa lỗi. Cần:

1. Kiểm soát `Cache-Control` và shared cache policy, ví dụ `private`/`no-store` cho dữ liệu nhạy cảm theo thiết kế.
2. Xác minh authorization và cache key/Vary đúng, không chỉ dựa vào path.
3. Xem status/method, HTTP caching semantics và CDN overrides.
4. Không nhầm cookie `Max-Age` với `Cache-Control: max-age` hoặc response `Expires`.
5. Không mặc định request có `Cookie` hoặc response có `Set-Cookie` làm mọi representation uncacheable tuyệt đối.

### 18.1. Cache-Control max-age và cookie expiry khác nhau

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=120
Set-Cookie: locale=vi; Path=/; Max-Age=2592000

```

`max-age=120` là freshness của response theo HTTP caching; cookie `Max-Age=2592000` yêu cầu lifetime khoảng 30 ngày. HttpOnly không thay hai giá trị này.

## 19. Content negotiation và cookie preference có thể đọc bởi JS

Một `locale=vi` không nhạy cảm có thể được đặt **không HttpOnly** nếu ứng dụng thực sự cần script đọc/sửa ngôn ngữ:

```http
Set-Cookie: locale=vi; Path=/; Secure; SameSite=Lax; Max-Age=2592000
```

Khi request tới tài liệu:

```http
GET /help HTTP/1.1
Host: app.example.com
Accept: text/html
Accept-Language: en-US,en;q=0.8
Cookie: locale=vi

```

Server có thể ưu tiên locale cookie hoặc `Accept-Language` tùy hợp đồng ứng dụng, ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Cache-Control: private, max-age=60
Vary: Accept-Language, Cookie

<html><body>Hướng dẫn</body></html>
```

Nếu frontend cần thay locale, nó có thể gọi API backend hoặc dùng `document.cookie` với preference không nhạy cảm. **Không bỏ HttpOnly của SID chỉ để tái sử dụng cách quản lý locale**.

### 19.1. Vary: Cookie có thể phân mảnh cache

Vì Cookie header có thể mang nhiều preference và session IDs, `Vary: Cookie` có thể sinh rất nhiều cache variants. Với tài liệu công khai, cân nhắc URI `/vi/help` hoặc cơ chế locale cache-friendly hơn; không nhầm HttpOnly với cache-control.

## 20. HTTP/1.1, HTTP/2 và HTTP/3 có cùng ngữ nghĩa HttpOnly

| Phiên bản | Cách truyền | Cookie/HttpOnly |
|---|---|---|
| **HTTP/1.1** | Request line, response status line và headers/body qua TCP | `Set-Cookie` response, `Cookie` request |
| **HTTP/2** | Pseudo-headers, frames và multiplexed streams | Cookie jar vẫn áp dụng HttpOnly/scope/credentials |
| **HTTP/3** | HTTP messages trên QUIC | Không đổi ngữ nghĩa HttpOnly |
| **h2c / HTTP rõ trên transport** | Không có TLS nếu không dùng HTTPS | HttpOnly **không** tự bảo vệ Cookie trên đường truyền |

Ví dụ diễn giải một request HTTP/2:

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /api/me
cookie = __Host-sid=opaque-id
```

HTTP/2 có thể biểu diễn Cookie header theo nhiều field để hỗ trợ compression rồi ghép lại khi chuyển giao thức phù hợp. **Không vì vậy mà được gộp Set-Cookie response fields bằng dấu phẩy**.

### 20.1. Connection không phải session người dùng

Không xác thực người dùng bằng “cùng TCP/QUIC connection đã login”. Browser có thể tái sử dụng một connection, HTTP/2 có nhiều streams và proxy có connection pools. User session phải được xác thực qua credential và state theo từng request. `HttpOnly` không gắn login vào socket/stream/QUIC connection ID.

### 20.2. TLS/HTTPS vẫn cần khi có HttpOnly

HttpOnly không chặn browser gửi cookie qua HTTP không bảo mật nếu cookie **thiếu `Secure`**. Với SID production, sử dụng HTTPS và Secure; nếu handshake TLS thất bại, chưa có HTTP response/status tin cậy để đọc.

## 21. Phân biệt status, cookie blocked và lỗi transport

| Hiện tượng | Điều có thể xảy ra | Đừng vội kết luận |
|---|---|---|
| `200 OK` từ `/api/me` | Request được server xử lý | Không chứng minh SID từng đọc được bởi JS |
| `401 Unauthorized` | Thiếu/sai/hết hạn credential hoặc cần login | Không nhất thiết HttpOnly chặn gửi cookie |
| `403 Forbidden` | User không có quyền đối với resource | Không phải lỗi JavaScript không đọc cookie |
| `400 Bad Request` | Request/cookie syntax hoặc contract sai | Không nhất thiết do HttpOnly |
| `431 Request Header Fields Too Large` | Quá nhiều/lớn Cookie header | Không liên quan việc JS đọc cookie |
| `502 Bad Gateway` | Gateway/upstream failure | Không tự suy SID hết hạn |
| `504 Gateway Timeout` | Origin có thể đã xử lý nhưng gateway hết thời gian | Không tự retry POST theo SID |
| Fetch TypeError/CORS error | Browser chặn script đọc response hoặc request lỗi | Server có thể vẫn nhận/commit request |
| DNS/TLS/TCP/QUIC failure | Có thể không có HTTP response | Không gọi đó là HTTP 401/500 |

### 21.1. POST retry và HttpOnly không liên quan idempotency

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Database
    C->>S: POST /orders + HttpOnly SID được browser đính kèm
    S->>D: Commit Order O-101
    D-->>S: Thành công
    S--xC: Response bị mất
    C->>S: Retry POST với cùng Cookie SID
    S->>D: Có thể tạo Order O-102
```

Cookie chỉ giúp nhận diện caller; **không phải operation ID hoặc idempotency key**. Với POST có side effects, cần chính sách retry, `Idempotency-Key` theo API contract, unique constraints và endpoint đối soát.

## 22. Browser DevTools: xác minh HttpOnly mà không lộ SID

Tên tab có thể khác nhau giữa browser/version. Quy trình thông dụng:

1. Mở **Network** trước khi login và giữ log qua redirects nếu cần.
2. Chọn response `/login` và xem **Request URL, status, Set-Cookie**.
3. Kiểm tra cookie có **HttpOnly** flag, **Secure**, `SameSite`, `Domain`/`Path` và expiry.
4. Mở **Application/Storage → Cookies** để xem cookie đã được lưu chưa; cột HttpOnly/HttpOnly checkbox hoặc blocked reason tùy browser.
5. Trong Console, `document.cookie` có thể **không hiển thị SID** — đây là kết quả đúng nếu SID HttpOnly.
6. Chọn request `/api/me` hoặc `/account`; xem **Request Headers → Cookie** có cặp session được đính kèm không (không copy giá trị thật).
7. Nếu không có Cookie, kiểm tra Domain/Path/expiry/Secure/SameSite/partition/credentials, thay vì bỏ HttpOnly.
8. Nếu Cookie có nhưng `401`, kiểm tra backend session TTL/rotation/revocation.
9. Nếu `403`, kiểm tra authorization/tenant, không chỉnh cookie flags để “vượt quyền”.
10. Khi cross-origin, phân biệt CORS preflight, actual request và response visibility.
11. Kiểm tra `response.headers.get("Set-Cookie")` trả `null` là hạn chế Fetch response headers, không phải chứng cứ Set-Cookie bị bỏ.
12. Khi ghi bug report, chỉ dùng cookie **name + attributes + status + request ID đã redact**; không chụp/chép SID, password hoặc access token thật.

### 22.1. Một bài thử với hai cookie không nhạy cảm

Trong lab độc lập, backend trả:

```http
Set-Cookie: publicPref=compact; Path=/; Secure; SameSite=Lax
Set-Cookie: hiddenPref=test-only; Path=/; Secure; HttpOnly; SameSite=Lax
```

Cả hai cookie là **dữ liệu giả không cấp quyền**. Trong Console của trang hợp lệ:

```javascript
console.log(document.cookie);
// Có thể thấy publicPref=compact.
// Không được thấy hiddenPref=test-only.

const r = await fetch("/echo-cookie-names", {
  credentials: "same-origin"
});
console.log(r.status);
// Server lab có thể nhận cả hai cookies nếu scope/policy phù hợp.
```

Endpoint `/echo-cookie-names` là **giả định của lab**: nếu triển khai, nó chỉ nên trả **danh sách tên cookie đã nhận hoặc boolean flags**, không phản hồi giá trị SID/cookie nhạy cảm. Quan sát request headers trong DevTools để đối chiếu mà không in credential ra console.

### 22.2. CORS và HttpOnly thường bị chẩn đoán nhầm

Nếu `fetch("https://api.example.com/me")` không mang SID, nguyên nhân có thể là **credentials mode** hoặc cookie host-only chỉ thuộc `app.example.com`. Việc `HttpOnly` ngăn đọc bằng `document.cookie` **không phải lý do chặn request Cookie**.


## 23. Thực hành cURL: HttpOnly không ngăn HTTP client gửi Cookie

Các URL `https://app.example.com` ở đây chỉ **minh họa cú pháp**. Các endpoint không được khẳng định tồn tại. Hãy thực hành trên hệ thống lab được phép; **cookie jar, verbose logs và Set-Cookie có thể chứa session credential thật**, không đưa chúng vào Git, ticket hoặc chat.

### 23.1. Xem response Set-Cookie

```bash
curl -i 'https://app.example.com/login'
```

`-i` in response status/headers cùng body nếu có. Kiểm tra từng `Set-Cookie`: tên, `HttpOnly`, `Secure`, `SameSite`, Domain/Path và expiry. GET login **không bắt buộc** trả cookie.

### 23.2. Đăng nhập giả định và lưu cookie jar

```bash
# Chỉ dùng user/password demo trong môi trường lab.
curl -i \
  --cookie-jar cookies-httponly-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"student","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` thường khiến cURL gửi POST; `--cookie-jar` ghi các cookie cURL chấp nhận vào file sau request. **Password thật truyền trên command line có thể bị lưu trong shell history/process list**; trong môi trường thật nên dùng cơ chế secret input an toàn.

### 23.3. Gửi lại cookie jar

```bash
curl -i \
  --cookie cookies-httponly-lab.txt \
  'https://app.example.com/account'
```

cURL có thể gửi cookie đã lưu, **kể cả cookie có HttpOnly**, vì HttpOnly không được thiết kế để cấm HTTP network request. Nó là hạn chế đối với API truy cập cookie từ mã trang trong user agent phù hợp.

Nếu muốn jar được cập nhật sau response:

```bash
curl -i \
  --cookie cookies-httponly-lab.txt \
  --cookie-jar cookies-httponly-lab.txt \
  'https://app.example.com/account'
```

### 23.4. Cẩn trọng khi kiểm tra jar

Một số cookie jar dạng Netscape được cURL ghi có cách đánh dấu HttpOnly đặc biệt, ví dụ tiền tố comment-like `#HttpOnly_` cho domain entry, tùy phiên bản/format. **Đừng hiểu rằng một dòng bắt đầu bằng `#HttpOnly_` luôn là comment bị bỏ qua hoặc cookie sẽ không được gửi**. Hãy dựa vào request thực tế và tài liệu cURL của phiên bản dùng.

**Không paste toàn bộ jar để chứng minh HttpOnly**. Gửi metadata cookie name, flag, host/path, status và giá trị được ẩn; SID thực phải được bảo vệ như mật khẩu.

### 23.5. Verbose không dùng cho bug report thô

```bash
curl -v --max-time 10 \
  --cookie cookies-httponly-lab.txt \
  'https://app.example.com/account'
```

Verbose output có thể hiện `Cookie`, `Set-Cookie`, token hoặc redirect details nhạy cảm. Nếu cần đối chiếu, chỉ ghi **có/không có cookie theo tên**, không chia sẻ giá trị.

### 23.6. cURL không mô phỏng đầy đủ browser

cURL không áp dụng CORS như browser và không nhất thiết tái hiện y hệt SameSite, third-party restrictions, partitioned cookies hay Browser Cookie Store API. **cURL gửi được cookie không chứng minh frontend JS đọc được cookie**, cũng không chứng minh browser sẽ gửi trong một cross-site iframe.

Với Windows PowerShell 5.1, dùng `curl.exe` nếu `curl` là alias không phải cURL; dấu `\` ở ví dụ là ký tự nối dòng cho shell Unix.

## 24. Java 11+ HttpClient: CookieManager vận hành ở tầng network

`java.net.http.HttpClient` hỗ trợ `CookieManager` để nhận Set-Cookie và đính kèm Cookie trong requests tiếp theo. Một chương trình Java có thể gửi HttpOnly cookie vì nó **không phải JavaScript đang đọc cookie qua document.cookie**.

Ví dụ:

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

public final class HttpOnlyCookieClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        CookieManager jar = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient client = HttpClient.newBuilder()
                .cookieHandler(jar)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        // Chỉ minh họa: example.com không cam kết có endpoint này.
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

        int loginStatus = loginResponse.statusCode();
        System.out.println("Login status: " + loginStatus);

        // Không in Set-Cookie hoặc SID thật.
        if (loginStatus != 200 && loginStatus != 204
                && loginStatus != 303) {
            return;
        }

        HttpRequest me = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/api/me"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> result = client.send(
                me, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.println("Account status: " + result.statusCode());

        if (result.statusCode() == 401) {
            System.out.println("Không có hoặc không hợp lệ phiên.");
        } else if (result.statusCode() == 403) {
            System.out.println("Thiếu quyền đối với resource.");
        }
    }
}
```

### 24.1. Đọc code đúng ranh giới

- `CookieManager` là HTTP client cookie jar, không phải API JavaScript `document.cookie`.
- `.cookieHandler(jar)` cho phép client nhận/set cookies theo response/request mà **không tự ghép `Cookie` header**.
- `Redirect.NEVER` giúp quan sát riêng 303 và tự gửi request mới có kiểm soát.
- `IOException` có thể xuất hiện khi DNS/TLS/TCP fail và **chưa có HTTP status**.
- **Java CookieManager không tương đương browser cookie engine**: SameSite, prefix, CHIPS/partitioned cookies, third-party blocking và một số policy có thể không giống browser.
- Một response `200` chứng minh endpoint đã thành công theo contract; không chứng minh cookie HttpOnly “đã bảo vệ hoàn hảo”.

### 24.2. Java HttpCookie có HttpOnly flag nhưng không phải bảo mật tuyệt đối

Ví dụ Java API:

```java
import java.net.HttpCookie;

public final class CookieAttributesDemo {
    public static void main(String[] args) {
        HttpCookie cookie = new HttpCookie("sid", "demo-only-value");

        cookie.setHttpOnly(true);
        cookie.setSecure(true);
        cookie.setPath("/");

        System.out.println(cookie.isHttpOnly()); // true
        System.out.println(cookie.getSecure());   // true
        // Không in cookie.getValue() khi đó là credential thật.
    }
}
```

Thuộc tính Java `HttpCookie.isHttpOnly()` thể hiện flag trên object; **không có nghĩa Java source code không thể truy cập object/value nếu nó đã sở hữu tham chiếu đó**. Hạn chế HttpOnly chủ yếu áp dụng **user agent APIs không phải HTTP**, đặc biệt mã trang trong browser. Không được suy “Java code không thể đọc HttpOnly” từ tên gọi.

## 25. Jakarta Servlet: phát và xóa cookie HttpOnly phía server

Ví dụ tạo cookie session trong Jakarta Servlet. Đây là **helper minh họa attributes**; giá trị SID phải được session manager/identity system an toàn sinh ra và xác minh.

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletResponse;

public final class SessionCookieHeaders {
    private SessionCookieHeaders() {}

    public static void writeSessionCookie(
            HttpServletResponse response, String sid) {

        Cookie cookie = new Cookie("__Host-sid", sid);
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setHttpOnly(true);
        cookie.setAttribute("SameSite", "Lax"); // Servlet 6.0+
        // Không setDomain: cookie host-only, đúng yêu cầu __Host-.
        response.addCookie(cookie);
    }

    public static void clearSessionCookie(
            HttpServletResponse response) {

        Cookie cookie = new Cookie("__Host-sid", "");
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setHttpOnly(true);
        cookie.setMaxAge(0); // Xóa ở client, chưa revoke session ở backend.
        cookie.setAttribute("SameSite", "Lax");
        response.addCookie(cookie);
    }
}
```

Response tương đương về mặt ngữ nghĩa:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

### 25.1. Ưu tiên session management của framework/container

Nếu sử dụng `HttpSession`, container thường quản lý session cookie như `JSESSIONID`. Đừng tự đặt một cookie trùng tên xung đột với container. Cần cấu hình:

- `HttpOnly` và `Secure` cho SID production.
- `SameSite` theo auth flow và CSRF model.
- `Path=/` hoặc phạm vi thích hợp; host-only khi có thể.
- Session timeout, revocation, rotation khi login/privilege change.
- Backend authorization cho từng endpoint.
- Logging hygiene và handling khi người dùng logout.

Cách cấu hình thuộc tính nâng cao tùy Servlet/container/framework version; ví dụ `Cookie.setAttribute` yêu cầu API tương ứng (thường Jakarta Servlet 6.0+).

### 25.2. Server không thể suy HttpOnly từ Cookie request

Trong Servlet, `request.getCookies()` cung cấp các cookie name/value mà client đã gửi (hoặc `null` nếu không có). **Request Cookie không chứa flag HttpOnly**; server không được cho rằng một SID chắc chắn đã được phát HttpOnly vì tên cookie khớp.

### 25.3. Lựa chọn của frontend sau login

Frontend thường chỉ cần biết login thành công hoặc endpoint `GET /api/me` trả profile hợp lệ. Nó **không cần** response header `Set-Cookie` hiển thị trong JavaScript, không cần đọc SID và không nên lưu bản sao SID vào `localStorage` chỉ để “dễ gọi API”. Việc sao chép token vào JavaScript-accessible storage có thể làm mất phần lớn lợi ích hạn chế token exposure của HttpOnly.

## 26. Bảng chẩn đoán lỗi HttpOnly

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra/sửa |
|---|---|---|
| `document.cookie` không chứa SID | SID có **HttpOnly** | Đây có thể là hành vi đúng; xem request Cookie |
| Cookie xuất hiện trong DevTools nhưng không hiện trong JS | HttpOnly | Không bỏ flag chỉ để debug |
| `response.headers.get("Set-Cookie")` trả null | Browser Fetch lọc Set-Cookie header | Xem Network/Storage; không suy cookie bị bỏ |
| JS cố đặt `HttpOnly` bằng `document.cookie` | API phi-HTTP không được tạo HttpOnly | Đặt cookie từ response backend |
| Frontend cố tự gắn `headers: {Cookie: ...}` | Cookie là forbidden request header trong browser | Dùng cookie jar và credentials mode |
| Browser không gửi cookie sau login | Domain/Path/expiry/Secure/SameSite/policy | Đối chiếu URL thực và jar |
| SPA app gọi API subdomain vẫn `401` | Cookie host-only thuộc app chứ không thuộc API | Để API phát host-only cookie, BFF hoặc auth flow |
| `fetch` cross-origin thiếu cookie | `credentials` default là same-origin | Dùng include khi cần, không bỏ các cookie policies |
| `credentials: "include"` vẫn không gửi | SameSite, third-party blocking, partition, scope | Xem DevTools blocked reason |
| CORS báo lỗi với credentialed response | ACAO wildcard/thiếu ACAC hoặc cấu hình sai | Explicit origin, ACAC, Vary Origin theo contract |
| CORS preflight `204` nhưng GET `401` | OPTIONS không xác thực user | Kiểm tra actual request và SID validation |
| XSS vẫn đổi dữ liệu dù SID HttpOnly | Browser tự gắn cookie vào request do script khởi tạo | Sửa XSS, authz, CSRF, hạn chế API side effects |
| Cookie HttpOnly nhưng HTTP vẫn nhận SID | Cookie thiếu Secure | HTTPS và Secure, HSTS phù hợp |
| `__Host-sid` không được lưu | Sai prefix: Domain, Secure, Path | Sửa attributes và HTTPS |
| Logout bằng JS không xóa SID | HttpOnly không cho API phi-HTTP sửa trực tiếp | POST logout, backend revoke, Set-Cookie Max-Age=0 |
| Logout vẫn đăng nhập ở client khác | Chỉ xóa browser cookie, chưa revoke server | Thu hồi session/token và policy đa thiết bị |
| Hai `sid` cùng xuất hiện | Duplicate name ở scopes khác nhau | Migration, tên scope rõ, parser không phụ thuộc thứ tự |
| Cookie có trong request nhưng `401` | SID sai/expired/revoked | Tra session store/token validator |
| Cookie có trong request nhưng `403` | Caller không đủ quyền | Kiểm tra resource/tenant authorization |
| `431 Request Header Fields Too Large` | Quá nhiều/lớn cookie | Giảm số lượng và kích thước |
| CDN trả dữ liệu user khác | Shared cache policy/key sai | Cache-Control private/no-store và authz |
| Server/proxy log chứa SID | HttpOnly không giấu headers khỏi server | Redact logs và bảo vệ telemetry |
| cURL gửi cookie nhưng browser không | CORS/SameSite/third-party policies khác | Kiểm thử browser thật |
| Java CookieManager hành xử khác Chrome | Library cookie policy khác web browser | Không suy từ Java sang browser |
| `502`/`504` sau POST | Gateway/upstream errors | Đối soát operation, idempotency |
| TLS/QUIC fail trước response | Lỗi transport, chưa có HTTP status | Kiểm tra DNS/TLS/certificate/connection |
| Frontend vẫn biết SID qua một JSON endpoint | Backend vô tình expose token trong response | Bỏ endpoint rò rỉ, rotate/revoke SID nếu cần |

### 26.1. Checklist 14 bước để điều tra

1. Xác định **URL response đặt cookie**: scheme, hostname, path, redirects.
2. Đọc `Set-Cookie` thật trong Network: có `HttpOnly`, `Secure`, `SameSite`, `Domain`/`Path`, expiry không?
3. Browser có chấp nhận và lưu cookie không? Có blocked reason không?
4. Đang kiểm tra **document.cookie** hay **request Cookie header**? Hai nguồn cho kết quả khác nhau theo thiết kế.
5. Request đích có đúng host/path và HTTPS không?
6. Cookie còn hạn, không bị partition/privacy policy chặn?
7. Với `fetch`/XHR, credentials mode có phù hợp same-origin/cross-origin không?
8. Nếu cross-origin, CORS response và preflight có đúng contract không?
9. Nếu Cookie đã đi, backend session/token validator có nhận SID không?
10. Nếu `401`, kiểm tra expiry/revocation/session rotation; nếu `403`, kiểm tra quyền resource.
11. Nếu logout, đã revoke SID server-side và xóa cookie bằng đúng scope/prefix chưa?
12. Nếu XSS vẫn làm thay đổi dữ liệu, cần sửa lỗ hổng DOM/backend authz, không bỏ HttpOnly.
13. Nếu proxy/cache/CDN có dữ liệu sai, kiểm tra `Cache-Control`, `Vary` và masking credential.
14. Khi báo cáo, chỉ ghi tên cookie, flags, status, URL và correlation ID đã redact — **không ghi SID thật**.

## 27. Câu hỏi tự kiểm tra

**Câu 1.** `HttpOnly` thuộc `Set-Cookie` hay `Cookie`?

*Đáp án:* HttpOnly là attribute ở response Set-Cookie. Request Cookie chỉ gửi name/value.

**Câu 2.** Cookie HttpOnly có đi theo một GET phù hợp không?

*Đáp án:* Có thể có. HttpOnly không cấm browser tự gửi Cookie trong HTTP request.

**Câu 3.** `document.cookie` có hiển thị cookie HttpOnly đúng chuẩn không?

*Đáp án:* Không. Đó là giới hạn chính của HttpOnly với cookie-reading APIs của script.

**Câu 4.** `response.headers.get("Set-Cookie")` trả null trong browser có chứng minh cookie không được lưu không?

*Đáp án:* Không. Fetch lọc Set-Cookie response header khỏi script; browser vẫn có thể xử lý.

**Câu 5.** Có thể tạo cookie HttpOnly trực tiếp bằng `document.cookie` không?

*Đáp án:* Không qua API cookie phi-HTTP của script; cần response Set-Cookie từ server.

**Câu 6.** Tại sao `fetch("/api/me")` vẫn có thể gửi HttpOnly SID?

*Đáp án:* Browser tự gắn cookie phù hợp theo credentials mode và cookie policy, không yêu cầu JS đọc SID.

**Câu 7.** `credentials: "omit"` có giữ cookie gửi đi chỉ vì nó HttpOnly không?

*Đáp án:* Không. Credentials mode vẫn điều khiển việc dùng credentials của request.

**Câu 8.** Mã frontend có thể đặt Cookie request header tùy ý qua browser Fetch không?

*Đáp án:* Không theo Web Fetch thông thường; Cookie là forbidden request-header name do browser quản lý.

**Câu 9.** `HttpOnly` có làm cookie tự được mã hóa trên ổ đĩa không?

*Đáp án:* Không. Nó chỉ giới hạn API truy cập cookie của mã phía trang.

**Câu 10.** Cookie có HttpOnly nhưng không Secure có thể bị gửi trên HTTP không bảo mật không?

*Đáp án:* Có thể, nếu các điều kiện khác cho phép. Cần Secure/HTTPS để bảo vệ đường truyền.

**Câu 11.** Cookie có Secure nhưng không HttpOnly có thể được JS đọc qua document.cookie không?

*Đáp án:* Có thể nếu scope và policy cho phép. Hai cờ có mục đích khác nhau.

**Câu 12.** `SameSite=Lax` có bảo đảm cookie không bao giờ theo cross-site GET không?

*Đáp án:* Không. Một số top-level cross-site navigations với method safe vẫn có thể mang Lax cookie.

**Câu 13.** `HttpOnly` có thay thế CSRF token không?

*Đáp án:* Không. CSRF không cần đọc SID, mà lợi dụng browser tự đính kèm credentials.

**Câu 14.** HttpOnly có tự sửa XSS không?

*Đáp án:* Không. XSS vẫn có thể gọi APIs và đọc response trong origin, dù không đọc SID trực tiếp.

**Câu 15.** Backend nhận `Cookie: role=admin` có thể cấp admin ngay vì cookie có tên hợp lệ không?

*Đáp án:* Không. Client kiểm soát dữ liệu request; backend phải xác minh identity/authorization.

**Câu 16.** Cookie `__Host-sid` chỉ có prefix mà thiếu HttpOnly có chắc JS không đọc được không?

*Đáp án:* Không. __Host- buộc Secure/Path=/ và không Domain ở browser hỗ trợ, không tự buộc HttpOnly.

**Câu 17.** `__Http-` có phải được mọi browser và Java client hỗ trợ giống nhau không?

*Đáp án:* Không. Đây là prefix có hỗ trợ thay đổi theo client/version; không thay kiểm tra flags/session validation.

**Câu 18.** HttpOnly cookie của `app.example.com` có tự gửi tới `api.example.com` không?

*Đáp án:* Không nếu host-only ở app. Host scope phải khớp request URL.

**Câu 19.** API host-only cookie của `api.example.com` có thể được gửi khi frontend app gọi API cross-origin không?

*Đáp án:* Có thể, với credentials mode, SameSite/CORS/context và cookie policy phù hợp; JS không cần biết SID.

**Câu 20.** Cookie HttpOnly có thể xóa bằng thao tác `document.cookie = "sid=; Max-Age=0"` không?

*Đáp án:* Không nên dựa vào đó; HttpOnly ngăn API phi-HTTP trực tiếp sửa/xóa cookie tương ứng. Cần server logout response và revoke.

**Câu 21.** Browser DevTools thấy SID có phải HttpOnly thất bại không?

*Đáp án:* Không. DevTools có quyền kiểm tra khác với JavaScript trong trang.

**Câu 22.** Server/CDN nhận HTTPS request có Cookie có đọc SID không?

*Đáp án:* Có thể, tại endpoint kết thúc TLS. Cần bảo vệ logs và hop nội bộ.

**Câu 23.** Response `200` của API có nghĩa mọi cookie đã được HttpOnly bảo vệ đúng không?

*Đáp án:* Không. Phải đọc Set-Cookie attributes và cookie policy riêng.

**Câu 24.** Response `401` với Cookie SID trong request có chắc HttpOnly làm mất cookie không?

*Đáp án:* Không. Session có thể hết hạn, revoked, sai hoặc bị backend từ chối.

**Câu 25.** HttpOnly có tự làm response dữ liệu cá nhân không cacheable không?

*Đáp án:* Không. Dùng HTTP Cache-Control và cache architecture phù hợp.

**Câu 26.** HTTP/2 hoặc HTTP/3 có tự đổi cách HttpOnly hoạt động không?

*Đáp án:* Không. Cookie semantics không đổi chỉ vì framing/transport thay đổi.

**Câu 27.** Java `HttpCookie.isHttpOnly()` trả true có nghĩa Java code không thể đọc cookie object không?

*Đáp án:* Không. Flag trong Java object không phải một cơ chế cô lập mã Java như browser script APIs.

**Câu 28.** POST timeout rồi retry với cùng HttpOnly session cookie có chắc không tạo đơn trùng không?

*Đáp án:* Không. Cookie là caller credential, không phải operation/idempotency key.

## 28. Ghi nhớ để áp dụng

**HttpOnly là thuộc tính trong response `Set-Cookie` yêu cầu browser không cung cấp cookie qua các cookie APIs của mã trang như `document.cookie`.** Browser vẫn có thể gửi cookie trong HTTP requests phù hợp, kể cả request được khởi tạo bởi `fetch`/XHR. **Không thấy SID trong JavaScript không có nghĩa chưa login hoặc browser không gửi cookie**.

**HttpOnly giảm rủi ro lộ SID trực tiếp qua XSS nhưng không làm XSS vô hại.** Script chạy cùng origin vẫn có thể phát request được browser gắn credentials và đọc response mà nó có quyền theo web security model. HttpOnly cũng **không ngăn CSRF, không bảo vệ kênh truyền nếu thiếu Secure/HTTPS, không mã hóa giá trị khi lưu và không thay session validation hoặc authorization**.

**Không nhầm Set-Cookie response header bị lọc khỏi Fetch với HttpOnly flag.** `response.headers.get("Set-Cookie")` trả null là quy tắc forbidden response-header name; `document.cookie` không thấy SID mới là hiệu ứng HttpOnly. Khi cần frontend biết user, hãy cung cấp API trạng thái như `GET /api/me`, không để frontend lấy SID.

Với phiên đăng nhập, dùng cookie do backend phát, thường phối hợp **`Secure`, `HttpOnly`, `SameSite`, host-only/`__Host-` và Path phù hợp**, session rotation, timeout/revocation, CSRF/XSS protection và xác minh quyền trên mỗi request. Logout phải **thu hồi session ở server và xóa cookie bằng response Set-Cookie đúng scope**.

Khi chẩn đoán, đọc theo hành trình **URL/method → response Set-Cookie → cookie jar → request Cookie → server validator → HTTP status/body**, đồng thời xét CORS/credentials, redirect, cache, content negotiation, HTTP/1.1–HTTP/3 và lỗi network. Đây là cách phân biệt **“JS không được đọc cookie”** với **“browser không gửi cookie”** và **“server từ chối credential”**.

### Tài liệu chuẩn và nguồn tham khảo

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): Set-Cookie/Cookie, lưu trữ và cơ chế HttpOnly.
- [RFC 6265 — mục 4.1.2.6 HttpOnly Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-4.1.2.6): ý nghĩa HttpOnly.
- [RFC 6265 — mục 5.2.6 HttpOnly Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.2.6): xử lý HttpOnly khi nhận Set-Cookie.
- [RFC 6265 — mục 5.3 Storage Model](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.3): ràng buộc của API phi-HTTP với HttpOnly cookie.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): request, method, status, redirect và headers.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Cache-Control, private/no-store và shared cache.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): HttpOnly, Secure, SameSite và cookie prefixes.
- [MDN — Document.cookie](https://developer.mozilla.org/en-US/docs/Web/API/Document/cookie): API cookie từ document và giới hạn HttpOnly.
- [MDN — Cookie Store API](https://developer.mozilla.org/en-US/docs/Web/API/Cookie_Store_API): API cookie bất đồng bộ và phạm vi hỗ trợ.
- [Fetch Standard](https://fetch.spec.whatwg.org/): forbidden response-header names, credentials mode, CORS và request header restrictions.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): SID, HttpOnly, session fixation, timeout/revocation.
- [OWASP — Cross-Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): bảo vệ XSS bổ sung cho HttpOnly.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF khi xác thực dựa trên cookie.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP semantics xuyên các phiên bản truyền.
