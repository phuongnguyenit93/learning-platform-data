# Phân biệt dung lượng liên kết, thông lượng truyền và dữ liệu ứng dụng hữu ích

Một máy chủ có card mạng hiển thị **1 Gbit/s**, nhưng phép đo `iperf3` chỉ đạt 720 Mbit/s; ứng dụng HTTPS tải một file 1 GiB trong khoảng 16 giây, tương đương gần 537 Mbit/s nếu tính theo nội dung file. Ba con số này không nhất thiết mâu thuẫn. Chúng có thể mô tả **ba tầng quan sát khác nhau**: khả năng truyền dữ liệu của một liên kết, tốc độ dữ liệu đi qua một điểm đo, và tốc độ chuyển giao nội dung thực sự có ích cho ứng dụng.

Sai lầm thường gặp là thấy card mạng thương lượng 1 Gbit/s rồi kết luận dịch vụ phải tải được 125 MB/s, hoặc thấy `iperf3` đạt gần 1 Gbit/s rồi khẳng định API không thể chậm do mạng. Thực tế có Ethernet/TCP/TLS/HTTP overhead, chia sẻ băng thông, RTT, cửa sổ TCP, packet loss/retransmission, policy QoS, proxy, tốc độ disk, nén, cache và thiết kế request/response.

Bài thuộc chương **Hiệu năng mạng** của module `NETWORK_TROUBLESHOOTING`. Theo định hướng của module, chúng ta rèn quy trình chẩn đoán từ triệu chứng và phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS và HTTP; dùng phép đo, packet capture và log để kiểm chứng giả thuyết thay vì điều chỉnh cấu hình mạng theo phỏng đoán. Bài tập trung làm rõ **dung lượng liên kết**, **thông lượng truyền** và **dữ liệu ứng dụng hữu ích (goodput)**, đồng thời hướng dẫn cách so sánh các số đo mà không trộn đơn vị, tầng giao thức hoặc cửa sổ thời gian.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa và phân biệt link capacity/line rate, throughput, goodput, offered load và utilization.
2. Đổi đúng bit/s, byte/s, Mbps, MB/s, MiB/s và thời gian truyền, ghi rõ hệ thập phân/nhị phân.
3. Phân tích overhead Ethernet/IP/TCP/TLS/HTTP, ACK, retransmission và cơ chế nén/cache.
4. Nhận ra rằng **độ dài file**, **bytes tải qua mạng** và **bytes hữu ích cho nghiệp vụ** đôi khi khác nhau.
5. Chọn điểm đo (NIC, IP/TCP, socket, proxy, API hoặc client) và hướng truyền phù hợp với câu hỏi.
6. Đọc kết quả `ethtool`, `ip -s link`, `ss -ti`, `iperf3`, `curl -w`, log và packet capture mà không trộn counters.
7. Phân biệt giới hạn do liên kết/duplex/Wi-Fi, policing/shaping, loss, RTT/cwnd, CPU, disk, proxy và app.
8. Tính và báo cáo goodput chính xác theo dữ liệu **đã giao hoàn chỉnh, không đếm trùng**, có yêu cầu tính toàn vẹn.
9. Thiết kế phép thử có đối chứng theo hai chiều upload/download, độ dài request, nguồn/đích, SLO và giờ tải.
10. Viết kết luận có ranh giới bằng chứng, tránh sửa MTU/QoS/TCP parameters chỉ vì một con số thấp.

> **Địa chỉ và điều kiện ví dụ:** các IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` dùng trong tài liệu; không phải endpoint kiểm thử. Các lệnh tạo traffic như `iperf3`, upload/download file lớn cần hai bên cấp phép và giới hạn thời lượng/tốc độ/dung lượng. Không chạy stress test trên production, không thay QoS, TCP buffer, firewall hay MTU khi chưa có bằng chứng và quy trình phê duyệt.

---

## 2. Ba khái niệm: capacity, throughput và goodput

### 2.1. Dung lượng liên kết (link capacity, line rate)

**Dung lượng liên kết** là tốc độ truyền danh định hoặc khả năng truyền tối đa tại một lớp/điểm xác định của liên kết, thường tính **bit/s**. Ví dụ Ethernet 1 Gbit/s cho một chiều truyền theo chuẩn vật lý/link phù hợp và điều kiện thương lượng.

Nó **không** đồng nghĩa với tốc độ file mà ứng dụng nhận được. Header, framing, inter-frame gap, truyền lại, giao thức, chia sẻ tài nguyên và bottleneck khác có thể làm thông lượng hữu ích thấp hơn.

Một đường có nhiều chặng:

```text
Client NIC 1 Gbit/s
     |
     v
Switch uplink 10 Gbit/s
     |
     v
WAN service provisioned 200 Mbit/s
     |
     v
VPN gateway 1 Gbit/s interface
     |
     v
Server NIC 10 Gbit/s
```

Từ các con số này, không thể kết luận flow client→server có capacity end-to-end 1 Gbit/s. **WAN service 200 Mbit/s** có thể là nút thắt; VPN encryption CPU hoặc policy còn thấp hơn. Với nhiều flow cùng tranh chấp, mỗi flow chỉ được phần tài nguyên nhất định.

**Phải nêu “dung lượng của cái gì”**: Ethernet PHY rate, Wi-Fi PHY negotiated rate, WAN committed information rate (CIR), traffic shaper rate, cổng switch, cloud instance bandwidth allowance, hay tốc độ danh định sản phẩm.

### 2.2. Thông lượng (throughput)

**Thông lượng** là **lượng dữ liệu được truyền/nhận tại một điểm quan sát trong một khoảng thời gian**, với quy định rõ byte nào được đếm. Nó có thể đo tại L1/L2, IP, TCP, TLS, HTTP hoặc ở bộ thu.

Công thức tổng quát:

\[
R = \frac{B_{\text{measured}}\times 8}{T}
\]

Với \(B\) là số byte đo được theo định nghĩa, \(T\) là số giây. Kết quả bit/s.

Các ví dụ đều gọi là “throughput” nhưng không giống nhau:

- NIC transmit bytes/second trên interface, gồm traffic của nhiều ứng dụng.
- Router throughput cho các IP packets đã chuyển tiếp.
- TCP sender/receiver throughput của một luồng test.
- TLS encrypted payload transmitted bytes/s.
- HTTP response body bytes/s ở client.

Nếu không ghi **điểm đo, tầng byte, hướng, thời gian**, một số “throughput 700 Mbps” thiếu ngữ cảnh để chẩn đoán.

### 2.3. Dữ liệu ứng dụng hữu ích (goodput)

**Goodput** ở tầng ứng dụng là **tốc độ dữ liệu hữu ích, không đếm lại dữ liệu trùng/retransmission, đã được phía nhận hoàn tất theo tiêu chí ứng dụng** trong khoảng đo.

Ví dụ server gửi file 100 MiB, client nhận đủ file và SHA-256 khớp trong 8 giây:

\[
G_{\text{file}} =
\frac{100\times2^{20}\times8}{8}
= 104{,}857{,}600\ \text{bit/s}
\approx 104.86\ \text{Mbit/s}
\]

Đó là goodput của **file bytes** được xác nhận, nếu không tính thêm HTTP headers, TCP ACK/retransmits, TLS records.

Với một API nghiệp vụ, còn có thể chọn **semantic goodput** như số record hợp lệ, số object được lưu bền hoặc số request hoàn thành/giây. Những đơn vị này khác bit/s; không nên gọi 500 requests/s là “500 Mbps”.

### 2.4. Định nghĩa điểm đo và mẫu số rất quan trọng

Ví dụ cùng giao dịch:

```text
Link 1 Gb/s  --(Ethernet frames)--> Router
                   |
                   +-- IP datagrams incl. headers/retransmissions
                   |
                   +-- TCP unique bytes delivered
                   |
                   +-- TLS decrypted payload
                   |
                   +-- HTTP body delivered
                   |
                   +-- Valid business object committed by app
```

Thông thường, khi đo các bytes trên cùng một đường, cùng hướng và cùng cửa sổ, số byte ở tầng cao sẽ ít hơn ở tầng thấp do overhead và retransmission. Nhưng có **ngoại lệ do biến đổi nội dung**: nén có thể làm nội dung giải nén ở client lớn hơn số bytes qua mạng; cache có thể làm app đọc object mà **không hề truyền toàn bộ object qua WAN lúc đó**. Vì vậy mọi phép so phải ghi rõ **đơn vị, representation và ranh giới**.

## 3. Bảng so sánh nhanh

| Thuật ngữ | Câu hỏi trả lời | Đơn vị thường gặp | Không tự chứng minh |
|---|---|---|---|
| Link capacity | Liên kết có khả năng truyền bao nhiêu? | Mb/s, Gb/s | App có thể dùng hết |
| Provisioned WAN/CIR | Nhà mạng/chính sách cam kết bao nhiêu ở một lớp? | Mb/s | Mọi packet luôn được bảo đảm |
| Offered load | Sender muốn đẩy bao nhiêu traffic? | bit/s, pps | Receiver đã nhận tương ứng |
| Utilization | Đang dùng bao nhiêu phần trăm capacity định nghĩa? | % | Phần dùng là dữ liệu hữu ích |
| L2/L3 throughput | Có bao nhiêu bytes/packets qua interface/hop? | bit/s, pps | Ứng dụng nhận đủ body |
| TCP throughput | Flow truyền/nhận bao nhiêu data theo định nghĩa tool? | bit/s | TLS, HTTP, file hash đều OK |
| HTTP body rate | Có bao nhiêu response/request body được client/server xử lý? | byte/s, bit/s | Object đã commit thành công |
| Application goodput | Có bao nhiêu dữ liệu duy nhất, hợp lệ, hữu ích nhận được? | bit/s hoặc bytes/s | User latency tốt, business logic OK mọi trường hợp |
| Request rate | Bao nhiêu giao dịch theo đơn vị thời gian? | req/s, TPS | Mỗi request có cùng size hoặc payload throughput lớn |
| Latency | Một thao tác mất bao lâu? | ms, s | Đường có throughput thấp hay cao |

**Chẩn đoán tốt không chọn “số lớn nhất” mà chọn “số đo đúng với câu hỏi”.**

## 4. Đơn vị: b, B, Mb, MB, MiB

Sai một chữ hoa có thể làm kết luận chênh **8 lần**.

| Ký hiệu | Nghĩa | Quy đổi |
|---|---|---|
| b | bit | 8 bit = 1 byte |
| B | byte | 1 byte = 8 bit |
| kb/s | kilobit/s thập phân | 1.000 bit/s |
| Mb/s hoặc Mbit/s | megabit/s thập phân | 1.000.000 bit/s |
| Gb/s | gigabit/s thập phân | 1.000.000.000 bit/s |
| MB/s | megabyte/s thập phân | 1.000.000 byte/s |
| MiB/s | mebibyte/s nhị phân | 1.048.576 byte/s |
| GiB | gibibyte | 1.073.741.824 byte |
| pps | packets/s | Không có quy đổi cố định sang bit/s nếu thiếu packet size |

### 4.1. Ví dụ: Ethernet 1 Gbit/s đổi sang byte/s

\[
1{,}000{,}000{,}000\ \text{bit/s}
\div 8
=125{,}000{,}000\ \text{B/s}
\]

Nghĩa là **125 MB/s** theo thập phân, hoặc:

\[
125{,}000{,}000 / 1{,}048{,}576
\approx119.21\ \text{MiB/s}
\]

Đây là **phép đổi đơn vị tốc độ danh định**, chưa trừ overhead và chưa phải tốc độ file thực. Nếu một công cụ hiển thị “119 MiB/s”, không nhất thiết thấp hơn “125 MB/s”: đây có thể là cùng tốc độ theo hai đơn vị.

### 4.2. Ví dụ: tải 1 GiB trong 16 giây

\[
1\ \text{GiB} = 2^{30}\ \text{byte}
\]

\[
G = \frac{2^{30}\times 8}{16}
=536{,}870{,}912\ \text{bit/s}
\approx536.87\ \text{Mbit/s}
\]

Tốc độ theo MiB/s:

\[
\frac{1024\ \text{MiB}}{16\ \text{s}}
=64\ \text{MiB/s}
\]

Con số `64 MiB/s` và `536.87 Mbit/s` tương đương cùng payload/file size, không phải hai kết quả khác nhau.

### 4.3. Đừng lấy MB, MiB thay nhau khi làm phép tính

Một file 100 MB (100.000.000 byte) khác file 100 MiB (104.857.600 byte) khoảng 4,86%. Khi lập test, ghi **bytes thực** bằng `stat`/manifest, không chỉ tên file `100MB.bin`.

## 5. Hiệu quả đóng gói: vì sao link 1 Gbit/s không cho 1 Gbit/s HTTP body?

Xét một ví dụ Ethernet không VLAN, IPv4 không options, TCP không options, MTU IP 1500 byte và packet data đủ lớn:

```text
Ethernet preamble + SFD           8 bytes
Ethernet MAC header              14 bytes
IPv4 header                      20 bytes
TCP header                       20 bytes
TCP application data           1460 bytes
Ethernet FCS                       4 bytes
Inter-frame gap                  12 byte times
------------------------------------------------
Total on-wire time ~           1538 byte times
TCP application data           1460 bytes
```

Phần header/framing/IFG là overhead cần thời gian truyền trên dây. Tỷ lệ lý tưởng trước TLS/HTTP/ACK/retransmission:

\[
\eta_{\text{TCP payload}}
=\frac{1460}{1538}
\approx94.93\%
\]

Nếu L1 capacity đúng 1 Gbit/s và các giả định trên giữ, **upper-bound lý tưởng cho TCP data một chiều** khoảng 949 Mbit/s. Đây chỉ là **ước lượng mô hình hóa**; traffic ACK chiều ngược, TCP timestamp options, VLAN tag, IPsec/VPN encapsulation, frame size, scheduling, loss và công cụ đo có thể làm khác.

### 5.1. Vì sao mẫu có số 1538?

Với Ethernet thông thường ở link full-duplex:

- 1500 byte IP packet (20 IPv4 + 20 TCP + 1460 payload).
- 14 byte MAC header và 4 byte FCS.
- 8 byte preamble/SFD và khoảng 12 byte-times inter-frame gap.

Tổng 1500 + 14 + 4 + 8 + 12 = 1538 byte-times. IFG không phải bytes nằm trong packet PCAP. Thống kê NIC cũng có thể **không tính toàn bộ preamble/FCS/IFG**, tùy driver/counter. Vì vậy không dùng `ip -s link` và tỷ lệ 1460/1538 rồi tuyên bố tương đương L1 chính xác từng bit.

### 5.2. TCP timestamp/options làm overhead khác

Nếu TCP header có 12 byte options, payload thực phù hợp MTU 1500 có thể xuống khoảng 1448 byte (trong ví dụ IPv4 header 20). Khi truyền nhiều small packets, tỷ lệ payload còn thấp hơn nhiều.

Nếu IPv6 header cơ bản 40 byte, MSS không có options thường là 1440 thay vì 1460 ở IP MTU 1500; IPv6 extension headers, VLAN, tunnel và TCP options còn thay đổi tỷ lệ.

### 5.3. Vì sao ACK cũng tiêu thụ tài nguyên?

TCP receiver gửi ACK ở **chiều ngược** (thường có delayed ACK), các gói này cũng có Ethernet/IP/TCP overhead và chịu queue/ACL/RTT. Với liên kết full-duplex độc lập, ACK ngược không nhất thiết trực tiếp trừ bit/s ở chiều gửi payload. Với Wi-Fi shared-medium hoặc uplink/downlink bất đối xứng, ACK và cạnh tranh airtime có thể hạn chế thông lượng dữ liệu chính.

### 5.4. Với packet nhỏ, pps là bottleneck khác bit/s

Một triệu packet/s × 64 byte không tương đương một luồng TCP data lớn một triệu packet/s với MTU 1500. CPU, IRQ, NIC queue, conntrack, firewall rules, PPS limit và per-packet processing có thể đạt trần trước khi sử dụng hết dung lượng bit/s.

Tốc độ theo pps phải **kèm phân bố packet sizes** mới quy được thành bit/s. Khi ứng dụng có nhiều request nhỏ, handshake/headers/latency có thể quan trọng hơn capacity thô.

## 6. Phân biệt L1/L2/IP/TCP/TLS/HTTP bytes

Một request HTTPS tải object lớn đi qua các lớp:

```text
HTTP object:        nội dung hữu ích / file bytes
      |
HTTP message:       status, headers, framing, optional content coding
      |
TLS records:        encrypted bytes + record headers/authentication overhead
      |
TCP:                seq/ack, segmentation, retransmissions, flow control
      |
IP:                 IP header, routing, fragmentation/PMTU
      |
Ethernet/Wi-Fi:     frame headers/trailers, medium contention, overhead
      |
Physical link:      symbol/line signaling & negotiated rate
```

**Không thể lấy counters của hai lớp khác nhau chia nhau** rồi gọi tỷ lệ “mất dữ liệu” nếu chúng đếm khác payload/interval/direction.

### 6.1. Throughput sender và receiver cũng khác

Trong một lượt `iperf3`, tool có thể báo:

- Sender gửi dữ liệu theo định nghĩa của nó.
- Receiver nhận dữ liệu trong khoảng measurement (có thể khác thời điểm kết thúc).
- TCP retransmits là các segment phải truyền lại, không được coi là dữ liệu ứng dụng mới.
- Thời gian flush/interval alignment làm sender/receiver khác vài phần trăm dù không có lỗi.

Lấy **receiver interval/counter** cho câu hỏi “bao nhiêu dữ liệu đến đầu kia?” và ghi rõ receiver là ai. Không coi một dòng sender rate là chứng minh remote application đã commit dữ liệu.

### 6.2. Đếm theo request hay toàn phiên?

Một kết nối HTTP/2 có thể chứa nhiều streams đồng thời. Bytes NIC/server socket dùng chung connection; request log ghi từng stream. Nếu đo riêng một API operation, cần request ID, body bytes và timings của **chính operation đó**, không chia tổng NIC throughput cho một request.

### 6.3. Mã hóa làm khác kích thước

TLS thêm record framing/metadata và có thể thay kích thước packets. TLS 1.3 không dùng compression giao thức kiểu cũ; nén HTTP content coding (gzip/br) lại là tầng ứng dụng. Gói HTTPS lớn trong PCAP vẫn mã hóa, không tự biết bên trong có bao nhiêu records nghiệp vụ.

## 7. Tỷ lệ sử dụng liên kết (utilization) và goodput ratio

Đặt:

- \(C\): dung lượng liên kết xác định, ví dụ 1.000 Mbit/s.
- \(R_{\text{wire}}\): tốc độ dữ liệu **theo định nghĩa wire-rate** tại điểm đo.
- \(G\): tốc độ payload hữu ích được xác nhận tại cùng flow và cùng interval.

Khi chúng có mẫu số tương thích:

\[
U=\frac{R_{\text{wire}}}{C}\times100\%
\]

\[
\eta_{\text{useful}}=\frac{G}{R_{\text{wire}}}\times100\%
\]

Ví dụ:

```text
Capacity C                   = 1000 Mbit/s
Measured on-wire rate        = 650 Mbit/s
Validated useful payload     = 500 Mbit/s

Link utilization             = 650/1000 = 65%
Useful ratio of wire rate    = 500/650 ≈ 76.9%
Goodput as fraction capacity = 500/1000 = 50%
```

Ba tỷ lệ trả lời **ba câu hỏi khác nhau**. Nếu người vận hành thấy utilization chỉ 65% mà ứng dụng chậm, không được khẳng định còn 35% capacity “chắc chắn dùng được” cho flow đó: còn bottleneck ở chặng khác, queue, per-flow policer, server window và ứng dụng.

### 7.1. Tại sao utilization có thể vượt 100% khi tính nhầm?

Nếu tính numerator theo cả TX+RX nhưng denominator chỉ là một chiều của Ethernet full-duplex, phép chia có thể >100% mà không vi phạm link rate. Tương tự dùng 10 giây burst làm numerator rồi chia denominator là capacity một phút, hoặc trộn MB/s với Mb/s sẽ ra tỷ lệ vô nghĩa.

**Cách chuẩn hóa:** chiều TX hoặc RX, đơn vị bit/s, interval tương ứng, loại counter và capacity đúng lớp.

## 8. Full-duplex, half-duplex và Wi-Fi PHY rate

### 8.1. Ethernet full-duplex

Với Ethernet 1 Gbit/s full-duplex, có thể truyền gần capacity danh định **theo cả hai hướng đồng thời** dưới điều kiện thích hợp. Không cộng “1 Gbit/s TX + 1 Gbit/s RX = link 2 Gbit/s” rồi so với một hướng upload; đó là **tổng hai chiều**, không phải link rate cho một chiều.

Link negotiation cần kiểm tra speed và duplex hiệu lực. Nếu một đầu mismatch/half-duplex trong môi trường cũ, collisions/errors và hiệu năng có thể kém; với Ethernet hiện đại nhiều speed không hỗ trợ half-duplex, cần nhìn đặc tính thiết bị cụ thể.

### 8.2. Wi-Fi không so trực tiếp PHY rate với TCP goodput

Con số “Wi-Fi link speed 866 Mbit/s” thường là **PHY data rate** cho điều kiện MCS, channel width và số spatial streams. Đó không phải cam kết HTTP throughput.

Wi-Fi dùng môi trường phát chung: airtime contention, CSMA/CA, management frames, retransmissions ở MAC, tín hiệu/nhiễu, khoảng cách, channel utilization, roaming và AP backhaul cùng ảnh hưởng. Có thể RX PHY rate khác TX PHY rate; throughput nhiều client chia airtime.

Câu hỏi chẩn đoán: một client Wi-Fi có PHY 866 Mbit/s nhưng app 250 Mbit/s — không tự động lỗi. So với baseline tại cùng vị trí/channel, khả năng AP/backhaul, RSSI/SNR, airtime utilization và packet error trước khi chốt bottleneck.

### 8.3. WAN shaping và tốc độ nhà mạng

Cổng WAN router hiển thị 1 Gbit/s Ethernet, nhưng hợp đồng WAN có CIR 100 Mbit/s hoặc shaper 80 Mbit/s. Khi iPerf đo 78 Mbit/s ổn định, nó có thể **đúng chính sách**.

Không “tối ưu MTU” để đạt 1 Gbit/s khi policing/shaping 80 Mbit/s là nút thắt đã được duyệt. Cần biết capacity **của chặng có tác động**, không chỉ card mạng gần client.

## 9. Đọc các nguồn số đo và nhược điểm

| Nguồn | Thường cho biết | Không được suy |
|---|---|---|
| `ethtool eth0` | Negotiated speed/duplex/link state | Capacity WAN end-to-end |
| `ip -s link` | Driver/OS RX/TX bytes, packets, errors/drops | Goodput HTTP của một request |
| `sar -n DEV 1 5` | Interface rates theo interval, nếu có sysstat | Phân tách app flow tự động |
| `ss -ti` | TCP socket RTT, cwnd, retrans/cwnd info tùy kernel | Goodput hay TLS success một request |
| `nstat -az` | TCP/IP stack counters | Root cause từ counter cộng dồn |
| `tc -s qdisc show` | qdisc rates/backlog/drops của traffic control | Toàn bộ policing ở provider/cloud |
| `iperf3` | Throughput test của TCP/UDP giữa hai endpoint | HTTPS/proxy/app goodput giống hệt |
| `curl -w` | HTTP transfer status, byte/time metrics | TCP on-wire bits hoặc server persisted bytes |
| `tcpdump` | Packet size/seq/timing/ICMP tại capture point | Không có capture drops và mọi packet tới đích |
| App/gateway logs | Validated bytes/requests, status, request ID | Link saturation nếu thiếu network evidence |

**Đơn vị và định nghĩa quan trọng hơn công cụ.** Counter RX/TX có thể loại trừ một số L1 framing và FCS, còn packet capture ở host có thể biểu diễn GSO/GRO packets lớn hơn MTU vật lý. Đừng gọi kết quả interface counter là L1 wire rate chính xác nếu driver không công bố điều đó.

## 10. Quan sát link speed và counters trên Linux (chỉ đọc)

Các lệnh minh họa khi có quyền:

```bash
# Kiểm tra interface, speed/duplex và counters của host
ip -br link
ethtool eth0
ip -s link show dev eth0

# Driver counters, cần quyền và có thể có tên field khác nhau
sudo ethtool -S eth0

# Nếu đã cài sysstat, tốc độ interface đo theo mỗi giây
sar -n DEV 1 5

# Các TCP/IP counters khi kernel hỗ trợ
nstat -az
```

Ghi:

- Interface là physical, bond, VLAN, veth hay tunnel?
- Negotiated speed/duplex có đúng thiết kế?
- Đang xem RX hay TX và có bỏ/đếm VPN encapsulation không?
- Counter là **cumulative từ lúc boot** hay rate theo interval?
- Liệu interface đang chứa nhiều ứng dụng khác không?
- Có drops/errors/collisions hoặc queue congestion tăng đúng thời gian lỗi?

### 10.1. Tính tốc độ từ hai ảnh chụp counter

Giả sử TX bytes interface tăng từ 12.000.000.000 lên 12.075.000.000 trong 3 giây:

\[
\Delta B = 75{,}000{,}000\ \text{byte}
\]

\[
R = \frac{75{,}000{,}000\times8}{3}
=200{,}000{,}000\ \text{bit/s}
=200\ \text{Mbit/s}
\]

Đây là **tốc độ TX theo counter đó trên interface**, không có bằng chứng 200 Mbit/s đều thuộc một ứng dụng. Cần biết counters có bao gồm overhead nào và interval timestamp đo chính xác không.

### 10.2. Throughput trung bình che burst ngắn

Nếu traffic đạt 800 Mbit/s trong 1 giây rồi nghỉ 9 giây, trung bình 10 giây chỉ 80 Mbit/s. Dashboard 1 phút có thể thấy 13,3 Mbit/s nếu phần còn lại không có traffic. Nhìn số trung bình thấp **không phủ định khả năng queue đã đầy trong một burst 1 giây**.

Phải đọc aggregation window, percentile/peak và các counters drop/queue tại đúng thời gian. Một đồ thị 5 phút không đủ giải thích một latency spike 200 ms.

## 11. Throughput TCP bằng iperf3: phép thử riêng biệt

`iperf3` hữu ích để đo khả năng truyền data của một flow/hai chiều qua đường test, **nhưng không đi qua cùng proxy/TLS/HTTP/port/QoS** trừ khi hạ tầng thật sự cho phép như vậy.

### 11.1. Điều kiện trước khi chạy

- Có **server test được phê duyệt** và owner chịu trách nhiệm.
- Đường/port (thường 5201) được cho phép **chỉ trong phạm vi thử**, không mở rộng firewall bừa bãi.
- Không chạy `-P 64`, thời lượng dài hoặc UDP không rate cap trên production.
- Ghi source/destination IP, route, VPN, NIC, proxy policy, thời điểm/zone.
- Đảm bảo CPU của hai test endpoints và disk/network path không tự gây bottleneck.
- Ghi phiên bản `iperf3` vì features/format/counters có thể khác.

### 11.2. Cặp test hai chiều

Ví dụ **chỉ trong lab/hạ tầng được duyệt**:

```bash
# Server test (chạy bởi owner, chỉ vào cửa sổ kiểm thử)
iperf3 -s -p 5201

# Client -> server: TCP 1 stream, 15 giây, kết quả JSON
iperf3 -c test-server.internal.example -p 5201 -t 15 -P 1 -J

# Server -> client: reverse TCP 1 stream, 15 giây
iperf3 -c test-server.internal.example -p 5201 -t 15 -P 1 -R -J
```

`-R` đảo **hướng truyền tải chính**, không đồng nghĩa tất cả TCP control hay routing đều giống phiên HTTP GET. Nếu đọc JSON, xem đúng cấu trúc result của phiên bản tool. Đọc receiver bandwidth, retransmits, interval stats cùng CPU utilization nếu có.

### 11.3. One stream và nhiều streams

- Một TCP flow có thể bị RTT/window/congestion-control limit.
- Nhiều TCP flows (`-P N`) có thể đạt aggregate throughput cao hơn do chia sẻ queues, ECMP và window độc lập.
- Nhiều flows **không nhất thiết chứng minh** ứng dụng chỉ dùng một HTTP/2 connection có thể đạt tốc độ đó.
- Một flow iperf3 dùng port 5201 có thể đi policy khác HTTPS/443 hoặc qua route khác nếu có proxy.
- Kết quả sender/receiver có thể khác do interval alignment và dữ liệu còn trong flight lúc kết thúc.

Muốn tìm bottleneck của **một ứng dụng cụ thể**, phải có test ứng dụng có cùng số kết nối, protocol, data size và bảo mật.

### 11.4. UDP iperf3 không giống TCP hoặc QUIC

Nếu mục tiêu là UDP path, có thể thử rate giới hạn, ví dụ:

```bash
# Chỉ khi owner cho phép mức 2 Mbit/s, 15 giây
iperf3 -c test-server.internal.example -p 5201 \
  -u -b 2M -t 15
```

Lệnh đo UDP có thể hiển thị packet loss/jitter, nhưng không chứng minh QUIC/HTTP3 hoạt động vì QUIC có handshake, retransmission, congestion control, path MTU discovery và logic ứng dụng riêng. Một lượt UDP mất gói không tự nói lỗi nằm ở MTU; còn QoS, policer hoặc CPU.

## 12. Goodput ứng dụng bằng curl và kiểm chứng file

### 12.1. Download một object cố định

Giả sử owner chuẩn bị một endpoint test trả file không đổi với SHA-256 trong manifest tin cậy:

```bash
curl --http2 \
  --connect-timeout 5 --max-time 120 \
  -H 'Accept-Encoding: identity' \
  -o result-128MiB.bin \
  -w 'code=%{http_code} ver=%{http_version} remote=%{remote_ip} bytes=%{size_download} total=%{time_total} ttfb=%{time_starttransfer} avg_download_Bps=%{speed_download}\n' \
  https://download.test.example/diagnostics/blob/128MiB

# Sau khi HTTP thành công, kiểm tra số bytes và digest
stat -c '%s bytes' result-128MiB.bin
sha256sum result-128MiB.bin
```

Cần so digest với **giá trị expected độc lập**, không coi “tự tính ra một hash” là kiểm tra toàn vẹn.

Các caveats:

- `size_download` và `speed_download` theo định nghĩa của curl; không bao gồm mọi Ethernet/TLS/TCP overhead.
- `time_total` thường gồm DNS, connect, TLS, first byte và nhận body; chia file bytes cho time_total là **effective end-to-end rate** cho giao dịch đó, không nhất thiết bằng steady-state bulk throughput.
- Nếu HTTP compression/transform/Range/cache, bytes trên dây và file lưu có thể khác; kiểm tra response headers và representation thực.
- Nếu curl fallback HTTP/1.1, phải đọc `http_version`; `--http2` không bảo đảm ALPN h2 trên mọi endpoint.
- HTTP 200 mà body cắt cụt hoặc hash mismatch **không được tính goodput đã xác nhận thành công**.

### 12.2. Goodput theo hai mẫu thời gian

Giả sử file 100 MiB hoàn chỉnh và hash khớp, thời gian tổng 5 giây, nhưng 2 giây đầu dành cho DNS/connect/TLS/TTFB, 3 giây sau cho body:

\[
G_{\text{end-to-end}}=
\frac{100\times2^{20}\times8}{5}
\approx167.77\ \text{Mbit/s}
\]

\[
G_{\text{body-phase}}\approx
\frac{100\times2^{20}\times8}{3}
\approx279.62\ \text{Mbit/s}
\]

Hai con số cùng đúng **nếu cách xác định thời gian chính xác**. Goodput end-to-end hợp cho trải nghiệm user, body-phase hợp cho bulk transfer bottleneck. Không trộn giá trị 5 giây với số B/s của một giai đoạn khác hoặc bỏ qua redirect/retry không được ghi.

### 12.3. Upload và xác nhận server nhận

Một upload được phép có thể dùng:

```bash
curl --http1.1 --data-binary @payload-16MiB.bin \
  -H 'Content-Type: application/octet-stream' \
  --connect-timeout 5 --max-time 120 \
  -o receipt.json \
  -w 'code=%{http_code} uploaded=%{size_upload} total=%{time_total} speed_upload_Bps=%{speed_upload}\n' \
  https://upload.test.example/diagnostics/upload
```

Chỉ tính upload **hữu ích** nếu server receipt xác nhận số bytes nhận, SHA-256 match, và nếu ứng dụng yêu cầu thì object đã được commit/lưu bền. `size_upload` chỉ là số bytes client đã upload theo báo cáo của curl, không có nghĩa server đã xử lý nghiệp vụ thành công.

Không gửi file tải lớn vào API không được phép; dùng dữ liệu giả có quota và endpoint kiểm thử do owner cấp.

### 12.4. Một file nhỏ có tốc độ trung bình thấp vẫn bình thường

Nếu một request trả 1 KiB trong 40 ms, chia 1 KiB cho 40 ms chỉ đạt 0,2048 Mbit/s. Không thể từ đó nói link 1 Gbit/s đang lỗi. Thời gian setup/latency chiếm phần lớn giao dịch nhỏ; cần đo request latency, TTFB và transactions/s.

## 13. Cách xử lý nén, cache, range và retry khi tính goodput

### 13.1. Nén làm số byte ở application lớn hơn network

Ví dụ một object logic 100 MiB được gzip xuống 10 MiB và chuyển qua mạng trong 4 giây:

- Logical uncompressed rate ≈ \(100\times2^{20}\times8/4 = 209.72\) Mbit/s.
- Transferred compressed representation rate ≈ \(10\times2^{20}\times8/4 =20.97\) Mbit/s.
- On-wire rate thực sẽ cao hơn compressed body bytes vì còn headers/framing.

**Không** kết luận goodput “lớn hơn link capacity” khi đang so **bytes đã giải nén** với bytes on-wire. Chúng là hai representation khác nhau. Phải gọi tên `logical goodput` và `transport representation throughput`.

### 13.2. Cache có thể làm data gần client mà WAN không chảy

Một CDN/proxy cache có thể trả object 1 GiB mà origin WAN không truyền 1 GiB trong cửa sổ test. Goodput client có thể cao, origin network counters thấp. Đây không phải thiếu packet; dữ liệu có nguồn từ cache.

Khi test network path tới **origin**, xác minh cache hit/miss, cache-control, edge và object version theo policy; không “bypass cache” trên production nếu không được phép.

### 13.3. HTTP Range hoặc resume

Một download trả HTTP `206 Partial Content` với 4 chunks có thể tạo nhiều request; nếu cộng bytes tải lại/overlap rồi gọi đó là file goodput, sẽ **đếm trùng**. Cần xác minh file cuối đủ bytes, checksum và thời gian từ lúc bắt đầu tới hoàn tất, không cộng raw GET body blindly.

### 13.4. Retry thành công nhưng chi phí cao

Một file 100 MiB hữu ích có thể phải chuyển thêm 20 MiB retransmission hoặc 50 MiB do retry HTTP response. Tốc độ NIC có thể tăng, nhưng **tỷ lệ dữ liệu hữu ích giảm**. Khi tính goodput, chỉ tính **bytes duy nhất đã giao đúng**; đo thêm redundant bytes và số retries để giải thích khoảng cách.

## 14. RTT, cửa sổ TCP và bandwidth-delay product

Một liên kết lớn không bảo đảm một TCP flow sẽ lấp đầy nó. TCP chỉ có thể giữ lượng dữ liệu đang chờ ACK phù hợp với congestion window, receiver window và thuật toán điều khiển.

### 14.1. Bandwidth-delay product (BDP)

Bình quân để dùng hết capacity \(C\) qua một round-trip time \(RTT\), lượng dữ liệu cần ở trạng thái in-flight là:

\[
BDP_{\mathrm{bytes}} = \frac{C_{\mathrm{bit/s}}\times RTT_{\mathrm{s}}}{8}
\]

Ví dụ 1 Gbit/s và RTT 80 ms:

\[
BDP=\frac{1{,}000{,}000{,}000\times0.08}{8}
=10{,}000{,}000\ \text{byte}
=10\ \text{MB}
\]

Nếu sender chỉ giữ được 1 MB dữ liệu in-flight và không có yếu tố khác:

\[
R \lesssim \frac{1{,}000{,}000\times8}{0.08}
=100\ \text{Mbit/s}
\]

Đây là **xấp xỉ upper bound** theo inflight window và RTT, không mô hình đầy đủ TCP. TCP window scaling, autotuning, congestion control, SACK, ACK strategy, loss và pacing tác động thực tế.

### 14.2. Vì sao một TCP stream thấp còn nhiều streams cao?

Nếu một stream bị giới hạn bởi cwnd/window hoặc loss recovery, nhiều stream có thể dùng nhiều cửa sổ độc lập để đạt tổng cao hơn. Nhưng đây không phải “chữa lỗi” miễn phí; nhiều flows có thể làm công bằng kém đi và che bottleneck.

Muốn ứng dụng dùng **một HTTP/2 session** hiệu quả, kiểm tra window/flow control, RTT, loss, application read/write và policy, không chỉ tăng `iperf3 -P 16` để lấy số đẹp.

### 14.3. RTT cao ảnh hưởng latency và rate theo các cách khác

- Với request nhỏ, DNS/TCP/TLS round trips, queue và backend latency làm tổng thời gian tăng.
- Với bulk transfer, RTT kết hợp window/cwnd điều khiển số data in-flight.
- Với loss, RTT và RTO/PTO ảnh hưởng thời gian phục hồi.
- Với HTTP/2/gRPC streams, flow control ở cấp stream/connection còn ảnh hưởng.

**Ping RTT** không phải chính là RTT của TCP flow trong mọi đường/policy. Cần xem `ss -ti` hoặc endpoint telemetry của **đúng socket**, rồi ghép với packet/log.

## 15. TCP retransmission và goodput

Khi một TCP segment bị mất/được coi là mất, sender có thể truyền lại. Những bytes retransmission tốn băng thông và CPU nhưng không tăng số **bytes mới** mà ứng dụng nhận được.

Ví dụ giả định một transfer có:

```text
Validated unique file data       = 100 MB
Retransmitted TCP data           = 20 MB
Headers/ACK/TLS/frame overhead   = 10 MB
Total wire-equivalent bytes      = 130 MB
Useful ratio (same window/path)  = 100/130 ≈ 76.9%
```

Các con số ở đây được **quy về một điểm đo và cùng khoảng**, không phải cộng trực tiếp tùy tiện counters ở các lớp khác. Trong traffic thật, retransmission có thể do congestion, buffer drop, NIC errors, reordering gây spurious retransmission, PMTU, policer hoặc ứng dụng chậm đọc làm sender stall theo cơ chế khác.

### 15.1. Retransmits ≠ mặc định lỗi đường truyền vật lý

Khi thấy số retransmits tăng, hỏi:

- Có loss ở link/switch queue hay ở tunnel?
- RTT/jitter biến đổi theo thời gian tải?
- NIC RX/TX errors/drops có cùng thời điểm?
- TCP SACK, RTO, duplicate ACK và fast retransmit?
- Sender congestion window giảm?
- QoS/shaper/policer có áp vào flow không?
- Server/client CPU hoặc buffer/window có bottleneck?
- TCP retransmits là **counter tổng** hay delta đúng flow?

**Không chỉnh MTU, TCP buffer hay tắt firewall** chỉ vì thấy một dòng retransmits.

## 16. Phân biệt bottleneck bằng mẫu quan sát

| Mẫu quan sát | Giả thuyết nên kiểm tra | Bằng chứng phân biệt |
|---|---|---|
| Interface 1G, đo luôn ~95 Mbit/s | Link thương lượng 100M hoặc WAN policy 100M | `ethtool`, switch speed, provider CIR |
| NIC TX 950M, app goodput 300M | Traffic nhiều app/overhead/retries; đo khác scope | Per-flow counters, request bytes, loss |
| iperf3 một flow 90M, nhiều flow 600M | RTT/window/cwnd, per-flow policy | `ss -ti`, RTT, pacing/policer, P-count |
| Wi-Fi PHY 866M, app 220M | Airtime, AP backhaul, MAC retransmits | RSSI/SNR, channel utilization, wired test |
| TCP 5201 khỏe, HTTPS qua proxy chậm | Proxy, HTTP limits/TLS/body, đường khác | Proxy logs, curl timings, upstream |
| Download nhanh, upload chậm | WAN asymmetry, per-direction shaping, storage receiver | iperf3 `-R`, NIC counters, server logs |
| Một phút average thấp nhưng P99 latency tăng | Microburst/queueing | High-res interface/queue stats, drops |
| File 100MiB, transfer bytes chỉ 10MiB | Compression, cache, partial content | Content-Encoding, cache status, Range |
| TCP throughput cao, checksum file sai | App/storage/transformation problem | End-to-end hash and server receipt |
| Server báo 200 nhưng client file thiếu | Truncated response, retry/body bug | Content-Length, curl exit, hash, logs |
| RTT bình thường, flow stalls khi packet lớn | PMTU/ICMP, loss, proxy buffering | Two-sided packet capture, PTB, MSS |
| Request nhỏ 200ms nhưng bandwidth test tốt | DNS/connect/TLS/backend/queue latency | Curl phase timing, traces, server timing |

Đây là **ma trận gợi ý phép thử**, không phải bảng kết luận chắc chắn. Một hiện tượng có thể do nhiều bottlenecks đồng thời.

## 17. Tổng quan phương pháp đo đúng

Một số “Mbps” chỉ hữu ích khi có thông tin sau:

```text
Measure: TCP receiver throughput / HTTP validated file goodput / NIC TX
Source: client-17, namespace=apps, NIC=eth0, VPN=true
Destination: 203.0.113.50:443, hostname verified
Protocol: TCP/HTTPS HTTP2 or iperf3/TCP5201
Direction: client -> server or server -> client
Bytes definition: L2 counted / TCP app data / unique validated file bytes
Window: start/stop time, 1-second or 15-second aggregation
Concurrent load: background traffic, number of streams
Result: units in decimal Mbit/s and maybe MiB/s
Validation: receiver/sender, success/error, checksum, RTT/retransmits
Security: TLS verified, test authorized
```

**Thiếu một trong các chiều, tầng hoặc time window, phép so có thể sai về bản chất.**

## 18. Đo hai chiều và phân biệt download/upload

Trong TCP download, server phát phần lớn bytes ứng dụng, nhưng kết nối vẫn có ACK client→server. Trong upload, client gửi dữ liệu chính và server trả xác nhận. **Hướng khởi tạo TCP không đồng nghĩa hướng truyền payload chính.**

| Phép thử | Người khởi tạo kết nối thường gặp | Hướng dữ liệu chính | Chỉ số cần xác nhận |
|---|---|---|---|
| HTTP GET file | Client | Server→client | File nhận đủ bytes/hash, HTTP status |
| HTTP PUT/POST file | Client | Client→server | Server receipt bytes/hash, status |
| `iperf3` TCP thường | iperf3 client | Client→server | Receiver throughput |
| `iperf3 -R` | iperf3 client | Server→client | Receiver throughput chiều về |
| gRPC client-streaming | gRPC client | Client→server | Số messages, bytes, grpc-status |
| gRPC server-streaming | gRPC client | Server→client | Số messages, bytes, grpc-status |
| Bidirectional gRPC | gRPC client | Hai chiều độc lập | Cả hai streams/flow control |
| HTTP/3 upload/download | HTTP client | Tùy request | QUIC stream completion và data |

Một đường có thể bị giới hạn **upstream 50 Mbit/s, downstream 200 Mbit/s** theo gói cước/traffic shaping. Đo download 190 Mbit/s không chứng minh upload cũng đạt 190 Mbit/s. Một firewall stateful có thể cho chiều gửi nhưng drop reply, và một proxy buffering có thể khiến client upload xong nhưng backend vẫn còn phải nhận.

### 18.1. Một phép thử hai chiều đúng phải so cùng điều kiện

- Cùng client/namespace/VPN/source.
- Cùng đích hoặc backend test/edge đã được xác minh.
- Cùng thời gian, trạng thái tải, chính sách proxy và route khi khả thi.
- Payload tương đương về kích thước và entropy.
- Cùng timeout, số streams và TLS/HTTP protocol nếu đang so application goodput.
- Có receiver-side evidence, không chỉ sender rate.
- Chạy tuần tự để giảm nhiễu; chỉ thử đồng thời hai chiều khi muốn đánh giá contention/full-duplex.

### 18.2. Full-duplex không bảo đảm từng ứng dụng có capacity riêng

Một NIC 1 Gbit/s full-duplex có thể gửi và nhận đồng thời, nhưng CPU của gateway/proxy, VPN encryption, NIC queue hoặc app thread pool có thể dùng chung tài nguyên cả hai hướng. Nếu đo cùng lúc upload/download, throughput mỗi chiều có thể giảm do bottleneck **ngoài PHY**, không phải do Ethernet tự biến thành half-duplex.

## 19. Thời gian hoàn tất, TTFB và request-rate khác bulk throughput

### 19.1. Một request có nhiều pha

```text
User action
   |
   | DNS lookup
   v
TCP connection
   |
   | TLS handshake, ALPN
   v
HTTP request headers/body
   |
   | Server queue / database / application processing
   v
First response byte (TTFB)
   |
   | Response body transfer
   v
Last byte and application validation
```

Tổng thời gian có thể bị chi phối bởi DNS/TCP/TLS hoặc backend; khi đó link 10 Gbit/s cũng không giúp request 1 KiB hoàn tất ngay. Với object lớn, giai đoạn truyền body có thể chiếm ưu thế.

### 19.2. Curl timings nên đọc theo pha

```bash
# Một request GET có timeout, TLS vẫn được xác minh
curl --connect-timeout 5 --max-time 30 \
  -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} size=%{size_download} speed_Bps=%{speed_download} code=%{http_code}\n' \
  https://api.internal.example/health
```

Các biến thời gian trong curl thường đo **mốc thời gian tích lũy từ đầu transfer**, không phải tất cả đều là duration độc lập. Với đường direct HTTPS đơn giản, có thể ước lượng:

- DNS phase ≈ `time_namelookup`.
- TCP connect phase sau DNS ≈ `time_connect - time_namelookup`.
- TLS phase sau connect ≈ `time_appconnect - time_connect`.
- Khoảng từ TLS hoàn tất tới first byte ≈ `time_starttransfer - time_appconnect`.
- Body/remaining transfer ≈ `time_total - time_starttransfer`.

**Giới hạn:** proxy CONNECT, DNS từ proxy, connection reuse, redirect, TLS session resumption, HTTP/2 multiplexing và protocol không phải TLS có thể khiến các mốc không phản ánh các bước này một cách đơn giản. Không tính thời gian âm hoặc dùng mốc proxy làm mốc origin mà không kiểm tra `curl -v` và kiến trúc.

### 19.3. Throughput cao mà latency vẫn xấu

Ví dụ 1.000 request/s, mỗi response chỉ 512 byte:

\[
1000 \times 512 \times 8 = 4{,}096{,}000\ \text{bit/s}
\]

Payload response tương đương khoảng 4,096 Mbit/s, rất thấp so link 1 Gbit/s. Nhưng nếu database queue dài và mỗi request P99 mất 2 giây, user vẫn thấy ứng dụng chậm. Đó có thể là **queue/backend bottleneck** chứ không phải thiếu link capacity.

### 19.4. Ngược lại, request latency tốt nhưng bulk transfer chậm

Health check 1 KiB trả 30 ms trong khi tải object 2 GiB chỉ đạt 30 Mbit/s. Kết nối/ứng dụng có thể sẵn sàng, nhưng throughput bị WAN cap, PMTU/loss hoặc server disk/proxy giới hạn. Test health check không thay được test tải lớn.

## 20. Packet capture: đo packet throughput hay application goodput?

Một PCAP cho biết những packet được ghi tại điểm quan sát, nhưng:

- Có thể thiếu packet vì BPF, snaplen, kernel/NIC capture drops hoặc ring overwrite.
- Packet ở host có thể được gộp/chia do GRO/GSO/TSO, không tương đương frame on-wire.
- TLS/QUIC payload mã hóa; pcap thường không biết bytes nghiệp vụ.
- Retransmission xuất hiện nhiều lần trong packet count nhưng ứng dụng chỉ nhận dữ liệu mới một lần.
- NAT/proxy có thể tạo hai transport sessions riêng, không được cộng thành một “flow goodput”.
- Các packet ACK/tunnel encapsulation làm byte count tăng nhưng không tăng file bytes.
- Capture tại client RX và server TX có thể khác nếu mất gói trên đường.

### 20.1. Chọn mục tiêu capture

Ví dụ muốn biết vì sao TCP application goodput chỉ 150 Mbit/s khi WAN provisioned 500 Mbit/s:

1. Chốt flow IP:port và giao thức, request ID.
2. Đo sender/receiver retransmission, RTT, seq/ack progress.
3. Nếu cần, bắt TCP headers ở cả hai phía ranh giới nghi drop.
4. Ghi caplen/origlen, offload và clock offset.
5. Xác định packet loss/congestion/PMTU hay TCP window zero.
6. Ghép với app byte count, không suy từ PCAP ra business success.

Mẫu capture có giới hạn trong lab được cấp phép:

```bash
# Chỉ một endpoint, chỉ headers; giới hạn 120 giây và số packet
sudo timeout --signal=INT 120s \
  tcpdump -ni eth0 -s 160 -c 8000 \
  -w /secure/captures/perf-flow.pcap \
  'host 203.0.113.50 and tcp port 443'
```

Cần bảo vệ PCAP theo retention/quyền; lệnh này không tự tính goodput, không tự đọc được HTTP/2 qua TLS. Nếu nghi PMTU, phải thu ICMP liên quan ở phạm vi phù hợp thay vì filter chỉ TCP/443.

### 20.2. Những quan sát mạng dễ gây hiểu lầm

- **Duplicate ACK** là tín hiệu, nhưng cần kiểm tra TCP segment order và packet loss; một số dupACK do reordering.
- **TCP ZeroWindow** có thể chỉ receiver/app không đọc kịp, không phải đường WAN thiếu capacity.
- **RTO/retransmission** có thể giảm goodput khi link utilization còn thấp.
- **ACK compression** và burst có thể làm rate một giây khác rate một phút.
- **TLS record length** không bằng file chunk size; HTTP/2 frames có thể nằm trong records/segments khác.
- **ICMP echo RTT** không đo cùng QoS/path với TCP port 443 trong mọi mạng.

## 21. Phân biệt giới hạn mạng với giới hạn CPU, disk và ứng dụng

Một kết quả HTTP 120 Mbit/s trên link 1 Gbit/s có thể do:

| Nút thắt | Mẫu bằng chứng | Phép thử có đối chứng |
|---|---|---|
| NIC speed thương lượng 100 Mbit/s | ethtool/switch đều báo 100M | Kiểm tra cable/port/speed theo owner |
| WAN 150 Mbit/s shaping | Rate plateau, queue/policer counters | So CIR/QoS, đo cùng đường |
| TCP window/RTT | cwnd/receiver window nhỏ, RTT lớn | `ss -ti`, iperf 1 vs vài streams |
| Loss/congestion | Retransmits + drops đồng thời | Capture hai phía, queue stats |
| VPN crypto CPU | Một core gateway bão hòa, tunnel pps cap | CPU/crypto counters, so path |
| TLS encryption CPU | High CPU in TLS process | Process CPU và request size, TLS metrics |
| Disk read chậm phía server | Server read throughput thấp, network có thời gian idle | Cache vs disk, disk I/O metrics |
| Disk write chậm client | TCP receive window co, app write delay | Temp file vs streaming sink trong lab |
| Proxy buffering | Client→proxy hoàn tất nhưng proxy→upstream chậm | Proxy access/upstream timings và bytes |
| HTTP body size/rate limit | 413/429 hoặc quota logs | Policy owner, thử trong giới hạn |
| Backend DB/queue | TTFB cao, transfer body nhanh | Server tracing/queue metrics |
| Compression CPU | CPU encode/decode cao, network bytes thấp | Content-Encoding và CPU metrics |
| GC/scheduler stalls | App pauses tương quan latency | Runtime metrics, profiles đã cấp phép |

**Không thay cấu hình TCP để sửa app disk write**, cũng không tăng proxy buffer vô hạn khi lý do thật là upstream storage nghẽn.

### 21.1. Một phép thử “đến /dev/null” có tác dụng gì?

`curl -o /dev/null` vẫn nhận HTTP body nhưng không ghi file vào storage, có thể giúp phân biệt **disk write của client** với download/network. Tuy nhiên nó không xác minh hash của nội dung, và có thể đi đường cache khác.

Đối chứng:

- Lượt A: download ra file và SHA-256, đo end-to-end goodput.
- Lượt B: download ra null sink với đúng URL/edge/headers, đo transfer rate.
- Nếu B nhanh hơn nhiều, kiểm tra disk I/O, filesystem encryption, antivirus/EDR và CPU; **không tự chốt disk** vì cache/conditions có thể khác.

### 21.2. CPU cao không tự chứng minh crypto bottleneck

Nếu CPU 100%, phải biết process/core, IRQ/softirq, kernel vs userspace, throttling container và traffic rate. Một core bận trong multi-core system khác tổng CPU 100%; công cụ iperf hoặc TLS process có thể tự giới hạn. Thu metrics đúng khoảng và không diễn giải từ một snapshot.

## 22. Chỉ số cần đi kèm goodput

Một con số goodput 500 Mbit/s không đủ mô tả trải nghiệm khi có lỗi.

| Nhóm | Chỉ số | Tại sao cần |
|---|---|---|
| Dung lượng | Link speed, CIR, policy cap | Biết kỳ vọng hợp lý |
| Tải | Utilization TX/RX, PPS, concurrent flows | Biết mức cạnh tranh |
| Dữ liệu | Unique bytes, hash, object size | Xác nhận goodput thật |
| Độ trễ | DNS, connect, TLS, TTFB, total, P95/P99 | Hiểu request experience |
| Tin cậy | Error rate, timeouts, retries, truncated bodies | Phát hiện gián đoạn |
| TCP | RTT, retransmits, cwnd, receive window | Phân biệt loss/window |
| Queue | Queue depth, drops, policer hits | Phân biệt congestion/policy |
| Endpoint | CPU, disk I/O, memory, GC | Loại trừ app/server bottleneck |
| Đường đi | NAT source, proxy/edge, IPv4/IPv6, VPN | So phép thử tương đương |
| Bảo mật | TLS verified, mTLS/auth, WAF status | Không lấy đường bypass làm chuẩn |

### 22.1. P95/P99 cần đủ mẫu và cách tính rõ

Nếu chỉ chạy một request 100 MiB, không thể suy P95 latency. Với 20 lượt, P99 còn kém ổn định và nhạy với phương pháp percentile; chỉ nên báo latency của các lượt đó và số mẫu. Dùng histogram/series có đủ thời gian và nhóm tương đương theo SLO.

### 22.2. Chậm nhưng không packet loss cũng có thể do queue

Bufferbloat: queue dài giữ packet, tăng RTT/tail latency khi link gần nghẽn; không nhất thiết drop packets ngay. Throughput vẫn cao, nhưng ứng dụng tương tác chậm. Kiểm tra RTT **khi idle và dưới tải**, queue depth, latency phân bố, qdisc/shaper counters. Không kết luận không có congestion chỉ vì retransmits thấp.

## 23. Quy trình chẩn đoán mười bước

### Bước 1 — Định nghĩa triệu chứng với số đo ứng dụng

Thay “mạng chậm” bằng: “Từ worker `10.20.4.18`, upload object 128 MiB hoàn thành trong 42 giây, trước đó 12 giây; TLS/HTTP 2xx và checksum đúng; xảy ra sau khi chuyển VPN egress”.

Ghi số lượt, timestamp, SLA/SLO, client, đích, protocol, hướng và đối chứng.

### Bước 2 — Ghi kỳ vọng dung lượng của đúng đường

Kiểm tra NIC speed/duplex, AP Wi-Fi PHY/radio conditions, WAN CIR/EIR, VPN/proxy rate limits, cloud instance allowance và routing path. **Không mặc định lấy tốc độ NIC làm end-to-end capacity**.

### Bước 3 — Chuẩn hóa bytes, bit và time window

Chuyển file bytes/time thành decimal Mbit/s và MiB/s. Ghi size từ manifest, số bytes hữu ích đã nhận, total time, body-phase time nếu có. Không trộn MB với MiB hoặc TX+RX với một chiều.

### Bước 4 — Xác minh source/route/đích

Xác định DNS answer, IPv4/IPv6, route, VPN, NAT egress, proxy, backend/CDN edge. Nếu application qua proxy, iperf3 direct có thể không cùng path.

### Bước 5 — Đo tải và counters tại các điểm liên quan

Thu interface rate/pkt/drop/error deltas, qdisc queue/policer, RTT, CPU/disk cùng cửa sổ test. Ghi các flow nền có thể tạo cross traffic.

### Bước 6 — Thử TCP network transport có kiểm soát

Với server test cho phép, chạy iperf3 một TCP stream từng chiều, rồi thêm streams chỉ khi giả thuyết cần; ghi sender/receiver/RTT/retransmits. Giới hạn tải và không xem con số 5201 như SLO HTTPS.

### Bước 7 — Đo application goodput bằng tải thực

Dùng object test đúng kích thước, đường HTTPS/TLS/proxy, auth, HTTP version, source và request ID. Kiểm tra code, complete body, bytes và SHA-256 phía nhận. Nếu file chưa hoàn tất, ghi lỗi và bytes partially transferred, không “tính goodput thành công” từ partial.

### Bước 8 — Phân biệt các giả thuyết bằng đối chứng

So:

- Một flow vs nhiều flows.
- App trên disk vs null sink trong lab.
- Upload vs download.
- Client Wi-Fi vs Ethernet (đúng policy).
- Through proxy vs direct **chỉ khi direct được cho phép**.
- HTTP/1.1 vs HTTP/2 và HTTP/3 nếu production dùng.
- Trước/sau giờ cao điểm, ít tải vs có tải.
- Đúng CDN edge/backend thay vì chỉ một hostname có thể xoay IP.

Chỉ thay **một biến chính mỗi lượt**, tránh nhiều thay đổi đồng thời.

### Bước 9 — Phân tích packet/log tại ranh giới

Khi có nghi vấn retransmission/PMTU/queue, thu packet headers có giới hạn hai phía điểm nghi drop, ghép NAT/proxy tuples. Khi nghi backend, dùng tracing/queue/storage metrics. Không bật full TLS payload capture để suy application rate.

### Bước 10 — Kết luận và xác minh sau xử lý

Ghi bottleneck **đã chứng minh**, giả thuyết chưa loại trừ, owner và remediation có kiểm soát. Sau thay đổi được duyệt, đo lại cả link/per-flow/app goodput, error rate, latency/SLO, không gây hồi quy cho workloads khác.

## 24. Ca thực hành A — link 1 Gbit/s nhưng TCP goodput khoảng 940 Mbit/s

### Triệu chứng

Network engineer đo card Ethernet 1 Gbit/s full-duplex, iperf3 TCP receiver khoảng 930–945 Mbit/s ổn định; không thấy packet loss đáng kể. Một người gọi đó là “mất 6–7% băng thông”.

### Phân tích

Ethernet framing/preamble/IFG, IPv4/TCP headers, ACKs, TCP options và application/socket overhead làm payload rate thấp hơn PHY rate. Với mô hình 1460 TCP data / 1538 byte-times on wire, giới hạn lý tưởng đã vào khoảng 949 Mbit/s **trước những overhead thực khác**.

### Kết luận

Không đủ căn cứ gọi link lỗi chỉ vì `iperf3` dưới 1000 Mbit/s. Kiểm tra receiver metric, flow count, error/retransmission, CPU và đường thử; so kỳ vọng theo model, không đòi “1 Gbit/s TCP payload đúng 100%”.

## 25. Ca thực hành B — cổng 1 Gbit/s nhưng WAN chỉ cung cấp 100 Mbit/s

### Bối cảnh

Gateway WAN Ethernet thương lượng 1 Gbit/s nhưng ISP/CIR chỉ 100 Mbit/s. Cả upload/download internet đi qua policy cap quanh 95 Mbit/s.

### Bằng chứng giả định

```text
ethtool wan0: Speed: 1000Mb/s, Duplex: Full
Provider CIR: 100Mb/s
Gateway shaper: 100Mb/s
iperf3 receiver: 94Mb/s
HTTPS large file: 87Mb/s of unique file data
```

### Kết luận

Link PHY 1G và WAN policy 100M là **hai tầng capacity khác nhau**. Các số hợp lý nếu overhead/retry không bất thường. Không sửa TCP MSS/MTU để cố đạt 1G; muốn capacity cao hơn cần owner/provider thay service level và thiết kế.

## 26. Ca thực hành C — truyền đủ file nhưng băng thông bị dùng bởi retransmission

### Triệu chứng

Trong 30 giây, application nhận thành công object 100 MiB, nhưng packet capture trên gateway chứa nhiều retransmitted segments và router TX rate cao hơn nhiều so application goodput.

### Phân tích

Giao hàng đúng có thể cần gửi lại phần dữ liệu mất; bytes trên dây có thể lớn hơn bytes duy nhất. Nếu 100 MB unique + 20 MB retransmission + 10 MB headers/overhead, tỷ lệ hữu ích khoảng 76,9% trên **cùng mẫu đo**.

### Phép thử

Đối chiếu TCP retransmission events với qdisc/NIC drops, RTT/loss, ECMP, policer, PMTU và capture hai phía. Không chỉ nhìn TX bytes để suy app đã nhận hết. Sau remediation, **goodput và retransmit ratio** cùng cải thiện mới là bằng chứng thuyết phục.

## 27. Ca thực hành D — một TCP stream 90M, bốn streams 350M

### Triệu chứng

`iperf3 -P 1` receiver ~90 Mbit/s, `-P 4` aggregate ~350 Mbit/s. NIC 1 Gbit/s, RTT ~80 ms.

### Giả thuyết

Một flow có thể bị giới hạn bởi cwnd/window, RTT, pacing, per-flow policer hoặc congestion control; nhiều flow có thể dùng nhiều windows và ECMP paths.

### Phép thử

Đọc `ss -ti` với cùng socket, rtt/cwnd/window, TCP retransmits, queue, policy theo flow. So với app thật chỉ có một HTTP/2 connection. **Không chốt sửa lỗi bằng cách bật 16 streams** nếu ứng dụng không có mô hình đó hoặc gây mất công bằng.

## 28. Ca thực hành E — Wi-Fi hiển thị PHY 866M nhưng file goodput 220M

### Bối cảnh

Laptop kết nối Wi-Fi 802.11ac có PHY link rate hiển thị 866 Mbit/s. HTTPS download object nhận đúng hash đạt ~220 Mbit/s; dây Ethernet cùng AP backhaul đạt ~850 Mbit/s.

### Phân tích

Wi-Fi PHY rate không bằng TCP payload capacity. Airtime contention, RSSI/SNR, retransmission MAC, co-channel interference, channel width, band, AP load và Wi-Fi half-duplex shared-medium có thể giảm throughput. So vị trí, AP, backhaul, channel utilization và client metrics.

### Kết luận

Không đủ bằng chứng card Wi-Fi lỗi chỉ từ 866 vs 220. Đánh giá so baseline trong cùng radio conditions, telemetry và nhu cầu SLO; không khẳng định PHY rate là cam kết goodput.

## 29. Ca thực hành F — GET 100 MiB qua CDN cache rất nhanh, origin WAN gần như rỗng

### Bằng chứng

Client nhận file đúng 100 MiB trong 2 giây từ cache edge; origin server WAN counter tăng ít vì cache hit.

### Phân tích

Client app goodput theo file khoảng 419,43 Mbit/s. Origin không phát 100 MiB trong phiên đó. Hai số đo không mâu thuẫn vì **khác điểm phát dữ liệu**. Muốn đo origin path phải xác nhận cache miss theo cơ chế được phép, không phá cache production.

### Kết luận

Goodput client tốt **không chứng minh** origin network capable cùng throughput. Cần gắn kết quả với edge, cache status, route và source.

## 30. Ca thực hành G — file logic 100 MiB nhưng chỉ chuyển 10 MiB nhờ nén

### Dữ liệu

Ứng dụng tải JSON 100 MiB sau giải nén; HTTP Content-Encoding gzip tạo representation 10 MiB truyền qua mạng trong 4 giây.

### Phân tích

Logical goodput ≈ 209,72 Mbit/s, compressed-body transfer ≈ 20,97 Mbit/s và on-wire rate có overhead thêm. Nếu dashboard ghi 21 Mbit/s còn app báo “209 Mbit/s”, đó có thể là khác representation, **không nhất thiết có lỗi**.

### Hậu kiểm

Ghi Content-Encoding, original logical bytes, compressed transfer bytes, endpoint digest và CPU compression/decompression. Không lấy size giải nén chia wire size rồi gọi “link efficiency 1000%”.

## 31. Ca thực hành H — request nhỏ có latency cao dù bandwidth test tốt

### Dữ liệu

iperf3 đạt 800 Mbit/s, nhưng API health 1 KiB có P95 700 ms. Curl phase timing cho TTFB khoảng 650 ms, connect/TLS nhanh.

### Phân tích

Ứng dụng bị delay chủ yếu trước first byte: backend queue, DB, downstream service, proxy upstream stall hoặc policy. Bulk throughput tốt không kiểm tra transaction latency. Dùng request tracing, server queue/CPU/DB latency và proxy logs.

### Kết luận

Không tăng băng thông WAN nếu evidence cho thấy phần chậm ở **server processing/TTFB**, trừ khi backend queue thực có liên quan network.

## 32. Ca thực hành I — tải xuống file nhanh khi bỏ ghi disk trong phép thử

### Triệu chứng

Cùng client/endpoint, curl download ra file chỉ đạt 80 MiB/s, trong khi download ra null sink đạt 110 MiB/s. File vẫn đúng SHA-256 khi ghi đủ.

### Giả thuyết

Disk throughput/fsync/antivirus/EDR hoặc application write path có thể hạn chế rate. Tuy nhiên cache hit, TCP reuse, proxy buffering hoặc thời gian bắt đầu khác cũng có thể tạo chênh lệch.

### Phép thử

So object version/size/headers, source/edge, load, destination filesystem metrics, CPU và curl timings qua nhiều lượt. Nếu disk I/O đạt limit đúng lúc chậm, có cơ sở kết luận storage-bound; không quy cho packet loss nếu counters không ủng hộ.

## 33. Ca thực hành J — upload 200M còn download 50M trên đường bất đối xứng

### Dữ liệu

WAN service provisioned upstream/downstream không đối xứng hoặc network policy shaping chỉ chiều server→client ở 50 Mbit/s. iperf3 thường đạt 190M, `iperf3 -R` chỉ đạt 48M.

### Kết luận

Hai phép thử đo **hai hướng dữ liệu** khác nhau. Cần xem shaper/policer theo chiều và vị trí, không nói “iperf3 một lần đã đo mạng 190M”. Nếu hợp đồng cho chiều download 50M, kết quả đó có thể đúng thiết kế.

## 34. Ca thực hành K — CPU mã hóa VPN đạt giới hạn trước Ethernet

### Dữ liệu

Hai đầu NIC 10 Gbit/s nhưng VPN flow throughput giới hạn quanh 600 Mbit/s khi crypto worker core bão hòa; direct lab test qua đường khác cao hơn nhiều.

### Phân tích

Capacity PHY không phải capacity của một tunnel xử lý bởi CPU/crypto hardware. Kiểm tra per-core CPU, softirq, drops, offload/accelerator use, số tunnels/concurrent flows và bảo mật hiện hành. Không tắt mã hóa để lấy throughput cao như một remediation không được duyệt.

### Kết luận

Nút thắt có thể là VPN processing capacity; cần owner lên phương án capacity scale/tuning có kiểm chứng, không coi NIC 10G là bảo đảm VPN goodput 10G.

## 35. Ca thực hành L — TCP throughput cao nhưng file trả HTTP 200 bị thiếu byte

### Bằng chứng

iperf3 đo receiver 800 Mbit/s; HTTP GET báo 200 nhưng client nhận 99 MiB thay vì object 100 MiB hoặc SHA-256 không khớp.

### Phân tích

Đây là **FAIL tính hoàn chỉnh**, bất kể network test có throughput cao. Kiểm tra curl exit code, Content-Length/Range/chunked termination, proxy logs, app/storage, retransmissions và file source version.

### Kết luận

Không ghi goodput “100 MiB thành công” nếu client nhận thiếu hoặc nội dung sai. Có thể báo **partial bytes received** nhưng tách khỏi useful validated bytes của object.

## 36. Ca thực hành M — dashboard trung bình 5 phút che nghẽn một giây

### Quan sát

Grafana trung bình WAN utilization 20%, nhưng người dùng báo P99 API latency tăng đúng mỗi đợt batch. Telemetry 100 ms tại router cho thấy outbound queue full trong 1–2 giây, RTT spike và một số drops.

### Phân tích

Một burst 800 Mbit/s trong một giây rồi idle chín giây chỉ 80 Mbit/s ở cửa sổ 10 giây; cửa sổ 5 phút còn thấp hơn. Trung bình thấp không chứng minh không congestion.

### Kết luận

Cần xem resolution của metrics, queue stats, rate limiting và workload burst scheduling. Nếu shaper/queue gây P99 cao, xử lý tại owner QoS/capacity, không suy từ average 20%.

## 37. Ca thực hành N — HTTP/3 thấp hơn HTTP/2 dù cùng URL

### Dữ liệu

HTTP/2 qua TCP/443 đạt validated 120 Mbit/s; strict HTTP/3 qua UDP/443 đạt 20 Mbit/s cùng object, có QUIC PTO/loss cao. Một phép thử UDP đơn giản cũng thấy policer drops.

### Phân tích

UDP/QUIC đi protocol/policy, PMTU/conntrack và congestion/path khác TCP; không thể nói “link capacity chỉ 20M” khi TCP path có tốc độ khác. Xem qlog, UDP capture, gateway policy, packet sizes/PTB, server H3 support.

### Kết luận

Chẩn đoán là **per-protocol throughput difference**, không phải mặc định lỗi vật lý hoặc HTTP3 “luôn chậm”. Nếu policy cấm UDP/443, cần xác nhận hành vi fallback được phê duyệt.

## 38. Ca thực hành O — goodput của một request thấp vì retries

### Quan sát

Client HTTP GET tải file 100 MiB cuối cùng có SHA-256 đúng sau 12 giây, nhưng ứng dụng phải retry một Range 20 MiB ba lần. NIC throughput trung bình tăng trong khi file goodput end-to-end thấp.

### Phân tích

Goodput **file unique** = 100 MiB / 12 s; wire bytes bao gồm repeated range requests, TLS/TCP overhead và có thể body trùng. Không cộng các lần retry thành 160 MiB “hữu ích”. Ghi retry count, HTTP 206 Content-Range, transport retransmits (khác với HTTP-level retries) và server/proxy logs.

### Kết luận

High interface throughput có thể đi cùng low app efficiency; cần tách TCP retransmission với HTTP-level repeated bytes.

## 39. Ca thực hành P — 1.000 yêu cầu mỗi giây có tổng băng thông thấp nhưng CPU cao

### Dữ liệu

API xử lý 1.000 req/s, body trung bình 512 byte, chỉ khoảng 4,096 Mbit/s response body theo tính toán, nhưng CPU TLS/nghiệp vụ đã gần giới hạn và P99 tăng.

### Phân tích

Per-request overhead, TLS handshakes (nếu thiếu reuse), JSON parsing, auth, DB queries và logging có thể khiến hệ thống CPU bound trước khi capacity link cạn. Không dùng 4 Mbit/s rồi kết luận server chắc chắn rảnh.

### Kết luận

Đối với API request nhỏ, **requests/s, latency, error rate và CPU per request** thường là chỉ số thực dụng hơn một số Mbps.

## 40. Ma trận phép thử có đối chứng

| Câu hỏi | Phép thử phù hợp | Kết quả ủng hộ giả thuyết | Lưu ý |
|---|---|---|---|
| NIC negotiated thấp? | `ethtool`/switch port | Speed thật 100M thay vì 1G | Đúng interface, duplex |
| WAN shaped? | Policy/CIR logs + flow test | Plateau gần configured cap | Port/protocol có thể bị phân loại |
| RTT/window giới hạn một flow? | iperf3 one vs multistream, `ss -ti` | BDP/cwnd giải thích rate | Multistream không phải remediation |
| Packet loss làm goodput thấp? | Retransmits + two-point capture | Loss/recovery tương quan | Đối chiếu offload/capture drops |
| Đường Wi-Fi hạn chế? | Wired baseline, radio metrics | Airtime/retries cao trên Wi-Fi | Cùng client, cùng server |
| Proxy/app hạn chế? | Curl thật vs transport test, proxy logs | TCP tốt, HTTP body stalls | Khác đường/port phải ghi rõ |
| Disk bottleneck? | Download to file vs test sink, disk metrics | Chênh tốc độ trùng disk saturation | Khác cache/OS buffering |
| Nén làm tỷ lệ khó hiểu? | Content-Encoding + byte counters | Wire bytes thấp hơn logical bytes | Không trộn representation |
| Cache thay đường dữ liệu? | Cache status/edge logs | Origin không truyền body trong window | Cache policy có kiểm soát |
| Một chiều mạng xấu? | iperf3 normal/-R, HTTP PUT/GET | Kết quả upload/download lệch | Xem shaper/path asymmetry |
| Microburst che bởi average? | High-res queue/RTT/counters | Peak ngắn, drops và P99 tăng | Tránh lạm dụng trung bình |
| HTTP/3 khác HTTP/2? | Strict H3 vs H2, qlog/UDP policy | H3 loss/PMTU issue riêng | Không bypass policy |

**Chỉ một phép thử hiếm khi đủ chốt nguyên nhân**; phối hợp ít nhất một chỉ số mạng và một chỉ số ứng dụng ở đúng thời điểm.

## 41. Mẫu bảng ghi kết quả nhiều lớp

| Thuộc tính | Giá trị ví dụ |
|---|---|
| Source | client-17, `10.20.4.18`, VPN on |
| Target | `download.test.example → 203.0.113.50:443` |
| Measurement window | 2026-12-08T10:00:00+07:00 tới 10:02:00+07:00 |
| Link capacity source NIC | 1 Gbit/s full-duplex |
| WAN policy | 500 Mbit/s egress CIR |
| TCP iperf3 C→S receiver | 420 Mbit/s, single stream, 15 s |
| TCP iperf3 S→C receiver | 410 Mbit/s, single stream, 15 s |
| HTTPS/HTTP2 GET unique object | 128 MiB validated by SHA-256 |
| GET end-to-end elapsed | 3.2 s |
| Calculated file goodput | ≈ 335.54 Mbit/s |
| Interface TX/RX counters | Captured separately with exact interval |
| Retransmissions/RTT | Compare baseline and deltas |
| Security | TLS verification enabled; production proxy path unchanged |
| Assessment | HTTP validated goodput below TCP synthetic, investigate overhead/app/route |
| Limitation | One client/one edge; not SLO proof for all workloads |

Phép tính GET:

\[
\frac{128\times2^{20}\times8}{3.2}
=335{,}544{,}320\ \mathrm{bit/s}
\approx335.54\ \mathrm{Mbit/s}
\]

Các số hoàn toàn giả định. Không suy iperf3 420M và HTTPS 335M **chắc chắn** chênh do TLS: khác port, proxy, backend, time windows hoặc data path đều có thể ảnh hưởng.

## 42. Bài tập tự luyện có đáp án

### Bài 1 — NIC 1 Gbit/s thì tốc độ file tối đa có phải 1 GB/s?

**Đề:** Một card Ethernet thương lượng 1 Gbit/s. Đồng nghiệp bảo rằng tốc độ copy file tối đa là 1 GB/s.

**Đáp án:** Sai về đơn vị. 1 Gbit/s = 125 MB/s ≈ 119,21 MiB/s **trước overhead**, không phải 1 GB/s. Thực tế app goodput còn phụ thuộc headers, protocol, RTT, loss và bottleneck đầu cuối.

### Bài 2 — Tải 1 GiB trong 16 giây là bao nhiêu Mbit/s?

**Đáp án:** \(2^{30}\times8/16 = 536{,}870{,}912\) bit/s ≈ **536,87 Mbit/s**, tương ứng **64 MiB/s**. Chỉ gọi là validated file goodput nếu đủ byte và checksum đúng.

### Bài 3 — Tính utilization và useful ratio

**Đề:** Link 1 Gbit/s, on-wire 650 Mbit/s và validated file goodput 500 Mbit/s cùng một chiều/cửa sổ.

**Đáp án:** Utilization 65%; goodput/wire = \(500/650\approx76,9\%\); goodput/capacity = 50%. Không coi 65% là tỷ lệ dữ liệu hữu ích.

### Bài 4 — Link 1 Gbit/s nhưng iperf3 receiver 940 Mbit/s là lỗi?

**Đáp án:** Chưa đủ cơ sở. Ethernet/IP/TCP headers, FCS/preamble/IFG, ACK/options làm app data rate thấp hơn PHY. Với giả định 1460/1538, upper-bound lý tưởng khoảng 949 Mbit/s trước các overhead khác; xem errors/retransmits/CPU và test context.

### Bài 5 — Vì sao 1460/1538 là tỷ lệ xấp xỉ?

**Đáp án:** Dùng một mô hình Ethernet không VLAN, IPv4/TCP headers tối thiểu, full-size IP packet MTU 1500; 1538 gồm preamble/SFD, Ethernet header/FCS, IFG theo byte-times. TCP options, VLAN, ACK, loss, tunnel và offload làm thực tế khác.

### Bài 6 — WAN NIC báo 1G, ISP bán 100M

**Đáp án:** NIC physical rate 1 Gbit/s không nói WAN committed rate. Nếu shaper/ISP CIR là 100 Mbit/s, flow tầm 90–95 Mbit/s có thể đúng thiết kế. Phải xác minh service contract, policer và route.

### Bài 7 — Một flow 80M, tám flows 500M

**Đáp án:** Nghi RTT/cwnd/receiver window/per-flow shaping, congestion control hoặc ECMP. Đo `ss -ti`, RTT, retransmits và policy; multistream chỉ là đối chứng, không chứng minh app một connection sẽ đạt 500M.

### Bài 8 — Link TX 900M nhưng app chỉ nhận 300M

**Đáp án:** Có thể có cross traffic, retransmission, overhead, proxy hoặc đo khác interval/scope. Chỉ từ NIC TX không biết bao nhiêu byte của app. Cần per-flow và validated recipient byte count cùng thời gian.

### Bài 9 — HTTP response 1 KiB mất 40 ms, liệu network chỉ 0,2M?

**Đáp án:** \(1024\times8/0.04 = 204{,}800\) bit/s = 0,2048 Mbit/s **theo trung bình giao dịch nhỏ**, không phải throughput tối đa link. Latency/TTFB dominates; cần request timing/requests/s.

### Bài 10 — 100 MiB giải nén từ 10 MiB truyền trong 4 giây

**Đáp án:** Logical goodput khoảng 209,72 Mbit/s; compressed transfer payload rate 20,97 Mbit/s. Hai con số không mâu thuẫn vì khác representation. Ghi Content-Encoding và bytes qua mạng.

### Bài 11 — File 100 MiB chỉ tải thiếu 1 MiB, curl vẫn nhận HTTP 200

**Đáp án:** Không được báo “100 MiB successful goodput”. Kiểm tra curl exit, actual size, Content-Length/Range, expected SHA-256 và server/proxy logs. HTTP status một mình không xác nhận body đầy đủ.

### Bài 12 — TCP retransmission 20 MB có phải 20 MB dữ liệu hữu ích mới?

**Đáp án:** Không. Nó là bytes gửi lại có thể tăng wire utilization nhưng không tăng unique delivered bytes. Để tính useful ratio cần same window, same flow và overhead đo đúng; không cộng tùy tiện counters ở tầng khác.

### Bài 13 — BDP cho 1 Gbit/s và RTT 80 ms?

**Đáp án:** \(1{,}000{,}000{,}000\times0.08/8 = 10{,}000{,}000\) bytes = 10 MB. Đó là lượng dữ liệu in-flight cần xấp xỉ để lấp đầy đường dưới giả định; không phải bộ đệm phải đặt cứng cho mọi socket.

### Bài 14 — Inflight window 1 MB, RTT 80 ms

**Đáp án:** Upper-bound xấp xỉ \(1{,}000{,}000\times8/0.08 = 100\) Mbit/s nếu window là giới hạn. TCP autotuning, ACK, cwnd, loss và protocol có thể làm thực tế khác.

### Bài 15 — Upload 200M, download 50M

**Đáp án:** Hai hướng có thể bị định mức WAN/shaping khác hoặc route bất đối xứng. So iperf3 normal/-R, HTTP PUT/GET, gateway policy, NAT/proxy và source/dest. Không suy từ một kết quả 200M rằng cả hai hướng 200M.

### Bài 16 — Một request GET 100 MiB được trả từ CDN cache

**Đáp án:** Client có thể đạt goodput cao mà origin WAN dùng rất ít bytes. Cần xác định cache hit/miss, edge và đường origin khi so counters; không coi origin không phát bytes là packet loss.

### Bài 17 — TLS/HTTP2 chậm nhưng iperf3 TCP port 5201 nhanh

**Đáp án:** iperf3 không mặc định qua cùng proxy/TLS/HTTP/backend, và QoS theo port có thể khác. Xem curl timings, proxy logs, CPU/disk, HTTP flow control và route; chưa đủ gọi mạng khỏe cho ứng dụng thật.

### Bài 18 — `speed_download` trong curl là Mbit/s?

**Đáp án:** Curl thường báo download speed theo **bytes/s** cho biến này, không phải Mbit/s; muốn đổi sang Mbit/s lấy bytes/s × 8 / 1.000.000. Ghi curl version/measurement semantics và phân biệt body bytes với on-wire.

### Bài 19 — TCP RX bytes và file SHA-256

**Đáp án:** TCP/socket bytes đo ở transport không tự chứng minh file được lưu bền hoặc không bị biến đổi ở app. Cần expected/received bytes và digest độc lập, hoặc receipt theo hợp đồng nghiệp vụ.

### Bài 20 — P99 latency xấu nhưng utilization trung bình 20%

**Đáp án:** Có thể xảy ra microbursts/queueing hoặc backend stalls. Xem granularity dashboard, 100ms/1s queue drops, RTT under load và tracing. Không suy average 20% là “mạng không thể nghẽn”.

### Bài 21 — Wi-Fi PHY 866M nhưng TCP data ~250M

**Đáp án:** PHY rate không phải app goodput. Kiểm tra Wi-Fi airtime, SNR, channel utilization, MAC retransmissions, AP backhaul và baseline same radio environment. Một con số thấp hơn PHY chưa chứng minh lỗi.

### Bài 22 — Dữ liệu chuyển thành công nhưng p95 không đạt

**Đáp án:** **Functionality/integrity PASS**, nhưng **performance SLO FAIL** nếu latency/throughput không đạt chuẩn. Báo hai mặt riêng và điều tra congestion/queueing/server/proxy, không đóng sự cố chỉ dựa checksum.

### Bài 23 — Cổng Ethernet full-duplex 1G có thể TX=900M, RX=900M cùng lúc?

**Đáp án:** Có thể trong điều kiện phù hợp vì hai hướng độc lập. Không cộng 1,8 Gbit/s rồi kết luận vượt capacity 1G của một hướng. Đo và báo TX/RX riêng.

### Bài 24 — 4 GiB được nhận đủ trong 80 giây

**Đáp án:**

\[
G=\frac{4\times2^{30}\times8}{80}
=429{,}496{,}729.6\ \text{bit/s}
\approx429.50\ \text{Mbit/s}
\]

Nếu file được xác minh hoàn chỉnh và khoảng 80 giây là start→finish, đó là end-to-end validated file goodput.

### Bài 25 — Muốn đo capacity, nên dùng tải full-speed trên production ngay?

**Đáp án:** Không. Phép thử saturating link có thể gây mất SLO, drop traffic và ảnh hưởng người khác. Xin phê duyệt, dùng endpoint lab/cửa sổ thấp tải, giới hạn bandwidth/time/streams, phối hợp owner và so telemetry. Một test app bình thường có giới hạn cũng có thể đủ để bác bỏ một giả thuyết.

## 43. Quy tắc trình bày kết quả và giới hạn của một phép đo

Một báo cáo tốt phải dùng câu đầy đủ, ví dụ:

> “Trên client-vpn-17 (10.20.4.18) qua tunnel được cấp phép đến 203.0.113.50, phép thử iperf3 TCP một stream port 5201 theo hướng client→server trong 15 giây đạt 420 Mbit/s receiver. Cùng cửa sổ tải HTTPS/HTTP2 object 128 MiB có SHA-256 khớp, end-to-end file goodput 335,54 Mbit/s. NIC vật lý đàm phán 1 Gbit/s; WAN CIR 500 Mbit/s. Chưa có bằng chứng rằng phần chênh 84,46 Mbit/s do TLS vì hai phép thử khác protocol và thời điểm.”

Mô tả đó chỉ ra:

- Số đo đại diện tầng nào.
- Nguồn/đích/hướng.
- Đơn vị và time window.
- Bytes có phải duy nhất/đã xác minh hay không.
- Ranh giới kết luận và giả thuyết còn lại.

### 43.1. Từ ngữ cần tránh

Không nói “Mạng 1G nên app phải 1G”, “TCP chậm chắc tại MTU”, “File có HTTP 200 là đã nhận đủ”, “iperf3 tốt nên proxy không lỗi”, “Throughput cao nghĩa latency tốt”. Đây là các suy luận vượt quá bằng chứng.

### 43.2. Kết luận không được đổi sau một test đơn lẻ

Có thể một lần đo gần capacity nhưng người dùng vẫn có lỗi P99 trong giờ cao điểm. Cần quan sát time distribution, group/edge/path, session reuse, load concurrent và số lượng mẫu đủ lớn. Khi kết luận, nêu rõ **phạm vi đã kiểm tra** chứ không khái quát từ một client sang mọi users.

## 44. Checklist trước khi đưa kết luận về hiệu năng mạng

- [ ] Đã xác định chính xác link/capacity đang nói đến: PHY, WAN CIR, shaper, cloud allowance hoặc path bottleneck.
- [ ] Đã phân biệt TX/RX, full-duplex/Wi-Fi và tránh cộng hai chiều thành capacity một chiều.
- [ ] Đã chuẩn hóa Mbps, MB/s, MiB/s, GiB, bytes và thời gian.
- [ ] Ghi measurement layer: L1/L2/IP/TCP/TLS/HTTP/file/business data.
- [ ] Ghi time window, aggregation step, peak/average và timezone.
- [ ] Có số bytes duy nhất được client/server xác nhận; hash/receipt khi cần.
- [ ] Không đếm TCP retransmission, HTTP retries hoặc Range overlap như bytes hữu ích mới.
- [ ] Nếu có gzip/br/cache/HTTP 206, đã ghi representation/edge/bytes thực.
- [ ] Đã biết route, DNS, NAT, VPN, proxy, source identity và đích thật của phép thử.
- [ ] So application test với synthetic iperf3 nhưng không mặc định chúng đi cùng đường.
- [ ] Đã đo upload và download độc lập nếu triệu chứng liên quan cả hai chiều.
- [ ] Đã xét single-stream vs multistream và sự tương đồng với app thật.
- [ ] Có RTT, cwnd/receive window, retransmits và NIC/queue stats khi nghi transport.
- [ ] Đã kiểm tra CPU, disk, TLS crypto, proxy buffering và server queues.
- [ ] Với Wi-Fi, không nhầm PHY data rate với TCP/HTTP goodput; xét airtime/MAC retries.
- [ ] Với HTTP/2/gRPC/HTTP/3, đã xác minh protocol, stream completion và status thực.
- [ ] Đã xem latency/TTFB/P95/P99, error rate và SLO ngoài bulk throughput.
- [ ] Đã dùng nhiều lần đo có đối chứng, ghi số mẫu và giới hạn suy luận.
- [ ] Không chạy load test gây hại hoặc chỉnh MTU/firewall/QoS/TCP buffer theo phỏng đoán.
- [ ] Kết luận có evidence, owner, phạm vi, rủi ro còn lại và điều kiện xác minh sau sửa.

**Kết luận:** **Dung lượng liên kết** mô tả khả năng truyền ở một chặng/lớp được định nghĩa; **thông lượng** đo những bytes/packets thật sự đi qua một điểm theo thời gian; còn **goodput ứng dụng** đo dữ liệu **duy nhất và hữu ích đã được nhận hoàn chỉnh** theo hợp đồng ứng dụng. Ba đại lượng không đồng nhất, và chênh lệch giữa chúng không tự chứng minh có sự cố. Phải chuẩn hóa bit/byte và cửa sổ đo, tính overhead, packet loss/retry, nén/cache, RTT/window, policy shaping và resource constraints. Sau đó đo cả mạng lẫn ứng dụng trong đúng bối cảnh DNS, routing, TCP, TLS, HTTP/proxy và ghép số liệu theo flow/request. Đây là cách phân biệt bottleneck thực với sai lệch định nghĩa và chẩn đoán hiệu năng dựa trên bằng chứng, đúng tinh thần của module `NETWORK_TROUBLESHOOTING`.
