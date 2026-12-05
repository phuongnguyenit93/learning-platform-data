# Thread dump, heap dump, GC log và JFR theo loại triệu chứng

Khi ứng dụng Java chậm, tăng memory hoặc cạn tài nguyên, không có một artifact chẩn đoán nào trả lời được mọi câu hỏi. Thread dump cho biết thread đang chạy, chờ, block hoặc giữ monitor tại thời điểm chụp. Heap dump cho biết object nào còn reachable và vì sao chúng được giữ. GC log cho thấy allocation pressure, chu kỳ thu hồi, pause và thay đổi occupancy. JFR ghi lại timeline sự kiện như CPU samples, allocation, lock contention, GC, safepoint và I/O.

Chọn artifact theo triệu chứng giúp thu được bằng chứng có giá trị với mức ảnh hưởng phù hợp. CPU cao thường nên bắt đầu bằng JFR và các thread dump cách nhau vài giây; heap tăng liên tục cần GC log kết hợp heap dump; latency tăng nhưng CPU thấp cần thread dump và JFR để tìm I/O wait, lock hoặc pool wait; native memory tăng cần thêm cgroup, NMT và allocator metrics vì heap dump không mô tả toàn bộ native memory. Việc capture cũng tiêu thụ CPU, disk và có thể tạo pause, nên phải giới hạn thời lượng, dung lượng và quyền truy cập.

## 1. Mỗi artifact trả lời câu hỏi nào?

| Artifact | Quan sát chính | Câu hỏi phù hợp | Chi phí/rủi ro |
| --- | --- | --- | --- |
| Thread dump | Stack trace, thread state, monitor/lock, owner | Thread đang làm gì, chờ gì, có deadlock hoặc starvation không? | Thường nhẹ, nhưng output lớn nếu có rất nhiều thread |
| Heap dump | Object graph, GC roots, retained heap | Object nào đang giữ heap, đường tham chiếu nào ngăn GC? | Cao; có thể gây pause và tạo file rất lớn |
| GC log | Allocation, GC cycle, pause, heap occupancy | Vì sao GC chạy nhiều, pause dài hoặc live set tăng? | Thấp đến vừa khi bật logging phù hợp; tạo I/O |
| JFR recording | Timeline CPU, allocation, lock, GC, I/O và runtime events | Điều gì xảy ra trước và trong thời điểm chậm? | Thường thấp khi cấu hình hợp lý, nhưng không bằng không |
| NMT snapshot | Nhóm native memory do JVM theo dõi | Native memory JVM tăng ở category nào? | Có overhead; không bao phủ mọi native allocator |
| OS/cgroup snapshot | RSS, FD, socket, memory/cpu pressure | Process/container có cạn tài nguyên hệ điều hành không? | Thường thấp, tùy công cụ và tần suất |

Không nên bắt đầu bằng heap dump cho mọi sự cố. Heap dump rất hữu ích khi nghi ngờ object retention hoặc heap leak, nhưng không giải thích tốt CPU saturation, lock contention hay socket wait. Ngược lại, thread dump không cho biết object graph nào giữ hàng gigabyte heap.

## 2. Chọn artifact theo triệu chứng

Bảng dưới đây là thứ tự điều tra gợi ý. Có thể thu nhiều artifact nếu sự cố liên quan nhiều tài nguyên, nhưng hãy xác định câu hỏi trước mỗi lần capture.

| Triệu chứng | Artifact nên ưu tiên | Bằng chứng cần tìm |
| --- | --- | --- |
| CPU cao kéo dài | JFR, 2–3 thread dumps | Hot methods, execution samples, thread RUNNABLE lặp lại |
| CPU thấp nhưng latency cao | Thread dump, JFR | Socket/DB wait, monitor contention, park, executor/pool wait |
| Thread count tăng bất thường | Thread dump, JFR, OS process metrics | Thread creation, thread leak, blocked workers, native thread limit |
| Deadlock hoặc request treo | Thread dump lặp lại, Thread.print -l | Monitor owner/waiter, lock cycle, stack không tiến triển |
| Heap used tăng sau mỗi GC | GC log, JFR allocation, heap dump | Post-GC live set, dominator, retained heap, GC roots |
| OOM heap | GC log, heap dump nếu còn thời gian/disk | Allocation pressure, retained objects, object graph |
| GC pause dài | GC log, JFR | Pause phase, evacuation/compaction, safepoint, allocation burst |
| Direct/native memory tăng | JFR nếu hữu ích, NMT, BufferPoolMXBean, cgroup | Native categories, direct buffers, RSS và cgroup charge |
| FD/socket tăng | OS FD/socket snapshot, JFR I/O, thread dump | CLOSE_WAIT, socket churn, blocking read/write, handle leak |
| Executor queue tăng/rejection | Thread dump, JFR, executor metrics | Worker blocked, task duration, queue wait và rejection |
| Startup chậm | JFR, GC log, thread dump ngắn | Class loading, JIT, initialization, DNS/connect và lock |

## 3. Trước khi capture: xác định process và bối cảnh

Trước khi chạy công cụ, ghi lại:
- Service, Pod/container, node và process ID đúng trong PID namespace.
- JDK vendor/version và JVM flags đang chạy.
- Thời điểm UTC, uptime và thời điểm triệu chứng bắt đầu.
- CPU usage/quota, throttling, heap, RSS và cgroup memory.
- Thread count, FD count, socket states.
- Executor queue, connection pool active/pending và downstream latency.
- Traffic rate, error ratio, request p95/p99 và deploy/config change gần nhất.

### 3.1. Chạy công cụ đúng nơi và đúng quyền

Các công cụ như jcmd, jstack và jmap cần nhìn thấy đúng JVM process. Trong container:
- Chạy trong đúng container hoặc PID namespace.
- Dùng user có quyền attach phù hợp, thường là cùng effective user với JVM.
- Dùng JDK tools tương thích với JVM đang chạy.
- Kiểm tra image có công cụ chẩn đoán hay chỉ có JRE/runtime tối giản.
- Không lấy PID trên host rồi áp dụng nhầm trong container namespace.

Có thể liệt kê JVM mà jcmd nhìn thấy:

~~~bash
jcmd -l
~~~

Xác minh version/flags của process:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.flags
~~~

Nếu attach không hoạt động, kiểm tra user, namespace, mount, permissions, JVM attach support và runtime restrictions. Không tự động restart process chỉ vì jcmd không attach được; giữ lại OS/cgroup metrics và chọn phương án thu thập phù hợp.

### 3.2. Kiểm tra disk và quyền truy cập

Heap dump và JFR recording có thể chứa dữ liệu nhạy cảm hoặc file lớn. Trước khi ghi:
- Kiểm tra dung lượng trống và quota của filesystem.
- Chọn volume có đủ chỗ, không mặc định /tmp đủ lớn.
- Đặt quyền file hạn chế.
- Dùng tên file có service, timestamp và incident ID nhưng không chứa PII.
- Xác định nơi lưu, người được truy cập và thời hạn xóa.
- Không upload dump lên dịch vụ bên ngoài nếu chưa có phê duyệt bảo mật.

### 3.3. Ghi timestamp nhất quán

Ghi timestamp UTC cho mọi lần capture và đồng bộ clock giữa host, container, collector và backend. JFR/GC log có thể dùng uptime tương đối; giữ mapping giữa wall clock và JVM uptime để ghép với metrics, logs và traces.

## 4. Thread dump: chụp trạng thái thread

Thread dump là snapshot của stack trace và trạng thái thread tại một thời điểm. Nó hữu ích để tìm:
- Thread đang tiêu tốn CPU.
- Thread block trên monitor.
- Thread chờ lock hoặc condition.
- Thread chờ socket, database hoặc executor.
- Deadlock.
- Pool starvation.
- Nhiều thread cùng mắc ở một call site.

### 4.1. Thu thập bằng jcmd

Lệnh thường dùng trên HotSpot/OpenJDK:

~~~bash
jcmd <pid> Thread.print -l
~~~

Tùy JDK, output có thể gồm stack trace, trạng thái thread, monitor/ownable synchronizer và thông tin lock. Kiểm tra help của đúng runtime nếu cần option bổ sung:

~~~bash
jcmd <pid> help Thread.print
~~~

Có thể dùng jstack:

~~~bash
jstack -l <pid>
~~~

jcmd thường là lựa chọn thuận tiện cho chẩn đoán JVM đang chạy. jstack vẫn hữu ích khi môi trường có sẵn công cụ đó.

### 4.2. SIGQUIT trên Linux

Với HotSpot, gửi SIGQUIT (thường qua kill -3) yêu cầu JVM ghi thread dump vào standard output/error hoặc log theo cấu hình runtime:

~~~bash
kill -3 <pid>
~~~

Đây không phải SIGKILL và không có nghĩa là dừng process. Tuy nhiên, cần biết output đi đâu trong container/logging setup để không làm mất dump. Không dùng kill -9 để cố lấy thread dump; SIGKILL kết thúc process mà không cho JVM xử lý yêu cầu.

### 4.3. Chụp nhiều lần để thấy tiến triển

Một thread dump đơn lẻ chỉ cho biết snapshot. Chụp 2–3 lần cách nhau khoảng 5–10 giây có thể giúp phân biệt:
- Thread đang tiến triển qua các stack frame.
- Thread lặp lại cùng stack và có thể đang stuck.
- Nhiều worker cùng block tại một dependency.
- Một lock owner giữ monitor trong thời gian dài.
- CPU hot loop lặp lại cùng call path.

Khoảng cách này là gợi ý, không phải quy tắc cứng. Với sự cố rất nhanh hoặc hệ thống nhiều thread, điều chỉnh thời gian và kích thước output.

### 4.4. Đọc thread state đúng cách

| State | Ý nghĩa tổng quát | Điều cần kiểm tra |
| --- | --- | --- |
| RUNNABLE | Thread có thể đang chạy hoặc sẵn sàng chạy; có thể ở native code | Stack lặp lại, CPU samples, native/socket call |
| BLOCKED | Đang chờ monitor lock | Lock owner, thời gian giữ lock, synchronized region |
| WAITING | Đang chờ vô thời hạn một điều kiện | Future, condition, join, park và tín hiệu đánh thức |
| TIMED_WAITING | Đang chờ có timeout | Sleep, timed wait, socket/client timeout |
| NEW/TERMINATED | Chưa chạy hoặc đã kết thúc | Lifecycle và thread churn |

RUNNABLE không đồng nghĩa chắc chắn đang tiêu thụ CPU. Thread có thể đang ở native I/O hoặc runtime call. Dùng JFR CPU samples, OS thread CPU và stack để xác định CPU consumer thực sự.

### 4.5. Tìm deadlock

Trong dump, tìm:
- Thread đang BLOCKED chờ monitor.
- Thread khác đang giữ monitor đó.
- Chuỗi lock owner/waiter tạo vòng lặp.
- Phần cuối dump có thông báo Java-level deadlock nếu JVM phát hiện được.

Thread.print -l giúp hiển thị thông tin lock chi tiết hơn trong nhiều trường hợp. Tuy vậy, không phải mọi deadlock nghiệp vụ hoặc vòng chờ qua resource bên ngoài đều được JVM phát hiện là Java monitor deadlock.

### 4.6. Tìm thread starvation

Dấu hiệu:
- Nhiều worker cùng chờ cùng một pool, lock hoặc downstream.
- Executor active workers đạt max, queue age tăng.
- Task ngắn không có worker dù CPU không cao.
- Một số thread giữ lock trong khi nhiều thread khác BLOCKED.
- Thread dump lặp lại không cho thấy tiến triển.

Ghép dump với executor queue, connection pool pending và trace. Thread dump chỉ cho biết worker đang ở đâu; metrics cho biết số lượng waiter và thời gian chờ.

### 4.7. Virtual threads

Ứng dụng dùng virtual threads có thể có số lượng thread logic rất lớn. Cách hiển thị và lệnh dump virtual thread thay đổi theo JDK. Một số JDK có lệnh chuyên biệt để dump virtual threads ra file; hãy kiểm tra jcmd help của đúng phiên bản thay vì giả định Thread.print luôn liệt kê đầy đủ mọi virtual thread.

Khi điều tra virtual-thread workload, cần phân biệt:
- Virtual thread đang runnable/parked.
- Carrier platform thread.
- Operation đang block ở native/monitor.
- Pinning hoặc contention khiến carrier không được giải phóng như kỳ vọng.

Kết hợp JFR events, thread dump phù hợp phiên bản và metrics của executor/connection pool.

## 5. Heap dump: tìm object đang giữ memory

Heap dump là snapshot object graph tại thời điểm capture. Nó giúp trả lời:
- Class nào chiếm nhiều heap?
- Object nào giữ nhiều object khác?
- Vì sao object không được GC?
- Cache, ThreadLocal hoặc listener nào giữ reference?
- Có classloader leak không?
- Heap tăng do retained data hay do allocation churn?

### 5.1. Thu thập bằng jcmd

Lệnh thường dùng:

~~~bash
jcmd <pid> GC.heap_dump /secure-dumps/service-heap-2026-12-05.hprof
~~~

Tùy JDK, lệnh có thể hỗ trợ option như all, gzip hoặc overwrite. Xem help của runtime:

~~~bash
jcmd <pid> help GC.heap_dump
~~~

Heap dump có impact cao. Với HotSpot, GC.heap_dump thường yêu cầu Full GC trừ khi dùng option -all; -all bao gồm cả object unreachable và thay đổi hành vi thu thập. Full GC có thể tạo pause lớn, làm thay đổi trạng thái heap và ảnh hưởng latency. Đọc help của đúng JDK để xác nhận option, cú pháp và tác động trước khi capture.

Ví dụ yêu cầu dump gồm cả object unreachable:

~~~bash
jcmd <pid> GC.heap_dump -all /secure-dumps/service-heap-all.hprof
~~~

Chỉ dùng -all khi câu hỏi điều tra cần cả object không còn reachable; dump lớn hơn và phân tích khác với live-object dump.

### 5.2. Heap dump cần dung lượng lớn

File dump có thể rất lớn, thường cùng bậc với heap đang sử dụng hoặc hơn tùy nội dung và định dạng. Đảm bảo filesystem đủ chỗ và không đặt file trên volume đang gần đầy. Nếu container memory/disk đang sát giới hạn, việc dump có thể làm tình hình xấu hơn.

### 5.3. Heap dump chứa dữ liệu nhạy cảm

Object graph có thể chứa:
- Access token, session và credential.
- Request/response body.
- Email, số điện thoại hoặc thông tin người dùng.
- SQL parameter và cache data.
- Private key hoặc dữ liệu nghiệp vụ.

Giới hạn quyền đọc, mã hóa khi lưu/chuyển, không đính kèm vào ticket công khai và xóa theo retention policy. Heap dump không phải artifact vô hại.

### 5.4. Phân tích dominator tree và retained heap

Các khái niệm quan trọng:
- Shallow size: kích thước bản thân object.
- Retained heap: lượng memory có thể được giải phóng nếu object/dominator đó không còn reachable.
- Dominator: object nằm trên mọi đường đi từ GC roots tới một object khác theo quan hệ dominator.
- GC roots: các điểm bắt đầu giữ object, như static references, live threads, JNI references và một số runtime roots.

Dominator tree giúp tìm object giữ nhiều memory gián tiếp. Object có shallow size nhỏ vẫn có thể giữ hàng trăm MB nếu nó trỏ tới một collection lớn.

### 5.5. Tìm đường tham chiếu đến GC root

Khi tìm object đáng ngờ:
1. Chọn class hoặc instance có retained heap lớn.
2. Xem dominator tree.
3. Mở path to GC roots.
4. Xác định owner logic: cache, static field, ThreadLocal, listener, queue, session hay request context.
5. Kiểm tra lifecycle và eviction/cleanup.
6. So sánh với heap dump khác nếu cần xác nhận growth theo thời gian.

Không kết luận leak chỉ vì một collection lớn. Cache có thể đang giữ dữ liệu hợp lệ; cần xem growth, eviction policy, capacity và business ownership.

### 5.6. Leak hay allocation churn?

Heap dump là snapshot, nên một dump không luôn phân biệt được leak với allocation churn:
- Leak: object không còn giá trị nhưng vẫn reachable; retained heap tăng theo thời gian.
- Churn: object được tạo nhanh rồi được GC; allocation rate cao nhưng live set sau GC ổn định.
- Cache growth hợp lệ: retained set tăng đến capacity rồi ổn định.
- Request backlog: object còn hợp lệ nhưng bị giữ vì queue/downstream chậm.

Ghép heap dump với GC log và JFR allocation events để phân biệt.

## 6. GC log: đọc nhịp cấp phát và thu hồi

GC log cho biết collector làm gì, mất bao lâu và heap thay đổi thế nào. Nó là nguồn quan trọng khi latency tăng cùng GC pause hoặc heap pressure.

### 6.1. Bật unified logging trên JDK 9+

Ví dụ cấu hình log có rotation:

~~~text
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Cú pháp và tag có thể khác theo JDK build; xác minh bằng tài liệu/runtime help của đúng phiên bản. Dùng rotation để tránh log chiếm đầy disk.

GC log cần được bật trước thời điểm sự cố để lưu lại lịch sử collection. Nếu JVM chưa bật log và không có nguồn telemetry tương đương, không thể tái tạo đầy đủ các chu kỳ GC đã xảy ra trước đó chỉ bằng cách bật logging sau sự cố.

### 6.2. JDK 8

Một số flag thường gặp:

~~~text
-XX:+PrintGCDetails
-XX:+PrintGCDateStamps
-Xloggc:/var/log/app/gc.log
-XX:+UseGCLogFileRotation
-XX:NumberOfGCLogFiles=5
-XX:GCLogFileSize=20M
~~~

JDK 8 vendor/update có khác biệt; kiểm tra option thực tế trước khi triển khai.

### 6.3. Những thông tin cần đọc

- GC type và cause.
- Heap before/after collection.
- Young/old generation occupancy.
- Pause duration.
- Concurrent phase duration.
- Allocation failure.
- Promotion/evacuation behavior.
- Full GC frequency.
- Safepoint time.
- Humongous allocation hoặc evacuation failure nếu collector có khái niệm đó.

Tên phase và ý nghĩa chi tiết phụ thuộc collector. Không áp dụng cách đọc G1 cho ZGC, Shenandoah hoặc Parallel GC mà không hiểu semantics.

### 6.4. Utilization, saturation và errors của GC

| Chiều | Dấu hiệu |
| --- | --- |
| Utilization | Heap used/committed/max, old-gen occupancy |
| Saturation | Allocation rate cao, GC liên tục, pause tăng, concurrent cycle kéo dài |
| Errors | OOME, evacuation failure, allocation failure, GC overhead limit |

### 6.5. Post-GC live set quan trọng hơn một điểm heap used

Heap used có thể tăng trong chu kỳ allocation rồi giảm sau GC. Nếu post-GC occupancy tăng dần qua nhiều chu kỳ dưới tải tương đương, đó là dấu hiệu cần điều tra retained data hoặc cache growth.

Không dùng một ngưỡng heap used đơn lẻ để kết luận leak. So sánh cùng workload, cùng collector và cùng giai đoạn warmup.

### 6.6. Pause dài và safepoint

GC pause không phải nguồn duy nhất gây stop-the-world. Safepoint có thể xuất hiện cho nhiều thao tác JVM. GC log/safepoint log và JFR giúp phân biệt:
- Thời gian vào safepoint.
- Thời gian ở trong safepoint.
- GC work.
- Thread bị chậm khi đạt safepoint.

Nếu pause dài nhưng GC work ngắn, điều tra safepoint entry/coordination và thread behavior.

## 7. JFR: timeline để nối CPU, allocation, lock và I/O

Java Flight Recorder (JFR) ghi lại event theo thời gian trong JVM. Nó đặc biệt hữu ích khi cần biết điều gì xảy ra trong một cửa sổ có latency spike hoặc resource pressure.

### 7.1. Bắt đầu recording có thời hạn

Ví dụ profile recording 60 giây:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=60s filename=/secure-dumps/incident.jfr
~~~

Tên settings, event set và option phụ thuộc JDK. Profile thường ghi nhiều event hơn default và có thể tăng overhead; chọn thời lượng ngắn, bắt đầu từ setting phù hợp rồi tăng chi tiết khi cần.

Có thể dừng hoặc dump recording theo tên:

~~~bash
jcmd <pid> JFR.stop name=incident
~~~

Nếu recording vẫn đang chạy và cần snapshot:

~~~bash
jcmd <pid> JFR.dump name=incident filename=/secure-dumps/incident-partial.jfr
~~~

Kiểm tra help trên runtime:

~~~bash
jcmd <pid> help JFR.start
jcmd <pid> help JFR.dump
~~~

### 7.2. Các nhóm event hữu ích

Tùy JDK và recording settings, JFR có thể cung cấp:
- CPU execution samples và thread scheduling.
- Method profiling.
- Object allocation samples và allocation outside TLAB.
- Garbage collection và heap summary.
- Safepoint và runtime events.
- Java monitor enter/wait và thread park.
- Thread start/end.
- Socket read/write.
- File read/write.
- Exception events.
- Class loading và compilation.

Không phải mọi event đều bật trong mọi template. Kiểm tra event configuration và threshold trước khi kết luận không có sự kiện.

### 7.3. CPU profiling

JFR execution samples giúp xác định call path chiếm CPU. Xem:
- Top methods theo sample count.
- Call tree và stack trace.
- CPU hot path theo thread.
- Allocation trong hot path.
- Có nhiều thread cùng chạy một đoạn code không.

Execution sampling là mẫu thống kê, không phải trace từng instruction. Một method không xuất hiện trong sample không chứng minh nó không chạy.

### 7.4. Allocation profiling

Allocation events giúp tìm nơi tạo object:
- Class nào được allocate nhiều.
- Call site nào tạo allocation.
- Allocation rate tăng vào thời điểm nào.
- Có object lớn hoặc allocation outside TLAB đáng chú ý không.

JFR allocation thường là sampling hoặc event theo cấu hình, không nhất thiết ghi từng allocation. Dùng để tìm hotspot; dùng heap dump để tìm object còn sống và path tới GC roots.

### 7.5. Lock contention và thread park

JFR có thể ghi monitor contention, thread park và wait events tùy settings. Đối chiếu:
- Thread nào chờ.
- Lock owner hoặc stack liên quan.
- Duration và tần suất.
- Có trùng thời gian request latency spike không.
- Có phải contention thật hay wait hợp lệ trên queue/semaphore.

### 7.6. Socket và file I/O

JFR có thể ghi socket/file read-write event với duration và bytes tùy JDK/settings. Dùng để nhận diện:
- Một dependency có I/O latency cao.
- File read/write kéo dài.
- Nhiều lần connect hoặc socket churn.
- Thread chờ I/O trong thời gian dài.

JFR không thay thế packet capture, network metrics hoặc OS socket inspection. Event có thể bị threshold/filter nên cần xem cấu hình.

### 7.7. Đọc recording

Có thể xem file bằng Java Mission Control (JMC) hoặc công cụ JFR CLI đi kèm JDK:

~~~bash
jfr summary /secure-dumps/incident.jfr
jfr print --events jdk.ExecutionSample,jdk.GarbageCollection /secure-dumps/incident.jfr
~~~

Event name và cú pháp có thể thay đổi theo JDK; dùng jfr help và danh sách event của recording. JMC hỗ trợ xem timeline, flame graph/call tree và event details thuận tiện hơn cho phân tích tương tác.

## 8. Quy trình điều tra theo từng triệu chứng

### 8.1. CPU cao, throughput thấp

1. Xác nhận CPU usage theo cgroup quota, throttling và run queue.
2. Capture JFR profile ngắn trong lúc triệu chứng đang xảy ra.
3. Chụp 2–3 thread dump cách nhau vài giây.
4. Xem execution samples và top stack.
5. Phân biệt busy loop, serialization/compression, lock contention và GC CPU.
6. Nếu GC chiếm CPU, đọc GC log cùng thời điểm.
7. So sánh với request rate, task count và deployment/config change.

Không heap dump ngay nếu chưa có bằng chứng heap retention. Heap dump có thể gây pause và không chỉ ra CPU hot path.

### 8.2. Latency cao nhưng CPU thấp

1. Kiểm tra executor queue wait và worker state.
2. Capture thread dump lặp lại.
3. Xem nhiều thread có cùng chờ socket, connection pool, monitor, semaphore hoặc Future không.
4. Capture JFR với thread park/monitor/socket events phù hợp.
5. Đối chiếu connection pool pending, acquire latency và downstream latency.
6. Kiểm tra timeout/cancellation có thực sự dừng operation cũ không.

CPU thấp cùng nhiều thread WAITING có thể là I/O wait hoặc pool starvation, không phải thiếu CPU.

### 8.3. Thread count tăng hoặc native thread failure

1. Ghi live thread count và OS PID/thread limit.
2. Chụp thread dump và nhóm theo thread name/prefix.
3. Xem stack của thread cùng nhóm và trạng thái.
4. Dùng JFR thread start/end events nếu recording có.
5. Kiểm tra executor có tạo thread không giới hạn hoặc task bị giữ lâu không.
6. Kiểm tra platform thread stack size, container PID limit và native memory.
7. Đối chiếu lỗi unable to create native thread với cgroup memory và OS limits.

Một thread dump chỉ cho biết thread hiện tồn tại; cần thread-start timeline hoặc snapshot lặp lại để tìm tốc độ tạo thread.

### 8.4. Deadlock hoặc lock contention

1. Capture Thread.print -l.
2. Chụp thêm dump sau một khoảng ngắn để xác nhận trạng thái không đổi.
3. Tìm lock owner/waiter và chu trình monitor.
4. Dùng JFR monitor contention/park events để xác định duration và tần suất.
5. Xác định lock scope, code path và thứ tự acquire.
6. Kiểm tra có giữ connection/file/permit trong lúc chờ lock không.

JVM có thể phát hiện một số Java-level deadlock nhưng không phát hiện mọi vòng chờ qua database, distributed lock hoặc callback chain.

### 8.5. Heap tăng, nghi memory leak

1. Bật/đọc GC log để xác định post-GC live set.
2. Dùng JFR allocation để tìm allocation hotspot.
3. Xác định heap headroom và disk trước khi dump.
4. Capture heap dump ở thời điểm đại diện nếu mức rủi ro cho phép.
5. Phân tích dominator tree và retained heap.
6. Mở path to GC roots cho object giữ memory.
7. Kiểm tra cache capacity, ThreadLocal, static reference, listener, queue và classloader.
8. Nếu có thể, so sánh hai dump ở các thời điểm khác nhau với tải tương đương.

Nếu heap tăng do queue backlog hợp lệ, cần điều tra saturation/backpressure; không chỉ sửa object graph.

### 8.6. GC pause hoặc Full GC tăng

1. Lấy GC log quanh thời điểm p99 latency tăng.
2. Xác định collector, cause và phase.
3. So sánh pause duration, concurrent cycle, allocation và post-GC occupancy.
4. Dùng JFR để đối chiếu safepoint, allocation và thread activity.
5. Kiểm tra heap sizing, object lifetime, large allocation và promotion.
6. Xác định Full GC do explicit GC, metadata pressure, allocation failure hay collector behavior.

Không đổi collector hoặc tăng Xmx chỉ từ một dòng log. Cần hiểu nguyên nhân và ngân sách container/native memory.

### 8.7. Heap ổn định nhưng container memory tăng

Heap dump có thể không giúp nhiều. Điều tra:
- BufferPoolMXBean direct/mapped.
- Netty allocator metrics.
- Native Memory Tracking.
- Thread count và stack.
- Process RSS.
- Cgroup memory.current/stat/events.
- mmap/page cache và process phụ.
- JNI/native library ownership.

NMT không bao phủ mọi native allocation; so sánh các category JVM với RSS/cgroup để tìm phần chênh lệch.

### 8.8. FD/socket tăng

1. Chụp open FD count và process limits.
2. Phân loại FD theo socket, file, pipe và loại khác.
3. Kiểm tra socket states như CLOSE_WAIT, TIME_WAIT và ESTABLISHED.
4. Dùng thread dump để tìm worker block trên socket/file I/O.
5. Dùng JFR socket/file events nếu có.
6. Kiểm tra client/stream/channel close và connection pool lifecycle.
7. So sánh FD count qua nhiều thời điểm.

JFR có thể cho biết I/O event nhưng không phải công cụ đầy đủ để liệt kê mọi FD đang mở. Dùng OS tools như /proc/<pid>/fd, lsof hoặc ss tùy quyền và namespace.

## 9. Kết hợp artifact trên một timeline

Mỗi artifact là một góc nhìn:
- Thread dump: trạng thái thread tại thời điểm T.
- Heap dump: object graph tại thời điểm T.
- GC log: chuỗi collection và pause qua thời gian.
- JFR: event timeline trong khoảng ghi.
- Metrics: xu hướng liên tục ở process/container/service.
- Trace/log: tác động lên logical request và dependency.

Một quy trình đối chiếu:
1. Đánh dấu thời điểm symptom bắt đầu và kết thúc.
2. Ghi timezone/UTC và JVM uptime.
3. Đặt thread dump/JFR/GC log lên cùng timeline.
4. So sánh với CPU, heap, cgroup, pool và queue metrics.
5. Tìm sự kiện xuất hiện trước latency/error spike.
6. Phân biệt cause, consequence và symptom.
7. Kiểm tra giả thuyết bằng một lần capture có mục tiêu hoặc reproduction.

Ví dụ: p99 tăng đúng lúc GC pause có thể cho thấy pause ảnh hưởng request; nhưng nếu queue age đã tăng trước GC, backlog có thể là nguyên nhân làm heap pressure tăng. Thứ tự thời gian giúp tránh nhầm nguyên nhân với hệ quả.

## 10. Mức ảnh hưởng và thứ tự ưu tiên capture

| Capture | Mức ảnh hưởng thường gặp | Lưu ý |
| --- | --- | --- |
| Thread dump | Thấp đến vừa | Output lớn nếu nhiều thread; chụp lặp lại có chủ đích |
| JFR default/profile ngắn | Thấp đến vừa | Overhead phụ thuộc events/settings và workload |
| GC log đã bật sẵn | Thấp | Có I/O; cần rotation và disk budget |
| NMT summary | Có overhead tùy mode | Phải bật từ startup để có dữ liệu đầy đủ; không bao phủ mọi native allocator |
| Heap dump | Cao | Có thể pause/full GC, file lớn, dữ liệu nhạy cảm |
| Class histogram | Thay đổi theo lệnh/JDK | Một số mode có thể gây Full GC; đọc help và đánh giá impact |

Ưu tiên metric/trace hiện có, thread dump và JFR ngắn trước khi dùng heap dump nếu chưa có bằng chứng heap retention. Khi cần heap dump, chọn thời điểm và môi trường phù hợp, bảo đảm disk và quyền truy cập.

## 11. NMT và các nguồn bổ sung cho native memory

Native Memory Tracking có thể được bật khi JVM khởi động:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Hoặc mức detail cao hơn nếu cần và chấp nhận overhead phù hợp. Sau đó dùng:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

NMT giúp phân loại memory do JVM theo dõi như Thread, Class, Code, GC, Compiler, Internal và Other. Nó không phải allocator profiler toàn diện và không nhất thiết nhìn thấy malloc của mọi thư viện JNI.

Kết hợp:
- BufferPoolMXBean cho direct/mapped buffers.
- Netty allocator metrics nếu dùng Netty.
- Process RSS và /proc.
- Cgroup memory.current, memory.stat và memory.events.
- OS process/thread/FD limits.
- Library-specific metrics.

## 12. An toàn dữ liệu và vận hành khi lưu artifact

Thread dump, heap dump và JFR có thể chứa thông tin nội bộ:
- Class names, package names và đường dẫn.
- SQL statement hoặc endpoint.
- Request context, token và object payload.
- Socket peer, file path hoặc user data.
- Stack trace và dữ liệu runtime nhạy cảm.

Áp dụng:
- Thư mục lưu có quyền hạn chế.
- Mã hóa khi lưu/chuyển nếu policy yêu cầu.
- Không đính kèm dump vào ticket/chat công khai.
- Không ghi credential vào tên file hoặc command history.
- Ghi người capture, thời gian, process và incident ID.
- Giới hạn retention và xóa an toàn sau điều tra.
- Chỉ chia sẻ phần đã lọc cần thiết.

### 12.1. Không để chẩn đoán gây thêm sự cố

Trước capture:
- Kiểm tra disk và container ephemeral storage.
- Tránh heap dump khi process đang sát memory limit nếu rủi ro không chấp nhận được.
- Giới hạn JFR duration và recording count.
- Không chạy nhiều heap dump đồng thời.
- Không chụp thread dump liên tục với tần suất quá dày.
- Không chạy profiler nặng trên toàn fleet khi một canary có thể trả lời câu hỏi.
- Theo dõi CPU, pause và disk trong lúc capture.

## 13. Ví dụ runbook ngắn

### 13.1. Request p99 tăng, CPU 95%

- Kiểm tra CPU quota/throttling và request rate.
- Start JFR profile ngắn.
- Chụp 3 thread dumps cách nhau vài giây.
- Xem hot method, GC activity và lock contention.
- Nếu GC chiếm nhiều CPU, mở GC log đúng cửa sổ.
- Giảm batch/concurrency nếu đang tranh CPU.
- Không tăng worker hoặc heap một cách mù quáng.

### 13.2. Heap sau GC tăng liên tục

- Xác nhận post-GC live set tăng dưới tải tương đương.
- Xem GC log và JFR allocation.
- Kiểm tra disk/headroom.
- Capture một heap dump đại diện.
- Phân tích dominator và GC roots.
- Xác định owner giữ object và lifecycle cleanup.
- Theo dõi sau fix bằng cùng workload và metrics.

### 13.3. Container OOMKilled nhưng heap còn thấp

- Kiểm tra cgroup memory events/stat và RSS.
- Lấy NMT summary nếu đã bật.
- Xem direct/mapped buffer pools.
- Kiểm tra thread count/stack và native libraries.
- Xem process phụ, mmap và page cache.
- Không dùng heap dump làm bằng chứng duy nhất.

### 13.4. Connection pool pending và thread WAITING tăng

- Kiểm tra pool active/max, pending và acquire latency.
- Chụp thread dump.
- Tìm stack đang chờ acquire hoặc giữ connection lâu.
- Dùng JFR/trace để đo query/HTTP/response body duration.
- Kiểm tra retry/backoff có giữ lease không.
- Xác minh cancellation và close lifecycle.
- Giảm admission/concurrency nếu dependency đang bão hòa.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Heap dump cho mọi sự cố | Pause và disk cost lớn, ít giá trị với CPU/I/O issue | Chọn artifact theo symptom |
| Dùng một thread dump để kết luận stuck | Không biết thread có tiến triển không | Chụp nhiều snapshot và đối chiếu JFR |
| Coi RUNNABLE là chắc chắn dùng CPU | Chẩn đoán sai native/I/O wait | Xem stack, JFR CPU sample và OS thread CPU |
| Coi WAITING là lỗi | False positive với wait hợp lệ | Xem owner, timeout và progress |
| Heap dump được coi là toàn bộ process memory | Bỏ sót native/direct/cgroup memory | Kết hợp NMT, RSS và cgroup |
| Heap used cao trước GC bị coi là leak | Chẩn đoán sai allocation burst | So sánh post-GC live set |
| GC pause bị coi là nguyên nhân duy nhất | Bỏ qua queue backlog hoặc safepoint khác | Ghép timeline GC/JFR/metrics |
| JFR profile chạy quá lâu | Overhead và file lớn | Recording ngắn, settings phù hợp |
| Không kiểm tra disk trước heap dump | Filesystem/container storage đầy | Kiểm tra capacity và rotation |
| Dump không được bảo vệ | Lộ token, payload và PII | Access control, encryption, retention |
| Dùng PID host trong container | Attach nhầm hoặc không tìm thấy JVM | Xác minh PID namespace và user |
| Không ghép timestamp | Không xác định được thứ tự nguyên nhân | Dùng UTC/uptime và clock sync |
| NMT được coi là thấy mọi native allocation | Bỏ sót JNI/native library allocator | Kết hợp RSS và allocator metrics |

## 15. Checklist chọn và capture artifact

- [ ] Ghi rõ triệu chứng và câu hỏi cần trả lời trước khi capture.
- [ ] Xác định đúng PID, container, JDK version và user.
- [ ] Ghi timestamp UTC, uptime, CPU/memory/queue/pool metrics.
- [ ] Kiểm tra disk, quota, permissions và nơi lưu.
- [ ] Thread dump được chụp lặp lại khi cần xác định tiến triển.
- [ ] Deadlock dùng dump có lock information.
- [ ] Heap dump chỉ dùng khi cần object graph/retained heap.
- [ ] Hiểu impact Full GC/pause và option của đúng JDK.
- [ ] GC log có rotation và timestamp.
- [ ] JFR có duration, settings và output path giới hạn.
- [ ] NMT đã được bật phù hợp từ startup nếu cần native analysis.
- [ ] Artifact được ghép với metrics, trace và logs trên cùng timeline.
- [ ] Phân biệt snapshot, event timeline và continuous metrics.
- [ ] Dump được bảo vệ, mã hóa/chia sẻ theo policy và xóa đúng hạn.
- [ ] Xác minh sự cố sau thay đổi bằng cùng loại metrics/artifact.

Chọn công cụ theo triệu chứng giúp giảm thời gian điều tra và tránh tạo thêm tải trong lúc service đang suy giảm. Thread dump cho biết thread đang ở đâu; heap dump cho biết object nào đang được giữ; GC log cho biết collector đang phải làm gì; JFR cho biết các sự kiện diễn ra theo thời gian. Khi ghép chúng với metrics JVM/container, queue, pool, trace và timestamp thống nhất, đội vận hành có thể phân biệt CPU saturation, blocking, memory retention, GC pressure và native resource exhaustion bằng bằng chứng cụ thể.
