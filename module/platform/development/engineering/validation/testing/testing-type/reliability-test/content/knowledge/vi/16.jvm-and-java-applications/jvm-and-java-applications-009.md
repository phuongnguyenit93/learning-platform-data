# Đối chiếu sức khỏe JVM với kết quả người dùng nhận được

Một ứng dụng Java có thể báo JVM đang chạy, heap còn dung lượng và health endpoint trả HTTP 200 nhưng người dùng vẫn gặp timeout, thao tác chậm hoặc giao dịch không hoàn tất. Ngược lại, một chỉ số JVM tăng cao chưa chắc đã gây ảnh hưởng tới người dùng nếu hệ thống vẫn đáp ứng SLI/SLO và có đủ năng lực dự phòng. Vì vậy, kiểm thử độ tin cậy cần đối chiếu tín hiệu bên trong JVM với kết quả thực tế của hành trình nghiệp vụ.

Phân tích sự cố JVM thường kết hợp ba nhóm bằng chứng: metric cho biết điều gì đang thay đổi theo thời gian; log ghi lại sự kiện và ngữ cảnh tại thời điểm xảy ra; thread dump, heap dump và Java Flight Recorder (JFR) giúp quan sát trạng thái nội bộ sâu hơn. Mỗi nguồn có góc nhìn và giới hạn riêng. Một heap dump không tự giải thích vì sao người dùng timeout; một thread dump không cho biết chính xác request nào thất bại; một biểu đồ CPU không chỉ ra đoạn code gây tải nếu thiếu trace hoặc profile.

Bài học này trình bày cách liên kết sức khỏe JVM với SLI/SLO, thu thập metric, GC log, application log và dump, đọc chúng theo cùng một dòng thời gian, rồi xác minh tác động bằng request và kết quả nghiệp vụ. Mục tiêu là phân biệt triệu chứng kỹ thuật với ảnh hưởng người dùng, tìm nguyên nhân có bằng chứng và xác nhận hệ thống phục hồi sau khi sự cố được xử lý.

## 1. Bắt đầu từ kết quả người dùng, sau đó mới đi vào JVM

Một sự cố reliability cần được mô tả bằng hành vi mà người dùng hoặc hệ thống gọi nhận được. Ví dụ:
- Tỷ lệ request tạo đơn thành công giảm.
- p99 latency tăng vượt SLO.
- Người dùng nhận timeout dù một số request cuối cùng vẫn được xử lý phía server.
- API trả thành công nhưng trạng thái giao dịch không chuyển sang hoàn tất.
- Một nhóm tenant hoặc một endpoint bị ảnh hưởng trong khi các luồng khác vẫn bình thường.

Các triệu chứng này là điểm bắt đầu để xác định phạm vi điều tra. Sau đó mới đối chiếu JVM metrics, GC, thread, heap, log và dump để tìm nguyên nhân.

Nên phân biệt ba lớp tín hiệu:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Kết quả người dùng | Hành trình có hoàn tất đúng và đúng hạn không? | Success rate, p95/p99, timeout, trạng thái đơn hàng |
| Ứng dụng | Request đi qua service và dependency như thế nào? | HTTP status, trace span, queue wait, retry, transaction result |
| JVM và runtime | Process dùng tài nguyên và thực thi ra sao? | Heap, GC pause, thread, CPU, allocation, class loading |

Nếu chỉ quan sát JVM, nhóm có thể tối ưu một chỉ số không liên quan tới sự cố. Nếu chỉ quan sát HTTP, nhóm có thể thấy timeout nhưng không biết thread bị giữ do GC, lock contention hay dependency chậm. Cần ghép các lớp theo cùng thời gian và phạm vi request.

## 2. Xây dựng SLI theo hành trình và phân khúc

Một SLI tổng hợp ở cấp process có thể che khuất lỗi. Ví dụ, JVM vẫn sống và phần lớn endpoint trả lời nhưng endpoint thanh toán bị chậm hoàn toàn. Hãy đo theo hành trình hoặc loại request có ý nghĩa nghiệp vụ.

Các tín hiệu thường cần:
- **Availability/success rate:** tỷ lệ request hoặc giao dịch hoàn tất đúng hợp đồng.
- **Latency:** p50, p95, p99 và phân bố thời gian theo endpoint hoặc operation.
- **Throughput:** request hoặc giao dịch hoàn tất mỗi giây.
- **Timeout/error rate:** phân biệt timeout ở client, gateway, ứng dụng và dependency.
- **Queueing:** số request chờ, thời gian chờ và tuổi công việc cũ nhất.
- **Business completion:** giao dịch đạt trạng thái cuối hợp lệ, không chỉ HTTP response thành công.
- **Data correctness:** không trùng, mất hoặc sai trạng thái giao dịch.

Ví dụ, API tạo đơn trả HTTP 202 có thể chỉ xác nhận công việc đã được tiếp nhận. Nếu SLI đo đơn hoàn tất, cần theo dõi tới trạng thái ORDER_COMMITTED hoặc trạng thái nghiệp vụ cuối được định nghĩa. Không tính một request là thành công chỉ vì server đã trả response.

Phân đoạn SLI theo route, tenant, vùng hoặc loại giao dịch khi điều đó giúp xác định blast radius. Tránh nhãn metric có cardinality cao như user ID hoặc transaction ID; dùng log/trace để truy vấn từng giao dịch.

## 3. JVM health không đồng nghĩa service health

JVM có thể đang chạy nhưng service không còn phục vụ tốt. Một số ví dụ:
- Process còn sống nhưng tất cả request thread đang chờ một lock.
- Heap chưa chạm giới hạn nhưng allocation rate cao làm GC chạy liên tục.
- GC pause trung bình thấp nhưng một vài pause dài làm p99 vượt SLO.
- Heap ổn định nhưng direct memory hoặc native memory tăng khiến container bị OOM kill.
- Thread pool đầy vì dependency chậm, dù CPU thấp.
- Health endpoint dùng một thread riêng và vẫn trả UP trong khi request pool đã bão hòa.
- JVM và ứng dụng khỏe nhưng database hoặc API ngoài không đáp ứng.

Ngược lại, một chỉ số như heap committed cao không tự chứng minh có memory leak. JVM có thể giữ vùng heap đã commit để tái sử dụng. Cần xem heap used sau GC, xu hướng qua nhiều chu kỳ, allocation, object retention và giới hạn container.

Hãy dùng health indicator như một tín hiệu bổ sung. Kết luận service khỏe phải dựa trên synthetic transaction hoặc request thực tế đại diện cho hành trình, cùng SLI/SLO và trạng thái dữ liệu.

## 4. Bộ metric JVM cần theo dõi

Một bộ metric nền nên bao gồm:

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Heap | Used, committed, max | Mức sử dụng và headroom của heap |
| GC | Collection count, pause duration, time spent, cause | Tần suất và tác động của garbage collection |
| Allocation | Allocation rate, bytes allocated, promotion | Tốc độ tạo object và áp lực lên GC |
| Non-heap | Metaspace, code cache | Bộ nhớ ngoài heap do JVM quản lý |
| Threads | Live, daemon, peak, blocked, runnable | Số lượng và trạng thái thread |
| CPU | Process CPU, system CPU, load average | Mức sử dụng CPU và tranh chấp |
| Class loading | Loaded/unloaded class count | Tăng trưởng class và hoạt động classloader |
| Buffer/native | Direct buffer pool, native memory nếu có | Bộ nhớ ngoài heap và buffer |
| Safepoint | Time to reach safepoint, safepoint duration | Thời gian JVM dừng hoặc đồng bộ ở safepoint |
| Process | Uptime, restart, exit code, RSS | Vòng đời process và bộ nhớ thực tế |

Các tên metric cụ thể phụ thuộc JDK, collector, thư viện instrumentation và phiên bản Spring Boot/Micrometer. Trước khi viết alert hoặc dashboard, xác minh metric thực sự được export và đơn vị của nó.

### Heap used, committed và max

- **Used:** dung lượng heap đang được object sử dụng tại thời điểm đo.
- **Committed:** dung lượng heap JVM đã nhận từ hệ điều hành để có thể sử dụng.
- **Max:** giới hạn heap tối đa mà JVM được phép sử dụng theo cấu hình/runtime.

Committed có thể lớn hơn used đáng kể và không nhất thiết là rò rỉ. Max có thể không bằng giới hạn memory container. Heap max cần được đặt trong bối cảnh metaspace, thread stack, direct buffer, native library và overhead của JVM.

Một dấu hiệu cần điều tra là heap used sau các chu kỳ GC đầy đủ tiếp tục tăng qua nhiều vòng tải tương đương, đặc biệt khi số request và dữ liệu đầu vào ổn định. Đây vẫn chỉ là dấu hiệu; cần heap dump hoặc phân tích object retention để xác nhận.

## 5. Đo GC và diễn giải đúng tác động

Garbage collection thu hồi object không còn được tham chiếu. GC là hoạt động bình thường, nhưng tần suất hoặc thời gian pause quá cao có thể làm tăng latency, giảm throughput và tạo timeout.

Các tín hiệu nên theo dõi:
- Số lần GC theo loại và nguyên nhân.
- Thời gian mỗi lần collection và tổng thời gian GC.
- Pause duration histogram, đặc biệt p95/p99 và max.
- Heap occupancy trước và sau GC.
- Allocation rate.
- Promotion/old-generation occupancy.
- Concurrent cycle duration và mức độ tiến triển nếu collector hỗ trợ.
- Safepoint duration và thời gian chờ vào safepoint.

Không nên kết luận GC là nguyên nhân chỉ vì CPU hoặc GC time tăng cùng lúc latency tăng. Có thể request tăng tải làm allocation tăng; hoặc dependency chậm làm request giữ object lâu, khiến heap tăng. Cần so sánh timeline và kiểm tra liệu GC pause có trùng với khoảng latency xấu ở phía người dùng.

### Young và old generation

Với các collector phân chia thế hệ, object sống lâu có thể được promote sang old generation. Tăng promotion rate có thể là dấu hiệu workload thay đổi, cache giữ object lâu hơn hoặc ứng dụng tạo nhiều object có vòng đời dài. Với collector không dùng mô hình thế hệ giống nhau, metric và cách diễn giải có thể khác.

Đọc metric theo collector đang sử dụng. G1, ZGC, Shenandoah và Parallel GC có cơ chế, mục tiêu và log khác nhau. Không áp dụng một ngưỡng pause chung cho mọi collector và mọi workload.

## 6. GC log: nguồn bằng chứng theo thời gian

Trên các JDK hiện đại, unified logging có thể bật GC log bằng tùy chọn JVM. Ví dụ:

~~~text
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags
~~~

Cấu hình này minh họa cách ghi log GC và safepoint với timestamp, uptime, level và tag. Cú pháp và tag khả dụng phụ thuộc phiên bản JDK; cần xác minh trong runtime đang dùng.

GC log giúp trả lời:
- Khi nào GC bắt đầu và kết thúc?
- Collector xử lý bao nhiêu heap?
- Pause kéo dài bao lâu?
- Heap sau GC có giảm hay vẫn tăng?
- Có allocation pressure hoặc humongous allocation không?
- Có Full GC hoặc chu kỳ bất thường không?
- Safepoint có mất nhiều thời gian để đạt tới không?

Nên lưu GC log theo rotation và giới hạn dung lượng. Nếu chỉ ghi log vào filesystem container tạm thời, dữ liệu có thể mất khi Pod restart. Dùng log collector hoặc volume phù hợp và xác nhận log được flush trước khi process kết thúc.

Không bật mức log quá chi tiết vô thời hạn nếu overhead hoặc dung lượng chưa được đánh giá. Có thể tăng độ chi tiết trong cửa sổ kiểm thử hoặc dùng JFR để thu thập có mục tiêu.

## 7. CPU, thread và lock contention

CPU cao có thể đến từ:
- Tải request tăng.
- Vòng lặp hoặc thuật toán tốn CPU.
- Serialization/deserialization.
- Regex hoặc xử lý dữ liệu quá lớn.
- GC hoặc JIT compilation.
- Retry storm.
- Thread spin hoặc lock contention.

CPU thấp không có nghĩa ứng dụng khỏe. Nếu thread bị block chờ database, network hoặc lock, process có thể dùng ít CPU nhưng request vẫn timeout.

Theo dõi:
- Process CPU và container CPU throttling.
- Số thread live/peak.
- Số thread RUNNABLE, BLOCKED, WAITING và TIMED_WAITING.
- Thread pool active, queue size và rejected count.
- Connection pool active/idle/pending.
- Lock contention và monitor wait nếu có instrumentation.
- Request in-flight và latency theo route.

Số thread tăng liên tục có thể là thread leak hoặc cấu hình pool không giới hạn. Một số lượng thread cao nhưng ổn định có thể là bình thường. Cần xem trạng thái, stack trace, pool owner và xu hướng.

## 8. Thread dump: chụp trạng thái thực thi

Thread dump là ảnh chụp các thread và stack trace tại một thời điểm. Nó giúp tìm:
- Nhiều thread cùng chờ một monitor hoặc lock.
- Thread pool bị chiếm bởi cùng một loại công việc.
- Deadlock được JVM phát hiện.
- Nhiều thread chờ network hoặc database.
- Thread RUNNABLE tập trung ở một đoạn code tốn CPU.
- Executor có nhiều task chờ nhưng không có worker tiến triển.

Có thể lấy thread dump bằng jcmd:

~~~bash
jcmd <pid> Thread.print -l
~~~

Hoặc dùng:

~~~bash
jstack -l <pid>
~~~

<pid> là process ID của JVM trong môi trường thực thi. Lệnh cần quyền attach phù hợp và binary JDK tương thích. Trong container, PID thường khác PID trên host; xác minh đúng process và namespace.

Một thread dump đơn lẻ chỉ là snapshot. Để phân biệt thread đang chờ bình thường với thread bị kẹt, lấy vài dump cách nhau một khoảng ngắn trong cùng cửa sổ sự cố. Nếu cùng thread giữ nguyên stack và trạng thái qua nhiều lần, đó là manh mối mạnh hơn. Không nên kết luận deadlock chỉ từ nhiều thread WAITING; deadlock cần chu trình khóa hoặc bằng chứng tương đương.

### Đọc thread dump có hệ thống

1. Ghi timestamp và PID.
2. Đếm thread theo trạng thái.
3. Tìm thread pool và tên thread theo prefix.
4. Tìm BLOCKED và monitor/lock owner.
5. So sánh các dump liên tiếp để tìm stack không tiến triển.
6. Đối chiếu stack với route, trace, queue và dependency latency.
7. Kiểm tra deadlock section nếu JVM cung cấp.
8. Xác định pool nào cạn và tác vụ nào giữ worker.

Không chỉ tìm từ khóa BLOCKED. Thread RUNNABLE có thể đang thực thi CPU-bound code hoặc ở native call; thread WAITING có thể đang chờ queue bình thường. Cần đọc stack và đối chiếu với metric.

## 9. Heap dump: tìm object retention và memory leak

Heap dump ghi lại các object đang tồn tại và quan hệ tham chiếu tại thời điểm chụp. Nó có thể giúp tìm:
- Collection hoặc cache tăng không giới hạn.
- Object được giữ bởi static field hoặc singleton.
- Listener, ThreadLocal hoặc classloader không được giải phóng.
- Buffer hoặc payload lớn được giữ qua request.
- Một số lượng lớn object có cùng kiểu.
- Đường tham chiếu ngăn object được garbage collect.

Có thể tạo heap dump bằng:

~~~bash
jcmd <pid> GC.heap_dump /secure-diagnostics/heap.hprof
~~~

Heap dump có thể rất lớn và thao tác có thể gây pause, tăng I/O hoặc ảnh hưởng latency. Chỉ chụp trong môi trường và thời điểm đã đánh giá, bảo đảm dung lượng đĩa đủ và có quyền truy cập phù hợp. Với production, tuân theo quy trình incident và data handling của tổ chức.

Phân tích bằng công cụ như Eclipse MAT hoặc công cụ tương thích:
- Histogram: số lượng và tổng shallow size theo class.
- Dominator tree: object giữ phần lớn heap.
- Retained size: lượng bộ nhớ sẽ có thể giải phóng nếu object và các object chỉ được nó giữ không còn reachable.
- Paths to GC roots: đường tham chiếu giữ object sống.
- Leak suspects: nhóm object đáng điều tra, không phải kết luận tự động.

Shallow size chỉ là kích thước trực tiếp của object. Retained size thể hiện phạm vi object đang được giữ gián tiếp. Đừng chỉ nhìn class có số lượng lớn; cần xác định vì sao object còn reachable và liệu mức giữ đó có phù hợp với workload.

## 10. Phân biệt heap leak, native memory và container OOM

Container có thể bị OOM kill dù heap chưa đạt Xmx. Tổng memory process gồm nhiều phần:
- Java heap.
- Metaspace và code cache.
- Thread stack.
- Direct byte buffers.
- Native allocations từ thư viện/JNI.
- JIT/compiler và GC structures.
- Memory-mapped files và các vùng native khác.
- Overhead của runtime và hệ điều hành.

Do đó, cần đối chiếu heap metrics với RSS/container working set và giới hạn cgroup. Nếu RSS tăng nhưng heap used ổn định, điều tra native memory, direct buffers, thread count, memory mapping hoặc native library.

Một số JDK cung cấp Native Memory Tracking (NMT), có thể bật bằng tùy chọn khởi động như -XX:NativeMemoryTracking=summary hoặc detail, rồi truy vấn bằng jcmd. NMT có overhead và phải được bật trước khi khởi động JVM; không thể bật đầy đủ hồi tố cho một process đang chạy nếu chưa cấu hình.

Ví dụ truy vấn:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

Đọc kết quả cùng RSS, container memory, direct buffer pool và thread count. Không quy mọi OOM cho heap leak.

## 11. Java Flight Recorder và phân tích theo thời gian

Java Flight Recorder (JFR) ghi lại sự kiện runtime như CPU samples, allocation, lock contention, thread park, GC, class loading và một số sự kiện ứng dụng nếu được instrument. JFR hữu ích khi metric cho biết có vấn đề nhưng cần hiểu hoạt động nào chiếm tài nguyên.

Có thể bắt đầu một recording bằng jcmd:

~~~bash
jcmd <pid> JFR.start name=reliability settings=profile duration=5m filename=/secure-diagnostics/reliability.jfr
~~~

Hoặc khởi tạo recording rồi dừng sau khi đã thu thập đủ:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile
jcmd <pid> JFR.dump name=incident filename=/secure-diagnostics/incident.jfr
jcmd <pid> JFR.stop name=incident
~~~

Các lệnh và profile có thể khác theo JDK. Profile thường thu thập chi tiết hơn default và có thể có overhead cao hơn. Hãy đánh giá overhead trên workload tương tự trước khi bật lâu dài.

JFR có thể giúp trả lời:
- Method hoặc stack nào dùng CPU nhiều?
- Allocation đến từ code path nào?
- Lock contention xuất hiện ở đâu?
- GC và safepoint có trùng với latency spike không?
- Thread nào bị park hoặc block?
- Có class loading hoặc compilation bất thường không?

JFR là dữ liệu chẩn đoán, không thay thế metric người dùng. Ghép timestamp của recording với trace và SLI để xác định hoạt động JVM nào trùng với request bị ảnh hưởng.

## 12. Application log và structured logging

Application log bổ sung ngữ cảnh mà JVM metric không có. Log nên ghi sự kiện ở ranh giới nghiệp vụ và dependency:
- Request bắt đầu/kết thúc hoặc transaction state transition.
- Dependency timeout, retry attempt và retry delay.
- Circuit breaker state change.
- Queue enqueue/dequeue và processing duration.
- Database pool exhaustion hoặc query timeout.
- Application startup, readiness, shutdown và restart.
- Exception type, root cause và nơi phát sinh.

Ưu tiên structured logging với các trường có tên ổn định:
- timestamp UTC.
- service, instance/pod và version.
- trace ID/span ID.
- request hoặc correlation ID.
- operation/route.
- dependency và attempt number.
- elapsed time, timeout/deadline.
- outcome và error category.
- run ID/scenario ID trong kiểm thử.

Không ghi access token, password, session cookie, dữ liệu thanh toán hoặc payload nhạy cảm vào log. Nếu cần định danh giao dịch, dùng reference an toàn hoặc hash theo chính sách.

Log exception cần giữ nguyên cause chain nhưng tránh ghi cùng lỗi ở mọi tầng như hàng nghìn bản sao. Có thể ghi chi tiết ở nơi xử lý và log tóm tắt ở caller, đồng thời đếm metric để không làm log pipeline quá tải trong retry storm.

## 13. Liên kết metric, log, trace và dump bằng cùng dòng thời gian

Các nguồn bằng chứng cần được đồng bộ thời gian. Nếu clock của node lệch, GC pause có thể bị đặt sai vị trí so với request timeout. Dùng UTC cho timestamp liên máy và monotonic clock để đo elapsed time trong cùng process.

Một timeline điều tra có thể gồm:

| Thời điểm | Tín hiệu người dùng | Ứng dụng | JVM |
|---|---|---|---|
| T0 | SLI bình thường | Throughput ổn định | Heap/GC ổn định |
| T1 | p99 bắt đầu tăng | Dependency latency tăng | Thread chờ network tăng |
| T2 | Timeout vượt ngưỡng | Retry attempts tăng | Thread pool active gần max |
| T3 | Success rate giảm | Queue depth tăng | CPU hoặc allocation tăng |
| T4 | Fault được gỡ | Dependency hồi phục | Thread bắt đầu giải phóng |
| T5 | SLI phục hồi | Retry và queue giảm | GC/heap trở về xu hướng ổn định |

Đây chỉ là một chuỗi minh họa. Sự cố thực tế có thể bắt đầu từ GC, lock contention, allocation spike hoặc native memory. Điều quan trọng là không giả định nguyên nhân trước khi so sánh bằng chứng.

Dùng trace ID để nối các hop của request, nhưng không dùng trace ID làm nhãn metric có cardinality cao. Dùng metric cho xu hướng và phân vị; log/trace cho từng request; dump/JFR cho trạng thái nội bộ tại cửa sổ đã chọn.

## 14. Quy trình điều tra theo mức độ xâm lấn

Không phải mọi sự cố đều cần chụp heap dump ngay. Nên tăng dần mức thu thập:

1. **Xác nhận tác động:** kiểm tra SLI, endpoint, tenant, region và thời điểm.
2. **Kiểm tra metric:** CPU, heap, GC, thread, pool, queue, RSS và dependency latency.
3. **Đọc application log và trace:** xác định route, lỗi, retry và hop chậm.
4. **Thu GC log/JFR:** nếu nghi ngờ allocation, GC, CPU hoặc lock contention.
5. **Thu thread dump:** nếu nghi ngờ thread pool cạn, deadlock hoặc blocked worker.
6. **Thu heap dump/NMT:** nếu có bằng chứng memory retention hoặc native memory tăng.
7. **Đối chiếu sau thay đổi:** xác nhận SLI và trạng thái JVM cùng phục hồi.

Giữ nguyên artifact trước khi restart nếu quy trình cho phép và dữ liệu có thể thu an toàn. Restart có thể giải phóng triệu chứng tạm thời nhưng cũng làm mất trạng thái cần để xác định nguyên nhân. Tuy nhiên, bảo vệ dịch vụ và dữ liệu luôn là ưu tiên; không trì hoãn hành động phục hồi khẩn cấp chỉ để lấy dump.

## 15. Phân tích một số mẫu sự cố phổ biến

### Mẫu A: GC pause trùng với p99 spike

Dấu hiệu:
- p99 tăng cùng thời điểm với pause dài.
- GC log ghi nhận pause hoặc chu kỳ collection bất thường.
- Heap occupancy trước GC cao hoặc allocation rate tăng.

Điều tra:
- Xem collector, loại collection và pause duration.
- So sánh heap before/after GC.
- Kiểm tra allocation profile bằng JFR.
- Tìm thay đổi workload, payload hoặc cache.
- Xác minh request timeout có trùng khoảng pause.

Không chỉ giảm heap hoặc đổi collector theo cảm tính. Cần xác định nguồn allocation/retention và mục tiêu latency.

### Mẫu B: CPU cao, latency tăng, GC không bất thường

Dấu hiệu:
- Process CPU cao.
- GC pause không tăng tương ứng.
- Throughput không tăng theo CPU.
- JFR CPU samples tập trung ở một số method.

Điều tra:
- Kiểm tra hot methods, serialization, regex, compression hoặc vòng lặp.
- So sánh CPU theo thread.
- Kiểm tra retry storm hoặc fan-out tăng.
- Xem CPU throttling ở container.
- Đối chiếu trace với code path tốn CPU.

### Mẫu C: CPU thấp nhưng request timeout

Dấu hiệu:
- CPU thấp hoặc bình thường.
- Thread pool active gần max.
- Nhiều thread WAITING/BLOCKED.
- Connection pool pending hoặc queue depth tăng.

Điều tra:
- Thread dump nhiều lần để tìm stack lặp.
- Đối chiếu dependency latency và query timeout.
- Kiểm tra lock owner, semaphore hoặc pool exhaustion.
- Xác minh cancellation có giải phóng tài nguyên.
- Đo thời gian queue wait riêng với processing time.

### Mẫu D: Heap used tăng qua nhiều chu kỳ GC

Dấu hiệu:
- Heap used sau GC tăng dần dưới workload tương đương.
- Old generation hoặc retained object tăng.
- GC frequency và pause có thể tăng theo thời gian.

Điều tra:
- So sánh histogram hoặc heap dump ở các thời điểm khác nhau.
- Xem dominator tree và paths to GC roots.
- Kiểm tra cache không giới hạn, listener, ThreadLocal, static map và classloader.
- Phân biệt dữ liệu cache hợp lệ tăng theo tải với object leak.
- Xác minh sau khi giới hạn/giải phóng object, xu hướng heap ổn định.

### Mẫu E: Container OOM dù heap chưa đầy

Dấu hiệu:
- Container restart với OOMKilled hoặc memory limit event.
- Heap metrics thấp hơn Xmx.
- RSS, direct buffer hoặc thread count tăng.

Điều tra:
- Đối chiếu cgroup memory và process RSS.
- Kiểm tra direct buffer pool, metaspace, thread stack và native allocation.
- Dùng NMT nếu đã bật.
- Kiểm tra memory-mapped file hoặc native library.
- Xem container limit có đủ headroom ngoài heap không.

## 16. Ví dụ phân tích sự cố qua một request nghiệp vụ

Giả sử API tạo đơn có SLO p99 dưới 800 ms và success rate theo giao dịch trên 99,9%. Trong một bài thử tải, p99 tăng lên 2,4 giây và success rate giảm. JVM health endpoint vẫn UP.

Bằng chứng thu được:
- Gateway trace cho thấy phần lớn thời gian nằm ở Order service chờ Inventory.
- Application log cho thấy Inventory client retry hai lần sau timeout.
- Metric cho thấy thread pool của Order gần hết worker và connection pool có request pending.
- Thread dump cho thấy nhiều worker đang chờ response từ Inventory client.
- GC log không có pause dài trùng cửa sổ sự cố.
- CPU không bão hòa.
- Inventory service cũng ghi nhận số attempt tăng và queue depth cao.

Kết luận có bằng chứng: request chậm chủ yếu do dependency và retry làm tăng số lời gọi, khiến worker của Order bị giữ. JVM còn sống nhưng khả năng phục vụ của ứng dụng suy giảm. Chỉ nhìn liveness sẽ bỏ lỡ tác động người dùng.

Sau khi điều chỉnh timeout/deadline và retry budget, chạy lại cùng workload:
- Attempt amplification giảm.
- Thread pool pending giảm.
- p99 và success rate trở lại SLO.
- Queue drain trong thời hạn.
- Trạng thái đơn hàng được đối chiếu, không có giao dịch trùng.

Ví dụ này cho thấy cần đối chiếu SLI, trace, log, thread dump và dependency metrics. Không phải mọi sự cố latency đều bắt nguồn từ GC hoặc heap.

## 17. Kiểm thử có kiểm soát để tái tạo sự cố JVM

Một kịch bản kiểm thử nên có giả thuyết cụ thể và một nguồn fault được kiểm soát. Ví dụ:

| Giả thuyết | Tác động thử | Bằng chứng JVM | Bằng chứng người dùng |
|---|---|---|---|
| Allocation spike làm tăng GC | Tạo workload tạo nhiều object | Allocation rate, GC pause, heap | p99, timeout, throughput |
| Thread pool bị giữ bởi dependency | Làm dependency chậm | Thread states, pool active/pending | Request latency và success rate |
| Lock contention gây nghẽn | Đồng bộ nhiều request trên lock test | Thread dump, JFR lock events | Queue wait và p99 |
| Memory retention tăng theo thời gian | Giữ object trong fixture có kiểm soát | Heap after GC, heap dump | SLI theo thời gian và OOM |
| Native memory tăng | Tăng direct buffer trong test fixture | RSS, buffer pool, NMT nếu bật | Restart, request failures |
| CPU saturation | Tạo workload CPU-bound có giới hạn | Process CPU, JFR samples | Throughput, latency, error rate |

Không tạo memory leak hoặc CPU saturation không giới hạn trên môi trường dùng chung. Đặt quota, thời lượng, ngưỡng dừng và cleanup trước khi chạy. Với dump có thể chứa dữ liệu nhạy cảm, chỉ lưu trong vùng được kiểm soát quyền truy cập.

## 18. Thu thập bằng chứng mà không làm sự cố nặng thêm

Các công cụ chẩn đoán có thể có overhead:
- Heap dump cần đọc heap và ghi file lớn, có thể gây pause hoặc I/O spike.
- Thread dump có thể gây ảnh hưởng nhỏ nhưng lặp quá dày làm tăng tải điều tra.
- JFR profile chi tiết có overhead khác nhau theo event settings.
- GC logging có thể tạo I/O và dung lượng đáng kể.
- Log debug ở mọi request có thể làm nghẽn log pipeline.

Trước khi thu:
1. Xác định câu hỏi cần trả lời.
2. Chọn artifact nhỏ nhất có thể giúp kiểm chứng giả thuyết.
3. Kiểm tra disk space và đường lưu trữ.
4. Ghi PID, instance, JDK version và timestamp.
5. Bảo đảm quyền attach và quyền truy cập file.
6. Theo dõi tác động của chính thao tác chẩn đoán.
7. Giới hạn thời gian và số lần chụp.
8. Lưu checksum hoặc metadata để chứng minh artifact không bị thay đổi.

Không lấy dump liên tục mà không có lý do. Với sự cố kéo dài, một số thread dump cách nhau hợp lý có thể hữu ích hơn nhiều heap dump lớn.

## 19. Bảo vệ dữ liệu trong log và dump

Thread dump, heap dump, JFR và application log có thể chứa:
- URL hoặc query parameter có token.
- Session identifier.
- Request payload và dữ liệu cá nhân.
- Email, số điện thoại hoặc thông tin khách hàng.
- Nội dung cache và object nghiệp vụ.
- SQL hoặc dữ liệu nhạy cảm trong stack context.

Hãy coi dump và recording là artifact nhạy cảm. Cần:
- Lưu ở nơi có access control.
- Mã hóa khi truyền và lưu nếu chính sách yêu cầu.
- Hạn chế người tải/xem.
- Không đính kèm nguyên file vào ticket công khai.
- Che hoặc loại bỏ dữ liệu nhạy cảm trước khi chia sẻ.
- Đặt thời hạn lưu và quy trình xóa.
- Ghi lại ai đã thu thập và truy cập artifact.

Không đưa heap dump vào repository hoặc CI artifact công khai. Chỉ lưu đường dẫn tham chiếu an toàn trong báo cáo.

## 20. Đối chiếu sau khi xử lý và xác nhận phục hồi

Một sự cố không được xem là đã xử lý chỉ vì JVM metrics trở lại bình thường. Cần xác nhận kết quả người dùng và nghiệp vụ đã phục hồi.

Sau khi thay đổi hoặc restart:
- Liveness và readiness đạt theo chính sách.
- Synthetic transaction hoàn tất.
- Success rate và latency trở lại SLO.
- Throughput phù hợp với workload.
- Thread pool, connection pool và queue không còn backlog bất thường.
- Heap after GC và RSS ổn định theo tải.
- GC pause và allocation rate trở lại baseline hợp lý.
- Không còn retry storm hoặc circuit breaker flapping.
- Giao dịch pending/unknown đã được đối soát.
- Không có duplicate hoặc dữ liệu mất.
- Artifact và timeline được lưu đủ để tái dựng.

Nếu JVM khỏe nhưng queue vẫn còn backlog, người dùng vẫn có thể chờ lâu. Nếu p99 trở lại bình thường nhưng một số giao dịch chưa rõ kết quả, incident chưa hoàn tất về mặt nghiệp vụ.

## 21. Báo cáo sự cố JVM có thể kiểm chứng

Một báo cáo tốt nên có:
1. Phạm vi ảnh hưởng: service, route, tenant, vùng và thời gian.
2. SLI/SLO trước, trong và sau sự cố.
3. Workload, version, JDK, collector và cấu hình JVM.
4. Timeline ứng dụng, dependency và JVM.
5. Metric heap, GC, CPU, thread, pool, RSS và queue.
6. Log/trace liên quan với request hoặc transaction reference.
7. Dump/JFR được thu, thời điểm và lý do.
8. Giả thuyết, bằng chứng ủng hộ và bằng chứng bác bỏ.
9. Thay đổi đã thực hiện và kết quả đo lại.
10. Trạng thái dữ liệu, giao dịch và recovery.
11. Giới hạn của phép đo hoặc telemetry gap.

Phân biệt rõ:
- **Observed fact:** điều đã được đo hoặc đọc từ artifact.
- **Hypothesis:** lời giải thích đang được kiểm tra.
- **Root cause:** nguyên nhân đã được xác nhận bằng bằng chứng đủ mạnh.
- **Contributing factor:** yếu tố làm sự cố nặng hơn.
- **Unknown:** phần chưa đủ dữ liệu để kết luận.

Không gọi GC là root cause nếu chỉ thấy GC tăng cùng latency. Không gọi heap leak nếu chỉ thấy heap committed cao. Không kết luận thread deadlock nếu chỉ thấy nhiều thread WAITING. Mỗi kết luận cần dẫn tới metric, log, trace hoặc dump cụ thể.

## 22. Checklist hoàn tất một lượt phân tích

- [ ] Đã xác định hành trình người dùng và SLI/SLO bị ảnh hưởng.
- [ ] Đã khoanh vùng service, instance, route, tenant và thời gian.
- [ ] Đã ghi JDK version, GC collector, JVM flags và container memory limit.
- [ ] Đã đối chiếu heap used/committed/max với RSS và native memory.
- [ ] Đã xem GC pause, allocation, promotion và safepoint theo timeline.
- [ ] Đã kiểm tra CPU, throttling, thread state và pool saturation.
- [ ] Đã nối application log/trace với request hoặc transaction liên quan.
- [ ] Đã thu thread dump/JFR/heap dump theo giả thuyết và đánh giá overhead.
- [ ] Đã phân biệt timeout phía caller với công việc còn chạy phía server.
- [ ] Đã kiểm tra dependency latency, retry, queue và circuit breaker.
- [ ] Đã bảo vệ dump/log như dữ liệu nhạy cảm.
- [ ] Đã xác minh thay đổi xử lý làm SLI/SLO phục hồi.
- [ ] Đã đối soát giao dịch và dữ liệu sau recovery.
- [ ] Báo cáo tách fact, hypothesis, root cause và unknown.

Sức khỏe JVM là một phần của độ tin cậy ứng dụng, nhưng không phải kết quả cuối cùng mà người dùng quan tâm. Metric cho thấy xu hướng, log và trace nối sự kiện với hành trình, còn dump và JFR giúp giải thích trạng thái nội bộ tại thời điểm sự cố. Khi các nguồn này được đối chiếu theo cùng dòng thời gian và được xác nhận bằng SLI/SLO cùng kết quả nghiệp vụ, nhóm có thể kết luận chính xác JVM đang ảnh hưởng tới người dùng ra sao và hệ thống đã phục hồi thực sự hay chưa.
