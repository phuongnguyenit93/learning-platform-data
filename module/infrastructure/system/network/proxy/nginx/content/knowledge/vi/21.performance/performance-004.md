# Chi phí kết nối client cùng kết nối upstream trong bài toán dung lượng

## 1. Reverse proxy tiêu thụ kết nối ở hai phía

Trong chương **Hiệu năng** của module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS. Module còn mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

Khi Nginx nhận một request từ client rồi chuyển tiếp tới ứng dụng, worker thường quản lý ít nhất hai socket độc lập:

- Một kết nối client → Nginx.
- Một kết nối Nginx → upstream trong thời gian request cần backend.

Hai socket này tiêu thụ tài nguyên ở các phía khác nhau. Kết nối client có thể ở trạng thái keepalive và chờ request tiếp theo; kết nối upstream cũng có thể được giữ idle trong pool để tái sử dụng. Với WebSocket hoặc một stream dài, cả hai phía có thể phải duy trì trong suốt phiên.

Vì vậy, chỉ đếm số client đang truy cập là chưa đủ để sizing Nginx. Cần tính cả kết nối upstream đang hoạt động, kết nối upstream idle, giới hạn file descriptor, số worker, thời gian giữ keepalive, cách client multiplex request và năng lực chấp nhận kết nối của backend.

Sau bài này, bạn có thể:

1. Phân biệt kết nối TCP, kết nối HTTP keepalive và request/stream.
2. Giải thích chi phí socket ở phía client và upstream.
3. Cấu hình keepalive cho client và upstream đúng cách.
4. Hiểu `worker_connections`, `worker_processes` và giới hạn file descriptor.
5. Ước lượng số kết nối đồng thời cho reverse proxy bằng mô hình dung lượng.
6. Đánh giá tác động của HTTP/2, TLS, WebSocket và request dài.
7. Giới hạn kết nối tới từng upstream bằng `max_conns` khi phù hợp.
8. Theo dõi backlog, ephemeral ports, file descriptor và trạng thái kết nối.
9. Dùng access log, `stub_status`, `ss` và `/proc` để chẩn đoán.
10. Thực hành quan sát client connection và upstream keepalive bằng Nginx cùng Python.

## 2. Phân biệt request, stream và connection

### 2.1. Một request proxy thường đi qua hai socket

Mô hình HTTP/1.1 đơn giản:

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx worker
    participant U as Upstream app
    C->>N: TCP connection A
    C->>N: HTTP request
    N->>U: TCP connection B
    N->>U: Forward HTTP request
    U-->>N: HTTP response
    N-->>C: HTTP response
    Note over C,N: Connection A có thể giữ keepalive
    Note over N,U: Connection B có thể trở về upstream keepalive pool
```

Kết nối A và B là hai TCP connection riêng. Nginx đọc request từ A, tạo hoặc lấy một kết nối tới upstream qua B, chuyển dữ liệu và gửi response về A.

Trong thời gian xử lý, worker cần quản lý cả hai connection. Khi response hoàn tất:

- Kết nối client có thể trở thành idle keepalive để chờ request tiếp theo.
- Kết nối upstream có thể được trả về pool nếu giao thức và cấu hình cho phép.
- Nếu không tái sử dụng, Nginx đóng kết nối tương ứng.

### 2.2. Connection không đồng nghĩa với request

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| TCP connection | Socket TCP đã được thiết lập giữa hai endpoint | Client kết nối tới Nginx port 443 |
| HTTP request | Một lần yêu cầu tài nguyên trên HTTP | `GET /products/42` |
| HTTP keepalive | Tái sử dụng cùng TCP connection cho nhiều request tuần tự | Một browser tải nhiều file qua cùng connection HTTP/1.1 |
| HTTP/2 stream | Một luồng request/response logic trong kết nối HTTP/2 | Nhiều request chạy đồng thời trên một TCP connection |
| Upstream connection | Socket do Nginx mở tới backend | Nginx kết nối `10.0.0.11:9000` |
| WebSocket session | Kết nối hai chiều tồn tại lâu sau HTTP Upgrade | Client chat giữ tunnel tới backend |

Một client có thể gửi nhiều request qua một connection. Ngược lại, một request proxy có thể cần một upstream connection khác. Khi tính `worker_connections`, Nginx đếm connection, không đếm số request như một đơn vị tương đương.

### 2.3. HTTP/1.1 keepalive và HTTP/2 multiplexing

Với HTTP/1.1 keepalive, nhiều request có thể lần lượt dùng chung một TCP connection. Trong cách dùng thông thường, một connection HTTP/1.1 xử lý một request tại một thời điểm; sau khi response xong, connection trở về trạng thái idle để tái sử dụng.

HTTP/2 cho phép nhiều stream đồng thời trên cùng một TCP connection. Một client có thể mở một connection HTTP/2 tới Nginx nhưng có nhiều request đang xử lý cùng lúc.

Điều này làm thay đổi phép tính:

- Số client TCP connection có thể thấp hơn số request đang chạy.
- Mỗi stream vẫn tiêu thụ bộ nhớ, trạng thái xử lý và có thể cần upstream work.
- Nếu upstream dùng HTTP/1.1, nhiều request đồng thời vẫn có thể cần nhiều upstream connections.
- `worker_connections` đếm socket connection; nó không phải giới hạn số HTTP/2 stream.

### 2.4. Kết nối dài giữ tài nguyên lâu hơn

WebSocket, gRPC streaming, tải file dài hoặc request tới backend chậm có thể giữ connection lâu. Một connection không gửi dữ liệu trong một khoảng thời gian vẫn có thể chiếm một connection slot nếu nó đang ở trạng thái keepalive hoặc chờ stream.

Do đó, số connection đồng thời phụ thuộc không chỉ RPS mà còn thời gian sống của connection, thời gian xử lý request và thời gian idle mà Nginx giữ lại.

## 3. Chi phí của kết nối client

### 3.1. Client keepalive giảm số lần bắt tay TCP/TLS

Nếu client đóng TCP sau mỗi response, request tiếp theo phải tạo connection mới. Với HTTPS, quá trình tạo connection mới còn có thể phát sinh TLS handshake. Keepalive cho phép client tái sử dụng connection đã thiết lập:

```nginx
http {
    keepalive_timeout 30s;
    keepalive_requests 1000;
    keepalive_time 1h;
}
```

- `keepalive_timeout`: thời gian Nginx giữ client connection idle để chờ request tiếp theo.
- `keepalive_requests`: số request tối đa được phục vụ trên một client keepalive connection trước khi đóng.
- `keepalive_time`: giới hạn tổng thời gian xử lý request qua một keepalive connection; sau ngưỡng, connection được đóng sau lần xử lý request tiếp theo.

`keepalive_timeout` mặc định là 75 giây trong tài liệu Nginx hiện hành. `keepalive_requests` mặc định là 1000; trước Nginx 1.19.10 mặc định là 100. `keepalive_time` xuất hiện từ Nginx 1.19.10. Kiểm tra phiên bản thực tế trước khi dựa vào mặc định.

### 3.2. Keepalive có lợi nhưng cũng giữ socket idle

Keepalive giảm:

- TCP connection setup.
- TLS handshake lặp lại.
- CPU xử lý handshake.
- Độ trễ request kế tiếp.
- Connection churn và một phần áp lực TIME_WAIT.

Nhưng connection idle vẫn tiêu thụ:

- Một connection slot trong worker.
- Một file descriptor.
- Bộ nhớ cho trạng thái connection và TLS nếu có.
- Một phần tài nguyên kernel như socket buffer và bảng trạng thái TCP.

Nếu `keepalive_timeout` quá dài, nhiều client ít hoạt động có thể giữ socket idle và làm cạn `worker_connections` dù số request đang xử lý thấp. Nếu quá ngắn, client phải kết nối lại thường xuyên, tăng CPU và độ trễ. Chọn thời gian theo hành vi client, tải và giới hạn tài nguyên.

### 3.3. keepalive_requests giúp tái tạo connection có kiểm soát

`keepalive_requests` giới hạn số request trên một client connection. Đặt giá trị quá thấp làm tăng connection churn; đặt quá cao có thể giữ bộ nhớ cấp cho connection lâu hơn. Nginx khuyến nghị không đặt giá trị quá cao nếu không có lý do đo đạc cụ thể.

Ví dụ:

```nginx
server {
    listen 8080;
    keepalive_timeout 30s;
    keepalive_requests 500;
}
```

Giá trị này là chính sách phía client. Nó không điều khiển số request mà một upstream connection được tái sử dụng; upstream có bộ directive keepalive riêng.

### 3.4. TCP keepalive khác HTTP keepalive

Hai khái niệm có tên gần nhau nhưng mục đích khác:

- **HTTP keepalive:** giữ kết nối HTTP mở để tái sử dụng cho request kế tiếp.
- **TCP keepalive (`SO_KEEPALIVE`):** kernel gửi probe để kiểm tra peer còn phản hồi trong các kết nối idle lâu.

`keepalive_timeout` điều khiển thời gian giữ HTTP connection idle. Tham số `so_keepalive` trên `listen` điều khiển TCP keepalive ở socket. Bật TCP keepalive không tự động khiến HTTP connection được tái sử dụng và không thay thế timeout của ứng dụng hoặc proxy.

## 4. Chi phí và tái sử dụng kết nối upstream

### 4.1. Upstream keepalive là pool connection idle theo worker

Nginx có thể giữ các upstream connection đã dùng xong ở trạng thái idle để request sau tái sử dụng:

```nginx
upstream app_backend {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;

    keepalive 32;
    keepalive_timeout 30s;
    keepalive_requests 500;
}
```

`keepalive 32` đặt số lượng tối đa **kết nối idle** được lưu trong cache keepalive của mỗi worker process cho upstream group này. Nếu vượt giới hạn, các connection idle ít được dùng gần đây nhất sẽ bị đóng.

Nếu có 4 worker và `keepalive 32`, một upstream group có thể giữ tới khoảng 128 idle upstream connections trên toàn bộ các worker. Con số thực tế còn phụ thuộc backend được chọn, số location/group, timeout, request rate và số connection có thể tái sử dụng.

### 4.2. keepalive không giới hạn tổng upstream connections

Đây là điểm quan trọng: `keepalive 32` không có nghĩa Nginx chỉ mở tối đa 32 kết nối tới upstream. Nó chỉ giới hạn số connection **idle được giữ lại để tái sử dụng** trong cache của mỗi worker.

Khi có nhiều request đồng thời, Nginx vẫn có thể mở thêm các upstream connection đang active. Vì vậy, không dùng `keepalive` thay cho giới hạn concurrency backend.

### 4.3. Cấu hình HTTP/1.1 để upstream keepalive hoạt động

Ví dụ tương thích với nhiều phiên bản Nginx:

```nginx
upstream app_backend {
    server 127.0.0.1:9000;
    keepalive 32;
}

server {
    listen 8080;

    location / {
        proxy_pass http://app_backend;

        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

Đối với HTTP upstream, cần dùng HTTP/1.1 hoặc HTTP/2 và xóa header `Connection` để connection có thể được giữ lại. Trong các bản Nginx trước 1.29.7, `proxy_http_version` mặc định là 1.0; cấu hình tường minh giúp tránh phụ thuộc mặc định. Từ 1.29.7, mặc định là HTTP/1.1 và upstream keepalive cache được bật mặc định với giới hạn 32 idle connections mỗi worker, nhưng vẫn nên đọc cấu hình và phiên bản đang chạy thay vì giả định.

Nếu upstream đóng connection, gửi `Connection: close`, hoặc không hỗ trợ persistent HTTP, Nginx không thể tái sử dụng connection đó.

### 4.4. Giới hạn tuổi và số request của upstream connection

Có thể điều khiển pool upstream:

```nginx
upstream app_backend {
    server 127.0.0.1:9000;

    keepalive 32;
    keepalive_timeout 30s;
    keepalive_requests 500;
    keepalive_time 30m;
}
```

- `keepalive_timeout`: thời gian giữ một upstream connection idle trong pool.
- `keepalive_requests`: số request tối đa trên một upstream keepalive connection.
- `keepalive_time`: thời gian tối đa xử lý request qua connection; sau ngưỡng, connection đóng sau lần request tiếp theo.

`keepalive_requests` và `keepalive_time` giúp connection được thay mới định kỳ, tránh giữ tài nguyên cấp phát cho một connection quá lâu. Các directive này có mốc phiên bản riêng; kiểm tra tài liệu đúng bản Nginx đang cài.

### 4.5. TLS tới upstream cũng hưởng lợi từ connection reuse

Nếu Nginx kết nối HTTPS tới backend, reuse một upstream TLS connection có thể tránh lặp lại TCP/TLS handshake cho mỗi request. Điều này giảm CPU và latency, nhưng idle upstream TLS connections vẫn chiếm socket và memory.

Connection reuse không thay thế xác minh TLS upstream. Cấu hình xác minh certificate, SNI và CA vẫn phải đúng khi dùng HTTPS tới backend.

## 5. worker_connections và worker_processes

### 5.1. worker_connections là số connection trên mỗi worker

Cấu hình:

```nginx
worker_processes auto;

events {
    worker_connections 4096;
}
```

- `worker_processes`: số worker process.
- `worker_connections`: số connection đồng thời tối đa mà mỗi worker có thể mở.

Tài liệu Nginx hiện hành ghi mặc định `worker_connections` là 512. Giá trị này bao gồm **mọi connection do worker quản lý**, kể cả kết nối tới client và kết nối tới proxied server. Nó không chỉ là số client.

Tổng giới hạn lý thuyết theo connection slot:

```text
total worker connection slots
≈ worker_processes × worker_connections
```

Ví dụ 4 worker và 4096 connection mỗi worker:

```text
4 × 4096 = 16.384 connection slots
```

Đây là giới hạn lý thuyết trước khi tính file descriptor, socket listening, connection phân bố không đều, upstream idle pool và các tài nguyên khác.

### 5.2. Vì sao proxy thường cần khoảng hai slot cho một request đang hoạt động?

Với HTTP/1.1 reverse proxy thông thường, một request đang được chuyển tiếp thường có:

1. Một client connection tới Nginx.
2. Một upstream connection tới backend.

Nếu 1000 request đồng thời đều đang chờ backend, có thể cần khoảng 2000 connection slots chỉ cho hai phía đó. Chưa tính client keepalive idle, upstream keepalive idle, listener và các connection khác.

Đây là quy tắc ước lượng, không phải hằng số tuyệt đối. HTTP/2 multiplex nhiều stream trên một client connection; upstream connection reuse có thể thay đổi theo mức đồng thời; WebSocket hoặc stream dài thường giữ cặp client/upstream trong suốt phiên.

### 5.3. Ví dụ tính slot trên một cụm worker

Giả sử:

- 4 worker.
- `worker_connections 4096`.
- 3000 client connection đang idle keepalive.
- 2000 request proxy đang hoạt động, mỗi request dùng một client socket và một upstream socket.
- 256 upstream idle keepalive connections.

Ước lượng:

```text
client idle connections       = 3.000
active proxy client sockets   = 2.000
active upstream sockets       = 2.000
idle upstream keepalive       =   256
--------------------------------------
ước lượng connection slots   = 7.256
```

Tổng lý thuyết là 16.384 slots. Tuy nhiên, cần tính thêm listener, các kết nối nội bộ, sự phân bố giữa worker, giới hạn FD và connection dài. Không nên vận hành sát 100% giới hạn; hãy chừa headroom cho burst và thay đổi traffic.

### 5.4. worker_connections không phải giới hạn file descriptor

Một worker còn mở các file descriptor khác:

- Listening sockets.
- Access/error log.
- File tĩnh đang đọc.
- Cache files và temporary files.
- Upstream/client sockets.
- Các file hoặc socket khác do module sử dụng.

Do đó, giới hạn open files của process có thể thấp hơn `worker_connections`. Tài liệu Nginx nêu số connection thực tế không thể vượt giới hạn file mở hiện hành.

## 6. File descriptor và giới hạn hệ điều hành

### 6.1. worker_rlimit_nofile

Nginx có directive để đặt giới hạn file descriptor cho worker:

```nginx
worker_rlimit_nofile 16384;
```

`worker_rlimit_nofile` thay đổi `RLIMIT_NOFILE` cho worker process. Giá trị này phải tương thích với giới hạn do hệ điều hành hoặc service manager cấp cho Nginx.

Ví dụ `worker_connections 8192` nhưng process chỉ được mở 1024 file descriptor thì worker không thể sử dụng đủ 8192 connection slots.

### 6.2. systemd LimitNOFILE

Nếu Nginx chạy dưới systemd, unit có thể đặt giới hạn open files. Ví dụ override:

```ini
[Service]
LimitNOFILE=16384
```

Có thể mở override bằng:

```bash
sudo systemctl edit nginx
```

Sau khi lưu override, áp dụng theo quy trình của máy:

```bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
```

Tên service có thể khác giữa các distribution. Restart có thể làm gián đoạn connection nếu không có quy trình graceful/redundant; hãy áp dụng trong môi trường phù hợp và kiểm tra đúng unit.

Giá trị trong systemd phải đủ lớn để Nginx áp dụng `worker_rlimit_nofile`, đồng thời phù hợp giới hạn kernel và chính sách vận hành.

### 6.3. Kiểm tra giới hạn thực tế

Xem giới hạn của shell hiện tại:

```bash
ulimit -n
```

Lệnh này không nhất thiết phản ánh giới hạn của service Nginx đã chạy. Kiểm tra worker process:

```bash
cat /proc/<WORKER_PID>/limits
ls /proc/<WORKER_PID>/fd | wc -l
```

- `Max open files` cho biết giới hạn process.
- Số entry trong `/proc/<PID>/fd` là số descriptor đang mở tại thời điểm kiểm tra.

Để xem cấu hình systemd:

```bash
systemctl show nginx -p LimitNOFILE
```

Thay `<WORKER_PID>` bằng PID worker thực tế và tên service bằng unit đang dùng.

### 6.4. Chọn worker_connections và RLIMIT_NOFILE

Ví dụ cấu hình:

```nginx
worker_processes auto;
worker_rlimit_nofile 16384;

events {
    worker_connections 8192;
}
```

Trong mô hình này, worker có tối đa 8192 connection slots nhưng được phép mở tới 16384 file descriptor để còn chỗ cho file, log và các descriptor khác. Con số cụ thể cần dựa trên tải và giới hạn hệ thống; tăng quá cao không tự tạo thêm RAM, CPU, backend capacity hoặc ephemeral ports.

## 7. Giới hạn kết nối tới upstream

### 7.1. max_conns giới hạn active connections tới peer

Có thể đặt giới hạn kết nối đồng thời tới từng server trong upstream group:

```nginx
upstream app_backend {
    zone app_backend 64k;

    server 10.0.0.11:9000 max_conns=200;
    server 10.0.0.12:9000 max_conns=200;

    keepalive 32;
}
```

`max_conns=200` giới hạn số active connections tới peer tương ứng. `zone` lưu trạng thái upstream trong shared memory để giới hạn được chia sẻ giữa các worker.

Nếu upstream group không có shared memory zone, giới hạn `max_conns` hoạt động theo từng worker process. Với nhiều worker, tổng active connections toàn Nginx có thể lớn hơn con số đặt trên mỗi peer.

### 7.2. Active và idle là hai loại khác nhau

`max_conns` giới hạn active connections, trong khi `keepalive` lưu idle connections. Khi có idle keepalive connections, nhiều worker và shared memory cùng được bật, tổng số active cộng idle connections tới peer có thể vượt `max_conns`.

Không dùng `max_conns` như giới hạn cứng của mọi socket upstream. Đọc đúng semantics của directive và đo cả active lẫn idle connections.

### 7.3. Khi upstream đạt giới hạn

Nếu backend đã chạm giới hạn active connections, Nginx cần chọn peer khác nếu có thể; nếu không còn peer phù hợp, request có thể thất bại hoặc chờ theo thiết kế của hệ thống. Một `max_conns` quá thấp làm giảm throughput; quá cao có thể khiến backend quá tải.

Chọn giới hạn theo năng lực backend:

- Số worker/thread/process backend.
- Pool kết nối database và dependency phía sau.
- Bộ nhớ tiêu thụ cho mỗi request.
- Thời gian xử lý trung bình và tail latency.
- Mức tải mà backend chịu được khi chạy độc lập.

### 7.4. Không đồng nhất max_conns với limit_conn

`max_conns` giới hạn kết nối Nginx mở tới một upstream peer. `limit_conn` giới hạn số client connections theo một key, thường là địa chỉ IP:

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;

    server {
        location /download/ {
            limit_conn per_ip 10;
        }
    }
}
```

Module `limit_conn` chỉ tính connection khi request đang được xử lý và toàn bộ request header đã được đọc; không phải bộ đếm mọi socket TCP đã accept hoặc mọi client keepalive idle. Vì vậy, không dùng `limit_conn` thay cho `worker_connections` hoặc giới hạn upstream.

## 8. Backlog, ephemeral ports và connection churn

### 8.1. listen backlog là hàng đợi kết nối chờ accept

Có thể chỉ định backlog trên listener:

```nginx
server {
    listen 443 ssl backlog=2048;
}
```

`backlog` truyền giới hạn hàng đợi kết nối đang chờ được accept cho socket listen. Trên nhiều hệ thống, giá trị mặc định của Nginx là 511; giá trị thực tế còn bị giới hạn bởi hệ điều hành, ví dụ `net.core.somaxconn` trên Linux.

Backlog lớn giúp hấp thụ burst ngắn trong lúc worker chưa accept kịp. Nó không tăng số connection đã được worker quản lý, không tăng `worker_connections` và không làm backend xử lý nhanh hơn. Nếu worker hoặc backend đã bão hòa, tăng backlog chỉ có thể trì hoãn thời điểm request bị từ chối.

### 8.2. Ephemeral ports ở phía Nginx

Khi Nginx mở outbound TCP connection tới upstream, hệ điều hành chọn local source port (thường là ephemeral port). Với connection churn cao tới cùng một địa chỉ/port backend, số tuple TCP khả dụng, NAT mapping hoặc conntrack table có thể trở thành giới hạn.

Tái sử dụng upstream keepalive giảm số lần mở/đóng socket và giảm churn. Tuy nhiên, pool quá lớn có thể giữ nhiều idle socket ở backend. Cần cân bằng giữa reuse và số kết nối mà upstream có thể phục vụ.

Kiểm tra Linux:

```bash
cat /proc/sys/net/ipv4/ip_local_port_range
ss -s
ss -tan state time-wait
```

Nếu Nginx chạy sau NAT hoặc có firewall stateful, kiểm tra thêm conntrack table và giới hạn của thiết bị mạng. Không thay đổi ephemeral port range hoặc TCP sysctl chỉ dựa trên một dấu hiệu; cần xác định đúng giới hạn đang chạm.

### 8.3. TIME_WAIT và chi phí đóng kết nối

Khi connection bị đóng, TCP có thể giữ trạng thái TIME_WAIT một thời gian để bảo đảm các segment cũ không gây nhầm lẫn cho connection mới. Nếu proxy mở/đóng upstream connection cho từng request, số connection churn và TIME_WAIT có thể tăng.

Upstream keepalive giảm số lần kết nối mới và đóng connection. Nhưng keepalive không thay thế timeout hợp lý, kiểm tra backend health hoặc xử lý connection stale đã bị peer đóng.

### 8.4. Backlog, worker limit và upstream limit giải quyết vấn đề khác nhau

| Giới hạn | Phạm vi | Giải quyết |
| --- | --- | --- |
| `listen backlog` | Queue ở listening socket | Burst kết nối chờ accept |
| `worker_connections` | Mỗi worker Nginx | Số connection Nginx quản lý đồng thời |
| `worker_rlimit_nofile`/`LimitNOFILE` | File descriptor của process/service | Số socket/file process được phép mở |
| Upstream `max_conns` | Từng upstream peer | Số active connection tới backend |
| `limit_conn` | Client theo key | Hạn chế connection của một nhóm client |
| Ephemeral port/conntrack | Kernel/NAT | Khả năng tạo và theo dõi outbound TCP tuples |

Tăng một giới hạn không tự tăng các giới hạn còn lại.

## 9. TLS và chi phí giữ kết nối

### 9.1. TLS handshake tiêu thụ CPU

Một HTTPS client connection mới cần TLS handshake. Handshake tiêu thụ CPU và có thể phát sinh trao đổi chứng thư, kiểm tra certificate và tạo khóa phiên. Khi client tái sử dụng connection keepalive, nhiều request có thể dùng chung một TLS connection và tránh handshake mới.

TLS session resumption giúp giảm chi phí khi client phải tạo connection mới nhưng có session hợp lệ. Nó không tương đương với giữ nguyên một TCP connection mở.

### 9.2. Keepalive dài không phải lúc nào cũng tốt

Giữ nhiều TLS connections idle có thể giảm handshake nhưng cũng giữ state và memory. Nếu có nhiều client kết nối ngắn hoặc rất ít request, `keepalive_timeout` dài có thể tiêu thụ nhiều connection slots.

Đo:

- Số client connections active và waiting.
- TLS handshake rate và session reuse nếu có telemetry phù hợp.
- CPU worker khi tải HTTPS.
- Số connection đóng/mở mỗi giây.
- Tỷ lệ request trên mỗi connection.

Chọn timeout theo hành vi thực tế và giới hạn tài nguyên.

### 9.3. HTTP/2 giảm số client socket, không xóa chi phí request

HTTP/2 multiplex nhiều stream trên một client TCP connection, giảm số socket client cần cho cùng lượng request đồng thời. Tuy vậy, mỗi stream vẫn có trạng thái, buffer, xử lý header/body và có thể mở hoặc sử dụng upstream connection.

Nếu upstream là HTTP/1.1, Nginx vẫn phải xử lý giới hạn concurrency ở phía backend. Vì thế số client connection thấp không chứng minh upstream đang ít tải.

## 10. Mô hình dung lượng và Little's Law

### 10.1. Ước lượng số request đang hoạt động

Little's Law:

```text
L = λ × W
```

Trong đó:

- `L`: số request trung bình đang ở trong hệ thống.
- `λ`: throughput trung bình (request/giây).
- `W`: thời gian trung bình một request ở trong hệ thống (giây).

Ví dụ Nginx chuyển 1200 request/giây, thời gian request trung bình từ lúc nhận tới lúc hoàn tất là 0,25 giây:

```text
L = 1200 × 0,25 = 300 request đang hoạt động trung bình
```

Đây là số request trung bình đang xử lý, không phải tổng client connections. Nếu 4000 client giữ keepalive idle, Nginx vẫn có thể có khoảng 4000 client sockets dù chỉ 300 request đang hoạt động.

### 10.2. Ước lượng upstream active connections

Nếu 1200 request/giây có thời gian chờ upstream trung bình 0,12 giây:

```text
upstream active connections
≈ 1200 × 0,12
= 144
```

Đây là ước lượng cho HTTP/1.1 proxy thông thường khi mỗi request đang chờ backend dùng một upstream connection. Nó không bao gồm idle upstream keepalive pool và có thể thay đổi với multiplexing hoặc giao thức khác.

### 10.3. Công thức connection slots theo worker

Một mô hình đơn giản:

```text
connections per worker
≈ client active
 + client idle keepalive
 + upstream active
 + upstream idle keepalive
 + listener/other connections
```

Giới hạn toàn Nginx:

```text
total slots ≈ worker_processes × worker_connections
```

Phải kiểm tra từng worker vì phân phối connection không nhất thiết hoàn toàn đều. Một worker có thể chạm giới hạn trước khi tổng toàn cụm đạt ngưỡng lý thuyết.

### 10.4. Ví dụ sizing có headroom

Giả sử 4 worker, mỗi worker 4096 connection slots:

```text
tổng slot lý thuyết = 4 × 4096 = 16.384
```

Tải dự kiến có:

- 2500 client keepalive idle.
- 1000 request proxy đang hoạt động: 1000 client sockets và 1000 upstream sockets.
- 128 upstream idle keepalive connections.
- Khoảng 200 listener/connection nội bộ và các tài nguyên connection khác.

Ước lượng:

```text
2500 + 1000 + 1000 + 128 + 200 = 4.828 slots
```

Con số còn xa giới hạn lý thuyết, nhưng cần cộng headroom cho burst, WebSocket, tải file dài, kết nối không đều giữa worker và các location khác. Sau đó kiểm tra giới hạn file descriptor. Không dùng phép tính trung bình để bỏ qua một worker đang quá tải.

### 10.5. Tính cả backend capacity

Giả sử hai backend mỗi node chỉ chịu được 250 active requests ổn định. Nếu Nginx mở 1000 upstream connections cùng lúc, tăng `worker_connections` không làm backend xử lý được 1000 request.

Năng lực tổng bị giới hạn bởi thành phần yếu nhất:

- Connection slots của Nginx.
- File descriptor và kernel socket resources.
- CPU/memory Nginx.
- Upstream active connection limits.
- Thread/worker và dependency pools của backend.
- Network/NAT/conntrack.
- Thời gian giữ connection và request.

## 11. Cấu hình tham khảo cho reverse proxy

Ví dụ dưới đây thể hiện worker capacity, client keepalive, upstream keepalive và giới hạn active connections:

```nginx
worker_processes auto;
worker_rlimit_nofile 16384;

events {
    worker_connections 8192;
}

http {
    keepalive_timeout 30s;
    keepalive_requests 1000;
    keepalive_time 1h;

    upstream app_backend {
        zone app_backend 64k;

        server 10.0.0.11:9000 max_conns=300;
        server 10.0.0.12:9000 max_conns=300;

        keepalive 64;
        keepalive_timeout 30s;
        keepalive_requests 1000;
        keepalive_time 30m;
    }

    log_format connection_capacity
        '$time_iso8601 "$request" status=$status '
        'connection=$connection '
        'connection_requests=$connection_requests '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect_time="$upstream_connect_time" '
        'response_time="$upstream_response_time"';

    server {
        listen 443 ssl;
        http2 on;
        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        access_log /var/log/nginx/connection-capacity.log connection_capacity;

        location / {
            proxy_pass http://app_backend;

            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;
        }
    }
}
```

Trước khi áp dụng:

- Bảo đảm systemd `LimitNOFILE` không thấp hơn giới hạn cần cho worker.
- Kiểm tra Nginx version hỗ trợ `http2 on`, `keepalive_time` và các directive được dùng.
- `keepalive 64` là tối đa 64 idle upstream connections mỗi worker cho group, không phải tổng connection cap.
- `max_conns=300` là giới hạn active cho mỗi peer; shared `zone` giúp chia sẻ trạng thái giữa workers.
- Chọn `max_conns` theo backend capacity, không theo số socket Nginx có thể mở.
- Kiểm tra `nginx -t` trước khi reload và theo dõi active/idle connections sau triển khai.

## 12. Quan sát connection và phát hiện điểm nghẽn

### 12.1. stub_status đo client connections

Nếu Nginx build có `ngx_http_stub_status_module`, có thể bật endpoint nội bộ:

```nginx
server {
    listen 127.0.0.1:8081;

    location = /basic_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
```

Ví dụ output:

```text
Active connections: 291
server accepts handled requests
 16630948 16630948 31070465
Reading: 6 Writing: 179 Waiting: 106
```

- `Active connections`: client connections hiện tại, bao gồm cả `Waiting`.
- `Reading`: connection đang đọc request header.
- `Writing`: connection đang gửi response tới client.
- `Waiting`: client connection idle chờ request tiếp theo.

`stub_status` cung cấp số liệu phía client; nó không trực tiếp cho biết tổng upstream active/idle connection. Module này không được build mặc định trong mọi bản Nginx; cần kiểm tra build options.

### 12.2. Log connection id và số request trên connection

Nginx có biến:

- `$connection`: số thứ tự connection.
- `$connection_requests`: số request được xử lý qua connection hiện tại.

Ví dụ:

```nginx
log_format connection_debug
    '$remote_addr "$request" '
    'conn=$connection conn_reqs=$connection_requests '
    'status=$status '
    'upstream="$upstream_addr" '
    'connect="$upstream_connect_time" '
    'response="$upstream_response_time"';
```

Nếu nhiều request có cùng `conn` nhưng `conn_reqs` tăng, client đang tái sử dụng cùng connection. Để quan sát upstream reuse, cần xem log phía backend hoặc telemetry upstream; access log Nginx không tự cho biết upstream socket source port.

### 12.3. Kiểm tra socket ở Linux

Các lệnh thường dùng:

```bash
ss -s
ss -tan state established
ss -tan state time-wait
ss -lnt
```

Lọc theo port:

```bash
ss -tan '( sport = :443 or dport = :9000 )'
```

Dùng `ss -p` nếu cần xem process sở hữu socket và có đủ quyền. Kiểm tra số FD của worker qua `/proc/<PID>/fd`.

### 12.4. Dấu hiệu worker connection exhaustion

Error log có thể ghi:

```text
worker_connections are not enough
```

Khi thấy lỗi:

1. Xem `worker_connections` và số worker.
2. Kiểm tra client active/waiting bằng `stub_status`.
3. Kiểm tra upstream active/idle connections.
4. Đếm FD thực tế của worker và xem `Max open files`.
5. Tìm connection dài như WebSocket, streaming hoặc client keepalive quá lâu.
6. Xem request latency và backend response time.
7. Kiểm tra backlog, kernel socket state và upstream capacity.
8. Chỉ tăng giới hạn sau khi xác định tài nguyên hệ điều hành và backend đủ đáp ứng.

### 12.5. Phân biệt các loại bão hòa

| Dấu hiệu | Có thể đang bão hòa |
| --- | --- |
| `worker_connections are not enough` | Connection slots của worker |
| `Too many open files` | File descriptor limit |
| Listen queue tăng/dropped accepts | Worker không accept kịp hoặc backlog/kernel limit |
| Nhiều `TIME_WAIT`, connect upstream tăng | Connection churn/ephemeral ports/NAT |
| Upstream connect time cao hoặc connect timeout | Backend/network không nhận kết nối kịp |
| Upstream response time cao, client writing kéo dài | Backend chậm hoặc response lớn |
| Nhiều client `Waiting` | Client keepalive idle đang giữ connection slots |
| Backend active connections chạm `max_conns` | Upstream peer đã đạt giới hạn active |

## 13. Lab: quan sát client keepalive và upstream connection reuse

Lab sử dụng một Python HTTP/1.1 backend ghi lại địa chỉ/port client kết nối. Nginx proxy tới backend với upstream keepalive. Khi nhiều request tuần tự dùng cùng client connection, access log cho thấy client connection được tái sử dụng; log Python giúp quan sát upstream socket được reuse.

### 13.1. Tạo backend Python

Tạo thư mục lab:

```bash
mkdir -p /tmp/nginx-connection-lab
cd /tmp/nginx-connection-lab
```

Tạo file `backend.py`:

```python
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        generated = datetime.now(timezone.utc).isoformat()
        peer = f"{self.client_address[0]}:{self.client_address[1]}"
        body = (
            f"path={self.path}\n"
            f"backend_peer={peer}\n"
            f"generated_at={generated}\n"
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

        print(
            f"request path={self.path} "
            f"peer={peer} generated_at={generated}"
        )

    def log_message(self, fmt, *args):
        print(fmt % args)

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 19082), Handler)
    print("backend listening on 127.0.0.1:19082")
    server.serve_forever()
```

Chạy backend ở terminal riêng:

```bash
python3 backend.py
```

Backend dùng HTTP/1.1 và gửi `Content-Length` để connection có thể được giữ mở. Nó chỉ bind loopback và không có authentication; chỉ dùng trong lab cục bộ.

### 13.2. Cấu hình Nginx lab

Tạo `/tmp/nginx-connection-lab.conf`:

```nginx
worker_processes 1;
worker_rlimit_nofile 4096;
pid /tmp/nginx-connection-lab.pid;
error_log /tmp/nginx-connection-lab-error.log info;

events {
    worker_connections 1024;
}

http {
    upstream lab_backend {
        server 127.0.0.1:19082;

        keepalive 8;
        keepalive_timeout 30s;
        keepalive_requests 100;
    }

    log_format connection_lab
        '$time_iso8601 "$request" status=$status '
        'client_conn=$connection '
        'client_requests=$connection_requests '
        'upstream="$upstream_addr" '
        'connect_time="$upstream_connect_time" '
        'response_time="$upstream_response_time"';

    access_log /tmp/nginx-connection-lab-access.log connection_lab;

    server {
        listen 127.0.0.1:18086 backlog=256;
        server_name localhost;

        keepalive_timeout 30s;
        keepalive_requests 100;

        location / {
            proxy_pass http://lab_backend;

            proxy_http_version 1.1;
            proxy_set_header Connection "";
        }

        location = /basic_status {
            stub_status;
            allow 127.0.0.1;
            deny all;
        }
    }
}
```

Đây là cấu hình cấp `main` độc lập. Nếu Nginx build không có `stub_status`, bỏ location `/basic_status`. Nếu chạy instance riêng dưới user không phải root, bảo đảm PID/log path có quyền phù hợp. Không dán nguyên khối `events`/`http` vào cấu hình production đang chạy.

Kiểm tra và khởi động:

```bash
sudo nginx -t -c /tmp/nginx-connection-lab.conf
sudo nginx -c /tmp/nginx-connection-lab.conf
```

### 13.3. Quan sát nhiều request qua cùng client connection

Dùng một tiến trình curl và nhiều URL cùng host:

```bash
curl --http1.1 -i \
  http://127.0.0.1:18086/one \
  http://127.0.0.1:18086/two \
  http://127.0.0.1:18086/three
```

Trong access log:

```bash
tail -n 20 /tmp/nginx-connection-lab-access.log
```

Quan sát `client_conn` giữ nguyên trong khi `client_requests` tăng. Điều này cho thấy curl tái sử dụng cùng client HTTP connection cho nhiều request.

### 13.4. Quan sát upstream socket được reuse

Xem terminal Python. Backend ghi `backend_peer` theo dạng IP:port. Nếu Nginx tái sử dụng cùng upstream TCP connection, nhiều request tuần tự có thể xuất hiện với cùng source port phía Nginx.

Đọc lại body response:

```bash
curl --http1.1 -sS \
  http://127.0.0.1:18086/a \
  http://127.0.0.1:18086/b \
  http://127.0.0.1:18086/c
```

So sánh `backend_peer` và log Python. Nếu port khác nhau, kiểm tra Nginx version, `proxy_http_version`, header `Connection`, upstream keepalive và việc backend có đóng connection hay không.

### 13.5. Thử tắt upstream keepalive để so sánh

Trong bản lab, đổi upstream thành:

```nginx
upstream lab_backend {
    server 127.0.0.1:19082;
    keepalive 0;
}
```

Giữ `proxy_http_version 1.1` và `proxy_set_header Connection "";`, chạy `nginx -t` rồi reload instance lab. Gửi lại chuỗi request. Nginx không giữ idle upstream connections trong pool khi `keepalive 0`; log Python thường sẽ cho thấy các source port mới do connection được tạo lại.

Khôi phục `keepalive 8` sau khi quan sát.

### 13.6. Quan sát client connection và worker status

Gọi status endpoint:

```bash
curl -i http://127.0.0.1:18086/basic_status
```

Gửi nhiều request liên tiếp rồi xem access log. `stub_status` phản ánh client connections; log backend phản ánh kết nối tới upstream. Hai góc nhìn này giúp tránh suy luận upstream load chỉ từ số client connections.

### 13.7. Kiểm tra socket và dừng lab

```bash
ss -tan '( sport = :18086 or dport = :19082 )'
tail -n 30 /tmp/nginx-connection-lab-error.log
```

Dừng Nginx instance lab:

```bash
sudo nginx -s quit -c /tmp/nginx-connection-lab.conf
```

Dừng Python server bằng Ctrl+C. Chỉ dọn `/tmp/nginx-connection-lab` sau khi chắc chắn đó là dữ liệu lab và không còn process sử dụng.

## 14. Bài tập thực hành

### Bài tập A — Một request proxy tiêu thụ bao nhiêu connection slot?

Nginx nhận một request HTTP/1.1 và chuyển tiếp tới backend bằng một upstream connection mới.

**Câu hỏi:** trong lúc request đang được xử lý, cần tối thiểu bao nhiêu socket connection cho hai chặng?

**Đáp án:** Thông thường là hai: một client → Nginx và một Nginx → upstream. Chưa tính listener và các connection khác.

### Bài tập B — Tính tổng slot

Có 4 worker, mỗi worker `worker_connections 2048`.

**Câu hỏi:** tổng lý thuyết là bao nhiêu connection slots?

**Đáp án:** `4 × 2048 = 8192`. Đây là tổng lý thuyết; file descriptor, phân bố worker và các connection upstream/client vẫn có thể làm giới hạn thực tế thấp hơn.

### Bài tập C — Keepalive 32 có phải giới hạn 32 upstream connections?

Một upstream group có `keepalive 32` và nhận 500 request đồng thời.

**Câu hỏi:** Nginx có bị giới hạn tổng cộng 32 upstream connections không?

**Đáp án:** Không. 32 là số idle keepalive connections tối đa được giữ trong cache của mỗi worker cho group đó. Active connections vẫn có thể tăng theo concurrency; dùng `max_conns` nếu cần giới hạn active tới peer.

### Bài tập D — worker_connections và file descriptor

`worker_connections` là 8192 nhưng worker `Max open files` chỉ 2048.

**Câu hỏi:** Nginx có thể dùng đủ 8192 connection không?

**Đáp án:** Không. Số connection thực tế không thể vượt giới hạn open files. Cần kiểm tra `worker_rlimit_nofile`, systemd `LimitNOFILE` và giới hạn kernel.

### Bài tập E — Client keepalive idle

`stub_status` hiển thị Active connections 5000, Waiting 4200, Reading 50, Writing 750.

**Câu hỏi:** 4200 Waiting có phải 4200 request đang chạy không?

**Đáp án:** Không. `Waiting` là client connections idle đang chờ request tiếp theo. Chúng vẫn tiêu thụ connection slots dù không có request đang được xử lý.

### Bài tập F — HTTP/2 và upstream HTTP/1.1

Một client có một HTTP/2 connection với 50 stream đồng thời. Nginx proxy tới backend HTTP/1.1.

**Câu hỏi:** Có thể kết luận Nginx chỉ cần một upstream connection không?

**Đáp án:** Không. Một client TCP connection có thể mang 50 stream, nhưng các request đồng thời phía upstream HTTP/1.1 có thể cần nhiều upstream connections. Số lượng thực tế phụ thuộc timing, reuse và cấu hình.

### Bài tập G — backlog tăng nhưng request vẫn timeout

Listen backlog đã tăng từ 511 lên 4096, nhưng backend vẫn quá tải và client timeout.

**Câu hỏi:** vì sao backlog không giải quyết được?

**Đáp án:** Backlog chỉ tăng hàng đợi kết nối chờ accept. Nó không tăng worker connection slots, file descriptor, backend worker capacity hay tốc độ xử lý request.

## 15. Checklist sizing và vận hành connection

- [ ] Đã phân biệt TCP connection, HTTP request, HTTP/2 stream và upstream connection.
- [ ] Đã tính cả client sockets lẫn upstream sockets trong reverse proxy.
- [ ] Client `keepalive_timeout` phù hợp với traffic và số idle clients.
- [ ] `keepalive_requests` và `keepalive_time` không giữ connection quá lâu không cần thiết.
- [ ] Upstream `keepalive` được hiểu là idle connection cache mỗi worker.
- [ ] `proxy_http_version` và `Connection` header cho phép upstream reuse đúng cách.
- [ ] Upstream `keepalive_timeout`, `keepalive_requests` được đặt theo hành vi backend.
- [ ] `worker_processes` và `worker_connections` được sizing theo số connection đồng thời.
- [ ] `worker_rlimit_nofile` và systemd `LimitNOFILE` đủ cao, có headroom.
- [ ] Đã tính file descriptor cho listener, log, file tĩnh, cache và socket.
- [ ] Upstream `max_conns` dựa trên capacity backend và dùng shared zone khi cần chia sẻ giữa worker.
- [ ] Không nhầm `max_conns`, `keepalive`, `limit_conn` và `worker_connections`.
- [ ] Backlog phù hợp với burst và giới hạn kernel; không dùng backlog để che bão hòa.
- [ ] Đã kiểm tra ephemeral port, TIME_WAIT và conntrack khi connection churn cao.
- [ ] TLS handshake rate và connection reuse được theo dõi khi HTTPS có tải lớn.
- [ ] HTTP/2 stream concurrency được tính riêng với số client sockets.
- [ ] WebSocket/stream dài được tính như connection giữ lâu ở cả hai phía.
- [ ] Có `stub_status` hoặc telemetry tương đương cho client connections.
- [ ] Access log có `$connection`, `$connection_requests` và upstream timing.
- [ ] Đã kiểm tra FD thực tế, socket state và error log trong tải thử.
- [ ] Đã thử burst, keepalive idle, backend chậm, upstream limit và restart/reload.
- [ ] Có headroom cho burst và không vận hành sát giới hạn lý thuyết.

## 16. Tài liệu tham khảo

- [NGINX Core Module](https://nginx.org/en/docs/ngx_core_module.html) — `worker_processes`, `worker_connections` và `worker_rlimit_nofile`.
- [NGINX HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — client `keepalive_timeout`, `keepalive_requests`, `keepalive_time` và `listen backlog`.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html) — upstream `keepalive`, `keepalive_timeout`, `keepalive_requests`, `keepalive_time`, `max_conns` và shared zone.
- [NGINX Stub Status Module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html) — Active, Reading, Writing, Waiting và số liệu client connections.
- [NGINX Limit Conn Module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html) — giới hạn connection theo key và điều kiện connection được tính.

---

### Ghi nhớ

Reverse proxy quản lý connection ở cả hai phía. Một request HTTP/1.1 đang proxy thường cần một client socket và một upstream socket; sau response, cả hai có thể được giữ idle để tái sử dụng. HTTP/2 multiplex nhiều stream trên một client socket, nhưng không xóa chi phí xử lý request hoặc kết nối tới backend.

`worker_connections` là giới hạn connection trên mỗi worker và bao gồm cả client lẫn upstream. Số connection thực tế còn bị giới hạn bởi file descriptor, kernel, upstream capacity và cách connection được giữ. `keepalive` của upstream chỉ giới hạn số idle connections trong pool mỗi worker; `max_conns` mới giới hạn active connections tới peer. Hãy kết hợp Little's Law, số client idle, upstream active/idle, TLS, backlog, ephemeral ports và metrics thực tế để sizing có headroom thay vì chỉ nhìn RPS.
