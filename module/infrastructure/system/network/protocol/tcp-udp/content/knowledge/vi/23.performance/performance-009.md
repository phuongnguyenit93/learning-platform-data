# CPU, NIC, IRQ và điểm nghẽn xử lý gói

Hiệu năng TCP/UDP không chỉ phụ thuộc băng thông đường truyền. Mỗi packet đi qua nhiều bước trong NIC, bộ nhớ, driver, CPU và network stack trước khi đến ứng dụng. Nếu một bước xử lý không theo kịp tốc độ packet đến, hệ thống có thể tăng độ trễ, drop packet hoặc không đạt throughput mong muốn dù liên kết vật lý vẫn còn dung lượng.

Khi chẩn đoán, cần phân biệt **bit rate** (bit mỗi giây) với **packet rate** (packet mỗi giây). Một luồng gồm packet nhỏ có thể tạo nhiều lần xử lý per-packet hơn luồng cùng bit rate nhưng packet lớn. Vì vậy, CPU, hàng đợi NIC, interrupt, softirq, cache và cách phân phối flow giữa các core đều có thể trở thành điểm nghẽn.

Sau bài học, bạn có thể:

- Mô tả đường đi cơ bản của packet qua NIC, DMA, ring buffer, IRQ, driver và network stack.
- Phân biệt hard IRQ, softirq, NAPI và interrupt moderation trên Linux.
- Giải thích RSS, RPS, RFS, XPS và vai trò của nhiều queue NIC.
- Nhận biết điểm nghẽn do CPU, NIC queue, IRQ imbalance, socket buffer hoặc ứng dụng.
- Đọc counter và số liệu bằng `ethtool`, `/proc`, `mpstat`, `sar`, `ss` và công cụ Windows.
- Đánh giá trade-off giữa throughput, packet rate, latency và CPU utilization.
- Xây dựng quy trình đo trước/sau khi thay đổi cấu hình NIC hoặc network stack.

## 1. Vì sao xử lý packet có thể nghẽn?

### 1.1. Bit rate không nói hết chi phí xử lý

Bit rate đo lượng bit được truyền trong một giây. Packet rate (PPS) đo số packet được xử lý trong một giây. Với cùng bit rate, packet nhỏ tạo ra nhiều packet hơn packet lớn, vì vậy NIC, driver và CPU phải xử lý nhiều header, descriptor, metadata và lần chuyển trạng thái hơn.

Ví dụ đơn giản với 1 Gbit/s payload:

| Kích thước payload giả định | Số packet mỗi giây xấp xỉ |
|---:|---:|
| 1.000 byte | 125.000 PPS |
| 100 byte | 1.250.000 PPS |
| 64 byte | 1.953.125 PPS |

Các con số trên chỉ là phép chia `bit rate / (payload bytes × 8)`, chưa tính header Ethernet/IP/TCP/UDP, preamble, inter-frame gap và overhead khác trên dây. Chúng minh họa rằng packet nhỏ làm PPS tăng mạnh.

Một hệ thống có thể đạt throughput cao với packet lớn nhưng chạm giới hạn CPU khi xử lý nhiều packet nhỏ. Khi benchmark, cần ghi lại cả throughput, PPS, kích thước packet và CPU utilization.

### 1.2. Những tài nguyên tham gia

Một packet có thể tiêu thụ nhiều loại tài nguyên:

- **NIC:** khả năng nhận/gửi packet, số hardware queue, descriptor ring và năng lực offload.
- **DMA và bộ nhớ:** NIC đọc/ghi packet data và descriptor qua DMA; truy cập bộ nhớ và cache ảnh hưởng chi phí.
- **IRQ và CPU:** xử lý interrupt, driver, NAPI/softirq, routing, firewall, conntrack và protocol stack.
- **Socket buffer:** giữ dữ liệu chờ ứng dụng đọc hoặc chờ được gửi.
- **Ứng dụng:** parse, copy, mã hóa, giải mã, ghi log, truy cập database và xử lý nghiệp vụ.

Điểm nghẽn có thể nằm ở bất kỳ bước nào. CPU tổng thể chưa đạt 100% vẫn có thể có một core hoặc một queue bị bão hòa.

## 2. Đường đi của packet khi nhận

### 2.1. Từ NIC đến ứng dụng

Một đường nhận phổ biến trên máy Linux có thể khái quát như sau:

```text
Mạng
  |
  v
NIC nhận frame
  |
  v
RX descriptor ring / DMA vào bộ nhớ
  |
  v
IRQ hoặc interrupt moderation
  |
  v
Driver / NAPI poll
  |
  v
Linux network stack
  |       (Ethernet -> IP -> TCP/UDP, routing, filtering)
  v
Socket receive queue
  |
  v
Ứng dụng gọi recv()/recvfrom()
```

Đây là mô hình để định vị các lớp xử lý. Chi tiết thay đổi theo NIC, driver, kernel, offload và loại socket.

### 2.2. RX descriptor ring và DMA

Driver chuẩn bị một hàng đợi descriptor nhận (RX ring). Descriptor mô tả vùng bộ nhớ mà NIC có thể dùng để ghi packet data hoặc metadata. Khi frame đến, NIC ghi dữ liệu vào bộ nhớ qua DMA và cập nhật trạng thái descriptor.

Ring có số lượng descriptor hữu hạn. Nếu NIC nhận packet nhanh hơn driver/kernel có thể lấy descriptor đã hoàn tất và bổ sung descriptor mới, ring có thể hết chỗ. Tùy thiết bị, driver và tình huống, packet có thể bị drop hoặc bộ đếm lỗi/drop tăng.

Tăng kích thước ring có thể giúp hấp thụ burst ngắn. Nó không làm CPU xử lý nhanh hơn và không giải quyết được tình trạng tốc độ packet đến cao hơn tốc độ xử lý trong thời gian dài. Ring quá lớn cũng có thể tăng bộ nhớ và độ trễ do packet chờ lâu hơn.

### 2.3. Interrupt và driver

NIC cần thông báo cho CPU khi có công việc nhận/gửi cần xử lý. Cơ chế đơn giản có thể phát interrupt cho packet hoặc nhóm packet. Nếu phát quá nhiều interrupt ở tốc độ cao, CPU tiêu tốn đáng kể thời gian chuyển vào/ra interrupt handler.

Các NIC hiện đại thường hỗ trợ **interrupt moderation/coalescing**: gom nhiều sự kiện hoặc chờ một khoảng ngắn trước khi phát interrupt. Điều này giảm số interrupt nhưng có thể tăng latency vì packet phải chờ đến lần thông báo tiếp theo.

### 2.4. NAPI và softirq trên Linux

Linux dùng NAPI để kết hợp interrupt với polling. Interrupt thường báo rằng queue có dữ liệu; driver lên lịch NAPI poll rồi xử lý một batch packet trong giới hạn budget. Trong thời gian polling, driver có thể giảm hoặc tạm ngừng interrupt cho queue đó để tránh interrupt storm.

Packet tiếp tục qua network stack trong ngữ cảnh xử lý softirq hoặc cơ chế tương ứng. Các loại công việc mạng thường liên quan đến `NET_RX` và `NET_TX` softirq.

Nếu CPU dành quá nhiều thời gian cho softirq, ứng dụng có thể thiếu CPU dù không có một tiến trình user-space nào chiếm hết một core. Khi poll budget liên tục không đủ hoặc backlog tích tụ, độ trễ và drop có thể tăng.

## 3. Đường đi của packet khi gửi

### 3.1. Từ ứng dụng đến NIC

Đường gửi khái quát:

```text
Ứng dụng send()/sendto()
  |
  v
Socket send buffer
  |
  v
TCP/UDP và IP network stack
  |
  v
Traffic control / qdisc
  |
  v
Driver / TX descriptor ring
  |
  v
DMA và NIC phát frame
  |
  v
Mạng
```

TCP còn có segmentation, retransmission, congestion control và pacing tùy cấu hình. UDP thường có ít trạng thái transport hơn nhưng vẫn đi qua IP, qdisc, driver và NIC.

### 3.2. TX ring và completion

Driver đưa descriptor truyền vào TX ring để NIC đọc dữ liệu qua DMA và phát frame. Khi NIC hoàn tất, nó cập nhật descriptor hoặc thông báo cho driver để tài nguyên được thu hồi.

Nếu ứng dụng tạo packet nhanh hơn NIC/driver có thể gửi, hàng đợi gửi có thể tăng hoặc thao tác gửi bị giới hạn. Nếu NIC không theo kịp, có thể thấy TX queue timeout, queue stop/wake hoặc counter lỗi tùy driver.

### 3.3. qdisc và hàng đợi phần mềm

Trước khi packet đến driver, Linux có thể xếp packet qua queueing discipline (qdisc). qdisc hỗ trợ scheduling, shaping, prioritization và quản lý hàng đợi. Một qdisc hoặc queue cấu hình không phù hợp có thể tạo độ trễ hoặc giới hạn throughput.

Khi điều tra, cần phân biệt packet đang chờ ở socket, qdisc, driver/NIC ring hay đã được phát lên đường truyền. Một hàng đợi lớn có thể làm throughput trông ổn định nhưng làm latency tăng do bufferbloat.

## 4. IRQ, hardirq và softirq

### 4.1. Hard IRQ

**Hard IRQ** là ngữ cảnh interrupt handler được kích hoạt bởi phần cứng. Handler thường cần làm công việc ngắn: xác nhận/acknowledge interrupt, lấy trạng thái cần thiết và lên lịch phần xử lý tiếp theo.

Không nên làm công việc nặng như parse nghiệp vụ, ghi log đồng bộ hoặc chờ I/O trong hard IRQ. Những việc đó có thể giữ CPU trong ngữ cảnh interrupt quá lâu và làm chậm xử lý các sự kiện khác.

### 4.2. Softirq

**Softirq** là cơ chế deferred work trong kernel Linux để thực hiện một số công việc sau hard IRQ. Xử lý packet nhận/gửi có thể diễn ra trong softirq. Vì vậy, tải mạng cao có thể biểu hiện bằng tỷ lệ CPU softirq cao.

Trong `top`, dòng CPU có thể có các thành phần `hi` (hardware interrupt) và `si` (software interrupt). Trong `mpstat`, các cột như `%irq` và `%soft` giúp theo dõi thời gian CPU dành cho hai loại công việc này. Tên và mức chi tiết tùy phiên bản công cụ/kernel.

### 4.3. Interrupt moderation

Interrupt moderation cho phép NIC gom thông báo để giảm số lần interrupt. Có thể cấu hình theo số packet, thời gian hoặc thuật toán thích ứng tùy NIC/driver.

Trade-off chính:

- Gom nhiều hơn: giảm interrupt rate và CPU overhead, có thể cải thiện throughput ở PPS cao.
- Gom ít hơn: packet được xử lý sớm hơn, thường giảm latency nhưng tăng interrupt overhead.
- Cấu hình thích ứng: driver/NIC thay đổi mức gom theo tải; kết quả phụ thuộc phần cứng.

Không có một giá trị tối ưu cho mọi workload. Hệ thống real-time hoặc giao dịch nhạy latency có thể ưu tiên độ trễ; server throughput lớn có thể ưu tiên hiệu quả CPU.

## 5. Nhiều queue và phân phối tải

### 5.1. RSS trên NIC

**Receive Side Scaling (RSS)** cho phép NIC phân phối flow đến nhiều RX queue dựa trên hash của thông tin header, thường gồm địa chỉ IP và port. Mỗi queue có thể được xử lý bởi CPU/IRQ riêng, giúp khai thác nhiều core.

RSS thường cố gắng giữ packet của cùng flow vào cùng queue để duy trì locality và thứ tự xử lý ở một mức phù hợp. RSS không có nghĩa mỗi packet được phân phối ngẫu nhiên sang một core.

Nếu chỉ có một flow TCP đơn lẻ, RSS có thể đưa flow đó vào một queue/core; một core có thể thành điểm nghẽn dù các core khác rảnh. Với nhiều flow độc lập, RSS có thể phân tán tải tốt hơn.

### 5.2. MSI-X và IRQ theo queue

NIC hỗ trợ MSI-X có thể phát nhiều interrupt vector, thường cho phép driver gắn vector với queue hoặc nhóm queue. Điều này giúp phân phối xử lý RX/TX lên nhiều CPU.

Nếu nhiều queue cùng gắn vào một CPU, hoặc IRQ affinity không phù hợp với vị trí NUMA của NIC, phân phối tải có thể mất cân bằng. Cần xem mapping queue/vector/CPU thực tế thay vì chỉ nhìn tổng số queue được cấu hình.

### 5.3. RPS, RFS và XPS trên Linux

Linux có các cơ chế phân phối xử lý ở software:

- **RPS (Receive Packet Steering):** chuyển xử lý packet nhận sang CPU khác bằng software steering khi phù hợp.
- **RFS (Receive Flow Steering):** cố gắng đưa packet của flow đến CPU nơi ứng dụng đang xử lý flow đó, cải thiện locality.
- **XPS (Transmit Packet Steering):** chọn TX queue dựa trên CPU hoặc flow để phân phối đường gửi.

Các cơ chế này có thể giúp cân bằng tải hoặc cải thiện cache locality, nhưng cũng có thể thêm chi phí chuyển CPU, đồng bộ và cache miss. Nên đo trước khi bật hoặc thay đổi mask.

### 5.4. RSS hash và flow affinity

Nếu mọi packet của một flow luôn vào cùng queue, một flow lớn có thể làm queue đó quá tải. Thêm queue không nhất thiết giúp một flow đơn lẻ nếu hash vẫn gắn flow với một queue.

Một số NIC hỗ trợ RSS hash theo trường khác nhau hoặc nhiều context; khả năng phụ thuộc thiết bị. Không nên phá flow affinity tùy tiện vì có thể làm packet cùng flow được xử lý trên nhiều CPU và gây chi phí reordering ở software.

## 6. NUMA, cache và chi phí copy

### 6.1. NIC và CPU ở NUMA node khác nhau

Máy chủ nhiều socket có thể có nhiều NUMA node. NIC thường được kết nối gần một node cụ thể. Nếu IRQ, NAPI và ứng dụng xử lý packet chạy trên CPU ở node khác, truy cập bộ nhớ có thể đi qua interconnect, tăng latency và giảm hiệu quả cache.

Khi hiệu năng cao, cần xem NUMA node của NIC, CPU xử lý IRQ và CPU chạy ứng dụng. Giữ xử lý gần bộ nhớ và NIC có thể cải thiện locality, nhưng phải cân nhắc tải tổng thể và các ứng dụng khác.

### 6.2. Cache locality và false sharing

Mỗi packet có metadata và descriptor. Nếu nhiều core liên tục cập nhật dữ liệu nằm chung cache line, cache coherence traffic có thể tăng. Cấu trúc dữ liệu chia sẻ hoặc counter cập nhật từ nhiều CPU có thể tạo false sharing.

Thiết kế per-CPU/per-queue counter, batch processing và dữ liệu có ownership rõ ràng có thể giảm contention. Đây là tối ưu sâu; chỉ nên thực hiện sau khi profiling chỉ ra cache hoặc đồng bộ là nút thắt.

### 6.3. Copy và zero-copy

Đường nhận/gửi truyền thống có thể cần copy dữ liệu giữa kernel và user space. Copy tiêu tốn CPU và băng thông bộ nhớ. Một số cơ chế như `sendfile`, `MSG_ZEROCOPY`, AF_XDP hoặc DPDK có thể giảm một số lần copy hoặc bypass một phần network stack.

Zero-copy không có nghĩa dữ liệu hoàn toàn không được copy trong mọi tình huống. Nó có thể thêm chi phí quản lý buffer, pin memory, completion và ownership. Các cơ chế này phù hợp với workload đặc thù, cần đo lường và cân nhắc tính phức tạp vận hành.

## 7. Offload và ảnh hưởng đến CPU

### 7.1. Checksum offload

NIC có thể tính hoặc kiểm tra checksum IP/TCP/UDP thay cho CPU. Điều này giảm một phần công việc per-packet. Khi capture ngay trên host, Wireshark đôi khi hiển thị checksum chưa hợp lệ vì packet được capture trước khi NIC hoàn tất checksum offload ở chiều gửi. Không nên kết luận packet lỗi chỉ từ checksum trong capture tại host mà chưa xét offload.

### 7.2. TSO, GSO, GRO và LRO

- **TSO (TCP Segmentation Offload):** NIC chia một buffer TCP lớn thành nhiều segment trên đường phát.
- **GSO (Generic Segmentation Offload):** kernel giữ packet lớn ở dạng tổng quát rồi phân đoạn ở điểm thích hợp.
- **GRO (Generic Receive Offload):** kernel có thể gộp packet nhận tương thích thành đơn vị lớn hơn để giảm chi phí xử lý.
- **LRO (Large Receive Offload):** cơ chế gộp ở NIC/driver, tùy thiết bị và cấu hình.

Các offload giảm chi phí CPU trên mỗi byte hoặc packet, nhưng làm cách packet xuất hiện tại điểm capture khác với frame thực tế trên dây. Một capture ở host có thể cho thấy segment rất lớn hoặc packet đã gộp.

### 7.3. UDP segmentation và receive coalescing

Một số hệ thống hỗ trợ UDP segmentation offload hoặc cơ chế coalescing tương ứng. Khả năng và cách hiển thị phụ thuộc NIC, kernel và API. Không nên giả định mọi UDP datagram đều được gộp/tách như TCP; ranh giới datagram ứng dụng vẫn cần được hiểu theo API và cấu hình cụ thể.

### 7.4. Kiểm tra offload trước khi thay đổi

Trên Linux:

```bash
ethtool -k eth0
```

Lệnh này liệt kê các tính năng offload đang bật/tắt theo driver. Có thể thử thay đổi trong môi trường kiểm thử, nhưng tắt offload có thể làm CPU tăng đáng kể và throughput giảm. Chỉ thay đổi khi có giả thuyết cụ thể, ghi lại cấu hình ban đầu và đo lại.

## 8. Dấu hiệu của các loại điểm nghẽn

### 8.1. CPU hoặc softirq bão hòa

Triệu chứng có thể gồm:

- Một core gần 100% trong khi CPU tổng thể còn rảnh.
- `%soft` hoặc `si` tăng mạnh khi traffic tăng.
- Throughput không tăng dù link còn dư băng thông.
- Latency tăng và packet drop xuất hiện khi PPS tăng.

Hướng kiểm tra: phân bố IRQ, số queue, RSS hash, softirq, CPU affinity, NUMA và chi phí xử lý của firewall/conntrack/packet filtering.

### 8.2. NIC queue hoặc ring bị quá tải

Triệu chứng có thể gồm:

- Counter RX missed/no-buffer/drop tăng.
- Một RX queue có tải cao hơn nhiều queue khác.
- Driver báo ring hoặc queue error.
- Capture tại switch/TAP thấy packet đến nhưng host không giao đủ cho stack.

Counter cụ thể do vendor/driver định nghĩa. Đọc tài liệu NIC và so sánh delta theo thời gian, không chỉ nhìn giá trị tích lũy từ lúc boot.

### 8.3. IRQ imbalance

Nếu nhiều IRQ của NIC dồn vào một CPU, core đó có thể bão hòa trong khi CPU khác rảnh. Kiểm tra `/proc/interrupts`, mapping queue/vector và affinity. Không nên chỉ chia IRQ đều máy móc; cần giữ locality với NIC/NUMA và ứng dụng.

### 8.4. Socket queue hoặc ứng dụng đọc chậm

Nếu NIC và network stack vẫn nhận packet nhưng ứng dụng đọc không kịp, socket receive queue có thể tăng hoặc drop. Với TCP, receiver có thể giảm advertised window; với UDP, datagram có thể bị drop khi queue đầy.

Hướng kiểm tra: tốc độ gọi `recv()`, thời gian xử lý message, độ sâu queue ứng dụng, `SO_RCVBUF`, CPU và các tác vụ blocking. Tăng socket buffer có thể hấp thụ burst nhưng không sửa được tình trạng ứng dụng xử lý chậm kéo dài.

### 8.5. TX bottleneck

Nếu gửi chậm, kiểm tra send queue, qdisc, TX ring, NIC counters, pacing và CPU xử lý packet. TCP throughput có thể bị giới hạn bởi cwnd/rwnd, loss hoặc RTT thay vì NIC. UDP sender có thể bị giới hạn bởi socket buffer, qdisc hoặc NIC queue.

## 9. Công cụ quan sát trên Linux

### 9.1. Interface counters

```bash
ip -s link show dev eth0
```

Lệnh hiển thị số byte, packet, error và drop ở mức interface. Ghi lại hai lần và tính delta trong cùng khoảng thời gian tải. Counter interface không cho biết toàn bộ nguyên nhân; cần kết hợp counter chi tiết của driver.

### 9.2. Counter và cấu hình NIC bằng ethtool

```bash
ethtool -S eth0
ethtool -l eth0
ethtool -x eth0
ethtool -k eth0
ethtool -c eth0
```

Ý nghĩa khái quát:

- `-S`: thống kê chi tiết của driver/NIC, thường gồm counter theo queue.
- `-l`: số channel/queue hiện tại và giới hạn được hỗ trợ.
- `-x`: RSS indirection table và thông tin hash nếu NIC/driver hỗ trợ.
- `-k`: trạng thái offload.
- `-c`: cấu hình interrupt coalescing nếu thiết bị hỗ trợ.

Tên counter, khả năng và cú pháp chi tiết phụ thuộc driver/phiên bản ethtool. Một số thiết bị không hỗ trợ mọi lệnh.

### 9.3. IRQ và softirq

```bash
cat /proc/interrupts
cat /proc/softirqs
```

`/proc/interrupts` cho biết số interrupt theo CPU và thiết bị/vector. `/proc/softirqs` cho biết số lần xử lý softirq theo CPU. Đọc hai lần cách nhau một khoảng đo để xem delta; số tích lũy từ khi boot không thể hiện trực tiếp tốc độ hiện tại.

### 9.4. Theo dõi CPU theo core

```bash
mpstat -P ALL 1
```

Quan sát `%irq`, `%soft`, `%sys`, `%usr` và mức idle theo từng CPU. Nếu một core bão hòa trong khi các core khác rảnh, cần kiểm tra queue/IRQ affinity và flow distribution.

### 9.5. Network softnet và protocol counters

```bash
cat /proc/net/softnet_stat
nstat -az
```

`softnet_stat` chứa counter nội bộ theo CPU; định dạng và ý nghĩa cột phụ thuộc kernel. Một số trường có thể giúp phát hiện packet bị drop hoặc thời điểm xử lý vượt budget, nhưng cần giải mã theo tài liệu kernel đang chạy. `nstat` hiển thị các counter IP/TCP/UDP từ MIB; hãy theo dõi delta và liên hệ với tải thực tế.

### 9.6. Socket và queue

```bash
ss -tinm
ss -u -a -m
```

Các lệnh có thể hiển thị socket, queue memory, RTT, retransmission và thông tin TCP tùy phiên bản. Chúng giúp phân biệt vấn đề ở socket/transport với NIC, nhưng không thay thế counter của driver.

## 10. Công cụ quan sát trên Windows

### 10.1. Adapter counters

PowerShell:

```powershell
Get-NetAdapterStatistics
Get-NetAdapter
```

Các lệnh hiển thị thống kê adapter và trạng thái link. Tên counter và mức chi tiết phụ thuộc driver.

### 10.2. RSS và adapter properties

```powershell
Get-NetAdapterRss
Get-NetAdapterAdvancedProperty
```

`Get-NetAdapterRss` cho biết trạng thái và cấu hình Receive Side Scaling nếu adapter/driver hỗ trợ. Advanced properties có thể liệt kê các tính năng như interrupt moderation, offload hoặc queue settings; không phải mọi adapter đều cung cấp cùng tập thuộc tính.

### 10.3. Performance Monitor và DPC

Performance Monitor có các nhóm counter liên quan đến Network Interface, Processor, Interrupts và DPC. Theo dõi:

- Bytes/sec và Packets/sec của adapter.
- Processor utilization theo core.
- Interrupts/sec và DPCs Queued/sec.
- Thời gian CPU dành cho DPC/interrupt nếu counter có sẵn.
- Output queue length và các counter lỗi/drop.

Nếu DPC/interrupt chiếm nhiều CPU, kiểm tra driver NIC, RSS, interrupt moderation và phân phối queue. Cần so sánh với cùng workload và cùng thời gian đo.

### 10.4. Packet Monitor

Windows Packet Monitor (`pktmon`) có thể thu và theo dõi packet qua các thành phần mạng của hệ thống. Nó hữu ích khi cần biết packet bị drop tại component nào, nhưng cú pháp và khả năng xuất capture phụ thuộc phiên bản Windows. Kiểm tra `pktmon help` trên máy mục tiêu trước khi dùng trong quy trình vận hành.

## 11. Đo lường có kiểm soát

### 11.1. Thiết lập baseline

Trước khi thay đổi RSS, IRQ affinity, ring size hoặc offload, ghi lại:

- Model NIC, driver, firmware, link speed và duplex.
- Kernel/Windows version và driver version.
- Số queue/channel, RSS mapping và IRQ affinity.
- Offload và interrupt moderation hiện tại.
- CPU utilization theo core, IRQ/softirq hoặc DPC.
- Throughput, PPS, latency p50/p95/p99 và packet loss/drop counters.
- Kích thước packet, số flow, chiều truyền và thời gian test.

Nếu không có baseline, khó biết thay đổi cấu hình có cải thiện hay chỉ chuyển điểm nghẽn sang nơi khác.

### 11.2. Dùng iperf3 cho TCP và UDP

Server:

```bash
iperf3 -s
```

Client TCP:

```bash
iperf3 -c 192.0.2.50 -t 30
```

Client UDP với tốc độ mục tiêu được giới hạn trong môi trường kiểm thử:

```bash
iperf3 -c 192.0.2.50 -u -b 100M -l 1200 -t 30
```

Thay địa chỉ và tốc độ bằng giá trị phù hợp với môi trường được phép. UDP test có thể gây mất packet nếu gửi nhanh hơn khả năng mạng/receiver; không chạy tải cao trên mạng sản xuất nếu chưa được phê duyệt.

Thử các kích thước datagram và số flow khác nhau để xem giới hạn nằm ở PPS, throughput hay một flow cụ thể. Đo latency và drop song song, không chỉ xem kết quả Mbit/s.

### 11.3. Phân tích packet capture

Có thể capture bằng:

```bash
sudo tcpdump -ni eth0 -s 0 -w network-load.pcap
```

Trong Wireshark, xem:

- TCP retransmission, duplicate ACK, zero window và RTT.
- UDP packet rate, payload length và datagram loss nếu có sequence ID ở ứng dụng.
- IP fragmentation và ICMP/PMTU signals.
- Packet timing và burst pattern.

Offload có thể làm capture tại host khác với frame trên dây. Khi cần xác minh packet thực tế, capture ở TAP/switch mirror hoặc điểm mạng độc lập với host.

### 11.4. Thay đổi từng biến một

Một quy trình thực nghiệm tốt:

1. Đo baseline với workload cố định.
2. Thay đổi một yếu tố, ví dụ RSS queue mapping hoặc interrupt moderation.
3. Chạy lại cùng workload và cùng thời lượng.
4. So sánh throughput, PPS, latency, CPU theo core và counter drop.
5. Lặp lại để loại trừ biến động ngẫu nhiên.
6. Giữ thay đổi chỉ khi cải thiện chỉ số mục tiêu mà không gây suy giảm đáng kể ở chỉ số khác.

Không thay đồng thời ring size, RSS, IRQ affinity và offload; nếu kết quả đổi, sẽ khó xác định nguyên nhân.

## 12. Hướng xử lý theo loại điểm nghẽn

| Dấu hiệu chính | Giả thuyết cần kiểm tra | Hướng thử nghiệm |
|---|---|---|
| Một core softirq/IRQ cao, core khác rảnh | IRQ/queue imbalance hoặc một flow nóng | Kiểm tra RSS, MSI-X vector, affinity và số flow. |
| RX missed/no-buffer tăng | NIC RX ring hoặc driver không theo kịp burst | Kiểm tra ring, NAPI budget, queue distribution và tốc độ đọc stack. |
| UDP drops tăng, ứng dụng đọc chậm | Socket receive queue hoặc worker queue đầy | Đọc socket nhanh hơn, dùng bounded queue có chính sách, đo `SO_RCVBUF`. |
| Throughput thấp, CPU thấp, retransmission cao | Loss, RTT, cwnd/rwnd hoặc đường truyền | Kiểm tra TCP metrics, packet capture, switch/router và receive window. |
| PPS cao làm CPU tăng mạnh | Chi phí per-packet hoặc thiếu batching/offload | Kiểm tra GRO/TSO/checksum offload, batching và số queue. |
| Latency tăng khi throughput cao | Interrupt moderation, queueing hoặc bufferbloat | Kiểm tra coalescing, qdisc và độ sâu hàng đợi. |
| DPC/interrupt cao trên Windows | Driver/queue/interrupt processing | Kiểm tra RSS, driver, adapter properties và PerfMon. |
| Một flow chậm dù nhiều core rảnh | Flow bị gắn vào một queue/core hoặc giới hạn transport | Kiểm tra RSS hash, cwnd/rwnd, RTT và ứng dụng. |

Không áp dụng các thay đổi theo bảng một cách máy móc. Mỗi dấu hiệu là giả thuyết cần được kiểm tra bằng counter và phép đo lặp lại.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Link 10 Gbit/s nghĩa CPU luôn xử lý đủ 10 Gbit/s | CPU có thể chạm giới hạn PPS, IRQ, memory hoặc network stack trước khi link bão hòa. |
| CPU tổng thể còn rảnh nghĩa không có CPU bottleneck | Một core, IRQ vector hoặc softirq queue có thể bão hòa riêng lẻ. |
| Tăng RX ring luôn tăng throughput | Ring lớn chỉ hấp thụ burst tốt hơn; không sửa được thiếu năng lực xử lý kéo dài và có thể tăng latency. |
| Nhiều queue luôn làm một flow nhanh hơn | RSS thường giữ một flow trên một queue để bảo toàn locality; một flow đơn có thể vẫn giới hạn ở một core. |
| Interrupt càng nhiều càng tốt | Interrupt quá dày tăng overhead; moderation giảm overhead nhưng có thể tăng latency. |
| Tắt offload giúp capture luôn chính xác hơn và hiệu năng tốt hơn | Tắt offload có thể làm CPU tăng; capture tại host vốn có thể thấy packet trước/sau offload. |
| `SO_RCVBUF` tăng sẽ sửa mọi packet drop | Nó chỉ ảnh hưởng socket receive buffer; drop có thể xảy ra ở NIC, driver, softnet, firewall hoặc ứng dụng. |
| Một counter tích lũy cao chứng minh đang có lỗi | Cần xem delta trong khoảng đo và so sánh với workload. |
| Throughput cao đồng nghĩa latency tốt | Queueing có thể giữ throughput cao nhưng làm latency p95/p99 tăng. |
| Packet capture trên host luôn phản ánh chính xác frame trên dây | Offload, capture drop và vị trí capture có thể làm hình ảnh khác thực tế trên dây. |

## 14. Tự kiểm tra

**Tình huống 1:** Hai bài test đạt cùng 1 Gbit/s nhưng bài A dùng packet lớn, bài B dùng packet rất nhỏ. Vì sao CPU của bài B có thể cao hơn?

**Gợi ý:** Bài B tạo PPS cao hơn nhiều, làm tăng số lần xử lý header, descriptor, queue và protocol stack.

**Tình huống 2:** Máy có 16 core nhưng chỉ một core gần 100% softirq khi nhận traffic. Cần kiểm tra gì?

**Gợi ý:** Kiểm tra RX queue, RSS hash/indirection table, MSI-X IRQ mapping, affinity và liệu workload có một flow lớn bị gắn vào một queue hay không.

**Tình huống 3:** `ethtool -S` cho thấy RX missed tăng trong lúc burst, nhưng throughput trung bình vẫn đạt yêu cầu. Có thể kết luận không có vấn đề không?

**Gợi ý:** Không. Drop trong burst có thể gây mất packet và retransmission/latency. Cần xem delta, thời điểm, queue cụ thể và yêu cầu SLA.

**Tình huống 4:** Sau khi tăng interrupt coalescing, throughput tăng nhưng latency p99 xấu đi. Vì sao?

**Gợi ý:** NIC gom thông báo để giảm interrupt overhead, nhưng packet có thể chờ lâu hơn trước khi CPU xử lý. Đây là trade-off throughput/CPU với latency.

**Tình huống 5:** `SO_RCVBUF` đã tăng nhưng UDP packet vẫn drop ở NIC RX counter. Điều gì cần kiểm tra tiếp?

**Gợi ý:** Drop xảy ra trước socket queue; kiểm tra RX ring, queue distribution, IRQ/softirq, driver/NIC và khả năng CPU xử lý packet.

**Tình huống 6:** Capture trên server cho thấy TCP segment lớn hơn MTU Ethernet. Có thể kết luận packet trên dây vượt MTU không?

**Gợi ý:** Chưa thể. TSO/GSO/GRO/LRO có thể làm capture trên host hiển thị đơn vị lớn trước hoặc sau segmentation/coalescing. Cần capture tại điểm mạng độc lập để xác minh frame trên dây.

## Kết luận

Điểm nghẽn xử lý packet có thể nằm ở NIC ring, DMA/memory, interrupt, softirq/NAPI, RSS queue, socket buffer hoặc ứng dụng. Packet nhỏ làm PPS tăng và có thể bão hòa CPU dù bit rate chưa đạt tốc độ link. Hãy đo theo từng core, queue và counter; phân biệt flow control, congestion, NIC drop và queue overflow. RSS, IRQ affinity, interrupt moderation, offload và ring size đều có trade-off, vì vậy chỉ thay đổi từng yếu tố sau khi có baseline. Kết hợp `ethtool`, `/proc`, `mpstat`, `sar`, `ss`, công cụ Windows và packet capture để tìm đúng đoạn bị nghẽn trước khi tối ưu.
