# Heap dump và phân tích đối tượng giữ bộ nhớ

Một ứng dụng chạy trên Apache Tomcat có thể tăng mức sử dụng bộ nhớ qua nhiều giờ hoặc nhiều lần redeploy. Đôi khi nguyên nhân là cache đang làm đúng nhiệm vụ; đôi khi là một `Map` giữ quá nhiều phần tử, `HttpSession` chứa object lớn, một scheduled thread còn sống sau khi webapp dừng, hoặc classloader cũ của WAR vẫn được tham chiếu từ một thành phần có vòng đời dài hơn. Tăng `-Xmx` có thể trì hoãn lỗi nhưng không giúp hiểu **đối tượng nào đang chiếm bộ nhớ và vì sao garbage collector chưa thu hồi được nó**.

**Heap dump** là ảnh chụp trạng thái object graph của Java heap tại một thời điểm. Phân tích heap dump giúp trả lời ba câu hỏi: (1) loại object nào chiếm nhiều bộ nhớ, (2) ai đang giữ reference khiến chúng còn reachable, và (3) mức tăng có phải leak sau nhiều chu kỳ hoạt động/redeploy hay chỉ là dữ liệu hợp lệ đang sống.

Bài thuộc chương **Bộ nhớ và JVM** trong module học kiến trúc và vận hành Apache Tomcat cho ứng dụng web Java. Nội dung tập trung vào JDK 17/21 và Tomcat 10.1 trong bối cảnh production: phân biệt heap với native memory, lấy dump có kiểm soát bằng `jcmd` hoặc khi `OutOfMemoryError`, dùng Eclipse Memory Analyzer (MAT) đọc histogram, retained size, dominator tree và Paths to GC Roots, nhận diện leak điển hình của Servlet/Session/classloader, bảo vệ dữ liệu trong dump, sửa lỗi rồi kiểm chứng qua nhiều chu kỳ reload/redeploy.

> **Nguyên tắc:** Không kết luận leak chỉ vì heap tăng hoặc thấy một object lớn. Cần chứng minh có **reference còn sống không cần thiết**, biết **GC root/owner** giữ nó, xác định vì sao lifecycle đúng đã không giải phóng và kiểm chứng sau bản sửa. Heap dump chứa dữ liệu nhạy cảm; việc lấy, sao chép và lưu trữ phải được coi như xử lý dữ liệu production.

## 1. Heap dump nằm ở đâu trong bức tranh bộ nhớ JVM?

Một tiến trình Tomcat dùng nhiều loại bộ nhớ:

| Khu vực | Chứa gì | Heap dump HPROF thể hiện trực tiếp? |
|---|---|---|
| **Java heap** | Object instances, arrays và phần dữ liệu Java | **Có**, theo snapshot |
| **Metaspace** | Metadata class được JVM nạp | **Không phải toàn bộ dung lượng Metaspace**; heap có thể cho thấy đối tượng/classloader liên quan |
| **Thread stacks** | Stack native và frame thực thi | **Không đo tổng stack bytes**; một số root/reference liên quan thread có thể xuất hiện |
| **Direct/native buffers** | Native memory của direct `ByteBuffer` | Heap có thể thấy wrapper/owner, nhưng **không chứa toàn bộ native payload** |
| **JIT code cache** | Native code được biên dịch | Không |
| **JNI/native libraries** | Allocations ngoài Java heap | Không |
| **Mapped file/kernel socket buffers** | OS mappings và buffers | Không |
| **Process RSS** | Các trang resident của nhiều vùng cộng lại | Không thể suy chính xác từ heap dump |

Ví dụ, nếu dashboard báo container RSS = 3 GiB nhưng heap used sau GC chỉ 1 GiB, không thể khẳng định “2 GiB còn lại do Java object bị leak”. Cần kiểm tra Metaspace, thread stacks, direct buffer, code cache, native allocations, memory mapping và cơ chế accounting của môi trường.

### 1.1. Đường đi chẩn đoán

~~~mermaid
flowchart TD
    A["Memory tăng hoặc OOM"] --> B{"Tăng ở đâu?"}
    B -->|Heap used sau GC tăng| C["Heap histogram / dump / MAT"]
    B -->|Metaspace/classes tăng| D["Classloader, class unloading, NMT"]
    B -->|RSS tăng, heap ổn| E["Native memory, direct buffers, threads, NMT"]
    B -->|Chỉ một spike khi tải tăng| F["Kiểm tra cache, traffic, GC và allocation rate"]
    C --> G["Dominators + Path to GC Roots"]
    G --> H["Xác định owner/lifecycle giữ object"]
    H --> I["Sửa và đo lại nhiều chu kỳ"]
~~~

Heap dump là một công cụ mạnh, **không phải câu trả lời cho mọi loại memory pressure**.

## 2. Phân biệt memory leak, giữ bộ nhớ hợp lệ và spike tạm thời

Java memory leak không nhất thiết là không thể gọi `free()`; thường là **object đáng lẽ phải hết vòng đời nhưng vẫn reachable từ GC Roots**, khiến garbage collector chưa thể thu hồi.

Các tình huống:

- **Leak:** Một static registry trong classloader chung giữ instance của Servlet từ Context cũ sau redeploy.
- **Leak:** Executor thread do WAR tạo không dừng, vẫn giữ Runnable và WebappClassLoader cũ.
- **Leak:** `ThreadLocal` trên worker sống dài giữ value chứa request context/session cũ.
- **Retention hợp lệ:** Cache có giới hạn đang đầy và vẫn được ứng dụng sử dụng.
- **Retention hợp lệ:** Một số session còn hoạt động theo thời gian sống được cấu hình.
- **Tăng tạm thời:** Ở traffic peak, nhiều request in-flight tạo object; sau khi hết tải và GC, mức sử dụng có thể quay về baseline.
- **Allocation pressure:** Object được tạo/chết rất nhanh; throughput GC cao nhưng không có retention tăng dài hạn.

### 2.1. Đọc “răng cưa” của heap

~~~text
Heap used
  ^
  |         /|         /|         /|
  |        / |        / |        / |
  |    /| /  |   /|  /  |   /|  /  |
  |___/ |/   |__/ |_/   |__/ |_/   |____> time
        GC         GC         GC
~~~

GC sawtooth là hiện tượng bình thường. Điều đáng quan sát là **đường baseline sau GC** qua các khoảng workload tương đương.

~~~text
Nếu baseline sau GC:
  t0 = 450 MiB
  t1 = 480 MiB
  t2 = 470 MiB
  t3 = 460 MiB
=> dao động, chưa đủ bằng chứng leak.

Nếu qua 10 redeploy, mỗi lần baseline tăng ~80 MiB
và classloader phiên bản cũ vẫn còn reachable:
=> nghi ngờ retention theo lifecycle, cần heap graph chứng minh.
~~~

Không vội kết luận dựa vào một screenshot heap usage lúc chưa biết thời điểm GC, startup/warm-up hay số session.

## 3. Từ triệu chứng đến giả thuyết

| Triệu chứng | Nhóm nguyên nhân có thể | Công cụ ưu tiên |
|---|---|---|
| `java.lang.OutOfMemoryError: Java heap space` | Java heap quá tải, object graph lớn, leak hoặc sizing | Heap metrics, histogram, heap dump/MAT |
| `GC overhead limit exceeded` | GC tốn quá nhiều thời gian, không thu hồi đủ | GC log, heap histogram/dump, allocation profiling |
| `OutOfMemoryError: Metaspace` | Nhiều class/classloader, configuration hoặc classloader retention | Class loading metrics, heap dump để tìm loaders, NMT |
| `OutOfMemoryError: Direct buffer memory` | Direct buffer và native resource | Buffer pool metrics, NMT, ownership của wrapper |
| Container OOMKilled không có Java OOME | RSS vượt cgroup limit, JVM không kịp tự dump | Container events, RSS, NMT, memory flags |
| Sau mỗi redeploy Metaspace tăng | Old WebappClassLoader còn reachable hoặc class unloading chậm | Tomcat lifecycle logs, MAT, classloader stats |
| Memory tăng theo request count | Session/cache/collection tăng không giới hạn | Histogram delta, dominator tree, metrics |
| RSS tăng còn heap sau GC ổn | Native/thread/direct/mmap | NMT, process/thread/OS metrics |

**Không đánh đồng loại OOME với nguyên nhân gốc.** Một `Java heap space` có thể do burst hợp lệ nhưng `-Xmx` quá thấp; `Metaspace` có thể do plugin classes tăng hợp lệ; cần chứng minh retention vượt kỳ vọng.

### 3.1. Mốc thời gian quan trọng

Ghi ngay:

- Thời điểm bắt đầu tăng memory và thay đổi phiên bản ứng dụng.
- Traffic/RPS, active sessions, request concurrency, queue depth.
- JVM heap committed/used sau GC và GC pause/frequency.
- Số class loaded/unloaded, Metaspace used/committed.
- Số Tomcat Context versions, thời điểm reload/redeploy.
- DB pool, thread count, executors, scheduled jobs.
- Container limits và cơ chế rollout (nhiều pod tạm thời).
- Các event 5xx/timeout/GC/OOM tương ứng.

Thiếu các dấu mốc này, heap dump có thể cho thấy object rất lớn nhưng không giải thích vì sao nó tồn tại.

## 4. Heap dump HPROF chứa gì và không chứa gì?

Một heap dump thông dụng từ HotSpot là file dạng HPROF, thường có đuôi `.hprof`. Nó mô tả object, class, arrays, reference và một số thông tin về GC roots tại thời điểm chụp.

Có thể dùng để:

- Đếm số instances theo class/package.
- Xem **shallow heap** của từng object.
- Xem **retained heap** và dominator hierarchy.
- Tìm reference chain từ GC root tới object.
- Xem Java `String`, collections, `byte[]`, `char[]` và field values (khi có đủ dữ liệu).
- Tìm old WebappClassLoader còn sống.
- So sánh object count/bytes giữa hai snapshots, có điều kiện.

Không nên dùng nó để:

- Đo toàn bộ RSS hoặc native memory chính xác.
- Xác định **thứ tự thời gian cấp phát** nếu không có dữ liệu bổ sung.
- Chứng minh object là leak chỉ vì shallow size lớn.
- Khẳng định một Java thread đã thực thi code nào trong cả giờ trước.
- Kết luận DB/socket đang ở trạng thái nào nếu chỉ nhìn wrapper Java.
- Thay thế GC logs, JFR, thread dump, OS metrics.

### 4.1. Chụp dump có thể tác động ứng dụng

Tạo heap dump có thể gây **stop-the-world pause**, tốn CPU, I/O, disk và có thể kích hoạt GC tùy tùy chọn/JDK. Dump của một heap lớn có thể làm request timeout và đầy filesystem.

Không chụp nhiều dump liên tiếp trên tất cả production nodes mà chưa có approval và capacity plan. Ưu tiên canary/staging hoặc một node được drain khi có thể.

## 5. Chuẩn bị an toàn trước khi lấy heap dump

Checklist tiền thao tác:

1. Xác định lý do cụ thể: “Sau mỗi redeploy `/orders`, baseline heap và Metaspace tăng; nghi old classloader.”
2. Chọn **một instance** và thời điểm lấy mẫu phù hợp.
3. Lấy approval theo quy trình vận hành/incident.
4. Kiểm tra PID của đúng JVM Tomcat, tránh lẫn nhiều Java processes.
5. Kiểm tra JDK tools (`jcmd`), quyền attach và khả năng tương thích.
6. Đảm bảo thư mục đích đủ trống cho một file có thể gần bằng hoặc lớn hơn dung lượng heap thực tế; có thêm margin.
7. Đảm bảo dump directory không public qua webapp, reverse proxy, object storage URL hoặc backup không kiểm soát.
8. Đặt file permission và owner phù hợp, có encryption/transfer plan.
9. Kiểm tra giới hạn cgroup/ephemeral storage/container overlay.
10. Đặt tiêu chí dừng nếu latency/CPU/disk bị ảnh hưởng mạnh.
11. Chụp mốc metrics và request rate để diễn giải snapshot.
12. Thống nhất thời hạn xóa và người được mở dump.

### 5.1. Đừng lấy dump vào thư mục webapps

Không dùng:

~~~text
$CATALINA_BASE/webapps/heap.hprof
$CATALINA_BASE/webapps/ROOT/heap.hprof
/public/downloads/tomcat-heap.hprof
~~~

Nếu web server vô tình phục vụ file này, kẻ khác có thể tải dữ liệu đang nằm trong bộ nhớ JVM. Chỉ dùng đường dẫn bảo vệ ở ngoài webroot.

### 5.2. Dung lượng file không tương đương -Xmx

`-Xmx` đặt heap tối đa, không nhất thiết heap đã sử dụng tại thời điểm chụp. HPROF size phụ thuộc object graph, mode dump và format/implementation. Không dùng một tỷ lệ cố định “heap dump luôn bằng Xmx” để lập disk budget.

## 6. Xác định PID Tomcat

Trên Linux host/container được quyền quản trị, có thể dùng:

~~~bash
# Liệt kê Java processes của cùng môi trường JDK.
jcmd -l

# Hoặc kiểm tra process/service do hệ thống quản lý.
ps -ef | grep '[o]rg.apache.catalina.startup.Bootstrap'
~~~

Ví dụ:

~~~text
21874 org.apache.catalina.startup.Bootstrap start
~~~

PID phải được xác nhận bằng service/container identity, command line, release metadata hoặc process namespace; đừng chọn PID đầu tiên chỉ vì tên có “java”.

### 6.1. Quyền cần thiết

`jcmd` dùng Attach mechanism. Thường phải chạy với user phù hợp với tiến trình đích và JDK/runtime cho phép attach. Nếu container runtime chỉ có JRE/image tối giản không chứa `jcmd`, cần dùng phương án chuẩn đoán được phê duyệt (ví dụ debug image/phụ trợ phù hợp cùng PID namespace), không tự ý bật remote JMX public.

Một số cấu hình hoặc môi trường bảo mật hạn chế attach. Nếu bị từ chối, ghi blocker và chuyển sang phương án có approval, không chạy JVM bằng root chỉ để chụp dump.

## 7. Lấy dump bằng jcmd

Lệnh cơ bản trên HotSpot JDK:

~~~bash
# Lấy đúng PID đã xác minh.
PID=21874

# Thư mục phải tồn tại, chỉ operator được quyền đọc.
OUT="/secure-diagnostics/tomcat-$(date -u +%Y%m%dT%H%M%SZ).hprof"

jcmd "$PID" GC.heap_dump "$OUT"
~~~

Lệnh tạo file có thông tin đầy đủ về object. Trên các JDK phổ biến, `GC.heap_dump` theo mặc định có thể yêu cầu full GC trước khi dump; phải dự phòng pause và hiểu việc collector lựa chọn giữ object nào.

### 7.1. Tùy chọn -all

Một số bản HotSpot hỗ trợ:

~~~bash
jcmd "$PID" GC.heap_dump -all /secure-diagnostics/tomcat-all.hprof
~~~

`-all` bao gồm cả object chưa reachable đang chờ thu gom và thường không yêu cầu full GC trước dump. **Đừng dùng `-all` để so sánh retention của live objects nếu không phân biệt được unreachable garbage.**

Xác minh options đúng JDK đang chạy:

~~~bash
jcmd "$PID" help GC.heap_dump
~~~

Các option như nén hoặc parallel dump có thể khác phiên bản JDK. Không sao chép option của JDK mới sang runtime cũ nếu chưa kiểm tra `help`.

### 7.2. Lưu tên file và metadata

Ví dụ record:

~~~text
incident_id: INC-2401
service: orders-api
tomcat_context: /orders
version: 2.4.0
jdk: 17
node: tomcat-prod-02
capture_time_utc: 2026-11-28T15:00:00Z
heap_used_before/after_gc: measured values
in_flight_requests: measured value
file: /secure-diagnostics/tomcat-....hprof
retention_until: YYYY-MM-DD
owner: on-call SRE
~~~

Tất cả giá trị là ví dụ. Không đưa password, token, dump raw hoặc URL download công khai vào ticket.

### 7.3. Dump không xuất hiện hoặc bị lỗi

Kiểm tra:

- Attach permission và PID.
- Đường dẫn ghi có tồn tại và đủ chỗ.
- Disk quota/inode/ephemeral storage.
- JVM đang stop, bị kill hay không phản hồi.
- Container filesystem namespace (file có thể nằm bên trong container, không phải host).
- Log lỗi của `jcmd`.
- JVM vendor/version có hỗ trợ command đó không.

Nếu lệnh báo thành công, vẫn phải kiểm tra file hoàn chỉnh và có thể mở bằng parser thích hợp trước khi xóa bằng chứng khác.

## 8. Heap dump khi OutOfMemoryError

Có thể cấu hình JVM từ lúc startup:

~~~bash
# Ví dụ tham số JVM; thư mục dump phải đã được chuẩn bị.
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure-diagnostics
~~~

Đặt trong JVM options của Tomcat theo cơ chế quản lý môi trường (systemd, container image/startup scripts), không ghi trực tiếp vào một file không thuộc quyền thay đổi của bài này.

### 8.1. Lưu ý

- OOME xảy ra khi hệ thống đã thiếu tài nguyên; dump có thể thất bại do disk/OS/VM hoặc process bị kill.
- Container bị OOMKilled bởi cgroup **không nhất thiết ném `java.lang.OutOfMemoryError`** bên trong JVM; flag không bảo đảm có dump.
- Một số loại OOME ngoài heap cần NMT/metaspace/direct buffer diagnosis; HPROF có thể không cho toàn bộ câu trả lời.
- Dump tự động có thể chứa dữ liệu khách hàng, token, password và session tại thời điểm crash.
- File path phải có quota/retention, không tràn sang volume chứa WAR hoặc dữ liệu hệ thống.
- Sau khi OOME, application có thể ở trạng thái không an toàn để tiếp tục nhận traffic; vận hành cần quy trình restart/recover riêng.

### 8.2. Không chờ crash nếu đã có bằng chứng tăng đều

Nếu heap after-GC tăng qua nhiều lần deploy và còn đủ headroom, cân nhắc dump có kiểm soát trước OOME. Một dump gần crash giúp thấy lượng object lớn, nhưng sự kiện có thể làm hệ thống quá tải và dump không thành công.

## 9. Công cụ nhẹ hơn trước khi lấy full dump

Trước khi tạo file lớn, có thể dùng:

~~~bash
jcmd "$PID" GC.heap_info

# Histogram: liệt kê số instance và shallow bytes theo class.
# Lệnh vẫn có thể gây pause; không chạy dày đặc.
jcmd "$PID" GC.class_histogram
~~~

Một số JVM/JDK có tùy chọn `-all` để bao gồm object không reachable:

~~~bash
jcmd "$PID" GC.class_histogram -all
~~~

Luôn đối chiếu `jcmd "$PID" help GC.class_histogram` với runtime.

Histogram ví dụ:

~~~text
num    #instances       #bytes  class name
  1      2500000     80000000  [B
  2       600000     19200000  java.lang.String
  3       400000     12800000  java.util.HashMap$Node
  4         1200      9200000  com.example.orders.CachedReport
~~~

Số liệu hoàn toàn minh họa. Class `[B` là `byte[]`, không tự nói chúng dùng cho response buffer, JWT hay file cache. Cần xem **reference owner** bằng heap dump để biết.

### 9.1. Histogram không chỉ ra GC root

Một triệu `String` có thể thuộc cache hợp lệ, request tạm thời hoặc leak. Histogram cho **what**, không cho **why retained**.

### 9.2. Khi nào dùng JFR?

Java Flight Recorder (JFR) hữu ích cho:

- Allocation rate và allocation hotspots.
- GC pauses/heap pressure.
- Thread scheduling, I/O và stack traces.
- Theo dõi triệu chứng qua thời gian.

Heap dump cho object graph tại **một thời điểm**; JFR cho một phần diễn biến theo thời gian. Hai công cụ bổ sung nhau, không dùng một công cụ thay cho tất cả.

## 10. Mở HPROF trong Eclipse Memory Analyzer (MAT)

Eclipse MAT là công cụ phân tích heap dump phổ biến. Quy trình:

1. Chuyển dump từ node production qua kênh mã hóa vào môi trường phân tích được quyền truy cập.
2. Bảo vệ quyền file và đảm bảo máy phân tích đủ RAM/disk.
3. Mở file `.hprof` bằng MAT phiên bản tương thích với định dạng dump.
4. Chờ parsing/indexing; dump vài GB có thể cần thêm disk và heap cho MAT.
5. Bắt đầu với Overview, Histogram và Leak Suspects Report.
6. Chuyển sang Dominator Tree để tìm object giữ phần lớn heap.
7. Dùng Path to GC Roots để tìm reference chain cụ thể.
8. Đối chiếu với lifecycle Context, load profile và các dump khác.
9. Ghi kết luận bằng reference path đã redact, không xuất đầy đủ object fields nhạy cảm.

### 10.1. MAT có thể cần nhiều RAM

Phân tích một heap dump lớn có thể tiêu thụ RAM đáng kể hơn kích thước file dump, phụ thuộc số object, reference, index và report. Không mở tùy tiện dump lớn trên laptop có 8 GiB RAM rồi kết luận file hỏng khi MAT hết bộ nhớ.

Cần xác định `-Xmx` cho MAT riêng trên workstation phân tích, không thay `-Xmx` của Tomcat để giải quyết vấn đề tool phân tích.

### 10.2. Không chạy MAT trên production node nếu không cần

Parsing dump có thể sử dụng nhiều CPU/RAM/I/O; tốt hơn tải file qua kênh bảo mật tới máy phân tích riêng. Tránh cạnh tranh tài nguyên với Tomcat đang phục vụ request.

## 11. Shallow heap và retained heap

Đây là hai khái niệm cơ bản nhất khi đọc MAT.

- **Shallow heap:** số byte cho chính object đó, chưa cộng những object mà nó tham chiếu.
- **Retained heap:** dung lượng Java heap có thể được thu hồi **nếu object đó không còn reachable** và những object bị nó giữ độc quyền cũng trở nên unreachable, theo mô hình graph của analyzer.

Ví dụ:

~~~text
CacheManager object
  shallow = 64 bytes

CacheManager
  -> HashMap
      -> 100.000 CachedReport
          -> byte[]/String payloads

Retained heap của CacheManager có thể rất lớn
nếu không có đường reference sống độc lập khác tới các payloads.
~~~

### 11.1. Bảng minh họa

| Object | Shallow | Retained | Diễn giải |
|---|---:|---:|---|
| `CacheManager` | 64 B | 380 MiB | Object nhỏ, sở hữu graph rất lớn |
| `byte[10000000]` | ~10 MiB | ~10 MiB | Mảng lớn tự chiếm gần toàn bộ |
| `HttpSession` | vài trăm byte | 6 MiB | Session giữ object nghiệp vụ |
| `WebappClassLoader` | kích thước object nhỏ | có thể hàng trăm MiB | Có thể giữ object graph/class runtime liên quan |
| `String` | vài chục byte | tùy data/các đường reference | Không suy dung lượng payload chỉ từ object header |

Tất cả số chỉ để minh họa. Shallow heap thay đổi theo compressed oops, alignment, JDK và layout. Retained size là cách **phân tích đồ thị**, không phải phép đo lượng native memory ngay lập tức trả lại OS.

### 11.2. Không cộng retained size của từng object tùy ý

Các object có thể cùng giữ hoặc chia sẻ object khác. Tổng retained heap của một tập node bất kỳ không nhất thiết bằng tổng các số individual retained size; MAT dùng dominator structure để diễn giải.

## 12. Dominator Tree: ai thực sự giữ bộ nhớ?

Trong graph các object reachable từ GC roots, một object A **dominate** object B nếu mọi đường đi hợp lệ từ root tới B đều đi qua A. Dominator Tree giúp tìm “nhánh chủ sở hữu” giữ các nhóm object lớn.

~~~mermaid
flowchart TD
    R["GC Roots"] --> S["Long-lived registry"]
    S --> M["CacheManager"]
    M --> H["HashMap"]
    H --> V["CachedReport instances"]
    V --> B["Large byte[] payloads"]
    R --> O["Other independent owner"]
    O --> X["Shared object"]
    M --> X
~~~

Trong ví dụ, `CacheManager` có thể dominate các `CachedReport` không được tham chiếu nơi khác. Nhưng `Shared object` cũng reachable qua `Other independent owner`, vì vậy không bị giữ độc quyền bởi `CacheManager`.

### 12.1. Cách đọc trong MAT

1. Mở Dominator Tree và sort theo **Retained Heap**.
2. Mở rộng các nhánh chiếm tỷ lệ lớn.
3. Tìm structure: `HashMap`, `ArrayList`, queues, object arrays, session maps, cache nodes.
4. Tìm object domain/application và classloader owner.
5. Kiểm tra GC root/reference paths.
6. Tự hỏi object có còn hợp lệ theo lifecycle và workload không.
7. Đặt giả thuyết tại code owner: không invalidate cache, không remove registry entry, không shutdown executor...

**Một object có retained size lớn không đồng nghĩa có bug.** Một in-memory index hoặc cache được bounded đúng thiết kế vẫn có thể dominate heap.

## 13. Paths to GC Roots: giải thích vì sao object chưa được thu hồi

Ví dụ một instance `com.example.orders.ReportCache` thuộc WAR cũ bị giữ bởi static registry của thư viện dùng chung:

~~~text
GC Root: static field của class nạp bởi CommonClassLoader
  -> com.company.platform.Registry.entries
  -> java.util.concurrent.ConcurrentHashMap
  -> com.example.orders.ReportCache (WAR v1)
  -> byte[] dữ liệu cache
  -> WebappClassLoader v1 vẫn có object reachable
~~~

Nếu bỏ entry trong `Registry.entries` đúng lúc Context stop, reference graph có thể được giải phóng và classloader v1 đủ điều kiện unload sau GC.

### 13.1. Loại GC root thường gặp

- Static field của class còn sống.
- Thread object và stack/local/ThreadLocal references.
- JVM/system class, JNI global reference.
- Classloader parent/shared registry.
- MBean/management registry.
- Shutdown hook hoặc listener registry sống ở JVM.
- Scheduler queue hoặc background consumer.
- Thread Context ClassLoader (TCCL).

Nội dung path thật tùy JVM và analyzer. Không phải mọi root displayed là “business owner”; cần theo path tới chỗ ứng dụng có thể sửa.

### 13.2. “Exclude weak/soft/phantom references” có ý nghĩa gì?

MAT có tùy chọn tìm Paths to GC Roots và loại trừ những reference loại yếu trong một số kiểu phân tích. Điều này giúp tìm **strong retention path** thay vì nhầm object chỉ còn bị weak reference nhắc tới là leak.

Tuy vậy:

- Weak reference không bảo đảm mọi object ngay lập tức bị thu hồi nếu GC chưa chạy.
- Soft reference có chính sách thu gom khác và không phải cache eviction strategy đáng tin cho mọi workload.
- Một object vẫn có thể có nhiều đường tham chiếu; phải xem đường mạnh còn sống.
- Không loại mọi reference type rồi khẳng định chắc chắn object đã được GC.

## 14. So sánh nhiều snapshot để phát hiện đối tượng tăng bất thường

Một snapshot đơn lẻ không cho biết object mới xuất hiện lúc nào. Để tìm tăng trưởng, thu hai hoặc ba dump ở **điều kiện tương đương**:

~~~text
T0: sau warm-up, load ổn định, trước redeploy
T1: sau 3 chu kỳ redeploy, traffic/session trở lại baseline
T2: sau thêm 3 chu kỳ redeploy, workload tương tự
~~~

### 14.1. Histogram delta

Giả sử:

| Class | T0 instances | T1 | T2 | Nhận xét |
|---|---:|---:|---:|---|
| `com.example.orders.CacheEntry` | 20.000 | 60.000 | 100.000 | Tăng theo chu kỳ, cần tìm owner |
| `java.lang.String` | 120.000 | 150.000 | 140.000 | Dao động, chưa rõ leak |
| `org.apache.catalina.loader.ParallelWebappClassLoader` | 1 | 4 | 7 | Nghi old Context vẫn còn, phải kiểm tra runtime/parallel deployment |
| `javax.sql.DataSource` implementation | 1 | 4 | 7 | Nghi các pool Context cũ chưa cleanup nếu scope đúng |
| `java.lang.Thread` | 120 | 123 | 126 | Tìm thread name, target/TCCL |

Các số giả định. Tên classloader và pool implementation khác theo Tomcat/JDK; không dựa vào class count đơn thuần để tuyên bố leak.

### 14.2. So sánh giữa các dump có bẫy

- GC mode trước dump có thể khác nhau.
- T0 chụp khi 100 users, T1 khi 10.000 users sẽ khác bản chất.
- Cache cần warm-up; chưa ấm không đại diện steady state.
- Session TTL dài hơn chu kỳ đo có thể khiến retention hợp lệ tăng tạm.
- Startup/rolling deploy có thể giữ song song phiên bản cũ hợp lệ.
- MAT comparison cho biết chênh object count/shallow heap, **không tự xác định cùng một Java object xuyên snapshots** nếu không có identity rõ.

Khi cần xác nhận, kết hợp path-to-GC-root và lifecycle logs chứ không chỉ nhìn delta histogram.

## 15. Tomcat WebappClassLoader và leak sau reload/redeploy

Tomcat tách classloader của web application khỏi các classloader cấp JVM/container. Khi Context reload/redeploy:

1. Servlet/Filter/Listener của bản cũ được stop/destroy.
2. App-created resources phải cleanup theo lifecycle.
3. Tomcat loại bỏ Context/classloader cũ khỏi đường quản lý thông thường.
4. Context/classloader mới được tạo để chạy WAR mới.
5. Nếu object bên ngoài vẫn giữ reference tới bản cũ, classloader cũ **không được thu hồi**.

### 15.1. Vì sao một reference nhỏ có thể giữ cả WAR?

~~~mermaid
flowchart TD
    G["GC Root: running Thread"] --> T["Thread contextClassLoader"]
    T --> C["Old WebappClassLoader"]
    C --> K["Class metadata / webapp graph"]
    G --> U["Runnable of WAR v1"]
    U --> Q["Application cache / queue"]
    Q --> B["Payloads and references"]
~~~

Các class của WAR có thể bị giữ bởi loader còn reachable. Việc metadata Metaspace không được unload có thể tăng qua nhiều redeploy, trong khi heap vẫn chứa object graph nhỏ hơn hoặc lớn hơn tùy app.

### 15.2. Tìm classloader cũ trong MAT

- Tìm instance của `org.apache.catalina.loader.WebappClassLoaderBase` hoặc subclass như `ParallelWebappClassLoader`.
- Xem thuộc tính/context identifier/loader hierarchy để phân biệt Context.
- Đối chiếu số Context đang active và các phiên bản parallel deployment.
- Lấy Paths to GC Roots cho loader cũ.
- Tìm Thread/TCCL, registry, `MBeanServer`, JDBC DriverManager hoặc static cache shared.
- Kiểm tra log của Tomcat khi stop/reload về ThreadLocal, thread chưa dừng và JDBC driver cleanup.

**Đếm nhiều classloaders chưa đủ chứng minh leak**: Tomcat có thể đang chạy nhiều webapp hoặc parallel deployments. Cần chỉ ra một loader thuộc Context đã stop nhưng vẫn reachable không hợp lệ.

## 16. Leak do background thread và executor

Một ứng dụng tự tạo scheduled executor để refresh cache nhưng không dừng:

~~~java
// PHẢN VÍ DỤ, CHỈ DÙNG ĐỂ PHÂN TÍCH TRONG LAB.
public final class BadScheduler {
    private final java.util.concurrent.ScheduledExecutorService executor =
        java.util.concurrent.Executors.newSingleThreadScheduledExecutor();

    public void start() {
        executor.scheduleAtFixedRate(
            () -> refreshCache(), 0, 30,
            java.util.concurrent.TimeUnit.SECONDS);
    }

    private void refreshCache() {
        // Công việc giả lập.
    }

    // Thiếu stop()/shutdown() khi Context dừng.
}
~~~

Thread của executor có thể giữ Runnable do WAR tạo, và TCCL có thể kế thừa WebappClassLoader. Sau redeploy, scheduler cũ còn chạy; mỗi thế hệ deploy tạo một scheduler khác.

### 16.1. Reference path có thể thấy

~~~text
GC Root: java.lang.Thread "pool-7-thread-1"
  -> Thread target / Worker
  -> ScheduledThreadPoolExecutor
  -> DelayedWorkQueue
  -> ScheduledFutureTask
  -> com.example.orders.BadScheduler lambda
  -> class of old WAR / cache references
~~~

Hoặc đường trực tiếp:

~~~text
Thread
  -> contextClassLoader
  -> old ParallelWebappClassLoader
~~~

### 16.2. Sửa theo lifecycle của ứng dụng

Sử dụng `ServletContextListener` hoặc framework bean destroy, ngừng nhận task rồi shutdown executor:

~~~java
package com.example.orders;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

@WebListener
public final class CacheRefreshLifecycle
        implements ServletContextListener {

    private ScheduledExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newSingleThreadScheduledExecutor();
        executor.scheduleWithFixedDelay(
            this::refreshCache, 10, 30, TimeUnit.SECONDS);
    }

    private void refreshCache() {
        // Không đặt secret/request body vào log hoặc cache vô hạn.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ScheduledExecutorService current = executor;
        executor = null;
        if (current == null) return;

        current.shutdown();
        try {
            if (!current.awaitTermination(5, TimeUnit.SECONDS)) {
                current.shutdownNow();
                if (!current.awaitTermination(2, TimeUnit.SECONDS)) {
                    event.getServletContext().log(
                        "Cache refresh executor did not stop in time");
                }
            }
        } catch (InterruptedException ex) {
            current.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

`shutdownNow()` gửi tín hiệu interrupt/cancel, **không bảo đảm chặn được blocking I/O**. Cần connect/read/query timeout ở từng dependency, theo dõi thread còn sống và không dùng shutdown hook thay Context listener (hook không chạy khi chỉ reload WAR).

## 17. ThreadLocal leak và worker thread sống lâu

`ThreadLocal` giúp lưu dữ liệu theo thread, nhưng có thể gây retention khi dùng trên thread sống lâu của Tomcat pool.

Ví dụ không an toàn:

~~~java
public final class RequestContextHolder {
    public static final ThreadLocal<UserContext> CURRENT =
        new ThreadLocal<>();

    public static void start(UserContext value) {
        CURRENT.set(value);
    }

    // Phản ví dụ: không có remove() sau request.
}
~~~

Một worker thread xử lý hàng nghìn request có thể giữ value cũ. Nếu ThreadLocal key hoặc value có class được nạp bởi WAR, sau Context stop nó có thể giữ object graph của classloader.

### 17.1. Mẫu cleanup đúng với finally

~~~java
RequestContextHolder.CURRENT.set(context);
try {
    chain.doFilter(request, response);
} finally {
    RequestContextHolder.CURRENT.remove();
}
~~~

`remove()` phải gọi trên **đúng thread đã `set()`**. Nếu request sử dụng async dispatch, Executor khác hoặc framework context propagation, cần cleanup trên từng execution context phù hợp. Chỉ gọi `remove()` một lần trong `contextDestroyed` không thể dọn ThreadLocal của mọi worker khác.

### 17.2. Trong MAT tìm gì?

- `java.lang.Thread` sống dài.
- `threadLocals` và `ThreadLocalMap.Entry`.
- Weak key đã null nhưng value vẫn còn strong reference.
- Value thuộc WAR cũ, chứa session/request/user data.
- GC root thread giữ value của classloader cũ.

Tomcat có các cơ chế hỗ trợ phát hiện/mitigate ThreadLocal leak, nhưng application phải cleanup đúng.

## 18. Leak do static cache và registry

Không phải mọi static field trong một WAR đều gây leak qua redeploy.

**Điểm rất quan trọng:** Static field thuộc class được nạp **bởi WebappClassLoader cũ** thường có thể được GC cùng classloader nếu **không còn external roots**. Ngược lại, static registry trong classloader cấp JVM/Common hoặc thư viện sống xuyên Context có thể giữ object của WAR.

### 18.1. Ví dụ retention ngoài webapp

~~~text
CommonClassLoader
  -> com.company.platform.GlobalRegistry (static)
  -> ConcurrentHashMap<String, Object>
  -> com.example.orders.MyPlugin (loaded by old WAR)
  -> WebappClassLoader v1
~~~

Nếu WAR đăng ký callback vào global registry mà không unregister khi stop, old classloader không bị thu hồi.

### 18.2. Hướng sửa

- Có API `register`/`unregister` theo lifecycle.
- Không dùng listener/observer global vô hạn.
- Nếu registry phải sống lâu, kiểm soát owner, key TTL và cleanup khi Context stop.
- Bounded caches: max entries/bytes, eviction policy, metrics.
- Tránh lưu ServletContext, Class, ClassLoader, request/session object vào cache global.
- Đánh giá weak references khi phù hợp, nhưng không coi WeakHashMap là giải pháp cho mọi leak.

### 18.3. Dấu hiệu trong MAT

Một large `ConcurrentHashMap` dominates payload, nhưng root là static field của một class cấp Common. Cần tìm code nơi WAR đăng ký entries và nơi phải gỡ chúng, không vội tăng heap hoặc chỉnh GC.

## 19. JDBC driver, JNDI DataSource và connection pool leak

Tomcat hỗ trợ DataSource qua JNDI; phạm vi ownership quan trọng:

| Resource | Owner thông thường | Cleanup đúng |
|---|---|---|
| JDBC `Connection` mượn từ pool | Code đang mượn | `try-with-resources`/`close()` mỗi operation |
| Context JNDI DataSource | Tomcat Context/factory | Container đóng theo lifecycle/config |
| Global JNDI DataSource | Server/`GlobalNamingResources` | Server quản lý; Context sử dụng `ResourceLink` không tự đóng |
| App-created Hikari/DBCP pool | Ứng dụng/framework | App bean/listener destroy |
| JDBC driver nạp từ WAR | Có thể thuộc WebappClassLoader | Deregister khi app sở hữu, phù hợp DriverManager visibility |

### 19.1. Leak theo request và leak theo redeploy

**Quên đóng Connection**:

- Pool active tăng đến max.
- Request đợi mượn connection.
- Heap có thể giữ connection wrappers, statements, stack/context.
- Nhưng pool exhaustion **không nhất thiết gây heap OOME**; đây là resource leak khác.

**Pool của WAR cũ không được đóng**:

- Scheduler/housekeeper thread còn sống.
- DriverManager hoặc MBean giữ reference.
- Old classloader/connection pool vẫn reachable.
- Physical DB connections có thể tăng qua nhiều redeploy.

### 19.2. Không đóng nhầm global resource

Nếu DataSource đến từ `java:comp/env/jdbc/SharedDB` qua `ResourceLink` tới global pool, một webapp stop không có quyền tự gọi `close()` trên shared DataSource; làm vậy có thể khiến app khác lỗi.

### 19.3. Theo dấu trong MAT

Tìm các implementation như:

- `org.apache.tomcat.dbcp.dbcp2.BasicDataSource`.
- `org.apache.tomcat.jdbc.pool.DataSource` nếu dùng Tomcat JDBC pool.
- Pool library khác như HikariCP khi ứng dụng tự quản lý.
- JDBC driver và registry references.
- Timer/housekeeper threads liên quan.
- MBean registration nếu pool expose JMX.

Không mặc định mọi DataSource trong heap đều thuộc leak: global pool có thể hợp lệ và dùng chung nhiều Context.

## 20. HttpSession giữ quá nhiều object

Session có thể chứa cart, user preferences, authentication state hoặc cache nhỏ. Nhưng giữ object lớn hoặc graph tham chiếu sâu có thể làm heap tăng theo số người dùng.

Ví dụ:

~~~java
// PHẢN VÍ DỤ: đặt toàn bộ dữ liệu report vào Session.
byte[] reportBytes = generateVeryLargeReport();
request.getSession().setAttribute("report", reportBytes);
~~~

Nếu 5.000 sessions giữ trung bình 2 MiB payload:

\[
5\,000 \times 2\ \mathrm{MiB} = 10\,000\ \mathrm{MiB}
\]

Đây là áp lực heap lớn hơn khả năng nhiều node đơn lẻ, chưa tính object overhead, replication và request workload.

### 20.1. Trong MAT tìm gì?

- `org.apache.catalina.session.StandardSession` hoặc subtype.
- Session attributes map.
- `byte[]`, `List`, `Map` hoặc DTO lớn.
- Parent refs từ `ManagerBase`/session map.
- Session age, maxInactiveInterval và active-session count.

### 20.2. Session đông không mặc nhiên leak

Nếu session TTL 30 phút, lượng active sessions tăng trong khung giờ cao điểm rồi giảm là bình thường. Cần so sau thời hạn expire, logout/invalidate và điều kiện traffic tương đương.

### 20.3. Cách giảm footprint

- Chỉ lưu identifier/tối thiểu state trong session.
- Lưu object lớn ở data store/cache có TTL/quota thay vì session.
- Không lưu JDBC Connection, ServletRequest, ClassLoader, file stream trong session.
- Cân nhắc session serialization/replication cost.
- Có logout/invalidate/TTL hợp lý theo nghiệp vụ và bảo mật.

## 21. Cache: giữ bộ nhớ đúng thiết kế hay bị leak?

Một cache có thể dominate heap và vẫn hoạt động đúng nếu nó có upper bound, TTL, eviction và hit-rate hợp lý.

| Tiêu chí | Cache hợp lệ | Dấu hiệu có vấn đề |
|---|---|---|
| Kích thước | Có max entries/bytes rõ ràng | Tăng theo mọi key mới |
| TTL/eviction | Có expiration/cleanup | Không bao giờ loại entry |
| Metrics | Size, hit/miss, eviction | Chỉ biết heap sau OOME |
| Key | Bounded/cardinality phù hợp | Key theo raw URI/user/token vô hạn |
| Value | Payload cần thiết, được giới hạn | Whole request/session/classloader |
| Lifecycle | Đóng/unregister khi Context stop | Cache cũ sống qua redeploy |

### 21.1. Một cache lớn không tự là bug

Trước khi xóa cache, xem p95 latency và DB load. Xóa một cache được dùng thật có thể giải phóng heap nhưng làm hệ thống chậm hơn, tăng tải DB hoặc gây cache stampede. Fix tốt thường là bounded cache + metrics, không chỉ `cache.clear()` khi thấy số lớn.

## 22. Listener, MBean và shutdown hook giữ classloader

Các registry cấp JVM khác có thể giữ object ứng dụng:

- `MBeanServer` nếu ứng dụng đăng ký MBean mà không unregister.
- Scheduler/Timer của thư viện chung.
- `Runtime.addShutdownHook` gọi từ WAR nhưng không remove hook.
- Global event bus/static listener registry.
- Logging appender/async logging worker chưa stop.
- JDBC DriverManager/driver registration.
- RMI/JMX callbacks hoặc service discovery registry.

### 22.1. MBean registration

Nếu app đăng ký MBean có object implement interface từ WAR, JMX registry có thể giữ object/loader khi Context bị gỡ. Cần lưu ObjectName đã đăng ký và unregister trong destroy callback, xử lý cả partial initialization failure.

### 22.2. Shutdown hook không xử lý redeploy

JVM shutdown hook chạy khi JVM shutdown bình thường, **không chạy khi chỉ reload/undeploy Context**. Nếu hook là Runnable thuộc WAR, bản thân JVM có thể giữ tham chiếu đến nó cho đến khi process stop.

Nên dùng app lifecycle để cleanup; chỉ dùng hook ở phạm vi JVM thật sự cần và có phương án tháo đăng ký phù hợp.

## 23. Metaspace, direct memory và RSS: khi heap dump chưa đủ

### 23.1. Metaspace

Metaspace chứa metadata class, không phải Java heap payload. Sau nhiều redeploy, một WebappClassLoader cũ bị giữ có thể ngăn class unloading và dẫn tới Metaspace tăng.

Lệnh hỗ trợ chẩn đoán theo JDK:

~~~bash
jcmd "$PID" VM.metaspace
jcmd "$PID" VM.classloaders
~~~

Các diagnostic commands có thể khác theo JDK/vendor; kiểm tra `jcmd "$PID" help`. Phân tích heap dump giúp thấy **classloader reference chain**, còn kích thước native Metaspace cần metric/diagnostic phù hợp.

### 23.2. Native Memory Tracking (NMT)

Nếu JVM được khởi động với NMT bật:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Có thể xem:

~~~bash
jcmd "$PID" VM.native_memory summary
~~~

NMT cần được bật lúc khởi động và có overhead; không bật tùy tiện trên production đang chạy mà không có change plan. NMT không theo dõi chính xác mọi native allocation của mọi thư viện bên ngoài JVM, nên vẫn cần OS/process metrics.

### 23.3. Direct buffers

Một wrapper `java.nio.DirectByteBuffer` có thể xuất hiện trên Java heap, nhưng payload nằm ở native memory. Nếu nghi direct buffer leak, xem direct/mapped buffer pool metrics, reference graph, allocation patterns và thời điểm cleaner có thể giải phóng native allocation.

### 23.4. Thread stacks

Hàng nghìn threads có thể tiêu thụ nhiều native stack memory trong khi heap dump không cho kích thước tương ứng. Kiểm tra số threads, stack size settings, thread dump, native/RSS metrics và bản chất blocking. Tăng Tomcat maxThreads có thể làm tăng native memory pressure.

## 24. Phân tích một leak cụ thể: old WebappClassLoader

Giả sử sau mỗi redeploy `/orders`, Metaspace used tăng, số thread tên `orders-refresh` tăng và MAT thấy nhiều old WebappClassLoader.

Quy trình:

1. Chụp baseline sau startup/warm-up.
2. Redeploy một lần bằng quy trình lab.
3. Đợi các tác vụ kết thúc/GC theo điều kiện hợp lý.
4. Kiểm tra thread count và classloader instances.
5. Lấy dump thứ hai.
6. Trong MAT tìm old `WebappClassLoaderBase`.
7. Chạy Path to GC Roots cho loader cũ.
8. Thấy đường Thread → contextClassLoader → old loader hoặc Runnable → WAR object.
9. Truy về code khởi tạo scheduler không shutdown.
10. Thêm lifecycle cleanup, test lại 5–10 lần redeploy.
11. Xác minh thread cũ không còn, class unloading diễn ra và baseline không tăng theo từng chu kỳ.

### 24.1. Ví dụ phân tích sai

> “MAT cho thấy 5 classloaders, vậy leak chắc chắn.”

Sai vì có thể đang có năm web applications hoặc parallel deployments hợp lệ.

### 24.2. Ví dụ kết luận có bằng chứng

> “Sau 6 lần redeploy, có 6 loader thuộc các thế hệ `/orders` đã stop. Từng loader có strong path từ một thread `orders-refresh` chưa dừng. Số thread tăng thêm 1 mỗi lần redeploy; sau khi thêm `shutdown()` trong `contextDestroyed`, các loader cũ không còn reachable qua đường này và memory baseline ổn định.”

Đây là kiểu chứng cứ cần hướng đến.

## 25. Phân tích một leak cụ thể: Map cache không giới hạn

Giả sử heap dùng sau GC tăng theo số query độc nhất.

MAT Dominator Tree:

~~~text
GC Root: static GlobalRegistry
  -> ReportService
  -> ConcurrentHashMap cache
  -> 1.500.000 entries
  -> CachedReport
  -> byte[]/String payload
~~~

### 25.1. Xác định vì sao cache lớn

Kiểm tra:

- Key là route template hay full URI có ID ngẫu nhiên?
- Value tồn tại bao lâu?
- Có TTL/max size không?
- Ai gọi `put` và `remove`?
- Cache có thuộc Context đang chạy hay bản cũ?
- Nếu user logout hoặc report hết hạn, cache có được evict không?
- Có nhiều cache instance theo tenant/version không?

### 25.2. Sửa theo cấu trúc

- Bounded cache với capacity/weight rõ ràng.
- TTL dựa trên nghiệp vụ và invalidation event.
- Hạn chế payload size, tránh giữ object graph không cần thiết.
- Metrics hit rate/evictions/current size.
- Cleanup theo lifecycle.
- Load test cả hot/cold cache và memory used sau GC.

Không chuyển cache từ Map sang WeakHashMap mà chưa hiểu key/value references; có thể không giải quyết vấn đề hoặc gây giảm hiệu năng khó đoán.

## 26. So sánh heap dump với allocation profiling

Heap dump trả lời **đang giữ gì**. Allocation profiling trả lời **đang tạo nhiều gì**. Hai câu hỏi khác nhau.

Ví dụ:

| Hiện tượng | Heap dump | Allocation profiler/JFR |
|---|---|---|
| `byte[]` lớn vẫn sống sau GC | Thấy object/retainer | Có thể thấy site tạo ra nếu ghi allocation |
| Tạo hàng triệu `String` rồi GC ngay | Có thể không thấy trong live dump | Phát hiện allocation rate cao |
| Classloader cũ giữ cache | Thấy old loader path | Có thể giúp truy code khởi tạo |
| Native direct buffer leak | Chỉ thấy wrapper/refs | Cần thêm native/buffer profiling |
| GC pause tăng do allocation bursts | Không đủ timeline | GC logs/JFR hữu ích |

Nếu profile báo object được tạo nhiều nhưng live heap ổn định, đó có thể là **allocation churn**, không phải leak. Tối ưu allocation có thể giúp GC nhưng không nhất thiết sửa retention.

## 27. Các bẫy khi đọc heap dump

### 27.1. Object lớn nhất không phải nguyên nhân

Một `byte[]` lớn có thể là dữ liệu hợp lệ cho báo cáo đang xử lý. Cần xem owner, tuổi nghiệp vụ, path to roots và vòng đời dự kiến.

### 27.2. Retained heap không phải RSS được trả cho OS

Sau khi object graph được GC, JVM có thể giữ heap pages committed thay vì trả ngay OS; RSS có thể giảm chậm hoặc không giảm như kỳ vọng. Đánh giá heap-after-GC, allocation rate và GC behavior, không chỉ quan sát RSS.

### 27.3. Full GC khi dump có thể thay đổi hiện trạng

Nếu `GC.heap_dump` yêu cầu GC trước khi capture, objects unreachable đã bị thu hồi, và snapshot khác một mẫu lấy không GC. Đừng so trực tiếp hai mode capture mà không ghi điều kiện.

### 27.4. “Còn reference” chưa chắc còn cần giải phóng

Parallel WAR version, active sessions, long-running operations hoặc global JNDI pool có thể hợp lệ. Dùng lifecycle timeline và config để xác định.

### 27.5. Không suy stack trace lịch sử từ heap snapshot

Heap dump cho reference graph tại một thời điểm. Để tìm đường code cấp phát, xem source, JFR/allocation profiler hoặc logging/tracing có mục tiêu.

### 27.6. Classloader leak có thể xuất phát từ thư viện chung

Không phải lúc nào code của Servlet trực tiếp sai. Library dùng chung có thể đăng ký callback, MBean, thread hoặc global registry. Cần trace tới owner chính xác, tránh “fix” bằng việc xóa object hợp lệ trong ứng dụng.

## 28. Bảo mật heap dump như dữ liệu production nhạy cảm

Heap dump có thể chứa:

- Session IDs, JWTs, API keys, passwords trong Strings/arrays.
- JDBC credentials và configuration.
- HTTP headers, request/response bodies, PII.
- Authentication principal, user profiles, cart/transactions.
- Private key material hoặc plaintext sau khi giải mã (tùy ứng dụng).
- Dữ liệu cache, email, message queue payload và secrets.

### 28.1. Chính sách bắt buộc

1. Chỉ lấy dump khi có mục đích, owner và approval rõ.
2. Hạn chế người có quyền kích hoạt dump.
3. Lưu ngoài webroot, quyền file tối thiểu và filesystem được mã hóa nếu policy yêu cầu.
4. Không upload vào public bug tracker, pastebin hoặc chat không được cấp quyền.
5. Truyền file bằng kênh mã hóa tới máy phân tích được kiểm soát.
6. Không tự động gửi dump lên dịch vụ phân tích bên thứ ba nếu chưa có phê duyệt xử lý dữ liệu.
7. Audit người truy cập, thời điểm copy và kết quả phân tích.
8. Không trích nguyên token/secret vào báo cáo; dùng redacted reference path.
9. Có thời hạn retention và cơ chế xóa theo policy (bao gồm bản copy tạm và file index).
10. Nếu dump bị lộ, xử lý như data/secret exposure và rotate credential nếu có nguy cơ.

### 28.2. Lưu ý khi thao tác trong container

Một dump được tạo dưới đường dẫn volume/pod có thể nằm trên ephemeral storage, bị xóa khi pod bị thay hoặc làm cgroup/node disk pressure. Không tự động mount volume chứa dump vào nhiều workload có quyền đọc. Khi chuyển dump ra ngoài, lưu ownership và audit trail.

## 29. Runbook production: từ cảnh báo đến khắc phục

### Giai đoạn A — Xác định đúng memory domain

- Triage alert: heap-after-GC, RSS/cgroup usage, Metaspace, direct buffer, threads.
- Ghi thời điểm, release, traffic và GC logs.
- So sánh với thời điểm deploy/reload.
- Nếu heap ổn còn RSS tăng, ưu tiên NMT/native analysis; chưa cần full heap dump ngay.

### Giai đoạn B — Thu thập evidence có kiểm soát

- Chọn một node, có approval và disk budget.
- Thu histogram và thread/classloader metrics nếu phù hợp.
- Chụp dump bằng `jcmd`/OOME policy, kiểm tra file.
- Ghi capture mode và sample time.
- Chuyển dump vào môi trường phân tích an toàn.
- Giảm ảnh hưởng bằng canary/drain nếu có thể.

### Giai đoạn C — Phân tích object graph

1. MAT Overview và Histogram.
2. Leak Suspects Report như gợi ý ban đầu, không coi là kết luận cuối.
3. Dominator Tree theo retained heap.
4. Phân tích collections, sessions, old classloaders và thread targets.
5. Paths to GC Roots, ưu tiên strong references.
6. So sánh nhiều dumps cùng workload.
7. Truy ra code/lifecycle owner, đối chiếu logs và metrics.

### Giai đoạn D — Sửa và xác minh

- Fix ở owner: remove registry entry, close app-owned client, shutdown executor, clear bounded cache, trả JDBC Connection, invalidate session đúng lúc.
- Thêm test lifecycle/redeploy khi phù hợp.
- Test startup/stop/reload/parallel deployment trong staging.
- So sánh baseline heap-after-GC, thread count, classes/Metaspace, cache size.
- Thực hiện canary/rolling rollout, theo dõi memory slope và p99/GC.
- Không xóa khả năng quan sát hoặc chỉ tăng `-Xmx` để che lỗi.
- Đóng incident khi có bằng chứng trend ổn định qua thời gian/chu kỳ đủ đại diện.

## 30. Bài lab: chứng minh leak qua nhiều lần redeploy

**Mục tiêu:** thấy một old WebappClassLoader bị giữ bởi thread thuộc WAR cũ, tìm bằng MAT và sửa bằng lifecycle cleanup. Chỉ dùng Tomcat 10.1 + Java 17/21 trên lab do bạn quản lý.

### Bước 1. Chuẩn bị

- Một Tomcat lab không chứa dữ liệu thật.
- WAR `memory-lab.war` có Servlet hoặc Listener.
- Một scheduled executor **cố ý không shutdown** trong phiên bản A của lab.
- JDK tools như `jcmd` và Eclipse MAT trên máy phân tích.
- Endpoint health và một script redeploy an toàn.
- Thư mục private chứa HPROF, đủ dung lượng.

### Bước 2. Phiên bản A: tạo đối tượng giữ reference

Dùng một listener lab chủ động tạo thread gắn với classloader:

~~~java
package com.example.memorylab;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

@WebListener
public final class LeakyListener implements ServletContextListener {
    private ScheduledExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newSingleThreadScheduledExecutor();
        executor.scheduleWithFixedDelay(
            () -> ping(), 0, 20, TimeUnit.SECONDS);
    }

    private void ping() {
        // Công việc giả lập, không dùng DB/network thật.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        // CỐ Ý BỎ shutdown() trong phiên bản A để học.
        // KHÔNG đưa code này vào production.
    }
}
~~~

### Bước 3. Baseline

1. Deploy WAR A, gọi readiness.
2. Ghi số Thread đang chạy, classloader của Context, heap used sau GC nếu có.
3. Chụp dump T0 tại thời điểm ổn định.
4. Không đưa dump vào thư mục `webapps`.

### Bước 4. Tạo nhiều chu kỳ

Reload/redeploy WAR A 3–5 lần trong lab. Đợi đủ thời gian cho shutdown/GC, ghi:

~~~text
Cycle | Old classloaders | Active lab threads | Heap after GC
  0   |       ...        |        ...         | ...
  1   |       ...        |        ...         | ...
  2   |       ...        |        ...         | ...
  3   |       ...        |        ...         | ...
~~~

Không coi số classloader tăng là leak cho đến khi xác minh mỗi old loader thuộc Context đã dừng và có strong root không hợp lệ.

### Bước 5. Lấy dump T1 và phân tích

~~~bash
jcmd -l

# Thay PID và path bằng giá trị của lab.
jcmd "$PID" GC.heap_dump /secure-diagnostics/lab-after-redeploy.hprof
~~~

Trong MAT:

1. Mở T1, xem Histogram và Dominator Tree.
2. Tìm `WebappClassLoaderBase`/`ParallelWebappClassLoader`.
3. Chọn old loader của `memory-lab`.
4. Chạy Path to GC Roots.
5. Tìm Thread → TCCL hoặc executor queue → Runnable thuộc WAR A.
6. Ghi chỉ reference path và retained bytes, không chép dữ liệu nhạy cảm.

### Bước 6. Phiên bản B: sửa lifecycle

Thay `contextDestroyed`:

~~~java
@Override
public void contextDestroyed(ServletContextEvent event) {
    if (executor == null) {
        return;
    }
    executor.shutdown();
    try {
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException ex) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    } finally {
        executor = null;
    }
}
~~~

Thực tế cần thêm I/O timeouts và kiểm tra những task nào còn chạy sau `shutdownNow()`; lab ping không có blocking I/O.

### Bước 7. Lặp lại cùng workload

Redeploy WAR B 3–5 lần:

- So sánh số thread còn sót.
- So sánh loader cũ và retained heap.
- Kiểm tra Metaspace/trend sau GC.
- Đảm bảo endpoint hoạt động và không tạo lỗi mới.
- Không so snapshot khác hẳn traffic hoặc GC mode.

### Bước 8. Tạo thêm bài lab cache hoặc session

Chọn một trong hai:

- Một `HashMap` không giới hạn chứa `byte[]`, dùng MAT chỉ ra dominating cache owner; sửa bằng bounded cache.
- Một session giữ báo cáo lớn, đo memory theo active sessions; sửa bằng chỉ lưu report ID thay vì payload.

Không dùng secret/dữ liệu thật; không tạo file dump lớn làm đầy disk.

### Bước 9. Bảng nghiệm thu

| Kiểm thử | Phiên bản A | Phiên bản B | Điều kiện PASS |
|---|---|---|---|
| Thread count sau redeploy | Ghi đo | Ghi đo | Không còn lab thread của version đã stop |
| Old WebappClassLoader roots | Ghi path | Ghi path | Strong root gây leak được gỡ |
| Retained heap theo old loader | Ghi đo | Ghi đo | Không tích lũy theo chu kỳ |
| Metaspace sau unload | Ghi đo | Ghi đo | Không tăng đều do loader cũ |
| Session/cache behavior | Ghi đo | Ghi đo | Vẫn đúng chức năng |
| App response và latency | Ghi đo | Ghi đo | Không regression |
| Dump security | Kiểm tra | Kiểm tra | File private, cleanup theo policy |

## 31. Checklist chẩn đoán production

### Trước khi chụp

- [ ] Có bằng chứng heap-after-GC tăng hoặc OOME phù hợp với heap analysis.
- [ ] Phân biệt heap, Metaspace, direct buffer, thread stacks và RSS.
- [ ] Chọn đúng PID, Tomcat Context/release/node.
- [ ] Biết capture mode có/không GC trước khi dump.
- [ ] Có approval, disk/IO budget, stop conditions và time window.
- [ ] Dump path không nằm trong webroot, permissions được kiểm soát.
- [ ] Có chính sách bảo mật, transfer, retention và xóa dump.

### Khi phân tích

- [ ] Có histogram class counts/bytes, không chỉ nhìn top byte[].
- [ ] Có shallow vs retained heap và dominator analysis.
- [ ] Có Path to GC Roots, phân biệt weak và strong references.
- [ ] Có đối chiếu traffic, active sessions, deploy timeline.
- [ ] Có ít nhất hai snapshots/bằng chứng trend khi cần chứng minh growth.
- [ ] Không nhầm old loader hợp lệ trong parallel deployment với leak.
- [ ] Không nhầm global JNDI DataSource với Context Resource phải đóng.
- [ ] Đã kiểm tra Thread/TCCL, ThreadLocal, MBean, registry, JDBC driver.
- [ ] Không suy native RSS từ HPROF một cách trực tiếp.

### Sau khi sửa

- [ ] Cleanup được thực hiện bởi owner đúng lifecycle.
- [ ] Connection, executor, listener và ThreadLocal không còn bỏ sót.
- [ ] Bounded cache/session footprint theo business needs.
- [ ] Kiểm thử nhiều lần reload/redeploy/stop trong lab.
- [ ] Có before/after heap-after-GC, classloader/thread count, p99 và GC.
- [ ] Có canary/rollback và giám sát memory slope.
- [ ] Đã xóa các dump/copy tạm theo retention, không để dữ liệu nhạy cảm thất lạc.

## 32. Kết quả cần đạt sau bài học

Người học có thể:

1. Giải thích vì sao Java heap dump không đo trực tiếp toàn bộ RSS/native memory.
2. Phân biệt memory leak, cache hợp lệ và allocation spike dựa trên timeline sau GC.
3. Chuẩn bị an toàn và tạo HPROF bằng `jcmd GC.heap_dump` hoặc `HeapDumpOnOutOfMemoryError`.
4. Hiểu rủi ro pause, disk, container OOMKill và nội dung nhạy cảm trong dump.
5. Dùng Eclipse MAT đọc Histogram, shallow/retained heap và Dominator Tree.
6. Truy theo Paths to GC Roots để chỉ ra reference đang giữ object.
7. So sánh dumps ở điều kiện tương đương để tìm tăng trưởng bất thường.
8. Nhận diện Tomcat WebappClassLoader leak sau reload/redeploy và phân biệt với parallel deployment.
9. Phân tích leak do Thread/TCCL, ThreadLocal, static registry, session, JDBC pool và MBean.
10. Dùng NMT/JFR/GC logs khi vấn đề nằm ngoài Java heap hoặc liên quan allocation churn.
11. Sửa cleanup đúng owner/lifecycle rồi xác minh qua nhiều chu kỳ.
12. Bảo vệ heap dump như dữ liệu production nhạy cảm từ lúc tạo đến lúc xóa.

**Kết luận:** Heap dump không tự nói “đây là bug”, nhưng cho phép xây một chuỗi chứng cứ rõ ràng từ **GC Root → reference giữ object → owner/lifecycle → bản sửa → kiểm thử không còn tích lũy**. Đây là kỹ năng quan trọng để vận hành Tomcat ổn định khi ứng dụng nhiều lần reload, redeploy, scale hoặc chạy lâu dưới tải production.

## Tài liệu tham khảo

- [Oracle JDK 17 — jcmd Tool](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): `GC.heap_dump`, `GC.class_histogram` và chẩn đoán JVM.
- [Oracle JDK 17 — Java Troubleshooting Guide](https://docs.oracle.com/en/java/javase/17/troubleshoot/): hướng xử lý OOME, heap dump và memory diagnostics.
- [Oracle JDK 17 — java Tool](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `-XX:+HeapDumpOnOutOfMemoryError` và JVM options.
- [Eclipse Memory Analyzer — Documentation](https://eclipse.dev/mat/): Heap Histogram, Dominator Tree, Retained Heap và Path to GC Roots.
- [Apache Tomcat 10.1 — Memory Leak Protection](https://tomcat.apache.org/tomcat-10.1-doc/config/listeners.html): các listener/cơ chế hỗ trợ phòng ngừa memory leaks.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): phân cấp common/webapp classloader.
- [Apache Tomcat 10.1 — Manager App How-To](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): reload/redeploy, quản lý ứng dụng và trạng thái.
- [Apache Tomcat 10.1 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html): ownership và lifecycle tài nguyên JNDI.
- [OpenJDK JEP 387 — Elastic Metaspace](https://openjdk.org/jeps/387): Metaspace allocation/unloading và memory behavior.
- [Oracle — Native Memory Tracking](https://docs.oracle.com/en/java/javase/17/vm/native-memory-tracking.html): NMT và phạm vi native memory diagnostics.

