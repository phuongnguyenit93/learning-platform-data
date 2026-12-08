# Nhận diện nghẽn hàng đợi, bufferbloat và độ trễ tăng dưới tải

Một văn phòng có đường Internet được quảng bá 100 Mb/s. Khi không ai tải dữ liệu, gọi video, SSH và truy cập ứng dụng đều phản hồi nhanh. Nhưng cứ đến lúc máy sao lưu đẩy dữ liệu lên cloud, cuộc gọi thoại giật, thao tác SSH phản hồi chậm vài giây, trong khi bài đo throughput vẫn báo gần tốc độ hợp đồng. Có phải DNS, server, router hay “băng thông không đủ”? Một khả năng quan trọng là **hàng đợi ở điểm nghẽn giữ quá nhiều packet**, khiến độ trễ tăng mạnh **dưới tải**: hiện tượng thường gọi là **bufferbloat**.

Bài thuộc chương **Hiệu năng mạng** trong module **NETWORK_TROUBLESHOOTING**. Mục đích là chẩn đoán có hệ thống từ triệu chứng và phạm vi ảnh hưởng tới IP/routing, TCP/UDP, TLS/HTTP; dùng phép đo, packet capture và log để khoanh vùng nguyên nhân, **không sửa MTU, QoS hoặc đổi thiết bị theo phỏng đoán**.

> **Môi trường minh họa:** Các IP `192.0.2.10`, `198.51.100.20`, `203.0.113.50` và tên `app.lab.test` là địa chỉ/tên tài liệu, không phải máy kiểm thử có thật. Các số đo và log trong bài đều **giả lập**. Đo hiệu năng có thể chiếm băng thông hoặc làm tăng trễ của người dùng khác: chỉ kiểm host được cấp quyền, đặt giới hạn tải/thời gian và có cửa sổ vận hành phù hợp; các lệnh quan sát là read-only, lệnh tạo tải chỉ dành cho lab hoặc kế hoạch thử đã được duyệt.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **throughput, goodput, latency, RTT, jitter, packet loss**, serialization delay và **queueing delay**; hiểu vì sao “đạt tốc độ cao” không đồng nghĩa “phản hồi nhanh”.
2. Mô tả **bottleneck**, hàng đợi, **bufferbloat**, buffer underrun, **tail drop**, head-of-line delay, active queue management (AQM) và scheduling/fairness.
3. Tính thời gian cần để truyền một gói hoặc xả lượng dữ liệu tồn đọng ở đường ra; dùng **bandwidth-delay product (BDP)** để hiểu một buffer quá sâu có thể giữ nhiều giây dữ liệu.
4. Thiết kế **ma trận latency nền và latency khi tải** theo hai hướng upload/download, nhiều nguồn/đích và điều kiện DNS, VPN, Wi-Fi, TCP/QUIC/HTTP giống nhau.
5. Dùng `ping`, `mtr`/`traceroute`, `iperf3` trong phạm vi được phép, `ss -ti`, `tc -s qdisc`, `ip -s link`, `ethtool -S`, Windows PowerShell và Wireshark để thu bằng chứng.
6. Phân biệt queueing/bufferbloat với **link loss, Wi-Fi airtime contention, CPU saturation, shaping/policing, PMTU issues, server backpressure, TLS/HTTP/backend** và ICMP rate limiting.
7. Đọc đúng số liệu AQM như **fq_codel, CAKE, ECN** mà không coi mọi drop là sự cố; đề xuất biện pháp chỉ sau khi xác nhận vị trí bottleneck và kiểm hậu quả với dịch vụ thật.

## 2. Độ trễ không phải một đại lượng đơn lẻ

### 2.1. Bốn thành phần thường gặp

Thời gian một packet đi từ A đến B thường được phân tích gần đúng thành:

```text
One-way delay ≈ processing delay
              + queueing delay
              + serialization/transmission delay
              + propagation delay
              (+ overhead của tunnel, medium access, thiết bị khác)

RTT ≈ one-way A→B + thời gian peer tạo phản hồi + one-way B→A
```

- **Propagation delay:** thời gian tín hiệu di chuyển trên môi trường truyền, phụ thuộc khoảng cách, vật liệu và topology; tăng tải không tự làm khoảng cách dài ra.
- **Serialization/transmission delay:** thời gian để đặt các bit của một packet lên link với tốc độ nhất định. Trên link thấp tốc hoặc có frame lớn, một packet phải chờ packet đang được gửi.
- **Processing delay:** host, router, firewall, proxy, crypto hoặc NIC xử lý packet; CPU cao có thể làm tăng.
- **Queueing delay:** packet phải xếp hàng khi tốc độ packet vào tạm vượt khả năng phục vụ của chặng ra. Đây là phần có thể tăng từ vài ms lên hàng trăm ms/giây khi buffer lớn và gần đầy.

**RTT không đo riêng hàng đợi**; nó còn gồm thời gian bên nhận tạo phản hồi (như ICMP, TCP ACK, HTTP) và cả **đường trở về**. Khi RTT tăng dưới tải, phải loại trừ CPU của điểm đo, ICMP bị giảm ưu tiên, thay đổi route, Wi-Fi retry và endpoint thực tế khác trước khi kết luận bufferbloat.

### 2.2. Các chỉ số không thể thay thế nhau

| Chỉ số | Ý nghĩa | Ví dụ cần tránh |
|---|---|---|
| **Throughput** | Lượng dữ liệu qua đoạn mạng trên đơn vị thời gian, tùy lớp đo | 95 Mb/s ≠ ứng dụng có RTT thấp |
| **Goodput** | Dữ liệu hữu ích tới ứng dụng trên đơn vị thời gian, không tính overhead/retry | iperf TCP bitrate ≠ tốc độ nghiệp vụ HTTP |
| **Latency/RTT** | Thời gian phản hồi một probe hay request | RTT ICMP ≠ TTFB HTTP |
| **Jitter / biến thiên trễ** | Độ thay đổi delay giữa các mẫu/packet; phải nói rõ định nghĩa | p95–p50 RTT ≠ RFC-style RTP interarrival jitter |
| **Packet loss** | Packet không đến tại một điểm so sánh được xác nhận | TCP retransmission rate ≠ loss rate tuyệt đối |
| **Queue backlog** | Số packet/byte đang chờ trong hàng đợi ở thời điểm đo | Bằng 0 trong snapshot ≠ không từng có burst |
| **Queue drops/marks** | Packet bị loại hoặc được đánh dấu congestion | Một AQM drop có thể là tín hiệu điều khiển mong đợi |

Đọc cả **p50, p95, p99, max** và số mẫu. Trung bình RTT 30 ms có thể che các spike 800 ms gây mất tiếng trong cuộc gọi. Một vài mẫu không đủ ước lượng p99 đáng tin; báo cửa sổ và phương pháp lấy mẫu.

### 2.3. Baseline vs latency dưới tải

Giả sử một client cùng đường tới cùng đích:

| Điều kiện (mô phỏng) | RTT p50 | RTT p95 | RTT cao nhất | Loss trên phép ping |
|---|---:|---:|---:|---:|
| Không tải đáng kể | 18 ms | 26 ms | 31 ms | 0/60 |
| Upload được kiểm soát | 210 ms | 590 ms | 850 ms | 1/60 |
| Download được kiểm soát | 42 ms | 90 ms | 150 ms | 0/60 |

Dữ liệu trên gợi ý **độ trễ nhạy mạnh với upload**. Delta p50 khi upload là `210 − 18 = 192 ms`, nhưng không thể nói 192 ms chắc chắn *chỉ* do một hàng đợi nếu chưa xác định route, ICMP policy và thiết bị tạo tải. Hướng có trễ lớn nhất trong phép thử thường đáng ưu tiên kiểm **egress queue tương ứng**.

## 3. Nghẽn hàng đợi, bufferbloat và packet loss

### 3.1. Một hàng đợi được hình thành thế nào?

```text
                Arrival rate tạm thời > Service rate
                                |
Client/servers --> [Router/firewall: QUEUE] --> Link ra 20 Mb/s --> Internet
                          |
                 Packet đợi tới lượt
                 /            \
        Độ trễ queue tăng      Buffer đầy -> drop/mark
```

Khi lượng dữ liệu tới chặng ra trong một khoảng vượt tốc độ phục vụ, packet phải chờ. Queue nhỏ và tồn tại ngắn **không phải lỗi**: nó hấp thụ burst bình thường. Nhưng nếu buffer được phép duy trì **rất sâu** trong khi giao thức gửi liên tục, packet tương tác thời gian thực đứng sau lượng dữ liệu bulk và latency tăng lớn.

### 3.2. Bufferbloat chính xác hơn “đường đang bận”

**Bufferbloat** là độ trễ xếp hàng quá mức, thường xuất hiện khi các buffer/hàng đợi lớn, bị duy trì đầy đáng kể dưới tải và hệ thống không chủ động kiểm soát độ trễ/nhường lượt hiệu quả. Có thể đi kèm throughput cao, không cần có packet loss rõ rệt. Nó khác tình huống **link bận một cách hữu ích nhưng queue latency vẫn thấp** nhờ scheduling/AQM.

- **Congestion:** tải muốn sử dụng tài nguyên vượt hoặc sát khả năng phục vụ; có thể dẫn đến queue, drop/mark hoặc giảm throughput.
- **Queueing:** cơ chế chờ do chênh arrival/service rate; một lượng chờ nhỏ là bình thường.
- **Bufferbloat:** queueing delay lớn và kéo dài không cần thiết, làm xấu tương tác dù bulk traffic vẫn truyền.
- **Tail drop:** khi queue đầy, packet mới bị loại; TCP có thể retransmit, làm tăng latency và giảm goodput.
- **AQM:** chủ động đánh dấu ECN hoặc drop một số packet trước khi buffer phình quá sâu, tạo tín hiệu giảm tải, thường giảm queuing delay dưới tải.

**Không kết luận bufferbloat chỉ vì latency tăng 20 ms.** Mức ảnh hưởng phụ thuộc baseline, đường truyền, yêu cầu ứng dụng, mẫu đo, độ tải và thiết bị. Không có một ngưỡng RTT duy nhất dùng cho mọi mạng WAN, LTE, Wi-Fi, datacenter hay VPN.

### 3.3. Vị trí hàng đợi là vấn đề cốt lõi

Một flow bulk có thể xếp hàng tại: router nhà người dùng, modem DOCSIS/DSL/PON, egress switch, VPN tunnel, firewall, ISP upstream, cloud gateway, Wi-Fi AP hoặc kernel/NIC. `tc -s qdisc show` trên máy client chỉ nhìn **qdisc của chính máy đó**, không nhìn được hàng đợi ở modem/ISP.

Vì vậy nhiệm vụ không phải chỉ xác nhận **có RTT dưới tải tăng**, mà còn phải tìm **điểm nghẽn/tầng queue** và chỉ chứng minh chính thiết bị nào gây trễ khi có telemetry/capture tương ứng.

## 4. Một vài phép tính giúp hình dung bufferbloat

### 4.1. Serialization delay của một frame

Với đường phục vụ 10 Mb/s, giả sử packet dài 1500 byte được đặt lên link ở tốc độ danh nghĩa:

```text
1500 B × 8 bit/B ÷ 10,000,000 bit/s = 0,0012 s = 1,2 ms

Ở 100 Mb/s:
1500 × 8 ÷ 100,000,000 = 0,00012 s = 0,12 ms
```

Đây chỉ là thời gian truyền **bit payload IP tương đương** trong mô hình đơn giản, chưa tính Ethernet framing/preamble/inter-frame gap, tunnel, wireless airtime, FEC và thiết bị trung gian. Không dùng `1,2 ms` làm RTT tối thiểu chính xác cho toàn đường.

### 4.2. Thời gian xả queue

```text
Queue 1 MB (1.000.000 B) ở 10 Mb/s:
1.000.000 × 8 ÷ 10.000.000 = 0,8 giây

Queue 500 KB ở 20 Mb/s:
500.000 × 8 ÷ 20.000.000 = 0,2 giây
```

Ngay cả khi link đạt băng thông danh nghĩa, một packet thoại nhỏ đứng sau 1 MB dữ liệu bulk có thể chờ hàng trăm ms nếu cùng một FIFO queue và không có cơ chế scheduling giúp nó đi trước. **Đó là hình ảnh trực giác của bufferbloat**. Thời gian chờ thực thay đổi theo packet arrival, scheduling, concurrent flows và rate thay đổi.

### 4.3. Bandwidth-delay product không phải kích thước buffer tối ưu

BDP xấp xỉ lượng dữ liệu cần “đang trên đường” để sử dụng hết băng thông với RTT nhất định:

```text
BDP = rate × RTT / 8

20 Mb/s × 50 ms / 8 = 125.000 byte ≈ 125 KB (hệ thập phân)
```

BDP hữu ích khi nói về TCP in-flight/flow control, **không đồng nghĩa router cần queue bằng BDP**, càng không phải “cứ tăng buffer lên BDP thì nhanh”. TCP có thể cần in-flight để bù RTT; tuy nhiên **in-flight trên đường và dữ liệu xếp hàng tại một bottleneck** là hai đại lượng khác. Kích thước buffer hợp lý phụ thuộc tải, số flow, AQM, scheduling, link aggregation và RTT; thiết kế không thể suy từ một phép nhân duy nhất.

## 5. Phân biệt độ trễ tăng dưới tải với hiện tượng khác

| Dấu hiệu | Bufferbloat/queueing có thể phù hợp? | Cần loại trừ |
|---|---|---|
| RTT nền thấp, upload gần đầy link thì RTT p95 tăng mạnh | Có | Wi-Fi contention, CPU encryption, ICMP QoS khác |
| RTT chỉ tăng khi download lớn | Có | Hàng đợi ISP→WAN, AP downstream, client receive path |
| Có packet loss đột ngột dù link chưa bão hòa | Không đặc hiệu | CRC/FCS, Wi-Fi retry, faulty cable, firewall/policer |
| p95 HTTP cao nhưng ICMP RTT vẫn thấp | Có thể queue phân lớp QoS khác | Backend/app/DB, TCP/TLS/HTTP queue |
| Traceroute có hop giữa trả ping 800 ms nhưng hop cuối 18 ms | Thường **không** chứng minh forward path nghẽn | ICMP control-plane deprioritization |
| RTT/latency tăng khi CPU firewall đạt 100%, link chỉ 15% | Có thể queue ở software dataplane | CPU/interrupt/crypto, session table, offload |
| TCP có retransmission khi tải tăng | Có thể congestion/drop; **không đủ** xác định bufferbloat | Random loss, packet reordering, capture artifact |
| Queue drops/ECN marks ở AQM, latency vẫn thấp | Có thể AQM hoạt động bình thường | Link QoS policy, app impact |
| Tốc độ tải thấp nhưng RTT nền cũng cao cả ngày | Không riêng bufferbloat | Long geographic route, satellite, VPN, DNS, remote RTT |
| Chỉ một URL/endpoint chậm, cùng path probe nhanh | Chưa chứng minh network queue | TLS cert/backend pool, cache, auth, rate-limit |

**Quy tắc:** đo cùng **nguồn–đích–họ IP–VPN/proxy–thời điểm** khi rảnh và có tải, rồi ghép với counter/queue telemetry ở thiết bị. Nếu hai phép thử khác đường hoặc khác backend, các con số không là đối chứng chặt.



## 6. Đo độ trễ nền và độ trễ dưới tải có đối chứng

### 6.1. Nguyên tắc an toàn khi tạo tải

**Không chạy thử bão hòa đường production khi chưa được duyệt.** Một phép thử throughput tối đa trên link đang phục vụ người dùng có thể tự tạo ra sự cố. Cần xác định: nguồn/đích được phép, cửa sổ kiểm, mức băng thông trần, thời lượng, người giám sát, tiêu chí dừng và cách ghi log. Nếu không được phép tạo tải, **quan sát một đợt traffic bulk thực đang diễn ra** và đo latency/queue song song.

Các bước cốt lõi:

1. Ghi source client, VLAN/SSID/VPN, IP thực của đích, DNS A/AAAA, protocol/port, proxy, route và thời điểm.
2. Lấy baseline **idle**: đủ mẫu RTT, HTTP request time, bitrate và counters để ước lượng p50/p95; không chỉ một ping.
3. Khi có **upload tải có kiểm soát**, đo lại cùng RTT/HTTP probe, traffic rate, drops/ECN/backlog và CPU.
4. Khi có **download tải có kiểm soát**, đo riêng; đường đi và điểm nghẽn có thể khác chiều upload.
5. Khi tải ngừng, xác nhận RTT về baseline và quan sát thời gian hàng đợi rút; không kết luận khi không còn triệu chứng nhưng cache/policy đã đổi.
6. Lặp lại từ **Ethernet so với Wi-Fi**, hoặc nhiều subnet/ISP khi phù hợp để phân biệt access medium với bottleneck chung.

Một bảng giả lập:

| Nguồn/đích | Idle p50 RTT | Upload loaded p50 | Download loaded p50 |
|---|---:|---:|---:|
| C1 Ethernet → gateway LAN | 1 ms | 1 ms | 1 ms |
| C1 Ethernet → WAN endpoint | 20 ms | 180 ms | 28 ms |
| C2 Wi-Fi → WAN endpoint | 25 ms | 250 ms | 110 ms |

Mẫu này **gợi ý** upload egress WAN là nơi nên kiểm queue cho C1; C2 có thể thêm Wi-Fi contention. Nhưng nếu ICMP bị router rate-limit khi tải, phép ping có thể phóng đại độ trễ; cần một phép **TCP/HTTP nhỏ cùng lúc** và telemetry hàng đợi.

### 6.2. Đừng đồng nhất một hướng ping với hướng nghẽn

RTT của ping có hai chiều: Echo Request đi đến target, Echo Reply quay về. Nếu upload tạo queue tại client/router egress, request có thể bị chờ; nếu download gây queue ở downstream, reply có thể bị chờ. **Chỉ nhìn tổng RTT không định vị được queue**. Phải xem per-direction traffic, cổng egress của bottleneck, qdisc queue delay hoặc capture ở các điểm liên quan.

So gateway local, gateway của VPN và endpoint ngoài WAN có thể giúp phân đoạn path, nhưng **router control-plane xử lý ICMP khác forwarding**. Một hop traceroute cao RTT không phải điểm nghẽn khi hop cuối vẫn ổn. Số mẫu, đường ECMP và loại probe phải được ghi.

## 7. Công cụ tạo tải và đo ứng dụng: dùng có giới hạn

### 7.1. Linux ping cùng một phép thử iperf3 được phép

```bash
# Chỉ ICMP probe nhỏ, khoảng cách 0.5 giây, 30 mẫu
ping -4 -n -i 0.5 -c 30 198.51.100.20

# Ở terminal khác, chỉ trên lab có iperf3 server được phê duyệt:
# TCP upload với target 5 Mb/s, 10 giây, 1 stream
iperf3 -c 198.51.100.20 -t 10 -P 1 -b 5M

# Đối chứng download, tách khỏi bài thử upload
iperf3 -c 198.51.100.20 -R -t 10 -P 1 -b 5M
```

`-b` cho TCP trong bản iperf3 hỗ trợ là **target application pacing**, không bảo đảm on-wire đúng 5 Mb/s; overhead, CPU, pacing, OS và phiên bản ảnh hưởng kết quả. Hãy xem bitrate đo thật và thống kê interface. Không bỏ `-b`, tự tăng số stream `-P` hay chạy tới full capacity trên mạng sản xuất.

`iperf3` không tự đảm bảo đường đo giống HTTPS: khác port, QoS, firewall, ECMP hash, proxy hoặc backend. Nếu app dùng một route khác, phép iperf chỉ là **đối chứng gần đúng**. Không mở port iperf công khai để đo khi chưa có thiết kế an ninh.

### 7.2. Probe HTTP/TLS nhỏ để phân biệt queue và backend

```bash
# GET trên endpoint được phép, không bỏ TLS verification
curl -4 -sS -o /dev/null \
  --connect-timeout 4 --max-time 10 \
  -w 'remote=%{remote_ip} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} code=%{http_code}\n' \
  https://app.lab.test/health
```

`time_connect`, `time_appconnect`, `time_starttransfer` và `time_total` là **mốc tích lũy** từ đầu transfer; không cộng bốn giá trị thành total. TTFB bao gồm DNS, TCP/TLS, proxy/backend và mạng. Giữ cùng source/IP/SNI/backend/cache điều kiện như nhau, ghi request ID nếu có; không gửi health check dồn dập.

Khi upload gây RTT ICMP tăng mà TCP connect/TLS/HTTP probe cùng đường vẫn bình thường, phải xem **ICMP QoS/rate limit** thay vì tự kết luận app chịu bufferbloat. Khi cả TCP RTT/TTFB và ICMP tăng cùng lúc, network queue là một giả thuyết mạnh hơn nhưng còn cần log/queue telemetry.

### 7.3. UDP test không giống TCP

```bash
# Chỉ trên lab và đã duyệt: UDP tại target bitrate 1 Mb/s, 10 giây
iperf3 -c 198.51.100.20 -u -b 1M -t 10
```

UDP traffic generator **không tự giảm tốc độ vì congestion như TCP**, có thể tạo packet loss nghiêm trọng nếu đặt bitrate sai. Jitter/loss do iperf3 báo tùy packet pacing, receiver load, UDP path và thời gian đo, không thể trực tiếp suy chất lượng QUIC/VoIP thật. Nếu UDP bị policy chặn, phép thử thất bại không phải chứng minh bufferbloat.

## 8. Linux: quan sát queue, interface và TCP sender

### 8.1. Kiểm interface/path và counters chỉ đọc

```bash
ip -br addr
ip -s link show
ip -4 route get 198.51.100.20

# qdisc trên host hoặc thiết bị Linux đang được phép quan sát
tc -s qdisc show
tc -s qdisc show dev eth0

# Driver/NIC counters khi khả dụng
ethtool -S eth0

# TCP socket state và thống kê tổng; chỉ đọc
ss -tin
nstat -az
```

Thay `eth0` bằng interface thật. `ip -s link`, `ethtool -S` và `nstat -az` thường là **counters tích lũy**: đo delta trong chính cửa sổ lỗi và đối chiếu tên counter theo driver/kernel, không kết luận chỉ từ một số từ lúc boot. `ss -ti` có thể hiển thị RTT, cwnd, retrans, pacing và sender-limited state của **một TCP socket**; không tự phản ánh queue ở ISP.

### 8.2. Đọc qdisc đúng nghĩa

| Thông số có thể xuất hiện | Gợi ý | Giới hạn |
|---|---|---|
| `backlog ...b ...p` | Snapshot byte/packet đang chờ tại qdisc | Một lần bằng 0 không loại trừ queue burst |
| `dropped` | Packet đã bị loại tại qdisc theo implementation | AQM có thể drop chủ động để giảm trễ |
| `overlimits` | Gặp giới hạn/tình trạng scheduling/shaping | Không đồng nghĩa packet loss |
| `requeues` | Một số packet được xếp thử lại | Chưa định vị bottleneck trong ISP |
| `ecn_mark` nếu có | Congestion mark ở AQM cho traffic ECN-capable | ECN handling cần xem endpoints và policy |
| `tx_dropped`/driver drops | Local NIC/driver reports drop | Có thể khác tầng và ngữ nghĩa qdisc drops |

Linux qdisc nhìn được **hàng đợi ở đúng host**; nó không nhìn được FIFO trong modem, ISP, Wi-Fi firmware, vSwitch/hardware switch hoặc cloud LB. Không có backlog ở client Linux **không loại trừ** queue gây bufferbloat ở đầu đường WAN. Ngược lại backlog tăng khi loaded cùng RTT spike là bằng chứng hỗ trợ nhưng chưa cho biết user request nào bị ảnh hưởng.

Nếu qdisc backlog 250 KB và service rate 10 Mb/s ổn định, thời gian truyền lượng bit đó trong **FIFO lý tưởng** khoảng `250.000 × 8 / 10.000.000 = 0,2 s`. Với fq_codel/CAKE, priority scheduling và AQM, một packet tương tác có thể chờ ít hơn hoặc khác nhiều; không gọi đây là độ trễ chính xác của từng flow.



## 9. Windows: latency, interface statistics và ứng dụng

### 9.1. Lệnh quan sát an toàn

```powershell
# IP, gateway, route và interface đang sử dụng
Get-NetIPConfiguration
Get-NetAdapter
Get-NetRoute

# Các thống kê interface ở thời điểm đo (tính delta)
Get-NetAdapterStatistics

# TCP connectivity không phải phép thử loaded latency
Test-NetConnection -ComputerName 198.51.100.20 -Port 443 -InformationLevel Detailed

# Ping hữu hạn, một mẫu mỗi khoảng theo mặc định của hệ điều hành
ping -n 20 198.51.100.20

# HTTP/TLS test khi curl.exe đã có và endpoint được phép
curl.exe -4 -sS -o NUL --connect-timeout 4 --max-time 10 -w "remote=%{remote_ip} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} code=%{http_code}\n" https://app.lab.test/health
```

Trong PowerShell, `curl` có thể là alias trong các bản Windows PowerShell cũ; dùng rõ `curl.exe` để gọi chương trình. `Get-NetAdapterStatistics` thường chỉ cho counters tổng interface; Windows không luôn cho thấy **queue occupancy của ISP/modem/router**. Khi cần thêm telemetry, kết hợp performance counters, công cụ capture được cấp quyền và số liệu switch/router.

### 9.2. Windows TCP latency khác ICMP latency

`Test-NetConnection -Port` cho biết TCP connect **có thành công hay không**, không ghi phân phối RTT khi có tải và không xác nhận TLS/HTTP. Một phép kiểm port thành công giữa hai lần spike không loại trừ bufferbloat. Khi người dùng báo “video giật nhưng ping đôi khi đẹp”, ghi **timestamps của jitter/loss/media metrics** từ ứng dụng và đo cùng cửa sổ có tải. Không phải mọi ICMP target đều phản hồi với cùng mức ưu tiên như TCP/video.

### 9.3. Wi-Fi và VPN có thể thay interface giữa phép thử

Một laptop khi bật VPN, đổi từ Wi-Fi sang Ethernet hoặc chuyển AP có thể thay source IP, route, DNS/proxy, MTU và bottleneck. Giữ điều kiện cố định khi so p95. Nếu không thể giữ, ghi thay đổi là **biến nhiễu**, không gộp số mẫu từ các đường khác nhau thành một kết luận.

## 10. Wireshark/tcpdump: xem queueing gián tiếp và retransmission

### 10.1. PCAP không hiển thị trực tiếp bộ đệm router

Packet capture tại client/server ghi **khi packet được nhìn thấy tại điểm đó**. Nó có thể cho thấy inter-packet gap, RTT estimate, TCP retransmissions, duplicate ACK/SACK, zero-window, ECN bits hoặc sự thay đổi pacing; nhưng **không tự đo trực tiếp thời gian packet nằm trong queue của router**. Muốn kết luận hàng đợi ở router R, cần telemetry/ingress-egress timing hoặc packet captures đủ đồng bộ quanh R.

```bash
# Capture ngắn hai chiều của endpoint được phép, thay eth0/interface thật
sudo tcpdump -ni eth0 -tttt -c 200 \
  'tcp and host 198.51.100.20 and port 443'

# Khi cần bắt thêm UDP/ICMP theo scope quyền cho phép
sudo tcpdump -ni eth0 -tttt -c 200 \
  'host 198.51.100.20 and (tcp or udp or icmp or icmp6)'
```

Không tăng thời gian/snaplen không giới hạn để thu traffic sản xuất; PCAP có thể chứa dữ liệu nhạy cảm. Với TLS chưa giải mã, TCP RTT/SEQ/ACK vẫn có thể phân tích được, nhưng HTTP request ID/path cần log ứng dụng. Nếu server nằm sau LB proxy, có thể có **hai TCP connections**: client→LB và LB→backend; RTT của chặng thứ nhất không đo hàng đợi chặng thứ hai.

### 10.2. Các display filter hỗ trợ

```text
tcp.stream == 3
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.zero_window
tcp.analysis.window_full
tcp.analysis.ack_rtt
tcp.analysis.bytes_in_flight
tcp.flags.ecn == 1
tcp.flags.cwr == 1
ip.dsfield.ecn
ipv6.tclass.ecn
```

Field/tên filter có thể khác theo phiên bản Wireshark; kiểm Display Filter Expression và Packet Details. Các dòng trên là **từng expression riêng** (không paste toàn bộ một lúc). TCP ECN negotiation/ECE/CWR là một tầng, IP ECN codepoints là tầng khác; không dùng `tcp.analysis.retransmission` như tương đương “router queue overflow”.

### 10.3. Bẫy TCP retransmission và cửa sổ nhận

- **Retransmission tăng:** phù hợp với loss/congestion, nhưng có thể do Wi-Fi retry, reordering, ACK loss, middlebox hoặc capture thiếu frame.
- **Dup ACK/SACK:** receiver báo một vùng dữ liệu chưa liên tục; không nói hop nào rơi gói.
- **ZeroWindow:** receiver báo không còn receive buffer; app đọc chậm có thể khiến throughput giảm dù mạng không nghẽn.
- **Window Full:** liên quan receive window theo heuristic; không phải trường biểu diễn congestion window.
- **ACK RTT tăng:** có thể bao gồm delayed ACK, queue cả hai chiều, capture point và offload; không tự chứng minh bufferbloat.
- **TSO/GSO/GRO/LRO:** có thể khiến host PCAP thấy segment lớn, thứ tự/timing khác packet on-wire.

Đánh giá **cả chiều data và chiều ACK**, không chỉ một display filter. TCP congestion window có thể được `ss -ti` trên sender báo theo implementation; Wireshark không tính chính xác congestion control state từ vài frame.

## 11. Quản lý hàng đợi: FIFO, shaper, FQ-CoDel, CAKE và ECN

### 11.1. FIFO sâu và lý do queue có thể làm RTT tăng

FIFO (first in, first out) phục vụ packet theo thứ tự đến. Nếu một bulk flow tạo queue sâu, packet DNS, TCP ACK, VoIP hoặc interactive traffic cùng queue có thể chờ sau nhiều byte dữ liệu. Router vẫn truyền tốc độ cao; **bulk goodput tốt không loại trừ latency kém**.

Một queue sâu có thể che các đợt burst và giảm packet drop nhưng tạo **độ trễ dài khi bị duy trì đầy**. Giảm queue một cách cực đoan có thể tăng drop hoặc mất throughput ở đường có RTT/aggregation đặc thù. Biện pháp đúng cần phù hợp queue discipline, rate, traffic mix và điều kiện underlay.

### 11.2. Shaping không giống policing

| Cơ chế | Nguyên tắc | Triệu chứng có thể có |
|---|---|---|
| **Shaper** | Giữ packet trong queue, phát ra theo tốc độ mục tiêu | Có backlog/overlimits, có thể tăng delay nếu queue quá sâu |
| **Policer** | Kiểm tốc độ và thường drop/remark khi vượt chính sách | Loss/burst drop, TCP retransmit, không nhất thiết queue sâu tại policer |
| **AQM** | Theo dõi delay/queue và chủ động drop/ECN mark phù hợp | Có drop/mark nhưng giữ queue delay thấp hơn |
| **Flow queuing** | Phân luồng/scheduling để một bulk flow ít chiếm hàng đợi của flow khác | Interactive flow có thể giữ latency thấp dù bulk tiếp tục |
| **Priority/DSCP-based QoS** | Phân lớp/ưu tiên theo chính sách | Sai mapping/trust có thể làm QoS bất công hoặc starvation |

**Shaping có thể là cách chủ động đặt bottleneck trong thiết bị mình kiểm soát**, trước khi packet đến buffer sâu tại modem/ISP. Nhưng rate shaping phải được chọn theo **capacity hữu dụng thực của đường**, overhead encapsulation, hướng và trạng thái biến động. Đặt quá thấp làm mất goodput không cần thiết; đặt trên capacity thực khiến hàng đợi lại hình thành ở thiết bị upstream.

### 11.3. FQ-CoDel và CAKE giải quyết vấn đề gì?

**FQ-CoDel** kết hợp *flow queuing* với cơ chế CoDel điều khiển **sojourn time** (thời gian packet nằm trong queue), nhằm giảm delay do một số flow giữ queue dài. **CAKE** kết hợp shaping, fair queuing, AQM và cơ chế xử lý overhead/host isolation theo cấu hình. Chúng thường được nhắc đến trong **Smart Queue Management (SQM)** tại bottleneck được kiểm soát.

- AQM có thể **drop packet sớm** hoặc **ECN mark** để endpoint giảm tốc trước khi buffer phình quá sâu; một số drop/mark là hành vi thiết kế, không tự là lỗi.
- Fair queuing có thể bảo vệ flow tương tác khỏi bị bulk flow chiếm hết queue, nhưng **không tăng physical capacity**.
- CAKE overhead/capacity cần dựa trên đặc tính Ethernet/DSL/DOCSIS/tunnel thực; một cấu hình “copy từ blog” có thể làm giảm throughput hoặc không chặn buffer ở ISP.
- ECN phải được **hỗ trợ/thoả thuận phù hợp theo giao thức và mạng**; việc thấy IP ECN bits/marks không tự chứng minh sender phản hồi như mong đợi.
- Không phải mọi thiết bị dùng Linux qdisc; switch/router phần cứng, ISP CPE và cloud gateway có AQM/scheduler riêng.

### 11.4. Tại sao không đưa lệnh sửa QoS làm bước chẩn đoán đầu?

Các lệnh như `tc qdisc replace`, thay CAKE bandwidth, đổi DSCP trust, bật/tắt ECN, tăng/giảm `txqueuelen` hoặc reboot modem là **thay đổi hành vi toàn mạng**. Chúng có thể ngắt phiên, đổi throughput và che mất baseline. Bài chỉ đưa **lệnh đọc**; việc thay đổi phải do owner phê duyệt với số liệu queue/latency trước–sau, policy bảo mật, phạm vi roll-back và kiểm các nguồn không được phép.



## 12. Wi-Fi: airtime contention có thể trông giống bufferbloat

Trong Wi-Fi, nhiều client chia sẻ **không gian truyền vô tuyến**, CSMA/CA contention, retry, tốc độ PHY thay đổi theo tín hiệu, nhiễu và khoảng cách. Một gói nhỏ có thể phải chờ **airtime** rất lâu dù AP uplink Ethernet rảnh. Một client yếu dùng modulation thấp hoặc retry nhiều có thể tiêu tốn airtime lớn hơn tỷ lệ byte của nó.

### 12.1. Tách độ trễ ở access radio và WAN

| Đo từ cùng laptop | Idle | Loaded download | Gợi ý điều tra |
|---|---:|---:|---|
| Wi-Fi → default gateway LAN | RTT p95 4 ms | RTT p95 180 ms | RF contention, AP queue/driver, local processing |
| Ethernet → cùng gateway | RTT p95 1 ms | RTT p95 2 ms | WAN chưa phải nguyên nhân duy nhất |
| Wi-Fi → endpoint WAN | RTT p95 35 ms | RTT p95 240 ms | Phần tăng đã xuất hiện ngay ở access |
| Ethernet → endpoint WAN | RTT p95 22 ms | RTT p95 55 ms | WAN có thể có trễ tăng nhẹ riêng |

Các số là minh họa. Nếu Wi-Fi gateway RTT tăng còn Ethernet gateway RTT không, ưu tiên xem **RSSI/SNR, MCS/PHY rate, channel utilization, retries, airtime fairness, AP queue và WMM**. Không kết luận AP có bufferbloat chỉ từ một cột latency — một radio bận vì contention/collision cũng gây chờ.

### 12.2. DSCP/WMM và hàng đợi theo lớp

Wi-Fi Multimedia (WMM) có các access categories với mức ưu tiên khác nhau. Một lưu lượng thoại được phân lớp đúng có thể được phục vụ nhanh hơn bulk download dù chung AP; nếu DSCP mapping sai, thoại có thể rơi vào hàng đợi best effort. Đừng đánh giá policy bằng tên SSID hay lý thuyết DSCP: kiểm **mapping thực**, QoS trust boundary, packet marks, admission policy và capture ở AP/controller.

Thay kênh, band, WMM hoặc fairness là **thay đổi vận hành có tác động nhiều client**; cần telemetry và phê duyệt, không phải biện pháp đầu sau khi thấy một ping cao.

## 13. Mạng di động, vệ tinh, đường truyền thay đổi và RTT loaded

Mạng LTE/5G, wireless broadband và một số last-mile radio thay đổi service rate theo chất lượng sóng, scheduling và backhaul. Một queue/shaper cố định đặt theo bitrate tối đa có thể **vượt capacity thật tại một thời điểm**, làm hàng đợi chuyển sang modem/radio và loaded RTT tăng đột ngột.

- Nếu throughput giảm cùng RTT p95 tăng khi client di chuyển hoặc tín hiệu kém, có thể là **wireless rate adaptation/retransmissions**, không chỉ buffer size.
- Trên link vệ tinh/địa lý xa, **baseline propagation RTT** cao có thể bình thường; quan tâm **loaded delta**, jitter và SLO tương ứng thay vì áp ngưỡng LAN.
- Khi cellular handover, thiết bị có thể đổi path/RAT, buffering tạm thời và IP/NAT state; các spike phải gắn với timeline handover.
- Một shaper cấu hình đúng cho 100 Mb/s hôm trước có thể không giữ queue ở local gateway khi capacity hiện tại chỉ 20 Mb/s; cần xem **capacity variation** và telemetry modem/ISP.

Không tăng công suất radio/đổi công nghệ hay bật QoS trên mọi site từ một phép ping. Đo ở giờ cao điểm và thấp điểm, nhiều phiên có kiểm soát và cùng loại endpoint.

## 14. VPN, tunnel, firewall và các hàng đợi không hiện ở client

### 14.1. Encapsulation và bottleneck sau VPN

```text
Client C -- LAN 1 Gb/s -- VPN gateway G
                               |
                      encryption/encapsulation
                               |
                        WAN egress 20 Mb/s
                               |
                           ISP tunnel path
                               |
                         Cloud endpoint
```

Một laptop báo link Ethernet 1 Gb/s không có nghĩa thông lượng VPN 1 Gb/s. Nút nghẽn có thể là **WAN egress 20 Mb/s**, cryptographic processing trên gateway hoặc tunnel overhead. Nếu G có qdisc/hardware queue riêng, `tc` trên laptop không quan sát được queue tại G.

Dưới tải, TCP ACK nhỏ từ app khác có thể cùng bị xếp sau luồng upload trên VPN egress; latency tăng không nhất thiết do TCP server chậm. Cần xem **CPU/interrupt/crypto, queue backlog, interface/underlay utilization, packet drops, VPN session logs và per-flow QoS** trên G.

### 14.2. Shaping trước hay sau encapsulation?

Rate calculation phải xét outer IP/UDP/ESP/VXLAN/GRE và L2 framing theo loại link thực. Nếu shaper tính 20 Mb/s theo inner payload, lưu lượng **on-wire** có thể vượt 20 Mb/s do overhead, làm queue rơi sang modem/ISP. Đây là một lý do CAKE hoặc shaper có cơ chế overhead phù hợp có ích khi được cấu hình đúng. Nhưng overhead không có một hằng số cho mọi VPN; đo hoặc tham khảo cấu hình vendor được phép thay vì giả định.

### 14.3. CPU bottleneck có thể tạo delay dù link chưa full

Nếu firewall CPU encryption đạt 100%, packet đi qua software dataplane chậm lại, hàng đợi đầu vào/đầu ra có thể tăng trong khi interface link usage thấp. Đây là **resource contention ở thiết bị xử lý**, có thể gây queuing delay, nhưng khác với “bufferbloat ở WAN FIFO”. Kiểm CPU theo core/IRQ, session processing, offload/fast-path counters và log; không tăng băng thông ISP khi bottleneck thật là CPU.

## 15. Phân biệt bufferbloat, drop vì policer và congestion thật

### 15.1. Một số pattern đối chứng

| Hiện tượng quan sát | Giả thuyết ưu tiên | Phép đo phân biệt |
|---|---|---|
| Loaded RTT tăng từ 20 lên 300 ms, throughput vẫn cao, backlog tăng sâu | Queueing/bufferbloat | Queue latency/backlog và WAN egress rate |
| Khi vượt 10 Mb/s, drop tăng nhưng backlog tại policer nhỏ, RTT không tăng nhiều | Policing/rate enforcement | Policer counters, egress marks, traffic profile |
| RTT cao và retransmission tăng, NIC CRC/FCS error tăng | Physical link fault | PHY/FCS counters, duplex, media/cable |
| RTT cao chủ yếu tại Wi-Fi client yếu, wired tốt | Airtime/driver retries | AP radio stats, channel utilization/retry |
| HTTP TTFB tăng, TCP RTT không đổi, DB CPU cao | Application/backend queue | Request tracing, backend thread/queue metrics |
| TCP `ZeroWindow` kéo dài, sender dừng, WAN rảnh | Receiver backpressure | Socket receive buffer, app read rate |
| Upload qua VPN làm CPU gateway 100%, WAN chỉ 30% | Processing/crypto bottleneck | Gateway CPU/IRQ/crypto session stats |
| Probe ICMP cao nhưng TCP connect/HTTP nhỏ và queue đều thấp | ICMP deprioritization | Data-plane tests/queue telemetry |

Đôi khi **hai cơ chế cùng tồn tại**: modem bufferbloat và Wi-Fi retries, hoặc AQM đang giảm queue delay nhưng ISP policer vẫn làm rơi burst. Bài toán là ưu tiên nguyên nhân giải thích **đúng chiều, đúng đường, đúng thời gian**; một log có drop không tự giải thích mọi triệu chứng.

### 15.2. Đừng dùng một tỷ lệ loss chung cho TCP, UDP và ICMP

TCP có retransmission và congestion control; UDP application (VoIP/QUIC) có cơ chế feedback, coding/recovery riêng; ICMP Echo có thể bị rate-limit. “Ping mất 2%” không có nghĩa “HTTP mất đúng 2% packet” hoặc “RTP mất 2%” trên cùng đường nếu QoS/flow hash khác. Đo metric theo **loại lưu lượng đại diện**, giữ sample count/interval rõ ràng, và bổ sung data-plane packet capture.

## 16. Khảo sát mức độ ảnh hưởng tới ứng dụng thời gian thực

### 16.1. Tại sao p95/p99 quan trọng hơn throughput trung bình?

Một cuộc gọi âm thanh cần packet tới đều; RTT spike 500 ms có thể làm jitter buffer cạn và gây đứt tiếng dù trung bình throughput dư. Một phiên SSH cần phản hồi nhanh với từng keystroke; khi queue sâu, vài chục KB tương tác có thể chờ sau hàng MB bulk traffic. HTTP/TLS cũng có nhiều đợt request/response ngắn; trễ queue có thể tích lũy theo round trip.

**Jitter có nhiều định nghĩa:** p95(RTT) − p50(RTT) là độ trải của phân phối delay, không phải RFC 3550 interarrival jitter của RTP. Báo đúng công thức, số mẫu và liệu metric là one-way hay RTT. Với voice/video, ưu tiên telemetry **packet loss, jitter buffer, one-way/network delay** từ ứng dụng khi có.

### 16.2. Mẫu bảng ảnh hưởng nghiệp vụ

| Cửa sổ (giả lập) | WAN uplink Mbps | RTT p95 | VoIP jitter buffer events | HTTP p95 total |
|---|---:|---:|---:|---:|
| 10:00–10:05, idle | 2 | 25 ms | 0 | 220 ms |
| 10:05–10:10, backup upload | 19/20 | 480 ms | 14 | 1.120 ms |
| 10:10–10:15, backup dừng | 3 | 28 ms | 1 | 230 ms |

Sự tương quan ba biến là **bằng chứng điều tra hữu ích**, nhưng chưa chứng minh chỉ bufferbloat: backup có thể làm CPU gateway quá tải hoặc policy DSCP không phục vụ VoIP đúng. Ghép thêm queue telemetry, CPU, packet path và ứng dụng log để tăng mức chắc chắn.



## 17. Case study A — Backup upload làm đầy hàng đợi WAN

**Bối cảnh mô phỏng:** văn phòng có đường WAN uplink hiệu dụng khoảng 20 Mb/s. Khi dịch vụ backup đẩy dữ liệu, thoại qua Internet và SSH trở nên chậm; khi backup dừng thì phục hồi. Một bài speed test vẫn cho kết quả upload gần 20 Mb/s nên người dùng tưởng link “đủ nhanh”.

### 17.1. Đối chứng trước khi đặt giả thuyết

| Điều kiện | WAN uplink | TCP throughput của backup | RTT tới WAN p95 | RTT tới gateway LAN p95 |
|---|---:|---:|---:|---:|
| Không backup | ~2 Mb/s | Không áp dụng | 28 ms | 1 ms |
| Backup upload | ~19 Mb/s | ~18 Mb/s | 520 ms | 1 ms |
| Backup dừng | ~3 Mb/s | Không áp dụng | 30 ms | 1 ms |

Các số giả lập gợi ý bottleneck **phía sau LAN gateway**, không phải chậm ở Wi-Fi cục bộ. Tại WAN gateway, queue backlog tăng theo thời gian backup, qdisc/telemetry cho thấy sojourn delay cao hoặc lượng byte tồn đọng lớn; CPU gateway vẫn thấp và WAN không có lỗi CRC. Cùng thời điểm, log thoại ghi jitter buffer underflow.

### 17.2. Kết luận theo bằng chứng

Có căn cứ rằng bulk upload duy trì queue sâu ở **WAN egress** và làm tăng latency cho traffic tương tác; đây là pattern phù hợp bufferbloat. Tuy vậy một phép ping đơn không đủ: bằng chứng tốt gồm queue telemetry **cùng thời gian**, cùng đích RTT/HTTP latency tăng, chiều upload gần saturate và triệu chứng phục hồi khi tải hết.

**Giải pháp cần đánh giá, không tự áp:** phân loại QoS theo traffic có cơ sở, áp shaping/AQM/fair queuing ở điểm kiểm soát bottleneck, rate tính theo capacity/overhead thực; đồng thời xem lịch backup/số flow hoặc nâng capacity nếu nhu cầu vượt lâu dài. Không lấy một cấu hình CAKE tham khảo áp lên mọi router mà không kiểm CPU/driver và bandwidth thực.

**Hậu kiểm:** khi backup vẫn chạy trong phạm vi được phép, RTT p50/p95 và jitter thoại giảm, backup goodput vẫn đáp ứng yêu cầu, tỷ lệ TCP retransmission/ECN/drop được hiểu đúng, các VLAN/traffic khác không suy giảm.

## 18. Case study B — Download gây queue ở modem/ISP, qdisc Linux trống

**Bối cảnh mô phỏng:** khi nhân viên tải bản cập nhật lớn, HTTP/SSH tới Internet chậm; `tc -s qdisc show` trên laptop vẫn báo backlog 0. Kỹ sư tuyên bố “không có bufferbloat vì qdisc trống”.

### 18.1. Tìm đúng nơi hàng đợi phát sinh

```text
Internet server -- ISP downstream scheduler / modem queue -- CPE -- LAN -- Client
                       ^ queue sâu ở downstream
Client local qdisc backlog: 0 (không nhìn thấy ISP)
```

Khi tải, CPE/ISP telemetry báo downstream queue latency tăng; TCP download đạt gần capacity; ping tới gateway LAN ổn, tới endpoint ngoài WAN tăng; GET nhẹ và video streaming có spike đồng thời. Một client Ethernet khác trên cùng WAN cũng gặp hiện tượng.

**Kết luận có giới hạn:** RTT tăng theo download và telemetry ở điểm downstream hỗ trợ giả thuyết **queue sâu phía ISP/modem**, không nằm trong qdisc của laptop. Nếu không có telemetry ISP, chỉ nói “nghi queue downstream” và cần owner modem/ISP xác minh; không dựng nguyên nhân chắc chắn từ laptop.

**Phương án thiết kế:** có thể cân nhắc ingress shaping/SQM ở CPE với tốc độ thấp hơn khả năng downstream thực để queue hình thành tại thiết bị kiểm soát (cùng các giới hạn overhead, NAT, CPU), hoặc phối hợp ISP tối ưu scheduler. Trước khi sửa phải cân nhắc rate biến động và hậu quả throughput.

## 19. Case study C — Wi-Fi airtime contention, không phải WAN queue

**Bối cảnh mô phỏng:** laptop Wi-Fi gọi video giật khi đồng nghiệp tải tệp qua Wi-Fi; máy Ethernet cùng VLAN vẫn tốt.

### 19.1. Phép đối chứng

```text
Ethernet client -> LAN gateway: RTT p95 2 ms, even while downloads active
Wi-Fi client  -> LAN gateway: RTT p95 200 ms while downloads active
Ethernet client -> WAN endpoint: RTT p95 45 ms
Wi-Fi client -> WAN endpoint: RTT p95 260 ms

AP radio:
  channel utilization rất cao
  retries tăng cho một số client tốc độ PHY thấp
WAN egress:
  bitrate chỉ ~40% capacity, backlog thấp
```

Dữ liệu giả lập cho thấy phần lớn trễ có mặt **ngay trên Wi-Fi access**. Các biến cần kiểm: airtime fairness, client signal/SNR, MCS, channel, retries, WMM, roaming và AP driver/firmware; không coi “độ trễ Wi-Fi” tự động là bufferbloat FIFO vì contention vật lý cũng tạo latency.

### 19.2. Kết luận và hậu kiểm

Nguyên nhân cụ thể chỉ được chốt sau khi telemetry radio cho thấy airtime/retry queue gắn với đúng client và thời điểm, các AP khác không đồng loạt lỗi. Nhóm Wi-Fi có thể tối ưu thiết kế channel/capacity/QoS theo quy trình; **không** bật QoS ưu tiên mọi packet hoặc tăng ISP bandwidth để chữa radio contention.

Hậu kiểm với video call thật, UDP jitter/loss, Wi-Fi gateway RTT p95, client yếu và mạnh, Ethernet đối chứng, và user impact.

## 20. Case study D — Firewall CPU bottleneck giả dạng bufferbloat WAN

**Bối cảnh mô phỏng:** khi VPN chạy encryption ở tải cao, ping tới cloud tăng từ 30 lên 300 ms, nhưng WAN uplink chỉ sử dụng ~35%. Một đội nghĩ ISP uplink thiếu capacity.

### 20.1. Bằng chứng thiết bị

| Chỉ số tại VPN gateway | Khi rảnh | Khi VPN peak |
|---|---:|---:|
| CPU core xử lý crypto | 25% | 100% |
| WAN link utilization | 10% | 35% |
| Queue phần mềm / input backlog | Thấp | Tăng rõ |
| RTT qua VPN p95 | 40 ms | 380 ms |
| RTT không đi VPN từ mạng đối chứng | 35 ms | 37 ms |

Queue có thể hình thành **trước xử lý crypto hoặc tại software dataplane**, không phải buffer sâu ở cổng WAN. Interface speed cao hơn không giải quyết processing bottleneck. Kiểm per-core CPU, interrupts, VPN tunnel status, offload counters và logs; không lấy CPU toàn hệ thống 40% để loại trừ một core đã full.

**Kết luận:** nếu telemetry đầy đủ xác nhận crypto/CPU queue là chặng chậm, cần owner xem capacity gateway, HA/distribution, offload có hỗ trợ và chính sách VPN. Không sửa MTU/DSCP hoặc khởi động lại firewall đang phục vụ khi chưa có kế hoạch.

## 21. Case study E — Policer drop packet nhưng không có queue sâu

**Bối cảnh mô phỏng:** lưu lượng tới cloud tăng vượt mức cam kết 10 Mb/s thì TCP retransmission tăng, throughput bị kẹp, nhưng RTT loaded không tăng nhiều. Device F có policer tại WAN zone, counter `conform`/`exceed`/`drop` tăng.

```text
Rate offered: 14 Mb/s
Policy rate:  10 Mb/s
Policer:      drops burst traffic above policy
RTT p95:      28 ms idle -> 38 ms loaded
TCP:          more retransmissions / variable goodput
Queue backlog: not necessarily large at policer
```

Đây phù hợp **policer enforcement/packet loss**, không phải chứng cứ rõ của **bufferbloat** (delay queue dài). Cần xác nhận counter và packet được drop tại đúng chặng/flow; ngoài ra loss còn có thể do physical/link hoặc receiver.

Giải pháp có thể là traffic shaping phù hợp **trước** policer, thương lượng capacity/QoS hoặc giảm đột biến tải; phải được owner phê duyệt. **Không** tự mở rate limit của nhà cung cấp hoặc coi mọi policer drop là sai chính sách.

## 22. Case study F — ICMP được giảm ưu tiên, ứng dụng không bị trễ

**Bối cảnh mô phỏng:** dashboard ping router R hiển thị RTT 900 ms khi traffic load, trong khi cuộc gọi và HTTPS đo trực tiếp vẫn bình thường; hop cuối traceroute duy trì RTT 25 ms.

### 22.1. Bằng chứng phân biệt

- Router R rate-limit/deprioritize **ICMP Echo/TTL exceeded tới control plane** khi CPU/đợt tải cao.
- TCP connect tới server ngoài R và HTTPS TTFB không tăng đáng kể trong cùng cửa sổ.
- Data-plane queue delay/counters tại R và edge không cho thấy backlog kéo dài cho traffic người dùng.
- Traceroute hop sau R không có RTT tăng tương tự.

Kết luận “R làm toàn bộ network bufferbloat vì hop R ping chậm” không được hỗ trợ. Có thể có **ICMP control-plane delay** nhưng forwarding data-plane ổn. Xác định ICMP response policy và quan sát endpoint thực; không dùng traceroute trung gian làm SLA của traffic transit.



## 23. Case study G — AQM đánh dấu ECN/drop nhưng latency cải thiện

**Bối cảnh mô phỏng:** Sau một thay đổi SQM được phê duyệt ở router lab, số `ecn_mark`/`dropped` của qdisc tăng khi bulk upload; đồng thời RTT p95 trong lúc loaded giảm từ 400 xuống 55 ms, throughput chỉ giảm nhẹ. Một dashboard cũ báo “có drop là network unhealthy”.

### 23.1. Đọc đúng số liệu

| Chỉ số giả lập, cùng tải đo | Trước AQM/SQM | Sau AQM/SQM |
|---|---:|---:|
| RTT idle p50 | 18 ms | 19 ms |
| RTT upload loaded p95 | 400 ms | 55 ms |
| Backup TCP goodput | 18.9 Mb/s | 18.1 Mb/s |
| Qdisc marks/drops có chủ đích | Rất ít (queue lớn) | Có (AQM phản hồi sớm) |
| VoIP jitter buffer underrun | 12 | 1 |

Nếu ECN được endpoint thương lượng/hỗ trợ, AQM có thể **mark congestion** thay vì drop một số packet. Với traffic không ECN-capable, AQM có thể drop như một tín hiệu giảm tốc. Vì thế “drop/mark tăng” **không nhất thiết** nghĩa sự cố nghiêm trọng hơn; phải đọc **sojourn delay, latency p95, goodput, user experience và tài nguyên router**.

**Không suy kết quả phổ quát:** Một cấu hình AQM tốt cho đường 20 Mb/s ổn định có thể giảm throughput hoặc gây CPU bottleneck trên thiết bị khác. Đánh giá tải hỗn hợp, nhiều flow, packet-size mix, download/upload, VPN overhead và traffic không được phép trước khi kết luận thay đổi an toàn.

## 24. Case study H — Backend queue làm HTTP chậm, RTT mạng không đổi

**Bối cảnh mô phỏng:** người dùng phản ánh `/reports` chậm khi chạy báo cáo lớn. Wireshark ghi một ít TCP Retransmission và nhóm mạng định chỉnh qdisc. Nhưng:

```text
TCP connect (to same LB):    ~20 ms steady
TCP RTT estimate:            ~18-24 ms idle and under load
TLS handshake:               stable
HTTP /health:                ~100 ms
HTTP /reports:               ~4.5 seconds at load
Backend thread pool queue:   grows at peak
Database worker utilization: ~100%
WAN utilization:             ~20% of link capacity
Router qdisc backlog:        low
```

HTTP response time tăng cùng **backend application queue**, không cùng TCP RTT/queue WAN. Một vài TCP retransmissions có thể là nhiễu/không thuộc request này. Cần request ID, log API/LB/backend, DB metrics; không vội nâng bandwidth hay bật CAKE để sửa thread pool.

Nếu reverse proxy frontend có nhiều IP/IPv4-IPv6 path, phải giữ cùng backend affinity và hostname; nếu không, sự khác biệt HTTP có thể do chọn pool khác.

## 25. Quy trình quyết định từ “chậm dưới tải” đến điểm nghẽn

### 25.1. Mười bước ưu tiên bằng chứng

1. **Ghi triệu chứng nghiệp vụ:** VoIP đứt tiếng, SSH delay, HTTP TTFB cao hay TCP throughput thấp? Nguồn, đích, VLAN/VPN, IP family và timestamp là gì?
2. **Baseline idle:** kiểm DNS, TCP, TLS, HTTP bình thường? Có RTT p50/p95, packet loss, throughput nền và request latency trước tải?
3. **Loaded comparison:** tải gì, chiều nào, tốc độ bao nhiêu, lấy mẫu cùng thời gian? Lỗi chỉ xuất hiện khi link gần saturation không?
4. **Phân hướng:** upload hay download gây trễ; kiểm WAN egress/downstream, Wi-Fi AP, tunnel, cellular rate và đường ACK.
5. **Xác nhận probe đáng tin:** ICMP có bị rate-limit/deprioritize không, path/ECMP có cùng ứng dụng không, IPv4/v6/proxy có khác?
6. **Đọc queue/counters ở chặng nghi vấn:** backlog/sojourn time, qdisc drops/ECN marks/overlimits, link utilization và burst, driver errors.
7. **Đối chiếu tài nguyên xử lý:** CPU/IRQ/crypto, modem/AP radio statistics, server recv window và backend queue.
8. **Đối chiếu packet:** TCP RTT/retransmission/ACK/SACK/zero window, request ID và latency ứng dụng; tránh nhầm capture artifact.
9. **Thu hẹp giả thuyết:** bottleneck FIFO bufferbloat, policing loss, wireless contention, CPU queue, server queue hay control-plane ICMP?
10. **Hành động có duyệt, hậu kiểm:** đúng phạm vi, có rollback; đo lại loaded p95, goodput, user impact và nguồn vốn tốt.

### 25.2. Sơ đồ quyết định

```mermaid
flowchart TD
  A["Ứng dụng bị chậm hoặc giật khi có tải"] --> B["Chốt nguồn/đích, VPN, FQDN/IP, TCP/UDP, thời gian"]
  B --> C["Đo idle và loaded latency cùng flow/path"]
  C --> D{"Loaded RTT/TTFB có tăng rõ?"}
  D -->|"Không"| E["Kiểm app/backend queue, server CPU, client"]
  D -->|"Có"| F{"ICMP có phản ánh data-plane?"}
  F -->|"Chưa chắc"| G["Đối chứng TCP/HTTP probe và queue counters"]
  F -->|"Có"| H["Tách upload/download, gateway/WAN/Wi-Fi"]
  G --> H
  H --> I{"Nơi queue hoặc resource bottleneck?"}
  I -->|"WAN/modem"| J["Xem backlog/sojourn, shaper/AQM, capacity"]
  I -->|"Wi-Fi"| K["Xem airtime, retries, WMM, radio"]
  I -->|"VPN/firewall"| L["Xem CPU crypto, queue, policy/offload"]
  I -->|"Backend"| M["Xem app/DB queue, receive window"]
  I -->|"Không rõ"| N["Capture đa điểm, counters, path/ECMP"]
  E --> O["Ghi bằng chứng, giới hạn, giả thuyết còn mở"]
  J --> O
  K --> O
  L --> O
  M --> O
  N --> O
  O --> P["Change có phê duyệt và đo lại toàn ma trận đối chứng"]
```

Đây là **sơ đồ đặt câu hỏi**. Nó không tự chẩn đoán chỉ từ RTT loaded; cùng lúc có thể xảy ra bufferbloat và Wi-Fi airtime contention hoặc app queue và policer drop. Một kết luận tốt nêu **chặng cụ thể**, **hướng**, **đúng flow** và **bằng chứng đồng thời**.

### 25.3. Mức độ chắc chắn khi viết kết luận

- **Quan sát:** “Upload đạt 18.9 Mb/s, RTT p95 tăng từ 25 lên 480 ms, WAN egress queue backlog lớn trong cùng cửa sổ”.
- **Suy luận phù hợp:** “Độ trễ tăng dưới tải có khả năng do queueing ở WAN egress”.
- **Chưa xác định:** “Không có queue telemetry của modem/ISP và chưa loại trừ CPU gateway; chưa chứng minh chính sách FIFO bufferbloat là root cause”.
- **Kết luận đã chứng minh:** “Cặp capture/queue sojourn ở thiết bị R và counters/link rate cho thấy packet tương tác chờ kéo dài tại R egress khi bulk flow đầy queue; sau thay đổi được duyệt tại R, loaded p95 cải thiện và traffic đối chứng không suy giảm”.

Không gắn nhãn **bufferbloat** vào mọi network jitter và không gọi **một lần AQM drop** là “điểm mất dữ liệu” cho sự cố ứng dụng khác.



## 26. Bài luyện tập có đáp án

**Bài 1.** Link 10 Mb/s, packet 1500 B. Serialization time theo mô hình không có L2 overhead là bao nhiêu?

*Đáp án:* `1500 × 8 ÷ 10.000.000 = 0,0012 s = 1,2 ms`. Đây không phải RTT của đường và chưa bao gồm framing/queue/propagation.

**Bài 2.** Một FIFO queue có 1.000.000 B chờ tại egress 10 Mb/s. Lượng bit đó cần bao nhiêu thời gian truyền khi link phục vụ không gián đoạn?

*Đáp án:* `1.000.000 × 8 ÷ 10.000.000 = 0,8 s`. Không có nghĩa mọi packet sẽ chờ đúng 0,8 s khi có nhiều class/flow scheduling hoặc arrival tiếp tục.

**Bài 3.** Link 20 Mb/s có RTT nền 50 ms. BDP xấp xỉ bao nhiêu theo hệ thập phân?

*Đáp án:* `20.000.000 bit/s × 0,05 s ÷ 8 = 125.000 B ≈ 125 KB`. BDP là lượng in-flight lý tưởng theo đường, **không phải kích thước queue router tối ưu**.

**Bài 4.** RTT p50 từ 20 ms khi idle tăng lên 250 ms khi upload. Có thể kết luận “tại ISP uplink bị bufferbloat” ngay?

*Đáp án:* Chưa. Có loaded delta lớn và phù hợp queueing, nhưng cần loại trừ ICMP rate-limit, Wi-Fi, CPU VPN, route thay đổi và xem queue telemetry ở đúng bottleneck/hướng.

**Bài 5.** Ping tới gateway LAN từ Wi-Fi tăng lên 200 ms khi download, Ethernet tới gateway vẫn 1 ms. Hướng đo tiếp?

*Đáp án:* Kiểm AP airtime utilization, RSSI/SNR, retry, channel, MCS, WMM/firmware và so Wi-Fi với Ethernet. Không mặc định WAN bufferbloat là nguyên nhân duy nhất.

**Bài 6.** Ping router R ở hop thứ ba tăng 900 ms, hop cuối 25 ms. Chứng minh R làm chậm traffic transit không?

*Đáp án:* Không. Router có thể trả ICMP TTL Exceeded bằng control-plane rate-limit; data-plane transit vẫn tốt. So RTT đến đích thật, TCP/HTTP synthetic và queue counters.

**Bài 7.** `tc -s qdisc show dev eth0` trên laptop báo backlog 0 nhưng download làm RTT WAN tăng. Đã loại trừ mọi queue chưa?

*Đáp án:* Chưa. Queue có thể ở ISP/modem downstream, AP firmware, gateway khác hoặc hardware ring không hiển thị trong local qdisc. Đo đúng thiết bị/đường.

**Bài 8.** qdisc AQM có `dropped=100` và `ecn_mark=300` trong cửa sổ loaded, RTT p95 giảm mạnh. Có nghĩa đường truyền lỗi nặng hơn không?

*Đáp án:* Không nhất thiết. AQM chủ động drop/mark để báo congestion và giữ queue delay thấp; cần xem user experience, TCP goodput, loại flow/ECN support và counters cùng thời gian.

**Bài 9.** Một policer 10 Mb/s drop burst khi traffic offered 14 Mb/s; RTT chỉ tăng 10 ms. Bufferbloat là giả thuyết tốt nhất?

*Đáp án:* Không. Đây phù hợp **policer-induced loss**; cần matched rule/counter và byte/packet drops, có thể điều chỉnh shaping trước policer theo design.

**Bài 10.** Link WAN tải 35%, CPU crypto của VPN gateway trên một core 100% và queue phần mềm tăng. Nâng ISP uplink có chắc giải quyết?

*Đáp án:* Không. Bottleneck hiện tại có thể là CPU/crypto processing; cần per-core, offload và tunnel telemetry, capacity planning của gateway.

**Bài 11.** TCP download chậm, Wireshark có `ZeroWindow` liên tục từ client. Điều đó nói gì?

*Đáp án:* Client đang quảng bá receive window 0 và hạn chế sender. Kiểm application read path, buffer, CPU/disk/backpressure; không quy ngay là WAN packet loss.

**Bài 12.** TCP throughput đạt gần capacity nhưng SSH RTT tăng 600 ms. Điều gì mâu thuẫn với kết luận “network khỏe vì throughput tốt”?

*Đáp án:* Throughput cao chỉ cho thấy link bận và truyền dữ liệu bulk; queue FIFO sâu có thể tạo **bufferbloat** và làm traffic tương tác chờ lâu. Phải đo loaded latency và ứng dụng thật.

**Bài 13.** Trong cùng mạng, TCP `iperf3` vào port 5201 cho RTT ổn nhưng HTTPS port443 rất chậm. Được kết luận server HTTP queue chậm không?

*Đáp án:* Chưa. Port/QoS/route/ECMP/LB/proxy/TLS backend có thể khác. Cố định endpoint, SNI, route/5-tuple khi khả thi, xem HTTP request ID và counters.

**Bài 14.** `iperf3 -c ... -R` là hướng nào?

*Đáp án:* Với iperf3 TCP reverse, **server gửi tải về client** (download theo góc nhìn client); cần xem output/version và vẫn lưu ý ACK đi chiều ngược. Chỉ chạy khi đã được duyệt.

**Bài 15.** Shaping và policing khác nhau thế nào?

*Đáp án:* Shaper thường **xếp hàng và phát theo tốc độ mục tiêu**; policer thường **drop/remark traffic vượt hợp đồng**. Cả hai có thể giảm throughput; shaper sai hoặc queue sâu có thể tăng delay, policer thường gây loss theo burst.

**Bài 16.** FQ-CoDel/CAKE có tăng tốc độ vật lý của ISP không?

*Đáp án:* Không. Chúng quản lý queue/fairness và có thể shape để giữ bottleneck ở nơi kiểm soát được, nhằm giảm loaded delay; có overhead CPU và có thể làm giảm throughput nếu rate đặt quá thấp.

**Bài 17.** RTT p95–p50 của ping là 80 ms. Được gọi là RTP jitter 80 ms không?

*Đáp án:* Không. Đây là độ trải phân phối RTT theo hai percentile; jitter RTP theo biến thiên interarrival time có công thức/chiều đo khác. Nêu rõ loại metric và cách tính.

**Bài 18.** Sau bật SQM trong lab, HTTP p95 từ 1.5 s xuống 0.35 s nhưng backup throughput giảm từ 20 xuống 15 Mb/s. Có đủ công bố tối ưu thành công?

*Đáp án:* Chưa. Cần so tốc độ được yêu cầu, overhead, CPU router, QoS fairness, UDP/VoIP, toàn bộ nguồn và quyền tải; có thể rate shaper quá thấp gây lãng phí capacity. Quyết định theo SLO nghiệp vụ và change criteria.

**Bài 19.** Một PCAP ở sender host thấy packet TCP dài 64 KB trên NIC MTU 1500. Có chứng minh bottleneck queue phải chứa frame 64 KB không?

*Đáp án:* Không. TSO/GSO có thể làm capture trước segmentation thấy buffer lớn; phải đo packet on-wire hoặc hiểu offload. Cũng không thể tính queueing delay từ `tcp.len` lớn trong host PCAP một cách trực tiếp.

**Bài 20.** Trong đợt upload, `mtr` thấy một hop có 30% loss nhưng đích cuối không mất gói; nên quy packet loss ở hop đó?

*Đáp án:* Không. Hop trung gian có thể rate-limit phản hồi ICMP TTL Exceeded trong khi vẫn chuyển tiếp data. Cần end-to-end probe, lưu lượng ứng dụng và counters tương ứng.

**Bài 21.** Có loaded RTT tăng từ 30 lên 350 ms, queue backlog WAN tăng, nhưng VPN gateway CPU cũng 100%. Có thể chỉ quy bufferbloat ở queue WAN?

*Đáp án:* Không. Có thể **cả processing bottleneck và WAN queue**. Cần đo tại queue trước/sau crypto, per-core CPU, egress rate, packet timing và tách các cơ chế theo chiều.

**Bài 22.** Cùng FQDN có A/AAAA và client IPv6 chọn ISP route khác IPv4. Gộp latency mẫu IPv4 và IPv6 để tính một p95 duy nhất có nên không?

*Đáp án:* Không nếu mục đích khoanh nguyên nhân path-specific. Phân nhóm family, IP, path/source, proxy và load condition rồi so; gộp làm che khác biệt.

**Bài 23.** Backup upload ảnh hưởng thoại, nhưng ping lúc backup dừng trở lại baseline. Có đủ chứng minh nguyên nhân chỉ là hàng đợi WAN?

*Đáp án:* Chưa. Tương quan tải có giá trị, nhưng cần kiểm AP/WAN queue, CPU gateway, traffic class, application metrics và đối chứng wired/other site. Khả năng cao nếu queue sojourn cùng tăng và phục hồi.

**Bài 24.** Tại qdisc CAKE, `overlimits` tăng trong khi `dropped` ít. Có thể coi `overlimits` là loss?

*Đáp án:* Không. Shaping có thể tạo nhiều overlimits do packet bị **trì hoãn** để tuân theo rate, không phải tất cả bị drop. Xem đúng counter meanings của qdisc/driver.

**Bài 25.** Nếu chỉ được phép quan sát, không tạo tải, làm sao vẫn kiểm bufferbloat?

*Đáp án:* Thu cùng lúc latency và counters/queue trong một đợt backup hoặc tải hợp lệ **đã diễn ra**, ghi thời gian/tốc độ/hướng, đối chứng trước/sau và ứng dụng metrics. Không cần chủ động bơm lưu lượng nếu vượt quyền thử.



## 27. Mẫu báo cáo sự cố độ trễ tăng dưới tải

Bản mẫu sau minh họa cách ghi đủ **triệu chứng, phương pháp thử, bằng chứng, giới hạn và hậu kiểm**, không phải kết quả của một hạ tầng thực.

| Trường | Dữ liệu mẫu giả lập |
|---|---|
| Ticket/owner | INC-NETPERF-008, Network Operations |
| Thời gian/múi giờ | 2026-12-08T10:00:00+07:00 đến 10:15 |
| Triệu chứng nghiệp vụ | VoIP giật, SSH phản hồi chậm khi backup upload |
| Phạm vi | Nhiều máy Ethernet cùng site; một site khác tốt |
| Nguồn | C1 `192.0.2.10`, VLAN20, không VPN |
| Đích | WAN test host `198.51.100.20`, cùng IPv4/path và phép thử |
| DNS/proxy | Đã cố định target IP, không qua proxy trong test RTT |
| Link bottleneck giả định | WAN uplink của gateway G, 20 Mb/s usable |
| Baseline RTT | 60 samples, p50 20 ms, p95 28 ms |
| Loaded RTT | 60 samples, p50 210 ms, p95 520 ms |
| Loaded delta p50 | +190 ms so baseline, chỉ là RTT delta |
| Tải tại thời điểm lỗi | Backup upload ~19 Mb/s, gần capacity |
| Local LAN RTT | C1→G ~1 ms ở cả idle và loaded |
| HTTP/VoIP telemetry | TTFB tăng, VoIP jitter buffer events khớp thời gian |
| Queue telemetry | G WAN egress backlog/sojourn tăng rõ; có timestamp |
| NIC/physical | Không có delta CRC/FCS error đáng kể trong cửa sổ |
| Gateway CPU | Không gần saturation; per-core đã kiểm |
| TCP | Một số retransmission, không coi là loss rate tuyệt đối |
| ICMP policy | Data-plane probe đối chứng tương đồng, không thấy rate-limit nghiêm trọng |
| Nguyên nhân đã khoanh | Queueing sâu tại WAN egress khi backup saturates uplink |
| Giả thuyết đã loại có chứng cứ | Wi-Fi local, gateway CPU, backend-only |
| Giới hạn | Chưa đo queue trong modem ISP và tất cả IPv6 flows |
| Biện pháp đề xuất | Owner đánh giá shaping/AQM/fairness hoặc điều chỉnh lịch backup |
| Phê duyệt/rollback | Change ID và điều kiện rollback do owner xác nhận |
| Hậu kiểm | Loaded p95 giảm, VoIP ổn, backup goodput chấp nhận, đối chứng OK |
| Bảo mật/vận hành | Không mở firewall hay disable QoS policy ngoài phạm vi |

### 27.1. Cách viết kết luận theo mức chắc chắn

**Khi chỉ có RTT loaded tăng:**

> Tại thời điểm backup upload, RTT p95 từ C1 tới cùng endpoint tăng từ 28 lên 520 ms và trở về gần baseline khi tải dừng. Hiện tượng phù hợp **độ trễ tăng dưới tải**, nhưng chưa xác định vị trí hàng đợi hay loại trừ ICMP control-plane, VPN/CPU và nguồn không tương đương. Cần bổ sung queue telemetry của WAN egress, RTT TCP/HTTP cùng path và CPU/modem counters.

**Khi có bằng chứng từ chặng gây queue:**

> Trong cửa sổ 10:05–10:10, G WAN egress sử dụng gần hết capacity, queue backlog/sojourn delay tăng cùng RTT p95 và VoIP jitter buffer events, trong khi LAN RTT và CPU gateway ổn định. Cặp số liệu ứng dụng và telemetry hàng đợi **hỗ trợ kết luận độ trễ xếp hàng ở WAN egress đang gây chậm cho traffic tương tác tại site này**. Biện pháp AQM/shaping nếu được duyệt sẽ được kiểm trong tải hỗn hợp, kèm tiêu chí throughput và latency sau thay đổi.

Không dùng một kết quả kiểm thử ở một flow để khẳng định **tất cả site đều mắc bufferbloat**. Nếu chỉ có capture tại client mà không có qdisc/modem counters, ghi rõ “nghi queueing” thay vì điền root cause “FQ-CoDel chưa bật”.

### 27.2. Điều kiện thành công sau thay đổi

- **Độ trễ:** so cùng RTT p50/p95/p99 và số mẫu dưới tải tương đương; không chọn một lần ping đẹp.
- **Ứng dụng:** VoIP jitter/loss, SSH interaction hoặc HTTP TTFB/total từ đúng request/nguồn đã lỗi được cải thiện.
- **Throughput/goodput:** vẫn đạt mục tiêu kinh doanh cho bulk upload/download; không giảm quá mức để đổi lấy một đồ thị RTT đẹp.
- **Fairness/QoS:** kiểm traffic tương tác và bulk, traffic được/không được ưu tiên, các nguồn/SSID/VLAN khác không bị starvation.
- **Điểm nghẽn:** backlog/sojourn/counters ở bottleneck được hiểu đúng; ECN marks/AQM drops được đánh giá theo hành vi mong đợi.
- **Ổn định:** thử idle, peak, sau khi tải ngừng, VPN reconnect/failover hoặc Wi-Fi roaming nếu có liên quan; giữ dữ liệu trước/sau và rollback.

### 27.3. Khi nào nên dừng điều tra tại mạng?

Nếu TCP connect/RTT/queue bình thường, dữ liệu application log có request latency tăng do DB/thread pool, đừng cố đi sâu vào qdisc cho bằng được. Nếu ICMP hop trung gian chậm mà endpoint data plane nhanh, không cần đổi router. Nếu chỉ xảy ra khi radio yếu, ưu tiên nhóm Wi-Fi. Mỗi lần đổi giả thuyết phải dựa trên **bằng chứng mới**, không phải “công cụ này không tìm ra thì đổi công cụ khác”.

## 28. Checklist xác minh bufferbloat và tổng kết

- [ ] Đã ghi triệu chứng nghiệp vụ cụ thể, nguồn/đích/IP family, VPN/proxy, thời gian và quy mô ảnh hưởng.
- [ ] Đã xác định **đường và hướng tải** (upload/download), điểm nghi bottleneck, capacity hữu dụng và overhead.
- [ ] Đã lấy **baseline idle** và **loaded** trên cùng nguồn–đích, loại probe, thời điểm gần nhau.
- [ ] Đã ghi đủ số mẫu và thống kê **p50/p95/p99/max/loss**, không chỉ một ping/trung bình.
- [ ] Biết RTT là tổng hai chiều + thời gian xử lý phản hồi, không tự tách one-way queue chỉ từ ping.
- [ ] Đã đối chứng ICMP latency với TCP connect/HTTPS TTFB hoặc ứng dụng thực, xét ICMP rate limiting.
- [ ] Đã phân biệt **queueing** với throughput cao bình thường, **bufferbloat** với queue ngắn hấp thụ burst.
- [ ] Đã biết serialization delay và thời gian xả queue theo byte/rate, không nhầm BDP với queue buffer tối ưu.
- [ ] Đã đo/đọc **qdisc backlog/sojourn**, drops/marks/overlimits ở đúng thiết bị nếu có quyền.
- [ ] Không suy “không có queue” từ qdisc local khi bottleneck nằm tại modem, ISP, Wi-Fi AP hay cloud.
- [ ] Đã kiểm link utilization, errors/FCS/CRC, TCP retransmission, drops/ECN marks và thời gian cùng cửa sổ.
- [ ] Đã kiểm **CPU/IRQ/crypto**, NIC offload, queue phần mềm và rate thay đổi, nhất là qua VPN.
- [ ] Đã đối chứng Wi-Fi client với Ethernet nếu nghi airtime contention/retries.
- [ ] Đã phân biệt **shaper** (trì hoãn packet) với **policer** (thường drop/remark) và AQM (mark/drop chủ động).
- [ ] Đã hiểu FQ-CoDel/CAKE có thể giảm queue latency chứ **không tăng physical capacity**.
- [ ] Không kết luận lỗi chỉ từ một AQM drop, `overlimits` tăng hay một đoạn TCP Retransmission trong PCAP.
- [ ] Đã cân nhắc QoS/DSCP/WMM theo policy và kiểm ứng dụng/flow priority có được xử lý đúng.
- [ ] Phép tạo tải `iperf3`/UDP chỉ thực hiện với **quyền, rate và thời lượng giới hạn**; không bơm đầy link production tùy ý.
- [ ] Đã biết TCP/TLS/HTTP/backend queue có thể gây chậm mà không phải WAN bufferbloat.
- [ ] Kết luận có phân biệt **quan sát, giả thuyết, nguyên nhân có chứng cứ và giới hạn phép đo**.
- [ ] Nếu thay đổi có duyệt, có **rollback**, kiểm user experience và goodput ở cả chiều tải gây lỗi lẫn chiều khác.
- [ ] Sau sửa, đo lại các nguồn vốn tốt, Wi-Fi/WAN/VPN khi liên quan và giám sát khi tải cao quay lại.

### Ghi nhớ

Một đường truyền có thể **đạt gần hết băng thông nhưng phản hồi chậm hàng trăm ms**. Khi packet vào điểm nghẽn nhanh hơn tốc độ phục vụ, queue hình thành; nếu buffer quá sâu và bị duy trì đầy, **bufferbloat** khiến traffic tương tác phải đợi sau bulk transfer. Ngược lại, một vài packet bị AQM chủ động drop/ECN mark có thể là dấu hiệu **quản lý queue đang hoạt động**, không nhất thiết network xấu hơn.

Cách chẩn đoán đúng là **giữ cùng nguồn–đích và ứng dụng, so latency idle/loaded theo upload/download, kiểm queue tại bottleneck, ghép packet/counters với CPU và log nghiệp vụ, phân biệt Wi-Fi/ISP/policer/CPU/backend, rồi mới chọn biện pháp thay đổi có phê duyệt**. Không kết luận từ tốc độ speed test, một hop ping hay một biểu đồ RTT riêng lẻ; phải xác minh phục hồi bằng cả **latency dưới tải** lẫn **goodput và trải nghiệm người dùng**.

