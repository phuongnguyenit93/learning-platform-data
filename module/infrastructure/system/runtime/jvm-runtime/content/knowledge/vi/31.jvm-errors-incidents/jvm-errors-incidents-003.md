# OutOfMemoryError do heap và phân biệt với rò rỉ dữ liệu

## 1. Mục tiêu điều tra

OutOfMemoryError (OOME) xuất hiện khi JVM không thể đáp ứng một yêu cầu cấp phát hoặc một giới hạn tài nguyên liên quan. Với lỗi Java heap space, vùng heap không còn đủ khả năng đáp ứng allocation sau khi garbage collector đã cố thu hồi bộ nhớ. Tuy nhiên, heap OOME không tự chứng minh ứng dụng có memory leak.

Một heap có thể cạn vì:
- Tập object còn sống thực sự lớn hơn heap được cấp.
- Object không còn cần thiết nhưng vẫn reachable từ GC roots.
- Một đợt tải hoặc payload lớn tạo allocation burst.
- Cache, queue hoặc buffer không có giới hạn.
- Ứng dụng tạo object quá nhanh so với tốc độ GC.
- Heap được cấu hình quá nhỏ so với workload.
- Một cấu trúc dữ liệu lớn hoặc array đơn lẻ không thể được cấp phát.

Bài học này giúp phân biệt heap exhaustion, memory leak, allocation churn, high-water mark và data leak; đọc GC log/heap dump; tìm đường tham chiếu giữ object; và xác minh bản sửa bằng workload lặp lại.

Mục tiêu điều tra là tìm cơ chế khiến heap không còn đủ headroom, chứng minh object nào đang được giữ và vì sao, rồi kiểm tra rằng bản sửa làm live set ổn định mà không gây regression về latency, throughput hoặc tài nguyên.

## 2. Phân biệt heap OOME, memory leak và data leak

Ba khái niệm dễ bị nhầm:

| Khái niệm | Ý nghĩa | Dấu hiệu |
|---|---|---|
| Heap OOME | JVM không thể đáp ứng allocation trong Java heap | OutOfMemoryError, GC pressure, allocation failure |
| Memory leak | Object không còn cần thiết nhưng vẫn reachable và không được thu hồi | After-GC live set hoặc retained heap tăng qua các chu kỳ tương đương |
| Data leak | Dữ liệu được tiết lộ cho người hoặc hệ thống không có quyền truy cập | Secret/PII xuất hiện trong log, dump, response hoặc storage sai quyền |

Memory leak có thể dẫn tới heap OOME, nhưng không phải mọi heap OOME đều do memory leak. Data leak là sự cố bảo mật/confidentiality, không phải nguyên nhân kỹ thuật đồng nghĩa với heap exhaustion.

Một heap dump được tạo để điều tra memory leak có thể chứa dữ liệu nhạy cảm. Vì vậy, điều tra memory leak phải đồng thời bảo vệ artifact để không tạo ra data leak thứ hai.

## 3. Những loại OutOfMemoryError cần phân biệt

Không phải mọi thông báo OOME đều chỉ heap:

| Thông báo/triệu chứng | Vùng tài nguyên liên quan | Hướng điều tra |
|---|---|---|
| Java heap space | Java heap | Live set, allocation, GC, heap sizing |
| GC overhead limit exceeded | GC dành phần lớn thời gian nhưng thu hồi rất ít heap | Live set, churn, heap pressure, collector |
| Requested array size exceeds VM limit | Kích thước array vượt giới hạn JVM/implementation | Kích thước dữ liệu, thuật toán, chia nhỏ cấu trúc |
| Metaspace | Class metadata native memory | Class loading/unloading, class loader retention, Metaspace limit |
| Compressed class space | Không gian class metadata nén | Class count, class loader và giới hạn tương ứng |
| Direct buffer memory | Direct byte buffer ngoài Java heap | BufferPoolMXBean, release/cleaner, native memory |
| unable to create native thread | OS/JVM không tạo được thread | PID/thread limit, stack size, native memory, cgroup |
| Native memory allocation failure | Native allocation hoặc process memory pressure | NMT, RSS/PSS, native library, OS/container |

Thông báo Java heap space là tín hiệu trực tiếp nhất cho heap exhaustion. Nếu container bị OOM-kill trước khi JVM ném OOME, có thể không có Java exception hoặc heap dump. Phải kiểm tra exit status, kernel/container events và memory.events.

## 4. Heap, allocation và live set

### 4.1. Các khái niệm bộ nhớ

- **Used heap:** lượng heap đang được sử dụng tại thời điểm đo; giá trị dao động theo allocation và GC.
- **Committed heap:** vùng heap JVM đã nhận từ hệ điều hành để sử dụng.
- **Max heap:** giới hạn heap tối đa, thường chịu ảnh hưởng của -Xmx.
- **Live set:** object còn reachable sau khi GC đã xử lý các vùng liên quan.
- **Allocation rate:** tốc độ tạo object mới, thường đo bằng bytes/second hoặc bytes/request.
- **Retained heap:** lượng bộ nhớ có thể được giải phóng nếu một object hoặc nhóm object không còn giữ các object khác reachable.

Used heap trước GC không đại diện cho lượng dữ liệu ứng dụng cần giữ lâu dài. Một ứng dụng có allocation churn cao có thể có used heap gần max trước GC nhưng giảm mạnh sau GC. Ngược lại, after-GC occupancy tăng dần qua workload tương đương có thể là dấu hiệu retention bất thường.

### 4.2. Vì sao after-GC quan trọng?

GC thu hồi object không còn reachable. Nếu sau các chu kỳ GC phù hợp mà heap occupancy vẫn cao, cần tìm object còn sống và đường tham chiếu tới chúng.

Không phải mọi collector đều có một phép đo live set hoàn toàn tương đương tại mỗi sự kiện. Concurrent collector có thể đo ở các pha khác nhau; số liệu phải được đọc cùng loại collector, GC phase và log context.

### 4.3. Ví dụ allocation churn

Một endpoint tạo nhiều DTO và String cho mỗi request, nhưng object được giải phóng sau khi response hoàn tất. Allocation rate cao có thể làm GC chạy thường xuyên, dù after-GC live set ổn định.

Nếu chỉ nhìn used heap hoặc số lần GC, có thể kết luận nhầm memory leak. Cần so sánh allocation rate với retained/live set.

## 5. Dấu hiệu nhận biết memory leak

Một memory leak thường thể hiện qua nhiều bằng chứng kết hợp:
- After-GC live set tăng qua các chu kỳ tải tương đương.
- Số lượng object hoặc retained heap của một nhóm class tăng theo thời gian.
- Object vẫn có đường tham chiếu từ GC roots dù nghiệp vụ đã kết thúc.
- Queue, cache, listener, ThreadLocal hoặc registry tăng mà không có giới hạn/cleanup.
- Sau drain và quiescence, bộ nhớ không trở về một plateau ổn định.
- Slope tăng theo số request hoặc số chu kỳ thay vì dừng sau warmup.

Một snapshot đơn lẻ không đủ để chứng minh leak. Cache có thể đang warm up, class metadata có thể tăng khi tải class lần đầu, hoặc allocator/collector có thể giữ committed memory để tái sử dụng.

Hãy đo qua nhiều chu kỳ cùng workload, có drain và khoảng quiescence giống nhau. Tìm retained object và ownership path thay vì chỉ nhìn RSS.

## 6. Phân biệt leak, burst, churn và high-water mark

| Hiện tượng | After-GC live set | Allocation rate | Qua nhiều chu kỳ |
|---|---|---|---|
| Memory leak | Tăng liên tục | Có thể cao hoặc bình thường | Tiếp tục tăng, không plateau |
| Allocation churn | Tương đối ổn định | Cao | Thường lặp lại quanh mức ổn định |
| Burst workload | Tăng tạm thời | Tăng đột biến | Giảm sau khi tải/drain kết thúc |
| Cache warm-up | Tăng lúc đầu | Tùy workload | Đạt plateau khi cache đầy |
| High-water mark | Có thể giữ mức cao sau peak | Đã giảm | Ổn định; allocator/heap không nhất thiết trả memory cho OS |
| Heap sizing thiếu | Cao so với Xmx nhưng không nhất thiết tăng theo chu kỳ | Có thể bình thường | Ổn định ở mức quá gần giới hạn |

Để phân biệt high-water mark với leak, kiểm tra object còn reachable và xu hướng retained heap. Heap committed hoặc RSS không giảm ngay sau GC không đủ chứng minh leak.

## 7. Xác định đúng nguyên nhân từ triệu chứng

Bắt đầu bằng các câu hỏi:
1. OOME có đúng là Java heap space không?
2. Process có bị kernel/container kill thay vì ném OOME không?
3. Lỗi xuất hiện khi tải tăng, sau một thời gian dài hay tại một request cụ thể?
4. After-GC live set có tăng qua các chu kỳ tương đương không?
5. Allocation rate có tăng bất thường không?
6. Một class hoặc object graph nào chiếm phần lớn retained heap?
7. Object đó còn reachable từ GC root nào và vì sao?
8. Heap max có phù hợp với container memory budget không?

Ghép thời điểm OOME với application log, request ID, GC log, JFR, container events và deployment changes. Không quy lỗi cho một endpoint hoặc cache chỉ vì chúng hoạt động cùng thời điểm.

## 8. Bảo đảm có bằng chứng khi OOME xảy ra

Có thể cấu hình HotSpot tạo heap dump khi OOME:

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure/jvm-dumps
-XX:ErrorFile=/secure/jvm-logs/hs_err_pid%p.log
~~~

Heap dump thường ở định dạng HPROF và chứa object graph của Java heap. ErrorFile là fatal error log, không phải heap dump; nó không thay thế HPROF.

Trước khi bật trong production:
- Tạo thư mục trước và đặt owner/permission phù hợp.
- Kiểm tra dung lượng, quota và filesystem.
- Xác định retention và cleanup.
- Kiểm soát ai được đọc/copy artifact.
- Kiểm tra hành vi khi nhiều instance cùng OOME.
- Xác minh dump thực sự được tạo trên đúng JDK và deployment image.

Heap dump có thể lớn gần với heap đang dùng, gây I/O và pause đáng kể. Không đặt vào web root, shared temp hoặc volume không đủ dung lượng.

## 9. Đọc GC log để xác định heap pressure

### 9.1. Bật unified logging trên JDK 9+

Ví dụ:

~~~bash
-Xlog:gc*,gc+heap=debug,safepoint=info:file=/secure/jvm-logs/gc.log:time,uptime,level,tags
~~~

Giữ log rotation và giới hạn dung lượng theo khả năng runtime. Tên tag và mức log có thể thay đổi theo JDK; xác minh trên binary thực tế.

### 9.2. Logging trên JDK 8

Ví dụ cấu hình thường dùng:

~~~bash
-XX:+PrintGCDetails
-XX:+PrintGCDateStamps
-Xloggc:/secure/jvm-logs/gc.log
-XX:+UseGCLogFileRotation
-XX:NumberOfGCLogFiles=5
-XX:GCLogFileSize=20M
~~~

Các flag và cách rotation phụ thuộc bản update/vendor. Kiểm tra cờ được hỗ trợ trước khi rollout.

### 9.3. Đọc các xu hướng

Theo dõi:
- Heap occupancy trước/sau GC.
- Young/old generation hoặc vùng tương ứng của collector.
- Frequency và duration của GC.
- Promotion/tenuring và old occupancy.
- Full GC hoặc concurrent cycle.
- Allocation/evacuation failure nếu log cung cấp.
- Safepoint duration và thời gian ứng dụng bị dừng.

Một Full GC không tự chứng minh leak. Điều quan trọng là lượng heap được thu hồi và xu hướng occupancy sau GC qua nhiều chu kỳ.

## 10. Thu thập histogram và heap dump

### 10.1. Class histogram

Có thể xem số lượng object và tổng shallow size theo class:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Histogram giúp tìm class có instance count hoặc shallow size lớn. Tác động có thể cao và một số cách thu thập có thể yêu cầu GC hoặc dừng process; kiểm tra impact của command trên JDK đang dùng.

Histogram không cho biết đầy đủ object nào giữ object nào. Dùng nó để định hướng, sau đó phân tích heap dump nếu cần.

### 10.2. Tạo heap dump có chủ đích

~~~bash
jcmd <pid> GC.heap_dump /secure/jvm-dumps/incident.hprof
~~~

Hoặc dùng jmap nếu JDK/runtime hỗ trợ:

~~~bash
jmap -dump:format=b,file=/secure/jvm-dumps/incident.hprof <pid>
~~~

Heap dump có thể gây pause, I/O lớn và tiêu tốn disk. Xác minh option, impact và quyền truy cập theo JDK. Không lấy dump lặp lại dày đặc trên process đang mất ổn định.

### 10.3. Dump khi OOME và dump thủ công

Dump tự động giúp giữ lại trạng thái gần thời điểm OOME. Dump thủ công trước khi lỗi có thể hỗ trợ so sánh giữa các thời điểm. Cả hai có giá trị khác nhau; ghi timestamp, PID, build, JDK và lý do thu thập trong manifest.

## 11. Phân tích heap dump bằng Eclipse MAT

Một quy trình phân tích cơ bản:

1. Mở HPROF trong Eclipse Memory Analyzer (MAT).
2. Xem overview và histogram để tìm class chiếm nhiều object/shallow size.
3. Xem dominator tree để xác định object giữ phần lớn retained heap.
4. Mở paths to GC roots để tìm đường tham chiếu khiến object còn sống.
5. Kiểm tra owner và lifecycle của object.
6. So sánh dump ở các thời điểm khác nhau nếu có.
7. Gắn object graph với code path và nghiệp vụ.

### 11.1. Shallow size và retained heap

Shallow size là kích thước bản thân object. Retained heap là lượng heap có thể được giải phóng nếu object đó cùng các object chỉ reachable thông qua nó không còn được giữ.

Một Map có shallow size nhỏ nhưng retained heap rất lớn vì nó giữ hàng trăm nghìn entry và object phía sau. Do đó, chỉ sắp xếp histogram theo shallow size có thể bỏ sót dominator quan trọng.

### 11.2. GC roots

Các root phổ biến:
- Static fields của class đang được load.
- Local reference trong stack của thread đang sống.
- JNI global references.
- Active thread và thread context.
- Một số internal JVM references hoặc system class loader.

Đường từ GC root tới object giải thích vì sao collector chưa thể thu hồi nó. Cần xác định reference nào là hợp lệ theo nghiệp vụ và reference nào lẽ ra phải được xóa.

### 11.3. Đọc đường tham chiếu

Ví dụ:

~~~text
GC Root
  -> ApplicationClass.cache
  -> ConcurrentHashMap
  -> CacheEntry
  -> UserSession
  -> LargePayload
~~~

Nếu session đã hết hạn nhưng vẫn nằm trong cache không có eviction, đường tham chiếu cho thấy owner giữ dữ liệu. Sửa đúng lifecycle/eviction thay vì tăng heap ngay lập tức.

## 12. Các mẫu memory leak thường gặp

### 12.1. Static collection không giới hạn

Một static Map/List lưu mọi request hoặc session sẽ giữ object suốt vòng đời class loader. Cần giới hạn size, TTL, eviction và quan sát hit/miss/entry count.

### 12.2. Cache không có eviction

Cache có thể tăng theo cardinality của key. Đặt maximum size/weight, TTL, admission policy và metric. TTL đơn thuần không đủ nếu cleanup không chạy hoặc entry vẫn được giữ bởi reference khác.

### 12.3. Listener/callback không unregister

Đối tượng đăng ký listener vào singleton/event bus nhưng không hủy đăng ký khi lifecycle kết thúc. Registry giữ listener, listener lại giữ toàn bộ object graph của component.

Thiết kế close/unregister rõ ràng và test nhiều lần tạo/hủy component.

### 12.4. ThreadLocal không được dọn

Thread pool tái sử dụng worker. ThreadLocal value có thể sống lâu hơn request và giữ object lớn.

Nếu lifecycle yêu cầu, gọi remove trong finally:

~~~java
try {
    context.set(requestContext);
    handleRequest();
} finally {
    context.remove();
}
~~~

Không chỉ set giá trị null nếu mục tiêu là loại bỏ entry ThreadLocal khỏi thread map; dùng remove khi phù hợp.

### 12.5. Queue, Future và task không giới hạn

Executor queue, pending CompletableFuture, retry queue hoặc message buffer có thể giữ payload lớn. Đặt queue capacity, backpressure, timeout, cancellation và policy khi quá tải.

Một queue tăng không nhất thiết là leak nếu consumer đang chậm; nhưng nếu không có giới hạn, nó có thể dẫn đến heap OOME.

### 12.6. Class loader retention

Plugin, application redeploy hoặc hot reload có thể tạo class loader mới nhưng class loader cũ vẫn reachable qua ThreadLocal, static registry, thread, JDBC driver hoặc MBean. Class metadata và object thuộc class loader cũ không thể được thu hồi.

Kiểm tra class loader count, loaded/unloaded classes và đường GC root. Đóng resource và unregister thread/driver/MBean khi undeploy.

### 12.7. JNI global reference

Native code có thể giữ JNI global reference lâu hơn cần thiết. Object Java tiếp tục reachable dù application không còn dùng. Kiểm tra native lifecycle và DeleteGlobalRef tương ứng.

## 13. JFR để phân biệt allocation churn và retention

JFR có thể cung cấp:
- Allocation samples và stack nơi object được tạo.
- Thread/CPU activity.
- GC events và heap summary.
- Old object sampling nếu JDK/event configuration hỗ trợ.
- Exception và application-defined events.

Ví dụ recording:

~~~bash
jcmd <pid> JFR.start name=heap-investigation settings=profile duration=120s filename=/secure/jfr/heap-investigation.jfr
jfr summary /secure/jfr/heap-investigation.jfr
~~~

Allocation profile trả lời “object được tạo ở đâu và với tần suất nào”. Heap dump/dominator tree trả lời “object nào còn được giữ và ai giữ nó”. Hai câu hỏi khác nhau nên thường cần kết hợp.

Event coverage, threshold và overhead phụ thuộc JDK/settings. Kiểm tra event list và recording configuration; không giả định mọi JDK đều bật old-object events trong profile mặc định.

## 14. Đo live-set growth qua nhiều chu kỳ

Để kiểm chứng leak, dùng workload có thể lặp lại:

1. Khởi động baseline và candidate trong process riêng.
2. Warmup theo cùng protocol.
3. Chạy cùng request mix, payload và offered load.
4. Drain queue và chờ quiescence.
5. Ghi after-GC occupancy, histogram hoặc snapshot phù hợp.
6. Lặp lại ít nhất vài chu kỳ với cùng thời lượng.
7. So sánh growth slope và retained object qua từng chu kỳ.

Ví dụ bảng:

| Chu kỳ | After-GC live set | Queue depth sau drain | Cache entries |
|---|---:|---:|---:|
| 1 | 420 MiB | 0 | 18.000 |
| 2 | 435 MiB | 0 | 24.000 |
| 3 | 451 MiB | 0 | 30.000 |
| 4 | 468 MiB | 0 | 36.000 |

Bảng giả định cho thấy live set và cache entries cùng tăng sau mỗi chu kỳ. Đây là dấu hiệu cần điều tra, chưa tự chứng minh cache là root cause; cần heap dump và GC-root path.

### 14.1. Tính growth slope

Nếu L_n là after-GC live set sau chu kỳ n:

~~~text
growth slope = (L_n - L_1) / (n - 1)
growth per request = retained growth / completed requests
~~~

Dùng cùng đơn vị, cùng workload và cùng cách đo. Nếu baseline có warmup growth, tách phần warmup khỏi measurement cycles.

### 14.2. Nhận diện plateau

Cache có giới hạn có thể tăng trong vài chu kỳ rồi đạt plateau. Leak không giới hạn thường tiếp tục tăng khi số request hoặc số chu kỳ tăng.

Một slope nhỏ không tự động là leak; xem measurement noise, class loading, JIT, cache warmup và collector behavior. Dùng nhiều lần chạy và so sánh xu hướng thay vì một con số đơn lẻ.

## 15. Heap sizing và container headroom

### 15.1. Xmx không phải toàn bộ memory process

Process memory còn gồm:
- Java heap.
- Metaspace và compressed class space.
- Code cache.
- Thread stacks.
- Direct/mapped buffers.
- Native libraries và allocator.
- JVM internal/native structures.
- Memory mapping, shared library và các phần OS tính vào container.

Nếu container memory limit là 2 GiB, đặt Xmx=2 GiB sẽ không để lại chỗ cho các vùng khác. Process có thể bị OOM-kill dù heap chưa chạm Xmx.

### 15.2. Lập ngân sách

Một mô hình khái quát:

~~~text
container memory budget
  >= max heap
   + metaspace/code cache
   + thread stacks
   + direct/native buffers
   + JVM/native library overhead
   + safety headroom
~~~

Đo RSS/PSS, cgroup memory.current và memory.events trong workload thật. Không dùng một tỷ lệ Xmx cố định cho mọi ứng dụng; phụ thuộc thread count, direct buffer, native agent, collector và workload.

### 15.3. Khi nào tăng Xmx?

Tăng heap chỉ hợp lý khi:
- Live set hợp lệ và ổn định.
- Không có đường retention ngoài dự kiến.
- Container/host còn đủ memory headroom.
- GC pause và latency vẫn trong SLO.
- Capacity planning chứng minh heap lớn hơn cần thiết cho workload.

Nếu live set tăng liên tục do leak, tăng Xmx chỉ trì hoãn OOME và làm sự cố xảy ra muộn hơn.

## 16. Phân biệt heap OOME với data leak và bảo vệ dump

Data leak là việc dữ liệu nhạy cảm được truy cập hoặc tiết lộ ngoài phạm vi cho phép. Heap dump có thể chứa password, token, cookie, private key, PII và payload. Core dump còn có thể chứa native buffers và process secrets.

Khi điều tra:
- Lưu dump trong storage mã hóa và giới hạn quyền.
- Ghi incident ID, timestamp, build, JDK, PID và checksum.
- Không đính kèm HPROF vào ticket công khai hoặc gửi tới dịch vụ ngoài chưa được phê duyệt.
- Cấp quyền truy cập theo incident và thời hạn.
- Xoay vòng secret nếu có khả năng credential xuất hiện trong dump đã bị lộ.
- Xóa cả bản sao, backup hoặc object version theo retention policy.

Phân biệt:
- Heap OOME là lỗi availability/resource.
- Memory leak là nguyên nhân retention có thể dẫn tới OOME.
- Data leak là sự cố confidentiality.
- Dump có thể là bằng chứng điều tra memory leak nhưng đồng thời là nguồn gây data leak nếu xử lý sai.

## 17. Ví dụ điều tra heap OOME do cache tăng không giới hạn

Một API bắt đầu ném Java heap space sau vài giờ. GC log cho thấy Full GC thu hồi rất ít heap. Histogram có nhiều CacheEntry và UserSession.

Quy trình:
1. Xác minh OOME là Java heap space, không phải container OOM-kill.
2. Ghi Xmx, container limit, RSS/PSS và GC log.
3. Lấy heap dump trong storage bảo vệ.
4. Dùng MAT xem dominator tree.
5. Phát hiện ApplicationCache giữ nhiều CacheEntry qua static ConcurrentHashMap.
6. Mở paths to GC roots và xác nhận static field là owner.
7. Kiểm tra TTL/eviction; phát hiện entry không bao giờ bị xóa.
8. Sửa cache với maximum size/weight và eviction policy.
9. Chạy cùng workload nhiều chu kỳ.
10. Xác nhận after-GC live set đạt plateau và cache entry count không tăng vô hạn.

Không kết luận cache là root cause chỉ từ histogram. Đường GC root và reproduction mới xác nhận ownership.

## 18. Các sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm tốt hơn |
|---|---|---|
| Mọi Java heap space đều là memory leak | Có thể heap nhỏ, burst hoặc live set hợp lệ | Đo after-GC và phân tích retained heap |
| Chỉ nhìn used heap trước GC | Allocation churn làm số đo dao động | So sánh after-GC theo cùng phase |
| Tăng Xmx ngay | Có thể che leak và vượt container limit | Xác định live set và memory budget |
| Chỉ xem histogram | Không cho biết ai giữ object | Dùng dominator tree và paths to GC roots |
| Coi RSS không giảm là leak | Allocator/collector có thể giữ memory để tái sử dụng | Xem object reachability và plateau |
| Gọi System.gc() để xác nhận leak | GC không bảo đảm thu hồi mọi object hoặc trả memory cho OS | Dùng dump, GC evidence và repeated cycles |
| Tắt GC overhead limit | Có thể kéo dài tình trạng thrashing | Sửa retention/allocation hoặc sizing |
| Bỏ qua container OOM-kill | JVM có thể chưa kịp ném OOME | Kiểm tra cgroup memory.events và exit status |
| Lấy dump liên tục | Tạo pause/I/O và đầy disk | Có kế hoạch capture và dung lượng |
| Chia sẻ HPROF không kiểm soát | Dump có thể chứa credential/PII | Mã hóa, least privilege và retention |
| Sửa cache rồi chỉ chạy smoke test | Không phát hiện leak tích lũy | Chạy repeated-cycle/soak test |

## 19. Mẫu báo cáo điều tra OOME

~~~text
Incident ID:
Service / build / image digest:
JDK vendor/version/build:
OS / container / CPU and memory limits:
JVM flags / Xms / Xmx / collector:

Failure:
  Exact OOME message:
  Timestamp / timezone:
  Exit status / restart count:
  Java OOME or OS/container OOM-kill:

Workload:
  Request mix / payload:
  Offered load / achieved throughput:
  Warmup / measurement duration:
  Repeated cycle count:

Heap and GC:
  Used / committed / max:
  After-GC live set per cycle:
  GC frequency / pause / Full GC:
  Allocation rate:
  GC log artifact:

Heap analysis:
  Histogram top classes:
  Dominator:
  Retained heap:
  GC root path:
  Suspected owner/lifecycle:
  Heap dump path / checksum:

Other resources:
  RSS/PSS:
  Metaspace / code cache:
  Direct buffer:
  Thread count / stack:
  Cgroup memory.events:

Hypothesis:
Evidence supporting:
Evidence against:
Fix:
Acceptance thresholds:
Candidate repeated-cycle results:
Data sensitivity / artifact access:
Decision: CONFIRMED / REJECTED / INCONCLUSIVE
Rollback / next action:
~~~

Ghi rõ đâu là quan sát, đâu là giả thuyết và đâu là kết luận. Không đưa secret hoặc dữ liệu cá nhân từ dump vào báo cáo.

## 20. Checklist xử lý heap OOME và xác minh leak

- [ ] Ghi nguyên văn OOME message và timestamp.
- [ ] Phân biệt Java heap OOME với Metaspace/direct/native/thread OOME.
- [ ] Kiểm tra process có bị container/OS OOM-kill không.
- [ ] Ghi Xms/Xmx, collector và container memory limit.
- [ ] Thu thập GC log và xu hướng after-GC occupancy.
- [ ] Ghi allocation rate, throughput, p95/p99 và error rate.
- [ ] Kiểm tra heap/native/thread/direct buffer headroom.
- [ ] Lấy histogram có cân nhắc impact.
- [ ] Tạo heap dump khi cần và bảo vệ artifact.
- [ ] Phân tích dominator tree, retained heap và paths to GC roots.
- [ ] Xác định owner/lifecycle của object đáng ngờ.
- [ ] Chạy workload lặp lại với drain/quiescence nhất quán.
- [ ] Tính growth slope và kiểm tra plateau.
- [ ] Sửa nguyên nhân retention hoặc sizing đã được chứng minh.
- [ ] Chạy lại cùng workload và kiểm tra không chuyển bottleneck.
- [ ] Bảo vệ, audit và xóa artifact theo retention policy.

## 21. Ghi nhớ

Heap OOME là dấu hiệu JVM không thể đáp ứng allocation trong Java heap; nó không tự chứng minh memory leak. Memory leak là object không còn cần thiết nhưng vẫn reachable từ GC roots. Data leak là dữ liệu bị tiết lộ ngoài quyền cho phép, một loại sự cố bảo mật khác.

Phân biệt các trường hợp bằng GC log, after-GC live set, allocation rate, histogram, heap dump, dominator tree và paths to GC roots. Histogram cho biết class nào chiếm nhiều object; dominator và GC-root path cho biết ai giữ chúng. JFR allocation samples chỉ ra nơi object được tạo, còn heap dump cho thấy object nào vẫn còn sống.

Đo qua nhiều chu kỳ workload tương đương, có warmup, drain và quiescence. Leak thường có retained/live-set growth tiếp tục tăng; cache warm-up có thể đạt plateau; allocation churn có thể cao nhưng live set ổn định. Tính growth slope và bytes/request để so sánh baseline/candidate.

Đặt Xmx trong container memory budget có chỗ cho Metaspace, code cache, thread stack, direct/native memory và safety headroom. Chỉ tăng heap khi live set hợp lệ, ổn định và capacity cho phép. Heap dump phải được bảo vệ như dữ liệu nhạy cảm. Chỉ xác nhận bản sửa khi repeated-cycle test cho thấy live set đạt plateau và latency, throughput, error rate cùng resource budgets vẫn đạt tiêu chí.
