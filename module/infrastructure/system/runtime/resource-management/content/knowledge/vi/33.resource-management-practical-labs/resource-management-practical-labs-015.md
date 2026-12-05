# Đánh giá cuối kỳ bằng báo cáo ngân sách và bằng chứng thu hồi tài nguyên

Đánh giá cuối kỳ yêu cầu người học chứng minh hai năng lực trong cùng một báo cáo kỹ thuật: thiết kế ngân sách tài nguyên đủ an toàn cho một service khi tải tăng và chứng minh các tài nguyên được giải phóng hoặc trở về trạng thái ổn định sau khi công việc kết thúc. Một bảng cấu hình pool hoặc ảnh chụp dashboard đơn lẻ không đủ để chứng minh capacity hay cleanup. Báo cáo phải nối được giả định, phép tính, kịch bản tải, số liệu quan sát, hành vi lifecycle và kết quả kiểm chứng sau khi drain.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài đánh giá bao quát CPU, heap và off-heap, thread, file descriptor, socket, connection pool, queue, buffer và tài nguyên downstream. Người học nộp một báo cáo có thể tái lập, kèm bằng chứng định danh theo thời gian, phép tính per-instance/fleet, giới hạn dependency dùng chung và kết quả trước/trong/sau cleanup. Các số liệu trong ví dụ của bài là dữ liệu giả định để minh họa cách lập luận; báo cáo cuối kỳ phải dùng số đo của môi trường được giao.

## Mục tiêu đánh giá

Sau bài thực hành, người học có thể:

- Lập inventory tài nguyên và xác định owner/lifecycle cho từng loại.
- Phân biệt budget per-instance, budget fleet, budget node/zone và budget downstream chung.
- Tính số instance phục vụ đỉnh và số process còn giữ resource trong rollout/drain.
- Tính sustainable capacity theo goodput, SLO và headroom.
- Quy đổi request rate thành downstream rate/concurrency qua fan-out và thời gian giữ resource.
- Phân bổ CPU, memory, thread, FD, socket, connection, queue và pending-byte budget.
- Xây dựng ma trận kiểm thử baseline, ramp, peak, soak, failure và cleanup.
- Thu thập bằng chứng bằng JVM metrics, OS/container metrics, pool metrics và log lifecycle.
- Chứng minh resource đã close/release hoặc đã trở về plateau hợp lệ sau khi tải dừng.
- Phân biệt leak với pool/cache giữ tài nguyên có giới hạn để tái sử dụng.
- Viết kết luận, rủi ro còn lại và đề xuất vận hành dựa trên bằng chứng.

## 1. Đề bài và phạm vi

Bạn là người phụ trách capacity review cho một service Java chạy trong container. Service nhận HTTP request, truy cập database, gọi một remote API, xử lý một số tác vụ nền và dùng executor/queue để điều phối công việc. Service có thể scale theo HPA và được triển khai bằng rolling update.

Bạn phải nộp báo cáo cuối kỳ cho nhóm vận hành. Báo cáo phải trả lời:

1. Một replica có thể xử lý bền vững bao nhiêu request/giây mà vẫn đạt SLO?
2. Khi scale-out và rollout, tổng tài nguyên mà fleet có thể giữ là bao nhiêu?
3. Dependency dùng chung chịu được bao nhiêu request rate, concurrency, connection và byte throughput?
4. Giới hạn nào quyết định operating capacity cuối cùng của service?
5. Khi tải kết thúc, request/task, thread, FD, socket, connection lease, queue và buffer được giải phóng như thế nào?
6. Bằng chứng nào cho thấy hệ thống đã cleanup đúng và không tiếp tục tích lũy resource?
7. Những giới hạn hoặc giả định nào chưa được kiểm chứng?

### 1.1. Phạm vi phải có

| Nhóm | Nội dung cần đánh giá |
|---|---|
| CPU | Request/limit, usage, throttling, runnable work, goodput |
| Heap | Used/committed/max, allocation, GC và retained objects |
| Native/off-heap | Direct/mapped buffers, NMT, RSS và cgroup memory |
| Thread | Platform/virtual threads, executor, blocked worker, shutdown |
| File descriptor | Open FD, RLIMIT_NOFILE, file/pipe/socket |
| Socket | TCP state, connection churn, timeout và close lifecycle |
| Connection pool | Active/idle/pending, acquire wait, max size, lease |
| Queue/buffer | Queue count, pending bytes, direct buffer/allocator |
| Downstream | Database/API/broker quota, fan-out, rate và concurrency |
| Cleanup | Drain, cancellation, close/release, plateau và recovery |

Không bắt buộc mọi service đều dùng mọi loại resource. Nếu một loại không xuất hiện trong kiến trúc, ghi rõ lý do và bằng chứng xác nhận không áp dụng; không tự điền số 0 nếu chưa đo.

### 1.2. Quy tắc đánh giá

- Mọi con số phải có đơn vị, thời điểm, phạm vi đo và nguồn dữ liệu.
- Phân biệt configured limit, measured peak, safe budget và current usage.
- Không suy luận cleanup thành công chỉ từ việc request đã trả response hoặc Future đã cancelled.
- Không suy luận leak chỉ vì RSS hoặc pooled memory chưa giảm ngay.
- Mọi phép tính phải chỉ rõ giả định fan-out, concurrency, hold time và replica count.
- Số liệu minh họa trong bài không được chép thành kết quả đo thực tế.
- Nếu thiếu metric hoặc quyền truy cập, ghi rõ khoảng trống và tác động tới kết luận.

## 2. Kịch bản workload và deployment

Để các nhóm có thể so sánh báo cáo, dùng workload profile sau làm khung. Có thể thay đổi thông số khi đề bài thực tế yêu cầu, nhưng phải ghi rõ thay đổi.

| Thuộc tính | Giá trị khung |
|---|---|
| Runtime | Java service trong container |
| Ingress | HTTP request/response |
| Dependency A | Database qua JDBC connection pool |
| Dependency B | Remote HTTP API qua reusable client |
| Background work | Executor và bounded queue |
| Memory | Heap và direct/native allocation |
| Deployment | Kubernetes Deployment + HPA |
| Rollout | Rolling update có maxSurge |
| Lifecycle | Readiness drain, SIGTERM, graceful shutdown |

### 2.1. Workload mix

Định nghĩa một mix có thể tái lập, ví dụ:

| Operation | Tỷ trọng | DB calls/request | HTTP calls/request | Đặc điểm |
|---|---:|---:|---:|---|
| Read | 60% | 1,0 | 0,2 | Payload nhỏ, cache có hit/miss |
| Write | 25% | 1,5 | 0,4 | Transaction và validation |
| Aggregate | 10% | 2,0 | 1,0 | Fan-out song song |
| Export | 5% | 1,0 | 0,5 | Stream và payload lớn |

Các tỷ lệ và fan-out là ví dụ. Khi kiểm thử thật, dùng request mix được thống nhất và lưu phiên bản dữ liệu/kịch bản.

### 2.2. Deployment profile

Ghi lại:

- Minimum và maximum replicas.
- Số replica đang Ready trước test.
- maxSurge và maxUnavailable.
- Termination grace period và preStop behavior.
- Node/zone placement và topology spread.
- Sidecar/agent có tiêu thụ resource hay không.
- Worker, CronJob hoặc migration job dùng chung dependency.

Phân biệt ba đại lượng:

- N_serving: replica có thể nhận tải mới.
- N_resource: process còn sống hoặc còn giữ resource, bao gồm Pod Terminating.
- N_available: replica còn khả năng phục vụ trong kịch bản node/zone failure.

Không dùng một con số replica cho cả throughput và resource budget.

## 3. Bằng chứng và khả năng tái lập

### 3.1. Evidence ID

Mỗi phép đo cần một mã evidence duy nhất, ví dụ:

| Evidence ID | Nội dung |
|---|---|
| E-ENV-01 | Runtime, JVM flags, container limits, node |
| E-WORK-01 | Workload mix, payload và load generator config |
| E-BASE-01 | Baseline trước khi tải |
| E-PEAK-01 | Metrics trong steady peak |
| E-SCALE-01 | HPA max và rollout overlap |
| E-CLEAN-01 | Snapshot ngay sau khi drain/cancel/close |
| E-IDLE-01 | Snapshot sau idle/eviction window |
| E-REC-01 | Kết quả restart/recovery hoặc soak sau cleanup |

Evidence ID xuất hiện trong báo cáo, dashboard export, log excerpt và file đính kèm. Không dùng ảnh không có timestamp hoặc không xác định được instance làm bằng chứng duy nhất.

### 3.2. Metadata bắt buộc

Mỗi bằng chứng phải ghi:

- Thời gian bắt đầu/kết thúc và timezone.
- Environment, namespace, service/version và test run ID.
- Pod/container, node, PID hoặc process start time khi phù hợp.
- JVM version/flags và container requests/limits.
- Workload rate, concurrency, payload profile và duration.
- Công cụ/metric/query/command đã dùng.
- Đơn vị, aggregation window và cách tính.
- Điều kiện trước khi chụp: warm-up, traffic, drain, GC hoặc idle.

### 3.3. Giữ nguyên dữ liệu gốc

Lưu raw metrics/histograms và log đã lọc theo chính sách dữ liệu. Dashboard screenshot chỉ là bản trình bày; báo cáo nên đính kèm export CSV/JSON hoặc query result có thể kiểm tra lại khi được phép.

Không chỉnh sửa giá trị gốc để làm biểu đồ đẹp. Nếu aggregate hoặc transform dữ liệu, ghi rõ query, bucket, sampling interval và phép biến đổi.

### 3.4. Bảo vệ dữ liệu

Redact credential, token, PII, connection string và payload nhạy cảm. Thread dump, heap dump, JFR và log có thể chứa dữ liệu production; lưu ở nơi được phê duyệt, giới hạn quyền truy cập và đặt retention phù hợp.

## 4. Inventory và ownership matrix

Trước khi tính capacity, liệt kê resource cùng owner, điểm cấp phát và điều kiện release.

| Resource | Owner/component | Cấp phát | Release/cleanup | Bằng chứng |
|---|---|---|---|---|
| Request context | HTTP server/framework | Nhận request | Response complete/cancel | In-flight count |
| JDBC connection | DataSource/pool | Acquire lease | Close connection handle | Active/idle/pending |
| HTTP connection | HTTP client pool | Connect/reuse | Pool eviction/client close | Per-route pool metrics |
| File/stream | Application/channel | Open | close/try-with-resources | FD inventory |
| Worker thread | Executor | Submit/execute | Task end/shutdown | Thread dump/count |
| Queue slot | Executor/application queue | Enqueue | Dequeue/drop/cancel | Queue depth |
| Direct buffer | JDK/framework allocator | Allocate/retain | Cleaner hoặc release API | Buffer/allocator metrics |
| Socket | Client/server transport | Connect/accept | Close/cancel | ss + pool metrics |
| Scheduled task | Scheduler | Schedule | Cancel/shutdown | Scheduler queue |
| Permit/lease | Limiter/coordinator | Acquire | Release/expiry/recovery | Active permit metrics |

Nếu ownership chuyển giữa component, mô tả rõ thời điểm chuyển và bên nhận trách nhiệm cleanup. Một resource không có owner rõ là rủi ro cần ghi trong báo cáo.

### 4.1. Lifecycle states

Với mỗi resource, mô tả các trạng thái phù hợp:

1. Not allocated.
2. Allocated/acquired.
3. In use/owned.
4. Returned/released/closed.
5. Reusable in pool hoặc reclaimed.
6. Expired/evicted.

Đối với resource pooled, release thường đưa resource về pool chứ không đóng socket/native memory ngay. Báo cáo phải phân biệt returned-to-pool với physically closed/reclaimed.

## 5. Mô hình ngân sách per-instance và fleet

### 5.1. Capacity per-instance

Đo sustainable capacity của một replica bằng goodput trong khi p95/p99, error rate, CPU, memory, queue và dependency wait vẫn đạt SLO. Không dùng throughput tức thời ở saturation làm capacity.

\[
C_{\text{instance,safe}} =
C_{\text{instance,measured}} \times (1-h)
\]

h là headroom được chọn dựa trên biến động workload, burst, tail latency, GC và thời gian autoscaling.

### 5.2. Số replica phục vụ đỉnh

Một mô hình ví dụ:

\[
N_{\text{serving peak}} =
N_{\text{HPA max}} + N_{\text{surge Ready}}
\]

Chỉ cộng surge replica vào throughput khi chúng đã Ready và có thể nhận tải. Pod Terminating không được coi là capacity nhận request mới.

### 5.3. Số process còn giữ resource

\[
N_{\text{resource peak}} =
N_{\text{serving peak}} +
N_{\text{terminating overlap}} +
N_{\text{other concurrent workers}}
\]

Dùng N_resource để tính connection pools, thread, FD, memory, buffer và lease có thể còn được giữ trong drain/rollout.

### 5.4. Fleet local capacity

\[
C_{\text{fleet,local}} =
N_{\text{serving peak}} \times C_{\text{instance,safe}}
\]

Giả định replica có workload tương đương. Nếu traffic skew hoặc zone placement làm replica không đồng đều, dùng capacity theo nhóm hoặc theo zone.

### 5.5. Budget count và bytes

Với resource count:

\[
R_{\text{fleet}} =
N_{\text{resource peak}} \times R_{\text{per process}}
+ R_{\text{background}}
\]

R_background ở đây chỉ gồm tài nguyên cố định hoặc workload bên ngoài chưa được tính trong N_resource; không cộng lại worker/process đã nằm trong N_resource.

Với memory/bytes, cộng theo vùng ownership và tránh double-count metric có accounting chồng lấp. Không cộng RSS, heap used và direct memory như ba vùng độc lập nếu metric đã bao gồm nhau.

## 6. Tính ngân sách downstream chung

### 6.1. Fan-out

Với dependency j, f_j là số call trung bình tới dependency trên mỗi request service:

\[
\lambda_j = \lambda_{\text{service}} \times f_j
\]

Tính cả retry, hedge, cache miss, fallback và background jobs. Nếu fan-out khác nhau theo endpoint/tenant, báo cáo từng class thay vì chỉ dùng trung bình fleet.

### 6.2. Rate budget

Nếu dependency cấp R_j calls/second:

\[
\lambda_{\text{service}} \le \frac{R_j}{f_j}
\]

### 6.3. Concurrency budget

Theo Little's Law, nếu mỗi call giữ resource trung bình W_j giây và dependency budget là K_j:

\[
L_j = \lambda_{\text{service}} \times f_j \times W_j
\]

\[
\lambda_{\text{service}} \le
\frac{K_j}{f_j \times W_j}
\]

W_j phải là thời gian giữ resource tại dependency, không tự động lấy end-to-end latency của request nếu thời gian đó còn gồm queue wait hoặc pool acquire.

### 6.4. Connection và byte budget

Connection cap, concurrent stream cap và request concurrency là các đại lượng khác nhau. HTTP/2 có thể multiplex nhiều stream trên một TCP connection; connection idle vẫn tiêu thụ backend connection budget.

Nếu dependency giới hạn B_j bytes/second và mỗi request chuyển b_j bytes:

\[
\lambda_{\text{service}} \le \frac{B_j}{b_j}
\]

Với payload skew, tính p95/p99/hard max và streaming pending bytes; average payload một mình có thể che burst lớn.

### 6.5. Global safe budget

\[
B_{\text{service}} =
B_{\text{hard}} -
B_{\text{other callers}} -
B_{\text{reserve}}
\]

Reserve dành cho admin, monitoring, migration, recovery, failover và sai số đo. Một service không được lấy toàn bộ hard capacity của dependency.

### 6.6. Capacity cuối cùng

Quy đổi các constraint về cùng đơn vị service request rate:

\[
C_{\text{service,safe}} =
\min(C_{\text{fleet,local}}, C_{\text{DB}}, C_{\text{HTTP}},
C_{\text{broker}}, C_{\text{bytes}}, \ldots)
\]

Nếu hai constraint khác đơn vị, giữ chúng riêng và kiểm tra đồng thời thay vì so trực tiếp số lượng không cùng đơn vị.

## 7. Resource budget phải có trong báo cáo

| Nhóm | Per-instance evidence | Fleet/shared evidence | Budget cần kết luận |
|---|---|---|---|
| CPU | Usage, throttling, request/limit | Node allocatable, total requests/usage | Safe CPU demand |
| Heap | Used/committed/max, after-GC | Tổng heap và replica peak | Heap headroom |
| Native | Direct/mapped, NMT, RSS | Tổng container working set | Native/container margin |
| Thread | Platform/virtual, pool active | Tổng threads/PID/node | Thread/stack budget |
| FD | Open FD, soft/hard limit | Node file-nr/file-max | FD headroom |
| Socket | TCP state, connection churn | NAT/conntrack/remote cap | Socket budget |
| DB pool | Active/idle/pending/acquire wait | Tổng connections mọi caller | DB connection quota |
| HTTP pool | Per-host/total active | Remote concurrency/rate | API quota |
| Queue | Depth, oldest age, pending bytes | Tổng pending work/bytes | Backpressure limit |
| Buffer | Direct count/bytes/allocator | Tổng bytes theo peak process | Buffer budget |

Mỗi dòng phải có nguồn metric, baseline, peak, configured limit, safe budget và kết luận. Nếu không đo được một dòng, ghi NOT MEASURED cùng rủi ro; không tự gán PASS.

## 8. Ma trận kiểm thử bắt buộc

### 8.1. Baseline

Chạy service sau startup/warm-up với tải thấp hoặc idle. Ghi process identity, resource metrics, pool size, queue, heap/GC và downstream state.

### 8.2. Ramp và steady load

Tăng offered load theo từng bậc, giữ đủ lâu để latency/resource ổn định. Tìm saturation knee và sustainable operating point.

### 8.3. Peak/fleet

Đưa HPA tới maxReplicas, kiểm tra tổng pool, thread, memory, FD, queue và downstream calls. Chạy rollout ở maxSurge để đo overlap.

### 8.4. Spike

Tăng tải nhanh để đánh giá burst, admission, queue bound, pool acquire và retry amplification. Xác nhận hệ thống từ chối/backpressure trước khi cạn tài nguyên.

### 8.5. Soak

Giữ workload gần operating limit trong thời gian đủ dài để quan sát leak, pool growth, direct memory, FD, thread và queue drift.

### 8.6. Failure/degradation

Giả lập một hoặc nhiều tình huống:

- Database latency tăng hoặc failover.
- Remote API chậm, timeout hoặc trả 429/5xx.
- Một Pod crash khi giữ connection/permit.
- Một node/zone mất.
- Limiter/coordinator mất kết nối.
- Consumer bị cancel trong khi xử lý message.

### 8.7. Cleanup/recovery

Ngừng load generator, dừng admission, drain in-flight work, cancel phần còn lại, shutdown executor và đóng client/pool. Lấy snapshot ngay sau cleanup và sau idle/eviction window. Nếu cần, thực hiện restart theo test procedure rồi kiểm tra recovery và không lặp side effect.

| Run | Mục tiêu | Snapshot chính |
|---|---|---|
| T0 | Baseline | E-BASE |
| T1 | Steady per-instance | CPU/heap/pool/latency |
| T2 | Fleet peak | N_serving, N_resource, downstream aggregate |
| T3 | Spike/failure | Rejection, timeout, queue, recovery |
| T4 | Immediately after cleanup | Active task/lease/FD/socket/buffer |
| T5 | Idle/eviction plateau | Pool, memory, FD và thread trend |
| T6 | Soak/restart verification | Drift, duplicate side effect, recovery |

## 9. Bằng chứng CPU và compute cleanup

CPU không được “close” như socket; cần chứng minh công việc nền đã dừng và CPU trở về baseline phù hợp.

Thu thập:

- Container CPU usage và throttled time.
- Process CPU time.
- Runnable thread count và executor active count.
- Load generator offered rate và service goodput.
- CPU profile hoặc flame graph nếu cần xác định hotspot.

Sau khi ngừng tải:

- Offered/accepted rate về mức idle.
- Không còn worker chạy vòng lặp hoặc retry vô hạn.
- Scheduled task/consumer không tiếp tục tạo công việc mới.
- CPU usage trở về idle band đã đo.

Nếu CPU vẫn cao, lấy thread dump/profile để tìm worker còn hoạt động. Không kết luận cleanup thành công chỉ vì endpoint không còn nhận request.

## 10. Bằng chứng heap và object retention

### 10.1. Đo heap

Ghi heap used, committed, max, allocation rate, GC count/time và post-GC trend. So sánh cùng process qua baseline, peak, drain và idle.

### 10.2. Chứng minh object không còn bị giữ

Nếu nghi retention, heap histogram hoặc heap dump có kiểm soát có thể cho thấy class/object giữ request, stream, buffer wrapper, queue entry hoặc cache value. Báo cáo phải mô tả reference path và owner.

Không ép System.gc() để tạo bằng chứng cleanup. GC timing không phải lifecycle API và forced GC có thể làm sai lệch hành vi thực tế.

### 10.3. Tiêu chí hợp lệ

Heap không nhất thiết trở về đúng baseline từng byte. JIT, class loading, cache và allocator có thể làm plateau mới cao hơn. Chấp nhận khi post-GC trend ổn định, không tăng theo số request đã xử lý và object retention phù hợp budget.

## 11. Bằng chứng direct/off-heap/native memory

### 11.1. BufferPoolMXBean

Ghi count, memoryUsed và totalCapacity của direct/mapped pools. Một số runtime có thể báo giá trị unavailable; xử lý giá trị đó là unknown, không biến thành zero.

### 11.2. NMT

Nếu Native Memory Tracking được bật từ lúc JVM khởi động, lấy summary và baseline/diff:

~~~bash
jcmd <pid> VM.native_memory baseline
# Run the load/cleanup phase, then compare against the baseline.
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Lấy baseline tại B0 trước khi bắt đầu workload; chạy lệnh summary.diff tại peak hoặc sau cleanup để so sánh cùng process với mốc đó. NMT không bao phủ mọi allocation của thư viện native bên thứ ba. Đối chiếu với RSS, cgroup memory, allocator metrics và process mappings.

### 11.3. Pooled allocator

Pooled allocator có thể giữ arena/chunk để tái sử dụng sau khi buffer được release. Vì vậy cần đo cả in-use/active bytes và reserved/committed bytes nếu framework cung cấp.

Bằng chứng tốt gồm:

- Active buffer/reference count trở về zero hoặc baseline dự kiến.
- Pending task không còn giữ buffer.
- Allocator used bytes giảm hoặc ổn định theo contract.
- Reserved bytes có plateau và nằm trong configured cap.
- Không tăng dần qua nhiều chu kỳ load/idle.

Không yêu cầu RSS luôn giảm ngay về baseline; kernel và allocator có thể giữ page để tái sử dụng.

### 11.4. Reference counting

Với framework như Netty, ghi retain/release ownership, leak detector result và refCnt ở các điểm kiểm thử phù hợp. Mỗi retain phải có release tương ứng; không đọc hoặc sử dụng buffer sau khi reference count đã về zero.

## 12. Bằng chứng thread, executor và queue

Ghi:

- JVM platform thread count và virtual thread count nếu runtime expose.
- Executor pool size, active count, queue depth và completed task.
- Blocked/waiting thread và stack trace của worker lâu nhất.
- Scheduler queue và consumer in-flight count.

Sau cleanup:

- Không còn business task active ngoài allowlist.
- Executor đã terminated hoặc có danh sách task còn sống cùng lý do.
- Task chưa chạy được cancel/drop theo policy và reservation được release.
- Queue depth và pending bytes về baseline.
- Worker không phản hồi được ghi nhận là timeout/failure, không báo PASS giả.

Interrupt chỉ là yêu cầu hợp tác. Future cancelled không chứng minh underlying task đã dừng. Dùng awaitTermination hữu hạn và xác nhận thread/resource thực tế.

## 13. Bằng chứng file descriptor và socket

### 13.1. Process FD

~~~bash
PID=12345
cat /proc/$PID/limits
ls -1 /proc/$PID/fd | wc -l
lsof -nP -p $PID
~~~

Ghi soft/hard RLIMIT_NOFILE, số FD mở và phân loại file/socket/pipe/anon_inode/deleted file. Nếu cần kiểm tra node-wide handle:

~~~bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
~~~

### 13.2. TCP states

~~~bash
ss -s
ss -tanp
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
~~~

CLOSE_WAIT kéo dài có thể chỉ ra local application chưa close socket. TIME_WAIT thường tồn tại sau khi process đã close socket và không phải FD đang mở của process. ESTABLISHED idle có thể là keep-alive pool hợp lệ.

### 13.3. Tiêu chí cleanup

- FD count trở về baseline/plateau dự kiến sau drain.
- Không có xu hướng FD tăng qua nhiều chu kỳ.
- CLOSE_WAIT không tiếp tục tích lũy.
- Established connections khớp pool/client policy.
- TIME_WAIT giảm theo TCP lifecycle; không đếm nó như process FD.
- Deleted-open file và socket không rõ owner được điều tra.

Nếu Pod Terminating vẫn tồn tại, ghi rõ process cũ còn giữ resource và khi nào nó kết thúc.

## 14. Bằng chứng connection pool và downstream

### 14.1. Database pool

Ghi max, active, idle, pending, acquire wait, timeout, connection creation/close và leak detection nếu pool hỗ trợ.

Sau cleanup, mọi lease phải được return hoặc connection bị close theo policy. Idle connections có thể vẫn mở trong pool; đó không phải leak nếu tổng số nằm trong max và pool owner vẫn hoạt động.

### 14.2. HTTP pool

Ghi total/per-route connections, active/idle, stream concurrency nếu HTTP/2, pending acquire, connection churn và response body lifecycle.

Kiểm tra non-2xx, exception, timeout, retry và cancellation path đều consume/close response body theo contract.

### 14.3. Global dependency budget

Aggregate mọi caller dùng chung backend. Không chỉ cộng pool của service đang đánh giá nếu database/API còn được service khác, job hoặc admin sử dụng.

Bằng chứng cần cho thấy:

- Total active/idle connections.
- Downstream request rate và concurrency.
- Quota được cấp và quota đang dùng.
- Rejection/limiter wait.
- Reserve cho other callers.
- Hành vi khi replica scale-out/scale-in.

## 15. Bằng chứng queue, buffer và permit

### 15.1. Queue

Ghi queue count, oldest age, enqueue/dequeue/reject rate và pending bytes. Sau drain, queue phải rỗng hoặc còn đúng số task được lưu bền vững theo recovery contract.

### 15.2. Buffer

Ghi direct/mapped buffer count, bytes, allocator active/used/reserved và reference count nếu có. Chứng minh release/return diễn ra sau success, exception, timeout và cancellation.

### 15.3. Permit và lease

Ghi acquired, active, released, expired, revoked và recovered permit. Lease expiry không tự dừng operation cũ; nếu permit được cấp lại, cần cancellation/deadline và fencing/idempotency khi stale owner có thể ghi side effect.

## 16. Thiết kế phép so sánh trước và sau cleanup

### 16.1. Snapshot timeline

| Mốc | Điều kiện | Câu hỏi |
|---|---|---|
| B0 | Warm-up xong, tải thấp | Baseline ổn định là bao nhiêu? |
| P1 | Steady peak | Resource nào tăng theo tải? |
| P2 | Peak sau scale/rollout | Tổng fleet có vượt budget không? |
| D0 | Ngừng admission, bắt đầu drain | Còn bao nhiêu in-flight work? |
| D1 | Drain/cancel/close hoàn tất | Owner đã release những gì? |
| I1 | Sau idle/eviction window | Resource có plateau hoặc reclaim không? |
| R1 | Sau restart/recovery nếu cần | Có leak/duplicate side effect tái diễn không? |

### 16.2. Cùng process hay process mới

Ưu tiên so sánh cùng PID/process start time để phân biệt cleanup với process restart. Nếu restart là một phần test, đánh dấu rõ boundary; không nói resource “đã được release bởi application cleanup” khi thực tế OS reclaim do process exit.

### 16.3. Delta và plateau

Với metric M:

\[
\Delta M = M_{\text{after}} - M_{\text{baseline}}
\]

Đánh giá cả giá trị và slope qua nhiều snapshot. Một delta dương nhỏ có thể là cache/pool warm-up; slope dương liên tục qua nhiều chu kỳ là dấu hiệu cần điều tra.

### 16.4. Expected retained resources

Định nghĩa allowlist các resource hợp lệ sau cleanup:

- HTTP/database idle pool trong max size.
- Cache có bounded weight/TTL.
- JVM internal threads.
- Logging/metrics exporter thread còn hoạt động trước process exit.
- Allocator reserved chunks có cap.

Mỗi mục cần owner, giới hạn, eviction/close policy và metric. Không dùng allowlist để hợp thức hóa resource không có bound.

## 17. Tiêu chí PASS/FAIL

Các threshold cụ thể phải được chốt trước khi chạy test. Bảng dưới là khung, không phải ngưỡng phổ quát.

| Hạng mục | PASS khi | FAIL khi |
|---|---|---|
| Capacity | Goodput đạt target và SLO | Goodput thiếu hoặc tail/error vượt SLO |
| CPU | Không sustained throttling/saturation ngoài budget | CPU pressure làm latency tăng |
| Memory | Heap/native/RSS trong budget, trend ổn định | OOM, limit pressure hoặc drift không giải thích |
| Threads | Pool/worker bounded, shutdown hoàn tất | Worker/task tăng hoặc không dừng không có owner |
| FD/socket | Dư headroom, không tăng liên tục | Gần limit, CLOSE_WAIT/FD leak tăng |
| Connection | Tổng pool/active trong global budget | Backend cap bị vượt hoặc acquire wait tăng |
| Queue/buffer | Bounded count/bytes, cleanup về plateau | Pending bytes/allocator active tăng không giới hạn |
| Cleanup | Close/release được chứng minh bằng API và metric | Chỉ dựa vào Future cancelled hoặc process restart |
| Reproducibility | Có raw evidence và test config | Chỉ có ảnh/chụp không timestamp |
| Report | Giả định, đơn vị và rủi ro rõ | Kết luận không truy nguyên được |

### 17.1. NOT MEASURED không phải PASS

Nếu không có metric direct memory, không thể kết luận off-heap ổn định chỉ từ heap. Nếu không có process identity, không thể khẳng định FD đã giảm do cleanup thay vì restart. Ghi NOT MEASURED và ảnh hưởng của khoảng trống tới độ tin cậy.

### 17.2. Giới hạn chấp nhận được

Một resource có thể không về đúng baseline ngay nhưng vẫn đạt nếu có contract pooling rõ, configured maximum, plateau, eviction và không có xu hướng tăng qua soak. Báo cáo phải chứng minh các điều kiện đó.

## 18. Ví dụ tính capacity và ngân sách

Ví dụ giả định:

| Tham số | Giá trị |
|---|---:|
| Sustainable capacity mỗi Pod | 75 request/s |
| HPA max | 8 |
| Surge replica Ready | 2 |
| Terminating overlap | 1 |
| DB calls trung bình/request | 1,1 |
| DB hold time trung bình | 40 ms |
| DB concurrency budget cho service | 90 |
| DB rate budget cho service | 700 calls/s |
| HTTP calls trung bình/request | 0,4 |
| HTTP API rate budget | 240 calls/s |
| DB pool max mỗi process | 7 connections |

### 18.1. Replica phục vụ và process giữ resource

\[
N_{\text{serving peak}} = 8 + 2 = 10
\]

\[
N_{\text{resource peak}} = 10 + 1 = 11
\]

Local fleet capacity:

\[
C_{\text{fleet,local}} = 10 \times 75 = 750\ requests/s
\]

### 18.2. DB concurrency constraint

\[
C_{\text{DB,concurrency}} =
\frac{90}{1.1 \times 0.040}
\approx 2045\ requests/s
\]

### 18.3. DB rate constraint

\[
C_{\text{DB,rate}} = \frac{700}{1.1}
\approx 636\ requests/s
\]

### 18.4. HTTP rate constraint

\[
C_{\text{HTTP}} = \frac{240}{0.4}
= 600\ requests/s
\]

### 18.5. Capacity tổng hợp

\[
C_{\text{service}} = \min(750, 2045, 636, 600)
= 600\ requests/s
\]

Nếu chọn headroom 15% cho workload variation:

\[
C_{\text{operating}} = 600 \times 0.85 = 510\ requests/s
\]

HTTP API là constraint chặt nhất. Global limiter nên giữ operating rate quanh 510 requests/s theo workload mix này, còn local per-Pod admission bảo vệ từng instance.

### 18.6. DB pool budget

\[
P_{\text{DB,fleet}} = 11 \times 7 = 77\ connections
\]

77 nằm dưới budget 90, còn 13 connections headroom trong giả định. Nếu worker/migration/other caller dùng cùng database, phải trừ phần đó trước khi kết luận.

### 18.7. Diễn giải

Ví dụ cho thấy local capacity 750 req/s không phải service operating capacity. HTTP quota giới hạn toàn fleet ở 600 req/s; sau headroom, operating target là 510 req/s. Hai Pod Terminating không nhận tải mới nhưng vẫn được tính vào DB pool/process resource vì có thể còn giữ connection trong drain.

## 19. Mẫu báo cáo cuối kỳ

Người học nộp báo cáo theo cấu trúc sau. Thay toàn bộ giá trị minh họa bằng số liệu đo thật và gắn Evidence ID.

~~~markdown
# Resource Budget and Reclamation Assessment

## 1. Executive summary
- Service/version/environment:
- Test window and run ID:
- Sustainable capacity per instance:
- Peak serving replicas / peak resource-holding processes:
- Fleet operating capacity:
- Binding downstream constraint:
- Cleanup result:
- Overall decision: PASS / PASS WITH RISKS / FAIL

## 2. Scope and assumptions
- Workload mix and payload profile:
- Deployment/HPA/rollout settings:
- Dependencies and other callers:
- SLO and acceptance thresholds:
- Known limitations:

## 3. Resource inventory and ownership
| Resource | Owner | Per-instance cap | Fleet/shared cap | Release contract |
|---|---|---:|---:|---|

## 4. Capacity calculations
- N_serving peak:
- N_resource peak:
- Per-instance sustainable capacity:
- CPU/memory/thread/FD/socket/pool/queue budgets:
- Fan-out and retry assumptions:
- Downstream rate/concurrency/connection/byte constraints:
- Final operating capacity and headroom:

## 5. Test design
- Baseline, ramp, steady, peak, spike, soak, failure and cleanup runs:
- Load generator configuration:
- Data set and repeatability:

## 6. Results
| Metric | Baseline | Peak | Immediately after cleanup | Idle plateau | Budget | Evidence |
|---|---:|---:|---:|---:|---:|---|

## 7. Reclamation evidence
- In-flight tasks and executor termination:
- Thread and queue results:
- FD/socket results:
- DB/HTTP pool lease results:
- Heap/direct/native/buffer results:
- Resource retained by design and its bound:

## 8. Findings and remediation
- Finding:
- Evidence:
- Root cause:
- Change or mitigation:
- Retest result:

## 9. Risks and unmeasured areas
- NOT MEASURED:
- Assumptions:
- Residual risk:
- Follow-up owner and due date:

## 10. Final decision
- PASS / PASS WITH RISKS / FAIL:
- Approved operating rate:
- HPA/rollout limits:
- Downstream quotas:
- Required alerts/runbook:
- Reviewer and date:

## Appendix
- Raw metric exports and query:
- Commands and tool versions:
- JVM flags and container configuration:
- Test scripts and checksums:
- Thread dump/JFR/NMT/heap evidence references:
~~~

## 20. Mẫu bảng evidence trước/trong/sau

Điền một dòng cho mỗi metric có ý nghĩa. Dùng cùng đơn vị và cùng process identity nếu so sánh lifecycle.

| Metric | Baseline B0 | Peak P1/P2 | Cleanup D1 | Idle I1 | Budget/expected plateau | Evidence ID |
|---|---:|---:|---:|---:|---:|---|
| Goodput req/s | | | | | SLO target | |
| CPU cores / throttling | | | | | Per-container budget | |
| Heap used / after-GC | | | | | Heap budget | |
| Direct memory bytes | | | | | Direct/allocator cap | |
| RSS / cgroup memory | | | | | Container limit | |
| Platform threads | | | | | Thread budget | |
| Active executor tasks | | | | | 0 hoặc allowlist | |
| Queue count / bytes | | | | | Queue cap | |
| Open FD | | | | | RLIMIT headroom | |
| ESTABLISHED sockets | | | | | Pool/remote cap | |
| CLOSE_WAIT | | | | | Không tăng kéo dài | |
| DB active/idle/pending | | | | | Global DB budget | |
| HTTP active/pending | | | | | Remote quota | |
| Active permits/leases | | | | | Global concurrency cap | |

Nếu metric không tồn tại ở một phase, ghi N/A và lý do. Không bỏ cột chỉ vì kết quả không thuận lợi.

## 21. Rubric chấm điểm 100

| Hạng mục | Điểm | Bằng chứng để đạt điểm tối đa |
|---|---:|---|
| Scope, workload và tính tái lập | 10 | Workload/config/version/time rõ, raw evidence truy nguyên được |
| Inventory và ownership | 10 | Đủ resource, owner, acquire/release contract và lifecycle |
| Capacity per-instance | 10 | Goodput/SLO/saturation/headroom có số đo |
| Fleet và downstream budget | 20 | N_serving/N_resource/N_available, fan-out, Little's Law, global quota tính đúng |
| Resource budget | 15 | CPU, heap/native, thread, FD/socket, pool, queue/buffer có cap và headroom |
| Cleanup evidence | 20 | Trước/trong/sau, task/lease/FD/socket/buffer chứng minh release hoặc plateau hợp lệ |
| Findings và remediation | 10 | Root cause dựa trên evidence, retest và residual risk |
| Report quality | 5 | Kết luận rõ, đơn vị đúng, evidence ID và giới hạn được nêu |
| **Tổng** | **100** | |

### 21.1. Điều kiện đạt

Ngưỡng gợi ý:

- 85–100: PASS.
- 70–84: PASS WITH RISKS, cần action plan có owner/deadline.
- Dưới 70: FAIL, cần bổ sung đo/kiểm thử.

Điều kiện bắt buộc dù tổng điểm cao:

- Không có bằng chứng capacity per-instance hoặc global downstream budget.
- Không có bằng chứng cleanup sau khi dừng tải.
- Có resource vượt hard limit hoặc xu hướng leak chưa được xử lý.
- Dùng Future cancelled/process restart làm bằng chứng duy nhất cho cleanup.
- Báo cáo ghi số giả định như số đo thực tế.

## 22. Câu hỏi bảo vệ báo cáo

Người học phải giải thích được:

1. Vì sao N_serving peak và N_resource peak khác nhau?
2. Vì sao local pool cap không bảo vệ được database khi HPA scale-out?
3. Fan-out và retry làm thay đổi downstream request rate thế nào?
4. Khi nào dùng Little's Law với connection hold time, và vì sao không dùng tùy tiện p99?
5. Vì sao HTTP/2 connection count không bằng concurrent request count?
6. Vì sao heap ổn định không chứng minh native memory ổn định?
7. Khi nào direct buffer memory có thể plateau ở mức cao mà không phải leak?
8. Vì sao CLOSE_WAIT và TIME_WAIT phải được diễn giải khác nhau?
9. Future.cancel(true) có chứng minh worker đã dừng không?
10. Evidence nào chứng minh task/permit/connection đã release?
11. Nếu RSS không giảm sau cleanup nhưng allocator active bytes về baseline, bạn kết luận thế nào?
12. Nếu một Pod crash khi giữ global permit, hệ thống phục hồi quota ra sao?

## 23. Lỗi làm báo cáo mất tính thuyết phục

- Chỉ đưa screenshot dashboard, không có query/export hoặc timestamp.
- Ghi pool max nhưng không tính pool nhân theo replica.
- Dùng HPA current replicas thay cho peak deployment model.
- Cộng Pod Terminating vào throughput nhưng bỏ qua resource nó còn giữ.
- Dùng một giá trị latency end-to-end làm connection hold time.
- Bỏ retry, hedge hoặc background caller khỏi fan-out.
- So sánh RSS với heap như hai vùng độc lập.
- Gọi TIME_WAIT là FD còn mở trong process.
- Gọi idle pooled connection là leak mà không kiểm tra pool bound.
- Kết luận direct memory đã reclaim chỉ từ heap histogram.
- Kết luận task đã dừng chỉ từ Future.isCancelled().
- Không đo sau idle/eviction window.
- Không ghi những phần NOT MEASURED.
- Không retest sau remediation.

## 24. Checklist nộp bài

### Báo cáo và phép tính

- [ ] Có executive summary và quyết định PASS/PASS WITH RISKS/FAIL.
- [ ] Workload mix, SLO, version, environment và test window rõ.
- [ ] Có inventory resource, owner và lifecycle.
- [ ] Có N_serving, N_resource và N_available.
- [ ] Có capacity per-instance và fleet capacity.
- [ ] Có fan-out, retry, rate/concurrency/connection/byte budget.
- [ ] Có global reserve và quota của other callers.
- [ ] Có resource budget CPU/memory/thread/FD/socket/pool/queue/buffer.

### Bằng chứng

- [ ] Baseline, peak, cleanup và idle snapshots có timestamp.
- [ ] Raw metric/query/command và Evidence ID được lưu.
- [ ] JVM heap/direct/NMT/RSS được phân biệt.
- [ ] Thread/executor/queue state được kiểm tra.
- [ ] FD và TCP state được kiểm tra.
- [ ] DB/HTTP pool active/idle/pending được kiểm tra.
- [ ] Buffer/allocator active và reserved được phân biệt.
- [ ] Cleanup success/error/timeout/cancel paths được kiểm thử.
- [ ] Không dùng restart làm bằng chứng duy nhất cho application cleanup.

### Kết luận

- [ ] Operating capacity có headroom và binding constraint rõ.
- [ ] Resource còn giữ sau cleanup có owner và configured bound.
- [ ] Leak/risk có remediation và retest hoặc action plan.
- [ ] Mọi khoảng trống được ghi NOT MEASURED.
- [ ] Report có thể được reviewer tái lập và kiểm tra.

Đánh giá cuối kỳ chỉ hoàn tất khi báo cáo nối được capacity model với bằng chứng vận hành. Capacity per-instance phải đạt SLO; fleet budget phải tính đúng số replica có thể nhận tải và số process còn giữ resource; downstream quota phải bao gồm fan-out, retry và caller khác. Sau khi dừng tải, người học cần chứng minh task, thread, FD, socket, connection lease, queue và buffer đã được close/release hoặc trở về plateau có giới hạn. Kết luận tốt phải phân biệt resource được reclaim, resource được trả về pool để tái sử dụng và resource chưa đo được; mọi rủi ro còn lại cần có owner và kế hoạch xử lý.
