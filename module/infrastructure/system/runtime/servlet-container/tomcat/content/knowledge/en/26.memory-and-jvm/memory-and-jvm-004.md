# OutOfMemoryError theo từng vùng bộ nhớ

Một Tomcat process có thể gặp lỗi **java.lang.OutOfMemoryError** dù heap còn trống, hoặc bị Kubernetes kết thúc vì vượt giới hạn memory mà **không có bất kỳ OutOfMemoryError nào trong log Java**. Trái lại, hai ứng dụng cùng báo OutOfMemoryError: Java heap space nhưng nguyên nhân có thể rất khác: một bên cache không giới hạn, bên kia chỉ đơn giản đang xử lý một request tải báo cáo quá lớn so với ngân sách heap.

Chìa khóa chẩn đoán không phải hỏi chung “Tomcat hết RAM phải không?”, mà là **vùng nào không thể cấp phát, giới hạn nào đang có hiệu lực, object hoặc tài nguyên nào giữ bộ nhớ và sự kiện nào xảy ra trước khi lỗi xuất hiện**. Java heap, Metaspace, Compressed Class Space, direct buffers, thread stacks, native allocations, bộ nhớ của JIT/GC và bộ nhớ được container tính vào hạn mức không phải cùng một vùng. Việc tăng -Xmx có thể giải quyết thiếu heap hợp lệ nhưng cũng có thể làm native memory còn ít hơn và khiến process bị OOMKilled sớm hơn.

Bài thuộc chương **Bộ nhớ và JVM** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, tập trung học kiến trúc/vận hành Apache Tomcat như servlet container cho ứng dụng web Java, từ connector, vòng đời servlet, classloader, WAR, session, JNDI đến logging, TLS, giám sát, hiệu năng và xử lý sự cố production. Mục tiêu là phân loại OutOfMemoryError theo dấu hiệu cụ thể, chọn công cụ đo đúng vùng, đọc các chỉ số JVM/OS trong bối cảnh Tomcat và xử lý sự cố có kiểm chứng thay vì thay JVM flags theo suy đoán.

## 1. Bản đồ bộ nhớ của một Tomcat JVM

Sơ đồ khái niệm (không thể hiện tỷ lệ kích thước thực tế):

~~~mermaid
flowchart TB
    P[Tomcat Java process] --> H[Java heap]
    P --> M[Metaspace / Class metadata]
    P --> CC[Compressed Class Space]
    P --> D[Direct / mapped buffers]
    P --> TH[Platform threads / native stacks]
    P --> N[JVM native: GC, JIT, code cache, symbols]
    P --> J[JNI / native library / allocator]
    P --> OS[OS, file mappings, runtime overhead]
    H --> O[Servlet objects, HttpSession, cache, collections]
    M --> CL[Class definitions, classloader lifecycle]
    D --> IO[ByteBuffer, network I/O, mapped files]
~~~

Trong sơ đồ, Compressed Class Space là một phần chuyên biệt của bộ nhớ metadata khi compressed class pointers được bật; không nên cộng nó một cách máy móc hai lần vào mọi con số Metaspace/JVM memory. Native/OS memory còn phụ thuộc JVM vendor, hệ điều hành, filesystem mappings, container limits và các agent thư viện được nạp.

### 1.1. Bảng phân biệt các vùng

| Vùng/nhóm | Chứa gì? | Giới hạn tiêu biểu | Dấu hiệu thiếu |
|---|---|---|---|
| Java heap | Object Java, arrays, HttpSession attributes, cache | -Xmx; container-aware heap ergonomics | Java heap space, GC overhead limit exceeded |
| Metaspace | Metadata của classes do JVM nạp | -XX:MaxMetaspaceSize nếu đặt; native/container limits | Metaspace |
| Compressed Class Space | Không gian metadata class chuyên biệt khi compressed class pointers được bật | -XX:CompressedClassSpaceSize và giới hạn VM | Compressed class space |
| Direct buffers | Native memory gắn với ByteBuffer.allocateDirect hoặc NIO | -XX:MaxDirectMemorySize cho các đường cấp phát tương ứng | Cannot reserve ... direct buffer memory |
| Platform thread stacks | Native stacks và cấu trúc OS cho threads | -Xss, limits OS/cgroup pids, address space | unable to create native thread |
| Code cache/JIT/GC | Mã JIT, metadata và cấu trúc JVM nội bộ | Các JVM flags riêng; native/container budget | Native allocation failures, JVM-specific errors |
| Native libraries/JNI | Thư viện C/C++, driver native, compression, image processing | Native allocator và OS/container budget | Native OOME, crash, RSS tăng không rõ |
| OS/container accounting | RSS/cgroup memory charges, page cache và các vùng liên quan | memory.max / Kubernetes memory limit | OOMKilled/SIGKILL, có thể không có Java OOME |

Không coi tất cả những dòng của bảng là các vùng độc lập có thể cộng trực tiếp. Ví dụ NMT (Native Memory Tracking) tách reserved/committed theo category, trong khi container memory usage và RSS là số liệu theo nguyên tắc hạch toán khác. Những số liệu này **hỗ trợ đối chiếu**, không luôn có phép cộng chính xác ra một tổng duy nhất.

### 1.2. Reserved, committed, used và resident khác nhau

| Thuật ngữ | Cách hiểu |
|---|---|
| Reserved | Khoảng địa chỉ ảo mà JVM dành trước; chưa chắc đã dùng RAM vật lý |
| Committed | Vùng đã được JVM/OS cam kết có thể sử dụng theo cơ chế tương ứng |
| Used | Lượng được metric cụ thể tính là đã sử dụng; phụ thuộc vùng/implementation |
| RSS | Các trang bộ nhớ cư trú được OS tính cho process ở thời điểm đo |
| Container memory.current / working set | Lượng memory theo cách hạch toán cgroup/monitoring; có thể gồm những khoản không tương đương RSS |
| -Xmx | Trần Java heap tối đa, **không phải** giới hạn tổng RAM của JVM |

Ví dụ JVM có Java heap reserved 2 GiB nhưng committed 768 MiB và used 510 MiB. Không thể kết luận process đang chiếm 2 GiB RAM vật lý. Cũng không thể kết luận container chỉ cần 768 MiB vì Metaspace, native stacks, direct buffers, JIT, GC, mapped files và các nguồn khác cũng tiêu thụ tài nguyên.

## 2. Trước hết phân biệt OutOfMemoryError và OOMKilled

### 2.1. Java OutOfMemoryError

java.lang.OutOfMemoryError là subclass của Error. Nó có thể được JVM hoặc một thư viện ném ra khi cấp phát/giới hạn tài nguyên thất bại. Message cụ thể là dấu hiệu phân loại, không phải chẩn đoán cuối cùng.

Ví dụ:

~~~text
java.lang.OutOfMemoryError: Java heap space
java.lang.OutOfMemoryError: GC overhead limit exceeded
java.lang.OutOfMemoryError: Metaspace
java.lang.OutOfMemoryError: Compressed class space
java.lang.OutOfMemoryError: unable to create native thread
java.lang.OutOfMemoryError: Requested array size exceeds VM limit
~~~

Một số native/direct-memory failures có thông điệp khác theo JDK/vendor, ví dụ liên quan không thể reserve direct buffer memory. Một số JVM fatal errors xuất ra hs_err_pid*.log thay vì ném Java exception có thể catch được.

Không giả định mọi OutOfMemoryError luôn làm JVM dừng ngay. Nó có thể xảy ra ở một request thread, executor hoặc background task trong khi process tạm thời còn sống; tuy nhiên state của ứng dụng có thể đã không an toàn và cần chính sách fail/restart đã được thiết kế.

### 2.2. Container OOMKilled

Nếu cgroup/container vượt memory limit, Linux OOM killer hoặc runtime có thể kết thúc process bằng signal mà **không cho JVM tạo heap dump hay ghi stack trace**. Trong Kubernetes thường thấy reason: OOMKilled, exit code thường là 137/SIGKILL; tuy nhiên **exit 137 riêng lẻ không đủ chứng minh OOMKilled**, vì SIGKILL cũng có thể đến từ thao tác khác.

Để phân biệt, kiểm tra:

- Kubernetes container lastState.terminated.reason, exitCode và timestamps.
- Pod events, container restart count và cgroup memory events khi được phép.
- Peak memory/working set so với memory limit, CPU throttling và tải trước khi restart.
- Host/kernel OOM logs, nếu môi trường cho phép truy cập.
- Có hay không Java OOME/hs_err/heap dump ngay trước thời điểm process chết.

Không có dòng OutOfMemoryError trong catalina.log **không loại trừ thiếu bộ nhớ**. Ngược lại, một Java OOME có thể xuất hiện trước khi process bị restart; phải xem thứ tự sự kiện thay vì chọn một nguyên nhân duy nhất từ một dòng log.

### 2.3. Tình huống đặc biệt

| Triệu chứng | Điều cần phân biệt |
|---|---|
| Java OOME có stack trace và JVM tiếp tục sống | Có thể một allocation thất bại; cần xem vùng, tái phát, trạng thái ứng dụng |
| Java OOME và process exit theo policy | Có thể bật -XX:+ExitOnOutOfMemoryError hoặc -XX:+CrashOnOutOfMemoryError |
| Pod OOMKilled, không có heap dump | Có thể kernel kill trước khi JVM thực thi OOME handler |
| JVM fatal error với hs_err_pid | Có thể lỗi native/JVM crash, không đồng nghĩa Java heap space |
| 503/504 khi memory pressure cao | Có thể GC pause, thread/connection saturation, không nhất thiết đã OOME |
| RSS tăng nhưng heap used ổn định | Nghi native/direct/metaspace/thread stacks/mapped memory, không vội tăng heap |

## 3. Cây quyết định theo thông điệp lỗi

~~~mermaid
flowchart TD
    A[Tomcat chậm, restart hoặc báo OOME] --> B{Có Java OutOfMemoryError?}
    B -->|Không| C{Container/OS báo OOM kill?}
    C -->|Có| D[Đo cgroup/RSS và native/heap budget]
    C -->|Không| E[Kiểm tra GC, deadlock, crash, deploy, dependency]
    B -->|Có| F{Detail message?}
    F -->|Java heap / GC overhead| G[Heap usage, live set, heap dump, allocation]
    F -->|Metaspace / Class space| H[Class counts, classloaders, redeploy, Metaspace]
    F -->|Direct buffer| I[BufferPool, direct allocations, native budget]
    F -->|Native thread| J[Thread count, stack size, pids, OS memory]
    F -->|Array VM limit| K[Allocation length, input validation, data structure]
    F -->|Other native failure| L[NMT, RSS, JNI, OS logs, hs_err]
    G --> M[Thu bằng chứng và chọn mitigation có kiểm chứng]
    H --> M
    I --> M
    J --> M
    K --> M
    L --> M
    D --> M
~~~

Hãy ghi lại **message nguyên văn, Java version, Tomcat version, thời điểm, thread/stack trace, cgroup memory limit, JVM flags và thao tác deploy gần nhất**. Đừng đổi -Xmx trước khi biết mình đang xử lý heap hay vùng khác.

## 4. Java heap space: object Java không còn chỗ cấp phát

### 4.1. Java heap chứa gì trong Tomcat?

Các object và mảng phục vụ HTTP request, servlet/filter/listener, framework, session, ORM entities, collections, cache, JSON trees, log payload và nhiều cấu trúc Java khác thường được cấp phát trong heap.

~~~text
Java Heap
├── Request/response objects
├── Servlet and application state
├── HttpSession and session attributes
├── Cache / collections / maps / sets
├── JSON/XML parsed object graphs
├── ORM entities and persistence context
├── byte[] / char[] / String data
└── References to off-heap resources (wrapper Java objects)
~~~

Một ByteBuffer wrapper có thể nằm trên heap nhưng nội dung direct buffer ở native memory. Bởi vậy heap dump có thể thấy Java reference giữ direct buffer nhưng **không phản ánh toàn bộ bytes off-heap** qua retained heap size.

### 4.2. Lỗi heap xảy ra khi nào?

Thông điệp điển hình:

~~~text
Exception in thread "http-nio-8080-exec-37"
java.lang.OutOfMemoryError: Java heap space
~~~

Nguyên nhân có thể là:

- Live object graph tăng không giới hạn do cache, static Map hoặc session.
- Request xử lý dữ liệu quá lớn: đọc toàn body vào byte[], chuyển JSON thành tree khổng lồ, tạo report trong bộ nhớ.
- Concurrent requests tăng khiến tổng bộ nhớ tạm thời vượt ngân sách heap.
- ORM/JPA giữ nhiều entities trong persistence context mà không phân trang/clear.
- ThreadLocal, scheduler hoặc queue giữ object lâu hơn vòng đời nghiệp vụ.
- Heap sizing thấp so với **live set hợp lệ** sau nâng workload.

Không gọi tất cả trường hợp trên là “memory leak”. **Leak** nghĩa là object không còn cần cho chức năng nhưng vẫn có đường tham chiếu giữ nó; còn workload hợp lệ có thể có live set lớn hơn heap được cấp dù không có leak.

### 4.3. Phân biệt allocation spike và leak

| Dấu hiệu | Allocation spike / thiếu capacity | Memory leak/retention |
|---|---|---|
| Heap used | Tăng đột ngột theo request hoặc batch lớn | Tăng dần qua thời gian |
| After-GC occupancy | Có thể trở về baseline sau traffic | Baseline sau GC tăng liên tục |
| Heap dump | Nhiều object có tuổi ngắn hoặc tập dữ liệu hợp lệ lớn | Dominator giữ object không còn cần |
| Khi giảm traffic | Áp lực có thể giảm | Bộ nhớ không được thu hồi như kỳ vọng |
| Sau restart | Tạm hết lỗi, lỗi có thể tái hiện theo tải | Tạm hết lỗi, rồi tăng lại qua thời gian |

Đây là pattern tham khảo, không phải test tuyệt đối. Một cache có chủ đích cũng có thể làm after-GC usage tăng, và một leak có thể chỉ bộc lộ khi traffic cao. Cần kết hợp heap dump/dominator tree với nghiệp vụ thực tế.

### 4.4. Tomcat-specific heap pressure

**HttpSession:** Session attributes có thể giữ cart lớn, DTO, byte[] hoặc object graph chứa entity. Số activeSessions cao không tự đồng nghĩa leak; phải nhân với **dung lượng trung bình thực tế mỗi session** và quan sát timeout/invalidation. Nếu sử dụng session replication, serialized copies/replication queues còn tăng chi phí.

**HTTP buffers/large payloads:** Một handler dùng request.getInputStream().readAllBytes() có thể tạo mảng rất lớn trong heap nếu không có body limit. Reverse proxy limit chỉ chặn request đi qua proxy đó; backend Tomcat direct access hoặc route khác vẫn phải được bảo vệ.

**Framework caches:** Template engine, JSON serializers, Hibernate L2 cache, HTTP response caches và in-memory feature data có chính sách eviction khác nhau. Cần đo hit rate/entry count/bytes, không chỉ tắt cache mà chưa đánh giá throughput.

**JDBC:** Kết quả SELECT không giới hạn có thể bị materialize thành List hàng triệu rows; connection pool size không khống chế kích thước object graph trong heap. Phân trang hoặc streaming/fetch sizing theo đúng driver và transaction semantics.

### 4.5. Giảm rủi ro heap mà không tăng -Xmx mù quáng

1. Giới hạn body, multipart, số phần tử và độ sâu JSON theo API contract.
2. Phân trang/stream kết quả; tránh build toàn bộ report vào byte[].
3. Giới hạn cache entries/bytes/TTL và dùng eviction policy rõ.
4. Giữ HttpSession attributes nhỏ và có lifecycle/timeout hợp lý.
5. Giảm concurrency/queueing khi workload bùng nổ; đặt backpressure đúng tầng.
6. Kiểm tra ThreadLocal, static references, scheduled tasks và unbounded queues.
7. Chỉ tăng -Xmx khi có bằng chứng live set hợp lệ cần thêm và native headroom vẫn đủ.

## 5. GC overhead limit exceeded: quá nhiều thời gian dọn nhưng ít thu hồi

Một lỗi có thể xuất hiện dưới dạng:

~~~text
java.lang.OutOfMemoryError: GC overhead limit exceeded
~~~

Đây là dấu hiệu JVM tiêu tốn nhiều thời gian chạy garbage collection nhưng thu hồi quá ít heap theo chính sách/GC được hỗ trợ. Nó thường liên quan heap pressure hoặc live set quá cao, **không đại diện cho một vùng bộ nhớ riêng tách khỏi Java heap**.

### 5.1. Vì sao có thể xảy ra?

- Heap gần đầy vì cache/retained objects.
- Nhiều allocation ngắn hạn tạo GC pressure nặng, trong khi live set lớn.
- Heap rất nhỏ so với tải thực tế.
- Một leak khiến GC chạy lặp lại mà không đủ chỗ sau collection.

Chỉ nhìn GC collection count chưa đủ; cần GC pause time, after-GC occupancy, allocation rate và thông điệp lỗi. Các GC implementations và JDK versions khác nhau có policy chi tiết khác nhau.

### 5.2. Đừng “sửa” bằng cách tắt GC overhead limit

Một số HotSpot JVM hỗ trợ -XX:-UseGCOverheadLimit, nhưng tắt cơ chế phát hiện **không loại bỏ nguyên nhân thiếu heap**; chỉ thay đổi cách lỗi biểu hiện, có thể khiến ứng dụng tiếp tục GC thrashing lâu hơn.

Cần ưu tiên tìm retention/allocation và ngân sách heap. Nếu tăng heap, quan sát latency, GC pauses, RSS và giới hạn container sau thay đổi.

### 5.3. GC logs phục vụ điều tra

Với JDK hỗ trợ Unified Logging, cấu hình minh họa:

~~~text
-Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Chọn đường dẫn ghi có quyền phù hợp, đủ dung lượng và rotation. JVM options phải được đưa vào launch configuration thực tế trước khi restart. Không dùng cú pháp -Xlog của JDK mới trên một Java 8 cũ mà không đối chiếu hỗ trợ của runtime.

GC log cung cấp diễn tiến before/after occupancy, pauses, allocations và một số dấu hiệu GC pressure, nhưng **không chỉ ra chính xác Java object nào đang được giữ**. Muốn biết ownership, cần heap dump/profiler phù hợp.

## 6. Metaspace: không gian metadata của classes

Từ HotSpot/JDK 8, class metadata chủ yếu nằm trong Metaspace được cấp phát từ native memory thay vì PermGen trong các JVM cũ. Trong Tomcat, Metaspace liên hệ đặc biệt chặt với số lượng class được tải và **vòng đời WebappClassLoader qua các lần redeploy**.

### 6.1. Triệu chứng và ý nghĩa

~~~text
java.lang.OutOfMemoryError: Metaspace
~~~

Metaspace có thể hết chỗ vì -XX:MaxMetaspaceSize đặt thấp, số lượng lớp hợp lệ quá lớn, hoặc classloaders không được giải phóng dù ứng dụng đã undeploy. Nếu không đặt MaxMetaspaceSize, bộ nhớ metadata vẫn chịu giới hạn native address space và container/OS, không phải tài nguyên vô hạn.

### 6.2. Vì sao Tomcat dễ gặp khi hot deploy?

Mỗi WAR có WebappClassLoader chịu trách nhiệm nạp các classes và thư viện của nó. Khi Context dừng/redeploy, những classes của bản cũ có thể được thu hồi nếu classloader cũ **không còn tham chiếu sống** và JVM thực hiện class unloading.

~~~text
Lần deploy 1:
  InventoryClassLoader#1 -> app classes, objects, metadata

Redeploy:
  InventoryClassLoader#2 -> classes và metadata mới
  InventoryClassLoader#1 -> chỉ được giải phóng nếu không còn bị giữ

Redeploy nhiều lần:
  InventoryClassLoader#1, #2, #3... vẫn bị giữ
  -> Metaspace/class count tăng
~~~

Các nguồn giữ classloader cũ thường gặp:

- Thread tự tạo hoặc scheduled executor chưa dừng, còn TCCL của webapp.
- ThreadLocal trên thread sống lâu giữ value/type từ webapp cũ.
- Driver JDBC được register bằng WebappClassLoader nhưng không deregister.
- Timer, MBean, shutdown hook, static caches ở classloader cha giữ object của webapp.
- Logging appenders/handlers, custom JDBC/HTTP client hoặc native resource không đóng.
- Framework tạo dynamic proxies/classes quá nhiều do cấu hình bất thường.

Không phải mọi lần redeploy đều làm Metaspace tăng bất thường: JVM có thể giữ reserved memory để tái sử dụng dù classloader đã unload. Cần phân biệt **classes currently loaded, unloaded counts, committed Metaspace, live classloaders** và cách đo; không xem một giá trị reserved cao là leak.

### 6.3. Công cụ điều tra

Với JVM HotSpot/JDK có jcmd và quyền phù hợp:

~~~bash
jcmd PID_THUC_TE VM.classloader_stats
jcmd PID_THUC_TE VM.metaspace
jcmd PID_THUC_TE GC.class_histogram
~~~

Danh sách diagnostic commands có thể thay theo JDK/vendor và một số command cần quyền/điều kiện riêng. GC.class_histogram có chi phí đáng kể, có thể gây pause; không gọi liên tục trong peak traffic. VM.classloader_stats hoặc VM.metaspace (khi khả dụng) giúp xem classloaders/Metaspace nhưng không thay thế retained-reference analysis của heap dump.

### 6.4. Cách xử lý có hệ thống

1. So sánh loaded class count, Metaspace committed và lần redeploy trên timeline.
2. Xác định những WebappClassLoader thuộc phiên bản cũ vẫn sống.
3. Dùng heap dump tìm GC roots giữ classloader hoặc object type từ WAR cũ.
4. Đóng scheduler/executor/client/handlers trong Context lifecycle, xử lý ThreadLocal và JDBC deregistration.
5. Kiểm thử nhiều lần deploy/undeploy ở staging, quan sát class unloading và after-GC Metaspace trend.
6. Chỉ tăng MaxMetaspaceSize nếu workload class metadata hợp lệ cần thêm và native budget cho phép.

Tomcat có **JreMemoryLeakPreventionListener** và một số cơ chế phát hiện/phòng tránh classloader leaks; chúng giúp xử lý những trường hợp đã biết nhưng **không thay code ứng dụng dừng thread và giải phóng references**.

## 7. Compressed class space: vùng metadata có giới hạn riêng

Thông điệp:

~~~text
java.lang.OutOfMemoryError: Compressed class space
~~~

Khi HotSpot sử dụng compressed class pointers, một phần metadata liên quan classes được đặt trong **Compressed Class Space**. Vùng này có giới hạn/đặt trước liên quan đến -XX:CompressedClassSpaceSize và cấu hình JVM. Tùy JDK và compressed class pointers có được bật hay không, lỗi có thể biểu hiện khác.

### 7.1. Metaspace và Compressed Class Space không giống nhau

| Khía cạnh | Metaspace | Compressed Class Space |
|---|---|---|
| Nội dung | Class metadata nói chung | Phần metadata phục vụ compressed class pointers |
| Cấu hình | -XX:MaxMetaspaceSize | -XX:CompressedClassSpaceSize |
| Dấu hiệu | OutOfMemoryError: Metaspace | OutOfMemoryError: Compressed class space |
| Tín hiệu | Class count, classloader lifetime, committed metadata | Compressed class space used/committed/max |
| Rủi ro Tomcat | Classloader leak sau redeploy, nhiều dynamic classes | Dynamic classes/classloader retention trong giới hạn CCS |

**Đừng tự suy rằng tăng MaxMetaspaceSize chắc chắn giải quyết Compressed class space**. Nếu giới hạn chuyên biệt của CCS gây lỗi, phải kiểm tra giá trị -XX:CompressedClassSpaceSize cùng cấu hình compression, số classes và ràng buộc native/container.

### 7.2. Vấn đề cần xem trước khi sửa flag

- JDK đang bật compressed class pointers không?
- Các metrics MemoryPoolMXBean có Compressed Class Space hay không?
- Có bao nhiêu classloaders/classes trước và sau redeploy?
- Cấu hình framework có tạo proxy classes tăng không kiểm soát?
- Có thể giải phóng classloader cũ thay vì tăng giới hạn không?

Với compressed class space, vùng **reserved** có thể lớn nhưng committed/used nhỏ; không coi reserved == RSS. Khi đổi heap sizing hoặc compressed oops/class pointers, HotSpot ergonomics có thể thay đổi; cần kiểm chứng đúng JDK thay vì dùng bảng từ phiên bản khác.

## 8. Direct buffer memory: hết native buffer dù heap chưa đầy

Tomcat dùng NIO networking và một ứng dụng có thể sử dụng ByteBuffer.allocateDirect, NIO channels, TLS/network libraries hoặc các thư viện serialization/native compression. Các direct buffers lưu phần data bên ngoài Java heap, dù wrapper/reference được quản lý bởi Java objects.

### 8.1. Triệu chứng

Thông điệp có thể tương tự:

~~~text
java.lang.OutOfMemoryError:
  Cannot reserve 16777216 bytes of direct buffer memory
  (allocated: ..., limit: ...)
~~~

Thông báo thực tế phụ thuộc JDK. Trong nhiều đường cấp phát NIO direct buffer, HotSpot áp giới hạn liên quan -XX:MaxDirectMemorySize. Tuy nhiên **không phải mọi native allocation hoặc memory-mapped region đều nằm dưới cùng giới hạn này**.

### 8.2. Vì sao tăng -Xmx có thể làm tình hình tệ hơn?

Giả sử cgroup limit là 1 GiB, heap max được đặt 800 MiB, còn toàn bộ Metaspace, direct buffers, code cache, thread stacks và native overhead phải cùng chia phần còn lại. Nếu direct buffer allocation tăng cao, process có thể bị OOMKilled ngay cả khi heap used chỉ 500 MiB.

Ngược lại, nếu direct buffer limiter riêng đã đạt ngưỡng trong khi native budget còn nhiều, vấn đề có thể nằm ở direct buffer retention/concurrency hoặc cấu hình MaxDirectMemorySize. Đó là hai tình huống khác nhau cần hai phương án xử lý.

### 8.3. Công cụ theo dõi BufferPoolMXBean

Java SE cung cấp java.lang.management.BufferPoolMXBean cho các pool như direct và mapped khi JVM hỗ trợ. Những thuộc tính hữu ích:

| Thuộc tính | Ý nghĩa |
|---|---|
| Name | Tên pool, thường thấy direct/mapped |
| Count | Số buffers trong pool theo JMX |
| MemoryUsed | Số bytes memory dùng cho pool theo implementation |
| TotalCapacity | Tổng capacity được ghi nhận của buffers |

BufferPoolMXBean không bao quát **mọi** allocation native/JNI, nên giá trị direct thấp không loại trừ một native memory leak ở thư viện khác. Việc bytes allocated và memoryUsed không trùng tuyệt đối với RSS/NMT là điều có thể xảy ra.

### 8.4. Nguyên nhân thực tế

- Ứng dụng cấp phát direct buffers không giới hạn hoặc giữ reference quá lâu.
- Quá nhiều connection/network buffers cùng lúc, đặc biệt khi concurrency tăng mạnh.
- Framework/network client giữ ByteBuf hoặc direct buffer mà không release đúng ownership.
- Gửi/nhận file lớn bằng thư viện dùng direct/mapped buffers mà không giới hạn.
- Thiết lập -XX:MaxDirectMemorySize thấp hơn nhu cầu hợp lệ.
- Native memory tổng của container không đủ dù direct pool chưa đến giới hạn riêng.

Các thư viện như Netty có pooling/leak detection và policy cấp phát riêng; **không** giả định mọi ByteBuf của Netty được tính toàn bộ trong metrics JDK direct BufferPoolMXBean. Cần xem metric/leak detector đúng thư viện.

### 8.5. Hướng giải quyết

1. Đo direct/mapped buffers, connections, network throughput và in-flight requests theo thời gian.
2. Xác định thư viện/endpoint tạo buffer và lifecycle reference.
3. Đóng channels, HTTP clients và resources đúng cách; dùng pooling/release đúng contract.
4. Giới hạn concurrency, request/response sizes và streaming buffer budget.
5. Kiểm tra -XX:MaxDirectMemorySize và toàn bộ native headroom.
6. Chỉ điều chỉnh giới hạn nếu workload hợp lệ, kết quả đo và cgroup limit cho phép.

Không gọi System.gc() từ Servlet để mong dọn direct buffers ngay lập tức. Thời điểm giải phóng direct memory có thể phụ thuộc GC/cleaner/reference processing hoặc explicit release của thư viện, không được bảo đảm theo lời gọi đó.

## 9. unable to create native thread: không chỉ là heap

Ví dụ lỗi:

~~~text
java.lang.OutOfMemoryError: unable to create native thread
~~~

Thông điệp này có thể xuất hiện khi JVM không tạo thêm platform thread OS, do thiếu native memory/virtual address space, chạm giới hạn processes/threads (ulimit, cgroup pids.max, systemd TasksMax), hoặc các ràng buộc OS tương tự. Một số Java versions thông báo chi tiết bằng chuỗi khác.

### 9.1. Tomcat có thể sinh nhiều threads từ đâu?

- Connector request executor hoặc custom Executor maxThreads.
- Scheduler do webapps tự tạo, không được dừng sau redeploy.
- JDBC pool housekeeper/validation threads và HTTP client event loops.
- Framework async executors không giới hạn.
- Thread-per-task thiết kế thiếu capacity control.
- Các native/platform threads phục vụ JIT, GC, JVM services.

**Virtual threads** có cơ chế stack khác platform threads và không tương ứng một-một với OS threads; không dùng -Xss × số virtual threads để suy RSS. Tuy nhiên carrier/platform threads, heap objects, scheduling và các giới hạn OS vẫn là tài nguyên cần quan tâm.

### 9.2. Giới hạn stack và PID

Một platform thread thường có native stack với quy mô chịu ảnh hưởng -Xss và cơ chế OS. Tăng số platform threads có thể tiêu tốn virtual address space/resident memory, đồng thời chạm giới hạn OS/cgroup pids.

~~~text
Service threads:
  250 Connector threads
  150 app custom pool threads
   80 scheduler / client / JVM threads
  -----------------------------------
  480 platform threads (ví dụ minh họa)
~~~

Phép cộng trên chỉ minh họa capacity planning; không xem mỗi thread có cùng native memory đã commit. Thread stacks có phần reserved/committed khác nhau. Tùy OS, cgroup pids còn tính task/process và các threads khác trong cùng group.

### 9.3. Công cụ cần kiểm tra

Trên Linux, trong môi trường được phép:

~~~bash
# Tổng số threads của một process.
ps -o pid,nlwp,rss,vsz,cmd -p PID_THUC_TE

# Giới hạn OS và service account.
ulimit -u

# Container cgroup v2 (nếu đường dẫn tồn tại).
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current

# Thread dump JVM, có thể có chi phí khi process đang quá tải.
jcmd PID_THUC_TE Thread.print -l
~~~

Các lệnh chỉ phục vụ thao tác đọc trong hệ thống được cấp quyền. Đường cgroup có thể khác trên cgroup v1 hoặc môi trường containerized; không tự kết luận pids.max nếu file không có. ulimit -u của shell điều tra không nhất thiết bằng giới hạn của **service process**; phải kiểm tra service manager hoặc /proc/PID/limits đúng tiến trình.

### 9.4. Sửa đúng chỗ

Nếu maxThreads cao, hãy quan sát đồng thời DB pool, queueing và p95 latency; giảm thread count có kiểm soát và áp backpressure đôi khi tốt hơn tăng tiếp. Nếu app tạo unbounded cached thread pool, hãy thay bằng bounded executor, quản lý cancellation và shutdown lifecycle.

Nếu pids cgroup là giới hạn thực sự và workload threads hợp lệ, có thể cần tăng giới hạn sau capacity review; nhưng **tăng pids.max không chữa được thread leak**. Giảm -Xss có thể tăng số threads trong một số trường hợp nhưng lại tăng nguy cơ StackOverflowError đối với stack sâu; không dùng -Xss quá nhỏ làm biện pháp vá nhanh.

## 10. Requested array size exceeds VM limit

Ví dụ:

~~~text
java.lang.OutOfMemoryError: Requested array size exceeds VM limit
~~~

Lỗi này có thể xuất hiện khi code hoặc thư viện cố tạo array lớn hơn giới hạn cho phép bởi JVM, **ngay cả khi heap còn nhiều**. Một mảng Java không nhất thiết sử dụng được toàn bộ không gian heap; có giới hạn biểu diễn/implementation cho số phần tử.

Nguyên nhân điển hình:

- Chuyển kích thước file hoặc Content-Length thành int không kiểm tra overflow.
- Cố ghép nhiều byte arrays vào một mảng duy nhất.
- Tính capacity của List/ByteArrayOutputStream sai với input không giới hạn.
- Dùng một array để chứa toàn bộ báo cáo/file lớn thay vì streaming.

Giải pháp thường là giới hạn input, kiểm tra phép tính độ dài, chunking/streaming hoặc thay cấu trúc dữ liệu. **Tăng -Xmx không xóa giới hạn độ dài array của VM**.

Ví dụ validator tối giản:

~~~java
public static int checkedBufferSize(long requestedBytes, int allowedBytes) {
    if (requestedBytes < 0 || requestedBytes > allowedBytes) {
        throw new IllegalArgumentException("Request vượt giới hạn bộ đệm");
    }
    return Math.toIntExact(requestedBytes);
}
~~~

Mẫu này đặt một limit do ứng dụng sở hữu và tránh ép kiểu long → int không kiểm soát; allowedBytes phải là giá trị hợp lý, nhỏ hơn giới hạn array/JVM và ngân sách heap/concurrency thực tế. Trong production, nếu file quá lớn nên dùng streaming, không chỉ nâng allowedBytes.

## 11. Native allocation failure, swap và memory mappings

Không phải mọi native memory failure được JVM báo bằng một chuỗi lỗi giống nhau. Một số HotSpot diagnostics có thể liên quan:

~~~text
java.lang.OutOfMemoryError: request ... bytes for ... Out of swap space?
java.lang.OutOfMemoryError: Map failed
Native memory allocation (malloc) failed to allocate ... bytes
There is insufficient memory for the Java Runtime Environment to continue.
~~~

Những chuỗi trên là **ví dụ các họ thông điệp**; có trường hợp là Java OutOfMemoryError, có trường hợp là JVM fatal error với hs_err_pid*.log. Thông điệp có thể khác đáng kể theo JVM/JDK/OS. Không gộp mọi native allocation failure thành Java heap leak.

### 11.1. Nguồn native memory

- JVM GC data structures, JIT compiler và compiled code cache.
- Native libraries gọi qua JNI/JNA, native compression, crypto hoặc image processing.
- Direct/mapped ByteBuffers và NIO internals.
- Platform thread stacks và OS thread structures.
- Class metadata và Metaspace.
- Memory-mapped files hoặc class data sharing (CDS).
- C runtime allocator, memory fragmentation và per-thread caches.
- Các monitoring/profiling agents hoặc javaagents.

### 11.2. Native memory fragmentation

Process có thể không cấp phát được một vùng lớn liên tiếp vì hạn chế virtual address space hoặc fragmentation, ngay cả khi tổng free memory vẫn có vẻ đủ. Trên hệ thống 32-bit hoặc giới hạn address space thấp, vấn đề này dễ xuất hiện hơn; JVM 64-bit cũng chịu OS/container policy.

Theo dõi RSS, virtual size (VSZ), mappings, native committed và các lỗi OS. Không kết luận “còn 500 MiB free RAM thì malloc 500 MiB chắc chắn thành công” nếu allocation cần vùng liên tục, cgroup charge khác, hoặc ràng buộc commit/swap khác.

### 11.3. Memory-mapped files

MappedByteBuffer thường thể hiện file mapping vào address space. Việc giữ reference/channel/file mapping quá lâu có thể gây rủi ro virtual address space, file handle và native memory theo OS; RSS của mapped pages còn phụ thuộc những trang nào được chạm.

Không mặc định -XX:MaxDirectMemorySize áp như nhau cho tất cả memory mappings. Cần xác minh hành vi NIO implementation/JDK thực tế và theo dõi BufferPoolMXBean, OS mappings cùng các native allocations liên quan.

### 11.4. JVM code cache

JIT-compiled code nằm trong code cache, thường có các vùng/code heaps khác nhau tùy JDK. Khi code cache đầy, có thể thấy cảnh báo JIT compilation bị hạn chế hoặc thông báo JVM-specific, **không nhất thiết có java.lang.OutOfMemoryError**. Bật/tăng ReservedCodeCacheSize không phải biện pháp xử lý Java heap space.

Đối với ứng dụng có nhiều dynamically generated methods hoặc framework instrumentation, theo dõi CodeCache MemoryPoolMXBean, compilation activity và logs. Đọc những thông tin này cùng Metaspace/class count khi một release làm xuất hiện nhiều generated classes.

### 11.5. Khi nào đọc hs_err_pid?

Với một JVM fatal error, HotSpot có thể tạo file hs_err_pidPID.log cùng native stack và thông tin bộ nhớ/JVM. Đây là dữ liệu cần giữ trong incident nhưng có thể chứa command line, environment, paths, register/memory dumps và thông tin nhạy cảm. Không upload nguyên file lên ticket công khai. Hãy xác định đường output từ -XX:ErrorFile nếu đã cấu hình, xem disk permissions/capacity và bảo vệ file.

## 12. Budget tổng bộ nhớ của Tomcat trong VM/container

### 12.1. Một mô hình năng lực, không phải công thức đo RSS tuyệt đối

~~~text
Memory budget cho Java process
  Java heap committed / used
+ Metaspace và Compressed Class Space committed
+ Direct/mapped buffers và native I/O
+ Platform thread stacks
+ JVM native cho GC/JIT/code cache
+ JNI/native libraries/agents/runtime
+ OS mappings, allocator overhead, các vùng khác
------------------------------------------------
  So với cgroup memory limit và thực tế RSS/working set
~~~

Các dòng có thể chồng lấn tùy cách đo và không được cộng trực tiếp số NMT committed với OS page cache để kết luận exact memory.current. Đây là mô hình **đặt ngân sách** và xác định những nhóm cần theo dõi.

### 12.2. Ví dụ sizing trên container 2 GiB

Giả sử (toàn bộ là số minh họa, cần đo workload):

| Hạng mục | Ngân sách ví dụ |
|---|---:|
| Container memory limit | 2.048 MiB |
| JVM max Java heap -Xmx | 1.024 MiB |
| Metaspace và class metadata | 180 MiB |
| Direct buffers/native I/O | 200 MiB |
| Platform threads/stacks và runtime | 180 MiB |
| GC/JIT/code cache/agents/native khác | 180 MiB |
| Dự phòng cho tải đột biến/OS charges | 284 MiB |

Tổng phần phân bổ minh họa đúng 2.048 MiB, nhưng đây **không phải phép dự đoán RSS chính xác**. Các vùng native thay đổi theo thời gian, một số khoản thực tế có thể lớn hoặc nhỏ hơn, số committed khác với resident. Trong production cần đo peak RSS/container memory, after-GC heap, NMT, direct buffer, thread count và GC/JVM native overhead.

### 12.3. Vì sao -Xmx gần bằng container limit dễ nguy hiểm?

Một pod memory limit 2 GiB với -Xmx 1900m có thể bị OOMKilled do native memory dù heap chưa chạm 1900 MiB. Nếu ứng dụng cần heap lớn như vậy, thường phải tăng container memory budget hoặc giảm tiêu thụ các vùng khác, sau khi đo; không chỉ ép heap chiếm gần toàn bộ giới hạn.

Ngược lại, đặt -Xmx quá nhỏ cũng có thể gây heap OOME trong khi container còn nhiều chỗ. Cần cân bằng theo workload, không suy tỷ lệ heap cố định 50%, 70% hay 80% là tối ưu mọi ứng dụng.

### 12.4. Heap ergonomics trong container

HotSpot JVM hiện đại có cơ chế container-aware sizing và flags như:

~~~text
-XX:MaxRAMPercentage=...
-XX:InitialRAMPercentage=...
-XX:MinRAMPercentage=...
~~~

Chúng là lựa chọn để JVM tính heap theo memory được nhận diện phù hợp; **không** có nghĩa JVM sẽ tự giới hạn toàn bộ native memory trong container. Nếu đã đặt -Xmx, giá trị heap max có thể bị quyết định bởi thiết lập explicit đó; hãy xem JVM flags đang có hiệu lực.

Để xác minh (trên JDK hỗ trợ và có quyền):

~~~bash
jcmd PID_THUC_TE VM.command_line
jcmd PID_THUC_TE VM.flags
jcmd PID_THUC_TE GC.heap_info
~~~

Không suy cấu hình JVM từ giá trị trong Dockerfile hoặc Helm values nếu process runtime đã nhận các options khác qua JAVA_OPTS, CATALINA_OPTS hoặc service wrapper. Phải xác nhận instance Tomcat đang chạy cùng Java version và flags thực tế.

### 12.5. Multi-process pod và sidecars

Nếu một pod có Tomcat và sidecar collector/proxy, chúng có thể có memory limits khác nhau ở mức container; một số cấu hình cũng đặt giới hạn ở pod level tùy platform. Cần xác định đúng cgroup của Java process. Không lấy tổng memory của pod rồi áp nhầm thành MaxRAM được JVM nhận diện. Metrics scraper/sidecar có thể dùng memory riêng nhưng vẫn chia host resources.

### 12.6. Tải ảnh hưởng bộ nhớ theo tích số

Với mỗi in-flight request giữ một object graph trung bình 2 MiB (ví dụ), 300 request đồng thời có thể cần hàng trăm MiB transient memory chưa tính ứng dụng khác. Do vậy hiệu năng và memory sizing không thể tách khỏi:

- Tomcat maxThreads/Executor/concurrency.
- Request payload và response serialization.
- JDBC pool size và thời gian chờ DB.
- Async tasks, executor queue và retries.
- Buffer sizes, compression và HTTP clients.

Nếu tăng maxThreads từ 200 lên 800 trong khi DB pool vẫn 20, số request chờ có thể tăng khiến heap pressure lớn hơn, dù database throughput không đổi.

## 13. Monitoring: dấu hiệu nào chỉ tới vùng nào?

Một dashboard cần phân tách memory ở JVM, process/OS và container:

| Metric | Thu từ đâu? | Ý nghĩa/giới hạn |
|---|---|---|
| Heap used, committed, max | MemoryMXBean/metrics framework | Không gồm native direct buffers hay stacks |
| MemoryPool Metaspace used/committed | JMX MemoryPoolMXBean | Phân biệt với Heap |
| Compressed Class Space used/committed | JMX, khi khả dụng | Không đại diện toàn bộ Metaspace |
| BufferPool direct count/memoryUsed | BufferPoolMXBean | Không bao hết JNI native allocations |
| Loaded/unloaded class count | ClassLoadingMXBean | Gợi ý classloader lifecycle |
| Live/peak thread count | ThreadMXBean | Cần phân biệt platform vs virtual threads |
| GC pause, after-GC occupancy | JFR/GC logs/Micrometer | Phát hiện heap pressure/GC thrashing |
| Process RSS/VSZ | OS process metrics | Resident vs reserved virtual address khác nhau |
| Container memory usage/limit | cgroup/cAdvisor/Kubernetes metrics | Có thể gồm OS charges ngoài JVM |
| Container OOM events/restart | cgroup/Kubernetes | Có thể xảy ra không có Java OOME |
| NMT committed by subsystem | jcmd VM.native_memory | Theo dõi phần HotSpot VM quản lý, không hoàn toàn bao JNI |

### 13.1. Tín hiệu nên đặt cạnh nhau

Một dashboard hữu ích có ít nhất ba panel trên cùng time axis:

~~~text
Panel A: Java heap used / committed / max + GC pause
Panel B: Metaspace used + Direct BufferPool memory + Live threads
Panel C: Container memory working set / limit + RSS + restart/OOMKilled
~~~

Nếu heap ổn định nhưng RSS tăng nhanh, chuyển hướng điều tra native memory. Nếu after-GC heap tăng dần, tìm retained Java objects. Nếu class count/Metaspace tăng sau redeploy, tìm WebappClassLoader cũ. Nếu threads tăng cùng lỗi unable to create native thread, kiểm tra executors/pids/stack budget.

### 13.2. Tránh các kết luận từ một giá trị đơn lẻ

- Heap used=90% của committed heap không tự có nghĩa sắp OOME; cần xem max và after-GC occupancy.
- Metaspace reserved lớn không tự có nghĩa memory leak.
- Max thread count=200 không chứng minh 200 threads đang chạy nếu executor chưa tạo đến max.
- Direct buffer pool metrics nhỏ không chứng minh JNI/native memory không leak.
- Pod memory working set tăng không tự chỉ ra object Java nào gây ra.

### 13.3. Điều kiện alert có ý nghĩa

| Tín hiệu | Alert tham khảo | Điều kiện phụ cần quan tâm |
|---|---|---|
| Heap after-GC usage liên tục tăng sát max | Warning/page theo rủi ro | GC pauses, allocation rate, app latency |
| Metaspace committed tăng sau nhiều redeploy | Warning | Class unload count, classloader retention |
| RSS/container memory sát limit | Warning khẩn/canary rollback | Native breakdown và xu hướng |
| OOMKilled event hoặc process restart bất thường | Page nếu customer impact | Pod readiness và affected traffic |
| Platform threads tăng nhanh sát pids.max | Warning | Thread dumps, executor queue và lifecycle |
| Direct buffer memory gần giới hạn | Warning | Connections/buffer owners, error rate |

Không page chỉ vì một biểu đồ đang 80% mà thiếu ngữ cảnh tải và latency. Tuy nhiên nếu một workload đã mất request/đang OOMKilled, phải ưu tiên impact alert dù chưa thu thập được đầy đủ native breakdown.

## 14. Thu thập bằng chứng: lệnh nào cho câu hỏi nào?

### 14.1. Cấu hình và thông tin JVM đang chạy

~~~bash
jcmd PID_THUC_TE VM.command_line
jcmd PID_THUC_TE VM.flags
jcmd PID_THUC_TE VM.system_properties
jcmd PID_THUC_TE GC.heap_info
~~~

VM.system_properties có thể hiển thị URL, paths hoặc properties chứa dữ liệu nhạy cảm; chỉ thực hiện khi cần và **không đính kèm output nguyên văn vào ticket công khai**. jcmd thường yêu cầu quyền OS tương ứng và JVM có diagnostic attach hỗ trợ. Nếu attach mechanism bị tắt hoặc process đã chết, những lệnh này có thể không hoạt động.

### 14.2. Heap histogram

~~~bash
jcmd PID_THUC_TE GC.class_histogram
~~~

Histogram cho biết số lượng objects và shallow bytes theo class. Hữu ích để thấy byte[], char[], String, Map entries, session objects hoặc framework entities chiếm nhiều heap.

Nhưng histogram không chỉ ra đầy đủ **đường giữ tham chiếu** (GC roots/dominator tree), nên có thể thấy rất nhiều byte[] mà chưa biết cache nào giữ chúng. Công cụ có thể tạo pause đáng kể, đặc biệt với heap lớn; không chạy liên tục trong peak traffic.

### 14.3. Heap dump

Với JDK hỗ trợ và đủ quyền/dung lượng:

~~~bash
jcmd PID_THUC_TE GC.heap_dump /secure-dumps/inventory-incident.hprof
~~~

Heap dump có thể rất lớn, dừng ứng dụng tạm thời hoặc tạo áp lực disk. Một số lệnh mặc định có thể kích hoạt Full GC; behavior phụ thuộc JDK/flags. Dùng trên production chỉ khi impact và capacity đã được đánh giá, theo incident runbook.

Heap dump thường chứa object values: session tokens, personal data, API credentials, SQL query values, JWTs và thông tin nhạy cảm khác. Cần mã hóa, giới hạn quyền, retention ngắn và kênh chia sẻ được phê duyệt. Không gửi heap dump tới công cụ bên ngoài thiếu phê duyệt dữ liệu.

### 14.4. Automatic heap dump on OOME

Một cấu hình dự phòng:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure-dumps
~~~

Phải chuẩn bị volume/disk/ACL đủ lớn và kiểm thử đường dẫn trong môi trường tương đương. Một JVM OOME không bảo đảm heap dump luôn được tạo thành công; nếu OS kill process trước, path không ghi được hoặc lỗi nằm ở native allocation, có thể không có file hữu ích.

Không đặt heap dump vào webapps, static resource directory hoặc log collector public. Kiểm tra tên file theo cách JVM thực tế sinh ra, vì mỗi lần lỗi hoặc restart có thể tạo file khác.

### 14.5. Thread dump

~~~bash
jcmd PID_THUC_TE Thread.print -l
~~~

Thread dump giúp tìm quá nhiều platform threads, thread names, trạng thái WAITING/BLOCKED, stack traces trong HTTP clients/DB calls và deadlocks. Đối với virtual threads, JDK có các cơ chế dump/JFR riêng; thread dump truyền thống có thể không biểu diễn mọi virtual-thread activity như mong muốn.

Thread dump cũng có thể chứa tên thread, paths, args hoặc dữ liệu ứng dụng gián tiếp; phải bảo vệ output. Đừng đọc mỗi thread count rồi gọi đó là thread leak; cần so sánh qua thời gian, trạng thái và ownership.

### 14.6. Java Flight Recorder (JFR)

JFR có thể thu allocation profiling, GC events, thread/monitor events, I/O và một số native memory signals tùy JDK/config. Nó hữu ích khi lỗi khó tái hiện và cần quan sát trước khi OOME.

Ví dụ command khi JFR khả dụng:

~~~bash
jcmd PID_THUC_TE JFR.start name=memory-incident settings=profile duration=120s filename=/secure-dumps/memory-incident.jfr
~~~

Recording settings=profile có chi phí và độ chi tiết riêng; cần đo và chọn trước khi dùng production. JFR file có thể chứa stack traces, class names, URLs và dữ liệu nhạy cảm. Không coi JFR là cách thu heap dump tương đương: chúng trả lời những câu hỏi khác.

### 14.7. NMT: Native Memory Tracking

NMT là công cụ HotSpot theo dõi memory do JVM quản lý theo các categories như Java Heap, Class, Thread, Code, GC, Compiler, Internal và các nhóm khác. Phải **bật NMT từ lúc khởi động JVM**:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Hoặc detail nếu cần mức granularity cao hơn, kèm đánh giá overhead:

~~~text
-XX:NativeMemoryTracking=detail
~~~

Lệnh thu thập:

~~~bash
jcmd PID_THUC_TE VM.native_memory summary scale=MB
jcmd PID_THUC_TE VM.native_memory baseline
# Đợi qua một chu kỳ workload đã định và thu diff:
jcmd PID_THUC_TE VM.native_memory summary.diff scale=MB
~~~

NMT có overhead (tài liệu Oracle đề cập có thể khoảng 5–10% tùy workload/mode), cần kiểm chứng trước khi bật thường trực. **Không thể bật NMT từ chế độ off sang summary/detail ngay trong JVM đang chạy chỉ bằng jcmd**; phải khởi động JVM mới với flag phù hợp. NMT cũng không theo dõi đầy đủ JNI/third-party native memory và một số JDK class library allocations, vì vậy NMT không phải phép đo toàn bộ RSS.

### 14.8. NMT reserved và committed

Ví dụ cấu trúc output:

~~~text
Native Memory Tracking:
Total: reserved=..., committed=...

- Java Heap (reserved=..., committed=...)
- Class     (reserved=..., committed=...)
- Thread    (reserved=..., committed=...)
- Code      (reserved=..., committed=...)
- GC        (reserved=..., committed=...)
~~~

Reserved cao không đồng nghĩa đã dùng RAM vật lý. Khi NMT Thread committed tăng cùng số platform threads, đó là một manh mối; khi NMT Class committed tăng cùng classloader retention, đó là manh mối khác. So sánh **diff sau baseline với cùng workload**, đừng dựa vào ảnh chụp đơn lẻ rồi kết luận leak.

### 14.9. OS/cgroup evidence

Trên Linux, khi có quyền:

~~~bash
ps -o pid,rss,vsz,nlwp,etime,cmd -p PID_THUC_TE
cat /proc/PID_THUC_TE/status
cat /proc/PID_THUC_TE/limits
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

Đường cgroup v2 trên chỉ áp dụng nếu runtime/container cho phép truy cập file tương ứng; cgroup v1 hoặc Kubernetes runtime khác có layout riêng. Trong Kubernetes, cũng có thể xem pod status/events và metrics từ node/cAdvisor được phép. Đừng thay đổi cgroup files chỉ để điều tra và không dùng một lệnh shell đọc sai cgroup của process rồi kết luận.

## 15. Chọn công cụ theo vùng bộ nhớ

| Thông điệp/tín hiệu | Công cụ ưu tiên | Bằng chứng cần tìm |
|---|---|---|
| Java heap space | GC logs, heap dump, histogram, heap metrics | Dominators, retained objects, after-GC live set |
| GC overhead limit exceeded | GC logs, allocation profiling, heap dump | GC thrashing, live set cao, allocation spikes |
| Metaspace | ClassLoadingMXBean, VM.classloader_stats, VM.metaspace, heap dump | WebappClassLoaders cũ, dynamic classes, class counts |
| Compressed class space | MemoryPoolMXBean, class stats, flags | CCS committed/used/max, retained classloaders |
| Direct buffer memory | BufferPoolMXBean, NMT, library pool metrics | Direct allocations, channels/ByteBuf lifecycle |
| Unable to create native thread | Thread dumps, OS nlwp, pids.current/max, -Xss | Thread leak, pids limit, stack budget |
| Requested array size exceeds VM limit | Stack trace, heap/allocation context, code review | Invalid length/overflow, huge contiguous arrays |
| Native allocation/fatal JVM error | NMT, RSS/maps, hs_err, native profiler | JNI/native allocations, fragmentation, code cache |
| Container OOMKilled | cgroup events, pod status, RSS/memory.current | OS kill and process peak vs container limit |

**Một lỗi có thể cần nhiều công cụ.** Ví dụ DirectByteBuffer wrapper giữ native memory: heap dump cho đường giữ Java reference, BufferPoolMXBean cho tổng direct capacity, NMT/RSS cho native budget. Không nên chọn một nguồn rồi bỏ qua các số liệu mâu thuẫn.

## 16. Runbook production khi Tomcat báo OOME

Một incident memory có thể gây restart liên tục, tạo thêm tải lên những Tomcat nodes còn sống, làm mất session hoặc khiến database chịu retry storm. Runbook cần ưu tiên **giữ dịch vụ và dữ liệu an toàn**, sau đó thu thập bằng chứng phù hợp với mức tác động.

### 16.1. 0–2 phút: xác nhận tác động và phân loại lỗi

1. Xác định service/Host/Context, node/pod, artifact version và thời điểm lỗi.
2. Kiểm tra edge/proxy 5xx, p95/p99 latency, Tomcat readiness và số nodes khỏe.
3. Xác định Java OutOfMemoryError message hay container OOMKilled/fatal crash.
4. Ghi flags Xmx/MaxRAMPercentage/MaxMetaspaceSize/MaxDirectMemorySize, memory limit, classloader/deploy events.
5. Kiểm tra có reload/restart loop hoặc retry amplification đang diễn ra không.

Nếu một node đã bị kill, không cố chạy jcmd vào PID cũ. Lấy pod previous logs, events, heap dump/JFR đã được lưu trước, GC logs và metrics đã có trong collector.

### 16.2. 2–5 phút: ổn định traffic và giữ bằng chứng

- Theo chính sách LB, đưa node không ready khỏi pool và drain connections nếu phù hợp.
- Dừng/defer batch import hoặc traffic không thiết yếu đang gây allocation spike.
- Giảm concurrency/rate limits có kiểm soát để không lan áp lực sang DB và nodes khác.
- Không restart mọi nodes đồng thời khi chưa có capacity và rollback plan.
- Nếu có thể, giữ một node/canary để thu diagnostics mà không gây rủi ro dữ liệu.
- Bảo đảm các file heap dump/GC/JFR được lưu trên volume đúng, đủ dung lượng và có quyền phù hợp.

Không tạo heap dump trên một JVM đang sát giới hạn container mà không đánh giá I/O/pause; thao tác này có thể làm incident nặng hơn. Với JVM đã chết, ưu tiên dữ liệu được thu **trước** sự cố.

### 16.3. 5–15 phút: quyết định theo vùng

| Nhóm | Ưu tiên |
|---|---|
| Heap space / GC overhead | After-GC usage, heap dump nếu an toàn, allocation source, giảm tải, bounded cache/queue |
| Metaspace / CCS | Class count, redeploy history, classloaders cũ, cleanup thread/driver/static references |
| Direct buffer | Direct BufferPool, network connection count, buffer owners, native headroom |
| Native thread | JVM/OS thread count, pids limit, executor leak, -Xss |
| Native/OOMKilled | Cgroup events, RSS/NMT, JNI/native allocations, container sizing |
| Huge array | Stack trace nơi tính array length, request body/report size, bounds validation |

Nếu có bằng chứng rất mạnh rằng một release mới gây retention leak hoặc allocation spike, **rollback release** thường an toàn hơn sửa JVM flags không qua test. Tuy nhiên rollback phải lưu ý schema migration, cache/session compatibility và request đang xử lý.

### 16.4. Sau khi giảm impact: root cause và hành động lâu dài

1. Ghi timeline heap/RSS/Metaspace/direct/threads và các deploy/restart events.
2. Phân tích dump/dominator roots hoặc NMT diff đúng vùng, tránh xử lý chỉ dựa trên symptom.
3. Chọn fix code/config, tạo test tái hiện memory trend.
4. Định nghĩa SLO latency/error rate và memory headroom criteria cho canary.
5. Rollout theo node, đo hậu quả của GC, native RSS và request tail latency.
6. Lưu bài học trong runbook, bổ sung cảnh báo sớm khi after-GC live set/class count/RSS tăng.

## 17. Tomcat WebappClassLoader và lỗi sau redeploy

### 17.1. Vì sao “restart Tomcat hết OOME” chưa phải cách sửa?

Restart JVM xóa mọi heap objects, classloaders, native buffers, threads và pools gắn với process. Nếu source leak vẫn tồn tại, memory lại tăng sau vài giờ hoặc vài đợt deploy. Restart là biện pháp giảm impact có thể cần thiết, không chứng minh root cause được xử lý.

### 17.2. Servlet lifecycle và tài nguyên phải dừng

Khi ứng dụng undeploy, các thành phần tự tạo nên được quản lý dọn dẹp qua cơ chế lifecycle thích hợp, chẳng hạn ServletContextListener.contextDestroyed cho executor/client do ứng dụng sở hữu:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@WebListener
public final class InventoryBackgroundLifecycle
        implements ServletContextListener {

    private ExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newFixedThreadPool(4);
        event.getServletContext().setAttribute(
                "inventoryExecutor", executor);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ExecutorService owned = executor;
        if (owned == null) {
            return;
        }
        owned.shutdown();
        try {
            if (!owned.awaitTermination(10, TimeUnit.SECONDS)) {
                owned.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            owned.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Đây là **ví dụ cơ chế sở hữu/cleanup** tương thích cú pháp Java 11+/Jakarta Servlet, không phải cấu hình executor production đầy đủ. FixedThreadPool có queue mặc định có thể không giới hạn; trong production nên dùng ThreadPoolExecutor với bounded queue, rejection policy, task deadlines, cancellation và cách stop phù hợp workload. Không đặt tasks không thể dừng vào executor rồi giả định shutdownNow sẽ kết thúc mọi I/O/blocking operation.

### 17.3. ThreadLocal trên Tomcat request threads

Các request threads của Tomcat có thể được reuse qua nhiều requests, trong khi ThreadLocal của ứng dụng giữ lại object graph:

~~~java
private static final ThreadLocal<String> REQUEST_CONTEXT =
        new ThreadLocal<>();

public void handle(String requestId) {
    try {
        REQUEST_CONTEXT.set(requestId);
        // Xử lý request.
    } finally {
        REQUEST_CONTEXT.remove();
    }
}
~~~

Ví dụ dùng String nhỏ nhưng cùng nguyên lý với context chứa nhiều objects. Nếu ThreadLocal không được remove trong finally, object có thể tồn tại lâu hơn request. Trong trường hợp classloader lifecycle, thread lâu sống do container hoặc thread pool giữ lại value/class từ WAR cũ có thể ngăn unloading.

Không lưu ServletRequest/HttpSession hoặc large DTOs trong global ThreadLocal mà không có scope cleanup rõ. Với async dispatch, request có thể chuyển thread; cần giải pháp context propagation và cleanup phù hợp framework.

### 17.4. JDBC DriverManager và shared resources

Driver JDBC được register từ WebappClassLoader có thể tạo reference trong DriverManager hoặc thư viện khác giữ lớp thuộc WAR cũ. Tomcat có cơ chế phòng tránh một số trường hợp classloader leak, nhưng ứng dụng vẫn phải quản lý JDBC drivers/pools tùy ownership.

Nếu DataSource/JNDI do Tomcat container tạo và quản lý, **đừng đóng pool dùng chung trong Servlet.destroy()**. Nếu app tự tạo HikariDataSource/HTTP client/Executor, app chịu trách nhiệm đóng chúng khi Context dừng.

### 17.5. Dấu hiệu memory leak qua nhiều lần WAR redeploy

| Vòng triển khai | Classes loaded/live | Metaspace committed | Heap after GC | Điều đáng nghi |
|---|---:|---:|---:|---|
| Deploy 1 | 14.000 | 120 MiB | 220 MiB | Baseline |
| Redeploy 2 | 23.000 | 180 MiB | 310 MiB | Classloader cũ còn giữ? |
| Redeploy 3 | 32.000 | 250 MiB | 400 MiB | Nghi retention |
| Redeploy 4 | 41.000 | 330 MiB | 495 MiB | Cần kiểm tra GC roots |

Toàn bộ số liệu là **tình huống giả định**, không có ngưỡng chung cho mọi ứng dụng. Cần đặt cạnh class unload events, live classloader references và trạng thái sau đủ thời gian/GC phù hợp, vì JVM có thể giữ committed capacity để tái sử dụng dù không còn leak.

### 17.6. JreMemoryLeakPreventionListener có tác dụng gì?

JreMemoryLeakPreventionListener là Tomcat Server-level lifecycle listener giúp phòng ngừa một số tình huống JRE code khởi tạo singleton với WebappClassLoader làm thread context classloader, gây classloader retention hoặc locked JAR files. Nó nên được xem là **lớp phòng ngừa của container**, không phải garbage collector thay thế cho việc cleanup app threads, static references và native resources.

Đừng tự sửa hoặc xóa Listener được bản phân phối Tomcat cấu hình sẵn khi chưa hiểu mục đích và tác động; đọc tài liệu đúng phiên bản trước khi thay.

## 18. Các mẫu code gây áp lực bộ nhớ và cách thay thế

### 18.1. Đọc toàn bộ HTTP body thành một byte array

Mẫu rủi ro:

~~~java
byte[] bytes = request.getInputStream().readAllBytes();
// Nếu body lớn hoặc nhiều requests đồng thời, heap spike mạnh.
~~~

Mẫu streaming theo chunks khi phù hợp:

~~~java
byte[] buffer = new byte[64 * 1024];
long total = 0;
int read;
while ((read = request.getInputStream().read(buffer)) != -1) {
    total += read;
    if (total > MAX_BODY_BYTES) {
        throw new IllegalArgumentException("Body vượt giới hạn");
    }
    // Chuyển chunk vào sink được quản lý quota; không gom toàn bộ vào List.
}
~~~

Đoạn này chỉ minh họa bounded reading; MAX_BODY_BYTES là giới hạn đã được định nghĩa bởi ứng dụng, sink phải được thiết kế có backpressure/authorization và xử lý cleanup khi lỗi. Với HTTP upload, nên áp dụng cả giới hạn ở reverse proxy và Servlet multipart/application layers để chặn sớm.

### 18.2. Cache không giới hạn

Mẫu rủi ro:

~~~java
private static final java.util.Map<String, byte[]> CACHE =
        new java.util.concurrent.ConcurrentHashMap<>();

public static void remember(String key, byte[] payload) {
    CACHE.put(key, payload); // Không TTL, không size quota.
}
~~~

Nếu key mới liên tục xuất hiện, CACHE có thể giữ bytes vô hạn. Giải pháp là bounded cache có maximumSize/maximumWeight/TTL/eviction policy hoặc chuyển dữ liệu sang storage bên ngoài phù hợp. Cache phải có metrics entry count, hit/miss, eviction và bytes budget; không dùng heap max làm giới hạn cache mặc định.

### 18.3. ORM kết quả lớn

Mẫu rủi ro:

~~~text
SELECT hàng triệu rows
    -> framework materialize List<Entity>
    -> JSON serializer tạo object graph/byte arrays bổ sung
    -> HTTP response
~~~

Giải pháp có thể là pagination, cursor/streaming theo transaction, giới hạn page size và serialization theo chunks. Không chuyển sang streaming nếu framework/JDBC driver sẽ giữ transaction mở vô hạn mà không có timeout/backpressure.

### 18.4. Executor queue không giới hạn

Một số executor factories dùng queue rất lớn hoặc không giới hạn, làm nhiệm vụ tồn đọng giữ request/context objects trong heap. Chỉ nhìn active thread count có thể không thấy vấn đề vì threads vẫn ở max cố định, trong khi **queued tasks** tăng.

Nên dùng bounded queue với rejection/backpressure, task timeout và cancellation. Những công việc bền vững cần queue/message broker có khả năng persistence và quota, không biến JVM heap thành kho lưu hàng triệu pending jobs.

### 18.5. Cache session và JSP compiled classes

Một ứng dụng giữ nhiều HttpSession object graphs hoặc liên tục tạo dynamic classes/proxies có thể làm heap và Metaspace tăng theo những cơ chế khác nhau. JSP compilation, framework class generation hoặc hot reload cần được đo theo class count/Metaspace, còn session object size cần đo bằng heap analysis.

Không thay cả session timeout, classloader settings và -Xmx trong một lần rollout nếu muốn biết biện pháp nào giải quyết nguyên nhân.

## 19. Thực hành trên staging: tái hiện và phân loại có giới hạn

Bài thực hành chỉ dành cho môi trường cô lập được cấp quyền. **Không** cố tạo OOME, OOMKilled, đầy disk hoặc pids exhaustion trên production. Trước khi làm, bảo đảm test JVM có giới hạn tài nguyên, không dùng dữ liệu thật và không ảnh hưởng workload chung.

### 19.1. Lab A — heap OOME trên JVM riêng

Mục tiêu: quan sát heap limit, heap dump và after-GC behavior. Java class sau chỉ dùng trong JVM thử nghiệm với kích thước heap nhỏ:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class HeapPressureLab {
    public static void main(String[] args) {
        List<byte[]> retained = new ArrayList<>();
        while (true) {
            retained.add(new byte[1024 * 1024]);
        }
    }
}
~~~

Chạy **chỉ trên lab process riêng** với -Xmx64m và -XX:+HeapDumpOnOutOfMemoryError; không dùng cùng process Tomcat hoặc database shared. Trên nền tảng phù hợp, heap sẽ hết chỗ vì retained List. Sau đó dùng heap analyzer để tìm ArrayList/byte[] retained. Nếu không được phép chạy synthetic OOME trong môi trường hiện tại, có thể dùng một heap dump mẫu đã được làm sạch dữ liệu.

### 19.2. Lab B — JMX MemoryPools

Trên Tomcat staging, xem HeapMemoryUsage, Metaspace, Compressed Class Space, BufferPool direct/mapped, thread count, loaded classes. Ghi:

~~~text
Timestamp | Heap used/max | Metaspace used | CCS used
          | Direct memory | Live threads   | Pod RSS/limit
~~~

Không giả định mọi JDK/collector có cùng MBean names hoặc mọi metrics đã được exporter xuất. Xác minh source trước khi vẽ Grafana panels.

### 19.3. Lab C — redeploy nhiều lần, đo Metaspace

Thực hiện trên một bản WAR **staging có thể redeploy an toàn**:

1. Ghi class count/Metaspace baseline sau warm-up.
2. Redeploy WAR, chờ startup ổn định và đo lại.
3. Lặp lại vài vòng với thời gian chờ/traffic tương đương.
4. Kiểm tra lớp từ những WebappClassLoaders cũ có còn giữ references không.
5. Xem Tomcat warning logs về threads/JDBC drivers/ThreadLocal.
6. Sửa cleanup code nếu có bằng chứng leak; thử lại với cùng điều kiện.

Chỉ số reserved Metaspace không giảm ngay sau redeploy **không tự đủ** để kết luận leak; quan sát class unloading, committed/used và retained roots mới có ý nghĩa.

### 19.4. Lab D — NMT baseline và diff

Nếu đã bật NMT khi startup của JVM thử:

~~~bash
jcmd PID_THUC_TE VM.native_memory baseline
# Thực hiện một workload staging đã đo.
jcmd PID_THUC_TE VM.native_memory summary.diff scale=MB
~~~

So sánh Java Heap/Class/Thread/Code/GC categories và dữ liệu OS. Nếu RSS tăng nhưng NMT tracked committed không giải thích đủ, mở rộng điều tra tới native library/JNI, mapped memory, allocator hoặc page accounting.

### 19.5. Lab E — thread/pids và bounded executor

Không tạo hàng chục nghìn OS threads để ép production hết pids. Trên staging, dùng một ThreadPoolExecutor giới hạn size/queue và đo queue depth, active threads, rejected tasks. Kiểm tra sau undeploy, các threads app tự tạo được dừng. Quan sát -Xss, pids.current/max và process NLWP.

### 19.6. Điều kiện PASS của lab

- Xác định chính xác **vùng** bị gây áp lực.
- Biết log/metric nào chứng minh tình trạng.
- Biết vì sao một metric khác có thể vẫn thấp.
- Biết thao tác nào làm dữ liệu tăng và khi nào nó được giải phóng.
- Có giải pháp giới hạn/cancellation/cleanup hơn là chỉ tăng memory flags.
- Có phương án kết thúc thử nghiệm, xóa bản dump theo policy và khôi phục staging.

## 20. Case study: cùng là “hết bộ nhớ” nhưng nguyên nhân khác nhau

Các case study dưới đây là **tình huống giả định** nhằm luyện cách suy luận và chọn bằng chứng, không phải dữ liệu từ một sự cố cụ thể.

### 20.1. Case A — Tomcat bị OOMKilled sau khi nâng -Xmx

Topology: 3 pods Tomcat, mỗi pod memory limit 2 GiB. Sau khi nâng -Xmx từ 1 GiB lên 1,8 GiB, một pod thường xuyên bị OOMKilled khi traffic upload tăng.

| Tín hiệu | Quan sát |
|---|---|
| Java heap used | Khoảng 1,1 GiB trước khi pod chết |
| Metaspace | 150 MiB |
| Direct buffers | Tăng khi upload concurrency cao |
| Cgroup memory | Chạm 2 GiB limit |
| Java OOME message | Không có |
| Kubernetes reason | OOMKilled |

**Không nên kết luận:** Java heap leak, vì heap used chưa chạm -Xmx và kernel kill trước khi JVM ném OOME.

**Hướng điều tra:** container memory accounting, direct buffers, in-flight uploads, thread stacks, heap committed, native memory và JDK/GC ergonomics. Hạ -Xmx về một mức có native headroom hoặc tăng container limit sau capacity review; đồng thời kiểm soát upload concurrency/streaming và đo peak usage.

**Bằng chứng PASS:** pod memory peak có margin ổn định; upload hợp lệ thành công; không OOMKilled trong thử tải tương đương; p95/p99 latency và GC pauses không xấu đi.

### 20.2. Case B — Metaspace tăng qua từng lần WAR redeploy

Triệu chứng: cứ sau 10 lần deploy, Metaspace committed tăng, loaded class count gần như chỉ tăng, dù traffic thấp. Tomcat log có warning về thread của webapp cũ chưa dừng.

**Hypothesis:** một scheduled executor giữ TCCL hoặc callback thuộc WebappClassLoader cũ, khiến class metadata không được unload.

**Xác minh:** xem classloader stats và dump để thấy root path từ live thread → classloader cũ; đối chiếu sau khi xử lý executor.shutdown/awaitTermination và cleanup references trong Context lifecycle.

**Fix:** quản lý executor/app-owned clients đúng lifecycle, bounded queue và cancel tasks. Tăng MaxMetaspaceSize chỉ có thể kéo dài thời gian trước khi lỗi tái phát, không thay root cause.

### 20.3. Case C — Heap OOME khi xuất báo cáo CSV

Triệu chứng: GET /reports/export đôi lúc trả 500; log Java heap space; heap dump có một byte[] và StringBuilder lớn, giữ bởi report service.

**Hypothesis:** ứng dụng dựng toàn bộ báo cáo trong bộ nhớ trước khi trả response. Với 200 requests concurrent, peak heap tăng theo tích số của số report và kích thước.

**Fix:** giới hạn phạm vi báo cáo, xuất theo cursor/chunk, stream vào response hoặc object storage với backpressure, quota và timeout phù hợp. Chọn -Xmx theo peak live set hợp lệ sau khi thiết kế giới hạn.

**Test:** tải số rows nhỏ/trung bình/lớn, so sánh heap peak, p99, error rate và response correctness.

### 20.4. Case D — Direct memory error, heap biểu đồ vẫn xanh

Triệu chứng: API upload ảnh/streaming trả lỗi, thông điệp Cannot reserve ... direct buffer memory; heap used thấp, nhưng BufferPool direct memory tiến sát giới hạn.

**Hypothesis:** một network library dùng pooled direct ByteBuf và một error path bỏ quên release, hoặc concurrent streams vượt budget.

**Fix:** dùng leak detector theo đúng thư viện, kiểm tra ownership và try/finally, giới hạn streams/concurrency, xác nhận direct-memory sizing. Nếu NMT không giải thích hết RSS, xem native allocations khác.

**Không làm:** tăng -Xmx như cách sửa chính; nó có thể lấy thêm native headroom và khiến OOMKilled.

### 20.5. Case E — Không tạo được thread dù heap còn trống

Triệu chứng: OOME unable to create native thread; JVM live platform thread count tăng liên tục, gần cgroup pids.max; log có nhiều threads từ một custom executor được tạo theo từng request.

**Hypothesis:** app tạo thread pool mới cho mỗi request mà không đóng, dẫn đến thread leak. -Xmx không liên quan trực tiếp.

**Fix:** dùng một executor được quản lý theo lifecycle, bounded queue và cancellation; kiểm tra OS/pids limits sau khi loại leak. Xem lại framework async design nếu request I/O-blocking gây giữ thread quá lâu.

### 20.6. Case F — Mất bộ nhớ sau khi nâng framework

Triệu chứng: Metaspace/Class count tăng mạnh ngay khi startup sau release mới; không có nhiều redeploy. Heap ổn, classloader count thấp.

**Hypothesis khả dĩ:** framework version mới sinh nhiều proxy/generated classes hợp lệ, hoặc một bug sinh classes không giới hạn.

**Bước xác minh:** so sánh class histogram, number of generated classes, app startup behavior và class metadata trước/sau release. Nếu live set thực sự tăng hợp lệ, có thể tăng resource budget; nếu generated classes tăng theo request mà không ổn định, cần sửa code/config.

**Bài học:** Không mọi Metaspace tăng là WebappClassLoader leak; phải phân biệt nhiều classes trong một loader với nhiều loaders cũ chưa unload.

### 20.7. Case G — Một lỗi “Out of swap space?” ngoài heap

Triệu chứng: JVM báo native allocation failure khi tải cao, NMT cho thấy Thread, Code và GC có committed allocations nhưng một native image library không nằm trong tracking chi tiết; RSS tăng nhanh.

**Hướng xử lý:** kiểm tra hs_err/native call stack, third-party native profiler nếu được phép, memory mappings, cgroup, allocator settings và kích thước batch ảnh. Giới hạn concurrent native operations và đánh giá thay thư viện/version.

**Đừng khẳng định:** chỉ cần giảm heap hoặc tăng MaxDirectMemorySize là hết; đây có thể là JNI malloc bên ngoài direct-buffer tracking.

## 21. Bảng quyết định: chỉnh tham số nào sau khi có bằng chứng?

| Phát hiện được xác minh | Có thể cân nhắc | Điều kiện và rủi ro |
|---|---|---|
| Heap live set hợp lệ vượt -Xmx | Tăng -Xmx hoặc tối ưu memory footprint | Container/native headroom, GC latency và peak tải đủ |
| Heap retained bởi unbounded cache | Fix eviction/bounded cache | Tăng -Xmx chỉ hoãn sự cố |
| Heap spike do JSON/report | Chunk/stream/limit request | Giảm peak mà không phá contract API |
| Metaspace do classloader leak | Dừng thread, cleanup references, unload | Tăng MaxMetaspaceSize không sửa ownership |
| Metadata classes hợp lệ cần lớn hơn cap | Tăng MaxMetaspaceSize có kiểm chứng | Native memory và deployment pattern vẫn đủ |
| Compressed class space đạt giới hạn | Phân tích CCS/class generation, cân nhắc CompressedClassSpaceSize | Không nhầm với tổng heap |
| Direct buffer đạt limiter riêng | Giảm retention/concurrency, cân nhắc MaxDirectMemorySize | Phải chừa native headroom |
| Platform threads chạm pids.max | Fix executor leaks, sizing pids/TasksMax nếu workload hợp lệ | Không chỉ giảm -Xss hoặc nâng limit mù quáng |
| Native RSS tăng ngoài NMT | Điều tra JNI/allocator/mapped, giảm native tasks | NMT không bao quát mọi allocations |
| Pod OOMKilled do tổng memory | Điều chỉnh heap/native budget hoặc cgroup limits | Phải đo tổng process/container footprint |
| Huge array allocation | Validate length, use chunks/streaming | Tăng -Xmx không vượt VM array limit |

**Không có JVM flag “chống mọi OOME”.** Một flag thay đổi giới hạn của một vùng có thể khiến vùng khác chịu áp lực hơn. Các thay đổi phải được thử nghiệm với workload, JDK, GC và container topology thực tế.

### 21.1. Có nên dùng -XX:+ExitOnOutOfMemoryError?

Một số HotSpot JVM hỗ trợ **-XX:+ExitOnOutOfMemoryError** hoặc **-XX:+CrashOnOutOfMemoryError**. Chúng cho phép cấu hình hành vi thoát/crash khi OutOfMemoryError được JVM ném, giúp service manager/orchestrator thay thế instance theo policy. Đây là quyết định vận hành đáng cân nhắc đối với dịch vụ không thể bảo đảm state sau OOME.

Nhưng:

- ExitOnOutOfMemoryError không làm lỗi biến mất; cần fix nguyên nhân.
- Nó có thể kết thúc cả những request khác và ảnh hưởng availability nếu deployment không có redundancy.
- CrashOnOutOfMemoryError có thể tạo thêm crash artifacts/cores, rủi ro disk và dữ liệu nhạy cảm.
- OOMKilled bởi OS không phụ thuộc vào việc JVM có kịp xử lý flag hay không.
- Một số lỗi native/fatal không đi theo cùng đường Java OOME.

Đưa các flags này vào incident-response policy và test restart/readiness/session behavior, không bật tùy tiện như biện pháp “tăng độ ổn định”.

### 21.2. HeapDumpOnOutOfMemoryError và ExitOnOutOfMemoryError

Có thể phối hợp tự tạo heap dump khi JVM ném OOME rồi cho process kết thúc theo policy, nhưng phải kiểm thử **thứ tự, thời gian ghi dump, dung lượng ổ đĩa và tác động của việc process chờ dump** theo JDK cụ thể. Không có cam kết dump luôn tạo xong trước mọi kiểu termination hoặc OOM kill.

Khi một pod trong cụm restart nhanh, volume chứa dump có thể bị xóa theo lifecycle pod/container. Dùng persistent volume được bảo vệ hoặc cơ chế thu thập incident phù hợp, không lưu secret dump vào public logs.

## 22. Những hiểu nhầm cần tránh

**“OutOfMemoryError luôn nghĩa là thiếu Java heap.”** Không. Có Metaspace, Compressed Class Space, direct/native memory, native threads, array limits và các trường hợp khác.

**“Không có Java OOME nghĩa là không hề hết bộ nhớ.”** OS/cgroup có thể OOMKill JVM trước khi log hoặc heap dump được tạo.

**“Exit code 137 chắc chắn là OOMKilled.”** Chưa đủ; cần Kubernetes reason, events và OS signals.

**“Java heap used thấp nên JVM không gây áp lực RAM.”** Native threads/direct buffers/Metaspace/GC/JIT/agents còn tiêu thụ memory.

**“Tăng -Xmx luôn an toàn vì server có RAM.”** Phải xem container memory limit và native headroom; tăng heap có thể làm OOMKilled sớm hơn.

**“Metaspace reserved 1 GiB nghĩa là nó đang chiếm 1 GiB RSS.”** Reserved address space không đồng nhất committed hay resident.

**“Metaspace tăng sau redeploy chắc chắn là leak.”** Cần class unloading, live classloaders, committed/used và GC roots, không chỉ reserved.

**“Tăng MaxMetaspaceSize luôn chữa Compressed class space.”** CCS có cấu hình/phạm vi riêng; xem đúng detail message và các limits.

**“NMT đo được mọi native allocation.”** NMT theo dõi các bộ phận HotSpot/JVM; third-party JNI/native và một phần JDK library memory có thể không được phản ánh đầy đủ.

**“Heap dump cho biết chính xác bytes của mọi direct buffers.”** Heap dump chủ yếu thể hiện Java objects/references; native bytes cần nguồn đo khác.

**“GC overhead limit exceeded là một vùng RAM mới.”** Đây là một dấu hiệu GC/heap pressure, không phải một segment bộ nhớ độc lập.

**“GC.class_histogram cho biết object nào leak.”** Histogram cho counts/bytes theo class; cần retained roots/dominator tree và đối chiếu lifecycle.

**“Chạy heap dump production không có tác động.”** Heap dump có thể gây pause lớn, tốn disk và chứa secret/PII.

**“System.gc() sẽ luôn giải phóng direct buffers ngay lập tức.”** Thời điểm cleanup phụ thuộc runtime, references và ownership; đây không phải cơ chế capacity control.

**“JVM có 500 threads nên thread leak.”** Có thể là tải hợp lệ hoặc threads idle; phải xem trend, owners, stacks và pids/stack budget.

**“Virtual threads cũng chiếm một platform thread stack -Xss mỗi cái.”** Không; cơ chế virtual threads khác, dù heap/concurrency/carrier resources vẫn quan trọng.

**“Tăng database pool hoặc Tomcat maxThreads chỉ giúp nhanh hơn.”** Nhiều requests/threads có thể làm peak heap, queue và native stacks tăng trong khi DB throughput không đổi.

**“Restart hết lỗi nghĩa là đã xử lý root cause.”** Restart dọn tất cả state tạm thời; leak/batch/retention sẽ tái diễn nếu code/config không đổi.

**“Tomcat process còn chạy sau OOME thì dịch vụ chắc chắn an toàn.”** Một request thread có thể sống nhưng state hoặc resource pool đã bị ảnh hưởng; cần health checks và recovery policy.

**“Muốn test thì cứ ép production OOME.”** Không. Synthetic OOME và heap stress chỉ được thực hiện ở môi trường cô lập có quota/cấp phép.

## 23. Checklist vận hành bộ nhớ và JVM

### 23.1. Trước khi có incident

- [ ] Biết Tomcat/JDK/GC version, -Xmx và cgroup/container memory limit thực tế.
- [ ] Có memory budget cho heap, Metaspace, direct/native, thread stacks và margin.
- [ ] Có Heap/Metaspace/BufferPool/thread metrics, process RSS và OOMKilled events.
- [ ] Có GC logs được rotate, retention và quyền file an toàn.
- [ ] Có kế hoạch thu heap dump/JFR/NMT cho tình huống cần điều tra.
- [ ] Biết các JVM flags được truyền từ đâu: CATALINA_OPTS, service wrapper, container.
- [ ] Có SLO/readiness, load test và canary sau thay đổi memory/concurrency.
- [ ] Có định nghĩa bounded queues, cache limits, request size limits và session size policy.
- [ ] Có quy trình leak test khi redeploy WAR và cleanup các resources do app sở hữu.

### 23.2. Khi lỗi xuất hiện

- [ ] Lưu detail message/stack trace hoặc OS OOMKilled reason kèm timestamp.
- [ ] Ghi node/Context/Host, artifact digest, deploy history và traffic peak.
- [ ] Phân biệt Java heap error, native thread/direct/Metaspace, fatal JVM crash và OOMKilled.
- [ ] Kiểm tra after-GC heap, class counts, BufferPool, live threads, RSS và container memory.
- [ ] Chọn heap dump, NMT, JFR, thread dump hoặc native diagnostics đúng mục tiêu.
- [ ] Không chạy diagnostic nặng nếu nguy cơ làm mất dịch vụ cao hơn lợi ích.
- [ ] Không làm lộ heap dump, JVM properties, JFR hoặc hs_err chứa dữ liệu nhạy cảm.
- [ ] Giảm impact qua LB/draining/rate limiting/rollback có kiểm soát, không restart toàn cụm mù quáng.

### 23.3. Khi sửa và rollout

- [ ] Có hypothesis dựa trên dump/trend/trace, phân biệt leak và legitimate live set.
- [ ] Fix được source retention hoặc allocation, không chỉ tăng limit.
- [ ] Tính lại native budget khi đổi -Xmx/MaxMetaspaceSize/MaxDirectMemorySize/-Xss.
- [ ] Kiểm thử số requests đồng thời, upload/report size, session count và redeploy.
- [ ] Kiểm tra GC pauses, p95/p99, RSS/container peaks và dependency saturation.
- [ ] Phát hành canary, so sánh với control và có rollback.
- [ ] Kiểm tra OOME diagnostic/dump flag vẫn dùng được và không gây disk leak.
- [ ] Cập nhật runbook và cảnh báo based on after-GC used/classloader/native trends.

### 23.4. Khi kết thúc incident

- [ ] Ghi causal timeline, điều gì đã kích hoạt lỗi, bằng chứng vùng memory.
- [ ] Lưu postmortem và owner của fix/monitoring gap.
- [ ] Dọn/stored dumps theo retention, audit và chính sách PII.
- [ ] Hoàn nguyên diagnostic flags gây overhead cao nếu không cần dài hạn.
- [ ] Đảm bảo memory headroom và SLO ở tải tương đương trước incident.
- [ ] Đặt test tự động để tránh regression leak/classloader retention trong CI/staging.

## 24. Tài liệu tham khảo chính thức

- [Oracle JDK 21 — Troubleshooting Guide](https://docs.oracle.com/en/java/javase/21/troubleshoot/): phân loại OutOfMemoryError, memory leaks, JVM diagnostics và JVM fatal errors.
- [Oracle JDK 21 — Troubleshoot Memory Leaks](https://docs.oracle.com/en/java/javase/21/troubleshoot/troubleshooting-memory-leaks.html): Java heap, Metaspace, Compressed Class Space và native memory investigation.
- [Oracle JDK 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html): cơ chế NMT, giới hạn phạm vi tracking, baseline/diff và overhead.
- [Oracle JDK 21 — jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): GC.heap_dump, class_histogram, Thread.print, VM.native_memory, JFR commands.
- [Oracle JDK 21 — java command options](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): Xmx, Xss, JVM flags, MaxRAMPercentage và garbage collector options.
- [Oracle JDK 21 — Java Management API](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/package-summary.html): MemoryMXBean, MemoryPoolMXBean, ThreadMXBean, BufferPoolMXBean.
- [Oracle JDK 21 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/): sự kiện/chẩn đoán JVM qua JFR API.
- [OpenJDK — JDK Flight Recorder](https://openjdk.org/jeps/328): JFR làm công cụ profiler/telemetry tích hợp.
- [Apache Tomcat 10.1 — Memory Leak Protection](https://tomcat.apache.org/tomcat-10.1-doc/config/listeners.html): JreMemoryLeakPreventionListener và lifecycle mitigation.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): Common/Webapp classloaders, nguyên lý isolation và redeploy.
- [Apache Tomcat 10.1 — Memory Leak How-To](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html#Finding_memory_leaks): chức năng hỗ trợ tìm classloader leaks trong Manager (chỉ truy cập khi được ủy quyền).
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): maxThreads, maxConnections và buffers/connection considerations.
- [Apache Tomcat 10.1 — Executor](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): thread pools, queueing và cấu hình Executor.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): lifecycle và xử lý request trong Servlet container.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): memory limits, cgroups và resource behavior.
- [Linux Kernel — Memory Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): memory.current, memory.max, memory.events và các giới hạn cgroup.

Cú pháp flags, diagnostic commands, default values, GC behavior, class unloading, native memory accounting và OOME detail messages có thể khác theo Java vendor, JDK version, OS và Tomcat runtime. Các ví dụ ưu tiên HotSpot/JDK 21 và Tomcat 10.1; khi chạy Tomcat 9/11, JDK khác hoặc container runtime khác, phải kiểm tra tài liệu của **đúng bản đang vận hành**. Không lấy một ví dụ test tạo OOME để chạy trên JVM production.

**Kết luận:** Một OutOfMemoryError cần được chẩn đoán theo **vùng hoặc giới hạn thực sự thất bại**, không theo cảm giác “Tomcat hết RAM”. Heap space và GC overhead liên quan live objects/GC; Metaspace/Compressed Class Space liên quan class metadata/classloaders; direct buffers, native threads và JNI dùng những nguồn ngoài heap; container OOMKilled có thể không tạo Java exception. Chọn heap dump, GC logs, classloader stats, BufferPoolMXBean, NMT, thread dump và cgroup evidence theo từng trường hợp, rồi xử lý bằng **giới hạn workload, cleanup lifecycle, capacity planning và rollout có kiểm chứng**. Tăng bộ nhớ chỉ có giá trị khi đã xác nhận nhu cầu hợp lệ và vẫn giữ đủ headroom cho các vùng khác.
