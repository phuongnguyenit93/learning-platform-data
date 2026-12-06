# Chọn cấu hình runtime từ mục tiêu dịch vụ và kết quả kiểm chứng

Không có một bộ JVM flags phù hợp cho mọi dịch vụ Java. Một API cần p99 latency thấp, một worker xử lý batch cần throughput cao, một ứng dụng chạy trong container nhỏ cần giữ memory headroom, và một tiến trình scale-to-zero cần startup nhanh có các mục tiêu khác nhau. Cấu hình tốt phải xuất phát từ mục tiêu dịch vụ, workload, giới hạn môi trường và bằng chứng đo được.

Chọn runtime không phải là việc bật nhiều tùy chọn tối ưu. Đó là một quyết định kỹ thuật có thể giải thích và kiểm chứng: xác định điều gì quan trọng, tìm giới hạn đang chi phối, chọn một thay đổi có cơ sở, đo cả lợi ích lẫn chi phí, rồi chỉ giữ cấu hình khi kết quả đáp ứng mục tiêu mà vẫn bảo đảm correctness, reliability và security.

Một cấu hình heap lớn có thể giảm áp lực GC nhưng làm container dễ OOM kill. Một collector giảm pause có thể dùng thêm CPU hoặc native memory. Tăng số thread có thể nâng concurrency ở một đoạn nhưng tạo queueing và context switching ở nơi khác. Tắt một tính năng chẩn đoán có thể giảm overhead nhỏ nhưng làm incident khó điều tra. Những đánh đổi này phải được đặt trong bối cảnh dịch vụ cụ thể.

Bài học thuộc chương **Thực hành tổng hợp** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Chuyển mục tiêu sản phẩm thành SLO và tiêu chí runtime có thể đo.
- Phân loại workload theo latency, throughput, startup, memory và concurrency.
- Lập ngân sách heap, native memory và container headroom.
- Chọn JDK, collector, heap sizing, thread model và JIT strategy theo evidence.
- Phân biệt cấu hình khởi đầu hợp lý với tuning đã được chứng minh.
- Thiết kế baseline, benchmark và load test đại diện.
- Dùng GC log, JFR, thread dump, heap dump, NMT và OS metrics để kiểm chứng.
- Nhận diện trade-off và bottleneck dịch chuyển sau mỗi thay đổi.
- Xây dựng profile cấu hình cho các loại dịch vụ khác nhau.
- Triển khai canary, đặt rollback guardrail và lưu quyết định cấu hình có thể tái lập.

## 1. Cấu hình runtime là một quyết định theo mục tiêu

JVM cung cấp nhiều cơ chế để điều khiển heap, garbage collector, JIT compiler, thread, diagnostics và native memory. Nhưng một flag chỉ có ý nghĩa khi gắn với một mục tiêu và một điều kiện vận hành.

Ví dụ:

- Giảm p99 latency có thể cần giảm thời gian pause, queue wait hoặc lock contention.
- Tăng throughput có thể cần giảm CPU/request, allocation rate hoặc chi phí synchronization.
- Giảm memory footprint có thể cần giảm live set, direct buffer, thread count hoặc native allocations.
- Rút ngắn startup có thể cần giảm class loading, initialization, JIT warm-up hoặc dependency initialization.
- Tăng khả năng điều tra sự cố có thể cần GC logging, JFR, heap dump policy và NMT.

Các mục tiêu này có thể xung đột. Không thể tối ưu tất cả đồng thời mà không có giới hạn ưu tiên.

### Một cấu hình chỉ tốt trong phạm vi workload xác định

Cấu hình có kết quả tốt với một tập request nhỏ, cache nóng và concurrency thấp có thể thất bại trong peak traffic. Tương tự, benchmark micro có thể cho thấy method nhanh hơn nhưng service throughput không đổi vì bottleneck nằm ở database.

Vì vậy, mỗi đề xuất cần ghi rõ workload, môi trường, metric và cửa sổ quan sát mà kết quả áp dụng.

### Không dùng số lượng flags làm thước đo chất lượng

Một cấu hình dài với nhiều flag khó bảo trì và dễ chứa tùy chọn lỗi thời. Bắt đầu từ ergonomics mặc định của JDK được hỗ trợ, chỉ thêm flag khi có lý do cụ thể, hiểu semantics và đo được tác động.

## 2. Chuyển yêu cầu dịch vụ thành SLO và guardrail

Trước khi chọn collector hoặc heap size, hãy xác định điều gì làm dịch vụ được xem là thành công.

### SLO thường gặp

| Mục tiêu | Ví dụ chỉ số | Câu hỏi runtime |
|---|---|---|
| Latency | p50, p95, p99 | Request chậm ở GC, CPU, lock hay dependency? |
| Throughput | requests/s, jobs/min | JVM hoàn thành được bao nhiêu công việc? |
| Availability | tỷ lệ request thành công | Có OOME, crash, timeout hoặc restart loop không? |
| Startup | time-to-ready | Class loading, initialization hay warm-up chiếm thời gian? |
| Memory | peak RSS, cgroup usage, heap live set | Có đủ headroom ngoài heap không? |
| Cost | CPU-seconds/request, memory per replica | Mỗi đơn vị công việc tốn bao nhiêu tài nguyên? |
| Recovery | time to recover | Có thể restart, warm-up và drain an toàn không? |

### Percentile và tail latency

Average latency có thể che khuất một nhóm request rất chậm. Với dịch vụ tương tác, hãy xem p95/p99 cùng throughput và error rate. Một GC pause hiếm nhưng dài có thể ảnh hưởng p99 dù average hầu như không đổi.

### Error budget và guardrail

Chọn ngưỡng mà cấu hình mới không được vi phạm:

- Error rate và timeout.
- p95/p99 latency.
- CPU throttling.
- Peak cgroup memory và OOM events.
- GC pause distribution và GC CPU.
- Queue depth và consumer lag.
- Startup/readiness deadline.
- Correctness và data integrity.

Guardrail phải có ngưỡng cụ thể theo SLO của dịch vụ. Không có một con số chung phù hợp mọi hệ thống.

## 3. Phân loại workload trước khi chọn runtime

Một dịch vụ có thể mang nhiều đặc điểm, nhưng cần xác định đặc điểm nào chi phối.

| Kiểu workload | Đặc điểm | Rủi ro runtime nổi bật |
|---|---|---|
| Interactive API | Request ngắn, tail latency quan trọng | Pause, queueing, lock, dependency |
| CPU-bound service | Tính toán nhiều, CPU bão hòa | Hot methods, JIT, GC CPU, throttling |
| Batch/stream processing | Xử lý lượng lớn dữ liệu liên tục | Throughput, allocation, heap pressure |
| Memory-heavy service | Dataset/cache lớn, live set cao | Heap sizing, RSS, container limit |
| Connection-heavy service | Nhiều kết nối đồng thời | Thread model, direct buffers, file descriptors |
| Startup-sensitive service | Instance sống ngắn hoặc scale-to-zero | Class loading, initialization, warm-up |
| Background worker | Queue-driven, có thể drain | Backlog, retry, checkpoint, concurrency |
| Small utility process | Tải thấp, tài nguyên nhỏ | Startup và footprint cố định |

### Xác định request mix

Ghi tỷ lệ operation, kích thước payload, cache hit/miss, concurrency, arrival rate, burst, thời gian xử lý và dependency latency. Một con số concurrency đơn lẻ không mô tả đủ workload.

### Phân biệt open-loop và closed-loop

Closed-loop client gửi request tiếp theo khi request trước hoàn tất. Khi service chậm, tốc độ phát request giảm theo. Open-loop giữ arrival rate độc lập hơn với response time và giúp thấy queueing khi service không theo kịp tải.

Khi load test, ghi rõ mô hình phát request và xử lý coordinated omission. Nếu không, latency tail có thể bị đánh giá thấp.

## 4. Xác định môi trường và giới hạn triển khai

Runtime không chạy trong khoảng trống. Cấu hình cần phù hợp với môi trường thực tế.

Thu thập:

- JDK vendor, version, build và architecture.
- OS/kernel và container runtime.
- CPU model, core được cấp, cpuset và quota.
- Memory limit, swap policy và cgroup version.
- PID/thread limit.
- Disk, file descriptor và network constraints.
- Replica count, autoscaling policy và termination grace period.
- Dependency capacity như database connection limit.
- Observability agent, profiler và security agent.

### CPU quota khác số CPU vật lý

Container có thể chỉ được cấp một phần CPU qua quota hoặc cpuset. JVM có thể nhận biết số CPU khả dụng theo JDK và cgroup support, nhưng phải xác minh trong đúng image/runtime. CPU throttling có thể làm p99 xấu dù host CPU còn rảnh.

### Memory limit khác heap limit

Container memory limit áp dụng cho toàn bộ accounting của cgroup. Java heap chỉ là một phần; metaspace, code cache, thread stacks, direct buffers, JNI, allocator và file cache cũng cần headroom.

### Kiểm tra giới hạn dependency

Tăng thread hoặc connection pool có thể chuyển bottleneck sang database, broker hoặc downstream API. Runtime configuration phải nằm trong capacity budget của toàn hệ thống.

## 5. Lập inventory cấu hình hiện tại

Trước khi thay đổi, ghi lại cấu hình và hành vi đang chạy. Không dựa vào file deployment duy nhất vì environment variable, entrypoint, operator hoặc platform có thể bổ sung flags.

### Thông tin JVM

~~~bash
java -version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.info
~~~

Các lệnh jcmd cần quyền truy cập process phù hợp và có thể khác theo JDK. Ghi output cùng thời điểm lấy baseline.

### Các thông tin cần lưu

- Xms, Xmx và các heap sizing flags.
- Collector và collector-specific options.
- MaxDirectMemorySize, Xss và metaspace limits nếu có.
- JIT/tiered compilation options.
- ActiveProcessorCount hoặc container support settings.
- GC logging và JFR recording policy.
- OOME heap dump và fatal error log path.
- Native Memory Tracking mode.
- Agent, profiler và startup arguments.
- Environment variables và container resource limits.

### Kiểm tra flags cũ

Flag có thể deprecated, đổi default hoặc bị loại bỏ giữa các JDK. Đừng mang nguyên tuning từ runtime cũ sang runtime mới mà không xác minh.

## 6. Chọn JDK và runtime baseline

JDK là nền tảng của mọi quyết định khác. Chọn version được tổ chức hỗ trợ, có security updates, tương thích với framework/dependency và phù hợp deployment platform.

### Tiêu chí lựa chọn

- Support lifecycle và lịch cập nhật.
- Tương thích framework, driver, agent và native libraries.
- Class-file/API compatibility.
- TLS/security provider behavior.
- GC/JIT features cần dùng.
- Container awareness và architecture support.
- Khả năng chẩn đoán, JFR và tooling.
- Startup, throughput và memory trong workload thực tế.

### Tránh nâng nhiều biến cùng lúc

Nếu vừa đổi JDK, collector, framework, heap size và thread model trong một lần, rất khó xác định nguyên nhân kết quả. Chia thay đổi thành các bước có thể kiểm chứng, trừ khi có dependency bắt buộc phải nâng đồng thời.

### Ghi lại runtime identity

Lưu JDK vendor/version/build, image digest và JVM command line vào deployment record. Điều này giúp so sánh hai lần đo đúng môi trường.

## 7. Chọn heap size từ live set và headroom

Heap size cần đủ chứa live set, allocation burst và khoảng trống cho collector hoạt động. Heap lớn hơn không tự động làm ứng dụng nhanh hơn.

### Phân biệt các đại lượng

- Heap used: dung lượng đang được object sử dụng theo metric JVM.
- Live set: object còn reachable sau khi collection phù hợp.
- Heap committed: phần heap JVM đã commit để sử dụng.
- Heap max: giới hạn heap tối đa.
- Process RSS: resident pages của toàn process.
- Container memory: memory accounting của cgroup/container.

### Quy trình sizing

1. Đo live set sau GC trong workload đại diện.
2. Đo allocation rate và peak allocation burst.
3. Quan sát promotion/old-generation occupancy.
4. Đo GC pause, GC CPU và throughput.
5. Đối chiếu native memory và RSS.
6. Đặt heap max trong giới hạn container, chừa headroom cho native memory.
7. Chạy load test ở peak concurrency và failure scenario.

### Không đặt Xmx bằng container limit

Budget phải chứa heap, metaspace, code cache, thread stacks, direct buffers, JNI/native allocations, shared/file mappings và phần headroom vận hành.

### Xms và Xmx

Xms cao có thể giảm nhu cầu mở rộng heap sau startup nhưng làm footprint ban đầu lớn hơn. Xms thấp có thể tiết kiệm tài nguyên lúc idle nhưng runtime có thể cần mở rộng khi tải tăng. Hãy đo startup, memory footprint và behavior khi peak.

### MaxRAMPercentage

Tùy JDK, JVM có thể dùng một tỷ lệ memory khả dụng để tính heap ergonomics. Xác minh JVM đang nhận biết memory limit nào và heap max thực tế là bao nhiêu; đừng giả định tỷ lệ phần trăm áp dụng trực tiếp lên con số memory limit mà bạn nhìn thấy ở orchestration layer.

## 8. Lập ngân sách bộ nhớ ngoài heap

Khi heap được sizing xong, vẫn cần tính các thành phần ngoài heap.

| Thành phần | Metric hoặc bằng chứng |
|---|---|
| Metaspace/class metadata | MemoryPoolMXBean, NMT Class |
| Code cache | Code cache metrics, NMT Code |
| Thread stacks | Thread count, Xss, NMT Thread, OS maps |
| Direct buffers | BufferPoolMXBean, MaxDirectMemorySize |
| JNI/native libraries | NMT nếu được theo dõi, OS mappings |
| GC/JIT structures | NMT và JFR |
| Memory-mapped files | smaps/pmap, application lifecycle |
| File cache/cgroup | cgroup memory.stat |
| Shared mappings | RSS/PSS và smaps |

### Direct memory không phải mọi native memory

MaxDirectMemorySize có thể giới hạn direct buffer allocation theo behavior của JDK, nhưng không phải giới hạn tổng JNI/native allocation, thread stack hoặc mọi mapping.

### NMT

Bật Native Memory Tracking từ startup khi cần theo dõi HotSpot native categories:

~~~bash
-XX:NativeMemoryTracking=summary
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

NMT có overhead và không bao phủ mọi allocation bên ngoài HotSpot. Đối chiếu với RSS, PSS, smaps và cgroup metrics.

### Headroom phải dựa trên peak

Không sizing theo average memory. Peak có thể đến từ class loading, warm-up, direct buffer burst, thread creation, heap expansion hoặc page cache. Đo trong tình huống peak và rollout thực tế.

## 9. Chọn garbage collector theo mục tiêu

Collector là một phần của runtime profile. Hãy chọn theo latency, throughput, heap size, CPU budget, memory footprint và JDK support.

| Collector | Định hướng thường gặp | Cần kiểm chứng |
|---|---|---|
| Serial | Đơn giản, heap/tải nhỏ | Pause khi heap hoặc workload tăng |
| Parallel | Throughput | Pause và CPU dành cho GC |
| G1 | Cân bằng latency/throughput cho nhiều server workload | Pause target, mixed collections, live set |
| ZGC | Tail latency thấp với pause ngắn ở các workload phù hợp | CPU overhead, memory headroom, JDK support |
| Shenandoah | Concurrent compaction và pause ngắn ở bản build hỗ trợ | Support matrix, CPU và memory cost |

Không có collector tốt nhất cho mọi workload. Tên collector và feature availability phụ thuộc JDK vendor/version/platform.

### Cách chọn

- Nếu pause là nguyên nhân đã được chứng minh của p99, thử collector phù hợp mục tiêu latency.
- Nếu CPU là giới hạn và pause chấp nhận được, đo collector hướng throughput.
- Nếu heap nhỏ và process rất ngắn, chi phí/độ phức tạp collector cũng cần cân nhắc.
- Nếu live set lớn, đo native headroom và memory overhead của collector.
- Nếu container CPU quota thấp, concurrent GC có thể cạnh tranh CPU với application threads.

### Pause target không phải SLA

Một target hoặc flag cấu hình không bảo đảm mọi pause luôn nằm dưới giá trị đó. Đo pause distribution, GC CPU, allocation rate, throughput và tail latency dưới tải thực tế.

## 10. Đọc GC evidence trước khi đổi collector

GC log giúp trả lời vì sao collection xảy ra và collector đã làm gì.

Với JDK hỗ trợ unified logging, có thể bật log theo cú pháp tương ứng:

~~~bash
-Xlog:gc*,safepoint:file=/var/log/java/gc.log:time,uptime,level,tags
~~~

Cú pháp và tag cần xác minh theo JDK. Bảo đảm log rotation, disk capacity và quyền truy cập.

### Những gì cần quan sát

- Collection cause và tần suất.
- Pause duration distribution.
- Heap before/after collection.
- Allocation rate.
- Promotion và old-generation occupancy.
- Concurrent cycle duration.
- Humongous allocation hoặc large object behavior nếu collector có khái niệm đó.
- Safepoint time.
- GC CPU và application throughput.

### Không chỉ xem pause

Collector concurrent có thể giảm stop-the-world pause nhưng tiêu thụ thêm CPU và memory. Một hệ thống có p99 tốt hơn nhưng throughput thấp hơn hoặc bị CPU throttling có thể không đáp ứng mục tiêu.

### Kết hợp JFR

JFR có thể bổ sung allocation, CPU, lock, thread, compilation và GC events. Recording settings quyết định độ chi tiết và overhead. Dùng cùng workload và khoảng thời gian tương đương khi so baseline/candidate.

## 11. Chọn thread model và concurrency

Số thread là quyết định về khả năng thực thi đồng thời, không phải một con số càng lớn càng tốt.

### Platform threads

Platform thread thường gắn với OS thread và tiêu thụ native stack cùng tài nguyên hệ điều hành. Thread pool nên phản ánh loại công việc, CPU capacity, blocking behavior và giới hạn dependency.

### Virtual threads

Virtual threads phù hợp với nhiều workload có blocking I/O và số lượng task đồng thời lớn. Chúng giảm chi phí tạo/quản lý thread so với platform thread trong nhiều trường hợp, nhưng không loại bỏ giới hạn CPU, heap, connection pool hoặc downstream capacity.

### Chọn concurrency từ workload

- CPU-bound: concurrency hiệu quả thường liên quan số CPU khả dụng và mức song song thực tế.
- I/O-bound: có thể cần nhiều task đồng thời hơn, nhưng phải giới hạn queue, connection và downstream load.
- Batch: chọn số worker dựa trên throughput và resource budget.
- Message consumer: đồng bộ concurrency với partition, ordering và broker capacity.

### Đo thread và queue

Dùng ThreadMXBean, thread dump, JFR lock/thread events và metrics executor. Theo dõi active threads, queue depth, wait time, rejection, context switching và connection pool saturation.

### Thread-local và Xss

ThreadLocal có thể giữ object qua lifecycle của worker pool. Xss lớn làm tăng tiềm năng native stack budget trên mỗi platform thread. Đừng tăng Xss hoặc thread count khi chưa có stack evidence.

## 12. Chọn JIT và chiến lược startup

HotSpot thường dùng interpreter và tiered compilation để cân bằng startup với steady-state performance. JIT cần profile runtime để tối ưu hot code.

### Hai loại mục tiêu khác nhau

- **Cold start:** thời gian từ process start đến readiness/first useful request.
- **Steady state:** latency/throughput sau class loading, warm-up, JIT compilation và cache population.

Một cấu hình có steady-state throughput tốt nhưng warm-up dài có thể không phù hợp với process sống ngắn.

### Tránh tắt tiered compilation theo cảm giác

Các tùy chọn JIT thay đổi hành vi compile và profile. Chỉ thay đổi khi có evidence từ compilation log, JFR, startup benchmark hoặc CPU profile.

### Class loading và initialization

Startup có thể bị chi phối bởi classpath scanning, reflection, dependency injection, static initializer, TLS setup hoặc kết nối dependency. Tăng heap hoặc đổi collector thường không giải quyết trực tiếp các chi phí này.

### Native Image và các mô hình triển khai

Nếu startup hoặc memory footprint là mục tiêu chi phối, có thể đánh giá AOT/native image như một lựa chọn kiến trúc. So sánh build time, compatibility, reflection/resource metadata, peak RSS, warm-up, throughput, diagnostics và operational constraints. Đây là thay đổi execution model, không phải chỉ một JVM flag.



## 13. CPU quota, processor count và container awareness

HotSpot dùng thông tin CPU khả dụng cho các quyết định ergonomics như số GC worker, compilation thread và common pool sizing. Nếu JVM hiểu sai CPU capacity của container, cấu hình tự động có thể không phù hợp.

### Kiểm tra CPU thực tế

Đối chiếu CPU quota/period trong cgroup, cpuset, số processor JVM báo cáo, CPU throttling time và host/container CPU utilization.

### ActiveProcessorCount

Tùy chọn ActiveProcessorCount có thể ép JVM dùng một số processor nhất định cho các quyết định nội bộ. Chỉ dùng khi cần khắc phục mismatch đã được xác nhận hoặc cần kiểm soát có chủ đích. Giá trị này không tạo thêm CPU và không bỏ giới hạn quota của container.

### UseContainerSupport

Tính năng container support và cách đọc cgroup thay đổi theo JDK/vendor/version. Xác minh JVM thực sự nhìn thấy CPU/memory limit nào bằng VM.info, system properties, runtime metrics và log phù hợp. Không suy ra chỉ từ cấu hình Kubernetes.

### Dấu hiệu CPU throttling

Nếu CPU throttling cao, latency có thể tăng dù host còn nhiều CPU. Thêm GC worker hoặc thread có thể làm tranh chấp quota nặng hơn. So sánh CPU/request, throttled time, GC CPU và application throughput trước khi thay đổi.

## 14. Chọn cấu hình theo các profile dịch vụ

Các profile sau là điểm bắt đầu để đặt câu hỏi, không phải preset flags dùng chung. Mỗi profile vẫn cần đo trên JDK và workload đích.

| Profile | Ưu tiên | Hướng kiểm tra runtime | Trade-off cần theo dõi |
|---|---|---|---|
| API latency-sensitive | p99 và error rate | Collector phù hợp pause goal, giới hạn queue, lock profiling | GC CPU, native headroom, throughput |
| CPU-bound service | Throughput/CPU per request | JIT hot paths, allocation, concurrency theo CPU quota | Compilation, GC CPU, throttling |
| Batch worker | Throughput và completion time | Parallelism, heap live set, allocation/GC balance | Pause, memory peak, downstream load |
| Memory-constrained container | Peak cgroup memory | Heap/native budget, direct buffers, thread count | OOM kill, GC frequency, RSS |
| Startup-sensitive process | Time-to-ready | Class initialization, dependency startup, warm-up | Steady-state throughput, footprint |
| Connection-heavy service | Concurrent connections | Thread model, direct buffers, bounded pools | Native memory, file descriptors, queueing |
| Small utility process | Footprint và startup | Defaults, simple collector/runtime profile | Peak latency khi tải tăng |

### API latency-sensitive

Đo p95/p99, pause distribution, queue wait, lock contention và dependency latency. Collector chỉ là một trong nhiều thành phần. Nếu p99 do database hoặc lock, đổi collector không giải quyết bottleneck.

### CPU-bound service

Dùng JFR/profiler để xác định hot methods, compilation behavior và allocation. Đo CPU/request và throughput theo concurrency. Không tăng thread count vượt khả năng xử lý CPU nếu workload không blocking.

### Batch worker

Tối ưu completion time và cost per record. Theo dõi heap live set, allocation, GC CPU, downstream throughput và checkpoint. Một pause dài có thể chấp nhận nếu batch hoàn thành nhanh hơn và deadline vẫn đạt.

### Memory-constrained container

Đo RSS, cgroup memory.current, native categories, direct buffer và thread count. Chừa headroom cho file cache và native allocation. Đừng chỉ giảm Xmx mà bỏ qua leak direct buffer hoặc thread explosion.

### Startup-sensitive process

Đo từ process start đến readiness và first useful response. Profile class loading, initialization, dependency connection, JIT warm-up và cache population. Cân nhắc AOT/native image khi lợi ích startup/footprint lớn hơn chi phí build, compatibility và diagnostics.

## 15. Thiết kế baseline và thí nghiệm cấu hình

Không đổi flags dựa trên cảm giác. Trước hết tạo baseline có thể lặp lại.

### Ghi lại điều kiện

- Artifact/commit và image digest.
- JDK vendor/version/build.
- JVM flags và environment.
- CPU/memory/PID limits.
- Collector và heap configuration.
- Dataset, request mix và concurrency.
- Cache state và warm-up duration.
- Dependency version và response characteristics.
- Measurement duration và timestamp.
- Instrumentation/agent đang bật.

### Đo nhiều nhóm metric

| Nhóm | Chỉ số chính |
|---|---|
| User-facing | p50/p95/p99, error rate, timeout |
| Capacity | Throughput, queue depth, backlog |
| CPU | CPU/request, utilization, throttling |
| Heap | Used, committed, live set, allocation rate |
| GC | Frequency, pause, GC CPU, reclaimed bytes |
| Native | RSS/PSS, NMT categories, direct buffers |
| Threads | Active/platform/virtual thread, queue and lock wait |
| Lifecycle | Startup, warm-up, shutdown and recovery |

### Kiểm soát thử nghiệm

1. Chạy baseline trong môi trường ổn định.
2. Lặp lại đủ lần để hiểu noise.
3. Thay một yếu tố chính mỗi experiment.
4. Dùng cùng workload và cache conditions.
5. Đo cả steady state và cold start nếu cả hai quan trọng.
6. Ghi mọi thay đổi và command line.
7. Chạy correctness test trước khi so performance.
8. Lưu raw result, JFR, GC log và config snapshot.

### Khi nào một cải thiện có ý nghĩa?

Một thay đổi cần vượt mức noise và đạt ngưỡng đã đặt trước. Giảm average 2% trong khi p99 tăng 30% có thể là regression. Tăng throughput nhưng error rate hoặc CPU throttling vượt guardrail cũng không phải thành công.

## 16. Dùng công cụ runtime để xác minh giả thuyết

Mỗi công cụ trả lời một nhóm câu hỏi khác nhau.

| Công cụ | Dùng để |
|---|---|
| JFR | CPU, allocation, GC, lock, thread, compilation và runtime events |
| GC log | Collection cause, pause, heap occupancy, GC CPU |
| Thread dump | Thread state, deadlock, stack, lock wait |
| Heap dump | Object graph, retained heap, dominator, GC roots |
| NMT | Một phần native memory categories của HotSpot |
| JMX | Heap/non-heap pools, buffer pools, threads và runtime metrics |
| OS tools | RSS/PSS, mappings, CPU throttling, process limits |
| Application metrics/traces | Request latency, dependency timing, business outcome |

### JFR recording

~~~bash
jcmd <pid> JFR.start name=runtime-check settings=profile duration=60s filename=/var/log/java/runtime-check.jfr
jfr summary /var/log/java/runtime-check.jfr
~~~

Recording settings và command options phụ thuộc JDK. Profile recording có overhead; hãy kiểm tra event selection, duration và storage policy.

### Thread dump

~~~bash
jcmd <pid> Thread.print
~~~

Lấy nhiều snapshot cách nhau một khoảng phù hợp nếu cần xác định thread có tiến triển hay bị kẹt. Một snapshot không cho thấy đầy đủ timeline.

### Heap dump

~~~bash
jcmd <pid> GC.heap_dump /var/log/java/heap.hprof
~~~

Heap dump có thể lớn, gây pause hoặc làm đầy disk; cần kiểm tra storage, privacy và access control trước khi tạo.

### GC và native memory

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> GC.heap_info
jcmd <pid> VM.flags
~~~

NMT phải được bật từ startup. Không phải mọi native allocation đều nằm trong NMT.

### Dùng bằng chứng theo câu hỏi

Đừng tạo mọi loại dump trong mọi incident. Chọn artifact theo giả thuyết để giảm overhead và tránh ghi dữ liệu nhạy cảm không cần thiết.

## 17. Security, reliability và vận hành là guardrail của runtime

Một cấu hình nhanh hơn nhưng làm giảm an toàn hoặc khả năng phục hồi không phải cấu hình tốt.

### Security

- Dùng JDK có security updates.
- Không bật protocol/cipher yếu để chữa TLS failure.
- Bảo vệ heap dump, JFR và log vì có thể chứa dữ liệu nhạy cảm.
- Không đưa secret vào command line hoặc diagnostic artifact.
- Kiểm tra Java agents và native libraries có nguồn gốc đáng tin.
- Giữ quyền JMX/diagnostic tools ở mức tối thiểu.

### Reliability

- Đặt OOME policy phù hợp với khả năng phục hồi process.
- Cấu hình heap dump path và ErrorFile có disk budget.
- Đảm bảo readiness/liveness phản ánh đúng mục đích.
- Graceful shutdown có deadline và drain.
- Có restart backoff để tránh crash loop.
- Persist checkpoint và state quan trọng ngoài heap.

### Operability

- Lưu command line, image digest và JDK identity.
- Có GC/JFR policy phù hợp với privacy và storage.
- Theo dõi memory/CPU/thread/queue cùng business metrics.
- Ghi rõ owner, rationale và rollback criteria cho mỗi tuning.
- Kiểm tra config drift giữa môi trường staging và production.

## 18. Ví dụ tổng hợp: chọn runtime cho API trong container

Giả sử một API service có các yêu cầu sau. Các số dưới đây là giả định của bài tập để minh họa cách ra quyết định, không phải khuyến nghị mặc định:

- Container memory limit: 6 GiB.
- CPU quota: 2 vCPU.
- SLO p99: dưới 250 ms.
- Peak traffic: 1.200 request/second.
- Error rate: dưới 0,1%.
- Startup-to-ready: dưới 30 giây.
- Workload có JSON parsing, database calls và cache lookup.
- JFR baseline cho thấy allocation cao ở parsing; GC pause có vài spike nhưng phần lớn p99 đến từ queue wait và database.

### Bước 1: xác định bottleneck

Profile cho thấy p99 không chủ yếu do GC. Queue wait và database response chiếm phần lớn tail. Vì vậy, đổi collector ngay sẽ không giải quyết mục tiêu chính.

### Bước 2: lập budget memory

Ví dụ budget khởi đầu để thử nghiệm:

| Thành phần | Budget thử nghiệm |
|---|---:|
| Java heap max | 3.5 GiB |
| Metaspace/code cache | 0.35 GiB |
| Thread stacks và JVM native | 0.55 GiB |
| Direct buffers/native clients | 0.65 GiB |
| OS/file cache/headroom | 0.95 GiB |
| Tổng | 6.0 GiB |

Đây là phân bổ giả định để minh họa; số thực tế phải đo. Không coi các category là phép cộng chính xác của RSS hay cgroup accounting.

### Bước 3: chọn hướng thay đổi

- Giữ collector hiện tại trong experiment đầu vì evidence chưa chứng minh GC là bottleneck chính.
- Giảm allocation trong JSON parsing bằng một thay đổi code có kiểm soát.
- Đo CPU/request, allocation bytes/request và p99.
- Kiểm tra connection pool và queue wait với database team.
- Giữ concurrency trong giới hạn database capacity.
- Bật GC logging và continuous JFR có giới hạn storage.
- Theo dõi RSS/cgroup memory và direct buffer pools.

### Bước 4: so sánh candidate

Chạy cùng traffic mix, cùng database dataset và cùng CPU/memory quota. Đo throughput, p99, error rate, CPU throttling, allocation, GC và cgroup peak.

### Bước 5: quyết định

Nếu allocation giảm nhưng p99 không đổi vì database vẫn chi phối, giữ code change chỉ khi CPU/cost benefit đủ lớn. Nếu p99 tăng do queueing, điều chỉnh concurrency/pool sizing và thử lại. Chỉ đổi collector nếu GC evidence cho thấy collector là một phần đáng kể của tail.

### Kết luận ví dụ

Runtime configuration không thể thay thế capacity planning của dependency. Tối ưu phải theo bottleneck hiện tại và đo lại toàn bộ request path.

## 19. Ví dụ tổng hợp: batch worker và memory-constrained service

Một batch worker xử lý file lớn có throughput thấp, heap pressure cao và container memory gần limit.

### Baseline cần có

- Records/second và completion time.
- Allocation bytes/record.
- Live set sau GC.
- Old-generation occupancy.
- GC CPU và pause.
- Direct buffer usage.
- RSS/cgroup peak.
- Worker concurrency và downstream throughput.

### Các giả thuyết có thể thử

1. Batch size quá nhỏ tạo overhead per record.
2. Batch size quá lớn giữ nhiều object và tăng live set.
3. Worker concurrency cao làm tăng queue và buffer retention.
4. Parsing tạo object trung gian không cần thiết.
5. Direct buffer không được reuse/cleanup đúng lifecycle.

### Thử nghiệm theo từng bước

- Đo baseline ở một workload cố định.
- Thay batch size trong một phạm vi nhỏ.
- Đo throughput và peak memory.
- Giữ concurrency cố định khi so batch size.
- Sau đó thay concurrency riêng và đo lại.
- Dùng JFR allocation và GC log để xác định chi phí object.
- Dùng BufferPoolMXBean/NMT/OS maps nếu RSS không khớp heap.

### Quyết định

Không chọn batch size tối đa chỉ vì throughput cao nhất trong một lần chạy. Chọn điểm đạt deadline và throughput mục tiêu trong memory budget, có headroom cho peak và recovery.

## 20. Quy trình chọn cấu hình runtime theo evidence

Dùng quy trình dưới đây cho một thay đổi runtime mới. Mỗi bước phải tạo ra một kết quả có thể xem lại.

### Bước 1: xác định mục tiêu

Viết mục tiêu bằng metric và thời hạn. Ví dụ: p99 dưới ngưỡng ở peak traffic, completion time của batch, startup-to-ready, hoặc peak cgroup memory.

### Bước 2: mô tả workload và môi trường

Ghi request mix, payload, concurrency, arrival rate, cache state, dependency latency, JDK, CPU quota, memory limit và container runtime.

### Bước 3: đo baseline

Thu thập latency percentiles, throughput, error rate, CPU/request, throttling, heap/live set, allocation, GC, RSS/PSS, direct buffers, thread count và queue depth.

### Bước 4: tìm bottleneck

Dùng trace/JFR/GC log/thread dump/heap dump/NMT/OS metrics để xác định phần chi phí đang chi phối. Phân biệt CPU, GC, lock, I/O, memory pressure và dependency bottleneck.

### Bước 5: viết giả thuyết và guardrail

Ghi cơ chế dự kiến cải thiện, metric kỳ vọng, chi phí có thể tăng và dữ liệu nào sẽ bác bỏ giả thuyết. Đặt guardrail trước khi chạy experiment.

### Bước 6: thay một yếu tố chính

Chỉ thay một yếu tố có thể cô lập như heap sizing, collector, concurrency, batch size hoặc một code path. Nếu nhiều thay đổi phải đi cùng nhau, ghi rõ quan hệ phụ thuộc.

### Bước 7: đo lại và quyết định

Chạy cùng workload, lặp lại, so sánh effect size và tail. Giữ thay đổi khi lợi ích vượt noise, correctness giữ nguyên và không vi phạm guardrail.

### Bước 8: rollout và quan sát

Deploy canary, theo dõi technical/business/security signals, tăng traffic từng bước và rollback khi threshold bị vi phạm.

## 21. Ghi decision record cho cấu hình runtime

Một quyết định cấu hình nên có tài liệu ngắn để người vận hành hiểu lý do và có thể tái lập.

~~~text
Runtime Configuration Decision Record

Service:
Owner:
Date:
Artifact / image digest:
JDK vendor / version / build:

Service goals:
- SLO:
- Peak workload:
- Startup / recovery requirement:
- Resource budget:

Baseline:
- Latency percentiles:
- Throughput / error rate:
- CPU / throttling:
- Heap / allocation / GC:
- RSS / native / cgroup:
- Threads / queues:

Observed bottleneck:
Evidence:
Hypothesis:
Configuration or code change:
Expected benefit:
Expected cost / risk:

Experiment:
- Workload:
- Environment:
- Warm-up / duration / repetitions:
- Metrics:
- Correctness checks:

Result:
- Benefit:
- Cost:
- Guardrail status:
- Reproducibility:

Decision: KEEP / REVISE / REJECT / INCONCLUSIVE
Rollout plan:
Rollback trigger:
Rollback procedure:
Follow-up owner:
~~~

### Ví dụ cách ghi rationale

Không ghi: “Tăng heap vì service hay chậm.”

Hãy ghi: “GC log và JFR cho thấy allocation burst trong workload import làm young collection dày; live set ổn định, container còn native headroom. Thử tăng heap max trong budget hiện có để giảm collection frequency; giữ nếu throughput và p99 cải thiện mà peak cgroup memory, old-generation occupancy và error rate vẫn trong guardrail.”

Decision record cần lưu cả kết quả âm. Một giả thuyết bị bác bỏ vẫn là tri thức hữu ích cho lần tuning tiếp theo.

## 22. Rollout, canary và rollback cấu hình

Cấu hình runtime có thể ảnh hưởng toàn bộ process. Thay đổi Xmx, collector, thread model hoặc JIT options cần rollout có kiểm soát.

### Trước rollout

- Lưu artifact, image digest, JDK identity và command line.
- Xác minh config đã được test trên cùng JDK/OS/architecture.
- Kiểm tra container memory/CPU limit và dependency capacity.
- Chuẩn bị dashboard và alert cho guardrail.
- Xác định cách quay về config trước.
- Kiểm tra thay đổi có cần restart process hay không.

### Canary

Bắt đầu với một phần nhỏ instance hoặc traffic. Chờ readiness, quan sát đủ workload đại diện và so sánh với control. Không tăng traffic nếu sample quá ít hoặc chưa trải qua peak path quan trọng.

### Rollback trigger

Ví dụ:

- p95/p99 vượt SLO trong cửa sổ đã định.
- Error rate hoặc timeout tăng.
- OOM kill, OOME hoặc crash loop.
- CPU throttling hoặc GC CPU tăng vượt budget.
- Queue depth/backlog tiếp tục tăng.
- Peak RSS/cgroup memory tiến sát limit.
- Correctness/business invariant fail.
- Startup/readiness không đạt deadline.

### Thực hiện rollback

1. Dừng rollout và ngừng tăng traffic.
2. Tắt feature flag nếu thay đổi có thể đảo bằng flag an toàn.
3. Drain instance theo lifecycle policy.
4. Khôi phục JVM flags/config/image đã lưu.
5. Restart instance theo rolling policy.
6. Chờ readiness và chạy smoke/business tests.
7. Xác nhận metric quay về baseline.
8. Giữ lại evidence của candidate để phân tích.

### Chú ý thay đổi không thể đảo bằng config

Một cấu hình có thể thay đổi format dữ liệu, message hoặc side effect. Rollback flags không hoàn tác state đã ghi. Khi có migration hoặc behavior change, cần forward/backward compatibility và kế hoạch phục hồi dữ liệu riêng.

## 23. Những anti-pattern khi chọn runtime

| Anti-pattern | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Dùng cùng một bộ flags cho mọi service | Mục tiêu và workload khác nhau | Chọn profile theo SLO và evidence |
| Tăng Xmx khi RSS cao | Container OOM dù heap pressure giảm | Đối chiếu native memory và cgroup |
| Đổi collector vì thấy một pause | Có thể tăng CPU/memory mà không sửa p99 | Xem pause distribution và request trace |
| Tăng thread để tăng throughput | Queueing, context switch, downstream overload | Đo scaling theo concurrency |
| Tắt JIT/tiered compilation theo cảm giác | Steady-state performance có thể giảm | Đo startup và compilation evidence |
| Chỉ đo average latency | Bỏ sót tail regression | Xem p95/p99 và error rate |
| Dùng một lần benchmark | Noise bị nhầm là cải thiện | Nhiều lần chạy và cùng workload |
| Bật mọi diagnostic ở mức cao liên tục | Overhead, disk và privacy risk | Chọn recording/log policy có budget |
| Coi NMT là toàn bộ native memory | Bỏ sót third-party/native mapping | Đối chiếu OS/cgroup metrics |
| Chỉ nhìn heap used | Bỏ qua direct, stack, metaspace và RSS | Theo dõi full memory budget |
| Tối ưu microbenchmark rồi dừng | Không cải thiện service-level metric | Load test và production verification |
| Không lưu config snapshot | Không tái lập được kết quả | Lưu command line và image digest |
| Rollout toàn fleet ngay | Blast radius lớn | Canary và rollback guardrail |
| Giữ tuning không còn lý do | Config drift và complexity | Review định kỳ theo evidence |

## 24. Checklist capstone: từ mục tiêu đến runtime profile

### Xác định mục tiêu

- [ ] SLO latency/throughput/availability được ghi rõ.
- [ ] Startup, recovery và cost objective được xác định.
- [ ] Guardrail correctness, security và memory được đặt.
- [ ] Workload peak, burst và failure case được mô tả.

### Hiểu runtime và môi trường

- [ ] JDK vendor/version/build được ghi.
- [ ] Collector, heap flags và diagnostics hiện tại được inventory.
- [ ] CPU quota, cpuset, memory/PID limits được xác minh.
- [ ] Dependency capacity và connection budget được biết.
- [ ] Agent, native library và security configuration được kiểm tra.

### Đo baseline và tìm bottleneck

- [ ] Request mix, dataset, concurrency và arrival model đại diện.
- [ ] p50/p95/p99, throughput và error rate được đo.
- [ ] CPU/request, throttling và queue depth được ghi.
- [ ] Heap live set, allocation và GC evidence được thu.
- [ ] RSS/PSS, NMT, direct buffers và cgroup memory được đối chiếu.
- [ ] JFR/thread/heap dump chỉ được tạo khi phù hợp giả thuyết.

### Chọn và kiểm chứng cấu hình

- [ ] Mỗi thay đổi có giả thuyết và tiêu chí bác bỏ.
- [ ] Heap và native memory có headroom cho peak.
- [ ] Collector phù hợp mục tiêu và JDK support.
- [ ] Thread/concurrency không vượt capacity của dependency.
- [ ] JIT/startup strategy phù hợp vòng đời process.
- [ ] Correctness và security tests pass.
- [ ] Candidate được đo trên cùng workload và môi trường.
- [ ] Lợi ích vượt noise và không vi phạm guardrail.

### Triển khai và vận hành

- [ ] Decision record được lưu.
- [ ] Canary và stop criteria được định nghĩa.
- [ ] Rollback config/image được chuẩn bị và thử.
- [ ] Dashboard/alert có technical và business metrics.
- [ ] Deployment record lưu image digest, JDK và command line.
- [ ] Có owner và lịch review lại tuning.

## 25. Bài tập capstone

### Bài 1: API p99 cao nhưng GC pause thấp

Một API có p99 vượt SLO. GC pause thấp, JFR cho thấy nhiều thời gian chờ monitor và database.

**Câu hỏi:** Bạn có đổi collector không? Hãy lập giả thuyết và chọn metric cần đo tiếp.

**Gợi ý:** Kiểm tra lock contention, queue wait, pool sizing và downstream latency.

### Bài 2: Heap tăng nhưng container không còn headroom

Heap live set tăng dần, RSS gần memory limit và cgroup ghi nhận memory pressure.

**Câu hỏi:** Làm sao phân biệt heap retention với direct/native growth? Hãy chọn JMX, NMT, heap dump và OS metrics theo thứ tự.

**Gợi ý:** Heap dump/GC log cho object retention; BufferPoolMXBean/NMT/smaps cho phần ngoài heap.

### Bài 3: CPU quota thấp và GC concurrent

Service dùng collector concurrent nhưng CPU throttling tăng khi peak traffic.

**Câu hỏi:** Những trade-off nào cần đo? Khi nào giảm GC worker hoặc chọn collector khác có thể giúp?

**Gợi ý:** Đo GC CPU, application CPU, pause, throughput và throttled time trong cùng workload.

### Bài 4: Batch throughput cao nhưng OOM kill

Candidate tăng batch size và throughput nhưng cgroup peak vượt limit.

**Câu hỏi:** Bạn chọn batch size nào? Cần tính những thành phần memory nào ngoài heap?

**Gợi ý:** Đánh giá peak memory, live set, direct buffers, thread stacks, native clients và headroom.

### Bài 5: Scale-to-zero và JIT warm-up

Một service có startup-to-ready tốt nhưng request đầu chậm; steady-state rất nhanh.

**Câu hỏi:** Bạn sẽ đo cold start, first-request latency và steady-state ra sao? Có nên tắt JIT không?

**Gợi ý:** Tách startup, warm-up, class initialization và steady-state; đánh giá AOT/native image nếu có lợi ích rõ.

### Bài 6: Tuning tăng throughput nhưng p99 xấu

Tăng concurrency làm throughput tăng 10% nhưng p99 gấp đôi và database pool timeout xuất hiện.

**Câu hỏi:** Cấu hình có đạt mục tiêu không? Hãy đề xuất giới hạn concurrency, queue và rollback trigger.

**Gợi ý:** Throughput phải đi cùng latency, error rate và dependency capacity.

### Bài 7: Thiết kế decision record

Chọn một service bạn biết và viết decision record cho một thay đổi runtime giả định.

**Câu hỏi:** Ghi mục tiêu, baseline, evidence, hypothesis, configuration change, expected cost, guardrail, result và rollback plan.

**Gợi ý:** Mọi quyết định phải có metric và điều kiện có thể bác bỏ.

## 26. Ghi nhớ khi chọn cấu hình runtime

Một runtime profile có cơ sở phải nối được năm yếu tố:

1. **Mục tiêu dịch vụ:** SLO latency, throughput, availability, startup, recovery và cost.
2. **Workload thực tế:** request mix, concurrency, allocation, live set, dependency và peak behavior.
3. **Giới hạn môi trường:** JDK, CPU quota, memory/PID limit, native budget và dependency capacity.
4. **Bằng chứng:** baseline, GC log, JFR, thread/heap dump, NMT, OS metrics và business outcomes.
5. **Quyết định có thể đảo ngược:** giả thuyết, guardrail, canary, rollback và decision record.

Bắt đầu bằng cấu hình đơn giản được JDK hỗ trợ, đo trên workload đại diện và chỉ thêm tuning khi có bằng chứng. Đánh giá mỗi thay đổi trên toàn request path và toàn memory budget; một metric tốt lên không đủ nếu correctness, tail latency, CPU, native memory hoặc khả năng phục hồi xấu đi. Cấu hình runtime tốt là cấu hình đạt mục tiêu dịch vụ trong giới hạn đã xác minh, có thể giải thích, tái lập và vận hành an toàn.
