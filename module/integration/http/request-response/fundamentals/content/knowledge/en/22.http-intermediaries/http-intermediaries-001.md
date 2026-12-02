# Forward proxy, reverse proxy và đường đi của yêu cầu

Khi truy cập một website hoặc gọi một API, ta thường hình dung **client gửi HTTP request trực tiếp đến server và nhận response**. Trong thực tế, thông điệp có thể đi qua proxy của doanh nghiệp, CDN, bộ cân bằng tải, reverse proxy, API gateway hoặc WAF. Mỗi thành phần trung gian (*HTTP intermediary*) có thể đọc, định tuyến, xác thực, lưu cache, giới hạn lưu lượng hoặc chuyển đổi thông điệp — tùy vai trò và cấu hình.

Hai khái niệm cần phân biệt trước tiên là **forward proxy** (đại diện phía client khi truy cập một origin) và **reverse proxy** (đứng trước một hoặc nhiều origin để tiếp nhận request từ bên ngoài). Sự khác biệt không chỉ ở vị trí trên sơ đồ: nó ảnh hưởng đến **đích kết nối, request target, TLS, credential, cách xử lý header, cache, lỗi và quyền tin cậy**.

Bài thuộc chương **Trung gian HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, với mục tiêu hiểu đầy đủ hành trình HTTP request–response qua URL, method, status, header, body, phiên bản giao thức và kết nối; thực hành phân tích redirect, content negotiation, cache và các lỗi truyền tải trong giao tiếp client–server.

Sau bài học, bạn có thể:

- Giải thích forward proxy, reverse proxy, gateway, CDN, WAF và load balancer dựa trên **vai trò** chứ không chỉ dựa vào tên sản phẩm.
- Vẽ đường đi của một request/response qua nhiều **hop**, phân biệt origin URL với endpoint đang được kết nối ở từng hop.
- Đọc request-target `absolute-form`, `origin-form` và `authority-form` của HTTP/1.1; hiểu `CONNECT` và HTTPS tunneling.
- Phân tích reverse proxy **TLS termination**, upstream routing, `Host`/`:authority` và những thông tin forwarded phải kiểm chứng.
- Phân biệt **forwarding**, **redirect** và **response do cache tạo**, không nhầm một chặng mạng với một HTTP request mới.
- Kiểm tra các field `Via`, `Forwarded`, `X-Forwarded-*`, `Connection`, `Authorization`, `Proxy-Authorization`, `Content-Length` và `Transfer-Encoding`.
- Chẩn đoán `407`, `502`, `503`, `504`, cache sai biến thể và các lỗi do trung gian gây ra.
- Áp dụng các biện pháp chống SSRF, open proxy, request smuggling, rò credentials và giả mạo địa chỉ client.

## 1. Ba mô hình đường đi: trực tiếp, forward proxy, reverse proxy

### 1.1. Client kết nối trực tiếp với origin

~~~mermaid
flowchart LR
    C["Client / browser"] -->|"HTTPS request"| O["Origin server"]
    O -->|"HTTP response"| C
~~~

Client chọn URL tài nguyên, giải quyết địa chỉ mạng của host, thiết lập kết nối cần thiết và trao đổi HTTP với origin hoặc endpoint cung cấp dịch vụ ấy. Mô hình này là điểm khởi đầu để hiểu method, status, headers và body.

Tuy nhiên, ngay cả khi client *tưởng* đang kết nối với host website, cấu hình DNS, CDN hoặc tầng hạ tầng có thể khiến một edge server thực sự nhận kết nối. Vì vậy, “địa chỉ origin trong URL” và “máy vật lý xử lý request” không nhất thiết đồng nhất.

### 1.2. Forward proxy đứng về phía client

~~~mermaid
flowchart LR
    C["Client"] -->|"Kết nối tới proxy đã cấu hình"| F["Forward proxy"]
    F -->|"Request đến origin"| O["Origin"]
    O -->|"Response"| F
    F -->|"Response tới client"| C
~~~

Một **forward proxy** nhận request của client để thay client truy cập một server đích. Client hoặc môi trường của nó thường **biết và cấu hình** proxy, ví dụ qua thiết lập hệ điều hành, trình duyệt, HTTP client, chính sách doanh nghiệp hoặc cơ chế discovery.

Tác vụ hay gặp: kiểm soát kết nối ra Internet, kiểm tra chính sách truy cập, yêu cầu xác thực proxy, ghi nhận truy cập, cache HTTP phù hợp và giới hạn destination.

**Điểm phân biệt:** Origin là đích **mà client muốn truy cập**; forward proxy là **điểm mạng trung gian mà client gửi kết nối đến** để đạt đích đó.

### 1.3. Reverse proxy đứng trước origin

~~~mermaid
flowchart LR
    C["Browser / API client"] -->|"https://api.example"| R["Reverse proxy / ingress"]
    R -->|"Upstream A"| A["Application A"]
    R -->|"Upstream B"| B["Application B"]
    A --> R
    B --> R
    R -->|"Response"| C
~~~

Một **reverse proxy** nhận request từ phía client như điểm truy cập công khai của một dịch vụ, rồi chọn **upstream** phù hợp để phục vụ. Client thường **không biết** tên host/port nội bộ hoặc số lượng backend và không cần tự cấu hình proxy.

Tác vụ thường gặp: TLS termination, định tuyến theo host/path, cân bằng tải, kiểm tra WAF, xác thực tại edge, rate limiting, response compression và caching.

**Điểm phân biệt:** Client nghĩ rằng mình đang nói chuyện với `api.example`. Reverse proxy là thành phần **đại diện cho origin ở phía nhận request**, dù phía sau có nhiều service.

### 1.4. Bảng đối chiếu nhanh

| Câu hỏi | Forward proxy | Reverse proxy |
|---|---|---|
| Thường do ai triển khai? | Phía client, tổ chức quản lý client hoặc mạng đi ra | Phía đơn vị vận hành website/API |
| Client có thường biết địa chỉ proxy? | Có, qua cấu hình hoặc discovery | Thường không cần biết; chỉ biết domain dịch vụ |
| Đối tượng được đại diện | Client khi truy cập server đích | Origin/backend khi phục vụ client |
| Chức năng tiêu biểu | Egress control, allowlist, proxy authentication, HTTP caching | Ingress routing, TLS termination, load balancing, WAF, cache |
| URL trong ứng dụng client | Vẫn là URL **tài nguyên gốc** | Vẫn là URL công khai của dịch vụ |
| Có thể yêu cầu `407`? | Có, khi proxy cần xác thực | `407` mang ngữ nghĩa proxy authentication; reverse proxy thường dùng cơ chế xác thực dịch vụ/client riêng |
| Có thể lưu cache? | Có, theo chính sách HTTP | Có, nếu cấu hình làm cache/CDN |
| Có thể xử lý HTTPS? | Thường dùng `CONNECT` để tạo tunnel; cũng có mô hình kiểm tra TLS được ủy quyền | Thường kết thúc TLS ở edge hoặc pass-through tới backend |
| Có phải mọi triển khai đều giống nhau? | Không | Không |

Tên “proxy” phản ánh **vai trò trong một tương tác**, không phải nhãn cố định cho một máy. Một gateway có thể là reverse proxy đối với client bên ngoài và đồng thời là HTTP client khi gọi upstream; một hệ thống có thể đi qua **cả hai loại**.

## 2. Request và response qua nhiều hop

Giả sử nhân viên dùng trình duyệt trong mạng doanh nghiệp để gọi một API công khai. Mạng yêu cầu dùng forward proxy; API đặt reverse proxy trước backend.

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant F as Forward proxy
    participant R as Reverse proxy
    participant O as Origin API
    C->>F: Kết nối HTTPS qua CONNECT tunnel
    F->>R: Kết nối TCP tới api.example:443
    Note over C,R: TLS và HTTP giữa browser với reverse proxy qua tunnel
    C->>R: GET /orders/7 (HTTP bên trong TLS)
    R->>O: GET /orders/7 qua upstream riêng
    O-->>R: 200 + JSON
    R-->>C: 200 + JSON (qua tunnel)
~~~

Sơ đồ cố tình **không vẽ forward proxy đọc được GET trong tunnel**: khi `CONNECT` thiết lập tunnel và TLS là end-to-end từ browser tới reverse proxy, forward proxy chỉ chuyển byte của kết nối TLS. Nó có thể biết đích tunnel và metadata mạng phù hợp, nhưng **không tự đọc được HTTP header/body được TLS bảo vệ**.

Đối với HTTP thuần không dùng tunnel, forward proxy có thể nhận và xử lý thông điệp HTTP trực tiếp:

~~~text
Request từ client
    → HTTP/1.1 forward proxy nhận absolute-form request target
    → proxy kiểm tra chính sách và chọn origin
    → proxy tạo/forward HTTP request upstream
    → origin xử lý URL, method, header, body
    → origin trả status và response
    → proxy có thể xử lý/cache/forward response
    → client nhận kết quả
~~~

### 2.1. Phân biệt “hop” với “request”

Một **hop HTTP** là một lần chuyển thông điệp giữa hai HTTP peers, thường qua một kết nối giao thức tương ứng. Một request logic có thể được proxy **chuyển tiếp** qua nhiều hop.

Đừng nhầm với:

- **Redirect**: server trả `3xx` cùng `Location`; client quyết định tạo một **request mới** đến URL khác.
- **Retry**: client hoặc một trung gian lặp lại một hoạt động có điều kiện; nếu request có tác dụng phụ cần xét idempotency.
- **Cache hit**: proxy/cache đáp ứng request mà **không gọi origin**.
- **Subrequest nội bộ**: gateway có thể gọi nhiều service vì nghiệp vụ; không phải tất cả đều là bản sao nguyên vẹn của request client.

### 2.2. Ai tạo status mà client thấy?

Response status có thể đến từ origin **hoặc intermediary**:

| Kết quả quan sát | Thành phần có thể tạo |
|---|---|
| `200 OK` với dữ liệu từ cache | Cache/CDN trả response đã lưu hợp lệ |
| `302 Found` | Origin hoặc gateway được cấu hình điều hướng |
| `401 Unauthorized` | Origin hoặc thành phần authentication của dịch vụ |
| `407 Proxy Authentication Required` | Forward proxy yêu cầu credentials |
| `429 Too Many Requests` | Gateway, rate limiter hoặc origin |
| `502 Bad Gateway` | Gateway/proxy nhận upstream response không hợp lệ hoặc lỗi tương ứng |
| `503 Service Unavailable` | Gateway hoặc origin đang không phục vụ |
| `504 Gateway Timeout` | Gateway/proxy không nhận upstream response kịp thời |

Vì thế, **status không cho biết chắc chắn tầng nào lỗi**. Khi debug, cần nhìn log/trace của từng hop và các trường response hợp lệ, không dựa vào một biểu tượng “server error”.

## 3. Những gì xảy ra khi client chọn URL

Giả sử client yêu cầu:

~~~text
https://api.example/v1/orders/7?view=detail
~~~

URL này cung cấp scheme `https`, authority `api.example`, path `/v1/orders/7` và query `view=detail`. Nhưng **endpoint kết nối mạng** phụ thuộc đường đi:

- Truy cập trực tiếp hoặc qua reverse proxy công khai: client kết nối địa chỉ của `api.example` (có thể do DNS trỏ tới CDN/edge).
- Dùng forward proxy HTTP: client thường kết nối đến **proxy đã cấu hình**, còn proxy xử lý đích cuối.
- Dùng HTTPS thông qua forward proxy HTTP: client có thể gửi `CONNECT api.example:443` tới proxy, sau đó thiết lập TLS và trao đổi HTTP qua tunnel.

**URI của tài nguyên không đổi chỉ vì có forward proxy.** Một HTTP client không nên tự sửa request URI thành `http://proxy.corp.example/...` để “truy cập website qua proxy”. Cấu hình proxy và URL tài nguyên là hai khái niệm độc lập.

### 3.1. DNS được giải quyết ở đâu?

Tùy kiểu proxy và giao thức:

- Với kết nối trực tiếp, client thường phân giải host đích để chọn địa chỉ IP.
- Với forward proxy HTTP, client kết nối địa chỉ của proxy; **proxy có thể** phân giải địa chỉ host đích cho yêu cầu outbound.
- Với tunnel `CONNECT` đến host:port, proxy thường thiết lập kết nối tới đích dựa trên authority được yêu cầu và chính sách của proxy.
- Với reverse proxy, client phân giải domain public ra địa chỉ edge; reverse proxy có thể giải quyết hoặc chọn upstream theo DNS nội bộ/service discovery.

Không nên kết luận “proxy luôn làm DNS” hoặc “browser luôn làm DNS cho mọi đích” nếu chưa xác định kiến trúc. Tương tự, việc DNS trỏ đến một CDN không có nghĩa client được phép tin mọi giá trị `X-Forwarded-For`.

### 3.2. Kết nối TCP/QUIC, TLS và HTTP là các lớp khác nhau

~~~text
URL của tài nguyên
    ↓
Chọn đường đi: direct / forward proxy / tunnel / edge
    ↓
Transport: TCP hoặc QUIC tùy phiên bản và đường kết nối
    ↓
TLS nếu HTTPS (điểm kết thúc TLS theo kiến trúc)
    ↓
HTTP/1.1, HTTP/2 hoặc HTTP/3
    ↓
Method + target + fields + content
    ↓
Ứng dụng / cache / gateway
~~~

Một gateway có thể nhận HTTP/2 qua TLS từ client, rồi gọi upstream HTTP/1.1 qua kết nối riêng. Việc chuyển đổi phiên bản **không đổi ngữ nghĩa cơ bản của `GET`, `200` hoặc `Content-Type`**, nhưng thay cách đóng khung, quản lý kết nối và trình bày field block.

## 4. Forward proxy với HTTP/1.1: absolute-form và Host

Khi client dùng một **HTTP/1.1 forward proxy** để truy cập tài nguyên HTTP, nó thường gửi **absolute-form request target**:

~~~http
GET http://news.example/articles/7?lang=vi HTTP/1.1
Host: news.example
Accept: text/html

~~~

Điểm khác request trực tiếp:

~~~http
GET /articles/7?lang=vi HTTP/1.1
Host: news.example
Accept: text/html

~~~

Ở request qua forward proxy, dòng request chứa **absolute URI** để proxy xác định tài nguyên đích. Ở request trực tiếp đến origin, phổ biến là **origin-form** gồm path và query.

### 4.1. Forward proxy phải xác định target đúng

Giả sử client gửi thông điệp cố tình mâu thuẫn:

~~~http
GET http://api.example:8080/v1/items HTTP/1.1
Host: wrong.example

~~~

Với absolute-form request-target, proxy phải dùng authority của **URI tuyệt đối** để xác định target và tạo lại `Host` phù hợp khi forward, thay vì tin `Host` mâu thuẫn. Nếu proxy chuyển tiếp sang origin bằng origin-form, kết quả có thể là:

~~~http
GET /v1/items HTTP/1.1
Host: api.example:8080

~~~

**Đây là xử lý target/authority, không phải bằng chứng `Host` là hop-by-hop field.** Một forward proxy không được áp dụng một thuật toán nối chuỗi hoặc bỏ mọi `Host` rồi để origin tự đoán tenant.

### 4.2. Các dạng request-target cần phân biệt

| Dạng | Ví dụ HTTP/1.1 | Khi nào dùng |
|---|---|---|
| **origin-form** | `GET /items?q=1 HTTP/1.1` | Request thông thường tới origin |
| **absolute-form** | `GET http://api.example/items HTTP/1.1` | Client gửi request HTTP thông thường tới forward proxy |
| **authority-form** | `CONNECT api.example:443 HTTP/1.1` | Thiết lập tunnel qua proxy |
| **asterisk-form** | `OPTIONS * HTTP/1.1` | OPTIONS áp dụng cho server nói chung, theo quy tắc giao thức |

Không lấy `https://...` từ URL rồi gắn vào request-target theo cùng một cách cho **mọi** loại kết nối; HTTPS qua forward proxy thường đi qua `CONNECT`, sau đó HTTP chạy **bên trong tunnel TLS**.

### 4.3. Phương thức HTTP không tự thay đổi khi forward

Nếu client gọi `POST /payments`, việc đi qua forward proxy **không** biến method thành `GET`. Proxy có thể từ chối theo chính sách, nhưng không được tự ý tạo hành vi nghiệp vụ mới bằng việc đổi method. Điều tương tự áp dụng cho request body, status và các trường có ngữ nghĩa end-to-end.

## 5. HTTPS qua forward proxy: CONNECT không phải GET

Để truy cập một HTTPS origin qua **HTTP forward proxy**, client thường yêu cầu tạo tunnel:

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

Nếu được cho phép, proxy có thể trả:

~~~http
HTTP/1.1 200 Connection Established

~~~

Đoạn trên chỉ minh họa phần handshake. Sau header của response CONNECT thành công, kết nối chuyển sang **tunnel truyền byte**, không phải proxy tiếp tục parse mọi byte như HTTP/1.1 response content. Client có thể thiết lập TLS tới `api.example` qua tunnel và gửi HTTP yêu cầu tài nguyên bên trong.

~~~text
Client                           Forward proxy                      HTTPS origin
  |--- CONNECT api.example:443 ------>|                                   |
  |<-- 200 Connection Established ----|                                   |
  |================================= TUNNEL ==============================|
  |--- TLS handshake qua tunnel ---------------------------------------->|
  |--- GET /v1/items qua TLS ------------------------------------------->|
  |<-- HTTP response qua TLS -------------------------------------------|
~~~

### 5.1. Proxy biết và không biết gì?

Trong một **CONNECT tunnel thông thường**, proxy có thể biết **địa chỉ/port đích được yêu cầu**, địa chỉ kết nối và số byte/thời lượng; nhưng nếu TLS được thiết lập giữa client và origin/edge, proxy **không thể tự đọc nội dung HTTP được TLS mã hóa**.

Một tổ chức đôi khi triển khai **TLS interception** được cấp phép: proxy có thể kết thúc TLS từ client rồi mở TLS khác tới origin. Khi đó nó thực sự có thể quan sát/kiểm tra HTTP nội dung, nhưng đây là **kiến trúc tin cậy khác** và cần chính sách, chứng thư, quyền riêng tư và sự đồng ý/pháp lý phù hợp. Đừng suy “cứ dùng forward proxy thì proxy nhìn thấy toàn bộ HTTPS body”.

### 5.2. `CONNECT` không phải redirect hoặc response tài nguyên

- `CONNECT` hướng tới một **authority**, không phải path `/orders`.
- `200` trả cho CONNECT là **thành công của việc thiết lập tunnel**, không phải `200 OK` của request GET bên trong TLS.
- Nếu proxy từ chối hoặc không tạo tunnel, client chưa nhận response của ứng dụng origin.
- Với HTTP/2/3, CONNECT được biểu diễn bằng cơ chế **pseudo-header và stream riêng**; không thể sao chép nguyên request line HTTP/1.1 vào field block mới.

### 5.3. Proxy Authentication: 407 khác 401

Forward proxy có thể yêu cầu xác thực:

~~~http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

~~~

Client có thể cung cấp credentials theo scheme bằng `Proxy-Authorization`. Đây **không phải** `Authorization` dành cho website đích.

| Thành phần | Giao tiếp với ai? | Field thường gặp |
|---|---|---|
| Proxy authentication | Client ↔ forward proxy | `407`, `Proxy-Authenticate`, `Proxy-Authorization` |
| Origin authentication | Client ↔ resource cần xác thực | `401`, `WWW-Authenticate`, `Authorization` |

Tuyệt đối không trộn proxy credentials với Bearer token hoặc cookie của origin; các giá trị có phạm vi tin cậy và đích sử dụng khác nhau.

## 6. Reverse proxy: URI công khai, upstream nội bộ và TLS termination

Trong kiến trúc:

~~~mermaid
flowchart LR
    C["Client<br/>https://shop.example"] --> E["Reverse proxy / TLS edge"]
    E -->|"Route /api/*"| A["orders-service:8080"]
    E -->|"Route /assets/*"| B["static-service:8080"]
~~~

Client chỉ truy cập `https://shop.example`. Reverse proxy có thể:

1. Nhận kết nối HTTPS và kiểm tra chứng thư/TLS.
2. Đọc request `Host`/`:authority`, path, method và các fields liên quan.
3. Áp dụng WAF, rate limit, authentication hoặc cache.
4. Chọn upstream `orders-service` hoặc `static-service`.
5. Tạo/forward request qua **kết nối mới** tới upstream.
6. Nhận response upstream, có thể xử lý `Location`, cookie, nén hoặc cache.
7. Gửi response phù hợp về client.

### 6.1. TLS termination ở edge

~~~text
Client --HTTPS/TLS--> Reverse proxy --HTTP hoặc HTTPS--> Backend
~~~

Khi reverse proxy **kết thúc TLS**, TLS session của client dừng ở edge. Kết nối tới backend là **một kết nối riêng**, có thể là HTTP cleartext trong mạng tin cậy hoặc HTTPS/mTLS nếu chính sách yêu cầu.

**HTTPS ở phía client không tự chứng minh upstream đã mã hóa.** Với dữ liệu nhạy cảm, cần bảo vệ cả chặng reverse proxy ↔ backend và kiểm soát credentials/log, không xem mạng nội bộ là mặc nhiên an toàn.

### 6.2. SNI, Host và :authority khác nhau

| Thông tin | Tầng sử dụng | Ý nghĩa |
|---|---|---|
| TLS SNI (khi có) | TLS handshake | Tín hiệu hostname mà client muốn dùng để lựa chọn chứng thư/TLS context |
| HTTP/1.1 `Host` | HTTP request | Authority của tài nguyên đích theo quy tắc HTTP/1.1 |
| HTTP/2/3 `:authority` | HTTP field block | Authority của request trong định dạng giao thức mới |
| Upstream host/port | Định tuyến nội bộ của proxy | Địa chỉ thực tế proxy chọn để kết nối backend |

Các giá trị trên **có liên hệ nhưng không bắt buộc giống nhau về mặt byte**. Reverse proxy phải kiểm tra hostname/authority hợp lệ, chính sách virtual host và sự nhất quán cần thiết của TLS/origin. Không lấy một `Host` tùy ý từ Internet để chọn tenant hoặc xây liên kết reset password.

### 6.3. Rewrite đường dẫn cần hợp đồng rõ

Client gọi:

~~~http
GET /api/orders/7 HTTP/1.1
Host: shop.example
Accept: application/json

~~~

Reverse proxy có thể định tuyến nội bộ thành:

~~~http
GET /orders/7 HTTP/1.1
Host: orders.internal
Accept: application/json

~~~

Đây là **ví dụ một quy tắc routing cụ thể**: proxy đã bỏ tiền tố `/api` và tạo lại `Host` cho upstream. Không phải mọi reverse proxy đều làm thế. Nếu backend tạo redirect `Location: http://orders.internal/login` hoặc cookie `Domain=orders.internal`, client bên ngoài có thể nhận giá trị **không hợp lệ hoặc lộ thông tin nội bộ**. Phải thiết kế public URL, xử lý response metadata và tin cậy proxy nhất quán.

## 7. Header xuyên qua proxy: giữ ngữ nghĩa, xử lý phạm vi

Một intermediary không chỉ sao chép byte từ socket A sang socket B. Nó phải phân biệt:

- **Message semantics và representation metadata**: method, status, `Accept`, `Content-Type`, `Content-Encoding`, `ETag`, `Cache-Control`, v.v.
- **Connection-specific fields**: `Connection`, `Keep-Alive`, `Upgrade`, `Transfer-Encoding` kiểu HTTP/1.1 và các field do `Connection` nêu.
- **Authority/routing fields**: `Host`, `:authority`, request target, `Forwarded` tùy vai trò.
- **Sensitive/auth fields**: `Authorization`, `Cookie`, `Proxy-Authorization`; đòi hỏi policy rõ về đối tượng được nhận.

### 7.1. `Connection` và hop-by-hop fields trong HTTP/1.1

Client → proxy:

~~~http
GET /reports HTTP/1.1
Host: api.example
Connection: X-Hop-Debug, keep-alive
X-Hop-Debug: edge-only
Accept: application/json

~~~

Một request mà proxy có thể gửi tiếp:

~~~http
GET /reports HTTP/1.1
Host: api.example
Accept: application/json

~~~

Proxy phải parse `Connection`, loại **mọi field được nêu bằng tên** (ở đây `X-Hop-Debug`) và loại `Connection` nhận được trước khi forward. Các connection-specific fields đã biết cũng cần được xử lý cho từng hop. Không copy tùy chọn connection A sang connection B.

**Tên field không phân biệt chữ hoa–thường**: `Connection: x-hop-debug` vẫn nêu đúng `X-Hop-Debug`. Tuy vậy, không được hạ lowercase toàn bộ giá trị của `Authorization` hoặc `ETag`.

### 7.2. `Transfer-Encoding` và Content-Length phải được xử lý theo framing

Một response HTTP/1.1 dùng chunked:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

~~~

Đây là biểu diễn dễ đọc; trên wire cần CRLF đúng ngữ pháp. Khi chuyển sang HTTP/2, proxy không được chỉ xóa `Transfer-Encoding` rồi gửi nguyên các dòng `5`, `0` như content. Nó phải **dechunk**, sau đó gửi đúng năm byte `hello` trong DATA frames H2.

Nếu message HTTP/1.1 chứa đồng thời `Transfer-Encoding` và `Content-Length`, đó là dấu hiệu nguy hiểm có thể tạo **request smuggling** khi proxy và origin xác định ranh giới khác nhau. Gateway nên từ chối trường hợp không hợp lệ/mơ hồ hoặc xử lý theo quy tắc RFC nghiêm ngặt; không tự chọn tùy hứng một độ dài.

### 7.3. `Content-Encoding` khác `Transfer-Encoding`

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
~~~

`gzip` là **content coding của representation**; `chunked` là **transfer coding/framing của HTTP/1.1**. Proxy có thể dechunk nhưng vẫn giữ byte gzip, khi đó `Content-Encoding: gzip` phải giữ ý nghĩa. Nếu proxy giải nén content, nó còn cần sửa metadata, độ dài và validator nếu cần.

### 7.4. HTTP/2 và HTTP/3 không chấp nhận Connection kiểu H1

Trong HTTP/2/3:

- Tên field truyền bằng **lowercase** và có pseudo-header như `:method`, `:scheme`, `:authority`, `:path`.
- `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding` và các trường connection-specific kiểu HTTP/1.1 bị **cấm** trong field block.
- `TE` có ngoại lệ giới hạn: request chỉ được dùng giá trị `trailers`.
- Body được vận chuyển bằng frames/streams, không qua `Transfer-Encoding: chunked`.

Gateway phải tái tạo message hợp lệ cho giao thức đích. Đây là lý do “proxy chỉ chuyển toàn bộ header” là mô hình không đủ.

## 8. `Via`, `Forwarded` và `X-Forwarded-*`: biết mình đang tin ai

### 8.1. Via: dấu vết của các HTTP intermediaries

Proxy có thể thêm hoặc cập nhật:

~~~http
Via: 1.1 edge-proxy
~~~

`Via` là field có ngữ nghĩa riêng để cung cấp thông tin về các intermediary trong chuỗi HTTP, hỗ trợ chẩn đoán và phát hiện vòng lặp. Nó **không phải `Connection`** và không tự bị loại ở hop kế tiếp vì chứa thông tin proxy.

Trong thực tế, cách hiển thị có thể bị ảnh hưởng bởi cấu hình, thay đổi topology và chính sách bảo mật. **Không dùng `Via` như bằng chứng xác thực duy nhất** về danh tính thành phần trung gian.

### 8.2. Forwarded: thông tin client và request gốc do proxy khai báo

Một reverse proxy tin cậy có thể tạo:

~~~http
Forwarded: for=192.0.2.10;proto=https;host=shop.example
~~~

Hoặc hệ thống dùng các convention phổ biến:

~~~http
X-Forwarded-For: 192.0.2.10
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example
~~~

Các giá trị trên **chỉ có ý nghĩa theo chuỗi proxy và hợp đồng tin cậy**. Một client trên Internet có thể tự gửi:

~~~http
X-Forwarded-For: 127.0.0.1
~~~

Nó không chứng minh request thật bắt nguồn từ loopback. Nếu backend lấy giá trị ấy để “bỏ qua authentication vì localhost” thì có nguy cơ nghiêm trọng.

### 8.3. Mô hình trust boundary

~~~mermaid
flowchart LR
    U["Untrusted client"] --> E["Trusted edge<br/>xóa/sửa forwarded fields"]
    E --> G["Trusted gateway"]
    G --> A["Backend<br/>chỉ tin proxy được cấu hình"]
~~~

Một thiết kế tốt:

1. **Edge phân biệt nguồn request**: client bên ngoài không được tự chỉ định metadata danh tính mà downstream tin.
2. **Edge xóa hoặc chuẩn hóa** forwarded fields không tin cậy trước khi thêm thông tin quan sát thực.
3. **Backend chỉ tin metadata** từ địa chỉ/kết nối proxy được phép; có kiểm soát mạng hoặc mTLS phù hợp.
4. **Chuỗi nhiều proxy** có thứ tự và quy tắc xử lý rõ; không chọn tùy tiện phần tử đầu/cuối của `X-Forwarded-For`.
5. **Host/proto** được xác thực với public origin, tránh open redirect và poisoned links.

### 8.4. Các địa chỉ trong ví dụ là minh họa

`192.0.2.10` là địa chỉ ví dụ dành cho tài liệu, **không phải địa chỉ người dùng thật**. Tương tự, `api.example` và `orders.internal` trong các ví dụ mô tả một kiến trúc giả định, không phải các endpoint cần truy cập.

## 9. Xác thực và cookie khi có proxy

### 9.1. Authorization dành cho origin, Proxy-Authorization dành cho proxy

Một request API:

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

Một forward proxy cần xác thực bằng cơ chế riêng có thể dùng `Proxy-Authorization`. Hai credential **không thể hoán đổi**:

- `Authorization` phục vụ HTTP authentication của tài nguyên đích.
- `Proxy-Authorization` phục vụ xác thực với proxy nhận hop đó.
- Forward proxy không được vô tình tiết lộ proxy credentials cho origin.
- Reverse proxy có thể xác thực token tại edge **nếu được ủy quyền**, nhưng phải bảo đảm backend không tin một header principal do client tự chèn.

### 9.2. Cookie được chọn theo URL tài nguyên và cookie policy

~~~http
GET /account HTTP/1.1
Host: shop.example
Cookie: sid=REDACTED

~~~

Browser chọn cookie theo domain/path/scheme/SameSite và chính sách hiện hành. Nó **không mặc định gửi cookie của `shop.example` cho host nội bộ `orders.internal`** như một hoạt động cookie jar mới; reverse proxy có trách nhiệm giữ hoặc xử lý ngữ nghĩa request được forward theo hợp đồng.

Nếu upstream trả:

~~~http
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Reverse proxy cần kiểm tra header được forward về browser có còn phù hợp với **host/path/scheme công khai**. Tránh làm lộ internal domain, và không gộp nhiều `Set-Cookie` thành một dòng phân cách bằng dấu phẩy.

### 9.3. TLS termination và scheme chính xác

Backend có thể nhận HTTP cleartext từ reverse proxy nhưng URL public lại là HTTPS. Nếu backend không biết request gốc đi qua TLS ở edge, nó có thể:

- Tạo redirect `Location: http://shop.example/login` gây hạ cấp hoặc vòng lặp.
- Đặt sai cờ `Secure` trong cookie.
- Tạo absolute URL không đúng scheme.

Giải pháp là cấu hình public base URL/HTTPS policy và **tin `Forwarded: proto=https` hoặc `X-Forwarded-Proto` chỉ từ reverse proxy được phép**. Không cho client bên ngoài tự đưa giá trị ấy để đánh lừa ứng dụng.

## 10. CDN, cache, WAF và load balancer có phải reverse proxy không?

Chúng có thể hoạt động **như reverse proxy**, nhưng các thuật ngữ mô tả **chức năng khác nhau**.

| Thành phần | Nhiệm vụ đặc trưng | Có thể làm HTTP intermediary? |
|---|---|---|
| Reverse proxy | Đứng trước backend, forward/routing response | Có |
| Load balancer lớp HTTP (L7) | Phân phối request theo backend, host/path/health | Có; thường là reverse proxy |
| Load balancer lớp transport (L4) | Phân phối TCP/QUIC flows mà không nhất thiết parse HTTP | Không nhất thiết là HTTP intermediary |
| CDN | Phục vụ nội dung gần người dùng, cache, edge processing | Có, thường thực hiện vai trò reverse proxy/cache |
| WAF | Phát hiện/chặn request theo chính sách bảo mật | Có thể tích hợp tại reverse proxy hoặc service khác |
| API gateway | Routing, authentication, quota, biến đổi contract | Thường là HTTP intermediary phía origin |
| Service mesh sidecar | Gọi/chuyển tiếp dịch vụ nội bộ, policy và telemetry | Có thể là HTTP proxy với cả chiều outbound/inbound |

Một hệ thống có thể kết hợp nhiều chức năng trong **cùng một sản phẩm hoặc cùng tiến trình**. Không nên đồng nhất “CDN” với “cache chắc chắn bật”, hoặc “load balancer” với “nó luôn nhìn được HTTP headers”.

### 10.1. Cache hit và cache miss

~~~mermaid
flowchart TD
    A["Client GET /manual"] --> B{"CDN có response hợp lệ?"}
    B -->|"Cache hit"| C["Dùng bản cache phù hợp"]
    B -->|"Miss / cần revalidate"| D["Forward tới origin"]
    D --> E["Origin response"]
    E --> F["CDN áp dụng cache policy"]
    F --> G["Trả cho client"]
    C --> G
~~~

Cache phải xem `Cache-Control`, `Vary`, `ETag`, `Age`, `Authorization` và các quy tắc tương ứng. Không phải cứ có proxy thì response đều được cache, và không phải cứ có `200` thì có thể dùng chung cho mọi người.

### 10.2. Content negotiation ở edge

Client:

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept-Encoding: gzip
Accept-Language: vi

~~~

Response có thể là:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Encoding: gzip
Content-Language: vi
Vary: Accept-Encoding, Accept-Language
Cache-Control: public, max-age=120
~~~

`Vary` giúp cache biết response có phụ thuộc vào request field nào. Nếu CDN bỏ qua `Accept-Encoding`, nó có thể trả bản gzip cho client không chấp nhận gzip; nếu bỏ `Accept-Language`, có thể trả nhầm bản tiếng Việt/tiếng Anh.

### 10.3. Authorization và response cá nhân

Shared cache có quy tắc đặc biệt với response của request chứa `Authorization`. Với dữ liệu tài khoản, ứng dụng thường đặt:

~~~http
Cache-Control: private, no-store
~~~

Đừng thiết kế cache response `GET /account` dựa trên một custom header `X-User-ID` do client tự khai báo. `Vary: Cookie` cũng không thay thế authentication hoặc cache policy an toàn. Tránh để CDN phân phối dữ liệu người này cho người khác.

### 10.4. WAF chặn request trước khi nó tới origin

Nếu edge WAF trả `403 Forbidden` hoặc một response được thiết kế riêng, origin **có thể hoàn toàn không thấy request**. Khi debug:

- Kiểm tra request ID/trace tại edge.
- Xác định policy/rule nào từ chối.
- Không suy một bản ghi “origin không có log” là lỗi mất gói.
- Tránh trả nguyên rule nội bộ hoặc chi tiết nhạy cảm cho client không tin cậy.

## 11. Forwarding khác redirect, retry và subrequest

### 11.1. Forwarding: proxy gửi đi thay client trên một hop mới

~~~text
Client GET /a → Reverse proxy → Origin GET /a
                          ← 200 ←
Client           ← 200 ←
~~~

Proxy có thể giữ method và target logic nhưng tạo message/framing cho hop riêng. Client vẫn nhận response của cùng tương tác HTTP.

### 11.2. Redirect: server trả 3xx, client tạo request khác

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example/a
Content-Length: 0

~~~

Nếu client follow, nó tạo **request mới** đến URI trong `Location` theo ngữ nghĩa redirect. Với `307`, method được giữ khi tự follow; điều đó không cho phép rò `Authorization`, cookies hoặc POST body sang origin không tin cậy.

| Khía cạnh | Proxy forwarding | HTTP redirect |
|---|---|---|
| Ai tiếp tục gửi request? | Intermediary | Client/user agent (nếu follow) |
| Client có nhận status 3xx không? | Không bắt buộc | Có, trước request mới |
| URL hiển thị ở client | Có thể giữ nguyên | Có thể thay theo Location |
| Credentials | Theo chính sách forwarding và trust boundary | Phải đánh giá lại theo URI/origin mới |
| Cache | Proxy có thể trả từ cache | Redirect response cũng có thể được cache theo quy tắc |

### 11.3. Retry không giống proxy forwarding

Giả sử reverse proxy timeout khi gửi `POST /payments` tới backend. Nếu proxy tự POST lại, nó có thể tạo **giao dịch trùng** nếu backend đã xử lý lần đầu nhưng response bị mất.

Việc thử lại phải dựa vào method/idempotency, trạng thái xử lý, deadline, backoff, khả năng replay body và idempotency key khi API hỗ trợ. **Không được tự động retry mọi POST** chỉ vì nhận `502`/`504` hoặc lỗi mạng.

### 11.4. 202 không phải redirect mặc định

Một API gateway có thể trả `202 Accepted` và một URI kiểm tra công việc:

~~~http
HTTP/1.1 202 Accepted
Location: /jobs/42
Content-Length: 0

~~~

Đó có thể là **hợp đồng ứng dụng về tác vụ bất đồng bộ**; `202` không tự buộc client follow `Location` như `303`. Khi backend bất đồng bộ, client phải biết khi nào và bằng method nào gọi endpoint trạng thái.

## 12. Mã lỗi theo từng chặng: 400, 401, 407, 502, 503, 504

Khi request đi qua proxy, một status giống nhau có thể do các nguyên nhân khác nhau. Bảng sau giúp đặt câu hỏi đúng:

| Status/tình huống | Ý nghĩa cơ bản | Cần kiểm tra |
|---|---|---|
| `400 Bad Request` | Request sai cú pháp hoặc không thể/không muốn xử lý | Edge hay origin từ chối? Header, target, framing hợp lệ không? |
| `401 Unauthorized` | Cần credentials hợp lệ cho origin/resource | `WWW-Authenticate`, token/cookie, authentication service |
| `403 Forbidden` | Server hiểu nhưng từ chối | WAF, authorization, policy chặn, account/tenant |
| `407 Proxy Authentication Required` | Forward proxy yêu cầu xác thực | `Proxy-Authenticate`, proxy credentials, proxy config |
| `408 Request Timeout` | Server không nhận request hoàn chỉnh kịp thời | Client gửi chậm, framing, connection, deadline |
| `421 Misdirected Request` | Request không được server xử lý tại kết nối này theo quy tắc | Authority/origin, TLS, connection reuse, routing |
| `429 Too Many Requests` | Bị giới hạn tần suất | Rate limiter ở edge hay origin? `Retry-After`, quota |
| `502 Bad Gateway` | Gateway/proxy gặp upstream response không hợp lệ khi hoàn thành request | DNS upstream, TLS, protocol mismatch, malformed response |
| `503 Service Unavailable` | Server tạm không thể phục vụ | Overload, maintenance, backend pool không sẵn sàng |
| `504 Gateway Timeout` | Gateway/proxy không nhận được phản hồi upstream kịp thời | Timeout ở hop nào, upstream latency, networking |

`502` không phải đồng nghĩa với “backend Java đã ném exception” trong mọi trường hợp; reverse proxy có thể trả `502` trước khi backend xử lý request do lỗi kết nối hoặc phản hồi upstream sai. `504` nói về việc gateway không nhận upstream response đúng hạn, chứ không chứng minh origin chắc chắn chưa thực hiện thao tác.

### 12.1. Một trace chẩn đoán có nhiều hop

Giả sử:

~~~text
Client → CDN → gateway → orders-service
   |       |         |
   |       |         └─ upstream timeout
   |       └─ gateway trả 504
   └─ client thấy 504
~~~

Phân tích đúng:

1. Client nhận response HTTP `504`, không nhất thiết bị lỗi TCP/TLS.
2. CDN có thể chỉ forward response `504` do gateway tạo.
3. Gateway phải có log/trace về upstream target, deadline, connect timeout, read timeout.
4. orders-service có thể chưa nhận request, đang xử lý dở hoặc đã hoàn thành nhưng response về muộn.
5. Nếu request là POST không idempotent, **không tự kết luận retry an toàn**.

### 12.2. Khi nào 503 thay cho 504?

`503` thường phù hợp khi dịch vụ **không sẵn sàng** (ví dụ quá tải hoặc không có backend khả dụng). `504` thường phù hợp khi gateway đã chờ upstream nhưng **không nhận phản hồi đúng thời hạn**. Việc một sản phẩm cụ thể chọn status nào phụ thuộc cấu hình và nguyên nhân thực, nên phải đọc log tại tầng trả status.

## 13. Bảo mật ở các ranh giới proxy

### 13.1. Open forward proxy và egress control

Nếu forward proxy cho bất kỳ người nào dùng để truy cập mọi địa chỉ mà không có chính sách, nó có thể thành **open proxy** bị lạm dụng để che nguồn truy cập, quét mạng hoặc thực hiện hành động trái phép.

Biện pháp:

- Giới hạn người dùng/mạng được dùng proxy, áp dụng authentication khi cần.
- Dùng allowlist hoặc egress policy về scheme, port, host và địa chỉ đích.
- Chặn truy cập đến loopback, private/link-local và endpoint quản trị nếu không được phép.
- Hạn chế tốc độ, tổng kết nối, số byte và thời gian.
- Ghi log đã che credentials, có chính sách lưu giữ và quyền riêng tư rõ.

### 13.2. SSRF qua proxy hoặc redirect

Một backend nhận URL người dùng nhập rồi nhờ forward proxy fetch URL đó có thể bị lợi dụng để truy cập hệ thống nội bộ. Ngay cả khi URL đầu là host được phép, một response `302 Location: http://127.0.0.1/...` có thể đưa kết nối sang đích cấm.

Phòng vệ cần kiểm tra **mỗi redirect hop**, giới hạn scheme, port, địa chỉ IP sau DNS resolution và đích kết nối thực, tránh DNS rebinding. Không chỉ kiểm tra URL đầu và tin các URL tiếp theo.

### 13.3. Host header injection và forwarded header spoofing

Một request có:

~~~http
GET /password-reset HTTP/1.1
Host: attacker.example
X-Forwarded-Host: attacker.example

~~~

Nếu reverse proxy/ứng dụng lấy các giá trị không tin cậy này để tạo `Location` hoặc link đặt lại mật khẩu, attacker có thể thao túng đường dẫn. Hãy kiểm tra `Host`/`:authority` với host công khai hợp lệ, cấu hình public base URI và chỉ tin forwarded metadata do proxy tin cậy cung cấp.

### 13.4. HTTP request smuggling và proxy parsing

Một HTTP/1.1 request có:

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100
~~~

đã có **framing mâu thuẫn**. Nếu proxy và origin xử lý khác nhau, phần byte dư có thể bị hiểu như request khác. Tăng độ vững:

1. Parser đúng RFC, từ chối message mơ hồ, trùng/mâu thuẫn `Content-Length`.
2. Dechunk/reframe đúng khi chuyển giữa H1 và H2/H3.
3. Không chuyển tiếp các field connection-specific bị cấm.
4. Kiểm thử cặp edge proxy–origin thực tế, nhất là khi có protocol downgrade.
5. Không tự ghép chuỗi raw HTTP từ header/body người dùng cung cấp.

### 13.5. Credential leaks và log

Không ghi nguyên `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie` hoặc JWT vào access log/tracing. `Via`, `Forwarded` và request ID giúp debug nhưng không nên chứa thông tin định danh cá nhân quá mức cần thiết. Một proxy có nhiều quyền quan sát hơn client nên cần **least privilege**, chính sách lưu giữ và cơ chế audit.

### 13.6. Các tầng xác thực không được mâu thuẫn

Giả sử gateway đã xác thực Bearer token rồi thêm:

~~~http
X-Authenticated-User: user-42
~~~

Đây là **một ví dụ metadata nội bộ**, không phải trường HTTP chuẩn có giá trị chứng minh danh tính. Backend chỉ được tin nó khi request đến từ gateway được xác thực và edge đã xóa giá trị client tự gắn. Không cấp quyền chỉ vì header name trông có vẻ đáng tin.

## 14. Java 11+: cấu hình forward proxy nhưng giữ nguyên URI tài nguyên

Ví dụ Java sau chỉ **tạo client và request trong bộ nhớ**, không gửi kết nối Internet. Nó cho thấy HTTP client có một URL đích và một **ProxySelector** độc lập.

~~~java
import java.net.InetSocketAddress;
import java.net.Proxy;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.util.List;
import java.util.Map;

public class ForwardProxyPathDemo {
    public static void main(String[] args) {
        // Địa chỉ proxy và origin đều là ví dụ, không gọi mạng.
        ProxySelector proxySelector = ProxySelector.of(
            InetSocketAddress.createUnresolved("proxy.corp.example", 3128));

        HttpClient client = HttpClient.newBuilder()
            .proxy(proxySelector)
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        URI resource = URI.create(
            "https://api.example/v1/orders/7?view=detail");
        HttpRequest request = HttpRequest.newBuilder(resource)
            .header("Accept", "application/json")
            .GET()
            .build();

        // URI ứng dụng vẫn là tài nguyên đích, không phải địa chỉ proxy.
        System.out.println("Resource URI: " + request.uri());
        System.out.println("Method: " + request.method());
        System.out.println("Accept: "
            + request.headers().firstValue("accept").orElse(""));

        // Chỉ tra cứu cấu hình proxy cho URI; KHÔNG tạo socket.
        List<Proxy> selected = client.proxy()
            .orElseThrow()
            .select(resource);
        for (Proxy proxy : selected) {
            System.out.println("Proxy type: " + proxy.type());
            System.out.println("Proxy address: " + proxy.address());
        }

        // Header giả lập của một response qua intermediary.
        HttpHeaders syntheticResponse = HttpHeaders.of(
            Map.of(
                "Via", List.of("1.1 edge-proxy"),
                "Content-Type", List.of("application/json"),
                "Cache-Control", List.of("private, no-store")
            ),
            (name, value) -> true
        );
        System.out.println("Via: "
            + syntheticResponse.firstValue("via").orElse("(missing)"));
    }
}
~~~

Các điểm rút ra:

1. `resource` vẫn là `https://api.example/...`. `ProxySelector` là **cấu hình đường kết nối**, không thay đổi URL tài nguyên trong code ứng dụng.
2. `InetSocketAddress.createUnresolved(...)` tránh phân giải DNS khi tạo địa chỉ minh họa. `client.proxy().orElseThrow().select(resource)` chỉ minh họa lựa chọn proxy từ cấu hình; không chứng minh một kết nối đã thiết lập hay proxy reachable.
3. Với HTTPS qua một HTTP forward proxy, implementation thường phải tạo **CONNECT tunnel**; ví dụ không thể hiện byte request thật hoặc handshake TLS.
4. `HttpHeaders.of` chỉ tạo header collection giả lập, không chứng minh một origin hoặc proxy thật đã tạo chúng.
5. Không tự thêm `Proxy-Authorization`, `Connection` hoặc `Host` thủ công mà không đọc quy tắc API và chính sách library. Java `HttpClient` quản lý nhiều chi tiết protocol, framing và authentication theo cấu hình.
6. `followRedirects(NEVER)` hữu ích khi cần tự kiểm tra `Location` và tránh vô tình chuyển credentials tới đích khác; ví dụ **không follow redirect**.

### 14.1. Reverse proxy không được tạo chỉ bằng ProxySelector

`ProxySelector` giải quyết **phía HTTP client sử dụng forward proxy**. Nó không biến Java application thành reverse proxy.

Một reverse proxy cần có **listener nhận request**, bộ định tuyến upstream, HTTP parser/serializer hoặc HTTP server/client framework tương ứng, timeout, cơ chế xử lý hop-by-hop headers, kiểm soát TLS, cache/auth/security và logic chuyển response. Không nên dùng ví dụ trên như implementation reverse proxy hoàn chỉnh.

### 14.2. Java client không phải trình duyệt

Một HTTP client Java có thể không quản lý cookie giống browser trừ khi được cấu hình `CookieHandler`. Nó cũng không thực thi CORS như browser. Vì thế, nếu debug “browser lỗi còn Java gọi được”, hãy xét **CORS, cookie policy, credentials mode, TLS store và proxy settings** trước khi kết luận API hỏng.

## 15. Quy trình debug theo từng chặng

Một cách chẩn đoán hiệu quả là vẽ request path trước, rồi quan sát **hai phía của từng trung gian**.

### 15.1. Ghi nhận sơ đồ tối thiểu

~~~text
Client/browser
  └─ outbound proxy?  -->  proxy.example:3128
                          └─ CONNECT tunnel?
  └─ public origin    -->  api.example:443
                          └─ CDN / reverse proxy / WAF?
                             └─ gateway
                                └─ upstream service
~~~

Đừng đoán địa chỉ thật hoặc port upstream nếu chưa có cấu hình/log. Trong hệ thống có nhiều proxy, các thành phần không nhất thiết hiện diện trên mọi request.

### 15.2. Checklist dữ liệu cần đối chiếu

1. **Client URL và method:** scheme, host, path, query, GET/POST/PUT?
2. **Proxy config:** client có dùng forward proxy không, dùng CONNECT cho HTTPS không, có `407` không?
3. **DNS/TLS:** tên public trỏ tới edge nào; SNI/chứng thư/ALPN có phù hợp không?
4. **HTTP version ở mỗi hop:** H1/H2/H3; có protocol conversion không?
5. **Authority/routing:** `Host`/`:authority`, request target, rewrite path và upstream được chọn?
6. **Hop-by-hop fields:** `Connection`/`Transfer-Encoding` đã được xử lý và tái tạo đúng chưa?
7. **Forwarded metadata:** `Forwarded`/`X-Forwarded-*` có đúng trusted proxy chain không?
8. **Credentials/cookies:** `Authorization`/`Proxy-Authorization`/`Cookie` có phạm vi phù hợp không?
9. **Cache/content negotiation:** `Vary`, `Cache-Control`, `Age`, `ETag` và `Content-Encoding` có khớp không?
10. **Response status và source:** 401, 407, 429, 502, 503, 504 do hop nào tạo?
11. **Timeout/retry:** tổng deadline, connect/read timeout, số lần thử, idempotency?
12. **Logs/tracing:** có request ID/correlation ID đã che secrets và thống nhất giữa các hop không?

### 15.3. Bảng triệu chứng nhanh

| Triệu chứng | Bước kiểm tra đầu tiên | Ghi chú |
|---|---|---|
| Client thấy `407` | Forward proxy credentials/config | Không nhầm với 401 của origin |
| Browser được nhưng CLI không được | Proxy config, TLS trust, cookie/CORS khác nhau | Đừng cho rằng hai client cùng đường mạng |
| CLI được nhưng browser bị CORS | CORS response, preflight và credentials mode | CORS do browser thực thi |
| `502` tại ingress | Upstream DNS/TLS/protocol/response | Origin có thể chưa nhận request |
| `504` sau POST | Upstream timeout và idempotency | Không tự retry POST |
| Redirect tới host nội bộ | `Location` và public base URL | Reverse proxy/backend tạo URI sai |
| Cookie không lưu hoặc không gửi | `Set-Cookie`, Secure/Domain/Path/SameSite | TLS termination và public scheme liên quan |
| Cache trả nội dung sai ngôn ngữ | `Vary: Accept-Language` | Xem cache key và variant |
| Cache trả gzip không đọc được | `Content-Encoding`, `Accept-Encoding`, proxy transform | Phân biệt content coding và transfer coding |
| HTTP/2 malformed header | `Connection`, `Keep-Alive`, `Transfer-Encoding` | Không copy H1 fields vào H2 |
| Backend nghĩ mọi request từ localhost | `X-Forwarded-For`/trusted proxies | Không dùng client-injected header để bỏ xác thực |
| Origin không thấy request | Cache hit, WAF block hoặc lỗi route trước origin | Kiểm tra log edge trước |

## 16. Bài tập tình huống có lời giải

### Bài A — Phân loại forward proxy và reverse proxy

**Tình huống 1:** Máy nhân viên cấu hình `proxy.corp.example:3128` để mọi kết nối đi Internet phải qua chính sách outbound.

**Tình huống 2:** Người dùng chỉ biết `https://api.example`; hệ thống nhận request ở edge và chọn một trong ba API backend.

**Lời giải:** Tình huống 1 là **forward proxy** đại diện phía client. Tình huống 2 là **reverse proxy** đại diện phía origin. Một tổ chức có thể dùng cả hai trong cùng hành trình.

### Bài B — Absolute-form request target

~~~http
GET http://news.example/articles/3 HTTP/1.1
Host: news.example

~~~

**Hỏi:** Tại sao request line có absolute URI?

**Lời giải:** Đây là dạng **absolute-form** phù hợp khi client HTTP/1.1 gửi request thông thường tới forward proxy. Proxy có thể xác định origin đích từ URI đó. Khi forward trực tiếp tới origin bằng HTTP/1.1, request target có thể chuyển thành `/articles/3`.

### Bài C — Host mâu thuẫn URI

~~~http
GET http://api.example:8080/items HTTP/1.1
Host: wrong.example

~~~

**Hỏi:** Forward proxy nên tin authority nào?

**Lời giải:** Với absolute-form request target, proxy phải dùng authority từ URI tuyệt đối và tạo lại `Host` khi forward theo quy tắc HTTP/1.1, không để `Host` mâu thuẫn điều khiển routing.

### Bài D — CONNECT và HTTPS

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

**Hỏi:** Forward proxy có chắc chắn đọc được JSON body của HTTPS request tiếp theo không?

**Lời giải:** Không. Với tunnel CONNECT thông thường và TLS giữa client–đích, proxy chỉ chuyển byte TLS; nó không tự giải mã HTTP nội dung. Nếu có TLS interception được ủy quyền thì đó là kiến trúc khác.

### Bài E — 200 của CONNECT có phải 200 API?

Forward proxy trả `HTTP/1.1 200 Connection Established`.

**Hỏi:** Có thể khẳng định endpoint `GET /orders/7` đã thành công không?

**Lời giải:** Không. `200` ở đây xác nhận **tunnel được thiết lập**, chưa phải status của HTTP GET chạy sau đó trong TLS.

### Bài F — 407 hay 401?

**Tình huống:** Client chưa có credentials để dùng proxy và nhận `407`; khi vượt proxy, API trả `401`.

**Lời giải:** `407` là **proxy authentication** và có thể dẫn tới `Proxy-Authorization`. `401` là **origin/resource authentication**, liên quan `WWW-Authenticate`/`Authorization`. Hai loại credentials có phạm vi khác nhau.

### Bài G — Reverse proxy rewrite path

Client gọi `GET https://shop.example/api/orders/7`; reverse proxy forward tới backend với path `/orders/7`.

**Hỏi:** Có phải browser sẽ tự chuyển URL thành `orders.internal`?

**Lời giải:** Không. Proxy có thể rewrite request ở hop upstream mà client vẫn thấy URL công khai. Chỉ khi client nhận redirect có `Location` và chọn follow mới tạo request mới tới URI được chỉ định.

### Bài H — X-Forwarded-For có đáng tin?

~~~http
X-Forwarded-For: 127.0.0.1
~~~

**Hỏi:** Backend có thể cấp quyền nội bộ dựa trên dòng này không?

**Lời giải:** Không. Client ngoài Internet có thể tự gửi header cùng tên. Chỉ tin thông tin do proxy được cấu hình tin cậy chuẩn hóa; authorization phải độc lập.

### Bài I — Cache hit có vi phạm forwarding?

CDN nhận GET và trả response cacheable hợp lệ mà không gọi origin.

**Hỏi:** Đây có phải lỗi vì “proxy phải forward mọi request”?

**Lời giải:** Không. Cache có thể đáp ứng request theo HTTP Caching nếu thỏa điều kiện freshness, `Vary`, authentication và các quy tắc tái sử dụng. **Cache hit** là hành vi bình thường của intermediary được phép.

### Bài J — Connection: close qua reverse proxy

Client gửi `Connection: close` trên kết nối HTTP/1.1 tới reverse proxy.

**Hỏi:** Proxy có bắt buộc đóng mọi upstream persistent connection sau response?

**Lời giải:** Không. `Connection: close` liên quan **hop client–proxy**. Proxy quản lý upstream connection độc lập và phải xử lý connection-specific fields cho từng hop.

### Bài K — Chuyển chunked sang HTTP/2

Gateway nhận body HTTP/1.1 chunked gồm chunk `5` chứa `hello`, rồi bỏ header `Transfer-Encoding` nhưng giữ nguyên chunk markers vào H2.

**Lời giải:** Sai. Gateway phải **dechunk** và đưa byte content thực `hello` vào H2 DATA frames; H2 không dùng `Transfer-Encoding: chunked`.

### Bài L — 502 và 504

**Tình huống 1:** Gateway nhận upstream HTTP response không hợp lệ.

**Tình huống 2:** Gateway không nhận upstream response đúng deadline.

**Lời giải:** `502 Bad Gateway` thường phù hợp tình huống 1; `504 Gateway Timeout` thường phù hợp tình huống 2. Cần xem tầng tạo status và log để xác nhận nguyên nhân cụ thể.

### Bài M — POST bị timeout

Reverse proxy đã gửi `POST /payments` tới backend; client thấy `504`.

**Hỏi:** Có an toàn nếu client POST lại ngay không?

**Lời giải:** Không mặc định. Backend có thể đã xử lý giao dịch nhưng response về muộn. Cần transaction/idempotency key và cơ chế tra cứu trạng thái, giới hạn retry/backoff theo hợp đồng.

### Bài N — Redirect khác proxy forwarding

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example/upload
Content-Length: 0

~~~

**Hỏi:** Đây có phải reverse proxy đã forward upload sang server khác và hoàn thành?

**Lời giải:** Không. Client đã **nhận redirect**; nếu follow, client tạo request mới. `307` bảo toàn method khi follow, nhưng không tự cho phép chuyển token/body sang đích không tin cậy.

### Bài O — HTTPS termination và cookie

Client dùng HTTPS tới edge, nhưng backend nhận HTTP từ edge và tạo `Set-Cookie` thiếu `Secure`.

**Hỏi:** Khắc phục ở đâu?

**Lời giải:** Kiểm tra hợp đồng public scheme, chính sách cookie của ứng dụng, cấu hình edge/proxy và `Forwarded`/`X-Forwarded-Proto` đáng tin. Không cho client ngoài tự khẳng định scheme; với session nhạy cảm, đặt Secure phù hợp và bảo vệ upstream.

### Bài P — Reverse proxy có phải luôn cache?

**Hỏi:** Một reverse proxy chỉ làm routing và TLS termination, không có cache store, có bắt buộc lưu response?

**Lời giải:** Không. **Reverse proxy** mô tả vai trò đứng trước backend; **caching** là chức năng tùy cấu hình. CDN/caching reverse proxy có thể làm cả hai, nhưng hai khái niệm không đồng nghĩa.

### Bài Q — Proxy HTTP và load balancer L4

**Hỏi:** Một TCP load balancer không đọc HTTP header có luôn phải thêm `Via` và lọc `Connection` không?

**Lời giải:** Không nếu nó chỉ chuyển transport flows và **không đóng vai HTTP intermediary**. Những nghĩa vụ HTTP forwarding áp dụng cho thành phần thực sự xử lý/chuyển message HTTP. Cần xác định tầng hoạt động trước khi yêu cầu xử lý header.

## 17. Checklist triển khai và nguồn tham khảo

### 17.1. Với client

1. Dùng **URL tài nguyên**, cấu hình proxy riêng; không thay host đích bằng host proxy trong URI ứng dụng.
2. Phân biệt HTTP qua forward proxy và **HTTPS tunnel CONNECT**.
3. Xác định `407` từ proxy hay `401` từ origin.
4. Không tùy tiện forward Bearer token/cookie khi chuyển origin qua redirect.
5. Đọc status/framing/content coding trước khi parse body và retry.
6. Xem proxy config, TLS store, cookie policy, CORS và redirect handling của HTTP library cụ thể.

### 17.2. Với reverse proxy/gateway

1. Kiểm tra `Host`/`:authority` và public domain, chọn upstream theo cấu hình đáng tin.
2. Xác định điểm kết thúc TLS, bảo vệ upstream và metadata client gốc.
3. **Lọc connection-specific headers** và tái tạo HTTP framing khi forward/đổi phiên bản.
4. Đừng tin `X-Forwarded-*` tự khai báo từ client; chuẩn hóa ở trusted edge.
5. Bảo vệ `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, không ghi secrets.
6. Quản lý cache/Vary, nén, response biến đổi và validators nhất quán.
7. Bảo vệ trước open proxy, SSRF, malformed framing và request smuggling.
8. Giới hạn connect/read timeout, retries, max redirects, request body size và upstream concurrency.
9. Có correlation ID qua các hop nhưng không dùng custom header không xác thực để cấp quyền.

### 17.3. Khi debug

1. **Vẽ đường đi thực tế** trước: client → forward proxy? → CDN/edge → gateway → origin.
2. **Tìm hop đầu tiên khác kỳ vọng**: kết nối, TLS, routing, header, content hay status.
3. **Đọc request và response hai bên của hop đó** trong phạm vi log hợp pháp.
4. **Phân biệt forwarding với redirect/retry/cache hit** để không chẩn đoán sai.
5. **Kiểm chứng bằng method, URL, status và fields**, không chỉ tên máy hoặc thông báo lỗi.

**Điểm cốt lõi:** Forward proxy đại diện **phía client** khi truy cập server đích; reverse proxy đại diện **phía origin** khi nhận request công khai. Cả hai có thể xử lý nhiều hop HTTP, nhưng mỗi hop có kết nối, authority, framing và ranh giới tin cậy riêng. Muốn hiểu đúng request–response phải theo dõi **ai nhận request, ai tạo request upstream, ai trả response và ai được phép tin dữ liệu nào**.

### Nguồn quy phạm và tài liệu đọc thêm

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): ngữ nghĩa method/status/header, proxy/gateway, target URI, CONNECT, authentication và message forwarding.
- [RFC 9110 — mục 3.7: Intermediaries](https://www.rfc-editor.org/rfc/rfc9110.html#section-3.7): định nghĩa proxy, gateway, tunnel và các vai trò trung gian.
- [RFC 9110 — mục 7: Routing HTTP Messages](https://www.rfc-editor.org/rfc/rfc9110.html#section-7): target URI, authority, routing, message forwarding và `Via`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): request-target forms, persistent connection, `Content-Length`, `Transfer-Encoding` và framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): pseudo-headers, streams, hạn chế connection-specific fields, CONNECT.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP qua QUIC, streams, field sections và CONNECT.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache trung gian, `Cache-Control`, `Vary`, `Age`, validators và shared cache.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): cú pháp `Forwarded` và thông tin qua proxy.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html): ví dụ cách mở rộng CONNECT/stream khác HTTP/1.1.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): URI, authority và việc giải quyết tham chiếu tương đối.
