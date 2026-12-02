# Chuyển hướng không được kiểm soát và chuyển tiếp thông tin truy cập

## 1. Bài toán bảo mật nằm ở đâu trong hành trình HTTP?

Trong một hệ thống HTTP request-response, sau khi tiếp nhận request, máy chủ có thể:

- Trả HTTP response yêu cầu trình duyệt/client **đi đến URL khác** (redirect).
- **Chuyển tiếp** request cho route, service hoặc upstream khác trong nội bộ hệ thống (forward/rewrite/proxy).
- Tạo HTTP request mới bằng HTTP client phía máy chủ để lấy nội dung từ một URL khác.

Các thao tác này đều liên quan đến **đích đến** và **ngữ cảnh truy cập**: host, path, phiên đăng nhập, token, header, body và quyền đang áp dụng. Nếu dữ liệu bên ngoài quyết định đích đến nhưng hệ thống không kiểm soát đúng, người dùng có thể bị chuyển tới website không mong muốn, hoặc dữ liệu xác thực/đường dẫn nhạy cảm có thể bị gửi sang đích không được phép.

Hai câu hỏi then chốt của bài:

1. **Ai có quyền chọn URL, route hoặc upstream đích?**
2. **Thông tin truy cập nào được phép đi theo khi đích thay đổi?**

Trong phạm vi module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, chúng ta sẽ nối khái niệm bảo mật này với URL, HTTP method, status code, header, body, phiên bản giao thức và kết nối; đồng thời thực hành đọc thông điệp HTTP, redirect, cache và lỗi truyền tải.

Kết quả học tập:

- Đọc đúng ý nghĩa các mã redirect `301`, `302`, `303`, `307`, `308` và trường `Location`.
- Nhận diện **open redirect** và trường hợp chuyển hướng tới đích không được phê duyệt.
- Phân biệt redirect trong trình duyệt, internal forward và reverse-proxy forwarding.
- Giải thích trường hợp token, `Authorization`, `Cookie`, `Referer`, body và các header khác có nguy cơ bị lộ hoặc chuyển tiếp sai.
- Thiết kế validate URL/đích, xử lý redirect an toàn, phân quyền sau khi chuyển route, và kiểm thử hồi quy.

## 2. Redirect HTTP diễn ra như thế nào?

Một client gọi:

```http
GET /login?next=%2Fdashboard HTTP/1.1
Host: app.example.test
Accept: text/html
```

Sau khi đăng nhập, server có thể trả response:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
Content-Length: 0
```

Trình duyệt nhận `303`, đọc `Location`, rồi tạo **request mới** đến đường dẫn tương ứng:

```http
GET /dashboard HTTP/1.1
Host: app.example.test
```

Sơ đồ luồng:

```text
Trình duyệt                   app.example.test
    |  GET /login?next=...          |
    |------------------------------>|
    |  303 See Other                |
    |  Location: /dashboard         |
    |<------------------------------|
    |  GET /dashboard               |
    |------------------------------>|
    |  200 OK                       |
    |<------------------------------|
```

**Redirect là response cho biết một địa chỉ khác**, không phải việc server tự "đẩy" client tới địa chỉ đó trong cùng một HTTP request. Client quyết định có thực hiện request mới hay không; các HTTP client có thể cấu hình tự theo redirect hoặc không.

### Status code ảnh hưởng method và body

| Status | Ý nghĩa cơ bản | Method/body khi client theo redirect | Nguy cơ cần xem xét |
| --- | --- | --- | --- |
| `301 Moved Permanently` | Tài nguyên chuyển vĩnh viễn | Theo quy tắc tương thích, một số client đổi `POST` thành `GET`; cần kiểm tra hành vi cụ thể | Cache/ghi nhớ redirect ngoài ý muốn, điều hướng tới host khác |
| `302 Found` | Tài nguyên tạm có URI khác | Một số client đổi `POST` thành `GET` | Chuyển sai đích, hiểu nhầm method |
| `303 See Other` | Hướng client lấy tài nguyên khác | Thường dùng `GET` (hoặc `HEAD` nếu thích hợp) cho request tiếp theo | `Location` phải được kiểm soát |
| `307 Temporary Redirect` | Redirect tạm, giữ nguyên method | Không tự thay method; body có thể được gửi lại | Request có body hoặc credential có nguy cơ đi tới nơi không được phép |
| `308 Permanent Redirect` | Redirect vĩnh viễn, giữ nguyên method | Không tự thay method; body có thể được gửi lại | Tác dụng phụ, rò rỉ body, cache redirect lâu dài |

Không được giả định rằng một redirect luôn dùng `GET` hoặc luôn giữ body. Nếu client không thể gửi lại body, nó có thể không tự thực hiện redirect. Cần đọc chính sách của HTTP client và kiểm thử hành vi thực tế.

### Ý nghĩa của `Location`

`Location` chứa một **URI-reference**, có thể là URL tuyệt đối hoặc đường dẫn tương đối:

```http
HTTP/1.1 302 Found
Location: https://accounts.example.test/sign-in
```

```http
HTTP/1.1 303 See Other
Location: ../summary
```

URL tương đối được giải quyết dựa trên URL của request đang được redirect. Giá trị bắt đầu bằng `//other.example.test/path` là tham chiếu **network-path**, có thể chuyển sang host khác dù không có tiền tố `https:`. Không được coi mọi giá trị "không bắt đầu bằng http" là đường dẫn an toàn của chính ứng dụng.

> **Phân biệt trạng thái:** HTTP `302` chỉ thông báo điều hướng; nó không phải bằng chứng user đã được xác thực, không phải bằng chứng đích đáng tin cậy và không tự bảo đảm quyền truy cập ở request tiếp theo.

## 3. Open redirect: khi dữ liệu đầu vào chọn đích không kiểm soát

Ví dụ một ứng dụng nhận tham số `next`:

```http
GET /login?next=https%3A%2F%2Fdestination.example.test%2Fwelcome HTTP/1.1
Host: app.example.test
```

Nếu sau đăng nhập ứng dụng đưa nguyên tham số này vào `Location`:

```http
HTTP/1.1 302 Found
Location: https://destination.example.test/welcome
```

thì caller đã quyết định đích điều hướng. Nếu hệ thống không giới hạn đích theo nghiệp vụ, đó là **open redirect/unvalidated redirect**.

Một open redirect có thể hỗ trợ:

- **Lừa đảo/phishing:** link ban đầu nằm dưới domain quen thuộc rồi chuyển tới trang ngoài.
- **Vượt qua kiểm soát chỉ kiểm tra URL ban đầu:** một service khác tin rằng URL xuất phát từ domain đã được phê duyệt nhưng lại tự theo redirect.
- **Rò rỉ dữ liệu từ chính URL hoặc luồng xác thực:** nếu ứng dụng gắn thông tin bí mật vào URL redirect hoặc callback được cấu hình quá rộng.
- **Gây nhầm lẫn luồng xác thực, thanh toán, đăng xuất:** điều hướng sai ngữ cảnh có thể đánh lừa người dùng hoặc làm hỏng logic.

**Không phải cứ có open redirect là tự động lộ cookie hay access token.** Cookie và Authorization chịu các quy tắc riêng; tác động thực tế phải được phân tích qua URL được tạo, origin đích, cấu hình client và cơ chế đăng nhập.

### Phân biệt ba dạng đầu vào

| Đầu vào cho `next` | Ví dụ | Cách đánh giá |
| --- | --- | --- |
| Tên điểm đến do ứng dụng định nghĩa | `next=dashboard` | Có thể ánh xạ server-side tới một route cố định; dễ kiểm soát |
| Đường dẫn trong ứng dụng | `next=/account` | Có thể chấp nhận nếu validate chặt path, loại bỏ authority và trường hợp mơ hồ |
| URL tùy ý | `next=https://somewhere.example.test` | Chỉ cho phép nếu có nhu cầu thật và đích nằm trong chính sách được phê duyệt |

Một giá trị như `//other.example.test` **không phải đường dẫn local an toàn** dù bắt đầu bằng dấu `/`. Tương tự, chỉ kiểm tra `contains("example.test")` trên chuỗi URL không xác định đúng hostname. Cách viết host gây nhầm lẫn có thể bao gồm userinfo `@`, hostname gần giống, mã hóa, dấu chấm cuối, IDN hoặc khác biệt giữa các URL parser.

## 4. Tư duy về trust boundary: đích và thông tin mang theo

Hãy tách hai yếu tố, vì một ứng dụng có thể kiểm tra đích nhưng vẫn chuyển quá nhiều dữ liệu:

```text
Nguồn dữ liệu không tin cậy
        |
        v
  [Chọn destination] --------> host / scheme / port / path
        |
        |      [Quyết định chuyển tiếp]
        |                |
        v                v
  [Tạo HTTP request] --> Cookie / Authorization / body / Referer / headers
        |
        v
Đích thực tế nhận request và dữ liệu
```

Ở ranh giới này, cần xác định:

1. **Destination policy:** host, origin, route nào được phép? Ai quản lý danh sách?
2. **Credential policy:** credential nào thuộc đích đó? Có được tái dùng giữa các origin không?
3. **Method policy:** request tiếp theo có được giữ method, body hoặc thay đổi trạng thái không?
4. **Transport policy:** có downgrade HTTPS → HTTP không? Có proxy hoặc DNS làm thay đổi địa chỉ kết nối không?
5. **Response policy:** kết quả nhận về có chứa dữ liệu phải lọc, cache riêng hoặc không được trả cho user khác không?

Đổi `Location` và gửi tiếp một request có thể là các bước độc lập: trong redirect phía trình duyệt, browser phát request mới; trong server-side HTTP client, server có thể tự theo `Location`. Cần đặt chính sách tại **đúng thành phần thực sự gửi request tiếp theo**.

## 5. Dữ liệu truy cập có thể đi đâu sau redirect?

Các nguồn nhạy cảm phổ biến:

| Dữ liệu | Xuất hiện ở đâu | Điều gì cần kiểm soát |
| --- | --- | --- |
| Session cookie | `Cookie` request header | Domain, Path, Secure, SameSite và phạm vi site/origin; không sao chép cookie thủ công sang đích lạ |
| Bearer token/API key | `Authorization` hoặc header ứng dụng | Chỉ gắn token với origin/service được cấp quyền; bỏ khi đổi đích không được phê duyệt |
| Thông tin trong query | `?token=...`, `?code=...`, `?returnUrl=...` | Có thể xuất hiện trong history, log, link được chia sẻ; không đặt secret vào URL redirect |
| Thông tin trong path | `/users/.../secret` | Có thể lọt log, analytics hoặc URL tuyệt đối do ứng dụng sinh ra |
| `Referer` | Header ở request chuyển trang | Giá trị phụ thuộc chính sách referrer của browser/client, origin đích và ngữ cảnh |
| Request body | POST/PUT/PATCH payload | `307`/`308` có thể giữ method/body; giới hạn đích và dữ liệu được phép phát lại |
| Header nhận diện proxy | `X-Forwarded-*`, `Forwarded` | Không tin giá trị từ nguồn ngoài; chỉ nhận từ proxy nằm trong trust boundary |
| Cookie/credential từ backend HTTP client | Cookie jar, client interceptor, default headers | Phải scope theo destination; kiểm thử khi client tự theo redirect |

### Không hiểu sai về cookie và Authorization

- **Cookie:** Browser gửi cookie theo quy tắc domain/path/secure và các thuộc tính liên quan. Redirect tới một hostname hoàn toàn khác **không mặc định mang cookie của domain cũ**. Nhưng cookie được đặt phạm vi quá rộng, cùng-site routing hoặc code cố ý copy header vẫn có thể khiến dữ liệu đi sai.
- **Authorization:** Các browser/HTTP client có quy tắc riêng khi redirect sang origin khác; nhiều thư viện bỏ Authorization trên cross-origin redirect. **Không được dựa vào giả định rằng mọi thư viện đều làm vậy**; kiểm tra phiên bản, cấu hình và interceptor thực tế.
- **Header ứng dụng:** `X-Api-Key` hoặc header tùy biến có thể không được client nhận ra là credential. Nếu mã dùng chung một bộ header khi theo redirect, thông tin vẫn có nguy cơ đi theo.
- **Referer:** Chính sách như `no-referrer` hoặc `strict-origin-when-cross-origin` ảnh hưởng mức thông tin gửi sang đích khác. Chính sách browser có thể khác theo cấu hình; không thể coi Referer luôn có URL đầy đủ hay luôn rỗng.

### Ví dụ: rủi ro chuyển tiếp header khi đổi origin

Giả sử backend gọi một dịch vụ đối tác đã được xác thực:

```http
GET /v1/report HTTP/1.1
Host: reports.partner.example.test
Authorization: Bearer <partner-service-token>
Accept: application/json
```

Origin trả:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://archive.partner.example.test/v1/report
Content-Length: 0
```

Nếu HTTP client tự theo redirect và dùng lại Authorization cho origin mới, token của `reports.partner.example.test` có thể bị đưa tới nơi **chưa được cấp quyền**. Dù cả hai host trông cùng thuộc tổ chức, không được suy ra tự động cùng trust boundary. Chính sách nên kiểm tra lại redirect target và chỉ gắn token nếu đích mới được cấu hình rõ cho token ấy.

## 6. Các kiểu redirect làm lộ dữ liệu theo những cách khác nhau

### 6.1. Secret nằm ngay trong URL redirect

```http
HTTP/1.1 302 Found
Location: https://external.example.test/continue?session_token=<sensitive-value>
```

Ở đây vấn đề đã xảy ra **ngay khi server tạo `Location`**; không cần browser tự gửi `Authorization` hay cookie của origin cũ. Khi user theo redirect, đích nhận query chứa giá trị nhạy cảm. URL cũng có thể lưu trong history hoặc log tùy hệ thống.

Giải pháp: không đưa bearer token, session ID hoặc bí mật dài hạn vào URL. Khi bắt buộc truyền mã một lần theo protocol xác thực, phải dùng cơ chế xác minh, phạm vi và thời hạn phù hợp; không coi mã ngắn hạn là không nhạy cảm.

### 6.2. Dữ liệu bị gửi lại do `307`/`308`

```http
POST /upload HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"document":"example"}
```

Một response `307` hoặc `308` có thể khiến client tạo request kế tiếp với cùng method và body. Nếu `Location` tới origin ngoài phạm vi, body có thể vượt ranh giới dữ liệu. Đây là lý do không dùng `307`/`308` một cách tùy tiện cho luồng POST chứa thông tin nhạy cảm.

Với luồng **POST → trang kết quả GET**, `303 See Other` thường phù hợp với mẫu Post/Redirect/Get. Tuy vậy, `303` cũng **không tự bảo vệ** khỏi open redirect hoặc rò rỉ qua URL.

### 6.3. Referer và fragment

Header `Referer` có thể cung cấp thông tin về trang trước cho đích mới, tùy `Referrer-Policy`, loại điều hướng và môi trường client. Không lưu token trong path/query rồi trông chờ browser luôn xóa nó khỏi Referer. Với response nhạy cảm, cân nhắc `Referrer-Policy: no-referrer` và `Cache-Control: no-store`, đồng thời giữ bí mật khỏi URL.

Phần **fragment** sau `#` không được gửi trong HTTP request-target, nhưng có thể tồn tại trong URL trên trình duyệt và được script phía client truy cập. Khi một redirect Location không nêu fragment, quy tắc URI-reference có thể khiến fragment của URL cũ được kế thừa trong URL mới. Vì vậy không dùng fragment như một biện pháp bảo vệ chung cho secret.

### 6.4. HTTPS xuống HTTP

Nếu redirect từ `https://...` sang `http://...`, kết nối kế tiếp có thể không được mã hóa. Một số client/browser có cơ chế giảm rủi ro hoặc chặn trong từng trường hợp, nhưng ứng dụng cần chính sách riêng: **không downgrade** cho các luồng xác thực, thanh toán hoặc truyền dữ liệu nhạy cảm.

## 7. Phân biệt redirect, forward, rewrite và proxy

Cùng là thay đổi nơi xử lý request, nhưng vị trí diễn ra và ranh giới quyền khác nhau:

| Cơ chế | Ai gửi request kế tiếp? | Có response 3xx cho client? | Rủi ro tiêu biểu |
| --- | --- | --- | --- |
| HTTP redirect | Browser hoặc HTTP client sau khi đọc response | Có | Open redirect, chuyển sai origin, replay body, rò rỉ token |
| Server-side internal forward | Thành phần server chuyển xử lý sang handler khác | Thường không | Bỏ qua route middleware hoặc kiểm tra authorization |
| URL rewrite | Proxy/framework thay path/route khi xử lý | Không nhất thiết | Luật phân quyền áp dụng theo path trước rewrite nhưng handler nhận path khác |
| Reverse proxy forwarding | Proxy gửi request lên upstream | Thường không | Copy header/credential không phù hợp, tin `Host`/`X-Forwarded-*` giả |
| Server-side URL fetch | Backend tự dùng HTTP client gọi URL | Không bắt buộc | SSRF; tự theo redirect tới mạng không được phép |

### Internal forward và kiểm soát quyền

Ví dụ middleware kiểm tra quyền ở route `/public/view`, sau đó một quy tắc rewrite đưa request tới handler vốn chỉ dành cho quản trị. Nếu quyền chỉ được kiểm tra ở **đường dẫn ban đầu** mà handler đích không thực thi lại chính sách, có thể xảy ra **authorization bypass**.

```text
Request đến /public/view
        |
        v
Middleware kiểm tra /public/view
        |
        v
Rewrite -> /admin/export
        |
        v
Handler /admin/export: PHẢI tự kiểm tra quyền phù hợp
```

Không phải framework nào cũng có hành vi internal forward giống nhau. Điều quan trọng là xác định **đường đi request thực tế** và bảo đảm handler nhạy cảm có kiểm tra quyền, bất kể route được gọi trực tiếp, rewrite hay forward.

### Reverse proxy và header forwarding

Proxy thường chuyển nhiều header từ client đến upstream, có thể thêm `Forwarded`, `X-Forwarded-Proto`, `X-Forwarded-Host` để báo request gốc. Các giá trị ấy chỉ đáng tin khi được **proxy tin cậy thiết lập/chuẩn hóa**; nếu client có thể tự đưa header vào rồi framework tin chúng, hệ thống có thể tạo absolute URL sai host hoặc đưa ra quyết định bảo mật sai.

Đặc biệt tránh:

- Dùng `Host`/`X-Forwarded-Host` chưa kiểm soát để dựng `Location` tuyệt đối cho email xác minh hoặc đăng nhập.
- Chuyển toàn bộ header inbound, nhất là `Authorization`, `Cookie` và credential nội bộ, tới upstream bất kỳ.
- Tin rằng một path đã được proxy cho qua nghĩa là handler đích không cần phân quyền nữa.
- Tin chỉ vào dấu hiệu `X-Forwarded-For` chưa được kiểm chứng để xác định "request từ mạng nội bộ".

## 8. Phân tích URL đúng để tránh mở redirect

Một hệ thống chỉ muốn trả người dùng về **đường dẫn trong cùng ứng dụng** nên ưu tiên một trong hai chiến lược:

1. **Mapping bằng khóa:** tham số `destination=dashboard` được server ánh xạ thành `/dashboard`.
2. **Relative path có validation chặt:** chỉ chấp nhận cú pháp path đã quy định; loại bỏ URL tuyệt đối, tham chiếu network-path, ký tự điều khiển, backslash và cú pháp mơ hồ.

Không nên áp dụng biểu thức đơn giản như:

```text
if next.startsWith("/") then allow
```

Vì `//other.example.test/page` cũng bắt đầu bằng `/` và có thể được client hiểu là chuyển sang hostname khác. Cũng không nên dựa trên:

```text
if next.contains("example.test") then allow
```

Vì chuỗi này không xác minh đúng hostname và origin.

### Mẫu allowlist theo khóa trong Java

Một API đăng nhập chỉ có vài điểm đến hợp lệ có thể tránh phải parse URL do người dùng gửi:

```java
import java.util.Map;

final class LoginDestination {
    private static final Map<String, String> PATHS = Map.of(
        "dashboard", "/dashboard",
        "profile", "/account/profile",
        "orders", "/orders"
    );

    static String resolve(String key) {
        return PATHS.getOrDefault(key, "/dashboard");
    }
}
```

Ví dụ, khi xử lý đăng nhập thành công, server có thể trả:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
```

Trong ứng dụng thực, cần kiểm tra quyền của user đối với **route đích** độc lập với việc route được chọn qua mapping. Mapping đích không thay thế authorization.

### Nếu nghiệp vụ cần redirect sang bên ngoài

Dùng danh sách **origin** do server quản lý (scheme, host, port) và kiểm tra sau khi parse URL bằng một parser đáng tin cậy. So khớp hostname nguyên vẹn hoặc nhãn DNS với ranh giới chính xác, không dùng `endsWith("example.test")` một cách cẩu thả (vì thiếu ranh giới dấu chấm).

Ví dụ chính sách:

```text
Allowed:
  https://portal.partner.example.test:443
  https://billing.partner.example.test:443

Denied:
  http://portal.partner.example.test
  https://unlisted.partner.example.test
  https://portal.partner.example.test.evil.invalid
```

Cả scheme và port đều thuộc chính sách. Khi có IDN, dấu chấm cuối hoặc các biểu diễn host khác, normalize theo cùng parser và quy tắc canonicalization. Tránh validate bằng một parser rồi phát redirect bằng serializer có cách hiểu URL khác.

## 9. HTTP client phía server: tự theo redirect có thể vượt ranh giới

Với Java, `HttpClient` cung cấp lựa chọn `followRedirects`. Khi tích hợp bên thứ ba và cần kiểm soát đích ở mỗi hop, khởi đầu với chính sách **không tự theo redirect**:

```java
import java.net.http.HttpClient;

HttpClient client = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
```

Sau khi nhận response 3xx, ứng dụng có thể:

1. Đọc `Location` và giải quyết URI tương đối theo URL hiện tại.
2. Validate origin/scheme/port của URL mới theo chính sách server-side.
3. Đánh giá DNS, địa chỉ kết nối thực tế và network egress nếu đích là URL ngoài; đây còn là ranh giới SSRF.
4. Quyết định có gửi lại method, body và header không; chỉ thêm Authorization phù hợp **đích mới đã xác thực**.
5. Giới hạn số hop, kích thước body, timeout và vòng redirect.
6. Chỉ sau khi toàn bộ bước trên thành công mới thực hiện request kế tiếp.

Đây là trình tự thiết kế, chưa phải code production; kiểm soát DNS/peer IP và proxy không thể được thực hiện chỉ bằng cách gọi `URI.getHost()`.

### Vì sao "chỉ cần kiểm tra request đầu" là sai?

Giả sử client thực hiện:

```text
Request đầu:
  https://media.partner.example.test/image/42  (được phép)

Response:
  302 Location: https://other.example.test/download

Request kế tiếp:
  https://other.example.test/download           (chưa được duyệt)
```

Nếu client mặc định tự theo redirect, code chỉ kiểm tra URL đầu **không nhìn thấy chính sách ở hop sau**. Với hệ thống fetch tài nguyên từ URL do người dùng đưa vào, redirect còn có thể kết hợp SSRF nếu target mới trỏ tới mạng nội bộ. Cách phòng vệ đúng cần thực thi ở từng hop **và tại điểm kết nối**.

## 10. Redirect trong OAuth/OIDC và callback xác thực

Trong hệ thống dùng OAuth 2.0/OpenID Connect, thuật ngữ `redirect_uri` có vai trò đặc biệt: authorization server chuyển trình duyệt về URI callback đã đăng ký cho một client sau bước xác thực/đồng ý. Không nên lẫn nó với tham số `next` chung của ứng dụng.

Nếu hệ thống cho phép client chọn `redirect_uri` quá rộng, mã ủy quyền hoặc thông tin trong quá trình xác thực có thể bị đưa tới callback ngoài dự kiến.

### Các ràng buộc cần có

- Đăng ký **redirect URI rõ ràng** và so khớp chính xác theo quy tắc của protocol/loại client; không cho wildcard origin tuỳ ý hoặc mở redirect qua một callback hợp lệ.
- Dùng `state` để liên kết response với request xác thực ban đầu, ngăn nhầm lẫn/CSRF trong luồng OAuth phù hợp; dùng **PKCE** cho authorization-code flow.
- Tránh lưu access token, ID token hoặc session secret vào query của một redirect tổng quát.
- Callback phải có kiểm tra state, token/issuer/audience theo thiết kế và tạo phiên đúng cách.
- Không xây `redirect_uri` từ request `Host` hoặc `X-Forwarded-Host` chưa qua kiểm soát.
- Mọi `next` sau callback chỉ dùng mapping hoặc danh sách đích được phê duyệt, không được biến callback xác thực thành open redirect.

**Lưu ý:** Một số loại OAuth client, chẳng hạn ứng dụng native với loopback callback, có quy tắc đăng ký URI/port riêng trong tiêu chuẩn. Không biến lời khuyên "exact match" thành một so sánh chuỗi tự viết bỏ qua ngoại lệ chính thức của loại client.

## 11. Những hiểu lầm thường gặp

| Nhận định | Đánh giá |
| --- | --- |
| "Redirect bằng 302 luôn an toàn vì không gửi body." | Sai. URL đích vẫn có thể chứa secret, và HTTP client có thể gửi header/cookie theo chính sách riêng. |
| "Đích HTTPS bất kỳ đều an toàn." | Sai. HTTPS bảo vệ truyền tải và xác thực máy chủ khi dùng đúng, không xác nhận đích được nghiệp vụ cho phép. |
| "Open redirect tự động làm lộ toàn bộ cookie của domain gốc." | Sai. Cookie bị giới hạn phạm vi; cần phân tích thật theo domain/path/Secure/SameSite và code. |
| "Nếu URL bắt đầu bằng / thì là local." | Sai. `//host/path` là network-path reference và cần bị chặn khi chỉ cho local path. |
| "Middleware đã kiểm tra quyền ở URL đầu nên internal forward an toàn." | Sai. Handler cuối vẫn cần kiểm tra quyền, kể cả sau rewrite/forward. |
| "Dùng 303 thì không cần kiểm tra Location." | Sai. `303` giúp định nghĩa method của request tiếp theo, không xác thực đích. |
| "HttpClient sẽ tự xóa mọi header nhạy cảm khi đổi host." | Không thể giả định. Tùy thư viện, phiên bản, cấu hình và header tùy biến. |
| "URL đã nằm trong allowlist thì mọi redirect phía sau cũng hợp lệ." | Sai. Từng hop có thể đổi scheme, host, port hoặc IP thực tế. |

## 12. Quan sát qua log và phân tích sự cố

Một nhóm bảo mật cần liên kết được **request ban đầu**, **quyết định redirect/forward**, và **request phát sinh sau đó**. Với reverse proxy, nếu chỉ ghi access log của cạnh ngoài, có thể bỏ qua URL hoặc upstream thực sự được gọi.

Các trường log hữu ích:

- Trace/request ID và ID luồng nghiệp vụ, ví dụ `login-redirect`, `webhook-delivery`, `proxy-forward`.
- HTTP method, status, redirect hop count; route nguồn và route đích đã chuẩn hóa.
- Scheme, hostname, port đích (hạn chế log query); quyết định allow/deny và lý do.
- Với server-side fetch: origin và peer IP đã kiểm tra, số redirect, tên upstream hoặc proxy.
- Có hay không credential được attach theo **loại** (không log giá trị), body replay có được cho phép không.
- Với internal forward: handler cuối, kết quả authorization ở handler đích.

Ví dụ log tổng hợp:

```text
trace=login-101 inbound=/login status=303
destination_kind=LOCAL_KEY destination=dashboard
resolved_path=/dashboard decision=ALLOW

trace=login-102 inbound=/login status=400
destination_kind=EXTERNAL_URL
decision=DENY_UNREGISTERED_DESTINATION

trace=fetch-201 origin=reports.partner.example.test
upstream_status=307 next_origin=archive.partner.example.test
decision=DENY_REDIRECT_ORIGIN authorization_forwarded=false

trace=route-302 inbound_route=/public/view
effective_handler=/admin/export authorization=DENY
```

**Không log giá trị token, session cookie, authorization code, password, payload cá nhân hoặc URL nguyên có query nhạy cảm.** Các lỗi trả về client cũng không nên nêu cấu hình nội bộ hay secret. Những chỉ số đáng theo dõi: tỷ lệ redirect bị từ chối, redirect loop, redirect sang origin khác, số lần chặn chuyển credential, và forward tới route bị từ chối quyền.

### Phân biệt lỗi chính sách với lỗi truyền tải

- `400 Bad Request` hoặc `422 Unprocessable Content` có thể dùng khi đầu vào `next`/URL không đáp ứng định dạng API.
- `403 Forbidden` có thể dùng khi chính sách không cho phép đích/route đã xác định.
- `502 Bad Gateway` hoặc `504 Gateway Timeout` liên quan lỗi upstream khi proxy/fetch, tùy hành vi dịch vụ.
- `3xx` không phải mã lỗi bảo mật; giá trị `Location` và hành vi client mới quyết định tính an toàn.

Mã trạng thái đơn lẻ chưa chứng minh đã có open redirect hoặc lộ credential. Cần đối chiếu response và request tiếp theo cùng quyết định chính sách.

## 13. Ma trận kiểm thử hồi quy

Thực hiện kiểm thử trong môi trường cô lập với domain `.test`/`.invalid`, server giả lập và tài khoản kiểm thử; kiểm soát được log request ở cả client và đích. Không gửi credential thật tới server ngoài quyền kiểm thử.

| Tình huống | Đầu vào hoặc hành vi | Kết quả cần đạt |
| --- | --- | --- |
| Chuyển về trang hợp lệ | `next=dashboard` | `303 Location: /dashboard` qua mapping server-side |
| URL tuyệt đối ngoài allowlist | `next=https://untrusted.example.test` | Từ chối hoặc chuyển về trang mặc định, không tạo `Location` tùy ý |
| Network-path reference | `next=//untrusted.example.test` | Không xem là local path |
| Host trông gần giống allowlist | Tên host chứa chuỗi của domain hợp lệ ở vị trí khác | Không vượt kiểm tra hostname/origin |
| Phân tích URL không thống nhất | Input có userinfo, escape, backslash, control character hoặc encoding mơ hồ | Từ chối hoặc normalize theo một quy tắc thống nhất |
| Redirect chéo origin từ backend | Upstream trả `302 Location` ngoài danh sách | Chặn hop mới, không chuyển credential |
| Request chứa body | Upstream trả `307` hoặc `308` sang đích khác | Không gửi lại body tới origin chưa được cấp phép |
| Redirect loop | Chuỗi `301/302` quay vòng | Dừng ở giới hạn hop; giải phóng kết nối |
| HTTPS downgrade | `https` → `http` trong luồng nhạy cảm | Chặn theo chính sách |
| Callback OAuth | `redirect_uri` ngoài đăng ký hoặc callback open redirect | Từ chối redirect không hợp lệ và kiểm tra state/PKCE theo flow |
| Internal rewrite | Route public tới handler cần quyền cao | Handler đích từ chối user không đủ quyền |
| Forward header | Reverse proxy nhận `X-Forwarded-Host` từ caller ngoài | Không dùng giá trị chưa tin cậy để sinh absolute `Location` |
| Client cookie jar | Redirect sang origin khác trong test harness | Không có cookie/header vượt phạm vi đã cấp phép |
| Thông tin trong URL/referrer | Truy cập route chứa dữ liệu thử nghiệm nhạy cảm | Không phản chiếu secret trong `Location` hoặc log; áp dụng referrer policy phù hợp |
| Redirect có URL tương đối | `Location: ../next` | Resolve đúng theo URL hiện tại và áp dụng policy sau resolve |
| Kiểm thử cache | `301` và response đăng nhập/logout nhạy cảm | Không cache sai ngữ cảnh hoặc ghi nhớ redirect không mong muốn |

Với client HTTP thực, kiểm tra **cả request đã gửi tới đích cuối**: method, authority, cookie, header, body và scheme. Một unit test chỉ kiểm tra hàm validate `next` không đủ phát hiện việc HTTP client tự theo `Location`.

### Các thuộc tính nên kiểm thử tự động

1. Mọi redirect tạo ra từ một tham số bên ngoài đều có đích thuộc policy server-side.
2. Bất kỳ request mới nào sau redirect đều được xác thực đích lại trước khi gửi.
3. Credential được gắn với một destination cụ thể và không được truyền sang destination khác nếu không được cấp quyền.
4. Mọi handler cần quyền đều kiểm tra authorization tại thời điểm thực thi, dù được gọi bằng đường đi nào.
5. Số redirect hop và tài nguyên tiêu thụ được giới hạn; lỗi không gây vòng lặp vô hạn hoặc lộ secret.

## 14. Quy trình rà soát hệ thống thực tế

Khi nhận nhiệm vụ audit một luồng đăng nhập, thanh toán, proxy hay fetch URL:

1. **Vẽ request chain:** inbound URL → ứng dụng → response `Location` hoặc forward → outbound request → handler cuối.
2. **Đánh dấu dữ liệu bên ngoài:** query `next`, `returnUrl`, header `Host`, `X-Forwarded-Host`, callback URL, response `Location` của bên thứ ba.
3. **Xác định thực thể phát request mới:** browser, frontend application, reverse proxy, Java HTTP client hay worker background.
4. **Đọc policy đích:** danh sách local route/origin, logic parse URL, scheme/port, chính sách redirect và quyền route.
5. **Kiểm tra dữ liệu đi theo:** cookie, Authorization, header tùy biến, body, Referer, token trong URL; xác định ngữ cảnh cho phép từng dữ liệu.
6. **Đối chiếu hành vi thực:** log inbound, outbound, handler cuối; kiểm thử các nhánh ngoài dự kiến trong môi trường được cấp quyền.
7. **Khắc phục tại gốc:** mapping đích server-side, validate origin, kiểm soát per-hop, authorization ở handler cuối, giảm quyền của proxy/fetcher.
8. **Chạy kiểm thử hồi quy:** chú trọng 301/302/303/307/308, redirect loop, cross-origin, HTTPS downgrade, URL tương đối và credential forwarding.

Không nên chặn mọi redirect một cách máy móc: redirect hợp lệ là phần bình thường của HTTP, đặc biệt trong login, đổi URL và Post/Redirect/Get. Bảo mật nằm ở **đích được phép, ngữ cảnh quyền và dữ liệu được mang theo**.

## 15. Bài tập tình huống

### Tình huống A — login với tham số `next`

Một ứng dụng sau đăng nhập tạo response:

```http
HTTP/1.1 302 Found
Location: //outside.example.test/welcome
```

Developer kiểm tra tham số `next` có bắt đầu bằng `/` trước khi gán cho `Location`.

**Câu hỏi:** Vì sao kiểm tra đó không đủ? Bạn sẽ thay bằng gì?

**Đáp án gợi ý:** Dấu `//` có thể khiến browser hiểu đây là URL tới host khác. Nên dùng mapping khóa → path nội bộ hoặc parser/validation từ chối network-path, URL tuyệt đối và các cú pháp mơ hồ; route cuối vẫn phải kiểm tra quyền.

### Tình huống B — lấy tài liệu từ đối tác

Backend dùng `Authorization: Bearer ...` để gọi một endpoint được phê duyệt. Endpoint trả `307` sang host khác. Client có cấu hình tự theo redirect.

**Câu hỏi:** Thành phần nào phải quyết định có chuyển token và body không?

**Đáp án gợi ý:** Backend HTTP client hoặc tầng request policy tại nơi thực hiện hop mới. Nó phải kiểm tra origin, scheme/port, quy tắc credential và body replay trước khi gửi. Không được lấy việc URL đầu hợp lệ làm căn cứ cho hop mới.

### Tình huống C — internal forward sau middleware

Một request tới `/report/public` đã qua check quyền xem báo cáo công khai. Một rewrite đưa request tới handler `/report/admin/export`.

**Câu hỏi:** Có nên tin kết quả kiểm tra quyền ở route ban đầu?

**Đáp án gợi ý:** Không. Handler thực thi thao tác nhạy cảm phải kiểm tra đúng quyền ở thời điểm xử lý; rewrite/forward không được biến một route public thành quyền truy cập admin.

### Tình huống D — "redirect ngoài thì cookie bị lộ"?

Một tester thấy `302 Location: https://outside.example.test` và kết luận chắc chắn `Cookie: session=...` của `app.example.test` sẽ bị gửi sang đích ngoài.

**Câu hỏi:** Kết luận đó có chính xác không?

**Đáp án gợi ý:** Chưa. Browser áp dụng phạm vi cookie và các thuộc tính. Cần kiểm tra request thực tế, cookie domain/path và liệu code/HTTP client có tự copy cookie hay không. Tuy vậy redirect ngoài không kiểm soát vẫn là rủi ro riêng.

### Tình huống E — response có `303`

Backend xử lý POST rồi trả `303 Location: /success`. Một người nhận xét `303` an toàn tuyệt đối vì request kế tiếp là GET.

**Câu hỏi:** Điều gì còn phải kiểm tra?

**Đáp án gợi ý:** Kiểm tra tính hợp lệ của `Location`, quyền tại `/success`, secret trong URL và Referer, cache với dữ liệu nhạy cảm. `303` làm rõ luồng method, không thay thế kiểm soát đích và phân quyền.

## 16. Ghi nhớ và tài liệu tham khảo

Chuyển hướng và chuyển tiếp là cơ chế bình thường của HTTP nhưng có thể vượt **ranh giới tin cậy** khi đầu vào bên ngoài chọn đích hoặc dữ liệu truy cập được mang theo không đúng phạm vi. Cần luôn phân biệt: **đích nào được phép? ai phát request tiếp theo? credential/body nào có thể đi cùng? handler cuối kiểm tra quyền ở đâu?**

Checklist ngắn khi thiết kế:

- Ưu tiên **destination key** do server ánh xạ thành route rõ ràng.
- Validate `Location`/URL bằng parser, nhận diện cả URL tương đối và network-path.
- Kiểm soát origin, scheme, port và mọi redirect hop của HTTP client phía server.
- Chỉ chuyển cookie, Authorization, token, body sang đích được cấp quyền.
- Kiểm tra authorization tại handler cuối dù có forward/rewrite/proxy.
- Giới hạn redirect, timeout và response; log quyết định chính sách mà không ghi secret.
- Đưa các ca cross-origin, redirect method/body và URL mơ hồ vào bộ kiểm thử hồi quy.

Tài liệu nền:

- **RFC 9110 — HTTP Semantics:** trường `Location`, `Referer`, status `301`, `302`, `303`, `307`, `308` và hành vi redirect.
- **RFC 3986 — URI Generic Syntax:** URI-reference, relative reference, authority và cách giải quyết URL.
- **RFC 9112, RFC 9113, RFC 9114:** biểu diễn thông điệp HTTP/1.1, HTTP/2 và HTTP/3.
- **OWASP Unvalidated Redirects and Forwards Cheat Sheet:** hướng dẫn phòng ngừa open redirect và forward.
- **OWASP OAuth 2.0 Cheat Sheet / OAuth 2.0 Security Best Current Practice:** kiểm soát `redirect_uri`, `state`, PKCE và các ranh giới của luồng xác thực.
