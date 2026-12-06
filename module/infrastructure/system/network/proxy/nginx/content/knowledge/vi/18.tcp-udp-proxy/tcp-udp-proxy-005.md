# Nhóm upstream, cân bằng tải và phát hiện lỗi trong stream

Một hệ thống có ba máy chủ cơ sở dữ liệu, cache hoặc dịch vụ TCP nội bộ. Nginx nhận kết nối từ client rồi chuyển tiếp tới một máy chủ trong nhóm. Khi một backend ngừng lắng nghe, kết nối mới cần được chuyển sang peer còn hoạt động; khi backend hồi phục, nó cần tham gia lại có kiểm soát. Để làm được điều đó, cần hiểu **stream upstream**, thuật toán cân bằng tải theo kết nối và cách Nginx phát hiện peer lỗi.

Trong Nginx, stream proxy hoạt động ở tầng truyền tải: nó chuyển tiếp luồng TCP hoặc datagram UDP mà không cần hiểu giao thức ứng dụng bên trong. Một nhóm upstream được khai báo trong context `stream` và được tham chiếu bằng `proxy_pass`. Cơ chế này khác HTTP upstream: stream chọn backend cho **kết nối TCP hoặc phiên UDP**, không chọn backend riêng cho từng HTTP request trong cùng một kết nối.

Bài thuộc chương **Proxy TCP/UDP** của module `NETWORK_PROXY_NGINX`. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS; đồng thời mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Trọng tâm ở đây là **nhóm upstream trong stream, lựa chọn backend, giới hạn kết nối, phát hiện lỗi thụ động/chủ động và hành vi failover đối với TCP/UDP**.

Sau khi học, bạn có thể:

- Phân biệt `stream { }` với `http { }` và phân biệt stream upstream với HTTP upstream.
- Tạo nhóm backend TCP/UDP bằng `upstream` và chuyển tiếp bằng `proxy_pass`.
- Giải thích weighted round-robin, `least_conn`, `hash consistent`, `random` và `backup`.
- Thiết kế `max_conns`, `zone`, `max_fails`, `fail_timeout` và trạng thái `down`.
- Phân biệt passive health checks trong Nginx OSS với active health checks trong NGINX Plus.
- Hiểu điều kiện và giới hạn của `proxy_next_upstream`, `proxy_next_upstream_tries` và `proxy_next_upstream_timeout`.
- Giải thích vì sao TCP connection đã được thiết lập không thể tự chuyển sang backend khác giữa luồng dữ liệu.
- Phân biệt UDP session với TCP connection, và hiểu ảnh hưởng của `proxy_requests`, `proxy_responses` và `proxy_timeout`.
- Ghi log session stream, phân tích backend được chọn, thời gian kết nối và số byte truyền.
- Thực hành cân bằng tải và failover bằng Nginx cùng hai TCP echo backend.

## 1. Stream proxy và HTTP proxy giải quyết hai bài toán khác nhau

Nginx có thể xử lý cả HTTP ở tầng ứng dụng lẫn TCP/UDP ở tầng truyền tải. Chúng dùng context, module và directive khác nhau.

```mermaid
flowchart TB
    C["Client"] --> N["Nginx"]
    N --> H["http { }<br/>ngx_http_proxy_module"]
    N --> S["stream { }<br/>ngx_stream_proxy_module"]
    H --> W["Web/API backend<br/>HTTP request/response"]
    S --> T["TCP service<br/>DB, SSH, SMTP, TLS"]
    S --> U["UDP service<br/>DNS, syslog, custom UDP"]
```

| Tiêu chí | HTTP reverse proxy | Stream proxy |
| --- | --- | --- |
| Context | `http` | `stream` |
| Module chính | `ngx_http_proxy_module` | `ngx_stream_proxy_module` |
| Đơn vị xử lý | HTTP request | TCP connection hoặc UDP session |
| Directive chuyển tiếp | `proxy_pass http://...` / `https://...` | `proxy_pass address` |
| Định tuyến | `server_name`, `location`, URI, header | Listener/port, biến stream, SNI preread khi cấu hình thêm |
| Hiểu HTTP status/header | Có | Không nếu chỉ TCP passthrough |
| Giao thức phù hợp | HTTP/1.1, HTTP/2 qua module HTTP | TCP, UDP, UNIX-domain socket |
| Cân bằng tải | Chọn upstream cho request | Chọn upstream cho kết nối/phiên |
| Logging | Thường theo request | Thường theo session |

Ví dụ, Nginx HTTP proxy có thể đọc `/api/orders` và chuyển request tới API backend. Nginx stream proxy chuyển tiếp một kết nối TCP tới cổng database; nó không biết byte nào là câu lệnh SQL, kết quả truy vấn hay transaction.

### 1.1. Một kết nối TCP được chọn backend một lần

Khi client kết nối tới listener stream, Nginx chọn một peer upstream và mở kết nối tới peer đó. Sau khi kết nối được thiết lập, hai chiều dữ liệu được relay giữa client và backend.

```mermaid
sequenceDiagram
    participant C as TCP client
    participant N as Nginx stream
    participant B1 as Backend A
    participant B2 as Backend B
    C->>N: TCP connect
    N->>B1: Chọn peer A, connect
    B1-->>N: TCP connected
    N-->>C: Kết nối được phục vụ
    C->>N: Byte stream
    N->>B1: Relay byte stream
    B1-->>N: Response bytes
    N-->>C: Relay response
    Note over N,B2: Backend B không nhận phần tiếp theo của cùng kết nối
```

Nginx không chia một TCP stream đang mở thành nhiều backend theo từng gói dữ liệu. Nếu kết nối đã được thiết lập tới Backend A, mọi byte tiếp theo của session đó đi qua Backend A cho tới khi session kết thúc hoặc lỗi.

Điều này quan trọng với giao thức có trạng thái như PostgreSQL, MySQL, Redis, SSH, SMTP hoặc TLS passthrough. Chuyển giữa backend giữa chừng có thể làm mất trạng thái giao thức và không thể bảo toàn phiên.

### 1.2. Cân bằng tải theo kết nối khác cân bằng tải theo request

Một client HTTP/2 có thể gửi nhiều request trên một connection; HTTP proxy có thể chọn backend theo request tùy cấu hình và cơ chế upstream. Stream TCP không nhìn thấy ranh giới request của ứng dụng.

```text
HTTP proxy:
  Client connection X
    ├── HTTP request /a -> Backend 1
    ├── HTTP request /b -> Backend 2
    └── HTTP request /c -> Backend 1

Stream proxy:
  TCP connection X
    ├── byte 1..N -> Backend 1
    └── byte N+1..M -> Backend 1
```

Vì vậy, khi có một kết nối TCP rất dài, nó chiếm một slot active ở backend đã chọn. Round robin không thể cân bằng lại connection đó khi tải backend thay đổi.

## 2. Bật stream module và đặt đúng context

Mô-đun core `ngx_stream_core_module` có từ Nginx 1.9.0 nhưng **không được build mặc định** trong mọi binary. Khi build từ source, cần bật:

```bash
./configure --with-stream
```

Có thể build dạng dynamic module bằng tùy chọn tương ứng của bản build, ví dụ `--with-stream=dynamic`, rồi nạp module bằng `load_module` ở main context theo đúng đường dẫn của package. Cách đóng gói và tên file module phụ thuộc bản phân phối.

Kiểm tra binary:

```bash
nginx -v
nginx -V
nginx -t
```

Trong `nginx -V`, kiểm tra configure arguments có `--with-stream` hoặc cấu hình dynamic module phù hợp. Chỉ thấy package tên nginx-full/nginx-mod-stream không thay thế việc xác minh binary đang chạy có module.

### 2.1. stream nằm ngang hàng với http

Một cấu hình tổng thể có dạng:

```nginx
worker_processes auto;

events {
    worker_connections 4096;
}

http {
    # Web server và HTTP reverse proxy.
    server {
        listen 8080;
        location / {
            return 200 "HTTP service\n";
        }
    }
}

stream {
    # TCP/UDP proxy và stream upstream.
    upstream tcp_services {
        server 10.0.0.11:5432;
        server 10.0.0.12:5432;
    }

    server {
        listen 15432;
        proxy_pass tcp_services;
    }
}
```

Không đặt `stream { }` bên trong `http { }`. Cả hai là context cấp cao, thường nằm trong file cấu hình chính hoặc file include ở main context. Nếu hệ thống dùng package tách file, hãy xác nhận điểm include thực tế trước khi đặt block.

### 2.2. Cú pháp stream proxy cơ bản

```nginx
stream {
    upstream database_pool {
        server 10.0.0.11:5432;
        server 10.0.0.12:5432;
    }

    server {
        listen 15432;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass database_pool;
    }
}
```

- `listen 15432;` nhận kết nối TCP ở cổng 15432.
- `upstream database_pool` khai báo các backend có thể được chọn.
- `proxy_pass database_pool;` chuyển tiếp kết nối tới một peer trong nhóm.
- `proxy_connect_timeout 3s;` giới hạn thời gian thiết lập kết nối upstream.
- `proxy_timeout 1h;` giới hạn khoảng thời gian giữa hai lần đọc/ghi liên tiếp trên kết nối client hoặc upstream; đây không phải thời hạn sống tuyệt đối của session.

Nếu muốn nhận UDP, thêm tham số `udp` ở listener, ví dụ `listen 15353 udp;`. Giao thức listener và upstream phải được thiết kế đúng với service đích.

## 3. Khai báo nhóm upstream

Một nhóm upstream gom nhiều địa chỉ backend dưới một tên:

```nginx
stream {
    upstream app_tcp {
        server 10.0.1.11:9000;
        server 10.0.1.12:9000;
        server 10.0.1.13:9000;
    }

    server {
        listen 9000;
        proxy_pass app_tcp;
    }
}
```

Trong context `stream`, một `upstream` có thể chứa:

- Địa chỉ IPv4/IPv6 cùng port.
- Hostname cùng port.
- UNIX-domain socket.
- Các server có weight và giới hạn kết nối.
- Peer backup hoặc peer đánh dấu down.

Một hostname có thể phân giải thành nhiều địa chỉ IP, khi đó các địa chỉ được xem là các server theo cách module xử lý. Nếu cần theo dõi thay đổi DNS runtime, xem `resolve` và `resolver` theo phiên bản Nginx.

### 3.1. Dùng hostname và DNS runtime

Ví dụ cấu hình upstream với DNS resolver:

```nginx
stream {
    resolver 10.0.0.53 valid=30s;

    upstream app_pool {
        zone app_pool 64k;
        server app.service.internal:9000 resolve;
    }

    server {
        listen 9000;
        proxy_pass app_pool;
    }
}
```

Tham số `resolve` theo dõi thay đổi địa chỉ IP của hostname và cập nhật upstream mà không cần reload, khi đáp ứng điều kiện module/version. Với Nginx OSS, tham số này được mở rộng hỗ trợ từ **1.27.3**; bản cũ hơn có thể có giới hạn edition. Upstream phải dùng shared memory zone và có resolver phù hợp.

DNS resolver phải là nguồn tin cậy trong mạng được bảo vệ. TTL, thời gian cache, DNS failure và việc backend IP thay đổi cần được quan sát; DNS runtime không thay thế health check ứng dụng.

### 3.2. Một nhóm có thể dùng nhiều loại socket

Ví dụ upstream có TCP và UNIX-domain socket:

```nginx
stream {
    upstream local_services {
        server 127.0.0.1:7001;
        server unix:/run/service-b.sock;
    }

    server {
        listen 7000;
        proxy_pass local_services;
    }
}
```

Cấu hình này chỉ có ý nghĩa nếu hai endpoint cung cấp cùng protocol/service contract. Không đưa các peer có giao thức ứng dụng không tương thích vào chung nhóm chỉ vì chúng cùng nhận TCP.

## 4. Thuật toán cân bằng tải trong stream upstream

Mặc định, Nginx dùng **weighted round-robin**. Có thể chọn thuật toán khác trong context `upstream`.

### 4.1. Weighted round-robin

```nginx
upstream api_tcp {
    server 10.0.1.11:9000 weight=3;
    server 10.0.1.12:9000 weight=1;
}
```

Trong điều kiện các peer đều sẵn sàng và có nhiều kết nối mới, tỷ lệ lựa chọn kỳ vọng gần:

- Backend A: 3 phần.
- Backend B: 1 phần.

Nếu có 400 kết nối mới trong điều kiện lý tưởng, kỳ vọng khoảng 300 kết nối vào A và 100 vào B. Đây là tỷ lệ lựa chọn theo weight, không phải cam kết số byte, request nghiệp vụ hoặc CPU tiêu thụ.

Nếu A nhận các kết nối kéo dài hàng giờ, số kết nối active có thể lệch đáng kể dù số kết nối mới được phân phối theo tỷ lệ weight.

### 4.2. least_conn

```nginx
upstream tcp_least {
    least_conn;

    server 10.0.1.11:9000 weight=2;
    server 10.0.1.12:9000 weight=1;
}
```

`least_conn` chọn peer có số **kết nối đang hoạt động** ít hơn, có xét weight. Nếu nhiều peer có mức tương đương, Nginx dùng weighted round-robin để phân định.

Phù hợp khi:

- Kết nối tồn tại lâu và thời lượng không đồng đều.
- Mỗi connection tiêu tốn tài nguyên tương đối đáng kể.
- Số active connections là tín hiệu tải hữu ích.

Giới hạn:

- Một connection truyền rất ít byte và một connection truyền tải lớn đều được tính là một active connection.
- Không đo CPU, memory, queue nội bộ hoặc độ trễ ứng dụng.
- Không cân bằng lại những kết nối đã mở.

### 4.3. hash và consistent hashing

```nginx
upstream tcp_hash {
    hash $remote_addr consistent;

    server 10.0.1.11:9000;
    server 10.0.1.12:9000;
    server 10.0.1.13:9000;
}
```

`hash` ánh xạ key thành peer. Với `$remote_addr`, các kết nối từ cùng IP nguồn có xu hướng được đưa về cùng backend khi tập peer không thay đổi.

Khi thêm hoặc xóa server:

- Hash thông thường có thể remap nhiều key.
- `consistent` dùng consistent hashing (ketama), thường chỉ remap một phần nhỏ key khi membership thay đổi.

Cần lưu ý:

- Nhiều người dùng sau NAT có thể cùng một IP public và dồn vào một backend.
- Một client có thể có nhiều địa chỉ nguồn khi chuyển mạng.
- Hash không đồng nghĩa session state được đồng bộ.
- Nếu peer lỗi hoặc bị loại khỏi nhóm, key có thể được ánh xạ sang peer khác.

Consistent hashing hữu ích khi muốn giảm số client bị đổi peer sau khi thay đổi membership, nhưng không thay thế replication hoặc shared state ở ứng dụng.

### 4.4. random và random two least_conn

```nginx
upstream tcp_random {
    random two least_conn;

    server 10.0.1.11:9000;
    server 10.0.1.12:9000;
    server 10.0.1.13:9000;
}
```

`random` chọn peer ngẫu nhiên có xét weight. Với `random two least_conn`, Nginx chọn ngẫu nhiên hai peer rồi chọn peer có ít active connections hơn trong hai peer đó.

Cách này có thể giảm chi phí so sánh với toàn bộ nhóm lớn, nhưng cần đo workload thực tế. Không mặc định nó luôn tốt hơn `least_conn` hoặc round-robin.

### 4.5. So sánh lựa chọn thuật toán

| Thuật toán | Tiêu chí chính | Phù hợp khi | Điểm cần chú ý |
| --- | --- | --- | --- |
| Weighted round-robin | Weight và lượt kết nối mới | Backend có năng lực khác nhau, kết nối tương đối ngắn | Không phản ánh thời lượng/tải thực |
| least_conn | Số active connections, có xét weight | Connection dài hoặc thời lượng không đều | Không đo byte rate hay CPU |
| hash key | Giá trị key | Cần ánh xạ ổn định theo client/IP/key | NAT có thể gây skew; thay peer làm remap |
| hash consistent | Consistent hashing | Muốn giảm remap khi thêm/xóa peer | Không bảo đảm state/session |
| random | Chọn ngẫu nhiên theo weight | Nhóm peer lớn, phân phối xác suất | Dao động ngắn hạn |
| random two least_conn | Hai peer ngẫu nhiên rồi chọn ít connection hơn | Cân bằng theo kết nối với chi phí lựa chọn thấp | Vẫn không đo sức khỏe ứng dụng |

`least_time` là tính năng nâng cao; trong stream module, khả năng edition/version có thể khác và trước Nginx 1.31.0 directive này thuộc subscription thương mại. Không đưa nó vào cấu hình chung nếu chưa xác nhận binary hỗ trợ.
## 5. Peer backup, down và weight

### 5.1. backup server

```nginx
upstream primary_with_backup {
    server 10.0.1.11:9000 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:9000 max_fails=2 fail_timeout=10s;

    server 10.0.1.99:9000 backup;
}
```

`backup` đánh dấu peer chỉ được dùng khi các peer primary không khả dụng. Nếu primary hoạt động, kết nối mới được phân phối giữa primary. Khi primary đều không khả dụng theo trạng thái upstream, Nginx có thể dùng backup.

`backup` không có nghĩa peer backup luôn nóng và đã đồng bộ trạng thái ứng dụng. Backend dự phòng phải được vận hành và kiểm tra riêng.

Tham số `backup` không thể kết hợp với phương pháp cân bằng tải `hash` hoặc `random` theo tài liệu stream upstream. Nếu cần backup, chọn thuật toán tương thích như round-robin hoặc least_conn.

### 5.2. down

```nginx
upstream api_tcp {
    server 10.0.1.11:9000;
    server 10.0.1.12:9000 down;
}
```

`down` đánh dấu peer không tham gia lựa chọn. Dùng khi bảo trì có kế hoạch hoặc muốn loại một peer khỏi cấu hình. Nó khác trạng thái unhealthy do passive/active health check: `down` là khai báo cấu hình có chủ đích.

### 5.3. Weight không phải max connection

```nginx
upstream api_tcp {
    server 10.0.1.11:9000 weight=4 max_conns=200;
    server 10.0.1.12:9000 weight=1 max_conns=80;
}
```

- `weight` ảnh hưởng tỷ lệ lựa chọn peer.
- `max_conns` giới hạn số kết nối đồng thời tới peer.
- `max_fails` và `fail_timeout` ảnh hưởng trạng thái lỗi thụ động.

Các tham số giải quyết các khía cạnh khác nhau. Weight cao không tự giới hạn số kết nối; max_conns không làm server có nhiều CPU hơn; passive failure không kiểm tra logic nghiệp vụ.

## 6. Giới hạn kết nối và shared memory zone

### 6.1. max_conns giới hạn active connections

```nginx
upstream db_pool {
    zone db_pool 64k;

    server 10.0.1.11:5432 max_conns=300;
    server 10.0.1.12:5432 max_conns=300;
}
```

`max_conns` đặt giới hạn số kết nối đồng thời Nginx có thể mở tới một peer. Giá trị 0 mặc định nghĩa là không đặt giới hạn.

Nếu nhóm upstream không có shared memory zone, giới hạn có thể được áp dụng theo từng worker process. Với nhiều worker, tổng số kết nối có thể lớn hơn con số bạn nghĩ nếu chỉ đọc một giá trị mà không tính phạm vi.

### 6.2. zone chia sẻ trạng thái giữa worker

```nginx
upstream db_pool {
    zone db_pool 64k;

    server 10.0.1.11:5432 max_conns=300;
    server 10.0.1.12:5432 max_conns=300;
}
```

`zone` tạo shared memory chứa cấu hình và trạng thái runtime của upstream group, cho phép worker chia sẻ trạng thái chung. Điều này quan trọng khi dùng `max_conns` và các tính năng cần trạng thái toàn nhóm.

Không nhầm hai ý nghĩa:

- Shared zone cho phép chia sẻ trạng thái runtime giữa workers.
- Shared zone trong NGINX OSS không tự cung cấp API để thay membership backend động như một số tính năng commercial.

### 6.3. Tính ngân sách kết nối

Giả sử một Nginx có 4 workers, upstream có hai backend, mỗi backend `max_conns=300` và zone được bật. Giới hạn active connection dự kiến áp dụng ở phạm vi nhóm/peer theo shared state, không phải 300 mỗi worker.

Khi lập capacity, cần tính:

- Kết nối client→Nginx.
- Kết nối Nginx→backend.
- Số worker và số instance Nginx.
- File descriptor của mỗi worker/process.
- Giới hạn connection của backend.
- Các session kéo dài như database, SSH tunnel hoặc TCP stream.
- Connection burst khi backend restart hoặc client reconnect.

`max_conns` không giới hạn số client được phép vào Nginx; nó giới hạn kết nối upstream tới peer. Khi không còn peer có thể chọn, client có thể bị từ chối/đóng hoặc phải chờ tùy cấu hình và trạng thái.
## 7. Phát hiện lỗi thụ động: max_fails và fail_timeout

Nginx OSS stream upstream hỗ trợ phát hiện lỗi thụ động (passive health checking): Nginx quan sát lỗi phát sinh khi kết nối thực tế tới peer.

```nginx
upstream tcp_pool {
    zone tcp_pool 64k;

    server 10.0.1.11:9000 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:9000 max_fails=2 fail_timeout=10s;
}
```

Hai tham số có liên hệ:

- `max_fails=2`: số lần giao tiếp thất bại cần ghi nhận trong khoảng thời gian fail window.
- `fail_timeout=10s`: vừa là khoảng thời gian xét số lỗi, vừa là khoảng thời gian peer bị xem là unavailable sau khi ngưỡng đạt.

Mặc định theo tài liệu stream upstream: `max_fails=1` và `fail_timeout=10s`. `max_fails=0` tắt việc đếm lần thử thất bại.

### 7.1. Lỗi nào được tính?

Trong stream upstream, lần giao tiếp thất bại được mô tả là lỗi hoặc timeout **khi thiết lập kết nối với server**. Điều này có ý nghĩa quan trọng:

- TCP connect bị từ chối.
- TCP connect timeout.
- Lỗi mạng trong quá trình mở kết nối.

Nginx stream không hiểu giao thức ứng dụng phía sau. Nếu TCP connect thành công nhưng database trả lỗi SQL, SSH authentication thất bại hoặc ứng dụng gửi response sai định dạng, stream proxy không tự hiểu đó là health failure nghiệp vụ.

### 7.2. Peer unavailable chỉ là trạng thái tạm thời

Khi đạt ngưỡng lỗi, peer được xem là unavailable trong khoảng fail_timeout. Sau đó Nginx có thể thử lại khi có kết nối mới. Nếu peer đã hồi phục, các lần connect thành công giúp nó được sử dụng lại theo cơ chế passive.

Passive check không gửi probe định kỳ khi không có traffic. Nếu backend chết nhưng không có kết nối mới, Nginx không nhất thiết phát hiện ngay. Khi có kết nối tiếp theo, lỗi mới được quan sát.

### 7.3. Nhóm chỉ có một server là trường hợp đặc biệt

Nếu upstream group chỉ có **một server**, các tham số `max_fails` và `fail_timeout` bị bỏ qua; peer duy nhất không tự được xem là unavailable theo cơ chế này. Passive failover cần có ít nhất hai peer phù hợp để chuyển sang server khác.

Đây là lý do không thể dùng một upstream group đơn peer rồi kỳ vọng `max_fails` tự biến nó thành health check và khôi phục dịch vụ.

### 7.4. Passive health check không đồng nghĩa active probe

| Đặc điểm | Passive health check | Active health check |
| --- | --- | --- |
| Thời điểm kiểm tra | Khi có kết nối thật | Theo chu kỳ định kỳ |
| Nguồn tín hiệu | Connect error/timeout quan sát được | Probe do Nginx chủ động gửi |
| Có cần client traffic? | Có | Không cần client traffic |
| Có kiểm tra application semantics? | Không với stream TCP thuần | Có thể nếu probe/match được thiết kế phù hợp |
| NGINX OSS | Có | Stream active health check không có sẵn trong OSS |
| NGINX Plus | Có | Có module active health checks |

## 8. Failover bằng proxy_next_upstream

Trong stream proxy, `proxy_next_upstream on;` mặc định cho phép chuyển kết nối client sang peer tiếp theo **khi không thể thiết lập kết nối tới upstream**.

Ví dụ:

```nginx
stream {
    upstream tcp_pool {
        zone tcp_pool 64k;

        server 10.0.1.11:9000 max_fails=1 fail_timeout=10s;
        server 10.0.1.12:9000 max_fails=1 fail_timeout=10s;
        server 10.0.1.13:9000 backup;
    }

    server {
        listen 9000;

        proxy_connect_timeout 2s;
        proxy_next_upstream on;
        proxy_next_upstream_tries 3;
        proxy_next_upstream_timeout 5s;

        proxy_pass tcp_pool;
    }
}
```

- `proxy_next_upstream on` cho phép thử peer kế tiếp nếu kết nối upstream không thiết lập được.
- `proxy_next_upstream_tries 3` giới hạn số lần thử theo directive.
- `proxy_next_upstream_timeout 5s` giới hạn tổng khoảng thời gian dành cho việc chuyển thử peer.
- `proxy_connect_timeout 2s` giới hạn một lần thiết lập kết nối upstream.

Theo tài liệu, mặc định `proxy_next_upstream` là on; số tries mặc định 0 nghĩa là không đặt giới hạn số lần thử bằng directive này, và timeout mặc định 0 nghĩa là không áp dụng giới hạn thời gian failover từ directive timeout.

### 8.1. Failover chỉ xảy ra trước khi upstream connection được thiết lập

Đây là điểm cốt lõi của stream:

```text
Client connect
    |
    v
Nginx chọn Backend A
    |
    +-- connect() thất bại / timeout
    |       |
    |       v
    |   Có thể thử Backend B
    |
    +-- connect() thành công
            |
            v
        Relay TCP byte stream
            |
            +-- Backend A ngắt giữa chừng
                    |
                    v
                Session bị lỗi/đóng
                Nginx không chuyển phần còn lại
                sang Backend B
```

Nginx không thể biết backend đã xử lý bao nhiêu byte hoặc transaction đã commit chưa. Nếu kết nối đã thiết lập và dữ liệu bắt đầu được truyền, việc tự chuyển sang backend khác có thể làm sai trạng thái ứng dụng. Client phải tự reconnect và giao thức ứng dụng phải hỗ trợ phục hồi an toàn.

### 8.2. Không nhầm stream retry với HTTP request retry

HTTP proxy có thể retry một request trong các điều kiện cụ thể, có xét HTTP status, method và khả năng gửi lại request. Stream proxy chỉ quản lý kết nối truyền tải; nó không biết request/response của SQL, Redis, SMTP hoặc protocol tùy chỉnh.

Ví dụ, Nginx không thể đọc câu lệnh SQL rồi quyết định gửi lại câu lệnh đó sang database khác sau khi connection đã mất. Ứng dụng client cần biết transaction có thể được retry hay không.

### 8.3. Retry quá rộng có thể làm tăng tải khi backend đang lỗi

Khi một backend không phản hồi, việc thử nhiều peer trong thời gian dài có thể làm tăng thời gian chờ và áp lực lên các peer còn sống. Nên:

- Giới hạn số lần thử.
- Đặt timeout kết nối thực tế.
- Giữ số peer dự phòng phù hợp.
- Theo dõi tỷ lệ connect failure.
- Đặt giới hạn retry ở client để tránh nhân retry qua nhiều lớp.
- Tránh cho hàng loạt client reconnect đồng loạt mà không có backoff.
## 9. Active health checks trong NGINX Plus

NGINX Plus có module `ngx_stream_upstream_hc_module` cho phép kiểm tra sức khỏe upstream định kỳ. Module yêu cầu upstream group nằm trong shared memory zone.

Ví dụ:

```nginx
stream {
    upstream tcp_services {
        zone tcp_services 64k;

        server 10.0.1.11:9000;
        server 10.0.1.12:9000;
    }

    server {
        listen 9000;
        proxy_pass tcp_services;

        health_check interval=5s fails=2 passes=2;
    }
}
```

Trong ví dụ, Nginx Plus kiểm tra định kỳ. Peer chỉ được xem là unhealthy khi số lần kiểm tra thất bại liên tiếp đạt ngưỡng; cần số lần pass liên tiếp để phục hồi theo cấu hình.

**Lưu ý edition:** stream active health check là tính năng subscription thương mại của NGINX Plus. Không chép `health_check` vào Nginx OSS rồi kỳ vọng directive hoạt động.

### 9.1. TCP health check mặc định kiểm tra điều gì?

Với TCP, health check mặc định kiểm tra khả năng thiết lập kết nối tới backend. Điều này xác nhận port có thể accept TCP connection, nhưng không chứng minh:

- Database đã nhận truy vấn thành công.
- User/password hợp lệ.
- Replica đã đồng bộ.
- Service đã sẵn sàng xử lý nghiệp vụ.
- Backend không bị quá tải sau khi accept socket.

Muốn kiểm tra sâu hơn, cần protocol-aware probe được thiết kế phù hợp hoặc health endpoint do ứng dụng cung cấp. Stream module có thể dùng `match` để kiểm tra dữ liệu gửi/nhận trong những trường hợp phù hợp, nhưng probe phải đúng protocol và không gây side effect.

### 9.2. Health check cho UDP có giới hạn

Stream active health check cũng hỗ trợ UDP. Mặc định, module gửi chuỗi kiểm tra và mong không nhận ICMP `Destination Unreachable`. Đây là tín hiệu mạng cơ bản, không chứng minh dịch vụ DNS hay UDP application trả lời đúng câu hỏi nghiệp vụ.

Nếu cần kiểm tra nội dung, dùng `match` với `send` và `expect` phù hợp protocol. Phải bảo đảm probe không làm thay đổi trạng thái backend và response đúng như kỳ vọng.

### 9.3. Interval, fails, passes và mandatory

Các tham số thường dùng:

| Tham số | Ý nghĩa |
| --- | --- |
| `interval` | Khoảng cách giữa các lần health check; mặc định 5 giây |
| `fails` | Số lần kiểm tra thất bại liên tiếp để đánh dấu unhealthy; mặc định 1 |
| `passes` | Số lần kiểm tra thành công liên tiếp để đánh dấu healthy; mặc định 1 |
| `mandatory` | Giữ server ở trạng thái checking ban đầu cho tới khi hoàn tất health check đầu tiên |
| `persistent` | Trong trường hợp hỗ trợ, giữ trạng thái up trước reload làm trạng thái ban đầu |
| `port` | Chỉ định port dùng cho health check, nếu khác port upstream |
| `udp` | Dùng UDP cho probe thay cho TCP mặc định |
| `match` | Tham chiếu bộ kiểm tra request/response định nghĩa trong context stream |

### 9.4. slow_start và server vừa phục hồi

Trong một số phiên bản/tính năng thương mại, `slow_start` cho phép peer hồi phục tăng dần weight thay vì nhận ngay toàn bộ lưu lượng. Điều này hữu ích khi backend vừa khởi động lại và cache, connection pool hoặc dữ liệu nóng chưa sẵn sàng.

`slow_start` không có sẵn như tính năng OSS chung trong stream upstream; kiểm tra edition/version trước khi dùng. Nếu không có, có thể điều phối đưa peer trở lại nhóm theo từng bước hoặc dùng cơ chế orchestration bên ngoài.

## 10. UDP upstream: cân bằng tải theo session

TCP và UDP có semantics khác nhau. TCP có connection được thiết lập; UDP là datagram không có handshake connection ở tầng transport. Nginx stream vẫn tạo khái niệm **UDP session** để gắn datagram của client với peer upstream và chuyển response về đúng client.

Ví dụ:

```nginx
stream {
    upstream dns_pool {
        server 10.0.2.11:53;
        server 10.0.2.12:53;
    }

    server {
        listen 53 udp;
        proxy_timeout 20s;
        proxy_pass dns_pool;
    }
}
```

Nginx nhận UDP datagram trên cổng 53, chọn upstream và relay datagram/response. Đối với cùng một UDP session, các datagram tiếp theo có thể được gắn với peer đã chọn cho tới khi session kết thúc hoặc binding được làm mới theo cấu hình.

### 10.1. Không coi mỗi UDP datagram là một lần chọn backend mới

Ví dụ client gửi nhiều DNS query qua cùng source endpoint:

```text
Client UDP endpoint
  ├── query 1 ──> DNS backend A
  ├── query 2 ──> DNS backend A
  └── query 3 ──> DNS backend A
```

Đây là mô hình session minh họa: Nginx duy trì binding của UDP session với upstream đã chọn. Nó không có nghĩa round-robin bắt buộc đổi backend sau từng datagram.

Nếu session kết thúc, timeout hoặc binding được reset theo cấu hình, một session mới có thể được chọn peer khác.

### 10.2. proxy_requests

`proxy_requests` đặt số datagram client sau đó binding giữa client và UDP session hiện tại bị bỏ; datagram tiếp theo có thể bắt đầu session mới. Directive có từ Nginx 1.15.7 và mặc định là 0.

Ví dụ:

```nginx
server {
    listen 53 udp;
    proxy_pass dns_pool;

    proxy_requests 100;
    proxy_timeout 20s;
}
```

Giá trị 100 là ví dụ để minh họa việc giới hạn số request datagram trước khi bỏ binding. Chọn giá trị thực theo giao thức ứng dụng và cách client tái sử dụng source endpoint; không đặt tùy tiện vì nó ảnh hưởng affinity/session behavior.

### 10.3. proxy_responses

`proxy_responses` chỉ định số datagram phản hồi mong đợi từ upstream cho mỗi datagram client khi dùng UDP; đây là gợi ý để xác định thời điểm kết thúc session. Mặc định số response không bị giới hạn. Nếu đặt 0, Nginx không kỳ vọng response, nhưng nếu response vẫn đến trong khi session chưa kết thúc, nó vẫn được xử lý.

Ví dụ với dịch vụ dạng query/response đơn giản:

```nginx
server {
    listen 15353 udp;
    proxy_pass dns_pool;

    proxy_responses 1;
    proxy_timeout 5s;
}
```

Chỉ dùng `proxy_responses 1` nếu giao thức thực sự có một response datagram tương ứng theo cách Nginx session model dự kiến. DNS, syslog, streaming UDP, protocol gửi nhiều response hoặc không response có semantics khác nhau; phải xác nhận trước khi cấu hình.

### 10.4. UDP không có TCP connect failure để dựa vào

UDP không có handshake TCP. Một lần gửi datagram có thể thành công ở local socket nhưng server không xử lý hoặc response không quay về. Do đó, passive failure detection qua lỗi connect không thể cung cấp cùng mức tín hiệu như TCP.

Đối với UDP:

- Firewall có thể drop datagram mà không gửi ICMP.
- Backend có thể nhận request nhưng không phản hồi.
- ICMP Destination Unreachable có thể xuất hiện nhưng không phải mọi lỗi ứng dụng đều sinh ICMP.
- Timeout của session chỉ cho biết không có hoạt động trong khoảng thời gian, không chứng minh backend đã chết.
- Active health check UDP có thể kiểm tra tín hiệu cơ bản; probe theo protocol cần được thiết kế riêng.

Nếu UDP service quan trọng, cần monitoring từ bên ngoài, metrics ứng dụng, active health check phù hợp edition hoặc health probe chuyên dụng.
## 11. Timeout, half-close và vòng đời session

### 11.1. proxy_connect_timeout

`proxy_connect_timeout` giới hạn thời gian Nginx chờ thiết lập kết nối tới upstream. Giá trị mặc định theo tài liệu stream proxy là 60 giây; có thể đặt thấp hơn cho dịch vụ nội bộ có yêu cầu latency rõ ràng.

```nginx
server {
    listen 9000;
    proxy_connect_timeout 2s;
    proxy_pass tcp_pool;
}
```

Đây là thời gian connect, không phải thời gian tối đa mà TCP session được phép tồn tại.

### 11.2. proxy_timeout

`proxy_timeout` đặt thời gian giữa hai thao tác đọc/ghi liên tiếp trên kết nối client hoặc upstream. Nếu không có dữ liệu được truyền trong khoảng này, Nginx đóng kết nối/session.

```nginx
server {
    listen 9000;
    proxy_connect_timeout 2s;
    proxy_timeout 30m;
    proxy_pass tcp_pool;
}
```

Một TCP session có thể tồn tại lâu hơn 30 phút nếu dữ liệu tiếp tục được trao đổi; ngược lại, session có thể bị đóng sớm nếu im lặng quá 30 phút. Đây không phải tổng lifetime cap.

### 11.3. proxy_half_close

`proxy_half_close on;` (từ Nginx 1.21.4) cho phép đóng mỗi chiều TCP độc lập. Khi bật, Nginx tiếp tục proxy cho tới khi cả hai phía đóng hướng tương ứng.

Điều này có thể cần với protocol dùng TCP half-close: một phía kết thúc gửi dữ liệu nhưng vẫn muốn nhận response. Mặc định là off. Chỉ bật khi ứng dụng cần semantics half-close và đã kiểm thử với client/backend.

### 11.4. proxy_socket_keepalive

`proxy_socket_keepalive on;` bật tùy chọn TCP SO_KEEPALIVE trên socket outbound tới upstream. Đây là TCP keepalive ở hệ điều hành, không phải cơ chế cân bằng tải hoặc health check ứng dụng.

TCP keepalive probes có thể giúp phát hiện peer không còn phản hồi sau các khoảng thời gian do OS điều khiển. Tham số hệ điều hành và firewall vẫn ảnh hưởng; không nhầm với `proxy_timeout`.

## 12. TLS passthrough và TLS termination trong stream

Stream có thể proxy TCP mà không giải mã TLS:

```text
TLS client ===== encrypted TCP =====> Nginx stream
                                          |
                                          +==== encrypted TCP ====> TLS backend
```

Trong TLS passthrough, Nginx relay byte stream. Backend mới là nơi kết thúc TLS và xử lý certificate/session. Nginx không nhìn thấy HTTP path hoặc status.

Cấu hình cơ bản:

```nginx
stream {
    upstream tls_backends {
        server 10.0.3.11:443;
        server 10.0.3.12:443;
    }

    server {
        listen 443;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass tls_backends;
    }
}
```

Nếu cần Nginx kết thúc TLS ở stream listener, cần stream SSL module và cấu hình `listen ... ssl`, certificate, key. Nếu Nginx tạo TLS tới backend, dùng `proxy_ssl on;` cùng các directive xác minh certificate/SNI phù hợp. Hai hướng này có cấu hình riêng.

### 12.1. SNI preread để chọn backend mà không giải mã TLS

Với module `ngx_stream_ssl_preread_module`, Nginx có thể đọc thông tin SNI trong ClientHello để chọn upstream mà không terminate TLS. Module này cần build option phù hợp và dùng `ssl_preread on;`.

Ví dụ:

```nginx
stream {
    map $ssl_preread_server_name $tls_backend {
        api.example.test api_tls;
        shop.example.test shop_tls;
        default fallback_tls;
    }

    upstream api_tls {
        server 10.0.3.11:443;
    }

    upstream shop_tls {
        server 10.0.3.12:443;
    }

    upstream fallback_tls {
        server 10.0.3.13:443;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_backend;
    }
}
```

SNI preread chỉ đọc metadata handshake cần thiết; Nginx vẫn không đọc HTTP path hoặc payload đã mã hóa. Client không gửi SNI hoặc dùng ECH có thể làm việc chọn backend theo SNI không khả dụng như ví dụ; cần default route và thiết kế phù hợp.

## 13. Logging và quan sát stream upstream

Stream access log ghi **session**, không ghi từng HTTP request. Mô-đun `ngx_stream_log_module` cung cấp các biến hữu ích:

```nginx
stream {
    log_format stream_detail
        '$remote_addr [$time_iso8601] '
        'protocol=$protocol status=$status '
        'session_time=$session_time '
        'sent=$bytes_sent received=$bytes_received '
        'upstream=$upstream_addr '
        'upstream_connect=$upstream_connect_time '
        'upstream_sent=$upstream_bytes_sent '
        'upstream_received=$upstream_bytes_received';

    access_log /var/log/nginx/stream-access.log stream_detail;

    # upstream/server blocks ở đây
}
```

Các trường chính:

| Biến | Ý nghĩa |
| --- | --- |
| `$remote_addr` | Địa chỉ client nhìn thấy tại Nginx |
| `$protocol` | Protocol listener/session, ví dụ TCP hoặc UDP |
| `$status` | Kết quả session theo stream module |
| `$session_time` | Thời gian session |
| `$bytes_sent` / `$bytes_received` | Byte gửi tới client / nhận từ client |
| `$upstream_addr` | Địa chỉ peer upstream được chọn/đã thử |
| `$upstream_connect_time` | Thời gian thiết lập kết nối upstream |
| `$upstream_bytes_sent` / `$upstream_bytes_received` | Byte gửi tới / nhận từ upstream |

`$upstream_addr` có thể chứa nhiều địa chỉ nếu đã thử nhiều peer. Đối chiếu với `$upstream_connect_time` và error log để biết lần thử nào thất bại và peer cuối cùng nào được kết nối.

### 13.1. Log session không thể hiện nội dung ứng dụng

Stream proxy không giải mã SQL, Redis command, SSH command hoặc payload UDP tùy ý. Access log ghi metadata của session và byte count; muốn biết nghiệp vụ thành công cần log/metrics ở backend.

Ví dụ TCP connect thành công chỉ chứng minh có thể mở socket, không chứng minh database login/query thành công. Với UDP, byte được gửi cũng không chứng minh server đã xử lý hay trả lời.

### 13.2. Metrics cần theo dõi

- Số active TCP connections và UDP sessions.
- Số connection mới theo thời gian.
- Connect failures, connect timeout và failover tries.
- Tỷ lệ session đóng bất thường.
- Session duration p50/p95/p99.
- Bytes sent/received và throughput.
- Peer selection distribution.
- Số peer bị passive-mark unavailable.
- Backend accept rate, CPU, memory, queue và application health.
- UDP packet loss/ICMP/firewall drop nếu có số liệu từ hệ điều hành hoặc network.

Cần so sánh log Nginx với metrics backend; chỉ một phía thường không đủ kết luận.
## 14. Lab TCP: cân bằng tải và passive failover

Lab này tạo hai TCP echo backend trên loopback, một Nginx stream listener và upstream group. Nó cho thấy:

1. Kết nối mới được phân phối tới các backend.
2. Mỗi TCP connection ở lại cùng backend.
3. Khi một backend không nhận kết nối, Nginx có thể thử peer khác trước khi kết nối upstream được thiết lập.

### 14.1. Điều kiện

- Nginx binary có stream module.
- Python 3.
- Một công cụ TCP client như `nc` hoặc `ncat`.
- Các cổng loopback `19001`, `19002` và `19000` còn trống.

Kiểm tra Nginx:

```bash
nginx -v
nginx -V
nginx -t
```

Nếu stream module là dynamic, kiểm tra cấu hình `load_module` và đường dẫn module trước khi tiếp tục.

### 14.2. Tạo TCP echo backend

Tạo file `tcp_echo.py`:

```python
import socket
import sys
import threading

label = sys.argv[1]
port = int(sys.argv[2])


def handle_client(conn, address):
    with conn:
        conn.sendall(f"backend={label} peer={address}\n".encode())
        while True:
            data = conn.recv(4096)
            if not data:
                break
            conn.sendall(data)


server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind(("127.0.0.1", port))
server.listen(100)

print(f"{label} listening on 127.0.0.1:{port}")

while True:
    conn, address = server.accept()
    threading.Thread(
        target=handle_client,
        args=(conn, address),
        daemon=True,
    ).start()
```

Chạy hai backend ở hai terminal riêng:

```bash
python tcp_echo.py A 19001
```

```bash
python tcp_echo.py B 19002
```

Mỗi backend gửi nhãn của nó ngay khi client kết nối, sau đó echo dữ liệu nhận được.

### 14.3. Cấu hình Nginx stream upstream

Thêm vào context `stream`:

```nginx
stream {
    log_format tcp_lab
        '$remote_addr protocol=$protocol status=$status '
        'session_time=$session_time upstream=$upstream_addr '
        'connect_time=$upstream_connect_time '
        'sent=$bytes_sent received=$bytes_received';

    access_log /var/log/nginx/tcp-lab.log tcp_lab;

    upstream tcp_lab_pool {
        zone tcp_lab_pool 64k;

        server 127.0.0.1:19001 weight=1
            max_fails=1 fail_timeout=10s;
        server 127.0.0.1:19002 weight=1
            max_fails=1 fail_timeout=10s;
    }

    server {
        listen 127.0.0.1:19000;

        proxy_connect_timeout 1s;
        proxy_timeout 60s;

        proxy_next_upstream on;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 3s;

        proxy_pass tcp_lab_pool;
    }
}
```

Các địa chỉ đều bind loopback, chỉ phục vụ lab trên máy hiện tại. Nếu dùng Nginx production, đặt block vào đúng instance lab riêng hoặc đảm bảo file cấu hình chỉ được nạp ở môi trường thử nghiệm.

### 14.4. Kiểm tra cấu hình và mở kết nối

```bash
sudo nginx -t
sudo nginx -s reload
```

Mở kết nối tới Nginx:

```bash
nc -v 127.0.0.1 19000
```

Kỳ vọng dòng đầu tiên cho biết `backend=A` hoặc `backend=B`. Gửi nhiều chuỗi, backend đã chọn sẽ echo lại dữ liệu trên cùng kết nối.

Mở nhiều terminal/client mới để tạo các TCP connection mới. Với weight bằng nhau, các kết nối mới sẽ được phân phối tương đối cân bằng theo weighted round-robin; số lần thử ít có thể chưa chia đúng 50/50.

### 14.5. Quan sát một connection không đổi backend giữa chừng

Trong một terminal, giữ kết nối `nc` đang mở. Gửi nhiều dòng dữ liệu và quan sát nhãn backend ban đầu. Mọi dữ liệu trên connection đó vẫn được relay tới cùng backend.

Mở terminal thứ hai và tạo connection mới. Nginx có thể chọn backend khác. Điều này chứng minh lựa chọn upstream diễn ra ở thời điểm tạo session, không phải từng dòng dữ liệu.

### 14.6. Tái hiện backend lỗi và failover

Dừng một trong hai Python backend (ví dụ backend A) bằng Ctrl+C. Tạo kết nối mới tới Nginx:

```bash
nc -v 127.0.0.1 19000
```

Nếu Nginx chọn A trước, connect tới A sẽ thất bại; với `proxy_next_upstream on`, Nginx có thể thử B trong giới hạn tries/timeout. Passive failure counter của A cũng được cập nhật theo điều kiện kết nối thất bại.

Lặp lại các kết nối mới trong thời gian `fail_timeout` để quan sát peer A bị tạm đánh dấu unavailable. Khi A khởi động lại, sau khoảng thời gian phù hợp Nginx có thể thử lại và đưa A vào lựa chọn khi connect thành công.

Không dùng một session đã kết nối trước đó để chứng minh failover: session đó đã gắn với backend cũ. Phải tạo **connection mới**.

### 14.7. Đối chiếu log

Đọc file access log stream đã cấu hình:

```bash
sudo tail -f /var/log/nginx/tcp-lab.log
```

Quan sát `upstream`, `connect_time`, `session_time` và byte count. Error log Nginx sẽ giúp nhận diện connect refused/timeout. Khi backend A bị dừng, các kết nối mới có thể cho thấy Nginx thử peer A rồi peer B, tùy thứ tự lựa chọn và trạng thái passive.

### 14.8. Thử least_conn

Đổi upstream thành:

```nginx
upstream tcp_lab_pool {
    zone tcp_lab_pool 64k;
    least_conn;

    server 127.0.0.1:19001;
    server 127.0.0.1:19002;
}
```

Mở một kết nối dài tới Nginx và giữ nó hoạt động. Các connection mới có thể được chọn về peer có ít active connections hơn. Đóng kết nối đang giữ rồi tiếp tục thử.

Kết quả ngắn hạn phụ thuộc thời điểm và số worker; mục tiêu là quan sát cơ chế active connection count, không chứng minh một phân phối chính xác trong vài lần thử.
## 15. Lab UDP: hiểu session và datagram

Lab UDP đơn giản giúp thấy stream module chuyển datagram qua một session. Tạo file `udp_echo.py`:

```python
import socket
import sys

label = sys.argv[1]
port = int(sys.argv[2])

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("127.0.0.1", port))

print(f"{label} listening on 127.0.0.1:{port}")

while True:
    data, address = sock.recvfrom(65535)
    response = f"backend={label} received=".encode() + data
    sock.sendto(response, address)
```

Chạy hai backend:

```bash
python udp_echo.py A 19101
```

```bash
python udp_echo.py B 19102
```

Cấu hình Nginx:

```nginx
stream {
    log_format udp_lab
        '$remote_addr protocol=$protocol status=$status '
        'session_time=$session_time upstream=$upstream_addr '
        'sent=$bytes_sent received=$bytes_received';

    access_log /var/log/nginx/udp-lab.log udp_lab;

    upstream udp_lab_pool {
        zone udp_lab_pool 64k;
        server 127.0.0.1:19101;
        server 127.0.0.1:19102;
    }

    server {
        listen 127.0.0.1:19100 udp;
        proxy_timeout 5s;
        proxy_pass udp_lab_pool;
    }
}
```

Nạp cấu hình sau khi kiểm tra `nginx -t`. Gửi datagram bằng công cụ UDP client có sẵn:

```bash
printf 'hello-1' | nc -u -w 1 127.0.0.1 19100
printf 'hello-2' | nc -u -w 1 127.0.0.1 19100
```

Hành vi của `nc -u` khác nhau theo implementation; một số phiên bản chờ response, một số đóng socket sau timeout. Có thể dùng Python UDP client để gửi nhiều datagram từ cùng socket nếu cần quan sát session ổn định.

Ví dụ client Python:

```python
import socket
import time

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.settimeout(2)

for i in range(3):
    message = f"probe-{i}".encode()
    sock.sendto(message, ("127.0.0.1", 19100))
    try:
        data, address = sock.recvfrom(65535)
        print(data.decode())
    except socket.timeout:
        print("no response")
    time.sleep(0.2)

sock.close()
```

Khi cùng socket client gửi các datagram liên tiếp, có thể thấy các response cùng backend do session binding. Đóng socket và chạy lại tạo client endpoint mới, session mới có thể được gắn peer khác. Đây là minh họa hành vi session, không phải cam kết mọi lần test sẽ luân phiên chính xác A/B.

## 16. Lỗi thường gặp khi cấu hình stream upstream

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `unknown directive "stream"` | Binary thiếu stream core module hoặc chưa load dynamic module | Kiểm tra `nginx -V`, package/module và `load_module` |
| `stream` đặt trong `http` gây lỗi | Sai context | Đặt `stream` ở main context ngang hàng `http` |
| `upstream` không được nhận diện trong stream | Khối upstream đặt nhầm context hoặc include sai | Đặt upstream bên trong `stream` |
| TCP listener mở nhưng client không tới backend | Sai `proxy_pass`, backend port hoặc firewall | Kiểm tra connect tới backend từ host Nginx |
| Mọi kết nối đều vào một backend | Connection cũ được giữ lâu, hash key, weight hoặc peer còn lại không khả dụng | Tạo nhiều kết nối mới và xem upstream log |
| least_conn không chia đều byte | Thuật toán đếm connection, không đo throughput | Đo active connections và traffic; chọn kiến trúc phù hợp |
| Peer down nhưng vẫn có session hiện tại | Session TCP đã được thiết lập từ trước | Tạo connection mới; stream không migrate session đang chạy |
| proxy_next_upstream không failover sau khi backend reset giữa luồng | Retry chỉ áp dụng khi không thiết lập được upstream connection | Thiết kế reconnect/resume ở client/app |
| max_fails không loại peer duy nhất | Group chỉ có một server; tham số bị bỏ qua | Thêm peer dự phòng hoặc dùng giám sát bên ngoài |
| Passive health check không phát hiện lỗi khi không có traffic | Không có kết nối thực để tạo tín hiệu | Dùng active probe/monitoring |
| UDP backend im lặng nhưng không bị đánh dấu lỗi | UDP không có TCP connect handshake; lỗi có thể bị drop | Dùng active UDP/application probe và metrics |
| backup peer không được chọn | Primary chưa bị đánh dấu unavailable hoặc thuật toán không tương thích | Kiểm tra trạng thái peer và thuật toán |
| backup kết hợp hash/random báo lỗi | Hai cơ chế không tương thích | Dùng round-robin/least_conn hoặc thiết kế khác |
| max_conns vượt dự tính | Không có zone nên limit theo worker | Dùng shared memory zone và tính theo instance |
| Nhiều worker có trạng thái peer không đồng nhất | Upstream runtime state không chia sẻ | Cấu hình zone phù hợp |
| DNS backend thay IP nhưng Nginx không cập nhật | Thiếu resolve/resolver/zone hoặc phiên bản không hỗ trợ | Kiểm tra version và DNS runtime config |
| UDP response không về client | Backend không phản hồi, sai proxy_responses hoặc timeout | Kiểm tra session, response count và network path |
| UDP session bị đóng quá sớm | proxy_timeout ngắn hoặc response semantics không phù hợp | Điều chỉnh timeout và proxy_responses |
| TLS passthrough bị lỗi certificate ở client | Backend TLS/certificate sai hoặc Nginx route nhầm peer | Kiểm tra certificate ở backend, SNI và route |
| Stream log không xuất hiện theo từng request | Stream access log ghi session, không phải HTTP request | Kiểm tra khi session kết thúc và cấu hình log module |
| Health check directive không hoạt động ở OSS | Stream active health check là tính năng NGINX Plus | Dùng passive check hoặc external monitor |
| Backend phục hồi nhưng quá tải ngay | Nhận lại toàn bộ lưu lượng mới ngay sau recovery | Dùng slow start nếu edition hỗ trợ hoặc điều phối ramp-up |

## 17. Checklist triển khai production

1. **Kiểm tra module:** stream core và proxy/upstream modules có trong binary đang chạy.
2. **Đặt đúng context:** `stream` ngang hàng `http`; `upstream` nằm trong `stream`.
3. **Xác định đơn vị cân bằng:** TCP connection hoặc UDP session; không giả định cân bằng theo request/datagram.
4. **Chọn thuật toán:** round-robin, least_conn, hash consistent hoặc random theo thời lượng/tính ổn định mong muốn.
5. **Thiết kế peer:** weight, backup, down, max_conns và địa chỉ DNS/socket.
6. **Chia sẻ trạng thái:** dùng zone khi cần runtime state chung giữa worker và giới hạn kết nối ở phạm vi mong muốn.
7. **Thiết kế passive detection:** max_fails/fail_timeout; nhớ điều kiện chỉ có một server trong nhóm.
8. **Giới hạn failover:** proxy_next_upstream, tries, timeout và connect timeout.
9. **Không kỳ vọng migrate session:** kết nối đã thiết lập không thể chuyển sang backend khác giữa stream.
10. **Phân biệt active/passive health:** active stream health check cần NGINX Plus; thiết kế probe đúng protocol.
11. **Xử lý UDP riêng:** session binding, proxy_requests, proxy_responses, timeout và đặc điểm không có handshake.
12. **Bảo vệ TLS:** nếu stream terminate TLS hoặc tạo TLS upstream, cấu hình certificate/SNI/verify theo đúng trust boundary.
13. **Giữ thông tin client:** nếu dùng PROXY protocol, phải bật đồng bộ ở cả Nginx và backend; không gửi tới backend không hỗ trợ.
14. **Đặt timeout theo protocol:** connect timeout, proxy timeout, half-close và TCP keepalive không cùng ý nghĩa.
15. **Quan sát session:** log upstream address, connect time, session time, bytes và error log.
16. **Kiểm thử lỗi:** dừng backend, mất mạng, DNS đổi IP, UDP drop, backend phục hồi và client reconnect.
17. **Đánh giá capacity:** active connections, workers, file descriptors, backend limits và session duration.
18. **Kiểm tra cấu hình trước reload:** `nginx -t` và `nginx -T`; triển khai staging trước production.
## 18. Bài tập vận dụng có đáp án

**Câu 1.** `stream` và `http` có thể đặt lồng nhau không?

**Đáp án:** Không. Đây là hai context cấp cao ngang hàng. Stream proxy xử lý TCP/UDP session; HTTP proxy xử lý HTTP request.

**Câu 2.** Mặc định stream upstream dùng thuật toán nào?

**Đáp án:** Weighted round-robin. Weight mặc định của mỗi server là 1.

**Câu 3.** Với TCP stream, Nginx chọn backend cho từng gói TCP hay từng connection?

**Đáp án:** Chọn peer khi tạo connection upstream cho client session; byte stream tiếp theo vẫn đi tới peer đó.

**Câu 4.** `least_conn` chọn backend dựa trên số byte đang truyền?

**Đáp án:** Không. Nó xét số active connections và weight; không đo trực tiếp throughput hay CPU.

**Câu 5.** `hash $remote_addr consistent` có bảo đảm session state được đồng bộ giữa backend không?

**Đáp án:** Không. Nó chỉ ánh xạ key tới peer và giảm remap khi membership thay đổi; replication/session storage là trách nhiệm ứng dụng.

**Câu 6.** `max_fails=2 fail_timeout=10s` có nghĩa server luôn bị tắt sau đúng hai lỗi trong toàn bộ vòng đời?

**Đáp án:** Không. Nó xét hai lần thất bại trong cửa sổ fail_timeout và đánh dấu unavailable trong khoảng thời gian tương ứng; sau đó có thể được thử lại.

**Câu 7.** Vì sao upstream group chỉ có một peer không thể dựa vào max_fails để loại peer?

**Đáp án:** Nginx bỏ qua max_fails/fail_timeout khi nhóm chỉ có một server; không có peer khác để failover.

**Câu 8.** Nginx OSS có active stream health check định kỳ built-in không?

**Đáp án:** Không. Stream active health check module là tính năng NGINX Plus; OSS có passive failure detection và có thể kết hợp monitor bên ngoài.

**Câu 9.** Backend TCP đã accept kết nối rồi reset sau khi nhận một phần dữ liệu. Nginx có thể chuyển phần còn lại sang peer B không?

**Đáp án:** Không. Failover stream áp dụng khi không thiết lập được upstream connection; sau khi relay đã bắt đầu, session bị lỗi và client cần reconnect theo protocol.

**Câu 10.** `proxy_next_upstream_tries 2` và `proxy_next_upstream_timeout 3s` giải quyết vấn đề gì?

**Đáp án:** Giới hạn số lần thử peer và thời gian dành cho việc chuyển kết nối sang peer tiếp theo khi upstream connection không thiết lập được.

**Câu 11.** Một UDP client gửi năm datagram từ cùng endpoint. Nginx có bắt buộc phân phối mỗi datagram tới một backend khác không?

**Đáp án:** Không. Nginx tạo UDP session/binding và có thể giữ các datagram cùng session với peer đã chọn; binding chỉ thay đổi theo session lifecycle và cấu hình như proxy_requests.

**Câu 12.** `proxy_timeout 30s` có giới hạn tổng thời gian TCP session là 30 giây không?

**Đáp án:** Không. Nó giới hạn khoảng thời gian giữa các thao tác đọc/ghi liên tiếp; session có thể tồn tại lâu hơn nếu dữ liệu tiếp tục được trao đổi.

**Câu 13.** `proxy_responses 1` có phù hợp cho mọi dịch vụ UDP không?

**Đáp án:** Không. Nó giả định số datagram response theo semantics tương ứng. Protocol gửi nhiều response, không response hoặc streaming UDP cần cấu hình khác.

**Câu 14.** `max_conns=100` không có `zone` trên bốn workers có thể giới hạn tổng peer ở 100 không?

**Đáp án:** Không nhất thiết. Khi không có shared memory zone, giới hạn áp dụng theo worker; tổng có thể lớn hơn. Dùng zone nếu cần trạng thái chung.

**Câu 15.** `backup` có thể dùng chung với `hash consistent` không?

**Đáp án:** Không theo giới hạn stream upstream được tài liệu hóa; backup không tương thích với hash/random. Chọn thuật toán tương thích.

**Câu 16.** TCP connect health check thành công có chứng minh database query hoạt động không?

**Đáp án:** Không. Nó chỉ xác nhận khả năng thiết lập TCP connection; cần probe protocol/application hoặc health endpoint để kiểm tra nghiệp vụ.

## 19. Ghi nhớ khi vận hành

Nhóm upstream trong stream có ba nhiệm vụ tách biệt:

```text
1. Load balancing
   Chọn peer cho TCP connection hoặc UDP session.

2. Failure detection
   Quan sát connect error/timeout (passive) hoặc probe định kỳ
   nếu edition/module hỗ trợ (active).

3. Failover
   Thử peer khác khi chưa thiết lập được upstream connection;
   không chuyển một TCP stream đã chạy dở sang peer mới.
```

Nắm rõ ranh giới này giúp thiết kế đúng kỳ vọng. Nginx stream là bộ chuyển tiếp kết nối hiệu quả, nhưng không hiểu state của database, message broker hay protocol tùy chỉnh. Muốn phục hồi giao dịch hoặc stream đang chạy, ứng dụng cần reconnect, resume, idempotency và cơ chế đồng bộ trạng thái riêng.

**Kết luận:** `ngx_stream_upstream_module` nhóm backend và chọn peer cho kết nối TCP hoặc phiên UDP; weighted round-robin, least_conn, hash và random đáp ứng các tiêu chí phân phối khác nhau. `max_fails`/`fail_timeout` cung cấp passive failure detection trong Nginx OSS, còn active stream health checks là tính năng NGINX Plus. `proxy_next_upstream` có thể thử peer khác khi không thiết lập được upstream connection, nhưng không thể di chuyển một TCP stream đã bắt đầu. Với UDP, cần hiểu session binding và timeout riêng, đồng thời kết hợp probe/metrics ứng dụng để đánh giá sức khỏe thực.

## Tài liệu tham khảo

- [Nginx — ngx_stream_core_module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html)
- [Nginx — ngx_stream_upstream_module](https://nginx.org/en/docs/stream/ngx_stream_upstream_module.html)
- [Nginx — ngx_stream_proxy_module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html)
- [Nginx — ngx_stream_upstream_hc_module](https://nginx.org/en/docs/stream/ngx_stream_upstream_hc_module.html)
- [Nginx — ngx_stream_log_module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html)
- [Nginx — ngx_stream_ssl_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_module.html)
- [Nginx — ngx_stream_ssl_preread_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html)
- [Nginx — Building nginx from Sources](https://nginx.org/en/docs/configure.html)
