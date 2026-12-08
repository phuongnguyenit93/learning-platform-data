# Phân biệt CORS hoặc chính sách trình duyệt với sự cố kết nối mạng

## 1. Bối cảnh: curl gọi API thành công, trình duyệt báo “Failed to fetch”

Một trang web ở `https://portal.example.test` dùng JavaScript gọi API `https://api.example.test/orders`. Khi kiểm tra API bằng `curl`, kỹ thuật viên nhận HTTP 200 và nội dung JSON đúng. Nhưng trong trình duyệt, `fetch()` bị từ chối với `TypeError: Failed to fetch` và Console nhắc đến *Cross-Origin Resource Sharing* (CORS). Một người đề xuất mở firewall TCP/443, người khác muốn chỉnh DNS hoặc tắt CORS trong browser.

**Không phương án nào có cơ sở chỉ từ thông báo đó.** Trình duyệt có thể đã kết nối được và nhận HTTP 200, nhưng **không cho JavaScript đọc response** vì server thiếu header CORS phù hợp. Nó cũng có thể **chưa gửi request thực** vì preflight không đạt. Tuy nhiên, một lỗi DNS, TCP timeout, TLS certificate, proxy hoặc Content Security Policy (CSP) cũng có thể hiện ra ở mã JavaScript dưới dạng lỗi gần giống nhau.

Bài học thuộc chương **HTTP và gRPC**, trong module **NETWORK_TROUBLESHOOTING**, hướng đến cách chẩn đoán từ triệu chứng/phạm vi, kiểm tra DNS, IP, routing, TCP, TLS, HTTP rồi đối chiếu DevTools, log và packet capture. Mục tiêu là **chứng minh tầng nào đang ngăn yêu cầu hoặc ngăn JavaScript sử dụng phản hồi**, thay vì đổi cấu hình theo phỏng đoán.

### Sau bài này, bạn có thể

1. Giải thích **same-origin policy (SOP)**, origin gồm scheme/host/port và vai trò của **CORS**.
2. Tách ba tình huống: **request chưa rời trình duyệt**, **preflight OPTIONS thất bại**, **request đã nhận response nhưng JavaScript không được phép đọc**.
3. Phân biệt CORS với **DNS/TCP/TLS/HTTP**, `CSP connect-src`, mixed content, cookie/SameSite, extension và các chính sách bảo mật trình duyệt khác.
4. Đọc Network/Console DevTools, dùng `curl` mô phỏng request với `Origin` và `Access-Control-Request-*`, đối chiếu access log/packet flow.
5. Chẩn đoán **gRPC-Web/Connect trên trình duyệt** mà không nhầm với gRPC native.
6. Đề xuất cách sửa **giới hạn quyền theo origin, method, header và credentials**, không vô hiệu bảo vệ bảo mật toàn hệ thống.

> **Dữ liệu minh họa:** `portal.example.test`, `api.example.test`, `internal.example.test` và các IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` là địa chỉ dành cho tài liệu. Chỉ thử trên dịch vụ được phép, không dùng ví dụ này như endpoint thật. Log Console/capture có thể chứa token, cookie hoặc thông tin người dùng; chỉ thu phần cần thiết và che dữ liệu nhạy cảm.

## 2. Same-origin policy: thế nào là một origin?

**Origin** của một URL thông thường được xác định bởi bộ ba:

\[
\text{Origin}=(\text{scheme},\text{host},\text{port})
\]

Trong đó **scheme** thường là `http` hoặc `https`, **host** là hostname/IP, **port** là cổng hiệu lực (ví dụ cổng mặc định 443 cho HTTPS). Đường dẫn `/orders`, query string hoặc fragment **không làm đổi origin**.

Giả sử trang đang chạy ở `https://portal.example.test`:

| URL được gọi | Cùng origin? | Giải thích |
| --- | --- | --- |
| `https://portal.example.test/profile` | Có | Cùng scheme, host, cổng mặc định |
| `https://portal.example.test:443/api` | Có | 443 là cổng mặc định của HTTPS |
| `http://portal.example.test/api` | **Không** | Scheme HTTP khác HTTPS |
| `https://api.example.test/orders` | **Không** | Khác hostname dù chung miền tổ chức |
| `https://portal.example.test:8443/api` | **Không** | Khác cổng |
| `https://192.0.2.20/api` | **Không** | IP literal khác hostname, dù DNS có thể trỏ cùng máy |
| `https://portal.example.test/orders?x=1` | Có | Đường dẫn và query khác nhưng origin giống |

**Same-origin** khác với **same-site**. Cookie `SameSite` và các chính sách theo site có cách xác định riêng, có xét miền đăng ký và scheme; hai subdomain có thể *same-site* nhưng **vẫn cross-origin**. Không dùng việc cookie được chia sẻ giữa subdomain để kết luận CORS không áp dụng.

### 2.1. SOP làm gì?

SOP giới hạn việc một script thuộc origin A đọc/thao tác tài nguyên thuộc origin B. Browser vẫn hỗ trợ nhiều kiểu **tải tài nguyên cross-origin** như ảnh hoặc stylesheet theo quy tắc riêng; không phải mọi URL khác origin đều bị chặn tải. Với `fetch` hoặc `XMLHttpRequest` để **đọc dữ liệu response**, browser áp dụng CORS và những chính sách bổ sung.

CORS là **cơ chế để server khai báo cho trình duyệt** những origin nào có thể đọc response của tài nguyên đó, theo điều kiện của request. Server không “bị CORS chặn” như client: một chương trình non-browser có thể gửi HTTP trực tiếp và nhận response; browser thực hiện bước **kiểm soát truy cập dữ liệu cho JavaScript**.

### 2.2. CORS không phải xác thực hoặc firewall

Một API có header:

~~~http
Access-Control-Allow-Origin: https://portal.example.test
~~~

không có nghĩa chỉ người dùng của trang đó mới **gửi được request** tới API. Header chủ yếu cho browser quyết định **có cho script ở origin ấy đọc response hay không**. Các hệ thống server-to-server, script CLI hoặc client không tuân thủ SOP vẫn có thể gọi API nếu đường mạng và xác thực cho phép.

Do đó **CORS không thay thế** authentication, authorization, CSRF protection, firewall, mTLS hay kiểm soát truy cập API. Mở CORS cho một origin cũng không tự làm DNS, TCP hoặc TLS hoạt động.

## 3. Ba đường đi khác nhau mà DevTools có thể ghi nhận

~~~mermaid
flowchart TD
    A["JS fetch từ portal.example.test sang api.example.test"] --> B{"Browser policy cho phép khởi tạo network?"}
    B -->|Không| C["CSP / mixed content / extension / policy<br/>Request có thể chưa đi"]
    B -->|Có| D{"Có cần CORS preflight?"}
    D -->|Có| E["OPTIONS với Origin, Access-Control-Request-*"]
    E --> F{"Preflight response hợp lệ?"}
    F -->|Không| G["Browser không gửi request thực"]
    F -->|Có| H["Browser gửi GET/POST/... thực"]
    D -->|Không| H
    H --> I{"DNS/TCP/TLS/HTTP có hoàn tất?"}
    I -->|Không| J["Lỗi kết nối hoặc HTTP transport"]
    I -->|Có| K{"Response CORS cho phép JS đọc?"}
    K -->|Không| L["HTTP response có thể đã tới<br/>nhưng JS bị chặn đọc"]
    K -->|Có| M["JS nhận status/header/body được phép"]
~~~

Ba dấu hiệu cần tìm từ **đúng request ở đúng thời điểm**:

- **Không hề có network request:** có thể do CSP, mixed content, extension, service worker, code chưa thực thi hoặc browser policy. Không thể gọi đây là firewall drop chỉ vì JS báo lỗi.
- **Có OPTIONS nhưng không có POST/PUT thực:** nghi preflight fail vì CORS policy, redirect, authentication, routing hoặc **lỗi mạng của chính OPTIONS**.
- **Có request thực và có HTTP response nhưng JS bị lỗi CORS:** nghi response header không cho phép origin/credentials/headers; cũng cần kiểm tra redirect, response 4xx/5xx và browser policy.

**Một dòng `TypeError: Failed to fetch` trong JavaScript không phân biệt được ba trường hợp**. Browser cố ý không cho script đọc chi tiết của nhiều “network error” vì lý do bảo mật; phải dùng DevTools, log và nguồn đo độc lập.

## 4. CORS trên request đơn giản: response được đọc khi nào?

Một ví dụ `fetch` từ frontend:

~~~javascript
// Script chạy tại https://portal.example.test
async function loadOrders() {
  const res = await fetch("https://api.example.test/orders");
  if (!res.ok) throw new Error("HTTP status " + res.status);
  return await res.json();
}
~~~

Với một request `GET` phù hợp điều kiện CORS-safelisted, browser thường **không cần preflight**. Browser vẫn gửi network request, thường có header `Origin`:

~~~http
GET /orders HTTP/1.1
Host: api.example.test
Origin: https://portal.example.test
Accept: */*
~~~

API cho phép origin đọc response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://portal.example.test
Vary: Origin

{"orders":[{"id":42}]}
~~~

Nếu API trả **cùng HTTP 200 và JSON** nhưng **thiếu hoặc sai** `Access-Control-Allow-Origin`, DevTools có thể cho thấy request và response đã có; browser vẫn ngăn JavaScript đọc response theo CORS.

### 4.1. Header Access-Control-Allow-Origin phải khớp hợp lệ

Giá trị thường dùng:

- `Access-Control-Allow-Origin: https://portal.example.test` — cho origin đã được phép;
- `Access-Control-Allow-Origin: *` — wildcard trong những trường hợp được phép theo quy tắc CORS, **không dùng để cấp quyền cho request với credentials**;
- `Access-Control-Allow-Origin: null` — liên quan opaque origin trong một số trường hợp, cần đánh giá rủi ro đặc biệt, **không phải lựa chọn mở quyền chung**.

Header **không** dùng URL đầy đủ kèm path như `https://portal.example.test/dashboard` và không dùng hai origin cách nhau bởi dấu phẩy trong một header `Access-Control-Allow-Origin`. Server có thể kiểm tra `Origin` theo allowlist rồi trả **một origin hợp lệ** cho request.

Nếu server chọn ACAO động dựa trên `Origin`, thường phải trả `Vary: Origin` để shared cache/CDN không áp nhầm response có header CORS của một origin cho origin khác. Ngoài ra vẫn phải xét cache key, response auth và chính sách cache theo hạ tầng thực.

### 4.2. Header đọc được trong JavaScript là câu hỏi riêng

Một request đã qua CORS vẫn có thể không cho JavaScript đọc **mọi response header**. Muốn JS đọc một header response tùy chỉnh như `X-Request-ID`, API có thể cần:

~~~http
Access-Control-Expose-Headers: X-Request-ID
~~~

Một số response header được CORS-safelisted sẵn. `Access-Control-Expose-Headers` không thay quyền đọc **response body** hoặc điều kiện preflight; nó chỉ mở rộng các header JS được phép truy cập. Header `Set-Cookie` không thể đọc trực tiếp từ JS qua `response.headers` chỉ bằng cách expose.

## 5. Preflight OPTIONS: tại sao browser gọi hai lần?

Preflight là bước browser gửi yêu cầu `OPTIONS` để kiểm tra **method, request headers và một số điều kiện cross-origin** trước khi gửi request thực. Nó không phải mặc định cho mọi GET, và không phải server chủ động “ping” API.

### 5.1. Khi nào thường cần preflight?

Một số request có thể đi **không cần preflight** nếu đáp ứng điều kiện CORS-safelisted, bao gồm method `GET`, `HEAD` hoặc `POST` với tập request header/Content-Type phù hợp và các điều kiện khác. Ngược lại, ví dụ thường **kích hoạt preflight**:

- `PUT`, `PATCH`, `DELETE`;
- `POST` có `Content-Type: application/json`;
- Header tùy chỉnh như `X-Request-ID` hoặc `Authorization` do script đặt;
- Những điều kiện của request nằm ngoài giới hạn safelisted.

Một `POST` đơn giản với `Content-Type: text/plain` hoặc `application/x-www-form-urlencoded` **có thể** không preflight nếu các điều kiện khác cũng thỏa. Không kết luận “POST luôn preflight”. Các quy tắc chi tiết còn liên quan đến giá trị header và hành vi browser.

### 5.2. Ví dụ POST JSON cần preflight

Frontend:

~~~javascript
const res = await fetch("https://api.example.test/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer <token-from-authorized-context>"
  },
  body: JSON.stringify({ itemId: 42 })
});
~~~

Trong ví dụ, `Content-Type: application/json` và `Authorization` khiến browser cần kiểm tra quyền preflight trước. Đầu tiên browser có thể gửi:

~~~http
OPTIONS /orders HTTP/1.1
Host: api.example.test
Origin: https://portal.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

Response preflight thành công minh họa:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
~~~

Sau khi browser kiểm tra hợp lệ, **nó mới gửi POST thực**:

~~~http
POST /orders HTTP/1.1
Host: api.example.test
Origin: https://portal.example.test
Content-Type: application/json
Authorization: Bearer <token-redacted>

{"itemId":42}
~~~

Response POST thực cũng cần header CORS phù hợp:

~~~http
HTTP/1.1 201 Created
Access-Control-Allow-Origin: https://portal.example.test
Content-Type: application/json
Vary: Origin

{"id":1001}
~~~

> Preflight `OPTIONS` do browser tạo **không tự mang payload hay bearer token của POST thực**. Theo quy tắc CORS, preflight thường không gửi credentials như cookie. Vì vậy middleware bắt `Authorization`/session cookie trên **mọi OPTIONS** có thể trả 401 trước khi browser được phép gửi POST. Hành vi xác thực TLS client certificate của một số môi trường/browser có chi tiết đặc thù; không lấy nó làm lý do mặc định yêu cầu bearer token trong preflight.

### 5.3. Preflight thành công không bảo đảm POST sẽ thành công

`OPTIONS 204` chỉ nói preflight đã được chấp nhận theo những điều kiện được browser kiểm tra. POST vẫn có thể:

- Bị từ chối **401/403** vì token hết hạn hoặc thiếu quyền;
- Trả **404/405/409/422/500** theo nghiệp vụ;
- Không kết nối được vì network thay đổi giữa OPTIONS và POST;
- Bị browser chặn đọc response vì POST thực **thiếu ACAO/ACAC** ở đường lỗi;
- Đi qua route/reverse proxy khác và thất bại.

**Phân biệt preflight rejection với lỗi auth của POST** bằng Network entries và log method/status. Không sửa allowlist khi vấn đề thực là token invalid.

### 5.4. Preflight có cache riêng

`Access-Control-Max-Age` cho phép browser lưu kết quả preflight trong một thời gian, chịu giới hạn chính sách và implementation. Vì vậy:

- Lượt đầu thấy `OPTIONS`, lượt sau chỉ thấy POST có thể là bình thường.
- Không thấy OPTIONS **không chứng minh** browser đã tắt CORS.
- Toggle “Disable cache” trong DevTools chưa chắc xóa mọi preflight cache theo cách bạn kỳ vọng.
- Thay method, header, origin, URL hoặc tình trạng network có thể dẫn tới hành vi preflight khác.

Khi cần đo nhất quán, ghi chính xác **origin, request method, header names, URL và thời điểm**; không dựa vào một lần thử ngẫu nhiên.

## 6. Credentials, cookie và CORS: tại sao wildcard thất bại?

### 6.1. Credentials mode của fetch

Khi một frontend cần gửi cookie hoặc nhận dạng dựa trên browser credentials, có thể sử dụng:

~~~javascript
fetch("https://api.example.test/me", {
  credentials: "include"
});
~~~

Với credentialed CORS request, server thường cần:

~~~http
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

**Không dùng**:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

để phục vụ request có `credentials: "include"`. Browser sẽ không cho JavaScript đọc response theo điều kiện CORS credentialed. Giá trị `Access-Control-Allow-Credentials` hợp lệ để cho phép là **`true`** (không phải `1` hoặc `True`).

### 6.2. “Cookie không gửi” chưa chắc là CORS

Cookie còn chịu:

- Thuộc tính `SameSite` và việc request là same-site hay cross-site;
- `Secure`, domain, path, expiration;
- Quy tắc cookie bên thứ ba và privacy settings;
- Browser storage isolation/partitioning;
- Redirect, scheme HTTPS và chính sách ứng dụng.

Có thể CORS hoàn toàn hợp lệ nhưng cookie **không được gửi** vì `SameSite` hoặc third-party cookie policy. Khi đó server trả 401; nếu 401 response thiếu CORS, browser lại hiện lỗi CORS và che mất nguyên nhân auth.

**Cần kiểm tra hai vấn đề riêng**: (1) cookie/credential có được gửi và auth có chấp nhận không, (2) response CORS có cho script đọc không. Không cố sửa bằng cách mở `Access-Control-Allow-Origin: *`.

### 6.3. CORS không ngăn CSRF theo cách nhiều người nghĩ

CORS bảo vệ **quyền đọc response của script**; nó không phải lá chắn đầy đủ chống *Cross-Site Request Forgery*. Một số request cross-origin vẫn có thể được browser gửi, tùy method, form, cookie và chính sách tương ứng. Hãy áp dụng CSRF tokens/Origin checks/SameSite và xác thực phù hợp cho các thao tác thay đổi trạng thái. Không dựa vào “CORS không cho đọc” để bảo vệ giao dịch.

### 6.4. Không phản chiếu mọi Origin một cách mù quáng

Đoạn middleware kiểu “cứ lấy `Origin` request rồi trả lại thành ACAO” là cấu hình nguy hiểm nếu kết hợp credentials và tài nguyên nhạy cảm. Chỉ phản hồi origin trong **allowlist đã xác minh**, xét scheme/host/port chính xác. Các trường hợp như `Origin: null`, subdomain do người dùng kiểm soát và origin HTTP không bảo mật cần phân tích rủi ro riêng.

## 7. CORS khác CSP, mixed content và các chính sách trình duyệt thế nào?

### 7.1. Content Security Policy connect-src

CSP là chính sách do tài liệu web khai báo, thường qua header response của trang frontend, ví dụ:

~~~http
Content-Security-Policy: default-src 'self'; connect-src 'self' https://api-approved.example.test
~~~

Nếu JavaScript tại `https://portal.example.test` gọi `https://api.example.test` nhưng `connect-src` chỉ cho một origin khác, browser có thể **chặn ngay trước khi gửi network request**. Server API có cấu hình CORS đúng cũng không giải quyết việc CSP của **trang frontend** không cho phép kết nối.

DevTools Console có thể nói rõ:

~~~text
Refused to connect to 'https://api.example.test/...' because it violates
the following Content Security Policy directive: "connect-src ..."
~~~

`connect-src` áp dụng cho các kiểu kết nối của trang như `fetch`/XHR và thường WebSocket/EventSource theo đặc điểm chính sách. Nếu không có `connect-src`, có thể áp dụng `default-src` làm fallback. Cách kiểm chứng là xem **CSP của tài liệu đang chạy script**, không chỉ header của API.

### 7.2. Mixed content: HTTPS gọi HTTP

Trang HTTPS chạy:

~~~javascript
fetch("http://api.example.test/data");
~~~

Browser có thể chặn **active mixed content** vì trang bảo mật đang gọi HTTP không bảo mật. Một số loại tài nguyên có quy tắc nâng cấp/chặn khác nhau, nhưng với `fetch` kiểu trên, không xem đó là lỗi DNS/TCP trước khi xác minh chính sách mixed content.

Đừng chọn “Allow insecure content” cho toàn bộ trình duyệt của người dùng như cách chữa mặc định. Sửa endpoint HTTPS hoặc cấu hình proxy cùng origin có kiểm soát theo kiến trúc. Nếu request chưa được gửi, firewall TCP/80 không phải nguyên nhân trực tiếp đã được chứng minh.

### 7.3. Extension, service worker, sandbox và các header cô lập

Các tác nhân khác có thể làm browser chặn hoặc thay đổi request:

| Cơ chế | Triệu chứng gợi ý | Phép kiểm tra |
| --- | --- | --- |
| Extension/ad blocker | `ERR_BLOCKED_BY_CLIENT` hoặc request bị hủy theo URL pattern | Kiểm tra extension/policy trong profile thử nghiệm được phép |
| Service worker | Response/cache/route khác network; request không rời trang theo cách thường | DevTools Application/Service Workers và log handler |
| CSP `connect-src` | Console “Refused to connect” với CSP directive | Xem CSP của trang và network initiator |
| Mixed content | Console “Mixed Content” trên HTTPS page gọi HTTP | So scheme URL và nâng cấp HTTPS theo thiết kế |
| CORP/COEP/COOP | Tài nguyên/cửa sổ bị giới hạn bởi chính sách cô lập cụ thể | Đọc Console và response headers đúng tài nguyên |
| `X-Frame-Options` / CSP `frame-ancestors` | Không nhúng được trang vào iframe | Không gọi đây là lỗi CORS của fetch |
| Sandbox/opaque origin | `Origin: null` hoặc giới hạn trong iframe/sandbox | Xác định origin, sandbox flags và kiến trúc |
| Local-network/private-network policy | Browser có thể yêu cầu kiểm tra/quyền bổ sung với địa chỉ private/local | Xem loại browser/version, console, preflight/permission và chính sách hiện hành |

Các cơ chế cho phép/chặn truy cập mạng riêng như **Private Network Access hoặc Local Network Access** đang có khác biệt và thay đổi theo trình duyệt/phiên bản. Một số môi trường có thêm preflight/header hoặc hộp thoại xin quyền; **không mặc định tất cả browser áp cùng quy tắc**. Ghi chính xác phiên bản và trace trước khi đề xuất thêm header như `Access-Control-Allow-Private-Network`.

### 7.4. WebSocket không chạy “preflight CORS” giống fetch

WebSocket browser thường gửi một handshake với header `Origin` nhưng **không dùng cùng cơ chế CORS preflight của fetch**. Server WebSocket vẫn phải **kiểm tra Origin và xác thực** phù hợp, vì browser có thể thiết lập kết nối đến endpoint cross-origin theo quy tắc của WebSocket.

Nếu WebSocket upgrade/handshake fail, điều tra `Origin` validation, `Upgrade`, `Connection`, TLS/WSS, proxy timeouts và auth. Đừng chỉ thêm `Access-Control-Allow-Origin` vào response rồi kỳ vọng WebSocket tuân theo fetch CORS.

## 8. DevTools: tìm request đã dừng ở đâu

### 8.1. Quy trình xem Network và Console

Trong trình duyệt bị lỗi, mở DevTools theo chức năng của browser:

1. Mở **Console** để ghi chính xác thông điệp: CORS policy, CSP directive, Mixed Content, TLS certificate, DNS hay `net::ERR_*`.
2. Mở **Network**, bật ghi request, tái hiện **đúng hành động người dùng**; xem filter Fetch/XHR và **OPTIONS** (có thể phải xem tất cả request, không chỉ Fetch/XHR).
3. Chọn đúng request bằng **URL, method, Initiator, timestamp, request ID**.
4. Xem **Request Headers**: `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`, Content-Type, Authorization (không chia sẻ giá trị).
5. Xem **Response Status/Headers**: ACAO, ACAM, ACAH, ACAC, `Vary: Origin`, HTTP status, redirect, caching.
6. Xem **Timing**, Remote Address/Protocol khi có, rồi đối chiếu log ingress/proxy/backend cùng khoảng thời gian.

DevTools đôi khi không hiện đầy đủ response body/headers nếu browser đã áp chính sách, request được phục vụ từ cache/service worker hoặc network thất bại; **thiếu một trường trong UI không phải bằng chứng server không gửi nó**. Sử dụng `curl` và server log để kiểm chứng.

### 8.2. Bảng nhận diện ban đầu

| Quan sát | Giả thuyết ưu tiên | Phép thử xác minh |
| --- | --- | --- |
| Console CSP `connect-src`, Network không có request tới API | CSP trang nguồn hoặc chính sách browser chặn | Đọc CSP của frontend và initiator |
| Console Mixed Content, URL API HTTP từ trang HTTPS | Browser chặn mixed content | Xác minh URL, scheme, HTTPS endpoint |
| Có `OPTIONS 401`, không thấy POST | Auth middleware chặn preflight | Server access log theo method/status; preflight headers |
| Có `OPTIONS 204` nhưng lỗi “header not allowed” | ACAH không chứa header được yêu cầu hoặc format không hợp lệ | So `Access-Control-Request-Headers` với ACAH |
| Có `POST 200` nhưng JS fail CORS | Actual response thiếu ACAO/ACAC hoặc origin sai | So response POST, không chỉ OPTIONS |
| Có HTTP 401/403 thực, Console báo CORS | Auth/policy và CORS trên đường lỗi có thể cùng tồn tại | Xác định response status từ server log, kiểm tra CORS cả lỗi |
| `ERR_NAME_NOT_RESOLVED` | DNS/hostname resolution | So resolver OS/browser, A/AAAA, VPN |
| `ERR_CONNECTION_REFUSED` | TCP RST/no listener/reject policy | Xem SYN/RST, listener, firewall |
| `ERR_CONNECTION_TIMED_OUT` | TCP/path không hoàn tất, drop hoặc đường về | Capture hai đầu và network flow |
| TLS/certificate error | Handshake/certificate/SNI/trust | Kiểm tra TLS endpoint và chain |
| `ERR_BLOCKED_BY_CLIENT` | Extension/filter/client policy | Thử profile kiểm soát, chính sách extension |
| Có HTTP 502 và ACAO hợp lệ | Proxy/upstream lỗi, không phải browser CORS | Log edge/upstream và request ID |

Thông điệp `net::ERR_FAILED` hoặc `TypeError` **không chỉ định tầng**. Một lỗi CORS đôi khi đi kèm generic `ERR_FAILED`; cần đọc Console/Network và log để tìm lý do cụ thể.

### 8.3. Trường hợp khó: Console nói “CORS request did not succeed”

Một số browser dùng thông điệp chung cho **network error** khi đang thực hiện một CORS request. Nó có thể xuất hiện khi TLS, DNS, TCP, connection reset hoặc extension ngăn truy cập, chứ không chỉ khi ACAO sai.

Vì vậy, thứ tự đúng: **xác minh request có đến server không → status/response có được tạo không → browser kiểm CORS ra sao**. Nếu không có HTTP response, không thể kiểm tra ACAO để xác nhận “header sai” khi lỗi thực là connection refused.

## 9. Dùng curl đối chứng mà không đánh đồng với trình duyệt

### 9.1. curl không tự thực thi CORS

`curl` là HTTP client thông thường và **không áp chính sách SOP/CORS của browser**. Vì thế:

~~~bash
curl -i https://api.example.test/orders
~~~

trả HTTP 200 chỉ chứng minh **đường curl đến API và phản hồi HTTP ở điều kiện đó**. Nó không chứng minh script từ `https://portal.example.test` sẽ được browser cho đọc response. Curl cũng có thể dùng DNS, proxy, chứng chỉ hoặc IP khác trình duyệt; cần chuẩn hóa nguồn và đích.

### 9.2. Mô phỏng GET cross-origin bằng header Origin

~~~bash
# Quan sát response cho Origin cụ thể; curl không tự chặn nếu CORS không hợp lệ
curl --noproxy '*' -i --connect-timeout 5 --max-time 15 \
  -H 'Origin: https://portal.example.test' \
  https://api.example.test/orders
~~~

Xem status, `Access-Control-Allow-Origin`, `Vary: Origin` và những header khác. **Không tự kết luận browser sẽ cho phép** nếu response redirect, credentials mode khác hoặc CSP của frontend vẫn chặn.

Có thể chạy đối chứng với origin **không được phép** trong lab để kiểm tra allowlist:

~~~bash
curl --noproxy '*' -i \
  -H 'Origin: https://untrusted.example.test' \
  https://api.example.test/orders
~~~

Nếu server vẫn phản chiếu mọi origin với `Access-Control-Allow-Credentials: true`, đó có thể là sai chính sách nghiêm trọng. Không phát tán cấu hình yếu như “cách sửa nhanh”.

### 9.3. Mô phỏng preflight OPTIONS

~~~bash
curl --noproxy '*' -i -X OPTIONS \
  -H 'Origin: https://portal.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type' \
  https://api.example.test/orders
~~~

Tìm các thuộc tính:

| Header/status của response OPTIONS | Điều phải xác minh |
| --- | --- |
| HTTP status | Request OPTIONS có được proxy/app xử lý phù hợp không; có redirect, 401, 403 hoặc 405 không? |
| `Access-Control-Allow-Origin` | Origin của trang có được cho phép không? |
| `Access-Control-Allow-Methods` | Có cho `POST` không? |
| `Access-Control-Allow-Headers` | Có cho `authorization` và `content-type` không? |
| `Access-Control-Allow-Credentials` | Có cần credentials cho request thực không? |
| `Access-Control-Max-Age` | Kết quả preflight có thể được cache trong khoảng nào, theo giới hạn browser? |
| `Vary: Origin` | Shared cache có phân biệt phản hồi động theo Origin không? |

**Đây là phép mô phỏng giao dịch HTTP**, không phải browser CORS evaluator. Curl có thể nhận một response nhưng browser từ chối vì thiếu header hoặc giá trị không hợp lệ. Khi kiểm thử, **đọc cả status và header**, đừng chỉ nhìn exit code 0.

### 9.4. Giữ cùng IP, TLS hostname và route khi đối chứng

Để tránh curl và browser chọn hai edge/CDN khác nhau, có thể dùng `--resolve` **trên dịch vụ được phép**:

~~~bash
curl --noproxy '*' --resolve api.example.test:443:203.0.113.20 \
  -i -H 'Origin: https://portal.example.test' \
  https://api.example.test/orders
~~~

Tham số này hướng hostname đến IP chỉ định trong phép thử curl nhưng giữ hostname trong URL/SNI/Host theo ngữ nghĩa thích hợp. **Không dùng `-k`/`--insecure` để “cho qua TLS” rồi kết luận browser sẽ hoạt động**; browser vẫn yêu cầu chứng chỉ hợp lệ, và tắt xác minh phá vỡ điều kiện so sánh.

Cũng cần kiểm tra proxy: `--noproxy '*'` cố ý kiểm tra đường trực tiếp. Nếu browser bắt buộc qua corporate proxy, đo **đường proxy thực** bằng cấu hình phù hợp.

## 10. Phân biệt lỗi DNS, TCP, TLS và HTTP với CORS

Trong một chẩn đoán có hệ thống, phân thành **đường vận chuyển** và **chính sách cho script đọc**.

### 10.1. DNS: hostname có được phân giải?

Dấu hiệu: `ERR_NAME_NOT_RESOLVED`, log DNS không tìm thấy IP, resolver của VPN khác LAN, hoặc trình duyệt dùng DoH riêng. Lệnh đối chứng:

~~~bash
dig api.example.test. A
dig api.example.test. AAAA

# Linux dùng NSS/getaddrinfo trong ngữ cảnh hiện tại
getent ahosts api.example.test
~~~

Nếu browser không có địa chỉ IP và không phát TCP SYN, sửa ACAO **không chữa được** lỗi DNS. Nhưng việc dig trả IP cũng không chứng minh browser chọn cùng resolver/IP; so cấu hình browser DoH, OS resolver, proxy và mạng nguồn.

### 10.2. TCP: SYN/SYN-ACK có hoàn tất không?

Một flow TCP/443 thất bại có thể bị RST hoặc timeout. Trên máy Windows được phép:

~~~powershell
Test-NetConnection -ComputerName api.example.test -Port 443
~~~

Trên Linux, dùng curl verbose hoặc capture đúng interface:

~~~bash
curl --noproxy '*' --connect-timeout 5 --max-time 15 \
  -v -o /dev/null https://api.example.test/orders
~~~

`Test-NetConnection` chỉ kiểm tra TCP connect mới, không kiểm tra CORS, TLS, HTTP hoặc cookie. Nếu TCP connect thất bại, có thể truy lỗi IP/routing, firewall, listener, NAT/return path; không tự gọi “CORS block”.

### 10.3. TLS: certificate, SNI và handshake

Nếu TCP thiết lập được nhưng TLS fail, DevTools có thể báo `ERR_CERT_AUTHORITY_INVALID`, `ERR_CERT_COMMON_NAME_INVALID`, `ERR_SSL_PROTOCOL_ERROR` hoặc tương đương. Kiểm tra hostname, SNI, certificate chain, trust store, mTLS và proxy inspection.

Một request JavaScript có thể chỉ trả “Failed to fetch” trong khi browser chặn do chứng chỉ. **CORS header chỉ có trong HTTP response hợp lệ sau khi kết nối tới HTTP endpoint**; không sửa certificate mismatch bằng thêm ACAO.

### 10.4. HTTP: có response nhưng status gì?

HTTP 301, 401, 403, 404, 405, 429, 502, 503 có ý nghĩa khác nhau. Khi CORS hợp lệ, JavaScript có thể đọc `res.status` và xử lý lỗi HTTP thay vì ném network-style error. Nếu response lỗi thiếu ACAO, browser có thể **che status** với CORS error.

Thứ tự điều tra:

1. Server/proxy **có tạo response không**?
2. Status và nguyên nhân lỗi HTTP thực là gì?
3. Response **của cả đường thành công và đường lỗi** có header CORS nhất quán không?
4. Frontend đang đọc body/header nào; yêu cầu có credentials không?

Không sửa mỗi preflight 204 nếu actual 401/500 hoặc response lỗi thiếu ACAO.

### 10.5. Packet capture là bằng chứng ranh giới, không thay browser policy

Khi cần, ở client hoặc server Linux có quyền:

~~~bash
# Capture hữu hạn cho luồng TLS/TCP đến edge minh họa
sudo tcpdump -ni eth0 -tttt -c 120 \
  'host 203.0.113.20 and tcp port 443'
~~~

Nếu TLS HTTPS đã mã hóa, **không đọc được trực tiếp Origin/ACAO trong packet capture thô**. Dùng DevTools HTTP headers hoặc log tại TLS terminator để xem CORS; dùng capture cho SYN/SYN-ACK, FIN/RST, retransmission, timing và hướng. Đặt capture ở hai đầu, đồng bộ thời gian, không coi “không thấy packet ở điểm A” là bằng chứng chính xác thiết bị B đã drop.

## 11. Reverse proxy, cache và các cấu hình thường làm CORS sai

### 11.1. OPTIONS bị route sai hoặc auth chặn

Một reverse proxy có thể:

- Chuyển `GET`/`POST` đến backend A, nhưng `OPTIONS` trả 404/405 tại gateway;
- Bắt xác thực trước khi chạy middleware CORS, trả 401 cho preflight;
- Chặn `OPTIONS` theo WAF/rule hoặc chỉ allow `GET`/`POST`;
- Redirect HTTP → HTTPS, redirect path hoặc có thêm dấu slash trên endpoint;
- Để backend trả header đúng nhưng gateway **xóa hoặc ghi đè** header trên response.

Phép kiểm tra: so Network request method, proxy access logs, upstream logs và response headers tại **từng ranh giới**. Nếu preflight nhận 301/302, một số browser/đường xử lý có thể thất bại hoặc redirect dẫn đến origin khác; ưu tiên kiểm tra **URL canonical đúng HTTPS/path** và cấu hình xử lý OPTIONS thay vì trông chờ client tự sửa.

### 11.2. 200 có CORS nhưng 500 không có

Một cấu hình lỗi phổ biến: middleware chỉ gắn `Access-Control-Allow-Origin` khi handler thành công; response 500 từ gateway hoặc lỗi auth lại không gắn header. Người dùng thấy “CORS error” đúng lúc backend gặp sự cố.

Đối chứng:

~~~text
GET /orders -> 200; Access-Control-Allow-Origin có
GET /orders -> 500; Access-Control-Allow-Origin thiếu
JS -> TypeError/blocked CORS khi backend trả 500
~~~

**Có hai vấn đề**: backend lỗi 500 và response lỗi thiếu CORS khiến frontend không đọc được thông tin lỗi. Cần khắc phục **nguyên nhân 500**, đồng thời áp chính sách CORS phù hợp trên các error paths để frontend xử lý an toàn.

### 11.3. CDN/cache trộn header theo Origin

Nếu backend phản hồi ACAO theo `Origin` nhưng CDN cache không phân biệt header này, client ở origin B có thể nhận response đã cache với ACAO của origin A; gây lỗi chỉ theo vùng/POP hoặc sau cache warm-up.

Kiểm tra `Vary: Origin`, cache key, response cache-control, access logs, CDN config và điều kiện credentials. **Vary không tự động thay thế cấu hình cache an toàn** nếu CDN không tôn trọng hoặc có cache key riêng. Không bật cache public cho response có cookie/token chỉ để tăng hiệu năng.

### 11.4. Duplicate/multiple ACAO

Nếu backend trả:

~~~http
Access-Control-Allow-Origin: https://portal.example.test
~~~

nhưng proxy lại bổ sung:

~~~http
Access-Control-Allow-Origin: *
~~~

browser có thể nhìn thấy **nhiều giá trị ACAO** và từ chối. Đừng cho rằng “càng nhiều header càng an toàn”. Cần một nơi thống nhất quyết định origin, hoặc cấu hình các lớp sao cho response cuối cùng chỉ có giá trị hợp lệ.

### 11.5. CORS theo method, headers và origin chính xác

Allowlist phải xét **scheme, hostname, port**, không chỉ tên miền cấp cao. Ví dụ `http://localhost:3000` và `http://127.0.0.1:3000` khác origin, dù cùng loopback máy developer. `http://localhost:3000` và `http://localhost:5173` khác cổng.

Không mở `*` toàn production chỉ vì dev server đổi port. Hãy dùng danh sách origin môi trường phát triển chính xác, hoặc một **development proxy same-origin** theo kiến trúc, tách khỏi cấu hình API sản xuất.

## 12. gRPC-Web và Connect trong trình duyệt

### 12.1. Native gRPC và browser không giống nhau

gRPC native thường dùng HTTP/2 và cơ chế framing/trailers của gRPC. Một ứng dụng JavaScript chạy trong browser không có quyền điều khiển HTTP/2 transport/framing như một gRPC native client tùy ý. Vì vậy frontend thường dùng **gRPC-Web**, **Connect** hoặc gateway phù hợp.

Một đường phổ biến:

~~~mermaid
flowchart LR
    B["Browser frontend<br/>gRPC-Web / Connect"] --> P["Edge/proxy hỗ trợ browser protocol"]
    P --> S["gRPC backend<br/>native HTTP/2"]
    S --> D["Dependency"]
~~~

Nếu `grpcurl` gọi thẳng backend thành công nhưng browser gRPC-Web thất bại, kết quả ấy **không chứng minh** browser protocol và CORS được cấu hình đúng. Có thể lỗi tại gRPC-Web proxy, method routing, preflight hoặc response headers/trailers.

### 12.2. Vì sao gRPC-Web thường phát sinh preflight?

gRPC-Web có thể gửi những header hoặc Content-Type không thuộc tập CORS-safelisted, ví dụ:

~~~http
POST /package.OrderService/GetOrder HTTP/1.1
Origin: https://portal.example.test
Content-Type: application/grpc-web+proto
X-Grpc-Web: 1
X-User-Agent: grpc-web-javascript/...
~~~

Browser có thể preflight với:

~~~http
OPTIONS /package.OrderService/GetOrder HTTP/1.1
Origin: https://portal.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-grpc-web,x-user-agent
~~~

Cấu hình proxy/edge cần cho đúng origin, method và **các header thực sự được client yêu cầu**. Đừng copy một allowlist cứng từ ví dụ mà bỏ sót header authentication hoặc metadata tùy ứng dụng.

### 12.3. Expose gRPC status/metadata nếu client cần

Đường gRPC-Web có thể biểu diễn kết quả gRPC qua response metadata/trailers hoặc payload framing tùy chế độ. Client cần lấy status, message, trailer hoặc custom metadata đúng theo giao thức. Trong một số triển khai, proxy được cấu hình expose header như:

~~~http
Access-Control-Expose-Headers: grpc-status, grpc-message, grpc-status-details-bin, X-Request-ID
~~~

Không phải mọi browser/protocol đều lấy grpc-status theo **cùng cách** từ HTTP response headers; gRPC-Web có cách truyền trailers riêng, còn Connect có quy tắc riêng. Kiểm tra library/proxy version thực tế. **HTTP 200 không bảo đảm RPC thành công**; phải đọc kết quả client-level (`grpc-status`/Connect error), deadline và tracing.

### 12.4. Phân biệt ba lỗi trong cùng ticket gRPC-Web

| Quan sát | Miền lỗi ưu tiên |
| --- | --- |
| OPTIONS thất bại, POST gRPC-Web không xuất hiện ở proxy | Browser preflight, CORS/route/auth/network của OPTIONS |
| OPTIONS thành công, POST tới proxy, backend trả gRPC status lỗi | Proxy/backend/dependency hoặc auth RPC; kiểm tra metadata/status |
| Response POST có gRPC error nhưng browser không đọc được | Actual response thiếu CORS/expose hoặc chính sách browser; song song điều tra RPC error |
| `grpcurl` direct OK, browser client fail | Đường gRPC-Web/Connect, CORS, proxy, headers/credentials khác; không khẳng định backend khỏe cho mọi request |

## 13. Quy trình chẩn đoán thực hành theo bằng chứng

~~~mermaid
flowchart TD
    A["Ghi URL, origin, browser/version, hành động và thời gian"] --> B["Xem Console + Network cùng request"]
    B --> C{"Request có rời browser?"}
    C -->|Không| D["CSP, mixed content, extension, service worker, code"]
    C -->|Có| E{"Có OPTIONS preflight?"}
    E -->|Có| F{"OPTIONS thành công theo CORS?"}
    F -->|Không| G["So status, allow headers/methods/origin, auth/proxy và network"]
    F -->|Có| H["Xem request thật"]
    E -->|Không| H
    H --> I{"Có HTTP response thật?"}
    I -->|Không| J["DNS/IP/TCP/TLS, flow, capture, server log"]
    I -->|Có| K{"CORS actual response hợp lệ?"}
    K -->|Không| L["ACAO/ACAC, origin, redirect, duplicate headers, error path"]
    K -->|Có| M["HTTP auth/status/body; gRPC status; frontend code"]
    D --> N["Thu bằng chứng độc lập và đối chứng"]
    G --> N
    J --> N
    L --> N
    M --> N
    N --> O["Chỉ sửa có phê duyệt, đo lại end-to-end và cập nhật kết luận"]
~~~

### Bước 1 — Đóng khung triệu chứng

Ghi: trang nguồn `scheme://host:port`, URL API, browser/version, method, credentials mode, header names (không token), source network/VPN/proxy, thời gian và điều người dùng làm. Hỏi có xảy ra ở mọi browser/máy hay chỉ một profile, chỉ production hay chỉ localhost.

### Bước 2 — Đọc Console và Network **của lần lỗi thật**

Phân biệt **OPTIONS** với request thật. Ghi status, `Origin`, `Access-Control-Request-*`, `Access-Control-Allow-*`, redirect và dấu hiệu CSP/mixed content. Nếu browser hiển thị “blocked by CORS”, chưa được loại trừ DNS/TCP/TLS cho request đang chạy.

### Bước 3 — Xác minh HTTP bằng một nguồn độc lập

Dùng `curl -i` với `Origin` và mô phỏng preflight; đối chiếu **response cuối qua đúng proxy**. Nếu browser dùng credentials, ghi khác biệt; curl không tự enforce CORS hay cookie policy. Nếu curl thành công nhưng browser fail, tìm browser policy/origin/header/method/proxy, không tự kết luận mạng hoàn toàn tốt.

### Bước 4 — Kiểm tra server/proxy log và luồng mạng

Tìm cùng **timestamp, path, method, source, request ID**:

- Không thấy OPTIONS ở proxy: có thể browser chưa gửi, DNS/TCP/TLS/network hoặc policy chặn trước;
- OPTIONS tới proxy, response 401/405: lỗi xử lý OPTIONS/auth/route;
- OPTIONS 204, POST đến backend 401: lỗi auth của POST, không phải preflight;
- POST 200 nhưng browser chặn: actual ACAO/ACAC hoặc browser policy;
- Không có HTTP response vì SYN/TLS không hoàn tất: điều tra transport/network.

Không coi **server log không có request** là bằng chứng tuyệt đối browser không gửi; request có thể bị drop trước điểm ghi log hoặc vào replica khác.

### Bước 5 — Đối chứng một biến

Ví dụ có thể kiểm soát:

- Cùng API, **browser cross-origin** và **curl có Origin**;
- Cùng browser, origin dev port 3000 so với 5173 (trong môi trường được phép);
- Cùng request, **có/không custom header** để xem preflight;
- Cùng API, error status 200 so với 401/500 để kiểm tra CORS trên error path;
- Cùng client, VPN với LAN; chú ý DNS/IP và proxy có thể khác;
- Cùng proxy, response từ hai POP/CDN để kiểm tra cache/Vary.

Mỗi lần chỉ thay một yếu tố nếu có thể; ghi các biến không kiểm soát được để tránh suy quá mức.

### Bước 6 — Xác minh sửa lỗi không làm mở rộng quyền ngoài ý muốn

Sau khi thay cấu hình được phê duyệt, thử:

1. Origin đúng được phép, preflight và request thực hoàn tất;
2. Origin **không nằm trong allowlist** không được browser cho đọc response;
3. Credentials chỉ hoạt động theo chính sách, không dùng wildcard sai;
4. HTTP error paths vẫn có CORS hợp lệ theo thiết kế để frontend xử lý status;
5. Auth/authorization/CSRF vẫn được thực thi;
6. Browser thật hoạt động và log server ghi đúng request; không chỉ kiểm tra curl.

Không tắt web security/CORS của browser, không vô hiệu kiểm tra chứng chỉ và không đặt `Access-Control-Allow-Origin: *` bừa bãi trên endpoint nhạy cảm.

## 14. Tám tình huống phân tích nguyên nhân

### Tình huống A — GET HTTP 200 nhưng JS không đọc được body

**Triệu chứng:** DevTools Network cho thấy `GET /orders` trả 200, curl nhận JSON. Console báo “No Access-Control-Allow-Origin header”.

**Bằng chứng:** request header có `Origin: https://portal.example.test`, actual response không có ACAO; TCP/TLS hoàn tất, backend log có request 200.

**Suy luận:** có bằng chứng rõ **CORS response policy không cho JavaScript đọc**, không phải lỗi kết nối. Kiểm tra cấu hình allowlist và nơi proxy gắn/xóa header. Sau sửa, xác minh JS thật đọc được JSON từ origin được phép; origin lạ vẫn bị hạn chế.

### Tình huống B — OPTIONS 401, POST không xuất hiện

**Triệu chứng:** frontend POST JSON với Authorization, browser báo CORS. DevTools có `OPTIONS /orders` trả 401, không có POST.

**Bằng chứng:** API gateway bắt bearer token với mọi method, OPTIONS không có bearer token. Access log xác nhận 401 ở auth middleware trước CORS.

**Suy luận:** **preflight bị auth middleware chặn**. Cần cấu hình xử lý OPTIONS và kiểm CORS theo chính sách, còn **POST thực vẫn phải xác thực**. Không mở tất cả endpoint không cần auth; chỉ điều chỉnh đúng vị trí preflight và kiểm chứng hậu sửa.

### Tình huống C — POST 403 nhưng Console báo CORS

**Triệu chứng:** OPTIONS 204 đúng, POST được gửi và gateway trả 403, nhưng DevTools báo CORS và JavaScript không thấy status 403.

**Bằng chứng:** log gateway ghi `POST /orders 403` do permission denied; response 403 do security layer tạo ra **thiếu ACAO** dù response 200 có.

**Suy luận:** có **hai việc riêng**: tài khoản thiếu quyền và CORS không nhất quán trên error path. Sửa quyền truy cập nếu nghiệp vụ yêu cầu, đồng thời bảo đảm response lỗi có CORS đúng để frontend nhận 403. Không gán vấn đề auth cho DNS hay TCP.

### Tình huống D — CSP chặn trước khi có TCP request

**Triệu chứng:** browser Console báo vi phạm `connect-src`, Network không có request tới `api.example.test`. Curl từ cùng máy kết nối HTTPS bình thường.

**Bằng chứng:** frontend CSP chỉ cho `'self'` và một host khác; API chưa nằm trong `connect-src`.

**Suy luận:** request bị **chính sách của tài liệu frontend** ngăn, không có bằng chứng firewall chặn. Đánh giá allowlist CSP cần mở theo kiến trúc, chỉ thêm origin API được cho phép. CORS server có thể vẫn cần kiểm tra riêng sau khi CSP không còn chặn.

### Tình huống E — Browser qua VPN báo Failed to fetch, curl TLS fail

**Triệu chứng:** frontend báo generic network error, Console có `ERR_CERT_AUTHORITY_INVALID`. Curl với xác minh TLS chuẩn cũng báo certificate chain lỗi; curl `-k` thì nhận HTTP 200.

**Bằng chứng:** proxy TLS inspection trên VPN dùng CA chưa được tin cậy trên client; TLS handshake không được browser chấp nhận.

**Suy luận:** đây là **lỗi trust/certificate hoặc chính sách TLS**, không giải quyết bằng ACAO. Không dùng `-k` làm “fix”; cần xử lý cert/CA/proxy theo quản trị và đo lại browser có TLS hợp lệ.

### Tình huống F — CORS chỉ lỗi khi có cookie

**Triệu chứng:** `fetch` không có credentials đọc được JSON; bật `credentials: "include"` thì bị CORS.

**Bằng chứng:** response có `Access-Control-Allow-Origin: *`, không có `Access-Control-Allow-Credentials: true`. Một số request còn không có cookie do SameSite/policy.

**Suy luận:** credentialed request không được phép đọc với wildcard ACAO. Cần server allowlist origin chính xác và ACAC khi phù hợp, đồng thời kiểm tra cookie/CSRF/auth **riêng**. Không thêm `Access-Control-Allow-Credentials: true` bên cạnh wildcard rồi cho rằng đã sửa.

### Tình huống G — Chỉ một CDN POP trả ACAO sai

**Triệu chứng:** từ LAN A browser hoạt động, qua VPN B một số lần báo CORS. Cùng hostname nhưng edge khác nhau.

**Bằng chứng:** response từ POP B có ACAO cho một origin cũ; backend reflect allowlist nhưng CDN cache key không xét `Origin`, thiếu `Vary: Origin`. POP A có response đúng.

**Suy luận:** có **khác biệt cache/proxy CORS theo POP/Origin**, không nhất thiết đứt network VPN. Kiểm tra chính sách cache với dữ liệu authenticated; sửa cache key/Vary theo đúng kiến trúc và xác minh cả origin allowed/denied ở các POP.

### Tình huống H — gRPC-Web bị lỗi nhưng grpcurl native thành công

**Triệu chứng:** `grpcurl` gọi backend unary RPC thành công; trang browser gọi gRPC-Web báo CORS.

**Bằng chứng:** browser preflight có `Access-Control-Request-Headers: content-type,x-grpc-web,x-user-agent`, proxy chỉ allow `Content-Type`. Không có POST thực.

**Suy luận:** lỗi **gRPC-Web preflight tại proxy/browser boundary**. Backend native hoạt động không giải quyết header preflight. Bổ sung allowlist headers theo client/proxy thực, xác minh POST được gửi, `grpc-status` đúng và kết quả RPC hoàn thành. Không thay TCP keepalive hoặc DNS backend.

## 15. Các hiểu nhầm nguy hiểm

| Kết luận vội | Vì sao không đủ/sai | Cách kiểm chứng |
| --- | --- | --- |
| “Curl HTTP 200 thì CORS chắc chắn đúng.” | Curl không thực thi SOP/CORS | Mô phỏng Origin/preflight và thử browser thật |
| “CORS là lỗi của server TCP.” | CORS thường là quyền script đọc response HTTP | Xem DNS/TCP/TLS vs ACAO trong Network |
| “OPTIONS 204 là POST sẽ thành công.” | Auth/route/backend POST có thể lỗi, actual ACAO cũng cần | Kiểm tra POST status và response headers |
| “POST 401 nghĩa là preflight fail.” | 401 có thể là request thực sau preflight thành công | Phân biệt OPTIONS và POST entries |
| “CORS chặn mọi cross-origin request không được gửi.” | Một số request vẫn gửi; browser hạn chế đọc | Xem actual request/server log |
| “Bật Access-Control-Allow-Origin * là an toàn.” | Có thể mở quyền đọc dữ liệu không mong muốn; sai với credentials | Allowlists và auth/CSRF |
| “ACAO cùng nhiều origin qua dấu phẩy sẽ tốt.” | Không đúng định dạng CORS ACAO | Trả một origin hợp lệ theo allowlist |
| “Có ACAO trên 200 là đủ.” | Error path/redirect/OPTIONS có thể thiếu | Kiểm tra mọi response liên quan |
| “Cookie mất nghĩa là CORS lỗi.” | SameSite/Secure/third-party cookie policy độc lập | Xem Cookies tab và auth logs |
| “Thiếu OPTIONS nghĩa là CORS tắt.” | GET safelisted hoặc preflight cache | Ghi method/header/Origin và cache |
| “ERR_FAILED luôn là CORS.” | Lỗi generic có thể do mạng/TLS/policy khác | Console + Network + log/capture |
| “CSP là header của API cần sửa.” | CSP connect-src thường thuộc tài liệu frontend | Đọc response CSP của trang nguồn |
| “Trang HTTPS gọi HTTP thì sửa CORS là được.” | Mixed content có thể bị chặn trước HTTP | Sửa scheme/HTTPS theo thiết kế |
| “grpcurl thành công nghĩa gRPC-Web sẽ hoạt động.” | Browser protocol/proxy/CORS khác native gRPC | Kiểm tra preflight/POST/proxy/grpc-status |
| “WebSocket chỉ cần CORS header.” | WebSocket không dùng fetch preflight; cần kiểm Origin/auth riêng | Xem handshake và server Origin policy |
| “Không thấy API log là browser không gửi.” | Request có thể tới proxy khác, bị drop trước log | Tìm điểm ingress, flow/capture |

## 16. Bài thực hành có hướng giải

### Bài tập 1 — Xác định origin đúng

Trang có origin `https://portal.example.test`. Cho các URL:

~~~text
A. https://portal.example.test:443/users
B. http://portal.example.test/users
C. https://api.example.test/users
D. https://portal.example.test:8443/users
E. https://portal.example.test/users?x=1
~~~

**Yêu cầu:** phân loại cùng/khác origin.

**Gợi ý:** A và E cùng origin; B khác scheme, C khác host, D khác port. Path/query không đổi origin. CORS chỉ xét cross-origin theo cơ chế mà resource/request cần, không phải mọi tài nguyên khác origin đều bị chặn tải.

### Bài tập 2 — Preflight bị chặn ở đâu?

Dữ liệu:

~~~text
Frontend: POST application/json + Authorization
Network: OPTIONS /orders -> 401
Network: không thấy POST /orders
Gateway log: OPTIONS blocked by auth middleware
Backend log: không có POST
~~~

**Hỏi:** đã chứng minh lỗi gì? Cần sửa tầng nào?

**Gợi ý:** request thực chưa gửi vì preflight bị auth chặn. Cần xử lý OPTIONS/CORS theo policy tại gateway, nhưng **giữ xác thực** cho POST thực. Đo lại cả OPTIONS và POST, không coi HTTP 204 OPTIONS là đủ.

### Bài tập 3 — HTTP 200 nhưng fetch từ chối

~~~text
GET /users: HTTP 200
Origin: https://portal.example.test
Response: không có Access-Control-Allow-Origin
curl -i GET: HTTP 200, JSON hợp lệ
JS: TypeError: Failed to fetch; Console: CORS missing ACAO
~~~

**Hỏi:** có bằng chứng lỗi mạng TCP không?

**Gợi ý:** không. HTTP 200 đã về; JS bị chặn đọc do policy CORS trên response. So config middleware/proxy, trả ACAO hợp lệ cho origin được phép, thử lại browser và origin không được phép.

### Bài tập 4 — Cookie và wildcard

Frontend có `credentials: "include"`. Server trả:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

**Hỏi:** cấu hình này có đủ không, và còn điều gì cần xem?

**Gợi ý:** không hợp lệ cho credentialed CORS; ACAO phải là origin phù hợp allowlist, ACAC true nếu cần. Đồng thời xem cookie SameSite/Secure/third-party policy và CSRF/auth; CORS không thay thế phân quyền.

### Bài tập 5 — CORS hay CSP?

~~~text
Console: Refused to connect because it violates CSP connect-src
Network: không có GET/OPTIONS tới API
curl HTTPS API từ cùng host: 200
Frontend CSP: connect-src 'self'
~~~

**Hỏi:** thêm ACAO vào API có sửa được không?

**Gợi ý:** chưa. Browser chặn trước request theo CSP của trang; sửa connect-src trong frontend chính xác theo thiết kế và kiểm thử lại. Sau đó còn có thể cần CORS response ở API nếu cross-origin.

### Bài tập 6 — Lỗi 500 bị CORS che

~~~text
GET bình thường: 200 + ACAO đúng
GET lúc lỗi: 500 + không ACAO
Browser: CORS error; không đọc được body lỗi
Proxy log: upstream timeout
~~~

**Hỏi:** có mấy vấn đề cần báo cáo?

**Gợi ý:** (1) upstream/backend timeout gây 500, cần điều tra request ID/latency; (2) thiếu CORS trên error path làm browser không đọc được error response. Sửa cả hai theo chức năng, không gọi CORS là nguyên nhân của upstream timeout.

### Bài tập 7 — gRPC-Web header chưa được cho phép

Preflight:

~~~http
OPTIONS /package.Service/Call
Origin: https://portal.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-grpc-web,x-user-agent,authorization
~~~

Response:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type, X-Grpc-Web
~~~

**Hỏi:** browser có thể gửi POST thực không?

**Gợi ý:** preflight **chưa cho phép đủ headers** do `x-user-agent` và `authorization` không được liệt kê; browser có thể từ chối. Cần đối chiếu chính sách với client thực, bổ sung các header được phép theo least privilege, rồi kiểm tra gRPC-Web proxy và `grpc-status` của POST.

### Bài tập 8 — Lập kế hoạch chẩn đoán “browser fail, curl OK”

Bạn nhận ticket: “Trang production lỗi sau khi chuyển CDN, trên laptop curl API OK; chỉ một vài nhân viên VPN thấy Failed to fetch.”

**Yêu cầu:** lập kế hoạch ít nhất sáu bước không thay cấu hình.

**Gợi ý đáp án:**

1. Thu browser/version, frontend origin, API URL/method, credentials mode, VPN/proxy, thời điểm và request ID.
2. Xem Console/Network: CSP/mixed content hay CORS; OPTIONS/actual? HTTP status?
3. Xác định DNS, IP, CDN POP và TLS endpoint thật của browser/laptop.
4. Dùng curl với `Origin` và mô phỏng OPTIONS, **qua cùng proxy/edge** nếu có.
5. So CDN/header cache, `Vary: Origin`, error paths, redirect và server access log.
6. Kiểm chứng nguồn VPN/LAN và một profile browser khác có kiểm soát, so request cùng thời điểm.
7. Đề xuất giả thuyết cạnh tranh (ACAO/cache theo POP; proxy/VPN/TLS; CSP hoặc credentials) và phép thử phân biệt, không tự tắt CORS.

## 17. Mẫu phiếu điều tra sự cố CORS/chính sách trình duyệt

~~~text
Mã sự cố và ảnh hưởng người dùng:
Thời điểm, múi giờ, browser/version, OS và profile:
Frontend URL/origin (scheme, host, port):
API URL/path, method, credentials mode:
Request header names, Content-Type, Origin (không lưu token):
Nguồn IP/VLAN/VPN, proxy, DNS và IP đích thực:
HTTPS/TLS status, certificate/SNI, remote address:
Console error nguyên văn, CSP/mixed-content/extension signs:
DevTools Network: preflight? method, status, initiator, timing:
Access-Control-Request-Method/Headers:
Preflight response: status, ACAO, ACAM, ACAH, ACAC, max-age:
Actual response: status, ACAO, ACAC, ACEH, Vary, redirect:
Cookie gửi/không gửi, SameSite/Secure/policy (chỉ metadata):
Service worker/cache/CDN POP/edge/backend instance:
Curl mô phỏng Origin/preflight: command, status và headers:
Server/gateway access log theo method/source/timestamp:
Packet capture/flow: SYN/TLS/HTTP terminator (nếu có):
gRPC-Web/Connect: proxy, grpc-status, message/trailers:
Đối chứng browser/curl/proxy/VPN/cùng IP và thời gian:
Quan sát đã xác minh:
Giả thuyết chính và bằng chứng:
Giả thuyết cạnh tranh/điều chưa chứng minh:
Phép thử phân biệt tiếp theo:
Thay đổi được phê duyệt, giới hạn Origin/method/header:
Kết quả readback/đo lại thành công, 4xx/5xx và origin không được phép:
~~~

Một báo cáo chỉ ghi “CORS error” mà không nêu **origin, method, OPTIONS hay actual request, status, response headers và log proxy** khó giúp ca trực sau tìm được nguyên nhân.

## 18. Ghi nhớ và nguyên tắc xử lý

- **CORS là chính sách browser cho phép JavaScript ở một origin đọc response từ origin khác**; nó khác firewall, DNS/TCP/TLS và không thay authentication/authorization/CSRF.
- Browser có thể **chặn trước khi gửi request** (CSP/mixed content), **dừng sau OPTIONS** (preflight không đạt), hoặc **nhận HTTP 200 nhưng không cho JS đọc** (actual response CORS không hợp lệ). Ba hiện tượng cần ba phép thử khác nhau.
- `curl` có thể gọi API thành công mà browser vẫn bị CORS; curl **không áp SOP/CORS**. Hãy gửi header `Origin` và mô phỏng `OPTIONS` để xem server trả gì, sau đó xác minh **trong browser thật**.
- Một preflight thành công **không bảo đảm** POST/RPC thực thành công. Kiểm tra status và ACAO/ACAC trên cả đường thành công lẫn error path.
- Với `credentials: "include"`, **không dùng wildcard ACAO**; kiểm tra cookie/SameSite/Secure, allowlist chính xác và CSRF.
- CSP `connect-src`, mixed content, extension, service worker và browser local-network policy có thể gây lỗi trông giống CORS; DevTools Console/Network là điểm phân biệt ban đầu.
- Với **gRPC-Web/Connect**, cần kiểm tra browser protocol/proxy, preflight headers và kết quả `grpc-status`; thành công của gRPC native không chứng minh đường browser hoạt động.
- Kết luận có giá trị phải nêu **request đã đi tới đâu, HTTP response có hay chưa, browser đang chặn lý do gì và số liệu nào xác minh giả thuyết**. Chỉ sửa cấu hình theo least privilege, có phép đối chứng và kiểm tra lại.

**Nguyên tắc cuối:** đừng biến mọi `Failed to fetch` thành lỗi CORS, cũng đừng biến mọi thông báo CORS thành lỗi mạng. Hãy **theo dấu từng bước từ trình duyệt qua DNS, TCP, TLS, HTTP và chính sách bảo mật để khoanh đúng ranh giới lỗi**, rồi kiểm chứng bằng log và phép thử tái hiện trước khi sửa.
