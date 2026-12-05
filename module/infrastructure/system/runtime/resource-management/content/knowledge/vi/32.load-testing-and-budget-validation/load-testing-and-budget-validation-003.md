# Load test, stress test, spike test và soak test

## 1. Vì sao cần kiểm thử tải và xác minh ngân sách tài nguyên?

Một service có thể chạy tốt với vài request thử nghiệm nhưng suy giảm khi có hàng nghìn request đồng thời, một đợt traffic tăng đột ngột hoặc workload kéo dài nhiều giờ. Lúc tải tăng, hệ thống không chỉ cần đủ CPU. Nó còn phải giữ đủ heap và native memory, thread, file descriptor, socket, connection pool, executor worker, queue và buffer để hoàn tất công việc trong giới hạn latency đã cam kết.

Kiểm thử tải trả lời các câu hỏi:
- Hệ thống phục vụ được bao nhiêu request/giây ở mức chất lượng đã đặt?
- Latency và error rate thay đổi thế nào khi concurrency tăng?
- Tài nguyên nào chạm giới hạn trước: CPU, heap, direct memory, thread, socket, connection pool hay downstream?
- Khi tải tăng vượt capacity, hệ thống degrade có kiểm soát hay cạn tài nguyên?
- Sau burst hoặc tải dài, hệ thống có phục hồi về baseline không?
- Capacity hiện tại có đủ cho peak traffic và headroom dự kiến không?

Bốn kiểu kiểm thử thường dùng là load test, stress test, spike test và soak test. Chúng có thể dùng cùng workload nhưng trả lời các câu hỏi khác nhau. Cần thiết kế mục tiêu, thời lượng, profile tải, SLO và tiêu chí dừng trước khi chạy.

## 2. Load test: xác minh tải dự kiến

Load test kiểm tra hệ thống dưới tải dự kiến trong điều kiện vận hành bình thường hoặc gần bình thường. Mục tiêu là xác nhận service đáp ứng SLO ở mức traffic thiết kế, đo throughput ổn định và xác minh resource budget.

Ví dụ:
- Traffic bình thường: 300 request/giây.
- Peak dự kiến: 700 request/giây.
- Transaction mix: 60% read, 30% write, 10% report.
- Thời gian giữ steady state: 30 phút.
- Mục tiêu: p95 latency dưới 300 ms, error rate dưới 0,5%, không có queue backlog tăng liên tục.

Các con số trên chỉ minh họa. SLO thật phải xuất phát từ contract và traffic profile của service.

Load test cần đo cả kết quả nghiệp vụ lẫn tài nguyên. Nếu RPS đạt nhưng connection pool pending tăng mãi, heap không trở về baseline hoặc CPU throttling liên tục, hệ thống chưa được xác minh an toàn.

## 3. Stress test: tìm giới hạn và cách hệ thống suy giảm

Stress test đẩy tải vượt mức thiết kế để tìm saturation point, failure boundary và hành vi khi quá tải. Mục tiêu không phải buộc hệ thống chạy vô hạn, mà xác định:
- Capacity tối đa còn giữ được SLO.
- Resource nào chạm giới hạn đầu tiên.
- Khi vượt giới hạn, hệ thống reject/backpressure hay tiếp tục nhận việc rồi cạn memory/thread.
- Sau khi giảm tải, hệ thống có tự phục hồi không.
- Có cần restart, scale hoặc can thiệp thủ công để phục hồi không.

Một profile đơn giản có thể tăng tải từng bậc: 50%, 75%, 100%, 125%, 150%, 200% capacity dự kiến. Mỗi bậc giữ đủ lâu để queue, pool và latency thể hiện xu hướng.

Stress test phải có stop condition rõ ràng. Không tiếp tục tăng tải sau khi error rate, memory pressure, connection saturation hoặc downstream impact vượt guardrail đã thống nhất.

## 4. Spike test: kiểm tra phản ứng với burst đột ngột

Spike test tạo một thay đổi tải rất nhanh, ví dụ từ 100 lên 1.000 request/giây trong vài giây, giữ trong một khoảng ngắn rồi giảm về baseline.

Nó kiểm tra:
- Admission control có giới hạn request mới không?
- Autoscaling có phản ứng đủ nhanh không?
- Executor queue và connection pool có hấp thụ burst trong budget không?
- Thread/connection creation có tạo overshoot?
- Cache cold start, JIT warmup hoặc connection establishment có làm latency tăng mạnh?
- Khi burst kết thúc, queue có drain và resource có trở về baseline không?

Spike test đặc biệt hữu ích cho hệ thống nhận traffic theo campaign, batch release, webhook burst hoặc reconnect storm.

Một service có thể pass load test ở steady 500 RPS nhưng fail spike test khi traffic tăng từ 50 lên 1.000 RPS trong 2 giây. Hai kết quả này không mâu thuẫn: chúng đo hai đặc tính khác nhau.

## 5. Soak test: kiểm tra độ bền trong thời gian dài

Soak test (endurance test) giữ tải ổn định hoặc có chu kỳ trong nhiều giờ, đôi khi nhiều ngày, để phát hiện vấn đề tích lũy theo thời gian.

Các vấn đề thường chỉ xuất hiện sau thời gian dài:
- Heap hoặc direct memory tăng dần do leak/retention.
- Thread, file descriptor hoặc socket tăng theo từng request.
- Connection pool không trả đủ connection sau một số exception path.
- Cache, queue hoặc metric cardinality tăng không giới hạn.
- GC pause hoặc fragmentation xấu dần.
- Scheduled task, retry hoặc timer tích lũy.
- Log/temp file chiếm disk.
- Connection bị stale hoặc pool churn tăng.

Soak test cần workload đại diện, dữ liệu đủ lớn và quan sát baseline sau warmup. Một snapshot đầu/cuối không đủ; cần trend và chu kỳ GC/traffic để phân biệt cache warmup với leak.

## 6. So sánh bốn kiểu kiểm thử

| Loại test | Hình dạng tải | Câu hỏi chính | Kết quả cần có |
|---|---|---|---|
| Load | Tải mục tiêu, giữ steady state | Đạt SLO ở tải dự kiến không? | Throughput, latency, resource budget |
| Stress | Tăng vượt tải mục tiêu tới saturation | Giới hạn ở đâu, degrade thế nào? | Capacity boundary, failure mode, recovery |
| Spike | Tăng/giảm rất nhanh | Có hấp thụ burst và phục hồi không? | Burst latency, rejection, drain/recovery |
| Soak | Tải kéo dài, thường có chu kỳ | Có leak hoặc suy giảm tích lũy không? | Resource trend, leak evidence, long-run stability |

Không thay thế loại test này bằng loại khác. Load test không chứng minh khả năng chịu spike; stress test ngắn không chứng minh không có leak; soak test ở tải thấp không chứng minh peak capacity.

## 7. Xác định workload model trước khi tạo tải

Workload model mô tả traffic thực tế mà test cần tái hiện:
- Request rate theo thời gian.
- Tỷ lệ từng operation.
- Payload size và phân phối kích thước.
- Read/write ratio.
- User think time hoặc pacing.
- Authentication/session behavior.
- Cache hit/miss ratio.
- Database query mix.
- Retry và timeout behavior.
- Số client/connection đồng thời.

Không chỉ gửi một endpoint lặp đi lặp lại nếu production có nhiều operation và dependency khác nhau. Một test chỉ đọc cache có thể báo capacity cao hơn nhiều so với workload có transaction ghi database.

### 7.1. Open model và closed model

**Closed workload model** có số virtual user cố định. Một user gửi request, chờ response rồi mới gửi request tiếp theo. Khi service chậm, tốc độ request phát ra tự giảm.

**Open workload model** phát request theo arrival rate đã định, độc lập với response completion. Nó phù hợp để mô phỏng traffic đến từ bên ngoài và thấy backlog/queue khi service chậm.

Closed model có thể che overload do tốc độ phát tải giảm theo latency. Open model giúp giữ arrival rate nhưng cần giới hạn generator để không tự cạn tài nguyên.

Chọn model theo nguồn traffic thực tế và ghi rõ trong report. Không so sánh RPS giữa hai test có model khác nhau mà không giải thích.

### 7.2. Virtual users không bằng concurrent requests

Một virtual user có thể chỉ có một request in-flight tại một thời điểm, nhưng một user cũng có thể tạo nhiều request song song. Số VU không trực tiếp bằng số thread server, số connection DB hoặc số request đang active.

Đo concurrency thực tế tại server và dependency thay vì suy ra từ cấu hình load generator.

## 8. Tính arrival rate, concurrency và thời gian chờ

Little's Law:

    L = lambda × W

Trong đó:
- L: số operation trung bình đang ở trong boundary.
- lambda: throughput qua boundary, ví dụ request/giây.
- W: thời gian trung bình operation ở trong boundary, tính bằng giây.

Nếu service xử lý 400 request/giây và thời gian response trung bình là 0,25 giây, concurrency trung bình gần 100 request. Khi latency tăng lên 2 giây mà arrival rate giữ nguyên, concurrency trung bình có thể tăng lên khoảng 800.

Đây là quan hệ trung bình trong trạng thái ổn định và phải dùng metric cùng boundary. Nó không dự báo p99 hoặc burst peak.

### 8.1. Đừng nhầm throughput với offered load

- Offered load: tốc độ generator cố gắng gửi.
- Accepted rate: tốc độ server nhận request.
- Completed throughput: tốc độ request hoàn tất.
- Rejected rate: tốc độ request bị từ chối.
- In-flight: số request đang xử lý/chờ.

Khi quá tải, offered load có thể cao hơn completed throughput. Chỉ báo cáo completed RPS sẽ che lượng request bị reject hoặc chưa hoàn tất; cần đo cả các đại lượng này.

## 9. Thiết kế load profile

Một profile nên mô tả các pha rõ ràng:

1. **Warmup:** khởi động JVM, class loading, JIT, cache và connection pool.
2. **Ramp-up:** tăng tải dần để tránh burst ngoài ý muốn.
3. **Steady state:** giữ tải mục tiêu đủ lâu để metric ổn định.
4. **Ramp-down:** giảm tải có kiểm soát.
5. **Recovery observation:** tiếp tục quan sát queue, pool, heap và thread sau khi generator dừng.

Ví dụ load test 45 phút:
- Warmup 5 phút ở 20% tải.
- Ramp-up 10 phút từ 20% tới 100%.
- Steady state 25 phút ở 100%.
- Ramp-down và quan sát phục hồi 5 phút.

Stress test có thể dùng step profile; spike test dùng sudden step; soak test giữ steady hoặc chu kỳ ngày/đêm trong thời gian dài.

Không tính warmup vào steady-state SLO nếu mục tiêu là capacity sau warmup, nhưng vẫn báo cáo cold-start nếu đó là yêu cầu production.

## 10. Chọn thời lượng và số lần lặp

Thời lượng phải đủ để quan sát điều muốn đo:
- Load test: đủ để throughput, latency và queue đạt trạng thái ổn định.
- Stress test: đủ lâu mỗi step để thấy saturation và resource response.
- Spike test: đủ dài để đo burst và recovery.
- Soak test: đủ lâu để leak hoặc drift có thể tích lũy.

Chạy lặp lại ít nhất khi kết quả bất thường hoặc thay đổi môi trường. Cùng một profile nhưng kết quả khác nhau có thể do noisy neighbor, cache state, JIT, GC, data skew hoặc downstream load.

Ghi số lần chạy, seed/randomness, version, cấu hình và thời gian. Không chọn riêng lần chạy tốt nhất để báo cáo.

## 11. Chuẩn bị môi trường kiểm thử

Môi trường cần đủ giống production ở các yếu tố ảnh hưởng tới capacity:
- CPU quota/core count và memory limit.
- JVM vendor/version, GC và JVM flags.
- Container/cgroup version.
- Replica count và autoscaling policy.
- Executor size/queue capacity.
- HTTP/JDBC connection pool.
- Database schema, index, data volume và query plan.
- Cache size/eviction/TTL.
- Network latency, TLS và DNS.
- Sidecar, agent và observability overhead.

Không nhất thiết phải có toàn bộ production scale để test hữu ích, nhưng cần hiểu khác biệt và cách extrapolate. Nếu DB nhỏ hơn production, kết quả DB bottleneck không thể đại diện trực tiếp cho production DB capacity.

### 11.1. Load generator cũng có thể là bottleneck

Theo dõi CPU, memory, network, open file descriptors và generator-side latency. Dùng nhiều generator khi cần, phân phối tải có kiểm soát và xác nhận tổng offered rate thực sự đạt mục tiêu.

Nếu generator CPU 100% hoặc socket cạn, server có thể trông như còn capacity dù test không gửi đủ tải.

## 12. Chuẩn bị dữ liệu và tính lặp lại

Dữ liệu test ảnh hưởng trực tiếp tới cache, index, lock và transaction:
- Dùng volume đủ lớn và phân phối key gần production.
- Tránh một key duy nhất nếu production có key distribution rộng.
- Tạo dữ liệu riêng hoặc namespace riêng cho test.
- Có reset/cleanup procedure.
- Ghi nhận cache cold/warm state.
- Kiểm soát data growth trong soak test.
- Tránh side effect không thể đảo ngược trên dữ liệu thật.

Một test chỉ dùng dataset nhỏ có thể giữ toàn bộ data trong cache và không thể hiện I/O thật. Ngược lại, data quá skew có thể tạo hot row/hot partition không đại diện.

## 13. Bộ metric bắt buộc ở tầng ứng dụng

Đo tối thiểu:
- Offered, accepted, completed và rejected request rate.
- Latency p50, p90, p95, p99 và max có ngữ cảnh.
- Error rate theo status/error class.
- Timeout và cancellation count.
- In-flight request.
- Queue depth, oldest task age và rejection.
- Executor active/max threads.
- Connection pool active/idle/pending và acquisition wait.
- Retry count và circuit breaker state.
- Payload size và response size nếu ảnh hưởng memory/network.

Average latency có thể che tail latency. Một service p50 50 ms nhưng p99 5 giây vẫn có thể vi phạm SLO đáng kể.

### 13.1. Histogram và coordinated omission

Dùng histogram đủ chi tiết quanh latency SLO. Với load generator kiểu closed-loop, khi server chậm, generator gửi ít request hơn; thời gian mà request lẽ ra được gửi nhưng không được gửi có thể bị thiếu khỏi latency distribution (coordinated omission).

Dùng open-loop/constant-arrival-rate hoặc hiệu chỉnh phù hợp khi cần đo latency dưới offered load cố định. Báo cáo load model và cách tính histogram để người đọc hiểu giới hạn phép đo.

## 14. CPU và scheduler metrics

Theo dõi:
- Process/container CPU utilization.
- CPU quota và throttled time/periods.
- CPU run queue/load nếu có.
- Per-thread CPU hoặc profiler sample.
- GC CPU và JIT compilation CPU.
- Context switching nếu cần.

CPU 100% trên container có thể là mức quota 1 core, không phải 100% toàn host. Container throttling có thể làm latency tăng dù host còn CPU rảnh.

Nếu CPU cao:
- Xem profiler để tìm hot method.
- Kiểm tra serialization, regex, compression và crypto.
- Kiểm tra lock contention và context switching.
- Phân biệt application CPU với GC/JIT CPU.

Nếu CPU thấp nhưng latency cao, tìm I/O wait, executor queue, connection pool pending, lock hoặc downstream wait.

## 15. Heap, GC và native memory metrics

Theo dõi:
- Heap used/committed/max và allocation rate.
- Old generation occupancy sau GC.
- GC count, pause duration và concurrent cycle.
- Metaspace và class count.
- Direct buffer pool used/capacity.
- RSS/PSS và container memory current/max.
- Native Memory Tracking categories khi bật.
- OOM event và memory pressure.

Heap tăng trong warmup rồi ổn định có thể là cache/JIT/class loading bình thường. Heap sau full GC tăng đều theo thời gian có thể gợi ý retention/leak, nhưng cần heap dump và object ownership để xác nhận.

Trong soak test, xem trend sau mỗi chu kỳ GC và so sánh các cửa sổ cùng tải. Không chỉ nhìn heap max hoặc một snapshot.

## 16. Thread, executor và queue metrics

Theo dõi:
- Platform thread count và virtual thread count nếu runtime hỗ trợ.
- Executor pool size, active workers và queue capacity.
- Queue depth/utilization và oldest task age.
- Queue wait và processing duration.
- Rejection rate và completed rate.
- Thread state: RUNNABLE, BLOCKED, WAITING, TIMED_WAITING.
- Thread creation/failure và PID cgroup usage.

Một executor có active threads chạm max và queue tăng liên tục thường đã bão hòa. Nhưng nếu active worker đang block chờ DB connection, tăng thread chỉ tăng số waiter. Dùng thread dump để xác định worker đang làm CPU, chờ lock hay chờ I/O.

## 17. File descriptor, socket và network

Theo dõi:
- Open FD count so với process/container limit.
- Socket count theo state nếu OS expose.
- Connection establishment/close rate.
- TIME_WAIT, CLOSE_WAIT và connection reset.
- Accept queue/backlog.
- Network throughput, retransmit và error.
- TLS handshake và DNS latency.

FD count tăng dần qua soak test có thể chỉ ra file/socket leak. CLOSE_WAIT kéo dài thường cần kiểm tra ứng dụng chưa đóng socket sau khi peer đóng. TIME_WAIT tăng có thể phản ánh connection churn cao; không mặc định đó là leak.

Load generator và server đều cần FD headroom. Một bên cạn socket có thể làm test sai mà không phải do service.

## 18. Connection pool và downstream metrics

Với JDBC/HTTP pool, theo dõi:
- Active, idle, pending borrower.
- Maximum pool size và remaining capacity.
- Acquire wait p50/p95/p99.
- Connection hold duration.
- Create, validate, evict và close rate.
- Timeout/leak detection.
- Downstream latency/error/CPU/lock.

Nếu pool active chạm max, pending tăng và query time cao, downstream có thể chậm. Nếu query time thấp nhưng hold time cao, ứng dụng có thể giữ connection trong transaction hoặc khi gọi remote service.

Không chỉ tăng pool size. Tính tổng connection trên tất cả replica và so với capacity downstream.

## 19. Xác minh ngân sách tài nguyên

Một resource budget cần có:
- Max in-flight request.
- CPU quota và target utilization/headroom.
- Heap max và native memory headroom.
- Direct buffer/allocator cap.
- Thread pool size và stack budget.
- Queue capacity và retained bytes.
- File descriptor limit và expected peak.
- Socket/connection budget.
- DB/HTTP pool max và pending limit.
- Retry budget và timeout/deadline.
- Safety margin cho burst, GC và deployment.

Ví dụ một container 2 GiB có thể dành 900 MiB heap, 192 MiB direct memory, 160 MiB metaspace, 96 MiB code cache, 256 MiB thread stack planning envelope và phần còn lại cho JVM/native/OS headroom. Đây chỉ là ví dụ minh họa; phải dựa vào NMT, RSS và cgroup measurements thực tế.

### 19.1. Budget theo toàn fleet

Nếu mỗi replica có JDBC pool max 30 và chạy 20 replica, database có thể nhận tới 600 connection từ service đó. Nếu mỗi replica có 100 executor worker, fleet có thể có 2.000 worker. Sizing chỉ ở cấp pod dễ vượt giới hạn downstream.

Tính theo min/max replica trong autoscaling, rolling deployment overlap và các client khác dùng chung dependency.

### 19.2. Headroom và safety margin

Không thiết kế mọi resource ở 100% capacity trong steady state. Cần headroom cho burst, GC pause, query chậm, reconnect, rolling deployment và traffic skew.

Headroom không phải một tỷ lệ cố định cho mọi resource. Xác định từ burst profile, variance, SLO và khả năng scale/queue drain.

## 20. Tiêu chí pass/fail và guardrail

Đặt tiêu chí trước khi chạy:
- p95/p99 latency trong SLO.
- Error/timeout/rejection rate dưới ngưỡng.
- Completed throughput đạt target.
- Queue không tăng liên tục và oldest age dưới deadline.
- CPU không throttled kéo dài vượt guardrail.
- Heap/GC pause ổn định, không có OOM.
- RSS/cgroup memory có headroom.
- Thread/FD/socket không tiến gần hard limit.
- Connection pool pending/acquire wait trong budget.
- Sau ramp-down, queue/pool/resource trở về baseline.
- Trong soak test, không có xu hướng tăng không giải thích được.

Tách pass criteria theo từng test. Stress test có thể được xem là thành công khi tìm thấy capacity boundary và hệ thống degrade an toàn, dù tải vượt capacity không giữ SLO.

### 20.1. Stop condition

Dừng test nếu:
- Production-like dependency hoặc shared environment bị ảnh hưởng ngoài phạm vi.
- Error rate hoặc latency vượt safety threshold đã thống nhất.
- Memory tiến gần hard limit hoặc OOM event xuất hiện.
- FD/PID/socket/connection pool gần exhaustion.
- Queue age vượt giới hạn và không drain.
- Test generator hoặc telemetry system bị quá tải.
- Dữ liệu/side effect vượt phạm vi cho phép.

Stop condition phải được tự động hóa khi có thể và có người chịu trách nhiệm theo dõi test.

## 21. Quy trình chạy load test

1. Chốt câu hỏi kiểm thử, SLO và capacity target.
2. Xác định workload mix, open/closed model và offered rate.
3. Chuẩn bị environment, dependency, dataset và reset.
4. Kiểm tra generator capacity.
5. Bật dashboard, trace, logs và resource metrics.
6. Ghi baseline trước test.
7. Chạy warmup.
8. Ramp-up theo profile.
9. Giữ steady state.
10. Theo dõi SLO và stop condition trong suốt run.
11. Ramp-down và quan sát recovery.
12. Lưu kết quả raw, config, version và timestamp.
13. Phân tích bottleneck và so sánh với run trước.
14. Ghi capacity recommendation và giới hạn đã xác minh.

Không thay cấu hình giữa một run mà không ghi lại. Nếu cần tuning, chạy một iteration mới với config/version được lưu rõ ràng.

## 22. Diễn giải kết quả và tìm bottleneck

| Kết quả quan sát | Khả năng | Hướng điều tra |
|---|---|---|
| CPU quota throttling tăng, latency tăng | CPU saturation | Profiler, CPU-heavy code, quota |
| CPU thấp, executor active=max | Worker chờ I/O/lock | Thread dump, downstream wait |
| Queue tăng, completed rate không tăng | Arrival vượt service capacity | Worker throughput, backpressure |
| Heap sau GC tăng dần | Retention/leak hoặc cache không giới hạn | Heap dump, dominator tree |
| RSS tăng nhưng heap ổn định | Native/off-heap/mmap/file cache | NMT, direct buffer, cgroup stats |
| FD/socket tăng theo thời gian | Leak hoặc connection churn | FD inventory, socket states |
| Pool pending tăng, DB latency cao | DB bottleneck | Query plan, DB CPU/lock |
| Pool pending tăng, query nhanh, hold lâu | Application giữ connection lâu | Transaction scope, lease tracking |
| p99 xấu nhưng p50 ổn | Tail latency, queueing hoặc noisy dependency | Histogram, trace critical path |
| Spike xong queue không drain | Recovery/capacity không đủ | Autoscaling, worker, downstream |
| Soak test resource tăng theo giờ | Leak, cache growth hoặc scheduled accumulation | Trend, post-GC baseline, queue/pool |

Không tối ưu theo một metric riêng. Tăng worker có thể giảm executor queue nhưng làm DB pool pending, memory và context switching tăng.

## 23. Phân tích recovery sau khi tải giảm

Recovery là phần quan trọng của stress và spike test:
- Queue depth có giảm về 0 hoặc baseline không?
- Oldest task age có biến mất không?
- Active connection có trở về idle/closed đúng không?
- Heap có ổn định sau GC?
- RSS/direct memory có plateau hoặc giảm theo lifecycle không?
- CPU throttling có hết?
- Error rate có trở về baseline?
- Autoscaling có scale down mà không làm request lỗi?
- Retry backlog có tạo burst thứ hai không?

Đo recovery time từ thời điểm offered load trở về baseline tới khi các SLI/resource metric trở lại vùng ổn định. Định nghĩa "trở lại baseline" theo tolerance và cửa sổ thời gian, không chỉ một sample.

## 24. Soak test và phát hiện leak

Trong soak test, vẽ trend theo thời gian:
- Heap used sau GC.
- RSS/cgroup memory.
- Direct buffer used/capacity.
- Metaspace/class count.
- Thread count.
- FD/socket count.
- Connection active/idle/pending.
- Queue depth/oldest age.
- Cache size và scheduled task count.

Tìm slope tăng liên tục, step increase sau một event hoặc baseline không trở về sau chu kỳ tải. Đối chiếu với throughput và data growth để loại trừ tăng hợp lệ.

Ví dụ:
- FD tăng 10 mỗi giờ dù traffic ổn định: kiểm tra file/socket close path.
- Thread count tăng sau mỗi redeploy: kiểm tra executor/listener lifecycle.
- Metaspace tăng sau mỗi plugin reload: kiểm tra classloader retention.
- Direct memory tăng theo số request và không plateau: kiểm tra buffer lease/pool.
- Queue depth tăng theo thời gian: producer rate lớn hơn completion hoặc consumer bị kẹt.

Một đường trend tăng không tự động chứng minh leak. Xác nhận bằng heap/native diagnostics và ownership path.

## 25. An toàn dữ liệu và vận hành test

Load test có thể tạo side effect lớn:
- Gửi email/SMS thật.
- Tạo payment/order thật.
- Ghi dữ liệu production.
- Gọi API đối tác có rate limit hoặc tính phí.
- Tạo file/object không được cleanup.
- Gửi message vào queue production.
- Kích hoạt autoscaling hoặc alert thật.

Dùng test tenant, sandbox, synthetic data, mock/sandbox dependency hoặc namespace riêng. Giới hạn test duration, request rate và data volume. Có cleanup plan và người theo dõi.

Không chạy stress/spike test vào production hoặc shared dependency nếu chưa có authorization, capacity agreement, schedule và abort procedure. Nếu cần production validation, dùng canary/controlled experiment với blast radius nhỏ và stop condition rõ.

## 26. Báo cáo kết quả có thể tái lập

Một report nên ghi:
- Test type và mục tiêu.
- Build/version/commit.
- JVM flags, container limit và replica count.
- Workload model, operation mix và data profile.
- Offered/accepted/completed/rejected throughput.
- Warmup/ramp/steady/spike/soak duration.
- Latency p50/p95/p99 và error breakdown.
- CPU, heap, GC, RSS, direct memory, thread, FD/socket.
- Executor queue/age/rejection.
- Connection pool active/pending/hold/acquire.
- Autoscaling events và downstream health.
- Pass/fail criteria và stop events.
- Bottleneck đã xác định.
- Recovery time.
- Giới hạn, sai khác môi trường và đề xuất capacity.

Lưu raw result và dashboard snapshot cùng config. Một con số "max RPS" không đủ nếu không có latency, error rate và resource utilization đi kèm.

## 27. Những lỗi thường gặp

1. Chỉ chạy load test ở một mức tải duy nhất.
2. Dùng stress test để thay cho soak test.
3. Không phân biệt open-loop và closed-loop workload.
4. Chỉ báo completed RPS, bỏ offered/rejected rate.
5. Dùng dataset nhỏ làm cache hit ratio sai lệch.
6. Không warmup JVM hoặc không ghi rõ warmup.
7. Load generator trở thành bottleneck.
8. Không đo CPU throttling trong container.
9. Chỉ đo heap, bỏ RSS/direct/native memory.
10. Bỏ qua thread, FD, socket và connection pool.
11. Queue depth cao bị hiểu nhầm là đủ lý do tăng worker.
12. Không theo dõi recovery sau spike/stress.
13. Không có stop condition.
14. Chạy stress trên shared/production dependency mà không kiểm soát.
15. Chọn lần chạy tốt nhất và bỏ qua variance.
16. Không lưu config/version/raw result.
17. So sánh kết quả từ workload model hoặc environment khác nhau.
18. Dùng average latency thay p95/p99.
19. Coi memory tăng trong warmup là leak hoặc bỏ qua trend soak.
20. Chỉ sizing per replica mà quên fleet.

## 28. Checklist thiết kế và vận hành

Trước khi công bố capacity, hãy xác nhận:
- Mục tiêu load/stress/spike/soak được định nghĩa riêng.
- Workload mix và open/closed model đại diện traffic thực.
- Offered, accepted, completed, rejected và in-flight được đo.
- Có warmup, ramp-up, steady state, ramp-down và recovery observation.
- Load generator có đủ CPU/network/FD.
- Môi trường ghi rõ CPU quota, memory limit, JVM, replica và dependency.
- Latency histogram có p50/p95/p99 và xử lý coordinated omission phù hợp.
- CPU throttling, heap/GC, RSS/native/direct memory được theo dõi.
- Thread/executor/queue và task age được theo dõi.
- FD/socket/network và connection pool được theo dõi.
- Resource budget tính cả per-container và toàn fleet.
- Pass/fail criteria và stop condition có trước khi chạy.
- Recovery time được đo sau burst hoặc overload.
- Soak test có trend đủ dài và baseline sau warmup.
- Side effect/dataset được cô lập và có cleanup plan.
- Report lưu cấu hình, raw data, version, giới hạn và kết luận.
- Có test lặp lại để xác nhận thay đổi capacity.

Load test xác minh service đáp ứng tải dự kiến; stress test tìm saturation và cách degrade; spike test kiểm tra phản ứng với burst; soak test tìm suy giảm tích lũy theo thời gian. Muốn kết quả có giá trị, hãy mô phỏng đúng workload, đo offered/completed/rejected traffic cùng latency và toàn bộ resource budget, đặt stop condition trước khi chạy và quan sát recovery sau khi tải giảm. Capacity chỉ được xác nhận khi service giữ SLO trong giới hạn CPU, memory, thread, FD, socket, queue và connection pool đã dự phòng.

