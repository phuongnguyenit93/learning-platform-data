# Đánh giá GC, heap, metaspace và native memory cho ứng dụng Java trên Alibaba Cloud

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Vẽ được bản đồ bộ nhớ của một tiến trình **HotSpot JVM**: Java heap, metaspace, compressed class space, code cache, direct/mapped buffers, thread stacks, JVM internal/GC structures và bộ nhớ thư viện native.
2. Phân biệt đúng **used, committed, reserved, max, RSS/RES, cgroup memory.current và container memory working set**; không cộng chúng thành một tổng không có ý nghĩa.
3. Đọc dấu hiệu **young/mixed/full GC, allocation rate, promotion, old-gen sau GC, pause time, throughput và CPU overhead**, kể cả sự khác biệt về cách quan sát của G1 và ZGC.
4. Chọn GC phù hợp cho ứng dụng Spring Boot trên **Alibaba Cloud ECS, ACK hoặc SAE**, dựa trên JDK thực tế, heap size, p95/p99 latency, CPU và chi phí thay vì một “bộ cờ tốt nhất” chung.
5. Chẩn đoán **java.lang.OutOfMemoryError: Java heap space**, **Metaspace**, **Direct buffer memory**, **unable to create native thread** và **ACK OOMKilled** là các tình huống có cơ chế khác nhau.
6. Sử dụng có kiểm soát **jcmd, JFR, GC unified logging, heap histogram/dump, MemoryMXBean, BufferPoolMXBean và Native Memory Tracking (NMT)**.
7. Biết giới hạn của NMT, heap dump và ARMS: thư viện JNI/native allocator, memory-mapped pages, file cache và thread stack không hiển thị đầy đủ trên các bảng JVM non-heap thông thường.
8. Lập **memory budget** an toàn giữa heap, off-heap, metaspace, stacks, code cache, agent, GC structures và các tiến trình phụ dưới memory limit của Pod/cgroup.
9. Kết nối dữ liệu **ARMS JVM Monitoring, Managed Service for Prometheus, SLS, CloudMonitor và sự kiện ACK**, tránh nhầm một biểu đồ heap ổn định với container không thể OOM.
10. Thực hành quy trình đo trước–sau, xây dựng alert/runbook, tối ưu cấu hình và cân nhắc chi phí khi tăng tài nguyên hoặc đổi GC.

> **Phạm vi:** Bài minh họa chủ yếu **OpenJDK/HotSpot Java 21** và ứng dụng Java/Spring Boot triển khai trên Alibaba Cloud. Những flag/metrics khác biệt giữa OpenJDK 17, 21, 23, 24, 25, GraalVM Native Image và các bản phân phối JVM phải được kiểm tra trên đúng runtime. Ví dụ giá trị bộ nhớ, thời gian, RPS và chi phí là số **giả định phục vụ học tập**, không phải thông số mặc định hay SLA của Alibaba Cloud.

## 1. Vì sao chỉ nhìn “heap used 60%” là không đủ?

Trong module **CLOUD_PROVIDERS_ALIBABA**, học viên thực hành vận hành ứng dụng trên ECS, ACK, container, serverless và các thành phần như OSS, RDS, Tair, MSE. Một Spring Boot service có thể dùng:

- Spring MVC/Tomcat với số lượng request threads lớn;
- JDBC/HikariCP, các TLS connections tới RDS/Redis/Tair;
- Netty, Reactor, gRPC hoặc OSS SDK dùng **direct buffers**;
- Hibernate, Jackson, Spring proxies, dynamic bytecode tạo nhiều class metadata;
- ARMS Java agent, OpenTelemetry, JNI hoặc các thư viện có native allocations;
- G1/ZGC và JIT compiler cùng tiêu thụ CPU/bộ nhớ.

Một Pod có memory limit **2 GiB**, cấu hình **-Xmx1536m** và sau GC chỉ còn **900 MiB heap used** vẫn có thể bị Linux cgroup OOMKilled khi tổng bộ nhớ container vượt 2 GiB.

~~~mermaid
flowchart TB
    APP["Java application / Spring Boot"] --> JVM["HotSpot JVM process"]
    JVM --> HEAP["Java heap: application objects"]
    JVM --> META["Metaspace + class space"]
    JVM --> CODE["JIT code cache"]
    JVM --> GC["GC / VM internal structures"]
    JVM --> THREADS["Platform-thread stacks"]
    JVM --> DIRECT["Direct/mapped buffers"]
    JVM --> JNI["JNI / native libraries / malloc"]
    JVM --> MISC["Allocator, TLS, profiling agents"]
    HEAP --> CGROUP["Container cgroup memory limit"]
    META --> CGROUP
    CODE --> CGROUP
    GC --> CGROUP
    THREADS --> CGROUP
    DIRECT --> CGROUP
    JNI --> CGROUP
    MISC --> CGROUP
    SIDECAR["Sidecar / other container processes / cache"] --> CGROUP
~~~

Sơ đồ là **các nguồn đóng góp**, không phải phép cộng chính xác các counters: một số vùng virtual memory được reserved nhưng chưa resident, các công cụ theo dõi có scope chồng/khác nhau. **Sidecar trong container khác có thể có memory limit riêng; quota cấp Pod/cgroup và cách accounting phụ thuộc cấu hình Kubernetes/cgroup.** Đừng cộng máy móc RSS của sidecar vào giới hạn container JVM nếu chúng có cgroup riêng.

### 1.1. Ba câu hỏi đầu tiên khi có sự cố

| Câu hỏi | Bằng chứng cần | Kết luận chưa được phép |
| --- | --- | --- |
| JVM có ném **OutOfMemoryError** không? | Application logs, exception text, heap dump nếu được tạo | Không có heap dump = không OOM |
| Container có bị **OOMKilled** không? | Pod lastState/exit code/events, cgroup memory events | Heap đầy là nguyên nhân chắc chắn |
| Máy/Pod có chậm vì GC không? | GC logs/JFR, pause distribution, allocation, CPU, request latency | GC count tăng = GC đang xấu |

**Java OOME** xảy ra khi một vùng cấp phát của runtime không đáp ứng được yêu cầu. **Linux OOM kill** có thể gửi SIGKILL khi cgroup/node thiếu memory, thường **không có Java exception hoặc cơ hội tạo heap dump**.

### 1.2. Chọn đúng thước đo cho từng mục tiêu

| Mục tiêu | Metric/công cụ phù hợp | Ghi chú |
| --- | --- | --- |
| Xem object pressure | Heap used sau GC, allocation rate, histogram/JFR | Heap used trước GC chứa cả garbage chưa thu |
| Xem heap cap | -Xmx / MemoryMXBean max / VM flags | Không đồng nghĩa Pod limit |
| Xem JVM native footprint | NMT, metaspace, direct buffer, thread count | NMT không thấy hết third-party JNI |
| Xem **resident memory của tiến trình** | /proc/PID/status, /proc/PID/smaps_rollup, top RSS | Không luôn bằng tổng committed NMT |
| Xem **memory do container bị tính quota** | cgroup memory.current, memory.stat, memory.events | Bao gồm file cache/kernel charges tùy cgroup |
| Xem event OOMKilled | Kubernetes Pod events/last termination reason | Kiểm pod/container và node OOM riêng |
| Xem user-visible impact | ARMS request p95/p99, errors, throughput | Cần nối với JVM/Pod timeline |

## 2. Bản đồ bộ nhớ JVM: heap và các vùng ngoài heap

### 2.1. Java heap

Heap chứa object và arrays trong managed Java memory, được collector quản lý. Với **G1**, heap gồm các **regions** có thể đóng vai trò young (eden/survivor), old hoặc humongous. Java object còn được tham chiếu (reachable) là **live**; những object không còn reachable trở thành ứng viên được thu hồi ở lần GC phù hợp.

Các chỉ số:

- **Heap used:** bytes hiện có trong vùng heap, bao gồm object chưa được GC thu hồi, **không chỉ live set**.
- **Heap committed:** dung lượng đã được JVM cam kết dùng cho heap; có thể cao hơn used.
- **Heap max:** giới hạn heap theo JVM ergonomics/-Xmx; chưa chắc mọi memory đã cấp phát/resident.
- **Live set/post-GC occupancy:** gần với object còn sống sau collector làm công việc tương ứng; cần nhìn qua nhiều chu kỳ chứ không lấy một snapshot.

~~~text
Memory used  <== <= memory committed <= memory max (nếu max được định nghĩa)
Memory committed không bắt buộc bằng process RSS.
Memory max (-Xmx) không phải giới hạn toàn bộ Java process.
~~~

Điều cần đo là **hình dạng đường cong qua nhiều GC cycles**, không phải chỉ giá trị heap used trước GC. Nếu heap tăng theo RPS rồi giảm về baseline, có thể hoàn toàn bình thường. Nếu **old/live occupancy sau các lần major/mixed/concurrent collection** cứ tăng dưới cùng workload, cần điều tra retention/leak.

### 2.2. Metaspace và compressed class space

**Metaspace** là native-memory area dùng chủ yếu cho class metadata (HotSpot Java 8+). Đối với cấu hình **compressed class pointers**, JVM có vùng **Compressed Class Space** liên quan metadata; một phần lớn *address space reserved* không đồng nghĩa bytes resident.

Nguồn tăng metaspace:

- Ứng dụng tải thêm nhiều classes thực sự cần thiết;
- Framework tạo proxy/subclass (Spring AOP, Hibernate, Byte Buddy, cglib, dynamic scripting);
- Ứng dụng dùng hot-reload hoặc plugin tạo **ClassLoader mới** nhưng classloader cũ vẫn bị giữ tham chiếu;
- Runtime instrumentation/Java agents làm tăng class footprint;
- Số lượng library/classes lớn trong một monolith hoặc fat JAR.

**OOME: Metaspace** thường xuất hiện khi metaspace không thể mở rộng/cấp phát, trong đó có trường hợp chạm **-XX:MaxMetaspaceSize**. Nhưng **tăng MaxMetaspaceSize không chữa classloader leak**; nó chỉ dời thời điểm lỗi hoặc tăng memory pressure của Pod.

### 2.3. Code cache, compiler và GC structures

HotSpot JIT compiler sinh machine code ở **code cache**. Đó không phải Java heap, và có các giới hạn như **-XX:ReservedCodeCacheSize**. Khi code cache gần cạn, JVM có thể giảm/tắt compilation và gây thay đổi throughput/latency.

Bộ sưu tập GC cần thêm native structures như card tables, remembered sets, marking/relocation metadata, worker thread resources. Chọn G1/ZGC và Xmx ảnh hưởng **không chỉ heap**, mà cả native overhead và CPU.

### 2.4. Direct buffer, mapped memory và JNI

**java.nio.ByteBuffer.allocateDirect()**, Netty và nhiều transport có thể quản lý native/off-heap memory để giảm copy hoặc thuận tiện I/O. Java BufferPoolMXBeans cho biết **direct/mapped buffer pools** do JDK quản lý; **không bao gồm tất cả** native allocations của Netty/JNI/third-party malloc.

- **-XX:MaxDirectMemorySize** áp dụng cho **một số JDK NIO direct buffer allocations**; không phải hard cap cho toàn bộ malloc/native code.
- Memory-mapped files có thể có virtual memory mapping lớn; lượng pages resident và page-cache accounting phụ thuộc workload/OS.
- JNI libraries, compression/image codecs, DNS/TLS/allocator, profiling agent có thể cấp native memory ngoài khả năng quan sát trọn vẹn của JVM MemoryMXBeans và NMT.

### 2.5. Thread stacks và native threads

Mỗi **platform thread** thường cần stack memory theo cấu hình **-Xss** và hệ điều hành, cộng native thread structures. Thread count tăng mạnh có thể làm RSS/virtual address space/cgroup pressure tăng, dù heap không tăng.

Java **virtual threads** (Java 21) không tương đương mỗi virtual thread = một OS thread stack riêng. Continuations và objects của virtual threads có chi phí riêng, các carrier/platform threads vẫn tồn tại. **Không lấy -Xss × số virtual threads** để dự đoán native stack memory.

### 2.6. Các vùng dễ bị bỏ sót

| Nhóm | Khi nào đáng nghi | Công cụ |
| --- | --- | --- |
| Java heap | Retained objects, caches/listeners/queues | JFR, heap dump/MAT |
| Metaspace/Class | Dynamic proxies, classloader leak | jcmd VM.metaspace, class stats, NMT |
| Code cache | JIT code gần limit | JMX code cache, jcmd codecache |
| Direct buffers | Netty/gRPC/OSS streaming, pooled buffers | BufferPoolMXBean, Netty metrics, NMT/allocator |
| Thread stacks | Thread-per-request/executor leak | ThreadMXBean, jcmd Thread.print, ps |
| JNI/malloc | Native libraries, TLS/codec | RSS/smaps, allocator/native profilers |
| Memory-mapped data | Search/index/cache, large mmap files | /proc/PID/smaps_rollup, memory.stat |
| Agent/profiler | ARMS/OTel instrumentation, profiling | Agent metrics, NMT baseline/compare |

## 3. Các con số memory khác nhau: used, committed, reserved, RSS và cgroup

### 3.1. MemoryUsage trong Java Management API

Theo **java.lang.management.MemoryUsage**, mỗi memory pool có:

| Trường | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| **init** | Giá trị khởi tạo mà JVM yêu cầu | Không nhất thiết phản ánh RSS |
| **used** | Bytes thực đang được vùng JVM sử dụng | Heap used có thể gồm garbage |
| **committed** | Bytes JVM đã cam kết sẵn cho vùng đó | Không đồng nghĩa physical RAM resident |
| **max** | Giới hạn cấp phát của vùng nếu xác định | Có thể trả **-1** (undefined) |

Không tính % usage nếu max=-1. Ví dụ metaspace có thể không có max hữu hạn trừ khi đặt cap; UI đôi khi cần dùng committed thay vì max để vẽ.

### 3.2. Reserved virtual memory không phải RSS

~~~text
NMT sample (giả lập):

Total: reserved=5,500 MB, committed=1,450 MB
Java Heap: reserved=2,048 MB, committed=900 MB
Class: reserved=1,050 MB, committed=120 MB
Thread: reserved=500 MB, committed=50 MB
... Other, GC, Code, Compiler, Arena Chunk, Internal ...

Linux /proc/<PID>/status:
VmRSS = 1,300,000 kB
~~~

**Không cộng reserved 5,5 GB vào “RAM đang dùng” của Pod**. JVM có thể *reserve* vùng địa chỉ ảo lớn phục vụ compressed class space, heap/codes, nhưng chỉ một phần được commit và một phần commit đang resident.

### 3.3. Process RSS/RES

**Resident Set Size (RSS)** là dung lượng pages vật lý đang resident trong address space của process tại thời điểm đo, gồm shared mappings theo accounting của process. Không phải mọi RSS page đều là private physical page chỉ thuộc process này.

Một số nguồn dữ liệu Linux:

~~~bash
# Chạy trong chính ECS/ACK container có quyền, dùng PID thực.
cat /proc/1/status | grep -E 'VmRSS|VmSize|VmData|VmStk|Threads'
cat /proc/1/smaps_rollup
ps -o pid,rss,vsz,nlwp,comm -p 1
~~~

**PID 1** là JVM chỉ khi entrypoint/container thực sự chạy Java làm PID 1. Nếu entrypoint là shell/supervisor, phải tìm đúng Java PID; không đọc nhầm memory của shell.

### 3.4. cgroup memory trong ACK

Với Linux **cgroup v2**, dưới cgroup của container thường có:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

Các file trên **phụ thuộc runtime, mount namespace và cgroup version**; ở cgroup v1 sẽ có đường dẫn/tên tương ứng như **memory.limit_in_bytes** và **memory.usage_in_bytes**. Không hardcode cgroup v2 trên mọi node.

| cgroup v2 value | Cần hiểu |
| --- | --- |
| **memory.max** | Memory limit; có thể là **max** nếu không có hard limit |
| **memory.current** | Tổng memory được hạch toán cho cgroup hiện tại |
| **memory.peak** | Peak cgroup charge (nếu kernel hỗ trợ) |
| **memory.events: oom_kill** | Có OOM kill tại cgroup; cần xem delta/timeline |
| **memory.stat: anon/file/slab** | Thành phần anonymous, page cache và kernel allocations |

Đối chiếu **cgroup memory current/working set**, process RSS và JVM counters. Các thước đo không bằng nhau vì cache, kernel accounting, tiến trình phụ, shared pages và scope/cgroup khác nhau.

### 3.5. Một công thức dự toán, không phải đẳng thức giám sát

Khi **lập ngân sách** cho một Java container:

\[
L_{\mathrm{container}}
\gt H_{\mathrm{peak,committed}}
+ M_{\mathrm{meta}}
+ M_{\mathrm{class/code/GC}}
+ M_{\mathrm{direct/native}}
+ M_{\mathrm{threads}}
+ M_{\mathrm{agents}}
+ M_{\mathrm{other}}
+ \mathrm{safety\ margin}.
\]

Trong đó **L** là memory limit, các M là nhu cầu dự toán **không trùng nhau** của cùng cgroup. Công thức là **capacity planning heuristic**, không lấy số từ hai dashboard cộng trực tiếp mà không loại trừ vùng đo chồng lấn. Đặc biệt **NMT “total committed” có thể đã bao gồm phần heap/metaspace/code/thread**, không cộng NMT total với heap lần nữa.

**Mục tiêu quan trọng:** Cgroup charge và memory peak **phải thấp hơn limit với headroom phù hợp**; application SLO vẫn đạt dưới tải đỉnh/rolling update, không chỉ khởi động thành công.

## 4. GC trong Java 21: cơ chế, lựa chọn và những ngộ nhận

### 4.1. GC là một phần chi phí của ứng dụng

Garbage Collection tự động tìm/thu hồi object không còn được sử dụng. Dù giảm nhiều lỗi quản lý bộ nhớ thủ công, GC **không loại bỏ**:

- Retention leak: cache/collection/listener giữ object lâu vô hạn;
- Tải phân bổ object cao do xử lý JSON, ORM, buffers, temporary strings;
- Native memory leak từ JNI hoặc direct buffers;
- Thread leak, unbounded queue, connection pool leak;
- Latency do safepoint, copying, concurrent marking, CPU saturation.

Một JVM có heap lớn hơn có thể thu gom ít lần nhưng giữ RSS lớn hơn và gây **chi phí RAM/Pod scheduling cao hơn**. Heap nhỏ hơn có thể tiết kiệm reservation nhưng gây GC liên tục hoặc OOME. Cần **đo hiệu quả đầu-cuối**.

### 4.2. Young, old, live set, allocation rate

Trong **G1**, các vùng:

- **Eden:** phần lớn object mới.
- **Survivor:** object sống qua một số young collections.
- **Old:** object sống lâu/được promote, hoặc humongous regions.
- **Humongous:** object lớn hơn hoặc bằng khoảng **nửa G1 region size**, được cấp ở một hoặc nhiều humongous regions.

~~~mermaid
flowchart LR
    ALLOC["Allocation"] --> EDEN["Eden regions"]
    EDEN --> YOUNG{"Young GC"}
    YOUNG -- "Dead" --> FREE["Reclaim"]
    YOUNG -- "Alive" --> SURV["Survivor regions"]
    SURV -- "Age / pressure" --> OLD["Old regions"]
    OLD --> MIX["Mixed / concurrent collection"]
    BIG["Large object"] --> HUM["Humongous regions"]
    HUM --> MIX
~~~

**Young GC count cao không tự khẳng định có vấn đề**. Với throughput và allocation cao, nhiều young collections ngắn có thể tốt hơn một số Full GC rất dài.

### 4.3. G1 là điểm xuất phát hợp lý trên JDK 21

Trong HotSpot Java 21, **G1 GC là default collector cho cấu hình server phổ biến**. G1 nhằm cân bằng throughput và thời gian stop-the-world bằng các collection phases và pause-time goal.

Một số điểm cần nhớ từ Oracle **G1 GC Tuning Guide**:

- **-XX:MaxGCPauseMillis=200** là mục tiêu **mềm** của G1 trong cấu hình tham chiếu, **không phải SLA hoặc upper bound cứng**.
- Khi heap có nhiều live data và allocation/promotion cao, G1 vẫn có thể pause dài hoặc Full GC.
- **-Xmn, -XX:NewRatio** và việc cố định young generation có thể phá khả năng G1 tự điều chỉnh pause goals. Không áp cờ legacy CMS/Parallel GC máy móc.
- G1 cần CPU cycles cho concurrent marking và GC worker threads; CPU throttling do limit của ACK cũng làm kết quả xấu.
- Humongous allocation có thể làm heap fragmentation/mark cycles xảy ra sớm.

Ví dụ cấu hình ban đầu cho lab JDK 21:

~~~bash
java \
  -XX:+UseG1GC \
  -Xms512m -Xmx1024m \
  -XX:MaxGCPauseMillis=200 \
  -Xlog:gc*,safepoint:stdout:time,uptime,level,tags \
  -jar app.jar
~~~

**Đây là lab**, không phải template áp mọi Pod. Trước khi thêm MaxGCPauseMillis hãy đo default; **không hạ target xuống 5 ms** nếu không có bằng chứng/benchmark vì throughput và CPU overhead có thể xấu hơn.

### 4.4. ZGC theo phiên bản JDK

**ZGC** là collector chủ yếu chạy đồng thời để giảm stop-the-world latency, đổi lại có trade-offs về CPU, allocation headroom và footprint. Không giả định mọi bản ZGC giống nhau:

| JDK | Đặc điểm ZGC cần biết |
| --- | --- |
| **Java 17** | ZGC có sẵn nhưng **không phải generational ZGC theo JEP 439** |
| **Java 21** | Có **Generational ZGC** (JEP 439), cần xác nhận/bật theo flag của bản này |
| **Java 23** | Generational mode trở thành mặc định cho ZGC theo **JEP 474** |
| **Java 24+** | Non-generational ZGC mode bị loại theo **JEP 490** |

Ví dụ **JDK 21** muốn benchmark Generational ZGC:

~~~bash
java \
  -XX:+UseZGC -XX:+ZGenerational \
  -Xms512m -Xmx1024m \
  -Xlog:gc*:stdout:time,uptime,level,tags \
  -jar app.jar
~~~

Với **JDK 24/25**, không copy nguyên `-XX:+ZGenerational`; generational mode đã là chế độ ZGC còn lại. Với bản JDK khác/vendor flags có thể bị deprecate, không tồn tại hoặc làm JVM không khởi động; kiểm tra `java -XX:+PrintFlagsFinal -version` / release notes.

**Không chọn ZGC chỉ vì thấy GC pause thấp** nếu cùng lúc throughput giảm, CPU throttling tăng, cgroup memory sát limit hoặc p99 business không cải thiện.

### 4.5. Parallel/Serial GC và các collector khác

| GC | Đặc tính chính | Thường xem xét khi |
| --- | --- | --- |
| **G1** | Cân bằng latency/throughput, generational, concurrent phases | Spring Boot services đa số trong lab Java 21 |
| **ZGC** | Low-latency, phần lớn concurrent; trade-offs CPU/memory | SLO rất nhạy pause và headroom đủ |
| **Parallel** | Throughput ưu tiên, collection pause có thể dài hơn | Batch jobs hoặc workload ưu tiên tổng throughput |
| **Serial** | Một GC thread, giản đơn | JVM nhỏ/CPU hạn chế với yêu cầu phù hợp |
| **Shenandoah** | Low-pause collector ở một số JDK distributions/build | Chỉ khi JDK vendor/build hỗ trợ và đã benchmark |

**Không có một GC tốt nhất cho mọi workload**; các tính năng/flag cần xác minh theo runtime build và architecture. Với Java 21, không đề xuất **CMS** như GC hiện hành: collector này đã bị loại ở JDK 14.

### 4.6. Sự khác nhau của GC event duration

Trong **ARMS JVM Monitoring**, Alibaba Cloud phân biệt:

- Với các GC không phải ZGC/Shenandoah, nhiều biểu đồ GC duration gắn với **STW pause durations**.
- Với **ZGC/Shenandoah**, **Pauses** là đoạn STW; **Cycles** có thể là tổng thời gian một chu kỳ concurrent GC — **không đồng nghĩa ứng dụng bị dừng toàn bộ chu kỳ**.

Nếu một ZGC cycle kéo dài 800 ms nhưng STW pauses chỉ vài ms, **không được** vẽ một event 800 ms thành “application latency bị pause 800 ms”. Vẫn phải đo throughput/CPU và request p99.

### 4.7. So sánh GC bằng cùng điều kiện

Một A/B test G1 vs ZGC chỉ có ý nghĩa khi cố định:

1. **JDK build/vendor/version** (trừ điều đang test), architecture, container image.
2. Heap budget/cgroup memory limit đủ hợp lệ cho cả hai.
3. Pod CPU requests/limits, số replicas, warm-up/JIT.
4. Payload mix, RPS, concurrency, cache hit rate, data size.
5. Network/RDS/Tair/p95 dependency của cùng thời kỳ.
6. JFR/ARMS instrumentation và logging overhead.
7. Kết quả: p95/p99 API, GC STW p99, allocation rate, GC CPU, RSS peak, throughput, OOM/restarts và **cost/1000 requests**.

Một collector làm GC pause giảm mà API latency không đổi có thể không đáng để đổi production. Ngược lại, khi ứng dụng đã bị **CPU throttle**, tăng concurrent GC workers có thể tranh CPU với request threads.

## 5. Đọc GC log như một bài điều tra, không chỉ đếm Full GC

### 5.1. Bật unified logging có kiểm soát

Java 9+ dùng **unified JVM logging**. Ví dụ G1 Java 21:

~~~bash
java \
  -Xms512m -Xmx1g -XX:+UseG1GC \
  '-Xlog:gc*,safepoint:file=/var/log/myapp/gc.log:time,uptime,level,tags:filecount=5,filesize=20M' \
  -jar /app/app.jar
~~~

Nếu chạy container ephemeral không có persistent writable log directory, dùng:

~~~bash
java -Xmx1g \
  '-Xlog:gc*:stdout:time,uptime,level,tags' \
  -jar /app/app.jar
~~~

**Đừng bật `-Xlog:all=trace` trên production**: log volume/CPU overhead có thể rất lớn và SLS ingestion tăng phí. Nếu ghi file, quản lý quyền filesystem, disk/quota, rotation và upload; khi Pod bị xóa logs trong filesystem tạm có thể mất.

### 5.2. Một dòng GC log mẫu

~~~text
[2026-11-29T10:02:15.123+0700][125.456s][info][gc]
GC(42) Pause Young (Normal) (G1 Evacuation Pause) 768M->520M(1024M) 31.5ms
~~~

Đây là **log minh họa**, không phải log đã thu từ JVM thật. Các phần:

- **GC(42)**: ID event.
- **Pause Young / G1 Evacuation Pause**: loại GC/cause.
- **768M → 520M**: heap occupancy trước/sau pause theo định dạng log.
- **(1024M)**: committed/capacity được log tại thời điểm đó theo GC collector/output.
- **31.5ms**: thời gian của pause/event đó; không đồng nghĩa p99 request latency.

**Không suy từ một log line rằng live heap = 520M vĩnh viễn**, vì còn các regions/objects được giải phóng ở mixed/concurrent phases và thay đổi workload.

### 5.3. Các pattern cần nhận diện

| Mẫu log/metric | Giả thuyết | Tiếp theo |
| --- | --- | --- |
| Young GC thường xuyên, pause ngắn | Allocation rate cao hoặc heap nhỏ | So throughput/CPU, JFR allocation hotspots |
| Old occupancy sau GC tăng ổn định | Retention/leak hoặc dataset lớn dần | Heap dump, GC roots, compare traffic |
| Mixed GC kéo dài | Nhiều old regions/live data | G1 log phases, promotion/humongous |
| **Pause Full (G1 Compaction Pause)** | Collector thiếu tiến triển, pressure/fragmentation | Quan sát trước Full GC, heap/live-set |
| **Evacuation Failure** | Thiếu vùng đích để di chuyển objects | Heap pressure, promotion, tuning |
| Humongous allocation spikes | Large arrays/buffers làm mark sớm | JFR allocation, payload caps, streaming |
| ZGC cycles dài nhưng pauses thấp | Concurrent GC work | Đo CPU/throughput; đừng coi cycle là STW |
| GC log bình thường nhưng RSS tăng | Native/direct/thread/JNI/cache | NMT, cgroup/process memory |

### 5.4. Chỉ số hiệu suất GC

Một số đại lượng thực dụng:

| Đại lượng | Cách hiểu | Cảnh báo |
| --- | --- | --- |
| **GC pause p95/p99** | Phân phối thời gian STW | Không đánh đồng với API p99 |
| **GC throughput** | Phần thời gian hữu ích dành cho ứng dụng so với GC overhead | Concurrent collector cần tính CPU work, không chỉ STW |
| **Allocation rate** | Bytes objects mới/giây | Cao không nhất thiết leak |
| **Promotion rate** | Bytes chuyển từ young sang old | Cao có thể làm old pressure tăng |
| **Post-GC old occupancy** | Retained/occupied sau chu kỳ thu gom có liên quan | Cần so nhiều chu kỳ cùng workload |
| **Full GC count/duration** | Các đợt reclaim toàn heap | Một lần Full GC không mặc nhiên cần nâng Xmx |
| **Container memory peak** | Memory charge gần limit | Liên quan OOMKilled, ngoài heap |
| **CPU throttling** | Cgroup CPU limit chặn CPU work | GC và request đều chịu ảnh hưởng |

Một heuristic cho **STW overhead** trong một cửa sổ đo là:

\[
R_{\mathrm{STW}} \approx
\frac{\sum \text{GC STW pause durations}}{\text{window wall-clock duration}}.
\]

Ví dụ 1,2 giây tổng GC STW trong 60 giây → khoảng **2% wall-time pause fraction**. Đây **không phải** phần trăm CPU được GC sử dụng khi có concurrent phases, và các safepoints khác cũng có thể dừng application.

### 5.5. Đừng dùng System.gc() làm phép thử tùy tiện

`System.gc()` thường là một yêu cầu JVM xem xét collection, **không phải bảo đảm** GC sẽ hoàn tất một kiểu nhất định hoặc mọi vùng native trả RAM ngay. Trên một số runtime/config, explicit GC có thể gây pause đáng kể; sử dụng nó trong endpoint sản xuất để “giảm RAM” là anti-pattern.

Khi phân tích heap dump/histogram, một số lệnh có thể yêu cầu safepoint/full collection trước khi chụp. Hãy ghi rõ **lệnh đã chạy, thời điểm, impact và liệu có làm thay đổi số liệu**.

### 5.6. Khi nào ưu tiên sửa code thay vì cờ GC?

- Response building tạo một `List` chứa hàng triệu DTOs → dùng streaming/pagination và hard caps.
- Cache không có TTL/maxSize → đặt eviction policy, weak/size-bound cache nếu phù hợp.
- JSON parse large payload tạo nhiều temporary Strings → streaming JSON/deserialization, giảm copy.
- ORM load entire result set → query paging/streaming, fetch sizes đúng.
- Unbounded queues / CompletableFuture pending → bounded concurrency/backpressure.
- Hibernate/Spring proxy creation lặp → reuse factories, fix classloader lifecycle.

**Đổi GC chỉ sau khi đo**; nhiều vấn đề nằm ở **allocation pattern/retention** chứ không phải collector.

## 6. Heap diagnostics: dùng jcmd, JFR và heap dump đúng lúc

### 6.1. Chuẩn bị trước khi lấy chứng cứ

Trên ECS/ACK lab hoặc một tiến trình được phê duyệt:

~~~bash
java -version
jcmd -l
jcmd 1 VM.version
jcmd 1 VM.command_line
jcmd 1 VM.flags
jcmd 1 GC.heap_info
~~~

**Thay PID 1 bằng Java PID thực tế.** `jcmd` cần **JDK diagnostic tools** và quyền attach tương thích với process; JRE/minimal image thường không có jcmd, còn Kubernetes securityContext/PID namespaces có thể ngăn attach. Không chèn JDK debug tools và quyền root vào production image chỉ để tiện vận hành; ưu tiên build debug image/ephemeral debug quy trình được security phê duyệt.

Lưu ý **`VM.command_line` có thể hiển thị args hoặc system properties chứa secrets** nếu ứng dụng cấu hình sai. Chỉ lưu bản đã redact và hạn chế người có quyền chạy diagnostics.

### 6.2. Heap histogram: thấy kiểu object chiếm bộ nhớ

~~~bash
# Cân nhắc impact High, chọn lúc có phê duyệt.
jcmd 1 GC.class_histogram

# Tùy điều cần quan sát: -all gồm cả objects chưa được thu hồi.
jcmd 1 GC.class_histogram -all
~~~

Theo `jcmd` JDK 21, **GC.class_histogram có impact cao** trên heap lớn; mặc định có thể cần collection/safepoint, còn `-all` kiểm cả unreachable objects nên cách diễn giải khác. Histogram cho biết **class, instance count, shallow bytes**, không chỉ ra chính xác tại sao object còn được giữ.

Ví dụ rút gọn:

~~~text
 num     #instances        #bytes      class name
   1       1100000      95000000      [B
   2        240000      58000000      java.lang.String
   3         95000      18000000      java.util.HashMap$Node
...
~~~

**Số liệu giả lập.** Nhiều byte arrays là bình thường khi app đang xử lý file/JSON; phải so với baseline cùng tải và xác định **retaining references** trước khi gọi leak.

### 6.3. Heap dump để tìm dominators và GC roots

~~~bash
# Chỉ trong lab hoặc theo incident/change approval; cần disk space.
jcmd 1 GC.heap_dump /var/diagnostics/java-heap-20261129.hprof

# Java 21: -all tránh yêu cầu full GC trước dump,
# nhưng bao gồm unreachable objects, làm analysis khác.
jcmd 1 GC.heap_dump -all /var/diagnostics/java-heap-all.hprof
~~~

**Hai lệnh trên có impact cao**, có thể dừng ứng dụng trong lúc tạo dump, ghi nhiều GB ra disk, tăng I/O, làm Pod hết ephemeral storage và thậm chí đẩy container vượt giới hạn do page cache. **Không chạy bừa** trong production; cần:

1. Đánh giá heap size/disk quota/thời gian pause chấp nhận.
2. Chọn volume an toàn, riêng tư, có đủ dung lượng; không ghi dump vào thư mục world-readable.
3. Giới hạn truy cập và thời gian lưu; heap dump thường chứa **token, session, PII, nội dung request, cache**.
4. Phân tích offline bằng **Eclipse Memory Analyzer (MAT)** hoặc công cụ được tổ chức cho phép.
5. Tìm **Dominator Tree**, **Retained Heap**, đường tới **GC Roots**; không kết luận chỉ theo shallow size.
6. So nhiều dumps dưới workloads tương đương, cân nhắc việc heap dump có thể thay đổi heap nếu gây GC.

**Dominator tree** cho thấy object hoặc cấu trúc giữ sống phần lớn heap. Ví dụ một static `ConcurrentHashMap` giữ hàng triệu `UserSession` có thể là root của retention issue; giảm `-Xmx` không sửa chỗ giữ tham chiếu.

### 6.4. Tự dump khi Java heap OOME

Ví dụ JVM startup flags:

~~~bash
java \
  -Xms512m -Xmx1024m \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/diagnostics \
  -XX:+ExitOnOutOfMemoryError \
  -jar app.jar
~~~

Giải thích:

- `HeapDumpOnOutOfMemoryError` yêu cầu HotSpot tạo heap dump khi **một số Java OutOfMemoryError** xảy ra và đủ điều kiện; không bảo đảm dump thành công mọi loại lỗi.
- `HeapDumpPath` phải writable, có quota đủ và được quản lý bảo mật.
- `ExitOnOutOfMemoryError` cho ứng dụng thoát khi OOME phù hợp để orchestrator có thể restart theo policy; **không tự sửa data corruption hoặc bảo đảm transaction rollback**.
- Với **cgroup OOMKilled**, kernel có thể SIGKILL ngay mà **không cho JVM xử lý OOME, dump hay shutdown hook**.

**Không để heap dumps tự động đẩy lên public OSS bucket.** Nếu cần chuyển dump sang OSS, dùng private bucket, RAM role least privilege, encryption, lifecycle retention, audit và approved secure-transfer workflow.

### 6.5. Java Flight Recorder (JFR) cho allocation và GC events

JFR thu events của JVM, threads, allocations, GC và nhiều runtime hoạt động với mức chi tiết cấu hình được. Ví dụ Java 21:

~~~bash
# Đo một cửa sổ 2 phút; không chạy vô hạn nếu chưa có disk/retention policy.
jcmd 1 JFR.start name=memory-lab settings=profile duration=2m \
  filename=/var/diagnostics/memory-lab.jfr

jcmd 1 JFR.check
~~~

Sau đó mở file trong **Java Mission Control (JMC)** hoặc công cụ phân tích JFR đã được phê duyệt. Tìm:

- **Allocation in new TLAB/outside TLAB** hoặc allocation samples;
- Hot methods call stacks gây allocations;
- GC pause events, heap summaries, allocation/copy/promotion pressure;
- Thread allocation statistics và số thread đang hoạt động;
- Safepoint/CPU/locks và correlation với request latency.

**`settings=profile` có overhead hơn `default`**, đồng thời JFR allocations profiling là sampled/aggregated tùy events; không mặc định coi một recorded allocation sample là toàn bộ allocations chính xác byte-for-byte. Đo impact ở staging, tránh ghi không giới hạn trong prod.

### 6.6. Heap có tăng thực sự không?

Một trình tự điều tra hợp lý:

1. Đánh dấu một cửa sổ **warm-up**, không gọi classloading/JIT ban đầu là leak.
2. Đo RPS, payload mix, cache size và **old/live occupancy sau GC** mỗi vài phút.
3. So occupancy tại **các thời điểm GC phù hợp**, không so “đầu giờ ngay sau GC” với “cuối giờ trước GC”.
4. Theo dõi allocation/GC throughput và CPU.
5. Nếu baseline sau GC tăng đều ở cùng tải, lấy JFR hoặc heap dump trong lab/canary.
6. Tìm retained objects/GC roots, sửa cache/listeners/streams/collections.
7. Test sau fix với cùng workload và đủ thời gian, xem old-gen plateau trở lại.

### 6.7. Ví dụ retention leak trong ứng dụng

~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class UnboundedCacheExample {
    // Anti-pattern minh họa: không TTL, maxSize hoặc eviction.
    private static final Map<String, byte[]> CACHE =
        new ConcurrentHashMap<>();

    public static void store(String key, byte[] payload) {
        CACHE.put(key, payload);
    }
}
~~~

Nếu mỗi request thêm một key mới vào `CACHE`, live heap có thể tăng không giới hạn. **Sửa bằng cache bounded có TTL/size/weight hợp lý**, không lấy OOME làm cơ chế eviction. Với dữ liệu lớn, cân nhắc **Tair** làm external cache nhưng vẫn cần chính sách key TTL, serialization size và network/cost budget.

### 6.8. Không dùng heap dump để giải thích mọi dạng OOM

| Sự cố | Heap dump giúp gì? | Công cụ ưu tiên thêm |
| --- | --- | --- |
| Java heap OOME | Thường hữu ích để tìm retained objects | GC logs, JFR, MAT |
| Metaspace OOME | Có thể thấy ClassLoader roots | VM.metaspace/show-loaders, class loading |
| Direct buffer OOME | Có thể thấy ByteBuffer wrappers, không đủ tất cả native bytes | BufferPoolMXBean, NMT, Netty allocator |
| Unable to create native thread | Có thể không giúp | Thread count, -Xss, pids/cgroup, ulimit |
| ACK OOMKilled, heap ổn định | Có thể không có dump | cgroup memory.current/stat, RSS, NMT |
| Third-party JNI leak | Heap dump thường không thấy nguồn chính | Native allocator profiling, smaps/RSS |

## 7. Metaspace: class loading, classloader retention và code cache

### 7.1. Khi nào metaspace tăng là bình thường?

Với Spring Boot, startup có thể tải hàng chục nghìn classes do dependencies, auto-configuration, proxy, Hibernate/Jackson và các thư viện. JVM cũng có thể tải class theo nhu cầu sau khi warm-up.

**Dấu hiệu bình thường:** metaspace committed/used tăng khi startup, sau đó ổn định hoặc thay đổi nhỏ; loaded class count có tốc độ tăng giảm theo workload, class unloading có thể xuất hiện sau các collection phù hợp.

**Dấu hiệu cần điều tra:** loaded class count, metaspace used/committed và số classloaders tăng liên tục qua nhiều giờ **dù traffic không đổi** hoặc sau mỗi lần reload/compile scripts. Có thể là:

- ClassLoader leak: static singleton, ThreadLocal, thread pool hoặc listener giữ classloader cũ;
- Dynamic proxy generation theo từng request thay vì tái sử dụng;
- Groovy/Janino/bytecode generation theo payload không có bounded cache;
- Repeated deployment/hot reload tạo các lớp/loader mới;
- Agent instrumentation thay đổi hoặc classloader isolation bất thường.

### 7.2. MetaspaceSize không phải kích thước bộ nhớ cố định

| Flag | Diễn giải | Lưu ý |
| --- | --- | --- |
| **-XX:MetaspaceSize** | Ngưỡng ban đầu liên quan quyết định thu gom metadata/class unloading | Không phải “initial reserved metaspace = đúng N MiB” |
| **-XX:MaxMetaspaceSize** | Giới hạn metaspace/class metadata theo runtime | Cấu hình quá thấp có thể gây OOME: Metaspace |
| **-XX:CompressedClassSpaceSize** | Giới hạn vùng compressed class space khi tính năng có hiệu lực | Reserved virtual space không đồng nghĩa RSS |
| **-XX:+ClassUnloading** | Cho phép class unloading theo collector khi được hỗ trợ | Chỉ gỡ class nếu classloader/class không còn reachable |

**Không bắt đầu bằng MaxMetaspaceSize=128m để ép tiết kiệm memory** cho Spring Boot nhiều dependencies mà chưa đo. Nếu giới hạn cgroup nhỏ, cần tính metaspace trong ngân sách; nhưng cắt quá sát là tạo **lỗi mới**, không phải tối ưu.

### 7.3. Công cụ đo lớp và classloader

~~~bash
# Java 21, quyền attach phù hợp, dùng PID thực.
jcmd 1 VM.metaspace basic
jcmd 1 VM.metaspace show-loaders
jcmd 1 VM.metaspace show-loaders show-classes
jcmd 1 Compiler.codecache
~~~

Theo JDK 21 `jcmd`, **VM.metaspace basic** có thể in summary mà không cần safepoint; bản chi tiết `show-loaders/show-classes` có **impact và output lớn**, đặc biệt app tải rất nhiều classes. Không chạy show-classes liên tục trên sản phẩm production có latency nhạy.

### 7.4. Phân tích một classloader leak giả định

~~~text
After 10 minutes:
  Loaded classes:       18,000
  ClassLoaders:            140
  Metaspace used:        160 MB

After 2 hours (same traffic pattern):
  Loaded classes:       98,000
  ClassLoaders:          2,800
  Metaspace used:        650 MB
~~~

**Số liệu giả lập.** Đặt câu hỏi:

1. ClassLoaders mới thuộc package/plugin nào? Chúng đã được close/deregister chưa?
2. Có ThreadLocal hoặc static map giữ reference tới class/loader?
3. Có bytecode/proxy generation mỗi request?
4. Class unloading hoạt động như kỳ vọng không?
5. Metaspace committed tăng liên tục hay fragmentation/reservation chỉ tăng?
6. Application có “hot deployment” lặp không, và agent version có thay?

### 7.5. Dấu hiệu code cache có vấn đề

Nếu code cache đạt giới hạn, có thể xuất hiện log cảnh báo code cache full và compilation bị vô hiệu hóa/tạm dừng. Ứng dụng tiếp tục chạy nhưng throughput/latency có thể xấu do interpreter/JIT behavior.

Kiểm tra:

~~~bash
jcmd 1 Compiler.codecache
jcmd 1 Compiler.queue
jcmd 1 VM.flags
~~~

**Không nhầm code cache với cache ứng dụng (Caffeine/Tair)**. Code cache lưu compiled machine code, thường không được giải quyết bằng việc xoá cache nghiệp vụ.

### 7.6. Class metadata và heap có tương tác

ClassLoaders là Java objects trên heap, nhưng metadata classes tương ứng nằm trong native metaspace. Một heap dump có thể giúp tìm **GC roots giữ classloader**, trong khi NMT/VM.metaspace giúp lượng hóa **metadata memory**. Muốn sửa classloader leak, cần **cả hai góc nhìn**, không chỉ tăng một cờ JVM.

### 7.7. Cách khắc phục theo nguyên nhân

| Nguyên nhân | Cách sửa đúng | Cách chữa tạm rủi ro |
| --- | --- | --- |
| Proxy tạo không giới hạn | Cache generated classes theo signature hợp lệ, reuse factory | Nâng MaxMetaspaceSize vô hạn |
| Custom ClassLoader không close | Hủy references, thread pools, listeners | Restart mỗi giờ không điều tra |
| ThreadLocal giữ classloader | remove/cleanup đúng lifecycle | System.gc liên tục |
| Agent instrumentation tăng | Test/upgrade agent theo compatibility, giảm unnecessary instrumentation | Tắt tất cả observability không có replacement |
| Legitimate many classes | Sizing metaspace vừa đủ, loại dependencies không dùng | Đặt limit quá thấp |

## 8. Native Memory Tracking, direct buffer và phần “mất tích” khỏi biểu đồ heap

### 8.1. NMT có và không có khả năng gì?

**Native Memory Tracking (NMT)** là tính năng của HotSpot giúp phân nhóm **bộ nhớ do JVM tự quản lý**, ví dụ Java Heap, Class, Thread, Code, GC, Compiler, Internal, Symbol và các nhóm phụ thuộc JDK.

**Giới hạn quan trọng theo Oracle:** NMT **không theo dõi toàn bộ native allocations của third-party native code/JNI**, nhiều JDK native libraries và không cung cấp toàn bộ physical RSS. Vì vậy:

- NMT heap reserved/committed **không tương đương heap used**.
- NMT total committed **không tương đương process RSS/cgroup memory**.
- NMT không phát hiện được mọi native leak trong library không do HotSpot allocator quản lý.
- NMT có overhead **khoảng 5–10% theo Oracle** trong một số điều kiện; phải đo khi áp dụng.

### 8.2. Bật NMT từ JVM startup

~~~bash
# LAB/staging: summary thông thường ít chi tiết hơn detail.
java \
  -XX:NativeMemoryTracking=summary \
  -Xmx1024m \
  -jar app.jar
~~~

Trong một lần điều tra có phê duyệt:

~~~bash
# Cần khởi động JVM với -XX:NativeMemoryTracking=detail trước.
java -XX:NativeMemoryTracking=detail -Xmx1024m -jar app.jar
~~~

**Không thể bật lại NMT từ trạng thái off cho một JVM đang chạy chỉ bằng jcmd**. `jcmd VM.native_memory shutdown` có thể dừng tracking, nhưng không thể bật NMT lại theo cách đó. Nếu JVM khởi động `NMT=off`, muốn dùng NMT cần rollout/restart tiến trình với startup flag; cân nhắc giảm rủi ro bằng **canary replica**.

### 8.3. Đo summary, baseline và diff

~~~bash
jcmd 1 VM.native_memory summary scale=MB
jcmd 1 VM.native_memory baseline

# Sau một khoảng tải đại diện:
jcmd 1 VM.native_memory summary.diff scale=MB

# Chỉ khi startup detail và được phê duyệt:
jcmd 1 VM.native_memory detail scale=MB
jcmd 1 VM.native_memory detail.diff scale=MB
~~~

Một baseline ngay sau JVM startup có thể gây diễn giải sai vì **classloading/JIT** vẫn đang warm-up. Tốt hơn tạo baseline **sau warm-up** và so dưới cùng RPS, cache state, batch schedule và memory pressure.

### 8.4. Đọc NMT categories

~~~text
Native Memory Tracking (illustrative, NOT a real JVM capture):

Total: reserved=5120MB, committed=1420MB
- Java Heap (reserved=2048MB, committed=1024MB)
- Class (reserved=1090MB, committed=160MB)
- Thread (reserved=410MB, committed=42MB)
- Code (reserved=240MB, committed=54MB)
- GC (reserved=120MB, committed=105MB)
- Compiler (reserved=10MB, committed=10MB)
- Internal/Other/NMT/... (remaining categories)
~~~

Ý nghĩa:

- **Java Heap**: reservation thường bám theo heap max; committed có thể mở rộng/thu lại tùy collector.
- **Class**: thường có compressed class space reservation lớn nhưng committed nhỏ.
- **Thread**: reserved stack address space có thể lớn hơn pages đã được dùng.
- **Code/GC**: code cache và bộ nhớ cấu trúc collector, liên quan JVM selection/cấu hình.
- **Other/Internal**: không coi mọi thành phần đều là “mysterious leak”; so baseline/diff.

Không gộp `Class reserved + heap reserved + thread reserved` rồi suy ra container cần RAM tương đương. NMT chỉ báo nhóm có nghĩa theo **HotSpot version/build**; các nhãn có thể thay đổi.

### 8.5. Direct memory có thể lớn dù heap nhỏ

Ví dụ một Netty/gRPC/OSS streaming service:

~~~text
Heap used after GC:       600 MiB
Heap committed:           900 MiB
Direct BufferPool used:   450 MiB
Metaspace committed:      130 MiB
Thread stacks, Code, GC, allocator ... further usage
Container memory.current: 1.85 GiB of 2 GiB limit
~~~

**Các con số mô phỏng**. Không điều trị bằng cách tăng Xmx lên 1,5 GiB: điều này có thể làm container chạm OOM sớm hơn. Các điểm điều tra:

1. `BufferPoolMXBean`: direct pool **memoryUsed/totalCapacity/count** trend.
2. Netty pooled allocator metrics, leak detection trong **lab** nếu framework hỗ trợ.
3. In-flight gRPC/HTTP requests, concurrency, streaming payload caps.
4. RefCounted buffer lifecycle: có `release()` đúng khi ownership chuyển không?
5. JNI/native code allocator và NMT diff nếu direct pool không giải thích hết.
6. RSS/cgroup anon/file/slab và ảnh hưởng file cache.

### 8.6. MaxDirectMemorySize không chặn mọi off-heap allocation

Ví dụ:

~~~bash
java -Xmx1g -XX:MaxDirectMemorySize=256m -jar app.jar
~~~

Trong HotSpot, giới hạn này liên quan NIO direct buffer allocations. Một thư viện dùng `Unsafe.allocateMemory`, JNI `malloc` hoặc native memory allocator riêng **không mặc nhiên bị chặn bởi cùng giới hạn**. Đối với Netty cần kiểm chính sách `io.netty.maxDirectMemory` và allocator của **phiên bản Netty đang dùng**, không giả định luôn trùng với MaxDirectMemorySize.

### 8.7. Native thread exhaustion

Ví dụ Java process có:

~~~text
java.lang.OutOfMemoryError:
  unable to create native thread: possibly out of memory or process/resource limits reached
~~~

Nguyên nhân có thể là:

- Native memory/virtual address space dành cho platform thread stacks không đủ;
- `ulimit -u` / cgroup `pids.max` / host process limits;
- Executor tạo threads vô hạn, blocking I/O không giải phóng worker;
- Native thread stack size quá lớn cho số threads;
- Resource pressure từ các process khác.

Kiểm tra:

~~~bash
ps -o pid,nlwp,rss,vsz,comm -p 1
cat /proc/1/status | grep -E 'Threads|VmRSS|VmStk'
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
jcmd 1 Thread.print
~~~

Không phải mọi môi trường đều mount `pids.*` ở path trên. **Đừng vội hạ -Xss xuống cực thấp**: stack overflow có thể xuất hiện và hành vi của platform/virtual threads khác nhau. Ưu tiên bounded executors, backpressure và điều chỉnh thread count.

### 8.8. Khi NMT không giải thích RSS tăng

Nếu NMT categories không tăng đáng kể nhưng RSS/cgroup memory vẫn tăng:

1. Kiểm tra **NMT đã bật** và baseline có cùng workload.
2. So `/proc/PID/smaps_rollup`, **Rss/Private_Dirty/Anonymous** theo kernel/version.
3. So cgroup `memory.stat anon/file/slab`, file cache có đang tăng vì I/O không.
4. Xem direct buffer pools, mmap, JNI/native libraries và profiling agents.
5. Xem Linux allocator arenas/fragmentation và native malloc nếu có quyền/profiler.
6. Kiểm các processes khác trong container (shell/supervisor) và Pods cùng node.
7. Không lấy phần chênh lệch “RSS - NMT committed” làm số bytes chính xác của native leak, vì accounting scope khác nhau.

**Kết luận hợp lệ:** “Có phần bộ nhớ resident chưa được giải thích bởi NMT/JMX hiện tại; cần đo native allocations và cgroup breakdown.” **Kết luận không hợp lệ:** “100% chênh lệch đó chắc chắn là JNI leak.”

## 9. JVM memory budget trong Alibaba Cloud ECS, ACK và SAE

### 9.1. ECS với JVM là một tiến trình trong hệ điều hành

Trên **ECS VM**, JVM cạnh tranh memory với OS page cache, agents, hệ thống log, công cụ vận hành và các processes khác. Khi JVM không bị giới hạn trong cgroup, JVM ergonomics có thể căn theo memory của máy/giới hạn môi trường thực tế; không nên cho heap chiếm toàn RAM ECS.

Ví dụ ECS 8 GiB chạy **một** Spring Boot service:

- Dự trù heap theo live-set/p99/GC load, không mặc định 6–7 GiB;
- Chừa OS, page cache, TLS, native threads, metaspace, direct buffers và ARMS/monitoring agent;
- Nếu một ECS chạy **nhiều JVMs**, cộng worst-case capacity của từng process và shared system overhead;
- Xem **systemd memory limits, ulimit, cgroup membership** của service; ECS có RAM 8 GiB không bảo đảm process không chịu một limit nhỏ hơn.

### 9.2. ACK: memory request, limit và OOMKilled

Trong Kubernetes/ACK:

- **requests.memory** giúp scheduler ra quyết định và liên quan reservation/chi phí tùy nền tảng;
- **limits.memory** đặt hard cap ở container/cgroup; vượt limit có thể OOMKilled;
- **QoS class** phụ thuộc requests/limits của các containers, ảnh hưởng khả năng eviction dưới node pressure;
- **node OOM** và **container cgroup OOM** là hai điều kiện khác nhau;
- **Pod restart count** tăng không chứng minh OOM: có thể liveness failure, container exit, node drain/rollout.

Ví dụ manifest **chỉ cho lab**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-memory-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: java-memory-lab
  template:
    metadata:
      labels:
        app: java-memory-lab
    spec:
      containers:
        - name: app
          image: registry.example.invalid/java-memory-lab:21-v1
          resources:
            requests:
              cpu: "500m"
              memory: "1536Mi"
            limits:
              cpu: "2"
              memory: "2Gi"
          env:
            - name: JAVA_TOOL_OPTIONS
              value: >-
                -XX:+UseG1GC
                -Xms512m
                -Xmx1024m
                -XX:MaxDirectMemorySize=192m
                -Xlog:gc*:stdout:time,uptime,level,tags
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
~~~

**Không áp manifest lên production** nếu image/Probe/ServiceAccount/requests chưa được điều chỉnh. `-Xmx1024m` là 1 GiB heap tối đa, **không giới hạn process chỉ 1 GiB**. `MaxDirectMemorySize` cũng không áp với tất cả native libraries.

### 9.3. Ví dụ dự toán một container giới hạn 2 GiB

| Khoản dự toán | MiB | Cách kiểm chứng |
| --- | ---: | --- |
| Heap peak budget (-Xmx) | 1.024 | VM.flags/HeapMXBean/GC logs |
| Direct NIO buffer budget | 192 | BufferPoolMXBean/Netty metrics |
| Metaspace/class budget | 160 | VM.metaspace, ARMS |
| Platform threads/stacks | 96 | Thread count, NMT, -Xss |
| Code cache + GC structures + agents | 176 | NMT, JMX, agent metrics |
| Cache/kernel accounting + small auxiliary work | 128 | cgroup memory.stat |
| **Unallocated safety margin** | **272** | Headroom vs cgroup memory peak |
| **Container hard limit** | **2.048** | memory.max / Pod spec |

Đây là **bài toán capacity planning giả định**, không phải phép cộng những counter đã đo và cũng không bảo đảm từng hạng mục sẽ chỉ dùng đúng số đó. Một phần native footprint phụ thuộc workload và allocator. **Chính thước đo cgroup peak dưới tải thực** quyết định bản dự toán có phù hợp không.

**Nếu app là Netty/gRPC nhiều buffers**, direct budget có thể cần lớn hơn nhiều, khi đó heap hoặc replicas/Pod size phải điều chỉnh. **Nếu app là batch ETL nhiều objects**, heap budget có thể là phần lớn. Không dùng quy tắc “heap luôn 70% Pod memory” cho mọi dịch vụ.

### 9.4. Xmx và MaxRAMPercentage

Với Java 21 HotSpot:

~~~bash
# Cố định heap max trong lab:
java -Xms512m -Xmx1024m -jar app.jar

# Hoặc để heap max phụ thuộc vào giới hạn memory JVM nhìn thấy:
java -XX:MaxRAMPercentage=50 -jar app.jar
~~~

**Hai cách là các lựa chọn**, không nên vừa cấu hình -Xmx cố định rồi mong MaxRAMPercentage vẫn điều chỉnh heap theo Pod limit. `-Xmx` có tính ưu tiên/ghi đè sizing động dựa trên percentage. Container-awareness **-XX:+UseContainerSupport** được bật mặc định trên các bản HotSpot Linux hiện đại, nhưng phải kiểm tra runtime JDK, cgroup version và container metrics mà JVM phát hiện.

Kiểm chứng:

~~~bash
java -XshowSettings:system -version
java -XX:+PrintFlagsFinal -version | grep -E 'MaxHeapSize|UseContainerSupport|MaxRAMPercentage'
jcmd 1 VM.flags
~~~

`XshowSettings:system` cung cấp thông tin môi trường container trên các runtime hỗ trợ; với JDK/vendor không tương thích command có thể không hiện cùng fields. **Đừng suy hệ thống memory.limit bằng cách nhìn kích thước ECS node**.

### 9.5. Xms bằng Xmx có nên dùng?

**-Xms=-Xmx** giúp heap đủ lớn từ đầu và có thể giảm thay đổi committed footprint hoặc warm-up behavior, nhưng:

- Có thể giữ memory/committed footprint cao hơn cần thiết trong workload idle;
- Tăng yêu cầu memory khi nhiều replicas cùng start hoặc rolling update;
- Không tự đảm bảo RSS ngay bằng Xmx, tùy page touching/AlwaysPreTouch;
- Khi Pod memory limit nhỏ, không chừa đủ native headroom.

**-XX:+AlwaysPreTouch** có thể làm JVM chạm memory pages sớm, tăng startup time và RSS ban đầu; chỉ dùng sau khi đo. Với autoscaling/spiky workloads, một heap grow/shrink policy hợp lý có thể tiết kiệm memory; không có câu trả lời chung.

### 9.6. CPU limit thay đổi GC behavior

Một Pod có **CPU limit 500m**, G1 cần concurrent marking/GC worker nhưng ứng dụng đồng thời chịu RPS cao. CPU throttling làm cả GC và request processing chậm:

- GC pauses có thể dài hơn dưới CPU contention;
- ZGC concurrent phases có thể không bắt kịp allocation rate;
- Threads/Netty event loops bị giảm throughput;
- p99 tăng dù heap còn trống.

Nên quan sát **cgroup CPU throttling**, CPU requests/limits, GC worker activity và load. **Tăng -Xmx không chữa CPU throttling**.

### 9.7. Rolling updates, HPA và memory

Nếu deployment có `replicas=10` và `maxSurge=25%`, trong rollout có thể tồn tại khoảng **13 Pods** cùng lúc (làm tròn theo Kubernetes). Tổng memory requests tiềm năng tăng theo số Pods; cần node capacity phù hợp. Mỗi Pod có memory limit riêng; tăng replicas **không làm memory limit một Pod tăng**.

Với HPA:

- Autoscaling theo **memory utilization** có thể sai khi heap committed/RSS giữ cao sau peak nhưng load đã giảm;
- HPA tăng replicas khi memory cao do cache/classloader leak có thể chỉ nhân leak/cost;
- Đặt điều kiện theo request rate/CPU/custom metrics khi phù hợp;
- Kiểm readiness/warm-up và tránh load spike khi nhiều Pods khởi động đồng loạt.

### 9.8. SAE và các môi trường managed

Với **Serverless App Engine (SAE)** hoặc runtime managed khác, UI/spec có thể giới hạn vCPU/RAM và kiểm soát startup params, logging/diagnostic tools khác ACK tự quản.

1. Xác nhận **JDK/vendor/version** đang chạy trong SAE.
2. Xem memory spec thực và **có container memory limit/cgroup không**.
3. Dùng cấu hình JVM mà nền tảng hỗ trợ (`JAVA_TOOL_OPTIONS`/startup command theo docs).
4. Chọn ARMS/application metrics và managed logs để chẩn đoán; không mặc định SSH/jcmd luôn khả dụng.
5. Nếu cần heap dump/JFR, kiểm **diagnostic capability và retention/security policy** của SAE, không tự tin vào writable filesystem.
6. Đo cost per instance/CPU/memory profile và cold start.

**Managed platform không có nghĩa OOM đã được tự giải quyết.** Quota RAM vẫn là tổng memory cần của workload và JDK.

## 10. Alibaba Cloud observability: nối JVM metrics với container và user SLO

### 10.1. ARMS JVM Monitoring đo được gì?

Theo **Alibaba Cloud ARMS JVM Monitoring** (cập nhật năm 2026), JVM monitoring có thể cung cấp:

- **GC instantaneous/cumulative count, duration** (young/full/cycle theo collector);
- **Heap memory**, vùng young/old/eden/survivor khi collector hỗ trợ;
- **Metaspace size**, **non-heap used/committed** và các pools liên quan;
- **Direct buffer usage/size**;
- **JVM thread counts/states**, loaded classes và các chỉ số mở rộng tùy agent version.

Một phần metrics thu bằng **JMX MemoryMXBean/MemoryPoolMXBean/BufferPoolMXBean**, nên **không bao quát** VM thread stacks, toàn bộ JNI allocations hoặc cgroup page-cache/kernel charges. **ARMS heap+non-heap không phải process RSS**.

### 10.2. Một số metric names trong tài liệu ARMS 2026

| Tên metric trong tài liệu | Gợi ý dùng |
| --- | --- |
| `arms_jvm_mem_used_bytes` | Heap/nonheap/pool used theo labels |
| `arms_jvm_mem_committed_bytes` | Committed memory theo pool/area |
| `arms_jvm_mem_max_bytes` | Max khi JVM báo; -1/undefined cần xử lý |
| `arms_jvm_mem_usage_ratio` | Ratio nếu max có ý nghĩa |
| `arms_jvm_gc_total` | GC counts theo type/cause |
| `arms_jvm_threads_count` | Thread state/count |
| `arms_jvm_buffer_pool_used_bytes` | Direct/mapped buffer pool used |
| `arms_jvm_buffer_pool_total_bytes` | Direct/mapped total capacity |
| `arms_class_load_loaded` | Tổng class loading |

Tên label và availability có thể khác **ARMS agent version**; dùng docs/metric explorer của instance để xác nhận trước khi xây alert. Không tự nhân/tính các metrics có area/ID labels chồng nhau.

### 10.3. Đối chiếu ARMS và Prometheus/ACK

~~~mermaid
flowchart LR
    JVM["ARMS Java agent / JMX"] --> J["Heap, Metaspace, GC, Direct, Threads"]
    PROM["ACK Prometheus/cAdvisor/cgroup"] --> C["Container working set/RSS, CPU throttling, OOM"]
    APP["ARMS trace / SLS request logs"] --> S["API p95/p99, errors, throughput"]
    J --> DASH["Unified incident timeline"]
    C --> DASH
    S --> DASH
~~~

Các counters cần nhìn cùng **timestamp, Pod UID/container ID, version, Region/AZ, resource requests/limits và RPS**. Nếu ARMS JVM heap 700 MiB nhưng Prometheus working set 1,8 GiB trong Pod 2 GiB, không kết luận ngay “ARMS lỗi”; scope khác nhau là kỳ vọng.

### 10.4. Memory working set không đồng nghĩa RSS

Trên Prometheus/cAdvisor, `container_memory_working_set_bytes` thường phản ánh memory usage đã loại bớt reclaimable inactive file cache theo implementation, **không phải đơn thuần `VmRSS`**. Nó có thể bao gồm active file cache và các charges khác. Alibaba Cloud cũng cảnh báo ARMS JVM metrics với Prometheus container metrics vốn đo những lượng khác nhau.

Để hiểu Pod gần OOM:

- Xem **memory.current / memory.max** của đúng cgroup;
- Xem `memory.stat` anon/file/slab, page-cache pressure;
- Xem `container_memory_rss`, `working_set` nếu available;
- Xem processes khác trong cùng cgroup;
- Xem `memory.events oom_kill` và Pod lastState.

### 10.5. Kịch bản dashboard điều tra

| Dấu hiệu | Heap/GC ARMS | Metaspace/direct | Container | Giả thuyết |
| --- | --- | --- | --- | --- |
| Heap retention | Post-GC old used tăng | Tương đối ổn định | RSS tăng | Object retention/cache |
| Native/direct leak | Heap ổn định | Direct tăng hoặc NMT Other tăng | RSS tăng | Direct/JNI/native |
| Metaspace leak | Heap ổn định/nhẹ tăng | Metaspace, classes/loaders tăng | RSS tăng | Classloader/proxy |
| Thread leak | Heap gần ổn | Threads tăng | RSS/pids tăng | Executor/platform threads |
| File cache | Heap/native ổn định | Không rõ tăng | memory.stat file tăng | I/O/mmap/cache |
| GC thrash | GC high, old occupancy cao | Tùy | CPU tăng, latency tăng | Heap pressure/allocation |
| CPU throttle | GC duration tăng | Có thể không tăng | CPU throttled tăng | CPU quota nhỏ |
| OOMKilled | Có thể không kịp ghi | Có thể không có snapshot | memory.events + lastState | Container/node memory cap |

### 10.6. Alerting nên đo cả nguyên nhân và tác động

Một bộ alert **minh họa**, cần hiệu chỉnh:

| Signal | Trigger tham khảo | Hành động |
| --- | --- | --- |
| ACK OOMKilled | Bất kỳ sự kiện mới trên production critical Pod | Incident, phân loại node/cgroup |
| Memory working set | >85% limit liên tục 5 phút | Kiểm RSS/cgroup/heap/native trend |
| Heap after-GC | Baseline tăng đều qua nhiều windows | Leak investigation, không vội restart |
| GC pause p99 | Vượt latency budget của dịch vụ | Xem GC logs/JFR |
| Full GC/GC overhead | Tăng mạnh bất thường | Old-gen/humongous/allocation |
| Metaspace/classes | Tăng không plateau sau warm-up | Classloader analysis |
| Direct buffer pool | Tăng sát budget liên tục | Netty/ByteBuffer/JNI |
| Threads/pids | Tăng gần pids.max hoặc system quota | Executor/thread leak |
| Application p99/errors | SLO vi phạm cùng GC/memory anomaly | Ưu tiên user impact |

**Ngưỡng 85% chỉ là gợi ý lab.** Workload có working set dao động/large file cache cần alert dựa trên limit, slope, memory events và reclaimable proportions, không lấy một tỷ lệ chung làm paging rule.

### 10.7. Hạn chế thu thập quá nhiều diagnostics

ARMS agent, JFR, NMT, detailed GC logging và heap dumps **đều có overhead về CPU, RAM, disk hoặc network**. Nếu bật mọi thứ cùng lúc khi Pod chỉ còn 100 MiB headroom, chính diagnostics có thể thúc đẩy OOM. Chọn **least invasive first**, lấy baseline, giới hạn duration và canary khi cần.

## 11. Runbook: phân loại Java OOME, ACK OOMKilled và GC latency

### 11.1. Cây quyết định điều tra

~~~mermaid
flowchart TD
    A["Java latency tăng / restart / memory alert"] --> B{"ACK reports OOMKilled?"}
    B -- "Yes" --> C["Inspect cgroup memory + Pod lastState/events"]
    B -- "No" --> D{"Java OutOfMemoryError in logs?"}
    D -- "Yes" --> E{"OOME type?"}
    D -- "No" --> F{"GC pause/p99 anomaly?"}
    E -- "Java heap space" --> HEAP["Heap post-GC + JFR/heap dump"]
    E -- "Metaspace" --> META["ClassLoader + VM.metaspace"]
    E -- "Direct buffer" --> DIRECT["Buffer pools + Netty + NMT"]
    E -- "Native thread" --> THREAD["Threads + pids/ulimit"]
    C --> G{"Heap pressure explains charge?"}
    G -- "Yes" --> HEAP
    G -- "No" --> NATIVE["RSS/smaps + cgroup stat + NMT"]
    F -- "Yes" --> GC["GC logs + CPU throttling + allocation"]
    F -- "No" --> OTHER["Network/dependencies/locks/CPU or rollout"]
    HEAP --> VERIFY["Fix + controlled load test + SLO check"]
    META --> VERIFY
    DIRECT --> VERIFY
    THREAD --> VERIFY
    NATIVE --> VERIFY
    GC --> VERIFY
    OTHER --> VERIFY
~~~

### 11.2. Bước 1 — Xác nhận Pod nào đã restart và tại sao

Ví dụ với cluster ACK lab:

~~~bash
# Thay namespace / Pod bằng tên thuộc quyền vận hành.
kubectl get pods -n shop-lab -o wide
kubectl describe pod java-memory-lab-abc123 -n shop-lab
kubectl logs java-memory-lab-abc123 -n shop-lab -c app --previous
kubectl top pod -n shop-lab --containers
~~~

Các lệnh chỉ chạy khi có kubeconfig/namespace được phê duyệt; **Pod name là placeholder**. `kubectl top` phụ thuộc metrics-server/monitoring; `--previous` chỉ có logs nếu có previous terminated container. Logs và events có retention ngắn, nên thu thập metadata sớm trước khi rolling/restart xóa dấu vết.

Kiểm trong `kubectl describe`:

~~~text
Last State: Terminated
Reason:     OOMKilled
Exit Code:  137
Restart Count: 4
~~~

**Exit 137** là pattern thường thấy khi tiến trình bị SIGKILL; **không đủ** để kết luận duy nhất là OOMKilled nếu thiếu reason/events/cgroup/kernel logs. Một process bị kill bằng tay cũng có thể có exit 137.

### 11.3. Bước 2 — Đo đúng memory của container

Nếu Pod vẫn sống và runtime là cgroup v2:

~~~bash
kubectl exec -n shop-lab java-memory-lab-abc123 -c app -- \
  cat /sys/fs/cgroup/memory.current
kubectl exec -n shop-lab java-memory-lab-abc123 -c app -- \
  cat /sys/fs/cgroup/memory.max
kubectl exec -n shop-lab java-memory-lab-abc123 -c app -- \
  cat /sys/fs/cgroup/memory.events
~~~

Phần `cat` có thể không tồn tại trong minimal/distroless images; không biến nó thành yêu cầu nới quyền root. Đọc container metrics qua **ACK/Managed Service for Prometheus** thay thế khi không exec được. Với cgroup v1/kernel khác, điều chỉnh commands.

### 11.4. Bước 3 — Ghi JVM flags đúng của Pod đang gặp lỗi

~~~bash
jcmd 1 VM.command_line
jcmd 1 VM.flags
jcmd 1 GC.heap_info
jcmd 1 VM.metaspace basic
~~~

**Không mặc định JVM process là PID 1**. Nếu jcmd không có trong image, dùng JDK debug tooling an toàn theo quy trình công ty hoặc dựa vào ARMS/JFR/GC logs đã bật trước. Không nên cài tool tùy tiện trong container đang chạy production.

### 11.5. Bước 4 — Phân loại các lỗi

| Triệu chứng | Phải điều tra | Chưa nên làm |
| --- | --- | --- |
| `OutOfMemoryError: Java heap space` | Post-GC old live set, retained objects, cache/queues | Tăng Pod limit vô hạn |
| `OutOfMemoryError: GC overhead limit exceeded` | GC có làm việc gần liên tục nhưng giải phóng ít, live data vừa/sát heap | Tắt UseGCOverheadLimit chỉ để che lỗi |
| `OutOfMemoryError: Metaspace` | Class loader count, new generated classes, MaxMetaspaceSize | Tăng metaspace mãi |
| `OutOfMemoryError: Direct buffer memory` | BufferPool, Netty refcount, MaxDirectMemorySize | Tăng Xmx lên mức cao hơn |
| `OutOfMemoryError: unable to create native thread` | Platform threads/pids.max/ulimit/-Xss | Đặt thread pool unbounded |
| **ACK OOMKilled** không có Java stacktrace | Cgroup limit/anon/file, RSS, native, kernel OOM | Mong HeapDumpOnOutOfMemoryError sẽ luôn có file |
| GC pause p99 cao, heap chưa đầy | CPU throttling, mixed/full GC, safepoint, allocation | Đổi sang ZGC lập tức |
| ARMS heap ổn nhưng RSS tăng | Direct/JNI/metaspace/thread/file cache | Kết luận app không leak |
| Page cache tăng khi OSS upload | File I/O/mmap/disk cache accounting | Cộng page cache vào Java heap leak |

### 11.6. Bước 5 — Ghi lại timeline chung

Một bản ghi incident tốt có các điểm:

~~~text
UTC:                 2026-11-29 09:00:00Z
Region / AZ:         approved-lab / zone-a
Service + version:   checkout-service / image-digest
JDK build:           21.x / vendor info
GC:                  G1 / JVM flags
Pod:                 namespace + Pod UID + container ID
Pod memory limit:    2048 MiB
Heap max:            1024 MiB
Heap used after GC:  690 MiB
Container current:   1930 MiB
RSS:                 1580 MiB
Native tracking:     summary enabled, baseline from warm-up
ARMS p99:            850 ms → 2900 ms
Restart reason:      OOMKilled
~~~

**Số liệu giả lập.** Thêm thời điểm deploy, HPA scale, traffic changes, RDS/Tair latency, JVM GC events, Direct Buffer, classes, threads và GC CPU. Đồng bộ timestamps UTC; tránh quy kết lỗi cho GC khi thực ra RDS p99 tăng cùng thời điểm.

### 11.7. Bước 6 — Xếp ưu tiên từ least invasive tới high-impact

1. ARMS/CloudMonitor/Prometheus/SLS trends, logs, events.
2. JVM flags, heap pool/threads JMX, `jcmd VM.native_memory summary` nếu NMT đã bật.
3. Một JFR recording ngắn trên **canary** hoặc ứng dụng được duyệt.
4. `jcmd VM.metaspace show-loaders` hoặc NMT diff chi tiết nếu có dấu hiệu phù hợp.
5. `GC.class_histogram` / heap dump khi cần và đã đánh giá pause/disk/PII.
6. Native allocator / JNI profiling hoặc `smaps_rollup` khi JVM tools không đủ.
7. Chỉ sau đó thay đổi Xmx/GC/native caps với canary + rollback.

**Đừng chạy đồng thời ba công cụ high-impact trên Pod đang sát memory limit**. Việc thu diagnostic cũng có thể làm kết quả điều tra thay đổi.

### 11.8. Bước 7 — Mitigation và root-cause fix

Mitigation có thể bao gồm:

- Giảm concurrency/in-flight payload size, batch/pagination, tốc độ tạo object;
- Giảm cache capacity hoặc đặt TTL; thận trọng với tác động cache miss lên Tair/RDS;
- Throttle ingress bằng MSE Gateway/ALB/application khi data plane đang quá tải;
- Tăng Pod memory **tạm thời** nếu node capacity/cost cho phép và có evidence;
- Đưa pod bị nghi ngờ khỏi traffic rồi lấy diagnostics bằng traffic an toàn;
- Rollback release vừa thêm memory regression;
- Fix buffer release/classloader lifecycle/unbounded executor;
- Dọn orphan resources theo policy sau incident.

**Không xóa Pod/rollout liên tục trước khi thu dấu vết nếu lỗi đang tái diễn**, nhưng cũng không cố giữ Pod gây ảnh hưởng khách hàng bằng mọi giá. Cân nhắc availability và điều phối incident.

### 11.9. Tiêu chí đóng incident

Không tuyên bố “đã hết lỗi” chỉ vì một Pod restart và memory tạm giảm. Cần xác minh:

1. p95/p99 API và error rate trở về SLO dưới tải tương đương.
2. Heap post-GC/metaspace/direct/native/cgroup growth trở lại plateau.
3. OOMKilled/restarts không còn qua một số chu kỳ traffic/rollout có ý nghĩa.
4. GC pause distribution/CPU throttling ổn định.
5. NMT/JFR/heap dump evidence xác nhận fix nguyên nhân hoặc có mitigation tạm và owner.
6. Memory requests/limits và HPA capacity còn hợp lý cho peak.
7. Không có dump/JFR file chứa secrets nằm ở đường dẫn/quyền chưa được bảo vệ.
8. Có postmortem, test regression, alert và kế hoạch rollback/roll-forward rõ.

## 12. Bảo mật, độ tin cậy và chi phí của việc tối ưu bộ nhớ

### 12.1. Memory diagnostics là dữ liệu nhạy cảm

Heap dump/JFR/thread dump có thể chứa:

- HTTP headers, access tokens, cookie/session IDs;
- Customer records, SQL query parameters, cached responses;
- Runtime system properties, file paths và environment variables;
- Class names, code paths và internal service endpoints;
- Native stacks có thông tin thư viện hoặc cấu hình nhạy cảm.

**Yêu cầu vận hành:** role-based access (RAM/Kubernetes RBAC), secure collection, encryption at rest/in transit, retention TTL, incident audit, redact trước khi chia sẻ. Nếu chuyển dumps sang OSS, dùng **private bucket, KMS/SSE và least-privilege role**. Không tải dump chứa production PII lên dịch vụ công cộng hoặc dán raw vào issue tracker.

### 12.2. JMX/Actuator và remote diagnostics

Với Spring Boot Actuator:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      probes:
        enabled: true
~~~

Đây là **application.yaml fragment**; `prometheus` endpoint cần Micrometer Prometheus registry dependency, và **phải được hạn chế bằng network/RBAC/auth** theo môi trường. Không expose `/actuator/heapdump`, `/actuator/env` hoặc JMX remote debug cổng public. Endpoint `/actuator/prometheus` cũng có thể lộ hostnames/versions/labels.

**Liveness không nên fail chỉ vì heap đã tăng hoặc một downstream chậm**: nếu toàn bộ Pods restart cùng lúc sẽ gây retry storms và cold starts, làm lỗi nặng hơn. Readiness có thể giảm nếu process thực sự không phục vụ được theo business SLO, nhưng phải có hysteresis để tránh flapping.

### 12.3. Chi phí ECS/ACK/SAE không chỉ là Xmx

| Quyết định | Lợi ích | Chi phí/trade-off |
| --- | --- | --- |
| Tăng memory limit/requests | Hạ OOM risk, nhiều heap/native headroom | Node scheduling/cost tăng; có thể mất density |
| Tăng Xmx trong cùng Pod | Ít heap pressure nếu live set lớn | Ít headroom direct/native, OOMKilled risk |
| Thêm replicas | Giảm per-instance load nếu phân phối tốt | Tổng CPU/RAM, RDS connections, network, ARMS/SLS |
| ZGC để giảm pauses | Có thể cải thiện tail latency | CPU/GC footprint/throughput trade-off |
| Detailed GC logs | Chi tiết sự kiện, dễ tìm Full GC | SLS ingestion, disk, parsing/retention |
| NMT detail | Native categories/callsites | 5–10% overhead tham khảo, runtime/disk diagnostics |
| JFR profile | Allocation/stacks/GC/cpu insights | CPU, disk, privacy |
| Heap dump | Retained objects/GC roots | High impact, PII, storage nhiều GB |
| Cache thêm trong JVM | Giảm RDS/Tair/network | Heap pressure, GC/p99 và Pod size |
| Cache chuyển Tair | Chia sẻ cache, giảm heap | Network latency/managed service billing |

### 12.4. Tính chi phí trên một đơn vị kết quả

Thay vì chỉ chọn instance “rẻ nhất mỗi giờ”, xem:

\[
\mathrm{Cost\ per\ 1000\ successful\ requests}
=
\frac{\mathrm{total\ cost\ in\ window}}
{\mathrm{successful\ requests\ in\ window}}
\times 1000.
\]

Đối với batch workload, dùng **cost per job hoặc per GiB processed**. Tổng chi phí nên gồm compute/ACK nodes/SAE, ARMS/SLS, disk/OSS dumps, traffic egress và chi phí downtime/incident.

Một cấu hình ZGC làm p99 giảm 30% nhưng CPU cost tăng 70% có thể có giá trị với payment latency SLO cực gắt, nhưng có thể không phù hợp một background ETL job. Quyết định phải gắn **business SLO + cost budget**, không chỉ GC log.

### 12.5. Quy trình change management cho JVM flags

Trước production:

1. Ghi **JDK vendor/build/version**, garbage collector hiện tại, Pod size/CPU limit.
2. Lưu JVM flags hiện hành từ running process, không chỉ từ manifest Git.
3. Có baseline cùng traffic trong 30–60 phút hoặc đủ chu kỳ peak/job.
4. Sửa **một nhóm giả thuyết** mỗi lần: heap sizing **hoặc** GC choice **hoặc** native buffers, tránh thay mọi flags đồng thời.
5. Canary 1–2 replicas hoặc phần nhỏ traffic đủ đại diện.
6. Quan sát memory peak, GC p99, application p99, OOMKilled/restarts, CPU throttling và cost.
7. Rollback theo container image digest/manifest/config nếu SLO regress.
8. Kiểm memory dump/JFR/GC log retention sau canary.

**Không nâng JDK major, đổi GC và giảm memory limit cùng lúc** rồi cố gắng suy nguyên nhân khi có regress.

## 13. Case studies: cùng là “memory tăng” nhưng năm nguyên nhân khác nhau

### 13.1. Case A — Heap retention do unbounded cache

Giả định **inventory-service** trên ACK, Java 21 G1, Pod limit 2 GiB, Xmx 1 GiB. Sau khi phát hành tính năng cache stock snapshots:

| Thời điểm sau deploy | Old/heap used sau GC | Direct pool | Container working set | GC pause p99 |
| --- | ---: | ---: | ---: | ---: |
| 10 phút | 360 MiB | 64 MiB | 880 MiB | 25 ms |
| 30 phút | 530 MiB | 64 MiB | 1.050 MiB | 47 ms |
| 60 phút | 770 MiB | 65 MiB | 1.380 MiB | 130 ms |
| 90 phút | 940 MiB | 65 MiB | 1.620 MiB | 500 ms |

**Số liệu giả lập**, không phải production benchmark. Cache đang giữ references tới mỗi `SKUId` cũ mà không TTL/size bound.

**Cách chẩn đoán:**

1. ARMS thấy old/heap post-GC baseline tăng, không chỉ spike trước GC.
2. G1 logs thấy mixed/Full GC thường hơn, reclaim không đạt như trước.
3. JFR allocation cho thấy create cache entries và Byte arrays;
4. Heap dump/MAT tìm `ConcurrentHashMap` giữ phần lớn retained heap, GC roots là static singleton;
5. So RPS/cache cardinality trước–sau;
6. Đặt bounded cache theo **entry count/weight + TTL**, tránh giữ mọi SKU vĩnh viễn;
7. Kiểm thử dưới tải 2–3 giờ, old used plateau, p99 phục hồi.

**Biện pháp sai:** đổi collector sang ZGC để xóa memory leak. GC không được phép thu hồi objects vẫn reachable.

### 13.2. Case B — Heap ổn định nhưng ACK báo OOMKilled

Giả định **media-service** nhận file qua Netty/gRPC, ghi OSS và stream chunks. Pod 2 GiB, Xmx 1 GiB.

| Metric | Trước sự cố | Gần OOM |
| --- | ---: | ---: |
| Heap post-GC used | 590 MiB | 630 MiB |
| Heap committed | 830 MiB | 840 MiB |
| ARMS direct pool used | 160 MiB | 600 MiB |
| NMT Class/Code/Thread committed | 260 MiB | 270 MiB |
| cgroup memory.current | 1.350 MiB | 2.040 MiB |
| memory.events oom_kill | 0 | 1 |
| Java OOME stacktrace | Không | Không |
| Pod lastState | Running | OOMKilled |

**Không kết luận 2.040 MiB - (840+600+270) = 330 MiB chính xác là JNI leak**, vì NMT/ARMS/cgroup metrics không cùng scope và có page cache/shared pages.

Giả thuyết mạnh là native/direct buffer pressure:

1. Request concurrency và in-flight streaming tăng;
2. Direct pool used tăng cùng thời gian;
3. Kiểm Netty allocator/leak detection theo version trong lab;
4. Kiểm code `ByteBuf.release()`/resource lifecycle sau error/cancel;
5. Kiểm payload cap, backpressure, HTTP/OSS client pool;
6. Kiểm `memory.stat anon/file` để loại cache/mmap khác;
7. Giảm unbounded buffering, dùng bounded streaming và proper release;
8. Đo lại memory peak và throughput trước khi giảm Pod limit.

**Biện pháp sai:** tăng Xmx từ 1 GiB lên 1,5 GiB trong cùng Pod limit 2 GiB. Điều đó làm **native headroom nhỏ hơn**.

### 13.3. Case C — Metaspace/classloader leak sau mỗi lần reload

Giả định **rule-evaluator-service** biên dịch expression thành Java classes cho mỗi quy tắc nhập từ nội bộ:

~~~text
After boot:
  Metaspace used       140 MiB
  Loaded classes       20,000
  ClassLoaders            120

After 200 reloads:
  Metaspace used       480 MiB
  Loaded classes       85,000
  ClassLoaders          2,100

After 500 reloads:
  Metaspace used       760 MiB
  Loaded classes      160,000
  ClassLoaders          5,500
~~~

Số liệu giả lập. Process có thể ném **OutOfMemoryError: Metaspace** nếu chạm max hoặc native resource pressure, trong khi object heap chưa đầy.

**Điều tra:**

- ARMS Metaspace/loaded classes tăng liên tục sau mỗi reload;
- `jcmd VM.metaspace show-loaders` cho thấy nhiều loaders còn sống;
- Heap dump tìm `ThreadLocal` hoặc static map giữ classloader;
- Kiểm việc register/deregister listeners, stop executor threads;
- Sửa lifecycle: reuse compiled classes, cache bounded hoặc unload classloader/threads khi rule thay.

**Biện pháp sai:** chỉ tăng `-XX:MaxMetaspaceSize` để app chạy lâu hơn. Không loại bỏ references giữ classloader.

### 13.4. Case D — CPU throttling làm GC pause cao, heap không leak

Giả định **order-service** Pod limit 500m CPU, 2 GiB RAM; sau khi tăng RPS 3 lần:

- Heap after-GC dao động ổn định 500–650 MiB;
- GC pause p99 từ 20 ms lên 130 ms;
- CPU throttling ratio tăng cao;
- Request latency p99 tăng 3 lần;
- No OOME/OOMKilled; native memory ổn định.

**Kiểm chứng**:

1. So pod CPU throttled periods/time với GC pauses;
2. Xem request thread runnable/blocked, JFR CPU allocation;
3. Chạy benchmark cùng workload với CPU limit 2 cores và **cùng heap**;
4. Nếu GC p99 và API p99 giảm khi CPU headroom tăng, nguyên nhân chính có thể là CPU contention;
5. Dùng sizing/HPA/request policy phù hợp, tối ưu allocation nếu hot path thực sự tạo nhiều objects.

**Biện pháp sai:** thêm `-XX:MaxGCPauseMillis=5` để “ép GC 5 ms”. G1 goal là soft, collector vẫn cần CPU.

### 13.5. Case E — Memory tăng do page cache chứ không phải Java object leak

Giả định service batch đọc rất nhiều file được mount qua NAS hoặc dùng mmap cho index:

- ARMS heap/direct pool gần như phẳng;
- NMT summary không tăng nhiều;
- cgroup `memory.stat file` tăng theo số byte I/O;
- cgroup `memory.current` tăng; `memory.stat anon` ổn định;
- RSS có thể có thêm file-backed resident pages (mmap) tùy access pattern.

Hành động:

1. Xác minh reclaimable inactive file pages, pressure/oom events.
2. Kiểm mmap lifecycle và file handles;
3. Đo lại sau khi workload I/O kết thúc và cache reclaim;
4. Giới hạn file-reading concurrency/buffer sizes nếu cache pressure nguy hiểm;
5. Không khẳng định “JVM leak” chỉ vì working set tăng.

### 13.6. Bảng chọn công cụ nhanh theo dấu hiệu

| Trường hợp | Công cụ đầu tiên | Sau đó nếu chưa đủ |
| --- | --- | --- |
| Heap after-GC tăng | ARMS heap/GC + allocation JFR | Heap dump + MAT dominators |
| Full GC và p99 tăng | GC unified logs + CPU | JFR allocation, heap dump |
| Metaspace/classes tăng | ARMS Metaspace + VM.metaspace | Heap dump GC roots/ClassLoader |
| Direct pool tăng | BufferPoolMXBean + Netty metrics | NMT, native allocator |
| Thread count tăng | ThreadMXBean + Thread.print | pids.max, heap retaining threads |
| RSS tăng nhưng JVM counters ổn | cgroup stat + smaps_rollup | NMT diff/native profiler |
| OOMKilled không Java OOME | Pod events + memory.current/events | Node kernel logs, ARMS/traces |
| CPU throttle + GC pauses | Prometheus CPU throttling + GC logs | Re-benchmark CPU requests/limits |

### 13.7. Kết luận từ các ca

**Triệu chứng chung không xác định nguyên nhân.** Một Pod có thể memory cao vì live heap, native buffers, class metadata, stacks, file cache hoặc sự cộng hưởng. Cùng một hành động “tăng Xmx” có thể giúp Case A tạm thời nhưng làm Case B tệ hơn; “giảm Xmx” có thể chừa native headroom trong Case B nhưng gây Java heap OOME trong Case A. Quyết định cần **hai nguồn độc lập: JVM metrics và OS/cgroup metrics**, thêm business SLO.

## 14. Bài thực hành tổng hợp: đo và tối ưu JVM memory có kiểm soát

### 14.1. Môi trường và phạm vi

Học viên được giao một ứng dụng Java/Spring Boot giả định triển khai trên **Alibaba Cloud ACK hoặc ECS**, có API đọc dữ liệu từ RDS/Tair và ghi OSS. Bài thực hành gồm hai lớp:

**Lớp A – offline/lab JVM:** chạy một Java program nhỏ có cấp phát **bounded**, thu GC logs/JFR/NMT, không cần cloud account hoặc AccessKey.

**Lớp B – Alibaba Cloud tùy chọn:** xem ARMS, ACK/Prometheus và cgroup metrics của **namespace lab đã được cấp quyền**. Không tạo/tắt/xóa ECS hay thay Pod production chỉ để minh họa OOM.

| Điều kiện | Thiết lập minh họa |
| --- | --- |
| OS | Linux development VM/container hoặc ECS lab |
| Java | OpenJDK/HotSpot 21 JDK (có javac/jcmd/JFR) |
| GC baseline | G1 |
| Xmx offline | 128 MiB (chỉ program giới hạn nhỏ bên dưới) |
| Direct memory test | Tối đa khoảng 8 MiB |
| NMT | summary trong run đo riêng |
| Recording window | 30–60 giây |
| ACK lab | Pod 2 GiB limit, chỉ khi được cấp quyền |
| Cloud costs | **Không bắt buộc phát sinh** để hoàn thành offline |
| Secrets/PII | **Không sử dụng dữ liệu thật** |

**Không chạy stress tests vô hạn/đẩy JVM vào OOM trên máy dùng chung.** Những kịch bản OOME/OOMKilled trong câu hỏi có thể phân tích từ fixtures giả lập; bài này **không yêu cầu cố tình kill Pod**.

### 14.2. Nhiệm vụ A — Chuẩn bị baseline và mục tiêu

Ghi:

~~~text
Application name:
JDK vendor / version:
GC selected:
Pod/ECS memory and CPU limit:
Xms / Xmx / MaxRAMPercentage:
MaxDirectMemorySize:
NativeMemoryTracking:
ARMS agent version:
Expected RPS and traffic mix:
SLO p95/p99:
Allowed diagnostic overhead:
Owner and cleanup date:
~~~

Giả định **p99 API phải dưới 500 ms** ở 100 requests/s trong lab; đó không phải Alibaba Cloud SLA. Mục tiêu là giảm pause/memory mà vẫn giữ business correctness.

### 14.3. Nhiệm vụ B — Tạo Java program bounded

Ví dụ file **MemoryFootprintLab.java** trong project thực hành riêng, không phải file cần tạo bởi Worker STEP 4:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;

public final class MemoryFootprintLab {
    public static void main(String[] args) throws Exception {
        List<byte[]> heapBlocks = new ArrayList<>();
        List<ByteBuffer> directBlocks = new ArrayList<>();

        // 32 * 256 KiB = 8 MiB heap payload (bounded).
        for (int i = 0; i < 32; i++) {
            heapBlocks.add(new byte[256 * 1024]);
        }

        // 8 * 1 MiB = 8 MiB direct NIO buffer capacity (bounded).
        for (int i = 0; i < 8; i++) {
            ByteBuffer direct = ByteBuffer.allocateDirect(1024 * 1024);
            direct.put(0, (byte) i);
            directBlocks.add(direct);
        }

        MemoryMXBean bean = ManagementFactory.getMemoryMXBean();
        print("after allocation", bean.getHeapMemoryUsage());

        // Chừa thời gian ngắn để người học đọc jcmd/JFR trong lab.
        Thread.sleep(30_000);

        heapBlocks.clear();
        directBlocks.clear();
        print("after releasing references", bean.getHeapMemoryUsage());
        Thread.sleep(15_000);
    }

    private static void print(String stage, MemoryUsage heap) {
        System.out.printf("%s: used=%d committed=%d max=%d%n",
            stage, heap.getUsed(), heap.getCommitted(), heap.getMax());
    }
}
~~~

**Không gọi `System.gc()` như một phép đo bắt buộc.** Sau `clear()`, bộ nhớ chỉ *eligible* để thu hồi; heap used/RSS có thể chưa giảm ngay. Buffer allocations còn chịu cleaner/GC lifecycle của JDK; không suy memory leak khi clear refs mà memory không giảm ngay.

### 14.4. Nhiệm vụ C — Compile/run program và ghi GC log

~~~bash
javac MemoryFootprintLab.java
java \
  -Xms32m -Xmx128m \
  -XX:+UseG1GC \
  -XX:NativeMemoryTracking=summary \
  -Xlog:gc*,safepoint:stdout:time,uptime,level,tags \
  MemoryFootprintLab
~~~

Với heap 128 MiB, program chỉ giữ khoảng 8 MiB byte arrays cộng objects nhỏ và 8 MiB direct. **Không có lời hứa tuyệt đối rằng nó luôn dùng đúng 16 MiB** vì JVM bootstrap/class metadata/GC overhead còn có chi phí riêng.

Yêu cầu:

- Ghi Java version, chosen GC, heap max và NMT enabled.
- Xem GC log có young pauses, thời gian pause bao nhiêu.
- Xem `after allocation` và `after releasing references`.
- Phân biệt Java heap used với direct buffer capacity.

### 14.5. Nhiệm vụ D — Đo jcmd khi program đang chạy

Trong terminal khác, lấy PID từ `jcmd -l` (không lấy PID người khác):

~~~bash
jcmd -l
jcmd 12345 VM.flags
jcmd 12345 GC.heap_info
jcmd 12345 VM.native_memory summary scale=MB
jcmd 12345 VM.metaspace basic
jcmd 12345 Compiler.codecache
~~~

**12345 là PID giả phải thay**. Cân nhắc thời gian program chỉ chạy ~45 giây; có thể tăng sleep một chút trong lab nếu cần, không biến thành infinite process. NMT từ startup đã bật nên `VM.native_memory` hoạt động.

Ghi rõ reserved/committed cho Heap, Class, Thread và Code. Không cộng mọi reserved để suy RSS.

### 14.6. Nhiệm vụ E — Baseline/diff Native Memory Tracking

Trong một phiên lab mới hoặc khi program còn chạy đủ lâu:

~~~bash
jcmd 12345 VM.native_memory baseline
# Ghi nhận sau thao tác allocation hoặc warm-up tiếp theo:
jcmd 12345 VM.native_memory summary.diff scale=MB
~~~

Diễn giải **chênh lệch từ baseline**, không so hai environments có JVM flags khác nhau. Tạo baseline sau warm-up khi có chương trình server sống lâu hơn; lab rất ngắn không đảm bảo có meaningful native memory trend.

### 14.7. Nhiệm vụ F — BufferPoolMXBean trong Java

Thêm đoạn in buffer pools vào program lab:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
    ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
        "pool=%s count=%d used=%d capacity=%d%n",
        pool.getName(), pool.getCount(),
        pool.getMemoryUsed(), pool.getTotalCapacity());
}
~~~

Đây là **fragment đặt trong method** (không dán import giữa body của file Java). So direct buffer capacity trước/sau allocation, kiểm `pool.getMemoryUsed()` đôi khi khác `totalCapacity` do allocator accounting.

**BufferPoolMXBean chỉ phản ánh buffer pools do JVM/JDK expose**, không đo toàn bộ native libraries/JNI.

### 14.8. Nhiệm vụ G — JFR allocation/GC recording

Trong lần chạy có chương trình sống đủ lâu:

~~~bash
jcmd 12345 JFR.start name=memory-lab settings=profile \
  duration=30s filename=/tmp/memory-lab.jfr
jcmd 12345 JFR.check
~~~

Mở JFR bằng **JMC**. Chụp thông tin allocation samples, GC pauses, thread activity, code load; không cần mở remote JVM diagnostic port. `-Xlog:gc*` và JFR đo hai góc nhìn khác nhau, cần gắn timestamp.

### 14.9. Nhiệm vụ H — Heap histogram/dump: tùy chọn và có điều kiện

Chỉ ở program bounded đã xác nhận:

~~~bash
jcmd 12345 GC.class_histogram
jcmd 12345 GC.heap_dump /tmp/memory-lab.hprof
~~~

Những lệnh này có **high impact**; dù lab nhỏ vẫn cần đủ disk và không chứa dữ liệu thực. Với project thực, heap dump có thể lớn hơn heap used; không dùng dung lượng dump làm phép đo chính xác của live heap.

Yêu cầu: tìm `[B`, `java.nio.DirectByteBuffer` hoặc các wrapper classes trong histogram, giải thích tại sao direct payload không hoàn toàn là Java heap bytes.

### 14.10. Nhiệm vụ I — Phân tích một biểu đồ metaspace giả lập

Cho chuỗi số:

| Giờ | Metaspace used | Loaded classes | ClassLoader count |
| --- | ---: | ---: | ---: |
| 09:00 | 130 MiB | 18.000 | 90 |
| 10:00 | 180 MiB | 25.000 | 220 |
| 11:00 | 260 MiB | 40.000 | 600 |
| 12:00 | 390 MiB | 65.000 | 1.400 |

Hãy trả lời:

1. Class loading tăng có **chắc chắn leak** không? Vì sao cần traffic/reload context?
2. `VM.metaspace show-loaders` giúp gì?
3. GC roots của classloader nằm ở heap hay native metadata?
4. Vì sao không đặt MaxMetaspaceSize lớn gấp 10 để coi đã fix?

### 14.11. Nhiệm vụ J — Phân tích OOMKilled từ fixture ACK

Cho dữ liệu giả:

~~~text
Pod container limit:        2048 MiB
OOM event:                  true
Heap used after GC:         720 MiB
Heap max:                  1024 MiB
Direct buffer pool used:    580 MiB
Metaspace committed:        170 MiB
Thread count:               600
cgroup memory.current:     2046 MiB
memory.stat file:           160 MiB
Exit:                       137, reason OOMKilled
~~~

Yêu cầu:

- Giải thích vì sao heap dump có thể không tồn tại.
- Đề xuất **ba nguồn chứng cứ** ngoài heap.
- Tính sơ bộ upper-bound stack reservation theo -Xss (nếu biết), nhưng **không gọi nó là RSS chính xác**.
- Giải thích rủi ro của việc tăng Xmx lên 1536 MiB trong Pod vẫn 2048 MiB.

### 14.12. Nhiệm vụ K — Budget 2 GiB

Dựa vào bảng mục 9.3, đề xuất budget mới nếu workload cần direct buffer lên 320 MiB nhưng Pod limit giữ 2048 MiB. Học viên có thể:

- Giảm Xmx nếu live-set/GC performance cho phép;
- Giảm direct buffering bằng streaming/backpressure hoặc per-connection caps;
- Tăng container limit **chỉ khi** benchmark cho thấy thực sự cần và ngân sách cho phép;
- Giảm thread count/stack overhead;
- Cân đối lại margin, **không bỏ safety margin xuống 0**.

Nộp bảng các khoản MiB và metric dùng để kiểm chứng. Không chỉ đưa “heap=70%” mà thiếu số đo.

### 14.13. Nhiệm vụ L — So sánh G1 và ZGC trên JDK 21

Nếu môi trường có JDK 21 hỗ trợ Generational ZGC, chạy cùng memory program hoặc một Spring Boot lab với:

~~~bash
# Baseline:
java -XX:+UseG1GC -Xmx128m MemoryFootprintLab

# Benchmark ZGC chỉ khi JDK hỗ trợ; có thể cần heap/headroom lớn hơn.
java -XX:+UseZGC -XX:+ZGenerational -Xmx128m MemoryFootprintLab
~~~

**Đoạn 128m chỉ là smoke test JVM flags, KHÔNG phải benchmark công bằng cho production ZGC**: một heap rất nhỏ có thể không phù hợp với ZGC. Muốn kết luận về performance phải dùng heap và CPU budget thực tế, RPS đủ lâu, p99, allocations, RSS và cost. Nếu JVM báo unsupported flags hoặc không khởi động, ghi **NOT SUPPORTED** thay vì tùy tiện bỏ flag rồi so với chế độ collector khác.

### 14.14. Nhiệm vụ M — ARMS/ACK tương quan dashboard (tùy chọn cloud)

Nếu có ACK/ARMS lab được cấp phép:

1. Xem namespace/Deployment/Pod versions và CPU/memory requests/limits.
2. Trong ARMS → Application Monitoring → JVM Monitoring, xem heap/metaspace/direct/GC/threads.
3. Trong Managed Service for Prometheus/ACK Monitoring, xem working set, RSS, CPU throttling, restart/OOM events.
4. Chọn một request endpoint synthetic có RPS được giới hạn, xem p95/p99 của ARMS.
5. Align timestamps/Pod UID/trace ID và giải thích vì sao số liệu JVM và Pod khác nhau.
6. Không bật JVM attach debug hoặc download heap dump production nếu chưa được duyệt.

Nếu không có account/role/ARMS, nộp **dashboard layout với dữ liệu giả lập** và đánh dấu **NOT RUN** cho cloud test, không tuyên bố đã đo live.

### 14.15. Nhiệm vụ N — Đánh giá chi phí và vận hành

Lập bảng:

| Phương án | Memory request/limit | GC p99 dự kiến | CPU/RPS | Chi phí ước tính | Giả thuyết |
| --- | --- | --- | --- | --- | --- |
| Baseline G1 | 1.5/2 GiB | Điền | Điền | Điền | Số đo |
| Giảm allocations | 1.5/2 GiB | Điền | Điền | Điền | Code fix |
| Tăng heap/Pod | 2/3 GiB | Điền | Điền | Điền | Chỉ nếu live set lớn |
| Đổi ZGC | 1.5/2 GiB hoặc size phù hợp | Điền | Điền | Điền | CPU/memory trade-off |
| Giảm native buffering | 1.5/2 GiB | Điền | Điền | Điền | Buffer pooling/backpressure |

**Không tự bịa một giá Alibaba Cloud theo GiB**: giá phụ thuộc Region, ECS/ACK/SAE SKU, billing model, node capacity, ARMS/SLS và traffic. Nếu chưa có pricing calculator, ghi “estimate pending” với giả định rõ.

### 14.16. Nhiệm vụ O — Kiểm chứng và cleanup

Trước khi kết thúc:

- So GC logs/JFR/heap/NMT từ cùng test workload và version.
- Ghi **heap after-GC, metaspace trend, direct pool, RSS, cgroup peak, GC STW p99, API p99**.
- Không gọi kết quả PASS nếu memory giảm nhưng API success rate cũng giảm.
- Dừng chương trình test; dọn JFR/HPROF/GC files an toàn theo retention.
- Thu hồi quyền debug temporary/temporary ECS resources nếu có (chỉ resources thuộc quyền).
- Không xóa shared ACK namespace/MSE/ARMS data của đội khác.
- Ghi nhận những thử nghiệm **NOT RUN** để tránh nhầm mô phỏng với benchmark live.

### 14.17. Báo cáo cần nộp

| Deliverable | Điều kiện đạt |
| --- | --- |
| Architecture | JVM memory regions → cgroup/Pod accounting |
| JVM metadata | Vendor/JDK/GC/flags, Xmx, Pod memory/cpu limits |
| GC evidence | Logs/JFR cùng timestamp, pause/throughput interpretation |
| Heap analysis | Used vs committed vs max, post-GC trend |
| Metaspace | Classloader/classes trends, VM.metaspace interpretation |
| Native memory | NMT summary/diff, limitations và direct buffers |
| Container | RSS/memory.current/stat/events, OOMKilled khác Java OOME |
| Sizing | Memory budget có margin, không cộng trùng counters |
| Observability | ARMS + Prometheus + SLS business SLO |
| Safety | Không secrets/PII, không stress prod |
| Cost | Tác động requests/limits, replicas, diagnostics |
| Verification | Same workload before/after, explicit PASS/NOT RUN |

**Đạt mục tiêu khi phân loại đúng nguyên nhân, có dữ liệu kiểm chứng và đề xuất thay đổi an toàn**. Không đạt nếu chỉ chạy `jcmd` rồi kết luận cứ tăng Xmx hoặc giảm -Xss là đủ.

## 15. Những sai lầm phổ biến khi tối ưu JVM memory

| Sai lầm | Hậu quả | Hướng đúng |
| --- | --- | --- |
| Xem heap used là toàn bộ RAM JVM | Không thấy direct/JNI/metaspace/stacks | Kết hợp JMX, RSS, cgroup, NMT |
| Xem NMT reserved = RAM thật | Dự toán cao giả vì virtual address space | Phân biệt reserved/committed/RSS |
| Cộng NMT total committed + Java heap committed | Đếm trùng heap | Hiểu các vùng đã được NMT bao gồm |
| ARMS heap + non-heap = process RSS | Bỏ qua native stacks/JNI/file caches | Đọc cgroup and process metrics |
| Container working set là chính xác VmRSS | Scope/cgroup/cache khác nhau | Phân tích memory.current/stat/smaps |
| Heap used trước GC cao → leak | Có thể chỉ là garbage chưa thu | So post-GC trend dưới cùng workload |
| Young GC count cao → GC xấu | Có thể allocation bình thường với pauses ngắn | Đo p99, CPU, throughput |
| Full GC ít → không có memory leak | Native/metaspace vẫn có thể leak | Quan sát toàn memory |
| ZGC cycle duration = full application pause | Đánh giá sai STW | Tách cycles vs pauses |
| G1 MaxGCPauseMillis là hard SLA | Không đạt 200 ms dù đặt flag | Dùng như soft tuning goal |
| Đặt Xmn/NewRatio cố định cho G1 | Giảm khả năng tự tune young | Bắt đầu với defaults |
| Chuyển sang ZGC mà không đo CPU | Tail latency/throughput có thể xấu | A/B benchmark p99 và cost |
| Dùng `-XX:+ZGenerational` ở mọi JDK | Flag có thể không còn/khác semantics | Kiểm tra JDK 21 vs 24+ |
| Dùng CMS trên Java 21 | Collector đã bị loại | Chọn collector supported |
| Đặt Xmx bằng Pod limit | Native memory không còn chỗ | Lập budget và margin |
| Xmx = 70% mọi nơi | Gây OOM với Netty hoặc lãng phí RAM | Theo workload và native metrics |
| Tăng Xmx để chữa direct memory leak | Cgroup pressure cao hơn | Fix buffers/allocator/backpressure |
| Tăng MaxMetaspaceSize vô hạn | Classloader leak vẫn còn | VM.metaspace + GC roots |
| MetaspaceSize là memory cap | Hiểu sai GC threshold | Phân biệt MaxMetaspaceSize |
| Compressed class reserved 1 GiB = resident 1 GiB | Dự toán RAM sai | Đọc committed/RSS |
| Giảm Xss cực thấp cho 1000 threads | StackOverflowError, lỗi runtime | Bounded executors và profiling |
| Virtual thread nào cũng giữ OS stack riêng | Đánh giá sai footprint | Phân biệt virtual/carrier threads |
| MaxDirectMemorySize chặn mọi malloc | JNI/Unsafe allocator vẫn tăng | Inspect native allocator |
| Xóa Buffer references → RSS phải giảm ngay | GC/Cleaner/allocator chưa release | Theo trend và lifecycle |
| NMT thấy mọi JNI allocation | Miss third-party native leak | smaps/native profiler |
| Bật NMT cho JVM đang chạy bằng jcmd | Không hoạt động khi NMT=off | Startup flag + canary restart |
| Bật NMT detail trên mọi Pod production | Performance/cost overhead | Dùng summary/canary khi cần |
| Heap dump không ảnh hưởng service | Pause, disk, PII, OOM risk | High-impact approval |
| Heap dump không có = không OOM | Cgroup SIGKILL có thể không dump | Pod events/memory.events |
| Heap dump đưa public OSS | Lộ PII/tokens | Private bucket, KMS, TTL/RAM |
| Histogram shallow bytes = retained bytes | Tìm sai đối tượng giữ memory | MAT dominators/GC roots |
| Dùng System.gc trong endpoint để giảm RSS | Có thể pause và không bảo đảm trả pages | Fix memory lifecycle |
| Bật -Xlog:all=trace | Tăng CPU/disk/SLS bill | Targeted GC logs/rotation |
| Chạy jcmd qua mọi minimal prod image bằng root | Tăng quyền/surface | Debug image/approval/ARMS |
| Đọc /proc/1 luôn là Java PID | PID 1 có thể là shell | Xác định process đúng |
| Chỉ xem Pod memory khi có Java OOME | Có thể heap OOME dưới limit | Kết hợp OOME type và cgroup |
| Chỉ xem JVM heap khi Pod OOMKilled | Không thấy native/file cache | cgroup + native metrics |
| Exit 137 = chắc chắn OOMKilled | SIGKILL nguyên nhân khác vẫn exit 137 | lastState/events/kernel logs |
| Nâng HPA để sửa native leak | Leak nhân theo replicas | Fix leak, có limit/rollback |
| Liveness fail khi heap gần cao | Restart storm | Alert/controlled readiness và SLO |
| Tăng CPU/memory/GC flags cùng một PR | Khó xác định hiệu quả | Thay từng giả thuyết có canary |
| So GC p99 khi RPS khác nhau | Benchmark không công bằng | Cùng load mix/CPU/JDK |
| Không lưu JDK vendor/build | Flags/collectors khác nhau | Ghi runtime build trên dashboard |
| Báo production PASS từ lab simulated | Dẫn đến quyết định sai | Ghi rõ NOT RUN/assumptions |
| Không tính ARMS/SLS/dump storage | Bill tăng sau incident | Cost per request + retention |
| Chỉ ưu tiên GC pause mà bỏ qua lỗi nghiệp vụ | Fail-fast/throughput xấu | Dùng SLO thành công end-to-end |

## 16. Câu hỏi tự kiểm tra

**1. Java heap là gì?**

Đó là vùng managed memory chứa Java objects/arrays, được GC quản lý. Heap là **một phần** tổng bộ nhớ JVM/container, không bao gồm mọi cấp phát native.

**2. Heap used và committed khác nhau thế nào?**

Used biểu thị memory đang sử dụng trong heap; committed là dung lượng JVM đã cam kết dành cho heap và có thể lớn hơn used. Cả hai không đồng nghĩa trực tiếp process RSS.

**3. Heap max có bằng giới hạn memory của Pod không?**

Không. Heap max xác định bởi `-Xmx` hoặc ergonomics/MaxRAMPercentage; Pod limit còn chứa metaspace, stacks, direct, code, GC, agents và cgroup charges.

**4. Reserved memory trong NMT có phải RAM đang dùng không?**

Không. Reserved là không gian địa chỉ ảo được dành trước, chưa nhất thiết committed hoặc resident. Không cộng reserved vào Pod memory đang dùng.

**5. Tại sao ARMS heap + non-heap nhỏ hơn RSS?**

JMX không đo toàn bộ VM thread stacks, JNI/native libraries, và RSS có scope/accounting khác; cần NMT, process/cgroup metrics để giải thích chênh lệch.

**6. Used/committed/max của MemoryUsage có thể có max=-1 không?**

Có. `max=-1` nghĩa là giá trị tối đa không được định nghĩa; không tính usage percentage như thể -1 là limit hữu hạn.

**7. Có phải heap 90% ngay trước GC là memory leak?**

Không. Object chưa collected chiếm used. Cần so old/live occupancy **sau những GC cycles phù hợp** và workload qua thời gian.

**8. Young GC nhiều có xấu chắc chắn không?**

Không. Ở allocation rate cao, nhiều young GCs ngắn có thể hoàn toàn chấp nhận được nếu API SLO, throughput và CPU vẫn đạt.

**9. Tại sao G1 MaxGCPauseMillis=200 không bảo đảm mọi pause ≤200 ms?**

Đó là mục tiêu mềm, collector phụ thuộc live set, object movement, CPU và nhiều điều kiện workload.

**10. G1 humongous object được xác định thế nào?**

Trong G1, object thường được xem là humongous khi kích thước **lớn hơn hoặc bằng khoảng nửa G1 region**, có allocation/reclamation đặc thù và có thể tăng fragmentation/mark pressure.

**11. Full GC có ý nghĩa gì trong điều tra G1?**

Thường là stop-the-world toàn heap/compaction có thể tốn thời gian. Xem log nguyên nhân như evacuation failure, old occupancy và humongous, không mặc định tăng Xmx.

**12. ZGC cycle duration có phải thời gian JVM ngừng xử lý request?**

Không. ZGC làm phần lớn việc concurrent. Phải tách cycles và STW pauses; quan sát thêm CPU và application latency.

**13. Java 21 muốn thử Generational ZGC dùng flags gì?**

Với bản HotSpot hỗ trợ: `-XX:+UseZGC -XX:+ZGenerational`. Phải xác minh JDK vendor/build, không copy flag vào JDK24+.

**14. Java 24+ khác Java 21 về ZGC điều gì quan trọng?**

Non-generational ZGC đã bị loại theo JEP 490; generational là chế độ ZGC còn lại. Không giả định các flags cũ vẫn hợp lệ.

**15. Tại sao GC throughput và STW pause fraction không phải cùng một con số?**

Concurrent GC dùng CPU đồng thời với application; STW fraction chỉ tính khoảng application dừng, không phản ánh toàn bộ GC CPU work.

**16. Heap histogram cho biết gì?**

Số instances và shallow bytes theo class; không trực tiếp cho biết vì sao chúng còn reachable hoặc retained heap của root object.

**17. Dominator Tree và GC Roots dùng để làm gì?**

Xác định cấu trúc giữ nhiều object sống và đường tham chiếu khiến GC không thể thu hồi, hữu ích khi tìm retention leak.

**18. Vì sao heap dump có thể nguy hiểm trong production?**

Có thể pause lâu, tiêu CPU/disk/memory, chứa PII/tokens/cache. Cần phê duyệt, storage/permission, encryption và retention.

**19. HeapDumpOnOutOfMemoryError có luôn tạo dump khi ACK OOMKilled không?**

Không. Cgroup OOM kill có thể SIGKILL JVM trước khi Java OOME hoặc dump handler chạy.

**20. Metaspace chứa gì?**

Class metadata trong native memory của HotSpot; tăng theo class loading và có thể không giải phóng nếu classloader vẫn reachable.

**21. MetaspaceSize và MaxMetaspaceSize khác nhau như thế nào?**

`MetaspaceSize` liên quan ngưỡng kích hoạt GC/class unloading khi metadata pressure; `MaxMetaspaceSize` là giới hạn dành cho metaspace. Đặt giới hạn quá thấp có thể tạo OOME ngay cả khi ứng dụng chạy đúng.

**22. Metaspace used tăng đều và ClassLoader count tăng gợi ý điều gì?**

Có thể classloader retention leak hoặc dynamic class generation không có lifecycle đúng. Cần quan sát `VM.metaspace show-loaders` và heap GC roots, không kết luận chỉ từ một snapshot.

**23. Code cache dùng để lưu gì?**

Chủ yếu machine code do JIT compiler sinh; nằm ngoài Java heap. Chật code cache có thể ảnh hưởng compilation/throughput.

**24. ByteBuffer.allocateDirect nằm trong heap không?**

Wrapper object nằm trong heap nhưng backing direct memory thường nằm ở native/off-heap region. Vì thế heap used có thể ổn định khi direct pool memory tăng.

**25. MaxDirectMemorySize có giới hạn toàn bộ JNI malloc không?**

Không. Nó chỉ ràng buộc một số JDK NIO direct allocations; native libraries có allocator riêng có thể vượt phạm vi giới hạn này.

**26. Thread-per-request executor có thể gây native memory pressure thế nào?**

Nhiều platform threads dùng stack reservations/committed pages và native thread resources; còn có pids/ulimit/cgroup constraints. Giới hạn executor và quan sát thread count.

**27. Có thể lấy -Xss nhân với số virtual threads để ra native memory không?**

Không. Virtual threads không có OS stack riêng theo mô hình 1:1 như platform threads; carrier threads và heap continuations có chi phí khác.

**28. Native Memory Tracking có thể bật sau khi JVM khởi động không?**

NMT được bật bằng startup flag `-XX:NativeMemoryTracking=summary|detail`. Không thể khởi động tracking từ trạng thái off chỉ bằng `jcmd`; cần restart/canary với flag.

**29. NMT có thấy mọi native leak không?**

Không. NMT theo dõi phần JVM/HotSpot quản lý và không bao quát đầy đủ native allocations của third-party code/JNI/JDK libraries. Dùng RSS/cgroup/smaps/allocator profiling bổ sung.

**30. NMT reserved 4 GiB, committed 1 GiB có nghĩa Pod đang dùng 4 GiB RAM không?**

Không. Reserved virtual address space không phải physical resident memory. Cần đo cgroup memory.current và process RSS.

**31. NMT baseline và summary.diff giúp gì?**

Theo dõi mức thay đổi của memory categories kể từ baseline, hữu ích cho native footprint growth. Phải tạo baseline sau warm-up và so cùng workload.

**32. Lệnh jcmd nào giúp xem metaspace theo classloader?**

`jcmd <PID> VM.metaspace show-loaders`; với thêm `show-classes` dữ liệu chi tiết hơn nhưng có thể rất lớn và cần kiểm impact.

**33. Những gì khiến OOMKilled khác Java heap OOME?**

OOMKilled là OS/cgroup kill khi memory pressure/limit; Java heap OOME là lỗi cấp phát trong managed heap. OOMKilled có thể không sinh Java stacktrace/heap dump.

**34. Khi thấy exit code 137, cần kiểm thêm gì?**

Kubernetes lastState reason, Pod events, cgroup memory.events/kernel logs. Exit 137 không đủ một mình để chứng minh OOMKilled.

**35. Memory request và memory limit của Kubernetes có giống nhau không?**

Không. Request là tài nguyên dùng cho scheduling/reservation; limit là hard memory cap liên quan cgroup. Cần định nghĩa cả hai theo SLA và node capacity.

**36. Nếu Pod có limit 2 GiB, có nên đặt Xmx 2 GiB?**

Không thông thường, vì metaspace, direct memory, thread stacks, GC/code cache, agent và cgroup overhead không có headroom. Sizing theo budget đo được.

**37. Vì sao HPA scale nhiều Pods không luôn chữa memory leak?**

Nếu mỗi Pod đều có leak, tăng replicas chỉ nhân số tiến trình, memory/cost; source leak vẫn còn và có thể gây pressure trên node.

**38. Vì sao ARMS và Prometheus Pod memory có giá trị khác nhau?**

ARMS JVM metrics chủ yếu dựa JMX, còn Prometheus/ACK container metrics lấy từ cgroup/cAdvisor, gồm thêm native/cache/kernel memory charges và có accounting khác.

**39. Khi nào thay GC đáng làm?**

Khi có baseline, cùng workload và benchmark cho thấy collector khác cải thiện **application SLO** (p95/p99/success) với CPU/RSS/throughput/cost chấp nhận được, không chỉ GC pause thấp.

**40. Điều kiện hoàn thành một cuộc điều tra JVM memory là gì?**

Phân loại nguyên nhân theo heap/metaspace/native/container, có chứng cứ từ JVM và OS/cgroup, thay đổi an toàn và canary, SLO/GC/memory peak không còn regress, logs/dumps đã bảo mật và có runbook/rollback.

## 17. Thuật ngữ

| Thuật ngữ | Định nghĩa |
| --- | --- |
| **JVM** | Java Virtual Machine thực thi Java bytecode |
| **HotSpot** | Implementation JVM phổ biến trong OpenJDK/Oracle JDK |
| **JDK** | Java Development Kit, gồm compiler/runtime/diagnostic tools |
| **JRE** | Java Runtime Environment; minimal images có thể không có jcmd |
| **Java heap** | Memory region chứa Java objects/arrays do GC quản lý |
| **Heap used** | Memory đã sử dụng trong heap, có thể gồm garbage chưa GC |
| **Heap committed** | Heap bytes được JVM cam kết để dùng |
| **Heap max / Xmx** | Giới hạn heap tối đa do JVM sizing |
| **Xms** | Kích thước heap ban đầu theo JVM configuration |
| **MaxRAMPercentage** | Phần trăm memory JVM nhận diện dùng để tính heap max |
| **UseContainerSupport** | Tính năng JVM cân nhắc cgroup/container limits |
| **Reserved memory** | Vùng virtual address space được giữ chỗ |
| **Committed memory** | Memory JVM đã cam kết cấp phát cho vùng |
| **RSS/RES** | Resident Set Size của process |
| **PSS** | Proportional Set Size chia phần shared resident pages theo tỷ lệ |
| **cgroup** | Linux resource control groups giới hạn/theo dõi processes |
| **memory.current** | cgroup v2 current memory charge |
| **memory.max** | cgroup v2 memory hard limit hoặc max |
| **memory.stat** | cgroup v2 breakdown anon/file/slab/... |
| **memory.events** | cgroup v2 events như high/oom/oom_kill |
| **Working Set** | Container metric ước lượng memory đang hoạt động theo implementation |
| **OOMKilled** | Process bị hệ điều hành/cgroup kill vì memory pressure/limit |
| **OutOfMemoryError (OOME)** | Java error khi JVM không cấp phát được bộ nhớ/tài nguyên |
| **Garbage Collection (GC)** | Reclaim Java objects không còn reachable |
| **GC pause / STW** | Khoảng JVM threads bị dừng cho GC/safepoint |
| **Safepoint** | Điểm JVM có thể dừng/đồng bộ threads để thực hiện VM operation |
| **G1 GC** | Garbage First collector với heap regions |
| **ZGC** | Low-latency collector làm phần lớn công việc concurrently |
| **Generational ZGC** | ZGC dùng phân thế hệ young/old, theo phiên bản JDK |
| **Parallel GC** | Collector ưu tiên throughput, dùng parallel worker threads |
| **Serial GC** | Collector dùng một GC thread |
| **Shenandoah** | Low-pause GC phụ thuộc availability theo JDK build |
| **Eden/Survivor/Old** | Những vùng/nhóm tuổi object trong generational GC |
| **Humongous Object** | Object lớn theo threshold G1 region |
| **Mixed GC** | G1 collection của young và selected old regions |
| **Full GC** | Whole-heap GC operation thường có pause lớn |
| **Allocation rate** | Tốc độ cấp phát objects mới |
| **Promotion rate** | Tốc độ objects chuyển young→old |
| **Live set** | Objects còn reachable sau việc thu gom phù hợp |
| **Post-GC occupancy** | Heap/old occupancy sau GC event |
| **GC Roots** | Roots tham chiếu giữ objects alive |
| **Dominator Tree** | Cấu trúc phân tích objects giữ phần lớn retained heap |
| **Retained Heap** | Bytes có thể giải phóng nếu object và objects bị nó dominate được thu hồi |
| **Heap Dump / HPROF** | Snapshot đối tượng Java heap để phân tích |
| **Java Mission Control (JMC)** | Công cụ phân tích JFR và JVM profiling |
| **JFR** | Java Flight Recorder, thu JVM runtime events |
| **jcmd** | Diagnostic command gửi yêu cầu tới JVM có quyền attach |
| **MemoryMXBean** | JMX API cho heap/non-heap usage |
| **MemoryPoolMXBean** | JMX API cho từng vùng memory pool |
| **BufferPoolMXBean** | API đo JDK buffer pools như direct/mapped |
| **Native Memory Tracking (NMT)** | HotSpot tracking native/VM allocations |
| **Metaspace** | Native memory giữ class metadata |
| **Compressed Class Space** | Native/virtual memory space cho class pointers theo HotSpot configuration |
| **ClassLoader Leak** | Classloader/classes còn được giữ references, không thể unload |
| **Code Cache** | Native memory chứa JIT compiled machine code |
| **JIT** | Just-in-Time compiler trong JVM |
| **Direct Buffer** | ByteBuffer memory ngoài heap qua NIO |
| **Mapped Buffer** | File-backed mapped memory qua OS virtual memory |
| **JNI** | Java Native Interface để gọi native code |
| **Platform Thread** | Java thread có OS/native thread tương ứng |
| **Virtual Thread** | Java 21 lightweight thread, khác platform thread stack model |
| **-Xss** | Java platform thread stack size request theo runtime |
| **Netty Pooled Allocator** | Bộ cấp phát/reuse buffers cho Netty network I/O |
| **CPU Throttling** | Cgroup CPU quota làm tasks bị hạn chế thời gian CPU |
| **ARMS** | Alibaba Cloud Application Real-Time Monitoring Service |
| **SLS** | Alibaba Cloud Simple Log Service |
| **Managed Service for Prometheus** | Managed metrics/alerting stack cho Alibaba Cloud/Kubernetes |
| **CloudMonitor** | Dịch vụ giám sát resource Alibaba Cloud |
| **ACK** | Alibaba Cloud Container Service for Kubernetes |
| **ECS** | Alibaba Cloud Elastic Compute Service |
| **SAE** | Alibaba Cloud Serverless App Engine |
| **RAM** | Resource Access Management, identity/permissions |
| **OSS SSE/KMS** | Encryption at rest cho OSS với managed keys |
| **HPA** | Kubernetes Horizontal Pod Autoscaler |
| **Readiness/Liveness** | Probes cho tình trạng có thể phục vụ / process có cần restart |
| **SLO/p95/p99** | Service objective và latency percentiles |
| **Canary Release** | Rollout hạn chế để kiểm chứng thay đổi |
| **Cost per Request** | Chi phí compute/monitoring trên mỗi yêu cầu thành công |

## 18. Checklist triển khai và bàn giao cho đội vận hành

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| Runtime | JDK vendor/build/version, architecture và GC flags được lưu |
| SLO | p95/p99 API và GC pause/throughput baseline ở traffic đại diện |
| Memory limit | Cgroup/POD limit xác minh, có native headroom |
| Heap | Xms/Xmx hoặc MaxRAMPercentage rõ, không trùng policy |
| Non-heap | Metaspace, code cache, direct buffer, threads được đánh giá |
| GC | G1/ZGC/collector đã benchmark cùng CPU/heap/workload |
| Logs | GC log có rotation/retention, không quá mức verbose |
| Diagnostics | JFR/NMT/heap dump có approval, duration, access control |
| ACK | OOMKilled/events, memory.stat/working set/RSS có dashboard |
| ARMS | Heap/metaspace/direct/GC/threads và request latency cùng timeline |
| Security | HPROF/JFR được bảo vệ như dữ liệu nhạy cảm |
| Capacity | Đã tính startup, peak, rolling update, HPA và sidecar |
| Cost | Compute/memory/ARMS/SLS/OSS diagnostics được ước lượng |
| Resilience | Readiness/liveness không tạo restart storm khi chỉ GC slow |
| Release | Canary/rollback thresholds và owner rõ |
| Evidence | Before/after metrics, artifacts đã redact, NOT RUN minh bạch |

## Tài liệu tham khảo chính thức

Các tài liệu sau được dùng để đối chiếu thuật ngữ và hành vi trên **HotSpot JDK 21** và Alibaba Cloud/Kubernetes, cập nhật được tra trong năm **2026**. **Mọi flag, tên metric, cgroup file, JVM collector, khả năng diagnostic và quy trình console phải xác minh theo JDK vendor/version, Linux kernel, Alibaba Cloud product/Region và phiên bản agent thực tế trước khi triển khai production.**

### A. Oracle Java / HotSpot GC và bộ nhớ

1. [Oracle Java 21 – The java Command: heap, GC, container memory và serviceability flags](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html).
2. [Oracle Java 21 – The jcmd Command: GC.heap_info, histogram, heap_dump, VM.metaspace, VM.native_memory, JFR](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html).
3. [Oracle Java 21 – Native Memory Tracking: summary, detail, baseline/diff và giới hạn](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html).
4. [Oracle Java 21 – Diagnostic Tools: jcmd, JFR và heap dump](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html).
5. [Oracle Java 21 – Troubleshoot Memory Leaks, HotSpot NMT limitations](https://docs.oracle.com/en/java/javase/21/troubleshoot/troubleshooting-memory-leaks.html).
6. [Oracle Java 21 – Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/21/gctuning/garbage-first-g1-garbage-collector1.html).
7. [Oracle Java 21 – Garbage-First GC Tuning](https://docs.oracle.com/en/java/javase/21/gctuning/garbage-first-garbage-collector-tuning.html).
8. [Oracle Java 21 – MemoryUsage used/committed/max definitions](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/MemoryUsage.html).
9. [Oracle Java 21 – MemoryMXBean heap and non-heap accounting](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/MemoryMXBean.html).
10. [Oracle Java 21 – BufferPoolMXBean, direct/mapped buffer metrics](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/BufferPoolMXBean.html).

### B. Phiên bản ZGC và thay đổi JDK

11. [OpenJDK JEP 439 – Generational ZGC, introduced in Java 21](https://openjdk.org/jeps/439).
12. [OpenJDK JEP 474 – Generational ZGC default in Java 23](https://openjdk.org/jeps/474).
13. [OpenJDK JEP 490 – Remove Non-Generational ZGC, Java 24](https://openjdk.org/jeps/490).
14. [Oracle Java 24 Migration – Significant Changes, ZGC mode removal](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html).

### C. Alibaba Cloud ARMS, CloudMonitor và ACK

15. [Alibaba Cloud ARMS – JVM Monitoring: heap, non-heap, metaspace, direct buffer, GC và threads](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/jvm-monitoring).
16. [Alibaba Cloud ARMS – JVM metrics: source, metric names và labels (09/2026)](https://www.alibabacloud.com/help/en/arms/application-monitoring/developer-reference/jvm-metrics).
17. [Alibaba Cloud ARMS – Common Application Monitoring metrics](https://www.alibabacloud.com/help/en/arms/application-monitoring/developer-reference/application-monitoring-metrics).
18. [Alibaba Cloud Cloud Monitor – JVM memory details: vùng JMX không đo và khác biệt RSS/cgroup](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/developer-reference/jvm-monitoring-memory-details-1).
19. [Alibaba Cloud ARMS – View monitoring details for each application instance](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/instance-monitoring).
20. [Alibaba Cloud ACK – Pod troubleshooting, OOMKilled và node/cgroup OOM](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/support/pod-troubleshooting).

### D. Kubernetes, Linux cgroups và Spring Boot

21. [Kubernetes – Resource management for Pods and containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).
22. [Kubernetes – Debugging running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/).
23. [Linux Kernel Documentation – Control Group v2: memory.current/max/stat/events](https://docs.kernel.org/admin-guide/cgroup-v2.html).
24. [Spring Boot – Production-ready Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).
25. [Spring Boot – Production-ready Endpoints and exposure/security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

### Tổng kết

**Đánh giá bộ nhớ Java phải bắt đầu bằng phân loại đúng vùng và thước đo.** Heap used, post-GC live occupancy, metaspace, direct/mapped buffers, thread stacks, code cache, NMT committed, process RSS và cgroup memory.current **không thể thay thế nhau**. Hãy sử dụng **GC logs/JFR** để thấy allocations, pause/throughput; **jcmd/heap dump/MAT** để tìm retained objects và classloader roots; **NMT** để hiểu những vùng native do HotSpot quản lý, đồng thời nhớ rằng NMT không bao phủ mọi JNI/native allocations. Trên **Alibaba Cloud ACK/ECS/SAE**, cần đặt JVM heap trong **memory budget của cả container/VM**, xác minh **OOMKilled khác Java OutOfMemoryError**, liên hệ ARMS với Prometheus/CloudMonitor/SLS và **user p95/p99**. Chỉ điều chỉnh GC/heap/metaspace/direct flags sau khi có baseline, canary, safety margin, chi phí dự kiến và phương án rollback; **giảm GC pause nhưng vẫn mất dữ liệu hoặc khiến Pod OOMKilled không phải một tối ưu thành công**.
