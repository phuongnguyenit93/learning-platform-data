# Giới hạn kết nối đồng thời và ảnh hưởng của giới hạn hệ điều hành

## 1. Vì sao Nginx không nhận thêm kết nối dù backend vẫn còn khỏe?

Một reverse proxy đang phục vụ API và website. Khi lượng client đồng thời tăng mạnh, người dùng bắt đầu gặp timeout hoặc lỗi kết nối. Log Nginx có thể xuất hiện thông báo:

```text
worker_connections are not enough
accept4() failed (24: Too many open files)
connect() failed (99: Cannot assign requested address)
```

Các lỗi này có thể xuất hiện dù backend vẫn chạy tốt. Nginx và hệ điều hành phải có đủ tài nguyên để **nhận, giữ và chuyển tiếp các kết nối**. Cấu hình upstream khỏe không giúp ích nếu worker đã hết connection slot hoặc không còn file descriptor để mở socket.

Trong Nginx, một kết nối đồng thời chịu ảnh hưởng của nhiều lớp giới hạn:

- **Nginx worker:** `worker_connections` giới hạn số connection mà mỗi worker có thể mở.
- **File descriptor của tiến trình:** mỗi socket thường chiếm một file descriptor; `RLIMIT_NOFILE` giới hạn số descriptor của một process.
- **Hệ điều hành:** giới hạn file handle toàn hệ thống, socket listen backlog, hàng đợi TCP và tài nguyên mạng.
- **Mạng và firewall:** ephemeral source ports, connection tracking, NAT và các giới hạn của hạ tầng.
- **Kiến trúc ứng dụng:** một client connection có thể tạo thêm upstream connection; HTTP/2 có nhiều stream trên một socket; WebSocket/SSE giữ kết nối lâu.

Bài thuộc chương **Kết nối và timeout** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

**Mục tiêu học tập:** tính được giới hạn kết nối gần đúng, hiểu mối quan hệ giữa worker và file descriptor, nhận biết các giới hạn Linux thường gặp, cấu hình Nginx/systemd đúng thứ tự, quan sát số kết nối thực tế và chẩn đoán lỗi mà không tùy tiện tăng mọi thông số kernel.

## 2. Nginx xử lý kết nối bằng worker và event loop

Nginx sử dụng mô hình **event-driven, non-blocking I/O**. Thay vì tạo một thread riêng cho từng client, mỗi worker xử lý nhiều kết nối bằng cơ chế sự kiện của hệ điều hành (chẳng hạn epoll trên Linux).

```mermaid
flowchart TD
    M["Nginx master process"]
    W1["Worker 1<br/>event loop"]
    W2["Worker 2<br/>event loop"]
    W3["Worker N<br/>event loop"]
    C1["Client sockets"]
    U1["Upstream sockets"]
    F["Files / logs / listeners"]
    M --> W1
    M --> W2
    M --> W3
    C1 --> W1
    C1 --> W2
    W1 <--> U1
    W2 <--> U1
    W1 --> F
    W2 --> F
```

- **Master process** đọc cấu hình, mở listener, quản lý worker và điều phối reload.
- **Worker process** nhận kết nối và xử lý request/response.
- **Event loop** theo dõi trạng thái socket, đọc/ghi khi socket sẵn sàng.
- **Upstream connection** là kết nối Nginx mở tới backend để proxy request.
- **File descriptor (FD)** là số hiệu process dùng để tham chiếu socket, file, pipe và các tài nguyên I/O khác.

Mô hình event-driven giúp Nginx xử lý nhiều kết nối đồng thời với số worker nhỏ. Tuy nhiên, **mỗi socket vẫn tiêu thụ tài nguyên hệ điều hành và connection slot của worker**. Event-driven không có nghĩa số kết nối là vô hạn.

### Kết nối không đồng nghĩa với request

Một kết nối TCP có thể tồn tại qua nhiều request:

- HTTP/1.1 keepalive cho phép client tái sử dụng một kết nối để gửi nhiều request tuần tự.
- HTTP/2 multiplex nhiều stream/request trên cùng một kết nối TCP.
- WebSocket thường giữ một kết nối lâu sau HTTP Upgrade.
- SSE và long polling có thể giữ response mở trong thời gian dài.
- Một request được reverse proxy thường cần kết nối client và kết nối upstream riêng, trừ khi kết nối upstream có thể được tái sử dụng theo cơ chế phù hợp.

Vì vậy, không thể lấy số request/giây rồi xem đó là số TCP connections. Cũng không thể coi một HTTP/2 connection chỉ chứa một request đang hoạt động.

## 3. `worker_processes` và `worker_connections`

Cấu hình nền tảng:

```nginx
worker_processes auto;

events {
    worker_connections 4096;
}
```

`worker_processes` quyết định số worker. Giá trị `auto` yêu cầu Nginx tự chọn theo CPU khả dụng theo môi trường/build. Không phải mọi workload đều tối ưu chỉ bằng cách tăng worker; cần xem CPU, affinity, container CPU quota và tải thực.

`worker_connections` là **số kết nối đồng thời tối đa mà một worker có thể mở**, bao gồm cả:

- Kết nối client đang được xử lý.
- Kết nối client keepalive đang chờ request tiếp.
- Kết nối tới upstream/backend.
- Các kết nối khác mà worker quản lý theo mô hình module.

Directive nằm trong `events`. Giá trị này **không phải số request/giây, số người dùng đăng nhập hay số worker**.

### Ước lượng tổng connection slot

Giả sử:

```text
worker_processes = 4
worker_connections = 4096

Tổng connection slot lý thuyết:
4 × 4096 = 16.384
```

Đây là tổng số slot lý thuyết trên toàn bộ worker, không phải lời hứa hệ thống phục vụ được 16.384 client proxy đồng thời. Các giới hạn FD, listener, upstream sockets, HTTP keepalive, tài nguyên bộ nhớ và phân phối tải giữa worker có thể làm con số thực tế thấp hơn.

### Vì sao reverse proxy thường cần khoảng hai connection slot cho một lượt proxy đang hoạt động?

Một request HTTP/1.1 được proxy thông thường có:

```text
Client  ---- connection A ----> Nginx
Nginx   ---- connection B ----> Backend
```

Nếu cả hai socket cùng đang mở và worker quản lý chúng, chúng chiếm hai connection slot. Một ước lượng thô thường dùng:

```text
Proxy sessions đang hoạt động lý thuyết
≈ (worker_processes × worker_connections) / 2
```

Ví dụ 4 worker × 4096 slot cho ra khoảng 8192 cặp client/upstream trong mô hình đơn giản. Đây **không phải giới hạn chính xác** vì:

- Request tĩnh có thể không cần upstream connection.
- Client keepalive có thể giữ socket sau khi request đã hoàn tất.
- Upstream keepalive pool giữ các socket idle để tái sử dụng.
- Buffering có thể làm thời gian giữ upstream connection khác thời gian client connection.
- HTTP/2 có thể multiplex nhiều request trên một client TCP connection.
- WebSocket/SSE có thời gian sống dài và giữ tài nguyên theo cách khác.
- Listener, socket quản trị và các descriptor khác cũng dùng tài nguyên.

Hãy coi công thức là **ước lượng ban đầu để capacity planning**, sau đó kiểm chứng bằng load test và metrics.

## 4. HTTP/1.1, HTTP/2, WebSocket và SSE làm thay đổi cách đếm

| Kiểu kết nối | Quan hệ giữa request và socket | Tác động lên Nginx |
| --- | --- | --- |
| HTTP/1.1 không keepalive | Client có thể mở socket mới cho mỗi lượt | Nhiều handshake TCP, FD và TIME_WAIT hơn |
| HTTP/1.1 keepalive | Một socket client phục vụ nhiều request tuần tự | Giảm churn nhưng socket idle vẫn chiếm connection slot |
| HTTP/2 | Nhiều stream đồng thời trên một TCP connection | Số stream không bằng số TCP connection |
| WebSocket | Một connection có thể sống lâu sau Upgrade | Chiếm slot trong suốt thời gian tunnel |
| SSE | Response HTTP có thể mở lâu | Kết nối client và upstream có thể được giữ lâu |
| Long polling | Request chờ response trong thời gian dài | Nhiều request chờ có thể chiếm nhiều kết nối |

### HTTP/2 multiplexing không làm biến mất giới hạn

Giả sử một browser mở một HTTP/2 connection đến Nginx và chạy 50 stream. Ở tầng TCP, phía client có thể chỉ có **một socket**. Nhưng Nginx có thể mở nhiều kết nối upstream tùy request, backend và cách proxy. Ngoài ra, các giới hạn stream, worker connection, upstream connection và memory vẫn có hiệu lực.

Directive `limit_conn` có một chi tiết quan trọng: theo tài liệu Nginx, với HTTP/2 và HTTP/3, **mỗi concurrent request được tính như một connection riêng cho mục đích của module limit_conn**. Điều này không biến 50 stream thành 50 TCP sockets; đó là ngữ nghĩa của giới hạn HTTP module.

### WebSocket và SSE

Một WebSocket tồn tại hàng giờ có thể chiếm một client socket và một upstream socket trong suốt thời gian kết nối được proxy. Nếu có 20.000 WebSocket hoạt động, số slot và FD có thể trở thành giới hạn trước CPU, tùy kiến trúc.

SSE cũng tương tự nếu Nginx chuyển stream trực tiếp và giữ upstream mở. Nếu response buffering được bật, thời gian upstream socket được giữ có thể khác thời gian client socket. Phải đo theo cấu hình thực tế.

**Đừng dùng riêng `worker_connections` để suy ra số người dùng đồng thời.** Cần biết giao thức, keepalive, tỷ lệ proxy, số upstream sockets và tuổi thọ connection.

## 5. Connection slot và file descriptor là hai giới hạn liên quan nhưng khác nhau

Mỗi socket mà worker mở thường cần một **file descriptor**. Nhưng `worker_connections` và `RLIMIT_NOFILE` không phải cùng một thông số.

| Giới hạn | Phạm vi | Điều khiển bởi |
| --- | --- | --- |
| `worker_connections` | Connection slots của từng worker | Nginx `events` |
| `RLIMIT_NOFILE` | Số file descriptor tối đa của một process | Giới hạn tài nguyên của OS/process |
| `fs.file-max` | File handles toàn hệ thống Linux | Kernel |
| Listen backlog | Hàng đợi kết nối chờ được accept | Nginx `listen backlog` và kernel |
| Conntrack table | Trạng thái flow do netfilter theo dõi | Kernel/firewall |

Một worker có `worker_connections 8192` nhưng chỉ được phép mở 1024 file descriptor thì không thể dùng đủ 8192 connection slots. Ngược lại, RLIMIT_NOFILE rất cao cũng không làm Nginx vượt qua `worker_connections`.

### FD không chỉ dành cho socket

File descriptor của worker còn có thể được dùng cho:

- Listening sockets.
- Access/error log files.
- File tĩnh đang mở.
- Cache/temp files.
- Unix domain sockets.
- Kết nối upstream và client.
- Các descriptor nội bộ của runtime/event mechanism.

Do đó, không đặt `worker_rlimit_nofile` bằng chính xác `worker_connections` rồi kỳ vọng mọi slot luôn khả dụng. Cần có headroom cho FD không phải connection slot và kiểm chứng trong thực tế.

## 6. `worker_rlimit_nofile`: giới hạn file descriptor của worker

Nginx cung cấp directive ở main context:

```nginx
worker_rlimit_nofile 16384;

worker_processes auto;

events {
    worker_connections 8192;
}
```

`worker_rlimit_nofile` đặt giới hạn `RLIMIT_NOFILE` cho worker process. Giá trị này phải nằm trong khả năng mà process được kế thừa từ hệ điều hành/service manager. Nó **không tự động tăng hard limit vượt giới hạn mà hệ thống cho phép**.

Ví dụ đặt 16.384 FD cho worker và 8192 connection slots có thể tạo khoảng trống cho descriptor khác, nhưng con số thích hợp phụ thuộc số socket, log, cache file, upstream và workload.

### Vì sao tăng worker_connections nhưng không tăng nofile lại vô ích?

Giả sử:

```text
worker_connections = 8192
worker RLIMIT_NOFILE = 1024
```

Nginx có thể bắt đầu chạm giới hạn file descriptor trước khi dùng hết connection slots. Log có thể xuất hiện `Too many open files` hoặc lỗi accept/connect. Tăng `worker_connections` thêm không giải quyết gốc rễ.

**Nguyên tắc:** connection slots phải tương thích với file descriptor limit và FD dự phòng; sau đó mới kiểm tra giới hạn kernel/network khác.

## 7. `RLIMIT_NOFILE`: soft limit và hard limit

Linux có hai mức giới hạn file descriptor:

- **Soft limit:** giới hạn đang được áp dụng cho process. Process có thể nâng soft limit trong phạm vi hard limit cho phép.
- **Hard limit:** mức trần mà process không thể tự vượt nếu không có quyền phù hợp.

Kiểm tra ở shell hiện tại:

```bash
ulimit -Sn
ulimit -Hn
ulimit -n
```

`ulimit` hiển thị limit của **shell và tiến trình con**. Nó không nhất thiết là limit của Nginx đã được systemd khởi động.

Kiểm tra một worker Nginx đang chạy:

```bash
cat /proc/<WORKER_PID>/limits
```

Tìm dòng `Max open files` để thấy soft/hard limit của chính worker đó. Thay `<WORKER_PID>` bằng PID worker thực tế.

### `worker_rlimit_nofile` không thay thế service manager

Nếu Nginx chạy như systemd service, giới hạn được cấp khi systemd khởi động service. Một terminal có `ulimit -n 65535` không chứng minh service Nginx được hưởng mức đó.

Phải kiểm tra cả:

1. Giới hạn của service manager.
2. `worker_rlimit_nofile` trong cấu hình Nginx.
3. Limit thực tế của worker sau khi restart/reload đúng cách.

## 8. systemd `LimitNOFILE`: cấu hình đúng cho Nginx service

Với Nginx do systemd quản lý, service unit có thể đặt file descriptor limit. Cách phổ biến là tạo override, không sửa trực tiếp file unit do package quản lý.

Mở override:

```bash
sudo systemctl edit nginx
```

Thêm:

```ini
[Service]
LimitNOFILE=65535
```

Lưu override, sau đó:

```bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
```

**Vì sao cần restart?** Limit tài nguyên được kế thừa khi process được tạo. Một reload Nginx thông thường không tạo lại toàn bộ service master với limit mới. Cần restart service theo quy trình vận hành và xác minh worker mới.

Kiểm tra cấu hình service:

```bash
systemctl show nginx -p LimitNOFILE
```

Sau khi restart, tìm PID worker và kiểm tra:

```bash
ps -eo pid,ppid,cmd | grep '[n]ginx: worker process'
cat /proc/<WORKER_PID>/limits
```

### Phân biệt với `/etc/security/limits.conf`

`/etc/security/limits.conf` thường được áp dụng qua PAM login session. Nó **không tự động áp dụng cho mọi systemd service**. Đặt `ulimit -n` trong terminal cũng không đổi limit của Nginx đang chạy.

**Lưu ý:** giá trị `LimitNOFILE` phải phù hợp policy host và khả năng của kernel. Không nâng mọi service lên mức cực lớn mà không xem xét tổng số FD, memory và số lượng process trên máy.

## 9. Giới hạn file handle toàn hệ thống: `fs.file-max`

Ngay cả khi từng worker còn FD, Linux vẫn có giới hạn file handles toàn hệ thống.

Kiểm tra:

```bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
sysctl fs.file-max
```

`/proc/sys/fs/file-nr` thường cung cấp số file handle đã cấp phát, số handle chưa dùng nhưng đã cấp phát và giới hạn tối đa (cách trình bày phụ thuộc kernel). `fs.file-max` là trần toàn hệ thống.

Phân biệt:

- `RLIMIT_NOFILE`: giới hạn per-process.
- `fs.file-max`: giới hạn file handles toàn kernel.
- `worker_connections`: giới hạn connection slots của một Nginx worker.

Nếu chỉ một worker chạm `EMFILE`, tăng `fs.file-max` toàn hệ thống có thể không giúp. Nếu host hết file handles, tăng riêng `worker_rlimit_nofile` cũng không giải quyết được.

**Không sửa `fs.file-max` theo cảm tính.** Trước hết đo mức dùng, tìm process giữ quá nhiều FD, xem memory và chính sách host.

## 10. Listen backlog, accept queue và SYN queue

Một kết nối TCP mới không nhất thiết được Nginx accept ngay. Kernel có các hàng đợi trong quá trình thiết lập kết nối:

```mermaid
flowchart LR
    C["Client SYN"]
    S["Kernel TCP stack"]
    Q1["SYN queue<br/>handshake chưa hoàn tất"]
    Q2["Accept queue<br/>handshake đã hoàn tất"]
    N["Nginx accept()"]
    C --> S
    S --> Q1
    Q1 --> Q2
    Q2 --> N
```

Hai giới hạn dễ nhầm:

- **SYN queue** lưu các kết nối đang trong quá trình handshake TCP. Trên Linux, `net.ipv4.tcp_max_syn_backlog` là một thông số liên quan.
- **Accept queue** chứa các kết nối đã hoàn tất handshake và đang chờ ứng dụng gọi `accept()`. Giá trị backlog trong `listen` và kernel `net.core.somaxconn` có ảnh hưởng.

Ví dụ Nginx:

```nginx
server {
    listen 443 ssl backlog=4096;
    server_name app.example.test;
}
```

`backlog=4096` yêu cầu kích thước hàng đợi accept cho listener theo khả năng của OS. Kernel có thể giới hạn giá trị hiệu lực; không thể giả định cấu hình Nginx lớn hơn `somaxconn` sẽ được giữ nguyên.

Kiểm tra:

```bash
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
ss -lnt
```

Nếu accept queue đầy, client có thể gặp chậm kết nối hoặc lỗi tùy kernel, retry và trạng thái TCP. Backlog lớn hơn có thể hấp thụ burst ngắn, nhưng **không làm tăng năng lực xử lý lâu dài** nếu Nginx worker không kịp accept hoặc upstream quá tải.

### Phân biệt backlog với worker_connections

- `backlog` là số kết nối chờ được accept tại listener.
- `worker_connections` là số connection slot worker có thể quản lý.
- `RLIMIT_NOFILE` là giới hạn file descriptor của process.

Tăng backlog không sửa `worker_connections are not enough`. Tăng worker_connections không nhất thiết sửa accept queue overflow. Phải đọc đúng dấu hiệu và metrics.

## 11. Ephemeral ports và kết nối đi từ Nginx tới upstream

Khi Nginx mở kết nối TCP tới backend, hệ điều hành thường chọn **source port tạm thời (ephemeral port)** nếu cấu hình không bind source port cố định.

```text
Nginx: 10.0.0.5:ephemeral-port
       |
       | TCP connection
       v
Backend: 10.0.1.20:8080
```

Một TCP connection được phân biệt bởi tuple địa chỉ/port nguồn và đích cùng protocol. Với nhiều kết nối đồng thời từ cùng một địa chỉ nguồn tới cùng một backend IP/port, số source port khả dụng và các trạng thái socket có thể trở thành giới hạn.

Kiểm tra khoảng port tạm:

```bash
sysctl net.ipv4.ip_local_port_range
```

Khi gặp lỗi:

```text
connect() failed (99: Cannot assign requested address) while connecting to upstream
```

hãy xem ephemeral port allocation, số lượng kết nối tới từng backend, source address, NAT và socket states. Đây **không phải** lúc nào cũng là lỗi backend từ chối kết nối.

### Keepalive upstream có thể giảm connection churn

```nginx
upstream app_pool {
    server 10.0.1.20:8080;
    server 10.0.1.21:8080;

    keepalive 64;
}

location /api/ {
    proxy_pass http://app_pool;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
}
```

Upstream keepalive giúp tái sử dụng một số kết nối idle, giảm việc mở/đóng TCP liên tục. Nhưng `keepalive 64` là số idle connection cache **theo worker**, không phải tổng giới hạn upstream active. Số socket thực tế còn phụ thuộc số worker và peer.

Keepalive không chữa được backend quá tải hoặc pool connection không phù hợp. Cần đo socket active/idle và capacity backend.

### TIME_WAIT không đồng nghĩa active Nginx connection

Sau khi TCP connection đóng, kernel có thể giữ trạng thái `TIME_WAIT` một khoảng thời gian để xử lý các segment đến muộn và bảo vệ tính đúng đắn của TCP. Socket đã đóng ở tiến trình không còn FD hoạt động của worker, nên **TIME_WAIT không được tính như một active connection slot của Nginx**. Tuy vậy, số lượng lớn TIME_WAIT có thể phản ánh connection churn và gây áp lực lên port/network state.

Không tùy tiện bật các sysctl như `tcp_tw_reuse` hoặc chỉnh timeout để “xóa TIME_WAIT”. Trước tiên giảm churn bằng keepalive hợp lý, connection pooling, thiết kế upstream và kiểm tra traffic pattern.

## 12. Conntrack và NAT: giới hạn của lớp mạng có trạng thái

Một máy Nginx có thể đi qua firewall/NAT dùng Linux netfilter connection tracking. Khi đó mỗi flow được theo dõi trong **conntrack table**. Nếu table đầy, việc tạo kết nối mới có thể thất bại dù Nginx còn connection slots và FD.

Kiểm tra nếu hệ thống có conntrack:

```bash
sysctl net.netfilter.nf_conntrack_max
conntrack -S
```

Các công cụ/đường dẫn conntrack phụ thuộc kernel và package được cài. Không phải mọi Nginx host đều dùng conntrack; không tăng `nf_conntrack_max` nếu không có bằng chứng table đang cạn.

Conntrack là **giới hạn của firewall/NAT path**, không phải directive Nginx. Nếu Nginx nằm sau cloud load balancer, NAT gateway hoặc container networking, giới hạn có thể nằm ở hạ tầng đó và cần quan sát tại đúng tầng.

## 13. Memory và tài nguyên cho mỗi connection

Một connection không chỉ là một FD. Nó có thể cần:

- Cấu trúc connection/request của Nginx.
- Buffer đọc/ghi và buffer proxy theo cấu hình.
- TLS state, session và handshake memory.
- Kernel socket buffers.
- Upstream state và metadata của module.
- Memory cho request body/temp file nếu buffering.
- Buffer/stream state cho WebSocket, SSE, HTTP/2/gRPC.

Không có một con số RAM cố định áp dụng cho mọi kết nối Nginx. Một kết nối idle keepalive có thể tiêu thụ ít hơn kết nối TLS đang xử lý request body lớn hoặc stream dài. Các directive `proxy_buffers`, `client_body_buffer_size`, TLS session cache, HTTP/2 stream và module cũng ảnh hưởng.

**Tăng `worker_connections` mà không tính RAM có thể làm máy nhận nhiều socket hơn nhưng hết memory hoặc swap.** Capacity planning cần đo RSS của worker, memory cgroup/container, kernel socket memory và response buffering dưới tải.

### Container memory/FD limits

Khi Nginx chạy trong container, cần kiểm tra:

- File descriptor limit mà runtime/container cấp cho process.
- Memory limit của container/cgroup.
- CPU quota và số CPU thực sự được cấp.
- Host kernel networking limits và NAT/conntrack path.
- Số worker thực tế trong container.

`worker_processes auto` có thể nhìn thấy số CPU khác với quota container tùy runtime/kernel/version. Đừng giả định auto luôn tạo đúng số worker tối ưu; xem process list và metrics thực tế.

## 14. Giới hạn Nginx và giới hạn theo client: `limit_conn`

`worker_connections` và OS limits là **giới hạn năng lực tổng thể**. Để hạn chế một client/key chiếm quá nhiều kết nối, HTTP module có `limit_conn_zone` và `limit_conn`.

```nginx
# Trong http context:
limit_conn_zone $binary_remote_addr zone=per_ip:10m;

server {
    listen 8080;

    location / {
        limit_conn per_ip 20;
        proxy_pass http://app_pool;
    }
}
```

- `limit_conn_zone` khai báo shared memory zone để lưu trạng thái theo key.
- `$binary_remote_addr` là key theo địa chỉ IP mà Nginx đang nhận diện.
- `limit_conn per_ip 20` giới hạn số connection theo key trong phạm vi location/server áp dụng theo semantics module.

**Một số điều cần lưu ý:**

- Với HTTP/2 và HTTP/3, mỗi concurrent request được tính như một connection riêng cho `limit_conn`, dù transport có thể multiplex trên một TCP/QUIC connection.
- Request được tính sau khi Nginx đã đọc request header; module này không phải firewall L4 ngăn mọi TCP handshake.
- Nếu nhiều người dùng sau NAT chung một IP, giới hạn theo IP có thể ảnh hưởng cả nhóm.
- Nếu Nginx ở sau LB, cần cấu hình Real IP/trusted proxy đúng trước khi dùng địa chỉ client làm key.
- `limit_conn` không thay `worker_connections`, `RLIMIT_NOFILE` hay conntrack.

### `limit_req` khác `limit_conn`

```nginx
# Trong http context:
limit_req_zone $binary_remote_addr zone=req_per_ip:10m rate=10r/s;

server {
    location /api/ {
        limit_req zone=req_per_ip burst=20 nodelay;
        proxy_pass http://app_pool;
    }
}
```

`limit_req` giới hạn **tốc độ request theo key**, thường dùng leaky bucket; `limit_conn` giới hạn **số request/connection đồng thời theo semantics HTTP module**. Một client có thể gửi ít request/giây nhưng giữ nhiều WebSocket dài hạn; khi đó rate limit không thay được connection limit. Ngược lại, một kết nối HTTP/2 có thể phát nhiều request trong thời gian ngắn; chỉ limit connection không tương đương rate limit.

Chọn key phù hợp và xem tác động NAT, trusted proxies, IPv6 và client identity. Không dùng `$http_x_forwarded_for` trực tiếp làm key nếu client có thể tự giả mạo header.

## 15. `max_conns` upstream không phải giới hạn client connection

Có thể giới hạn số kết nối active tới từng peer upstream:

```nginx
upstream app_pool {
    zone app_pool_zone 64k;
    least_conn;

    server 10.0.1.20:8080 max_conns=200;
    server 10.0.1.21:8080 max_conns=200;

    keepalive 32;
}
```

`max_conns` áp dụng lên **active upstream connections tới peer**, trong khi `worker_connections` áp dụng connection slots của worker và `limit_conn` áp dụng theo key ở HTTP layer.

| Directive | Đối tượng được giới hạn | Không thay thế |
| --- | --- | --- |
| `worker_connections` | Tổng connection slot của mỗi worker | OS FD limits |
| `worker_rlimit_nofile` | File descriptor limit của worker | Connection slot Nginx |
| `limit_conn` | Số concurrent connection/request theo key ở HTTP layer | TCP accept backlog |
| `limit_req` | Tốc độ request theo key | Kết nối dài hạn |
| `max_conns` | Active connection tới một upstream peer | Client socket capacity |
| `keepalive` | Số upstream idle sockets được cache theo worker | Active connection cap |

Khi upstream có `zone`, trạng thái và giới hạn active connections có thể được quản lý chung giữa worker của một instance; không có zone thì giới hạn có thể được áp dụng theo worker. Idle keepalive sockets cũng có thể làm tổng socket quan sát tại backend khác với `max_conns`.

**Đừng đặt `max_conns=100` rồi cho rằng Nginx chỉ có tối đa 100 client.** Một client connection có thể không cần upstream hoặc có thể tạo request tới peer khác; ngược lại nhiều client có thể dùng một nhóm backend giới hạn.

## 16. Ước lượng capacity và cấu hình phối hợp

Giả sử một Nginx instance chạy 4 worker, `worker_connections 8192`. Một lượt proxy HTTP/1.1 đang xử lý thường cần một client socket và một upstream socket:

```text
4 worker × 8192 connection slots = 32.768 slots (lý thuyết)

Ước lượng cặp client/upstream:
32.768 / 2 = 16.384 cặp
```

Không triển khai production ở đúng con số 16.384 mà không có headroom. Cần trừ tài nguyên dành cho listener, client/upstream keepalive, file, health check, WebSocket/SSE, HTTP/2 multiplexing, tải lệch giữa worker và bộ nhớ socket. Đây là **ước lượng**, không phải cam kết số client đồng thời.

Ví dụ cấu hình:

```nginx
# Main context:
worker_processes auto;
worker_rlimit_nofile 65535;

events {
    worker_connections 8192;
}

http {
    # Các upstream/server được include tại đây.
}
```

Giá trị này chỉ là điểm bắt đầu cho lab/capacity planning. `worker_rlimit_nofile` không tự đặt systemd hard limit và không bảo đảm host cấp đủ file handles.

### systemd override

Mở override:

```bash
sudo systemctl edit nginx
```

Thêm:

```ini
[Service]
LimitNOFILE=65535
```

Sau khi lưu:

```bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
systemctl show nginx -p LimitNOFILE
```

Limit tài nguyên được kế thừa khi process tạo ra, nên cần restart service theo quy trình vận hành để master/worker mới nhận limit. Kiểm tra lại worker PID và `/proc/<WORKER_PID>/limits`. `ulimit -n` trong terminal không tự thay đổi service đã được systemd khởi động.

### Container và CPU quota

Nếu container bị giới hạn CPU, `worker_processes auto` có thể nhìn thấy số CPU khác với host. Kiểm tra process và CPU thực được cấp:

```bash
ps -eo pid,ppid,cmd | grep '[n]ginx: worker process'
nproc
```

`nproc` có thể chịu ảnh hưởng CPU affinity/quota. Đừng tăng worker chỉ để chữa FD exhaustion; số process nhiều hơn có thể làm tăng FD/memory và tranh chấp tài nguyên.

## 17. Quan sát kết nối và file descriptor

### Xem worker và giới hạn thực tế

```bash
ps -eo pid,ppid,cmd | grep '[n]ginx'
cat /proc/<WORKER_PID>/limits
```

Tìm dòng `Max open files` để thấy soft/hard limit. Dùng PID worker thật; PID master không đại diện cho toàn bộ trạng thái từng worker.

### Xem TCP sockets

```bash
ss -s
ss -tan state established
ss -lnt
ss -tan state time-wait
```

`ss -s` tóm tắt socket; `ss -tan state established` liệt kê TCP established toàn host; `ss -lnt` hiển thị listener và backlog liên quan. Có thể lọc port:

```bash
ss -tan '( sport = :443 or dport = :443 )'
```

Các lệnh trên không tự tách socket thuộc Nginx với SSH/database/ứng dụng khác nếu không lọc process/port phù hợp. `TIME_WAIT` không còn là active worker FD, nhưng có thể phản ánh connection churn và áp lực port/network.

### Đếm FD của worker

Nếu có `lsof`:

```bash
sudo lsof -p <WORKER_PID>
sudo ls -1 /proc/<WORKER_PID>/fd | wc -l
```

`/proc/<PID>/fd` là các symlink tới descriptor đang mở. Đếm ở nhiều thời điểm trong load test để tìm peak; một ảnh chụp duy nhất có thể bỏ lỡ thời điểm worker cạn FD.

### Global file handles

```bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
sysctl fs.file-max
```

`RLIMIT_NOFILE` là giới hạn per-process, `fs.file-max` là giới hạn file handles toàn kernel. Nếu một worker chạm `EMFILE`, tăng `fs.file-max` toàn hệ thống có thể không giúp.

## 18. `stub_status` và cách đọc số liệu Active connections

Nếu binary có `ngx_http_stub_status_module`, có thể tạo endpoint chỉ cho phép truy cập loopback:

```nginx
server {
    listen 127.0.0.1:8088;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
```

Mẫu output:

```text
Active connections: 42
server accepts handled requests
 1000 1000 3500
Reading: 1 Writing: 5 Waiting: 36
```

- **Active connections:** client connections đang hoạt động theo semantics module status.
- **Reading:** Nginx đang đọc request header.
- **Writing:** Nginx đang gửi response cho client.
- **Waiting:** client connections idle chờ request tiếp theo, thường là keepalive.
- **accepts/handled/requests:** các counter tích lũy theo cách module cung cấp.

`stub_status` hữu ích cho xu hướng client connections nhưng **không phải bảng số liệu đầy đủ của từng upstream peer** và không thay thế FD/OS metrics. Bảo vệ endpoint status; không public cho mọi client.

Với HTTP/2, số stream/request đồng thời có thể khác số TCP client connection. Đọc metric theo đúng semantics, không quy đổi thẳng thành số người dùng.

## 19. Chẩn đoán lỗi connection capacity

| Log / triệu chứng | Lớp có thể cạn | Hướng xác minh |
| --- | --- | --- |
| `worker_connections are not enough` | Connection slots worker | `worker_connections`, số worker, client + upstream sockets, idle keepalive |
| `accept4() failed (24: Too many open files)` | `EMFILE`: FD limit process | `/proc/PID/limits`, `worker_rlimit_nofile`, systemd LimitNOFILE |
| `open() ... failed (24: Too many open files)` | FD worker | Số FD, file cache/temp/log, RLIMIT |
| `Too many open files in system` / `ENFILE` | Global file handles | `fs.file-nr`, `fs.file-max`, process khác |
| `connect() failed (99: Cannot assign requested address)` | Có thể ephemeral port/source address hoặc network | `ip_local_port_range`, socket states, NAT, backend tuple |
| Client connect chậm khi burst | Accept/SYN queue, CPU hoặc network | `somaxconn`, `tcp_max_syn_backlog`, ListenOverflows/Drops |
| Nhiều `TIME_WAIT` | Connection churn | Keepalive, client behavior, upstream reuse |
| Request tới Nginx được nhưng upstream connect timeout | Backend/network capacity | Backend listener/backlog, network latency, FD upstream |
| Socket backend nhiều dù `max_conns` nhỏ | Idle keepalive hoặc phạm vi worker/zone | Phân biệt active/idle và shared zone |
| Nginx status ít Active nhưng FD cao | FD không chỉ là client sockets | Upstream idle, static files, log, cache/temp, module |
| `limit_conn` trả 503 | Giới hạn theo key HTTP | Key, NAT/Real IP, HTTP/2 semantics |
| Restart xong vẫn lỗi | Limit mới không áp dụng hoặc leak/churn còn | PID mới, service limits, FD trend, error log |

### Phân biệt EMFILE và ENFILE

- **EMFILE:** process đã chạm giới hạn file descriptor của chính nó, thường liên quan RLIMIT_NOFILE.
- **ENFILE:** hệ thống chạm giới hạn file handles toàn cục.

Cả hai có thể xuất hiện với thông báo “Too many open files”, nhưng cách xử lý khác nhau. Tăng `fs.file-max` không sửa một worker đã chạm soft limit; tăng `worker_rlimit_nofile` không sửa host đã hết global handles.

### Kiểm tra listen queue overflow

Trên Linux, nếu công cụ `nstat` có sẵn:

```bash
nstat -az | grep -E 'ListenOverflows|ListenDrops|TCPReqQFull'
```

Tên counter phụ thuộc kernel. Counter tăng trong lúc load test gợi ý accept/SYN queue chịu áp lực; đối chiếu backlog, tốc độ accept, CPU và network. Không tăng backlog mù quáng khi worker đã bão hòa.

## 20. Load test: đo trước khi tăng limit

Chỉ tạo tải trên **staging hoặc hệ thống được phép kiểm thử**, với concurrency và thời gian có kiểm soát.

### Quy trình thử

1. Ghi baseline: worker count, `worker_connections`, FD limits, sockets, CPU/RAM và backend capacity.
2. Tăng concurrency từng bước, không đột ngột bắn hàng chục nghìn kết nối.
3. Thử riêng HTTP/1.1 keepalive, HTTP/2 nếu bật, static file, reverse proxy, WebSocket/SSE nếu ứng dụng có dùng.
4. Theo dõi FD từng worker, socket states, error log, CPU/RAM, accept queue và upstream connections.
5. Ghi latency P50/P95/P99, error rate, throughput và số request hoàn tất.
6. Dừng tăng tải nếu lỗi/latency vượt ngưỡng hoặc backend/hạ tầng không ổn định.
7. Thay một giới hạn mỗi lần và lặp lại cùng workload để biết thay đổi có tác dụng thật không.

Ví dụ công cụ tới endpoint lab do bạn quản lý:

```bash
wrk -t4 -c200 -d60s http://127.0.0.1:8080/

# Hoặc:
hey -n 10000 -c 200 http://127.0.0.1:8080/
```

Các công cụ có thể không có sẵn; thông số thread/concurrency/duration chỉ là ví dụ, **không phải khuyến nghị production**. Bắt đầu thấp và quan sát cả backend.

### Mẫu ghi kết quả

| Metric | Trước thay đổi | Sau thay đổi | Câu hỏi |
| --- | --- | --- | --- |
| Max FD / worker | Đo | Đo | Có chạm RLIMIT không? |
| Active client connections | Đo | Đo | Worker còn slot không? |
| Upstream active/idle | Đo | Đo | Backend có bị dồn kết nối? |
| `ListenOverflows`/`ListenDrops` | Đo | Đo | Accept queue có tràn? |
| CPU/RAM | Đo | Đo | Còn headroom? |
| P95/P99 latency | Đo | Đo | Người dùng có tốt hơn? |
| 4xx/5xx/timeout | Đo | Đo | Error rate tăng hay giảm? |
| Throughput | Đo | Đo | Có tăng mà tail latency vẫn ổn? |

Không điền số giả. Nhiều request/giây nhưng P99 tăng mạnh hoặc backend cạn DB connections không phải cải thiện tổng thể.

## 21. Những cách tăng giới hạn sai thường gặp

- **Chỉ tăng `worker_connections`:** nếu RLIMIT_NOFILE thấp, worker không dùng hết slot; nếu backlog/port/conntrack cạn, request vẫn lỗi.
- **Chỉ tăng `ulimit -n` trong terminal:** Nginx do systemd khởi động có thể giữ limit khác.
- **Tăng `LimitNOFILE` nhưng quên worker limit:** service được cấp FD cao nhưng cấu hình worker chưa đặt mục tiêu phù hợp.
- **Tăng `fs.file-max` trong khi worker gặp EMFILE:** sửa global limit không giải quyết per-process limit.
- **Tăng backlog để chữa worker bão hòa:** queue lớn hơn chỉ trì hoãn timeout nếu worker không accept/handle đủ nhanh.
- **Tắt keepalive để giảm số socket:** có thể làm tăng TCP churn, handshakes, TIME_WAIT và ephemeral port pressure.
- **Giảm timeout quá thấp để giải phóng slot:** có thể cắt request hợp lệ, streaming và tác vụ lâu.
- **Tăng worker vô điều kiện:** có thể tăng FD/memory và context switching, không bảo đảm throughput tăng.

## 22. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1 — Ước lượng slot.** Nginx có 4 worker, mỗi worker `worker_connections 4096`. Tổng connection slots lý thuyết?

*Gợi ý:* 4 × 4096 = 16.384 slot, trước khi tính các giới hạn khác.

**Bài 2 — Proxy hai chặng.** Vì sao không thể khẳng định 16.384 slot nghĩa là 16.384 client HTTP/1.1 đang được proxy đồng thời?

*Gợi ý:* Một lượt proxy thường dùng client socket và upstream socket; listener, idle keepalive và FD khác cũng chiếm tài nguyên. Ước lượng cặp lý thuyết gần một nửa rồi trừ headroom.

**Bài 3 — FD thấp.** `worker_connections 8192` nhưng `/proc/PID/limits` cho thấy Max open files chỉ 1024. Lớp nào có thể chạm trước?

*Gợi ý:* FD limit có thể cạn trước connection slots; tăng worker_connections không giúp.

**Bài 4 — EMFILE/ENFILE.** Worker báo `EMFILE`. Có nên tăng `fs.file-max` ngay không?

*Gợi ý:* Không. EMFILE là per-process; kiểm tra RLIMIT_NOFILE, systemd LimitNOFILE và worker_rlimit_nofile.

**Bài 5 — HTTP/2.** Một TCP connection có 30 HTTP/2 streams. Có thể nói Nginx đã dùng 30 TCP client sockets không?

*Gợi ý:* Không. Nhiều stream multiplex trên một TCP connection; upstream requests có thể vẫn mở socket riêng.

**Bài 6 — WebSocket.** Tại sao nhiều WebSocket idle vẫn có thể làm worker hết connection slots dù CPU thấp?

*Gợi ý:* Tunnel giữ socket client và thường có socket upstream trong thời gian sống của kết nối.

**Bài 7 — TIME_WAIT.** Có 20.000 socket TIME_WAIT. Có phải 20.000 FD vẫn đang mở trong worker?

*Gợi ý:* Không. Process đã đóng socket, kernel còn giữ TCP state; nó có thể phản ánh churn/port pressure.

**Bài 8 — Backlog.** `listen backlog=8192` nhưng `net.core.somaxconn=512`. Có chắc accept queue hiệu lực là 8192?

*Gợi ý:* Không. Kernel có thể cap backlog theo somaxconn.

**Bài 9 — Ephemeral port.** Nginx báo `Cannot assign requested address` khi mở nhiều kết nối tới cùng backend. Cần kiểm tra gì?

*Gợi ý:* Ephemeral port range, source IP, tuple reuse, TIME_WAIT, NAT và số kết nối tới peer.

**Bài 10 — limit_conn và limit_req.** Một API có 100 request ngắn/giây nhưng chỉ 1 TCP keepalive connection. Directive nào kiểm soát tốc độ request?

*Gợi ý:* `limit_req` theo key/rate; `limit_conn` không thay rate limiting.

**Bài 11 — max_conns.** `max_conns=100` có nghĩa Nginx chỉ nhận tối đa 100 client?

*Gợi ý:* Không. Nó giới hạn active upstream connections tới peer theo phạm vi module/zone/worker.

**Bài 12 — systemd.** `ulimit -n 65535` trong terminal, nhưng Nginx service vẫn báo FD thấp. Vì sao?

*Gợi ý:* Terminal limit không tự truyền sang service đã được systemd tạo; kiểm tra LimitNOFILE và worker PID.

**Bài 13 — conntrack.** Worker còn slot/FD nhưng host qua NAT không tạo flow mới. Lớp nào có thể cạn?

*Gợi ý:* Conntrack table hoặc NAT resource ở tầng mạng, nếu hệ thống dùng netfilter tracking.

**Bài 14 — memory.** Tăng worker_connections từ 4096 lên 65535 có chắc an toàn nếu host còn nhiều FD?

*Gợi ý:* Không. Cần đo memory, TLS state, socket buffers, proxy buffers và cgroup limits.

**Bài 15 — chẩn đoán.** Log có `worker_connections are not enough` nhưng FD còn xa RLIMIT. Nên xem gì?

*Gợi ý:* Connection slots per worker, client + upstream sockets, idle keepalive, WebSocket/SSE và tải lệch giữa worker.

## 23. Checklist triển khai và tổng kết

- [ ] Xác định số worker thực tế, CPU/quota và `worker_connections`.
- [ ] Ước lượng client lẫn upstream connections; dự phòng listener, keepalive, file và socket khác.
- [ ] Phân biệt TCP connection, HTTP request, HTTP/2 stream, WebSocket và SSE.
- [ ] Đặt `worker_rlimit_nofile` phù hợp connection slots và FD headroom.
- [ ] Kiểm tra soft/hard `RLIMIT_NOFILE` của **worker thực tế**.
- [ ] Với systemd, cấu hình `LimitNOFILE` và restart service để áp dụng process limit mới.
- [ ] Kiểm tra `fs.file-max` nếu có dấu hiệu global file handles cạn.
- [ ] Kiểm tra `listen backlog`, `net.core.somaxconn`, `tcp_max_syn_backlog` khi listen queue overflow.
- [ ] Xem `ip_local_port_range`, socket states và NAT khi upstream báo không cấp được địa chỉ.
- [ ] Kiểm tra conntrack chỉ khi đường mạng thực sự dùng netfilter state tracking.
- [ ] Phân biệt `limit_conn`, `limit_req` và `max_conns` upstream.
- [ ] Theo dõi memory, CPU, FD, socket state, latency và backend capacity.
- [ ] Load test có kiểm soát trên staging; thay một giới hạn mỗi lần.
- [ ] Xem error log/metrics sau reload và chuẩn bị rollback khi error/latency tăng.

**Tổng kết:** Khả năng nhận kết nối đồng thời của Nginx không được quyết định bởi một thông số đơn lẻ. `worker_connections` đặt số connection slots mỗi worker; `RLIMIT_NOFILE` giới hạn file descriptor; kernel còn có global file handles, TCP backlog, ephemeral ports, conntrack và memory/socket resources. Reverse proxy thường tiêu thụ cả client lẫn upstream connections, trong khi HTTP/2 multiplexing và WebSocket/SSE làm mối quan hệ giữa request và socket phức tạp hơn.

Cách làm đúng là **đo ở đúng lớp trước khi tăng giới hạn**: xác định worker, FD, socket state, listen queue, nguồn port và backend; cấu hình Nginx cùng service manager/OS theo một capacity plan có headroom; sau đó load test với workload gần thực tế. Tăng giới hạn mà không kiểm tra lớp kế tiếp chỉ chuyển điểm nghẽn sang nơi khác.

### Tài liệu tham khảo

- [NGINX — Core module](https://nginx.org/en/docs/ngx_core_module.html): `worker_processes`, `worker_rlimit_nofile` và `worker_connections`.
- [NGINX — HTTP limit_conn module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html): giới hạn theo key và ngữ nghĩa HTTP/2/3.
- [NGINX — HTTP upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): `keepalive` và `max_conns`.
- [Linux man-pages — getrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html): soft/hard resource limits, `RLIMIT_NOFILE`.
- [Linux kernel documentation — IP sysctl](https://docs.kernel.org/networking/ip-sysctl.html): TCP backlog và network sysctls.
- [systemd.exec — resource limits](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): `LimitNOFILE` và process limits của service.
- [Linux man-pages — listen(2)](https://man7.org/linux/man-pages/man2/listen.2.html): backlog của listening socket.


