# Nhận diện giới hạn tốc độ hoặc chất lượng dịch vụ trên đường truyền

## 1. Tình huống mở đầu và mục tiêu bài học

Một nhóm nhân viên gửi tệp qua VPN từ văn phòng tới dịch vụ nội bộ. Đường Internet được công bố **200 Mb/s**, card mạng trên máy hiển thị **1 Gb/s**, nhưng thực tế mỗi kết nối chỉ đạt khoảng **20–25 Mb/s**. Khi ba người đồng thời upload, tổng throughput đôi lúc vẫn quanh 25 Mb/s, trong khi cuộc gọi thoại bị giật, độ trễ tăng từ 20 ms lên 180 ms. Nhóm vận hành nghi “ISP bóp băng thông” và định tăng TCP timeout. Một kỹ sư khác cho rằng QoS đặt ưu tiên sai. Cả hai mới là **giả thuyết**.

Để tìm nguyên nhân, phải tách nhiều khái niệm: tốc độ vật lý của interface, **băng thông hợp đồng/được cấp**, throughput/goodput đo ở điểm nào, giới hạn **theo một luồng hay tổng luồng**, shaping/policing, nghẽn queue, ưu tiên QoS, mất gói, Wi‑Fi retry và cả khả năng xử lý của endpoint. Lỗi hiệu năng có thể xảy ra dù DNS, routing, TCP handshake, TLS và HTTP đều “thành công”.

Bài này thuộc chương **Hiệu năng mạng**, mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình chẩn đoán từ triệu chứng và phạm vi tác động đến đo lường DNS/IP/routing/TCP/TLS/HTTP, packet capture và log để khoanh vùng nguyên nhân **thay vì thay đổi cấu hình theo phỏng đoán**.

Kết thúc bài, bạn có thể:

1. Phân biệt **link speed, capacity, committed/peak information rate, throughput, goodput, utilization, latency, jitter và loss** với giới hạn ứng dụng.
2. Nhận dạng dấu hiệu **rate cap, shaping, policing, congestion, bufferbloat, QoS starvation và Wi‑Fi/physical impairment**; nêu rõ điều gì chưa được phép kết luận.
3. Hiểu mô hình **classifier → marker → queue/scheduler → shaper/policer**, tác dụng của DSCP/ECN và điểm trust/remarking dọc đường.
4. Thiết kế phép thử xác định **hướng upload/download**, số TCP streams, thời lượng, payload, protocol, baseline, lưu lượng nền và mức tải **được phép**.
5. Đọc chứng cứ từ Linux `ip`, `ethtool`, `tc -s`, `ss -ti`, Windows `Get-NetAdapter` và telemetry thiết bị/cloud.
6. So sánh TCP, UDP/QUIC, HTTP/gRPC qua VPN/overlay; tách network cap với TCP receive window, RTT, CPU, disk, proxy và server.
7. Ghi thành báo cáo có timeline, counter delta, flow/traffic class, kết quả đối chứng, giả thuyết cạnh tranh và hướng khắc phục tối thiểu.

> **Nguyên tắc:** Một tốc độ quan sát được thấp hơn số quảng cáo **không tự chứng minh** bị ISP giới hạn tốc độ hoặc QoS xử lý sai. Cần tìm ra **điểm áp giới hạn, chiều, đối tượng bị giới hạn, dấu vết queue/drop và phép thử có thể bác bỏ giả thuyết**.

Các dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` là địa chỉ dành cho ví dụ; `api.example.com` là tên minh họa. Chỉ dùng phép đo tải chủ động trên hệ thống, interface, peer và khoảng thời gian được cấp phép. Không chạy stress/flood, bão hòa đường sản xuất hay tự sửa QoS, MTU và firewall.

## 2. Từ “tốc độ” thực sự có nghĩa gì?

Một số hiển thị `1.0 Gbps` trong thông tin card mạng thường là **tốc độ liên kết được thương lượng giữa NIC và đối tác trực tiếp**, không phải băng thông end-to-end tới API ở xa. Một hợp đồng ISP 200 Mb/s có thể có upload thấp hơn download; một tunnel VPN có thể thêm overhead làm payload ứng dụng thấp hơn line rate; máy chủ có thể đọc đĩa chậm hơn mạng.

### 2.1. Tám đại lượng cần phân biệt

| Đại lượng | Ý nghĩa và đơn vị thường gặp | Phép đo hoặc nguồn dữ liệu | Không được suy |
| --- | --- | --- | --- |
| **Link speed** | Tốc độ bit danh định của liên kết vật lý/logical, ví dụ Ethernet 1 Gb/s | NIC `ethtool`, Windows Adapter Status, switch port | Đường WAN và ứng dụng chắc chắn đạt 1 Gb/s |
| **Provisioned/contracted bandwidth** | Mức dịch vụ cung cấp theo chiều hoặc hợp đồng/SLA, có thể có CIR/PIR | ISP/service contract, SD-WAN/edge config | Tự động bằng link speed hoặc goodput |
| **Capacity/path bottleneck** | Tốc độ khả dụng tối đa của chặng nghẽn trong điều kiện nhất định | Nhiều phép đo có kiểm soát, interface counters, thiết bị | Một test đơn lẻ cho biết chính xác capacity |
| **Throughput** | Dữ liệu truyền thành công ở một tầng trong một khoảng, thường bit/s | Interface counters, iperf receiver, transport stats | Bằng goodput ứng dụng hoặc wire bitrate |
| **Goodput** | Phần dữ liệu **hữu ích ứng dụng** được hoàn tất/tiếp nhận mỗi giây, không kể một số overhead/truyền lại | Ứng dụng, file transfer, iperf theo tầng quy định | Bằng wire throughput |
| **Utilization** | Tỷ lệ tốc độ đang dùng / khả năng tham chiếu tại cùng lớp và chiều | Counter delta chia link rate hoặc shaper rate | Link 30% là toàn path còn 70% rảnh |
| **Latency / RTT** | Thời gian đi một chiều hoặc vòng đi-về, ms | Ping/TCP RTT/tracing; one-way cần đồng bộ clock | RTT tăng luôn do firewall |
| **Jitter / loss** | Biến thiên delay; packet loss/drop tùy định nghĩa | RTP/UDP counters, iperf3 UDP, QoS/NIC/Wi‑Fi metrics | Các công cụ dùng cùng định nghĩa loss/jitter |

**Đơn vị:** `Mb/s` là megabit/giây (thường cơ số 10), còn `MB/s` là megabyte/giây. Trước khi xét overhead:

~~~text
100 Mb/s ÷ 8 = 12.5 MB/s
200 Mb/s ÷ 8 = 25.0 MB/s
1 Gb/s   ÷ 8 = 125 MB/s
~~~

Một phép copy file hiển thị 20 **MB/s** không có nghĩa “chỉ đạt 20 **Mb/s**”; thực tế tương ứng khoảng 160 Mb/s goodput trước khi xét cách đo, compression, cache và số byte ứng dụng.

### 2.2. Những lớp “bytes” khác nhau

~~~text
L1/L2 trên dây: Ethernet framing, optional VLAN, FCS,
               preamble/IFG và overhead vật lý
IP:            IP packet bytes, có thể gồm tunnel/outer IP
TCP/UDP:       segment/datagram, retransmissions, QUIC overhead
TLS/HTTP:      records/frames/headers mã hóa hoặc plaintext
Application:   file bytes, response body, gRPC messages
~~~

**Không trừ mọi overhead nhiều lần.** Nếu công cụ đo **IP throughput** thì không tự cộng L2 FCS vào thông số đã đo; nếu nói **application goodput** thì còn phải xét retransmission, TLS/HTTP, VPN/encapsulation và đôi khi compression. Một đường 100 Mb/s **không bảo đảm** app luôn nhận chính xác 12,5 MB/s.

### 2.3. Hướng truyền là bắt buộc

~~~text
Client C                         Backend S
192.0.2.10                       203.0.113.20
    |                                 |
    | HTTP upload / TCP C→S           |
    |-------------------------------->|
    |                                 |
    | Download / TCP S→C              |
    |<--------------------------------|
~~~

Ở client, **upload/egress** là traffic rời máy; ở server, cùng packet là **ingress**. Một WAN có mức upload 20 Mb/s và download 200 Mb/s có thể khiến đường C→S chậm trong khi S→C nhanh. Trong device QoS, shaping thường áp ở **egress** của interface/queue, nhưng traffic có thể được giới hạn ở nhiều chỗ khác; phải ghi **điểm áp và hướng từ góc nhìn của thiết bị**.

## 3. Phân loại triệu chứng trước khi đo

Đừng bắt đầu bằng việc chạy speed test nặng. Hãy xác định lỗi dựa trên câu hỏi:

- Chậm **luôn** hay chỉ giờ cao điểm? Từ một site hay mọi site?
- Chậm khi **upload**, **download**, cả hai, hoặc chỉ một protocol/port?
- Một TCP stream chậm; nhiều streams có cộng lại được không?
- Tổng throughput của nhiều người dùng có chạm một **mức trần ổn định** không?
- Độ trễ tăng **trong lúc tải** hay ngay cả lúc không có tải?
- Packet loss/drop theo interface, hàng đợi, QoS class hoặc từ receiver có tăng theo cùng cửa sổ không?
- Traffic thoại/video có kém hơn file transfer hay chỉ một ứng dụng báo lỗi?
- Wi‑Fi client có retry/signal yếu, rate negotiated thay đổi, hay có **Ethernet test đối chứng**?
- Chậm ở **toàn đường mạng** hay chỉ app/browser/cache/proxy/backend/disk?

### 3.1. Ma trận triệu chứng và giả thuyết

| Triệu chứng | Giả thuyết ưu tiên kiểm | Đừng vội kết luận |
| --- | --- | --- |
| Một luồng TCP 20 Mb/s, bốn luồng tổng 80 Mb/s | RTT/window, per-flow fairness/rate cap, app/socket limit | ISP chắc chắn cap 20 Mb/s toàn đường |
| Một và bốn luồng đều tổng ~25 Mb/s, nhiều user cũng tổng ~25 | Aggregate shaper/policer, path bottleneck, uplink 25 Mb/s | Rate limit chắc chắn nằm tại ISP |
| Upload 25 Mb/s, download 180 Mb/s ổn định | Asymmetric access plan, egress shaper, tunnel direction, server receive | Duplex mismatch nếu chưa xem NIC |
| Trễ nền 15 ms, tải lên 200 ms không mất nhiều gói | Queue build-up/bufferbloat, AQM, upload bottleneck | Không mất gói nghĩa không có nghẽn |
| Throughput nhấp nhô và loss tăng gần một interface | Congestion/queue drop, wireless retries, policer, receiver overload | Loss do link vật lý nếu chưa đọc layer counters |
| Chỉ thoại bị mất/giật khi backup chạy | QoS classification/scheduler, congestion, RTP/codec jitter buffer | DSCP EF trên app chắc chắn được ưu tiên |
| Link negotiate 100 Mb/s thay vì 1 Gb/s | Cable/PHY/auto-negotiation, switch port config | WAN ISP bị cap |
| TCP/HTTPS chậm nhưng UDP test bình thường | TCP window/RTT, application or receiver, traffic-class difference | TCP bị “throttle” độc quyền |
| UDP rate thấp tốt, UDP rate cao loss lớn | Policer, queuing/bottleneck, kernel/NIC/socket drop | Policer đã được chứng minh nếu chưa thấy counters |
| Chỉ một ứng dụng/CDN/region chậm | Backend, TLS/HTTP/proxy/CDN, route, QoS classification | Toàn Internet path chậm |

Không có một “ngưỡng jitter tốt” dùng cho mọi ứng dụng. VoIP, game, file transfer và gRPC streaming có SLO riêng; lấy **ngưỡng đã được công bố trong service objective** và quan sát thực thay vì bịa ngưỡng chung.

## 4. Vẽ đường truyền và các điểm có thể giới hạn

Một flow có thể đi qua nhiều đường áp policy:

~~~text
Laptop Wi-Fi
  (radio retries, PHY/MCS, airtime)
     |
     v
Access Point / Switch (port speed, queues)
     |
     v
Site firewall / SD-WAN edge (classification, DSCP, shaper)
     |
     v
VPN/IPsec/WireGuard tunnel (crypto CPU, overhead, path MTU)
     |
     v
ISP WAN (CIR/PIR, policer, congestion, routing)
     |
     v
Cloud LB / VPC egress (instance quotas, NIC, QoS)
     |
     v
Proxy / API (connection pools, rate limiting, HTTP/gRPC)
     |
     v
Backend / storage (CPU, disk, worker/backpressure)
~~~

**Tại mỗi điểm**, cần ghi:

1. IP/port/protocol thực (trước/sau NAT, VPN, proxy), interface/queue/zone.
2. Chiều egress/ingress và interface **có thực sự chuyển traffic đó** không.
3. Link speed và **chính sách bandwidth** theo interface, VLAN, tenant, application, subscriber, DSCP hoặc 5-tuple.
4. Counter bytes/packets/drop/mark/queue backlog tại đúng traffic class.
5. Tải nền/các luồng đồng thời, thời gian, direction và limit hợp đồng.

### 4.1. Điểm nghẽn end-to-end là điểm nhỏ nhất, nhưng phải cùng điều kiện

Ví dụ đơn giản với một flow TCP:

~~~text
Client LAN link          1000 Mb/s
Site VPN tunnel budget    120 Mb/s
WAN egress shaper          40 Mb/s
Cloud frontend           1000 Mb/s

Cận tuyến tính thô của traffic qua tất cả các chặng:
    ≤ min(1000,120,40,1000) = 40 Mb/s
~~~

Đây chỉ là **mô hình upper bound** nếu cả bốn mức đều áp cho **cùng traffic, cùng chiều và cùng đơn vị đo**. QoS class, burst credits, tunnel overhead, traffic nền, CPU, RTT/window và packet loss có thể khiến goodput thấp hơn 40. Một chặng khác không đi qua shaper 40 có thể nhanh hơn; do đó không gọi “site đạt 40 Mb/s” cho mọi ứng dụng.

### 4.2. Traffic class và chặng proxy

Nếu client HTTPS đi tới reverse proxy, proxy mở connection mới tới backend. QoS của **client→proxy** không tự áp cho **proxy→backend**. Packet source IP, destination port, DSCP, TCP connection và encryption có thể khác; phân loại QoS có thể dựa trên tunnel outer packets thay vì inner application flow. Cần tách hai chặng và đối chiếu theo request ID/time.

## 5. Giới hạn tốc độ có chủ đích: shaper và policer

**Traffic shaping** và **traffic policing** có thể cùng đặt rate limit nhưng cơ chế và triệu chứng khác nhau.

### 5.1. Shaping (xếp hàng để phát theo tốc độ)

Shaper thường **trì hoãn** packet bằng cách xếp chúng vào hàng đợi và phát theo mức tốc độ mục tiêu; nếu queue đầy, vẫn có thể drop. Shaper có thể cho phép burst tùy thuật toán, bucket và cấu hình.

~~~text
Traffic arriving: 80 Mb/s
                   |
                   v
          [QUEUE / SHAPER 30 Mb/s]
              |         |
              |         +-- backlog tăng nếu input > output
              v
          Egress ~30 Mb/s

Khi tải dài hơn capacity 30 Mb/s:
  độ trễ queue tăng nếu hàng đợi chưa đầy;
  cuối cùng drop/ECN hoặc backpressure nếu cơ chế có giới hạn.
~~~

**Dấu hiệu gợi ý:** throughput quanh rate, backlog/sojourn delay tăng khi tải vượt rate; queue counters show sent rate và queued/drops. **Không được suy** rằng shaper lúc nào cũng không có loss hoặc luôn gây latency cao: AQM/scheduler có thể quản lý độ trễ, app tự pacing có thể không tạo backlog.

### 5.2. Policing (kiểm tra tốc độ và drop/remark vượt hạn)

Policer thường đo traffic theo rate/burst và **drop** hoặc **remark** packet vượt giới hạn, thay vì giữ gói trong queue của policer để phát từ từ. Nó có thể tạo loss/burst drops khi sender gửi vượt ngưỡng.

~~~text
Traffic arriving: 80 Mb/s
                   |
                   v
          [POLICER 30 Mb/s]
              |           |
              |           +-- vượt token budget:
              |               drop hoặc remark
              v
          Conforming traffic accepted
~~~

**Dấu hiệu gợi ý:** policy counters cho conform/exceed/violate, packet drops/remark tăng khi vượt ngưỡng; TCP retransmits và UDP loss có thể tăng. Nhưng **loss không riêng của policer**: congested queue, Wi‑Fi, NIC, receiver cũng có thể drop. Chỉ xác nhận policer khi quan sát đúng policy/interface/direction/traffic class và counter delta đồng thời.

### 5.3. Token bucket: rate và burst đều quan trọng

Mô hình đơn giản:

~~~text
Rate (r):   token được bổ sung trung bình, byte/s
Bucket (B): dung lượng token tối đa, byte

Khoảng thời gian Δt, số byte được conform xấp xỉ:
    ≤ r × Δt + B

Burst tối đa phụ thuộc bucket, token đang có,
minimum granularity và thuật toán thực.
~~~

Giả sử `r = 20 Mb/s` (2,5 MB/s) và `B = 1 MB`. Trong một khoảng ngắn `Δt = 0,1 s`, giới hạn byte cho phép theo mô hình bucket ban đầu đầy có thể tới:

~~~text
r × Δt + B
= 2.5 MB/s × 0.1 s + 1 MB
= 1.25 MB trong 0.1 s
~~~

**Không suy shaper/policer bảo đảm truyền đúng 100 Mb/s trong 0,1 giây** từ mô hình này: bucket ban đầu có thể không đầy, thuật toán/clock/granularity khác, packet sizing và các policy khác còn hạn chế. Đây là lý do test quá ngắn có thể **vượt rate cap trung bình** do burst mà không phải cap “không hoạt động”.

### 5.4. CIR, PIR, CBS, EBS và policy khác nhau

Một số thiết bị/ISP dùng các thuật ngữ:

- **CIR** (*Committed Information Rate*): mức cam kết/được cấp theo policy và hợp đồng.
- **PIR** (*Peak Information Rate*): mức đỉnh có thể cho phép trong điều kiện/bucket tương ứng.
- **CBS/EBS** (*Committed/Excess Burst Size*): thông số burst trong một số thuật toán.
- **Rate limit** theo user/tenant/subnet/DSCP/port/protocol hoặc application identity.

Không gán cùng một công thức token bucket cho mọi sản phẩm. Có thiết bị nhiều màu (green/yellow/red), remark DSCP thay vì drop, hierarchical scheduling hoặc burst credits; cần đọc **policy thật và counter thực**, không chỉ nhãn “QoS 50M”.

## 6. Quality of Service (QoS): ưu tiên khi có tranh chấp tài nguyên

**QoS** không tạo thêm băng thông vật lý. Nó phân loại traffic và quyết định cách sử dụng tài nguyên hữu hạn, thường quan trọng **khi có nghẽn**. Một traffic class có thể được ưu tiên latency/loss trong khi class khác chậm hơn, dù tổng throughput không tăng.

~~~text
Packets đến interface egress
        |
        v
Classifier: source/dest, app, VLAN, DSCP, ACL...
        |
        v
Marker: set / preserve / remark DSCP, ECN handling
        |
        v
Class queues: voice | interactive | bulk | best effort
        |
        v
Scheduler: strict priority, weighted fair, DRR, etc.
        |
        v
Shaper / AQM / Policer / physical link
        |
        v
Outbound packets
~~~

Đây là **mô hình khái quát**; thứ tự thực tế tùy thiết bị và pipeline (policer có thể nằm ingress, shaper parent, AQM ở child queue). Không coi tên class “voice” nghĩa hệ thống đã nhận đúng RTP hay bảo đảm zero jitter.

### 6.1. Priority queue, weighted scheduling và starvation

| Cơ chế | Đặc tính | Nguy cơ khi thiết kế sai |
| --- | --- | --- |
| **Strict priority** | Class ưu tiên cao được phục vụ trước khi có traffic | Class thấp có thể **starve** nếu ưu tiên cao liên tục tải lớn |
| **Weighted fair / WRR / DRR** | Chia khả năng phục vụ theo trọng số và chính sách | Hiểu nhầm weight thành bandwidth cứng; thiếu tổng và burst |
| **Hierarchical QoS** | Parent shaper kết hợp child classes | Child “100 Mb/s” không vượt parent 30 Mb/s nếu cùng hướng |
| **AQM (FQ-CoDel/CoDel/RED...)** | Quản lý delay/queue bằng drop/mark sớm theo thuật toán | Cần phù hợp ứng dụng và nơi triển khai; không luôn loại bỏ loss |
| **ECN** | Có thể đánh dấu congestion thay vì chỉ drop khi endpoints hỗ trợ | Bật ECN ở một hop không bảo đảm toàn path sử dụng đúng |
| **Policer per class** | Chặn/remark traffic class vượt profile | Class lỗi do remark hoặc drop dù link tổng còn dư |

**Không tự suy** từ đồ thị throughput tổng rằng một class được “bảo đảm” mức cố định. Với scheduler có weight và classes không dùng hết phần chia, traffic có thể vay tài nguyên của class khác; ưu tiên và bandwidth guarantees còn phụ thuộc cách cấu hình/triển khai.

### 6.2. Dấu hiệu QoS ưu tiên sai

- Voice/RTP có **packet loss/jitter** tăng khi backup/upload chạy, dù traffic thoại chỉ vài Mb/s.
- Drops của queue voice tăng hoặc packets bị phân loại vào **best-effort** thay vì lớp tương tác.
- Một class bão hòa trong khi interface tổng chưa bão hòa vì **per-class policer/shaper**.
- DSCP đầu nguồn được set nhưng bị **remark về CS0** ở edge hoặc bị bỏ qua trên WAN.
- Return direction có chính sách khác request direction, dẫn tới gọi thoại nghe một chiều hoặc upload/download khác nhau.

Nhưng Wi‑Fi interference, jitter buffer, codec CPU hoặc ứng dụng cũng có thể gây thoại giật. Phải kiểm receiver RTP stats và uplink queues/counters, không chỉ nhìn DSCP label.

## 7. DSCP, ECN và trust boundaries

Trong IP, trường **DS field** thường chứa **6 bit DSCP** và **2 bit ECN**. DSCP dùng để mô tả Per-Hop Behavior mong muốn theo policy; ECN có thể biểu diễn congestion notification khi endpoints và network hỗ trợ.

### 7.1. DSCP không phải tốc độ

| Ví dụ | DSCP decimal | Ý nghĩa khái quát | Giới hạn |
| --- | ---: | --- | --- |
| **CS0** / Best Effort | 0 | Mặc định thông dụng | Không có nghĩa packet sẽ luôn bị thua mọi queue |
| **EF** | 46 | Thường dùng traffic rất nhạy delay như voice | Không bảo đảm được ưu tiên nếu không có policy phù hợp |
| **AF31** | 26 | Assured Forwarding class 3, drop precedence 1 | Kết quả tùy scheduler/policer của từng domain |
| **CS6** | 48 | Thường dành network-control traffic | Không tự đánh dấu app tùy tiện thành CS6 |

**Điều cốt lõi:** DSCP là **dấu gợi ý phân loại**, không phải hợp đồng end-to-end. ISP, cloud, VPN hoặc firewall có thể trust, rewrite, tunnel-copy hoặc bỏ qua DSCP. Một giá trị EF xuất hiện ở client **không chứng minh** đến server vẫn EF hoặc đã đi priority queue.

### 7.2. Quan sát DSCP trong Wireshark và Linux

~~~text
Display filter Wireshark (IPv4 khi field được dissector hỗ trợ):
    ip.dsfield.dscp == 46

Chỉ IPv6 nếu field theo version/capture hỗ trợ:
    ipv6.tclass.dscp == 46
~~~

Kiểm tên field trong chính bản Wireshark/TShark (autocomplete/`tshark -G fields`). Khi packet nằm trong VPN, cần phân biệt **inner DSCP** và **outer DSCP**; packet encrypted outer có thể mang giá trị đã copy/remark khác.

~~~bash
# Chỉ bắt traffic đã được phép, thời gian/số gói giới hạn.
sudo tcpdump -ni eth0 -vv -s 128 -c 80 \
  'host 192.0.2.10 and host 198.51.100.20'
~~~

`tcpdump -vv` có thể hiển thị ToS/traffic class, nhưng cách format là theo bản công cụ. **Không phân tích DSCP bằng nhãn ToS hex rồi bỏ ECN bits**: khi cần kiểm chính xác, tách sáu bit DSCP và hai bit ECN theo field của dissector.

### 7.3. ECN và congestion indication

ECN có thể cho phép router/queue **mark congestion** thay vì drop một số packet khi được hỗ trợ. Các endpoint xử lý dấu CE và phản hồi ở transport (ví dụ TCP ECN hoặc QUIC ECN theo triển khai). **Không suy** dấu CE xuất hiện nghĩa gói bị drop; cũng không suy “không có CE” nghĩa không nghẽn. Traffic có thể không ECN-capable hoặc các thiết bị đang drop không mark.

### 7.4. Wi‑Fi WMM/802.11 QoS

Trên Wi‑Fi, lưu lượng thường được phân vào **access categories** (Voice, Video, Best Effort, Background) qua chính sách WMM; đây không phải ánh xạ một-một cố định từ DSCP ở mọi AP/client. Airtime, signal, PHY/MCS, retries, channel contention và AP/client queue có thể chi phối latency.

Một dây LAN thử tốt nhưng Wi‑Fi thử kém **gợi ý** vấn đề radio/airtime hoặc chính sách WMM. Đừng tăng DSCP tất cả traffic lên EF để “ưu tiên Wi‑Fi”; điều đó có thể phá fairness và làm voice thật xấu hơn.

## 8. Xây mô hình chứng cứ bằng bốn câu hỏi

Trước mọi phép thử, ghi rõ:

1. **Ai/luồng nào bị tác động?** Client, subnet, VLAN, user, site, app, traffic class, hostname, port/protocol và 5-tuple.
2. **Ở đâu?** Interface nào, ingress/egress, WAN direction, VPN inner/outer, trước/sau NAT, host vs container.
3. **Khi nào?** Giờ cao điểm hay thấp điểm, traffic nền, khoảng đo, counter reset/policy rollout và timezone.
4. **Đo ở tầng nào?** NIC bytes, WAN traffic in/out, TCP receiver throughput, application goodput, RTT/jitter/loss và response times.

**Một thử nghiệm không có cùng điều kiện sẽ khó đối chiếu.** Chẳng hạn so iperf3 từ laptop trên Wi‑Fi ở giờ cao điểm với speed test từ một VM wired ở giờ thấp điểm không cô lập được bottleneck WAN.

### 8.1. Phép thử có kiểm soát: thay một biến

| Thử | Giữ nguyên | Chỉ thay | Điều muốn phân biệt |
| --- | --- | --- | --- |
| A ↔ B | Cùng client, server, port, không đổi tải nền | Một TCP stream vs nhiều streams | Per-flow cap/window vs aggregate cap |
| A ↔ C | Cùng endpoint, protocol, số streams | Upload vs download | Asymmetric route/rate policy |
| A ↔ D | Cùng TCP test lab, giờ đo | Wi‑Fi vs cáp | Radio/airtime vs WAN/server |
| A ↔ E | Cùng traffic class, endpoints | Cửa sổ thấp điểm vs cao điểm | Contention/oversubscription |
| A ↔ F | Cùng client/server, route | TCP vs UDP với rate an toàn | Transport behavior và protocol-specific policy |
| A ↔ G | Cùng app request | VPN enabled vs approved direct route | Tunnel overhead/MTU/crypto hoặc route khác |

Một test đổi VPN hay protocol **có thể đồng thời đổi route/NAT/DSCP**, nên phải ghi biến phụ. Đối chứng là để **giới hạn giả thuyết**, không phải luôn cho kết luận duy nhất.

## 9. Đo tốc độ phải hiểu bandwidth, throughput và time window

### 9.1. Counter delta tốt hơn ảnh chụp một số tích lũy

Các thiết bị thường giữ counters bytes/packets/drops từ khi boot hoặc từ lúc reset. Đọc một con số `drop=18723` không nói hiện tại còn drop hay không. Phải lấy **delta theo cửa sổ đo**.

~~~text
T0 (10:00:00):
  tx_bytes = 1,000,000,000
  tx_drops = 1,000

T1 (10:00:10):
  tx_bytes = 1,300,000,000
  tx_drops = 1,120

Delta bytes  = 300,000,000 B trong 10 s
Bitrate      = 300,000,000 × 8 / 10 = 240 Mb/s
Delta drops  = 120 packets trong 10 s
~~~

**Ví dụ minh họa**, không phải một đo đạc thực. Để kết luận:

- Hai mốc phải ở **cùng interface/queue/counter source** và không reset/wrap/restart trong khoảng đo.
- Bitrate được tính theo **byte counter tầng đó**, không mặc định là goodput.
- Muốn tính drop **tỷ lệ**, cần mẫu số packets attempted/arrived tương thích; `tx_drops / tx_packets` có thể không đúng với mọi thiết bị/counter semantics.
- Nếu nhiều flows đi qua interface, 240 Mb/s là **tổng** ở interface, không chứng minh flow API chiếm 240.
- Sampling 10 giây có thể bỏ peak microburst xảy ra trong vài mili giây; dùng queue drop histograms/telemetry phù hợp nếu nghi burst.

### 9.2. Tốc độ trung bình che mất microburst

Một interface 1 Gb/s trung bình 200 Mb/s trong 60 giây có thể vẫn có **microbursts ngắn** vượt khả năng queue/egress, đặc biệt nhiều ingress links hội tụ vào một uplink. Vì thế:

~~~text
Utilization trung bình < 100%
không loại trừ:
  queue overflow trong burst,
  per-class policer,
  egress congestion tại port khác,
  NIC ring/driver drops,
  ứng dụng không đọc socket kịp.
~~~

Để điều tra, xem counter drops/marks theo class, queue occupancy/sojourn delay, high-resolution telemetry hoặc capture ở hai phía khi có quyền. Không suy từ một dashboard 5-minute average rằng mạng không từng nghẽn.

### 9.3. Percentile và baseline

Ghi tối thiểu throughput theo từng khoảng, RTT median/p95/p99 nếu đủ mẫu, jitter theo ứng dụng, loss/queue drops, và chỉ số nguồn/đích. **Đừng lấy percentile làm ngưỡng chất lượng chung**: SLO của thoại/video, Web và bulk transfer khác nhau. Baseline phải so cùng traffic type, direction, địa điểm, ca giờ và số người dùng.

## 10. Active test: iperf3 TCP có giới hạn

`iperf3` có ích khi cả client và server nằm trong **môi trường bạn sở hữu/được phép đo**. Nó giúp loại bớt biến số của HTTP backend/disk, nhưng **không đo thay ứng dụng sản xuất**. Có hệ thống không cài iperf3; không tự triển khai listener công khai trên Internet hoặc bật port/firewall mà không có quy trình.

### 10.1. Chuẩn bị phép thử lab

~~~bash
# Trên server LAB được cấp quyền: bind listener vào IP nội bộ,
# chỉ mở firewall tối thiểu theo chính sách test.
iperf3 -s -B 203.0.113.20 -p 5201

# Trên client LAB: một TCP stream, test ngắn có thời gian giới hạn.
iperf3 -c 203.0.113.20 -p 5201 -t 10 -P 1

# Đảo chiều sender: server LAB gửi về client.
iperf3 -c 203.0.113.20 -p 5201 -t 10 -P 1 -R
~~~

**Đây là ví dụ lệnh lab, không chạy ngoài mạng được cấp phép.** `-R` đảo **hướng data sender/receiver**, còn control connection vẫn phục vụ điều khiển test; không coi một lệnh reverse là đo mọi khía cạnh routing hai chiều. Mức tải TCP có thể chạy tới giới hạn đường; **không chạy thử này trên production link nhạy cảm nếu chưa được phép đặt tải tối đa**.

### 10.2. Một và nhiều TCP streams

~~~bash
# Chỉ trong lab/khung tải được phê duyệt.
iperf3 -c 203.0.113.20 -p 5201 -t 10 -P 1
iperf3 -c 203.0.113.20 -p 5201 -t 10 -P 4
~~~

Nếu một stream đạt 20 Mb/s nhưng bốn streams đạt tổng 75 Mb/s, điều đó **gợi ý** không có aggregate cap 20 Mb/s cho tất cả traffic thử. Nguyên nhân có thể là per-flow fairness/rate policer, RTT/window, congestion control, CPU hoặc cách iperf triển khai. Chưa đủ để nói “ISP giới hạn mỗi TCP connection 20 Mb/s”.

Nếu cả `-P 1` và `-P 4` đều tổng ~25 Mb/s, cần xem **aggregate shaper, server cap, link bottleneck và nguồn khác dùng chung**. Không dùng hàng chục streams để đẩy tải đến mức gây gián đoạn người khác; số streams phải hợp lý với mục tiêu và hạn mức được duyệt.

### 10.3. Sender vs receiver bitrate

Trên iperf3, báo cáo có thể gồm sender/receiver bitrates, retransmissions (TCP) và kết quả từng interval. Hãy:

- So **receiver throughput** với sender rate để biết có bytes thực đến nơi.
- Ghi iperf3 version, OS/TCP stack, số streams, TCP window/autotuning, host CPU và test duration.
- Xem per-interval trends, không chỉ dòng cuối.
- Nếu server đang CPU-bound, một kết quả thấp không chứng minh WAN capacity thấp.
- Với đường dài, TCP ramp-up và congestion control có thể cần quan sát nhiều khoảng, nhưng luôn giới hạn test theo quyền cho phép.

### 10.4. Application-level goodput có thể khác iperf

HTTP response chậm dù iperf3 tốt có thể do TLS handshake, reverse proxy buffering, connection pool, HTTP/2 flow control, backend CPU/DB, disk, WAF hoặc rate limiting L7. Ngược lại, iperf3 tốt trên port 5201 không chứng minh **port 443/QUIC** dùng cùng QoS class hoặc tuyến đường.

## 11. Active test: iperf3 UDP để đánh giá rate/loss/jitter

UDP không có TCP congestion-control/backpressure giống cách iperf3 TCP hoạt động; nếu đặt sender rate cao hơn capacity, gói có thể bị drop. Vì vậy UDP test phải **đặt rate rõ ràng và ở mức được phép**, đo ở receiver và không dùng `-b 0` hoặc flood ngoài lab.

~~~bash
# Chỉ trên link LAB được phép, sender chủ động giới hạn 10 Mb/s.
iperf3 -c 203.0.113.20 -p 5201 \
  -u -b 10M -t 10

# Thử mức thấp hơn hoặc cao hơn CHỈ khi đã phê duyệt,
# ghi rõ mỗi lần thay đổi một biến.
iperf3 -c 203.0.113.20 -p 5201 \
  -u -b 5M -t 10
~~~

**Ý nghĩa kết quả:** Sender target rate không bảo đảm network thật chuyển đủ rate; receiver bitrate, datagram lost/total và reported jitter quan trọng. UDP jitter trong iperf3 được tính theo phương pháp của công cụ, **không thay thế** RTP jitter/packet loss trong ứng dụng thoại thực. Bên nhận có thể drop vì CPU/socket buffer, không chỉ do mạng. Đồng bộ clock và packet timing còn ảnh hưởng các phép đo độ trễ một chiều.

### 11.1. Bậc thang thử nghiệm an toàn

Ví dụ với một lab path dự kiến 20 Mb/s: thử `-b 2M`, `5M`, `10M` theo thỏa thuận; dừng khi counters receiver/queue/drop cho thấy gần ngưỡng hoặc ảnh hưởng traffic khác. **Không tự tăng tới 100M/1G** chỉ để “tìm đúng điểm drop”. Nếu cần capacity stress test, phải có khung thay đổi/hệ thống chuyên dụng và cảnh báo.

### 11.2. Vì sao UDP 10 Mb/s loss không mặc định là policer 10M?

Một datagram có thể mất vì:

- NIC RX/TX ring overflow, driver drops hoặc kernel softnet backlog.
- Socket receive buffer (`RcvbufErrors`) hoặc app không đọc kịp.
- Firewall/policer/NAT timeout/rate controls.
- Queue overflow ở đường underlay/overlay.
- Wi‑Fi retries/airtime/interference hoặc MTU/fragment reassembly.
- Bản thân receiver/CPU không theo kịp tốc độ datagram.

Đo `ss -u -m`, `nstat`/`netstat -su`, `ip -s`/`ethtool -S`, queue counters và capture **ở hai điểm** khi cần. **Đừng cộng các drop counters từ nhiều lớp như thể chúng đếm tập packet độc lập** nếu chúng có thể cùng ghi nhận một packet mất.

## 12. Latency, jitter và loss: đo khi nhàn rỗi và khi có tải

Một đường tải 25 Mb/s đều đặn có thể chấp nhận được cho file backup, nhưng gây khó chịu cho thoại nếu queue làm RTT tăng mạnh. Để phân biệt:

1. Đo baseline RTT/jitter/loss khi tải nền thấp, ở endpoint được phép.
2. Đo trong **cửa sổ có tải đã được phê duyệt**, ưu tiên tải ứng dụng hiện hữu thay vì tự bão hòa.
3. So egress/ingress queue backlog, drops, ECN marks và user QoE.
4. So nhiều điểm (client→gateway, gateway→backend) để khoanh đoạn.

~~~bash
# Linux: ICMP Echo số lượng nhỏ, không flood
ping -c 10 -i 0.5 -W 2 198.51.100.20

# Đọc route thực tới endpoint được phép
ip route get 198.51.100.20

# Nếu có tracepath; không giả định mọi hop sẽ trả lời
tracepath -n 198.51.100.20
~~~

**Hạn chế ICMP:** Router/endpoint có thể rate-limit hoặc de-prioritize ICMP Echo, nên mất ping không tự chứng minh TCP/QUIC mất gói cùng tỷ lệ. Traceroute/mtr có thể cho một hop **không reply** vì chính sách ICMP trong khi traffic vẫn đi qua. Không quy “hop số 5 gây lỗi” chỉ vì probe tới hop đó timeout; kiểm **đích cuối và các hop kế tiếp**, telemetry của router và QoS class.

### 12.1. Jitter không phải một công thức phổ quát

Tài liệu và công cụ có thể định nghĩa jitter bằng **biến thiên packet delay**, inter-arrival deviation hoặc phương pháp RTP (theo RFC). Không so thẳng “jitter iperf3 4 ms” với “RTP jitter buffer 4 ms” mà không xác nhận cùng metric và sampling. Một đường có RTT trung bình 20 ms nhưng p99 220 ms khi upload có thể gây vấn đề tương tác dù average thấp.

### 12.2. Bufferbloat: throughput được nhưng độ trễ hỏng

~~~text
Không tải:
  RTT baseline ~15 ms

Khi upload chạy liên tục:
  Uplink shaper/bottleneck ~25 Mb/s
  Queue tích nhiều packet → RTT ~180–250 ms

Throughput:
  vẫn gần 25 Mb/s

Hậu quả:
  Voice/video/game/input latency xấu,
  gRPC deadlines ngắn có thể timeout.
~~~

Đây là **ví dụ minh họa**. Có thể chẩn đoán bằng RTT đồng thời traffic thực, queue occupancy/sojourn delay và counters. AQM/flow queueing được cấu hình phù hợp có thể giảm delay bằng kiểm soát queue; nhưng không tự bật qdisc mới trên edge production mà chưa có thiết kế, thay đổi có thể làm thay đổi fairness/loss cho toàn site.

## 13. Linux: xác minh link, route, socket và drops

### 13.1. Xem interface link speed, duplex và trạng thái

~~~bash
# Chỉ đọc; interface eth0 là ví dụ, thay theo đường thực.
ip -br link
ip -s -s link show dev eth0

# Link negotiation / driver, nếu môi trường hỗ trợ
sudo ethtool eth0
sudo ethtool -S eth0

# Các route và lựa chọn source IP/interface
ip -4 route
ip -6 route
ip -4 route get 198.51.100.20
~~~

**Nếu `Speed: 100Mb/s` trên cổng dự kiến 1 Gb/s**, cần kiểm switch peer, cable/PHY, auto-negotiation, lỗi CRC, collisions và cấu hình chính thức. Nhưng negotiated 100 Mb/s **không chứng minh** mọi request chỉ đạt 100: còn đường WAN có thể chỉ 20, và một app có thể bị giới hạn thấp hơn.

Không thay duplex/speed hoặc tắt auto-negotiation khi chưa xác định khả năng hai đầu; mismatch có thể làm lỗi nặng hơn.

### 13.2. NIC errors vs queue drops

~~~bash
# Link-layer counters
ip -s -s link show dev eth0

# Driver-specific counters (tên khác nhau theo NIC/driver)
sudo ethtool -S eth0

# Kernel protocol counters, nếu nstat được cài
nstat -az

# TCP/UDP protocol statistics, nếu tiện ích có sẵn
netstat -s
~~~

Một `rx_crc_errors`/`rx_length_errors` tăng gợi ý lỗi liên kết vật lý (tùy NIC), còn `tx_dropped` có thể liên quan queue/driver; `tcp retransmits` phản ánh transport và không cho biết hop lỗi. Tên/kế toán counters có thể khác OS/NIC, nên **đọc định nghĩa counter theo nền tảng**, tính delta và so với traffic hướng đúng. `rx_dropped` không đồng nghĩa packet bị QoS policer trên một router xa.

### 13.3. TCP metrics ở socket

~~~bash
# Các kết nối TCP và TCP_INFO, chỉ đọc metadata.
ss -tin

# Cố định peer khi biết IP thật, cú pháp phụ thuộc iproute2
ss -tin 'dst 198.51.100.20'
~~~

Một số phiên bản `ss -ti` cung cấp `rtt`, `rttvar`, `cwnd`, `ssthresh`, `mss`, `pmtu`, `retrans`, `delivery_rate`, `pacing_rate`, `rcv_space` hoặc metrics tương tự. **Không chắc mọi trường đều có** trong mọi kernel/CC algorithm.

- **Low cwnd** khi RTT cao hoặc loss có thể hạn chế một flow.
- **Receive window** nhỏ hoặc ứng dụng đọc socket chậm có thể tạo bottleneck ở receiver.
- **Delivery rate** là ước lượng transport cho flow, không phải hợp đồng ISP.
- **Retransmissions** có thể do packet loss/reordering và không luôn chỉ định nơi drop.

Nếu TCP flow bị app-level rate limit, socket metrics vẫn có thể trông bình thường vì app không phát đủ data; phải đối chiếu application bytes/s và log.

## 14. Linux `tc -s`: xem QoS thực thay vì đoán

Linux Traffic Control có thể triển khai qdisc, classful scheduling, classifiers, policing và shaping. Không phải mọi host đều dùng `tc` cho toàn bộ QoS; eBPF, NIC hardware offload, CNI, network appliance và cloud policy có thể nằm ngoài tầm quan sát của `tc`.

### 14.1. Các lệnh **chỉ đọc**

~~~bash
# Xem qdisc trên mọi interface / một interface
tc -s qdisc show
tc -s qdisc show dev eth0

# Xem class tree và thống kê nếu qdisc có class
tc -s class show dev eth0

# Xem filters ingress/egress theo parent phù hợp
tc -s filter show dev eth0 ingress
tc -s filter show dev eth0 egress

# Nếu cấu hình đang dùng clsact, đọc parent thay thế
tc -s filter show dev eth0 parent ffff:
~~~

Cú pháp/hiệu lực của filter phụ thuộc phiên bản `iproute2`, qdisc, hướng và hardware offload; lệnh không có output **không** chứng minh không có QoS ở thiết bị khác. Mọi thao tác `tc qdisc add/change/del`, `tc class change` hoặc `tc filter replace` là **thay cấu hình**, không thuộc bước quan sát này.

### 14.2. Cách đọc output minh họa

~~~text
qdisc tbf 1: dev eth0 root refcnt 2
 rate 25Mbit burst ... latency ...
 Sent 312500000 bytes 250000 packets
 (dropped 520, overlimits 1800 requeues 0)
 backlog 12500b 10p
~~~

Output trên **chỉ minh họa**, không phải cú pháp đầy đủ/counter semantics của mọi kernel. Các câu hỏi:

1. `dev eth0` có đúng interface egress của flow không?
2. `rate 25Mbit` có là parent bottleneck cho class hoặc chỉ một qdisc riêng?
3. `overlimits` tăng có thể biểu thị **đã phải chờ token/shaping**, **không đồng nghĩa packets bị drop**.
4. `dropped` tăng trong lúc test hay chỉ tích lũy từ trước?
5. `backlog`, `requeues`, queue discipline và AQM có gây latency không?
6. Có traffic nhiều nguồn cùng dùng qdisc không; có offload sang hardware khiến counters chưa đầy đủ không?

**Điểm quan trọng:** `tc -s` có thể chứng minh **một shaper local 25 Mb/s đang cấu hình và active** khi gắn đúng interface, nhưng không tự chứng minh ISP cũng có cap 25 Mb/s. Muốn khoanh cap ở đâu phải đo hai phía và đối chiếu đường đi.

### 14.3. Ingress policing và egress shaping không đối xứng

Ở Linux, shaping thường ở egress qdisc; ingress policer/filter có thể drop hoặc redirect sang IFB để xử lý theo thiết kế. Không thấy egress qdisc ở client **không loại trừ** inbound cap ở gateway hoặc cloud host. Nếu có IFB/clsact/XDP, vẽ pipeline thực trước khi diễn giải counters.

## 15. Windows: kiểm link speed, counters và chính sách QoS

Các lệnh PowerShell dưới đây **chỉ đọc**, tên property/cmdlet và availability phụ thuộc Windows build, quyền và modules.

~~~powershell
# Adapter và tốc độ liên kết hiện tại
Get-NetAdapter |
  Format-Table Name, Status, LinkSpeed, InterfaceDescription

# Thống kê lưu lượng/error/drop khi driver hỗ trợ
Get-NetAdapterStatistics -Name "Ethernet"

# IP và route để xác định đường thật
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4

# TCP connections, không phải băng thông path
Get-NetTCPConnection -State Established

# Policy-based QoS nếu module/Windows edition hỗ trợ
Get-NetQosPolicy
~~~

**Windows QoS policy hiển thị ở host không bảo đảm toàn WAN tuân theo**: gateway hoặc NIC có thể rewrite DSCP, các Group Policy hoặc policy khác có thể áp, ứng dụng có thể không match executable/path/port trong policy. Một số môi trường dùng SD-WAN/hardware QoS ngoài Windows mà lệnh này không thấy.

### 15.1. Những điểm cần đối chiếu Windows

- `LinkSpeed` là tốc độ NIC trực tiếp, không phải Internet băng thông.
- `Get-NetAdapterStatistics` tùy driver có nhiều counters, không xem mọi trường `DiscardedPackets` như policing trên ISP.
- `Get-NetQosPolicy` có thể không có module, empty hoặc chỉ mô tả policy-based QoS một phần; phải kiểm **effective policy** và telemetry actual markings.
- VPN virtual adapters/Hyper-V/WSL2 có interfaces/logical path khác adapter vật lý.
- `Test-NetConnection -Port 443` xác minh TCP connectivity cơ bản, **không** đo bandwidth/jitter/QoS.

Nếu cần kiểm WMM/roaming/wireless PHY, dùng telemetry của WLAN controller/client theo quyền; không coi Windows báo 866 Mb/s PHY Wi‑Fi nghĩa throughput TCP ứng dụng có thể đạt 866 Mb/s.

## 16. Thiết bị mạng, SD-WAN, ISP và cloud: phải đọc effective policy

Rate limit có thể nằm ở **WAN router egress**, firewall ingress, SD-WAN tunnel class, wireless controller, switch QoS, cloud virtual NIC, load balancer, CDN hoặc subscription/tenant quota. Việc tìm thấy một rule `permit TCP 443` chỉ xác nhận **điều kiện cho phép lưu lượng**, không xác nhận không có shaping hoặc policing sau rule.

### 16.1. Những loại counter cần yêu cầu từ người quản trị thiết bị

| Nguồn | Cần xem | Câu hỏi chẩn đoán |
| --- | --- | --- |
| WAN physical/logical interface | Link bandwidth, in/out octets, errors, discards, utilization theo chiều | Có nghẽn ở uplink hay lỗi PHY không? |
| Egress queue | Enqueued/dequeued bytes, backlog/sojourn, drops, ECN marks | Congestion xảy ra ở queue nào? |
| Parent shaper | CIR/rate, burst, sent/overlimit, policy class association | Có trần tổng ở 25 Mb/s cho đúng site/traffic không? |
| Policer | Conform/exceed/violate packets, drop/remark | Traffic vượt mức bị loại hay hạ DSCP? |
| Child class/priority | Matched bytes, offered rate, queue limit, drops | RTP/HTTPS được phân loại vào class nào? |
| QoS marking trust | DSCP trước/sau ingress/egress, rewrite counters | DSCP bị bỏ/đổi ở hop nào? |
| VPN/SD-WAN tunnel | Outer bytes, encrypt/decrypt counters, per-tunnel class, loss/jitter/path selection | Tunnel hay underlay giới hạn, đường failover có khác không? |
| ISP/service provider | CIR/PIR, direction, shaping/policing SLA, burst, dropped/remarked counters khi chia sẻ được | Có provisioned cap khác hợp đồng không? |
| Cloud NIC/instance | Egress bandwidth quota, burst credits, packets-per-second, virtual appliance CPU | VM/ENI đạt giới hạn nền tảng trước khi tới WAN? |
| Proxy/application | Concurrent requests, rate-limit responses, connection pool, upstream timings | Chậm do L7/worker thay vì link? |

**Giới hạn:** Tên counter trên thiết bị Cisco, Juniper, Arista, Fortinet, Linux, cloud, ISP và bộ điều khiển SD-WAN có thể khác nhau, thậm chí cùng tên nhưng semantics khác. Không bịa lệnh CLI cho model chưa xác định; yêu cầu **effective policy / show interface queue / class-map counters** tương ứng theo tài liệu sản phẩm và quyền được cấp.

### 16.2. Hierarchical QoS: giới hạn parent có thể chặn mọi child

~~~text
WAN egress interface
    |
    +-- Parent shaper 25 Mb/s
          |
          +-- Voice priority class: cấu hình mức bảo vệ riêng
          +-- Video class: weighted share
          +-- Bulk class: weighted share

Tổng egress vẫn phải chia tài nguyên theo parent 25 Mb/s,
không phải voice+video+bulk muốn phát bao nhiêu tùy ý.
~~~

Nếu một child class hiển thị “bandwidth 80 Mb/s” trong policy mong muốn nhưng **parent shaper 25 Mb/s** đang active, throughput toàn lưu lượng không vượt 25 Mb/s lâu dài trong mô hình đó. Một class có thể bị **per-class policer 5 Mb/s** dù tổng link 200 Mb/s còn rảnh. Vì vậy phải đọc **cả parent, child, direction và thứ tự phân loại**.

### 16.3. ISP: phân biệt hợp đồng, provisioned rate và traffic được đo

Hợp đồng có thể nêu mức downlink, uplink, CIR, best-effort, shared/contended và burst. Một ISP có thể dùng policer ở điểm ingress vào mạng của họ hoặc shaper ở đầu khách hàng; nhưng nếu chỉ quan sát client tốc độ 25 Mb/s thì chưa thể chỉ ra **ISP** là nguồn giới hạn.

Quy trình hợp lý:

1. Xác minh hợp đồng và giới hạn từng chiều với đúng service/access circuit.
2. Lấy counters cùng thời điểm từ **CE (customer edge)** và **PE (provider edge)** khi được phép.
3. Kiểm tra local NIC/Wi‑Fi, SD-WAN/VPN/host shaper và app limits trước.
4. So nhiều nguồn/đích và thời điểm, ghi 5-tuple/DSCP/class mapping.
5. Nếu dữ liệu hỗ trợ ISP policer, chuyển ticket kèm **tốc độ/counters/cửa sổ đo cụ thể**, không gửi chung chung “mạng bị bóp”.

Đừng yêu cầu ISP “bỏ QoS” mà không biết tác động đến những khách hàng khác hoặc traffic class đang được bảo vệ.

### 16.4. Cloud/virtualization có giới hạn khác Ethernet link speed

Cloud instance/VM có thể bị giới hạn theo **instance class, virtual NIC, packet-per-second, aggregate/burst egress, bandwidth to storage/cross-zone, load balancer capacity** hoặc network appliance CPU. Trên guest OS, `LinkSpeed: 10 Gbps` có thể là tốc độ NIC ảo, **không phải mức throughput được nhà cung cấp bảo đảm**.

Một instance truyền packet nhỏ với tốc độ pps quá cao có thể CPU-bound/pps-limited khi bit/s còn thấp. Ngược lại, một flow TCP lớn có thể gần link rate dù pps thấp. Xem **bytes/s, packets/s, CPU softirq, NIC drops, burst credits và quota theo chiều**; không dựa một metric duy nhất.

### 16.5. SD-WAN path selection và failover

SD-WAN có thể chọn path theo SLA latency/jitter/loss, class hoặc policy. Kết nối chuyển từ fiber sang LTE có thể thay:

- Uplink/downlink provisioned rate và round-trip time.
- Outer IP/port, NAT, MPLS/Internet routing, tunnel overhead.
- QoS class/DSCP trust, policer và MTU.
- Packet reorder/loss khi chuyển đường, khiến TCP/QUIC phải hồi phục.

Nếu throughput giảm **ngay sau failover**, đối chiếu path ID và thời điểm, không tự suy QoS class sai. Một tunnel SD-WAN có thể phân phối traffic qua nhiều paths và người quan sát ở một NIC chỉ thấy một phần.

## 17. Giới hạn vật lý và Wi-Fi: đừng gọi mọi tốc độ thấp là QoS

### 17.1. Ethernet PHY/link negotiation

Một cổng Ethernet được kỳ vọng 1 Gb/s nhưng thương lượng 100 Mb/s có thể do:

- Cable pair/connector/PHY hoặc switch port lỗi.
- Port speed/duplex bị ép không tương thích, auto-negotiation bất thường.
- Transceiver/cable không đạt yêu cầu, FEC/PHY errors theo nền tảng.
- Interface đang thực sự nối tới thiết bị uplink 100 Mb/s.

Đối chiếu **hai đầu link**: speed/duplex, link flaps, CRC/FCS, input/output errors, discards, utilization, counters theo cửa sổ. Với full duplex hiện đại, collision counters không nhất thiết hữu ích; không áp mặc định lập luận half-duplex cho mọi cổng.

**Dấu hiệu:** link thực thương lượng 100 Mb/s sẽ đặt một trần cục bộ cho bit rate trên liên kết đó, nhưng kết quả TCP có thể thấp hơn do overhead và các bottleneck khác. Không tự ép 1G nếu hardware/cable chưa chứng minh hỗ trợ.

### 17.2. Wi-Fi negotiated PHY rate không phải application goodput

Wi‑Fi chia sẻ **airtime**; tốc độ PHY báo trên client không trừ overhead MAC, contention, retransmissions, frame aggregation, guard intervals và traffic của thiết bị khác. Throughput thay đổi theo RSSI/SNR, modulation/coding scheme (MCS), channel width, interference, roaming, AP load và power save.

~~~text
Client UI: 866 Mb/s PHY link rate

Điều đó không phải:
  866 Mb/s TCP throughput guaranteed
  hoặc 866 Mb/s băng thông WAN tới Internet.

Nếu RF airtime/retries xấu:
  goodput có thể giảm rất nhiều;
  jitter/latency có thể tăng theo tải.
~~~

Lấy telemetry AP/client **RSSI/SNR, retries, rate adaptation, channel busy, airtime utilization, AP queue drops, WMM class**. So phép thử wired và wireless **trên cùng uplink/path, cùng server và thời điểm gần nhau**; ghi rõ radio vs gateway/ISP.

### 17.3. Half-duplex medium và contention

Wi‑Fi không thể được xem như Ethernet full-duplex 1G. Khi nhiều clients cạnh tranh airtime, tổng throughput có thể thấp, delay biến động và fairness khác giữa devices. Một ứng dụng thoại giật có thể do queue priority hoặc RF airtime; muốn phân biệt cần telemetry radio kết hợp DSCP/WMM mapping và receiver RTP stats.

### 17.4. Lỗi cáp và QoS có thể cùng tồn tại

Nếu NIC CRC/FCS errors tăng đồng thời policy shaper 25 Mb/s, **có hai vấn đề**. Một số gói mất do PHY và trần throughput do shaper có thể cùng tác động. Không chọn nguyên nhân “duy nhất” chỉ vì thấy một counter nổi bật; ưu tiên theo mức đóng góp và bằng chứng theo thời gian.

## 18. VPN/overlay: tốc độ ngoài và trong tunnel khác nhau

VPN/IPsec/WireGuard/GRE/VXLAN/Geneve có thể thêm overhead hoặc mã hóa, gây giảm **inner goodput** so với **outer line rate**. Không kết luận tunnel đang bị rate-limited chỉ vì outer 100 Mb/s mà app nhận 90 Mb/s.

### 18.1. Đường tunnel minh họa

~~~text
Client app C: TCP/TLS payload
      |
      v
Inner tunnel interface (wg0 / IPsec policy / vxlan)
      | inner packet
      v
Tunnel encapsulation:
  outer IP + UDP/ESP/GRE + metadata + auth tag/padding
      |
      v
WAN physical interface:
  outer packet bytes có thể nhiều hơn inner bytes
      |
      v
Remote tunnel endpoint → backend
~~~

Các câu hỏi:

- QoS shaper 50 Mb/s đo **outer bytes** hay **inner IP bytes**?
- DSCP được copy từ inner ra outer, reset về CS0 hay remark theo VPN policy?
- Tunnel đi qua WAN IPv4 hay IPv6, NAT-T/ESP overhead và IP fragmentation có tăng không?
- Có crypto CPU bottleneck, hardware offload hạn chế hoặc packet rate giới hạn?
- Traffic app đi qua **một** tunnel hay nhiều overlays lồng/đoạn nối tiếp?
- Có **PMTU black hole** khiến TCP retransmit ở large packets không?

### 18.2. Outer shaper có thể làm inner goodput thấp hơn configured rate

Ví dụ: một shaper giới hạn **outer IP bits/s** ở 50 Mb/s, trong khi tổng overhead VPN/UDP/IP/TLS trên flow chiếm 8% của throughput đo ở lớp outer trong điều kiện minh họa. Khi đó inner app goodput có thể dưới **46 Mb/s** và còn chịu retransmissions/application limits. **Không khẳng định tỷ lệ 8% là hằng số VPN**: phụ thuộc packet sizes, algorithm, IPv4/IPv6, padding, file transfer framing và đường thực.

### 18.3. Classification trước hay sau đóng gói?

Ở tunnel ingress, thiết bị có thể class theo **inner 5-tuple hoặc inner DSCP**. Ở ISP/underlay router, chỉ thấy **outer peer IP/UDP/ESP và outer DSCP**; inner HTTPS/gRPC có thể bị mã hóa hoàn toàn. Nếu outer DSCP không giữ ưu tiên voice, traffic thoại có thể đi best-effort trên WAN dù client đã đánh dấu EF.

**Chứng cứ cần:** Packet captures tại inner/outer interfaces được phép (header-only), qos class matched counters ở hai đầu, DSCP trust/remark mapping và flow/time correlation. Không thu VPN keys để tìm inner HTTP status, vì QoS có thể xác minh qua metadata/counters.

### 18.4. Encryption throughput bị giới hạn bởi CPU

Một VPN appliance không đủ CPU/crypto acceleration có thể tạo trần throughput khi traffic mã hóa, dù WAN còn dư. Dấu hiệu: CPU crypto/softirq cao, throughput chạm plateau theo packet size/cipher, không có policer exceed counters rõ, link utilization thấp. Cần kiểm telemetry VPN endpoint trước khi đòi ISP nâng CIR.

## 19. Wireshark/packet capture: chứng cứ có và giới hạn

Wireshark giúp thấy protocol, 5-tuple, TCP sequence/ACK/retransmissions, timestamps, IP DSCP/ECN và packet sizes tại **điểm đo cụ thể**. Nó không tự hiển thị **QoS class ID thực của switch**, parent shaper rate hay policer counters ở ISP nếu không có metadata/log tương ứng.

### 19.1. Chọn capture filter đủ rộng nhưng hợp pháp

~~~bash
# Ví dụ chỉ trên host/interface và peer đã được cấp phép
# Giới hạn số packets, snaplen để ưu tiên header metadata.
sudo tcpdump -ni eth0 -tttt -s 160 -c 120 \
  'host 192.0.2.10 and host 198.51.100.20 and (tcp or udp)'
~~~

**Giới hạn:** Filter này bỏ ICMP Packet Too Big, traffic qua NAT/outer VPN với IP khác và packet không đi interface `eth0`. Nếu đang tìm MTU, drop trước/ sau tunnel, cần thiết kế capture bổ sung phù hợp. Snaplen có thể cắt handshake/inner headers và packet capture có thể mất gói khi collector quá tải.

### 19.2. Display filters tham khảo

~~~text
# TCP / QUIC candidates, chọn đúng file & protocol
tcp.port == 443
udp.port == 443
tcp.stream == 3
quic

# TCP transport behavior
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
tcp.len > 0

# DSCP/ECN IPv4, khi field có trong bản Wireshark
ip.dsfield.dscp == 46
ip.dsfield.ecn == 3

# ICMPv4 Fragmentation Needed và ICMPv6 Packet Too Big
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
~~~

Đây là **Wireshark display filters**, **không** phải cú pháp capture filter của tcpdump. Các dòng bắt đầu bằng `#` ở block là lời chú thích cho người đọc, không phải biểu thức cần dán nguyên khối vào Wireshark; khi thử phải dán **từng biểu thức** không kèm chú thích. Tên field và logic dissector có thể khác theo phiên bản.

### 19.3. Phân tích TCP retransmission cần đủ hai chiều

Lọc một TCP stream:

~~~text
tcp.stream == 3
tcp.stream == 3 && tcp.analysis.retransmission
~~~

`tcp.stream` là index Wireshark gán trong **một file**; không phải global identifier. Nếu chỉ capture một chiều, thiếu ACK/reply hoặc bị SPAN drops, Wireshark Expert analysis có thể hiểu sai retransmission/reordering. Một TCP retransmission không chứng minh mạng bị QoS policer, bởi loss có thể ở host, Wi‑Fi, đường WAN hoặc capture.

### 19.4. Packet capture không đo queue delay trực tiếp ở thiết bị giữa đường

Timestamps ở hai capture points đồng bộ có thể giúp ước lượng thời gian packet đi qua một đoạn; nhưng cần clock sync đủ tốt, NAT matching, capture timestamp accuracy và offload awareness. Chỉ một capture phía client **không xác định được** packet nằm trong queue nào của WAN router. Muốn kết luận shaping/queueing, ghép **qdisc/queue counters**, receiver timing và RTT under load.

### 19.5. TCP window và bufferbloat nhìn qua capture

Một flow TCP có receiver window giảm về zero có thể bị app/receiver backpressure; một flow có RTT cao, retransmissions và cường độ packet lớn có thể gặp congestion. **Không coi TCP receive window zero như bằng chứng QoS policing**. Cần đọc server CPU/socket receive queue và ngữ cảnh ứng dụng.

### 19.6. Không suy line rate từ frame length một mình

GSO/TSO/GRO/LRO có thể khiến pcap trên host thấy buffers >1500 bytes dù NIC thật gửi frames phù hợp MTU. Không dùng `frame.len > 1500` để tự tuyên WAN chạy jumbo hay tunnel lỗi; xem `ethtool -k`, capture point và hardware counters.

## 20. TCP throughput: RTT, window, congestion control và BDP

**Bandwidth–Delay Product (BDP)** là lượng dữ liệu cần có “đang bay trên đường” để khai thác một capacity nhất định với RTT cho trước, trong mô hình đơn giản.

~~~text
BDP (bits)  = bandwidth (bit/s) × RTT (s)
BDP (bytes) = bandwidth (bit/s) × RTT (s) / 8
~~~

### 20.1. Ví dụ 100 Mb/s qua RTT 80 ms

~~~text
Bandwidth = 100,000,000 bit/s
RTT       = 0.080 s

BDP       = 100,000,000 × 0.080 / 8
          = 1,000,000 bytes ≈ 1 MB ≈ 0.954 MiB
~~~

Một TCP stream muốn khai thác ~100 Mb/s với RTT 80 ms cần **đủ bytes in flight**, chịu ràng buộc bởi congestion window, receiver window, send buffers, pacing và loss. Nếu effective window chỉ 256 KiB và RTT 80 ms, upper bound thô dựa trên cửa sổ:

~~~text
Throughput ≈ Window_bytes × 8 / RTT
           = 262,144 × 8 / 0.080
           ≈ 26.2 Mb/s
~~~

**Đây là mô hình xấp xỉ**, không phải công thức luôn dự đoán throughput của TCP implementation. Congestion control, ACK behavior, segmentation, app stalls và receiver autotuning có thể làm khác. Điều đáng chú ý: **một TCP stream ~25 Mb/s trên link 100 Mb/s** có thể do window/RTT mà không có policer 25 Mb/s nào.

### 20.2. Bảng phân biệt bottleneck

| Mẫu chứng cứ | Gợi ý | Cần đối chiếu |
| --- | --- | --- |
| RTT cao, receive window/cwnd nhỏ, một stream chậm, nhiều streams nhanh hơn | Per-connection transport window/CC | `ss -ti`, TCP_INFO, receive buffer, app write/read rate |
| Tổng nhiều streams vẫn cùng trần, shaper counters khớp | Aggregate rate limit | Parent shaper, policy class, receiver bytes/s và traffic nền |
| TCP retransmits tăng, policer exceed/drop counter tăng | Policing hoặc link congestion có liên quan | Đồng bộ timing, counter scope, capture ở các phía |
| Throughput thấp, TCP rcv window=0, receiver CPU/DB cao | Server/app backpressure | Socket queues, worker/DB metrics |
| TCP goodput tốt, HTTP download chậm | L7/proxy/content source/cache | HTTP TTFB/TTLB, backend latency, TLS handshake |
| UDP/QUIC loss khi datagrams lớn, TCP MSS-clamped tốt | PMTU/UDP path, QoS protocol differences | Outer MTU, ICMP PTB, QUIC DPLPMTUD, UDP socket drops |

### 20.3. Congestion control và pacing

Các thuật toán TCP congestion control như CUBIC/BBR (nếu đang được sử dụng) có logic khác nhau về window/pacing/bandwidth estimation. Một kết quả throughput thay đổi theo congestion control **không mặc nhiên** chứng minh QoS policer sai; trong khi quá trình thử này có thể thay số bytes in flight, loss pattern và queue occupancy. Không tự đổi congestion-control algorithm hoặc buffer sysctls trên production để thử khi chưa có change control.

### 20.4. TCP short flows và throughput

Một request tải 50 KB có thể hoàn tất trước khi TCP có cơ hội đạt steady-state bandwidth; đánh giá nó bằng “peak Mb/s” dễ vô nghĩa. Với ứng dụng web, quan tâm **DNS time, TCP connect, TLS time, TTFB, total response time và SLO** hơn tốc độ trung bình của một request nhỏ. Với file lớn hoặc backup, sustained throughput có ý nghĩa hơn.

## 21. QUIC, HTTP/2, gRPC và giới hạn ở tầng ứng dụng

### 21.1. HTTP/2/gRPC multiplexing và flow control

HTTP/2 cho phép nhiều streams trên một TCP connection, mỗi stream/connection có flow-control windows. Một gRPC stream bị chậm không nhất thiết do WAN:

- HTTP/2 stream window bị dùng hết nhưng app chưa đọc/increment.
- Server worker, serialization, DB, queue consumer chậm.
- Proxy/gateway có buffer, in-flight limit hoặc connection pool bão hòa.
- TCP receiver window nhỏ và kernel socket queue không được drain.
- TLS/app rate limit theo tenant hoặc API, không hiện tại `tc`.

Một TCP connection đạt 25 Mb/s với nhiều RPCs có thể là tổng; **không được** suy “mỗi RPC đều bị rate-limited 25 Mb/s”. Khi HTTPS mã hóa, Wireshark không tự thấy gRPC method/status; dùng telemetry endpoint hợp lệ.

### 21.2. QUIC/HTTP/3

QUIC dùng UDP, tích hợp congestion control/loss recovery, stream flow control và PMTU mechanisms. Một đường **TCP 443 tốt** chưa chứng minh UDP 443 giống đường hoặc QoS class. Một UDP policer/NetworkPolicy/ISP policy có thể khác TCP; một QUIC connection có thể được route qua proxy/CDN path khác.

Quan sát qlog/QUIC endpoint metrics khi được phép: bytes sent/received, ACK/loss, smoothed RTT, congestion window, pacing, flow control, PMTU probing, path migration và connection close codes. Trong encrypted QUIC pcap, chưa thể đọc HTTP/3 status/body nếu không có điều kiện giải mã hợp lệ.

### 21.3. Rate limit tầng ứng dụng

Ứng dụng/API gateway có thể dùng token bucket để trả **HTTP 429 Too Many Requests**, limit concurrent streams, response throttling hoặc quota theo account. Đây là **L7 rate limiting**, khác với network shaper/policer bit/s:

~~~text
Network policer:
  có thể drop/remark IP packets trên đường.
  App có thể thấy TCP retransmissions hoặc UDP loss.

API rate limiter:
  có thể trả HTTP 429/Retry-After hoặc chờ queue.
  TCP/TLS có thể hoàn toàn khỏe mạnh.
~~~

Đừng đổi TCP MSS hay WAN bandwidth để chữa 429 nếu access logs đã xác minh chính sách request quota. Ngược lại, một HTTP 504 có thể do backend chậm hoặc mạng có queue delay; cần log upstream timings và packet/queue evidence để phân biệt.

### 21.4. Tải file chịu ảnh hưởng disk/CPU/cache

Nếu copy file sử dụng disk I/O hoặc storage network bị nghẽn, app goodput thấp không bằng WAN bandwidth. So iperf3 synthetic traffic với application transfer và CPU/disk/network metrics ở cả hai đầu, nhưng nhớ synthetic traffic có thể dùng **port/QoS path khác**. Không chạy perf test làm đầy disk hay gây nghẽn production.

### 21.5. Khi DNS/TLS là nguồn chậm chứ không phải bandwidth

Một trang “chậm 5 giây” có thể chỉ do DNS resolution 3 giây, TLS handshake 1,5 giây và payload nhỏ. Đừng áp nhãn bandwidth limit nếu transfer phase gần như tức thì. Phân tích theo **thành phần thời gian** ở browser/curl/application traces:

~~~text
DNS lookup → TCP connect → TLS handshake
       → HTTP request queued → TTFB → body transfer
~~~

Một body download 1 KB không phải bài thử tốt để đánh giá capacity WAN. Một server phản hồi trễ rồi truyền 1 MB rất nhanh có thể có **backend latency** chứ không phải QoS starvation.

## 22. Quy trình chẩn đoán theo bằng chứng

~~~text
Người dùng báo chậm / gọi thoại giật / throughput thấp
                           |
                           v
          Xác định app, site, nhóm người dùng,
          chiều, protocol, cỡ dữ liệu, thời điểm
                           |
                           v
          Tách DNS/TCP/TLS/TTFB khỏi transfer rate
                           |
                           v
          Lập path và các điểm rate/QoS enforcement
          (Wi-Fi, switch, CE, VPN, ISP, cloud, app)
                           |
                           v
          Đọc link/counters/policy trước khi tạo tải
                           |
                           v
          Có hard cap/rate rõ ở đúng direction?
            | Có → so policy rate và counters delta
            | Chưa → xét TCP/window/queue/Wi-Fi/CPU
                           |
                           v
          Đo đối chứng an toàn:
          một vs nhiều streams, up vs down,
          wired vs wireless, low vs busy load
                           |
                           v
          Độ trễ/loss tăng theo tải?
            | Có → queueing/policing/PHY/receiver drops
            | Không → app/server/transport/cap hợp lệ
                           |
                           v
          Ghép 5-tuple/DSCP/queue counters/trace IDs
                           |
                           v
          Nêu nguyên nhân có chứng cứ + giới hạn dữ liệu
          + thay đổi tối thiểu được duyệt + rollback
~~~

### Mười bước thao tác thực địa

1. **Xác định nghiệp vụ:** App/URL/protocol, site, user cohort, hướng up/down, lỗi/tốc độ quan sát, SLO và khoảng thời gian. Ghi chính xác Mb/s, MB/s, data size và thời lượng.
2. **Tách các pha:** DNS/TCP/TLS/HTTP TTFB vs body transfer, file disk read/write, gRPC stream progress. Chậm “loading” không đồng nghĩa network bit rate thấp.
3. **Vẽ đường thật:** Client Wi‑Fi/wired → site edge → VPN/SD-WAN → ISP → cloud LB/proxy → backend. Ghi NAT, tunnel inner/outer, DSCP và enforcement point.
4. **Xem cấu hình hiệu lực:** NIC link speed/duplex, contract/CIR/PIR, parent/child QoS shaper/policer, queue/class mapping, IPv4/IPv6/UDP/TCP path, cloud quota.
5. **Lấy counter delta:** Byte/packet rate, PHY errors, per-class queued/sent/dropped/marked/exceed, NIC RX/TX drops, CPU/socket drops. Dùng cùng cửa sổ và đúng chiều.
6. **Đo latency/loss ít xâm lấn:** RTT baseline và under existing load, ứng dụng RTP/QUIC metrics khi có. Tránh ping flood hoặc speed test max trên đường nhạy cảm.
7. **Thiết kế test đối chứng:** One TCP stream vs approved multi-stream, forward vs reverse, wired vs Wi‑Fi hoặc low vs busy hours. Chỉ thay một biến và ghi biến phụ đổi theo.
8. **Đối chiếu transport/app:** TCP `ss -ti`/retrans/window/RTT, UDP datagram loss vs receiver drops, QUIC qlog, HTTP timings/429/502/504, server CPU/disk, proxy logs.
9. **Xác nhận bottleneck:** Gắn rate plateau với policy/interface/class/queue **cụ thể** và counter tăng đúng thời điểm, hoặc bác bỏ nếu bằng chứng chuyển sang TCP/app/PHY.
10. **Bàn giao và xác minh:** Đề xuất rule/policy/queue/PHY fix tối thiểu có owner, phê duyệt và rollback; đo lại cùng nguồn/đích/tải/SLO. Không sửa nhiều biến cùng lúc.

### 22.1. Cấu trúc bảng chứng cứ

| Kiểm tra | Dữ liệu | Bằng chứng dương tính | Điều chưa chứng minh |
| --- | --- | --- | --- |
| NIC local | Speed/duplex/errors | Link chỉ negotiate 100M | WAN không có giới hạn khác |
| QoS class | Rate/counter delta | Parent shaper 25M sent và overlimits tăng | Toàn ISP rate limit |
| Receiver throughput | iperf3 / app | 24M sustained trong điều kiện test | Port/flow khác cũng 24M |
| RTT under load | Ping/transport RTT | p95 tăng từ 15→170ms khi upload | Queue nào chứa delay |
| Queue drops | Device tc/policy counters | Bulk class drops tăng trùng tải | Drops gây 100% user errors |
| App log | HTTP trace/status | HTTP 429 do tenant quota | Network chưa từng nghẽn |
| Cross-node/overlay | Inner/outer counters | Outer VPN CPU 100% | ISP policer đang hoạt động |

Các số liệu giả định là minh họa cho kiểu evidence. Báo cáo phải gắn **timestamp, đơn vị, direction, traffic class và capture/tool version** với mỗi kết luận.

## 23. Mười hai tình huống thực tế có lời giải

### Tình huống A — Parent shaper 25 Mb/s, user tưởng ISP 200 Mb/s bị lỗi

**Bối cảnh giả định:** Site WAN được hợp đồng 200/200 Mb/s. Ba người đồng thời upload, tổng đo tại client quanh 24–25 Mb/s. Download nhiều luồng vẫn hơn 150 Mb/s.

**Bằng chứng:** CE router egress policy gắn đúng uplink có `parent shaper 25M`. Trong 60 giây lỗi, sent bytes delta tương ứng ~25 Mb/s, shaper overlimit/backlog tăng; ISP ingress có lưu lượng cùng mức, PHY counters không lỗi.

**Nhận định:** **Giới hạn tổng upload ở CE là giả thuyết được hỗ trợ mạnh**, không phải tự suy ISP cap. Xác minh owner/purpose policy; nếu mức 25M không đúng mục tiêu cần change request cho đúng uplink, giữ voice priority/headroom và rollback.

### Tình huống B — Policer per traffic class gây mất UDP video

**Bối cảnh:** Video conference UDP mượt lúc đầu, sau đó loss/jitter tăng khi cùng subnet phát burst; file transfer TCP ít ảnh hưởng.

**Bằng chứng:** Classifier đánh dấu video sai vào class có policer 5 Mb/s. Counters `exceed/drop` tăng trùng các khoảng người dùng báo giật, trong khi tổng WAN utilization chỉ 40%.

**Nhận định:** **Per-class policing** giải thích vì sao link chưa đầy mà video bị drop. Cần xác minh mapping/entitlement cho video và đánh giá điều chỉnh classifier/policer theo policy. Không vô hiệu hóa QoS toàn site.

### Tình huống C — TCP một luồng 25 Mb/s, bốn luồng 95 Mb/s vì RTT/window

**Bối cảnh:** WAN path 100 Mb/s, RTT 80 ms; `iperf3 -P 1` đạt 25 Mb/s, `-P 4` tổng ~95 Mb/s ở lab.

**Bằng chứng:** Receiver window/effective in-flight data của một flow khoảng 256 KiB, ước lượng window-limited ~26 Mb/s; không có policer exceed hoặc parent shaper 25M; link counters đạt ~95 khi bốn streams.

**Nhận định:** Không có chứng cứ aggregate 25 Mb/s cap. **Window/RTT hoặc per-flow transport behavior** là hướng ưu tiên; so TCP_INFO, autotuning, server app/drain rate. Không yêu cầu ISP tăng CIR vì một stream chậm.

### Tình huống D — Bufferbloat: tốc độ ổn nhưng call giật

**Bối cảnh:** Backup saturates upload ~25 Mb/s trong khi thoại/remote desktop tăng RTT p99 từ ~20 lên >200 ms.

**Bằng chứng:** Egress queue backlog/sojourn time tăng khi backup chạy, voice traffic bị xếp cùng bulk hoặc scheduler không đủ bảo vệ. Throughput backup giữ gần 25 Mb/s, packet loss có thể thấp.

**Nhận định:** **Queue delay under load** là nghi vấn mạnh. Cần đo application RTP jitter và queue metrics; đánh giá AQM/flow fairness/QoS classification trong thay đổi được phê duyệt. Không tăng WAN rate vô điều kiện hoặc coi “loss thấp” là hết nghẽn.

### Tình huống E — Wi‑Fi báo PHY 866 Mb/s nhưng download chỉ 40 Mb/s

**Bối cảnh:** Một nhân viên dùng Wi‑Fi thấy negotiated 866 Mb/s; file transfer được ~40 Mb/s, RTT dao động. Cùng laptop khi dùng cáp được ~170 Mb/s tới cùng lab server.

**Bằng chứng:** AP telemetry ghi channel busy rất cao, nhiều retries, roaming và client RSSI/SNR không tốt; wired test cùng site/WAN nhanh hơn. WAN QoS counters không bị cap 40M.

**Nhận định:** **RF/airtime/roaming** là nghi vấn hơn WAN shaper. Kiểm placement/channel/interference/client power-save theo quy trình WLAN; không tự set DSCP EF cho mọi traffic.

### Tình huống F — Interface chỉ lên 100 Mb/s thay vì 1 Gb/s

**Bối cảnh:** Switch access port của một máy backup thương lượng 100 Mb/s, file transfer đạt khoảng 90–95 Mb/s bất chấp WAN 500 Mb/s.

**Bằng chứng:** Cả hai đầu NIC/switch port show 100M, link flaps/FCS errors xảy ra sau thay cáp; app server/CPU không giới hạn.

**Nhận định:** Có **local link bottleneck** và dấu hiệu PHY/cable cần kiểm. Sửa cáp/port theo maintenance, đo lại link negotiation và FCS delta; không đổi iperf parallel streams hoặc tăng ISP gói cước.

### Tình huống G — UDP test 15 Mb/s loss vì receiver buffer, không phải WAN

**Bối cảnh:** iperf3 UDP lab gửi 15 Mb/s qua một path có capacity cao; receiver báo 8% datagram loss trong khi router counters sạch.

**Bằng chứng:** Kernel `UdpRcvbufErrors` và socket drops tăng trên receiver, process CPU pinned, input socket queue không được đọc kịp; capture tại receiver NIC thấy phần lớn datagrams tới.

**Nhận định:** **Receiver processing/buffer** là nguyên nhân có chứng cứ mạnh. Tối ưu consumer/CPU/packet rate và socket setup theo owner; không gọi đó là ISP policing nếu network hops không drop.

### Tình huống H — Cloud VM đạt giới hạn pps trước khi hết Mb/s

**Bối cảnh:** Workload phát nhiều UDP datagrams nhỏ, throughput chỉ 40 Mb/s nhưng thấy loss; một workload TCP với packets lớn đạt vài trăm Mb/s.

**Bằng chứng:** Cloud instance/virtual NIC telemetry báo packet-rate quota/throttling, CPU softirq cao hoặc vNIC drops khi packets/s lên ngưỡng; bitrate total thấp hơn bandwidth quota.

**Nhận định:** Giới hạn **pps/instance/CPU**, không nhất thiết bit-rate cap WAN. Kiểm hạn mức nền tảng, data plane và cấu hình ứng dụng batching; không chỉ tăng Mbps shaper.

### Tình huống I — VPN outer DSCP mất ưu tiên của cuộc gọi thoại

**Bối cảnh:** RTP voice inner packets có DSCP EF nhưng trên ISP underlay bị xếp best effort, voice jitter tăng khi backup qua VPN.

**Bằng chứng:** Header-only capture ở tunnel ingress cho thấy inner DSCP EF; outer encrypted packet mang DSCP CS0. WAN edge class counters ghi traffic VPN bulk và thoại cùng queue, drops/latency tăng theo tải.

**Nhận định:** **Trust/remark/tunnel marking** là hướng chính, không phải ứng dụng quên gắn DSCP. Thiết kế mapping outer DSCP với tổ chức/ISP và kiểm trong thay đổi được phép; không giải mã user media để xác minh QoS.

### Tình huống J — HTTP 429 khiến tốc độ API thấp nhưng WAN khỏe

**Bối cảnh:** Client gọi hàng nghìn requests/giây, bị “tốc độ chậm” dù TCP throughput không cao. `iperf3` tới server lab được duyệt qua cùng edge ổn.

**Bằng chứng:** Gateway logs trả `429 Too Many Requests` cho tenant, có `Retry-After`; network queue drops và TCP retransmissions không tăng; backend còn capacity.

**Nhận định:** Đây là **API quota/rate limiting tầng L7**, không phải network shaper bit/s. Cần đối chiếu entitlement/client retry-backoff, không mở firewall/đổi DSCP hoặc tăng WAN bừa bãi.

### Tình huống K — ISP aggregate cap hay cloud egress cap?

**Bối cảnh:** Một VM cloud truyền về site được tối đa 50 Mb/s; nhiều site khác nhận từ cùng VM cũng bị tổng hạn mức 50 Mb/s, nhưng site download từ một nguồn độc lập đạt 200 Mb/s.

**Bằng chứng:** Cloud instance egress quota/burst credits chạm giới hạn và telemetry throttling tăng trùng thời điểm; CE/ISP tại site không có shaper 50M và các nguồn khác chạy nhanh.

**Nhận định:** Nghi **cloud instance/vNIC outbound constraint**, không quy cho ISP site. Dùng quota và telemetry chính thức theo dịch vụ cloud thật, đánh giá nâng instance class/kiến trúc sau phê duyệt.

### Tình huống L — SD-WAN failover làm upload giảm và QoS class đổi

**Bối cảnh:** Sau failover sang LTE, remote users tải lên giảm từ 80 xuống 12 Mb/s; video conference loss tăng, download vẫn tương đối ổn.

**Bằng chứng:** Path telemetry cho thấy active transport chuyển từ fiber lên LTE với uplink provisioned thấp; policy tunnel mới remark DSCP và queue class khác. Các timestamps khớp sự kiện failover.

**Nhận định:** Đường/entitlement và QoS của **failover path** khác đường chính. Kiểm xem sự kiện là expected behavior hay misconfiguration theo thiết kế SLA. Không sửa primary tunnel hoặc tăng TCP timeout trước khi đánh giá active path.

## 24. Mẫu báo cáo và đánh giá độ chắc chắn

~~~text
Sự cố/nghiệp vụ, user/site cohorts và mức độ ảnh hưởng: ...
Ngày giờ/múi giờ, lịch sử thay đổi QoS/ISP/tunnel: ...
Client/server/app, hostname, DNS/route và protocol thật: ...
Nguồn/đích, 5-tuple, TCP/UDP/QUIC và traffic class: ...
Upload hay download (theo client), direction ở từng device: ...
Mạng wired/Wi-Fi/VPN/SD-WAN/cloud, active path ID: ...
Interface link speed/duplex và contracted CIR/PIR: ...
Parent/child shaper, policer, burst, QoS scheduler, DSCP map: ...
Policy revision và nơi thực thi hiệu lực: ...
Giờ ít tải: bytes/s, packets/s, RTT/p95/p99, jitter/loss: ...
Giờ có tải: same metrics, background utilization: ...
Counter T0/T1: bytes, queue overlimits, drops, marks: ...
Source của counter, counter reset/rollover, sampling interval: ...
TCP test: iperf version, -P, -t, -R, receiver throughput: ...
UDP test: -b target, receiver bitrate/loss/jitter, socket drops: ...
Linux: tc/ss/ethtool/IP counters hoặc Windows equivalents: ...
Wi-Fi PHY/RSSI/SNR/retries/airtime hoặc Ethernet CRC/FCS: ...
VPN outer/inner bits, tunnel CPU/MTU, DSCP mapping: ...
Cloud instance pps/bandwidth/burst limits nếu liên quan: ...
Packet captures: interface, DSCP/ECN, TCP sequence/timing: ...
Application logs: DNS/TCP/TLS/TTFB/HTTP status/gRPC status: ...
Phép thử so cùng điều kiện và biến được thay duy nhất: ...
Giả thuyết 1, bằng chứng hỗ trợ/phản bác: ...
Giả thuyết 2, bằng chứng hỗ trợ/phản bác: ...
Root cause đã chứng minh hoặc vùng chưa đủ chứng cứ: ...
Khuyến nghị tối thiểu, người duyệt, rollback: ...
Kết quả đo xác minh sau thay đổi theo cùng SLO: ...
~~~

### 24.1. Mức độ chắc chắn nên trình bày cụ thể

| Cấp kết luận | Ví dụ câu viết | Chứng cứ cần bổ sung nếu chưa đủ |
| --- | --- | --- |
| **Quan sát** | “Receiver nhận ~24 Mb/s trong test 10 giây, upload C→S.” | Chưa chỉ ra nguyên nhân |
| **Giả thuyết** | “Có thể có shaper ~25 Mb/s trên WAN egress.” | Policy config/counter delta tại đúng interface |
| **Bằng chứng mạnh** | “Shaper 25M active, counter sent ~25M và overlimits tăng cùng lúc.” | Đối chứng traffic class/path khác |
| **Xác minh sau sửa** | “Sau change approved, cùng test đạt 80M; queue delay giảm theo SLO.” | Theo dõi bền vững và tác động tới traffic khác |

Không nói “ISP throttling đã xác nhận” chỉ vì speed test hiển thị 25 Mb/s. Cũng không nói “QoS khỏe” chỉ vì interface utilization trung bình 30% khi vẫn có per-class drops hoặc microbursts.

### 24.2. Quy tắc an toàn khi kiểm thử

- Chỉ chạy `iperf3`/UDP/packet capture tới **peer do tổ chức sở hữu hoặc cấp quyền**, đúng giờ/khung tải được duyệt.
- Không bão hòa WAN production, không mở listener ra Internet, không dùng flood, packet generator tốc độ cao hoặc port scanning.
- Không sửa `tc`, DSCP, firewall, routing, NIC speed/duplex, MTU, congestion control hoặc cloud quotas trong bước **chẩn đoán đọc-only**.
- Nếu cần đổi shaper/policer, xác định tác động từng class, voice/video QoS, không tạo starvation, có kế hoạch rollback và đánh giá sau thay đổi.
- Thống kê/capture có thể chứa topology, IP private, user identity, DNS, HTTP headers hoặc payload; chỉ lưu phần cần, che secrets, dùng retention và quyền truy cập phù hợp.
- Để tránh báo lỗi do chính bài test, **ghi mức tải tạo ra** và dừng nếu thấy ảnh hưởng người dùng hoặc vượt ngưỡng đã thỏa thuận.

## 25. Câu hỏi tự kiểm tra

**Câu 1.** NIC hiển thị `1 Gb/s`, nhưng ứng dụng chỉ tải 20 Mb/s. Có thể kết luận ISP cap 20 Mb/s không?

**Đáp án:** Không. 1 Gb/s thường là tốc độ link local, còn path có WAN/VPN/QoS, TCP/RTT, app/CPU/disk bottlenecks. Cần đo từng điểm và traffic class.

**Câu 2.** 100 Mb/s tương đương bao nhiêu MB/s trước overhead?

**Đáp án:** `100 ÷ 8 = 12,5 MB/s`. Application goodput thường thấp hơn vì overhead và điều kiện path.

**Câu 3.** Một flow TCP đạt 25 Mb/s, bốn flows tổng 95 Mb/s. Điều này loại trừ chắc chắn mọi rate cap không?

**Đáp án:** Không. Nó không phù hợp **aggregate cap cứng 25 Mb/s trên đúng tập flows đang đo**, nhưng vẫn có thể có per-flow policies/RTT/window, QoS class hoặc giới hạn ở rate khác.

**Câu 4.** Shaper khác policer về cơ chế chính thế nào?

**Đáp án:** Shaper thường **queue/delay** để phát theo tốc độ; policer thường **drop/remark** traffic vượt rate/burst profile. Cả hai có thể tác động throughput/loss tùy triển khai.

**Câu 5.** Khi `tc -s` báo `overlimits` tăng, có phải số gói bị drop không?

**Đáp án:** Không. Ở nhiều qdisc shaping, overlimits phản ánh packet bị trì hoãn vì rate/token constraints; đọc riêng `dropped` và semantics qdisc.

**Câu 6.** Trong token bucket lý tưởng, vì sao test 100 ms có thể vượt CIR trung bình?

**Đáp án:** Token đã tích trong bucket cho phép burst theo `r×Δt+B`; kết quả còn phụ thuộc packetization/bucket/implementation.

**Câu 7.** Interface utilization trung bình 30% có loại trừ congestion không?

**Đáp án:** Không. Có thể có microbursts, per-class shaper/policer, queue drops, giới hạn pps hoặc bottleneck ở hop khác.

**Câu 8.** DSCP EF có giá trị decimal bao nhiêu? Có đảm bảo voice luôn ưu tiên không?

**Đáp án:** EF là **46**. DSCP chỉ có hiệu lực theo QoS trust/remark/scheduler tại từng domain; không bảo đảm end-to-end.

**Câu 9.** ECN CE bit được quan sát có đồng nghĩa packet đó đã bị drop không?

**Đáp án:** Không. CE là congestion marking khi cơ chế hỗ trợ, khác packet drop. Transport endpoint phải xử lý thông tin theo protocol.

**Câu 10.** Voice giật khi backup chạy nhưng aggregate throughput vẫn gần 25 Mb/s và RTT tăng. Nên nghi gì?

**Đáp án:** Queue delay/bufferbloat, QoS classification/scheduling, airtime hoặc per-class bottleneck. Cần queue counters, RTP jitter/loss và baseline RTT dưới tải.

**Câu 11.** Vì sao upload/download cần đo tách?

**Đáp án:** Có thể khác provisioned rate, egress interface/QoS, route, NAT, tunnel, host receive/sender limits. “Download 200M” không nói upload 200M.

**Câu 12.** `iperf3 -R` dùng để làm gì?

**Đáp án:** Đảo chiều **data sender** (server gửi về client) trong test; vẫn cần giải thích endpoint/path thực và kiểm tải được phép.

**Câu 13.** Một phép `iperf3 -P 4` mạnh hơn `-P 1` chứng minh gì?

**Đáp án:** Trong điều kiện đo, nhiều streams đạt aggregate cao hơn một stream. Nó gợi ý per-flow/window/CC behavior, không tự xác định ISP hay server là nguyên nhân.

**Câu 14.** UDP sender `-b 10M` có nghĩa receiver chắc chắn nhận 10 Mb/s không?

**Đáp án:** Không. Bên gửi chủ động nhắm mức 10M; cần xem receiver bitrate/loss, network và socket/kernel drops.

**Câu 15.** `UdpRcvbufErrors` tăng cùng lúc UDP receiver loss. Có chứng minh ISP policer không?

**Đáp án:** Không; nó gợi ý receive socket buffer pressure ở endpoint. Cần thêm counters/capture ở NIC và hop khác.

**Câu 16.** RTT 15→200 ms khi upload nhưng không có nhiều loss là biểu hiện của gì?

**Đáp án:** Có thể là queue backlog/bufferbloat. Cần đối chiếu loaded latency, queue occupancy/sojourn delay, shaper và các nguồn app khác.

**Câu 17.** Một path 100 Mb/s với RTT 80 ms có BDP bao nhiêu?

**Đáp án:** `100e6×0,08/8 = 1.000.000 byte` ≈1 MB (thập phân), ~0,954 MiB.

**Câu 18.** Effective TCP window 256 KiB và RTT 80 ms tạo upper bound xấp xỉ bao nhiêu?

**Đáp án:** `262.144×8/0,08 ≈ 26,2 Mb/s`, trước các giới hạn transport/app khác.

**Câu 19.** HTTP 429 và network policer drop khác nhau thế nào?

**Đáp án:** 429 là HTTP application/API quota response; network policer có thể drop/remark IP packets. TCP/TLS vẫn hoạt động khi API trả 429.

**Câu 20.** Tại sao tunnel VPN có thể làm inner goodput thấp hơn shaper outer rate?

**Đáp án:** Outer headers/crypto metadata/padding và retransmission dùng thêm bytes; shaper thường tính ở một tầng/chiều xác định, không tự bằng payload ứng dụng.

**Câu 21.** DSCP inner EF nhưng outer encrypted VPN là CS0. Điều này có thể gây gì?

**Đáp án:** WAN router có thể phân loại voice như best-effort nếu dựa trên outer DSCP; cần đánh giá tunnel trust/marking và QoS class mapping, không tự đọc nội dung voice.

**Câu 22.** Cloud virtual NIC báo 10 Gb/s, có bảo đảm VM egress đạt 10 Gb/s không?

**Đáp án:** Không. Instance/ENI quotas, pps limits, burst credits, CPU/virtual appliances và path còn hạn chế.

**Câu 23.** Wi‑Fi PHY 866 Mb/s có nghĩa TCP app goodput 866 Mb/s không?

**Đáp án:** Không. Wi‑Fi airtime contention, retries, MAC overhead, signal/interference và WAN/app khác giới hạn.

**Câu 24.** `tcp.analysis.retransmission` trong Wireshark có chứng minh network QoS drop không?

**Đáp án:** Không. Đó là heuristic dựa trên packet đã capture; loss/reorder, capture drops, offloads hoặc endpoint/network đều có thể tạo dấu hiệu.

**Câu 25.** Một shaper 25M parent, child bulk class ghi “bandwidth 100M”. Bulk có thể liên tục vượt 25M qua parent đó không?

**Đáp án:** Thông thường không ở sustained rate cho traffic cùng hướng/parent; child bandwidth không vượt hard parent cap, ngoài biến thể burst/cách tính đơn vị và policy khác.

**Câu 26.** Một link chỉ 40% tổng utilization nhưng video class policer đang drop. Có mâu thuẫn không?

**Đáp án:** Không. Policer per class có thể drop traffic vượt class limit dù link aggregate còn dư.

**Câu 27.** Nếu packet capture tại host thấy `frame.len > MTU`, có chắc frame quá MTU đi ra dây không?

**Đáp án:** Không. TSO/GSO/GRO/LRO, điểm capture và tunnel encapsulation có thể làm kích thước quan sát khác on-wire.

**Câu 28.** Khi nào được phép kết luận “QoS policy là nguyên nhân được chứng minh”?

**Đáp án:** Khi match đúng flow/class/direction/enforcement point, policy rate/scheduler/drop behavior có counter delta phù hợp cùng lúc lỗi, đã loại trừ hoặc phân tách đối chứng quan trọng và phép thay đổi/đo xác nhận không trái quyền.

## 26. Bài tập thực hành tổng hợp

Trong **lab hoặc môi trường đo được phê duyệt**, dựng một client C, server thử nghiệm S và gateway G có thể đọc được interface/QoS counters. Không chỉnh production traffic bằng iperf3 max rate; chỉ dùng mức tải, thời lượng và protocol nằm trong giới hạn đã thống nhất.

### Bài A — Phân biệt trần tổng và per-flow

Thực hiện **một TCP stream** và **nhiều TCP streams ở mức tải được phép**, ghi throughput theo từng interval ở **receiver**, RTT, host CPU, TCP `ss -ti` và gateway interface byte counters. Trình bày ít nhất hai giả thuyết cho trường hợp `-P 1` thấp hơn tổng `-P 4`; dùng BDP/receiver window để kiểm một giả thuyết.

### Bài B — Đọc shaper, policer và queue

Với một policy mô phỏng hoặc kết quả `tc -s` đã làm sạch, xác định parent rate, child class, `Sent`, `overlimits`, `drops` và `backlog`. Tính delta bytes/s theo hai mốc, đánh dấu chỗ nào thể hiện **shaping delay** và chỗ nào có **packet drop**. Không gọi `overlimits` là số packet lost.

### Bài C — Latency under load

So một số RTT samples nền thấp với cùng endpoint khi có **traffic tải sẵn đã được duyệt**. Ghi median/p95 nếu có đủ mẫu, queue counters và mức tải nền, sau đó nêu vì sao throughput giữ gần constant nhưng ứng dụng thoại vẫn giật. Không tạo traffic flood để làm đầy queue.

### Bài D — DSCP và tunnel

Trên trace header-only hoặc packet timeline mô phỏng, so **inner DSCP** của ứng dụng thoại với **outer DSCP** của encrypted VPN tunnel và class counters của WAN. Chỉ ra **nơi tin cậy/remarking** có thể làm mất QoS và đề xuất phép đo xác nhận không cần giải mã user payload.

### Bài E — Không phải mạng: so HTTP và iperf3

Ứng dụng HTTP gặp response delay, nhưng TCP network probe đến lab server (được phép) hoạt động tốt. Ghép DNS/TCP/TLS/TTFB/body transfer, HTTP 429/502/504 và backend CPU/DB logs để phân biệt L7 bottleneck với bit-rate cap. Lưu ý synthetic test có thể dùng QoS class khác và không phải bằng chứng toàn đường.

### Bài F — Báo cáo root cause có thể bác bỏ

Tạo ma trận gồm ít nhất ba giả thuyết: **aggregate shaper/policer**, **TCP window/RTT**, **receiver/app bottleneck**. Với mỗi giả thuyết:

1. Viết **quan sát kỳ vọng** ở receiver, gateway queue và TCP/host metrics.
2. Chọn một **phép kiểm tra ít tác động** có thể bác bỏ nó.
3. Ghi source/target IP, protocol, direction, số streams, traffic class, khoảng thời gian và đơn vị Mb/s/MB/s.
4. Nêu evidence còn thiếu nếu không có quyền đọc policy/counters.
5. Đề xuất phương án thay đổi **một biến**, có owner/phê duyệt/rollback và kiểm chứng SLO.

**Điều kiện đạt:** Người học phân biệt được **link speed so với goodput**, **shaping so với policing**, **congestion/queueing so với rate cap**, **DSCP marking so với QoS forwarding behavior**, **TCP window/RTT so với băng thông tổng**, và **network bottleneck so với rate limit ứng dụng**. Kết luận phải gắn với **đúng chặng, chiều, class, thời điểm và nguồn số liệu**, không chỉ dựa trên một biểu đồ tốc độ hoặc một kết quả speed test.
