# worker_connections, worker_rlimit_nofile và giới hạn tệp mở của hệ điều hành

## 1. Vì sao giới hạn kết nối và tệp mở quan trọng?

Nginx có thể phục vụ nhiều client đồng thời nhờ mô hình worker event-driven. Mỗi worker xử lý nhiều kết nối trong một event loop, nhưng số kết nối không vô hạn. Hệ thống phải cấp đủ tài nguyên cho socket client, socket upstream, file đang mở, log, cache và các tài nguyên khác.

Ba cấu hình/giới hạn thường bị nhầm lẫn:

- **worker_connections** đặt số kết nối tối đa mà mỗi worker process có thể xử lý đồng thời.
- **worker_rlimit_nofile** yêu cầu nâng giới hạn số file descriptor (FD) mà mỗi worker có thể mở.
- Giới hạn của hệ điều hành, service manager hoặc container quyết định worker thực sự được phép mở bao nhiêu FD.

Nếu tăng worker_connections nhưng giới hạn FD của worker vẫn thấp, Nginx không thể tận dụng cấu hình mới. Nếu tăng giới hạn FD mà worker_connections vẫn thấp, trần kết nối do Nginx đặt vẫn không đổi.

```mermaid
flowchart TD
    C["Client connections"]
    N["Nginx worker processes"]
    W["worker_connections<br/>per worker"]
    R["worker_rlimit_nofile<br/>RLIMIT_NOFILE"]
    O["OS / service manager limits<br/>soft + hard NOFILE"]
    F["Available file descriptors"]
    U["Upstream sockets, files,<br/>logs, cache and other FDs"]
    C --> N
    N --> W
    N --> R
    R --> O
    O --> F
    W --> F
    U --> F
```

Bài thuộc chương **Hiệu năng** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập:**

- Phân biệt connection, request và file descriptor.
- Xác định đúng context và phạm vi của worker_connections và worker_rlimit_nofile.
- Ước lượng trần kết nối từ số worker và giới hạn mỗi worker.
- Hiểu vì sao reverse proxy thường tiêu thụ nhiều hơn một connection cho một phiên client.
- Kiểm tra giới hạn soft/hard do OS, systemd hoặc container cấp.
- Tăng giới hạn có kiểm soát, xác minh worker mới và chẩn đoán lỗi cạn FD.

## 2. Connection, request và file descriptor là ba khái niệm khác nhau

**Connection** là một kết nối mà Nginx quản lý, thường là socket TCP giữa Nginx và một peer. **Request** là một đơn vị trao đổi ở tầng ứng dụng, ví dụ một HTTP request. **File descriptor** là số nguyên mà process dùng để tham chiếu socket, file, pipe hoặc tài nguyên mở khác trên hệ điều hành Unix-like.

Ba khái niệm này liên quan nhưng không đồng nhất:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Client connection | Browser mở TCP tới Nginx | Một socket client do worker xử lý |
| Upstream connection | Nginx mở TCP tới ứng dụng | Một socket khác, riêng với socket client |
| HTTP request | GET /products | Một thao tác HTTP được gửi trên connection |
| HTTP/2 stream | Một stream bên trong HTTP/2 connection | Nhiều request có thể dùng chung một client connection |
| File descriptor | FD 12 của worker | Handle process dùng để tham chiếu socket/file |

Một HTTP/1.1 keepalive connection có thể phục vụ nhiều request tuần tự. Một HTTP/2 connection có thể mang nhiều stream/request đồng thời. Do đó, không thể lấy số request/giây hoặc số HTTP request đang xử lý để thay thế trực tiếp cho số connection.

Một FD cũng không nhất thiết là socket. Worker còn mở log file, file nội dung tĩnh, cache file, file tạm, UNIX socket, pipe và các tài nguyên khác. Vì vậy số FD có thể lớn hơn số connection Nginx đang quản lý.

### Nginx worker dùng connection như thế nào?

Nginx dùng cấu trúc connection nội bộ để theo dõi socket và trạng thái I/O. Directive worker_connections giới hạn số connection mà một worker có thể mở đồng thời. Directive này bao gồm **cả client connection lẫn connection tới upstream**, không chỉ socket từ browser.

Ví dụ một request reverse proxy đang hoạt động có thể cần:

1. Một connection client → Nginx.
2. Một connection Nginx → upstream.

Nếu hai socket được worker đó quản lý cùng lúc, chúng đều chiếm slot trong giới hạn connection của worker.

## 3. worker_processes và worker_connections

worker_processes nằm ở main context và xác định số worker process. Có thể đặt một con số cố định hoặc dùng auto để Nginx chọn theo số CPU khả dụng.

worker_connections nằm trong events context và đặt giới hạn connection trên mỗi worker.

Ví dụ:

```nginx
worker_processes auto;

events {
    worker_connections 4096;
}
```

Nếu Nginx tạo 4 worker và mỗi worker có worker_connections 4096, tổng trần lý thuyết là:

\[
4 \times 4096 = 16384
\]

Đây là tổng số connection Nginx có thể quản lý theo giới hạn cấu hình worker, chưa phải số client reverse proxy đồng thời chắc chắn đạt được. Còn phải xét FD limit, connection tới upstream, file đang mở, tài nguyên kernel, RAM và kiểu traffic.

### Ví dụ reverse proxy cần hai connection

Giả sử có 4 worker, mỗi worker được cấu hình 4096 connection. Trong tình huống đơn giản, mỗi phiên proxy đang hoạt động giữ một socket client và một socket upstream:

\[
\frac{4 \times 4096}{2} \approx 8192
\]

Khoảng 8192 phiên proxy đồng thời là một **ước lượng lý thuyết thô**, nếu mỗi phiên chiếm đúng hai connection và không có overhead khác. Thực tế có thể thấp hơn do file descriptor bổ sung, upstream keepalive idle, listener, cache, log, WebSocket, kết nối quản trị và giới hạn tài nguyên khác.

Đối với static content, một client connection có thể không cần upstream socket. Với HTTP/2, một client connection có thể mang nhiều stream, trong khi số upstream connection phụ thuộc concurrency, upstream keepalive và cách ứng dụng xử lý. Vì thế không dùng phép chia hai như một công thức capacity chính xác cho mọi workload.

### Mặc định và giới hạn thực tế

Giá trị mặc định của worker_connections trong Nginx là 512. Giá trị được chọn phải phù hợp với:

- Số worker thực tế.
- Số connection client và upstream trên mỗi worker.
- Giới hạn FD mà worker thực sự nhận được.
- Bộ nhớ dành cho connection và buffer.
- Số socket idle/keepalive và connection dài hạn.
- Khả năng chịu tải của backend và hệ điều hành.

Tăng worker_connections chỉ làm tăng giới hạn cấu hình. Nó không tự tạo thêm RAM, FD, CPU hoặc năng lực xử lý cho backend.

## 4. worker_rlimit_nofile: giới hạn FD của worker

Trên Linux và các hệ điều hành Unix-like, process dùng file descriptor để truy cập socket và file đang mở. Giới hạn số FD của process được quản lý bằng resource limit RLIMIT_NOFILE, gồm soft limit và hard limit.

Directive Nginx:

```nginx
worker_rlimit_nofile 65535;
```

- Khai báo trong **main context**, không đặt trong events, http hoặc server.
- Yêu cầu Nginx đặt giới hạn số file descriptor cho worker process.
- Không làm thay đổi worker_connections; hai giới hạn phải được cân đối riêng.
- Giá trị thực tế bị giới hạn bởi hard limit mà process có quyền sử dụng và trần kernel. Nếu worker không có quyền nâng hard limit, giá trị worker_rlimit_nofile không thể vượt hard limit được cấp từ service/container.

Ví dụ cấu hình đầy đủ:

```nginx
worker_processes auto;
worker_rlimit_nofile 65535;

events {
    worker_connections 8192;
}
```

Với mỗi worker, số connection tối đa không thể vượt giới hạn worker_connections; số FD có thể mở cũng không thể vượt giới hạn RLIMIT_NOFILE. Một worker còn phải dùng FD cho listener, log, file tĩnh, cache, upstream socket và các tài nguyên khác.

Do đó, không đặt worker_rlimit_nofile bằng đúng worker_connections rồi cho rằng đủ. Cần có khoảng dự phòng cho FD không thuộc connection slot và theo dõi workload thật.

### Worker mới mới nhận giới hạn mới

worker_rlimit_nofile được thiết kế để thay đổi RLIMIT_NOFILE của worker mà không cần restart master process. Sau khi kiểm tra cấu hình, reload Nginx để tạo worker mới áp dụng giá trị; thay đổi giới hạn do service manager cấp thường cần restart service để master process nhận limit mới.

Luôn kiểm tra giới hạn của **PID worker đang chạy**, không chỉ nhìn dòng cấu hình. Cấu hình có thể hợp lệ nhưng process đang phục vụ traffic vẫn mang limit cũ nếu chưa được tạo lại.

## 5. Soft limit, hard limit và giới hạn hệ điều hành

Trên Linux, mỗi process có hai giá trị RLIMIT_NOFILE:

- **Soft limit:** giới hạn hiện tại process phải tuân thủ khi mở FD.
- **Hard limit:** trần mà process có thể tự nâng soft limit tới nếu có quyền phù hợp.

Một process không đặc quyền thường không thể tự nâng hard limit. Nếu Nginx yêu cầu worker_rlimit_nofile 65535 nhưng master process chỉ được cấp hard limit 4096 và không có quyền CAP_SYS_RESOURCE, worker không thể đạt 65535 chỉ nhờ directive.

Ngoài per-process limit còn có giới hạn toàn hệ thống:

| Giới hạn | Phạm vi | Cách kiểm tra trên Linux |
| --- | --- | --- |
| RLIMIT_NOFILE soft/hard | Từng process | /proc/<pid>/limits, prlimit |
| fs.nr_open | Trần cấu hình NOFILE per-process mà kernel cho phép | sysctl fs.nr_open |
| fs.file-max | Số file handle tối đa toàn hệ thống | sysctl fs.file-max |
| File handles đang dùng | Toàn hệ thống | /proc/sys/fs/file-nr |
| systemd LimitNOFILE | Giới hạn process do service unit cấp | systemctl show nginx -p LimitNOFILE |

fs.file-max không phải giá trị thay thế cho RLIMIT_NOFILE. Một worker có thể chạm soft/hard NOFILE dù toàn hệ thống vẫn còn file handle; ngược lại, toàn hệ thống có thể cạn file handle dù một process chưa chạm giới hạn riêng.

### Vì sao ulimit -n trong terminal có thể không thay đổi Nginx?

ulimit -n hiển thị hoặc điều chỉnh giới hạn của shell hiện tại và process con mà shell tạo ra. Nginx chạy dưới systemd, container runtime hoặc supervisor khác có thể nhận một bộ giới hạn riêng.

Chạy ulimit -n trong terminal không tự thay đổi giới hạn của service Nginx đang chạy. Hãy kiểm tra đúng PID và service manager tạo process đó.

## 6. Giới hạn do systemd cấp cho Nginx

Trên Linux dùng systemd, service unit có thể giới hạn số FD bằng LimitNOFILE. Cấu hình override nên dùng drop-in thay vì chỉnh trực tiếp unit file của package.

Xem giá trị đang áp dụng:

```bash
systemctl show nginx -p LimitNOFILE
systemctl cat nginx
```

Tạo override:

```bash
sudo systemctl edit nginx
```

Nội dung drop-in:

```ini
[Service]
LimitNOFILE=65535
```

Sau đó nạp lại cấu hình systemd và khởi động lại service để master process nhận limit mới:

```bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
```

LimitNOFILE=65535 đặt soft và hard limit cùng giá trị theo cú pháp systemd. Hãy kiểm tra kết quả trên PID worker sau restart. Nếu Nginx chạy bằng unit có tên khác, container hoặc supervisor riêng, cần chỉnh đúng service quản lý process thực tế.

systemd lưu ý các file descriptor có số lớn hơn 1023 không dùng được với event mechanism select(2) trên Linux. Nginx Linux thông thường dùng epoll; nếu tăng NOFILE vượt 1024, hãy xác nhận Nginx đang dùng event method phù hợp và không ép cấu hình sang select.

### Thứ tự phối hợp cấu hình

Ví dụ:

1. systemd cấp LimitNOFILE=65535.
2. Nginx main context khai worker_rlimit_nofile 65535.
3. events context khai worker_connections 8192.
4. Worker mới được tạo và kiểm tra /proc/<worker-pid>/limits.

Trong triển khai có systemd/container, hãy cấp hard limit đủ cao ở service/runtime layer và đặt worker_rlimit_nofile không vượt giá trị đó. Chỉ dựa vào khả năng nâng hard limit ở runtime khi đã xác nhận quyền CAP_SYS_RESOURCE và chính sách của service.

## 7. Giới hạn FD khi Nginx chạy trong container

Nếu Nginx chạy trong Docker hoặc container runtime, giới hạn FD có thể được đặt khi tạo container. Giá trị trong shell host không nhất thiết là giá trị bên trong container.

Với Docker, có thể đặt nofile bằng tham số runtime:

```bash
docker run --ulimit nofile=65535:65535 nginx:stable
```

Nếu dùng Docker Compose, cấu hình tương ứng có dạng:

```yaml
services:
  nginx:
    image: nginx:stable
    ulimits:
      nofile:
        soft: 65535
        hard: 65535
```

Cấu hình thực tế cần giữ nguyên các port, volume, network và command hiện có của service. Không thay toàn bộ deployment chỉ để thêm ulimit.

Sau khi tạo container, kiểm tra từ bên trong:

```bash
docker exec <container-name> sh -c 'ulimit -Sn; ulimit -Hn'
```

Và kiểm tra giới hạn của worker PID trong container nếu image có shell/proc filesystem phù hợp. Trong Kubernetes, cách cấu hình phụ thuộc container runtime và nền tảng node; không giả định ulimit trong manifest Pod là một trường chuẩn có thể dùng ở mọi cluster. Hãy kiểm tra runtime/node policy và limit thực tế của process.

## 8. worker_connections không phải giới hạn toàn bộ hệ thống

Giới hạn kết nối hiệu lực là kết quả của nhiều ràng buộc. Có thể mô tả khái quát:

\[
C_{\text{effective}} \leq
\min(C_{\text{Nginx}}, C_{\text{FD}}, C_{\text{OS}}, C_{\text{memory}}, C_{\text{network}})
\]

Trong đó:

- \(C_{\text{Nginx}}\): tổng slot connection theo số worker và worker_connections.
- \(C_{\text{FD}}\): khả năng cấp file descriptor cho từng worker.
- \(C_{\text{OS}}\): giới hạn file handle và tài nguyên hệ thống.
- \(C_{\text{memory}}\): RAM cho connection, buffer, request và cache.
- \(C_{\text{network}}\): giới hạn socket/network stack và năng lực backend.

Đây là mô hình tư duy để tìm bottleneck, không phải một công thức kernel chính xác. Các giới hạn áp dụng ở phạm vi khác nhau và một số tài nguyên không thể quy đổi trực tiếp thành số connection.

### Backlog không thay thế worker_connections

listen backlog và các thiết lập như net.core.somaxconn liên quan hàng đợi kết nối chờ accept ở kernel. Chúng ảnh hưởng khả năng hấp thụ burst khi client mới kết nối, nhưng không tăng số connection đang được worker xử lý.

Tương tự, worker_connections không tăng giới hạn số file handle toàn hệ thống, không tăng listen backlog và không làm backend xử lý nhanh hơn.

## 9. Tính thử giới hạn connection và FD

Giả sử một máy có:

- worker_processes 4;
- worker_connections 8192;
- worker_rlimit_nofile 65535;
- systemd LimitNOFILE=65535.

Trần slot connection do Nginx cấu hình:

\[
4 \times 8192 = 32768 \text{ connections}
\]

Nếu workload là reverse proxy và mỗi phiên đang hoạt động cần một socket client cùng một socket upstream, ước lượng đơn giản:

\[
32768 / 2 = 16384 \text{ phiên proxy}
\]

Con số 16384 chưa phải capacity đã được kiểm chứng. Cần trừ phần tài nguyên dùng cho listener, upstream keepalive idle, file tĩnh, cache, log và các kết nối khác; đồng thời xem HTTP/2 multiplexing, WebSocket và mô hình upstream.

### Dự phòng FD

Nếu worker có 8192 connection slot nhưng RLIMIT_NOFILE là 8192, worker có thể không còn đủ FD cho log, file tĩnh hoặc tài nguyên bổ sung. Cấu hình thực tế thường cần RLIMIT_NOFILE lớn hơn worker_connections.

Không có một hệ số dự phòng đúng cho mọi hệ thống. Hãy đo số FD sử dụng ở tải bình thường và tải đỉnh, sau đó đặt giới hạn đủ headroom. Kiểm tra cả số FD đang dùng và số connection đang mở.

## 10. Kiểm tra giới hạn và mức sử dụng thực tế trên Linux

### Xem giới hạn NOFILE của worker

Tìm PID worker:

```bash
ps -eo pid,ppid,comm,args | grep '[n]ginx: worker process'
```

Đọc giới hạn của PID cụ thể:

```bash
cat /proc/<worker-pid>/limits
```

Tìm dòng Max open files. Dòng đó thể hiện soft limit và hard limit của chính worker. Có thể dùng prlimit nếu hệ thống cài công cụ này:

```bash
prlimit --pid <worker-pid> --nofile
```

### Đếm FD của worker

```bash
ls /proc/<worker-pid>/fd | wc -l
```

Đây là số FD hiện đang mở tại thời điểm đọc. Nó có thể thay đổi liên tục khi traffic tăng/giảm; không đồng nghĩa với số slot worker_connections đang dùng vì worker có thể có FD không phải connection slot.

Để xem một phần FD đang mở:

```bash
ls -l /proc/<worker-pid>/fd
```

Output có thể chứa đường dẫn nội bộ và thông tin nhạy cảm. Chỉ chia sẻ đã lọc khi cần hỗ trợ chẩn đoán.

### Xem giới hạn toàn hệ thống

```bash
sysctl fs.file-max
sysctl fs.nr_open
cat /proc/sys/fs/file-nr
```

file-nr thường hiển thị số file handle đã cấp phát, số handle được giải phóng nhưng chưa thu hồi theo cách kernel báo cáo và giới hạn tối đa. Cách diễn giải chi tiết có thể khác theo kernel version; dùng để quan sát áp lực file handle toàn hệ thống, không thay thế kiểm tra per-process.

### Xem giới hạn service systemd

```bash
systemctl show nginx -p LimitNOFILE
```

Đối chiếu ba lớp: cấu hình Nginx, limit do service manager cấp và limit thực tế của worker. Nếu ba lớp không khớp, hãy xử lý lớp giới hạn thấp nhất trước.

## 11. Dấu hiệu worker đã chạm giới hạn

Một số thông báo thường gặp trong error log:

| Thông báo | Ý nghĩa thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| worker_connections are not enough | Worker đã hết slot connection theo cấu hình hoặc không còn capacity connection khả dụng | Kiểm tra worker_connections, số worker và số connection client/upstream |
| accept4() failed (24: Too many open files) | Worker không thể mở thêm FD do chạm giới hạn process (EMFILE) | Kiểm tra /proc/PID/limits, worker_rlimit_nofile và LimitNOFILE |
| socket() failed (24: Too many open files) | Worker không thể tạo socket mới vì hết FD process | Kiểm tra FD đang dùng, upstream connections, log và file mở |
| accept4() failed (23: Too many open files in system) | Hệ thống cạn file handle (ENFILE) | Kiểm tra fs.file-max và /proc/sys/fs/file-nr |
| open() ... failed (24: Too many open files) | Worker không thể mở file do giới hạn FD process | Kiểm tra static files, cache, temp files và RLIMIT_NOFILE |
| Connection refused/timeout ở upstream | Backend hoặc đường mạng có thể lỗi; chưa đủ bằng chứng rằng worker hết FD | Kiểm tra backend, upstream log, network và error log Nginx |

Phân biệt hai lỗi Linux thường gặp:

- **EMFILE (errno 24):** process hiện tại đã đạt giới hạn file descriptor của chính nó.
- **ENFILE (errno 23):** kernel đã đạt giới hạn file handle toàn hệ thống.

Tăng worker_rlimit_nofile không sửa được ENFILE nếu fs.file-max đã cạn. Tăng fs.file-max cũng không sửa được EMFILE nếu soft/hard NOFILE của worker vẫn thấp.

### Vì sao worker_connections are not enough không nhất thiết là EMFILE?

Nginx có thể chạm trần connection slot đã cấu hình dù worker vẫn còn FD trống. Ngược lại, worker có thể hết FD trước khi dùng hết worker_connections vì FD còn được dùng cho file, log, cache và tài nguyên khác. Kiểm tra cả log lẫn giới hạn process; đừng chỉ tăng một giá trị rồi kết luận đã sửa.

## 12. Lab: cấu hình và xác minh giới hạn FD của Nginx

Lab dưới đây dành cho Linux có systemd. Dùng máy thử nghiệm hoặc cửa sổ bảo trì nếu service đang phục vụ traffic. Ví dụ đặt giới hạn 65535 và worker_connections 4096 để quan sát cách các lớp phối hợp; đây không phải con số tối ưu cho mọi máy.

### Bước 1 — ghi nhận trạng thái ban đầu

Kiểm tra cấu hình Nginx và service limit:

```bash
sudo nginx -t
sudo nginx -T
systemctl show nginx -p LimitNOFILE
```

Tìm worker PID và đọc giới hạn:

```bash
ps -eo pid,ppid,comm,args | grep '[n]ginx: worker process'
cat /proc/<worker-pid>/limits
ls /proc/<worker-pid>/fd | wc -l
```

Ghi lại soft/hard Max open files và số FD hiện đang mở. Thay <worker-pid> bằng PID worker thực tế; không dùng PID master thay cho worker khi đánh giá limit worker.

### Bước 2 — cập nhật cấu hình Nginx

Trong main context của file cấu hình chính, đặt:

```nginx
worker_processes auto;
worker_rlimit_nofile 65535;
```

Trong events context, đặt:

```nginx
events {
    worker_connections 4096;
}
```

Nếu cấu hình hiện có worker_processes hoặc events, hãy sửa đúng directive trong khối hiện tại; không tạo thêm một events block. Không ghi đè các thiết lập khác của Nginx.

### Bước 3 — đặt LimitNOFILE cho service systemd

Tạo drop-in:

```bash
sudo systemctl edit nginx
```

Thêm:

```ini
[Service]
LimitNOFILE=65535
```

Nạp systemd config và restart service để master process nhận limit:

```bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
```

Nếu service không tên nginx, thay bằng unit thực tế. Chỉ thực hiện restart khi đã có kế hoạch vận hành phù hợp; reload/restart Nginx có thể thay worker đang phục vụ kết nối.

### Bước 4 — xác minh worker mới

Kiểm tra cấu hình và process:

```bash
sudo nginx -t
systemctl show nginx -p LimitNOFILE
ps -eo pid,ppid,comm,args | grep '[n]ginx: worker process'
```

Đọc lại giới hạn từ PID worker mới:

```bash
cat /proc/<new-worker-pid>/limits
ls /proc/<new-worker-pid>/fd | wc -l
```

Kết quả mong đợi là Max open files có soft/hard limit phù hợp với cấu hình, ví dụ 65535. Nếu vẫn là giá trị cũ, kiểm tra service unit, drop-in, hard limit của master, container runtime và PID worker có thực sự mới hay chưa.

### Bước 5 — quan sát khi có tải

Tạo traffic thử nghiệm tới một endpoint phù hợp và theo dõi số FD của worker qua nhiều thời điểm:

```bash
watch -n 1 'for p in $(pgrep nginx); do printf "%s " "$p"; ls /proc/$p/fd 2>/dev/null | wc -l; done'
```

Lệnh này đếm FD của các process Nginx tìm được, gồm master và worker; đối chiếu PID với lệnh ps để nhận diện worker. Nó không đo trực tiếp số connection slot. Để quan sát socket TCP, dùng:

```bash
ss -tan
```

So sánh số FD và socket với error log, CPU, RAM và upstream latency. Dừng traffic thử nghiệm trước khi gây áp lực lên service đang dùng chung.

**Kết thúc lab:** lưu lại cấu hình vận hành mong muốn; nếu đây chỉ là thử nghiệm, khôi phục giá trị cũ trong Nginx và systemd drop-in, chạy nginx -t rồi restart/reload theo thay đổi. Không để giới hạn thử nghiệm làm cấu hình production mà chưa đánh giá tải và tài nguyên.

## 13. Quy trình chọn giới hạn và tối ưu có kiểm soát

1. **Đo trước:** xác định số worker, số FD mỗi worker, connection client/upstream, số socket idle và error log ở tải thường và tải đỉnh.
2. **Ước lượng:** dùng worker_processes × worker_connections làm trần slot cấu hình; điều chỉnh ước lượng cho proxy connections và loại traffic.
3. **Đối chiếu FD:** đặt worker_rlimit_nofile đủ cao hơn số connection dự kiến để còn chỗ cho log, file và cache.
4. **Đối chiếu hard limit:** bảo đảm systemd/container cấp soft/hard NOFILE đủ lớn và kernel cho phép giá trị đó.
5. **Đối chiếu toàn hệ thống:** kiểm tra fs.file-max, memory, socket state, backlog và năng lực backend.
6. **Thay đổi từng lớp:** cập nhật Nginx và service manager theo đúng context, validate trước khi restart/reload.
7. **Xác minh:** đọc /proc/PID/limits, đếm FD, theo dõi error log và chạy tải thử có giới hạn.
8. **Giữ headroom:** không vận hành sát trần; dự phòng cho burst, log rotation, deploy, cache fill và kết nối upstream idle.

Không chọn 65535 hoặc một con số lớn chỉ vì ví dụ trên mạng dùng giá trị đó. Giá trị hợp lý phụ thuộc số worker, workload, memory, file handles toàn hệ thống và mức tải backend có thể phục vụ.

## 14. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1.** worker_connections 2048 được cấu hình cho mỗi worker hay cho toàn bộ Nginx?

*Gợi ý:* Cho mỗi worker process. Tổng trần slot cấu hình là số worker nhân worker_connections.

**Bài 2.** Vì sao một phiên reverse proxy có thể tiêu thụ hai connection?

*Gợi ý:* Có socket client → Nginx và socket Nginx → upstream. Cả hai đều do worker quản lý khi phiên proxy hoạt động.

**Bài 3.** worker_connections 8192 có nghĩa worker có thể mở tối đa 8192 file bất kỳ không?

*Gợi ý:* Không. Đây là giới hạn connection của Nginx. FD còn được dùng cho file, log, cache và tài nguyên khác; RLIMIT_NOFILE là giới hạn riêng.

**Bài 4.** worker_rlimit_nofile thuộc context nào?

*Gợi ý:* Main context, cùng cấp với worker_processes; không đặt trong events hoặc server.

**Bài 5.** Nếu worker_rlimit_nofile là 65535 nhưng systemd hard limit chỉ 4096, worker có thể đạt 65535 không?

*Gợi ý:* Không. Process không thể nâng vượt hard limit được cấp.

**Bài 6.** Vì sao ulimit -n trong terminal không nhất thiết thay đổi giới hạn Nginx chạy bằng systemd?

*Gợi ý:* Shell và systemd service là hai nhánh process có thể nhận resource limit khác nhau.

**Bài 7.** fs.file-max và RLIMIT_NOFILE khác nhau thế nào?

*Gợi ý:* fs.file-max là giới hạn file handle toàn hệ thống; RLIMIT_NOFILE là giới hạn FD trên từng process.

**Bài 8.** EMFILE và ENFILE chỉ điều gì?

*Gợi ý:* EMFILE là process cạn FD riêng; ENFILE là hệ thống cạn file handle.

**Bài 9.** worker_connections are not enough có nhất thiết là worker đã chạm RLIMIT_NOFILE không?

*Gợi ý:* Không. Có thể đã hết connection slot dù FD còn; cần kiểm tra cả hai lớp.

**Bài 10.** HTTP/2 có thể làm phép chia worker_connections cho hai trở thành công thức capacity chính xác không?

*Gợi ý:* Không. Nhiều stream dùng chung client connection, còn upstream connections phụ thuộc concurrency và kiến trúc proxy.

**Bài 11.** Sau khi sửa LimitNOFILE bằng systemctl edit, cần làm gì để master Nginx nhận limit mới?

*Gợi ý:* daemon-reload và restart service; sau đó kiểm tra PID worker mới.

**Bài 12.** Đếm /proc/PID/fd có cho biết chính xác worker_connections đang dùng bao nhiêu slot không?

*Gợi ý:* Không. Đây là số FD đang mở; có FD không phải connection slot và connection accounting của Nginx có thể khác.

## 15. Checklist triển khai và kết luận

- [ ] Xác định số worker thực tế và đặt worker_connections trong events context.
- [ ] Nhớ worker_connections là giới hạn trên mỗi worker, bao gồm client và upstream connections.
- [ ] Phân biệt connection với HTTP request, HTTP/2 stream và file descriptor.
- [ ] Ước lượng capacity reverse proxy có tính đến socket upstream và các FD khác.
- [ ] Đặt worker_rlimit_nofile trong main context và chừa headroom cho file/log/cache.
- [ ] Kiểm tra soft/hard RLIMIT_NOFILE của worker đang chạy.
- [ ] Đối chiếu LimitNOFILE do systemd hoặc container runtime cấp.
- [ ] Kiểm tra fs.nr_open, fs.file-max và áp lực file handle toàn hệ thống.
- [ ] Không dùng ulimit của shell làm bằng chứng cho giới hạn của service.
- [ ] Phân biệt EMFILE, ENFILE và worker_connections are not enough qua error log.
- [ ] Chạy nginx -t trước khi reload/restart; kiểm tra worker PID mới sau thay đổi.
- [ ] Theo dõi FD, socket, memory, CPU, upstream latency và giữ khoảng dự phòng khi tải tăng.

**Kết luận:** worker_connections giới hạn số connection Nginx quản lý đồng thời trên mỗi worker; worker_rlimit_nofile điều chỉnh giới hạn FD của worker; OS, systemd hoặc container runtime đặt trần soft/hard mà process không thể tự vượt qua. Reverse proxy thường dùng cả socket client và socket upstream, trong khi worker còn mở file, log và cache, nên tổng worker_connections không phải số client chắc chắn phục vụ được. Muốn chọn giới hạn đúng, hãy đo workload, đối chiếu connection slots với RLIMIT_NOFILE và giới hạn toàn hệ thống, sau đó xác minh trên PID worker mới. Tăng một con số riêng lẻ mà không kiểm tra các lớp còn lại không giải quyết được bottleneck.

### Tài liệu tham khảo chính thức

- [NGINX — Core functionality: worker_processes, worker_rlimit_nofile](https://nginx.org/en/docs/ngx_core_module.html): directive main context và giới hạn worker.
- [NGINX — Events module: worker_connections](https://nginx.org/en/docs/ngx_core_module.html#worker_connections): giới hạn connection trên mỗi worker.
- [Linux man-pages — getrlimit(2), setrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html): soft limit, hard limit và RLIMIT_NOFILE.
- [Linux kernel — /proc/sys/fs documentation](https://docs.kernel.org/admin-guide/sysctl/fs.html): fs.file-max và fs.nr_open.
- [systemd.exec — Resource limits](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): LimitNOFILE và resource limits của service.
- [Docker run — ulimit](https://docs.docker.com/reference/cli/docker/container/run/): cấu hình ulimit cho container.
- [Docker Compose — ulimits](https://docs.docker.com/reference/compose-file/services/#ulimits): khai báo soft/hard ulimit trong service.
