# Lựa chọn giảm tải, mở rộng hoặc thu hẹp chức năng theo điểm nghẽn

Một chiến dịch bán hàng làm lưu lượng checkout tăng gấp ba. CPU của ứng dụng chỉ ở mức 55%, nhưng thời gian chờ connection pool tới database tăng nhanh, truy vấn giữ lock lâu và tỷ lệ thanh toán timeout vượt SLO. Đội trực tăng gấp đôi số application pods để “thêm công suất”; mỗi pod mở thêm connection, khiến database chạm giới hạn, lock contention tăng và goodput giảm sâu hơn. Sau đó, một nhóm khác tắt tính năng gợi ý sản phẩm và batch báo cáo, đồng thời giới hạn concurrency checkout theo sức chịu tải của DB. Dù một số yêu cầu phụ bị trì hoãn, giao dịch cốt lõi bắt đầu hoàn tất ổn định.

Đây là một quyết định vận hành quan trọng: **khi hệ thống quá tải, không phải lúc nào cũng nên mở rộng.** Cần tìm đúng điểm nghẽn rồi chọn giữa **mở rộng tài nguyên**, **giảm lượng tải đi vào**, **thu hẹp chức năng để bảo vệ luồng cốt lõi**, hoặc phối hợp nhiều cách theo thứ tự an toàn. Mở rộng sai tầng có thể khuếch đại cạnh tranh tài nguyên; giảm tải không có ưu tiên có thể từ chối nhầm khách hàng quan trọng; tắt tính năng thiếu kiểm soát có thể làm sai nghiệp vụ hoặc vi phạm hợp đồng sản phẩm.

Bài học thuộc chương **Sự cố hiệu năng** trong module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu là xây dựng năng lực điều tra bottleneck, phân cấp ảnh hưởng, tổ chức Incident Command, chọn và kiểm chứng mitigation, xác nhận phục hồi, truyền thông, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Sau bài học, bạn có thể:**

1. Phân biệt **tải đến, công suất hữu ích, saturation, bottleneck, headroom và overload**.
2. Xác định điểm nghẽn ở CPU, memory, DB, network, queue, lock, cache, thread pool hoặc dependency ngoài.
3. Quyết định khi nào **scale up/out**, khi nào **rate limit/admission control/load shed**, khi nào **degrade hoặc tạm tắt chức năng phụ**.
4. Thiết kế giới hạn concurrency, backpressure, bulkhead, priority và deadline để tránh một luồng làm sập toàn dịch vụ.
5. Điều phối quyết định theo **user impact, goodput, correctness, fairness, capacity và khả năng rollback**, không dựa vào một metric đơn lẻ.

## 1. Mục tiêu của ứng phó quá tải

Khi hệ thống thiếu công suất, mục tiêu không đơn giản là giữ mọi endpoint trả HTTP 200. Đội ứng phó phải giữ được **những kết quả quan trọng nhất** trong giới hạn tài nguyên và chính sách nghiệp vụ.

Một thứ tự mục tiêu thường hữu ích:

1. **Bảo vệ an toàn và tính đúng dữ liệu:** không charge trùng, mất đơn, ghi sai tồn kho, lộ dữ liệu hoặc phá vỡ invariant.
2. **Giữ luồng nghiệp vụ cốt lõi:** những thao tác có giá trị cao và deadline ngắn, ví dụ checkout hoặc xác nhận giao dịch.
3. **Giữ hệ thống có khả năng điều khiển:** giữ lại tài nguyên cho health/control plane, telemetry, admin/incident operations và đường rollback.
4. **Giảm tải phụ có thể khôi phục:** trì hoãn báo cáo, recommendation, batch, refresh không thiết yếu hoặc tác vụ có thể chạy lại.
5. **Phục vụ công bằng trong giới hạn:** không để một tenant, key hoặc client chiếm hết capacity nếu chính sách yêu cầu fairness.
6. **Khôi phục đầy đủ theo từng bước:** nới giới hạn và bật lại chức năng có kiểm chứng, tránh đợt quá tải thứ hai.

Thứ tự trên là **khung quyết định**, không phải policy severity áp dụng giống nhau cho mọi sản phẩm. Với một dịch vụ y tế, điều khiển công nghiệp hoặc thanh toán, các invariant và thứ tự ưu tiên phải do chủ sở hữu nghiệp vụ xác định trước.

## 2. Những khái niệm cần tách bạch

| Khái niệm | Ý nghĩa | Câu hỏi vận hành |
|---|---|---|
| **Offered load** | Nhu cầu được gửi tới một ranh giới hệ thống, gồm cả yêu cầu sau retry nếu đo tại hop đó. | Bao nhiêu nhu cầu mới thật, bao nhiêu attempts? |
| **Accepted load** | Công việc được hệ thống chấp nhận theo hợp đồng. | Có bao nhiêu requests bị admission control từ chối? |
| **Throughput** | Số công việc đi qua một ranh giới trong một đơn vị thời gian. | Đang đếm started, dequeued, response hay business completion? |
| **Goodput** | Kết quả hữu ích hoàn tất đúng nghiệp vụ, thường tính theo logical operations. | Bao nhiêu giao dịch thật sự thành công? |
| **Capacity** | Mức tải mà một cấu hình có thể xử lý trong điều kiện và SLO đã xác định. | Capacity của CPU, DB, vendor hay toàn user journey? |
| **Utilization** | Mức sử dụng một tài nguyên trong cửa sổ đo. | CPU 80% có phải điểm nghẽn? Có queue/wait và headroom không? |
| **Saturation** | Mức cạnh tranh/chờ khi tài nguyên không đáp ứng ngay nhu cầu. | Có run queue, pool pending, queue depth, lock wait? |
| **Bottleneck** | Thành phần giới hạn goodput hoặc latency của toàn đường đi. | Nếu tăng công suất ở đây, user outcome có cải thiện không? |
| **Headroom** | Phần capacity còn có thể dùng an toàn trước khi SLO/guard bị vi phạm. | Còn chịu được burst, failover hay một node mất không? |
| **Load shedding** | Chủ động từ chối/bỏ bớt công việc để bảo vệ phần còn lại. | Công việc nào bị từ chối, ai chịu tác động và có retry không? |
| **Graceful degradation** | Giảm chất lượng/tính năng không cốt lõi nhưng giữ hành trình quan trọng. | Tính năng nào có thể tạm giảm mà vẫn đúng hợp đồng? |
| **Scaling** | Thay đổi tài nguyên hoặc số instance để tăng khả năng xử lý. | Đúng tầng nào cần thêm capacity, mất bao lâu và giới hạn nào? |

**CPU cao không tự chứng minh CPU là bottleneck.** Một service có CPU 35% vẫn có thể không phục vụ được requests vì đang chờ DB lock hoặc connection pool. Ngược lại, CPU 90% ở một worker có thể bình thường nếu goodput và tail latency vẫn trong mục tiêu, không có queue tích tụ và còn đủ headroom cho burst.

## 3. Hiểu mối quan hệ giữa tải, công suất và độ trễ

Trong mô hình đơn giản, nếu tốc độ công việc đến là \(\lambda\), tốc độ hoàn tất hữu ích là \(\mu\):

\[
\frac{dB}{dt}\approx\lambda-\mu
\]

Trong đó \(B\) là backlog của cùng một tập công việc. Nếu \(\lambda>\mu\), backlog có xu hướng tăng. Nếu \(\mu>\lambda\), có thể xả backlog, nhưng phải xét retry, drop, expiry và những trạng thái chưa hoàn tất.

Với hệ thống ổn định, Little's Law:

\[
L=\lambda W
\]

Trong đó \(L\) là số công việc trung bình đang ở trong hệ thống, \(\lambda\) là throughput ổn định và \(W\) là thời gian trung bình ở trong hệ thống. Công thức giúp hiểu vì sao **latency tăng làm số công việc đồng thời tăng**, nhưng không phải dự báo chính xác khi hệ thống đang tích backlog hoặc liên tục bị admission/rejection.

### 3.1. Utilization gần trần làm tail latency nhạy hơn

Một worker pool có capacity danh nghĩa 1.000 jobs/s và nhận 900 jobs/s có utilization mô hình \(\rho=0,9\). Nếu arrival burst tăng lên 1.100/s, backlog sẽ tích lũy. Nhưng ngay cả trước khi vượt 1.000/s, biến động service time và lock contention có thể khiến p95/p99 tăng mạnh.

Không dùng một công thức queueing đơn giản để dự báo p99 nếu chưa biết **phân phối thời gian phục vụ, concurrency, arrival pattern, batching, dependency wait và scheduling**. Dùng load test và production evidence cho request mix tương ứng.

### 3.2. Capacity phải gắn với SLO

Không nói “DB chịu 5.000 QPS” nếu chưa nêu:

- Query mix, read/write ratio, transaction size, index/cache state.
- p95/p99 latency và error rate trong lúc đạt throughput đó.
- Lock contention, pool wait, CPU, IO, replication lag.
- Tải nền, batch, backup, failover và số connections.
- Điều kiện dữ liệu, vùng triển khai, node count và phiên bản.

**Capacity hữu ích** là mức tải có thể xử lý trong điều kiện SLO và correctness đã định, không phải con số RPS lớn nhất trước khi tiến trình chết.

## 4. Nhận diện bottleneck theo bằng chứng

| Dấu hiệu | Điểm nghẽn có thể | Bằng chứng cần kiểm tra | Sai lầm thường gặp |
|---|---|---|---|
| CPU quota throttling, run queue dài, per-core bão hòa, CPU profile có hotspot. | CPU/compute. | Throttled time, runnable wait, per-core utilization, flame graph, goodput/core. | Thêm pods khi một dependency mới là bottleneck. |
| RSS/cgroup memory gần limit, GC pause, allocation rate cao, OOM. | Memory/GC. | Heap vs native, GC pause, RSS, memory pressure, allocation profile. | Scale số pods khiến tổng memory pressure tăng. |
| Pool pending/acquire wait, DB lock wait/query duration tăng. | Database/connections/locks. | Query traces, active/pending connections, locks, DB CPU/IO/quota. | Tăng pool connections không xét DB max connections. |
| Worker queue/oldest age tăng, workers busy hoặc blocked. | Worker capacity hoặc dependency chậm. | Queue age, active/idle, task states, processing time, retry count. | Thêm workers khi chúng chỉ chờ DB. |
| Một Redis shard/partition/network interface cao hơn hẳn. | Hot shard/key hoặc network. | Per-node ops, key distribution, bytes, packet drops, latency. | Dựa vào CPU cluster trung bình. |
| Vendor trả 429/503, latency tăng, quota exhausted. | Dependency ngoài. | Provider rate limits, Retry-After, outbound concurrency, error classes. | Scale caller làm vendor quá tải hơn. |
| Event loop lag, thread pool starvation, rejected tasks. | Scheduling/threading/blocking. | Thread dumps, queue wait, blocked states, event loop lag. | Chỉ nhìn CPU tổng. |
| Disk latency/IOPS/queue tăng, fsync chậm. | Storage. | IO wait, queue depth, throughput, latency, filesystem health. | Thêm CPU/memory mà không giải quyết IO. |
| Packet loss, retransmits, connection resets, bandwidth saturation. | Network. | Per-interface bytes/drops, RTT, retransmit, DNS/TLS, route. | Retry dày hơn trên đường mạng đang mất gói. |
| Cache miss/fill/origin traffic tăng. | Cache policy/origin path. | Hit/miss theo tầng, origin fetch, eviction, stampede. | Flush cache hoặc tăng DB pool. |
| CPU và DB đều thấp nhưng latency cao. | Queueing ở proxy, lock, external dependency hoặc scheduling. | End-to-end traces, pending requests, network spans, wait states. | Tăng tất cả tài nguyên cùng lúc. |

### 4.1. Theo dõi cùng một logical operation

Một checkout có thể trải qua:

~~~text
Client → Gateway → Checkout worker → Inventory → Payment → Database → Response
~~~

Nếu chỉ xem CPU của Checkout, có thể bỏ qua 2 giây chờ Inventory. Dùng **trace/span theo từng hop**, correlation/logical operation reference có kiểm soát và business outcome cuối. Không đưa raw customer ID, payment token hay order ID vào metric labels cardinality cao.

### 4.2. Tách nguyên nhân đầu tiên khỏi triệu chứng lan truyền

Một DB query regression có thể tạo:

1. DB query time tăng.
2. Connection được giữ lâu, pool pending tăng.
3. Worker/thread chờ DB, queue age tăng.
4. Request timeout và retries tăng.
5. CPU app tăng do serialization/logging/retries; autoscaler thêm pods.
6. DB connections và lock contention tiếp tục tăng.

CPU, queue và retry đều đỏ nhưng **query regression/DB saturation** có thể là bottleneck ban đầu. Tìm timeline và trace trước khi chọn scale.

## 5. Ma trận quyết định: scale, shed hay degrade?

| Lựa chọn | Khi phù hợp | Không phù hợp khi | Thành công được đo bằng |
|---|---|---|---|
| **Scale up** (thêm CPU/memory/IO cho instance hoặc node) | Tài nguyên cục bộ thật sự thiếu, workload scale được theo tài nguyên đó. | Bottleneck là quota/lock/dependency, hoặc node đã ở giới hạn vật lý. | Goodput tăng, latency và errors đạt SLO, không gây nghẽn tầng kế. |
| **Scale out** (thêm instances/workers/replicas) | Workload song song, stateless/partitionable, dependency có headroom. | Một partition/DB/vendor là bottleneck, state không chia được, thêm replicas chỉ tăng contention. | Goodput tăng gần kỳ vọng, per-instance load giảm, dependency ổn. |
| **Load shedding/admission control** | Offered load vượt capacity; cần giữ luồng ưu tiên. | Không có policy fairness hoặc client retry vô hạn khiến từ chối tạo storm. | Core goodput ổn định; rejected demand được đo và có hành vi rõ. |
| **Graceful degradation/feature shedding** | Tính năng phụ tiêu tốn tài nguyên hoặc gọi dependency không thiết yếu. | Tắt tính năng làm sai kết quả cốt lõi, bảo mật hoặc hợp đồng. | Luồng cốt lõi phục hồi, feature state được công bố và kiểm thử. |
| **Backpressure/throttle** | Upstream có thể giảm tốc và giữ công việc trong deadline. | Queue phía trước không có capacity/TTL hoặc không thể kiểm soát producer. | Backlog không tăng mất kiểm soát, E2E và deadlines được giữ. |
| **Traffic routing/failover** | Một vùng/cluster/node hỏng, đích có capacity và dữ liệu nhất quán. | Đích cũng thiếu headroom hoặc chuyển vùng tạo split-brain. | Tải được phân phối đúng, không duplicate/lost state. |
| **Rollback** | Regression liên quan change cụ thể có bằng chứng và rollback an toàn. | Thay đổi schema/data không tương thích hoặc rollback gây thêm rủi ro. | Bottleneck giảm, correctness và dependency health phục hồi. |

Một incident có thể cần **nhiều lựa chọn cùng lúc**: giới hạn traffic không ưu tiên, scale worker stateless ở đúng tầng, tắt recommendation, giữ checkout với concurrency cap. Mỗi hành động cần owner, scope, phê duyệt, rollback và phép đo sau thay đổi.

## 6. Khi nào scale up?

Scale up là tăng năng lực của một instance/node hoặc thành phần cụ thể, ví dụ CPU, RAM, disk IOPS hoặc network capacity.

**Phù hợp khi:**

- CPU per-core/run queue hoặc memory pressure chứng minh resource cục bộ là giới hạn.
- Workload có thể tận dụng thêm tài nguyên trên cùng instance.
- Hệ thống hỗ trợ đổi size mà không gây downtime/risk không chấp nhận.
- Các tầng downstream có đủ capacity để nhận throughput cao hơn.

**Cần thận trọng khi:**

- Database đã bị lock/IO/quota giới hạn.
- Instance có single-threaded hot path; thêm core không tăng throughput.
- Tăng RAM chỉ làm cache lớn hơn nhưng memory pressure ở node/OS vẫn cao.
- Thay đổi instance cần restart và làm cache cold hoặc failover.
- Tài nguyên tăng làm chi phí vượt budget hoặc thay đổi license/quota.

### Ví dụ

Một image processing worker dùng 95% CPU, CPU throttling cao, queue age tăng; mỗi job độc lập, DB/vendor còn headroom. Scale up từ 4 lên 8 vCPU có thể tăng throughput. Cần đo **goodput per core, p95 job time, queue age, memory và downstream load** trước/sau.

Nếu CPU chỉ 35% và thread dump cho thấy 70% threads chờ connection DB, scale up worker CPU có thể không đem lại lợi ích.

## 7. Khi nào scale out?

Scale out thêm replicas, consumers hoặc partitions để xử lý song song. Hiệu quả phụ thuộc **khả năng phân chia công việc và bottleneck dùng chung**.

### Điều kiện cần xác minh

1. Workload có thể phân phối qua nhiều instances mà không vi phạm ordering hoặc consistency.
2. Load balancer/queue có phân phối đủ đều, không có hot key/partition làm một worker quá tải.
3. DB, cache, broker, vendor, network và connection limits có headroom.
4. Replica mới có thể trở thành ready đủ nhanh; warm-up không gây cache stampede.
5. Autoscaler/scale action không vượt giới hạn pool/concurrency.
6. Có cơ chế rollback hoặc scale down nếu dependency xấu đi.

### Hiệu suất không luôn tuyến tính

Nếu 10 workers xử lý 500 jobs/s, tăng lên 20 workers **không đảm bảo 1.000 jobs/s**. Một shared DB có thể chỉ phục vụ 600 jobs/s; lock contention và pool wait khiến throughput dừng ở đó. Trong một số trường hợp, tăng worker count còn làm goodput giảm.

### Tính giới hạn concurrency theo dependency

Giả sử DB có budget đã kiểm chứng **600 concurrent queries** cho service này, trong đó các service khác đang dùng 400. Nếu mỗi app pod có thể mở 100 connections và triển khai 10 pods, cấu hình tiềm năng tạo 1.000 connections từ app. Pod count tăng không đồng nghĩa DB capacity tăng. Cần có **global/service pool budget, per-pod cap, admission hoặc connection proxy** phù hợp.

## 8. Khi nào giảm tải vào hệ thống?

Load shedding là chủ động từ chối hoặc trì hoãn một phần công việc khi **nếu nhận tất cả, hệ thống sẽ không phục vụ được những phần quan trọng**.

### 8.1. Admission control ở đúng ranh giới

Có thể kiểm soát tại:

- Edge/API gateway: rate limit theo route, tenant, client hoặc token.
- Application: giới hạn concurrency trước khi nhận request đắt.
- Queue producer: không enqueue vượt capacity/deadline.
- Worker: giới hạn số tác vụ đang thực thi theo dependency.
- Dependency client: giới hạn outbound concurrency và retry budget.

**Từ chối càng sớm càng tiết kiệm tài nguyên**, nhưng phải ở nơi hiểu được quyền, fairness và hợp đồng. Nếu từ chối trước khi ghi nhận logical operation, cần quan sát riêng **rejected demand**; nếu đã nhận và cam kết xử lý async, không thể âm thầm drop công việc.

### 8.2. Rate limit và concurrency limit khác nhau

| Cơ chế | Giới hạn | Phù hợp với |
|---|---|---|
| **Rate limit** | Số requests trong một khoảng thời gian, ví dụ 100/s. | Ngăn burst/abuse, quota theo client/tenant. |
| **Concurrency limit** | Số requests/jobs đang in-flight, ví dụ tối đa 40. | Bảo vệ DB pool, thread pool hoặc vendor connections. |
| **Queue capacity limit** | Số công việc hoặc byte có thể chờ. | Ngăn backlog không giới hạn, bảo vệ memory và deadline. |
| **Token bucket** | Rate trung bình và burst allowance theo token. | Chấp nhận burst ngắn có kiểm soát. |
| **Leaky bucket/fixed pacing** | Phát công việc với tốc độ đều hơn. | Làm mượt traffic đến dependency. |

Một request ngắn 10 ms và một request nặng 5 giây không có cùng chi phí. **Rate limit chỉ theo RPS** có thể không đủ; cần weight/cost class, concurrency hoặc budget theo loại công việc.

### 8.3. Fairness và tenant isolation

Nếu một tenant tạo 80% tải và chiếm toàn bộ concurrency, khách hàng khác có thể bị starvation. Có thể áp:

- Per-tenant quotas và **global safety cap**.
- Weighted fair queuing hoặc round-robin theo nhóm ưu tiên.
- Giới hạn burst, concurrency và backlog riêng.
- Chính sách **aging** để job ưu tiên thấp không bị bỏ vô hạn.
- Cơ chế ưu tiên theo deadline/giá trị nghiệp vụ được product owner duyệt.

Không dùng raw tenant/user IDs làm metric labels vô hạn; dùng aggregate/controlled dimensions và logs có phân quyền khi cần điều tra.

## 9. Load shedding: từ chối có chủ đích và có thể giải thích

### 9.1. Những loại công việc có thể cân nhắc giảm

| Nhóm công việc | Ví dụ | Biện pháp có thể xem xét | Guard |
|---|---|---|---|
| **Tác vụ phụ không đồng bộ** | Analytics, event enrichment, email digest. | Trì hoãn, giảm concurrency, queue có giới hạn. | Retention, deadline, DLQ và backlog owner. |
| **Tính năng bổ trợ** | Recommendation, personalization, preview, related items. | Tắt tạm hoặc trả fallback đơn giản. | Không ảnh hưởng quyết định nghiệp vụ hoặc quyền. |
| **Request tốn kém, không thiết yếu** | Export lớn, báo cáo ad hoc, truy vấn scan. | Quota, từ chối có lý do, ưu tiên batch sau. | User notification, quota fairness, không drop dữ liệu đã cam kết. |
| **Traffic có thể retry** | Client retries, polling quá thường xuyên. | Giới hạn retries/polling, Retry-After, backoff. | Idempotency và trạng thái operation rõ. |
| **Workload không đáng tin** | Bot/abuse hoặc malformed requests. | WAF/rate limit/chặn theo policy. | Tránh false positives, giữ audit. |
| **Background refresh không khẩn cấp** | Cache warm, recompute, prefetch. | Giảm/tạm dừng theo origin budget. | Không để cache cold tạo burst sau khi bật lại. |

Không tự ý shed **giao dịch đã nhận, dữ liệu cần đối soát, security/audit logs hoặc tác vụ có nghĩa vụ pháp lý**. Nếu cần trì hoãn, phải có trạng thái, deadline, owner và thông báo đúng.

### 9.2. Shed theo lớp ưu tiên

Một mô hình minh họa:

| Mức | Mục tiêu | Khi overload |
|---|---|---|
| **P0 — Control/safety** | Health, control plane, security, rollback, telemetry thiết yếu. | Giữ capacity dự trữ; tránh làm mất khả năng điều khiển. |
| **P1 — Core transactions** | Đăng nhập cần thiết, checkout, payment status, giao dịch cốt lõi. | Giữ trong giới hạn an toàn; concurrency cap theo downstream. |
| **P2 — User-facing secondary** | Search facets, recommendations, related items, preview. | Degrade/fallback, giới hạn hoặc trì hoãn. |
| **P3 — Background/optional** | Analytics, batch, prewarm không thiết yếu, exports. | Pause/queue có giới hạn, phục hồi sau. |

Đây là **ví dụ phân lớp**, không phải severity/priority policy mặc định. Một luồng security audit hoặc đối soát có thể cần mức cao hơn P2/P3. Chủ sở hữu nghiệp vụ phải xác định thứ tự và deadline.

### 9.3. Trả kết quả từ chối đúng semantics

Nếu request bị từ chối trước khi chấp nhận:

- Dùng status/response phù hợp với API contract, ví dụ **429** cho quota/rate limit hoặc **503** khi service tạm không thể nhận.
- Gửi Retry-After khi có thể đưa ra thời điểm hợp lệ; client vẫn phải có jitter/deadline.
- Nêu error code máy đọc được và correlation/reference phù hợp.
- Không khuyến khích retry ngay hoặc retry vô hạn.
- Đếm rejected logical demand riêng khỏi server errors và business failures.

Nếu request đã được **202 Accepted** và cam kết xử lý nền, hệ thống phải giữ trạng thái hoặc có cơ chế thông báo final outcome. Không được âm thầm xóa queue job rồi coi admission control là thành công.

## 10. Graceful degradation: giữ hành trình chính, giảm chất lượng phụ

Graceful degradation là thiết kế để một dịch vụ vẫn thực hiện được **một phần chức năng hữu ích** khi dependency hoặc tài nguyên suy giảm.

### Ví dụ

| Khi quá tải | Chức năng có thể giảm | Hành trình vẫn phải đúng |
|---|---|---|
| Recommendation service chậm. | Ẩn “sản phẩm tương tự”, trả danh sách mặc định hoặc bỏ block. | Giá, tồn kho và nút checkout lấy nguồn hợp lệ. |
| Search facets tốn DB. | Tạm bỏ bộ lọc nâng cao, giới hạn số facet. | Search cơ bản và quyền truy cập vẫn đúng. |
| Analytics pipeline backlog. | Tạm trì hoãn enrichment/report. | Event giao dịch bắt buộc vẫn được ghi theo policy. |
| Image transform service lỗi. | Dùng ảnh gốc/resized asset đã cache. | Không lộ private asset hoặc bỏ kiểm tra quyền. |
| Profile personalization chậm. | Dùng layout mặc định. | Không trộn dữ liệu người dùng/tenant khác. |
| Export/report scan nặng. | Queue, quota hoặc tạm từ chối export mới. | Export đã nhận có trạng thái và không mất dữ liệu. |
| External review/rating API chậm. | Bỏ phần rating hoặc hiển thị dữ liệu gần nhất nếu được phép. | Không tự bịa rating hoặc hiển thị sai nguồn. |

### 10.1. Feature flag cho chế độ degradation

Một feature flag hữu ích cần:

- **Tên và scope rõ:** route, tenant, region, feature và lý do bật.
- **Owner và người phê duyệt:** ai được bật/tắt trong incident.
- **Default an toàn:** hành vi khi flag service không truy cập được.
- **Thời hạn/expiry:** tránh quên chế độ giảm chức năng sau sự cố.
- **Telemetry:** enabled/disabled, fallback count, user impact và dependency load.
- **Rollback/restore:** điều kiện bật lại và người xác nhận.

Không tạo hàng chục flags độc lập khiến các tổ hợp trạng thái không được kiểm thử. Nên có **degradation mode có version**, xác định rõ các feature phụ được tắt theo một profile đã thử nghiệm.

### 10.2. Không degrade thành dữ liệu sai

Ví dụ, khi Inventory service chậm, trả “còn hàng” mặc định để giữ checkout có thể tạo oversell. Một fallback an toàn hơn có thể là **không xác nhận tồn kho và yêu cầu thử lại sau**, hoặc giới hạn giao dịch theo một cơ chế reserve có thẩm quyền. Graceful degradation phải giữ invariant, kể cả khi một số users nhận trạng thái tạm thời hoặc phải chờ.

## 11. Concurrency limit và bulkhead

Một bulkhead cô lập tài nguyên cho các luồng/tenant/dependencies, để một nhóm bị nghẽn không chiếm toàn bộ threads, connections hoặc memory.

### 11.1. Ví dụ phân vùng concurrency

Giả sử một service có 100 worker slots:

| Workload | Budget minh họa | Mục tiêu |
|---|---:|---|
| Checkout core | 50 | Bảo vệ giao dịch cốt lõi. |
| Product/search reads | 25 | Phục vụ đọc với quota riêng. |
| Recommendation | 10 | Có thể degrade khi chậm. |
| Background jobs | 10 | Tránh batch chiếm hết tài nguyên. |
| Control/operations reserve | 5 | Giữ khả năng health/incident operations. |

Các con số chỉ minh họa. Cần tính **service time, dependency pool, CPU/memory, fairness và burst**. Không cộng riêng mỗi service 100 slots rồi quên rằng chúng cùng chia sẻ một DB có budget 60 connections.

### 11.2. Concurrency limit nên theo dependency

Một request checkout có thể cần:

- Một connection DB trong thời gian transaction.
- Một outbound payment request.
- Một inventory call.
- Một hoặc nhiều cache lookups.

Giới hạn tổng worker concurrency không đủ nếu **payment concurrency** là bottleneck. Có thể cần **semaphore/connection budget riêng theo dependency**, nhưng tránh deadlocks khi một request giữ semaphore A rồi chờ B trong khi request khác giữ B chờ A. Quy định thứ tự acquire, timeout, release và cancellation.

### 11.3. Circuit breaker và bulkhead khác nhau

| Cơ chế | Chặn điều gì? | Ví dụ |
|---|---|---|
| **Bulkhead** | Một nhóm công việc chiếm tài nguyên của nhóm khác. | Recommendation chỉ dùng 10 worker slots. |
| **Concurrency limiter** | Tổng số tác vụ in-flight tới một dependency. | Payment client tối đa 40 calls đồng thời. |
| **Circuit breaker** | Tiếp tục gọi một dependency đang lỗi/không khả dụng. | Mở breaker khi error/latency đạt policy. |
| **Rate limiter** | Tốc độ requests đến một ranh giới. | 300 calls/s theo quota vendor. |
| **Queue bound** | Số công việc chờ hoặc byte. | Không nhận thêm jobs khi queue đã đầy. |

Các cơ chế bổ trợ nhau. Circuit breaker có thể fail fast nhưng không tự bảo đảm fairness; bulkhead không tự giảm RPS; rate limiter không giới hạn số request đang chờ lâu nếu service time tăng.

## 12. Backpressure: để upstream biết downstream đang không theo kịp

Backpressure là cách downstream **báo hoặc ép tốc độ đầu vào giảm** khi không thể xử lý thêm an toàn.

### 12.1. Một luồng có backpressure

~~~mermaid
flowchart LR
    P["Producer / API"] --> A["Admission + bounded queue"]
    A --> W["Workers với concurrency limit"]
    W --> D["Dependency"]
    D -->|"Headroom đủ"| W
    W -->|"Wait/queue đầy"| A
    A -->|"Slow down / 429 / 503 / defer"| P
~~~

Nếu producer không tôn trọng tín hiệu và retry ngay, backpressure trở thành **retry storm**. Contract cần nêu:

- Status/error code hoặc tín hiệu flow control.
- Retry-After/backoff và total deadline.
- Queue max size/age/retention và trạng thái khi full.
- Client cancellation và hành vi khi người dùng bỏ cuộc.
- Công việc nào đã được nhận, công việc nào bị từ chối.

### 12.2. Queue không phải capacity vô hạn

Queue hấp thụ burst ngắn, không sửa được tình trạng \(\lambda>\mu\) kéo dài. Nếu công việc đến 1.000/s và workers hoàn tất 700/s, backlog tăng 300/s. Với queue 100.000 jobs, sau khoảng 333 giây có thể đạt giới hạn trong mô hình đơn giản. Phải tính **deadline, oldest age, byte size và công việc ưu tiên**.

### 12.3. Khi queue đầy

Có thể:

- **Reject trước enqueue** và trả trạng thái đúng contract.
- **Pause producer** nếu có flow control thật.
- Giữ capacity cho priority class được phê duyệt.
- Chuyển sang **durable store** chỉ khi đã chứng minh khả năng, retention và consistency.
- Dừng nhận batch không thiết yếu.

Không drop jobs đã accepted, thanh toán hoặc security/audit events một cách âm thầm.

## 13. Autoscaling: nhanh hơn không đồng nghĩa an toàn hơn

Autoscaler thường dựa trên CPU, memory, queue depth, concurrency hoặc custom metrics. Nếu metric không phản ánh bottleneck, autoscaling có thể **phản ứng sai**.

### 13.1. Những bẫy thường gặp

| Tình huống | Autoscaler có thể làm gì | Hậu quả |
|---|---|---|
| DB đang quá tải, app CPU thấp. | Không scale vì CPU thấp hoặc scale do queue. | Thêm pods có thể tạo thêm DB connections. |
| Queue depth tăng do DB chậm. | Scale workers lên mạnh. | Nhiều workers cùng chờ DB, contention tăng. |
| Cache L1 cold trên pods mới. | Scale out nhanh. | Nhiều misses xuống L2/origin, warm-up stampede. |
| Vendor rate limit. | Scale callers vì latency/queue cao. | Outbound calls và 429 tăng. |
| Startup/cold start chậm. | Thêm replicas sau khi spike đã qua. | Capacity đến muộn, tốn tài nguyên, rồi scale down/up dao động. |
| Retry storm làm request rate cao. | Scale theo RPS. | Mở rộng attempts thay vì nhu cầu logic. |
| Một hot partition. | Thêm consumers. | Parallelism không tăng, consumers mới idle. |

### 13.2. Autoscaling theo tín hiệu phù hợp

Có thể dùng **queue age, logical goodput, in-flight concurrency và saturation của tài nguyên thật** để hỗ trợ quyết định, nhưng phải có dependency guard. Ví dụ:

- Scale workers nếu queue age tăng **và** DB/vendor còn headroom.
- Không scale outbound payment concurrency vượt quota.
- Giới hạn max replicas theo **connection budget**.
- Scale warm-up theo tốc độ giới hạn, không prefetch toàn bộ keyspace.
- Đặt cooldown/hysteresis để tránh scale up/down liên tục.

Autoscaler là **cơ chế thực thi policy**, không thay người vận hành xác định bottleneck và business priority.

### 13.3. Scale down cũng là quyết định rủi ro

Scale down quá sớm sau khi backlog giảm có thể làm queue tăng lại; mất pod có thể khiến L1 cache lạnh, consumer rebalance hoặc session mất. Cần:

- Hạ từng bước theo metrics, không giảm đồng loạt.
- Đợi queue age, goodput, resource headroom ổn định.
- Kiểm tra cache warm-up và consumer reassignment.
- Duy trì reserve cho burst/traffic failover.
- Có điều kiện rollback scale down nếu latency/backlog xấu.

## 14. Thứ tự quyết định theo loại bottleneck

| Bottleneck đã có bằng chứng | Hướng ưu tiên | Điều cần tránh |
|---|---|---|
| **CPU compute thật** | Profile hotspot, scale CPU/replicas nếu song song, tắt tính toán phụ. | Scale nếu CPU chỉ tăng do retries/serialization. |
| **Memory/GC** | Giảm allocation/cache footprint, fix leak, giới hạn concurrency, tăng memory đúng nơi. | Thêm pods mà không tính tổng memory/GC overhead. |
| **DB connection/locks/IO** | Giảm query cost, giảm concurrency/retry, ưu tiên transactions, rollback regression. | Tăng app replicas/pool connections vô điều kiện. |
| **Vendor quota** | Rate/concurrency cap, circuit breaker, queue có deadline, degrade phụ thuộc không thiết yếu. | Gửi nhiều calls hơn hoặc failover chưa có quota. |
| **Queue worker compute** | Scale workers nếu dependency headroom, phân vùng workload, giảm batch phụ. | Scale worker khi chúng blocked trên DB. |
| **Hot partition/key** | Xử lý skew, cache/locality, partition design phù hợp, limit hot class. | Thêm consumers không tăng partition parallelism. |
| **Network bandwidth/packet loss** | Giảm payload/chatter, điều phối traffic, sửa đường mạng, kiểm soát retry. | Retry dày và scale caller. |
| **Cache miss/stampede** | Coalescing, TTL jitter, refresh budget, targeted warm-up, origin concurrency. | Flush cache hoặc tăng DB pool. |
| **Disk/IOPS** | Giảm write amplification, batch/queue, scale storage đúng capacity, kiểm tra durability. | Tăng CPU khi IO wait là bottleneck. |
| **Thread/event-loop starvation** | Tìm blocking calls/locks, tách pool, giới hạn in-flight. | Chỉ tăng CPU hoặc threads làm queue dài thêm. |

Nếu có **nhiều bottlenecks cùng lúc**, ưu tiên xử lý bottleneck **đang giới hạn goodput và có thể tạo cascading failure**. Một biện pháp giảm tải có thể cần đi trước mở rộng để tạo khoảng an toàn.

## 15. Đo hiệu quả mitigation: không chỉ nhìn CPU hay số replicas

Một hành động chỉ được coi là có ích khi **kết quả nghiệp vụ và giới hạn tài nguyên cải thiện đồng thời**. Dashboard before/after nên có:

| Lớp | Số liệu trước/sau | Câu hỏi |
|---|---|---|
| **Nhu cầu** | New logical operations/s, offered requests, retries/attempts. | Nhu cầu tăng hay traffic bị nhân lên? |
| **Admission** | Accepted, rejected, throttled, deferred theo route/tenant/priority. | Bao nhiêu nhu cầu bị từ chối hoặc trì hoãn? |
| **Goodput** | Logical operations hoàn tất thành công/đúng hạn. | Người dùng có nhận được kết quả hữu ích? |
| **Latency** | E2E p50/p95/p99, queue wait, processing time, dependency latency. | Tải đã bớt chờ hay chỉ trả lỗi nhanh? |
| **Saturation** | CPU throttling, memory/GC, pool pending, locks, queue age, network. | Điểm nghẽn thực sự đã giảm? |
| **Dependency headroom** | DB/vendor/cache quota, connections, replication lag. | Mitigation có chuyển bottleneck sang nơi khác? |
| **Correctness** | Duplicate/missing, pending/unknown, reconciliation, data freshness. | Kết quả vẫn đúng? |
| **Fairness** | Theo tenant, vùng, priority và client class. | Một nhóm có bị hy sinh ngoài policy? |
| **Stability** | Autoscaling events, restart/rebalance, retry, backlog slope. | Có nguy cơ dao động hoặc quá tải lần hai? |

### 15.1. Tính goodput đúng ranh giới

Giả sử một endpoint trả 202 khi enqueue công việc. **HTTP 202/s không phải business goodput**. Nếu 1.000 jobs/s được chấp nhận nhưng chỉ 600 jobs/s hoàn tất đúng nghiệp vụ, backlog vẫn tăng 400 jobs/s nếu các trạng thái khác không làm thay đổi ranh giới.

Khi so sánh trước/sau load shedding, tách:

- **Accepted logical operations**.
- **Rejected-before-acceptance demand**.
- **Accepted but pending/deferred**.
- **Final successful outcomes**.
- **Final failures, expiries và cancellations**.

Đối với tỷ lệ đúng hạn, dùng cohort theo accepted_at và theo dõi đến deadline/outcome; không chia completions trong một cửa sổ cho requests mới cùng cửa sổ nếu đang xả backlog.

### 15.2. Không tạo số liệu “cải thiện” bằng cách đổi mẫu số

Sau khi bật rate limit, latency của những requests **được nhận** có thể giảm mạnh vì các requests khó bị từ chối trước. Điều đó có thể là mitigation tốt nếu policy cho phép, nhưng báo cáo phải có **rejected demand, cohort coverage và user impact**. Không công bố “latency giảm 80%” như thể mọi khách hàng đều khỏe.

## 16. Incident Command: quyết định theo một mục tiêu và nhiều workstreams

Quá tải thường kéo theo nhiều nhóm: application, DB, platform, queue, vendor, product và customer support. Một Incident Commander cần duy trì **một mục tiêu giảm tác động**, tránh mỗi nhóm scale hoặc tắt chức năng theo mục tiêu riêng.

### 16.1. Vai trò

| Vai trò | Đầu ra cần có |
|---|---|
| **Incident Commander (IC)** | Impact statement, severity, mục tiêu ưu tiên, phê duyệt/ủy quyền, state, next update và recovery decision. |
| **Technical Lead** | Sơ đồ request path, bottleneck evidence, giả thuyết/độ chắc chắn, thứ tự mitigation và kết quả đo. |
| **Application owner** | Request concurrency, worker/thread state, feature flags, retries, rollback và logical outcomes. |
| **Database/dependency SME** | Query/locks/IO/pool/quota, capacity budget và điều kiện nhận thêm tải. |
| **Platform/SRE** | Autoscaling, node/cluster/network, resource limits, deployment và observability. |
| **Queue/async owner** | Backlog/oldest age, producer flow control, worker capacity, DLQ và deadline. |
| **Product/business owner** | Thứ tự ưu tiên, tính năng được degrade, mức từ chối chấp nhận và customer impact. |
| **Data/security owner** | Invariants, freshness, access control, reconciliation và rủi ro dữ liệu. |
| **Communications Lead** | Thông điệp đúng phạm vi, workaround, cách retry an toàn và thời điểm cập nhật. |
| **Scribe** | Timeline, metrics, quyết định, người duyệt, actor, kết quả, điều chưa biết và handoff. |

### 16.2. Khi nào declare?

Không cần đợi biết chính xác bottleneck mới declare nếu:

- Luồng giao dịch cốt lõi không hoàn tất hoặc vượt deadline đáng kể.
- Overload có nguy cơ lan sang database, cache, broker hoặc dependency dùng chung.
- Từ chối tải ảnh hưởng nhiều người dùng/tenant hoặc một nhóm business critical.
- Có nguy cơ dữ liệu sai, duplicate/missing hoặc mất khả năng điều khiển/rollback.

Severity theo **impact policy của tổ chức**; CPU 95% tự nó không quyết định severity. Một CPU thấp nhưng payment không thể xác minh trạng thái có thể cần ứng phó nghiêm trọng hơn.

### 16.3. Nhịp điều phối

Mỗi vòng cập nhật nên trả lời:

1. **Impact:** người dùng/luồng nào bị ảnh hưởng, phạm vi có mở rộng?
2. **Evidence:** bottleneck nào được xác minh, dữ liệu nào còn thiếu?
3. **Decision:** hành động tiếp theo, mục tiêu và rủi ro?
4. **Ownership:** ai thực hiện, ai duyệt, ai kiểm tra?
5. **Guard:** số liệu nào khiến tiếp tục, dừng hoặc rollback?
6. **Next update:** thời điểm và kênh cập nhật.

Không để nhiều nhóm thay đổi **replica count, pool size, retry, feature flag và rate limit** cùng lúc mà không ghi timeline. Nếu thay đổi chồng nhau, khó biết hành động nào cải thiện hoặc làm xấu.

## 17. Mẫu decision card cho scale, shed và degrade

~~~yaml
incident_id: INC-LOAD-184
state: RESPONDING
severity: SEV2
impact: 'Checkout chậm, DB pool pending và deadline misses tăng ở vùng A'
incident_commander: 'IC ca trực'
technical_lead: 'Checkout Technical Lead'
bottleneck:
  component: primary_database
  confidence: high
  evidence:
    - 'Query latency và lock wait tăng sau rollout'
    - 'DB pool pending cao; app CPU còn headroom'
    - 'Thêm app pods làm DB connections tăng nhưng goodput không tăng'
decision:
  objective: 'Giữ checkout đúng nghiệp vụ trong DB capacity an toàn'
  scale:
    action: 'Không scale checkout replicas thêm trong lúc DB saturation'
  shed:
    action: 'Tạm pause batch report và giới hạn non-critical export'
  degrade:
    action: 'Tắt recommendation và related-item aggregation'
  protect:
    action: 'Đặt checkout concurrency cap theo DB budget'
owners:
  scale_and_platform: 'Platform on-call'
  db_guard: 'DB SME'
  feature_flags: 'Product service owner'
  business_approval: 'Product incident delegate'
risks:
  - 'Batch/report backlog cần owner và deadline'
  - 'Recommendation fallback phải giữ privacy và không bịa dữ liệu'
  - 'Không drop checkout đã được accepted'
rollback:
  condition: 'DB pool wait/lock/latency xấu hơn hoặc checkout goodput giảm ngoài guard'
verify:
  - 'Checkout logical success và on-time ratio tăng'
  - 'DB pool pending, lock wait và query p95 giảm'
  - 'Batch queue age có kế hoạch drain'
  - 'Rejected demand và feature-disabled cohort được đo'
next_review_at: '2026-12-01T09:25:00+07:00'
~~~

Đây là **mẫu ghi quyết định**, không phải cấu hình triển khai. Giá trị concurrency cap phải đến từ DB SME/capacity evidence; không lấy con số ví dụ để áp thẳng vào production. Action card cần lưu **timestamp, actor, approver, before/after metrics và kết quả**.

## 18. Cây quyết định lựa chọn hành động

~~~mermaid
flowchart TD
    A["SLO / goodput suy giảm hoặc backlog tăng"] --> B["Xác nhận impact + trace từng hop"]
    B --> C{"Bottleneck đã được xác minh?"}
    C -->|"Chưa"| D["Thu thập evidence; giới hạn tải nguy hiểm nếu cần"]
    C -->|"Rồi"| E{"Tài nguyên nghẽn có thể mở rộng an toàn?"}
    E -->|"Có"| F{"Dependency và state có headroom/parallelism?"}
    F -->|"Có"| G["Scale đúng tầng, canary và đo goodput"]
    F -->|"Không"| H["Không scale caller; giảm concurrency / tìm bottleneck kế"]
    E -->|"Không"| I{"Có chức năng phụ/traffic không thiết yếu?"}
    I -->|"Có"| J["Degrade feature / pause batch / shed có ưu tiên"]
    I -->|"Không"| K["Admission control, backpressure, bảo vệ core flow"]
    D --> L["Action owner + approver + rollback + recovery guard"]
    G --> L
    H --> L
    J --> L
    K --> L
    L --> M["Đo user outcome + saturation + correctness"]
    M --> N{"Đạt guard và ổn định?"}
    N -->|"Không"| O["Điều chỉnh/rollback, tiếp tục RESPONDING"]
    N -->|"Có"| P["MONITORING → RESOLVED theo evidence"]
~~~

### Quy tắc khi chưa xác định bottleneck

Nếu tác động đã nghiêm trọng nhưng chưa đủ bằng chứng, có thể dùng **biện pháp containment có rủi ro thấp và đảo ngược được**: ngừng rollout mới, pause batch không thiết yếu đã được phê duyệt, giảm retry vô ích, giữ concurrency hiện tại, bảo vệ control plane và bắt đầu đo. Tránh thay đồng thời nhiều tham số lớn như **pool size, replica count, timeout và cache policy** khi chưa biết chúng tác động tới tầng nào.

## 19. PromQL minh họa để so tải, goodput và saturation

Các tên metric dưới đây là **giả định minh họa**. Cần xác minh schema/đơn vị thực tế trước khi dùng trong alert hoặc incident dashboard.

### 19.1. Logical demand và business goodput

~~~promql
# Logical operations mới được chấp nhận mỗi giây:
sum by (service, region, operation_type) (
  rate(logical_operations_accepted_total[5m])
)

# Logical operations hoàn tất thành công:
sum by (service, region, operation_type) (
  rate(logical_operations_final_total{outcome="success"}[5m])
)

# Nhu cầu bị từ chối trước khi chấp nhận:
sum by (service, region, operation_type, reason) (
  rate(logical_operations_rejected_total[5m])
)

# Retry attempts tại dependency:
sum by (service, dependency, region) (
  rate(dependency_attempts_total{attempt_kind="retry"}[5m])
)
~~~

Không gộp logical_operations_accepted_total với HTTP requests hoặc attempts nếu một logical operation có nhiều hops. Rejected counter phải được định nghĩa **trước/sau admission boundary**. Goodput là outcome cuối, không phải số worker bắt đầu xử lý.

### 19.2. Queue, pool và CPU

~~~promql
# Queue age lớn nhất theo workload:
max by (service, queue, priority) (
  queue_oldest_pending_age_seconds
)

# Pool connections đang pending:
sum by (service, dependency) (
  connection_pool_pending_acquires
)

# CPU throttling ratio nếu counter được instrument tương ứng:
sum by (pod) (
  rate(container_cpu_cfs_throttled_periods_total[5m])
)
/
clamp_min(
  sum by (pod) (
    rate(container_cpu_cfs_periods_total[5m])
  ),
  0.000001
)

# Worker tasks đang active theo dependency:
sum by (service, dependency, priority) (
  worker_tasks_in_flight
)
~~~

Metric CPU throttling trên là **tỷ lệ periods bị throttle**, không phải phần trăm CPU utilization; không diễn giải hai đại lượng như nhau. queue_oldest_pending_age_seconds là gauge; không dùng rate() như counter. Nếu không có samples, cần hiển thị no-data và kiểm tra exporter/traffic.

### 19.3. Latency theo outcome và rejection

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, operation_type, outcome) (
    rate(logical_operation_duration_seconds_bucket[5m])
  )
)

sum by (service, region, reason) (
  rate(admission_rejections_total[5m])
)
~~~

Histogram logical operation chỉ cập nhật khi final outcome xảy ra có thể bỏ qua pending chưa hoàn tất. Bổ sung **deadline misses, pending age và cohort outcomes**; đừng coi thiếu mẫu là latency tốt. Khi so p95, giữ cùng bucket schema và không lấy trung bình p95 giữa pods.

## 20. Tình huống xuyên suốt: checkout quá tải vì database là điểm nghẽn

**Bối cảnh giả định:** Một flash sale làm nhu cầu checkout tăng. DB chính có công suất an toàn đã được kiểm thử khoảng **1.200 transaction operations/s** cho workload mix hiện tại. Một số batch/report và recommendation queries cùng dùng DB. Sau rollout query mới, thời gian giữ transaction tăng. Đội trực ban đầu tăng application pods, làm connections và lock contention tăng thêm.

### 20.1. Phân bố tải ban đầu

| Workload DB | Mức tiêu thụ minh họa | Mục tiêu |
|---|---:|---|
| **Checkout core** | 840 tx/s | Giao dịch cốt lõi, cần giữ đúng nghiệp vụ. |
| **Recommendation/related items** | 300 tx/s | Có thể tắt hoặc fallback theo product policy. |
| **Batch/reporting** | 250 tx/s | Có thể trì hoãn nếu có owner/deadline. |
| **Retry/duplicate query overhead** | 150 tx/s | Cần giảm retries không hữu ích. |
| **Tổng** | **1.540 tx/s** | Vượt capacity an toàn 1.200 tx/s. |

Đây là **phép tính workload minh họa**; các nhóm phải đo trên cùng DB boundary, không giả định mỗi HTTP request đúng một transaction. Nhu cầu checkout cốt lõi là 840 tx/s, các workload khác và retry làm tổng vượt giới hạn.

### 20.2. Vì sao scale app làm tình hình xấu hơn?

- Số pods tăng gấp đôi.
- Mỗi pod có pool riêng, tổng số connections tiềm năng tăng.
- DB đã gần giới hạn; thêm concurrent transactions làm lock wait và context switching tăng.
- Query mới giữ connection lâu hơn, nên **pool pending tăng**.
- Request timeout/retry làm phát sinh thêm query attempts.
- CPU app không phải giới hạn đầu tiên; thêm app capacity chỉ tạo **offered load cao hơn** cho DB.

### 20.3. Chiến lược mitigation

| Hành động | Tải dự kiến được giảm | Guard |
|---|---:|---|
| Pause batch/reporting có owner | ~250 tx/s | Ghi batch backlog và deadline; không drop. |
| Degrade recommendation/related-item query | ~300 tx/s | Product owner duyệt; fallback không dùng dữ liệu sai. |
| Giảm retry query không hữu ích | ~120 tx/s | Giữ retry hợp lệ, idempotency và trạng thái giao dịch. |
| Giới hạn checkout concurrency theo DB budget | Không quy đổi thẳng thành tx/s | Không nhận quá khả năng; không drop checkout đã accepted. |
| Rollback query regression nếu evidence xác nhận | Giảm thời gian giữ transaction | Kiểm tra schema/data compatibility và goodput. |

Sau khi pause batch, degrade recommendation và giảm retry overhead, tải DB ước lượng còn:

\[
840 + 30 = 870\;\text{tx/s}
\]

Trong giả định retry overhead giảm từ 150 xuống 30 tx/s, còn khoảng **330 tx/s headroom** so với capacity an toàn 1.200 tx/s. Đây là mô hình để định hướng, không phải bảo đảm DB sẽ đạt đúng 870 tx/s sau mitigation; query mix, lock, cache, write amplification và traffic có thể đổi.

**Chỉ scale thêm app workers sau khi** DB headroom và pool/lock/latency được xác minh, đồng thời nhu cầu core thực sự bị giới hạn ở worker capacity. Nếu bottleneck vẫn ở DB, giữ hoặc giảm concurrency an toàn.

### 20.4. Timeline điều phối

| Mốc (UTC+07:00) | Quan sát/quyết định | Bằng chứng và trạng thái |
|---|---|---|
| **08:55** | Baseline: DB ổn định, checkout đạt SLO, batch/report chạy bình thường. | Baseline query/lock/pool, goodput và autoscaling. |
| **09:00** | Flash sale bắt đầu; checkout demand tăng. | Ghi campaign event, chưa mặc định là incident. |
| **09:02** | Checkout p95 và timeout tăng; DB pool pending bắt đầu vượt nền. | Impact start ước lượng từ trace và RUM. |
| **09:05** | Alert DB lock wait, pool pending và checkout goodput phát. | Detected; on-call xác nhận cohort. |
| **09:07** | Autoscaler tăng app pods, DB connections tăng nhưng goodput không tăng. | Bằng chứng scale app không cải thiện bottleneck. |
| **09:09** | IC declare SEV2 tạm theo impact, phân vai DB/app/product/platform/data. | RESPONDING, bridge, scribe, next update. |
| **09:12** | Trace xác nhận query regression và batch/recommendation cùng dùng DB. | Giả thuyết DB bottleneck có bằng chứng, kiểm tra rollback. |
| **09:16** | IC duyệt pause batch, tắt recommendation và giới hạn retries/concurrency. | Owner/approval, data guard, rollback, backlog plan. |
| **09:20** | DB pool pending/lock wait giảm, checkout goodput tăng; batch backlog còn. | Mitigation có hiệu quả, chưa Monitoring vì checkout còn deadline misses. |
| **09:25** | Rollback query path hoàn tất sau compatibility check. | Đo query time, lock và transaction correctness. |
| **09:30** | DB tải ~870 tx/s theo mô hình, checkout latency trong ngưỡng bước đầu. | Phải xác minh actual counters, không coi mô hình là metric thật. |
| **09:35** | Batch backlog có drain plan; recommendation vẫn tắt, product thông báo degraded mode. | Workstream phụ có owner/deadline. |
| **09:40** | IC chuyển MONITORING với cửa sổ minh họa 20 phút và guard DB/checkout. | Theo dõi peak traffic và cohort từng lỗi. |
| **09:50** | Checkout success, DB pool/locks và deadlines ổn; batch drain có tiến triển. | Monitoring tiếp tục, kiểm tra dữ liệu. |
| **10:00** | Đủ cửa sổ, core E2E và data correctness đạt; IC xác nhận Resolved theo scope đã nêu. | Degraded feature/backlog được ghi thành follow-up nếu policy cho phép. |
| **10:05** | Communications Lead thông báo trạng thái dịch vụ. | Public update tách recovered timestamp. |
| **10:15** | Đóng bridge, chuyển action items. | Closed, postmortem và kế hoạch bật feature trở lại. |

### 20.5. Mốc thời gian và trạng thái

- Impact start 09:02; detected 09:05 → **detection delay 3 phút**.
- Declared 09:09 → detected đến declare **4 phút**.
- Mitigation bắt đầu 09:16; tác động DB bắt đầu giảm được quan sát 09:20.
- Monitoring 09:40–10:00 → **20 phút** theo tình huống.
- Impact start tới recovered decision 09:02–10:00 = **58 phút** theo quy ước minh họa.
- Public update 10:05, Closed 10:15 là các mốc riêng.

**Resolved ở đây chỉ áp dụng cho scope core checkout đã được xác nhận.** Recommendation còn ở degraded mode và batch backlog tiếp tục có owner/plan; nếu chính sách hoặc SLA yêu cầu các chức năng đó phải phục hồi trước khi đóng incident, phải tiếp tục giữ state phù hợp hoặc mở follow-up incident liên kết. Không đổi nhãn để che tác động còn lại.

## 21. Kiểm tra recovery và bật lại chức năng

### 21.1. Điều kiện vào Monitoring

- Bottleneck đã được xác minh và mitigation làm giảm saturation ở **đúng tầng**.
- Goodput của luồng cốt lõi tăng/ổn định, latency và deadline misses về dải được chấp nhận.
- Dependency có headroom và không có queue/pool/lock backlog đang tích lũy trở lại.
- Rejected demand, deferred jobs và feature degradation được **đo, có owner và deadline**.
- Không còn rủi ro dữ liệu chưa xử lý; giao dịch accepted vẫn được hoàn tất theo hợp đồng.
- Có cửa sổ theo dõi, cohort, owner, next update và điều kiện quay lại RESPONDING.

### 21.2. Recovery evidence pack

| Lĩnh vực | Bằng chứng | Không đủ nếu chỉ có |
|---|---|---|
| **Core business** | Logical operations success đúng hạn, lỗi và pending theo cohort. | HTTP response nhanh hoặc CPU thấp. |
| **Bottleneck** | DB pool/locks/IO, CPU throttling, vendor quota, queue age đúng ngưỡng. | Replica count tăng. |
| **Capacity/headroom** | Tải nền + burst/failover thử nghiệm hoặc dự báo được duyệt trong giới hạn. | Một phút throughput tốt khi tải thấp. |
| **Admission** | Rejected/deferred demand, fairness và client behavior. | Error rate thấp do từ chối hết requests. |
| **Feature degradation** | Flag state, fallback quality, data correctness và product approval. | Dashboard chỉ cho biết flag đã bật/tắt. |
| **Async work** | Backlog, DLQ, retry, expiry, drain ETA có căn cứ và owner. | Queue chính đang giảm mà không có ledger. |
| **Data integrity** | Duplicate/missing/reconciliation và audit. | Không có alert mới. |
| **Stability** | Cửa sổ đại diện, không có dao động autoscaling hoặc tái phát. | Một snapshot xanh. |
| **Decision** | Technical/business owners xác nhận, IC ghi scope/timestamp/evidence. | Bot tự resolve khi CPU xuống. |

### 21.3. Bật lại từng phần

Sau khi tải giảm, không bật tất cả features và batch cùng lúc. Một trình tự an toàn:

1. Giữ core path ổn định, xác nhận dependency có headroom.
2. Bật lại **một nhóm feature phụ hoặc batch nhỏ** theo canary/tenant/region.
3. Đo DB query mix, pool, queue, latency, goodput và errors.
4. Tăng tỷ lệ từng bước; dừng hoặc rollback khi guard xấu đi.
5. Chỉ khôi phục autoscaling/concurrency limits theo policy đã kiểm chứng.
6. Đối soát deferred/rejected work, thông báo phần còn lại và đóng follow-up khi hoàn tất.

Nếu batch có deadline trong 30 phút, không thể để nó bị trì hoãn vô hạn dưới danh nghĩa “đã Resolved”. **Degraded mode có owner và thời hạn** là một phần của kế hoạch phục hồi.

### 21.4. Scale down sau incident

Khi thêm capacity để ứng phó, scale down cũng phải có guard:

- Đợi backlog/queue age về mức mục tiêu.
- Kiểm tra pod drain/connection pool shutdown và in-flight work.
- Tránh xóa toàn bộ L1 cache hoặc rebalance consumers cùng lúc.
- Hạ từng bước, giữ reserve cho burst/failover.
- Theo dõi dependency headroom và autoscaler cooldown.

## 22. Truyền thông khi phải giảm tải hoặc tắt tính năng

Người dùng cần biết **chức năng nào đang bị giới hạn**, thao tác nào còn hoạt động, điều gì được trì hoãn và khi nào cập nhật. Tránh dùng từ “mọi thứ ổn” khi service đang ở chế độ degraded.

### Thông báo ban đầu

> **09:10 — Đang điều tra.** Một phần thao tác đặt hàng đang chậm hoặc không hoàn tất đúng hạn do tải xử lý tăng cao. Đội ngũ đang bảo vệ luồng giao dịch chính và kiểm tra các thành phần phụ trợ. Nếu giao dịch đã được tiếp nhận nhưng chưa có kết quả, vui lòng kiểm tra trạng thái đơn trước khi gửi lại yêu cầu. Cập nhật tiếp lúc 09:25.

### Thông báo degraded mode

> **09:22 — Đang giảm tác động.** Chúng tôi đã giới hạn một số tác vụ nền và tạm thời giảm một số nội dung gợi ý để ưu tiên xử lý đơn hàng. Các chức năng cốt lõi đang cải thiện; một số báo cáo hoặc nội dung phụ có thể cập nhật chậm. Cập nhật tiếp lúc 09:40.

### Thông báo Monitoring

> **09:42 — Đang theo dõi.** Thao tác đặt hàng đang hoạt động ổn định hơn và các chỉ số xử lý chính đã trở lại ngưỡng mục tiêu. Một số tính năng phụ vẫn được khôi phục theo từng bước; đội ngũ tiếp tục theo dõi dữ liệu và các công việc đã được trì hoãn.

### Thông báo Resolved theo scope

> **10:05 — Đã xác nhận phục hồi luồng đặt hàng.** Dịch vụ checkout được xác minh ổn định trở lại lúc 10:00. Một số tính năng phụ và tác vụ báo cáo tiếp tục được khôi phục theo kế hoạch có kiểm soát. Chúng tôi sẽ cập nhật nếu có thay đổi ảnh hưởng đến thời gian hoàn tất các tác vụ còn lại.

Không khuyến khích khách hàng **retry liên tục** khi trạng thái giao dịch chưa rõ. Nếu một tính năng phụ vẫn tắt, thông báo đúng tình trạng và workaround; không nói toàn bộ dịch vụ đã hoàn tất phục hồi.

## 23. Postmortem không đổ lỗi

Postmortem cần giải thích vì sao **tải được nhận vượt khả năng an toàn, vì sao bottleneck không được phát hiện sớm, tại sao scaling/degradation policy chưa phù hợp và hệ thống đã bảo vệ invariant ra sao**.

### 23.1. Câu hỏi hậu kiểm

1. **Impact:** user journeys, tenants, regions, operations, deadlines và dữ liệu nào bị ảnh hưởng?
2. **Load:** logical demand, attempts/retries, accepted/rejected, goodput có cùng đơn vị và cửa sổ?
3. **Bottleneck:** resource đầu tiên giới hạn throughput là gì; bằng chứng trace/metric nào?
4. **Cascading effects:** scale app/worker có làm pool, lock, quota hoặc queue tệ hơn?
5. **Capacity model:** có load test cho workload mix và failover không; headroom có đủ?
6. **Admission:** rate/concurrency limits có ở đúng boundary, fairness và Retry-After đúng?
7. **Degradation:** tính năng nào có thể tắt, ai duyệt, default/fallback có đúng và được diễn tập?
8. **Autoscaling:** metric có đo logical demand hay retry attempts; scale lag/cooldown/limits?
9. **Correctness:** deferred/rejected/accepted jobs, idempotency, duplicate/missing và reconciliation?
10. **Incident Command:** vai trò, quyết định, approvals, timeline, communications và handoff?
11. **Recovery:** có thử peak load, bật lại feature, scale down và chu kỳ batch/queue?
12. **Learning:** action items nào có owner, deadline và acceptance test?

### 23.2. Hành động cải tiến có thể nghiệm thu

| Khoảng trống | Hành động | Owner minh họa | Tiêu chí nghiệm thu |
|---|---|---|---|
| CPU alert nhưng DB pool mới là bottleneck. | Dashboard trace + DB pool/lock/query + goodput. | Observability/DB owner | Game day query regression phát hiện đúng điểm nghẽn. |
| Scale app làm DB connections tăng vô hạn. | Global connection budget và max replicas theo DB capacity. | Platform/DB owner | Scale test không vượt quota/locks. |
| Recommendation dùng chung DB với checkout. | Bulkhead, cache/fallback hoặc resource budget riêng. | Product/backend owner | Tắt recommendation không ảnh hưởng checkout correctness. |
| Không có priority khi overload. | Product-approved priority classes, quotas và fairness. | Product/architecture owner | Test tenant burst không chiếm toàn bộ capacity. |
| Client retry ngay khi 503. | Retry contract, Retry-After, jitter và budget. | API/client owner | Fault test không tạo retry amplification. |
| Queue không có bound/oldest-age alert. | Queue max, deadline, producer backpressure. | Async owner | Overload test không tích backlog vô hạn. |
| Autoscaler chỉ theo CPU. | Dependency-aware custom signals và guard. | SRE/platform owner | DB/vendor bottleneck không scale caller quá ngưỡng. |
| Degraded mode không được thử. | Feature profiles, owner, expiry, rollback và game day. | Product/reliability owner | Diễn tập bật/tắt đúng scope và khôi phục theo bước. |
| Deferred jobs không có owner. | Ledger trạng thái, drain plan và SLA. | Business/data owner | Không mất công việc accepted sau incident. |
| Scale down gây cold cache/rebalance. | Staged drain, warm-up budget, consumer handoff. | Platform/queue owner | Test scale down không tạo outage thứ cấp. |

Không kết thúc action item bằng câu “đã thêm cảnh báo” nếu chưa chứng minh **alert đúng, người nhận biết hành động và có thể xác minh kết quả**.

## 24. Game day: thử quá tải và các quyết định scale/shed/degrade

### Kịch bản

| Vòng | Fault injection có kiểm soát | Điều cần kiểm tra |
|---|---|---|
| **CPU-bound** | Tăng workload compute ở canary/test. | Profile, scale đúng resource, goodput/core. |
| **DB pool saturation** | Inject query latency/lock contention trong DB sandbox. | Không scale app mù; giảm concurrency và query regression. |
| **Vendor quota** | Mock 429/503 và quota limit. | Rate/concurrency budget, circuit breaker, Retry-After. |
| **Queue overload** | Tăng logical arrivals vượt worker capacity. | Backpressure, oldest age, accepted/rejected, drain ETA. |
| **Hot partition** | Phân phối key lệch trong test. | Không scale consumers nếu parallelism không tăng. |
| **Cache cold start** | Rollout một nhóm pods có L1 cold. | Warm-up có budget, không đẩy stampede vào origin. |
| **Feature degradation** | Tắt recommendation/report ở canary. | Core checkout vẫn đúng, user communication và flag expiry. |
| **Admission control** | Tăng burst vượt limit. | Fairness, rejected demand, client retry behavior. |
| **Autoscaling oscillation** | Thay đổi tải quanh threshold. | Hysteresis/cooldown, scale down có guard. |
| **Recovery and restore** | Nới traffic và bật lại features từng bước. | Không tái phát bottleneck, backlog/dữ liệu được xử lý. |

### Tiêu chí đánh giá

- Đội **xác định bottleneck từ evidence**, không từ một metric duy nhất.
- Biết khi nào scale up/out có thể tăng goodput, khi nào chỉ tăng tải downstream.
- Load shedding **có priority, fairness, rejected-demand accounting** và đúng contract.
- Graceful degradation **không phá invariant, quyền truy cập hoặc tính đúng dữ liệu**.
- Autoscaling có **dependency guard, max limits, cooldown và rollback**.
- Queue, retries và deferred work có **deadline/owner/drain plan**.
- IC ghi **decision card, actor, approver, before/after metrics và next check**.
- Recovery xác nhận **user outcomes, headroom, correctness, feature restore và stability**.

Không chạy load test gây quá tải production, pause transaction, thay pool limits hoặc bật/tắt feature diện rộng khi chưa có phạm vi cô lập, phê duyệt, người theo dõi và kế hoạch rollback.

## 25. Runbook nhanh

~~~text
1. IMPACT
   User journey, logical success, deadlines, data/safety risk.

2. LOAD
   New logical demand, retries, accepted/rejected, goodput, backlog.

3. TRACE
   Client → edge → service → queue → DB/vendor → final outcome.

4. BOTTLENECK
   CPU/memory, DB pool/locks/IO, network, queue, cache, vendor quota.

5. HEADROOM
   Resource limits, dependency capacity, failover and concurrency budgets.

6. CHOOSE
   Scale correct layer / admission / load shed / graceful degradation /
   backpressure / rollback.

7. ACTION CARD
   Scope, owner, approver, expected effect, risks, rollback and next check.

8. PROTECT
   Idempotency, data correctness, priority, fairness, control plane.

9. VERIFY
   Goodput, E2E, rejections, saturation, dependency headroom and backlog.

10. MONITOR
    Stability window, feature state, deferred work, owner and triggers.

11. RESTORE
    Re-enable features, scale down and drain backlog gradually.

12. CLOSE & LEARN
    IC evidence, communications, postmortem, runbook and game day.
~~~

### Checklist cho Incident Commander

- [ ] Đã xác nhận **user impact, logical goodput, deadline và data correctness**?
- [ ] Đã phân biệt **offered load, accepted, rejected, attempts và final outcomes**?
- [ ] Bottleneck có evidence từ **trace và resource-specific metrics**?
- [ ] Scale action có kiểm tra **dependency headroom, connection budgets, partitionability và startup lag**?
- [ ] Có cân nhắc **load shedding/degradation** cho feature phụ đã được product/data owner duyệt?
- [ ] Priority/fairness bảo vệ nhóm quan trọng và không để tenant chiếm toàn bộ capacity?
- [ ] Admission control có **status/retry contract** và đo rejected demand?
- [ ] Backpressure/queue có bound, oldest age, deadline, retention và drain owner?
- [ ] Autoscaling có **max limits, dependency guard, cooldown/hysteresis**?
- [ ] Các feature flags có scope, owner, expiry, telemetry và rollback?
- [ ] Accepted work không bị drop; pending/deferred/retry có ledger và kế hoạch?
- [ ] Mọi mitigation có actor, approver, risk, rollback và mốc kiểm chứng?
- [ ] Recovery kiểm tra **core flow, downstream, headroom, backlog, feature restore và fairness**?
- [ ] Communications nêu rõ chức năng bị giảm và cách người dùng xử lý an toàn?
- [ ] IC ghi recovered scope/time/evidence và chuyển follow-up có owner?

## 26. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| **CPU cao thì luôn scale pods.** | Có thể nhân DB/vendor load, pool và retries. | Trace bottleneck, kiểm tra dependency headroom. |
| **CPU thấp nghĩa là còn capacity.** | Threads có thể chờ DB/network/lock. | Wait states, pool pending, queue age và E2E. |
| **Tăng DB pool khi DB đã nghẽn.** | Lock/IO contention và connections tăng. | DB budget, concurrency cap, query fix. |
| **Tăng workers để xả queue bằng mọi giá.** | Nhiều workers cùng chờ dependency, backlog xấu hơn. | Capacity theo downstream, giới hạn concurrency. |
| **Rate limit theo RPS duy nhất.** | Request nặng và nhẹ tiêu thụ chi phí khác nhau. | Weighted cost, concurrency, tenant quotas. |
| **Từ chối tất cả để giữ error rate thấp.** | User impact tăng, business goodput có thể về 0. | Priority, fairness, rejected demand và contract. |
| **Drop jobs đã accepted.** | Mất giao dịch/dữ liệu và vi phạm hợp đồng. | Durable ledger, defer/cancel policy, reconciliation. |
| **Tắt feature phụ không có product approval.** | Hành vi sản phẩm sai hoặc ảnh hưởng hợp đồng. | Degradation profile đã duyệt và có expiry. |
| **Fallback dữ liệu mặc định “còn hàng”.** | Oversell hoặc sai nghiệp vụ. | Fail-safe theo invariant, không giả success. |
| **Autoscale theo attempts/retries.** | Retry storm được thưởng thêm capacity caller. | Logical demand/goodput và dependency guard. |
| **Scale down ngay khi CPU giảm.** | Cache cold, queue rebalance, backlog tăng lại. | Drain từng bước, warm-up và hysteresis. |
| **Queue là buffer vô hạn.** | Memory/backlog tăng, deadline miss và chi phí. | Queue bounds, backpressure, admission. |
| **Chỉ xem tổng cluster.** | Hot shard/tenant/partition bị che. | Per-node, per-dependency, per-cohort. |
| **Mitigation xong là Resolved.** | Còn rejected/deferred work, data hoặc feature degraded. | Recovery evidence pack và follow-up scope. |
| **Bật lại mọi thứ cùng lúc.** | Quá tải lần hai và không xác định được trigger. | Canary/stepwise restore với guard. |
| **Postmortem đổ lỗi on-call không scale.** | Bỏ qua capacity model, alerts và thiếu policy. | Blameless causal analysis và test nghiệm thu. |

## 27. Bài tập tự kiểm tra và đáp án

### Bài 1 — Phân biệt offered load và goodput

Một API nhận 1.000 requests/s, trả 202 cho tất cả, nhưng worker chỉ hoàn tất 650 logical jobs/s. Nếu cùng một ranh giới công việc và không có trạng thái rời khác, backlog tăng bao nhiêu mỗi giây?

**Đáp án:** \(1.000-650=350\) jobs/s. HTTP 202 là accepted, không phải business completion.

### Bài 2 — Xác định bottleneck

Application CPU 35%, DB pool pending 200, query p95 tăng từ 20 ms lên 900 ms, checkout timeout tăng. Có nên scale app replicas ngay?

**Đáp án:** **Chưa.** Evidence nghi DB/query/connection bottleneck. Điều tra query/locks/DB headroom, giảm concurrency/retry hoặc rollback regression; scale app có thể làm connections tăng.

### Bài 3 — Khi nào scale out hữu ích?

Một worker xử lý ảnh dùng 95% CPU, queue age tăng, mỗi job độc lập; database và object storage còn headroom. Scale out có thể phù hợp không?

**Đáp án:** **Có thể**, nếu worker stateless/parallelizable, scheduler phân phối đều, node/quota còn capacity và startup/warm-up không tạo burst. Canary và đo goodput, CPU, queue age.

### Bài 4 — Tính tải DB

Checkout tiêu thụ 840 tx/s, recommendation 300 tx/s, batch 250 tx/s và retry overhead 150 tx/s. Tổng tải và chênh so với DB capacity 1.200 tx/s?

**Đáp án:** Tổng \(840+300+250+150=1.540\) tx/s, vượt capacity **340 tx/s** trong mô hình. Phải xác minh counters cùng DB boundary và không trộn logical operations với query attempts.

### Bài 5 — Tính tải sau mitigation

Pause batch 250 tx/s, tắt recommendation 300 tx/s và giảm retry overhead từ 150 xuống 30 tx/s. Tải còn lại và headroom mô hình?

**Đáp án:** \(840+30=870\) tx/s. Headroom \(1.200-870=330\) tx/s theo giả định capacity/workload giữ nguyên. Đây không phải cam kết production.

### Bài 6 — Tăng concurrency khi vendor 429

Payment provider đã trả 429 vì quota; app CPU thấp và queue age tăng. Có nên tăng outbound concurrency để xả queue nhanh?

**Đáp án:** **Không.** Cần tôn trọng quota/Retry-After, giảm attempts/concurrency, admission và queue deadline; tăng concurrency sẽ làm vendor overload nặng hơn.

### Bài 7 — Queue có thể nhận vô hạn không?

Producer nhận 1.000 jobs/s, worker hoàn tất 700 jobs/s. Queue có capacity 100.000 jobs và ban đầu rỗng. Theo mô hình đơn giản, khoảng bao lâu queue chạm giới hạn?

**Đáp án:** Net growth 300 jobs/s; \(100.000/300\approx333,3\) giây, khoảng **5 phút 33 giây**. Thực tế phải tính byte size, retries, arrivals biến động và deadline.

### Bài 8 — Rate limit và concurrency limit

Một route xử lý mỗi request trung bình 4 giây; rate 50 requests/s. Little's Law cho concurrency trung bình xấp xỉ bao nhiêu trong trạng thái ổn định?

**Đáp án:** \(L=\lambda W=50\times4=200\) requests in-flight trung bình. Rate limit 50/s không tự giới hạn concurrency ở 50.

### Bài 9 — Tại sao scale app làm DB xấu hơn?

Mỗi pod mở tối đa 80 DB connections. Từ 10 pods scale lên 30 pods, tổng pool ceiling tăng từ bao nhiêu lên bao nhiêu?

**Đáp án:** Từ \(10\times80=800\) lên \(30\times80=2.400\) connections tiềm năng. Đây là ceiling cấu hình, không phải connections luôn mở; vẫn phải so DB max connections và budget cho các service khác.

### Bài 10 — Graceful degradation

Recommendation API chậm, nhưng checkout cần xác nhận tồn kho. Có thể tắt recommendation và trả danh sách mặc định không?

**Đáp án:** **Có thể**, nếu product policy cho phép và fallback không làm sai quyền/dữ liệu. Không được thay thế kiểm tra tồn kho bằng giá trị mặc định “còn hàng”.

### Bài 11 — Load shedding đã làm latency giảm

Sau rate limit, p95 của requests được chấp nhận giảm từ 3 giây xuống 400 ms, nhưng 40% logical demand bị từ chối. Có thể báo cáo “dịch vụ phục hồi 87%” chỉ từ p95 không?

**Đáp án:** **Không.** Phải báo accepted, rejected, goodput, deadlines, cohort và tác động người dùng. Đây có thể là containment tốt nhưng vẫn có 40% demand bị ảnh hưởng.

### Bài 12 — CPU throttling

Một metric cho thấy 40% CPU scheduling periods bị throttle. Có thể nói CPU utilization bằng 40% không?

**Đáp án:** **Không.** Đây là tỷ lệ periods bị throttle theo metric giả định, không phải CPU utilization. Cần đọc đúng semantics, CPU usage/quota, runnable wait và goodput.

### Bài 13 — Autoscaler dựa queue depth

Queue tăng vì DB lock contention, autoscaler thêm 50 workers; DB pending connections tăng gấp đôi. Cần điều chỉnh tín hiệu scaling nào?

**Đáp án:** Scale phải có **dependency guard**; queue depth một mình không đủ. Dùng queue age + worker saturation nhưng chỉ scale nếu DB/vendor còn headroom; nếu DB nghẽn thì giảm concurrency/điều tra query.

### Bài 14 — Ưu tiên tenant

Tenant A chiếm 80% tải và làm các tenant B/C không có worker slots. Cơ chế nào có thể cải thiện fairness?

**Đáp án:** Per-tenant quotas, weighted fair queuing, concurrency caps, burst budgets và global safety cap; đo outcomes từng tenant, tránh starvation.

### Bài 15 — Deferred job đã accepted

Một báo cáo được 202 Accepted, sau đó hệ thống pause batch trong incident. Có thể xóa job để queue giảm không?

**Đáp án:** **Không âm thầm.** Cần giữ durable state, owner, deadline, defer/cancel policy và thông báo phù hợp. Accepted work phải có final outcome hoặc quy trình xử lý rõ.

### Bài 16 — Feature flag

Recommendation đã tắt 2 giờ để bảo vệ checkout nhưng feature flag không có owner/expiry. Rủi ro?

**Đáp án:** Degraded mode có thể bị quên, ảnh hưởng sản phẩm kéo dài. Cần owner, scope, reason, expiry, telemetry, rollback và tiêu chí bật lại.

### Bài 17 — Scale down

Sau khi queue giảm, đội scale down tất cả workers một lần; consumer rebalance và L1 cache cold khiến latency tăng lại. Cách tránh?

**Đáp án:** Drain từng bước, giữ reserve, warm-up budget, theo dõi queue/age, consumer reassignment và cooldown/hysteresis.

### Bài 18 — Mốc incident

Impact start 09:02, detected 09:05, declare 09:09, mitigation 09:16, Monitoring 09:40, Resolved 10:00, thông báo 10:05 và Closed 10:15. Detection delay và impact-to-recovered?

**Đáp án:** Detection delay **3 phút**; impact start đến recovered decision **58 phút**. Public update và Closed là mốc riêng.

### Bài 19 — Khi nào scale up DB?

DB CPU 95%, IO và lock wait thấp, query mix ổn định, benchmark xác nhận CPU compute là giới hạn; nhà cung cấp hỗ trợ tăng vCPU không downtime. Scale up có thể hợp lý không?

**Đáp án:** **Có thể**, sau khi xác minh capacity/chi phí/compatibility và headroom của replicas/replication. Canary/stepwise change và đo goodput, query latency, CPU, cost.

### Bài 20 — Bật lại feature

Checkout đã ổn sau khi tắt recommendation. Có nên bật lại recommendation 100% ngay khi kết thúc Monitoring?

**Đáp án:** **Không nên.** Bật canary/nhóm nhỏ, đo DB capacity, query mix, user latency/goodput; tăng từng bước, rollback khi guard xấu và giữ owner cho backlog.

## 28. Kết luận

**Khi quá tải, lựa chọn đúng phụ thuộc vào bottleneck đã được xác minh và giá trị nghiệp vụ của từng luồng.** Scale up/out chỉ giúp khi tài nguyên đang thiếu thực sự có thể mở rộng và các dependency dùng chung còn headroom. Nếu DB, vendor, lock, queue hoặc một partition là điểm nghẽn, thêm callers/workers có thể làm hệ thống tệ hơn. Load shedding, admission control và backpressure giúp giới hạn nhu cầu; graceful degradation bảo vệ luồng cốt lõi bằng cách giảm chức năng phụ theo policy đã được duyệt.

Incident Commander cần giữ **một mục tiêu phục hồi, một nguồn quyết định, owner và guard rõ ràng**. Mỗi hành động phải có bằng chứng trước/sau, rejected/deferred work, rủi ro dữ liệu, rollback và next check. **Không gọi một hệ thống là phục hồi chỉ vì CPU hoặc latency của requests được nhận đã giảm**: phải kiểm chứng logical goodput, deadline, fairness, downstream headroom, backlog và correctness; sau đó bật lại feature/scale down theo bước có kiểm soát.

Postmortem không đổ lỗi, runbook và game day nên biến những quyết định trong incident thành **capacity model, dependency-aware autoscaling, priority policy, degradation profile, admission limits và recovery tests** có thể nghiệm thu. Nhờ đó, hệ thống không chỉ sống sót khi tải tăng mà còn giữ được những kết quả quan trọng nhất một cách an toàn và có thể giải thích.
