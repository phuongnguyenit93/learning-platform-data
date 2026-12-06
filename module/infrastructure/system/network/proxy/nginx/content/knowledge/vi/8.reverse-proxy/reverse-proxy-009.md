# Chuyển mã trạng thái, header và nội dung phản hồi về client

Khi Nginx làm reverse proxy, backend không giao tiếp trực tiếp với trình duyệt hay ứng dụng client. Nginx nhận yêu cầu, gửi một yêu cầu riêng đến backend, đọc phản hồi rồi tạo phản hồi HTTP ở kết nối phía client. Ba phần cần theo dõi là **mã trạng thái (status)**, **response headers** và **nội dung (body)**. Chúng có thể được chuyển gần như nguyên trạng, bị điều chỉnh bởi cấu hình, được phục vụ từ cache hoặc được thay bằng phản hồi do chính Nginx tạo ra.

Trong module **NETWORK_PROXY_NGINX**, hiểu đường đi này giúp vận hành web server và reverse proxy theo virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Nó cũng giúp cấu hình cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và tìm nguyên nhân khi backend báo một status nhưng client lại nhận status khác.

Sau bài học, bạn có thể:

- Mô tả các bước Nginx đọc response từ upstream và gửi response đến client, kể cả khi hai phía dùng giao thức hoặc kết nối khác nhau.
- Phân biệt **status do backend trả** với **status cuối cùng client nhận**, nhất là 4xx, 5xx, redirect và retry.
- Biết response header nào được chuyển tiếp, bị loại bỏ, được bổ sung hoặc được viết lại bằng các directive proxy.
- Giải thích ảnh hưởng của buffering, nén, streaming, cache và client chậm đến việc gửi body.
- Theo dấu một response qua log và kiểm tra thực tế bằng `curl`, bao gồm các trường hợp đặc biệt như WebSocket và gRPC.

## 1. Hai kết nối độc lập và một đường đi phản hồi

### 1.1. Reverse proxy là điểm kết thúc HTTP ở phía client

Với request `GET /api/orders`, đường đi thường là:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant B as Backend
    C->>N: HTTPS GET /api/orders
    N->>N: Chọn server, location, access policy
    N->>B: HTTP GET /api/orders + request headers
    B-->>N: HTTP 200 + response headers
    B-->>N: Response body (một hoặc nhiều lần đọc)
    N->>N: Status/header/body filters, buffering
    N-->>C: HTTPS 200 + response headers
    N-->>C: Response body theo khả năng ghi
    N->>N: Ghi access log khi request kết thúc
~~~

Kết nối **client → Nginx** có thể dùng HTTPS/HTTP/2, còn kết nối **Nginx → backend** có thể dùng HTTP/1.1 qua TCP hoặc Unix socket. Hai kết nối có timeout, keep-alive, TLS, framing và lưu lượng riêng. Nginx là điểm xử lý HTTP ở giữa, nên không có nghĩa nó chuyển nguyên từng byte của response upstream ra socket client.

Về mặt khái niệm, một phản hồi HTTP gồm:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Content-Length: 22

{"orders":[1,2,3,4,5]}
~~~

Backend tạo status `200`, header và body. Nginx đọc header để quyết định hướng xử lý, sau đó đọc body, áp dụng bộ lọc phù hợp rồi gửi đi. Trong HTTP/2/HTTP/3, status không còn nằm ở một status line như HTTP/1.1 mà được biểu diễn bằng `:status`; cách truyền body cũng khác. Ý nghĩa status và header ở mức HTTP vẫn tương ứng.

### 1.2. Không phải request nào cũng nhận response từ backend

Một request có thể kết thúc trước `proxy_pass` vì `return`, `deny`, `auth_basic`, `limit_req`, lỗi request, tệp tĩnh hoặc internal redirect. Khi cache hit, Nginx có thể cung cấp response đã lưu mà không hỏi upstream. Vì vậy, khi quan sát một status ở client, câu hỏi đầu tiên là:

> Request có **thực sự gọi backend** không, và nếu có thì backend trả gì?

Hai biến log thường hữu ích:

- `$status`: trạng thái cuối Nginx ghi nhận đối với request.
- `$upstream_status`: các trạng thái đã nhận hoặc ghi nhận trong quá trình giao tiếp upstream; có thể gồm nhiều giá trị nếu thử lại/chuyển sang backend khác, hoặc là `-` nếu không có thông tin upstream.

Các biến này **không nhất thiết giống nhau**. Chúng chỉ có ý nghĩa đầy đủ khi đọc cùng `$upstream_addr`, thời gian xử lý và error log.

## 2. Mã trạng thái được chuyển tiếp, thay đổi hay tự tạo?

### 2.1. Trường hợp đơn giản: chuyển mã status từ upstream

Với cấu hình:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

nếu backend trả `200 OK`, `201 Created`, `404 Not Found` hoặc `500 Internal Server Error` dưới dạng response HTTP hợp lệ, Nginx **thường chuyển mã đó cho client** nếu không có quy tắc can thiệp, retry hay lỗi chuyển tiếp khác. Điều này đặc biệt cần nhớ với lỗi 4xx/5xx: một response `404` từ backend chưa chắc là lỗi Nginx.

Ví dụ:

~~~text
Client GET /api/orders/999
    → Nginx proxy_pass
    → Backend trả 404 {"error":"not_found"}
    → Nginx chuyển 404 + body JSON về client
~~~

Nếu log hiển thị `status=404 upstream_status=404`, khả năng cao 404 đến từ upstream. Nếu `status=404 upstream_status=-`, cần điều tra location, static files, access policy hoặc cache trước khi kết luận backend đã trả 404.

### 2.2. Nginx có thể tạo status mới

| Kết quả ở client | Nguồn phát sinh thường gặp | Cách phân biệt |
|---|---|---|
| `200`/`201` | Backend trả thành công hoặc Nginx trả trực tiếp | Xem `$upstream_addr`/`$upstream_status` và cấu hình location |
| `301`/`302`/`307`/`308` | Backend redirect hoặc `return`/`rewrite` ở Nginx | Đọc `Location`, `$upstream_status` |
| `401` | Basic Auth hoặc backend yêu cầu đăng nhập | Kiểm tra `auth_basic`, `WWW-Authenticate` và log |
| `403` | `deny`, quyền tệp, backend từ chối hoặc rule khác | Đọc error log và xem có upstream hay không |
| `404` | Backend không có route hoặc Nginx không tìm được tệp/location phù hợp | So sánh `$status`, `$upstream_status`, `$uri` |
| `429` | `limit_req_status 429` hoặc backend giới hạn tốc độ | Tìm log rate limit và upstream |
| `500` | Backend trả 500 hoặc Nginx gặp lỗi nội bộ, ví dụ internal redirect cycle | Đọc error log |
| `502` | Nginx không nhận được upstream response hợp lệ, lỗi kết nối hoặc backend trả 502 | Đối chiếu error log và `$upstream_status` |
| `503` | Backend trả 503, Nginx chủ động trả 503 hoặc không thể phục vụ theo cấu hình | Xem loại handler và kết nối upstream |
| `504` | Nginx hết thời gian chờ upstream hoặc backend trả 504 | Kiểm tra thời điểm timeout, log và trạng thái upstream |
| `499` trong Nginx access log | Client đóng kết nối trước khi Nginx hoàn tất request | Đây là mã dùng trong log Nginx, không phải HTTP status chuẩn gửi cho client |

Không nên suy từ một con số rằng lỗi nằm chắc chắn ở backend hay Nginx. Ví dụ cả backend và Nginx đều có thể tạo `502`/`504` trong những tình huống khác nhau.

### 2.3. `proxy_intercept_errors` và `error_page`

Mặc định, Nginx thường chuyển các lỗi HTTP mà upstream trả về cùng với nội dung lỗi từ backend. Nếu muốn dùng một trang lỗi/JSON chung ở gateway, có thể bật xử lý thay thế:

~~~nginx
server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_intercept_errors on;
        error_page 404 = @api_not_found;

        proxy_pass http://127.0.0.1:9000;
    }

    location @api_not_found {
        default_type application/json;
        return 404 '{"error":"not_found"}';
    }
}
~~~

Với request `/api/items/999`, nếu backend trả 404 và Nginx áp dụng `error_page`:

1. Backend trả status 404, có thể kèm một HTML body.
2. `proxy_intercept_errors on` cho phép Nginx **không gửi nguyên body 404 đó** mà chuyển sang handler lỗi đã chỉ định.
3. Named location `@api_not_found` tạo response JSON với status 404.
4. Log vẫn có thể cho thấy `$upstream_status=404`, còn body và một số header cuối đã do Nginx tạo lại.

`proxy_intercept_errors` có tác dụng với các response upstream có mã từ 300 trở lên khi có cấu hình `error_page` phù hợp. Nó không có nghĩa Nginx tự biến mọi 4xx/5xx thành trang lỗi chung. Muốn giữ nguyên lỗi JSON mà API đã xây dựng, nên để `proxy_intercept_errors off` (mặc định thường là `off`).

Khi chuyển sang trang lỗi khác, các header như `Content-Type`, `Set-Cookie` hoặc header nghiệp vụ từ response cũ **không được mặc định giữ nguyên**. Hãy kiểm tra HTTP response cuối, nhất là với ứng dụng phụ thuộc header đặc thù.

### 2.4. Thử lại upstream có thể làm status cuối khác lần đầu

Trong một nhóm backend, Nginx có thể thử server tiếp theo theo điều kiện của `proxy_next_upstream`:

~~~nginx
upstream api_backend {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}

location /api/ {
    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;

    proxy_pass http://api_backend;
}
~~~

Ví dụ lần thứ nhất gặp lỗi kết nối hoặc `503`, nhưng backend thứ hai trả `200`. Client có thể nhận `200`; `$upstream_status` và `$upstream_addr` ghi nhận chuỗi các lần thử để điều tra.

Giới hạn quan trọng:

- Nginx chỉ có thể chuyển sang upstream khác **trước khi đã gửi một phần response đến client**. Khi response đã bắt đầu truyền, không thể rút lại header/status đã gửi.
- Việc thử lại request không idempotent (như POST) có rủi ro thực hiện tác vụ hai lần. Nginx có điều kiện hạn chế riêng đối với request không idempotent đã được gửi upstream; không bật tùy chọn thử lại `non_idempotent` nếu không có thiết kế chống lặp ở ứng dụng.
- Khi request body được stream tới upstream thay vì buffering đầy đủ, khả năng thử lại có thể bị hạn chế.
- `proxy_next_upstream` liên quan đến một số lỗi mạng, timeout, response không hợp lệ và các HTTP code được chỉ định; nó không phải cơ chế retry vô điều kiện cho mọi status.

## 3. Response header: những gì Nginx chuyển, bỏ hoặc bổ sung

Header là metadata ảnh hưởng cache, định dạng body, CORS, cookie, redirect, kiểm soát nội dung và cơ chế tái sử dụng kết nối. Reverse proxy phải phân biệt **header của request gửi lên backend** với **header của response gửi xuống client**.

### 3.1. Header request khác header response

~~~nginx
location /api/ {
    # Thay đổi header Nginx gửi đến backend (request).
    proxy_set_header Host              $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    proxy_pass http://127.0.0.1:9000;
}
~~~

`proxy_set_header` đặt **request header sang upstream**. Nó không trực tiếp sửa response header `Content-Type`, `Location`, `Set-Cookie` hoặc `Cache-Control` trả về client.

Để tác động response header, những directive thường gặp là:

| Directive | Hướng tác động | Ví dụ |
|---|---|---|
| `proxy_hide_header` | Không chuyển một header nhất định của response upstream | `proxy_hide_header X-Powered-By;` |
| `proxy_pass_header` | Cho phép chuyển một số header upstream vốn bị Nginx ẩn | `proxy_pass_header Server;` (chỉ dùng có chủ đích) |
| `add_header` | Bổ sung header vào response Nginx gửi client | `add_header X-Proxy "edge" always;` |
| `expires` | Điều chỉnh thông tin thời hạn cache response phù hợp | `expires 10m;` |
| `proxy_redirect` | Viết lại một số URL trong header redirect từ upstream | `proxy_redirect ... ...;` |
| `proxy_cookie_domain`/`proxy_cookie_path`/`proxy_cookie_flags` | Điều chỉnh thuộc tính `Set-Cookie` từ upstream | Ánh xạ domain/path hoặc bổ sung flag theo chính sách |
| `gzip` và các body filters | Có thể ảnh hưởng encoding và header liên quan | `Content-Encoding: gzip` khi nén được áp dụng |

Các directive trên không đồng nghĩa Nginx sẽ sửa body JSON hoặc HTML chứa URL. Chẳng hạn `proxy_redirect` không tự tìm và thay URL bên trong response body.

### 3.2. Header đầu cuối và header dành riêng một kết nối

Một số header mô tả **nội dung hoặc chính sách của response**, ví dụ `Content-Type`, `ETag`, `Cache-Control`, `Location` và `Set-Cookie`. Nginx thường chuyển chúng khi không có xử lý đặc biệt.

Ngược lại, các header **hop-by-hop** như `Connection`, `Keep-Alive`, `Transfer-Encoding` và `Upgrade` liên quan đến một kết nối cụ thể. Chúng không được sao chép vô điều kiện từ backend sang client, vì Nginx quản lý các kết nối riêng biệt và có thể dùng giao thức HTTP khác nhau ở mỗi phía.

Ví dụ backend gửi response HTTP/1.1 dạng chunked, nhưng client nhận HTTP/2: HTTP/2 không dùng `Transfer-Encoding: chunked`. Nginx sẽ đóng gói DATA frames theo HTTP/2, dù **nội dung biểu diễn** vẫn có thể giống nhau. Trong HTTP/1.1, Nginx có thể tự chọn `Content-Length` hoặc chunked framing dựa trên thông tin có được và việc có sửa body hay không.

Header `Server`, `Date` và các header đặc biệt `X-Accel-*` có xử lý riêng trong Nginx proxy module; không nên mặc định chúng được chuyển nguyên từ upstream. Ví dụ `X-Accel-Redirect` có thể yêu cầu Nginx thực hiện **internal redirect** thay vì chuyển header đó cho client.

### 3.3. Ẩn header không mong muốn

Ví dụ backend trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
X-Powered-By: ExampleFramework
Cache-Control: private, no-store

{"ok":true}
~~~

Nginx có thể ngăn lộ một header cụ thể:

~~~nginx
location /api/ {
    proxy_hide_header X-Powered-By;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Client sẽ không thấy header `X-Powered-By` từ upstream trong response được proxy qua location này. Việc ẩn một header không thay thế việc sửa lỗi bảo mật của ứng dụng hoặc bảo vệ dữ liệu phản hồi.

Đối với các header vốn Nginx ẩn theo mặc định, `proxy_pass_header` có thể cho phép chuyển chúng. Không nên bật chuyển tất cả header lạ một cách tùy tiện, vì một số header điều khiển hành vi nội bộ Nginx hoặc tiết lộ thông tin về backend.

### 3.4. Bổ sung header và lưu ý về kế thừa

~~~nginx
location /api/ {
    add_header X-Request-Path "api" always;
    add_header X-Content-Type-Options "nosniff" always;

    proxy_pass http://127.0.0.1:9000;
}
~~~

`always` yêu cầu thêm header trong nhiều mã phản hồi hơn so với phạm vi status mặc định của `add_header`. Nếu thiếu `always`, một số status lỗi như 4xx/5xx có thể không nhận header bổ sung.

Cần kiểm tra **quy tắc kế thừa**: ở nhiều phiên bản/cấu hình Nginx, khi location con có bất kỳ `add_header` nào, các `add_header` khai báo tại `server`/`http` có thể không được kế thừa như mong đợi. Một số phiên bản Nginx mới hỗ trợ directive điều khiển cách kế thừa; phải kiểm tra đúng bản chạy thực tế. Việc bổ sung header ở Nginx cũng có thể tạo **header trùng** nếu backend đã gửi cùng tên; `add_header` không phải thao tác “thay thế header cũ” nói chung.

Ví dụ không nên tự thêm `Access-Control-Allow-Origin: *` trong mọi response có cookie hoặc yêu cầu credential. CORS cần chính sách origin, method, credential và preflight nhất quán, không chỉ thêm một header mang tính hình thức.

### 3.5. Chỉnh `Location` khi backend redirect bằng URL nội bộ

Giả sử Nginx public ở `https://api.example.test` nhưng backend trả:

~~~http
HTTP/1.1 302 Found
Location: http://backend.internal:9000/login
~~~

Client không nên bị chuyển đến hostname nội bộ. Có hai hướng:

1. Cấu hình ứng dụng biết canonical URL công khai và các proxy tin cậy để tự phát sinh `Location` đúng.
2. Nếu cần Nginx viết lại một mẫu URL cụ thể, dùng `proxy_redirect`.

Ví dụ trong location proxy của virtual host HTTPS:

~~~nginx
location /api/ {
    proxy_redirect http://backend.internal:9000/ https://api.example.test/;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Với mẫu trên, URL `http://backend.internal:9000/login` có thể được sửa thành `https://api.example.test/login` trong header `Location` tương ứng. `proxy_redirect` có quy tắc matching riêng và hỗ trợ cả header `Refresh` theo khả năng module; hãy kiểm tra response thực tế.

**Không lặp lại redirect theo hai chiều.** Nếu Nginx sửa URL A→B nhưng backend/edge lại redirect B→A, client sẽ gặp vòng lặp. Với các API nhận POST hoặc các giao thức khác ngoài browser, cần cân nhắc cách client xử lý 301/302/307/308.

### 3.6. Cookie từ backend: domain, path và chính sách bảo vệ

Ví dụ ứng dụng nội bộ trả:

~~~http
Set-Cookie: sid=abc; Path=/internal/; HttpOnly
~~~

Nếu Nginx công khai API qua prefix `/api/`, cookie `Path=/internal/` có thể không khớp những request public. Có thể viết lại bằng:

~~~nginx
location /api/ {
    proxy_cookie_path /internal/ /api/;
    proxy_cookie_flags sid secure httponly samesite=lax;

    proxy_pass http://127.0.0.1:9000;
}
~~~

Directive `proxy_cookie_flags` cần Nginx hỗ trợ phiên bản tương ứng. Các flag `Secure`, `HttpOnly` và `SameSite` phải phù hợp với cách client truy cập và luồng đăng nhập. Cookie chỉ nên được cấp cho domain/path cần thiết; không mở rộng domain trên mọi tenant chỉ để “cookie hoạt động”.

Việc viết lại cookie cũng không tự sửa đường dẫn URL trong HTML/JSON hay các callback URL của backend.

## 4. Body được gửi tới client như thế nào?

### 4.1. Response body không nhất thiết được tải hết trước khi gửi

Khi backend bắt đầu trả một response hợp lệ, Nginx có thể đọc header và các phần body, đưa vào buffer rồi gửi dần cho client. Worker dùng I/O theo sự kiện nên có thể tiếp tục phục vụ kết nối khác trong lúc chờ backend hoặc client.

Phân biệt:

- **Header response:** thường phải được nhận, xử lý và phát đến client trước body.
- **Body buffering:** quyết định Nginx giữ bao nhiêu dữ liệu từ upstream trước/khi gửi cho client.
- **Output filter:** có thể thay đổi biểu diễn/body hoặc cách đóng gói dữ liệu ra kết nối client.
- **Backpressure:** nếu client đọc chậm, lượng dữ liệu đang chờ gửi có thể tăng và ảnh hưởng tốc độ Nginx tiếp tục đọc từ backend.

Một khi Nginx đã gửi header/status cho client, nếu xảy ra lỗi upstream giữa lúc gửi body, Nginx không thể tùy ý đổi status thành `502` ở chính response đó. Client có thể nhận body không đầy đủ hoặc kết nối bị kết thúc; lỗi này cần được phát hiện từ client và log.

### 4.2. `proxy_buffering on`: tách tốc độ backend và client

Trong cấu hình thông thường, `proxy_buffering` mặc định là `on`. Nginx cố đọc response upstream càng nhanh càng tốt vào các buffer do `proxy_buffer_size`, `proxy_buffers` và các tham số liên quan quản lý. Nếu response lớn hơn vùng bộ nhớ khả dụng và cấu hình cho phép, dữ liệu có thể được ghi vào tệp tạm.

~~~nginx
location /api/reports/ {
    proxy_buffering on;
    proxy_buffer_size 8k;
    proxy_buffers 8 16k;

    proxy_pass http://127.0.0.1:9000;
}
~~~

Lợi ích có thể có: backend giải phóng kết nối sớm hơn khi client chậm; Nginx giữ phần dữ liệu cần gửi dần. Đổi lại, buffering tiêu thụ bộ nhớ và có thể dùng tệp tạm, đồng thời thay đổi thời điểm client nhìn thấy từng phần dữ liệu.

`proxy_buffer_size` chủ yếu dành cho phần đầu response khi đọc từ upstream, bao gồm header. Nếu backend gửi header quá lớn so với khả năng xử lý, Nginx có thể báo `upstream sent too big header`. Tăng buffer chỉ nên thực hiện khi hiểu vì sao header lớn (ví dụ cookie hoặc token) và cân nhắc giới hạn tài nguyên.

### 4.3. `proxy_buffering off`: chuyển dữ liệu khi nhận được

Một số endpoint cần phản hồi từng phần, như **Server-Sent Events (SSE)**, dữ liệu tiến độ hoặc stream dài. Có thể tắt buffering cho đúng location:

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_read_timeout 1h;
    proxy_set_header Host $host;

    proxy_pass http://127.0.0.1:9000;
}
~~~

Khi buffering tắt, Nginx chuyển dữ liệu đến client theo nhịp nhận từ backend hơn, thay vì cố đọc toàn bộ response nhanh. Điều này **không bảo đảm độ trễ bằng 0**: backend/framework có thể tự buffer, mạng có Nagle/flow control, CDN có thể đệm, và client cũng có buffer.

Backend có thể phát `X-Accel-Buffering: no` để yêu cầu Nginx không buffer response theo cơ chế được hỗ trợ; điều này có thể bị vô hiệu hóa bởi cấu hình như `proxy_ignore_headers`. Đối với streaming, cần kiểm tra **tất cả các tầng** thay vì chỉ một directive.

Tắt buffering có thể làm backend giữ kết nối lâu hơn với các client chậm. Nếu endpoint trả file lớn hoặc phục vụ nhiều client, phải cân nhắc sử dụng tài nguyên trước khi áp dụng rộng.

### 4.4. Timeout đọc upstream khác timeout gửi client

| Directive | Đo khoảng thời gian gì? | Hậu quả thường gặp |
|---|---|---|
| `proxy_connect_timeout` | Thời gian cho thao tác kết nối tới backend | Không kết nối được có thể dẫn đến 502/504 tùy lỗi và cấu hình |
| `proxy_send_timeout` | Khoảng chờ giữa các thao tác ghi dữ liệu đến upstream | Request body gửi lên backend bị kẹt |
| `proxy_read_timeout` | Khoảng chờ **giữa các lần đọc** từ upstream | Backend im lặng quá lâu có thể bị timeout |
| `send_timeout` | Khoảng chờ **giữa các lần ghi** cho client | Client nhận quá chậm có thể khiến Nginx đóng kết nối |

Đặc biệt, `proxy_read_timeout 30s` **không phải tổng thời gian tối đa 30 giây cho cả response**: một luồng trả dữ liệu đều đặn có thể tồn tại lâu hơn. Ngược lại, một API phải tính toán 40 giây rồi mới gửi byte đầu có thể bị timeout nếu cấu hình chờ chỉ 30 giây.

### 4.5. Độ dài, nén và body đã biến đổi

Backend có thể trả `Content-Length`, `Transfer-Encoding: chunked` hoặc body theo cơ chế HTTP/2. Nginx quyết định framing phía client phù hợp giao thức kết nối và việc có sửa body hay không. Không nên suy rằng `Content-Length` client nhìn thấy phải bằng từng byte truyền trên kết nối upstream.

Nếu Nginx bật nén:

~~~nginx
http {
    gzip on;
    gzip_types application/json text/plain;
    gzip_vary on;
}
~~~

Nginx **có thể** nén các response thỏa điều kiện (kích thước, loại nội dung, `Accept-Encoding`, encoding sẵn có và các điều kiện khác). Khi nội dung được nén, header `Content-Encoding: gzip` và kích thước body truyền trên mạng thay đổi; `Vary: Accept-Encoding` hỗ trợ các cache phân biệt biến thể. Nếu upstream đã gửi body nén, hành vi còn phụ thuộc header và cấu hình; đừng giả định Nginx luôn nén lại.

Việc thay đổi body còn liên quan đến `ETag`, `Content-Length`, `Content-Range` và conditional requests. Nginx có xử lý riêng cho các trường hợp này; khi triển khai filter hoặc sub_filter, cần kiểm tra các header liên quan tới nội dung biến đổi, không giữ thủ công một `Content-Length` đã không còn đúng.

### 4.6. Những response có body đặc biệt

| Status/method | Body và cách xử lý cần nhớ |
|---|---|
| `204 No Content` | Không có response body |
| `304 Not Modified` | Không mang representation body; dùng với cache/conditional request |
| `HEAD` | Server trả metadata tương tự GET thích hợp nhưng không gửi response body |
| `206 Partial Content` | Thường liên quan `Range`/`Content-Range`, phải giữ tính nhất quán byte range |
| `101 Switching Protocols` | Sau nâng cấp WebSocket, dữ liệu không còn là body HTTP response thông thường |
| HTTP/2/gRPC | Có thể có trailers mang metadata cuối stream, không đơn giản là body JSON kèm một status |

Không được tự cố ép body vào response 204/304 hoặc tự sửa `Content-Length` để “đúng số byte” mà không hiểu chuẩn HTTP.

## 5. Cache thay đổi nguồn response và header nhìn thấy

Khi bật `proxy_cache`, Nginx có thể trả response từ cache mà không gọi backend. Đây là một trong những lý do quan trọng khiến status, header và thời gian phản hồi client khác với lần trực tiếp gọi upstream.

Ví dụ khai báo cache ở `http`:

~~~nginx
proxy_cache_path /var/cache/nginx/public_api
    levels=1:2
    keys_zone=public_api:10m
    max_size=256m
    inactive=10m;
~~~

Dùng cache ở một location thực sự phục vụ dữ liệu công khai:

~~~nginx
location /public-api/ {
    proxy_cache public_api;
    proxy_cache_valid 200 30s;
    add_header X-Cache-Status $upstream_cache_status always;

    proxy_pass http://127.0.0.1:9000;
}
~~~

Đọc response theo các tình huống:

- **MISS:** Nginx chưa có bản phù hợp hoặc cần lấy response mới; nó liên hệ backend.
- **HIT:** Nginx có thể phục vụ response đã cache, không cần liên hệ backend trong request đó.
- **BYPASS/EXPIRED/STALE/UPDATING:** tùy cấu hình và trạng thái; cần đọc `$upstream_cache_status` để hiểu chính xác.
- **Không cache:** các quy tắc và header như `Cache-Control`, `Expires`, `Set-Cookie` hoặc điều kiện mặc định có thể khiến response không được lưu.

Cache key, TTL, cookie, `Authorization`, header `Vary` và đặc tính dữ liệu phải được thiết kế trước khi bật cache. Không cache response mang dữ liệu người dùng dựa vào tên đường dẫn “public” mà chưa chứng minh nội dung thực sự công khai.

### 5.1. Cache ảnh hưởng cả status 304 và việc revalidate

Client có thể gửi `If-None-Match`/`If-Modified-Since`. Backend hoặc tầng cache có thể xử lý conditional request và trả 304. Với `proxy_cache_revalidate on`, Nginx có thể tái xác nhận nội dung cache đã hết hạn thông qua conditional requests khi điều kiện cho phép.

Do đó một request 304 không nhất thiết có body, nhưng vẫn phải kiểm tra header, cache metadata và biến `$upstream_cache_status` để biết Nginx đã trả lời từ cache hay liên hệ backend.

### 5.2. Không dùng `proxy_cache_valid` để xóa mọi khác biệt bảo mật

`proxy_cache_valid 200 30s` chỉ là một phần của chính sách. Các header upstream và cấu hình cache khác tiếp tục ảnh hưởng việc lưu. Nếu tự bỏ qua `Cache-Control: private` hoặc `Set-Cookie` bằng `proxy_ignore_headers`, hệ thống có thể cache response người dùng ngoài ý muốn. Chỉ thay cơ chế đó khi đã thiết kế lại cache key và xác thực đủ an toàn.

## 6. Các cơ chế phản hồi đặc biệt

### 6.1. WebSocket: từ HTTP status 101 sang luồng hai chiều

Với WebSocket qua HTTP/1.1, client gửi request có ý định Upgrade. Nếu backend chấp nhận, nó trả `101 Switching Protocols` với các header thích hợp. Nginx khi cấu hình đúng sẽ chuyển sang chế độ tunnel và trao đổi dữ liệu hai chiều sau handshake, không xử lý tiếp như một response JSON hữu hạn.

Ví dụ:

~~~nginx
# Trong http { ... }:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
~~~

~~~nginx
# Trong server { ... }:
location /ws/ {
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host $host;

    proxy_read_timeout 1h;
    proxy_pass http://127.0.0.1:9000;
}
~~~

`Upgrade` và `Connection` là các header hop-by-hop nên phải thiết lập rõ cho **request upstream**, thay vì kỳ vọng Nginx tự chuyển nguyên chúng. Nếu client đi qua HTTPS, đường phía client có thể là `wss://`; kết nối upstream có thể là HTTP bình thường. Một lỗi 400/426/502 ở handshake cần phân biệt với lỗi tunnel bị ngắt sau khi 101 đã thành công.

Một số cơ chế WebSocket qua HTTP/2 có quy tắc khác kiểu Upgrade HTTP/1.1; đoạn cấu hình này minh họa kiểu WebSocket phổ biến dùng HTTP/1.1.

### 6.2. gRPC: HTTP status không phải toàn bộ kết quả

gRPC thường chạy trên HTTP/2. Trong cấu hình Nginx thích hợp, proxy gRPC dùng `grpc_pass`, không dùng `proxy_pass` để mặc định có cùng hành vi:

~~~nginx
# Trong server đã bật HTTP/2 và TLS phù hợp:
location /grpc/ {
    grpc_set_header X-Request-ID $request_id;
    grpc_pass grpc://127.0.0.1:50051;
}
~~~

Một lời gọi gRPC có thể nhận **HTTP `:status=200`** nhưng mang **`grpc-status` khác 0 trong trailers**, thể hiện lỗi nghiệp vụ ở mức gRPC. Vì thế chỉ xem `$status=200` trong Nginx access log không đủ để kết luận RPC thành công. Để điều tra cần gRPC client/debug tool xem trailers, log backend và correlation ID.

Khi proxy gRPC, phải quan tâm TLS/HTTP2 phía client, cấu hình endpoint, timeout, trailers và tương thích backend. Không chèn tùy tiện response JSON HTML vào một RPC với kỳ vọng client hiểu được như HTTP REST.

### 6.3. `X-Accel-Redirect`: response upstream kích hoạt nội dung nội bộ Nginx

Backend có thể trả header `X-Accel-Redirect` để yêu cầu Nginx phục vụ một tài nguyên qua **internal redirect**, ví dụ file tải xuống đã được ứng dụng xác thực trước đó:

~~~nginx
server {
    listen 8080;

    location /download/ {
        proxy_pass http://127.0.0.1:9000;
    }

    location /protected-files/ {
        internal;
        alias /srv/private-downloads/;
    }
}
~~~

Sau khi xác thực quyền download, backend có thể trả:

~~~http
HTTP/1.1 200 OK
X-Accel-Redirect: /protected-files/report.pdf
~~~

Nginx có thể bỏ response body ban đầu và xử lý URI nội bộ `/protected-files/report.pdf` để trả file cho client. Directive `internal` giúp ngăn client truy cập trực tiếp location đó, nhưng **không thay thế việc backend xác minh quyền truy cập** trước khi gửi header điều khiển.

Vì vậy, đường response có thể chuyển từ “backend trả status/header” thành “Nginx tự tạo response file” mà client không thấy `X-Accel-Redirect`. Không được cho backend không đáng tin khả năng trỏ đến đường dẫn tùy ý mà chưa có ranh giới truy cập phù hợp.

## 7. Cấu hình reverse proxy tổng hợp để thực hành

Giả sử hai backend chạy ở `127.0.0.1:9001` và `127.0.0.1:9002`, Nginx có quyền ghi log tại `/var/log/nginx`. Ví dụ `nginx.conf` dưới đây dùng HTTP cổng 8080 để thuận tiện trong môi trường lab. Với HTTPS production, thêm virtual host TLS và kiểm soát trust boundary của các header chuyển tiếp.

~~~nginx
events {
    worker_connections 1024;
}

http {
    upstream api_backend {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        keepalive 16;
    }

    log_format proxy_response
        'request="$request" status=$status '
        'upstream="$upstream_addr" upstream_status="$upstream_status" '
        'u_header_time="$upstream_header_time" '
        'u_response_time="$upstream_response_time" '
        'request_time=$request_time '
        'sent_type="$sent_http_content_type" '
        'upstream_type="$upstream_http_content_type" '
        'location="$sent_http_location" '
        'bytes_sent=$body_bytes_sent';

    server {
        listen 8080;
        server_name api.example.test;

        access_log /var/log/nginx/proxy-response.log proxy_response;
        error_log  /var/log/nginx/proxy-error.log warn;

        location = /health {
            default_type text/plain;
            return 200 "ok\n";
        }

        location ^~ /api/ {
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host              $host;
            proxy_set_header X-Request-ID      $request_id;
            proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;
            proxy_buffering on;

            proxy_hide_header X-Powered-By;
            add_header X-Gateway "nginx" always;

            proxy_pass http://api_backend;
        }
    }
}
~~~

Giải thích cách cấu hình ảnh hưởng response:

1. `proxy_pass` gửi request tới một thành viên `api_backend`. Kết nối keep-alive upstream có thể được tái sử dụng nếu backend và cấu hình hỗ trợ.
2. `proxy_set_header` là **request header lên backend**, không phải response header về client. Header `X-Request-ID` được chuyển để backend có thể ghi cùng correlation ID.
3. Khi backend trả response hợp lệ, Nginx đọc status/header. Theo ví dụ, nó ẩn `X-Powered-By` nếu có; bổ sung `X-Gateway` vào response cuối.
4. Với `proxy_buffering on`, Nginx có thể dùng buffer/tệp tạm để gửi body cho client theo tốc độ phù hợp.
5. Access log ghi cả status cuối và status upstream, loại nội dung, header `Location` đã gửi và thời gian xử lý.

Thử:

~~~bash
sudo nginx -t

curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/health

curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/api/orders
~~~

`/health` trả 200 tại Nginx; không cần backend. `/api/orders` chỉ thành công nếu backend thực sự đang lắng nghe và cung cấp route đó. Nếu chưa có backend, 502 là kết quả có thể xảy ra; cần đọc `proxy-error.log`, không coi đó là lỗi cú pháp cấu hình.

**Lưu ý:** Đoạn mẫu có cả `events` và `http` nên là ví dụ cấu hình **cấp gốc**. Nếu gói cài đặt đã có `nginx.conf` với các khối này, chỉ đưa nội dung phù hợp vào ngữ cảnh đang có, không lồng thêm `http` trong `http`.

### 7.1. Bảng lần theo response của ba request

| Request | Nguồn tạo response | Client thường thấy | Dấu hiệu log |
|---|---|---|---|
| `GET /health` | Nginx `return 200` | 200 và body `ok` | `$upstream_addr=-` |
| `GET /api/orders`, backend trả 200 JSON | Backend thông qua Nginx | 200, JSON và `X-Gateway` | `status=200 upstream_status=200` |
| `GET /api/missing`, backend trả 404 JSON | Backend thông qua Nginx | 404 và JSON backend nếu không intercept | `status=404 upstream_status=404` |
| `GET /api/orders`, backend không kết nối được | Nginx tạo lỗi sau khi thất bại upstream | Có thể 502 | Error log có lý do kết nối |
| `GET /api/orders`, backend im lặng quá lâu | Nginx kết thúc sau timeout | Có thể 504 | `upstream_response_time` và error log |
| Client ngắt khi Nginx chưa xong | Request dở dang | Client không nhận response đầy đủ | Access log có thể ghi `499` |

Trong trường hợp nhóm upstream thử nhiều backend, log có thể chứa **nhiều** địa chỉ và status, do đó không nên dùng một cặp `upstream_status` đơn lẻ để suy ngược toàn bộ đường đi.

## 8. Cách quan sát response bằng curl và log

### 8.1. Xem status và response header trước

~~~bash
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/api/orders

curl -sS -D - -o /dev/null \
  -H 'Host: api.example.test' \
  http://127.0.0.1:8080/api/orders
~~~

`-i` in cả header và body; `-D - -o /dev/null` giúp xem header mà không in body dài. Đối với response nén, HTTP/2 hoặc redirect, dùng `curl -v` để quan sát chi tiết hơn.

Muốn kiểm tra redirect, xem từng `Location` trước khi tự động đi theo:

~~~bash
curl -v -o /dev/null \
  -H 'Host: api.example.test' \
  http://127.0.0.1:8080/api/login

curl -L -v --max-redirs 5 \
  -H 'Host: api.example.test' \
  http://127.0.0.1:8080/api/login
~~~

`-L` có thể phát sinh nhiều request mới; với đường dẫn login hoặc API, phải kiểm tra cookie, method và trạng thái xác thực. Khi request dùng HTTPS, Host, SNI và chứng chỉ TLS đều có thể ảnh hưởng kết quả; phép thử `-H Host` trên URL IP không mô phỏng đầy đủ SNI. Có thể dùng `--resolve hostname:port:IP` để giữ hostname trong URL mà kết nối tới IP cụ thể.

### 8.2. Phân biệt status cuối với upstream status

Ví dụ dòng log tổng hợp:

~~~text
request="GET /api/items HTTP/1.1" status=200 upstream="127.0.0.1:9001"
upstream_status="503, 200" u_header_time="0.010, 0.021"
u_response_time="0.010, 0.025" request_time=0.038
~~~

Đây chỉ là mẫu minh họa khi cấu hình cho phép retry: lần đầu backend có thể trả 503, lần sau 200; client nhận 200. Không thể suy rằng “hệ thống chưa từng có 503” từ status 200 cuối cùng.

Một ví dụ lỗi:

~~~text
request="GET /api/items HTTP/1.1" status=504 upstream="127.0.0.1:9001"
upstream_status="504" u_response_time="30.001" request_time=30.002
~~~

Đọc thêm error log để biết timeout xảy ra lúc kết nối, chờ header hay đọc dữ liệu; những thời gian chỉ là ví dụ, không phải giá trị cố định của Nginx.

### 8.3. Các biến đo thời gian và header

| Biến | Cách hiểu hữu ích |
|---|---|
| `$request_time` | Thời gian Nginx xử lý request tính theo góc nhìn server, có thể gồm giai đoạn với client và upstream |
| `$upstream_connect_time` | Thời gian thiết lập kết nối upstream, có thể gồm TLS handshake upstream nếu có |
| `$upstream_header_time` | Thời gian đến khi nhận header response từ upstream |
| `$upstream_response_time` | Thời gian nhận response từ upstream; nhiều giá trị nếu thử lại |
| `$upstream_status` | Mã upstream; có thể khác `$status` cuối |
| `$upstream_http_content_type` | Header `Content-Type` lấy từ upstream phù hợp với cách Nginx ghi nhận |
| `$sent_http_content_type` | Header `Content-Type` Nginx cuối cùng gửi client |
| `$upstream_http_location` | Header `Location` từ upstream |
| `$sent_http_location` | Header `Location` client thấy sau xử lý |
| `$body_bytes_sent` | Số byte body được gửi tới client; không bao gồm response header |
| `$upstream_cache_status` | Trạng thái proxy cache nếu đang dùng cache |

Với response body được nén, chunked hoặc gửi qua HTTP/2, số byte mạng thực tế và số byte body ghi nhận ở từng giai đoạn có thể khác nhau. Muốn đo khả năng gửi thực tế, hãy kết hợp log, metrics phía client và upstream, không dùng một biến làm đại diện cho mọi tầng.

## 9. Chẩn đoán khi response client khác backend

Một quy trình ngắn nhưng có thứ tự:

1. **Xác nhận location và upstream:** dùng `nginx -t`, `nginx -T`, đúng Host/SNI/URI và đọc `proxy_pass`. Một request có thể không đến backend vì access, rewrite, cache hoặc lỗi định tuyến.
2. **Đối chiếu hai status:** xem `$status` với `$upstream_status`. Nếu khác, tìm retry, `proxy_intercept_errors`, `error_page`, cache hoặc lỗi do Nginx tạo.
3. **So sánh header:** dùng `curl -i` ở client và log/backend test để kiểm tra `Content-Type`, `Location`, `Set-Cookie`, `Cache-Control`, `Content-Encoding`. Xem `proxy_hide_header`, `add_header`, `proxy_redirect` và các header nội bộ.
4. **Kiểm tra body:** response có bị cắt, nén, đệm hoặc chuyển sang file nội bộ không? Với SSE, kiểm tra `proxy_buffering`. Với client chậm, kiểm tra I/O và timeout.
5. **Kiểm tra giao thức đặc biệt:** WebSocket phải nhận 101 rồi tunnel; gRPC cần trailers và `grpc-status`. Không đánh giá chúng chỉ bằng HTTP status.
6. **Theo dấu mỗi lần thử upstream:** xem `$upstream_addr`/`$upstream_status` cùng error log; với lỗi xảy ra sau khi header đã gửi, retry không thể sửa status client đã nhận.
7. **Tái hiện cùng method, body và headers:** GET, HEAD, POST và các client khác nhau có thể đi qua nhánh xử lý khác. Thử với điều kiện cache miss/hit, kết nối TLS, cookie và credential tương ứng.

### 9.1. Bảng lỗi phản hồi thường gặp

| Hiện tượng | Nghi vấn ưu tiên | Cách khắc phục có định hướng |
|---|---|---|
| Backend trả JSON 404, client thấy HTML 404 | `proxy_intercept_errors`/`error_page` thay body | Tắt intercept cho API hoặc dùng trang lỗi JSON đúng |
| Backend trả 200, client nhận 200 nhưng thiếu header | `proxy_hide_header`, header xử lý riêng hoặc `add_header` kế thừa không như ý | Kiểm tra cấu hình gộp và biến header upstream/sent |
| Client bị redirect về URL nội bộ | Backend phát `Location` bằng hostname private | Sửa canonical base URL backend hoặc `proxy_redirect` có chủ đích |
| Cookie đăng nhập không hoạt động | `Domain`/`Path`/`SameSite`/`Secure` không khớp URL public | Kiểm tra `Set-Cookie` ở client và `proxy_cookie_*` |
| Body SSE chỉ đến theo từng đợt | Proxy/framework/CDN buffer dữ liệu | Thử `proxy_buffering off` tại endpoint và kiểm tra các tầng khác |
| Client nhận body bị cắt giữa chừng | Backend đứt kết nối hoặc client timeout sau khi đã bắt đầu response | Error log, chiều dài thực, thời điểm gửi header |
| 502 và log `upstream sent too big header` | Header upstream vượt buffer xử lý | Xem cookie/header bất thường và cấu hình buffer |
| 504 sau một khoảng im lặng | `proxy_read_timeout` hoặc timeout kết nối | Xác định giai đoạn chờ và tiến độ upstream |
| 200 HTTP nhưng gRPC client báo lỗi | `grpc-status` trong trailers khác 0 | Kiểm tra trailers và log RPC |
| WebSocket handshake thành công nhưng tunnel rớt | Timeout, proxy trung gian hoặc backend đóng kết nối | Kiểm tra `proxy_read_timeout`, keepalive/ping và log |
| Cache trả bản cũ dù backend đã đổi | TTL, invalidation hoặc cache key | Kiểm tra `$upstream_cache_status`/`Age` và chính sách cache |
| Status client 200, log có 503 và 200 | Retry sang backend khác | Xem `proxy_next_upstream` và lý do 503 ở backend đầu |
| Request chưa đến backend mà client thấy 429 | Rate limit ở Nginx | Kiểm tra `limit_req`, zone và log |
| Client ngắt khi response đang truyền | Client timeout/đóng kết nối, có thể log 499 | Đo end-to-end latency và backpressure |

## 10. Những ranh giới bảo mật cần giữ

**Đừng phản chiếu Host chưa kiểm soát vào redirect.** Nếu backend dùng `Host` hoặc `X-Forwarded-Host` để xây dựng `Location`, Nginx phải chọn đúng virtual host và backend phải kiểm tra hostname/nguồn proxy tin cậy. Một response `Location: https://$host/...` tạo từ input không kiểm soát có thể dẫn đến chuyển hướng không mong muốn.

**Đừng cache dữ liệu cá nhân chỉ vì request sử dụng GET.** `Set-Cookie`, `Authorization`, response `Cache-Control: private/no-store` và cache key cần được xem xét cùng nhau. Một cache hit trả body của người dùng khác nghiêm trọng hơn sự cải thiện hiệu năng.

**Đừng gửi header bảo mật theo cách gây mất hoặc trùng vô ý.** Kiểm tra cả response 2xx, 3xx, 4xx và 5xx. Ví dụ HSTS chỉ có ý nghĩa trong ngữ cảnh HTTPS phù hợp, và `add_header ... always` cần được đặt đúng cấp với chính sách kế thừa rõ ràng.

**Đừng tin mọi header chuyển tiếp của client.** `X-Forwarded-For` và `X-Forwarded-Proto` có thể bị giả mạo nếu không có ranh giới proxy tin cậy. Nếu backend dùng chúng để quyết định nội dung, cookie Secure hoặc redirect HTTPS, sai trust boundary có thể gây lỗi hoặc rủi ro truy cập.

**Đừng để upstream không tin cậy tùy ý điều khiển file nội bộ.** Header `X-Accel-Redirect` là cơ chế mạnh; chỉ cấp các đường `internal` phù hợp, xác thực ở backend và tránh mở một đường tải file ngoài ý muốn.

## 11. Bài tập tự kiểm tra

1. Một request `/api/items/9` được backend trả 404 JSON. Với `proxy_intercept_errors off`, client thường nhận gì? Nếu bật `proxy_intercept_errors on` và `error_page 404 = @not_found` thì status, body và các biến log có thể thay đổi ra sao?
2. Với `proxy_next_upstream error timeout http_503;`, backend thứ nhất trả 503 và backend thứ hai trả 200. Hãy dự đoán `$status`, `$upstream_status` và vì sao retry không thể diễn ra khi Nginx đã gửi một phần response client.
3. `proxy_set_header Content-Type application/json;` có sửa `Content-Type` response gửi client không? Chỉ ra directive/cách thiết kế liên quan response và giải thích rủi ro sửa Content-Type không đúng nội dung.
4. Backend trả `Location: http://backend.internal:9000/login`. Hãy đề xuất cách chuyển thành URL public trong Nginx hoặc ứng dụng, rồi giải thích vì sao không nên tạo hai vòng redirect ngược nhau.
5. Vì sao Nginx có thể chuyển response HTTP/1.1 chunked từ backend sang HTTP/2 client mà không chuyển nguyên header `Transfer-Encoding`?
6. Với `proxy_buffering on` và `off`, hãy mô tả khác biệt khi backend tạo response lớn nhưng client đọc chậm. Trường hợp nào có thể tạo file tạm và trường hợp nào giữ kết nối upstream lâu hơn?
7. Tại sao `proxy_read_timeout 30s` không đồng nghĩa toàn bộ request bị cắt sau 30 giây? Nếu backend gửi SSE mỗi 10 giây, hãy giải thích tác động dự kiến.
8. Một endpoint cache public có hai request liên tiếp, lần đầu `MISS`, lần sau `HIT`. Hãy dự đoán dấu hiệu ở `$upstream_addr`, `$upstream_cache_status` và log backend, rồi nêu điều kiện khiến response có `Set-Cookie` không nên được lưu.
9. Backend trả `HTTP 200` nhưng gRPC client báo `grpc-status=7` (PermissionDenied). Vì sao HTTP status và kết quả RPC khác nhau? Bạn cần xem thêm dữ liệu nào?
10. Khi WebSocket nâng cấp thành công qua HTTP/1.1, ý nghĩa của status `101` và header `Upgrade`/`Connection` là gì? Vì sao không thể phân tích dữ liệu sau handshake như body JSON thông thường?
11. Khi backend trả `X-Accel-Redirect: /protected-files/report.pdf`, Nginx có thể xử lý nội bộ ra sao? Vì sao location đích nên có `internal` và backend phải kiểm tra quyền?
12. Một response 200 từ backend tới client mất header HSTS sau khi bổ sung `add_header X-Debug "1" always;` trong location. Hãy kiểm tra nguyên tắc kế thừa `add_header` và đề xuất tổ chức cấu hình nhất quán.
13. Viết `log_format` tối thiểu để so sánh `$status`, `$upstream_status`, `$sent_http_location`, `$upstream_http_location`, `$upstream_response_time` và `$request_time`. Giải thích cách dùng khi client bị chuyển hướng sai hostname.
14. Thiết kế ba location khác nhau cho API JSON, SSE và WebSocket. Phân biệt buffering, timeout, header request lên backend và response metadata cần quan sát. Nêu rõ cơ chế nào thuộc HTTP thông thường và cơ chế nào cần handshake/tunnel.

Khi thực hành, với mỗi request hãy ghi **status cuối**, **status upstream**, **response headers tại client**, **headers từ backend**, **kích thước/định dạng body** và **thời gian xử lý**. Một bảng đối chiếu như vậy giúp tìm được nơi response bị chuyển đổi mà không phải đoán dựa trên mỗi HTTP status.
