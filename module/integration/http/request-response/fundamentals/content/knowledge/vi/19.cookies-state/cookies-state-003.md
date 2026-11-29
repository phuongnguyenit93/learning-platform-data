# Tên, giá trị và phạm vi áp dụng theo Domain hoặc Path

Một cookie không chỉ là chuỗi `name=value`. Để quyết định **cookie được lưu dưới tên gì, mang giá trị nào và được gửi đến những request nào**, user agent còn lưu metadata về **Domain**, **Path**, thời hạn, thuộc tính an toàn và đôi khi cả phân vùng lưu trữ. Trong đó, **Domain xác định phạm vi host** còn **Path xác định phạm vi đường dẫn**. Hiểu sai hai thuộc tính này dễ gây lỗi “đã login nhưng request sau không có cookie”, gửi cookie không cần thiết cho nhiều endpoint, xung đột cookie cùng tên và thậm chí rủi ro chiếm phiên.

Ví dụ, response từ `https://app.example.com/login` gửi:

```http
HTTP/1.1 200 OK
Set-Cookie: theme=dark; Path=/settings; Max-Age=2592000; Secure; SameSite=Lax
Set-Cookie: __Host-sid=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

Browser có thể lưu **hai cookie khác nhau**. Ở `GET https://app.example.com/settings/profile`, nó có thể gửi cả `theme` và `__Host-sid`. Ở `GET https://app.example.com/orders`, cookie `theme` không còn khớp Path, nhưng `__Host-sid` vẫn có thể đi theo. Ở `GET https://api.example.com/orders`, **cookie host-only của `app.example.com` không tự được gửi** chỉ vì hai host cùng kết thúc bằng `example.com`.

Bài thuộc chương **Cookie và trạng thái** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Theo phạm vi module, ta sẽ đọc đầy đủ hành trình HTTP request–response qua URL, method, status code, headers, body, phiên bản HTTP và kết nối; thực hành chẩn đoán cache, redirect, content negotiation và lỗi truyền tải. Trọng tâm riêng của bài này là **tên, giá trị, Domain và Path**, đồng thời đặt chúng vào bối cảnh session, trình duyệt, proxy và bảo mật.

Sau bài học, bạn có thể:

- Phân biệt **cookie name**, **cookie value** và **cookie attributes**; đọc đúng `Set-Cookie` response so với `Cookie` request.
- Giải thích **host-only cookie** khi không có Domain và **domain-scoped cookie** khi có Domain hợp lệ.
- Áp dụng quy tắc **domain matching**, **path matching** và **default-path** cho các URL cụ thể, tránh nhầm tiền tố chuỗi đơn thuần.
- Hiểu vì sao cookie **không bị phân tách theo port** như origin, và vì sao `Secure`, `SameSite`, CORS hoặc browser privacy policy vẫn có thể ngăn gửi cookie dù Domain/Path khớp.
- Phân tích trường hợp **hai cookie cùng tên ở các Path/Domain khác nhau**, rủi ro cookie shadowing, session fixation và cách dùng prefix `__Host-`/`__Secure-`.
- Đặt, cập nhật, xóa cookie bằng scope thích hợp; thực hành với cURL cookie jar, Java `CookieManager`, Servlet và browser DevTools.
- Không dùng Domain/Path thay cho authentication, authorization, CSRF/XSS protection hoặc quản lý session.

## 1. Cấu trúc cookie: name=value và metadata về phạm vi

Một response có thể gửi cookie bằng `Set-Cookie`:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/docs; Max-Age=3600; Secure; SameSite=Lax
```

Tách thành các phần:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| **Tên cookie** | `locale` | Tên định danh cho cookie-pair |
| **Giá trị cookie** | `vi` | Dữ liệu mà client sẽ gửi lại |
| **Domain** | `example.com` | Phạm vi host mà cookie có thể áp dụng |
| **Path** | `/docs` | Phạm vi request path mà cookie có thể áp dụng |
| **Max-Age** | `3600` | Thời hạn tồn tại tính theo giây |
| **Secure** | Có | Hạn chế gửi qua kênh không bảo mật |
| **SameSite** | `Lax` | Hạn chế theo ngữ cảnh site của request |

Khi cookie phù hợp với request, browser gửi **Cookie**:

```http
GET /docs/guide HTTP/1.1
Host: docs.example.com
Cookie: locale=vi

```

Trong `Cookie` **không có** `Domain`, `Path`, `Max-Age`, `Secure` hay `SameSite`. Browser đã dùng các thuộc tính đó để **chọn cookie trước khi gửi**.

**Đây là ranh giới rất quan trọng:** server nhận được `Cookie: locale=vi` nhưng không thể tự suy ra từ request header ấy rằng cookie ban đầu được đặt bằng `Domain=example.com` hay `Path=/docs`. Server chỉ biết cặp name/value nhận được, còn scope lưu trữ thuộc về user agent.

## 2. Hai header khác chiều: Set-Cookie và Cookie

| Câu hỏi | `Set-Cookie` | `Cookie` |
|---|---|---|
| Ai thường gửi? | Server trong HTTP **response** | Browser/client trong HTTP **request** |
| Chứa gì? | **Một** cookie-pair kèm các attribute | **Một hoặc nhiều** cookie-pairs |
| Dùng làm gì? | Tạo, cập nhật, xóa cookie ở client | Truyền những cookie phù hợp về server |
| Có Domain và Path? | Có thể có | Không dưới dạng attribute |
| Có thể có nhiều field? | Có, **mỗi cookie dùng field riêng** | Có thể truyền nhiều cặp theo cú pháp Cookie |
| Là bằng chứng user đã được xác thực? | Không | Không; server phải xác minh SID/token |
| Có bắt buộc ở mọi response/request? | Không | Không; chỉ gửi khi phù hợp và policy cho phép |

Để đặt hai cookie, làm như sau:

```http
HTTP/1.1 200 OK
Set-Cookie: theme=dark; Path=/; Max-Age=2592000; SameSite=Lax
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax

```

Không gộp thành:

```http
Set-Cookie: theme=dark; Path=/, __Host-sid=opaque-id; Path=/
```

vì **`Set-Cookie` không phải một header danh sách có thể gộp bằng dấu phẩy**; ví dụ `Expires=Wed, 09 Jun 2027 10:18:14 GMT` tự chứa dấu phẩy. Khi cả hai cookie được chọn, request có thể mang:

```http
Cookie: theme=dark; __Host-sid=opaque-id
```

**Không copy toàn bộ Set-Cookie sang Cookie.** Các attribute chỉ nằm ở chiều response. Mỗi lần client chuẩn bị request mới, cookie jar sẽ tự quyết định cặp nào được gửi.

## 3. Tên cookie: giới hạn cú pháp, phân biệt hoa/thường và quy ước đặt tên

**Cookie name** là token nhận diện một cookie. Theo các quy tắc tương thích với RFC 6265 và cú pháp HTTP token, tên nên dùng ký tự ASCII dễ tương thích, chẳng hạn chữ cái, số, dấu gạch ngang và gạch dưới.

Ví dụ dễ dùng:

```http
Set-Cookie: locale=vi; Path=/
Set-Cookie: cart_ref=C17; Path=/
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly
```

Các điều cần nhớ:

1. **Cookie name phân biệt chữ hoa và chữ thường** theo ngữ nghĩa tên/value. `SID` và `sid` không mặc nhiên là một tên.
2. **Không dùng dấu cách hoặc ký tự phân tách HTTP như `;`, `=` làm một phần của tên tùy tiện**. `=` phân chia name và value.
3. Tên cookie được dùng trong scope lưu trữ, không phải một biến toàn cục duy nhất của website.
4. Tránh các tên dễ xung đột như `id`, `token` nếu cùng site chứa nhiều ứng dụng/subdomain; tên rõ vai trò giúp debug.
5. **Prefix đặc biệt** như `__Secure-` hoặc `__Host-` có quy tắc browser riêng. Với loại cookie cần bảo mật, không tạo tên có prefix nhưng bỏ các attribute bắt buộc.
6. Không dùng tên cookie làm nguồn authorization: `Cookie: role=admin` chỉ là dữ liệu client có thể khai.

### 3.1. Tên giống nhau nhưng scope khác nhau

Một browser có thể giữ:

```text
name=theme, value=dark,  domain=app.example.com, path=/
name=theme, value=light, domain=app.example.com, path=/settings
```

Đây không nhất thiết là cùng một bản cookie. Khi request `/settings`, **cả hai** có thể được chọn và gửi; server phải xử lý trường hợp trùng tên một cách nhất quán thay vì mặc định luôn có duy nhất một `theme`.

## 4. Giá trị cookie: giữ nhỏ, có cấu trúc được kiểm soát, không tự tin cậy

Cookie value thường là chuỗi dữ liệu ngắn. Theo cú pháp cookie tương thích phổ biến, không thể nhét tùy ý dấu xuống dòng, dấu `;` hoặc mọi ký tự Unicode thô vào một cookie-pair rồi chắc chắn mọi browser sẽ hiểu đúng.

Ví dụ đơn giản:

```http
Set-Cookie: locale=vi; Path=/; SameSite=Lax
Set-Cookie: theme=dark; Path=/
Set-Cookie: cartRef=C-17; Path=/; Secure
```

Với dữ liệu phức tạp, có thể dùng **percent-encoding** hoặc **base64url** theo hợp đồng ứng dụng, nhưng cần nhớ:

- Browser **không có nghĩa vụ tự giải mã percent-encoding** theo cách URL thông thường cho mọi cookie.
- Encoding **không phải mã hóa** và không bảo vệ tính bí mật.
- Không dùng dữ liệu cookie trực tiếp để ghép SQL, HTML hoặc câu lệnh khác khi chưa validate/escape theo ngữ cảnh.
- Cookie có giới hạn kích thước/số lượng tùy user agent, thường khoảng vài KiB mỗi cookie; đừng lưu một business object lớn trong cookie.
- Cookie được gửi lại theo request có scope phù hợp, nên giá trị quá dài làm tăng băng thông và có thể làm header vượt giới hạn proxy/server.

### 4.1. Cookie value do client kiểm soát

Một request thủ công có thể chứa:

```http
GET /admin HTTP/1.1
Host: app.example.com
Cookie: userId=u42; role=admin

```

Server **không được** kết luận caller là admin chỉ vì `role=admin`. Để xác thực, cần session ID khó đoán được server tạo rồi tra session store, hoặc token được kiểm chứng chữ ký/expiry/audience theo thiết kế. Sau đó vẫn cần authorization của resource.

### 4.2. Cookie session ID khác cookie preference

| Cookie | Value thường là gì? | Cách xử lý đúng |
|---|---|---|
| `locale=vi` | Preference do client gửi | Validate trong danh sách ngôn ngữ hỗ trợ |
| `theme=dark` | Preference giao diện | Không dùng làm quyền truy cập |
| `cartRef=C17` | Định danh giỏ hàng | Kiểm tra quyền sở hữu/cart capability |
| `__Host-sid=opaque-id` | Bearer credential đại diện phiên | Tra/xác minh, kiểm tra expiry/revocation |
| `auth=signed-token` | Token có chữ ký | Kiểm chứng chữ ký và claim theo policy |

**Token ký số không tự được mã hóa**: người giữ JWT có thể đọc payload thông thường nếu không có encryption. Không lưu password hay dữ liệu cá nhân không cần thiết vào cookie chỉ vì “đã ký”.

## 5. Phạm vi áp dụng = chọn cookie theo host + path + các điều kiện khác

Để quyết định cookie có được gửi với request hay không, user agent xem nhiều điều kiện:

```mermaid
flowchart TD
    A["Chuẩn bị request HTTP đến một URL"] --> B{"Cookie còn hạn và được phép dùng?"}
    B -->|Không| X["Không đưa cookie vào request"]
    B -->|Có| C{"Host có khớp Domain/host-only?"}
    C -->|Không| X
    C -->|Có| D{"Request path có khớp Path?"}
    D -->|Không| X
    D -->|Có| E{"Secure, SameSite, partition, privacy policy phù hợp?"}
    E -->|Không| X
    E -->|Có| F["Thêm name=value vào Cookie request header"]
    F --> G["Server xác minh giá trị và quyền"]
```

Ta có thể tóm tắt:

**Đủ điều kiện gửi cookie** = còn hạn + scope host hợp lệ + scope path hợp lệ + các ràng buộc truyền (Secure, SameSite, browser policy, partition, credentials mode...) đều cho phép.

Điều kiện **Domain/Path là cần nhưng chưa đủ**. Một cookie host/path khớp vẫn có thể không được gửi vì `Secure`, `SameSite`, block third-party cookie, cookie jar policy hoặc request JS có credentials mode không phù hợp.

### 5.1. URL nào được đem ra so sánh?

Xét `https://app.example.com:8443/settings/profile?tab=privacy#details`:

| Phần URL | Giá trị | Liên quan cookie scope |
|---|---|---|
| Scheme | `https` | Liên quan `Secure` và SameSite schemeful |
| Host | `app.example.com` | So với Domain/host-only |
| Port | `8443` | **Không** là thành phần phân biệt Domain/Path cookie |
| Path | `/settings/profile` | So với `Path` |
| Query | `tab=privacy` | Không phải thành phần của path-match |
| Fragment | `details` | Không gửi trong HTTP request target, không dùng chọn cookie |

**Không coi Domain/Path là cách mô tả toàn bộ origin.** Origin thông thường gồm **scheme + host + port**; cookie scope dùng cơ chế khác.

## 6. Không có Domain: cookie host-only

Nếu response từ `https://app.example.com/login` có:

```http
Set-Cookie: sid=opaque-a; Path=/; Secure; HttpOnly; SameSite=Lax
```

và **không có attribute Domain**, cookie có **host-only flag**. Nó gắn với host tạo cookie, trong ví dụ là `app.example.com`.

Giả sử các điều kiện khác đều cho phép:

| Request đích | Host-only `sid` có được gửi? | Vì sao |
|---|---|---|
| `https://app.example.com/account` | **Có** | Host khớp chính xác |
| `https://app.example.com:8443/account` | **Có thể** | Cookie không dùng port làm boundary; các điều kiện khác vẫn áp dụng |
| `https://api.example.com/account` | **Không** | Host khác, dù cùng domain cha |
| `https://example.com/account` | **Không** | Host khác |
| `https://sub.app.example.com/account` | **Không** | Subdomain khác |
| `http://app.example.com/account` | **Không** đối với cookie này | `Secure` không cho gửi qua HTTP không bảo mật thông thường |

Vì cookie `sid` là `Secure`, ô HTTP trong bảng bị loại bởi **Secure**, không phải do host-only. Nếu cookie không có Secure, rủi ro bị gửi trên HTTP phụ thuộc điều kiện kết nối/browser.

### 6.1. Host-only an toàn hơn trong phạm vi nào?

Host-only giảm khả năng cookie bị gửi tới các subdomain không cần thiết và giúp giới hạn sự phụ thuộc vào ứng dụng khác. Tuy nhiên:

- Host-only **không phải authorization**; resource vẫn kiểm tra quyền.
- Cùng host với path khác có thể cùng nhận cookie nếu Path phù hợp.
- Cookie không tách biệt theo port như origin.
- Attacker chiếm được host hoặc khai thác XSS vẫn có thể gây rủi ro.

Với session cookie của một ứng dụng, **bắt đầu bằng host-only nếu kiến trúc cho phép** là một lựa chọn thường tốt hơn mở rộng Domain không cần thiết.

## 7. Có Domain: domain-scoped cookie và quy tắc domain-match

Khi response từ `app.example.com` đặt:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; SameSite=Lax
```

cookie được gắn với phạm vi domain hợp lệ. User agent có thể gửi nó tới `example.com` và các subdomain phù hợp, ví dụ `app.example.com` hoặc `docs.example.com`, nếu các điều kiện khác cũng thỏa.

### 7.1. Quy tắc domain matching ở mức thực hành

Đối với domain cookie, request host được xem là khớp nếu:

1. **Host trùng domain cookie**, hoặc
2. **Host có domain cookie như một hậu tố được ngăn bởi dấu chấm** và host là dạng tên miền thích hợp.

Ví dụ với `Domain=example.com`:

| Request host | Khớp? | Giải thích |
|---|---|---|
| `example.com` | Có | Trùng domain |
| `app.example.com` | Có | Hậu tố `.example.com` |
| `a.b.example.com` | Có | Subdomain nhiều cấp |
| `notexample.com` | **Không** | Không có dấu chấm phân cách trước `example.com` |
| `example.com.attacker.net` | **Không** | Kết thúc bằng `attacker.net`, không phải `example.com` |
| `otherexample.com` | **Không** | Hậu tố chuỗi không đủ; phải xét label boundary |
| `example.net` | **Không** | Domain khác |

**Đừng dùng kiểm tra `host.endsWith("example.com")` đơn thuần** để quyết định cookie/domain trust. `notexample.com` cũng có thể kết thúc bằng cùng chuỗi, nhưng không phải subdomain hợp lệ của `example.com`.

### 7.2. Domain attribute phải hợp lệ với host phát cookie

Server tại `app.example.com` không được tự đặt cookie cho domain không liên quan:

```http
Set-Cookie: sid=opaque; Domain=unrelated.net; Path=/; Secure
```

User agent phù hợp sẽ không chấp nhận Domain không domain-match host hiện tại. Cũng không thể đặt cookie cho `com` như một miền công cộng để chia sẻ với mọi website.

### 7.3. Dấu chấm đầu Domain

Ví dụ:

```http
Set-Cookie: locale=vi; Domain=.example.com; Path=/
```

Dấu chấm đầu trong Domain **được bỏ qua khi xử lý theo RFC 6265**; thực tế nó được hiểu tương tự `Domain=example.com`. Đừng cho rằng dấu chấm đầu tạo loại cookie “chỉ subdomain mà không gồm root domain”.

**Domain=example.com** không có nghĩa chỉ áp dụng cho `www.example.com`; nó cũng có thể áp dụng tại chính `example.com`.

### 7.4. Domain không giống redirect hoặc URI path

`Domain=example.com` chỉ xác định scope host của cookie. Nó **không tự cho phép ứng dụng đọc tài nguyên ở các subdomain khác** và không thay đổi method/URI. Khi browser GET `https://docs.example.com/help`, server docs chỉ nhận cookie nếu user agent cho phép; còn request có thành công hay không là do resource và quyền.

## 8. Public suffix: không thể biến cookie thành cookie của cả Internet

**Public suffix** là các miền mà user agent không nên cho website thông thường đăng ký cookie chia sẻ quá rộng, ví dụ TLD `com` hoặc những domain chia sẻ theo danh sách public suffix.

Phản ví dụ:

```http
Set-Cookie: x=1; Domain=com; Path=/
```

Nếu được chấp nhận, website có thể ảnh hưởng đến các host hoàn toàn không liên quan dưới `.com`, gây rủi ro nghiêm trọng. Các browser hiện đại áp dụng public suffix restrictions, cùng các quy tắc của nền tảng.

Lưu ý:

- Danh sách public suffix không chỉ gồm TLD một nhãn. Một số hậu tố nhiều nhãn được quản lý theo chính sách.
- “Registrable domain” thường được dùng để xác định site/cookie policy, nhưng **không thay thế bước kiểm tra Domain match**.
- Không hardcode rằng cứ sau dấu chấm thứ hai là “domain cha được phép”; các miền có nhiều cấp và public suffix đặc biệt.
- Các môi trường local, IP literal, intranet hostname có ngoại lệ/khác biệt user agent; hãy kiểm thử chính xác môi trường đích thay vì áp dụng quy tắc chuỗi đơn giản.

Dùng `Domain` một cách có chủ đích trong hệ thống đa subdomain. **Một server không có quyền sở hữu domain liên quan không thể yêu cầu browser cấp cookie cho domain đó**.

## 9. Domain không phân biệt port, Path không phân biệt query

So sánh hai URL:

```text
https://app.example.com:443/account?tab=profile
https://app.example.com:8443/account?tab=billing
```

Cookie host-only dành cho `app.example.com`, `Path=/account` có thể phù hợp với **cả hai** nếu các điều kiện khác thỏa, dù chúng là hai origin khác port.

Điều này có hệ quả:

- **Không dùng hai port trên cùng host làm ranh giới cookie bảo mật.**
- **Không dùng query parameter để ngăn/gửi cookie**: `/account?tab=profile` vẫn có request path `/account`.
- Cookie scope không dựa trên URL fragment như `#settings` vì fragment không nằm trong HTTP request target gửi origin.
- `Secure` áp dụng thêm điều kiện kênh truyền; SameSite có xét site context; không coi sự khớp host/path là đủ tuyệt đối.

### 9.1. Same-origin, same-site và Domain là ba phép xét khác nhau

| Khái niệm | Căn cứ điển hình | Ví dụ |
|---|---|---|
| **Origin** | scheme + host + port | `app.example.com:443` khác `app.example.com:8443` |
| **Site** | scheme + registrable domain theo quy tắc browser hiện đại | `app.example.com` và `api.example.com` cùng scheme có thể same-site |
| **Cookie Domain scope** | host-only hoặc domain-match | Cookie Domain=example.com có thể gửi tới cả hai subdomain |
| **Cookie Path scope** | path-match của request path | `Path=/account` không gửi tới `/cart` |

Một request có thể **same-site nhưng cross-origin**. CORS và cookie Domain/Path phải được thiết kế riêng; không lấy việc “same-site” làm bằng chứng cookie host-only sẽ tự qua subdomain.

## 10. Path match: không phải chỉ là startsWith

Khi request host đủ điều kiện, user agent tiếp tục kiểm tra **request path** so với Path đã lưu. Theo [RFC 6265, mục 5.1.4](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.1.4), path-match thỏa nếu:

1. Request path **bằng đúng** cookie-path; hoặc
2. Cookie-path là **tiền tố** của request path và **cookie-path kết thúc bằng `/`**; hoặc
3. Cookie-path là **tiền tố** của request path và **ký tự đầu tiên của phần còn lại là `/`**.

Ví dụ với `Path=/docs`:

| Request path | Khớp? | Lý do |
|---|---|---|
| `/docs` | **Có** | Bằng đúng Path |
| `/docs/` | **Có** | Sau tiền tố là dấu `/` |
| `/docs/setup` | **Có** | Phần còn lại bắt đầu bằng `/` |
| `/docs-v2` | **Không** | Phần còn lại bắt đầu bằng `-` |
| `/docs2` | **Không** | Phần còn lại bắt đầu bằng chữ số |
| `/doc` | **Không** | Path không phải tiền tố phù hợp |
| `/Docs` | **Không** | Path matching phân biệt chữ hoa/thường |

Với `Path=/docs/`:

| Request path | Khớp? |
|---|---|
| `/docs` | **Không** |
| `/docs/` | **Có** |
| `/docs/setup` | **Có** |
| `/docs-v2` | **Không** |

Hai Path `/docs` và `/docs/` **không tương đương**. Thêm dấu slash cuối có thể khiến một request đến `/docs` không mang cookie mà `/docs/` lại có.

### 10.1. Path=/admin không khớp /administrator

Một lỗi code phổ biến:

```java
// Sai khi dùng cho mô phỏng cookie path-match:
boolean match = requestPath.startsWith(cookiePath);
```

Với `cookiePath="/admin"`, đoạn code sẽ trả true cho `/administrator`. Quy tắc đúng cần xét **ranh giới dấu slash**. Hãy để cookie jar của user agent/library thực hiện thuật toán theo chuẩn thay vì tự viết một startsWith đơn giản.

### 10.2. Path match là việc phía client gửi cookie, không phải xác thực đường dẫn

Nếu cookie `sid` có `Path=/admin`, user agent thường không gửi nó tới `/profile`. Nhưng điều này **không ngăn một caller tự tạo `Cookie: sid=...` với cURL** hoặc vượt qua quyền từ server. Authorization phải kiểm tra ở phía server, không dựa vào sự vắng mặt cookie do browser áp đặt.

## 11. Path mặc định khi Set-Cookie không ghi Path

Nhiều developer nghĩ bỏ `Path` tương đương `Path=/`. **Không phải lúc nào cũng đúng.** User agent tính **default-path** dựa trên request URI đã tạo response.

Quy tắc thực hành theo RFC 6265:

- Nếu request path rỗng, không bắt đầu bằng `/` hoặc chỉ có tối đa một dấu slash, default-path là `/`.
- Nếu request path có nhiều dấu slash, lấy phần **từ đầu đến trước dấu slash cuối cùng**.

Ví dụ:

| Request URL tạo Set-Cookie không có Path | Default-path |
|---|---|
| `https://app.example.com/` | `/` |
| `https://app.example.com/login` | `/` |
| `https://app.example.com/account` | `/` |
| `https://app.example.com/account/settings` | `/account` |
| `https://app.example.com/account/settings/profile` | `/account/settings` |
| `https://app.example.com/docs/guide/` | `/docs/guide` |
| `https://app.example.com/a/b?mode=1` | `/a` |

**Query không tham gia phép tính default-path.** Server `/account/settings` có thể vô tình đặt preference cookie chỉ gửi trong `/account` nếu không khai báo Path. Với session cookie dành cho toàn ứng dụng, thường nên đặt `Path=/` rõ ràng.

### 11.1. Một tình huống “đăng nhập thành công nhưng không có cookie”

Giả sử server đặt session ở response `POST /account/login` mà không có Path:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-id; Secure; HttpOnly; SameSite=Lax

```

Default-path có thể là `/account`. Browser gửi SID tới `/account/me` nhưng **không gửi đến `/orders`**. Khi client truy cập `/orders` và nhận `401`, nguyên nhân có thể là **Path default**, không phải server tự quên đăng nhập.

Khắc phục: xem hợp đồng đăng nhập và cấu hình session cookie Path nhất quán, thường `Path=/` nếu toàn bộ ứng dụng cần phiên; đồng thời giữ Domain/host-only và các thuộc tính bảo mật thích hợp.

## 12. Scope matrix: kết hợp Domain và Path để chọn request

Giả sử tất cả các cookie còn hạn, đang truy cập qua HTTPS, SameSite và browser policy đều cho phép:

| Cookie đặt từ `https://app.example.com` | `GET app.example.com/settings` | `GET app.example.com/orders` | `GET api.example.com/settings` | `GET docs.example.com/settings` |
|---|---|---|---|---|
| `a=1; Path=/` (host-only) | Có | Có | Không | Không |
| `b=2; Path=/settings` (host-only) | Có | Không | Không | Không |
| `c=3; Domain=example.com; Path=/` | Có | Có | Có | Có |
| `d=4; Domain=example.com; Path=/settings` | Có | Không | Có | Có |
| `e=5; Domain=app.example.com; Path=/orders` | Không | Có | Không | Không |

**Quan trọng:** bảng chỉ minh họa **Domain/Path matching**. Trong thế giới thực, cookie có `Secure` không gửi qua HTTP thông thường; SameSite/third-party policies, partition key và credentials mode còn có thể loại cookie khỏi request.

### 12.1. Mô hình quyết định một cookie có được gửi

```mermaid
sequenceDiagram
    participant S as Server app.example.com
    participant B as Browser cookie jar
    participant A as API api.example.com
    S-->>B: Set-Cookie: pref=vi; Domain=example.com; Path=/docs
    Note over B: Lưu cookie với domain/path scope
    B->>A: GET /docs/help qua HTTPS
    Note over B: Domain khớp; Path /docs khớp; xét thêm policy
    A-->>B: 200 OK
    B->>A: GET /cart qua HTTPS
    Note over B: Domain khớp nhưng Path /docs không khớp
    A-->>B: 200 OK
```

Sơ đồ đơn giản hóa: request `GET /docs/help` có thể mang `Cookie: pref=vi`, còn `GET /cart` thông thường không. Server không cần “gọi ngược” sang browser để lấy cookie; user agent **chủ động chọn và đính kèm theo request**.

## 13. Hai cookie cùng tên ở nhiều Path/Domain: lỗi khó thấy

Một browser có thể lưu hai cookie cùng tên nhưng khác scope:

```http
Set-Cookie: sid=host-wide; Path=/; Secure; HttpOnly
Set-Cookie: sid=settings-only; Path=/settings; Secure; HttpOnly
```

Khi `GET /settings`, user agent có thể gửi:

```http
Cookie: sid=settings-only; sid=host-wide
```

Nhưng **không được dựa vào thứ tự này**. RFC 6265 mô tả user agent có thể ưu tiên Path dài hơn và creation time trong cách sắp xếp, nhưng server vẫn **không được trông cậy vào thứ tự Cookie header**, đặc biệt qua các client/proxy/framework khác nhau.

### 13.1. Vì sao server khó phân biệt?

Request `Cookie` chỉ gửi name/value; **không gửi Path/Domain của từng cặp**. Nếu request có hai `sid`, server nhận hai giá trị mà không biết chắc cặp nào xuất phát từ Path `/` hay `/settings`. Một framework có thể chọn cặp đầu, cặp cuối hoặc ánh xạ không giữ duplicates.

Hậu quả có thể là:

- Người dùng lúc đăng nhập được, lúc bị `401` tùy path.
- Session cookie bị cookie khác cùng tên **che khuất** (*cookie shadowing*).
- Hệ thống đọc nhầm token cũ/ẩn danh thành phiên xác thực.
- Log/debug khó xác định cookie được đặt bởi endpoint nào.

### 13.2. Phòng tránh trùng tên cookie

1. Dùng tên cookie riêng cho các vai trò khác nhau, ví dụ `__Host-sid` và `locale`.
2. Giữ session cookie có **một scope nhất quán** và kiểm soát domain.
3. Dùng `__Host-` và host-only scope khi kiến trúc cho phép.
4. Khi migration, xóa các cookie cũ ở đúng Domain/Path nếu biết scope.
5. Xác minh SID/expiry/owner server-side; không chọn role dựa trên một cookie chưa xác minh.
6. Không dựa vào “cookie đầu tiên cùng tên luôn đúng” để xác thực.

## 14. Đặt lại cookie và xóa cookie: scope phải nhất quán

Server có thể gửi Set-Cookie mới để **cập nhật cookie đang lưu**, nhưng cách cookie được xác định liên quan tên và phạm vi Domain/Path (và có thể thêm partition key với partitioned cookies).

Đặt cookie:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/docs; Max-Age=3600; Secure
```

Cập nhật cùng tên và scope:

```http
Set-Cookie: locale=en; Domain=example.com; Path=/docs; Max-Age=3600; Secure
```

Yêu cầu xóa theo scope tương ứng:

```http
Set-Cookie: locale=; Domain=example.com; Path=/docs; Max-Age=0; Secure
```

Nếu đổi thành `Path=/`, browser có thể coi đó là cookie khác; **cookie `locale` ở `/docs` vẫn còn**.

### 14.1. Một bảng thao tác cụ thể

| Cookie đã lưu | Set-Cookie mới | Kết quả kỳ vọng về scope |
|---|---|---|
| `x=1; Path=/` | `x=2; Path=/` | Cập nhật cùng name/path/domain |
| `x=1; Path=/docs` | `x=2; Path=/` | Có thể tồn tại hai cookie tên `x` theo Path khác |
| `x=1; Path=/docs` | `x=; Path=/docs; Max-Age=0` | Yêu cầu xóa cookie `x` ở `/docs` |
| `x=1; Domain=example.com; Path=/` | `x=; Domain=example.com; Path=/; Max-Age=0` | Xóa theo scope domain-scoped đã đặt |
| `__Host-sid=...; Path=/; Secure` | `__Host-sid=; Path=/; Max-Age=0; Secure` | Yêu cầu xóa cookie với prefix hợp lệ |

**Với session**, xóa cookie ở browser **không đồng nghĩa SID đã bị thu hồi tại server**. Logout còn cần invalidate/revoke credential theo thiết kế.

### 14.2. Domain cũ khi đổi từ shared cookie sang host-only

Nếu hệ thống trước đây đặt `sid` với `Domain=example.com`, rồi đổi sang cookie host-only `app.example.com`, có thể có **hai cookie cùng tên với scope khác** trong giai đoạn chuyển đổi. Cần kế hoạch migration, xóa cookie cũ từ host có quyền đặt scope đó, đặt tên mới nếu cần, và kiểm tra kỹ ở browser.

Không chỉ bỏ attribute Domain ở Set-Cookie mới rồi giả định tất cả client đã xóa phiên bản cookie cũ.

## 15. __Host- và __Secure-: tăng cường phạm vi cho cookie nhạy cảm

Browser hỗ trợ prefix có các yêu cầu đặc biệt khi nhận Set-Cookie:

```http
Set-Cookie: __Secure-auth=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
Set-Cookie: __Host-sid=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
```

- **`__Secure-`**: phải được đặt từ secure origin và có attribute `Secure`.
- **`__Host-`**: phải được đặt từ secure origin, có `Secure`, có **`Path=/`**, và **không được có `Domain`**. Điều này làm cookie host-only với Path toàn host, giảm nguy cơ một subdomain khác đặt cookie cùng tên với scope cha.

Ví dụ `__Host-` **không hợp lệ**:

```http
Set-Cookie: __Host-sid=abc; Domain=example.com; Path=/; Secure
```

và:

```http
Set-Cookie: __Host-sid=abc; Path=/admin; Secure
```

Browser hiểu prefix sẽ từ chối vì vi phạm yêu cầu Domain hoặc Path.

### 15.1. Prefix không tự chứng minh user đã đăng nhập

`Cookie: __Host-sid=abc` vẫn là dữ liệu client gửi. Server phải xác minh session/token, quyền, expiry và revocation. Prefix không mã hóa giá trị, không chặn mọi XSS hoặc CSRF, và các HTTP clients không phải browser có thể không thực thi đầy đủ prefix rules.

### 15.2. Prefix cho cookie preference có cần không?

Không nhất thiết. `locale=vi` là preference rủi ro thấp nếu server validate; `__Host-` thường có giá trị lớn nhất khi cần hạn chế **scope của credential nhạy cảm**. Dùng prefix có chủ đích, không dùng nó thay cho kiến trúc phân quyền.


## 16. Domain/Path không phải ranh giới phân quyền hoặc isolation an toàn

**Cookie scope cho biết khi nào user agent *nên gửi* một cookie, không cho biết người nhận có quyền thực hiện thao tác nào.** Nếu server chỉ kiểm tra “request có cookie `admin=1`” hoặc “URL bắt đầu bằng `/admin`” để cấp quyền, thiết kế đó không an toàn.

Ba tình huống cần phân biệt:

| Tình huống | Domain/Path giúp gì? | Không làm được gì? |
|---|---|---|
| Giảm số endpoint nhận cookie `locale` | Path giới hạn các request được đính kèm | Không ngăn client tự gửi cookie khác |
| Giới hạn SID vào `app.example.com` | Host-only giảm gửi cho subdomain khác | Không tự xác thực hay thu hồi SID |
| Chỉ gửi cookie `draft` dưới `/checkout` | Path phù hợp với lưu state giao diện | Không đảm bảo user được quyền duyệt/đặt hàng |
| Bảo vệ trang `/admin` | Không nên dựa vào cookie Path | Phải có authentication, authorization, logging |
| Tránh subdomain ghi đè session | Host-only/`__Host-` giúp giảm rủi ro | Không thay chống XSS hoặc bảo vệ origin |

### 16.1. Vì sao Path không phải security boundary?

Các path trên cùng host thường thuộc cùng origin ở browser, trong khi **Path chỉ ảnh hưởng lựa chọn cookie**, không tạo một vùng quyền riêng như origin. Mặt khác, cURL hoặc client tự viết hoàn toàn có thể gửi:

```http
GET /public HTTP/1.1
Host: app.example.com
Cookie: adminSid=some-value

```

dù browser bình thường không gửi cookie có `Path=/admin` tới `/public`. Server cần xác minh credential và quyền, không dựa vào lời hứa browser sẽ tự lọc.

### 16.2. Cookie tossing và cookie shadowing

Giả sử ứng dụng ở `app.example.com` đặt cookie session `sid` host-only. Một subdomain có mức tin cậy thấp trong cùng parent domain có thể cố đặt cookie `sid` theo `Domain=example.com`, khiến browser gửi nhiều `sid` tới app. Tùy cookie parser, ứng dụng có thể chọn sai cookie hoặc tạo hành vi không nhất quán.

Phòng tránh:

1. Giảm số subdomain được cấp quyền đặt shared Domain cookies.
2. Dùng **host-only** khi không cần chia phiên giữa các subdomain.
3. Dùng **`__Host-`** cho SID nếu tương thích kiến trúc/browser.
4. Tránh trùng tên cookie trên nhiều Domain/Path.
5. Xác minh SID server-side, không tin bất kỳ giá trị nào chỉ vì có tên đúng.
6. Khi chuyển kiến trúc, có kế hoạch xóa cookie cũ theo scope.

### 16.3. Session fixation

Một ứng dụng dùng session ID do client gửi trước login và **không đổi ID sau khi xác thực** có thể cho phép attacker cố định SID đã biết rồi dùng lại sau login. Cookie Domain quá rộng còn tạo thêm nguy cơ subdomain không đáng tin can thiệp.

Giải pháp thường gồm **rotate/regenerate SID khi login hoặc nâng quyền**, dùng session ID ngẫu nhiên an toàn, scope chặt và invalidate session cũ theo chính sách.

## 17. Domain và Path kết hợp với Secure, HttpOnly, SameSite và thời hạn

Hai cookie có Domain/Path giống hệt vẫn có thể được gửi khác nhau nếu attributes khác nhau.

| Attribute | Câu hỏi | Quan hệ với Domain/Path |
|---|---|---|
| `Secure` | Kênh truyền có đủ bảo mật không? | Thêm điều kiện sau khi host/path đã khớp |
| `HttpOnly` | JavaScript có được đọc cookie qua document.cookie không? | **Không** ngăn browser gửi HTTP request phù hợp |
| `SameSite=Strict` | Request có same-site không? | Hạn chế theo **site**, khác domain-match |
| `SameSite=Lax` | Có phải ngữ cảnh cho phép Lax không? | Có thể gửi trong một số top-level cross-site navigations |
| `SameSite=None; Secure` | Có thể xem xét cookie trong cross-site contexts không? | Browser privacy policy vẫn có thể chặn |
| `Max-Age`/`Expires` | Cookie còn sống không? | Cookie hết hạn sẽ không gửi dù Domain/Path khớp |
| `Partitioned` | Cookie có bị phân vùng theo top-level site không? | Thêm khóa chọn/lưu cookie, phụ thuộc browser hỗ trợ |

### 17.1. Cookie không có Domain không tự là SameSite=Strict

Một cookie host-only dành cho `api.example.com` vẫn có thể được gửi khi trang `https://app.example.com` gọi API cùng site, nếu host của **request đích** là `api.example.com` và các điều kiện credentials/SameSite khác cho phép. Điều này chỉ đúng **nếu cookie được tạo và gắn với `api.example.com`**.

Ngược lại, cookie host-only của `app.example.com` không thể gửi sang API subdomain chỉ vì hai trang được xem là same-site. **Host matching và site context là hai phép kiểm tra khác nhau.**

### 17.2. SameSite không thay CSRF protection

Một top-level cross-site navigation bằng GET có thể mang cookie `SameSite=Lax` theo quy tắc. Nếu ứng dụng thực hiện lệnh xóa tài khoản bằng GET, việc có `SameSite=Lax` **không làm hành động đó trở nên safe**. Dùng method unsafe phù hợp và các cơ chế chống CSRF, authorization/confirmation thích hợp.

### 17.3. Partitioned cookies

Một số browser hỗ trợ cookie partitioning/CHIPS:

```http
Set-Cookie: widgetState=opaque-id; Secure; SameSite=None; Path=/; Partitioned
```

User agent có thể xét thêm **partition key** gắn với top-level site khi lưu/chọn cookie. Vì vậy hai ngữ cảnh nhúng cùng host có thể có trạng thái cookie khác nhau dù cùng Domain/Path. **Không giả định mọi browser hoặc Java HTTP client đều hỗ trợ giống nhau**, và đừng lấy Partitioned làm bằng chứng được phép vượt CORS/third-party policies.

## 18. Khi frontend và API dùng hai subdomain: cookie được đặt ở đâu?

Một tình huống rất thường gặp:

```text
Frontend: https://app.example.com
API:      https://api.example.com
```

Mặc dù hai origin có thể same-site, cookie host-only phải được đặt cho **host mà nó cần đi tới**.

### 18.1. Cookie host-only do frontend host phát

```http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-app-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Nếu response này từ `app.example.com`, cookie chỉ có scope host-only của `app.example.com`. Một request đến `api.example.com` **không tự nhận cookie đó**.

### 18.2. Cookie host-only do API host phát

Nếu request login được gửi đến `https://api.example.com/login` và response hợp lệ đặt:

```http
Set-Cookie: __Host-sid=opaque-api-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

cookie có thể được gửi lại tới **`api.example.com`** trong các request phù hợp. Khi JavaScript frontend gọi API **cross-origin**, còn phải xem `credentials: "include"` và CORS policy.

### 18.3. Cookie Domain chung

Một thiết kế khác cố tình dùng:

```http
Set-Cookie: sid=opaque-shared-id; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

Cookie này có thể được gửi tới nhiều subdomain, mở rộng phạm vi nhận SID. **Đó là quyết định kiến trúc và bảo mật**, không phải giải pháp mặc định. Nếu một subdomain không được kiểm soát đủ tin cậy, shared Domain cookies làm tăng nguy cơ.

### 18.4. BFF và session host-only

Một **Backend for Frontend (BFF)** có thể giữ browser chỉ gọi `app.example.com`, nơi cookie SID được đặt host-only. BFF tự gọi các service nội bộ theo cơ chế xác thực server-to-server. Mẫu này giảm nhu cầu chia session cookie tới tất cả API subdomain, nhưng đi kèm trách nhiệm auth/CSRF/proxy của BFF.

Không có một lựa chọn đúng cho mọi ứng dụng; **hợp đồng xác thực phải chỉ rõ host đặt cookie, host nhận cookie, scope và trust boundary**.

## 19. Cross-origin Fetch: CORS không đặt lại quy tắc Domain/Path

Với trang `https://app.example.com` gọi `https://api.example.com/profile`:

```javascript
const response = await fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include",
  headers: { Accept: "application/json" }
});

if (!response.ok) {
  throw new Error("HTTP status: " + response.status);
}
const data = await response.json();
```

`credentials: "include"` cho phép browser xem xét gửi credentials cross-origin, **không** bỏ qua Domain, Path, Secure, SameSite, expiry, partition key hoặc privacy policy.

Nếu API muốn frontend được **đọc response có credentials**, response CORS phải phù hợp, ví dụ:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42"}
```

Không dùng `Access-Control-Allow-Origin: *` để cho phép script đọc credentialed response theo CORS thông thường. **CORS không phải authorization**; API vẫn kiểm tra SID/token và quyền của user. Ngoài ra, browser có thể chặn third-party cookies dù CORS được cấu hình đúng.

### 19.1. Same-origin và cross-origin credentials mode

| Lệnh JavaScript | Kỳ vọng chung |
|---|---|
| `fetch("/me")` | Mặc định `credentials: "same-origin"`, cookie phù hợp có thể đi tới same-origin |
| `fetch("https://api.example.com/me")` | Cross-origin; mặc định không dùng credentials cho origin đó |
| `fetch("https://api.example.com/me", {credentials:"include"})` | Xem xét credentials cross-origin nếu policy cho phép |
| `fetch(..., {credentials:"omit"})` | Không gửi credentials theo mode, và không dùng response credentials theo quy tắc Fetch |

**Cookie Domain có thể đúng nhưng JavaScript vẫn gặp lỗi CORS**; ngược lại, **CORS đúng nhưng cookie không được chọn** do Domain/Path không khớp. Hãy debug **hai lớp** thay vì gộp chúng vào một.

### 19.2. Preflight thành công không chứng minh có session

Trước một `PATCH` cross-origin có header tùy chỉnh, browser có thể gửi `OPTIONS` preflight. Response `204` với `Access-Control-Allow-Methods` không có nghĩa PATCH thật đã chạy hoặc user đã được xác thực. Browser có preflight cache riêng qua `Access-Control-Max-Age`; đó không phải HTTP response cache thông thường của OPTIONS.

## 20. Đăng nhập và Set-Cookie: vì sao Path mặc định gây mất phiên?

Theo dõi một quy trình thực tế:

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Server app.example.com
    B->>S: POST /auth/login + credentials
    S-->>B: 303 + Set-Cookie sid không có Path
    Note over B: Default-path thường là /auth
    B->>S: GET /account
    Note over B: Path=/auth không khớp /account
    S-->>B: 401 Unauthorized
    B->>S: POST /auth/login
    S-->>B: 303 + Set-Cookie sid; Path=/
    B->>S: GET /account + Cookie sid
    S-->>B: 200 OK nếu session hợp lệ và đủ quyền
```

Lỗi này thường bị chẩn đoán nhầm là “Redis mất session” hoặc “HTTP stateless”. Thực chất **user agent giữ cookie nhưng không chọn nó cho URL `/account`** do Path.

Một request đăng nhập minh họa:

```http
POST /auth/login HTTP/1.1
Host: app.example.com
Content-Type: application/json

{"username":"linh","password":"demo-only"}
```

Response hợp đồng:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

GET sau redirect:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

Server vẫn phải **xác minh SID và authorization**. Path đúng chỉ giúp browser gửi cookie, không cấp quyền tự động.

### 20.1. Redirect không tự chuyển cookie sang host đích

Nếu `POST https://auth.example.com/login` trả `303 Location: https://app.example.com/account` và Set-Cookie host-only ở `auth.example.com`, browser **không tự gửi cookie host-only đó sang `app.example.com`**. Một quy trình SSO đúng phải có cơ chế đổi mã/xác thực hợp lệ để tạo session tại app host (hoặc một scope chia sẻ đã được thiết kế an toàn), không cố đặt `Domain=app.example.com` từ auth host nếu domain đó không hợp lệ với origin phát cookie.

### 20.2. Redirect status không xóa thay đổi method

| Redirect | Hành vi method quan trọng |
|---|---|
| `301`/`302` | Có quy tắc tương thích lịch sử với POST ở một số client |
| `303 See Other` | Phù hợp khi muốn browser GET trang kết quả sau POST |
| `307 Temporary Redirect` | Không tự đổi method khi follow |
| `308 Permanent Redirect` | Không tự đổi method khi follow |

Ngay cả khi cookie scope đúng, không auto-follow `307/308` mang body POST nhạy cảm tới host mới mà không kiểm tra URI, credentials và trust boundary.

## 21. Cookie scope trong hệ thống đa application và nhiều thiết bị

Một tổ chức có thể có:

```text
app.example.com       → giao diện và API
docs.example.com      → tài liệu công khai
billing.example.com   → hóa đơn
status.example.com    → status page
```

Nếu mọi service nhận chung `sid` vì `Domain=example.com; Path=/`, một service bị compromise có thể trở thành điểm rủi ro với credential dùng chung. Ngược lại, cookie host-only cho app sẽ **không** tự xác thực billing/docs.

### 21.1. Một cookie dùng chung không thay SSO

Single Sign-On thường đòi hỏi một identity provider, authorization flow, callback, state/nonce, xác minh token và tạo session riêng phù hợp. Cookie Domain rộng có thể là một phần thiết kế nội bộ nhưng **không thay thế hệ thống xác thực SSO**.

### 21.2. Cookie jar riêng theo browser/profile/device

Cookie ở laptop không tự có trong browser điện thoại. Người dùng có thể đăng nhập hai thiết bị và được cấp **hai SID khác nhau**, cùng trỏ tới một user ID. Cart/order/workflow lưu trong database có thể được truy cập từ nhiều phiên theo quyền, còn một cookie preference cục bộ có thể không được đồng bộ.

### 21.3. Cookie Partitioned và môi trường nhúng

Nếu một widget ở `widgets.example.com` được nhúng vào hai top-level sites, browser hỗ trợ partitioned cookies có thể giữ hai state tách biệt ngay cả khi host/path và name giống nhau. **Đừng xây thiết kế dựa trên giả định Domain/Path là hai chiều duy nhất của mọi cookie store hiện đại.**

## 22. Cookie trong cache và content negotiation

Một ứng dụng có thể chọn representation theo preference cookie:

```http
GET /help HTTP/1.1
Host: docs.example.com
Accept-Language: vi, en;q=0.8
Cookie: locale=vi

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Trợ giúp</body></html>
```

`Vary` chỉ rõ các request headers được dùng chọn representation. Nhưng nếu cache công khai toàn trang theo `Cookie`, cache key có thể bị phân mảnh rất mạnh. Với tài liệu công khai, URI riêng như `/vi/help` đôi khi hiệu quả hơn.

**Cookie scope và HTTP cache key là hai vấn đề khác nhau**:

- Domain/Path quy định **cookie có được gửi hay không**.
- `Vary`, URI, method, status và `Cache-Control` quy định **cache chọn/lưu/tái sử dụng response nào**.
- `private` hoặc `no-store` giúp tránh rò rỉ dữ liệu cá nhân qua shared caches theo chính sách.
- Sự hiện diện `Cookie` trong request **không tự động làm response uncacheable tuyệt đối**.
- Sự hiện diện `Set-Cookie` trong response **không tự động cấm mọi HTTP caching**; cần cache policy phù hợp.

### 22.1. Domain quá rộng và dữ liệu cá nhân trong cache

Nếu `Domain=example.com` làm session ID đi tới nhiều subdomain không cần thiết, việc một CDN trên subdomain yếu log hoặc cache response có cookie có thể tăng bề mặt lộ thông tin. Cần giới hạn cookie scope và điều chỉnh reverse proxy/logging/cache/authorization đồng bộ.

### 22.2. Dữ liệu account nên có cache policy rõ ràng

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","displayName":"Linh"}
```

`no-store` hướng cache không lưu thông điệp theo HTTP; `private` hạn chế shared cache. Chúng không tự xóa log/database/backup ngoài HTTP cache, nên hệ thống còn cần bảo vệ dữ liệu ở các tầng khác.

## 23. Domain/Path không đổi theo HTTP/1.1, HTTP/2 hoặc HTTP/3

Các phiên bản HTTP khác nhau về framing/transport nhưng cookie vẫn có chiều truyền:

| Phiên bản | Dạng message | Cookie semantics |
|---|---|---|
| **HTTP/1.1** | Request line + headers, response status line + headers | `Set-Cookie` response, `Cookie` request |
| **HTTP/2** | Pseudo-headers, HEADERS/DATA frames trên streams | Domain/Path rules áp dụng như ở HTTP |
| **HTTP/3** | HEADERS/DATA trên QUIC streams | Same host/path selection semantics của cookie |

Diễn giải request HTTP/2:

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /settings
cookie = theme=dark; __Host-sid=opaque-id
```

HTTP/2 có quy tắc biểu diễn Cookie dưới nhiều header fields để tối ưu nén; khi chuyển giao thức có quy tắc ghép phù hợp. **Điều đó không có nghĩa response có thể gộp nhiều `Set-Cookie` bằng dấu phẩy**.

### 23.1. Port không cách ly cookie trên HTTP/2/HTTP/3

Dù hai origin khác port hoặc request đi trên connection khác, cookie host/path scope không tự thay đổi. Đừng gắn SID với connection ID rồi coi request qua connection khác là user mới hoặc ngược lại coi cùng connection = cùng user.

### 23.2. Request headers quá lớn

Có quá nhiều cookie hoặc cookie value quá dài có thể khiến gateway/server từ chối request, ví dụ `431 Request Header Fields Too Large` trong tình huống phù hợp. **Không nhét dữ liệu giỏ hàng, danh sách quyền hoặc một JWT khổng lồ vào nhiều cookie không cần thiết**; chỉ lưu dữ liệu cần thiết và giới hạn scope.

## 24. Method, session và lỗi retry: Cookie không tự làm thao tác ghi an toàn

Một browser có SID hợp lệ có thể gửi GET, POST, PUT, PATCH hoặc DELETE. **Cookie chỉ hỗ trợ nhận diện caller**; method quyết định ý định request, còn API quyết định nghiệp vụ và quyền.

| Request | Vai trò | Cookie/Domain/Path liên quan gì? |
|---|---|---|
| `GET /account` | Đọc representation | Cookie SID có thể giúp server nhận diện user |
| `POST /orders` | Nộp lệnh tạo/xử lý đơn | Cookie không chống duplicate |
| `PUT /profiles/u42` | Đặt trạng thái tại URI | Cookie không bảo vệ lost update |
| `PATCH /profiles/u42` | Áp dụng patch document | Cookie không quyết định media type/atomicity |
| `DELETE /documents/42` | Gỡ quan hệ tài nguyên | Cookie không thay authorization |
| `OPTIONS /profiles/u42` | Hỏi capability | CORS preflight không chứng minh có quyền PATCH |

### 24.1. GET không được là lệnh ghi chỉ vì có cookie

Ví dụ anti-pattern:

```http
GET /orders/42/cancel HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

Nếu GET này thực sự hủy đơn, nó vi phạm **safe semantics** của GET. Browser prefetch/link scanner hoặc top-level cross-site navigation có thể gửi request, và `SameSite=Lax` không bảo đảm chặn mọi GET cross-site.

### 24.2. Cookie không chống POST trùng sau timeout

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Origin
    participant D as Database
    C->>S: POST /orders + Cookie sid
    S->>D: Commit Order O-101
    D-->>S: Thành công
    S--xC: Response bị mất
    Note over C: Chưa biết đơn đã được tạo hay chưa
    C->>S: Retry POST với cùng Cookie sid
    S->>D: Có thể commit Order O-102
```

**Cùng SID không có nghĩa cùng operation**. API có thể hỗ trợ `Idempotency-Key`, unique constraints hoặc endpoint tra cứu operation; client phải tuân hợp đồng, đối soát trước khi retry một POST không idempotent.

### 24.3. ETag/If-Match khác Cookie

`Cookie`/session giúp biết **ai đang sửa**, còn `If-Match: "profile-v7"` giúp kiểm tra **đúng phiên bản đã đọc**. Nếu một client khác cập nhật lên v8, server có thể trả `412 Precondition Failed`. Không thay If-Match bằng một tên cookie `version` tùy ý do client sửa được.

### 24.4. Lỗi mạng khác HTTP status

DNS/TLS/TCP/QUIC fail trước response nghĩa là client chưa có HTTP status hợp lệ. Nếu gateway trả `502`/`504`, đó là response gateway và origin có thể đã xử lý request. Một cookie được gửi đúng scope **không chứng minh transaction đã commit**.

## 25. Thực hành cURL: quan sát cookie host-only, Domain và Path

Các host `app.example.com`/`api.example.com` chỉ minh họa. Các endpoint không được khẳng định tồn tại; chỉ thử trên môi trường lab được cấp quyền. **Cookie jar có thể chứa credential thật**, vì thế không commit vào Git, không gửi lên chat và giới hạn quyền file.

### 25.1. Xem từng Set-Cookie response header

```bash
curl -i 'https://app.example.com/login'
```

`-i` in headers và body nếu có. Kiểm tra `Set-Cookie`, `Cache-Control`, `Location` và status. Không phải mọi GET /login đều phải trả cookie.

### 25.2. Lưu cookie jar sau POST login

```bash
# Dùng credential giả định trong môi trường test.
curl -i \
  --cookie-jar cookies-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"linh","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` thường khiến cURL gửi POST; `--cookie-jar` ghi cookie được chấp nhận vào file sau request. Password thật trên command line có thể lộ trong shell history/process list; thực tế cần nhập secret theo cơ chế an toàn.

### 25.3. Đọc cookie jar và so sánh scope

```bash
# Cookie jar là dữ liệu nhạy cảm nếu chứa session ID.
# Chỉ đọc trực tiếp trên máy lab cá nhân, không in nội dung vào ticket/chat.
curl -i \
  --cookie cookies-lab.txt \
  'https://app.example.com/account'

curl -i \
  --cookie cookies-lab.txt \
  'https://app.example.com/settings'

curl -i \
  --cookie cookies-lab.txt \
  'https://api.example.com/account'
```

Một host-only cookie được đặt từ app sẽ không tự đi tới API. Nếu domain cookie có `Domain=example.com; Path=/`, nó có thể được chọn cho cả hai host, còn điều kiện Secure/SameSite/expiry vẫn cần xét.

**Không nên dùng `-H 'Cookie: session=...'` chứa SID thật để ép gửi**: cách đó bỏ qua việc chọn cookie của jar và có thể để lộ credential trong lịch sử shell.

### 25.4. Giữ cookie jar được cập nhật

```bash
curl -i \
  --cookie cookies-lab.txt \
  --cookie-jar cookies-lab.txt \
  'https://app.example.com/account'
```

`--cookie` đọc các cookie trước đó; `--cookie-jar` cập nhật những cookie được chấp nhận sau response. Với shell sử dụng file được bảo vệ, xóa jar sau khi kết thúc lab.

### 25.5. HEAD và OPTIONS không đổi cookie scope

```bash
curl -I \
  --cookie cookies-lab.txt \
  'https://app.example.com/account'

curl -i -X OPTIONS \
  --cookie cookies-lab.txt \
  'https://app.example.com/account'
```

`-I` gửi HEAD, `-i` chỉ in response headers kèm body nếu có. **Cookie selection dựa trên URL/thuộc tính**, không mặc nhiên khác nhau chỉ vì GET đổi thành HEAD. Nhưng SameSite và quy tắc gửi credentials trong những ngữ cảnh khác có thể phụ thuộc loại request/điều hướng.

### 25.6. cURL không có đầy đủ browser cookie policies

cURL không thực thi CORS như browser và không nhất thiết mô phỏng SameSite, partitioned cookies hoặc third-party blocking giống một browser cụ thể. Vì vậy **cURL gửi cookie được không chứng minh Chrome/Firefox/Safari cũng sẽ gửi trong một cross-site iframe**.

## 26. Browser DevTools: kiểm tra Domain và Path không suy đoán

Khi cookie không được gửi, trong một browser hiện đại có thể:

1. Mở **Network** và chọn response đã tạo cookie.
2. Kiểm tra từng `Set-Cookie`, status, request URL và redirect chain.
3. Kiểm tra vùng **Application/Storage → Cookies** hoặc tab Cookies tương ứng; tên và UI tùy browser.
4. Xem các cột **Name**, **Value** (chỉ trên môi trường test), **Domain**, **Path**, **Expires/Max-Age**, **Secure**, **HttpOnly**, **SameSite** và cảnh báo blocked.
5. Chọn request kế tiếp và đọc request URL thật, bao gồm **host, scheme, path và query**.
6. Kiểm tra request **Cookie** header: có cặp mong đợi không?
7. Nếu thiếu, so sánh **host-only/Domain** và **Path-match** trước; sau đó kiểm tra Secure, SameSite, credentials, privacy policy.
8. Nếu có Cookie nhưng server trả `401`, chuyển sang xác minh session store/token; nếu `403`, kiểm tra authorization.
9. Nếu có nhiều cookie cùng tên, kiểm tra những Path/Domain đã lưu và cơ chế parser server.
10. **Không sao chép SID thật** từ DevTools ra bản ghi lỗi, ảnh chụp màn hình công khai hoặc chat.

### 26.1. Vì sao JavaScript không xem được Set-Cookie?

Trong browser Fetch, `Set-Cookie` là **forbidden response-header name** và bị lọc khỏi các response headers được cung cấp cho frontend script.

```javascript
const response = await fetch("/account", { credentials: "same-origin" });
console.log(response.status);
console.log(response.headers.get("Set-Cookie")); // thường là null trong browser
```

Điều này **không có nghĩa browser chưa lưu cookie**. Đồng thời `HttpOnly` khiến JavaScript không đọc được session cookie qua `document.cookie`, nhưng browser vẫn có thể tự gửi request Cookie phù hợp.

### 26.2. Không đặt Cookie header thủ công từ browser Fetch

`Cookie` là request header do browser quản lý; script frontend thông thường không thể tùy tiện tự đặt `Cookie` bằng fetch. Nếu cần cookie cross-origin, hãy thiết kế Set-Cookie scope, credentials mode và CORS đúng, thay vì cố ép Cookie header từ JavaScript.

## 27. Java 11+ HttpClient: dùng CookieManager thay vì tự ghép header

Ví dụ Java `java.net.http.HttpClient` với `CookieManager`. Mục đích là quan sát **cookie jar có thể lưu và chọn theo URI**, không phải mô phỏng mọi browser policy.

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

public class CookieScopeClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        CookieManager jar =
                new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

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
                        "{\"username\":\"linh\",\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResponse = client.send(
                login, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.println("Login status: " + loginResponse.statusCode());
        // Không in Set-Cookie hay giá trị SID vào log.
        if (loginResponse.statusCode() != 200
                && loginResponse.statusCode() != 204
                && loginResponse.statusCode() != 303) {
            return;
        }

        // GET cùng host: jar sẽ xét host, path và cookie metadata.
        HttpRequest account = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/account"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> result = client.send(
                account, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.println("Account status: " + result.statusCode());

        if (result.statusCode() == 401) {
            System.out.println("Có thể cookie bị thiếu hoặc session hết hạn.");
        } else if (result.statusCode() == 403) {
            System.out.println("Thiếu quyền với resource.");
        } else if (result.statusCode() == 200) {
            System.out.println("Request GET thành công theo hợp đồng.");
        }
    }
}
```

**Đọc code theo ranh giới trách nhiệm:**

- `CookieManager` lưu cookie theo thông tin response và áp dụng chính sách của Java.
- `.cookieHandler(jar)` giúp client tái sử dụng jar qua request.
- Request `/account` dùng URI khác với `/login`; nếu server chỉ đặt cookie với default `Path=/login` thì cookie có thể không khớp `/account`. Trong trường hợp response đặt từ `/login` không có Path, default-path thực tế thường là `/`; lỗi xảy ra rõ hơn với `/auth/login` → `/account`.
- `Redirect.NEVER` giúp quan sát riêng response `303` và chủ động gửi GET.
- Code không tự đưa `Cookie` vào header và không log credential.
- **CookieManager không đồng nghĩa browser cookie engine**. Không dùng Java client để kết luận Chrome sẽ xử lý SameSite, partitioned cookie hoặc third-party policies y hệt.
- `200` chỉ thể hiện request thành công; `401`/`403` vẫn phải kiểm tra session/authorization, không suy trực tiếp từ name cookie.

Đây là cú pháp minh họa trên host giả định; endpoint login và account không được bảo đảm tồn tại.

## 28. Jakarta Servlet: đặt cookie với Domain/Path rõ ràng

Server Java có thể dùng Servlet API để thêm Set-Cookie response field. Ví dụ cookie preference:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletResponse;

public class CookieWriter {
    public static void saveLocale(HttpServletResponse response) {
        Cookie cookie = new Cookie("locale", "vi");
        cookie.setPath("/");
        cookie.setMaxAge(2592000);
        cookie.setSecure(true);
        // Jakarta Servlet 6.0+ hỗ trợ generic cookie attributes.
        cookie.setAttribute("SameSite", "Lax");
        response.addCookie(cookie);
    }
}
```

Kết quả về mặt ngữ nghĩa có thể là:

```http
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; Secure; SameSite=Lax
```

Ví dụ cookie Domain chung (chỉ khi ứng dụng **thực sự cần** và được phép đặt scope đó):

```java
Cookie locale = new Cookie("locale", "vi");
locale.setDomain("example.com");
locale.setPath("/");
locale.setSecure(true);
response.addCookie(locale);
```

**Không dùng shared Domain cho session cookie chỉ vì code có `setDomain(...)`.** Quyết định đó có hậu quả với nhiều subdomain và cần threat model.

### 28.1. Session cookie nên do framework/container quản lý

Nếu dùng `HttpSession`, container thường quản lý session identifier và Set-Cookie. Ứng dụng nên cấu hình Secure/HttpOnly/SameSite/Path/domain đúng ở container/framework, rotate session ID khi xác thực và kiểm tra session lifetime.

Không tự tạo `JSESSIONID` trùng với cookie container một cách tùy tiện, và không mặc định session cookie nên có Domain rộng.

### 28.2. Request Cookie không chứa Path/Domain

Trong Servlet, `request.getCookies()` trả cookie-pairs được client gửi, hoặc `null` nếu không có. **Không dùng request.getCookies() để suy chính xác Domain/Path gốc của một cookie chỉ từ request header.** Browser không gửi các attribute này. Nếu nhiều cookie cùng tên, ứng dụng phải có chính sách xử lý không mơ hồ, nhất là với SID.

## 29. Chẩn đoán lỗi thường gặp với name/value, Domain và Path

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa |
|---|---|---|
| Login trả `303` có Set-Cookie nhưng GET `/account` không mang SID | Cookie từ `/auth/login` thiếu Path, default-path là `/auth` | Kiểm tra Path trong jar; cấu hình `Path=/` khi cần |
| Cookie của `app.example.com` không đi tới `api.example.com` | Host-only cookie | Xác định host nào phải nhận; không mặc định mở Domain rộng |
| Cookie đi tới mọi subdomain ngoài dự kiến | `Domain=example.com` quá rộng | Thu hẹp scope/đổi kiến trúc, dùng host-only |
| Cookie không nhận `Domain=unrelated.net` | Không domain-match host phát | Sử dụng domain hợp lệ, không cố lách |
| Cookie `Domain=com` bị từ chối | Public suffix restriction | Chỉ đặt scope domain mà ứng dụng được phép |
| Cookie `Path=/docs` gửi tới `/docs2` trong kiểm thử tự viết | Dùng startsWith quá đơn giản | Áp dụng đúng path-match boundary |
| Cookie `Path=/docs/` không gửi `GET /docs` | Dấu slash cuối làm Path khác | Kiểm tra URL canonicalization và Path |
| Hai cookie cùng tên được gửi | Scope Domain/Path trùng lấn | Đặt tên/scope duy nhất, migrate/xóa bản cũ |
| Cookie xóa không hết | Dùng `Max-Age=0` nhưng Path/Domain không khớp | Xóa với name và scope thích hợp |
| Cookie `__Host-sid` không được lưu | Có Domain, thiếu Secure hoặc Path khác `/` | Sửa đúng prefix constraints |
| Cookie xuất hiện trong `document.cookie` dù mong HttpOnly | Cookie không được đặt với HttpOnly | Đặt attribute từ server, kiểm tra Network |
| Cookie không xuất hiện trong `document.cookie` | HttpOnly đang hoạt động | Không bỏ HttpOnly; kiểm tra request Cookie |
| Cookie host/path khớp nhưng không gửi qua HTTP | Có `Secure` | Dùng HTTPS, không giảm bảo mật |
| Cookie cross-origin không đi theo fetch | Credentials mode, SameSite, CORS/privacy | Kiểm tra browser Network, site/origin |
| CORS hoạt động nhưng vẫn `401` | Cookie scope sai hoặc session invalid | Kiểm tra request Cookie và server session |
| `403` dù request có Cookie | Không đủ quyền resource | Sửa authorization, không sửa Domain để vượt |
| `431` trên proxy | Quá nhiều/lớn Cookie header | Giảm cookie count/size, thu hẹp Path |
| Request đến khác port vẫn có cookie | Cookie không cách ly theo port | Không dùng port làm security boundary |
| CDN trả dữ liệu user khác | Cache key/policy và authorization sai | Private/no-store, CDNs và quyền |
| POST timeout, retry tạo hai đơn | SID không phải operation ID | Idempotency key/đối soát |
| Browser khác cURL về SameSite | Chính sách user agent khác nhau | Kiểm thử browser thật, không suy từ cURL |

### 29.1. Checklist theo thứ tự

1. Xác định **URL đã trả Set-Cookie**: scheme, host, path, redirect chain.
2. Đọc **từng Set-Cookie field riêng**: name/value, Domain, Path, Secure, HttpOnly, SameSite, expiry.
3. Xác định cookie được lưu **host-only hay domain-scoped**.
4. Kiểm tra Domain có domain-match **request host** không; có public suffix vấn đề không?
5. Kiểm tra Path đã lưu (khai báo hay default-path) có **path-match** URL hiện tại không?
6. Kiểm tra Secure/HTTPS, SameSite/site context, partition, expiry và browser privacy policy.
7. Nếu JavaScript cross-origin, kiểm tra fetch credentials, CORS và preflight.
8. Nếu redirect, xét scope cookie cho **URI đích mới**, không chỉ URI ban đầu.
9. Đọc request **Cookie** thật; nhớ rằng Path/Domain không xuất hiện ở đó.
10. Nếu trùng cookie name, xác định các scope gây xung đột và loại bỏ bản không cần.
11. Nếu Cookie có SID mà server trả `401`, kiểm tra expiry/revocation/session store.
12. Nếu `403`, kiểm tra permission/resource ownership thay vì sửa cookie.
13. Nếu dữ liệu cũ hoặc lộ qua CDN, kiểm tra cache policy, Vary, authorization/invalidation.
14. Không in/copy giá trị SID thật trong báo cáo lỗi; chỉ giữ metadata đã được làm sạch.

## 30. Câu hỏi tự kiểm tra

**Câu 1.** Response `Set-Cookie: locale=vi; Domain=example.com; Path=/docs` chứa tên, giá trị và hai attribute nào?

*Đáp án:* Name `locale`, value `vi`; Domain `example.com` và Path `/docs`. Các attribute giúp user agent quyết định nơi gửi cookie, không đi lại trong Cookie request header.

**Câu 2.** Request `Cookie: locale=vi` có cho server biết cookie được đặt từ Path nào không?

*Đáp án:* Không. Request Cookie chỉ chứa cặp name/value; Path/Domain đã được browser xử lý trước khi gửi.

**Câu 3.** `SID` và `sid` có nhất thiết là một cookie name không?

*Đáp án:* Không. Cookie name phân biệt hoa/thường; không normalize tên tùy ý.

**Câu 4.** `Cookie: role=admin` có cho server biết caller là admin không?

*Đáp án:* Không. Cookie value do client gửi có thể bị giả mạo; server phải xác minh identity/authorization.

**Câu 5.** Response từ `app.example.com` đặt cookie không có Domain. Browser có gửi cookie tới `api.example.com` không?

*Đáp án:* Không theo quy tắc host-only, dù hai host có thể same-site.

**Câu 6.** `Domain=example.com` có khớp `a.b.example.com` không?

*Đáp án:* Có, vì host là subdomain của example.com theo domain-match, nếu các điều kiện khác thỏa.

**Câu 7.** `Domain=example.com` có khớp `notexample.com` không?

*Đáp án:* Không; hậu tố chuỗi không đủ, phải có ranh giới label/dấu chấm.

**Câu 8.** Server ở `app.example.com` có thể đặt `Domain=unrelated.net` không?

*Đáp án:* Không hợp lệ theo domain-matching rules; user agent phù hợp sẽ từ chối/không áp dụng.

**Câu 9.** Dấu chấm trong `Domain=.example.com` có nghĩa chỉ subdomain, không gồm root domain không?

*Đáp án:* Không. Dấu chấm đầu được bỏ qua theo RFC 6265; Domain được hiểu tương tự example.com.

**Câu 10.** Cookie `Domain=com` có nên được browser chấp nhận để dùng trên tất cả domain .com không?

*Đáp án:* Không. Public suffix restrictions ngăn scope nguy hiểm như vậy.

**Câu 11.** `Path=/docs` có khớp `/docs2` không?

*Đáp án:* Không. Path-match đòi đúng path hoặc ranh giới dấu slash phù hợp, không chỉ startsWith.

**Câu 12.** `Path=/docs` và `Path=/docs/` có giống nhau khi GET `/docs` không?

*Đáp án:* Không. `Path=/docs` khớp, còn `Path=/docs/` không khớp `/docs`.

**Câu 13.** Response từ `/account/settings` không nêu Path. Default-path thường là gì?

*Đáp án:* `/account` theo thuật toán default-path của RFC 6265.

**Câu 14.** Response từ `/login` không nêu Path. Default-path thường là gì?

*Đáp án:* `/`, vì request path chỉ có dấu slash đầu.

**Câu 15.** Cookie có `Path=/account` gửi tới `/account?tab=1` không?

*Đáp án:* Có nếu các điều kiện khác thỏa; query không tham gia path-match.

**Câu 16.** Cookie host-only dành cho `app.example.com` có được chia riêng theo port `443` và `8443` không?

*Đáp án:* Không theo cookie Domain/Path scope; port không là security boundary cookie.

**Câu 17.** Hai cookie cùng tên nhưng khác Path có thể cùng được gửi ở một request không?

*Đáp án:* Có. Server không nên phụ thuộc thứ tự khi chọn cookie, đặc biệt với SID.

**Câu 18.** Đặt `Set-Cookie: theme=; Path=/; Max-Age=0` có xóa một cookie `theme` đã lưu ở `Path=/settings` không?

*Đáp án:* Không tự bảo đảm. Cần xóa bằng scope phù hợp với cookie đã đặt.

**Câu 19.** `__Host-sid` có được gửi trong Set-Cookie kèm `Domain=example.com` không?

*Đáp án:* Không hợp lệ với browser hỗ trợ prefix; __Host- yêu cầu Secure, Path=/ và không có Domain từ secure origin.

**Câu 20.** Cookie `Secure` có nghĩa giá trị được mã hóa trên ổ đĩa không?

*Đáp án:* Không. Secure hạn chế gửi qua kênh không bảo mật; lưu trữ cần cơ chế khác.

**Câu 21.** `HttpOnly` có ngăn browser gửi cookie trong request Fetch phù hợp không?

*Đáp án:* Không. Nó chủ yếu ngăn JavaScript đọc cookie qua document.cookie.

**Câu 22.** Có `SameSite=Lax` thì cookie chắc chắn không được gửi trong mọi cross-site GET không?

*Đáp án:* Không. Một số top-level cross-site navigations dùng safe method có thể mang Lax cookie.

**Câu 23.** Frontend app gọi API khác origin, fetch không có credentials include. Domain cookie có đúng thì cookie chắc chắn đi theo không?

*Đáp án:* Không. Credentials mode, SameSite, Secure, privacy policy và các điều kiện khác vẫn áp dụng.

**Câu 24.** CORS trả `Access-Control-Allow-Origin: *` có cho frontend script đọc credentialed response thông thường không?

*Đáp án:* Không. Credentialed CORS thường cần origin cụ thể và Access-Control-Allow-Credentials phù hợp.

**Câu 25.** Cookie hiện diện trong GET /account thì server có được bỏ authorization không?

*Đáp án:* Không. Server phải xác minh credential và quyền tài nguyên; Cookie header không tự cấp quyền.

**Câu 26.** Một response `Set-Cookie` có thể được xử lý khi status là `303` không?

*Đáp án:* Có, nếu user agent chấp nhận. Ở request redirect mới, cookie được chọn lại theo URI đích.

**Câu 27.** POST hai lần cùng Cookie sau timeout có chắc không tạo đơn trùng không?

*Đáp án:* Không. Cookie nhận diện user/session, không tự bảo đảm idempotency; cần operation ID/idempotency key/đối soát theo contract.

**Câu 28.** HTTP/3 dùng QUIC có đổi Domain/Path selection của cookie không?

*Đáp án:* Không. Phiên bản truyền không thay ngữ nghĩa Cookie/Set-Cookie và cookie scope.

## 31. Ghi nhớ để áp dụng

**Cookie name/value là dữ liệu**, còn **Domain/Path là metadata scope** do user agent dùng khi lưu và chọn cookie để gửi. Một response `Set-Cookie` có thể nêu name/value cùng Domain/Path/Secure/SameSite/...; request `Cookie` chỉ gửi các cặp name/value phù hợp. **Không thể suy chính xác Path/Domain của cookie ban đầu chỉ từ Cookie request header**.

Khi **không có Domain**, cookie là **host-only** và chỉ phù hợp với host đã phát; khi **có Domain hợp lệ**, cookie có thể áp dụng cho parent domain và các subdomain khớp theo label boundary. User agent không nên chấp nhận Domain không liên quan hoặc public suffix. **Port không chia cookie như origin**.

`Path=/docs` khớp `/docs` và `/docs/guide` nhưng **không khớp `/docs2`**. Nếu thiếu Path, browser tính default-path từ **request URL tạo Set-Cookie**, không phải luôn `/`. Hai cookie cùng name nhưng khác Domain/Path có thể cùng tồn tại; server không được trông chờ thứ tự Cookie header. Khi cập nhật/xóa, phải xét **name + scope** tương ứng (và partition key nếu có).

**Domain và Path không thay authorization hoặc tạo một security boundary cứng.** Dùng scope chặt, `Secure`, `HttpOnly`, `SameSite`, cookie prefix `__Host-`/`__Secure-` khi phù hợp; xác minh SID/token server-side, rotate/revoke session và phòng chống CSRF/XSS. Với frontend và API khác origin, xét thêm credentials mode, CORS và browser privacy policies.

Khi debug, đối chiếu cả chiều **response Set-Cookie → cookie jar → request Cookie**, cùng URL/method/status, redirect, cache, content negotiation và transport errors. HTTP/1.1, HTTP/2, HTTP/3 khác cách truyền nhưng **không thay quy tắc tên, giá trị và Domain/Path scope của cookie**.

### Tài liệu chuẩn và nguồn tham khảo

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): định nghĩa Set-Cookie/Cookie, name/value, lưu trữ, domain-match, path-match và default-path.
- [RFC 6265 — mục 5.1.3 Domain Matching](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.1.3): thuật toán domain matching.
- [RFC 6265 — mục 5.1.4 Paths and Path-Match](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.1.4): default-path và ranh giới path-match.
- [RFC 6265 — mục 5.2.3 Domain Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.2.3), [mục 5.2.4 Path Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.2.4): xử lý các cookie attributes.
- [RFC 6265 — mục 5.4 Cookie Header](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.4): chọn cookie và lưu ý không dựa vào thứ tự khi gửi.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): request-response, status, method, redirect và headers.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): lưu/tái sử dụng response, private/no-store và Vary.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Domain, Path, Secure, SameSite, prefix, partitioned cookies.
- [MDN — Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cookie): cú pháp request Cookie.
- [Fetch Standard](https://fetch.spec.whatwg.org/): credentials mode, CORS, cookie policy và các header bị hạn chế.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session ID, fixation, cookie scope và bảo vệ session.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF và SameSite trong cookie-based authentication.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): các phiên bản truyền có cùng ngữ nghĩa header HTTP.
