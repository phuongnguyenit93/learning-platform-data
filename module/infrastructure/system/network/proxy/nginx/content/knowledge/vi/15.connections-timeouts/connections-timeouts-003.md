# Giới hạn thời gian sống và số yêu cầu trên kết nối

## 1. Bài toán: một kết nối có thể phục vụ nhiều request

Nginx thường giữ một kết nối HTTP mở sau khi đã trả response để client gửi request tiếp theo mà không phải thiết lập TCP/TLS connection mới. Cơ chế này được gọi là **HTTP keep-alive** hoặc persistent connection. Nó giảm chi phí handshake, giảm độ trễ và hữu ích khi browser/API client gửi nhiều request tới cùng hostname.

Nhưng giữ connection quá lâu có thể làm tăng số socket idle và file descriptor; đóng quá sớm lại làm client phải kết nối và bắt tay TLS thường xuyên. Một connection cũng không nên phục vụ vô hạn request nếu cần luân chuyển tài nguyên hoặc triển khai backend mới.

Với reverse proxy, Nginx quản lý hai chặng kết nối độc lập:

~~~text
Browser / API client
       │
       │ Client -> Nginx
       │ keepalive_timeout
       │ keepalive_requests
       │ keepalive_time
       ▼
     Nginx
       │
       │ Nginx -> upstream
       │ keepalive pool
       │ keepalive_timeout / requests / time
       ▼
Backend service
~~~

Các giới hạn phía client không tự động áp dụng cho kết nối Nginx → backend. Client có thể giữ kết nối tới Nginx trong 60 giây idle, trong khi Nginx giữ kết nối nhàn rỗi tới backend trong 20 giây. Một request được nhận trên client connection có thể được chuyển qua một upstream connection khác.

Bài thuộc chương **Kết nối và timeout** của mô-đun **NETWORK_PROXY_NGINX**, gắn với thực hành Nginx làm web server và reverse proxy trước virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS. Keep-alive cũng ảnh hưởng đến WebSocket, gRPC, cache, rate limit, logging và chẩn đoán lỗi backend.

**Mục tiêu học tập:**

1. Phân biệt thời gian idle, tuổi thọ tối đa và số request tối đa trên một keep-alive connection.
2. Cấu hình `keepalive_timeout`, `keepalive_requests` và `keepalive_time` ở phía client.
3. Bật tái sử dụng kết nối Nginx → upstream bằng `keepalive` và hiểu giới hạn của pool.
4. Phân biệt keep-alive với `worker_connections`, `limit_conn` và TCP keepalive.
5. Ước lượng nhu cầu connection/file descriptor và nhận biết dấu hiệu quá tải.
6. Kiểm thử connection reuse, HTTP/2, timeout và đóng kết nối bằng curl, log và metric.

## 2. Ba giới hạn khác nhau trên một keep-alive connection

| Chỉ thị | Giới hạn điều gì? | Câu hỏi cần trả lời |
|---|---|---|
| `keepalive_timeout` | Khoảng thời gian connection idle được giữ mở | Sau response, Nginx chờ bao lâu nếu client không gửi request mới? |
| `keepalive_requests` | Số request được xử lý qua một connection | Một connection được phục vụ tối đa bao nhiêu request? |
| `keepalive_time` | Thời gian tối đa connection được dùng để xử lý request | Connection có thể tiếp tục được tái sử dụng trong bao lâu trước khi retire? |

Ví dụ:

~~~nginx
keepalive_timeout 65s;
keepalive_requests 1000;
keepalive_time 1h;
~~~

- Nếu client không gửi request mới trong khoảng idle timeout, Nginx có thể đóng connection sau 65 giây.
- Nếu connection đã phục vụ đến giới hạn 1000 request, Nginx sẽ đóng connection sau khi xử lý request đạt giới hạn theo quy tắc của chỉ thị.
- Nếu connection đã được sử dụng đến tuổi thọ 1 giờ, Nginx sẽ đóng nó sau lần xử lý request tiếp theo phù hợp; đây không phải bộ hẹn giờ cắt ngang một request đang chạy.

**Không chỉ thị nào trong ba chỉ thị này là deadline tổng của một request.** Request upload hoặc response kéo dài vẫn chịu các timeout đọc/ghi riêng. Cần phân biệt vòng đời connection với thời gian xử lý request.

## 3. keepalive_timeout phía client → Nginx

### 3.1. Chức năng

Trong ngữ cảnh `http`, `server` hoặc `location`:

~~~nginx
keepalive_timeout 65s;
~~~

`keepalive_timeout` quy định thời gian Nginx giữ một kết nối client idle sau khi hoàn thành request. Giá trị mặc định thường gặp là 75 giây; cần kiểm tra tài liệu đúng phiên bản và cấu hình thực tế.

~~~text
Client                         Nginx
   │ GET /a                       │
   ├─────────────────────────────>│
   │ 200 OK                       │
   │<─────────────────────────────┤
   │                              │
   │       Connection idle        │
   │<============================>│
   │                              │
   │ GET /b trước timeout         │
   ├─────────────────────────────>│
   │ 200 OK                       │
   │<─────────────────────────────┤
   │                              │
   │ Idle quá lâu                 │
   │<──────── connection close ───┤
~~~

Nếu request tiếp theo đến trước khi connection hết idle timeout, connection có thể được tái sử dụng. Nếu client không gửi request mới trong khoảng thời gian được cấu hình, Nginx đóng connection.

### 3.2. Tham số thứ hai và header Keep-Alive

Có thể cấu hình:

~~~nginx
keepalive_timeout 65s 60s;
~~~

- Giá trị thứ nhất là thời gian Nginx giữ connection idle ở phía server.
- Giá trị thứ hai điều khiển giá trị timeout trong response header `Keep-Alive: timeout=...` nếu header này được gửi.

Giá trị quảng bá cho client nên ngắn hơn hoặc bằng thời gian server dự kiến giữ connection, có tính đến điều kiện vận hành. Header `Keep-Alive` chỉ là thông tin gợi ý cho peer; nó không bảo đảm proxy trung gian giữ connection chính xác tới thời điểm đó.

### 3.3. Khi nào tăng hoặc giảm?

**Giữ lâu hơn** có thể hữu ích khi browser tải nhiều tài nguyên cùng hostname, API client gửi nhiều request liên tiếp hoặc TLS handshake tốn chi phí. **Giữ ngắn hơn** có thể hữu ích khi nhiều client mở connection nhưng ít gửi request tiếp theo, load balancer có idle timeout ngắn hơn hoặc hệ thống cần luân chuyển connection thường xuyên.

Đặt quá ngắn làm tăng TCP/TLS handshake và độ trễ. Đặt quá dài có thể giữ nhiều socket idle, nhất là khi có nhiều client không hoạt động.

### 3.4. Giá trị 0

~~~nginx
keepalive_timeout 0;
~~~

Giá trị 0 tắt việc giữ kết nối client ở trạng thái HTTP keep-alive sau response; client thường phải mở connection mới cho request kế tiếp. Đây không phải cách xử lý chung cho mọi lỗi kết nối. Nếu chỉ muốn giới hạn thời gian idle, chọn một khoảng phù hợp thay vì vô hiệu connection reuse.

## 4. keepalive_requests: giới hạn số request trên một connection

### 4.1. Chức năng

~~~nginx
keepalive_requests 1000;
~~~

Chỉ thị đặt số request tối đa được xử lý qua một keep-alive connection. Giá trị mặc định thường gặp trong các phiên bản hiện đại là 1000; hãy đối chiếu tài liệu của đúng bản Nginx đang dùng.

Khi đạt ngưỡng, Nginx đóng connection sau khi xử lý request tương ứng theo quy tắc của chỉ thị. Client có thể mở connection mới cho request tiếp theo.

~~~text
Connection A
  Request 1
  Request 2
  ...
  Request 1000
      │
      └── Nginx retire connection A

Connection B
  Request 1001
  Request 1002
  ...
~~~

### 4.2. Vì sao không đặt con số cực lớn?

Một keep-alive connection sống lâu có thể giữ lại tài nguyên và trạng thái liên quan trong worker. Giới hạn request giúp connection được luân chuyển định kỳ. Nếu đặt quá cao, bộ nhớ sử dụng trên mỗi connection có thể tăng; nếu đặt quá thấp, client phải mở connection mới thường xuyên và mất lợi ích keep-alive.

Ví dụ `keepalive_requests 1;` gần như loại bỏ lợi ích tái sử dụng HTTP connection cho request tuần tự.

### 4.3. Đây là số request, không phải tốc độ

`keepalive_requests 1000` không có nghĩa là 1000 request mỗi giây, 1000 MiB dữ liệu, 1000 request đồng thời hoặc 1000 request cho mỗi user. Nó giới hạn **số request trên một connection**.

Một connection có thể xử lý nhiều request nhỏ hoặc request có body lớn. Chỉ thị này không thay thế `client_max_body_size`, rate limiting hay concurrency limit.

## 5. keepalive_time: tuổi thọ tối đa của connection

### 5.1. Khác idle timeout

~~~nginx
keepalive_time 1h;
~~~

`keepalive_time` giới hạn khoảng thời gian tối đa mà các request có thể được xử lý qua một keep-alive connection. Khi đạt thời gian đó, connection được đóng sau lần xử lý request tiếp theo phù hợp.

- `keepalive_timeout` đo khoảng idle sau khi xử lý request.
- `keepalive_time` giới hạn tuổi thọ sử dụng connection tính theo thời gian.
- `keepalive_requests` giới hạn số request trên connection.

~~~text
10:00  Connection A bắt đầu được sử dụng
10:05  Request 1 hoàn tất
10:10  Request 2 hoàn tất
...
11:00  Connection đạt keepalive_time
11:02  Request tiếp theo hoàn tất; connection được retire
       Client mở connection mới khi cần
~~~

Đây là sơ đồ minh họa, không phải quy tắc cắt ngang request đang chạy tại đúng 11:00. Chỉ thị cho phép request hoàn tất rồi connection được đóng theo cơ chế của Nginx.

### 5.2. Vì sao giới hạn tuổi thọ?

Giới hạn này giúp luân chuyển connection, giảm việc giữ một socket quá lâu và hỗ trợ thay đổi backend/certificate/policy dần theo thời gian. Tuy nhiên, nó không tự thực hiện health check, không kiểm tra certificate mới trên một TLS session đang mở và không chuyển connection sang backend mới. Connection đã thiết lập vẫn thuộc peer ban đầu cho đến khi đóng.

### 5.3. Kiểm tra phiên bản

`keepalive_time` có yêu cầu phiên bản Nginx tương ứng; không nên giả định bản cài cũ có chỉ thị này.

~~~bash
nginx -v
nginx -V
~~~

Đối chiếu tài liệu của binary đang triển khai và chạy `nginx -t`. Nếu bản Nginx không nhận chỉ thị, không thay bằng `keepalive_timeout` vì hai chỉ thị không cùng ngữ nghĩa.

## 6. Upstream keepalive: tái sử dụng kết nối Nginx → backend

### 6.1. Bật pool idle upstream

Muốn tái sử dụng HTTP upstream connection, cần cấu hình nhóm `upstream` với `keepalive` và thiết lập proxy HTTP phù hợp.

~~~nginx
upstream app_backend {
    server 10.20.0.11:9000;
    server 10.20.0.12:9000;

    keepalive 32;
}

server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_pass http://app_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
~~~

`keepalive 32` tạo cache tối đa 32 **kết nối idle** tới upstream trong mỗi worker process cho nhóm upstream này. Nó không giới hạn tổng số kết nối active tới backend.

Để HTTP/1.1 connection reuse hoạt động như dự kiến, cần tránh gửi `Connection: close` tới upstream. Cặp cấu hình thường dùng:

~~~nginx
proxy_http_version 1.1;
proxy_set_header Connection "";
~~~

Một số phiên bản Nginx mới đã thay đổi mặc định `proxy_http_version`; khai báo tường minh giúp cấu hình rõ ràng và tương thích hơn với những bản đang triển khai. Nếu location cần WebSocket Upgrade, phải dùng cấu hình Upgrade/Connection riêng, không xóa header một cách máy móc.

### 6.2. keepalive 32 không phải giới hạn 32 kết nối tổng

Chỉ thị `keepalive 32` có nghĩa Nginx giữ tối đa 32 connection **idle trong cache của mỗi worker** cho nhóm upstream. Khi tải cao, worker vẫn có thể mở nhiều connection active hơn con số 32; khi request hoàn tất, một số connection có thể được đưa vào cache nếu còn chỗ.

Nếu Nginx có 4 worker, số connection idle được cache về lý thuyết có thể lên tới khoảng 4 × 32 = 128 cho upstream group đó, cộng với các connection active và giới hạn khác. Đây chỉ là ước lượng theo worker và pool, không phải hard cap tổng socket của backend.

Khi pool idle đầy, connection idle ít được dùng nhất có thể bị đóng để nhường chỗ. Connection active không bị đóng chỉ vì số cache idle đã đạt ngưỡng.

### 6.3. Upstream keepalive không thay thế load balancing

Nginx vẫn chọn upstream peer theo thuật toán đã cấu hình, ví dụ round robin hoặc `least_conn`. Pool keepalive giúp tái sử dụng socket tới peer đã chọn; nó không tự tạo sticky session hoặc bảo đảm mọi request tiếp theo từ cùng client tới cùng backend.

Nếu ứng dụng cần session affinity, phải dùng chính sách cân bằng tải tương ứng. Không dựa vào connection reuse để bảo đảm request tiếp theo tới đúng node theo logic nghiệp vụ.

## 7. Các giới hạn upstream keepalive

Trong `upstream` block có thể cấu hình:

~~~nginx
upstream app_backend {
    server 10.20.0.11:9000;
    server 10.20.0.12:9000;

    keepalive 32;
    keepalive_requests 500;
    keepalive_time 30m;
    keepalive_timeout 20s;
}
~~~

| Chỉ thị trong upstream | Ý nghĩa |
|---|---|
| `keepalive 32` | Số connection idle tối đa được cache trong mỗi worker |
| `keepalive_requests 500` | Số request tối đa được phục vụ qua một upstream keepalive connection |
| `keepalive_time 30m` | Thời gian tối đa connection được dùng để xử lý request trước khi retire |
| `keepalive_timeout 20s` | Thời gian một upstream connection idle được giữ trong cache |

Các chỉ thị cùng tên trong `http`/`server` và trong `upstream` áp dụng cho **hai chặng khác nhau**. Giá trị mặc định và phiên bản hỗ trợ phụ thuộc bản Nginx; hãy kiểm tra tài liệu đúng binary trước khi triển khai.

### 7.1. Đồng bộ idle timeout với backend

Giả sử backend hoặc load balancer phía sau đóng idle connection sau 30 giây. Nếu Nginx giữ connection idle trong cache 60 giây, có thể xảy ra:

~~~text
Nginx                         Backend
  │ connection idle             │
  │<===========================>│
  │                             │
  │                     đóng socket sau 30s
  │<──────── TCP close/reset ───X
  │
  │ Nginx vẫn có entry cache cũ
  │ request sau chọn connection đó
  ├──────── ghi request ───────>X
  │
  └── lỗi kết nối / retry theo policy
~~~

Một cách cấu hình là để idle timeout của Nginx ngắn hơn timeout backend/LB, có khoảng an toàn:

~~~nginx
upstream app_backend {
    server 10.20.0.11:9000;
    keepalive 32;
    keepalive_timeout 20s;
}
~~~

Không có một giá trị chung cho mọi hệ thống. Cần biết timeout của backend, service mesh, load balancer và firewall; race vẫn có thể xảy ra khi hai đầu đóng gần như đồng thời.

### 7.2. Upstream keepalive qua HTTPS

~~~nginx
upstream secure_backend {
    server 10.20.0.11:8443;
    keepalive 32;
}

location / {
    proxy_pass https://secure_backend;
    proxy_http_version 1.1;
    proxy_set_header Connection "";

    proxy_ssl_server_name on;
    proxy_ssl_name app.internal.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
}
~~~

Nginx có thể tái sử dụng kết nối TLS upstream đang idle trong pool. Khi connection đã được thiết lập, nhiều request có thể đi qua cùng connection mà không phải thực hiện TLS handshake mới cho từng request.

TLS session resumption và HTTP keepalive connection reuse là hai cơ chế khác nhau:

- **HTTP keepalive reuse:** tái sử dụng cùng TCP/TLS connection cho nhiều request.
- **TLS session resumption:** thiết lập một TLS connection mới nhưng có thể nối lại session để giảm chi phí handshake.

Thay certificate trên backend không làm mọi connection TLS đang mở lập tức nhận certificate mới. Cần có chiến lược retire/rotation connection và kiểm tra connection mới sau thay đổi.

## 8. Cấu hình mẫu cho cả hai phía connection

Đây là cấu hình độc lập minh họa inbound và upstream; địa chỉ, certificate và đường dẫn phải thay theo môi trường:

~~~nginx
worker_processes auto;

events {
    worker_connections 4096;
}

http {
    upstream app_backend {
        server 10.20.0.11:9000;
        server 10.20.0.12:9000;

        # Pool upstream: mỗi worker giữ tối đa 32 connection idle.
        keepalive 32;
        keepalive_requests 500;
        keepalive_time 30m;
        keepalive_timeout 20s;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;
        ssl_protocols TLSv1.2 TLSv1.3;

        # Client -> Nginx.
        keepalive_timeout 65s 60s;
        keepalive_requests 1000;
        keepalive_time 1h;

        location / {
            proxy_pass http://app_backend;

            # Nginx -> upstream HTTP/1.1 reuse.
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host app.internal.test;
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

### 8.1. Đọc theo từng chặng

| Cấu hình | Kết nối | Tác động |
|---|---|---|
| `keepalive_timeout 65s 60s` trong server | Client → Nginx | Idle timeout và giá trị timeout quảng bá |
| `keepalive_requests 1000` trong server | Client → Nginx | Số request tối đa trên một client connection |
| `keepalive_time 1h` trong server | Client → Nginx | Tuổi thọ sử dụng tối đa client connection |
| `keepalive 32` trong upstream | Nginx → backend | Số connection idle được cache mỗi worker |
| `keepalive_timeout 20s` trong upstream | Nginx → backend | Idle timeout của connection trong pool |
| `keepalive_requests 500` trong upstream | Nginx → backend | Số request tối đa trên một upstream connection |
| `keepalive_time 30m` trong upstream | Nginx → backend | Tuổi thọ tối đa upstream connection |
| `proxy_connect_timeout` | Nginx → backend | Thời gian thiết lập kết nối |
| `proxy_send_timeout` | Nginx → backend | Khoảng chờ giữa các lần ghi request |
| `proxy_read_timeout` | Backend → Nginx | Khoảng chờ giữa các lần đọc response |

### 8.2. Điều kiện trước khi áp dụng

- Certificate và private key phải tồn tại, đúng hostname và được bảo vệ.
- Backend phải lắng nghe đúng địa chỉ/port; firewall và routing cho phép kết nối.
- Host gửi tới backend phải phù hợp virtual host của ứng dụng.
- Timeout cần tương thích với client, CDN/LB, service mesh và backend.
- `worker_connections 4096` cần phù hợp giới hạn file descriptor và tài nguyên.
- WebSocket, gRPC, upload dài hoặc response streaming cần đánh giá riêng.
- Kiểm tra phiên bản Nginx trước khi dùng `keepalive_time` và các chỉ thị upstream tương ứng.

## 9. worker_connections và file descriptor

### 9.1. worker_connections không phải số client tối đa đơn giản

~~~nginx
events {
    worker_connections 4096;
}
~~~

`worker_connections` giới hạn số kết nối đồng thời mà **mỗi worker process** có thể mở. Nó bao gồm cả client connection và upstream connection, không chỉ socket browser.

Một request đang được reverse proxy có thể cần một client socket và một upstream socket. Ngoài ra, Nginx còn dùng socket listener, DNS, cache hoặc các hoạt động nội bộ khác. Vì vậy, không thể tính số client tối đa đơn giản bằng `worker_processes × worker_connections`.

### 9.2. Ước lượng sơ bộ

Giả sử có 4 worker, mỗi worker `worker_connections 4096`:

~~~text
Tổng slot kết nối cấu hình lý thuyết = 4 x 4096 = 16384
~~~

Nếu phần lớn request proxied cần đồng thời một client socket và một upstream socket, số request đang hoạt động có thể bị giới hạn thấp hơn đáng kể so với 16.384. Idle upstream keepalive connections cũng tiêu thụ connection slot. Listener, cache và các socket khác cũng cần tài nguyên.

Đây là ước lượng capacity, không phải cam kết số concurrent users. Cần kiểm tra file descriptor, memory, connection reuse, traffic mix, HTTP/2 và module đang bật.

### 9.3. worker_rlimit_nofile và giới hạn hệ điều hành

~~~nginx
worker_rlimit_nofile 8192;

events {
    worker_connections 4096;
}
~~~

`worker_rlimit_nofile` đặt giới hạn số file descriptor mà worker có thể sử dụng theo cơ chế hệ điều hành. Giới hạn thực còn chịu ảnh hưởng của service manager, container, user limits và kernel.

Nếu `worker_connections` lớn hơn số file descriptor có thể cấp, cấu hình số cao không tạo thêm khả năng mở socket. Kiểm tra ulimit/limit của tiến trình thực tế và log khi khởi động.

### 9.4. Dấu hiệu quá tải

| Dấu hiệu | Ý nghĩa có thể | Việc kiểm tra |
|---|---|---|
| `worker_connections are not enough` | Worker chạm giới hạn connection slot | Active/idle connections, worker_connections |
| `Too many open files` | File descriptor cạn hoặc giới hạn OS thấp | worker_rlimit_nofile, systemd/container limits |
| Upstream connect timeout/error | Backend/network không đáp ứng hoặc thiếu socket | Backend capacity, network, pool |
| Nhiều idle connection | Keepalive timeout dài hoặc client không tái sử dụng | Phân biệt client idle và upstream idle |
| CPU thấp nhưng connection cao | Nhiều socket chờ I/O hoặc client idle | Connection state, latency, concurrency |

Tăng `worker_connections` mà không kiểm tra file descriptor và backend capacity có thể chỉ chuyển nút thắt sang nơi khác.

## 10. HTTP/2 và kết nối nhiều luồng

### 10.1. Một TCP connection có thể mang nhiều request đồng thời

HTTP/1.1 keepalive thường tái sử dụng connection cho các request theo cơ chế tuần tự trên cùng connection. HTTP/2 hỗ trợ multiplexing: nhiều stream/request có thể cùng hoạt động trên một TCP/TLS connection.

~~~text
Một HTTP/2 connection
       │
       ├── Stream 1: GET /index
       ├── Stream 3: GET /app.js
       ├── Stream 5: GET /style.css
       ├── Stream 7: GET /api/user
       └── Stream 9: GET /api/orders
~~~

Điều này giảm số TCP connection cần thiết cho nhiều request đồng thời từ cùng client. Nhưng mỗi stream vẫn tiêu thụ tài nguyên ở Nginx và upstream.

### 10.2. keepalive_requests vẫn có ý nghĩa

`keepalive_requests` giới hạn số request được xử lý qua một keep-alive connection. Với HTTP/2, một connection có thể phục vụ nhiều stream; không hiểu chỉ thị này là số TCP connection hoặc số stream đồng thời tối đa.

Số stream đồng thời là vấn đề riêng của HTTP/2, có thể được điều khiển bởi giới hạn giao thức/cấu hình như `http2_max_concurrent_streams` trong những phiên bản hỗ trợ. Giới hạn này khác với tuổi thọ hoặc số request tổng trên connection.

### 10.3. Idle timeout và stream đang chạy

Một HTTP/2 connection có thể đang có stream hoạt động. Idle timeout của connection không nên được hiểu là bộ đếm hủy mọi stream đang chạy sau cùng số giây. Các request/stream còn hoạt động có thể có timeout đọc/ghi riêng và việc đóng connection cần tuân thủ giao thức.

HTTP/3 dựa trên QUIC/UDP; không áp dụng mọi giả định TCP của HTTP/1.1/2 một cách máy móc. Kiểm tra khả năng và chỉ thị của đúng phiên bản Nginx khi triển khai HTTP/3.

## 11. keepalive khác limit_conn và rate limiting

### 11.1. keepalive điều khiển vòng đời/reuse

`keepalive_timeout` và `keepalive_requests` quyết định khi nào connection được giữ hoặc retire. Chúng không có nghĩa mỗi IP chỉ được mở 10 connection hoặc mỗi user chỉ có 100 request mỗi phút.

Nếu cần giới hạn concurrency theo key, có thể dùng `limit_conn`:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;

    server {
        location /api/ {
            limit_conn perip 20;
            proxy_pass http://app_backend;
        }
    }
}
~~~

`limit_conn` kiểm soát mức kết nối/request đồng thời theo cơ chế module và key đã chọn. Trong HTTP/2 và HTTP/3, mỗi request đồng thời được tính như một connection cho mục đích chỉ thị này. Đối chiếu tài liệu đúng phiên bản và chọn key theo danh tính đáng tin cậy.

### 11.2. limit_req giới hạn tốc độ request

~~~nginx
limit_req_zone $binary_remote_addr zone=req_per_ip:10m rate=10r/s;

server {
    location /api/ {
        limit_req zone=req_per_ip burst=20 nodelay;
        proxy_pass http://app_backend;
    }
}
~~~

`limit_req` giới hạn tốc độ request theo key. Nó khác:

- `keepalive_requests`: tổng request trên một connection;
- `keepalive_timeout`: thời gian idle connection;
- `limit_conn`: mức đồng thời;
- `client_max_body_size`: kích thước request body;
- `proxy_read_timeout`: khoảng chờ đọc response upstream.

Không dùng keepalive request count như một hình thức rate limit. Client có thể mở connection mới để tiếp tục request sau khi connection cũ đạt ngưỡng.

## 12. TCP keepalive không phải HTTP keep-alive

Tên gọi dễ gây nhầm lẫn:

| Cơ chế | Lớp | Mục tiêu |
|---|---|---|
| HTTP keep-alive | HTTP/application connection reuse | Giữ connection để gửi nhiều request |
| TCP keepalive probes | TCP/socket option | Phát hiện peer hoặc đường truyền không phản hồi sau thời gian idle |
| TLS session resumption | TLS | Giảm chi phí handshake khi tạo kết nối TLS mới |

Nginx có chỉ thị `proxy_socket_keepalive` cho socket kết nối tới upstream trong các cấu hình phù hợp:

~~~nginx
location / {
    proxy_pass http://app_backend;
    proxy_socket_keepalive on;
}
~~~

Chỉ thị này bật TCP keepalive socket option cho kết nối upstream. Nó **không** tạo HTTP persistent connection pool, không thay `keepalive 32` và không điều khiển số request trên một connection.

Thời điểm gửi TCP keepalive probe và số lần thử thường phụ thuộc kernel/hệ điều hành. Bật socket keepalive không có nghĩa phát hiện dead peer ngay sau vài giây nếu OS vẫn đặt chu kỳ probe dài.

## 13. Connection idle, deploy và backend thay đổi

### 13.1. Client idle connection

Client có thể giữ kết nối đến Nginx sau khi hoàn tất response. Khi `keepalive_timeout` hết, Nginx đóng connection. Client nên xử lý trường hợp socket đã đóng và tạo connection mới cho request kế tiếp.

Không giả định client luôn nhận được sự kiện đóng đồng bộ; mạng, NAT hoặc load balancer có thể đóng trước, hoặc client có thể gửi request đúng lúc peer đang retire connection.

### 13.2. Upstream idle connection

Nginx giữ connection tới backend trong cache idle. Backend, load balancer hoặc firewall có thể đóng connection theo idle timeout riêng. Vì vậy cần phối hợp thời gian:

~~~text
Nginx upstream keepalive_timeout = 20s
Backend/LB idle timeout         = 30s
~~~

Đây là ví dụ có khoảng đệm, không phải giá trị bắt buộc. Nếu backend đóng sau 10 giây nhưng Nginx giữ 60 giây, có nguy cơ reuse socket đã bị peer đóng. Nếu Nginx giữ quá ngắn, tỷ lệ reuse giảm và số lần connect tăng.

### 13.3. Backend deploy hoặc thay IP

- Connection active đang xử lý request không tự chuyển sang backend mới.
- Connection idle trong pool có thể vẫn trỏ tới IP/backend cũ cho đến khi được đóng hoặc loại khỏi cache.
- `keepalive_time` và `keepalive_timeout` giúp retire connection theo thời gian, nhưng không phải service discovery.
- Readiness, health check và chính sách drain của backend/LB vẫn cần thiết.

Khi rolling deployment, backend nên ngừng nhận connection mới, cho request đang chạy hoàn tất trong giới hạn drain rồi đóng connection cũ có kiểm soát. Đổi DNS TTL không xử lý các TCP connection đã mở.

### 13.4. Connection reuse không phải sticky session

Một HTTP connection có thể tiếp tục tới cùng backend trong thời gian tồn tại, nhưng client có thể mở nhiều connection; nhiều request cũng có thể được multiplex hoặc cân bằng tải theo cơ chế riêng. Không lưu session nghiệp vụ chỉ trong bộ nhớ cục bộ backend rồi dựa vào keepalive để bảo đảm request tiếp theo tới đúng node.

Dùng session store dùng chung, token hoặc affinity được thiết kế rõ ràng khi cần.

## 14. Logging và quan sát connection

Nginx cung cấp các biến hữu ích:

- `$connection`: số thứ tự connection được cấp.
- `$connection_requests`: số request đã được xử lý qua connection hiện tại.
- `$connection_time`: thời gian từ khi connection được thiết lập đến khi ghi log request, trong các phiên bản hỗ trợ.
- `$request_time`: thời gian xử lý request theo định nghĩa của Nginx.
- `$upstream_addr` và `$upstream_status`: backend và kết quả upstream.

Ví dụ log format đặt trong `http`:

~~~nginx
log_format connection_audit
    'time=$time_iso8601 '
    'conn=$connection conn_reqs=$connection_requests '
    'conn_time=$connection_time '
    'remote=$remote_addr host=$host '
    'request="$request" status=$status '
    'request_time=$request_time '
    'upstream="$upstream_addr" upstream_status="$upstream_status"';

server {
    listen 8080;
    server_name app.example.test;

    access_log /var/log/nginx/connection-audit.log connection_audit;

    keepalive_timeout 65s;
    keepalive_requests 1000;
    keepalive_time 1h;

    location / {
        proxy_pass http://app_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
~~~

### 14.1. Đọc log

~~~text
conn=41 conn_reqs=1 conn_time=0.012 status=200 request_time=0.010
conn=41 conn_reqs=2 conn_time=1.240 status=200 request_time=0.008
conn=41 conn_reqs=3 conn_time=5.612 status=200 request_time=0.011
conn=42 conn_reqs=1 conn_time=0.004 status=200 request_time=0.003
~~~

Các dòng có cùng `conn` cho thấy request được ghi nhận trên cùng một client connection. `conn_reqs` tăng cho thấy connection đã phục vụ nhiều request.

`$connection_time` là tuổi connection tại thời điểm ghi log, không phải thời gian idle trước request. Nó cũng không nói trực tiếp upstream connection nào được tái sử dụng; muốn quan sát pool upstream cần metric/log backend hoặc telemetry phù hợp.

### 14.2. Metric cần theo dõi

- Nginx active/reading/writing/waiting connections (ví dụ qua stub status nếu module được bật).
- Số file descriptor của worker và trạng thái socket.
- Số connection active/idle tới từng upstream.
- Connection rate và TLS handshake rate.
- Tỷ lệ request/connection, tuổi connection, lỗi connect/reset/timeout.
- CPU, memory, network retransmission và backend connection pool.

Một chỉ số như `waiting` cao không tự chứng minh lỗi; cần xem traffic pattern, HTTP version, keepalive timeout và tải backend.

## 15. Kiểm thử connection reuse bằng curl

### 15.1. Nhiều request HTTP/1.1

Với server hỗ trợ HTTP/1.1 keep-alive, thử nhiều URL cùng host:

~~~bash
curl -v --http1.1 \
  http://127.0.0.1:8080/health \
  http://127.0.0.1:8080/catalog \
  http://127.0.0.1:8080/profile
~~~

Quan sát verbose output để tìm thông báo tái sử dụng connection, ví dụ `Re-using existing connection`, hoặc log Nginx có cùng `$connection` nhưng `$connection_requests` tăng.

Curl có thể mở connection mới tùy server response, redirect, option và cách build; không suy luận chỉ từ việc ba URL nằm trong cùng một lệnh.

### 15.2. Buộc đóng connection

~~~bash
curl -v --http1.1 \
  -H 'Connection: close' \
  http://127.0.0.1:8080/health
~~~

Request với `Connection: close` yêu cầu đóng connection sau response. So sánh log với request không có header này.

### 15.3. Thử giới hạn số request

Trong lab, đặt:

~~~nginx
keepalive_requests 3;
~~~

Gửi nhiều request tuần tự trên cùng connection. Quan sát Nginx retire connection sau khi đạt giới hạn và client mở connection mới cho request tiếp theo.

Để test đáng tin, dùng một client giữ connection và gửi từng request, hoặc xem log `$connection`/`$connection_requests`. Một lệnh curl nhiều URL có thể tự mở connection khác tùy response, nên phải xác nhận log.

### 15.4. Thử idle timeout

Đặt `keepalive_timeout 5s;` trong lab. Gửi request, chờ lâu hơn 5 giây rồi gửi request tiếp theo. Quan sát connection cũ đóng và request sau cần connection mới.

Thời gian thực có thể chịu ảnh hưởng scheduler, client, intermediary và TCP; mục tiêu là xác nhận hành vi idle close, không đòi đóng chính xác từng mili giây.

### 15.5. Thử upstream keepalive

Access log frontend với `$connection_requests` chỉ phản ánh **client connection**. Nó không chứng minh upstream connection reuse. Để kiểm tra chặng upstream:

- Xem log connection/request phía backend.
- Đo số TCP connect mới tới backend.
- Quan sát socket trên máy backend hoặc proxy.
- So sánh khi có/không có `keepalive` trong upstream, `proxy_http_version 1.1` và `proxy_set_header Connection ""`.
- Giữ traffic, backend và concurrency tương tự trong hai lượt đo.

### 15.6. Cảnh báo về curl --keepalive-time

Tùy chọn curl `--keepalive-time` điều khiển thời gian cho TCP keepalive probes trên socket khi được bật/hỗ trợ; nó **không** điều khiển HTTP `keepalive_timeout` của Nginx. Tương tự `--no-keepalive` của curl liên quan TCP keepalive, không phải yêu cầu HTTP `Connection: close`.

Để kiểm tra HTTP keep-alive, dùng nhiều request trên cùng client connection, verbose log và Nginx connection variables. Để kiểm tra TCP keepalive, quan sát socket option/OS và hành vi probe riêng.

## 16. Tối ưu theo loại traffic

| Loại traffic | Điểm cần cân nhắc | Cấu hình/quan sát |
|---|---|---|
| Website nhiều tài nguyên cùng host | Giữ client connection đủ lâu để tái sử dụng | `keepalive_timeout`, `keepalive_requests` |
| API request ngắn, lưu lượng cao | Giảm connect/TLS overhead nhưng tránh socket idle quá lâu | Client và upstream keepalive, connection rate |
| Mobile client mạng thay đổi | NAT/LB có thể đóng idle connection trước Nginx | Timeout ở mọi tầng, retry an toàn |
| Backend có connection setup đắt | Pool upstream giúp tái sử dụng | `keepalive`, HTTP/1.1, backend idle timeout |
| Backend giới hạn connection thấp | Pool idle quá lớn có thể giữ nhiều socket | Số worker × keepalive cache, active connections |
| WebSocket | Connection sống lâu và mang nhiều message | Timeout, drain, giới hạn concurrency |
| gRPC streaming | Stream dài trên HTTP/2 | Deadline, stream limit, graceful drain |
| Upload lớn | Request có thể kéo dài theo body | Body timeout, proxy send timeout, buffering và cleanup |
| Backend rolling deploy | Connection cũ có thể tồn tại sau khi đổi node | Drain, retire connection, health/readiness |

Không có bộ giá trị keepalive tối ưu cho mọi traffic. Tách server/location hoặc upstream group theo workload nếu chính sách khác nhau đáng kể; tránh tạo nhiều pool chỉ vì tuning nhỏ chưa có số liệu chứng minh.

## 17. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Client mở kết nối mới gần như mỗi request | Header Connection close, keepalive_timeout 0, peer đóng connection | Curl verbose, response header, Nginx config |
| Nhiều client idle giữ socket | keepalive_timeout quá dài hoặc client không tái sử dụng | Connection states, active/waiting, timeout |
| Upstream có nhiều TCP connect dù request dày | Chưa cấu hình upstream keepalive hoặc Connection close | `keepalive`, `proxy_http_version`, header Connection |
| Upstream stale connection/reset | Nginx giữ idle lâu hơn backend/LB | So sánh idle timeout hai đầu, error log |
| Worker báo connections not enough | worker_connections cạn | Active/idle sockets, worker count |
| Too many open files | OS/file descriptor limit thấp | worker_rlimit_nofile, systemd/container limits |
| Backend connection pool cạn | Active request giữ connection lâu | Backend metrics, active vs idle |
| Request bị đóng sau số lượng cố định | keepalive_requests đạt ngưỡng | `$connection_requests`, config đúng context |
| Kết nối được thay định kỳ dù vẫn có traffic | keepalive_time hoặc peer timeout | `$connection_time` và server/LB policy |
| Tăng keepalive nhưng latency không giảm | Bottleneck ở app/database/TLS khác | Benchmark connect time, upstream latency, CPU |
| HTTP/2 nhiều request đồng thời nhưng worker bận | Multiplexing tăng concurrency trên một connection | Stream limits, backend concurrency, request metrics |
| WebSocket bị đóng theo keepalive | Nhầm vòng đời HTTP request với kết nối WebSocket dài | Upgrade route, read/send timeout, drain policy |

### 17.1. Trình tự điều tra

1. Xác định lỗi ở client → Nginx hay Nginx → upstream.
2. Kiểm tra HTTP version, Connection header và idle timeout ở các tầng.
3. Xem `$connection`, `$connection_requests`, tuổi connection và số connection active/idle.
4. Kiểm tra upstream keepalive pool và timeout của backend/LB.
5. Kiểm tra worker_connections, file descriptor, memory và socket states.
6. Đối chiếu access/error log, backend connection metrics và thời điểm deploy.
7. Thử lại với một thay đổi tại một phía để xác định đúng nguồn.

Không tăng mọi timeout khi thấy reset/timeout. Peer có thể chủ động đóng connection theo chính sách hợp lệ; cần hiểu nguyên nhân và request có thể được gửi lại an toàn hay không.

## 18. Bài tập thực hành kèm đáp án gợi ý

### Bài 1 — Phân biệt ba chỉ thị

~~~nginx
keepalive_timeout 30s;
keepalive_requests 200;
keepalive_time 10m;
~~~

Một client gửi request mới mỗi 5 giây. Khi nào connection có thể bị đóng?

**Gợi ý:** Không vì idle timeout 30 giây khi request đến đều sau 5 giây; connection có thể được retire khi đạt 200 request hoặc tuổi thọ sử dụng 10 phút theo quy tắc đóng sau xử lý request. Peer/network vẫn có thể đóng connection trước.

### Bài 2 — Tăng keepalive_timeout có luôn tăng hiệu năng?

Website có 100.000 client mở connection idle trong thời gian dài. Nhóm vận hành tăng timeout từ 30 giây lên 10 phút.

**Gợi ý:** Tỷ lệ reuse có thể tăng, nhưng số socket/file descriptor idle cũng có thể tăng. Đo connection idle, request reuse, TLS handshake rate và OS limits trước khi quyết định.

### Bài 3 — keepalive 32 nghĩa là tối đa 32 backend connection?

~~~nginx
upstream api {
    server 10.0.0.11:9000;
    keepalive 32;
}
~~~

**Gợi ý:** Không. Đây là tối đa 32 **idle connections được cache mỗi worker** cho group, không giới hạn tổng active connections.

### Bài 4 — Vì sao upstream không reuse connection?

~~~nginx
upstream api {
    server 10.0.0.11:9000;
    keepalive 32;
}

location / {
    proxy_pass http://api;
}
~~~

**Gợi ý:** Kiểm tra HTTP version và Connection header gửi upstream. Với HTTP/1.1, cấu hình rõ `proxy_http_version 1.1;` và `proxy_set_header Connection ""`. Xác minh bằng backend connection metrics.

### Bài 5 — Nginx giữ upstream lâu hơn backend

Nginx giữ upstream connection idle 60 giây, nhưng backend đóng sau 15 giây.

**Gợi ý:** Nginx có thể thử reuse socket mà backend đã đóng. Đặt idle timeout Nginx ngắn hơn timeout backend/LB với khoảng đệm, rồi theo dõi reset/stale connection.

### Bài 6 — worker_connections

Một worker có `worker_connections 2048`. Có thể kết luận Nginx phục vụ tối đa 2048 client đang proxy đồng thời không?

**Gợi ý:** Không. Một proxied request thường cần client socket và upstream socket; còn có socket khác, file descriptor và giới hạn OS. Đây là giới hạn connection slot mỗi worker, không phải số user.

### Bài 7 — HTTP/2 multiplexing

Một browser dùng một HTTP/2 connection và mở 50 stream đồng thời.

**Gợi ý:** Nginx có thể xử lý nhiều stream/request trên cùng một TCP connection. `keepalive_requests`, concurrent stream limit và capacity upstream là các giới hạn khác nhau.

### Bài 8 — TCP keepalive và HTTP keepalive

Nhóm vận hành bật `proxy_socket_keepalive on` nhưng vẫn thấy Nginx mở TCP connection mới cho từng request upstream.

**Gợi ý:** TCP keepalive chỉ bật socket probes; không bật HTTP connection pool. Cần `keepalive` trong upstream và cấu hình proxy HTTP/1.1/Connection phù hợp.

### Bài 9 — Backend rolling deployment

Backend cũ được thay IP, DNS đã cập nhật nhưng Nginx vẫn có request tới node cũ.

**Gợi ý:** Connection active/idle đã mở có thể vẫn trỏ tới node cũ. DNS TTL không chuyển socket hiện tại; cần readiness, drain và chính sách retire connection phù hợp.

### Bài 10 — Ma trận kiểm thử

Một API public chạy HTTPS, HTTP/2, upstream HTTP/1.1 với 4 worker và hai backend; traffic có GET ngắn, upload dài và WebSocket.

**Yêu cầu:** Nêu ít nhất tám tình huống kiểm thử trước khi thay đổi keepalive.

**Gợi ý:** Nhiều GET cùng HTTP/1.1 connection; HTTP/2 nhiều stream; Connection close; idle client quá timeout; đạt keepalive_requests; connection đạt keepalive_time; upstream reuse có/không header Connection; backend đóng idle trước Nginx; rolling deploy; worker_connections gần ngưỡng; file descriptor cạn; WebSocket sống lâu; upload body chậm; upstream response chậm; backend pool đầy. Đo connection rate, reuse ratio, latency, 4xx/5xx, socket/file descriptor và backend concurrency.

## 19. Checklist trước khi triển khai

- **Tách hai phía:** đã phân biệt client → Nginx và Nginx → upstream chưa?
- **Idle timeout:** `keepalive_timeout` ở client và upstream có phù hợp timeout CDN/LB/backend không?
- **Số request:** `keepalive_requests` đủ lớn để tái sử dụng nhưng không giữ connection vô hạn chưa?
- **Tuổi thọ:** có cần `keepalive_time` để retire connection theo thời gian không? Binary có hỗ trợ không?
- **Upstream pool:** `keepalive` là số idle connection mỗi worker; đã ước lượng theo worker count và số upstream group chưa?
- **HTTP protocol:** `proxy_http_version` và header `Connection` có cho phép reuse không? WebSocket route có cấu hình riêng không?
- **Capacity:** `worker_connections`, `worker_rlimit_nofile` và giới hạn OS/container đã tương thích chưa?
- **Concurrency/rate:** `limit_conn`/`limit_req` có đang được dùng đúng mục tiêu không?
- **HTTP/2/gRPC/WebSocket:** stream dài và multiplexing đã có giới hạn/timeout/drain riêng chưa?
- **TLS:** session resumption, connection reuse và certificate rotation có được phân biệt chưa?
- **Observability:** có log `$connection`, `$connection_requests`, connection age, upstream và metric socket không?
- **Kiểm thử:** đã thử reuse, idle close, request count, stale upstream, rolling deploy và quá tải chưa?
- **Triển khai:** đã chạy `nginx -t`, kiểm tra `nginx -T` và rollout canary/rollback chưa?

## 20. Tổng kết

1. **`keepalive_timeout`** giới hạn thời gian idle của connection; nó không phải deadline xử lý request.
2. **`keepalive_requests`** giới hạn số request trên một connection; không phải rate limit hay số request đồng thời.
3. **`keepalive_time`** giới hạn thời gian sử dụng connection; connection được retire theo quy tắc sau xử lý request, không cắt ngang request đang chạy.
4. **Client keepalive và upstream keepalive là hai chặng độc lập.** Các chỉ thị cùng tên trong `http/server` và `upstream` có phạm vi khác nhau.
5. **`keepalive` trong upstream là cache số connection idle mỗi worker**, không phải giới hạn tổng connection active tới backend.
6. **HTTP/1.1 upstream reuse** cần cấu hình version và Connection header phù hợp; WebSocket Upgrade cần chính sách riêng.
7. **`worker_connections` tính cả client và upstream sockets**, còn file descriptor và giới hạn hệ điều hành tiếp tục ràng buộc capacity.
8. **TCP keepalive khác HTTP keepalive**, và TLS session resumption cũng là cơ chế khác.
9. **Đo trước khi tuning:** connection reuse, idle sockets, worker/file descriptors, backend pool, latency và lỗi khi deploy mới là cơ sở chọn giá trị.

Giới hạn vòng đời và số request trên connection là cách cân bằng giữa **chi phí kết nối, tài nguyên idle, khả năng luân chuyển và năng lực upstream**. Cấu hình tốt phải xem riêng từng chặng, hiểu rõ pool chỉ lưu connection idle, rồi xác minh bằng log/metric và tải thực tế thay vì chỉ tăng timeout hoặc số keepalive theo cảm tính.

**Tài liệu tham khảo chính thức:**

- [Nginx HTTP core module — keepalive_timeout, keepalive_requests, keepalive_time](https://nginx.org/en/docs/http/ngx_http_core_module.html)
- [Nginx HTTP upstream module — keepalive and upstream connection settings](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [Nginx HTTP proxy module — proxy_http_version and proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [Nginx HTTP/2 module](https://nginx.org/en/docs/http/ngx_http_v2_module.html)
