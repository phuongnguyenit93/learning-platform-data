# Đặt mục tiêu thông lượng, độ trễ, bộ nhớ và thời gian khởi động

Một chương trình được gọi là “nhanh” hay “nhẹ” chỉ có ý nghĩa khi biết nó đang phục vụ workload nào, đo từ thời điểm nào tới thời điểm nào và phải đáp ứng mức nào. Một service có thể đạt thông lượng trung bình cao nhưng vẫn khiến một nhóm request chờ rất lâu. Một process có thể dùng ít heap nhưng vượt giới hạn memory của container do native memory hoặc page cache. Một ứng dụng có thể khởi động process nhanh nhưng mất nhiều thời gian trước khi thật sự sẵn sàng nhận traffic.

Vì vậy, mục tiêu hiệu năng cần mô tả ít nhất bốn chiều:

- **Thông lượng (throughput):** lượng công việc hoàn tất trong một đơn vị thời gian.
- **Độ trễ (latency):** thời gian từ một mốc bắt đầu đã định nghĩa tới một mốc hoàn tất.
- **Bộ nhớ (memory):** lượng và loại bộ nhớ mà process hoặc workload tiêu thụ theo thời gian.
- **Thời gian khởi động (startup time):** thời gian từ một sự kiện khởi chạy tới một trạng thái sẵn sàng được định nghĩa.

Các mục tiêu phải gắn với workload, môi trường, điều kiện đo và tiêu chí đạt/không đạt. Nếu không có những điều kiện đó, một con số như “100 ms”, “1.000 request/s” hay “dưới 512 MB” dễ bị hiểu khác nhau giữa đội phát triển, vận hành và người sử dụng.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các nguyên tắc áp dụng cho executable, service, worker, ứng dụng desktop, container, thiết bị và hệ thống phân tán; cách đo cụ thể phụ thuộc OS, runtime, kiến trúc và công cụ.

## 1. Mục tiêu hiệu năng là một hợp đồng có điều kiện

Một mục tiêu hiệu năng tốt không chỉ ghi một giá trị. Nó phải xác định:

- Workload nào được đo: loại operation, kích thước input và tỷ lệ request.
- Môi trường nào: CPU, memory limit, OS, runtime, network và cấu hình.
- Mức tải: arrival rate, concurrency, burst và thời gian chạy.
- Mốc đo: bắt đầu/kết thúc latency, thời điểm đo memory, startup readiness.
- Thống kê: average, percentile, peak, rate hoặc rolling window.
- Điều kiện đúng: tỷ lệ lỗi, kết quả nghiệp vụ và mức hoàn tất.
- Ngưỡng chấp nhận: target, warning và hard limit.
- Cách kiểm chứng: benchmark, load test, production metric hoặc startup test.

Ví dụ “p95 dưới 200 ms” vẫn chưa đủ nếu không biết operation nào, tính từ client hay server, tải bao nhiêu, tính cả queue hay không và trong cửa sổ nào.

## 2. Bốn chiều hiệu năng có quan hệ với nhau

Thông lượng, độ trễ, bộ nhớ và startup không độc lập.

- Tăng concurrency có thể tăng throughput tới khi tài nguyên bão hòa, nhưng sau đó queueing làm latency tăng.
- Cache có thể giảm latency và tăng throughput, nhưng làm memory footprint lớn hơn.
- Warm-up có thể làm startup readiness lâu hơn nhưng giảm latency của request đầu tiên.
- Giảm memory limit có thể tăng GC hoặc reclaim pressure, kéo latency lên.
- Tạo nhiều worker có thể tăng khả năng xử lý song song nhưng tăng stack, memory và scheduling overhead.

~~~mermaid
flowchart TD
    W["Workload và mục tiêu"]
    T["Throughput"]
    L["Latency"]
    M["Memory"]
    S["Startup / readiness"]
    R["Tài nguyên và cấu hình runtime"]
    W --> T
    W --> L
    R --> T
    R --> L
    R --> M
    R --> S
    T <--> L
    L <--> M
    M <--> S
~~~

Một thay đổi chỉ cải thiện một chỉ số có thể làm xấu chỉ số khác. Mục tiêu cần đặt theo tổ hợp và ưu tiên rõ ràng, thay vì tối ưu từng con số riêng lẻ.

## 3. Xác định workload trước khi đặt target

Workload mô tả công việc thực tế mà chương trình phải xử lý. Cần mô hình hóa ít nhất:

- Operation mix: tỷ lệ đọc/ghi, query/API, background task.
- Input size: nhỏ, trung bình, lớn và phân bố.
- Arrival pattern: đều, burst, theo lịch hoặc theo sự kiện.
- Concurrency: số request/task đồng thời.
- Session behavior: kết nối ngắn/dài, cache hit/miss.
- Data shape: số record, kích thước object, payload và locality.
- Dependency behavior: latency, error rate và throughput của service ngoài.
- Thời gian tải: giờ cao điểm, batch window và burst sau reconnect.

Một benchmark chỉ dùng payload nhỏ hoặc cache luôn nóng có thể cho kết quả đẹp nhưng không đại diện production. Hãy lấy workload từ telemetry đã được loại bỏ dữ liệu nhạy cảm, test scenario hoặc mô hình tải được thống nhất.

## 4. Baseline và phạm vi so sánh

Baseline là kết quả tham chiếu của một phiên bản hoặc cấu hình trong điều kiện xác định. Nó giúp biết thay đổi có thực sự cải thiện hay gây regression.

Một baseline nên lưu:

- Build ID, commit hoặc artifact hash.
- Runtime và dependency versions.
- OS, architecture, CPU và memory limit.
- Configuration và feature flags.
- Dataset/input và workload generator version.
- Warm-up, cache state và test duration.
- Concurrency/arrival rate và background load.
- Kết quả throughput, latency distribution, memory và startup.

Khi so sánh A/B, giữ nguyên các yếu tố không thuộc biến đang thử. Nếu đổi cả runtime, machine class, cache và workload cùng lúc, khó xác định nguyên nhân chênh lệch.

## 5. Thông lượng (throughput) là gì?

Throughput là số đơn vị công việc hoàn tất trong một đơn vị thời gian. Đơn vị phải gắn với operation cụ thể:

- Request hoàn tất mỗi giây.
- Message xử lý mỗi giây.
- Transaction commit mỗi giây.
- Byte đọc/ghi mỗi giây.
- Job hoàn thành mỗi phút.
- Event được xử lý mỗi partition mỗi giây.

Phải phân biệt **offered load/arrival rate** với **completed throughput**. Nếu hệ thống nhận 2.000 request/s nhưng chỉ hoàn tất 1.200 request/s, phần còn lại có thể đang chờ, bị drop hoặc bị reject. Chỉ nhìn số request đến sẽ phóng đại khả năng xử lý.

Nên đo throughput thành công, throughput tổng và tỷ lệ lỗi/reject riêng. Một service không nên được xem là nhanh hơn chỉ vì từ chối nhiều request hơn.

## 6. Throughput, concurrency và Little's Law

Throughput, số operation đang ở trong hệ thống và thời gian lưu lại có quan hệ theo Little's Law:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số operation trung bình trong hệ thống (in-flight).
- \(\lambda\): throughput trung bình của hệ thống ổn định.
- \(W\): thời gian trung bình một operation ở trong hệ thống.

Ví dụ, nếu service hoàn tất trung bình 500 request/s và mỗi request ở trong hệ thống 0,1 s, số request in-flight trung bình xấp xỉ 50. Đây là quan hệ trung bình trong điều kiện ổn định, không phải công thức dự báo percentile hoặc burst.

Khi arrival rate lớn hơn khả năng phục vụ trong thời gian dài, queue tăng. Khi đó latency và memory cho request đang chờ cũng có thể tăng dù throughput không tăng.

## 7. Capacity và saturation point

Capacity là mức tải hệ thống có thể xử lý trong khi vẫn đáp ứng các mục tiêu đã đặt. Saturation point là vùng mà một tài nguyên hoặc thành phần trở thành giới hạn chính.

Các giới hạn thường gặp:

- CPU utilization hoặc CPU quota.
- Memory limit, heap pressure hoặc native memory.
- Disk/network bandwidth và IOPS.
- Database connection/session limit.
- Worker/thread/concurrency limit.
- Lock contention và queue capacity.
- Downstream service throughput.
- File descriptor, handle hoặc kernel resource.

Throughput có thể tăng gần tuyến tính ở tải thấp, sau đó chững lại khi tài nguyên bão hòa. Đẩy tải cao hơn không nhất thiết tạo thêm throughput; nó có thể chỉ làm queue, timeout và error tăng.

## 8. Độ trễ (latency) cần có mốc đo rõ ràng

Latency là khoảng thời gian giữa hai sự kiện được xác định. Với một request, các mốc có thể là:

- Client bắt đầu gửi.
- Gateway nhận request.
- Server nhận đủ request body.
- Request được đưa vào queue.
- Worker bắt đầu xử lý.
- Downstream call bắt đầu/kết thúc.
- Server gửi response.
- Client nhận đủ response.

“Server latency” có thể không bao gồm DNS, connect, TLS, queue ở gateway hoặc thời gian truyền response. “End-to-end latency” thường bao gồm nhiều phần hơn. Khi đặt target, phải nói rõ điểm bắt đầu và kết thúc.

## 9. Phân rã latency thành các thành phần

Một operation có thể tiêu tốn thời gian ở nhiều bước:

~~~mermaid
flowchart LR
    A["Client / ingress"]
    Q["Queue wait"]
    P["Processing"]
    D["Dependency"]
    R["Response"]
    A --> Q --> P --> D --> R
~~~

Có thể phân rã:

- Queueing time.
- Scheduling delay.
- Application processing time.
- Lock/resource wait.
- Network/connect/TLS time.
- Database hoặc downstream time.
- Serialization/deserialization.
- Response transfer.

Tổng latency có thể chứa các phần tuần tự và song song. Không nên cộng máy móc tất cả span con nếu chúng overlap. Distributed trace giúp xác định critical path và phần thời gian thực sự kéo dài end-to-end.

## 10. Average không đủ: percentile và tail latency

Average có thể che giấu một nhóm operation rất chậm. Ví dụ, phần lớn request hoàn tất trong 20 ms nhưng một tỷ lệ nhỏ mất vài giây; average có thể vẫn trông chấp nhận được.

Các percentile thường dùng:

- **p50:** median; một nửa mẫu nhanh hơn hoặc bằng giá trị này.
- **p90:** 90% mẫu nằm ở hoặc dưới giá trị này.
- **p95:** 95% mẫu nằm ở hoặc dưới giá trị này.
- **p99:** 99% mẫu nằm ở hoặc dưới giá trị này.
- **p99.9:** quan sát phần đuôi rất nhỏ, cần lượng mẫu đủ lớn.

Mục tiêu latency thường kết hợp p50/p95/p99 và error rate. Tail latency có thể đến từ queueing, GC pause, lock contention, retry, noisy neighbor hoặc downstream. Percentile không cho biết nguyên nhân; cần trace/profile và workload context.

## 11. Histogram, window và số lượng mẫu

Để tính percentile có ý nghĩa, hệ thống cần thu thập phân bố latency bằng histogram hoặc dữ liệu mẫu phù hợp.

Cần chú ý:

- Bucket boundaries có đủ độ phân giải quanh target không?
- Histogram được merge giữa instance như thế nào?
- Percentile được tính từ raw samples hay từ aggregate đã mất thông tin?
- Cửa sổ đo dài bao lâu?
- Có đủ request trong window để p99 ổn định không?
- Sampling có làm thiếu request chậm hoặc lỗi không?
- Clock và timestamp có cùng semantics không?

Không nên lấy trung bình các p99 của từng instance rồi gọi đó là p99 toàn fleet. Cần dùng histogram aggregation đúng cách hoặc phương pháp thống kê phù hợp.

## 12. SLO và performance objective

SLO (Service Level Objective) là mục tiêu định lượng cho một chỉ số dịch vụ trong một cửa sổ thời gian. Performance objective có thể là một phần của SLO hoặc tiêu chí kỹ thuật nội bộ.

Ví dụ:

~~~text
Workload: API read requests, payload <= 32 KB
Load: 400 completed requests/second
Latency: p95 <= 150 ms, p99 <= 400 ms
Errors: server error rate < 0.1%
Memory: container working usage < 1.5 GiB
Startup: readiness <= 20 seconds
Window: rolling 10 minutes, production-like environment
~~~

Đây là ví dụ minh họa, không phải ngưỡng khuyến nghị chung. Target cần xuất phát từ trải nghiệm người dùng, dependency budget, chi phí vận hành và năng lực thực tế.

## 13. Error budget và điều kiện thành công

Một hệ thống không thể tối ưu latency bằng cách loại bỏ request chậm bằng mọi giá nếu điều đó làm tăng lỗi hoặc mất dữ liệu.

Mục tiêu nên kết hợp:

- Throughput thành công.
- Latency percentile.
- Error/reject/timeout rate.
- Correctness và durability.
- Availability.
- Resource consumption.

Nếu SLO cho phép một tỷ lệ lỗi nhỏ, error budget thể hiện phần lỗi có thể chấp nhận trong cửa sổ. Khi budget bị tiêu hao nhanh, cần ưu tiên độ tin cậy và điều tra trước khi tăng tải hoặc triển khai thay đổi rủi ro.

Đừng tính request bị reject do overload như một request hoàn tất nhanh và thành công. Cần tách các trạng thái outcome.

## 14. Đặt mục tiêu bộ nhớ (memory budget)

Mục tiêu memory cần xác định phạm vi:

- Một process hay toàn container/pod.
- Heap managed hay toàn process.
- Current, peak hay high-water mark.
- RSS/working set, PSS hay cgroup usage.
- Anonymous, file-backed, shared hay native memory.
- Bao gồm sidecar/worker hay không.
- Đo ở steady state, burst hay startup.

Ví dụ một service có budget container 2 GiB nhưng process chính chỉ được phép dùng 1,4 GiB để dành headroom cho sidecar, page cache và runtime overhead. Budget cần phản ánh cách nền tảng thực sự áp memory limit.

Không dùng một con số “RAM” không có định nghĩa. Heap used, RSS và container memory là các đại lượng khác nhau.

## 15. Current, peak và memory growth

Memory objective có thể đặt theo nhiều cách:

- **Steady-state memory:** mức ổn định sau warm-up.
- **Peak memory:** mức cao nhất trong một scenario.
- **Memory growth:** tốc độ tăng theo thời gian hoặc theo số operation.
- **Per-request memory:** chi phí memory trung bình hoặc phân bố theo request.
- **Startup peak:** memory cao nhất trong lúc khởi tạo.
- **Headroom:** khoảng cách tới hard limit.

Một process có RSS ổn định 700 MiB nhưng peak startup 1,8 GiB vẫn có thể bị OOM khi nhiều instance restart cùng lúc. Ngược lại, peak cao trong thời gian rất ngắn có thể không gây vấn đề nếu limit và platform policy cho phép, nhưng cần đo và xác minh.

## 16. Memory budget theo thành phần

Có thể chia budget tổng thành các phần:

~~~text
process_memory_budget =
    managed_heap
  + native_allocations
  + thread_stacks
  + runtime_metadata_and_code
  + mapped_and_shared_pages
  + allocator_overhead
  + safety_headroom
~~~

Đây là mô hình phân rã khái niệm, không phải phép cộng chính xác các metric OS vì một số vùng có thể overlap hoặc được accounting khác nhau.

Chia budget giúp xác định owner: heap của ứng dụng, direct buffer, native library, thread count, JIT cache hay sidecar. Nếu chỉ đặt một hard limit tổng mà không có breakdown, nhóm phát triển khó biết cần tối ưu ở đâu.

## 17. Thời gian khởi động và các mốc lifecycle

Startup time phải định nghĩa rõ điểm bắt đầu và trạng thái kết thúc. Các mốc có thể gồm:

1. Process creation.
2. Loader mapping executable và native libraries.
3. Runtime initialization.
4. Module/class/plugin loading.
5. Configuration parsing và validation.
6. Dependency connection và authentication.
7. Cache/index/model warm-up.
8. Worker/listener initialization.
9. Readiness check thành công.
10. Nhận request đầu tiên và hoàn tất request đầu tiên.

“Process đã chạy” không đồng nghĩa “service sẵn sàng”. Readiness thường là mốc phù hợp hơn cho deployment orchestration; first useful response có thể là mốc phù hợp hơn cho trải nghiệm người dùng.

## 18. Cold start, warm start và first-request latency

Cold start và warm start có điều kiện khác nhau:

- **Cold start:** process/runtime hoặc cache chưa được khởi tạo; có thể phải nạp module, compile code, tạo connection và đọc dữ liệu.
- **Warm start:** một phần cache, file page hoặc runtime state có thể đã được chuẩn bị.
- **First-request latency:** request đầu tiên có thể chịu JIT compilation, lazy initialization, DNS, connection establishment hoặc cache population.

Không nên báo startup time chỉ từ thời điểm process tạo tới readiness nếu người dùng còn phải chờ request đầu tiên rất chậm. Có thể đặt riêng startup-to-ready và first-request latency.

Để benchmark cold start đúng, cần kiểm soát page cache, image pull, DNS, dependency availability và trạng thái runtime; không xóa cache hoặc restart môi trường theo cách không đại diện production.

## 19. Readiness, liveness và startup probe

Các health check có mục đích khác nhau:

- **Startup probe:** cho process thời gian khởi tạo trước khi áp dụng các kiểm tra khác.
- **Readiness probe:** xác định instance có thể nhận traffic hay chưa.
- **Liveness probe:** xác định process có cần được restart vì không còn hoạt động đúng hay không.

Readiness nên phản ánh khả năng phục vụ theo contract. Nếu service cần database để phục vụ mọi request, readiness có thể kiểm tra dependency đó; nhưng probe quá sâu hoặc quá thường xuyên có thể tạo tải lên chính dependency.

Liveness không nên thất bại chỉ vì một dependency từ xa tạm thời chậm, nếu restart process không giải quyết được vấn đề. Probe sai có thể tạo restart loop và làm outage nặng hơn.

## 20. Startup budget và dependency ordering

Một startup budget có thể phân bổ thời gian cho từng giai đoạn:

| Giai đoạn | Ví dụ budget | Điều cần kiểm soát |
| --- | --- | --- |
| Process/loader | 1 s | Binary, library resolution |
| Runtime initialization | 2 s | Runtime host, JIT, metadata |
| Config/validation | 1 s | File/secret access, schema |
| Dependency connect | 5 s | Timeout, retry, DNS/TLS |
| Warm-up | 6 s | Cache/model/index |
| Readiness | 1 s | Health checks và listener |
| Headroom | 4 s | Variance và scheduling |

Các con số chỉ minh họa cách phân bổ. Tổng budget không nhất thiết bằng tổng mọi timeout nếu một số giai đoạn chạy song song. Cần xác định critical path, timeout nesting và retry policy để tránh tổng startup kéo dài ngoài dự kiến.

## 21. Target theo loại ứng dụng

Các loại phần mềm có ưu tiên khác nhau:

| Loại workload | Ưu tiên thường gặp |
| --- | --- |
| Interactive API | Tail latency, error rate, throughput |
| Batch processing | Throughput, completion time, memory peak |
| Desktop application | Time-to-interactive, memory, responsiveness |
| Serverless/short-lived worker | Cold start, first-task latency, per-invocation cost |
| Streaming system | Sustained throughput, lag, memory boundedness |
| Embedded/device runtime | Memory footprint, startup, power, worst-case timing |
| Database/engine | Throughput, p99 latency, cache/memory budget, recovery time |

Không áp một target giống nhau cho mọi loại workload. Với hệ thống real-time, deadline và worst-case execution time có thể quan trọng hơn average hoặc p99.

## 22. Load test: tăng tải để tìm capacity

Load test cần tăng tải có kiểm soát để xác định điểm hệ thống còn đáp ứng mục tiêu.

Một số dạng:

- **Baseline/load test:** tải dự kiến thông thường.
- **Stress test:** tăng tải tới khi mục tiêu không còn đạt.
- **Spike test:** burst nhanh để xem phản ứng.
- **Soak test:** tải kéo dài để phát hiện leak, drift hoặc degradation.
- **Capacity test:** tìm throughput tối đa trong giới hạn latency/error.
- **Recovery test:** xem hệ thống phục hồi sau khi tải giảm hoặc dependency trở lại.

Khi tải tăng, ghi đồng thời offered rate, completed throughput, queue depth, latency percentile, error rate, CPU, memory và downstream saturation. Nếu chỉ đo throughput tối đa, có thể bỏ qua việc latency đã vượt ngưỡng từ trước.

## 23. Closed-loop và open-loop workload generator

Workload generator ảnh hưởng đến kết quả:

- **Closed-loop:** gửi operation mới sau khi operation trước hoàn tất. Khi hệ thống chậm, tốc độ gửi tự giảm.
- **Open-loop:** phát operation theo lịch/arrival rate độc lập với thời gian hoàn tất. Nó mô phỏng tải đến liên tục tốt hơn.

Closed-loop có thể che giấu overload vì khi latency tăng, generator tự gửi ít request hơn. Hiện tượng này liên quan tới coordinated omission: những khoảng thời gian hệ thống đáng lẽ phải xử lý request nhưng generator không phát request do đang chờ kết quả có thể không được tính đúng trong latency distribution.

Open-loop cần kiểm soát backlog và drop policy để generator không tự trở thành bottleneck. Ghi cả scheduled arrival time và actual start time khi cần đánh giá queueing.

## 24. Capacity planning và headroom

Capacity planning dựa trên workload dự kiến, mục tiêu SLO, tài nguyên mỗi instance và kịch bản tăng trưởng/failure.

Cần tính:

- Peak traffic và seasonal/burst factor.
- Throughput/latency trên từng loại machine.
- Số replica cần cho tải thường và tải đỉnh.
- Headroom CPU/memory/network.
- N+1 hoặc zone failure.
- Rolling deployment surge.
- Background jobs và operational traffic.
- Downstream quota và connection limits.

Không nên vận hành liên tục sát saturation point. Headroom giúp hấp thụ burst, failover, GC variation và sự cố một phần. Tuy nhiên, headroom quá lớn có thể tăng chi phí; cần cân bằng theo rủi ro và khả năng scale.

## 25. Performance budget theo request hoặc operation

Một request có thể có budget tổng, rồi phân bổ cho các tầng:

~~~text
end_to_end_latency_budget = 500 ms

gateway_and_queue       = 40 ms
application_processing  = 100 ms
database                 = 180 ms
other_dependencies       = 100 ms
serialization_and_send   = 30 ms
safety_margin            = 50 ms
~~~

Các phần này chỉ minh họa. Nếu các dependency chạy song song, budget critical path khác tổng số học. Nếu một tầng retry, cần tính cả attempt và backoff. Mỗi service nên nhận deadline còn lại thay vì tự đặt timeout mới không liên quan.

Budget cũng có thể đặt cho memory per request, CPU time, bytes transferred hoặc số downstream calls để ngăn một operation tiêu thụ quá nhiều tài nguyên.

## 26. Đặt target có tính đến variance và failure

Hiệu năng trong môi trường thật biến động theo noisy neighbor, scheduler, network, cache state, garbage collection và dependency. Target cần phân biệt:

- **Normal operating target:** mức mong muốn trong điều kiện bình thường.
- **Degraded target:** mức có thể chấp nhận khi dependency hoặc zone suy giảm.
- **Hard limit:** ngưỡng không được vượt vì an toàn hoặc capacity.
- **Alert threshold:** mức cảnh báo trước khi vi phạm mục tiêu.
- **Recovery objective:** thời gian/mức tài nguyên cần để quay lại trạng thái bình thường.

Không nên dùng một hard limit làm target vận hành hằng ngày. Cần có khoảng đệm để cảnh báo trước khi hệ thống mất khả năng đáp ứng.

## 27. Đo startup và memory trong rollout

Rolling deployment có thể tạo tải khởi động đồng thời: nhiều process cùng tải runtime, mở connection, warm cache và nhận traffic. Điều này làm startup time và memory peak khác hẳn một instance khởi động đơn lẻ.

Khi kiểm thử rollout, cần đo:

- Startup-to-ready của từng instance.
- First-request latency sau khi readiness.
- Startup memory peak.
- Số connection tạo đồng thời.
- Warm-up CPU và I/O.
- Tỷ lệ readiness failure.
- Traffic distribution trong giai đoạn rollout.
- Thời gian drain instance cũ.

Có thể dùng jitter, batch size và max surge để tránh thundering herd. Không chỉ test startup trong laptop hoặc một container đơn lẻ nếu production khởi động hàng chục instance cùng lúc.

## 28. Regression gate và performance acceptance

Một thay đổi có thể được chấp nhận khi các mục tiêu đã định nghĩa vẫn đạt. CI hoặc release pipeline có thể kiểm tra:

- Throughput không giảm quá ngưỡng cho workload chuẩn.
- p95/p99 không vượt budget.
- Memory steady-state và peak nằm trong limit.
- Startup/readiness nằm trong budget.
- Error rate và correctness không suy giảm.
- Kết quả đủ ổn định qua nhiều lần chạy.

Cần tránh gate quá nhạy với noise của shared runner. Dùng dedicated/controlled runner khi cần, lặp lại phép đo, lưu baseline và chỉ fail khi chênh lệch vượt ngưỡng có ý nghĩa. Regression gate nên có owner và quy trình xử lý khi môi trường benchmark thay đổi.

## 29. Mẫu performance objective

Một bản mục tiêu có thể dùng cấu trúc:

~~~text
System / operation:
Business purpose:
Workload profile:
Environment / hardware:
Build and runtime:
Concurrency / arrival rate:

Throughput:
  unit:
  target:
  success/error definition:

Latency:
  start event:
  end event:
  p50 / p95 / p99:
  measurement window:

Memory:
  scope (process/container/fleet):
  metric (heap/RSS/cgroup/etc.):
  steady-state:
  peak:
  headroom:

Startup:
  start event:
  ready event:
  cold/warm condition:
  target percentile:

Correctness / availability:
Test method:
Baseline:
Alert and hard limits:
Owner / review date:
~~~

Mẫu này buộc người đặt target xác định rõ semantics trước khi chọn con số. Nếu thiếu một trường, hãy ghi giả định và cách kiểm chứng thay vì ngầm hiểu.

## 30. Quy trình đặt và xác minh mục tiêu hiệu năng

1. Xác định người dùng hoặc workload cần phục vụ và outcome đúng.
2. Mô hình hóa operation mix, input size, arrival pattern và concurrency.
3. Chọn throughput unit và phân biệt offered với completed rate.
4. Định nghĩa latency start/end event và percentile/window.
5. Chọn memory scope, metric, steady-state/peak và headroom.
6. Định nghĩa startup start/end state, cold/warm và readiness.
7. Ghi environment, runtime, hardware, configuration và dependency assumptions.
8. Thu thập baseline bằng workload đại diện.
9. Chạy load, stress, spike, soak và startup tests phù hợp.
10. Đo đồng thời queue, errors, CPU, memory, dependency và resource saturation.
11. Đặt target, warning threshold, hard limit và degraded behavior.
12. Xác định capacity/headroom cho scale-out, rollout và failure.
13. Tạo regression gate và lưu kết quả cùng artifact identity.
14. Theo dõi production SLI/SLO và cập nhật target khi workload hoặc sản phẩm thay đổi.

## 31. Những nhầm lẫn cần tránh

**“Throughput cao nghĩa là request nhanh.”** Không. Hệ thống có thể hoàn tất nhiều request nhưng tail latency vẫn cao.

**“Arrival rate là throughput.”** Không. Request đến có thể đang chờ, bị reject hoặc thất bại; throughput là lượng hoàn tất theo định nghĩa.

**“Average latency đủ để đặt mục tiêu.”** Không. Percentile và error rate giúp nhìn tail và outcome.

**“p99 của từng instance lấy trung bình là p99 toàn fleet.”** Không. Cần aggregate histogram hoặc dữ liệu mẫu phù hợp.

**“Memory là một con số duy nhất.”** Không. Heap, RSS, PSS, native memory và cgroup usage đo những phạm vi khác nhau.

**“Process start là startup hoàn tất.”** Không. Readiness hoặc first useful response có thể xảy ra muộn hơn.

**“Tăng concurrency luôn tăng throughput.”** Không. Khi bão hòa, queue và contention có thể tăng mà throughput không đổi.

**“Closed-loop benchmark luôn mô phỏng production.”** Không. Nó có thể che coordinated omission khi hệ thống chậm.

**“Một lần benchmark đủ chứng minh regression.”** Không. Cần workload, môi trường, số lần chạy và sai số được kiểm soát.

**“Tối ưu một metric không ảnh hưởng metric khác.”** Không. Cache, pool, worker và warm-up đều có trade-off.

**“Target không cần cập nhật sau khi workload thay đổi.”** Không. Mục tiêu phải phản ánh nhu cầu và môi trường hiện tại.

## 32. Ghi nhớ

Mục tiêu hiệu năng phải gắn với workload và cách đo rõ ràng:

1. **Throughput:** lượng công việc hoàn tất, phân biệt với arrival/offered load.
2. **Latency:** khoảng thời gian giữa hai mốc được định nghĩa, xem percentile và tail.
3. **Memory:** chỉ rõ process/container/fleet, heap/RSS/cgroup, steady-state/peak và headroom.
4. **Startup:** xác định process start, readiness và first useful response; phân biệt cold/warm.
5. **Workload:** mô tả operation mix, input, burst, concurrency và dependency.
6. **Capacity:** tìm saturation point, queueing và headroom cho failure/rollout.
7. **Trade-off:** xem throughput, latency, memory, startup và correctness cùng nhau.
8. **Verification:** dùng baseline, benchmark/load test lặp lại, regression gate và production SLO.

Một mục tiêu tốt giúp mọi người hiểu hệ thống cần hoàn thành bao nhiêu công việc, trong thời gian nào, với lượng bộ nhớ bao nhiêu và mất bao lâu để sẵn sàng. Khi đơn vị, workload, phạm vi đo và điều kiện chấp nhận được định nghĩa rõ, hiệu năng trở thành một hợp đồng có thể kiểm thử và vận hành, áp dụng cho runtime của chương trình và phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình.
