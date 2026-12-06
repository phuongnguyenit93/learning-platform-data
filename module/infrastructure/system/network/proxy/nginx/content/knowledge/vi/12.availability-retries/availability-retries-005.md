# Phân biệt lỗi kết nối, lỗi truyền dữ liệu và phản hồi lỗi HTTP

## 1. Bài toán: ba lỗi trông giống nhau từ phía người dùng

Một API chạy sau Nginx thường có đường đi:

~~~mermaid
flowchart LR
    C["Client HTTP/HTTPS"] --> N["Nginx\nreverse proxy"]
    N --> U["upstream API"]
    U --> A["Backend A"]
    U --> B["Backend B"]
~~~

Khi client yêu cầu `GET /api/orders/42`, Nginx có thể gặp ba tình huống khác nhau:

1. **Lỗi kết nối**: không thiết lập được kết nối tới backend, chẳng hạn cổng không lắng nghe, mạng từ chối hoặc kết nối bị timeout.
2. **Lỗi truyền dữ liệu**: đã bắt đầu giao tiếp nhưng gặp lỗi lúc ghi request, chờ/đọc response headers hoặc trong quá trình nhận response body.
3. **Phản hồi lỗi HTTP**: backend hoạt động đủ để **trả một response HTTP hợp lệ**, chẳng hạn `HTTP/1.1 503 Service Unavailable` hay `404 Not Found`.

Ba nhóm lỗi khác nhau về **thời điểm xảy ra**, **tín hiệu mà Nginx nhìn thấy**, **khả năng thử lại** và **phản hồi client nhận được**. Một 502 từ Nginx không chứng minh backend đã trả HTTP 502; ngược lại, một backend trả HTTP 503 không chứng minh kết nối TCP thất bại.

Bài thuộc chương **Khả dụng và thử lại** của mô-đun **NETWORK_PROXY_NGINX**. Người học vận dụng kiến thức này khi cấu hình Nginx làm web server/reverse proxy với virtual host, `location`, `upstream` và cân bằng tải; các kết luận cũng tác động tới TLS/HTTPS, cache, WebSocket, gRPC, giới hạn truy cập/lưu lượng, logging và chẩn đoán dịch vụ.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chỉ ra lỗi phát sinh ở giai đoạn kết nối TCP/TLS, gửi request, nhận HTTP response headers hay stream response body.
2. Phân biệt **Nginx tạo 502/504** với **backend chủ động trả status 4xx/5xx**.
3. Dùng `proxy_next_upstream`, `proxy_next_upstream_tries`, `proxy_next_upstream_timeout` và các timeout một cách có chủ đích.
4. Giải thích tại sao retry có thể hợp lý với một request đọc nhưng nguy hiểm với thao tác ghi có tác dụng phụ.
5. Hiểu mối quan hệ giữa `max_fails`, `fail_timeout`, server `backup`/`down` và passive failure.
6. Đọc `$status`, `$upstream_status`, `$upstream_addr` cùng error log để xác định lỗi gốc.
7. Tái hiện các lỗi bằng bài lab Nginx + Node.js với nhiều trường hợp đối chứng.

## 2. Những giai đoạn Nginx đi qua khi proxy một request

Để phân loại lỗi, cần xác định request đã đi đến đâu:

~~~mermaid
flowchart TD
    A["Client request tới Nginx"] --> B["Chọn server/location"]
    B --> C["Chọn upstream peer"]
    C --> D["Kết nối TCP tới backend"]
    D --> E{"Upstream có TLS?"}
    E -->|"Có"| F["TLS handshake"]
    E -->|"Không"| G["Gửi HTTP request"]
    F --> G
    G --> H["Đợi và đọc response headers"]
    H --> I["Nhận/chuyển response body"]
    I --> J["Hoàn thành response với client"]
    D -. "Không kết nối được" .-> X["Connect error / timeout"]
    F -. "Handshake hỏng" .-> X
    G -. "Gửi thất bại" .-> Y["Send error / timeout"]
    H -. "Timeout, đóng sớm, header lỗi" .-> Z["Read-header error / timeout"]
    H -. "HTTP 4xx / 5xx hợp lệ" .-> W["HTTP error response"]
    I -. "Đứt stream / body idle" .-> V["Body transfer interrupted"]
~~~

Không phải lỗi nào cũng khiến Nginx thử backend khác được. Đặc biệt, Nginx không thể “bắt đầu response mới” với client nếu nó **đã gửi response headers hoặc một phần body** rồi.

### Phân loại theo nơi phát sinh và bằng chứng

| Loại tình huống | Ví dụ | Nginx nhìn thấy | Ý nghĩa |
| --- | --- | --- | --- |
| Kết nối bị từ chối | Backend không lắng nghe cổng | `connect() failed (111: Connection refused)` trên Linux, hoặc mã tương ứng | Chưa có response HTTP từ backend. |
| Kết nối timeout | Firewall drop/đường mạng trục trặc | `upstream timed out ... while connecting to upstream` | Không thiết lập được kết nối trong giới hạn. |
| TLS upstream thất bại | Sai SNI, CA hoặc certificate | `SSL_do_handshake() failed` hoặc lỗi xác minh TLS | Có thể đã mở TCP nhưng chưa có HTTP response hợp lệ. |
| Gửi request thất bại | Socket upstream đóng khi Nginx gửi header/body | Error log trong giai đoạn sending request | Có thể backend đã nhận **một phần** hoặc toàn bộ request. |
| Không nhận response headers | Backend treo hoặc đóng sớm | `upstream timed out ... while reading response header` hoặc `upstream prematurely closed connection` | Không có response HTTP hoàn chỉnh để chuyển tiếp. |
| Response header không hợp lệ | Upstream trả byte không đúng HTTP | `upstream sent invalid header`/tình huống `invalid_header` | Lỗi giao thức upstream, chưa có response HTTP hợp lệ. |
| Response HTTP 503 | Backend trả status line và headers hợp lệ | `$upstream_status` có giá trị 503 | **Phản hồi ứng dụng/gateway**, không nhất thiết là lỗi socket. |
| Ngắt khi đang truyền body | Backend gửi 200 và một phần body rồi reset | Lỗi đọc upstream khi response đang truyền | Client có thể thấy **200 + body bị cắt**. |
| Client tự ngắt | Browser đóng tab, timeout phía client | Nginx có thể log `499` | Không đồng nghĩa upstream gặp lỗi. |

Các dòng error log trên là dạng minh họa thường gặp, không bảo đảm nguyên văn mọi hệ điều hành/Nginx version. Muốn biết nguồn gốc một 502/504 cụ thể, phải xem cả access log và error log.

## 3. Lỗi kết nối: chưa thể trao đổi HTTP với upstream

### 3.1. Connection refused

Ví dụ Nginx được cấu hình:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:4000;
}
~~~

Nhưng không có tiến trình lắng nghe `127.0.0.1:4000`. Hệ điều hành có thể từ chối thao tác kết nối TCP ngay. Nginx thường tạo **502 Bad Gateway** nếu không còn backend khả dụng để thử.

**Tín hiệu điều tra:**

~~~text
connect() failed (111: Connection refused) while connecting to upstream
~~~

Đây là **lỗi kết nối**. Backend không gửi một HTTP status 502; mã 502 mà client thấy thường do Nginx tạo vì không thể giao tiếp hợp lệ với upstream.

Kiểm tra từ **môi trường mạng của Nginx**:

~~~bash
curl -i --connect-timeout 2 http://127.0.0.1:4000/health
sudo ss -ltnp
~~~

Nếu Nginx chạy trong container A còn API chạy trong container B, `127.0.0.1` là loopback của **container A**, không tự trỏ tới B. Dùng service hostname hoặc địa chỉ nội bộ mà container A thật sự truy cập được.

### 3.2. Connect timeout

Nếu mạng không phản hồi SYN hoặc đường đi bị chặn theo kiểu drop, Nginx có thể chờ đến `proxy_connect_timeout`:

~~~nginx
location /api/ {
    proxy_connect_timeout 2s;
    proxy_pass http://10.0.1.11:4000;
}
~~~

`proxy_connect_timeout` giới hạn thời gian **thiết lập kết nối tới upstream**, không phải tổng thời gian xử lý API. Khi hết hạn, Nginx có thể tạo **504 Gateway Timeout** nếu chưa có response và không thể hoặc không còn thử peer khác. Thời gian thực còn phụ thuộc hệ điều hành, giao thức và cách kết nối được thực hiện.

**Phân biệt:**

- **Connection refused:** thường thất bại nhanh do endpoint từ chối kết nối.
- **Connect timeout:** chờ quá thời gian vì không hoàn tất kết nối.
- **DNS resolve failure:** thất bại trong việc tìm địa chỉ backend, xảy ra trước hoặc trong chuẩn bị kết nối; không nên gọi nhầm là “API trả 503”.
- **TLS handshake failure:** socket TCP có thể đã kết nối, nhưng chặng bảo mật tới backend không thành công.

### 3.3. Khi Nginx proxy HTTPS tới backend

~~~nginx
location /api/ {
    proxy_pass https://api.internal.example;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
}
~~~

Ví dụ cần certificate, CA và DNS thực tế, đồng thời `proxy_pass` phải chọn đúng backend. Nếu upstream certificate sai tên hoặc không được tin cậy, việc sửa `proxy_read_timeout` không giải quyết được lỗi gốc.

**HTTPS client → Nginx** và **HTTPS Nginx → backend** là hai chặng khác nhau. Chứng chỉ public của Nginx đúng không chứng minh chứng chỉ backend đúng.

## 4. Lỗi truyền request: Nginx đang gửi dữ liệu tới backend

Lỗi có thể xảy ra sau khi kết nối đã hình thành nhưng trước khi backend hoàn tất việc tiếp nhận request.

Ví dụ client gửi một POST có body lớn:

~~~http
POST /api/upload HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 10485760
~~~

Nginx cần chuyển headers/body tới upstream. Nếu backend đóng socket giữa chừng hoặc ngừng đọc trong một khoảng thời gian dài, Nginx có thể gặp:

- Lỗi khi **sending request to upstream**.
- Timeout của `proxy_send_timeout`.
- Connection reset bởi peer.
- Trường hợp upstream đã nhận body hoặc xử lý một phần trước khi Nginx phát hiện lỗi.

### `proxy_send_timeout` không phải timeout tổng thời gian upload

~~~nginx
location /api/upload {
    proxy_pass http://127.0.0.1:4000;
    proxy_send_timeout 30s;
}
~~~

`proxy_send_timeout` đo khoảng chờ **giữa các lần ghi request liên tiếp tới upstream**. Nó không phải hạn mức “upload không được quá 30 giây”. Nếu upstream liên tục đọc và Nginx tiếp tục ghi thành công, tổng thời gian có thể dài hơn 30 giây.

### Request buffering thay đổi khả năng retry

Nginx thường có thể **đọc và đệm request body** từ client trước khi gửi tới upstream khi `proxy_request_buffering` được bật:

~~~nginx
proxy_request_buffering on;
~~~

Khi đặt:

~~~nginx
proxy_request_buffering off;
~~~

Nginx có thể bắt đầu stream request body sang backend ngay khi nhận từ client. Một khi đã **bắt đầu gửi request body tới một upstream**, khả năng chuyển sang upstream khác bị hạn chế: không thể tùy ý tua lại một stream đã gửi dở.

Ngay cả khi body có thể gửi lại về mặt kỹ thuật, **an toàn nghiệp vụ** là câu chuyện riêng. Backend có thể đã tạo tài nguyên hoặc ghi giao dịch trước lúc kết nối đứt. Vì vậy không nên tự động retry POST/PUT/PATCH chỉ vì “mất kết nối”.

## 5. Lỗi đọc response header: backend chưa trả HTTP hợp lệ

Sau khi Nginx gửi request, nó chờ status line và response headers của upstream.

### 5.1. Backend im lặng quá lâu

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:4000;
    proxy_read_timeout 10s;
}
~~~

Nếu backend không gửi byte phản hồi trong khoảng `proxy_read_timeout`, Nginx có thể ghi:

~~~text
upstream timed out (110: Connection timed out) while reading response header from upstream
~~~

Nếu không retry được hoặc không còn upstream phù hợp, Nginx thường tạo **504 Gateway Timeout** khi chưa gửi headers tới client.

`proxy_read_timeout` không phải thời gian tối đa của toàn bộ request. Nó đo khoảng chờ **giữa các lần đọc liên tiếp từ upstream**. Một stream liên tục có dữ liệu nhỏ có thể kéo dài hàng giờ mà không vượt quá timeout; ngược lại, một API treo khi xử lý trước khi gửi headers có thể hết hạn sau 10 giây.

### 5.2. Backend đóng kết nối trước headers

Backend chấp nhận TCP nhưng crash/close trước khi gửi response HTTP:

~~~text
upstream prematurely closed connection while reading response header from upstream
~~~

Không có một HTTP status hợp lệ từ backend. Nginx thường coi đây là lỗi upstream khi đọc response header; nếu không retry được, client có thể thấy 502. **Không** suy luận rằng ứng dụng đã trả HTTP 502.

### 5.3. Header không hợp lệ

Nếu backend gửi một response không đúng cú pháp HTTP, ví dụ bắt đầu bằng byte của giao thức khác trên cổng mà Nginx tưởng là HTTP, Nginx không thể parse response headers:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:4000;
}
~~~

Các lỗi phổ biến:

- Proxy HTTP tới một cổng backend **đang yêu cầu TLS**.
- Proxy tới cổng của giao thức tùy biến không phải HTTP.
- Backend ghi ra socket dữ liệu không đúng status line/headers.
- Một bộ proxy trung gian gửi chuỗi handshake không tương thích.

Trường hợp này khác **HTTP 500 hợp lệ**: trong HTTP 500 hợp lệ, upstream đã gửi status và headers theo cú pháp HTTP, Nginx có thể hiểu chúng. `invalid_header` trong `proxy_next_upstream` liên quan đến tình huống Nginx không nhận được response header hợp lệ.

## 6. Phản hồi lỗi HTTP: backend có thể vẫn hoạt động bình thường

Một backend có thể chủ động trả:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Retry-After: 30

{"error":"maintenance"}
~~~

Đây là **response HTTP hợp lệ**. Nginx đã kết nối, gửi request và nhận được status code. Nguyên nhân có thể là ứng dụng bảo trì, quota, dependency không ổn định hoặc policy có chủ đích.

Một số ví dụ cần phân biệt:

| Status backend trả | Ý nghĩa điển hình | Có chứng minh backend mất kết nối không? |
| --- | --- | --- |
| `400 Bad Request` | Request không hợp lệ theo API. | Không. |
| `401 Unauthorized` | Thiếu hoặc sai xác thực. | Không. |
| `403 Forbidden` | Không có quyền truy cập. | Không. |
| `404 Not Found` | Không tìm thấy tài nguyên/route. | Không. |
| `429 Too Many Requests` | Giới hạn tần suất theo chính sách. | Không. |
| `500 Internal Server Error` | Ứng dụng không xử lý được request. | Không. |
| `502 Bad Gateway` | Có thể do một gateway nằm phía backend trả lỗi. | Không; cần phân biệt backend trả 502 hay Nginx tự tạo. |
| `503 Service Unavailable` | Dịch vụ tạm không sẵn sàng. | Không. |
| `504 Gateway Timeout` | Một gateway phía upstream có thể đã timeout. | Không; có thể là status hợp lệ từ gateway phía sau. |

**Mã HTTP 5xx không tự đồng nghĩa “đường mạng hỏng”.** Nếu backend trả 503 có `Retry-After`, hành vi ứng dụng và việc quyết định retry cần xét nội dung/hợp đồng đó, không chỉ số 503.

### `$status` khác `$upstream_status`

- `$status`: HTTP status mà Nginx ghi nhận **ở phía client**.
- `$upstream_status`: status gắn với **những lần giao tiếp upstream**, nếu có.
- `$upstream_addr`: những địa chỉ upstream mà Nginx liên hệ.

Ví dụ:

~~~text
status=503 upstream_status=503 upstream_addr=10.0.1.11:4000
~~~

Điều này phù hợp với một upstream trả 503 rồi Nginx chuyển nó về client, nhưng vẫn cần error log, cấu hình và response để kết luận.

~~~text
status=502 upstream_status=502 upstream_addr=10.0.1.11:4000
~~~

**Chưa đủ** để khẳng định backend đã tự gửi status line 502: Nginx có thể ghi nhận một lần upstream thất bại và tạo lỗi tương ứng. Cần đối chiếu error log (ví dụ `connect() failed`), log backend và cấu hình intercept/retry.

### `proxy_intercept_errors` không phải retry

Mặc định Nginx HTTP proxy thường chuyển response error của backend về client nếu không có cấu hình xử lý riêng. Khi dùng:

~~~nginx
proxy_intercept_errors on;
error_page 503 = @maintenance;
~~~

Nginx có thể bắt response 503 từ upstream và xử lý theo `error_page`, ví dụ:

~~~nginx
location @maintenance {
    default_type text/plain;
    return 503 "Temporarily unavailable\n";
}
~~~

Đây là **thay thế cách tạo response tại Nginx**, không phải tự động thử backend khác. `proxy_next_upstream` là cơ chế khác để thử một upstream peer khác khi điều kiện cho phép.

## 7. Bản chất của ba loại timeout thường gặp

Đặt trong HTTP `location`:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;

    proxy_connect_timeout 2s;
    proxy_send_timeout 15s;
    proxy_read_timeout 30s;
}
~~~

| Directive | Giai đoạn | Hết hạn khi nào? | Không có nghĩa là |
| --- | --- | --- | --- |
| `proxy_connect_timeout 2s` | Thiết lập kết nối tới upstream. | Không hoàn tất kết nối trong khoảng cho phép. | Tổng request chỉ được chạy 2 giây. |
| `proxy_send_timeout 15s` | Gửi request tới upstream. | Khoảng cách giữa các lần ghi bị kéo dài quá mức. | Body upload tối đa 15 giây. |
| `proxy_read_timeout 30s` | Đọc response upstream. | Không nhận dữ liệu mới qua một khoảng đọc. | Response phải kết thúc trong 30 giây. |

Ngoài ba timeout này:

- `client_body_timeout` liên quan tới việc Nginx đọc request body **từ client**.
- `send_timeout` liên quan tới việc Nginx **gửi response tới client** khi client không đọc dữ liệu kịp.
- `keepalive_timeout` áp dụng cho kết nối keepalive nhàn rỗi giữa các request; không phải timeout tổng cho một SSE response đang được phát.
- LB/CDN/ingress và backend framework có thể đặt **idle timeout** hoặc **hard deadline** riêng. Một request qua HTTPS public bị cắt sau 60 giây chưa chắc do `proxy_read_timeout` nếu backend vẫn gửi dữ liệu.

Để biết chính xác timeout nào xảy ra, cần ghi nhận **giai đoạn** trong error log, thời điểm byte cuối cùng và các hop trong đường đi.

## 8. proxy_next_upstream: khi nào Nginx được thử peer khác?

Cấu hình ví dụ:

~~~nginx
upstream api_pool {
    server 10.0.1.11:4000;
    server 10.0.1.12:4000;
}

server {
    listen 80;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;

        proxy_connect_timeout 2s;
        proxy_send_timeout 10s;
        proxy_read_timeout 15s;

        proxy_next_upstream error timeout invalid_header http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 5s;
    }
}
~~~

Đây là cấu hình minh họa, phải thay IP bằng backend thật và kiểm thử tính an toàn cho API. Nginx có thể thử server khác khi **điều kiện lỗi khớp**, **còn server phù hợp**, **chưa gửi response tới client** và **các giới hạn retry không ngăn cản**.

### Những điều kiện chính của proxy_next_upstream

| Tham số | Ý nghĩa | Phân loại |
| --- | --- | --- |
| `error` | Lỗi khi kết nối upstream, gửi request hoặc đọc response header. | Lỗi ở cấp kết nối/truyền/headers. |
| `timeout` | Timeout ở các giai đoạn kết nối, gửi request hoặc đọc response header. | Lỗi thời gian chờ trước response hợp lệ. |
| `invalid_header` | Upstream trả response header rỗng/không hợp lệ. | Lỗi giao thức response headers. |
| `http_500` | Upstream trả HTTP 500. | Status HTTP hợp lệ, chỉ retry khi được chỉ định. |
| `http_502` | Upstream trả HTTP 502. | Status HTTP hợp lệ, chỉ retry khi được chỉ định. |
| `http_503` | Upstream trả HTTP 503. | Status HTTP hợp lệ, chỉ retry khi được chỉ định. |
| `http_504` | Upstream trả HTTP 504. | Status HTTP hợp lệ, chỉ retry khi được chỉ định. |
| `http_429` | Upstream trả HTTP 429. | Status HTTP hợp lệ, cần cân nhắc Retry-After/quota. |
| `non_idempotent` | Cho phép retry request không idempotent trong những trường hợp Nginx thông thường hạn chế sau khi đã gửi tới upstream. | Nguy cơ lặp side effect; không bật máy móc. |
| `off` | Vô hiệu hóa việc chuyển request sang peer tiếp theo. | Tắt retry upstream. |

Một lưu ý quan trọng về **tính một lần thử là thất bại** cho passive health: theo HTTP proxy module, `error`, `timeout` và `invalid_header` được xem là lần thử không thành công theo định nghĩa quản lý upstream, kể cả khi không được liệt kê trong `proxy_next_upstream`; một số HTTP status như 500/502/503/504/429 chỉ được tính là thất bại khi có liệt kê tương ứng. `http_403` và `http_404` không được xem là thất bại theo cơ chế đó.

**Điều này không có nghĩa mọi HTTP 500 sẽ được retry mặc định.** Cấu hình mặc định của `proxy_next_upstream` đối với HTTP proxy thường là `error timeout`. Hãy khai báo tường minh các status chỉ khi bạn có lý do vận hành rõ ràng.

### Trường hợp backend trả 503 nhưng Nginx vẫn dùng response 503

Nếu không cấu hình `http_503`, hoặc không còn peer phù hợp, hoặc request đã bắt đầu gửi response tới client, Nginx có thể chuyển 503 về client thay vì thử lại. Một status 503 **không bắt buộc** khiến `backup` được chọn.

### Khi HTTP status phản ánh lỗi ứng dụng có chủ đích

Ví dụ 429 thể hiện quota theo user. Retry 429 sang replica khác có thể:

- Vô hiệu hóa giới hạn nếu quota không được chia sẻ.
- Làm tăng tải toàn cụm.
- Vi phạm tín hiệu `Retry-After` hoặc hợp đồng API.

Vì thế đừng bật `http_429` chỉ để “giảm 429” trong dashboard. Cần hiểu rate limit đang ở Nginx, CDN hay backend, khóa giới hạn và trạng thái dùng chung trước khi quyết định.

## 9. Giới hạn retry: số lần, thời gian và thời điểm response bắt đầu

### `proxy_next_upstream_tries`

~~~nginx
proxy_next_upstream_tries 2;
~~~

Đặt giới hạn số lần thử upstream cho một request, bao gồm cả lần thử ban đầu theo ngữ nghĩa bộ đếm của module. Giá trị 2 **không có nghĩa được thử lần đầu cộng thêm hai lần nữa**. Nếu không có peer khả dụng, số lần thực tế vẫn có thể ít hơn.

### `proxy_next_upstream_timeout`

~~~nginx
proxy_next_upstream_timeout 5s;
~~~

Giới hạn khoảng thời gian dành cho hoạt động chuyển request sang server tiếp theo theo cơ chế proxy, không phải một deadline toàn cục bảo đảm end-to-end request kết thúc đúng sau 5 giây. Các timeout giai đoạn, giới hạn client, retry condition và quá trình gửi response đều ảnh hưởng kết quả.

### Không thể retry sau khi response đã được gửi cho client

Ví dụ backend A gửi:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

part-1
~~~

Sau đó socket của A bị reset trước khi `part-2` được gửi. Khi Nginx đã chuyển status 200 hoặc một phần body cho client, nó **không thể đổi sang backend B rồi phát một response HTTP mới** trong cùng request mà không làm sai giao thức.

Client có thể nhìn thấy status **200 với body bị cắt**, lỗi đọc stream, hoặc response kết thúc bất thường. Nginx có thể ghi lỗi upstream trong error log. Không kỳ vọng mọi sự cố đọc response body sẽ được `proxy_next_upstream error timeout` cứu.

**Với response được buffer**, Nginx có thể chưa gửi ngay mọi byte cho client, nhưng không được suy rộng rằng bất cứ lỗi giữa body nào cũng có thể retry an toàn. Điều kiện retry của proxy HTTP tập trung vào các lỗi trước khi nhận/hoàn tất response headers và việc chưa gửi response tới client; hành vi body bị cắt phụ thuộc module, buffering và thời điểm.

## 10. Tại sao retry GET/HEAD và POST/PATCH khác nhau?

Một request đọc như `GET /products/42` thường **không tạo tác dụng phụ nghiệp vụ** theo hợp đồng HTTP, nên khi connect timeout xảy ra trước response, việc retry sang backend khác có thể hợp lý nếu hai backend cùng dữ liệu.

Ngược lại, `POST /orders` có thể đã ghi một đơn hàng rồi mới lỗi khi gửi response:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend A
    participant B as Backend B
    C->>N: POST /orders
    N->>A: POST /orders
    A->>A: Ghi đơn hàng thành công
    A--xN: Kết nối đứt trước response
    Note over N: Không biết chắc commit đã xảy ra chưa
    N-->>C: Lỗi hoặc kết quả không chắc chắn
    Note over N,B: Retry mù sang B có thể tạo đơn trùng
~~~

Ngay cả GET cũng không được bảo đảm idempotent nếu ứng dụng vi phạm hợp đồng, ví dụ một endpoint GET lại thực hiện thanh toán. Ngược lại, một API POST có **idempotency key**, transaction log và deduplication có thể thiết kế để an toàn hơn khi retry.

### Đừng bật `non_idempotent` tùy tiện

~~~nginx
# Chỉ dùng nếu đã chứng minh an toàn nghiệp vụ và điều kiện vận hành.
proxy_next_upstream error timeout non_idempotent;
~~~

Nginx thông thường hạn chế retry những request không idempotent (ví dụ POST, LOCK, PATCH) khi chúng đã được gửi tới upstream, trừ khi cấu hình cho phép `non_idempotent`. Đây là **hàng rào kỹ thuật**, không bảo đảm mọi tình huống retry an toàn nếu backend đã xử lý một phần.

Các điều cần xác nhận trước retry thao tác ghi:

1. Backend có dùng idempotency key duy nhất cho một nghiệp vụ không?
2. Mọi replica có chung kho deduplication/transaction state không?
3. Client biết xử lý kết quả “không rõ commit” và đối soát trạng thái không?
4. Request body có thể gửi lại đầy đủ không, đặc biệt khi `proxy_request_buffering off`?
5. Retry limit và deadline có ngăn tăng tải dây chuyền khi hệ thống sự cố không?
6. API có đang trả 429/503 với `Retry-After` mà proxy cần tôn trọng không?

**Retry là quyết định nghiệp vụ lẫn kỹ thuật mạng**, không chỉ một directive để “giảm 5xx”.

## 11. Passive health, max_fails, fail_timeout và backup

Một nhóm upstream Nginx có thể có trạng thái lựa chọn server dựa trên lỗi request đã quan sát:

~~~nginx
upstream api_pool {
    zone api_pool 64k;

    server 10.0.1.11:4000 max_fails=2 fail_timeout=15s;
    server 10.0.1.12:4000 max_fails=2 fail_timeout=15s;
    server 10.0.1.13:4000 backup;
}
~~~

- `max_fails=2`: ngưỡng những lần thử không thành công trong khoảng đánh giá của server.
- `fail_timeout=15s`: khoảng dùng để đếm thất bại và khoảng tạm coi server không khả dụng sau khi đạt ngưỡng.
- `backup`: server dự phòng được chọn khi các primary không khả dụng theo cơ chế lựa chọn.
- `zone`: cho phép chia sẻ trạng thái upstream giữa worker theo khả năng của bản Nginx và module.
- `down`: đánh dấu một server không được chọn theo cấu hình, không tự biến mất khi server hồi phục.

Một HTTP 404 từ backend A **không** tự khiến Nginx loại A rồi chuyển C thành active server. Ngược lại, nhiều lỗi connect/read-header được tính là thất bại có thể làm primary bị tạm loại, và backup sau đó mới được dùng.

### Thứ tự suy luận về failover

~~~mermaid
flowchart TD
    A["Request vào nhóm upstream"] --> B["Chọn primary khả dụng"]
    B --> C{"Lần thử có lỗi?"}
    C -->|"Không"| D["Trả response"]
    C -->|"Có"| E{"Điều kiện proxy_next_upstream?"}
    E -->|"Không"| F["Trả lỗi hoặc response hiện có"]
    E -->|"Có"| G{"Có peer khác, chưa gửi client,\ntries/deadline còn, method an toàn?"}
    G -->|"Có"| H["Thử peer tiếp theo"]
    G -->|"Không"| F
    H --> I["Primary khác; backup nếu primary không khả dụng"]
    I --> C
~~~

**Không suy ra** rằng chỉ cần A trả 503 một lần thì Nginx nhất định dùng B hoặc backup C. Cần xét `proxy_next_upstream`, các điều kiện thất bại, passive health, số peer còn lại, request method, buffering và việc response đã gửi cho client hay chưa.

### Trường hợp pool chỉ có một server

Với nhóm upstream chỉ có một server theo cách Nginx đánh giá, `max_fails` và `fail_timeout` có thể không có hiệu lực như khi có nhiều peer để lựa chọn. Vì vậy thử nghiệm passive failure nên dùng một pool có nhiều ứng viên hoặc kiểm tra behavior theo tài liệu phiên bản; không nên kết luận health tracking từ một pool một peer.

## 12. Quan sát lỗi: nên ghi gì trong access log?

Nginx HTTP proxy cung cấp những biến giúp phân biệt lỗi:

~~~nginx
# Trong context http.
log_format upstream_failure_trace
    'host=$host method=$request_method uri="$request_uri" '
    'client_status=$status '
    'upstream_addr="$upstream_addr" upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" response="$upstream_response_time" '
    'total="$request_time"';
~~~

Áp dụng trong server block:

~~~nginx
access_log /var/log/nginx/upstream-failure-trace.log upstream_failure_trace;
error_log /var/log/nginx/upstream-failure-error.log warn;
~~~

| Biến | Diễn giải | Cạm bẫy |
| --- | --- | --- |
| `$status` | Status Nginx trả phía client. | Có thể do Nginx tạo hoặc được upstream chuyển tiếp. |
| `$upstream_status` | Status gắn với các lần thử upstream. | Khi upstream lỗi sớm hoặc có retry, biểu diễn không nhất thiết giống một status line HTTP backend. |
| `$upstream_addr` | Peer thực tế Nginx đã liên hệ. | Có thể chứa nhiều địa chỉ, dấu phân cách theo từng lần thử/nhóm. |
| `$upstream_connect_time` | Thời gian thiết lập kết nối upstream. | Không phải thời gian xử lý toàn request. |
| `$upstream_header_time` | Thời gian cho đến khi nhận response headers từ upstream. | Có thể không có giá trị nếu thất bại trước headers hợp lệ. |
| `$upstream_response_time` | Thời gian xử lý/nhận upstream response theo cách đo của module. | Với SSE/WebSocket/stream dài, có thể lớn mà không đồng nghĩa từng event chậm. |
| `$request_time` | Thời gian vòng đời request tới lúc ghi log. | Bao gồm tác động client chậm, retry, streaming và các chặng khác. |

Khi Nginx thử nhiều upstream cho một request, `$upstream_addr` và các biến `$upstream_*` có thể có **nhiều phần tử**, tương ứng những lần thử. Đừng parse cả chuỗi như một IP đơn hoặc một số duy nhất trong hệ thống metrics.

**Độ phân giải nguồn lỗi cần error log:** access log có `status=502` chưa đủ phân biệt refused, reset, invalid HTTP header và backend trả HTTP 502 hợp lệ. Lỗi như `while connecting to upstream`, `while sending request to upstream` hay `while reading response header from upstream` là bằng chứng giai đoạn quan trọng.

### Phân biệt 499 với lỗi upstream

Nginx có thể log `499` khi **client đóng request trước lúc Nginx hoàn tất response**. Với streaming SSE hoặc người dùng đóng tab, 499 có thể xuất hiện do hành vi bình thường; với API ngắn, 499 có thể phản ánh client timeout. Nó không tự chứng minh backend bị down.

Nếu lỗi ở hướng **Nginx → client**, ví dụ client ngắt hoặc không đọc body, phải kiểm tra log liên quan downstream; không gộp chúng vào lỗi đọc upstream.

## 13. Bài thực hành: bốn tình huống lỗi có thể tái hiện

Lab sau dùng một Nginx ở `127.0.0.1:18080` và một backend Node.js ở `127.0.0.1:19081`. Endpoint riêng trên Node cố tình:

- Trả response `200` bình thường.
- Trả response HTTP `503` hoàn toàn hợp lệ.
- Chậm gửi headers để gây `proxy_read_timeout`.
- Gửi một phần body rồi ngắt hoặc tạm im lặng.

Một port `127.0.0.1:19099` được dành làm **đích từ chối kết nối**: phải đảm bảo **không có dịch vụ đang lắng nghe port này** trước khi chạy lab.

**Đây là mã minh họa trong bài học** để người học thực hiện trên máy test riêng; không tạo thêm tệp trong thư mục module ngoài hai tệp được giao.

### 13.1. Backend Node.js tạo tình huống lỗi

Lưu nội dung sau thành `failure-demo.js` ở một thư mục thực hành:

~~~javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");

  if (url.pathname === "/lab/ok") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("backend-ok\n");
    return;
  }

  if (url.pathname === "/lab/http503") {
    res.writeHead(503, {
      "Content-Type": "text/plain",
      "Retry-After": "15"
    });
    res.end("backend-maintenance\n");
    return;
  }

  if (url.pathname === "/lab/slow-headers") {
    // Không gửi response headers trong 5 giây.
    const timer = setTimeout(() => {
      if (!res.destroyed) {
        res.writeHead(200, { "Content-Type": "text/plain" });
        res.end("headers-were-delayed\n");
      }
    }, 5000);
    res.on("close", () => clearTimeout(timer));
    return;
  }

  if (url.pathname === "/lab/body-idle") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.write("part-1\n");
    // Đã có headers + body; im lặng dài hơn timeout Nginx.
    const timer = setTimeout(() => {
      if (!res.destroyed) res.end("part-2\n");
    }, 5000);
    res.on("close", () => clearTimeout(timer));
    return;
  }

  if (url.pathname === "/lab/body-cut") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.write("partial-response\n");
    // Giả lập upstream reset kết nối khi response đang truyền.
    setTimeout(() => res.destroy(), 300);
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain" });
  res.end("backend-not-found\n");
});

server.listen(19081, "127.0.0.1", () => {
  console.log("Backend on http://127.0.0.1:19081");
});
~~~

Chạy ở một terminal lab:

~~~bash
node failure-demo.js
~~~

**Lưu ý về phiên bản Node.js:** ví dụ dùng `new URL` và module `node:http` trong các bản Node hiện đại; môi trường cũ có thể cần điều chỉnh import. Đây là backend thử nghiệm, không có authentication, rate limit hoặc production hardening.

### 13.2. Nginx lab: cố ý tắt retry để phân loại lỗi

Đặt trong một tệp được Nginx `include` ở ngữ cảnh `http`:

~~~nginx
log_format failure_lab
    'host=$host request="$request" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time" '
    'total="$request_time"';

server {
    listen 127.0.0.1:18080;
    server_name failure.lab.test;

    access_log /var/log/nginx/failure-lab-access.log failure_lab;
    error_log  /var/log/nginx/failure-lab-error.log info;

    location /lab/ {
        proxy_pass http://127.0.0.1:19081;

        # Không che lỗi bằng retry trong thí nghiệm phân loại.
        proxy_next_upstream off;
        proxy_intercept_errors off;

        proxy_connect_timeout 2s;
        proxy_send_timeout 2s;
        proxy_read_timeout 2s;

        # Cho phép quan sát body một phần ngay ở client.
        proxy_buffering off;
        gzip off;
    }

    location /connect-refused/ {
        # Phải kiểm tra cổng 19099 chưa có listener.
        proxy_pass http://127.0.0.1:19099;
        proxy_next_upstream off;
        proxy_connect_timeout 2s;
    }
}
~~~

Các thông số thời gian rất ngắn để quan sát lỗi ở lab, **không phải giá trị production khuyến nghị**. Việc tắt response buffering giúp tái hiện khả năng nhận status 200 rồi bị cắt body, nhưng không thể bảo đảm mỗi thao tác write của ứng dụng tương ứng một TCP packet.

Nếu file đích được include bên trong `http`, không lồng lại một khối `http { ... }`. Cần tránh trùng `listen`/`server_name` và chọn cổng khác nếu lab đang xung đột.

### 13.3. Kiểm tra cú pháp và nạp cấu hình

Với Linux có systemd:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

**Chỉ reload nếu `nginx -t` thành công**; nếu service đang dừng, cần khởi động theo môi trường. Container không dùng systemd cần quy trình reload tương ứng. Kiểm tra Nginx nghe `127.0.0.1:18080`, Node nghe `127.0.0.1:19081` và **không có** listener ở `19099`.

Có thể kiểm tra backend trực tiếp:

~~~bash
curl -i http://127.0.0.1:19081/lab/ok
~~~

### 13.4. Trường hợp A: response thành công

~~~bash
curl -i --resolve failure.lab.test:18080:127.0.0.1 \
  http://failure.lab.test:18080/lab/ok
~~~

Kỳ vọng HTTP 200 và body:

~~~text
backend-ok
~~~

`$upstream_addr` chỉ đến port 19081. Đây là đường đối chứng chứng minh Nginx và backend có thể giao tiếp bình thường.

### 13.5. Trường hợp B: lỗi kết nối

~~~bash
curl -i --resolve failure.lab.test:18080:127.0.0.1 \
  http://failure.lab.test:18080/connect-refused/
~~~

Với port 19099 không có listener, thường nhận **502 Bad Gateway**. Trong error log có thể thấy lỗi `connect() failed`. Backend Node không hề tham gia request này.

**Kết luận:** response 502 là do gateway không kết nối được backend, không phải Node trả HTTP 502.

### 13.6. Trường hợp C: backend trả HTTP 503 hợp lệ

~~~bash
curl -i --resolve failure.lab.test:18080:127.0.0.1 \
  http://failure.lab.test:18080/lab/http503
~~~

Dự kiến client nhận:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 15
Content-Type: text/plain

backend-maintenance
~~~

Nginx chuyển response từ Node vì `proxy_intercept_errors off` và `proxy_next_upstream off`. Đường mạng vẫn có thể hoạt động hoàn toàn bình thường. Trong log, `$upstream_status` có 503; error log không nhất thiết có lỗi kết nối.

**Kết luận:** đây là lỗi ở **tầng HTTP**, có status line hợp lệ từ backend.

### 13.7. Trường hợp D: timeout trước response headers

~~~bash
curl -i --resolve failure.lab.test:18080:127.0.0.1 \
  http://failure.lab.test:18080/lab/slow-headers
~~~

Node cố ý chờ 5 giây mới trả headers, trong khi Nginx `proxy_read_timeout 2s`. Nginx thường trả **504 Gateway Timeout** nếu chưa gửi response client. Error log có thể ghi `upstream timed out ... while reading response header`.

**Kết luận:** đã kết nối tới Node nhưng chưa nhận response headers trước timeout; đây không phải Node chủ động trả HTTP 504.

### 13.8. Trường hợp E: timeout trong response body

~~~bash
curl -i -N --resolve failure.lab.test:18080:127.0.0.1 \
  http://failure.lab.test:18080/lab/body-idle
~~~

Node trả HTTP 200, gửi `part-1` rồi im lặng 5 giây. Nginx đang dùng `proxy_read_timeout 2s`, nên có thể đóng response giữa chừng trước `part-2`.

Bạn có thể quan sát **HTTP 200 và body chưa đầy đủ**, đồng thời curl báo lỗi stream bị cắt tùy HTTP framing và phiên bản. **Không nên kỳ vọng Nginx có thể đổi status 200 thành 504** sau khi đã gửi response headers.

### 13.9. Trường hợp F: upstream đóng socket khi đang truyền body

~~~bash
curl -i -N --resolve failure.lab.test:18080:127.0.0.1 \
  http://failure.lab.test:18080/lab/body-cut
~~~

Node gửi `partial-response` rồi chủ động phá kết nối. Nginx có thể ghi lỗi `upstream prematurely closed connection` trong giai đoạn đọc response body và đóng phía client. Tùy cách flush, client có thể thấy status 200 với body dở dang hoặc lỗi truyền response. Đây là **lỗi sau headers**, không nhất thiết có cơ hội retry.

### 13.10. Đối chiếu kết quả bằng log

~~~bash
sudo tail -n 80 /var/log/nginx/failure-lab-access.log
sudo tail -n 80 /var/log/nginx/failure-lab-error.log
~~~

Bảng kết quả dự kiến:

| Request | Backend có nhận HTTP? | Nguồn lỗi chính | Client có thể thấy |
| --- | --- | --- | --- |
| `/lab/ok` | Có | Không lỗi | 200 với body đầy đủ |
| `/connect-refused/` | Không | Connect refused | 502 do Nginx tạo |
| `/lab/http503` | Có, trả 503 hợp lệ | Phản hồi HTTP backend | 503 cùng body backend |
| `/lab/slow-headers` | Có request; chưa trả headers kịp | Upstream read timeout trước headers | 504 do Nginx tạo |
| `/lab/body-idle` | Có, gửi 200 và một phần body | Upstream read timeout sau headers | 200 rồi stream bị cắt |
| `/lab/body-cut` | Có, gửi 200 và một phần body | Upstream reset/close giữa body | 200 rồi body thiếu hoặc lỗi stream |

**Không coi status của những trường hợp body bị cắt là cố định trên mọi môi trường.** Buffering, client HTTP version, TLS, thời điểm bytes được gửi và cách backend đóng socket có thể thay đổi quan sát. Mục tiêu là phân biệt **giai đoạn lỗi**, không ép một mã status duy nhất.

## 14. Mở rộng lab: thử retry giữa hai backend

Sau khi đã thấy rõ từng lỗi với `proxy_next_upstream off`, bạn có thể thử failover trong **một lab riêng**, dùng thêm backend thứ hai hoạt động bình thường.

Ví dụ nhóm:

~~~nginx
upstream retry_pool {
    server 127.0.0.1:19099 max_fails=1 fail_timeout=10s;
    server 127.0.0.1:19081 max_fails=1 fail_timeout=10s;
}
~~~

Trong một location HTTP:

~~~nginx
location /retry/ {
    proxy_pass http://retry_pool;

    proxy_connect_timeout 1s;
    proxy_read_timeout 2s;
    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;
}
~~~

**Đây là minh họa cơ chế, không cam kết request đầu tiên luôn vào port 19099.** Với round robin, trạng thái upstream và nhiều worker, có request vào Node khỏe ngay. Khi thử đủ request, xem `$upstream_addr`: một dòng có thể cho thấy Nginx đã liên hệ port 19099 rồi thử 19081 nếu điều kiện cho phép.

Lưu ý vì location dùng `proxy_pass` **không có phần URI**, backend sẽ nhận `/retry/...` thay vì tự bỏ prefix. Nếu backend lab chỉ có route `/lab/...`, cần thiết kế URI trước khi khẳng định retry thành công. Để kiểm thử rõ ràng, có thể dùng URI mà Node trả 404 có chủ đích, hoặc cấu hình mapping đúng cách (ví dụ giữ một endpoint chung giữa hai backend) trước khi đánh giá body. Không đánh giá failover chỉ bằng status 200.

### Vì sao log có nhiều giá trị upstream?

Một request có thể thử backend A, thất bại rồi thử backend B. Các biến upstream có thể biểu diễn chuỗi:

~~~text
upstream_addr="127.0.0.1:19099, 127.0.0.1:19081"
upstream_status="502, 200"
~~~

Đây là **dạng minh họa**, không phải giá trị bảo đảm: cách Nginx ghi các lần thử phụ thuộc điểm lỗi và cấu hình. Dùng error log để xác định lần đầu là connect refused hay lỗi khác; status client có thể là 200 nếu retry thành công và response chưa bị gửi đi trước đó.

## 15. Những yếu tố làm retry và phân loại lỗi phức tạp hơn

### 15.1. Virtual host và URI sai

Một request trả 404 có thể đi vào **đúng upstream nhưng sai URI**, ví dụ `proxy_pass` có dấu slash khác dự kiến, `rewrite last/break` chọn location khác hoặc hostname `Host` không đúng. Không gọi mọi 404 là backend không khỏe.

### 15.2. DNS và TLS upstream

Khi `proxy_pass` chứa biến để chọn hostname backend, có thể cần `resolver` runtime. Nếu không có resolver, `nginx -t` vẫn có thể đạt nhưng request trả 502 do không giải được tên. Đây là vấn đề **tìm đích/kết nối**, khác phản hồi HTTP 503 từ ứng dụng.

Với HTTPS upstream, certificate/SNI sai khiến Nginx không có response HTTP hợp lệ từ backend. Đừng chuyển lỗi xác minh certificate thành retry vô hạn sang cùng một đích; phải sửa cấu hình TLS/trust.

### 15.3. Cache có thể che hoàn toàn upstream

Nếu Nginx trả response từ `proxy_cache`, request có thể không kết nối backend ở lần đó. Do vậy HTTP 200 từ cache không chứng minh backend khỏe; một phản hồi lỗi đã được cache theo policy cũng có thể đánh lừa phép thử. Khi debug, ghi `$upstream_cache_status` và kiểm tra bypass policy có kiểm soát.

### 15.4. WebSocket, SSE và gRPC streaming

Với WebSocket hoặc SSE, response/kết nối có thể mở rất lâu. Một lỗi sau khi stream đã bắt đầu thường cần **client reconnect**, không thể sửa bằng cách chuyển server sau khi đã gửi một phần response.

gRPC có cơ chế status, metadata, HTTP/2 và directive `grpc_pass` khác proxy HTTP thông thường. Không suy rộng danh sách điều kiện `proxy_next_upstream` sang `grpc_next_upstream` mà không kiểm tra module/version và hợp đồng retry gRPC. Việc client thấy HTTP 200 ở gRPC cũng chưa đồng nghĩa RPC thành công; cần xét gRPC status.

### 15.5. Rate limiting và các lỗi do Nginx tự tạo

HTTP 429 có thể do `limit_req` tại Nginx hoặc do backend trả. HTTP 403 có thể do Nginx `deny` hoặc backend từ chối. Để phân biệt, xem `$upstream_addr`/`$upstream_status` và cấu hình access control.

Không retry sang backend khác khi lỗi thực sự do quota/người dùng bị từ chối tại tầng Nginx; request có thể **chưa đi tới upstream nào**.

## 16. Bảng chẩn đoán theo triệu chứng

| Triệu chứng | Giả thuyết ưu tiên | Phép kiểm chứng |
| --- | --- | --- |
| 502 tức thì, error log có `connect() failed` | Backend không lắng nghe, sai port/namespace, mạng từ chối | `ss`/`curl` từ nơi Nginx chạy; IP/cổng trong `$upstream_addr`. |
| 504 sau vài giây, log `while connecting` | Connect timeout | `proxy_connect_timeout`, firewall, route, TCP SYN. |
| 504 sau khi backend nhận request, log `while reading response header` | Backend quá chậm trước response headers | `proxy_read_timeout`, trace xử lý backend, queue/dependency. |
| 502, log `upstream prematurely closed` trước headers | Backend crash/close hoặc protocol mismatch | Backend log, reverse proxy chain, HTTP/TLS port. |
| 502, log `invalid header` | Upstream không trả HTTP header hợp lệ | Protocol, status line, cổng TLS/gRPC khác HTTP. |
| Client nhận 503 với `Retry-After` và body JSON | Backend có thể cố tình trả 503 | `$upstream_status`, app log, policy bảo trì. |
| Client nhận 502 nhưng backend log không có status 502 | Nginx hoặc gateway khác có thể tạo 502 | Error log và chuỗi proxy ở từng hop. |
| Client nhận 200 nhưng JSON/tệp thiếu cuối | Upstream đứt giữa body, không thể thay status đã gửi | `curl -N`, body length, upstream error log. |
| Một request log nhiều upstream_addr | Nginx retry trong cùng request | `proxy_next_upstream`, tries, status từng lần thử. |
| POST có thể đã tạo dữ liệu dù client nhận 502 | Kết quả commit không chắc chắn khi kết nối đứt | Transaction log, idempotency key, kiểm tra resource. |
| Client đóng kết nối, Nginx log 499 | Client abort/timeout phía client | Request duration, browser/LB log, không tự kết luận lỗi upstream. |
| 404 chỉ với một prefix | URI rewriting/proxy_pass mapping sai | `nginx -T`, `$uri`, URI backend nhận được. |
| Lỗi chỉ khi dùng HTTPS upstream | SNI/CA/cert hoặc cổng TLS sai | `proxy_ssl_*`, backend cert, TLS error log. |
| Retry vẫn không thành công | Không còn peer, request đã gửi, body không phát lại được, hoặc quá tries/deadline | Kiểm tra method, body buffering, headers sent, limits. |
| Backend khỏe nhưng frontend trả 429 | Có thể bị `limit_req` ở Nginx | Kiểm tra log Nginx, policy và dấu hiệu upstream không được gọi. |

## 17. Quy trình vận hành an toàn

Trước khi bật retry trong production, lập bảng quyết định tối thiểu:

| Loại lỗi | Có thể retry? | Điều kiện quan trọng |
| --- | --- | --- |
| Connect refused, request chưa tới backend | Thường có thể đối với request đọc nếu còn peer khác | Giới hạn tries/deadline, không tạo retry storm. |
| Connect timeout | Có thể, tùy deadline và method | Có thể nhiều peer đều gặp lỗi mạng chung. |
| Gửi request thất bại | Thận trọng | Backend có thể đã nhận một phần hoặc toàn bộ request. |
| Timeout khi chờ headers | Có thể nếu response chưa gửi client và điều kiện retry cho phép | Backend có thể đã thực thi side effect. |
| Invalid response header | Có thể theo policy | Sửa protocol mismatch; retry mù có thể lặp vô ích. |
| HTTP 503 hợp lệ | Chỉ khi policy đã xác định | Xem `Retry-After`, capacity, khả năng backend khác. |
| HTTP 429 hợp lệ | Thường không retry mù | Quota, chia sẻ giới hạn giữa replica. |
| HTTP 400/401/403/404 | Thường không retry | Lỗi request, quyền hoặc tài nguyên; không phải server chết. |
| Body đã gửi một phần cho client | Không thể tạo response thay thế liền mạch trong request đó | Client reconnect/resume, range, replay hoặc cấp ứng dụng. |

### Checklist triển khai

1. **Xác định phương thức**: GET/HEAD, POST/PUT/PATCH hay streaming; có idempotency/replay không?
2. **Phân biệt status nguồn**: Nginx tự tạo hay backend trả HTTP status hợp lệ?
3. **Chọn lỗi retry**: `error`, `timeout`, `invalid_header` và những status cụ thể thật sự có ý nghĩa cho hệ thống.
4. **Giới hạn số lần và thời gian**: thiết lập `proxy_next_upstream_tries`, `proxy_next_upstream_timeout` phù hợp SLO.
5. **Xem capacity**: retry làm tăng traffic vào những peer đang còn sống; không dùng retry để bù cho một cụm đã quá tải.
6. **Chuẩn hóa timeout**: cân đối connect/send/read timeout cùng LB/CDN và deadline của client.
7. **Kiểm thử từng giai đoạn**: refused, timeout headers, 503 hợp lệ, đứt body và client abort.
8. **Quan sát bằng log**: ghi `$status`, `$upstream_addr`, `$upstream_status`, thời gian và error log.
9. **Kiểm tra reload/rollback**: chạy `nginx -t` trước khi reload, triển khai theo từng bước và có cách trở về cấu hình cũ.
10. **Đảm bảo dữ liệu**: dùng idempotency, transaction audit và chiến lược resume cho stream dài khi cần.

~~~mermaid
flowchart TD
    A["Phát hiện lỗi / status khác mong đợi"] --> B{"Có response HTTP hợp lệ\nthực sự từ backend?"}
    B -->|"Không"| C["Xác định connect / send / read-header / body"]
    B -->|"Có"| D["Đọc status, body và hợp đồng API"]
    C --> E{"Response đã gửi cho client?"}
    E -->|"Có"| F["Không retry liền mạch\nChuyển sang reconnect/resume"]
    E -->|"Chưa"| G["Đánh giá method, request body,\npeer khác và retry limits"]
    D --> H{"Status được policy cho retry?"}
    H -->|"Không"| I["Trả response / xử lý tại ứng dụng"]
    H -->|"Có"| G
    G --> J{"An toàn và đủ điều kiện?"}
    J -->|"Có"| K["Thử peer tiếp theo có giới hạn"]
    J -->|"Không"| I
~~~

## 18. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Nginx trả 502 vì `connect() failed (111: Connection refused)`. Backend có nhất thiết đã gửi HTTP status 502 không?

**Câu 2.** Nginx nhận HTTP 503 hợp lệ và body JSON từ backend. Đây là lỗi kết nối hay phản hồi HTTP?

**Câu 3.** `proxy_connect_timeout`, `proxy_send_timeout` và `proxy_read_timeout` khác nhau về giai đoạn nào?

**Câu 4.** `proxy_read_timeout 30s` có buộc một SSE stream đang phát heartbeat mỗi 10 giây đóng sau đúng 30 giây không?

**Câu 5.** Một backend gửi 200 + một phần body rồi reset. Vì sao `proxy_next_upstream` không thể luôn cứu response đó?

**Câu 6.** `proxy_next_upstream error timeout;` có tự retry mọi HTTP 500/503 không?

**Câu 7.** Khi nào `http_503` có thể trở thành một lý do retry và được tính là thất bại theo HTTP proxy module?

**Câu 8.** Vì sao 404 và 403 không nên dùng làm tín hiệu mặc định rằng upstream đã hỏng?

**Câu 9.** `proxy_intercept_errors on` cùng `error_page` có giống `proxy_next_upstream` không?

**Câu 10.** `proxy_next_upstream_tries 2` nghĩa là tối đa hai lần thử tổng cộng hay “một lần gốc + hai lần retry”?

**Câu 11.** Vì sao `proxy_request_buffering off` có thể hạn chế khả năng retry một request upload?

**Câu 12.** Với POST tạo đơn hàng, backend có thể đã ghi dữ liệu rồi mất kết nối trước response. Hành động retry mù có nguy cơ gì?

**Câu 13.** Một dòng log có `status=502` và `upstream_status=502`. Có đủ kết luận backend chủ động trả status line 502 không?

**Câu 14.** Nginx log `499` trong khi người dùng đóng tab SSE. Đây có nhất thiết là lỗi upstream không?

**Câu 15.** Một cụm có A/B primary và C backup. A trả một HTTP 404 hợp lệ. Điều đó có buộc Nginx chuyển sang C không?

**Câu 16.** Trong lab, vì sao `/lab/slow-headers` thường dẫn đến 504 còn `/lab/body-idle` có thể cho 200 với body bị cắt?

**Câu 17.** Trong hệ thống có TLS upstream, vì sao một lỗi xác minh certificate không nên được sửa bằng cách tăng timeout đọc HTTP?

**Câu 18.** Khi HTTP 200 được trả từ proxy cache, có thể kết luận backend đang khỏe không?

### Đáp án tham khảo

1. **Không.** 502 do Nginx tạo vì TCP connect thất bại, chưa nhận status HTTP từ backend.
2. Là **response HTTP hợp lệ**; có thể do ứng dụng bảo trì hoặc policy, không phải mặc định là lỗi socket.
3. Connect: thiết lập kết nối; send: ghi request tới upstream; read: đọc response từ upstream giữa các lần đọc.
4. **Không.** `proxy_read_timeout` thường là khoảng im lặng giữa lần đọc, không phải tuổi thọ stream.
5. Vì headers/body đã đi tới client; Nginx không thể phát một response HTTP mới không gián đoạn trên cùng request.
6. **Không.** `error`/`timeout` liên quan lỗi truyền/headers; status 500/503 cần cấu hình điều kiện cụ thể nếu muốn retry.
7. Khi được liệt kê trong `proxy_next_upstream` và những điều kiện retry khác còn cho phép; backend trả 503 hợp lệ không tự khiến retry mặc định.
8. Chúng có thể là tài nguyên không tồn tại hoặc thiếu quyền, không phải backend chết.
9. Không. `error_page` điều khiển response/nhánh xử lý lỗi; `proxy_next_upstream` thử một upstream peer khác.
10. Tối đa **hai lần thử upstream** trong giới hạn tương ứng, không phải ba.
11. Body đã truyền một phần tới upstream không thể tự tua lại tùy ý cho peer khác.
12. Tạo đơn hàng trùng hoặc tác dụng phụ lặp; cần idempotency key, transaction audit và policy hợp lệ.
13. Không. Phải đối chiếu error log và log backend để biết 502 được upstream gửi hay Nginx tạo.
14. Không. `499` có thể là client chủ động đóng kết nối trước khi response kết thúc.
15. Không. HTTP 404 không tự chứng minh primary không khả dụng.
16. Trường hợp đầu chưa có response headers nên Nginx có thể tạo 504; trường hợp sau đã gửi 200, không thể đổi status để báo timeout mới.
17. Đây là lỗi trong TLS handshake/xác minh peer, xảy ra trước khi nhận HTTP response hợp lệ; phải sửa SNI, CA, certificate hoặc tên backend.
18. Không. Cache HIT có thể bỏ qua upstream hoàn toàn; cần quan sát `$upstream_cache_status` và kiểm tra backend trực tiếp khi cần.

**Kết luận:** khi Nginx proxy thất bại, đừng bắt đầu bằng câu hỏi “có nên retry 502 không?”. Hãy phân loại **đã kết nối được chưa → đã gửi request đến đâu → đã nhận response headers hợp lệ chưa → backend trả HTTP status gì → response đã gửi cho client chưa → retry có an toàn cho method/body và còn peer phù hợp không**. Chính phân loại theo giai đoạn này giúp chọn timeout, retry, passive health và phương án phục hồi phù hợp mà không che lỗi ứng dụng hoặc tạo tác dụng phụ trùng lặp.
