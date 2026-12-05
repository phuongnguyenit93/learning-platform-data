# Load shedding theo mức bão hòa và độ ưu tiên công việc

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Khi lượng công việc đến vượt khả năng xử lý, queue, thread, connection, memory và downstream bắt đầu bão hòa. Nếu service vẫn nhận mọi request, thời gian chờ tăng, timeout và retry khuếch đại tải, cuối cùng cả request quan trọng lẫn best-effort đều thất bại.

**Load shedding** là chủ động từ chối, trì hoãn, bỏ hoặc giảm một phần công việc khi capacity không đủ. Chính sách tốt dựa trên mức bão hòa của từng tài nguyên và độ ưu tiên của workload, bảo vệ phần năng lực cần thiết cho request quan trọng, đồng thời giữ các hard limit để process không cạn tài nguyên.

## 1. Load shedding là gì?

Load shedding là cơ chế giảm tải có chủ đích khi hệ thống tiến gần hoặc vượt capacity bền vững. Thay vì để mọi request cùng chờ và timeout muộn, service chọn công việc nào được nhận, công việc nào bị từ chối hoặc giảm chất lượng.

Các hành động thường dùng:

- Reject request mới trước khi đọc body hoặc cấp phát resource lớn.
- Drop hoặc coalesce background task có thể chạy lại.
- Tắt tính năng phụ trợ như prefetch, recommendation hoặc enrichment.
- Giảm batch size, concurrency hoặc số nhánh fan-out.
- Pause consumer hoặc giảm prefetch từ broker.
- Hủy task đã hết deadline hoặc đã stale.
- Giữ một phần capacity cho workload critical.

Load shedding không phải biện pháp chữa mọi sự cố. Nếu nguyên nhân là memory leak, deadlock, FD leak hoặc lỗi cấu hình, shedding có thể giảm triệu chứng nhưng cần điều tra nguyên nhân gốc.

## 2. Phân biệt saturation, overload và failure

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| Healthy | Có headroom và latency ổn định | Queue thấp, pool còn idle, CPU chưa bị throttling |
| Saturation | Một resource tiến gần capacity; latency bắt đầu nhạy với tải | Connection pool pending tăng, GC pressure tăng |
| Overload | Arrival rate vượt service rate hoặc hard budget đã cạn | Queue đầy, reject tăng, request timeout |
| Failure | Thành phần không thể phục vụ hoặc đã mất tính đúng đắn | OOM, process crash, dependency unavailable |

Saturation thường xuất hiện trước overload. Load shedding nên bắt đầu ở vùng có thể dự đoán, trước khi hard limit bị chạm. Đợi tới OOM hoặc hết file descriptor mới shed là quá muộn.

## 3. Bão hòa là đa chiều

Không dùng một chỉ số CPU để quyết định toàn bộ. Service có thể CPU thấp nhưng connection pool đã đầy; hoặc CPU cao nhưng queue vẫn thấp và latency ổn định.

| Tài nguyên/tín hiệu | Dấu hiệu bão hòa | Hành động shedding phù hợp |
|---|---|---|
| CPU/container quota | CPU throttling, runnable queue và service time tăng | Giảm CPU-heavy jobs, batch và fan-out |
| Heap/GC | Heap headroom thấp, allocation rate/GC pause tăng | Từ chối payload lớn, giảm decode concurrency, bỏ cache warm-up |
| Direct/native memory | Direct buffer/RSS tăng, allocation thất bại | Giảm streaming/decode concurrency, giới hạn buffer bytes |
| Threads/executor | Active worker đạt cap, queue age tăng | Reject/defer task, pause producer |
| Connection pool | Pending acquire và wait time tăng | Giảm downstream concurrency, shed request phụ thuộc pool |
| Socket/FD | FD gần limit, connect failures tăng | Ngừng connection creation, giới hạn long-lived sessions |
| Disk/temp files | Disk/inode headroom thấp | Từ chối upload/export, cleanup file tạm |
| Downstream | p95/p99, 429/503, error rate tăng | Mở circuit breaker, giảm fan-out/retry |
| Queue/backlog | Oldest task age và queued bytes tăng | Drop stale/best-effort, reject work mới |

Chọn tín hiệu phản ánh bottleneck thật. Ví dụ CPU utilization thấp không chứng minh còn capacity nếu worker threads đang chờ database hoặc connection pool.

## 4. Hard limit và soft threshold

Phân biệt:

- **Hard limit:** giới hạn không được vượt, ví dụ max direct bytes, max open files, max connections hoặc queue capacity.
- **Soft threshold:** ngưỡng cảnh báo/điều tiết trước hard limit, ví dụ queue utilization 70% hoặc heap headroom giảm.
- **Recovery threshold:** mức thấp hơn soft threshold dùng để tắt chế độ shedding sau khi hệ thống ổn định.

Soft threshold tạo khoảng headroom để phản ứng. Hard limit vẫn phải được kiểm tra ngay cả khi adaptive controller không hoạt động.

Ví dụ minh họa, không phải mặc định cho mọi service:

| Saturation level | Điều kiện ví dụ | Policy |
|---|---|---|
| Normal | Queue dưới 60%, p99 ổn định, heap/FD còn headroom | Nhận workload theo quota bình thường |
| Elevated | Queue 60–75% hoặc một dependency latency tăng | Giảm best-effort và prefetch, giữ critical |
| High | Queue trên 75%, pool pending tăng, GC pressure rõ | Reject bulk, giảm concurrency và fan-out |
| Critical | Queue gần đầy, heap/FD headroom rất thấp hoặc dependency liên tục 503 | Chỉ nhận critical nếu còn hard capacity; fail fast phần còn lại |
| Recovery | Metric xuống dưới ngưỡng phục hồi đủ lâu | Mở tải dần, không bật toàn bộ cùng lúc |

Không dùng một ngưỡng phần trăm chung cho mọi resource. Queue utilization 80% có thể chấp nhận với task nhỏ; direct memory 80% của giới hạn container có thể cần phản ứng sớm hơn.

## 5. Xác định saturation state bằng nhiều tín hiệu

Một controller có thể tổng hợp các tín hiệu:

- Queue depth, queued bytes và oldest task age.
- Arrival rate so với completion/dequeue rate.
- Active workers, runnable threads và executor rejection.
- Heap headroom, GC pause, allocation rate và RSS.
- Direct/native memory và buffer allocation failure.
- Connection pool active/idle/pending, acquire wait và timeout.
- CPU throttling, disk usage, FD count và downstream error.
- End-to-end p95/p99 và deadline exceeded rate.

Không cộng trực tiếp các metric khác đơn vị thành một điểm số tùy tiện. Có thể chuẩn hóa từng metric theo capacity, đặt rule theo từng resource, sau đó chọn mức bão hòa cao nhất hoặc dùng policy có trọng số đã được load test.

### Ưu tiên tín hiệu gần hard failure

Hard capacity indicators như queue full, direct allocation failure, FD gần giới hạn hoặc connection pool cạn cần quyền kích hoạt shedding ngay. Latency và error rate là tín hiệu sớm hữu ích nhưng có thể chịu ảnh hưởng từ traffic mix hoặc downstream.

## 6. Các mức overload và hành động theo lớp

Một policy nhiều mức giúp giảm tải theo thứ tự có kiểm soát:

1. **Normal:** tất cả workload được nhận theo rate/concurrency/byte quota.
2. **Elevated:** tắt prefetch, speculative work và cache refresh không thiết yếu; giảm background concurrency.
3. **High:** reject bulk jobs, giảm batch size/fan-out, giới hạn request payload lớn và hạ concurrency theo destination.
4. **Critical:** chỉ giữ workload thiết yếu trong hard capacity; từ chối nhanh normal/bulk/best-effort, mở breaker cho dependency đã lỗi.
5. **Recovery:** khôi phục từng lớp với rate ramp-up, jitter và theo dõi metric.

Thứ tự phải dựa trên business semantics. Một hệ thống thanh toán có thể ưu tiên command xác nhận giao dịch hơn báo cáo; hệ thống telemetry có thể ưu tiên dữ liệu mới hơn dữ liệu cũ; API tìm kiếm có thể giảm số kết quả hoặc bỏ enrichment.

## 7. Phân loại độ ưu tiên công việc

Định nghĩa workload class rõ ràng, có owner và SLA:

| Priority class | Ví dụ | Khi overload |
|---|---|---|
| P0 – Critical | Xác nhận giao dịch, thao tác an toàn cốt lõi, control-plane health | Giữ headroom; chỉ reject khi hard limit hoặc deadline không thể đáp ứng |
| P1 – High | API chính có SLA nghiêm ngặt | Duy trì quota ưu tiên; giảm concurrency khi cần |
| P2 – Normal | Request nghiệp vụ thông thường | Áp rate/concurrency cap; reject khi saturation cao |
| P3 – Bulk | Export, batch, reindex, import lớn | Defer, pause hoặc reject sớm |
| P4 – Best effort | Prefetch, cache warming, speculative work | Drop/coalesce trước tiên |

Không gán mọi request quan trọng vào P0. Nếu tất cả đều critical, priority không còn ý nghĩa và hệ thống không thể bảo vệ một nhóm nào.

### Priority không vượt qua hard safety limit

Critical workload được ưu tiên trong phần capacity dành cho nó, nhưng không được phép vượt max heap, direct memory, FD hoặc downstream connection limit. Nếu critical traffic vượt capacity bền vững, cần fail fast theo contract và kích hoạt incident response; không thể giải quyết bằng cách bỏ qua hard limits.

## 8. Reserve headroom cho workload quan trọng

Để best-effort không chiếm hết capacity, có thể reserve một phần quota cho P0/P1:

- Worker slots hoặc concurrency permits riêng.
- Byte budget riêng cho payload quan trọng.
- Connection pool/bulkhead riêng cho dependency critical nếu chi phí và isolation phù hợp.
- Queue class riêng có capacity hữu hạn.
- Rate quota tối thiểu được giữ lại cho control-plane/health path.

Headroom phải được tính trong tổng capacity. Nếu tổng worker cap là 100, không thể reserve 30 cho critical rồi đồng thời cho normal dùng 100 như thể đó là hai pool độc lập.

Không tạo pool riêng cho mọi priority nếu chúng gây lãng phí và fragmentation. Có thể dùng shared global hard cap cùng reserved permits và weighted scheduling.

## 9. Load shedding trước khi nhận request

Vị trí tốt nhất để shed thường là trước bước tiêu thụ resource lớn:

```text
Ingress / headers
      |
      v
Cheap validation + identity
      |
      v
Read saturation state + priority
      |
      v
Admission decision
      |
      +---- reject / defer / degrade
      |
      v
Reserve bytes / worker / destination
      |
      v
Read body / allocate / execute
      |
      v
Complete and release
```

Đừng đọc toàn bộ body, giải nén, parse object graph hoặc lấy connection trước rồi mới kiểm tra queue saturation. Với streaming body, có thể tạm dừng đọc upstream khi byte budget hoặc worker capacity không còn.

Authentication và cheap validation vẫn cần thiết để áp dụng đúng tenant/priority policy. Một ingress rate limit nhẹ có thể chạy trước authentication để bảo vệ endpoint xác thực.

## 10. Shedding theo deadline và tuổi backlog

Task hết deadline hoặc đã stale không nên tiếp tục tiêu thụ worker/connection. Khi saturation tăng:

- Reject task mới nếu remaining deadline không đủ queue wait + minimum useful execution + response reserve.
- Bỏ task đã hết TTL trước khi worker bắt đầu.
- Coalesce refresh cùng key để giữ task mới nhất.
- Ưu tiên task có deadline gần nhưng còn đủ thời gian hoàn thành.
- Không ưu tiên mù quáng task có deadline gần nhưng đã không thể hoàn thành.

Queue age thường hữu ích hơn depth đơn lẻ. Một queue 50 task nhưng oldest age 20 giây có thể nguy hiểm hơn queue 500 task vừa được enqueue nếu service throughput cao.

## 11. Drop, reject, defer và coalesce

| Hành động | Ý nghĩa | Dùng khi | Rủi ro cần quản lý |
|---|---|---|---|
| Reject | Không nhận operation mới | Request sync không còn capacity | Caller retry storm nếu không có guidance |
| Drop | Bỏ operation đã được xác định là không cần thiết | Best-effort hoặc dữ liệu có thể tái tạo | Mất dữ liệu nếu semantics phân loại sai |
| Defer | Chuyển việc sang thời điểm sau | Bulk/background có thể chờ | Durable queue/disk có thể đầy |
| Coalesce | Gộp nhiều operation tương đương | Refresh cache, update trạng thái mới nhất | Cần định nghĩa merge semantics |
| Degrade | Trả kết quả ít đầy đủ hơn | Optional enrichment/extra fields | Chất lượng response giảm |
| Cancel | Dừng work đã accepted | Task stale hoặc fan-out không còn cần | Phải cleanup khi consumer thực sự dừng |

Không dùng drop cho payment, audit, command hoặc event quan trọng nếu chưa có durability/idempotency contract. Reject và drop phải được phân biệt trong metric.

## 12. Graceful degradation

Graceful degradation giảm cost của request trong lúc giữ chức năng cốt lõi:

- Bỏ recommendation, personalization hoặc enrichment không bắt buộc.
- Giảm số record, page size hoặc độ chi tiết response.
- Trả cached/stale result nếu freshness contract cho phép.
- Tắt image transformation hoặc preview lớn.
- Giảm fan-out từ nhiều downstream xuống nguồn thiết yếu.
- Dùng summary thay cho full detail.
- Hoãn audit/report phụ trợ sang durable workflow có quota.

Degradation phải được thiết kế trước: caller cần biết trường nào có thể thiếu, dữ liệu có stale không và trạng thái partial được biểu diễn ra sao. Không âm thầm trả response thiếu dữ liệu quan trọng.

### Feature flag cho overload

Feature flag có thể bật/tắt tính năng phụ trợ theo saturation level. Tránh mỗi request tự đọc remote config chậm; cache policy trong process, có fallback an toàn và version rõ. Một flag không nên vô hiệu hóa validation, authorization hoặc invariant dữ liệu.

## 13. Bulkhead theo dependency và workload

Bulkhead chia capacity thành các vùng độc lập để một dependency chậm không chiếm hết thread/connection của service:

- Per-destination semaphore/concurrency limit.
- Executor riêng cho blocking I/O, CPU-heavy work và background tasks.
- Queue riêng hoặc quota riêng cho bulk work.
- Connection pool/client isolation khi dependency có capacity và failure mode khác nhau.

Bulkhead giúp giới hạn blast radius nhưng không làm tăng tổng capacity. Tổng permits, threads, queues, connections và memory của mọi bulkhead vẫn phải nằm trong service budget.

Không tạo một executor riêng cho từng tenant hoặc request. Số executor/queue cũng là resource và có thể trở thành leak/cardinality problem.

## 14. Probabilistic shedding và load shedding theo tỷ lệ

Khi hệ thống tiến gần saturation, có thể từ chối một tỷ lệ request normal thay vì đợi queue chạm hard cap. Ví dụ tăng rejection probability theo queue utilization hoặc latency:

- Dưới soft threshold: không shed theo xác suất.
- Vùng elevated: shed một tỷ lệ nhỏ P2/P3.
- Vùng high: tăng tỷ lệ reject P2, dừng P3/P4.
- Critical: chỉ cho workload được reserve headroom và còn trong hard capacity.

Probabilistic shedding làm giảm đồng bộ rejection ở nhiều replica nếu mỗi instance có random decision, nhưng cần policy nhất quán theo workload và tenant. Với operation có side effect, quyết định reject phải diễn ra trước khi thực hiện side effect; không drop response sau khi đã commit.

Không dùng random shedding thay thế hard cap. Khi resource đã hết, phải từ chối deterministic.

## 15. Hysteresis để tránh bật/tắt liên tục

Nếu chỉ bật shedding khi queue vượt 80% và tắt ngay khi xuống 79%, controller có thể dao động liên tục. Dùng hai ngưỡng:

- Enter high saturation khi metric vượt `T_high` trong một cửa sổ đủ dài hoặc hard signal xuất hiện.
- Exit high saturation khi metric xuống dưới `T_low`, với `T_low < T_high`, và duy trì ổn định trong thời gian recovery.

Ví dụ minh họa: bật high mode khi queue utilization vượt 80% trong 10 giây; chỉ thoát khi dưới 60% liên tục 30 giây. Hard limit như queue full hoặc direct allocation failure có thể kích hoạt ngay. Thời gian và ngưỡng phải được xác định qua load test.

### Smoothing và cooldown

- Dùng EWMA hoặc rolling window để giảm nhiễu.
- Đặt cooldown tối thiểu sau khi đổi state.
- Giới hạn tốc độ thay đổi concurrency/acceptance rate.
- Giữ hard cap ngay cả khi metrics bị mất.
- Khi không có telemetry, dùng fallback conservative thay vì mặc định healthy.

## 16. Saturation state machine

Ví dụ state machine đơn giản:

```text
                 +------------------+
                 |      NORMAL      |
                 +------------------+
                    | soft threshold
                    v
                 +------------------+
                 |     ELEVATED     |
                 +------------------+
                    | high threshold
                    v
                 +------------------+
                 |       HIGH       |
                 +------------------+
                    | critical signal
                    v
                 +------------------+
                 |     CRITICAL     |
                 +------------------+

Recovery uses lower thresholds and a stable observation window:
CRITICAL -> HIGH -> ELEVATED -> NORMAL
```

Không cần state machine phức tạp nếu service nhỏ. Điều quan trọng là transition rõ ràng, policy có thể kiểm thử và mỗi state có action cụ thể.

## 17. Ví dụ policy theo saturation và priority

```java
enum Saturation { NORMAL, ELEVATED, HIGH, CRITICAL }
enum Priority { P0, P1, P2, P3, P4 }
enum Decision { ACCEPT, DEGRADE, DEFER, REJECT }

Decision decide(Saturation state, Priority priority,
                boolean deadlineUsable, boolean hardCapacityAvailable) {
    if (!deadlineUsable || !hardCapacityAvailable) {
        return Decision.REJECT;
    }

    return switch (state) {
        case NORMAL -> Decision.ACCEPT;
        case ELEVATED -> switch (priority) {
            case P0, P1, P2 -> Decision.ACCEPT;
            case P3 -> Decision.DEFER;
            case P4 -> Decision.REJECT;
        };
        case HIGH -> switch (priority) {
            case P0 -> Decision.ACCEPT;
            case P1 -> Decision.DEGRADE;
            case P2 -> Decision.REJECT;
            case P3 -> Decision.DEFER;
            case P4 -> Decision.REJECT;
        };
        case CRITICAL -> priority == Priority.P0
            ? Decision.ACCEPT : Decision.REJECT;
    };
}
```

Đây là policy minh họa, không phải cấu hình production dùng nguyên trạng. `hardCapacityAvailable` phải được kiểm tra bằng reservation nguyên tử; kiểm tra metric rồi allocate sau đó vẫn có race. `DEFER` chỉ hợp lệ nếu có durable queue với quota và deadline phù hợp; nếu không, trả reject. Trong Java phiên bản trước hỗ trợ switch expression, biểu diễn logic bằng switch statement tương đương.

Trong ví dụ này, chỉ P0 có reserved capacity ở trạng thái CRITICAL; P1 bị từ chối cùng các class khác. Policy production có thể cho P1 tiếp tục nếu có reserve riêng còn trống, nhưng phải thể hiện capacity đó trong atomic reservation. Policy thật cũng cần xét tenant quota, destination breaker, estimated cost, deadline remaining và loại side effect. P0 vẫn bị reject khi hard capacity không còn.

## 18. Tránh starvation của workload ưu tiên thấp

Priority queue có thể khiến P3/P4 không bao giờ được xử lý nếu P0/P1 đến liên tục. Tùy semantics, có thể dùng:

- Weighted fair scheduling để mỗi class có share tối thiểu.
- Priority aging để tăng mức ưu tiên theo thời gian chờ.
- Reserved quota cho critical và guaranteed minimum share cho normal.
- Per-class concurrency cap và queue cap.
- Admission theo deadline để bỏ stale work thay vì để chúng chặn queue.

Không để aging đẩy một task stale hoặc không còn deadline lên trước. Fairness chỉ áp dụng trong capacity có thể phân bổ; critical safety traffic có thể được ưu tiên cao hơn nhưng vẫn phải nằm trong hard limit.

## 19. Tenant-aware load shedding

Global saturation có thể do một tenant noisy-neighbor. Trước khi shed toàn hệ thống, xác định tenant/workload đóng góp tải:

- Per-tenant request rate và concurrency.
- Per-tenant in-flight bytes và queue age.
- Cost per request và rejection history.
- Share của tenant trên từng destination.

Có thể shed tenant vượt quota trước khi giảm capacity của tenant khác. Tuy nhiên, không dùng một key có cardinality vô hạn để tạo queue/limiter riêng; dùng shared accounting có giới hạn hoặc quota service. Giữ global cap để một tenant không thể vượt hard limit bằng cách chia nhiều identity.

## 20. Retry suppression trong overload

Retry có thể nhân tải đúng lúc service đang saturation. Load shedding cần đi cùng retry suppression:

- Không retry local admission rejection ngay lập tức.
- Trả `Retry-After` chỉ khi có ước lượng thời điểm thử lại hợp lý.
- Dùng exponential backoff và jitter.
- Giới hạn retry budget theo operation, tenant, destination và fleet.
- Tôn trọng deadline còn lại và idempotency.
- Mở circuit breaker khi downstream liên tục lỗi.

HTTP 429 thường dùng cho quota/rate limit; 503 thường dùng cho service tạm thời thiếu capacity. Client phải có backoff; không để retry storm tạo thêm queue và connection pressure.

## 21. Message broker và background consumer

Khi consumer bị bão hòa, có thể giảm prefetch hoặc pause partition/consumer để broker giữ backlog. Nhưng broker cũng có quota:

- Max message size, retained bytes và retention time.
- Disk quota, replication và dead-letter queue capacity.
- Consumer prefetch/in-flight count và bytes.
- Max redelivery/retry count.
- Poison message handling.

Không ack message trước khi công việc durable hoàn tất nếu contract yêu cầu at-least-once processing. Không pause vô hạn nếu broker retention có giới hạn. Load shedding background work có thể chuyển tải sang broker nhưng phải tính disk và lag budget.

## 22. Autoscaling không thay thế load shedding

Autoscaling tăng replica khi có capacity node và thời gian scale-up cho phép. Nó không phản ứng đủ nhanh với burst vài giây và có thể làm downstream quá tải:

- Replica mới warm-up connection pools và cache.
- Aggregate connection count tăng theo replica count.
- Mọi replica có thể đồng thời mở tải khi scale-out.
- CPU-based scaling có thể tạo feedback loop nếu CPU tăng do TLS/reconnect storm.

Giữ local hard caps và fleet-wide dependency quotas. Dùng rollout pacing, startup jitter và warm-up có giới hạn. Load shedding bảo vệ trong khoảng thời gian autoscaler chưa kịp bổ sung capacity.

## 23. Degrade hoặc shed theo từng stage

Không phải mọi request cần bị từ chối toàn bộ. Có thể giảm cost theo stage:

1. **Ingress:** giới hạn header/body, connection và request rate.
2. **Parse:** giới hạn expanded bytes, depth, item count và decode concurrency.
3. **Queue:** bỏ stale/best-effort, reject task mới.
4. **Execution:** giảm batch size, concurrency và fan-out.
5. **Downstream:** giảm destination concurrency, tắt optional call hoặc mở breaker.
6. **Response:** bỏ enrichment, trả cached/partial result nếu contract cho phép.

Shedding sớm tiết kiệm nhiều resource hơn. Degradation muộn vẫn hữu ích khi phần lớn công việc đã hoàn tất nhưng một enrichment phụ trợ đang chậm.

## 24. Không shed control-plane và cleanup cần thiết

Trong overload, vẫn cần capacity tối thiểu cho:

- Health/readiness và control-plane endpoint.
- Cancellation, shutdown và resource cleanup.
- Metrics/logging tối thiểu phục vụ diagnosis.
- Authentication/authorization cần thiết để bảo vệ service.
- Circuit breaker probe nhỏ và recovery coordination.

Nếu health endpoint cũng bị chặn bởi worker pool đang đầy, orchestrator có thể coi process unhealthy và restart hàng loạt. Dành executor/connection path nhỏ, bounded cho control-plane nhưng không cho nó vượt hard resource cap.

## 25. Observability cho saturation-aware shedding

Theo dõi saturation state, workload class và hành động shedding:

| Metric | Ý nghĩa |
|---|---|
| Saturation state by resource | Resource nào đang elevated/high/critical |
| Accepted/rejected by priority | Tác động policy lên từng class |
| Shed/degraded/deferred count | Hành động đã thực hiện |
| Queue depth/bytes/oldest age | Backlog và độ trễ chờ |
| Active concurrency by class | Workload đang chiếm worker/connection |
| CPU throttling and runnable queue | Áp lực CPU thực tế |
| Heap headroom/GC/direct memory | Áp lực memory |
| Pool pending/acquire wait | Áp lực downstream resource |
| FD/disk headroom | Giới hạn hệ điều hành |
| End-to-end p95/p99/deadline failures | Chất lượng trải nghiệm caller |
| Retry attempts and breaker state | Retry amplification và dependency health |
| Recovery time/state transitions | Thời gian thoát overload và dao động |

Label nên là route class, workload class, destination hoặc tenant tier có cardinality kiểm soát; tránh raw user ID, request ID hoặc full URL.

### Cảnh báo nên có

- Critical saturation state kéo dài.
- P0/P1 rejection tăng bất thường.
- P3/P4 không được shed dù queue đang high.
- Queue age tăng trong khi dequeue rate giảm.
- CPU throttling hoặc GC pressure tăng cùng deadline failure.
- Pool pending tăng và downstream 429/503 tăng.
- Retry rate tăng sau local admission rejection.
- Recovery state dao động do thiếu hysteresis.
- Health/control-plane endpoint bị ảnh hưởng bởi workload data-plane.

## 26. Quy trình điều tra khi load shedding kích hoạt

1. Xác định resource dimension đã bão hòa đầu tiên.
2. Xem state transition, threshold và thời gian giữ state.
3. So sánh arrival rate, completion rate, queue age và service time.
4. Phân tích rejection/degradation theo priority, tenant và route.
5. Kiểm tra downstream latency, pool pending, breaker và retry amplification.
6. Xem CPU throttling, heap/GC, direct memory, FD và disk headroom.
7. Xác minh hard limit vẫn được giữ và reservation được release đúng.
8. Kiểm tra control-plane/cleanup có capacity riêng không.
9. Nếu giảm shedding, mở tải từng bước và theo dõi recovery.
10. Sau sự cố, cập nhật cost model, thresholds, priority semantics và load test.

Không chỉ nhìn tỷ lệ request bị shed. Nếu chỉ P4 bị drop nhưng P0/P1 vẫn timeout vì cùng một dependency, cần bulkhead hoặc quota theo destination.

## 27. Kiểm thử load shedding

Test nên bao gồm:

1. Tải bình thường, burst ngắn và sustained overload.
2. CPU saturation, container throttling và CPU-heavy workload.
3. Heap/direct memory pressure và payload lớn.
4. Thread/queue saturation và worker slowdown.
5. Connection pool exhaustion và downstream 429/503.
6. FD/disk saturation và resource acquisition failure.
7. Priority mix: P0/P1/P2/P3/P4 đồng thời.
8. Một tenant noisy-neighbor so với tenant tải nhỏ.
9. Deadline hết hạn trong queue và cancellation.
10. Retry storm và circuit breaker open/half-open.
11. Adaptive state transition, hysteresis và metric loss.
12. Autoscaling/rolling deploy và connection warm-up.
13. Control-plane health khi data-plane queue đầy.
14. Recovery ramp-up sau khi tải giảm.

Đo throughput hữu ích, p95/p99, rejection theo priority, memory/FD/connection peak, queue age, downstream health và recovery time. Kiểm tra workload critical thực sự còn headroom và best-effort không làm vượt hard cap.

## 28. Ví dụ tổng hợp: API báo cáo trong giờ cao điểm

Một service cung cấp API giao dịch và report export. Report export CPU-heavy, đọc nhiều dữ liệu và giữ buffer lớn; API giao dịch cần latency thấp. Khi traffic tăng:

1. Queue age và CPU throttling tăng; controller chuyển từ NORMAL sang ELEVATED.
2. Tắt prefetch/cache warming và giảm background report concurrency.
3. Khi state HIGH, defer export mới vào durable queue có disk/retention quota.
4. Giữ worker/connection headroom cho API giao dịch.
5. Nếu connection pool tới database pending cao, giảm concurrency theo destination; không để report chiếm hết pool.
6. Nếu state CRITICAL, reject request normal không thể hoàn thành deadline và chỉ nhận critical traffic trong hard capacity.
7. Khi tải giảm, chờ dưới recovery threshold đủ lâu rồi tăng report concurrency theo từng bước.
8. Theo dõi report backlog/oldest age để không giữ job stale vô hạn.

Policy cần quy định API giao dịch có được dùng cached/stale data hay không và report có thể defer trong bao lâu. Không lấy connection lease cho report trong khi job còn nằm ở durable queue.

## 29. Checklist review

Khi review load shedding policy, hãy kiểm tra:

1. Saturation có được đánh giá theo CPU, heap, direct memory, threads, queue, pool, FD, disk và downstream không?
2. Soft threshold có đủ headroom trước hard limit không?
3. Hard cap vẫn có hiệu lực ở mọi saturation state không?
4. Workload classes có owner, semantics và SLA rõ ràng không?
5. Có reserve capacity cho critical/control-plane nhưng không vượt global cap không?
6. Best-effort/bulk có được shed hoặc defer trước normal/critical không?
7. Deadline, queue age và stale task có được xét trước khi accept không?
8. Reject/drop/defer/coalesce/degrade có semantics và cleanup rõ không?
9. Có hysteresis, smoothing, cooldown và conservative fallback khi metric mất không?
10. Retry sau rejection có backoff/jitter và retry budget không?
11. Tenant fairness/noisy-neighbor có được kiểm soát không?
12. Bulkhead theo destination có ngăn một dependency kéo sập service không?
13. Autoscaling và warm-up có thể khuếch đại tải không?
14. Control-plane, health, cancellation và cleanup còn capacity không?
15. Metrics có saturation state, accepted/rejected theo priority và recovery time không?
16. Load test có cover critical/best-effort mix và degraded dependencies không?

## 30. Những điểm cần ghi nhớ

- Load shedding chủ động giảm hoặc từ chối công việc khi hệ thống bão hòa để bảo vệ capacity còn lại.
- Saturation đa chiều; CPU thấp không có nghĩa queue, heap, connection pool, FD hoặc downstream còn khỏe.
- Dùng soft threshold để phản ứng sớm và hard limit để bảo vệ tuyệt đối; không chờ OOM hoặc queue full mới shed.
- Phân loại workload P0–P4 theo semantics/SLA; best-effort và bulk thường được defer/drop trước.
- Priority không cho phép vượt hard resource cap; critical traffic cũng cần admission.
- Reserve headroom có tính vào tổng budget; không cấp quota chồng lấn.
- Shedding nên diễn ra trước buffer lớn, connection lease và CPU-heavy processing.
- Dùng deadline, queue age và stale-work detection để không xử lý task đã hết giá trị.
- Graceful degradation giữ chức năng cốt lõi bằng cách bỏ enrichment hoặc giảm output có contract rõ.
- Hysteresis, smoothing và cooldown ngăn policy dao động; khi metric mất, dùng fallback conservative.
- Retry suppression, backoff/jitter và circuit breaker ngăn overload bị khuếch đại.
- Tenant fairness, bulkhead và fleet-wide quotas giới hạn blast radius.
- Giữ capacity tối thiểu cho health/control-plane, cancellation và cleanup.
- Đo rejection theo priority, saturation state, queue age, p95/p99, resource headroom và recovery time.

Load shedding theo mức bão hòa và độ ưu tiên giúp service bảo vệ phần công việc quan trọng khi capacity bị giới hạn. Khi saturation được đo đa chiều, workload có semantics rõ, hard limits luôn có hiệu lực và recovery được điều tiết bằng hysteresis, hệ thống có thể từ chối phần tải không thiết yếu mà vẫn giữ được khả năng phục vụ và phục hồi an toàn.
