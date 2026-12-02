# JFR, jcmd và dữ liệu chẩn đoán JVM

Apache Tomcat là một servlet container chạy trong JVM. Khi người dùng báo ứng dụng chậm, mất phản hồi hoặc dùng bộ nhớ tăng bất thường, kiểm tra Tomcat Connector, log và HTTP health check chỉ cung cấp một phần câu trả lời. Có thể cần dữ liệu ở mức **JVM** để biết CPU đang tiêu ở đâu, GC có gây dừng dài không, thread đang đợi tài nguyên nào và bộ nhớ tăng thuộc heap hay native memory.

**Java Flight Recorder (JFR)** ghi lại các sự kiện có timestamp để phân tích xu hướng và tương quan; **`jcmd`** gửi lệnh chẩn đoán tới JVM đang chạy để hỏi trạng thái, khởi tạo JFR, lấy thread dump hoặc xem thông tin bộ nhớ. Một bản **JFR recording**, một thread dump, GC log và heap dump là những loại dữ liệu khác nhau, với chi phí và độ nhạy cảm khác nhau. Thu thập đúng loại dữ liệu sẽ giúp chẩn đoán Tomcat mà không tạo thêm sự cố production.

Bài học này tập trung vào JDK hiện đại như Java 17/21 và Tomcat vận hành dưới Linux, Windows, VM hoặc container. Cú pháp lệnh và danh sách event có thể thay đổi theo bản JDK/JVM; **kiểm tra `jcmd <PID> help` và chính sách của môi trường trước khi thao tác trên production**.

## 1. Phân biệt công cụ với dữ liệu tạo ra

| Công cụ/nguồn | Chức năng | Dữ liệu/kết quả tiêu biểu | Trường hợp sử dụng |
|---|---|---|---|
| `jcmd` | Gửi diagnostic commands tới JVM đang chạy | Text output, thread dump, heap dump, điều khiển JFR | Khoanh vùng nhanh tại thời điểm sự cố |
| Java Flight Recorder | Thu thập event JVM và ứng dụng theo thời gian | File `.jfr` | CPU sampling, GC, allocation, blocking và I/O |
| `jfr` CLI | Đọc/phân tích JFR file trên JDK hỗ trợ | Summary, events, metadata | Kiểm tra nhanh mà không cần GUI |
| Java Mission Control (JMC) | GUI phân tích JFR recording | Timeline, flame graph/call tree theo chức năng | Điều tra và so sánh recordings |
| GC unified logging | JVM ghi log hoạt động GC | File text/log | Phân tích pauses, heap occupancy và GC cycles |
| Thread dump | Snapshot stack/trạng thái các thread | Text | Thread starvation, deadlock, waiting on DB |
| Heap dump | Snapshot các đối tượng heap | File `.hprof` lớn | Retained heap, nghi ngờ memory leak |
| Native Memory Tracking (NMT) | Thống kê memory do HotSpot theo dõi | Text summary/diff | Phân biệt heap, thread, class, code, GC memory |

**JFR không phải heap dump**, và `jcmd` không phải công cụ giám sát thời gian thực hoàn chỉnh. Cần chọn công cụ dựa trên câu hỏi đang điều tra, chi phí thu thập và mức rủi ro của node.

## 2. Nhiều tầng dữ liệu của một Tomcat instance

~~~mermaid
flowchart TD
    A[Người dùng: lỗi và độ trễ] --> B[Proxy / Connector / Servlet]
    B --> C[Tomcat request worker và Executor]
    C --> D[JDBC / HTTP downstream / filesystem]
    C --> E[JVM: CPU / GC / threads / memory]
    E --> F[JFR timeline / event samples]
    E --> G[jcmd: Thread.print / heap info / NMT]
    B --> H[Access log / HTTP SLI / tracing]
    D --> I[DB pool / upstream metrics]
    F --> J[Tương quan thời gian, xác định bottleneck]
    G --> J
    H --> J
    I --> J
~~~

Một HTTP request thường trải qua nhiều giai đoạn: chờ worker, kiểm tra filter, mượn JDBC connection, chạy SQL, gọi API ngoài, tạo response. JVM event như GC pause có thể ảnh hưởng nhiều request cùng lúc; lỗi riêng một endpoint có thể thuộc SQL/query hoặc business logic.

**Không dùng JFR như nguồn duy nhất để đánh giá chức năng nghiệp vụ.** JFR có thể chứa Java execution samples hoặc socket I/O nhưng không mặc nhiên biết “đơn hàng 123 đã ghi thành công”. Cần bổ sung access logs, application metrics, traces và dữ liệu dependency.

## 3. JVM heap chỉ là một phần bộ nhớ tiến trình

Bộ nhớ Tomcat/JVM có nhiều vùng:

- **Java heap:** đối tượng, array, collections, session state; chịu ảnh hưởng `-Xmx`.
- **Metaspace:** metadata class/classloader; có thể tăng khi redeploy rò rỉ classloader.
- **Code cache:** JIT-compiled code.
- **Thread stacks:** stack của worker threads và các thread khác.
- **Direct/native buffers:** ví dụ NIO/direct buffer, native libraries.
- **GC, JVM runtime và native allocations:** cấu trúc nội bộ và memory mapping.
- **JFR buffers và recording files:** có chi phí memory/disk riêng.
- **Memory của container/OS:** RSS, page cache, cgroup limit và các tài nguyên khác.

Do đó:

~~~text
JVM -Xmx = 2 GiB
Process RSS = 2.8 GiB
Container memory limit = 3 GiB
~~~

không tự chứng minh Java heap bị leak. Cần phân tích heap usage, metaspace, thread count, direct memory và native memory. Container có thể OOMKill JVM dù heap vẫn dưới `-Xmx` vì còn các phần non-heap.

**RSS không bằng heap committed**, và NMT không bao quát tuyệt đối mọi native allocation từ thư viện bên thứ ba hoặc OS. Khi chẩn đoán, so sánh nhiều nguồn chứ không cộng các metric một cách cơ học.

## 4. Khi nào nên dùng JFR?

JFR hữu ích khi muốn quan sát **chuỗi sự kiện trong một khoảng thời gian**:

1. CPU tăng bất thường sau deploy.
2. p95/p99 latency tăng nhưng log không rõ nguyên nhân.
3. GC pauses hoặc allocation rate tăng.
4. Worker threads đợi monitor/lock hoặc I/O.
5. JVM có nhiều exception hoặc class load bất thường.
6. Một đợt tải khiến process chậm rồi tự phục hồi.
7. Cần so sánh hai bản ứng dụng hoặc cấu hình trong một thí nghiệm.
8. Muốn tương quan CPU/GC/thread với thời điểm thay đổi traffic.

JFR thiết kế cho thu thập event với overhead có kiểm soát, nhưng **chi phí không phải bằng 0**. Overhead phụ thuộc cấu hình event, sampling, stack traces, tốc độ allocation, thời gian ghi và tốc độ I/O. Profile settings hoặc custom events có thể đắt hơn default settings.

Chỉ thu thập trên hệ thống và thời gian bạn được phép; đặt giới hạn duration/size, bảo vệ file và đo overhead khi bắt đầu.

## 5. Khi nào JFR không đủ?

| Tình huống | JFR giúp gì? | Dữ liệu bổ sung cần |
|---|---|---|
| HTTP 503 tăng | Thread/CPU/GC events | Access logs, LB 5xx, JDBC pool, app trace |
| Query DB chậm | Có thể thấy chờ I/O/thread | DB slow query/lock, SQL plan và pool borrow metrics |
| Heap leak dài ngày | Allocation và GC trends | Heap dump được cấp phép, retained paths, classloader references |
| Native memory tăng | Một phần runtime events | NMT, RSS/cgroup, native allocator metrics |
| Deadlock | Blocking/monitor events | Thread dump nhiều thời điểm, `Thread.print -l` |
| Sai Host/Context | Gần như không giải thích trực tiếp | Tomcat deployment logs, route config, smoke test |
| TLS certificate hết hạn tại proxy | Không phải công cụ chính | Synthetic TLS probe, certificate inventory |
| Quyền truy cập dữ liệu sai | Không xác thực logic nghiệp vụ | App audit, authorization tests |

Không chạy một JFR recording quá dài và chi tiết chỉ vì chưa biết câu hỏi. Bắt đầu từ **triệu chứng và thời điểm**, dùng loại dữ liệu ít tốn chi phí nhất có thể trả lời.

## 6. Chuẩn bị trước khi chạy jcmd

`jcmd` là công cụ chẩn đoán đi cùng nhiều bản phân phối JDK/HotSpot. Để gửi command tới JVM, thường cần:

- Có công cụ JDK/JVM phù hợp trên máy hoặc trong môi trường có quyền attach.
- Quyền OS tương thích với process Java mục tiêu (thường cùng user).
- JVM đang chạy và hỗ trợ attach/diagnostic command.
- Không bị chính sách `-XX:+DisableAttachMechanism` hoặc bảo vệ hệ điều hành/container chặn.
- Truy cập đúng PID namespace khi dùng container.
- Có đủ disk/permission nếu command cần ghi file.

Không có `jcmd` trong container image chỉ chứa runtime JRE tối giản không có nghĩa JVM không chạy. Có thể chuẩn bị quy trình chẩn đoán qua debug container hoặc tooling được phê duyệt, nhưng cần kiểm tra version, quyền và namespace thay vì mặc định có thể attach.

Một số JVM implementation không hỗ trợ đầy đủ command của HotSpot; **đọc danh sách help từ JVM đích trước khi gọi**.

## 7. Xác định đúng JVM/PID của Tomcat

Trên Linux:

~~~bash
jcmd -l
ps -eo pid,user,etime,args | grep '[j]ava'
~~~

`jcmd -l` thường liệt kê những JVM cùng môi trường có thể nhìn thấy, nhưng có thể thiếu tiến trình do user, container namespace hoặc quyền. Không chỉ chọn dòng đầu tiên có chữ "java": host có thể chạy nhiều Tomcat và nhiều ứng dụng Java.

Để kiểm tra khả năng gửi diagnostic command:

~~~bash
jcmd <JAVA_PID> help
jcmd <JAVA_PID> VM.version
~~~

Thay `<JAVA_PID>` bằng PID thật. Dùng đúng user/permission được cấp, không chạy bằng root tùy tiện chỉ để vượt policy.

Lệnh `VM.command_line` hoặc `VM.system_properties` có thể tiết lộ JVM arguments/system properties **chứa credential**. Không lưu hoặc gửi raw output ra ticket/chat trước khi rà soát và che dữ liệu nhạy cảm.

## 8. Xác định đúng JVM khi chạy trong container

Một Tomcat Pod/Container có thể nhìn Java process là PID 1, trong khi host có PID khác. Tùy môi trường và quyền:

~~~bash
# Chạy bên trong container khi image có JDK tools:
jcmd 1 VM.version

# Chỉ là ví dụ xác định PID, không giả định JVM luôn PID 1:
ps -ef
~~~

Trong Kubernetes, thao tác `kubectl exec` hoặc ephemeral debug container cần chính sách RBAC và quyền tổ chức. Nếu Tomcat chạy dưới user không đặc quyền và filesystem thiếu thư mục cần thiết cho attach, lệnh có thể thất bại.

Không sửa `securityContext` production để thành privileged hoặc mở host PID namespace chỉ để lấy JFR nếu không có quy trình phê duyệt. Một attach failure cần được phân biệt với JVM crash.

Khi dùng `kubectl cp` hoặc công cụ tương đương để tải recording, file có thể chứa dữ liệu nội bộ; phải lưu ở storage bảo vệ và xóa bản tạm theo retention policy.

## 9. Khám phá các diagnostic commands trên JVM thực tế

Trước khi dùng hướng dẫn từ phiên bản khác:

~~~bash
jcmd <JAVA_PID> help
jcmd <JAVA_PID> help JFR.start
jcmd <JAVA_PID> help JFR.dump
jcmd <JAVA_PID> help Thread.print
jcmd <JAVA_PID> help VM.native_memory
~~~

Các command có thể khác theo JDK/VM và tùy runtime flags. Dựa vào `help` của **JVM đang chạy** để biết tên tham số, defaults và các điều kiện.

Đừng thử command có ảnh hưởng như `GC.heap_dump` hoặc `GC.run` chỉ để khám phá công cụ. Có những command gây pause, CPU/disk I/O đáng kể hoặc yêu cầu độ ưu tiên vận hành cao hơn.

## 10. JFR recording có các thiết lập nào?

Một recording có thể có:

| Thành phần | Ý nghĩa | Vận hành |
|---|---|---|
| `name` | Tên định danh recording đang chạy | Dùng để check/dump/stop đúng recording |
| `settings` | Cấu hình nhóm event, ví dụ `default` hoặc `profile` | Profile có thể thu thập chi tiết hơn, overhead cao hơn |
| `duration` | Thời gian ghi tự động kết thúc | Giúp tránh chạy vô hạn |
| `filename` | Đường dẫn file kết quả | Cần quyền và disk riêng |
| `maxsize` / `maxage` | Giới hạn lượng dữ liệu được giữ theo hỗ trợ | Tránh mất kiểm soát dung lượng |
| `disk` | Có sử dụng disk-backed recording hay không | Ảnh hưởng bộ nhớ và I/O |
| `delay` | Chờ trước khi bắt đầu | Hữu ích để căn đúng thời điểm |

Các tính năng và giá trị mặc định khác nhau theo JDK. Bản cài có thể dùng profile event settings riêng, nên “JFR đang chạy” **không bảo đảm mọi loại event bạn muốn đã được bật**.

### Default và profile

- **`settings=default`**: thường hướng đến chi phí thấp hơn và theo dõi tổng quan.
- **`settings=profile`**: thường bật thêm hoặc tăng mức chi tiết của một số event phục vụ profiling.

Không có cấu hình nào luôn tốt hơn. Nếu chỉ cần GC/CPU tổng quan, default có thể đủ; để điều tra method sampling/allocations có thể cân nhắc profile trong cửa sổ ngắn và quan sát overhead.

## 11. Bắt đầu JFR recording qua jcmd

Ví dụ **chỉ khi được phép** trên Tomcat staging hoặc một instance production theo runbook:

~~~bash
jcmd <JAVA_PID> JFR.start \
    name=tomcat-incident \
    settings=profile \
    duration=120s \
    disk=true \
    maxsize=256m \
    filename=/secure/jfr/tomcat-incident.jfr
~~~

Ý nghĩa:

1. `JFR.start`: bắt đầu một recording trên JVM mục tiêu.
2. `name`: dùng tên dễ xác định, tránh lẫn với recording khác.
3. `settings=profile`: chọn cấu hình profile, cần đánh giá overhead.
4. `duration=120s`: kết thúc sau khoảng thời gian định trước.
5. `disk=true` và `maxsize`: hỗ trợ ghi và giới hạn dữ liệu theo khả năng của JDK.
6. `filename`: đích ghi file trong thư mục **JVM có quyền ghi**, đủ dung lượng và được bảo vệ.

Đường `/secure/jfr` chỉ là ví dụ; phải tạo bằng công cụ triển khai được phê duyệt, bảo đảm directory tồn tại và không cho public download. Không chỉnh permission toàn hệ thống thành world-writable.

**Không bắt đầu hàng loạt recordings profile trên tất cả node ngay khi cụm đang quá tải.** Chọn một node đại diện hoặc canary, đo chi phí và mở rộng phạm vi chỉ khi cần.

## 12. Kiểm tra recording, dump và stop

Các command thường gặp:

~~~bash
# Liệt kê recording hiện hoạt.
jcmd <JAVA_PID> JFR.check

# Lấy một snapshot từ recording đang chạy.
jcmd <JAVA_PID> JFR.dump \
    name=tomcat-incident \
    filename=/secure/jfr/tomcat-snapshot.jfr

# Dừng recording theo tên khi nó vẫn đang hoạt động.
jcmd <JAVA_PID> JFR.stop name=tomcat-incident
~~~

**Thứ tự quan trọng:** một recording có `duration=120s` có thể đã tự kết thúc trước khi bạn gọi `JFR.stop`, khi đó lệnh dừng không còn ý nghĩa. Nếu recording có filename, kết quả file cần được xác minh sau khi kết thúc.

`JFR.dump` giúp chụp snapshot không cần chờ ghi kết thúc, nhưng có thể phát sinh I/O và dùng thêm disk. Việc dump nhiều lần trong vài giây không làm phân tích tốt hơn nếu không có giả thuyết.

Nếu JVM đang quá tải I/O hoặc ổ đĩa gần đầy, cân nhắc trì hoãn dump hoặc chọn đích lưu riêng theo chính sách để tránh làm sự cố nghiêm trọng hơn.

## 13. Dùng jfr CLI để đọc file ghi

Nhiều bản JDK hiện đại cung cấp công cụ `jfr` để kiểm tra file `.jfr` mà không cần mở GUI.

~~~bash
jfr summary /secure/jfr/tomcat-incident.jfr
jfr metadata /secure/jfr/tomcat-incident.jfr
jfr print --events jdk.CPULoad,jdk.GarbageCollection \
    /secure/jfr/tomcat-incident.jfr
~~~

- `summary`: thời gian recording, loại và số lượng event, kích thước.
- `metadata`: thông tin schema/event types được ghi nhận.
- `print`: in các event đã chọn để kiểm tra nhanh.

Có thể dùng `jfr print --json` trên bản JDK hỗ trợ để xuất dữ liệu có cấu trúc, nhưng file JSON cũng chứa dữ liệu chẩn đoán nhạy cảm; không tự động công khai lên dashboard hoặc chat.

**Không xuất hiện event không có nghĩa hiện tượng chắc chắn không xảy ra.** Event có thể chưa bật, threshold quá cao, bị sampling bỏ qua, recording không bao phủ thời điểm lỗi hoặc JVM version chưa hỗ trợ event đó.

## 14. Java Mission Control dùng làm gì?

**Java Mission Control (JMC)** là bộ công cụ GUI riêng để đọc và phân tích JFR recording trong những môi trường hỗ trợ. Một workflow thường gặp:

1. Lấy file `.jfr` qua quy trình lưu chuyển an toàn.
2. Mở file bằng JMC trên máy được phép truy cập dữ liệu.
3. Xem khoảng thời gian recording, CPU load, GC, memory, thread và I/O.
4. Dùng call tree/hot methods hoặc allocation views khi recording có event phù hợp.
5. Chọn khoảng thời gian trùng đợt latency/CPU bất thường.
6. So sánh với baseline và nguồn metric/access logs bên ngoài.
7. Ghi nhận giả thuyết cùng chứng cứ thay vì kết luận từ một đồ thị đơn lẻ.

JMC **không nhất thiết được cài cùng JDK** và giao diện/tab có thể khác theo phiên bản. Chỉ phân tích trong môi trường của tổ chức, không tải file chẩn đoán Tomcat production lên dịch vụ trực tuyến không được phê duyệt.

## 15. JFR event types liên quan Tomcat

| Nhóm | Event ví dụ trên HotSpot/JDK hiện đại | Câu hỏi |
|---|---|---|
| CPU | `jdk.CPULoad`, `jdk.ExecutionSample` | CPU đang bận hay phương thức nào được lấy mẫu? |
| GC | `jdk.GarbageCollection`, `jdk.GCHeapSummary`, GC pause events | GC có trùng đợt latency cao không? |
| Allocation | `jdk.ObjectAllocationInNewTLAB` và loại allocation events khác tùy settings | Mã nào tạo nhiều đối tượng? |
| Lock/monitor | `jdk.JavaMonitorEnter`, `jdk.ThreadPark` | Thread đợi monitor hoặc park lâu ở đâu? |
| Socket I/O | `jdk.SocketRead`, `jdk.SocketWrite` | Các socket read/write lâu có trùng thời điểm lỗi? |
| File I/O | `jdk.FileRead`, `jdk.FileWrite` | Có tác vụ file blocking đột biến? |
| Exceptions | Các exception event theo cấu hình | Exception churn có tạo overhead? |
| JVM/class | Class loading, compilation hoặc safepoint events theo JDK | Redeploy/JIT/class load có bất thường? |

Tên, khả năng thu thập, default enablement và threshold của event có thể thay đổi. Trong bài học, những tên trên là **ví dụ để tìm trong recording**, không bảo đảm có đủ trong mọi file.

JFR CPU samples thể hiện một **mẫu thống kê**, không phải bảng đếm chính xác số lần từng phương thức được gọi. Socket events không thay thế distributed tracing và không bảo đảm thấy từng JDBC query hay endpoint HTTP.

## 16. Tương quan JFR với metrics của Tomcat

Ví dụ ở thời điểm 14:05–14:07:

~~~text
HTTP p99 latency         tăng từ 200 ms lên 2.8 s
Tomcat busy threads      gần max
JDBC pool active         30/30
JDBC borrow wait         tăng
JFR CPU load             không cao
JFR thread samples       nhiều stack chờ pool/lock
DB lock waits            tăng
~~~

Tín hiệu gợi ý **tắc nghẽn database hoặc tài nguyên đồng bộ**, không phải thiếu CPU. Tăng `maxThreads` có thể làm nhiều request chờ JDBC hơn và tăng p99.

Ngược lại:

~~~text
HTTP latency             tăng
Tomcat busy threads      cao
JFR CPU load             gần 100% quota
JFR execution samples    tập trung ở serialization/compression
JDBC pool                 rảnh
~~~

Tình huống này gợi ý CPU-bound workload. Hướng cải thiện là profiling CPU, tối ưu code, giới hạn job nặng, xem quota CPU; không bắt đầu bằng việc tăng JDBC pool.

Khi ghép timeline, cần nhất quán clock/time zone và lưu ý lệch đồng hồ giữa node/proxy/database. JFR timestamp trong recording và access log phải được quy về cùng mốc.
## 17. Thread dump: ảnh chụp trạng thái thread

`jcmd Thread.print` là một trong những công cụ hữu ích nhất khi Tomcat còn PID nhưng request bị chậm hoặc treo.

~~~bash
jcmd <JAVA_PID> Thread.print -l
~~~

Tùy JVM/JDK, `-l` yêu cầu hiển thị thông tin lock mở rộng khi được hỗ trợ. Output có thể có tên thread, trạng thái Java, stack frames và lock ownership.

Một số tình trạng thường gặp:

| Trạng thái/stack | Có thể biểu thị | Cần đối chiếu |
|---|---|---|
| `RUNNABLE` trong code parse/compress | CPU-heavy code, nhưng đôi khi là native I/O | CPU samples, process CPU |
| `WAITING`/`TIMED_WAITING` ở JDBC pool borrow | Thread đợi connection | Pool active/idle/waiters, DB |
| Đợi `java.net` hoặc HTTP client | Chờ outbound network I/O | Upstream latency, socket timeout |
| `BLOCKED` do monitor | Lock contention | Lock owner, monitor events, thread history |
| Thread đang idle ở executor queue | Worker rảnh bình thường | Busy workers và request queue |
| Nhiều thread tên mới sau mỗi redeploy | Có thể scheduler/executor không cleanup | Context lifecycle, classloader leaks |

**Không coi mọi thread WAITING là lỗi.** Thread của pool thường ở WAITING khi không có công việc.

Nếu cần nhìn xu hướng, thu vài snapshots theo thời điểm được phê duyệt thay vì dump liên tục. Trên JVM có hàng nghìn thread, thread dump cũng có chi phí và chứa thông tin nội bộ: giới hạn tần suất, dung lượng và nơi lưu.

## 18. Deadlock và lock contention: phân biệt rõ

**Deadlock** xảy ra khi nhiều thread giữ tài nguyên và chờ nhau theo chu trình không thể tiến triển. **Lock contention** là việc nhiều thread chờ cùng lock nhưng owner vẫn có thể hoàn thành.

Một ví dụ ý tưởng:

~~~text
Thread A:
  owns lock OrderCache
  waits for lock PaymentLedger

Thread B:
  owns lock PaymentLedger
  waits for lock OrderCache
~~~

Thread dump có thể giúp tìm lock owners và các thread liên quan. Trong một số JVM, `Thread.print` báo phát hiện Java-level deadlock; không phải mọi loại chờ đều được công cụ tự phát hiện, ví dụ deadlock qua database row locks hoặc distributed resources.

Dùng JFR monitor/park events để xem **thời lượng/tần suất contention theo thời gian**, nếu các event tương ứng được bật. Kết hợp thread dumps, DB lock metrics và application traces.

Đừng thay `maxThreads` để chữa một deadlock; nhiều thread hơn có thể làm số waiter tăng và điều tra khó hơn.

## 19. GC.heap_info: quan sát nhanh heap

~~~bash
jcmd <JAVA_PID> GC.heap_info
~~~

Lệnh cung cấp thông tin heap theo hỗ trợ của collector/JDK. Đây là quan sát trạng thái, **không giống heap dump**.

Câu hỏi phù hợp:

- JVM có đang sử dụng heap gần capacity không?
- Các vùng/collector được báo cáo như thế nào?
- Cần đối chiếu với GC logs hoặc JFR heap summaries không?

Ví dụ đồ thị heap dạng răng cưa khi GC dọn allocation ngắn hạn có thể hoàn toàn bình thường. **Heap used tăng trong một phút không chứng minh memory leak.**

Để điều tra leak cần xem xu hướng **sau GC qua thời gian**, allocation rate, GC pressure và retained objects. Heap max cao mà RSS thấp cũng có thể bình thường tùy reserved/committed memory.

## 20. GC.class_histogram: thống kê lớp đối tượng

~~~bash
jcmd <JAVA_PID> GC.class_histogram
~~~

Histogram có thể liệt kê số object instances và shallow sizes theo class. Hữu ích khi nghi ngờ rất nhiều `byte[]`, `String`, session objects hoặc classloader-related objects.

Nhưng:

- Chỉ phản ánh **snapshot**, không giải thích đầy đủ ai giữ reference.
- Shallow size không bằng retained size của object graph.
- Một số chế độ thực thi có thể gây safepoint/GC pause hoặc tốn CPU trên heap lớn.
- Một object count lớn có thể hợp lệ vì cache/request volume.
- Thực thi nhiều lần trên production có thể thêm áp lực.

Một histogram không thay thế heap dump và retained reference analysis khi thực sự cần tìm memory leak.

**Trước khi chạy** kiểm tra `jcmd <PID> help GC.class_histogram`, thời gian được phép, quy mô heap và ảnh hưởng performance.

## 21. Heap dump: dữ liệu sâu nhưng chi phí lớn

Nếu cần xem **retained objects và reference paths**, có thể phải lấy heap dump:

~~~bash
jcmd <JAVA_PID> GC.heap_dump /secure/dumps/tomcat-heap.hprof
~~~

Đây là thao tác **có nguy cơ ảnh hưởng hiệu năng cao**, chỉ làm trong maintenance/incident window theo quyền hạn. Heap dump có thể:

- Gây stop-the-world pause hoặc kích hoạt GC tùy JVM/options.
- Ghi một file có dung lượng rất lớn, có thể gần kích thước heap sống.
- Chiếm disk I/O và đẩy container tới giới hạn storage/memory.
- Chứa dữ liệu nhạy cảm như session state, token, chuỗi SQL, user data, cached responses.

Không chạy lệnh chỉ vì “Tomcat dùng bộ nhớ nhiều”. Trước tiên đọc heap/GC metrics và JFR, xác nhận nghi ngờ leak, kiểm tra disk budget và có phương án sao chép/phân tích offline được phép.

**Không tải heap dump lên các dịch vụ phân tích trực tuyến không được phê duyệt**. Dùng công cụ như Eclipse Memory Analyzer (MAT) trên môi trường kiểm soát, áp dụng retention và access restrictions.

## 22. Native Memory Tracking (NMT): ngoài Java heap

`VM.native_memory` giúp thống kê một số hạng mục native memory do HotSpot theo dõi. Nó khác với heap dump và không bao phủ mọi allocation của hệ điều hành hoặc third-party native libraries.

NMT thường cần bật khi JVM khởi động, ví dụ:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Flag này cần được áp dụng qua cơ chế JVM options được phép của Tomcat và **khởi động lại** theo quy trình. Không giả định có thể bật NMT từ `jcmd` ở một JVM ban đầu đã tắt tracking.

Khi đã bật:

~~~bash
jcmd <JAVA_PID> VM.native_memory summary scale=MB
~~~

Một số hạng mục có thể được báo cáo như Java Heap, Class, Thread, Code, GC, Compiler và Internal theo phiên bản JVM.

**NMT tracking có overhead**. Chế độ `detail` thường chi tiết và tốn hơn `summary`. Cần cân nhắc cho production dài ngày và không tự bật chi tiết trên mọi node.

## 23. NMT baseline và diff theo thời gian

Để tìm một vùng native memory tăng trong khoảng sự cố, có thể so sánh hai thời điểm sau khi JVM đã bật NMT:

~~~bash
# Tạo baseline tại thời điểm được chọn.
jcmd <JAVA_PID> VM.native_memory baseline

# Sau một khoảng tải hoặc sau lần redeploy:
jcmd <JAVA_PID> VM.native_memory summary.diff scale=MB
~~~

Ý tưởng:

- Tạo baseline ở trạng thái hợp lý.
- Chờ đúng cửa sổ workload cần điều tra.
- So sánh tăng/giảm ở các nhóm bộ nhớ.
- Đối chiếu RSS/cgroup memory, heap và thread count.
- Nếu tăng mạnh ở Thread, kiểm tra pool/thread leak.
- Nếu Class/Metaspace tăng sau redeploy, kiểm tra classloader lifecycle.
- Nếu Java Heap tăng, xem GC và retained objects.

**Diff tăng không tự xác nhận leak**: có thể do JVM warm-up, JIT compilation, cache được thiết kế hoặc thay đổi số users. NMT không thay được profiler/native allocator inspection khi bộ nhớ phát sinh ngoài vùng nó theo dõi.

## 24. Tomcat classloader leak khi redeploy

Tomcat có nhiều lớp classloader: Common, webapp classloader và các lớp do ứng dụng/library tạo. Khi redeploy WAR, classloader của phiên bản cũ lẽ ra sẽ được giải phóng sau khi không còn strong references.

Những tham chiếu có thể giữ classloader cũ:

- Thread tự tạo không dừng trong `ServletContextListener.contextDestroyed`.
- `ThreadLocal` chứa object do webapp classloader nạp.
- Scheduler/ExecutorService chưa shutdown.
- Static registry/global singleton nằm ở vùng classloader sống lâu.
- JDBC driver hoặc library registration không cleanup phù hợp.
- Listeners, MBeans hoặc callback từ library giữ reference tới webapp classes.

Dấu hiệu quan sát:

~~~text
Deploy v1 -> heap/metaspace ổn định
Redeploy v2 -> class count/metaspace tăng
Redeploy v3 -> tiếp tục tăng
Redeploy v4 -> old classloaders vẫn được giữ
~~~

JFR, GC/class loading metrics, NMT Class category và heap dump có thể giúp điều tra, nhưng **cần xác định reference chain** trước khi khẳng định leak. Tomcat có một số cơ chế phát hiện/cảnh báo memory leak trong log; cần đọc đúng log và lifecycle của app.

Không lấy số class tăng ngay sau deploy làm bằng chứng leak vì class loading/JIT có thể chưa đạt steady state.

## 25. Direct buffer và native memory pressure

NIO Connector, thư viện network, compression và các thành phần Java khác có thể sử dụng direct/native buffers. Một ứng dụng có heap còn rảnh nhưng RSS hoặc container memory vẫn tăng.

Mô hình:

~~~text
Heap usage:       1.2 GiB / 2.0 GiB Xmx
RSS:              3.4 GiB
Container limit:  3.5 GiB
GC pauses:        không bất thường
Risk:             cgroup OOMKill do non-heap/native
~~~

Điều tra:

1. Xác nhận giới hạn memory và OOMKilled/system logs.
2. So sánh heap used/committed, metaspace, code cache và thread count.
3. Xem direct buffer pool metrics nếu JVM/monitoring hỗ trợ.
4. Dùng NMT summary/diff nếu bật từ startup.
5. Kiểm tra JNI/native libraries, driver buffers và mapping.
6. Không tăng `-Xmx` khi container đã gần đầy nếu chưa tính non-heap headroom.

**MaxDirectMemorySize** và các JVM flags khác có ý nghĩa/version-dependent; không nên chỉnh bừa để chữa RSS mà không đo loại allocation nào tăng.

## 26. GC logs và JFR: hỗ trợ nhau thế nào?

JFR có thể thu thập GC events theo thời gian, đồng thời unified GC logging cung cấp chi tiết hoạt động GC nếu JVM được cấu hình.

Ví dụ JVM option trên HotSpot JDK hiện đại:

~~~text
-Xlog:gc*,safepoint:file=/secure/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20m
~~~

Đây là ví dụ cấu hình **JVM startup options**, không phải shell command độc lập; cú pháp có thể thay đổi theo JDK. Đảm bảo directory được tạo, JVM có quyền ghi và disk đủ cho rotation.

Khi ứng dụng chậm:

- JFR: xem GC pause events trùng thời điểm p99 tăng.
- GC log: xem collector hoạt động, pause duration, heap occupancy.
- OS metrics: xem CPU throttling và RSS/cgroup pressure.
- Tomcat metrics: xem busy threads và throughput.
- Application traces: xem request có bị chờ database hay GC.

GC logs và JFR không cung cấp bằng chứng tự động rằng mọi latency đều do GC. Một request chậm 3 giây trong khi GC pause 20 ms có thể chủ yếu chờ I/O hoặc lock.

## 27. Đọc event CPU samples đúng cách

CPU method profiling trong JFR thường dựa trên **sampling**. Ví dụ một package xuất hiện nhiều lần trong stack samples có thể là nơi CPU đang tiêu, nhưng cần đặt trong ngữ cảnh:

- Samples có đại diện cho khoảng sự cố không?
- CPU thực sự đang cao hay chủ yếu là thread blocked?
- Method được lấy mẫu có phải hotspot root cause hay chỉ caller phổ biến?
- Có JIT inlining hoặc native frames ảnh hưởng khả năng diễn giải không?
- Sampling rate và event thresholds có đủ?
- Recording settings có bao gồm `jdk.ExecutionSample` hoặc event liên quan không?

Nếu app có một loop CPU-bound:

~~~java
for (Item item : items) {
    String encoded = expensiveTransform(item);
    // Tác vụ chạy nhiều lần trên mỗi HTTP request.
}
~~~

JFR CPU samples có thể chỉ ra `expensiveTransform` là candidate để profile/optimize. Nhưng không từ đó kết luận throughput sẽ tăng 2x nếu chưa kiểm thử sau tối ưu.

Với latency chủ yếu do JDBC wait, CPU samples có thể **không** nổi bật ở đoạn chờ vì nó ít tiêu CPU; hãy xem thread/park/socket events hoặc thread dumps và DB metrics.

## 28. Custom JFR events cho code ứng dụng

JFR cũng cho phép ứng dụng phát event tùy chỉnh bằng API `jdk.jfr`. Ví dụ khi cần quan sát một thao tác có ý nghĩa mà JVM không biết, như “service xử lý đơn hàng”:

~~~java
package com.example.observability;

import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("com.example.shop.OrderProcessing")
@Label("Order processing")
@Category({"Application", "Shop"})
public final class OrderProcessingEvent extends Event {

    @Label("Operation")
    public String operation;

    @Label("Outcome")
    public String outcome;
}
~~~

Cách sử dụng trong một service (mã minh họa):

~~~java
OrderProcessingEvent event = new OrderProcessingEvent();
event.operation = "create-order";
event.begin();
try {
    processOrder();
    event.outcome = "success";
} catch (RuntimeException e) {
    event.outcome = "error";
    throw e;
} finally {
    event.end();
    if (event.shouldCommit()) {
        event.commit();
    }
}
~~~

Không ghi email, session ID, raw order payload, Authorization header, access token hoặc tenant secret vào custom event. Nếu cần correlation, dùng identifier không chứa thông tin nhạy cảm và có chính sách retention.

Custom event không mặc nhiên được bật hoặc thu thập ở mọi recording; phải xác minh settings và event enablement. Tránh phát quá nhiều event hoặc giữ full stack traces cho mọi request ở tốc độ rất cao nếu chưa đo overhead.

## 29. Continuous recording với rolling retention

Trong môi trường production cần quan sát các sự cố không dự báo trước, có thể triển khai một JFR recording giới hạn thời gian và dung lượng với cấu hình chi phí thấp:

~~~bash
jcmd <JAVA_PID> JFR.start \
    name=tomcat-window \
    settings=default \
    disk=true \
    maxage=30m \
    maxsize=512m
~~~

Theo phiên bản JDK, recording có thể giữ một cửa sổ dữ liệu gần nhất dựa trên giới hạn `maxage`/`maxsize`. Khi cần chụp sự cố:

~~~bash
jcmd <JAVA_PID> JFR.check
jcmd <JAVA_PID> JFR.dump \
    name=tomcat-window \
    filename=/secure/jfr/tomcat-window-incident.jfr
~~~

Vì recording này không đặt duration, phải có **owner, thời gian lưu, cách dừng và giám sát dung lượng**. Không dùng continuous profile settings hoặc high-cardinality custom events dài hạn mà chưa đánh giá overhead và storage.

Nếu tổ chức có policy không cho ghi recording liên tục, chỉ dùng chế độ on-demand trong incident window.

## 30. Runbook chẩn đoán Tomcat chậm

**Tình huống:** p99 latency tăng, 502/504 tại proxy, Tomcat process vẫn còn chạy.

**Trình tự:**

1. Xác định thời điểm, số instance bị ảnh hưởng, thay đổi deploy/config gần đây.
2. Xem HTTP error rate/latency theo route, Connector busy threads và health checks.
3. Kiểm tra CPU, memory RSS, GC pause, JDBC pool và DB/downstream latency.
4. Tìm đúng Tomcat JVM PID và `jcmd <PID> help` để xác minh quyền/commands.
5. Nếu nghi CPU/GC/lock ngắn hạn, ghi JFR `settings=profile` trong cửa sổ giới hạn.
6. Nếu nhiều workers treo, lấy một số thread dumps có kiểm soát.
7. Nếu nghi native/heap leak, đọc `GC.heap_info` và NMT (nếu bật).
8. **Chỉ** lấy heap dump nếu có giả thuyết retained-object leak và đã được phê duyệt.
9. Kết hợp JFR timeline với logs/metrics/traces và DB events.
10. Chọn xử lý theo bottleneck: SQL/lock, pool wait, GC pressure, CPU hotspot hoặc classloader leak.
11. Xác minh sau sửa bằng p95/p99, error rate, heap/GC và saturation.
12. Lưu dữ liệu chẩn đoán vào nơi bảo mật, gắn incident ID và xóa theo retention policy.

**Không restart trước khi thu thập bằng chứng** nếu không có rủi ro an toàn/dịch vụ khẩn cấp buộc phải phục hồi ngay. Một lần restart có thể làm mất cơ hội tái hiện leak/stack trạng thái cũ. Tuy nhiên, việc bảo vệ người dùng và phục hồi dịch vụ vẫn là ưu tiên: nếu cần restart, nên lấy được tối thiểu evidence trong thời gian cho phép rồi thực hiện theo runbook.

## 31. Case study: CPU cao sau khi nâng cấp WAR

**Dữ kiện:**

~~~text
Version:                 shop-v42 -> shop-v43
HTTP p99:                250 ms -> 1.8 s
CPU on affected node:    90-100%
JDBC pool wait:          thấp
GC pauses:               bình thường
JFR execution samples:   tập trung trong JSON serialization
~~~

**Giả thuyết:** bản mới tăng CPU cost mỗi request do serialize dữ liệu nhiều hơn hoặc thay đổi DTO graph.

**Kiểm chứng:**

1. So sánh endpoint/payload mix ở v42 và v43.
2. Đọc JFR CPU samples trong cùng khoảng tải và CPU quota.
3. Dùng profiler/JFR tìm hotspot và xem code path.
4. Kiểm tra số object allocations và GC khi serialize.
5. Tái hiện trên staging với dữ liệu không nhạy cảm.
6. Thử tối ưu serialization hoặc rollback có kiểm soát.
7. Đo RPS/p99/CPU sau thay đổi.

Không kết luận “Tomcat maxThreads quá thấp” chỉ vì currentThreadsBusy cao; thêm threads có thể tăng CPU contention.

## 32. Case study: CPU thấp nhưng request timeout

**Dữ kiện:**

~~~text
Tomcat worker threads:  bận gần ngưỡng
CPU:                    20-30%
JDBC connections:       active đạt max
DB slow queries:        tăng
JFR thread/park:        nhiều wait trong DB pool
HTTP p99:               tăng mạnh
~~~

**Giả thuyết:** request workers bị block chờ connection/SQL; bão hòa phía database lan lên HTTP layer.

**Kiểm chứng và xử lý:**

1. Đo JDBC borrow wait, connection hold duration và pool timeouts.
2. Xem DB query/transaction/lock waits.
3. Kiểm tra có giữ Connection trong lúc gọi API ngoài không.
4. Đo thread state qua thread dumps ở các thời điểm khác nhau.
5. Tối ưu SQL/transaction, trả connection đúng thời điểm.
6. Chỉ điều chỉnh pool max trong ngân sách DB toàn cluster.
7. Thử concurrency/admission control và retry backoff.

JFR hữu ích để tương quan thời điểm; nhưng **JFR không tự biết từng SQL query** nếu app/driver không phát thông tin thích hợp. Cần DB tracing và metrics riêng.

## 33. Case study: metaspace tăng sau redeploy

**Dữ kiện:**

~~~text
Tomcat instance:        cùng JVM chạy nhiều lần redeploy
Heap after GC:          tương đối ổn định
Metaspace usage:        tăng qua từng bản
Loaded classes:         tăng kéo dài
Tomcat logs:            cảnh báo thread/background resource không cleanup
~~~

**Giả thuyết:** ứng dụng cũ hoặc thư viện giữ reference tới webapp classloader sau redeploy.

**Hướng kiểm tra:**

1. Ghi lại thời điểm redeploy và trend metaspace/class count.
2. Xem thread names, MBeans, scheduler và JDBC driver lifecycle.
3. Đối chiếu các lần GC/class unloading với JFR/GC metrics.
4. Dùng NMT Class category nếu NMT được bật, không chỉ nhìn RSS.
5. Nếu cần xác định references, cân nhắc heap dump theo incident policy.
6. Sửa lifecycle cleanup (`ServletContextListener` hoặc cơ chế framework).
7. Thử nhiều chu kỳ redeploy trên staging và theo dõi metaspace sau GC.

Không tự tăng `MaxMetaspaceSize` để che leak mà không có kế hoạch điều tra; JVM có thể tiếp tục tăng đến giới hạn mới.

## 34. Khi command không chạy: xử lý lỗi công cụ

| Hiện tượng | Khả năng thường gặp | Cách kiểm tra |
|---|---|---|
| `jcmd: command not found` | Image chỉ có JRE hoặc PATH sai | JDK tools, image manifest, PATH |
| `Could not attach to process` | Khác OS user/namespace, attach bị chặn | PID, permission, security policy |
| Không thấy Tomcat trong `jcmd -l` | PID namespace hoặc user visibility | `ps`, container PID mapping |
| `Unknown diagnostic command` | JVM/version không hỗ trợ | `jcmd <PID> help` |
| `JFR.start` báo không ghi được file | Directory không tồn tại hoặc permission/disk | Mount, disk quota, JVM user |
| Không thấy expected JFR event | Settings tắt event, threshold/sampling | `jfr summary`, metadata, settings |
| `VM.native_memory` không bật | NMT chưa enabled lúc startup | JVM startup flags và restart plan |
| `GC.heap_dump` rất chậm | Heap lớn, GC/safepoint, disk I/O | Maintenance window, disk headroom |
| JFR file quá lớn | Event quá chi tiết/retention dài | `maxsize`, duration, settings |
| JFR không có dữ liệu incident | Ghi sai node/khung giờ hoặc recording đã dừng | Node ID, clocks, duration, event summary |
| JVM chết trước khi dump | Crash/OOMKill | GC/crash logs, container logs, system metrics |
| GUI JMC không mở file | Version/tool mismatch hoặc file không hoàn chỉnh | JDK/JMC compatibility, file integrity |

Không làm giảm an toàn production bằng cách tắt SELinux, bỏ RBAC hoặc chạy container privileged chỉ để một lệnh `jcmd` thành công. Cần phương án debug được phê duyệt và kiểm soát quyền.

## 35. Dữ liệu chẩn đoán có thể chứa thông tin nhạy cảm

JFR, heap dump, thread dump và command output có thể chứa dữ liệu nội bộ:

- Tên class/method/package, hostname/IP/port, đường dẫn file.
- Tên thread, kết quả exception, stack frames.
- Chuỗi hoặc objects chứa session/token/password trong heap dump.
- Giá trị JVM system properties, environment, command-line flags.
- Một phần nội dung từ custom JFR events do ứng dụng tạo.
- Thông tin tài nguyên mạng hoặc lịch sử giao tiếp dịch vụ.

Do đó:

1. Chỉ người có quyền mới được thu thập file.
2. Dùng directory riêng với filesystem permissions tối thiểu.
3. Truyền file qua kênh mã hóa/được phê duyệt.
4. Không upload lên public paste sites hoặc dịch vụ “online heap analyzer”.
5. Không attach file raw vào issue tracker mở rộng khi chưa rà soát.
6. Gắn file với incident, thời điểm, node, JDK/Tomcat version **không ghi secret**.
7. Giới hạn retention và xóa theo chính sách khi hoàn tất.
8. Nếu cần chia sẻ, thực hiện redaction/anonymization được kiểm chứng, đặc biệt với dumps.
9. Không bật logging quá chi tiết rồi để lâu vô hạn chỉ để “dễ debug”.
10. Kiểm tra quyền của nơi lưu bản sao, snapshot, backup và artifact CI.

Một file `.jfr` thường ít trực tiếp chứa object values hơn heap dump, nhưng **không phải vì thế mặc nhiên vô hại hoặc công khai được**. Custom events có thể chứa bất kỳ field mà ứng dụng ghi vào.

## 36. Thực hành staging: so sánh CPU, GC và blocking

**Môi trường:** Tomcat chạy trên JDK 17/21 trong một staging instance, ứng dụng demo có ba endpoint độc lập: CPU-intensive calculation, JDBC query có thời gian chờ được điều khiển và một endpoint bình thường. Không dùng dữ liệu production hay tạo tải trên hệ thống chia sẻ ngoài thẩm quyền.

### Bước A — baseline

1. Xác định đúng PID của Tomcat và quyền dùng `jcmd`.
2. Ghi JDK/Tomcat version, CPU/memory limits.
3. Quan sát CPU, GC, busy threads và HTTP p95/p99 khi tải thấp.
4. Ghi JFR default ngắn trên baseline.
5. Dùng `jfr summary` kiểm tra file đã ghi và event types.

### Bước B — thử CPU-intensive

1. Tăng tải endpoint CPU-only trong mức giới hạn lab.
2. Ghi JFR profile ngắn có duration và maxsize rõ ràng.
3. Xem CPU load và execution samples.
4. Kiểm tra p95/p99, process CPU, container throttling.
5. Giảm độ nặng code hoặc giới hạn concurrency; đo lại.

### Bước C — thử blocking

1. Dùng một DataSource lab có số connection nhỏ và query mô phỏng chậm.
2. Tăng request concurrency có kiểm soát.
3. Lấy thread dump; tìm workers chờ JDBC pool.
4. Đọc pool borrow metrics, slow query và JFR blocking events.
5. Rút ngắn hold time hoặc điều chỉnh admission control; đo lại.

### Bước D — thử heap/native trends

1. Tăng lượng object allocation trong lab với giới hạn an toàn.
2. Quan sát heap after-GC, GC pauses và RSS.
3. Nếu NMT đã bật từ startup, lấy baseline/summary diff.
4. Không cần heap dump trừ khi bài thực hành yêu cầu retained-object analysis và có đủ disk/permission.
5. Kết thúc recording, kiểm tra và xóa artifacts theo policy.

### Kết quả cần nộp

Một báo cáo thí nghiệm nên có table: workload, thời gian, RPS, p95/p99, CPU, GC pause, busy threads, JDBC wait, JFR evidence, giả thuyết, thay đổi và kết quả. Phải phân biệt **sự kiện đã đo được** với **suy luận từ dữ kiện**.

## 37. Checklist production cho JFR và jcmd

- [ ] Đã xác định đúng Tomcat JVM PID, OS user và container namespace.
- [ ] Đã đọc `jcmd <PID> help` cho đúng JDK/version đang chạy.
- [ ] Phân biệt được `jcmd`/JFR/`jfr` CLI/JMC/GC log/thread dump/heap dump.
- [ ] Biết `Xmx` không bằng RSS, có non-heap/native memory.
- [ ] Có baseline HTTP SLI, busy threads, GC, CPU, JDBC pool trước khi thu JFR.
- [ ] Thu JFR đúng thời điểm symptom, đặt duration/maxsize và settings hợp lý.
- [ ] Có thư mục ghi JFR riêng, quyền tối thiểu và đủ dung lượng.
- [ ] Không bật profile/custom events quá chi tiết lâu dài mà chưa đánh giá overhead.
- [ ] Đã kiểm tra JFR.check, JFR.dump và file JFR summary sau thu.
- [ ] Không kết luận event vắng mặt đồng nghĩa hiện tượng không tồn tại.
- [ ] Với CPU, kết hợp JFR execution samples với process CPU và request metrics.
- [ ] Với blocking, kết hợp thread dump, pool metrics, DB waits và traces.
- [ ] Với GC/heap, kết hợp JFR GC events, GC logs và heap trends.
- [ ] Với native memory, biết NMT phải bật từ startup và không bao phủ mọi allocation.
- [ ] Không chạy heap dump/histogram trên production không có approval và disk budget.
- [ ] Không tự coi “Metaspace tăng” là classloader leak nếu chưa xác định references.
- [ ] Khi redeploy, kiểm tra cleanup threads, executors, drivers, MBeans và ThreadLocals.
- [ ] Không mở JMX/attach port hay cấp đặc quyền mới chỉ để thu dữ liệu.
- [ ] File JFR/dumps có classification, access control, encryption và retention.
- [ ] Không đưa secrets/PII vào custom JFR events hoặc công khai raw command output.
- [ ] Có runbook thu thập tối thiểu trước restart, cùng phương án phục hồi khi khẩn cấp.
- [ ] Sau sửa lỗi, đã kiểm tra p95/p99, error rate, CPU, heap/GC và saturation.
- [ ] Kết quả chẩn đoán ghi rõ **quan sát**, **giả thuyết** và **bằng chứng xác minh**.

**Kết luận:** `jcmd` cho phép hỏi trạng thái và kích hoạt các công cụ chẩn đoán trên JVM Tomcat đang chạy; **JFR** ghi lại chuỗi sự kiện CPU, GC, allocation, thread/lock và I/O để phân tích theo thời gian. Nhưng một JFR recording không thay thế heap dump, NMT, access logs, database metrics hoặc tracing. Quy trình hiệu quả là **xác định symptom → chọn công cụ ít xâm lấn nhất → thu thập trong giới hạn an toàn → đối chiếu nhiều nguồn → kiểm chứng giả thuyết → bảo vệ dữ liệu chẩn đoán**. Cách làm này giúp giải quyết sự cố bộ nhớ và hiệu năng Tomcat mà không vô tình tạo thêm rủi ro cho production.



