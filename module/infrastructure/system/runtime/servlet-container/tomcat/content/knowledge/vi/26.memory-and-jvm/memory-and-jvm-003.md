# Thu gom rác, thời gian dừng và độ trễ request

Một ứng dụng Java trên **Apache Tomcat** có thể xử lý hàng nghìn HTTP requests nhanh chóng rồi bất ngờ có một nhóm requests chậm hàng trăm mili giây hoặc vài giây. Những request đó không nhất thiết thực hiện SQL chậm, mạng không nhất thiết có sự cố và CPU trung bình có thể trông bình thường. Một nguyên nhân cần xét là **Garbage Collection (GC)**, đặc biệt những khoảng **Stop-The-World (STW)** khi Java application threads tạm thời không thể tiếp tục xử lý công việc.

Không phải cứ thấy GC là có lỗi: **GC là cơ chế quản lý bộ nhớ bình thường của JVM**. Vấn đề hiệu năng xuất hiện khi thời gian dừng, tần suất thu gom, allocation rate, CPU dùng cho GC hoặc tình trạng thiếu bộ nhớ làm request latency và throughput vượt giới hạn chấp nhận được. Ngược lại, một request chậm không có nghĩa GC là nguyên nhân; Tomcat worker có thể đang chờ JDBC pool, I/O, lock hoặc proxy.

Bài này thuộc chương **Bộ nhớ và JVM** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT` — học kiến trúc, vận hành Tomcat như servlet container cho ứng dụng web Java, từ Connector, vòng đời Servlet, classloader và WAR đến session, JNDI, TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Trọng tâm là hiểu **thu gom rác hoạt động ra sao, GC pause ảnh hưởng request ở mức nào, cách đo và cách tuning có bằng chứng**, thay vì thử các JVM flags một cách ngẫu nhiên.

Các ví dụ giả định Tomcat độc lập chạy trên JDK hiện đại. Cú pháp JVM, bộ thu gom và metrics khác nhau giữa **JDK 8, 11, 17, 21 và các bản mới hơn**, cũng như bản phân phối JVM. Khi vận hành phải đối chiếu đúng JDK build và môi trường; không lấy mọi flag trong bài áp nguyên trạng cho production.

## 1. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt Java heap, metaspace, direct/native memory, thread stacks và process/container memory.
2. Mô tả object allocation, object reachability, young/old generation và các dạng thu gom của JVM.
3. Giải thích **STW pause**, safepoint, concurrent GC và vì sao “concurrent” không đồng nghĩa “không bao giờ dừng”.
4. Phân biệt pause duration, GC frequency, total GC time, allocation rate, heap occupancy và promotion.
5. Liên hệ GC/safepoint pauses với latency của HTTP request, worker threads, queueing và p95/p99/p99.9.
6. Thu thập và diễn giải GC unified logging, JFR, JMX, `jcmd` và `jstat` theo khả năng JDK.
7. Phân biệt G1, Parallel GC, ZGC và Shenandoah theo mục tiêu throughput/latency và mức hỗ trợ.
8. Hiểu vai trò của `-Xms`, `-Xmx`, `-XX:MaxGCPauseMillis` và memory limits trong container.
9. Nhận biết allocation pressure, memory leak, classloader leak khi redeploy WAR, humongous objects và nguy cơ OutOfMemoryError.
10. Thiết kế load test và runbook xử lý latency do GC có guardrails và so sánh trước/sau.

## 2. Mô hình bộ nhớ JVM: heap không phải toàn bộ RAM của Tomcat

Tomcat là một process JVM. Bộ nhớ mà hệ điều hành/container thấy không chỉ gồm Java heap.

~~~mermaid
flowchart TD
    P[Tomcat JVM process memory] --> H[Java heap]
    P --> M[Metaspace / class metadata]
    P --> CS[Code cache / JIT]
    P --> TS[Thread stacks]
    P --> N[Native libraries / JVM structures]
    P --> B[Direct ByteBuffers and other off-heap]
    H --> Y[Young generation / short-lived objects]
    H --> O[Old generation / long-lived objects]
    P --> OS[OS and container memory accounting]
~~~

Sơ đồ diễn giải **các loại vùng nhớ**, không phải mọi vùng là một phân vùng cố định với kích thước biết trước. Với những garbage collectors mới, cách tổ chức generations và region/heap có thể khác; không áp dụng sơ đồ Young/Old theo cùng một cách cho mọi collector.

| Vùng | Chứa gì? | Thường liên quan tới |
|---|---|---|
| **Java heap** | Objects/arrays được JVM quản lý GC | Allocation rate, young/mixed/full GC, Java heap OOM |
| **Metaspace** | Metadata của classes, classloaders | WAR redeploy, dynamic class generation, metaspace OOM |
| **Code cache** | Mã máy do JIT compile | JIT activity, code cache pressure |
| **Thread stacks** | Call stacks và stack frames của threads | Số Tomcat workers, application executors, native OOM |
| **Direct/off-heap buffers** | Buffers ngoài Java heap, NIO/TLS/network | ByteBuffer allocation, direct memory OOM |
| **Native JVM/OS memory** | GC structures, libc, threads, internal caches | RSS/container OOM dù heap còn trống |

### 2.1. Heap usage khác process RSS

- **Heap used:** phần bộ nhớ heap đang chứa đối tượng còn sử dụng theo cách đo của JVM.
- **Heap committed:** vùng heap JVM đã cam kết và có thể dùng; không đồng nghĩa toàn bộ đã chứa objects sống.
- **Heap max:** giới hạn heap được đặt/tính, thường liên quan `-Xmx`.
- **RSS / resident memory:** bộ nhớ vật lý đang cư trú theo đo đạc OS; gồm cả non-heap/native và chịu ảnh hưởng mapping/sharing.
- **Container memory usage:** phụ thuộc cgroup và định nghĩa bộ đo, có thể gồm cache hoặc thành phần ngoài Java process.

Không kết luận “heap còn 40% nên container không thể OOM”. Một Tomcat có heap `-Xmx=2g` vẫn có thể dùng nhiều RAM hơn 2 GiB do direct buffers, metaspace, stacks và JVM/native overhead. Ngược lại RSS tăng không mặc nhiên là **Java object leak**.

### 2.2. Dòng bộ nhớ từ request

Một request Tomcat có thể tạo:

- HTTP headers/path/cookie strings và parsing objects.
- JSON/XML request/response DTOs và buffers.
- Collections, caches tạm, template rendering objects.
- Database result rows được chuyển thành entity.
- Compression/TLS/network buffers.
- Objects được giữ lại trong `HttpSession`, cache hoặc queues.

Objects ngắn hạn có thể được thu hồi nhanh; objects được giữ bởi session/cache/static reference có thể sống lâu và tăng **live-set**. Tối ưu GC không thể “dọn” object vẫn còn reachable theo các reference hợp lệ của JVM.

## 3. Garbage collection thu hồi object như thế nào?

Theo khái niệm reachability, object có thể thu gom khi không còn reachable từ các roots có liên quan (threads, static fields, JNI references, classloader roots, v.v.) theo thuật toán GC đang sử dụng. GC không đơn thuần đếm biến local và cũng không được đảm bảo chạy đúng lúc code gọi `System.gc()`.

### 3.1. Allocation và sống sót

~~~mermaid
flowchart LR
    R[HTTP requests] --> A[Allocate objects]
    A --> S{Objects still reachable?}
    S -->|No| G[Eligible for reclamation]
    S -->|Yes| L[Live objects survive GC]
    L --> P[May remain / age / be moved]
    P --> O[Long-lived live set]
    G --> F[Memory becomes reusable]
~~~

Trong các collectors dạng generational, nhiều object ngắn hạn được tạo trong vùng young và chết sau một vài thời điểm; những object còn sống sau các vòng GC có thể được giữ/moved/promoted theo chính sách collector. Chi tiết như eden, survivor, old region, region relocation và generations phụ thuộc collector/JDK.

**Đừng coi young GC là lỗi.** Một ứng dụng xử lý nhiều requests bình thường thường tạo nhiều objects và thực hiện thu gom thường xuyên. Câu hỏi là lượng allocation, thời gian pause và ảnh hưởng tới latency/SLO có hợp lý không.

### 3.2. Generational hypothesis

Ý tưởng thường gặp là nhiều objects chết sớm, một số ít sống lâu. Generational collectors tối ưu việc thu gom bằng cách tập trung vào nhóm có vòng đời ngắn. Nhưng không nên mặc định mọi JVM/collector là generational hoặc mọi object sống qua hai lần GC là “old”: đó là chi tiết implementation.

### 3.3. Một số loại GC event

| Thuật ngữ | Mô tả đơn giản | Điều cần đo |
|---|---|---|
| Young collection | Thu hồi objects ở vùng/vai trò young | Pause, reclaimed bytes, tần suất |
| Mixed collection (G1) | G1 thu gom young và một số old regions | Pause, old occupancy, evacuation |
| Concurrent marking/relocation | GC làm một phần công việc cùng application threads | CPU overhead, phases và STW components |
| Full GC | Thu gom phạm vi rộng, thường là tín hiệu nghiêm trọng với low-latency targets | Nguyên nhân trigger, pause, memory sau GC |
| Reference processing | Xử lý soft/weak/phantom references tùy GC | Pause/workload impact |
| Safepoint | Điểm phối hợp để JVM thực hiện một số thao tác nhất quán | Time-to-safepoint và operation duration |

Không dùng từ “Full GC” để gộp mọi pause dài: một pause G1 evacuation, một safepoint không phải GC hoặc một giai đoạn concurrent collector đều có ý nghĩa khác nhau.

## 4. Stop-The-World và safepoint

**STW** là khoảng mà các Java application threads (mutator threads) bị dừng/tạm ngừng để JVM thực hiện một số công việc cần trạng thái nhất quán, thường liên quan GC nhưng không chỉ GC.

Ví dụ request đang chạy:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat Servlet worker
    participant G as JVM GC
    participant DB as Database
    C->>T: GET /orders/42
    T->>DB: Query order
    DB-->>T: Query completed
    G->>T: Stop-the-world safepoint
    Note over T,G: Java request processing pauses
    G-->>T: Mutators resume after pause
    T-->>C: HTTP 200
~~~

Trong ví dụ này query DB đã hoàn tất, nhưng Tomcat worker không tiếp tục serialize/send response cho tới khi STW pause kết thúc. Trên timeline client, phần pause có thể làm tăng tổng latency. Tuy nhiên mức tăng cụ thể phụ thuộc **thời điểm pause**, thread đang làm gì, proxy/network buffering và số requests chịu ảnh hưởng.

### 4.1. Safepoint không chỉ dành cho GC

JVM có thể cần safepoint cho nhiều thao tác như một số deoptimization hoặc hoạt động runtime khác, tùy JDK. GC logs và **safepoint logs** nên được quan sát để phân biệt:

- Thời gian chờ các threads đạt safepoint/synchronization.
- Thời gian JVM thực hiện thao tác khi ở safepoint.
- Loại operation, có phải GC hay không.

Nếu GC pause events ngắn nhưng safepoint total time dài, đừng mặc định bộ thu gom rác có bug. Phải xem thời gian tới safepoint và nguyên nhân thực.

### 4.2. Concurrent GC vẫn có STW

Một collector được gọi **concurrent/low-pause** thực hiện nhiều công việc cùng lúc với application threads, thường giảm một số loại pause. Nhưng vẫn có thể có những STW phases ngắn và chi phí CPU/memory barriers hoặc concurrent work. **“Concurrent” không có nghĩa “zero GC overhead”, “mọi request không bao giờ chậm” hoặc “không cần đủ CPU”.**

### 4.3. Pause time và application throughput

GC gây tác động qua ít nhất ba cơ chế:

1. **STW latency:** application threads không xử lý Java work trong pause.
2. **Concurrent CPU contention:** GC threads cùng tiêu CPU với application threads.
3. **Allocation/heap pressure:** CPU/cache/memory bandwidth, promotion và memory retention làm tăng work và nguy cơ GC không theo kịp.

Hai collector có pause distribution khác nhau có thể tạo throughput khác nhau. Một bộ thu gom có pause nhỏ hơn nhưng dùng CPU concurrent nhiều hơn không mặc nhiên có hiệu năng tổng tốt hơn với một ứng dụng CPU-bound.

### 4.4. System.gc() không phải giải pháp dọn heap theo request

`System.gc()` là một gợi ý/đề nghị với JVM và có thể gây hoạt động GC tốn kém tùy collector/flags/version. Không gọi nó định kỳ từ Servlet hoặc sau mỗi batch để “giảm lag”; có thể gây pause nặng hơn và không thu hồi objects vẫn còn reachable.

Nếu phát hiện explicit GC trong logs, điều tra thư viện/công cụ/JMX đã trigger, và cân nhắc chính sách JVM phù hợp sau khi kiểm chứng.

## 5. GC pause đi vào latency p95/p99 ra sao?

Để hiểu tail latency cần phân biệt ba phép đo:

- **Request latency end-to-end:** thời gian từ phía client/load balancer tới khi nhận kết quả; gồm queueing, network, Tomcat và downstream.
- **Application/request processing time:** phần thời gian Tomcat/ứng dụng đo được, có thể gồm CPU, blocking I/O, lock và GC-related delays.
- **GC pause time:** thời gian của một GC/safepoint operation theo JVM logging, không phải một request timer.

Một pause dài `180 ms` có thể ảnh hưởng nhiều requests đồng thời. Nhưng **không thể lấy GC pause p99 cộng thẳng request p99** để suy ra p99 cuối cùng; hai phân phối không liên kết từng sample và phép cộng phân vị không đúng nói chung.

### 5.1. Timeline minh họa

~~~text
Time (ms)    0      50     100    150    200    250    300
             |------|------|------|------|------|------|

Request A:   [work =======][STW GC pause ===][work][response]
Request B:         [waiting/dispatch][STW GC pause ===][work]
Request C:                [queued during STW =======][work]

GC:                       [  120 ms pause  ]
~~~

Thời điểm pause quyết định ảnh hưởng tới từng request. Request đã hoàn thành trước pause không bị kéo dài; request bắt đầu trong pause có thể chờ JVM/worker tiếp tục. Với asynchronous I/O, một số hoạt động OS/network vẫn tiến triển trong khi Java mutators dừng, nên **không mặc định toàn bộ wall-clock pause được cộng như nhau cho mọi request**.

### 5.2. Quan sát p50, p95, p99 và p99.9

| Tình huống | P50 | P95/P99 | Điều cần nghi ngờ |
|---|---|---|---|
| Nhiều requests nhanh, ít requests trùng GC pause dài | Gần bình thường | Spike rõ | STW/safepoint tail amplification |
| GC pauses ngắn nhưng rất thường xuyên và concurrent CPU cao | Có thể tăng | Có thể tăng | GC CPU overhead/allocation pressure |
| Mọi requests chậm cùng lúc với DB query latency tăng | Tăng | Tăng | DB/downstream hoặc GC là hậu quả |
| RPS tăng, Tomcat busy threads/queues tăng | Tăng nhẹ hoặc mạnh | Spike | Saturation/queueing, cần phân biệt gốc |
| GC logs bình thường, request p99 xấu | Bình thường hoặc tăng | Xấu | Pool wait, I/O, locks, proxy, client network |

**P99 latency** là một phân vị của requests đã được đo trong một cửa sổ/thống kê phù hợp; không phải “99% tất cả requests luôn nhanh”. Nếu có sampling hoặc đo chỉ successful requests, bạn có thể bỏ qua timeouts — nhóm requests thường đau nhất.

### 5.3. Coordinated omission

Một công cụ load test theo mô hình closed-loop có thể ngừng tạo requests khi JVM đang pause, rồi ghi nhận số requests ít hơn trong khoảng downtime. Kết quả p99 có thể **đẹp giả** vì những arrivals lẽ ra xuất hiện trong khoảng pause đã không được đo.

Với bài test GC/tail latency, phân biệt arrival rate, completed rate và client-observed latency; dùng load generator biết kiểm soát **coordinated omission** nếu có thể. Không dùng throughput trung bình hoặc server-side handler timer làm thước đo duy nhất.

### 5.4. Hệ quả ở proxy và timeout

Trong một STW pause:

1. Java handler có thể chưa kịp tạo hoặc hoàn tất response.
2. Reverse proxy vẫn có các timeout riêng cho upstream.
3. Nếu pause cộng queueing vượt timeout, proxy có thể trả `504` hoặc đóng upstream connection.
4. Tomcat sau khi resume có thể vẫn tiếp tục code xử lý dù client đã bỏ đi, tùy framework và cancellation.

Vì vậy, một spike 504 **có thể liên quan** GC nhưng 504 một mình không chứng minh GC. Cần so timestamp giữa proxy logs, request traces, GC pauses và worker concurrency.

## 6. GC metrics nào thật sự hữu ích?

Không nên giám sát chỉ bằng “% heap used”. Một dashboard cần mô tả bộ nhớ, hoạt động GC và ảnh hưởng lên dịch vụ.

| Metric | Định nghĩa | Câu hỏi |
|---|---|---|
| Heap used/committed/max | Bộ nhớ heap tại thời điểm đo | Live-set có tăng sau GC không? |
| Allocation rate | Bytes objects được cấp phát theo thời gian | Mỗi request có tạo nhiều object hơn trước? |
| GC pause duration | Phân phối thời gian STW của GC events | Pause p95/p99/max có vượt mục tiêu? |
| GC pause time rate | Tổng thời gian pause trong window (đúng cách cộng/giới hạn) | Bao nhiêu thời gian ứng dụng bị dừng? |
| GC event frequency | Số events theo loại và thời gian | Tần suất tăng khi workload thay đổi? |
| Post-GC occupancy | Heap còn dùng sau event | Objects sống lâu có tích lũy? |
| Old/tenured occupancy | Dung lượng long-lived objects | Live set hoặc promotion tăng? |
| Promotion/evacuation | Objects sống sót chuyển vùng theo collector | Áp lực old generation/regions? |
| GC CPU | CPU dùng cho GC threads khi bộ đo hỗ trợ | GC tranh CPU với ứng dụng? |
| Safepoint total/sync time | Thời gian đến và thực hiện safepoint | Pause do GC hay operation khác? |
| Direct buffer/metaspace/native | Non-heap memory | Container OOM dù heap khỏe? |
| Request latency and throughput | p50/p95/p99, RPS, errors | Ảnh hưởng người dùng có trùng GC không? |

### 6.1. Thuộc tính JMX không đồng nhất

Java platform MBeans có thể cung cấp `MemoryMXBean`, `GarbageCollectorMXBean`, `MemoryPoolMXBean` và `ThreadMXBean`. `GarbageCollectorMXBean.getCollectionCount()` và `getCollectionTime()` có đơn vị/cách diễn giải phù hợp API, nhưng collectors có thể dùng nhiều MBeans, hoặc thống kê concurrent/pause theo cách khác nhau.

Vì vậy không cộng bừa collection time của nhiều GC MBeans rồi gọi là “% STW time”. Xem **collector cụ thể**, metric descriptions và cách exporter chuyển đổi units. Nếu muốn precision, đối chiếu GC unified logs/JFR pause events.

### 6.2. GC pause % không phải CPU GC %

Ví dụ trong một phút có tổng cộng 300 ms STW pauses được tính không trùng lặp: tỷ lệ pause wall-clock trong cửa sổ này là khoảng **0,5%**, nhưng GC có thể tiêu nhiều CPU ngoài những pauses khi concurrent work diễn ra. Ngược lại, một pause duy nhất 300 ms vẫn có thể vi phạm SLO p99 nghiêm ngặt dù pause ratio trung bình nhỏ.

### 6.3. Heap sawtooth có bình thường không?

Nhiều ứng dụng có đường heap used tăng do allocation rồi giảm sau GC:

~~~text
heap used
   ^
   |     /\       /\        /\
   |    /  \     /  \      /  \
   |___/    \___/    \____/    \____
   +--------------------------------> time
~~~

Đường sawtooth tự nó **không phải memory leak**. Điều đáng nghi là **mức thấp sau GC** tăng dần qua nhiều chu kỳ với workload tương đương và không có nguyên nhân cache warm-up/data growth hợp lệ.

## 7. Các collectors JVM: G1, Parallel, ZGC và Shenandoah

JDK và distribution quyết định collectors nào tồn tại và được hỗ trợ. Đừng kết luận một flag có thể dùng trên Tomcat chỉ vì thấy nó trong một bài viết về một JVM khác.

| Collector | Mục tiêu tổng quát | Đặc điểm cần lưu ý |
|---|---|---|
| **G1 GC** | Cân bằng throughput, heap management và mục tiêu pause | Region-based, young/mixed collections, concurrent marking; vẫn có STW pauses |
| **Parallel GC** | Throughput với parallel STW collection | Có thể phù hợp batch/throughput-first; pauses có thể dài với live set lớn |
| **ZGC** | Low-latency với phần lớn công việc concurrent | Vẫn có STW phases/CPU overhead; generation support phụ thuộc JDK |
| **Shenandoah** | Low-pause concurrent collection | Không phải mọi JDK distribution đều cung cấp; behavior phụ thuộc bản |

### 7.1. G1 GC

G1 dùng regions và phối hợp các giai đoạn concurrent/stop-the-world để quản lý heap. Young collections có thể xảy ra thường xuyên; mixed collections giúp thu gom thêm old regions khi có điều kiện. Khi allocation hoặc live-set quá lớn so với heap/CPU, G1 có thể không đáp ứng pause target và có thể xảy ra các giai đoạn nặng hơn như evacuation failure hoặc Full GC, tùy tình huống.

Một số dấu hiệu cần xem trong logs:

- G1 Evacuation Pause / young normal/mixed events.
- Concurrent mark cycle và thời gian hoàn thành.
- Humongous allocations/regions.
- To-space exhausted / evacuation failure hoặc Full GC.
- Heap occupancy trước/sau event.

Không cứ thấy “G1 Young” là phải đổi collector. Đối chiếu pause distribution và request SLO.

### 7.2. Parallel GC

Parallel GC thường ưu tiên throughput bằng cách dùng nhiều GC threads trong STW phases. Nếu ứng dụng Tomcat không có yêu cầu tail latency chặt, đã có memory headroom và muốn tối đa throughput, đây có thể là một phương án thử nghiệm. Nhưng với dịch vụ tương tác nhạy cảm p99, cần kiểm chứng pauses vì một số workload có STW lâu.

### 7.3. ZGC

ZGC được thiết kế nhằm giảm độ dài pauses bằng xử lý concurrent. Trên **JDK 21**, có hỗ trợ **Generational ZGC** theo cấu hình phiên bản ấy, và các JDK mới hơn có thể thay đổi lựa chọn/mặc định. Vì vậy, đừng đưa một cấu hình `-XX:+ZGenerational` của JDK 21 áp máy móc cho mọi JDK đời khác; kiểm tra flags/tài liệu của **JDK đang chạy**.

ZGC không làm application code tiêu ít CPU tự nhiên và không sửa memory leak. Một ứng dụng allocations cao có thể cần CPU cho concurrent GC; nếu cgroup CPU limit quá thấp, GC khó theo kịp hoặc application throughput có thể giảm.

### 7.4. Shenandoah

Shenandoah thực hiện nhiều công việc GC concurrent nhằm giảm pause; mức có sẵn/phương thức cấu hình phụ thuộc OpenJDK build/vendor/version. Không giả định “máy có Java 17 tức chắc chắn có Shenandoah” mà chưa kiểm tra JVM distribution.

### 7.5. Chọn collector theo SLO, không theo tên

Tiêu chí:

1. Request SLO và tail-latency goal (ví dụ p99 tối đa, error budget).
2. Heap/live-set size, allocation rate và object survival.
3. CPU headroom cho concurrent work và container quota.
4. Throughput phải đạt, startup/warm-up behavior.
5. Khả năng instrumentation/observability và vận hành của tổ chức.
6. JDK version, vendor support và rollout/rollback.

Chỉ so sánh collectors khi **workload, JDK, heap/container limits và load shape đủ tương đương**, và chấp nhận rằng thay đổi collector có thể thay đổi CPU/RSS ngay cả khi pauses giảm.

## 8. JVM flags quan trọng: Xms, Xmx và mục tiêu pause

Các cờ JVM phải đặt ở **Java process startup**, trước khi Tomcat khởi chạy. Một ứng dụng WAR không tự thay đổi max heap của JVM bằng cách sửa `web.xml` hoặc một system property bất kỳ.

### 8.1. Các cờ thường gặp

| Cờ | Ý nghĩa | Lưu ý |
|---|---|---|
| `-Xms` | Initial heap size | Không tự suy ra committed/RSS cố định suốt quá trình |
| `-Xmx` | Maximum Java heap size | Không phải toàn bộ memory limit của process |
| `-XX:+UseG1GC` | Chọn G1 khi JDK hỗ trợ | Có thể đã là mặc định tùy JDK/ergonomics |
| `-XX:MaxGCPauseMillis=N` | Soft goal cho một số collectors như G1 | **Không phải SLA**, JVM không bảo đảm mọi pause nhỏ hơn N |
| `-XX:+UseParallelGC` | Chọn Parallel GC khi hỗ trợ | Thường cần benchmark throughput vs latency |
| `-XX:+UseZGC` | Chọn ZGC khi hỗ trợ | Behavior/flags theo JDK version |
| `-XX:+UseShenandoahGC` | Chọn Shenandoah khi build hỗ trợ | Không áp nếu JVM không cung cấp |
| `-Xlog:gc...` | Unified GC logging trên JDK 9+ | Cú pháp khác logging của JDK 8 |
| `-XX:+HeapDumpOnOutOfMemoryError` | Tạo dump trong một số OOM conditions | File lớn/nhạy cảm, có thể không chạy khi OS kill |

Các flags này **không nên được dán cùng nhau**. Chỉ chọn một collector được hỗ trợ và các mục tiêu/tùy chọn phù hợp; không kết hợp `UseG1GC`, `UseParallelGC` và `UseZGC` trong một JVM.

### 8.2. MaxGCPauseMillis là mục tiêu, không phải deadline

G1 có thể dùng `MaxGCPauseMillis` để cân nhắc kích thước công việc pause và throughput. Nếu đặt goal quá thấp khi live-set lớn hoặc CPU/heap không đủ, GC có thể tốn nhiều công hoặc không đạt goal. Không có bảo đảm mọi GC pause đều nhỏ hơn số đó.

Nếu SLO yêu cầu `p99 < 200 ms`, không suy ra đặt `-XX:MaxGCPauseMillis=20` sẽ đảm bảo request p99 < 200 ms. Requests còn phụ thuộc SQL, proxy queue, network, CPU, locks và nhiều phases GC/safepoint khác.

### 8.3. Xms bằng Xmx có phải luôn tốt?

Việc cấu hình `-Xms` bằng `-Xmx` có thể tránh heap expansion/contraction nhất định và giúp kết quả ổn định cho một số workload, nhưng cũng có thể giữ mức committed memory lớn hơn cần thiết, ảnh hưởng density trong container và không trực tiếp sửa allocation hotspots.

Quyết định cần cân nhắc:

- Live-set/old occupancy sau GC và lượng heap trống thực sự cần.
- CPU/GC pause/throughput dưới tải mục tiêu.
- Container memory limit và non-heap/native headroom.
- Thời gian startup/commit/resident memory.
- Garbage collector đang chọn và cách nó trả bộ nhớ cho OS.

Không lấy “Xms=Xmx” là quy luật bắt buộc cho mọi JVM production.

### 8.4. Ví dụ JVM options cho môi trường lab

~~~bash
# Dành cho JDK có Unified Logging; đây chỉ là ví dụ option.
export CATALINA_OPTS="-Xms512m -Xmx1536m -XX:+UseG1GC \
 -XX:MaxGCPauseMillis=200 \
 -Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M"
~~~

Đây là **fragment trong môi trường lab**, không phải script khởi động đầy đủ. Đừng copy dòng `export` vào console của JVM đã chạy rồi kỳ vọng heap hiện tại thay đổi. Trên Windows, shell/batch syntax khác; có thể dùng `setenv.bat` và cơ chế escape/quoting của Windows.

Trong Tomcat standalone, cấu hình JVM options thường đặt ở `$CATALINA_BASE/bin/setenv.sh` hoặc `setenv.bat`, hay service-manager/container deployment manifests theo cách cài. Không sửa `catalina.sh` của distribution nếu có phương pháp cấu hình chính thống; tránh ảnh hưởng nâng cấp.

**Lưu ý CATALINA_OPTS vs JAVA_OPTS:** `CATALINA_OPTS` thường dành cho Tomcat start/run JVM, còn `JAVA_OPTS` có thể được nhiều scripts/tools sử dụng. Khi chạy dưới systemd/service wrapper hoặc container image, những biến này có thể không được đọc nếu startup path khác. Cần xác minh **effective JVM command line/flags**.

### 8.5. Kiểm tra flags đã có hiệu lực

Ví dụ với JVM có quyền dùng `jcmd`:

~~~bash
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
~~~

Các lệnh này cần attach permissions phù hợp, JDK tools có mặt, JVM cùng user/được quyền và process không chặn attach. Không phải mọi build/version đều có cùng output. Không đọc thông tin nhạy cảm rồi đưa lên ticket công khai; command line hoặc system properties có thể chứa secrets.

## 9. Bật GC logging một cách có kiểm soát

Để xác định pause nguyên nhân, **GC logs có timestamp, uptime, level và tags** thường là nguồn bằng chứng quan trọng. Trên JDK 9+, Unified Logging hỗ trợ `-Xlog`.

### 9.1. Ví dụ logging cho GC và safepoint

~~~text
-Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Cấu hình đặt khi khởi động JVM; ghi file theo quyền file và dung lượng disk. Tùy JDK/vendor, tag levels `gc*` có thể tạo rất nhiều log so với `gc`, cần đo overhead/storage. Có thể chọn phạm vi hẹp hơn và bật debug chi tiết trong cửa sổ điều tra ngắn.

Ví dụ mức thấp hơn:

~~~text
-Xlog:gc,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=10,filesize=10M
~~~

Log rotation ở JVM cần được phối hợp với log collector/file management: không để một agent và JVM cùng cố rotate/xóa file theo cách mâu thuẫn. Đừng ghi GC log vào filesystem chỉ có dung lượng rất nhỏ hoặc thư mục webroot có thể tải công khai.

### 9.2. Mẫu log minh họa G1

~~~text
[2026-11-28T12:00:05.123+0700][125.456s][info][gc,start] GC(37) Pause Young (Normal) (G1 Evacuation Pause)
[2026-11-28T12:00:05.155+0700][125.488s][info][gc] GC(37) Pause Young (Normal) (G1 Evacuation Pause) 900M->590M(1536M) 32.0ms
~~~

Dòng là **minh họa format**, không phải output lấy từ server thật. Có thể đọc:

- `GC(37)` là event ID theo format của JVM.
- `900M->590M(1536M)` minh họa used heap trước/sau và heap capacity được báo trong event.
- `32.0ms` là duration được log cho GC pause này theo collector/tag.
- Timestamp/uptime giúp đặt event vào timeline request latency.

Không kết luận “GC đã tiết kiệm 310 MB heap vĩnh viễn” chỉ từ một dòng: heap occupancy tiếp tục thay đổi do requests/cache/live-set và có thể có những vùng chưa được thu gom.

### 9.3. Mẫu safepoint log minh họa

~~~text
[2026-11-28T12:00:05.156+0700][125.489s][info][safepoint] Safepoint "G1CollectForAllocation", Reaching safepoint: 1.2ms, At safepoint: 32.5ms, Total: 33.7ms
~~~

Tên operation/field thay đổi theo JDK, và sample trên chỉ mô tả **cách đọc** hai phần: thời gian đạt safepoint và thời gian ở safepoint. Đừng giả định mọi safepoint event đều do GC hoặc cộng hai dòng GC + safepoint này thành hai pauses độc lập nếu chúng mô tả cùng một operation.

### 9.4. Đồng bộ timestamp và time zone

Proxy logs có thể dùng local timezone, JVM logs có ISO timestamp/uptime và traces có UTC. Để đối chiếu:

- Sử dụng NTP/clock sync trên các nodes.
- Biết timestamp của GC event chỉ ra **start hay end** theo tag.
- Chuyển về UTC hoặc một time base thống nhất.
- Giữ cả JVM uptime khi cần xác minh sự kiện sau restart.
- Tính khoảng thời gian đúng nếu log lines mô tả cùng event ở những phases khác nhau.

Nếu đồng hồ một node lệch vài giây, việc “GC pause xảy ra sau 504” có thể do clock skew, không phải quan hệ nhân quả thực.

### 9.5. JDK 8 không dùng mọi option này

JDK 8 thường dùng nhóm flags như `-XX:+PrintGCDetails` hoặc `-Xloggc:...` tùy distribution và version, không dùng `-Xlog:gc*` theo cách JDK 9+. **Không áp chung một đoạn cấu hình GC logging** cho nhiều JDK major versions mà chưa thử trong staging. Khi có thể, nâng tới JDK bản được hỗ trợ giúp tiếp cận unified logging/JFR và nhiều cải tiến GC.

## 10. JFR: kết nối GC, allocation, CPU và threads

**Java Flight Recorder (JFR)** cung cấp timeline events của JVM giúp thấy GC pauses trong quan hệ với CPU, allocation, safepoints, thread stalls và hoạt động ứng dụng.

### 10.1. Chụp một recording có deadline

~~~bash
# Kiểm tra khả năng JFR và recording hiện có
jcmd <PID> JFR.check

# Khởi tạo recording giới hạn trên staging
jcmd <PID> JFR.start name=tomcat-gc-diagnosis settings=profile duration=90s filename=/tmp/tomcat-gc-diagnosis.jfr
~~~

Lệnh là ví dụ; tùy JDK phiên bản/cấp quyền, cần sửa options. `settings=profile` thường thu nhiều sự kiện hơn cấu hình nhẹ, nên phải xét overhead và phạm vi production. File recording chứa metadata về classes, allocation stacks và có thể dữ liệu nhạy cảm; lưu trong kho bảo vệ, không tự upload lên dịch vụ bên ngoài.

### 10.2. Những event/câu hỏi hữu ích

| Loại sự kiện | Câu hỏi |
|---|---|
| Garbage collection events | Collector đang làm gì? Thời gian event và cause? |
| GC pauses/phases | Phần thời gian STW so với concurrent work? |
| Allocation in new TLAB / outside TLAB | Những call stacks nào cấp phát nhiều? |
| Object count/heap statistics khi có | Live set và class/object patterns? |
| CPU load / execution samples | GC concurrent CPU hay application hotspot? |
| Java monitor enter / thread park | Có lock/starvation cạnh GC không? |
| Socket read/write | Có chờ I/O trùng request latency không? |
| Thread start/end | Có thread churn hoặc leak? |

Event availability/tên field phụ thuộc JDK và JFR settings. Một JFR recording **không tự bao gồm mọi allocation chi tiết**; sample-based allocation events giúp tìm hotspots nhưng không nên suy exact bytes theo từng object từ một sample mà chưa hiểu statistical semantics.

### 10.3. JFR kết hợp GC logs

GC logs hữu ích để đọc detailed collector events, heap occupancy, cause và safepoint. JFR hữu ích để liên hệ thời gian, allocation stacks, CPU work và thread waits. Hai nguồn **bổ sung nhau**; không cần mặc định phải thu cả hai với mức chi tiết tối đa trong production liên tục.

Nếu JFR có allocation stack chỉ ra `ObjectMapper.writeValueAsString` tạo rất nhiều byte arrays, hãy kiểm tra response payload size và serialization path. Giảm allocations có thể làm young GC ít hơn, nhưng cần đo lại application throughput, heap/live-set và response latency.

## 11. Công cụ jcmd, jstat, JMX và OS metrics

### 11.1. Những lệnh quan sát tương đối cơ bản

~~~bash
# JVM heap snapshot metadata, không phải full heap dump
jcmd <PID> GC.heap_info

# Thread dump (có thể nhạy cảm), dùng khi cần phân biệt lock/I/O/GC
jcmd <PID> Thread.print

# GC/utilization statistics theo interval nếu JDK cung cấp jstat
jstat -gcutil <PID> 1000 10
~~~

`jstat -gcutil` thường đưa các vùng occupancy và counters/GC times theo implementation/JDK. Cột young/old, concurrent collectors và tác động của generations khác nhau; không diễn giải mọi cột qua một bảng duy nhất cho ZGC/G1/Parallel.

### 11.2. Native Memory Tracking (NMT)

Nếu process RSS cao hơn heap nhiều hoặc container memory tăng nhưng GC không thấy bất thường, NMT có thể giúp phân loại native memory categories. NMT **thường cần được bật từ JVM startup** với mức phù hợp:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Sau đó, với JDK tương ứng:

~~~bash
jcmd <PID> VM.native_memory summary
~~~

Không kỳ vọng bật NMT bằng một lệnh attach nếu JVM khởi động không có support/flag phù hợp; theo phiên bản có thể cần restart để enable tracking. NMT có overhead và không thấy mọi memory được thư viện native bên ngoài JVM cấp phát; xem nó là công cụ chẩn đoán, không phải phép đo RSS chính xác.

### 11.3. OS và container observability

Quan sát:

- Process RSS và virtual size theo OS.
- Container memory usage, limit và OOM kill events.
- CPU usage, CPU throttling, memory pressure metrics.
- Swapping/page faults khi hệ thống cho phép swap.
- Native direct buffer statistics, active threads và stack memory.
- Disk space của GC logs/JFR recordings/heap dumps.

Một process có heap sau GC ổn định nhưng RSS tăng vẫn có thể bị native memory leak, direct buffer growth, thread leak hoặc filesystem mapping/cache behavior. **Không giải quyết bằng cách tăng Xmx**, vì sẽ thu hẹp headroom cho vùng non-heap/native.

### 11.4. GC MBeans và exporters

Các metric names trong Prometheus/Micrometer/JMX exporter khác nhau theo exporter version. Một ví dụ khái niệm:

~~~text
jvm_gc_pause_seconds histogram
jvm_memory_used_bytes{area="heap"} gauge
jvm_memory_committed_bytes{area="nonheap"} gauge
jvm_threads_live_threads gauge
http_server_request_duration_seconds histogram
~~~

Đây chỉ là labels/metrics minh họa. Khi tổng hợp GC pauses across JVMs, không tính trung bình p99 của từng node để suy ra cluster p99; cần histograms/buckets hợp lệ và cùng labeling/window. Metric labels không dùng raw URL, session IDs hoặc user emails vì gây cardinality explosion và rò rỉ dữ liệu.

## 12. Allocation rate và chi phí tạo objects trong Servlet

Nhiều objects được tạo ra khi parse request, map DTO, chuyển entities thành JSON, chạy template hoặc tạo byte arrays cho network. Thường những object này chết nhanh và collector xử lý tốt, nhưng **allocation rate quá cao** có thể dẫn tới frequent young GC, memory bandwidth pressure, nhiều survivor/promotion và CPU overhead.

### 12.1. High allocation không luôn là leak

Giả sử trong peak traffic:

~~~text
Requests/sec             1,000
Allocated bytes/request  200 KiB
Allocation rate          ~195 MiB/s
Live heap after GC       stable
~~~

Nếu live heap ổn định nhưng allocation rate cao, vấn đề thường là **allocation churn** chứ không phải objects bị giữ lại vĩnh viễn. Churn có thể làm GC work thường xuyên; cần đo có ảnh hưởng request latency/CPU không trước khi tối ưu mọi allocation.

### 12.2. Nguồn allocation phổ biến trong Tomcat webapps

| Nguồn | Ví dụ | Cải tiến cần đo |
|---|---|---|
| JSON serialization | Temporary strings và byte arrays | Streaming, hạn chế payload, reuse configuration |
| Regex validation | Compile regex và Matcher lặp lại | Precompile thread-safe Pattern, tránh catastrophic backtracking |
| Data mapping | Copy nhiều collections/DTOs | Giảm copy không cần, batch/pagination |
| Logging | Format messages/stacktraces dư thừa | Structured logs, tránh tính toán args khi log level off |
| Compression | Buffer intermediate cho gzip/TLS | Chọn buffer/chunk size hợp lý |
| Caching | Cache objects không giới hạn | TTL/size limits, eviction |
| Session state | Lưu object graph lớn trong HttpSession | Lưu IDs/small state, externalize dữ liệu |

Đừng micro-optimize string concat hoặc object wrappers một cách mù quáng; JIT escape analysis/optimization có thể loại bỏ allocations trong một số trường hợp. Ưu tiên **JFR allocation profiling và representative load test**.

### 12.3. Servlet lab tạo allocations có giới hạn

Ví dụ này chỉ dành cho lab/staging cô lập. Nó tạo một lượng objects có giới hạn, không giữ lại vào static field/session.

~~~java
package com.example.lab;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

@WebServlet("/lab/allocations")
public class AllocationLabServlet extends HttpServlet {
    private static final int CHUNKS = 32;
    private static final int CHUNK_BYTES = 16 * 1024;

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        // Khoảng 512 KiB arrays/request; tránh chạy với concurrency lớn.
        List<byte[]> chunks = new ArrayList<>(CHUNKS);
        long checksum = 0L;
        for (int i = 0; i < CHUNKS; i++) {
            byte[] data = new byte[CHUNK_BYTES];
            data[0] = (byte) i;
            data[data.length - 1] = (byte) (i + 1);
            checksum += data[0] + data[data.length - 1];
            chunks.add(data);
        }
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println("checksum=" + checksum
                + ",chunks=" + chunks.size());
    }
}
~~~

Tổng requested array payload khoảng `32 × 16 KiB = 512 KiB` mỗi request, chưa tính object headers/List overhead. Đây **không phải phép đo allocation rate chính xác** vì JVM/JIT/runtime có thể tối ưu phần công việc và giá trị thực phụ thuộc workload. Giữ rate và duration nhỏ, dùng JFR/metrics để xác nhận; không gửi nhiều request đồng thời nhằm ép GC ở production.

### 12.4. Vì sao không giữ byte[] trong static?

Nếu đổi code lab thành:

~~~java
private static final List<byte[]> RETAINED = new ArrayList<>();
~~~

rồi liên tục thêm arrays mà không giới hạn, bạn đã tạo một **retention leak pattern**: object vẫn reachable qua static reference nên GC không thể thu hồi. Không triển khai đoạn này thành endpoint thực tế. Nếu cần học cách phân biệt leak và churn, dùng test harness cô lập với số lượng cấp phát được giới hạn và có cleanup.

## 13. Memory leak và live-set sau GC

**Memory leak trong Java** thường là những objects không còn cần về mặt nghiệp vụ nhưng vẫn còn reachable bởi references mà ứng dụng quên giải phóng. Vì JVM vẫn thấy chúng reachable, GC thu gom đúng luật nhưng **không thể** thu hồi.

### 13.1. Hai biểu đồ dễ nhầm

~~~text
Healthy allocation churn:
heap used   /\/\  /\/\  /\/\
post-GC     ----  ----  ----   (approximately stable)

Possible retained-heap growth:
heap used   /\/\_ /\/\__ /\/\___
post-GC     ____/ ____/ ____/  (rising floor)
~~~

Mức post-GC thấp tăng **không chắc chắn** là leak: cache warm-up, tăng số active sessions, batch processing hoặc dataset growth là nguyên nhân hợp lệ. Phải giữ tải và nghiệp vụ tương đương, xem object histogram/retained paths khi có phép điều tra được phép.

### 13.2. Nguồn giữ objects hay gặp

- `static Map/List` không giới hạn size hoặc TTL.
- `HttpSession` chứa object graph lớn hoặc session timeout quá dài.
- ThreadLocal/MDC không được `remove()` khi Tomcat worker threads được tái sử dụng.
- Scheduled executors, background threads, listeners không được dừng khi Context stop.
- Connection/ResultSet/stream không đóng, gián tiếp giữ buffers và references.
- Unbounded queues của async jobs hoặc caches.
- External libraries giữ callbacks/listeners của webapp.
- Classloader leak sau hot redeploy.

### 13.3. Vì sao tăng Xmx chỉ trì hoãn leak?

Nếu objects không cần thiết vẫn được giữ, live-set tăng đến khi chạm giới hạn heap. Tăng `-Xmx` làm thời gian đến sự cố dài hơn nhưng có thể làm pauses/memory usage lớn hơn và ảnh hưởng các process khác. Cần tìm **reference chain** giữ object và sửa lifecycle/eviction, không chỉ tăng heap.

### 13.4. Session và distributed deployment

Một `HttpSession` có thể chứa giỏ hàng, danh sách quyền, results hoặc cache per-user. Nếu nhiều users, mỗi session giữ một lượng nhỏ object cũng có thể làm heap tăng mạnh. Với replication/external session store, mô hình dùng RAM/serialization thay đổi; phải đo ở mỗi node và backend.

Ví dụ thiết kế kém:

~~~java
request.getSession().setAttribute(
        "allOrders", loadEveryOrderForUser());
~~~

Nếu `allOrders` là một collection lớn và session sống lâu, object graph khó thu gom. Ưu tiên pagination, lưu reference IDs hoặc lấy dữ liệu theo request khi cần; không giữ toàn bộ data trong session chỉ vì có sẵn JVM heap.

## 14. Classloader leak khi redeploy WAR trên Tomcat

Một điểm riêng của Tomcat là mỗi web application thường có **webapp classloader** quản lý `WEB-INF/classes` và `WEB-INF/lib`. Khi redeploy, Tomcat cần bỏ tham chiếu tới classloader cũ để classes, static fields và objects của phiên bản WAR trước đủ điều kiện GC.

~~~mermaid
flowchart TD
    R[Tomcat running] --> CL1[Old Webapp ClassLoader]
    CL1 --> O[Old classes / static fields]
    R --> X[Shared Executor or non-daemon thread]
    X --> TL[ThreadLocal / context classloader reference]
    TL --> CL1
    R --> CL2[New Webapp ClassLoader]
    CL2 --> NEW[New classes]
    CL1 -.->|still reachable via thread| LEAK[Old version cannot be reclaimed]
~~~

Sơ đồ giả lập một reference path khiến classloader cũ còn reachable. Không phải mọi thread/ThreadLocal tự động gây leak; cần có reference thực sự từ GC roots hoặc library lifecycle giữ old classloader.

### 14.1. Dấu hiệu sau nhiều lần redeploy

- Metaspace hoặc loaded class count tăng dần qua nhiều redeploy.
- Heap/live-set tăng dù số active users không đổi.
- Tomcat cảnh báo `ThreadLocal` hoặc thread đã được webapp tạo nhưng không dừng.
- Nhiều classloader instances của các version cũ xuất hiện trong heap/class histogram.
- Threads/buffers/sessions cũ không giải phóng.

Tomcat có một số **memory leak protection/detection** theo version, có thể cảnh báo khi webapp tạo thread, dùng ThreadLocal hoặc đăng ký JDBC driver. Nhưng các cơ chế này không thể bảo đảm cleanup mọi thư viện/ứng dụng tự tạo. Cần sửa lifecycle ở ứng dụng.

### 14.2. ServletContextListener cleanup

Ví dụ minh họa một ứng dụng tự sở hữu ScheduledExecutorService và dừng nó khi Context bị hủy:

~~~java
package com.example.orders;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

@WebListener
public class BackgroundJobLifecycle implements ServletContextListener {
    private ScheduledExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newSingleThreadScheduledExecutor();
        // Trong ví dụ này chưa schedule task nào.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (executor == null) return;
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Mẫu chỉ minh họa cách quản lý resource **do webapp sở hữu**. Trong production, cần đảm bảo tasks biết xử lý interruption, không giữ references dài hạn sau shutdown và không tạo một executor mới cho mỗi Servlet/request. Không đóng Tomcat-managed shared Executor/JNDI DataSource mà ứng dụng không sở hữu.

### 14.3. ThreadLocal và MDC

Tomcat tái sử dụng worker threads qua nhiều requests, nên một ThreadLocal được set mà không remove có thể giữ object hoặc context của request cũ:

~~~java
REQUEST_CONTEXT.set(context);
try {
    handleRequest();
} finally {
    REQUEST_CONTEXT.remove();
}
~~~

Đây là pattern, không phải lớp Java đầy đủ. Với async Servlet, callbacks và thread-switching, phải quản lý context propagation/cleanup ở **mọi** execution path. Không coi `finally` trên thread khởi đầu đủ để xóa các ThreadLocal được set ở threads khác.

### 14.4. Classloader leak khác code cache/JIT warm-up

Sau deploy, loaded classes và JIT compilations tăng tự nhiên. Nếu chỉ nhìn metaspace tăng vài phút sau startup mà kết luận leak, có thể là false positive. Kiểm tra **nhiều chu kỳ redeploy**, full/concurrent class unloading và classloader counts với workload tương đương; không cưỡng bức Full GC trên production để đo sạch khi chưa có kế hoạch.

## 15. Humongous objects, large payloads và GC

Trong G1, một object rất lớn so với region size có thể được gọi là **humongous allocation** và được quản lý theo đường đi riêng, làm tăng áp lực regions/heap fragmentation hoặc thúc đẩy GC activity trong một số workloads. Ngưỡng liên quan region size/JDK, không phải một kích thước byte cố định cho mọi heap.

Nguồn thường gặp:

- Tạo một `byte[]` lớn chứa toàn bộ upload/download.
- Serialize toàn bộ báo cáo thành một String/byte array.
- Đọc cả file/video vào heap thay vì streaming.
- Tạo JSON/XML tree khổng lồ.
- Giữ response/cache object lớn suốt nhiều requests.

Hướng xử lý:

1. Xác định allocation stack bằng JFR/heap diagnostics phù hợp.
2. Giảm payload và chia trang kết quả.
3. Streaming/chunked processing khi hợp đồng API và libraries hỗ trợ.
4. Đặt request/upload size limits, validation và bounded buffers.
5. Kiểm tra response latency, memory overhead và backpressure.

Không tăng region size hay thay collector ngay khi thấy một lần humongous event; cần đo tần suất, retention, heap headroom và GC pause impact.

## 16. Native memory và Container OOMKilled

Một process Tomcat có thể bị OS/container kill do vượt **memory limit** mà JVM chưa kịp báo `java.lang.OutOfMemoryError: Java heap space`.

### 16.1. Phân biệt các failure modes

| Triệu chứng | Khả năng | Dữ liệu cần xem |
|---|---|---|
| `OutOfMemoryError: Java heap space` | Không đủ heap hoặc live-set/leak | Heap/GC logs, OOM dump nếu có |
| `OutOfMemoryError: Metaspace` | Class metadata/classloader retention | Loaded/unloaded classes, redeploy history |
| `OutOfMemoryError: Direct buffer memory` | Direct buffer usage vượt khả năng | NIO/direct metrics, allocation paths, direct limit |
| `unable to create native thread` | Không đủ native memory hoặc process/thread limits | Thread count, stacks, ulimit/pids cgroup |
| Container `OOMKilled` | Memory usage vượt cgroup limit | Container events/RSS, native/heap headroom |
| Process kill code `137` (Linux context) | Có thể bị SIGKILL/OOM, nhưng không chắc | Orchestrator/OS OOM events và process logs |

Không kết luận mọi exit 137 đều do OOM: một process bị người vận hành/automation gửi SIGKILL cũng có thể có exit code tương tự. Đọc pod events, kernel/cgroup OOM counters và logs.

### 16.2. Sizing cho container

Một công thức **budget planning**, không phải giá trị luôn cố định:

~~~text
Container memory budget
  >= heap committed/headroom
   + metaspace/class metadata
   + direct/off-heap buffers
   + thread stacks
   + code cache/JVM native structures
   + libraries, memory mappings, OS/accounting margin
~~~

Nếu container limit chỉ lớn hơn `Xmx` một chút, native allocations và file-backed memory accounting có thể làm process bị kill trước khi Java heap đạt max. Ngược lại để `Xmx` quá nhỏ so với live-set có thể tạo GC thrashing dù container còn nhiều RAM.

Với JDK hiện đại, có container-awareness/ergonomics cho heap sizing (ví dụ percentage-based flags), nhưng không suy mọi JVM build nhận đúng memory limit như nhau. Luôn kiểm tra effective `MaxHeapSize`/flags và cgroup metrics trên runtime.

### 16.3. Thread counts cũng tiêu bộ nhớ

Tăng Tomcat `maxThreads` hoặc tạo nhiều ScheduledExecutors có thể tiêu thêm native stacks và objects, chưa kể các request đang giữ buffers/sessions. Khi công việc CPU-bound, nhiều threads có thể tăng context switching mà không tăng throughput. Khi I/O-bound, cũng nên cân nhắc bounded concurrency và downstream capacity thay vì vô hạn threads.

### 16.4. Tập trung vào RSS, không chỉ heap

Nếu heap sau GC luôn quanh `600 MiB` nhưng RSS tăng qua nhiều lần deploy, kiểm tra metaspace, classloaders, direct buffers, native libraries và stack counts. NMT (nếu đã bật) kết hợp OS metrics sẽ hữu ích hơn việc tăng `-Xmx`, vì heap tăng còn có thể khiến RSS tệ hơn.

## 17. Xác nhận GC có thực sự gây chậm HTTP request?

Hai biểu đồ tăng cùng lúc là **tương quan**, không tự chứng minh quan hệ nhân quả. Cần xây dựng timeline với nguồn đo nhất quán và tìm bằng chứng request bị ảnh hưởng bởi GC/safepoint thay vì JDBC/HTTP client/proxy.

### 17.1. Bộ dữ liệu cần ghép

| Nguồn | Thông tin | Giới hạn |
|---|---|---|
| Load balancer | End-to-end latency, 502/503/504, RPS, upstream time | Có thể không thấy lý do JVM dừng |
| Tomcat AccessLogValve | Status, duration, request ID/route an toàn | Không phải lúc nào đo trọn queue/proxy |
| Application tracing | Spans per request/SQL/HTTP calls | Sampling, missing spans khi timeout |
| GC unified logs | GC start/end, cause, heap before/after, pauses | Không gắn trực tiếp với request ID |
| Safepoint logs | Sync và at-safepoint durations | Không phải operation nào cũng là GC |
| JFR | GC, allocation, CPU/thread/safepoint | Recording settings có thể thiếu event |
| JVM/OS metrics | CPU, CPU throttling, heap/RSS, GC time | Aggregation window có thể làm mờ spikes |
| DB/downstream | SQL/remote latency, locks, timeouts | Có thể là root cause khác |

### 17.2. Trình tự correlation

1. Chọn **một khoảng p99 spike cụ thể**, ví dụ 12:00:05–12:00:07 UTC; xác định node Tomcat phục vụ.
2. Đọc request latency và upstream timing từ proxy, chỉ lấy route label/request ID an toàn.
3. Đặt GC và safepoint events của **đúng JVM instance** lên cùng time axis.
4. Kiểm tra event có dừng mutators trong khoảng request đang active hay không, và duration có cùng bậc với phần latency tăng.
5. Đối chiếu CPU throttling, Executor queue, JDBC borrow wait, DB query/HTTP client durations.
6. Nếu có request trace, phân biệt Java code run time, I/O wait, queueing, GC suspension hoặc missing gap.
7. Xác định ảnh hưởng lặp lại qua nhiều lần pause/workload; tránh kết luận từ một request duy nhất.
8. Đưa ra phép thay đổi an toàn để kiểm chứng và so kết quả trước/sau.

### 17.3. Một timeline minh họa

~~~text
12:00:05.100  GET /orders/{id} begins on Tomcat A
12:00:05.125  SQL finishes
12:00:05.130  JVM begins STW GC
12:00:05.370  JVM ends STW GC (240 ms)
12:00:05.385  Servlet completes response

App CPU work apart from pause: ~45 ms
Observed request wall time:    ~285 ms
~~~

Đây là ví dụ dựng để phân tích, không phải phép cộng tuyệt đối. Nếu request trace không đo JVM pauses trực tiếp, khoảng giữa spans có thể thể hiện suspension nhưng cũng có thể do scheduling/locks hoặc instrumentation gaps. Cần thêm JFR/safepoint evidence.

### 17.4. Khi GC không phải nguyên nhân

Ví dụ khác:

~~~text
12:00:05.100  GET /orders/{id} begins
12:00:05.120  Thread enters JDBC query
12:00:05.130  G1 young pause begins
12:00:05.145  G1 young pause ends (15 ms)
12:00:06.250  JDBC query returns (DB lock wait ~1.1s)
12:00:06.270  Response completes
~~~

Mặc dù GC event xảy ra trong request, nó không giải thích hơn một giây latency. Thủ phạm chính có thể là **DB lock**. Đừng đổi collector chỉ vì event trùng thời điểm.

### 17.5. Pause spikes và số request bị ảnh hưởng

Một JVM pause cùng lúc nhiều threads có thể tạo “dải ngang” spike trong traces của nhiều requests trên cùng node. Nếu chỉ một route/tenant chậm còn routes khác ổn định, nghi vấn nên chuyển sang logic nghiệp vụ hoặc dependency của route đó, trừ khi workload/request timing đặc thù khiến chỉ một nhóm trùng pause.

Với load balancing nhiều Tomcat instances, một node có pauses dài có thể tạo p99 ở một phần requests; **average cluster CPU/GC metrics** có thể che sự bất thường. Dùng labels node/instance, JDK version, app version, heap max và collector.

## 18. GC thrashing, promotion failure và Full GC

**GC thrashing** là tình trạng JVM tiêu nhiều công sức thu gom nhưng thu hồi không đủ hoặc nhanh chóng lại thiếu bộ nhớ. Có thể thấy CPU GC cao, throughput thấp, pauses dày, allocation thất bại và cuối cùng OutOfMemoryError.

### 18.1. Các tín hiệu nguy hiểm

- Post-GC heap occupancy cao và tiếp tục tăng.
- GC cycles liên tiếp, rất ít reclaimed memory.
- Old/tenured occupancy gần giới hạn hoặc humongous allocations tăng.
- Full GC/promotion/evacuation failures xuất hiện trong logs.
- Request p99 và error rate tăng, worker throughput giảm.
- Allocation pressure hoặc leak được xác nhận bằng profiling.

Không quy mọi Full GC cho “heap quá nhỏ”. Trigger có thể do explicit GC, allocation failure, metadata/class unloading hoặc collector-specific behavior. Phải đọc `cause` và chuỗi events liên quan.

### 18.2. Một anti-pattern: restart để xóa bằng chứng

Restart JVM có thể tạm đưa heap used về mức thấp, làm hệ thống có vẻ ổn, nhưng nếu code tiếp tục giữ objects không cần thiết, lỗi sẽ quay lại. Với điều tra leak cần thu metrics/recording trước restart nếu an toàn; **không trì hoãn phục hồi dịch vụ chỉ để lấy heap dump** khi memory đã cạn nguy hiểm.

### 18.3. Khi heap quá nhỏ so với live set

Giả sử live-set hợp lệ là `1.5 GiB` và heap max chỉ `1.6 GiB`; JVM có rất ít headroom cho allocations ngắn hạn và concurrent collector work. Có thể có pauses dài hoặc allocation failures dù code không leak.

Một sizing phù hợp phải tính live set, peak allocations, collector overhead, GC goals và container memory. Nhưng tăng heap cũng phải giữ room cho metaspace/native buffers, không đặt `Xmx` sát container limit.

### 18.4. Khi heap quá lớn có gây vấn đề?

Heap lớn không tự động gây pause dài cho mọi collector. Tùy collector, live-set/region work và cách heap sử dụng, dung lượng lớn có thể tăng khả năng tích lũy data, làm một số phases tốn thời gian hơn hoặc khiến container density kém. Không kết luận “heap càng lớn thì GC càng chậm” như quy luật chung; đo actual pause distribution và throughput.

## 19. Heap dump, class histogram và chi phí chẩn đoán

Khi nghi retained-heap leak, cần biết **object types, retained sizes và reference paths**. Những phép quan sát có độ can thiệp khác nhau.

### 19.1. Một số lệnh JVM

~~~bash
# Thống kê heap, tương đối nhẹ
jcmd <PID> GC.heap_info

# Class histogram: tùy JDK/cờ có thể gây safepoint hoặc ảnh hưởng lớn
jcmd <PID> GC.class_histogram

# Heap dump khi được phê duyệt và có đủ dung lượng
jcmd <PID> GC.heap_dump /secure/diagnostics/tomcat-heap.hprof
~~~

**Đặc biệt cẩn trọng:** heap dump có thể chứa password, refresh tokens, personal data và session contents; file có thể rất lớn, quá trình thu dump có thể gây pause/CPU/disk pressure. Không chạy trên production chỉ vì tò mò hoặc truyền file qua chat/ticket không bảo vệ.

### 19.2. Cờ tạo heap dump khi OOM

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure/diagnostics
~~~

Cần:

- Thư mục có đủ dung lượng và quyền ghi an toàn.
- Chính sách encryption, access control và retention.
- Thử trong staging để biết dump có thực sự được tạo.
- Quy trình chuyển/đọc dump không làm lộ dữ liệu khách hàng.

Nếu container bị OOMKilled trực tiếp từ kernel/cgroup, **JVM không bảo đảm kịp ghi heap dump**. Phải giữ logs/metrics ở bên ngoài process và đọc orchestrator events.

### 19.3. Object histogram không cho toàn bộ nguyên nhân

Thấy nhiều `byte[]` hay `String` không nói được **ai đang giữ chúng**; chúng có thể thuộc cache hợp lệ, sessions hoặc request buffers. Cần retained path/dominator tree trong heap analyzer, code lifecycle và workload context. Không xóa cache hay giảm session timeout một cách mù quáng mà chưa xét yêu cầu nghiệp vụ.

### 19.4. Khi nào cần Native Memory Tracking?

Nếu heap sau GC ổn định nhưng RSS/native use tăng, heap dump thường không giải thích đầy đủ. NMT và OS process memory/cgroup metrics có thể cho thấy categories tăng (threads, class, code, GC, internal, arena...). Native memory có thể do JNI libraries hoặc third-party allocations không được NMT thấy hết; có thể cần native profilers được tổ chức phê duyệt.

## 20. GC, Tomcat worker pool và chuỗi nghẽn dây chuyền

Một GC pause ngắn trên JVM không nhất thiết làm server sập. Nhưng dưới tải cao và ít headroom, nó có thể kéo các hàng đợi tăng:

~~~mermaid
flowchart LR
    GC[STW pause / GC CPU pressure] --> W[Workers stop or progress slower]
    W --> Q[Incoming HTTP work queues increase]
    Q --> L[p95/p99 latency rises]
    L --> TO[Proxy/client timeouts]
    TO --> RT[Retries and connection churn]
    RT --> LOAD[More work after recovery]
    LOAD --> A[More allocation and possible GC pressure]
~~~

Đây là **một vòng phản hồi có thể xảy ra**, không phải mọi GC pause đều dẫn đến retry storm. Phụ thuộc request rate, timeouts, buffer, autoscaling, retry budgets và sức chứa của Tomcat/DB.

### 20.1. Bảo vệ hệ thống ở nhiều tầng

- Bounded request/worker queues và backpressure.
- Reasonable timeouts theo end-to-end deadline.
- Retry budget và idempotency cho operations có side effects.
- Không cho một node vừa GC-heavy tiếp nhận toàn bộ traffic nếu pool khác còn khỏe, nhưng không “kill” node chỉ vì một young GC bình thường.
- Sufficient CPU/memory headroom để GC concurrent work.
- Alert dựa trên **GC pause tail + user latency + queue metrics**, không chỉ số lần young GC.

### 20.2. JDBC pool có thể trở thành nạn nhân

Nếu Servlet đang giữ JDBC connection khi JVM STW, connection có thể không được trả về đúng lúc mặc dù DB đã xử lý xong. Active pool tăng/borrow wait tăng, rồi Tomcat workers bị chiếm. Kết quả nhìn giống JDBC pool exhaustion.

Phân biệt với database chậm bằng timeline:

| Nếu gốc là GC | Nếu gốc là DB |
|---|---|
GC pause/STW hay throttling tăng trước | SQL/lock/network latency tăng trước |
| Workers trên nhiều routes tạm dừng cùng lúc | Routes phụ thuộc DB bị ảnh hưởng nhiều |
| DB server có thể vẫn nhanh | DB query/lock metrics bất thường |
| JDBC connection bị giữ trong pause | JDBC connection bị giữ vì query đang chạy/chờ |

Không tăng `maxTotal` hoặc `maxThreads` trước khi xác định nguyên nhân đầu tiên.

### 20.3. Safepoint và ứng dụng async

Async Servlet cho phép giải phóng một worker trong lúc chờ external I/O, nhưng Java callbacks, request handlers và application continuations vẫn cần JVM execution. STW có thể làm chậm việc schedule/hoàn tất callbacks; không thể “né GC pause” bằng cách đổi synchronous Servlet sang AsyncContext mà không thay đổi allocation/live-set.

## 21. Bốn ca chẩn đoán có cùng triệu chứng request p99 cao

### 21.1. Case A — Young GC thường xuyên vì serialization

Giả định dữ liệu ở một node:

~~~text
HTTP request p99          450 ms (baseline 120 ms)
Request rate              600 req/s
Post-GC heap occupancy    relatively stable
Allocation rate           rapidly increased
G1 young GC frequency     rapidly increased
GC pause max              60 ms
JFR allocation stacks     JSON serialization / large DTO mapping
Database p99              unchanged
~~~

Đây là **allocation pressure** chứ chưa chắc leak. Một vài young GC pauses không thể đơn độc giải thích mọi 450 ms request, nhưng GC frequency, CPU consumption và serialization work có thể cùng tăng.

Hướng xử lý:

1. Xem change gần đây có tăng payload/DTO fields không.
2. Kiểm tra JFR allocation samples và request size distribution.
3. Giảm unnecessary copies/collections, áp pagination hoặc streaming hợp lý.
4. Xác minh post-GC live heap ổn định, CPU/GC overhead giảm.
5. Đo lại p99 với cùng workload trước khi thay `Xmx` hoặc collector.

### 21.2. Case B — Full GC và live-set tăng sau nhiều lần redeploy

Giả định:

~~~text
Tomcat WAR redeploys       12 times
Old classloader count     increasing
Metaspace                 growing
Heap after GC             growing
Tomcat log                webapp-created background thread warning
Occasional long GC        observed
~~~

Đây là lý do nghi **classloader/resource leak**, chưa được xác nhận chỉ bởi số redeploy. Cần:

- Kiểm tra listener/executor/ThreadLocal cleanup.
- Đánh giá references giữ classloader cũ với tools có quyền.
- Đo loaded/unloaded class counts và metaspace sau redeploy.
- Sửa resource lifecycle rồi kiểm chứng qua nhiều chu kỳ staging.
- Không coi restart JVM là giải pháp lâu dài; restart chỉ có thể giải phóng references của process đã kết thúc.

### 21.3. Case C — JDBC chậm, GC chỉ tình cờ xuất hiện

Giả định:

~~~text
HTTP request p99        3.0 s
GC max pause            25 ms
GC total pause ratio    low
JDBC pool active        30/30
JDBC borrow p99         2.0 s
SQL lock wait p99       1.5 s
Tomcat CPU              low/moderate
~~~

Lỗi chính có thể là database lock, query/transaction duration kéo dài rồi gây pool starvation. Đổi sang ZGC hoặc tăng heap khó giúp. Thu query plans/DB lock timeline và giải quyết transaction contention.

### 21.4. Case D — Cgroup OOMKilled dù heap chưa đầy

Giả định:

~~~text
Container memory limit   2 GiB
JVM -Xmx                 1.8 GiB
Heap used after GC       1.1 GiB
Direct buffers           increasing
Thread stacks/native     significant
Container event          OOMKilled
GC logs                  no Java heap OOME observed
~~~

Đây là tình huống cần xem **native memory/RSS/limit**, không kết luận GC “không dọn nổi heap” khi heap chưa chạm trần. Điều chỉnh memory budgets, direct buffer lifecycle hoặc thread counts, và không đặt `Xmx` sát limit nếu không có native headroom.

## 22. Quy trình tuning GC theo mục tiêu latency

Tuning một JVM phục vụ HTTP phải đo cả **p99 request latency, RPS, error rate, GC pauses, GC CPU, heap/RSS và downstream performance**. Nếu chỉ tối ưu một chỉ số GC mà làm application throughput giảm, kết quả có thể không chấp nhận được.

### 22.1. Bước 1: xác định SLO và baseline

Ví dụ yêu cầu:

~~~text
Route orders.read:
  p99 client latency target = 250 ms
  error rate target         = based on service SLO
Peak throughput baseline    = 500 req/s
JVM/container memory limit  = 4 GiB
Collector                   = G1 on selected JDK build
~~~

Chỉ là giả định. Cần đo thật ở cả peak và bình thường: p50/p95/p99, request concurrency, GC events, heap after GC, CPU quota, allocation rate, warm-up và database/query latency.

### 22.2. Bước 2: tìm bottleneck đầu tiên

Nếu:

- **Allocation rate cao, post-GC heap ổn định:** tối ưu allocation hot paths trước.
- **Post-GC occupancy tăng:** tìm retention/session/cache/classloader leak.
- **GC pause dài do heap quá sát live-set:** xem heap sizing/headroom hoặc collector tương thích.
- **CPU throttling cao:** tăng CPU quota hoặc giảm concurrent GC/application work theo kế hoạch.
- **Native/RSS OOM:** xem non-heap/direct/stacks/NMT trước khi tăng heap.
- **DB wait tăng trước request p99:** giải quyết DB/pool, không tùy tiện đổi GC.

### 22.3. Bước 3: chỉ thay một nhóm biến

Ví dụ an toàn hơn trong staging:

~~~text
Experiment 1: Keep G1, same Xmx; reduce large response allocations
Experiment 2: Same code/traffic; adjust heap headroom
Experiment 3: Same heap/code/traffic; compare supported collector
~~~

Không đồng thời thay `Xmx`, collector, JDK major version, session policy, number of nodes và proxy timeout rồi kết luận “ZGC tốt hơn” nếu p99 giảm. Các biến khác đã thay đổi nên không phân biệt được nguyên nhân.

### 22.4. Bước 4: đo tradeoffs

| Chỉ số | Khi cải tiến tốt | Khi cần cân nhắc lại |
|---|---|---|
| GC pause p99/max | Giảm phù hợp SLO | Giảm nhưng request p99 không đổi |
| Request p99/timeout | Giảm ở cùng load shape | Tăng do CPU concurrent GC |
| Throughput | Giữ/tăng | Giảm vì CPU/memory barrier overhead |
| Process CPU | Trong quota và có headroom | GC CPU áp sát quota |
| RSS/container memory | Dưới limit với margin | Native+heap gây OOM |
| GC after-heap | Ổn định với workload | Tăng vì leak chưa sửa |
| DB latency | Không xấu đi | Nhiều requests sau tuning làm DB quá tải |

### 22.5. Bước 5: rollout có rollback

Với cụm Tomcat sau load balancer:

1. Chọn một canary node, cùng JDK/host class/capacity.
2. Drain node và áp JVM flags qua deployment manifest/service configuration.
3. Restart node (phần lớn GC/heap flags yêu cầu JVM restart).
4. Xác nhận startup, collector hiệu lực, `Xmx` thực tế và memory limit.
5. So request latency/GC/RSS và downstream behavior với control nodes cùng tải.
6. Cho node trở lại pool với warm-up/slow start nếu cần.
7. Chỉ mở rộng rollout khi đã đạt tiêu chí; có phương án quay lại JVM flags/collector trước đó.

Không đồng nhất việc bật flag trong file với flag **đã có hiệu lực**. Dùng `jcmd VM.flags` hoặc startup logs để xác minh.

## 23. Load test GC và p99 một cách có ý nghĩa

### 23.1. Chuẩn bị môi trường

- Tomcat/JDK versions, collector và flags được ghi lại rõ.
- CPU/memory limits giống hoặc đủ đại diện production.
- Datasets, session sizes, cache warm-up và WAR version cố định.
- Database/downstream capacity có isolation, không bị nhiễu bởi test khác.
- Số Tomcat nodes và load balancer routing rõ ràng.
- Client load generator có đủ tài nguyên.
- Time synchronization và khả năng ghi GC logs/JFR.

### 23.2. Workload phải đại diện

Một endpoint `/health` chỉ trả 200 thường allocation rất thấp và không tạo pressure như parse JSON lớn, render JSP, session creation, database result mapping hoặc compression. Chọn request mix phản ánh nghiệp vụ thật, tỷ lệ writes/reads, response size và keep-alive/HTTP/2.

Với workload có session affinity, bảo đảm load phân phối công bằng; nếu một node nhận nhiều users hơn, so GC giữa nodes không đồng nghĩa collector khác nhau.

### 23.3. Mẫu kế hoạch thử

| Giai đoạn | Mục tiêu | Dấu hiệu cần thu |
|---|---|---|
| Baseline tải thấp | JVM khởi động/đáp ứng đúng | Heap, GC baseline, latency |
| Warm-up | JIT, classloading, caches, connection pools ổn định | Throughput, allocation trend |
| Step load | Tăng arrival rate có kiểm soát | CPU, GC pause, p99, queues |
| Steady peak | Đo tại mức tải kỳ vọng | Request SLO, GC/CPU/RSS |
| Short controlled burst | Kiểm thử headroom | Pause peaks, errors, recovery |
| Cool-down | Xem live-set và resource cleanup | Post-GC occupancy, threads/sessions |

Không chạy load test làm cạn toàn bộ memory hoặc tạo leak unbounded trên production. Có stop conditions theo error rate, p99, memory headroom và DB saturation.

### 23.4. Cách kết luận trước/sau

Một thử nghiệm tốt ghi:

~~~text
Hypothesis:
  "Large response JSON increases allocation rate and young GC pauses."

Evidence before change:
  "JFR allocation hotspots in JSON writer; G1 young pause frequency
   increased under steady traffic; DB latency stable."

Change:
  "Paginate response and reduce redundant DTO copies."

Validation:
  "Same request mix and arrival rate; lower allocation rate;
   lower pause tail; request p99 improved; CPU/RSS stable."
~~~

Không kết luận thành công chỉ vì tổng số GC events giảm nếu `request p99`, throughput hoặc error rate vẫn xấu.

### 23.5. Quan sát missing requests và retries

Trong giai đoạn GC pause/latency spike, một số requests bị timeout/rejected hoặc được proxy/client retry. Nếu chỉ đo **successful completed requests**, percentile có thể đẹp giả. Ghi arrival rate, completed rate, timeout/retry counts và client-observed latency; tránh coordinated omission như mục 5.

## 24. Bài thực hành có kiểm soát

Các bài dưới đây chỉ thực hiện trên **Tomcat lab hoặc staging được phép**, với dữ liệu tổng hợp, giới hạn concurrency/duration, điều kiện dừng rõ ràng. Không dùng traffic, cookies, tokens, heap dumps hoặc database khách hàng thật.

### Bài 1: Nhận biết heap sawtooth bình thường

1. Chạy Tomcat trong lab với heap limit đã biết.
2. Thu heap used/committed và GC event count mỗi vài giây.
3. Gửi một lượng requests vừa phải tới ứng dụng nhỏ.
4. Vẽ heap used và đánh dấu thời điểm GC.
5. Quan sát liệu mức heap thấp sau GC có ổn định qua các chu kỳ hay không.

**Câu hỏi:** Vì sao sawtooth và young GC không chứng minh leak? Những tình huống cache warm-up nào có thể làm post-GC occupancy tăng hợp lệ?

### Bài 2: Đo allocation churn bằng endpoint lab

Sử dụng `AllocationLabServlet` ở mục 12 trên node staging được cô lập. Tăng số requests **nhẹ** để so sánh:

~~~text
Before:
  baseline allocation rate
  G1 young GC frequency
  application p99

During:
  added bounded allocation endpoint
  allocation rate by JFR
  GC pause distribution

After:
  cooldown and post-GC live heap
~~~

Không dùng unlimited memory retention, không tạo hàng chục nghìn clients. **Câu hỏi:** khi objects được giải phóng đúng, heap sau GC có nhất thiết tiếp tục tăng không?

### Bài 3: So sánh p99 với GC pauses

Tạo traffic vừa phải trong staging và thu:

- Client-observed request histogram.
- GC unified logs với time/uptime.
- Tomcat request duration và request ID an toàn.
- CPU/throttling và JDBC query latency.

Lấy một khoảng request p99 spike, so timestamps từng GC/safepoint event. Nếu chỉ có `20 ms` pauses nhưng request mất `2 giây`, tìm evidence I/O/locks/queues trước khi quy hết cho GC.

### Bài 4: Tách CPU GC với STW ratio

Thu GC pause durations và process/GC CPU metrics theo một window có traffic ổn định:

~~~text
Window                   60 s
Total non-overlap STW     0.3 s
Illustrative pause ratio 0.5%
~~~

Sau đó quan sát concurrent collector CPU có thể làm process CPU tăng nhưng không tạo tương ứng 0.3 s pauses. **Câu hỏi:** vì sao “GC pause ratio 0.5%” không chứng minh GC chỉ tiêu 0.5% CPU?

### Bài 5: Tìm khác biệt heap và RSS

Trong Tomcat lab, ghi:

~~~text
Java heap used / max
Metaspace used
Direct buffer pools
Live thread count
Process RSS
Container memory usage
~~~

Đối chiếu `-Xmx` với container limit và non-heap headroom. Không điều chỉnh memory quota production trong bài. **Câu hỏi:** process có thể bị OOMKilled dù Java heap used chưa chạm Xmx bằng những cơ chế nào?

### Bài 6: Redeploy WAR và classloader cleanup

Trong staging:

1. Ghi số loaded classes/metaspace/threads ở trạng thái ổn định.
2. Deploy WAR có background executor được quản lý bằng ServletContextListener.
3. Redeploy vài lần theo script điều phối hợp lệ, chờ warm-up đủ.
4. Xác minh executor threads cũ đã dừng và warning logs không có leak.
5. So loaded/unloaded class counts, heap/metaspace sau các chu kỳ.

**Không** redeploy dồn dập nhằm tạo OOM. Nếu chưa thấy class unloading ngay, không ép `System.gc()` trên production; xem cơ chế GC/cycle và reference paths.

### Bài 7: Thử G1 và một collector khác được hỗ trợ

Trên hai phiên bản staging **tách biệt và đồng nhất về cấu hình**:

- Cùng JDK build, code, dataset, heap, CPU quota, GC logging.
- Một variant G1, một variant ZGC/Parallel/Shenandoah **nếu được hỗ trợ và phù hợp**.
- Cùng request arrival rate, warm-up và test duration.
- So p95/p99 request, GC pause tail, throughput, CPU quota/throttling và RSS.

Không kết luận collector thắng chỉ từ một lần đo hoặc GC pause max đơn lẻ. Phải xét variance, repeatability và overhead.

### Bài 8: Phân tích safepoint không phải GC

Thu GC và safepoint logs trong lab. Tìm những safepoint operations không phải GC hoặc có `Reaching safepoint` time đáng kể. So với request latency; giải thích vì sao một **safepoint delay** không nhất thiết được phản ánh bằng một GC pause duration tương ứng.

### Bài 9: Scenario phân biệt GC và database

Cho hai tập số liệu giả:

~~~text
Scenario A:
  GC pause max 400ms, DB p99 20ms,
  request spikes across unrelated routes.

Scenario B:
  GC pause max 15ms, DB lock wait p99 1.8s,
  only DB-backed routes are slow.
~~~

Viết giả thuyết và xác định dữ liệu bổ sung cần thu, không tự động đề xuất thay GC cho cả hai.

### Bài 10: Thiết kế dashboard tối thiểu

Thiết kế một dashboard có:

1. Client p50/p95/p99, RPS, timeouts/5xx.
2. GC pause histogram/count theo collector/cause.
3. Heap after-GC trend, allocation rate.
4. Process CPU, GC CPU nếu hỗ trợ, cgroup throttling.
5. RSS, metaspace, direct memory, threads.
6. Tomcat busy workers, JDBC pool borrow wait, DB query p99.
7. Deploy timestamps, JDK/collector/version labels.

Các metric labels phải **có cardinality thấp**; không dùng raw URL, user ID, session ID hoặc secrets.

## 25. Troubleshooting: từ triệu chứng đến bằng chứng

| Triệu chứng | Giả thuyết | Bằng chứng cần có |
|---|---|---|
| Heap used tăng rồi giảm đều | Churn bình thường | Post-GC live heap ổn định, GC pause hợp lý |
| GC events nhiều và CPU cao | Allocation pressure hoặc GC CPU overhead | JFR allocation/CPU, GC logs, CPU quota |
| Request p99 tăng cùng GC pauses | STW có thể ảnh hưởng tail | Timeline cùng node, safepoint/GC durations và traces |
| Request p99 cao nhưng GC pauses ngắn | DB/HTTP/network/lock/queue khác | JDBC borrow, SQL/HTTP timings, thread dumps |
| Post-GC heap thấp tăng qua nhiều giờ | Retained objects/cache/leak | Workload tương đương, object references, session metrics |
| Full GC liên tiếp, reclaim rất ít | GC thrashing, live-set quá lớn | GC cause/after-heap, allocation failures, heap sizing |
| Metaspace tăng sau redeploy | Classloader retention | Loaded/unloaded classes, threads, old classloader references |
| RSS tăng nhưng heap ổn định | Native/direct/thread growth | NMT (nếu bật), OS/cgroup metrics |
| Container OOMKilled, không có Java OOME | OS/cgroup kill | OOM events, memory limit/usage, logs |
| JVM báo Java heap space OOME | Heap thiếu hoặc leak | Heap dumps/logs, post-GC occupancy |
| JVM báo native thread OOME | Thread explosion hoặc native limits | Thread count, stacks, cgroup pids/limits |
| Proxy 504 khi Tomcat GC nhiều | Request có thể chờ Java resume | Proxy timing + GC timeline, connection state |
| Chỉ một Tomcat node GC chậm | Node imbalance/config khác | Route affinity, traffic distribution, heap/JDK flags |
| GC sau deploy tăng | Warm-up/caches/classes hoặc regression | Baseline sau warm-up, allocation stacks, deploy diff |
| Thay ZGC nhưng CPU tăng | Concurrent work/barriers/pressure | JFR/CPU profiles, same-load throughput |
| G1 humongous events dày | Large object allocations | GC region logs, JFR large-array allocation stacks |

### 25.1. Khi thấy “GC overhead limit exceeded”

Đây có thể là dấu hiệu JVM tiêu quá nhiều thời gian GC mà thu hồi quá ít (tùy collector/JDK), nhưng không đủ để kết luận “đổi collector là sửa xong”. Kiểm tra heap/live-set, repeated GC, allocation pressure, retention leak và effective memory limit. Chỉ xem thông báo không cho biết object nào đang giữ heap.

### 25.2. Khi thấy “Allocation Failure”

Một log có cause `Allocation Failure` có thể phản ánh hoạt động thu gom theo allocator/collector khi không cấp phát được ngay trong vùng tương ứng; **không phải mọi event đều đồng nghĩa application thất bại cấp phát hoặc OutOfMemoryError**. Đọc thêm GC type, reclaim, duration và heap state. Với events tăng cùng Full GC/low reclaim có thể nghi serious pressure.

### 25.3. Khi một request chậm đúng lúc young GC

Kiểm tra:

- Pause có chồng lên khoảng request active không?
- Duration bao nhiêu so với latency gap?
- Request đang chờ DB/network đồng thời không?
- Có nhiều requests/các routes khác bị ảnh hưởng cùng JVM không?
- Tần suất lặp lại có tạo quantile spike không?

**Không quy cho GC chỉ vì “cùng giây”**. Một cửa sổ log 1 giây có thể chứa nhiều giai đoạn khác; xem millisecond/nanosecond timestamps khi có.

### 25.4. Khi heap dump không khớp RSS

Đừng mong heap dump chứa mọi direct buffer/native allocation. Thu `jcmd VM.native_memory` khi NMT có bật, OS RSS/cgroup data, BufferPool MBeans và thread counts. Giữ giới hạn bảo mật của dumps và cân nhắc native tooling chuyên dụng khi có quyền.

### 25.5. Khi cấu hình Xmx mới không thay đổi thực tế

Kiểm tra Tomcat startup mechanism:

- `setenv.sh`/`setenv.bat` có được startup path đọc không?
- Process chạy bởi systemd, Windows Service, Docker/Kubernetes hay IDE?
- JVM option có bị đặt hai lần/override?
- Đã restart đúng instance và kiểm tra `jcmd VM.flags` chưa?
- Version/JVM distribution có hỗ trợ GC option không?

Không sửa `web.xml` hoặc application.properties rồi mong JVM heap max thay đổi nếu chúng không được startup mechanism chuyển thành JVM flags.

## 26. Runbook production: p99 tăng và nghi GC

Runbook ưu tiên **khôi phục dịch vụ an toàn, xác định đúng nguyên nhân và tránh làm mất bằng chứng**. Các hành động thay đổi Tomcat/GC flags cần approval và có thể yêu cầu restart JVM.

### 26.1. Xác định phạm vi

1. Xác nhận SLO bị ảnh hưởng: route, latency p99, error rate, request rate, thời gian bắt đầu.
2. Xác định nodes/versions bị ảnh hưởng: Tomcat instance, JDK build, collector, `Xms/Xmx`, CPU/memory quotas.
3. Xem có deployment, traffic spike, database maintenance, cache invalidation hoặc secret/config rotation gần thời điểm đó không.
4. Kiểm tra load balancer: healthy nodes, sticky session skew, retries và upstream response times.
5. Thu cùng time window của proxy/application GC logs, safepoints, CPU, heap/RSS và DB/downstream metrics.

### 26.2. Tách loại lỗi

~~~mermaid
flowchart TD
    S[Request latency p99 or errors rising] --> A{Does GC pause/STW align with latency?}
    A -->|No| B[Investigate thread, I/O, DB pool, proxy]
    A -->|Yes or unclear| C{What changed first?}
    C -->|Allocation increases| D[JFR allocation hot stacks; reduce churn]
    C -->|Post-GC live heap rises| E[Cache/session/classloader retention]
    C -->|GC CPU high or throttling| F[CPU quota, GC work, application hotspots]
    C -->|RSS grows, heap stable| G[Native memory/NMT/direct/threads]
    C -->|Full GC with little reclaim| H[GC thrashing, leak or insufficient headroom]
    D --> V[Validate user latency, throughput, errors]
    E --> V
    F --> V
    G --> V
    H --> V
~~~

Nếu GC event trùng timestamp nhưng DB lock wait tăng trước, xử lý DB; sơ đồ chỉ giúp chọn hướng thu dữ liệu. Nếu nhiều nguyên nhân xảy ra cùng lúc, cần nhận diện **hành động giảm tác hại** khác với **sửa root cause**.

### 26.3. Thu bằng chứng an toàn

Các nguồn thường tương đối nhẹ:

- GC logs và safepoint logs đã bật từ startup.
- JMX/Prometheus metrics: heap, GC time, request percentiles, CPU.
- `jcmd GC.heap_info` và trạng thái JVM.
- Tracing/request ID an toàn (không chứa raw URL/token).

Các nguồn cần đánh giá ảnh hưởng/quyền:

- JFR `settings=profile` trong thời lượng giới hạn.
- Thread dumps.
- Class histogram.
- Heap dump và native profiling.

**Heap dump không phải bước đầu tiên cho mọi p99 spike**: nó tốn disk, có thể gây pause và chứa dữ liệu nhạy cảm. Không kích hoạt `System.gc()`, Full GC hoặc dump thường xuyên trên production để “thử xem”.

### 26.4. Mitigation

Tùy cấu hình và quyền vận hành:

- Drain một node bất thường nếu các nodes khác còn đủ capacity.
- Giảm request rate hoặc giới hạn concurrency/large payloads trong kênh đã được chuẩn bị.
- Tắt/bớt tính năng allocation-heavy qua feature flag có rollback.
- Giảm logging/debug payload lớn, kiểm tra impact bảo mật/audit.
- Tăng CPU/memory quota/replicas nếu được chứng minh là thiếu capacity và downstream còn headroom.
- Roll back WAR/code tạo regression, có xét compatibility với database/session.
- Restart node có leak chỉ như mitigation khi cần, tiếp tục điều tra cleanup.

Không thay toàn cluster sang collector khác hoặc tăng `-Xmx` sát container limit khi chưa có canary/rollback. Những thay đổi đó có thể làm mất capacity đồng thời và khiến RSS/CPU tệ hơn.

### 26.5. Xác minh sau can thiệp

1. JVM đã khởi động với collector/heap flags mong muốn.
2. Node qua readiness, không có startup/Context errors.
3. GC pause tail, allocation rate và after-GC live heap ổn định hơn **ở cùng load**.
4. Request p95/p99 và 5xx/504 giảm.
5. RPS/throughput không giảm ngoài yêu cầu mitigation.
6. CPU throttling, RSS, direct memory và database load không tăng bất thường.
7. Không có tác động session loss/route skew ngoài chính sách.
8. Ghi lại thay đổi, measurements và rollback criteria.

### 26.6. Postmortem

Lập timeline:

~~~text
T0  Version/payload/request mix changes
T1  Allocation rate starts rising
T2  G1 pause duration/frequency increases
T3  Tomcat busy workers / queue increases
T4  Proxy p99/timeouts increase
T5  Mitigation begins
T6  Pauses and request SLO recover
~~~

Đây là một giả thuyết minh họa, không nên ghép sẵn timeline khi chưa có số liệu. Nếu thứ tự thực là DB p99 tăng trước rồi GC sau, root cause có thể khác. Postmortem phải phân biệt điều được đo, điều được suy luận và điều chưa biết.

## 27. Những hiểu nhầm thường gặp

**“GC xảy ra nghĩa là JVM có vấn đề.”** Sai. GC là hoạt động bình thường; chỉ lượng công việc, pauses và ảnh hưởng user latency mới quyết định có vấn đề.

**“Young GC càng ít càng tốt.”** Không luôn. Ít GC events có thể đến từ heap lớn nhưng tốn RSS hơn; mục tiêu là throughput/latency và memory budget.

**“GC pause p99 bằng request p99.”** Sai. Một bên phân phối JVM events, một bên phân phối HTTP requests; time windows/sampling và queueing khác nhau.

**“Cứ request chậm đúng lúc GC thì GC là nguyên nhân.”** Sai. Request có thể đang chờ DB 2 giây trong khi GC pause 20 ms.

**“Concurrent collector có zero pause.”** Sai. Vẫn có một số STW work và concurrent CPU overhead.

**“MaxGCPauseMillis là mức trần bắt buộc.”** Sai. Đây là soft pause goal (với collector phù hợp), không phải service-level latency SLA.

**“Xmx là toàn bộ RAM Java process dùng.”** Sai. Non-heap/native/direct/thread stacks vẫn tiêu memory.

**“Heap chưa đầy thì container không thể OOM.”** Sai. Cgroup limit có thể bị vượt do non-heap/native allocations.

**“Exit 137 chắc chắn là OOM.”** Không chắc. Xác minh kernel/orchestrator OOM events.

**“RSS tăng đồng nghĩa Java heap leak.”** Không. Cần phân biệt metaspace, native memory và direct buffers.

**“Sau mỗi request nên gọi System.gc() để ổn định heap.”** Sai. Điều đó không giải phóng reachable objects và có thể gây pauses.

**“Tăng Xmx luôn làm GC nhanh hơn.”** Không. Headroom có thể giúp một số workload, nhưng đổi heap sizing có tradeoffs.

**“Chuyển sang ZGC là chữa mọi p99.”** Không. JDBC pool, DB locks, CPU quota, remote I/O vẫn gây latency và ZGC có CPU cost.

**“Full GC chỉ xảy ra khi heap leak.”** Không. Có nhiều causes/collector paths, cần đọc logs.

**“Thread RUNNABLE tức đang chạy CPU nên không liên quan GC.”** Không chắc. JVM thread state không phản ánh chính xác mọi OS wait; safepoint/GC có thể ảnh hưởng progress.

**“Session objects sẽ được GC ngay sau response.”** Sai khi session/caches/static fields còn tham chiếu.

**“Hot redeploy WAR luôn giải phóng toàn bộ classes và threads cũ.”** Không bảo đảm; classloader leak có thể giữ versions cũ.

**“JFR chỉ chứa dữ liệu kỹ thuật, có thể chia sẻ công khai.”** Sai. Recordings/dumps có thể tiết lộ class paths, user data và internal details.

**“Thấy fewer GCs sau tuning là hoàn thành.”** Chưa đủ; phải đo request p99, throughput, error rate và CPU/RSS.

**“Một GC histogram của toàn cụm là đủ.”** Không khi chỉ một JVM bị session skew/collector config drift; cần breakdown theo node.

## 28. Checklist production

- [ ] Xác định JDK vendor/version/build, Tomcat version, GC collector và effective flags từng instance.
- [ ] Có SLO cho end-to-end request latency (p95/p99) và error rate theo route/service.
- [ ] Đo GC pause durations/counts, heap post-GC, allocation rate và GC CPU khi hỗ trợ.
- [ ] Thu safepoint timings riêng, không gộp mọi pause vào GC.
- [ ] Correlate GC logs với request/trace/proxy timestamps cùng node và timezone.
- [ ] Có baseline CPU quota/throttling, process RSS và container OOM events.
- [ ] Biết Xms/Xmx và non-heap/native headroom, không đặt Xmx sát container limit.
- [ ] Đo metaspace, direct buffers, thread counts và classloader activity khi phù hợp.
- [ ] Biết sự khác nhau giữa allocation churn và retained heap growth.
- [ ] HttpSession và application caches có TTL/size limit và memory budget.
- [ ] Servlet/Context listeners/executors/ThreadLocal được cleanup qua redeploy WAR.
- [ ] GC logging bật đúng JDK syntax, có rotation, quyền file và dung lượng dự phòng.
- [ ] JFR/thread dump/heap dump có SOP, approval, storage và retention an toàn.
- [ ] Không bật NMT, allocation profiling hoặc debug GC quá nặng mà không đánh giá overhead.
- [ ] Không dùng System.gc() theo lịch để thay việc sửa memory leak.
- [ ] Collector và MaxGCPauseMillis được chọn theo SLO, không coi pause goal là đảm bảo.
- [ ] Không đổi collector/Xmx/Xms/CPU quota đồng thời mà không có kế hoạch đo/rollback.
- [ ] Load test có warm-up, request mix, allocations và session size đại diện.
- [ ] Load test đo client p99, arrival rate, retries/timeouts để tránh coordinated omission.
- [ ] Database/JDBC pool, thread/Executor và network latency được quan sát để loại trừ nghẽn không phải GC.
- [ ] Có alert cho Full GC liên tiếp, low reclaimed heap, long pauses và container memory pressure.
- [ ] Rollout JVM flags theo từng node, drain traffic, readiness và rollback rõ ràng.
- [ ] Kiểm tra effects lên CPU/RSS/downstream capacity sau khi giảm GC pauses.
- [ ] Không có log/JFR/heap dump chứa secrets xuất ra nơi không được phép.
- [ ] Có runbook khi heap OOM, native OOM, classloader leak hoặc p99 spike.
- [ ] Regression tests xác nhận sau tối ưu, mục tiêu **user-facing latency** đã đạt.

## 29. Ghi nhớ

**GC là một phần bình thường của JVM, không phải lỗi tự thân.** Với Tomcat, STW safepoint/pause có thể làm chậm nhiều HTTP requests cùng lúc, kéo theo worker queue, client/proxy timeouts và p99 latency. Nhưng yêu cầu đầu tiên là **chứng minh mức độ ảnh hưởng** qua GC/safepoint logs, JFR, request traces, CPU và downstream metrics thay vì quy mọi request chậm cho GC.

**Heap không phải RSS**, và **allocation churn không giống memory leak**. Young GC thường xuyên với live-set ổn định có thể cần tối ưu allocations; post-GC live-set tăng qua thời gian có thể do cache/HttpSession/classloader retention; container OOMKilled khi heap còn trống có thể bắt nguồn từ native/direct memory hoặc thread stacks. Mỗi tình huống cần công cụ chẩn đoán khác.

Việc chọn G1, Parallel, ZGC hay Shenandoah phụ thuộc JDK/build, **tail-latency SLO, throughput, CPU và memory headroom**. `MaxGCPauseMillis` là mục tiêu mềm, không bảo đảm p99 HTTP. Hãy giảm allocations/retention và xử lý lifecycle WAR trước khi thử flags, rồi so sánh ở cùng workload, rollout theo canary và luôn đo lại kết quả người dùng.

## Tài liệu tham khảo

- [Apache Tomcat – Memory Leak Protection](https://tomcat.apache.org/tomcat-11.0-doc/memoryleakprotection.html): classloader/ThreadLocal/webapp lifecycle và leak prevention.
- [Apache Tomcat – Class Loader HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html): web application classloaders và thư viện theo scope.
- [Apache Tomcat – The HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): worker/connection behavior liên quan request latency.
- [OpenJDK – Garbage Collection Tuning Guide, JDK 21](https://docs.oracle.com/en/java/javase/21/gctuning/): G1, Parallel, ZGC và lựa chọn collectors.
- [Java `java.lang.ref` package](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ref/package-summary.html): reference objects và reachability concepts.
- [Oracle Java – Unified JVM Logging](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): `-Xlog`, GC/safepoint logging và các JVM options.
- [Oracle Java – jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): GC.heap_info, Thread.print, VM.flags, JFR và Native Memory Tracking commands.
- [Oracle Java – jstat](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jstat.html): GC/JVM statistics.
- [Java Flight Recorder API](https://docs.oracle.com/en/java/javase/21/jfapi/): thu thập events và phân tích hiệu năng.
- [OpenJDK JEP 439 — Generational ZGC](https://openjdk.org/jeps/439): hỗ trợ và mục tiêu trên JDK 21.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): request duration, tracing và metric labels.
- [Google SRE Book – Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): latency, traffic, errors và saturation.

Các lệnh/cấu hình và số liệu trong bài là ví dụ đào tạo. Trước khi dùng trên production, kiểm tra **Tomcat/JDK vendor/version, GC flags được hỗ trợ, runtime permissions, CPU/container limits, chính sách bảo mật diagnostic artifacts và mức tải hệ thống thực tế**. Không thực hiện heap dumps, aggressive GC experiments hay load tests trên production ngoài quy trình có phê duyệt.
