# Kiểm soát dung lượng kết nối, bộ đệm và tài nguyên

Một dịch vụ TCP/UDP có thể ngừng nhận kết nối hoặc mất datagram dù CPU chưa đạt 100%. Nguyên nhân thường nằm ở giới hạn tài nguyên: số file descriptor, hàng đợi accept, socket buffer, bộ nhớ kernel, ephemeral port, số worker hoặc tốc độ ứng dụng tiêu thụ dữ liệu. Muốn vận hành ổn định, cần biết mỗi kết nối tiêu thụ tài nguyên nào, queue đang giữ bao nhiêu công việc và giới hạn nào sẽ bị chạm trước.

Không có một tham số duy nhất quyết định số kết nối tối đa. Năng lực thực tế là kết quả của nhiều giới hạn đồng thời: tài nguyên process, kernel, cấu hình hệ điều hành, memory budget, application architecture, network path và tải thực tế. Tăng backlog hoặc socket buffer có thể giúp hấp thụ burst ngắn, nhưng cũng có thể làm tăng memory usage và queueing latency nếu consumer không theo kịp.

Sau bài học, bạn có thể:

- Phân biệt listen backlog, SYN queue, accept queue và số connection đang hoạt động.
- Ước lượng tài nguyên cho mỗi TCP connection và UDP socket.
- Kiểm tra file descriptor, ephemeral port, socket memory và queue trên Linux.
- Hiểu send buffer, receive buffer, autotuning và advertised receive window.
- Chọn giới hạn worker, connection pool, queue và timeout phù hợp.
- Nhận biết dấu hiệu cạn file descriptor, port, memory hoặc receive queue.
- Dùng TCP/UDP metrics để phân biệt overload ứng dụng với vấn đề mạng.
- Thiết kế load test và capacity plan có headroom, ngưỡng cảnh báo và cách phục hồi.

## 1. Mô hình tài nguyên của một kết nối

Một TCP connection thường được nhận diện bởi tuple gồm protocol, địa chỉ/cổng nguồn và địa chỉ/cổng đích. Mỗi connection được kernel duy trì trạng thái riêng: sequence space, ACK state, congestion control, receive window, retransmission timer, socket buffers và thông tin routing. Ứng dụng thường giữ một file descriptor đại diện cho socket đã accept.

Vì vậy, thêm connection có thể làm tăng:

- File descriptor của process.
- Kernel socket memory và metadata TCP.
- Send/receive buffer được cấp hoặc có thể cấp.
- Entry trong bảng socket/conntrack/firewall.
- Worker, task, coroutine hoặc state trong ứng dụng.
- Timer, keepalive probe, TLS state và application session state.
- CPU cho packet processing, encryption, parsing và context switching.

UDP không có trạng thái connection transport bắt buộc như TCP. Tuy nhiên, mỗi UDP socket vẫn tiêu thụ file descriptor, socket memory, receive queue và metadata; ứng dụng có thể tự duy trì session, peer table hoặc reliability state. Một UDP socket dùng chung cho nhiều client có thể giảm số socket nhưng làm tăng yêu cầu quản lý queue, phân loại peer và xử lý đồng thời.

| Thành phần | TCP server | UDP server |
|---|---|---|
| Socket lắng nghe | Một listening socket nhận SYN và connection mới | Một socket bind port nhận datagram |
| Socket theo peer | Thường có socket riêng sau accept | Có thể dùng một socket chung hoặc nhiều socket tùy thiết kế |
| Transport state | Sequence, ACK, congestion, timers, window | Không có transport connection state tương đương |
| Buffer | Send và receive buffer theo socket | Send/receive queue theo socket |
| App state | Session/request/connection state | Peer/session state nếu ứng dụng cần |
| Áp lực phổ biến | FD, accept queue, socket memory, ephemeral ports | Receive queue overflow, burst packet, per-peer state và CPU |

## 2. Ba khái niệm khác nhau: backlog, queue và active connection

Khi một TCP server gọi listen(), kernel duy trì các hàng đợi phục vụ quá trình thiết lập kết nối. Trên Linux, cần phân biệt:

- **SYN queue:** giữ request kết nối đang trong quá trình bắt tay, trước khi hoàn tất handshake.
- **Accept queue:** giữ các kết nối đã hoàn tất handshake nhưng ứng dụng chưa gọi accept() để lấy ra.
- **Listen backlog:** giới hạn mà ứng dụng truyền vào listen() cho hàng đợi kết nối đã hoàn tất; giá trị hiệu lực chịu giới hạn hệ thống như net.core.somaxconn.

Linux còn có tham số tcp_max_syn_backlog điều khiển giới hạn SYN request chưa hoàn tất trong các điều kiện nhất định. Cơ chế SYN cookies có thể thay đổi cách kernel xử lý áp lực SYN queue. Không nên xem listen backlog là giới hạn tổng số TCP connection đang hoạt động.

Một server có thể có:

- 1 listening socket.
- 500 connection đã accept và đang hoạt động.
- 100 connection hoàn tất handshake đang chờ accept.
- Một số SYN đang chờ hoàn tất handshake.

Nếu ứng dụng accept chậm, accept queue có thể đầy dù server vẫn còn khả năng xử lý request sau khi connection được nhận. Nếu SYN queue chịu áp lực, client có thể thấy handshake timeout hoặc retry. Nếu giới hạn file descriptor bị chạm, accept() có thể lỗi ngay cả khi queue có entry.

### 2.1. Minh họa vòng đời connection

~~~mermaid
flowchart TD
    A[Client gửi SYN] --> B[SYN queue / handshake]
    B -->|Handshake hoàn tất| C[Accept queue]
    C -->|Ứng dụng gọi accept| D[Socket đã accept]
    D --> E[Worker hoặc event loop xử lý]
    E --> F[Đóng socket và giải phóng tài nguyên]
    C -->|Queue đầy| G[Chờ, retry hoặc bị ảnh hưởng theo cấu hình]
    B -->|SYN queue chịu áp lực| H[Retry, timeout hoặc SYN cookie]
~~~

Sơ đồ mô tả các giai đoạn khái quát. Hành vi khi queue đầy phụ thuộc kernel, sysctl, SYN cookies, firewall và client retry.

### 2.2. Kiểm tra backlog trên Linux

~~~bash
# Giới hạn accept backlog ở cấp hệ thống
sysctl net.core.somaxconn

# Giới hạn SYN backlog
sysctl net.ipv4.tcp_max_syn_backlog

# Thống kê listen overflow và drop nếu kernel xuất counter
nstat -az | grep -E 'ListenOverflows|ListenDrops|Syncookies'

# Xem socket đang listen và queue hiện tại
ss -lnt
~~~

Trong output ss -lnt, hai cột Recv-Q và Send-Q của listening socket thường thể hiện số connection đang chờ accept và giới hạn backlog tương ứng. Cách hiển thị phụ thuộc phiên bản iproute2/kernel. Với socket đã established, Recv-Q/Send-Q có ý nghĩa khác: lượng byte đang chờ ứng dụng đọc hoặc đang chờ được gửi.

## 3. File descriptor là một giới hạn thực tế

Trên Unix-like systems, socket được process truy cập thông qua file descriptor (FD). Một TCP server thường cần ít nhất một FD cho listening socket và một FD cho mỗi connection đã accept, ngoài các FD cho log, file, pipe, database và các tài nguyên khác.

Nếu process chạm giới hạn FD, thao tác socket có thể thất bại với EMFILE (process hết FD). Nếu toàn hệ thống cạn file table, có thể gặp ENFILE. Các lỗi này khác với connection refused hoặc packet loss.

Kiểm tra:

~~~bash
# Giới hạn FD soft/hard của shell hiện tại
ulimit -Sn
ulimit -Hn

# Tổng số FD đang mở của một process
ls /proc/1234/fd | wc -l

# FD limit của process
cat /proc/1234/limits | grep -i 'open files'

# Tổng quan FD của kernel
cat /proc/sys/fs/file-nr
~~~

Thay 1234 bằng PID của process cần kiểm tra. Không chạy lệnh thay đổi limit khi chưa biết service manager đang áp dụng cấu hình nào.

### 3.1. Tính FD budget

Nếu một service có 2.000 TCP connection, mỗi connection dùng một FD, cộng listening socket, log, database pool và các FD nội bộ, tổng FD có thể vượt xa con số connection dự kiến.

Ví dụ budget sơ bộ:

| Nhóm FD | Dự kiến |
|---|---:|
| TCP connection đã accept | 2.000 |
| Listening socket | 10 |
| Database/client pool | 100 |
| Log, metrics, pipe và file khác | 80 |
| Headroom cho burst/rotation | 310 |
| Tổng budget đề xuất | 2.500 |

Đây là ví dụ tính capacity, không phải mặc định cho mọi dịch vụ. Hãy đo số FD thực tế trên process ở tải đại diện. Dùng headroom để tránh FD limit bị chạm khi deploy, reconnect burst hoặc log rotation.

### 3.2. Đặt giới hạn cho service

Với service do systemd quản lý, LimitNOFILE có thể cấu hình trong unit hoặc drop-in. Cần kiểm tra effective limit của process sau khi restart; thay đổi shell ulimit không nhất thiết ảnh hưởng service đã chạy.

~~~bash
systemctl show my-service -p LimitNOFILE
cat /proc/1234/limits | grep -i 'open files'
~~~

Không tăng giới hạn vô hạn. FD lớn hơn giúp process mở nhiều socket, nhưng mỗi socket vẫn tiêu thụ memory, CPU và state ở kernel. Tăng limit mà không kiểm soát connection rate có thể chỉ đẩy sự cố sang cạn RAM hoặc quá tải worker.

## 4. Ephemeral port và khả năng tạo kết nối outbound

Client TCP thường dùng ephemeral source port khi connect đến server. Một kết nối được phân biệt bằng tuple; cùng một local port có thể xuất hiện với remote endpoint khác nhau, nhưng một tuple trùng hoàn toàn không thể đại diện cho hai connection đồng thời trong cùng network namespace.

Một ứng dụng tạo rất nhiều outbound connection ngắn có thể gặp áp lực ephemeral port, đặc biệt khi kết nối đến cùng một destination và các connection cũ còn ở TIME_WAIT. NAT gateway cũng có giới hạn mapping/port riêng.

Kiểm tra Linux:

~~~bash
sysctl net.ipv4.ip_local_port_range
ss -tan state time-wait | wc -l
ss -s
~~~

Port range cho biết dải port local mà kernel có thể cấp tự động trong cấu hình hiện tại. TIME_WAIT là trạng thái TCP bình thường sau active close, giúp xử lý segment cũ và ACK cuối. Không nên tắt hoặc rút ngắn TIME_WAIT một cách tùy tiện để chữa lỗi port.

Giảm connection churn bằng connection pooling, keep-alive hợp lý, reuse kết nối, giới hạn reconnect đồng thời và backoff có jitter. Khi scale outbound traffic, xem cả port range, NAT capacity, số destination và connection lifetime.

## 5. Socket send buffer và receive buffer

TCP socket có buffer cho dữ liệu gửi và nhận:

- **Send buffer:** giữ dữ liệu ứng dụng đã gửi vào socket nhưng TCP chưa hoàn tất gửi/ACK theo cơ chế của stack.
- **Receive buffer:** giữ byte đã đến TCP stack nhưng ứng dụng chưa đọc hết.

Nếu ứng dụng ghi nhanh hơn network có thể truyền, send buffer có thể đầy và thao tác send() bị block hoặc trả partial write/EAGAIN tùy chế độ socket. Nếu peer gửi nhanh hơn ứng dụng đọc, receive buffer tăng; khi đầy, TCP quảng bá receive window nhỏ lại hoặc zero window để điều tiết sender.

Socket buffer là tài nguyên bộ nhớ. Giá trị cấu hình tối đa không đồng nghĩa kernel cấp toàn bộ dung lượng đó ngay lập tức cho mọi socket; cấp phát và autotuning phụ thuộc workload, kernel và memory pressure. Tuy vậy, buffer quá lớn trên hàng nghìn connection có thể tạo memory footprint rất đáng kể.

### 5.1. Phân biệt receive window và congestion window

- **Receive window (rwnd):** receiver quảng bá dung lượng nhận còn sẵn có để sender không làm tràn buffer.
- **Congestion window (cwnd):** sender tự điều chỉnh để hạn chế lượng dữ liệu in-flight theo tình trạng congestion của mạng.
- **Send/receive socket buffer:** vùng bộ nhớ cục bộ để xếp dữ liệu gửi/nhận.

Lượng dữ liệu TCP có thể đưa vào mạng thường bị giới hạn bởi min(cwnd, rwnd), cùng các ràng buộc khác. Tăng receive buffer không tự tăng cwnd; tăng cwnd cũng không giúp nếu ứng dụng không đọc receive queue.

### 5.2. Kiểm tra buffer và memory

~~~bash
# Giới hạn mặc định/tối đa cho socket buffer trên Linux
sysctl net.core.rmem_default
sysctl net.core.rmem_max
sysctl net.core.wmem_default
sysctl net.core.wmem_max

# Dải autotuning TCP receive buffer
sysctl net.ipv4.tcp_rmem

# Dải autotuning TCP send buffer
sysctl net.ipv4.tcp_wmem

# Memory/queue theo socket
ss -m -tin
~~~

Trong ss -m, các trường như skmem có thể cho biết bộ nhớ đang dùng, mức được phép và giới hạn của socket theo định dạng phiên bản iproute2. Đọc man page ss(8) của hệ thống để hiểu từng cột.

### 5.3. Autotuning và SO_RCVBUF/SO_SNDBUF

Linux có thể tự điều chỉnh TCP receive buffer theo điều kiện kết nối trong giới hạn cấu hình. Việc đặt SO_RCVBUF hoặc SO_SNDBUF thủ công có thể ảnh hưởng autotuning và giới hạn hiệu lực.

Trên Linux, giá trị đọc lại qua getsockopt(SO_RCVBUF/SO_SNDBUF) có thể lớn gấp đôi giá trị ứng dụng yêu cầu vì kernel dành phần cho bookkeeping; giới hạn net.core.rmem_max/wmem_max cũng tác động đến giá trị. Đây là chi tiết implementation, không phải quy tắc portable cho mọi hệ điều hành.

Không tăng buffer chỉ vì throughput thấp. Trước tiên kiểm tra RTT, cwnd/rwnd, application read/write rate, socket memory và packet capture. Buffer lớn hơn có thể tăng khả năng hấp thụ burst nhưng cũng tăng queueing latency và memory pressure.

## 6. UDP receive queue và packet drop

UDP không có flow control transport để buộc sender giảm tốc khi receiver chậm. Nếu datagram đến nhanh hơn ứng dụng đọc, receive queue có thể đầy và kernel drop datagram mới. Sender có thể không biết datagram đã bị drop.

Các nguyên nhân thường gặp:

- Receiver không gọi recvfrom()/recvmsg() đủ nhanh.
- Một thread xử lý payload quá lâu trước khi đọc datagram tiếp theo.
- Receive buffer nhỏ so với burst size.
- CPU bị quá tải hoặc scheduling delay.
- Datagram rate quá cao, packet size lớn hoặc nhiều peer cùng gửi.
- NIC backlog, softnet backlog hoặc socket queue bị tràn trước khi ứng dụng nhận.

Kiểm tra:

~~~bash
# UDP socket và memory
ss -uanm

# UDP errors và receive buffer errors
nstat -az | grep -E 'Udp(InErrors|RcvbufErrors|SndbufErrors|InDatagrams|NoPorts)'

# Interface drop/error counters
ip -s link

# Network softnet statistics
cat /proc/net/softnet_stat
~~~

Tên counter và cách diễn giải có thể khác giữa kernel. UdpRcvbufErrors tăng là tín hiệu cần kiểm tra receive queue/buffer; nó không tự xác định packet bị mất ở interface hay do ứng dụng đọc chậm. Đối chiếu NIC counters, softnet stats, socket queue và capture.

### 6.1. SO_RXQ_OVFL

Linux hỗ trợ socket option SO_RXQ_OVFL để gửi ancillary data cho ứng dụng về số packet bị drop do socket receive queue overflow kể từ khi socket được tạo. Ứng dụng cần dùng recvmsg() và đọc control message (cmsg) đúng cách; recvfrom() đơn giản không cung cấp ancillary data này.

Counter này hữu ích để gắn drop với một socket cụ thể. Nó không đếm mọi loại loss trên đường truyền, không phát hiện packet bị drop trước khi đến socket queue và có thể wrap theo kích thước counter. Cần đọc delta giữa các mẫu và kết hợp sequence ID của protocol ứng dụng.

## 7. Ước lượng memory theo connection

Không nên lấy một con số cố định trên Internet làm memory cost của mọi TCP connection. Memory thực tế phụ thuộc kernel version, buffer autotuning, socket options, TLS/application state, traffic direction, RTT, queue depth và mức tải.

Có thể lập budget bằng phép đo:

1. Chạy service ở trạng thái idle với số connection đã biết.
2. Ghi memory process, kernel socket memory và FD count.
3. Tạo thêm một nhóm connection theo từng bước.
4. Đo chênh lệch memory sau khi hệ thống ổn định.
5. Lặp lại khi có traffic đại diện, vì buffer có thể tăng theo nhu cầu.
6. Tách memory user-space khỏi kernel socket memory nếu công cụ cho phép.

Ước lượng sơ bộ:

~~~text
total connection memory
    ≈ connection count × measured memory per connection
      + fixed process memory
      + worker/queue memory
      + safety headroom
~~~

Ví dụ: nếu phép đo trên workload đại diện cho thấy một connection tiêu thụ trung bình 48 KiB ở kernel và 12 KiB ở user-space, 5.000 connection tương đương khoảng 300 MiB cho phần này, chưa tính fixed memory, TLS state, queue và burst buffer. Đây chỉ là phép tính minh họa; hãy đo lại trên kernel và ứng dụng thực tế.

### 7.1. Headroom và giới hạn vận hành

Đặt capacity target thấp hơn giới hạn cứng để còn chỗ cho:

- Burst connection khi deploy/reconnect.
- Traffic spike và queue tạm thời.
- FD dùng cho log, health check, metrics và dependency.
- Kernel memory dành cho packet/connection.
- Worker restart hoặc rolling deployment khiến connection phân bố lệch.
- Connection chưa được dọn ngay sau timeout/close.

Nếu chỉ định cấu hình cho đúng số connection tối đa trong load test mà không có headroom, một spike nhỏ có thể đẩy hệ thống vào trạng thái lỗi dây chuyền.

## 8. Connection pool, worker pool và giới hạn concurrency

Giữ một connection TCP lâu hơn thường giảm chi phí handshake, TLS setup, ephemeral port churn và CPU. Connection pooling giúp tái sử dụng kết nối đến database hoặc service downstream, nhưng pool quá lớn có thể làm cạn FD và memory ở cả client lẫn server.

Worker pool giới hạn số tác vụ xử lý đồng thời. Nếu số connection lớn hơn worker count, dữ liệu có thể nằm trong socket receive buffer hoặc application queue chờ worker. Queue lớn không làm hệ thống xử lý nhanh hơn; nó chỉ trì hoãn thời điểm báo overload và làm latency tăng.

Các lựa chọn kiến trúc:

- **Thread-per-connection:** dễ hiểu nhưng thread stack, scheduler và context switching tăng theo connection.
- **Event loop/async I/O:** quản lý nhiều socket với ít thread hơn, nhưng cần tránh callback/blocking operation làm nghẽn event loop.
- **Bounded worker pool:** giới hạn concurrency và bảo vệ dependency phía sau.
- **Connection pool:** tái sử dụng connection đến dependency; đặt max size, idle timeout và acquisition timeout.
- **Admission control:** từ chối hoặc trì hoãn công việc mới khi hệ thống đã gần saturation.

Không chọn concurrency chỉ dựa vào số core. Tác vụ network có thể chờ I/O, nhưng phần xử lý CPU, TLS, serialization và database có thể là bottleneck. Đo throughput, queue depth, CPU và tail latency khi tăng worker từng bước.

## 9. Dùng Little’s Law để ước lượng concurrency

Little’s Law mô tả quan hệ giữa số công việc trung bình trong hệ thống (L), tốc độ đến/hoàn tất trung bình (λ) và thời gian lưu lại trung bình (W):

\\[
L = \\lambda W
\\]

Ví dụ, service xử lý trung bình 800 request/giây và mỗi request mất 50 ms (0,05 giây):

\\[
L = 800 \\times 0.05 = 40
\\]

Trung bình có khoảng 40 request đang nằm trong hệ thống ở steady state. Đây là concurrency trung bình theo các giả định của mô hình, không phải giới hạn worker tối ưu hay capacity tối đa.

Nếu queue tăng liên tục, arrival rate đang vượt service rate trong khoảng quan sát hoặc hệ thống chưa ở steady state. Tăng queue capacity chỉ làm tăng thời gian chờ; cần tăng service capacity, giảm arrival rate hoặc áp dụng admission control.

## 10. Queue sizing và backpressure

Queue hấp thụ burst ngắn khi consumer tạm thời chậm. Queue quá nhỏ có thể drop/reject sớm; queue quá lớn làm memory tăng và tail latency xấu đi.

Một cách ước lượng đơn giản cho queue burst:

~~~text
queue capacity (items)
    ≈ excess arrival rate (items/s) × burst duration (s)
~~~

Ví dụ, producer gửi 1.200 message/s trong khi consumer xử lý 1.000 message/s trong một burst 3 giây:

~~~text
excess rate = 1.200 - 1.000 = 200 items/s
needed burst buffer ≈ 200 × 3 = 600 items
~~~

Con số 600 chỉ hấp thụ burst đã giả định. Nếu overload kéo dài, queue tiếp tục tăng và cuối cùng đầy. Phải có giới hạn queue, policy khi đầy và metric queue age/depth.

Backpressure có thể được thực hiện bằng:

- TCP receive window tự giảm khi receive buffer đầy.
- Ứng dụng ngừng đọc socket tạm thời để điều tiết sender qua TCP.
- Bounded queue và giới hạn số task in-flight.
- Tạm dừng nhận request hoặc trả lỗi overload có thể retry.
- Rate limit theo client/tenant.
- UDP application protocol có credit, pacing hoặc feedback rate.

TCP flow control không bảo vệ toàn bộ pipeline. Nếu ứng dụng đọc socket nhanh rồi đẩy vô hạn vào queue nội bộ, receive buffer vẫn trống nhưng application memory có thể cạn. Backpressure phải xuyên suốt từ network socket đến worker và dependency.

## 11. Timeout, keepalive và connection lifetime

Connection tồn tại lâu có thể giữ FD, socket memory, TLS state và application session. Timeout giúp dọn connection không còn hữu ích, nhưng timeout quá ngắn có thể cắt client chậm hoặc mạng di động.

Phân biệt:

- **Connect timeout:** thời gian tối đa để thiết lập connection.
- **Read/write timeout:** giới hạn một thao tác I/O hoặc khoảng không có tiến triển.
- **Request deadline:** ngân sách tổng cho một request, thường bao gồm queue và xử lý.
- **Idle timeout:** thời gian connection không có hoạt động ứng dụng trước khi đóng.
- **TCP keepalive:** probe ở tầng TCP để phát hiện peer/path không phản hồi sau thời gian idle; cấu hình mặc định có thể khá dài.
- **Application heartbeat:** message ở tầng ứng dụng, có thể kiểm tra cả liveness và trạng thái protocol theo định nghĩa riêng.

TCP keepalive không thay thế request timeout và không xác nhận ứng dụng đang xử lý khỏe mạnh. Một process có thể trả lời TCP ACK nhưng worker bị treo. Health check ứng dụng cần kiểm tra đúng dependency và trạng thái cần thiết.

Đặt connection lifetime và idle timeout có phối hợp với load balancer, NAT, proxy và server. Nếu middlebox có idle timeout ngắn hơn endpoint, connection có thể bị xóa state giữa đường dù hai process vẫn nghĩ socket đang mở.

## 12. TCP backlog và connection storm

Khi service restart hoặc deploy, nhiều client có thể reconnect gần như đồng thời. Connection storm làm tăng SYN rate, accept rate, TLS handshake CPU và worker initialization. Backlog lớn có thể hấp thụ burst ngắn, nhưng không thay thế năng lực accept/handshake.

Biện pháp:

- Client reconnect bằng exponential backoff và jitter.
- Giới hạn số reconnect đồng thời.
- Dùng health/readiness gate để chỉ gửi traffic khi service đã sẵn sàng.
- Warm up dependency và connection pool theo tốc độ có kiểm soát.
- Theo dõi SYN rate, accept rate, ListenOverflows và TLS handshake latency.
- Dùng load shedding khi worker queue hoặc FD usage vượt ngưỡng.

Không tăng backlog mà không đo tốc độ accept. Nếu ứng dụng accept 100 connection/s nhưng client tạo 5.000 connection/s kéo dài, queue sẽ đầy dù backlog được tăng.

## 13. UDP capacity: packet rate và receive path

UDP workload thường bị giới hạn bởi packet rate và chi phí xử lý mỗi datagram, không chỉ bởi bit rate. Nhiều datagram nhỏ có thể tạo interrupt/softirq và syscall overhead lớn dù tổng Mbit/s không cao.

Các yếu tố cần đo:

- Datagrams per second (pps) và bytes per second.
- Kích thước datagram và phân bố kích thước.
- Số peer/flow và cách socket được phân phối.
- NIC RX queue, CPU affinity và softirq utilization.
- Socket receive queue và SO_RXQ_OVFL.
- Thời gian xử lý mỗi datagram và application queue depth.
- UDP errors, fragmentation và ICMP feedback nếu có.

Nếu một socket UDP nhận traffic từ nhiều core/NIC queue, một receiver thread đơn có thể trở thành bottleneck. Có thể cân nhắc nhiều socket, SO_REUSEPORT, worker sharding hoặc packet steering, nhưng cần benchmark và kiểm tra semantics phân phối peer.

### 13.1. Kích thước datagram và MTU

Datagram lớn hơn path MTU có thể bị phân mảnh IP ở một số đường đi; mất một fragment có thể làm toàn bộ datagram không thể tái lắp. Một số network/firewall chặn fragment. Datagrams quá lớn cũng tăng buffer footprint và chi phí copy.

Đặt payload size dựa trên path MTU và overhead IP/UDP/tunnel. Với IPv4 Ethernet MTU 1500, payload UDP tối đa không phân mảnh thường nhỏ hơn 1472 byte nếu không có IP options/tunnel; với IPv6 và encapsulation, giới hạn khác. Đừng hard-code 1472 cho mọi mạng; path MTU discovery và tunnel overhead cần được tính.

## 14. Giới hạn và queue trên Linux: bộ lệnh kiểm tra

Các lệnh sau chủ yếu đọc trạng thái hiện tại:

~~~bash
# Socket summary và trạng thái TCP
ss -s
ss -lnt
ss -tan state established
ss -uanm

# Memory theo socket
ss -m -tin

# FD limit của shell và process
ulimit -n
cat /proc/1234/limits

# Port range và buffer settings
sysctl net.ipv4.ip_local_port_range
sysctl net.core.rmem_max net.core.wmem_max
sysctl net.ipv4.tcp_rmem net.ipv4.tcp_wmem

# TCP/UDP counters
nstat -az

# Interface counters
ip -s link
~~~

Thay PID ví dụ bằng process thực tế. Các file /proc và counter có thể không tồn tại hoặc bị giới hạn quyền trong container. Ghi lại timestamp và delta giữa hai lần đọc; giá trị tích lũy đơn lẻ không cho biết tốc độ lỗi.

## 15. Dấu hiệu cạn tài nguyên và cách phân biệt

| Triệu chứng | Bằng chứng cần kiểm tra | Khả năng |
|---|---|---|
| accept() báo Too many open files | FD count, /proc/PID/limits, EMFILE | Process chạm RLIMIT_NOFILE |
| Hệ thống báo file table overflow | /proc/sys/fs/file-nr, ENFILE | Kernel file table chịu áp lực |
| TCP connection timeout khi tải tăng | SYN/accept queue, ListenOverflows, CPU, packet capture | Backlog/accept path hoặc network drop |
| Client nhận connection refused | RST, listener state, bind address/port | Không có listener hoặc endpoint chủ động từ chối |
| UDP datagram thiếu ở receiver | UdpRcvbufErrors, SO_RXQ_OVFL, NIC/softnet counters | Receive queue hoặc packet processing overload |
| Memory tăng theo connection | ss -m, process RSS, socket count | Socket buffer hoặc application session tăng |
| Outbound connect thất bại khi churn cao | ephemeral range, TIME_WAIT, NAT mapping | Áp lực port/tuple hoặc NAT capacity |
| p99 tăng nhưng throughput không tăng | queue depth/age, worker saturation, cwnd/rwnd, CPU | Queueing hoặc bottleneck downstream |
| CLOSE_WAIT tăng kéo dài | ss state, FD owner, app cleanup logs | Ứng dụng chưa đóng socket sau EOF |
| UDP send success nhưng receiver thiếu data | sequence ID và receiver counters | Send API thành công không bảo đảm delivery |

Không kết luận cạn tài nguyên chỉ từ một triệu chứng. Ví dụ connection timeout có thể do firewall drop, route hoặc server overload. Hãy kết hợp socket state, counters, logs và capture ở nhiều điểm.

## 16. Thiết kế capacity limit và overload policy

Một dịch vụ nên định nghĩa giới hạn rõ ràng cho:

- Tổng connection TCP và connection theo tenant/client.
- Số request in-flight trên mỗi connection.
- Tổng worker và queue capacity.
- Connection pool đến database/downstream.
- UDP datagram rate và maximum payload size.
- Tổng memory cho queue, cache và session state.
- FD usage và ngưỡng cảnh báo.
- Thời gian chờ queue, connect, read/write và request deadline.

Khi đạt giới hạn, hệ thống cần phản ứng có chủ đích:

- Từ chối connection/request mới bằng cách phù hợp với protocol.
- Trả status overload hoặc retry-after ở tầng ứng dụng nếu có thể.
- Drop UDP datagram theo policy có log/counter thay vì làm cạn memory.
- Ưu tiên traffic quan trọng hoặc tenant có quota rõ ràng.
- Giảm tốc producer hoặc yêu cầu client backoff.
- Bảo vệ health check và control plane để vẫn quản trị được khi data plane quá tải.

Không để queue vô hạn. Queue vô hạn biến overload thành latency không giới hạn và memory exhaustion. Một bounded queue giúp hệ thống fail sớm, đo được và phục hồi có kiểm soát.

## 17. Cảnh báo, ngưỡng và headroom

Không nên chỉ cảnh báo khi đã chạm giới hạn cứng. Theo dõi xu hướng và đặt nhiều mức:

| Metric | Cảnh báo sớm ví dụ | Ngưỡng cần hành động ví dụ |
|---|---:|---:|
| FD usage / limit | > 70% | > 85% |
| Accept queue occupancy | > 60% kéo dài | > 85% hoặc overflow tăng |
| UDP receive drops | delta tăng liên tục | vượt error budget |
| Socket memory | tăng nhanh theo connection | chạm memory budget |
| Worker queue age | vượt latency budget một phần | request deadline thường xuyên bị vượt |
| Connection count | > 70% capacity đã kiểm chứng | > 85% capacity hoặc reject tăng |

Các phần trăm là ví dụ để thiết kế dashboard, không phải chuẩn chung. Đặt threshold dựa trên capacity test và thời gian cần để scale/mitigate. Cảnh báo nên có rate/delta và duration để tránh báo động do spike rất ngắn.

Headroom cần đủ để chịu burst, rolling deployment, reconnect storm và một phần node/worker bị mất. Capacity plan phải xét cả tình huống traffic dồn sang các instance còn lại khi một instance hỏng.

## 18. Quy trình capacity test

1. Xác định profile TCP/UDP đại diện: connection count, payload size, request/packet rate và thời lượng.
2. Định nghĩa correctness, latency, goodput, loss và timeout budget.
3. Đo baseline khi tải thấp: FD, RSS, socket memory, queue, CPU và counters.
4. Tăng connection theo từng bước và giữ workload ổn định ở mỗi mức.
5. Ghi resource per connection và per request/datagram.
6. Tăng request rate hoặc packet rate riêng để tìm service-rate bottleneck.
7. Theo dõi p95/p99, queue age, retransmission, UDP drop và dependency saturation.
8. Thử burst/reconnect có kiểm soát và kiểm tra recovery.
9. Dừng tăng tải khi chạm safety limit hoặc có dấu hiệu ảnh hưởng môi trường dùng chung.
10. Lặp lại sau khi thay đổi buffer, backlog, worker hoặc pool size; chỉ thay một nhóm biến mỗi lần.
11. Xác định sustainable capacity thấp hơn điểm bắt đầu saturation.
12. Đặt operational limit và alert có headroom so với giới hạn cứng.

Không chạy capacity test trên production nếu chưa có cửa sổ, phạm vi và mức tải được phê duyệt. Bài lab nên dùng namespace, host hoặc môi trường staging cô lập.

## 19. Ví dụ lập bảng capacity

Giả sử load test đo được một service TCP ở các mức connection sau:

| Connection đồng thời | FD/process | Socket memory quan sát | p99 request latency | Goodput | Ghi chú |
|---:|---:|---:|---:|---:|---|
| 500 | 620 | 90 MiB | 35 ms | 120 Mbit/s | Ổn định |
| 1.000 | 1.120 | 175 MiB | 42 ms | 220 Mbit/s | Ổn định |
| 2.000 | 2.120 | 360 MiB | 78 ms | 310 Mbit/s | Queue bắt đầu tăng |
| 3.000 | 3.120 | 620 MiB | 210 ms | 315 Mbit/s | Throughput gần bão hòa |

Trong ví dụ, tăng connection từ 2.000 lên 3.000 chỉ cải thiện goodput rất ít nhưng p99 latency tăng mạnh. Sustainable limit có thể được đặt thấp hơn 3.000 để giữ headroom và latency budget. Đây là dữ liệu giả định nhằm minh họa cách đọc capacity curve; số thực tế phải được đo trên service và môi trường của bạn.

## 20. Những nhầm lẫn thường gặp

- **“listen backlog là giới hạn tổng connection.”** Nó chủ yếu liên quan hàng đợi kết nối chờ accept; active connection là trạng thái khác.
- **“Tăng backlog sẽ tăng capacity.”** Nó hấp thụ burst ngắn; không tăng tốc accept hoặc worker.
- **“Một TCP connection chỉ tốn một FD.”** FD chỉ là một phần; kernel socket memory, TLS và application state cũng tiêu thụ tài nguyên.
- **“Tăng SO_RCVBUF luôn tăng throughput.”** Buffer lớn có thể tăng memory và queueing latency; cần đo bottleneck.
- **“rwnd và cwnd là một.”** rwnd do receiver quảng bá; cwnd do sender congestion control quản lý.
- **“UDP send thành công nghĩa receiver nhận.”** UDP không có ACK mặc định; cần sequence ID/response/counters.
- **“UDP không có connection nên không có resource state.”** Socket, queue, peer table và application session vẫn tiêu thụ tài nguyên.
- **“TIME_WAIT là leak.”** Đây là trạng thái TCP bình thường; cần xem connection churn và port pressure trước khi thay đổi.
- **“Tăng worker luôn làm nhanh hơn.”** Worker quá nhiều có thể gây context switching, contention và quá tải downstream.
- **“Queue càng lớn càng tốt.”** Queue lớn có thể che overload và làm latency tăng; dùng bounded queue và backpressure.
- **“Một counter tăng chỉ rõ nguyên nhân.”** Cần delta, phạm vi counter và bằng chứng từ socket/app/capture.

## 21. Checklist vận hành

1. Có budget FD cho listening socket, active connection, dependency và headroom.
2. Có capacity target cho active connection, accept queue và SYN handling.
3. Theo dõi ephemeral port range, TIME_WAIT và NAT mapping nếu có outbound churn.
4. Đo socket memory thực tế thay vì giả định mọi connection có cùng buffer size.
5. Phân biệt rwnd, cwnd và socket buffer.
6. Với UDP, theo dõi packet rate, receive queue drop và sequence gap.
7. Dùng bounded worker pool, connection pool và application queue.
8. Đặt connect/read/write/idle/request timeout theo semantics.
9. Có backpressure, rate limit và overload response rõ ràng.
10. Đặt alert sớm cho FD, queue, memory, drop và connection count.
11. Chạy capacity test theo từng bước, có baseline và safety limit.
12. Có quy trình rollback cho thay đổi sysctl, firewall và network shaping.

## 22. Ghi nhớ

Dung lượng kết nối là kết quả của FD, socket memory, backlog, ephemeral port, worker, queue, CPU và application state. Với TCP, phân biệt SYN queue, accept queue và active connection; listen backlog không phải tổng connection tối đa. Send/receive buffer là vùng nhớ của socket, receive window do receiver quảng bá và congestion window do sender quản lý. Với UDP, receive queue có thể overflow vì transport không tự điều tiết sender; đo packet rate, SO_RXQ_OVFL và sequence gap để tìm drop.

Capacity plan phải dựa trên phép đo per-connection/per-workload, có headroom và bounded queue. Tăng backlog, buffer, FD limit hoặc worker count chỉ giải quyết đúng loại giới hạn tương ứng; thay đổi một tham số mà không đo memory, queue age, latency và downstream có thể chuyển bottleneck sang nơi khác. Dùng ss, sysctl, nstat, /proc, application metrics và packet capture để xác định giới hạn đang bị chạm trước khi điều chỉnh.
