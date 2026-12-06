# Phân giải lúc chạy khi proxy_pass dùng biến

## 1. Bài toán: DNS của backend thay đổi nhưng Nginx vẫn gửi đến địa chỉ cũ

Trong một hệ thống reverse proxy, tên dịch vụ backend không nhất thiết trỏ đến một địa chỉ IP cố định. Container bị tạo lại, Pod được thay thế, máy chủ được chuyển vùng hoặc dịch vụ scale lên/xuống có thể làm bản ghi DNS thay đổi.

Ví dụ một ứng dụng Nginx chuyển request đến `api.service.internal`:

~~~text
Ban đầu:
  api.service.internal ──DNS A──> 10.20.0.11

Sau khi thay Pod/container:
  api.service.internal ──DNS A──> 10.20.0.27

Client ──HTTPS──> Nginx reverse proxy ──HTTP/HTTPS──> API
                    │
                    └── Nginx đang sử dụng IP nào?
~~~

Nhiều người cho rằng nếu DNS đã trả `10.20.0.27` thì Nginx tự lập tức gửi mọi request mới đến đó. Thực tế, **thời điểm Nginx phân giải tên** và **cơ chế giữ kết quả phân giải** phụ thuộc vào cấu hình.

Đặc biệt, hai câu lệnh có vẻ giống nhau sau **không đồng nhất**:

~~~nginx
# Phương án A: hostname viết trực tiếp.
proxy_pass http://api.service.internal:9000;
~~~

~~~nginx
# Phương án B: hostname được chèn qua biến.
set $backend_host api.service.internal;
proxy_pass http://$backend_host:9000;
~~~

Trong mô hình cấu hình Nginx thông dụng, phương án A thường phân giải tên khi đọc cấu hình (khởi động/reload), còn phương án B có thể dùng bộ phân giải DNS tại **thời điểm xử lý request** với chỉ thị `resolver` phù hợp. Việc phân giải lúc chạy **không có nghĩa là truy vấn DNS lại cho mọi request**: Nginx có thể cache kết quả theo TTL hoặc `valid=`.

Bài thuộc chương **DNS của upstream** trong mô-đun **NETWORK_PROXY_NGINX**. Nó gắn với thực hành Nginx làm web server và reverse proxy, lựa chọn `server`/`location`, `upstream` và cân bằng tải, TLS/HTTPS, đồng thời có tác động đến cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và xử lý lỗi backend.

**Mục tiêu học tập:**

1. Phân biệt hostname cố định trong `proxy_pass`, hostname được đưa vào qua biến và tên `upstream` group.
2. Giải thích vì sao `resolver`, `resolver_timeout`, TTL và `valid=` quyết định việc cập nhật địa chỉ runtime.
3. Viết cấu hình `proxy_pass` sử dụng biến mà vẫn định tuyến URI, query string và Host đúng.
4. Thiết kế dynamic DNS khi Nginx chạy trong Docker hoặc Kubernetes mà không phơi bày DNS/SSRF.
5. Chẩn đoán các lỗi `no resolver defined`, `could not be resolved`, NXDOMAIN, cache IP cũ và upstream 502.
6. Kiểm thử có hệ thống bằng `nginx -t`, `nginx -T`, công cụ tra DNS, `curl` và log.

## 2. DNS resolution diễn ra ở những thời điểm nào?

### 2.1. Tên tĩnh: thường được phân giải khi nạp cấu hình

Giả sử:

~~~nginx
location /api/ {
    proxy_pass http://api.service.internal:9000;
}
~~~

Trong cách dùng phổ biến này, Nginx thường phân giải hostname lúc đọc cấu hình, chẳng hạn khi khởi động hoặc reload. Nếu DNS thay đổi sau đó, đừng mặc định worker đang chạy sẽ tự cập nhật ngay địa chỉ mới chỉ vì bản ghi DNS đã đổi.

Một kết quả có thể xảy ra:

~~~text
10:00  nginx start   api.service.internal -> 10.20.0.11
10:05  Container cũ bị xóa; DNS đổi -> 10.20.0.27
10:06  Request mới tới Nginx
       Nginx vẫn có thể dùng 10.20.0.11
10:10  Reload cấu hình
       Nginx có cơ hội phân giải lại -> 10.20.0.27
~~~

Đây là timeline minh họa, không phải cam kết rằng mọi phiên bản và mọi cơ chế cấu hình đều xử lý DNS giống nhau. Nginx cũng có các tính năng dynamic resolution dành cho `upstream server ... resolve` ở những phiên bản/bản phân phối hỗ trợ, nhưng **đó là cơ chế khác** với việc dùng biến trong `proxy_pass` mà bài này tập trung.

Nếu hostname tĩnh không phân giải được trong giai đoạn nạp cấu hình, có thể thấy lỗi dạng `host not found in upstream` và Nginx không chấp nhận cấu hình mới. Điều đó khác lỗi runtime DNS khi giá trị hostname chỉ được xác định qua biến.

### 2.2. Dùng biến: hostname có thể được phân giải lúc xử lý request

~~~nginx
resolver 10.20.0.53 valid=30s;
resolver_timeout 3s;

location /api/ {
    set $backend_host api.service.internal;
    proxy_pass http://$backend_host:9000;
}
~~~

Khi `proxy_pass` có biến được dùng để hình thành hostname đích, Nginx sẽ tìm tên đích trong các nhóm `upstream` đã khai báo; nếu không khớp một nhóm, Nginx có thể sử dụng resolver được cấu hình để phân giải hostname theo cơ chế runtime.

Trong ví dụ:

- `10.20.0.53` là **địa chỉ DNS giả định**, phải đổi thành DNS nội bộ thực của môi trường.
- `resolver` cho Nginx biết nơi hỏi tên dịch vụ khi cần phân giải tại runtime.
- `valid=30s` đặt thời gian hiệu lực cache DNS của Nginx theo chính sách cấu hình.
- `resolver_timeout 3s` giới hạn thời gian chờ thao tác phân giải tên.
- `$backend_host` là biến được đánh giá khi request xử lý.
- `proxy_pass http://$backend_host:9000;` dùng tên đó cho đích HTTP.

Không đưa `resolver 10.20.0.53` nguyên xi vào production nếu DNS thực của bạn là địa chỉ khác.

### 2.3. So sánh ba trường hợp

| Cách khai báo | Ví dụ | Hành vi cần nhớ |
|---|---|---|
| Host tĩnh trong `proxy_pass` | `proxy_pass http://api.internal:9000;` | Trong cấu hình thông dụng, hostname được phân giải khi đọc/reload cấu hình |
| Host qua biến | `proxy_pass http://$backend_host:9000;` | Có thể cần `resolver`; địa chỉ được tìm ở runtime và có cache DNS |
| Tên nhóm upstream | `proxy_pass http://app_pool;` | `app_pool` có thể là tên nhóm được khai báo; không có nghĩa DNS sẽ phân giải tên nhóm đó |

Ví dụ nhóm upstream tĩnh:

~~~nginx
upstream app_pool {
    server 10.20.0.11:9000;
    server 10.20.0.12:9000;
}

server {
    location / {
        proxy_pass http://app_pool;
    }
}
~~~

Ở đây `app_pool` là tên logic do Nginx quản lý. Nó không phải một DNS hostname bắt buộc phải có bản ghi A. Nếu thay bằng:

~~~nginx
set $target app_pool;
proxy_pass http://$target;
~~~

Nginx có thể tìm được nhóm upstream tên `app_pool` trước khi dùng DNS. Vì thế, đừng kết luận mọi biến trong `proxy_pass` đều phải phát sinh truy vấn DNS.

**Chú ý về phiên bản:** Những chỉ thị hỗ trợ cập nhật địa chỉ trong `upstream`, như tham số `resolve` trên `server`, phụ thuộc phiên bản/bản phân phối Nginx và cách khai báo resolver, vùng shared memory. Cần đối chiếu tài liệu của đúng binary đang triển khai trước khi chọn cơ chế thay thế cho `proxy_pass` dùng biến.

## 3. Khai báo resolver đúng ngữ cảnh

### 3.1. Cú pháp cơ bản

~~~nginx
http {
    resolver 10.20.0.53 valid=30s ipv6=off;
    resolver_timeout 3s;

    server {
        listen 8080;
        server_name api.example.test;

        location / {
            set $backend_host api.service.internal;
            proxy_pass http://$backend_host:9000;
        }
    }
}
~~~

`resolver` có thể dùng trong ngữ cảnh `http`, `server` hoặc `location`; `resolver_timeout` cũng có những phạm vi cấu hình tương ứng. Hãy đặt tại nơi phục vụ các request thực sự cần DNS runtime, thay vì thêm tùy tiện vào mọi máy.

Bảng ý nghĩa:

| Thành phần | Vai trò |
|---|---|
| `resolver 10.20.0.53;` | DNS server để Nginx hỏi khi cần phân giải tên |
| `valid=30s` | Ghi đè thời gian cache kết quả DNS theo cấu hình |
| `ipv6=off` | Không phân giải AAAA; hữu ích nếu mạng upstream chỉ vận hành IPv4 |
| `resolver_timeout 3s;` | Thời gian chờ phân giải trước khi báo lỗi |

Chỉ đặt `ipv6=off` khi **thực sự muốn không dùng IPv6**. Trong mạng dual-stack, cần kiểm tra kết nối IPv4/IPv6 và bản ghi A/AAAA thay vì vô hiệu một giao thức như cách chữa lỗi chung.

### 3.2. Không phải cùng một resolver với shell của hệ điều hành

Công cụ như `getent hosts api.service.internal` thường sử dụng cơ chế phân giải tên của hệ điều hành theo NSS, có thể đọc `/etc/hosts` hoặc các nguồn được cấu hình khác.

Nginx khi phân giải tên ở runtime bằng `resolver` **không nhất thiết dùng cùng đường đi đó**. Vì vậy:

~~~bash
getent hosts api.service.internal
~~~

thành công **không đủ chứng minh** Nginx runtime resolver sẽ hỏi được tên này. Hãy thử trực tiếp DNS mà Nginx đang cấu hình:

~~~bash
dig @10.20.0.53 api.service.internal A +short
dig @10.20.0.53 api.service.internal AAAA +short
~~~

Các lệnh `dig` chỉ chạy ở môi trường có công cụ và có quyền truy cập DNS đó. Nếu dùng Docker/Kubernetes, chạy kiểm thử từ **cùng container/Pod hoặc network namespace phù hợp** để tránh kết luận từ môi trường mạng khác.

### 3.3. DNS TTL và valid=

Giả sử DNS trả bản ghi:

~~~text
api.service.internal.  60  IN  A  10.20.0.11
~~~

Con số `60` là TTL do DNS trả về. Theo hành vi thông thường, Nginx cache câu trả lời dựa trên TTL; tùy chọn `valid=` cho phép cấu hình lại thời gian hợp lệ của kết quả tại resolver của Nginx.

Ví dụ:

~~~nginx
resolver 10.20.0.53 valid=10s;
~~~

Nginx có thể tái sử dụng kết quả đã cache trong khoảng hiệu lực rồi phân giải lại khi cần. **Không hiểu `valid=10s` thành “mỗi request gọi DNS một lần”**; nhiều request trong thời gian cache hợp lệ vẫn có thể cùng dùng IP cũ.

| Lựa chọn | Ưu điểm | Đánh đổi |
|---|---|---|
| Cache DNS ngắn | Phát hiện IP thay đổi nhanh hơn | Nhiều truy vấn DNS, nhạy hơn với lỗi DNS |
| Cache DNS dài | Giảm tải cho resolver và độ phụ thuộc DNS | Có thể dùng IP cũ lâu hơn |
| Không đặt `valid` | Tôn trọng TTL từ DNS theo cơ chế mặc định | Phụ thuộc chính sách TTL của hệ thống DNS |

Cấu hình thực tế nên dựa trên tốc độ thay IP, tính ổn định resolver, traffic, yêu cầu failover và chi phí DNS. Không đặt TTL vài giây trên mọi service chỉ vì muốn “cập nhật tức thì”.

### 3.4. DNS caching không phải health checking

DNS cho biết tên hiện ánh xạ đến địa chỉ nào; nó không chứng minh service ở địa chỉ đó đang hoạt động, đã lắng nghe port hoặc đáp ứng endpoint health.

~~~text
DNS trả: 10.20.0.27   [OK: phân giải tên]
TCP tới :9000        [Có thể fail]
TLS handshake        [Có thể fail]
HTTP request         [Có thể trả 502/503/404]
Application health   [Có thể lỗi DB hoặc queue]
~~~

Ngay cả với runtime resolution, Nginx có thể nhận 502 nếu IP hiện tại không thể kết nối. TTL ngắn không thay thế readiness probe, health check hoặc timeout/retry policy phù hợp.

## 4. Thay đổi URI khi proxy_pass dùng biến: bẫy thường gặp

Việc thêm biến vào `proxy_pass` **không chỉ tác động DNS**. Nó còn có thể thay đổi quy tắc Nginx tạo URI gửi tới backend.

Giả sử client gửi:

~~~http
GET /api/products?id=7&lang=vi HTTP/1.1
Host: api.example.test
~~~

Nginx có prefix location:

~~~nginx
location /api/ {
    set $backend_host api.service.internal;
    # Một trong các phương án proxy_pass phía dưới.
}
~~~

### 4.1. Proxy pass không có URI đích

~~~nginx
proxy_pass http://$backend_host:9000;
~~~

Trong tình huống đơn giản, **không rewrite** hoặc thay URI nội bộ, request upstream giữ path/query:

~~~text
Client:  /api/products?id=7&lang=vi
Backend: /api/products?id=7&lang=vi
~~~

Cấu hình này phù hợp nếu backend phục vụ API với prefix `/api/`.

### 4.2. Thêm slash cuối vào proxy_pass dùng biến

~~~nginx
proxy_pass http://$backend_host:9000/;
~~~

Đối với `proxy_pass` có biến, khi directive **chứa phần URI đích**, Nginx gửi URI đó theo quy tắc dành cho variable proxy pass. Bạn **không được áp dụng máy móc** phép thay prefix location như ở hostname tĩnh.

Với trường hợp trên, phần URI chỉ định là `/`; thay vì mặc định có `/products?id=7&lang=vi` như người mới học thường đoán, backend có thể nhận **URI `/`** theo đúng phần URI trong directive, làm mất đường dẫn/query mong đợi.

So sánh với hostname tĩnh:

~~~nginx
# Host tĩnh, trong prefix location thông thường:
location /api/ {
    proxy_pass http://api.service.internal:9000/;
}
~~~

Với cấu hình tĩnh trên, Nginx có quy tắc thay `/api/` bằng `/`, nên `/api/products` thường chuyển thành `/products`. **Hai cơ chế không giống nhau khi có biến trong `proxy_pass`.**

### 4.3. Chỉ định URI đầy đủ bằng $request_uri

Nếu mục tiêu là giữ nguyên request URI ban đầu khi dùng biến:

~~~nginx
proxy_pass http://$backend_host:9000$request_uri;
~~~

`$request_uri` có cả path/query gốc, ví dụ:

~~~text
/api/products?id=7&lang=vi
~~~

Tuy nhiên, nếu Nginx đã rewrite path **nội bộ** trước đó, `$request_uri` vẫn giữ URI **ban đầu**, không phản ánh URI đã rewrite. Hãy dùng nó khi thật sự cần giữ nguyên request gốc.

### 4.4. Chỉ định URI hiện tại bằng $uri$is_args$args

~~~nginx
proxy_pass http://$backend_host:9000$uri$is_args$args;
~~~

- `$uri`: path hiện tại đã được Nginx chuẩn hóa hoặc đổi trong quá trình xử lý.
- `$is_args`: dấu `?` nếu query hiện tại khác rỗng.
- `$args`: query string hiện tại.

Cách này hữu ích khi cần gửi chính xác URI **hiện tại** sau rewrite, nhưng không giống byte-for-byte request URI ban đầu. Cần xem các trường hợp percent-encoding, slash kép, rewrite và query thay đổi.

### 4.5. Bảng dự đoán URI

Giả sử `$backend_host=api.service.internal`, request là `GET /api/products?id=7` và không có rewrite:

| Dòng cấu hình | URI upstream trong trường hợp mô tả |
|---|---|
| `proxy_pass http://$backend_host:9000;` | `/api/products?id=7` |
| `proxy_pass http://$backend_host:9000/;` | `/` (URI được chỉ định cố định) |
| `proxy_pass http://$backend_host:9000/v1/;` | `/v1/` (không tự ghép `products`) |
| `proxy_pass http://$backend_host:9000$request_uri;` | `/api/products?id=7` |
| `proxy_pass http://$backend_host:9000$uri$is_args$args;` | `/api/products?id=7` |

Nếu muốn bỏ prefix `/api/` để backend nhận `/products`, phải thiết kế **chuyển URI có chủ đích**, chẳng hạn rewrite nội bộ đúng path hoặc tạo biến URI đã biến đổi. Không thêm dấu `/` sau hostname dùng biến rồi giả định Nginx tự thay prefix như trường hợp hostname tĩnh.

### 4.6. Rewrite phối hợp với proxy_pass có biến

Ví dụ backend chỉ có đường dẫn `/products`:

~~~nginx
location /api/ {
    set $backend_host api.service.internal;

    rewrite ^/api/(.*)$ /$1 break;
    proxy_pass http://$backend_host:9000;
}
~~~

Với request `/api/products?lang=vi`, sau rewrite nội bộ URI hiện tại là `/products?lang=vi`; `proxy_pass` **không có phần URI** dùng URI đã đổi theo quy tắc tương ứng.

`break` giữ xử lý ở location hiện tại; `last` sẽ yêu cầu Nginx tìm lại location cho URI mới, có thể đi vào handler khác. Nếu có query mới trong `rewrite`, cần xem quy tắc ghép/bỏ query của chỉ thị rewrite thay vì nghĩ DNS hoặc `proxy_pass` tự sửa query.

**Giới hạn:** Regex location, named location, `rewrite` có flag, biến trong `proxy_pass` và nội bộ redirect có các quy tắc riêng. Với cấu hình phức tạp phải kiểm chứng bằng log backend/endpoint echo, không chỉ suy luận từ đường dẫn hiển thị ở client.

## 5. HTTP Host và TLS SNI là hai vấn đề khác DNS

### 5.1. Địa chỉ kết nối khác hostname mà backend muốn thấy

Giả sử DNS trả `10.20.0.27` nhưng backend chỉ phục vụ virtual host `api.service.internal`.

~~~nginx
location / {
    set $backend_host api.service.internal;
    proxy_pass http://$backend_host:9000;

    proxy_set_header Host $backend_host;
}
~~~

Nginx kết nối TCP đến IP do DNS phân giải, nhưng gửi HTTP header:

~~~http
Host: api.service.internal
~~~

Điều này giúp backend chọn virtual host nội bộ nếu đó là hợp đồng của ứng dụng.

Nếu backend cần public Host `api.example.test` (ví dụ chọn tenant), có thể dùng:

~~~nginx
proxy_set_header Host $host;
~~~

nhưng chỉ khi backend được thiết kế nhận hostname công khai và phía frontend đã kiểm soát Host hợp lệ. Đừng chọn `$host` chỉ vì thấy nó quen thuộc.

### 5.2. Mặc định Host gửi upstream phụ thuộc proxy_pass

Nếu không cấu hình `proxy_set_header Host ...`, Nginx HTTP proxy module mặc định sử dụng giá trị tương đương `$proxy_host` làm Host. Tên trong `proxy_pass` có thể là hostname động hoặc tên nhóm upstream, không nhất thiết khớp tên virtual host backend mong đợi.

Trong mạng có nhiều ứng dụng cùng IP:port, sai Host có thể dẫn tới `404` hoặc redirect đến domain nội bộ dù DNS và TCP đều đúng.

### 5.3. HTTPS upstream cần xác minh cả SNI và chứng chỉ

Giả sử backend phục vụ HTTPS tại cổng 8443, certificate có tên `api.service.internal`, CA nội bộ đã được Nginx tin cậy.

~~~nginx
location / {
    set $backend_host api.service.internal;

    proxy_pass https://$backend_host:8443;
    proxy_set_header Host $backend_host;

    proxy_ssl_server_name on;
    proxy_ssl_name $backend_host;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ssl/internal-ca.pem;
    proxy_ssl_verify_depth 2;
}
~~~

Tại đây:

1. `resolver` tìm IP đích cho tên `$backend_host` khi cần.
2. Nginx thiết lập TCP đến một địa chỉ được phân giải.
3. `proxy_ssl_server_name on` cho phép gửi SNI; `proxy_ssl_name` chỉ định hostname TLS cần dùng.
4. `proxy_ssl_verify on` và CA tin cậy giúp kiểm tra certificate của upstream.
5. Sau TLS handshake, `proxy_set_header Host` định danh virtual host ở tầng HTTP.

**DNS phân giải thành công không chứng minh TLS thành công.** Ngược lại, HTTP Host đúng không khắc phục được TLS SNI/certificate sai vì TLS handshake xảy ra trước khi backend đọc request HTTP.

Các giá trị mặc định của `proxy_ssl_server_name` và `proxy_ssl_verify` trên nhiều cấu hình Nginx là `off`. Không nhầm “`https://` đã mã hóa kết nối” với “Nginx đã xác thực đúng danh tính upstream”; khi cần bảo mật, cấu hình và kiểm tra đủ SNI/cert/CA.

## 6. Ví dụ hoàn chỉnh: Docker DNS và tên backend động

Docker với **user-defined network** thường cung cấp DNS nội bộ ở `127.0.0.11` cho container trong network đó. Ví dụ sau giả định:

- Nginx container được nối vào cùng Docker network với hai container service `api` và `media`.
- DNS nội bộ Docker phân giải được `api` và `media` tới IP hiện tại.
- Cả hai backend lắng nghe cổng `9000`.
- Nginx phục vụ HTTP tại cổng `8080` trong lab.

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    # Chỉ phù hợp khi Nginx chạy trong Docker network có embedded DNS này.
    resolver 127.0.0.11 valid=10s ipv6=off;
    resolver_timeout 2s;

    # Allowlist công khai -> hostname nội bộ.
    map $host $backend_host {
        default "";
        api.example.test   api;
        media.example.test media;
    }

    log_format dns_lab
        'rid=$request_id host=$host backend="$backend_host" '
        'proxy_host="$proxy_host" upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'status=$status rt=$request_time';

    # Từ chối host lạ; _ không phải wildcard, default_server mới là mặc định.
    server {
        listen 8080 default_server;
        server_name _;
        return 444;
    }

    server {
        listen 8080;
        server_name api.example.test media.example.test;
        access_log /var/log/nginx/dns-lab.log dns_lab;

        location / {
            # Nếu map không cho phép host này, từ chối trước khi proxy.
            if ($backend_host = "") {
                return 444;
            }

            proxy_pass http://$backend_host:9000;

            # Backend chấp nhận hostname dịch vụ nội bộ.
            proxy_set_header Host $backend_host;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 30s;
        }
    }
}
~~~

### 6.1. Vai trò từng thành phần

- `resolver 127.0.0.11`: DNS runtime nội bộ Docker, không phải địa chỉ DNS để dùng trên máy chủ bất kỳ.
- `valid=10s`: Nginx cache kết quả có giới hạn; khi container IP đổi có thể cần đợi cache hết hiệu lực.
- `map $host $backend_host`: chọn **chỉ hai hostname nội bộ được kiểm soát**. Không lấy tên backend từ query hoặc hostname tùy ý do Internet gửi.
- `server_name` và `default_server`: phân biệt virtual host hợp lệ và host không mong muốn.
- `if ($backend_host = "") { return 444; }`: chỉ dùng `if` với hành động đơn giản `return` để chặn giá trị rỗng trong lab; không xây logic rewrite phức tạp bằng `if`.
- `proxy_pass http://$backend_host:9000;`: yêu cầu DNS runtime nếu tên không khớp upstream group đã khai báo.
- `proxy_set_header Host $backend_host;`: backend giả định phục vụ Host nội bộ `api` hoặc `media`. Nếu backend thật dùng public Host, phải đổi chiến lược.
- Log ghi `backend` dự kiến và `$upstream_addr` thực, giúp kiểm tra DNS và lựa chọn IP.

### 6.2. Thử sau khi service đã chạy

Từ máy có thể truy cập cổng Nginx lab:

~~~bash
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/health

curl -i -H 'Host: media.example.test' \
  http://127.0.0.1:8080/health
~~~

Kết quả status 200 hay 404 phụ thuộc backend có route `/health` và Host được chấp nhận hay không. Bài kiểm tra quan trọng hơn là access log ghi `backend=api` hoặc `backend=media` và `upstream_addr` khớp IP:port đang hoạt động.

Nếu đổi IP container `api` mà giữ DNS service name không đổi, tiếp tục thử đến khi quá khoảng cache TTL; log giúp quan sát IP upstream đang được sử dụng. **Không giả định chuyển IP tức thì**, và tránh thực hiện phá hủy container thật chỉ để test.

### 6.3. Khi nào ví dụ này không đúng?

- Nginx chạy trực tiếp trên máy host Linux, không ở network Docker có embedded DNS: `127.0.0.11` có thể không phục vụ DNS.
- Backend nằm ở network khác, tên `api` không được Docker DNS của Nginx biết.
- Backend lắng nghe port khác `9000`.
- Ứng dụng backend kiểm tra Host hoặc yêu cầu HTTPS/SNI khác.
- Cấu hình logging/temp directory không tồn tại hoặc Nginx thiếu quyền ghi.

Hãy thay resolver, hostname, port và chính sách Host/TLS theo topology thực tế.

## 7. Kubernetes: DNS service, ClusterIP và headless Service

Trong Kubernetes, tên DNS có thể là:

~~~text
api.default.svc.cluster.local
~~~

Khi dùng `resolver` trong Nginx Pod, cần chỉ đúng địa chỉ DNS thực mà Pod có thể truy cập (thường là CoreDNS/kube-dns của cluster); **không mặc định lấy IP Docker `127.0.0.11` để dùng trong Kubernetes**.

Ví dụ:

~~~nginx
# 10.96.0.10 chỉ là ví dụ IP DNS trong một cluster.
resolver 10.96.0.10 valid=15s ipv6=off;
resolver_timeout 3s;

location /api/ {
    set $backend_host api.default.svc.cluster.local;
    proxy_pass http://$backend_host:9000;
}
~~~

### 7.1. ClusterIP Service và headless Service khác nhau

- **Service loại ClusterIP:** DNS thường trả về ClusterIP tương đối ổn định của Service, còn kube-proxy/CNI/load-balancing nội bộ định tuyến tới những Pod backend thực. Khi Pod đổi IP, tên Service có thể vẫn ánh xạ tới **cùng ClusterIP**. Vì vậy, không phải mọi lần Pod thay đổi đều buộc Nginx phải re-resolve DNS.
- **Headless Service:** DNS có thể trả về các IP của endpoint/Pod tương ứng. Khi danh sách endpoint thay đổi, Nginx cần cập nhật kết quả DNS theo TTL/cache nếu muốn gửi request đến tập địa chỉ mới.

Chọn cách tiếp cận theo mục tiêu: để Kubernetes Service đảm nhận thay đổi Pod IP hay để Nginx tự chọn trong tập địa chỉ DNS trả về. Nếu Nginx cần các chính sách load balancing, health check hoặc keepalive phức tạp, hãy đánh giá cơ chế `upstream` tương ứng và đặc tính phiên bản Nginx, không mặc định DNS A record thay thế đầy đủ khả năng quản lý upstream.

### 7.2. DNS nhiều bản ghi không phải chiến lược cân bằng tải đầy đủ

Một tên có thể trả nhiều bản ghi A/AAAA. Nginx có thể sử dụng các địa chỉ được phân giải theo thuật toán áp dụng cho kiểu upstream tương ứng. Nhưng điều đó không tự tạo:

- Health check chủ động đến mỗi Pod;
- Trọng số và slow start của ứng dụng;
- Theo dõi readiness ngoài DNS;
- Giới hạn kết nối theo backend/tenant;
- Xử lý mọi phiên đang mở khi endpoint cũ bị xóa.

Nếu cần những hành vi này, phải thiết kế upstream service discovery/load-balancing phù hợp và kiểm tra chính xác phiên bản Nginx.

## 8. Rủi ro SSRF khi cho client quyết định hostname proxy

Dùng biến trong `proxy_pass` rất mạnh — cũng rất nguy hiểm nếu biến lấy từ dữ liệu không đáng tin.

**Cấu hình không an toàn:**

~~~nginx
location /fetch {
    proxy_pass http://$arg_target;
}
~~~

Kẻ gửi request có thể điều khiển query `target`, trỏ Nginx đến host hoặc IP nội bộ không được phép. Đây là một hình thức **server-side request forgery (SSRF)**: Nginx trở thành bên thực hiện HTTP request thay client.

Tương tự:

~~~nginx
# Không dùng một cách mù quáng với Host từ Internet.
proxy_pass http://$http_host;
~~~

Nếu request Host được client kiểm soát, client có thể hướng proxy tới nơi ngoài ý muốn. Rủi ro bao gồm truy cập metadata endpoint, control plane nội bộ, các dịch vụ chỉ listen trong private network hoặc thoát khỏi phân vùng mạng.

### 8.1. Chính sách an toàn

1. **Allowlist hostname đích** bằng `map` hoặc mapping do cấu hình/server kiểm soát; không cho query/header tùy ý trở thành URL upstream.
2. Sử dụng **DNS resolver tin cậy**, ví dụ DNS riêng của Docker/Kubernetes/VPC, không trỏ tới DNS do client quyết định.
3. Áp dụng **egress network policy/firewall** để Nginx chỉ kết nối tới service/port cho phép; không xem allowlist tên miền là phòng vệ duy nhất.
4. Kiểm tra redirect từ upstream nếu có luồng mà proxy hoặc ứng dụng tự theo redirect; hostname mới không được vượt policy.
5. Giữ ranh giới tin cậy cho `Host`, `X-Forwarded-Host`, `X-Forwarded-For` và trace headers.
6. Tránh log nguyên header/query có secret; bảo vệ `nginx -T` vì dump có thể chứa thông tin nhạy cảm.

**Lưu ý:** Ngay cả hostname đã allowlist cũng có thể bị trỏ DNS sang địa chỉ không mong muốn nếu nguồn DNS bị thao túng hoặc quy trình vận hành sai. Cần kết hợp DNS đáng tin cậy, kiểm soát mạng đi ra và xác minh TLS khi phù hợp.

### 8.2. Khi cần routing theo tenant

Nếu mỗi tenant có backend riêng, đừng dùng trực tiếp chuỗi `tenant` mà client gửi để ghép hostname DNS và proxy tự do. Nên xác thực tenant, tra mapping được kiểm soát và chỉ cho phép các đích trong tập an toàn. Một tên tenant hợp lệ về mặt ký tự không có nghĩa đích mạng mà nó trỏ tới là đáng tin.

## 9. Các lỗi thường gặp khi DNS runtime

### 9.1. “no resolver defined to resolve ...”

Ví dụ cấu hình:

~~~nginx
location / {
    set $backend_host api.service.internal;
    proxy_pass http://$backend_host:9000;
}
~~~

Không có `resolver` phù hợp, khi request đòi hỏi Nginx phân giải hostname động có thể phát lỗi dạng:

~~~text
no resolver defined to resolve api.service.internal
~~~

Đây là lỗi **runtime resolution**, khác lỗi startup `host not found in upstream` của một số cấu hình hostname tĩnh.

**Cách sửa:** Khai báo `resolver` tại đúng ngữ cảnh, trỏ tới DNS mà Nginx thực sự truy cập được. Đừng chỉ thêm `resolver 8.8.8.8;` cho hostname nội bộ, vì DNS public thường không biết tên private và có thể làm lộ truy vấn nội bộ.

### 9.2. “could not be resolved” hoặc DNS NXDOMAIN

Ngay cả khi có resolver, hostname có thể không tồn tại hoặc DNS không trả lời được.

Kiểm tra:

- Tên service viết đúng chưa, gồm namespace/domain khi cần?
- DNS server trả A/AAAA hoặc CNAME hợp lệ?
- Container/Pod Nginx có ở đúng network và DNS view?
- Port UDP/TCP DNS có bị firewall chặn không?
- `ipv6=off` có khiến service chỉ có AAAA không thể truy cập?
- Bộ cache DNS của Nginx còn giữ kết quả trước đó không?

Không suy luận từ một lần tra DNS ở máy phát triển; kết quả trong namespace của Nginx có thể khác.

### 9.3. DNS đã đổi IP nhưng Nginx vẫn dùng IP cũ

Nguyên nhân có thể:

- Cấu hình `proxy_pass` dùng hostname **tĩnh**, không có runtime resolution theo cách bạn tưởng.
- Cấu hình dùng biến nhưng kết quả resolver còn nằm trong cache theo TTL/`valid`.
- Một DNS resolver trung gian hoặc hệ thống service discovery chưa cập nhật.
- Nginx đang chạy bản cấu hình cũ vì reload không thành công.
- Nhiều replica Nginx dùng các resolver/cache khác nhau và đang ở các mốc thời gian khác nhau.

Cách kiểm tra là đối chiếu **địa chỉ A/AAAA hiện tại ở DNS**, **upstream IP trong access log** và **cấu hình Nginx thực đang chạy**.

### 9.4. Tên phân giải đúng nhưng nhận 502

DNS success chỉ chứng minh biết IP, còn có thể:

- IP:port không có service lắng nghe;
- Network policy/firewall chặn kết nối;
- Backend từ chối vì Host không đúng;
- TLS SNI/certificate/CA sai;
- Backend đóng kết nối hoặc timeout;
- Backend không sẵn sàng dù DNS vẫn trỏ tới.

Đọc `error_log` để phân biệt `connect() failed`, timeout, TLS handshake error, invalid HTTP header và các nguyên nhân khác. Nếu đã vào backend và trả 404, nên kiểm tra URI/Host trước khi quay lại sửa DNS.

## 10. Quy trình chẩn đoán có thể lặp lại

### 10.1. Bước 1 — Kiểm tra cấu hình trên đĩa

~~~bash
sudo nginx -t
sudo nginx -T
~~~

- `nginx -t` kiểm tra cú pháp và một số file/tham chiếu.
- `nginx -T` in cấu hình được đọc (bao gồm file `include`) và giúp tìm `resolver`, `resolver_timeout`, `proxy_pass`, `map` hoặc `set`.

Hai lệnh không chứng minh DNS runtime thành công và không thực hiện request qua backend. `nginx -T` phản ánh cấu hình trên đĩa tại thời điểm chạy, không nhất thiết là cấu hình worker đang phục vụ nếu reload chưa hoàn tất. Cẩn thận với dữ liệu nhạy cảm trong output.

### 10.2. Bước 2 — Kiểm tra DNS từ môi trường của Nginx

Với DNS nội bộ giả định `10.20.0.53`:

~~~bash
dig @10.20.0.53 api.service.internal A +short
dig @10.20.0.53 api.service.internal AAAA +short
~~~

Đừng chỉ dựa vào `ping` hoặc `getent`. Một hostname có thể phân giải được qua `/etc/hosts` cho shell nhưng resolver riêng của Nginx không dùng nguồn đó. Nếu Nginx chạy trong container, chạy các lệnh kiểm tra từ container/network namespace đó nếu có công cụ và quyền phù hợp.

### 10.3. Bước 3 — Gửi request với đúng virtual host

Ví dụ server lab nghe `8080`:

~~~bash
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/health
~~~

Nếu dùng HTTPS ở frontend nhưng DNS public chưa trỏ tới máy thử, có thể dùng `curl --resolve` để cố định IP kết nối trong khi vẫn giữ Host/SNI của URL:

~~~bash
curl -v --resolve api.example.test:443:203.0.113.10 \
  https://api.example.test/health
~~~

`203.0.113.10` là IP dành cho tài liệu; phải thay bằng IP thật được phép kiểm thử. `--resolve` trong curl chỉ kiểm soát đường kết nối **client → Nginx**; nó **không thay DNS runtime Nginx dùng để tìm upstream**.

### 10.4. Bước 4 — Xem log upstream và lỗi DNS

Một log format cho môi trường lab:

~~~nginx
# Đặt trong http:
log_format upstream_dns
    'rid=$request_id host=$host proxy_host=$proxy_host '
    'target="$backend_host" upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'status=$status rt=$request_time '
    'request="$request"';

# Đặt trong server hoặc location:
access_log /var/log/nginx/upstream-dns.log upstream_dns;
~~~

Ví dụ này giả định biến `$backend_host` đã được khai báo hợp lệ trong cấu hình, như `map` ở mục 6 hoặc `set` trong location phù hợp. Nếu không có biến đó, phải thay bằng biến thực tế. Đừng ghép đoạn log vào cấu hình chưa định nghĩa `$backend_host` rồi mong `nginx -t` thành công.

- `target` cho biết tên upstream dự định sử dụng;
- `$upstream_addr` giúp xác định IP:port thực được chọn nếu kết nối upstream đã được thực hiện;
- `$upstream_status` giúp phân biệt response/lượt thử upstream;
- `$status` cho biết mã cuối từ Nginx, không tự giải thích lỗi DNS.

Không phải lỗi nào cũng có `$upstream_addr`. Nếu runtime resolver không tìm được địa chỉ, lỗi có thể xảy ra **trước khi có upstream connection**.

### 10.5. Bước 5 — Thử thay đổi IP trong staging

Một bài test đúng cho DNS runtime:

1. Bảo đảm có một hostname ổn định và một DNS server được kiểm soát.
2. Gửi request, ghi `upstream_addr` hiện tại.
3. Thay ánh xạ DNS của hostname sang backend thử nghiệm khác; không làm gián đoạn production.
4. Xác minh DNS đã trả địa chỉ mới.
5. Theo dõi request và log qua ít nhất khoảng TTL/`valid` dự kiến, có tính thêm độ trễ cập nhật DNS trung gian.
6. Kiểm tra Nginx có dùng địa chỉ mới không, backend mới có đúng port/Host/TLS không.
7. Thử tiếp khi DNS tạm không đáp ứng và khi backend mới trả 503 để phân biệt lỗi DNS với lỗi ứng dụng.

Nếu Nginx vẫn dùng IP cũ, quay lại phân biệt hostname tĩnh/biến và kiểm tra cấu hình thực đã reload.

## 11. DNS runtime và sự khác nhau giữa availability với performance

### 11.1. TTL ngắn không chữa được backend quá tải

Khi một backend trả 503 vì bận, giảm `valid=30s` xuống `valid=1s` không giúp nếu DNS vẫn trả cùng IP hoặc service discovery không đổi danh sách endpoint. Thay đổi này còn tạo thêm truy vấn tới DNS.

Tương tự, một DNS result mới có thể trỏ tới backend chưa qua readiness check. Khi đó nhiều request vẫn lỗi 502/503 cho đến khi ứng dụng thật sẵn sàng.

### 11.2. Khi nào retry có ích?

Nginx có `proxy_next_upstream` để thử upstream khác trong một số điều kiện. Tuy nhiên với `proxy_pass` dùng biến và hostname có nhiều địa chỉ, chính sách retry/failover còn phụ thuộc cách tên được phân giải, tập địa chỉ đang có, giới hạn lượt thử và phương thức HTTP.

Đặc biệt:

- GET đọc dữ liệu có thể được thử lại có kiểm soát khi upstream lỗi.
- POST tạo đơn/thanh toán không nên bị replay tùy tiện sau khi backend có thể đã nhận request và commit.
- Upload streaming không thể mặc định replay body khi đã gửi một phần đến backend.
- `proxy_next_upstream` chỉ định khi nào có thể chuyển backend; không thay thế idempotency key, retry budget hoặc health check.

DNS runtime hỗ trợ cập nhật **địa chỉ đích**. Nó không bảo đảm một request được xử lý đúng một lần, cũng không quyết định application-level failover an toàn.

### 11.3. Connections và cache khi IP đổi

Khi DNS đổi IP, các kết nối TCP hoặc TLS **đã được thiết lập** tới backend cũ không tự biến thành kết nối tới backend mới. Long-lived requests, WebSocket connections và các cơ chế giữ kết nối cần được xét riêng.

Tương tự, cache response Nginx có thể trả nội dung đã lưu mà **không gọi backend**. Nếu thấy một GET vẫn trả dữ liệu cũ, nguyên nhân có thể là `proxy_cache` hoặc CDN cache, không nhất thiết là DNS stale.

Với WebSocket hoặc gRPC streaming kéo dài, DNS TTL hết hạn chỉ có ý nghĩa cho việc chọn đích ở những lần kết nối/request phù hợp sau đó; nó không tự di chuyển stream đang mở qua IP mới.

## 12. So sánh các lựa chọn kiến trúc

| Lựa chọn | Phù hợp khi | Hạn chế cần nhớ |
|---|---|---|
| `proxy_pass` host tĩnh | Backend có IP ổn định, reload quản lý được | Địa chỉ thường gắn với lúc nạp cấu hình trong kiểu dùng thông thường |
| `proxy_pass` host qua biến + `resolver` | Service name đổi IP, muốn cập nhật trong runtime | Cần DNS có thể truy cập, TTL/cache và kiểm soát đích an toàn |
| `upstream` tĩnh bằng IP | Muốn weights/backup/chính sách upstream rõ ràng | Thay IP cần thay cấu hình/reload |
| `upstream ... resolve` khi phiên bản hỗ trợ | Muốn nhóm upstream được cập nhật theo DNS | Điều kiện phiên bản, shared zone và resolver riêng; cần đối chiếu tài liệu |
| Kubernetes ClusterIP Service | Muốn Kubernetes đảm nhận Pod endpoint changes | Nginx thường nhìn thấy ClusterIP, không trực tiếp quyết định mọi Pod |
| Headless Service + runtime DNS | Muốn nhận tập địa chỉ Pod qua DNS | TTL, readiness, multi-address và load balancing cần đo thực tế |
| API gateway/service mesh | Cần service discovery, health, policy, observability phức tạp | Tăng thành phần vận hành và chi phí |

Không có lựa chọn nào đúng cho mọi triển khai. Cần chọn dựa trên chu kỳ thay IP, topology DNS, TLS, đặc tính health, độ dài request, giới hạn quyền kết nối và mức độ chấp nhận failover.

## 13. Bài tập thực hành kèm đáp án gợi ý

### Bài 1 — Phân giải lúc nào?

~~~nginx
location / {
    proxy_pass http://api.service.internal:9000;
}
~~~

DNS của `api.service.internal` đổi IP sau khi Nginx đã khởi động, nhưng Nginx chưa reload.

**Câu hỏi:** có thể mặc định request mới dùng IP mới không?

**Gợi ý:** Không trong cách dùng hostname tĩnh thông thường. Cần xem cơ chế DNS của cấu hình/phiên bản đang dùng, hoặc chuyển sang mô hình runtime resolver phù hợp nếu muốn cập nhật mà không reload.

### Bài 2 — Tìm lỗi thiếu resolver

~~~nginx
location / {
    set $backend_host api.service.internal;
    proxy_pass http://$backend_host:9000;
}
~~~

Nginx trả 502, error log có `no resolver defined to resolve api.service.internal`.

**Gợi ý:** Thêm `resolver` có thể truy cập được tại `http`/`server`/`location` phù hợp và `resolver_timeout`. Kiểm tra DNS từ cùng network namespace. Không tự động thay bằng DNS public cho tên nội bộ.

### Bài 3 — TTL ngắn có nghĩa hỏi DNS mỗi request?

~~~nginx
resolver 10.20.0.53 valid=10s;
~~~

**Gợi ý:** Không. Kết quả DNS có thể được cache trong khoảng hiệu lực; nhiều request trong khoảng đó có thể cùng dùng IP cũ. Sau khi hết hiệu lực, lần phân giải tiếp theo mới có cơ hội nhận địa chỉ mới.

### Bài 4 — Nhầm dấu gạch chéo khi dùng biến

~~~nginx
location /api/ {
    set $backend_host api.service.internal;
    proxy_pass http://$backend_host:9000/;
}
~~~

Client gọi `GET /api/products?id=7`, backend chỉ có handler `/api/products`.

**Gợi ý:** Khi `proxy_pass` có biến và phần URI cố định `/`, đừng mong Nginx tự giữ nguyên `/api/products?id=7` hoặc strip thành `/products?id=7` theo quy tắc host tĩnh. Cân nhắc không đưa phần URI vào `proxy_pass`, hoặc chỉ định `$request_uri`/`$uri$is_args$args` theo mục tiêu.

### Bài 5 — Khi nào $request_uri khác $uri?

Nginx rewrite `/old/items?x=1` thành `/new/items?x=1` rồi gọi:

~~~nginx
proxy_pass http://$backend_host:9000$request_uri;
~~~

**Gợi ý:** `$request_uri` vẫn giữ URI gốc `/old/items?x=1`; nếu muốn gửi URI hiện tại sau rewrite cần tạo đích từ `$uri$is_args$args` hoặc chọn cấu hình không có URI đích phù hợp.

### Bài 6 — Host upstream không đúng

Nginx phân giải đúng `api.service.internal` tới IP backend nhưng backend luôn trả 404 do web server ở đó chỉ phục vụ virtual host `api.service.internal`, trong khi Nginx gửi `Host: api.example.test`.

**Gợi ý:** Thiết lập Host HTTP theo hợp đồng backend, chẳng hạn `proxy_set_header Host $backend_host;`. DNS success và TCP connect success không chứng minh chọn đúng HTTP virtual host.

### Bài 7 — HTTPS upstream vẫn 502

~~~nginx
proxy_pass https://$backend_host:8443;
proxy_set_header Host $backend_host;
proxy_ssl_verify on;
~~~

Backend chỉ có certificate cho `api.service.internal`, nhưng Nginx chưa bật SNI/đặt đúng CA.

**Gợi ý:** Xem `proxy_ssl_server_name on;`, `proxy_ssl_name $backend_host;`, `proxy_ssl_trusted_certificate` và kết quả xác thực TLS. Host HTTP không thay thế SNI/certificate.

### Bài 8 — Truy cập host không được phép

~~~nginx
proxy_pass http://$arg_target;
~~~

**Câu hỏi:** Một client Internet có thể gây vấn đề gì?

**Gợi ý:** SSRF: client điều khiển đích mà Nginx kết nối. Thay bằng mapping hostname allowlist, kiểm soát egress, DNS tin cậy và xác thực tenant; không ghép host tùy ý từ query/header.

### Bài 9 — Kubernetes Service đã đổi Pod IP

Pod API đổi địa chỉ từ `10.2.0.17` sang `10.2.0.29` nhưng `api.default.svc.cluster.local` vẫn trả cùng ClusterIP.

**Gợi ý:** Đây có thể là hành vi bình thường của Service ClusterIP; Nginx không nhất thiết phải nhìn thấy Pod IP mới để tiếp tục hoạt động. Nếu dùng headless Service, DNS thường trả endpoint IP nên yêu cầu cập nhật khác.

### Bài 10 — Thiết kế ma trận kiểm thử

Một hệ thống Nginx Docker proxy tới tên service biến động theo deployment; có frontend TLS, backend HTTPS, một route WebSocket dài và retry giới hạn cho GET.

**Yêu cầu:** Nêu ít nhất tám tình huống thử trước triển khai.

**Gợi ý:** DNS phân giải ban đầu; service name sai; DNS không đáp ứng; A record đổi IP; IP cũ còn cache; Nginx chưa reload; IPv6-only; backend đúng IP nhưng sai port; Host HTTP sai; TLS SNI/cert sai; request có path/query; `proxy_pass` có/không phần URI; WebSocket đã mở khi IP đổi; 502 từ backend; HTTP GET retry; POST không idempotent; log upstream IP; hostname từ client bị từ chối. Quan sát các tầng DNS, TCP, TLS, HTTP và application riêng.

## 14. Checklist trước khi áp dụng vào production

- **Đích DNS:** hostname nội bộ nào được dùng? Nó có phải tên service do hệ thống quản lý không?
- **Cơ chế phân giải:** hostname tĩnh, dùng biến trong `proxy_pass` hay `upstream ... resolve` phù hợp phiên bản?
- **Resolver:** DNS IP nào Nginx truy cập được từ đúng container/Pod/host? Có độ tin cậy và bảo mật phù hợp không?
- **TTL:** cần thời gian cập nhật IP bao lâu? `valid=` có gây cache stale hoặc quá nhiều DNS query không?
- **URI:** `proxy_pass` có biến có phần URI hay không? Đã thử path, query, rewrite và slash cuối chưa?
- **Host/TLS:** backend cần Host nào? Nếu HTTPS, SNI, verify và CA đã đúng chưa?
- **Security:** đích có đến từ allowlist không? Egress policy có ngăn private target trái phép/SSRF không?
- **Availability:** DNS fail khác backend fail; timeout/retry/health-check có phù hợp phương thức HTTP và nghiệp vụ không?
- **Observability:** log có hostname đích dự kiến, `$upstream_addr`, status và DNS error chưa?
- **Triển khai:** cấu hình đã được `nginx -t`, thử request thực, reload thành công và xác minh trên mọi replica chưa?

## 15. Tổng kết

1. **Hostname tĩnh và hostname qua biến trong `proxy_pass` có vòng đời phân giải khác nhau.** Với biến, Nginx có thể dùng `resolver` để tìm địa chỉ tại runtime, thay vì phụ thuộc hoàn toàn vào thời điểm khởi động/reload.
2. **`resolver` là cấu hình DNS dành cho Nginx**, không tự giống `/etc/hosts` hay hệ thống resolver của shell. Nên kiểm tra trực tiếp từ đúng network namespace.
3. **`valid=` và TTL điều khiển cache**, không đồng nghĩa DNS được hỏi lại trên mọi request hay IP mới được dùng ngay lập tức.
4. **`proxy_pass` có biến còn ảnh hưởng URI.** Dấu `/` hoặc URI đích cố định có thể khiến Nginx gửi path khác dự kiến. Dùng `$request_uri` hoặc `$uri$is_args$args` khi cần xây URI rõ ràng.
5. **HTTP Host, TLS SNI và DNS là ba tầng riêng.** DNS đúng vẫn có thể nhận 404 do Host sai hoặc 502 do certificate/port/network.
6. **Đừng tạo open proxy.** Không dùng hostname do client tự cung cấp làm đích `proxy_pass`; cần allowlist, resolver tin cậy và giới hạn mạng đi ra.
7. **DNS runtime không thay health check, load balancing hoặc idempotency.** Đổi IP không đảm bảo backend khỏe, request có thể retry an toàn hay stream đang mở tự chuyển sang endpoint mới.
8. **Phải đo bằng request thật.** `nginx -t` chỉ kiểm tra cấu hình; hãy đối chiếu DNS answer, IP upstream thực tế, response và log sau khi thay IP hoặc xảy ra lỗi.

Khi thiết kế reverse proxy cho môi trường có backend thay địa chỉ thường xuyên, điểm cốt lõi không chỉ là “bật DNS runtime” mà là **chọn đúng cơ chế phân giải, giới hạn cache hợp lý, giữ nguyên ngữ nghĩa URI/Host/TLS và xác minh được kết quả qua log**.

**Tài liệu tham khảo chính thức để kiểm tra theo phiên bản triển khai:**

- [Nginx HTTP proxy module — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [Nginx HTTP core module — resolver](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver)
- [Nginx HTTP core module — resolver_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver_timeout)
- [Nginx HTTP upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
