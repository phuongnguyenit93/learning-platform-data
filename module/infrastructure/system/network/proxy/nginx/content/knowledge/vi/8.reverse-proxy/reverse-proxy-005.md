# Những thay đổi cần kiểm tra khi proxy_pass chứa biến

## 1. Vì sao thêm biến vào proxy_pass có thể thay đổi hành vi?

Một reverse proxy Nginx thường bắt đầu với cấu hình cố định:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:4000/;
}
~~~

Với prefix location thông thường, đoạn này gửi request `/api/users?q=1` tới backend thành `/users?q=1`: phần URI `/` trong `proxy_pass` thay thế tiền tố `/api/`. Khi triển khai nhiều dịch vụ, người quản trị có thể muốn chọn backend theo hostname hoặc một điều kiện đã kiểm soát:

~~~nginx
set $origin "http://127.0.0.1:4000";

location /api/ {
    proxy_pass $origin/;
}
~~~

Nhìn qua, cấu hình mới chỉ thay địa chỉ tĩnh bằng một biến. Nhưng **khi `proxy_pass` có biến và đồng thời chỉ định một URI, Nginx sử dụng URI đó theo giá trị đã tạo, thay vì tự thay tiền tố location như trường hợp tĩnh**. Ví dụ thứ hai có thể gửi `/` tới backend thay vì `/users?q=1`.

Đây mới chỉ là một trong nhiều khác biệt. Nếu biến chứa **hostname**, Nginx có thể cần DNS resolver ở runtime; nếu chứa **backend URL lấy từ client**, nguy cơ SSRF/open proxy xuất hiện; nếu chuyển từ `http` sang `https`, cần kiểm tra SNI và xác minh chứng chỉ của upstream.

Bài học thuộc chương **Reverse proxy** trong mô-đun **NETWORK_PROXY_NGINX**, hướng tới việc vận hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; nội dung liên quan đến cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán backend cũng được kết nối khi cần.

**Mục tiêu:** Sau khi học, bạn có thể:

1. Dự đoán chính xác URI backend nhận khi `proxy_pass` tĩnh hoặc có biến.
2. Phân biệt `$request_uri`, `$uri`, `$is_args` và `$args` khi có rewrite.
3. Xác định khi nào cần `resolver` và khi nào tên đích trỏ tới named upstream.
4. Kiểm tra HTTP Host, TLS SNI, certificate upstream, redirect và cache khi chọn backend động.
5. Thiết kế allowlist để không cho client tự đặt hostname/IP/port đích.
6. Thử các nhánh bằng Nginx mock backend, `curl` và access/error log.

## 2. Ba bước chọn route trước khi Nginx nói chuyện với backend

~~~mermaid
flowchart TD
    A["Client GET /api/users?q=1"] --> B["Virtual server theo listen và Host/SNI"]
    B --> C["location /api/"]
    C --> D["Đánh giá biểu thức proxy_pass"]
    D --> E{"Có biến?"}
    E -->|"Không"| F["Quy tắc URI tĩnh\nvà thay tiền tố nếu áp dụng"]
    E -->|"Có"| G["Tính scheme, host:port,\nvà phần URI được chỉ định"]
    G --> H["Chọn upstream group,\nIP literal hoặc DNS runtime"]
    F --> I["HTTP/TLS tới backend"]
    H --> I
    I --> J["Response Nginx trả client"]
~~~

Có hai chặng cần phân biệt: **client → Nginx** và **Nginx → upstream**. Tên miền dùng để tìm virtual host phía Nginx không mặc nhiên giống hostname mà Nginx dùng khi kết nối backend.

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| `listen` và `server_name` | Chọn virtual server nhận request. | `api.example.test:443` |
| `location` | Xử lý URI trong server đã chọn. | `location /api/` |
| `proxy_pass` | Chọn giao thức, upstream và cách tạo URI backend. | `http://127.0.0.1:4000` |
| `proxy_set_header Host` | Quyết định HTTP Host backend sẽ nhìn thấy. | `$host` hoặc tên backend |
| `proxy_ssl_name`, `proxy_ssl_server_name` | Tên và SNI cho chặng TLS tới upstream. | `api.internal.example` |
| `resolver` | Phân giải hostname động khi cần. | DNS nội bộ đáng tin cậy |

Một `proxy_pass` dùng biến không phải external redirect; trình duyệt không tự nhận HTTP 301/302 hoặc đổi URL. Nginx vẫn tiếp nhận request và chủ động kết nối tới backend.

## 3. Quy tắc URI tĩnh làm mốc so sánh

Xét hai cấu hình thay thế nhau trong một prefix location:

~~~nginx
# Cách A: proxy_pass có phần URI "/".
location /api/ {
    proxy_pass http://127.0.0.1:4000/;
}
~~~

~~~nginx
# Cách B: proxy_pass không có phần URI.
location /api/ {
    proxy_pass http://127.0.0.1:4000;
}
~~~

Trong trường hợp URI không bị rewrite trước đó, kết quả thường là:

| Request | Cách A: có URI `/` | Cách B: không có URI |
| --- | --- | --- |
| `/api/users` | `/users` | `/api/users` |
| `/api/v1/items?id=4` | `/v1/items?id=4` | `/api/v1/items?id=4` |
| `/api/health` | `/health` | `/api/health` |

Với `proxy_pass` tĩnh **có URI**, Nginx có thể biết đoạn tiền tố tương ứng với location và thay nó bằng URI trong `proxy_pass`. Với dạng **không có URI**, request URI thường được chuyển như client gửi nếu request chưa bị rewrite; nếu URI đã đổi bởi rewrite hoặc một internal redirect, Nginx có thể gửi URI hiện tại theo quy tắc tương ứng.

Đặc biệt, một `rewrite ... break` trong chính location có thể thay URI mà không chọn lại location; khi đó phép thay tiền tố của `proxy_pass` tĩnh có URI cũng có quy tắc riêng. Vì thế hãy luôn đọc **cả rewrite và proxy_pass**.

## 4. Ma trận: proxy_pass chứa biến và dấu slash

Giả sử:

~~~nginx
set $origin "http://127.0.0.1:4000";
~~~

Với request `GET /api/users?q=1` trong `location /api/`, chưa có rewrite và backend hoạt động, so sánh các phương án:

| Cấu hình | URI backend dự kiến | Giải thích |
| --- | --- | --- |
| `proxy_pass http://127.0.0.1:4000/;` | `/users?q=1` | Cấu hình **tĩnh**, thay tiền tố `/api/`. |
| `proxy_pass $origin;` | `/api/users?q=1` | Có biến nhưng **không chỉ định URI mới**. |
| `proxy_pass $origin/;` | `/` | Có biến và URI `/` được cung cấp nguyên vẹn. |
| `proxy_pass $origin$request_uri;` | `/api/users?q=1` | URI được tạo từ request gốc. |
| `proxy_pass $origin$uri$is_args$args;` | `/api/users?q=1` | URI được tạo từ giá trị hiện tại. |

Điểm cần đặc biệt nhớ: với **`proxy_pass` có biến**, khi có phần URI trong đích, Nginx chuyển URI được tạo **theo đúng biểu thức đó**, không tự động thay tiền tố `/api/` như trường hợp `proxy_pass` tĩnh. Do vậy việc thay một dòng từ:

~~~nginx
proxy_pass http://127.0.0.1:4000/;
~~~

thành:

~~~nginx
proxy_pass $origin/;
~~~

là **một thay đổi hành vi**, không chỉ một thay đổi cách viết. Nếu backend đòi `/users` mà nhận `/`, bạn có thể thấy HTTP 404, trang gốc hoặc một redirect ngoài ý muốn.

Khi chọn cách dùng biến, nên viết **hợp đồng URI** thành ví dụ cụ thể: “client gửi `/api/users?q=1`, backend phải nhận gì?”. Sau đó mới chọn `$request_uri`, `$uri$is_args$args` hoặc đường dẫn được dựng có chủ đích.

### Lưu ý về cách hiểu “phần URI”

Trong URL `http://127.0.0.1:4000/`, dấu slash cuối là phần URI `/`. Trong `http://127.0.0.1:4000`, không có phần URI được nêu rõ. Nếu biến `$origin` vốn đã chứa một đường dẫn, việc nối thêm `/` hoặc `$request_uri` có thể tạo URI sai; phải kiểm tra toàn bộ chuỗi sau khi nội suy biến.

## 5. Chọn giữa $request_uri và $uri$is_args$args

Hai biến URI thường bị nhầm lẫn:

- `$request_uri`: URI gốc của client, thường **bao gồm query string** và giữ cách biểu diễn của request gốc.
- `$uri`: URI **hiện tại**, đã chuẩn hóa, không chứa query; có thể đổi bởi `rewrite` hoặc internal redirect.
- `$args`: query string hiện tại, có thể bị rewrite thay đổi.
- `$is_args`: `?` khi query hiện tại không rỗng, ngược lại là chuỗi rỗng.

Giả sử request gốc:

~~~http
GET /legacy/users?lang=vi HTTP/1.1
Host: api.example.test
~~~

Location sau dùng rewrite:

~~~nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /v2/$1 break;

    # Chọn một phương án proxy dưới đây.
}
~~~

Trong trường hợp này:

~~~text
$request_uri  = /legacy/users?lang=vi
$uri          = /v2/users
$args         = lang=vi
$is_args$args = ?lang=vi
~~~

Hai phương án cho kết quả khác:

~~~nginx
# Backend sẽ nhận URI gốc.
proxy_pass $origin$request_uri;
~~~

~~~nginx
# Backend sẽ nhận URI hiện tại sau rewrite.
proxy_pass $origin$uri$is_args$args;
~~~

Bảng quyết định:

| Mong muốn | Cách tiếp cận |
| --- | --- |
| Giữ request path + query nguyên gốc | Cân nhắc `$request_uri`. |
| Gửi URI đã thay đổi bởi `rewrite` | Cân nhắc `$uri$is_args$args`. |
| Gửi một endpoint cố định | Xây dựng URI cụ thể, ví dụ `/health`. |
| Bỏ tiền tố đơn giản trong prefix location | Cân nhắc `proxy_pass` **tĩnh** có phần URI, tránh thêm rewrite thừa. |

Nếu dùng `proxy_pass $origin;` **không có phần URI**, Nginx áp dụng quy tắc của proxy đối với URI gốc hoặc URI hiện tại đã thay đổi tùy ngữ cảnh; đừng tự kết luận nó luôn giống `$request_uri`.

Vì `$uri` đã được chuẩn hóa, nó có thể khác `$request_uri` ở trường hợp percent-encoding, đường dẫn chứa dấu slash hoặc dấu chấm. Với URL có chữ ký, API nhạy cảm với encoding hoặc chính sách kiểm soát truy cập, hãy thử riêng những biến thể này, không chỉ path ASCII đơn giản.

### Khi rewrite thay đổi query

Một replacement của `rewrite` có thể thêm query, nối query cũ hoặc chặn việc nối bằng dấu `?` cuối. Vì vậy `$args` cũng có thể đổi. Khi gửi `$uri$is_args$args`, backend nhận query **hiện tại**; khi gửi `$request_uri`, backend nhận query **gốc**. Đây có thể là khác biệt quan trọng đối với phân trang, lọc dữ liệu hoặc ký request.

## 6. DNS runtime: nginx -t thành công chưa chắc request thành công

Biến có thể tạo hostname backend mà Nginx chỉ biết **khi request đang được xử lý**:

~~~nginx
set $backend_host "api.service.internal";

location / {
    proxy_pass http://$backend_host$request_uri;
}
~~~

Nếu giá trị host không phải IP literal và không khớp tên một nhóm `upstream` đã được khai báo, Nginx thông thường cần **`resolver` để phân giải tên động**. Không có resolver phù hợp, cấu hình có thể vượt qua `nginx -t` nhưng khi chạy request lại trả **502 Bad Gateway**, error log ghi thông báo như `no resolver defined to resolve ...`.

Ví dụ có DNS trong môi trường nội bộ:

~~~nginx
http {
    # Thay 10.0.0.53 bằng địa chỉ DNS thật của môi trường.
    resolver 10.0.0.53 valid=30s;
    resolver_timeout 2s;

    server {
        listen 8080;
        server_name api.example.test;

        location / {
            set $backend_host "api.service.internal";
            proxy_set_header Host $backend_host;
            proxy_pass http://$backend_host$request_uri;
        }
    }
}
~~~

`10.0.0.53` **chỉ minh họa**; nếu DNS đó không tồn tại/không truy cập được, request vẫn thất bại. `valid=30s` thay đổi thời hạn Nginx xem kết quả DNS còn hợp lệ; `resolver_timeout` giới hạn thời gian chờ phân giải. Việc truy vấn DNS có thể được cache, nên không nhất thiết mọi request đều tra DNS lại.

Trong một Docker network hỗ trợ DNS nhúng, `127.0.0.11` thường được dùng:

~~~nginx
resolver 127.0.0.11 valid=10s;
~~~

Không áp dụng máy móc địa chỉ này lên host Linux, VM hoặc mọi Kubernetes pod/container: DNS thật của môi trường có thể khác.

### Ba loại đích khác nhau

| Biến tạo ra | DNS runtime để tìm chính giá trị đó? | Lưu ý |
| --- | --- | --- |
| `127.0.0.1:4000` | Không; IP literal. | Loopback thuộc namespace mạng của Nginx. |
| `api_pool`, có khai báo `upstream api_pool { ... }` | Không cần DNS runtime để giải quyết **tên group**. | Các server bên trong group có quy tắc riêng. |
| `api.service.internal`, không phải group đã khai báo | Thường cần resolver của Nginx. | DNS A/AAAA, TTL, egress và reachability. |

Một nhóm upstream có thể được khai báo:

~~~nginx
upstream api_pool {
    server 127.0.0.1:4000;
    server 127.0.0.1:4001;
}
~~~

Nếu biến có giá trị `api_pool`:

~~~nginx
set $pool "api_pool";
proxy_pass http://$pool$request_uri;
~~~

Nginx có thể sử dụng nhóm được định nghĩa này thay vì tra DNS cho tên group. Nhóm `upstream` mang theo những khả năng như round robin, giới hạn, fail behavior hoặc keepalive theo cấu hình của nó. Một biến tạo ra hostname tùy ý **không tự trở thành nhóm cân bằng tải hoặc health-check**.

### Những điều phải thử khi hostname động

1. Host động có record DNS thật và resolver Nginx gọi được không?
2. IP đã phân giải có reachable từ **Nginx**, không chỉ từ máy người quản trị?
3. Có record AAAA nhưng mạng IPv6 không dùng được không?
4. DNS đổi IP có được Nginx cập nhật theo thời hạn cache mong muốn không?
5. Khi DNS timeout hoặc kết nối thất bại, log và HTTP status có đủ để chẩn đoán không?

`nginx -t` kiểm tra cấu hình, không chứng minh mọi nhánh `map` hoặc hostname chỉ xuất hiện ở runtime đều hợp lệ và reachable.

## 7. HTTP Host và TLS tới backend là hai vấn đề riêng

Giả sử client yêu cầu `https://api.example.com`, Nginx proxy đến `https://api.service.internal`.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant B as Backend
    C->>N: HTTPS, SNI api.example.com
    Note over C,N: TLS đầu vào
    N->>B: HTTPS, backend host api.service.internal
    Note over N,B: TLS đầu ra và HTTP Host riêng
    B-->>N: HTTP response trong TLS
    N-->>C: HTTPS response
~~~

Nginx có thể đặt HTTP Host upstream theo `$proxy_host` khi không ghi đè; vì thế Host backend thấy có thể không giống Host client gửi. Quyết định có chủ đích:

~~~nginx
# Backend nhận biết hostname công khai:
proxy_set_header Host $host;
~~~

hoặc:

~~~nginx
# Backend cần hostname nội bộ:
proxy_set_header Host api.service.internal;
~~~

Header Host không phải TLS SNI. Với `https://` tới upstream, cần xem:

~~~nginx
set $backend_host "api.service.internal";

proxy_pass https://$backend_host$request_uri;
proxy_ssl_server_name on;
proxy_ssl_name $backend_host;
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
proxy_set_header Host $backend_host;
~~~

Ví dụ chỉ mô tả các directive tại context phù hợp; phải bổ sung resolver khi cần, cung cấp CA file/certificate thật và xác nhận backend chạy HTTPS đúng cổng. `proxy_ssl_server_name on;` bật gửi SNI; `proxy_ssl_name` xác định tên dùng cho TLS upstream; `proxy_ssl_verify on;` yêu cầu kiểm tra chứng chỉ dựa trên hệ thống trust được khai báo.

**Không nhầm:** `ssl_certificate`/`ssl_certificate_key` của virtual host phía client là một chuyện; `proxy_ssl_*` cho kết nối tới backend là chuyện khác. Chuyển `proxy_pass` từ HTTP sang HTTPS không tự đảm bảo backend certificate được xác minh đúng và hostname/SNI phù hợp.

Nếu đích được chọn động theo request, cần bảo đảm **mỗi** hostname trong allowlist có certificate hợp lệ và chính sách Host/SNI thích hợp.

## 8. Bảo mật: không để client tự chọn URL đích

Một lỗi nghiêm trọng là lấy URL query hoặc Host do client gửi làm upstream:

~~~nginx
# KHÔNG áp dụng cho proxy public.
location /fetch {
    proxy_pass $arg_url;
}
~~~

hoặc:

~~~nginx
# KHÔNG dùng Host client như nguồn tin cậy để tự chọn backend.
proxy_pass http://$http_host;
~~~

Cấu hình như vậy có thể biến Nginx thành **open proxy** hoặc điểm phát sinh **SSRF (server-side request forgery)**: người ngoài thúc đẩy Nginx kết nối tới IP loopback, dịch vụ nội bộ, địa chỉ metadata hoặc một hostname/port không được phép. Việc Nginx kiểm tra cú pháp Host không có nghĩa Host là thông tin đáng tin cậy để quyết định đích mạng.

### Chọn đích từ allowlist bằng map

Định nghĩa trong `http`:

~~~nginx
map $host $selected_origin {
    default          "";
    app.example.test "http://127.0.0.1:3000";
    api.example.test "http://127.0.0.1:4000";
}
~~~

Áp dụng trong một server block lab:

~~~nginx
server {
    listen 127.0.0.1:8080 default_server;
    server_name app.example.test api.example.test;

    # Trong ví dụ này, if chỉ dùng return tại server context.
    if ($selected_origin = "") {
        return 421;
    }

    location / {
        proxy_set_header Host $host;
        proxy_pass $selected_origin$request_uri;
    }
}
~~~

`map` chỉ trả về hai URL được quản trị viên xác định; mọi Host khác sẽ nhận 421 thay vì được dùng để truy vấn DNS tùy ý. Nếu không có nhu cầu định tuyến động, dùng hai server block với `proxy_pass` tĩnh thường đơn giản và dễ kiểm toán hơn.

Ngoài allowlist, hãy kiểm soát **scheme, cổng, mạng đích, outbound firewall và độ tin cậy của DNS**. Một hostname đã được cho phép vẫn có rủi ro nếu bản ghi DNS bị thao túng để trỏ sang mạng nội bộ nhạy cảm. Không chuyển Authorization, cookie hoặc token tới backend không đáng tin.

## 9. Redirect, cache, keepalive và giao thức khi proxy động

### 9.1. Header Location của backend

Backend có thể trả:

~~~http
HTTP/1.1 302 Found
Location: http://127.0.0.1:4000/login
~~~

Client public không nên bị điều hướng đến IP nội bộ. `proxy_redirect` có thể viết lại `Location` và `Refresh` theo cấu hình. Nhưng **`proxy_redirect default;` không được phép khi `proxy_pass` chứa biến**, nên không thể sao chép nguyên dòng cấu hình ấy rồi trông chờ Nginx tự suy ra ánh xạ tĩnh.

Có thể yêu cầu backend tạo URL public đúng, hoặc đặt quy tắc proxy redirect cụ thể, ví dụ chỉ dành cho một backend đã biết:

~~~nginx
proxy_redirect ~^http://127\.0\.0\.1:4000(/.*)$ https://api.example.com$1;
~~~

Khi có nhiều backend, phải kiểm tra mọi giá trị `Location`, cookie `Domain`/`Path` và redirect nội bộ, tránh lộ hostname/đường dẫn mạng riêng.

### 9.2. Cache key khi backend được chọn bằng biến

Nếu nhiều hostname hoặc tenant chia sẻ cache Nginx, một cache key thiếu hostname/route có thể khiến response của ứng dụng này được trả cho ứng dụng khác. Ví dụ chỉ dùng khi **tài nguyên được phép cache công khai** và các chính sách cache khác đã đúng:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri|$selected_origin";
~~~

Không coi một key có `$host` là đủ để cache dữ liệu riêng tư. Cần xét Authorization, cookie, method, các header ảnh hưởng response, `Cache-Control`, `proxy_cache_bypass` và `proxy_no_cache`. Với API trả dữ liệu từng người dùng, an toàn nhất thường là **không cache** trừ khi hợp đồng dữ liệu cho phép rõ ràng.

### 9.3. Balancing, retry, keepalive và timeout

Khi thay một nhóm `upstream` có nhiều server bằng URL động trỏ tới một host đơn lẻ, bạn có thể vô tình thay đổi thuật toán cân bằng tải và chính sách failover. Cần kiểm tra `weight`, `max_fails`, `fail_timeout`, `proxy_next_upstream` và trạng thái runtime của upstream.

Nếu dùng keepalive tới upstream, còn phải xem `proxy_http_version`, `Connection` và khả năng tái sử dụng kết nối theo bản Nginx/module. Không suy luận rằng một biến cho phép Nginx tái sử dụng mọi socket giữa các đích. Những timeout `proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout` cũng cần phù hợp từng backend.

Với POST/PUT hay request đã bắt đầu gửi body, **retry sang backend khác có thể gây tác dụng phụ lặp**. Cần đánh giá tính idempotent, điều kiện retry và hợp đồng API trước khi điều chỉnh.

### 9.4. WebSocket và gRPC

Một location proxy WebSocket thông qua HTTP/1.1 cần hỗ trợ upgrade, timeout và backend đúng:

~~~nginx
# Khai báo trong http.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
~~~

~~~nginx
# Khai báo trong HTTP server.
location /ws/ {
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host $host;
    proxy_read_timeout 1h;

    proxy_pass $selected_origin$request_uri;
}
~~~

Đích động phải thực sự hỗ trợ WebSocket ở URI được gửi. Request GET ngắn trả 200 không chứng minh handshake WebSocket hoạt động.

Đối với gRPC, cần cấu hình `grpc_pass` cùng HTTP/2/giao thức backend phù hợp; **không đổi một route gRPC thành `proxy_pass` HTTP thông thường chỉ vì muốn dùng biến**. Kiểm thử bằng client gRPC, bao gồm cả streaming nếu có.

## 10. Lab: hai backend Nginx giả lập, nhiều kiểu proxy_pass

Bài thực hành này chỉ cần một Nginx: cổng **18080** đóng vai reverse proxy, **18181** và **18182** đóng vai hai backend echo URI. Không cần DNS công khai, Docker, TLS hoặc ứng dụng ngoài.

**Điều kiện:** Nginx được cài; các cổng loopback chưa bị chiếm; file cấu hình đặt đúng ngữ cảnh `http`, không có `listen` hay upstream trùng xung đột; đường dẫn log có quyền ghi. Ví dụ thích hợp cho lab, không phải cấu hình production.

### 10.1. Cấu hình hoàn chỉnh

Đặt trực tiếp nội dung sau trong tệp được `http` include, **không lồng thêm `http { }` nếu tệp đã nằm trong context `http`**:

~~~nginx
map $host $lab_origin {
    default           "";
    frontend.lab.test "http://127.0.0.1:18181";
    api.lab.test      "http://127.0.0.1:18182";
}

log_format dynamic_proxy_trace
    'host=$host method=$request_method '
    'original="$request_uri" uri="$uri" args="$args" '
    'origin="$lab_origin" proxy_host="$proxy_host" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status"';

server {
    listen 127.0.0.1:18080 default_server;
    server_name frontend.lab.test api.lab.test;

    access_log /var/log/nginx/dynamic-proxy-lab.log dynamic_proxy_trace;

    if ($lab_origin = "") {
        return 421;
    }

    # 1. Giữ nguyên request URI gốc.
    location /original/ {
        proxy_set_header Host $host;
        proxy_pass $lab_origin$request_uri;
    }

    # 2. Dùng URI hiện tại sau rewrite.
    location /rewritten/ {
        rewrite ^/rewritten/(.*)$ /v2/$1 break;

        proxy_set_header Host $host;
        proxy_pass $lab_origin$uri$is_args$args;
    }

    # 3. Mẫu dễ mắc lỗi: URI cố định "/".
    location /root-only/ {
        proxy_set_header Host $host;
        proxy_pass $lab_origin/;
    }

    # 4. Có biến nhưng không có phần URI.
    location /no-uri/ {
        proxy_set_header Host $host;
        proxy_pass $lab_origin;
    }
}

# Backend echo thứ nhất.
server {
    listen 127.0.0.1:18181;
    server_name frontend-lab-backend;

    location / {
        default_type text/plain;
        return 200 "backend=frontend host=$host uri=$request_uri\n";
    }
}

# Backend echo thứ hai.
server {
    listen 127.0.0.1:18182;
    server_name api-lab-backend;

    location / {
        default_type text/plain;
        return 200 "backend=api host=$host uri=$request_uri\n";
    }
}
~~~

Hai giá trị `$lab_origin` là **IP literal**, nên lab không cần Nginx DNS resolver cho chúng. Điều này giúp thử riêng ngữ nghĩa URI trước khi đưa DNS động vào.

### 10.2. Kiểm tra và áp dụng

Với Nginx do systemd quản lý:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

**Chỉ thực hiện reload khi `nginx -t` thành công.** Nếu Nginx đang dừng, cần khởi động theo quy trình riêng. Với container không dùng systemd, dùng cơ chế quản lý Nginx của môi trường. Kiểm tra `ss` có các listener `127.0.0.1:18080`, `127.0.0.1:18181` và `127.0.0.1:18182`.

### 10.3. Hai hostname, hai đích backend

~~~bash
curl -i --resolve frontend.lab.test:18080:127.0.0.1 \
  'http://frontend.lab.test:18080/original/users?lang=vi'

curl -i --resolve api.lab.test:18080:127.0.0.1 \
  'http://api.lab.test:18080/original/users?lang=vi'
~~~

Nội dung response dự kiến:

~~~text
backend=frontend host=frontend.lab.test uri=/original/users?lang=vi

backend=api host=api.lab.test uri=/original/users?lang=vi
~~~

Cả hai request vào cùng listener 18080. `map` theo hostname chọn backend 18181 hoặc 18182, còn `$request_uri` giữ nguyên URI client gửi.

### 10.4. Trường hợp URI đã được rewrite

~~~bash
curl -i --resolve api.lab.test:18080:127.0.0.1 \
  'http://api.lab.test:18080/rewritten/users?lang=vi'
~~~

Kết quả dự kiến:

~~~text
backend=api host=api.lab.test uri=/v2/users?lang=vi
~~~

Vì `rewrite ... break` đổi URI hiện tại và `proxy_pass` dùng `$uri$is_args$args`, backend nhận `/v2/users?lang=vi`. Nếu thay bằng `$request_uri`, backend sẽ nhận đường dẫn gốc `/rewritten/users?lang=vi`.

### 10.5. Kiểm tra tác động của dấu slash

~~~bash
curl -i --resolve api.lab.test:18080:127.0.0.1 \
  'http://api.lab.test:18080/root-only/users?lang=vi'
~~~

Kết quả dự kiến:

~~~text
backend=api host=api.lab.test uri=/
~~~

`proxy_pass $lab_origin/;` đã chỉ định URI `/`. Prefix `/root-only/` và query không được tự ghép trở lại theo cách của `proxy_pass` tĩnh.

### 10.6. Biến không có phần URI

~~~bash
curl -i --resolve api.lab.test:18080:127.0.0.1 \
  'http://api.lab.test:18080/no-uri/users?lang=vi'
~~~

Kết quả dự kiến:

~~~text
backend=api host=api.lab.test uri=/no-uri/users?lang=vi
~~~

Đối với request chưa rewrite, URL đích không có URI nên Nginx chuyển URI của client theo quy tắc proxy tương ứng.

### 10.7. Host ngoài allowlist

~~~bash
curl -i --resolve stranger.lab.test:18080:127.0.0.1 \
  'http://stranger.lab.test:18080/original/users'
~~~

Kết quả dự kiến là HTTP **421** từ Nginx và **không kết nối** tới backend 18181/18182. `map` trả chuỗi rỗng cho hostname khác, sau đó `if` tại server chỉ thực hiện `return 421`.

### 10.8. Xác minh bằng log

~~~bash
sudo tail -n 50 /var/log/nginx/dynamic-proxy-lab.log
~~~

Một dòng minh họa:

~~~text
host=api.lab.test method=GET original="/rewritten/users?lang=vi" uri="/v2/users" args="lang=vi" origin="http://127.0.0.1:18182" proxy_host="127.0.0.1:18182" status=200 upstream="127.0.0.1:18182"
~~~

Đừng chỉ nhìn HTTP 200 để khẳng định đúng: backend mặc định có thể trả 200 dù URI bị mất. Hãy đối chiếu **tên backend**, **URI echo**, **`$upstream_addr`** và access/error log.

## 11. Thử mở rộng theo từng rủi ro

Sau lab IP literal, thay đổi **một yếu tố mỗi lần**.

### 11.1. Thử DNS động

Thay một đích trong `map` bằng hostname thật của dịch vụ test:

~~~nginx
map $host $lab_origin {
    default       "";
    api.lab.test  "http://api.service.internal:4000";
}
~~~

Thêm resolver của môi trường thực:

~~~nginx
resolver 10.0.0.53 valid=10s;
resolver_timeout 2s;
~~~

`10.0.0.53` là IP minh họa và phải được thay. Kiểm tra lần lượt: DNS thành công và backend hoạt động; DNS không truy cập được; DNS hoạt động nhưng backend từ chối kết nối. Các trường hợp này cho lỗi khác nhau, không nên gộp là “Nginx hỏng”.

### 11.2. Thử named upstream group

~~~nginx
upstream api_primary {
    server 127.0.0.1:4000;
    server 127.0.0.1:4001;
}

map $host $backend_group {
    default          "";
    api.example.test api_primary;
}
~~~

Tại location đã bảo vệ giá trị rỗng:

~~~nginx
proxy_pass http://$backend_group$request_uri;
~~~

Kiểm tra group `api_primary` được Nginx sử dụng và backend nào xử lý request. Tên group không phải hostname DNS tùy ý; việc chọn group là một quyết định routing cần giới hạn bằng allowlist.

### 11.3. Thử HTTPS backend

Đổi scheme đích sang `https://` trong môi trường có upstream TLS đúng, kiểm tra hostname certificate, SNI, `proxy_ssl_verify`, CA và header Host. Đừng dùng việc bỏ kiểm tra chứng chỉ như một phép kiểm chứng TLS thành công.

## 12. Ma trận kiểm thử khi đổi proxy_pass tĩnh sang có biến

| Tình huống | Ví dụ | Điều cần xác nhận |
| --- | --- | --- |
| URI cơ bản | `/api/users` | Đường dẫn backend đúng theo hợp đồng. |
| Query | `/api/users?q=x&page=2` | Không mất hoặc nhân đôi query. |
| Rewrite | `/legacy/a` thành `/v2/a` | Có chủ đích chọn URI gốc hay URI hiện tại. |
| Dấu slash | `$origin` so với `$origin/` | Không biến mọi URI thành `/`. |
| Encoding | `/api/a%2Fb` | Không thay đổi nghĩa đường dẫn ngoài mong muốn. |
| Chọn backend | Host app, api | Đúng `$upstream_addr` và application. |
| Host lạ | `Host: unknown.test` | Từ chối; không trở thành open proxy. |
| DNS runtime | Host không phân giải được | Lỗi rõ, không gửi tới đích khác. |
| Thay đổi IP DNS | TTL/record được cập nhật | Resolver và kết nối hoạt động theo chính sách. |
| TLS upstream | `https://backend` | SNI, CA, hostname certificate chính xác. |
| Redirect/cookie | 302 + `Location` | Không lộ IP nội bộ hoặc sai domain/path. |
| Cache | Cùng path, khác tenant | Không trộn dữ liệu cá nhân hóa. |
| POST/PUT | Request có body | Không route sai hoặc retry tác dụng phụ ngoài ý muốn. |
| WebSocket/gRPC | Stream/upgrade | Handler và protocol chính xác. |
| Monitoring | 200/404/502/504 | Biết lỗi ở URI, DNS, socket hay TLS. |

### Quy trình triển khai an toàn

~~~mermaid
flowchart TD
    A["Xác định allowlist và URI mong muốn"] --> B["nginx -t"]
    B --> C{"Kiểm tra đạt?"}
    C -->|"Không"| D["Sửa cấu hình"]
    D --> B
    C -->|"Có"| E["Reload ở môi trường thử"]
    E --> F["curl nhiều Host/URI/query"]
    F --> G["So sánh backend echo + log"]
    G --> H{"Đúng route và security?"}
    H -->|"Không"| D
    H -->|"Có"| I["Thử lỗi DNS/TLS/cache/retry"]
    I --> J["Rollout có kiểm soát"]
~~~

Vì biến được đánh giá tại runtime, **`nginx -t` không thay thế thử nghiệm request thật**. Với `map` có nhiều nhánh, phải thử từng nhánh, kể cả `default` và giá trị rỗng.

## 13. Chẩn đoán nhanh theo triệu chứng

| Triệu chứng | Nguyên nhân hay gặp | Cách kiểm tra |
| --- | --- | --- |
| Sau khi thêm biến, API nhận `/` | Có `proxy_pass $origin/;`. | Echo URI tại backend và so sánh phiên bản tĩnh. |
| Rewrite chạy nhưng backend nhận URI cũ | Dùng `$request_uri` thay `$uri$is_args$args`. | Log cả hai biến và query. |
| `nginx -t` thành công nhưng runtime 502 | Thiếu resolver, DNS lỗi, backend refused hoặc TLS lỗi. | Error log; phân biệt lỗi phân giải/kết nối/handshake. |
| Log `no resolver defined to resolve` | Host động cần DNS runtime. | Kiểm tra upstream group, `resolver` và DNS thật. |
| Backend nhận Host sai | Default Host từ proxy hoặc `proxy_set_header` không phù hợp. | Backend echo Host; xem `$proxy_host` và `$host`. |
| HTTPS upstream lỗi SSL | SNI, hostname CA hoặc certificate sai. | `proxy_ssl_server_name`, `proxy_ssl_name` và xác minh chứng chỉ. |
| Client nhận redirect đến IP nội bộ | Header `Location` chưa phù hợp. | Backend redirect, `proxy_redirect` cụ thể. |
| Proxy kết nối được tới host bất kỳ | Biến nhận input client thiếu allowlist. | Chặn egress/SSRF, kiểm soát DNS và origin. |
| Cache trả sai response | Cache key hoặc chính sách tenant/user sai. | `$upstream_cache_status`, key, Authorization/cookie. |
| Cân bằng tải bị mất | Biến chỉ vào một IP thay vì upstream group. | Xem group, server weights và `$upstream_addr`. |
| Sửa config nhưng không có hiệu lực | Sai file include, instance, reload hoặc CDN cache. | `nginx -T`, service log và `curl --resolve`. |

### Logging khi cần tìm nguyên nhân

Trong `http`:

~~~nginx
log_format variable_proxy_debug
    'host=$host method=$request_method '
    'original="$request_uri" current="$uri" args="$args" '
    'target="$lab_origin" proxy_host="$proxy_host" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'cache="$upstream_cache_status"';
~~~

Trong server block:

~~~nginx
access_log /var/log/nginx/variable-proxy-debug.log variable_proxy_debug;
~~~

`$lab_origin` là biến của bài lab; cần thay bằng biến thật khi áp dụng. Log có thể tiết lộ IP nội bộ, query string chứa token và dữ liệu người dùng; chỉ ghi/chia sẻ theo chính sách bảo mật của hệ thống.

## 14. Tự kiểm tra

**Câu 1.** Vì sao `proxy_pass http://127.0.0.1:4000/;` và `proxy_pass $origin/;` có thể gửi đường dẫn khác nhau trong `location /api/`?

**Câu 2.** Với `$origin="http://127.0.0.1:4000"` và request `/api/items?q=1`, `proxy_pass $origin$request_uri;` gửi URI gì?

**Câu 3.** Sau `rewrite ^/legacy/(.*)$ /v2/$1 break;`, biến nào phù hợp nếu backend phải nhận URI mới `/v2/...`?

**Câu 4.** Vì sao `nginx -t` báo OK mà request dùng hostname động vẫn có thể trả 502?

**Câu 5.** Những đích nào thường không cần Nginx DNS runtime resolver: IP literal, named upstream, hostname DNS sinh ra từ biến?

**Câu 6.** Dùng `proxy_pass http://$http_host;` trên proxy public có nguy cơ nào?

**Câu 7.** `proxy_set_header Host $host;` có tự bật SNI và xác minh certificate upstream không?

**Câu 8.** Vì sao `proxy_redirect default;` không phải lựa chọn hợp lệ khi `proxy_pass` chứa biến?

**Câu 9.** Khi có nhiều tenant, tại sao một cache key chỉ gồm URI có thể nguy hiểm?

**Câu 10.** Trong lab, request `/root-only/users?lang=vi` có thể được gửi tới backend thành URI nào?

**Câu 11.** Khi backend trả 404 nhưng Nginx đã kết nối đúng IP, cần kiểm tra những yếu tố gì?

**Câu 12.** Vì sao HTTP 200 chưa đủ chứng minh proxy động hoạt động đúng?

### Đáp án tham khảo

1. Cấu hình tĩnh có URI có thể thay prefix location; cấu hình có biến với URI đã chỉ định dùng URI đó nguyên vẹn thay vì tự thay prefix.
2. `/api/items?q=1`, do `$request_uri` là URI gốc.
3. `$uri$is_args$args` phản ánh URI và query hiện tại sau rewrite.
4. DNS resolver, DNS record, kết nối và TLS backend là những điều kiện runtime không được `nginx -t` kiểm tra toàn diện.
5. IP literal và tên nhóm `upstream` đã khai báo thường không cần resolver để tìm **chính tên đích**; hostname DNS động ngoài group thường cần resolver.
6. Có thể tạo SSRF/open proxy, cho client ép Nginx kết nối tới các IP/port nhạy cảm.
7. Không. Host là header HTTP; SNI và xác minh TLS upstream có cấu hình riêng.
8. `default` không được phép với `proxy_pass` chứa biến; cần redirect cụ thể hoặc backend phát URL public đúng.
9. Cùng URI ở hai tenant/hostname có thể có nội dung khác nhau hoặc riêng tư; key thiếu ngữ cảnh có thể gây lộ dữ liệu.
10. Thường là `/`, vì phần URI trong `proxy_pass $lab_origin/;` là `/`.
11. URI/query, Host header, base path của ứng dụng, method, cache và cách backend route request.
12. Một backend mặc định hoặc cache có thể trả 200 dù chọn sai origin/URI; cần đối chiếu backend echo, log và trường hợp lỗi.

**Kết luận:** khi thêm biến vào `proxy_pass`, hãy kiểm tra theo chuỗi **giá trị biến → URL upstream → URI/query được dựng → DNS hoặc upstream group → HTTP Host/TLS → redirect/cache/policy → request và log thực tế**. Một thay đổi cú pháp nhỏ có thể thay cả đường dẫn lẫn ranh giới mạng và bảo mật.
