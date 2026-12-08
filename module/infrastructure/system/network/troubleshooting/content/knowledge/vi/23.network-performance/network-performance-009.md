# Đánh giá TCP window, congestion control và dấu hiệu nghẽn

## Mục tiêu bài học

Trong chương **Hiệu năng mạng** của mô-đun **NETWORK_TROUBLESHOOTING**, bài học này hướng dẫn đọc đúng các tín hiệu hiệu năng TCP để phân biệt **giới hạn cửa sổ nhận (receive window), điều khiển tắc nghẽn (congestion control), ứng dụng không đủ nhanh, độ trễ đường truyền, mất gói và nghẽn hàng đợi**. Mục tiêu không phải chỉ tìm số retransmission rồi kết luận “mạng nghẽn”, mà xây dựng bằng chứng từ thời điểm gửi/nhận packet, ACK/SACK, cửa sổ, RTT, socket state, giới hạn băng thông và log ứng dụng.

Một connection TCP có thể truyền chậm dù không mất packet, ví dụ receiver quảng bá cửa sổ rất nhỏ hoặc ứng dụng ghi dữ liệu thưa thớt. Ngược lại TCP có thể retransmit khi mạng không nghẽn vì lỗi liên kết vô tuyến, reordering, ACK loss hoặc stateful middlebox. Tín hiệu **RTT cao** cũng có thể do đường đi dài hoặc tăng queueing; cần phân biệt baseline latency với latency tăng trong lúc tải.

Kết thúc bài, người học có thể:

- Phân biệt **rwnd** (receive window), **cwnd** (congestion window), **flight size**, **socket buffers**, **sender pacing** và application-limited traffic.
- Đọc TCP advertised window, **window scaling**, SYN options, zero-window, window update và window probe; xác định đầu nào đang không đọc dữ liệu kịp.
- Hiểu nguyên tắc của **slow start, congestion avoidance, recovery**, `ssthresh` và một số họ thuật toán như Reno, CUBIC, BBR mà không áp công thức một thuật toán lên mọi TCP stack.
- Tính **bandwidth–delay product (BDP)**, ước lượng throughput bị giới hạn bởi window/RTT và phát hiện phép đo đơn vị sai.
- Đối chiếu RTT/min RTT, ACK/SACK, retransmission, RTO, ECN, queue length/drop, throughput và CPU với triệu chứng thực.
- Sử dụng `ss -ti`, `nstat`, `ip -s link`, `tc -s qdisc`, `ethtool -S`, `tcpdump`, Wireshark/`tshark` và `iperf3` **trong phạm vi được phép**.
- Thiết kế phép thử đối chứng một TCP flow, hai chiều, nhiều khoảng tải và nhiều điểm quan sát, không gây stress sản xuất hoặc thay TCP sysctl theo phỏng đoán.
- Viết báo cáo phân biệt **Observed / Inferred / Unknown** và đề xuất cách kiểm chứng nguyên nhân trước khi tối ưu.

> **Nguyên tắc:** TCP throughput thấp không đồng nghĩa “băng thông Internet thấp”. Trước khi thay buffer, congestion algorithm hoặc QoS, hãy xác định **bên nào bị giới hạn bởi điều gì, ở giai đoạn nào của flow và dựa vào bằng chứng nào**.

## 1. Tình huống khởi đầu: đường 1 Gbit/s nhưng một TCP flow chỉ đạt 11 Mbit/s

Một nhóm vận hành thấy liên kết được quảng cáo **1 Gbit/s** giữa hai site, nhưng một kết nối truyền file qua VPN chỉ đạt khoảng **11 Mbit/s**. Ping RTT khoảng **100 ms**, không thấy loss rõ. Họ đề xuất tăng bandwidth thuê bao hoặc đổi congestion control từ CUBIC sang BBR.

Giả sử receiver thực sự chỉ cho phép khoảng **128 KiB** dữ liệu chưa ACK trên một TCP connection tại thời điểm đo. Giới hạn gần đúng theo receive window trong tình huống sender luôn có dữ liệu:

```text
rwnd      = 128 KiB = 131,072 bytes
RTT       = 0.100 s
rwnd/RTT  = 1,310,720 bytes/s
          ≈ 10.49 Mbit/s
```

Con số này rất gần kết quả đo ~11 Mbit/s; đó là **giả thuyết receive-window limit cần kiểm tra**. Tuy nhiên, cùng kết quả cũng có thể do `cwnd` nhỏ, rate shaping 10 Mbit/s, sender application không ghi đủ nhanh, CPU VPN quá tải hoặc receiver window giảm theo tải.

**Không sửa gì từ phép tính một mình.** Cần xem advertised window thực sau scaling, `ss -ti` tại sender/receiver, bytes in flight, application throughput, RTT dưới tải, counters drop/queue và phép thử cùng tuyến với window/flow khác.

### 1.1. Ba câu hỏi tách nguyên nhân

1. **Sender muốn gửi liên tục không?** Ứng dụng có đủ dữ liệu, socket send queue và pipeline không?
2. **Sender được phép giữ bao nhiêu bytes in flight?** Bị giới hạn bởi `rwnd`, `cwnd`, pacing hay một thành phần khác?
3. **Path có đủ khả năng chuyển lưu lượng không?** Link capacity, queueing, packet drops, ECN marks, MTU và device CPU có bằng chứng gì?

Một con số “speedtest nhanh” không trả lời cả ba câu hỏi trên, vì speedtest thường dùng nhiều flows, nhiều servers hoặc thuật toán khác.

## 2. Khung đọc hiệu năng: sáu giới hạn không được nhập làm một

### 2.1. Tốc độ dữ liệu TCP là kết quả của nhiều tầng

```text
Application có dữ liệu để gửi?
          |
          v
Socket send buffer / pacing
          |
          v
TCP sender: cwnd và loss/ECN feedback
          |
          v
TCP receiver: advertised rwnd
          |
          v
Route / NIC / firewall / VPN / qdisc / link capacity
          |
          v
Receiver socket buffer + application read()
```

Đường truyền có thể chậm ở **một hoặc nhiều điểm**:

| Nhóm giới hạn | Biểu hiện điển hình | Bằng chứng cần tìm |
|---|---|---|
| **Application-limited** | Sender ghi dữ liệu không liên tục; network idle | App timestamps, bytes sent, socket queues |
| **Receive-window limited** | Advertised window nhỏ/zero; sender dừng chờ window update | TCP window field + scale, `ss` receiver |
| **Congestion-window limited** | Bytes in flight gần `cwnd`, sender chờ ACK; có loss/ECN/RTT feedback | Sender `TCP_INFO`/`ss -ti`, ACK/SACK |
| **Pacing/shaping/policing limited** | Tốc độ bị chặn ở rate, queues/drop/mark ở qdisc/LB | `tc -s qdisc`, policer/LB metrics |
| **Physical/virtual capacity limited** | Link/NIC/tunnel/CPU saturation; queue lớn | Interface counters, VPN CPU, NIC throughput |
| **Protocol/application-level limited** | HTTP/2 stream flow control, backend chậm, TLS/serialization | Stream-level windows, proxy/app logs |

**Không có một chỉ số đơn lẻ phân biệt đủ các nhóm.** Một flow có thể vừa bị `cwnd` hạn chế do loss, vừa bị proxy rate limit hoặc application-limited giữa các chunks.

### 2.2. Ước lượng throughput trong mô hình lý tưởng

Với một sender luôn có dữ liệu, một đường ổn định và một flow TCP bình thường, trần đơn giản liên quan tới window:

```text
Throughput gần đúng ≤ min(cwnd_bytes, rwnd_bytes) / RTT_seconds

Throughput thực còn bị giới hạn bởi:
  available path capacity,
  sender pacing / qdisc / policing,
  ứng dụng / CPU / memory / disk,
  packet loss / recovery và protocol overhead.
```

Đây là **mô hình để đặt giả thuyết**, không phải phương trình dự đoán tuyệt đối mọi thuật toán, pacing mode hay giai đoạn tăng tốc. `cwnd` và `rwnd` thay đổi theo thời gian; RTT cũng không cố định. Không so một giá trị snapshot với trung bình throughput mười phút rồi kết luận ngay.

## 3. TCP receive window: luồng dữ liệu được phép đến receiver bao nhiêu?

### 3.1. Flow control bảo vệ bên nhận

Trong TCP, receiver quảng bá **receive window** để bên gửi biết có thể gửi bao nhiêu dữ liệu mới mà không tràn bộ đệm nhận. Dữ liệu nhận nhưng ứng dụng chưa đọc sẽ chiếm chỗ trong buffer; cửa sổ có thể thu hẹp khi receiver đọc chậm.

```text
Sender A                             Receiver B
   |-- data 1 ----------------------->| app B đọc nhanh
   |<------------ ACK, window=65535 --|
   |-- data 2 ----------------------->| app B đọc chậm
   |<------------ ACK, window=8192 ---|
   |-- data 3 ----------------------->| app B chưa đọc
   |<------------ ACK, window=0 ------|
   |     sender chờ window update      |
```

Nếu packet **B → A** có advertised window bằng 0, nghĩa **B thông báo cửa sổ nhận của B bằng 0**. Không gọi đó là “bên A không đủ băng thông nhận”. Cần xem B có đọc socket kịp không, receiver buffer ra sao và khi nào có window update.

### 3.2. Advertised window không phải “tổng RAM còn trống”

TCP receive window là **giá trị flow control per connection** do TCP stack quản lý, không phải tổng dung lượng RAM còn trống của host. Nó chịu ảnh hưởng của socket receive buffer, autotuning, dữ liệu chưa được application tiêu thụ, memory pressure và chính sách TCP implementation.

Một host có 32 GiB RAM vẫn có thể quảng bá window nhỏ cho một socket. Ngược lại, cấu hình tối đa socket buffer lớn không bảo đảm receiver sẽ luôn quảng bá window lớn.

### 3.3. Window size trên wire là trường 16 bit

TCP header có một trường **Window Size 16-bit**. Không dùng nguyên giá trị tối đa 65,535 bytes để kết luận “TCP không dùng được đường nhiều Gbit/s” khi có **Window Scaling option** đã thương lượng.

Việc quảng bá cửa sổ và window scaling là thuộc **TCP receive flow control**, **không mô tả `cwnd`**. `cwnd` là biến nội bộ của sender và không được truyền trong TCP header.

## 4. Window scaling: phải đọc SYN trước khi tính window thực

### 4.1. Tại sao cần TCP Window Scale?

Một TCP connection đi qua đường có RTT cao và bandwidth lớn có thể cần nhiều megabytes dữ liệu đang chờ ACK. Cửa sổ 16-bit gốc không đủ nếu không có scaling.

Window Scale option được trao đổi trong **SYN và SYN-ACK** theo cơ chế TCP extensions. Mỗi phía gửi shift count cho **những cửa sổ mà chính phía đó sẽ quảng bá** sau khi thương lượng.

Ví dụ:

```text
Client SYN:
  Window Size Value = 64240
  Window Scale      = 7

Server SYN,ACK:
  Window Size Value = 65535
  Window Scale      = 8

Sau handshake, trong packet server -> client:
  TCP Window Size Value = 1024
  Server's scale factor = 8
  Calculated receive window ≈ 1024 × 2^8 = 262144 bytes
```

Vì bên **server** quảng bá window trong packet server→client, dùng **scale factor do server công bố trong SYN-ACK**, không dùng scale của client. **Giá trị Window trong chính các SYN/SYN-ACK không được áp scaling như những packet sau**.

### 4.2. Một phép tính khác

```text
TCP header raw window = 4096
Negotiated window scale = 7
Effective advertised window = 4096 × 128
                            = 524,288 bytes = 512 KiB
```

Với RTT 80 ms và sender luôn có data:

```text
Window-limited rate ≈ 524,288 / 0.080
                    = 6,553,600 bytes/s
                    ≈ 52.43 Mbit/s
```

**Không** khẳng định cả flow chỉ có thể đạt 52.43 Mbit/s nếu window luôn thay đổi, application không bão hòa hoặc phép đo không cùng thời gian. Đây là **ước lượng tại điều kiện quảng bá window đó**.

### 4.3. Cảnh báo Wireshark khi không thấy SYN

Nếu capture bắt giữa một TCP connection, Wireshark có thể không biết scale factor đã thương lượng. Các trường:

```text
tcp.window_size_value     # giá trị 16-bit trên wire
tcp.window_size_scalefactor
tcp.window_size           # calculated window (khi xác định được)
```

có khả năng hiển thị thiếu hoặc không được suy đúng theo ngữ cảnh. Không lấy “Window Size Value: 4096” trong PCAP bắt muộn để kết luận window thực 4 KiB nếu không biết scaling.

**Phép thử tốt:** bắt từ trước TCP SYN hoặc lấy socket metrics ở sender/receiver trong cùng giai đoạn, đối chiếu Wireshark với cấu hình hiệu lực.

### 4.4. Window update và zero-window probe

Khi receiver báo window 0, sender có thể dùng **persist/zero-window probes** để kiểm tra window đã mở lại chưa. Packet “TCP ZeroWindowProbe” trong Expert Information không nhất thiết là loss hay sự cố: cơ chế flow control có thể đang hoạt động đúng. Nếu zero window kéo dài và request vượt deadline, điều tra **receiver read path, memory pressure và backpressure** trước khi quy router.

## 5. Congestion window: sender tự hạn chế để tránh gây nghẽn

### 5.1. Congestion control khác flow control

**Flow control (`rwnd`):** receiver thông báo nó có thể nhận thêm bao nhiêu.

**Congestion control (`cwnd`):** sender quyết định có thể để bao nhiêu dữ liệu chưa ACK trong mạng theo thuật toán và phản hồi về tình trạng đường truyền.

```text
Sender A:
   Application data queued
           |
           v
   +------------------+
   | Flow control     |  rwnd: receiver quảng bá
   +------------------+
           |
           v
   +------------------+
   | Congestion       |  cwnd: sender tự duy trì
   | control          |
   +------------------+
           |
           v
   Pacing / actual NIC queue --> Network --> Receiver B
```

Trong mô hình đơn giản, sender không được để **bytes in flight** vượt giới hạn nhỏ hơn của `cwnd` và `rwnd` (cùng các điều kiện TCP khác). **Bytes in flight** là lượng dữ liệu đã gửi nhưng chưa được ACK theo cách đo cụ thể, không phải giá trị cwnd; không phải packet nào trong capture cũng đồng nghĩa application đang bão hòa.

### 5.2. Không có “cwnd” trực tiếp trong packet TCP

Một packet chứa advertised window do **bên gửi packet đó** công bố cho **chiều nhận của nó**. Nó **không chứa congestion window** của bên sender. Wireshark có thể **ước lượng bytes in flight** và một số chỉ báo hiệu năng, nhưng không đọc được giá trị cwnd chính xác chỉ bằng trường TCP header.

Để xem cwnd của Linux TCP sender, ưu tiên `ss -ti` hoặc API kernel `TCP_INFO` khi có quyền. Các công cụ/OS khác có cơ chế tương ứng; không dùng một field Wireshark đoán làm giá trị cwnd được xác nhận.

### 5.3. cwnd thường được biểu diễn theo đơn vị MSS

Trên Linux, `ss -ti` có thể in:

```text
cubic ... rtt:80.0/12.0 ... mss:1448 ... cwnd:40 ... ssthresh:22
```

Đây là ví dụ mô phỏng. `cwnd:40` thường có nghĩa **khoảng 40 đơn vị segment/MSS** theo cách kernel báo, không mặc định 40 bytes. Với MSS 1,448 bytes:

```text
cwnd_capacity ≈ 40 × 1448 = 57,920 bytes
```

Cần phân biệt **congestion window capacity** với actual `bytes_in_flight` tại thời điểm đọc. Nếu application đang nhàn rỗi, cwnd có thể lớn nhưng throughput gần 0.

## 6. Slow start, ssthresh, congestion avoidance và recovery

### 6.1. Slow start là giai đoạn tăng tốc, không phải “mạng đang chậm”

TCP thường khởi đầu với **initial congestion window** theo triển khai/cấu hình, rồi tăng lượng dữ liệu in flight khi ACK thành công. Trong **slow start**, cwnd tăng tương đối nhanh trong điều kiện sender đủ dữ liệu, cho đến khi đạt ngưỡng hoặc gặp tín hiệu phải chuyển trạng thái.

```text
Ví dụ trừu tượng (không phải default của một kernel):
  RTT 1: cwnd 10 MSS
  RTT 2: cwnd 20 MSS
  RTT 3: cwnd 40 MSS
  RTT 4: gặp tín hiệu loss / chuyển state
```

Không gán **initial cwnd luôn bằng 10 MSS** trên mọi stack, version hay connection. Phép mô tả tăng gần gấp đôi/RTT là trực giác lý tưởng của slow start, không phải lịch chính xác khi ACK aggregation, pacing, delayed ACK, Limited Slow Start hoặc thuật toán khác hoạt động.

### 6.2. ssthresh và congestion avoidance

`ssthresh` (slow-start threshold) là biến nội bộ TCP, được nhiều thuật toán dùng để phân biệt slow start với chế độ tăng trưởng khác sau loss/recovery. **Không phải thiết bị mạng áp một ngưỡng băng thông toàn cục**, và không phải thuật toán nào cũng vận hành ssthresh giống nhau.

Trong congestion avoidance:

- **Reno** có quy tắc AIMD mang tính kinh điển: tăng cwnd có kiểm soát khi ACK tốt và giảm khi có tín hiệu congestion.
- **CUBIC** dùng hàm tăng trưởng cửa sổ theo thời gian, được thiết kế hoạt động hiệu quả hơn trên đường bandwidth-delay lớn.
- **BBR** tìm cách mô hình hóa delivery rate và round-trip propagation time để chọn pacing/inflight, không giống hoàn toàn cơ chế loss-based Reno/CUBIC.

Không áp “mất một packet thì cwnd chắc giảm đúng 50%” cho mọi Linux kernel/congestion algorithm. Còn có RACK/TLP, PRR, ECN feedback, pacing và recovery policy theo phiên bản.

### 6.3. Fast recovery so với retransmission timeout (RTO)

Khi sender nhận đủ tín hiệu về missing data (ví dụ duplicate ACK/SACK), một số TCP stacks có thể retransmit và phục hồi **không chờ RTO**. Nếu không có feedback phù hợp, sender có thể đến **retransmission timeout**.

RTO thường gây khoảng dừng đáng kể hơn, có backoff theo thuật toán khi timeout liên tiếp. Nhưng một packet được Wireshark gắn “TCP Retransmission” **không tự nói chắc đó là RTO** hay fast retransmit; cần timestamp, ACK/SACK và telemetry sender. Các thuật toán mới có thể dùng probe trước RTO.

## 7. BDP: liên hệ giữa băng thông, RTT và window

### 7.1. Công thức và đơn vị

**Bandwidth–delay product** cho biết xấp xỉ lượng dữ liệu cần ở “trong đường ống” để sử dụng hết một capacity tại RTT tương ứng trong mô hình lý tưởng.

```text
BDP_bytes = bandwidth_bits_per_second × RTT_seconds / 8

BDP_segments ≈ BDP_bytes / MSS_bytes
```

Sử dụng **bits/s** nhân với **seconds** rồi chia 8 để ra **bytes**. Lưu ý MB thập phân và MiB nhị phân không bằng nhau. RTT là **round-trip time**, không thay bằng one-way delay nếu công thức sử dụng RTT.

### 7.2. Ví dụ A: 100 Mbit/s, RTT 80 ms

```text
Capacity = 100,000,000 bit/s
RTT      = 0.080 s

BDP      = 100,000,000 × 0.080 / 8
         = 1,000,000 bytes
         ≈ 0.954 MiB

Nếu MSS ≈ 1460 bytes:
BDP      ≈ 1,000,000 / 1460 ≈ 685 MSS
```

Nếu effective window thường chỉ khoảng 64 KiB, bound lý tưởng:

```text
65,536 bytes / 0.080 s = 819,200 bytes/s
                         ≈ 6.55 Mbit/s
```

Cửa sổ 64 KiB không đủ để duy trì một single flow ở 100 Mbit/s qua RTT 80 ms, nếu không có thay đổi cửa sổ hoặc các cơ chế khác.

### 7.3. Ví dụ B: 1 Gbit/s, RTT 100 ms

```text
Capacity = 1,000,000,000 bit/s
RTT      = 0.100 s

BDP      = 12,500,000 bytes
         ≈ 11.92 MiB

Với MSS ≈ 1460 bytes:
BDP      ≈ 8,562 MSS
```

Một connection có cwnd 50 MSS hoặc rwnd 256 KiB ở thời điểm steady state có thể không tận dụng được capacity 1 Gbit/s của một đường RTT 100 ms. Nhưng điều này **không có nghĩa** cứ tăng socket buffers bằng BDP là ứng dụng sẽ đạt 1 Gbit/s: CPU, path shaping, loss, pacing, storage và receiver load đều có thể chi phối.

### 7.4. BDP là công cụ chẩn đoán, không phải cấu hình áp đặt

- **Capacity là gì?** Link speed không nhất thiết bằng available bandwidth cho flow dưới tải khác.
- **RTT nào?** Min RTT có thể gần propagation, RTT dưới tải đã gồm queueing.
- **MSS nào?** IPv4/IPv6/TCP options/tunnel/PMTU làm thay đổi payload-per-segment.
- **Window nào?** cwnd/rwnd thực biến động, không lấy tổng memory socket.
- **Một flow hay nhiều flows?** Nhiều flows có thể tăng aggregate throughput nhưng không sửa giới hạn của từng flow.

Muốn dùng BDP để giải thích tốc độ, phải có **số đo cùng thời điểm và cùng path**, không chỉ thông số hợp đồng của link.

## 8. RTT và hàng đợi: phân biệt đường dài với nghẽn

### 8.1. RTT không chỉ gồm propagation

RTT quan sát từ TCP có thể gồm:

- Propagation delay của đường vật lý.
- Transmission/serialization delay trên các link.
- Processing delay và scheduling tại endpoints/middleboxes.
- Queueing delay khi routers/NIC/vSwitch/tunnel có packet chờ.
- ACK behavior (delayed ACK), pacing hoặc đo timestamp theo phương pháp cụ thể.

Không lấy `ping` RTT như giá trị chắc chắn của TCP RTT cho mọi connection: ICMP có thể đi route/QoS class khác hoặc bị rate-limit, còn TCP có source/dest port, ECMP và queue khác.

### 8.2. Min RTT, smoothed RTT và RTT dưới tải

| Giá trị | Ý nghĩa | Điểm lưu ý |
|---|---|---|
| **Min RTT** trong khoảng đo | Một ước lượng gần baseline không bị xếp hàng nhiều | Route có thể thay đổi; không bảo đảm bằng propagation thuần |
| **SRTT/smoothed RTT** | Giá trị sender dùng để điều khiển thời gian/thích ứng | Phụ thuộc sample/timing, không phải RTT mọi packet |
| **RTT variation** | Dao động sample theo phương pháp đo | Có thể do queue, ACK scheduling, jitter hoặc path |
| **RTT dưới tải** | Độ trễ khi link/queue đang bận | Tăng kéo dài có thể là queueing/bufferbloat |
| **RTO** | Timeout retransmission dựa trên ước lượng TCP và luật bảo vệ | Không tương đương RTT hoặc ping time |

Ví dụ: min RTT 20 ms, RTT dưới upload tăng lên 180 ms, trong khi throughput gần 90 Mbit/s. Tăng thêm khoảng **160 ms** có thể do queueing, nhưng cần đối chứng cùng route, traffic class, endpoint CPU và qdisc/counters trước khi gọi là bufferbloat.

### 8.3. Queueing delay và bufferbloat

**Bufferbloat** mô tả tình trạng hàng đợi lớn khiến packet chờ lâu khi có tải, gây latency cao dù throughput vẫn tốt. Biểu hiện:

- Khi không tải: RTT thấp.
- Khi upload/download bão hòa: RTT tăng rõ rệt và kéo dài.
- Interactive RPC/SSH/VoIP trễ, dù transfer lớn vẫn nhanh.
- Queue backlog/drop hoặc ECN marks phù hợp nếu có telemetry.

**Không phải mọi RTT cao đều là bufferbloat.** Một link xuyên lục địa luôn RTT cao theo propagation; đường đổi route làm baseline khác; VPN CPU bận gây delay trước/ sau network. Cần **so RTT không tải và có tải trên cùng flow/path**, và đo queue/backpressure tại bottleneck thực.

## 9. Packet loss, retransmission, SACK và RTO: dấu hiệu nào thật sự cho thấy nghẽn?

### 9.1. “Retransmission” không định vị nguyên nhân

Một sender gửi lại sequence range khi chưa nhận phản hồi như kỳ vọng. Gói gốc có thể:

1. Mất ở đường đi do queue overflow/policing.
2. Mất do wireless errors.
3. Đến receiver, nhưng ACK mất ở đường về.
4. Đến chậm hoặc reorder, sender nhầm là mất.
5. Đã được ACK nhưng capture thiếu ACK/history.
6. Được quan sát hai lần vì capture trên nhiều interfaces.

Không kết luận “mạng tắc nghẽn” chỉ bằng số lượng `tcp.analysis.retransmission`. Phải xem **affected stream, ACK/SACK, recovery timing và independent counters**.

### 9.2. Ví dụ phân biệt data loss với ACK loss

```text
Tình huống 1 — data packet đầu mất:
A --> seq=2000 len=1000 -------X----> B
A --> seq=2000 len=1000 ------------> B
A <-- ACK=3000 ---------------------- B

Tình huống 2 — data tới, ACK mất:
A --> seq=2000 len=1000 ------------> B
A <-- ACK=3000 --------------X------- B
A --> seq=2000 len=1000 ------------> B
A <-- ACK=3000 ---------------------- B
```

Ở A sender capture, cả hai trường hợp đều có retransmission. **Chỉ capture phía nhận/đường reply mới giúp phân biệt**.

### 9.3. Duplicate ACK và SACK

Receiver có thể gửi các ACK lặp cùng cumulative ACK number khi nhận segments sau lỗ hổng sequence. Nếu SACK được thương lượng, SACK blocks cho biết ranges receiver đã giữ dù cumulative ACK chưa tiến.

```text
A gửi seq=1000 len=1000; B ACK=2000
A gửi seq=2000 len=1000; đoạn này mất
A gửi seq=3000 len=1000; B nhận
B gửi ACK=2000 + SACK 3000..4000
A gửi seq=4000 len=1000; B nhận
B gửi ACK=2000 + SACK 3000..5000
```

Đây là **đầu mối missing data chiều A→B**, không phải bằng chứng “ACK direction của B→A bị mất”. Cần xem original segment, SACK ranges và thời gian before fast recovery.

### 9.4. Vì sao packet loss không đồng nghĩa congestion?

- Lỗi vô tuyến có thể gây loss dù queue chưa đầy.
- Policer có thể drop ở rate threshold; nguồn có thể trải nghiệm congestion feedback mà link vật lý không bão hòa.
- MTU/PMTUD black hole có thể khiến packet lớn biến mất.
- Firewall state timeout có thể drop một connection cũ sau idle.
- ECMP asymmetry khiến return traffic mất ở firewall không có state.
- CPU/NIC ring overflow có thể drop ở endpoint.

Cần ghép packet evidence với **queue/drop counters đúng thiết bị, timing, error conditions và test ở cùng path**.

### 9.5. RTO và fast recovery có ảnh hưởng khác nhau

Nếu sender không nhận đủ ACK/feedback, RTO có thể kéo dài thời gian chờ, đặc biệt khi backoff. Tình trạng này có thể gây tail latency rất lớn với ứng dụng RPC. Nhưng không tự kết luận “RTO do congestion”; xem data/ACK path, timeout/failover và receiver state.

## 10. ECN, AQM và queue management

### 10.1. Explicit Congestion Notification (ECN)

**ECN** cho phép một số network devices **đánh dấu tín hiệu congestion** thay vì chỉ drop packet, khi endpoints/path sử dụng ECN phù hợp. Trong cơ chế TCP ECN cổ điển, có:

- ECN-capable transport codepoints trong trường ECN của IP.
- **CE (Congestion Experienced)** do network node đánh dấu trên packet đủ điều kiện.
- TCP feedback như **ECE/CWR** trong thiết kế classic ECN và các cơ chế khác theo phiên bản giao thức.

Không phải mọi đường mạng hay phiên TCP đều bật ECN; NAT, tunnels, QoS hoặc thiết bị cũ có thể ảnh hưởng signaling. Ngoài TCP classic ECN còn có các biến thể/triển khai mới, không được đọc mỗi flag như mô tả đầy đủ mọi thuật toán.

### 10.2. Phân biệt ECN marking với drop

| Quan sát | Điều có thể suy ra | Điều cần kiểm chứng |
|---|---|---|
| IP packet được đánh dấu CE | Một node trên path có thể báo congestion đã trải nghiệm | Path có bật ECN, packet/point thực, queue telemetry |
| TCP sender nhận ECN feedback | Sender có cơ sở phản ứng giảm rate/inflight tùy thuật toán | Endpoint algorithm và counters |
| Queue drop counter tăng | Queue/policer/QoS có drop packets | Cùng class/flow/time không? |
| Không có packet loss | Chưa thấy loss theo phép đo | Có thể vẫn có queueing delay hoặc ECN marks |
| RTT tăng khi có tải | Có queueing/scheduling/path variation khả dĩ | So min RTT, qdisc, endpoint CPU, routes |

ECN **không chứng minh** packet đã bị mất và cũng không thay thế đo latency hoặc throughput.

### 10.3. AQM và QoS cần số liệu đúng lớp

Các cơ chế như **CoDel, FQ-CoDel, RED, CAKE** hoặc các qdisc/queues khác có thể quản lý delay/drop/mark khác nhau. Không mặc định tất cả hệ thống Linux đều dùng cùng qdisc mặc định hoặc thuật toán queue management.

Đọc:

```bash
# Chỉ đọc hàng đợi ở interface có liên quan.
tc -s qdisc show dev eth0

# Đọc counters của interface.
ip -s link show dev eth0
```

Counters cần được ghi **trước và sau cửa sổ thử**. Một tổng drop tích lũy từ trước không chứng minh chính TCP flow đang điều tra bị drop; queue qdisc đang nhìn có thể không phải bottleneck thật (ví dụ queue ở ISP hoặc hypervisor).

## 11. Các thuật toán congestion control: Reno, CUBIC và BBR

### 11.1. Reno — nền tảng khái niệm của AIMD

Reno mô tả dạng **Additive Increase, Multiplicative Decrease**: khi có ACK tốt trong congestion avoidance, tăng cửa sổ có kiểm soát; gặp tín hiệu congestion, giảm đáng kể rồi phục hồi. Nó giúp hiểu mối quan hệ giữa mất gói, cwnd và throughput.

**Không** lấy tốc độ của Reno làm dự đoán mặc định cho CUBIC/BBR, hoặc dùng một công thức loss probability quá đơn giản cho connection có SACK, pacing và receiver limitations.

### 11.2. CUBIC — một lựa chọn loss-based phổ biến

CUBIC điều chỉnh tăng trưởng congestion window theo một hàm dựa trên thời gian, nhằm hoạt động tốt hơn trên các đường có BDP lớn. Khi có congestion event, sender thường thay đổi cwnd và đi vào recovery tùy implementation.

CUBIC có thể:

- Đạt throughput tốt khi path capacity cao và RTT lớn.
- Chịu ảnh hưởng từ loss/reordering/queueing và competing flows.
- Bị giới hạn bởi rwnd, application, NIC/VPN CPU hoặc policer dù cwnd phát triển tốt.

Linux thường có CUBIC trên nhiều hệ thống, **nhưng không mặc định mỗi host đều đang dùng CUBIC**. Hãy đo lựa chọn thực của kernel/socket.

### 11.3. BBR — mô hình delivery rate và min RTT

BBR hướng tới ước lượng **bottleneck bandwidth** và **round-trip propagation time** để điều khiển pacing/inflight, thay vì coi packet loss là tín hiệu duy nhất. Tuy nhiên:

- BBR **không miễn nhiễm** packet loss, fairness issues, queueing hoặc receiver window bottleneck.
- Các phiên bản **BBR v1/v2/v3** có khác biệt đáng kể và không có trên mọi kernel.
- Throughput BBR cũng phụ thuộc sender/receiver buffers, ACK behavior, implementation, CPU và path policy.
- Không đổi thuật toán production chỉ dựa vào một biểu đồ retransmission.

### 11.4. Cách biết thuật toán thực

```bash
# Xem cấu hình mặc định TCP congestion control trên Linux.
sysctl net.ipv4.tcp_congestion_control

# Danh sách thuật toán mà kernel công bố khả dụng.
sysctl net.ipv4.tcp_available_congestion_control

# Xem trạng thái/congestion algorithm theo socket nếu kernel/tool hỗ trợ.
ss -tin
```

Hai `sysctl` trên là **đọc cấu hình**, không thay đổi. Giá trị mặc định host **không bảo đảm** mọi socket dùng cùng algorithm nếu ứng dụng/namespace đã override. Trong `ss -ti`, tên thuật toán hiện gần socket khi kernel xuất thông tin phù hợp.

**Không** chạy lệnh `sysctl -w` hoặc thay `tcp_congestion_control` làm thử nghiệm đầu tiên. Cần test có đo baseline, rollback, phạm vi host/socket và approval.

## 12. Đọc `ss -ti` và `TCP_INFO` tại đúng endpoint

### 12.1. Tại sao socket telemetry quan trọng?

Wireshark nhìn packets; `ss -ti` hỏi **kernel TCP stack** về một số thông tin nội bộ của socket: congestion algorithm, RTT, RTO, MSS, cwnd, ssthresh, retransmits, delivery rate và pacing rate khi kernel hỗ trợ. Kết hợp hai nguồn giúp tránh đoán cwnd từ raw TCP header.

```bash
# Chỉ đọc tất cả TCP connections với thông tin mở rộng.
ss -tin

# Process info có thể cần quyền; không dùng nếu không cần.
ss -tinp

# Có thể lọc theo remote IP trong một số phiên bản ss:
ss -tin 'dst 203.0.113.80'

# So socket ở trạng thái LISTEN/ESTABLISHED nếu cần:
ss -tn state established
```

**Chạy trên đúng nơi giữ socket**: nếu request từ Pod, phải lấy data trong **network namespace của Pod**; nếu proxy terminate TCP, phải đo upstream socket trên **proxy**, không đo client socket rồi suy về backend.

### 12.2. Một output mô phỏng

```text
ESTAB 0 0 10.10.1.15:51500 203.0.113.80:443
   cubic wscale:7,8 rto:310 rtt:80.0/10.0 mss:1448
   cwnd:80 ssthresh:60 bytes_acked:8500000
   delivery_rate 48Mbps pacing_rate 70Mbps
```

Output `ss` thay đổi theo kernel/iproute2, một số field không xuất hiện hoặc có tên khác. Các số trên chỉ minh họa:

- `wscale:7,8`: negotiated scaling của hai phía theo format tool; cần xem socket direction/định nghĩa field để áp cho packet.
- `rtt:80.0/10.0`: thường là smoothed RTT/variation theo cách tool hiển thị, không phải “80 ms đi + 10 ms về”.
- `rto:310`: RTO tại thời điểm đo, **không phải RTT**.
- `mss:1448`: MSS thực cho socket này, có thể khác do tunnel/PMTU.
- `cwnd:80`: congestion window được báo theo units của kernel, thường MSS segments.
- `ssthresh:60`: threshold thuật toán, không phải link bandwidth.
- `delivery_rate`: ước lượng delivery rate của sender dựa trên ACK feedback.
- `pacing_rate`: tốc độ pacing sender được chọn/ước lượng; không đồng nghĩa throughput đo ở receiver.

### 12.3. Snapshot không cho thấy diễn biến

Một `ss -ti` chạy **sau khi flow đã hết tải** có thể thấy cwnd vẫn lớn hoặc đã giảm do idle handling, tùy kernel/thuật toán. Không thể từ một snapshot suy ra “lúc timeout cwnd=80”.

Thu nhiều snapshots theo **cửa sổ thời gian có kiểm soát**, hoặc dùng telemetry TCP_INFO/eBPF được cấp quyền để ghi rtt/cwnd/retrans/delivery rate cùng packet capture. Tránh log toàn bộ sockets của nhiều tenants nếu chỉ cần một flow.

### 12.4. Cẩn trọng khi diễn giải kernel counters

- `bytes_acked` khác application bytes delivered nếu retransmissions/overhead.
- `retrans` hoặc `total_retrans` mang semantics theo kernel/tool, không thay raw packet evidence.
- `delivery_rate` không phải speedtest của Internet.
- `pacing_rate` có thể cao hơn throughput thực vì sender application-limited.
- `send/receive queue` có thể tăng do ứng dụng không đọc/ghi kịp, không chỉ vì mạng.
- Kernel có thể không hỗ trợ field mong muốn hoặc BBR-specific metrics.

## 13. Wireshark: đọc TCP window, bytes in flight, RTT và loss signals

### 13.1. Chọn một TCP stream trước

Trong Wireshark, xác định flow theo 5-tuple, timestamp và request/connection ID. Chọn **Follow TCP Stream** chỉ khi được phép xem payload, hoặc filter:

```text
tcp.stream == 7
tcp.stream == 7 && tcp.analysis.retransmission
tcp.stream == 7 && tcp.analysis.duplicate_ack
tcp.stream == 7 && tcp.analysis.zero_window
tcp.stream == 7 && tcp.analysis.window_full
tcp.stream == 7 && tcp.analysis.ack_rtt
```

`tcp.stream` là ID nội bộ của file đang mở; nó có thể khác trong PCAP phía nhận. Display filter không xóa dữ liệu khỏi file, và traffic TLS có thể được mã hóa dù TCP flags vẫn đọc được.

### 13.2. Các trường hữu ích

```text
tcp.seq
tcp.ack
tcp.len
tcp.flags
tcp.window_size_value
tcp.window_size_scalefactor
tcp.window_size
tcp.analysis.bytes_in_flight
tcp.analysis.ack_rtt
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
tcp.analysis.zero_window_probe
tcp.analysis.window_update
tcp.analysis.window_full
tcp.analysis.out_of_order
```

Đây là các tên trường thường gặp; **khả năng hiển thị/phân loại phụ thuộc phiên bản và dữ liệu**. Nếu capture thiếu SYN, một số giá trị scaled window sẽ không đáng tin. Nếu capture không đủ hai chiều, `tcp.analysis.ack_rtt` có thể không tính được cho một số ACKs.

### 13.3. Những đồ thị giúp đặt câu hỏi

- **Time–Sequence Graph**: sequence progression, retransmission/gaps, stalls.
- **RTT Graph**: xu hướng RTT samples theo flow, nếu dữ liệu đủ.
- **Throughput Graph**: biến thiên bytes/s theo khoảng thời gian.
- **Window Scaling / TCP Window Graph** (tên/khả năng tùy phiên bản): advertised window và flight-size liên quan.
- **I/O Graphs**: so throughput, RTT, retransmissions trên cùng cửa sổ, với filter đúng.

**Không được đồng nhất “bytes in flight” do Wireshark suy với cwnd thực**. Đồ thị dựa vào packet capture có thể sai lệch khi capture bị dropped packets, bắt ở nhiều interfaces hoặc ACK path không đầy đủ.

### 13.4. Expert Information chỉ là đầu mối

| Expert label | Nguyên nhân có thể | Phép xác minh |
|---|---|---|
| TCP Retransmission | Loss, ACK loss, reordering, capture artifact | Seq/ACK/SACK và capture đầu nhận |
| TCP Dup ACK | Missing data chiều khác, reordered packets | Cumulative ACK + SACK ranges |
| TCP Window Full | Inflight chạm gần advertised rwnd | Scale, sender buffers, receiver read |
| TCP ZeroWindow | Receiver không có thêm advertised space tại thời điểm đó | Ai gửi window=0, khi nào update |
| TCP Previous segment not captured | Capture thiếu dữ liệu / network gap | Capture start, drop counters, hai điểm |
| TCP Out-Of-Order | Reorder thực hoặc điểm capture không đúng | Đối chiếu thứ tự sender/receiver |
| Bad checksum | NIC offload hoặc packet lỗi thật | Peer capture, NIC counters, offload |

Một expert item không tự là kết luận “network congested”. Cần liên hệ **TCP state, thời gian và kết quả request**.

### 13.5. Lệnh tshark để thống kê một stream

```bash
# Chỉ xuất metadata TCP; tránh in plaintext body nếu không cần.
tshark -r tcp-flow.pcapng \
  -Y 'tcp.stream == 7' \
  -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e ipv6.src -e tcp.srcport \
  -e ip.dst -e ipv6.dst -e tcp.dstport \
  -e tcp.seq -e tcp.ack -e tcp.len \
  -e tcp.window_size -e tcp.analysis.bytes_in_flight \
  -e tcp.analysis.ack_rtt

# Các packet có retransmission hoặc receiver zero window.
tshark -r tcp-flow.pcapng \
  -Y 'tcp.stream == 7 && (tcp.analysis.retransmission || tcp.analysis.zero_window)' \
  -T fields -e frame.number -e frame.time_epoch \
  -e tcp.seq -e tcp.ack -e tcp.len
```

Không xem một field bị thiếu trong `tshark` là bằng chứng event không xảy ra: Wireshark có thể không suy được nếu PCAP thiếu ACK, SYN hoặc cấu hình dissector khác. Cần ghi version/preferences khi so kết quả.

## 14. Packet capture hai phía: kiểm định throughput và loss trên path

### 14.1. Các điểm cần nghĩ đến

```mermaid
flowchart LR
    A["Application sender<br/>ss + PCAP A"] --> F["Firewall / VPN / LB<br/>PCAP FI / FO"]
    F --> B["Receiver<br/>PCAP B + app read"]
    B -. "ACK / SACK / window update" .-> A
```

Sơ đồ logic; return path thực có thể bất đối xứng, và proxy terminate TCP tạo **leg khác**. Bắt cùng connection trên sender/receiver thường có giá trị nhất khi phân biệt data loss, ACK loss và capture artifact.

### 14.2. Thu metadata TCP trong một cửa sổ có kiểm soát

```bash
# Ví dụ địa chỉ documentation, thay bằng endpoint được cấp quyền.
# Sender-side capture trên đúng interface egress:
sudo tcpdump -ni eth0 -s 160 \
  -w /secure/incident/tcp-sender.pcap \
  'host 203.0.113.80 and tcp port 443'

# Receiver-side capture ở interface thực tới ứng dụng:
sudo tcpdump -ni eth1 -s 160 \
  -w /secure/incident/tcp-receiver.pcap \
  'host 10.10.1.15 and tcp port 443'
```

Đường `/secure/incident` chỉ minh họa. Bắt có phê duyệt, thời hạn, quyền truy cập và bảo vệ metadata. Với NAT/forward proxy, filter **không được giữ nguyên theo IP private** ở phía receiver nếu source đã chuyển thành SNAT hoặc connection nằm trên proxy upstream.

**Cần đồng bộ thời gian** và ghi capture drops. Trong thiết bị có offload, một host PCAP có thể thấy packets rất lớn (TSO/GRO), không trùng với segments trên dây; đối chiếu TCP sequence ranges thay vì chỉ frame counts.

### 14.3. Không nhìn thấy packet ở B chưa đủ kết luận loss

Phải kiểm tra:

- B bắt **đúng interface, network namespace, IP family** không?
- Flow đi qua VPN inner/outer, VxLAN, veth hay proxy?
- Có SNAT/DNAT, load balancer, ECMP làm đổi tuple không?
- BPF filter có bỏ sót segment, ACK hoặc ICMP không?
- Bắt gói có trước flow, có capture drops không?
- Router/firewall có log deny/drop cùng tuple/timestamp không?
- Packet bị stop ở trước B hay đi đường khác?

Chỉ sau khi xác minh capture hợp lệ và chặng path, mới nâng kết luận từ “không nhìn thấy” thành “bị mất giữa hai điểm”.

### 14.4. Đọc ACK timeline

Nếu A gửi seq range và B thấy data nhưng A retransmit, xem **ACK phía B có được A nhận** không. Nếu A và B cùng thấy data đầu, nhưng A không thấy ACK, hướng điều tra là **chiều trả lời hoặc ACK handling**. Không tăng receive buffer để xử lý một gói ACK bị firewall drop.

## 15. `nstat`, qdisc, NIC và CPU: tìm chứng cứ ngoài PCAP

### 15.1. TCP counters trên Linux

```bash
# Đọc các network protocol counters do kernel xuất.
nstat -az

# Một số counter TCP; tên khả dụng tùy kernel/iproute2.
nstat -az | grep -E 'TcpRetransSegs|TcpExtTCPTimeouts|TcpExtTCPSynRetrans'

# Đọc thống kê interface.
ip -s link show dev eth0

# Đọc qdisc ở interface có liên quan.
tc -s qdisc show dev eth0

# Đọc driver/NIC counters nếu ethtool được hỗ trợ.
ethtool -S eth0
```

Đây là ví dụ **read-only**. Không chạy `tc qdisc replace`, không thay sysctl socket buffers hoặc congestion algorithm khi chưa có approval và kết quả baseline.

### 15.2. Counter nào trả lời câu hỏi gì?

| Nguồn | Ví dụ tín hiệu | Giới hạn |
|---|---|---|
| `nstat` TCP counters | Retransmission/timeout tích lũy ở host/netns | Gộp nhiều flows, có thể reset/format khác |
| `ip -s link` | RX/TX packets, errors, drops | Counter tổng hợp interface, chưa biết một flow |
| `ethtool -S` | NIC ring/driver queue drops, errors, interrupts | Tên counter driver-specific, không cùng semantics mọi NIC |
| `tc -s qdisc` | Queue backlog, drops, ECN marks tùy qdisc | Chỉ qdisc được hỏi; bottleneck có thể ở thiết bị khác |
| Host CPU/load | Softirq, vCPU steal, VPN encryption CPU saturation | Không tự chứng minh TCP nghẽn trên mạng |
| Proxy/HTTP metrics | Requests, retries, upstream status, per-attempt latency | Có thể tách connection, HTTP layer ≠ raw TCP |

### 15.3. Counter phải có mốc trước/sau

Một dòng `dropped: 103838` tích lũy từ nhiều tuần trước không chứng minh incident hôm nay. Hãy lấy số **trước thử** và **sau thử**, tính delta trong đúng time window và đối chiếu tải background. Nếu cùng interface có hàng nghìn flows khác, delta vẫn chỉ là **bằng chứng tương quan**, không xác nhận packet của flow mục tiêu đã bị drop.

### 15.4. CPU và queues tại endpoint

Receiver CPU/Garbage Collection pause có thể làm ứng dụng không đọc socket, gây rwnd shrink/zero window. Sender CPU encryption hoặc disk read chậm có thể không bơm đủ dữ liệu, khiến throughput thấp **dù cwnd và rwnd đều lớn**. Virtual NIC/host có thể bị CPU steal, interrupt coalescing hoặc queue lock contention.

Nếu throughput tăng khi bỏ mã hóa ở lab (không phải production) hoặc đổi source host, điều đó gợi ý điểm nghẽn CPU/tunnel. Nhưng phải giữ cùng flow/path/load và tránh so hai thiết bị khác cấu hình mà kết luận ngay.

## 16. Đo throughput với iperf3: chỉ khi có endpoint được phép

### 16.1. iperf3 là phép tải chủ động

`iperf3` gửi dữ liệu để đo network throughput. Nó **có thể gây tải lớn**, làm ảnh hưởng các flows khác, đặc biệt trên đường WAN/VPN production. Vì thế chỉ dùng trong **lab, maintenance window hoặc điểm kiểm thử do chủ hệ thống cho phép**, với thời lượng/rate và người theo dõi.

Ví dụ với **iperf3 server được triển khai riêng và được cấp phép**:

```bash
# Một TCP stream, 10 giây; server phải đang chạy iperf3 tại IP/port.
iperf3 -c 192.0.2.20 -p 5201 -t 10 -P 1

# Thử tải theo hướng server -> client, do client khởi tạo control.
iperf3 -c 192.0.2.20 -p 5201 -t 10 -P 1 -R

# IPv6 khi cả hai phía có connectivity và iperf3 hỗ trợ.
iperf3 -6 -c 2001:db8:20::20 -p 5201 -t 10 -P 1
```

Không chạy các lệnh với documentation IPs ngoài lab được phép. Đừng tự mở port 5201 trên production firewall/host chỉ để “thử tốc độ”; cần owner kiểm thử.

### 16.2. Vì sao nên bắt đầu với `-P 1`?

Một TCP stream thể hiện giới hạn per-flow (`cwnd`, `rwnd`, RTT, pacing). Dùng nhiều parallel streams có thể tăng aggregate throughput khi mỗi flow có window/cwnd riêng, nhưng che nguyên nhân một connection ứng dụng chậm.

```text
Single flow:     ~20 Mbit/s
8 flows total:   ~130 Mbit/s
Link capacity:   200 Mbit/s
```

Kết quả này **chưa chứng minh** “cứ tăng số connections là fix”. Có thể single-flow bị loss-based congestion, window hoặc policer per flow, trong khi nhiều flows chiếm thêm băng thông và gây unfairness. Cần xem `ss`/PCAP/BDP, qdisc/counters và ứng dụng thực có thể dùng multi-flow hợp lý không.

### 16.3. Đo hai chiều riêng

Upload (client→server) và download (`-R`, server→client) có thể khác vì:

- Return path và routing bất đối xứng.
- Firewall/QoS/policer khác theo hướng.
- Receiver window/CPU của hai endpoints khác nhau.
- NAT/VPN encryption overhead hoặc uplink asymmetry.
- Access links có băng thông lên/xuống không đối xứng.

**Không suy “downstream 10 Mbit/s” từ chỉ một thử nghiệm upstream 100 Mbit/s**. Bắt đúng chiều, cùng điểm đo và traffic class.

### 16.4. So iperf3 với HTTP application transfer

iperf3 tạo bulk data stream chuyên đo throughput; ứng dụng HTTPS có thể dùng request/response nhỏ, TLS overhead, HTTP/2 stream flow control, rate limits, backend disk/database hoặc retry. iperf3 thành công **không chứng minh** HTTP service khỏe. Ngược lại HTTP chậm khi iperf3 nhanh có thể do ứng dụng/backpressure thay vì path bandwidth.

## 17. Flow control ở tầng ứng dụng và proxy có thể che TCP

### 17.1. HTTP/2 có stream flow control riêng

HTTP/2 có **flow control theo stream và connection** ở tầng HTTP/2 cho DATA frames. Một gRPC stream có thể dừng dù TCP receive window còn lớn nếu HTTP/2 peer chưa cấp thêm credit hoặc ứng dụng không consume messages.

```text
TCP rwnd = còn nhiều chỗ
TCP cwnd = đủ lớn
HTTP/2 stream window = 0 hoặc bị giới hạn
App/gRPC message delivery = chậm
```

Nếu chỉ nhìn TCP cwnd/rwnd và kết luận mạng nghẽn, bạn có thể bỏ qua **per-stream flow control**. Cần HTTP/2 WINDOW_UPDATE, stream ID, gRPC deadlines, logs và app consumption.

### 17.2. Proxy tách hai TCP legs

```text
Client -- TCP A --> Reverse proxy -- TCP B --> Backend
           |                           |
           | frontend cwnd/rwnd        | upstream cwnd/rwnd
           | RTT_A                     | RTT_B
```

TCP A và TCP B có **cwnd/rwnd, RTT và congestion algorithm độc lập**. HTTP 502/504 từ proxy có thể do upstream TCP B timeout hoặc backend application, không do TCP A congestion. Đo `ss -ti` và capture **đúng leg**; không dùng cwnd của browser client làm bằng chứng backend receive window.

### 17.3. Idle keepalive và stale sockets

Một connection được reuse sau idle có thể gặp NAT/firewall state expiry. Retransmissions trên request đầu sau idle không nhất thiết do băng thông/path congestion. Cần phân biệt:

- TCP socket reuse và idleness.
- FIN/RST đã xuất hiện trước reuse chưa?
- Stateful middlebox có xóa flow sau timeout?
- Fresh connection có thành công không?
- Proxy logs có `upstream prematurely closed`/reset/timeout không?

Không tăng socket buffer, BBR hoặc cwnd để sửa một **NAT state timeout** nếu evidence chỉ vào connection stale.

## 18. MTU, MSS và tunnels: mất gói theo kích thước không nhất thiết nghẽn

### 18.1. MTU giảm làm đổi hiệu năng ra sao?

Khi dùng VPN/overlay, tunnel headers làm giảm payload capacity so với physical Ethernet MTU. TCP MSS được thương lượng trong SYN và có thể bị middlebox clamp theo policy. MSS nhỏ hơn có thể tăng packet rate/CPU overhead tại cùng throughput. Nếu PMTU không được học đúng, packets lớn có thể bị drop mà không phải do queue full.

```text
Client --- TCP data ---> VPN tunnel --- low MTU hop ---> Server
                |
                +-- Nếu PTB/fragmentation feedback không trở lại sender:
                    gói lớn có thể retransmit/timeout
```

IPv6 routers không fragment packets khi forward; ICMPv6 Packet Too Big rất quan trọng cho PMTUD. Trong IPv4, DF/ICMP fragmentation needed liên quan path MTU. Không “chặn mọi ICMPv6” như một fix.

### 18.2. Cách phân biệt với congestion

| Hiện tượng | Gợi ý | Bằng chứng cần |
|---|---|---|
| Chỉ gói lớn thất bại, gói nhỏ OK | MTU/PMTUD/encapsulation | Sizes, TCP seq/ACK, PTB, tunnel path |
| Throughput giảm dưới tải, RTT tăng rõ | Queueing/bufferbloat có thể | RTT under load, qdisc backlog, drop/ECN |
| RST sau idle, fresh TCP OK | Conntrack/NAT idle expiry hoặc reuse stale | FIN/RST, session logs, old/new flow |
| Zero-window kéo dài | Receiver/app buffer | Advertised window, reader metrics |
| Loss cao kèm interface CRC/errors | Link/NIC vấn đề | Peer PCAP, NIC/switch counters |
| Cố định gần 10 Mbit/s mọi RTT | Shaping/policer/per-flow limit có thể | QoS config/rate metrics, testing authorized |

Tất cả chỉ là **gợi ý ưu tiên**; route changes, application pacing và CPU có thể tạo triệu chứng tương tự.

## 19. Khung chẩn đoán: quyết định theo hiện tượng được quan sát

```text
Throughput TCP thấp / tail latency cao
               |
               v
Lưu lượng thực có phải một TCP flow đang truyền dữ liệu liên tục?
               |
    Không ------+----> Application-limited, socket reuse,
               |       HTTP/2 flow control, proxy upstream
               |
              Có
               v
Receiver advertised window có nhỏ/zero liên tục không?
               |
    Có ---------+----> Flow-control / receiver read path / buffers
               |
              Không
               v
Sender bytes in flight có bị cwnd/pacing giới hạn không?
               |
    Có ---------+----> Congestion control, ACK feedback,
               |       loss/ECN/RTT, route/queue/counters
               |
        Chưa rõ / Không
               v
QoS/policer, NIC link, VPN CPU, disk, app rate limit,
TCP/IP path hoặc capture artifact?
               |
               v
Đo sender + receiver + một điểm giữa nếu cần
               |
               v
Bác bỏ giả thuyết bằng kết quả đối chứng và log
               |
               v
Chỉ đề xuất thay đổi có phạm vi, theo approval/rollback
```

**Không dùng cây quyết định như một bộ suy đoán tự động.** Nếu receiver window nhỏ và sender cũng gặp packet loss, có thể **hai giới hạn đồng thời**. Người điều tra phải ghi thời gian/flow của từng dấu hiệu, xem nguyên nhân nào đủ giải thích symptom.

## 20. Quy trình chẩn đoán có kiểm soát trong 12 bước

### Bước 1 — Ghi triệu chứng và SLO

Ví dụ: “Single TCP upload từ site A→B đạt 12 Mbit/s, mục tiêu 100 Mbit/s; RTT khi không tải 80 ms, tải cao tăng tới 140 ms; 5 lần đo cùng giờ.” Ghi protocol, client/receiver, window, IP:port, app versions, ảnh hưởng user, không chỉ ghi “mạng chậm”.

### Bước 2 — Xác định flow thực

Trực tiếp hay qua proxy, NAT, VPN, LB? TCP vs QUIC? IPv4 vs IPv6? Single connection hay nhiều? HTTP/2 multiplex? Xác định socket owner và namespace. Không gộp frontend và upstream TCP.

### Bước 3 — Lấy baseline không tải

Ghi route, interface, min RTT hoặc RTT mẫu khi không tải, NIC link rate, QoS class và CPU. Nếu path thay đổi theo ECMP, lấy remote tuple thật; ping có thể khác đường của TCP flow.

### Bước 4 — Dựng bảng throughput/RTT theo thời gian

Ghi timestamps, bytes/s, RTT, RTT variation, retrans, ACK/SACK, advertised rwnd, sender cwnd/pacing, application send/receive rates. Các số phải cùng time window.

### Bước 5 — Kiểm tra receive window và window scaling

Có SYN và WS option không? Calculated window có đủ cho BDP không? Có zero-window/window updates kéo dài không? Receiver có xử lý/read data kịp không?

### Bước 6 — Kiểm tra congestion algorithm và sender state

`ss -ti` hoặc TCP_INFO tại sender: cwnd, ssthresh, rtt/rto, retrans, delivery/pacing rate. Đừng suy cwnd từ window field của receiver.

### Bước 7 — So ACK/SACK/retransmission đúng chiều

Data đi đâu, ACK về đâu? Một retransmission có đến receiver ở lần đầu không? Có out-of-order hoặc capture loss artifact không? Khi cần bắt hai điểm cùng flow.

### Bước 8 — Đọc queue/NIC/host counters

`tc -s qdisc`, `ip -s link`, `ethtool -S`, `nstat`, VPN/CPU counters và QoS/policer metrics trong khoảng tương ứng. Không dùng một cumulative counter để quy trách nhiệm một request.

### Bước 9 — So idle và under-load latency

RTT tăng bao nhiêu khi traffic bão hòa? App tail latency có tăng cùng cửa sổ không? Router queueing/drop/ECN marks ở bottleneck nào? Không gọi mọi RTT cao là bufferbloat.

### Bước 10 — Làm đối chứng ít biến

Trong lab/cửa sổ được phép: một TCP flow, chiều ngược, một flow khác với ứng dụng/cấu hình giống, hoặc điểm đo đầu nhận. Không tăng `-P`/iperf rate trên production vô giới hạn.

### Bước 11 — Viết giả thuyết có thể bác bỏ

Ví dụ: “Receiver window giới hạn throughput 12 Mbit/s ở RTT 100 ms”. Dự đoán window thực khoảng 150 KiB trong cùng đoạn steady state, sender có data, cwnd không là giới hạn. Nếu đo rwnd luôn lớn hơn nhiều BDP và sender app không ghi đủ dữ liệu, giả thuyết này **bị bác bỏ**.

### Bước 12 — Chỉ thay đổi có phê duyệt và xác minh sau thay đổi

Buffer tuning, queue management, congestion algorithm hoặc proxy retry có thể ảnh hưởng host/network khác. Xác nhận phạm vi, owner, rollback, bảo mật, fairness; đo lại throughput, RTT, retrans, queue, app latency và business SLO sau khi áp dụng.

## 21. Bảy tình huống phân tích thực tế

### Tình huống A — Receiver window giới hạn single-flow trên WAN

**Triệu chứng:** Một TCP upload trên đường 100 Mbit/s RTT 80 ms chỉ đạt ~6 Mbit/s, hầu như không retransmit. Receiver `ss` cho thấy read application chậm, advertised window nhiều lúc ~64 KiB.

**Tính nhanh:**

```text
Window 64 KiB / 0.080 s ≈ 6.55 Mbit/s
BDP cho 100 Mbit/s, 80 ms ≈ 1,000,000 bytes
```

**Diễn giải:** Các số phù hợp receive-window limit trong thời gian receiver không đọc nhanh. Nhưng còn phải xác minh sender có data liên tục, cwnd đủ, window scale đã tính đúng, và link không bị giới hạn ở 6 Mbit/s do policer.

**Phép thử:** Đo receive window theo thời gian và app read throughput, so TCP_INFO sender, TCP ACK timing, receiver CPU/GC. Thay đổi application consume speed trong lab có thể giúp kiểm định; không bắt đầu bằng sửa toàn bộ `tcp_rmem` production.

### Tình huống B — Congestion window giảm khi loss/ECN dưới tải

**Triệu chứng:** Single TCP download đạt 85 Mbit/s rồi giảm còn 30 Mbit/s khi có backup traffic; RTT từ 25 ms tăng 130 ms, `ss -ti` có thay đổi cwnd/retrans và qdisc counter drop tăng cùng thời gian.

**Giả thuyết:** Link/qdisc có queueing và congestion-related drops, sender phản ứng theo congestion algorithm.

**Cần chứng minh:** Traffic sharing và interface nào thực là bottleneck, flow TCP có cùng QoS class không, drop counter tăng trên đúng qdisc, receiver window có còn đủ không. ECN marks nếu được hỗ trợ có thể bổ sung; không suy packet loss chỉ từ RTT cao.

**Hướng xử lý:** Sau khi xác định bottleneck, cân nhắc capacity/QoS/AQM/pacing hoặc traffic scheduling theo owner và chính sách; không đơn giản thay BBR/CUBIC để bỏ qua congestion.

### Tình huống C — Zero window do client không đọc stream

**Triệu chứng:** Server đẩy gRPC stream lớn; Expert Information có TCP ZeroWindow do **client gửi ACK window=0**. Server tạm dừng, HTTP/2 stream deadline vượt giới hạn.

**Bằng chứng:** Client CPU/GC pause, application consume messages chậm; `ss` cho thấy receive queue tăng; TCP window update xuất hiện sau khi client tiếp tục đọc.

**Kết luận:** Giới hạn ở receiver flow control/application, không phải chắc chắn đường mạng mất băng thông. Kiểm tra HTTP/2 stream window song song vì TCP và HTTP/2 có cơ chế flow control độc lập.

**Hướng xử lý:** Thử tối ưu consumer/backpressure/buffers ở môi trường kiểm soát; không mở firewall rule để chữa zero window.

### Tình huống D — RTT cao do queueing dù throughput tốt

**Triệu chứng:** Upload gần hết capacity 50 Mbit/s; idle RTT 18 ms nhưng RTT dưới tải 230 ms. RPC tương tác tăng p99, dù bulk file transfer không timeout.

**Giả thuyết:** Bottleneck queue dài, có khả năng bufferbloat.

**Phép thử:** Đo RTT và RPC latency khi rảnh/tải, queue backlog/AQM qdisc, drops/ECN, CPU/VPN load, route và traffic class. Nếu chỉ one-way delay tăng do route thay đổi hoặc proxy scheduler, phải điều chỉnh kết luận.

**Hướng xử lý:** Thảo luận QoS/AQM hoặc rate management có kiểm soát, theo dõi cả fairness và tải của người dùng khác.

### Tình huống E — Retransmission do ACK return path, không phải data forward path

**Triệu chứng:** Sender PCAP báo retransmissions. Receiver PCAP cho thấy segment gốc đã nhận và gửi ACK; sender không thấy ACK đó. Path có hai firewalls stateful với route chiều về qua thiết bị khác.

**Phân tích:** Data không nhất thiết mất. Có thể ACK bị drop tại firewall B hoặc return route bất đối xứng/conntrack. Phải đọc FW session log, NAT mapping, ACK capture ở các điểm trước/sau FW, timestamp. Không nâng receive window hay đổi congestion algorithm trước khi chứng minh đường về.

**Kết luận mức đúng:** “Receiver đã nhận segment đầu; sender không nhận ACK tương ứng; nghi mất ACK trên return path” — chỉ quy firewall nếu có policy/session drop log cùng flow.

### Tình huống F — 1 Gbit/s link nhưng VPN CPU là nút cổ chai

**Triệu chứng:** Link underlay 1 Gbit/s, RTT 10 ms, recv window và cwnd đều đủ lớn, không có loss; iperf3 qua WireGuard ở hai VM chỉ ~180 Mbit/s. CPU VM VPN đạt giới hạn trên một vCPU, còn traffic không VPN trong lab đạt hơn nhiều.

**Giả thuyết:** Encryption/virtual CPU processing là bottleneck, không phải TCP congestion window.

**Phép kiểm tra:** CPU/softirq/steal metrics, WireGuard endpoint throughput, packet rate, socket app-limited, qdisc/driver drops và đúng path. Giữ cùng host/policy và chỉ đo trên môi trường được phép. Không tắt VPN encryption trên production để tăng tốc.

**Hướng xử lý:** Capacity planning cho VPN CPU/cores/NIC/VM shape sau khi có số đo; không kết luận từ “cwnd to” rằng path phải đạt 1 Gbit/s.

### Tình huống G — HTTP/2 stream window khác TCP window

**Triệu chứng:** HTTPS TCP connection tới gateway có RTT thấp, large rwnd, sender cwnd đủ; một gRPC stream bị chậm trong khi stream khác bình thường. Wireshark không thấy TCP retransmission đáng kể.

**Giải thích:** HTTP/2 per-stream flow control, proxy per-stream throttling hoặc backend application backpressure có thể giới hạn logical request **ngay khi TCP healthy**.

**Phép thử:** Đọc HTTP/2 WINDOW_UPDATE, stream ID, RPC deadline, gateway upstream logs, receiver application consume rate và TCP metrics cho cả legs. Nếu proxy upstream tạo connection riêng, đo cwnd/rwnd ở upstream; không dùng frontend stream TCP để quy backend congestion.

**Kết luận:** Không đủ căn cứ sửa TCP `rmem/wmem` nếu giới hạn thực là HTTP/2 stream-level window hoặc application throttling.

## 22. Bảng nhận diện nhanh: cùng triệu chứng, bằng chứng khác nhau

| Quan sát chủ đạo | Nghi ngờ ưu tiên | Cần đối chứng | Không kết luận vội |
|---|---|---|---|
| Advertised window nhỏ, scale biết rõ, ít loss | Receiver/window limit | Receiver read rate, sender cwnd/inflight | Bandwidth hợp đồng quá thấp |
| Window=0 kéo dài, có window updates | Receiver backpressure | Client/app CPU, recv queue | Router drop |
| Sender cwnd giảm cùng retrans/ECN | Congestion feedback hoặc non-congestion loss | RTT, queue/drop/mark, peer capture | Đích chắc có lỗi |
| RTT tăng nhiều chỉ khi tải | Queueing/bufferbloat có thể | Baseline/min RTT, qdisc, app p99 | Mọi RTT cao là nghẽn |
| TCP retrans nhưng receiver đã nhận data | ACK return loss/reorder | Receiver ACK, sender ACK capture, stateful FW | Data forward mất |
| Bad checksum chỉ ở host outbound | Checksum offload | Peer capture/NIC settings | Cáp hỏng |
| Fresh TCP OK, reused idle flow timeout | Conntrack/NAT expiry, FIN race | Session logs, FIN/RST, timers | Congestion |
| Large TLS response treo, small request OK | PMTUD/MTU, loss, inspection | Packet size/PTB, two-side capture | Certificate lỗi |
| iperf3 nhanh, HTTP chậm | App/backend/proxy/HTTP2 flow control | Request trace, upstream metrics | Băng thông mạng yếu |
| 1 flow chậm, 8 flows nhanh | Per-flow window/cwnd/policer có thể | `ss`, route, QoS config, RTT | Chỉ cần tăng parallelism |
| TCP healthy nhưng gRPC deadline | Application/stream/backpressure | gRPC trailers, service logs | TCP hỏng |

## 23. Mẫu báo cáo hiện trường

Các số sau hoàn toàn minh họa:

```text
INCIDENT           : PERF-DEMO-009
Service            : file-transfer gateway / TCP 443
Thời gian          : 2026-12-08 09:00–09:15 ICT (+07:00)
Nguồn              : 10.10.1.15:51500, process upload-worker
Đích               : 203.0.113.80:443, IPv4
Network namespace  : Host namespace nguồn đã xác minh
Đường mạng         : Site A -> FW-A -> VPN -> Site B -> receiver
Bandwidth định danh: 100 Mbit/s (chưa đồng nghĩa available bandwidth)
Single-flow result : 6.2 Mbit/s trung bình trong phép đo có kiểm soát
Idle RTT           : 80 ms
Under-load RTT     : 85–95 ms, không tăng mạnh
TCP SYN captured   : Có, window scaling được thương lượng
Advertised rwnd    : ~64 KiB trong nhiều khoảng steady state
Sender cwnd        : ~500 MSS theo TCP_INFO tại cùng cửa sổ đo
Sender inflight    : Gần receiver-limited window trong thời gian tải
Retransmissions    : Ít trong flow này, có đối chứng endpoint
Receiver status    : Application read loop chậm, recv queue cao
BDP estimate       : 100 Mbit/s × 0.080 s / 8 = 1,000,000 bytes
rwnd/RTT estimate  : 65,536 / 0.080 × 8 ≈ 6.55 Mbit/s
Observed           : Throughput gần trần window/RTT, rwnd thường nhỏ
Inferred           : Receive-window/application read hạn chế single flow
Unknown            : Cơ chế receiver buffer tuning cụ thể; tác động các flows khác
Next test          : Test receiver read throughput và TCP rwnd tại cùng thời gian
Không thay đổi     : Không chỉnh sysctl/BBR/qdisc/firewall khi chưa được duyệt
After-fix verify   : Single-flow goodput, rwnd/cwnd, RTT, errors, CPU, app SLO
PCAP handling      : Metadata capture thời gian ngắn, bảo vệ IP/timing theo policy
```

### 23.1. Ba cấp độ phát biểu

- **Đã quan sát:** “Trong 30 giây đo, receiver quảng bá effective window khoảng 64 KiB ở phần lớn interval; sender có dữ liệu chờ.”
- **Suy luận có căn cứ:** “Giới hạn window/RTT có thể giải thích tốc độ khoảng 6 Mbit/s trên RTT 80 ms.”
- **Chưa được phép kết luận:** “Chắc chắn vì Linux default tcp_rmem quá thấp” khi chưa đo socket buffers, application read và policy thực.

### 23.2. Những câu hỏi nhóm liên quan thường hỏi

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Ứng dụng | Sender/receiver có backpressure, buffering, disk/DB bottleneck không? |
| Hệ điều hành | cwnd/rwnd, window scaling, congestion algorithm, pacing và TCP_INFO ra sao? |
| Network | Bottleneck link/queue/QoS/routing nào, có loss/ECN/RTT tăng không? |
| Proxy/LB | TCP frontend hay upstream bị giới hạn, có rate limiting hoặc retries? |
| Bảo mật | Stateful firewall/NAT timeout, policer, path asymmetry và phép thử được cấp phép? |
| Vận hành | KPI nào phải cải thiện, rollback ra sao, có ảnh hưởng traffic khác không? |

## 24. Những sai lầm thường gặp

- **“TCP window chỉ có một loại.”** Phải phân biệt rwnd và cwnd; advertised window không phải cwnd.
- **“Windows Size Value 4096 nghĩa được nhận 4096 bytes.”** Nếu Window Scaling đã thương lượng, phải áp hệ số đúng hướng và thời điểm.
- **“Window scaling áp cả vào SYN window field.”** SYN/SYN-ACK có quy tắc đặc biệt; không nhân máy móc.
- **“Không thấy SYN cũng suy ra window scale chính xác.”** Capture bắt muộn có thể thiếu option quan trọng.
- **“Receiver window nhỏ là mạng nghẽn.”** Có thể ứng dụng nhận không đọc kịp.
- **“ZeroWindow nghĩa sender không đọc dữ liệu.”** Ai quảng bá window=0 mới là phía thông báo hết receive space.
- **“TCP Window Full chứng minh memory receiver hết.”** Chỉ là dấu hiệu theo bytes-in-flight/advertised window trong capture.
- **“cwnd lấy trực tiếp từ TCP header.”** Không có trường cwnd on-wire; cần sender telemetry.
- **“cwnd=40 là 40 bytes.”** Trên Linux thường quy về số MSS segments, kiểm tra tool.
- **“cwnd lớn luôn đồng nghĩa throughput cao.”** Application, rwnd, pacing, CPU, route và QoS có thể giới hạn.
- **“BDP tính từ 100 Mb/s × 80 rồi quên đổi ms thành seconds.”** Sai đơn vị gây chênh 1.000 lần.
- **“Link 1 Gbit/s nên một TCP flow chắc đạt 1 Gbit/s.”** RTT/window/CPU/loss/app đều quan trọng.
- **“Gửi nhiều parallel flows là fix single-flow.”** Có thể che bottleneck và gây unfairness.
- **“Cứ retransmit là router congestion.”** ACK loss, wireless errors, reordering và capture artifacts cũng gây retrans.
- **“Duplicate ACK nghĩa ACK direction đang mất gói.”** Thường phản ánh dữ liệu chưa liên tục ở chiều đối diện.
- **“Previous segment not captured là packet mất trên dây.”** Có thể file thiếu do capture drop, filter hoặc bắt muộn.
- **“RTT cao nghĩa bufferbloat.”** Có thể do propagation/path/CPU; xem baseline và load behavior.
- **“Mất gói ít là không nghẽn.”** ECN, AQM và queueing delay có thể phản ánh congestion không drop.
- **“ECN CE là drop packet.”** CE là marking, không đồng nghĩa packet đã mất.
- **“BBR luôn thắng CUBIC và không cần quan tâm loss.”** Phụ thuộc version, path và fairness; cả hai đều chịu nhiều giới hạn.
- **“Đổi congestion algorithm là bước thử đầu tiên.”** Đây là thay đổi ảnh hưởng mọi flow/socket theo scope.
- **“ss -ti sau khi request xong mô tả trạng thái lúc timeout.”** Snapshot có thể không đại diện.
- **“delivery_rate là chắc bandwidth ISP.”** Đây là ước lượng tại sender theo ACK/delivery, còn phụ thuộc application.
- **“Qdisc drops tổng tăng nghĩa request này bị drop.”** Cần delta/cùng queue/flow/time.
- **“Bad checksum outbound là wire corruption.”** Checksum offloading có thể tạo cảnh báo giả.
- **“ip route get đúng là gói chắc qua interface đó.”** Process/VRF/policy/NAT/proxy có thể thay path.
- **“iperf3 nhanh chứng minh HTTP tốt.”** HTTP/backend/stream flow control là tầng khác.
- **“HTTP/2 stream window giống TCP rwnd.”** Là các cơ chế độc lập.
- **“Proxy frontend cwnd là upstream cwnd.”** Proxy tạo hai TCP connections khác nhau.
- **“TCP connection reuse lỗi sau idle là nghẽn.”** Có thể NAT timeout/FIN race.
- **“PMTUD lỗi thì tăng TCP receive window.”** Không giải quyết packet lớn bị mất vì MTU.
- **“Bắt full PCAP toàn production để tìm loss.”** Gây rủi ro tài nguyên/riêng tư; chọn flow/snaplen/time tối thiểu.
- **“Chỉ một phép thử là đủ thay QoS toàn hệ thống.”** Cần baseline, nhiều nguồn/chiều, impact, approval và rollback.

## 25. Bài tập tự đánh giá

### Bài tập 1 — Phân biệt rwnd và cwnd

Một packet TCP từ server về client quảng bá raw Window Size=2048 và đã thương lượng scale factor của server bằng 7. Có thể nói `cwnd` của server bằng 262,144 bytes không?

**Đáp án:** Không. Effective advertised receive window của **server** trong packet đó ≈ 2048 × 128 = 262,144 bytes, nhưng **cwnd của server** là trạng thái congestion control khác, không nằm trong TCP header.

### Bài tập 2 — Window scaling chiều nào?

Client SYN công bố scale=6; server SYN-ACK công bố scale=8. Packet từ server→client sau handshake có raw window=1024. Hệ số nào dùng?

**Đáp án:** Dùng **server scale=8** cho window do server quảng bá, nên effective window ≈ 1024×256 = 262,144 bytes. Không dùng scale của client và không áp phép nhân này máy móc cho window field trong SYN.

### Bài tập 3 — Window/RTT throughput bound

Receive window thực ổn định khoảng 128 KiB, RTT 100 ms. Sender luôn có dữ liệu, network không là giới hạn khác. Tốc độ giới hạn gần đúng do rwnd là bao nhiêu?

**Đáp án:**

```text
128 KiB = 131,072 bytes
131,072 / 0.100 = 1,310,720 bytes/s
1,310,720 × 8 ≈ 10.49 Mbit/s
```

Đây là bound theo window/RTT trong điều kiện lý tưởng, không phải kết quả đo chắc chắn.

### Bài tập 4 — BDP cho đường WAN

Đường 100 Mbit/s RTT 80 ms cần in-flight data xấp xỉ bao nhiêu?

**Đáp án:** `100,000,000 × 0.080 / 8 = 1,000,000 bytes` ≈ 0.954 MiB, hay khoảng 685 MSS nếu MSS ≈ 1460. Cần cả rwnd/cwnd và các giới hạn khác đủ lớn để dùng hết bandwidth.

### Bài tập 5 — cwnd=50 với MSS 1460

`ss -ti` báo `cwnd:50`, `mss:1460`. Giới hạn cwnd tính theo byte xấp xỉ bao nhiêu?

**Đáp án:** `50 × 1460 = 73,000 bytes`. Đây là congestion window capacity gần đúng theo cách Linux báo, không phải bytes in flight hay throughput tức thời.

### Bài tập 6 — Zero Window do bên nào?

Packet **client→server** có advertised window=0 kéo dài. Bên nào đang báo không nhận thêm data?

**Đáp án:** **Client**; window do client quảng bá đại diện receive buffer của client. Kiểm tra client read loop/GC/receive queue/window updates và application flow control trước khi quy mạng nghẽn.

### Bài tập 7 — Retransmission có chứng minh data loss?

Sender retransmit seq 2000..2999. Receiver capture cho thấy original đã tới và gửi ACK, nhưng sender không thấy ACK đó. Vậy data original đã mất trên đường đi chưa?

**Đáp án:** Không; receiver đã nhận original. Cần tìm ACK return path, firewall/NAT state, capture loss hoặc timing tại sender. Retransmission không phân biệt tự động data loss và ACK loss.

### Bài tập 8 — SACK và duplicate ACK

Receiver liên tục gửi ACK=2000, SACK ranges 3000..5000. Bạn nên kiểm tra byte range nào và hướng nào?

**Đáp án:** Bytes 2000..2999 trên **chiều sender-data→receiver**; receiver đang đợi byte 2000 dù đã nhận các range phía sau. Đối chiếu original, retransmission và reorder, không mặc định ACK direction bị mất.

### Bài tập 9 — RTT tăng nhưng không loss

Khi rảnh RTT 20 ms, khi upload bão hòa RTT 200 ms; packet drops không rõ. Có chắc mạng không nghẽn vì không thấy retransmission không?

**Đáp án:** Không. Queueing/bufferbloat và ECN/AQM có thể tăng latency mà không tạo nhiều loss. Đo RTT under load, qdisc backlog/drop/mark, path và endpoint CPU; chưa đủ để kết luận router cụ thể.

### Bài tập 10 — ECN marking

Một IPv4 TCP data packet được đánh dấu CE; sender nhận congestion feedback. Packet đó có nhất thiết bị drop không?

**Đáp án:** Không. CE là congestion marking trên packet đã đi qua một điểm mạng, không đồng nghĩa drop. Xem ECN negotiation, feedback, queue metrics và sender control algorithm.

### Bài tập 11 — CUBIC vs BBR

Hai Linux hosts có cùng link nhưng một dùng CUBIC, một dùng BBR. Bạn có nên đổi host sản xuất sang BBR sau một phép thử 10 giây thấy nhanh hơn không?

**Đáp án:** Không. Cần kiểm tra kernel/BBR version, các limits khác, fairness, RTT/queue/loss, nhiều thời điểm/flows và các tác động lên hệ thống khác; chỉ thay trong thử nghiệm được phê duyệt với rollback.

### Bài tập 12 — Một flow chậm, tám flows nhanh

`iperf3 -P 1` đạt 20 Mbit/s, `-P 8` đạt 140 Mbit/s trên lab. Có thể kết luận tăng `-P` sẽ sửa backend HTTP ngay không?

**Đáp án:** Không. Nhiều flows có cwnd/rwnd riêng và có thể vượt giới hạn per-flow, nhưng HTTP ứng dụng, rate limit, fairness và path behavior khác. Kiểm tra window, RTT, sender state, QoS và HTTP architecture trước.

### Bài tập 13 — TCP tốt nhưng gRPC chậm

TCP cwnd/rwnd lớn, ít retransmission, nhưng một HTTP/2 gRPC stream dừng chờ WINDOW_UPDATE. Cần ưu tiên lớp nào?

**Đáp án:** **HTTP/2 per-stream/connection flow control và application consume path**, không tự tăng Linux `tcp_rmem`. Kiểm tra stream ID, WINDOW_UPDATE, gRPC deadline, proxy/backend logs.

### Bài tập 14 — Checksum “bad” outbound

Host capture cho thấy nhiều bad TCP checksums, peer nhận và ACK bình thường. Có căn cứ nói packet bị lỗi trên dây không?

**Đáp án:** Chưa. Checksum offload trên sender có thể làm packet ở điểm host capture chưa hoàn tất checksum. Kiểm tra peer capture và NIC settings, không tắt offload production theo phỏng đoán.

### Bài tập 15 — TLS payload lớn không đi qua VPN

SYN/SYN-ACK thành công, request nhỏ OK, TLS response lớn bị retransmit; không rõ ICMPv6 Packet Too Big có về sender không. Đây có nhất thiết là cwnd quá nhỏ?

**Đáp án:** Không. MTU/PMTUD black hole hoặc tunnel overhead có thể gây loss theo kích thước. Bắt dữ liệu/ACK/ICMPv6 hai phía, kiểm tra MSS/PMTU và route rồi mới xét congestion window.

### Bài tập 16 — ss snapshot sau sự cố

Ứng dụng timeout lúc 09:10:00, bạn đọc `ss -ti` lúc 09:11:00 thấy cwnd=100. Có thể kết luận lúc timeout cwnd=100 không?

**Đáp án:** Không. cwnd/RTT/retrans thay đổi theo thời gian và connection có thể đã idle/reconnect. Cần telemetry cùng cửa sổ hoặc capture/trace trước khi sự cố tái diễn.

---

**Điểm cần ghi nhớ:** Muốn **đánh giá TCP window, congestion control và dấu hiệu nghẽn**, hãy so **lưu lượng ứng dụng tạo ra → receive window do receiver quảng bá (với scale đúng) → congestion window/pacing của sender → bytes in flight và ACK/SACK → RTT khi rảnh/có tải → queue/drop/ECN và CPU/NIC/VPN → kết quả HTTP/gRPC**. BDP giúp kiểm tra tính hợp lý của tốc độ, nhưng không tự định danh bottleneck. Retransmission, zero-window, RTT tăng hay qdisc drop đều cần được đặt vào **đúng flow, đúng chiều và đúng thời gian**. Chỉ sau khi có bằng chứng xác định lớp giới hạn mới đề xuất tuning, thay vì chỉnh cấu hình theo phỏng đoán.

