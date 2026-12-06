# Cạn worker_connections, tệp mở, bộ nhớ hoặc dung lượng đĩa tạm

## 1. Nhận diện tình trạng cạn tài nguyên

Nginx có thể ngừng nhận kết nối mới, trả lỗi cho một số request, đóng kết nối đang hoạt động hoặc bị hệ điều hành/container dừng khi một giới hạn tài nguyên bị chạm tới. Những giới hạn thường gặp gồm:

- **worker_connections**: số connection đồng thời tối đa mà mỗi worker process có thể mở.
- **File descriptors (FD)**: số socket, file log, file tĩnh, file tạm và các tài nguyên mở khác mà process được phép giữ.
- **Memory**: bộ nhớ của worker, buffers, request pools, TLS, module và các ứng dụng cùng container.
- **Temporary storage**: dung lượng và inode của filesystem dùng để ghi request body, proxy response tạm hoặc cache.

Các nhóm tài nguyên có liên hệ với nhau nhưng không thể thay thế cho nhau. Tăng worker_connections không tự tăng giới hạn file descriptor; tăng file descriptor không làm filesystem rộng hơn; tăng memory limit không giải quyết lỗi hết inode. Cần đọc dấu hiệu và đo đúng tài nguyên trước khi thay đổi cấu hình.

Bài học thuộc chương **Khắc phục sự cố** của mô-đun **NETWORK_PROXY_NGINX**. Mô-đun thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò và giới hạn của worker_connections.
2. Ước lượng connection capacity khi Nginx làm reverse proxy.
3. Phân biệt worker_connections với giới hạn file descriptor.
4. Nhận diện EMFILE, ENFILE, ENOSPC và OOM.
5. Kiểm tra FD limit thực tế của Nginx process thay vì chỉ xem shell ulimit.
6. Đo memory, disk space, inode và temporary file usage.
7. Điều tra bằng Nginx logs, stub_status, Linux, Docker và Kubernetes.
8. Điều chỉnh cấu hình Nginx và giới hạn hệ điều hành/container an toàn.
9. Giảm áp lực tài nguyên bằng timeout, keepalive, buffering và giới hạn lưu lượng.
10. Dựng lab để tái hiện tình trạng chạm worker_connections và kiểm chứng cách khắc phục.

## 2. Hiểu các giới hạn kết nối của Nginx

### 2.1. worker_connections là gì?

Directive worker_connections đặt số lượng connection đồng thời tối đa mà một worker process có thể mở. Nó được khai báo trong events:

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}
~~~

Nếu Nginx chạy 4 worker và mỗi worker có worker_connections 1024, tổng connection slots lý thuyết của các worker là 4096. Đây chưa phải cam kết rằng Nginx có thể phục vụ 4096 client request đồng thời.

Một connection có thể là:

- Kết nối client tới Nginx.
- Kết nối Nginx tới upstream backend.
- Kết nối tới cache, resolver hoặc một thành phần khác mà worker cần sử dụng.

Khi reverse proxy, một request thường giữ ít nhất một client connection và một upstream connection trong lúc trao đổi dữ liệu. Vì vậy, không thể lấy worker_processes nhân worker_connections rồi gọi kết quả là số client proxy tối đa.

### 2.2. Ước lượng capacity khi reverse proxy

Một phép ước lượng thô cho HTTP reverse proxy:

\[
C_{\text{client}} \approx
\frac{W \times K - R}{F}
\]

Trong đó:

- W là số worker process.
- K là worker_connections trên mỗi worker.
- R là số slot cần dự phòng cho listener, upstream keepalive, health checks và hoạt động nội bộ.
- F là số connection slots trung bình cần cho mỗi client đang hoạt động.

Với request proxy thông thường, F thường gần 2 khi client và upstream đều có connection riêng. Nếu chỉ phục vụ static content, F có thể gần 1. Nhưng đây chỉ là mô hình lập kế hoạch, không phải công thức capacity chính xác cho mọi workload.

HTTP/2 có thể multiplex nhiều stream trên một connection client, nên số request đồng thời không bằng số client TCP connection. WebSocket và long polling giữ connection lâu; upstream keepalive có thể tái sử dụng socket; streaming và gRPC có vòng đời khác request ngắn. Cần đo theo workload thực tế.

### 2.3. worker_connections không phải giới hạn request/giây

worker_connections đo số connection đồng thời, không phải throughput hoặc số request mỗi giây. Một server có thể xử lý hàng nghìn request ngắn trong một giây với ít connection đồng thời, hoặc giữ hàng nghìn WebSocket/keepalive connection với request rate rất thấp.

Nếu RPS tăng nhưng connection count không tăng, bottleneck có thể nằm ở CPU, upstream latency hoặc bandwidth. Nếu request rate thấp nhưng active connections cao, kiểm tra keepalive, WebSocket, long polling, upload chậm hoặc client không đóng kết nối.

### 2.4. Connection slots và file descriptors

Mỗi socket connection tiêu thụ một file descriptor trong process. Worker cũng cần FD cho:

- Listening sockets.
- Access/error log files.
- Static files đang mở.
- Request body temporary files.
- Proxy temporary files.
- Cache files hoặc các file khác được mở.
- Các socket kết nối tới upstream.

Vì vậy, file descriptor limit có thể thấp hơn mức worker_connections cho phép. Khi đó, worker không thể tận dụng hết connection slots đã cấu hình.

Nginx có directive worker_rlimit_nofile để đặt RLIMIT_NOFILE cho worker process:

~~~nginx
worker_rlimit_nofile 4096;

events {
    worker_connections 2048;
}
~~~

Giá trị này không tự tăng giới hạn hệ điều hành hoặc hard limit mà process được phép nâng tới. Cần kiểm tra giới hạn mà systemd, container runtime hoặc hệ điều hành cấp cho Nginx.

### 2.5. Các giới hạn cần đồng bộ

| Thành phần | Giới hạn | Cách kiểm tra |
| --- | --- | --- |
| Nginx worker | worker_connections | nginx -T |
| Nginx worker process | RLIMIT_NOFILE | /proc/PID/limits |
| systemd service | LimitNOFILE | systemctl show |
| Container | ulimit nofile | docker inspect hoặc /proc/PID/limits |
| Kernel | fs.file-max | /proc/sys/fs/file-max |
| Memory cgroup | memory.max / container limit | cgroup files, docker stats, kubectl |
| Filesystem | bytes và inode | df -h, df -i |
| Kubernetes pod | memory/ephemeral-storage requests và limits | Pod spec, kubectl describe |

Giới hạn hiệu dụng là giới hạn nhỏ nhất trong các tầng liên quan. Chỉnh một con số trong nginx.conf mà không kiểm tra runtime limit có thể không tạo ra thay đổi thực tế.

## 3. Nhận diện dấu hiệu qua log và triệu chứng

Thông báo log thường cung cấp manh mối trực tiếp. Câu chữ có thể khác theo phiên bản Nginx, hệ điều hành và module.

| Dấu hiệu | Ý nghĩa có thể | Hướng điều tra |
| --- | --- | --- |
| worker_connections are not enough | Worker đã dùng hết connection slots | worker_connections, số worker, connection lifetime |
| Too many open files | Process hoặc hệ thống hết FD | RLIMIT_NOFILE, fs.file-max, FD leaks |
| accept4() failed (24: Too many open files) | Không mở được FD cho socket mới | Process FD limit hoặc system-wide file table |
| open() failed (24: Too many open files) | Không mở được file/socket do EMFILE | Worker RLIMIT_NOFILE |
| open() failed (28: No space left on device) | Filesystem hết block hoặc inode | df -h, df -i, temp path |
| write() failed (28: No space left on device) | Không ghi thêm được dữ liệu | Disk, quota, ephemeral storage |
| upstream timed out | Backend hoặc network chậm; cũng có thể bị quá tải gián tiếp | Upstream latency, timeout, saturation |
| connect() failed (111: Connection refused) | Upstream không lắng nghe hoặc từ chối kết nối | Backend process, port, service discovery |
| Worker exited / container OOMKilled | Process bị dừng do thiếu memory hoặc bị kill | Memory limit, OOM events, buffers |
| 502/503 tăng khi traffic peak | Nginx/upstream không còn capacity hoặc backend lỗi | Correlate connection, FD, CPU, memory, upstream |
| Upload hoặc proxy response thất bại khi ghi file tạm | Temp filesystem đầy hoặc không ghi được | client_body_temp_path, proxy_temp_path, permissions |

### 3.1. Phân biệt các lỗi hệ thống quan trọng

- **EMFILE (Too many open files)**: một process đã chạm giới hạn FD của chính nó.
- **ENFILE (Too many open files in system)**: bảng file handle toàn hệ thống đã cạn; có thể ảnh hưởng nhiều process.
- **ENOSPC (No space left on device)**: filesystem hết dung lượng block hoặc inode, hoặc quota đã chạm ngưỡng.
- **OOM (Out of memory)**: hệ điều hành hoặc memory cgroup không thể cấp thêm memory và có thể kill process/container.

Các lỗi này có thể xuất hiện cùng lúc trong một incident. Ví dụ, upload lớn làm temp disk đầy; request bị retry tạo thêm connection; worker giữ connection lâu; memory và FD tiếp tục tăng. Điều tra theo timeline và correlation thay vì chỉ sửa lỗi đầu tiên nhìn thấy.

### 3.2. Vì sao 502/503 không chỉ ra nguyên nhân

Nginx có thể trả 502 hoặc 503 khi không thể hoàn thành request, nhưng status không nói chính xác resource nào đã cạn. Cần đối chiếu:

- Error log của Nginx.
- Access log với status, upstream_status và request_time.
- Connection count và FD usage.
- CPU/memory và OOM events.
- Disk usage và inode của temp path.
- Backend health và upstream latency.

Nếu chỉ nhìn status 502/503 rồi tăng proxy_read_timeout, có thể che giấu một vấn đề capacity khác.

## 4. Chẩn đoán worker_connections bị cạn

### 4.1. Kiểm tra cấu hình hiện tại

~~~bash
nginx -T
~~~

Tìm các directive:

~~~text
worker_processes
worker_connections
worker_rlimit_nofile
keepalive_timeout
keepalive_requests
proxy_http_version
upstream keepalive
~~~

Xác nhận Nginx đang dùng đúng file cấu hình và các file include. Không suy ra giá trị đang chạy từ một file nginx.conf chưa chắc được nạp.

### 4.2. Đọc stub_status

Nếu Nginx được build với stub_status module, có thể cấu hình endpoint chỉ cho monitoring truy cập:

~~~nginx
server {
    listen 127.0.0.1:8081;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Ví dụ output:

~~~text
Active connections: 120
server accepts handled requests
 15000 15000 28000
Reading: 2 Writing: 18 Waiting: 100
~~~

Ý nghĩa:

- Active connections: số client connections hiện tại theo thống kê stub_status.
- accepts: tổng số client connections được accept.
- handled: tổng số connections được xử lý.
- requests: tổng request đã phục vụ.
- Reading: đang đọc request header.
- Writing: đang gửi response tới client.
- Waiting: keepalive connections đang chờ request tiếp theo.

Nếu accepts lớn hơn handled, Nginx đã gặp giới hạn tài nguyên khi xử lý connection. Trong điều kiện bình thường hai số này thường bằng nhau.

stub_status không hiển thị đầy đủ connection tới upstream, FD theo worker, memory hoặc disk usage. Không dùng riêng Active connections để kết luận worker_connections còn bao nhiêu slot. Kết hợp log, process FD count và metric từ hệ điều hành.

### 4.3. Kiểm tra error log

Tìm thông báo:

~~~text
worker_connections are not enough
~~~

Nếu xuất hiện đúng lúc traffic tăng, đối chiếu số worker, worker_connections và loại connection đang giữ lâu. Kiểm tra WebSocket, keepalive, long polling, client upload/download chậm và upstream latency.

### 4.4. Đếm FD của worker process

Trên Linux, tìm PID worker:

~~~bash
ps -eo pid,ppid,comm,args | grep '[n]ginx: worker'
~~~

Đếm file descriptors của một worker:

~~~bash
ls -1 /proc/WORKER_PID/fd | wc -l
~~~

Thay WORKER_PID bằng PID thực. Đọc giới hạn:

~~~bash
cat /proc/WORKER_PID/limits
~~~

Tìm dòng Max open files. Đây là giới hạn của process đang chạy, đáng tin cậy hơn việc chỉ xem ulimit trong terminal của người quản trị.

Trong môi trường container, PID namespace có thể làm PID hiển thị khác host. Thực hiện lệnh trong đúng container hoặc tra PID trên host theo runtime.

### 4.5. Đo FD trên tất cả worker

Có thể dùng shell loop trên Linux:

~~~bash
for pid in $(pgrep -f 'nginx: worker process'); do
  printf 'pid=%s fd_count=' "$pid"
  ls -1 "/proc/$pid/fd" | wc -l
done
~~~

Lệnh chỉ để quan sát. Pattern process có thể khác nếu Nginx được khởi chạy bằng wrapper hoặc tên binary tùy chỉnh. Xác nhận PID trước khi dùng trong script tự động.

### 4.6. Kiểm tra giới hạn systemd và kernel

Với systemd:

~~~bash
systemctl show nginx --property=LimitNOFILE
systemctl cat nginx
~~~

Kiểm tra giới hạn toàn hệ thống:

~~~bash
cat /proc/sys/fs/file-max
cat /proc/sys/fs/file-nr
~~~

file-max là giới hạn file handles toàn kernel. file-nr hiển thị số handle đã cấp phát, số handle còn trống trong bảng đã cấp và giới hạn tối đa; trên kernel Linux hiện đại, cột giữa thường bằng 0. Đọc tài liệu kernel của hệ điều hành đang chạy nếu cần diễn giải chi tiết các cột.

ulimit -n chỉ cho biết giới hạn của shell hiện tại. Service do systemd hoặc container runtime khởi chạy có thể nhận giá trị khác.

## 5. Chẩn đoán file descriptor exhaustion

### 5.1. EMFILE: giới hạn process

Khi worker đã mở số FD bằng soft limit, thao tác accept socket, mở file static, log hoặc temp file có thể thất bại. Error log có thể chứa:

~~~text
accept4() failed (24: Too many open files)
~~~

hoặc:

~~~text
open() ".../index.html" failed (24: Too many open files)
~~~

Kiểm tra:

1. Số FD đang mở trên từng worker.
2. Max open files trong /proc/PID/limits.
3. worker_connections và worker_rlimit_nofile.
4. Số socket client/upstream và file đang mở.
5. FD usage có tăng dần không giảm hay không.
6. Các module, log rotation hoặc ứng dụng phụ có thể làm rò rỉ file descriptor.

### 5.2. ENFILE: giới hạn toàn hệ thống

Nếu kernel hết file handles, nhiều process có thể cùng gặp lỗi mở file/socket. Kiểm tra file-nr và file-max, đồng thời xem các process khác đang dùng nhiều FD hay không.

Không nâng fs.file-max một cách mù quáng. Xác định process nào giữ FD, đánh giá RAM kernel và giới hạn của host trước khi thay đổi.

### 5.3. Tìm process sử dụng nhiều FD

Có thể dùng:

~~~bash
lsof -nP | awk 'NR > 1 { count[$2]++ } END { for (pid in count) print count[pid], pid }' | sort -nr | head
~~~

Nếu lsof chưa được cài, dùng /proc:

~~~bash
for d in /proc/[0-9]*; do
  pid=$(basename "$d")
  n=$(ls -1 "$d/fd" 2>/dev/null | wc -l)
  printf '%s %s\n' "$n" "$pid"
done | sort -nr | head
~~~

Các lệnh này có thể cần quyền root để đọc FD của process khác. Trên host nhiều process, kết quả có thể thay đổi liên tục; dùng như snapshot điều tra, không phải số liệu chính xác theo thời gian.

### 5.4. Open file cache và FD

Directive open_file_cache có thể cache metadata và file descriptors cho các file được truy cập thường xuyên. Nó giúp giảm syscall nhưng cũng có thể giữ thêm file descriptors. Nếu bật, kiểm tra max, inactive và valid phù hợp với số file và giới hạn FD.

Không tắt open_file_cache theo phản xạ. Đầu tiên đo FD usage và xem cache có đóng góp đáng kể hay không.

## 6. Chẩn đoán memory exhaustion

### 6.1. Memory không được cấp sẵn theo worker_connections

worker_connections không đồng nghĩa Nginx cấp trước một vùng RAM cố định cho mỗi slot. Memory thực tế phụ thuộc số request đang xử lý, buffer, TLS, module, cache, response, request body, connection lifetime và workload.

Các nguồn memory thường gặp:

- Request pool và metadata mỗi request.
- Client header/body buffers.
- Proxy buffers và response buffers.
- TLS session state và handshake.
- Cấu trúc dữ liệu của module.
- Cache metadata hoặc shared memory zones.
- Memory mapping và page cache của hệ điều hành.
- Sidecar/agent chạy chung container hoặc pod.

Do đó, không có một con số memory/connection đúng cho mọi cấu hình. Đo dưới tải đại diện và theo dõi cả peak memory.

### 6.2. Nhận diện OOM

Trong Docker:

~~~bash
docker stats nginx-proxy
docker inspect nginx-proxy
docker logs --tail=200 nginx-proxy
~~~

Trong Kubernetes:

~~~bash
kubectl describe pod POD_NAME
kubectl top pod POD_NAME --containers
kubectl logs POD_NAME -c nginx --previous
~~~

Tìm trạng thái OOMKilled, exit code 137, restart count và event memory pressure. Exit code 137 có thể do SIGKILL vì nhiều nguyên nhân; cần đối chiếu container status và node/kernel events trước khi kết luận OOM.

Trên Linux host, kiểm tra kernel log:

~~~bash
dmesg -T | grep -i -E 'oom|killed process|out of memory'
~~~

Quyền đọc dmesg có thể bị giới hạn. Dùng journalctl hoặc log hệ thống tương ứng nếu không đọc được.

### 6.3. Đọc memory cgroup

Trên cgroup v2, các file phổ biến:

~~~text
/sys/fs/cgroup/memory.current
/sys/fs/cgroup/memory.max
/sys/fs/cgroup/memory.events
~~~

- memory.current: memory hiện tại của cgroup.
- memory.max: hard limit; giá trị max biểu thị không đặt hard limit tại cgroup đó.
- memory.events: các bộ đếm sự kiện như low, high, max, oom và oom_kill.

Đường dẫn thực tế có thể khác khi container có cgroup namespace hoặc hierarchy lồng nhau. Kiểm tra mount và cgroup path của process.

### 6.4. Kiểm tra buffer và cache

Xem cấu hình có thể làm tăng memory:

~~~text
client_header_buffer_size
large_client_header_buffers
client_body_buffer_size
proxy_buffer_size
proxy_buffers
proxy_busy_buffers_size
ssl_session_cache
keys_zone
open_file_cache
~~~

Các directive này phục vụ mục đích khác nhau. Không giảm buffer nếu chưa xác định request/header/response thực tế cần bao nhiêu. Giảm quá mức có thể tạo lỗi mới hoặc làm tăng disk I/O.

### 6.5. Phân biệt memory leak và memory peak

Nếu memory tăng theo traffic rồi giảm khi traffic hạ, đó có thể là peak workload bình thường. Nếu memory tăng đều qua nhiều giờ/ngày dù traffic ổn định, kiểm tra leak, cache không giới hạn, connection tồn đọng, module và sidecar.

Đo theo process và cgroup, so với số connection/request và release version. RSS của từng worker có thể chứa shared mappings nên không cộng máy móc mọi RSS để suy ra memory vật lý; xem thêm cgroup memory usage.

## 7. Chẩn đoán temporary storage exhaustion

### 7.1. Nginx ghi file tạm khi nào?

Nginx có thể dùng temporary files để xử lý request/response lớn:

- client request body có thể được ghi vào client body temp path.
- Proxy response buffering có thể ghi upstream response vào proxy temp path.
- Proxy cache ghi cache files vào cache path.
- Access/error logs và các ứng dụng phụ cũng dùng filesystem.

Các directive liên quan:

~~~nginx
http {
    client_body_temp_path /var/cache/nginx/client_temp;
    proxy_temp_path /var/cache/nginx/proxy_temp;
}
~~~

Đường dẫn thực tế phụ thuộc image/package và quyền ghi. Trong container, thư mục có thể nằm trên writable layer, volume hoặc ephemeral storage.

### 7.2. ENOSPC: hết block hoặc inode

Hai tình trạng thường gặp:

- Hết dung lượng byte: không thể ghi thêm dữ liệu.
- Hết inode: còn dung lượng byte nhưng không thể tạo file mới.

Kiểm tra:

~~~bash
df -h
df -i
~~~

Xem dung lượng theo thư mục:

~~~bash
du -xhd1 /var/cache/nginx 2>/dev/null | sort -h
du -xhd1 /var/log 2>/dev/null | sort -h
~~~

Đường dẫn cần thay bằng temp/cache/log path thực tế. Không xóa file cache/temp đang được process sử dụng chỉ để giải phóng chỗ khi chưa xác định lifecycle và tác động.

### 7.3. Kiểm tra quyền ghi

~~~bash
namei -l /var/cache/nginx/client_temp
ls -ld /var/cache/nginx /var/cache/nginx/client_temp
~~~

Worker cần quyền truy cập và ghi phù hợp. Nếu container chạy non-root hoặc read-only root filesystem, mount writable volume/emptyDir cho các đường dẫn cần ghi và thiết lập owner/mode đúng.

### 7.4. Kubernetes ephemeral storage

Trong Kubernetes, temporary files có thể tiêu thụ writable layer của container hoặc emptyDir volume. Pod có thể bị eviction nếu vượt ephemeral-storage limit hoặc node hết ephemeral storage.

Kiểm tra:

~~~bash
kubectl describe pod POD_NAME
kubectl get events --sort-by=.lastTimestamp
kubectl describe node NODE_NAME
~~~

Trong pod spec, requests/limits của ephemeral-storage có thể được đặt cho container. Nếu dùng emptyDir, xem sizeLimit và filesystem backing. Với memory-backed emptyDir, dữ liệu tính vào memory usage của container/pod theo cách Kubernetes quản lý; không coi nó là disk miễn phí.

### 7.5. Dọn dẹp có kiểm soát

- Xác định temp path, cache path và log path thực tế.
- Xác định file nào đang mở hoặc đang được cache/index sử dụng.
- Dùng retention/rotation và cache manager phù hợp.
- Đặt quota và capacity đủ cho peak upload/proxy buffering.
- Không xóa toàn bộ thư mục temp/cache đang hoạt động bằng lệnh wildcard.
- Với cache, dùng quy trình purge/expire phù hợp với cache key và ứng dụng.

Không xóa file log đang mở bằng tay nếu chưa hiểu cách process giữ file descriptor; sau rotate cần signal/reopen theo quy trình của dịch vụ.

## 8. Khắc phục worker_connections và file descriptor limits

### 8.1. Tính giới hạn trước khi tăng

Trước khi thay đổi, ghi lại số worker process, worker_connections mỗi worker, FD soft/hard limit của worker, số client/upstream connections, số file log/static/temp/cache đang mở và loại connection giữ lâu như WebSocket hoặc long polling.

Ví dụ: 4 worker, worker_connections 2048 cho 8192 connection slots lý thuyết. Nếu workload reverse proxy thường cần khoảng hai connection slots cho mỗi request đang hoạt động, capacity client ước lượng sẽ thấp hơn đáng kể. File descriptor limit, upstream capacity, memory và kernel cũng có thể giới hạn trước.

Không đặt worker_connections cao hơn khả năng FD của process. Chừa chỗ cho listening sockets, log files, temp files và các file khác.

### 8.2. Cấu hình Nginx

Ví dụ cấu hình ban đầu cần đánh giá theo tải:

~~~nginx
worker_processes auto;
worker_rlimit_nofile 8192;

events {
    worker_connections 4096;
}
~~~

Giá trị worker_rlimit_nofile phải nằm trong giới hạn hệ điều hành/runtime cấp cho worker. worker_connections nên thấp hơn hoặc bằng số FD mà worker có thể dùng cho connection, đồng thời chừa FD cho listener, log và file khác.

multi_accept on cho phép worker nhận nhiều connection mới trong một lần event notification. Nó không tăng tổng connection capacity và không phải lựa chọn tối ưu cho mọi workload. Chỉ bật sau khi đo và hiểu hành vi accept của hệ thống.

### 8.3. Tăng LimitNOFILE cho systemd

Tạo override:

~~~ini
[Service]
LimitNOFILE=8192
~~~

Mở editor bằng:

~~~bash
sudo systemctl edit nginx
~~~

Sau khi lưu:

~~~bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
~~~

Giới hạn process mới được áp dụng khi service khởi động lại. Sau đó kiểm tra:

~~~bash
systemctl show nginx --property=LimitNOFILE
cat /proc/NGINX_WORKER_PID/limits
~~~

Thay NGINX_WORKER_PID bằng PID worker mới. Không giả định systemd setting đã có hiệu lực chỉ vì file override tồn tại.

### 8.4. Điều chỉnh giới hạn kernel khi ENFILE

Chỉ khi đã xác nhận system-wide file handles cạn và file-max là giới hạn, mới xem xét tăng:

~~~bash
sysctl fs.file-max
sudo sysctl -w fs.file-max=200000
~~~

Để lưu qua reboot, cấu hình trong file sysctl phù hợp với bản phân phối rồi xác minh bằng sysctl fs.file-max. Giá trị 200000 chỉ là ví dụ, không phải khuyến nghị chung.

Tăng file-max không sửa EMFILE của một worker có RLIMIT_NOFILE quá thấp. Xử lý đúng tầng giới hạn.

### 8.5. Giảm connection pressure

Các biện pháp có thể giảm số connection đồng thời:

- Dùng upstream keepalive để tái sử dụng connection backend khi phù hợp.
- Đặt keepalive_timeout theo nhu cầu client và khả năng server.
- Kiểm soát WebSocket/long polling và thời gian sống connection.
- Giới hạn connection theo IP hoặc key bằng limit_conn khi phù hợp.
- Dùng rate limit để giảm request burst; lưu ý rate limit không trực tiếp thay thế connection limit.
- Giảm upstream latency và xử lý backend chậm để connection được giải phóng sớm.
- Tách traffic upload/download dài khỏi API request ngắn.
- Dùng CDN cho static assets nếu kiến trúc phù hợp.

Giảm keepalive_timeout quá thấp có thể làm tăng TCP/TLS handshake và CPU. Điều chỉnh cần dựa trên traffic pattern và client behavior.

### 8.6. Kiểm tra sau thay đổi

1. Chạy nginx -t.
2. Xác minh systemd/container FD limit.
3. Reload hoặc restart đúng service theo cách triển khai.
4. Đọc nginx -T và /proc/PID/limits.
5. Tạo tải kiểm thử có kiểm soát.
6. Quan sát worker_connections, FD count, error log và upstream health.
7. Xác nhận không tăng memory/disk pressure hoặc làm backend quá tải.

## 9. Khắc phục memory exhaustion

### 9.1. Xác định process hoặc container bị OOM

Nếu chỉ một worker restart, xem worker error log và kernel/container events. Nếu cả container/pod bị OOMKilled, xem tổng memory của toàn cgroup, bao gồm sidecar và các process khác.

Đối chiếu thời điểm OOM với số connection đang mở, request body và response buffers, TLS handshake/connection count, cache/shared memory zones, traffic peak và deploy mới.

### 9.2. Điều chỉnh giới hạn memory có căn cứ

Nếu memory limit quá thấp so với peak usage hợp lệ, điều chỉnh request/limit sau khi đo. Nếu memory tăng bất thường, tìm leak hoặc cấu hình cache/buffer không phù hợp trước khi tăng limit.

Trong Kubernetes, khai báo resources:

~~~yaml
resources:
  requests:
    memory: "256Mi"
  limits:
    memory: "512Mi"
~~~

Đây là ví dụ cho một container nhỏ, không phải sizing mặc định cho mọi Nginx workload. Request/limit phải dựa trên tải đo được, TLS, modules, cache và số connection.

### 9.3. Tối ưu cấu hình và workload

- Không tăng proxy_buffers hoặc client buffers nếu không có yêu cầu.
- Đặt giới hạn request body hợp lý.
- Đặt cache metadata zone có kích thước phù hợp.
- Theo dõi TLS session cache và connection reuse.
- Dùng rate/concurrency limits cho endpoint dễ bị lạm dụng.
- Xem xét tách sidecar/collector nặng khỏi pod Nginx nếu chúng tranh memory.
- Điều tra module bên thứ ba và memory leak theo phiên bản.

Không giảm worker_connections chỉ để chữa OOM nếu chưa xác định memory per connection/workload. Cần kiểm tra cả buffer, cache, sidecar và giới hạn cgroup.

## 10. Khắc phục temporary storage exhaustion

### 10.1. Xác định filesystem đang đầy

Kiểm tra filesystem chứa client_body_temp_path, proxy_temp_path, proxy_cache_path và log path:

~~~bash
df -h /var/cache/nginx
df -i /var/cache/nginx
du -xhd1 /var/cache/nginx
~~~

Nếu file tạm nằm trên /tmp hoặc một mount riêng, kiểm tra đúng mount đó. df -h ở root filesystem không đại diện cho mọi volume.

### 10.2. Cấp dung lượng và mount đúng

Trong Docker, mount volume cho temp/cache nếu writable layer không đủ. Đảm bảo worker có quyền ghi và volume không bị giới hạn thấp hơn nhu cầu peak.

Trong Kubernetes, có thể dùng emptyDir với sizeLimit. Đây là phần trích từ Pod spec; volumes và containers cùng nằm dưới spec:

~~~yaml
volumes:
  - name: nginx-temp
    emptyDir:
      sizeLimit: 2Gi
containers:
  - name: nginx
    volumeMounts:
      - name: nginx-temp
        mountPath: /var/cache/nginx
    resources:
      requests:
        ephemeral-storage: "1Gi"
      limits:
        ephemeral-storage: "3Gi"
~~~

Đây là cấu trúc minh họa; nếu nhiều đường dẫn Nginx cần ghi, mount đúng từng path hoặc dùng một volume layout phù hợp. emptyDir sizeLimit và container ephemeral-storage limit có semantics khác nhau; cả hai cần được theo dõi.

### 10.3. Giảm lượng temporary data

- Giới hạn client_max_body_size theo endpoint.
- Tránh buffering response lớn vào disk nếu backend/client streaming phù hợp.
- Tối ưu cache validity và retention.
- Giới hạn số upload đồng thời.
- Đưa file lớn trực tiếp tới object storage khi phù hợp.
- Đảm bảo log rotation và retention hoạt động.
- Theo dõi inode nếu ứng dụng tạo rất nhiều file nhỏ.

Không tắt proxy buffering chỉ để tránh đầy disk nếu điều đó khiến upstream bị giữ connection lâu hoặc làm tăng rủi ro retry. Đánh giá cả disk, network, backend và client timeout.

## 11. Vận hành trong Docker và Kubernetes

### 11.1. Docker: kiểm tra ulimit và resource usage

Xem cấu hình container:

~~~bash
docker inspect nginx-proxy
~~~

Xem runtime resource usage:

~~~bash
docker stats nginx-proxy
~~~

Xem giới hạn của process trong container:

~~~bash
docker exec nginx-proxy sh -c 'cat /proc/1/limits'
~~~

PID 1 có thể là entrypoint wrapper thay vì worker. Để kiểm tra worker, tìm PID worker trong container rồi đọc /proc/PID/limits.

Trong Compose, có thể cấu hình nofile cho container:

~~~yaml
services:
  nginx:
    image: nginx:stable
    ulimits:
      nofile:
        soft: 8192
        hard: 8192
~~~

Sau khi thay đổi ulimits, recreate container để process mới nhận giới hạn. worker_rlimit_nofile trong Nginx và ulimits của container cần tương thích với nhau.

### 11.2. Kubernetes: kiểm tra pod và node

Dùng:

~~~bash
kubectl describe pod POD_NAME
kubectl top pod POD_NAME --containers
kubectl get events --sort-by=.lastTimestamp
kubectl logs POD_NAME -c nginx --previous
~~~

Kiểm tra:

- OOMKilled và restart count.
- Evicted do ephemeral-storage hoặc node pressure.
- Container memory requests/limits.
- Ephemeral-storage requests/limits.
- emptyDir sizeLimit và mount path.
- Node filesystem/inode pressure.
- Nginx worker logs và cấu hình đã render.

Kubernetes Pod API không có một field ulimit nofile chuẩn áp dụng trực tiếp cho mọi container runtime. File descriptor limit thường được kế thừa từ node/container runtime hoặc cấu hình lúc process khởi chạy. Xác minh /proc/PID/limits bên trong container; nếu cần thay đổi, phối hợp với cấu hình runtime/node và quy trình bảo mật của cluster, không giả định thêm một field resources là đủ.

### 11.3. Không để status endpoint public

stub_status và các endpoint metrics có thể tiết lộ trạng thái nội bộ. Chỉ expose trong network monitoring hoặc giới hạn bằng allow/deny, authentication và network policy. Không publish trực tiếp endpoint quản trị ra Internet.

## 12. Thiết kế dashboard và cảnh báo capacity

### 12.1. Metrics nên theo dõi

| Nhóm | Metric / nguồn | Mục đích |
| --- | --- | --- |
| Nginx connection | active, reading, writing, waiting từ stub_status/exporter | Theo dõi connection trends |
| Nginx counters | accepts, handled, requests | Phát hiện chênh lệch và traffic |
| File descriptors | FD count theo worker / Max open files | Theo dõi process limit |
| Kernel FD | file-nr / file-max | Phát hiện system-wide pressure |
| Memory | RSS, cgroup memory.current, memory.events | Phát hiện peak và OOM |
| Temporary storage | filesystem bytes, inode, volume usage | Phát hiện ENOSPC |
| Container | restart, OOMKilled, CPU/memory | Liên kết sự cố với runtime |
| Upstream | response time, failure rate, active connections | Phát hiện backend giữ connection lâu |

stub_status không cung cấp FD, memory hoặc temp disk metrics. Cần node exporter, cAdvisor, container metrics hoặc agent phù hợp để lấy số liệu này.

### 12.2. Tính phần trăm sử dụng

Với FD:

\[
FD\ utilization =
\frac{FD_{\text{open}}}{FD_{\text{soft limit}}} \times 100\%
\]

Với disk:

\[
Disk\ utilization =
\frac{Bytes_{\text{used}}}{Bytes_{\text{available}} + Bytes_{\text{used}}} \times 100\%
\]

Với memory cgroup:

\[
Memory\ utilization =
\frac{memory.current}{memory.max} \times 100\%
\]

Nếu memory.max là max hoặc không có hard limit, không dùng công thức này trực tiếp. Chọn capacity baseline/limit thực tế để tính.

Với worker_connections, cần metric thực tế theo worker nếu exporter có hỗ trợ. Đừng dùng active connections từ stub_status chia cho worker_connections rồi coi đó là chính xác: stub_status không cho biết upstream sockets và phân bổ từng worker.

### 12.3. Đặt ngưỡng theo baseline và headroom

Một số điểm bắt đầu để quan sát, không phải ngưỡng bắt buộc:

- Warning khi FD usage duy trì trên 70–80% soft limit.
- Critical khi FD usage tiến sát soft limit hoặc có EMFILE.
- Warning khi filesystem temp vượt 75–80% hoặc inode giảm nhanh.
- Critical khi ENOSPC xuất hiện hoặc volume gần hết.
- Memory alert theo working set và memory limit, kết hợp memory.events/OOM.
- Connection capacity alert dựa trên utilization thực tế, số connection bị từ chối và error log.

Ngưỡng phù hợp phụ thuộc burst, tốc độ tăng, thời gian cần mở rộng capacity và mức độ critical của service. Cảnh báo nên có runbook và owner.

### 12.4. Kết hợp capacity với user impact

Không page chỉ vì một gauge cao nếu chưa có tác động. Kết hợp:

- Connection/FD saturation với failed accepts hoặc request errors.
- Disk pressure với temp file write errors và upload failures.
- Memory pressure với latency, restart hoặc OOMKilled.
- Upstream latency với connection lifetime và worker utilization.

Mục tiêu là phát hiện đủ sớm để có headroom xử lý, đồng thời tránh cảnh báo nhiễu khi tải cao nhưng vẫn trong giới hạn vận hành.

## 13. Thực hành: tái hiện worker_connections bị cạn bằng Docker

Lab tạo một Nginx container với một worker và 32 connection slots. Script Python mở nhiều TCP sockets và giữ request header chưa hoàn tất để các connection tồn tại đồng thời. Khi worker chạm giới hạn, Nginx có thể ghi worker_connections are not enough và không nhận thêm connection cho tới khi slot được giải phóng.

### 13.1. Tạo thư mục

~~~bash
mkdir nginx-resource-lab
cd nginx-resource-lab
~~~

### 13.2. Tạo nginx.conf

~~~nginx
worker_processes 1;
worker_rlimit_nofile 128;
pid /tmp/nginx.pid;
error_log stderr notice;

events {
    worker_connections 32;
}

http {
    access_log /dev/stdout;

    server {
        listen 8080;
        server_name _;

        location = /nginx_status {
            stub_status;
        }

        location = /healthz {
            default_type text/plain;
            return 200 "ok\n";
        }

        location / {
            default_type text/plain;
            return 200 "resource lab\n";
        }
    }
}
~~~

### 13.3. Tạo compose.yaml

~~~yaml
services:
  nginx:
    image: nginx:stable
    container_name: nginx-resource-lab
    ports:
      - "127.0.0.1:18080:8080"
    volumes:
      - "./nginx.conf:/etc/nginx/nginx.conf:ro"
    ulimits:
      nofile:
        soft: 128
        hard: 128
~~~

worker_connections là 32 để tạo ngưỡng thấp dễ quan sát. nofile 128 được đặt cao hơn để lab chủ yếu chạm connection slots trước.

### 13.4. Khởi động và kiểm tra

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
curl -i http://127.0.0.1:18080/healthz
curl -i http://127.0.0.1:18080/nginx_status
~~~

Ghi lại trạng thái ban đầu và đọc log:

~~~bash
docker logs --tail=50 nginx-resource-lab
~~~

### 13.5. Tạo script giữ nhiều kết nối

Tạo file hold_connections.py:

~~~python
import socket
import time

HOST = "127.0.0.1"
PORT = 18080
COUNT = 80
HOLD_SECONDS = 15

sockets = []

for index in range(COUNT):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(3)

    try:
        sock.connect((HOST, PORT))
        sock.sendall(
            b"GET / HTTP/1.1\r\n"
            b"Host: localhost\r\n"
            b"X-Hold: "
        )
        sockets.append(sock)
    except OSError as error:
        print("connection", index, "failed:", error)
        sock.close()

print("opened sockets:", len(sockets))
print("holding connections for", HOLD_SECONDS, "seconds")
time.sleep(HOLD_SECONDS)

for sock in sockets:
    sock.close()

print("closed all sockets")
~~~

Script gửi một phần request header rồi giữ socket mở. Nginx phải giữ connection trong trạng thái đang đọc header cho tới khi client hoàn tất hoặc timeout. Chạy trong terminal host:

~~~bash
python3 hold_connections.py
~~~

Trên Windows có thể dùng:

~~~powershell
py -3 hold_connections.py
~~~

Trong thời gian script chạy, worker có thể chạm 32 connection slots. Một số connect() có thể hoàn tất ở TCP backlog trước khi Nginx accept; số socket phía client không đồng nghĩa số connection Nginx đã accept. Hãy đối chiếu status và error log sau khi giải phóng một vài socket hoặc sau khi script kết thúc.

### 13.6. Quan sát và xác nhận

Trong một terminal khác:

~~~bash
docker logs --tail=100 nginx-resource-lab
~~~

Tìm thông báo worker_connections are not enough. Nếu có thể gửi thêm request status khi worker đã đầy, request đó có thể bị trì hoãn hoặc thất bại vì cũng cần connection slot. Chờ script đóng sockets rồi kiểm tra:

~~~bash
curl -i http://127.0.0.1:18080/nginx_status
curl -i http://127.0.0.1:18080/healthz
~~~

Đọc số Active connections và so với thời điểm bình thường. Số liệu sẽ giảm sau khi client đóng sockets.

### 13.7. Tăng capacity có kiểm soát

Sửa nginx.conf:

~~~nginx
worker_processes 1;
worker_rlimit_nofile 128;
pid /tmp/nginx.pid;
error_log stderr notice;

events {
    worker_connections 128;
}
~~~

Kiểm tra và reload:

~~~bash
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

Chạy lại script. Với 80 sockets và FD limit 128, Nginx có thêm connection slots để accept chúng, nhưng kết quả còn phụ thuộc FD overhead và runtime. Quan sát error log, status và process FD count để xác minh.

### 13.8. Thử nghiệm FD limit thấp hơn

Để thấy khác biệt giữa worker_connections và file descriptor limit, có thể làm một thử nghiệm riêng trong lab:

- Giữ worker_connections ở mức 128.
- Giảm worker_rlimit_nofile và Compose ulimits nofile xuống một giá trị thấp hơn, ví dụ 48.
- Recreate container để runtime limit mới được áp dụng.
- Chạy lại script và đọc log.

Worker có thể gặp EMFILE trước khi sử dụng hết 128 connection slots vì còn cần FD cho listener, log và các file khác. Giá trị 48 chỉ để minh họa, có thể cần điều chỉnh theo image/runtime để Nginx khởi động được.

Không áp dụng giới hạn thấp này vào production. Mục đích là quan sát hai lớp giới hạn độc lập.

### 13.9. Dọn dẹp

~~~bash
docker compose down
~~~

Đóng script nếu còn chạy và chỉ xóa thư mục lab sau khi đã xác nhận không còn container nào sử dụng file cấu hình của lab.

## 14. Checklist xử lý sự cố cạn tài nguyên

### Connection và FD

1. Xác nhận worker_connections và worker_processes thực tế bằng nginx -T.
2. Tìm worker_connections are not enough trong error log.
3. Đọc FD count và Max open files của từng worker.
4. Kiểm tra worker_rlimit_nofile và systemd/container ulimit.
5. Kiểm tra file-nr/file-max nếu nghi ENFILE.
6. Phân biệt client connections và upstream connections.
7. Xác định WebSocket, keepalive, long polling hoặc request chậm giữ connection.
8. Chỉ tăng giới hạn sau khi tính capacity và kiểm tra backend.

### Memory

9. Kiểm tra OOMKilled, exit code, restart và kernel events.
10. Đo cgroup memory usage so với limit.
11. So sánh memory với connection count, buffer, cache và traffic.
12. Kiểm tra sidecar và process khác cùng pod/container.
13. Tìm leak hoặc cache tăng không giới hạn trước khi tăng memory limit.

### Temporary storage

14. Xác định client_body_temp_path, proxy_temp_path và cache path.
15. Kiểm tra df -h và df -i trên đúng filesystem.
16. Kiểm tra volume quota, ephemeral storage và quyền ghi.
17. Tìm temporary file lớn hoặc retention không hoạt động.
18. Không xóa file đang dùng tùy tiện.

### Sau khắc phục

19. Chạy nginx -t và reload/recreate đúng service.
20. Kiểm tra /proc/PID/limits và cấu hình runtime sau thay đổi.
21. Test connection dưới tải có kiểm soát.
22. Theo dõi error log, FD, memory, disk và upstream.
23. Xác nhận request errors giảm và có đủ headroom.
24. Ghi lại capacity baseline và runbook để phát hiện sớm lần sau.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** worker_connections giới hạn điều gì?

**Câu 2.** Vì sao worker_processes nhân worker_connections không phải số client proxy tối đa?

**Câu 3.** Một request reverse proxy thường sử dụng những connection nào?

**Câu 4.** Vì sao HTTP/2 multiplexing làm connection count khác request concurrency?

**Câu 5.** worker_connections có phải giới hạn RPS không?

**Câu 6.** worker_rlimit_nofile dùng để làm gì?

**Câu 7.** EMFILE và ENFILE khác nhau thế nào?

**Câu 8.** ENOSPC có thể do hết những loại tài nguyên filesystem nào?

**Câu 9.** Vì sao ulimit -n trong shell chưa chắc là giới hạn của Nginx?

**Câu 10.** stub_status cung cấp những số liệu nào?

**Câu 11.** Vì sao stub_status active connections không đủ để tính worker_connections utilization chính xác?

**Câu 12.** upstream_status giúp điều tra điều gì khi Nginx trả 502/503?

**Câu 13.** Vì sao worker_connections cao không đồng nghĩa memory đã được cấp sẵn?

**Câu 14.** OOMKilled và exit code 137 có luôn đồng nghĩa với nhau không?

**Câu 15.** Những file cgroup v2 nào giúp kiểm tra memory usage và OOM events?

**Câu 16.** client_body_temp_path và proxy_temp_path phục vụ mục đích gì?

**Câu 17.** Vì sao phải kiểm tra df -i cùng df -h?

**Câu 18.** Vì sao tăng client_body_buffer_size không giải quyết lỗi disk full?

**Câu 19.** LimitNOFILE của systemd có thể kiểm tra bằng lệnh nào?

**Câu 20.** Vì sao container ulimits và worker_rlimit_nofile phải tương thích?

**Câu 21.** Kubernetes có field ulimit nofile chuẩn cho từng Pod không?

**Câu 22.** Khi nào nên xem xét tăng fs.file-max?

**Câu 23.** Vì sao giảm keepalive_timeout quá thấp có thể gây tác dụng ngược?

**Câu 24.** Những metric nào nên đưa vào dashboard capacity?

**Câu 25.** Vì sao cần test sau khi tăng worker_connections?

### Đáp án tham khảo

1. Số connection đồng thời tối đa mà mỗi worker process có thể mở.
2. Vì reverse proxy còn dùng upstream sockets, FD limit và các tài nguyên khác.
3. Client-to-Nginx và Nginx-to-upstream.
4. Nhiều HTTP/2 streams có thể chia sẻ một TCP connection.
5. Không; nó là giới hạn connection đồng thời.
6. Đặt RLIMIT_NOFILE cho worker process trong giới hạn hệ điều hành cho phép.
7. EMFILE là hết FD của process; ENFILE là hết file handles toàn hệ thống.
8. Hết block, inode hoặc quota.
9. Service manager/container runtime có thể cấp RLIMIT khác shell.
10. Active connections, accepts, handled, requests, reading, writing và waiting.
11. stub_status không cho biết đầy đủ upstream sockets hoặc FD theo worker.
12. Phân biệt upstream đã trả status hay Nginx tự tạo lỗi trước khi proxy.
13. Memory dùng theo workload, buffer, request, TLS, cache và module.
14. Không; 137 là SIGKILL, cần kiểm tra trạng thái OOM và kernel/runtime events.
15. memory.current, memory.max và memory.events.
16. Lưu request body và proxy response tạm.
17. Filesystem có thể còn byte nhưng hết inode.
18. Buffer không tạo thêm dung lượng filesystem.
19. systemctl show nginx --property=LimitNOFILE.
20. Worker không thể vượt hard limit của container/process.
21. Không có field chuẩn trực tiếp trong Pod API; cần kiểm tra runtime/node/process limit.
22. Khi đã xác nhận system-wide file handle exhaustion.
23. Nó làm tăng reconnect và TLS handshake, gây thêm CPU/network overhead.
24. Connections, FD usage, file-max, memory, disk/inode, OOM/restarts và upstream latency.
25. Để xác nhận capacity thực tế và phát hiện bottleneck mới ở FD, memory, disk hoặc backend.

## 16. Tài liệu tham khảo

- [Nginx Core Module — worker_connections](https://nginx.org/en/docs/ngx_core_module.html#worker_connections) — giới hạn connection của mỗi worker.
- [Nginx Core Module — worker_rlimit_nofile](https://nginx.org/en/docs/ngx_core_module.html#worker_rlimit_nofile) — giới hạn file descriptor cho worker.
- [Nginx HTTP stub_status module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html) — connection counters và trạng thái client.
- [Nginx HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — request body buffers, timeout và temporary path.
- [Nginx Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — request/response buffering và proxy temporary files.
- [Linux proc filesystem](https://docs.kernel.org/filesystems/proc.html) — thông tin process và giới hạn trong /proc.
- [Linux kernel sysctl — fs.file-max](https://docs.kernel.org/admin-guide/sysctl/fs.html) — giới hạn file handles toàn hệ thống.
- [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html) — LimitNOFILE và giới hạn process.
- [Docker Compose services — ulimits](https://docs.docker.com/reference/compose-file/services/#ulimits) — cấu hình giới hạn tài nguyên process trong container.
- [Kubernetes resource management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — memory và ephemeral storage requests/limits.

**Kết luận:** Khi Nginx cạn tài nguyên, cần xác định đúng lớp giới hạn: worker connection slots, file descriptor của process/toàn kernel, memory cgroup hoặc filesystem bytes/inode. Dùng error log, stub_status, /proc, runtime metrics và filesystem tools để đo trước khi thay đổi. Tăng giới hạn phải đồng bộ với systemd/container runtime và khả năng của backend; sau đó kiểm thử dưới tải và theo dõi headroom để tránh chuyển bottleneck sang tài nguyên khác.






