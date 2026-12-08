# Kết hợp log, metrics, traces và gói tin theo cùng dòng thời gian

## 1. Vì sao cần bốn nguồn quan sát trên cùng một trục thời gian?

### 1.1. Sự cố điển hình

Lúc 10:00, người dùng phản ánh API thỉnh thoảng trả HTTP 504. Dashboard cho thấy p95 latency tăng, log reverse proxy ghi `upstream timed out`, application trace có một span chờ database, trong khi packet capture từ máy khách xuất hiện nhiều TCP retransmissions. Bốn mảnh bằng chứng **không tự động** chứng minh “mạng làm database chậm”: mỗi mảnh có phạm vi, đồng hồ, điểm quan sát và phương pháp đo khác nhau.

Nếu xếp chúng thành một timeline đã hiệu chỉnh giờ, ghép cùng request/connection, đồng thời ghi rõ giới hạn của từng nguồn, ta có thể phân biệt:

- Request chưa rời client vì chờ connection pool.
- DNS chậm, TCP SYN không được trả lời, TLS lỗi, hoặc proxy/LB không tới upstream.
- Request đến server nhưng bị xếp hàng hoặc phụ thuộc backend chậm.
- TCP retransmission là nguyên nhân thực sự, hệ quả do peer ngừng đọc, hay chỉ là hiện tượng cục bộ của một flow khác.
- Metrics tăng cùng thời điểm nhưng không cùng người dùng, endpoint, instance hoặc network path.

**Chủ đề bài:** trong chương **Liên kết dữ liệu quan sát**, mô-đun **NETWORK_TROUBLESHOOTING**, học cách kết hợp **logs, metrics, distributed traces và packet captures (PCAP)** theo cùng dòng thời gian, từ triệu chứng đến DNS/IP/routing/TCP/TLS/HTTP/gRPC. Trọng tâm là quy trình đo đạc và khoanh vùng nguyên nhân có chứng cứ, **không** sửa cấu hình theo suy đoán.

### 1.2. Kết quả học tập

Sau bài, người học có thể:

1. Giải thích mỗi loại dữ liệu quan sát trả lời câu hỏi gì, không trả lời câu hỏi gì.
2. Chuẩn hóa timestamp về UTC, ước tính clock offset/uncertainty; phân biệt wall-clock time và monotonic elapsed time.
3. Hiểu sự khác biệt giữa **event time**, log ingestion time, metrics scrape time, span start/end và timestamp của packet.
4. Ghép `trace_id`/`span_id`, request ID và socket/5-tuple qua proxy, NAT, load balancer, service mesh.
5. Thiết kế log cấu trúc, trace propagation, metrics labels và exemplars phục vụ điều tra lỗi mạng mà không lộ bí mật.
6. Dùng các ví dụ `journalctl`, `kubectl logs`, PromQL, OpenTelemetry, `tcpdump`, Wireshark/TShark để đối chiếu dữ liệu.
7. Xây một timeline có **mức tin cậy**, xử lý lệch đồng hồ, missing spans, sampling và capture loss.
8. Lập báo cáo evidence-backed với giả thuyết cạnh tranh, giới hạn phép đo và thử nghiệm tiếp theo an toàn.

> **Nguyên tắc cốt lõi:** **cùng thời điểm không đồng nghĩa cùng nguyên nhân**, và **cùng trace/request ID không đồng nghĩa cùng TCP connection**. Mọi kết luận phải nêu điểm quan sát, độ lệch giờ, phạm vi áp dụng và mối liên hệ đã chứng minh.

Ví dụ sử dụng miền `api.example.com` và dải IP tài liệu `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32`. Tên service, request ID và dữ liệu log trong bài đều giả định. Chỉ thu capture/log trên hệ thống được phép, giới hạn payload và quản lý retention vì artifacts có thể chứa dữ liệu nhạy cảm.

## 2. Bốn trụ cột quan sát: giá trị và giới hạn

| Loại | Đơn vị thường thấy | Trả lời tốt nhất | Không tự chứng minh |
| --- | --- | --- | --- |
| **Log** | Một sự kiện có timestamp, severity, message, thuộc tính | Ứng dụng/proxy/kernel báo **điều gì** xảy ra, mã lỗi, request ID | Thời điểm chính xác tuyệt đối, thứ tự trên nhiều máy, mọi packet |
| **Metrics** | Số đo tại một thời điểm hoặc khoảng, time series với labels | Bao nhiêu request lỗi, tỷ lệ retransmit, latency distribution, xu hướng/correlation với tải | Request/packet cá biệt, nguyên nhân từ việc hai đồ thị đồng tăng |
| **Distributed trace** | Trace, span, parent/child, duration, attributes/events | Request đi qua service nào, thời gian từng giai đoạn, critical path/queue | Tất cả packet TCP/TLS, mọi request khi sampling, root cause ngoài phần instrumentation |
| **Packet capture** | Frame/packet timestamp tại interface/hook | SYN/SYN-ACK/RST, retransmission, TCP window, DNS/ICMP và hành vi on-wire quan sát được | Nội dung HTTPS khi mã hóa, request ID nếu không lộ ở packet, điều xảy ra bên ngoài điểm capture |

### 2.1. Vấn đề “điểm quan sát”

~~~text
Browser / mobile
       |
       |  capture A: client NIC
       v
Edge / WAF / CDN
       |
       |  log L1: edge response / request ID
       v
Load balancer / reverse proxy
       |
       |  capture B: LB egress; log L2: upstream timing
       v
Kubernetes ingress / sidecar
       |
       |  spans S1/S2, metrics M1, proxy log L3
       v
Java/Go application
       |
       |  app spans S3; application log L4
       v
Database / cache / external API
       |
       |  dependency metrics M2; packet capture C
       v
Response returns through another series of hops
~~~

Capture tại client thấy dữ liệu **trước hoặc sau** proxy khác capture ở backend. HTTP/TLS có thể kết thúc và khởi tạo lại ở LB, làm xuất hiện **hai TCP/TLS connections khác nhau** cho cùng một HTTP request. Một request có thể tạo nhiều RPCs, và nhiều HTTP/2 streams có thể chia sẻ cùng TCP connection.

### 2.2. Câu hỏi → nguồn ưu tiên

| Câu hỏi chẩn đoán | Nguồn ưu tiên | Đối chiếu nên bổ sung |
| --- | --- | --- |
| Bao nhiêu % request 5xx trong 10 phút? | Counters/histograms + HTTP logs | Trace sample theo endpoint |
| DNS resolve trả gì và mất bao lâu? | Resolver/app logs, DNS metrics/traces | DNS packets trong capture đúng namespace |
| SYN đã tới backend chưa? | Capture ở cả hai điểm; NIC counters | Route/firewall/LB logs |
| Vì sao TCP kết nối reset? | RST sequence/source tại capture, proxy/backend logs | Connection lifecycle, idle timeout |
| TLS failed vì cert hay protocol? | JSSE/OpenSSL/Schannel/server TLS logs | ClientHello/ServerHello/alert capture nếu quan sát được |
| 504 do upstream chậm hay connect timeout? | Proxy upstream timings + spans | Packet trace và backend handler logs |
| Request chờ tại đâu? | Distributed tracing + pool/queue metrics | App logs và server-side timestamps |
| Packet retransmission có gây latency không? | PCAP TCP sequence/ACK timeline | Request span timing và server receive |

Chọn công cụ theo câu hỏi. Một biểu đồ chỉ cho thấy số lượng; một trace chỉ cho thấy instrumentation; một pcap chỉ cho thấy traffic ở điểm thu. **Tương quan mạnh xuất hiện khi các nguồn độc lập cùng chỉ vào một ranh giới lỗi.**

## 3. Chuẩn bị “hợp đồng điều tra” trước khi ghép timeline

Một timeline đáng tin bắt đầu bằng **phạm vi**. Nếu không khóa scope, ta dễ ghép log request A với trace request B và TCP packets của request C.

### 3.1. Những trường cần cố định

| Nhóm | Giá trị cần ghi | Vì sao |
| --- | --- | --- |
| Incident window | UTC start/end, timezone gốc, uncertainty | Ngăn so dữ liệu lệch thời gian |
| Symptom | HTTP status, error message, timeout/deadline, client location | Chọn tầng ưu tiên |
| Request identity | `trace_id`, `span_id`, request/correlation ID, retry attempt | Ghép app ↔ gateway ↔ trace |
| Endpoint | scheme/hostname/port/path template/method, resolved IP family | Tránh nhầm origin, proxy, route |
| Source/target | host, pod, container, node, network namespace, IP/interface | Chọn đúng capture/counter |
| Network topology | DNS, VIP, NAT, LB, ingress, sidecar, TLS termination points | Biết 5-tuple đổi ở đâu |
| Clock source | NTP/PTP/OS sync, offset, measurement timestamp, jitter | Chuẩn hóa event time |
| Change events | deploy, scaling, failover, DNS/cert/rule change | Tìm trục thay đổi có chứng cứ |
| Data quality | sampling, retention, dropped log/capture packets, missing labels | Đánh giá kết luận được phép |

### 3.2. Bản mô tả flow mẫu

~~~text
incident: NET-EXAMPLE-42
window_utc: 2026-12-08T03:00:00Z .. 2026-12-08T03:05:00Z
client: frontend-pod-a / 192.0.2.10 (ví dụ)
target: https://api.example.com/v1/items [GET]
dns_answer_seen: 198.51.100.20 (IPv4, ví dụ)
edge_vip: 198.51.100.20:443
backend: orders-pod-b / 203.0.113.30:8443 (ví dụ)
http2: possible
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736 (synthetic)
request_id: ex-req-0042
error: HTTP 504 from gateway
unknowns: actual proxy source port, TLS termination and clock offsets
~~~

Không điền chỗ chưa xác định bằng một địa chỉ “có vẻ đúng”. Khi proxy tự resolve DNS, client có thể kết nối **proxy**, không kết nối IP được `dig` trả cho origin. Khi có NAT, VIP và backend sẽ có **khác 5-tuple**.

### 3.3. Giảm mức xâm lấn

Ưu tiên nguồn có sẵn (metrics, logs, traces), sau đó capture ngắn chỉ khi chưa đủ. Đo ở đúng endpoint/IP/port được phép; không tạo traffic flood, không bắt payload nhạy cảm không cần thiết, không thay firewall/DNS/MTU/timeout chỉ để “xem có hết lỗi không”. Ghi owner và quy trình phê duyệt nếu cần bật thêm logging/trace sampling.

## 4. Thời gian: wall clock, monotonic clock và độ lệch

### 4.1. Timestamp nào dùng để so chéo máy?

- **Wall clock:** thời gian lịch có timezone (ví dụ UTC ISO 8601). Phù hợp ghép sự kiện giữa máy, nhưng có thể bị chỉnh bởi NTP, clock step, sai timezone hoặc DST.
- **Monotonic clock:** thời gian tăng theo tiến trình hệ thống để đo duration, tránh bị thay đổi wall clock đột ngột (cụ thể suspend/boot semantics phụ thuộc OS). Phù hợp đo `elapsed_ms` trong process, **không** so trực tiếp timestamp monotonic giữa hai host.
- **Event time:** thời điểm nguồn tạo/quan sát sự kiện (log occurrence, packet captured, span start).
- **Ingest/processing time:** thời điểm collector/queue/backend nhận hoặc lập chỉ mục dữ liệu. Có thể chậm nhiều giây/phút; **không** thay event time trong diễn giải lỗi mạng.
- **Metrics sample/scrape time:** timestamp gắn với lần lấy/ghi sample. Counter phản ánh trạng thái tích lũy tại mẫu, không nói packet nào bị drop đúng giây đó.

### 4.2. Quy ước chuẩn hóa

Đặt `offset = clock_observed − clock_reference`; khi đồng hồ máy **đi nhanh** +120 ms, một sự kiện thực ở 10:00:00.000 được ghi 10:00:00.120. Muốn quy về reference:

\[
t_\mathrm{reference} = t_\mathrm{observed} - \mathrm{offset}
\]

Ví dụ:

| Nguồn | Offset so UTC reference | Ghi nhận lúc | UTC hiệu chỉnh |
| --- | ---: | --- | --- |
| Client app | +120 ms | 10:00:00.300 | 10:00:00.180 |
| LB | +50 ms | 10:00:00.235 | 10:00:00.185 |
| Packet capture host | −20 ms | 10:00:00.160 | 10:00:00.180 |

Ba dòng gần nhau về thời điểm **không chứng minh** cùng request nếu không có request ID, tuple/sequence hoặc log context.

### 4.3. Offset luôn đi kèm uncertainty

Một giá trị offset không hoàn toàn chính xác. Có thể dùng khoảng:

\[
t_\mathrm{true} \in
[\,t_\mathrm{observed}-o-\varepsilon,\;
  t_\mathrm{observed}-o+\varepsilon\,]
\]

Trong đó `o` là offset ước lượng và `ε` là tổng uncertainty: jitter, precision, clock drift, độ trễ truy vấn thời gian, phương pháp lấy mẫu, timestamping location. Nếu hai khoảng overlap, **không tuyên bố** A chắc chắn xảy ra trước B chỉ vì phần nghìn giây được in nhỏ hơn.

Ví dụ app event UTC hiệu chỉnh 00.180 ± 8 ms và LB event 00.185 ± 10 ms có khoảng giao nhau; thứ tự gửi/nhận không thể khẳng định bằng hai timestamp đó. Có thể dùng trace parent/child và TCP ordering thêm, nhưng phải hiểu độ chính xác của các nguồn.

### 4.4. Đo độ lệch giờ bằng công cụ OS

Trên Linux, tùy service thời gian được cài:

~~~bash
# Read-only; lệnh có thể không tồn tại trên distro/image cụ thể
date --iso-8601=ns
timedatectl show --property=NTPSynchronized --property=Timezone
chronyc tracking
chronyc sources -v
~~~

`chronyc tracking` có `System time`, `Last offset`, root delay/dispersion và trạng thái sync; các trường phải được hiểu theo chính implementation thay vì xem mọi con số là “độ lệch UTC tuyệt đối chính xác”. NTP synchronized chỉ là một tín hiệu: cần xem offset, sự thay đổi qua thời gian, source/reachability, clock stepping. Máy sử dụng `systemd-timesyncd`/NTPd/PTP có tool tương ứng khác.

Windows:

~~~powershell
Get-Date -Format o
w32tm /query /status
w32tm /query /peers
~~~

Không chạy lệnh thay giờ hoặc buộc resync trên production chỉ vì đang chẩn đoán; thay đổi wall clock có thể ảnh hưởng logs, TLS validation, scheduling và ordering.

### 4.5. Clock drift và clock step

Giả sử log và PCAP cách nhau 30 phút, offset được đo một lần sau incident. Nếu đồng hồ drift 20 ppm thì 30 phút có thể tạo thêm khoảng 36 ms chênh lệch (`1800 s × 20×10⁻⁶ = 0,036 s`). Đây chỉ là phép minh họa; offset thực phải được đo theo thời gian. NTP step/reboot cũng có thể tạo nhảy thời gian lớn hơn. Khi cần so ở mức microsecond, phải có hệ thống timestamping/sync phù hợp (PTP/hardware timestamping nếu triển khai), không dựa vào log text có millisecond precision.

### 4.6. Không suy one-way network latency từ hai timestamp host chưa đồng bộ

Client gửi packet theo clock A; server nhận theo clock B. Phép trừ `t_receive_B − t_send_A` chứa clock offset/drift và timestamping delay. **RTT** ước lượng từ hai packet gửi/nhận trong cùng capture và cùng clock có giá trị hơn cho câu hỏi transport (vẫn có delayed ACK và protocol effects). One-way latency cần đồng bộ clock và hiểu điểm timestamp. Trace span duration tính trong process cũng không phải one-way packet delay.

## 5. “Cùng dòng thời gian” không có nghĩa mọi dữ liệu có cùng độ phân giải

### 5.1. Những trục thời gian thường bị trộn

~~~text
True event      log created      collector received      log indexed
   |                |                    |                    |
  10:00:00.100      .110                 10:00:02.000         10:00:04.000

TCP packet:     hardware/kernel/libpcap timestamp ~ 10:00:00.xxx
Trace span:     start/end timestamps ± instrumentation/clock uncertainty
Metrics:        scrape at 10:00:00 and 10:00:15 (counter delta across interval)
Dashboard:      step/bucket/rate window can span 1m, 5m, 15m
~~~

Log index time là lúc backend nhận, **không phải** lúc lỗi phát sinh. Trace export có thể trễ sau span end và đến collector out of order; thường vẫn giữ original start/end nếu SDK/exporter làm đúng. Metrics scrape 15 giây không cho biết burst dài 200 ms xảy ra chính xác lúc nào trong khoảng, trừ khi có dữ liệu chi tiết hơn.

### 5.2. Thông số không được quên

| Nguồn | Phần cần ghi kèm timestamp | Failure mode |
| --- | --- | --- |
| App log | `timestamp`, `trace_id`, `request_id`, process/pod, timezone | Buffer flush chậm, logger async, clock step |
| Kernel log | Boot/session, monotonic/real-time conversion, source | `dmesg` monotonic since boot; lịch UTC quy đổi có sai số |
| Metrics | Scrape interval, evaluation step, range window, label scope | Rate window làm mờ burst, missing targets, resets |
| Trace | Span start/end, sampling decision, clock skew giữa hosts, instrumentation | Missing spans, SDK/export delay, parent gaps |
| PCAP | Interface/namespace, timestamp source/precision, dropped-by-capture count | Offload, buffer loss, wrong hook, clock khác |
| Load balancer | Client-side/upstream request IDs, timezone, queue/connect/response timings | TLS termination, retries, NAT và log aggregation |

### 5.3. Đừng ép độ chính xác giả

Nếu metrics `rate(...[5m])` tăng ở điểm 10:05, cửa sổ tính toán thường nhìn về khoảng 5 phút trước, **không** phải “sự cố bắt đầu đúng 10:05:00”. Nếu log có precision tới giây còn PCAP tới microsecond, việc sắp thứ tự theo phần microsecond không làm log chính xác hơn. Ghi mức phân giải từng nguồn và khoanh interval phù hợp.

### 5.4. Timeline có cả sự kiện và khoảng

Một cách hiển thị đúng:

~~~text
10:00:00.000 ± 5ms        [client request start]              point
10:00:00.040 .. .090      [TCP SYN -> SYN-ACK]                 interval
10:00:00.180 ± 8ms        [encrypted request leaves client]  point
10:00:00.210 .. .875      [LB waits for upstream response]   interval
10:00:00 .. 10:00:15      [metrics scrape counter delta]     aggregate window
10:00:00.900 ± 8ms        [client receives 504]              point
~~~

Không đặt tất cả trong một cột “time exact” nếu nguồn có uncertainty và interval semantics khác nhau.

## 6. Liên kết danh tính: trace ID, request ID, 5-tuple và connection ID

### 6.1. Bốn loại identity khác nhau

| Identity | Phạm vi | Cần chú ý |
| --- | --- | --- |
| `trace_id` | Một trace logic trải qua nhiều spans/services nếu propagation hoạt động | Một trace có thể chứa nhiều HTTP/gRPC requests, retries và TCP connections |
| `span_id` | Một span; `parent_span_id` xác định quan hệ trong trace | Không phải TCP sequence hoặc request ID của LB |
| Request/correlation ID | Một request hoặc chuỗi request do app/gateway quy định | Header/ID có thể sinh lại tại proxy hoặc reuse trong retries |
| 5-tuple mạng | Source IP:port, destination IP:port, transport protocol | Thay đổi qua NAT/LB/proxy; ephemeral port có thể tái sử dụng |
| Connection/stream identity | TCP connection 5-tuple tại một hop, HTTP/2 stream ID, QUIC CID/stream | Một connection multiplex nhiều requests; đổi qua mỗi proxy hop |

Nói “trace X có retransmission” cần cẩn trọng: một pcap chỉ có 5-tuple không biết chắc packet thuộc span nào nếu HTTP/2 multiplexing/TLS encryption hoặc thiếu mapping. Có thể nói “TCP connection được trace X sử dụng **trong cửa sổ đó** có retransmissions” nếu có telemetry/client-to-socket mapping, nhưng không gán toàn bộ retransmissions cho request X.

### 6.2. W3C Trace Context

Một header truyền trace context phổ biến:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Các thành phần: version, 16-byte trace ID (32 hex), 8-byte parent-id (16 hex), flags (2 hex). Flag sampled là **ý định/chỉ dẫn lấy mẫu**, không bảo đảm backend có đủ spans. `tracestate` có thể mang thông tin hệ thống tracing theo spec; `baggage` mang dữ liệu xuyên dịch vụ và phải được kiểm soát nghiêm vì có thể truyền PII hoặc thông tin nhạy cảm.

Khi đo HTTP/gRPC, cần biết ingress và application có nhận/propagate đúng `traceparent` hay không. Header do client bên ngoài gửi phải được xử lý theo trust boundary/observability policy; không coi một trace ID bất kỳ từ Internet là bằng chứng danh tính người dùng. Khi đi qua queue, scheduled job hoặc async boundary, instrumentation có thể tạo link/trace mới thay vì quan hệ parent-child trực tiếp.

### 6.3. NAT, proxy và TLS termination bẻ gãy ánh xạ 5-tuple

~~~text
Client socket:
  192.0.2.10:53500 -> 198.51.100.20:443/TCP  (edge VIP)

LB client-side:
  192.0.2.10:53500 -> 198.51.100.20:443/TCP

LB upstream:
  203.0.113.10:42000 -> 203.0.113.30:8443/TCP

Backend:
  203.0.113.10:42000 -> 203.0.113.30:8443/TCP
~~~

Cùng request logic có thể đi qua **hai connections khác nhau**, địa chỉ và port khác nhau. Muốn ghép capture ở hai bên LB phải có **mapping** từ LB connection/request logs, NAT state/conntrack hoặc trace propagation. IP/port cùng tên ở hai file capture không phải điều kiện bắt buộc. Khi thiết bị chỉ DNAT nhưng giữ connection TCP (không terminate), sequence/window thường còn liên quan, nhưng tuple đổi; khi full-proxy terminate TCP, hai kết nối có sequence numbers độc lập.

### 6.4. TLS mã hóa khiến payload không hiển thị

Với HTTPS/TLS, `traceparent`/request ID nằm trong HTTP headers bên trong TLS **không tự xuất hiện** dưới dạng text trong pcap. Có thể liên kết bằng:

- Log tại TLS termination point (edge/LB/proxy) với request ID, downstream/upstream connection info.
- Application/client instrumentation ghi remote IP:port, local ephemeral port và connection ID (được phép).
- TCP handshake/time/sequence tương quan với peer capture khi connection identity đủ phân biệt.
- Traffic metadata (packet size/timing) chỉ là **bằng chứng phụ**, không đủ để khẳng định một request giữa nhiều streams.

Trong TLS 1.3, nhiều handshake messages được mã hóa; không giả định packet capture luôn cho thấy certificate chain. Không yêu cầu giải mã/decrypt private traffic hoặc ghi TLS secrets trong production khi không có phê duyệt và kế hoạch bảo mật.

### 6.5. HTTP/2, gRPC và QUIC

- HTTP/2 multiplex nhiều streams trên một TCP connection; `http2.streamid` trong Wireshark chỉ khả dụng nếu dissector có đủ thông tin/decryption tương ứng. Không ánh xạ 1:1 stream ↔ TCP connection.
- gRPC có method/authority/deadline/status/trailers ở tầng HTTP/2; chỉ nhìn packet TCP không biết chắc `DEADLINE_EXCEEDED` do network hay server.
- HTTP/3/QUIC chạy trên UDP và có connection ID/stream, migration/connection coalescing; không áp đặt TCP sequence analysis cho QUIC. QUIC encrypted payload và phiên bản protocol có thể giới hạn dissector.
- Một retry có thể dùng connection khác trong cùng trace, hoặc cùng connection và stream mới; cần ghi attempt number thay vì nhập mọi traffic vào một sự kiện.

### 6.6. Quy tắc ghép danh tính theo mức chắc chắn

| Mức | Liên kết | Độ mạnh |
| --- | --- | --- |
| A | Cùng `trace_id` + span/request ID được propagate xuyên services; proxy logs có mapping upstream | Mạnh với request logic |
| B | 5-tuple + TCP stream/connection metadata chính xác tại cùng capture point | Mạnh với connection tại điểm đó |
| C | LB/NAT mapping với timestamp và source/dest tuple hai phía | Mạnh cho network hop nếu state chưa bị mất |
| D | Cùng hostname và khoảng giây, không có ID/tuple rõ | Yếu; chỉ là tương quan |
| E | Dashboard tăng cùng lúc nhưng labels không cùng phạm vi | Rất yếu để quy nguyên nhân |

Ghi mức liên kết trong report: `confirmed via request ID`, `matched by NAT mapping`, `likely by temporal proximity` hoặc `unmatched`. Không nâng mức D thành A chỉ vì dashboard đẹp.

## 7. Thiết kế log để có thể ghép timeline

### 7.1. Structured log tối thiểu

~~~json
{
  "timestamp": "2026-12-08T03:00:00.180Z",
  "severity": "ERROR",
  "service": "orders-api",
  "deployment_environment": "staging",
  "instance_id": "orders-pod-b",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "ex-req-0042",
  "route": "GET /v1/items",
  "upstream": "inventory-api",
  "phase": "upstream_connect",
  "elapsed_ms": 250,
  "error_type": "connect_timeout",
  "attempt": 1
}
~~~

Đây là log giả định thể hiện định dạng, **không phải output của sản phẩm cụ thể**. Ngày giờ UTC ISO 8601 dùng dấu `Z`; một field `elapsed_ms` nên được đo bằng clock phù hợp cho duration, không tính tùy tiện từ hai timestamp wall clock khác hosts.

### 7.2. Những trường thật sự giúp kết hợp các tầng

**Request:** `trace_id`, `span_id`, `request_id`, route template (không phải full URL/query), method, status, attempt. **Runtime:** service, instance/pod/node, version, process uptime. **Network:** source/remote IP:port ở đúng hop, target hostname, IP family, proxy route, TLS termination location. **Time:** event UTC timestamp, duration_ms, request deadline, clock offset nếu có. **Error:** type, giai đoạn, sanitized message/code, upstream status.

Không phải event nào cũng cần tất cả fields; ưu tiên theo mục đích, quyền riêng tư, chi phí index và cardinality. Không log Authorization, Cookie, bearer tokens, password, private keys, full user payload, client PII hay raw request body. Full URLs có thể chứa tokens trong query; dùng route templates hoặc redact query.

### 7.3. Event time và ingestion time

Nếu log collector nhận trễ do queue/backpressure, backend có thể sắp log theo ingest time và làm sự kiện 10:00:00 xuất hiện sau sự kiện 10:00:03. Khi tra cứu, chọn field event timestamp chuẩn và hiển thị ingestion lag riêng. Nếu chỉ có ingestion time, ghi limitation, không suy tương quan dưới vài giây.

### 7.4. Khai thác logs đọc-only trên Linux và Kubernetes

~~~bash
# Time window phải được chuyển đúng sang UTC.
journalctl --since '2026-12-08 03:00:00 UTC' \
  --until '2026-12-08 03:05:00 UTC' -o short-iso-precise

# Khi cần xem metadata machine-readable; giới hạn số dòng và quyền.
journalctl --since '2026-12-08 03:00:00 UTC' \
  --until '2026-12-08 03:05:00 UTC' -o json -n 200

# Kubernetes: chỉ đọc log của đúng pod/container.
kubectl logs -n demo orders-pod-b -c app \
  --timestamps \
  --since-time='2026-12-08T03:00:00Z' \
  --tail=200
~~~

Tên namespace/pod là ví dụ, phải thay bằng giá trị thực. `kubectl logs --since-time` lấy logs gần thời điểm chỉ định và `--tail` giới hạn cuối output; với nhiều logs, **không bảo đảm** 200 dòng đủ bao phủ toàn incident window. Nếu có log rotation/pod restart, cần xem nguồn lịch sử được phép; `--previous` chỉ hữu ích khi có previous terminated container instance. Kubernetes log timestamp là timestamp log record/container log, không tự phản ánh event time nằm bên trong JSON của ứng dụng.

### 7.5. Windows Event Log và time field

~~~powershell
$start = [datetimeoffset]::Parse("2026-12-08T03:00:00Z")
$end = [datetimeoffset]::Parse("2026-12-08T03:05:00Z")

Get-WinEvent -FilterHashtable @{
    LogName = "System"
    StartTime = $start.LocalDateTime
    EndTime = $end.LocalDateTime
} |
Select-Object TimeCreated, ProviderName, Id, LevelDisplayName, Message
~~~

Đây là mẫu time-window filter; Windows event `TimeCreated` và API timezone conversion phải được kiểm trên đúng máy. Chỉ chọn các provider liên quan (network driver, TCPIP, Schannel, DNS Client) nếu biết provider thực; không giả định một Event ID có ý nghĩa giống nhau trên mọi Windows build.

### 7.6. Logs ở proxy và LB

Ở reverse proxy, ưu tiên đã ghi sẵn: request ID, client IP (theo trust boundary), upstream address, upstream connect/header/response time, HTTP status, backend status, TLS protocol/ALPN. Với proxy full termination, request ID giúp ghép **client-side connection** và **server-side connection**. Nếu proxy retries upstream, log có thể chứa nhiều upstream attempts trong cùng client request; hãy tách attempts thay vì dùng duy nhất một backend.

## 8. Metrics: đọc đúng counter, rate, interval và cardinality

### 8.1. Metrics không phải event log

Counter monotonic ghi tổng số sự kiện tăng theo thời gian cho đến khi reset (restart). Gauge ghi giá trị tại thời điểm (số open connections, queue depth); histogram đo phân phối durations/size theo buckets hoặc native histogram nếu được hỗ trợ. Prometheus scrapes định kỳ; dashboard vẽ điểm được tính từ sample windows. Không khôi phục packet cá biệt chỉ từ counter delta.

### 8.2. PromQL minh họa

Tên metric và labels dưới đây là **ví dụ**; phải đối chiếu schema exporter thực, tránh mặc định mọi hệ thống có metric tương ứng.

~~~promql
# HTTP 5xx requests per second trên đúng service/route
sum by (service, route) (
  rate(http_server_requests_total{
    service="orders-api",status=~"5.."
  }[5m])
)
~~~

~~~promql
# Tỷ lệ 5xx trong 5 phút; mẫu số phải cùng label scope.
sum(rate(http_server_requests_total{
  service="orders-api",status=~"5.."
}[5m]))
/
sum(rate(http_server_requests_total{
  service="orders-api"
}[5m]))
~~~

Nếu mẫu số = 0, phép chia tạo kết quả không hữu ích; phải xử lý no-traffic/no-data rõ ràng. `rate` xét thay đổi counter và có xử lý reset, nhưng kết quả được ước tính trên window với sampling/scrape effects; không dùng thay log của một request. Đừng trộn tổng 5xx của global với mẫu số của một route/zone.

~~~promql
# Packet drop rates ở NIC theo một exporter phổ biến
sum by (instance, device) (
  rate(node_network_receive_drop_total{device="eth0"}[5m])
)

# TCP retransmitted segments per second nếu exporter có counter này
rate(node_netstat_Tcp_RetransSegs[5m])
~~~

Counters NIC/TCP có phạm vi adapter/host, không per request/connection. NIC drop có thể do tài nguyên/driver/queue hoặc các loại discard khác, không tự biết TCP flow nào. TCP retransmission aggregate có thể tăng do nhiều connections không liên quan. Không trừ chéo host/namespace counters để suy packet đã mất ở ranh giới nếu semantics khác nhau.

### 8.3. Histogram latency và percentile

Với **classic Prometheus histogram** đã được instrument với metric `http_server_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_server_request_duration_seconds_bucket{
      service="orders-api"
    }[5m])
  )
)
~~~

Metric names, labels và kiểu histogram có thể thay theo OTel semantic-convention version, SDK/exporter hoặc **native histogram**; với native histogram syntax và aggregation khác. Đây chỉ là mẫu cho classic buckets. `p95` toàn service có thể che request tail của một route/AZ. Histogram percentile là **ước lượng thống kê**, không phải latency của trace cụ thể, và không được lấy trung bình các p95 từ các instance rồi gọi là p95 toàn hệ thống.

### 8.4. `rate`, `increase`, `irate` và missing samples

- `rate(counter[5m])`: tốc độ tăng bình quân theo giây trên window, phù hợp xu hướng hơn biến động tức thời.
- `increase(counter[5m])`: số tăng ước tính trong window, có thể là số thập phân do extrapolation; không giả định luôn là số sự kiện nguyên.
- `irate(counter[5m])`: tính từ các sample cuối, nhạy với burst/noise; không thay rate dài hạn cho alert ổn định.
- Counter resets, missing scrapes, stale series, label churn hoặc restart có thể tạo khoảng trống/misinterpretation.

Ví dụ counter `http_server_requests_total` từ 10.000 lên 10.080 trong khoảng scrape 15 giây gợi ý ~80 requests trong khoảng đó (nếu không reset và scope không đổi), nhưng không thể xác định 80 requests ấy nằm ở giây đầu hay giây cuối. Nếu chỉ scrape mỗi 15 giây, một burst 100 ms có thể bị mờ hoàn toàn.

### 8.5. Cardinality: đừng gắn trace ID vào mọi metric label

Labels tốt cho metrics: `service`, `environment`, `route` (template), `status_class`, `region`, `instance` tùy quy mô. Labels nguy hiểm cho time-series cardinality: `trace_id`, `request_id`, full URL, user ID, session ID, ephemeral port hoặc raw IP per client. Mỗi giá trị mới tạo time series, làm tăng chi phí và rủi ro lộ dữ liệu.

Nếu muốn liên kết metrics tới trace, dùng **exemplars** (khi backend/SDK hỗ trợ) hoặc trace IDs trong logs, **không** thêm trace ID làm label trên toàn bộ metrics.

### 8.6. Exemplars: cầu nối metrics → traces

Một exemplar của latency bucket có thể chỉ tới một trace đã được ghi nhận. Khi click từ histogram/latency spike tới trace, phải hiểu đó là **một ví dụ liên quan**, không nhất thiết đại diện mọi request trong bucket. Trace có thể đã bị sampling/drop, retention khác hoặc không chứa complete spans; thiếu exemplar không chứng minh không có lỗi.

## 9. Distributed tracing: quan sát causal path nhưng phải hiểu sampling

### 9.1. Trace và span là gì?

~~~text
Trace ID = T
|
+-- span A: edge handler           [0 ms ............... 900 ms]
    |
    +-- span B: auth              [20 .... 60]
    |
    +-- span C: backend RPC       [180 ........ 870]
        |
        +-- span D: DB query      [220 ......... 840]
~~~

Sơ đồ giả định. Span start/end là thời điểm instrumentation ghi nhận operation, **không** đảm bảo packet được gửi chính xác ở span start, hoặc bytes tới NIC ở span end. Một span “HTTP client” có thể bao gồm connection acquisition, DNS, proxy, TLS, retries và đọc response tùy thư viện.

### 9.2. Tách waterfall khỏi “nguyên nhân”

Một trace có span DB dài 620 ms cho thấy request dành nhiều thời gian ở operation đó, nhưng phải xem DB metrics/lock/queue/network trước khi kết luận DB xử lý chậm. Span có thể đo **client wait** cho DB, không phải server compute; nếu connection pool phía DB bận thì server query có thể rất nhanh sau khi được gửi. Parent duration có thể bao gồm chờ, CPU và child operations; **không cộng thẳng durations của các span chồng nhau** để ra end-to-end latency.

### 9.3. Sampling và missing spans

Head-based sampling quyết định sớm; tail-based sampling quyết định sau khi quan sát trace theo khả năng collector. Có thể thiếu trace/span do SDK chưa instrument, collector drops, buffer pressure, network failure, sampling policy, broken propagation hoặc retention. Khi số spans có được nhỏ hơn số requests, đừng suy rằng “các request không có trace đều thành công” hoặc dùng sampled traces làm tỷ lệ lỗi trực tiếp nếu sampling biased.

### 9.4. Cross-host span timing và clock skew

Span duration trong một process thường dùng elapsed timing phù hợp; **so start/end giữa hosts** có thể có wall clock skew. Một child span có start trước parent trên dashboard có thể do skew, buffering, propagation hoặc instrumentation bug. Ghép thêm dependency edges, request IDs và offset. Không di chuyển timestamps bằng mắt để tạo waterfall “đẹp”, phải ghi phương pháp hiệu chỉnh và uncertainty.

### 9.5. Trace-level correlation với network

Trong client span, nếu thư viện hỗ trợ, ghi `server.address`/`server.port`, network protocol, retry count, connection reuse, connect/TLS duration và error type theo semantic conventions của phiên bản đang dùng. Trong server span, ghi route template, method, response status và request ID đã kiểm soát. Các tên thuộc tính của OTel có thể thay theo phiên bản semantic conventions; **không** cố định tên label từ một ví dụ khi exporter thực khác.

Nếu dùng baggage để mang context xuyên dịch vụ, áp dụng allowlist và giới hạn kích thước; không đưa user PII, credentials hay raw business data vào trace context.

### 9.6. Traces qua queue/async boundary

Kafka/queue consumers có thể xử lý request nhiều giây sau khi producer gửi, thậm chí retry/redelivery. Cần phân biệt **enqueue time**, **dequeue/start processing time**, consumer span và trace links; network packets tới broker có thể không cùng lúc business operation bắt đầu. Đừng giả định mọi span trong một trace là chuỗi tuần tự không chồng lấp.

## 10. Packet capture: lấy đúng điểm, timestamp và giới hạn bằng chứng

### 10.1. Trước khi bật capture

Ghi hostname, network namespace, interface, IP family, source/dest tuple, có proxy/NAT/sidecar hay không, capture point trước/sau TLS termination, thời gian UTC mục tiêu, người chịu trách nhiệm và thời hạn lưu. Chọn **capture point tối thiểu đủ để phân biệt hai giả thuyết**:

| Câu hỏi | Điểm capture phù hợp | Mối nguy diễn giải |
| --- | --- | --- |
| SYN từ client có được phát? | Client network namespace/egress NIC | NIC offload và packet hook không nhất thiết là wire |
| SYN có tới backend? | Client và backend (hoặc LB ingress/egress) | NAT/proxy đổi tuple và sequence |
| TCP RST phát từ đâu? | Hai phía host/LB và proxy logs | NAT/middlebox có thể tạo RST |
| DNS timeout? | Resolver/client namespace, DNS logs | DNS cache/DoH làm không thấy UDP 53 |
| TLS handshake lỗi? | Gần TLS endpoints + TLS logs | TLS encrypted; pcap không cho biết trust decision |
| UDP/QUIC chậm? | Client/server UDP path | Không dùng TCP retransmission filters cho QUIC |

### 10.2. Lệnh `tcpdump` giới hạn phạm vi (Linux lab hoặc được duyệt)

~~~bash
# Thời gian có giới hạn; cần coreutils timeout và quyền capture.
# Chỉ thu phần header, tối đa 500 packet từ host/port cụ thể.
timeout 20s tcpdump -i eth0 -nn -s 128 -c 500 \
  -w /tmp/incident-42.pcap \
  'host 198.51.100.20 and tcp port 443'

# Đọc lại theo định dạng ngày/giờ.
# Thiết lập TZ phù hợp và ghi rõ để đối chiếu UTC.
TZ=UTC tcpdump -tttt -nn -r /tmp/incident-42.pcap
~~~

`eth0` chỉ là tên interface minh họa. Phải chọn đúng interface/namespace từ topology. `timeout` có thể trả exit status khác 0 khi hết thời gian dù pcap đã được ghi; kiểm file và tình trạng flush/packet count, không đánh dấu “capture hỏng” từ exit code đơn lẻ. `-s 128` giới hạn bytes lưu mỗi packet, có thể thiếu headers khi encapsulation/IPv6 extensions dài; chỉ tăng khi cần và đã được phê duyệt. Với capture tại production, chọn vị trí có ACL phù hợp thay vì luôn ghi `/tmp`.

### 10.3. Phân tích offline với TShark/Wireshark

~~~bash
# Timestamp epoch seconds thuận tiện chuyển về UTC.
tshark -r /tmp/incident-42.pcap -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport \
  -e tcp.flags.syn -e tcp.flags.reset -e tcp.seq -e tcp.ack

# Display filter của Wireshark/TShark, không phải BPF tcpdump.
tshark -r /tmp/incident-42.pcap \
  -Y 'tcp.analysis.retransmission || tcp.flags.reset == 1'
~~~

Trên Wireshark GUI, `frame.time_epoch` là số giây từ Unix epoch tại thời gian capture; chọn hiển thị UTC và lưu timezone/precision. `tcp.stream` do dissector đánh số trong **một file/analysis context**, không phải connection ID có thể mang sang capture ở máy khác. Với IPv6, dùng `ipv6.src`/`ipv6.dst` thay vì chờ `ip.src` luôn có. Dùng filter `dns`, `icmp`, `icmpv6`, `tls`, `http2` khi các protocol thực sự được dissector nhận diện.

### 10.4. Dấu vết TCP cần đọc đúng

~~~text
Client 10:00:00.040  SYN seq=X
Server 10:00:00.090  SYN,ACK seq=Y ack=X+1
Client 10:00:00.091  ACK ack=Y+1

Client 10:00:00.200  DATA seq=...
Client 10:00:00.450  DATA retransmission seq=...
~~~

Trong một capture clock duy nhất, SYN→SYN-ACK khoảng 50 ms có thể là **quan sát handshake RTT ở vị trí đó**, nhưng còn phụ thuộc việc server có trì hoãn, SYN path, capture hook và processing time. Không gọi đó là chính xác one-way latency. Wireshark `tcp.analysis.retransmission` là phân loại heuristic trên packets đã capture; reorder, duplicate ACK, missing packets hoặc multiple component copies có thể gây diễn giải sai.

### 10.5. Capture loss và checksum/offload artifacts

- `tcpdump` có thể báo `packets dropped by kernel` / captured / received by filter theo OS/driver; counters không đồng nhất với packet bị **mạng** drop.
- Snaplen bị cắt, capture buffer quá tải hoặc interface nhầm có thể tạo các khoảng trống giả.
- TSO/GSO/GRO/LRO, checksum offload có thể tạo khung lớn bất thường hoặc “bad checksum” ở capture trước/sau offload. Không vội kết luận packet thật đã phát sai checksum.
- Wireshark phân tích TCP dựa trên **tập packet quan sát được**; capture thiếu chiều return sẽ khiến RTT/retransmission/ACK analysis không đầy đủ.
- Capture trên `any` Linux có thể dùng link-layer type tổng hợp, không đồng nghĩa capture vật lý mọi hop/namespace; trên VM/sidecar, packet có thể chưa đi ra physical NIC.
- Khi cần chứng minh on-wire, dùng peer/switch tap/hardware counters phù hợp và đo hai điểm có kiểm soát.

### 10.6. Bảo mật và quyền riêng tư

Chỉ capture flow được cấp quyền, giới hạn số packet/dung lượng/thời gian. Pcap có thể chứa DNS names, TLS SNI, HTTP plaintext trong nội bộ, usernames, cookies hoặc session tokens. Không upload raw pcap vào issue công khai; quản lý ACL, encryption at rest, retention, redaction và access log. Không bật TLS key logging hay decryption trên production nếu chưa có phê duyệt riêng.

## 11. Bài toán thực hành: dựng một timeline đã hiệu chỉnh

### 11.1. Giả định và nguồn

Một HTTP GET tới `/v1/items` bị gateway trả 504. Có client application log, packet capture trên client host, LB log, backend trace và metrics. Nguồn thời gian có offset **được đo trong cùng cửa sổ** so với UTC reference (ví dụ giả định, không phải dữ kiện từ hệ thống thật):

| Nguồn | Offset `observed − UTC` | Uncertainty giả định |
| --- | ---: | ---: |
| Client application log | +120 ms | ±8 ms |
| Client packet capture | −20 ms | ±5 ms |
| Load balancer log | +50 ms | ±10 ms |
| Backend spans/log | +90 ms | ±12 ms |

Lưu ý app log và packet capture có thể cùng host nhưng không nhất thiết cùng timestamping source/điểm đo; ở ví dụ này cố ý dùng offsets khác để rèn thao tác. Trong production phải **kiểm nguồn clock thực**, không tự giả định một host có offset như bảng.

### 11.2. Dữ liệu thô và UTC chuẩn hóa

| Nguồn | Event | Timestamp quan sát | Trừ offset → UTC | Bằng chứng |
| --- | --- | --- | --- | --- |
| App | Start request | 10:00:00.120 | **10:00:00.000** | request_id ex-req-0042 |
| App | DNS/route phase end | 10:00:00.150 | **10:00:00.030** | client phase telemetry |
| PCAP | SYN gửi từ client | 10:00:00.020 | **10:00:00.040** | 5-tuple |
| PCAP | SYN-ACK nhận tại client | 10:00:00.070 | **10:00:00.090** | TCP seq/ACK |
| App | TCP connect phase end | 10:00:00.220 | **10:00:00.100** | client phase telemetry |
| PCAP | TLS ClientHello | 10:00:00.110 | **10:00:00.130** | TCP connection |
| App | TLS complete | 10:00:00.275 | **10:00:00.155** | client event |
| App | HTTP request submitted | 10:00:00.300 | **10:00:00.180** | request ID |
| PCAP | Encrypted app-data record | 10:00:00.160 | **10:00:00.180** | TCP connection, not readable HTTP |
| LB | Request accepted | 10:00:00.235 | **10:00:00.185** | request ID mapped |
| LB | Upstream attempt start | 10:00:00.260 | **10:00:00.210** | upstream ID |
| Backend | Backend handler starts | 10:00:00.310 | **10:00:00.220** | trace ID/span ID |
| Backend | Dependency wait starts | 10:00:00.340 | **10:00:00.250** | child span |
| LB | Upstream timeout/504 | 10:00:00.925 | **10:00:00.875** | 504, upstream timing |
| PCAP | Encrypted response arrives | 10:00:00.860 | **10:00:00.880** | client-side TCP |
| App | Receives HTTP 504 | 10:00:01.020 | **10:00:00.900** | response status |
| Backend | Dependency wait ends | 10:00:01.000 | **10:00:00.910** | backend span, after client 504 |

**Kiểm phép tính:** với App +120 ms, 10:00:00.300 − 0.120 s = 10:00:00.180; với LB +50 ms, 10:00:00.925 − 0.050 s = 10:00:00.875; với PCAP −20 ms, 10:00:00.860 − (−0.020 s) = 10:00:00.880.

### 11.3. Dòng thời gian chung

~~~text
UTC relative to 10:00:00.000
  0 ms    App request starts
 30 ms    App DNS/route phase ends
 40 ms    SYN observed
 90 ms    SYN-ACK observed
100 ms    TCP connect phase ends
130 ms    TLS ClientHello
155 ms    TLS handshake completes
180 ms    Client submits HTTP request / packet record near boundary
185 ms    LB accepts request
210 ms    LB starts upstream attempt
220 ms    Backend handler begins
250 ms    Backend dependency wait starts
875 ms    LB upstream timeout, 504
880 ms    Encrypted response observed client-side
900 ms    Client receives HTTP 504
910 ms    Backend dependency wait ends
~~~

**Những suy luận hợp lệ:** (a) TCP handshake kết thúc đủ sớm trước lỗi 504; (b) LB nhận request và bắt đầu upstream attempt; (c) backend có operation kéo dài đến sau khi LB timeout; (d) request end-to-end khoảng 900 ms theo **client elapsed**, nếu instrumentation đo đúng.

**Những suy luận chưa hợp lệ:** (a) dependency server chắc chắn là root cause chỉ vì span chờ dài — đó có thể là client wait/connection pool; (b) client packet capture thấy encrypted bytes nên HTTP status từ packet được chứng minh — status lấy từ log; (c) so 180 ms với 185 ms để khẳng định chính xác one-way latency 5 ms — các uncertainty intervals overlap; (d) metrics counter increase chính xác vào 875 ms — metrics window quá thô.

### 11.4. Metrics được đặt như một khoảng, không phải point root cause

Giả sử Prometheus scrape tại 10:00:00 và 10:00:15 UTC, upstream timeout counter tăng +4 giữa hai mẫu. Kết quả **4 timeout trong khoảng 15 giây**, không xác nhận cả bốn thuộc request trên hoặc xảy ra đúng 10:00:00.875. Để ghép với request phải dựa request ID, LB log hoặc exemplar/trace, không dùng counter delta làm request identifier.

### 11.5. Hai giả thuyết cạnh tranh

**H1 — Backend dependency/queue chậm:** LB upstream timer kéo dài 665 ms (210→875 ms), trace child span đợi dependency; điều tra backend queue/DB wait, server trace và dependency metrics. **H2 — Transport/connection issue giữa LB và backend:** LB upstream attempt có retransmission hoặc connect/read gap ở upstream path; cần packet capture LB egress/backend ingress, actual upstream IP/tuple và network counters. Cả hai còn có thể cùng tồn tại. Bằng chứng client-side TCP handshake nhanh chỉ bác bỏ vấn đề TCP connect **ở client→LB hop**, không bác bỏ lỗi LB→backend.

### 11.6. Chọn phép thử có thể bác bỏ

Giữ cùng request ID và upstream attempt: kiểm LB upstream connect time và backend request receive timestamp; nếu backend đã nhận sớm, dependency span dài và capture LB↔backend không có loss liên quan, H1 được củng cố. Nếu LB egress SYN/data retransmitted nhưng backend capture không nhận/ACK kịp, H2 được củng cố. Dù vậy, phân biệt retransmission là nguyên nhân hay hệ quả cần thêm peer/socket/window/server timing.

## 12. Quy trình điều tra 10 bước cho log–metrics–trace–packet

### Bước 1 — Chốt symptom và câu hỏi

Ví dụ “tại sao client nhận 504?”; phân biệt **DNS error, connect timeout, TLS alert, HTTP 502/504, gRPC status, packet loss, latency spike**. Ghi request ID, endpoint, method, client location, phiên bản/replica, giờ người dùng thấy và scope ảnh hưởng.

### Bước 2 — Lập topology và observation map

Vẽ client → DNS → edge → LB → ingress/sidecar → app → dependencies; ghi TLS termination points, proxies, NAT, VIP/backend, HTTP/2 multiplexing, IPv4/IPv6, return path. Gắn từng log/metric/trace/pcap vào **đúng điểm**.

### Bước 3 — Xác minh đồng hồ và đơn vị thời gian

Đọc clock sync state, timezone, offset, uncertainty theo máy; đổi timestamps về UTC. Phân biệt event time vs index time, monotonic durations vs wall timestamps, metrics scrape range. Không so host timestamps đến microsecond nếu offset chưa kiểm.

### Bước 4 — Khoanh chính xác request/flow

Tìm `trace_id`, `request_id`, gateway/upstream ID; khi sang packet, tìm actual 5-tuple và NAT/proxy mapping. Ghi retry attempt và connection reuse; nếu không mapping được, ghi chỉ là temporal correlation.

### Bước 5 — Bắt đầu bằng logs có sẵn

Tìm root exception/code, ingress response, upstream timing, backend receive/finish và deployment changes. Không bật debug toàn cluster nếu một request/route log đã đủ khoanh vùng.

### Bước 6 — Dùng metrics để định lượng phạm vi

Kiểm 5xx/error rate, p95/p99, active connections, pool/queue, CPU, NIC drop, TCP retransmission, DNS errors, gateway upstream time. Khớp labels và rate window; không trộn host-level counters với request-level conclusions.

### Bước 7 — Dùng trace để thấy critical path và queue

So parent/child spans, client-side và server-side instrumentation, sampling gaps và clock skew. Phân biệt operation duration với on-wire delay; nếu trace thiếu, đánh dấu missing, không suy request không đi qua service.

### Bước 8 — Chỉ capture nếu còn ranh giới chưa phân biệt

Chọn một hoặc hai điểm sát nghi vấn, filter theo tuple/time, thu ngắn, ghi clock/timestamp source, snapshot capture dropped counters. Không dùng toàn bộ pcap để suy per-request HTTP semantics khi encrypted/multiplexed.

### Bước 9 — Ghép bằng chứng độc lập, viết hai giả thuyết

Mỗi giả thuyết phải có **dấu vết dự đoán** và **phép thử có thể bác bỏ**. Ví dụ “SYN không tới backend” được xác minh bằng client egress và backend ingress captures/ACL logs, không chỉ một Client ConnectException.

### Bước 10 — Báo cáo giới hạn và quyết định an toàn

Nêu time window UTC, offset, IDs, tuple mapping, metrics scope/window, traces sampling, capture quality, evidence, chưa biết và next test. Chỉ đề xuất thay đổi cấu hình sau khi có owner, blast-radius assessment, rollback và phép đo before/after.

## 13. Ma trận phân tích theo tầng DNS → HTTP/gRPC

| Tầng/giai đoạn | Logs | Metrics | Traces | Packet capture | Điều kiện kết luận |
| --- | --- | --- | --- | --- | --- |
| DNS | Resolver/app errors, query name/result | DNS error/query latency | DNS span nếu instrumented | A/AAAA query/reply tại đúng namespace | Cache/DoH/custom resolver có thể làm không thấy query |
| IP/route | Route/policy/NetworkPolicy/firewall events | Interface errors, drops, routing changes nếu có telemetry | Outbound client span fail | SYN/ICMP unreachable, route asymmetry | Capture một phía không xác định mọi hop |
| TCP connect | Socket exceptions, LB connect error | SYN errors, retransmission counters | Connect phase span/metric | SYN/SYN-ACK/RST theo 5-tuple | Cần source of RST, proxy destination và return path |
| TLS | JSSE/Schannel/edge handshake errors | TLS error rate | TLS phase nếu instrumented | ClientHello/partial handshake/alert | Cert/SNI/truststore ở endpoint logs mới giải thích chi tiết |
| HTTP | Proxy 5xx/upstream time, application request ID | 5xx rate, latency histogram | HTTP server/client spans | Encrypted application bytes; plaintext nếu có quyền | HTTP status không tự đọc từ TLS ciphertext |
| gRPC | Status cause/deadline, channel errors | gRPC request/status/deadline metrics | RPC spans, client/server time | HTTP/2 over TLS hoặc QUIC/UDP tùy stack | Deadline có thể chờ queue/server, không chỉ network |
| Backend dependency | DB/pool/cache logs | Queue depth, slow queries, pool pending | Child spans | Packet/transport chỉ khi thật sự cần | Long span là wait, chưa chắc server CPU |

Một network incident có thể đồng thời gây 502/504 và tăng pool wait; ngược lại backend chậm có thể gây TCP zero-window/retransmissions. Cần xem thứ tự, mechanisms và điểm độc lập của chứng cứ, không chọn chỉ một metric tăng cùng lúc.

## 14. Từ correlation đến causal hypothesis: tiêu chí độ tin cậy

### 14.1. Cấp độ bằng chứng

| Mức | Tuyên bố mẫu | Tính chất |
| --- | --- | --- |
| Quan sát trực tiếp | “PCAP tại client ghi SYN ở 00.040 UTC hiệu chỉnh.” | Quan sát tại một điểm |
| Đối chiếu identity | “Request ID ex-req-0042 xuất hiện ở LB và backend trace cùng attempt.” | Ghép request có bằng chứng |
| Tương quan thời gian | “NIC drop rate tăng trong 5 phút có nhiều HTTP 504.” | Gợi ý, chưa quy per-request |
| Giả thuyết cơ chế | “LB upstream SYN retransmission có thể làm connect delay.” | Cần peer/network chứng cứ |
| Root cause được xác minh | “ACL rule do owner xác nhận block tuple này; hai-side capture và rule counter khớp, sau change được duyệt flow thành công.” | Cần kiểm rule/tuple, before-after, loại trừ confounders |

### 14.2. Các câu “nghe hợp lý” nhưng chưa đủ

1. “p95 latency tăng cùng TCP retransmits, nên network gây chậm” — chưa có flow mapping và cơ chế.
2. “Trace không có DNS span, nên DNS tức thời” — DNS có thể không được instrument hoặc từ cache.
3. “Server không có access log, request bị mất trên mạng” — có thể fail trước HTTP handler, TLS/ingress, logging bị drop.
4. “Client nhận 504 nghĩa server trả 504” — gateway có thể tự tạo 504 khi upstream timeout.
5. “Wireshark không có retransmission, nên network không mất gói” — sai hook/filter/capture, QUIC, sampling/capture loss.
6. “Counter tăng 100 tại phút N, vậy request X gây 100 errors” — counter là aggregate.
7. “Trace A chậm 1 giây, metric p99=1 giây nên trace A đại diện tất cả” — p99 ước lượng và sampling bias.
8. “Clock synchronized nên so timestamps với độ chính xác nanosecond” — chưa có offset/uncertainty và timestamp source.

### 14.3. Mẫu suy luận hai giả thuyết

~~~text
Question:
  Vì sao request X trả 504 tại edge?

H1:
  Upstream chưa nhận request do network policy drop.
Expected:
  LB egress SYN/data nhưng backend ingress không có,
  policy counters/log khớp tuple và time.
Falsifier:
  Backend request log cùng ID chứng minh đã nhận body đủ sớm.

H2:
  Backend đã nhận request nhưng bị queue/dependency wait.
Expected:
  Backend span bắt đầu, queue/dependency span dài,
  proxy upstream response time kéo dài.
Falsifier:
  Không có backend request receive và hai-side capture chỉ ra fail-before-arrival.

Remaining uncertainties:
  Clock offset ±10ms, sampled trace, proxy retry attempts.
~~~

Một kết luận chặt chẽ có thể là **“dữ liệu hiện tại chưa phân biệt được H1 và H2”**. Điều này tốt hơn việc thực hiện thay đổi rộng dựa trên tương quan thiếu điều kiện.

## 15. Mười hai tình huống: dựng timeline để khoanh vùng lỗi

Các tình huống dưới đây **mô phỏng** và không đại diện cho một sự cố thực tế nào. Mỗi tình huống được thiết kế để luyện cách kết hợp bốn nguồn và giữ hai giả thuyết cho đến khi có bằng chứng phân biệt.

### Tình huống A — DNS timeout bị hiểu thành lỗi TCP

**Triệu chứng:** Java application báo `UnknownHostException` tại 03:05:10 UTC, còn `curl` trên node chạy lúc 03:07:00 trả HTTP 200.

**Log/trace:** Request ID r-A có client span từ 03:05:09.900 đến 03:05:10.500; DNS resolution span/metadata (nếu có) chiếm phần lớn thời gian; chưa có connect phase. Node log về DNS cache hit lúc 03:07 không đại diện cho JVM lỗi.

**Metrics:** DNS resolver timeout rate tăng trên đúng pod/namespace ở cửa sổ [03:05,03:06], nhưng metrics theo phút không chỉ ra từng request.

**PCAP:** Capture từ **đúng pod namespace**, cùng thời điểm request, thấy DNS query tới resolver nhưng không thấy response; phải xác minh filter, cache, DoH và capture loss. Nếu không có DNS packet, chưa đủ kết luận: JVM có thể dùng negative cache hoặc custom resolver.

**Kết luận tạm:** Có dấu hiệu sự cố DNS tại runtime path của pod; chưa thể nói upstream DNS server lỗi nếu chưa có resolver-side logs/capture. **Thử bác bỏ:** kiểm resolver logs/peer capture và JVM cache/NameService trong cùng incident.

### Tình huống B — SYN-ACK bị chặn trên return path

**Triệu chứng:** Client `ConnectException: timed out`; ứng dụng server không có HTTP access log.

**Log/trace:** Client connect span kéo dài 3 giây, chưa phát HTTP request; firewall change ticket ở same interval.

**Metrics:** TCP SYN retransmission counter phía client tăng trong khoảng lỗi; không coi host-level counter là flow ID.

**PCAP:** Client ghi SYN lặp, server ingress ghi SYN đến và server egress có SYN-ACK, client ingress không nhận SYN-ACK. So timestamps đã hiệu chỉnh; mapping 5-tuple qua NAT bắt buộc.

**Kết luận tạm:** Sự cố nằm **sau server egress và trước client receive**, hoặc tại điểm capture/visibility; cần ACL/route/LB counters dọc return path. Không kết luận “server không nghe” chỉ vì access log trống.

### Tình huống C — TLS certificate rotation chỉ lỗi một tập client

**Triệu chứng:** Một nhóm Java instances có `SSLHandshakeException: PKIX path building failed`, nhóm khác thành công.

**Log/trace:** Client spans cho thấy TCP connect kết thúc sớm, TLS phase fail; deployment metadata cho biết JDK/truststore khác nhau. LB TLS handshake logs có certificate chain phục vụ qua đúng SNI.

**Metrics:** TLS handshake failures tăng theo label client version/zone; không dùng certificate subject làm metric label có cardinality lớn.

**PCAP:** Có SYN/SYN-ACK và TLS ClientHello; packet có thể không lộ full certificate dưới TLS 1.3. Không coi packet capture là cách xác minh Java truststore.

**Kết luận:** Cần xác minh chain, SNI và `SSLContext` tại client thật. Không tắt certificate validation để kiểm chứng hoặc tạo false positive “TLS đã sửa”.

### Tình huống D — Proxy tạo 504 trong khi backend xử lý chậm

**Triệu chứng:** Client nhận HTTP 504 sau ~900 ms; metrics client TCP connect RTT ổn định.

**Log/trace:** LB log có `upstream_response_time` tới ngưỡng; backend trace khớp request ID ghi dependency wait 660 ms và hoàn thành sau LB timeout. Client trace shows HTTP 504.

**Metrics:** DB queue depth/connection pool pending tăng theo vùng backend liên quan; p95 latency HTTP tăng, không phải mọi route đều bị.

**PCAP:** Client-side TCP/TLS handshake nhanh, encrypted response tới client sau LB log 504; chưa cần capture payload. Chỉ khi còn tranh cãi LB→backend delivery mới đo LB/server hop.

**Kết luận tạm:** Dữ liệu ưu tiên backend dependency/queue và timeout budget, không cho phép nói network hoàn toàn không có loss; client→LB TCP tốt không phủ nhận LB→backend path issues.

### Tình huống E — TCP retransmissions tăng nhưng request lỗi thuộc flow khác

**Triệu chứng:** Dashboard báo TCP retransmits trên node tăng cùng 5xx rate.

**Log/trace:** 5xx chỉ xảy ra ở API `/checkout`; node có backup job TCP lớn gửi đến storage.

**Metrics:** `node_netstat_Tcp_RetransSegs` tăng tổng trên node; `http_server_requests_total{route="/checkout"}` cũng tăng lỗi, nhưng labels không liên kết network flow.

**PCAP:** Phân tích tuple cho thấy phần lớn retransmission ở connection backup storage, còn checkout HTTP requests là timeout DB connection pool.

**Kết luận:** Đây là **correlation do cùng node và cùng thời điểm**, chưa phải causal link. Cần split metrics theo source/route nếu instrumentation cho phép, không gắn request ID thành metric label.

### Tình huống F — LB NAT mapping bị bỏ qua làm “mất packet”

**Triệu chứng:** Client capture có traffic tới VIP 198.51.100.20:443, backend capture không thấy tuple đó.

**Log/trace:** LB access log ghi cùng request ID và upstream `203.0.113.30:8443`; LB egress dùng source `203.0.113.10:42000`.

**Metrics:** LB upstream active connections tăng đúng window, nhưng không biết request cá biệt.

**PCAP:** Backend thấy tuple **đã đổi** do full-proxy, không phải tuple client. Không nên so TCP sequence giữa hai connections độc lập.

**Kết luận:** Backend không thấy client tuple là **bình thường** với full-proxy. Ghép bằng LB request mapping và upstream attempt ID trước khi điều tra packet loss.

### Tình huống G — Clock skew tạo “server nhận trước khi client gửi”

**Triệu chứng:** Distributed trace UI hiển thị backend span bắt đầu 140 ms **trước** client span gửi request.

**Log/trace:** Client clock +110 ms, backend clock −65 ms; collector chỉ dùng timestamps nguồn nên waterfall bị đảo. Trong cùng process, elapsed durations vẫn có thể hợp lệ.

**Metrics:** Node time-sync status hoặc clock telemetry báo offset, nhưng giá trị lấy 30 phút sau cần xem drift/step.

**PCAP:** Capture một phía cho thấy TCP ordering hợp lý theo một clock; peer timestamps được chuẩn hóa với uncertainty.

**Kết luận:** Phải hiệu chỉnh offset và uncertainty trước khi suy causal inversion; không xóa span hoặc sửa timestamps vô căn cứ để tạo waterfall đẹp.

### Tình huống H — Missing trace do sampling, không phải request biến mất

**Triệu chứng:** HTTP access logs đếm 20.000 requests nhưng trace backend chỉ có 800 traces.

**Log/trace:** OTel sampling set khoảng vài phần trăm hoặc collector bị queue pressure; một số spans không được export.

**Metrics:** Collector dropped spans/export failure metrics tăng; backend HTTP request counters khớp log totals theo scope.

**PCAP:** TCP connections vẫn có traffic; không dùng sự thiếu vắng trace để nói packets mất.

**Kết luận:** Instrumentation/sampling coverage là giới hạn quan sát. Nếu muốn xem request lỗi hiếm, cần chiến lược sampling hợp lý và đúng quyền thay đổi, không tăng toàn bộ tracing lên 100% production vô thời hạn.

### Tình huống I — HTTP/2 multiplex làm sai ánh xạ packet–request

**Triệu chứng:** Trong một TCP connection, trace của RPC A chậm trong khi RPC B nhanh; pcap có retransmission.

**Log/trace:** Cả A và B chia sẻ một HTTP/2 connection nhưng dùng stream IDs khác nhau. TLS mã hóa nên pcap không lộ gRPC method/traceparent.

**Metrics:** p95 gRPC latency của một method tăng; aggregate TCP retransmits của connection tăng.

**PCAP:** Một packet loss trên connection có thể ảnh hưởng nhiều streams (TCP head-of-line blocking), nhưng từ encrypted bytes alone không biết packet thuộc stream nào.

**Kết luận:** Có dấu hiệu transport issue ở shared TCP connection; muốn quy ảnh hưởng per RPC cần instrument stream/connection ID ở client/gateway và timing, không gán mọi retransmission cho RPC A.

### Tình huống J — UDP/QUIC issue nhưng tìm TCP retransmission

**Triệu chứng:** Browser HTTP/3 đôi lúc fallback HTTP/2; app latency p95 biến động.

**Log/trace:** Edge logs ghi negotiated protocol (HTTP/3 vs HTTP/2) và requests, version/region. Retry/fallback thay connection/protocol.

**Metrics:** QUIC handshake/loss/connection errors tăng (nếu stack expose), còn TCP retransmission không tăng tương ứng.

**PCAP:** UDP 443 traffic có thể là QUIC; cần xác nhận protocol bằng dissector/endpoint logs, không mặc định UDP 443 là QUIC. QUIC encrypted và connection migration khác TCP 5-tuple semantics.

**Kết luận:** Điều tra QUIC/UDP return path, edge config và protocol negotiation; TCP-only capture là không đủ.

### Tình huống K — Client connection pool chờ lâu, không có SYN mới

**Triệu chứng:** Java/Go client timeout nhưng tcpdump chỉ có những TCP established connections cũ.

**Log/trace:** Pool acquire span 1.9 giây trên deadline 2.0 giây, connect phase không bắt đầu; HTTP server log không thấy request.

**Metrics:** Pending pool queue cao, active connections max, backend service có latency tăng.

**PCAP:** Không có SYN mới cho request trong window — **phù hợp** với lỗi chưa mở connection, không phải bằng chứng firewall drop. Nếu requests reuse socket, cũng không nhất thiết có SYN.

**Kết luận:** Tập trung pool queue/backend latency/thread contention, không đề xuất firewall changes. Phân tích resource leaks và connection lifecycle trước khi tăng pool.

### Tình huống L — Missing upstream access log do TLS failure trước handler

**Triệu chứng:** Client báo TLS handshake error; HTTP service access log không có request.

**Log/trace:** Edge TLS log ghi `handshake_failure`; app HTTP access log trống vì request chưa được HTTP handler nhận. Certificate/protocol policy vừa đổi.

**Metrics:** TLS handshake error counter tăng theo edge listener, HTTP 5xx application có thể không tăng.

**PCAP:** Có TCP connect và ClientHello, sau đó alert/connection close tùy protocol và visibility. Không thể kết luận “packet mất” từ HTTP log vắng.

**Kết luận:** Lỗi ở ranh giới TLS trước HTTP, xác minh SNI/cipher/cert/client trust và change window. Không hạ cấp TLS hoặc bỏ hostname validation theo phỏng đoán.

### 15.1. Mẫu bảng chứng cứ cho từng tình huống

| Source | Observation (literal) | Scope + timestamp | What it supports | What it cannot prove |
| --- | --- | --- | --- | --- |
| Log | Error class/status/request ID | Event UTC, pod/instance | Một request báo lỗi tại tầng nào | Packet drop ở router |
| Metric | Rate/delta, label set | Window và scrape interval | Phạm vi/tần suất | Request cá biệt |
| Trace | Spans/links, sampling | Trace ID, start/end, offset | Đường request/queue | Every network hop |
| Packet | SYN/ACK/RST/seq/timestamp | Interface, tuple, clock | Hành vi network tại capture point | HTTP status qua encrypted TLS |

Không chỉ ghi bốn chữ “có log, có metric, có trace, có pcap”; hãy ghi **dòng dữ liệu thực, ID và phép liên hệ**. Đây là cách biến observability thành phương pháp chẩn đoán.

## 16. Dữ liệu thiếu, trễ và có “hiệu ứng người quan sát”

### 16.1. Một trace có thể “đúng nhưng chưa đủ”

Một trace thiếu span TLS không có nghĩa TLS không xảy ra: instrumentation có thể chỉ tạo span HTTP client. Một span có duration 0 ms có thể do measurement precision/bucket, không phải operation tức thời. Một missing client span có thể do sampling/SDK/export failure. Một tracing UI tự “repair” skew theo heuristic không thay thế dữ liệu offset chính thức.

### 16.2. Metrics có thể đổi scope giữa incident

Pod restart reset counter, rolling deploy tạo series labels mới, HPA scale thay phân bố traffic, một AZ bị dừng scrape làm dashboard “error rate giảm” dù lỗi thật tăng. Khi so before/after, kiểm:

- `up`/scrape health và `instance`/`pod` series coverage.
- Counter reset và metric ownership.
- Mẫu số requests, traffic shifting và label matching.
- Bucket/window sizes, histogram type, collection/export delay.
- Cấu hình dashboard có đang lấy `sum`, `avg` hay `histogram_quantile` đúng scope?

### 16.3. Capture có thể làm hệ thống chậm hoặc bị loss

Thu pcap trên host rất tải có thể gây CPU/storage overhead, buffer drops và ghi disk không kịp. Thêm verbose TLS/app logs cũng có thể tăng latency hoặc IO. Bản thân phép đo có thể ảnh hưởng hệ thống: **observer effect**. Giới hạn sampling, log volume, capture duration/size; ghi CPU/memory/disk và capture dropped counters nếu có. Với sự cố cực ngắn, chọn telemetry có sẵn thay vì bật capture toàn cluster.

### 16.4. Data retention và index delay

Log backend có thể nhận sau vài phút, trace tail sampler đợi đủ spans mới export, metrics remote write cũng có lag. Khi so live dashboard sau 10 giây, dữ liệu có thể chưa đến, không suy “không có sự kiện”. Ghi thời điểm truy vấn, ingestion lag và retention; nếu hệ thống archive theo thứ tự ingest time, cần query theo event timestamp thực.

### 16.5. Độ tin cậy của negative evidence

Không thấy packet/log/span chỉ trở thành bằng chứng phủ định **đủ mạnh** khi đã xác minh:

1. Đúng source/namespace/interface/provider.
2. Capture/query bao phủ đúng time window (kể cả clock skew).
3. Filter/query matching đúng IP family, port, protocol, trace/request identity.
4. Sampling, buffer loss, exporter/drop hoặc retention không loại mất event.
5. Điểm quan sát nằm trên đường đi thực (bao gồm proxy/NAT/sidecar).

Nếu một điều kiện chưa kiểm, ghi **unobserved/unknown** thay vì **did not occur**.

## 17. Dựng bảng event correlation có thể kiểm toán

### 17.1. Lược đồ trung gian đề xuất

Không hợp nhất mọi nguồn thành một chuỗi text rồi sort đơn giản. Tạo một bảng/record chuẩn hóa với **raw timestamp, normalized timestamp và metadata chứng cứ**, giữ liên kết tới artifact gốc.

| Field | Ý nghĩa |
| --- | --- |
| `source_type` | `log` / `metric` / `span` / `packet` |
| `source_identity` | host/pod/process/interface/provider/collector |
| `event_time_raw` | Nguyên văn timestamp và timezone từ source |
| `utc_time_estimate` | Timestamp đã chuẩn hóa bằng offset |
| `time_uncertainty_ms` | Sai số ước lượng của phép chuẩn hóa |
| `interval_start_utc` / `interval_end_utc` | Cho span/metric window/scrape interval |
| `trace_id` / `span_id` / `request_id` | Identifiers nếu có |
| `network_tuple` | 5-tuple tại **đúng observation point** |
| `mapping_ref` | LB/NAT/connection mapping dẫn chiếu |
| `event_kind` | DNS query, SYN, TLS handshake, 504, rate spike... |
| `event_detail` | Status/error/counter delta/seq/ACK đã khử bí mật |
| `artifact_ref` | Log record URI, trace ID, dashboard query, pcap frame number |
| `data_quality` | sampled, missing, capture loss, offset estimate source |
| `association_strength` | exact ID / tuple mapping / temporal correlation |

Không dùng `trace_id` hoặc raw source IP làm metric label để xây bảng này: đây là **bảng phân tích offline/incident**, không phải time-series cardinality model. Có thể tổng hợp theo authorized incident scope và bảo vệ artifact tương tự log bảo mật.

### 17.2. Quy trình chuẩn hóa mẫu

~~~text
for each observation:
    preserve raw record and source metadata
    parse event_time_raw with explicit timezone
    normalize = event_time_raw - offset_at_event_time
    uncertainty = timing/source/offset uncertainty
    if observation is metric:
        attach scrape/rate_window, NOT exact event timestamp
    if observation is span:
        attach start/end and sampling/instrumentation metadata
    if observation is packet:
        attach capture interface, tuple, caplen, packet ID/seq
    link requests by trace/request ID when validated
    link connections by 5-tuple + NAT/proxy mapping when validated
    keep unlinked evidence in its own row
    never turn temporal proximity into an exact request-ID link
~~~

Lưu cả **raw record** và **transformation metadata**. Khi sau này phát hiện offset sai hoặc NAT mapping thay đổi, có thể tái xử lý mà không mất dấu vết gốc.

### 17.3. Ví dụ hai log cùng request nhưng khác timestamp

~~~json
{
  "source_type": "log",
  "source_identity": "client-app-A",
  "event_time_raw": "2026-12-08T10:00:00.300+07:00",
  "offset_ms": 120,
  "utc_time_estimate": "2026-12-08T03:00:00.180Z",
  "time_uncertainty_ms": 8,
  "request_id": "ex-req-0042",
  "event_kind": "http_request_submitted",
  "association_strength": "request-id"
}
~~~

**Chú ý timezone:** cùng một thời điểm 10:00:00.180 +07 là 03:00:00.180 UTC. Tại đây raw time là **10:00:00.300 +07**, do đồng hồ app nhanh +120 ms nên event UTC đã hiệu chỉnh là **03:00:00.180Z**. Không được “trừ timezone hai lần” hoặc quên offset: đầu tiên parse timezone ra absolute instant, sau đó trừ measured clock offset.

### 17.4. Dùng time windows thay vì một điểm bất biến

Với một metric `rate(x[5m])` tại evaluation instant 03:05:00 UTC, ghi interval tương ứng 03:00:00..03:05:00 UTC, kể cả step/extrapolation semantics. Với span client 03:00:00.180..03:00:00.900, ghi interval và uncertainty ở các endpoint; với packet frame chỉ có one timestamp, ghi source clock và uncertainty.

Một dashboard plotting tool có thể dùng lại một field `timestamp` cho tất cả dữ liệu, nhưng báo cáo kỹ thuật phải nêu **event / interval / scrape / ingestion** để tránh kết luận sai.

### 17.5. Causality graph và timeline là hai thứ khác

~~~text
Temporal ordering:
    A (03:00:00.100) -> B (03:00:00.200)

Causal relationship:
    A -- request ID / traceparent / protocol dependency --> B

Correlation only:
    A -- happened nearby, no identity link --> B
~~~

Một graph mũi tên nên chỉ biểu diễn quan hệ có bằng chứng (parent span, queue message, TCP handshake, LB mapped request). Timeline sort chỉ cho biết trình tự quan sát sau hiệu chỉnh clock; không tự tạo quan hệ nhân quả. Giữa hosts có clock skew, thậm chí trình tự còn cần interval uncertainty.

## 18. Tám bài thực hành tổng hợp

Chỉ thực hiện trong lab, sandbox hoặc hệ thống được phân quyền. Mọi ví dụ dùng request giả định hoặc GET health endpoint an toàn, giới hạn thời gian/traffic, không phát sinh giao dịch thật. Với production, ưu tiên dữ liệu có sẵn và chỉ bổ sung capture theo approved incident process.

### Bài A — Xác định observation point và flow map

**Đầu vào:** topology client → CDN → LB → service mesh → app → DB; CDN terminate TLS, LB NAT upstream.

**Yêu cầu:**

1. Vẽ graph từng hop, gắn log/metric/trace/pcap có thể lấy ở điểm nào.
2. Đánh dấu TLS termination points và các ranh giới tạo TCP connection mới.
3. Liệt kê ít nhất ba tuple có thể khác nhau giữa client, LB upstream và backend.
4. Chỉ ra nguồn để ghép tuple qua full-proxy.

**Đáp án định hướng:** Phải dùng LB request ID/upstream mapping hoặc NAT state để ghép; không so 5-tuple client với backend bằng phép so bằng nhau.

### Bài B — Hiệu chỉnh bốn đồng hồ

**Đầu vào:** App +120±8 ms, PCAP −20±5 ms, LB +50±10 ms, backend +90±12 ms.

**Yêu cầu:** Chuyển 8 events tại phần 11 về UTC, lập bảng `event_time_raw`/`offset`/`utc_estimate`/`uncertainty`; tìm hai event có uncertainty intervals overlap; lý giải vì sao không thể tính one-way delay chính xác 5 ms từ app send vs LB accept.

**Đáp án định hướng:** App submit 10:00:00.300 → UTC 10:00:00.180; LB accepts 10:00:00.235 → UTC 10:00:00.185. Hai khoảng ±8/±10 ms overlap, không khẳng định thứ tự/one-way latency dựa riêng trên timestamps.

### Bài C — Đọc metrics mà không gán sai request

**Đầu vào:** Counter 5xx tăng từ 100 lên 107 giữa hai scrapes 15 giây; network retransmits node tăng; một trace lỗi sampled.

**Yêu cầu:**

1. Tính delta 5xx và average rate nếu không reset: **7 / 15 ≈ 0,467 request/s** trên khoảng mẫu, không khẳng định exact event times.
2. Viết PromQL `rate` cho error rate, `histogram_quantile` cho classic latency histogram, chọn labels đúng service/route.
3. Nêu vì sao không thể kết luận 7 errors cùng một trace hoặc do TCP retransmits.
4. Thiết kế exemplar/trace linkage thay vì thêm `trace_id` thành metric label.

**Đáp án định hướng:** Missing scrapes/resets và histogram type phải được kiểm; một trace chỉ là bằng chứng về một request/sample.

### Bài D — Ghép access log với distributed trace

**Đầu vào:** LB log có `request_id=ex-req-0042`; app logs/trace có cùng request ID và trace ID, nhưng child spans bị thiếu trên một backend.

**Yêu cầu:** Tìm đường identity, ghi missing sampling/instrumentation possibilities, xác định nguyên nhân có thể gây gap, đề xuất kiểm collector dropped-spans metrics. Không khẳng định backend không chạy chỉ vì thiếu span.

**Đáp án định hướng:** Access log/request identity mạnh hơn temporal proximity; thiếu span có thể do sampling, propagation, export lag, không đủ để xác định packet loss.

### Bài E — Packet capture ở hai phía NAT/LB

**Đầu vào:**

~~~text
client capture:
  192.0.2.10:53500 -> 198.51.100.20:443

LB upstream log:
  request_id=ex-req-0042
  upstream=203.0.113.30:8443
  local_ephemeral_port=42000

backend capture:
  203.0.113.10:42000 -> 203.0.113.30:8443
~~~

**Yêu cầu:** Giải thích tuple mapping, lập bảng client-side và upstream-side TCP connections, xác định nơi có thể quan sát SYN/SYN-ACK cho từng connection; không so TCP sequence across full-proxy như cùng flow.

**Đáp án định hướng:** Hai connections độc lập; LB log/correlation ID là bridge.

### Bài F — Phân biệt TCP retransmission và capture loss

**Đầu vào:** Một pcap có `tcp.analysis.retransmission`; tcpdump thống kê `packets dropped by kernel` tăng; client request timeout.

**Yêu cầu:** Đưa ra ít nhất bốn giải thích cạnh tranh (on-wire loss, retransmission due to ACK loss, reorder, capture loss/offload), chọn peer capture/adapter counters và log/trace để bác bỏ.

**Đáp án định hướng:** Capture kernel drop là mất dữ liệu **quan sát**, không tự là network packet loss. Wireshark TCP heuristics cần dữ liệu hai chiều và đúng capture point.

### Bài G — Root-cause analysis cho HTTP 504

Dùng bảng timeline ở phần 11:

1. Kiểm sự hợp lý của các offsets và UTC corrected times.
2. Xác định client→LB handshake hoàn tất trước HTTP 504.
3. Tính LB upstream wait khoảng **665 ms** từ 210 ms đến 875 ms; giải thích vì sao không nhất thiết là DB CPU 665 ms.
4. Dựng H1 backend queue/dependency vs H2 LB→backend transport issue.
5. Chọn hai nguồn bổ sung với khả năng **phân biệt** H1/H2 (backend queue/DB traces và LB/backend two-side capture).
6. Viết kết luận “confirmed/likely/not established”, không tuyên bố root cause khi thiếu peer evidence.

### Bài H — Viết báo cáo và bảo vệ dữ liệu

Từ một tình huống A–L, hoàn thiện mẫu ở mục 20. Yêu cầu có:

- Request identity và topology map.
- Ba trường thời gian: raw event, UTC normalized, uncertainty.
- Một counter/rate window và nhãn phạm vi thật sự.
- Một trace/span được gắn mức sampling.
- Một packet flow có capture point, 5-tuple và chất lượng capture.
- Hai giả thuyết cạnh tranh, phép thử bác bỏ và owner.
- Kế hoạch xóa/che dữ liệu nhạy cảm khỏi log/pcap.

**Tiêu chí chấm đạt:** Không gộp log ingest time với event time; không coi rate window là exact packet event; không gán encrypted HTTP requests vào pcap thiếu mapping; không tự đổi cấu hình khi chỉ có correlation.

## 19. Hai mươi lăm câu hỏi tự kiểm tra và đáp án

**Câu 1.** Log, metrics, traces và PCAP khác nhau ở loại câu hỏi nào?

**Đáp án:** Log mô tả sự kiện/code; metrics mô tả xu hướng/tỷ lệ/phân phối; traces mô tả đường request/operation durations; PCAP mô tả packets tại điểm thu. Mỗi loại có giới hạn scope và time precision riêng.

**Câu 2.** “Cùng thời điểm” có chứng minh “cùng nguyên nhân” không?

**Đáp án:** Không. Phải có cơ chế và request/tuple mapping hoặc bằng chứng độc lập; temporal correlation là một gợi ý.

**Câu 3.** `trace_id` có phải TCP connection ID không?

**Đáp án:** Không. Một trace có thể có nhiều requests, retries/connections; một HTTP/2 connection có thể mang nhiều traces/streams.

**Câu 4.** Vì sao một HTTP request có nhiều 5-tuples?

**Đáp án:** NAT, full-proxy/LB, sidecar hoặc TLS termination có thể tạo connection mới với source/destination IP/port khác.

**Câu 5.** `traceparent` có chứa gì?

**Đáp án:** W3C Trace Context header chứa version, trace ID, parent-id và trace flags; sampling flag không đảm bảo có full trace.

**Câu 6.** Khi nào pcap có thể đọc `traceparent` của HTTPS?

**Đáp án:** Bình thường không đọc được trong TLS ciphertext. Cần log/instrumentation tại TLS termination hoặc decryption đã được phép; không tự thu TLS secrets.

**Câu 7.** Wall clock khác monotonic clock thế nào?

**Đáp án:** Wall clock biểu diễn thời điểm lịch để ghép hosts nhưng có thể step/drift; monotonic dùng đo elapsed intervals, không so trực tiếp giữa hosts.

**Câu 8.** Clock host nhanh +120 ms, event ghi 10:00:00.300 thì UTC corrected (cùng múi giờ tham chiếu) là mấy giờ?

**Đáp án:** 10:00:00.180. Khi timestamp có +07 thì parse về UTC trước (03:00:00.300Z) rồi trừ 120 ms (03:00:00.180Z).

**Câu 9.** Hai events 00.180±8 ms và 00.185±10 ms có thứ tự chắc chắn không?

**Đáp án:** Không, uncertainty intervals overlap.

**Câu 10.** Vì sao không dùng log ingestion time thay event time?

**Đáp án:** Collector/queue/indexing có thể trễ và out of order; ingestion time nói lúc backend nhận record.

**Câu 11.** Metrics scrape mỗi 15 giây có thể biết packet nào drop lúc 10:00:00.875 không?

**Đáp án:** Không. Counter delta gắn khoảng; cần packet/correlated log/trace để gắn một flow.

**Câu 12.** `rate(counter[5m])` thể hiện gì?

**Đáp án:** Tốc độ tăng counter mỗi giây được ước tính trên window 5 phút, có xét resets; không phải timestamp từng sự kiện.

**Câu 13.** Có nên thêm `trace_id` vào metrics labels không?

**Đáp án:** Thường không vì cardinality và dữ liệu nhạy cảm. Dùng exemplars, logs và traces có ID phù hợp.

**Câu 14.** `histogram_quantile(0.95, ...)` đo gì?

**Đáp án:** Ước lượng p95 của distribution trong window/label scope và histogram schema cụ thể, không phải duration của một trace.

**Câu 15.** Missing span chứng minh request không đi qua service không?

**Đáp án:** Không. Có thể chưa instrument, bị sampling/drop/export delay, propagation broken hoặc retention.

**Câu 16.** Client capture thấy SYN nhưng server không có HTTP access log nghĩa là mạng drop không?

**Đáp án:** Không nhất thiết. Lỗi có thể ở return path, TLS trước HTTP, proxy, pool/backend logging; cần peer capture và logs.

**Câu 17.** Vì sao không suy one-way latency từ hai host timestamps không đồng bộ?

**Đáp án:** Hiệu thời gian chứa clock offset, drift và timestamping delays; không chỉ network transit.

**Câu 18.** Một `tcp.analysis.retransmission` có chứng minh lỗi mạng không?

**Đáp án:** Không tự đủ. Nó là Wireshark heuristic; có thể do packet/ACK loss, reorder, capture gaps và offload artifacts.

**Câu 19.** `packets dropped by kernel` của tcpdump có giống host NIC drop không?

**Đáp án:** Không. Đây là packet events bị rơi trong **capture pipeline** theo OS/driver semantics, không nhất thiết packet bị mất trên wire.

**Câu 20.** HTTP 504 từ LB có chứng minh backend trả 504 không?

**Đáp án:** Không. LB/proxy có thể tự tạo 504 khi upstream timeout; cần upstream/backend status logs.

**Câu 21.** Một TCP connection có thể phục vụ hai RPC gRPC đồng thời không?

**Đáp án:** Có, HTTP/2 multiplex nhiều streams trên cùng TCP connection. Pcap encrypted không gắn được retransmissions per RPC nếu thiếu mapping.

**Câu 22.** Trong QUIC, có nên tìm TCP sequence/retransmission cho UDP 443 không?

**Đáp án:** Không. QUIC dùng UDP và recovery riêng; phải xác minh protocol bằng endpoint logs/dissector/transport telemetry.

**Câu 23.** Nếu p95 HTTP tăng cùng TCP retransmit trên node, cần làm gì trước khi nói causal?

**Đáp án:** Khớp instance/route/time window, tìm request/connection mapping, phân tích PCAP flow và loại trừ traffic khác/trạng thái backend.

**Câu 24.** Thế nào là negative evidence có giá trị?

**Đáp án:** Phải chứng minh query/capture bao phủ đúng điểm, thời gian, filter, ID/tuple, sampling và không bị loss/retention; nếu không thấy nên nói `unobserved`.

**Câu 25.** Trong bài toán 504, client→LB TCP handshake tốt có loại trừ LB→backend transport issue không?

**Đáp án:** Không. Đó là hai network hops/connections khác nhau; cần LB upstream/server-side evidence và identity mapping.

## 20. Mẫu báo cáo kết hợp log, metrics, traces và packet

~~~text
INCIDENT:
  ID, chủ sở hữu, mức độ, affected users/services:
  Triệu chứng, error/status nguyên văn:
  Incident start/end theo UTC (uncertainty nếu có):
  Bối cảnh deployment/route/DNS/TLS/ACL changes:

REQUEST / NETWORK IDENTITY:
  Source pod/host/node/process/network namespace:
  URL scheme, hostname, port, route template, method:
  DNS answer và actual selected IP (A/AAAA):
  Trace ID, Span IDs, Request/Correlation ID, retry attempts:
  Client 5-tuple, LB client-side 5-tuple:
  Proxy/NAT mapping, LB upstream 5-tuple:
  TLS termination points, HTTP version, gRPC/QUIC nếu có:

TIME NORMALIZATION:
  Reference clock/source:
  Timezone convention: UTC
  Per source:
    source identity, clock sync state, measured offset:
    offset measurement time, uncertainty, known clock steps/drift:
  Raw event time vs normalized UTC:
  Logs event time / ingestion time:
  Metrics scrape interval, evaluation step, range window:
  Trace start/end, SDK/export time, sampling policy:
  PCAP timestamp source, interface and capture loss:

LOG EVIDENCE:
  Client exception/HTTP status/request ID:
  Edge/LB 5xx and upstream timings/request ID:
  Server receive/finish log and dependency logs:
  Sanitized raw lines/artifact refs; missing logs:

METRIC EVIDENCE:
  Exact metric names/labels and query:
  Counter/gauge/histogram type:
  Rate/window/step/scrape interval and missing/reset status:
  Numerator/denominator scopes for error rate:
  Observed trend, not per-request causal claim:

TRACE EVIDENCE:
  Trace/span IDs, parent/child/link relationship:
  Client/server spans, queue/connect/TLS/read/backend phases:
  Sampling decision and missing/incomplete spans:
  Request identity mapping and clock skew limitations:

PACKET EVIDENCE:
  Capture device/namespace/interface/hook and time:
  Filter, snaplen, packet count, dropped-by-capture count:
  Packet timestamps after clock correction:
  Client/server 5-tuples and NAT/proxy mapping:
  SYN/SYN-ACK/ACK/RST/seq/retransmission/ICMP evidence:
  Encrypted traffic limitation and PCAP artifact ref:

CORRELATION / HYPOTHESES:
  Timeline (events + intervals + uncertainties):
  Association strength: exact ID / mapping / temporal only
  H1 mechanism; supporting evidence; expected falsifier:
  H2 mechanism; supporting evidence; expected falsifier:
  Confirmed observations vs inferred mechanism vs unknowns:
  Decision and next controlled measurement:

SAFETY / HANDOFF:
  Owner, authorization, blast radius, rollback:
  Log/trace/pcap redaction and retention:
  Artifacts ACL, approved access method:
  Follow-up verification and incident closure criteria:
~~~

### 20.1. Viết kết luận đúng mức độ chắc chắn

**Quan sát trực tiếp:**

> Pcap tại phía client ghi SYN/SYN-ACK cùng TCP connection trong cửa sổ 03:00:00.040–03:00:00.090 UTC hiệu chỉnh. Client log và LB log có request ID trùng nhau; LB báo 504 khi upstream attempt quá thời hạn đã cấu hình.

**Giả thuyết đang kiểm:**

> Backend dependency wait có tương quan và kéo dài đến sau thời điểm LB timeout; cần kiểm server-side operation details cùng capture phía LB→backend trước khi quy nguyên nhân cho database hoặc network.

**Không nên viết:**

> Có TCP retransmission trên node và p95 tăng, chắc chắn mạng là nguyên nhân.

### 20.2. Checklist kỹ thuật trước khi bàn giao

- [ ] Ghi **đúng triệu chứng, phạm vi, endpoint và request/trace ID**.
- [ ] Sơ đồ luồng chỉ rõ DNS, proxy, NAT, ingress, backend, TLS termination.
- [ ] Tất cả timestamp trình bày theo UTC, giữ raw timestamp và timezone.
- [ ] Clock offset và uncertainty được đo/ước lượng; không tự nhận precision hơn dữ liệu.
- [ ] Log event time không bị nhầm với ingestion/indexing time.
- [ ] Metrics có đúng labels, scrape/rate window, reset và missing-sample context.
- [ ] Histogram p95/p99 không bị lấy trung bình sai giữa series.
- [ ] Traces có trạng thái sampling, parent/child/link và missing-span caveat.
- [ ] Pcap có interface, namespace, tuple, timestamp source, snaplen, loss counters.
- [ ] LB/NAT/proxy tuple mapping được chứng minh hoặc đánh dấu unknown.
- [ ] Không gán packet trong HTTP/2/TLS encrypted stream cho một request nếu thiếu mapping.
- [ ] Có hai giả thuyết cạnh tranh, cơ chế và phép thử có thể bác bỏ.
- [ ] Negative evidence được kiểm filter/time/source/sampling/retention.
- [ ] Không thay DNS/firewall/timeout/route/MTU khi chưa có bằng chứng và owner.
- [ ] Log/trace/pcap đã che secrets/PII, giới hạn truy cập và retention.

## 21. Những sai lầm phổ biến khi ghép dữ liệu quan sát

1. **Chỉ sort timestamps nguyên bản của các máy khác nhau.** Bỏ qua timezone, offset và drift.
2. **Tin rằng đồng hồ “synchronized” đồng nghĩa sai số bằng 0.** Phải ghi offset và uncertainty.
3. **Dùng ingest time để suy event order.** Buffered logging/collector queue có thể đảo thứ tự.
4. **Coi một điểm của `rate(...[5m])` là một sự kiện ngay đúng điểm đó.** Rate gắn khoảng.
5. **Lấy p95 các instances rồi lấy trung bình gọi là global p95.** Percentile không cộng tuyến tính.
6. **Gắn `trace_id`/`request_id` thành metrics labels.** Làm nổ cardinality.
7. **Không kiểm missing scrapes, resets, deploys.** Thay đổi series có thể che lỗi.
8. **Thấy trace thiếu span rồi kết luận service chưa nhận request.** Có thể bị sampling/export loss.
9. **Tin span duration bằng thời gian packet transit.** Span đo operation/wait theo instrumentation.
10. **Cộng thời gian các child spans chồng nhau thành tổng response time.** Double count.
11. **Xem traceparent là danh tính người dùng đáng tin.** Trace context ở trust boundary phải kiểm.
12. **Bỏ qua asynchronous queue hoặc retries.** Quan hệ causal không nhất thiết tuần tự theo timestamp.
13. **Coi `trace_id` là TCP connection ID.** Một trace có thể nhiều connections và một connection có nhiều traces.
14. **Coi cùng hostname là cùng IP.** DNS, IPv4/IPv6, proxy resolution, CDN và TTL đổi theo thời gian.
15. **So client 5-tuple với backend 5-tuple qua full-proxy.** Chúng có thể khác hoàn toàn.
16. **Gắn mọi retransmission trên shared HTTP/2 connection cho một stream.** Không có per-stream mapping.
17. **Dùng TCP filters cho HTTP/3/QUIC chạy UDP.** Bỏ sót protocol thực.
18. **Giải thích TLS trust error chỉ bằng pcap.** JSSE/truststore/server TLS logs quyết định.
19. **Coi không thấy HTTP access log là packet chưa tới host.** TLS/ingress fail trước handler hoặc log bị thiếu.
20. **Coi `tcp.analysis.retransmission` là kết luận wire loss.** Heuristic phụ thuộc completeness.
21. **Coi tcpdump kernel drop là physical network drop.** Chỉ là capture pipeline counter.
22. **Nhìn packet “bad checksum” ở capture trước NIC rồi kết luận NIC lỗi.** Có thể checksum offload.
23. **Coi capture từ `any` thấy mọi network namespace/hop.** Không đúng trên VM/container và nhiều hooks.
24. **Dùng client→LB capture để bác bỏ mọi LB→backend transport issues.** Đây là connections khác.
25. **Tăng log/trace sampling/capture vô giới hạn để “đủ bằng chứng”.** Tạo overhead, log flood và lộ dữ liệu.
26. **Bỏ qua clock uncertainty khi hai sự kiện chênh 2 ms.** Không thể xác định thứ tự nếu sai số lớn hơn.
27. **Không lưu raw evidence và phương pháp correction.** Sau khi phát hiện offset sai sẽ không tái tạo được.
28. **Không ghi labels/method/route/instance trong metric queries.** Dễ trộn scope rồi quy nguyên nhân sai.
29. **Vì packet capture encrypted nên suy “không có request”.** Cần client/server trace và termination logs.
30. **Tuyên bố root cause từ correlation không có phép thử bác bỏ.** Làm thay đổi cấu hình theo cảm tính.

## 22. Tổng kết: bốn nguồn, một timeline, nhiều mức độ tin cậy

Một quy trình điều tra network incident vững chắc **không chọn log, metric, trace hay packet capture làm “sự thật duy nhất”**. Ta dùng:

- **Logs** để hiểu exception, response code và request IDs tại đúng thành phần.
- **Metrics** để biết phạm vi/tần suất/xu hướng, với scrape intervals và label scopes xác định.
- **Traces** để hiểu request flow, operation durations và những chỗ chờ, đồng thời thừa nhận sampling/missing instrumentation.
- **PCAP** để kiểm SYN/ACK/RST, DNS, ICMP, retransmissions và network tuple tại **điểm thu cụ thể**, không tự suy HTTP semantics qua TLS ciphertext.

Trước khi ghép, hãy chuẩn hóa event times về UTC, đo/ước lượng clock offset và uncertainty; giữ nguyên raw timestamps. Sau đó liên kết bằng request/trace ID, 5-tuple và mapping qua proxy/NAT, lưu những chỗ chỉ có temporal correlation dưới nhãn **chưa xác minh**. Chỉ khi logs, metrics, traces và packet data cùng chỉ về một ranh giới lỗi **với identity/time/scope phù hợp**, ta mới nâng giả thuyết lên kết luận chắc chắn.

**Thước đo thành công của bài:** người học viết được một timeline kiểm toán được, chỉ ra điều quan sát được và điều chưa biết, đặt hai giả thuyết có phép thử bác bỏ, rồi đề xuất bước đo tiếp theo an toàn thay vì thay đổi cấu hình mạng theo phỏng đoán.
