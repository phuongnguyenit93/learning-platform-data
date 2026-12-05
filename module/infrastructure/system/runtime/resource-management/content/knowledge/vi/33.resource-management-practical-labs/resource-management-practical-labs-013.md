# Lập dashboard và runbook cho CPU, bộ nhớ, thread, file và pool

## 1. Mục tiêu vận hành

Một dashboard tài nguyên tốt phải trả lời nhanh ba câu hỏi: service đang bị ảnh hưởng ở đâu, tài nguyên nào đang tiến gần giới hạn và người trực cần làm gì tiếp theo. Runbook biến các tín hiệu đó thành quy trình điều tra có thứ tự, có điều kiện dừng và có cách xác nhận phục hồi.

Trong module RUNTIME_RESOURCE_MANAGEMENT, phạm vi theo dõi gồm CPU, heap và off-heap, thread, file descriptor, socket, connection pool, executor queue và buffer. Những tài nguyên này liên hệ với nhau: thread có thể chờ connection; connection giữ socket; task trong queue giữ object trên heap; GC làm tăng CPU và kéo dài thời gian giữ resource.

Dashboard không chỉ là tập hợp biểu đồ. Mỗi panel cần có đơn vị, ý nghĩa, giới hạn, phân đoạn phù hợp và đường dẫn tới hành động. Runbook không chỉ liệt kê lệnh; nó cần hướng dẫn xác định impact, bảo toàn bằng chứng, giảm tải an toàn và kiểm tra hệ thống đã trở lại trạng thái ổn định.

## 2. Mô hình quan sát từ request tới tài nguyên

Một request thường đi qua nhiều boundary:

    Client
      |
      v
    Server admission / request threads
      |
      v
    Executor queue -> worker threads
      |
      +---- CPU computation
      |
      +---- JDBC / HTTP pool -> socket -> downstream
      |
      +---- heap / direct buffer / file I/O
      |
      v
    Response

Mỗi boundary có capacity và thời gian chờ riêng. Ví dụ executor queue có thể đầy vì worker đang chờ JDBC connection; JDBC pool có thể đầy vì transaction giữ connection lâu; database có thể vẫn ít CPU vì borrower đang chờ lock hoặc remote call trong transaction.

Dashboard cần cho phép xem cùng một time range giữa request latency, CPU, memory, thread, queue, file descriptor và pool. Khi một tín hiệu đổi, người trực phải có thể drill down sang các tài nguyên liên quan.

## 3. Nguyên tắc thiết kế dashboard

Một dashboard vận hành nên:
- Đặt user impact và SLO ở hàng đầu.
- Hiển thị current value cùng trend và ngưỡng.
- Dùng đơn vị rõ ràng: cores, bytes, threads, descriptors, connections, seconds.
- Phân biệt process, container, replica và fleet.
- Hiển thị limit/capacity cạnh usage.
- Có p50/p95/p99 cho latency và wait time.
- Đánh dấu deploy, restart, autoscaling và incident event.
- Có link tới trace, log, thread dump hoặc runbook liên quan.
- Dùng cùng time range khi so sánh các panel.
- Chỉ dùng label có cardinality hữu hạn.

Không xếp hàng chục panel quan trọng ngang nhau. Người trực cần thấy impact, tài nguyên có nguy cơ và hướng drill-down trong vài giây đầu.

## 4. Phân biệt process, container, replica và fleet

Bốn scope thường bị nhầm:

- **Process/JVM:** số liệu của một JVM như heap, GC, thread và process RSS.
- **Container/cgroup:** CPU/memory/PID được tính theo container hoặc cgroup.
- **Replica/pod:** một instance service cùng sidecar hoặc container liên quan.
- **Fleet/service:** tổng hoặc phân phối của tất cả replica đang phục vụ.

Một pod có thể dùng ít connection nhưng fleet vẫn vượt database budget vì số replica tăng. Một JVM có heap ổn định nhưng cgroup memory của pod tăng do sidecar hoặc file cache. Luôn ghi scope trong tên panel và metric.

## 5. Golden signals và resource signals

Đặt các tín hiệu cạnh nhau:

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Traffic | Request rate, task arrival rate | Lượng việc đến |
| Errors | HTTP 5xx, timeout, rejection | Công việc thất bại hoặc bị từ chối |
| Latency | p50/p95/p99 | Trải nghiệm caller |
| Saturation | CPU, memory, thread, FD, pool utilization | Mức gần giới hạn tài nguyên |
| Queueing | Queue depth, oldest age, pending acquire | Công việc đang chờ |
| Progress | Completed throughput, recovery time | Hệ thống có tiếp tục tiến triển không |

Resource saturation không nhất thiết là incident nếu SLO vẫn đạt và còn headroom. Ngược lại, một queue nhỏ nhưng oldest age vượt deadline có thể đã gây impact lớn.

## 6. CPU dashboard

Các panel CPU nên gồm:
- Container CPU usage theo cores.
- CPU quota/limit và CPU request nếu có.
- CPU throttled periods/time.
- Process CPU user/system.
- CPU usage theo replica và fleet.
- Runnable thread count hoặc run queue nếu có.
- CPU profile/JFR link khi có điều tra.
- Request latency và throughput cùng trục thời gian.

Đọc CPU usage theo quota của container, không so trực tiếp với toàn bộ CPU host. Một container quota 1 CPU có thể hiện 100% khi dùng hết một core dù host còn nhiều core rảnh.

### 6.1. CPU throttling

CPU usage cao cùng throttling tăng và latency xấu đi là dấu hiệu container chạm quota. Nếu CPU usage cao nhưng không throttled và SLO vẫn đạt, có thể service đang dùng capacity hiệu quả.

Metric cgroup v1/v2 có tên khác nhau. Ví dụ cgroup v2 cung cấp `cpu.max` và `cpu.stat`; exporter có thể chuyển chúng thành metric riêng. Dashboard phải ghi rõ nguồn và semantics.

### 6.2. CPU profile và hot path

Dashboard không thay thế profiler. Khi CPU saturation kéo dài:
1. Chọn replica đại diện và cửa sổ steady state.
2. Ghi JFR hoặc CPU profile trong thời lượng ngắn.
3. Xem self CPU, call tree và thread tiêu thụ CPU.
4. Phân biệt computation với GC/JIT, lock contention và busy loop.
5. Gắn profile với build/version và timestamp.

Không tự động bật profiler nặng trên mọi replica khi incident. Đánh giá overhead và lưu trữ trước khi thu thập.

## 7. Memory dashboard: heap và GC

Theo dõi:
- Heap used, committed và max.
- Old generation occupancy sau GC.
- Allocation rate.
- GC count và pause duration p95/p99.
- Concurrent GC cycle duration nếu collector hỗ trợ.
- Metaspace used/committed.
- Class count hoặc classloader statistics khi cần.
- OOM event và restart count.

Heap usage tăng trong warmup hoặc khi cache được làm nóng chưa đủ để kết luận leak. Xem xu hướng sau GC và cùng workload. Nếu post-GC baseline tăng liên tục qua nhiều chu kỳ, điều tra retention, cache, queue và object ownership.

### 7.1. Memory ngoài heap

Heap không đại diện cho toàn bộ process/container. Bổ sung:
- Direct buffer used/capacity.
- Native Memory Tracking categories nếu bật.
- Process RSS/PSS.
- Container/cgroup memory current/max.
- Memory events/OOM kill.
- Thread stack và native library headroom.
- Mapped file và file cache khi có liên quan.

RSS và cgroup memory không nhất thiết bằng tổng heap used cộng NMT committed. Dashboard nên hiển thị các nguồn riêng, tránh cộng các số liệu có thể overlap.

### 7.2. Memory pressure và OOM

Cảnh báo nên kết hợp mức usage, tốc độ tăng và headroom tới hard limit. Ví dụ usage 85% nhưng ổn định có thể ít khẩn cấp hơn usage 75% đang tăng nhanh và có OOM event.

Nếu container memory gần hard limit, kiểm tra cả heap, direct memory, thread, mmap, native library và file cache. Không mặc định tăng `-Xmx`; việc đó có thể làm native headroom nhỏ hơn.

## 8. Thread và executor dashboard

Theo dõi:
- JVM platform thread count.
- Virtual thread count nếu ứng dụng sử dụng.
- OS thread/PID cgroup current và max.
- Thread creation/failure rate.
- Thread state: RUNNABLE, BLOCKED, WAITING, TIMED_WAITING.
- Executor active/max worker.
- Queue depth/capacity/utilization.
- Oldest task age và queue wait p95/p99.
- Completed, failed, cancelled và rejected task rate.
- Long-running task duration.

Không coi mọi WAITING thread là lỗi; worker idle trong pool thường chờ bình thường. Điều tra khi thread count tăng không kiểm soát, nhiều thread cùng block tại một resource, active worker chạm max hoặc queue age vượt deadline.

### 8.1. Thread dump drill-down

Khi có thread saturation:
- Lấy 2-3 thread dump cách nhau vài giây.
- So sánh stack để biết thread đang tiến triển hay mắc kẹt.
- Nhóm theo thread name và stack signature.
- Tìm lock owner, Future.get/join, connection acquire và socket read.
- Đối chiếu executor, trace và pool metrics.

Thread dump là bằng chứng theo thời điểm. Không chỉ nhìn state; nối stack với task/resource owner để tìm nguyên nhân.

## 9. File descriptor dashboard

Trên Unix-like OS, file descriptor (FD) đại diện cho file, socket, pipe, event descriptor và một số handle khác. Theo dõi:
- Open FD count của process.
- Process FD limit (RLIMIT_NOFILE).
- Container/host limit liên quan.
- FD utilization = open FD / configured limit.
- FD growth rate.
- File và socket breakdown khi công cụ hỗ trợ.
- Lỗi `Too many open files`.

Ví dụ metric thường gặp là `process_open_fds` và `process_max_fds`; tên chính xác tùy exporter. Nếu limit không được export, bổ sung cấu hình limit từ runtime/OS và hiển thị rõ nguồn.

### 9.1. Đọc xu hướng FD

FD tăng theo request rate rồi giảm khi traffic giảm có thể là tải bình thường. FD tăng bậc thang sau mỗi deploy hoặc không giảm sau khi tải hạ gợi ý leak hoặc cleanup không hoàn tất.

Phân biệt file FD với socket FD. Một process có thể cạn FD vì log/temp file, watcher, pipe hoặc socket; chỉ xem tổng count không chỉ ra loại resource.

## 10. Socket và network dashboard

Theo dõi:
- Established socket count.
- CLOSE_WAIT, TIME_WAIT và SYN states nếu OS expose.
- Connection open/close rate.
- Connection reset/refused/timeout.
- Accept backlog và listen queue.
- Network bytes/packets, retransmission và errors.
- DNS/TLS/connect latency.
- Inbound/outbound connection count theo dependency.

CLOSE_WAIT kéo dài thường cần kiểm tra ứng dụng chưa đóng socket sau khi peer đóng. TIME_WAIT cao có thể do connection churn; không tự động kết luận leak. SYN backlog hoặc connection establishment tăng có thể liên quan burst, network hoặc downstream accept capacity.

Không đặt alert chỉ theo số socket tuyệt đối. So với baseline, limit, connection rate và service SLO.

## 11. Pool dashboard: JDBC, HTTP và executor

Mỗi pool nên có panel riêng:
- Active/in-use.
- Idle/available.
- Pending/waiting borrowers.
- Maximum size và remaining capacity.
- Acquire wait p50/p95/p99.
- Connection/task hold duration.
- Create/validate/evict/close rate.
- Timeout và rejection count.
- Leak detection event nếu pool hỗ trợ.

Đối với executor, thay active/idle connection bằng active/max worker, queue depth/capacity, oldest task age và rejection. Không gộp mọi pool thành một metric chung vì pool database và HTTP có capacity, semantics và owner khác nhau.

### 11.1. Pool utilization cần đi cùng wait

Active/max trên 90% có thể là cảnh báo sớm, nhưng pending borrower và acquisition wait mới cho thấy caller thực sự phải chờ. Pool active 100% trong một khoảng ngắn nhưng không có pending/wait có thể không gây impact.

Connection hold time cao trong khi query duration thấp gợi ý ứng dụng giữ connection ngoài lúc database thực thi. Đừng tăng pool size trước khi xem hold time và downstream capacity.

## 12. Metric type và semantics

| Loại | Dùng cho | Ví dụ |
|---|---|---|
| Gauge | Giá trị hiện tại có thể tăng/giảm | Heap used, active connections, queue depth |
| Counter | Tổng tích lũy, chỉ tăng trong vòng đời process | OOM events, rejected tasks, connection timeout |
| Histogram | Phân phối duration/size | Request latency, acquire wait, task duration |
| Info/config gauge | Cấu hình hoặc giới hạn | Pool max, FD limit, CPU quota |

Counter reset khi process restart. Dùng rate/increase phù hợp với hệ thống metrics; không lấy hiệu hai snapshot mà bỏ qua reset. Histogram cần bucket phù hợp SLO và cardinality.

Mỗi metric cần định nghĩa:
- Đơn vị.
- Scope.
- Aggregation.
- Reset behavior.
- Nguồn dữ liệu.
- Sampling/scrape interval.
- Giới hạn và hành vi khi metric unavailable.

## 13. Label cardinality và chất lượng dữ liệu

Label nên hữu hạn và ổn định:
- service, environment, region.
- executor name hoặc pool name.
- dependency class.
- result/rejection reason.
- instance/pod do nền tảng quản lý.

Tránh request ID, task ID, user ID, email, raw URL, SQL text và exception message làm metric label. Dùng trace/log có sampling cho chi tiết theo từng operation.

Không dùng tên pool hoặc executor được tạo động cho từng tenant nếu số tenant lớn. Nếu cần phân tích tenant, dùng tier/group hoặc top-N có kiểm soát thay vì tạo time series không giới hạn.

## 14. Bố cục dashboard tổng quan

Dashboard tổng quan có thể chia thành năm hàng:

**Hàng 1 — Impact**
- Request rate, completed throughput.
- p95/p99 latency.
- Error/timeout/rejection rate.
- SLO burn hoặc availability.

**Hàng 2 — Saturation**
- CPU usage/quota/throttling.
- Container memory current/limit.
- Heap after GC và GC pause.
- Thread/PID utilization.

**Hàng 3 — Queues and pools**
- Executor queue depth/oldest age.
- JDBC/HTTP active/max/pending.
- Acquire wait và timeout.
- Socket/FD utilization.

**Hàng 4 — Trends**
- RSS/direct memory.
- FD/socket growth.
- Thread count.
- Pool hold duration.
- Queue backlog và recovery.

**Hàng 5 — Context**
- Deploy/restart/autoscaling annotations.
- Version/config.
- Link tới trace, logs, profile và runbook.

Từ tổng quan phải drill down được theo replica, executor, pool và dependency.

## 15. Dashboard theo replica và fleet

Replica dashboard giúp tìm outlier: một pod có FD hoặc thread tăng bất thường trong khi các pod khác bình thường. Fleet dashboard giúp tìm giới hạn tổng: số connection tối đa theo replica nhân với replica count, hoặc tổng CPU/memory request/limit.

Khi autoscaling hoặc rolling deployment, số replica tạm thời có thể cao hơn steady state. Tính cả surge/unavailable policy để tránh tổng JDBC pool vượt database connection budget.

Không chỉ dùng average fleet. P95/max per-replica hoặc top-N outlier thường hữu ích để phát hiện một instance bị leak hoặc noisy neighbor.

## 16. Thiết kế alert: symptom trước, cause sau

Alert nên ưu tiên tác động:
1. User-facing SLO hoặc error/timeout tăng.
2. Resource saturation có liên hệ với impact.
3. Resource trend tiến gần hard limit.
4. Diagnostic signal để người trực khoanh vùng.

Một alert tốt có:
- Condition và threshold.
- Duration/window.
- Minimum traffic hoặc sample count.
- Severity.
- Scope/labels.
- Dashboard link.
- Runbook link.
- Hành động an toàn đầu tiên.
- Điều kiện resolve.

Không tạo page cho mọi metric vượt ngưỡng tức thời. Dùng warning để điều tra sớm và critical khi có impact hoặc nguy cơ cạn tài nguyên gần kề.

## 17. Ví dụ ngưỡng cảnh báo ban đầu

Các ngưỡng sau chỉ là điểm khởi đầu; cần hiệu chỉnh theo SLO, workload, limit và baseline:

| Alert | Ví dụ điều kiện | Severity gợi ý |
|---|---|---|
| CPU throttling | Throttled periods tăng đáng kể trong 5-10 phút và p95 xấu đi | Warning/Critical theo impact |
| Memory pressure | Cgroup memory >85% limit hoặc tăng nhanh; critical khi gần hard limit/OOM event | Warning/Critical |
| Heap retention | Post-GC heap baseline tăng qua nhiều chu kỳ và free headroom thấp | Warning |
| Thread/PID pressure | Thread/PID usage >80% limit hoặc native-thread creation failure | Warning/Critical |
| FD pressure | Open FD >80% limit hoặc tăng liên tục, kèm lỗi open/accept | Warning/Critical |
| Socket leak | CLOSE_WAIT tăng dai dẳng hoặc socket count không giảm sau traffic | Warning |
| Pool saturation | Active/max >90% cùng pending/acquire wait tăng trong 5 phút | Warning/Critical |
| Executor backlog | Queue utilization cao và oldest age vượt deadline | Warning/Critical |
| OOM/restart | OOMKilled hoặc OOM event mới | Critical |
| Connection timeout | Timeout rate vượt SLO và pending borrower tăng | Critical |

Một ngưỡng 80% không phải chuẩn chung. Nếu workload có burst lớn, alert cần dựa trên thời gian tới exhaustion và tốc độ tăng. Nếu service có headroom nhỏ, threshold có thể phải thấp hơn.

## 18. Alert expression và anti-noise

Ví dụ PromQL minh họa, tên metric tùy exporter:

    process_open_fds / process_max_fds > 0.8

    rate(executor_rejected_total[5m]) > 0

    histogram_quantile(
      0.95,
      sum by (le, pool) (
        rate(pool_acquire_wait_seconds_bucket[5m])
      )
    ) > 0.5

Các biểu thức thực tế nên kết hợp duration, minimum traffic và symptom. Ví dụ rejection có thể là admission control có chủ đích; chỉ alert critical khi task bắt buộc bị ảnh hưởng hoặc SLO fail.

Dùng `for`/pending duration để tránh alert chớp nhoáng. Group alert theo service/pool/replica hợp lý để một incident không tạo hàng trăm page giống nhau. Đảm bảo metric absent được phân biệt với giá trị zero.

## 19. Runbook: cấu trúc tối thiểu

Mỗi runbook nên có:
- Tên alert và điều kiện kích hoạt.
- User impact thường gặp.
- Scope cần kiểm tra.
- Dashboard/panel liên quan.
- Lệnh hoặc công cụ thu thập bằng chứng.
- Cách phân biệt các nguyên nhân gần nhau.
- Mitigation an toàn và điều kiện áp dụng.
- Những hành động không được làm khi chưa xác minh.
- Tiêu chí phục hồi.
- Evidence cần lưu cho post-incident review.
- Owner/escalation path theo tổ chức.

Runbook phải dùng tên metric, service và command có thật trong môi trường. Ví dụ bên dưới là mẫu, cần thay bằng tên dashboard/alert thực tế trước khi đưa vào production.

## 20. Runbook chung khi có alert tài nguyên

1. Xác nhận alert đang firing và thời điểm bắt đầu.
2. Kiểm tra request rate, p95/p99, error và timeout để xác định impact.
3. Xác định scope: một replica, một node, một dependency hay toàn fleet.
4. Đối chiếu deploy, config change, autoscaling và traffic spike.
5. Chụp dashboard/metric và lấy trace/log liên quan trước khi restart.
6. Tìm resource saturation đầu tiên trên critical path.
7. Kiểm tra tài nguyên phụ thuộc: CPU, memory, thread, FD, socket, queue và pool.
8. Chọn mitigation có blast radius nhỏ nhất.
9. Theo dõi throughput, latency và resource trend sau mitigation.
10. Chỉ resolve khi SLO và resource metrics ổn định qua cửa sổ xác nhận.

Nếu incident đang gây impact lớn, kích hoạt incident process và escalation theo policy của tổ chức. Runbook kỹ thuật không thay thế quyết định điều phối incident.

## 21. Runbook CPU saturation

**Triệu chứng**
- CPU usage gần quota trong thời gian kéo dài.
- Throttling tăng.
- p95/p99 latency hoặc queue wait tăng.
- Completed throughput không tăng theo offered load.

**Điều tra**
1. So CPU usage với quota/cpuset, không so với host total.
2. So throttling với latency và throughput.
3. Xem runnable threads, executor active và queue age.
4. Kiểm tra GC/JIT CPU và context switch.
5. Thu JFR/CPU profile trên replica đại diện.
6. Xác định hot method, busy loop, lock contention hay oversubscription.

**Mitigation**
- Shed/defer best-effort work.
- Giới hạn CPU-bound concurrency và queue.
- Giảm batch/compute intensity hoặc tắt feature có thể rollback.
- Scale out chỉ khi node và downstream còn headroom.
- Tăng CPU quota chỉ khi có capacity và budget được duyệt.

**Xác nhận**
- Throttling và runnable backlog giảm.
- p95/p99 trở lại SLO.
- Completed throughput ổn định.
- Không chuyển bottleneck sang DB pool hoặc memory.

## 22. Runbook memory pressure

**Triệu chứng**
- Cgroup memory tiến gần limit.
- OOM event/OOMKilled.
- Heap after-GC tăng hoặc RSS tăng trong khi heap ổn định.
- Direct buffer, metaspace, thread hoặc file cache tăng.

**Điều tra**
1. So `memory.current` với `memory.max` và xem `memory.events`.
2. Đọc heap used/committed/max và GC trend.
3. Đối chiếu RSS/PSS, direct buffer, NMT và thread count.
4. Kiểm tra queue retained bytes, cache size và payload.
5. Xác định tăng theo traffic, theo thời gian hay sau deploy.
6. Chỉ lấy heap dump/NMT detail khi đủ disk, thời gian và overhead budget.

**Mitigation**
- Giảm admission/queue và payload size.
- Tắt hoặc giới hạn cache/buffer có thể kiểm soát.
- Giảm concurrency nếu mỗi task giữ object/buffer lớn.
- Rollback thay đổi gây tăng retention nếu có bằng chứng.
- Restart một replica có kiểm soát chỉ khi cần khôi phục và đã thu bằng chứng.

**Xác nhận**
- Memory trend dừng tăng và có headroom.
- Không có OOM event mới.
- Queue/cache/pool không tích lũy trở lại.
- Replica mới và cũ có profile tương tự dưới cùng tải.

## 23. Runbook thread và executor exhaustion

**Triệu chứng**
- Thread count hoặc cgroup PID usage gần limit.
- `unable to create native thread`.
- Active worker chạm max, queue/oldest age tăng.
- Nhiều thread BLOCKED/WAITING tại cùng dependency.

**Điều tra**
1. Đối chiếu JVM thread count với `pids.current`/`pids.max`.
2. Xem executor pool size, active, queue và rejection.
3. Lấy nhiều thread dump cách nhau vài giây.
4. Nhóm stack theo connection acquire, socket read, lock, Future wait và CPU loop.
5. Kiểm tra thread leak, executor lifecycle và `-Xss`.
6. Xác định worker có bị giữ bởi DB/HTTP pool hay không.

**Mitigation**
- Dừng producer/background job không thiết yếu.
- Giới hạn admission và queue.
- Giảm concurrency tại dependency bão hòa.
- Hủy task hết deadline theo cancellation contract.
- Không tăng thread count khi worker đang chờ cùng một pool đã đầy.

**Xác nhận**
- Thread/PID usage có headroom.
- Queue age và rejection trở về mức chấp nhận.
- Worker progress/completion tăng.
- Không còn xu hướng thread count tăng liên tục.

## 24. Runbook file descriptor và socket exhaustion

**Triệu chứng**
- `Too many open files`.
- Open FD tiến gần limit.
- Socket CLOSE_WAIT hoặc connection churn tăng.
- Lỗi accept/connect/read/write.

**Điều tra**
1. So open FD với `RLIMIT_NOFILE` và limit runtime.
2. Phân loại FD thành file, socket, pipe và loại khác.
3. Kiểm tra socket state và connection open/close rate.
4. Xem FD tăng ở một replica hay toàn fleet.
5. Đối chiếu deploy, traffic, client retry và downstream reset.
6. Kiểm tra close path của stream, response body, channel, watcher và temp file.

**Mitigation**
- Giảm connection churn và retry storm.
- Hạn chế request/socket mới tại admission boundary.
- Đóng resource bị leak qua owner đúng nếu có thể xác định an toàn.
- Tăng FD limit chỉ khi kernel/container budget và memory đủ.
- Không xóa file hoặc kill socket tùy tiện khi chưa biết owner.

**Xác nhận**
- FD count giảm hoặc plateau dưới ngưỡng.
- CLOSE_WAIT không tiếp tục tăng.
- Connect/accept error trở về baseline.
- File/socket lifecycle được xác minh qua test hoặc metric.

## 25. Runbook pool saturation

**Triệu chứng**
- JDBC/HTTP pool active gần max.
- Pending borrower hoặc acquisition wait tăng.
- Connection timeout và executor queue tăng.
- Downstream latency hoặc hold duration bất thường.

**Điều tra**
1. Xác định pool/dependency cụ thể.
2. So active, idle, pending, max và acquire wait.
3. So connection hold duration với query/request duration.
4. Kiểm tra thread dump của borrower.
5. Kiểm tra downstream CPU, lock, query latency và max connections.
6. Tính tổng pool max theo toàn bộ replica và rolling deployment surge.
7. Xác định leak, transaction quá rộng, retry storm hay capacity mismatch.

**Mitigation**
- Giảm concurrency và admission ở producer.
- Dừng batch/background job có thể hoãn.
- Giảm retry, dùng backoff/jitter và deadline.
- Tăng pool size chỉ khi downstream có capacity và fleet budget cho phép.
- Không đóng shared pool khi borrower còn đang dùng connection.

**Xác nhận**
- Pending/acquire wait giảm.
- Hold duration và downstream latency ổn định.
- Connection được trả và tái sử dụng.
- Tổng connection fleet nằm trong budget.

## 26. Cascade failure và thứ tự tìm bottleneck

Một sự cố thường lan qua nhiều tài nguyên:
1. DB chậm làm connection hold duration tăng.
2. JDBC pool hết slot, pending borrower tăng.
3. Executor worker bị giữ khi chờ connection.
4. Executor queue tăng, request latency và timeout tăng.
5. Caller retry làm offered load tăng thêm.
6. Request context/queue giữ heap; GC CPU tăng.
7. Thread và memory pressure làm service tiếp tục suy giảm.

Tìm boundary đầu tiên bị chậm trên critical path thay vì xử lý metric xuất hiện cuối cùng. Nếu pool pending là triệu chứng đầu tiên, tăng executor worker có thể làm nhiều worker chờ hơn. Nếu CPU throttling là nguyên nhân đầu, tăng connection pool không giúp.

## 27. Xác nhận phục hồi và đóng incident

Sau mitigation:
- So SLO trước/trong/sau incident.
- Xác nhận queue depth và oldest age drain.
- Xác nhận active/pending pool và hold time trở lại baseline.
- Xác nhận CPU throttling, GC pause và memory trend ổn định.
- Xác nhận thread, FD và socket không tiếp tục tăng.
- Kiểm tra retry backlog hoặc scheduled job có tạo burst tiếp theo không.
- Theo dõi qua ít nhất một cửa sổ traffic đại diện.
- Ghi mitigation, trade-off và resource còn thiếu headroom.

Không resolve chỉ vì alert chuyển xanh trong một scrape. Cần xác nhận metric ổn định và request SLO phục hồi.

## 28. Kiểm thử dashboard và runbook

Trước khi dùng trong production, kiểm thử:
- Tạo CPU load có kiểm soát và xác nhận CPU/throttling alert.
- Tạo heap/allocation pressure trong môi trường test và xác nhận memory panel.
- Giữ thread/worker để xác nhận thread/queue metrics.
- Mở/đóng file/socket theo burst và xác nhận FD/socket trend.
- Làm đầy pool có kiểm soát để xác nhận pending/acquire wait alert.
- Restart một replica để kiểm tra counter reset và missing metric.
- Giả lập exporter/scrape failure để phân biệt metric zero với metric absent.
- Chạy alert test và xác nhận link dashboard/runbook đúng.
- Diễn tập triage theo runbook với người trực chưa tham gia xây dựng.
- Xác nhận action không tạo blast radius lớn hơn incident.

Dùng test environment hoặc fault injection có giới hạn. Không tạo exhaustion trên production chỉ để kiểm tra alert nếu chưa có authorization, schedule và abort procedure.

## 29. Những lỗi thường gặp

1. Chỉ dashboard CPU và heap, bỏ native memory.
2. Hiển thị usage mà không có limit/capacity.
3. Trộn process RSS với cgroup memory.
4. Dùng average thay cho p95/p99.
5. Alert CPU cao mà không xét throttling hoặc SLO.
6. Alert pool active cao mà không xem pending/acquire wait.
7. Coi WAITING thread luôn là lỗi.
8. Chỉ đếm FD tổng mà không phân biệt socket/file.
9. Không phân biệt TIME_WAIT với CLOSE_WAIT.
10. Dùng task/request ID làm metric label.
11. Gộp mọi executor hoặc pool vào một time series.
12. Không đánh dấu deploy/restart/autoscaling.
13. Alert trên một sample mà không có duration/minimum volume.
14. Không phân biệt metric zero với scrape failure.
15. Tăng thread/pool size mà không kiểm tra downstream budget.
16. Restart trước khi thu thập thread dump/trace/metric.
17. Resolve alert ngay khi có một sample bình thường.
18. Runbook có lệnh nhưng không có tiêu chí phục hồi.

## 30. Checklist trước khi công bố dashboard và runbook

- Dashboard có request rate, error, p95/p99 và SLO impact.
- CPU usage được so với quota và throttling.
- Heap, GC, direct/native memory, RSS và cgroup usage được phân biệt.
- Thread count được so với PID limit và executor capacity.
- Queue depth, oldest age, active worker và rejection có mặt.
- FD count có limit và growth trend.
- Socket state, connect/close rate và network error có mặt.
- JDBC/HTTP pool có active, idle, pending, max và acquire wait.
- Mọi panel ghi rõ unit, scope và metric semantics.
- Có view per-replica và fleet.
- Label cardinality được kiểm soát.
- Alert kết hợp symptom, duration, impact và headroom.
- Mỗi alert quan trọng có runbook link.
- Runbook có điều tra, mitigation, escalation và recovery criteria.
- Có test alert, dashboard link, exporter failure và counter reset.
- Có owner chịu trách nhiệm cập nhật dashboard/runbook sau thay đổi service.

## 31. Lệnh chẩn đoán nhanh

Các lệnh dưới đây là ví dụ cho Linux và HotSpot; đường dẫn cgroup, quyền attach và tên lệnh có thể khác theo runtime/JDK. Chạy trong đúng container/namespace và ghi lại timestamp, replica cùng PID:

    jcmd <pid> Thread.print
    jcmd <pid> VM.native_memory summary scale=MB
    jcmd <pid> GC.heap_info
    jcmd <pid> Compiler.codecache
    cat /proc/<pid>/limits
    ls -l /proc/<pid>/fd
    ss -tanp
    lsof -p <pid>
    cat /sys/fs/cgroup/cpu.max
    cat /sys/fs/cgroup/cpu.stat
    cat /sys/fs/cgroup/memory.current
    cat /sys/fs/cgroup/memory.max
    cat /sys/fs/cgroup/memory.events
    cat /sys/fs/cgroup/pids.current
    cat /sys/fs/cgroup/pids.max

Không phải container nào cũng mount cgroup v2 tại đúng đường dẫn trên. Xác định mount và cgroup version trước khi chạy; không coi file không tồn tại là metric bằng zero. Một số lệnh như thread dump, heap info hoặc NMT có overhead và cần quyền attach; chỉ thu thập đủ để trả lời câu hỏi điều tra.

## 32. Điều kiện dừng và rollback

Runbook cần nêu rõ khi nào dừng một thao tác:
- Dừng fault injection/load generation khi error rate, latency, memory, FD hoặc downstream impact chạm abort threshold đã thống nhất.
- Dừng thu thập heap dump hoặc profile nếu disk, memory, CPU overhead hoặc thời gian phản hồi vượt budget.
- Không scale out nếu dependency downstream đã chạm connection/CPU capacity.
- Không tăng heap max khi cgroup memory thiếu native headroom.
- Không tăng thread hoặc pool size khi worker/connection đang chờ cùng một resource đã bão hòa.
- Không restart đồng loạt replica; dùng rolling/one-at-a-time theo recovery policy.
- Rollback mitigation nếu SLO, rejection, queue age hoặc resource pressure xấu hơn sau thay đổi.
- Nếu không thể xác định owner của resource, dừng thao tác close/kill có thể ảnh hưởng shared resource và escalate.

Sau mỗi mitigation, lưu giá trị trước/sau, thời gian áp dụng, replica bị tác động và lý do rollback nếu có. Mục tiêu là phục hồi service mà không tạo thêm một failure domain.

Dashboard tốt giúp nhìn thấy tài nguyên nào đang bão hòa và request bị ảnh hưởng ra sao. Runbook tốt giúp người trực lần theo boundary đầu tiên bị nghẽn, thu thập bằng chứng rồi áp dụng mitigation có giới hạn. Hãy theo dõi CPU, heap/native memory, thread, FD/socket và pool cùng queue/latency; hiển thị usage cạnh limit; phân biệt process với container và fleet; cuối cùng xác nhận phục hồi bằng SLO cùng xu hướng resource thay vì chỉ chờ alert tự hết.

