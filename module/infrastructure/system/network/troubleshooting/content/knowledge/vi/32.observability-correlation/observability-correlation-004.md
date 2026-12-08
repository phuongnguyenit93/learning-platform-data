# Đối chiếu số liệu NIC, TCP, proxy và backend để tìm điểm nghẽn

Một API đột nhiên tăng độ trễ p99 từ **180 ms lên 4,2 giây**. NIC của máy chủ hiển thị băng thông trung bình chỉ 30% tốc độ đường truyền, proxy báo nhiều upstream timeout, còn backend có CPU trung bình 45%. Nhìn riêng từng biểu đồ, người điều tra có thể kết luận “không nghẽn mạng, cũng không nghẽn CPU”. Nhưng có thể **một CPU core xử lý network interrupt đã bão hòa**, **TCP retransmissions tăng trong 20 giây ngắn**, **proxy chờ một connection pool nhỏ**, hoặc **một dependency chậm khiến requests tích tụ ở backend**. Mỗi tình huống tạo cùng triệu chứng latency nhưng cần xử lý ở lớp hoàn toàn khác.

Muốn tìm điểm nghẽn, không chỉ thu thật nhiều metrics mà phải **ghép đúng yêu cầu, đúng đường đi, đúng thời điểm, đúng đơn vị và đúng phạm vi đo** giữa **NIC → TCP → proxy/load balancer → backend ứng dụng và dependency**. Một counter tăng chưa chứng minh nó gây ra lỗi; một histogram p99 đẹp ở proxy không phủ nhận requests đã timeout trước khi đến proxy.

Bài thuộc chương **Liên kết dữ liệu quan sát** của module **NETWORK_TROUBLESHOOTING**, rèn chẩn đoán DNS, IP, routing, TCP, TLS, HTTP bằng công cụ đo và log để **khoanh vùng cơ chế trực tiếp thay vì thay cấu hình theo phỏng đoán**. Các địa chỉ **192.0.2.10**, **198.51.100.20**, **203.0.113.80**, hostname **api.example.test** và số liệu minh họa không đại diện hệ thống thật. Chỉ thu metrics/trace/packet và thực hiện thử tải trong phạm vi được cấp quyền.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Vẽ đường đi của một request qua **client, NIC, TCP connection, proxy, backend, database** và đường trả lời.
2. Chuẩn hóa **timestamp, nhãn nguồn, đơn vị, interval, counter reset, sample denominator** trước khi so các dashboards.
3. Đọc **NIC utilization, packets/s, errors, drops, queue/driver, softirq**, phân biệt congestion thực với mức trung bình thấp.
4. Đọc **TCP RTT, retransmissions, congestion window, receive window, socket buffers, SYN backlog, accept queue**, biết giới hạn của từng tín hiệu.
5. Đọc proxy **downstream vs upstream**, connection reuse, pending requests, request timeouts, resets, circuit breaker, retries và upstream latency.
6. Liên kết backend **CPU theo core/cgroup, thread/event-loop/worker pool, GC, memory pressure, DB pool, queue và dependency latency**.
7. Hiểu **request throughput, concurrency, latency** và quy tắc Little trong điều kiện ổn định; tránh cộng trừ p99.
8. Xây ma trận bằng chứng xuyên nhiều TCP hops và viết kết luận **đủ chứng cứ, có giới hạn, có hướng đo tiếp**.
9. Thiết kế phép thử có kiểm soát, bảo vệ PII/credentials và nghiệm thu hiệu quả sau thay đổi.

## 2. Xem một logical request, không nhầm với một TCP connection

~~~mermaid
flowchart LR
    C["Client / browser"] --> E["NIC và TCP client"]
    E --> L["Load balancer / ingress"]
    L --> P["Proxy downstream → queue/route → upstream"]
    P --> B["Backend TCP accept → worker/event loop"]
    B --> D["DB/cache/remote dependency"]
    D --> B
    B --> P
    P --> L
    L --> C
~~~

Đây là đường đi logic. Proxy có thể **terminate TCP/TLS** rồi tạo một **TCP connection khác** tới backend. Một HTTP/2 connection chứa nhiều request streams; một logical request có thể phát sinh **nhiều upstream attempts do retries**, và cache có thể trả response không đi tới backend. Vì vậy:

- **Request ID/trace ID** dùng để ghép logic của yêu cầu.
- **5-tuple/TCP sequence** dùng để phân tích **một TCP connection trên một hop**.
- **Metrics labels** dùng để ghép node/Pod/service/backend/zone cùng khoảng thời gian.
- **Timestamps và duration definitions** dùng để đối chiếu các chặng theo thời gian.

**Không so TCP sequence numbers giữa client→proxy và proxy→backend như thể chúng là cùng session.** Đừng trừ một p99 của proxy khỏi p99 của backend để suy p99 “network”.

## 3. Bốn lớp có thể tạo hàng đợi, năm loại bằng chứng

| Lớp | Hàng đợi hoặc giới hạn thường gặp | Tín hiệu gợi ý | Bằng chứng bổ sung |
| --- | --- | --- | --- |
| **NIC/driver/kernel** | Link speed, TX/RX ring, qdisc, softnet backlog, IRQ/softirq | Drops, overruns, queue occupancy, interface errors | per-interface counters, qdisc stats, CPU softirq, capture |
| **TCP transport** | Congestion control, receive window, send/receive socket buffers, listen backlog | RTT tăng, retrans, rwnd zero, send-q/recv-q, resets | ss -ti/-lnt, TcpExt, SYN/ACK capture |
| **Proxy/load balancer** | Connection pool, pending requests, concurrency cap, retry queue | Pending, upstream connect time, overflow, timeout, upstream reset | Proxy access-log timings/flags, per-cluster stats |
| **Backend/application** | Worker/thread pool, event loop, DB pool, GC/locks, dependencies | Busy workers, event loop lag, queue wait, DB wait, GC pause | App trace, runtime metrics, dependency logs |

Năm loại bằng chứng nên có: **(1) request outcome của client, (2) counters của từng hop, (3) latency phân rã theo trace, (4) flow/packet theo connection, (5) thời điểm thay đổi cấu hình hoặc tải**. Không nhất thiết phải thu cả năm nếu đã đủ bác bỏ các giả thuyết chính.

**Điểm nghẽn** là nơi hệ thống không đáp ứng lưu lượng hoặc tiến độ hiện tại theo ràng buộc cụ thể. **Triệu chứng** như tăng p99, 503, TCP timeout hay queue dài là kết quả; chưa xác nhận vị trí và nguyên nhân.

## 4. Bắt đầu từ triệu chứng người dùng và đúng cohort

Trước khi quan sát dashboards, ghi:

~~~text
Incident: api.example.test /checkout chậm
Time window UTC: 10:00–10:15, baseline 09:00–09:15
Client source: mobile users qua edge region A
Target: HTTPS :443; backend service: payments
Outcome: p99 4.2 s; 5xx = 2.1%; client timeouts = 4.8%
Unaffected: desktop users qua edge region B
Change near 10:00: deploy v2, chưa xác định tác động
~~~

**Không trộn tất cả traffic** nếu chỉ một endpoint/region/version bị lỗi. Toàn hệ thống có p99 bình thường vì phần lớn requests từ cohort khỏe; cohort lỗi có thể ít traffic nhưng tác động lớn.

Các chiều hữu ích: **service, route/method, client region, backend version, instance/node, AZ, protocol HTTP/1.1–HTTP/2/gRPC, IPv4/IPv6, response origin, error type**. Nhưng nhãn metrics phải **bounded cardinality**; không tạo metric label cho từng user ID, trace ID hoặc raw URL có số định danh.

## 5. Đồng bộ thời gian trước khi ghép NIC/TCP/proxy/backend

Một event ở client 10:00:00.500, ở proxy 09:59:59.930 và backend 10:00:01.100 **không thể so thẳng** nếu đồng hồ lệch:

- Log có thể dùng UTC, local timezone hoặc epoch milliseconds.
- Proxy access log thường ghi **thời điểm kết thúc request**, còn application trace có thể ghi **start time**.
- Metrics counters có **scrape interval** 15–60 giây, trong khi packet capture có độ phân giải microseconds.
- Metrics pipeline có thể ingest trễ, clock scrape server khác host time; exporter caching cũng gây trễ.
- Container, hypervisor, VM và on-prem clock có thể sai vì NTP/PTP chưa đồng bộ.

**Chuẩn hóa UTC/offset**, ghi timezone, sampling interval, NTP status và loại timestamp: **event happened**, **log emitted**, **metric sampled**, **metric ingested**. Nếu clock skew đáng kể, ghép qua request ID, flow tuple, handshake sequence và duration thay vì suy ordering chính xác từ đồng hồ.

### Ma trận thời gian

| Nguồn | Timestamp cần ghi | Sai lầm thường gặp |
| --- | --- | --- |
| NIC counter | Lúc đọc bộ đếm, khoảng lấy mẫu | Trừ hai snapshot khác interval |
| TCP stats | Lúc chụp socket/connection, uptime | So socket đã đổi state sau timeout |
| Proxy access log | Start/end và duration semantics | Cho response-end bằng request-start |
| Backend trace | Span start, duration, trace ID | Xem một span sampled là toàn bộ request set |
| App log | Emit time và request association | Log delay hoặc async flush |
| Packet capture | Capture clock, interface, drops | Clock skew khiến suy packet đi ngược thời gian |

## 6. Phân biệt counter, gauge, histogram và log sự kiện

| Loại | Ví dụ | Cách đọc đúng |
| --- | --- | --- |
| **Counter tăng dần** | NIC rx_dropped, TCP retransmits, proxy request_total | Đo **mức tăng/rate** qua khoảng; xử lý reset |
| **Gauge** | Connections active, pending queue, CPU utilization | Quan sát snapshot/diễn biến, không lấy rate bừa |
| **Histogram** | Request duration buckets, queue wait buckets | Tính phân vị theo **phân bố đã gom** và đúng phạm vi |
| **Summary/quantile** | p95 latency xuất từ một process | Không cộng/trung bình p95 của replicas để ra p95 toàn service |
| **Event/log** | upstream connection reset, packet drop reason | Ghép với request/flow/time; sample có thể không toàn bộ |
| **Trace spans** | proxy wait, backend handler, DB query | Giải thích một tập requests được sampled; có selection bias |

**Counter tăng tuyệt đối** không chứng minh sự cố mới: một host uptime 70 ngày có 2 triệu retransmissions có thể hoàn toàn khỏe nếu **rate hiện tại** thấp. Ngược lại counter không tăng có thể do exporter không cập nhật, NIC khác hoặc sampling bỏ sót thời điểm lỗi.

## 7. Phép tính rate cần nhất quán

Nếu bộ đếm **rx_dropped** của NIC tăng từ 900 đến 1.140 trong 60 giây:

\[
\text{drop rate}=\frac{1140-900}{60}=4\ \text{packets/s}
\]

Nếu **rx_packets** tăng 1.200.000 packet cùng kỳ, tỷ lệ drop ước lượng theo counter ấy:

\[
\text{drop fraction}=\frac{240}{1\,200\,000}=0.0002=0.02\%
\]

Đây là **tỷ lệ trên population counter cụ thể**, chưa phải **application packet loss rate** hay bằng chứng lỗi user; một vài drop tại NIC có thể không gây retransmission hoặc có thể gây tail latency tùy traffic. Cần biết counter định nghĩa **driver/hardware/kernel**, thời điểm và scope.

Trong Prometheus, dùng **rate(counter[window])** hoặc **increase(counter[window])** với counter hợp lệ để xử lý resets tương đối; chọn window phù hợp scrape density và incident duration:

~~~promql
rate(node_network_receive_drop_total{device="eth0"}[5m])
increase(node_network_receive_drop_total{device="eth0"}[5m])
~~~

Tên metric phụ thuộc exporter/version; **device="eth0"** là ví dụ và có thể không phải interface thật. **Không dùng irate** cho mọi cảnh báo dài hạn chỉ vì spike sắc hơn; cũng không dùng window quá dài để làm biến mất microburst.

## 8. Throughput, latency, concurrency và Little's Law

Trong hệ thống ổn định với định nghĩa nhất quán về ranh giới đo, quy tắc Little:

\[
L = \lambda W
\]

Với **L** là số lượng requests trung bình đang ở trong hệ thống, **λ** là throughput trung bình (requests/giây) và **W** là thời gian một request lưu trong hệ thống (giây).

Ví dụ **500 requests/s** và **0,20 s** trung bình:

\[
L = 500 \times 0.20 = 100\ \text{requests in flight (trung bình)}
\]

Nếu throughput giữ khoảng 500/s nhưng mean latency thành 1,2 s:

\[
L \approx 600\ \text{requests in flight}
\]

Đó là dấu hiệu concurrency/queueing tăng **nếu hệ thống gần trạng thái ổn định và cùng population**, nhưng không nói **NIC, proxy hay DB** là nơi tích tụ. Trong lúc traffic ramp-up, retries, timeout/drop, rate giới hạn và backlog liên tục tăng, giả định stationarity có thể không đúng.

**Không thay W bằng p99** rồi áp Little để suy p99 concurrency. Công thức áp dụng với **trung bình**, không phải phân vị.

## 9. Phân vị p95/p99: không cộng trừ theo chặng

Giả sử:

~~~text
Client p99 end-to-end: 1000 ms
Proxy p99 upstream:     600 ms
Backend p99 handler:    450 ms
~~~

**Không được suy “network p99 = 1000 − 600 − 450 = −50 ms”.** Các phân vị có thể đến từ **những requests khác nhau**; hệ thống còn retries, parallel spans, sampling và queue. Trong một request cụ thể, có thể phân tích **critical path** và thời gian overlap:

~~~text
request-id=R123
client total             920 ms
  proxy downstream wait   80 ms
  upstream attempt #1    500 ms (timeout)
  upstream attempt #2    240 ms (backend processing 170 ms)
  response return         20 ms
  other/scheduling        80 ms
~~~

Các số chỉ minh họa; **span semantics phải rõ** để biết chúng nối tiếp hay chồng lấn. Với fan-out, tổng thời gian các spans con có thể lớn hơn end-to-end duration vì chạy song song.

**SLO phải dùng population chuẩn của user operations**, không dùng p99 chỉ của **successful requests** để kết luận hệ thống khỏe khi timeouts đã bị loại khỏi histogram.

## 10. Đơn vị và chiều của dữ liệu là phần của nguyên nhân

| Phép đo | Đơn vị phổ biến | Cạm bẫy |
| --- | --- | --- |
| NIC speed | **bits/s** | So với bytes/s nhưng quên nhân 8 |
| Network packet rate | **packets/s** | Có thể bão hòa PPS khi Mbps còn thấp |
| RTT | **ms** hoặc **µs** | Chênh 1.000 lần khi join |
| TCP retransmits | **segments/s** hoặc **bytes/s** | Không đồng nhất với request failure count |
| Proxy duration | **ms, µs, ns, s** tùy sản phẩm | Một số metric durations là histogram seconds |
| Backend throughput | requests/s | Retries có thể làm backend attempts/s khác client operations/s |
| CPU utilization | % một core hay % toàn node/cgroup | 100% một core bị giấu trong trung bình 8 cores |
| Queue length | requests/connections/packets | Không thay thế queue wait duration |

Một NIC 10 Gbit/s truyền **400 MB/s** tương đương khoảng **3,2 Gbit/s** payload theo phép đổi 8 bits/byte, **không phải 400 Mbit/s**. Overhead L2/L3/L4 và cách counter tính bytes làm mức utilization trên wire khác payload application; chỉ so khi biết **đơn vị và phạm vi**.

## 11. NIC: đo tải theo chiều, tốc độ và packet rate

Một interface có thể bão hòa **RX** nhưng TX nhàn rỗi, hoặc ngược lại. Khi đo:

- **RX bytes/s và TX bytes/s** so với link rate/shape rate tương ứng.
- **RX packets/s và TX packets/s**: PPS cao do gói nhỏ có thể giới hạn CPU/driver trước khi Mbps cao.
- **RX/TX errors** (CRC, frame, carrier tùy driver) khác **RX/TX drops** do hết buffer/queue hoặc policy.
- **Broadcast/multicast** và kích thước gói; bão broadcast/ARP có thể tăng CPU mà ít application throughput.
- **Interface state, negotiated speed/duplex** nếu môi trường có link vật lý; trong VM/veth link speed được báo có thể **không phản ánh thực tế quota của hypervisor**.

Ví dụ interface RX khoảng **900 Mbit/s liên tục trên giới hạn 1 Gbit/s**, RX drops và TCP RTT đồng thời tăng gợi nghi bão hòa. Nhưng **CPU softirq 100% một core ở mức 150 Mbit/s với packet size nhỏ** cũng có thể là choke point. Cần quan sát limit thực, không chỉ tỉ lệ phần trăm link speed danh nghĩa.

### Lệnh Linux đọc NIC

~~~bash
ip -br link
ip -s link show dev eth0
cat /sys/class/net/eth0/statistics/rx_packets
cat /sys/class/net/eth0/statistics/rx_dropped
cat /sys/class/net/eth0/statistics/tx_packets
cat /sys/class/net/eth0/statistics/tx_dropped
~~~

**eth0 là tên ví dụ**; container có thể dùng veth, host dùng ens5, bond0, vlan, tunnel hoặc cloud ENI. Lấy **hai lần đọc có timestamp** hoặc metrics exporter để suy rate; một snapshot cumulative không đủ. Đừng cộng host NIC và container veth bytes để xem là hai traffic streams độc lập khi chúng là **cùng packets ở hai điểm quan sát**.

## 12. NIC errors, drops và discards: không đồng nghĩa packet loss trên wire

| Counter | Điều có thể gợi ý | Không thể khẳng định |
| --- | --- | --- |
| **rx_errors** | Lỗi receive do driver/hardware | Mọi packets lỗi là app requests |
| **rx_dropped** | Packet bị loại theo định nghĩa interface/driver | Bị drop vì network congestion tại hop xa |
| **tx_dropped** | Kernel/driver TX không chuyển tiếp được một số packets | Đích đã không nhận vì lỗi ISP |
| **rx_crc_errors** (nếu có) | Vấn đề physical/L2 integrity | Lỗi application TLS |
| **missed/overrun/no_buffer** | RX ring hoặc driver không kịp nhận | Chỉ cần nâng MTU là hết |
| **queue_discards** | Packet bị bỏ trong qdisc/queue theo chính sách | NIC vật lý bị hỏng |
| **ethtool driver stats** | Counters đặc thù NIC/firmware | Các nhà cung cấp định nghĩa giống nhau |

**Tên/ý nghĩa counter có thể khác theo driver và kernel**. Một counter **rx_dropped** có thể tính những packets loại vì lý do khác lỗi vật lý. Cần docs của driver, time series, cùng traffic workload và kết quả TCP để đánh giá impact.

Ví dụ lệnh chỉ đọc, cần quyền và tính năng tương ứng:

~~~bash
ethtool eth0
ethtool -S eth0
ethtool -g eth0
tc -s qdisc show dev eth0
~~~

**ethtool -g** đọc ring parameters, không chỉnh ring; **tc -s qdisc show** đọc qdisc/counters. Không chạy **ethtool -G** hay **tc qdisc change** trong chẩn đoán quan sát nếu chưa có phê duyệt.

## 13. Qdisc, kernel TX queue và microburst

Một mạng đạt trung bình **200 Mbit/s** vẫn có thể có **microbursts lên giới hạn egress** trong vài milliseconds, tạo queue buildup hoặc drops mà biểu đồ 1 phút không thấy.

~~~text
10:00:00.001    0.2 Gbit/s
10:00:00.010   10.0 Gbit/s burst
10:00:00.015   qdisc queue full → drops
10:00:00.100    0.1 Gbit/s
Trung bình trong 1 phút rất thấp so với port speed
~~~

Điểm cần xem:

1. **qdisc backlog/drops/overlimits** tại interface thật.
2. **NIC TX ring** và driver queue stats; ảo hóa/cloud có thể thêm hidden shaping/credits.
3. **Packet pacing, QoS, tc shaping** và bandwidth limits của instance/ENI.
4. **TCP send-q, RTT, retrans** cùng cửa sổ.
5. **Per-second/sub-second monitoring** hoặc packet timestamps khi được phép.

Một counter **overlimits** có thể là số lần qdisc xử lý tình huống shape/pacing theo định nghĩa, **không đồng nghĩa dropped packets**. Cần biết algorithm qdisc (fq, fq_codel, cake, tbf, mq...) và counter semantics.

## 14. Interrupts, softirq, NAPI và CPU theo core

Packet receive path trên Linux có thể cần **interrupts, NAPI polling, softirq (NET_RX)**. Khi một receive queue bị gắn hoặc tập trung vào một CPU, core đó có thể bão hòa trong khi **node CPU 30%**, dẫn tới queue/drops và TCP latency.

~~~bash
cat /proc/interrupts
cat /proc/softirqs
cat /proc/net/softnet_stat
mpstat -P ALL 1 5
~~~

**mpstat** thuộc sysstat, có thể không cài. **/proc/net/softnet_stat** trình bày giá trị **hex theo CPU** với semantics vị trí field phụ thuộc kernel; **không diễn giải một cột không xác nhận version**. So **delta theo thời gian** các chỉ số backlog/drop/time_squeeze tương ứng thay vì kết luận từ con số thô.

Nếu thấy một core **%softirq rất cao**, per-queue NIC packets chênh lệch và rx_missed/rx_dropped tăng, có thể nghi **receive processing bottleneck**. Nhưng load phân phối phụ thuộc RSS/RPS/IRQ affinity, CPU pinning, container quotas; cần xem topology thật. Không thay IRQ affinity/RSS/CPU frequency trước khi đo và đánh giá tác động tới workloads khác.

## 15. Cloud virtual NIC và host-veth: chọn đúng tầng quan sát

Một request Kubernetes có thể đi:

~~~text
Pod eth0 (veth)
  → host veth peer
  → CNI overlay/eBPF/bridge
  → host NIC (ens5)
  → cloud fabric / underlay
~~~

Counters Pod eth0, host veth và host ens5 là **các điểm quan sát khác nhau trên có thể cùng một flow**; có thể còn traffic của nhiều Pods, overlay encapsulation, NAT, service routing. Nếu chỉ một Pod lỗi:

- So **Pod/namespace interface, Pod CPU throttling**, host NIC và CNI drop/flow logs.
- Đọc **node placement** để xem lỗi cùng node, cross-node hay cross-zone.
- Phân biệt **overlay MTU**, fragmentation/PMTU và underlay errors.
- Xem cloud bandwidth/packet-per-second quotas hoặc accelerated networking policies theo provider.

**Đừng cộng NIC bytes của tất cả lớp thành throughput hệ thống.** Và **host NIC không có rx_dropped** chưa phủ nhận CNI/eBPF/NetworkPolicy drops ở upstream của Pod. Một interface ảo báo 10 Gbit/s không phải cam kết cloud instance có 10 Gbit/s thực.

## 16. TCP: xác định đúng một connection, nguồn, đích và trạng thái

~~~bash
ss -tn
ss -tin
ss -lnt
ss -s
~~~

Trong output **ss -tin** trên các Linux/iproute2 versions phù hợp, có thể thấy **rtt, rttvar, cwnd, ssthresh, retrans, bytes_acked, bytes_received, delivery_rate, pacing_rate, rto**... Không phải kernel nào cũng xuất đủ fields. Đọc đúng **5-tuple**, trạng thái ESTAB/SYN-SENT, route/interface, và thời điểm; một host có hàng nghìn connections với những RTT rất khác.

Các trạng thái:

| Trạng thái | Gợi ý | Không suy được |
| --- | --- | --- |
| **SYN-SENT** | Client đang thử mở TCP | SYN đã đến server |
| **SYN-RECV** | Server có handshake đang chờ hoàn tất | App accept thành công |
| **ESTAB** | TCP handshake đã được thiết lập theo kernel | TLS/HTTP/DB xử lý tốt |
| **CLOSE-WAIT** | Peer đã gửi FIN, app local chưa đóng socket | Tất cả CLOSE-WAIT là mạng lỗi |
| **TIME-WAIT** | Giai đoạn TCP sau đóng connection | Mặc định là leak nếu số lớn |
| **FIN-WAIT** | Một phần shutdown state | RST/packet loss chắc chắn |

Không dùng **netstat snapshot đếm TIME-WAIT** làm cơ sở tự tăng ephemeral range hoặc thay kernel sysctl; cần rate connections, port pressure và socket lifecycle theo process.

## 17. RTT không phải application latency

**Round-trip time (RTT)** của TCP thường đo thời gian gửi dữ liệu được ACK theo thuật toán kernel. **HTTP request duration** có thể dài do:

- Chờ connection pool/queue trước khi dữ liệu tới socket.
- TCP connect + TLS handshake và DNS (nếu chưa reuse).
- Backend queue/wait, database calls, GC/locks.
- Proxy retries/multiple attempts hoặc rate limiting.
- Chuyển bytes lớn qua băng thông hạn chế.

Ví dụ:

~~~text
TCP smoothed RTT:       8 ms
HTTP response total: 1600 ms
  queue at proxy:      950 ms
  backend handler:    560 ms
  transfer/other:      90 ms
~~~

Trong trường hợp ấy, **RTT 8 ms** không chỉ ra nguồn 1.600 ms. Ngược lại RTT tăng từ 8 lên 180 ms cùng NIC queue buildup/packet drops có thể là bằng chứng mạnh về congestion trên đường, nhưng **không phải xác nhận hop cụ thể** nếu chưa có capture/counters hai phía.

## 18. TCP retransmission: bằng chứng có mất hoặc thiếu ACK, không chỉ rõ nguyên nhân

TCP retransmission xảy ra khi bên gửi cho rằng segment cần được phát lại (RTO/fast retransmission/recovery); nguyên nhân có thể **packet hoặc ACK bị mất**, reordering, spurious retransmission, path congestion, wireless/intermediate drops hoặc capture artifacts.

~~~bash
nstat -az
cat /proc/net/snmp
cat /proc/net/netstat
~~~

Các counters như **TcpRetransSegs** hoặc **TcpExt** fields cho thấy số liệu kernel-level, cần đọc **delta và định nghĩa**; không mặc định 1 retransmitted segment tương đương 1 failed HTTP request. **nstat** có thể không có hoặc tên fields khác tùy kernel/sysstat.

**tcp.analysis.retransmission** của Wireshark là nhãn phân tích, không phải lời xác nhận packet thực bị mất ở hop. TCP sequence có thể bị lặp trong capture do offload/mirror/dup capture hoặc observation point; phải đối chiếu **ACK/SACK/timestamps, tcpdump drops và NIC offload**.

Khi retrans tăng:

1. Ghép đúng **TCP 5-tuple và direction**.
2. Xem **RTT/RTO/cwnd/window**, NIC and qdisc drops, reverse path.
3. Capture **hai phía** nếu có thể để tìm hop mất/không ACK.
4. So với **request timeout, proxy upstream connect failures** theo cùng thời gian.
5. Phân biệt **tải tăng trước khi retrans** với retrans tăng trước khi tải application giảm.

## 19. cwnd, rwnd, receive window zero và BDP

TCP throughput có thể bị giới hạn bởi **congestion window (cwnd)**, **receiver advertised window (rwnd)**, **RTT**, application sender/receiver và các giới hạn khác. Xấp xỉ đơn giản trong một số trường hợp:

\[
\text{throughput}_{max}\lesssim\frac{\min(cwnd,rwnd)}{RTT}
\]

Phải đổi cwnd/rwnd về **bytes**, RTT về giây; cwnd của Linux **ss** có thể tính theo segments, cần MSS để quy đổi. Đây chỉ là mô hình trực giác, không thay thuật toán thực của CUBIC/BBR/flow control/pacing và application behavior.

**Bandwidth-delay product (BDP)**:

\[
BDP=bandwidth\times RTT
\]

Ví dụ tuyến 1 Gbit/s, RTT 80 ms có BDP **10 MB** (xấp xỉ 10.000.000 bytes theo đơn vị thập phân). Nếu window thực chỉ 256 KiB và không có cơ chế khác, một flow đơn lẻ khó lấp đường 1 Gbit/s. Nhưng **không tự tăng kernel TCP buffer** khi chưa xác minh receiver window, autotuning, application read rate và policy.

**TCP ZeroWindow** có thể nghĩa **receiver/application không đọc socket kịp**, gây nghẽn ở backend, không nhất thiết mạng mất packet. Phân biệt receiver window constrained với sender congestion window, app backpressure và packet loss.

## 20. Listen backlog và accept queue: TCP established chưa chắc app nhận

Với Linux:

~~~bash
ss -lnt
ss -lnt sport = :8080
nstat -az
~~~

Ở **socket LISTEN** với Linux/iproute2 thông thường, **Recv-Q** thường biểu diễn số connections đang đợi được **accept** và **Send-Q** biểu diễn giới hạn backlog đã cấu hình; cần xác nhận version/semantics. Counters như **TcpExtListenOverflows** và **TcpExtListenDrops** (nếu được kernel export) giúp phát hiện listen/accept queue pressure.

Một process có **CPU trung bình thấp** nhưng event loop bị block hoặc accept thread không được schedule có thể làm backlog tăng; clients thấy **connect timeout/reset** dù NIC bytes thấp và route tốt.

**SYN backlog** (handshakes chưa hoàn tất) khác **accept queue** (connections đã hoàn tất chờ app accept). SYN cookies hoặc kernel tuning có thể thay hành vi. Không bật/tắt SYN cookies, tăng **somaxconn** hay chỉnh tcp backlog trước khi xác định app accept latency, attack load và ownership.

## 21. TCP send-q và recv-q: phân biệt sender, receiver và ứng dụng

Một socket ESTAB có:

~~~text
Client A → Server B:
  Send-Q tăng, bytes outstanding cao
  TCP RTT tăng / retrans tăng

Server B:
  Recv-Q tăng, application worker đang block
  Advertised receive window nhỏ hoặc ZeroWindow
~~~

**Send-Q cao** có thể nghĩa dữ liệu chưa được ACK hoặc chưa được kernel phát hết theo kernel/socket state; cần xem **ss -ti** và các counters thực, không mặc định network packet loss. **Recv-Q cao** gợi bên nhận có dữ liệu chưa được ứng dụng đọc; nguyên nhân có thể backend event loop, CPU scheduling, thread locks hoặc app cố tình backpressure.

Nếu receiver quảng bá **ZeroWindow**, sender không thể gửi thêm payload theo TCP flow control dù network path không loss. Một team chỉ thấy client throughput thấp và tăng bandwidth quota sẽ không chữa **ứng dụng receiver không đọc**.

Quan sát ở đúng hai phía của **một TCP connection**, bởi proxy termination tạo sockets khác; **Recv-Q của proxy upstream connection** không phải Recv-Q của backend trong mọi mô hình proxy.

## 22. Connection churn, TIME_WAIT và giới hạn ephemeral ports

Một ứng dụng tạo **một TCP/TLS connection cho mỗi HTTP request** thay vì reuse có thể sinh:

- **SYN rate, TLS handshake rate và CPU** tăng.
- **TIME_WAIT** nhiều ở phía chủ động đóng.
- **SNAT port usage** tăng trên NAT gateway/proxy; có thể chạm giới hạn port mapping.
- **Proxy upstream_cx_connect_fail / connect_timeout** tăng.
- p99 cao do DNS/connect/TLS overhead dù RTT thấp.

Để phân biệt:

~~~bash
ss -s
ss -tan state time-wait
ss -tan state syn-sent
cat /proc/sys/net/ipv4/ip_local_port_range
~~~

Các lệnh chỉ đọc, nhưng danh sách sockets có thể lớn và chứa địa chỉ nhạy cảm; **đừng dump toàn bộ vào ticket**. **TIME_WAIT tự nó là trạng thái TCP bình thường**, không đủ cơ sở kết luận hết ephemeral ports. Cần đo **connection attempts/s, active connections, NAT port allocation failures, cụm source IP/port**, app pool config và tỷ lệ reuse.

**Không tự bật tcp_tw_reuse, giảm FIN_TIMEOUT, tăng dải ephemeral hoặc tắt keep-alive** khi chưa có thiết kế/approval; những thay đổi này có thể gây lỗi liên quan NAT/sequence hoặc tác động toàn host.

## 23. Packet capture phải theo đúng hop và hướng

Một proxy terminate TCP:

~~~text
Client :53120 → Proxy :443     TCP connection #1
Proxy  :43618 → Backend :8080 TCP connection #2
Backend:8080  → Proxy :43618  response của #2
Proxy  :443   → Client :53120 response của #1
~~~

**TCP seq/ACK giữa #1 và #2 không liên quan trực tiếp.** Ghép bằng proxy logs **request ID, selected upstream host, timestamps, duration và retry attempt index**; có thể thêm trace IDs. Với HTTPS, PCAP ở ngoài TLS termination chỉ cho thấy encrypted records/packet timing, không có HTTP payload khi không được giải mã hợp pháp.

~~~bash
# Ví dụ trên một Linux host được cấp quyền; eth0 và IP là giả định
sudo tcpdump -i eth0 -nn -s 160 -c 300 \
  'tcp and host 192.0.2.10 and port 8080'
~~~

Khi đánh giá capture, ghi **interface, direction, namespace, capture filter, wall clock/UTC, snaplen, drops, offload (TSO/GSO/GRO/LRO)**. NIC offload có thể làm packet sizes và TCP checksums trong capture tại host khác wire; không tắt offload production chỉ để làm PCAP “đẹp”.

Nếu một capture thấy SYN rời source nhưng capture đích không thấy, cần xét **clock skew, filter/namespace, NAT/TUN, mirror sampling, packet drops trong capture** trước khi quy hop cụ thể. Khi capture packet ở backend đã có ACK mà client timeout, kiểm tra **proxy downstream queue/return path** thay vì chỉ nhìn backend.

## 24. Proxy downstream và upstream là hai miền đo khác nhau

**Downstream** là kết nối/request từ client tới proxy; **upstream** là kết nối từ proxy tới backend. Proxy có thể:

- Nhận client request rồi **chờ route/cluster/connection pool** trước khi tạo upstream attempt.
- Reuse một upstream TCP connection cho nhiều logical requests.
- Trả **local reply** (403/503/429) mà **không gửi request tới backend**.
- Retry một operation sang nhiều upstream hosts.
- Buffer hoặc stream request/response bodies theo backpressure.
- Terminate TLS và mở TLS mới giữa proxy↔backend.

Ví dụ:

~~~text
T0  Client request arrived downstream at proxy
T1  Proxy route matched
T2  Request entered pending queue
T3  Upstream connection acquired (pooled or new)
T4  Backend received request
T5  Backend sent headers
T6  Proxy sent response downstream
~~~

Các mốc **không luôn sẵn có trong một log field**; xác định semantics cụ thể của proxy. Nếu T2→T3 = 1.200 ms còn T4→T5 = 40 ms, khả năng **proxy pool/queue** mạnh hơn “backend tính toán chậm”, nhưng cần so metrics pool và backend concurrency để biết **vì sao pool thiếu capacity**.

## 25. Envoy: dùng cluster metrics và response details để định vị

Trong hệ thống dùng Envoy, các metric names có thể gồm những family như:

| Nhóm metric (ví dụ phổ biến) | Có thể trả lời | Giới hạn |
| --- | --- | --- |
| **upstream_cx_active / upstream_cx_total** | Bao nhiêu upstream connections hiện hành/được tạo | TCP connections không bằng HTTP/2 streams |
| **upstream_cx_connect_fail** | Bao nhiêu lần kết nối upstream không thành | Không chỉ ra root cause L3/L4/TLS |
| **upstream_rq_active** | Request upstream đang xử lý | Có thể bao gồm nhiều HTTP/2 streams |
| **upstream_rq_pending_active** | Request đang chờ upstream capacity | Không cho biết queue wait p99 nếu không có timing |
| **upstream_rq_pending_overflow** | Requests bị từ chối do limit pending | Các biến thể version/cluster config khác nhau |
| **upstream_rq_timeout** | Upstream request timeout | Timeout có thể do backend/network/proxy budget |
| **upstream_rq_retry** | Số attempts retry | Logical requests và attempts khác denominator |
| **upstream_cx_pool_overflow** | Connection pool/circuit breaker limit | Cần xem limits và active workloads |
| **upstream_rq_time** | Thời gian upstream theo Envoy histogram | Không mặc định là toàn bộ client duration |

**Tên/cấu trúc/scope stats thay đổi theo Envoy version, config và telemetry mapping**; các tên trên là gợi ý điều tra, không cam kết xuất hiện nguyên văn trong mọi cluster. Nên dùng **service/cluster/route/backend** labels phù hợp, không gộp ingress với sidecar outbound.

Access log có thể ghi **response_code_details, response_flags, upstream_host, upstream_cluster, duration, upstream_service_time** khi được bật. Các flags như **UF, UT, UH, UO, NR** là chỉ dẫn, **không tự chứng minh root cause** nếu không ghép cluster/EDS/policy và TCP evidence. Một **503 từ backend** khác một **503 local reply của Envoy**; cần xác định response origin.

## 26. NGINX: thời gian request và upstream không cùng nghĩa

Với NGINX reverse proxy, các biến timing phổ biến:

| Field | Nghĩa khái quát | Cạm bẫy |
| --- | --- | --- |
| **$request_time** | Thời gian xử lý request theo định nghĩa NGINX, gồm cả client I/O | Có thể chịu ảnh hưởng client upload/download chậm |
| **$upstream_connect_time** | Thời gian thiết lập kết nối tới upstream | Connection reused, TLS và version ảnh hưởng |
| **$upstream_header_time** | Thời gian đến khi nhận upstream response header | Có thể gồm backend wait và network |
| **$upstream_response_time** | Thời gian nhận upstream response theo attempt | Không trùng total request_time |
| **$upstream_addr** | Backend endpoint được chọn | Khi retry có thể có nhiều endpoints |
| **$upstream_status** | HTTP status của các upstream attempts | Có thể nhiều status hoặc không có upstream |

Các trường có thể là **dấu gạch ngang, nhiều giá trị phân tách bởi dấu phẩy/dấu hai chấm tùy retry/upstream group**, không nhất thiết một số duy nhất. Phải kiểm tra format hiện có; **không bật full request body/headers** để thu timings. **$request_time rất cao nhưng upstream_response_time thấp** có thể do client chậm, response buffering, request upload hoặc proxy queue trước upstream; cần so logs/TCP.

NGINX không tự cung cấp đầy đủ latency histogram khi log format chưa được cấu hình. Nếu muốn thêm observability, đề xuất thay đổi có kiểm soát, sampling và redaction.

## 27. HTTP/2 và gRPC: connection pool không chỉ là số sockets

Trong HTTP/2, **nhiều streams cùng chia sẻ một TCP connection**, chịu các giới hạn **max concurrent streams, flow-control windows, proxy scheduling**. Vì vậy:

- **upstream_cx_active thấp** chưa có nghĩa upstream không bận; một connection có thể có nhiều streams.
- **pending requests cao** có thể do giới hạn streams/connection, circuit breaker hoặc backend concurrency.
- **TCP receive window bình thường** không loại trừ **HTTP/2 stream-level flow control** hoặc backend đọc body chậm.
- Một **gRPC stream dài** có thể giữ concurrency mà request count/s thấp.
- **grpc-status=14** không đồng nghĩa TCP packet loss; cần deadline, reset reasons, upstream app status.

Khi so connections, requests và streams, ghi chính xác metric nghĩa là **TCP connection**, **HTTP stream**, **request attempt** hay **business operation**. Nếu không, một bảng “300 requests / 12 connections” không đủ nói pool bị nghẽn.

## 28. Retry amplification: ít lỗi client không có nghĩa backend khỏe

Giả sử client phát **1.000 logical requests/s**, proxy retry một lần với **20%** requests thất bại attempt đầu:

\[
\text{upstream attempts/s}=1000+0.20\times1000=1200
\]

Nếu backend gần capacity limit, retries thêm **200 attempts/s** có thể tăng queue và tạo vòng phản hồi:

~~~text
Backend chậm → upstream timeout → proxy retry
   → backend load tăng → backend càng chậm
   → circuit breaker / pending overflow / 503
~~~

**Không tính retry success vào client success denominator hai lần**. Theo dõi:

- Client **operations/s** và error/timeout rate.
- Proxy **upstream attempts/s, retry attempts/s, per-try timeout, selected hosts**.
- Backend **accepted requests/s, in-flight, rejected/shed/s, work cost**.
- **Idempotency**: retry POST/payments có thể gây side effects nếu không có idempotency semantics.

Đừng tăng retry count hoặc timeout toàn bộ để “giảm 503” khi backend đang quá tải; ưu tiên định vị chính xác **timeout phát sinh trước hay sau backend processing**, giới hạn retry budget và xử lý capacity/queue gốc.

## 29. Proxy connection pool: saturation hay backend slow?

Hai tình huống có **pending queue** giống nhau:

| Tình huống | Proxy pool | Backend | Hướng xác minh |
| --- | --- | --- | --- |
| Pool max connections quá nhỏ | Active chạm limit, pending tăng | CPU/DB thấp, handler nhanh | Pool config, queue wait, concurrency |
| Backend chậm gây giữ sockets | Active chạm limit, pending tăng | Busy workers/DB wait cao | Backend spans, GC/DB metrics |

Không tự động tăng pool limit: **nới pool** có thể đưa nhiều requests hơn vào backend đang nghẽn và gây sự cố tệ hơn. Ngược lại, chỉ tăng backend replicas mà proxy **không cập nhật endpoint/EDS** hoặc bị connection limit không đổi có thể không tăng throughput.

**Chẩn đoán tốt:** chứng minh queue **bắt đầu ở đâu** và tài nguyên **giới hạn chỗ đó**. So thời điểm pool active/pending, backend in-flight, backend service time, latency và rate completions, không chỉ tỷ lệ CPU.

## 30. Endpoint discovery và load balancing tạo nghẽn cục bộ

Một Service có 20 backend Pods nhưng traffic thực dồn vào 2 Pods vì:

- Endpoint discovery xDS/EndpointSlice stale.
- Session affinity/sticky cookies hoặc connection pinning.
- HTTP/2 long-lived connection/streams làm load không cân.
- Weighted routes/subset policy chỉ chọn một version.
- Healthcheck readiness/ejection loại phần lớn endpoints.
- Client locality/zone preference, DNS cached addresses hoặc LB target registration.

**Tổng backend CPU trung bình 25%** có thể che hai Pods đang 100% busy. Cần xem **per-Pod/per-endpoint request rate, pending, process CPU, GC, queue, upstream_host**, và kiểm tra healthy endpoints theo thời điểm. Một upstream cluster có **no healthy upstream** khiến 503 ngay cả khi NIC/server khác nhàn rỗi.

Không đổi load-balancing policy hoặc tắt session affinity theo suy đoán; có thể phá session state của ứng dụng. Trước tiên chứng minh mapping requests→backend và health/weights đúng thiết kế.

## 31. Backend throughput, concurrency và service time phải cùng population

Backend có thể phục vụ **600 requests/s** với **mean handler 50 ms** và trung bình khoảng **30 in-flight requests** ở phần handler, nhưng request end-to-end còn phải chờ queue tại proxy/worker.

Các đại lượng:

| Metric | Cần định nghĩa |
| --- | --- |
| **Requests received/s** | Request nào được tính: HTTP attempts, gRPC streams, business operations? |
| **Completed/s** | Bao gồm 2xx/4xx/5xx/timeouts/cancelled không? |
| **Active/in-flight** | Bắt đầu từ ingress accept, thread assignment hay handler invocation? |
| **Queue wait duration** | Chờ worker, connection, DB connection, semaphore hoặc event loop? |
| **Handler duration** | Có gồm DB/remote calls hoặc chỉ CPU logic? |
| **Dependency latency** | Cùng request ID và parent span không? |
| **Rejections/s** | Bị reject trước hay sau request admission? |

**Accepted request/s cao** trong một khoảng không chứng minh backend đủ capacity khi **queue length liên tục tăng** và completions/s không tăng tương ứng. **CPU trung bình thấp** không loại trừ single-threaded bottleneck hoặc DB pool saturation.

## 32. CPU trung bình và CPU theo core/cgroup

Một container trên node 16 cores dùng **1 core 100%** có thể xuất hiện trên dashboard node là **6,25% toàn node**, trong khi Java event loop hoặc TLS worker quan trọng đã bão hòa. Trên Kubernetes, **CPU quota/throttling** có thể khiến process bị trì hoãn dù node còn CPU rảnh.

Nếu được phép:

~~~bash
top -H
ps -eo pid,tid,pcpu,comm --sort=-pcpu
cat /proc/stat
~~~

Với cgroup v2, các file thống kê như **cpu.stat**, **cpu.max**, **cpu.pressure** có thể hữu ích, nhưng đường dẫn cgroup và cách map container tùy hệ thống:

~~~bash
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
~~~

Không đọc cgroup root rồi kết luận cho một Pod cụ thể nếu process thuộc sub-cgroup khác. **CFS throttling** cần so **throttled periods/time** theo khoảng và workload; **CPU PSI** phản ánh thời gian tasks bị delay vì pressure theo nghĩa kernel, không đồng nhất với một core 100%.

Nếu proxy hoặc backend **p99 spikes trùng throttling và run-queue**, nghi CPU scheduling/cgroup; xác nhận qua trace/queue wait trước khi tăng quota hoặc scale diện rộng.

## 33. Thread pool, event loop lag và lock contention

Backend có thể nghẽn dù network TCP đã tốt:

~~~text
Proxy → Backend TCP established
Backend accepted 1000 requests/s
Java HTTP executor: 100/100 worker threads busy
Task queue: từ 50 tăng lên 8.000
Database call wait: chỉ 10 ms
Client p99: từ 100 ms lên 6 s
~~~

**Cơ chế ứng viên:** request chờ worker/thread pool. Cần đo **executor active threads, queue depth, queue wait, event loop lag, lock contention, thread dumps có giới hạn, CPU per-thread**.

Với event-loop framework, một blocking operation trên event loop có thể ngăn đọc sockets và xử lý callbacks, gây **TCP Recv-Q tăng/ZeroWindow**, đồng thời proxy upstream response timeout. Đây là **backpressure từ ứng dụng sang TCP**, không phải bằng chứng mạng bị packet loss.

**Không tăng thread pool kích thước lớn tùy tiện**: nếu công việc thực phụ thuộc DB pool có 20 connections, thêm 500 workers có thể làm queue chuyển từ worker pool sang DB pool, tăng bộ nhớ/lock contention và p99.

## 34. Database connection pool là bottleneck thường bị nhầm là mạng

Ví dụ backend có:

~~~text
HTTP requests/s:       400
DB pool max:           20
DB active connections: 20/20
DB pending requests:   180
DB query service time:  5 ms
DB connection acquire wait p99: 2.5 s
Proxy upstream timeout: 3 s
~~~

Ngay cả khi DB query trung bình 5 ms, **thời gian chờ lấy connection** có thể lớn do transaction giữ connection lâu hoặc leak. Cần phân biệt **DB pool wait** với **DB query execution time**, và **database CPU/locks/IO**.

Trong Java với HikariCP có thể thấy các family metric như **hikaricp_connections_active**, **hikaricp_connections_pending**, **hikaricp_connections_timeout_total** khi telemetry được bật; tên labels phụ thuộc framework/exporter. Không khẳng định mọi Java app dùng HikariCP.

Nếu thấy **DB pending tăng trước proxy pending**, một giả thuyết hợp lý là **backend giữ connections upstream quá lâu vì chờ DB**, gây proxy queue thứ cấp. **Không chỉnh MTU hoặc mở firewall chỉ vì proxy trả 504** khi trace chứng minh chờ DB.

## 35. Garbage collection, memory pressure và stop-the-world pauses

Một backend JVM có thể **CPU trung bình thấp**, nhưng **GC stop-the-world 600 ms** làm tạm dừng xử lý request, khiến proxy upstream latency p99 spike, socket Recv-Q tăng và HTTP deadline hết hạn.

Các tín hiệu:

- **JVM GC pause duration distribution**, frequency và collector type.
- **Heap occupancy/allocation rate**, old-gen promotion, direct/off-heap memory.
- **Process RSS, major page faults, host memory PSI/swap** (nếu có).
- **Java thread scheduling**, event loop lag và safepoint pauses.
- **Proxy upstream timeouts** cùng timestamp; request ID và backend instance tương ứng.

GC logs/JFR có thể chứa dữ liệu môi trường nhạy cảm và có overhead; chỉ bật theo JDK/runbook, thời hạn và quyền. **Không tự thay GC collector/heap size** để chữa một p99 spike mà chưa chứng minh đó là GC và đánh giá memory limits/container OOM.

**Một pause 600 ms không giải thích trực tiếp 5 s timeout** nếu request được retry nhiều lần hoặc queue kéo dài; phải ghép timeline và cascading effects.

## 36. Storage, dependency và business logic gây tail latency

Backend có thể trả HTTP sau khi đợi:

~~~text
Backend handler span 1.7 s
  app CPU work            30 ms
  DB connection acquire 900 ms
  DB query              450 ms
  external API call     270 ms
  scheduling/other       50 ms
~~~

Nếu proxy log **upstream_header_time 1.8 s** và backend trace **handler 1.7 s**, nghi phần lớn thời gian **ở backend/dependencies**, không phải path TCP RTT 8 ms. Nhưng thời gian giữa proxy upstream send và backend span start có thể chứa **backend accept/queue**, nên đừng giả định mọi phần chênh lệch là network.

Các dependency hay gây nghẽn: **DB slow query/lock, disk IOPS, cache miss, rate limit, external HTTP service, message broker, filesystem mount, DNS resolver, TLS handshake của dependency**. Chọn metrics đúng tài nguyên và correct cohort; không đổ cho “DB” chỉ vì trace có một DB span nếu phần queue lớn nằm trước.

## 37. OpenTelemetry và distributed tracing: liên kết nhưng không thay thế counters

Trong các hệ thống hỗ trợ OpenTelemetry hoặc tracing tương đương, một logical request có thể mang:

~~~text
trace_id = T-EXAMPLE
  client span
    gateway HTTP SERVER span
      proxy upstream CLIENT span
        backend HTTP SERVER span
          DB CLIENT span
~~~

**Trace ID** nối các spans thuộc cùng request context; **span ID** xác định từng hoạt động. Tùy triển khai, **proxy layer không nhất thiết tạo span**, và request retries có thể có nhiều CLIENT spans. Các propagation headers như **traceparent/tracestate** phải được xác thực, quản lý sampling/privacy và không dùng làm security identity.

**Trace không thay thế NIC/TCP metrics** vì phần lớn traces không có packet-level RTT, qdisc counters hoặc NAPI drops. Ngược lại, counters NIC tổng hợp không có trace ID trực tiếp. Nối chúng qua **time window, source/backend instance, host/node, network interface, upstream host và request cohort**.

### Một trace chậm chưa chứng minh toàn service chậm

Sampling có thể giữ:

- 1% requests ngẫu nhiên.
- Chỉ traces latency cao (tail sampling).
- Chỉ errors hoặc requests có header cụ thể.

**Selection bias:** nếu chỉ giữ slow traces, không tính p99 hay mean toàn service từ chúng mà không biết sampling strategy và weights. Traces tốt để **giải thích cơ chế một số requests**; metrics/histograms đúng population để **đo tỷ lệ/tác động**.

## 38. Exemplars và liên kết metric histogram ↔ trace

Một histogram latency có thể gắn **exemplar** chứa trace reference tới một request đại diện trong bucket (nếu hệ sinh thái hỗ trợ). Quy trình tốt:

1. Nhìn **histogram p99 theo route/backend/version**, xác định cửa sổ xấu.
2. Chọn **trace được exemplars/tracing liên kết** thuộc đúng cửa sổ và cohort.
3. Đọc **critical path** của request chậm: proxy wait, backend handler, DB.
4. So **NIC/TCP counters** trên chính node/Pod của trace, không dùng tất cả cluster.
5. Kiểm tra **ít nhất một mẫu nhanh** cùng cohort để tránh suy từ một outlier đơn lẻ.
6. Đối chiếu số lượng **timeouts/errors không có trace** trong cùng thời gian.

Không đặt **raw trace_id vào label metrics** với mỗi request: cardinality bùng nổ. Exemplars, log correlation hoặc tracing backend đảm nhiệm liên kết ở mức event.

## 39. Histogram aggregation: vì sao không lấy trung bình p99 của replicas

Giả sử một service có hai replicas:

| Replica | Requests | p99 latency |
| --- | ---: | ---: |
| A | 99.000 | 100 ms |
| B | 1.000 | 5.000 ms |

Trung bình không trọng số hai p99 là **2.550 ms**, nhưng **không phải p99 của tổng 100.000 requests**; ngay cả trung bình có trọng số cũng không chính xác. Tính p99 toàn service phải gom phân bố từ **raw observations** hoặc **histogram buckets có cùng boundaries/semantics**, rồi ước lượng quantile.

Với Prometheus classic histogram, ví dụ minh họa:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

**Tên metric, unit, labels và histogram type phụ thuộc instrumentation**. Đây là công thức cho **classic histogram có le bucket**; native histograms dùng cú pháp/aggregation khác. **Không tổng hợp route với request semantics khác** hoặc replicas có buckets không đồng nhất rồi tưởng p99 chính xác.

**Quantile 99% chỉ được xác định có ý nghĩa khi số mẫu đủ**; 5 requests trong một phút không tạo p99 ổn định. Với low traffic, chú ý số lượng observations, errors và absolute durations.

## 40. Không bỏ các timeout khỏi độ trễ chỉ vì chúng không hoàn tất

Một HTTP client có 100 requests:

~~~text
95 requests hoàn tất trong 100 ms
 5 requests timeout sau 10 s và không có response status
~~~

Nếu histogram **chỉ ghi requests trả response**, p99 sẽ khoảng 100 ms và trông rất tốt, trong khi **5% người dùng bị lỗi nặng**. Cần giám sát **end-to-end operation duration kể cả timeout**, error/timeout rate và SLO burn; nếu duration cho failed operations không ghi, bổ sung metric khác.

Với proxy retries, một request business có thể có 3 attempts; histogram backend của attempts và histogram client của operations dùng **denominator khác**, không nên so trực tiếp tỷ lệ thành công như thể cùng population.

Định nghĩa outcome: success, client timeout, 4xx, 5xx, cancelled, policy denied, circuit-breaker reject. **Một 499/ngắt kết nối từ client** có thể do user huỷ, deadline hoặc upstream chậm; cần đọc timeline thay vì quy “lỗi mạng”.

## 41. Cửa sổ quan sát phải bao trùm trước, trong và sau sự cố

Một ví dụ timeline:

~~~text
09:55–10:00   baseline bình thường
10:00:05      deployment v2
10:00:20      backend DB pending tăng
10:00:22      proxy pending tăng
10:00:25      client p99 tăng
10:00:27      upstream timeouts / retries tăng
10:01:00      NIC tx bytes/s tăng nhẹ do retries
10:10:00      rollback
10:10:15      DB pending giảm
10:10:25      proxy pending giảm
10:10:30      client p99 hồi phục
~~~

**Thứ tự thời gian củng cố giả thuyết**, nhưng **correlation không tự chứng minh causation**: một deployment và tải tăng có thể xảy ra cùng lúc. Đối chiếu **version cohorts, unaffected control, dependency timings và biến nào thay đổi**. Nếu timestamp lệch hoặc scrape trễ, không kết luận từ chênh 2 giây.

Muốn so trước/sau, giữ cùng **route, source population, backend pool, protocol, traffic mix, size, concurrency và interval** trong khả năng có thể.

## 42. Thiết kế phép thử có kiểm soát, không dùng tải mạnh trong production

Một phép thử phù hợp cần:

- **Nguồn được cấp quyền**, đích, request method và dữ liệu synthetic không tạo side effects.
- **Một hoặc vài flows**, thời điểm cụ thể, timeout rõ, sample count vừa đủ.
- **Kịch bản baseline và failing** so được: host, route, path, payload size, TLS/proxy.
- Log/counter/capture **trước và sau** với nguồn đồng hồ đồng bộ.
- Có người chịu trách nhiệm, **abort thresholds** (ví dụ error rate/CPU bất thường).
- Không bật **full request body, passwords, tokens** vào log; lưu kết quả theo quyền.

Ví dụ HTTP client đo thời gian thành phần (nếu curl có sẵn):

~~~bash
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 10 \
  --write-out 'lookup=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} code=%{http_code}\n' \
  https://api.example.test/health
~~~

Các **time_*** của curl nói chung là thời điểm **tích lũy từ đầu request**, không phải các segment độc lập để cộng: **TLS riêng ≈ time_appconnect − time_connect** trong trường hợp không có proxy và định nghĩa tương ứng. Với HTTP proxy, reused connection, HTTP/2, DNS cache hoặc redirect, trường có thể là 0 hoặc diễn giải khác. **Một curl test không đại diện traffic mix production**.

Không chạy iperf3/load testing tới môi trường thật nếu chưa có kế hoạch capacity và phê duyệt; mục tiêu của bài là **định vị**, không làm tăng nghẽn khi đang incident.

## 43. Tình huống A — RX ring drop đi cùng TCP retransmission

**Bối cảnh:** Một node phục vụ TCP/443 có **NIC RX packets/s tăng gấp bốn**, rx_missed/no_buffer (driver-specific) bắt đầu tăng, TCP retransmissions của các client tới node tăng và client p99 tăng. Backend handler p95 gần như không đổi.

~~~text
09:55  NIC RX packets/s 80k, rx_missed delta ~0
10:02  NIC RX packets/s 310k, rx_missed delta 15k/min
10:03  client-side TCP retrans rate tăng
10:03  client p99: 180 ms → 1.6 s
10:03  backend handler p95 ~40 ms
~~~

**Giả thuyết mạnh:** receive processing/ring không đủ capacity trên **node có vấn đề**. **Không kết luận cuối** chỉ từ rx_missed vì semantics driver có thể khác; cần thêm **per-queue stats, softirq/IRQ, captures/client retrans, workload PPS**.

**Phân biệt:** Nếu request packet bị drop trước TCP stack, backend handler histogram có thể chỉ gồm requests đã đến nên vẫn đẹp. Không tăng thread pool backend để chữa packet loss trước app. Biện pháp sửa NIC/RSS/ring/instance sizing phải đánh giá tổng tải và được duyệt.

## 44. Tình huống B — Microburst gây qdisc drop dù băng thông trung bình thấp

**Bối cảnh:** Proxy node 10 Gbit/s có TX trung bình 1 phút chỉ 1.2 Gbit/s; 503/timeout tăng trong 5 giây khi job batch bắt đầu. **tc -s qdisc** và exporter sub-second cho thấy qdisc backlog/tx drops trong burst.

**Cơ chế ứng viên:** burst vượt **instantaneous egress/shape capacity**, tạo queue/drop trước khi network bình quân cao. Proxy upstream TCP retrans và RTT tăng đúng cửa sổ.

**Đối chứng:** per-second/sub-second byte/packet rates, qdisc drop delta, NIC TX queues, cloud egress shaping limit và source of burst. Phải xem TCP connection #2 proxy→backend chứ không trộn retrans của downstream TLS.

**Không khắc phục ngay** bằng tăng timeout HTTP hoặc mở rộng buffer vô hạn; queue lớn hơn có thể tăng latency. Xem traffic pacing, QoS, batch scheduling, capacity và fairness qua change process.

## 45. Tình huống C — CPU một core softirq bão hòa, CPU node trung bình 20%

**Bối cảnh:** Node 8 cores có CPU usage tổng 20%. Một core dành nhiều thời gian **NET_RX softirq** gần 100%; packets/s bị dồn trên một RX queue, softnet drop/time_squeeze delta tăng. Client thấy TCP RTT và tail latency xấu khi có nhiều small packets.

**Cơ chế ứng viên:** per-core network processing capacity, RSS/IRQ queue distribution hoặc CPU scheduling bottleneck. **Không nên nói “CPU không nghẽn”** từ trung bình 20%.

**Đối chứng:** mpstat -P ALL, /proc/softirqs, verified softnet_stat field mapping, ethtool per-RX-queue counters, NIC PPS, TCP retrans/ACK timeline. Xem container CPU throttling và core affinity trước khi gán trực tiếp lỗi cho NIC.

**Hướng sửa sau chứng minh:** đánh giá RSS/RPS/IRQ affinity, network-optimized instance hoặc PPS reduction; không chỉnh IRQ distribution khi chưa có owner vì có thể phá pinning/NUMA policy.

## 46. Tình huống D — CNI drop trong cluster nhưng host NIC không có errors

**Bối cảnh:** Chỉ traffic Pod→Pod khác node bị timeout. Host ens5 **rx_dropped không tăng**, nhưng CNI dataplane/flow logs ghi drop tại egress policy hoặc overlay encapsulation. Same-node requests thành công.

**Cơ chế ứng viên:** NetworkPolicy, CNI routing/overlay, MTU hoặc eBPF policy/drop, **không nhất thiết lỗi vật lý NIC**.

**Đối chứng:** source Pod/node, destination PodIP/node, NetworkPolicy identity, CNI drop reason/time, routing/encapsulation và captures tại Pod veth/host NIC. Nếu CNI drop report không có exact 5-tuple/time, chưa thể quy mọi timeout cho cùng policy.

**Không xóa NetworkPolicy hoặc tắt CNI** để “thử hết lỗi”; chính sách có thể đang từ chối traffic không được phép. Xác định scope/rule và xin approval tối thiểu.

## 47. Tình huống E — Backend không đọc socket, TCP ZeroWindow

**Bối cảnh:** Proxy upstream socket ESTAB; TCP connection từ proxy→backend có **ZeroWindow** từ backend, proxy upstream timeout; NIC không có drops và TCP RTT baseline ổn. Java backend event loop lag tăng; một worker bị block chờ filesystem.

**Cơ chế ứng viên:** application receiver không kịp đọc dữ liệu, khiến TCP **receive window khép lại**; nghẽn bắt nguồn ở backend scheduling/IO, biểu hiện thành TCP backpressure. Không phải bằng chứng TCP congestion trên mạng.

**Đối chứng:** TCP advertised rwnd/ZeroWindow từ đúng backend, backend Recv-Q, event loop/thread/IO metrics, proxy upstream write latency và application trace. Xem **direction** ZeroWindow: bên nào quảng bá window 0 là bên đang thiếu khả năng nhận thêm.

**Hướng sửa:** xử lý blocking IO/worker scheduling/consumer logic, không tăng NIC bandwidth hoặc xóa TCP flow control.

## 48. Tình huống F — Accept queue tràn tạo connect failures

**Bối cảnh:** Backend port 8080 đang listen, nhưng dưới spike connect-rate, **ss -lnt** cho thấy Recv-Q gần Send-Q, **TcpExtListenOverflows/ListenDrops** tăng và proxy upstream_cx_connect_fail tăng; backend request handler latency của requests đã được nhận vẫn thấp.

**Cơ chế ứng viên:** accept queue không được drain đủ nhanh; một số clients timeout/connection reset trước khi request đi vào handler. Có thể do app accept loop, CPU scheduling, backlog sizing hoặc connection churn.

**Đối chứng:** Linux listen socket stats theo đúng port, app accept rate, connect-rate/TLS handshakes, proxy connection pooling và OS counters. **Không quy tuyệt đối ListenDrops** chỉ vì counter tăng trên host chứa nhiều services; cần map đúng socket và time.

**Không tăng somaxconn đơn độc** khi app không có khả năng accept/serve thêm; có thể chỉ dời hàng đợi và kéo dài timeout.

## 49. Tình huống G — SYN retrans do đường về, không phải backend handler

**Bối cảnh:** Proxy ở node A mở TCP connection tới backend B:8080; capture B thấy SYN và phát SYN-ACK. Proxy A không thấy SYN-ACK, cứ retrans SYN; backend CPU và service logs không thấy HTTP requests.

**Cơ chế ứng viên:** **return path** hoặc policy/NAT state giữa B→A, không phải handler code. Nếu B capture chứng minh SYN-ACK ra NIC nhưng A không nhận, khu vực nghi vấn nằm **giữa hai điểm capture**.

**Đối chứng:** source/destination IP sau NAT, route tables hai chiều, security group/NACL/CNI policy, captures đúng interface và timestamp. Một **SYN-ACK trên backend** không tự chứng minh underlay đã phát nó; offload/filter/capture drop cần kiểm.

**Không thêm retries HTTP để chữa lỗi TCP return**; retries có thể làm SYN flood nội bộ nặng hơn.

## 50. Tình huống H — Proxy pending chạm limit, backend vẫn nhàn rỗi

**Bối cảnh:** Proxy route chọn đúng cluster, healthy endpoints đủ. **Pending active** tăng, **pending overflow/UO** xuất hiện, active connections chạm configured limit. Backend requests/s thấp hơn năng lực kiểm chứng, worker/DB pool nhàn và handler p95 20 ms.

**Giả thuyết:** cấu hình upstream concurrency/connection pool limit là choke point, hoặc một limit route/cluster khác; chưa nhất thiết backend capacity kém.

**Đối chứng:** effective cluster circuit-breaker limits, number of active/pending connections/streams, endpoint selection, backend admitted/inflight/completions và proxy queue wait. Xác định max concurrent streams nếu HTTP/2.

**Không sửa bằng cách đặt pool unlimited**; thử thay đổi nhỏ với guardrails/canary và xem backend có giữ latency ổn khi concurrency tăng hay không.

## 51. Tình huống I — DB pool nghẽn và proxy là nạn nhân

**Bối cảnh:** Java backend nhận request và trace cho thấy chờ DB connection **2,2 s**, query thực thi 8 ms; DB pool active 20/20, pending tăng từ 0 lên 180. Proxy upstream timeout 3 s, upstream_rq_pending cũng tăng về sau.

**Cơ chế ứng viên:** **DB connection acquisition/transaction holding time** gây chậm backend, giữ upstream requests lâu, làm proxy pool bận và pending tăng thứ cấp.

**Bằng chứng quan trọng:** timeline **DB pending tăng trước proxy pending**, trace DB acquire wait, active transactions, backend request in-flight, upstream_host và absence of NIC drops/TCP RTT surge. Nếu tất cả metrics sampled khác cửa sổ, cần chuẩn hóa timestamps trước.

**Không tăng proxy timeout hoặc backend thread pool trước** khi kiểm tra connection leak, transaction length, DB locks/limits và capacity; có thể tạo queue dài và retry storm.

## 52. Tình huống J — Java GC pause làm proxy timeout theo nhịp

**Bối cảnh:** Mỗi 20–30 giây, một backend JVM gặp **GC stop-the-world pause 800 ms**; client p99 tăng theo nhịp, proxy upstream response time spikes, một số requests 504. NIC drops và TCP retrans rate không tương quan với spike.

**Cơ chế ứng viên:** backend tạm không xử lý app requests khi pause, tích tụ queue/socket reads. Một vài timeouts có thể kéo dài hơn pause vì requests đã nằm trong queue trước/sau.

**Đối chứng:** Java GC pauses/JFR/safepoints đã được thu có kiểm soát, backend thread/queue timings, per-backend proxy upstream durations và exact timestamps; so replicas không pause. Nếu proxy source logs bị lệch đồng hồ, dùng trace span durations.

**Không tăng heap, đổi collector hay restart JVM hàng loạt** khi chưa kiểm tra allocation behavior, memory limit, GC tuning owner và blast radius.

## 53. Tình huống K — HTTP/2 streams quá nhiều nhưng TCP connections ít

**Bối cảnh:** Proxy có 2 upstream TCP connections tới một gRPC backend; dashboard “2 connections active” trông nhàn. Thực tế **1000 active streams**, max concurrent streams/connection có giới hạn, per-stream flow control áp dụng; pending queue và gRPC deadlines tăng.

**Cơ chế ứng viên:** L7 stream concurrency hoặc flow control, không thể bác bỏ bằng số TCP sockets thấp.

**Đối chứng:** active/pending HTTP2 requests/streams, effective max concurrent streams, per-stream/window metrics nếu được export, gRPC deadlines, application active RPCs, backend CPU/thread/event-loop. Nếu per-connection TCP cwnd/rwnd còn bình thường, một số **HTTP/2-level** flow control constraints vẫn có thể nghẽn.

**Không tăng TCP backlog để chữa giới hạn stream**; điều chỉnh HTTP2 concurrency/pools hoặc workload fan-out khi đã chứng minh và có capacity.

## 54. Tình huống L — Retry storm làm NIC TX tăng nhưng NIC không phải root cause

**Bối cảnh:** Backend DB chậm khiến 15% upstream attempts timeout; proxy retry hai lần. **NIC TX packets/s của proxy** tăng cùng 5xx và p99; nhìn dashboard NIC trước có thể suy “network phát quá nhiều gói”.

**Cơ chế:** tăng packet rate có thể **hệ quả của retry amplification**, không phải nguồn gây timeout đầu tiên.

**Đối chứng:** client logical operations/s ổn, proxy retry attempts/s tăng, backend accepted attempts/s tăng, DB wait tăng **trước** NIC traffic spike. Phân biệt retry-initiated connections với retransmission TCP; một **HTTP retry** là một request attempt mới, còn **TCP retransmission** là phát lại segment của cùng connection.

**Không tăng retry count** để che lỗi; giới hạn retry budget/backoff, bảo vệ idempotency và xử lý dependency.

## 55. Tình huống M — Sticky load balancing khiến 2/20 backends quá tải

**Bối cảnh:** 20 backend Pods, cluster CPU trung bình chỉ 18%, nhưng proxy upstream_host cho thấy 80% requests vào hai Pods. Hai Pods đó có worker queues và p99 5 s, còn 18 Pods nhàn.

**Cơ chế ứng viên:** session affinity, long-lived HTTP/2 connections, traffic weights, subset/locality policy hoặc endpoint health/discovery không cân. Chưa thể kết luận load balancer “bug” nếu affinity theo user/session là yêu cầu.

**Đối chứng:** per-Pod request rate, selected upstream_host, LB hashing/affinity, EDS/EndpointSlice, version labels, active streams, backend in-flight, pods affected. Nếu cùng cohort traffic bị pin, toàn service histogram có thể che lỗi theo tenant.

**Biện pháp:** điều chỉnh workload/affinity hoặc scaling/weights có owner và đánh giá session state; không loại bỏ sticky policy tùy tiện.

## 56. Tình huống N — TLS connection churn bão CPU trước handler

**Bối cảnh:** Proxy hoặc backend tạo **một TCP/TLS connection cho mỗi HTTP request**, không reuse. Client operations/s tăng từ 300 lên 1500; NIC bandwidth chưa đầy, nhưng TLS handshakes/s, server crypto CPU, new connections/s và accept queue tăng mạnh. Backend handler service time vẫn 12 ms.

**Cơ chế ứng viên:** **TLS/connection setup overhead** và connection churn giới hạn capacity, không phải payload network congestion.

**Đối chứng:** client connection reuse/keep-alive, proxy upstream_cx_total vs requests_total, TLS handshake time, CPU per core, accept queues, session resumption, cipher config. Chú ý **new upstream connections/s** có thể khác **new client connections/s** do proxy pooling.

**Không tắt TLS/mTLS** để “giảm CPU” trên production; sửa pooling/reuse, TLS termination capacity và protocol behavior được duyệt.

## 57. Tình huống O — Lỗi chỉ xuất hiện trên IPv6 route

**Bối cảnh:** Client dual-stack chọn AAAA; IPv6 TCP RTT/retrans/timeouts tăng trên một path, còn IPv4 request tương đương khỏe. Dashboard proxy gộp cả hai families nên p99 tăng nhẹ; NIC tổng cũng bình thường.

**Cơ chế ứng viên:** IPv6 routing/MTU/ICMPv6 Packet Too Big/ACL/peering hoặc backends IPv6 khác. Không quy IPv6 chắc chắn hỏng nếu có khác biệt CDN/backend/proxy; cần giữ FQDN/SNI và kiểm soát lựa chọn IP.

**Đối chứng:** actual remote address family, per-family routes/flows, TCP handshake/PMTU, NIC/interface, cloud ACL và app request IDs. Nếu chỉ TLS cert IPv6 khác, chuyển điều tra SNI/cert sau TCP.

**Không tắt IPv6 hoặc xóa AAAA** chỉ vì số liệu gộp khó đọc; kiểm chứng theo family và chủ sở hữu chính sách.

## 58. Tình huống P — Client download chậm làm proxy request_time cao

**Bối cảnh:** NGINX log **$request_time=8 s**, **$upstream_response_time=0.09 s**, upstream backend gửi response nhỏ trong 90 ms. Một số clients ở mạng di động có tốc độ tải thấp hoặc đóng socket muộn; proxy gửi response downstream rất chậm.

**Cơ chế ứng viên:** downstream transfer/client backpressure hoặc proxy buffering, không phải backend handler 8 s.

**Đối chứng:** bytes sent/body size, downstream TCP RTT/rwnd/retrans, client network cohort, upstream timing definitions và proxy buffer/streaming mode. Nếu request upload lớn, upstream timing có thể bắt đầu sau khi đọc body; phải xác nhận method và request body size.

**Không tối ưu DB query** khi backend phục vụ 90 ms và phần còn lại nằm ở client transfer; cũng không khẳng định mạng ISP lỗi chỉ vì downstream chậm khi client application có thể đọc socket chậm.

## 59. Tình huống Q — 503 No Healthy Upstream trong khi NIC và TCP khỏe

**Bối cảnh:** Ingress proxy trả HTTP 503 **No Healthy Upstream**; EndpointSlice của Service có nhiều addresses nhưng ready=false hoặc route subset được chọn không có endpoints. NIC drops=0, TCP retrans thấp và backend CPU thấp.

**Cơ chế trực tiếp ứng viên:** proxy không có **upstream eligible** để gửi request; không phải network congestion đã được chứng minh.

**Đối chứng:** proxy response_code_details/UH/route, effective cluster endpoints, EndpointSlice readiness/serving, subset labels, outlier ejection, config sync và rollout timeline. Không thấy backend application logs là có thể phù hợp vì **request chưa được gửi tới backend**.

**Không tăng network bandwidth hoặc mở mọi firewall**; xử lý readiness/discovery/route đúng owner. Nếu proxy đã chọn endpoint và connect fail thì đó là nhánh điều tra khác.

## 60. Tình huống R — Response lớn nghẽn do disk/streaming backend, không do link speed

**Bối cảnh:** API download 100 MiB bị chậm 20 s; client TCP RTT thấp, NIC TX chỉ 60 Mbit/s trên link 1 Gbit/s. Backend app đọc file từ network storage theo từng chunk và có **IO wait/blocked read**; giữa các chunks, TCP không có dữ liệu mới để gửi.

**Cơ chế ứng viên:** **application producer/disk throughput** giới hạn tốc độ, không phải link bandwidth. Với một flow TCP, muốn kết luận băng thông không là bottleneck cần so window/cwnd/pacing và bytes in flight; dữ liệu không sẵn để gửi cũng khiến đường nhàn.

**Đối chứng:** backend file read spans/durations, storage IOPS/throughput/latency, app write pacing, TCP send-Q và wire rate, proxy buffering, client receive speed. Nếu backend có dữ liệu sẵn nhưng receiver rwnd=0 hoặc retrans cao, phải xét flow control/network thay vì kết luận storage.

**Không tăng NIC link quota** khi producer không cấp bytes kịp; xử lý storage/cache/prefetch/streaming theo hợp đồng ứng dụng và nghiệm thu tải lớn, không chỉ /health.

## 61. Ma trận tổng hợp: nhìn tín hiệu nào để chọn tầng điều tra?

| Quan sát cùng cửa sổ | NIC/TCP | Proxy | Backend | Hướng nghi vấn |
| --- | --- | --- | --- | --- |
| RX drops + softnet pressure + retrans | NIC/kernel có dấu hiệu | Connect/read timeout có thể tăng | Handler nhanh ở request nhận được | Receive processing/L2/CNI hoặc path |
| Qdisc TX drops + RTT tăng trong burst | Egress queue pressure | Upstream timeout | Có thể bình thường | Microburst/shaping/egress |
| NIC khỏe, TCP ZeroWindow từ backend | Backend receiver không đọc | Upstream write stalls | Event loop/worker busy | App receive/backpressure |
| SYN backlog/accept queue overflow | Listen drops/connect retries | Upstream connect fail | Không thấy mọi requests | Kernel accept/app scheduling |
| TCP established, proxy pending tăng | RTT bình thường | Pool/streams limit | Nhàn rỗi | Proxy limit/route/discovery |
| TCP established, proxy pending tăng | RTT bình thường | Pending là hậu quả | DB pending tăng trước | Backend/dependency bottleneck |
| NIC traffic tăng sau retries | Retrans có thể không tăng | Retry attempts tăng | Overload ban đầu | Retry amplification |
| TCP/TLS OK, 503 local reply | Network tới proxy tốt | No healthy upstream/NR | Backend không nhận | Discovery/health/routing |
| TCP/TLS OK, response chậm | Network không nhất thiết nghẽn | Upstream response chậm | GC/DB/IO wait | Backend critical path |
| Upstream nhanh, downstream chậm | Downstream rwnd/retrans cần xem | request_time lớn, upstream_time nhỏ | Handler khỏe | Client/network transfer/backpressure |

**Đây là bản đồ chọn phép đo tiếp theo**, không phải luật nhân quả. Một incident có thể có **nhiều bottlenecks**: DB pool chậm gây retries, làm NIC packet rate tăng, rồi qdisc bắt đầu drop. Trong tình huống đó cần xác định **cơ chế khởi phát** và **cơ chế khuếch đại**, không chọn độc nhất một biểu đồ.

### Mẫu bảng chứng cứ theo node và TCP hop

~~~text
Incident window: UTC 10:00-10:05; baseline 09:00-09:05
Client cohort / route / method:
Logical request IDs / trace IDs:
Client -> Proxy TCP 5-tuple, handshake, RTT/retrans:
Proxy -> Backend TCP 5-tuple, RTT/retrans:
NIC RX/TX Mbps và PPS tại proxy node:
NIC/qdisc errors/drops delta:
Per-core softirq, cgroup CPU throttling:
Proxy upstream cluster, selected endpoint, retries:
Proxy pending/active/overflow, connect/TTFB/duration:
Backend accepted/completed/s, handler p95/p99:
Backend worker queue, DB pool wait, GC/IO spans:
Returned HTTP/gRPC outcome và client deadline:
Change events, clock skew, sampling/metric gaps:
~~~

## 62. Cây quyết định từ user latency tới vị trí nghẽn

~~~mermaid
flowchart TD
    A["Client p99/errors tăng"] --> B["Chọn đúng cohort, thời gian, outcome"]
    B --> C{"DNS/TCP/TLS connect thành công?"}
    C -->|Không| D["Routes/ACL/SYN-ACK, NIC/TCP và TLS leg"]
    C -->|Có| E{"Request tới proxy? Response từ đâu?"}
    E -->|Không hoặc thiếu log| F["Client→proxy path và logging gaps"]
    E -->|Local reply| G["Proxy route/policy/endpoints/limits"]
    E -->|Upstream attempt| H{"Proxy upstream có queue/connect lỗi?"}
    H -->|Có| I["Pending/overflow, pool, TCP connect, endpoint health"]
    H -->|Không| J{"Backend nhận request và xử lý chậm?"}
    J -->|Có| K["Worker/DB/GC/IO/dependency critical path"]
    J -->|Không| L["Downstream transfer/flow control/proxy timing"]
    D --> M["Đối chiếu NIC drops/PPS, TCP RTT/retrans, captures"]
    F --> M
    G --> N["Đối chiếu timestamps, trace ID, attempts, backend IP"]
    I --> N
    K --> N
    L --> N
    M --> O["Xác định bottleneck và nguyên nhân khuếch đại"]
    N --> O
    O --> P["Mitigation có phê duyệt, rollback và nghiệm thu"]
~~~

Một request có thể **không xuất hiện trong proxy access log** vì logging bị tắt/sampled; một counter có thể không xuất hiện vì exporter không bật. **Absence of telemetry không tự chứng minh absence of traffic**. Khi nhánh thiếu bằng chứng, ưu tiên **chứng minh điểm quan sát và chất lượng dữ liệu** trước khi kết luận.

## 63. Quy trình 22 bước đối chiếu NIC, TCP, proxy và backend

1. **Định nghĩa user symptom**: route, protocol, request type, client region, response/error code và timeouts.
2. **Chọn cohort lỗi và đối chứng khỏe**: cùng phiên bản, source/zone, size, method, tải nếu có thể.
3. **Chuẩn hóa UTC và khoảng đo**: start/end log, scrape interval, clock skew, missing samples, exporter resets.
4. **Đặt mẫu số**: business operations/s, proxy attempts/s, backend requests/s, successful/failed/timeout populations.
5. **Xác định topology thực**: DNS, LB/proxy, sidecar, CNI, backend host/Pod và dependency.
6. **Ghép request ID/trace ID** và proxy upstream_host/cluster với backend instance.
7. **Ghép TCP 5-tuple từng hop**: client→proxy, proxy→backend, backend→dependency; ghi NAT.
8. **Đọc NIC RX/TX bytes/s và PPS** trên interface đúng và quota/link speed có ý nghĩa.
9. **Đọc NIC errors/drops delta**, driver-specific counters và qdisc/backlog/overlimits.
10. **Đọc host per-core softirq/IRQ**, CPU throttling và interface/veth/CNI stats khi nghi receive processing.
11. **Đọc TCP state và RTT/rttvar/cwnd/rwnd**, send-q/recv-q, retrans và listen queue.
12. **Đọc SYN/SYN-ACK/ACK và captures** ở hai phía của hop nghi vấn khi lỗi kết nối/packet.
13. **Đọc proxy response origin**: local reply, upstream forwarded status, connect/TLS failure.
14. **Đọc proxy pool/streams**: active/pending/overflow, upstream connect rate, timeouts, retries.
15. **Đọc proxy timing definitions**: request total, upstream connect, header, response, queue và downstream transfer.
16. **Đọc backend admission**: requests received/completed/in-flight, worker/event-loop queue, rejections.
17. **Đọc backend dependencies**: DB pool wait/query, GC/safepoint, locks, disk IO, external APIs.
18. **So p95/p99 histograms đúng labels/denominator** và error/timeout rate; không lấy trung bình p99.
19. **Kiểm tra trend/causal ordering** giữa metrics spike, deployment/config changes, retries và backlog.
20. **Bác bỏ giả thuyết khác**: ví dụ RTT ổn và backend DB wait cao phản biện network loss là nguyên nhân chính.
21. **Đề xuất mitigation tối thiểu** với owner/approval/rollback; không tự thử traffic mạnh hoặc bypass security.
22. **Nghiệm thu client cohort**: throughput, latency/error SLO, counters trở về baseline và không chuyển nghẽn sang hop khác.

**Chọn ít phép đo giàu giá trị trước:** một trace request chậm, cùng một proxy upstream host, TCP socket stats và backend queue là bước khởi đầu thường tốt hơn bật packet capture toàn cluster. Chỉ mở rộng khi dữ liệu bác bỏ giả thuyết.

## 64. Những ngộ nhận khiến kết luận sai

| Nhận định vội | Cách hiểu đúng |
| --- | --- |
| “NIC 30% nên không thể có network bottleneck.” | PPS, microburst, queue, per-core softirq, cloud quota có thể nghẽn |
| “rx_dropped tăng nghĩa Internet làm mất packet.” | Counter thuộc điểm quan sát/driver, chưa định vị path |
| “rx_errors=0 nên CNI/NetworkPolicy không drop.” | Kernel/eBPF/overlay có điểm drop khác |
| “Đếm packet drop là biết số request lỗi.” | Retrans, ACK loss, batching, retries và population khác |
| “Một bộ đếm 10 triệu retrans nghĩa đang có outage.” | Phải lấy **rate hiện tại**, xét uptime/reset và traffic |
| “Prometheus rate[5m] phản ánh mọi microburst 10 ms.” | Smoothing/cửa sổ dài có thể che burst |
| “Nhìn timestamp trên dashboard là so được mọi nguồn.” | Event vs ingest time, UTC/clock skew, scrape lag |
| “100% một core sẽ hiện CPU node 100%.” | Trung bình nhiều cores che hotspot |
| “ss ESTAB nghĩa backend đã đọc HTTP request.” | Có thể chờ accept/worker/recv queue và TLS |
| “TCP RTT 8 ms nghĩa HTTP phải dưới 8 ms.” | Queue, backend work, proxy, handshake, retries khác |
| “Cwnd nhỏ chắc do physical packet loss.” | Congestion control, pacing, receiver/app window và RTT |
| “ZeroWindow là lỗi ISP.” | Receiver có thể không đọc socket; kiểm tra app |
| “TIME_WAIT nhiều là socket leak.” | Có thể do connection churn thông thường; đo attempts/port pressure |
| “Wireshark đánh dấu retransmission nên biết hop drop.” | Heuristic và capture offload; cần evidence hai phía |
| “Proxy upstream_cx_active thấp nghĩa backend nhàn.” | HTTP/2 nhiều streams trên ít TCP sockets |
| “Proxy pending tăng nghĩa proxy limit là root cause.” | Backend DB/GC có thể giữ upstream lâu |
| “Proxy 503 chứng minh backend trả 503.” | Proxy có thể trả local 503 no healthy upstream |
| “Một HTTP retry là TCP retransmission.” | Retry là logical request attempt; TCP retrans là segment |
| “Success rate client cao nghĩa upstream không lỗi.” | Proxy retries có thể che failed attempts |
| “Backend CPU 40% nên không quá tải.” | Worker queue, DB pool, GC, per-core hotspot |
| “DB query 5 ms nên DB không liên quan.” | DB connection acquire wait có thể 2.5 s |
| “Backend handler p99 tốt nghĩa toàn user p99 tốt.” | Requests chưa admitted hoặc timeout bị bỏ khỏi histogram |
| “p99 total = p99 proxy + p99 backend.” | Quantiles không cộng tuyến tính |
| “Trung bình p99 replicas ra p99 service.” | Phải gom histogram/raw observations đúng labels |
| “Trace chậm được sampled là toàn bộ service.” | Sampling bias, cần metrics counts và cohorts |
| “Không thấy proxy log là traffic không tới.” | Log tắt, sampled, wrong replica/cluster |
| “Một packet capture trên host là chân lý tuyệt đối.” | Capture drops, offload, namespace, clock skew |
| “Tăng pool/concurrency luôn giảm queue.” | Có thể chuyển nghẽn sang DB/backend và tăng tail |
| “Tăng retries giúp hệ thống khỏe hơn.” | Retry storm, duplicate side effects, amplification |
| “Tăng timeout giải quyết network delay.” | Chỉ thay failure budget, có thể che queue |
| “Một curl /health 200 là đủ nghiệm thu.” | Phải xét đúng route/cohort/error rate/tải lớn |

## 65. Mẫu biên bản điều tra xuyên NIC/TCP/proxy/backend

~~~text
Incident ID, UTC window, timezone, clock/NTP status:
User visible symptom, route, client cohort, region, version:
Error budget / p95/p99 / timeout rate và số request:
Baseline window với traffic mix tương ứng:
Original DNS A/AAAA, network route, proxy/LB/mesh topology:
Logical request/trace ID(s) và sampling strategy:
Client operation count/s, success/4xx/5xx/timeouts/cancelled:
Proxy downstream request rate, connection count, TLS handshake:
Proxy upstream attempts/s và retry ratio:
Proxy local replies: code/details/flags, upstream_host:
Proxy pending/active/overflow, connect/timing histograms:
Backend service/version/Pod/node/zone; EndpointSlice/health:
Backend accepted/completed/inflight/queue/worker metrics:
Backend GC/CPU per core/cgroup throttle/event loop:
Backend DB pool wait/active/pending/timeout và query spans:
Dependency IO/network/CPU/lock latency:
TCP connection #1 (client→proxy) 5-tuple, RTT/retrans/windows:
TCP connection #2 (proxy→backend) 5-tuple, RTT/retrans/windows:
Relevant NIC interfaces, speeds and virtualization layers:
RX/TX bytes/s, packets/s and bursts by interface:
NIC errors/drops, driver RX ring, qdisc, softnet deltas:
Capture point/interface/filter, clock, snaplen, drops, offload:
SYN/ACK/RST/retrans/ZeroWindow and direction per TCP hop:
Route/NAT/ACL/CNI/SG evidence at suspected boundary:
Histogram bucket/quantile definitions and request population:
Client operations vs proxy attempts vs backend requests:
Change events (deploy, config, cert, scaling, LB, pool):
Evidence supporting bottleneck and falsifying alternatives:
Immediate mechanism vs root cause vs amplification:
Observation gaps/clock skew/sampling limits:
Owner, minimal mitigation, approval, rollback, blast radius:
Post-change new/old client cohorts and backend endpoints:
Outcome, p99/error rate, counters, security and SLO:
~~~

### Kết luận chưa đủ bằng chứng

> “Client p99 tăng cùng upstream timeouts. Proxy node NIC usage trung bình 35%, chưa thấy packet captures; backend CPU trung bình 42%. Dữ liệu này **chưa đủ định vị NIC, TCP, proxy queue hay backend dependency**. Cần ghép upstream_host theo request ID, proxy pending/attempts và backend queue/DB spans trong cùng cửa sổ UTC; NIC PPS/qdisc/per-core softirq có thể bổ sung nếu có retrans/drops.”

### Kết luận xác định backend DB pool là choke point

> “Trong cohort /checkout trên backend-v2, DB connection pending bắt đầu tăng lúc 10:00:20, p99 connection acquire wait 2,3 s; proxy upstream requests giữ lâu và pending tăng từ 10:00:22. NIC RX/TX drop delta bằng 0 tại các interfaces được quan sát, TCP RTT proxy→backend ổn định 7–10 ms, backend handler spans cho thấy 85% latency nằm ở chờ DB pool. **Cơ chế trực tiếp là backend DB connection pool wait**, proxy pending/timeout là tác động thứ cấp. Root cause của việc giữ DB connections vẫn cần điều tra transaction lifecycle trước khi quyết định tăng pool.”

### Kết luận xác định network queue là ứng viên có bằng chứng mạnh

> “Trong 10 giây sự cố, qdisc TX dropped trên node proxy tăng, NIC PPS xuất hiện burst, TCP retrans trên chính upstream socket proxy→backend tăng ngay trước proxy connect/response timeouts. Backend queue/GC/DB wait không tăng ở requests đã nhận. **Bằng chứng hướng tới egress queuing/drops tại node proxy**, nhưng cần counter driver/cloud shaping và capture phía sau qdisc để xác định nguồn giới hạn, không kết luận switch/ISP làm mất packet chỉ từ số liệu hiện tại.”

## 66. Thay đổi đúng bottleneck, có giới hạn và kiểm chứng

| Cơ chế có chứng cứ | Can thiệp khả dĩ theo owner | Rủi ro nếu làm bừa |
| --- | --- | --- |
| NIC RX ring/softirq processing | Tune RSS/RPS/IRQ, rings hoặc node sizing có kiểm soát | Mất cân bằng CPU/NUMA, outage NIC |
| TX qdisc microburst | Pacing, shaping/QoS, scheduling, capacity | Queue dài hơn, ảnh hưởng tenants khác |
| CNI/eBPF policy drop | Sửa đúng policy/endpoint routing/MTU | Bypass segmentation, tác động cluster |
| TCP retrans do return path | Sửa route/NAT/ACL chỉ khi xác minh | Mở firewall hoặc mất state |
| Listen/accept queue pressure | Tối ưu accept loop/pool, scale đúng tầng, backlog khi có lý do | Dời queue và tăng chờ |
| Backend receiver ZeroWindow | Sửa blocking read/event loop/consumer throughput | Kernel tuning không chữa app |
| Proxy connection pool quá nhỏ | Điều chỉnh pool/limits có canary và load envelope | Backend bị dồn tải |
| DB connection wait | Sửa connection holding/queries/pool sizing có evidence | DB quá nhiều sessions, contention |
| GC pause | Giảm allocations/heap behavior, tune có profile | OOM hoặc gây pause khác |
| Retry storm | Retry budget/backoff/idempotency, fix upstream | Duplicate writes hoặc khuếch đại overload |
| Endpoint skew/health | Sửa readiness/weights/affinity theo service contract | Session break, hotspot mới |
| Slow client downstream | Streaming/buffering/rate policy theo thiết kế | Giảm công bằng hoặc ngắt tải lớn |
| TLS handshake churn | Connection reuse, HTTP/2, capacity crypto | Tăng idle sockets/memory, thay protocol |
| Disk/remote dependency slow | IO/cache/query/worker optimization | Đẩy nghẽn sang dependency khác |

### Những việc không làm chỉ để thử một phỏng đoán

**Không** mở firewall Any/Any, tắt NetworkPolicy, flush qdisc/conntrack, tăng retries vô hạn, tắt mTLS, reboot proxy/backend toàn cluster, scale gấp mười khi chưa biết pool/DB capacity, chỉnh irq affinity/ngắt RSS, bật full-payload access logging hoặc chạy iperf3/synthetic stress mạnh trên production không có approval. Những thay đổi này có thể **thay vị trí bottleneck, làm biến mất bằng chứng, gây overload hoặc mở lỗ hổng bảo mật**.

### Kiểm tra hiệu quả sau remediation

1. **Client cohort từng lỗi** có error/timeout rate và p95/p99 về SLO cùng mẫu số.
2. **Proxy attempts/retries** không tăng đột biến để che lỗi client hoặc gây tải nền.
3. **Backend active/pending/completed** ổn định, queue wait và dependency latency giảm.
4. **NIC drops/qdisc/softirq, TCP retrans/RTT/windows** cùng thời gian cải thiện nếu đó là cơ chế đã chẩn đoán.
5. **Cohorts lân cận** không bị chậm hoặc bị từ chối nhiều hơn vì thay đổi pool/weights/priority.
6. **CPU/GC/DB pools** không chuyển sang saturation mới.
7. Giữ đúng **security policy, data redaction và logging rate** sau thử.
8. Hiệu quả bền khi traffic tăng, rollout/failover và với requests có payload/size khác nhau.
9. Có **rollback** và owner theo dõi nếu p99 hoặc 5xx tái phát.

## 67. Bài tự luyện và gợi ý đáp án

### Bài 1 — Counter tăng theo thời gian

NIC rx_dropped tăng từ 100 lên 280 trong 60 giây. Tính rate delta, có đủ kết luận 180 HTTP requests bị lỗi không?

**Gợi ý:** delta **180 packets**, rate **3 packets/s**. Không: drops có semantics riêng, một HTTP request dùng nhiều packets và TCP có thể retrans; phải ghép flow/outcome.

### Bài 2 — Đổi Mbps thành MB/s

Một NIC phát 320 MB/s, tương đương bao nhiêu Gbit/s payload theo phép tính đơn giản?

**Gợi ý:** **320 × 8 = 2560 Mbit/s ≈ 2,56 Gbit/s**; link-level wire overhead và counter definitions có thể khác.

### Bài 3 — PPS cao khi Mbps thấp

Host có 200 Mbit/s nhưng 500.000 packets/s và một core softirq đầy. Có thể nói băng thông còn nhiều nên NIC chắc khỏe không?

**Gợi ý:** không. **PPS/CPU softirq/RX queue capacity** có thể là giới hạn; xem per-queue stats, softnet deltas và TCP outcomes.

### Bài 4 — Một phút trung bình che burst

Trong 5 ms, NIC TX đạt shaping limit và qdisc drops tăng, nhưng utilization bình quân 1 phút chỉ 20%. Chỉ số nào giúp làm rõ?

**Gợi ý:** **sub-second queue/packet rate**, qdisc drops/backlog, driver counters và TCP RTT/retrans theo cùng time window.

### Bài 5 — Bytes trên Pod veth và host NIC

Kubernetes Pod eth0 ghi 500 MiB RX, host ens5 cũng ghi traffic liên quan. Có thể cộng hai counters thành 1 GiB network traffic application không?

**Gợi ý:** không. Có thể là **cùng packets qua hai observation points**, còn encapsulation/NAT và traffic Pod khác phải được phân biệt.

### Bài 6 — TCP ESTAB

ss cho thấy proxy↔backend TCP ESTAB, nhưng backend vẫn timeout HTTP. Có được kết luận application xử lý tốt không?

**Gợi ý:** không. TCP handshake thành công không chứng minh backend đã **accept/read/handle** request; cần queue, app/proxy logs, TLS/HTTP và response.

### Bài 7 — RTT so với HTTP latency

TCP RTT proxy→backend là 7 ms; HTTP request total 1800 ms, proxy pending 1400 ms. Đây là bằng chứng mạnh cho tầng nào?

**Gợi ý:** **proxy pending/connection pool/upstream capacity** hoặc hậu quả backend giữ connections; cần so active/pending limits và backend queue.

### Bài 8 — NIC retransmission từ counter uptime

TcpRetransSegs tích lũy 3 triệu sau 90 ngày. Có đủ để quy sự cố lúc 10:02 là packet loss không?

**Gợi ý:** không. Phải dùng **delta/rate trong cửa sổ**, chọn host/socket đúng và đối chiếu retrans/ACK/path.

### Bài 9 — TCP ZeroWindow

Backend quảng bá ZeroWindow khi Java event loop bị block; proxy upstream send chậm. Có nên mua thêm bandwidth WAN không?

**Gợi ý:** chưa. **Receiver không đọc** làm flow control, cần backend event loop/Recv-Q/thread scheduling.

### Bài 10 — Listen queue

ss -lnt port 8080 có Recv-Q sát Send-Q; ListenOverflows tăng, proxy connect_fail tăng. Cần đo gì trước khi tăng backlog?

**Gợi ý:** app **accept rate/latency**, per-port listen metrics, SYN rate/connection reuse, CPU scheduling và actual queue pressure.

### Bài 11 — TCP retrans và HTTP retries

Proxy báo 500 HTTP retry attempts/s còn kernel TCP retrans tăng 20 segments/s. Hai số có cùng khái niệm không?

**Gợi ý:** không. **HTTP retry** là một logical attempt mới; **TCP retransmission** là phát lại segment trên một TCP connection.

### Bài 12 — Conn pool HTTP/2

Envoy chỉ có hai upstream TCP connections nhưng 900 active HTTP/2 streams và 700 pending requests. Có thể kết luận proxy pool nhàn rỗi không?

**Gợi ý:** không. TCP connections không bằng HTTP streams; cần effective max streams, pending limits, backend concurrency, HTTP/2 flow control.

### Bài 13 — Proxy pending vs backend DB pending

DB pool pending tăng trước proxy pending 2 giây; backend handler spans chờ DB 2,5 s. NIC drops/retrans không tăng. Có thể quy nguyên nhân chính ở đâu?

**Gợi ý:** **backend DB connection acquisition/transaction lifecycle** là ứng viên mạnh. Proxy pending có thể là tác động thứ cấp, cần so time windows và request IDs.

### Bài 14 — DB query nhanh chưa chắc backend nhanh

DB query execution p95=5 ms nhưng DB pool acquire wait p99=2 s. Thời gian nào cần nằm trong backend critical path?

**Gợi ý:** **Cả connection acquire wait và query execution**, cùng transaction/queue work. Chỉ đo query time sẽ bỏ sót bottleneck.

### Bài 15 — GC pause và HTTP p99

JVM GC pause 800 ms trùng với backend response stalls; proxy upstream timeout tăng nhưng NIC counters bình thường. Có thể khẳng định switch bị quá tải không?

**Gợi ý:** chưa. **GC/safepoint/backpressure** là ứng viên cần ghép trace và backend instance; NIC tổng không đủ xác định.

### Bài 16 — Trừ phân vị

Client p99=900 ms, proxy p99=700 ms, backend p99=500 ms. Có thể tính network p99=900−700−500 không?

**Gợi ý:** không. **Percentiles không cộng/trừ tuyến tính**, requests/denominators/parallelism/retries khác nhau. Dùng critical path của cùng trace và histogram của đúng population.

### Bài 17 — Little's Law đúng cách

Một service ổn định xử lý trung bình 300 requests/s với **mean sojourn time 0,4 s**. Ước tính số requests trung bình trong hệ thống?

**Gợi ý:** **L=300×0,4=120 requests**. Không thay mean bằng p99, và không áp nguyên xi khi queue tăng liên tục hoặc sampling thiếu.

### Bài 18 — Histogram p99 giữa replicas

Replica A nhận 90% traffic p99=80 ms, replica B 10% traffic p99=3000 ms. Có thể lấy trung bình p99 (80+3000)/2 để ra p99 toàn service không?

**Gợi ý:** không. Phải **gom observations/histogram buckets** phù hợp cùng definitions và xét sample count; average quantiles không tạo quantile tổng.

### Bài 19 — Timeouts bị loại khỏi metric

95 requests trả 200 trong 100 ms; 5 requests timeout 10 giây nhưng không được record vào success latency histogram. Dashboard p99 vẫn 100 ms. Nên thêm metric gì?

**Gợi ý:** **client operation outcome và timeout rate/duration**, histogram có đầy đủ population (nếu instrumentation hỗ trợ), error budget/SLO. Không tuyên service khỏe từ p99 successes.

### Bài 20 — Retry amplification

Client gửi 2000 logical requests/s; 25% requests có thêm một upstream retry. Backend sẽ nhận bao nhiêu attempts/s nếu chỉ một retry trên mỗi request đó?

**Gợi ý:** **2000 + 0,25×2000 = 2500 attempts/s**. Chưa tính retry nhiều lần/hạn chế; phải kiểm tra idempotency và backend limits.

### Bài 21 — No Healthy Upstream

Proxy trả 503 UH khi selected route subset v2 không có healthy endpoints; backend NIC không có errors. Nên kiểm tra gì?

**Gợi ý:** **route/subset/EDS/EndpointSlice readiness, outlier ejection và proxy config sync**, không tăng NIC bandwidth theo phỏng đoán.

### Bài 22 — Tăng request_time nhưng upstream nhanh

NGINX $request_time=8 s, $upstream_response_time=0.1 s. Có được kết luận backend xử lý 8 s không?

**Gợi ý:** không. Xem **client downstream transfer/upload, proxy buffering, keepalive, response body size** và field definitions; upstream có thể trả nhanh.

### Bài 23 — Nút cổ chai do sticky session

Service có 20 Pods; hai Pods nhận 80% requests và bị worker saturation, 18 Pods còn lại nhàn. CPU average của service thấp. Hướng điều tra?

**Gợi ý:** **LB session affinity, upstream_host distribution, HTTP/2 long-lived connections, subset/route weights và EndpointSlice health**. Không bỏ sticky session nếu ứng dụng cần state.

### Bài 24 — Tracing sampled chỉ lấy lỗi

Tracing chỉ lưu error requests; 95% traces có DB wait >1 s. Có thể nói 95% toàn bộ service requests có DB wait >1 s không?

**Gợi ý:** không. Trace collection **biased toward errors**; đo population bằng metrics/histograms của cả thành công và lỗi.

### Bài 25 — Clock skew

Client log request kết thúc lúc 10:00:05.100, backend log bắt đầu lúc 10:00:05.300. Có đủ kết luận backend xử lý sau khi client đã kết thúc?

**Gợi ý:** chưa. **Clock skew, time zones, log emit delays và start/end semantics** có thể làm thứ tự giả. Ghép trace durations/5-tuple/requests IDs và đồng bộ UTC.

### Bài 26 — Packet capture có TCP seq lạ

Một PCAP trên host có packet lớn hơn MTU và TCP checksum “bad”, nhưng end-to-end không lỗi. Có thể kết luận NIC phá packet không?

**Gợi ý:** không. **TSO/GSO/GRO/checksum offload** có thể tạo capture artifacts; đo thêm ở capture point phù hợp, counters và peer ACK evidence.

### Bài 27 — Phép thử không gây outage

Incident production đang 5% timeouts. Một kỹ sư muốn chạy 50 Gbit/s iperf3 tới backend để “tìm max bandwidth”. Có phù hợp không?

**Gợi ý:** không nếu chưa có phê duyệt/capacity envelope. Bắt đầu từ **read-only counters, trace, socket stats và một request nhỏ được phép**, có abort conditions nếu cần load test.

### Bài 28 — Viết kết luận có giới hạn

Dữ liệu: client p99 tăng; NIC utilization 40%, không có counters qdisc; proxy upstream_rq_pending tăng; backend DB pool active gần max nhưng chưa có DB wait spans; TCP RTT chưa đo. Hãy viết kết luận.

**Gợi ý:** “Hiện có **proxy pending tăng** và **DB pool active gần limit**, nhưng chưa xác minh nơi queue chờ hoặc cơ chế khởi phát. Cần thu **proxy pending wait, backend DB pool acquire wait/pending, request/trace correlation, TCP RTT/retrans và NIC/qdisc drops** trong cùng cửa sổ; utilization 40% không đủ loại trừ microburst/softirq. Không đề xuất tăng pool hay mạng khi chưa có bằng chứng.”

## 68. Ghi nhớ

**Tìm điểm nghẽn không phải chọn biểu đồ có đỉnh cao nhất mà là ghép dữ liệu quan sát đúng đường, đúng thời gian và đúng mẫu số.** Bắt đầu từ client request outcome, đi qua **NIC RX/TX/PPS/errors/drops/qdisc, TCP RTT/retrans/windows/listen queue, proxy downstream/upstream pending/attempts/retries và backend worker/DB/GC/dependency spans**. Một logical request có thể đi qua nhiều TCP connections và nhiều upstream attempts; ghép bằng trace/request ID, upstream host và 5-tuple theo từng hop, không ghép TCP seq xuyên proxy.

**Counter cần rate/delta và xử lý reset; histogram cần population/đơn vị/buckets, không lấy trung bình hoặc trừ p99.** RTT thấp không chứng minh HTTP nhanh; CPU node thấp không chứng minh không có core/DB pool nghẽn; NIC sử dụng 30% không loại trừ PPS/microburst; HTTP 503 không mặc định do backend; backend handler khỏe không có nghĩa requests chưa đến handler khỏe. **Chứng cứ vắng mặt có thể do logging/sampling/clock/capture gaps** chứ không chứng minh lưu lượng không tồn tại.

Trong mỗi incident, xác định **hàng đợi bắt đầu ở đâu, giới hạn nào gây chậm, retries hay downstream flow control có khuếch đại lỗi không, và bằng chứng nào bác bỏ giả thuyết khác**. Chỉ thay đúng cơ chế khi có owner, phê duyệt, rollback và phép nghiệm thu trên **cohort từng gặp lỗi**, đo đủ error/timeout rate, latency và security impact. Việc kiểm tra chất lượng học thuật toàn module tiếp tục ở STEP 6; bài này hoàn tất phần tài liệu kỹ thuật và phương pháp chẩn đoán.
