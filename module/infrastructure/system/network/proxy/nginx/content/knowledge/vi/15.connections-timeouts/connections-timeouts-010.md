# HTTP/1.1, HTTP/2 và multiplexing ở phía tiếp nhận client

Trong chương **Kết nối và timeout** của module **NETWORK_PROXY_NGINX**, Nginx thường là điểm tiếp nhận các kết nối từ trình duyệt, ứng dụng di động, API client hoặc dịch vụ bên ngoài. Một website có thể nhận hàng nghìn request trong một khoảng thời gian ngắn, nhưng số lượng TCP connection, số request đang chạy và số request được xử lý đồng thời không phải là một đại lượng.

Hai giao thức HTTP phổ biến ở phía client là **HTTP/1.1** và **HTTP/2**. HTTP/1.1 có thể tái sử dụng kết nối TCP bằng persistent keep-alive; HTTP/2 bổ sung cơ chế **multiplexing**, cho phép nhiều stream request/response cùng tồn tại trên một kết nối TCP. Nginx có thể nhận HTTP/2 từ client, sau đó chuyển tiếp tới backend bằng HTTP/1.1 hoặc một giao thức khác phù hợp. Giao thức ở hai chặng không bắt buộc giống nhau.

Bài học tập trung vào **phía tiếp nhận client (client-facing/ingress)**: cách Nginx nhận kết nối, thương lượng HTTP protocol, giới hạn stream đồng thời, quản lý keep-alive, timeout, file descriptor và quan sát tải. Nội dung được đặt trong bối cảnh Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; đồng thời liên hệ tới cache, WebSocket, gRPC, logging và chẩn đoán backend.

Sau bài này, bạn có thể:

- Phân biệt kết nối TCP, HTTP request, HTTP/2 stream và số request đang hoạt động.
- Giải thích persistent keep-alive và pipelining của HTTP/1.1, cũng như multiplexing của HTTP/2.
- Mô tả vai trò của TLS ALPN trong việc thương lượng HTTP/2 qua HTTPS.
- Cấu hình Nginx nhận HTTP/1.1 và HTTP/2 trên cùng listener HTTPS.
- Hiểu `http2_max_concurrent_streams`, `keepalive_timeout`, `keepalive_requests`, `worker_connections`, `worker_rlimit_nofile`, `limit_conn` và `limit_req`.
- Phân biệt timeout nhận header/body từ client với timeout gửi dữ liệu cho client và timeout đọc upstream.
- Hiểu vì sao HTTP/2 từ browser không đồng nghĩa Nginx cũng dùng HTTP/2 tới backend.
- Kiểm tra protocol thực tế bằng `curl`, `openssl s_client`, access log và công cụ quan sát HTTP/2.
- Thiết kế phép thử tải có kiểm soát và chẩn đoán lỗi kết nối, quá tải, stream concurrency và timeout.

## 1. Phân biệt connection, request và stream

Khi trình duyệt mở một website HTTPS, nó thường thiết lập kết nối TCP tới địa chỉ IP và cổng 443, hoàn tất TLS handshake, rồi gửi các request HTTP. Một trang web có thể tải HTML, CSS, JavaScript, hình ảnh, API và nhiều tài nguyên khác.

Ba khái niệm cần tách biệt:

- **TCP connection:** kênh truyền dữ liệu giữa hai đầu mạng, được nhận diện bởi địa chỉ/port hai phía và trạng thái socket.
- **HTTP request:** một yêu cầu như `GET /index.html` hoặc `POST /api/orders`.
- **HTTP/2 stream:** một luồng logic hai chiều được định danh trong một HTTP/2 connection; mỗi stream mang một request/response riêng.

Trong HTTP/1.1, một TCP connection persistent thường phục vụ nhiều request **lần lượt**. Trong HTTP/2, một TCP connection có thể chứa nhiều stream đang hoạt động cùng lúc.

```mermaid
flowchart TB
    subgraph H1["HTTP/1.1: một connection persistent"]
      C1["TCP connection"] --> R1["Request 1"]
      R1 --> S1["Response 1"]
      S1 --> R2["Request 2"]
      R2 --> S2["Response 2"]
      S2 --> R3["Request 3"]
    end
    subgraph H2["HTTP/2: multiplexing"]
      C2["Một TCP + TLS connection"] --> A["Stream 1: HTML"]
      C2 --> B["Stream 3: CSS"]
      C2 --> D["Stream 5: API"]
      C2 --> E["Stream 7: Image"]
    end
```

Hình minh họa mô tả request/stream logic. HTTP/2 thực tế chia dữ liệu thành các frame và có thể xen kẽ frame của nhiều stream trên cùng connection.

### 1.1. Vì sao đếm request bằng số connection có thể sai?

Giả sử Nginx có 100 TCP connection client:

- Với HTTP/1.1, nhiều connection có thể đang idle keep-alive; mỗi connection có thể không có request đang chạy.
- Với HTTP/2, một connection có thể đang mang nhiều stream cùng lúc.
- Một request proxy có thể tạo thêm một kết nối tới upstream, hoặc tái sử dụng kết nối upstream đang idle.
- Một WebSocket có thể giữ connection lâu nhưng chỉ có một phiên giao tiếp.
- Một HTTP/2 stream có thể hoàn thành nhanh trong khi connection vẫn mở để nhận stream khác.

Do đó cần quan sát **cả connection và request/stream activity**. Chỉ nhìn số socket không cho biết chính xác mức đồng thời ở tầng ứng dụng.

## 2. HTTP/1.1: persistent connection và pipelining

### 2.1. Persistent keep-alive

HTTP/1.1 hỗ trợ persistent connection: sau khi hoàn tất một response, hai bên có thể giữ TCP connection mở để request tiếp theo tái sử dụng.

Ví dụ:

```http
GET /index.html HTTP/1.1
Host: app.example.test

GET /style.css HTTP/1.1
Host: app.example.test
```

Trong cách dùng thông thường, client gửi request tiếp theo sau khi response trước đã hoàn tất. Việc tái sử dụng connection giúp giảm:

- Số lần thiết lập TCP connection.
- Số lần thực hiện TLS handshake đối với HTTPS.
- Chi phí socket và handshake ở cả client lẫn server.
- Độ trễ khởi tạo cho các tài nguyên tiếp theo.

Keep-alive **không đồng nghĩa** với việc nhiều request HTTP/1.1 được xử lý đồng thời trên cùng connection. Nếu muốn nhiều request cùng chạy, client thường mở nhiều TCP connections song song.

### 2.2. HTTP/1.1 pipelining

HTTP/1.1 có cơ chế pipelining: client có thể gửi nhiều request liên tiếp mà chưa chờ response của từng request. Tuy nhiên, response phải được trả theo đúng thứ tự request trên connection đó.

```text
Client gửi:  R1 → R2 → R3
Server trả:  S1 → S2 → S3
```

Nếu R1 mất nhiều thời gian, S2 và S3 phải chờ dù backend có thể xử lý chúng nhanh hơn. Đây là một dạng **head-of-line blocking ở tầng HTTP/1.1**. Pipelining không được các browser hiện đại sử dụng phổ biến như một cách tăng concurrency; chúng thường dùng nhiều connections.

### 2.3. Keep-alive và timeout phía client

Nginx có thể điều chỉnh thời gian giữ kết nối client idle:

```nginx
http {
    keepalive_timeout 30s;
}
```

`keepalive_timeout` quy định khoảng thời gian Nginx chờ trên một persistent client connection không hoạt động trước khi đóng. Nó không phải tổng thời gian cho phép một request đang chạy và cũng không phải timeout đọc backend.

Có thể giới hạn số request được xử lý qua một connection:

```nginx
http {
    keepalive_requests 1000;
}
```

Khi đạt giới hạn, connection sẽ được đóng sau khi xử lý request tương ứng; client có thể mở connection mới. Giá trị phù hợp tùy traffic, bộ nhớ và chi phí TLS handshake. Không nên đặt quá thấp khiến kết nối bị tạo lại liên tục, cũng không nên giữ vô hạn mà không xem xét vòng đời tài nguyên.

### 2.4. Keep-alive không phải cơ chế bảo đảm backend khỏe

Nếu client connection được giữ lâu nhưng backend đã dừng, request mới vẫn có thể gặp lỗi upstream. Keep-alive quản lý việc tái sử dụng kết nối client; health checking, timeout, retry và cân bằng tải là những cơ chế khác.

## 3. HTTP/2: stream và multiplexing

HTTP/2 giữ mô hình request/response của HTTP nhưng thay đổi cách truyền dữ liệu trên wire. Thay vì mỗi request là một chuỗi văn bản độc lập như HTTP/1.1, HTTP/2 sử dụng **binary framing layer**.

Một connection HTTP/2 có thể mang nhiều stream. Mỗi stream có ID riêng và frame của nhiều stream có thể xen kẽ nhau.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx HTTP/2
    C->>N: HEADERS stream 1 (GET /)
    C->>N: HEADERS stream 3 (GET /app.css)
    C->>N: HEADERS stream 5 (GET /api/items)
    N-->>C: HEADERS stream 1 (200)
    N-->>C: DATA stream 3 (CSS chunk)
    N-->>C: DATA stream 1 (HTML chunk)
    N-->>C: HEADERS stream 5 (200)
    N-->>C: DATA stream 5 (JSON chunk)
    N-->>C: DATA stream 3 (CSS end)
```

Các frame không cần được gửi theo thứ tự hoàn tất request. Client có thể nhận response của stream 1, 3 và 5 xen kẽ trên cùng TCP connection.

### 3.1. Các frame cơ bản

| Frame | Vai trò |
|---|---|
| `HEADERS` | Mang request/response headers và metadata của stream |
| `DATA` | Mang nội dung body |
| `SETTINGS` | Trao đổi tham số của connection, ví dụ giới hạn stream đồng thời |
| `WINDOW_UPDATE` | Điều chỉnh flow-control window |
| `PING` | Kiểm tra/đo round-trip ở tầng HTTP/2 |
| `RST_STREAM` | Hủy một stream |
| `GOAWAY` | Báo hiệu connection sắp đóng và giới hạn stream được chấp nhận |

Một frame thuộc về connection hoặc một stream tùy loại. Nhiều frame có thể được xen kẽ để phục vụ multiplexing.

### 3.2. Stream ID

Stream do client khởi tạo thường có ID lẻ; stream do server khởi tạo có ID chẵn trong các trường hợp giao thức cho phép. Một connection có thể chứa nhiều stream đồng thời, mỗi stream có vòng đời riêng.

Trong log Nginx, các biến như `$connection` và `$connection_requests` giúp quan sát request được phục vụ qua connection nào và số request qua connection. Chúng không cung cấp toàn bộ frame trace hay stream ID. Khi cần xem stream ID/frame chi tiết, dùng công cụ HTTP/2 chuyên dụng như `nghttp` hoặc packet capture phù hợp với điều kiện TLS.

### 3.3. HPACK và header compression

HTTP/2 dùng HPACK để nén header. Mục tiêu là giảm chi phí lặp lại các header như `user-agent`, `accept`, `cookie` hoặc các trường phổ biến khác.

Nén header không có nghĩa mọi request đều nhỏ hoặc không có rủi ro. Cookie lớn, header tùy biến quá nhiều và dữ liệu không thể nén tốt vẫn tiêu thụ băng thông, bộ nhớ và CPU. Nginx có các giới hạn header và request riêng; không nên tăng giới hạn chỉ để che một client gửi header bất thường.

### 3.4. Multiplexing cải thiện điều gì?

- Nhiều request có thể tiến triển đồng thời trên một connection.
- Không cần mở một TCP connection riêng cho từng tài nguyên.
- Giảm số TCP/TLS handshakes khi client tải nhiều tài nguyên từ cùng origin.
- Tránh việc response của một request HTTP/1.1 phải chờ response trước trên cùng connection.
- Tận dụng một connection đã thiết lập để truyền nhiều request/response.

Tuy nhiên, multiplexing không làm CPU, RAM, băng thông hay backend trở nên vô hạn. Nhiều stream vẫn tiêu thụ tài nguyên và có thể tạo áp lực lớn lên ứng dụng.

## 4. Multiplexing không loại bỏ mọi head-of-line blocking

Một điểm quan trọng: HTTP/2 loại bỏ nhiều vấn đề xếp hàng của HTTP/1.1 trên cùng connection, nhưng HTTP/2 truyền qua TCP vẫn chịu **TCP-level head-of-line blocking**.

Nếu một TCP segment bị mất, TCP phải xử lý truyền lại và giữ thứ tự byte stream. Các frame của nhiều stream nằm trên cùng TCP byte stream có thể bị chậm cùng lúc cho đến khi dữ liệu bị mất được khôi phục.

```mermaid
flowchart TD
    A["HTTP/2 streams 1, 3, 5"] --> B["Một TCP byte stream"]
    B --> C{"TCP segment bị mất?"}
    C -->|Không| D["Frame tiếp tục được giải mã"]
    C -->|Có| E["TCP retransmission / chờ thứ tự byte"]
    E --> F["Nhiều stream có thể cùng bị chậm"]
    D --> G["Nginx xử lý từng stream"]
    F --> G
```

HTTP/3 dùng QUIC trên UDP và có cơ chế truyền dữ liệu theo stream ở tầng transport, giúp tránh kiểu blocking do mất một TCP segment ảnh hưởng toàn bộ streams. Nhưng HTTP/3 là giao thức riêng, không phải chỉ bật HTTP/2 multiplexing là có.

### 4.1. Flow control ở hai cấp

HTTP/2 có flow control ở:

- **Stream level:** giới hạn dữ liệu được gửi trên từng stream.
- **Connection level:** giới hạn tổng dữ liệu được gửi trên toàn connection.

Receiver sử dụng `WINDOW_UPDATE` để thông báo có thể nhận thêm dữ liệu. Flow control giúp receiver điều tiết tốc độ gửi và hạn chế việc một bên đẩy dữ liệu vượt quá khả năng tiêu thụ.

Flow control khác rate limiting:

- Flow control điều tiết byte đang truyền trên connection/stream.
- Rate limiting giới hạn tốc độ request theo một key/chính sách.
- Concurrency limiting giới hạn số hoạt động đồng thời.

Một stream bị chậm không nhất thiết có cùng tác động với một connection bị chậm, nhưng TCP-level loss vẫn có thể ảnh hưởng tất cả stream trên cùng connection.

## 5. TLS ALPN: Nginx và client chọn HTTP/2 như thế nào?

Với HTTPS, HTTP/2 thường được thương lượng thông qua **ALPN (Application-Layer Protocol Negotiation)** trong TLS handshake. Client có thể quảng bá các protocol nó hỗ trợ, ví dụ:

```text
Client ALPN protocols: h2, http/1.1
Server selects:        h2
```

- `h2` là mã định danh ALPN của HTTP/2 qua TLS.
- `http/1.1` là HTTP/1.1.
- Nếu không thương lượng được `h2`, client và server có thể sử dụng HTTP/1.1 nếu cả hai hỗ trợ.

**SNI và ALPN có vai trò khác nhau:**

| Thành phần TLS | Mục đích |
|---|---|
| SNI | Cho server biết hostname client muốn kết nối để chọn TLS virtual host/certificate |
| ALPN | Thương lượng protocol tầng ứng dụng, ví dụ HTTP/2 hay HTTP/1.1 |
| Certificate SAN | Cho client xác minh certificate phù hợp hostname |
| HTTP Host / :authority | Xác định authority của request sau khi TLS đã được thiết lập |

Một certificate đúng hostname không chứng minh HTTP/2 đã được thương lượng; ALPN `h2` mới là bằng chứng protocol được chọn.

### 5.1. Kiểm tra module HTTP/2 trong Nginx

HTTP/2 support phụ thuộc module được build vào binary. Kiểm tra:

```bash
nginx -V 2>&1
```

Tìm tùy chọn:

```text
--with-http_v2_module
```

Nếu module không có, cấu hình HTTP/2 có thể bị từ chối hoặc không được hỗ trợ. Cũng cần kiểm tra đúng binary đang chạy, vì môi trường có thể có nhiều bản Nginx.

### 5.2. Cấu hình cú pháp hiện hành

Trong các bản Nginx mới hỗ trợ directive `http2` riêng (được giới thiệu từ Nginx 1.25.1), có thể viết:

```nginx
server {
    listen 443 ssl;
    http2 on;

    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/app/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

    location / {
        proxy_pass http://app_backend;
    }
}
```

Với những phiên bản cũ hơn, cú pháp thường gặp là:

```nginx
server {
    listen 443 ssl http2;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/app/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

    location / {
        proxy_pass http://app_backend;
    }
}
```

Tham số `http2` của `listen` đã bị deprecated ở các phiên bản mới hơn; hãy dùng cú pháp phù hợp với phiên bản đang triển khai. Không đặt cả hai cách một cách tùy tiện. Chạy `nginx -t` sau khi chọn cú pháp.

### 5.3. HTTP/1.1 vẫn có thể được phục vụ trên cùng listener

Bật HTTP/2 không có nghĩa chỉ nhận HTTP/2. Một listener HTTPS có thể thương lượng `h2` hoặc `http/1.1` qua ALPN tùy khả năng client/server. Đây là cách triển khai tương thích cho browser và API client ở các phiên bản khác nhau.

Không nên dựa vào việc client có gửi `Upgrade: h2c` như cơ chế chuẩn để browser chuyển sang HTTP/2 trên TLS. Với HTTPS, ALPN là con đường thương lượng chính.

## 6. Cấu hình Nginx nhận HTTP/1.1 và HTTP/2 ở frontend

Ví dụ sau minh họa HTTPS virtual host có thể nhận cả hai protocol, rồi proxy tới backend HTTP/1.1:

```nginx
http {
    upstream app_backend {
        server 127.0.0.1:9000;
        keepalive 32;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location / {
            proxy_pass http://app_backend;

            # Phía upstream là HTTP/1.1 để hỗ trợ keepalive.
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        }
    }
}
```

Đây là fragment trong ngữ cảnh `http`; cần có các block `events`, cấu hình process, certificate/key và backend phù hợp. Nếu dùng Nginx cũ, thay `http2 on;` bằng cú pháp được phiên bản đó hỗ trợ.

### 6.1. Frontend HTTP/2 không bắt buộc upstream HTTP/2

Đường đi có thể là:

```text
Browser -- HTTP/2 over TLS --> Nginx -- HTTP/1.1 --> Backend
```

Nginx nhận các HTTP/2 streams, xử lý request rồi tạo request HTTP/1.1 tương ứng ở chặng proxy. Điều này rất phổ biến và không phải lỗi cấu hình.

Giao thức giữa Nginx và backend là một quyết định riêng:

- HTTP proxy có thể dùng HTTP/1.1 tới backend.
- gRPC thường dùng HTTP/2 ở chặng upstream qua `grpc_pass`.
- WebSocket proxying truyền thống sử dụng HTTP/1.1 Upgrade ở chặng phù hợp.
- HTTPS upstream có thêm TLS handshake và xác minh certificate riêng.

Không suy rằng browser gửi HTTP/2 thì backend bắt buộc phải hỗ trợ HTTP/2.

### 6.2. Upstream keepalive là cache kết nối idle

Trong ví dụ:

```nginx
upstream app_backend {
    server 127.0.0.1:9000;
    keepalive 32;
}
```

`keepalive 32` đặt kích thước cache các kết nối upstream **idle** được giữ lại cho mỗi worker theo cơ chế upstream keepalive. Nó **không phải** giới hạn tổng số kết nối active tới backend.

Để sử dụng HTTP/1.1 upstream keepalive với HTTP proxy, cần cấu hình phù hợp như `proxy_http_version 1.1;` và xóa header `Connection: close` bằng `proxy_set_header Connection "";` theo ví dụ. Đây là cơ chế tái sử dụng kết nối upstream, độc lập với HTTP/2 multiplexing ở frontend.

### 6.3. Header connection-specific không thuộc HTTP/2

HTTP/2 không sử dụng các header connection-specific như:

- `Connection`
- `Keep-Alive`
- `Proxy-Connection`
- `Transfer-Encoding` (ngoại lệ giao thức liên quan `TE: trailers`)

Nginx xử lý framing và chuyển đổi phù hợp giữa các protocol. Không cố gửi `Connection: keep-alive` trong request HTTP/2 như cách cấu hình HTTP/1.1. Khi Nginx proxy sang HTTP/1.1, header được tạo theo chính sách của chặng upstream.

## 7. Giới hạn stream đồng thời bằng http2_max_concurrent_streams

Một HTTP/2 connection có thể mở nhiều streams, nhưng server có thể giới hạn số stream đồng thời được phép.

```nginx
http {
    http2_max_concurrent_streams 128;
}
```

Hoặc đặt tại server phù hợp:

```nginx
server {
    listen 443 ssl;
    http2 on;

    http2_max_concurrent_streams 64;
}
```

Directive `http2_max_concurrent_streams` đặt số lượng stream đồng thời tối đa trên một HTTP/2 connection. Giá trị cao có thể tăng khả năng xử lý nhiều request cùng lúc nhưng cũng làm tăng tài nguyên tiềm năng cần quản lý.

### 7.1. Giới hạn này không phải số TCP connections

Giả sử:

- Một client có một HTTP/2 connection.
- Server cho phép tối đa 64 streams đồng thời trên connection.
- Client đang gửi 40 request cùng lúc.

Trong điều kiện bình thường, 40 streams có thể cùng hoạt động trên một TCP connection. Nếu client muốn mở thêm stream khi đã đạt giới hạn, client có thể chờ, giảm concurrency hoặc mở thêm connection tùy implementation và trạng thái protocol.

Không diễn giải `http2_max_concurrent_streams 64;` là “Nginx chỉ nhận 64 client” hoặc “toàn server chỉ chạy 64 request”.

### 7.2. Chọn giá trị theo tài nguyên

Giới hạn thấp có thể làm request bị xếp hàng phía client, tăng độ trễ cho trang có nhiều tài nguyên. Giới hạn quá cao có thể khiến một connection tạo nhiều request active, tiêu thụ RAM, CPU, file descriptors upstream và tài nguyên ứng dụng.

Khi điều chỉnh, đo:

- Số streams/request đồng thời.
- RAM worker và memory của container.
- CPU, TLS cost và network throughput.
- Số upstream connections, queue và latency.
- Tỷ lệ 429/502/503/504 và lỗi timeout.
- Tải từ một client IP so với tổng tải.

Không có một giá trị tối ưu cho mọi website.

## 8. Connection capacity, worker_connections và file descriptors

### 8.1. worker_connections

`worker_connections` giới hạn số kết nối đồng thời mà một worker có thể mở, bao gồm **kết nối client và kết nối upstream**:

```nginx
events {
    worker_connections 4096;
}
```

Nó đếm các connection/socket do worker quản lý, không đếm từng HTTP/2 stream như một TCP socket riêng. Tuy nhiên, mỗi stream vẫn cần trạng thái xử lý, buffers, request context và có thể phát sinh upstream connection.

### 8.2. worker_processes và giới hạn lý thuyết

Ví dụ:

```nginx
worker_processes auto;

events {
    worker_connections 4096;
}
```

Nếu có N worker, phép nhân N × 4096 chỉ là **giới hạn lý thuyết sơ bộ** về số connections theo cấu hình worker. Capacity thực tế còn phụ thuộc:

- Giới hạn file descriptor của process và hệ điều hành.
- RAM, CPU, network bandwidth và socket buffers.
- Tỷ lệ client connections so với upstream connections.
- Số streams và request đang active trên HTTP/2.
- TLS handshakes, keep-alive idle connections và long-lived connections.
- Các module, cache, log và những socket khác.

Không dùng phép nhân này làm cam kết số user đồng thời mà chưa load test.

### 8.3. File descriptor

Mỗi socket thường tiêu thụ một file descriptor. Worker còn cần descriptor cho file log, static file, cache, temp file và các tài nguyên khác.

Có thể cấu hình giới hạn process ở main context:

```nginx
worker_rlimit_nofile 8192;
```

Giá trị thực tế còn phụ thuộc giới hạn do OS/service manager cấp cho process. Nếu Nginx chạy qua systemd, container hoặc orchestration, phải kiểm tra giới hạn của service/container; chỉ sửa directive trong Nginx không tự nâng mọi giới hạn bên ngoài.

Khi gặp lỗi dạng:

```text
worker_connections are not enough
```

hoặc lỗi mở file/socket vượt giới hạn, hãy xem cả `worker_connections`, `worker_rlimit_nofile`, giới hạn process/OS và số connection thực tế.

### 8.4. HTTP/2 thay đổi cách sử dụng connection

HTTP/2 có thể giảm số client TCP connections so với HTTP/1.1 khi cùng một client tải nhiều tài nguyên, nhưng không có nghĩa tổng resource use giảm theo cùng tỷ lệ. Một connection HTTP/2 có thể mang nhiều request active; mỗi request vẫn cần xử lý và có thể tạo hoạt động upstream riêng.

Một reverse proxy có thể có:
- Ít client TCP sockets hơn.
- Nhiều HTTP/2 streams đồng thời hơn.
- Nhiều backend requests active.
- Số upstream connections phụ thuộc keepalive, giao thức và trạng thái backend.

Vì vậy capacity planning cần xem **connection count và request concurrency song song**.

## 9. limit_conn và limit_req trong môi trường HTTP/2

### 9.1. limit_conn: giới hạn hoạt động đồng thời theo key

Ví dụ giới hạn số hoạt động đồng thời theo client IP:

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;

    server {
        listen 443 ssl;
        http2 on;

        location /api/ {
            limit_conn perip 20;
            proxy_pass http://api_backend;
        }
    }
}
```

Một điểm rất quan trọng trong Nginx: **với HTTP/2 và HTTP/3, mỗi concurrent request được tính như một connection riêng cho mục đích của module limit_conn**. Vì vậy, giới hạn 20 không có nghĩa một client chỉ được mở 20 TCP sockets; nó giới hạn số request đồng thời được tính theo key.

Nếu client dùng NAT, nhiều người dùng có thể chung một IP và cùng chia sẻ quota. Nếu key là session/tenant, phải đảm bảo giá trị đó được tạo và xác minh từ nguồn tin cậy; không tin header client tùy ý.

### 9.2. limit_req: giới hạn tốc độ request

```nginx
http {
    limit_req_zone $binary_remote_addr zone=api_rate:10m rate=10r/s;

    server {
        listen 443 ssl;
        http2 on;

        location /api/ {
            limit_req zone=api_rate burst=20 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
```

`limit_req` điều tiết tốc độ request theo key và rate đã cấu hình. Nó khác với `limit_conn`:

| Cơ chế | Kiểm soát | Ví dụ mục tiêu |
|---|---|---|
| `http2_max_concurrent_streams` | Stream đồng thời trên một HTTP/2 connection | Giới hạn multiplexing của một connection |
| `limit_conn` | Request/connection đồng thời theo key | Hạn chế một client có quá nhiều request đang chạy |
| `limit_req` | Tốc độ request theo thời gian và key | Hạn chế request rate |
| `worker_connections` | Số socket connections trên mỗi worker | Bảo vệ capacity ở tầng connection |

Một client có thể gửi request chậm nhưng giữ concurrency cao; một client khác có thể gửi request ngắn với tốc độ rất cao. Cần chọn giới hạn đúng loại hành vi cần kiểm soát.

### 9.3. HTTP/2 không tự vượt qua rate limit

Multiplexing làm client có thể gửi nhiều request nhanh trên một connection. Nếu rate limit chỉ được thiết kế theo giả định “mỗi TCP connection một request”, chính sách có thể đánh giá thấp tải. Dùng module giới hạn request theo key đúng và thử bằng client HTTP/2 thật.

## 10. Các timeout phía client và phía upstream

Timeout thường bị cấu hình nhầm vì các directive có tên tương tự nhưng quản lý những đoạn giao tiếp khác nhau.

| Directive | Hướng giao tiếp | Ý nghĩa |
|---|---|---|
| `client_header_timeout` | Client → Nginx | Thời gian chờ nhận đầy đủ request header |
| `client_body_timeout` | Client → Nginx | Khoảng thời gian tối đa giữa hai lần đọc liên tiếp của request body |
| `send_timeout` | Nginx → Client | Khoảng thời gian tối đa giữa hai lần ghi liên tiếp tới client |
| `keepalive_timeout` | Client ↔ Nginx | Thời gian giữ connection idle |
| `proxy_connect_timeout` | Nginx → Upstream | Thời gian thiết lập kết nối backend |
| `proxy_send_timeout` | Nginx → Upstream | Khoảng giữa hai lần ghi request tới backend |
| `proxy_read_timeout` | Upstream → Nginx | Khoảng giữa hai lần đọc response từ backend |

### 10.1. Timeout giữa các lần I/O, không phải tổng thời lượng

Ví dụ:

```nginx
server {
    client_header_timeout 10s;
    client_body_timeout 30s;
    send_timeout 30s;

    location /api/ {
        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 60s;
        proxy_pass http://api_backend;
    }
}
```

Các giá trị trên chỉ là ví dụ lab. Những timeout như `client_body_timeout`, `send_timeout`, `proxy_send_timeout` và `proxy_read_timeout` thường đo khoảng thời gian giữa các hoạt động I/O, không phải tổng thời gian một request được phép tồn tại.

Ví dụ, backend có thể gửi response trong 10 phút nếu liên tục có dữ liệu trong khoảng timeout cho phép; ngược lại, một khoảng im lặng vượt `proxy_read_timeout` có thể làm request bị đóng dù tổng response chưa lớn.

### 10.2. keepalive_timeout không phải request timeout

`keepalive_timeout` áp dụng khi connection đang idle chờ request tiếp theo. Một request đang truyền response không bị đóng chỉ vì đã vượt thời gian keep-alive idle.

Với HTTP/2, một connection có thể có nhiều streams đang chạy; connection không phải idle khi vẫn có hoạt động phù hợp. Đừng dùng `keepalive_timeout` để xử lý backend trả dữ liệu chậm; hãy kiểm tra timeout ở đúng chặng.

### 10.3. Timeout phía client và upstream có thể tạo hai kết quả khác nhau

Giả sử:

- Browser giữ HTTP/2 connection tới Nginx.
- Nginx gửi request HTTP/1.1 tới backend.
- Backend chờ database và không gửi byte trong 90 giây.
- `proxy_read_timeout` được đặt 60 giây.

Nginx có thể đóng request do upstream im lặng quá thời gian, dù client HTTP/2 connection vẫn còn hoạt động cho các stream khác. Một stream thất bại không nhất thiết đồng nghĩa toàn bộ HTTP/2 connection bị đóng.

## 11. HTTP/2 không có nghĩa mọi tính năng HTTP/1.1 hoạt động y nguyên

### 11.1. Connection-specific headers

HTTP/2 không cho phép các header như `Connection: keep-alive` hoặc `Upgrade: websocket` theo cơ chế HTTP/1.1. Nginx xử lý chuyển đổi protocol khi proxy giữa các chặng.

Đừng copy nguyên header HTTP/1.1 vào request HTTP/2 và kỳ vọng chúng được chấp nhận như cũ.

### 11.2. WebSocket

WebSocket truyền thống bắt đầu bằng HTTP/1.1 Upgrade, sau đó chuyển sang tunnel hai chiều. Một cấu hình proxy điển hình:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    http2 on;

    location /ws/ {
        proxy_pass http://websocket_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 1h;
    }
}
```

Ví dụ này minh họa **HTTP/1.1 Upgrade ở chặng proxy tới backend**. Không được suy rằng HTTP/2 dùng header `Upgrade`/`Connection` như HTTP/1.1. Nếu muốn client mở WebSocket qua HTTP/2 Extended CONNECT, cần kiểm tra hỗ trợ cụ thể của Nginx, client và hạ tầng; không coi cấu hình WebSocket truyền thống tự động hỗ trợ mọi kiểu WebSocket trên HTTP/2.

### 11.3. SSE

Server-Sent Events thường dùng một HTTP response dài và một stream. HTTP/2 có thể mang SSE trên một stream mà không cần một TCP connection riêng cho mỗi event stream. Tuy nhiên, mỗi stream vẫn giữ tài nguyên, và cần quan tâm buffering, flush, timeout, client reconnect và flow control.

### 11.4. gRPC

gRPC dùng HTTP/2 cho framing và stream ở chặng giao thức tương ứng. Với Nginx, thường dùng `grpc_pass` tới gRPC backend; cấu hình này khác HTTP `proxy_pass`. Không giả định một HTTP/1.1 upstream proxy bình thường sẽ phục vụ gRPC chỉ vì client kết nối HTTP/2 tới Nginx.

## 12. TLS session reuse và HTTP/2 connection reuse

HTTP/2 multiplexing hoạt động trên một connection đã thiết lập. TLS session resumption là cơ chế khác:

- **Connection reuse:** tiếp tục dùng chính TCP/TLS connection hiện tại cho nhiều request/stream.
- **TLS session resumption:** thiết lập một TLS connection mới nhưng có thể rút ngắn handshake bằng session ticket/cache theo cơ chế TLS.
- **HTTP/2 multiplexing:** mang nhiều stream đồng thời trên cùng connection HTTP/2.

Không đánh đồng ba cơ chế. Tối ưu HTTP/2 không thay thế cấu hình TLS an toàn; session resumption không có nghĩa request được multiplex trên cùng connection cũ.

Một browser trong một số điều kiện có thể tái sử dụng HTTP/2 connection cho nhiều origin nếu điều kiện authority, certificate và kết nối mạng phù hợp. Vì vậy, SNI của TLS connection ban đầu và HTTP `:authority` của từng request không phải lúc nào cũng giống nhau. Thiết kế virtual host cần xử lý đúng authority và không dựa vào một so sánh chuỗi đơn giản làm cơ chế xác thực.

## 13. Logging và quan sát protocol thực tế

### 13.1. Access log

Có thể khai báo log format trong context `http`:

```nginx
http {
    log_format connection_trace
        'time="$time_iso8601" '
        'client=$remote_addr '
        'protocol="$server_protocol" '
        'connection=$connection '
        'connection_requests=$connection_requests '
        'status=$status '
        'request_time=$request_time '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        '"$request"';

    server {
        listen 443 ssl;
        http2 on;

        access_log /var/log/nginx/connection-trace.log connection_trace;
    }
}
```

Các biến hữu ích:

| Biến | Ý nghĩa |
|---|---|
| `$server_protocol` | Protocol của request, ví dụ HTTP/1.1 hoặc HTTP/2.0 |
| `$connection` | Số thứ tự connection được Nginx gán |
| `$connection_requests` | Số request đã phục vụ qua connection đó |
| `$request_time` | Thời gian xử lý request theo cách Nginx đo |
| `$upstream_addr` | Địa chỉ peer được thử, có thể có nhiều giá trị khi retry |
| `$upstream_status` | Status từ upstream attempts |
| `$status` | Status cuối gửi client |

Trong HTTP/2, nhiều request có thể cùng xuất hiện với một connection ID nhưng có request count tăng dần. Access log giúp quan sát request/connection; để xem frame và stream ID chi tiết cần công cụ chuyên dụng.

### 13.2. Đếm HTTP/1.1 và HTTP/2

Có thể tổng hợp access log theo `$server_protocol` để biết tỷ lệ request HTTP/1.1 và HTTP/2. Cần cẩn thận: tỷ lệ request không phải tỷ lệ TCP connections hoặc tỷ lệ người dùng. Một HTTP/2 connection có thể tạo nhiều dòng log.

### 13.3. Không log dữ liệu nhạy cảm chỉ để chẩn đoán multiplexing

Protocol, connection ID, request time, status và upstream address thường đủ cho phân tích cơ bản. Tránh log Authorization, cookie, session token và request body nếu không có yêu cầu rõ ràng, kiểm soát truy cập và chính sách lưu trữ phù hợp.

## 14. Lab độc lập: kiểm tra HTTP/1.1 và HTTP/2 trên cùng listener

Mục tiêu lab:

- Dựng một Nginx instance riêng trên loopback.
- Phục vụ HTTPS cho hostname `app.h2.test`.
- Cho phép HTTP/1.1 và HTTP/2 trên cùng listener.
- Dùng `curl` để xác nhận protocol đã thương lượng.
- Dùng `openssl s_client` để quan sát ALPN.
- Dùng access log để xem nhiều request qua cùng connection.
- Nếu có `nghttp`, quan sát nhiều stream trên một HTTP/2 connection.

**Giới hạn:** Đây là lab protocol ở phía client. Backend giả lập nằm trong cùng Nginx instance để không cần dịch vụ ngoài; nó không mô phỏng tải production, nhiều worker, TLS offload hay failure domain riêng.

### 14.1. Chuẩn bị thư mục

Trên Linux thử nghiệm có Nginx, OpenSSL và curl:

```bash
mkdir -p /tmp/nginx-h2-lab/certs
mkdir -p /tmp/nginx-h2-lab/logs
```

Dùng cổng loopback `18443` cho frontend và `19000` cho backend mock. Xác nhận các cổng còn trống và Nginx worker có quyền đọc certificate/key, ghi log. Không dùng PID, cổng hoặc thư mục production.

### 14.2. Tạo certificate thử nghiệm có SAN

```bash
openssl req -x509 -newkey rsa:2048 -sha256 -nodes \
  -keyout /tmp/nginx-h2-lab/certs/app.key \
  -out /tmp/nginx-h2-lab/certs/app.crt \
  -days 2 \
  -subj "/CN=app.h2.test" \
  -addext "subjectAltName=DNS:app.h2.test"
```

Certificate tự ký chỉ dành cho lab. Dùng nó làm CA trust anchor thử nghiệm với `curl --cacert`; không cài vào trust store production và không dùng cho website công khai.

### 14.3. Cấu hình Nginx đầy đủ

Lưu tại `/tmp/nginx-h2-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-h2-lab/nginx.pid;
error_log /tmp/nginx-h2-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    log_format h2_trace
        'protocol="$server_protocol" '
        'connection=$connection '
        'connection_requests=$connection_requests '
        'status=$status '
        'request_time=$request_time '
        '"$request"';

    access_log /tmp/nginx-h2-lab/logs/access.log h2_trace;

    # Backend HTTP giả lập, chỉ nghe loopback.
    server {
        listen 127.0.0.1:19000;
        server_name backend.h2.test;

        default_type text/plain;

        location / {
            return 200 "backend response: $request_uri\n";
        }
    }

    # Frontend HTTPS nhận HTTP/1.1 và HTTP/2.
    server {
        listen 127.0.0.1:18443 ssl;
        http2 on;
        server_name app.h2.test;

        ssl_certificate /tmp/nginx-h2-lab/certs/app.crt;
        ssl_certificate_key /tmp/nginx-h2-lab/certs/app.key;

        location / {
            proxy_pass http://127.0.0.1:19000;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
        }
    }
}
```

Nếu phiên bản Nginx cũ chưa hỗ trợ `http2 on;`, thay bằng:

```nginx
listen 127.0.0.1:18443 ssl http2;
```

Không dùng đồng thời cả hai cách. Nếu `nginx -t` báo unknown directive hoặc tham số không hợp lệ, kiểm tra `nginx -v`, `nginx -V` và module HTTP/2 trước khi tiếp tục.

### 14.4. Kiểm tra cấu hình và khởi động

```bash
nginx -t \
  -c /tmp/nginx-h2-lab/nginx.conf \
  -p /tmp/nginx-h2-lab/
```

`nginx -t` kiểm tra cấu hình, không khởi động instance. Nếu cấu hình hợp lệ và cổng chưa bị chiếm:

```bash
nginx \
  -c /tmp/nginx-h2-lab/nginx.conf \
  -p /tmp/nginx-h2-lab/
```

Không chạy lệnh khởi động lần nữa nếu lab đã hoạt động. Khi cần sửa config, dùng đúng `-c` và `-p` để kiểm tra/reload đúng instance thử nghiệm.

### 14.5. Kiểm tra HTTP/2 bằng curl

```bash
curl --noproxy '*' -i \
  --resolve app.h2.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-h2-lab/certs/app.crt \
  --http2 \
  https://app.h2.test:18443/one
```

Kiểm tra phiên bản HTTP mà curl thực sự dùng:

```bash
curl --noproxy '*' -sS -o /dev/null \
  --resolve app.h2.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-h2-lab/certs/app.crt \
  --http2 \
  -w 'HTTP version: %{http_version}\n' \
  https://app.h2.test:18443/one
```

Nếu output là `2`, curl đã dùng HTTP/2. Nếu là `1.1`, kiểm tra ALPN, module, cấu hình listener và build của curl. Tùy build, `--http2` có thể thử HTTP/2 rồi fallback về HTTP/1.1; vì vậy **phải xem giá trị `%{http_version}`**, không chỉ thấy curl kết thúc thành công.

### 14.6. So sánh HTTP/1.1

```bash
curl --noproxy '*' -i \
  --resolve app.h2.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-h2-lab/certs/app.crt \
  --http1.1 \
  https://app.h2.test:18443/one
```

Cùng hostname và listener, client yêu cầu HTTP/1.1. Nginx có thể thương lượng ALPN `http/1.1` và trả response HTTP/1.1.

Điều này chứng minh một listener có thể hỗ trợ cả hai protocol, không phải mỗi protocol cần một IP riêng.

### 14.7. Quan sát ALPN bằng OpenSSL

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername app.h2.test \
  -alpn h2,http/1.1 \
  -CAfile /tmp/nginx-h2-lab/certs/app.crt \
  -verify_hostname app.h2.test \
  -verify_return_error \
  < /dev/null
```

Tìm dòng tương tự:

```text
ALPN protocol: h2
```

Nếu thấy `http/1.1`, server/client đã chọn HTTP/1.1. Nếu không có protocol được chọn, kiểm tra client ALPN offer, module HTTP/2, cấu hình server và TLS library.

Lệnh này kiểm tra TLS/ALPN, không gửi HTTP GET. Nó không chứng minh backend proxy hoạt động; dùng curl để kiểm tra HTTP request/response.

### 14.8. Quan sát nhiều stream trên một connection

Nếu cài công cụ `nghttp` từ nghttp2, có thể gửi nhiều request cùng origin:

```bash
nghttp -nv \
  https://app.h2.test:18443/one \
  https://app.h2.test:18443/two \
  https://app.h2.test:18443/three
```

Đảm bảo công cụ phân giải hostname tới loopback trong môi trường lab (ví dụ mapping DNS/hosts của container thử nghiệm hoặc dùng cơ chế resolve mà phiên bản công cụ hỗ trợ). Quan sát output để tìm một connection HTTP/2 và nhiều stream ID. Cách hiển thị cụ thể phụ thuộc phiên bản nghttp2.

Nếu không có `nghttp`, access log vẫn giúp quan sát protocol và connection ID của các request. Gửi vài request:

```bash
curl --noproxy '*' -sS \
  --resolve app.h2.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-h2-lab/certs/app.crt \
  --http2 https://app.h2.test:18443/one

curl --noproxy '*' -sS \
  --resolve app.h2.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-h2-lab/certs/app.crt \
  --http2 https://app.h2.test:18443/two
```

Hai lệnh curl độc lập **không bảo đảm** tái sử dụng cùng connection vì mỗi process có thể mở connection mới. Để chứng minh multiplexing trên một connection, dùng một client giữ connection và tạo nhiều streams như `nghttp`, hoặc kiểm tra trace của browser/công cụ tương đương.

### 14.9. Đọc access log

```bash
tail -n 30 /tmp/nginx-h2-lab/logs/access.log
```

Log có thể hiển thị:

```text
protocol="HTTP/2.0" connection=7 connection_requests=1 status=200 ...
protocol="HTTP/2.0" connection=7 connection_requests=2 status=200 ...
```

Đây chỉ là ví dụ. Nếu các request thực sự dùng chung connection, có thể thấy cùng connection ID và request count tăng. Nếu mỗi curl chạy riêng, connection ID thường khác nhau.

### 14.10. Dừng lab

```bash
nginx -s quit \
  -c /tmp/nginx-h2-lab/nginx.conf \
  -p /tmp/nginx-h2-lab/
```

Xác nhận instance lab đã dừng trước khi dọn thư mục. Không chạy lệnh stop với PID/config của Nginx production.

## 15. Đọc kết quả và chẩn đoán theo tầng

Khi client báo website chậm hoặc không tải được, không nên kết luận ngay là HTTP/2 lỗi. Kiểm tra theo các tầng:

1. **DNS và TCP:** hostname có trỏ đúng endpoint; port 443 có nhận kết nối không?
2. **TLS:** certificate/SNI có đúng; handshake có hoàn tất không?
3. **ALPN:** client và server có thương lượng `h2` không?
4. **HTTP:** status, Host/:authority, request headers và route có đúng không?
5. **Nginx capacity:** worker connections, file descriptors, memory và stream concurrency có bị giới hạn không?
6. **Upstream:** backend có kết nối được, response đúng và timeout phù hợp không?
7. **Application:** DB, cache, queue hoặc dependency phía sau có đang chậm không?

### 15.1. Lệnh kiểm tra protocol

```bash
curl -sS -o /dev/null \
  -w 'version=%{http_version} status=%{http_code} total=%{time_total}\n' \
  --http2 https://app.example.test/
```

Giá trị `version` xác nhận HTTP version thực tế của lần request. Nếu dùng proxy môi trường, thêm `--noproxy '*'` trong lab hoặc cấu hình đúng proxy để tránh kiểm tra nhầm endpoint.

### 15.2. Kiểm tra TLS và ALPN

```bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -alpn h2,http/1.1 \
  -showcerts < /dev/null
```

Kiểm tra:

- Certificate được gửi có đúng hostname không.
- Chain và thời hạn có hợp lệ không.
- ALPN có chọn `h2` hay không.
- Địa chỉ kết nối có phải endpoint dự kiến không.

### 15.3. Kiểm tra cấu hình và binary

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -t
nginx -T
```

`nginx -T` có thể hiển thị thông tin nhạy cảm trong cấu hình. Chỉ đọc/chia sẻ output trong phạm vi được phép; che secret, token, đường dẫn nhạy cảm và thông tin nội bộ khi cần.

### 15.4. Các triệu chứng phổ biến

| Triệu chứng | Khả năng | Hướng kiểm tra |
|---|---|---|
| curl dùng HTTP/1.1 dù có `--http2` | Build curl không hỗ trợ HTTP/2, ALPN không chọn h2 hoặc Nginx chưa bật module | `curl -V`, `openssl s_client -alpn`, `nginx -V` |
| Nginx báo unknown directive `http2` | Phiên bản cũ hoặc module/build không hỗ trợ cú pháp | Kiểm tra version và dùng cú pháp tương ứng |
| Nginx báo tham số `http2` không hợp lệ trong listen | Cú pháp mới/legacy bị dùng sai phiên bản | Dùng `http2 on;` hoặc listen parameter theo version |
| TLS thành công nhưng HTTP/2 không được thương lượng | ALPN/client/server configuration | Kiểm tra ALPN và protocol được chọn |
| Nhiều request bị xếp hàng dù dùng HTTP/2 | Đạt max concurrent streams, upstream chậm hoặc client queue | Đo streams, backend latency, concurrency |
| Nginx báo worker connections không đủ | Số socket vượt giới hạn worker | `worker_connections`, số worker, upstream sockets |
| Mở file/socket thất bại | File descriptor limit hoặc OS service limit | `worker_rlimit_nofile`, giới hạn process/OS |
| Một client tạo nhiều request đồng thời | Multiplexing hoạt động bình thường hoặc client bất thường | `limit_conn`, `limit_req`, stream concurrency |
| 429 xuất hiện khi nhiều stream | Rate limiting hoặc chính sách app | Kiểm tra `limit_req`, key và burst |
| 503/limit_conn khi HTTP/2 | Concurrency theo key vượt giới hạn | Nhớ mỗi concurrent request được tính riêng cho limit_conn |
| HTTP/2 frontend nhưng backend lỗi protocol | Upstream protocol/headers không phù hợp | Kiểm tra `proxy_http_version`, `grpc_pass`, WebSocket path |
| Một stream lỗi nhưng connection vẫn sống | Lỗi request/stream riêng hoặc upstream timeout | Đọc status/log theo request, không suy connection đã chết |
| Tất cả stream trên một connection cùng chậm | TCP packet loss, congestion hoặc client/network issue | Network retransmission, latency, connection metrics |
| HTTP/2 chậm hơn HTTP/1.1 trong một test | TLS, CPU, proxy, network, concurrency hoặc test không tương đương | So sánh cùng workload, protocol trace và latency distribution |
| WebSocket không upgrade qua HTTP/2 | Dùng sai cơ chế HTTP/1.1 Upgrade hoặc chưa hỗ trợ Extended CONNECT | Kiểm tra giao thức client và cấu hình websocket thực tế |

### 15.5. Đừng nhầm multiplexing với throughput

HTTP/2 giúp nhiều stream cùng tiến triển, nhưng tổng throughput vẫn bị giới hạn bởi:

- Băng thông mạng và congestion control TCP.
- CPU cho TLS, header compression và xử lý request.
- Flow-control windows.
- Năng lực backend, DB và cache.
- Số stream đồng thời cho phép.
- Disk I/O hoặc buffering khi response lớn.
- Rate/concurrency limits và timeout.

Một trang có 100 tài nguyên nhỏ có thể tải tốt hơn nhờ giảm connection setup; một API có backend chậm không tự nhanh lên chỉ vì chuyển HTTP/1.1 sang HTTP/2.

## 16. Những khác biệt cần nhớ khi thiết kế hệ thống

| Đặc điểm | HTTP/1.1 | HTTP/2 |
|---|---|---|
| Framing | Text-based message format | Binary frames |
| Persistent connection | Có | Có |
| Nhiều request đồng thời trên một connection | Không theo cách thông thường; pipelining có giới hạn và response ordered | Có, qua nhiều streams |
| Header compression | Không có cơ chế nén header tiêu chuẩn tương đương trong HTTP/1.1 | HPACK |
| Multiplexing | Không | Có |
| Head-of-line | Response ordering trong pipelining và connection riêng | Không có HTTP/1.1 response ordering trên streams; vẫn có TCP-level HOL |
| Negotiation qua HTTPS | HTTP/1.1 theo ALPN hoặc fallback | ALPN `h2` |
| Connection-specific headers | Có các header như `Connection` | Bị cấm trong HTTP/2 |
| Số TCP connections | Browser có thể mở nhiều connection tới origin | Một connection có thể mang nhiều streams |
| Flow control | TCP/socket ở tầng transport | TCP cộng flow control HTTP/2 ở stream/connection |
| Backend protocol | Có thể HTTP/1.1 | Frontend HTTP/2 không bắt buộc upstream HTTP/2 |

## 17. HTTP/2 và các dịch vụ phía sau Nginx

### 17.1. Virtual host và SNI

SNI giúp Nginx chọn TLS server/certificate trong handshake; ALPN chọn HTTP protocol. Sau handshake, HTTP Host hoặc `:authority` được dùng cho routing. Một listener HTTPS có thể nhận HTTP/1.1 và HTTP/2 cho nhiều virtual hosts, miễn certificate, SNI, server_name và routing được cấu hình phù hợp.

### 17.2. Reverse proxy và upstream

HTTP/2 frontend có thể proxy tới HTTP/1.1 upstream. Nếu upstream keepalive được bật, cấu hình proxy HTTP version và Connection header phải phù hợp. Không đếm một HTTP/2 client connection như một backend connection duy nhất: nhiều streams có thể tạo nhiều hoạt động upstream.

### 17.3. Cache

Nginx proxy cache thường xử lý response theo cache key và policy. HTTP/2 multiplexing không tự làm cache key an toàn giữa các tenant. Khi nhiều stream cùng gọi một tài nguyên, cần xem cache key, cache lock, authorization và response headers theo đúng chính sách ứng dụng.

### 17.4. WebSocket

WebSocket truyền thống dựa trên HTTP/1.1 Upgrade. Khi nhận client traffic qua HTTP/2, cần xác minh cách client mở WebSocket và khả năng hỗ trợ Extended CONNECT; không dùng header `Connection` trong HTTP/2 như thể đó là HTTP/1.1.

### 17.5. gRPC

gRPC dùng HTTP/2 và có stream semantics riêng. Với Nginx, dùng cấu hình gRPC phù hợp như `grpc_pass`; không proxy gRPC bằng cách coi request như HTTP/1.1 JSON thông thường.

## 18. Bài tập và đáp án

### Bài 1. Keep-alive có phải multiplexing?

Một HTTP/1.1 connection phục vụ 20 request lần lượt mà không đóng TCP. Đây có phải multiplexing không?

**Đáp án:** Không. Đây là persistent keep-alive. Multiplexing cho phép nhiều streams có request/response đang hoạt động đồng thời trên cùng HTTP/2 connection.

### Bài 2. Một connection HTTP/2 có bao nhiêu request?

Nginx cấu hình `http2_max_concurrent_streams 64;`. Điều này có nghĩa server chỉ nhận 64 client?

**Đáp án:** Không. Đây là giới hạn stream đồng thời trên mỗi HTTP/2 connection, không phải số client hay tổng số connection toàn server.

### Bài 3. Vì sao cần ALPN?

Một client hỗ trợ HTTP/1.1 và HTTP/2 kết nối HTTPS tới Nginx. Thành phần nào giúp hai bên chọn protocol?

**Đáp án:** ALPN trong TLS handshake. Nếu chọn `h2`, HTTP/2 được dùng; nếu chọn `http/1.1`, client dùng HTTP/1.1.

### Bài 4. SNI và ALPN khác nhau?

**Đáp án:** SNI giúp chọn hostname/TLS virtual server và certificate; ALPN thương lượng protocol tầng ứng dụng như HTTP/2 hoặc HTTP/1.1.

### Bài 5. HTTP/2 frontend, HTTP/1.1 upstream

Browser gửi HTTP/2 nhưng backend chỉ hỗ trợ HTTP/1.1. Nginx có thể reverse proxy không?

**Đáp án:** Có. Nginx xử lý frontend HTTP/2 và tạo request HTTP/1.1 ở chặng upstream nếu cấu hình phù hợp. Hai chặng độc lập.

### Bài 6. worker_connections đếm stream?

Nginx có 100 HTTP/2 streams trên một client TCP connection. `worker_connections` có tăng 100 chỉ vì 100 streams không?

**Đáp án:** Không theo nghĩa socket connection; worker_connections đếm connection/socket. Các streams vẫn tiêu thụ request state và tài nguyên, đồng thời có thể phát sinh upstream connections.

### Bài 7. limit_conn với HTTP/2

Một client có một TCP connection nhưng 15 HTTP/2 requests đồng thời. `limit_conn perip 10;` có thể giới hạn không?

**Đáp án:** Có. Với HTTP/2/HTTP/3, mỗi concurrent request được tính riêng cho mục đích limit_conn, nên không chỉ đếm TCP sockets.

### Bài 8. keepalive_timeout có đóng request lâu?

Một response đang truyền liên tục 5 phút. `keepalive_timeout 30s;` có nghĩa Nginx đóng response sau 30 giây?

**Đáp án:** Không. Đây là timeout của connection idle chờ request tiếp theo. Timeout response/upstream là các directive khác.

### Bài 9. proxy_read_timeout

Backend gửi từng chunk đều đặn, tổng response mất 10 phút. `proxy_read_timeout 60s;` có nhất thiết làm request timeout ở phút thứ 1?

**Đáp án:** Không. Đây là khoảng thời gian giữa các lần đọc response upstream. Nếu dữ liệu tiếp tục đến trong khoảng cho phép, tổng thời lượng có thể dài hơn 60 giây.

### Bài 10. Multiplexing và TCP loss

Một TCP segment bị mất trên HTTP/2 connection có thể ảnh hưởng các stream khác không?

**Đáp án:** Có. HTTP/2 multiplexing không loại bỏ TCP-level head-of-line blocking; TCP phải phục hồi thứ tự byte stream trước khi dữ liệu tiếp tục được giao lên tầng HTTP/2.

### Bài 11. curl --http2 trả version 1.1

Lệnh curl thành công nhưng `%{http_version}` hiển thị 1.1. Có thể kết luận HTTP/2 đã hoạt động không?

**Đáp án:** Không. `--http2` có thể fallback tùy build/negotiation. Cần xác nhận version thực tế và ALPN.

### Bài 12. Hai curl process

Hai lệnh curl độc lập gọi hai URL cùng hostname. Access log có connection ID khác nhau. Điều đó có chứng minh Nginx không multiplexing không?

**Đáp án:** Không. Mỗi process có thể tạo connection riêng. Để chứng minh multiplexing, dùng một client giữ cùng connection và mở nhiều streams.

### Bài 13. HTTP/2 không hỗ trợ Connection header

Tại sao không gửi `Connection: keep-alive` trong HTTP/2?

**Đáp án:** HTTP/2 cấm connection-specific headers như Connection/Keep-Alive. Connection lifetime được quản lý theo protocol framing/settings và hành vi client/server.

### Bài 14. WebSocket qua HTTP/2

Có thể dùng nguyên cấu hình HTTP/1.1 `Upgrade: websocket` và `Connection: upgrade` cho một HTTP/2 request không?

**Đáp án:** Không. HTTP/2 không cho phép các connection-specific headers đó. WebSocket qua HTTP/2 dùng cơ chế Extended CONNECT nếu client/server hỗ trợ; proxy truyền thống thường dùng HTTP/1.1 Upgrade ở chặng tương ứng.

### Bài 15. Tăng max streams để sửa 502

Nginx trả 502 vì backend connection refused. Tăng `http2_max_concurrent_streams` có giải quyết không?

**Đáp án:** Không. 502 do upstream cần kiểm tra backend, kết nối, DNS, timeout và retry. Max streams điều chỉnh concurrency ở frontend, không làm backend khỏe hơn.

### Bài 16. HTTP/2 và rate limit

Một client gửi 100 request trong một giây qua một HTTP/2 connection. Chính sách nào phù hợp để giới hạn tốc độ request?

**Đáp án:** `limit_req` hoặc rate limit ở tầng ứng dụng/API theo key phù hợp. `http2_max_concurrent_streams` giới hạn stream đồng thời, không phải số request mỗi giây.

## 19. Checklist triển khai và vận hành

- [ ] Xác định client-facing listener cần HTTP/1.1, HTTP/2 hay cả hai.
- [ ] Kiểm tra binary Nginx có HTTP/2 module và chọn cú pháp theo phiên bản.
- [ ] Certificate, SAN, SNI và ALPN hoạt động đúng trên hostname cần phục vụ.
- [ ] Đã xác minh protocol thực tế bằng curl/ALPN, không chỉ dựa vào cấu hình.
- [ ] Hiểu keep-alive HTTP/1.1 khác multiplexing HTTP/2.
- [ ] Đã đặt `http2_max_concurrent_streams` theo tài nguyên và phép đo.
- [ ] Đã phân biệt connection count, stream concurrency và request rate.
- [ ] Đã sizing `worker_connections`, file descriptors, OS limits và RAM.
- [ ] Đã xem `keepalive_timeout` và `keepalive_requests` phù hợp workload.
- [ ] Đã thiết kế `limit_conn` và `limit_req` theo key đáng tin cậy.
- [ ] Đã phân biệt timeout client header/body/send với timeout upstream connect/send/read.
- [ ] Không dùng `keepalive_timeout` để xử lý backend response chậm.
- [ ] Đã kiểm tra frontend HTTP/2 và protocol upstream độc lập.
- [ ] WebSocket/gRPC/SSE có cấu hình đúng giao thức và timeout riêng.
- [ ] Access log có protocol, connection ID, request count, status và upstream khi cần.
- [ ] Đã thử client HTTP/1.1, HTTP/2, client không hỗ trợ ALPN và trường hợp stream concurrency cao.
- [ ] Đã theo dõi 429/502/503/504, CPU, RAM, socket, file descriptor và upstream latency.
- [ ] Đã chạy `nginx -t`, reload đúng instance và kiểm tra thực tế sau thay đổi.

## 20. Tổng kết

HTTP/1.1 có thể tái sử dụng TCP connection bằng keep-alive, nhưng request trên cùng connection thường được xử lý lần lượt; pipelining có giới hạn vì response phải giữ đúng thứ tự. HTTP/2 dùng streams và binary frames để multiplex nhiều request/response đồng thời trên một connection, giúp giảm số TCP/TLS connections và cải thiện việc tải nhiều tài nguyên.

Multiplexing không làm mất mọi giới hạn. Mỗi stream vẫn tiêu thụ tài nguyên; server giới hạn concurrency bằng `http2_max_concurrent_streams`; worker cần đủ connections/file descriptors; `limit_conn` và `limit_req` kiểm soát những loại tải khác nhau. HTTP/2 trên TCP vẫn có thể chịu head-of-line blocking khi mất packet.

Trong Nginx, phải tách biệt **protocol client → Nginx** và **protocol Nginx → upstream**. Browser có thể dùng HTTP/2 trong khi Nginx proxy tới HTTP/1.1 backend. ALPN thương lượng HTTP version; SNI chọn TLS identity; HTTP Host/:authority và `location` điều khiển routing. Timeout phải được đặt theo đúng đoạn I/O và loại hoạt động.

Một triển khai tốt được xác minh bằng protocol thực tế, access log, stream/connection metrics và load test có kiểm soát — không chỉ bằng việc thêm `http2 on;` rồi giả định hệ thống đã tận dụng multiplexing.

## Tài liệu tham khảo

- [NGINX — ngx_http_v2_module](https://nginx.org/en/docs/http/ngx_http_v2_module.html)
- [NGINX — ngx_http_core_module: keepalive_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_timeout)
- [NGINX — ngx_http_core_module: keepalive_requests](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_requests)
- [NGINX — ngx_core_module: worker_connections](https://nginx.org/en/docs/ngx_core_module.html#worker_connections)
- [NGINX — ngx_http_limit_conn_module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html)
- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [NGINX — ngx_http_proxy_module: proxy timeouts and proxy_http_version](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114)
- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301)
- [RFC 7541 — HPACK: Header Compression for HTTP/2](https://www.rfc-editor.org/rfc/rfc7541)
