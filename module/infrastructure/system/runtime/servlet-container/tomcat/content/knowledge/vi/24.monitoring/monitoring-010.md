# Cảnh báo theo mức bão hòa và ảnh hưởng người dùng

Khi vận hành Apache Tomcat cho ứng dụng web Java, một hệ thống có thể có CPU cao mà người dùng vẫn thao tác bình thường, hoặc CPU thấp nhưng phần lớn request đã timeout vì database không phản hồi. Vì vậy, một chiến lược giám sát tốt không thể chỉ dựa vào quy tắc “CPU trên 80% thì gửi cảnh báo”. Cần phân biệt **mức bão hòa tài nguyên (saturation)** và **ảnh hưởng thực sự tới người dùng (user impact)**, rồi kết nối chúng trong cùng quy trình quan sát và ứng cứu.

Trong Tomcat, hiện tượng bão hòa có thể xuất hiện ở HTTP Connector/Executor, số kết nối đồng thời, hàng chờ trước Connector, JDBC connection pool, heap/GC, database hoặc một dịch vụ downstream. Ảnh hưởng người dùng thường biểu hiện ở request chậm, tăng lỗi, không thể đăng nhập, không tạo được đơn hàng hoặc một luồng nghiệp vụ quan trọng bị gián đoạn. Hai nhóm tín hiệu này có liên quan nhưng **không thay thế được nhau**.

Bài học hướng dẫn thiết kế SLI/SLO, lựa chọn metric Tomcat/JVM/ứng dụng, thiết lập ngưỡng và cửa sổ quan sát, phân biệt paging với cảnh báo năng lực, dùng PromQL/Alertmanager ở mức minh họa, kiểm tra quy tắc tránh báo động giả và tổ chức runbook điều tra theo bằng chứng. Những ngưỡng số trong ví dụ cần được hiệu chỉnh theo lưu lượng, mức chịu tải, SLO và trách nhiệm trực vận hành thực tế; không phải ngưỡng tối ưu chung cho mọi cụm Tomcat.

## 1. Hai chiều của một cảnh báo: người dùng và tài nguyên

**User impact** trả lời: *Người dùng có nhận được dịch vụ đúng và đủ nhanh hay không?*

Ví dụ:

- `POST /checkout` trả `500` hoặc `503` tăng cao.
- Đăng nhập thất bại do ứng dụng hoặc dependency lỗi.
- p95/p99 latency của endpoint tra cứu tăng vượt mục tiêu.
- Lệnh thanh toán báo thành công ở HTTP nhưng thực tế không hoàn tất nghiệp vụ.
- Trình duyệt không thiết lập được WebSocket, hoặc sự kiện SSE tới quá chậm.
- Một số vùng, ISP hoặc tenant không truy cập được qua public endpoint.

**Saturation** trả lời: *Hệ thống đang gần hay đã vượt giới hạn tài nguyên nào?*

Ví dụ:

- Worker threads thực sự bận sát giới hạn Executor/Connector.
- Kết nối đang mở gần `maxConnections`, yêu cầu mới bắt đầu chờ hoặc bị từ chối.
- JDBC pool hết connection khả dụng, nhiều request đứng ở `getConnection()`.
- CPU liên tục cao, heap thiếu vùng trống và GC pause tăng.
- Database xuất hiện lock contention, hết connection hoặc I/O quá tải.
- Proxy/load balancer có backlog, upstream reset và retry storm.

### 1.1. Ma trận quyết định

| User impact | Saturation | Ý nghĩa | Phản ứng thường phù hợp |
|---|---|---|---|
| Chưa thấy | Thấp | Hoạt động bình thường hoặc chưa có đủ tín hiệu | Theo dõi baseline và chất lượng telemetry |
| Chưa thấy | Cao | Gần giới hạn; có thể có headroom hoặc workload bình thường | Cảnh báo sớm/đánh giá capacity, không tự động page |
| Có | Cao | Có khả năng nghẽn tài nguyên ảnh hưởng dịch vụ | Page theo SLO, dùng saturation để xác định nút thắt |
| Có | Thấp | Lỗi phần mềm, downstream, DNS, TLS, auth hoặc metric đo sai | Page theo impact; **không** bỏ qua vì CPU/threads thấp |

**Nguyên tắc vận hành:** ưu tiên đánh thức người trực vì triệu chứng người dùng hoặc nguy cơ mất SLO đã được chứng minh. Tín hiệu tài nguyên là chỉ dẫn *vì sao* hệ thống có thể hỏng, hoặc là cảnh báo sớm khi có hành động phòng ngừa rõ ràng.

## 2. Đường đi của request và những nơi có thể nghẽn

Một request HTTPS thường đi qua nhiều tài nguyên trước khi người dùng nhận response:

~~~mermaid
flowchart LR
    U[Browser / mobile client] --> P[CDN / load balancer / proxy]
    P --> C[Tomcat Connector]
    C --> E[Executor / Servlet worker]
    E --> A[Ứng dụng / WAR]
    A --> D[JNDI JDBC pool]
    D --> DB[(Database)]
    A --> X[HTTP downstream]
    P --> ML[Ingress HTTP SLI]
    C --> M1[Connection metrics]
    E --> M2[Thread busy metrics]
    D --> M3[Pool wait metrics]
    DB --> M4[Database latency]
~~~

Khi `POST /orders` mất 10 giây, nguyên nhân có thể là:

1. Proxy không kết nối tới backend, nên Tomcat **không nhìn thấy request**.
2. Tomcat nhận connection nhưng worker bị chiếm bởi thao tác khác.
3. Worker vào Servlet và bị chặn khi mượn JDBC connection.
4. JDBC connection đã mượn, nhưng SQL chờ lock hoặc database quá tải.
5. Ứng dụng chờ một HTTP service khác, trong khi database vẫn khỏe.
6. Ứng dụng xử lý thành công nhưng response bị lỗi ở proxy hoặc client mất kết nối.

Nếu chỉ monitor `currentThreadsBusy`, không thể phân biệt đầy đủ những trường hợp trên. Cần lấy **SLI tại điểm nhìn người dùng**, kết hợp metric ở mỗi hop, và dùng trace/log để chứng minh quan hệ.

### 2.1. Đo từ hai phía

- **Từ ngoài vào (black-box):** HTTPS probe, synthetic login/checkout, tỷ lệ HTTP response thực tế và latency tại edge. Phát hiện lỗi DNS, TLS, LB, route và Tomcat.
- **Từ bên trong (white-box):** JMX, JVM, application timers, JDBC pool, dependency latency. Giúp xác định nút thắt và dự đoán saturation.
- **Từ người dùng thật (RUM):** web/mobile timing, JavaScript errors, trải nghiệm theo vùng/thiết bị khi có yêu cầu và cơ chế bảo vệ dữ liệu phù hợp.

Không nên cho liveness probe của Tomcat đại diện cho “người dùng mua hàng được”. Liveness trả lời tiến trình có còn hoạt động, còn giao dịch nghiệp vụ có thể thất bại ở bất kỳ thành phần nào.

## 3. Golden signals và SLI cho ứng dụng Tomcat

Bốn tín hiệu phổ biến để đánh giá một dịch vụ là **traffic, errors, latency, saturation**.

| Golden signal | Câu hỏi | Ví dụ metric | Lưu ý khi dùng |
|---|---|---|---|
| Traffic | Dịch vụ nhận bao nhiêu yêu cầu/công việc? | Requests/s, login attempts/s, orders/min | Traffic thấp bất thường có thể là lỗi routing, không phải “khỏe” |
| Errors | Bao nhiêu yêu cầu không đạt kỳ vọng? | HTTP 5xx, timeout, checkout failure | Không phải mọi 4xx là lỗi hệ thống, cũng không phải mọi 200 là thành công |
| Latency | Người dùng chờ bao lâu? | p50/p95/p99, SLI tỷ lệ request dưới ngưỡng | Phân tách fast error với slow success; đừng chỉ dùng average |
| Saturation | Thành phần nào đang hết năng lực xử lý? | Busy threads/max, DB pool active/max, CPU, heap/GC | Utilization cao không tự chứng minh user impact |

### 3.1. Lựa chọn đúng “request tốt”

Giả sử dịch vụ `orders` có SLO cho endpoint checkout. Một request tốt có thể được định nghĩa là **được ứng dụng nhận và hoàn tất thành công trong 2 giây**, không vi phạm điều kiện nghiệp vụ. Một request lỗi gồm:

- HTTP `5xx` do server hoặc dependency gây ra.
- Deadline/timeout khiến người dùng không nhận được kết quả hợp lệ.
- Response HTTP `200` nhưng payload nghiệp vụ báo lỗi server-side.
- Request bị từ chối vì saturation (ví dụ `503` hoặc `429` theo chính sách), **nếu trải nghiệm đó thuộc phạm vi bad events của SLO**.

Nên **phân loại 4xx có chủ đích**. `401` do nhập sai mật khẩu và `404` do client gọi URL không tồn tại thường không được tính là availability failure của service. Nhưng `429` do hệ thống quá tải với user hợp lệ, hoặc `403` xảy ra hàng loạt vì lỗi phân quyền sau release, có thể cần tính là ảnh hưởng người dùng. Quy tắc SLI phải công khai, nhất quán giữa đội vận hành và product.

### 3.2. Phạm vi SLI

Nên đo các luồng đủ quan trọng và có người chịu trách nhiệm:

- `POST /orders/checkout`: tỷ lệ tạo đơn thành công và latency.
- `POST /login`: xác thực hợp lệ hoàn tất, không nhầm invalid credentials với outage.
- `GET /catalog`: latency và 5xx cho truy cập thường xuyên.
- WebSocket connect: handshake `101` và thiết lập kết nối thành công; trải nghiệm realtime sau handshake cần metric riêng.
- SSE/long polling: độ trễ gửi/nhận sự kiện và reconnect, không chỉ một HTTP status.

Dùng **route template** như `/orders/{id}` thay vì raw path `/orders/8472901` để tránh cardinality cao. Đừng dùng request ID, user ID, session ID hay email làm label cho metric.

## 4. SLI, SLO và error budget

**SLI (Service Level Indicator)** là chỉ số đo trải nghiệm, ví dụ tỷ lệ request tốt. **SLO (Service Level Objective)** là mục tiêu của SLI trên một cửa sổ thời gian; **error budget** là phần không đáp ứng mục tiêu được phép theo SLO.

Với một availability SLO tính theo request:

\[
\mathrm{SLI}_{\text{good}} = \frac{\text{số request tốt}}{\text{tổng request đủ điều kiện}}
\]

\[
\mathrm{ErrorRatio}=1-\mathrm{SLI}_{\text{good}}
\]

Ví dụ SLO **99,9% request tốt** trong 30 ngày:

- Tỷ lệ request lỗi được phép theo mục tiêu: **0,1%**, hay `0.001`.
- Nếu coi đây là availability dựa trên thời gian và traffic liên tục, phép quy đổi trực quan là `30 × 24 × 60 × 0,001 = 43,2 phút`.
- **Nhưng nếu SLO thực sự dựa trên số request**, ngân sách là **0,1% số request đủ điều kiện**, không phải bảo đảm đúng 43,2 phút downtime; traffic từng thời điểm có thể khác nhau.

### 4.1. Burn rate là gì?

**Error-budget burn rate** so sánh tỷ lệ lỗi quan sát được với tỷ lệ lỗi mà SLO cho phép:

\[
\mathrm{BurnRate} =
\frac{\mathrm{ErrorRatio}_{\text{observed}}}{1-\mathrm{SLOTarget}}
\]

Với SLO 99,9%:

| Error ratio quan sát | Burn rate | Diễn giải |
|---|---|---|
| 0,1% | 1 | Đang tiêu thụ budget ở tốc độ tương ứng toàn bộ mức cho phép |
| 0,6% | 6 | Tiêu thụ nhanh gấp 6 lần tốc độ budget cơ sở |
| 1,44% | 14,4 | Tiêu thụ nhanh gấp 14,4 lần |
| 5% | 50 | Ảnh hưởng lớn nếu lưu lượng đủ đại diện |

Một spike 5% trong **1 phút với 10 request** khác với 5% trong **1 giờ với 100.000 request**. Phải kết hợp cửa sổ thời gian, mẫu quan sát và mức ảnh hưởng thực tế, không page theo một phép chia từ vài request.

### 4.2. Multiple-window, multiple-burn-rate

Một chiến lược thường dùng hai cửa sổ cho cùng một mức burn rate:

- **Cửa sổ dài:** hạn chế page vì những spike quá ngắn.
- **Cửa sổ ngắn:** phát hiện sự cố còn diễn ra, tránh page cho một đợt lỗi đã kết thúc.

Ví dụ minh họa với 99,9% SLO:

| Tầng | Hai cửa sổ | Burn rate | Mục tiêu cảnh báo |
|---|---|---|---|
| Fast page | 1 giờ và 5 phút | Trên 14,4 | Ảnh hưởng lớn đang diễn ra, cần phản ứng nhanh |
| Slow page | 6 giờ và 30 phút | Trên 6 | Ảnh hưởng vừa nhưng kéo dài |
| Ticket/review | 1–3 ngày và cửa sổ ngắn tương ứng | Thấp hơn | Cải thiện chất lượng/capacity, không đánh thức người trực cho mọi trường hợp |

Ngưỡng và cửa sổ phải được thiết kế từ SLO của chính dịch vụ, traffic thực tế và on-call policy; những giá trị trên chỉ là **mẫu tham khảo**. Với hệ thống ít traffic, cân nhắc tổng số bad events, synthetic probes hoặc SLI dạng time-window thay vì alert dựa trên một request lỗi duy nhất.

## 5. Các metric saturation quan trọng trong Tomcat

Tomcat đưa nhiều số liệu qua JMX; tên MBean và tên Prometheus series sau export **phụ thuộc phiên bản, Connector, Executor và JMX exporter mapping**. Cần xác nhận bằng endpoint metrics/JMX của instance đang chạy, không sao chép tên series minh họa như thể chúng luôn có sẵn.

### 5.1. Connector và Executor

| Tín hiệu | Ý nghĩa | Khi nào đáng lo | Không được suy ra |
|---|---|---|---|
| `currentThreadsBusy` | Số worker đang bận xử lý tại ThreadPool/Executor tương ứng | Tăng sát năng lực thực tế và kèm wait/error/latency | Mỗi connection mở giữ một worker |
| `currentThreadCount` | Số worker hiện có | Tăng tới giới hạn, threads busy cao liên tục | Tổng này bằng `maxThreads` ở mọi cấu hình |
| `maxThreads` / Executor max | Năng lực thread được cấu hình | Busy ratio kéo dài cao | Có thể chia được cho mọi Connector mà không xét shared Executor |
| Connections/open sockets | Số kết nối đang mở qua listener theo exporter hỗ trợ | Gần giới hạn và xuất hiện đợi/chấp nhận chậm | Bằng số request đang xử lý |
| `maxConnections` | Giới hạn connections tại Connector theo cấu hình | Kết hợp occupancy và accept behavior | `acceptCount` là số request đang queue thực tế |
| `requestCount`/`errorCount` | Bộ đếm request/error trong GlobalRequestProcessor tùy Connector | Tốc độ lỗi tăng, phải xét reset và ý nghĩa metric | Bằng số request “xấu” của SLO ứng dụng |
| `processingTime`/latency | Chỉ số xử lý ở Connector/Exporter | Tăng cùng tải thực tế | Bằng latency end-to-end của browser |

**Đặc biệt:** nếu nhiều Connector cùng sử dụng một shared Executor, lấy số busy/max từ đúng Executor tương ứng. Metric từ Connector không thể được cộng/tổng hợp tùy ý để tính một tỷ lệ bận tổng cluster. Với NIO, socket idle có thể không giữ worker thread nhưng vẫn tiêu thụ connection/file descriptor và memory.

### 5.2. `acceptCount` không phải queue depth metric

`acceptCount` là một **tham số cấu hình giới hạn backlog/accept behavior** ở tầng socket/Connector, chịu ảnh hưởng của hệ điều hành và implementation. Nó không phải đồng hồ cho biết “hiện tại có 50 request đang chờ”. Nếu nghi backlog:

- Đo connection attempts và lỗi `connect timeout`/reset.
- Kiểm tra dropped connections và SYN/accept queue từ metric OS/proxy thích hợp.
- Đối chiếu `maxConnections`, worker busy, upstream connect time và `502/503/504`.
- Xác minh cấu hình Connector và khả năng của listener theo đúng Tomcat/JDK/OS.

Không dựng alert `queue_utilization = acceptCount/maxConnections`; hai cấu hình đó không đại diện số lượng đang sử dụng.

### 5.3. JVM: CPU, heap và GC

| Chỉ số | Tín hiệu | Diễn giải đúng |
|---|---|---|
| JVM process CPU | Số CPU-time tiến trình sử dụng | So với **CPU quota/core có sẵn**, xét container throttling |
| Heap used/max | Mức chiếm dụng heap | Tăng cao chưa phải OOM; cần xem sau GC và tốc độ allocation |
| GC pause p95/p99 / GC time | Thời gian ứng dụng có thể bị gián đoạn | Pause dài ảnh hưởng tail latency |
| Old-gen occupancy sau full/major GC | Khả năng thu hồi bộ nhớ | Tăng liên tục có thể gợi ý leak/pressure |
| Threads, blocked/waiting states | Hoạt động của JVM threads | Cần thread dump có kiểm soát để phân biệt lock và I/O |
| Container memory usage / OOM kills | Cận giới hạn hệ thống | Heap thấp vẫn có thể OOM do native/direct memory, metaspace, threads |

**Heap 85% không tự nghĩa là khẩn cấp.** JVM có thể sử dụng heap đáng kể trước khi GC rồi giảm. Ngược lại, CPU thấp cùng GC pause/lock contention hoặc database timeout vẫn có thể tạo user impact nghiêm trọng. Cần kết hợp metric thay vì chỉ một ngưỡng tĩnh.

### 5.4. JDBC pool và dependency

Các ứng dụng Tomcat dùng JNDI `DataSource` có thể dùng DBCP 2 hoặc Tomcat JDBC Pool. Các metric thiết yếu:

- Active connections / pool limit (`maxTotal` với DBCP 2, `maxActive` với Tomcat JDBC Pool).
- Idle connections, threads waiting for connection.
- `getConnection()` acquisition latency và timeout rate.
- Connection creation/validation failures.
- Database query/transaction latency, lock waits và `max_connections` budget toàn cụm.
- HTTP downstream call latency, timeout, circuit-breaker opens và retry rate.

**Đừng tăng pool chỉ vì active đạt max.** Nếu connection được giữ qua một HTTP call chậm, tăng pool chỉ cho nhiều request hơn cùng chờ dependency; có thể khiến database quá tải và làm tình hình xấu hơn.

### 5.5. Session và WebSocket

Số active sessions từ Tomcat Manager **không phải** số request in-flight. Nhiều sessions có thể idle; một session có thể gửi nhiều request đồng thời. Với WebSocket/SSE, theo dõi số connections còn mở, handshake failures, heartbeat, outbound queue, reconnect và message latency riêng; `currentThreadsBusy` thấp không chứng minh hệ thống còn nhiều socket/memory capacity.

## 6. Tính tỷ lệ saturation và headroom có ý nghĩa

Một metric utilization đơn giản:

\[
\mathrm{BusyThreadRatio} =
\frac{\mathrm{currentThreadsBusy}}
{\mathrm{configuredEffectiveMaxThreads}}
\]

Ví dụ instance Tomcat có Executor tối đa 200 threads, đang bận 170:

\[
170/200 = 85\%
\]

Tỷ lệ này giúp hiểu mức dùng capacity tại thời điểm đo, nhưng **không bảo đảm 15% threads còn trống đủ cho một burst**. Trong cùng khoảng thời gian, latency có thể tăng do database chậm, request giữ thread lâu hơn và hệ thống nhanh chóng đạt 100%.

Với JDBC pool:

\[
\mathrm{DBPoolUtilization} =
\frac{\mathrm{ActiveConnections}}
{\mathrm{ConfiguredMaxConnections}}
\]

Ví dụ 28/32 = 87,5%. Cần nhìn thêm số waiters và acquire p99. Pool 90% active nhưng `getConnection()` vẫn nhanh và DB khỏe có thể phù hợp với traffic ngắn; pool 60% mà acquire timeout nhiều có thể là lỗi driver/network/validation hoặc metric sai.

### 6.1. High utilization ≠ high saturation

**Utilization** là mức tài nguyên đang dùng; **saturation** còn hàm ý tài nguyên phải xếp hàng, bị chặn hoặc sắp hết khả năng phục vụ. Vì thế, khi điều tra:

- Threads bận cao + tăng HTTP queue/latency → bằng chứng saturation mạnh hơn busy ratio đơn độc.
- Active DB pool cao + waiters tăng + borrow timeout → nguy cơ mất dịch vụ rõ.
- CPU cao + throttling + p99 tăng → cần điều tra capacity hoặc workload.
- CPU cao mà latency/errors ổn, không có queue và có dự phòng autoscale → thường nên đánh giá capacity thay vì page ngay.

### 6.2. Ngưỡng phải dựa vào baseline và tải thử

Ví dụ một hệ thống phục vụ traffic burst ngắn thường có busy ratio 90% trong vài giây mà không ảnh hưởng người dùng. Một hệ thống khác đạt 70% trong 10 phút đã làm p99 tăng vì phần request còn lại đồng thời chờ một DB pool nhỏ.

Hãy dùng:

1. Đồ thị normal day, peak day, release và sự kiện traffic lớn.
2. Load test đo throughput, p95/p99, 5xx, queue và điểm throughput không tăng thêm.
3. Capacity headroom theo một node thất bại (N-1) nếu yêu cầu high availability.
4. Autoscaling latency/cooldown, readiness và startup duration thực tế.
5. Giới hạn của database, OS file descriptors, proxy và downstream.

Ngưỡng saturation là một **dấu hiệu có ngữ cảnh** chứ không phải chân lý áp dụng cho mọi môi trường.

## 7. Thiết kế cảnh báo theo mức độ ưu tiên

Nên chia các alert thành hai nhóm chính: **triệu chứng (symptom)** và **nguyên nhân/áp lực tài nguyên (cause/capacity)**.

| Alert | Điều kiện minh họa | Độ ưu tiên tham khảo | Hành động |
|---|---|---|---|
| SLO error-budget burn rate cao | Fast/slow burn với đủ traffic | **Page** | Triage user impact, rollback/cô lập/giảm tải |
| Synthetic checkout/login liên tục thất bại | Nhiều probe/vùng/cửa sổ xác nhận | **Page** khi luồng trọng yếu hỏng | Kiểm tra toàn tuyến edge→app→dependency |
| End-to-end latency SLI xấu kéo dài | Tỷ lệ request vượt deadline cao | **Page** nếu vi phạm SLO lớn | Kiểm tra queue, threads, DB, GC, downstream |
| Một Tomcat instance busy ratio cao | >85–90% trong 10 phút, chưa user impact | Ticket/notification | Dự báo capacity, xem autoscale/traffic |
| JDBC pool waiters + borrow timeout | Waiters và timeout tăng, users bị ảnh hưởng | Page theo impact; alert chẩn đoán | Kiểm tra leaks, SQL, pool size và DB |
| JVM memory/GC pressure kéo dài | Old-gen/GC pause tăng cùng latency | Warning/page tùy ảnh hưởng | Heap, allocation, GC, OOM risk |
| Một backend không scrape được | `up=0` hoặc exporter mất | Warning hay page tùy số replicas/availability | Phân biệt process down với telemetry down |
| HTTP request rate giảm gần 0 bất thường | Historical baseline/synthetic probes xác nhận | Page nếu public service mất traffic | Kiểm tra DNS/LB/ingress/collector |
| SSO/login error tăng riêng | Tỷ lệ xác thực bất thường theo flow | Page nếu user không đăng nhập được | Kiểm tra Realm/IdP/cookie/TLS |

Ngưỡng `>85–90%` chỉ là ví dụ để minh họa alert về headroom. Độ ưu tiên nên dựa trên **hệ quả và hành động**: cảnh báo nào không thể hành động vào ban đêm và không làm mất user-facing SLO thì thường không nên đánh thức người trực.

### 7.1. Page, ticket và dashboard

- **Page:** có ảnh hưởng người dùng hiện tại hoặc sắp mất SLO nhanh, người trực có hành động khẩn cấp rõ.
- **Ticket:** rủi ro capacity, xu hướng xấu hoặc công việc cải thiện không cần đánh thức ngay.
- **Dashboard:** các metric hữu ích cho điều tra nhưng chưa đủ bằng chứng để tự gửi alert.

Đừng tạo một page cho mọi chỉ số cao. Khi DB chết, hàng chục alert “Tomcat busy”, “DB pool empty”, “error rate high” cùng page sẽ làm chậm ứng cứu. Dùng grouping/inhibition/suppression hợp lý để một sự cố có **một tập cảnh báo có ngữ cảnh**.

### 7.2. Thời gian chờ `for` và cửa sổ đánh giá

Một biểu thức `for: 5m` yêu cầu điều kiện duy trì trong thời gian tương ứng của hệ thống alerting; nó **không** đồng nghĩa PromQL đang đo một cửa sổ 5 phút. Có thể kết hợp:

- `rate(metric[5m])`: ước lượng biến động trong 5 phút dữ liệu.
- `for: 5m`: điều kiện so sánh còn đúng trong ít nhất khoảng đó.

Một alert dùng cả hai thường chậm hơn 5 phút từ sự kiện ban đầu tới lúc kích hoạt; cần tính tổng độ trễ dự kiến với scrape interval, evaluation interval, ingestion latency và thời gian phản ứng mong muốn.

## 8. Instrumentation: đặt contract metric trước khi viết PromQL

Các metric bên dưới là **schema minh họa do ứng dụng/exporter phát hành**, không phải tên metric mặc định chắc chắn có trong Tomcat:

| Metric minh họa | Loại | Labels khuyến nghị | Ý nghĩa |
|---|---|---|---|
| `app_http_requests_total` | Counter | service, route, method, status_class, outcome | Tổng request đủ điều kiện SLI |
| `app_http_request_duration_seconds_bucket` | Histogram | service, route, method, le | Thời gian server-side HTTP |
| `tomcat_worker_busy_threads` | Gauge | instance, connector/executor | Worker đang bận |
| `tomcat_worker_max_threads` | Gauge | instance, connector/executor | Giới hạn effective threads |
| `tomcat_connections_open` | Gauge | instance, connector | Socket đang mở, nếu exporter cung cấp |
| `jdbc_pool_active_connections` | Gauge | service, instance, pool | Connection đang mượn |
| `jdbc_pool_max_connections` | Gauge | service, instance, pool | Giới hạn của pool |
| `jdbc_pool_waiting_threads` | Gauge | service, instance, pool | Threads chờ connection |
| `jdbc_pool_borrow_timeouts_total` | Counter | service, instance, pool | Số timeout khi mượn connection |
| `jvm_gc_pause_seconds_bucket` | Histogram | service, instance, le | GC pause theo instrumentation |
| `synthetic_journey_success` | Gauge | journey, region | Kết quả kiểm tra end-to-end |

Trong production, nên chọn hoặc đặt tên metrics theo chuẩn của stack đang dùng (Micrometer, OpenTelemetry Collector, JMX exporter, Prometheus instrumentation). **Xác minh tên, type, đơn vị, nhãn và cách tính series thật** trước khi triển khai rule. Ví dụ một exporter có `tomcat_threads_busy` thay vì `tomcat_worker_busy_threads` là điều bình thường; đổi tên metric trong rule theo mapping thực tế.

### 8.1. Counters, gauges và histogram

- **Counter** tăng theo số sự kiện; dùng `rate()`/`increase()` để tính theo thời gian, vì counter có thể reset khi Tomcat restart.
- **Gauge** mô tả giá trị tại thời điểm đo như active connections hoặc busy threads; không dùng `rate()` lên gauge rồi hiểu là utilization.
- **Histogram** hỗ trợ tỷ lệ dưới ngưỡng (SLI) và ước lượng quantiles từ bucket; classic histogram có label `le`.
- **Summary quantile** và histogram không thể cộng gộp giống nhau; lựa chọn phải phù hợp mục tiêu phân tích toàn cụm.

Không đưa raw URL, request ID, IP client hoặc session ID vào labels. Dùng `route="/orders/{id}"`, `status_class="5xx"` và những nhãn có tập giá trị kiểm soát.

### 8.2. Đo ở proxy hay application?

SLO từ browser/edge có thể bao gồm proxy queue, network tới Tomcat và lỗi trước Servlet. SLI từ ứng dụng đo business events sau khi request đã vào service. Cả hai có giá trị, nhưng **không được trộn tử và mẫu số từ hai nguồn không tương thích**.

Nếu `app_http_requests_total` chỉ ghi các request đã vào Servlet, nó **không** thấy `502` khi Nginx không kết nối được backend. Với availability public, nên có edge metrics hoặc synthetic checks bổ sung, hoặc định nghĩa SLO ứng dụng với phạm vi được giới hạn rõ.

## 9. PromQL minh họa: lỗi HTTP và latency

Giả sử ứng dụng `orders` xuất các counter/histogram đúng như mục trên, một cách tính HTTP 5xx ratio:

~~~promql
sum(rate(app_http_requests_total{
  service="orders",status_class="5xx"
}[5m]))
/
clamp_min(
  sum(rate(app_http_requests_total{service="orders"}[5m])),
  0.001
)
~~~

`clamp_min()` tránh chia cho 0 quá gần 0 nhưng **không tự xử lý đầy đủ low traffic hoặc missing series**. Để alert, cần gate theo số request quan sát, kiểm tra lỗ hổng telemetry và xác định những lỗi nghiệp vụ HTTP 200 có cần nằm trong SLI khác hay không.

Ví dụ yêu cầu đủ **ít nhất 100 request trong 5 phút** mới áp dụng ngưỡng 5xx ratio 5%:

~~~promql
(
  sum(rate(app_http_requests_total{
    service="orders",status_class="5xx"
  }[5m]))
  /
  clamp_min(sum(rate(app_http_requests_total{
    service="orders"
  }[5m])), 0.001)
) > 0.05
and on()
sum(increase(app_http_requests_total{
  service="orders"
}[5m])) >= 100
~~~

Đây là rule **tham khảo**. Với traffic thấp, gate này có thể che mất một endpoint quan trọng bị hỏng. Phải bổ sung synthetic probes hoặc một alert chuyên biệt cho các luồng trọng yếu. Nếu error counter chưa tồn tại ở thời điểm không có lỗi, kiểm tra instrumentation và vector matching để tránh nhầm “no data” với 0% lỗi.

### 9.1. Latency p95 từ classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(app_http_request_duration_seconds_bucket{
      service="orders",route="/orders/checkout"
    }[5m])
  )
)
~~~

Kết quả là ước lượng p95 **từ bucket** ở cửa sổ đã chọn, không phải giá trị p95 chính xác của mọi request từng xảy ra. Nó chịu ảnh hưởng độ rộng bucket và lưu lượng mẫu. Với histogram mới theo native format, câu truy vấn và cách aggregation có thể khác; cần đối chiếu hệ Prometheus/exporter đang dùng.

Nếu muốn **latency SLI** kiểu “ít nhất 99% checkout request kết thúc dưới 2 giây”, tỷ lệ vượt deadline có thể tính trực tiếp từ histogram buckets:

~~~promql
(
  sum(rate(app_http_request_duration_seconds_count{
    service="orders",route="/orders/checkout"
  }[5m]))
  -
  sum(rate(app_http_request_duration_seconds_bucket{
    service="orders",route="/orders/checkout",le="2"
  }[5m]))
)
/
clamp_min(
  sum(rate(app_http_request_duration_seconds_count{
    service="orders",route="/orders/checkout"
  }[5m])),
  0.001
)
~~~

Biểu thức này yêu cầu histogram thực sự có bucket **`le="2"`**, tính theo **giây**, và metric count/bucket có cùng tập nhãn/nguồn. Nếu không có bucket 2 giây, phải cấu hình instrumentation hoặc lựa chọn lại mục tiêu, không tùy tiện nội suy như một kết quả đo trực tiếp. HTTP request kết thúc bằng lỗi nhanh cần được xét chung với availability SLI để không “đạt latency” nhờ trả lỗi ngay lập tức.

### 9.2. Tách cảnh báo symptom khỏi cause

Số liệu ứng dụng lỗi/latency là **symptom**; busy threads, DB waiters và GC là **cause evidence**. Một rule chỉ page nếu error ratio cao **và** worker threads busy >90% có thể bỏ sót outage do database, DNS hoặc TLS khi threads không busy. Vì thế, thiết kế thông thường là:

1. Page theo SLO/user impact độc lập.
2. Đưa saturation metrics và dashboard link vào alert annotations/runbook.
3. Có cảnh báo saturation riêng với mức độ thấp hơn hoặc page khi đã chứng minh capacity sắp gây impact không thể tránh.

## 10. PromQL minh họa: cảnh báo theo burn rate

Giả sử đã có recording rules tính **tỷ lệ bad events** trong những cửa sổ tương ứng, cùng labels `service` và tên series:

~~~text
slo:availability_bad_ratio:5m
slo:availability_bad_ratio:1h
slo:availability_bad_ratio:30m
slo:availability_bad_ratio:6h
~~~

Các series này **không tự tồn tại** trong Tomcat/Prometheus; đội vận hành phải định nghĩa từ cùng SLI numerator/denominator, xử lý traffic thấp và thiếu telemetry. Khi SLO là 99,9%, tỷ lệ budget cơ sở là 0,001.

~~~yaml
groups:
  - name: orders-slo-alerts
    rules:
      - alert: OrdersFastBudgetBurn
        expr: |
          (
            slo:availability_bad_ratio:1h{service="orders"} > 0.0144
            and on(service)
            slo:availability_bad_ratio:5m{service="orders"} > 0.0144
          )
        for: 2m
        labels:
          service: orders
          severity: page
        annotations:
          summary: "Orders đang tiêu thụ error budget rất nhanh"
          description: "SLO 99.9%, burn rate >14.4 trên 1h và 5m."
          runbook_url: "https://runbooks.example.test/orders/slo"

      - alert: OrdersSlowBudgetBurn
        expr: |
          (
            slo:availability_bad_ratio:6h{service="orders"} > 0.006
            and on(service)
            slo:availability_bad_ratio:30m{service="orders"} > 0.006
          )
        for: 5m
        labels:
          service: orders
          severity: page
        annotations:
          summary: "Orders tiêu thụ error budget kéo dài"
          description: "SLO 99.9%, burn rate >6 trên 6h và 30m."
          runbook_url: "https://runbooks.example.test/orders/slo"
~~~

**Các địa chỉ runbook trong ví dụ là placeholder**, không phải URL có thật. Các ngưỡng đã được chuyển từ burn rate thành bad ratio: `14,4 × 0,001 = 0,0144`; `6 × 0,001 = 0,006`. Ví dụ trên chỉ mô tả alert rule; phải bổ sung định nghĩa recording rules, scrape configuration, SLI validation, low-traffic handling và quy tắc routing của Alertmanager trước khi dùng.

### 10.1. Tại sao dùng hai cửa sổ?

Nếu `1h` vượt ngưỡng nhưng `5m` đã bình thường, đợt lỗi có thể đã kết thúc; không cần page một sự cố lịch sử chỉ vì cửa sổ dài còn mang lỗi. Nếu `5m` xấu trong một đợt ngắn nhưng `1h` chưa xấu, hệ thống có thể đợi thêm bằng chứng trước khi page. Hai cửa sổ kết hợp giảm nhiễu, nhưng không thay thế synthetic alert cho outage nặng trên hệ thống traffic thấp.

### 10.2. Error-budget-based paging không thay thế tất cả cảnh báo

Một hệ thống không có traffic vì DNS fail có thể không tạo `bad requests` trong ứng dụng. Một sự cố bảo mật, sắp hết hạn chứng chỉ TLS, ổ đĩa sắp đầy hoặc dữ liệu trong queue không được xử lý cũng có thể cần cảnh báo riêng dù HTTP SLO chưa xấu. Mỗi alert bổ sung nên có **threat model hoặc hậu quả user-facing dự kiến** và hành động rõ ràng.

## 11. PromQL minh họa: saturation của Tomcat và DB pool

Với các gauges do exporter thực sự phát theo contract ở mục 8:

~~~promql
tomcat_worker_busy_threads
/
clamp_min(tomcat_worker_max_threads, 1)
~~~

Đây là tỷ lệ theo từng tập labels instance/connector/executor. **Đừng dùng `sum(busy)/sum(max)` toàn cluster nếu mục tiêu là phát hiện một node bị nghẽn**, vì tỷ lệ trung bình có thể che node đã 100% khi các node khác còn rảnh.

Một rule về headroom, chỉ gửi notification/ticket:

~~~yaml
groups:
  - name: tomcat-capacity
    rules:
      - alert: TomcatWorkersNearLimit
        expr: |
          (
            tomcat_worker_busy_threads
            /
            clamp_min(tomcat_worker_max_threads, 1)
          ) > 0.90
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Tomcat worker busy >90% trong 10 phút"
          description: "Kiểm tra p95, 5xx, DB waiters và shared Executor trước khi tăng maxThreads."
~~~

Rule này **không nên tự page chỉ vì busy 90%**. Phải xác nhận exporter phản ánh đúng Executor nếu có pool chung; nếu metrics rỗng do exporter lỗi, rule này cũng có thể không kích hoạt.

Với JDBC pool, một biểu thức tỷ lệ active:

~~~promql
jdbc_pool_active_connections
/
clamp_min(jdbc_pool_max_connections, 1)
~~~

Nên bổ sung các dấu hiệu về **chờ và thất bại**:

~~~promql
(
  jdbc_pool_waiting_threads > 0
)
and on(service, instance, pool)
(
  rate(jdbc_pool_borrow_timeouts_total[5m]) > 0
)
~~~

Ví dụ chỉ áp dụng nếu metrics có cùng labels `service, instance, pool` và metric timeout counter thực sự được instrument. Một pool active 100% nhưng không có waiters/borrow errors chưa chắc cần page; ngược lại, borrow timeout ở một tenant quan trọng dù tỷ lệ active trung bình chưa cao vẫn có thể cần điều tra ngay.

### 11.1. Metric saturation không phải nguyên nhân tự động

Khi Worker threads busy cao, có thể phải:

- Kiểm tra thread dump có control về quyền và dữ liệu nhạy cảm.
- Xác định thread đang chờ DB, synchronized lock, remote HTTP, file I/O hay CPU.
- Đo `getConnection()` latency và transaction hold time.
- Đối chiếu p99 GC pause, CPU throttling và proxy upstream latency.
- Phân biệt quá tải do traffic mới với giữ worker quá lâu do bug/dependency.

**Tăng `maxThreads` khi DB pool đã hết có thể chỉ làm nhiều request chờ DB hơn**, tăng memory và áp lực scheduler mà không cải thiện throughput.

## 12. Phát hiện lỗi “không còn dữ liệu” và thiếu traffic

Hệ thống monitoring cũng có thể lỗi. Một dashboard thiếu series `tomcat_worker_busy_threads` không đồng nghĩa số busy là 0; nó có thể do exporter chết, target label đổi, JMX authentication thất bại hoặc collector không scrape được.

### 12.1. Kiểm soát `up` và exporter availability

Trong Prometheus, `up` thường biểu thị trạng thái scrape target:

~~~promql
up{job="tomcat-jmx-exporter"} == 0
~~~

Nếu target **biến mất khỏi service discovery**, series có thể không còn xuất hiện, nên rule `up == 0` một mình không bảo đảm phát hiện mọi missing target. Cần đối chiếu inventory/desired replica count, target discovery, heartbeats hoặc external checks theo nền tảng orchestrator.

Khi một trong ba Tomcat nodes mất JMX exporter nhưng HTTP traffic vẫn được phục vụ, có thể là **telemetry degradation** chứ không phải user outage. Độ ưu tiên phụ thuộc mức mất khả năng quan sát và số node còn lại. Nếu toàn bộ fleet không còn metrics, cần cảnh báo về monitoring pipeline ngay cả khi không có lỗi HTTP được ghi.

### 12.2. Traffic thấp khác sự cố rớt traffic

Một service ban đêm không nhận request có thể hoàn toàn bình thường. Một service công khai đang có hàng nghìn request/giây rồi đột ngột về 0 có thể do DNS, LB hoặc CDN mất tuyến, trong khi Tomcat `requestCount` không tăng và không ghi thêm 5xx.

Cách kiểm chứng:

- Đo incoming traffic tại **edge**, không chỉ ở Tomcat.
- So với baseline có ngày/giờ/chu kỳ; tránh ngưỡng “rps < 1” cho mọi service.
- Dùng synthetic probe từ bên ngoài để xác minh người dùng có thể truy cập.
- Kiểm tra collector và metric scrape trước khi kết luận traffic thực sự mất.
- Cân nhắc nhu cầu theo vùng để tránh bỏ sót sự cố một khu vực.

### 12.3. Counter reset và rollout

Khi restart Tomcat hoặc exporter, counters có thể reset. `rate()` xử lý counter resets theo thuật toán tương ứng, nhưng một rollout có thể thay instance label và làm series cũ biến mất. Cần kiểm tra việc tổng hợp theo service và sự thay đổi discovery trước/sau release. Không coi sụt request count trên một instance đang draining là outage của toàn dịch vụ.

## 13. Alertmanager: phân nhóm, chống trùng và định tuyến

Giả sử database bị treo khiến toàn cụm Tomcat tăng latency, `currentThreadsBusy` cao, JDBC pool waiters tăng, `5xx` tăng. Một incident có thể sinh hàng chục alert. Hệ thống trực cần thấy **ảnh hưởng, phạm vi và bằng chứng**, không phải nhận 30 notifications giống nhau.

Quy tắc nên có:

- **Grouping:** gom theo `service`, `environment`, `team`, đôi khi `cluster`; hạn chế tách theo mỗi instance với cùng incident symptom.
- **Inhibition:** khi alert cấp service cho biết user impact rõ ràng, giảm thông báo cause-level trùng lặp hoặc routing chúng thành context.
- **Deduplication:** giữ fingerprint ổn định; tránh labels thay đổi theo mỗi request/timestamp.
- **Escalation:** xác định lịch trực, fallback team, thời gian acknowledge và owner của service.
- **Silence có hạn:** dùng khi maintenance được phê duyệt; đặt thời gian kết thúc, lý do và người chịu trách nhiệm.
- **Runbook link:** mỗi page cần có URL runbook, dashboard và hướng hành động đầu tiên.

Không dùng inhibition quá rộng tới mức che mất **hai lỗi độc lập** hoặc làm mất cảnh báo bảo mật/safety-critical. Một alert page cấp SLO nên đi kèm link sang dashboard saturation, chứ không yêu cầu 20 alert saturation cùng page mới chứng minh sự cố.

### 13.1. Alert annotation hữu ích phải nói gì?

Một thông báo nên có:

~~~text
Service: orders
Environment: production
Impact: Checkout bad-event ratio > SLO burn threshold
Window: 1h and 5m
Affected scope: public /orders/checkout
First look: ingress status/error ratio, per-node latency, Tomcat busy,
            JDBC pool waiters, DB locks, downstream timeouts
Runbook: <approved internal runbook>
Dashboard: <approved service dashboard>
Owner/on-call: orders-platform
~~~

Tránh nhét raw session ID, IP người dùng, URL có token hoặc request body vào alert. Một alert có thể bao gồm **correlation ID của request mẫu** nếu hợp chính sách, nhưng không đưa request ID vào label tạo ra hàng triệu alert riêng biệt.

## 14. Runbook: điều tra alert ảnh hưởng người dùng theo thứ tự

Khi nhận page “checkout SLO burn cao”, mục tiêu 5–10 phút đầu tiên là **xác nhận impact, phạm vi và hướng giảm thiểu**, không phải chỉnh ngay `maxThreads`.

~~~mermaid
flowchart TD
    A[Nhận alert SLO / synthetic user failure] --> B{Telemetry và user impact có thật?}
    B -->|Chưa chắc| C[Kiểm tra edge metrics, synthetic probe, no-data]
    B -->|Có| D[Khoanh vùng endpoint, region, node, release]
    D --> E{Bottleneck thể hiện ở đâu?}
    E -->|Connector/Executor| F[Busy, open connections, accepts, thread state]
    E -->|JDBC/DB| G[Pool waiters, SQL latency, DB locks]
    E -->|JVM/CPU| H[GC pause, heap, CPU throttle, OOM]
    E -->|Proxy/downstream| I[Upstream errors, connect timeout, dependency latency]
    F --> J[Mitigation có kiểm soát]
    G --> J
    H --> J
    I --> J
    J --> K[Verify user SLI giảm lỗi, latency phục hồi]
    C --> K
    K --> L[Postmortem, alert tuning, capacity plan]
~~~

### Bước 1. Xác minh triệu chứng

- Xem tỷ lệ lỗi và latency từ **proxy/ingress**, không chỉ trên ứng dụng.
- Kiểm tra synthetic transaction và lỗi người dùng ở các vùng/tenant quan trọng.
- Xem số request đủ điều kiện để tránh một mẫu quá nhỏ.
- So sánh trước/sau release, config change, traffic burst hoặc DB failover.
- Nếu dữ liệu rỗng, kiểm tra monitoring pipeline và route trước khi suy “hết lỗi”.

### Bước 2. Khoanh vùng

Xác định lỗi có ở tất cả endpoints hay chỉ `/checkout`; ở tất cả Tomcat nodes hay một node; từ một vùng hay toàn cầu; với request có database hay cả static content.

Một node lỗi sau release có thể có WAR/JDK/config drift. Nếu chỉ API gọi DB lỗi mà static endpoints vẫn nhanh, nên xem DB pool/dependency trước khi tăng worker threads.

### Bước 3. Tìm nguồn bão hòa bằng nhiều metric

| Dấu hiệu đồng thời | Hướng điều tra | Hành động nên cân nhắc |
|---|---|---|
| Worker busy gần max, DB pool waiters thấp, CPU cao | CPU-bound code, GC, blocking locks | Profile/thread dump, giảm tải, thêm capacity khi có cơ sở |
| Worker busy cao, JDBC waiters cao, SQL latency tăng | DB pool bottleneck hoặc transaction giữ connection lâu | Giảm hold time, xử lý SQL/lock, kiểm tra DB capacity |
| Busy threads thấp, edge `502` cao | Không tới được backend, TLS/routing/health check | Kiểm tra LB, proxy logs, Connector listener |
| Errors tăng sau deploy, utilization bình thường | Regression/auth/config/dependency lỗi | Canary rollback hoặc fix nhanh, không chỉ thêm server |
| GC pause p99 tăng, heap sau GC không giảm | Memory pressure/leak hoặc allocation burst | Heap/GC analysis, giới hạn tải, rolling restart có đánh giá |
| DB timeout trong một số endpoints | SQL/locks, connection budget toàn cluster | Query plans, pg_stat_activity, pool metrics, transaction scope |
| Kết nối WebSocket giảm, HTTP SLO bình thường | Idle timeout, heartbeat, draining | WS-specific SLI và proxy/LB timeouts |

### Bước 4. Giảm thiểu và xác minh

Tùy sự cố, có thể rollback bản deploy vừa gây lỗi, rút node lỗi khỏi LB, tắt một feature gây tải, giới hạn admission/retry, giảm tác vụ batch cạnh tranh hoặc scale theo capacity đã biết. Đừng tự động restart tất cả node hoặc tăng pool vô hạn: việc đó có thể làm mất session, tạo reconnect storm hoặc ép DB vào tình trạng xấu hơn.

Sau mỗi thay đổi, xác minh **user-facing SLI**, không chỉ thấy CPU giảm. CPU giảm vì đã chặn toàn bộ request cũng không phải phục hồi dịch vụ.

## 15. Tình huống 1: Threads bận cao nhưng người dùng chưa ảnh hưởng

Một cụm ba Tomcat nodes chạy với Executor khoảng 200 workers mỗi node. Trong đợt lưu lượng tăng:

~~~text
Tomcat worker busy ratio: 88–94% (kéo dài 8 phút)
Checkout HTTP error ratio: 0.05%
Checkout latency p95: 450 ms (mục tiêu < 2 s)
JDBC pool acquire p99: 12 ms
Proxy HTTP 5xx: vẫn ở baseline
~~~

Đây là **cảnh báo áp lực capacity**, chưa phải sự cố người dùng theo ví dụ. Một page “CPU/thread >90%” ngay lúc này có thể gây nhiễu. Hướng thích hợp hơn:

1. Quan sát traffic peak, duration, trend và autoscaling headroom.
2. Kiểm tra khả năng vẫn đáp ứng SLO nếu một node bị mất (N-1).
3. Xác định burst cuối ngày có lặp lại hay không.
4. Mở ticket capacity nếu headroom nhỏ, chưa cần trực đêm khi không có dấu hiệu sắp mất SLO không thể tránh.

Nếu sau đó user-facing latency tăng và burn rate vượt threshold, page theo **triệu chứng**; busy ratio là bằng chứng hướng tới nút thắt.

## 16. Tình huống 2: Ảnh hưởng người dùng trong khi CPU thấp

Giả sử ứng dụng `orders` gửi request tới payment provider và nhiều lời gọi timeout:

~~~text
CPU process Tomcat: 22%
Tomcat worker busy: 160/200
DB pool active: 12/40
Payment HTTP timeout rate: tăng mạnh
Checkout success ratio: 91%
Checkout p95 latency: 9 s
~~~

CPU thấp không chứng minh Tomcat khỏe: nhiều worker có thể đang **chờ I/O**. Trong tình huống này:

- Page dựa trên checkout success/burn-rate và latency.
- Kiểm tra outbound HTTP client timeout, connection pool, circuit breaker và retry policy.
- Dùng distributed trace để thấy request nằm ở bước payment.
- Tạm giảm concurrency của dependency hoặc chuyển sang phương án nghiệp vụ an toàn nếu được phép.
- Đảm bảo retry không tạo thanh toán trùng; dùng idempotency key và transaction logic phù hợp.

Tăng `maxThreads` có thể làm nhiều request gọi payment provider đang lỗi hơn, gây retry storm. **Ảnh hưởng người dùng phải được đo trực tiếp, còn saturation metrics giúp không chữa sai chỗ.**

## 17. Tình huống 3: Saturation DB pool dẫn tới vi phạm SLO

Giả sử bốn Tomcat instances, mỗi instance có JNDI pool giới hạn 32 connections. Một release mới giữ connection qua HTTP call thay vì trả ngay sau SQL:

~~~text
Trước release: getConnection p99 8 ms, active 10–15 / 32
Sau release:   getConnection p99 2.3 s, active 32 / 32
Pool waiters:  tăng nhanh; borrow timeouts xuất hiện
Checkout 5xx:  tăng; p95 checkout vượt 8 s
~~~

Cần kiểm tra transaction hold time và thread stacks. Nếu nguyên nhân đúng là giữ connection qua network call, rollback hoặc sửa lifecycle có thể hiệu quả hơn tăng `maxTotal` lên 80 mỗi node (tổng 320), vốn có thể vượt ngân sách kết nối database.

Quy trình ứng cứu:

1. Tìm những endpoint có borrow latency/timeout tăng.
2. Kiểm tra active, idle, waiting theo từng instance và DB server connections/locks.
3. Đối chiếu commit release và thời gian bắt đầu sự cố.
4. Cô lập hoặc rollback có kiểm soát nếu release là nguyên nhân.
5. Xác minh acquire p99, SLO error ratio, latency phục hồi.
6. Bổ sung alert **pool timeout + user impact**, không page chỉ vì pool active cao trong thời gian ngắn.

## 18. Kiểm thử cảnh báo trước production

Một alert expression có vẻ hợp lý không đủ để chắc paging sẽ đúng. Cần thử những tình huống thực tế trong staging, replay dữ liệu hoặc rule unit test:

### 18.1. Kịch bản cần thử

| Kịch bản | Kỳ vọng |
|---|---|
| Normal traffic, latency và errors ổn | Không page |
| Traffic burst, busy threads cao 30 giây nhưng SLO tốt | Không page chỉ do saturation |
| Errors tăng 5–10 phút với đủ mẫu | Alert fast burn theo điều kiện đã thiết kế |
| Errors đã phục hồi nhưng cửa sổ 1h còn xấu | Cửa sổ ngắn làm alert tự hết khi phù hợp |
| Traffic rất thấp, một request lỗi | Không tạo báo động tỷ lệ giả; synthetic coverage nếu quan trọng |
| Toàn bộ traffic từ edge biến mất | External probe/traffic anomaly phát hiện, không nhầm 0 errors là khỏe |
| JMX exporter bị tắt | Có alert telemetry/target missing, không coi gauge thiếu là 0 |
| Tomcat restart, counter reset | `rate()` và rules không tạo spike sai |
| Một node lỗi, hai node khỏe | Dashboard thấy node lỗi; service SLI quyết định impact |
| DB pool hết, latency/error tăng | Page symptom và hiện chẩn đoán DB pool |
| Proxy `502` trước khi tới Tomcat | Edge SLI/synthetic phát hiện dù app metric không có |
| Alertmanager mất đường gửi notification | Có test end-to-end cho routing/escalation và dự phòng |
| Planned maintenance | Silence hợp lệ, hữu hạn, không che sự cố ngoài phạm vi |

### 18.2. Kiểm thử rule và đường gửi alert

Với Prometheus, có thể kiểm tra cú pháp/rules theo công cụ của hệ thống, ví dụ `promtool check rules` trong pipeline quản lý configuration đã được phê duyệt. Nhưng cú pháp đúng không bảo đảm semantics đúng: cần dùng test series hoặc dữ liệu lịch sử để xác nhận thời điểm firing/resolved, low traffic, missing data, vector matching và labels.

Đồng thời phải kiểm tra Alertmanager thực sự nhóm và định tuyến notification tới đúng người trực; alert chỉ có trong Prometheus UI nhưng không tới kênh cảnh báo vẫn là một lỗi vận hành.

### 18.3. Kiểm thử load và giới hạn an toàn

Muốn kiểm chứng saturation alert, dùng load test được giới hạn và phê duyệt trong staging/canary, không cố đẩy production đến OOM. Theo dõi:

- Throughput, concurrent requests, latency p95/p99, 5xx và pool waiters.
- Worker/connection/DB/GC utilization và queue/backpressure.
- Khả năng scale khi thêm node và trạng thái readiness.
- Ảnh hưởng khi một node bị drain hoặc mất kết nối.
- Thời gian alert kích hoạt và resolved sau khi giảm tải.
- Rủi ro retry storm và khả năng phục hồi của client.

Kết quả load test nên làm cơ sở hiệu chỉnh ngưỡng và capacity plan, không biến một con số thử nghiệm thành chính sách vĩnh viễn.

## 19. Thiết kế dashboard phục vụ người trực

Một dashboard có thể tổ chức thành các tầng theo thứ tự quyết định:

**Tầng 1 — Trải nghiệm người dùng**

- SLO good/bad ratio và burn rate (5m/1h, 30m/6h).
- Edge HTTP status, success ratio của luồng checkout/login.
- p50/p95/p99 và tỷ lệ request vượt deadline.
- Synthetic transaction theo vùng, RUM nếu có.
- Traffic để tránh diễn giải nhầm tỷ lệ lỗi trên mẫu nhỏ.

**Tầng 2 — Phạm vi sự cố**

- Traffic/error/latency theo route template, region, deployment và backend.
- Canary vs stable, tỷ lệ traffic thực nhận của mỗi node.
- Lỗi phía ingress trước khi tới Tomcat và lỗi do chính ứng dụng trả về.

**Tầng 3 — Saturation và dependency**

- Busy/max threads của đúng Executor, open connections và listen accept behavior.
- JVM CPU/throttling, GC, heap sau GC, OOM/restarts.
- JDBC active/max, waiters, acquisition latency, borrow timeouts.
- Database SQL latency, locks, connection count.
- Downstream HTTP timeout, retry, circuit breaker.

**Tầng 4 — Bằng chứng chi tiết**

- Links sang logs theo correlation ID và trace theo trace ID.
- Release/deployment events, config changes, autoscaling events.
- Runbook, on-call owner, ticket/incident và các ghi chú mitigation.

Đừng để dashboard chỉ có các gauges màu đỏ mà không có latency/errors/traffic. Một người mới trực cần trả lời nhanh “người dùng ảnh hưởng ở đâu?”, “có đúng vừa deploy không?” và “nút thắt hiện ở hop nào?”.

## 20. Checklist triển khai

### SLI, SLO và dữ liệu quan sát

- [ ] Đã xác định luồng người dùng quan trọng và tiêu chí good/bad events rõ ràng.
- [ ] Đã thống nhất SLO target, cửa sổ đánh giá, phạm vi endpoints và ownership.
- [ ] Đã phân biệt edge-level và app-level SLI, không trộn tử/mẫu số khác nguồn.
- [ ] 4xx, 5xx, timeout, `429` và lỗi nghiệp vụ HTTP 200 được phân loại theo contract.
- [ ] Histogram/timers có bucket phù hợp deadline, labels không chứa raw path/PII.
- [ ] Có synthetic/black-box coverage cho lỗi trước khi request đến Tomcat.

### Metric saturation

- [ ] JMX/Exporter được kiểm chứng theo **đúng Tomcat version, Connector/Executor** và tên series thực.
- [ ] Busy/max threads đo đúng shared Executor nếu có, không chỉ Connector mặc định.
- [ ] Không nhầm `acceptCount` với queue depth hoặc `activeSessions` với in-flight requests.
- [ ] Có metric JDBC active/idle/waiters/borrow latency, database và downstream.
- [ ] Theo dõi GC, CPU throttling, memory, open sockets và restart/OOM.
- [ ] Có ngưỡng saturation dựa trên baseline/load test và N-1 capacity khi phù hợp.

### Alerting và triage

- [ ] Page dựa trên SLO burn-rate/synthetic user impact, capacity warnings có mức ưu tiên riêng.
- [ ] Multi-window burn rate và điều kiện low traffic/missing data đã được kiểm thử.
- [ ] Alerts có service/team/environment, summary rõ và runbook/dashboard links.
- [ ] Grouping, inhibition và silence có giới hạn; không che những sự cố độc lập.
- [ ] Có alert cho monitoring pipeline mất dữ liệu, exporter down và traffic mất bất thường.
- [ ] Đã diễn tập ít nhất một case lỗi proxy, một case saturation JVM và một case DB pool.

### Vận hành sau rollout

- [ ] Đã thử alert firing/resolution, routing và escalation end-to-end.
- [ ] Dashboard phân biệt node canary/stable, version và thời điểm deploy.
- [ ] Có tiêu chí rollback hoặc giảm tải khi SLO xuống cấp sau release.
- [ ] Sau incident, điều chỉnh alert để giảm noise nhưng không xóa triệu chứng quan trọng.
- [ ] Metrics/logs/traces có retention, quyền truy cập và bảo vệ dữ liệu phù hợp.

## Kết luận

Trong Apache Tomcat, **cảnh báo theo bão hòa** cho biết hệ thống đang mất headroom ở worker threads, connections, JVM, JDBC pool hay dependency; **cảnh báo theo ảnh hưởng người dùng** cho biết dịch vụ đang không đáp ứng kỳ vọng về thành công và latency. Một chiến lược vận hành có hiệu quả phải kết hợp cả hai, nhưng không dùng saturation đơn lẻ làm thước đo sức khỏe.

Hãy lấy SLI/SLO và burn rate làm trung tâm cho những page liên quan trực tiếp tới trải nghiệm, dùng JMX và application metrics để định vị nút thắt, bổ sung synthetic monitoring để phát hiện lỗi trước khi tới Tomcat, đồng thời thiết kế alert routing có runbook và chống nhiễu. **CPU hay worker busy thấp không chứng minh người dùng khỏe; worker busy cao cũng không tự chứng minh người dùng bị ảnh hưởng.** Chỉ khi đo được cả triệu chứng, nguyên nhân và quá trình phục hồi, đội vận hành mới đưa ra hành động đúng và xác nhận một sự cố đã thực sự được khắc phục.

