# Đánh giá tải đột biến, cạn tài nguyên và hàng đợi tăng theo thời gian

## Mục tiêu học tập

Trong chương **Lỗi gián đoạn** của mô-đun **NETWORK_TROUBLESHOOTING**, các sự cố khó nhất thường không phải “mất mạng hoàn toàn” mà là **lỗi chỉ xảy ra vài chục giây lúc cao điểm**. Có thể người dùng báo timeout lúc 09:00 nhưng dashboard CPU trung bình năm phút chỉ 42%; một proxy trả 503 trong khi backend vẫn khỏe; hoặc TCP connect thành công nhưng HTTP response kéo dài 20 giây. Nếu điều tra bằng một phép ping sau khi sự cố đã hết, ta rất dễ kết luận sai.

Chủ đề **“Đánh giá tải đột biến, cạn tài nguyên và hàng đợi tăng theo thời gian”** yêu cầu tách ba hiện tượng có liên quan nhưng không đồng nhất:

- **Tải đột biến (burst):** tốc độ yêu cầu, byte, packet hay kết nối mới tăng nhanh trong một khoảng ngắn, có thể chỉ một vài giây.
- **Cạn tài nguyên/saturation:** một tài nguyên hoặc quota **giới hạn việc phục vụ** — CPU quota, worker/thread pool, file descriptors, ephemeral ports, NAT/conntrack entries, accept backlog, NIC PPS, disk I/O hoặc upstream connection pool.
- **Hàng đợi tăng:** công việc tới nhanh hơn được xử lý/đưa ra khỏi một hàng đợi trong khoảng quan sát, hoặc phần tử bị giữ lâu vì tác vụ chậm. Hàng đợi tăng có thể xuất hiện **trước** lúc timeout và **tiếp tục gây độ trễ** sau khi burst kết thúc.

Một đợt burst không nhất thiết gây lỗi nếu hệ thống còn headroom; CPU 100% không tự chứng minh tắc nghẽn mạng; và hàng đợi tăng không tự chỉ ra tài nguyên gốc nếu không biết **hàng đợi nằm ở đâu, tốc độ vào/ra, chính sách drop/retry và thời gian**.

Sau khi học, bạn có thể:

1. Xây dựng timeline cùng UTC cho **arrival rate, completion rate, in-flight, queue depth, wait time, service time, rejection, timeout và retry**.
2. Giải thích có điều kiện quan hệ giữa tốc độ đến \(\lambda\), năng lực phục vụ \(\mu\), backlog \(Q\) và định luật Little \(L=\lambda W\) trong hệ tương đối ổn định.
3. Phát hiện **microburst bị trung bình hóa** bởi scrape 1–5 phút; tách p50/p95/p99 latency, histograms và high-cardinality cohorts.
4. Phân biệt **TCP SYN backlog, accept queue, socket send/receive buffers, NIC ring, qdisc queue**, với **proxy pending queue, HTTP worker/thread pool, DB connection pool**.
5. Xác định dấu hiệu **CPU throttling, run queue, I/O wait, GC pause, memory pressure, file-descriptor limit, conntrack capacity, ephemeral port exhaustion và NAT mapping limits**.
6. Hiểu tác dụng của **backpressure, bounded queues, deadlines, retries, exponential backoff và load shedding**, đồng thời biết vì sao thay đổi thiếu kiểm soát có thể tạo retry storm.
7. Đọc counters và gauges theo đúng đơn vị, biết khi nào dùng **rate/delta**, khi nào dùng **mức tức thời**, và tránh chia sẻ một mẫu dashboard làm bằng chứng root cause.
8. Dùng các lệnh **chỉ đọc/ít tác động** trên Linux/Windows/Kubernetes, cùng PromQL minh họa và packet capture có giới hạn.
9. Ghép TCP retransmissions, timeout ở proxy, upstream timing, server queue/GC và application status theo cùng flow/request/time.
10. Thiết kế phép kiểm phân biệt, viết biên bản **Observed / Configured / Hypothesis**, đề xuất thay đổi có owner, approval, canary, rollback.

> **Nguyên tắc:** “Tải tăng rồi timeout” là **tương quan theo thời gian**. Để xác định root cause, cần chứng minh **hàng đợi nào tăng trước, tài nguyên nào đạt giới hạn, nó đã chặn tiến trình phục vụ ra sao, và hiện tượng nào chỉ là hệ quả**.

## 1. Sơ đồ hệ thống: mỗi tầng có thể là một hàng đợi khác nhau

Một request HTTPS tới backend có thể đi qua nhiều nơi xếp hàng:

~~~text
Client load generator / users
   |
   | request arrival λ(t), connection attempts, DNS, TCP/TLS
   v
Cloud / Edge LB
   | L4 connection limits / target selection / possible retry
   v
Ingress / reverse proxy
   | downstream connection pool, accept backlog, worker
   | upstream connection pool + pending request queue
   v
Service / Pod backend
   | OS TCP accept queue -> app worker/event loop/thread pool
   | in-process request queue / executor queue
   v
Downstream dependency
   | DB connection pool queue / disk I/O / RPC queue
   v
Response through proxy / LB to client
~~~

**Không phải tất cả các tầng đều có hàng đợi đúng tên này trong mọi triển khai.** Ví dụ một async event loop dùng cơ chế scheduling khác thread-per-request; cloud LB có mode L4/L7 và quotas riêng; một sidecar mesh có thể tạo thêm upstream TCP connection và pending queue. Vì vậy tài liệu incident phải bắt đầu bằng **sơ đồ thực tế** và vị trí instrument được.

### 1.1. Lý do một lỗi tầng ứng dụng trông như lỗi mạng

Nếu app giữ request trong worker queue quá lâu, client có thể báo `Read timed out` dù TCP handshake, TLS và route hoàn toàn tốt. Ngược lại, khi NIC RX ring drop packets, app có thể không nhận request mặc dù CPU dưới mức 30%. Cả hai có thể làm tăng p99 request latency, nhưng **điểm gây tắc** khác hẳn.

### 1.2. Bảng phân tầng: cái gì chờ ở đâu?

| Vị trí | Đơn vị hàng đợi / giới hạn | Dấu hiệu có thể quan sát | Không tự chứng minh |
| --- | --- | --- | --- |
| NIC RX/TX | Descriptor/ring, packets/bytes | Interface drop/error counters, ring occupancy nếu hỗ trợ | App worker pool cạn |
| Linux qdisc | Packet backlog, drops, requeues | `tc -s qdisc` | Bản thân IP route sai |
| TCP SYN / handshake | Pending embryonic connections | SYN retransmit, TCP ext counters, SYN-RECV | Ứng dụng đã chấp nhận request |
| TCP accept queue | Hoàn tất handshake đang chờ `accept()` | Linux `ss -lnt` Recv-Q/Send-Q theo kernel | Tất cả các HTTP requests đã xếp hàng |
| Socket send/receive buffer | Bytes kernel đang giữ | TCP window, skmem/Recv-Q/Send-Q | Worker app đã xử lý payload |
| Proxy upstream pool | Connections/pending requests | Pending requests, cx overflow, 503/504, connect timing | Backend network luôn drop |
| App executor | Tasks waiting/running | Queue depth, active threads, rejection | CPU luôn 100% |
| DB pool | Chờ free connection | Pending acquisition, timeout, active/idle pool | DB server luôn hết CPU |
| Storage | I/O requests, latency | Await/util/IO pressure, app dependency timing | Lỗi DNS hoặc TCP reset |
| NAT/conntrack | Mappings/state table | Allocation failures, insert/drop counters | Hàng đợi TCP accept trên app |

### 1.3. Một request có thể chờ ở nhiều hàng đợi

Ứng dụng có thể chờ 150 ms trong upstream connection pool, 500 ms trong app executor rồi 700 ms ở DB pool. Tổng client latency còn cộng network RTT, TLS, serialization và response transfer. **Không cộng p99 riêng của từng hop để ra p99 end-to-end**: các phân phối có thể tương quan và p99 không có tính cộng đơn giản. Cần per-request traces hoặc histograms phù hợp.

## 2. Thế nào là burst, saturation và backlog?

### 2.1. Burst không đồng nghĩa sustained overload

Ví dụ traffic bình thường 300 requests/second (RPS), có một burst 1.500 RPS trong 3 giây, rồi quay về 300 RPS. Nếu hệ thống có thể xử lý 2.000 RPS liên tục, burst đó có thể không gây queue. Nếu chỉ phục vụ 600 RPS, phần công việc vượt năng lực có thể tích lũy thành backlog.

Đơn vị tải phải rõ: **requests/s, new connections/s, active connections, packets/s (PPS), bytes/s (Mbps), RPCs/s, queries/s**. Một Mbps thấp không bảo đảm thiết bị khỏe nếu traffic gồm **rất nhiều packet nhỏ**, hoặc một số new connections/s cao có thể khiến TLS handshakes/conntrack quá tải dù Mbps không cao.

### 2.2. Saturation không bắt buộc có CPU 100%

Nếu bottleneck là worker pool có 32 threads đều chờ DB, CPU ứng dụng có thể thấp. Nếu Pod CPU quota 500 millicores trên node 64 cores, node CPU trung bình thấp trong khi Pod bị **CFS throttling**. Nếu port range hoặc NAT mapping pool cạn, CPU/NIC vẫn có headroom nhưng connections mới fail.

### 2.3. Queue build-up là dấu hiệu riêng theo thời gian

Một queue đang tăng đều cho thấy **tốc độ vào cao hơn tốc độ ra tại cửa sổ đó** hoặc công việc bị block. Nhưng **queue depth=0** không bảo đảm hệ thống không quá tải: bounded queue có thể **drop/reject ngay khi đầy**, upstream có thể backpressure làm request chưa tới queue, hoặc metric không đo đúng hàng đợi.

### 2.4. Hệ thống chịu tải có ít nhất ba kiểu kết quả

1. **Phục vụ đúng hạn:** request hoàn tất trong deadline, latency ổn.
2. **Giữ lại để chờ:** backlog tăng, latency/tail tăng, timeout đến sau.
3. **Từ chối/drop sớm:** 429/503, connection refuse/reset, SYN drop hoặc buffer overflow. Một hệ thống có load shedding tốt có thể **giữ queue thấp nhưng tăng rejection**, bảo vệ request còn lại.

Không coi rejected requests giảm sau khi tăng queue capacity là “đã chữa xong” nếu p99 latency và timeout tăng mạnh.

## 3. Mô hình định lượng: arrivals, service và độ dài hàng đợi

Gọi \(A(t_0,t_1)\) là số công việc đến trong cửa sổ; \(D(t_0,t_1)\) là số hoàn tất/rời hàng đợi; \(R(t_0,t_1)\) là số bị reject/drop/abandon. Với một queue **định nghĩa rõ ràng** và accounting nhất quán:

\[
Q(t_1) \approx Q(t_0)+A(t_0,t_1)-D(t_0,t_1)-R(t_0,t_1).
\]

Nếu metric chỉ đếm requests được hệ thống chấp nhận, các requests bị reject trước queue **không thuộc A**, và không được trừ lần nữa. Mô hình thay đổi theo loại queue; có thể còn retry/requeue/partial completions.

### 3.1. Arrival rate \(\lambda\) và effective service rate \(\mu\)

\[
\lambda \approx \frac{\text{requests arrived}}{\Delta t},
\qquad
\mu_{\text{observed}} \approx \frac{\text{requests completed}}{\Delta t}.
\]

**Phân biệt \(\mu_{\text{observed}}\) với maximum service capacity.** Khi tải đến thấp, completion rate thấp không có nghĩa service chỉ có khả năng xử lý bấy nhiêu. Khi queue đang đầy/saturated, observed completions mới là ước lượng về năng lực hữu hiệu trong điều kiện ấy.

### 3.2. Ví dụ backlog tích lũy

Giả sử service bình thường phục vụ khoảng 600 RPS trong điều kiện hiện tại:

~~~text
0–20 giây:
  arrival λ=900 RPS, service μ=600 RPS
  backlog tăng xấp xỉ (900-600) × 20 = 6.000 requests

Sau 20 giây:
  arrival giảm còn λ=300 RPS, service vẫn có thể xử lý 600 RPS
  backlog rút với tốc độ xấp xỉ (600-300)=300 requests/s
  drain time ≈ 6.000 / 300 = 20 giây
~~~

Đây là mô hình **lý tưởng hóa**: không có queue capacity bound, timeout/abort/retries, service slowdown do GC, hay thay đổi priority. Trên hệ thật, queue có thể chỉ chứa 1.000 và reject 5.000; hoặc clients timeout trong khi server vẫn làm công việc vô ích. Không lấy 20 giây lý thuyết làm cam kết phục hồi.

### 3.3. Queue drain time sau burst

Khi arrival sau burst \(\lambda_{\text{after}}\) thấp hơn năng lực thực tế \(\mu\):

\[
T_{\text{drain}} \approx \frac{Q_{\text{remaining}}}{\mu-\lambda_{\text{after}}}.
\]

Công thức chỉ hữu ích nếu \(\mu\) gần hằng và requests có đơn vị service tương đối đồng nhất. Nếu \(\lambda_{\text{after}} \ge \mu\), queue không tự rút với mô hình đó. Nếu service time tăng theo queue length hoặc phụ thuộc downstream, cần mô hình/đo chi tiết hơn.

### 3.4. Định luật Little \(L=\lambda W\) và giới hạn

Trong hệ tương đối **ổn định, đo cùng đối tượng và cửa sổ đủ dài**:

\[
L=\lambda W,
\]

trong đó \(L\) là trung bình số công việc trong hệ, \(\lambda\) là throughput ổn định của hệ, \(W\) là trung bình thời gian một công việc ở trong hệ. Ví dụ throughput 500 RPS và thời gian trung bình in-flight 0,2 giây cho \(L \approx 100\) requests.

**Không áp máy móc Little's Law lên 5 giây burst chưa đạt steady state**, và không ghép queue length của HTTP proxy với throughput của DB queries khác đơn vị. Phải thống nhất phạm vi: waiting queue riêng hay whole system (queue + in-service).

### 3.5. Vì sao chờ có thể tăng phi tuyến gần saturation?

Trong một mô hình M/M/1 đơn giản với arrivals Poisson, service exponential, một server, utilization \(\rho=\lambda/\mu\), thời gian trung bình trong hệ là \(W=1/(\mu-\lambda)\) khi \(\rho<1\). Khi \(\lambda\) tới gần \(\mu\), thời gian có thể tăng mạnh. Đây là **mô hình minh họa**, không phải công thức dự báo chính xác cho proxy đa worker, bounded queues, heterogeneous request sizes hoặc autoscaling workloads.

### 3.6. Queue capacity, queue depth và drop policy

Ba câu hỏi khác nhau: queue hiện có bao nhiêu items; queue cho tối đa bao nhiêu; lúc đầy nó **drop newest/oldest, block producer, reject HTTP, spill to disk hay shed load**? Một metric queue=100 ở capacity=100 khác queue=100 ở capacity=10000. Ghi cấu hình queue size **và** policy; không chỉ giá trị gauge.

## 4. Đọc latency và errors mà không để trung bình đánh lừa

### 4.1. Phân biệt request latency theo giai đoạn

~~~text
Client request
   | DNS lookup
   | TCP connect
   | TLS handshake
   | request write/queue at proxy
   | upstream connect / pending pool
   | backend queue + service/DB work
   | response bytes arrive
   v
Client completes or times out
~~~

Nếu client báo 10 giây timeout, cần biết **connect timeout, TLS timeout, response header/read timeout hay overall deadline**. Một số thư viện tính budget xuyên cả pipeline; số 10 giây ở client không tự cho biết 10 giây bị mất ở network.

### 4.2. Tail latency p95/p99

Một đợt burst có thể chỉ làm 1% requests chậm 15 giây, trong khi 99% còn lại 100 ms. Average latency rất nhỏ nhưng p99 có thể đáng báo động. Báo cáo nên có **p50, p95, p99 hoặc histogram buckets**, total counts và số requests trong cửa sổ. Nếu chỉ có 20 samples, p99 không ổn định; không báo p99 “chính xác tới millisecond” khi sample size nhỏ.

### 4.3. Không lấy trung bình các percentile

Nếu replica A p99=5s trên 10 requests còn replica B p99=100ms trên 100.000 requests, trung bình \((5s+100ms)/2\) **không** phải p99 của fleet. Cần **merge raw samples hoặc histogram buckets tương thích**. Trên Prometheus classic histograms, aggregate buckets theo đúng labels rồi mới gọi `histogram_quantile`; không tính average các per-pod p99.

### 4.4. Error rate có thể tăng muộn hơn queue

Timeline mẫu:

~~~text
09:00:00  arrival_rate increases
09:00:03  active workers at configured max
09:00:05  pending queue starts growing
09:00:12  request wait p99 exceeds SLO
09:00:20  client 20s deadlines begin expiring
09:00:25  proxy 503/504 increase
09:00:35  arrival_rate recovers, queue still draining
09:00:55  latency returns to baseline
~~~

Nếu chỉ xem metrics lúc 09:00:40, burst đã hết nhưng timeout vẫn cao. **Độ trễ giữa tín hiệu nguồn và hệ quả** là manh mối quan trọng; phải giữ event time chứ không chỉ dashboard current state.

## 5. Tần suất đo: microburst biến mất trong số trung bình

### 5.1. Ví dụ một phút che 5 giây quá tải

Một interface phục vụ trung bình 100 Mbps trong 55 giây và burst 1 Gbps trong 5 giây. Rate trung bình một phút:

\[
\frac{55\times100+5\times1000}{60}\approx175\ \text{Mbps}.
\]

Dashboard `175 Mbps` có thể trông an toàn so với link 1 Gbps, nhưng trong 5 giây có thể đạt line rate và gây qdisc/ring drops hoặc bufferbloat. Nếu cần điều tra, xem **max/percentile over short windows, packet drops, queue occupancy và spike time** thay vì chỉ 5 phút trung bình. Không nhất thiết thu 1 ms metrics trên mọi interface; chọn mức resolution theo rủi ro/chi phí.

### 5.2. Bốn thời gian khác nhau trong một biểu đồ

| Mốc | Ý nghĩa | Hệ quả điều tra |
| --- | --- | --- |
| Event time | Khi packet/request/GC pause xảy ra | Cần đồng bộ UTC/clock |
| Scrape time | Khi monitoring lấy mẫu | Spike giữa hai lần scrape có thể không thấy |
| Aggregation window | Khoảng dùng để tính average/rate | Windows dài che burst |
| Alert evaluation/notification | Khi rule được đánh giá/gửi cảnh báo | Có thể đến sau root event |

Một counter được scrape 30 giây/lần có thể phát hiện **tổng số drops tăng** nhưng không biết chúng tập trung vào giây nào. Một gauge như queue depth tăng rồi giảm giữa hai scrapes có thể **không xuất hiện**. Muốn biết microburst, cần short-interval metrics/histograms hoặc logs/events ở đúng điểm, với overhead được kiểm soát.

### 5.3. Counter, gauge và histogram có semantics khác nhau

- **Counter:** requests_total, errors_total, dropped_packets_total. Dùng delta/rate trên cửa sổ, lưu ý reset/restart.
- **Gauge:** current queue depth, active connections, workers busy, CPU use. Không áp `rate()` lên mọi gauge như counter; dùng min/max/avg/point-in-time tùy câu hỏi.
- **Histogram:** phân phối duration/size; có thể tổng hợp buckets khi nhãn/cấu trúc tương thích.
- **Event log/trace:** từng timeout, reject, queue wait, DNS failure, deployment/restart. Có sampling/drop nên không là ground truth hoàn chỉnh nếu thiếu coverage.

### 5.4. Chia nhóm để tránh Simpson's paradox

Fleet average CPU 40% có thể bao gồm 1 Pod luôn 100% và 9 Pods 33%. Tương tự một AZ/lb target bị hash vào nhiều requests nhưng fleet SLO vẫn đạt. Khi lỗi intermittent, group theo **replica, AZ/zone, node, source CIDR, endpoint, HTTP route, protocol, client type và connection age** nhưng tránh metric labels có cardinality vô hạn (user ID, raw IP, request ID).

### 5.5. So trước–trong–sau

Cửa sổ ít nhất gồm baseline trước burst, thời gian arrival tăng, giai đoạn queue build, giai đoạn errors và thời gian drain. Tránh chỉ cắt đoạn có lỗi rồi bỏ mất **tín hiệu sớm**. Ghi ngày giờ UTC, timezone app, clock skew và thời điểm rollout/autoscale để không nhầm deployment với root cause.

## 6. TCP: SYN backlog, accept queue và socket buffers không giống nhau

Một backend TCP server trên Linux có các trạng thái/giới hạn trước khi ứng dụng xử lý HTTP:

~~~text
Client SYN
   |
   v
Kernel TCP handshake state (SYN backlog / SYN cookies behavior)
   |
Client final ACK
   |
   v
Established connection waiting in accept queue
   |
Application accept() returns socket
   |
   v
App reads request / worker/event loop / downstream
~~~

Chi tiết handshake/queue handling có thể thay đổi theo kernel, SYN cookies, TCP Fast Open, socket options, load balancer và offload. **Không coi đây là một FIFO cố định bất biến của mọi OS.**

### 6.1. SYN backlog ≠ accept backlog

- **SYN backlog:** quản lý các kết nối chưa hoàn tất handshake theo đường TCP thông thường; SYN cookies có thể thay đổi cách kernel xử lý overload.
- **Accept queue:** các kết nối đã sẵn sàng chờ ứng dụng `accept()`, có giới hạn effective backlog chịu ảnh hưởng bởi application `listen(backlog)` và kernel limits.
- **Application request queue:** việc chờ sau khi socket đã được accept/read, nằm trong app/proxy, không xuất hiện đơn giản như TCP listen Recv-Q.

Nếu accept queue đầy do app không `accept()` kịp, một số clients có thể timeout hoặc retransmit; behavior còn phụ thuộc kernel settings như `tcp_abort_on_overflow`, SYN cookies và proxy/LB. Không suy tình trạng accept backlog chỉ từ một TCP timeout.

### 6.2. Linux ss -lnt đọc gì?

Trên Linux hiện đại, với socket **LISTEN**, `Recv-Q` thường biểu thị số connections trong accept queue đang chờ, `Send-Q` là giới hạn listen backlog hiệu lực theo kernel reporting. Đây **không phải** số HTTP requests waiting hoặc số SYN chưa được xác nhận.

~~~bash
# Đọc socket LISTEN, không thay cấu hình.
ss -lnt

# Chỉ khi được phép đọc process names:
ss -lntp
~~~

Nếu thấy LISTEN `Recv-Q` tiến gần `Send-Q` trong giai đoạn lỗi, đó là **dấu hiệu cần đối chiếu** với TCP overflow counters/app accept rate, không tự chứng minh router drop. Các socket `ESTAB` có `Recv-Q/Send-Q` đo bytes queued, **khác semantics của LISTEN**.

### 6.3. SYN retransmissions chỉ là dấu hiệu packet-level

Client capture có SYN, tiếp tục SYN retransmissions mà không thấy SYN-ACK. Khả năng gồm network/firewall drop, backend SYN backlog/state exhaustion, LB target issue, return path hoặc capture thiếu packet. Cần **capture backend ingress, TCP counters, listener state và reply**. Không gán root cause accept queue nếu packet SYN còn chưa được chứng minh tới backend.

### 6.4. SYN cookies không đồng nghĩa “không bị overload”

Nếu kernel dùng SYN cookies, một số state không được lưu như bình thường cho handshake. Counter SYN cookies có thể tăng khi ứng phó SYN backlog pressure; nó có thể là do spike hợp lệ, bot traffic hoặc kernel tuning/mode. **Không tuyên bố SYN flood** chỉ dựa trên cookies tăng, và cũng không coi cookie success là app backend đã khỏe.

### 6.5. Receive window và congestion window

TCP có **receiver advertised window** (khả năng nhận dữ liệu của phía nhận) và congestion window/cwnd (cơ chế tránh tắc nghẽn của sender). Zero/window-limited sending có thể do app phía nhận không đọc socket; retransmission/RTO có thể do mất packet hoặc ACK. **Một Send-Q lớn ở sender không chứng minh đường WAN tắc** nếu receiver app không consume bytes.

## 7. NIC ring, qdisc, driver drops và PPS giới hạn

Một NIC interface có thể bị quá tải theo **packets per second (PPS)** dù Mbps thấp. Microbursts packet nhỏ làm RX descriptor ring đầy, softirq/backlog tăng, hoặc TX qdisc bắt đầu drop; các drops này có thể xuất hiện trước khi CPU tổng thể quá cao.

### 7.1. Đường dữ liệu khái niệm trong Linux

~~~text
RX: Wire -> NIC RX ring -> driver/NAPI -> kernel processing
    -> IP/TCP socket receive queue -> application

TX: App -> TCP/IP stack -> qdisc/backlog -> driver TX ring -> Wire
~~~

Tùy driver, virtual NIC, XDP/eBPF, GRO/GSO/TSO, DPDK và offload, các giai đoạn khác nhau; một counter `rx_dropped` có semantics theo NIC/driver, không phải luôn chỉ do ring overflow.

### 7.2. Bộ đếm read-only có ích

~~~bash
# Trên đúng interface host/pod node được phép.
ip -s link show dev eth0

# Driver-specific counters, có thể không được hỗ trợ.
ethtool -S eth0

# Qdisc traffic backlog/drops; chỉ đọc.
tc -s qdisc show dev eth0
~~~

Đọc **delta giữa t0/t1**, ghi interface/driver/version. `ip -s link`, `ethtool -S`, `tc` có thể có các counter **khác phạm vi**; không cộng trừ chúng như cùng hệ kế toán. **Counter không đổi** không chứng minh mọi tầng không drop (mirror/host/proxy/client còn có giới hạn).

### 7.3. softnet và CPU network processing

Trên Linux, `/proc/net/softnet_stat` và `/proc/softirqs` có thể giúp đánh giá CPU network processing. Layout softnet_stat thay đổi theo kernel, số liệu thường được mã hóa thập lục phân; **không diễn giải từng cột bằng một công thức cố định cho mọi kernel**. Dùng bộ giải thích được kiểm chứng theo kernel version và so CPU affinity/IRQ queues.

### 7.4. Bufferbloat và queue delay

Tăng qdisc/NIC buffer có thể giảm short-term drops nhưng **tăng queueing delay** nếu upstream capacity không đổi; p99 TCP/HTTP latency có thể tệ hơn. Không dùng “tăng buffer/ring size” như phương án chữa mặc định. Đo queue length, occupancy/drop, RTT/retransmit, app deadlines, PPS/Mbps và xem traffic shaping/queue policy theo thiết kế.

### 7.5. Đừng tắt offload để làm đẹp pcap

`tcpdump` trên egress host có thể hiển thị bad checksums do checksum offload hoặc segments lớn do TSO/GSO; trên ingress có GRO coalescing. Tắt GRO/TSO/checksum offload là **thay đổi** có thể ảnh hưởng hiệu năng, không làm trên production chỉ để xác nhận giả thuyết.

## 8. Conntrack, NAT mappings và ephemeral port exhaustion

Một ứng dụng có thể mở hàng nghìn outbound sockets qua SNAT/NAPT, proxy hoặc cloud NAT gateway. Khi **số port/mapping hoặc conntrack table** chạm giới hạn, connections mới có thể fail dù existing connections và CPU vẫn tốt. Cần phân biệt **nguồn tài nguyên đang cạn**, không dùng nhãn chung “hết connection”.

| Nơi giới hạn | Tài nguyên thực | Biểu hiện cần kiểm chứng |
| --- | --- | --- |
| Local ephemeral ports | Source IP:port có thể cấp cho outbound sockets theo hệ điều hành và remote tuples | `EADDRNOTAVAIL`, bind/connect failure ở một số trường hợp |
| NAT translation port pool | Translated public IP:port/đích/protocol theo NAT behavior | Allocation failure, drops theo gateway |
| Firewall conntrack table | Session entries trong state table/zone | Insert failures, drops, full/eviction counters |
| Process file descriptor | Handles/socket descriptors trong process | `EMFILE`, `Too many open files` |
| Proxy upstream connection pool | Active connections và pending acquisition queue | Pool pending/timeout/overflow |
| TCP accept queue | Established sockets chờ application accept | LISTEN Recv-Q gần effective backlog |

### 8.1. Port exhaustion không đồng nghĩa conntrack exhaustion

Một NAT gateway có thể còn chỗ trong conntrack table nhưng không còn port mapping thích hợp cho **một destination IP:port cụ thể**. Ngược lại state table có thể đầy dù port pool còn khả dụng. Limit còn phụ thuộc NAT allocator/source IP pool, protocol, destination tuple và cloud product. **Không tính máy móc rằng toàn NAT chỉ có 65.535 sessions**, vì cùng source port có thể được tái sử dụng cho các remote endpoints tùy implementation.

### 8.2. Read-only Linux: đọc range và trạng thái

~~~bash
cat /proc/sys/net/ipv4/ip_local_port_range

# Chỉ khi kernel/module/netns có các file sau:
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Snapshot socket-level, có thể tốn chi phí nếu host rất nhiều sockets:
ss -s
ss -tn state time-wait | head -n 30
~~~

Đọc **delta counters giữa t0/t1** và so actual errno/connection creation rate. Nếu thiếu file conntrack, nguyên nhân có thể là module chưa bật, namespace/permission hoặc cloud/eBPF dataplane khác, **không** tự chứng minh mạng không dùng NAT.

### 8.3. TIME_WAIT nhiều chưa đủ chứng minh hết port

`TIME_WAIT` là trạng thái TCP bình thường của các sockets đóng; số lượng cao có thể do workload short-lived connections. Chỉ khi đi kèm **source port range, actual allocation errors, destination mix, NAT port reuse behavior và failures** mới có cơ sở nói port exhaustion. Không tự sửa global TCP timeouts, port ranges hoặc reuse flags trong lúc incident.

### 8.4. Các giới hạn NAT cloud có phạm vi riêng

Managed NAT gateways có counters/quotas về active connections, port allocation errors và dropped packets theo product/SKU. Một source subnet, public IP pool hoặc một destination có thể lỗi còn những nhóm khác vẫn khỏe. Ghi NAT gateway resource, destination IP:port, time window và provider metric semantics; không áp quy tắc conntrack Linux lên cloud NAT một cách máy móc.

### 8.5. HTTP keepalive ảnh hưởng tới NAT và port pressure

Nếu HTTP client ngừng reuse connections sau rollout, **requests/s có thể không đổi nhưng new TCP/TLS connections/s tăng mạnh**, gây port allocation/accept/TLS CPU pressure. Đo new-connections rate, active connections và connection lifetime **riêng** với HTTP RPS. Không xem bandwidth ổn là bằng chứng không cạn port.

## 9. Proxy và load balancer: pending requests khác active connections

Một reverse proxy có thể nhận downstream TCP/TLS bình thường nhưng **không cấp được upstream connection** do pool đầy, target unhealthy, circuit breaker, hoặc pending queue đạt max.

~~~text
Client downstream TCP/TLS established
       |
       v
Ingress route selection
       |
       v
Upstream connection pool
       +-- active connections >= limit?
       |        |
       |        +-- queue pending acquisition/request
       |                  |
       |                  +-- deadline/queue full -> 503/504/reset
       |
       +-- available -> selected backend -> application
~~~

### 9.1. Cần tách bốn tập metrics proxy

1. **Downstream** new/active connections, HTTP request rate, downstream closes.
2. **Upstream connection pool** active/idle/pending, connect wait, connection failures.
3. **Upstream requests** active/pending/retries, circuit breaker/overflow, per-route/cluster/target.
4. **Responses** status, response flags/details, connect time, time to first byte và total duration.

Envoy, HAProxy, Nginx và cloud L7 LBs có metric names và semantics riêng, tùy phiên bản/modules. Không mặc định một field có ở mọi hệ thống.

### 9.2. Proxy HTTP 503 không bắt buộc backend HTTP 503

| Dấu hiệu | Nguyên nhân cạnh tranh | Phép kiểm phân biệt |
| --- | --- | --- |
| Proxy 503 | No healthy upstream, circuit breaker, queue overflow, local reply | Proxy response code details, backend selection |
| Proxy 504 | Upstream connect/read timeout | Connect vs response wait, deadlines |
| HTTP 429 | Rate limiting/load shedding | Policy scope, rejected counters |
| Downstream RST | Proxy reset, local policy, peer close | RST origin, proxy stream logs |
| Client read timeout | Chờ ở proxy/app/dependency, lost reply | Request timeline và backend logs |
| Backend HTTP 200, proxy 503 | Other retry/attempt, proxy local error, clock skew | IDs/attempt list/selected target |

### 9.3. Mối liên hệ upstream queue và client timeout

Nếu pool max 100 connections, cả 100 đều bận, pending acquisitions tăng; client có thể hết hạn 3 giây trước khi request tới backend. **Backend access log không có request** trong tình huống này là bình thường. Không khẳng định packet bị firewall chặn vì app chưa log.

### 9.4. Đừng tăng queue size vô hạn

Tăng pending queue 100 thành 10.000 có thể giảm immediate 503 nhưng **kéo wait time vượt client deadline**, gây xử lý request đã bị client bỏ, tăng memory pressure. Giải pháp có thể là **bounded queue, rate limit, load shedding, adaptive concurrency, scale backend/dependency**, nhưng phải dựa vào đo đạc và change review.

### 9.5. Retry storm khuếch đại tải

Một request client được proxy retry 3 attempts khiến backend có thể thấy **nhiều attempts/request**; khi timeout tăng, retries lại sinh nhiều tải hơn, vòng lặp xấu. Đo **original RPS**, **upstream attempts/s**, **retry ratio** và **errors by attempt**. Retry budget/backoff với jitter phải tôn trọng idempotency/deadline, không tự bật unlimited retries.

## 10. App worker, event loop và downstream pool: nút thắt nằm sau TCP

### 10.1. Worker pool và request queue

Một app có thể accept TCP connections đều, nhưng `active workers` đã chạm giới hạn; request tasks vào executor queue và chờ. Nếu worker threads đang block DB, tăng CPU quota chưa chắc giải quyết. Ghi **workers busy, queue depth/capacity, oldest queued age, task rejection, service time**.

### 10.2. Một event-loop core bận trong khi node CPU thấp

Hệ thống có 32 cores, một event-loop thread bận 100% một core, tổng CPU có thể chỉ vài phần trăm. Một synchronous/blocking operation trên event loop có thể làm nhiều streams chậm. Đo **per-thread CPU, event loop lag, blocking operations**, không chỉ average CPU của node.

### 10.3. Các metrics có đơn vị khác nhau

| Metric | Đơn vị | Điều phản ánh |
| --- | --- | --- |
| Active worker threads | Threads | Số worker bận hoặc running tùy implementation |
| Executor queued tasks | Tasks | Công việc chưa tới worker |
| HTTP in-flight requests | Requests | Request chưa hoàn tất; không chỉ waiting |
| DB pool active connections | DB connections | Connections được lease |
| DB pool pending acquisition | Waiters | Tasks đang đợi DB connection |
| Rejected tasks | Count/rate | Queue/policy không nhận thêm |
| Queue wait time | Seconds | Thời gian trước khi bắt đầu xử lý |
| Service time | Seconds | Thời gian xử lý sau khi đã được cấp worker |

### 10.4. Logging giai đoạn thay vì chỉ total duration

~~~text
request_received_at
queue_entered_at
worker_started_at
db_pool_acquire_started_at
db_pool_acquired_at
upstream_response_received_at
response_completed_at
~~~

Nếu tổng 12 giây nhưng 11 giây là DB pool wait, hướng chẩn đoán khác 11 giây network RTT. Chỉ bật logging/tracing có giới hạn và che PII/tokens; không gửi request bodies lên ticket.

### 10.5. Backpressure, admission control và late work

Nếu downstream xử lý chậm, producer cần giảm tốc hoặc **reject sớm có kiểm soát**. Một bounded queue có thể làm 429/503 tăng nhưng giữ latency của accepted requests; unbounded queue có thể đẩy hệ thống tới OOM. Nếu client deadline 3s mà backend vẫn làm request 30s sau khi client bỏ, capacity bị chiếm bởi **late work**. Đo cancellation propagation và idempotency trước khi điều chỉnh.

### 10.6. Thêm threads có thể tăng contention

Khi DB pool max 30 connections, tăng worker từ 100 lên 1.000 có thể làm hàng đợi acquisition tăng, memory/context-switch overhead lớn. Chỉ tăng concurrency nếu chứng minh bottleneck **là giới hạn workers** và downstream còn headroom.

## 11. DNS, TCP, TLS, HTTP và dependency: lỗi cùng biểu hiện khác tầng

Một spike **new connections/s** có thể làm DNS resolver, NAT allocator, accept queue và TLS crypto CPU bận dù HTTP RPS không tăng. Một HTTP/2 connection lại có thể chứa nhiều concurrent streams, dẫn đến bottleneck stream concurrency/flow control dù new TCP connections/s thấp.

| Lỗi/triệu chứng | Giai đoạn cần kiểm tra | Không chứng minh |
| --- | --- | --- |
| `UnknownHostException` | Resolver/cache/search/domain DNS | TCP SYN tới backend đã đi |
| `Connect timed out` | TCP SYN/SYN-ACK, NAT, listener, route | HTTP app chậm |
| `Connection refused` | TCP RST origin/listener/firewall reject | DNS sai |
| `TLS handshake timeout` | TLS accept/crypto/cert/MTU/transport | TCP chắc chưa connect |
| `Read timed out` | Đã connect, response/queue/backend chậm | DNS outage |
| HTTP 503/504 | Proxy local vs upstream response/timeout | Backend tự trả status |
| gRPC `DEADLINE_EXCEEDED` | Overall RPC budget, queue/service/network | Router drop packet |
| `EMFILE` | FD/process limit | WAN packet loss |

### 11.1. DNS bị quá tải có thể kéo dài sự cố

DNS resolver gặp timeout/SERVFAIL dưới spike; Java có thể cache **negative lookup results** một khoảng, nên app tiếp tục lỗi sau khi resolver khỏe. Không nhầm cache failure trong JVM với DNS hiện tại. So query/RCODE và app resolver timeline.

### 11.2. HTTP/2/gRPC max concurrent streams

Một connection HTTP/2 có thể multiplex nhiều streams, nhưng server/proxy đặt giới hạn concurrent streams; client có thể queue requests chờ stream slot. TCP ESTABLISHED chỉ chứng minh connection, không chứng minh **có stream capacity**. Đọc pending streams, SETTINGS/max concurrent streams, reset/errors và app deadlines theo client/proxy implementation.

### 11.3. TLS handshakes có tài nguyên riêng

Nếu keepalive bị disable, cùng RPS có thể tạo nhiều TCP/TLS handshakes mới, tăng CPU crypto và accept pressure. Phân biệt TLS handshake time, session reuse, TLS connection rate và backend listener capacity trước khi chỉnh NAT/timeout.

### 11.4. Không tăng mọi timeout để chữa overload

Tăng timeout 5s lên 60s có thể giữ connections/resources lâu hơn, làm backlog/FD pressure nặng thêm. Chỉ thay khi đã hiểu **service capacity, queue wait distribution, SLO, retry budget và cancellation**.

## 12. CPU quota, memory pressure, GC và I/O starvation

### 12.1. CPU tổng thấp nhưng một Pod vẫn bị throttling

Trong môi trường containers/Kubernetes, CPU request và CPU limit là hai khái niệm khác nhau. Một Pod có quota 500 millicores có thể chạm giới hạn **của chính nó** dù node còn nhiều cores trống. Khi CFS quota enforcement throttles container, worker queue và latency có thể tăng trong khi **node CPU average** vẫn thấp.

Trên Linux cgroup v2, khi các file tồn tại trong đúng cgroup của workload:

~~~bash
# Chỉ đọc cgroup v2, phụ thuộc quyền/container mount:
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
~~~

`cpu.max` thường có quota/period hoặc `max`; `cpu.stat` có counters như `nr_periods`, `nr_throttled`, `throttled_usec` khi kernel hỗ trợ. **Không đọc một snapshot nr_throttled và suy tỉ lệ requests bị throttled**; lấy delta theo cùng interval, xem service latency/queue và CPU usage.

### 12.2. CPU run queue và CPU pressure khác HTTP queue

`vmstat` cột `r` mô tả runnable tasks tùy platform, không phải HTTP requests chờ trong app. Linux Pressure Stall Information (PSI) nếu có đo thời gian tasks stall vì CPU/memory/I/O contention. **Mức CPU 100% không tự chứng minh CPU là bottleneck**, vì một process batch có thể dùng CPU hợp lý mà không ảnh hưởng app; cần queue wait, throughput plateau, runnable pressure và latency.

### 12.3. Memory usage khác memory exhaustion

Host Linux dùng page cache có thể hiển thị memory used cao nhưng vẫn reclaim được. Cần các tín hiệu mạnh hơn: **OOM kills, allocation failures, swap/reclaim, memory PSI, process RSS/heap, GC pause, latency/queue correlation**. Với cgroup v2:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.pressure

# Host scope nếu kernel hỗ trợ:
cat /proc/pressure/memory
~~~

Không có file `pressure` có thể do kernel/config/mount; không chứng minh không có pressure. Kết quả cgroup chỉ đại diện **scope nơi chạy lệnh**, có thể không phải cgroup của Pod đang lỗi.

### 12.4. GC pause và request queue tăng

Một JVM có heap pressure có thể dành nhiều thời gian GC. Nếu GC safepoint/pause trùng lúc backend không `accept()`, LISTEN backlog và proxy pending requests có thể tăng. Nhưng **GC pause không tự là nguyên nhân** nếu DB đang chậm giữ tasks, rồi allocation tăng theo retries. So event sequence: app/service traces, GC log timestamps, thread pool queue, TCP counters.

Ví dụ định tính:

~~~text
09:00:03  DB p99 latency starts increasing
09:00:06  worker pool active reaches max
09:00:08  pending requests rise
09:00:10  heap allocations and GC pauses increase
09:00:18  HTTP deadline exceeded
~~~

Trong ví dụ này, GC có thể là **hệ quả hoặc yếu tố khuếch đại**; chưa đủ chứng cứ để gọi GC là root cause trước DB.

### 12.5. File descriptors và open sockets

Nếu process vượt soft FD limit, `accept()`, `socket()` hay mở log file có thể báo `EMFILE`/`Too many open files`. `ulimit -n` trong shell debug là limit **của shell**, không nhất thiết bằng limit của service. Khi có quyền đọc đúng PID:

~~~bash
# Thay 1234 bằng PID thật trong đúng process namespace:
cat /proc/1234/limits

# Host-wide file handle accounting:
cat /proc/sys/fs/file-nr
~~~

Đừng tăng global file limit ngay: thêm FD có thể đẩy bottleneck sang conntrack, memory hoặc backend pool. Cần file/socket count và errors tại đúng process/time.

### 12.6. Storage/logging khiến network request chậm

Một app bật synchronous structured access logging dưới 3.000 RPS có thể bị disk I/O hoặc log shipper backpressure; CPU và TCP path vẫn có headroom. Đo **disk latency, block I/O, log queue, stdout/stderr pipe behavior, process I/O wait, service spans**. `iowait` cao chỉ là manh mối, không định vị volume/process gây lỗi.

### 12.7. Nhiều saturation có thể tạo feedback loop

~~~text
DB pool slow
  -> app workers blocked
  -> accept/request queue increases
  -> proxy timeouts
  -> retries amplify inbound attempts
  -> TLS/new connections and GC pressure increase
  -> queue grows faster
~~~

Để tìm điểm bắt đầu, dùng **timestamps, stage-specific metrics và phép thử bác bỏ**, không ưu tiên tài nguyên đang đỏ nhất tại thời điểm nhìn dashboard.

## 13. Kubernetes/cloud: autoscaling có độ trễ và bottleneck dùng chung

### 13.1. HPA có thể tới quá muộn cho burst 5 giây

Autoscaler thường đọc metrics theo chu kỳ; một burst 5 giây có thể kết thúc trước khi HPA đưa ra quyết định, Pod mới được tạo, image được tải, container warm up và readiness OK. **HPA configured** không chứng minh hệ thống chịu được microburst; cần queue/capacity headroom hoặc cơ chế admission/burst handling.

### 13.2. Pod Ready không có nghĩa còn capacity

Readiness endpoint vẫn HTTP 200 khi worker pool, DB pool hoặc CPU quota đã gần đầy. Nếu readiness flaps dưới tải, LB loại bỏ một số targets, khiến phần còn lại chịu nhiều request hơn. Đo **ready endpoints theo thời gian**, per-Pod request rate, CPU throttling, pending queue, restart/eviction events.

### 13.3. Lệnh đọc Kubernetes và metrics

~~~bash
kubectl config current-context
kubectl -n shop get pods -o wide
kubectl -n shop get hpa
kubectl -n shop describe hpa api

# Metrics Server cần được cài và có quyền đọc:
kubectl -n shop top pods --containers

# Đọc requests/limits/replicas từ đúng workload:
kubectl -n shop get deployment api -o yaml
~~~

Khi `kubectl top` không có dữ liệu, có thể do Metrics Server, RBAC hoặc collection lag; không suy CPU=0. Snapshot Pods/replicas sau incident cũng không phản ánh chúng phân bố lúc burst.

### 13.4. Long-lived connections và load imbalance

Một client HTTP/2/gRPC connection có thể được hash/pin tới một target. Scale từ bốn lên tám replicas **không bắt buộc phân phối lại existing streams/connections** cho Pods mới. Có thể một Pod overloaded còn Pod khác idle, fleet CPU trung bình thấp. Cần per-Pod RPS, active streams/connections, queue wait và LB target distribution.

### 13.5. Scale app có thể làm cạn shared dependency

Nếu mỗi Pod DB pool max 30, tăng replicas 4→20 làm tổng cấu hình tối đa 120→600 connections trong khi DB chỉ cho phép 200, lỗi acquisition tăng. Đây là ví dụ thiết kế, không đồng nghĩa mọi pool thực mở max connections. Nên đo **actual active DB connections, pending acquire time, DB accept limits và shared NAT quotas** trước khi scale.

### 13.6. Một node hay zone có thể là “đảo lỗi”

Nếu chỉ Pods trên một node/AZ lỗi, nghi NIC PPS/softirq/conntrack, noisy neighbor CPU pressure hoặc storage path của node. Khi group lỗi theo node, zone và Pod, một fleet average bình thường có thể che một cohort bị tắc. Không tự drain node trên production nếu chưa có owner/rollback plan.

### 13.7. Cloud LB quotas và metric granularity

Cloud provider có quotas về new connections, concurrent connections, target capacity, NAT port allocations hoặc throughput/packets; semantics và tên metrics phụ thuộc nhà cung cấp/SKU. Xác minh đúng **resource/region/time aggregation**, không đặt một ngưỡng mặc định cho mọi cloud. Một cloud LB metric 1-minute average có thể bỏ lỡ burst chỉ vài giây; event logs/connection errors giúp bổ sung.

## 14. Bộ công cụ Linux: phép đo read-only có giới hạn

Các lệnh dưới chỉ đọc trạng thái hệ thống, nhưng vẫn có CPU/permission overhead trên hosts nhiều connections. Đo đúng **host/container netns và interface**, lưu UTC, không chạy vòng vô hạn trong production.

### 14.1. Ghi UTC và CPU/process/I/O

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
uptime

# 5 mẫu cách 1 giây, không chạy liên tục dưới cao điểm:
vmstat 1 5

# Nếu sysstat đã được cài:
pidstat -dur 1 5
sar -n DEV,EDEV,TCP,ETCP 1 5
~~~

Lưu ý `vmstat` mẫu đầu có thể biểu thị trung bình từ lúc boot tùy bản, các mẫu sau phản ánh các interval. `sar` xuất đơn vị và counter cụ thể tùy tool version; không so nhầm packets/s với Mbps. Một lần chạy 5 giây sau incident không thể phục dựng hàng đợi từng giây trong quá khứ.

### 14.2. TCP listener, socket counters, interface queues

~~~bash
# TCP socket summary và LISTEN queue snapshot:
ss -s
ss -lnt

# TCP/IP kernel counters; chỉ đọc:
cat /proc/net/snmp
cat /proc/net/netstat

# Network interface và driver (nếu hỗ trợ):
ip -s link show dev eth0
ethtool -S eth0
tc -s qdisc show dev eth0
~~~

`ss -lnt` trên Linux LISTEN thường có `Recv-Q` là connections awaiting accept, `Send-Q` là effective backlog; không áp semantics ấy cho ESTABLISHED sockets. Trong `/proc/net/netstat` có thể có `ListenOverflows`/`ListenDrops`/retransmission counters theo kernel. Không lấy một counter tăng rồi suy packet drop ở một hop cụ thể; dùng delta và capture/route/backend evidence.

### 14.3. Cgroup v2 và pressure

~~~bash
# Khi file tồn tại tại cgroup đúng:
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/io.pressure

# Host-level PSI khi có:
cat /proc/pressure/cpu
cat /proc/pressure/io
cat /proc/pressure/memory
~~~

Ghi cả **scope, cgroup version, container ID và counter reset**. Một số container images thiếu shell và procfs views; không có quyền đọc không đồng nghĩa không xảy ra saturation.

### 14.4. Không kết luận từ snapshot ở thời điểm khác

Nếu lỗi 09:00:05 và `ss -lnt` lúc 09:15 thấy queue=0, không loại trừ queue từng đầy. Cần metrics time series hoặc event/capture tại đúng thời gian. Không tự gửi load test mạnh vào production để tái tạo chỉ vì không có historical metrics.

## 15. Windows: socket, adapter và performance counters theo thời gian

Windows có cách cung cấp counters và TCP state khác Linux. Trước khi đo, xác định Windows version, service/process, NIC, clock UTC, quyền và time interval. Không lấy softnet Linux làm định nghĩa tương đương với Windows network counters.

### 15.1. Các lệnh chỉ đọc

~~~powershell
Get-NetIPConfiguration
Get-NetAdapterStatistics

# Có thể nhiều dòng trên server tải lớn:
Get-NetTCPConnection -State Established

# Process ví dụ; tên process có thể không phải java:
Get-Process -Name java -ErrorAction SilentlyContinue | Select-Object Id,CPU,Handles,WorkingSet64

# Mỗi counter đọc 5 samples, cách nhau 1 giây:
Get-Counter -Counter '\Processor(_Total)\% Processor Time' -SampleInterval 1 -MaxSamples 5
Get-Counter -Counter '\TCPv4\Connections Established' -SampleInterval 1 -MaxSamples 5
~~~

Đường counter có thể được địa phương hóa hoặc thiếu trên máy; availability/version của Windows ảnh hưởng kết quả. `Get-NetTCPConnection` chỉ có socket tuples/state, không biết **HTTP/2 streams chờ** hoặc **application worker queue**. `Get-NetAdapterStatistics` driver-dependent; counters không đồng nghĩa `ip -s link` của Linux.

### 15.2. CPU và handles cần gắn đúng process

`Get-Process` CPU thường là **tổng CPU time đã tích lũy**, không trực tiếp là percent CPU hiện tại; phải lấy delta/Performance Counters để suy utilization. Handles có thể chứa file, sockets và các object types khác, không phải tất cả là TCP connections. Khi chẩn đoán cạn FD/handles, đối chiếu process logs, socket errors và resource limits.

### 15.3. Snapshot sau cao điểm không thể phủ nhận burst

Nếu một service có HTTP 504 lúc 09:00 nhưng Windows adapter không báo lỗi khi kiểm tra lúc 09:15, vẫn phải xem historical ETW/PerfMon/app logs/metrics trong incident window. Không bật packet monitor/ETW verbose profiling mới trên production nếu chưa biết overhead/privacy. Một TCP probe thành công ngoài cao điểm không chứng minh mọi requests qua cùng source/route lúc peak.

## 16. Time series và PromQL minh họa: đừng so sai đơn vị

Các truy vấn sau minh họa tư duy; metric names và labels là **giả định** trừ một số exporter conventions. Chúng cần được điều chỉnh theo Prometheus version, scrape interval, counter reset, histogram type và instrumentation thực. Không xem truy vấn trả rỗng là chỉ số bằng 0.

### 16.1. Arrival và completion rates riêng

~~~promql
sum by (instance) (
  rate(app_requests_received_total{job="api"}[1m])
)

sum by (instance) (
  rate(app_requests_completed_total{job="api"}[1m])
)
~~~

Ví dụ giả định có hai counters tách biệt. Một `http_requests_total` trong nhiều frameworks có thể chỉ tăng **sau response completion**, không phải lúc arrival. Để tính backlog drift, phải biết entry/exit counting semantics; đừng dùng completed RPS làm arrival rate.

### 16.2. Proxy error rate

~~~promql
sum by (instance) (
  rate(http_requests_total{job="ingress",status=~"5.."}[1m])
)
~~~

Mẫu giả định label `status` tồn tại. Khi tính error fraction, denominator phải là **total requests cùng hop/window/scope**; không chia numerator 5xx từ ingress cho denominator backend để suy tỉ lệ. 429 (rate limiting) có thể nằm ngoài 5xx nhưng vẫn là overload signal.

### 16.3. Queue depth gauge và sampled maximum

~~~promql
app_pending_requests{job="api"}

max_over_time(app_pending_requests{job="api"}[5m])
~~~

Queue depth là gauge; đừng tính `rate()` như counter. Nếu queue tăng rồi giảm giữa hai scrapes, `max_over_time` không tìm lại peak chưa được sample. Cần thêm **queue overflow/rejected counter, wait duration histogram, instrumentation có độ phân giải phù hợp**.

### 16.4. p99 latency trên classic histogram

~~~promql
histogram_quantile(
  0.99,
  sum by (le, instance) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
~~~

Histogram buckets cần tương thích và nhãn `le` khi dùng classic histograms. Native histogram/query khác; không dùng average các p99 từ Pods để tạo p99 fleet. p99 window 5 phút có thể che 5 giây burst, trong khi window 10 giây với ít samples có nhiễu lớn; ghi sample counts và phương pháp.

### 16.5. NIC RX drops rate

~~~promql
sum by (instance, device) (
  rate(node_network_receive_drop_total{device!="lo"}[1m])
)
~~~

Nếu node exporter phát metric này, nó là counter theo NIC/host. Zero drops ở node NIC **không chứng minh** veth/proxy/LB/Internet không có drop. Nếu không có metric, phải xác minh exporter/permissions và missing labels trước.

### 16.6. CPU throttled periods ratio (minh họa)

~~~promql
sum by (pod) (
  rate(container_cpu_cfs_throttled_periods_total[5m])
)
/
clamp_min(
  sum by (pod) (
    rate(container_cpu_cfs_periods_total[5m])
  ),
  1e-9
)
~~~

Đó là **fraction of scheduling periods with throttling** theo cgroup/exporter semantics, không phải percent request latency bị throttle hay percent wall-clock CPU. Một số setups không export metrics ấy. Nếu container restart, rate calculation phải nhận diện counter resets và Pod identity.

### 16.7. Mbps và PPS không thay thế nhau

\[
\mathrm{Mbps}=\frac{8\,\Delta\mathrm{bytes}}{10^6\,\Delta t},
\qquad
\mathrm{PPS}=\frac{\Delta\mathrm{packets}}{\Delta t}.
\]

NIC line rate có thể ổn về Mbps nhưng bị giới hạn xử lý packets nhỏ theo PPS. Byte counters có thể tính ở L2/L3, include/exclude tunnel overhead và NIC offload, nên không ghép các counters ở hai layers thành packet loss percentage mà chưa chuẩn hóa.

### 16.8. Một dashboard đúng phải bao cả thời gian

Nên đặt các panels theo cùng UTC window: **arrival vs completion**, **queue depth/age và wait histogram**, **rejections/503/504/timeouts**, **CPU throttling/GC/FD/NAT/NIC drops**. Chia theo Pod/node/AZ/route/endpoint khi có ý nghĩa. Tránh high-cardinality labels như raw user IP, request ID, và không trộn requests/s với bytes/s trên một y-axis.

### 16.9. Không có series khác giá trị 0

PromQL empty series có thể do scrape failure, exporter disabled, counter chưa được tạo, label sai hoặc thiếu quyền. Một gauge bằng 0 là số đo; “chưa có số đo” là coverage gap. Ghi `up`, scrape gaps và target identity trước khi kết luận “không có queue”.

## 17. Packet capture, network logs và application traces: chọn đúng điểm

### 17.1. TCP evidence cần giới hạn suy luận

| Quan sát | Điều có thể nói | Điều chưa thể nói |
| --- | --- | --- |
| SYN retransmissions, không thấy SYN-ACK ở source | TCP connect không hoàn tất đúng hạn ở capture source | Hop nào drop hoặc backend SYN backlog đầy |
| SYN/SYN-ACK/ACK đầy đủ | TCP handshake hoàn tất tại điểm quan sát | TLS/HTTP đã thành công |
| TCP ACKs vẫn tới, HTTP response chậm | TCP connection có data-plane hoạt động | Delay nhất thiết ở WAN |
| RST packet | Có reset ở transport | Backend app là nơi tạo RST |
| TCP zero-window | Receiver advertised window không cho gửi thêm | ISP congested |
| Retransmissions / duplicate ACKs | Có TCP recovery/out-of-order/loss hoặc capture artifact | Chỉ định chính xác thiết bị gây loss |
| H2 stream reset | Một stream bị reset | Toàn TCP connection bị RST |

### 17.2. Capture có thời hạn và đúng tuple

~~~bash
# Trên interface đúng, có quyền; 12 giây hoặc 160 packets.
# Snaplen 128 hạn chế payload, vẫn có thể chứa metadata nhạy cảm.
sudo timeout -s INT 12 tcpdump -ni eth0 -nn -c 160 -s 128 \
  'tcp and host 10.2.6.33 and port 443'
~~~

Nếu traffic qua ingress tới backend port `8080`, filter backend port 443 có thể không thấy packet dù request tới. Nếu có NAT/proxy, filter theo **post-translation tuple** tại đúng điểm. Trong containers, host namespace và Pod network namespace khác nhau.

### 17.3. Missing packets trong capture không bằng network packet loss

Kernel/capture library, NIC driver, mirror collector hoặc BPF filter có thể làm trace thiếu packet. `tcpdump` counters captured/received/dropped có semantics OS-specific. Ghi capture point, interface, filter, UTC, snaplen, lost stats trước khi nói một SYN-ACK “bị chặn”.

### 17.4. Two-point comparison

Nếu client pcap thấy SYN retransmissions, backend ingress không thấy SYN, xác minh cả hai captures khỏe và backend IP thật trước khi điều tra route/firewall/LB. Nếu backend thấy SYN và gửi SYN-ACK nhưng client không nhận, xem **return path/NAT/state**. Nếu handshake đã đầy đủ, chuyển sang **proxy queue, app worker/DB pool, TLS/HTTP stage**; đừng đổ lỗi mạng chỉ vì p99 HTTP cao.

### 17.5. Trace HTTP qua proxy là nhiều connections

Reverse proxy có downstream TCP A, upstream TCP B riêng; không nối TCP sequence numbers xuyên hai connections. Dùng request ID, traceparent, proxy selected upstream, local/remote sockets, retry attempt và timestamp. Trace sampling có thể thiếu spans; request không có access log có thể fail trước HTTP parsing.

### 17.6. Phép thử cURL nhỏ có giới hạn

~~~bash
# Chỉ endpoint health do tổ chức sở hữu:
curl --connect-timeout 2 --max-time 6 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} dns=%{time_namelookup} connect=%{time_connect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.internal.example.test/health
~~~

CURL đo đường của chính cURL, có thể khác Java app, proxy, mTLS, HTTP/2, connection pooling hoặc IP family; một lần thành công ngoài cao điểm không phủ nhận lỗi intermittent trong production.

## 18. Quy trình điều tra lỗi gián đoạn theo mười bước

### Bước 1 — Khóa triệu chứng, nguồn và thời gian

Ghi lỗi nguyên văn, UTC, client/app/backend identity, hostname/IP:port, protocol, 5-tuple hoặc request ID, và cohort ảnh hưởng theo node/AZ/Pod/route. Phân biệt DNS, connect, TLS, read timeout, HTTP/gRPC status.

### Bước 2 — Chọn baseline trước–trong–sau burst

Ghi window trước khi arrival tăng, queue tăng, timeout/rejection và drain. Đọc scrape interval, clock skew, log sampling và deployment/autoscale events; không đánh giá chỉ ở thời điểm dashboard đã phục hồi.

### Bước 3 — Tách tốc độ vào, ra và bị loại

Tính arrival/s, completion/s, reject/drop/s của **cùng đơn vị/cùng hàng đợi**, không dùng counter completed làm arrival khi metric semantics khác. So RPS, new connection/s, PPS và Mbps đúng ý nghĩa.

### Bước 4 — Định vị hàng đợi có dấu hiệu tăng đầu tiên

So NIC/qdisc, TCP SYN/accept, proxy pending upstream, app executor, DB pool, disk/log queue. Xác định gauge depth/max, wait duration, overflow counter và queue policy, không chỉ nhìn hàng đợi cuối cùng đang đỏ.

### Bước 5 — Đối chiếu giới hạn năng lực hữu hiệu

Đọc CPU quota/throttling, process FD, conntrack/NAT ports, active workers vs pool max, DB pool, listener backlog, NIC PPS/drop, disk pressure. Node CPU 40% không loại trừ Pod quota hoặc cạn NAT mapping.

### Bước 6 — Tìm nguồn tăng arrival/retries

Điều tra traffic campaign, batch/cron, reconnect storm, deploy bỏ HTTP keepalive, health checker, LB target churn, exponential retries, dependency slowdown. Một spike upstream attempts/s có thể là **hệ quả timeout** chứ không phải user arrivals tăng.

### Bước 7 — Tách network failure khỏi queue waiting

Nếu chưa có TCP handshake, thu SYN/SYN-ACK và listener/NAT/firewall evidence. Nếu TCP/TLS tốt nhưng HTTP chậm, xem proxy pending, app worker, downstream pool và service time. Không tăng route/firewall rules khi nghẽn đã rõ trong queue.

### Bước 8 — Kiểm tra chất lượng số đo

Phân biệt counter reset/missing series, gauge peak bị miss bởi scrape, histograms sample size, capture drops, UTC clock skew và request attempts. Không lấy absence ở một sensor làm absence toàn tuyến.

### Bước 9 — Chọn phép kiểm nhỏ có thể bác bỏ giả thuyết

Một canary có cùng route/source nhưng instrumentation queue wait tốt hơn, hoặc đối chứng endpoint khác cùng NAT, có thể giúp phân biệt shared path với backend local. Không stress-test/port-scan production để tái hiện nếu thiếu phê duyệt.

### Bước 10 — Báo cáo quan sát và thay đổi có kiểm soát

Tách **Observed**, **Configured**, **Hypothesis**, nêu chặng đã chứng minh và chưa biết. Đề xuất điều chỉnh queue, pool, retry, timeout, capacity hoặc autoscale có owner, baseline, approval, canary, rollback và success metrics; không restart/reset state chỉ để thử.

## 19. Mười tám tình huống lỗi gián đoạn có lời giải

Mỗi tình huống dưới đây cho **triệu chứng**, **bằng chứng hiện có**, **giả thuyết cạnh tranh** và **phép đo phân biệt**. Không nên dùng kết quả của một tình huống làm kết luận cho hệ thống khác nếu chưa có telemetry tương ứng.

### Tình huống A — Burst 5 giây bị average 1 phút che mất

**Dữ kiện:** Link 1 Gbps báo average 175 Mbps trong một phút. Packet logs cho biết 5 giây đạt gần line rate, cùng lúc NIC/qdisc drop delta tăng; client p99 tăng sau đó.

**Diễn giải:** Average 175 Mbps không loại trừ congestion trong 5 giây. Kiểm tra packet-size/PPS, qdisc/NIC drops, RTT/retransmission, đúng interface và thời gian. Chưa thể nói toàn bộ p99 do network loss nếu app queue cũng tăng; cần đối chiếu giai đoạn nào xuất hiện trước.

### Tình huống B — Queue tăng sau burst, timeout xuất hiện muộn

**Dữ kiện:** Incoming 900 RPS trong 20s, completion ~600 RPS; hàng đợi tăng; sau khi incoming về 300 RPS, timeout vẫn tăng thêm 15s.

**Diễn giải:** Backlog có thể còn đang rút. Mô hình đơn giản dự đoán khoảng 6.000 items tích lũy nếu không drop, drain khoảng 20s với service=600 và new arrivals=300. Kiểm tra **queue capacity, drop/retry/abandon và effective service**, không tăng client timeout chỉ vì burst đã hết.

### Tình huống C — CPU node 30% nhưng Pod bị throttling

**Dữ kiện:** Node 16 cores CPU tổng 30%; một Pod có CPU limit 500m và throttled periods tăng mạnh khi p99 tăng.

**Diễn giải:** Pod có thể saturated **so với CPU quota riêng** dù node còn headroom. Cần cgroup CPU usage/throttled delta, event-loop latency, request queue và Pod placement. Chỉ đề xuất điều chỉnh limit sau khi biết bottleneck và downstream capacity; không kết luận tăng CPU sẽ sửa DB wait.

### Tình huống D — LISTEN accept queue chạm effective backlog

**Dữ kiện:** Linux `ss -lnt` cho listener TCP/8443 có Recv-Q gần Send-Q trong cửa sổ lỗi; `ListenOverflows` delta tăng; client connect timeout.

**Diễn giải:** Phù hợp áp lực accept queue. Kiểm tra app accept rate, process scheduling/GC/FD, SYN/ACK captures và backend node identity. **Recv-Q của LISTEN không phải request queue trong app**; không tự nâng `somaxconn` mà thiếu nguyên nhân app không accept kịp.

### Tình huống E — SYN cookies tăng khi new connection rate đột biến

**Dữ kiện:** Khi marketing campaign bắt đầu, new TCP connections/s tăng 10 lần; SYN cookies counter tăng; HTTP requests accepted vẫn có tỉ lệ tốt.

**Diễn giải:** Có áp lực TCP handshake state hoặc cơ chế SYN cookies đang hoạt động, nhưng **không chứng minh DDoS** và không tự là lỗi. Đối chiếu SYN_RECV, retransmissions, accept overflow, source cohorts, LB rate và app success. Nếu không có failures, việc tăng SYN cookies có thể là tín hiệu cần capacity planning chứ chưa phải incident root cause.

### Tình huống F — NIC PPS giới hạn dù Mbps chưa cao

**Dữ kiện:** Traffic chỉ 250 Mbps trên NIC 10 Gbps nhưng nhiều packets nhỏ, driver RX drops tăng, softnet backlog/CPU pressure xuất hiện.

**Diễn giải:** Giới hạn packet-processing/PPS có thể là bottleneck. Xem packets/s, packet-size distribution, IRQ/softirq, driver queue counters và per-node errors. Không tăng link bandwidth hoặc NIC ring size theo phỏng đoán; cần biết liệu bottleneck ở driver/kernel hay application socket.

### Tình huống G — Proxy upstream pool queue gây 503

**Dữ kiện:** Ingress downstream TCP/TLS thành công; `upstream pending requests` tăng và `connection pool overflow` xuất hiện; backend không ghi request ID của những failed attempts.

**Diễn giải:** Request có thể bị proxy reject **trước khi tới backend**. Ghép proxy response details, selected cluster, pending wait, active/max connections và backend health. Không quy “backend firewall drop” từ việc backend thiếu access log.

### Tình huống H — Worker pool đầy vì DB pool chờ

**Dữ kiện:** API CPU 25%; active worker threads chạm max, executor queue tăng. DB pool pending acquisition p99=4s, active DB connections=pool max.

**Diễn giải:** Worker saturation có thể là hệ quả DB pool acquisition bottleneck. Đo DB query latency, pool hold times, slow transactions và DB capacity. Tăng workers/queue có thể tăng contention; không mở thêm TCP ports trước khi kiểm tra DB.

### Tình huống I — GC pause khuếch đại backlog

**Dữ kiện:** JVM GC pause 2,5s, trong khoảng đó accept queue và proxy pending requests tăng, rồi queue tiếp tục cao sau GC.

**Diễn giải:** GC pause có thể làm app tạm ngừng accept/service. Nhưng phải xem **điều gì xảy ra trước pause**: allocation surge do burst/retries, DB wait, memory pressure. So GC log UTC với thread pool, queue và TCP counters, không kết luận heap size là root cause chỉ từ một pause.

### Tình huống J — FD limit cạn, CPU vẫn bình thường

**Dữ kiện:** Backend log `Too many open files`; socket accept/open fails lúc cao điểm, process handles tăng, CPU thấp.

**Diễn giải:** Cần xem **process-specific soft/hard limits**, open FD count, connection lifetime và leak/pool. CPU thấp không loại trừ cạn FD. Không tự nâng limit toàn OS: nếu connections không được close, limit mới chỉ trì hoãn lỗi.

### Tình huống K — Ephemeral port/NAT mapping cạn với một đích

**Dữ kiện:** Chỉ outbound HTTPS tới một public IP:443 lỗi lúc peak; NAT gateway báo port allocation errors; connections sẵn có vẫn trả response.

**Diễn giải:** Hợp lý với NAT translation allocation pressure. Xác minh translated port pool, source IP allocation, remote tuple và new connection rate. Không chẩn đoán backend packet loss từ CPU app hoặc số TIME_WAIT một mình. Kết nối lại nhiều lần có thể làm áp lực tăng thêm.

### Tình huống L — Retry storm sau một lỗi downstream ngắn

**Dữ kiện:** Original client traffic 300 RPS nhưng upstream attempts chạm 900 RPS, retries tăng theo 504 và queue app đầy.

**Diễn giải:** Retries đang **khuếch đại** tải khi backend chậm. Kiểm tra retry budgets, deadlines, backoff và request idempotency; nếu gốc là DB chậm, chỉ tắt retry có thể giảm amplification nhưng chưa chữa nguyên nhân ban đầu. Đừng đổi policy ở production khi chưa đánh giá UX và data integrity.

### Tình huống M — Scale thêm Pods nhưng p99 của một số người dùng không giảm

**Dữ kiện:** HPA 4→8 Pods, Pods mới ít requests; hai Pods cũ có nhiều HTTP/2 long-lived connections và queue cao.

**Diễn giải:** Traffic phân bố theo connection/target affinity, không nhất thiết rebalance khi tăng replicas. Xem LB algorithm, per-Pod active streams, request rates và queue wait. Không tự restart các Pods cũ để “ép chia lại” khi chưa có deployment approval.

### Tình huống N — Metrics p99 fleet che một AZ lỗi

**Dữ kiện:** Fleet 100.000 RPS, một AZ/target có p99 12s và 5xx; fleet p99 chỉ 180ms vì AZ ấy nhận 0,5% requests.

**Diễn giải:** Fleet percentile có thể bỏ qua nhóm thiểu số bị lỗi. Group histogram/error by AZ/node/route/target, xem sample counts và path/queue. **Không lấy trung bình per-AZ p99**, và không nói toàn hệ thống ổn chỉ từ fleet SLO.

### Tình huống O — HTTP/2 stream slots chờ dù TCP đã established

**Dữ kiện:** gRPC channel TCP ESTABLISHED, active connections ít, nhưng pending RPCs tăng và client báo DEADLINE_EXCEEDED; server giới hạn concurrent streams.

**Diễn giải:** Bottleneck có thể là stream/concurrency scheduling hoặc application service, không nhất thiết TCP handshake/network loss. Đọc H2 settings/stream reset, client-channel pending queue, backend processing và deadline budgets. Không tăng số TCP connections tùy tiện khi downstream chưa có capacity.

### Tình huống P — Read timeout do logging disk backpressure

**Dữ kiện:** Một deploy bật synchronous verbose access logging; lúc burst, stdout/log queue/disk wait tăng, HTTP response wait tăng; NIC counters không tăng drops.

**Diễn giải:** Nghi logging I/O pressure làm app service time tăng. Kiểm tra log pipeline/disk latency/per-process I/O, so trước/sau deploy với UTC. Không tuyên bố không có network issue chỉ vì một NIC counter ổn, nhưng cũng không sửa route khi dependency I/O rõ ràng.

### Tình huống Q — Zero-window làm người điều tra tưởng WAN congested

**Dữ kiện:** Pcap sender thấy TCP zero-window từ receiver, rồi persist probes; backend app có worker queue/GC delays.

**Diễn giải:** Receiver advertised window nhỏ/0 có thể là **socket receive buffer không được consume đủ nhanh**, không mặc định WAN loss. Kiểm tra receiver app read rate, Recv-Q, CPU/GC, send/receive buffers và capture health. Tăng congestion window không chữa receiver flow control.

### Tình huống R — Queue bằng 0 nhưng overload vẫn có

**Dữ kiện:** App pending queue metric luôn 0, HTTP 429 tăng từ rate limiter; per-route admission limit chạm 1.000 RPS trong burst 2.000 RPS.

**Diễn giải:** Đây có thể là **load shedding đúng thiết kế**: requests bị reject trước queue, giữ latency của accepted requests ổn. Cần báo cả admitted/rejected rates, SLO, policy và client retry impact; không kết luận hệ thống còn headroom chỉ vì queue không tăng.


## 20. Hai mươi bài tập tự đánh giá có đáp án

### Bài 1 — Tính backlog sau burst

**Đề:** Một server nhận 900 requests/s trong 20 giây, có thể hoàn tất 600 requests/s, queue ban đầu bằng 0. Giả sử không drop/reject/cancellation, backlog cuối burst?

**Đáp án:** \((900-600)\times20=6.000\) requests. Đây là phép tính lý tưởng, chưa phản ánh queue bound hoặc service slowdown. Nếu queue cap nhỏ hơn 6.000, cần bổ sung các kết quả rejection/backpressure.

### Bài 2 — Tính thời gian rút hàng đợi

**Đề:** Sau burst, queue còn 6.000 requests, arrival về 300 requests/s và hệ thống hoàn tất 600 requests/s. Bỏ qua các thay đổi khác, bao lâu queue cạn?

**Đáp án:** tốc độ rút \(600-300=300\) requests/s; thời gian khoảng \(6000/300=20\) giây. Nếu arrival >= service, queue không tự rút theo mô hình này.

### Bài 3 — Queue capacity nhỏ hơn backlog lý thuyết

**Đề:** Bài 1 chỉ có queue capacity 1.000 items, hệ thống không block producer, service giữ 600 RPS. Lượng công việc dư cần xử lý thế nào?

**Đáp án:** trong mô hình đơn giản có khoảng 6.000 requests dư so với service; queue chứa tối đa 1.000, nên khoảng 5.000 phải bị reject/drop/redirect hoặc xử lý qua cơ chế khác nếu không tăng service capacity. Không gọi chúng là 5.000 “packet loss” khi đây là requests bị application admission policy từ chối.

### Bài 4 — Dùng Little's Law đúng phạm vi

**Đề:** Một service trong trạng thái tương đối ổn định hoàn thành 500 RPS, average time in system 200 ms. Average in-flight jobs ước lượng?

**Đáp án:** \(L=\lambda W=500\times0,2=100\) jobs. Phải dùng cùng loại công việc và thời gian trong cùng hệ; không lấy 500 RPS backend nhân thời gian proxy queue của đơn vị khác.

### Bài 5 — Lúc \(\lambda=\mu\) đã an toàn chưa?

**Đề:** Arrival và service đều 600 RPS trung bình, có thể kết luận không bao giờ có queue không?

**Đáp án:** không. Burst/variance, service-time distribution, short pauses và bất kỳ thời đoạn arrival > service đều có thể tạo backlog; khi utilization sát 100% headroom thấp. Cần xét thời gian ngắn hơn và queue/drops.

### Bài 6 — Tính Mbps average có thể che burst

**Đề:** 55 giây ở 100 Mbps và 5 giây ở 1.000 Mbps. Trung bình một phút?

**Đáp án:** \((55\times100+5\times1000)/60=175\) Mbps. Nó không phủ nhận khả năng 5 giây đạt line rate làm queue/drop.

### Bài 7 — CPU throttled periods ratio

**Đề:** Cgroup trong một cửa sổ có 100 scheduling periods, 30 periods bị throttled. `30%` đại diện cái gì?

**Đáp án:** khoảng 30% **periods có throttling**, không phải 30% user requests bị chậm hay 30% wall-clock duration throttled. Phải xem `throttled_usec`, request latency và queue.

### Bài 8 — Tính error fraction đúng mẫu số

**Đề:** Proxy ghi 50 HTTP 5xx trên 10.000 responses cùng interval/scope. Error fraction?

**Đáp án:** \(50/10000=0,005=0,5\%\). Không lấy 50 của proxy chia 10.000 của một backend khác nếu có retries/route changes.

### Bài 9 — p99 với ít samples

**Đề:** Một endpoint chỉ có 10 requests trong 30 giây. Có thể báo p99 đến phần nghìn giây là đáng tin?

**Đáp án:** không. Tail estimate khi n nhỏ rất kém ổn định; báo sample count, raw/aggregate latencies và uncertainty, dùng cửa sổ phù hợp.

### Bài 10 — Trung bình p99 các replicas

**Đề:** Pod A có 10 requests p99=5s, Pod B có 100.000 requests p99=0,1s. Trung bình số học hai p99 có phải fleet p99?

**Đáp án:** không. Percentile không cộng/average như mean; cần tổng hợp raw latency samples hoặc histogram buckets có cấu trúc tương thích.

### Bài 11 — Linux LISTEN queue

**Đề:** `ss -lnt` cho listener Recv-Q=95, Send-Q=100. Có nghĩa 95 HTTP requests đang chờ DB không?

**Đáp án:** không. Với Linux LISTEN, Recv-Q thường mô tả connections đang chờ `accept()`, không phải app request queue. Cần TCP overflow counters và worker/DB telemetry riêng.

### Bài 12 — SYN retransmissions chứng minh gì?

**Đề:** Client PCAP có SYN retransmissions và không thấy SYN-ACK. Có thể kết luận TCP accept queue backend đầy?

**Đáp án:** chưa. Có thể packet chưa tới backend, reply bị drop, LB/firewall issue, SYN backlog, capture loss. Đo backend ingress/reply và listener counters ở đúng time.

### Bài 13 — TCP zero-window

**Đề:** Sender PCAP thấy TCP zero-window từ receiver, app receiver có worker saturation. Có chắc WAN bị congested?

**Đáp án:** không. Zero-window là tín hiệu receive-side flow control; app có thể không đọc socket kịp. Đọc receiver socket buffers/Recv-Q, processing/GC và pcap hai phía.

### Bài 14 — TIME_WAIT nhiều là port exhaustion?

**Đề:** Có 30.000 sockets TIME_WAIT và new connection failures. Chỉ số đó đã chứng minh hết ephemeral ports chưa?

**Đáp án:** chưa. Cần actual connect/bind errno, local IP/port range, destination mix, NAT mapping quotas, reuse behavior và thời gian. Có thể còn FD/conntrack hoặc proxy pool limit.

### Bài 15 — Tính retry amplification

**Đề:** Incoming 300 requests/s nhưng proxy tạo 900 upstream attempts/s. Trung bình attempts/request (giả sử cùng interval, không có backlog drift) là bao nhiêu?

**Đáp án:** khoảng \(900/300=3\) attempts/request. Nếu requests chờ từ interval khác hoặc cancellations, tỉ số chỉ là estimate; cần per-request attempt counters.

### Bài 16 — Autoscaling và DB pool

**Đề:** Bốn Pods, pool max 30 DB connections/Pod, dự kiến scale 20 Pods; DB chỉ cho 200 concurrent connections. Rủi ro?

**Đáp án:** cấu hình tổng max 20×30=600 lớn hơn DB 200; nếu tất cả pools mở tới max có thể gây DB connection exhaustion. Phải đo active actual connections, contention và thiết kế pool budget, không lấy số max làm active count.

### Bài 17 — High average hay high max?

**Đề:** Scrape gauge queue mỗi 30s; queue tăng lên 5.000 và về 0 trong 10s giữa scrapes. `max_over_time(queue[5m])` có báo đỉnh 5.000 không?

**Đáp án:** không, nếu không có sample nào khi queue=5.000. Cần instrumentation/shorter sampling hoặc overflow/wait event counters, tránh giả tạo dữ liệu không được thu.

### Bài 18 — Queue=0 nhưng 429 tăng

**Đề:** Admission controller reject mọi request vượt 1.000 RPS, pending queue luôn 0 khi traffic 2.000 RPS. Hệ thống có chưa overload không?

**Đáp án:** không thể suy vậy. Admission/load shedding có thể giữ queue thấp bằng cách từ chối 1.000 RPS; báo admitted/rejected rate, SLO, policy và client retry consequences.

### Bài 19 — Windows process CPU property

**Đề:** `Get-Process` in `CPU=3600` cho một process. Có thể nói process dùng 3.600% CPU không?

**Đáp án:** không. Giá trị CPU thường là **total CPU seconds tích lũy**, không phải percentage hiện tại. Cần delta theo elapsed time hoặc performance counters.

### Bài 20 — Chọn phép kiểm ít tác động nhất

**Đề:** HTTP p99 tăng lúc peak, node CPU average 35%; một đồng nghiệp đề xuất nâng tất cả queue limits, tăng mọi timeouts và restart proxy. Nên làm gì trước?

**Đáp án:** cố định UTC window; so arrival/completion/rejections, queue depth/wait ở proxy/app/DB, per-Pod CPU throttle/GC, NIC/TCP drops, new connections/s và retries. Chọn probe/canary hẹp có thể phân biệt bottleneck, không change cùng lúc ba knobs làm mất nguyên nhân và tăng blast radius.


## 21. Bài thực hành tổng hợp: tìm hàng đợi phát sinh trước khi HTTP timeout

Một hệ thống giả định có public LB, ingress proxy, bốn Pods API và một DB dùng chung. Sự cố xảy ra trong một đợt traffic tăng nhanh, tất cả dữ liệu dưới đây **chỉ để luyện phân tích**, không phải số đo của hệ thống thật.

~~~text
Cấu trúc:
  User -> LB -> ingress proxy -> API Pods -> DB

Normal:
  external arrival rate ≈ 200 RPS
  completed responses ≈ 200 RPS
  app queue and DB pool pending ≈ 0
  client timeout = 3 seconds

Burst window (UTC):
12:00:00  baseline healthy
12:00:04  incoming starts rising to ~800 RPS
12:00:06  DB pool active reaches configured max, pending acquires rise
12:00:07  API worker utilization rises, app waiting queue grows
12:00:09  ingress upstream pending requests start rising
12:00:11  client read timeouts and ingress 503 begin
12:00:14  incoming returns to ~250 RPS
12:00:18  DB pool pending begins to fall
12:00:22  ingress pending queue and timeout rate return near baseline

Approximate observed during peak:
  arrival ≈ 800 RPS, completion ≈ 500 RPS
  queue capacity / policies differ at app and ingress
  node average CPU ≈ 38%
  no clear NIC drop spike in sampled node counters
~~~

### 21.1. Phân biệt số đo với diễn giải

| Mã | Loại | Bằng chứng | Hỗ trợ kết luận gì? | Chưa chứng minh |
| --- | --- | --- | --- | --- |
| O1 | Observed | Arrival tăng từ 200 lên ~800 RPS | Có burst ở ingress | Ai tạo retry attempts, nếu counter đã đếm cả retries |
| O2 | Observed | DB pool active=max, pending wait tăng lúc 12:00:06 | Có contention tại DB acquisition | DB server CPU là root cause |
| O3 | Observed | App worker/queue tăng lúc 12:00:07 | App backlog tăng sau DB pending | Worker limit có nên tăng |
| O4 | Observed | Proxy pending tăng lúc 12:00:09 | Backpressure tới proxy | Lỗi IP routing/NAT |
| O5 | Observed | Client timeouts/503 từ 12:00:11 | SLO impact xuất hiện muộn hơn queue | Những 503 đều do backend phát |
| O6 | Observed | Node CPU average 38% | CPU node trung bình chưa cao | Pod CPU quota, GC hay single core không bị nghẽn |
| C1 | Configured | Client total deadline 3s | Request có time budget ngắn | Mọi request đều timeout tại đúng 3s |
| C2 | Configured | App/DB/proxy có pool/queue limits | Có giới hạn tối đa đã khai báo | Effective capacity đạt giới hạn ở mọi thời điểm |
| H1 | Hypothesis | DB pool hold time tăng là nút thắt đầu | Có logic vì O2 đi trước O3/O4 | Cần query/transaction spans |
| H2 | Hypothesis | Retry storm khuếch đại burst | Giải thích attempts tăng | Cần original vs attempts counters |
| H3 | Hypothesis | Pod CPU throttling tăng under quota | Có thể giải thích worker slowdown | Cần cgroup throttle delta/per-Pod metrics |

### 21.2. Phép tính cho thấy vì sao timeout xuất hiện sau burst

Nếu arrival 800 RPS và effective completion 500 RPS liên tục trong 10 giây, backlog lý tưởng có thể tăng xấp xỉ:

\[
(800-500)\times10=3.000\text{ requests}.
\]

Nhưng một queue giới hạn 1.000 không thể giữ đủ 3.000; hệ thống có thể reject/drop, block producers, retry, phân phối sang queue khác hoặc service rate thay đổi. Vì vậy **không tự dùng 3.000 làm queue depth đo được**. Với timeout=3s, hàng đợi có tuổi chờ trên 3s có thể làm requests fail trước khi được phục vụ.

Giả sử sau burst còn 1.000 requests chờ, arrival=250 RPS, capacity=500 RPS, không có abort/new retries, drain time ước lượng:

\[
\frac{1.000}{500-250}=4\text{ giây}.
\]

Nếu thực tế kéo tới 8 giây, xem effective completion có còn 500 RPS không, client retry amplification, DB query hold time và cancellation/late work.

### 21.3. Chọn phép kiểm mạnh nhất tiếp theo

Ở ví dụ này, vì DB pool pending tăng **trước** app/proxy queues, một phép đo có giá trị là **DB connection pool acquisition wait/hold duration, active DB queries và query latency** theo request ID. Đồng thời đo cgroup CPU throttling và original vs retry attempts để bác bỏ H2/H3. Không nên ưu tiên tăng ingress queue hoặc bật TCP SYN cookies: chưa có bằng chứng SYN backlog là nút thắt.

Nếu kết quả thực cho thấy DB acquisition time ổn nhưng `cpu.stat` throttled_usec tăng rất mạnh trước O2, cần xem lại giả thuyết CPU quota. **Timeline giúp xếp ưu tiên, không thay được bằng chứng nhân quả.**

### 21.4. Nếu client PCAP có TCP retransmissions?

Đừng bỏ qua. TCP retransmission có thể là **yếu tố bổ sung** hoặc artifact capture, nhưng muốn kết luận packet loss thực phải có ACK/sequence timeline và capture quality ở đúng points. Nếu TCP handshake đầy đủ và request nằm trong proxy queue 4s, hướng xử lý vẫn khác với SYN bị mất trên network. Một incident có thể có **nhiều contributing factors**, không nhất thiết một root cause duy nhất.

### 21.5. Ví dụ kết luận đạt yêu cầu

> Trong cửa sổ 12:00:04–12:00:22 UTC, request arrival tăng khoảng bốn lần. Dữ liệu quan sát cho thấy **DB pool acquisition pending tăng trước**, sau đó API worker/queue và ingress upstream pending lần lượt tăng, rồi xuất hiện client timeouts và HTTP 503. Node CPU average 38% không loại trừ Pod CPU throttling, nhưng hiện chưa có bằng chứng NIC packet loss hoặc TCP handshake failure là nguyên nhân chính. Giả thuyết ưu tiên là contention ở DB pool hoặc DB service time, có thể bị retry amplification khuếch đại. Cần đối chiếu pool wait/hold duration, DB query spans, retry attempts và Pod CPU throttle delta trước khi thay queue capacity, timeouts hoặc autoscaling.

## 22. Mẫu biên bản điều tra tải, saturation và hàng đợi

~~~text
Incident ID / owner / người điều tra:
Triệu chứng gốc (DNS/TCP/TLS/HTTP/gRPC) và lỗi nguyên văn:
Cửa sổ UTC: baseline -> burst -> queue -> errors -> recovery:
Nguồn/đích IP:port, protocol, app route và affected clients:
Phạm vi: region/AZ, node, Pod, proxy cluster, listener, endpoint:
Scrape interval / aggregation / metrics coverage / clock skew:
Arrival rate (unit và định nghĩa counter được đếm khi nào):
Completion rate (same system/work item/time window):
Retry attempts/s và original requests/s:
Rejected/dropped/aborted requests/s theo từng hop:
Queue names, depth, capacity, policy (drop/block/reject):
Queue wait duration/oldest item age:
Service duration vs end-to-end latency (p50/p95/p99, n samples):
TCP connect/TLS/first-byte/read/overall deadline:
Proxy downstream/upstream active and pending connections:
Proxy HTTP 429/503/504, response flags/details và selected upstream:
TCP listener Recv-Q/Send-Q; SYN backlog/cookie/overflow indicators:
NIC PPS/Mbps, driver RX/TX errors/drops, qdisc backlog/drop:
Conntrack count/max, NAT port allocation errors, ephemeral ranges:
Per-process FD limits/errors, active sockets, TIME_WAIT:
Container CPU quota, throttling delta/PSI, thread/event loop utilization:
Process GC pause duration and heap/memory pressure:
DB/cache pool active/pending/acquisition wait/hold times:
I/O wait, storage latency, logging pipeline backlog:
Kubernetes Pod readiness, HPA decisions, startup time, endpoint churn:
Potential path/route/NAT/firewall changes and deployments:
App logs, proxy request/trace IDs, packet capture points/filter/drops:
Observed O1/O2/O3 with exact source/timestamp:
Configured C1/C2 and time of snapshot:
Hypothesis H1/H2, evidence for/against, falsifying test:
Data limitations: sampling, counter reset, absent metrics, port reuse:
Recommended lowest-impact next measurement:
If change: owner, approval, baseline, canary, rollback, success metric:
Conclusion within evidence scope and remaining unknowns:
~~~

### 22.1. Bốn câu không nên xuất hiện nếu thiếu chứng cứ

- “CPU 40% nên không thể do thiếu tài nguyên.” — Có thể cạn Pod quota, FD, NAT, DB pool, NIC PPS.
- “Ping thành công nên không có lỗi mạng.” — Ping khác TCP/TLS/HTTP path, load, packet size và time window.
- “Queue bằng 0 nên server không overload.” — Queue có thể reject trước khi nhận hoặc peak bị scrape bỏ lỡ.
- “Tăng timeout sẽ chữa hết 504.” — Có thể làm concurrency/backlog và retry debt lớn hơn.

### 22.2. Cách ghi kết luận âm tính có giới hạn

Phát biểu chính xác là **“không thấy NIC RX drops tăng trên interface eth0 trong hai snapshots từ 12:00:00–12:00:30 UTC, với driver counters hiện có”**, không phải “không có packet loss toàn tuyến”. Tương tự, **“không có HTTP access log ở backend”** không chứng minh backend không nhận SYN nếu request fail trước HTTP parsing hoặc logging sampled.

## 23. An toàn vận hành, thay đổi được đề xuất và rủi ro

### 23.1. Thay đổi dễ làm tình hình tệ hơn

| Thay đổi hấp tấp | Rủi ro |
| --- | --- |
| Tăng queue size từ 1.000 lên 50.000 | Tăng wait time, memory, xử lý request đã hết hạn |
| Tăng timeout 3s thành 60s | Giữ connections/FD/workers lâu, che saturation |
| Bật retry không giới hạn | Tạo retry storm và nhân tải upstream |
| Tăng worker threads 10 lần | Context switching, DB pool contention, OOM |
| Tăng replicas không tính DB quota | Shared DB/conntrack/NAT bị cạn nhanh hơn |
| Reset conntrack/NAT để “thử” | Ngắt existing sessions, mất bằng chứng |
| Tắt firewall hoặc rate limiter | Phá trust boundary, khuếch đại overload |
| Tắt NIC offload/capture full payload | CPU overhead, ảnh hưởng throughput và privacy |
| Tạo stress/load test trên production | Tạo hoặc nặng thêm incident |

Mọi thay đổi cần hiểu **bottleneck nào được đo** và expected impact của chính knob đó. Không cần đổi cấu hình để biết một hàng đợi đang tăng nếu có metrics/logs/counters phù hợp.

### 23.2. Ưu tiên các hành động giảm rủi ro và có thể đảo ngược

Tùy sự cố, các hướng can thiệp được **thiết kế và phê duyệt** có thể gồm: giới hạn retries có budget, áp admission control/load shedding theo tenant, điều tiết bursts ở phía nguồn, sửa connection reuse regression, tăng capacity của **đúng** dependency, tối ưu slow queries, mở pool khi downstream thật còn capacity, hoặc cân bằng lại targets với canary. Đây là các **phương án điều tra/thiết kế**, không phải lệnh thay đổi ngay trong bài.

### 23.3. Bảo vệ quyền riêng tư

Packet capture, access logs, traces, TCP tuples, client IPs và DB slow-query logs có thể chứa user identifiers, credentials, API tokens, SQL parameters hoặc private topology. Chỉ thu phạm vi cần thiết, filter/limit thời gian, áp RBAC/IAM, redact payload, mã hóa/retention theo chính sách. Không sao chép toàn bộ thread dumps/heap dumps hoặc PCAP vào kênh công khai.

### 23.4. Ghi điều kiện rollback và success metrics

Trước khi thay một knob, hãy có baseline: accepted RPS, rejection, p99 latency, queue wait/depth, dependency saturation, error rate và resource pressure. Canary nhỏ, theo dõi **kết quả end-to-end** và rollback nếu p99/errors/tài nguyên xấu đi. Không tuyên bố thành công chỉ vì queue depth giảm khi rejection tăng vượt SLO.

## 24. Checklist cuối: tìm đúng bottleneck trong lỗi gián đoạn

- [ ] Tôi đã ghi lỗi gốc, giao thức, port, source, destination, UTC và cohorts bị ảnh hưởng.
- [ ] Tôi đã lưu cửa sổ trước burst, lúc queue tăng, lúc timeout và lúc phục hồi.
- [ ] Tôi biết metric nào đếm request **arrival**, metric nào đếm **completion**.
- [ ] Tôi không trộn requests/s, new connections/s, PPS, Mbps và active connections.
- [ ] Tôi kiểm tra retries/upstream attempts, không coi tất cả là user arrivals.
- [ ] Tôi so queue depth **và** queue capacity/policy.
- [ ] Tôi kiểm tra queue wait age/histogram, không chỉ queue depth hiện tại.
- [ ] Tôi không áp Little's Law như kết quả chính xác trong một burst ngắn.
- [ ] Tôi đã xét bounded queue có thể reject trước nên depth=0 vẫn overload.
- [ ] Tôi đọc p95/p99 cùng số samples, window và instance/route/AZ.
- [ ] Tôi không lấy trung bình các per-Pod p99 thành fleet p99.
- [ ] Tôi so NIC PPS/Mbps và qdisc/driver drops với đúng interface.
- [ ] Tôi không coi TX checksum warning là packet corruption chắc chắn.
- [ ] Tôi phân biệt TCP SYN backlog, accept queue, app queue và DB queue.
- [ ] Tôi không xem Linux LISTEN Recv-Q như HTTP requests waiting.
- [ ] Tôi kiểm tra source/backend SYN/SYN-ACK khi connect timeout.
- [ ] Tôi đọc TCP zero-window như receive-side flow control trước khi gọi WAN congestion.
- [ ] Tôi đã kiểm tra conntrack, NAT port allocation và ephemeral port limits khi liên quan.
- [ ] Tôi không coi nhiều TIME_WAIT là chứng minh port exhaustion.
- [ ] Tôi phân biệt proxy downstream/upstream, pending pools và local 503/504.
- [ ] Tôi đã kiểm tra worker/event-loop saturation và DB pool acquisition wait.
- [ ] Tôi không loại trừ cạn tài nguyên chỉ vì node CPU average thấp.
- [ ] Tôi đã xem CPU quota/throttling, GC, OOM, process FD và I/O pressure theo scope.
- [ ] Tôi kiểm tra HPA decisions, Pod readiness/placements và actual traffic distribution.
- [ ] Tôi nhớ existing HTTP/2/gRPC connections không tự chia lại khi scale Pods.
- [ ] Tôi không coi missing metric series là metric=0.
- [ ] Tôi ghi scrape interval/aggregation và khả năng microburst giữa các samples.
- [ ] Tôi đã ghi capture interface/filter/time/snaplen/drop counters nếu dùng PCAP.
- [ ] Tôi không kết luận packet loss từ một trace thiếu packet khi capture có drop.
- [ ] Tôi phân biệt DNS/TCP/TLS/HTTP timeout stages và client deadline budget.
- [ ] Tôi có evidence về chặng nào tăng queue **đầu tiên**, không chỉ cái đang đỏ nhất.
- [ ] Tôi không restart/reset NAT, tăng toàn bộ timeouts/queues hoặc stress-test production để thử.
- [ ] Tôi tách **Observed / Configured / Hypothesis** và ghi điều chưa chứng minh.
- [ ] Nếu đề xuất change, có owner, approval, baseline, canary, monitoring và rollback.

### 24.1. Năm câu hỏi ngắn trước khi nói “hết tài nguyên”

1. **Nhu cầu tăng ở đơn vị nào?** HTTP requests, new TCP handshakes, PPS, bytes/s, DB queries hay retries?
2. **Hàng đợi nào tăng và từ lúc nào?** NIC/qdisc, TCP accept, proxy, app worker hay downstream pool?
3. **Năng lực nào chạm giới hạn?** CPU quota, pool max, FD, NAT mappings, NIC PPS, DB/server throughput?
4. **Đã thấy hệ quả ở đâu?** Wait latency, 429/503/504, SYN retransmission, zero-window, OOM hoặc deadline?
5. **Đã chứng minh quan hệ nhân quả tới đâu?** Có phép đo/đối chứng nào bác bỏ giả thuyết hàng đầu mà không phá hệ thống?

Chỉ khi biết câu trả lời có chứng cứ ở từng lớp, mới đưa ra kết luận có giá trị vận hành thay vì “hệ thống bị peak traffic nên tăng hết mọi limit”.


## Kết luận

**Kết luận bài học:** Tải đột biến, cạn tài nguyên và hàng đợi tăng theo thời gian phải được đánh giá như **chuỗi tín hiệu trên một pipeline có giới hạn**. Đo tốc độ đến, tốc độ hoàn tất, backlog, wait/service time, drop/reject và deadline theo **cùng thời gian/điểm đo**, phân biệt từng hàng đợi ở NIC, TCP, proxy, ứng dụng và phụ thuộc downstream. Một đồ thị CPU trung bình hoặc một lần ping sau sự cố không đủ xác định nguyên nhân. Hãy thu bằng chứng trước thay đổi, nêu rõ giới hạn telemetry, thử nghiệm ít tác động và có thể bác bỏ giả thuyết, rồi mới đề xuất thay đổi có kiểm soát.

