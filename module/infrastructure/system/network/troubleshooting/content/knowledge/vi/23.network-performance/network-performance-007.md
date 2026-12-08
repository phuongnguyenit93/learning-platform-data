# Phân biệt giới hạn mạng với giới hạn CPU, đĩa và tiến trình phát hoặc nhận

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **tốc độ liên kết (link rate)**, **network throughput**, **application goodput**, **latency** và **thời gian hoàn thành thao tác**.
- Xây dựng bản đồ pipeline từ ứng dụng gửi, CPU/TLS, đĩa, TCP buffers, NIC, đường mạng đến socket, ứng dụng và đĩa phía nhận.
- Dùng số liệu **RTT, bandwidth-delay product (BDP), TCP cwnd/rwnd, retransmission, interface counters, CPU từng core, disk latency/IOPS và ứng dụng** để phân biệt nguyên nhân chậm.
- Thiết kế phép thử có kiểm soát với `iperf3`, `curl`, Wireshark/packet capture và metrics Linux/Windows, đo đồng thời và tránh tác động production.
- Phân tích trường hợp một flow chậm nhưng nhiều flows nhanh; CPU tổng thấp nhưng một thread bão hòa; tốc độ tốt khi không ghi đĩa nhưng giảm khi ứng dụng thực hiện I/O.
- Lập báo cáo tách bạch quan sát, giả thuyết, kết luận có điều kiện, giới hạn phép đo và khuyến nghị có rollback.

Bài thuộc chương **Hiệu năng mạng** của mô-đun **NETWORK_TROUBLESHOOTING**: rèn quy trình chẩn đoán từ triệu chứng và phạm vi đến DNS, IP, routing, TCP, TLS và HTTP; dùng đo đạc, phân tích gói và log để khoanh vùng nguyên nhân thay vì đổi cấu hình theo phỏng đoán.

> **Lưu ý:** `api.example.test`, `192.0.2.40`, `198.51.100.20`, `203.0.113.20` là tên/địa chỉ tài liệu, không phải endpoint công cộng để chạy thử. Các phép phát traffic, tạo listener hoặc thử tải lớn chỉ thực hiện với hệ thống, lịch và quota đã được owner phê duyệt. Thông số trong bài là minh họa, không phải số đo một sự cố thật.

## 1. “Chậm” ở lớp nào?

### 1.1. Tốc độ liên kết khác thông lượng ứng dụng

| Đại lượng | Câu hỏi mà nó trả lời | Điều không thể suy trực tiếp |
| --- | --- | --- |
| **Link rate** | NIC/port thương lượng tốc độ bao nhiêu? | Không phải bandwidth tối thiểu của toàn đường từ client đến server. |
| **Network throughput** | Qua một interface/chặng có bao nhiêu bit/s? | Không biết có bao nhiêu bytes hữu ích đã tới ứng dụng. |
| **Application goodput** | Ứng dụng hoàn thành chuyển bao nhiêu bytes hữu ích mỗi giây? | Không xác định được thành phần nào làm tốc độ thấp. |
| **RTT** | Gói/tín hiệu phản hồi mất bao lâu theo phương pháp đo? | Không phải tốc độ download hay thời gian xử lý toàn request. |
| **TTFB** | Từ lúc client bắt đầu đến khi nhận byte đầu tiên của response? | Không phải toàn bộ thời gian tải body. |
| **Elapsed completion time** | Toàn thao tác mất bao lâu? | Có thể gồm DNS/TLS, chờ DB, disk read/write và network. |

Đổi đơn vị đúng:

~~~text
1 Gbit/s = 1.000.000.000 bit/s ≈ 125 MB/s về mặt đổi đơn vị.
40 MB/s × 8 = 320 Mbit/s.
40 MiB/s ≈ 41,94 MB/s ≈ 335,54 Mbit/s.

MB: triệu byte (decimal).
MiB: 1.048.576 byte (binary).
~~~

Link 1 Gbit/s không cam kết ứng dụng sẽ đạt 125 MB/s: Ethernet/IP/TCP/TLS framing, ACK, congestion, retry, CPU, disk và ứng dụng đều có chi phí. Nếu dashboard ghi 320 Mbit/s còn ứng dụng ghi 40 MB/s, hai số có thể **khớp nhau**, không phải bằng chứng network lỗi.

### 1.2. Phân biệt chậm khởi tạo và chậm truyền ổn định

~~~text
DNS -> TCP connect -> TLS handshake -> server queue/processing
    -> first response byte -> stream data -> application completion
      ^---------------------- TTFB ---------------------^
      ^---------------------- total -------------------------------^
~~~

- **TCP connect chậm:** nghi route, SYN/SYN-ACK, firewall, TCP backlog, path loss, đôi khi DNS/IP family.
- **TLS handshake chậm:** đường đi, CPU xử lý TLS, chứng thư/OCSP, phiên bản, proxy.
- **TTFB chậm nhưng body stream nhanh:** nghi worker queue, DB, disk read ban đầu, upstream service, proxy buffering.
- **TTFB nhanh nhưng body stream chậm:** nghi link/RTT/window/loss, nén/TLS, disk source, client disk/CPU.
- **App báo hoàn thành chậm dù TCP ACK tốt:** nghi xử lý dữ liệu, ghi đĩa/commit sau khi nhận.

Cần đo thời gian **trên cùng request, IP thực và backend**, không dùng một kết quả ping để giải thích tất cả giai đoạn.

## 2. Sơ đồ pipeline và các điểm nghẽn

~~~text
                    SENDER / SERVER
  Đọc file/DB/cache -> CPU encode/nén/TLS -> app write()
                              |
                       TCP send buffer
                              |
                       NIC/driver/queue
                              |
                       ROUTER/VPN/CLOUD
                 path rate, RTT, drops, policy
                              |
                       NIC/driver/queue
                              |
                       TCP receive buffer
                              |
              app read() -> CPU/TLS/giải mã -> Disk/DB/consumer
                    RECEIVER / CLIENT
~~~

Một transfer bị giới hạn bởi **thành phần không cấp/nhận đủ dữ liệu tại một thời điểm cụ thể**:

- **Sender app-limited:** sender không tạo payload đủ nhanh; NIC thấp, cwnd/rwnd còn dư.
- **CPU-limited:** encode, gzip, TLS, checksum, event loop, softirq, VPN encryption hoặc một hot thread.
- **Storage-limited:** source đọc chậm, sink ghi chậm, page-cache misses, remote storage latency.
- **Network-limited:** link/policer/queue, congestion, retransmission, high RTT cùng TCP flight-window không đủ, PMTU.
- **Receiver-limited:** TCP advertised window giảm vì app đọc socket chậm, queue downstream đầy.
- **Service-limited:** worker pool, DB pool, RPC concurrency, HTTP/2 flow control, application rate limit.

Với reverse proxy/LB còn có **hai TCP connections**:

~~~text
Client --- TCP/TLS A ---> Edge/Proxy --- TCP/TLS B ---> Backend
             Path A        CPU/buffers       Path B
~~~

Tốc độ Path A không chứng minh Path B tốt; HTTP 502/504 trả về client có thể do upstream TCP/TLS hoặc backend chậm. Ghi source/destination IP, port, NAT mapping và backend được chọn cho từng chặng.

## 3. Dấu hiệu phân biệt nhanh

| Triệu chứng đo được | Giả thuyết ưu tiên | Cần đối chứng |
| --- | --- | --- |
| NIC ở gần negotiated rate, RTT tăng khi tải, queue/drop tăng | Link/route congestion hoặc policer | Counter trên router/link, loss/RTT, chiều và path thật. |
| NIC thấp, một CPU core 100%, host CPU tổng chỉ 5% | Single-thread CPU/TLS/nén | Per-thread CPU, app produce rate, TLS/profile. |
| CPU còn dư, source disk read khoảng 40 MB/s, app tải ~38 MB/s | Disk đọc nguồn hoặc remote storage | Read latency/queue, cache behavior, network-only control. |
| Receiver disk write chậm, TCP receive window về zero | Receiver không đọc kịp TCP | Disk/CPU/GC/queue ở receiver, TCP window updates. |
| Một TCP flow ~180 Mbit/s, nhiều flows tổng ~740 Mbit/s | Per-flow/cwnd/rwnd/single-thread/policer | RTT/BDP, CPU mỗi core, test P1 vs P4. |
| Iperf3 nhanh, HTTPS chậm | Application/TLS/storage hoặc test path khác | Đo đúng chặng, port, workload, ứng dụng và CPU/disk. |
| Chỉ chiều upload chậm | Path bất đối xứng hoặc sender/sink khác | Reverse test, route, CPU/disk hai bên. |
| HTTP TTFB 6 s, sau đó download 90 MB/s | Queue/DB/worker ở app | Tracing, proxy upstream timing, DB metrics. |
| Lỗi chỉ khi data lớn, SYN/TLS bước đầu vẫn tốt | PMTU/packet size, disk hoặc flow control | ICMP PTB, retransmission, data size threshold, disk. |

Một dấu hiệu **không phải bằng chứng quyết định**. Ví dụ zero-window có thể phát sinh do disk ghi chậm hoặc ứng dụng cố tình pause; mỗi khả năng cần metrics độc lập.

## 4. Giới hạn mạng: link, RTT, TCP và packet loss

### 4.1. Kiểm tra link/routing đúng chặng

Linux xem read-only:

~~~bash
date --iso-8601=seconds
ip -br addr
ip -4 route get 203.0.113.20
ip -s link show dev ens160
ethtool ens160
ethtool -S ens160
~~~

Đọc `Speed`/`Duplex`/`Link detected` nếu driver báo được, RX/TX bytes, errors, dropped/overruns và driver-specific counters. Phân biệt:

- Tổng counter từ khi interface lên **không phải** rate; tính delta trong cửa sổ 1–10 giây cùng phép thử.
- `Speed 1 Gbit/s` chỉ là link cục bộ, không mô tả toàn path hoặc policer của cloud/VPN.
- Interface ảo có thể không báo link speed hữu ích.
- `rx_dropped` có nhiều nguyên nhân/semantics theo driver; không coi mọi drop là packet loss trên Internet.
- Route lookup cho biết hướng/source **dự kiến**, app có thể dùng proxy, VRF hoặc network namespace khác.

Khi traffic không bão hòa link nhưng throughput chậm, tránh vội tăng link capacity; kiểm tra những giới hạn phía sender, receiver, TCP và policy.

### 4.2. RTT và bandwidth-delay product (BDP)

~~~text
BDP ≈ capacity (bits/s) × RTT (s)

Ví dụ:
  Capacity = 1.000.000.000 bit/s
  RTT      = 0,040 s
  BDP      = 40.000.000 bit = 5.000.000 byte ≈ 5 MB
~~~

Để dùng gần hết link 1 Gbit/s với RTT 40 ms, cần khả năng có khoảng **5 MB dữ liệu in flight** trong ví dụ lý tưởng. Nếu usable TCP flight size bị giới hạn ở 64 KiB:

~~~text
64 KiB / 0,040 s = 65.536 byte / 0,040 s
                 ≈ 1,64 MB/s ≈ 13,1 Mbit/s
~~~

Đây là **ước lượng giới hạn theo cửa sổ** trong điều kiện dòng truyền bị window-limited, không phải công thức dự báo TCP chính xác. TCP thực còn chịu congestion, packet loss, ACK timing, pacing, flow control và application delays.

### 4.3. Congestion window và receive window không tương đương

| Cơ chế | Ai điều tiết | Biểu hiện |
| --- | --- | --- |
| **Congestion window (cwnd)** | Sender TCP theo congestion control và tín hiệu đường đi | Sender bị giới hạn lượng unacknowledged bytes; có thể giảm khi phát hiện congestion. |
| **Receive window (rwnd)** | Receiver TCP thông báo lượng buffer còn nhận được | Khi giảm/zero, sender phải giảm/ngừng bulk data theo flow control. |
| **Socket send buffer** | Kernel và cấu hình socket/ứng dụng | App gửi vào kernel nhanh hoặc bị block; không bằng bytes đã lên wire. |
| **HTTP/2/gRPC flow control** | Giao thức tầng ứng dụng/proxy | Stream/connection bị chặn dù TCP path không loss. |

Trực giác:

~~~text
Dữ liệu có thể đang "bay" <= giới hạn phù hợp của
  min(cwnd, usable advertised receive window, các giới hạn send ...)
~~~

Với Wireshark, cần có SYN/SYN-ACK để giải mã **TCP window scaling** chính xác. Capture bắt đầu sau handshake có thể hiển thị advertised window khó diễn giải; không xem field window trong một packet đơn lẻ là mức throughput tối đa.

### 4.4. Retransmission không xác định nơi mất gói

Trong Wireshark, các display filters hữu ích:

~~~text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.zero_window
tcp.analysis.zero_window_probe
tcp.analysis.window_full
~~~

Đó là **dấu hiệu/heuristics từ capture**. Nếu PCAP thiếu packets do filter, kernel drops, bắt đầu muộn hoặc offload, kết quả có thể bị lệch. Muốn định vị loss:

1. Ghi 5-tuple, interface, timestamp, route và NAT.
2. So TCP SEQ/ACK/SACK trên sender và receiver cùng connection.
3. Kiểm tra capture-completeness ở cả hai điểm, NIC drops và clock offset.
4. Xem queue/policer/drop logs của điểm trung gian.
5. Chỉ kết luận điểm drop khi có bằng chứng phù hợp tại đúng hop.

### 4.5. PMTU làm gói nhỏ qua, dữ liệu lớn đứng

VPN/tunnel có thể giảm Path MTU. TCP SYN và health check nhỏ hoạt động, nhưng gói lớn không đi qua nếu ICMPv4 Fragmentation Needed hoặc ICMPv6 Packet Too Big không về nguồn; cũng có thể do TCP MSS/PMTUD khác nhau giữa hướng upload và download. Cần quan sát kích thước packet, ICMP PTB, flow direction và tunnel overhead. Không tự hạ MTU cả hệ thống hoặc bật MSS clamping tùy ý.

## 5. Giới hạn CPU: đo đúng core, thread và cgroup

### 5.1. CPU tổng thấp vẫn có thể nghẽn nặng

~~~text
Server có 32 logical CPUs:
  Một thread TLS encode: 100% trên một CPU
  Các CPUs còn lại: gần idle

CPU trung bình toàn host: ~3,1%
Throughput của 1 stream: bị ràng buộc bởi thread đó
~~~

Giới hạn CPU có thể nằm ở:

- App serialization, gzip, hashing, parsing, mã hóa TLS.
- Proxy reverse TLS termination, mTLS handshake, HTTP/2 frame processing.
- VPN encryption, NAT/conntrack, kernel networking, interrupts/softirq.
- Event-loop một thread, lock contention, worker pool, GC pauses.
- Container cgroup CPU quota/throttling.
- VM hypervisor steal hoặc CPU affinity không cân bằng.

**CPU tổng không thể thay CPU per-core/per-thread.** Một process có nhiều threads có thể hiển thị 250% CPU theo cách tính 100%/core; đó không phải CPU “vượt” 100% toàn máy.

### 5.2. Các lệnh Linux quan sát

~~~bash
date --iso-8601=seconds
uptime
mpstat -P ALL 1 5
vmstat 1 5
pidstat -u -p 1234 1 5
ps -p 1234 -o pid,ppid,stat,%cpu,%mem,comm
top -H -p 1234
~~~

`1234` chỉ là PID minh họa; thay bằng process đúng. `mpstat`/`pidstat` thuộc bộ sysstat, có thể chưa cài. Đọc user/system/softirq/steal, per-core usage, thread nóng, runnable queue và context switching **trong cùng thời gian throughput chậm**.

`%iowait` cao có thể hỗ trợ nghi I/O chậm, nhưng không phải số đo trực tiếp phần trăm mỗi request đợi disk. Khi CPU không cao nhưng latency vẫn lớn, xem worker blocking, lock, network waits và disk.

### 5.3. Cgroup quota và CPU steal

Container có quota 1 CPU chạy trên host 32 CPUs có thể bị throttle ngay khi host CPU chỉ ~5%. Với cgroup v2, file `cpu.stat` trong **cgroup đúng của workload** có thể chứa `nr_throttled` và `throttled_usec`. Đọc **delta theo thời gian**, đối chiếu CPU usage và application queue. Không tự tăng CPU quota hoặc tắt isolation khi chưa xác minh owner/ảnh hưởng.

VM `%steal` cao có thể phản ánh hypervisor chưa cấp đủ CPU lúc guest sẵn sàng chạy; đồng thời cần kiểm tra host metrics/neighbor VMs. Không mặc định mọi CPU wait là network bottleneck.

### 5.4. Interrupt/softirq và packet rate

Một host có thể xử lý nhiều **packets per second** dù bitrate chưa chạm 10 Gbit/s. Nhiều gói nhỏ tạo chi phí xử lý per-packet lớn, khiến một CPU/IRQ queue bão hòa. Bằng chứng: softirq high, NIC ring drops, driver counters, per-core IRQ imbalance. Thay RSS/IRQ affinity/offload chỉ khi có baseline, owner và rollback; packet capture trên host có thể bị ảnh hưởng bởi TSO/GSO/GRO.

## 6. Giới hạn đĩa, page cache và storage từ xa

### 6.1. Nguồn đọc chậm hoặc đích ghi chậm

~~~text
Source file -> page cache -> app read -> TCP send
                                      -> network
                                      -> TCP recv -> app read -> target disk
~~~

Nếu source đọc được 40 MB/s thì throughput file HTTP có thể bị chặn quanh mức đó, kể cả NIC cho 125 MB/s. Nếu receiver ghi file chỉ 25 MB/s, app có thể đọc socket chậm, TCP receive window thu hẹp và sender tạm ngừng.

`Page cache` khiến cùng file đọc lại lần sau có thể ở tốc độ RAM chứ không còn đọc disk vật lý. Vì vậy so “file A từ cache” và “file B từ disk” chưa phải kiểm chứng cùng điều kiện.

### 6.2. Các metrics cần đo

| Metric | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| Read/write MB/s | Lượng data qua device/volume | So với giới hạn và khối lượng ứng dụng. |
| IOPS | Số thao tác I/O mỗi giây | Random small I/O có thể chạm IOPS trước MB/s. |
| Await/latency | Thời gian I/O hoàn thành | Tăng đồng thời request chậm là một chỉ dấu. |
| Queue depth | Yêu cầu tồn đọng | Giá trị tốt/xấu tùy thiết bị, multi-queue. |
| Device `%util` | Tỷ lệ thời gian có I/O trong mẫu | Không là phép đo saturation tuyệt đối của NVMe/SSD nhiều queue. |
| Cache hit/miss | Dữ liệu đến từ RAM hay disk | Có thể làm test lặp nhanh bất thường. |
| Remote storage metrics | NFS/SMB/object store/cloud block volume | Local disk counters có thể không mô tả backend storage. |

### 6.3. Lệnh Linux đọc-only

~~~bash
iostat -xz 1 5
pidstat -d -p 1234 1 5
vmstat 1 5
df -h
~~~

Kiểm tra đúng volume chứa file nguồn/đích. `df` cho dung lượng còn, không đo I/O throughput. Nếu file qua NFS/SMB thì chậm có thể do **storage network và server** ở một chặng khác; đừng chỉ nhìn NVMe local rồi nói disk không liên quan.

Không chạy benchmark `dd`/`fio` ghi trên thiết bị dữ liệu production để “thử”: có thể phá dữ liệu, làm đầy đĩa và thay đổi page cache. Chỉ dùng môi trường thử và lệnh/dataset được chủ hệ thống phê duyệt.

## 7. Giới hạn tiến trình gửi và nhận

### 7.1. Sender application-limited

Một TCP sender có cwnd, rwnd, link và RTT phù hợp vẫn chậm nếu không cấp byte đều đặn:

- Mỗi batch phải đợi truy vấn DB, xử lý JSON, nén.
- Worker pool nhỏ, một thread ghi socket.
- Token-bucket/rate limit, proxy throttling hoặc chờ dependency.
- Event-loop bị block hoặc GC pause.
- Ứng dụng gửi từng chunk rồi chờ ACK/response ở tầng business trước chunk tiếp.

**Dấu hiệu:** NIC transmit còn dư; TCP không liên tục bị congestion/receiver window giới hạn; app logs cho thấy gap giữa các writes hoặc queue nội bộ.

### 7.2. Receiver application-limited

Receiver có thể ngừng đọc socket vì:

- Ghi đĩa hoặc DB commit chậm.
- Decode/decompress nặng CPU.
- Worker queue đầy, lock contention, GC pause.
- Chủ động thực hiện backpressure.

Khi receive buffer đầy, TCP window có thể về 0. **TCP Zero Window là cơ chế flow control**, không nhất thiết là lỗi mạng. Để xác định disk là nguyên nhân, cần thấy receiver disk write latency/queue, app read rate và TCP window events cùng timestamp.

### 7.3. Phân biệt bytes đã write() và bytes hoàn tất

~~~text
A. App tạo bytes
B. OS nhận bytes vào TCP send buffer
C. NIC/path chuyển packet
D. Peer TCP ACK bytes
E. Receiver app đọc bytes
F. Receiver xử lý/commit/fsync hoàn tất
~~~

Một lệnh `write()` return ở B không chứng minh D hoặc F. Một TCP ACK ở D không chứng minh database commit đã xong ở F. Vì vậy application goodput, TCP throughput và business completion time có thể khác xa nhau.

### 7.4. HTTP/2 và gRPC

HTTP/2 stream và connection có flow control riêng, **không đồng nghĩa TCP receive window**. gRPC stream có thể chậm vì deadline, max concurrent streams, producer/consumer rate, queue, proxy buffering hoặc RPC retry, dù TCP không loss. Phải đọc HTTP/2/gRPC metrics và logs tương ứng, không chỉ TCP flags.

## 8. Quy trình chuẩn bị phép đo song song

1. Xác định request/workload, bytes hữu ích, source/destination IP:port, route, proxy, IP family và **chiều dữ liệu**.
2. Xác định mạng, app sender, app receiver, disk nguồn, disk đích và các dịch vụ phụ thuộc.
3. Ghi đồng hồ/offset giữa host; chọn cửa sổ baseline và cửa sổ lỗi.
4. Sample CPU per-core/process, disk I/O/latency, NIC bytes/drops và TCP socket cùng thời gian.
5. Ghi tốc độ ứng dụng (bytes/tổng thời gian), TTFB, request ID, HTTP/gRPC status, retries.
6. Thực hiện **một** đối chứng có phê duyệt; không thay đồng thời firewall, MTU, concurrency, buffer và TLS.
7. Đưa ra kết luận theo mức độ chắc chắn, chỉ thay cấu hình sau owner/approval.

~~~text
10:19:50  Bắt đầu lấy baseline CPU/disk/NIC/socket
10:20:00  Bắt đầu request thử có giới hạn
10:20:01  Đo rate + resource usage + app log
10:20:10  Đo rate + TCP RTT/retransmission/window
10:20:20  Kết thúc test; ghi bytes, status, duration
10:20:25  Bảo quản capture/metrics để so cùng timeline
~~~

Không đo TCP lúc 10:20 rồi dùng CPU snapshot 10:30 để khẳng định CPU không ảnh hưởng lỗi trước đó. Một lỗi vài giây cần độ phân giải tương ứng, còn trung bình 5 phút có thể che mức 100% trong 2 giây.

## 9. Đối chứng bằng iperf3 với giới hạn an toàn

### 9.1. iperf3 đo điều gì?

`iperf3` gửi data giữa **iperf3 client và iperf3 server**. TCP test có thể cho throughput, retries và nhiều thông tin transport tùy phiên bản/OS. Nó **không mô phỏng đầy đủ** việc đọc file từ đĩa, giải mã JSON, TLS termination, HTTP gateway, gRPC, queue/DB hoặc ghi file phía nhận.

Vì vậy:

- **Iperf nhanh, HTTPS chậm:** ứng viên gây chậm có thể là app, disk, TLS, proxy; cũng có thể iperf đã đi qua port/path khác.
- **Iperf chậm:** phải kiểm tra CPU của chính test endpoints, route, window, packet loss, QoS và tải nền, không tự kết luận ISP lỗi.
- **Một flow chậm, nhiều flow tổng nhanh:** có thể là TCP cwnd/rwnd, RTT/BDP, CPU một core, per-flow policer hoặc ECMP; không có nghĩa phải tăng connection count của mọi app.

### 9.2. Chuẩn bị server thử nghiệm

Chỉ dùng một endpoint đã được owner duyệt. Ví dụ minh họa:

~~~bash
iperf3 --version
iperf3 -s -p 5201
~~~

`-s` mở TCP listener, là thay đổi trạng thái hệ thống. Không tự mở public port 5201 trên production hoặc chạy test trước khi có lịch/cơ chế dừng, quota và security approval.

### 9.3. Ba phép đo có kiểm soát

Giả sử có test server `192.0.2.40` (phải thay bằng IP thật đã được phép):

~~~bash
# Một TCP stream client -> test server.
iperf3 -c 192.0.2.40 -p 5201 -t 10 -O 2 -P 1 -J

# Một TCP stream chiều ngược server -> client.
iperf3 -c 192.0.2.40 -p 5201 -t 10 -O 2 -P 1 -R

# Bốn TCP streams, chỉ khi có quyền và quota.
iperf3 -c 192.0.2.40 -p 5201 -t 10 -O 2 -P 4
~~~

- `-t 10` là thời gian gửi thử.
- `-O 2` bỏ qua phần warm-up đầu theo cơ chế tool.
- `-P` số parallel TCP streams.
- `-R` đảo chiều gửi data.
- `-J` tạo JSON output nếu tool hỗ trợ.

**Cảnh báo:** TCP iperf3 có thể cố dùng hết băng thông còn trống, tạo queue và ảnh hưởng dịch vụ khác. Chạy các thử nghiệm **tuần tự**, ngắn, được phê duyệt và có giám sát CPU/disk/link hai đầu. Không tăng số streams đến hàng chục để “đạt tốc độ thiết kế”.

### 9.4. Ví dụ một flow khác nhiều flows

~~~text
P1: 180 Mbit/s
P4: 740 Mbit/s tổng
Link cục bộ: 1 Gbit/s
RTT: 60 ms
~~~

Đúng là P4 có tổng throughput cao hơn trong test, nhưng cần xem TCP window/BDP, per-flow policy, CPU theo core, tool threading và ECMP. Iperf3 chạy cổng 5201 không nhất thiết có cùng QoS, path hoặc proxy như HTTPS/443. Không kết luận mạng ứng dụng “chắc chắn tốt” từ một test iperf nhanh.

### 9.5. UDP test có rủi ro riêng

Có thể dùng chế độ UDP `-u` và rate cap `-b` khi môi trường đã chuẩn bị, nhưng không tự gửi UDP mức cao để tìm ngưỡng bão hòa. UDP loss/jitter của iperf có thể do CPU/scheduler tại sender hoặc receiver, chứ không riêng router. Với QUIC/DNS, cần phép thử đúng giao thức, không suy từ TCP MSS.

## 10. Đo HTTP/TLS và application throughput bằng curl

### 10.1. Phép thử read-only có giới hạn

Một endpoint health/dataset **được phép**:

~~~bash
curl -sS --connect-timeout 4 --max-time 30 \
  -o /dev/null \
  -w 'remote=%{remote_ip} local=%{local_ip} http=%{http_code} bytes=%{size_download} speed_Bps=%{speed_download} dns_s=%{time_namelookup} connect_s=%{time_connect} tls_s=%{time_appconnect} ttfb_s=%{time_starttransfer} total_s=%{time_total}\n' \
  https://api.example.test/health
~~~

Lưu ý:

- `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, `time_total` là **mốc tích lũy từ đầu transfer**, không được gọi từng số là thời lượng một phase riêng.
- `speed_download` là bytes/s của data download theo thống kê curl, không phải link speed.
- `-o /dev/null` **không ghi file body ở client** nhưng vẫn tải dữ liệu, xử lý TLS và tạo tải server.
- `http=000` trong template biểu thị chưa có HTTP response hợp lệ, không phải status 000 do server trả.
- Proxy environment có thể khiến `remote_ip` chỉ là IP proxy; phải ghi route/proxy và backend thực.
- Không dùng `curl -k` để bỏ kiểm tra chứng thư TLS hoặc POST/PUT tải nặng làm thay đổi dữ liệu thật.

### 10.2. Các mẫu timing và giả thuyết

| Mẫu | Nhánh cần điều tra |
| --- | --- |
| DNS mất vài giây, connect nhanh | Resolver/upstream DNS/AAAA selection. |
| TCP connect timeout, chưa TLS | Route/firewall/SYN return, listener. |
| Connect nhanh, TLS handshake lâu | TLS CPU/server policy, round trips, proxy. |
| TLS tốt, TTFB 7 giây | Worker pool, DB, queue, disk read, upstream service. |
| TTFB nhanh, body 40 MB/s | Network steady-state, CPU/TLS, source read, receiver read/write. |
| Curl discard nhanh, app lưu file chậm | Receiver disk/processing có thể giới hạn; vẫn phải so công cụ/workload. |

Một request trả HTTP 502 ở proxy có thể đi qua client → proxy tốt nhưng lỗi ở proxy → upstream. Cần tách flow, không đo sai chặng.

## 11. Linux: TCP socket và tài nguyên đúng lúc

### 11.1. Socket TCP của flow bị lỗi

~~~bash
date --iso-8601=seconds
ss -tin
~~~

Tìm đúng source/destination IP:port. Tùy kernel/phiên bản tool, có thể có `rtt`, `rto`, `cwnd`, `ssthresh`, `retrans`, `pacing_rate`, `mss`, `pmtu`, `advmss`, `bytes_sent`, `bytes_acked`, `rwnd_limited`, `sndbuf_limited` hoặc `app_limited`.

- Không phải mọi field được cung cấp ở mọi socket.
- `advmss` không phải con số PMTU đã đo.
- Một snapshot không phản ánh cả khoảng; dùng delta nếu muốn tính rate.
- `ss -ti` trên host có thể không thấy process trong network namespace khác.

Một lệnh xem TCP/IP stack counters:

~~~bash
nstat -az
~~~

Đây thường là counters theo host/network namespace, **không tự quy** mọi retransmission vào riêng request đang chẩn đoán. Lấy delta trong cùng cửa sổ, xem các flows khác và so PCAP nếu cần.

### 11.2. Thu metrics đồng thời

~~~bash
# Interface/driver.
ip -s link show dev ens160
ethtool -S ens160

# CPU từng core và process.
mpstat -P ALL 1 5
pidstat -u -p 1234 1 5

# Disk và I/O theo process.
iostat -xz 1 5
pidstat -d -p 1234 1 5

# TCP socket.
ss -tin
~~~

Đây là các ví dụ đọc-only. `1234` là PID giả định. Các lệnh có khoảng lấy mẫu **nên được chạy cùng thời điểm bởi công cụ giám sát phù hợp**; nếu lần lượt chạy `mpstat 1 5` rồi `iostat 1 5`, thực tế chúng quan sát hai khoảng khác nhau. Ghi mốc thời gian/clock offset và workload.

Nếu CPU/disk snapshot thấp sau lỗi, không đủ loại trừ spike 2 giây lúc sự cố. Xem lịch sử monitoring có độ phân giải phù hợp.

## 12. Windows: socket, NIC, CPU và đĩa

PowerShell đọc-only:

~~~powershell
Get-Date -Format o
Get-NetAdapter | Select-Object Name, Status, LinkSpeed
Get-NetAdapterStatistics | Select-Object Name, ReceivedBytes, SentBytes
Get-NetTCPConnection -State Established | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess
Get-Process -Id 1234 | Select-Object Id,ProcessName,CPU,WorkingSet64
~~~

`CPU` từ `Get-Process` thường là **CPU seconds tích lũy**, không phải phần trăm tức thời. Dùng counter/delta để xác định một thread/core hot.

Ví dụ một lệnh lấy performance counters (tên counter có thể khác theo ngôn ngữ/OS):

~~~powershell
Get-Counter -Counter '\Processor(_Total)\% Processor Time','\PhysicalDisk(_Total)\Avg. Disk sec/Transfer','\Network Interface(*)\Bytes Total/sec' -SampleInterval 1 -MaxSamples 5
~~~

Cần xem **CPU theo logical core/thread**, disk đúng volume và NIC thực của flow; các counters tổng chỉ cho biết toàn host. Nếu counter không tồn tại, tìm đường dẫn hỗ trợ bằng `Get-Counter -ListSet` hoặc Performance Monitor; không kết luận không có dữ liệu CPU/disk.

VPN adapter, Hyper-V virtual NIC, driver offload và SMB/network storage có thể gây khác biệt giữa host metrics, packet trên dây và ứng dụng. Tránh cài thêm capture driver/profiler hoặc tạo lưu lượng nặng trên production không được phép.

## 13. Wireshark: transport clues không phải kết luận nguyên nhân

### 13.1. Chọn đúng TCP stream

Trong Wireshark:

- `Statistics → Conversations`: định vị flow và IP:port.
- `Statistics → I/O Graphs`: quan sát bytes/packets theo thời gian.
- `Statistics → TCP Stream Graphs → Throughput`: xem throughput một stream.
- `Time-Sequence (Stevens)`: sequence progression/retransmissions.
- `Analyze → Expert Information`: tổng hợp các cảnh báo dựa trên dissector.

Đảm bảo capture có cả hai chiều và đủ đầu connection, xác minh BPF/filter, snaplen, dropped statistics. Một stream graph chỉ đại diện packets có trong file, không phải tất cả traffic trên path.

### 13.2. TCP display filters hữu ích

~~~text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.zero_window
tcp.analysis.zero_window_probe
tcp.analysis.window_full
tcp.flags.reset == 1
~~~

**Zero Window** hỗ trợ giả thuyết receiver không tiêu thụ socket đủ nhanh; có thể do disk/CPU/GC/queue. **Window Full** cho biết sender đã sử dụng cửa sổ mà công cụ ước lượng. **Retransmission** có thể do network loss, reordering, delayed ACK hoặc capture missing. **RST** có thể được endpoint hoặc middlebox tạo. Không một flag đơn lẻ xác định chính xác nguyên nhân hoặc thiết bị.

### 13.3. Ví dụ receiver TCP backpressure

~~~text
10:20:00.001  Server -> Client TCP Data Len=1448
10:20:00.005  Client -> Server ACK Window=0
10:20:01.005  Server -> Client TCP Zero Window Probe
10:20:01.010  Client -> Server ACK Window=0
10:20:05.100  Client -> Server Window Update
10:20:05.120  Server -> Client TCP data tiếp tục
~~~

Mẫu giả định. Khi window=0, sender có thể không gửi bulk data dù mạng vẫn còn bandwidth. Đọc receiver app read rate, disk write latency, GC/CPU cgroup và flow control; **đừng coi Zero Window là bằng chứng network congestion**.

### 13.4. TLS/gRPC là các lớp khác

TCP ACK chỉ chứng tỏ TCP receiver xác nhận bytes, không đảm bảo business transaction đã commit. TLS thường mã hóa HTTP payload; Wireshark không tự thấy HTTP status nếu không có cách giải mã được phép. HTTP/2 connection/stream windows là flow control riêng; gRPC deadline/worker pool có thể giới hạn throughput dù TCP khỏe. Phải dùng proxy/app logs và request ID.

## 14. Phép thử thay đúng một biến

1. **Network-only vs app:** đo iperf ở endpoint/path được duyệt và cùng thời gian, rồi so app throughput; ghi khác biệt TLS, port và proxy.
2. **RAM/cache vs disk:** dùng dataset/endpoint thử tương đương; cache hot có thể khác disk cold, không xóa cache production theo phản xạ.
3. **Discard vs ghi file:** `curl -o /dev/null` có thể tách disk ghi client khỏi download, nhưng khác tool/application code path; cần log và disk metrics.
4. **Một vs nhiều TCP streams:** kiểm tra per-flow window/CPU/QoS; không mặc định tăng concurrency product.
5. **Download vs upload:** đổi chiều test cũng đổi sender CPU/source và receiver sink, không chỉ thay network direction.
6. **Nén/TLS:** chỉ so trong lab/canary được duyệt, không tắt TLS verification/mTLS production để “tăng tốc”.

Nếu thay đồng thời nhiều cấu hình, kết quả cải thiện không cho biết thay đổi nào hữu hiệu. Đặt baseline và rollback trước mỗi thử nghiệm tác động hệ thống.

## 15. Tình huống A — Một core CPU làm download HTTPS chậm

**Bối cảnh giả định:** VM backend có 16 logical CPUs, NIC 10 Gbit/s. Một kết nối HTTPS chỉ đạt 85 MB/s. Dashboard CPU tổng khoảng 7%, driver không cho thấy drop bất thường.

**Quy trình:**

1. Đo cùng cửa sổ: bytes gửi theo ứng dụng, NIC transmit và TCP retransmissions.
2. `mpstat -P ALL` cho thấy một CPU core đạt 100% trong thời gian download.
3. `top -H`/`pidstat` cho thấy một worker mã hóa TLS hoặc nén dùng gần trọn core.
4. Disk read có throughput lớn hơn mức app gửi; receiver window và cwnd không liên tục là giới hạn chính.
5. Một phép đối chứng trong lab tối ưu việc xử lý nhiều worker/giảm chi phí encode làm throughput tăng theo giả thuyết.

**Kết luận có điều kiện:** CPU một thread là nút thắt phù hợp, dù CPU tổng thấp. Không nâng NIC hoặc tắt TLS trên production để thử. Nếu chỉ có snapshot CPU một lần, kết luận chưa đủ mạnh.

## 16. Tình huống B — Đĩa nguồn chậm dù link còn dư

**Bối cảnh:** Server stream file lớn từ cloud block volume. Link 1 Gbit/s, app download khoảng 38 MB/s. Volume read throughput ~40 MB/s và latency/queue tăng khi tải. NIC TX không gần capacity.

**Đối chiếu:**

- Đúng volume chứa file đang được đọc, không phải OS disk.
- CPU sender/TLS vẫn có dư.
- TCP ACK/receive window không cho thấy receiver backpressure kéo dài.
- Network-only test trên endpoint được phép đạt tốc độ cao hơn, nhưng có thể dùng path/port khác.
- File đã cache có thể đạt tốc độ cao hơn file đọc thực từ volume, nếu test tương đương.

**Kết luận:** Source storage read path là ứng viên mạnh; trước thay đổi cần xác nhận disk metrics và pattern read của app. Với NFS/SMB, đây có thể là **storage network/backend khác** chứ không phải local disk. Tránh chạy benchmark ghi thô vào volume sản xuất.

## 17. Tình huống C — Đĩa nhận chậm làm TCP Window về zero

**Bối cảnh:** Client tải file và ghi vào volume có write latency cao. Server gửi data tới khi receiver advertised window về 0, sau đó chỉ có zero-window probes và window updates.

**Chuỗi chứng cứ nên có:**

1. Wireshark ghi Window=0 đúng lúc goodput giảm.
2. Client disk write queue/latency tăng và application read socket rate giảm.
3. CPU/GC/lock của client cũng được đo để loại trừ nguyên nhân không phải disk.
4. Một phép tải được phép bỏ ghi file trên cùng path cải thiện throughput.
5. Server không có bằng chứng network loss cùng thời điểm; khi Window Update xuất hiện, data lại tiếp tục.

**Kết luận:** Receiver không tiêu thụ data đủ nhanh; disk write là một giải thích phù hợp nếu có metrics và đối chứng. TCP flow control đang bảo vệ receiver, không phải bản thân protocol “hỏng”.

## 18. Tình huống D — Một TCP flow chậm, bốn flows tổng nhanh

**Bối cảnh:** iperf3 P1 đạt ~170 Mbit/s trên link 1 Gbit/s, P4 tổng ~700 Mbit/s. RTT ~60 ms.

**Các giả thuyết:**

- Một flow không có đủ cwnd/rwnd/socket buffer cho BDP.
- Per-flow policer hoặc traffic class khác nhau.
- Single-thread test endpoint/CPU bị giới hạn.
- Packet loss ảnh hưởng từng congestion-control flow khác nhau.
- ECMP dẫn các flows qua path khác nhau.
- P4 tạo contention mới hoặc làm giảm fairness.

**Kết luận đúng:** P4 sử dụng aggregate capacity tốt hơn trong lần thử ấy. Không đồng nghĩa app single-stream phải đạt 700 Mbit/s; cần xem TCP info, CPU per-core, route và policy trước khi thay concurrency.

## 19. Tình huống E — Congestion và queue tăng trên đường mạng

**Bối cảnh:** Khi lượng tải tăng, p99 API latency xấu đi; interface gần link capacity, RTT tăng từ 8 ms lên 95 ms, retransmissions tăng, router có queue drop logs.

**Bằng chứng cần kiểm tra:**

- RTT của đúng path/tunnel và cùng thời điểm, không lấy ping giờ khác.
- Link rate, utilization, policer/shaper/QoS, queues/drops và chiều truyền thực.
- Sender/receiver CPU, disk và application queue để xác định có thêm giới hạn cục bộ không.
- Packet captures ở hai phía path nghi vấn, có đánh giá capture drop.
- Có hay không retransmit của gói không tới receiver, ACK path chậm hoặc reordering.

**Kết luận có cơ sở:** network congestion/queue là ứng viên mạnh khi các metrics trùng nhau theo thời gian. Nhưng chưa thể chỉ đích danh một router nếu không có log/đối chứng ở hop ấy. Không thay MTU/TCP buffers theo cảm giác.

## 20. Tình huống F — TTFB cao do worker pool

**Bối cảnh:** TCP/TLS kết nối trong 50 ms. TTFB khoảng 6 giây; khi response bắt đầu, tải body đạt 90 MB/s. App worker queue dài và DB connection pool waiting, còn NIC/disk không bão hòa trong giai đoạn chờ.

**Phân tích:**

- Tốc độ **stream body** sau TTFB cho thấy path tải data có thể cao trong điều kiện ấy.
- Delay 6 giây xuất hiện trước response, gợi ý ứng dụng/DB/queue hoặc proxy upstream.
- Một phép iperf3 nhanh không giải thích nguyên nhân TTFB; cần request tracing và timings ở proxy/backend.
- Có thể có DNS/TLS/proxy retries trước backend; so timeline thực để không quy sai.

**Kết luận:** Application service/queue time là ứng viên ở giai đoạn TTFB. Không tăng đường mạng khi bottleneck là worker pool hay DB.

## 21. Tình huống G — Pod bị CPU throttle khi host vẫn rảnh

**Bối cảnh:** Host 32 CPUs có utilization ~5%, nhưng container làm TLS/gzip chậm; cgroup `nr_throttled` tăng mạnh đúng lúc throughput giảm.

**Đối chiếu:**

- Kiểm tra cgroup/CPU quota thực của pod, không chỉ host CPU.
- Lấy delta throttling và CPU usage trong thời gian tải.
- So hot threads, app data producer rate và TCP cwnd/rwnd.
- Kiểm tra runtime/namespace và background workloads, tránh so process PID sai.

**Kết luận:** Giới hạn CPU ở scope container có thể là nút thắt mặc dù host còn nhiều CPU. Tối ưu quota/worker theo owner; không bỏ isolation hay tăng CPU cho mọi pod theo phỏng đoán.

## 22. Tình huống H — Proxy buffering hoặc receiver app chậm

**Bối cảnh:** Client truy cập `/export` qua proxy. Backend log ghi tạo response nhanh, proxy nhận upstream đầy đủ sớm nhưng gửi xuống client chậm. Client chỉ thấy HTTP 200 sau thời gian dài, backend NIC không còn bận.

**Những nơi cần đo:**

- Proxy TCP/TLS A client-side vs proxy TCP/TLS B backend-side.
- Proxy response buffering, memory/disk spill, worker scheduling, rate limits.
- Client receive window, CPU/disk write và network path chiều proxy → client.
- Cùng request ID/trace across proxy và backend; phải ghi timestamps và clock offset.
- Nếu proxy ghi body vào temporary file, disk I/O trên **proxy** có thể là nút thắt dù backend và client disk tốt.

**Kết luận:** “Backend gửi nhanh” không đồng nghĩa “client nhận nhanh”; proxy có CPU/storage/flow control riêng. Không mở firewall backend hay thay timeout mạng khi logs chỉ ra proxy buffering.

## 23. Ma trận quyết định theo bằng chứng

| Quan sát | Nút thắt nên ưu tiên | Bước xác minh |
| --- | --- | --- |
| Port 100 Mbit/s thay vì 1 Gbit/s dự kiến | Link negotiation/cáp/port | Speed/duplex và switch/router interface counters. |
| NIC TX thấp, một CPU core 100% | Sender CPU/TLS/encode | Per-thread CPU, producer rate, lab control. |
| Host CPU thấp, pod throttled tăng | CPU quota/cgroup | CPU.stat delta, cgroup scope, worker metrics. |
| Source disk read ~40 MB/s, app goodput ~38 MB/s | Source I/O/storage | I/O latency/cache, network-only control. |
| Receiver disk write await cao, TCP Zero Window | Receiver disk/app backpressure | App read rate, disk queue, window updates. |
| RTT và router queue/drop tăng cùng throughput giảm | Network congestion/QoS | Capture đa điểm, flow-level telemetry. |
| P1 thấp, P4 tổng cao | Per-flow window/CPU/policy/ECMP | RTT/BDP, per-core CPU, policer, path. |
| TCP/TLS nhanh, TTFB 6 s | App/DB/proxy queue | Trace spans, backend logs, worker pool. |
| Body tải nhanh vào /dev/null, lưu file chậm | Client storage/processing | Client disk metrics, same-path controlled test. |
| HTTP 502 trên proxy nhưng client TCP bình thường | Proxy upstream/connect/backend | Upstream flow, TLS, backend health. |
| UDP/QUIC chậm nhưng TCP MSS clamp hữu hiệu | UDP PMTU/protocol/path | UDP traffic, ICMP PTB, QUIC logs. |
| TCP retransmission markers tăng | Loss hoặc capture artifact | SEQ/ACK/SACK, capture drops và multi-point logs. |

Một incident có thể có **nhiều bottlenecks theo các giai đoạn khác nhau**. Nên báo cáo giai đoạn nào bị giới hạn, thay vì một nhãn duy nhất “mạng chậm”.

## 24. Quy trình 8 bước chẩn đoán hoàn chỉnh

**Bước 1 — Định nghĩa vấn đề có đơn vị.** Ghi “tải 800 MB trong 20 s = 40 MB/s” thay vì “copy file rất chậm”. Ghi số connections, concurrency, HTTP code, timeout và nguồn/đích.

**Bước 2 — Xác nhận path thật.** DNS A/AAAA, source IP/interface, route, VPN, NAT, LB/proxy và TCP flow upstream. Không dùng test từ laptop quản trị để thay cho workload của pod.

**Bước 3 — Chia giai đoạn.** DNS, connect, TLS, TTFB, body transfer, app decode/commit. Xác định giai đoạn chậm trước khi nhìn các counters.

**Bước 4 — Đo đồng thời.** NIC delta, RTT/retransmissions/cwnd/rwnd, CPU từng core/cgroup, disk read/write latency/queue và app queue/producer/consumer.

**Bước 5 — Kiểm tra loại bỏ giả thuyết.** CPU host thấp không loại hot thread; disk `%util` thấp không loại IOPS/latency; iperf nhanh không loại policy của TCP/443; ping RTT thấp không loại p99 queue.

**Bước 6 — Đối chứng đúng một biến.** Một/nhiều flow, upload/download, network-only/app, cache/disk, discard/save hoặc nén trong lab. Đừng chạy hàng loạt benchmark production.

**Bước 7 — Ghi mức độ chắc chắn.** Tách observed/hypothesis/not proven, timestamp/clock offset, điều kiện khác nhau và cấu hình có thể ảnh hưởng. Nếu thiếu capture/log, nói chưa biết.

**Bước 8 — Thay đổi hẹp có owner.** Lưu baseline, rollback, phép test đúng nguồn và ngưỡng đánh giá thành công. Sau thay đổi kiểm tra cả throughput, tail latency, error rate, CPU, disk và tác động users khác.

## 25. Mẫu biên bản sự cố hiệu năng

Mẫu YAML chỉ dùng **dữ liệu minh họa**, không phải log/số đo thật:

~~~yaml
incident_id: NET-PERF-20261208-007
topic: "Phân biệt network với CPU, disk, sender/receiver"
status: "investigating"
window:
  start: "2026-12-08T10:20:00+07:00"
  end: "2026-12-08T10:22:00+07:00"
  clock_offset: "chưa đo giữa client, proxy và backend"
user_symptom:
  operation: "GET file HTTPS (read-only)"
  useful_bytes: "chưa đo từ log thực"
  elapsed_seconds: "chưa đo chính xác"
  observed_goodput_MBps: 40
  observed_goodput_Mbitps: 320
  expected_goodput_MBps: 90
flow:
  client_ip: "10.20.8.17"
  server_fqdn: "api.example.test"
  server_ip: "203.0.113.20"
  destination_port: 443
  protocol: "TCP/IPv4, TLS"
  stream_count: 1
  proxy_and_backend: "chưa xác minh mapping"
network:
  local_link_Mbitps: 1000
  link_observed_Mbitps: "cần tính delta"
  rtt_ms: "chưa đo đúng TCP stream"
  retransmissions: "chưa đối chiếu PCAP"
  cwnd_rwnd: "chưa đo"
  qos_drops: "chưa xác minh"
sender:
  cpu_hot_core: "chưa xác minh"
  cgroup_cpu_throttle: "chưa xác minh"
  disk_read_MBps: "ước tính 40; cần lấy từ đúng volume"
  disk_await_ms: "chưa xác minh"
  app_bytes_produced: "chưa đo"
receiver:
  cpu_hot_core: "chưa xác minh"
  disk_write_MBps: "chưa đo"
  tcp_zero_window: "chưa xác minh"
  app_bytes_consumed: "chưa đo"
tests:
  - "Đo CPU/disk/NIC/TCP socket trong cùng time window"
  - "Network-only test trên endpoint được cấp phép"
  - "So discard/save hoặc cached/disk khi có phép thử phù hợp"
observed:
  - "App goodput minh họa 40 MB/s, tương đương 320 Mbit/s"
hypotheses:
  - "Source storage có thể không cấp đủ data"
  - "Cần loại trừ giới hạn CPU/receiver window và network policy"
not_proven:
  - "Chưa chứng minh source disk là bottleneck"
  - "Chưa chứng minh network path TCP/443 không congestion"
  - "Chưa so hai chiều và một/vài TCP streams"
next_actions:
  - "Lấy đồng thời interface deltas, TCP info, per-core CPU, disk I/O"
  - "Đối chiếu request log, proxy upstream timings và backend mapping"
  - "Thử một đối chứng ít tác động với approval"
changes_made: "Không sửa MTU, TCP buffers, disk hoặc CPU quota"
owner: "network/SRE phối hợp compute, storage và backend"
~~~

Biên bản thực cần có tool/version, timestamp ISO 8601 có offset, IP nguồn/đích thực, test parameters, đơn vị, kết quả/điều kiện baseline và người phê duyệt. Không đưa token, cookie, credentials, file dữ liệu người dùng hoặc raw PCAP nhạy cảm vào ticket không phân quyền.

## 26. Bài tập và đáp án định hướng

### Bài A — Đổi MB/s sang Mbit/s

**Đề:** Tải file 40 MB/s trên NIC link rate 1 Gbit/s; dashboard ghi 320 Mbit/s. Có mâu thuẫn không?

**Đáp án:** Không. `40 × 8 = 320 Mbit/s`. Đó là hai đơn vị khác nhau. Tốc độ thực có thể bị giới hạn bởi network, disk, CPU hoặc app; đơn vị không giải thích nguyên nhân.

### Bài B — CPU một core

**Đề:** VM 32 logical CPUs có CPU tổng 3% nhưng một worker TLS dùng gần hết một core. CPU có thể là nút thắt không?

**Đáp án:** Có. Một thread tuần tự có thể giới hạn throughput của một flow dù các cores khác rảnh. Đo per-thread CPU và app bytes produced theo thời gian.

### Bài C — Bandwidth-delay product

**Đề:** Đường 1 Gbit/s, RTT 40 ms. BDP xấp xỉ bao nhiêu?

**Đáp án:** `1.000.000.000 × 0,040 / 8 = 5.000.000 byte ≈ 5 MB`. Cwnd/rwnd/sender buffers phải đủ cho flight size tương ứng trong điều kiện lý tưởng; đây không phải công thức bảo đảm TCP sẽ đạt 1 Gbit/s.

### Bài D — Receive Window Zero

**Đề:** Receiver quảng bá TCP window=0, sender ngừng bulk data. Có thể kết luận router đang congestion không?

**Đáp án:** Không. Window zero là flow control. Xem receiver app đọc socket, disk write latency, GC/CPU/queue và window updates; congestion router là giả thuyết khác.

### Bài E — Source disk chậm

**Đề:** HTTPS goodput 38 MB/s, disk nguồn đọc ~40 MB/s với await tăng, link 1 Gbit/s còn dư. Kiểm tra gì trước?

**Đáp án:** Nghi source read I/O/storage, kiểm tra đúng volume, cache state, app producer rate, đối chứng network-only; chưa kết luận network “100% khỏe”.

### Bài F — Iperf3 nhanh, HTTP chậm

**Đề:** Iperf3 test port 5201 đạt 850 Mbit/s, app HTTPS/443 chỉ 280 Mbit/s. Có đủ nói lỗi ở app?

**Đáp án:** Chưa. Port/route/QoS/proxy/code path khác; iperf thường không dùng disk/TLS/app workload. Cần xác minh hai test đi đường tương đồng và đo CPU/disk/app.

### Bài G — P1 vs P4

**Đề:** Một stream đạt 180 Mbit/s, bốn streams tổng 760 Mbit/s. Có nên tăng mọi request lên bốn connections?

**Đáp án:** Không tự động. Kiểm tra cwnd/rwnd/RTT/BDP, CPU per-core, per-flow QoS, ECMP và fairness. Multi-stream có thể ảnh hưởng người dùng khác.

### Bài H — Upload khác download

**Đề:** Download 800 Mbit/s, upload 100 Mbit/s. Có thể quy ngay cho ISP uplink?

**Đáp án:** Chưa. Source CPU/read, receiver sink/write, path/policer/return route, IP family và server behavior có thể khác. Đo đảo chiều, CPU/disk cả hai đầu và flow thực.

### Bài I — Client ghi file chậm

**Đề:** Download vào discard stream nhanh, lưu xuống disk chậm; Wireshark có zero-window. Kết luận gì mạnh hơn?

**Đáp án:** Nghi receiver disk/app read backpressure, kiểm tra disk latency/queue và TCP window timeline. Một đối chứng khác client tool có thể có khác biệt, cần ghi hạn chế.

### Bài J — TTFB chậm

**Đề:** TCP/TLS xong sau 50 ms, TTFB 7 s, khi có body thì tốc độ 95 MB/s. Nên ưu tiên đo gì?

**Đáp án:** Worker queue, DB/storage query, upstream service và proxy/app processing time; TTFB cao không tự chứng minh link bandwidth thấp.

### Bài K — Cgroup throttle

**Đề:** Host CPU thấp, nhưng pod `nr_throttled` tăng và throughput giảm. Có nghĩa host network thiếu bandwidth?

**Đáp án:** Không. Pod có thể bị CPU quota trong khi host còn CPU. Đo CPU/stat của đúng cgroup, hot threads và application throughput trước khi đổi cấu hình.

### Bài L — Retransmissions

**Đề:** Wireshark gắn 50 retransmission flags trong một phút. Có thể nói firewall làm mất đúng 50 packets không?

**Đáp án:** Không. Đây là heuristic, có thể thiếu packet trong capture, ACK delay, reordering hoặc loss. Cần SEQ/ACK/SACK, stats capture drop, router counters và PCAP đa điểm.

### Bài M — CPU đo sau lỗi

**Đề:** Lỗi xảy ra 10:20–10:21, CPU/disk đo lúc 10:30 đều thấp. Có loại trừ compute/storage bottleneck lúc 10:20 không?

**Đáp án:** Không. Tài nguyên có thể bão hòa thoáng qua. Cần metric lịch sử đúng timestamp hoặc thử có giới hạn để tái hiện, không lấy snapshot muộn làm bằng chứng.

### Bài N — Nhiều nút thắt theo giai đoạn

**Đề:** 10 giây đầu CPU encode bão hòa, 10 giây sau disk write await tăng, cuối transfer có RTT/loss spike. Nên gọi toàn bộ là “mạng chậm”?

**Đáp án:** Không. Phân tách các giai đoạn; có thể có nhiều bottleneck. Phải đo/tối ưu từng đoạn và đánh giá tổng completion time; thay một cấu hình chưa chắc sửa toàn bộ SLA.

## Checklist điều tra hiệu năng

1. Có **định lượng bytes, thời gian, goodput, throughput và đơn vị MB/s hoặc Mbit/s** chưa?
2. Có ghi **flow thật, IP family, source/destination/port, route/VPN/proxy/LB và chiều gửi/nhận** không?
3. Có tách **DNS, connect, TLS, TTFB, body transfer và processing/commit** chưa?
4. Mọi số liệu CPU/disk/NIC/TCP có **cùng cửa sổ lỗi** và timestamps/offset không?
5. Đã kiểm tra link speed/duplex, NIC throughput delta, errors/drops, router QoS/policer chưa?
6. Có đọc TCP **RTT, retransmission, cwnd/rwnd, window scaling, zero-window, BDP và PMTU** khi phù hợp không?
7. Đã nhìn **CPU từng core/thread, softirq, steal, cgroup throttle** thay vì chỉ CPU tổng chưa?
8. Có đo disk **read/write MB/s, IOPS, latency, queue, cache** ở cả sender lẫn receiver không?
9. Có xem **app producer/consumer rate, socket buffers, worker pool, DB/queue, TLS/nén, HTTP2/gRPC flow control** chưa?
10. Nếu dùng iperf3, có **đúng endpoint, route, port, quota, P1/P4, chiều -R và CPU hai đầu** được cấp phép chưa?
11. Có dùng curl/logs để phân biệt **TTFB với tốc độ tải body** và không coi `http=000` là HTTP status chưa?
12. Có biết **PCAP retransmission/zero-window là dấu hiệu transport, không tự xác định root cause** không?
13. Khi làm đối chứng, có **thay đúng một biến**, bảo vệ dữ liệu và không tạo tải quá mức không?
14. Kết luận có phân biệt **observed/hypothesis/not proven** và nêu giới hạn sample/capture không?
15. Trước thay config, đã có **owner, approval, baseline, rollback và phép đo lại từ đúng nguồn bị lỗi** chưa?

## Ghi nhớ

**Tốc độ truyền thấp là kết quả của toàn bộ pipeline, không tự chứng minh đường mạng thiếu băng thông.** Nút thắt có thể ở link/policer/RTT/loss, nhưng cũng có thể là **CPU một core, TLS/nén, cgroup throttling, đĩa nguồn, đĩa đích, TCP receiver window, worker queue hoặc ứng dụng không cấp đủ bytes**. Hãy đo đồng thời goodput, TCP RTT/cwnd/rwnd/retransmissions, link counters, CPU theo core/process, disk I/O và logs của sender/receiver trên **đúng flow, đúng chiều và đúng thời điểm**. Dùng iperf3/curl như đối chứng có giới hạn, ghi rõ bất định và chỉ thay cấu hình khi bằng chứng chỉ ra điểm nghẽn cùng phương án kiểm chứng/rollback.
