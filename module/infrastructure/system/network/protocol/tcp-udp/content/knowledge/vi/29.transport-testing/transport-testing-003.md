# Kiểm thử băng thông giới hạn và hàng đợi

Một đường truyền có thể đạt tốc độ cao khi chỉ có một luồng dữ liệu, nhưng trở nên chậm hoặc có độ trễ lớn khi nhiều ứng dụng cùng truyền. Nguyên nhân có thể nằm ở giới hạn băng thông, hàng đợi tại bottleneck, cách router xử lý packet hoặc cách TCP/UDP phản ứng khi tải tăng. Muốn chẩn đoán đúng, cần đo cả **throughput** lẫn **latency dưới tải**, đồng thời quan sát queue và bộ đếm drop.

Kiểm thử băng thông giới hạn giúp xác định tốc độ thực tế mà một luồng hoặc nhiều luồng có thể đạt. Kiểm thử hàng đợi giúp biết packet phải chờ bao lâu trước khi được truyền, hàng đợi có bị đầy hay không và cơ chế quản lý queue có giữ độ trễ ở mức hợp lý không. Một đường truyền báo tốc độ cao nhưng queue tích tụ hàng megabyte vẫn có thể khiến cuộc gọi thoại, game hoặc request tương tác bị trễ.

Trong module NETWORK_PROTOCOL_TCP_UDP, bài học này kết nối phép đo TCP/UDP với shaping, policing, queueing delay và bufferbloat. Sau bài học, bạn có thể tạo phép thử có kiểm soát bằng iperf3, giới hạn tốc độ trong lab bằng Linux `tc`, đo RTT khi đường truyền rảnh và khi đang tải, đọc queue counters và phân biệt giới hạn băng thông với vấn đề hàng đợi.

## 1. Các đại lượng cần đo

Trước khi chạy công cụ, hãy thống nhất ý nghĩa của các số liệu:

- **Link rate:** tốc độ danh nghĩa của liên kết, ví dụ 1 Gbit/s Ethernet hoặc tốc độ Wi-Fi được thương lượng. Đây không phải tốc độ dữ liệu ứng dụng chắc chắn đạt được.
- **Throughput:** lượng bit được chuyển qua một điểm đo trong một đơn vị thời gian.
- **Goodput:** lượng dữ liệu hữu ích của ứng dụng, không tính header, retransmission và overhead giao thức.
- **Latency:** thời gian một packet hoặc thao tác cần để đi từ điểm đo này đến điểm đo khác.
- **RTT (Round-Trip Time):** thời gian packet đi đến peer và phản hồi quay về.
- **Jitter:** mức biến động độ trễ giữa các packet hoặc mẫu đo.
- **Packet loss:** tỷ lệ packet bị mất trong phạm vi phép đo.
- **Queue occupancy/backlog:** lượng packet hoặc byte đang chờ được truyền trong queue.
- **Queueing delay:** thời gian packet phải chờ trong queue trước khi được phục vụ.

TCP throughput thường được đo bằng dữ liệu TCP nhận được ở đầu kia. UDP test thường gửi ở một tốc độ mục tiêu đã đặt; kết quả cần xem thêm loss và jitter để biết mạng có chịu được tốc độ đó không. Không nên so sánh hai kết quả nếu thời gian, hướng truyền, kích thước packet hoặc số luồng khác nhau.

### Throughput và goodput

Nếu một luồng TCP truyền 100 Mbit/s ở tầng transport, tốc độ dữ liệu hữu ích của ứng dụng có thể thấp hơn vì TCP/IP/Ethernet header, ACK, retransmission và các overhead khác. Khi đo hiệu năng ứng dụng, hãy phân biệt tốc độ packet trên đường truyền với lượng dữ liệu thực sự được ứng dụng nhận và sử dụng.

## 2. Bottleneck và giới hạn băng thông

Một đường truyền end-to-end thường đi qua nhiều liên kết và thiết bị. Throughput tối đa thường bị giới hạn bởi thành phần có khả năng phục vụ thấp nhất trên đường đi, gọi là **bottleneck**.

~~~text
Client
  |
  | 1 Gbit/s
  v
Switch
  |
  | 1 Gbit/s
  v
Router / WAN bottleneck
  |
  | 100 Mbit/s
  v
Server

Throughput end-to-end không thể vượt khả năng phục vụ của bottleneck 100 Mbit/s
trong điều kiện lý tưởng và khi không có giới hạn khác.
~~~

Throughput thực tế có thể thấp hơn tốc độ bottleneck do:

- Header và overhead giao thức.
- TCP congestion control, RTT và cửa sổ truyền.
- Packet loss, retransmission hoặc ECN.
- CPU, mã hóa VPN/TLS, disk I/O hoặc ứng dụng.
- Giới hạn NIC, Wi-Fi airtime, virtual switch hoặc hypervisor.
- Shaping/policing ở router hoặc nhà cung cấp mạng.

Vì vậy, kết quả iperf3 thấp hơn link rate không tự chứng minh queue đang bị nghẽn. Cần đo RTT, loss, CPU và các bộ đếm queue để tìm giới hạn thực tế.

## 3. Hàng đợi hình thành như thế nào?

Router hoặc host có thể nhận packet nhanh hơn tốc độ interface egress truyền chúng ra ngoài. Packet đến được đưa vào queue và chờ lượt:

~~~text
Packet đến nhanh
       |
       v
 +------------------+
 | Egress queue     |  packet chờ
 | [P1][P2][P3][P4] |
 +------------------+
       |
       | tốc độ phục vụ cố định
       v
 Interface truyền packet ra mạng
~~~

Queue hấp thụ các đợt traffic tăng đột ngột và giúp chia sẻ liên kết giữa nhiều luồng. Nhưng queue quá dài làm packet phải chờ lâu. Nếu queue đầy, packet mới có thể bị drop hoặc được xử lý theo cơ chế quản lý queue khác.

### Queueing delay

Ước lượng đơn giản:

~~~text
Queueing delay (seconds) ≈ queued_bits ÷ service_rate_bits_per_second
~~~

Ví dụ, một queue đang giữ 1 MB dữ liệu và đường truyền phục vụ ở tốc độ 100 Mbit/s:

~~~text
Queueing delay ≈ 1,000,000 bytes × 8 ÷ 100,000,000 bit/s
               ≈ 0.08 seconds
               ≈ 80 ms
~~~

Nếu queue giữ 10 MB ở cùng tốc độ, thời gian chờ ước lượng tăng lên khoảng 800 ms. Đây là thời gian chờ do queue, chưa tính propagation delay, serialization của packet mới hoặc xử lý ở endpoint.

Queue có thể đo theo byte, packet hoặc thời gian. Cùng một số packet nhưng packet size khác nhau sẽ tạo lượng dữ liệu và thời gian chờ khác nhau.

## 4. BDP và kích thước queue

Bandwidth–Delay Product (BDP) ước lượng lượng dữ liệu có thể nằm trên đường truyền trong một RTT:

~~~text
BDP (bytes) = bottleneck_bandwidth (bits/s) × RTT (s) ÷ 8
~~~

Ví dụ, bottleneck 100 Mbit/s và RTT 40 ms:

~~~text
BDP = 100,000,000 × 0.040 ÷ 8
    = 500,000 bytes
    = 500 KB
~~~

BDP không phải kích thước queue bắt buộc. Nó giúp hiểu lượng dữ liệu cần outstanding để giữ đường truyền bận. Queue lớn hơn nhiều BDP có thể cho phép một lượng dữ liệu chờ rất lớn, làm tăng latency khi tải kéo dài. Queue quá nhỏ lại có thể drop packet khi traffic burst hoặc khi nhiều luồng đồng thời.

Mục tiêu không phải loại bỏ mọi queue. Mục tiêu là giữ đủ queue để hấp thụ burst và duy trì hiệu suất, đồng thời tránh để queueing delay tăng không kiểm soát.

## 5. FIFO, tail drop và quản lý queue chủ động

### FIFO

FIFO (First In, First Out) phục vụ packet theo thứ tự đến. Nó dễ hiểu và đơn giản, nhưng không phân biệt flow tương tác với flow bulk transfer. Một luồng lớn có thể chiếm phần lớn queue và làm các packet nhỏ khác phải chờ phía sau.

### Tail drop

Với tail drop, khi queue đạt giới hạn, packet mới đến bị drop. TCP thường nhận biết mất packet qua retransmission/duplicate ACK hoặc tín hiệu liên quan rồi giảm tốc độ theo congestion control. UDP thuần không tự giảm tốc độ khi packet bị drop; ứng dụng cần có cơ chế điều chỉnh nếu cần.

Tail drop dễ triển khai nhưng có thể tạo hiện tượng nhiều luồng TCP cùng mất packet quanh một thời điểm (global synchronization), và queue có thể duy trì độ trễ cao cho đến khi đầy.

### Active Queue Management (AQM)

AQM cố gắng phát hiện queue đang tích tụ trước khi queue đầy và chủ động drop hoặc mark packet để báo congestion. Một số thuật toán:

- **RED (Random Early Detection):** dùng mức queue trung bình và xác suất để drop/mark sớm trước khi queue đầy.
- **CoDel:** quan sát thời gian packet nằm trong queue (sojourn time), điều chỉnh drop/mark khi delay duy trì quá lâu.
- **PIE:** điều chỉnh xác suất drop/mark dựa trên ước lượng queueing delay.

Nếu ECN được bật và các endpoint hỗ trợ, AQM có thể mark thay vì drop trong các trường hợp phù hợp. Việc sử dụng ECN phụ thuộc cấu hình và khả năng của đường truyền.

### Fair queuing

Fair queuing chia traffic thành các queue theo flow hoặc lớp để một flow lớn khó chiếm toàn bộ hàng đợi của flow khác. Một số cơ chế kết hợp fairness và AQM:

- **FQ-CoDel:** phân loại flow vào nhiều queue, áp dụng CoDel để kiểm soát delay và phục vụ công bằng hơn.
- **CAKE:** qdisc có shaping, AQM và flow isolation, thường dùng trên router gia đình hoặc gateway cần kiểm soát bufferbloat.

Các qdisc này không tăng tốc độ vật lý của đường truyền. Chúng cải thiện cách chia sẻ bottleneck và kiểm soát độ trễ khi có tải.

## 6. Shaping và policing khác nhau thế nào?

Hai cách phổ biến để giới hạn tốc độ:

**Traffic shaping** giữ packet trong queue nếu tốc độ đến vượt tốc độ cho phép, rồi phát packet theo rate đã cấu hình. Shaping làm traffic chậm lại có chủ đích và tạo queue ở nơi thực hiện shaping.

**Traffic policing** đo rate và xử lý packet vượt ngưỡng bằng cách drop hoặc mark theo policy. Policing thường không giữ packet trong queue để chờ token; nó giới hạn traffic bằng cách loại hoặc đánh dấu packet vượt mức.

| Thuộc tính | Shaping | Policing |
|---|---|---|
| Khi traffic vượt rate | Xếp packet vào queue và phát sau | Thường drop hoặc mark packet vượt |
| Tạo queue | Có | Không phải cơ chế chính |
| Tác động thường thấy | Tăng queueing delay nếu queue tích tụ | Tăng packet loss/mark khi vượt ngưỡng |
| Vị trí thường gặp | Egress | Ingress hoặc egress tùy thiết bị |
| Mục đích | Làm phẳng burst và giới hạn tốc độ phát | Thực thi giới hạn lưu lượng |

### Token bucket

Shaper hoặc policer thường dùng mô hình token bucket:

- Token được tích lũy theo tốc độ cấu hình.
- Bucket có dung lượng tối đa, quyết định burst có thể cho phép.
- Packet cần đủ token để được gửi theo policy.
- Với shaper, packet có thể chờ khi chưa đủ token.
- Với policer, packet vượt mức có thể bị drop hoặc mark.

Hai tham số quan trọng:

- **Rate:** tốc độ trung bình cho phép, ví dụ 20 Mbit/s.
- **Burst:** lượng dữ liệu có thể gửi trong một đợt trước khi phải chờ token tích lũy.

Burst quá nhỏ có thể làm giới hạn tốc độ không ổn định do timer/packet granularity; burst quá lớn cho phép các đợt traffic ngắn vượt tốc độ tức thời mong muốn.

## 7. Tạo giới hạn băng thông trong lab bằng Linux tc

Linux `tc` (traffic control) cấu hình qdisc, class và filter để kiểm soát packet ở interface. Qdisc gắn tại egress của interface là nơi packet được xếp hàng trước khi truyền ra ngoài.

Trước hết, xem interface và qdisc hiện tại:

~~~bash
ip -br link
tc qdisc show dev veth-a
tc -s qdisc show dev veth-a
~~~

Trong ví dụ, `veth-a` là interface giả định trong một lab cô lập. Thay bằng interface lab của bạn. Không áp dụng lệnh thay root qdisc lên interface production nếu chưa đánh giá policy đang chạy, vì thao tác này có thể thay thế cấu hình queue hiện tại.

### Giới hạn egress bằng TBF

Token Bucket Filter (TBF) là shaper đơn giản:

~~~bash
sudo tc qdisc replace dev veth-a root tbf rate 20mbit burst 64kb latency 50ms
~~~

Ý nghĩa:

- `rate 20mbit`: giới hạn tốc độ phát trung bình xấp xỉ 20 Mbit/s.
- `burst 64kb`: dung lượng token bucket, tính theo byte với hậu tố `kb`.
- `latency 50ms`: mục tiêu giới hạn thời gian packet có thể chờ trong queue; kernel dùng giá trị này để tính giới hạn queue.
- `root`: gắn qdisc ở gốc egress của interface.

TBF làm chậm packet bằng cách giữ chúng trong queue khi chưa đủ token. Nó giới hạn chiều egress của `veth-a`; muốn giới hạn chiều ngược lại cần cấu hình ở egress của interface phía bên kia.

Xem thống kê:

~~~bash
sudo tc -s qdisc show dev veth-a
~~~

Kết quả có thể hiển thị bytes, packets, drops, overlimits, backlog và các bộ đếm khác. `overlimits` thường cho biết packet gặp giới hạn token/rate của qdisc; nó không đồng nghĩa mọi packet đó đều bị drop. `backlog` cho biết dữ liệu đang chờ trong queue tại thời điểm đọc.

### Tạo độ trễ và loss trong lab bằng netem

`netem` mô phỏng delay, jitter, loss và một số đặc tính mạng khác:

~~~bash
sudo tc qdisc replace dev veth-a root netem delay 20ms 5ms distribution normal loss 0.1%
~~~

Ví dụ này thêm độ trễ khoảng 20 ms với biến động 5 ms theo phân bố normal và loss giả lập 0,1% ở egress `veth-a`. Nếu áp dụng cùng độ trễ lên cả hai chiều, RTT tăng thêm xấp xỉ tổng delay hai chiều; chỉ cấu hình một chiều thì RTT tăng ít hơn.

Lệnh `replace ... root netem` thay root qdisc hiện tại trên interface, nên trong ví dụ này nó thay TBF nếu đã cấu hình TBF trước đó. Muốn kết hợp nhiều qdisc cần xây hierarchy/class phù hợp; không giả định hai lệnh root có thể cùng tồn tại độc lập.

### Quan sát và gỡ cấu hình lab

~~~bash
# Xem qdisc và counters
sudo tc -s qdisc show dev veth-a

# Xóa root qdisc trên interface lab
sudo tc qdisc del dev veth-a root
~~~

Chỉ xóa qdisc trên interface thử nghiệm do bạn quản lý. Nếu interface có policy sẵn, hãy lưu cấu hình và hiểu tác động trước khi thay đổi.

## 8. Đo throughput TCP bằng iperf3

iperf3 tạo traffic kiểm thử giữa hai endpoint. Nó hữu ích để đo TCP throughput mà không phụ thuộc vào disk hoặc logic của ứng dụng nghiệp vụ.

Trên máy nhận:

~~~bash
iperf3 -s
~~~

Trên máy gửi, chạy một TCP stream trong 30 giây:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -P 1
~~~

Đo chiều ngược lại:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -P 1 -R
~~~

So sánh một stream với nhiều stream:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -P 4
~~~

Lưu kết quả dạng JSON:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -P 1 -J > tcp-result.json
~~~

`-P 4` tạo bốn luồng song song. Tổng throughput có thể tăng nếu một luồng bị giới hạn bởi congestion control, RTT hoặc CPU, nhưng nhiều luồng cũng có thể làm tăng tải và cạnh tranh công bằng với traffic khác. Hãy báo cáo rõ số luồng; đừng dùng kết quả nhiều luồng để kết luận hiệu năng của một TCP connection.

TCP tự điều chỉnh congestion window theo phản hồi mạng. Vì vậy, TCP test đo hiệu năng của TCP trong điều kiện đó, không phải phép đo raw link capacity độc lập với congestion control.

## 9. Đo UDP ở tốc độ mục tiêu

UDP test cho phép đặt tốc độ gửi mục tiêu bằng `-b`. Điều này hữu ích để tìm mức tải mà loss hoặc jitter bắt đầu tăng:

~~~bash
iperf3 -c 192.0.2.20 -u -b 10M -l 1200 -t 30 --get-server-output
~~~

Trong ví dụ:

- `-u`: dùng UDP.
- `-b 10M`: đặt tốc độ gửi mục tiêu 10 Mbit/s.
- `-l 1200`: đặt kích thước buffer/datagram của phép thử là 1200 byte.
- `-t 30`: chạy 30 giây.
- `--get-server-output`: yêu cầu hiển thị kết quả phía server nếu phiên bản hỗ trợ.

Tăng tốc độ từng bước, ví dụ 10 Mbit/s, 20 Mbit/s, 30 Mbit/s, rồi quan sát loss và jitter. Dừng tăng khi loss vượt ngưỡng mục tiêu hoặc khi phép thử bắt đầu ảnh hưởng traffic khác.

Đo chiều ngược lại bằng `-R`:

~~~bash
iperf3 -c 192.0.2.20 -u -b 10M -l 1200 -t 30 -R --get-server-output
~~~

UDP sender không tự giảm tốc độ chỉ vì mạng bị congestion. Nếu đặt tốc độ cao hơn khả năng phục vụ, queue có thể đầy và packet bị drop. Đây là lý do UDP test cần đặt rate rõ ràng, theo dõi loss và chỉ thực hiện trong phạm vi đã kiểm soát.

## 10. Đo latency khi đường truyền rảnh và khi có tải

Chỉ đo throughput không cho biết người dùng có bị tăng độ trễ hay không. Để phát hiện queueing delay, hãy đo RTT ở hai trạng thái:

1. **Idle latency:** đo RTT khi không có traffic kiểm thử.
2. **Loaded latency:** đo RTT đồng thời với một phép thử throughput.

Trên Linux, có thể chạy ping ở một terminal:

~~~bash
ping -i 0.2 192.0.2.20
~~~

Ở terminal khác, chạy iperf3 TCP hoặc UDP. So sánh RTT khi tải với baseline. Nếu RTT tăng mạnh trong lúc throughput gần chạm giới hạn, queue ở bottleneck có thể đang tích tụ.

Ví dụ:

| Trạng thái | RTT p50 | RTT p95 |
|---|---:|---:|
| Không tải | 18 ms | 22 ms |
| TCP tải cao | 20 ms | 180 ms |
| UDP gần giới hạn | 19 ms | 240 ms |

Số liệu trên chỉ minh họa. RTT tăng thêm khi tải có thể đến từ queueing delay, nhưng cũng cần kiểm tra CPU, Wi-Fi airtime, scheduling và các thiết bị trung gian. Dùng nhiều mẫu và percentile thay vì chỉ nhìn một giá trị ping.

### Bufferbloat

**Bufferbloat** là tình trạng buffer quá lớn hoặc quản lý queue kém khiến packet chờ rất lâu khi liên kết bận. Throughput vẫn có thể cao, nhưng latency tăng đáng kể, làm ứng dụng tương tác chậm.

Ví dụ một router giữ nhiều MB packet trong queue trước một WAN 100 Mbit/s. File transfer có thể đạt gần tốc độ tối đa, nhưng DNS, voice hoặc game phải xếp sau dữ liệu bulk và chờ hàng trăm millisecond.

AQM và fair queuing như FQ-CoDel hoặc CAKE có thể giảm queueing delay và cải thiện chia sẻ giữa các flow. Shaping hơi thấp hơn tốc độ bottleneck thực tế cũng có thể chuyển queue từ thiết bị ISP khó kiểm soát về router do bạn quản lý, nơi có thể áp dụng AQM.

## 11. Đọc queue và interface counters

Trên Linux, bắt đầu bằng:

~~~bash
# Queue discipline và thống kê
tc -s qdisc show dev eth0

# Thống kê interface, bytes, packets, errors và drops
ip -s link show dev eth0

# Thông tin TCP socket và congestion
ss -tin
~~~

Nếu NIC hỗ trợ, có thể xem driver counters:

~~~bash
ethtool -S eth0
~~~

Các chỉ số cần chú ý:

- **backlog:** số byte/packet đang chờ trong qdisc.
- **drops:** packet bị drop tại qdisc.
- **overlimits:** số lần qdisc gặp giới hạn cấu hình; ý nghĩa phụ thuộc qdisc.
- **requeues:** packet được đưa lại vào queue theo cơ chế của qdisc/driver.
- **interface drops/errors:** packet drop hoặc lỗi tại interface/driver.
- **TCP retransmissions:** có thể chỉ ra loss, reordering hoặc vấn đề đường truyền; cần đối chiếu capture.
- **RTT/cwnd/delivery rate:** giúp xem TCP có bị giới hạn bởi congestion control hay không.

Một bộ đếm tăng không tự xác định nguyên nhân. Hãy chụp số liệu trước và sau phép thử, tính delta trong cùng khoảng thời gian và so sánh với packet capture.

## 12. Cách đọc kết quả: băng thông hay queue?

| Quan sát | Diễn giải có thể | Bước tiếp theo |
|---|---|---|
| Throughput thấp, RTT idle đã cao | Có thể là giới hạn cửa sổ/RTT, route hoặc bottleneck | Tính BDP, xem TCP window và route |
| Throughput chạm mức cố định, loaded RTT tăng mạnh | Shaping hoặc queue bottleneck có thể đang giới hạn | Xem qdisc, backlog và AQM |
| UDP loss tăng khi rate vượt ngưỡng | Tốc độ gửi vượt khả năng phục vụ hoặc queue đầy | Giảm rate, xem drops và điểm bottleneck |
| TCP throughput thấp, retransmission tăng | Loss, congestion hoặc lỗi đường truyền | Xem sequence/ACK, interface drops và qdisc |
| Throughput tốt nhưng ping khi tải tăng rất nhiều | Bufferbloat hoặc queue ưu tiên không phù hợp | Xem queue delay, shaping và AQM |
| Một chiều tốt, chiều kia kém | Bottleneck hoặc policy bất đối xứng | Đo `-R`, xem qdisc cả hai egress |
| iperf3 tốt nhưng ứng dụng chậm | Disk, CPU, TLS, request pattern hoặc app bottleneck | Đo end-to-end và profiling ứng dụng |

Kết quả tốt cần có cả throughput, latency và loss. Không nên tối ưu một chỉ số bằng cách làm hỏng các chỉ số còn lại.

## 13. Quy trình kiểm thử có kiểm soát

Một quy trình có thể tái lập:

1. **Chọn hai endpoint:** xác nhận CPU, NIC, route và phiên bản iperf3 ở cả hai phía.
2. **Ghi cấu hình đường truyền:** interface, MTU, qdisc, rate limit, VPN và Wi-Fi nếu có.
3. **Đo baseline:** ping/RTT khi idle, packet loss và throughput không tải.
4. **Đo TCP một stream:** chạy 30–60 giây, thử cả hai chiều.
5. **Đo TCP nhiều stream:** chỉ dùng để so sánh fairness hoặc khả năng tận dụng link; ghi rõ số stream.
6. **Đo UDP theo rate:** bắt đầu thấp, tăng từng bước, theo dõi loss/jitter ở receiver.
7. **Đo loaded latency:** chạy ping trong khi iperf3 đang tạo tải.
8. **Đọc queue counters:** chụp `tc -s qdisc`, `ip -s link` trước và sau phép thử.
9. **Lặp lại:** giữ nguyên thời gian, packet size, số stream và chiều truyền để so sánh.
10. **Thay một biến mỗi lần:** rate, qdisc, queue limit hoặc số stream; không đổi tất cả cùng lúc.

Kiểm thử trên mạng đang phục vụ người dùng có thể chiếm băng thông và làm tăng độ trễ cho traffic thật. Ưu tiên lab, VLAN hoặc khung thời gian đã được điều phối; dùng rate và thời lượng giới hạn, đồng thời dừng khi thấy ảnh hưởng ngoài dự kiến.

## 14. Ví dụ thực hành: mô phỏng bottleneck 20 Mbit/s

Giả sử có hai network namespace nối bằng một cặp veth trong lab. `veth-a` là egress phía sender. Gắn TBF để giới hạn chiều gửi:

~~~bash
sudo tc qdisc replace dev veth-a root tbf rate 20mbit burst 64kb latency 50ms
~~~

Trên receiver, chạy iperf3 server:

~~~bash
iperf3 -s
~~~

Trên sender, đo TCP:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -P 1
~~~

Sau đó đo UDP với rate thấp hơn giới hạn:

~~~bash
iperf3 -c 192.0.2.20 -u -b 15M -l 1200 -t 30 --get-server-output
~~~

Thử lại với rate gần hoặc cao hơn giới hạn, chẳng hạn 25 Mbit/s, rồi quan sát loss và queue counters. Không giả định receiver sẽ nhận đủ 25 Mbit/s khi egress shaper chỉ cho phép khoảng 20 Mbit/s.

Trong lúc chạy tải, đo ping tới receiver và xem `tc -s qdisc show dev veth-a`. Nếu backlog/drops tăng và RTT tăng, có bằng chứng queue đang tác động lên latency. Hãy thử một qdisc khác trong lab, chẳng hạn FQ-CoDel:

~~~bash
sudo tc qdisc replace dev veth-a root fq_codel
sudo tc -s qdisc show dev veth-a
~~~

Lưu ý: lệnh thay root qdisc bằng FQ-CoDel sẽ bỏ TBF rate limit trước đó. Nếu muốn vừa shaping vừa AQM, cần cấu hình hierarchy phù hợp (ví dụ shaper cha và qdisc con), hoặc dùng một qdisc tích hợp như CAKE nếu kernel hỗ trợ. Không so sánh hai lần thử nếu điều kiện rate limit khác nhau.

## 15. Vì sao phải thử cả hai chiều?

Đường truyền có thể bất đối xứng:

- Download bị giới hạn ở WAN ingress trong khi upload có rate khác.
- Router có shaping trên một egress nhưng không có trên egress còn lại.
- Route đi và về khác nhau.
- Wi-Fi client có airtime hoặc signal quality khác nhau theo chiều.
- Server và client có CPU/NIC khác nhau.

Với iperf3, `-R` đảo chiều gửi. Kết hợp với ping và qdisc counters ở cả hai endpoint để xác định bottleneck nằm ở đâu. Một phép đo chỉ từ A đến B không mô tả đầy đủ hiệu năng B đến A.

## 16. Những lỗi thường làm phép thử sai lệch

- **Dùng link rate làm throughput kỳ vọng:** overhead và bottleneck làm goodput thấp hơn tốc độ danh nghĩa.
- **Không ghi số stream:** một stream và nhiều stream có thể cho kết quả rất khác.
- **Đo UDP mà không đặt `-b`:** tốc độ mặc định của công cụ có thể không đại diện workload mong muốn.
- **Không xem receiver report:** UDP loss/jitter cần đọc ở phía nhận.
- **Chỉ đo ping khi idle:** không phát hiện được queueing delay dưới tải.
- **Chỉ đo một chiều:** bỏ sót bottleneck hoặc policy bất đối xứng.
- **Chạy disk benchmark cùng lúc:** disk có thể là bottleneck thay cho network; iperf3 tránh phần lớn phụ thuộc disk của file transfer.
- **CPU endpoint bị bão hòa:** mã hóa, copy packet hoặc xử lý user space có thể giới hạn throughput.
- **Queue counters không được chụp theo delta:** số tích lũy từ trước không cho biết riêng phép thử hiện tại.
- **Đặt rate test cao tùy ý:** có thể làm ảnh hưởng traffic khác và tạo kết quả không hữu ích.
- **Thay qdisc trên interface đang hoạt động:** có thể ghi đè policy shaping/QoS hiện tại.
- **Nhầm overlimits với drops:** qdisc có thể trì hoãn packet do rate limit mà không drop packet.

## 17. Những nhầm lẫn thường gặp

- **Throughput cao không có nghĩa latency tốt.** Queue có thể giữ throughput nhưng làm RTT tăng mạnh.
- **Queue không phải lúc nào cũng xấu.** Queue hấp thụ burst; vấn đề là queue quá dài hoặc quản lý kém.
- **Shaping và policing không giống nhau.** Shaping xếp hàng và trì hoãn; policing thường drop/mark traffic vượt rate.
- **TBF giới hạn egress của interface được cấu hình.** Muốn giới hạn chiều ngược lại phải kiểm tra egress tương ứng.
- **UDP không tự giảm tốc độ khi congestion.** Cần đặt rate và quan sát loss/jitter.
- **`overlimits` không đồng nghĩa packet bị drop.** Xem riêng drops và backlog.
- **FQ-CoDel không tăng link capacity.** Nó cải thiện fairness và kiểm soát queueing delay.
- **Ping khi tải đo ảnh hưởng end-to-end.** Nó không tự xác định queue nằm ở router, NIC, Wi-Fi hay endpoint.
- **Một lần iperf3 không đại diện mọi workload.** Cần thử hướng, số stream và packet/rate phù hợp.
- **Thay root qdisc có thể thay cấu hình đang tồn tại.** Chỉ thực hiện trong lab hoặc sau khi hiểu policy hiện tại.

## Tự kiểm tra

1. Bottleneck 100 Mbit/s có queue giữ 1 MB dữ liệu. Queueing delay ước lượng là bao nhiêu?
2. Shaping và policing khác nhau thế nào khi traffic vượt rate?
3. Vì sao nên đo RTT cả khi idle và khi iperf3 đang chạy?
4. iperf3 TCP với `-P 4` cho throughput cao hơn `-P 1`. Điều đó chứng minh điều gì và không chứng minh điều gì?
5. UDP test đặt `-b 30M` trong khi shaper giới hạn 20 Mbit/s. Kết quả nào cần theo dõi?
6. Trong `tc -s qdisc`, `overlimits` tăng nhưng `drops` không tăng có thể có nghĩa gì?
7. Vì sao phải thử cả hai chiều truyền?
8. Tại sao không nên thay root qdisc trên interface production chỉ để thử một lệnh?

**Gợi ý trả lời:** (1) 1.000.000 × 8 ÷ 100.000.000 = 0,08 giây, tức khoảng 80 ms. (2) Shaping giữ packet trong queue để phát sau; policing thường drop hoặc mark packet vượt rate. (3) Chênh lệch loaded RTT so với baseline cho thấy tác động của queue và tải lên độ trễ. (4) Có thể một stream bị giới hạn bởi congestion control, RTT hoặc CPU; nhiều stream tận dụng link tốt hơn, nhưng không chứng minh một connection đơn đã đạt tốc độ đó hoặc mọi ứng dụng sẽ có cùng kết quả. (5) UDP loss, jitter, receiver bitrate, qdisc backlog và drops. (6) Qdisc gặp giới hạn token/rate và trì hoãn packet trong queue mà chưa cần drop. (7) Bottleneck, shaping và route có thể bất đối xứng. (8) Lệnh thay root qdisc có thể ghi đè QoS/shaping hiện tại và ảnh hưởng traffic thật.
