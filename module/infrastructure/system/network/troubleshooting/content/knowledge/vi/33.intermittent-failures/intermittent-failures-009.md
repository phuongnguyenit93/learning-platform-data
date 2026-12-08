# Phân biệt tương quan theo thời gian với nguyên nhân đã được kiểm chứng

## 1. Tình huống mở đầu: deploy lúc 10:05, lỗi mạng tăng lúc 10:06

Một dịch vụ `billing-api` gọi `payment-gateway` qua HTTPS. Trong khoảng 10:06–10:16 UTC, tỷ lệ timeout tăng từ 0,2% lên 4%. Sổ thay đổi ghi có deploy lúc 10:05. Bảng giám sát cũng cho biết autoscaler tăng số Pod lúc 10:06; dịch vụ đối tác thông báo có tình trạng quá tải lúc 10:07; tại node nguồn, TCP retransmissions tăng từ 10:06.

Một người kết luận: **“Deploy lúc 10:05 gây lỗi mạng; rollback ngay chắc chắn sửa được.”** Đây là kết luận chưa đủ chứng cứ. Deploy có thể gây connection fan-out hoặc bug, nhưng còn các khả năng:

- **Tải tăng** làm HPA scale-out, tăng concurrent connections và cũng làm đối tác quá tải. Deploy chỉ cùng giờ.
- **Route/NAT/conntrack** ở một zone gặp vấn đề khiến timeout; deploy và autoscale là hậu quả của tải hoặc sự kiện độc lập.
- **HTTP 429/503** từ đối tác dẫn đến retry storm, từ đó tăng TCP connections và retrans; số retrans tăng là **hệ quả**, không nhất thiết nguyên nhân đầu.
- **Thay đổi certificate hoặc DNS** tác động một phần khách hàng; các request khác vẫn khỏe.
- **Telemetry delay/clock skew** làm thứ tự sự kiện trên dashboard không phản ánh thứ tự thực.

Muốn phân biệt, phải chuyển “cùng xuất hiện” thành **giả thuyết có cơ chế, bằng chứng đúng luồng và phép thử bác bỏ**.

~~~text
Ví dụ minh họa (không phải số liệu production):
09:50–10:04  Total checkout calls=20,000, timeout=40 (0.20%)
10:05        Deploy billing-api v2.8.1 -> v2.8.2 bắt đầu
10:06        HPA 10 -> 24 replicas; connect attempts/s tăng 4 lần
10:06–10:16  Total calls=25,000, timeout=1,000 (4.00%)
10:07        Remote gateway báo overload và HTTP 429
10:08        NAT allocation failures tăng ở zone-b, zone-a không tăng
10:12        Canary 2 Pods bị giới hạn retry/fan-out; errors giảm tại canary
10:16        Rollback 50% Pods, nhưng traffic tổng cũng giảm 45%
~~~

**Chưa được kết luận** rằng rollback gây giảm lỗi khi **tải cũng giảm** cùng lúc. Cần so các cohort/zone/tải và kiểm đường nhân quả: deploy → thay đổi call rate/connection behavior → NAT/remote saturation → xác suất timeout. Nếu cơ chế không phù hợp packet traces, giả thuyết phải được hạ mức tin cậy.

Bài thuộc chương **Lỗi gián đoạn** của module **NETWORK_TROUBLESHOOTING**, rèn quy trình chẩn đoán từ triệu chứng/phạm vi ảnh hưởng qua DNS, IP, routing, TCP, TLS, HTTP bằng công cụ đo đạc, gói tin và logs. Trọng tâm: **đừng thay cấu hình chỉ vì hai đường biểu đồ đi cùng nhau**.

### Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Phân biệt **tương quan theo thời gian, thứ tự trước–sau, mối liên hệ cơ chế và quan hệ nhân quả được kiểm chứng**.
2. Đọc timeline với **event-time, wall-clock offset, log ingestion lag, histogram buckets, sampling, retries và aggregation**.
3. Chọn **baseline, cohort bị ảnh hưởng/đối chứng**, chuẩn hóa tỷ lệ lỗi và loại các nhiễu do traffic, route, region, version, proxy hoặc client.
4. Thiết lập giả thuyết DNS/IP/routing/TCP/TLS/HTTP có **dấu hiệu dự đoán, dấu hiệu bác bỏ và tầng cần đo**.
5. Ghép **traces, metrics, application/proxy/firewall/DNS logs, socket states và packet captures** theo source/destination/5-tuple/UTC time.
6. Dùng quan sát độc lập, thử nghiệm có kiểm soát và canary/rollback để phân biệt **nguyên nhân gốc, cơ chế trung gian, hậu quả và yếu tố cùng gây ra**.
7. Viết RCA với mức chắc chắn **OBSERVED/LIKELY/VERIFIED/UNKNOWN** và hành động an toàn tương ứng.

> **Phạm vi và an toàn:** Các dải IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` là địa chỉ tài liệu. Lệnh đọc bên dưới chỉ dùng tại host/Pod được cấp quyền. Không chủ động drop packets, tắt TLS/NetworkPolicy, reset route, flush conntrack, restart toàn bộ gateway hoặc thử tải không giới hạn để “chứng minh nguyên nhân”. Trước canary/rollback phải có owner, approval, phạm vi và kế hoạch phục hồi; logs/pcap có thể chứa dữ liệu nhạy cảm cần được bảo vệ.

## 2. Bốn mức phát biểu: đồng thời, đi trước, giải thích được, chứng minh được

### 2.1. Tương quan theo thời gian

Hai số liệu thay đổi trong cùng cửa sổ:

~~~text
X = deployment events per minute
Y = HTTP timeout rate per minute

10:05: X rises, 10:06: Y rises
~~~

Đây là **temporal association**. Có thể hữu ích để mở hướng điều tra, nhưng không chứng minh X gây Y vì **concurrent load, third-party incident, shared route, sampling lag** có thể ảnh hưởng cả hai.

### 2.2. X xảy ra trước Y là điều kiện cần của nhân quả, chưa phải điều kiện đủ

Nếu nguyên nhân X gây kết quả Y, X thường phải xảy ra **trước** Y hoặc có phần tác động trước, xét đúng temporal model. Nhưng nhiều sự kiện trước Y không gây Y: hệ thống có deploy, backup, rotate cert, change DNS, autoscale mỗi ngày. **Post hoc ergo propter hoc** là sai lầm “sau sự kiện A nên do A”.

Cũng phải kiểm timestamp chính xác: alert fire sau Y, log đến collector sau Y dù event thực trước; transaction timeout bắt đầu trước timestamp ghi exception.

### 2.3. Cơ chế kỹ thuật hợp lý

Một tuyên bố tốt có chuỗi cơ chế có thể quan sát:

~~~text
Client library upgrade
  -> stops reusing HTTP/2 connections
  -> connection attempts/s spikes
  -> NAT source-port allocation failures for hot destination
  -> some new TCP SYN cannot leave egress
  -> connect timeouts in affected zone
~~~

Đây mới là **hypothesis mechanism**, không tự là sự thật. Mỗi mũi tên cần kiểm: app connection reuse metrics; conntrack/NAT counters; pre/post NAT capture; trace của request; server-side missing SYN với capture coverage.

### 2.4. Kết luận được kiểm chứng

Kết luận đáng tin khi có sự phối hợp:

- **Điều kiện trước–sau hợp lý**, clocks/time windows chính xác;
- **Khác biệt theo exposure:** Pods/version/zone thực sự đi qua thành phần nghi vấn mới bị lỗi;
- **Tầng lỗi đúng dự đoán:** SYN retrans khi nghi TCP path, SSL alert khi nghi TLS, backend lock wait khi nghi server;
- **Dữ liệu từ nhiều điểm độc lập** xác định ranh giới đầu tiên thất bại;
- **Bác bỏ các giả thuyết cạnh tranh** bằng control hoặc evidence;
- **Canary/rollback/change có kiểm soát**, nếu an toàn và phù hợp, cho kết quả nhất quán dưới tải tương đương;
- **Tính tái lập/phạm vi:** lỗi xuất hiện/mất đi theo điều kiện dự đoán, không chỉ một request.

**Không phải mọi sự cố đều có thể thực nghiệm**: mạng WAN, đối tác SaaS và lịch sử sự cố thường không cho lặp lại an toàn. Trong trường hợp ấy, kết luận **LIKELY với bằng chứng nêu rõ** tốt hơn tự tuyên bố VERIFIED.

## 3. Hình tư duy nhân quả: common cause, confounder, mediator và reverse causation

### 3.1. Bốn đồ thị có ý nghĩa khác nhau

~~~mermaid
flowchart TB
  subgraph S1["Giả thuyết nhân quả trực tiếp"]
    A["Library change"] --> B["New connections/s"] --> C["NAT allocation failures"] --> D["Connect timeout"]
  end
  subgraph S2["Common cause"]
    E["Traffic spike"] --> F["HPA scale-up"]
    E --> G["Upstream latency/errors"]
  end
  subgraph S3["Reverse direction"]
    H["Backend timeout"] --> I["Retry storm"]
    I --> J["NAT connection pressure"]
  end
~~~

- **Common cause:** tải tăng đồng thời gây HPA scale-out và upstream overload. Hai biểu đồ đi cùng nhau nhưng HPA không nhất thiết gây overload.
- **Confounder (yếu tố nhiễu):** một biến liên quan vừa mức exposure vừa outcome, ví dụ zone-b nhận nhiều request loại nặng hơn và tình cờ nhiều Pods phiên bản mới hơn.
- **Mediator (biến trung gian):** khi deploy thực sự làm giảm connection reuse, `new_connection_rate` là mắt xích giữa deploy và NAT pressure; kiểm nó giúp xác nhận cơ chế.
- **Reverse causation:** timeout làm retry tăng; số connections tăng **sau lỗi** chứ không nhất thiết là tác nhân đầu.

### 3.2. Một counter tăng có thể là hậu quả của lỗi

Ví dụ `TcpRetransSegs` tăng cùng HTTP 504. Nó có thể là:
1. **Nguyên nhân:** loss/retrans khiến response chậm và 504;
2. **Hậu quả:** retry/concurrency tăng, nhiều connections phải retrans khi backend đã quá tải;
3. **Cùng chịu một nguyên nhân:** packet drops tại NIC queue do saturation gây cả hai;
4. **Không liên quan flow:** counter tổng trên node thuộc ứng dụng khác.

Cần **TCP 5-tuple của request lỗi, ACK/SYN timing, proxy/server logs** để phân biệt. Không suy từ counter tổng/host là drop của đúng payment flow.

### 3.3. Một tín hiệu có thể là collider

Nếu chỉ chọn các requests **đã timeout**, việc so “lỗi có retry” và “lỗi không retry” có thể tạo thiên lệch vì cả backend slow và network loss đều có thể khiến request lọt vào nhóm timeout. Cần xét **toàn bộ eligible attempts/requests** và chọn success controls; không chỉ phân tích một tập lỗi được sampling theo outcome.

### 3.4. Chuỗi nguyên nhân phải có thứ tự kỹ thuật

Một root cause “DNS chậm” khó giải thích `SocketRead timed out` trên TCP socket **đã reuse**, trừ khi có request phụ hoặc application DNS phát sinh ở pha khác. Nếu TCP handshake hoàn tất trước khi cert verify fail, một lỗi TLS trust rõ ràng không được quy cho SYN timeout. Nếu HTTP 429 đã tới client, vấn đề của request đó **không thể chỉ là packet không đến server ở mọi chặng**.

## 4. Độ tin cậy chứng cứ: từ gợi ý đến nguyên nhân đã được kiểm chứng

| Cấp độ | Cách viết đúng | Ví dụ |
| --- | --- | --- |
| **OBSERVED** | Mô tả điều đã đo, không gán nguyên nhân | “Zone-b có 120 connect timeouts trong 5 phút.” |
| **CORRELATED** | Hai sự kiện cùng biến đổi trong cửa sổ | “Timeout tăng sau rollout trong 1 phút.” |
| **SUPPORTED/LIKELY** | Cơ chế có evidence, còn thiếu mắt xích hoặc control | “SYN retries trên source và ACL DENY cùng flow ủng hộ policy block.” |
| **VERIFIED** | Có chứng cứ ranh giới, mapping, loại đối chứng hợp lý; canary nhất quán nếu có | “Policy chặn đúng 5-tuple; đổi rule canary khôi phục new connect cùng nguồn/đích.” |
| **UNKNOWN** | Thiếu dữ liệu phân biệt, chưa khẳng định | “Trace timeout nhưng không biết socket reused/new, chưa có flow mapping.” |

**VERIFIED không có nghĩa bất biến vĩnh viễn**. Một RCA có thể xác nhận lỗi của nhóm requests trong đúng window, chưa giải thích được mọi lỗi ở mọi region/client. Ghi rõ **scope of claim**.

### 4.1. Evidence ladder cho sự cố mạng

~~~mermaid
flowchart LR
  A["Same timestamp"] --> B["Reproducible association"]
  B --> C["Mechanism and correct source/path"]
  C --> D["Two-sided capture / policy / backend evidence"]
  D --> E["Controlled change and consistent counterfactual"]
~~~

Các bậc không phải thứ tự tuyệt đối của mọi incident. Có thể xác minh drop chỉ từ packet captures ở hai phía, firewall matched rule/counters mà chưa thử canary vì thay policy nguy hiểm. Ngược lại một rollback phục hồi nhanh **không tự xác minh chính xác mechanism** nếu rollback cùng lúc làm mới DNS, TCP pools, route, process và tải.

### 4.2. Nguồn độc lập quan trọng hơn số lượng dashboard

Ba dashboards cùng lấy một bộ log `nginx error.log` là **một nguồn evidence được trình bày ba cách**, không thành ba chứng cứ độc lập. Dữ liệu độc lập nên đến từ **client trace/OS socket**, **network policy/packet capture**, **proxy upstream logs** và **server request processing** khi cần.

### 4.3. Phép bác bỏ khiến giả thuyết có giá trị

Mỗi giả thuyết phải ghi:

~~~text
H1 (specific):
  Route table changed, causing SYN-ACK return packets to be dropped.
Predict:
  Server receives SYN, emits SYN-ACK;
  client never receives SYN-ACK on affected subnet;
  routing/policy logs show return next-hop/deny.
Falsify:
  client receives SYN-ACK and completes TCP handshake for failing flow;
  request later fails in TLS or HTTP processing.
Known gap:
  no server capture yet; confidence LIKELY, not VERIFIED.
~~~

Một giả thuyết “mạng chập chờn” không có flow, thời gian, ranh giới và điều kiện bác bỏ **không hữu ích cho điều tra**.

## 5. Timeline chuẩn: event time không phải thời điểm log được nhìn thấy

### 5.1. Ít nhất sáu loại thời gian

| Timestamp | Đại diện | Cạm bẫy |
| --- | --- | --- |
| Application event time | Lúc code ghi sự kiện/error | Timeout ghi khi **hết hạn**, không phải lúc bắt đầu nguyên nhân |
| Trace span start/end | Thời điểm operation theo SDK | Span có thể bao queue/async; clock source/offset khác |
| Packet capture timestamp | Lúc capture hook thấy packet | Chưa chắc wire event/clock hardware; capture buffering |
| Firewall/flow record interval | Cửa sổ aggregate flow | Có thể là start/end/sampling bucket, không phải packet instant |
| Collection/ingest time | Khi collector/storage nhận log | Network/exporter queue lag, batching, backpressure |
| Dashboard/alert time | Khi rule evaluate/fire | Có lookback, evaluation interval, pending period và delay |

Ví dụ “firewall deny log hiển thị lúc 10:08” có thể là **packet bị deny từ 10:06 và log tới collector muộn**, nên không dùng lúc ingest để kết luận deny xảy ra sau timeout.

### 5.2. Đồng bộ UTC và chất lượng đồng hồ

Luôn ghi UTC time window và offset/uncertainty. Client node nhanh +120 ms, server node chậm -80 ms có thể tạo **thứ tự quan sát sai 200 ms** giữa hai hosts. Không tính **one-way network latency** chỉ bằng `server_received_wallclock - client_sent_wallclock` nếu clocks chưa được đồng bộ đủ. Có thể dùng per-host monotonic durations, request IDs và TCP RTT/packet capture trên cùng thiết bị để bổ sung.

~~~bash
# Lệnh read-only, khi được cấp quyền trên Linux
date -u '+%Y-%m-%dT%H:%M:%SZ'
timedatectl status
chronyc tracking   # nếu chrony có cài và cho phép

# Đọc timestamp của log mà không đổi đồng hồ
journalctl -u app-service --since '2026-12-07 10:00:00 UTC' \
  --until '2026-12-07 10:20:00 UTC' --no-pager
~~~

`journalctl -u` có thể cần tên service đúng và quyền đọc; `timedatectl` báo “synchronized” không bảo đảm độ chính xác từng mili giây. Windows có thể dùng `Get-Date -AsUTC` trong PowerShell bản mới hoặc `(Get-Date).ToUniversalTime()` trong Windows PowerShell 5.1, và `w32tm /query /status`. Không yêu cầu đồng bộ lại đồng hồ ngay trong giai đoạn thu thập.

### 5.3. Độ phân giải biểu đồ phải phù hợp hiện tượng

Một bucket 5 phút có thể che spike 8 giây; ngược lại series 1 giây có thể rất noisy khi traffic thấp. Với counter cần **rate/delta theo window**, với histograms cần sample count/bucket definition, với logs cần sự kiện thực chứ không dùng ingest time.

~~~text
Raw incident:
  10:05:02–10:05:10   connect errors spike for 8 seconds
Dashboard 5-minute average:
  error rate looks almost normal
Alert fires:
  10:10 due to lookback/evaluation period
~~~

Không kết luận “alert xảy ra 5 phút sau nên alert gây lỗi”; alert là **phản ứng sau sự kiện**.

### 5.4. Cửa sổ trước/sau phải có baseline đúng

Chọn ít nhất:
- **Trước incident** tương đương giờ/tải/workload để làm baseline;
- **Window bắt đầu**: earliest evidence of failure và changes;
- **Window ảnh hưởng** có enough samples;
- **Window sau remediation** giữ traffic/source/destination comparability.

Nếu một window có 100 requests, 5 errors (5%), window sau có 10 requests, 0 errors (0%), **chưa đủ chứng minh fix** vì sample size nhỏ. Nếu traffic tự giảm 90%, lỗi giảm cũng có thể là load relief.


## 6. Định lượng lỗi gián đoạn: denominator, tỷ lệ và cấu trúc traffic

### 6.1. Không so số lỗi tuyệt đối khi traffic thay đổi

Nếu thời điểm A có 30 errors trên 1.000 requests và B có 45 errors trên 10.000 requests:

\[
p_A = 30/1000 = 3\%,\qquad p_B=45/10000=0.45\%
\]

Số errors tăng 50%, nhưng **error rate giảm mạnh**. Khi báo “lỗi tăng” cần ghi cả eligible request count, error definition, source/route/tenant/zone, loại request, retries và time window. Đặc biệt **HTTP request errors** khác **TCP connection errors**: một HTTP/2 connection chở nhiều requests; retries có thể tạo nhiều outbound attempts cho một user request.

### 6.2. Tách ba mẫu số quan trọng

| Chỉ số | Tử số | Mẫu số | Phản ánh |
| --- | --- | --- | --- |
| End-user request error rate | Requests có outcome lỗi theo contract | Eligible logical user requests | SLO/user impact |
| Outbound HTTP attempt error rate | Failed attempts kể cả retries | Tất cả outbound attempts | Downstream/retry pressure |
| New TCP connection failure rate | Failed connect attempts | Attempts mở TCP mới | DNS/connect/path/port pressure |
| Packet loss estimate | Lost/unacknowledged packets theo method | Packets sent/observed tương ứng | Transport-path hint, không là HTTP errors |
| DNS failure rate | Resolver lookup failures | Resolver queries | Resolver/answer path, có cache nuance |
| TLS handshake failure rate | Failed handshake attempts | TLS handshake attempts | Identity/transport, không là toàn request rate |

**Một logical request có thể có ba attempts**, mỗi attempt có thể dùng một socket cũ hoặc mới. Nếu cả 3 failed nhưng user chỉ thấy 1 error, 3 attempt errors không phải 3 user errors.

### 6.3. Histogram p95/p99 không cho biết số người dùng bị lỗi

p99 latency tăng có thể do 1% requests chậm hơn hoặc do traffic mix thay đổi. Ở tải thấp, p99 từ ít samples dao động mạnh; histograms sampling/bucket definitions có sai số. Khi so phải kiểm:
- Số observations, count per bucket và hệ tính quantile;
- p50/p95/p99 cùng **request class**/route/payload;
- HTTP2/gRPC streaming vs unary;
- Retries, client cancellation, timeouts có được ghi là latency samples không;
- Exporter/collector drops và skew của instance/zone.

Không lấy khoảng p99 của 2 Pod rồi tính arithmetic mean để gọi p99 toàn fleet; quantile không cộng tuyến tính như trung bình.

### 6.4. Simpson's paradox: tổng giảm nhưng mọi nhóm đều xấu hơn

Ví dụ minh họa hai nhóm request, `small` và `large`:

| Giai đoạn | Small requests | Small errors | Large requests | Large errors | Tổng errors |
| --- | ---: | ---: | ---: | ---: | ---: |
| Trước | 100 | 1 (1%) | 900 | 90 (10%) | 91/1000 = 9,1% |
| Sau | 900 | 18 (2%) | 100 | 15 (15%) | 33/1000 = 3,3% |

**Trong mỗi nhóm, error rate đều xấu hơn** (small 1→2%, large 10→15%), nhưng tổng **giảm** do traffic mix chuyển sang small requests. Nếu một deploy trùng với thay đổi traffic mix, dùng tổng rate để kết luận deploy cải thiện có thể sai. Phải stratify theo route, payload, zone và client cohorts.

### 6.5. Low-volume và uncertainty

Nếu trong 30 requests có 0 lỗi, **không thể kết luận xác suất lỗi là 0 tuyệt đối**. Với giả định Bernoulli độc lập và mẫu ngẫu nhiên, quy tắc xấp xỉ “rule of three” nói upper 95% bound khoảng \(3/n\), tức ~10% khi \(n=30\). Đây là **ước lượng thống kê đơn giản**, không phù hợp nguyên xi với bursts/correlated requests. Trong intermittent incidents, samples có thể **cluster** theo minute/connection/Pod, nên effective sample size thấp hơn raw request count.

### 6.6. Sampling traces không thay thế request metrics

Nếu tail sampler giữ gần hết error traces nhưng chỉ một phần nhỏ success traces, tỷ lệ errors trong trace backend sẽ **cao hơn thực**. Lấy error rate từ metrics có denominator rõ, còn traces để chọn cụ thể request lỗi và control. Nếu metric ingestion/drop không chắc, ghi missing data, không suy missing = zero.

## 7. Chọn nhóm đối chứng và “phản thực tế” phù hợp

### 7.1. Nhóm có exposure và nhóm không exposure

Trong cùng thời gian có thể có:

~~~text
Zone-b:
  VPN egress route changed 10:05, 5% connect timeout
Zone-a:
  Route unchanged, 0.1% connect timeout

App versions:
  v2.8.2 deployed in zone-b first
  v2.8.1 remains mostly in zone-a
~~~

Ở đây **route change và app version confounded**: không thể quy root cause cho route hay deploy từ hai đường biểu đồ. Cần tìm **version v2.8.2 ở zone-a** hoặc **v2.8.1 ở zone-b** nếu có, so actual backend/path/traffic, hoặc lấy packet/counter evidence tách riêng.

### 7.2. Control tốt cần tương đồng theo cơ chế

Một control nên giống:
- Same request path/method, payload class, user cohort nếu được phép;
- Same source Pod/zone/node/proxy/route hoặc chỉ thay **biến đang kiểm**;
- Same destination FQDN và actual target IP/port/protocol;
- Same time window, business traffic/concurrency;
- Same app/client version khi đang kiểm network;
- Similar connection reused/new status khi nghi TCP connect.

**Health check nhỏ từ laptop** không phải control tốt cho gRPC streaming lớn từ production Pod qua IPsec.

### 7.3. Negative controls giúp phát hiện nhiễu

- Nếu nghi DNS cache: requests dùng **IP cố định sau resolver** (trên đường kiểm soát được) có thể là negative control; nhưng Host/SNI/route phải được giữ đúng.
- Nếu nghi route tới một prefix: traffic tới destination **khác prefix** nhưng cùng source node có thể giúp xem node-wide CPU/conntrack vs route-specific error.
- Nếu nghi phiên bản app: cùng version nhưng khác zone, hoặc cùng zone nhưng version cũ, giúp tách deploy khỏi zone.
- Nếu nghi TLS cert: HTTP plaintext test nội bộ có thể cho biết TCP path, **không thay thế** HTTPS security test, và chỉ làm nếu policy cho phép.
- Nếu nghi packet-size/PMTU: small vs large **cùng protocol/path/route**; ICMP lớn một mình không tương đương TCP data.

### 7.4. Phản thực tế không trực tiếp quan sát được

Câu “nếu không deploy thì lỗi có xảy ra không?” là câu hỏi **counterfactual**. Ta không thể chạy cùng production system **vừa deploy vừa không deploy** trong cùng trạng thái. Có thể ước lượng bằng nhóm canary/control hoặc rollback có kiểm soát, nhưng vẫn tồn tại giới hạn do traffic mix, path selection, caching, warm-up và retries. Kết luận phải cân đối với chất lượng control.

### 7.5. Tránh survivor bias

Nếu chỉ xem trace requests đã thành công sau rollback, sẽ bỏ qua requests không được sample, client đã timeout/cancel hoặc request không tới server. Cần đếm **eligible logical requests từ điểm ingress gần user**, không chỉ server-side successes; otherwise denominator thay đổi khi lỗi xảy ra trước server log.

## 8. Chuyển correlation thành thử nghiệm dự đoán có thể bác bỏ

### 8.1. Mẫu bảng giả thuyết H1/H2/H3

| Giả thuyết | Nếu đúng sẽ thấy | Điều bác bỏ | Nguồn đo |
| --- | --- | --- | --- |
| H1: DNS stale IP sau deploy | Failing clients chọn old IP, connects fail; healthy chọn new IP | Failed request đã chọn IP hợp lệ và TCP bắt tay thành công | JVM resolver events, selected A/AAAA, SYN |
| H2: NAT port pool exhaustion | Port allocation failures tăng với affected translated flows; no SYN remote | Failing new flow có NAT mapping và server nhận SYN/SYN-ACK | NAT counters, conntrack, two-sided captures |
| H3: Backend processing timeout | TCP/TLS/HTTP request tới server; SQL/queue wait kéo dài | Server không nhận request; source TCP connect never completes | Traces, server log, DB wait, capture |
| H4: TLS cert mismatch | TLS alert/cert verify error, handshake fails sau TCP | TLS đã verify và HTTP request được xử lý | TLS error, SNI/CA/cert, proxy |
| H5: ISP loss | Packet/ACK mismatches in source+WAN+remote capture, RTO | Same-flow packets/ACKs complete, backend wait explains gap | Two-sided pcap, link errors |

**Sự khác biệt giữa “ủng hộ” và “bác bỏ”** phải được ghi trước khi thử, tránh đổi giả thuyết cho khớp mọi kết quả sau khi thấy dữ liệu.

### 8.2. Chọn phép đo ít xâm lấn trước

Thứ tự thường nên là:

1. Read-only application logs/traces/metrics có sẵn;
2. Read-only OS socket state/route/DNS evidence;
3. Network/firewall/NAT/managed-service logs và counter deltas;
4. Packet capture **scoped** có authorization, tại 2 điểm quyết định;
5. Controlled test/canary có phê duyệt, giữ một biến;
6. Rollback/config change khi bằng chứng/rủi ro/owner cho phép.

Không cần “thử tắt firewall” để chứng minh firewall. Một **DENY event đúng 5-tuple và time** cùng cặp captures đã rất mạnh; thay ACL toàn Internet có thể gây sự cố bảo mật mới.

### 8.3. Định nghĩa phạm vi xác minh

Một H1 có thể **VERIFIED ở new connections từ zone-b tới IP 203.0.113.40:443** nhưng **UNKNOWN** với existing HTTP/2 connections, UDP/QUIC hoặc zone-a. Báo cáo không được nâng kết luận local thành “mọi 504 của toàn hệ thống”.

## 9. Bản đồ tầng kỹ thuật: nguyên nhân được dự đoán sẽ xuất hiện ở đâu?

~~~mermaid
flowchart TD
    A["Symptom: intermittent timeout/5xx"] --> B["Source workload and actual request path"]
    B --> C{"DNS answer and route known?"}
    C -->|No| D["Resolver/cache, A/AAAA, policy route, proxy"]
    C -->|Yes| E{"New TCP/UDP handshake succeeded?"}
    E -->|No| F["SYN/ACK, ACL, conntrack, NAT, QUIC UDP path"]
    E -->|Yes| G{"TLS negotiation succeeded?"}
    G -->|No| H["SNI, cert, mTLS, TLS records/alerts, PMTU"]
    G -->|Yes| I{"HTTP request reached server?"}
    I -->|No or unknown| J["Proxy pool/queue, request write, CNI/mesh logs"]
    I -->|Yes| K{"Response complete and bytes received?"}
    K -->|No| L["Server processing, HTTP2 flow control, stream/reset, read timeout"]
    K -->|Yes| M["Compare result/control, not network outage"]
    D --> N["Hypotheses, controlled check and confidence"]
    F --> N
    H --> N
    J --> N
    L --> N
~~~

### 9.1. Điều kiện tiên quyết trong chain

- **DNS failure** thường trước TCP connect nếu không có cache/reused socket.
- **TCP connect failure** có thể không tạo server HTTP span; nhưng thiếu span còn do sampling/logging.
- **TLS alert/cert mismatch** chứng minh TCP đã được thiết lập tới một peer; không gán là SYN drop cho cùng attempt.
- **HTTP 429/503/504** là L7 outcome từ server/proxy; có thể gói đã đi phần lớn đường, không tự chứng minh toàn path khỏe.
- **TCP ESTABLISHED** là state của socket, không chứng minh server handler nhận request.
- **HTTP 200 headers** không đảm bảo body streaming hoàn tất đến client.

### 9.2. Retry thay đổi số flow và mối liên hệ nguyên nhân

Một request `POST /checkout` có thể có 3 outbound retries. Nếu attempt #1 nhận 429 từ SaaS, attempt #2 connect timeout vì NAT pressure, attempt #3 retry vào backend khác thành công, final error/success không mô tả toàn bộ path. Ghi:
- User request ID vs attempt IDs;
- Destination per attempt;
- Connection reused/new per attempt;
- Source 5-tuple, proxy upstream attempt;
- Timeout owner, code, retry delay và total deadline.

## 10. Cửa sổ gián đoạn, event ordering và correlation lag

### 10.1. Lag correlation là công cụ gợi ý, không phải phán quyết

Giả sử series A (connection attempts/s) tăng 5 giây trước series B (allocation errors/s). Điều này **tương thích** với cơ chế A tạo áp lực NAT rồi B lỗi. Nhưng một biến traffic load C có thể gây cả hai; log ingestion/aggregation có thể đổi lag quan sát. **Không gọi cross-correlation peak là causal identification** nếu chưa kiểm confounders và path evidence.

### 10.2. Chọn lags dựa trên mechanism

| Mechanism | Lag hợp lý cần khảo sát | Sai lầm thường gặp |
| --- | --- | --- |
| DNS TTL expiry → new lookup failure | Theo cache TTL, query cadence và per-client resolver | Đòi đúng 1 giây sau DNS change mọi clients lỗi |
| TCP SYN drop → connect timeout | Theo retransmission schedule + client deadline | Xem timestamp exception là lúc SYN đầu tiên bị drop |
| NAT port allocation exhaustion → connect errors | Theo rate new flows, mapping lifetime và quota | Dùng HTTP request rate thay connection rate |
| TLS cert rollover → handshake failure | Tại new TLS handshakes, không phải reused sockets | Cho rằng connections cũ cũng fail ngay |
| Backend lock → HTTP 504 | Theo queue/timeout budget, có thể vài giây | Nhìn 504 trễ sau lock và gọi “ngẫu nhiên” |
| Router failover → packet loss | Có convergence/BGP timers/cache, route asymmetry | Đồng nhất route log arrival với FIB update |
| Retry storm → load tăng | Retry backoff/timeout schedule | Tưởng retry là first cause khi nó xuất hiện sau errors |

### 10.3. Sliding windows có thể nhân một spike thành nhiều alerts

Một 8-second outage bị tính trong nhiều sliding-window 1-minute/5-minute queries; alert ở 10:06, 10:07, 10:08 không nhất thiết là ba incidents. Group theo **failure onset, source/destination and causal event** chứ không chỉ số alert count.

### 10.4. Retention/sampling có thể xóa mất pha đầu

Cập nhật config lúc 10:00, packet drops lúc 10:02, app error lúc 10:04. Nếu chỉ còn logs app và dashboard 5-minute, bạn có thể nhìn “đầu tiên thấy error 10:04” và suy routing changed sau đó; lưu evidence quality, data missing windows, timestamps raw và event-order uncertainty.

### 10.5. Tối ưu thu thập theo cửa sổ ngắn mà đủ biên

Một lỗi kéo dài 200 ms có thể không thấy trong counter 1-minute snapshots; nhưng capture toàn bộ traffic trong 1 giờ vừa tốn vừa rủi ro. Chọn **trigger-based limited capture** trên đúng source/dest (nếu công cụ hỗ trợ), hoặc lặp test an toàn trong cửa sổ có giám sát, đảm bảo no unintended overload.


## 11. DNS/Service Discovery: thay đổi bản ghi trùng giờ lỗi có phải nguyên nhân?

### 11.1. Cơ chế DNS lỗi gián đoạn

DNS có thể gây lỗi chỉ một số request khi:
- Resolver caches có **TTL khác nhau**, cache stale/negative answers hoặc app JVM tự cache;
- DNS trả nhiều A/AAAA, chỉ một IP backend không reachable;
- Kubernetes endpoint rollout khiến Service VIP healthy nhưng một Pod endpoint không ready;
- Split-horizon DNS giữa mạng on-prem/VPN và cloud trả khác IP;
- Client dùng Happy Eyeballs, IPv4/IPv6 path khác nhau;
- HTTP proxy resolve hostname thay client, nên DNS `dig` từ Pod không đại diện.

**Thay DNS record lúc 10:05, lỗi lúc 10:06** chỉ là temporal fit. Để chứng minh cần actual **IP được client chọn trên failed attempts**, cache/TTL, resolver logs, socket tuple và backend/path outcome.

### 11.2. Kiểm có read-only evidence

~~~bash
# Trên đúng source host/netns được phép; không tự đổi DNS server
getent ahosts api.internal.example.test
dig api.internal.example.test A
dig api.internal.example.test AAAA
ip route get 10.58.3.27

# Kiểm cấu hình resolver của netns, không suy đây là resolver JVM
cat /etc/resolv.conf
~~~

`dig` hỏi DNS trực tiếp, `getent` đi qua NSS; Java/Go/curl/proxy có thể khác. **Không coi hiện tại trả IP đúng là bằng chứng lỗi hôm qua không thể do DNS.** Xem lịch sử DNS answer/EndpointSlices, client library cache, host/version và time.

### 11.3. Ví dụ suy luận đúng

~~~text
10:05 CNAME changed to new backend
10:06 Failed client JVM A still selects 10.58.3.19; SYN timeout
10:06 Healthy JVM B selects 10.58.3.27; TCP/TLS/HTTP 200
10:08 JVM A resolver cache expires and selects 10.58.3.27
10:08 JVM A new connects succeed
~~~

Nếu có logs/socket evidence và cùng route/policy, đây là **cơ chế stale target rất có căn cứ**. Nhưng phải kiểm vì sao old IP unreachable và client caching thực sự — không chỉ suy từ TTL của public DNS record.

### 11.4. Phản ví dụ

Nếu failed trace đã **reuse established socket** tới IP mới và HTTP request đã được backend xử lý 5 giây trước timeout, một DNS change lúc 10:05 khó là nguyên nhân trực tiếp của **read timeout trên socket đó**. Chuyển sang backend/HTTP/proxy, trừ khi app phát sinh DNS phụ.

## 12. Routing, BGP, VPN và failover: cùng thời điểm chưa đủ

### 12.1. Control plane và data plane có thời gian khác

- **BGP session event** là sự kiện control-plane; FIB/route programming có thể xảy ra sau đó hoặc trên node/route table khác.
- **VPN SA rekey/DPD event** không tự chứng minh data plane đã ngừng; cần ESP packet/bytes/drops và tunnel route.
- **Cloud route table edit** có thể propagate không đồng nhất qua subnet/gateway.
- **ECMP/SD-WAN path selection** phụ thuộc 5-tuple, health checks và policy; một số flows affected, một số unaffected.
- **Return path** có thể khác request direction, khiến SYN tới server nhưng SYN-ACK/data không về.

### 12.2. Thu sự kiện và flow evidence cùng path

~~~bash
# Linux read-only trên đúng host/netns
ip route get 203.0.113.40
ip -4 route show
ip -6 route show
ip -s link show

# Nếu máy có iproute2 và quyền đọc, chỉ quan sát trạng thái
ss -tni dst 203.0.113.40
~~~

Một route hiện tại qua gateway A **không chứng minh** gói của request lỗi 10 phút trước cũng qua gateway A. Cần route audit/history/BGP logs (đúng event-time), flow logs và capture tại hai phía khi có. `traceroute`/`mtr` có thể dùng ICMP/UDP/TCP khác protocol và bị CoPP/rate limit; không coi hop mất reply là forward drop.

### 12.3. Ví dụ return path rõ ràng

~~~text
10:06 Route failover moves return path from ISP1 to ISP2
10:06 Client sends TCP SYN and retransmits
10:06 Server capture sees SYN and emits SYN-ACK
10:06 Client capture does not receive SYN-ACK
10:06 ACL on return ISP2 path denies translated source
~~~

Nếu flow/NAT tuple và time chính xác, có **causal chain return-route/ACL → failed TCP connect** mạnh hơn “BGP changed before errors”. **Bác bỏ** nếu client nhận SYN-ACK và TCP handshake hoàn tất, rồi lỗi mới phát sinh ở TLS.

### 12.4. MTU và fragmentation là nguyên nhân riêng

Route failover có thể đổi underlay PMTU: ping nhỏ OK, large TLS/HTTP payload treo. Kiểm:
- Inner vs outer IP family/MTU, ESP/NAT-T/GRE overhead;
- IPv4 DF và ICMP Type 3 Code 4 Fragmentation Needed;
- IPv6 ICMPv6 Packet Too Big Type 2;
- Outer fragmentation/reassembly drops và TCP retrans trên cùng path;
- MSS clamp chỉ TCP, không sửa UDP/QUIC.

Đừng kết luận “route change gây MTU” nếu cùng cỡ packet vẫn đi tốt, còn server CPU/HTTP 503 tăng. Cần **packet-size threshold và path evidence**.

## 13. TCP, NIC, conntrack, NAT: số counter trùng giờ là chưa đủ

### 13.1. Connect failure và read failure có tiền đề khác nhau

**Connect timeout** thường tương ứng new TCP socket chưa bắt tay trước deadline. **Read timeout** có thể xảy ra sau established connection, không nhất thiết phát SYN mới. **Pool acquisition timeout** có thể chờ connection slot trước khi network attempt được thực hiện.

| Error source | Dấu hiệu kỹ thuật cần tìm | Bẫy |
| --- | --- | --- |
| DNS/lookup | Resolver failed/selected wrong IP | Dùng `dig` ở nguồn khác |
| Local ephemeral port | `EADDRNOTAVAIL` trước SYN, socket allocation | Gọi nhầm NAT port exhaustion |
| TCP SYN/drop | SYN retries, no SYN-ACK, route/policy | Không phân biệt forward/return drop |
| TCP RST/refused | RST/refusal nhanh, listening/backlog/proxy | Gọi đây là “connect timed out” |
| TLS handshake | TCP established, ClientHello/alert, cert/SNI | Sửa TCP connect timeout |
| Pool acquisition | active=max, pending↑, no lease | Giả định có network SYN |
| NAT allocation | SNAT gateway errors theo flow/destination/quota | Dùng tổng active flows thay quota per-destination |
| Conntrack full | insert_failed/drop trong node netns/firewall | Tăng cloud NAT IP khi lỗi xảy ra trước gateway |
| TCP read timeout | Socket established, request/response progress, server processing | Tự gán packet loss |

### 13.2. Linux socket/counters read-only

~~~bash
# Đúng source host/network namespace và time window
ss -s
ss -tan state syn-sent
ss -tan state established
ss -ti dst 203.0.113.40

# Counters cộng dồn trên host/netns, không per-request
nstat -az | grep -E 'TcpRetransSegs|TcpExtTCPTimeouts|IpFragFails|IpReasmFails'
cat /proc/sys/net/ipv4/ip_local_port_range

# Khi có module conntrack/công cụ và quyền đọc
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
~~~

Không phải mọi hệ có `nstat`, `/proc/sys/net/netfilter` hoặc cùng counter set. `nf_conntrack_count/max` là **snapshot**, không nói packet nào fail hoặc connection-create rate; counter `TcpRetransSegs` có thể thuộc tất cả apps. Muốn suy **connection/s, drop/s** cần delta đúng window và sự kiện theo tuple khi có.

### 13.3. Một số lỗi tăng sau retries: reverse causation

~~~text
10:05:20 Remote SaaS HTTP 429 rate limit begins
10:05:21 Client retries every 50 ms without jitter
10:05:24 New connection attempts/s rises 8x
10:05:30 NAT allocation errors begin
10:05:35 TCP connect timeouts rise
~~~

Đây có thể là **chuỗi nguyên nhân hai giai đoạn**: SaaS throttle khởi phát, retry policy khuếch đại thành NAT pressure và connect errors. Nếu chỉ nhìn từ 10:05:30, sẽ sai khi gọi NAT shortage là **root cause duy nhất**. Ghi trigger, amplifier, immediate failing boundary và ảnh hưởng ở từng nhóm requests.

### 13.4. Phép đo phân biệt per-destination hotspot

Một cloud NAT có thể áp port allocation theo **source VM/egress IP/destination IP:port/protocol** tùy sản phẩm. 50.000 connections toàn gateway không tự khẳng định “gần hết cổng” nếu quota thực khác theo destination và NAT IP pools. Kiểm **provider metric definitions, port allocation errors, translated source port histograms và backend target**, đối chiếu time cùng flow. Chỉ thêm public IP khi product hỗ trợ capacity scaling như kỳ vọng và remote allowlist/route/cost được kiểm.

### 13.5. Không nhầm local TIME_WAIT với cloud NAT occupancy

`ss` hiển thị TCP states của host, như `TIME-WAIT`, `ESTAB`, `SYN-SENT`; cloud NAT mappings có idle retention và allocation rules khác OS local ephemeral ports. Khi `EADDRNOTAVAIL`, kiểm source socket bind/ephemeral range và exact syscall trước khi đổ lỗi cloud gateway. Khi `conntrack insertion failures`, packet có thể drop **trên node** trước NAT public; thêm NAT gateway IP không sửa điều đó.

## 14. TLS và certificate rotation: “cùng lúc deploy” nhưng chỉ new handshakes lỗi

### 14.1. Một TLS handshake failure có đặc điểm phân biệt

Khi certificate/CA/SNI hoặc mTLS policy thay, **connections TCP/TLS mới** có thể fail, còn pooled HTTP/2 connections đã xác thực trước đó vẫn hoạt động. Vì thế error rate có thể lên chậm sau certificate rotation do connection reuse và pool recycling, **không đồng loạt ngay một phút**.

~~~text
10:00 certificate rotation starts
10:01 existing HTTP2 sockets continue carrying requests
10:04 new pods/connects create new TLS handshakes
10:04 some clients report SSLHandshakeException
10:06 older pool connections close, errors spread
~~~

Temporal lag này **tương thích** với cert issue, nhưng cần exception `certificate verify failed`, issuer/name/expiry/SNI/mTLS identity và server TLS logs, không phải chỉ event rotation.

### 14.2. TLS errors thường thuộc tầng nào?

| Quan sát | Hợp với | Không hợp với |
| --- | --- | --- |
| TCP SYN/SYN-ACK/ACK hoàn tất, TLS `unknown_ca` alert | Trust chain, CA/cert config | TCP connect never succeeded |
| TCP established, ClientHello không có phản hồi | TLS proxy/PMTU/peer queue, path loss | Chỉ kết luận cert mismatch khi chưa có cert/alert |
| SSL hostname mismatch explicit | SNI/hostname/certificate SAN | DNS timeout như immediate cause |
| mTLS access denied after handshake/policy | Client identity/authz | SYN blocked |
| Read timeout trên reused TLS socket không handshake mới | Backend/read/network | Cert rotation immediate effect nếu không có renegotiation/reconnect |

Không tắt certificate verification bằng `curl -k` hoặc JVM insecure trust manager chỉ để xác minh; dùng logs/cert inspection theo quyền, đúng Host/SNI và CA store.

### 14.3. Sự kiện rotate chứng chỉ có thể là biến nhiễu

Nếu cert rotation và server restart đi cùng change window, restart có thể:
- Đóng tất cả connections, kích hoạt TCP/TLS churn;
- Reset application pools và caches;
- Đổi target backend/route/endpoint readiness;
- Tạo CPU spike khi handshake mới nhiều;
- Làm certificate lỗi ở một subset clients.

Nếu rollback “chứng chỉ cũ” đồng thời restart và tái cấp IP, phục hồi không đủ chứng minh riêng certificate. Cần giữ hoặc đo tách các biến.

## 15. HTTP/proxy/gRPC: lỗi L7 có thể gây triệu chứng giống mất mạng

### 15.1. HTTP status và timeout có ý nghĩa khác nhau

- **HTTP 429:** remote/proxy nhận xử lý đủ để trả rate-limit response; không phải SYN bị chặn cho attempt có response.
- **HTTP 503:** service unavailable/no healthy upstream/overload tùy nơi trả.
- **HTTP 504:** gateway/proxy timeout chờ upstream; có thể upstream server chậm, connect path fail hoặc proxy queue.
- **HTTP 413:** request body vượt giới hạn; không phải MTU fragmentation vì body lớn.
- **gRPC DEADLINE_EXCEEDED:** tổng RPC quá deadline ở một tầng; có thể channel wait, server queue, TCP loss hoặc stream flow control.
- **HTTP 200 headers:** body streaming vẫn có thể fail sau headers.

Một trace HTTP 504 là điểm **bắt đầu khoanh vùng**, không phải “gateway chắc chắn hỏng” hoặc “firewall chắc chắn drop”.

### 15.2. Reused connection và multiplexing tạo temporal pattern

HTTP/2/gRPC có nhiều requests/streams trên một TCP socket. Một socket mới sau idle timeout/certificate rotation có thể fail, còn pooled sockets cũ vẫn khỏe; lỗi vì thế **thưa thớt và phụ thuộc thời điểm connection recycle**. Không thấy SYN trong cửa sổ trace có thể là bình thường. Khi tính connection error rate, dùng **new connection attempts** thay HTTP request count.

### 15.3. Service mesh/proxy có pool và retries riêng

~~~mermaid
flowchart LR
    A["Java client / pool"] --> B["Sidecar downstream"]
    B --> C["Sidecar upstream pool + retries"]
    C --> D["CNI / NAT / route"]
    D --> E["Remote ingress / proxy"]
    E --> F["Backend service / DB"]
~~~

Một HTTP 503 từ Envoy `no healthy upstream` có thể xảy ra mà proxy **không hề gửi TCP SYN tới backend** cho request ấy. Một proxy timeout do upstream connect khác timeout do request đã đến backend nhưng DB lock. Đọc upstream cluster, selected host, retry reason, response flags, connect/response timing và server request IDs.

### 15.4. Cần per-attempt và per-stream dữ liệu

Một client request có 2 retries và 1 final response. Nếu attempt #1 HTTP 429, #2 TCP connect timeout, #3 thành công, **error attribution** khác với chỉ xem final success. Với HTTP/2 multiplex, một TCP retrans có thể ảnh hưởng nhiều streams; không gán packet duy nhất cho trace khi thiếu stream ID/per-connection mapping. Phân biệt **logical request, attempt, upstream connection, stream** và ghi câu hỏi ở từng tầng.

### 15.5. Chặn packet và server chậm cần hai mẫu chứng cứ khác

~~~text
Case A (possible network):
  source TCP SYN retries
  server-side capture has no SYN with adequate coverage
  CNI/firewall DENY matches source/dest/protocol/time

Case B (possible backend):
  TCP established, request data ACKed
  server request ID exists
  DB query/lock wait ~4s
  no meaningful TCP retransmissions
  proxy gateway timeout at 5s
~~~

Hai ca có thể cùng tạo HTTP 504 nhưng **remediation khác hẳn**. Không gộp mọi HTTP 504 vào “network” nếu chỉ vì sự cố gián đoạn xảy ra trong giờ network maintenance.


## 16. Ghép trace và dữ liệu mạng: không biến timestamp gần nhau thành cùng flow

### 16.1. Một request không tương đương một socket

~~~text
User request ID req-42
  -> client HTTP/2 stream #5 (reused TCP connection)
  -> proxy upstream retry attempt #1 to backend A
  -> proxy upstream retry attempt #2 to backend B
  -> one logical request, two upstream transport attempts
~~~

Nếu packet capture thấy TCP RST lúc 10:06:01 và trace lỗi cũng kết thúc lúc 10:06:01, **chưa đủ khẳng định RST thuộc request lỗi**. RST có thể thuộc một socket khác của cùng service hoặc một retry đã hoàn tất trước khi final error. Cần **request/trace ID, instance/connection ID, stream ID, attempt index, timestamps và 5-tuple per-hop**.

### 16.2. Bốn khóa correlation

| Nhóm khóa | Gồm | Sai lầm phổ biến |
| --- | --- | --- |
| Application | `trace_id`, `request_id`, span/attempt IDs | Một trace được coi là một TCP flow |
| Workload | Pod UID, container/node, process, app version, zone | Lấy Pod hiện tại thay Pod tại incident time |
| Network | L4 protocol, source IP:port, dest IP:port, IP family, capture hook, NAT translation | Gộp tuple trước và sau SNAT thành hai flows độc lập |
| Time | UTC event window, clock offset, sampling/capture coverage | Ghép packets chỉ bằng cùng 1-second bucket |

Đối với TLS/HTTP3, `traceparent` nằm trong encrypted payload nên pcap không tự thấy trace ID. Với full L7 proxy, TCP sequence numbers trước/sau proxy **khác nhau**; nối bằng proxy downstream/upstream connection IDs và request IDs thay vì sequence trực tiếp.

### 16.3. Bảng per-hop của một flow

~~~text
Trace ID: 4bf92f...  (example)
Request: POST /checkout, attempt=2
Source: app Pod UID x, IP 10.42.7.18
Destination logical: payments.example.test:443
Actual target: 203.0.113.40:443

Client socket:
  10.42.7.18:50822 -> local sidecar:15001 TCP (if interception)
Proxy upstream:
  10.30.0.12:58022 -> 203.0.113.40:443 TCP
Public SNAT:
  198.51.100.12:40110 -> 203.0.113.40:443 TCP

Need actual logs/conntrack to VERIFY these translations.
~~~

Các tuples chỉ minh họa. Không mặc định sidecar có port 15001 hoặc mọi egress qua NAT public; phải kiểm CNI/mesh và route thực. **IP và source port có thể được tái sử dụng**, nên giữ connection lifetime và event time.

### 16.4. Span kết thúc không phải lúc packet mất

Span `client HTTP` có thể bắt đầu khi caller xếp hàng chờ pool 800 ms, rồi TCP connect 50 ms, server xử lý 4 giây, cuối cùng timeout 5 giây. Một packet retransmission gần cuối không chứng minh nó gây toàn bộ 5 giây. Cần stage-level events: pool acquire, DNS, connect, TLS, request sent, headers/body bytes, cancellation; nếu thiếu, ghi `UNKNOWN_INSIDE_CLIENT_SPAN`.

## 17. Packet capture hai phía: tìm điểm đầu tiên không tiến triển

### 17.1. Chọn các điểm quan sát

~~~mermaid
flowchart LR
    A["P1: app netns<br/>socket/inner packets"] --> B["P2: node / CNI<br/>policy, DNAT/SNAT"]
    B --> C["P3: proxy/NAT/underlay<br/>translated packets"]
    C --> D["P4: backend ingress<br/>TCP and app logs"]
~~~

Không phải mọi incident đều cần đủ bốn điểm. Nếu source pcap đã cho thấy TCP handshake hoàn tất và backend logs chỉ ra SQL lock, **không cần bật broad WAN capture**. Nếu source gửi SYN mà server không thấy, chọn một điểm giữa gần nhất có quyền (CNI flow verdict, firewall/NAT metrics, proxy) để hẹp vùng mất.

### 17.2. Linux read-only trạng thái TCP và route

~~~bash
# Chạy trên đúng node/Pod network namespace khi được phép
ss -s
ss -tani state syn-sent
ss -tani state established
ss -ti dst 203.0.113.40
ip route get 203.0.113.40
ip -s link show
~~~

`ss -ti` có thể hiển thị RTT/RTO/retrans và cwnd của **socket**, không phải HTTP request cụ thể khi multiplex. `ss` chỉ là snapshot; lỗi diễn ra 200 ms có thể không xuất hiện nếu lệnh chạy muộn. Với sidecar, app socket và proxy upstream socket là hai endpoints khác nhau.

### 17.3. Packet capture giới hạn ở source và đích

~~~bash
# Interface eth0 chỉ là ví dụ; phải xác minh actual interface/netns
sudo tcpdump -ni eth0 -tttt -s 160 -c 200 \
  'tcp and host 203.0.113.40 and port 443'

# Khi nghi path MTU hoặc ICMP errors; filter không cần source router cố định
sudo tcpdump -ni eth0 -tttt -s 160 -c 100 \
  'icmp or icmp6'
~~~

**Tài liệu học tập, không tự chạy trên production:** capture cần quyền, scope theo host/port/time, retention và che metadata. TCP offloads GSO/TSO/GRO có thể làm packet trong host capture trông lớn hơn wire MTU; `tcpdump -i any` có thể duplicate frames ở veth/tunnel. Với UDP/QUIC phải đổi filter, không tìm TCP SYN/ACK.

### 17.4. Bốn mẫu packet được diễn giải khác nhau

| P1 source | P4 backend | Lời giải thích phù hợp | Cần kiểm thêm |
| --- | --- | --- | --- |
| SYN được phát, không thấy SYN-ACK | Không nhận SYN | Drop trước server hoặc capture/tuple sai | CNI, route, NAT, ACL, clock |
| SYN được phát, không thấy SYN-ACK | Nhận SYN, phát SYN-ACK | Return path/ACL/NAT asymmetry | Cặp capture reply/translated tuple |
| TCP established, request data ACKed | Nhận request, processing chậm | Backend/app/DB queue | Server trace, SQL/CPU, proxy |
| TCP established, server gửi response, client không nhận đủ | Response packets mất hoặc window/proxy reset | Two-sided TCP seq/ACK, zero-window, RST source |

**Không có packet trong một capture không tự là chứng cứ drop**, trừ khi filter/point/time/clock/capture drops/connection reuse đã được xác minh.

### 17.5. Counter phải tính đúng delta và instance

Một firewall có `drops=100000` không cho biết 100.000 drops xảy ra trong incident hay từ tuần trước. Lấy:

\[
\mathrm{dropRate}\approx \frac{C(t_2)-C(t_1)}{t_2-t_1}
\]

Với counters reset/restart, delta âm cần xử lý, không diễn giải “drops âm”. Counter toàn node có thể thuộc traffic không liên quan; cần selector theo **dest/source/workload/protocol/port/hook** hoặc so paired captures. **Port allocation failures** ở NAT resource phải map đúng egress source/target/quota và window.

### 17.6. Tránh capture làm thay đổi hiện tượng

Bật full packet logging, debug TLS, flow mirroring hoặc packet capture trên high-throughput NIC có thể tăng CPU/IO và packet loss; khi đo, luôn ghi **measurement overhead, dropped packets và sample completeness**. Ưu tiên sampled flow records/counters đã có, chỉ tăng chi tiết **trong thời gian ngắn có owner**.

## 18. Công cụ và dữ liệu thay thế trên Windows, Kubernetes và cloud

### 18.1. Windows PowerShell

~~~powershell
# Read-only, tại đúng máy Windows chạy client/service
Get-NetTCPConnection -State SynSent |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
Get-NetRoute -AddressFamily IPv4 |
  Select-Object DestinationPrefix,NextHop,InterfaceIndex,RouteMetric
Resolve-DnsName payments.example.test
Test-NetConnection payments.example.test -Port 443 -InformationLevel Detailed

# Time sync status; read-only
w32tm /query /status
~~~

`Test-NetConnection` chỉ kiểm TCP trong **ngữ cảnh máy đang test**; không thay SSL/SNI/HTTP/2/Pod source. Có `pktmon` và ETW trong một số Windows versions, nhưng packet tracing có thể tạo tệp nhạy cảm, cần hướng dẫn theo OS build/permissions và approved collection plan.

### 18.2. Kubernetes và source identity

~~~bash
# Read-only, thay namespace/Pod names hợp lệ trong cluster có quyền
kubectl config current-context
kubectl get pods -n shop -o wide
kubectl get svc -n shop payments -o wide
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=payments -o wide
kubectl logs -n shop deploy/billing-api --since=20m --timestamps --tail=300
~~~

`kubectl logs deploy/...` có thể chỉ chọn một Pod/replica theo implementation, không mặc định bao hết lỗi của 30 replicas; cần truy vấn logging backend theo Pod UID. `EndpointSlice` hiện tại không là chứng cứ endpoint tại thời điểm incident trước rollout. Các lệnh `kubectl exec`/debug containers có RBAC riêng; một Pod debug mới có source IP/NetworkPolicy/mesh identity khác không đại diện original failing Pod.

### 18.3. Cloud provider flow logs và managed NAT

Flow logs thường có interval aggregation, sampling, action và resource ID khác nhau theo AWS/Azure/GCP/CNI. Với một 504 cần phân biệt:
- App/proxy thực đi qua egress gateway nào?
- Source SNAT public IP nào và destination hotspot nào?
- Allocation/drop counters thuộc đúng NAT resource/time không?
- Packet có bị drop tại node/ENI CNI trước gateway không?
- Remote server nhận SYN/request ở IP/port nào?
- Provider metric absent là **unknown**, không phải zero.

**ACCEPT** là verdict tại hook, không phải HTTP success. Đừng lấy metric tên giống giữa clouds và giả định cùng definition/quota.

### 18.4. Nên ghi các hạn chế quan sát

~~~text
Trace sampling and collector drops:
Log event time vs ingest time:
Proxy log coverage and request ID propagation:
Node/Pod UID and history:
TCP 5-tuple at capture point:
Time synchronization uncertainty:
Capture filter/snaplen/drops/offloads:
Cloud flow log aggregation:
Unobserved layers (managed VPN/NAT/service mesh):
Impact on measurement:
~~~

Một RCA đáng tin ghi rõ vùng **không quan sát được**. Nếu thiếu bên remote vì SaaS không chia sẻ logs, không thể chứng minh exact packet loss location; có thể xác nhận “client connect failed” và nói cần vendor evidence.

## 19. Từ quan sát sang canary/rollback an toàn

### 19.1. Canary cần khác biệt exposure nhưng tương đương yếu tố khác

Ví dụ test giả thuyết “v2.8.2 tạo nhiều TCP connections hơn v2.8.1”:

~~~text
Zone-b, same backend IP/port/protocol and load class:
  Canary group: 2 Pods v2.8.2 with fixed connection pooling
  Control group: 2 Pods v2.8.2 unchanged
Measure:
  new connections/s per logical request
  NAT port allocation error rate (if same egress resource scope)
  HTTP connect timeout rate / eligible request count
  response latency and 5xx rate
  retries and actual upstream destination
~~~

Nếu canary và control dùng **hai NAT gateways khác nhau**, hoặc canary nhận ít traffic/nhỏ payload hơn, kết quả bị nhiễu. So group labels, source zone, request mix, traffic profile, concurrency và backend assignments.

### 19.2. Thay một biến, không coi rollout/rollback là phép màu

Rollback một app deployment thường đổi **code, client library, process lifetimes, DNS caches, sockets, pools, pod placements** cùng lúc. Nếu lỗi biến mất, rollback **hỗ trợ association với deployment package** nhưng **không xác định riêng cơ chế**. Muốn xác minh cần kết nối stage-level metrics (ví dụ new connection rate), packet data, version-specific behavior hoặc controlled test cô lập một biến.

### 19.3. “Rechallenge” có nguy hiểm, không mặc định phải làm

Bật lại bad route, deploy bug hoặc cố ý drop production packets để tái hiện có thể gây user impact/security risk. Không cần chứng minh nhân quả bằng cách tạo lại outage nếu đã có evidence path/counters. Nếu kiểm regression, làm trong staging/lab hoặc canary rất hẹp được phép với stop condition, tuyệt đối không tấn công/chèn packet loss vào hệ thống không sở hữu.

### 19.4. Các ngưỡng dừng và rollback

Một canary nên có:
- Approval, owner và unique change ID;
- Expected mechanism: nào sẽ thay đổi ở measurements;
- Scope ≤ số Pod/zone/request cho phép, fixed routing/proxy;
- Điều kiện abort: 5xx, connect timeouts, P99 latency, retry fanout, CPU/NAT drop vượt guardrail;
- Kế hoạch rollback, lưu ý in-flight TCP/TLS sessions hoặc BGP convergence;
- Cửa sổ trước/sau đủ sample và load comparable;
- Follow-up hậu kiểm cả unaffected controls.

Không cần mở rộng canary chỉ vì 3 requests đầu 200 nếu lỗi intermittent 0,5%: **mẫu quá nhỏ có thể bỏ sót lỗi**.

### 19.5. Đọc kết quả canary đúng

**Canary tốt và control xấu** dưới cùng route/dest/load giúp củng cố tác động của change, đặc biệt nếu **mediator metric** thay theo dự đoán và return-path evidence đồng nhất. Nhưng nếu canary tự động rơi vào backend khỏe/instance khác, phải kiểm **selection bias**. **Canary cùng xấu** có thể do root cause chung ở remote SaaS/ISP; chưa chắc change không có hiệu quả cục bộ.

## 20. Phân tích trước–sau và difference-in-differences như công cụ phụ trợ

### 20.1. Vì sao pre/post đơn giản dễ sai?

~~~text
Before deployment:
  traffic 2,000 req/s
  error 2.0%

After rollback:
  traffic 400 req/s
  error 0.2%
~~~

Có thể do rollback nhưng cũng do **80% traffic giảm**, backend recover hoặc remote vendor incident hết. Ghi cả traffic load, route cohort, source versions và availability. Một biểu đồ duy nhất theo thời gian không chứng minh counterfactual.

### 20.2. Dùng hai cohort để loại bớt common time shocks

Ví dụ đơn giản tính bằng **percentage points**, nhóm affected (T) và control (C):

| Giai đoạn | T: zone-b error rate | C: zone-a error rate |
| --- | ---: | ---: |
| Trước | 1% | 1% |
| Sau | 5% | 2% |

Thay đổi T = +4 percentage points, C = +1 percentage point; difference-in-differences (DiD) theo phép tính:

\[
\Delta_{\mathrm{DiD}} = (5-1)-(2-1) = 3\text{ percentage points}
\]

Có thể diễn giải **T có mức tăng lỗi vượt control 3 điểm phần trăm**, **không tự chứng minh route change gây ra 3 điểm ấy**. DiD dùng cho suy luận nhân quả cần giả định (như **parallel trends**, không spillover, group composition ổn định); phải kiểm trends trước/sau, tải, destination và policy differences. Trong mạng có shared NAT/backend, hai groups có thể can thiệp lẫn nhau nên DiD bị sai.

### 20.3. Thứ tự trước sau + DiD vẫn không thay packet evidence

Nếu DiD cho thấy zone-b xấu hơn, nhưng CNI counters/pcap chỉ ra TCP healthy và DB lock wait tăng riêng zone-b, root cause có thể **server placement/data skew** chứ không phải WAN. **Evidence về ranh giới kỹ thuật** cần thiết để chọn remediation đúng.

### 20.4. Correlation coefficient khác causal effect

Một hệ số Pearson/Spearman cao giữa `retry_rate` và `tcp_errors` chỉ đo mức quan hệ trên các cửa sổ quan sát, không phân biệt:
- Retry gây TCP pressure;
- TCP failures gây retry;
- External load gây cả hai;
- Log sampling làm lag/aliasing.

Khi trends cùng tăng theo thời gian (**non-stationary**) có thể tạo spurious correlation dù không liên quan. Không lấy `r=0.95` làm bằng chứng nguyên nhân nếu không có flow/mechanism/control.

### 20.5. Tác dụng thích hợp của thống kê

Thống kê giúp **ưu tiên giả thuyết, đánh giá mức độ ảnh hưởng, kiểm hiệu quả canary và độ không chắc chắn**. Việc xác định component cần sửa vẫn đòi dữ liệu cụ thể: DNS actual answer, route, TLS alert, TCP SYN/retrans, NAT mapping/drop, proxy request outcome và server execution.


## 21. Cây quyết định: từ “hai biểu đồ giống nhau” đến khẳng định có trách nhiệm

~~~mermaid
flowchart TD
    A["Intermittent error spike near an event"] --> B["Fix UTC event-time, scope, denominator, route and version"]
    B --> C{"Event precedes failed operation within technical latency?"}
    C -->|No/unknown| D["Check ingestion lag, clock skew, alternate causes"]
    C -->|Yes| E["Write causal H1 and alternative H2"]
    E --> F{"Exposure distinguishes affected from controls?"}
    F -->|No| G["Stratify by zone/Pod/IP/route/payload/protocol"]
    F -->|Yes| H["Map trace -> actual source/target/socket/NAT hops"]
    G --> H
    H --> I{"Evidence at predicted failure boundary?"}
    I -->|No| J["Targeted logs/pcap/flow verdict; do not overclaim"]
    I -->|Yes| K["Attempt to falsify H1 using independent evidence"]
    D --> J
    J --> L["Confidence LIKELY/UNKNOWN; measure more"]
    K --> M{"Safe canary/control or historical replay evidence?"}
    M -->|Yes| N["Compare same path/load; verify mediator and user impact"]
    M -->|No| O["State verified scope and remaining uncertainty"]
    N --> P["RCA: verified scope / confidence / owner / rollback"]
    O --> P
    L --> P
~~~

### 21.1. Mười câu phải có trước khi dùng từ “gây ra”

1. **Đối tượng:** lỗi của request nào, source Pod/host nào, destination nào, port/protocol nào?
2. **Mẫu số:** rate trên eligible requests hay retries/connection attempts/packets?
3. **Time:** event timestamp, log ingest timestamp, clock skew và bucket interval khác nhau thế nào?
4. **Exposure:** request lỗi thực sự đi qua thành phần đã thay đổi không?
5. **Control:** cùng request class và tải nhưng không exposure có kết quả gì?
6. **Mechanism:** một thay đổi có thể gây ra lỗi kỹ thuật qua đường nào?
7. **First failure boundary:** từ DNS/connect/TLS/request/read, chỗ đầu tiên không tiến triển ở đâu?
8. **Independent evidence:** app trace, proxy/server logs, CNI/NAT counters, two-sided packets có khớp?
9. **Falsification:** data nào nếu có sẽ bác bỏ giải thích đang ưa thích?
10. **Remediation validation:** nếu sửa đổi, điều kiện canary/rollback và phép đo hậu kiểm ra sao?

Nếu chưa trả lời được một câu quan trọng, **không cần giả lập chứng cứ**. Ghi thiếu dữ liệu và mức tin cậy, rồi đo có chủ đích.

### 21.2. Biên dịch câu phát biểu RCA

| Câu thiếu căn cứ | Câu tốt hơn |
| --- | --- |
| “Deploy mới gây mất mạng.” | “Timeout tăng sau deploy; cần so cohort và connection reuse/route evidence.” |
| “BGP flap làm 504.” | “BGP event cùng window, chưa có bằng chứng HTTP request đi qua changed path.” |
| “NAT hết ports vì số connection tăng.” | “New connections/s tăng; chưa có allocation-error counters và translated tuple mapping.” |
| “Server span trống nên packet bị drop.” | “Server span vắng; cần xác minh sampling/log coverage và ingress TCP.” |
| “Sửa firewall làm hết lỗi.” | “Canary policy change làm affected flows succeed; control stable và flow-deny counter giảm.” |
| “Rollback fix 100%.” | “Sau rollback lỗi giảm; traffic/route/backend cũng thay, causal attribution còn hạn chế.” |

## 22. Mười ca điều tra lỗi gián đoạn: chỉ ra tương quan và bằng chứng nguyên nhân

### Ca A — Deploy và HPA cùng tăng: root cause là retry fan-out, không phải version label

**Triệu chứng:** Deploy `checkout-v4` lúc 10:05, HTTP 504 tăng lúc 10:06; HPA 10→30 Pods lúc 10:06. Nhiều dashboard tự đánh dấu deploy là “likely cause”.

**Dữ liệu:** app spans cho thấy version v4 **mỗi request gọi remote API ba lần retry ngay**, thay vì v3 chỉ một attempt (do thay retry policy). Các requests ở control v3 cùng source zone và backend không tăng attempts. NAT allocation errors lên cùng new connections/s và 504 ở remote hot destination. Backend healthy với những requests tới được. Canary tắt retry burst trên hai Pod v4 giảm new-connection rate và allocation errors, giữ tải/request mix tương đương.

**Kết luận:** có evidence mạnh cho **version change → retry fan-out → egress NAT pressure → một nhóm connect timeouts**, chứ không chỉ “deploy lúc 10:05”. **HPA scale-out là amplifier** và có thể là hậu quả tải, không mặc định root cause. Cần đo exact port allocation model, kiểm local conntrack và remote SaaS 429 để đánh giá phần errors khác. **Phép bác bỏ:** new attempts/s tương đương giữa v3/v4 hoặc failed flows đã có NAT mapping/SYN-ACK.

### Ca B — DNS record đổi đúng lúc, nhưng lỗi ở DB lock

**Triệu chứng:** DNS CNAME update 09:00, HTTP 504 bắt đầu 09:02, nhiều người muốn rollback DNS.

**Dữ liệu:** failed requests use **reused TCP/TLS sockets** đã established trước DNS change, server request IDs hiện trong logs và DB `pg_stat_activity` cho thấy lock wait 4,8 s. TCP retrans gần 0; HTTP gateway timeout 5 s. DNS answer mới chỉ ảnh hưởng những new connects, nhóm lỗi chủ yếu reuse.

**Kết luận:** **DNS change là temporal correlation, không phù hợp mechanism của các failed reused requests**. Với nhóm đã xác minh, **DB lock wait** là nguyên nhân gần hơn. Nếu một số new connects cũng fail, tách riêng, không dùng một RCA cho mọi 504.

### Ca C — Ứng dụng v2 mới chỉ lỗi ở zone-b vì network policy theo identity

**Triệu chứng:** errors tăng ngay sau deploy, chỉ Pods v2 zone-b có TCP connect timeout.

**Dữ liệu:** trace map source Pod UID và destination PodIP, CNI flow verdict DENY với đúng policy identity/5-tuple/time; source SYN được phát, backend không nhận. V2 rollout tạo ServiceAccount mới ở zone-b, policy chưa allow identity đó; v2 ở zone-a dùng different policy và khỏe.

**Kết luận:** **policy incompatibility do rollout thay workload identity** có evidence mạnh. Nêu chính xác policy rule/identity, không chỉ nói “deploy gây mất mạng”. Canaries sửa allowance hẹp, verify TCP SYN/SYN-ACK và application success cùng route. **Phép bác bỏ:** failing flow có ACCEPT verdict và TCP handshake complete.

### Ca D — BGP failover trùng giờ 504, nhưng SYN-ACK về đường sai

**Triệu chứng:** VPN BGP reconverges 14:10; branch site mất kết nối DB/HTTPS gián đoạn từ 14:11.

**Dữ liệu:** branch source SYN retrans; remote server pcap nhận SYN và phát SYN-ACK, branch source pcap không nhận. WAN return route shift qua ISP2 với ACL không allow translated source CIDR; reverse path flow logs có deny phù hợp. Route hiện tại sau recovery khác route trong incident.

**Kết luận:** **return-path route/ACL sau failover** gây TCP connect failures theo scope flow đã map, không chỉ “BGP flap”. Thay policy/route phải có network owner và rollback, đo lại cả hai chiều. **Phép bác bỏ:** branch TCP handshake succeeded mà 504 do HTTP backend.

### Ca E — TLS cert rotation “trễ 5 phút” do connection reuse

**Triệu chứng:** cert rotation lúc 12:00; từ 12:05 mới xuất hiện SSL errors ở 10% requests, khiến trực ca loại bỏ giả thuyết certificate do không cùng phút.

**Dữ liệu:** old HTTP/2 connections vẫn phục vụ, new TLS handshakes sau pool recycle báo `SSLHandshakeException: hostname verification failed` cho endpoint `api-new`; SNI và cert SAN mismatch. No SYN drops, TCP connects thành công. Error rate theo **new TLS handshake attempts**, không phải toàn requests.

**Kết luận:** cert/SNI mismatch có causal mechanism phù hợp temporal delay; sửa mapping theo approval và kiểm reconnects hai chiều. **Bác bỏ:** TLS verifies và request xử lý HTTP thành công trên những lỗi gán cho TLS.

### Ca F — TCP retrans counter tăng nhưng không thuộc flow thanh toán

**Triệu chứng:** HTTP 504 tăng lúc 16:00 và node `TcpRetransSegs` cũng tăng. Engineer kết luận NIC packet loss.

**Dữ liệu:** pcap/payment flow không có retrans bất thường; node đang chạy backup task gửi TCP hàng trăm MB qua một path khác, có RTO spikes; payment server trace cho thấy database lock wait. Node counter tổng không có labels per service.

**Kết luận:** retrans metric chung là **correlation sai đối tượng**, không là network root cause của payment requests. Kiểm per-socket 5-tuples và server lock. **Bác bỏ** khi evidence packet same payment flow có ACK loss đáng kể.

### Ca G — Remote SaaS 429 khởi phát retry storm rồi NAT cạn

**Triệu chứng:** Gateway 503/504 và connect timeout tăng cùng NAT port allocation failures, nên team định thêm egress IP.

**Dữ liệu:** remote HTTP 429 bắt đầu 11:10 (đã nhận L7 requests). Client retry không jitter từ 11:10:02, attempts/s tăng 12 lần, NAT allocation failures bắt đầu 11:11. Một số outbound connects mất trước server ingress. Sau canary giới hạn retry/backoff, allocation errors và 504 giảm dù gateway IP không đổi.

**Kết luận:** **SaaS rate limit là trigger**, **retry storm là amplifier**, **NAT allocation pressure là immediate cause** của một nhóm connect failures. Đề xuất retry budgets/idempotency trước khi capacity change và vẫn xác minh quota per-destination. Đây là chuỗi nhiều nguyên nhân, không một “root cause” đơn giản.

### Ca H — Chuyển path IPsec gây PMTUD black hole, không phải HTTP 413

**Triệu chứng:** large upload 10 MB thất bại sau SD-WAN failover; small requests cùng host thành công, lỗi xuất hiện gần thời điểm security policy update.

**Dữ liệu:** failed TCP data segments bị retrans theo size threshold. Underlay MTU thấp hơn sau tunnel failover, ESP/NAT-T overhead làm outer DF packet quá lớn; ICMP Fragmentation Needed Type 3 Code 4 bị chặn trên return path tới VPN endpoint. Remote không nhận large data; HTTP application không trả 413 vì body chưa đến.

**Kết luận:** **outer PMTUD feedback failure** có bằng chứng packet-size/flow/path, không phải “upload limit của HTTP”. Fix scoped PTB allowance/inner effective MTU (MSS clamp chỉ TCP) với approval, retest UDP/IPv6 nếu liên quan. **Bác bỏ** nếu HTTP 413 rõ ràng từ proxy và TCP healthy.

### Ca I — Rollback thành công chỉ vì tải đồng thời giảm

**Triệu chứng:** v3 deploy lúc 17:00; errors tăng 17:05; rollback 17:20; errors về gần 0 lúc 17:22.

**Dữ liệu:** traffic giảm 80% do flash sale hết lúc 17:19. v3 và v2 cả hai cùng lỗi khi concurrency >2.000; đối chứng v2 trước 17:20 có p99 tăng dưới cùng tải; backend DB CPU gần saturation và connection pool pending tăng. Re-test an toàn ở staging với tải tương đương khiến cả hai versions đều xấu.

**Kết luận:** rollback coincides with recovery, nhưng **evidence không ủng hộ v3 là nguyên nhân chính** của saturation. Nguyên nhân cần điều tra là capacity/DB queue/connection holding. **Bác bỏ:** v3 có error cao hơn v2 tại cùng traffic mix/path trong kiểm soát.

### Ca J — Alert timestamp tạo hiểu lầm thứ tự vì ingest delay

**Triệu chứng:** firewall DENY dashboard xuất hiện lúc 09:07, app errors được log lúc 09:05, team nói “firewall không thể gây lỗi vì deny đến sau”.

**Dữ liệu:** Firewall event time thật 09:04:58 nhưng log batch tới collector lúc 09:07; client SYN ở 09:05 gặp DENY tại hook. Client node clock +70 ms, firewall clock -30 ms; timestamps đã được hiệu chỉnh. Cặp source/capture, CNI verdict và route change xác nhận first-failure boundary.

**Kết luận:** **firewall drop có thể đã xảy ra trước app timeout**, dù dashboard ingest sau. Ghi event-time và ingest-time tách biệt, clock uncertainty và flow mapping. **Bác bỏ:** nếu event time của DENY sau request đã thành công hoặc không match 5-tuple, không gán.

### 22.1. Nhìn những ca có nhiều cơ chế

Một incident có thể vừa có HTTP 429/remote overload, vừa NAT port exhaustion, vừa sampling gaps. Phân loại **trigger, mediator/amplifier, immediate failed stage, user impact** cho các request subsets. Kết luận **VERIFIED trên một nhóm** không phải giải thích mặc định **100% lỗi gián đoạn**.


## 23. Mười bài tập thực hành có hướng giải

### Bài 1 — Tỷ lệ lỗi thật khi lưu lượng tăng

**Đề:** 10:00–10:05 có 1.000 requests, 20 errors. 10:05–10:10 có 10.000 requests, 60 errors. Engineer nhận xét “sau deploy số lỗi tăng gấp ba, deploy gây suy thoái”.

**Hướng giải:**

\[
p_{\mathrm{before}}=20/1000=2\%,\quad
p_{\mathrm{after}}=60/10000=0.6\%
\]

Số errors tuyệt đối tăng nhưng **rate giảm**. Chưa có evidence deploy gây lỗi, vì denominator thay. Cần stratify same route/zone/payload, kiểm server/packet và nguyên nhân tải tăng. Nếu user-impact SLO tính tỷ lệ logical requests, dùng denominator ấy, không dùng outbound attempts.

### Bài 2 — Biểu đồ cùng giờ không phải cơ chế

**Đề:** Cloud NAT `active connections` và HTTP 504 cùng tăng lúc 13:00; không có NAT port-allocation failures, HTTP 504 proxy logs nói backend SQL timeout. Có thể kết luận NAT cạn cổng?

**Hướng giải:** **Không.** NAT active tăng có thể là response to load, còn 504 do server waits. Thiếu metric đúng `allocation failures`, per-destination port/quota, translated tuple và SYN evidence. Để bác bỏ backend hypothesis, cần show backend không nhận request đúng flow hoặc timeouts xuất hiện trước server; ở đây SQL wait có evidence mạnh hơn. Không thêm NAT IP chỉ từ active count.

### Bài 3 — Chỉnh thứ tự khi log ingestion bị trễ

~~~text
Client event time: 10:05:20.000 UTC, connect starts
Client error log time: 10:05:23.050 UTC
Firewall packet event time: 10:05:20.015 UTC
Firewall log ingest time: 10:07:50 UTC
Collector dashboard visible: 10:07:51 UTC
~~~

**Câu hỏi:** firewall event xảy ra trước hay sau client timeout? Dữ liệu nào còn cần?

**Hướng giải:** Theo event time, firewall event xảy ra **sau connect bắt đầu nhưng trước timeout**. Ingest lúc 10:07 không phải packet time. Cần **clock offset, firewall rule/action, source/dest tuple, capture interface and coverage** mới kết luận firewall deny thuộc đúng request và gây timeout. Không tính one-way latency 15 ms nếu clocks chưa đủ đồng bộ.

### Bài 4 — Phân biệt DNS event với reused TCP socket

~~~text
10:00 DNS record updated
10:03 application read timeout
Trace: reused HTTP/2 TCP socket opened at 09:40
Backend request ID found, SQL lock wait 5s
No new DNS query and no new TCP SYN for this request
~~~

**Hướng giải:** Với failed request đã map, DNS update không là giải thích trực tiếp cho read timeout; **server SQL lock** là giả thuyết mạnh. Vẫn kiểm client cache/new connects cho nhóm khác, tránh kết luận “DNS không bao giờ liên quan incident”. Không thay DNS chỉ vì cùng 3 phút.

### Bài 5 — Simpson's paradox trong error rate

**Đề:** Trước: requests nhỏ 100 (1 lỗi), lớn 900 (90 lỗi). Sau: nhỏ 900 (18 lỗi), lớn 100 (15 lỗi). Error rate tổng giảm hay tăng? Mỗi nhóm ra sao?

**Giải:** Trước \(91/1000=9.1\%\); sau \(33/1000=3.3\%\): tổng giảm. Nhưng nhỏ \(1\%\to2\%\), lớn \(10\%\to15\%\): **cả hai nhóm đều xấu hơn**. Nhận định “phiên bản sau tốt hơn” chỉ theo tổng rate có thể sai do traffic mix. Giữ route/payload strata khi so deploy hoặc remediation.

### Bài 6 — TCP SYN/return path và giả thuyết BGP

**Đề:** Sau BGP event, client trace cho thấy connect timeout. Source pcap có SYN retrans; server pcap nhận SYN và trả SYN-ACK; source không thấy SYN-ACK. Engineer nói server “không nhận request”.

**Giải:** HTTP handler chưa nhận request vì TCP handshake chưa hoàn tất, nhưng **server kernel đã nhận SYN**. Nghi return path/NAT/firewall/asymmetry hơn backend HTTP; kiểm two-sided tuple mapping, time sync, ACL/drop counters và route changes. Nếu client nhận SYN-ACK đầy đủ, phải chuyển sang TLS/HTTP. Chưa định vị router cụ thể chỉ từ source packet loss.

### Bài 7 — Phân tích retry storm vs source root cause

~~~text
11:10:00 SaaS starts HTTP 429
11:10:02 SDK retries same POST 5x with no jitter
11:10:07 new TCP connects/s increases 10x
11:10:15 NAT allocation failures > 0
11:10:20 connect timeouts rise
~~~

**Hướng giải:** Đây là **chuỗi causal hypothesis**: 429 trigger, unbounded retry amplifier, NAT allocation pressure immediate cause cho một nhóm new connections; cần flow/counter/remote evidence để verify. Đừng gọi NAT shortage là nguyên nhân đầu duy nhất. Retry POST có thể không idempotent, nên sửa retry cần idempotency/budget contract, backoff with jitter và canary.

### Bài 8 — Difference-in-differences cần điều kiện gì?

**Đề:** Trước: zone-b 1% lỗi, zone-a 1%. Sau: zone-b 5%, zone-a 2%. Tính DiD và nêu vì sao không được kết luận “routing gây 3% lỗi”.

**Giải:**

\[
(5-1)-(2-1) = 3\text{ điểm phần trăm}
\]

Tính **excess change** của zone-b so control, không tự xác định nguyên nhân. Cần giả định parallel pre-trends, không spillover, group composition/traffic/backend comparability; packet policy/route evidence cho affected flows. Nếu zone-b nhận các request lớn còn zone-a nhận healthz, DiD không đáng tin.

### Bài 9 — Thiết kế canary an toàn để kiểm giả thuyết source-port exhaustion

**Đề:** Sau client library upgrade, new connections/s tăng và connect timeouts xuất hiện ở một NAT destination. Muốn thử tối ưu HTTP connection pooling nhưng không được thay cloud routes hoặc bắn load vào SaaS.

**Hướng giải:**

1. Chọn source Pods canary/control ở **cùng zone/egress NAT resource**, cùng remote IP:port, protocol và request class; nếu không thể, nêu confound.
2. Lấy baseline logical requests, attempts/s, `new connections/s`, active pool, NAT allocation failures, connect timeout rate.
3. Canary **chỉ sửa reuse/pool behavior** với approval, giữ retries/traffic tương đương.
4. Đo predicted mediator: new connections per request giảm; NAT allocation errors có giảm đúng resource/window không.
5. Kiểm user 5xx/p99, upstream 429, node conntrack, FD, payload/data throughput.
6. Abort/rollback khi 5xx, latency hoặc resource guardrails vượt ngưỡng.
7. Nếu canary tốt nhưng control khác backend routing/load, hạ độ chắc chắn và điều tra lại.

Một lần `curl 200` không đủ cho sự cố intermittent dưới 1% error rate.

### Bài 10 — Viết báo cáo khi chưa đủ chứng cứ

**Đề:** Error spike 2% trong 10 phút. Deployment 09:00, router maintenance 09:01, client HTTP 504 09:02. Không có per-request trace, source pcap hay gateway flow logs; chỉ có counters tổng 5 phút. Prime yêu cầu “xác định root cause”.

**Đáp án mẫu:**

> “**OBSERVED:** HTTP 504 tăng trong 09:02–09:12 UTC; deploy và router maintenance xảy ra gần window. **UNKNOWN:** chưa biết request lỗi đã đi qua changed route, còn proxy/server processing, NAT/conntrack, DNS/IP/cert và sampling chưa kiểm. Chưa đủ cơ sở gán nguyên nhân cho deploy hay router. **Next steps:** xác minh UTC event-vs-ingest timestamps; lấy source/destination cohorts/route history, full exception/trace, proxy upstream error, server logs, SYN/retrans/capture ở đúng source; tạo H1 router return path và H2 backend delay với dấu hiệu bác bỏ. Chỉ sau đó đề xuất change/canary có approval.”

**Không đạt:** “Router bảo trì trước nên chắc chắn làm 504; hãy tắt firewall và reset mạng.” Đây là **post hoc** và thay đổi nguy hiểm.

### 23.1. Thang tự đánh giá

Một bài thực hành có chất lượng khi:
- Tính đúng tỷ lệ và denominator, không so số lỗi thô;
- Phân biệt event time với ingest/alert time;
- Chọn control cùng request class/source/route/tải hoặc chỉ ra khác biệt;
- Nêu mechanism đủ cụ thể và phép đo có thể bác bỏ;
- Dùng đúng data plane evidence để chứng minh first-failure boundary;
- Báo confidence phù hợp, không biến unknown thành verified;
- Có scope và bảo vệ production data/rollback.


## 24. Mẫu phiếu điều tra và RCA: tách OBSERVED, EXPLAINED và VERIFIED

### 24.1. Phiếu thu thập dữ liệu theo incident

~~~text
INCIDENT ID / severity / owner / UTC time window:
User-visible symptom and error class:
Eligible logical request count, error count/rate:
Time series granularity, sampling, missing buckets:
Source app/service, version, Pod UID/VM/node/zone:
Request path/method/payload class, protocol/IP family:
Destination logical hostname and actual IP:port:
Proxy/sidecar/mesh/NAT route and per-hop identities:
Client TCP connection reused or new; attempt/stream ID:
Timeline event time vs log ingest/alert time:
Clock offset/uncertainty, time sync source:
Changes near incident (deploy/feature flag/route/SA/cert/DNS/HPA):
Which changed component was actually in failing flow path?
Baseline cohort and comparable control cohort:
Traffic rate, concurrency, retry rate, requests per connection:
DNS selected A/AAAA and cache/TTL evidence:
Effective source/return routes, BGP/route history:
Client pool acquisition, connect, TLS, response timings:
Client exception with full nested causes, request/trace IDs:
TCP SYN/SYN-ACK/ACK, retrans/RTO, RST and sender:
Source/server capture points, netns, filters, packet drops:
CNI/firewall flow verdicts and matched source/dest/port/time:
Conntrack count/max/insert failures and NAT allocation failures:
Original/translated tuple evidence and NAT resource ID:
TLS SNI/certificate/ALPN/mTLS alert:
HTTP/gRPC status, proxy upstream flags, retries:
Backend request arrival, processing/DB lock/wait events:
Request/response body bytes and stream completion:
H1 predicted mechanism, supporting/falsifying observations:
H2 predicted mechanism, supporting/falsifying observations:
Common cause/confounders/reverse causation considered:
Last confirmed successful boundary:
First confirmed failed/unknown boundary:
Immediate failure, trigger and amplifying factors:
Confidence OBSERVED/LIKELY/VERIFIED/UNKNOWN and exact scope:
Change proposed and evidence for target component:
Change owner/approver, canary cohort, stop conditions:
Rollback plan and possible state disruptions:
Before/after same-source/path/load, sample size and result:
Data sensitivity, access controls, redaction and retention:
Unresolved gaps, next action and owner:
~~~

### 24.2. Mẫu bảng timeline có ghi chất lượng nguồn

| Event time (UTC) | Ingest/alert time | Sự kiện | Nguồn | Mức tin cậy |
| --- | --- | --- | --- | --- |
| 10:05:00.000 | 10:05:01 | Rollout v2.8.2 bắt đầu | Deployment audit | VERIFIED event, chưa causal |
| 10:05:35.000 | 10:05:38 | New TCP connect attempts tăng | Client telemetry | OBSERVED, cần per-instance |
| 10:05:40.000 | 10:06:20 | NAT port allocation errors tăng | NAT metrics 1-min | LIKELY, sampled/aggregated |
| 10:05:41.050 | 10:05:41.120 | Client SYN no SYN-ACK | Source pcap | VERIFIED at source |
| 10:05:44.000 | 10:05:45 | Connect timeout logged | App log | VERIFIED caller outcome |
| 10:06:00.000 | 10:06:20 | Control zone no new errors | Metrics | OBSERVED, source cohort matched |

**Không lấy hai chữ “VERIFIED” ở hai rows làm Verified causality tự động**; cần mapping source/dest/translated tuple và mechanism tới failure boundary. Timeline giúp quản lý gaps/chồng lớp.

### 24.3. Mẫu kết luận VERIFIED có scope

> “Từ 10:05–10:16 UTC, các new TCP connections từ `billing-api` version v2.8.2 tại zone-b tới `203.0.113.40:443` tăng đáng kể sau khi retry policy triển khai. App telemetry xác minh mỗi logical request tạo nhiều attempts hơn v2.8.1; NAT egress resource đúng của zone-b ghi allocation failures tăng cùng port pressure, source pcap cho thấy affected connects không tới peer, và remote-side capture (có coverage phù hợp) thiếu SYN của những attempts đã được map. Canary giới hạn retry fan-out trên nhóm cùng route/load làm new connects/s và allocation failures giảm; control tiếp tục lỗi. **Kết luận:** retry fan-out là tác nhân được xác minh gây NAT pressure và connect timeout cho **nhóm new connections thuộc zone-b/đích này**. HTTP 429 remote cũng hiện diện và cần RCA riêng cho trigger. Chưa khẳng định tất cả HTTP 504 ở mọi zones do NAT.”

Một kết luận tốt tách **trigger (SaaS 429), amplifier (retry), failure boundary (NAT allocation), user outcome (connect timeout/504)**, và nêu nhóm không được bao phủ.

### 24.4. Mẫu kết luận LIKELY khi thiếu capture remote

> “HTTP connect timeouts tăng sau route failover 12:20 UTC ở subnet branch-a. Source pcap có SYN retrans, cloud route audit cho thấy next hop thay đổi và CNI/firewall drop counters cùng window tăng. Chưa có remote ingress capture hoặc translated tuple mapping hoàn chỉnh; **return-path/policy issue là giả thuyết có bằng chứng hỗ trợ**, chưa xác minh được hop drop. Bước kế tiếp: đối chiếu firewall deny record theo source/dest/port và lấy capture phía remote trong cửa sổ tái hiện được phép. Không đề xuất mở all-ports.”

### 24.5. Mẫu kết luận bác bỏ tương quan hấp dẫn

> “DNS record thay lúc 09:00 và HTTP 504 tăng lúc 09:02. Tuy nhiên, các failing requests đã dùng TCP/TLS connections reused từ trước; backend nhận đúng request IDs, server traces cho thấy DB lock wait khoảng 4,8 giây và proxy chạm deadline 5 giây. Với **nhóm requests được đối chiếu**, DNS change không giải thích failure stage; **backend transaction lock wait** có cơ chế và evidence mạnh hơn. Các new TCP connections không được bao phủ bởi trace này sẽ được điều tra riêng nếu vẫn có errors.”

### 24.6. Khi không có quyền remote evidence

Nếu đối tác SaaS không cho packet/log, vẫn có thể báo:
- VERIFIED **client observed connect timeout** hoặc client received HTTP 429;
- LIKELY nếu local NAT allocation metric/port pressure cùng flow/time;
- UNKNOWN exact router/hop drop nếu không có remote-side view;
- Next steps rõ ràng để nhờ vendor cung cấp source public IP/timestamp/dest/connection trace.

**Không tự dựng server logs hoặc khẳng định vendor đã nhận packet** chỉ vì local flow log ACCEPT.

## 25. Checklist an toàn khi chữa lỗi gián đoạn

### 25.1. Những việc không làm chỉ vì “cùng giờ”

~~~text
Do not run without verified hypothesis and approved change:
- Disable firewall/NetworkPolicy/SG/NACL broadly
- Reset production routes/BGP peers or tear down VPN tunnels
- Flush conntrack / NAT mappings or restart every gateway
- Disable TLS certificate checks or mTLS
- Scale all Java connection pools to arbitrary max sizes
- Increase every TCP/read/request timeout to minutes
- Change DNS TTL to zero or flush all caches everywhere
- Disable IPv6 or QUIC fleet-wide to hide one path
- Turn on full-payload capture/logging on all production traffic
- Launch unbounded traffic generators at external SaaS or DB
- Restart all Pods before saving incident evidence
~~~

Các bước ấy có thể làm gián đoạn connections đang hoạt động, phá tracking state, thêm security risk và khiến RCA không thể xác định vì **nhiều biến đã đổi cùng lúc**.

### 25.2. Quy tắc tối thiểu cho thay đổi có phê duyệt

1. **Object scope:** một NAT gateway/route, source namespace, TCP MSS rule, client pool, DNS cache lifecycle hoặc backend SQL cụ thể.
2. **Owner và approval:** ai chịu trách nhiệm business/network/security, có được phép test không.
3. **Baseline:** lỗi rate, eligible traffic count, per-stage latency, connection attempts, drops/counters ở cùng source/destination.
4. **Expected causal mediator:** thay rule phải giảm **DENY** đúng flow; thay retry policy phải giảm **new connection attempts**; sửa backend lock phải giảm DB wait.
5. **Canary and control:** cùng tải/route/protocol/payload, với đủ samples và tiêu chí thất bại.
6. **Abort threshold:** nếu 5xx/p99/user impact tăng, revert ngay theo playbook đã duyệt.
7. **Rollback side effects:** route/SA/cache/socket reset có thể làm mất in-flight sessions; cân nhắc drain.
8. **Aftercare:** đối chứng những flows khác, IPv4/IPv6, TCP/UDP, zones và long-lived sessions.

### 25.3. Đo trước/sau đúng điều kiện

~~~text
BEFORE:
  time window, source workload UID, version, zone:
  logical request rate and error rate, confidence/sample count:
  route, target actual IP:port, protocol, source/NAT IP:
  connection new/reused ratio, retries per request:
  stage metrics DNS/TCP/TLS/HTTP and proxy upstream:
  NAT/conntrack/CNI/firewall/capture evidence:
  backend processing and business outcome:

CHANGE:
  exact object/config and owner/approval:
  expected mediator metric and narrow target:
  canary cohort/control cohort and stop condition:
  incidental restart/route/DNS/backend placement effects:

AFTER:
  same source/dest/route/protocol/load/request class:
  user errors, attempts, connect/TLS/read failures:
  predicted mediator change and packet evidence:
  controls and unaffected services:
  remaining unknown/error groups and rollback decision:
~~~

Một tỷ lệ lỗi 0% sau change chỉ đáng tin khi đủ số mẫu và cùng điều kiện. Nếu trước 10.000 requests, sau 20 requests, kết luận “đã sửa vĩnh viễn” không có căn cứ. Khi changes làm giảm retries nhưng tăng HTTP p99, phải cân đối user outcome/availability chứ không chỉ một NAT counter.

### 25.4. An toàn của logs/traces/pcap

- Lọc theo route/instance/time, không bật tất cả payload để tìm một flow.
- Che Bearer tokens, cookies, HTTP query strings, SQL literals, user IDs và IP nhạy cảm theo chính sách.
- Giữ record về capture points, permissions, time sync, dropped packets và sampling.
- Không đăng pcap/JFR/heap dump trực tiếp vào kênh công cộng; lưu secure storage có retention.
- Làm read-only triage trước khi bật debug/trace mức cao hoặc kiểm thử tải có thể ảnh hưởng production.
- Không dùng trace ID từ client như authentication token; nó là correlation metadata, có thể spoof.


## 26. Ba mươi ngộ nhận về tương quan và nhân quả trong troubleshooting

| Ngộ nhận | Vì sao sai và cần đo gì |
| --- | --- |
| “Sự kiện A xảy ra một phút trước lỗi B, nên A gây B.” | Thứ tự trước–sau cần thiết nhưng không đủ; kiểm cơ chế và confounders |
| “Hai series có correlation 0,98 thì chắc có nhân quả.” | Trends/common cause/reverse direction tạo correlation cao |
| “Alert tới sau lỗi nên alert không liên quan dữ liệu lỗi.” | Alert là hệ quả, evaluation/ingest delay khác packet event time |
| “Firewall log tới collector sau timeout thì không thể gây timeout.” | So event-time và clock offset, không chỉ ingest-time |
| “Rollback xong lỗi giảm chứng minh code bug.” | Rollback đổi sockets/caches/routes/load đồng thời |
| “Canary tốt hơn nghĩa change chắc chắn đúng.” | Kiểm load, zone, backend, route và selection bias |
| “Hai dashboard giống nhau là hai bằng chứng độc lập.” | Có thể cùng upstream metrics/log source |
| “HTTP 504 trùng BGP flap chắc do router.” | Cần exact flow đi qua route và packet/return-path evidence |
| “DNS record thay nên mọi connection đang mở đều fail.” | Reused TCP/TLS sockets có thể không resolve lại |
| “Một lần dig bây giờ đúng loại bỏ DNS incident.” | DNS cache/TTL/answer lịch sử có thể khác |
| “Hikari pool timeout chứng minh DB TCP connect lỗi.” | Caller có thể chờ leases do SQL lock/leak, chưa có SYN |
| “Read timed out chứng minh packet loss.” | Backend có thể chưa gửi bytes do processing/queue |
| “TCP retransmissions tổng tăng nghĩa request này mất gói.” | Counter shared node có thể thuộc flow khác |
| “Không có SYN trong trace window là bị firewall.” | HTTP2/gRPC pooled sockets reused từ trước |
| “Một trace ID tương ứng đúng một TCP socket.” | Reuse/multiplexing/retries/proxies tạo nhiều-nhiều |
| “Server span vắng nghĩa server chưa nhận packet.” | Sampling, propagation/exporter hoặc disabled instrumentation |
| “Flow log ACCEPT nghĩa backend HTTP 200.” | Verdict chỉ tại hook, không là delivery/application outcome |
| “Cloud NAT connections tổng vượt 65k là chắc hết port.” | Allocation/quota per dest/source/NAT IP/product có semantics khác |
| “TCP TIME_WAIT nhiều chứng minh NAT source-port exhaustion.” | Local TCP states khác NAT mapping lifetime |
| “HTTP 429 luôn do mạng chậm.” | Rate-limit response đã tới L7; có thể kích hoạt retry storm |
| “gRPC DEADLINE_EXCEEDED luôn do connect timeout.” | Channel wait, stream queue, backend, transport, overall deadline |
| “TCP established nghĩa TLS và HTTP chắc chắn khỏe.” | SNI/cert/proxy/backend còn có thể lỗi |
| “TLS handshake lỗi sau cert rotation luôn do certificate.” | Route/PMTU/proxy/CPU có thể làm handshake timeout; kiểm alert |
| “Ping nhỏ OK nghĩa HTTPS upload lớn OK.” | PMTU/fragmentation, TCP/HTTP/TLS khác ICMP nhỏ |
| “Zero error sau 10 requests nghĩa fix đã hết intermittent bug.” | Sample quá nhỏ; cần uncertainty, comparable load/time |
| “Số lỗi tuyệt đối tăng chứng minh reliability xấu hơn.” | Denominator/rate và request mix có thể thay |
| “p99 toàn fleet bằng trung bình p99 các Pods.” | Quantiles không cộng tuyến tính; cần histogram tổng đúng |
| “Không có trace/log là không có request.” | Sampling/retention/exporter/instance scope có thể thiếu |
| “DiD ra 3% nghĩa change chắc chắn gây thêm 3% lỗi.” | Cần parallel trends/no spillover/comparable cohorts + mechanism |
| “Muốn chứng minh phải cố ý tạo lại outage trên production.” | Có thể dùng observational evidence/canary an toàn; không gây hại |
| “Giảm timeout nghĩa hệ thống đã khỏe hơn.” | Có thể fail nhanh hơn nhưng user success/latency/resource chưa cải thiện |
| “Tăng mọi timeout sẽ xử lý lỗi gián đoạn.” | Có thể giữ connection/thread lâu, khuếch đại overload |
| “Mọi lỗi cùng một incident có cùng root cause.” | Trigger, amplifier, network failure và backend 503 có thể cùng tồn tại |
| “Không biết chính xác router drop thì không thể báo gì.” | Có thể báo VERIFIED client failure/LIKELY boundary và next evidence |
| “Sau thay đổi một HTTP 200 là kiểm chứng đủ.” | So logical request class, nguồn, route, nhiều mẫu/tải/giờ |
| “Nhiều log có timestamp giống nhau nghĩa có cùng TCP flow.” | Cần 5-tuple/per-hop mapping, connection/attempt IDs và clock quality |

### 26.1. Dùng ngôn ngữ không vượt quá dữ liệu

**Tránh:** “Do DNS”, “do network”, “do deploy”, “do NAT”, khi chỉ có biểu đồ trùng nhau.

**Ưu tiên:** “DNS update trùng window; hiện chưa biết IP được client chọn”, hoặc “Source thấy SYN, server không thấy trong capture đủ coverage và CNI verdict DENY map đúng flow; ranh giới chặn đã được xác minh.”

Nếu nhiều hypotheses còn khả thi, ghi **hạng ưu tiên và phép đo tiếp theo**, không cố chọn một kết luận cho đẹp ticket. Khi đã có verified root cause cho một nhóm, vẫn tách lỗi khác chưa giải thích.

## 27. Tổng kết và khung ghi nhớ cho ca trực tiếp theo

### 27.1. Bốn câu tách tương quan khỏi nhân quả

1. **Cùng giờ không?** Chuẩn hóa UTC event-time, sampling và bucket resolution để thấy association có thật hay do dashboard.
2. **Cùng đường đi không?** Map exact source, destination, zone/version, DNS selected IP, socket/attempt, proxy/NAT tuple để xác minh flow đã exposure thay đổi.
3. **Cùng cơ chế không?** Nếu H1 đúng, TCP SYN/ACK, TLS alert, backend wait, NAT allocation/drop hoặc HTTP error **phải có dạng được dự đoán**; tìm data bác bỏ.
4. **Còn giải thích khác không?** So matched controls, traffic/retries, route, server state và canary an toàn. Nêu mức chắc chắn đúng phạm vi.

### 27.2. Phân biệt trigger, amplifier, point of failure và outcome

~~~mermaid
flowchart LR
    A["Trigger<br/>Remote HTTP 429"] --> B["Amplifier<br/>Aggressive retries"]
    B --> C["Resource pressure<br/>New TCP connections"]
    C --> D["Failure boundary<br/>NAT allocation errors"]
    D --> E["Outcome<br/>Connect timeout / HTTP 504"]
~~~

Một RCA có thể cần nhiều tầng. Thay đổi retry policy giúp giảm NAT errors nhưng SaaS rate-limit vẫn tồn tại; thêm NAT capacity giúp connect nhưng retry storm vẫn quá tải remote. Chọn remediation nhắm đúng **nguyên nhân/cơ chế**, không chỉ triệu chứng cuối.

### 27.3. Tờ ghi nhớ để mang vào incident bridge

~~~text
WHAT: exact error/symptom, source and destination, rate/denominator
WHEN: UTC event window and clock/ingest quality
WHO: affected and matched healthy cohorts
WHERE: DNS -> route -> TCP/UDP -> TLS -> HTTP/proxy -> backend
WHY H1: predicted mechanism and first failure boundary
WHY NOT H2: disconfirming evidence and remaining gaps
EVIDENCE: request/attempt/connection IDs, 5-tuple, logs/capture
CONFIDENCE: OBSERVED / CORRELATED / LIKELY / VERIFIED / UNKNOWN
ACTION: smallest safe change, owner/approval, canary/rollback
VERIFY: same source/path/protocol/load, sample count, mediator + user outcome
~~~

### 27.4. Điều quan trọng nhất

**Tương quan theo thời gian là tín hiệu để chọn câu hỏi và nguồn đo, không phải câu trả lời nguyên nhân.** Một nguyên nhân đáng tin phải thỏa **đúng request/flow**, cơ chế hợp lý, bằng chứng network/application độc lập, phép bác bỏ cạnh tranh và hậu kiểm phù hợp. Nếu chưa đủ chứng cứ, kết luận đúng là **UNKNOWN/LIKELY có giới hạn**, kèm một phép đo an toàn và cụ thể.

**Nguyên tắc cuối:** trước khi nói “sự kiện này gây ra lỗi mạng gián đoạn”, hãy hỏi **“những yêu cầu lỗi nào thực sự đi qua thành phần đã đổi, sự kiện nào ở packet/socket/proxy/backend xảy ra trước timeout, đường nhân quả được dự đoán có xuất hiện, giả thuyết nào bị bác bỏ, và phép đối chứng nào loại trừ tác động của tải, time lag hoặc một sự cố khác?”**. Chỉ khi câu trả lời được hỗ trợ bởi dữ liệu đúng ranh giới mới sửa cấu hình; nếu chưa, tiếp tục đo thay vì đoán.
