# Kích thước bộ đệm socket và giới hạn tự điều chỉnh

Socket có bộ đệm gửi và nhận do hệ điều hành quản lý. Bộ đệm gửi giữ dữ liệu ứng dụng đã giao cho kernel nhưng chưa được xử lý hết; bộ đệm nhận giữ dữ liệu đã đến socket và đang chờ ứng dụng đọc. Kích thước bộ đệm ảnh hưởng đến khả năng hấp thụ burst, thông lượng trên đường truyền có RTT cao, mức sử dụng bộ nhớ và độ trễ hàng đợi.

Ứng dụng có thể đọc hoặc yêu cầu kích thước buffer qua các socket options như **SO_SNDBUF** và **SO_RCVBUF**. Trên Linux, TCP còn có cơ chế tự điều chỉnh receive buffer dựa trên tốc độ đọc của ứng dụng và điều kiện mạng. Kernel áp dụng giới hạn hệ thống để tránh một socket hoặc một tiến trình chiếm quá nhiều bộ nhớ. Việc đặt buffer lớn tùy tiện có thể làm tăng bộ nhớ và latency mà không cải thiện throughput.

Bài học này giải thích vai trò của send/receive buffer, cách ước lượng kích thước theo bandwidth-delay product, mối quan hệ với TCP receive window và congestion window, cách Linux tự điều chỉnh buffer, các sysctl liên quan, cách đặt và đọc socket options, cùng cách chẩn đoán UDP drops và áp lực bộ nhớ.

## 1. Socket buffer nằm ở đâu?

Khi ứng dụng gọi send() hoặc sendto(), dữ liệu được chuyển từ user space vào đường gửi của kernel. Khi packet đến máy nhận, kernel xử lý IP và TCP/UDP rồi xếp dữ liệu vào receive queue của socket để ứng dụng đọc.

~~~text
Ứng dụng gửi
    |
    | send() / sendto()
    v
Kernel socket send buffer
    |
    v
TCP hoặc UDP -> IP -> qdisc -> driver/NIC
    |
    v
Mạng
    |
    v
NIC/driver -> IP -> TCP hoặc UDP
    |
    v
Kernel socket receive buffer
    |
    | recv() / recvfrom()
    v
Ứng dụng nhận
~~~

Buffer socket là vùng quản lý hàng đợi ở kernel, không đơn giản là một mảng payload có đúng số byte mà ứng dụng yêu cầu. Kernel còn phải quản lý metadata, cấu trúc packet, accounting và bộ nhớ phụ trợ. Vì vậy, dung lượng cấu hình không đồng nghĩa với số byte payload có thể xếp hàng chính xác.

### Send buffer

Send buffer nhận byte hoặc datagram từ ứng dụng. Với TCP, dữ liệu có thể cần được giữ lại cho đến khi được ACK để phục vụ retransmission. Nếu mạng chậm hoặc peer không đọc dữ liệu, buffer có thể đầy. Khi đó:

- Blocking send() có thể phải chờ thêm chỗ trống.
- Non-blocking send() có thể gửi một phần hoặc trả EAGAIN/EWOULDBLOCK.
- TCP có thể bị giới hạn bởi congestion control, receive window hoặc tốc độ NIC.

### Receive buffer

Receive buffer giữ dữ liệu đã đến socket nhưng ứng dụng chưa đọc. Nếu ứng dụng đọc chậm:

- TCP có thể quảng bá receive window nhỏ dần hoặc zero window để sender giảm/ngừng gửi dữ liệu mới.
- UDP có thể drop datagram khi receive queue không còn chỗ.
- Bộ nhớ socket có thể tăng và cạnh tranh với các socket khác.

Buffer lớn hơn có thể hấp thụ burst dài hơn, nhưng nếu ứng dụng liên tục đọc chậm, buffer lớn chỉ trì hoãn thời điểm đầy và cho phép nhiều dữ liệu chờ lâu hơn.

## 2. SO_SNDBUF và SO_RCVBUF

Hai socket options phổ biến:

| Socket option | Hướng | Mục đích |
|---|---|---|
| SO_SNDBUF | Gửi | Đặt hoặc truy vấn giới hạn buffer gửi của socket |
| SO_RCVBUF | Nhận | Đặt hoặc truy vấn giới hạn buffer nhận của socket |

Ứng dụng dùng setsockopt() để yêu cầu giá trị và getsockopt() để đọc giá trị hiện hành:

~~~c
int requested = 256 * 1024;

if (setsockopt(fd, SOL_SOCKET, SO_RCVBUF,
               &requested, sizeof(requested)) == -1) {
    perror("setsockopt SO_RCVBUF");
}

int actual = 0;
socklen_t actual_len = sizeof(actual);
if (getsockopt(fd, SOL_SOCKET, SO_RCVBUF,
               &actual, &actual_len) == -1) {
    perror("getsockopt SO_RCVBUF");
} else {
    printf("receive buffer reported by kernel: %d bytes\n", actual);
}
~~~

Đây là ví dụ POSIX phổ biến. Giá trị trả về và cách kernel diễn giải kích thước có thể khác theo hệ điều hành. Không nên giả định giá trị được yêu cầu luôn được chấp nhận nguyên vẹn; hãy đọc lại bằng getsockopt().

Có thể đặt cả send và receive buffer:

~~~c
int send_size = 256 * 1024;
int recv_size = 512 * 1024;

setsockopt(fd, SOL_SOCKET, SO_SNDBUF,
           &send_size, sizeof(send_size));
setsockopt(fd, SOL_SOCKET, SO_RCVBUF,
           &recv_size, sizeof(recv_size));
~~~

Trong chương trình thực tế, phải kiểm tra lỗi từng lời gọi và đọc lại cả hai giá trị sau khi cấu hình. Cũng cần đặt socket options vào đúng thời điểm; một số tùy chọn có tác động khác nếu đặt trước hoặc sau khi TCP connection đã được thiết lập.

## 3. Linux xử lý kích thước được yêu cầu như thế nào?

Trên Linux, SO_RCVBUF và SO_SNDBUF có quy tắc đặc biệt: kernel thường nhân đôi giá trị ứng dụng yêu cầu để dành chỗ cho overhead quản lý nội bộ. Vì vậy, getsockopt() có thể trả về giá trị lớn gấp đôi giá trị đã yêu cầu.

Ví dụ, ứng dụng yêu cầu 256 KiB. Giá trị getsockopt() báo lại có thể gần 512 KiB, nếu giới hạn hệ thống cho phép. Đây là accounting của kernel, không có nghĩa ứng dụng chắc chắn xếp được 512 KiB payload thuần vào socket.

Giá trị yêu cầu còn bị giới hạn bởi sysctl hệ thống:

- net.core.rmem_max: giới hạn cho SO_RCVBUF do ứng dụng yêu cầu.
- net.core.wmem_max: giới hạn cho SO_SNDBUF do ứng dụng yêu cầu.
- net.core.rmem_default: giá trị mặc định chung của receive buffer cho các loại socket áp dụng giá trị core default.
- net.core.wmem_default: giá trị mặc định chung của send buffer cho các loại socket áp dụng giá trị core default.

Với TCP trên Linux, giá trị mặc định trong tcp_rmem và tcp_wmem được dùng cho TCP thay cho việc lấy trực tiếp core default. UDP và các loại socket khác có quy tắc mặc định riêng theo kernel.

Đối với SO_RCVBUF/SO_SNDBUF thông thường, ứng dụng không thể vượt giới hạn tương ứng chỉ bằng cách truyền số lớn hơn vào setsockopt(). Linux có các tùy chọn đặc quyền như SO_RCVBUFFORCE và SO_SNDBUFFORCE, nhưng chúng cần quyền CAP_NET_ADMIN và không nên dùng trong ứng dụng thông thường.

Đừng so sánh trực tiếp giá trị getsockopt() giữa Linux và Windows hoặc BSD. Hệ điều hành có thể áp dụng accounting, giới hạn và cơ chế tự điều chỉnh khác nhau.

## 4. Bandwidth-delay product (BDP) cho biết cần bao nhiêu dữ liệu đang bay

Một đường truyền có băng thông cao nhưng RTT lớn cần đủ dữ liệu đang lưu thông để giữ đường truyền bận. Đại lượng thường dùng để ước lượng là **Bandwidth-Delay Product (BDP)**:

\[
BDP = Bandwidth \times RTT
\]

Nếu bandwidth tính bằng bit/giây và RTT tính bằng giây, BDP thu được là bit. Chia cho 8 để đổi sang byte.

Ví dụ đường truyền có:

- Băng thông: 1 Gbit/s.
- RTT: 40 ms = 0,04 s.

\[
BDP = 1{,}000{,}000{,}000 \times 0.04
     = 40{,}000{,}000\ bits
     = 5{,}000{,}000\ bytes
\]

Khoảng 5 MB dữ liệu cần có thể đang lưu thông để lấp đầy đường truyền ở tốc độ 1 Gbit/s với RTT 40 ms.

BDP là điểm khởi đầu để hiểu cửa sổ cần thiết, không phải giá trị SO_RCVBUF bắt buộc. Throughput TCP thực tế còn phụ thuộc congestion window, receive window, tốc độ ứng dụng đọc/ghi, packet loss, pacing, CPU, NIC, giới hạn bộ nhớ và nhiều yếu tố khác.

### So sánh hai đường truyền

| Băng thông | RTT | BDP xấp xỉ |
|---:|---:|---:|
| 100 Mbit/s | 10 ms | 125 KB |
| 100 Mbit/s | 100 ms | 1,25 MB |
| 1 Gbit/s | 10 ms | 1,25 MB |
| 1 Gbit/s | 40 ms | 5 MB |
| 10 Gbit/s | 40 ms | 50 MB |

Đường truyền càng nhanh và RTT càng lớn thì lượng dữ liệu cần nằm trong flight càng cao. Nếu cửa sổ nhỏ hơn nhiều so với BDP, sender có thể phải chờ ACK trước khi gửi thêm, khiến đường truyền không được sử dụng hết.

## 5. TCP receive window và congestion window

Throughput TCP thường bị giới hạn bởi cả receive window (rwnd) và congestion window (cwnd):

- **rwnd** do receiver quảng bá, phản ánh lượng buffer nhận mà receiver hiện có thể tiếp nhận.
- **cwnd** do sender điều khiển bằng congestion control, giới hạn lượng dữ liệu sender được phép giữ trong mạng để tránh gây tắc nghẽn.

Một cách nhìn khái quát là lượng dữ liệu đang bay bị giới hạn bởi giá trị nhỏ hơn giữa rwnd và cwnd, cùng với các giới hạn khác của sender:

\[
FlightSize \leq \min(rwnd,\ cwnd)
\]

Nếu ứng dụng receiver không đọc socket, receive buffer dần đầy và rwnd có thể giảm. Tăng buffer có thể giúp hấp thụ thêm dữ liệu trước khi quảng bá cửa sổ nhỏ, nhưng không sửa được việc ứng dụng liên tục đọc chậm.

Nếu cwnd nhỏ do kết nối mới, mất packet hoặc thuật toán congestion control, tăng SO_RCVBUF không tự làm cwnd lớn hơn. Ngược lại, nếu rwnd là nút thắt thì tăng receive buffer hoặc cải thiện tốc độ đọc có thể giúp throughput.

### Receive buffer không phải receive window

SO_RCVBUF là giới hạn/quy mô buffer socket. TCP receive window là lượng dữ liệu receiver hiện quảng bá cho peer. Hai giá trị liên quan nhưng không giống nhau:

- Kernel cần bộ nhớ cho packet và metadata, không chỉ payload.
- Một phần buffer đã được sử dụng bởi dữ liệu chưa đọc.
- Window có thể thay đổi theo occupancy và chính sách TCP.
- Window scaling ảnh hưởng cách biểu diễn window trong TCP header.

Vì vậy, không nên lấy số SO_RCVBUF rồi cho rằng peer sẽ luôn nhìn thấy đúng số byte đó trong trường Window.

## 6. TCP Window Scaling

Trường Window trong TCP header cơ bản chỉ rộng 16 bit. Nếu chỉ dùng trực tiếp, cửa sổ tối đa biểu diễn được 65.535 byte, quá nhỏ với nhiều đường truyền tốc độ cao và RTT lớn.

**TCP Window Scaling** được định nghĩa trong RFC 7323. Hai đầu thương lượng scale factor trong SYN và SYN-ACK. Sau khi thương lượng, giá trị Window trong các TCP segment sau handshake được dịch trái theo scale factor tương ứng để biểu diễn receive window lớn hơn.

Điểm cần nhớ:

- Window scaling phải được thương lượng trong handshake.
- Không thể bật scale factor mới giữa một kết nối đã thiết lập.
- Cả hai phía có thể dùng scale factor khác nhau cho cửa sổ mà mình quảng bá.
- Tăng SO_RCVBUF sau khi kết nối đã thiết lập không thể làm thay đổi việc window scaling đã thương lượng hay chưa.
- Một packet capture chỉ bắt đầu giữa phiên có thể không đủ dữ liệu để biết scale factor; cần xem SYN/SYN-ACK.

Với kết nối tốc độ cao, RTT lớn, window scaling là điều kiện quan trọng để TCP dùng receive window vượt quá giới hạn 16 bit.

## 7. Linux TCP receive buffer autotuning

Linux có thể tự điều chỉnh TCP receive buffer để thích ứng với tốc độ dữ liệu đến và cách ứng dụng tiêu thụ dữ liệu. Cơ chế này thường được gọi là **receive buffer autotuning**.

Các tham số TCP thường gặp:

~~~bash
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_moderate_rcvbuf
~~~

net.ipv4.tcp_rmem chứa ba giá trị:

| Vị trí | Ý nghĩa |
|---|---|
| min | Mức tối thiểu cho receive buffer TCP |
| default | Giá trị mặc định ban đầu cho TCP receive buffer |
| max | Mức tối đa mà autotuning có thể tăng đến theo cấu hình |

tcp_moderate_rcvbuf bật hoặc tắt cơ chế tự điều chỉnh receive buffer TCP trên Linux. Khi bật, kernel có thể tăng buffer khi cần để theo kịp đường truyền, trong giới hạn được cấu hình.

Autotuning giúp tránh phải đặt một buffer cực lớn cho mọi socket. Một kết nối LAN RTT thấp có thể không cần buffer như một kết nối WAN tốc độ cao. Kernel có thể điều chỉnh theo đặc tính của socket thay vì buộc tất cả connection dùng cùng một giá trị cố định.

Nếu ứng dụng tự đặt SO_RCVBUF trên Linux, cơ chế receive buffer autotuning cho socket đó bị vô hiệu hóa; giá trị ứng dụng đặt trở thành giới hạn buffer của socket. Vì vậy, chỉ đặt thủ công khi đã đo được nhu cầu cụ thể và hiểu tác động lên autotuning.

## 8. Linux TCP send buffer và giới hạn hệ thống

Linux có bộ ba giá trị cho TCP send buffer:

~~~bash
sysctl net.ipv4.tcp_wmem
~~~

Các vị trí tương ứng:

| Vị trí | Ý nghĩa |
|---|---|
| min | Mức tối thiểu |
| default | Giá trị mặc định ban đầu |
| max | Giới hạn tự điều chỉnh theo cấu hình |

Kernel có thể quản lý send buffer theo nhu cầu của TCP. Nếu ứng dụng đặt SO_SNDBUF rõ ràng trên Linux, cơ chế tự điều chỉnh send buffer cho socket đó bị vô hiệu hóa và giá trị ứng dụng đặt trở thành giới hạn được áp dụng.

Đừng nhầm:

- net.core.wmem_max giới hạn yêu cầu SO_SNDBUF thông thường.
- net.ipv4.tcp_wmem xác định min/default/max cho TCP send buffer.
- Congestion window là giới hạn dữ liệu đang bay do congestion control quản lý.
- Send buffer lớn không đồng nghĩa TCP được phép đưa toàn bộ dữ liệu đó lên mạng ngay lập tức.

## 9. UDP receive buffer và packet drops

UDP không có ACK hay flow control ở tầng vận chuyển để yêu cầu sender giảm tốc khi receiver bận. Nếu datagram đến nhanh hơn tốc độ ứng dụng đọc và receive queue đầy, kernel có thể drop datagram.

SO_RCVBUF lớn hơn có thể hấp thụ burst dài hơn, nhưng:

- Không ngăn được mất packet trên mạng.
- Không bảo đảm receiver đọc kịp về lâu dài.
- Không tạo retransmission hoặc backpressure UDP.
- Tăng bộ nhớ tiêu thụ trên mỗi socket.
- Có thể làm datagram nằm chờ lâu hơn trước khi ứng dụng xử lý.

Linux có các tham số liên quan đến UDP memory:

~~~bash
sysctl net.ipv4.udp_mem
sysctl net.ipv4.udp_rmem_min
sysctl net.core.rmem_max
~~~

udp_mem là bộ ba ngưỡng quản lý bộ nhớ UDP toàn hệ thống theo đơn vị trang nhớ: mức thấp, áp lực và mức tối đa. udp_rmem_min xác định lượng receive buffer tối thiểu có thể được giữ cho mỗi socket UDP trong một số điều kiện áp lực. Ý nghĩa và cách áp dụng cụ thể phụ thuộc kernel.

Với UDP receiver, nên đo drop thực tế và tốc độ đọc trước khi tăng SO_RCVBUF. Nếu sender duy trì tốc độ cao hơn khả năng xử lý, buffer lớn chỉ trì hoãn lúc drop xuất hiện.

## 10. Quan sát UDP receive queue drops

Linux có thể cung cấp ancillary data về số packet bị drop tại socket qua tùy chọn SO_RXQ_OVFL. Ứng dụng bật tùy chọn này và dùng recvmsg() để nhận control message chứa bộ đếm drop tích lũy 32 bit.

Ví dụ bật tùy chọn:

~~~c
int enabled = 1;
if (setsockopt(fd, SOL_SOCKET, SO_RXQ_OVFL,
               &enabled, sizeof(enabled)) == -1) {
    perror("setsockopt SO_RXQ_OVFL");
}
~~~

Khi gọi recvmsg(), ứng dụng cần cấp vùng control buffer đủ lớn và duyệt ancillary data để tìm cmsg có level SOL_SOCKET, type SO_RXQ_OVFL. Giá trị được trả là bộ đếm drop tích lũy mà kernel ghi nhận cho socket; ứng dụng có thể so sánh các mẫu liên tiếp để tính số drop mới trong khoảng thời gian.

SO_RXQ_OVFL là tính năng Linux, không phải API portable trên mọi hệ điều hành. Nó cũng chỉ cho biết drop ở receive queue của socket; không đo toàn bộ packet loss trên mạng hoặc drop ở NIC, qdisc hay router.

## 11. Đặt buffer trước hay sau connect()?

Với TCP, thời điểm đặt socket options có thể ảnh hưởng đến cách kernel dùng chúng:

- Đặt SO_RCVBUF trước connect() hoặc trước khi accept() tạo socket kết nối có thể giúp cấu hình áp dụng từ đầu.
- Với listening socket, tùy chọn được đặt trước accept có thể được kế thừa bởi socket kết nối trên một số hệ điều hành; cần kiểm tra tài liệu nền tảng.
- Đặt sau connect() có thể thay đổi giới hạn buffer hiện hành nhưng không thể quay lại thương lượng window scaling trong handshake.
- Đặt SO_SNDBUF sau khi kết nối đã chạy có thể ảnh hưởng lượng dữ liệu kernel xếp hàng và cơ chế quản lý buffer.

Không nên giả định socket trả về từ accept() sẽ luôn có đúng mọi tùy chọn mà listening socket đã đặt. Hãy đọc lại các giá trị trên socket kết nối thực tế bằng getsockopt().

## 12. Đọc giá trị buffer trên Linux

Các lệnh sau giúp xem giới hạn mặc định và giới hạn TCP:

~~~bash
sysctl net.core.rmem_default
sysctl net.core.rmem_max
sysctl net.core.wmem_default
sysctl net.core.wmem_max
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_wmem
sysctl net.ipv4.tcp_moderate_rcvbuf
~~~

Đối với UDP:

~~~bash
sysctl net.ipv4.udp_mem
sysctl net.ipv4.udp_rmem_min
~~~

Các giá trị là cấu hình của máy đang chạy; không nên sao chép một bộ giá trị từ máy khác mà chưa xem RAM, số socket, băng thông, RTT và tải ứng dụng.

## 13. Quan sát socket bằng ss

Lệnh ss có thể hiển thị trạng thái socket và thông tin memory:

~~~bash
ss -m
ss -t -m -i
ss -u -m
~~~

Tùy phiên bản iproute2 và kernel, phần memory có thể hiển thị các trường như:

- r: receive memory đang được socket sử dụng.
- rb: giới hạn receive buffer.
- t: memory được giữ để gửi.
- tb: giới hạn send buffer.
- f: memory dành cho các cấu trúc/metadata phụ trợ.
- w: memory đang được socket giữ trong hàng đợi gửi.
- d: số byte drop được ghi nhận ở socket nếu kernel cung cấp.

Tên và ý nghĩa chi tiết của các trường có thể thay đổi theo phiên bản. Hãy đối chiếu với tài liệu ss trên hệ thống đang dùng.

Với TCP, ss -ti còn có thể hiển thị RTT, retransmission, congestion window và thông tin TCP khác. Các chỉ số này giúp phân biệt buffer nhỏ với congestion window nhỏ, RTT cao hoặc ứng dụng đọc chậm.

## 14. Buffer lớn có thể tăng latency

Tăng buffer giúp hấp thụ nhiều dữ liệu hơn, nhưng cũng cho phép hàng đợi tích tụ lâu hơn. Nếu ứng dụng không tiêu thụ kịp, packet có thể chờ trong kernel trước khi được xử lý.

Hiện tượng queueing delay kéo dài có thể góp phần gây **bufferbloat**:

- Throughput đo được vẫn cao nhưng thời gian phản hồi tăng.
- Interactive request phải chờ sau một lượng lớn dữ liệu bulk.
- RTT tăng mạnh khi đường truyền bận.
- Ứng dụng thời gian thực bị trễ dù packet không bị drop.

Một buffer phù hợp cần đủ để tránh starvation và hấp thụ burst, nhưng không nên lớn hơn nhu cầu thực tế một cách vô hạn. Với ứng dụng tương tác, queue nhỏ và backpressure đúng lúc thường tốt hơn một buffer khổng lồ.

## 15. Tính toán buffer theo BDP và số kết nối

BDP giúp ước lượng lượng dữ liệu cần trong flight cho một luồng. Nhưng khi có nhiều connection đồng thời, bộ nhớ tổng có thể tăng nhanh.

Ví dụ, nếu mỗi socket có giới hạn receive buffer hiệu dụng 4 MiB và server duy trì 2.000 socket, mức trần lý thuyết là:

\[
4\ MiB \times 2{,}000 = 8{,}000\ MiB
\]

Tức gần 8 GiB chỉ riêng phần giới hạn receive buffer, chưa tính send buffer, metadata, ứng dụng, TLS, kernel và các tiến trình khác. Thực tế không phải mọi socket đều dùng tối đa cùng lúc, nhưng thiết kế cần tính đến trường hợp tải cao.

Khi sizing:

1. Đo băng thông và RTT của đường truyền mục tiêu.
2. Tính BDP cho mỗi luồng hoặc nhóm luồng phù hợp.
3. Xác định tốc độ ứng dụng đọc/ghi và kích thước burst.
4. Đo memory per socket dưới tải thực.
5. Nhân với số kết nối đồng thời và dự phòng cho metadata.
6. Đặt giới hạn tổng bộ nhớ và backpressure.
7. Kiểm tra latency p95/p99 cùng throughput và packet drops.

Không nên nhân BDP với mọi socket một cách máy móc. BDP là ước lượng cho lượng dữ liệu đang bay của đường truyền; mỗi socket có thể không sử dụng hết băng thông hoặc có RTT khác nhau.

## 16. Chẩn đoán: buffer có thật sự là nút thắt?

Trước khi tăng buffer, xác định triệu chứng:

| Triệu chứng | Nguyên nhân có thể | Điều cần đo |
|---|---|---|
| TCP throughput thấp trên RTT cao | rwnd/cwnd nhỏ so với BDP | RTT, cwnd, receive window, retransmission |
| TCP sender thường bị block khi send | Send queue đầy hoặc peer đọc chậm | send buffer occupancy, tốc độ đọc peer |
| TCP receiver quảng bá zero window | Receive buffer đầy vì ứng dụng đọc chậm | rwnd, receive queue, thời gian xử lý |
| UDP socket drops tăng | Receive queue đầy hoặc ứng dụng đọc không kịp | SO_RXQ_OVFL, ss -u -m, packet rate |
| RTT tăng khi tải cao | Queueing delay/bufferbloat | RTT theo tải, qdisc, socket queue |
| Memory tăng theo số connection | Buffer lớn trên mỗi socket | số socket, memory per socket, sockstat |
| Buffer requested khác giá trị getsockopt | Kernel clamp hoặc accounting | getsockopt, sysctl max/default |

Một buffer nhỏ không phải nguyên nhân duy nhất của throughput thấp. CPU bận, NIC queue, packet loss, congestion control, disk I/O, TLS encryption hoặc ứng dụng xử lý chậm cũng có thể giới hạn hiệu năng.

## 17. Quy trình tuning an toàn

Một quy trình điều chỉnh có thể thực hiện theo các bước:

1. Ghi nhận baseline: throughput, RTT, packet loss, retransmission, socket memory, CPU và số connection.
2. Xác định TCP hay UDP và chiều gửi/nhận đang bị nghẽn.
3. Với TCP, so sánh rwnd/cwnd và BDP để xác định cửa sổ có thể là giới hạn hay không.
4. Với UDP, kiểm tra receive queue drops và tốc độ ứng dụng đọc.
5. Thử thay đổi một thông số ở phạm vi nhỏ, ưu tiên một nhóm socket hoặc môi trường staging.
6. Đọc lại giá trị thực bằng getsockopt() và quan sát sysctl.
7. Đo lại throughput, p95/p99 latency, memory và drops trong cùng tải thử.
8. Giữ thay đổi chỉ khi có cải thiện đo được mà không gây tăng memory hoặc latency không chấp nhận được.

Không tăng đồng thời SO_RCVBUF, SO_SNDBUF, sysctl TCP và queue của ứng dụng rồi kết luận một giá trị cụ thể đã cải thiện hiệu năng. Thay đổi từng biến giúp xác định nguyên nhân.

## 18. Tình huống thực tế

### Sao chép dữ liệu qua WAN 1 Gbit/s

Hai máy truyền dữ liệu qua WAN có RTT 40 ms. BDP xấp xỉ 5 MB. Nếu cửa sổ TCP hữu dụng chỉ vài trăm KiB, một luồng có thể không lấp đầy đường truyền. Kiểm tra window scaling, rwnd, cwnd và autotuning trước khi đặt receive buffer thủ công.

### Server TCP nhận dữ liệu nhưng ứng dụng đọc chậm

Server có nhiều client gửi request. Worker xử lý chậm khiến receive buffer đầy và TCP quảng bá receive window nhỏ hoặc zero window. Tăng SO_RCVBUF có thể hấp thụ burst ngắn, nhưng cần tăng năng lực đọc, điều chỉnh worker queue hoặc áp dụng backpressure để giải quyết nguyên nhân lâu dài.

### UDP telemetry bị drop theo burst

Thiết bị gửi nhiều datagram trong một khoảng ngắn. Ứng dụng nhận xử lý theo batch nên receive queue có lúc đầy. SO_RCVBUF lớn hơn có thể hấp thụ burst, còn SO_RXQ_OVFL giúp đo drop ở socket. Nếu tốc độ trung bình vẫn cao hơn khả năng xử lý, cần giảm tốc sender, batch hiệu quả hơn hoặc phân phối tải.

### Tăng buffer làm cuộc gọi tương tác chậm hơn

Một ứng dụng đặt receive buffer rất lớn để tránh drop. Khi worker bị nghẽn, packet tích tụ trong queue và thời gian xử lý tăng. Người dùng nghe tiếng nói trễ dù packet loss giảm. Cần giới hạn queue theo deadline, ưu tiên dữ liệu mới và xử lý backpressure thay vì chỉ tăng buffer.

## 19. Những hiểu lầm thường gặp

- **SO_RCVBUF chính là TCP receive window:** không đúng. Buffer là tài nguyên kernel; receive window là lượng dữ liệu receiver quảng bá cho peer.
- **SO_SNDBUF lớn làm TCP gửi nhanh hơn ngay lập tức:** không đúng. Congestion window, receive window, RTT và tốc độ ứng dụng vẫn giới hạn.
- **getsockopt() luôn trả đúng số byte đã yêu cầu:** không đúng. Kernel có thể clamp, nhân đôi hoặc áp dụng accounting riêng.
- **Linux trả buffer gấp đôi nghĩa là payload chứa được gấp đôi:** không đúng. Phần chênh lệch phục vụ overhead và accounting.
- **Tăng UDP receive buffer loại bỏ packet loss:** không đúng. Nó chỉ giúp hấp thụ một số burst tại socket; packet vẫn có thể mất ở mạng hoặc tầng khác.
- **TCP autotuning luôn tăng buffer đến mức tối đa:** không đúng. Kernel điều chỉnh theo nhu cầu và giới hạn, không phải luôn cấp tối đa.
- **Tăng buffer sửa được ứng dụng đọc chậm:** không đúng. Nó có thể trì hoãn lúc đầy nhưng không tăng tốc xử lý.
- **Buffer lớn luôn tốt cho latency:** không đúng. Queue lớn có thể làm tăng queueing delay và bufferbloat.
- **Mỗi socket đều dùng hết giới hạn buffer:** không đúng. Giới hạn là mức cho phép; memory thực tế phụ thuộc dữ liệu và metadata đang xếp hàng.
- **Đặt SO_RCVBUF sau connect() có thể bật window scaling:** không đúng. Window scaling được thương lượng trong handshake.

## 20. Ghi nhớ

- SO_SNDBUF và SO_RCVBUF điều chỉnh buffer gửi/nhận do kernel quản lý.
- Buffer giữ dữ liệu và metadata; dung lượng cấu hình không bằng payload thuần có thể xếp hàng.
- Linux thường nhân đôi giá trị SO_SNDBUF/SO_RCVBUF được yêu cầu để accounting; getsockopt() có thể trả giá trị đã nhân đôi.
- net.core.rmem_max và net.core.wmem_max giới hạn yêu cầu buffer thông thường từ ứng dụng.
- net.ipv4.tcp_rmem, tcp_wmem và tcp_moderate_rcvbuf điều khiển phạm vi và autotuning buffer TCP trên Linux.
- Đặt SO_RCVBUF hoặc SO_SNDBUF thủ công trên Linux vô hiệu hóa cơ chế autotuning tương ứng cho socket đó; chỉ làm khi đã đo nhu cầu.
- BDP = bandwidth × RTT là ước lượng dữ liệu cần đang lưu thông để sử dụng đường truyền.
- TCP throughput còn phụ thuộc rwnd, cwnd, window scaling, ứng dụng và packet loss; receive buffer không phải congestion window.
- UDP receive queue đầy có thể làm drop datagram; SO_RCVBUF hấp thụ burst nhưng không tạo flow control hoặc retransmission.
- SO_RXQ_OVFL trên Linux cung cấp bộ đếm drop tại receive queue của UDP socket.
- ss -m, ss -ti, sysctl và getsockopt() giúp quan sát buffer, TCP state và giới hạn.
- Buffer quá lớn có thể tăng memory per socket, queueing delay và bufferbloat.
- Tuning cần dựa trên baseline, thay đổi từng biến và đo lại throughput, latency, memory và drops.

Khi tối ưu socket buffer, hãy bắt đầu từ RTT, băng thông, tốc độ đọc/ghi và số kết nối đồng thời. Dùng BDP để ước lượng nhu cầu của TCP, kiểm tra autotuning và window scaling, còn với UDP hãy đo drop tại receive queue. Chỉ tăng buffer khi dữ liệu đo cho thấy buffer là nút thắt; đồng thời theo dõi memory và latency để tránh biến một vấn đề throughput thành vấn đề hàng đợi.
