# Backlog, hàng đợi kết nối và giới hạn TCP của hệ điều hành

## 1. Vì sao cần hiểu backlog?

Khi Nginx nhận nhiều kết nối TCP trong một khoảng thời gian ngắn, kernel phải tiếp nhận gói tin, hoàn tất TCP handshake và giữ các kết nối đã hoàn tất cho tới khi tiến trình Nginx gọi `accept()`. Nếu tốc độ kết nối đến cao hơn tốc độ Nginx tiếp nhận, hàng đợi có thể đầy. Client khi đó có thể gặp timeout, retransmission, reset hoặc độ trễ tăng.

Hiện tượng này thường bị gọi chung là “backlog đầy”, nhưng TCP listener có nhiều hàng đợi với vai trò khác nhau. Ngoài ra, Nginx còn có giới hạn số connection và file descriptor ở mỗi worker. Chỉ tăng backlog mà không xử lý giới hạn worker hoặc năng lực backend có thể chỉ dời điểm nghẽn sang nơi khác.

Trong module **NETWORK_PROXY_NGINX**, việc hiểu backlog và giới hạn TCP của hệ điều hành giúp thiết kế listener, cân đối worker, xử lý burst traffic và tìm đúng điểm nghẽn giữa client, Nginx và upstream.

**Mục tiêu học tập:** sau bài này, người học có thể phân biệt SYN queue và accept queue, giải thích listen backlog, somaxconn và tcp_max_syn_backlog, cấu hình worker_connections/file descriptor hợp lý, đọc hàng đợi bằng ss, theo dõi listen overflow và xây dựng quy trình điều chỉnh có đo đạc.

## 2. Phân biệt các hàng đợi của TCP listener

Khi client mở kết nối TCP tới một cổng đang LISTEN, kernel xử lý handshake trước khi Nginx nhận socket qua accept(). Trên Linux, cần phân biệt hai hàng đợi chính:

1. **SYN queue (hàng đợi kết nối chưa hoàn tất):** giữ trạng thái các yêu cầu kết nối đang trong quá trình TCP handshake.
2. **Accept queue (hàng đợi kết nối đã hoàn tất):** giữ các kết nối đã hoàn tất handshake và đang chờ ứng dụng gọi accept().

~~~mermaid
sequenceDiagram
    participant C as Client
    participant K as Linux TCP kernel
    participant N as Nginx worker
    C->>K: SYN
    K->>C: SYN-ACK
    Note over K: Trạng thái handshake chờ ACK nằm trong SYN queue
    C->>K: ACK
    Note over K: Kết nối hoàn tất, chuyển vào accept queue
    N->>K: accept()
    K-->>N: Socket đã được accept
    Note over N: Nginx bắt đầu xử lý kết nối
~~~

### 2.1. SYN queue

SYN queue theo dõi những kết nối chưa hoàn tất handshake. Trên Linux, giới hạn liên quan được điều khiển bởi net.ipv4.tcp_max_syn_backlog. Giá trị thực tế và cách kernel quản lý còn phụ thuộc phiên bản kernel, bộ nhớ và cơ chế SYN cookies.

Nếu server nhận nhiều SYN nhưng không nhận được ACK hoàn tất, SYN queue có thể chịu áp lực. Nguyên nhân có thể là mất gói, client không phản hồi, mạng bất ổn hoặc một cuộc SYN flood.

### 2.2. Accept queue

Sau khi handshake hoàn tất, kết nối chờ ứng dụng gọi accept() trong accept queue. Trên Linux, độ dài hàng đợi này chịu giới hạn bởi tham số backlog truyền cho system call listen() và bị chặn trên bởi net.core.somaxconn.

Nginx có thể yêu cầu độ dài backlog qua tham số backlog= trong directive listen. Đây là giới hạn cho kết nối đã hoàn tất đang chờ được accept, không phải số kết nối TCP đang hoạt động tối đa.

### 2.3. Hàng đợi ứng dụng không phải TCP backlog

Sau khi Nginx accept socket, kết nối rời accept queue. Request HTTP sau đó được xử lý trong event loop, có thể chờ CPU, upstream, disk I/O hoặc tài nguyên khác. Hàng đợi công việc của ứng dụng/backend là một lớp riêng.

Vì vậy:

- Accept queue đầy: Nginx chưa accept kịp các kết nối đã hoàn tất handshake.
- Worker hết connection/file descriptor: Nginx không thể mở thêm socket dù kernel có thể đã accept được một số kết nối.
- Upstream quá tải: Nginx nhận client nhưng backend xử lý chậm hoặc không nhận thêm kết nối.
- CPU/event loop bận: Nginx có thể accept và xử lý chậm, khiến accept queue tăng.

## 3. listen backlog trong Nginx

### 3.1. Cấu hình backlog

Trong HTTP server:

~~~nginx
server {
    listen 80 backlog=2048;
    server_name app.example.test;
}
~~~

Với HTTPS:

~~~nginx
server {
    listen 443 ssl backlog=2048;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;
}
~~~

Với TCP proxy trong context stream, nguyên tắc backlog của listening socket cũng áp dụng:

~~~nginx
stream {
    upstream database_pool {
        server 10.0.0.11:3306;
    }

    server {
        listen 3306 backlog=2048;
        proxy_pass database_pool;
    }
}
~~~

Tham số backlog=2048 yêu cầu Nginx dùng backlog 2048 cho listening socket. Theo tài liệu Nginx, mặc định là 511 trên hầu hết nền tảng; FreeBSD, DragonFly BSD và macOS dùng -1. Luôn kiểm tra tài liệu và hành vi của bản build/hệ điều hành đang dùng.

### 3.2. Backlog bị giới hạn bởi somaxconn

Trên Linux, nếu Nginx yêu cầu backlog lớn hơn net.core.somaxconn, kernel giới hạn giá trị hiệu lực ở somaxconn.

Ví dụ:

~~~text
Nginx listen backlog = 4096
net.core.somaxconn    = 1024
Effective accept backlog is capped at 1024
~~~

Tăng backlog= trong Nginx mà không tăng/kiểm tra somaxconn có thể không đem lại thay đổi như mong muốn.

### 3.3. Backlog không phải giới hạn connection đồng thời

Backlog chỉ là số kết nối hoàn tất đang chờ Nginx accept. Khi worker gọi accept(), socket được lấy khỏi hàng đợi. Một listener có backlog 2048 vẫn có thể phục vụ hàng chục nghìn kết nối đang mở nếu worker, file descriptor, memory và hệ thống đủ khả năng.

Ngược lại, tăng backlog lên 50.000 không làm Nginx có thêm worker connection, CPU hay file descriptor. Nó chỉ cho phép kernel giữ một lượng kết nối chờ lớn hơn trong một thời gian ngắn, có thể làm tăng thời gian chờ khi hệ thống quá tải.

## 4. Các giới hạn TCP của Linux liên quan

| Tham số | Phạm vi ảnh hưởng | Vai trò |
| --- | --- | --- |
| net.core.somaxconn | Accept queue | Giới hạn trên của backlog do ứng dụng yêu cầu |
| net.ipv4.tcp_max_syn_backlog | SYN queue | Giới hạn yêu cầu kết nối chưa hoàn tất |
| net.ipv4.tcp_syncookies | TCP handshake | Cơ chế bảo vệ khi SYN queue chịu áp lực |
| net.ipv4.tcp_abort_on_overflow | Accept queue overflow | Quyết định kernel có reset kết nối khi accept queue đầy hay không |
| net.ipv4.ip_local_port_range | Kết nối outbound | Dải cổng ephemeral cho kết nối đi từ host |
| fs.file-max | Toàn hệ thống | Giới hạn file descriptor cấp hệ thống |

Không phải tất cả tham số trên đều điều khiển cùng một queue. Đặc biệt, tcp_max_syn_backlog không thay thế somaxconn.

### 4.1. somaxconn

Xem giá trị hiện tại:

~~~bash
sysctl net.core.somaxconn
cat /proc/sys/net/core/somaxconn
~~~

Tham số này đặt giới hạn trên cho accept backlog của listening socket trên Linux. Mặc định là 4096 từ Linux 5.4; các kernel cũ hơn thường dùng 128. Hãy kiểm tra giá trị thực tế trên máy thay vì giả định mọi bản phân phối giống nhau.

### 4.2. tcp_max_syn_backlog

~~~bash
sysctl net.ipv4.tcp_max_syn_backlog
~~~

Tham số này liên quan tới số SYN request có thể được giữ trong trạng thái chưa hoàn tất handshake. Tăng nó có thể giúp hấp thụ burst kết nối hợp lệ, nhưng cũng làm tăng nhu cầu bộ nhớ và không giải quyết được accept queue hoặc worker bị nghẽn.

Khi SYN cookies được bật và kernel chuyển sang dùng cơ chế này, giới hạn tcp_max_syn_backlog có thể không còn là giới hạn logic cho số SYN request được ghi nhớ theo cách thông thường. Vì vậy cần đọc cả counter SYN cookies, không chỉ nhìn giá trị sysctl.

### 4.3. SYN cookies

net.ipv4.tcp_syncookies cho phép kernel dùng SYN cookies trong một số tình huống SYN queue bị quá tải. Cơ chế này giúp chống một số dạng SYN flood mà không cần giữ trạng thái cho từng SYN request theo cách thông thường.

SYN cookies là cơ chế bảo vệ, không phải cách thay thế việc sizing backlog hoặc nâng năng lực accept. Không tắt cơ chế này chỉ để thử một cấu hình tải.

### 4.4. tcp_abort_on_overflow

Khi accept queue đầy, net.ipv4.tcp_abort_on_overflow ảnh hưởng cách kernel xử lý kết nối mới. Với hành vi mặc định, kernel thường để client thử lại thay vì chủ động reset ngay; bật tham số này có thể làm kết nối bị reset khi listener không accept kịp.

Trên Linux, mặc định của tham số này là false.

Không bật tham số này để “sửa backlog”. Nó thay đổi cách client quan sát lỗi và có thể làm ứng dụng gặp lỗi kết nối rõ rệt hơn. Chỉ điều chỉnh khi đã hiểu tác động và có lý do vận hành cụ thể.

## 5. worker_connections và giới hạn file descriptor

Backlog của kernel không thay thế giới hạn connection bên trong Nginx. Mỗi worker có giới hạn số connection được quản lý bởi worker_connections.

### 5.1. Cấu hình cơ bản

~~~nginx
worker_processes auto;
worker_rlimit_nofile 65535;

events {
    worker_connections 8192;
}
~~~

worker_connections đặt số connection tối đa mà một worker có thể mở đồng thời. Giá trị này bao gồm cả connection phía client và connection tới upstream, cùng các connection socket khác mà worker quản lý.

Với reverse proxy đơn giản, một request đang hoạt động thường cần ít nhất một client socket và một upstream socket. Vì vậy không thể mặc định worker_connections 8192 đồng nghĩa có thể phục vụ 8192 client proxy đang hoạt động trên mỗi worker.

### 5.2. Giới hạn file descriptor

Mỗi socket sử dụng một file descriptor. Nginx còn cần descriptor cho log file, file tĩnh, cache file và các tài nguyên khác.

Các giới hạn cần phối hợp:

- worker_connections trong events.
- worker_rlimit_nofile trong main context.
- Giới hạn RLIMIT_NOFILE mà worker được phép nhận.
- LimitNOFILE của systemd nếu Nginx được chạy như service.
- fs.file-max ở cấp toàn hệ thống.

Kiểm tra giới hạn của tiến trình:

~~~bash
ps -o pid,ppid,stat,cmd -C nginx
cat /proc/<worker-pid>/limits
ls /proc/<worker-pid>/fd | wc -l
~~~

Thay <worker-pid> bằng PID của worker thực tế lấy từ danh sách tiến trình. Khi vận hành nhiều instance hoặc container, cần xác định đúng PID và namespace.

### 5.3. Ước lượng capacity

Giới hạn lý thuyết tổng số connection theo cấu hình Nginx xấp xỉ:

\[
C_{\text{theoretical}} =
N_{\text{workers}} \times \text{worker\_connections}
\]

Đây chỉ là trần cấu hình thô, không phải capacity client thực tế. Capacity còn bị giới hạn bởi file descriptor, CPU, RAM, socket buffer, số upstream connection, lưu lượng TLS, backend và các tài nguyên hệ điều hành.

Nếu mỗi client proxy đồng thời cần một socket tới backend, số client đang hoạt động có thể thấp hơn đáng kể so với tổng worker_connections. Upstream keepalive có thể tái sử dụng socket backend và giảm churn, nhưng không làm biến mất giới hạn connection.

## 6. Worker accept và phân phối kết nối

Nginx dùng worker process và event loop để accept, đọc và ghi socket. Khi nhiều worker cùng phục vụ một listener, cách kernel đánh thức worker và phân phối kết nối có thể ảnh hưởng hiệu năng trong các đợt burst.

### 6.1. accept_mutex

Directive accept_mutex điều khiển việc worker giành quyền accept kết nối mới theo lượt. Tùy phiên bản Nginx, cấu hình listener và hệ điều hành, cơ chế này có thể giảm tình trạng nhiều worker cùng thức dậy khi chỉ có ít kết nối mới.

Không bật hoặc tắt accept_mutex chỉ dựa trên một quy tắc chung. Hãy đo CPU, số connection mỗi worker, độ trễ accept và thông lượng trên phiên bản Nginx đang chạy.

Trong các bản Nginx hiện đại, accept_mutex mặc định là off. Tài liệu Nginx cũng nêu không cần bật directive này trên hệ thống hỗ trợ EPOLLEXCLUSIVE hoặc khi dùng reuseport.

### 6.2. multi_accept

Directive multi_accept cho phép một worker accept nhiều kết nối mới trong một lần xử lý event. Khi tắt, worker accept từng kết nối mới theo lượt event.

~~~nginx
events {
    worker_connections 8192;
    multi_accept off;
}
~~~

Bật multi_accept có thể giúp worker rút nhanh một đợt kết nối đang chờ, nhưng cũng có thể làm một worker nhận nhiều việc hơn trong một thời điểm. Đây không phải cách tăng backlog hay tăng tổng capacity.

### 6.3. reuseport

Với Linux và các hệ điều hành hỗ trợ SO_REUSEPORT, Nginx có thể tạo listening socket riêng cho mỗi worker:

~~~nginx
server {
    listen 80 reuseport backlog=4096;
}
~~~

Kernel phân phối kết nối mới giữa các socket. Cách này có thể giảm tranh chấp accept trong một số workload, nhưng không mặc định tốt hơn cho mọi hệ thống. Cần kiểm tra tương thích hệ điều hành, cân bằng giữa worker và cách triển khai nhiều địa chỉ/listener.

Khi dùng reuseport, không nên suy luận rằng một con số backlog đơn lẻ là toàn bộ capacity của dịch vụ: mỗi worker có listener riêng và cần quan sát từng socket/worker khi chẩn đoán.

Với listener dùng reuseport, cơ chế accept_mutex không còn là cách điều phối chính giữa các worker cho listener đó. Không bật cả hai cơ chế với kỳ vọng chúng sẽ cộng dồn hiệu quả; benchmark cấu hình thực tế để chọn cách phân phối phù hợp.

## 7. Đo accept queue trên Linux

### 7.1. Dùng ss

Kiểm tra listener cổng 80:

~~~bash
ss -lntp 'sport = :80'
~~~

Ví dụ:

~~~text
State  Recv-Q  Send-Q  Local Address:Port  Process
LISTEN 180     2048    0.0.0.0:80          users:(("nginx",pid=1200,fd=6))
~~~

Với listening socket trên Linux:

- Recv-Q thể hiện số kết nối hiện đang chờ trong accept queue.
- Send-Q thể hiện giới hạn backlog tối đa của accept queue.

Trong ví dụ, có 180 kết nối đang chờ accept trên listener có backlog 2048. Đây là ảnh chụp tại một thời điểm; cần lấy mẫu liên tục trong lúc tải tăng để biết queue có thường xuyên tiến sát giới hạn hay không.

Không đọc cột Recv-Q của socket ESTABLISHED theo cùng cách. Với socket đã kết nối, Recv-Q có ý nghĩa là dữ liệu đang chờ ứng dụng đọc.

### 7.2. Theo dõi SYN queue và trạng thái TCP tổng thể

~~~bash
ss -s
ss -tan state syn-recv
ss -lntp
~~~

Lệnh ss -tan state syn-recv giúp quan sát socket ở trạng thái SYN-RECV tại thời điểm lấy mẫu. Nó không phải lúc nào cũng thể hiện đầy đủ mọi SYN request đang được xử lý bởi SYN cookies.

### 7.3. Đọc counter kernel

Trên Linux, có thể xem các counter TCP extended:

~~~bash
nstat -az | grep -E 'ListenOverflows|ListenDrops|Syncookies'
~~~

Các counter đáng chú ý:

| Counter | Ý nghĩa khái quát |
| --- | --- |
| TcpExtListenOverflows | Số lần listen accept queue bị overflow |
| TcpExtListenDrops | Số packet/kết nối bị drop trong đường xử lý listen; có thể tăng do nhiều nguyên nhân |
| TcpExtSyncookiesSent | Số SYN cookies đã gửi |
| TcpExtSyncookiesRecv | Số ACK tương ứng SYN cookies được nhận |
| TcpExtSyncookiesFailed | Số lần xác minh SYN cookie thất bại |

Counter thường là số tích lũy từ lúc boot. Hãy so sánh chênh lệch trong một khoảng thời gian và ghép với lưu lượng kết nối, không chỉ nhìn giá trị tuyệt đối.

Ví dụ:

~~~bash
nstat -az TcpExtListenOverflows TcpExtListenDrops
sleep 10
nstat -az TcpExtListenOverflows TcpExtListenDrops
~~~

Nếu ListenOverflows tăng cùng lúc Recv-Q liên tục chạm Send-Q và latency kết nối tăng, đó là bằng chứng mạnh cho thấy accept queue đang bị áp lực. Nếu ListenDrops tăng nhưng ListenOverflows không tăng, cần kiểm tra thêm nguyên nhân drop khác thay vì kết luận backlog đầy.

### 7.4. Theo dõi ở cấp tiến trình

~~~bash
ps -o pid,ppid,stat,cmd -C nginx
cat /proc/<worker-pid>/limits
ls /proc/<worker-pid>/fd | wc -l
~~~

Thay <worker-pid> bằng PID worker thực tế. So sánh số descriptor đang mở với giới hạn NOFILE. Đừng dùng PID master thay cho worker khi muốn xác định giới hạn và mức sử dụng của từng worker.

## 8. Điều chỉnh backlog và sysctl có kiểm soát

### 8.1. Bắt đầu từ bằng chứng

Trước khi tăng giá trị, thu thập:

- Recv-Q/Send-Q của listener trong giờ cao điểm.
- Chênh lệch TcpExtListenOverflows và TcpExtListenDrops.
- Connection rate và tỷ lệ handshake thất bại.
- CPU, run queue, số worker và số file descriptor.
- Thời gian accept/connect phía client.
- Tải, latency và connection queue ở upstream.

Nếu accept queue không tăng và không có overflow, tăng backlog thường không giải quyết vấn đề. Nếu queue thường xuyên đầy, cần xác định Nginx không accept kịp do CPU, worker, event loop hay file descriptor trước khi điều chỉnh.

### 8.2. Ví dụ cấu hình sysctl

Trong một máy Linux chuyên dụng đã được đo tải, có thể thử giá trị lớn hơn:

~~~text
# /etc/sysctl.d/99-nginx-listener.conf
net.core.somaxconn = 4096
net.ipv4.tcp_max_syn_backlog = 8192
~~~

Áp dụng:

~~~bash
sudo sysctl --system
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
~~~

Đây là ví dụ để minh họa cách cấu hình, không phải giá trị tối ưu mặc định. Hai tham số có phạm vi toàn host và có thể ảnh hưởng nhiều dịch vụ khác. Thử nghiệm trên môi trường staging hoặc theo quy trình thay đổi hệ thống.

### 8.3. Đồng bộ backlog trong Nginx

~~~nginx
worker_processes auto;
worker_rlimit_nofile 65535;

events {
    worker_connections 8192;
}

http {
    server {
        listen 80 backlog=4096;
        server_name app.example.test;
    }
}
~~~

Giá trị listen backlog không vượt quá somaxconn hiệu lực. worker_rlimit_nofile cũng phải phù hợp giới hạn mà service manager cho phép.

### 8.4. systemd và LimitNOFILE

Nếu Nginx chạy qua systemd, có thể đặt giới hạn file descriptor của service bằng drop-in:

~~~ini
[Service]
LimitNOFILE=65535
~~~

Sau khi thay đổi unit:

~~~bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
~~~

Khởi động lại service chỉ sau khi đã kiểm tra cấu hình và kế hoạch triển khai. Xác minh giới hạn thực tế trên worker sau khi service chạy lại.

## 9. Nginx listener và upstream có backlog riêng

Trong reverse proxy, có ít nhất hai phía TCP:

1. Client mở kết nối tới listener của Nginx.
2. Nginx mở kết nối mới hoặc tái sử dụng connection tới listener của backend.

Hai listener có backlog riêng. Tăng backlog phía Nginx không làm tăng accept queue của backend. Nếu Nginx nhận client tốt nhưng backend không accept kịp, lỗi vẫn xuất hiện ở chặng Nginx-to-upstream.

### 9.1. Đọc dấu hiệu ở hai phía

| Quan sát | Có thể nghẽn ở đâu? |
| --- | --- |
| Accept queue Nginx tăng và ListenOverflows tăng | Listener Nginx hoặc worker accept |
| Queue Nginx thấp nhưng upstream connect timeout tăng | Mạng, route, firewall hoặc backend listener |
| Backend accept queue tăng | Backend không accept kịp connection |
| Nginx worker gần hết connection/FD | Capacity Nginx, dù backlog còn chỗ |
| Backend CPU/queue cao nhưng accept queue thấp | Backend đã accept nhưng xử lý request chậm |

### 9.2. Upstream keepalive giảm connection churn

~~~nginx
upstream app_backend {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
    keepalive 64;
}

location / {
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_pass http://app_backend;
}
~~~

Upstream keepalive giữ một pool connection nhàn rỗi để tái sử dụng, giúp giảm số lần TCP handshake và áp lực connection mới ở backend. Giá trị keepalive 64 là số connection nhàn rỗi tối đa được giữ trong cache của mỗi worker cho nhóm upstream, không phải giới hạn tổng connection tới backend.

Keepalive không loại bỏ backlog: khi pool không đủ hoặc connection hết hạn, Nginx vẫn có thể mở kết nối mới. Cần tính tổng connection có thể mở từ tất cả worker và các instance Nginx.

## 10. Các giới hạn hệ điều hành khác cần kiểm tra

### 10.1. File descriptor toàn hệ thống

~~~bash
sysctl fs.file-max
cat /proc/sys/fs/file-nr
~~~

fs.file-max là giới hạn file handle cấp hệ thống. Nếu host có nhiều dịch vụ, Nginx không phải tiến trình duy nhất tiêu thụ descriptor.

### 10.2. Ephemeral port cho kết nối outbound

Nginx mở kết nối outbound tới upstream bằng cổng nguồn tạm thời. Khi có quá nhiều kết nối ngắn tới cùng một đích, dải ephemeral port và trạng thái TIME_WAIT có thể trở thành yếu tố giới hạn.

~~~bash
sysctl net.ipv4.ip_local_port_range
ss -tan state time-wait
~~~

Không nhầm cạn ephemeral port với accept backlog đầy. Đây là giới hạn ở phía kết nối đi, có thể làm Nginx không mở thêm được connection upstream dù listener phía client vẫn hoạt động.

### 10.3. Conntrack và NAT

Nếu traffic đi qua NAT hoặc firewall dùng connection tracking, bảng conntrack có thể trở thành giới hạn riêng. Khi đó cần theo dõi metric của firewall/kernel và thiết bị mạng; tăng backlog trên Nginx không giải quyết được bảng conntrack đầy.

### 10.4. UDP không có accept queue TCP

UDP không thực hiện TCP handshake và không có accept queue theo mô hình listener TCP. UDP socket có receive queue và giới hạn buffer khác. Vì vậy không dùng listen backlog hay somaxconn để giải thích mọi hiện tượng drop UDP; cần kiểm tra receive buffer, packet rate, CPU và counter UDP riêng.

## 11. Dấu hiệu backlog hoặc connection limit đang gây nghẽn

| Triệu chứng | Dấu hiệu cần đối chiếu | Nguyên nhân có thể |
| --- | --- | --- |
| Client connect timeout tăng khi traffic burst | Accept Recv-Q tiến sát Send-Q; ListenOverflows tăng | Nginx không accept kịp |
| Kết nối mới bị reset | Listen queue overflow và tcp_abort_on_overflow | Kernel được cấu hình reset khi queue đầy |
| Nginx báo too many open files | Worker FD gần RLIMIT_NOFILE | Giới hạn file descriptor thấp |
| Nginx không nhận thêm connection dù backlog còn chỗ | worker_connections đã đạt ngưỡng hoặc worker bận | Giới hạn connection/event loop |
| Nginx nhận client nhưng trả 502/504 | Upstream connect time cao, backend queue tăng | Backend hoặc đường mạng upstream nghẽn |
| SYN-RECV tăng mạnh | SYN queue/counter SYN cookies thay đổi | Handshake chưa hoàn tất, mất gói hoặc SYN flood |
| Nhiều TIME_WAIT và upstream connect lỗi | Ephemeral port và outbound connection rate | Cạn cổng nguồn hoặc churn kết nối |
| CPU tăng trong TLS connection burst | CPU worker cao, accept queue tăng theo | Chi phí TLS handshake hoặc xử lý connection |

Không có một dấu hiệu đơn lẻ nào đủ để kết luận. Hãy kết hợp queue snapshot, counter kernel, giới hạn worker, FD, CPU và latency ở cả hai phía.

## 12. Quy trình điều tra và tối ưu

Một quy trình thực tế có thể đi theo các bước sau:

1. **Xác định listener bị ảnh hưởng:** ghi rõ địa chỉ IP, cổng, giao thức và tiến trình sở hữu socket.
2. **Lấy mẫu queue:** dùng ss nhiều lần trong giai đoạn có tải; so sánh Recv-Q với Send-Q.
3. **Đọc counter kernel:** theo dõi delta ListenOverflows, ListenDrops và SYN cookies.
4. **Kiểm tra Nginx worker:** xem worker_connections, số file descriptor, CPU và số connection mỗi worker.
5. **Kiểm tra OS limits:** RLIMIT_NOFILE, LimitNOFILE, fs.file-max, somaxconn và tcp_max_syn_backlog.
6. **Kiểm tra upstream:** lấy queue và connection metrics ở backend; đo connect time từ Nginx.
7. **Thay đổi từng lớp:** chỉ tăng backlog hoặc connection limit khi dữ liệu cho thấy đúng lớp đó bị giới hạn.
8. **Benchmark lại:** so sánh connection success rate, p95/p99 connect latency, request latency, CPU, FD và overflow counters.
9. **Giữ khả năng rollback:** ghi lại giá trị cũ, phạm vi ảnh hưởng và điều kiện hoàn tác.

### 12.1. Vì sao không tăng backlog vô hạn?

Backlog lớn giúp hấp thụ burst ngắn, nhưng không làm hệ thống xử lý nhanh hơn. Nếu Nginx liên tục accept chậm hơn tốc độ kết nối đến, queue lớn chỉ khiến client chờ lâu hơn trước khi timeout. Kết nối chờ cũng tiêu thụ kernel memory và làm thời gian phản hồi xấu đi.

Nếu tải vượt năng lực bền vững, giải pháp có thể là thêm capacity, giảm connection churn, bật keepalive phù hợp, tối ưu CPU/event loop, scale backend hoặc áp dụng admission control ở tầng phù hợp.

### 12.2. TLS và connection churn

Với HTTPS, một kết nối mới còn cần xử lý TLS handshake. Nếu client liên tục mở/đóng kết nối, Nginx vừa phải accept TCP vừa tiêu thụ CPU cho TLS. Keepalive phía client, session resumption và tối ưu TLS có thể giảm chi phí, nhưng cần đánh giá cùng yêu cầu bảo mật và thời gian giữ connection.

## 13. Các lỗi cấu hình thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ tăng listen backlog | Accept queue lớn hơn nhưng worker vẫn accept chậm | Đo CPU, worker, FD và tốc độ accept |
| Tăng backlog nhưng somaxconn thấp | Kernel vẫn cap backlog theo somaxconn | Đồng bộ hai giá trị và kiểm tra Send-Q thực tế |
| Nhầm tcp_max_syn_backlog với somaxconn | Điều chỉnh sai queue | Phân biệt SYN queue và accept queue |
| Xem backlog là số connection tối đa | Ước lượng sai capacity | Dùng worker_connections, FD, RAM và backend limits |
| Chỉ kiểm tra listener Nginx | Bỏ sót backend accept queue đầy | Kiểm tra cả listener upstream |
| Đặt worker_connections cao hơn NOFILE | Worker không thể mở đủ socket | Đồng bộ worker_rlimit_nofile và OS/service limit |
| Bật tcp_abort_on_overflow tùy tiện | Client thấy reset thay vì retry/timeout | Giữ mặc định nếu không có lý do rõ ràng |
| Tăng tcp_max_syn_backlog mà không đo | Tăng tài nguyên queue nhưng không xử lý accept queue | Theo dõi SYN-RECV và SYN cookie counters |
| Dùng backlog TCP để xử lý UDP drops | Điều chỉnh sai lớp | Kiểm tra UDP receive buffer và UDP counters |
| Chạy load test trực tiếp trên production | Gây quá tải thật cho dịch vụ | Dùng staging hoặc cửa sổ kiểm thử được kiểm soát |

## 14. Thực hành lab: quan sát và thay đổi backlog

### 14.1. Chuẩn bị

Thực hiện trong Linux VM hoặc staging host có Nginx. Ghi lại cấu hình và giá trị sysctl ban đầu:

~~~bash
nginx -V
nginx -T
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
sysctl net.ipv4.tcp_abort_on_overflow
~~~

Không thay đổi listener production hoặc tạo tải lớn trên hệ thống đang phục vụ người dùng.

### 14.2. Cấu hình listener lab

~~~nginx
worker_processes auto;
worker_rlimit_nofile 16384;

events {
    worker_connections 4096;
}

http {
    server {
        listen 8088 backlog=1024;
        server_name localhost;

        location / {
            return 200 "nginx listener lab\n";
        }
    }
}
~~~

Đặt cấu hình trong môi trường lab độc lập, kiểm tra nginx -t rồi khởi động/reload instance phù hợp. Nếu dùng instance riêng, bảo đảm không xung đột cổng hoặc file PID/log với Nginx đang chạy.

### 14.3. Quan sát queue

Trong lúc gửi request tới cổng 8088, chạy:

~~~bash
watch -n 1 "ss -lntp 'sport = :8088'"
~~~

Thông thường queue sẽ nhỏ vì worker accept nhanh. Để quan sát backlog tăng, cần một bài kiểm thử kết nối đồng thời được kiểm soát và một môi trường đủ cô lập. Không dùng công cụ tạo SYN flood.

### 14.4. Đọc counter

~~~bash
nstat -az TcpExtListenOverflows TcpExtListenDrops
~~~

Ghi lại giá trị trước/sau thử nghiệm. Nếu counter không tăng, không thể kết luận backlog đã đầy chỉ từ việc request latency tăng; hãy kiểm tra CPU, FD, upstream và các metric khác.

### 14.5. Thử thay đổi có kiểm soát

1. Lưu giá trị ban đầu của somaxconn.
2. Thử tăng backlog của listener lab lên 2048.
3. Nếu cần, tăng somaxconn trong VM/staging để giá trị hiệu lực không bị cap.
4. Lặp lại cùng workload, cùng thời lượng và cùng mức concurrency.
5. So sánh queue peak, overflow delta, connect latency và CPU.
6. Khôi phục giá trị ban đầu sau lab nếu không có kế hoạch giữ cấu hình mới.

Kết quả tốt không chỉ là overflow bằng 0. Cần bảo đảm latency, CPU, memory và backend load vẫn trong giới hạn mục tiêu.

## 15. Bài tập tình huống và lời giải

### Bài 1 — Backlog 4096 nhưng Send-Q là 128

Nginx cấu hình listen backlog 4096, nhưng ss hiển thị Send-Q 128.

**Đáp án:** kiểm tra net.core.somaxconn. Trên Linux, backlog yêu cầu bị giới hạn bởi somaxconn; giá trị hiệu lực có thể chỉ là 128. Cũng cần xác nhận đúng listener/socket đang quan sát.

### Bài 2 — Recv-Q bằng 0 nhưng connect latency cao

**Đáp án:** accept queue không cho thấy dấu hiệu đầy tại thời điểm chụp. Điều tra SYN handshake, packet loss, firewall, DNS, TLS handshake, CPU và upstream. Lấy mẫu trong đúng thời điểm sự cố thay vì chỉ xem một snapshot.

### Bài 3 — ListenOverflows tăng

**Đáp án:** kernel đã ghi nhận accept queue overflow. Đối chiếu Recv-Q/Send-Q, CPU, worker_connections, FD và tốc độ accept. Sau đó xác định có cần tăng backlog, somaxconn hay nâng năng lực worker.

### Bài 4 — tcp_max_syn_backlog cao nhưng vẫn có overflow

**Đáp án:** tcp_max_syn_backlog liên quan SYN queue; ListenOverflows thường phản ánh accept queue. Kiểm tra somaxconn và khả năng Nginx accept kết nối đã hoàn tất.

### Bài 5 — Nginx hết file descriptor

Log báo too many open files dù accept queue còn thấp.

**Đáp án:** kiểm tra RLIMIT_NOFILE, worker_rlimit_nofile, LimitNOFILE và fs.file-max. Đếm FD theo worker và xem worker_connections có bị đạt trần hay không. Tăng backlog không giải quyết giới hạn descriptor.

### Bài 6 — Client kết nối được Nginx nhưng nhận 504

**Đáp án:** TCP listener Nginx có thể hoạt động bình thường. Kiểm tra upstream connect time, backend accept queue, route/firewall, backend CPU và thời gian xử lý. Backlog phía Nginx không điều khiển listener backend.

### Bài 7 — Tăng backlog làm queue dài hơn nhưng latency vẫn tăng

**Đáp án:** backlog chỉ hấp thụ burst. Nếu tốc độ đến liên tục cao hơn tốc độ accept, queue vẫn tích tụ và client chờ lâu hơn. Cần tăng năng lực xử lý hoặc giảm connection churn, không tiếp tục tăng backlog vô hạn.

### Bài 8 — UDP listener drop packet, somaxconn đang cao

**Đáp án:** somaxconn điều khiển accept backlog TCP trên Linux. UDP không có TCP accept queue; kiểm tra socket receive buffer, net.core.rmem_max, packet rate, CPU và UDP drop counters.

## 16. Checklist trước khi điều chỉnh production

- [ ] Xác định đúng listener, IP, port và instance Nginx.
- [ ] Phân biệt SYN queue, accept queue và application/backend queue.
- [ ] Lấy mẫu Recv-Q/Send-Q trong giờ cao điểm.
- [ ] Theo dõi delta TcpExtListenOverflows và TcpExtListenDrops.
- [ ] Kiểm tra SYN-RECV và SYN cookie counters nếu handshake bất thường.
- [ ] Kiểm tra listen backlog của Nginx và somaxconn hiệu lực.
- [ ] Kiểm tra tcp_max_syn_backlog riêng cho SYN queue.
- [ ] Kiểm tra worker_connections và số connection mỗi worker.
- [ ] Kiểm tra worker_rlimit_nofile, LimitNOFILE, RLIMIT_NOFILE và fs.file-max.
- [ ] Kiểm tra CPU, RAM, TLS handshake và event loop.
- [ ] Kiểm tra listener/backlog và năng lực accept của upstream.
- [ ] Kiểm tra ephemeral port và conntrack khi outbound connection gặp lỗi.
- [ ] Không dùng backlog TCP để chẩn đoán UDP receive queue.
- [ ] Thay đổi từng lớp, benchmark lại và có kế hoạch rollback.
- [ ] Ghi lại lý do, giá trị cũ/mới, kết quả đo và phạm vi ảnh hưởng.

## 17. Kết luận

Backlog là hàng đợi hấp thụ kết nối trong thời gian ngắn, không phải giới hạn số client đồng thời và cũng không làm tăng năng lực xử lý của Nginx. Trên Linux, SYN queue và accept queue chịu ảnh hưởng bởi các tham số khác nhau: tcp_max_syn_backlog liên quan handshake chưa hoàn tất, còn listen backlog của Nginx bị giới hạn bởi net.core.somaxconn cho các kết nối đã hoàn tất đang chờ accept.

Để tối ưu đúng, cần quan sát queue bằng ss, theo dõi ListenOverflows/ListenDrops, kiểm tra worker_connections và file descriptor, rồi đo cả listener phía backend. Nếu queue đầy vì worker không accept kịp, tăng backlog chỉ kéo dài thời gian chờ. Hãy điều chỉnh dựa trên bằng chứng, benchmark cùng workload và giữ khả năng rollback.

**Backlog giúp hấp thụ burst; worker, file descriptor, CPU, mạng và backend quyết định hệ thống xử lý được bao nhiêu kết nối một cách bền vững.**

## 18. Tài liệu tham khảo

- [Nginx — Core functionality: listen directive](https://nginx.org/en/docs/http/ngx_http_core_module.html#listen): backlog, reuseport và các tham số listener.
- [Nginx — Stream core module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html#listen): listen backlog cho TCP/UDP proxy trong stream context.
- [Nginx — Events module](https://nginx.org/en/docs/ngx_core_module.html#events): worker_connections, accept_mutex và multi_accept.
- [Linux man-pages — listen(2)](https://man7.org/linux/man-pages/man2/listen.2.html): backlog và giới hạn somaxconn.
- [Linux kernel — IP sysctl](https://docs.kernel.org/networking/ip-sysctl.html): tcp_max_syn_backlog, tcp_syncookies và tcp_abort_on_overflow.
- [Linux man-pages — tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html): TCP socket behavior và các tham số liên quan.
- [systemd.exec — LimitNOFILE](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): giới hạn file descriptor của service.
