# Xây dựng chế độ suy giảm khi vượt ngưỡng tài nguyên

Một ứng dụng không phải lúc nào cũng có đủ CPU, heap, thread, connection hoặc network capacity để phục vụ mọi chức năng cùng lúc. Khi tải tăng hoặc một dependency chậm, queue và pool có thể đầy; request giữ resource lâu hơn; GC, timeout và retry tăng; các chức năng phụ tiếp tục tiêu thụ capacity vốn cần cho nghiệp vụ cốt lõi. Nếu ứng dụng vẫn cố chạy mọi chức năng như bình thường, một điểm nghẽn có thể kéo cả process hoặc toàn service xuống.

**Chế độ suy giảm (degradation mode)** là tập hợp hành vi được định nghĩa trước để ứng dụng giảm công việc ít quan trọng khi tài nguyên tiến gần ngưỡng bão hòa. Ứng dụng có thể tạm tắt tính năng đắt, giảm chất lượng response, trì hoãn tác vụ nền, giới hạn concurrency hoặc từ chối sớm request không còn đủ capacity. Mục tiêu là giữ các luồng nghiệp vụ quan trọng hoạt động trong giới hạn an toàn, đồng thời tạo điều kiện để hệ thống phục hồi.

Chế độ suy giảm cần dựa trên tín hiệu bão hòa, có mức độ và thứ tự ưu tiên rõ ràng, chuyển trạng thái có hysteresis, bảo vệ capacity dự phòng và có quy trình phục hồi. Một ngưỡng CPU hoặc heap đơn lẻ không đủ để quyết định mọi hành vi. Cần xem đồng thời queue wait, latency, pool pending, GC, timeout, lỗi dependency và tuổi công việc đang chờ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao ứng dụng cần chế độ suy giảm khi resource gần bão hòa.
- Phân biệt utilization, saturation, exhaustion và symptom ở tầng request.
- Chọn metric phù hợp cho CPU, heap, thread, connection pool, queue, file descriptor và socket.
- Xây dựng các mức NORMAL, DEGRADED, CRITICAL và RECOVERING.
- Đặt ngưỡng kích hoạt, ngưỡng phục hồi, thời gian duy trì và hysteresis.
- Phân loại chức năng theo mức độ quan trọng và chi phí tài nguyên.
- Chọn hành động degrade như disable, defer, shed, coalesce, cache hoặc trả fallback.
- Cô lập tài nguyên bằng bulkhead, pool riêng, quota và concurrency limit.
- Bảo vệ capacity cho request cốt lõi và đường phục hồi.
- Tránh retry storm, queue vô hạn và degradation làm sai dữ liệu.
- Triển khai state controller an toàn trong ứng dụng Java.
- Theo dõi trạng thái, nguyên nhân chuyển mode và hiệu quả của từng policy.
- Kiểm thử quá tải, lỗi dependency, phục hồi và dao động quanh ngưỡng.

## 1. Vì sao cần chế độ suy giảm?

Tài nguyên runtime là hữu hạn. Một request có thể dùng đồng thời nhiều loại tài nguyên:

- CPU để parse, serialize, tính toán và mã hóa.
- Heap để giữ request context, object graph, response và cache entry.
- Thread hoặc virtual thread để chạy hoặc chờ công việc.
- DB connection để thực hiện transaction.
- Socket và HTTP connection để gọi dependency.
- File descriptor để mở file, pipe và socket.
- Queue slot và buffer để giữ công việc đang chờ.

Khi một resource chạm giới hạn, thời gian chờ thường tăng trước khi hệ thống báo lỗi rõ ràng. Ví dụ DB pool có thể vẫn còn vài connection nhưng pending acquire đã tăng mạnh; CPU chưa đạt 100% nhưng cgroup throttling và run queue làm latency tăng; heap chưa OOM nhưng live set cao khiến GC chạy liên tục.

Nếu không có policy suy giảm, hệ thống có thể đi theo chuỗi:

~~~mermaid
flowchart TD
    A[Traffic or dependency cost rises] --> B[Resource saturation]
    B --> C[Queue and wait time increase]
    C --> D[Requests retain resources longer]
    D --> E[Timeouts and retries increase]
    E --> F[More work reaches saturated resources]
    F --> G[Service-wide failure]
~~~

Chế độ suy giảm cắt vòng phản hồi này bằng cách giảm công việc mới, ưu tiên luồng cốt lõi và giải phóng capacity.

### Degradation khác với crash recovery

- **Degradation:** ứng dụng chủ động giảm một phần chức năng khi vẫn còn khả năng phục vụ an toàn.
- **Fail-fast:** từ chối sớm công việc không thể hoàn tất trong deadline hoặc không còn capacity.
- **Failover:** chuyển traffic sang instance, replica hoặc dependency khác.
- **Recovery:** đưa tính năng trở lại sau khi tín hiệu bão hòa giảm ổn định.
- **Crash recovery:** khởi động lại process hoặc khôi phục dữ liệu sau khi process đã dừng.

Degradation có thể phối hợp với failover và fail-fast, nhưng không thay thế chúng.

## 2. Utilization, saturation và exhaustion

Ba khái niệm này trả lời các câu hỏi khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Utilization | Tỷ lệ resource đang được dùng | CPU usage 75%, heap used 70% |
| Saturation | Có nhu cầu nhưng phải chờ hoặc bị throttling | DB pool pending tăng, executor queue dài |
| Exhaustion | Không còn capacity để cấp phát hoặc tiến hành | Pool acquire timeout, queue full, FD limit |

Utilization cao không phải lúc nào cũng là sự cố. CPU 90% có thể là mức sử dụng hiệu quả nếu latency và queue vẫn ổn định. Ngược lại, utilization 50% vẫn có thể gây lỗi nếu một pool nhỏ đã hết slot hoặc một hot partition bị nghẽn.

Chọn ngưỡng theo saturation và SLO, không chỉ theo phần trăm utilization.

### Các tín hiệu nên kết hợp

- Resource utilization.
- Queue depth và oldest queue age.
- Wait/acquire latency p95/p99.
- Timeout và rejection rate.
- Error rate theo dependency.
- Throughput thành công.
- GC pause, allocation rate và live set.
- Retry rate và in-flight work.
- Thời gian xử lý của request quan trọng.

Một tín hiệu đơn lẻ có thể kích hoạt bảo vệ khẩn cấp, nhưng quyết định chuyển mode thông thường nên có thời gian duy trì hoặc nhiều tín hiệu xác nhận để tránh phản ứng với spike ngắn.

## 3. Đo đúng resource đang bão hòa

### CPU

Theo dõi:

- Process/container CPU usage.
- CPU throttled time hoặc throttled periods trong cgroup.
- Run queue và runnable thread nếu nền tảng expose.
- CPU time theo operation hoặc endpoint.
- Throughput và latency khi CPU tăng.

CPU usage thấp ở host không chứng minh container còn capacity. Container có thể bị giới hạn quota và bị throttling trong khi host vẫn rảnh.

Không dùng CPU percentage làm tín hiệu duy nhất. Kết hợp throttling, runnable backlog, request latency và queue age.

### Heap và garbage collection

Theo dõi:

- Heap used/committed/max.
- Live set sau GC tương đương.
- Old-generation occupancy.
- Allocation rate.
- Promotion rate.
- GC pause p95/p99 và concurrent GC CPU.
- Direct buffer/native memory và process RSS.

Heap used cao ngay trước GC chưa chắc là nguy hiểm. Live set sau GC tăng liên tục, old generation gần đầy hoặc GC pause kéo dài đáng quan tâm hơn.

Nếu process đã gần OOM, không nên đợi thêm nhiều chu kỳ scrape mới chuyển CRITICAL. Cần có ngưỡng bảo vệ sớm và một đường xử lý khẩn cấp ít allocation.

### Platform thread và virtual thread

Theo dõi:

- Platform thread count.
- Runnable/blocked/waiting thread.
- Executor active count và queue depth.
- Task rejection.
- Thread dump khi có dấu hiệu treo.
- Virtual thread count và các operation đang block.

Virtual thread giúp giảm chi phí thread khi chờ, nhưng không làm tăng DB connection, socket, CPU hoặc downstream capacity. Một triệu virtual thread vẫn có thể cùng chờ một pool chỉ có vài chục connection.

### Connection pool

Theo dõi:

- Active/idle/max connections.
- Pending borrowers.
- Acquire wait p95/p99.
- Acquire timeout.
- Connection checkout duration.
- Query/transaction duration.
- Validation failure và connection creation rate.

Pool active cao chưa đủ để kết luận quá tải. Pending waiters và acquire latency cho biết nhu cầu đang vượt capacity rõ hơn.

### Queue và pending work

Theo dõi:

- Queue depth/capacity.
- Oldest item age.
- Enqueue/dequeue rate.
- Rejection/drop count.
- Estimated queued bytes.
- Processing time và queue wait.
- Số task đã hết deadline nhưng vẫn nằm trong queue.

Queue có thể chưa đầy nhưng oldest age đã vượt deadline nghiệp vụ. Khi đó cần loại bỏ công việc hết hạn hoặc giảm intake thay vì tiếp tục giữ payload.

### File descriptor và socket

Theo dõi:

- Open FD so với process limit.
- Socket count và trạng thái kết nối.
- Connection creation/close rate.
- TIME_WAIT/CLOSE_WAIT nếu phù hợp hệ điều hành.
- Accept backlog và connect failure.
- File/socket open failure.

Không đợi lỗi "Too many open files" mới chuyển mode. FD tăng nhanh hoặc socket không được đóng có thể là dấu hiệu leak.

## 4. Thiết lập baseline và ngưỡng

Không lấy một con số phần trăm chung cho mọi service. Ngưỡng cần dựa trên tải bình thường, peak traffic, resource limit thực tế, SLO và thời gian phản ứng của hệ thống.

Quy trình:

1. Đo baseline ở steady state và peak load.
2. Tìm điểm queue wait/latency bắt đầu tăng nhanh.
3. Xác định giới hạn vật lý hoặc quota của process/container.
4. Xác định thời gian từ lúc cảnh báo đến lúc resource cạn.
5. Đặt ngưỡng DEGRADED đủ sớm để giảm tải trước khi CRITICAL.
6. Đặt ngưỡng phục hồi thấp hơn ngưỡng kích hoạt.
7. Chạy load test để xác nhận các ngưỡng và hành động.

### Ví dụ ngưỡng ban đầu

| Signal | DEGRADED ví dụ | CRITICAL ví dụ | Recovery ví dụ |
|---|---:|---:|---:|
| Container CPU throttling | > 10% trong 2 phút | > 35% trong 30 giây | < 5% trong 3 phút |
| Heap live set / max | > 75% | > 88% | < 68% |
| DB pool pending | > 5 borrower hoặc acquire p95 > 100 ms | Acquire timeout tăng | Pending = 0 và p95 < 50 ms |
| Executor queue | > 70% capacity | > 95% hoặc rejection | < 40% |
| Queue oldest age | > 50% processing deadline | > 100% deadline | < 30% deadline |
| FD usage | > 70% limit | > 90% | < 60% |

Các giá trị chỉ là ví dụ để bắt đầu đo. Không sao chép trực tiếp vào production. Một service có pool 20 connection và một service có pool 500 connection sẽ có ngưỡng borrower khác nhau. Cần hiệu chỉnh theo tải và khả năng phục hồi.

### Dùng nhiều tín hiệu nhưng không che giấu bottleneck

Có thể dùng mức severity cao nhất của các resource:

\[
ModeSeverity = \max(CPUSeverity, HeapSeverity, PoolSeverity, QueueSeverity, FDSeverity)
\]

Cách này tránh việc CPU thấp che lấp DB pool đã exhausted. Một số policy có thể yêu cầu hai tín hiệu cùng vượt ngưỡng để vào DEGRADED, nhưng các hard limit như heap gần OOM, pool acquire timeout hoặc queue full vẫn phải kích hoạt bảo vệ ngay.

## 5. Thiết kế các mức degradation

Một state machine đơn giản:

| Mode | Mục tiêu | Hành vi |
|---|---|---|
| NORMAL | Phục vụ đầy đủ | Tính năng và concurrency theo cấu hình chuẩn |
| DEGRADED | Giảm tải sớm | Tắt việc phụ, giảm concurrency, dùng cache/fallback an toàn |
| CRITICAL | Bảo vệ core path | Chỉ nhận operation thiết yếu, reject sớm phần còn lại |
| RECOVERING | Trở lại có kiểm soát | Mở lại từng phần, giữ giới hạn thấp và theo dõi phản ứng |

~~~mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> DEGRADED: sustained saturation
    DEGRADED --> CRITICAL: hard limit or worsening saturation
    CRITICAL --> RECOVERING: all critical signals below recovery threshold
    RECOVERING --> DEGRADED: saturation returns
    RECOVERING --> NORMAL: stable below recovery threshold
    DEGRADED --> RECOVERING: stable improvement
~~~

### NORMAL

- Tất cả chức năng được bật theo policy.
- Concurrency và admission theo baseline.
- Cache freshness theo yêu cầu nghiệp vụ.
- Background jobs chạy theo quota.
- Metrics tiếp tục được thu thập.

### DEGRADED

- Tạm dừng hoặc giảm tần suất tác vụ không thiết yếu.
- Tắt tính năng đắt như recommendation, enrichment hoặc preview.
- Dùng cache/fallback trong giới hạn freshness.
- Giảm payload, số kết quả hoặc mức độ chi tiết nếu contract cho phép.
- Giảm concurrency vào dependency đang bão hòa.
- Từ chối sớm request có priority thấp hoặc deadline không khả thi.

### CRITICAL

- Chỉ giữ các operation cốt lõi và health/control path.
- Không nhận thêm công việc nền hoặc batch.
- Fail-fast request không thiết yếu.
- Giới hạn nghiêm ngặt in-flight work.
- Ngừng retry tới dependency đã bão hòa.
- Dùng fallback đã được kiểm chứng; không tạo fallback tốn cùng resource.
- Bảo vệ memory/CPU cần cho cleanup, metrics và shutdown.

### RECOVERING

- Không mở lại tất cả tính năng cùng lúc.
- Tăng concurrency theo từng bước nhỏ.
- Bật lại background jobs theo quota.
- Giữ circuit breaker/bulkhead cho đến khi dependency ổn định.
- Theo dõi queue age, pool pending, error rate và latency.
- Quay lại DEGRADED nếu tín hiệu xấu trở lại.

## 6. Hysteresis và thời gian duy trì

Nếu kích hoạt tại 80% và phục hồi ngay khi xuống dưới 80%, mode có thể dao động liên tục quanh ngưỡng. Mỗi lần chuyển mode lại bật/tắt feature, thay đổi concurrency và làm hệ thống khó ổn định.

Hysteresis dùng hai ngưỡng:

- Ngưỡng vào cao hơn.
- Ngưỡng thoát thấp hơn.

Ví dụ:

- Vào DEGRADED khi queue > 70% trong 3 cửa sổ liên tiếp.
- Chỉ bắt đầu recovery khi queue < 40% và oldest age an toàn trong 5 phút.
- Nếu queue lại vượt 70%, hủy recovery ngay.

Ngoài ngưỡng, dùng:

- Minimum dwell time: mode phải tồn tại tối thiểu trước khi chuyển tiếp, trừ hard limit.
- Recovery hold-down: yêu cầu tín hiệu tốt ổn định trước khi mở lại.
- Consecutive windows: tránh spike một lần gây chuyển mode.
- Cooldown: tránh bật/tắt cùng một feature liên tục.

Hard limit như OOM imminent hoặc FD gần cạn không nên chờ đủ nhiều cửa sổ nếu chậm trễ có thể làm process chết.

## 7. Xác định chức năng nào được giữ lại

Trước khi có sự cố, phân loại operation theo giá trị nghiệp vụ và chi phí resource.

| Priority | Ví dụ | Policy khi DEGRADED | Policy khi CRITICAL |
|---|---|---|---|
| P0 – Control | Health, shutdown, config, telemetry tối thiểu | Giữ | Giữ tối thiểu |
| P1 – Core | Đăng nhập, đọc/ghi nghiệp vụ trọng yếu | Giữ với quota | Giữ có giới hạn |
| P2 – Important | Tra cứu mở rộng, cập nhật phụ | Giảm concurrency | Có thể reject |
| P3 – Optional | Recommendation, enrichment, preview | Tắt hoặc cache | Tắt |
| P4 – Background | Analytics, report, batch, refresh | Defer/pause | Pause |

Priority phải phản ánh nghiệp vụ thật. Không để mọi endpoint tự khai báo P0 vì khi đó không còn ưu tiên.

### Phân loại theo resource cost

Ngoài priority, mỗi operation nên biết resource chính mà nó tiêu thụ:

- CPU-heavy.
- Heap/bytes-heavy.
- DB-connection-heavy.
- Network fan-out-heavy.
- Long-running/background.
- Cheap/read-only/core.

Một request P1 nhưng có fan-out tới 20 dependency có thể cần giới hạn riêng khi network bão hòa. Có thể giữ operation nhưng giảm phần enrichment không thiết yếu.

### Không để control path bị chính degradation chặn

Health check, metrics, shutdown signal và cấu hình mode cần capacity nhỏ được dành riêng. Nếu health endpoint dùng chung executor đã đầy với report job, hệ thống có thể bị đánh dấu unhealthy hoặc không shutdown đúng cách.

## 8. Các hành động suy giảm phổ biến

### Disable

Tắt tạm một tính năng tùy chọn bằng feature flag hoặc policy trung tâm. Phù hợp với tính năng có thể bỏ mà không làm sai nghiệp vụ cốt lõi.

### Defer

Chuyển công việc nền sang thời điểm sau. Chỉ defer nếu có queue bounded hoặc durable queue với quota; không chuyển sang in-memory queue vô hạn.

### Shed

Từ chối sớm request không đủ priority hoặc không còn deadline. Trả status/error rõ ràng để caller có thể xử lý; không giả vờ thành công.

### Coalesce

Gộp nhiều yêu cầu giống nhau thành một lần tải/tính toán, ví dụ single-flight cho hot key hoặc refresh cache. Phải giới hạn số waiter và thời gian chờ.

### Cache/fallback

Dùng dữ liệu cache hoặc kết quả dự phòng khi nguồn gốc chậm. Cần quy định maximum stale age, version và điều kiện nghiệp vụ cho phép stale.

### Reduce quality

Giảm số kết quả, độ chi tiết, độ phân giải hoặc số bước xử lý. Chỉ làm nếu API contract cho phép và response biểu thị rõ kết quả đã bị giới hạn.

### Pause

Dừng consumer/background scheduler hoặc giảm poll rate khi downstream bão hòa. Giữ công việc ở nguồn durable nếu có thể.

### Reject/fail fast

Từ chối trước khi cấp phát nhiều resource. Không nhận request vào queue nếu deadline đã hết hoặc queue age dự kiến vượt deadline.

## 9. Chính sách degradation theo resource

Một mode không nên chỉ là một boolean degraded. Policy cần biết resource nào đang bão hòa để giảm đúng loại tải.

| Bottleneck | Hành động ưu tiên | Tránh |
|---|---|---|
| CPU | Tắt compute phụ, giảm fan-out/serialization, giới hạn CPU concurrency | Tạo thêm retry hoặc busy loop |
| Heap/GC | Giới hạn payload, giảm cache admission, pause batch, shed allocation-heavy path | Tạo response/fallback object lớn |
| DB pool | Giảm DB concurrency, từ chối query phụ, giảm transaction duration | Retry acquire pool |
| Executor/thread | Bounded queue, admission control, giảm blocking tasks | Queue vô hạn |
| Socket/FD | Giảm connection churn, đóng stream, giới hạn outbound fan-out | Tạo connection mới không kiểm soát |
| Network/dependency | Circuit breaker, rate limit, cache/fallback | Fan-out và hedging thêm |
| Disk/file I/O | Pause export/batch, giới hạn file handles và I/O concurrency | Tạo thêm temporary file |

Nếu nhiều resource cùng bão hòa, áp dụng policy kết hợp theo severity. Đừng chỉ xử lý resource đầu tiên phát hiện nếu một action làm bottleneck khác tăng mạnh.

## 10. Admission control và load shedding

Admission control quyết định có nhận operation mới hay không. Quyết định nên được đưa ra trước khi request chiếm nhiều resource.

Các yếu tố:

- Current mode.
- Priority.
- Estimated resource cost.
- Remaining deadline.
- Tenant quota.
- In-flight count/bytes.
- Dependency health.
- Queue capacity và oldest age.

Ví dụ logic:

~~~text
if request.isCancelled or request.deadlineExpired:
    reject(EXPIRED)

if mode == CRITICAL and request.priority > P1:
    reject(OVERLOADED)

if inFlightBytes + request.estimatedBytes > byteBudget:
    reject(CAPACITY)

if dependencyBreaker.isOpen and request.requiresDependency:
    useAllowedFallbackOrReject()

admit(request)
~~~

Đây là pseudocode. estimatedBytes cần được kiểm tra giới hạn và không được tin hoàn toàn từ client. Ước lượng server-side hoặc áp dụng maximum payload.

### Reject sớm tốt hơn giữ request vô vọng

Nếu queue wait dự kiến là 5 giây nhưng request còn 1 giây deadline, enqueue chỉ giữ payload và context rồi timeout. Có thể từ chối ngay hoặc route sang durable async workflow nếu contract hỗ trợ.

### Error contract

Khi shed load:

- Dùng mã lỗi/HTTP status nhất quán.
- Có retryability hint phù hợp.
- Có Retry-After khi biết thời điểm có thể thử lại.
- Không yêu cầu caller retry ngay lập tức.
- Không trả success giả cho operation chưa chạy.
- Không lộ thông tin nội bộ về tài nguyên hoặc tenant khác.

## 11. Cô lập resource bằng bulkhead

Bulkhead tách capacity để một workload không chiếm hết resource của workload khác.

Ví dụ:

- Executor riêng cho core request và background job.
- DB pool riêng cho read-heavy và write-critical path nếu database capacity cho phép.
- Semaphore riêng cho từng dependency.
- Quota per tenant.
- Queue riêng theo priority.
- CPU/memory limit theo container hoặc process.
- Network client pool riêng cho dependency quan trọng.

### Pool riêng cần tính tổng capacity

Tách pool không tạo thêm database capacity. Nếu DB chỉ chịu 100 connection, tạo hai pool 100 connection có thể làm backend nhận 200 connection. Tổng quota phải nằm trong budget của database.

### Bulkhead theo dependency

Nếu service gọi A, B, C:

- A có semaphore và timeout riêng.
- B có pool và circuit breaker riêng.
- C có concurrency nhỏ hơn theo rate limit.

Khi B chậm, worker chờ B không được chiếm toàn bộ worker dành cho A và C.

### Bulkhead theo priority

Dành một phần capacity cho P0/P1. Không để P3/P4 sử dụng toàn bộ semaphore hoặc connection pool trước khi core request đến.

Reserved capacity phải được tính thực tế; reserve quá lớn làm utilization thấp và throughput giảm.

## 12. Giới hạn concurrency và queue

Concurrency limit kiểm soát số operation đang chạy. Queue limit kiểm soát số operation đang chờ. Cần giới hạn cả count lẫn bytes nếu payload size biến động.

~~~mermaid
flowchart TD
    A[Incoming request] --> B[Priority admission]
    B --> C{Reserved capacity available?}
    C -- Yes --> D[Core worker]
    C -- No --> E{Optional capacity available?}
    E -- Yes --> F[Optional worker]
    E -- No --> G[Reject or defer by policy]
    D --> H[Release permit]
    F --> H
~~~

### Bounded queue

- Đặt capacity theo memory budget và deadline.
- Theo dõi oldest item age.
- Loại bỏ task đã hết deadline trước khi chạy.
- Khi đầy, reject hoặc pause intake.
- Không dùng queue vô hạn để che giấu thiếu worker.

### Queue age quan trọng hơn depth đơn thuần

Queue depth 1.000 có thể ổn nếu worker xử lý nhanh; queue depth 50 có thể nguy hiểm nếu mỗi task mất 30 giây và deadline là 2 giây. Theo dõi cả depth, age và service time.

### Weighted permits

Nếu operation có chi phí khác nhau, dùng weighted semaphore/quota theo estimated CPU units, bytes hoặc fan-out count. Giới hạn maximum weight để một request không chiếm toàn bộ capacity bất hợp lý.

## 13. Degradation khi CPU bão hòa

Khi CPU là bottleneck:

- Tắt recommendation, ranking hoặc analytics inline.
- Giảm số item phải sort/transform.
- Giảm JSON expansion và response enrichment.
- Giới hạn concurrency của CPU-heavy work.
- Pause batch, compression hoặc report generation không cấp thiết.
- Giảm log ở mức debug/trace.
- Tránh retry nhanh và polling busy loop.
- Giữ một phần CPU cho event loop, cleanup, health và control path.

Không giảm concurrency một cách mù quáng. Nếu workload đang I/O-bound, giảm worker có thể làm throughput thấp hơn mà CPU vẫn rảnh. Xác định runnable queue, throttling và CPU time theo operation trước khi thay đổi.

### Cẩn thận với log khi sự cố

Log mỗi lần retry hoặc mỗi request bị shed có thể tạo thêm CPU, allocation và I/O. Dùng rate-limited logging, aggregation và counter. Không tắt toàn bộ error log cần cho điều tra.

## 14. Degradation khi heap/GC bão hòa

Khi heap live set hoặc GC pressure tăng:

- Dừng admission cho payload quá lớn.
- Giảm concurrency của request tạo object graph lớn.
- Giảm cache admission hoặc hạ cache budget theo policy an toàn.
- Pause report/export và batch.
- Giới hạn response size và decompression.
- Tránh copy payload nhiều lần.
- Bỏ optional enrichment sớm.
- Giải phóng stream, buffer và reference khi không còn dùng.

### Không tạo fallback đắt hơn request gốc

Nếu service đang thiếu heap, không tạo một JSON error response khổng lồ hoặc serialize toàn bộ diagnostic context. Dùng response nhỏ, pre-defined và ít allocation.

### Heap gần OOM cần hành động sớm

Khi live set gần Xmx, mode CRITICAL cần được kích hoạt trước khi process không còn khả năng allocate. Không đợi OutOfMemoryError rồi mới chạy controller. Có thể dùng GC/heap metrics và allocation pressure để phát hiện sớm.

### Off-heap và container memory

Heap còn dư không có nghĩa process còn memory. Direct buffer, native memory, metaspace, thread stack và socket buffer cũng tiêu thụ container limit. Degradation phải xem RSS/container memory và BufferPoolMXBean khi ứng dụng dùng off-heap.

## 15. Degradation khi thread hoặc executor bão hòa

Các hành động:

- Pause intake vào executor đầy.
- Reject task optional.
- Dùng executor riêng cho blocking I/O và CPU work.
- Giới hạn task blocking đồng thời.
- Hủy task đã hết deadline nếu chưa bắt đầu.
- Không submit retry vào cùng queue đang đầy.
- Dùng timeout cho lock, semaphore và pool acquire.
- Kiểm tra blocked thread và lock contention.

Virtual thread giảm chi phí tạo thread nhưng không làm dependency capacity tăng. Vẫn phải giới hạn DB connection, remote concurrency và queue.

### Không dùng CallerRunsPolicy một cách mù quáng

CallerRunsPolicy có thể tạo backpressure hữu ích trong một số executor, nhưng nếu caller là event loop, broker thread hoặc HTTP acceptor, chạy blocking task trên caller có thể làm nghẽn cả tầng nhận request. Chọn rejection policy theo thread ownership.

## 16. Degradation khi connection pool bão hòa

Khi DB hoặc HTTP pool có pending borrower:

- Giảm concurrency của endpoint dùng pool đó.
- Tắt truy vấn phụ và fan-out optional.
- Giới hạn transaction duration.
- Từ chối sớm request không còn deadline.
- Dùng cache có freshness hợp lệ cho read path.
- Mở circuit breaker khi dependency thực sự unhealthy.
- Không retry acquire connection khi pool đã saturated.
- Không tăng max pool size nếu database/server không có capacity.

### Không giữ connection trong lúc chờ feature phụ

Thực hiện DB transaction cốt lõi, commit và trả connection trước khi gọi service phụ nếu nghiệp vụ cho phép. Tránh giữ DB connection trong khi chờ network response dài.

### Connection reserve

Có thể dành quota cho critical operation, nhưng cần kiểm soát tổng connection trên mọi pool và replica. Pool riêng chỉ hữu ích nếu backend capacity được phân bổ rõ ràng.

## 17. Degradation khi network/socket bão hòa

Các hành động:

- Giảm outbound fan-out.
- Tắt enrichment từ dependency optional.
- Giới hạn response body bytes.
- Giảm connection churn bằng keep-alive/pooling đúng cách.
- Đóng response body và stream đúng lifecycle.
- Giới hạn số socket/connection theo dependency.
- Tạm dừng upload/export lớn.
- Giảm polling và retry.
- Dùng cache/fallback có kiểm soát.

Nếu FD tăng nhanh, xác minh leak và connection lifecycle. Degradation giảm intake nhưng không thay thế việc đóng resource bị leak.

## 18. Fallback và stale cache phải giữ correctness

Fallback có thể giữ core path sống khi dependency phụ bị lỗi, nhưng cần contract rõ.

Ví dụ:

- Product description có thể dùng cache cũ tối đa 10 phút.
- Recommendation có thể bỏ qua và trả danh sách mặc định.
- Feature analytics có thể defer.
- Authorization không được dùng cache stale vượt freshness requirement.
- Balance/payment state không được thay bằng dữ liệu stale nếu có thể gây sai nghiệp vụ.

### Phân loại fallback

- **Exact fallback:** dữ liệu dự phòng tương đương theo correctness contract.
- **Stale fallback:** dữ liệu cũ trong maximum stale age.
- **Reduced response:** bỏ trường hoặc feature optional.
- **Unavailable:** từ chối khi không thể trả kết quả đúng.

Response cần biểu thị degradation khi caller phải biết một phần nội dung bị bỏ hoặc dùng dữ liệu cũ. Không che giấu stale result trong luồng yêu cầu dữ liệu mới nhất.

### Fallback không được gọi lại dependency đang lỗi

Một fallback gọi cùng DB/service qua một đường khác có thể tạo thêm tải. Kiểm tra resource cost và dependency graph của fallback.

## 19. Multi-tenant và fairness

Một tenant hoặc client noisy có thể tiêu thụ phần lớn CPU, connection và queue. Khi đó degradation toàn service làm tenant khỏe bị ảnh hưởng theo.

Dùng:

- Per-tenant request rate.
- Per-tenant concurrency.
- Queue partition hoặc weighted fair queue.
- Per-tenant bytes/payload budget.
- Quota cho background jobs.
- Priority class với reserved capacity.
- Circuit breaker/quota riêng cho tenant integration nếu phù hợp.

Không tạo metric label theo raw tenant ID nếu cardinality lớn. Dùng aggregation hoặc top-N reporting có giới hạn.

### Fairness và priority

Priority không nên đồng nghĩa một tenant luôn thắng. Kết hợp priority với quota, weighted fair scheduling và starvation protection. Một công việc P3 có thể được defer nhưng không bị bỏ đói vô thời hạn khi hệ thống phục hồi.

## 20. Bảo vệ control plane và capacity dự phòng

Trong CRITICAL, ứng dụng vẫn cần đủ resource để:

- Trả health/status tối thiểu.
- Ghi metrics và log rate-limited.
- Nhận shutdown signal.
- Đóng socket và trả connection.
- Rollback transaction.
- Hoàn tất cleanup.
- Thực hiện recovery probe có giới hạn.

Dành headroom cho control path. Nếu mọi thread, queue và connection đều được cấp cho business traffic, ứng dụng có thể không còn khả năng tự phục hồi hoặc shutdown sạch.

### Không để degradation controller phụ thuộc vào resource đang cạn

- Monitor chạy trên scheduler/executor riêng với capacity nhỏ.
- State transition không cần allocation lớn.
- Policy snapshot được chuẩn bị trước và đọc nhanh.
- Không gọi JMX/heap dump hoặc truy vấn database nặng trong mỗi request.
- Không publish metric với hàng nghìn label mới khi mode đổi.
- Không thực hiện đồng loạt cache clear hoặc reconnect khi vừa chuyển RECOVERING.

Control path cũng cần timeout và failure handling riêng.

## 21. State controller: quyết định mode

Controller nhận snapshot metrics theo chu kỳ và quyết định mode. Request path chỉ đọc mode/policy snapshot hiện tại; không tự tính lại toàn bộ metric cho mỗi request.

Một ví dụ severity:

~~~java
enum DegradationMode {
    NORMAL,
    DEGRADED,
    CRITICAL,
    RECOVERING
}

enum Severity {
    OK,
    WARNING,
    CRITICAL
}

record ResourceSignals(
    Severity cpu,
    Severity heap,
    Severity databasePool,
    Severity executorQueue,
    Severity fileDescriptors
) {
    Severity worst() {
        return java.util.stream.Stream.of(
            cpu, heap, databasePool, executorQueue, fileDescriptors
        ).max(java.util.Comparator.comparingInt(Severity::ordinal))
            .orElse(Severity.OK);
    }
}
~~~

Ví dụ dùng record nên cần Java 16 trở lên. Severity cần được tính từ các metric đã được normalize theo resource limit thực tế. Ví dụ heap warning dựa trên live set và GC, database warning dựa trên pending/latency, queue warning dựa trên depth và age.

### Điều kiện chuyển mode

- NORMAL → DEGRADED: warning duy trì đủ cửa sổ.
- DEGRADED → CRITICAL: hard limit hoặc nhiều tín hiệu critical.
- DEGRADED → RECOVERING: mọi tín hiệu quan trọng dưới recovery threshold đủ lâu.
- CRITICAL → RECOVERING: hard limit đã hết và dependency/queue ổn định.
- RECOVERING → NORMAL: mở lại theo từng bước và ổn định đủ thời gian.
- RECOVERING → DEGRADED/CRITICAL: tín hiệu xấu trở lại.

Mode không nên chỉ dựa trên một điểm số trung bình. Một pool exhausted có thể yêu cầu CRITICAL dù CPU và heap còn thấp.

## 22. Java: policy snapshot và request guard

Một pattern hữu ích là tạo immutable policy snapshot cho từng mode. Monitor cập nhật snapshot atomically; request handler đọc một lần khi bắt đầu operation.

~~~java
record DegradationPolicy(
    boolean recommendationsEnabled,
    boolean analyticsEnabled,
    boolean expensiveEnrichmentEnabled,
    int maxResults,
    int maxInFlight,
    boolean allowStaleCache
) {}

record RuntimeModeSnapshot(
    DegradationMode mode,
    DegradationPolicy policy,
    String reason,
    long changedAtEpochMillis
) {}
~~~

Request guard:

~~~java
RuntimeModeSnapshot snapshot = modeProvider.current();

if (snapshot.mode() == DegradationMode.CRITICAL
        && request.priority().isOptional()) {
    throw new ServiceOverloadedException();
}

if (!snapshot.policy().recommendationsEnabled()) {
    response.withRecommendationsSkipped();
} else {
    response.withRecommendations(loadRecommendations());
}
~~~

Đây là ví dụ minh họa. modeProvider.current() nên trả snapshot immutable từ AtomicReference hoặc cơ chế tương đương. Không thay đổi nhiều feature flag rời rạc trong lúc một request đang chạy vì request có thể đọc một nửa policy cũ và một nửa policy mới.

### Cập nhật snapshot atomically

~~~java
private final AtomicReference<RuntimeModeSnapshot> current =
    new AtomicReference<>(initialSnapshot);

void publish(RuntimeModeSnapshot next) {
    current.set(next);
}

RuntimeModeSnapshot current() {
    return current.get();
}
~~~

Tạo snapshot hoàn chỉnh trước khi publish. Chỉ một controller hoặc một cơ chế đồng bộ được quyền quyết định transition; tránh nhiều monitor cùng ghi mode trái ngược.

### Không thực hiện blocking work trong mode lookup

Mode lookup nên là một atomic read hoặc truy cập cache nhỏ. Không query database, JMX remote hoặc metrics backend trên request path để quyết định có degrade hay không.

## 23. Áp dụng policy mà không làm sai semantics

Khi tắt hoặc giảm một feature:

- Xác định field nào optional và field nào bắt buộc.
- Giữ nguyên authorization và validation.
- Không bỏ qua transaction invariant.
- Không trả response thành công nếu core side effect chưa hoàn tất.
- Ghi rõ feature nào bị bỏ nếu API yêu cầu minh bạch.
- Giữ idempotency key và correlation context.
- Không làm thay đổi thứ tự event hoặc business state ngoài contract.

Ví dụ một trang product có thể bỏ recommendation nhưng vẫn trả product data. Một payment operation không được bỏ bước fraud/risk check bắt buộc chỉ vì CPU cao; thay vào đó có thể từ chối sớm hoặc route sang một path đã được phê duyệt.

Degradation policy phải được review cùng chủ sở hữu nghiệp vụ, không chỉ do đội runtime tự quyết định.

## 24. RECOVERING: mở lại từng phần

Khi metrics xuống dưới recovery threshold, không chuyển thẳng sang NORMAL nếu queue vẫn lớn hoặc dependency vừa phục hồi.

Một recovery sequence:

1. Dừng load shedding nghiêm trọng nhưng vẫn giữ quota thấp.
2. Bật lại một nhóm feature optional ít tốn resource.
3. Quan sát CPU, heap, queue age và dependency latency.
4. Tăng concurrency từng bước nhỏ.
5. Bật lại background job theo batch nhỏ.
6. Chỉ tăng retry budget sau khi dependency ổn định.
7. Xác nhận error rate và p99 nằm trong SLO.
8. Chuyển NORMAL sau hold-down period.

### Tránh recovery storm

Nếu mọi instance cùng mở cache refresh, reconnect, retry và consumer intake cùng lúc, dependency có thể quá tải lần nữa.

Dùng jitter cho recovery probe, rollout theo instance/partition và giới hạn warm-up concurrency. Recovery là một quá trình có tải, không phải thao tác bật tất cả cờ trong một lần.

## 25. Phân biệt local mode và cluster mode

Một process có thể chuyển DEGRADED vì heap riêng của nó cao, trong khi các replica khác vẫn khỏe. Một dependency dùng chung có thể khiến toàn cluster cần giảm traffic.

Có thể kết hợp:

- **Local mode:** phản ánh heap, thread, FD, executor và pool local.
- **Dependency mode:** phản ánh health/capacity của một dependency.
- **Cluster policy:** điều phối rate/concurrency tổng trên nhiều replica.
- **Global emergency mode:** được control plane bật khi có sự cố diện rộng.

Không để một instance local tự tuyên bố toàn cluster CRITICAL nếu chỉ resource riêng của nó bị leak. Ngược lại, không để mọi instance độc lập retry một dependency đang outage mà không có shared budget.

### Tổng quota qua nhiều replica

Nếu mỗi instance được phép 100 outbound requests đồng thời và có 20 replica, dependency có thể nhận 2.000 requests. Giới hạn local cần được quy đổi thành cluster budget hoặc quota theo replica count.

Khi autoscaling, tính lại capacity để thêm replica không vô tình tăng tải vào dependency đã bão hòa.

## 26. Observability cho degradation mode

Dashboard nên hiển thị mode hiện tại, nguyên nhân và resource signal.

### Mode transitions

- Current mode.
- Time in mode.
- Transition count.
- Transition reason/resource.
- Trigger và recovery threshold.
- Policy version/config version.
- Manual override state và expiry.

### Resource signals

- CPU usage/throttling.
- Heap live set/GC pause/allocation.
- Thread/executor active/queue/rejection.
- DB/HTTP pool active/pending/acquire latency.
- Queue depth/oldest age/bytes.
- FD/socket usage.
- Container memory/RSS.

### Degradation outcome

- Requests admitted/rejected/deferred.
- Requests theo priority.
- Feature disable/degrade count.
- Cache stale served count và age.
- Fallback success/failure.
- Retry suppressed count.
- Background work paused/resumed.
- Core throughput và p95/p99.
- Error rate trước/trong/sau degradation.

### Cardinality

Không gắn request ID, raw key hoặc user ID vào metric labels. Dùng service, endpoint template, priority, resource class, mode và reason đã chuẩn hóa. Có thể lưu chi tiết trong log/trace có sampling và quyền truy cập phù hợp.

## 27. Alert theo tác động, không chỉ theo mode

Mode DEGRADED không nhất thiết là incident nếu policy đang hoạt động và core SLO vẫn đạt. Ngược lại, NORMAL nhưng queue age và p99 xấu có thể là dấu hiệu controller chưa phát hiện đúng.

Alert nên xét:

- Core SLO bị vi phạm.
- CRITICAL kéo dài.
- DEGRADED kéo dài bất thường.
- Mode transition dao động liên tục.
- Rejection rate vượt budget.
- Queue oldest age tăng.
- Recovery không tiến triển.
- Fallback failure hoặc stale age vượt giới hạn.
- Control path không phản hồi.

Gắn alert với action runbook. Tránh alert mỗi lần mode chuyển trong một burst.

## 28. Manual override và feature flag

Manual override hữu ích khi operator cần tắt một feature trước khi metrics tự kích hoạt hoặc giữ degradation trong thời gian điều tra.

Cần có:

- Quyền thay đổi và audit log.
- Lý do/incident reference.
- Expiry hoặc thời gian tự hết hiệu lực.
- Phân biệt auto mode và manual override.
- Cơ chế emergency override có thứ tự ưu tiên.
- Kiểm tra cấu hình hợp lệ trước khi publish.
- Khả năng rollback.

Không để manual override vô thời hạn mà không có owner. Không cho phép override bật lại feature đang bị hard safety limit chặn.

## 29. Quy trình vận hành khi vượt ngưỡng

Khi service chuyển DEGRADED hoặc CRITICAL:

1. Xác định resource signal đã kích hoạt mode.
2. Kiểm tra mode transition và policy version.
3. So sánh core throughput, latency và error rate trước/sau degrade.
4. Xem queue age, pending acquire và in-flight bytes.
5. Xác định feature hoặc workload đang tiêu thụ resource.
6. Kiểm tra retry amplification và downstream health.
7. Giữ hoặc tăng mức shedding nếu core SLO vẫn xấu.
8. Không tăng pool/concurrency trước khi xác minh backend còn capacity.
9. Nếu có leak, bắt đầu cleanup/rolling restart theo runbook thay vì chỉ tăng threshold.
10. Khi resource phục hồi, dùng RECOVERING và mở lại từng nhóm feature.
11. Xác nhận queue drain, p99 và dependency health trước NORMAL.
12. Ghi lại trigger, duration, action và hiệu quả để hiệu chỉnh threshold.

### Ví dụ: DB pool bão hòa

Triệu chứng:

- Active connections gần max.
- Pending borrowers tăng.
- Acquire p99 tăng.
- Core write latency tăng.
- Report endpoint giữ connection lâu.

Hành động:

- Tạm dừng report/export.
- Giới hạn concurrency của endpoint read-heavy.
- Đảm bảo transaction ngắn và trả connection sớm.
- Không retry pool acquire.
- Giữ quota cho core write.
- Theo dõi pending về 0 và acquire p99 giảm.
- Chỉ mở lại report với concurrency thấp trong RECOVERING.

### Ví dụ: heap/GC pressure

Triệu chứng:

- Live set sau GC tăng.
- Old-gen occupancy cao.
- GC pause và concurrent GC CPU tăng.
- Large payload endpoint có allocation rate lớn.

Hành động:

- Giảm hoặc từ chối payload lớn.
- Pause export/batch.
- Hạn chế cache admission và refresh.
- Tắt optional enrichment.
- Giữ response fallback nhỏ.
- Thu thập heap/JFR theo quy trình khi còn đủ headroom.
- Kiểm tra leak và retained object graph.

## 30. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ dùng CPU utilization | Bỏ sót pool/queue đã bão hòa | Đo saturation và wait time |
| Một ngưỡng cho mọi resource | Trigger quá sớm hoặc quá muộn | Baseline theo resource và SLO |
| Chuyển mode ngay theo một spike | Mode dao động | Consecutive windows và hysteresis |
| Chỉ có boolean degraded | Không phân biệt mức độ | State machine có policy rõ |
| Tắt mọi feature cùng lúc | Mất core functionality | Priority và dependency map |
| Degrade nhưng vẫn nhận queue vô hạn | Heap tiếp tục tăng | Admission và bounded queue |
| Fallback gọi cùng dependency lỗi | Tăng tải thêm | Kiểm tra fallback dependency |
| Dùng stale cache không giới hạn | Sai dữ liệu nghiệp vụ | Maximum stale age và version |
| Retry khi pool đã exhausted | Thêm waiter và tải | Fail fast/backpressure |
| Tách pool nhưng tăng tổng quota | Backend quá tải | Tính tổng capacity |
| Virtual thread thay thế concurrency limit | Quá nhiều request cùng chờ | Giới hạn downstream resource |
| Dùng CallerRuns trên event loop | Chặn đường nhận request | Rejection policy đúng thread owner |
| Không reserve control path | Không health/shutdown được | Dành headroom |
| Mọi replica recovery cùng lúc | Recovery storm | Jitter và staged rollout |
| Manual override không expiry | Degradation bị quên bật lại | Audit, owner và TTL |
| Alert chỉ theo mode | Nhiễu hoặc bỏ lỡ SLO | Alert theo impact và duration |
| Chỉ mở lại feature khi CPU giảm | Queue/pool vẫn chưa hồi phục | RECOVERING theo nhiều signal |

## 31. Kiểm thử chế độ suy giảm

Không chỉ kiểm thử hàm tính threshold. Cần kiểm tra hành vi end-to-end khi resource thật sự bão hòa.

### State transition tests

- NORMAL vào DEGRADED sau đủ cửa sổ warning.
- Một spike ngắn không đổi mode.
- Hard limit chuyển CRITICAL ngay theo policy.
- Hysteresis ngăn chuyển qua lại.
- RECOVERING quay lại DEGRADED khi signal xấu.
- Hold-down đủ lâu mới về NORMAL.
- Manual override có expiry và audit.

### Resource saturation tests

- CPU throttling.
- Heap live set cao và allocation burst.
- DB pool pending/exhaustion.
- Executor queue full.
- FD/socket gần limit.
- Large payload/decompression.
- Slow dependency và connection reset.
- Queue oldest age vượt deadline.

### Behavior tests

- P0/P1 vẫn có reserved capacity.
- P3/P4 bị defer hoặc reject đúng policy.
- Feature optional được tắt mà core result vẫn đúng.
- Fallback không gọi dependency đang lỗi.
- Stale cache không vượt maximum age.
- Retry bị giảm khi dependency quá tải.
- Cleanup và shutdown vẫn hoạt động trong CRITICAL.
- RECOVERING không tạo reconnect/cache refresh storm.

### Load và chaos tests

- Tăng traffic theo ramp và burst.
- Làm chậm một dependency trong khi dependency khác vẫn khỏe.
- Kill một replica khi queue đang cao.
- Restart nhiều replica theo từng đợt.
- Làm cạn một pool nhưng giữ các pool khác bình thường.
- Kiểm tra multi-tenant noisy neighbor.
- Đo core SLO, rejection và resource headroom qua từng mode.

Đặt tiêu chí pass định lượng: core p99, error rate, maximum heap, pool pending, queue age, thời gian chuyển mode và thời gian recovery. Không chỉ đánh dấu pass vì mode đã chuyển.

## 32. Checklist thiết kế

- [ ] Mỗi resource quan trọng có metric utilization và saturation.
- [ ] Ngưỡng được hiệu chỉnh theo quota, baseline và SLO.
- [ ] Hard limit có đường chuyển CRITICAL nhanh.
- [ ] Có hysteresis, dwell time và recovery hold-down.
- [ ] Có state machine với policy cho từng mode.
- [ ] Operation được phân loại theo priority và resource cost.
- [ ] P0/P1 có reserved capacity hợp lý.
- [ ] Admission control chạy trước khi cấp phát nhiều resource.
- [ ] Queue giới hạn count, bytes và oldest age.
- [ ] Bulkhead cô lập dependency và workload.
- [ ] Tổng pool quota phù hợp backend capacity.
- [ ] Fallback có correctness/freshness contract.
- [ ] Retry bị hạn chế trong DEGRADED/CRITICAL.
- [ ] Control plane và cleanup có resource reserve.
- [ ] Policy snapshot được publish atomically.
- [ ] Manual override có audit và expiry.
- [ ] RECOVERING mở lại từng phần và có jitter.
- [ ] Metrics có transition reason và outcome.
- [ ] Alert theo core SLO và thời gian ở mode.
- [ ] Có load/chaos test cho trigger, degrade và recovery.

## Kết luận

Chế độ suy giảm giúp ứng dụng giữ các luồng nghiệp vụ quan trọng khi CPU, heap, thread, pool, queue hoặc network tiến gần bão hòa. Để làm được điều đó, hệ thống phải đo saturation và wait time, đặt ngưỡng theo baseline/SLO, phân loại operation theo priority và chọn hành động giảm tải phù hợp resource đang nghẽn.

Một state machine có hysteresis tránh dao động; bulkhead, bounded queue và admission control giữ một phần capacity cho core path; fallback phải tuân thủ freshness và correctness; retry cần bị giới hạn khi dependency đang quá tải. Controller nên cập nhật policy snapshot atomically và không phụ thuộc vào resource đang cạn để tự vận hành.

Khi tín hiệu phục hồi, mở lại từng phần trong RECOVERING, theo dõi queue, latency và dependency rồi mới về NORMAL. Degradation chỉ có ích khi core SLO được bảo vệ, resource pressure thực sự giảm và hệ thống có thể phục hồi mà không tạo thêm một đợt tải mới.

