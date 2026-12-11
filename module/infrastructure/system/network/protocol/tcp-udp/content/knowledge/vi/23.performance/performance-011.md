# Thử nghiệm trước khi thay sysctl hoặc tùy chọn socket

Khi TCP hoặc UDP hoạt động chậm, phản xạ thường gặp là tăng send buffer, receive buffer, backlog hoặc thay đổi một tùy chọn socket. Những thay đổi này đôi khi có ích, nhưng cũng có thể làm tăng bộ nhớ, độ trễ hàng đợi, số packet nhỏ hoặc tải CPU. Một giá trị lớn hơn không tự động làm mạng nhanh hơn. Trước khi thay đổi, cần xác định nút thắt, ghi nhận baseline, đặt giả thuyết có thể kiểm chứng và thử một thay đổi trong điều kiện kiểm soát được.

**sysctl** thường điều chỉnh tham số ở phạm vi kernel hoặc network namespace; socket options thường tác động đến một socket cụ thể. Cả hai có thể tương tác với cơ chế tự điều chỉnh của hệ điều hành, giới hạn tài nguyên và hành vi của ứng dụng. Bài học này trình bày quy trình thử nghiệm an toàn, các chỉ số cần đo, cách đọc trạng thái hiện tại, các ví dụ với TCP/UDP và cách quyết định giữ hay hoàn tác một thay đổi.

## 1. Bắt đầu từ triệu chứng và giả thuyết

Không nên chọn một tham số chỉ vì tên của nó có vẻ liên quan đến vấn đề. Trước tiên, mô tả triệu chứng bằng số liệu:

- Throughput thấp hơn mục tiêu?
- Latency p95/p99 cao dù latency trung bình bình thường?
- TCP retransmission tăng?
- UDP receive drops hoặc socket queue overflow?
- Nhiều request chờ lấy connection hoặc chờ accept?
- CPU cao trong lúc packet rate thấp?
- Socket buffer thường xuyên đầy?
- Kết nối bị reset, timeout hoặc chậm trong giai đoạn mở kết nối?

Sau đó viết giả thuyết có thể bác bỏ. Ví dụ:

| Triệu chứng | Giả thuyết cần kiểm chứng | Bằng chứng cần tìm |
|---|---|---|
| TCP throughput thấp trên đường RTT cao | Send/receive window không đủ lớn để giữ đủ dữ liệu đang bay | Throughput, RTT, advertised window, socket memory và retransmission |
| UDP datagram bị mất khi có burst | Receive queue hoặc socket receive buffer không theo kịp tốc độ đến | UDP receive errors/drops, socket memory, packet rate và CPU |
| Nhiều kết nối mới bị từ chối | Listen backlog hoặc khả năng accept không theo kịp burst | SYN backlog, accept queue, số connection pending và tốc độ accept |
| Latency của thông điệp nhỏ cao | Ứng dụng đang gom dữ liệu, chờ ACK hoặc chịu scheduling delay | Packet timing, write pattern, RTT và latency ở tầng ứng dụng |
| CPU tăng sau khi tăng buffer | Kernel giữ nhiều dữ liệu hơn hoặc ứng dụng xử lý queue chậm | Memory, queue depth, packet rate, context switch và tail latency |

Giả thuyết tốt chỉ ra một cơ chế và một phép đo có thể xác nhận hoặc bác bỏ. “Tăng buffer để mạng nhanh hơn” chưa phải giả thuyết đủ rõ.

## 2. Tạo baseline có thể lặp lại

Baseline là kết quả đo trong cấu hình hiện tại trước khi thay đổi. Không có baseline, ta không biết thay đổi mới tốt hơn, tệ hơn hay chỉ trùng với biến động tải.

Một baseline hữu ích cần ghi:

1. Phiên bản hệ điều hành, kernel, runtime và thư viện mạng.
2. CPU, RAM, NIC, tốc độ link, MTU, driver và trạng thái offload liên quan.
3. Địa chỉ/port, giao thức, topology, RTT, packet loss và điểm đo.
4. Cấu hình sysctl và socket options đang áp dụng.
5. Payload size, số client, số connection, concurrency và thời lượng workload.
6. Throughput, latency p50/p95/p99, packet rate, retransmission, drops và CPU.
7. Kết quả qua nhiều lần chạy, gồm warm-up và thời gian đo thực.

Không so sánh một lần chạy trong giờ thấp tải với một lần chạy trong giờ cao tải. Nếu có thể, chạy A/B theo thứ tự A-B-A hoặc lặp lại nhiều lần để phát hiện biến động theo thời gian.

### Chỉ số nên theo dõi

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Ứng dụng | Request rate, throughput, error rate | Kết quả người dùng thực sự nhận được |
| Độ trễ | p50, p95, p99, timeout | Phát hiện tail latency và request bị treo |
| TCP | RTT, retransmission, duplicate ACK, congestion window, receive window | Phân biệt mất gói, cửa sổ nhỏ và tắc nghẽn |
| UDP | Receive errors, socket drops, datagram loss, reorder | Phát hiện ứng dụng/kernel không theo kịp datagram |
| Socket | Send/receive queue, buffer, số socket và trạng thái | Xác định queueing hoặc thiếu tài nguyên |
| Hệ thống | CPU, memory, context switches, softirq, NIC drops | Phát hiện nút thắt ngoài tham số mạng |
| Kết nối | SYN, accept queue, connection churn, TIME_WAIT | Phân tích chi phí mở/đóng và khả năng nhận kết nối |

Đừng chỉ nhìn throughput trung bình. Một thay đổi có thể tăng throughput 5% nhưng làm p99 tăng gấp đôi hoặc làm bộ nhớ tăng mạnh; kết quả đó có thể không phù hợp với dịch vụ tương tác.

## 3. Kiểm tra hiện trạng trước khi sửa

Trên Linux, đọc tham số cần quan tâm thay vì thay đổi toàn bộ sysctl:

~~~bash
sysctl net.core.rmem_max
sysctl net.core.wmem_max
sysctl net.core.rmem_default
sysctl net.core.wmem_default
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_wmem
sysctl net.ipv4.tcp_moderate_rcvbuf
~~~

Tên và tính khả dụng của tham số phụ thuộc kernel, module và network namespace. Một số hệ thống có thể không cung cấp đúng mọi key trong ví dụ.

Kiểm tra trạng thái socket:

~~~bash
ss -tinm
ss -uanm
ss -ltn
~~~

ss -ti có thể hiển thị thông tin TCP như RTT, retransmission và congestion state; -m hiển thị thông tin bộ nhớ socket. Với UDP, xem socket memory và queue giúp xác định socket có đang tích tụ dữ liệu hay không. Output chi tiết phụ thuộc phiên bản iproute2 và kernel.

Kiểm tra thống kê giao thức:

~~~bash
nstat -az
netstat -s
~~~

nstat và netstat -s có thể cho biết counter TCP/UDP ở mức hệ thống. Hãy chụp counter trước và sau cùng một workload rồi so sánh phần tăng thêm. Counter tích lũy từ lúc boot không tự chỉ ra lỗi vừa xảy ra.

Thông tin NIC:

~~~bash
ip -s link
ethtool -S eth0
~~~

Thay eth0 bằng tên giao diện thực tế. NIC drop, ring overflow hoặc lỗi driver có thể gây mất gói dù socket buffer đã lớn. Không phải mọi driver đều cung cấp cùng tập counter.

## 4. Phân biệt sysctl và socket options

Hai nhóm cấu hình có phạm vi và vòng đời khác nhau:

| Loại | Phạm vi thường gặp | Ví dụ | Thời điểm tác động |
|---|---|---|---|
| sysctl | Kernel hoặc network namespace | net.core.rmem_max, net.core.somaxconn, net.ipv4.tcp_rmem | Tùy key: ảnh hưởng socket mới, socket hiện tại hoặc hành vi hệ thống |
| Socket option | Một socket cụ thể | SO_RCVBUF, SO_SNDBUF, TCP_NODELAY, SO_KEEPALIVE | Thường đặt trên socket trước hoặc trong quá trình sử dụng |
| Tham số ứng dụng | Một client, server hoặc pool | Batch size, queue limit, timeout, concurrency | Theo logic ứng dụng |

sysctl không phải lúc nào cũng là cấu hình toàn máy. Linux network namespace có thể có một số tham số riêng; container có thể nhìn thấy tập key khác host. Ngược lại, một số tài nguyên hoặc giới hạn vẫn được chia sẻ ở cấp host.

Socket options cũng có thể bị giới hạn bởi sysctl hoặc quyền hệ điều hành. Ví dụ, yêu cầu đặt SO_RCVBUF lớn hơn giới hạn cho phép có thể bị kernel giới hạn. Vì vậy, phải kiểm tra giá trị thực tế sau khi gọi setsockopt, không chỉ kiểm tra lời gọi có trả về thành công.

### Phạm vi của một thay đổi

- Thay sysctl có thể ảnh hưởng nhiều ứng dụng trong cùng network namespace hoặc host.
- Đặt SO_RCVBUF trên một socket thường chỉ tác động socket đó.
- Thay đổi mặc định của thư viện có thể ảnh hưởng mọi socket mà ứng dụng tạo sau đó.
- Thay đổi tham số trong container không nhất thiết tương đương thay đổi host.

Ưu tiên thử ở phạm vi hẹp nhất có thể. Nếu vấn đề chỉ xảy ra trên một socket của một dịch vụ, socket option có thể là thí nghiệm ít ảnh hưởng hơn thay đổi kernel-wide.

## 5. Thử nghiệm TCP receive/send buffer

TCP dùng send buffer và receive buffer để giữ dữ liệu đang chờ được gửi hoặc dữ liệu đã nhận nhưng ứng dụng chưa đọc. Buffer có liên quan đến flow control, cửa sổ nhận và khả năng giữ dữ liệu đang bay trên đường truyền.

Một nguyên tắc thường dùng là bandwidth-delay product (BDP):

\[
BDP = bandwidth \times RTT
\]

Ví dụ, một đường truyền 1 Gbit/s với RTT 40 ms có BDP xấp xỉ:

\[
1{,}000{,}000{,}000 \text{ bit/s} \times 0.04 \text{ s}
= 40{,}000{,}000 \text{ bit}
\]

Tương đương khoảng 5 MB dữ liệu đang bay. Nếu cửa sổ TCP hữu hiệu nhỏ hơn nhiều BDP, sender có thể không giữ đủ dữ liệu trên đường truyền để đạt throughput tối đa. Tuy nhiên, tăng buffer không khắc phục được packet loss, congestion, CPU giới hạn hoặc ứng dụng đọc quá chậm.

### Linux TCP autotuning

Linux có cơ chế tự điều chỉnh receive buffer cho TCP trong giới hạn cấu hình. Các tham số net.ipv4.tcp_rmem và net.ipv4.tcp_wmem xác định các mức min/default/max dùng cho TCP theo cơ chế của kernel. net.core.rmem_max và net.core.wmem_max là giới hạn liên quan đến socket buffer nói chung.

Đọc giá trị hiện tại trước:

~~~bash
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_wmem
sysctl net.core.rmem_max
sysctl net.core.wmem_max
~~~

Đừng tăng các giới hạn chỉ vì một kết nối có throughput thấp. Trước tiên, xem ss -ti để kiểm tra RTT, congestion window, receive window và retransmission. Nếu cửa sổ đã đủ lớn so với BDP, tăng buffer có thể không đem lại lợi ích.

### SO_RCVBUF và SO_SNDBUF

Ứng dụng có thể yêu cầu buffer cho một socket:

~~~c
int requested = 256 * 1024;
setsockopt(fd, SOL_SOCKET, SO_RCVBUF,
           &requested, sizeof(requested));

int actual = 0;
socklen_t length = sizeof(actual);
getsockopt(fd, SOL_SOCKET, SO_RCVBUF,
           &actual, &length);
~~~

Trên Linux, kernel thường tính thêm overhead quản lý và giá trị được báo qua getsockopt có thể gấp đôi giá trị ứng dụng yêu cầu. Giới hạn rmem_max/wmem_max cũng có thể làm giá trị yêu cầu bị cap. Hành vi và đơn vị hiển thị khác giữa hệ điều hành; hãy đo giá trị hiệu lực trên nền tảng đích.

Trên Linux, đặt SO_RCVBUF thủ công có thể ảnh hưởng đến cơ chế receive autotuning của TCP cho socket đó. Vì vậy, thí nghiệm nên so sánh cả trường hợp để kernel tự điều chỉnh và trường hợp đặt giá trị tường minh. Không đặt buffer lớn cho mọi socket nếu chỉ một nhóm kết nối có BDP cao.

### Cách thử có kiểm soát

1. Chọn một kết nối hoặc một nhóm client thử nghiệm.
2. Ghi buffer hiện tại, RTT, receive window, congestion window và throughput.
3. Thay đổi một giá trị buffer vừa phải.
4. Chạy cùng workload và thời lượng.
5. So sánh throughput, p99, memory per socket, retransmission và queueing.
6. Hoàn tác nếu lợi ích không rõ hoặc chi phí tài nguyên tăng quá mức.

Nếu throughput không tăng nhưng socket memory tăng, thay đổi không giải quyết nút thắt. Nếu throughput tăng trên đường RTT cao nhưng p99 và memory vẫn trong ngân sách, cần lặp lại trên tải cạnh tranh và nhiều kết nối trước khi áp dụng rộng.

## 6. Thử nghiệm UDP receive buffer

UDP không có receive window vận chuyển như TCP. Nếu datagram đến nhanh hơn tốc độ ứng dụng đọc, queue socket có thể đầy và kernel phải bỏ datagram. Tăng receive buffer có thể hấp thụ burst ngắn, nhưng không sửa được tình trạng ứng dụng xử lý chậm kéo dài.

Các dấu hiệu cần xem:

- UDP receive errors tăng.
- Socket memory hoặc receive queue thường xuyên gần giới hạn.
- NIC hoặc kernel báo packet drops.
- CPU của receive loop hoặc worker đạt mức cao.
- Datagrams bị mất theo burst khi traffic đến dồn dập.

Trên Linux, net.core.rmem_max giới hạn mức SO_RCVBUF có thể yêu cầu theo quy tắc thông thường. Ứng dụng có thể đặt SO_RCVBUF cho UDP socket và đọc lại giá trị thực tế bằng getsockopt.

Ví dụ:

~~~c
int requested = 512 * 1024;
setsockopt(fd, SOL_SOCKET, SO_RCVBUF,
           &requested, sizeof(requested));

int actual = 0;
socklen_t length = sizeof(actual);
getsockopt(fd, SOL_SOCKET, SO_RCVBUF,
           &actual, &length);
~~~

Sau khi tăng buffer, đo số drop và độ sâu queue. Nếu drop giảm nhưng datagram chờ lâu hơn, latency có thể tăng. Với media thời gian thực, queue lớn có thể giữ các datagram đã quá hạn phát; bỏ dữ liệu cũ có thể tốt hơn tích lũy thêm.

### Buffer không thay thế backpressure

UDP không tự điều chỉnh tốc độ sender theo receive buffer. Nếu receiver liên tục không theo kịp, tăng buffer chỉ trì hoãn thời điểm drop và tăng bộ nhớ. Ứng dụng cần một hoặc nhiều cơ chế:

- Giới hạn tốc độ sender.
- Batch và xử lý datagram hiệu quả hơn.
- Dùng nhiều worker hoặc SO_REUSEPORT khi mô hình workload phù hợp.
- Giảm kích thước payload hoặc tần suất gửi.
- Bỏ dữ liệu cũ nếu chỉ cần trạng thái mới nhất.
- Định nghĩa phản hồi điều tiết tốc độ ở tầng ứng dụng.

## 7. Thử nghiệm TCP_NODELAY và cách gửi dữ liệu nhỏ

TCP có thể dùng Nagle algorithm để gom dữ liệu nhỏ khi còn dữ liệu chưa được ACK, giảm số segment nhỏ. Với ứng dụng tương tác gửi nhiều write nhỏ và chờ phản hồi, việc gom có thể làm tăng latency.

TCP_NODELAY tắt Nagle cho một TCP socket trên các nền tảng hỗ trợ. Nó có thể giảm độ trễ cho một số workload gửi thông điệp nhỏ, nhưng cũng có thể tăng số segment, packet rate và overhead header.

~~~c
int enabled = 1;
setsockopt(fd, IPPROTO_TCP, TCP_NODELAY,
           &enabled, sizeof(enabled));
~~~

Trước khi bật, kiểm tra:

- Ứng dụng có thật sự phát nhiều write nhỏ không?
- Các write có thể được gom ở tầng ứng dụng thành một message không?
- Latency tăng có đến từ Nagle/delayed ACK hay do server scheduling/RTT?
- Packet rate và CPU sẽ thay đổi thế nào khi tắt Nagle?

Một lựa chọn khác là sửa cách ghi: gom các trường header và payload thành một buffer rồi gửi một lần. Điều này có thể giảm syscall và segment nhỏ mà không cần thay đổi socket option.

Không bật TCP_NODELAY trên mọi socket chỉ vì ứng dụng cần độ trễ thấp. Đo latency p95/p99 và packet rate trước/sau trên cùng workload.

## 8. Thử nghiệm backlog và khả năng accept kết nối

TCP server thường có hàng đợi cho kết nối đang thiết lập và kết nối đã hoàn tất handshake nhưng chưa được ứng dụng accept. Tham số backlog trong listen và giới hạn kernel có thể ảnh hưởng khả năng hấp thụ burst kết nối mới.

Trên Linux, net.core.somaxconn giới hạn backlog listen được kernel chấp nhận ở một số điều kiện; backlog truyền vào listen() có thể bị cap. net.ipv4.tcp_max_syn_backlog liên quan hàng đợi SYN chưa hoàn tất. Hai tham số phục vụ các giai đoạn khác nhau.

Không tăng backlog để che giấu việc ứng dụng accept quá chậm. Trước tiên, đo:

- Tốc độ SYN và kết nối hoàn tất.
- Số kết nối trong SYN-RECV.
- Accept queue có bị đầy không.
- Tốc độ accept và thời gian tạo handler.
- CPU, thread pool và thời gian xử lý callback accept.

Nếu accept loop bị block vì xử lý nghiệp vụ nặng, hãy tách accept khỏi xử lý request hoặc tăng năng lực worker phù hợp. Backlog lớn hơn chỉ giúp hấp thụ burst lâu hơn; nó không tăng tốc độ xử lý bền vững.

Các tham số backlog và cách hiển thị queue khác giữa hệ điều hành. Không sao chép giá trị Linux sang Windows hoặc BSD mà không kiểm tra tài liệu nền tảng.

## 9. Một tham số, một giả thuyết, một lần thử

Thay đổi nhiều tham số cùng lúc khiến khó biết yếu tố nào tạo ra kết quả. Một quy trình A/B gọn:

| Giai đoạn | Việc cần làm |
|---|---|
| A — Baseline | Giữ cấu hình hiện tại, chạy workload chuẩn và lưu metric |
| B — Hypothesis | Viết rõ tham số dự kiến tác động đến cơ chế nào và chỉ số nào sẽ thay đổi |
| C — Change | Thay một tham số hoặc một nhóm thay đổi không thể tách rời; ghi lại giá trị cũ/mới |
| D — Measure | Chạy lại cùng workload, cùng thời lượng, cùng tải và cùng điểm đo |
| E — Repeat | Lặp nhiều lần, đổi thứ tự A/B nếu có thể để giảm ảnh hưởng drift |
| F — Decide | Giữ, điều chỉnh hoặc rollback dựa trên mục tiêu và guardrail |

Ví dụ giả thuyết: “Tăng SO_RCVBUF trên socket UDP của receiver từ giá trị hiện tại lên một mức thử nghiệm sẽ giảm UdpRcvbufErrors trong burst 10 giây mà không làm p99 tăng quá 5 ms hoặc memory vượt ngân sách.”

Giả thuyết này có điều kiện đạt và điều kiện dừng. Nó tốt hơn “tăng buffer để hết mất gói” vì có thể đo và bác bỏ.

### Chọn workload phù hợp

Workload nên đại diện cho hoạt động thật:

- Payload nhỏ và lớn.
- Một peer và nhiều peer.
- Một connection dài và nhiều connection ngắn.
- Tải đều và burst.
- RTT thấp và RTT cao.
- Không mất gói và có loss/jitter trong môi trường thử nghiệm.
- Cold start và warm/reused connection.

iperf3 có thể tạo tải TCP hoặc UDP để kiểm tra đường truyền:

~~~bash
# TCP throughput
iperf3 -c 192.0.2.10 -t 30

# UDP ở tốc độ mục tiêu có kiểm soát
iperf3 -c 192.0.2.10 -u -b 50M -t 30
~~~

Địa chỉ 192.0.2.10 là địa chỉ tài liệu; thay bằng máy thử nghiệm. Với UDP, chọn bitrate phù hợp với link và theo dõi loss/jitter. Không bắt đầu bằng tốc độ quá cao trên mạng dùng chung. iperf3 đo năng lực đường truyền theo mô hình của nó; nó không thay thế benchmark ứng dụng thực tế.

## 10. Đo trước và sau bằng công cụ hệ thống

### Linux

Chụp các giá trị cấu hình:

~~~bash
sysctl net.core.rmem_max
sysctl net.core.wmem_max
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_wmem
~~~

Quan sát TCP:

~~~bash
ss -tinm
nstat -az
~~~

Quan sát UDP:

~~~bash
ss -uanm
netstat -su
~~~

Quan sát interface:

~~~bash
ip -s link
ethtool -S eth0
~~~

Để so sánh counter, chụp snapshot trước workload, chạy đúng thời lượng, chụp lại và tính delta. Counter có thể tăng do traffic khác trên host; dùng network namespace hoặc máy thử nghiệm riêng khi cần cô lập.

### Windows

Windows không dùng cùng bộ Linux net.* sysctl. Có thể bắt đầu bằng:

~~~powershell
netsh int tcp show global
Get-NetTCPSetting
Get-NetAdapterStatistics
Get-NetUDPEndpoint
Get-NetTCPConnection
~~~

Các lệnh cho biết một phần cấu hình TCP, endpoint và thống kê adapter. Socket options được cấu hình qua Winsock hoặc thư viện ứng dụng. Hãy dùng tài liệu Windows cho từng tham số; không dịch tên sysctl Linux thành một registry edit tương tự theo phỏng đoán.

### Packet capture

Wireshark có thể giúp kiểm tra:

~~~text
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.window_size
udp.port == 9000
~~~

Capture có thể bị ảnh hưởng bởi checksum offload, segmentation offload và điểm bắt gói. Ví dụ, packet capture trên host gửi có thể hiển thị segment lớn trước khi NIC chia thành frame trên dây. Khi so sánh kích thước và packet rate, xác định rõ capture được lấy ở host, switch mirror hay đầu nhận.

## 11. Ví dụ thí nghiệm có rollback

Giả sử UDP receiver mất datagram trong một burst ngắn. Các bước:

1. Xác nhận ứng dụng đã bind đúng socket và receive loop không bị block lâu.
2. Ghi SO_RCVBUF hiện tại bằng getsockopt.
3. Ghi counter UDP receive errors/drops, socket memory, CPU và p99.
4. Chạy burst có tốc độ, kích thước datagram và thời lượng cố định.
5. Thay SO_RCVBUF trên socket thử nghiệm, đọc lại giá trị hiệu lực.
6. Chạy lại cùng burst và so sánh delta counter.
7. Nếu drop giảm, kiểm tra queueing latency và memory trong tải kéo dài.
8. Nếu không cải thiện hoặc guardrail xấu đi, khôi phục giá trị cũ và xác nhận metric trở về baseline.

Với sysctl, ghi lại giá trị trước khi thay:

~~~bash
sysctl net.core.rmem_max
~~~

Trong môi trường thử nghiệm cô lập, thay một key bằng giá trị đã được giả thuyết và phê duyệt:

~~~bash
sudo sysctl -w net.core.rmem_max=<test_value>
~~~

<test_value> là placeholder, không phải lệnh hoàn chỉnh. Không dùng một con số chung cho mọi host. Sau thí nghiệm, khôi phục chính xác giá trị cũ:

~~~bash
sudo sysctl -w net.core.rmem_max=<previous_value>
~~~

Thay đổi runtime qua sysctl có thể mất sau reboot, nhưng vẫn tác động trong thời gian hiện tại và có thể ảnh hưởng nhiều socket/process. Không ghi vào file cấu hình persistent hoặc triển khai diện rộng khi chưa có kết quả và quy trình vận hành phù hợp.

### Điều kiện dừng thí nghiệm

Dừng và rollback nếu:

- Packet loss hoặc retransmission tăng vượt ngưỡng.
- p95/p99 xấu đi đáng kể.
- Bộ nhớ socket hoặc memory toàn host tăng đến ngưỡng nguy hiểm.
- CPU softirq hoặc packet processing tăng mạnh.
- Số connection pending hoặc timeout tăng.
- Thay đổi ảnh hưởng dịch vụ khác trong cùng host/namespace.
- Không thể khôi phục cấu hình cũ một cách chắc chắn.

## 12. Vì sao tăng buffer có thể làm latency tệ hơn?

Buffer lớn hấp thụ được burst nhưng cũng cho phép nhiều dữ liệu chờ hơn. Nếu ứng dụng hoặc mạng không xử lý kịp, dữ liệu có thể nằm lâu trong queue. Hiện tượng này liên quan đến bufferbloat.

Ví dụ, UDP receiver nhận datagram nhanh hơn worker xử lý. Tăng receive buffer có thể làm số packet drop tức thời giảm, nhưng queue có thể tích tụ và dữ liệu cũ được xử lý muộn. Với telemetry, trạng thái mới hơn có thể đã đến trong khi worker vẫn xử lý mẫu cũ. Với media thời gian thực, packet đã quá thời điểm phát không còn hữu ích.

Tương tự, send buffer TCP quá lớn có thể cho ứng dụng enqueue nhiều dữ liệu trước khi mạng truyền hết. Điều đó có thể che giấu backpressure và làm latency tăng khi queue kéo dài. Throughput tăng trong một phép đo bulk không có nghĩa latency tương tác cũng tốt hơn.

Do đó, đánh giá buffer phải gồm throughput, queue depth, latency percentile và memory, không chỉ số packet drop.

## 13. Những thay đổi không nên áp dụng theo công thức chung

Một số tham số thường được chia sẻ trên diễn đàn hoặc runbook cũ nhưng không nên áp dụng máy móc:

- Tăng net.core.rmem_max và net.core.wmem_max lên giá trị rất lớn trên mọi máy.
- Tăng net.core.somaxconn mà không đo accept queue và tốc độ accept.
- Thay congestion control algorithm toàn hệ thống chỉ dựa trên một bài test đơn lẻ.
- Tắt TCP timestamps, SACK hoặc cơ chế bảo vệ chỉ để giảm vài byte header.
- Bật TCP_NODELAY cho mọi socket mà không đo packet rate và write pattern.
- Tăng UDP buffer trong khi receive loop hoặc worker đã bão hòa CPU.
- Thay MTU, offload hoặc NIC ring cùng lúc với socket buffer, khiến không thể xác định nguyên nhân.

Các tham số TCP/IP có thể phụ thuộc kernel, driver, workload, RTT và đặc tính mạng. Một cấu hình tốt cho máy truyền file trên WAN có thể làm server API nhiều request nhỏ tốn bộ nhớ và tăng tail latency.

## 14. Phân biệt tuning với sửa lỗi thiết kế

Không phải vấn đề hiệu năng nào cũng giải quyết được bằng sysctl hoặc socket option:

| Nguyên nhân thực | Hướng xử lý ưu tiên |
|---|---|
| Ứng dụng đọc socket quá chậm | Profiling handler, giảm blocking, cải thiện worker/queue |
| Tạo connection mới cho mọi request | Connection pooling hoặc persistent connection |
| Quá nhiều syscall nhỏ | Batching, buffer hóa ở tầng ứng dụng, vectored I/O khi phù hợp |
| UDP sender vượt năng lực receiver | Rate control, batching, worker scaling, giới hạn admission |
| Packet loss do link/NIC | Kiểm tra cáp, Wi-Fi, driver, NIC counters, route và congestion |
| DNS hoặc TLS handshake chậm | Cache phù hợp, connection reuse, session resumption và đo riêng từng giai đoạn |
| Queue quá dài | Backpressure, giới hạn queue, load shedding và xử lý nhanh hơn |
| RTT vật lý cao | Thay đổi placement/topology hoặc giao thức ứng dụng; buffer không xóa được propagation delay |

Tuning kernel chỉ nên được chọn khi phép đo cho thấy một giới hạn kernel/socket cụ thể đang cản trở mục tiêu.

## 15. Quy trình chuẩn trước khi thay đổi cấu hình

1. **Mô tả mục tiêu:** ví dụ giảm UDP drops trong burst mà không làm p99 vượt ngưỡng.
2. **Đo baseline:** dùng workload lặp lại và lưu cấu hình, metric, log cùng packet capture cần thiết.
3. **Tìm tầng gây nghẽn:** ứng dụng, queue, socket, TCP/UDP, IP, NIC hay mạng trung gian.
4. **Viết giả thuyết:** chỉ rõ tham số, cơ chế tác động và chỉ số dự kiến thay đổi.
5. **Chọn phạm vi nhỏ:** một socket, một process hoặc một network namespace trước khi đổi host-wide.
6. **Thay một yếu tố:** ghi lại giá trị cũ, giá trị mới, thời điểm và người thực hiện.
7. **Đo cùng workload:** lặp lại, so sánh p50/p95/p99, throughput, loss, retransmission, memory và CPU.
8. **Kiểm tra guardrail:** xác nhận không làm xấu dịch vụ khác, tail latency hoặc tài nguyên.
9. **Rollback nếu cần:** khôi phục giá trị cũ và xác minh kết quả trở lại baseline.
10. **Triển khai có kiểm soát:** chỉ sau khi thí nghiệm lặp lại thành công, có tài liệu, giám sát và kế hoạch hoàn tác.

## 16. Ghi nhớ

- Không thay sysctl hoặc socket option chỉ dựa trên cảm giác; hãy bắt đầu bằng triệu chứng và giả thuyết có thể kiểm chứng.
- Baseline phải ghi cấu hình, workload, RTT, payload, concurrency, throughput, latency percentile, loss, retransmission, CPU và memory.
- sysctl thường tác động ở phạm vi kernel/network namespace; socket options thường tác động một socket. Cả hai có thể chịu giới hạn và khác biệt theo hệ điều hành.
- TCP buffer cần được xem cùng BDP, receive window, congestion window và cơ chế autotuning.
- UDP receive buffer có thể hấp thụ burst nhưng không thay thế rate control hoặc cải thiện tốc độ xử lý của receiver.
- TCP_NODELAY có thể giảm latency cho write nhỏ nhưng tăng packet rate; hãy kiểm tra write pattern và packet capture trước.
- Backlog lớn hơn không làm ứng dụng accept nhanh hơn; phải đo SYN queue, accept queue và tốc độ xử lý.
- Đo cả throughput, p95/p99, queue depth, drops, retransmission, CPU và memory. Buffer lớn có thể giảm drop nhưng tăng queueing latency.
- Thử một thay đổi trong phạm vi nhỏ, lưu giá trị cũ, đặt guardrail và chuẩn bị rollback.
- Tuning không thay thế sửa lỗi ứng dụng, xử lý backpressure, tối ưu topology hoặc khắc phục lỗi NIC/đường truyền.

### Tự kiểm tra

1. Vì sao tăng SO_RCVBUF có thể giảm UDP drops trong burst nhưng vẫn làm latency tăng?
2. BDP liên hệ thế nào với receive window và throughput TCP trên đường RTT cao?
3. Trên Linux, vì sao cần đọc lại SO_RCVBUF bằng getsockopt sau khi setsockopt thành công?
4. TCP_NODELAY thay đổi hành vi gửi dữ liệu nhỏ ra sao và những metric nào cần theo dõi?
5. net.core.somaxconn và net.ipv4.tcp_max_syn_backlog liên quan đến những hàng đợi nào? Vì sao tăng chúng không sửa được accept loop xử lý chậm?
6. Một phép benchmark cho thấy throughput tăng 8% nhưng p99 tăng 40% và memory/socket tăng gấp đôi. Bạn sẽ quyết định thế nào?
7. Vì sao nên thử một thay đổi trong một socket hoặc network namespace trước khi áp dụng sysctl trên toàn host?
8. Hãy nêu một trường hợp mà vấn đề hiệu năng cần sửa ở ứng dụng hoặc NIC thay vì thay socket buffer.
